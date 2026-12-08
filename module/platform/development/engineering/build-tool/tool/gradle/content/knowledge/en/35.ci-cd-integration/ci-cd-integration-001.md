# Using Consistent Wrapper, JDK, and Toolchains on CI Machines with Gradle

## 1. Problem Statement and Goals in CI/CD Integration

A Java project may result in `BUILD SUCCESSFUL` on a laptop yet fail in GitHub Actions, GitLab CI, or Jenkins. Often the cause does not lie in the Java source: the developer runs Gradle 8.x while CI uses Gradle 9.x; the laptop runs JDK 21 while CI runs JDK 17; the compiler is JDK 17 while the `test` process uses a different JDK; or CI downloads a Gradle distribution whose checksum is unverified.

**A reliable, reproducible CI/CD pipeline must specify at least three version layers:**

1. **Gradle distribution** — the build tool version, pinned in the **Gradle Wrapper**.
2. **Gradle runtime JVM** — the JDK used to launch the Gradle client/daemon and run build logic/plugins.
3. **Java toolchains** — the JDK/compiler/launcher used by tasks such as `compileJava`, `test`, `javadoc`, and `JavaExec`.

These three layers are related, but **they are not the same thing**. A stable pipeline needs to pin/describe the appropriate layers, check compatibility, and pass differing parameters only intentionally.

In this lesson, we build a **Java 17 application** with Gradle **Groovy DSL** using:
- **Gradle 8.14.3** Wrapper, with a distribution ZIP SHA-256 verified from the Gradle checksums page.
- CI runtime JDK as **Eclipse Temurin 17**.
- Java toolchain requiring **Java 17, vendor ADOPTIUM**.
- `options.release = 17` for `javac` to constrain the Java API/bytecode target.
- A JUnit 5 test that actually verifies the test JVM runs on Java 17.
- A GitHub Actions workflow using the Wrapper instead of a preinstalled Gradle on the runner.
- A GitLab CI variant and corresponding principles for Jenkins/containers.

The version numbers here are a **concrete, fixed example so learners can reproduce them**; it does not mean every project must use Gradle 8.14.3 or that it is the latest Gradle release. When updating toolchains, you must check the compatibility matrix and upgrade with testing.

### 1.1. What You Will Be Able to Do

- Explain `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, and `gradle-wrapper.properties`.
- Understand `distributionUrl`, `distributionSha256Sum`, and how to verify Wrapper JAR integrity.
- Distinguish `JAVA_HOME`, PATH, Gradle client JVM, Gradle daemon JVM, `org.gradle.java.home`, and daemon JVM criteria.
- Apply `java { toolchain { languageVersion = JavaLanguageVersion.of(17) } }` and pin the vendor when needed.
- Distinguish `java.toolchain` from `sourceCompatibility`, `targetCompatibility`, and `options.release`.
- Diagnose `No matching toolchains found`, `UnsupportedClassVersionError`, Java compiler mismatch, Wrapper download errors, and CI cache poisoning.
- Write and run a complete Java 17 project + CI YAML, verifying the application stdout.
- Design caching, release pipelines, and Gradle/JDK upgrades without breaking consistency.

## 2. Three Version Layers: Execution Flow Diagram

~~~text
CI job / Developer shell
     |
     | JAVA_HOME or java on PATH
     v
./gradlew (or gradlew.bat)
     |
     | Reads gradle/wrapper/gradle-wrapper.properties
     | Downloads/selects pinned Gradle distribution
     v
Gradle client JVM ---- sends request ----> Gradle daemon JVM
                                              |
                                              | Configures Gradle build
                                              | Selects Java toolchain
                                              v
                                      JavaCompile / Test / Javadoc
                                              |
                                              | JDK 17 selected
                                              v
                                      Java class files / reports
~~~

**Gradle Wrapper** selects **which Gradle version** runs. It does not automatically guarantee CI has JDK 17 or that the project's compiler runs on Java 17.

**`JAVA_HOME`** usually determines the JVM that launches the Wrapper/client. Without daemon JVM criteria or `org.gradle.java.home`, the daemon typically uses the corresponding JVM; however, it can differ when separate configurations, an IDE, or a matching existing daemon are involved.

**Java toolchain** determines the JDK for compile/test/javadoc Java tasks. It can be a different JDK from the JVM running Gradle, if configured intentionally.

### 2.1. Comparison Table

| Component | Where Configured | Impact |
| --- | --- | --- |
| Gradle distribution | `gradle-wrapper.properties` | Gradle APIs, plugin compatibility, task behavior |
| Wrapper bootstrap JVM | `JAVA_HOME` or `java` on PATH | Runs `gradle-wrapper.jar`/client |
| Gradle daemon JVM | `JAVA_HOME` by default; `org.gradle.java.home` or daemon JVM criteria when configured | Build scripts, plugins, Gradle runtime |
| Java compiler JDK | `java.toolchain`/`JavaCompiler` | `compileJava`, compiler APIs, bytecode |
| Test launcher JDK | Java toolchain/`Test.javaLauncher` | JVM running JUnit/test code |
| JavaExec launcher | `JavaExec.javaLauncher` or application plugin integration | JVM running Java application/process |
| Bytecode/API target | `options.release` | Java API/classfile level that source code may use |
| JUnit/tool dependency versions | `dependencies`/locks/catalog | Test implementation/classpath, does not change Gradle/JDK |

**Note:** using the same Java major version does not necessarily produce byte-for-byte identical output if the JDK patch, vendor, OS, locale, timezone, dependencies, or code generation tools differ. "Consistency" here has multiple levels: major/vendor, patch build, container digest, and complete inputs.

## 3. Gradle Wrapper: The Gradle Version Bundled with Source Code

### 3.1. Four Files to Commit

~~~text
project-root/
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

- `gradlew`: shell script for Linux/macOS/Unix-like systems.
- `gradlew.bat`: Windows batch script.
- `gradle-wrapper.jar`: bootstrap logic that downloads/runs the Gradle distribution.
- `gradle-wrapper.properties`: distribution URL, checksum, and several network/cache settings.

**Commit all four files**, including `gradle-wrapper.jar`. The Wrapper JAR is not an output from `build/` to be excluded from Git; it is a bootstrap component generated by Gradle and must be reviewed/verified.

### 3.2. Why Must CI Run `./gradlew` Instead of `gradle`?

~~~bash
./gradlew build
~~~

uses the Gradle version declared in the repository.

~~~bash
gradle build
~~~

uses whatever Gradle happens to be preinstalled on the runner/PATH. If the CI image upgrades `gradle` while the repository does not change, the build can unexpectedly change behavior.

**Rule:** in scripts, pipelines, READMEs, and release workflows, use the Wrapper. Only use the `gradle wrapper` command from a preinstalled Gradle **when initially creating the Wrapper** and after verifying the installation source; afterward, use `./gradlew`.

### 3.3. Sample `gradle-wrapper.properties` with a Real Checksum

Example pinned at **Gradle 8.14.3**:

~~~properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip
distributionSha256Sum=bd71102213493060956ec229d946beee57158dbd89d0e62b91bca0fa2c5f3531
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
~~~

The SHA-256 above is the **official checksum of the Gradle 8.14.3 binary-only ZIP**, not a placeholder value or the checksum of `-all.zip`. You can verify it at [Gradle distribution checksums](https://gradle.org/release-checksums/). The `\` in `https\://` is Java `.properties` file escape syntax.

