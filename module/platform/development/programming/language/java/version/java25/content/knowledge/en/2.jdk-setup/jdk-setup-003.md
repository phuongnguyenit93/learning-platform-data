# Managing Multiple JDKs and Synchronizing Versions Across Workstations, IDEs, and CI

## 1. Problem Statement and Goals

Within a development team, a workstation may have **JDK 17, 21, and 25** installed side by side. One project still runs on Java 21, while a new project wants to take advantage of Java 25. Having all three JDKs installed does not guarantee environments run the intended version: the terminal might invoke Java 25, Maven might run on Java 21, Gradle on Java 17, the IDE might pick another runtime, and CI might default to the runner's preinstalled JDK. Failures often surface only during compilation, testing, or deployment.

The lesson **Managing Multiple JDKs and Synchronizing Versions Across Workstations, IDEs, and CI**, in the **JDK 25 Setup** chapter, guides you in establishing a verifiable version contract. It forms the foundation of the **JAVA_VERSION_JAVA25** path so you can practice Java 25 capabilities that remain relevant in modern development—such as compact source files, module imports, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT cache, and JFR. Those topics only work reliably once the **compiler and executing JVM** are verified.

**Java 25 is an LTS release line** actively supported by current vendors. Java 25 is not necessarily the latest Java feature release at the time you read this; selecting an LTS release depends on application requirements and organizational update policies. This lesson uses only actively maintained JDK management practices—not Java 8-specific mechanisms or discontinued tools.

After completing this lesson, you will be able to:

1. Distinguish JDK on `PATH`, `JAVA_HOME`, the build tool launcher JVM, compilation toolchain, test runtime, and deployment runtime.
2. Select JDK 25 per project without breaking Java 17/21 projects.
3. Configure Java Toolchains in Gradle or Maven to avoid machine-specific assumptions.
4. Synchronize Project SDK, Gradle/Maven JVM, and Run Configurations in your IDE.
5. Configure GitHub Actions to select JDK 25 explicitly, log verification details, and avoid drifting onto a newer major release.
6. Diagnose JDK mismatches, class file version errors, and build tool incompatibilities.

## 2. Six Version Layers to Control

| Layer | Role | How to Verify |
| --- | --- | --- |
| **Installed JDKs** | Inventory of JDKs by vendor, patch, OS, and CPU architecture. | Install directories, SDK manager, Gradle `javaToolchains`. |
| **Shell Java** | The `java` and `javac` commands resolved by the terminal. | **java --version**, **javac --version**, path lookup commands. |
| **Build launcher JVM** | JVM executing Maven or the Gradle daemon. | **./mvnw -version**, **./gradlew --version**. |
| **Compilation toolchain** | JDK that actually compiles and provides platform APIs. | Gradle Java Toolchains or Maven Toolchains, compiler logs. |
| **Test / IDE Run JVM** | JDK executing tests or the app from IDE/build. | Print `Runtime.version()` and `java.home` inside the process. |
| **CI / container runtime** | Runner JDK, build image, and deployment image. | Workflow logs, image metadata, and application logs. |

~~~mermaid
flowchart TD
    A["Machine with JDK 17 / 21 / 25"] --> B["Terminal: PATH + JAVA_HOME"]
    A --> C["IDE: SDK / Run JDK"]
    A --> D["Maven / Gradle toolchain"]
    B --> E["Build launcher JVM"]
    D --> F["Compiler + test launcher"]
    E --> F
    C --> G["IDE Run"]
    F --> H["Artifact: JAR / class"]
    H --> I["CI or deployment runtime"]
~~~

**`JAVA_HOME` is not the sole contract.** It selects the default JDK for many tools, but it does not automatically override Gradle toolchains, Maven toolchains, or Run Configurations pinned to a different path. The JVM running Maven/Gradle may differ from the JVM used for `JavaCompile`, tests, or the running application.

Java 25 produces **class file major version 69**. Compiling Java 25 bytecode and running it on JVM 21 triggers **`UnsupportedClassVersionError`**. To run on Java 21, you must compile targeting Java 21 APIs and bytecode; changing `JAVA_HOME` on the deployment host cannot make Java 25 bytecode backward-compatible.

## 3. Locking Down a Project JDK 25 Policy

The team should agree on an explicit configuration:

