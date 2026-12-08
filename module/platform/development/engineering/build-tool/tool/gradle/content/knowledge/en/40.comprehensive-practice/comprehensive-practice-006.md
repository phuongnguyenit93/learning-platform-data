# Reproducing and Resolving Dependency, Variant, and Toolchain Conflicts in Gradle

## 1. What Problem Does This Comprehensive Practice Solve?

A Java project using Gradle can compile cleanly yesterday yet fail today after adding a library, switching a plugin, or upgrading a JDK. The final message may always read **BUILD FAILED**, yet there are at least three independent mechanisms:

- **Dependency version conflict:** the same module is requested at multiple versions; Gradle must decide which version to select or fail according to policy.
- **Variant conflict:** Gradle cannot find a component variant satisfying the attributes requested by the consumer — for instance, a Java 17 consumer cannot use a library compatible only with Java 21.
- **Java toolchain conflict:** Gradle needs a JDK/compiler matching `languageVersion`/vendor/implementation but cannot find one, or toolchain provisioning is blocked by environment policy.

They differ in **failure stage, evidence, and resolution**. A dependency graph conflict cannot be fixed by installing another JDK. A Java 21 library must not be forced into Java 17 by faking metadata so Gradle stops complaining. An uninstalled JDK will not appear just by passing **--refresh-dependencies**.

This lesson belongs to the **Comprehensive Practice** group under **Build Tool Gradle**, following the topic **“Reproducing and resolving dependency, variant, and toolchain conflicts”**.

### Target outcomes

After this lesson, you can:

1. Build a runnable Java 17 Gradle project with two modules **:library** and **:app**.
2. Trigger three controlled failures via **Gradle project properties**, activating only one at a time.
3. Recognize Gradle **default version selection**, **failOnVersionConflict**, dependency constraints, strict versions, and locking.
4. Read **dependencies** and **dependencyInsight** to inspect requested/selected versions and selection reasons.
5. Read **outgoingVariants** on the producer and **resolvableConfigurations** on the consumer.
6. Understand attributes **org.gradle.jvm.version**, **org.gradle.usage**, **org.gradle.category**, **org.gradle.libraryelements**, custom attributes, and capabilities.
7. Understand how a Java toolchain differs from **Gradle Daemon JVM**, **options.release**, and **runtime JVM**.
8. Use **javaToolchains**, **--info**, and **--stacktrace** without leaking sensitive data.
9. Distinguish **No matching variant**, **No matching toolchains**, **Could not resolve**, and **UnsupportedClassVersionError**.
10. Prove a fix with compilation, tests, runtime output, and graph/attribute reports.
11. Write an MRE, CI regression check, and checklist to prevent recurrence.
12. Avoid dangerous “workarounds” such as blindly forcing versions, faking a lower minimum JVM, or deleting caches without a hypothesis.

**Guiding principle:** **green baseline → change only one variable → reproduce failure → gather evidence at the right layer → fix → run regression**.

## 2. Three Failure Layers in Gradle

| Layer | What does Gradle do? | Typical symptom | Useful tools |
| --- | --- | --- | --- |
| Module version resolution | Selects component version for a `group:name` | 3.12.0 upgraded to 3.14.0, or conflict fails | `dependencyInsight`, `dependencies` |
| Variant-aware resolution | Selects variant with matching attributes | No matching variant / ambiguous variants | `outgoingVariants`, `resolvableConfigurations` |
| Java toolchain selection | Finds a matching compiler/JDK installation | No matching toolchains, auto-provisioning error | `javaToolchains`, `--version` |
| JVM runtime verification | JVM loads compiled class files | `UnsupportedClassVersionError` | `java -version`, `javap` |
| Repository/artifact download | Fetches metadata/POM/JAR over network | HTTP 401, PKIX, timeout, 404 | `--info`, repositories |
| Task execution | Runs compiler/tests/packager | Compile error, test failure, OOM | Task log, reports, `--stacktrace` |

One error can mask another: if `compileClasspath` fails to resolve due to a variant mismatch, Gradle never starts `javac` to discover a missing toolchain. After fixing the variant, the toolchain error may surface next. Therefore, repeat the full workflow after every fix.

### 2.1. Not every conflict causes a failure

When a module is requested at 3.12.0 and 3.14.0, Gradle by default selects a compatible version via version conflict resolution (typically the higher version). **Only when configuration requires conflicts to fail, or versions/constraints cannot be mutually satisfied**, does the build stop at the version layer.

### 2.2. Java compatibility is not strict equality

For JVM library variants, a producer advertising minimum JVM 11 can usually be consumed by a Java 17 consumer. A producer advertising minimum 21 cannot be used by a Java 17 consumer. Gradle applies compatibility and disambiguation rules, not merely equality checks between two versions.

~~~text
Producer JVM minimum 11 -> Consumer JVM 17 : compatible
Producer JVM minimum 17 -> Consumer JVM 17 : compatible
Producer JVM minimum 21 -> Consumer JVM 17 : incompatible
Producer JVM minimum 17 -> Consumer JVM 21 : compatible
~~~

## 3. Prerequisites Before Practicing

The example uses:

- **JDK 17** with `javac` and `java`.
- Gradle Wrapper **9.1.0**, officially released September 18, 2025, suitable for the lab configuration.
- `java-library` and `application` Gradle core plugins.
- Commons Lang3 **3.14.0** and **3.12.0** for the conflict scenario.
- JUnit Jupiter **5.11.4** and Platform Launcher **1.11.4**.
- Maven Central or an organization-approved mirror.
- No Docker, database, API tokens, JDK 21, or JDK 99 needed.

To try with another Wrapper version, cross-check Gradle docs for that exact version. Never upgrade the Gradle Wrapper and JDK in the same test run and conclude which change fixed the error.

### 3.1. Verify Java/Gradle

Linux/macOS:

~~~bash
java -version
javac -version
./gradlew --version
~~~

Windows PowerShell:

~~~powershell
java -version
javac -version
.\gradlew.bat --version
~~~

There is no fixed version stdout since every machine differs. Record exact Java vendor, major version, Gradle version, and OS/architecture when filing an issue.

### 3.2. Generate the Wrapper

If a Wrapper does not exist yet, use a trusted Gradle CLI to generate it inside the project:

~~~bash
gradle wrapper --gradle-version 9.1.0
~~~

Commit **gradlew**, **gradlew.bat**, **gradle/wrapper/gradle-wrapper.properties**, and **gradle-wrapper.jar**. Verify the distribution checksum and Wrapper source per security policy. Thereafter, use **./gradlew** instead of a system-wide Gradle installation.

### 3.3. If the baseline cannot download dependencies

A TLS/HTTP/proxy error while downloading JUnit or Commons Lang is a **repository failure**, not a conflict created by the lab. Fix the environment so Maven artifacts resolve before running the experiments. Do not disable certificate verification or download JARs from untrusted sources to make the build green.

## 4. Lab Design: Three Independent Scenarios

Structure:

~~~text
gradle-conflict-clinic/
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── library/
│   ├── build.gradle
│   └── src/main/java/clinic/library/
│       ├── Greeter.java
│       └── DirectRunner.java
└── app/
    ├── build.gradle
    ├── src/main/java/clinic/app/Main.java
    └── src/test/java/clinic/app/AppTest.java
