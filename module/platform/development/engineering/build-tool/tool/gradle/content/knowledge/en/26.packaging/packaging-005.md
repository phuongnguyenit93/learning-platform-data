# Merging Service Descriptors, Duplicate Resources, and Fat JAR Limitations in Gradle

## 1. What Is a Fat JAR and Why Can "Merging All JARs" Break an Application?

A **fat JAR**, also known as an **uber JAR** or **shaded JAR**, is a JAR archive holding an application's classes and resources together with classes/resources from selected dependencies. The typical goal is delivering a single artifact to the runtime host:

```bash
java -jar app-1.0.0-all.jar
```

However, a JAR is a ZIP file keyed by entry path names, not an "additive directory" with built-in merge semantics. If two dependencies both contain a resource named `META-INF/services/demo.spi.Greeting`, `config.properties`, `META-INF/spring.factories`, or `META-INF/LICENSE`, they **collide at the same path inside the output JAR**.

Extracting and copying files without an explicit merge policy can:

- **Keep the first file** and discard the other dependency's contribution.
- **Allow two ZIP entries with the same name**, causing many Java APIs to read only one entry or behave inconsistently.
- **Fail with a duplicate error** and abort the build.
- **Concatenate bytes in an invalid format**, corrupting metadata or producing an unreadable resource.
- **Invalidate JAR signatures** or break multi-release JAR / Java module metadata.
- **Cause `ServiceLoader` to see only one provider**, even though a normal runtime classpath sees two providers.

This topic focuses on **merging Java service descriptors**, choosing policies for **different kinds of duplicate resources**, and recognizing the **technical limitations of fat JARs** in Gradle. Never assume that simply setting `duplicatesStrategy = EXCLUDE` or `mergeServiceFiles()` solves every case.

### Learning Outcomes

After this lesson, you will be able to: explain `META-INF/services` and `ServiceLoader`; distinguish thin JARs and fat JARs; build a multi-project Java 17 workspace where two providers contribute to the same descriptor; compare a naive JAR against a Shadow JAR; use `mergeServiceFiles()` with proper duplicate handling order; inspect archive contents and runtime behavior; recognize other metadata requiring dedicated transformers; and evaluate `module-info`, signatures, ZIP64, minimization, relocation, and reproducibility.

## 2. How Thin JARs, Distributions, and Fat JARs Differ

| Form | Structure | Advantages | Trade-offs |
| --- | --- | --- | --- |
| **Thin JAR** | App JAR holds only app classes/resources; dependencies sit in separate JARs on the classpath. | Preserves metadata, signatures, and dependency structure; easy to update individual libs. | Must manage the `lib` directory/classpath during deployment. |
| **Application distribution** | Launch scripts + app JAR + multiple dependency JARs under `lib/`. | Gradle `application` plugin provides `installDist`/`distZip`; keeps JARs separate. | Not a single standalone JAR file for `java -jar` across all setups. |
| **Fat/uber JAR** | Combines classes and resources from app and dependencies into one JAR. | Single-artifact delivery, convenient for simple JVM apps. | Resource collisions, signatures, JPMS, SPI, licensing, size, classpath isolation. |
| **Executable framework archive** | E.g., Spring Boot `bootJar` using a custom launcher/layout. | Integrates framework and dependency management. | Not equivalent to "unzipping all libs into root"; use framework tooling. |

Gradle's core `jar` task normally builds a **thin JAR**; the core `application` plugin builds a distribution. For building fat JARs with advanced merging/relocation, a popular choice is GradleUp **Shadow** (`com.gradleup.shadow`). A fat JAR is not mandatory in Java: when JARs should stay separate, a distribution/classpath can be **safer and simpler**.

## 3. Java SPI Mechanism: Service Descriptors Are Structured Data

Java `ServiceLoader` implements the Service Provider Interface (SPI) pattern. A consumer declares a **service type** (interface or abstract class), while provider JARs supply implementations and a resource descriptor at:

```text
META-INF/services/<fully-qualified-binary-name-of-service>
```

If the service interface is `demo.spi.Greeting`, the resource path **must be**:

```text
META-INF/services/demo.spi.Greeting
```

The descriptor file contains **fully qualified provider class names**, one per line, UTF-8 encoded per service provider configuration file rules. For instance, one provider has:

```text
demo.providers.en.EnglishGreeting
```

Another provider has a descriptor at **the exact same path**:

```text
demo.providers.vi.VietnameseGreeting
```

On a **standard classpath** with two separate JARs, `ServiceLoader` reads both resources through the class loader and discovers both providers. Yet when building a naive fat JAR that **keeps only one descriptor**, the second provider's `.class` file may still be present in the archive while remaining **invisible to `ServiceLoader`**.

### 3.1. Descriptor Content Rules

- Each provider class name sits on its own line, e.g., `com.example.impl.ProviderA`.
- Blank lines and comments starting with `#` follow `ServiceLoader` parsing rules.
- The service type name in the path must match the **binary name** passed to `ServiceLoader.load(ServiceType.class)`.
- The provider class must actually be packaged, loadable, and satisfy the provider contract. For common classpath providers, use a public class implementing the service with a public no-arg constructor.
- Dependencies of the provider must also exist on the runtime classpath/fat JAR; merging descriptors **does not resolve missing classes**.
- When relocating packages, consider rewriting **both the descriptor filename and the class names inside it**, not just bytecode.
- For **Java modules placed on the module path**, service declarations may rely on `module-info.java` with `uses`/`provides ... with ...`; merging `META-INF/services` alone does not solve all JPMS concerns.

### 3.2. `ServiceLoader` Does Not Guarantee Business Ordering

If the app needs stable output, never rely on provider discovery order. After loading implementations, sort them by an explicit business key. In the example below, `TreeMap` ensures `en` always prints before `vi`. Discovery order can vary by class loader, archive layout, and merge implementation; never rely on "JAR A appearing before JAR B" for business logic.

## 4. `DuplicatesStrategy`: Different Choices Have Different Consequences

Gradle `Jar`/`Copy` tasks use `DuplicatesStrategy` to handle two input files mapping to **the same output path**.

| Strategy | Effect | When appropriate? | Risk for service descriptors |
| --- | --- | --- | --- |
| `EXCLUDE` | Keeps the first resource encountered and drops later duplicates. | Reasonable for truly equivalent files or when precedence is clear. | Drops provider declarations in colliding resources. |
| `FAIL` | Stops the build when a duplicate path is detected. | Good for auditing or resources that must never collide. | Fails even when two descriptors should be **merged**, unless transformers can process them. |
| `INCLUDE` | Passes duplicate entries onward through the pipeline. | When a transformer consumes all inputs and emits one valid output. | Without a transformer, multiple entries with the same path may remain; not "text merging." |
| `WARN` | Lets duplicates proceed while logging warnings per task/plugin semantics. | Useful for observing duplicates during migration. | Still requires configuring a transformer/policy and inspecting output. |
| `INHERIT` | Inherits the policy from the parent copy spec. | When structuring nested copy specs intentionally. | Can fail if no suitable parent policy exists. |

