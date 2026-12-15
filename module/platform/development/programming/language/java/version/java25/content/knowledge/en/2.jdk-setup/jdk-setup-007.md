# Verifying JDK 25 Support Across IDEs, Build Tools, and Analyzers

> **Chapter:** JDK 25 Setup  
> **Module:** `JAVA_VERSION_JAVA25` — Java 25 in modern Java development: compact source files, module imports, flexible constructor bodies, `ScopedValue`, the KDF API, AOT cache, JFR, and JDK upgrade evaluation.  
> **Lesson Scope:** Verify that the **entire development toolchain** works with JDK 25: IDE, compiler, Maven/Gradle, testing, source/bytecode analyzers, and CI. Use only actively maintained approaches, prioritizing reproducibility.

## 1. Why Having JDK 25 Installed Does Not Mean the Project Is Ready

Java 25 is an **LTS** release shipped in September 2025. As of writing (November 2026), JDK 25 remains the current choice for applications seeking an LTS baseline, even though newer Java versions have since been released. This lesson verifies compatibility with **Java 25** rather than treating an IDE launch or `java --version` printing `25` as sufficient proof.

An application can pass one layer and fail at the next:

- The terminal invokes `java 25`, yet `javac` on `PATH` comes from JDK 21.
- The IDE recognizes Project SDK 25, yet the **Gradle JVM** still runs an older Gradle Wrapper that does not support JDK 25.
- Maven runs on JDK 25, yet the compiler plugin passes `--release 21`, rejecting Java 25 syntax.
- The app compiles, yet JaCoCo or a bytecode analyzer relies on an older ASM library, throwing `Unsupported class file major version 69`.
- The IDE highlights `import module java.base;` in red even though `javac --release 25` succeeds because the Java language server or formatter does not understand the new syntax yet.
- `mvn test` passes on a developer workstation, yet CI uses a container image with another JDK or lacks the required toolchain.

Reliable verification checks **five independent capabilities**:

| Capability | Decisive Question | Test |
|---|---|---|
| **Host JDK** | Is a proper JDK 25 present with `java`, `javac`, `jar`, `jfr`? | `java --version`, `javac --version`, executable paths |
| **IDE** | Does the editor parse Java 25 syntax, compile, debug, and run tests on JDK 25? | Import project, run smoke test, debug, and inspect IDE/build settings |
| **Build tool** | Does Maven/Gradle run on a supported JDK **and** invoke javac/test launcher 25? | Wrapper version, toolchain, `--release 25`, `clean test` |
| **Analysis** | Do coverage, lint, static analyzers, annotation processors, and bytecode parsers understand Java 25? | Run each plugin against major-69 class files and new syntax |
| **CI / runtime** | Does the pipeline reproduce builds, run tests, and start artifacts on the target JDK? | Reproducible build, test matrix, runtime smoke-check |

These requirements apply **simultaneously**. A “supports Java 25” bullet in a tool's release notes may refer only to **running that tool on JDK 25**, without guaranteeing it parses all Java 25 syntax or supports every bundled library/plugin.

## 2. Defining the Java 25 Baseline Tools Must Understand

To avoid preview examples whose semantics changed or features that were withdrawn, select features **standardized in Java 25** for smoke testing:

| Feature | Status in Java 25 | Use in Verification |
|---|---|---|
| **Module Import Declarations** (JEP 511) | Final/permanent | `import module java.base;` and using exported types |
| **Compact Source Files and Instance Main Methods** (JEP 512) | Final/permanent | `void main()` in a compact source file and `IO.println(...)` |
| **Flexible Constructor Bodies** (JEP 513) | Final/permanent | Check syntax for statements prior to `super(...)` |
| **Scoped Values** (JEP 506) | Final API | Verify runtime/IDE support when the project uses it |
| **Key Derivation Function API** (JEP 510) | Final API | Verify security/provider and environment support when needed |
| **Primitive types in patterns, `instanceof`, `switch`** (JEP 507) | **Third preview** in Java 25 | **Do not use** as a mandatory requirement for production Java 25 projects |

`--enable-preview` applies only to preview features of the active JDK; it is unnecessary for the **three finalized language features** above. Preview features may evolve across releases and are sometimes unsupported by newer analyzers targeting older Java versions; use them only under an explicit preview policy.

In compact source files, `IO` resides in `java.lang`, so call `IO.println("...")`. Calling bare `println(...)` via implicit static imports from older preview iterations **is no longer the right syntax to verify Java 25**.

## 3. Verifying the Actual JDK on the Machine