| Property | Example | Decision |
| --- | --- | --- |
| Java feature version | **25** | Language/API level the project intends to use. |
| Distribution | **Eclipse Temurin** | Team-verified JDK vendor. |
| Compiler release | **25** | Java 25 language features, platform APIs, and bytecode. |
| Build tool | Gradle supporting Java 25 or Maven with compatible compiler/toolchains | Do not rely on whatever random Gradle/Maven happens to be preinstalled. |
| Patch/build | Tested 25.0.x release | Record full details at release time for traceability. |
| CI | Java 25, explicit vendor | Runners must never auto-select the latest major version. |
| Runtime | Java 25-compatible JVM | Hosts/containers must not run a JDK older than the bytecode. |

Set **major=25** to align with platform requirements while applying vendor **security patches** in a controlled way. A floating **25** setting can pull newer patches in future runs; when exact artifact reproducibility is needed, record **vendor, full version, build, architecture, and image digest**. Avoid freezing permanently on an old patch, which leaves security fixes behind.

Other OpenJDK distributions—such as Amazon Corretto, Azul Zulu, Microsoft Build of OpenJDK, Oracle JDK, and BellSoft Liberica—have distinct support policies, licenses, and packaging. Same Java feature 25 does not guarantee identical vendor builds; if production runs a specific vendor, test on that vendor.

## 4. Installing Side-by-Side and Selecting JDKs in the Terminal

### 4.1. Installing from Verified Sources

