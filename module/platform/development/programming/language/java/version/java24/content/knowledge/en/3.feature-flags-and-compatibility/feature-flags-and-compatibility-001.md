# Enabling Preview Features with `javac --enable-preview --release 24` and `java --enable-preview`

> **Topic:** Feature Flags and Compatibility in Java 24. This guide explains how to **reproduce and test JDK 24 preview features**, while clarifying how to migrate to a newer JDK. **As of November 29, 2026, JDK 24 is a non-LTS release that has reached the end of its regular update cycle**; it should only be used for study or controlled compatibility testing. For applications requiring long-term maintenance, prefer a JDK release line that still receives patches, such as **JDK 25 LTS**.

## 1. What Is Preview, and Why Is It Disabled by Default?

**Preview** is a status for features whose design, specification, and implementation are complete enough for developers to try out, but which are **not yet committed to becoming a permanent part** of the Java platform. In subsequent JDK releases, the feature may be refined, continue in preview, be finalized (*final*), or be withdrawn.

Commonly used flags have distinct responsibilities:

| Flag | Where Used | Effect |
| --- | --- | --- |
| `javac --enable-preview --release 24` | **Compiling with JDK 24 `javac`** | Allows source code to use preview features supported in **Java 24 itself**, while specifying target language/API level 24 |
| `java --enable-preview` | **Running with JDK 24 `java`** | Allows the JVM to load/run code that depends on **Java 24** preview features |
| `javac -Xlint:preview` | Compilation | Displays more detailed warnings about where preview features are used |
| `--release 24` | Compilation | Sets the target source code, bytecode, and platform API level to Java 24; **by itself it does not enable preview** |

**Both flags must be applied across the two stages**: the compiler must accept preview source code, and the runtime must enable preview to execute classes with preview dependencies. Enabling preview at compile time **does not automatically** enable it in the JVM of tests, IDEs, servers, or containers.

**Version note:** `--enable-preview` enables the preview features of **the JDK version currently in use**, not a universal switch that enables every feature that was ever in preview in any Java version. There is no general CLI flag to enable only a single preview JEP.

## 2. Which Features Actually Require Preview in JDK 24?

In Java SE 24, the **language/syntax preview features** include:

| JEP | Feature | Status **in Java 24** | Status to Note When Upgrading |
| --- | --- | --- | --- |
| **JEP 488** | Primitive Types in Patterns, `instanceof`, and `switch` | Second Preview | **Still preview in Java 27** (JEP 532, Fifth Preview); always check each release's specification |
| **JEP 492** | Flexible Constructor Bodies | Third Preview | **Final in Java 25** (JEP 513) |
| **JEP 494** | Module Import Declarations, e.g. `import module java.base;` | Second Preview | **Final in Java 25** (JEP 511) |
| **JEP 495** | Simple Source Files and Instance `main` Methods | Fourth Preview | **Final in Java 25** under the name *Compact Source Files and Instance Main Methods* (JEP 512); includes changes to I/O utility APIs |

JDK 24 also includes **preview APIs**, notably **Scoped Values (JEP 487, Fourth Preview)**, **Structured Concurrency (JEP 499, Fourth Preview)**, and **Key Derivation Function API (JEP 478, Preview)**. Preview APIs likewise require checking the exact specification, signatures, and enablement conditions of the release in use; **they are not stable production APIs by default**. For example, Scoped Values and the KDF API were finalized in JDK 25, whereas Structured Concurrency remains in preview in JDK 27.

Conversely, **`--enable-preview` is not needed merely to use** capabilities already released as standard features in JDK 24, such as **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)**, virtual thread improvements with `synchronized` (**JEP 491**), and **ML-KEM (JEP 496)** / **ML-DSA (JEP 497)** cryptography. **AOT Class Loading & Linking (JEP 483)** is a runtime capability with its own workflow/configuration flags, not a language preview feature. The **Vector API (JEP 489)** remains an *incubator module*, using `--add-modules jdk.incubator.vector`, which is different from preview.

**Long-term rule of thumb:** read the **JEP and API specification for the exact target runtime version**. A Java 24 preview label cannot be carried over unchanged as a preview label in Java 25, 26, or 27.

## 3. Hands-On: Compiling and Running a Java 24 Preview Feature

This example uses **Module Import Declarations (JEP 494)**, a preview syntax in Java 24 that became an official feature in Java 25. It is a good example for seeing the exact effect of the two flags.

### Step 1 — Verify You Are Using JDK 24

Run in the same terminal you will use to compile:

```sh
java --version
javac --version
```

For testing **Java 24 preview**, both must belong to **feature release 24**, such as `24.0.x`. If multiple JDKs are installed on the machine, check the actual executable paths:

```sh
# Linux/macOS
command -v java
command -v javac

# Windows PowerShell/CMD
where.exe java
where.exe javac
```

A `JAVA_HOME` variable pointing to JDK 24 is not enough to conclude those two commands use JDK 24; `PATH`, the IDE, or a toolchain may override it. In CI environments, pin the **vendor, build version, and operating system** so the test is reproducible.

### Step 2 — Create `Preview24Demo.java`

```java
import module java.base; // Preview in JDK 24 (JEP 494)

public class Preview24Demo {
    public static void main(String[] args) {
        List<String> topics = List.of("Java", "24", "preview");
        System.out.println(String.join(" ", topics));
    }
}
```

In this example, `java.util.List` can be used without `import java.util.List;`, because `import module java.base;` imports on demand the types exported from the `java.base` module. The `import module` syntax is the part that requires preview on JDK 24.

### Step 3 — Compile with Preview Enabled

```sh
javac --enable-preview --release 24 Preview24Demo.java
```

Expected result: `Preview24Demo.class` is created. `javac` may print a note that the code uses preview features. To see detailed warnings:

```sh
javac --enable-preview --release 24 -Xlint:preview Preview24Demo.java
```

To observe how the compiler reports errors, you can **intentionally** try the command without enabling preview:

```sh
javac --release 24 Preview24Demo.java
```

This last command is **expected to fail** on JDK 24 because `import module` is still preview syntax in that release. This is a negative test to confirm the feature truly depends on the flag.

### Step 4 — Run on JDK 24 with Preview Enabled

```sh
java --enable-preview Preview24Demo
```

Output:

```text
Java 24 preview
```

Once a `.class` file using preview has been compiled, running `java Preview24Demo` without `--enable-preview` will be rejected by the JVM when loading a class with preview dependencies. Likewise, **you cannot take a Java 24 preview class to JDK 25/26/27 and expect `--enable-preview` on the newer JDK to run it**.

### Quick Option for a Single Source File

JDK 24 supports **source-file mode**: the Java launcher compiles the source code in memory and runs it immediately.

```sh
java --enable-preview Preview24Demo.java
```

This approach is convenient for small code samples. For real-world projects, you should still use separate compile and test steps to control artifacts, compiler options, and dependencies.

## 4. Why Are Preview Classes Bound to an Exact Java Version?

Java 24 uses **class-file major version 68**. When a class depends on a preview feature of this version, the class file is marked with **minor version 65535** (`0xFFFF`). JVM class-loading rules reject preview classes from a **different version**, even if the runner has enabled preview on a newer JDK.

You can inspect the compiled example with `javap`:

```sh
javap -verbose Preview24Demo
```

Check the `major version` and `minor version` lines: a class using the preview syntax in the example typically shows **68** and **65535**. This is why a "build with JDK 24, run with JDK 25" setup cannot reuse preview bytecode as-is. **Recompile the source code with the target JDK**, address any API/syntax changes, and run the tests.

Distinguish this from a **normal Java 24 class** (no preview dependency): major 68, normal minor 0; a newer runtime can generally read older bytecode, **but you must still check libraries, changed APIs, and JVM flags**. A runtime older than Java 24 does not understand major 68 regardless of whether preview is enabled.

| Case | Expectation |
| --- | --- |
| JDK 24: `javac --enable-preview --release 24` + `java --enable-preview` | **Valid** for Java 24 preview features |
| JDK 24: `javac --release 24` with source using `import module` | **Compile error** because preview is disabled |
| JDK 24: running a preview class without `java --enable-preview` | **Class-loading error** |
| JDK 25+: re-running a `.class` built from JDK 24 preview | **Incompatible with old preview class**; must recompile |
| JDK 24: `javac --enable-preview --release 21` | **Not supported** to use Java 21 preview from JDK 24 compiler |
| JDK 25+: using `javac --enable-preview --release 24` to reproduce Java 24 preview | **Not supported**: preview only belongs to the compiler's current version |

**Do not confuse `--release` with `--enable-preview`:** `--release 24` locks the target Java level of the compilation; it does not resurrect a Java 24 preview feature on compiler 25 and does not make an artifact runnable on JDK 21.

## 5. Applying This in Maven and Gradle

In build tools, you must configure the **compiler**, the **test-runner JVM**, and the **application runtime JVM**. The examples below are for **JDK 24 learning/compatibility environments**, not a recommendation to build new production systems on JDK 24.

### Maven: `pom.xml`

In a project using a `maven-compiler-plugin` version that supports `enablePreview` (available since **3.10.1**), configure:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
    <maven.compiler.enablePreview>true</maven.compiler.enablePreview>