Install JDK 25 from an OpenJDK/Oracle vendor with actively maintained security patches matching your OS architecture. Record the **vendor, full version (including patch), OS, and CPU architecture**. Teams do not necessarily have to use the identical vendor across workstations if organizational policies allow, though CI must use a controlled installation source.

### 3.1. Windows PowerShell

```powershell
java --version
javac --version
jar --version

$env:JAVA_HOME
Get-Command java
Get-Command javac
where.exe java
where.exe javac
```

Verify expected output:

```text
java 25.x ...
javac 25.x
```

`where.exe` may reveal **multiple JDKs on `PATH`**. If `java` and `javac` diverge, fix environment/terminal configuration before troubleshooting IDE issues. Match `JAVA_HOME` to the folder containing `bin/java.exe` and `bin/javac.exe`—never point `JAVA_HOME` directly to `bin`.

Avoid bare `where` in PowerShell (which aliases `Where-Object`); type `where.exe` explicitly. After editing environment variables, open a **new terminal** so processes inherit updated values.

### 3.2. Linux / macOS Shell

```bash
java --version
javac --version
jar --version

printf '%s\n' "$JAVA_HOME"
command -v java
command -v javac
```

When multiple JDKs exist, use OS- and JDK-manager-supported selection mechanisms. Java paths often traverse symbolic links, so `command -v` is only a starting point; inspect the actual resolved launcher/JDK when needed. Prefer **project-level** toolchain configuration rather than mutating system-wide `JAVA_HOME` per repository.

### 3.3. Distinguishing Four JVM/JDK Selection Points

```text
JDK running the IDE / Java language server
               |
               v
JDK running Maven or the Gradle daemon
               |
               v
JDK compiler/test launcher chosen by Maven/Gradle toolchain
               |
               v
JDK/JRE running the product in production
```

These four points can use **different Java versions**. `JAVA_HOME` affects only processes that read it; Gradle Toolchains, Maven Toolchains, and IDE preferences can override it. When reporting an issue, always specify **which JDK layer** you are referring to.

## 4. Framework-Independent Java 25 Syntax Smoke Test

Create `Smoke25.java` in a test project or temporary directory **outside production code**:

```java
import module java.base;

void main() {
    var values = List.of("JDK", "25");
    IO.println(String.join(" ", values));
}
```

This program exercises two **finalized** Java 25 features—`import module` and compact source files/instance `main`—without needing `--enable-preview`.

Test directly with JDK 25:

```bash
java Smoke25.java
javac --release 25 -d out Smoke25.java
java -cp out Smoke25
javap -verbose out/Smoke25.class
```

Expected execution output:

```text
JDK 25
```

`javap -verbose` displays **`major version: 69`** for the Java 25 class file generated by `javac --release 25`. Bytecode version 69 is a key indicator when testing coverage agents, bytecode readers, and build plugins.

If CLI compilation succeeds while the IDE flags syntax errors, inspect the **editor/language server/compiler settings** first rather than JDK 25 itself. If `java Smoke25.java` works yet `javac --release 25` fails, inspect the compiler version and environment rather than turning on preview flags.

You can also verify flexible constructor bodies (JEP 513), likewise finalized syntax:

```java
class PositiveId {
    private final int value;

    PositiveId(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
        super();
        this.value = value;
    }
}
```

If an analyzer rejects `super()` after a validation check in a constructor, inspect the parser/plugin version. No preview syntax or `--enable-preview` is needed for this example on JDK 25.

> **Note:** the test snippets in this lesson target **Java 25**. If a product still deploys to Java 21, continue building with `--release 21` and keep Java 25 syntax out of Java 21-compatible sources.

## 5. Checking IDEs: Syntax Support Differs from Running the IDE

As of November 2026, modern IDEs support Java 25 development. What to check is **IDE version, Java plugin version, project JDK selection, language level, build-system JVM, and debugger**.

| IDE | Evidenced Support Milestone | Verification Steps |
|---|---|---|
| **IntelliJ IDEA** | IntelliJ IDEA **2025.3** supports finalized Java 25 features; 2026.x releases continue support | Set Project SDK = JDK 25, Language Level = 25, proper Gradle JVM/Maven importer, open and debug `Smoke25.java` |
| **Eclipse IDE / JDT** | Eclipse IDE 2025-09+ includes Java 25 tooling; 2026-09 even ships with Java 25 as the IDE runtime | Select Installed JRE/JDK 25, project execution environment/compliance 25, rebuild, and inspect markers |
| **VS Code (Extension Pack for Java / Red Hat Java language support)** | Java language extension **1.46.0** documents Java 25 support; current releases maintain support | Configure `java.configuration.runtimes` for JavaSE-25, import Maven/Gradle, verify Problems, Run/Debug/Test |
| **Other editors/language servers** | Do not infer support just from opening `.java` files | Check release notes for parser/language server, source level, debugging, and test runner separately |