**Never reuse this checksum for another version**: if you change `distributionUrl` to 8.14.4, 9.x, or `-all.zip`, you must obtain the corresponding checksum for that exact ZIP.

- `distributionUrl`: downloads the exact `gradle-8.14.3-bin.zip`.
- `distributionSha256Sum`: rejects a ZIP with a mismatched hash when the Wrapper performs a fresh download.
- `distributionBase`/`distributionPath`: where the distribution is unpacked.
- `zipStoreBase`/`zipStorePath`: where the ZIP is stored.
- `validateDistributionUrl`: validates the URL during Wrapper creation/update, does not replace the checksum.
- `networkTimeout`: download timeout, unrelated to dependency resolution.

`-bin.zip` is smaller than `-all.zip` because it does not contain Gradle's full source/documentation; typical CI setups should use `-bin.zip`.

### 3.4. Generating the Wrapper with the Standard Command

When a Wrapper does not yet exist, on a machine with a **trusted installed Gradle** that supports the options:

~~~bash
gradle wrapper --gradle-version 8.14.3 --distribution-type bin --gradle-distribution-sha256-sum bd71102213493060956ec229d946beee57158dbd89d0e62b91bca0fa2c5f3531
~~~

Then use the new Wrapper to regenerate the scripts/JAR according to the declared version:

~~~bash
./gradlew wrapper --gradle-version 8.14.3 --distribution-type bin --gradle-distribution-sha256-sum bd71102213493060956ec229d946beee57158dbd89d0e62b91bca0fa2c5f3531
~~~

Verify:

~~~bash
./gradlew --version
~~~

You should see Gradle **8.14.3** in the output, along with the actual JVM information for the invocation. Output varies by OS/JDK and there is no single fixed log to copy verbatim.

The first time a new CI machine runs the Wrapper, it needs access to the distribution URL (or an organization-approved mirror). Subsequent runs can use the ZIP/distribution cached in Gradle User Home.

### 3.5. Distribution Checksum and Wrapper JAR Checksum Are Two Different Things

- **Distribution ZIP checksum** is pinned in `gradle-wrapper.properties` and verified by the Wrapper when downloading a new ZIP.
- **Wrapper JAR checksum** must be compared against the official Wrapper JAR from Gradle or checked using a dedicated CI action. It is code that runs **before** build logic and before Gradle distribution verification, so it is especially sensitive.

The official checksum of the **Gradle 8.14.3 Wrapper JAR** on the release-checksums page is:

~~~text
7d3a4ac4de1c32b59bc6a4eb8ecb8e612ccd0cf1ae1e99f66902da64df296172
~~~

Local check on Linux:

~~~bash
sha256sum gradle/wrapper/gradle-wrapper.jar
~~~

PowerShell:

~~~powershell
(Get-FileHash 'gradle/wrapper/gradle-wrapper.jar' -Algorithm SHA256).Hash.ToLower()
~~~

**Important:** the Wrapper JAR checksum above matches the official Gradle 8.14.3 Wrapper JAR artifact, but a repository might have a Wrapper JAR generated from another Gradle version with properties upgraded out of sync. Do not arbitrarily replace JAR bytes with an untrusted file just to make the hash "match"; review and regenerate the Wrapper from an official distribution. In CI, `gradle/actions/setup-gradle` also automatically verifies the Wrapper JAR against a list of trusted checksums.

### 3.6. When Upgrading Gradle

A Wrapper change requires:
1. Choosing a version **supported by the JDK running Gradle**, the plugins, and CI tools.
2. Running the `wrapper` task with the exact version.
3. Updating `distributionSha256Sum` for the exact ZIP.
4. Ensuring the Wrapper JAR/scripts are updated/reviewed and checking checksums.
5. Committing all changed Wrapper scripts/JAR/properties.
6. Running `./gradlew --version`, `./gradlew build`, integration tests, and the CI matrix.
7. Checking Gradle deprecations before upgrading a major version.
8. Not using the `latest` alias in release CI because the version can change without a source diff.

A different Gradle version can change task validation, DSL APIs, or supported JVMs. Pinning the Wrapper is a prerequisite for accurately catching such changes in a Pull Request.

## 4. JDK in CI: Understanding `JAVA_HOME`, Client JVM, and Gradle Daemon

### 4.1. What Is `JAVA_HOME`?

On a Linux runner:

~~~bash
echo "$JAVA_HOME"
java -version
javac -version
~~~

- `JAVA_HOME` should point to the **JDK root**, not `bin/java`.
- `PATH` needs to prioritize `$JAVA_HOME/bin` if you want `java` and `javac` from that JDK.
- `java -version` reports the JVM found by the shell.
- `javac -version` reports the compiler on PATH; the two commands may not belong to the same JDK if misconfigured.

On Windows PowerShell:

~~~powershell
$env:JAVA_HOME
java -version
javac -version
~~~

A Windows machine may have multiple JDKs, an IDE may pick a different JDK automatically, or PATH may prioritize an older Java. Do not conclude a build is correct solely from the `JAVA_HOME` value; inspect the actual environment.

### 4.2. Gradle Client JVM and Daemon JVM

When invoking `./gradlew`, the script launches the **client JVM** (usually from `JAVA_HOME`/PATH). The build is typically executed inside the **Gradle daemon JVM**; the daemon can use:
- By default, the JVM matching the client.
- `org.gradle.java.home` in Gradle properties.
- A JVM configuration requested by the Tooling API/IDE.
- **Daemon JVM criteria** in `gradle/gradle-daemon-jvm.properties` on supported Gradle versions.

If daemon JVM criteria are present, they can **take precedence over** `JAVA_HOME` and `org.gradle.java.home`. Therefore, do not assume "Gradle definitely uses JAVA_HOME" in every situation.

### 4.3. `org.gradle.java.home` Is Not a Java Toolchain