**With Shadow 9.x**, documentation states `ShadowJar` defaults to `duplicatesStrategy = EXCLUDE`. Duplicate rules apply **before** certain resource transformers; therefore, writing:

```kotlin
// Incorrect if multiple descriptors share a path and full merging is expected.
tasks.named<com.github.jengelman.gradle.plugins.shadow.tasks.ShadowJar>("shadowJar") {
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
    mergeServiceFiles()
}
```

may **pass only the first descriptor** to `ServiceFileTransformer`. Having `mergeServiceFiles()` **is not enough** if duplicate inputs were already dropped beforehand.

There are two valid ways to combine them:

1. Global `INCLUDE`, `mergeServiceFiles()`, and handle **non-service-descriptor resources** with a separate policy.
2. Global `EXCLUDE`, `mergeServiceFiles()`, and **explicitly override `META-INF/services/**` to `INCLUDE` so the transformer sees all inputs**.

In this lab, we choose **approach 2**: conservative for unknown resources, yet **allowing duplicate service descriptors through to the transformer**.

## 5. Shadow Plugin: Version, Compatibility, and Related Tasks

Use the GradleUp Shadow plugin ID:

```kotlin
plugins {
    id("com.gradleup.shadow") version "9.6.1"
}
```

Version **9.6.1** is a release published on the Gradle Plugin Portal in 2026; per Shadow's compatibility matrix, the **9.5+ line requires Gradle 9.2+ and Java 17+ to run the plugin**. To follow this configuration accurately, use a **compatible Gradle 9.2+ Wrapper** and JDK 17+ to run Gradle. The Java projects in the lab use a Java 17 toolchain. Do not invent future/nonexistent plugin versions, and do not revert the plugin ID to `com.github.johnrengelman.shadow`, which is the historical ID prior to the move to GradleUp.

Shadow normally provides the `shadowJar` task with default archive classifier `all`: when subproject `:app` has `version = "1.0.0"`, the typical output is:

```text
app/build/libs/app-1.0.0-all.jar
```

Build command:

```bash
./gradlew :app:shadowJar
```

**Do not assume `jar` and `shadowJar` are the same task.** `:app:jar` builds the standard thin artifact; `:app:shadowJar` bundles dependencies per Shadow policy. Depending on Gradle/plugin wiring, `build` may pull in additional tasks, so critical pipelines should invoke the desired artifact task explicitly.

## 6. Complete Java 17 Lab: Two Providers Contributing One Service Descriptor

The lab contains **four Gradle subprojects**:

1. `:spi` defines the `Greeting` interface.
2. `:english-provider` implements `Greeting` and supplies a descriptor at the shared path.
3. `:vietnamese-provider` implements `Greeting` and supplies a descriptor at the shared path.
4. `:app` calls `ServiceLoader` to discover providers and uses Shadow for packaging.

This example runs cleanly with a compatible Gradle Wrapper and reachable Plugin Portal. It needs no external Java libraries beyond the Shadow **build plugin**.

### 6.1. Exact Directory Tree

```text
fat-jar-services-lab/
├── settings.gradle.kts
├── spi/
│   ├── build.gradle.kts
│   └── src/main/java/demo/spi/Greeting.java
├── english-provider/
│   ├── build.gradle.kts
│   ├── src/main/java/demo/providers/en/EnglishGreeting.java
│   └── src/main/resources/META-INF/services/demo.spi.Greeting
├── vietnamese-provider/
│   ├── build.gradle.kts
│   ├── src/main/java/demo/providers/vi/VietnameseGreeting.java
│   └── src/main/resources/META-INF/services/demo.spi.Greeting
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
```

**Note:** the two descriptor files live in **two different modules**, yet share **the exact same resource path inside the JAR**. This setup demonstrates provider loss during a naive merge.

### 6.2. Root `settings.gradle.kts`

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "fat-jar-services-lab"
include(":spi", ":english-provider", ":vietnamese-provider", ":app")
```

We use `pluginManagement.repositories` to fetch the **Shadow plugin**, which is separate from project dependency repositories. All Java code in this example uses internal Gradle project dependencies, so `mavenCentral()` is not needed. If your organization uses a plugin mirror, configure the repository containing plugin markers and implementations instead of or ahead of the Plugin Portal.

### 6.3. SPI Interface

**`spi/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

**`spi/src/main/java/demo/spi/Greeting.java`:**

```java
package demo.spi;

public interface Greeting {
    String language();

    String message();
}
```

This module holds only the contract. It **does not implement** a provider itself and has no service descriptor. Both provider modules declare a compile dependency on `:spi`.

### 6.4. English Provider

**`english-provider/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":spi"))
}
```

**`english-provider/src/main/java/demo/providers/en/EnglishGreeting.java`:**

```java
package demo.providers.en;

import demo.spi.Greeting;

public final class EnglishGreeting implements Greeting {
    public EnglishGreeting() {
    }

    @Override
    public String language() {
        return "en";
    }

    @Override
    public String message() {
        return "Hello";
    }
}
```

**`english-provider/src/main/resources/META-INF/services/demo.spi.Greeting`:**

```text
demo.providers.en.EnglishGreeting
```

The service descriptor must be saved as a resource, not a Java source file, and without a `.txt` extension. The Java plugin copies it from `src/main/resources` into the provider's JAR during packaging.

### 6.5. Vietnamese Provider

**`vietnamese-provider/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":spi"))
}
```

**`vietnamese-provider/src/main/java/demo/providers/vi/VietnameseGreeting.java`:**

```java
package demo.providers.vi;

import demo.spi.Greeting;

public final class VietnameseGreeting implements Greeting {
    public VietnameseGreeting() {
    }

    @Override
    public String language() {
        return "vi";
    }

    @Override
    public String message() {
        return "Xin chào";
    }
}
```

**`vietnamese-provider/src/main/resources/META-INF/services/demo.spi.Greeting`:**

```text
demo.providers.vi.VietnameseGreeting
```

Both provider modules share **the same resource path** with **different contents**. When both JARs sit separately on the classpath, `ServiceLoader` discovers both. If a fat JAR keeps only the English provider's resource, the Vietnamese service is "hidden" from discovery even though `VietnameseGreeting.class` is still in the archive.

### 6.6. Application Using `ServiceLoader`