~~~

Relationships:

~~~text
:app (Java 17 consumer)
  |-- project(':library') -> API/runtime variants
  |-- org.apache.commons:commons-lang3:3.14.0
  |-- optional 3.12.0 version request
  |-- JUnit 5 on test configurations

:library (Java 17 producer)
  |-- Java source compiled with --release 17
  |-- apiElements / runtimeElements
  |-- optional synthetic metadata JVM minimum 21
~~~

Properties:

| Property | Default | When intentionally triggering a failure |
| --- | --- | --- |
| **addOldCommons** | false | true: adds a request for Commons Lang3 3.12.0 |
| **failOnConflict** | false | true: tells Gradle to fail on version conflict |
| **producerVariantJdk** | 17 | 21: publishes a simulated JVM version attribute |
| **appToolchainJdk** | 17 | 99: requests Java compiler JDK 99 |

There are four controlling properties because a version conflict has two observable states: **Gradle resolves automatically** and **Gradle is instructed to fail on conflict**.

Do not enable all three failures simultaneously; start each run from baseline/default properties.

## 5. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-conflict-clinic'

include 'library', 'app'

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}
~~~

**Significance:**

- Root project receives a fixed name.
- Two subprojects have their own `build.gradle`.
- Dependency repositories are declared in settings; no need to duplicate `repositories` in `:app` or `:library`.
- Plugins **application** and **java-library** are core Gradle plugins, avoiding any need to download a community plugin just to run the lab.

If an organization uses a Maven mirror, follow the organization's settings/repository policy with TLS and proper credentials APIs; never hardcode tokens in URLs or source files.

## 6. `library/build.gradle`: Producer with Controllable Metadata

Create **library/build.gradle**:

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
    options.release.set(17)
}

// Synthetic variant-mismatch switch.
// Actual library bytecode remains Java 17.
def reportedJdk = providers.gradleProperty('producerVariantJdk')
        .map { Integer.parseInt(it) }
        .getOrElse(17)

['apiElements', 'runtimeElements'].each { variantName ->
    configurations.named(variantName) {
        attributes {
            attribute(
                org.gradle.api.attributes.java.TargetJvmVersion.TARGET_JVM_VERSION_ATTRIBUTE,
                reportedJdk
            )
        }
    }
}
~~~

**This is an intentional metadata error simulation.** In the lab, **-PproducerVariantJdk=21** only alters the attribute advertised by the producer; it **does not change the compiler JDK or actual bytecode**. This allows reproducing **No matching variant** on a machine that only has JDK 17.

In production, never declare a fake minimum JVM. If an artifact is actually compiled with Java 21, minimum-17 metadata is false and can crash Java 17 applications at runtime. The production fix is to compile the artifact for Java 17 or upgrade the consumer/runtime per policy, not simply editing metadata.

### 6.1. Why does `java-library` create variants?

The Java Library plugin exposes variants such as **apiElements** and **runtimeElements**; Gradle picks one based on the consumer's compile/runtime usage. Main attributes may include:

~~~text
org.gradle.category            = library
org.gradle.usage               = java-api / java-runtime
org.gradle.libraryelements     = jar
org.gradle.dependency.bundling = external
org.gradle.jvm.version         = 17
~~~

Secondary variants such as compiled classes directories, sources, or javadoc may also exist depending on configuration. Inspect the actual report:

~~~bash
./gradlew :library:outgoingVariants --console=plain
~~~

Variant names are diagnostic labels; Gradle relies on **attributes and selection rules**, not names alone.

### 6.2. Why override both API and runtime variants?

The compile classpath consumes the API variant, while the runtime classpath consumes the runtime variant. Overriding only one side could fail compilation while showing a different runtime report, making the lesson harder to explain. The lab intentionally publishes the same synthetic minimum JVM on both.

## 7. `Greeter.java`: Java 17 Library Portion

Create **library/src/main/java/clinic/library/Greeter.java**:

~~~java
package clinic.library;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }
        return "Hello, " + name.trim() + "!";
    }
}
~~~

The public API is **Greeter.greet(String)**. Java 17 supports `String.isBlank()`. The class has no external Maven module dependencies.

### 7.1. `DirectRunner.java`: verification via `javac`

Create **library/src/main/java/clinic/library/DirectRunner.java**:

~~~java
package clinic.library;

public final class DirectRunner {
    private DirectRunner() {
    }

    public static void main(String[] args) {
        System.out.println(
                Greeter.greet(" Gradle "));
    }
}
~~~

Linux/macOS from root:

~~~bash
mkdir -p out

javac --release 17 -encoding UTF-8 -d out \
  library/src/main/java/clinic/library/Greeter.java \
  library/src/main/java/clinic/library/DirectRunner.java

java -cp out clinic.library.DirectRunner
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -encoding UTF-8 -d out library\src\main\java\clinic\library\Greeter.java library\src\main\java\clinic\library\DirectRunner.java

java -cp out clinic.library.DirectRunner
~~~

**Exact stdout:**

~~~text
Hello, Gradle!
~~~

This standalone `javac` test only confirms valid Java source. It **does not test** Gradle project dependencies, Maven resolution, outgoing variants, or a missing toolchain in `:app`.

## 8. Complete `app/build.gradle`

Create **app/build.gradle**:

~~~groovy
plugins {
    id 'application'
}

def addOldCommons = providers.gradleProperty('addOldCommons')
        .map { it.toBoolean() }
        .getOrElse(false)

def failOnConflict = providers.gradleProperty('failOnConflict')
        .map { it.toBoolean() }
        .getOrElse(false)

def requestedJdk = providers.gradleProperty('appToolchainJdk')
        .map { Integer.parseInt(it) }
        .getOrElse(17)

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(requestedJdk)
    }
}

application {
    mainClass = 'clinic.app.Main'
}