For example, use **Eclipse Temurin 25 LTS** from [Adoptium Releases](https://adoptium.net/temurin/releases). Choose the right **JDK** for Windows/macOS/Linux and x64/arm64, and verify checksums/signatures per vendor or package manager guidance. Keep JDK 17, 21, and 25 in separate directories without removing versions needed by other projects.

### 4.2. Windows PowerShell

Suppose JDK 25 is installed at **C:\Java\jdk-25**. Substitute your actual path:

~~~powershell
$env:JAVA_HOME = 'C:\Java\jdk-25'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"

java --version
javac --version
where.exe java
where.exe javac
Get-Command java -All
~~~

**`JAVA_HOME`** must point to the JDK root folder, not **`bin`**. Modifying variables via **`$env:`** applies only to the current PowerShell process and child processes. If an older Java path still precedes it in `PATH`, **`where.exe`** helps reveal the culprit. Avoid repeatedly prepending `bin` folders to `PATH`; use a consistent per-project JDK switching convention.

### 4.3. Linux and macOS

Bash/Zsh example on Linux:

~~~bash
export JAVA_HOME=/opt/jdks/jdk-25
export PATH="$JAVA_HOME/bin:$PATH"

java --version
javac --version
command -v java
~~~

For JDKs registered on macOS:

~~~bash
/usr/libexec/java_home -V
export JAVA_HOME=$(/usr/libexec/java_home -v 25)
export PATH="$JAVA_HOME/bin:$PATH"
java --version
~~~

Paths depend on the installation method. Do not use **`/usr/libexec/java_home`** on Linux. On Linux machines with **`update-alternatives`**, changing system-wide defaults can affect other software; per-project or per-shell JDK selection is usually easier to control.

### 4.4. SDKMAN! and Per-Project Config Files

On Unix-like systems, **SDKMAN!** is an actively maintained option for managing multiple JDKs. Example:

~~~bash
sdk list java
sdk install java ID_JAVA_25_TEMURIN
sdk use java ID_JAVA_25_TEMURIN
sdk current java
~~~

**`ID_JAVA_25_TEMURIN`** is a placeholder; replace it with the real identifier shown by **`sdk list java`** at install time. Create a **`.sdkmanrc`** file at the project root:

~~~properties
java=ID_JAVA_25_TEMURIN
~~~

Inside the project directory:

~~~bash
sdk env
java --version
~~~

**`sdk use`** switches the current terminal session; **`sdk env`** reads the project configuration. Automatic download/switching upon entering a directory depends on SDKMAN settings and repository trust. `.sdkmanrc` helps SDKMAN users, but **does not replace build toolchains or CI configuration**.

## 5. Verifying Which Java Actually Runs

In the terminal:

~~~bash
java --version
javac --version
~~~

In Bash/Zsh also inspect **`echo "$JAVA_HOME"`**, or **`$env:JAVA_HOME`** in PowerShell. **`java`** and **`javac`** should share the same feature version when compiling directly from the shell. If **`javac`** is missing, the machine may lack a full JDK package.

Create a tiny diagnostic program to run from the terminal, IDE, and CI:

~~~java
public class JdkCheck {
    public static void main(String[] args) {
        System.out.println("version = " + Runtime.version());
        System.out.println("feature = " + Runtime.version().feature());
        System.out.println("java.home = " + System.getProperty("java.home"));
        System.out.println("java.vendor = " + System.getProperty("java.vendor"));
        System.out.println("os.arch = " + System.getProperty("os.arch"));
    }
}
~~~

Save as **`JdkCheck.java`** for the exercise and run:

~~~bash
java JdkCheck.java
~~~

Source-file mode of **`java`** remains a supported mechanism. If the terminal prints **`feature=25`** while the IDE Run button prints **`feature=21`**, the issue lies in the **Run Configuration / execution JDK**. Process logs are far more reliable evidence than guessing from an IDE SDK icon.

## 6. Gradle: Java 25 Toolchain and the JVM Running Gradle

### 6.1. Choosing a Compatible Gradle Version

Per the [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html), **Java 25 is officially supported as a toolchain and as the JVM running Gradle starting in Gradle 9.1.0**. Upgrade the **Gradle Wrapper** to a version compatible with Java 25 and your plugins (Spring Boot, Kotlin, etc.) before running Gradle on JDK 25. Do not expect an older Gradle version to work smoothly merely because `java` was switched to 25.

Inspect using the project wrapper:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
~~~

On Windows use **`gradlew.bat`** if your shell cannot invoke **`./gradlew`**. **`--version`** reports the JVM running Gradle; **`javaToolchains`** lists JDKs discovered by Gradle as toolchains. Those two JVMs can validly differ.

### 6.2. build.gradle.kts

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
        // To lock vendor as well, you can add:
        // vendor = JvmVendorSpec.ADOPTIUM
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
~~~

**Java Toolchains** pick the matching JDK for supported Java tasks like compile, test, and javadoc. **`--release 25`** instructs the compiler to enforce Java 25 language level, bytecode, and public Java APIs. If shipping a library that still runs on Java 21, a team may use toolchain 25 with **`release=21`**; in that case, the code must not use Java 25-only APIs or syntax incompatible with Java 21.

Gradle auto-detects locally installed JDKs. Auto-downloading a missing JDK 25 works only if a **toolchain download repository/resolver** is configured; never assume an offline build can download a JDK. Verify with **`./gradlew -q javaToolchains`**.

When the Gradle daemon retains stale state after switching JDKs:

~~~bash
./gradlew --stop
./gradlew --version
./gradlew -q javaToolchains
./gradlew test
~~~

Do not use **`org.gradle.java.home`** as a substitute for a compiler toolchain if you want portable builds: it mainly controls the JVM running Gradle and tends to embed user-specific paths. Some third-party tasks may not honor toolchains automatically; check your actual plugins.

### 6.3. build.gradle (Groovy DSL)

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
}
~~~

Choose only the **single DSL** used by your project—do not create both files.

## 7. Maven: Compiler Release and JDK Toolchains

Inspect the JVM running Maven:

~~~bash
./mvnw -version
~~~

In **`pom.xml`**, declare the compiler release for a Java 25 project:

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
~~~

**`maven.compiler.release=25`** only instructs the compiler on target classes/APIs; it **does not install JDK 25**. If Maven runs on JDK 21 without selecting a 25 toolchain, it can fail with **`release version 25 not supported`**.

### 7.1. Discovering JDK 25 with Maven Toolchains Plugin

Starting in Maven Toolchains Plugin **3.2.0**, the **`select-jdk-toolchain`** goal can discover JDKs on the machine without requiring a hand-written **`toolchains.xml`**. Example with plugin **3.3.0** (placed inside an existing project POM):

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
    <toolchain.jdk.version>[25,26)</toolchain.jdk.version>
</properties>

<build>
    <plugins>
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
        </plugin>
    </plugins>
</build>
~~~

**`[25,26)`** selects any JDK in the 25 line, including JDK 25 patches. Ensure your compiler plugin version supports this release target. Run:

~~~bash
./mvnw org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
./mvnw -version
./mvnw verify
~~~

If **`./mvnw -version`** prints Java 21 while Toolchains selects JDK 25 for compilation, that **can be completely valid**: one is the JVM running Maven, the other is the build JDK. Inspect toolchain/compiler logs and test JVMs separately. Not every Maven plugin automatically respects the selected toolchain; plugins that fork JVMs may need separate configuration.

### 7.2. Declaring toolchains.xml Under Organizational Policy

When not using discovery or when explicit manual control is required, use **`~/.m2/toolchains.xml`** in each user's environment:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>25</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/jdk-25</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

The path above is illustrative; specify the real JDK location and configure the **`toolchain`** plugin goal in Maven to consume it. **Never commit machine-specific paths into a shared POM.** For new projects, modern plugin discovery reduces configuration drift.

## 8. IDE: Project SDK, Build JVM, and Run Button

### 8.1. IntelliJ IDEA

Verify the following settings:

1. **Project Structure → Project SDK**: select the registered JDK 25; set the language level appropriately if the project uses Java 25 syntax.
2. **Project Structure → Modules**: check each module SDK in multi-module Java projects.
3. **Settings → Build, Execution, Deployment → Build Tools → Gradle → Gradle JVM**: controls the JVM running Gradle inside the IDE. The Java toolchain in the build script still governs the compiler when configured.
4. For Maven, check the JVM used by the IDE's **Maven Runner/Importer**, along with compiler release and toolchain settings in the POM.
5. **Run/Debug Configurations**: select a Java 25 runtime for apps/tests using Java 25.
6. IDE integrated terminal: run **`java --version`**, **`./gradlew --version`**, or **`./mvnw -version`**; never assume the terminal and Run button use the same JVM.

**You do not need to replace the internal JVM running IntelliJ IDEA itself** just to target Java 25 in a project. The IDE simply needs to be a version that supports Java 25, with Project SDK, Run, and build settings configured correctly.

### 8.2. Eclipse and VS Code

In **Eclipse**, inspect **Preferences → Java → Installed JREs**, Project build path, and compiler compliance; ensure the IDE's JDT version recognizes Java 25. For Maven/Gradle integration, also check the JVM used by the build tool and test runner.

In **VS Code**, run **Java: Configure Java Runtime** to inspect project JDKs; when managing multiple versions, configure **`java.configuration.runtimes`**. Confirm the Java extension supports Java 25, and verify the integrated terminal, Maven/Gradle, and Run/Debug configs. The language server's own JDK does not determine every build/test JVM.

### 8.3. IDE Consistency Table

| Location | Target for a Java 25 Application |
| --- | --- |
| Project SDK / language level | Understands Java 25 syntax and APIs. |
| Compiler toolchain | Uses JDK 25 and `--release 25`. |
| Test runner | JVM 25 when tests require Java 25 features. |
| App Run/Debug | Java 25, not an old runtime 21 saved in an existing config. |
| Build tool launcher | A JDK supported by the Maven/Gradle version; may differ from toolchain. |
| IDE itself | Actively updated IDE version with Java 25 support. |

## 9. CI: Selecting Java 25 Explicitly Instead of Relying on the Runner

**`actions/setup-java@v6`** supports Java 25, multiple distributions, PATH/JAVA_HOME setup, and Maven Toolchains. Example GitHub Actions workflow for a Maven project:

~~~yaml
name: Java 25 CI

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '25'
          cache: maven
      - name: Verify selected JDK
        run: |
          java --version
          javac --version
          echo "JAVA_HOME=$JAVA_HOME"
          ./mvnw -version
      - name: Build and test
        run: ./mvnw --batch-mode verify
~~~

For Gradle, use the same `setup-java` step with **`cache: gradle`** and run:

~~~yaml
- name: Build and test with Gradle
  run: |
    java --version
    javac --version
    ./gradlew --version
    ./gradlew -q javaToolchains
    ./gradlew test --no-daemon
~~~

This is a **replacement step**, not a complete Gradle workflow. When running Gradle on JDK 25, the wrapper must be **Gradle 9.1.0+** and compatible with project plugins. On self-hosted runners, confirm the runner version supports the action's runtime.