Example **used only when there is a specific policy**:

~~~properties
org.gradle.java.home=/opt/ci/jdk17
~~~

It specifies the **JDK/JRE home of the Gradle build process**, and does not directly configure Java compiler target 17. This absolute path is machine-specific, so **do not commit** it to a shared `gradle.properties` if the project runs on Windows/macOS/Linux with different paths.

Instead, in CI use `actions/setup-java` or a standard image to set up the JVM, and in `build.gradle` use `java.toolchain` for compile/test tasks.

### 4.4. `org.gradle.jvmargs` Does Not Select the Java Version

~~~properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
~~~

These are JVM args/memory settings for the Gradle daemon; they **do not** select the JDK version. Do not edit `-Xmx` expecting Java 21 to switch to Java 17.

### 4.5. Debugging the Actual JVM

~~~bash
java -version
javac -version
./gradlew --version
./gradlew -q javaToolchains
~~~

`./gradlew --version` confirms the Gradle distribution and Gradle's Java runtime information; `javaToolchains` lists the JDKs Gradle detects and metadata such as language version, vendor, and installation path. To know which JDK compile/test tasks actually use, inspect task logs/`--info` or toolchain properties.

**Do not confuse:** `javaToolchains` detecting multiple JDKs is normal; only one specific matching toolchain is selected for each task request.

## 5. Java Toolchains: Pinning the JDK Used for Compile/Test/Javadoc

Gradle Java Toolchains keep builds independent of how a developer machine sets `JAVA_HOME`, as long as Gradle can find a matching JDK.

### 5.1. Basic Groovy DSL

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

When the Java/Application/Java Library plugin is applied, Gradle uses a Java 17 toolchain for toolchain-aware tasks such as `compileJava`, `test`, and `javadoc`. It:
- Searches for available toolchains on the machine.
- Selects a matching version.
- Can download/provision one when a repository resolver is configured and policy permits.
- Uses the selected JDK for the task, which may differ from the daemon JVM.

**Java 17 here is the major version**, not a fixed patch build. Machine A has Temurin 17.0.x, Machine B has 17.0.y; both match if no further constraints are pinned.

### 5.2. Pinning Vendor for Closer CI and Developer Parity

~~~groovy
import org.gradle.jvm.toolchain.JvmVendorSpec

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

With `JvmVendorSpec.ADOPTIUM`, Gradle selects an Eclipse Adoptium/Temurin Java 17 JDK from matching candidates. If a developer machine only has Oracle JDK 17, the lab can report **No matching toolchains found**. This is **intentional fail-fast behavior**, not Gradle breaking on its own.

You can remove the vendor restriction if the organization accepts multiple JDK vendors and output/test behavior has been verified equivalent. If you genuinely need byte-for-byte reproducible releases, you also must control patch build, OS/arch, JVM implementation, Gradle/plugins/dependencies, and generated inputs.

### 5.3. JDK Toolchain Is Not Equivalent to `sourceCompatibility`

~~~groovy
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
~~~

The two settings above declare source/bytecode compatibility, but **do not guarantee `javac` actually comes from JDK 17**, especially when the Gradle runtime is a newer JDK. If the compiler uses JDK 21 while only setting target 17, you can accidentally compile against APIs added after Java 17.

The toolchain selects the actual major 17 **compiler**. `options.release = 17` further constrains:
- Java language level,
- Bytecode target,
- Java standard library APIs that may be used.

### 5.4. Using `options.release` When Strict Cross-Compilation Is Needed

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}
~~~

In the lab, Java 17 toolchain + release 17 is an explicit policy that is easy to review. Do not set `options.release` higher than the compiler supports; for example, `javac` 17 cannot emit Java 21 bytecode.

### 5.5. Java Test Launcher Must Be Verified

The Java plugin wires the toolchain to test tasks by convention. If a custom plugin or build script sets a different `Test.javaLauncher`, tests may run on another JDK. The lab's JUnit test will assert:

~~~java
assertEquals(17, Runtime.version().feature());
~~~

This is a **runtime assertion of the actual test JVM**, not just a line of configuration on paper. If the test runs on Java 21, the test will fail even though the application code still compiles.

### 5.6. `JavaExec` and the Application Plugin

The Application plugin creates the `run` task using the `JavaExec` infrastructure; modern Gradle versions wire toolchains to Java tasks by convention. For a custom `JavaExec` task that does not inherit the default toolchain, you can set the launcher explicitly:

~~~groovy
def jdk17Launcher = javaToolchains.launcherFor {
    languageVersion = JavaLanguageVersion.of(17)
    vendor = JvmVendorSpec.ADOPTIUM
}

tasks.register('runTool', JavaExec) {
    javaLauncher = jdk17Launcher
    classpath = sourceSets.main.runtimeClasspath
    mainClass = 'dev.example.ci.App'
}
~~~

This is an extension snippet **after the Java plugin is already applied**, and does not belong to the main full `build.gradle` of the lab. If the project has no Java source sets, the `classpath` expression does not exist. Use a `Provider` instead of hard-coding `/usr/lib/jvm/.../bin/java`.

## 6. Java Toolchain Discovery and Auto-Provisioning

### 6.1. Where Does Gradle Look for JDKs?

Gradle typically auto-detects JDKs from:
- `JAVA_HOME`.
- OS-specific standard directories.
- SDKMAN!, asdf, Jabba, or JDK management tools.
- IDE installations.
- Custom `org.gradle.java.installations.paths`.
- Environment variables declared in `org.gradle.java.installations.fromEnv`.
- JDKs previously provisioned by Gradle in Gradle User Home.

Inspect:

~~~bash
./gradlew -q javaToolchains
~~~

The output contains toolchain metadata, location, vendor, and language version. On the same machine, Gradle can detect Java 17, Java 21, and Java 25; selection is based on the toolchain specification and precedence rules, **not simply picking the newest version**.

### 6.2. Disabling Auto-Download So CI Fails If a JDK Is Missing

In the lab's `gradle.properties`:

~~~properties
org.gradle.java.installations.auto-download=false
~~~

When CI has already installed Temurin 17 via `setup-java`, Gradle does not need to download another JDK automatically. If the JDK does not exist, failing fast helps catch misconfigured provisioning. Developers need a matching JDK 17 or to adjust policy during onboarding.

**Note:** auto-detection is a separate mechanism from auto-download. Disabling auto-download does not disable detecting preinstalled JDKs. If you disable auto-detect as well, you must declare explicit JDK locations.

### 6.3. Gradle 8+ Does Not Automatically Find a JDK Download Repository If Unconfigured