dependencies {
    implementation project(':library')

    implementation 'org.apache.commons:commons-lang3:3.14.0'

    if (addOldCommons) {
        implementation 'org.apache.commons:commons-lang3:3.12.0'
    }

    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

configurations.configureEach {
    if (failOnConflict) {
        resolutionStrategy.failOnVersionConflict()
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)
}

tasks.named('test', Test) {
    useJUnitPlatform()

    testLogging {
        events 'failed', 'skipped'
    }
}
~~~

**Explanation:**

- **application** includes the Java plugin and creates **run/installDist**.
- `:app`'s Java toolchain version comes from **appToolchainJdk**, defaulting to 17.
- **options.release=17** tells `javac` to compile for Java 17 APIs/classfile target; it does not choose which JDK installation is used.
- **implementation project(':library')** makes Gradle pick the subproject's appropriate API/runtime variants.
- **Commons Lang3 3.14.0** is declared directly.
- **addOldCommons=true** adds a second direct request for **3.12.0** of the same `group:name`.
- **failOnConflict=true** enables a policy requiring an error if a configuration must choose among multiple requested versions.
- **JUnit** lives only on test classpaths.
- There are no secrets or unmockable external services in the code.

### 8.1. Why not use two project-level repositories?

Repository declarations belong to settings policy; duplicating repositories risks divergence across subprojects. If Maven Central times out, that is a network/precondition error, not a conflict lab scenario.

### 8.2. `failOnVersionConflict` is not enabled by default in Gradle

Gradle's default version resolution strategy handles multiple requests for the same module. **failOnVersionConflict()** is an extra check a team can enable to prevent accidental dependency upgrades. It is a policy, not an error that always happens automatically whenever two versions appear.

### 8.3. Do not use `options.release` to fix a missing toolchain

A toolchain requires a Java compiler installation. **options.release.set(17)** instructs the already-selected compiler to target Java 17 language/APIs. If no JDK satisfies the toolchain specification, the compiler cannot even start just because `--release` is set.

## 9. `Main.java`: Using Both a Project and External Dependency

Create **app/src/main/java/clinic/app/Main.java**:

~~~java
package clinic.app;

import clinic.library.Greeter;
import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static String message() {
        return "APP=" + Greeter.greet(" Gradle ");
    }

    public static String normalized() {
        return "COMMONS=" +
                StringUtils.upperCase(
                        "java 17", Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(message());
        System.out.println(normalized());
    }
}
~~~

Main uses:
1. **:library** via a Gradle project dependency.
2. **org.apache.commons:commons-lang3** via Maven Central.

**Exact stdout of Java Main when the baseline runs successfully:**

~~~text
APP=Hello, Gradle!
COMMONS=JAVA 17
~~~

This is Main's stdout, not the entire Gradle console. When running the **run** task, Gradle may print task statuses/warnings and varying timings.

## 10. `AppTest.java`: Regression Across Both Dependency Branches

Create **app/src/test/java/clinic/app/AppTest.java**:

~~~java
package clinic.app;

import clinic.library.Greeter;
import java.util.Locale;
import org.apache.commons.lang3.StringUtils;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void projectDependencyWorks() {
        assertEquals(
                "Hello, Gradle!",
                Greeter.greet(" Gradle "));
    }

    @Test
    void externalDependencyWorks() {
        assertEquals(
                "JAVA 17",
                StringUtils.upperCase(
                        "java 17", Locale.ROOT));
    }
}
~~~

Two methods test the output of the project dependency and the Maven dependency. The Test task uses JUnit Platform via **useJUnitPlatform()**. Verify that two tests are actually discovered, not `NO-SOURCE`/`SKIPPED`.

## 11. Baseline: Run Everything Before Injecting Faults

Linux/macOS:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew :library:outgoingVariants --console=plain
./gradlew clean :app:test --console=plain
./gradlew :app:run --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
.\gradlew.bat :library:outgoingVariants --console=plain
.\gradlew.bat clean :app:test --console=plain
.\gradlew.bat :app:run --console=plain
~~~

**Expectations:**
- Both `:library` and `:app` compile using Java 17.
- `AppTest` has **2 passing test methods**.
- Library outgoing JVM attribute reports 17.
- App selects the Java 17 toolchain.
- Main prints:

~~~text
APP=Hello, Gradle!
COMMONS=JAVA 17
~~~

If the baseline fails because Maven Central is unreachable, JDK 17 is missing, or the Wrapper will not run, fix the baseline first. Never trigger a fault scenario and conflate two causes.

### 11.1. What `clean` actually does

Gradle **clean** deletes build outputs inside the project, not downloaded module caches or Gradle User Home. A subsequent build can still reuse already-downloaded JUnit/Commons Lang. Do not treat `clean` as a magic “reset everything” or a fix for the root cause of a dependency conflict.

## 12. Experiment A — Detecting a Version Conflict While Gradle Still Runs

Add the older request:

~~~bash
./gradlew :app:dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  -PaddOldCommons=true \
  --console=plain
~~~

In `:app`, direct dependencies now request:
- **org.apache.commons:commons-lang3:3.14.0**.
- **org.apache.commons:commons-lang3:3.12.0**.

By default, Gradle usually selects **3.14.0**. You may see an **illustrative** report like:

~~~text
org.apache.commons:commons-lang3:3.14.0
Selection reasons:
  By conflict resolution: between versions 3.14.0 and 3.12.0

org.apache.commons:commons-lang3:3.12.0 -> 3.14.0
~~~

This is not fixed verbatim stdout. Section titles and ordering vary by Gradle version, but what matters is verifying:
- The `group:name` module matches.
- Multiple requested versions exist.
- The final selected version.
- The selection reason is conflict resolution.

### 12.1. Inspecting the dependency tree

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  -PaddOldCommons=true \
  --console=plain
~~~

The line **3.12.0 -> 3.14.0** (when shown in the report) means the older request was resolved to the newer version. Do not assume the old JAR was packaged alongside the new JAR. Gradle normally resolves a single module version per configuration.

### 12.2. Why can the build still pass?

Default version conflict resolution picks the higher version when requirements allow it. An automatically resolved conflict does not necessarily fail a task. However, automatic selection **does not guarantee** binary/source compatibility for all consumers. You must run tests and check used APIs.

### 12.3. When the older dependency comes from a transitive branch

In a real application, if `:app` depends on library X → Commons Lang3 3.12.0 and Y → 3.14.0, `dependencyInsight` helps trace the path. You do not have to edit X's source if you can upgrade X/Y or apply safe constraints. Check release notes, tests, and security advisories instead of simply picking the highest version blindly.

## 13. Experiment A Continued — Using `failOnVersionConflict` to Produce a Clear Error

Run:

~~~bash
./gradlew :app:compileJava \
  -PaddOldCommons=true \
  -PfailOnConflict=true \
  --console=plain --stacktrace
~~~

Because **failOnVersionConflict()** is enabled, Gradle must refuse to pick a single version when a module has two requested versions. The error signature resembles:

~~~text
Could not resolve all files for configuration ':app:compileClasspath'.
Conflict found for module org.apache.commons:commons-lang3
between versions 3.12.0 and 3.14.0
~~~

The message above **only illustrates the failure signature**. Gradle may include **Execution failed for task**, variant/dependency paths, or suggestions depending on version.

### 13.1. Why use `compileJava` to confirm the error?

The `dependencies` report task can render an unresolved graph leniently and still print a report. `compileJava` actually must resolve the compile classpath to compile, so a conflict on that classpath causes a clear nonzero exit.

### 13.2. Fix for the lab

Remove the 3.12.0 requirement:

~~~bash
./gradlew :app:compileJava \
  -PfailOnConflict=true \
  --console=plain

./gradlew :app:dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  -PfailOnConflict=true \
  --console=plain
~~~

After fixing, only Commons Lang3 3.14.0 remains as required by the lab. Verify end-to-end:

~~~bash
./gradlew :app:test :app:run \
  -PfailOnConflict=true \
  --console=plain
~~~

Expect both tests to pass and Main to print both lines properly. **Keep the strict conflict policy** enabled during verification to prove the version requests are aligned, rather than simply turning off the policy to make the error disappear.

### 13.3. Fix in a real project

When a conflict arises across multiple subprojects/transitive libraries:

1. Find all requested versions with `dependencyInsight`.
2. Determine why each dependency requests its version.
3. Check compatibility and known vulnerabilities.
4. Consider upgrading direct dependencies, adjusting version constraints, or using a BOM/platform.
5. Use dependency locking to keep the verified graph stable.
6. Run compilation, unit tests, integration tests, and runtime smoke tests.
7. Never force down to an older version if another library needs newer APIs.

## 14. Dependency Constraints and `strictly`

A **dependency constraint** describes a version requirement on a module if that module is resolved. It does not by itself add a dependency to the classpath.

Groovy DSL **extension policy** snippet, do not paste verbatim into the lab's `build.gradle`:

~~~groovy
dependencies {
    constraints {
        implementation('org.apache.commons:commons-lang3') {
            version {
                strictly '3.14.0'
            }
            because 'Approved and tested API compatibility'
        }
    }
}
~~~

Differences among:
- **require:** minimum version / compatibility requirement under Gradle rich versions.
- **prefer:** preferred version, overridable if other requirements are stronger.
- **strictly:** hard constraint to a version/range.
- **reject:** excludes disallowed versions.

**Important note:** strict constraints at the same level or across levels follow precedence rules; `resolutionStrategy.force` or consumer rules can still override them. Do not describe `strictly` as an absolute un-overridable guarantee in every situation. Consult Gradle dependency constraints docs to understand real graphs.

### 14.1. Why not abuse `force`?

~~~groovy
configurations.configureEach {
    resolutionStrategy.force(
        'org.apache.commons:commons-lang3:3.12.0'
    )
}
~~~

This snippet is an **anti-pattern if used blindly**: forcing 3.12.0 can cause a consumer expecting 3.14.0 APIs to hit **NoSuchMethodError** or wrong behavior at runtime. Forcing does not magically create compatibility.

Only force when compatibility is verified, scoped narrowly, documented with a reason, covered by tests, and you know which configurations it affects.

### 14.2. Platform/BOM and version catalog

- **Version catalog** centralizes version/alias declarations in build scripts.
- **Platform/BOM** propagates version constraints across appropriate modules/dependencies.
- **Dependency locking** records selected module versions so resolution is repeatable.
- **Dependency verification** verifies artifact provenance/integrity per policy.

These techniques complement one another, yet **do not fix a Java 21 variant mismatch or a missing JDK 99 toolchain**. Never use a dependency-layer mechanism to paper over a failure from another layer.

## 15. Experiment B — No Matching Variant from Java 17/21

Before triggering the fault, inspect the producer:

~~~bash
./gradlew :library:outgoingVariants \
  -PproducerVariantJdk=17 \
  --console=plain
~~~

In outgoing **apiElements** and **runtimeElements**, JVM compatibility is 17.

Flip the invalid metadata switch:

~~~bash
./gradlew :library:outgoingVariants \
  -PproducerVariantJdk=21 \
  --console=plain
~~~

Now the producer reports **org.gradle.jvm.version=21**. Java source and bytecode **still target 17**. This is a synthetic metadata fault for learning variant selection, **not a real Java 21 artifact**.

Try the consumer:

~~~bash
./gradlew :app:compileJava \
  -PproducerVariantJdk=21 \
  --console=plain --stacktrace
~~~

App requests a Java 17 API variant, whereas `:library` now advertises minimum Java 21. Gradle may report:

~~~text
No matching variant of project :library was found.
The consumer was configured to find a library for use
during compile-time, compatible with Java 17.
The producer declares compatibility with Java 21.
~~~

The message is illustrative; read the **candidate variants and rejected attributes** in the actual log. When the error occurs during dependency/variant selection, **`javac` may never run**.

### 15.1. Why does Gradle reject it?

A JVM 17 runtime cannot execute class files requiring JVM 21. Producer minimum 21 is not a compatible variant for a consumer targeting 17. Variant matching catches compatibility mismatches early instead of letting the build succeed and crash in production.

### 15.2. Inspecting consumer attributes

~~~bash
./gradlew :app:resolvableConfigurations \
  --configuration compileClasspath \
  --console=plain
~~~

Look at **compileClasspath** attributes such as:
- **org.gradle.usage=java-api**.
- **org.gradle.category=library**.
- **org.gradle.jvm.version=17**.
- Other attributes per Gradle/plugin conventions.

Compare against **:library:outgoingVariants**. If the real failure is a usage/category mismatch, bumping the JDK will not fix the root cause.

### 15.3. Fixing the variant in the lab

Because the real bytecode targets 17, restoring the metadata to 17 is accurate:

~~~bash
./gradlew :app:compileJava \
  -PproducerVariantJdk=17 \
  --console=plain

./gradlew :app:test :app:run \
  -PproducerVariantJdk=17 \
  --console=plain
~~~

Verify the build no longer reports No matching variant and test output is unchanged. That is the proper fix **in the lab**, where metadata was the sole element intentionally altered.

### 15.4. For a real library built with Java 21, how to fix?

**Never lower advertised minimum JVM to 17** if the library is compiled to Java 21 bytecode or uses Java 21-only APIs. The two valid options are:

1. **Keep the consumer on Java 17:** compile the producer with bytecode/API target 17 (e.g., an appropriate toolchain and **options.release=17**), replace Java 21-only APIs, run regressions on Java 17, then publish metadata 17.
2. **Upgrade the whole system to Java 21:** upgrade consumer compiler target, test/app/CI/production JDKs, images, plugin compatibility, and handle backward compatibility.

If you only fake the metadata, Gradle may select the variant, yet JVM 17 will throw **UnsupportedClassVersionError** when loading Java 21 class files.

## 16. Reading Variants and Attributes Systematically

A component may expose:

~~~text
library-1.0:
  apiElements       -> java-api
  runtimeElements   -> java-runtime
  sourcesElements   -> documentation
  javadocElements   -> documentation
~~~

Names are diagnostic. Gradle uses **attribute compatibility and disambiguation rules**.

| Attribute | Common values | Meaning |
| --- | --- | --- |
| **org.gradle.usage** | `java-api` / `java-runtime` | Compile or runtime usage |
| **org.gradle.category** | `library` / `platform` / `documentation` | Component kind |
| **org.gradle.libraryelements** | `jar` / `classes` | Binary/source artifact form |
| **org.gradle.dependency.bundling** | `external` / `embedded` / `shadowed` | Dependency packaging approach |
| **org.gradle.jvm.version** | `11` / `17` / `21` | JVM compatibility requirement |
| **org.gradle.jvm.environment** | `standard-jvm` / `android` | JVM environment |
| **org.jetbrains.kotlin.platform.type** | `jvm` / `js` / `androidJvm` | Kotlin ecosystem platform when present |
| **Custom attributes** | flavor, architecture | Rules defined by plugins/teams |

### 16.1. No matching vs ambiguous variants

- **No matching variant:** no producer candidate is compatible.
- **Ambiguous variants:** multiple producer candidates are compatible, with no disambiguation rule capable of picking one.
- **Missing attribute:** one side omitted an attribute; check default compatibility/missing-value rules before concluding it fails.
- **Incorrect attribute:** producer advertises an attribute not matching the actual artifact, causing wrong resolution even if code compiles.