Milestones in the table help flag **outdated** versions; they are not recommendations to pin the earliest release. Install a currently maintained stable version and test against a **real project** with JDK 25 sources.

### 5.1. IntelliJ IDEA

In **Project Structure**, verify:

1. **SDK** points to a full JDK 25 directory, not a JRE or another JDK with a misleading name.
2. **Language level** = 25, or let Maven/Gradle import set it when supported by the IDE.
3. For Gradle: **Settings → Build, Execution, Deployment → Build Tools → Gradle → Gradle JVM** runs on a JVM supported by the wrapper; compare with `./gradlew --version`.
4. For Maven: inspect the Maven runner/importer JDK and compiler plugin settings in the effective POM; projects can import fine yet compile with a different `release`.
5. Run, set breakpoints, and debug `Smoke25.java`, a JUnit test, and code using `import module`.

If IntelliJ syntax highlighting looks clean while Gradle builds fail, suspect the Gradle Wrapper, toolchain, or plugins rather than editor language level. If Gradle builds pass while the editor shows red squiggles, suspect IDE SDK, indexing, or parser/language support version.

### 5.2. Eclipse IDE / JDT

In **Preferences → Java → Installed JREs** and **Project Properties → Java Compiler / Java Build Path**, confirm JDK 25 and compiler compliance 25. For Maven (`m2e`) or Gradle (`Buildship`) projects, inspect the JDK used by the plugin to import/run builds rather than changing **Installed JREs** alone and assuming every compiler uses Java 25.

Open `Smoke25.java` and test editing/parsing, compiling, running, debugging, refactoring, formatting, and test launching. If errors occur only inside Eclipse, check Eclipse/JDT version and compiler settings; 2025-09+ is a practical baseline.

### 5.3. VS Code and the Java Language Server

In VS Code with a compatible Java extension, declare project runtimes explicitly, such as in `settings.json` (illustrative path—adjust for your machine):

```json
{
  "java.configuration.runtimes": [
    {
      "name": "JavaSE-25",
      "path": "C:\\jdks\\jdk-25",
      "default": true
    }
  ]
}
```

Current extension builds can use an **embedded JRE** for the language server on supported platforms. On universal builds without an embedded JRE, `java.jdt.ls.java.home` specifies the JDK running the **language server**; that setting is **distinct from** `java.configuration.runtimes`, which sets project JDKs. Do not override `java.jdt.ls.java.home` unnecessarily when the extension uses its embedded runtime cleanly.

After updating settings, inspect the recognized JDK in Java Projects view or via commands, sync Maven/Gradle, and run smoke tests, the debugger, and Java Test Runner. If VS Code opens a file yet flags `import module`, update the Java extension/JDT Language Server and verify workspace runtimes.

## 6. Quick Verification Table Before Evaluating Build Tools

| Observation | What Is Proven | What Is **Not Yet** Proven |
|---|---|---|
| `java --version` prints `25` | Terminal invokes a Java 25 JVM | Compiler, IDE, build, test runner, and analyzers use 25 |
| `javac --version` prints `25` | CLI compiler is the right version | Maven/Gradle/toolchains pick this `javac` |
| IDE “Project SDK: 25” | IDE knows about JDK 25 | Gradle daemon, compiler plugin, and CI all use 25 |
| `Smoke25.java` runs in IDE | IDE parser/launcher handles the smoke test | Coverage, static analyzers, packaging, and production runtime |
| `mvn -version` / `gradlew --version` | JVM running the **build tool** | Java compiler/test launcher chosen by toolchain |
| `clean test` succeeds | Invoked tasks succeed in current config | All analyzers and production runtime are verified |

Capture version evidence at each step in your JDK upgrade ticket. Never bulk-downgrade project source levels before identifying which exact layer is failing.

## 7. Gradle: Separating the Gradle JVM from the Project Java Toolchain

**Official support milestone:** Per the Gradle Java Compatibility Matrix, **Gradle 9.1.0 and later** are confirmed to support **Java 25 for toolchains** and **running Gradle itself on JVM 25**. Never take `java --version` returning 25 as proof that an older Gradle Wrapper will work.

### 7.1. Checking Wrapper Version and Gradle JVM

In a project with the Gradle Wrapper:

```bash
./gradlew --version
./gradlew -q javaToolchains
```

In Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
```

Inspect `Gradle ...`, `Launcher JVM`/`Daemon JVM` (depending on version), and detected JDKs. If the Wrapper is older than 9.1 and JDK 25 is required, upgrade to a **compatible Gradle version** per the compatibility matrix and verify plugin versions—rather than merely tweaking IDE Gradle JVM or `JAVA_HOME`.

Prefer running the **repository wrapper** over a globally installed `gradle` command so local runs and CI match. Wrapper upgrades should be reviewed and tested against the project build; never overwrite wrapper files casually just from an IDE prompt.

### 7.2. Specifying JDK 25 in Gradle Kotlin DSL

Example `build.gradle.kts` for a plain Java project (Spring Boot projects must retain compatible plugins/BOMs):

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

What each setting does:

- `java.toolchain.languageVersion = 25`: requests JDK 25 for the compiler, test launcher, and toolchain-aware Java tools without forcing the Gradle daemon onto JVM 25.
- `options.release.set(25)`: instructs `javac` to enforce release-25 language, class file, and Java SE API boundaries, preventing accidental use of newer-JDK APIs if a newer JDK happens to be installed.
- `useJUnitPlatform()` applies only when tests use JUnit Platform with matching test dependencies; that line alone does not add JUnit dependencies.

Run this sequence when verifying a **real project**:

```bash
./gradlew -q javaToolchains
./gradlew clean test
./gradlew check
```

Check `JavaCompile`, `Test`, JaCoCo/PMD/Checkstyle, and custom tasks; an older plugin may spawn its own JVM or parse class files with an outdated ASM library, so **a valid toolchain alone does not guarantee plugin compatibility**.

Toolchains detect locally installed JDKs. Automatic downloading only works when a **toolchain download repository/resolver** is configured; do not assume Gradle auto-downloads JDKs if resolver config is missing or network access is restricted.

### 7.3. Targeting Java 21 While Building with JDK 25

Do not switch the target to Java 25 if production still runs on JVM 21. You can use toolchain 25 with:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

This compiles against **Java 21 APIs and language rules**, emitting Java 21-compatible class files; Java 25 `import module` and compact source syntax are disallowed. Also verify runtime dependencies support JDK 21, as `--release` does not downgrade third-party library bytecode.

## 8. Maven: Checking `mvn -version`, Compiler Plugin, and Toolchains

Maven can select a compilation JDK independently of the JVM running Maven via **Maven Toolchains**. Equally important is using a compiler plugin supporting `--release` along with compatible build and test plugins; never infer compiler source level from the terminal's `java`.

### 8.1. Capturing Evidence of the Active Maven Environment

With the repository Maven Wrapper:

```bash
./mvnw --version
./mvnw help:effective-pom
./mvnw test
```

Windows PowerShell:

```powershell
.\mvnw.cmd --version
.\mvnw.cmd help:effective-pom
.\mvnw.cmd test
```

From `--version`, confirm the Maven version and the **Java version/Java home** executing the Maven process. In the effective POM, inspect `<maven.compiler.release>`, `maven-compiler-plugin` settings, test/coverage plugins, and active profiles. When Maven runs on an older JDK with a 25 toolchain, the JVM printed by `mvn --version` is **not** sole proof of the active compiler.

### 8.2. Declaring release 25 Explicitly in `pom.xml`

Valid `pom.xml` configuration excerpt:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>${maven.compiler.release}</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a **POM fragment** placed inside a full `<project>`. Compiler Plugin 3.16.0 is the current version shown in Apache Maven's `--release` documentation at the time of writing. In real projects with parent POMs, BOMs, or `pluginManagement`, select a compatible stable version and avoid conflicting declarations.

`<release>25</release>` tells Maven Compiler Plugin to require a `javac` supporting Java 25; if the active compiler is JDK 21, it fails with `release version 25 not supported`. Switch the **compiler JDK/toolchain** to 25 rather than lowering `<release>` to 21 just to make the build green when Java 25 is required.

### 8.3. Selecting JDK 25 via Maven Toolchains

With Maven Toolchains Plugin 3.3.0, request a JDK version shared across toolchain-aware plugins. Example `pom.xml` fragment:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <goals>
                <goal>select-jdk-toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <version>25</version>
    </configuration>
</plugin>
```

The `select-jdk-toolchain` goal supports **automatic JDK discovery** and version matching; exact matching behavior depends on plugin version, discovered JDKs, and machine setup. It can work with `~/.m2/toolchains.xml` or modern discovery. Verify toolchain selection in the build output rather than assuming `<version>25</version>` in the POM guarantees it. Some plugins **do not** honor toolchains, so inspect every plugin invoking `java`, `javac`, or `javadoc`.

**Maven Surefire/Failsafe, JUnit, and mocking libraries** also need testing on JDK 25. Passing `test` requires compatible test providers, frameworks, reflection/bytecode instrumentation, and runtime dependencies—not just compiler plugin success.