**`app/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

import demo.spi.Greeting;

import java.util.ServiceLoader;
import java.util.TreeMap;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        var greetings = new TreeMap<String, String>();

        for (Greeting provider : ServiceLoader.load(Greeting.class)) {
            String old = greetings.putIfAbsent(
                provider.language(), provider.message()
            );
            if (old != null) {
                throw new IllegalStateException(
                    "Duplicate language: " + provider.language()
                );
            }
        }

        greetings.forEach((language, message) ->
            System.out.println(language + "=" + message)
        );
        System.out.println("providers=" + greetings.size());
    }
}
```

- The app knows only the `demo.spi.Greeting` interface and never instantiates `new EnglishGreeting()` or `new VietnameseGreeting()` directly.
- Provider implementation modules sit on the **runtime classpath** and supply service descriptors.
- `TreeMap` sorts results by `language()`, making output **deterministic** regardless of the order `ServiceLoader` finds JARs.
- If the Vietnamese descriptor is dropped, the app still runs yet prints only the remaining provider. This is a **silent functional bug**, not necessarily a `ClassNotFoundException`.
- The two demo providers have distinct keys, so they do not trigger the duplicate language branch.

### 6.7. `app/build.gradle.kts`: Both Naive JAR and Proper Shadow JAR

**`app/build.gradle.kts`:**

```kotlin
import com.github.jengelman.gradle.plugins.shadow.tasks.ShadowJar
import org.gradle.api.file.DuplicatesStrategy
import org.gradle.jvm.tasks.Jar

plugins {
    id("application")
    id("com.gradleup.shadow") version "9.6.1"
}

version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.Main")
}

dependencies {
    implementation(project(":spi"))
    runtimeOnly(project(":english-provider"))
    runtimeOnly(project(":vietnamese-provider"))
}

// Proper fat JAR: let all descriptors reach ServiceFileTransformer.
tasks.named<ShadowJar>("shadowJar") {
    // Keep first-found for other resources without dedicated transformers.
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE

    // Allow duplicate service descriptors only into the merge pipeline.
    filesMatching("META-INF/services/**") {
        duplicatesStrategy = DuplicatesStrategy.INCLUDE
    }

    // Merge all provider lines for each service type into one descriptor.
    mergeServiceFiles()

    manifest {
        attributes["Main-Class"] = "demo.app.Main"
    }
}

// Deliberate counterexample: unpacks every runtime JAR naively,
// keeping the first descriptor and dropping the other provider.
val runtimeJars = configurations.named("runtimeClasspath")

tasks.register<Jar>("naiveFatJar") {
    group = "build"
    description = "Counterexample: naive fat JAR drops duplicate resources"
    archiveClassifier.set("naive")

    duplicatesStrategy = DuplicatesStrategy.EXCLUDE

    manifest {
        attributes["Main-Class"] = "demo.app.Main"
    }

    from(sourceSets.main.get().output)
    // Preserve task dependencies building JARs from project dependencies.
    dependsOn(runtimeJars)
    from({
        runtimeJars.get().files.map { file ->
            if (file.isDirectory) file else zipTree(file)
        }
    })
}
```

**Notable decisions:**

1. `implementation(project(":spi"))` places the SPI interface on both **compile** and runtime classpaths of `:app`.
2. `runtimeOnly(project(":english-provider"))` and `runtimeOnly(project(":vietnamese-provider"))` place provider JARs on runtime (and Shadow input) without exposing implementations to `:app` compilation.
3. `tasks.named<ShadowJar>("shadowJar")` configures the `shadowJar` task registered by the Shadow plugin.
4. `mergeServiceFiles()` registers the `ResourceTransformer` for `META-INF/services`.
5. `filesMatching("META-INF/services/**") { duplicatesStrategy = INCLUDE }` ensures **colliding resource names are not discarded before the transformer reads them**.
6. Global `duplicatesStrategy = EXCLUDE` still retains only the first file for **resources without a transformer**. This is an illustrative example policy and **is not generally safe for production** if other resources also require merging.
7. `manifest` supplies `Main-Class` so `java -jar` can run.
8. `naiveFatJar` uses the core `Jar` task, unpacking dependencies with `zipTree` and `EXCLUDE`. It exists solely to **demonstrate the common bug**, not as a production fat-JAR pattern.
9. `dependsOn(runtimeJars)` on the naive task attempts to preserve producer dependencies for `runtimeClasspath` artifacts; in larger builds, use a dedicated plugin's artifact/provenance model instead of manual `zipTree`.
10. `filesMatching` is a `CopySpec` API; Shadow documentation warns that using certain `CopySpec` hooks can disable output caching. That trade-off is fine for a lab; in large pipelines, review dedicated transformers and cacheability.

**Do not copy the naive task into real projects** as a replacement for Shadow. Unpacking JARs with `zipTree` in core Gradle leaves you responsible for service descriptors, signed metadata, multi-release paths, and resource transformations.

## 7. Running the Lab and Observing the Difference

### 7.1. Thin Classpath: Both Providers Present

From the root project with a compatible Gradle Wrapper:

```bash
./gradlew --version
./gradlew -q :app:run
```

Stdout from the application:

```text
en=Hello
vi=Xin chào
providers=2
```

The `application` plugin runs the app with a runtime classpath holding `:spi` and the two provider dependencies in separate JARs. `ServiceLoader` finds both service descriptors.

### 7.2. Naive Fat JAR: Duplicate Descriptor Lost

```bash
./gradlew :app:naiveFatJar
java -jar app/build/libs/app-1.0.0-naive.jar
```

With the lab structure where two providers contribute to the same descriptor, `EXCLUDE` causes the naive fat JAR to **keep only one of the two descriptors**. Illustrative output **could** be:

```text
en=Hello
providers=1
```

Or:

```text
vi=Xin chào
providers=1
```

**Do not claim one provider "always wins"** across all Gradle versions, task orders, or source orderings. The key takeaway in this demo is that only **one provider** is discovered via `ServiceLoader`. Both provider classes may still sit in the JAR, yet one provider is missing from the descriptor and is never discovered.

### 7.3. Shadow JAR: Descriptor Merged

```bash
./gradlew :app:shadowJar
java -jar app/build/libs/app-1.0.0-all.jar
```

Stdout from the application:

```text
en=Hello
vi=Xin chào
providers=2
```

That is the essential expectation: **provider count and runtime behavior of the fat JAR match the application running on the thin runtime classpath**.

### 7.4. Runtime Environment Notes

- Use **Gradle Wrapper 9.2+** and Java 17+ to run the pinned Shadow 9.6.1 version; module Java toolchains target JDK 17 for compiling/running.
- If no Wrapper exists yet, run `gradle wrapper` once with a compatible installed Gradle, then commit Wrapper scripts and `gradle/wrapper` to Git.
- On the first run, Gradle must resolve the Shadow plugin and its dependencies from the Gradle Plugin Portal (or mirror).
- On Windows, use `gradlew.bat`/`.\gradlew.bat`.
- `java -jar` uses the Java runtime on `PATH`: for Java 17 bytecode, Java 17 or newer is required. Check `java -version` if `UnsupportedClassVersionError` occurs.