When ambiguous, analyze the remaining candidates; do not assume the Java toolchain is broken. When no matching variant is found, identify **which attribute was rejected** and why.

### 16.2. A capability conflict is not a version conflict

Two modules with different `group:name` can provide the same capability (for instance, two implementations of the same API). Gradle may need to choose one provider. This differs from two versions of the **same** Commons Lang3 module.

When facing a capability conflict:
1. List the providers and capability identifier.
2. Determine the intended provider.
3. Consider excludes/substitution/`capabilitiesResolution` with justification.
4. Verify runtime behavior.
5. Never force a version of one module to resolve two distinct providers.

### 16.3. Do not force configuration selection to bypass attributes

Picking a named producer configuration directly bypasses variant-aware matching and can fetch wrong artifacts or miss transitive dependencies. Only do this when a published component has a special contract and you understand the consequences.

## 17. Experiment C — Java Toolchain Not Found

First:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
~~~

**./gradlew --version** reflects the Gradle runtime/JVM used by the build. **javaToolchains** lists Java installations discovered by Gradle along with metadata (JDK/JRE, vendor, version, path, architecture).

Trigger the error:

~~~bash
./gradlew :app:compileJava \
  -PappToolchainJdk=99 \
  -Dorg.gradle.java.installations.auto-download=false \
  --console=plain --stacktrace
~~~

Now `:app` requests compiler **languageVersion 99**, a Java version absent from the lab environment. **auto-download=false** prevents JDK provisioning so the outcome focuses on local toolchain matching. `:library` still uses toolchain 17.

Illustrative failure signature:

~~~text
No matching toolchains found for requested specification:
languageVersion=99
~~~

Or an equivalent message **Cannot find a Java installation matching...** depending on Gradle version and toolchain provisioning policy. Do not rely on the exact wording of the exception message.

### 17.1. Why doesn't `options.release=17` prevent this error?

**options.release=17** is an argument passed to the **already-selected `javac`**. If Gradle cannot locate a `javac` satisfying the toolchain specification, the compiler never launches. Thus release target 17 never gets a chance to apply.

### 17.2. Fix

~~~bash
./gradlew :app:compileJava \
  -PappToolchainJdk=17 \
  -Dorg.gradle.java.installations.auto-download=false \
  --console=plain
~~~

If it still fails because JDK 17 is not installed/detected:
- Install JDK 17 from a trusted source.
- Inspect **javaToolchains**.
- Check **JAVA_HOME**, auto-detection sources, and **org.gradle.java.installations.paths/fromEnv**.
- If using auto-provisioning, configure a valid toolchain resolver repository with proper network/TLS/access permissions.
- Check Gradle Wrapper/Daemon JVM compatibility.
- Re-run compiler/tests without arbitrarily lowering the release target.

### 17.3. Auto-download does not guarantee a JDK is always available

Gradle can download toolchains **only if** a matching resolver/repository is configured. A project without a resolver or a network-restricted CI runner can still lack the JDK. Therefore, in CI, using **setup-java** or a managed container/JDK image is explicit and reliable.

### 17.4. Gradle JVM and toolchain come from two different sources

A project can run Gradle on JDK 21 while compiling Java 17 via toolchain 17. However, if the Gradle Wrapper cannot even launch on its JDK, the build fails **before project toolchains are resolved**. When diagnosing, always record both the Gradle version and Gradle JVM, not only `languageVersion` in `build.gradle`.

## 18. Comparing Java Source, Java Bytecode, and Variant Metadata

~~~text
Java sources
    |
    v
JDK compiler (toolchain)
    |
    +-- options.release / source/target compatibility
    v
class files with major version
    |
    +-- org.gradle.jvm.version advertised by producer
    v
consumer variant selection
    |
    v
runtime JVM loads .class
~~~

### 18.1. Major class version

The Java 17 class file major version is **61**. The Java 21 class file major version is **65**. If JVM 17 attempts to load major version 65, **UnsupportedClassVersionError** occurs.

To inspect after baseline compilation:

~~~bash
./gradlew :library:classes :app:classes --console=plain

javap -verbose \
  library/build/classes/java/main/clinic/library/Greeter.class
~~~

Look for **major version: 61**. That is the expected output for a class compiled with **--release 17**. On Windows:

~~~powershell
javap -verbose library\build\classes\java\main\clinic\library\Greeter.class
~~~

### 18.2. Metadata and binaries must stay consistent

In the lab, `producerVariantJdk=21` intentionally **disagrees with the bytecode** to teach Gradle variant matching. Never use this trick to ship artifacts. In real builds, a producer's minimum JVM must reflect the minimum version required by its bytecode and used APIs.

### 18.3. Why not bump the consumer target to 21 just to pass Gradle?

If CI/production is still on JDK 17, targeting 21 in the consumer causes compiler/runtime failures. Every decision to raise the Java target impacts Docker images, server runtimes, app distributions, tests, libraries, JVM monitoring, and user support.

## 19. Reproduction and Recovery Command Matrix

| Case | Fault command (append to `./gradlew`) | Primary error | Recovery |
| --- | --- | --- | --- |
| Version | `:app:compileJava -PaddOldCommons=true -PfailOnConflict=true` | Module version conflict | `:app:compileJava -PfailOnConflict=true` |
| Variant | `:app:compileJava -PproducerVariantJdk=21` | No matching variant Java 17/21 | `:app:compileJava -PproducerVariantJdk=17` |
| Toolchain | `:app:compileJava -PappToolchainJdk=99 -Dorg.gradle.java.installations.auto-download=false` | Missing JDK 99 | `:app:compileJava -PappToolchainJdk=17` |

Run each case independently from the baseline; **do not combine fault properties from different cases**. After each fix, run **:app:test :app:run** to uncover any remaining hidden errors.

### 19.1. End-to-end command after all fixes

~~~bash
./gradlew clean :app:test :app:run \
  -PaddOldCommons=false \
  -PfailOnConflict=true \
  -PproducerVariantJdk=17 \
  -PappToolchainJdk=17 \
  --console=plain
~~~

Expectations:
- Module graph has no Commons Lang3 conflict.
- Producer API/runtime variants advertise JVM 17.
- App compiler finds JDK 17.
- Two JUnit tests pass.
- Java Main prints:

~~~text
APP=Hello, Gradle!
COMMONS=JAVA 17
~~~

## 20. Gradle Tools Corresponding to Each Error Layer

### 20.1. `dependencies`

~~~bash
./gradlew :app:dependencies \
  --configuration compileClasspath \
  --console=plain

./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --console=plain
~~~

Displays the dependency graph for a configuration. It can resolve metadata without necessarily downloading every JAR artifact file.

### 20.2. `dependencyInsight`

~~~bash
./gradlew :app:dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
~~~

Reveals the selected version, participating version requests, and selection reasons such as **By conflict resolution**, **By constraint**, **Forced**, or **Selected by rule**. Add **--all-variants** when inspecting candidates.

### 20.3. `outgoingVariants`

~~~bash
./gradlew :library:outgoingVariants --console=plain
~~~

Inspects producer variants and published attributes/outputs. Especially useful for Java 17/21 mismatches, usage/category/libraryelements, or capability cases.