## 9. Analyzers: Verify Both Source Parsers and Bytecode Readers

JDK 25 emits **class file major version 69**. Analyzers typically rely on AST parsers (for source code) or ASM/BCEL/Byte Buddy (to read or transform bytecode). Their compatibility matrices are **independent** of IDEs and build tools.

| Tool / Category | Notable Support Milestone | Minimum Verification |
|---|---|---|
| **JaCoCo** — coverage/agent/bytecode | **0.8.14** announced official Java 25 support; newer stable releases continue support (0.8.16 released 10/2026) | Run tests with the agent and generate a report on major-69 class files; verify classes and coverage appear |
| **PMD** — AST/static rules | PMD **7.16.0** and later support standard **Java 25** language level | Parse `import module` and compact source files; run current rulesets and confirm actual version |
| **Checkstyle** — style/parser | Checkstyle **12.2.0** supports Java 25 module imports; 13.x releases fixed further compact source file cases | Run against JEP 511/512 syntax; check false positives, formatting, and rules |
| **SpotBugs** — bytecode analysis | Depends on SpotBugs and its bundled BCEL/ASM; never equate “runs on JDK” with reading major-69 class files | Run directly on major-69 artifacts and inspect the report |
| **SonarQube / SonarJava** | Distinguish **JDK running scanner/server** from **Java source/bytecode level supported by the analyzer**, which varies by release | Check support matrix for exact SonarQube/SonarJava versions; scan Java 25 syntax and compiled bytecode |
| **Annotation processors / bytecode agents** (Lombok, MapStruct, Mockito, Byte Buddy, APM agents...) | No single milestone; each relies on specific javac APIs/parsers/agents | Run full compilation, unit/integration tests, debugger, and instrumentation on JDK 25 |
| **JDK tools** (`jdeps`, `jdeprscan`, `jfr`, `jcmd`, `javap`) | Included in a full JDK 25 | Run from JDK 25 to check internals, deprecated APIs, JFR, and bytecode |

**Note on PMD preview:** newer PMD releases **dropped `java-25-preview`** once Java 27 shipped while continuing to support **standard Java 25**. Never instruct teams to enable `25-preview` on modern analyzers just to inspect normal Java 25 code—a clear example of avoiding stale version advice.

**Note on SonarQube:** 2026 documentation may state SonarQube Server runs on JDK 25 while a given version's Java language table specifies a different source support level. Those describe **two different capabilities**. Verify server, scanner, Java analyzer plugin, and supported feature level at deployment time.

### 9.1. Smoke-Testing Analyzers on Identical Inputs

Before upgrading a large codebase, run analyzers against sample code containing:

1. `import module java.base;` (JEP 511).
2. `Smoke25.java` with `void main()` (JEP 512).
3. A constructor with validation before `super()` (JEP 513).
4. Class file **major 69** compiled by `javac --release 25`.
5. A real test running under the coverage agent, generating XML/HTML coverage reports.
6. A module using annotation processors and mocking if the product uses them.

An analyzer passes only when it **succeeds and produces meaningful output**, not merely exits without throwing. For example, a JaCoCo job exiting 0 with an empty HTML report is a **fail**; a Sonar scan succeeding while skipping files using Java 25 syntax is **not ready**.

### 9.2. Diagnostic Tools Built Into the JDK

Once you have a Java 25 artifact, these commands aid inspection (substitute your actual JAR name):

```bash
javap -verbose out/Smoke25.class
jdeps --jdk-internals app.jar
jdeps --multi-release 25 -summary app.jar
jdeprscan --release 25 app.jar
jfr --version
jcmd -l
```

`javap` inspects class files, `jdeps --jdk-internals` detects JDK internal API usage, `jdeprscan` flags deprecated APIs for the target release, and `jfr`/`jcmd` support runtime diagnostics. These tools **complement** rather than replace rule-based static analyzers or library compatibility testing. With complex classpaths or module paths, `jdeps` may need extra dependency flags for complete results.

Never start a production JFR recording just to prove the tool exists; `jfr --version` and `jcmd -l` suffice for presence checks. When running real JFR analysis, control access permissions, output files, and overhead.

## 10. Common Failure Patterns and Diagnostic Reasoning