Since Gradle 8.0, **automatic JDK download no longer works unless a toolchain download repository is declared**. To allow Gradle to download toolchains, a toolchain resolver plugin is required in `settings.gradle`.

Example **alternative** when an organization wants Gradle to provision JDKs:

~~~groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}

rootProject.name = 'consistent-ci'
~~~

This is a Settings plugin based on the Foojay Disco API. Version 1.0.0 requires a compatible Gradle version and Java 17+ to run the plugin. You must also **remove or change `org.gradle.java.installations.auto-download=false`** if you want JDK provisioning; do not keep a policy forbidding downloads and expect the resolver to download.

**Do not confuse:** `repositories { mavenCentral() }` in `build.gradle` for resolving dependencies is **not** a Java toolchain download repository. In offline/air-gapped corporate CI, use preinstalled JDKs or a controlled mirror instead of relying on external endpoints.

### 6.4. Limitations of Pinning Specific Patches/Vendors

`languageVersion=17` and `vendor=ADOPTIUM` pin **major + vendor**, but do not pin an exact 17.0.x build. Toolchain detection has precedence rules (the JDK running Gradle, JDK vs JRE, vendor, version/architecture), and Gradle does not automatically upgrade an already-provisioned JDK to the latest patch.

If the organization requires an exact JDK build:
- Use an image/container pinned **by digest** or a JDK installation artifact with its own checksum.
- Check `java -version` and actual toolchain metadata in CI.
- Control OS/CPU architecture.
- Configure toolchain locations according to the CI image.
- Do not assume `setup-java java-version: '17'` pins an exact patch.

## 7. End-to-End Lab: Java 17 Application + JUnit 5

This lab is a small Java repository with a test verifying the **JDK runtime inside the Test task**.

### 7.1. Structure

~~~text
consistent-ci/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── main/
│   │   └── java/
│   │       └── dev/
│   │           └── example/
│   │               └── ci/
│   │                   └── App.java
│   └── test/
│       └── java/
│           └── dev/
│               └── example/
│                   └── ci/
│                       └── AppTest.java
└── .github/
    └── workflows/
        └── verify.yml
~~~

**Requirements:**
- Generate the Gradle 8.14.3 Wrapper as in section 3 and include all four files.
- Have **Temurin 17** JDK available for running Gradle and the lab's toolchain.
- Gradle needs network access or a dependency cache to resolve JUnit Jupiter/Platform dependencies.
- Linux shells need the executable bit on `gradlew`. In Git, commit the proper file mode.

### 7.2. `settings.gradle`

~~~groovy
rootProject.name = 'consistent-ci'
~~~

### 7.3. `gradle.properties`

~~~properties
org.gradle.java.installations.auto-download=false
~~~

This is a repo-wide policy: the Java 17 toolchain must be preinstalled. Do not put `org.gradle.java.home=/some/personal/path` in a shared file. The CI workflow will set up the specific JDK 17.

### 7.4. Full `build.gradle`

~~~groovy
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.jvm.toolchain.JvmVendorSpec

plugins {
    id 'application'
}

group = 'dev.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

application {
    mainClass = 'dev.example.ci.App'
}
~~~

**Explanation:**
1. `application` applies Java capabilities and registers `run`.
2. `repositories.mavenCentral()` fetches JUnit test dependencies; it is **not** used to download the Gradle distribution or JDK toolchain.
3. `languageVersion=17` selects the Java 17 toolchain.
4. `vendor=ADOPTIUM` selects Temurin/Eclipse Adoptium JDK to match CI `setup-java`.
5. `options.encoding='UTF-8'` ensures stable source reading.
6. `options.release=17` constrains public Java APIs and bytecode target.
7. `testImplementation` provides JUnit Jupiter API/engine version 5.11.4.
8. `testRuntimeOnly` provides JUnit Platform Launcher 1.11.4, aligned with the JUnit Jupiter family.
9. `useJUnitPlatform()` tells the Gradle `Test` task to run JUnit 5.
10. `mainClass` is the fully-qualified Java class containing `public static void main(String[])`.
11. Do not force the test JVM via `org.gradle.java.home` or hard-coded `/opt/java/bin/java`.
12. JUnit versions are pinned for example stability; for true dependency graph reproducibility you can use locking/verification.

### 7.5. `src/main/java/dev/example/ci/App.java`

~~~java
package dev.example.ci;

public final class App {

    private App() {
    }