### 20.4. `resolvableConfigurations`

~~~bash
./gradlew :app:resolvableConfigurations \
  --configuration compileClasspath \
  --console=plain
~~~

Inspects consumer configurations and requested attributes. Comparing against `outgoingVariants` pinpoints exactly which attributes are incompatible.

### 20.5. `javaToolchains`

~~~bash
./gradlew -q javaToolchains
~~~

Displays discovered JDKs/JREs with version/vendor/installation details. Not a Maven dependency or Gradle Daemon version report.

### 20.6. `--stacktrace`, `--info`, `--debug`

- **--stacktrace:** exception/cause chain.
- **--info:** additional task/configuration/dependency/toolchain details, may include internal paths.
- **--debug:** very verbose, may contain secrets; use only in controlled environments when genuinely needed.

**--console=plain** makes logs easier to read, not a security flag. Build Scans can be helpful, but publish only when server/permissions/data policies permit.

## 21. Finding Root Cause When One Command Prints Many Messages

A reliable workflow:

1. Identify the **failed task** and **configuration** in the error.
2. Identify the phase: settings/plugin, dependency resolution, variant selection, toolchain, compiler, test, or runtime.
3. Extract **What went wrong** and the deepest meaningful root cause.
4. If version-related, run `dependencyInsight`.
5. If variant-related, compare producer/consumer attributes.
6. If toolchain-related, run `javaToolchains` and `--version`.
7. Change only one property/configuration targeting the identified cause.
8. Re-run the exact failing command.
9. Run full compile/test/run.
10. Write an MRE with command, expected, actual, fix, and regression result.

If fixing a version conflict reveals No matching variant next, do not conclude the version fix was wrong; the second fault was likely masked earlier. Evaluate each layer by its own evidence.

## 22. Caches: When Relevant, When Irrelevant

Common Gradle caches:

| Mechanism | What does it store? | Can it fix a conflict? |
| --- | --- | --- |
| Dependency cache | Module metadata and downloaded artifacts | Cannot alter version requirements |
| Task output build cache | Outputs of cacheable tasks | Cannot fix outgoing attributes/toolchains |
| Configuration cache | Configuration model/task graph | Can retain config state but cannot cure wrong declarations |
| `UP-TO-DATE` | Valid workspace inputs/outputs | Not a version resolution mechanism |
| Gradle daemon state | JVM/process state | Can cause separate issues, but does not change source declarations |

**--refresh-dependencies** makes Gradle check for updated dependency metadata/artifacts, reusing cached bytes if unchanged. It will not download JDK 99 or turn a Java 21 producer into Java 17.

**--no-build-cache** prevents task output cache restoration, though tasks can still be `UP-TO-DATE`. **--rerun-tasks** forces task execution, useful for certain diagnostics, yet unnecessary to prove a conflict exists; it slows builds and masks incremental optimizations.