**`java-version: '25'`** selects the 25 branch and may pick up newer patches on future runs. When exact release reproducibility is required, record or pin the full verified JDK build and update on a security cadence. Never use **`java-version: latest`**, as it can jump to another major version. In organizations with strict supply-chain requirements, pin GitHub Actions to **verified full commit SHAs** or an approved lockfile policy; version tags in examples are for readability.

**Do not create arbitrary Java 17/21/25 test matrices.** If an artifact is compiled with **`--release 25`**, Java 21 cannot execute it. Add older runtimes to the CI matrix only when the app/library genuinely supports those runtimes and compiles to a compatible API target.

## 10. Syncing with Containers and Deployments

A green CI pipeline does not prove production runs JDK 25. Verify:

- **Build image** uses JDK 25 or its toolchain actually resolves JDK 25.
- **Runtime image** uses Java 25 compatible with the bytecode; if stripped down with **`jlink`**, all required modules remain included.
- **OS/architecture** of the image matches the deployment CPU, especially for native dependencies or multi-architecture builds.
- Base images come from trusted sources with security patches applied; for reproducibility, record the **image digest** alongside the tag.
- Startup logs or in-container checks output **`Runtime.version()`**, **`java.vendor`**, and **`java.home`**.

If a build emits class file major 69 while the runtime image contains Java 21, failure may surface only when the container starts. Conversely, running JVM 25 on release-21 bytecode can work, though release-21 code cannot use Java 25-only APIs.

For JDK upgrades, record **artifact provenance**: source commit, toolchain/release, vendor/version/build, test reports, dependency lock/BOM, container digest, and runtime configuration. Toolchains do not automatically lock all dependencies or plugin versions.

## 11. Diagnosing JDK Mismatch Errors

| Symptom | Likely Cause | Check and Resolution |
| --- | --- | --- |
| `java` is 25, `javac` is 21 | `PATH` contains multiple JDKs in the wrong order. | `where.exe java`/`javac` or `command -v`; adjust `JAVA_HOME`/`PATH`. |
| Maven reports **release version 25 not supported** | Compiler uses older JDK; Toolchains did not select JDK 25. | `./mvnw -version`, toolchain and compiler logs. |
| Gradle fails to run on Java 25 | Gradle wrapper is too old. | Upgrade to a compatible Gradle, 9.1.0+ for Java 25. |
| Gradle reports **No matching toolchains found** | JDK 25 not installed or auto-provision resolver not configured. | `./gradlew -q javaToolchains`; install or configure JDK. |
| IntelliJ understands syntax, Run throws `UnsupportedClassVersionError` | Run Configuration uses JVM 21/17. | Print `Runtime.version()` inside the running app. |
| Terminal build PASS, IDE Build FAIL | IDE uses a different JVM or Gradle/Maven toolchain. | Compare IDE settings and `--version` in each environment. |
| CI results change on rerun | `java-version: 25` picked up a newer patch or runner image changed. | Log full version/build and manage update cadence. |
| CI PASS, container FAIL | Runtime image is older than artifact class files. | Check `java --version` in image and class file major version. |
| Java 25 code won't compile though shell is 25 | Low compiler release, old IDE/plugin, or build tool picks another JDK. | Check `--release`, toolchain, and Java 25 support. |
| Preview feature fails to run | Missing preview flag or version mismatch; feature not yet finalized. | Use `--enable-preview` only if that specific Java 25 feature is still in preview. |

**Quick evidence bundle:** `java --version`, `javac --version`, Maven/Gradle `--version`, selected toolchain, and `Runtime.version()` from the running app/test. Checking just one value in the shell is never enough to prove environments are synchronized.

## 12. Team Workflow with Both Java 21 and Java 25 Projects

1. **Define requirements:** does Project B actually need Java 25 APIs/syntax, or only to run on JVM 25? This drives compiler release and runtime matrices.
2. **Select distribution:** use a verified vendor, specifying major 25 and patch policy.
3. **Install side by side:** retain JDK 21 for Project A and JDK 25 for B; switch per terminal/project with appropriate tools.
4. **Set the build contract:** Gradle Java Toolchain 25 or Maven Toolchains 25; compiler release matching the target.
5. **Align the IDE:** Project SDK, build launcher, test launcher, and Run Configuration; run `JdkCheck.java`.
6. **Manage wrappers:** commit Maven/Gradle Wrappers to the repo; verify wrapper compatibility with JDK and plugins before upgrading.
7. **Select JDK in CI:** declare Java 25 and vendor explicitly, printing versions before test steps.
8. **Verify deployment:** build image, runtime image, CPU, and runtime JDK must align.
9. **Apply security updates:** test patch upgrades, record versions/builds, and keep a rollback path.
10. **Re-verify:** after any JDK upgrade, run the same checklist locally, in the IDE, in CI, and in containers.