    public static String message() {
        return "CI ready: Java 17";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 7.6. `src/test/java/dev/example/ci/AppTest.java`

~~~java
package dev.example.ci;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class AppTest {

    @Test
    void applicationMessageIsStable() {
        assertEquals("CI ready: Java 17", App.message());
    }

    @Test
    void testsReallyRunOnJava17() {
        assertEquals(17, Runtime.version().feature());
    }
}
~~~

The two tests check **two different things**:
- App behavior: the exact string returned by the program.
- Runtime environment: the `Test` task must run on Java 17, not merely compile with target 17.

If the JUnit test launcher is forced to use Java 21, `testsReallyRunOnJava17` must FAIL. This is a runtime measurement, not a claim that "CI has JAVA_HOME 17 so all tasks use 17".

### 7.7. Running on a Developer Machine

~~~bash
java -version
javac -version
./gradlew --version
./gradlew -q javaToolchains
./gradlew clean build
./gradlew run --quiet
~~~

**Exact stdout of the Java application when running `run --quiet`:**

~~~text
CI ready: Java 17
~~~

Gradle task logs vary by version/caching, so stdout for `clean build` is not given as a constant. When `build` succeeds, expect:
- `compileJava` uses the Java 17 toolchain.
- `test` runs **two passing JUnit tests**.
- `jar` produces `build/libs/consistent-ci-1.0.0.jar` (named after the lab's project/version).
- Test results under `build/test-results/test` and HTML report under `build/reports/tests/test`.

**Do not confuse:** a plain Application plugin JAR does not self-contain all runtime dependencies; `./gradlew run` uses the configured runtime classpath. To distribute the application, use `installDist`/`distZip` from the application plugin when needed.

### 7.8. Standalone Java 17 Check Without Gradle

`App.java` has no external library dependencies; it can be compiled/run directly:

~~~bash
javac --release 17 -encoding UTF-8 -d standalone src/main/java/dev/example/ci/App.java
java -cp standalone dev.example.ci.App
~~~

**Exact stdout:**

~~~text
CI ready: Java 17
~~~

This only tests the Java code and compiler target; **it does not prove** the Gradle Wrapper, dependency resolution, `Test` task launcher, or CI workflow are correct. Those layers require the verification commands in section 7.7 and the CI setup below.

## 8. GitHub Actions CI: Using Wrapper and Temurin 17

Create `.github/workflows/verify.yml`:

~~~yaml
name: Verify Gradle Java 17

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install Temurin JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          check-latest: false

      - name: Setup Gradle and validate Wrapper
        uses: gradle/actions/setup-gradle@v6
        with:
          gradle-version: wrapper

      - name: Inspect effective environment
        run: |
          java -version
          javac -version
          ./gradlew --version
          ./gradlew -q javaToolchains

      - name: Build and test with repository Wrapper
        run: ./gradlew build --stacktrace

      - name: Smoke test Java application
        run: ./gradlew run --quiet
~~~

**Why is this workflow consistent?**

1. `actions/checkout` fetches the exact Wrapper files committed to the repository.
2. `actions/setup-java` installs **Temurin 17**, setting `JAVA_HOME`/PATH appropriately in the job.
3. `gradle/actions/setup-gradle@v6`, per current Gradle documentation, manages the Gradle User Home cache and **validates the Wrapper JAR**. `gradle-version: wrapper` selects the exact version from the repository instead of silently using another Gradle version.
4. `./gradlew --version` displays the distribution/runtime; `javaToolchains` shows which JDKs Gradle detects.
5. `./gradlew build` runs compilation/tests/assemble using the project's Java 17 toolchain.
6. `./gradlew run --quiet` produces the application stdout.
7. The job does not need to separately install Gradle via apt/Homebrew and does not use `gradle build`.
8. The pipeline has no upload/publish step; PRs do not have permission to write release artifacts.

**Application output from the Smoke test step:**

~~~text
CI ready: Java 17
~~~

Do not claim `java -version` or `./gradlew --version` print identically across machines, because JDK patch/build metadata and OS differ.

### 8.1. Meaning of `java-version: '17'`

GitHub Actions `setup-java` with `java-version: '17'` selects a JDK of **major 17** from the Temurin vendor, but not necessarily a fixed patch release. `check-latest: false` is a cache/lookup policy; it does **not** turn `'17'` into a patch lock.

If byte-for-byte parity across jobs/releases is required:
- Select an exact, real JDK patch build supported by `setup-java`, or use a vetted JDK tarball/image.
- Pin Docker image **digest** when using containers.
- Compare JDK vendor/version/arch in logs.
- Attach release provenance, Gradle version, and dependency locks.
- Use appropriate toolchain matching criteria without assuming Gradle automatically pins patch versions.

### 8.2. GitHub Actions Action Versions Are Also Dependencies

The tags `actions/checkout@v4`, `actions/setup-java@v4`, and `gradle/actions/setup-gradle@v6` are versions chosen for the example. Actions security best practices may require **pinning full commit SHAs** to prevent tag mutation. Production repositories should use organization-verified action SHAs per dependabot/renovate policy; do not fabricate a SHA when documentation does not provide one.

### 8.3. Wrapper JAR Validation Differs from Distribution Download

`setup-gradle` provides Wrapper validation and Gradle Wrapper has `distributionSha256Sum`:
- Wrapper JAR validation prevents running untrusted bootstrap code.
- Distribution ZIP checksum ensures the Gradle binary is authentic when downloading a new ZIP.

Do not omit one layer just because the other is present. When the CI cache already contains an unpacked distribution and valid marker, the ZIP checksum is not necessarily recomputed on every invocation; you must still maintain the chain of trust for the cache and Wrapper JAR.

### 8.4. CI Cache and Security

`setup-gradle` manages Gradle User Home caches including wrapper distributions, dependency artifacts, and local build cache per action settings. CI should avoid:
- Caching an entire home directory containing credentials.
- Sharing a writable cache between untrusted Pull Requests and trusted release jobs without controls.
- Using cache keys without provenance/version, causing contaminated artifacts.
- Treating a cache hit as proof that tests PASS when CI skipped test tasks.

You can set `cache-read-only: true` for branches/matrix legs that should not update the shared cache. When using configuration cache on CI, pay attention to sensitive data in cache entries and the encryption key policy.

### 8.5. Why Not Force `--no-daemon` on Every Job?

Current Gradle docs recommend using the daemon on CI as well when appropriate to reduce overhead; on ephemeral runners, the daemon terminates with the job lifecycle. `--no-daemon` can increase build times and may still spawn a single-use daemon depending on JVM args. Disable it only when constrained environments/CI policies genuinely require it.

### 8.6. Linux Executable Bit

If Git checkout causes `./gradlew: Permission denied`, check whether the executable bit is tracked by Git:

~~~bash
git ls-files --stage gradlew
git update-index --chmod=+x gradlew
~~~

Commit the file mode change if needed. You do not need to install Gradle separately to fix the execute permission error. On Windows, use `gradlew.bat`.

## 9. GitLab CI: Same Principles

GitLab Runner can use a Docker image with JDK 17:

~~~yaml
image: eclipse-temurin:17-jdk

stages:
  - test

variables:
  GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"

test:
  stage: test
  script:
    - chmod +x gradlew
    - java -version
    - ./gradlew --version
    - ./gradlew -q javaToolchains
    - ./gradlew build --stacktrace
    - ./gradlew run --quiet
  artifacts:
    when: always
    paths:
      - build/test-results/test/
      - build/reports/tests/test/
~~~

**Explanation:**
- The Docker image provides JDK 17; the Wrapper still selects the exact Gradle 8.14.3.
- `GRADLE_USER_HOME` resides inside the job workspace so CI can manage caching per policy; the snippet **does not** publish the entire cache by default.
- `artifacts.when: always` retains raw/HTML test results if the build fails, which is useful for debugging. If the build stops before tests run, the paths may not exist yet, depending on GitLab Runner warning policy.
- `eclipse-temurin:17-jdk` is a **floating tag across patch builds**, not pinned by digest. For strict reproducibility, use an immutable digest verified in your organization's registry.
- The runner/network must allow the Wrapper to download the Gradle distribution and Gradle to resolve dependencies, or have internal mirrors/caches.

### 9.1. Jenkins and Other CI Systems

For Jenkins Pipeline/agent containers, the principles are the same:
1. Check out the repository containing the Wrapper.
2. Provision the chosen/verified JDK 17.
3. Set `JAVA_HOME`/PATH or daemon JVM criteria per build policy.
4. Run `./gradlew --version` and `./gradlew -q javaToolchains`.
5. Run `./gradlew build`.
6. Archive JUnit XML/HTML test reports.
7. Publish artifacts only after the quality gate PASSES.

Do not rely on a Jenkins global Gradle installation if the repo already has a Wrapper. If the Jenkins agent runs Windows, use `gradlew.bat` or an appropriate shell.

## 10. Same Java Major Does Not Mean Every Bit Is Identical

This point is often overstated when people say "consistent CI".

| Control Level | Configuration | What Remains Uncontrolled |
| --- | --- | --- |
| Gradle version | Exact Wrapper version 8.14.3 | Gradle JAR/source integrity if unvalidated |
| Java major | Toolchain 17 | Vendor/patch/architecture |
| Java vendor | `JvmVendorSpec.ADOPTIUM` | Patch build/OS/CPU features |
| CI runtime JDK | `setup-java distribution: temurin, java-version: '17'` | Patch changes within the 17.x line |
| Exact JDK artifact | Checked checksum/container digest | OS libc/timezone/locale if uncontrolled |
| Dependencies | Versions/locks/verification | Network repo content, dynamic metadata if policy omitted |
| Archive reproducibility | Stable order/timestamps | Generated timestamps/absolute paths/Javadoc HTML variations |

For most teams, **exact Wrapper version + Java major/vendor + dependency versions and a reviewed CI image** is a solid foundation. For releases with strict compliance/reproducible-build requirements, you must pin patch artifacts/digests and specify the environment in greater detail.

### 10.1. Java Bytecode and Runtime

Java 17 compilation target typically produces class file major version **61**. If you try to run that class on Java 11, you may encounter:

~~~text
java.lang.UnsupportedClassVersionError
~~~

This does not prove the Wrapper is wrong; check whether the **JVM used to run the class** supports that bytecode version. The Java source compiler, Test JVM, and application runtime can differ within a single build.

### 10.2. `options.release` Does Not Replace Toolchains

`options.release=17` prevents using Java APIs newer than 17 and targets bytecode 17, but if the compiler is JDK 21, the result is not completely identical to running actual `javac` 17. A toolchain selects the real compiler; `release` is the API/target contract.

### 10.3. Docker Image Tag Is Not a Digest

`eclipse-temurin:17-jdk` can be updated with patch releases. This is good for security updates, but insufficient if a fixed JDK build is required. For production releases, use the digest of an image scanned/stored in a trusted registry; we do not fabricate a sample digest here.

## 11. Daemon JVM Criteria: Advanced Mechanism

Recent Gradle versions support declarative Daemon JVM requirements. When applied, a file at `gradle/gradle-daemon-jvm.properties` can specify the major/vendor required to run the Gradle daemon, decoupled from the shell's `JAVA_HOME`.

Example task in supported Gradle versions:

~~~bash
./gradlew updateDaemonJvm --jvm-version=17
~~~

**This is an advanced option**, not a mandatory step in the lab:
- Appropriate toolchain download repositories/resolvers must be configured when the task needs to provision the Daemon JVM.
- Daemon JVM criteria can take precedence over `JAVA_HOME`/`org.gradle.java.home`.
- The criteria file must be committed and reviewed if the project chooses to use it.
- Do not declare conflicting JVM requirements simultaneously and expect one value to win automatically.
- Check which options your current Gradle version supports via `./gradlew help --task updateDaemonJvm`.

For a small Java 17 CI setup like the lab, `setup-java` + Wrapper + `java.toolchain` is sufficient. Do not add daemon criteria just to have extra configuration files.

## 12. Common CI Errors and Fixes

### 12.1. `JAVA_HOME is set to an invalid directory`

**Cause:** the path to the JDK was deleted/incorrect, `JAVA_HOME` points to `bin` instead of the JDK root, or the runner image changed layout.

**Diagnosis:**

~~~bash
echo "$JAVA_HOME"
test -x "$JAVA_HOME/bin/java" && echo "JAVA_HOME valid"
java -version
~~~

**Fix:** provision the right JDK before the Wrapper step; do not commit personal absolute paths.

### 12.2. `No matching toolchains found for requested specification`

**Cause:** the project requires Java 17/ADOPTIUM, but CI only has Java 21 or a JDK 17 from another vendor; auto-download is disabled; no resolver is configured.

**Diagnosis:**

~~~bash
./gradlew -q javaToolchains
./gradlew compileJava --info
~~~

**Fix:** set up Temurin 17 per policy or enable toolchain download through an approved resolver. Do not blindly change `languageVersion=21` if the application requires Java 17.

### 12.3. `Unsupported class file major version` or `UnsupportedClassVersionError`

**Cause:** the JVM running Gradle/plugin/test/application is too old for the bytecode it needs to load.

**Fix:** check the compatibility matrix, `./gradlew --version`, `java -version`, and the toolchain/test launcher. For example, a Java 17 class (major 61) cannot run on JVM 11.

### 12.4. `Could not determine java version`

A Gradle version that is too old may not understand a newer JDK. Pin the Wrapper to a Gradle version that supports that JVM instead of running a preinstalled Gradle. **Check the compatibility matrix**, rather than only upgrading the JDK.

### 12.5. `gradlew: Permission denied`

The Linux executable bit is missing; fix the Git file mode or add a `chmod +x gradlew` step on the runner. You should commit the proper mode.

### 12.6. Wrapper Download Timeout/SSL/Proxy Failure

- Runner cannot reach `services.gradle.org`.
- Proxy requires configuration.
- Firewall blocks redirects/network access.
- TLS trust store is missing a certificate.
- Internal mirror does not have the exact ZIP yet.

Check network/proxy/TLS policies; use an approved mirror pinned to the exact artifact and checksum. Do not remove `distributionSha256Sum` or switch to plain HTTP to "fix" an SSL problem.

### 12.7. `Verification of Gradle distribution failed`

The downloaded ZIP checksum **does not match** `distributionSha256Sum`. The hash may be configured for the wrong version/edition, the artifact may be corrupted/tampered with, or a mirror served the wrong bytes.

**Do not** fix the hash by copying it from an untrusted ZIP. Compare the version URL/hash against Gradle's official checksums, inspect the mirror, and only use a verified distribution.

### 12.8. Wrapper JAR Validation Failure

The `gradle-wrapper.jar` hash is not in the official list; it may have been altered, generated from a custom build, or be a dangerous artifact. Do not disable validation just to make CI green. Restore/regenerate the Wrapper from a trusted source, review the diff, and compare against official checksums.

### 12.9. Gradle Build Differs from Developer Machine Despite Matching Wrapper and Java 17

Check:
- Does the Gradle daemon JVM differ from the compiler/test toolchain?
- Are JDK patch/vendor/architecture different?
- Environment variables, timezone, locale, file encoding?
- Dynamic dependency versions or plugin versions?
- Local Maven cache/stale generated source?
- OS case sensitivity, file permissions, and line endings?
- Do annotation processors/code generators embed timestamps?
- Are native dependencies/toolchains different?

Gradle Wrapper solves the **Gradle version**, not locking down the entire environment.

### 12.10. CI `build` PASSES Yet Code Does Not Run on Java 17

The `compileJava` task might use a JDK 21 compiler with `targetCompatibility=17` and accidentally call Java 21 APIs. Use a Java 17 toolchain and `options.release=17`; run runtime/functional tests on Java 17. The lab includes the JUnit test `Runtime.version().feature()==17` to catch a wrong test launcher.

### 12.11. Gradle Uses a Different JDK Than `java -version`

Check for `org.gradle.java.home`, daemon JVM criteria, IDE Tooling API JVM, or daemon reuse. Inspect `./gradlew --version`, `javaToolchains`, and daemon configuration. Do not use `java -version` as sole proof.

### 12.12. Build Cache Contains Stale Data

If task inputs are incompletely declared, the cache can reuse incorrect outputs. Fix the input model and task outputs; do not rely on `clean build` every time as a design workaround. CI cache permissions must separate trusted and untrusted environments.

## 13. Controlled CI Testing

A verification suite needed on every PR:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew compileJava --info
./gradlew test --stacktrace
./gradlew build
./gradlew run --quiet
~~~

**Expectations:**
- Wrapper reports Gradle 8.14.3.
- Gradle sees a matching Temurin 17 toolchain.
- Java compilation and JUnit tests PASS, with two tests executed when fresh.
- `run --quiet` prints exactly `CI ready: Java 17`.
- No `UnsupportedClassVersionError` or download/checksum errors.

Do not rely on a single test summary line or historical cache to prove tests ran on the right JDK. The lab's JUnit test checks the runtime version directly.

### 13.1. Testing Missing JDK Case

On a test runner with only JDK 21 installed, with `vendor=ADOPTIUM` + Java 17 + `auto-download=false`, the build must fail because no matching toolchain is found. This is the **desired fail-fast behavior**.

Do not turn a red pipeline green by removing the `toolchain` block: doing so hides the implicit dependency on the host environment.

### 13.2. Testing Gradle Version Drift

If you change `gradle-wrapper.properties` to another version without updating the checksum, the Wrapper must reject the mismatched ZIP. That is a control layer, not a bug. The official upgrade procedure must update version + checksum together.

### 13.3. Testing Wrong Test JVM

On an experimental branch, if you force `Test.javaLauncher` to Java 21 while the test requires Java 17, `testsReallyRunOnJava17` will fail. Do not commit environment-breaking configuration; the goal is only to verify that the test checks the actual JVM used at runtime.

### 13.4. Verifying Standalone Java Output

~~~bash
javac --release 17 -encoding UTF-8 -d standalone src/main/java/dev/example/ci/App.java
java -cp standalone dev.example.ci.App
~~~

Stdout:

~~~text
CI ready: Java 17
~~~

If Gradle `run` fails while the Java-only test succeeds, focus diagnostics on the Gradle application/`run` classpath, launcher/toolchain, or project configuration rather than suspecting `App.java`.

## 14. Dependency and Plugin Consistency Cannot Be Ignored

Pinning Wrapper/JDK is still insufficient for builds with external dependencies. Example:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}
~~~

These versions are fixed; conversely, `5.+`, `latest.release`, `SNAPSHOT`, or mutated dependencies on a repository can cause CI to resolve a different graph.

Useful Gradle mechanisms:
- Dependency locking: constrains resolved versions across configurations.
- Dependency verification: checksums/signatures of dependencies.
- Version catalog/convention plugin: standardizes version declarations across modules.
- Toolchain/JDK pinning: reduces compiler/runtime differences.
- Repository policy: prefer HTTPS, mirrors, and trusted sources.
- Reproducible archives: control ZIP entry order/timestamps and generated data.

**Distinguish download sources:** Wrapper ZIP comes from `distributionUrl`; JDK comes from `setup-java`/installed toolchains/resolver; dependencies come from `repositories`; plugin metadata comes from `pluginManagement.repositories`. Having only `repositories { mavenCentral() }` does not automatically provide the Wrapper/JDK.

## 15. Designing CI Matrix and Release Pipelines

### 15.1. PR Verification vs Release

PR:
- Check out code.
- Validate Wrapper integrity.
- Provision supported JDK.
- Build/tests/lint.
- Retain reports on failure.
- Do not grant publication credentials.

Release:
- Run from a trusted tag/branch.
- Run test/quality gates.
- Pin tool versions and JDK artifact provenance.
- Sign/verify artifacts per policy.
- Publish only if all checks PASS.
- Never overwrite an immutable release version.

### 15.2. What Is a CI Matrix Good For?

If a product supports JDK 17 and JDK 21, you can run **matrix runtime tests** on both JDKs. However, the Java 17 compiler toolchain can still be pinned to produce Java 17 bytecode. Distinguish:
- **Build JVM matrix:** Gradle runtime on Gradle-supported JVMs.
- **Compile toolchain:** the Java target the artifact advertises.
- **Test runtime matrix:** JVMs on which the application is guaranteed to run.

If every matrix leg declares `java.toolchain=17`, switching the runner's `JAVA_HOME` to 21 **does not prove** tests are running on Java 21. When testing compatibility, configure the test launcher explicitly for each leg and keep the compile target appropriate.

### 15.3. Avoid Matrix Cache Contamination

Do not allow multiple matrix legs to write to the same mutable cache key. Partition by Gradle/JDK/OS or designate only one job to write the cache; read shared cache when supported by the build tool and permitted by security policy. Configuration cache contains more sensitive data than dependency artifacts and requires encryption/matching environment controls.

## 16. Exercises with Answers

### Exercise 1 — Wrapper vs Installed Gradle
**Question:** CI has Gradle 9 on PATH, while the repo Wrapper pins 8.14.3. Which command must be used?

**Answer:** `./gradlew build`; do not use `gradle build`.

### Exercise 2 — Wrapper Files
**Question:** Should `gradle-wrapper.jar` be committed?

**Answer:** Yes, along with `gradlew`, `gradlew.bat`, and `gradle-wrapper.properties`; also verify its integrity.

### Exercise 3 — SHA-256
**Question:** Is changing `distributionUrl` from 8.14.3 to 8.14.4 while keeping the 8.14.3 checksum valid?

**Answer:** No. You must update the distribution checksum to match the exact ZIP of the new version/edition.

### Exercise 4 — Wrapper vs JDK
**Question:** Does pinning the Wrapper guarantee `javac 17`?

**Answer:** No. Proper JDK provisioning and toolchain specification are required.

### Exercise 5 — `JAVA_HOME`
**Question:** Which JVM does `JAVA_HOME` usually determine?

**Answer:** The JVM launching the Wrapper/client and usually the default daemon, though the daemon can be overridden. It does not automatically mean the compiler/test toolchain.

### Exercise 6 — Vendor
**Question:** Oracle JDK 17 is installed on the machine, and the project requires `JvmVendorSpec.ADOPTIUM` with auto-download off. What happens?

**Answer:** It may fail with `No matching toolchains found` because the vendor does not match; Temurin 17 is needed, or the policy must be intentionally changed.

### Exercise 7 — Toolchain vs Release
**Question:** Do `sourceCompatibility=17` and `targetCompatibility=17` guarantee no Java 21 APIs are used?

**Answer:** Not reliably if compiled with JDK 21; use a Java 17 toolchain and `options.release=17` to enforce API/bytecode constraints.

### Exercise 8 — Test JVM
**Question:** Which JUnit test in the lab proves tests run on Java 17?

**Answer:** `assertEquals(17, Runtime.version().feature())`.

### Exercise 9 — stdout
**Question:** What does `App.main` print?

**Answer:** Exactly one line `CI ready: Java 17` with a trailing newline from `println`.

### Exercise 10 — Patch
**Question:** Does `java-version: '17'` pin an exact Temurin 17.0.x patch?

**Answer:** No. Only the major version; an exact JDK build/image digest is needed for strict parity.

### Exercise 11 — Auto-download
**Question:** Gradle 8.14.3 is missing JDK 17, auto-download is enabled, and no resolver is configured. Will it definitely download successfully?

**Answer:** No. Gradle 8+ requires a configured toolchain download repository/resolver.

### Exercise 12 — Marker vs Checksum
**Question:** Can the Wrapper ZIP checksum replace Wrapper JAR validation?

**Answer:** No. They are two different components in the bootstrap chain.

### Exercise 13 — No Daemon
**Question:** Must CI run every build with `--no-daemon`?

**Answer:** No. The Gradle daemon is suitable for CI as well; choose based on policy/performance/runner lifecycle.

### Exercise 14 — CI Green
**Question:** `./gradlew build` PASSES, but should a deployment from an untrusted PR publish automatically?

**Answer:** No. Release credentials and publish permissions belong only to a trusted release context after gates pass.

### Exercise 15 — Step-by-Step Practice
1. Create the complete `consistent-ci` project from section 7.
2. Generate Wrapper 8.14.3 with the official checksum as in section 3.
3. Commit the four Wrapper files and review the executable bit.
4. Install Temurin 17, and check `JAVA_HOME`/`java -version`/`javac -version`.
5. Run `./gradlew --version` and confirm Gradle 8.14.3.
6. Run `./gradlew -q javaToolchains` and locate JDK 17 ADOPTIUM.
7. Run `./gradlew clean build` and confirm two JUnit tests PASS.
8. Run `./gradlew run --quiet` and verify stdout `CI ready: Java 17`.
9. Run Java-only `javac`/`java` and verify matching stdout.
10. Add the GitHub Actions workflow from section 8 and observe the PR build.
11. Check Wrapper JAR validation and distribution hash.
12. Disable toolchain auto-provisioning, test a runner without Temurin 17, and observe fail-fast behavior.
13. Compare behavior when a machine has multiple Java versions.
14. Explain why pinning Gradle + JDK major is not yet byte-for-byte reproducibility.
15. Write a release checklist for upgrading version/patch and running the CI matrix before publishing.

**Success criteria:** you can explain the three layers (Gradle Wrapper / runtime JVM / toolchain), build and run the Java 17 app/tests using a pinned Wrapper, verify checksums, and maintain a CI pipeline independent of preinstalled Gradle.

## 17. Pre-Operations CI/CD Checklist

- [ ] Repository has `gradlew`, `gradlew.bat`, Wrapper JAR, and Wrapper properties.
- [ ] CI always runs `./gradlew`, never a system Gradle binary.
- [ ] `distributionUrl` pins the exact Gradle version and edition.
- [ ] `distributionSha256Sum` is taken from official release-checksums and matches the URL.
- [ ] Wrapper JAR integrity is checked via a trusted checksum/action.
- [ ] All Wrapper updates are reviewed and CI-tested.
- [ ] Gradle version is compatible with the JVM running builds/plugins.
- [ ] CI provisioning specifies JDK major/vendor, and pins exact patches if required.
- [ ] `JAVA_HOME`/PATH are verified, with no user-specific absolute paths in shared configs.
- [ ] Gradle daemon JVM config/criteria do not conflict with CI policy.
- [ ] Java compiler/test/javadoc toolchains are explicitly declared.
- [ ] `options.release` reflects the Java API/bytecode contract.
- [ ] Tests run on the supported JVM runtime, not just compiled with target compatibility.
- [ ] `javaToolchains` diagnostics can run when the pipeline fails.
- [ ] JDK auto-download policy is explicit; resolver/mirror is configured if provisioning is desired.
- [ ] Dependency/plugin versions and repository sources are trusted/locked when needed.
- [ ] CI cache is not shared unchecked for writes between PRs and releases.
- [ ] Console logs/reports do not leak secrets/proxy credentials.
- [ ] Release job has publish permission only after verification PASSES.
- [ ] Gradle/toolchain upgrades include compatibility and rollback checklists.
- [ ] Artifact provenance includes Gradle version, JDK version, source revision, and dependency graph.
- [ ] Multi-OS/multi-JDK matrix is configured according to the actual support scope.

## 18. Official Documentation

- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): files, distributionUrl, checksum, upgrades.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Java runtime/compiler support by Gradle version.
- [Gradle — Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html): Java toolchain, vendor, auto-detection/provisioning, and diagnostics.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): client vs daemon JVM, criteria, and environment.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): JAVA_HOME, org.gradle.java.home, JVM args, and installation policies.
- [Gradle — Gradle on GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html): setup-gradle, Wrapper validation, and CI cache.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): pinning distributions and SHA-256.
- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): Wrapper JAR/download validation.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): Java source/release/target compatibility.
- [Gradle — Testing in Java/JVM projects](https://docs.gradle.org/current/userguide/java_testing.html): Test JVM execution, JUnit Platform.
- [Gradle — Toolchain Resolver Plugins](https://docs.gradle.org/current/userguide/toolchain_plugins.html): configuring JDK download resolvers.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): resolved versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): artifact integrity.
- [Gradle — Release Checksums](https://gradle.org/release-checksums/): official SHA-256 checksums for Gradle distributions/Wrapper JARs.