**clean** does not delete all of Gradle User Home. Avoid deleting **~/.gradle/caches/** unless you have an evidence-backed hypothesis of cache corruption and test in an isolated environment.

## 23. Dependency Locking Once the Graph Is Fixed

After resolving version conflicts and passing tests, a project can enable dependency locking in `:app`:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

This is an **extension snippet**, not part of the lab's baseline `build.gradle`. Then resolve the configurations to lock:

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --write-locks \
  --console=plain
~~~

Gradle can generate a lockfile in `:app`. Commit and review lockfiles per policy, and use **--update-locks** or **--write-locks** when intentionally upgrading versions.

### 23.1. A lockfile does not solve a Java 17/21 mismatch

A lockfile can pin Commons Lang3 3.14.0; it **does not change** **org.gradle.jvm.version** or install JDK 17. Never apply module locking to a target/runtime issue.

### 23.2. A lockfile does not replace verification

Locking keeps selected module versions stable. Dependency verification/checksums and repository trust protect integrity. Tests ensure behavior. Each layer serves a distinct purpose.

### 23.3. Do not use dynamic versions carelessly

A dependency like **3.+** can resolve to a new release whenever metadata caches refresh. That makes CI and developer builds hard to reproduce. Pin versions or use constraints/locking as required; never let a dependency silently upgrade just because a repository published a new artifact today.

## 24. Anti-Patterns to Avoid

| Anti-pattern | Why is it dangerous? | Right approach |
| --- | --- | --- |
| Forcing Commons Lang3 to 3.12.0 because “the old one was fine” | API/ABI mismatch with other libraries | `dependencyInsight` and tests |
| Immediately dropping `failOnVersionConflict` | Hides graph consistency policy | Align/apply version constraints |
| Declaring producer min JVM 17 when classes are Java 21 | JVM 17 can crash | Lower actual bytecode/APIs or upgrade consumer |
| Bumping consumer target to 21 while runtime is 17 | `UnsupportedClassVersionError` | Upgrade runtime alongside policy |
| Setting `options.release=17` to fix missing JDK 99 | Release flag cannot find a compiler | Fix toolchain and JDK installations |
| Enabling `--offline` on an empty cache | Triggers missing-artifact errors | Warm caches / check network |
| Using `--refresh-dependencies` to fix variants | Does not affect real attributes | `outgoingVariants`/`resolvableConfigurations` |
| Deleting all of `~/.gradle/caches` | Affects multiple repos and obscures root cause | Isolate precisely |
| Selecting `runtimeElements` by name to bypass compatibility | Can grab wrong artifacts | Keep variant-aware matching |
| Changing Wrapper/plugin/JDK simultaneously | Unknown which factor fixed it | Change one variable at a time (A/B) |
| Disabling warnings/validation | Hides compatibility bugs | Fix the model |
| Compiling only and calling it fixed | Runtime/packaging can still break | Test/run/smoke test |
| Treating intentional lab failure as a Gradle bug | Experiments are designed to fail | Distinguish intentional failures |
| Posting `--debug` logs with tokens on public issues | Leaks sensitive data | Sanitize, use internal channels |

## 25. Harder Production Scenarios

### 25.1. Library A wants old Commons Lang3, B wants new

Do not inspect only direct declarations in `app`. Run **dependencyInsight** to see **A -> Commons 3.12.0** and **B -> Commons 3.14.0**. Check:
- Is there a release of A compatible with 3.14?
- Does a BOM/platform manage the library suite?
- Which constraint is selecting the actual version?
- Is Gradle Module Metadata richer than the POM?
- Are there unresolved security advisories?

If 3.14 must be selected, compile and test the entire app; do not assume selection alone guarantees binary compatibility.

### 25.2. A Java 21 library from another team

The producer may publish **apiElements** min 21. A Java 17 app cannot select the variant. Rather than forcing the attribute down to 17:
- Agree with the library team to build a Java 17 API target if Java 17 consumers remain supported.
- Or upgrade consumer Java toolchain/production JVM to 21 in a controlled way.
- Review release compatibility and the supported runtime matrix.
- Publish accurate attributes and verify consumption from a Java 17 test project.

### 25.3. CI reports missing JDK 17 while IDE runs fine

Possible causes:
- The IDE has JDK 17 installed; the runner does not.
- CI `JAVA_HOME` points to a JRE or different JDK.
- CI lacks an auto-provisioning resolver.
- Architecture/vendor filters are too strict.
- Gradle Daemon JVM and `JavaCompile` toolchain differ.
- Container image changed between runs.

Read **javaToolchains** and **--version** from **the CI runner itself**, never substituting output from a developer's laptop.

### 25.4. Old Gradle plugin with a new Gradle Wrapper

A plugin API error can appear before dependency/variant/toolchain errors. Record the plugin version, Gradle version, and compatibility matrix. Do not force dependencies or alter Java targets when the real cause is an incompatible Gradle plugin.

### 25.5. Capability conflict

Two modules providing the same capability are not multiple versions of the same `group:name`. Inspect providers and capability IDs, and configure selection/excludes deliberately. Never call **resolutionStrategy.force** on one version pretending the conflict is solved.

## 26. CI Regression Using Java 17

Example `.github/workflows/gradle-conflict-lab.yml`:

~~~yaml
name: Gradle dependency variant toolchain clinic

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Compile and test
        run: |
          ./gradlew clean :app:test \
            -PaddOldCommons=false \
            -PfailOnConflict=true \
            -PproducerVariantJdk=17 \
            -PappToolchainJdk=17 \
            --console=plain

      - name: Verify Java output
        shell: bash
        run: |
          actual="$(./gradlew -q :app:run)"
          expected="$(printf '%s\n' \
            'APP=Hello, Gradle!' \
            'COMMONS=JAVA 17')"
          test "$actual" = "$expected"

      - name: Store JUnit XML
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: java17-conflict-clinic-tests
          path: app/build/test-results/test/TEST-*.xml
          if-no-files-found: warn
          retention-days: 14
~~~

This job **only runs the fixed baseline**, never intentionally triggering a failure in a production workflow. If you want automation testing negative cases, build a harness verifying **nonzero exit codes and expected failure signatures**. Never use **|| true** to turn failures into `BUILD SUCCESSFUL`.

### 26.1. What CI must control

- Wrapper version pinned in the repository.
- JDK 17 toolchain available.
- Trusted Maven Central/mirror with TLS.
- No uncontrolled dynamic library versions.
- Avoid mixing CPU/OS/architecture when comparing toolchain behavior.
- Never grant publish/signing secrets to untrusted pull requests.
- When uploading JUnit XML, ensure logs/reports contain no PII/secrets.
- If CI fails due to network issues, do not label it a lab version conflict.

## 27. Writing a Minimal Reproducible Issue

A good ticket needs:

~~~markdown
# Gradle issue: version / variant / toolchain conflict

## Environment
- Gradle Wrapper: exact version
- Gradle JVM: JDK vendor and version
- Java compiler toolchain: requested version
- OS/architecture: relevant values

## Steps to reproduce
1. Run exact Wrapper command.
2. Observe task and configuration.
3. Compare producer/consumer or version selection report.

## Expected
Describe the contract that should hold.

## Actual
Exact error category and essential cause chain.

## Evidence
- Dependency: dependencyInsight excerpt
- Variant: outgoingVariants + resolvableConfigurations excerpt
- Toolchain: javaToolchains excerpt

## Fix / verification
One changed property or configuration and repeated compile/test/run.

## Data hygiene
No passwords, private URLs, tokens or real customer records.
~~~

Replace the template fields with actual results before submitting. Do not upload all of **~/.gradle/**, private source, or huge debug logs unnecessarily. If reports contain usernames/internal paths, redact consistently while keeping attribute names, versions, and error categories intact.

## 28. Practice Exercises

### Exercise 1 — Clean baseline

Set up all files, run **clean :app:test** then **:app:run**, and record the two test results and two stdout lines.

### Exercise 2 — Standalone `javac`

Run `Greeter`/`DirectRunner` with **javac --release 17**. Why is this not a test of Gradle versions/variants/toolchains?

### Exercise 3 — Observing conflict without build failure

Enable **addOldCommons=true** without strict policy and run `dependencyInsight`. Which version is selected and why?

### Exercise 4 — Fail on conflict

Add **failOnConflict=true** and run `:app:compileJava`. Identify the `group:name`, requested versions, and failing configuration.

### Exercise 5 — Verified recovery

Disable `addOldCommons` while keeping `failOnConflict`; run compile/test/run. Why is keeping the policy after fixing better verification than disabling the policy?

### Exercise 6 — Testing a constraint

On a test branch, use **strictly 3.14.0** and read the selection reason. How does a constraint differ from a dependency declaration?

### Exercise 7 — Testing `force` safely

Force 3.12.0 in a sandbox, inspect the graph, and run tests. Why can forcing cause runtime errors even when Gradle resolution succeeds?

### Exercise 8 — Producer attributes

Run `outgoingVariants` with `producerVariantJdk` 17 then 21. Note the difference in **org.gradle.jvm.version**.

### Exercise 9 — Consumer attributes

Run `resolvableConfigurations` for app `compileClasspath`. Locate **org.gradle.usage** and JVM compatibility.

### Exercise 10 — No matching variant

Enable `producerVariantJdk=21` and run app `compileJava`; explain why this is a **synthetic metadata mismatch** rather than a JDK 21 compiler failure.

### Exercise 11 — Fixing the variant

Return `producerVariantJdk` to 17. Explain why this is right in the lab, yet a real Java 21 artifact must never have its metadata lowered to 17.

### Exercise 12 — Real Java 21 producer

If JDK 21 is available, create a real producer targeting 21 on a separate branch and test a 17 consumer. Propose two fixes that preserve runtime compatibility.

### Exercise 13 — Toolchain report

Run `javaToolchains` and list discovered JDK installations. Distinguish the JVM running Gradle from the `javac` toolchain.

### Exercise 14 — Missing JDK 99

Enable `appToolchainJdk=99` with `auto-download=false`. Confirm the failure truly concerns the JDK, not Maven dependencies.

### Exercise 15 — Fixing the JDK requirement

Return `appToolchainJdk` to 17. Verify compile/test/run. Why is `options.release=17` insufficient to find `javac`?

### Exercise 16 — Inspecting bytecode

Run `javap -verbose` on `Greeter.class` after baseline compilation, locate **major version 61**, and connect it to the Java 17 runtime.

### Exercise 17 — Dependency locking

After fixing the conflict, enable `lockAllConfigurations` in `:app` and generate a lockfile for the configuration to protect. When changing versions, update locks under review.

### Exercise 18 — Capability conflict

Explain why two logging implementations providing the same capability differ from two Commons Lang3 versions of the same `group:name`.

### Exercise 19 — CI verification

Design a JDK 17 CI pipeline running compile/test/run. Never suppress failures with `--continue` or `|| true`.

### Exercise 20 — Bug report

Write three minimal issue reports, each containing command, expected/actual, Gradle version, JVM/toolchain, evidence, fix, and regression check.

## 29. Self-Check Questions

1. What is a version conflict?
2. How does Gradle select a version by default when multiple requests exist?
3. What does `failOnVersionConflict()` do?
4. Does every conflict fail the build by default?
5. How does `dependencyInsight` differ from `dependencies`?
6. How do requested and selected versions differ?
7. Why does `compileClasspath` differ from `runtimeClasspath`?
8. Does a constraint add a module to the graph by itself?
9. How does `strictly` differ from `prefer`?
10. What consequences can `resolutionStrategy.force` cause?
11. Does a version catalog force all transitive dependencies to the same version?
12. What problem does dependency locking solve?
13. Does a lockfile install JDK 17?
14. What is a variant?
15. Does Gradle select variants by name or by attributes?
16. How does `org.gradle.usage=java-api` differ from `java-runtime`?
17. Is `org.gradle.category=platform` the same as `library`?
18. What does `org.gradle.jvm.version` represent?
19. Can a producer minimum 21 be used in a consumer 17?
20. Can a producer minimum 17 be used in a consumer 21?
21. Which side does `outgoingVariants` inspect?
22. Which side does `resolvableConfigurations` inspect?
23. How does No matching variant differ from ambiguous variants?
24. Is a capability conflict the same as a version conflict?
25. Why doesn't the lab need JDK 21 to create a variant mismatch?
26. Why shouldn't metadata be lowered if real bytecode is Java 21?
27. Does a toolchain select the compiler or the bytecode target?
28. Does `options.release=17` install JDK 17?
29. What information does `javaToolchains` report?
30. When does the JDK running Gradle differ from the compiler toolchain?
31. Which layer does `appToolchainJdk=99` fail at?
32. Does Gradle always auto-download JDKs?
33. What is the Java 17 class file major version?
34. Is `UnsupportedClassVersionError` from Gradle variant matching or the JVM runtime?
35. Does `--refresh-dependencies` download JDK 99?
36. Why does deleting `~/.gradle/caches` not fix version requests?
37. Why is checking the exact error category essential?
38. Why might three simultaneous errors only show one?
39. What do the two JUnit tests in the lab verify?
40. What two stdout lines does Main produce?
41. Why should `./gradlew :app:run` be used for an app consuming Maven libraries?
42. Does passing compilation guarantee passing runtime?
43. For a real Java 21 producer, what are the two safe fixes?
44. Why must signing secrets never be given to untrusted PRs?
45. When can a fix be considered complete?

**Suggested answers:** (1) multiple requested versions for the same module; (2) selects a compatible version by default, usually higher; (3) fails instead of auto-selecting; (4) no; (5) full tree vs paths/selection reasons; (6) requests vs final outcome; (7) different usage/variants; (8) no; (9) hard constraint vs preference; (10) binary/runtime mismatches; (11) no; (12) keeps resolved versions stable; (13) no; (14) one way of providing a component; (15) attributes; (16) compile vs runtime; (17) no; (18) minimum JVM compatibility; (19) no; (20) yes; (21) producer; (22) consumer; (23) zero candidates vs multiple candidates; (24) no; (25) controlled metadata change; (26) runtime can crash; (27) JDK installation; (28) no; (29) discovered JDKs; (30) Gradle runtime and compiler have separate selection; (31) toolchain selection; (32) no, needs a resolver; (33) 61; (34) JVM runtime; (35) no; (36) declarations/requirements are still wrong; (37) avoids fixing the wrong layer; (38) fails early; (39) project dependency and external dependency; (40) `APP=Hello, Gradle!` and `COMMONS=JAVA 17`; (41) accurate `runtimeClasspath`; (42) no; (43) compile producer for 17 or upgrade consumer/runtime to 21; (44) protects credentials; (45) graph/variants/JDK accurate and compile/test/run pass.

## 30. Practice QA Checklist

- [ ] Used Gradle Wrapper and a supported JDK 17.
- [ ] Have `settings.gradle`, `:library`, and `:app` build scripts.
- [ ] Have `Greeter.java`, `DirectRunner.java`, `Main.java`, and `AppTest.java` in exact paths/packages.
- [ ] Baseline compile/test/run pass with two JUnit tests.
- [ ] Main stdout is `APP=Hello, Gradle!` and `COMMONS=JAVA 17`.
- [ ] `javac` `DirectRunner` stdout is `Hello, Gradle!`.
- [ ] Commons Lang3 3.12.0 and 3.14.0 create distinct version requests.
- [ ] Default Gradle resolves the conflict without failing.
- [ ] `dependencyInsight` shows selected version and reason.
- [ ] `failOnVersionConflict` produces a failure when two versions are requested.
- [ ] After fixing, kept strict policy and the graph has no lab conflict.
- [ ] Did not use `force` to mask missing API compatibility.
- [ ] Library `outgoingVariants` defaults to `org.gradle.jvm.version=17`.
- [ ] `producerVariantJdk=21` triggers No matching variant against consumer 17.
- [ ] Understood that lab variant 21 is synthetic metadata, not real 21 bytecode.
- [ ] Never misdeclare min JVM in real products.
- [ ] Cross-checked consumer `resolvableConfigurations`.
- [ ] Distinguished usage/category/libraryelements/capability attributes.
- [ ] `appToolchainJdk=99` causes missing JDK compiler error.
- [ ] `javaToolchains` shows JDK 17 is selectable.
- [ ] Did not confuse toolchain selection with `options.release`.
- [ ] Did not confuse Gradle Daemon JVM with the Java compiler.
- [ ] Did not use `--refresh-dependencies` to fix variants/toolchains.
- [ ] Did not delete Gradle caches without an evidence-backed hypothesis.
- [ ] Ran the three faults individually, not enabled simultaneously.
- [ ] Every fault has reproduction and recovery commands.
- [ ] Re-ran compile, unit tests, and runtime Main after fixing.
- [ ] Used dependency constraints/locking only while understanding their scope.
- [ ] Reviewed/redacted logs and ensured no secrets leak.
- [ ] CI runs on JDK 17 and verifies real output.
- [ ] Issue reports state exact category, versions, attributes, and toolchain specs.

## 31. Official Gradle Documentation

- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Gradle — Understanding Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html)
- [Gradle — Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html)
- [Gradle — Rich Dependency Versions](https://docs.gradle.org/current/userguide/dependency_versions.html)
- [Gradle — Resolving Dependency Conflicts](https://docs.gradle.org/current/userguide/dependency_constraints_conflicts.html)
- [Gradle — Variant-Aware Dependency Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html)
- [Gradle — Variants and Attributes](https://docs.gradle.org/current/userguide/variant_attributes.html)
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html)
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html)
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html)
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Gradle — Command Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html)
- [Gradle 9.1.0 Release Notes](https://docs.gradle.org/9.1.0/release-notes.html)

When using a different Wrapper version, cross-check docs and plugin APIs for that exact version. The Gradle errors quoted in this lesson are **illustrations of failure signatures**, not verbatim output across every environment.

**Conclusion:** Dependency, variant, and toolchain conflicts can all break a Java build, yet they reside at **three different layers**. For versions, inspect **dependencyInsight** and align/select verified module versions; for variants, compare producer **outgoingVariants** and consumer **resolvableConfigurations**, keeping metadata consistent with binary compatibility; for toolchains, inspect **javaToolchains** and the requested JDK without confusing it with **options.release**. The reliable way to fix them is to reproduce one fault at a time, collect evidence at the right layer, fix the root cause, and re-run compile/test/run to ensure the fix did more than silence one error message.