## 8. Inspecting Actual Service Descriptor Contents in the JAR

Seeing `providers=2` is helpful, yet auditing a production artifact requires inspecting **resource entries** and descriptor contents directly.

### 8.1. Using the JDK `jar` Tool

```bash
jar tf app/build/libs/app-1.0.0-naive.jar
jar tf app/build/libs/app-1.0.0-all.jar
```

Look for these lines:

```text
META-INF/services/demo.spi.Greeting
demo/providers/en/EnglishGreeting.class
demo/providers/vi/VietnameseGreeting.class
```

Both class files must exist, yet **the presence of a class file does not prove the service descriptor contains its name**. `jar tf` lists entries without printing contents. Do not expect identical full `jar tf` outputs across Gradle versions, as archives contain other manifest/Gradle metadata.

### 8.2. Writing a Standalone Java 17 Tool to Audit the Descriptor

Create a file at the root named **`JarServiceAudit.java`**:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.jar.JarFile;

public final class JarServiceAudit {
    private JarServiceAudit() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Provide one JAR path");
        }

        String service = "META-INF/services/demo.spi.Greeting";

        try (JarFile jar = new JarFile(args[0])) {
            long count = jar.stream()
                .filter(entry -> entry.getName().equals(service))
                .count();

            var descriptor = jar.getJarEntry(service);
            if (descriptor == null) {
                throw new IllegalStateException("Descriptor missing");
            }

            try (var reader = new BufferedReader(
                    new InputStreamReader(
                        jar.getInputStream(descriptor),
                        StandardCharsets.UTF_8
                    ))) {

                var providers = reader.lines()
                    .map(String::strip)
                    .filter(line -> !line.isEmpty())
                    .filter(line -> !line.startsWith("#"))
                    .sorted()
                    .toList();

                System.out.println("descriptor.entries=" + count);
                System.out.println("declared.providers=" + providers.size());
                providers.forEach(System.out::println);
            }
        }
    }
}
```

With JDK 17 installed, compile **without Gradle**:

```bash
mkdir -p audit-out
javac -encoding UTF-8 -d audit-out JarServiceAudit.java
java -cp audit-out JarServiceAudit app/build/libs/app-1.0.0-all.jar
```

Output for the properly merged Shadow JAR:

```text
descriptor.entries=1
declared.providers=2
demo.providers.en.EnglishGreeting
demo.providers.vi.VietnameseGreeting
```

For the naive JAR, the result will have `descriptor.entries=1`, `declared.providers=1`, and **only one of the two class names**. Note that `JarFile.getJarEntry()` on an archive with multiple duplicate-named entries may select one specific entry; hence **counting ZIP entries** is a distinct check from **counting provider lines**. In the final valid Shadow JAR, we expect **one merged descriptor** containing **two lines**.

This audit tool is a standalone Java program; it needs no Gradle, JUnit, or Shadow dependencies to run. Run `javac` and `java` from JDK 17+; using another Java version on `PATH` if needed will not alter the ZIP/UTF-8 reading logic here.

## 9. Equivalent Groovy DSL Configuration for the Lab

Keep the same **Java files** and resource files from section 6. Replace `settings.gradle.kts` with **`settings.gradle`**:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = 'fat-jar-services-lab'
include 'spi', 'english-provider', 'vietnamese-provider', 'app'
```

In `spi/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

In **`english-provider/build.gradle`** and **`vietnamese-provider/build.gradle`**, use the same contents:

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':spi')
}
```

**`app/build.gradle`:**

```groovy
import com.github.jengelman.gradle.plugins.shadow.tasks.ShadowJar
import org.gradle.api.file.DuplicatesStrategy

plugins {
    id 'application'
    id 'com.gradleup.shadow' version '9.6.1'
}

version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':spi')
    runtimeOnly project(':english-provider')
    runtimeOnly project(':vietnamese-provider')
}

tasks.named('shadowJar', ShadowJar) {
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE

    filesMatching('META-INF/services/**') {
        duplicatesStrategy = DuplicatesStrategy.INCLUDE
    }

    mergeServiceFiles()

    manifest {
        attributes 'Main-Class': 'demo.app.Main'
    }
}

def runtimeJars = configurations.runtimeClasspath

tasks.register('naiveFatJar', Jar) {
    group = 'build'
    description = 'Counterexample: naive fat JAR drops duplicate resources'
    archiveClassifier.set('naive')

    duplicatesStrategy = DuplicatesStrategy.EXCLUDE

    manifest {
        attributes 'Main-Class': 'demo.app.Main'
    }

    from(sourceSets.main.output)
    dependsOn(runtimeJars)
    from({
        runtimeJars.files.collect { file ->
            file.isDirectory() ? file : zipTree(file)
        }
    })
}
```

Notes:
- This is an **alternative set of build scripts replacing Kotlin DSL**; do not place both versions into the same project simultaneously.
- Plugin ID, Shadow version, and resource paths are **identical**; only syntax changes.
- `./gradlew -q :app:run`, `:app:naiveFatJar`, and `:app:shadowJar` yield the same main outputs for the demo structure.
- Groovy's `Jar` class is a Gradle-provided task type; Kotlin imports `org.gradle.jvm.tasks.Jar`. Both configure `duplicatesStrategy` on the task.
- If you only want Shadow for production, **omit the `naiveFatJar` task**, which exists solely to demonstrate the bug.

## 10. An Alternative Shadow Configuration: Global `INCLUDE` with Selective Policy

In section 6.7 we set global `EXCLUDE` while giving service descriptors `INCLUDE`. Shadow documentation also illustrates:

**Kotlin (replacing the `shadowJar` configuration in the lab):**

```kotlin
tasks.named<ShadowJar>("shadowJar") {
    // Allow all duplicates to reach transformers initially.
    duplicatesStrategy = DuplicatesStrategy.INCLUDE

    // Merge service descriptors into one resource per service type.
    mergeServiceFiles()

    // Non-META-INF/services resources: apply a separate policy.
    filesNotMatching("META-INF/services/**") {
        duplicatesStrategy = DuplicatesStrategy.EXCLUDE
    }
}
```

**Groovy:**

```groovy
tasks.named('shadowJar', ShadowJar) {
    duplicatesStrategy = DuplicatesStrategy.INCLUDE
    mergeServiceFiles()

    filesNotMatching('META-INF/services/**') {
        duplicatesStrategy = DuplicatesStrategy.EXCLUDE
    }
}
```