| Symptom | Likely Layer Failing | Check / Resolution |
|---|---|---|
| `javac: release version 25 not supported` | Active compiler older than Java 25 | Inspect `javac --version`, Maven/Gradle JVM/toolchains; pick JDK 25 |
| `invalid source release: 25` | Compiler or plugin selects wrong `javac` | Check effective POM/Gradle task JDK and Gradle/Maven toolchains |
| `Unsupported class file major version 69` | Outdated JVM **or** outdated bytecode parser library | Check stack trace to tell JVM vs. ASM/BCEL/plugin; upgrade the failing component |
| `UnsupportedClassVersionError` running `.class` | Runtime JVM older than target | Check `java --version`, `--release`, and container/CI runtime JDK |
| `No matching toolchains found` | Toolchain 25 undetected | Inspect `javaToolchains`, Maven toolchain discovery, JDK path/auto-provision |
| Gradle daemon fails to start on JDK 25 | Gradle Wrapper does not support JVM 25 | Upgrade to Gradle 9.1.0+ per compatibility matrix, check plugins |
| CLI compiles, IDE flags `import module` | Outdated IDE parser/language level | Update IDE/Java extension, project SDK, and level 25 |
| Maven/Gradle builds, coverage fails | Outdated JaCoCo/ASM or broken agent | Verify JaCoCo 0.8.14+, test plugin, and coverage output |
| Unit tests fail on bytecode instrumentation | Incompatible Mockito/Byte Buddy/agent/reflective access | Upgrade compatible test dependencies, read stack trace; avoid blanket module opens |
| Checkstyle/PMD fails on compact source | Outdated AST/rules lacking JEP 512 | Check analyzer version, upgrade, and test rules |
| Sonar scan runs yet omits Java 25 files | Java analyzer/parser version or input bytecode mismatch | Check release support, scanner logs, and reports |
| IDE debug passes, CI tests fail | CI image/wrapper/toolchain/plugin differs from local | Record `java`, wrapper, compiler, and test-runtime versions; reproduce CI |

**Special note on class file 69:** `UnsupportedClassVersionError` usually means an older runtime JVM is trying to load newer bytecode. Stack traces mentioning `org.objectweb.asm` or an analyzer class mean the JVM itself may be new enough while a **bytecode-reading library cannot parse format 69**. Fix the right layer—avoid lowering the target to 21 merely to sidestep the error when Java 25 is required.

Avoid dropping blanket JVM flags like `--add-opens`, `--add-exports`, or `-XX:+...` as a default cure-all for upgrade failures. Use them only with documented justification and a removal plan.

## 11. Building a Local and CI Verification Matrix Before Upgrading

A project meets standards when **the same commit** compiles, passes tests, and passes analysis in a pipeline using the target JDK. You do not have to switch production immediately; run parallel builds/tests on both the older JDK and JDK 25 to uncover incompatibilities.

### 11.1. Splitting Verification into Gates

| Verification Gate | Execution | Evidence to Store | Pass Condition |
|---|---|---|---|
| **G0 — Runner JDK** | `java --version`, `javac --version`, verify vendor/arch | Full version output and JDK path | JDK 25 with compiler + tools present |
| **G1 — Editor/source** | Parse, compile, debug `Smoke25.java` in IDE; test compact source/`import module` | IDE version, SDK, language level, run/debug results | No false syntax errors on finalized Java 25 syntax |
| **G2 — Build** | Gradle Wrapper + toolchain or Maven Wrapper + compiler toolchain | Wrapper version, selected toolchain, `--release 25` | Clean, reproducible build succeeds |
| **G3 — Tests** | Unit + integration tests, JUnit/mocking/annotation processors | Test counts, failures, test JVM version | No classfile/reflective access or test provider errors |
| **G4 — Analysis** | JaCoCo, PMD, Checkstyle, SpotBugs, Sonar (as applicable) | Tool/plugin versions, analyzed class/file counts, reports | Analyzers handle Java 25 syntax and bytecode |
| **G5 — Runtime** | Start artifact on runtime 25, smoke-test endpoint/CLI, check logs/JFR | Runtime Java version, liveness/startup, app errors | No `UnsupportedClassVersionError` or broken dependencies |
| **G6 — Release readiness** | Compare with baseline, audit dependencies/CI/container images | Checklist, risk register, rollout decision | Rollout/rollback plan and named owner |

If the product **still serves a Java 21 runtime**, G2 must compile backward-compatible artifacts with `--release 21` and G5 must verify runtime 21; keep Java 25 language features out of that compatibility boundary. Once committed to **targeting Java 25**, artifacts emit classfile 69 and the minimum runtime must be a Java 25-capable JDK/JRE.

### 11.2. Practical Maven or Gradle Pipeline

Example for a repo with wrappers and configured test/analysis tasks:

```text
1. Runner installs JDK 25, logging vendor + patch version.
2. Print `java --version` and `javac --version`.
3. Maven: `./mvnw --version`, `./mvnw verify`.
   Or Gradle: `./gradlew --version`, `./gradlew -q javaToolchains`,
              `./gradlew clean check`.
4. Run coverage/static analysis using the repo's configured tasks/goals.
5. Verify coverage/quality reports are non-empty.
6. Verify a representative class file has major version 69.
7. Launch the real artifact on runtime 25 and run smoke tests.
8. Archive version logs and outputs as CI artifacts or an upgrade report.
```