</properties>
```

Set JVM arguments for tests launched by Maven Surefire:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>--enable-preview</argLine>
    </configuration>
</plugin>
```

This is an **illustrative configuration snippet** for `<build><plugins>`, not a complete `pom.xml`. In a real project, **pin compatible plugin versions** and **merge** any existing `argLine` (for example coverage agents) to avoid accidentally removing other JVM arguments. For integration tests run by **Failsafe** or a separate runner, you must also pass `--enable-preview` to the corresponding JVM.

Verify Maven is using the right JDK:

```sh
mvn --version
mvn test
```

If Maven itself runs on a different JDK while the project selects a JDK via toolchains, verify the **JDK actually chosen by Maven Compiler Plugin**, rather than looking only at `mvn --version`.

### Gradle Kotlin DSL: `build.gradle.kts`

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(24))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
```

`toolchain` specifies JDK 24 for compiling/running the configured Java tasks; the Gradle version must **support running and managing toolchains with Java 24**. Separate tasks such as integration tests, code generators, or containerized runs still need their own JVM and arguments verified. With Gradle, you can verify via:

```sh
./gradlew test
./gradlew run
```

The `run` command is only available when the project configures the application plugin (or an equivalent `run` task). On Windows, use `gradlew.bat`.

## 6. Testing Preview Features Properly in IDEs, CI, and Deployment Environments

Each environment may spawn its own JVM process. A build system reporting "compilation succeeded" does not guarantee that tests or the deployed runtime have preview enabled.

| Context | What Must Be Configured / Verified |
| --- | --- |
| **Terminal** | `javac` and `java` from the same JDK 24; compile with `--release 24 --enable-preview`, run with `--enable-preview` |
| **IDE** | SDK/toolchain is JDK 24; language level is 24 preview; Run/Debug Configuration includes `--enable-preview` in VM options |
| **Unit tests** | Compiler for both main/test sources; JVM running JUnit/test runner has `--enable-preview` |
| **Integration tests** | Forked test JVM, auxiliary services, and test-launched environments use the right JDK/flags |
| **CI** | Pin JDK 24 for the pipeline reproducing 24 preview, print `java --version` and `javac --version`, and run required negative/positive checks |
| **JAR/container** | Entry point must use JDK 24 and place `--enable-preview` **before** `-jar` or the main class name |
| **Upgrade** | Clean build with the target JDK, check which previews became final or changed API, test on the target runtime, and remove unneeded flags |

Example of running a JAR that uses Java 24 preview features:

```sh
java --enable-preview -jar app.jar
```

Only use this line in a controlled JDK 24 reproduction environment. For long-term production deployments, **migrate** to a still-updated JDK, re-evaluate new preview statuses, and consider removing preview dependencies in critical components.

### Two-Way Testing

A minimal test suite should include:

1. **Positive compile:** preview code compiles with `javac --enable-preview --release 24`.
2. **Negative compile:** code with preview syntax is rejected if `--enable-preview` is omitted on JDK 24.
3. **Positive run:** preview artifact runs successfully with `java --enable-preview` on JDK 24.
4. **Negative run:** preview artifact is rejected if the JVM flag is omitted, verifying the preview dependency status.
5. **Migration check:** recompile **from source** on the target JDK, run unit/integration tests, and check for API and behavioral differences.

This is a useful methodology when writing educational documentation or evaluating upgrade readiness; do not turn running an unmaintained JDK 24 into an indefinite requirement of production pipelines.

## 7. Common Errors and How to Resolve Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Compiler reports preview features are disabled | Missing `--enable-preview` at **compile time** | Use JDK 24 compiler with `javac --enable-preview --release 24` |
| Compiler says preview is only supported for the current release | `--release` version differs from compiler version | Select the right JDK. For 24 preview, you must use **`javac` 24** |
| `UnsupportedClassVersionError` or message that preview feature is not enabled | Wrong JDK or JVM does not have preview enabled | Cross-check `java --version`, class-file version, and VM options |
| IDE builds fine, but `mvn test` / `gradlew test` fails | Test-runner JVM lacks the flag, or build and IDE use different JDKs | Configure the test runner and toolchain explicitly |
| Module import causes type name conflicts | `import module` can import multiple types with the same simple name | Use a single-type import or fully qualified class name to disambiguate |
| Moved to a newer JDK and preview syntax/API is invalid | Feature became final, was renamed, changed signature, or remains in preview | Read the target JDK spec, update source code, and perform a **clean build** |
| Want to use Stream Gatherers/ML-KEM and think preview must be enabled | Misunderstood the JEP's status | Use standard APIs/providers with a supporting JDK; only enable flags actually required |

Do not fix version errors by randomly adding `--enable-preview` to every command. First verify the **feature release**, **JEP status**, and **actual JDK of the failing process**.

## 8. Upgrading Java 24 Previews to Current JDKs

In the `import module java.base;` example, starting from **JDK 25**, the syntax is a **final** feature. When using **JDK 25 `javac`/runtime**, you can recompile the source:

```sh
# Run when both java and javac are JDK 25
javac --release 25 Preview24Demo.java
java Preview24Demo
```

`--enable-preview` is no longer needed **for the module import syntax itself**. This does not automatically apply to other features in the same project that remain in preview. To upgrade the entire project, review each JEP individually:

- **JEP 494**, **JEP 492**, **JEP 495**: became final in Java 25 (with JEP 495 renamed to Compact Source Files and changes to how `IO` is used).
- **JEP 488**: still preview in **Java 27**; if the application uses it, review Java 26/27 changes carefully and use preview on the exact target JDK.
- **Scoped Values**: API finalized in Java 25 (**JEP 506**); compare the target version's API before modifying code.
- **Structured Concurrency**: still preview in Java 27 (**JEP 533**); do not treat JDK 24 API signatures as a long-term contract.
- **KDF API**: finalized in Java 25 (**JEP 510**); check providers/algorithms before using in real security flows.

The practical roadmap should be: **identify previews in use → choose a supported JDK → diff JEPs/APIs → update code and build config → clean build → run comprehensive tests on target JDK → update deployment docs**. If a feature has been finalized, consider **removing `--enable-preview`** from build and runtime to avoid accidentally depending on other previews.

**Do not carry Java 24 preview `.class` files to newer versions:** this is a JVM class-format constraint, not a warning you can ignore.

## 9. Distinguishing Preview, Incubator, and Other JVM Options

Several capabilities associated with Java 24 are often loosely referred to as "enabling a flag", though their mechanisms differ:

| Category | Examples in JDK 24 | Switch or Access Mechanism | Meaning |
| --- | --- | --- | --- |
| **Language/VM preview** | `import module`, flexible constructor bodies, primitive patterns | `javac --enable-preview --release 24`; `java --enable-preview` | Not yet final; strictly tied to JDK 24 |
| **Preview API** | Scoped Values, Structured Concurrency, KDF API | Use exact JDK/spec; enable preview at compile/run per API docs | Signatures may change or become final |
| **Incubator module** | Vector API, `jdk.incubator.vector` | `--add-modules jdk.incubator.vector` per incubator instructions | API in an experimental module; not synonymous with preview |
| **Standard feature** | Stream Gatherers, Class-File API, ML-KEM/ML-DSA | Use appropriate API/provider; no preview flag needed | Official feature in JDK 24 |
| **Runtime configuration** | AOT Class Loading & Linking, GC, JVM tuning | Dedicated JDK/runtime arguments and workflows | Does not become preview just because it has CLI flags |

Even when API names stay the same, **production eligibility depends on a maintained JDK version**, security patch cadence, vendor support, and performance/stability testing.

## 10. Practice Checklist

Before concluding "preview is successfully enabled", verify:

- [ ] Verified that **both `java` and `javac` belong to JDK 24** for Java 24 tests.
- [ ] Confirmed **which JEPs are actually preview in the version being used**.
- [ ] Compiled with **`javac --enable-preview --release 24`**, not just `--release 24`.
- [ ] Runtime, IDE, JUnit, CI, container, and forked test processes receive `java --enable-preview` where needed.
- [ ] Checked bytecode, warnings, and at least one missing-flag case.
- [ ] Recorded exact JDK version, vendor, patch/build, download source, and support status.
- [ ] Prepared a plan to **recompile on a supported JDK** and remove preview dependencies that are no longer needed.

## Official References

- [Oracle Java 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): rules for `javac --enable-preview --release n` and `java --enable-preview`.
- [Oracle JDK 24 — `javac` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): `--release`, `--enable-preview`, `-Xlint:preview`.
- [Oracle JDK 24 — `java` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): running applications and source-file mode.
- [Oracle JDK 24 — `javap` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javap.html): inspecting class files with `-verbose`.
- [Oracle Java 24 — Language Changes Summary](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-summary.html): the four language previews and their corresponding JEPs.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): preview APIs, standard features, and incubators.
- [Oracle Java 27 — Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): status of features finalized or still in preview up to Java 27.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): Structured Concurrency preview and new features.
- [Java SE 24 & JDK 24 — ClassFile API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html): Java 24 major version and `PREVIEW_MINOR_VERSION`.
- [Maven Compiler Plugin — `enablePreview`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): `maven.compiler.enablePreview` property.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): compiler, test, and run JVM flags.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): non-LTS/LTS lifecycles for choosing a runtime that still receives patches.