Both approaches express the same goal: **let service descriptors merge while giving other resources an explicit policy**. When adding other transformers (Spring metadata, Log4j plugin cache, etc.), adjust the policy for those resources accordingly; a blanket `EXCLUDE` for everything else can still break functionality.

**Important:** `filesMatching`/`filesNotMatching` calls from `CopySpec` can disable output caching on the Shadow task per documentation warnings. Measure or use specialized resource transformers such as `PreserveFirstFoundResourceTransformer` when needed instead of adding arbitrary copy hooks in production. Not every build requires maximum cacheability at any cost; artifact correctness comes first.

## 11. Why Leaving `INCLUDE` Without Merging Is Also Wrong

A common knee-jerk reaction to duplicates is:

```kotlin
tasks.named<ShadowJar>("shadowJar") {
    duplicatesStrategy = DuplicatesStrategy.INCLUDE
    // Did not call mergeServiceFiles().
}
```

For colliding service descriptor paths, this **can create multiple ZIP entries with identical names**. It does not produce a merged list of providers. Some Zip APIs pick the first or last entry, and different tools handle it differently; never rely on inconsistent behavior.

Specifically, **`ServiceLoader` running against a fat JAR containing duplicate entries** may see only one resource by name rather than discovering every descriptor copy as it would when two **separate** JARs sit on the classpath.

The proper mechanism is:
1. Pass all duplicate inputs to a transformer.
2. Have the transformer understand the format and emit **one valid resource**.
3. Verify with `JarFile`, `jar tf`, and **runtime behavior**.

## 12. Classifying Duplicate Resources: No Single Policy Fits Every File

The table below provides a baseline for designing a team duplicate-resource policy.

| Entry type | Risk when duplicated | Policy to consider |
| --- | --- | --- |
| `META-INF/services/*` (Java SPI) | Loss of one or more providers. | **Line-by-line merge** via `mergeServiceFiles()`; test `ServiceLoader`. |
| `META-INF/spring.factories` | Multiple property keys and implementation class lists. | Use transformer/logic suited to Spring's format and version; never concat bytes arbitrarily. |
| `META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports` | Missing auto-configuration registrations. | Merge class name lists per Spring Boot version semantics; test startup. |
| `META-INF/spring.handlers`, `META-INF/spring.schemas` | Colliding keys mapping Spring namespaces/schemas. | Merge properties while checking key conflicts. |
| `Log4j2Plugins.dat` | Binary cache for Log4j 2 plugins. | Use a compatible transformer such as a Log4j2 plugin-cache transformer; never concat text. |
| `META-INF/services/org.codehaus.groovy.runtime.ExtensionModule` | Custom format for Groovy extension modules. | Use a Groovy extension module transformer; generic `ServiceFileTransformer` has exceptions. |
| `reference.conf`/`application.conf` | Hierarchical/priority config data; combining may alter behavior. | Rely on library/framework config APIs or a format-aware transformer. |
| `META-INF/native-image/**` | GraalVM Native Image reflection/resource configs. | Merge JSON/configs carefully so metadata is not lost. |
| `module-info.class` | Different module descriptors at the same path; JPMS graph. | Never "randomly keep one `module-info`"; prefer separate modular JARs or an explicit module strategy. |
| `META-INF/versions/**` | Versioned multi-release classes sharing paths. | Preserve `Multi-Release: true`, version paths, and bytecode compatibility; test at runtime. |
| `META-INF/MANIFEST.MF` | `Main-Class`, `Class-Path`, sealing, `Multi-Release`, package metadata. | Generate the target manifest explicitly; never merge via raw copy. |
| `META-INF/*.SF`, `*.DSA`, `*.RSA`, `*.EC` | Signature metadata from source JARs. | Do not retain invalidated signatures; define a policy to verify and re-sign the final artifact. |
| `META-INF/INDEX.LIST` | Classpath index of a source JAR that may no longer match the new archive. | Consider removing or updating per policy. |
| `LICENSE`, `NOTICE`, `META-INF/LICENSE*` | Legal obligations of multiple dependencies. | Preserve, aggregate, and review copyright notices; **never drop silently**. |
| `log4j2.xml`, `application.properties` | Runtime app configs may be unintentionally overridden. | Decide a canonical file; avoid "first wins" without understanding semantics. |
| `META-INF/gradle-plugins/*.properties` | Gradle plugin marker metadata. | Avoid bundling into app runtime unless needed; check classloader/resource needs. |
| Identical PNG/font/static resource paths | A resource may be lost. | Compare bytes/hashes; keep one if identical and approved, `FAIL` if different. |

**Not all entries in this table appear in every application.** Scan actual dependency JARs to pick meaningful policies rather than wiping all of `META-INF/**` just "to keep things clean."

## 13. Merging Text, Binary, and Properties Resources Are Three Different Problems

### 13.1. Java Service Descriptors: Lists of Provider Class Names

Cleaned non-empty/non-comment lines can be merged, keeping `ServiceLoader` semantics and relocation in mind. Shadow's `mergeServiceFiles()` is designed for this case.

### 13.2. Plain-Text Resources: Append Only When the Format Allows

A `config.txt` supplied by two dependencies might **not** permit concatenation. If appending is truly desired, understand its syntax: newline boundaries, comment conventions, and duplicate-key semantics.

Shadow includes resource transformers for appending text and XML files in certain scenarios. For example, `append("...")` should only be used when **format and ordering** permit. Never blindly append JSON or YAML, because two adjacent documents do not necessarily form one valid document.

### 13.3. Binary Metadata: Do Not Concatenate Bytes

`Log4j2Plugins.dat` is a binary cache; concatenating raw bytes of two files is almost certainly invalid. Likewise, native-image JSON metadata must be merged by keys/arrays rather than concatenating two JSON objects into one file. Use the transformer recommended by the plugin/framework and test actual runtime behavior.

### 13.4. Properties-Like Resources: Resolve Key Conflicts Explicitly

For `spring.factories`, `spring.handlers`, or a custom `config.properties`, colliding keys can carry different semantics:

- Some keys represent lists to append/union.
- Some keys are one-to-one mappings where conflicting values indicate a configuration error.
- Some keys allow intentional application overrides.

A transformer that merely "takes the last file" or "takes the first file" does not understand domain semantics. Establish the policy per framework version and verify with tests.

## 14. Merging Service Descriptors and Package Relocation

Shadow supports **relocation** to move a package namespace in the output, such as relocating a library package to avoid class name collisions. Relocation also requires updating metadata.

Illustrative Kotlin example (use only when you genuinely need to relocate a library):

```kotlin
tasks.named<ShadowJar>("shadowJar") {
    duplicatesStrategy = DuplicatesStrategy.INCLUDE
    mergeServiceFiles()
    relocate("com.vendor.alpha", "com.example.shaded.alpha")
}
```