### Pull Request Checklist Template

| Component | Expectation | Actual Evidence |
| --- | --- | --- |
| Local terminal java / javac | Java 25 | Saved output. |
| Gradle/Maven launcher | JVM supported by build tool | `--version` output. |
| Compiler toolchain | JDK 25 | Toolchain selection log. |
| Compiler release | 25 | POM/Gradle task settings. |
| IDE Run and tests | Java 25 | `Runtime.version()` and test report. |
| GitHub Actions | Java 25, explicit vendor | Job workflow log. |
| Docker/runtime | Java 25 | Startup log + image digest. |
| Security patch | Verified release | Vendor + full version/build. |

Never mark an item PASS merely because a value appears in a config file: require **evidence from the actually executing process**.

## 13. Exercises and Self-Check

**Exercise A:** Install JDK 21 and JDK 25 side by side. Set the terminal to 25 while temporarily setting IDE Run to 21. Run `JdkCheck.java` both ways, record the difference, fix the IDE configuration, and confirm both run 25.

**Exercise B:** Using a Gradle version supporting Java 25, run the Gradle launcher on a supported JVM while building with toolchain 25. Compare **`./gradlew --version`**, **`./gradlew -q javaToolchains`**, and `Runtime.version()` inside a test.

**Exercise C:** Configure Maven Compiler `release=25` and Maven Toolchains selecting **`[25,26)`**. Capture compiler/toolchain logs. On an experimental branch, temporarily remove the toolchain while running Maven on an older JDK launcher to observe the error, then restore the proper config.

**Exercise D:** Create a GitHub Actions workflow selecting Temurin 25, run tests, and save `java`/`javac`/build tool versions. Compare CI patch/build against local, and draft a safe patch update plan.

**Exercise E:** Compile an application with release 25 and run it on runtime 25; analyze why runtime 21 cannot execute Java 25 bytecode. To use Java 25 features, stick to APIs/features officially supported in the target release rather than enabling preview by default.

**Questions:**

1. Why does `JAVA_HOME=JDK25` not prove the IDE and Maven are both using JDK 25?
2. When does the JVM running Gradle differ from the `JavaCompile` toolchain?
3. What does `--release` enforce that `sourceCompatibility` and `targetCompatibility` alone do not guarantee?
4. Why can CI's Java 25 patch differ from your local workstation even when both specify major 25?
5. How do Maven Toolchains differ from `maven.compiler.release`?
6. What does `UnsupportedClassVersionError` with major 69 indicate?
7. Why should you avoid using `latest` or `--enable-preview` across every Java 25 project?
8. What evidence lets a reviewer confirm that IDE, CI, and production all run the intended version?

## 14. Official References

- [Eclipse Temurin Releases](https://adoptium.net/temurin/releases) — download JDK 25 LTS by OS, architecture, and patch.
- [Gradle Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — check Gradle versions supporting Java 25.
- [Gradle Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — declare, detect, and provision JDKs for builds.
- [Apache Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/) — select a JDK independent of the JVM running Maven.
- [Maven JDK Discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html) — how JDKs are discovered and constrained by version.
- [GitHub Actions setup-java](https://github.com/actions/setup-java) — configure Java 25, PATH/JAVA_HOME, and multiple JDKs in workflows.
- [SDKMAN! Usage](https://sdkman.io/usage/) — switch JDKs per terminal and per project.

These references are maintained across releases; when upgrading JDKs or build tools in the future, always verify instructions matching your active versions. Never retain an out-of-support patch or installation steps tailored to legacy Java releases.

**Deliverables:** inventory of installed JDKs, Java 25 toolchain config, terminal/IDE/test verification outputs, explicit JDK selection in the CI workflow, and runtime/container JDK evidence. Once all six version layers are aligned and verified, your team can adopt Java 25 in modern projects while maintaining older Java projects on the same machine.