Depending on plugins, `verify`/`check` may **not** trigger every analyzer by default. Mark G4 `PASS` only when the job actually runs the plugins and generates reports—e.g., `jacocoTestReport`, `pmdMain`, `checkstyleMain` in Gradle, or bound/explicit analyzer goals in Maven. Watch stdout for unexpected `SKIPPED` tasks.

### 11.3. Cross-Platform Policy Verification

Include at least one production-like Linux runner, plus Windows/macOS runners if developers or products target those platforms. When using JNI/native libraries, charsets, case-sensitive filesystems, or ARM64, extend the CI matrix by CPU architecture. Passing on Windows x64 never guarantees compatibility on Linux ARM64.

To eliminate “works on my machine”:

- **Pin wrappers** (Maven/Gradle) in the repo and track critical plugin versions.
- **Select JDKs via toolchains or controlled CI setup**, never relying on an arbitrary preinstalled agent JDK.
- Use patched, traceable build images/containers.
- Verify test runtimes, annotation processors, bytecode agents, and analyzers alongside `javac`.
- Never enable preview globally just to make an IDE “accept Java 25,” because finalized features do not need preview.
- For frameworks like Spring Boot, verify the exact framework version's **JVM/Gradle/Maven support matrix** rather than inferring support from running a single `.java` file on JDK 25.

## 12. Building an Evidence-Based Compatibility Matrix

Never write a generic “JDK 25 supported” note. Maintain an evidence table backed by real project runs:

| Component | Environment Version | JDK Running Tool | JDK Compile/Test/Analyze | Outcome | Evidence / Follow-Up |
|---|---|---|---|---|---|
| JDK CLI | Fill version + vendor | 25 | 25 | PASS/FAIL | `java`, `javac`, `jar` |
| IDE / Java plugin | Fill stable version | IDE runtime may differ | Project SDK/Language Level 25 | PASS/FAIL | `Smoke25`, Run/Debug/Test |
| Gradle or Maven Wrapper | Fill version | JVM running wrapper | Toolchain 25, `--release 25` | PASS/FAIL | Version/Toolchain/Effective POM |
| Unit/integration tests | JUnit/test runner/plugin | Per build tool | Test runtime 25 | PASS/FAIL | Test counts, error logs |
| JaCoCo | 0.8.14+ or current maintained release | Agent on test runtime | Bytecode 69 | PASS/FAIL | Non-empty coverage report |
| PMD/Checkstyle | Version supporting standard Java 25 | Tool runtime per plugin | Parse Java 25 source | PASS/FAIL | Parse/ruleset reports |
| Sonar/SpotBugs/other agents | Actual version | Per tool | Java 25 syntax/bytecode | PASS/FAIL | Analyzer logs and reports |
| Production runtime | Vendor + patch | Java 25 | Target 25 artifact | PASS/FAIL | Startup, smoke tests, monitoring |

Never promote an **UNVERIFIED** cell to PASS just because a tool mentions Java or starts on JDK 25. If you have confirmed only that an analyzer launches without checking new syntax/bytecode yet, record: `TOOL_RUNTIME=PASS; JAVA_25_SOURCE=UNKNOWN; CLASS_69=UNKNOWN`.

### Evaluating Risk by Root Cause, Not Tool Count

Examples:

- Gradle 9.1+ and JDK 25 work, while the coverage plugin is outdated → **do not downgrade Gradle**; upgrade the coverage plugin.
- Compiler 25, test runtime 25, and JaCoCo pass, while the Sonar analyzer is unverified → you can trial JDK 25 on a branch/canary, without declaring production quality gates complete.
- IDE and build succeed, yet the container runtime is 21 → upgrade the runtime or deliberately lower the target; never ship major-69 class files onto runtime 21.
- Newer analyzer supports standard Java 25 while dropping Java 25 preview support → if your project uses no preview features, it still passes; never cling to legacy tools to keep unneeded preview features.

## 13. Practice Scenarios and Self-Check Exercises

### Exercise 1 — Multi-JDK Workstation

A laptop outputs `java --version = 25` yet `javac --version = 21`. In IntelliJ, Project SDK = 25, Gradle JVM = 21, and Gradle Wrapper = 8.14.

Identify **three separate settings** to inspect, explain why `javac --release 25` may fail from the terminal, and explain why Gradle Wrapper 8.14 is not confirmed by Gradle to run or provide toolchains for Java 25. Propose upgrading the wrapper and using verified toolchains rather than just editing `PATH`.