For service descriptors:
- If the service type `com.vendor.alpha.Service` is relocated, **the descriptor filename** may need to change accordingly.
- If the provider class `com.vendor.alpha.Provider` is relocated, **the line inside the descriptor** must point to the new class name.
- Plugin transformers/relocators may remap some metadata, yet do not assume every text, XML, or binary file is rewritten automatically.
- Whenever reflection via `Class.forName("...")`, resource URLs, JNI/native libraries, serialization, protobuf, or class-name strings in metadata exist, conduct additional audits.

This is a policy example and **does not run in the main lab** since the lab has no `com.vendor.alpha` package. In real products, always test `ServiceLoader` and runtime behavior after relocation rather than checking only that the JAR built.

## 15. Minimization: Smaller JAR, Yet Providers Can Be Stripped

Some shading tools can strip "unused" dependency classes to reduce archive size. Shadow includes **minimization**, and newer versions have options related to R8/ProGuard when configured.

Major risk for SPI:
- The app only calls `ServiceLoader.load(Greeting.class)`.
- Implementation `EnglishGreeting` is referenced **by name inside the resource** `META-INF/services/...`, not via `new EnglishGreeting()` in code.
- Static reachability analysis unaware of service metadata or reflection may conclude the provider class is "unused" and drop its `.class` from the JAR.
- The descriptor remains, yet runtime throws `ServiceConfigurationError` because the listed provider cannot be loaded.

**Do not enable minimization just to shave off a few MBs without integration tests exercising the final JAR.** When optimizing, preserve packages and provider classes loaded via SPI/reflection, framework component scanning, annotation processing outputs, JNI, and dynamic classloading. Compare JAR contents and run smoke/integration suites after minimization.

## 16. Signed JARs, Manifests, and Security Risks When Shading

### 16.1. Dependency JAR Signatures Usually Become Invalid After Merging

Signed JARs can carry `META-INF/*.SF`, `*.RSA`, `*.DSA`, or related entries. Modifying archive bytes, manifest, or contents means source signatures **no longer represent the new JAR**.

Leaving original signature metadata inside repacked libraries can cause Java to throw `SecurityException: Invalid signature file digest for Manifest main attributes` or other verification errors.

Depending on the use case, one approach is removing **now-invalid** source signature metadata and then **signing the final artifact** per your organization's release/signing workflow. However:
- Stripping signatures does not replace verifying **dependency origins** prior to building.
- Never drop all of `META-INF/**`, as that removes services, licenses, and framework metadata.
- If your organization requires preserving original per-JAR signatures, a **thin distribution** is usually the better architecture.

Selective policy example (illustrative; do not add to the main lab without auditing):

```kotlin
tasks.named<ShadowJar>("shadowJar") {
    exclude("META-INF/*.SF", "META-INF/*.DSA", "META-INF/*.RSA")
}
```

Do not treat this exclude pattern as universal advice: signature matching and retention rules must align with specific dependencies, compliance rules, and release pipelines.

### 16.2. The Fat JAR Manifest Must Be Accurate

`META-INF/MANIFEST.MF` can hold `Main-Class`, `Class-Path`, `Multi-Release`, package sealing, build info, or other metadata. When merging multiple JARs, you cannot simply take manifests from every dependency and concatenate attributes arbitrarily.

In the lab, `manifest { attributes["Main-Class"] = "demo.app.Main" }` sets the entry point. If the Java runtime reports `no main manifest attribute`, the issue lies in the manifest of **the archive being executed**, not only in `Main.java`.

Inspect:

```bash
jar tf app/build/libs/app-1.0.0-all.jar
java -jar app/build/libs/app-1.0.0-all.jar
```

`jar tf` shows the manifest is present without printing its attributes; extract via `jar xf` into a separate directory or inspect via `JarFile.getManifest()` in Java for deep audits.

### 16.3. SBOM, Provenance, and Licensing

Merging code into one file **does not remove compliance responsibilities**:
- Record versions of all bundled dependencies.
- Generate an SBOM (per CycloneDX/SPDX or equivalent policy).
- Scan licenses and `NOTICE` files; avoid dropping essential text when two JARs both have `LICENSE`.
- Track CVEs against **source components** even when class names are relocated.
- Sign and retain provenance for the final build artifact if required by supply-chain policy.

A fat JAR is a distribution format, **not a dependency anonymizer**.

## 17. `module-info.class`, JPMS, and Multi-Release JARs

### 17.1. JPMS Module Descriptors Cannot Be Added Mechanically

If multiple dependencies are named modules with `module-info.class`, a fat JAR root cannot hold multiple module descriptors at the same path and expect the JVM to interpret them as before. Dropping or keeping one descriptor can break the module graph, `requires`, `exports`, `uses`, and `provides`.

When strict Java Module System behavior is required:
- Prefer keeping modular JARs separate on the module path.
- Consider `jlink`/runtime images or distributions supporting JPMS.
- If shading is unavoidable, define an explicit module metadata strategy and test with **`--module-path`**, not just classpath.
- Using `META-INF/services` in an unnamed module/classpath context **does not fully replace** `module-info.java` in named modules.

### 17.2. Multi-Release JARs Have Versioned Entries

A multi-release JAR can contain:

```text
META-INF/MANIFEST.MF        (Multi-Release: true)
META-INF/versions/9/...
META-INF/versions/17/...
```

When shading, preserve the relationship between versioned class paths and the manifest attribute `Multi-Release: true`. Losing the attribute/paths or merging versioned classes incorrectly can cause the Java runtime to load the wrong implementation.

Never merge `module-info.class` or versioned resources using an unverified global first-wins policy. Run tests on at least all Java runtimes the artifact claims to support.

## 18. ZIP/JAR Size Limits: ZIP64, Entry Counts, and Memory

JARs use the ZIP container. Classic ZIP has limits on entry count and size; the **ZIP64** extension supports much larger archives.

In Gradle, `Jar`/`ShadowJar` exposes `zip64`. Illustrative example:

```kotlin
tasks.named<ShadowJar>("shadowJar") {
    isZip64 = true
}
```

Enable it only when needed and after verifying toolchain/consumer support. Gradle documentation notes standard ZIP limits when exceeding **65,535 entries** or handling files/archives larger than roughly **4 GiB**. Although ZIP64 lifts container limits, a massive fat JAR brings other issues:

- Slow startup classpath scanning and lengthy deploy/upload/download times.
- Heavy CI caches and artifact registries.
- Increased JVM classloading, reflection, and resource-scanning overhead.
- Third-party tools may lack ZIP64 or advanced ZIP feature support.
- Duplicate resource bugs still apply; ZIP64 **is not** a transformer.

If size grows unexpectedly, audit bundled runtime dependencies, remove test-only dependencies from `runtimeClasspath`, and consider a thin distribution or container layers instead of merely toggling ZIP64.