### Exercise 2 — IDE Succeeds While Analyzer Fails

`Smoke25.java` runs cleanly and unit tests pass, yet coverage reports `Unsupported class file major version 69`. Identify at least two possibilities from the stack trace, then describe how to verify JaCoCo version, bytecode parser, and coverage reports. Explain why lowering `--release` to 21 is not a valid fix when targeting Java 25 is an approved goal.

### Exercise 3 — Maven and Docker Runtime Mismatch

`mvnw verify` succeeds on JDK 25 with `maven.compiler.release=25`, yet a Java 21 container fails with `UnsupportedClassVersionError`. What must change in the runtime or target policy? Can changing `JAVA_HOME` on a developer laptop fix an already published container?

### Exercise 4 — Finalized Syntax Highlighted Red by IDE

An IDE recognizes `record` yet flags errors on `import module java.base;` and `void main()`. Outline a plan checking IDE/language-server version, compiler compliance, Project SDK, and `javac --release 25` to separate an outdated parser from real source errors. Is `--enable-preview` needed for these two constructs in Java 25?

### Exercise 5 — Source Analysis vs. Java 25 Runtime Support

A team sees that SonarQube Server **runs on JDK 25** and concludes every SonarJava version parses all Java 25 syntax. Explain why that conclusion is unwarranted, propose an analyzer smoke test, and describe what evidence to capture.

### Completion Criteria

This lesson is complete when you can:

1. Verify `java`/`javac` from the right JDK 25 and distinguish IDE, build daemon, compiler, test, and production JDKs.
2. Use **finalized Java 25 syntax** to verify editor/compiler language understanding without relying on old preview setups.
3. Configure Gradle Wrapper **9.1.0+** or compatible Maven/Compiler Plugin/Toolchains with explicit toolchain and `--release` declarations.
4. Run unit/integration tests, coverage, and static analyzers over Java 25 sources and bytecode, collecting non-empty reports rather than trusting exit codes alone.
5. Produce a per-component compatibility table containing versions, execution paths, outcomes, and CI evidence.
6. Never deploy classfile major **69** onto runtimes older than Java 25; maintain a lower `--release` when backward compatibility is still required.
7. Assess and report incompatible plugins clearly without falling back to unmaintained legacy tooling.

## 14. Official Documentation to Consult When Standardizing Environments

Consult these references when picking real versions, as IDEs and analyzers ship frequent updates:

- [Oracle — Java 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): finalized vs. preview features, `import module`, compact source files, and flexible constructors.
- [Oracle — JDK 25 `javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--enable-preview`, `--source`, and `--target`.
- [Oracle — JVM Spec Java SE 25](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-1.html): classfile major version 69.
- [IntelliJ IDEA — Supported Java versions and features](https://www.jetbrains.com/help/idea/supported-java-versions.html): Java language features and IDE versions.
- [Eclipse IDE](https://eclipseide.org/): maintained IDE/JDT releases and Java support.
- [VS Code Java language extension](https://github.com/redhat-developer/vscode-java): project JDK, language server runtime, and Java version support.
- [Gradle — Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Gradle 9.1.0 milestone for Java 25.
- [Gradle — JVM Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting compiler, test launcher, and `--release`.
- [Apache Maven Compiler Plugin — `--release`](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html): configuring build release.
- [Apache Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/index.html): JDK discovery/selection independent of the Maven JVM.
- [JaCoCo — Change History](https://www.jacoco.org/jacoco/trunk/doc/changes.html): 0.8.14 official Java 25 support and newer releases.
- [PMD — Java Language Support](https://pmd.github.io/pmd/pmd_languages_java.html): Java 25 from PMD 7.16.0, distinguishing preview.
- [Checkstyle — Release Notes](https://checkstyle.org/releasenotes.html): `import module` and compact source file fixes.
- [SonarQube — Java Analysis](https://docs.sonarsource.com/sonarqube-server/2026.1/analyzing-source-code/languages/java): language support matrix per SonarJava version; cross-check against server/scanner JVM requirements.
- [Oracle — JDK 25 Tool Specifications](https://docs.oracle.com/en/java/javase/25/docs/specs/man/index.html): `jdeps`, `jdeprscan`, `javap`, `jfr`, `jcmd`.

**Knowledge maintenance rule:** whenever a newer analyzer or IDE document updates support boundaries, prioritize documentation for the **exact version in use** alongside smoke-test evidence. Never attach preview flags to finalized Java 25 features, never treat superseded integration workarounds as mandatory, and never mistake “the tool launched” for complete Java 25 source/bytecode analysis support.