## 19. Reproducible Fat JARs: File Order and Timestamps

An artifact with identical logical contents can still differ **byte-for-byte** across two builds due to:
- ZIP entry ordering.
- Timestamps from source files or dependency JARs.
- Manifest/build metadata containing timestamps, hostnames, or local paths.
- Different dependency versions/metadata or Gradle/plugin versions.
- First-wins strategies when duplicate input ordering is unstable.

Gradle `Jar` exposes common properties:

```kotlin
tasks.named<ShadowJar>("shadowJar") {
    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
}
```

Modern Gradle provides defaults supporting archive task reproducibility, yet **explicit declarations should still be evaluated against plugin, task, and version context**. Do not promise 100% deterministic archives from these two flags alone: transformers, ZIP metadata, build scripts, the resolved dependency graph, and the environment must also be controlled.

With an `EXCLUDE` duplicate policy, "first-found" is just an **arbitrary pick**, not deterministic business semantics. Use explicit transformers/validation and check provider counts and resource contents so input ordering never alters application functionality.

## 20. Shadow and Gradle Configurations: Which Dependencies Get Bundled?

Shadow normally pulls dependencies from **`runtimeClasspath`** of the project owning `ShadowJar`. Therefore:

- `implementation` puts dependencies on compile + runtime.
- `runtimeOnly` puts provider implementations on runtime without exposing provider classes at compile time.
- `testImplementation` does not automatically enter the app's `runtimeClasspath`. Never stuff JUnit/test dependencies into a production fat JAR.
- `compileOnly` is absent from runtime by default; if the app truly needs a dependency at runtime, ensure the deployment environment provides it or adjust the scope.
- `api` in `java-library` carries outgoing variant semantics; the app still resolves matching runtime dependencies via variant-aware resolution.
- Gradle's `runtimeClasspath` can contain JARs, directories, or project outputs; blindly applying `zipTree` to every file fails on directories. The naive demo checked `file.isDirectory`, yet still lacked proper resource semantics.

To inspect the real graph:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency spi --configuration runtimeClasspath
```

`dependencyInsight --dependency spi` simply illustrates inspecting a matching project/module name; in this lab, `:spi` is a project dependency. Report output depends on the Gradle version and has no fixed stdout.

**Beware optional dependencies.** A shaded JAR does not supply optional modules absent from the resolved `runtimeClasspath`; frameworks instantiating classes by reflection can still hit missing implementations at runtime.

## 21. Automating Output Verification Instead of Eyeballing Logs

### 21.1. Always Smoke Test the FINAL Artifact

A solid pipeline can:

1. Run `./gradlew :app:shadowJar`.
2. Execute `java -jar app/build/libs/app-1.0.0-all.jar` from a clean environment.
3. Assert stdout matches:
   - `en=Hello`
   - `vi=Xin chào`
   - `providers=2`
4. Run `JarServiceAudit` and assert `descriptor.entries=1` and `declared.providers=2`.
5. Verify dependency/license/signature policies and the SBOM.

Running `./gradlew :app:run` **is insufficient**: it runs across multiple separate JARs and can pass even if the fat JAR dropped a service descriptor. You must test **the packaged archive itself**.

### 21.2. Wiring QA Tasks into the Lifecycle Intentionally

You can create a `verifyShadedJar` task running after `shadowJar` to inspect the archive as a release gate. A simple approach uses a `JavaExec` task or test process receiving `shadowJar.archiveFile` via a `Provider`, using JDK APIs to count descriptors and providers.

In production, avoid calling `shadowJar.archiveFile.get().asFile` unnecessarily during the configuration phase. Use `Provider` to wire the producer task's output to the consumer task's input, preserving lazy configuration and task dependencies.

**Do not wire expensive smoke tests into `build` if the team needs fast local iteration**; wire them into `check`/`releaseCheck` per policy or run them in a dedicated CI stage. What matters is that release builds **must** pass artifact-level checks before deployment.

### 21.3. Do Not Rely on an OS-Specific `unzip` Tool

Some guides use:

```bash
unzip -p app/build/libs/app-1.0.0-all.jar META-INF/services/demo.spi.Greeting
```

This works on Unix when `unzip` is installed, yet minimal Windows environments may lack it. This lab provides `JarServiceAudit.java` using the **standard JDK**, running cross-platform wherever JDK 17+ is installed without depending on `unzip` in mandatory QA checks.

## 22. Common Errors and Identifying Root Causes

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `ServiceLoader` sees only 1 provider after shading | One descriptor was `EXCLUDE`d or merge transformer lacked all inputs. | Pass `META-INF/services/**` via `INCLUDE`, call `mergeServiceFiles()`, audit output. |
| Build passes, yet `ServiceConfigurationError: Provider ... not found` | Descriptor lists the name, yet provider class was stripped/minimized/relocated wrongly. | Check class entries, try disabling minimize, verify relocation mapping. |
| JAR has two entries with the same descriptor name | Global `INCLUDE` without a merge transformer. | Call `mergeServiceFiles()` and audit `descriptor.entries=1`. |
| `DuplicateFileCopyingException` | `FAIL` forbids duplicate paths. | Allow/merge only valid resource types; keep `FAIL` for unintended collisions. |
| `META-INF/services` merged, yet Spring configs missing | `mergeServiceFiles` does not process all framework metadata. | Use version-appropriate transformers/policies for Spring resources. |
| Log4j 2 fails to find plugins after shading | `Log4j2Plugins.dat` lost or overwritten. | Use a compatible Log4j plugin-cache transformer. |
| Groovy extension module does not run | `ExtensionModule` descriptor uses a non-SPI format. | Use a Groovy extension module transformer. |
| `SecurityException` when opening JAR | Original signed metadata no longer matches after repacking. | Audit signatures, exclude stale metadata per policy, re-sign final archive if required. |
| `no main manifest attribute` | Fat JAR lacks `Main-Class`. | Configure the manifest on the JAR task actually being executed. |
| `ClassNotFoundException` after shading | Dependency missing from `runtimeClasspath`, stripped by relocate/duplicate policy, or wrong classloader. | Inspect graph and `jar tf`; test final artifact. |
| `NoClassDefFoundError` only in fat JAR | Optional/runtime dependency missing or metadata dropped. | Inspect runtime dependencies and stack trace rather than relying on compile success. |
| `UnsupportedClassVersionError` | Building/running on a JVM older than the classfile target. | Align JDK/toolchain target; run Java 17+ for the demo. |
| One `reference.conf` missing | Global `EXCLUDE` kept only the first copy. | Use a format-aware config merge strategy. |
| `ZipException: duplicate entry` in external tool | Archive has duplicate entries from untransformed `INCLUDE`. | Remove unintended duplicates and merge appropriate resources. |
| Fat JAR is huge | `runtimeClasspath` pulls in excess artifacts, resources, transitive deps. | Audit dependency graph/size, prune reasonably; consider thin distribution. |
| Cannot enable ZIP64 or external tool fails to read | ZIP/ZIP64 compatibility limit. | Enable `isZip64` only when needed and test readers/deployment tools. |
| `java -jar` runs yet `ServiceLoader` finds 0 providers | Descriptor unpackaged, wrong filename/service type, or provider load failure. | Check `src/main/resources`, descriptor paths, JAR entries, and stderr. |
| `:app:run` works yet `java -jar all.jar` fails | Thin runtime classpath keeps two separate descriptors; shading lost metadata. | Add artifact-level smoke tests to the release pipeline. |
| Shadow plugin fails to download | Missing Plugin Portal/mirror or incompatible Gradle/JDK version. | Check `pluginManagement.repositories`, Wrapper, and Shadow compatibility. |
| Spring Boot `bootJar` conflicts with `shadowJar` | Two different packaging/launcher mechanisms. | Use the framework-supported workflow; do not mix plugins arbitrarily. |

## 23. Checklist Before Releasing a Fat JAR

1. **Input scope:** What exact dependencies are in `runtimeClasspath`—are any test/optional/untrusted items mixed in?
2. **SPI:** Have duplicate service descriptors been merged into **one resource per service type**? Are all provider lines intact?
3. **Classes:** Are all provider classes present in the final archive with valid package names and constructors?
4. **Other resources:** Do Spring, Log4j, Groovy, native-image, XML/properties/JSON files have semantically valid transformers/duplicate policies?
5. **Manifest:** Are `Main-Class` and required attributes accurate in the final JAR?
6. **Signatures:** Were signed dependency entries repacked with stale invalid signatures? Are release signing and provenance handled properly?
7. **Licenses:** Are dependency `LICENSE`/`NOTICE` files preserved and aggregated per legal policy?
8. **JPMS/multi-release:** Are module descriptors, versioned paths, and `Multi-Release` metadata handled intentionally?
9. **Relocation/minimization:** Do descriptor names match relocated class names? Were any reflection-only classes stripped?
10. **Reproducibility:** Are dependency versions, Wrapper/Shadow plugin versions, dynamic manifest fields, timestamps, and file order controlled?
11. **Size/ZIP64:** Does the JAR require Zip64, do runtime/tools support it, and is deployment size acceptable?
12. **Smoke/integration tests:** Have you run **`java -jar` on the final artifact** on the target Java runtime, not just `:app:run`?
13. **CI gate:** Does an artifact-level test failure block publishing/deployment?
14. **SBOM/vulnerability scanning:** Are source dependencies tracked even if shaded or relocated?
15. **Plan B:** When a fat JAR breaks runtime behavior or compliance, have you considered `installDist`/`distZip` or an image/container keeping dependencies separate?

## 24. Decision Table: Which Strategy Should You Pick?

| Question | Approach |
| --- | --- |
| Two libraries share `META-INF/services/demo.spi.Greeting`? | Feed both inputs to `ServiceFileTransformer` via `mergeServiceFiles` and a proper duplicate policy. |
| `mergeServiceFiles` is set, yet a provider is still missing? | Check whether `duplicatesStrategy=EXCLUDE` dropped the file before the transformer ran. |
| Want only service descriptors allowed to duplicate? | Global `EXCLUDE`, with `filesMatching("META-INF/services/**")` using `INCLUDE`; note cache impact. |
| Need multiple resource transformers? | Global `INCLUDE`/`WARN`, appropriate transformer per format, explicit duplicate policy for everything else. |
| Two `config.properties` files have conflicting values? | Never merge blindly by filename; define precedence/key policy or `FAIL`. |
| Log4j2 metadata is a binary cache? | Use its dedicated transformer; never concatenate. |
| JAR is signed or has `module-info.class`? | Audit signatures/JPMS and consider keeping dependencies separate. |
| Just need the app to run with dependencies, no single-JAR mandate? | Use a Java Application distribution (thin JAR + `lib/` + start scripts). |
| Want to verify SPI still has all providers? | Run `java -jar` and `JarServiceAudit` on the **final JAR**. |
| Want to compare before and after merging? | Run `:app:run`, `:app:naiveFatJar`, and `:app:shadowJar` and compare `providers`. |
| Want to shrink size with `minimize`? | Test reflection/`ServiceLoader` and dependencies before stripping classes. |
| Need reproducible builds? | Pin dependencies/versions, stabilize resource order and ZIP timestamps, verify bytewise artifacts. |
| Exceeding standard ZIP limits? | Consider `isZip64=true` and compatibility; do not treat it as a fix for missing resources. |

**Conclusion:** A fat JAR is not a simple ZIP union. **Service descriptors carry provider-registration list semantics**, so resources sharing `META-INF/services/<service>` must be **merged validly** for `ServiceLoader` to find all implementations. With Shadow, calling `mergeServiceFiles()` must be paired with an appropriate `DuplicatesStrategy`, because **`EXCLUDE` can filter out duplicate resources before the transformer sees them**. Other resources—signatures, Spring/Log4j metadata, manifests, multi-release entries, and module descriptors—require dedicated policies; no single "global duplicate switch" fixes everything. Always verify the **final packaged JAR** via both archive inspection and runtime smoke tests, and choose a thin distribution whenever technical or legal constraints make shading too risky.

### Official Documentation and References

- [GradleUp Shadow — Controlling JAR Content Merging](https://gradleup.com/shadow/configuration/merging/): `mergeServiceFiles`, default duplicates strategy, transformer ordering, `filesMatching`/`filesNotMatching`, and specialized transformers.
- [GradleUp Shadow — Getting Started](https://gradleup.com/shadow/): fat JAR, plugin ID, and overview.
- [GradleUp Shadow — Change Log](https://gradleup.com/shadow/changes/): duplicate handling behavior and compatibility across releases.
- [Gradle Plugin Portal — com.gradleup.shadow](https://plugins.gradle.org/plugin/com.gradleup.shadow): plugin ID and released versions.
- [Gradle — Jar Task DSL](https://docs.gradle.org/current/dsl/org.gradle.jvm.tasks.Jar.html): `duplicatesStrategy`, `zip64`, timestamps, reproducible file order, manifest.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `installDist`, `distZip`, thin distribution.
- [Gradle — Working With Files / Copying](https://docs.gradle.org/current/userguide/working_with_files.html): `CopySpec`, `DuplicatesStrategy`, and JAR content.
- [Java SE 17 — ServiceLoader API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html): provider configuration files, discovery, and module behavior.
- [Java SE 17 — JarFile API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarFile.html): inspecting JAR entries, manifest, and ZIP resources.