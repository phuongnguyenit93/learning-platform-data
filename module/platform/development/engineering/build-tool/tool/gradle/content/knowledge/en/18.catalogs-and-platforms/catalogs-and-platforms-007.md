# Consuming a BOM With `platform` and `enforcedPlatform` in Gradle

## 1. Goal and Problem to Solve

A Java application commonly uses multiple libraries from the same ecosystem: Jackson includes `jackson-databind`, `jackson-core`, `jackson-annotations`; Spring and JUnit also consist of modules whose versions must stay coordinated. If every module declares its own version, the app can hit API/ABI errors like `NoSuchMethodError`, `ClassNotFoundException`, or end up with an untested combination of libraries.

A **Bill of Materials (BOM)** is a set of **version management rules** published by a vendor, typically as a Maven POM with a `dependencyManagement` section. In Gradle, you consume a BOM via a **platform dependency**:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

Here, `platform(...)` brings **version constraints from the BOM** into dependency resolution; it **does not automatically place every JAR in the BOM onto the classpath**. The `jackson-databind` module is declared separately and receives its version coordinated by the BOM.

If you need to force BOM-managed modules to use the exact versions dictated by the BOM, Gradle offers `enforcedPlatform(...)`:

~~~kotlin
dependencies {
    implementation(enforcedPlatform("com.fasterxml.jackson:jackson-bom:2.17.2"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

These two examples are **alternatives**; do not add both BOM declarations simultaneously. `enforcedPlatform` applies **forced versions** and can override version choices requested by other dependencies. That decision is heavy-handed and can **leak to consumers** when a library publishes its dependencies/metadata, so it is not a good default for shared libraries.

After this lesson, you will:

- Understand Maven BOMs, Gradle platforms, dependency constraints, requested/selected versions, and variant resolution.
- Know when to use `platform`, when `enforcedPlatform` is needed, and why the non-enforcing option is usually preferred.
- Have a **runnable Java 17 + Gradle Kotlin DSL example** using the Jackson BOM without specifying a version on `jackson-databind`.
- Use `dependencies` and `dependencyInsight` to confirm the actual selected version.
- Manage BOMs through **version catalogs**, `java-platform` projects, and test/runtime configurations.
- Distinguish BOM import from the `io.spring.dependency-management` plugin, project dependencies, JAR artifacts, dependency locking, and publication metadata.
- Handle conflicts, multiple BOMs, missing versions, BOMs in the wrong scope, and risks of enforced versions in downstream projects.

Versions cited in this article are **practical baselines**, not claims that they are the latest releases. Always check JDK/Gradle/framework compatibility and upgrade policies in real projects.

## 2. What Is a BOM? Why Is a BOM Not a Library to Import in Java?

A Maven BOM is typically a POM with `<packaging>pom</packaging>` and a group of version-managed entries under `<dependencyManagement>`. Structural example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example</groupId>
    <artifactId>example-bom</artifactId>
    <version>1.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.example</groupId>
                <artifactId>core</artifactId>
                <version>1.7</version>
            </dependency>
            <dependency>
                <groupId>org.example</groupId>
                <artifactId>adapter</artifactId>
                <version>1.4</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

This is an **illustrative XML model**, not a real BOM published on Maven Central. It lists two modules, yet when Gradle consumes the BOM, only modules **requested by another dependency** appear on the classpath. If the app only declares `org.example:core`, the BOM does not automatically bring `adapter` along.

A BOM module:

- **Does not** necessarily have a JAR for Java code to `import` classes from.
- **Does not** mean it declares runtime dependencies on every listed module.
- Primarily contributes **version constraints** for modules that appear in the dependency graph.
- Can manage **different** versions across modules: never assume all modules in a BOM share one version number.
- Can import other BOMs or express version properties/rules via Maven metadata; Gradle handles them according to the metadata format provided by the repository.

**One sentence to remember:** A BOM answers “**if** this module is used, which version should/must be used?”, whereas a dependency declaration answers “**does** the application use this module?”.

## 3. `platform`: Importing Constraints Without Overriding the Graph Blindly

Gradle provides `platform(...)` in its dependency DSL. It turns the passed dependency into a **platform dependency**, instructing Gradle to consume the BOM/Gradle platform for version management metadata.

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))

    // No need to write versions on each BOM-managed module.
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.core:jackson-core")
}
~~~

This is a **standalone syntax example** for a project with the Java plugin and Maven Central. Two modules are declared **directly**; the BOM supplies version constraints. Other modules like `jackson-annotations` can appear **transitively** via Jackson's metadata and are likewise governed by the BOM when present.

### What Does It Affect?

1. `platform(...)` adds the **platform component** and its imported version constraints to the graph.
2. Dependencies requesting modules listed in the BOM are resolved **together with** constraints, transitive dependencies, and version requests elsewhere.
3. If no one requests a module, the BOM **does not add** it.
4. If the graph has a stronger/higher compatible version request, regular `platform` **does not force it back** to the BOM's number. The selected version can exceed a BOM recommendation.
5. When using a Gradle platform carrying **strict version constraints**, Gradle enables `endorseStrictVersions` by default on `platform` dependencies. This is an advanced detail: Maven BOMs normally hold non-strict constraints, whereas a published Gradle platform can carry rich/strict constraints. Do not oversimplify this into “`platform` is always weak in all scenarios”.

Because Gradle performs conflict resolution, **a version in a BOM does not equal an exact lock**. During code review, distinguish **requested by BOM**, **requested by dependency**, and **selected by resolution**.

## 4. Runnable Example: Java 17 and Jackson BOM

Let us write a small Java program producing JSON with Jackson so BOM usage is verified by an actual build.

### 4.1. Project Directory

~~~text
bom-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/example/App.java
~~~

A Gradle Wrapper compatible with JDK 17+ must be present; if unavailable, generate it using standard Gradle setup first. The Java code targets JDK 17, though it only uses standard Java 8+ APIs outside Jackson.

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "bom-lab"
~~~

### 4.2. Complete `build.gradle.kts`

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("example.App")
}

dependencies {
    // The BOM only manages versions of Jackson modules.
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))

    // The module actually requested, with no separate version written.
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

`application` provides the `run` task along with Java compilation. `mavenCentral()` is needed because these are **external module dependencies** — unlike `files("libs/x.jar")` pointing to local JARs. `java.toolchain` requests Java 17 for compilation; the environment needs a preinstalled JDK or proper provisioning.

### 4.3. `src/main/java/example/App.java`

~~~java
package example;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.LinkedHashMap;
import java.util.Map;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws Exception {
        Map<String, Object> values = new LinkedHashMap<>();
        values.put("topic", "Gradle BOM");
        values.put("level", 17);

        ObjectMapper mapper = new ObjectMapper();
        System.out.println(mapper.writeValueAsString(values));
    }
}
~~~

`LinkedHashMap` preserves insertion order so the JSON line stays deterministic. `ObjectMapper` comes from `jackson-databind`; the program does not reference `jackson-core` directly, though Jackson requires it transitively.

### 4.4. Run Commands and Stdout

~~~bash
./gradlew --version
./gradlew -q run
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency com.fasterxml.jackson.core:jackson-databind --configuration runtimeClasspath
./gradlew dependencyInsight --dependency com.fasterxml.jackson.core:jackson-core --configuration runtimeClasspath
~~~

Once dependencies resolve and execution succeeds, **the line printed by `App.main`** is:

~~~text
{"topic":"Gradle BOM","level":17}
~~~

Do not predict all Gradle logs: downloading dependencies, JDK toolchains, daemons, Configuration Cache, and repositories may output extra messages. If `run` fails due to network/proxy/repository issues, fix the resolution failure before blaming `platform`.

### 4.5. Inspecting the Graph

You expect:

- `jackson-bom:2.17.2` appears as a **platform dependency** supplying constraints.
- `jackson-databind` resolves to a BOM-compatible version, typically `2.17.2` in a clean graph with no competing requests.
- `jackson-core` and `jackson-annotations` appear via transitive dependencies of databind and are also governed by the BOM when its constraints apply.
- Not every module in the Jackson BOM ends up on the classpath; only requested modules do.

Condensed illustration, **not an exact transcript**:

~~~text
runtimeClasspath
+--- com.fasterxml.jackson:jackson-bom:2.17.2
|    +--- com.fasterxml.jackson.core:jackson-databind:2.17.2 (c)
|    +--- com.fasterxml.jackson.core:jackson-core:2.17.2 (c)
|    \--- ...
\--- com.fasterxml.jackson.core:jackson-databind -> 2.17.2
     +--- com.fasterxml.jackson.core:jackson-annotations:...
     \--- com.fasterxml.jackson.core:jackson-core:...
~~~

The `(c)` symbol in `dependencies` denotes a **constraint**, not a second artifact. If a node shows `2.16.1 -> 2.17.2`, it means the requested version differs from the selected version. To know precisely why Gradle picked a version, rely on `dependencyInsight` rather than just listing downloaded JARs.

## 5. `enforcedPlatform`: Why Is Forceful Version Enforcement Dangerous?

Kotlin DSL:

~~~kotlin
dependencies {
    implementation(enforcedPlatform(
        "com.fasterxml.jackson:jackson-bom:2.17.2"
    ))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

This is an **alternative** to `implementation(platform(...))` for the same BOM; **do not place both in the same file to compare**. When using `enforcedPlatform`, versions managed by the platform are **forced** for corresponding modules in the resolved graph. Other direct/transitive version requests can be overridden, even newer ones.

Conceptual example:

~~~text
BOM enforced: jackson-databind = 2.17.2
Dependency A: jackson-databind = 2.18.1

Regular platform(BOM):
  dependency constraints + requests are resolved together;
  version 2.18.1 may be selected if requirements allow.

enforcedPlatform(BOM):
  BOM-forced version is typically applied;
  selected jackson-databind may be held at 2.17.2.
~~~

This **illustrates the mechanism**, without guaranteeing every scenario with rich strict constraints/rules will resolve cleanly. Strict conflicts can trigger resolution errors; check error messages and `dependencyInsight` when other constraints exist.

### Direct Comparison

| Question | `platform(...)` | `enforcedPlatform(...)` |
| --- | --- | --- |
| Imports BOM constraints? | Yes. | Yes. |
| Auto-adds every module in BOM? | **No.** | **No.** |
| Can pick a higher version than BOM when graph requests it? | Yes in normal scenarios, subject to constraints. | Forced by platform, so usually no. |
| Can override direct/transitive version requests? | Applies constraints and conflict resolution, not automatic coercion. | **Yes**, via forced versions. |
| Use in standalone applications? | Usually the first choice. | Only when enforced version policy is required and tested. |
| Use in libraries published for others? | Usually safer for version management. | **Avoid or evaluate with extreme care**, as forced behavior can leak to consumers. |
| Replaces dependency declaration on specific modules? | No. | No. |
| Replaces lockfiles for reproducibility? | No. | No; still lacks full version/artifact locking and build environment guarantees. |

**Distinguish “the BOM offers a tested set of versions” from “the BOM must defeat every other version request”.** A curated BOM does not mean every app should slap `enforcedPlatform` on unconditionally. For libraries with external consumers, forcing versions affects other people's builds.

## 6. Version Conflict Experiment: Don't Guess From Source

To observe the difference, use a copy of the Jackson example's `build.gradle.kts`.

### 6.1. Trying With Regular `platform`

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))

    // Directly request a version higher than the example BOM.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.1")
}
~~~

In a simple graph without stronger constraints, Gradle normally chooses `2.18.1` for databind instead of forcing it back to `2.17.2`. However, the BOM may still keep other Jackson modules at `2.17.2`; **mixing Jackson versions can be unsafe** if modules must stay aligned. Do not treat successful Gradle resolution as proof of binary compatibility.

Inspect:

~~~bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-annotations --configuration runtimeClasspath
./gradlew -q run
~~~

### 6.2. Trying With `enforcedPlatform`

Replace only the platform declaration with:

~~~kotlin
dependencies {
    implementation(enforcedPlatform(
        "com.fasterxml.jackson:jackson-bom:2.17.2"
    ))
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.1")
}
~~~

If all other constraints allow resolution, the BOM-forced version can override the `2.18.1` request for databind. This makes `enforcedPlatform` behave like a **graph-wide version override policy**, not a regular hint.

**Do not run both declarations at the same time.** These are two alternatives to compare. And never use forced downgrades to work around a security flaw: downgrading can reintroduce vulnerabilities or break APIs required by another module.

### 6.3. How to Read the Report

In `dependencyInsight`, look at:

- **Requested**: versions requested by specific dependencies.
- **Selected**: final version chosen.
- **Selection reasons**: e.g., “By constraint”, “By conflict resolution”, “Forced”, or similar depending on Gradle version.
- **Paths**: which modules pull the dependency into the graph?
- **Variants/attributes**: if the version is right yet the classpath lacks an artifact or fails with `No matching variant`, inspect API/runtime variants.

If `enforcedPlatform` is applied yet module A is missing, A is likely **not in the graph**. BOMs do not add every module; forcing a version only matters when the module is requested.

## 7. Why Can `enforcedPlatform` “Leak” Versions to Consumers?

Suppose you build `:sdk` to publish. If the library uses:

~~~kotlin
plugins {
    `java-library`
}

dependencies {
    api(enforcedPlatform("com.fasterxml.jackson:jackson-bom:2.17.2"))
    api("com.fasterxml.jackson.core:jackson-databind")
}
~~~

This is an **illustrative snippet**; real projects need `repositories { mavenCentral() }` and proper publishing configuration. `api` exposes Jackson as part of the library's API while the enforced platform applies heavy version coercion.

Gradle warns that **enforced platforms are transitive**: when the library is consumed, its forced dependency constraints can affect the **consumer's** resolution, even when the consumer requests a different version. When published, Gradle Module Metadata stores version/variant management details that affect Gradle consumers. Maven POMs express a subset using Maven semantics, so Maven consumers may see different behavior; test with the actual target tools.

**For libraries**, prefer:

~~~kotlin
dependencies {
    api(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))
    api("com.fasterxml.jackson.core:jackson-databind")
}
~~~

Or use `implementation(platform(...))` if version management is needed only for the SDK's internals and is not intentionally exposed as an API contract. Choosing `api` vs `implementation` must come from the Java library's API surface, not from copy-paste habit.

**Do not claim regular platforms have zero impact on consumers:** when a library publishes, constraints can be published in variant metadata and still participate in conflict resolution; the difference is that they are **not forcefully imposed** like an enforced platform.

### When Might an Enforced Platform Make Sense?

A final **application**/service not published as a library to others may occasionally want to lock a vendor-tested version set to limit churn when another dependency requests an incompatible version. `enforcedPlatform` can be used if:

1. There is a clear technical justification (compatibility matrix, real tests, known dependency bug).
2. There is an owner for the policy and a scheduled BOM upgrade cadence.
3. Full `runtimeClasspath`/integration tests run, since forcing can downgrade onto a JAR missing an API.
4. Forced requirements are not accidentally exported to downstream consumers.
5. Enforcement is not used to mask broken dependency graphs that should be fixed properly.

In most straightforward apps/libraries, **start with regular `platform`**, then decide later whether forcing is truly warranted.

## 8. Scope Matters: BOM for Production, Tests, or Annotation Processors?

Gradle relies on configuration scopes. Putting a BOM in the wrong configuration causes “I imported the BOM yet my module still has no version”.

| Declaration Site | Typically Affected Graphs | Notes |
| --- | --- | --- |
| `implementation(platform(...))` | Java product `compileClasspath` and `runtimeClasspath`, per plugin setup. | Common for application dependencies. |
| `api(platform(...))` | `java-library` API; can publish constraints to consumers. | `api` exists only when `java-library` is applied. |
| `testImplementation(platform(...))` | Test compile/runtime classpaths, per inheritance/configuration. | Does not govern production runtime by default. |
| `testRuntimeOnly(platform(...))` | Test runtime, absent from test compile classpath. | Useful when only runtime alignment is needed. |
| `annotationProcessor(platform(...))` | Annotation processor path. | Separate from `implementation`, e.g., Lombok/Micronaut processing. |
| `testAnnotationProcessor(platform(...))` | Test annotation processor path. | Only when test processing needs it. |
| `runtimeOnly(platform(...))` | Production runtime graph. | Does not give a version to a compile-only dependency on the compile classpath. |

Importing a BOM via `implementation` does not automatically pass its constraints into **isolated configurations** (such as `annotationProcessor`). If kapt/KSP/Android/other plugins create dedicated configurations, target each plugin's own configuration/API rather than assuming everything inherits from `implementation`.

### BOM for Unit Tests: JUnit Example

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.10.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is a **sample build script** usable in a project with Java test sources; without `src/test`, running `test` reports `NO-SOURCE`. `testImplementation(platform(...))` provides constraints for JUnit modules on the test classpath; `testImplementation("org.junit.jupiter:junit-jupiter")` is what actually requests the library.

To inspect its state clearly:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
./gradlew test
~~~

`useJUnitPlatform()` tells the Gradle Test task to use JUnit Platform to discover/run tests; it does not automatically fetch JUnit dependencies—that belongs in `dependencies`.

### Runnable Test Sample

`src/test/java/example/CalculatorTest.java`:

~~~java
package example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, 2 + 3);
    }
}
~~~

With the JUnit build script above, the test succeeds once dependencies resolve. Gradle does not necessarily print stdout for every passing test by default; do not invent a fixed `PASS` output line. You can run `./gradlew test --info` or open the HTML test report to view results. This section is an **additional example**, not a replacement for the full Jackson project.

## 9. A Version Catalog Is Not a BOM

In `gradle/libs.versions.toml`:

~~~toml
[versions]
jackson = "2.17.2"

[libraries]
jackson-bom = { module = "com.fasterxml.jackson:jackson-bom", version.ref = "jackson" }
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind" }
jackson-core = { module = "com.fasterxml.jackson.core:jackson-core" }
~~~

In `build.gradle.kts`:

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform(libs.jackson.bom))
    implementation(libs.jackson.databind)
    implementation(libs.jackson.core)
}
~~~

This snippet demonstrates using **version catalog aliases** for a BOM and its modules. To run as a full app, you still need `application.mainClass` and suitable Java sources (see section 4).

**Two distinct roles:**

- A version catalog merely centralizes module/version declarations in build scripts. It **does not apply the Jackson BOM versions across the project** unless you declare `platform(libs.jackson.bom)` on the proper configuration.
- A BOM/platform adds **version constraints** to the dependency resolution graph. If no one requests a module, the BOM does not add it.
- Giving `jackson-databind` its own version inside the alias creates a **competing** version request against the BOM. To let the BOM serve as the version source for Jackson, module aliases are typically **versionless**, while the BOM alias pins the version.
- A version catalog does not resolve transitive conflicts across all dependencies just because a TOML table exists; that requires constraints/platforms participating in the graph.

Also avoid confusing plugin aliases `libs.plugins.*` (plugin ID/version) with library aliases in `dependencies` or Gradle model accessors.

### When Multiple Modules Need a BOM

In a multi-project build, **each consuming project/configuration** needs to receive the version constraints in an appropriate way. You can use a shared alias, a convention plugin, or a shared **`java-platform` project**. Never put `platform(...)` in root `build.gradle.kts` and assume subprojects inherit constraints; the root project is its own project.

## 10. Creating an Internal Gradle Platform With `java-platform`

BOMs can be published by vendors as Maven POMs; Gradle also provides the `java-platform` plugin to publish an organization's own **platform component**.

Suppose the build has:

~~~text
company-build/
├── settings.gradle.kts
├── versions/build.gradle.kts
├── app/build.gradle.kts
└── ...
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "company-build"
include("versions", "app")
~~~

`versions/build.gradle.kts`:

~~~kotlin
plugins {
    `java-platform`
}

group = "org.example"
version = "1.0"

dependencies {
    constraints {
        api("com.fasterxml.jackson.core:jackson-databind:2.17.2")
        api("com.fasterxml.jackson.core:jackson-core:2.17.2")
        api("com.fasterxml.jackson.core:jackson-annotations:2.17.2")
    }
}
~~~

In Kotlin syntax, `` `java-platform` `` wraps the plugin ID in **backticks**; do not substitute another string literal form. `java-platform` creates a **version-management-only** project without requiring `versions` itself to use any Jackson classes.

`app/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform(project(":versions")))
    implementation("com.fasterxml.jackson.core:jackson-databind")
}

application {
    mainClass.set("example.App")
}
~~~

Here app receives constraints from `:versions` instead of repeating Jackson module versions everywhere. To actually run app, you need `example.App` (you can use the Java file from section 4) and a suitable JDK/Wrapper.

### Importing a Maven BOM Into an Internal `java-platform`

A `java-platform` project may want to **import a published BOM** and expose constraints to many apps. Gradle requires enabling dependency declarations on the platform via `allowDependencies()`:

~~~kotlin
plugins {
    `java-platform`
}

repositories {
    mavenCentral()
}

javaPlatform {
    allowDependencies()
}

dependencies {
    api(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))
}
~~~

This is an **alternative** to the `versions/build.gradle.kts` above; do not mix it with duplicate constraint blocks unnecessarily. Apps can then use `implementation(platform(project(":versions")))`. `allowDependencies()` is required because `java-platform` forbids regular dependencies by default; this is a platform-to-platform dependency, not a Java library to compile.

If publishing the platform project:

~~~kotlin
plugins {
    `java-platform`
    `maven-publish`
}

group = "org.example"
version = "1.0"

publishing {
    publications {
        create<MavenPublication>("companyPlatform") {
            from(components["javaPlatform"])
        }
    }
}
~~~

This is a **publishing snippet** to pair with a complete `java-platform` setup and valid repository. Gradle can publish platforms with both Gradle Module Metadata and a Maven BOM/POM mapping for consumers. Never infer from a successful `publish` that Maven and Gradle consumers receive identical semantics: verify the actual published metadata and constraints.

## 11. BOMs Differ From Spring's Dependency Management Plugin

In basic Gradle builds, **no extra plugin is needed** to import a Maven BOM:

~~~kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.3.0"))
    implementation("org.springframework:spring-core")
}
~~~

`platform(...)` is **Gradle's native mechanism**. Some Spring Boot projects use the `io.spring.dependency-management` plugin for Maven-like version management semantics or Spring plugin integration. That is a **different system**; do not blindly mix the two or copy `dependencyManagement { imports { ... } }` from plugin docs into builds using only native Gradle platforms.

If a project already uses the Spring Boot/dependency management plugin, identify **which version source is active** before adding another BOM. Combining version constraints from multiple mechanisms unintentionally makes the graph hard to reason about.

**Do not confuse the Spring Boot BOM with the Spring Boot Gradle plugin version:** plugin and BOM versions are usually related, yet they are distinct coordinates/objects. For example, `org.springframework.boot:spring-boot-dependencies:3.3.0` is a BOM containing dependency management metadata, not a plugin ID.

## 12. Two BOMs Managing the Same Module: What Happens?

If a project imports two BOMs:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.3.0"))

    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

This is a **diagnostic scenario**, not a recommendation to combine two BOMs with those versions. Both can supply constraints for Jackson. Gradle resolves those requirements **together**—there is no “last BOM written wins” rule. The selected version depends on version constraints/ranges, strictness, and rules in the graph. If one BOM is enforced, its forced constraints may override choices from the other BOM, or cause strict conflicts or poor runtime compatibility.

**Better approach:**

1. Determine which BOM is the **ecosystem owner** (e.g., Spring Boot BOM manages the Jackson version tested with Spring Boot).
2. Avoid importing a second BOM if it only creates overlapping version sets without a real need.
3. If overriding a module is unavoidable, check binary compatibility, constraints, strictness, and tests carefully.
4. Run `dependencyInsight --dependency jackson-databind` to see all paths and selection reasons.
5. When upgrading the Jackson stack, prefer upgrading the BOM/stack as a tested whole instead of forcing a single artifact without checking the rest.

### A BOM Does Not Solve “Dependency Hell” Automatically

A BOM cannot ensure:

- A local JAR sitting only in `libs/` gains group/version coordinates.
- An undeclared app dependency magically appears.
- Every module outside the BOM is compatible with versions inside the BOM.
- A forced version stays binary-compatible with code compiled against a higher version.
- Builds remain reproducible when using dynamic versions, uncontrolled repositories, or shifting toolchains.

A BOM is one layer of version management in dependency resolution, **not a substitute for holistic dependency governance**.

## 13. BOMs and Other Forms of Version Constraints

You can attach a rich version constraint to a specific module:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))

    constraints {
        implementation("com.fasterxml.jackson.core:jackson-databind") {
            version {
                strictly("2.17.2")
            }
            because("ABI compatibility verified for this module")
        }
    }

    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

`strictly` imposes a strict bound on a **specific module**, unlike `enforcedPlatform` which can force **a whole set of versions** from a BOM. Incompatible strict constraints cause Gradle to fail resolution; do not apply `strictly` everywhere.

Distinction:

| Tool | Effect |
| --- | --- |
| `platform(BOM)` | Imports version constraints from a BOM/Gradle platform. |
| `enforcedPlatform(BOM)` | Imports and **forces** versions managed by the platform. |
| `constraints { implementation("g:n:v") }` | Places a version requirement on a module if present in the graph. |
| `strictly("v")` | Tightens strictness of a requirement for a module/range. |
| `resolutionStrategy.force("g:n:v")` | Configuration-level resolution rule forcing a version; requires scope care. |
| Dependency locking | Saves/checks **resolved versions** of the graph for reproducibility. |
| Version catalog | Manages notation/aliases in declarations; does not impose graph constraints on its own. |

You cannot replace everything with `enforcedPlatform`. Nor should you assume “constraint 2.17.2” means an exact fixed pin like `strictly("2.17.2")`. For stable versions and controlled updates, combine regular BOMs, lockfiles, dependency verification, and appropriate tests.

## 14. Debugging: Why Isn't My Module Getting Its Version From the BOM?

Check in order:

1. **Has a plugin created the configuration?** Without `java`/`application`/`java-library` or a matching plugin, `implementation` may not exist.
2. **Can the BOM itself resolve?** Are `mavenCentral()` or the BOM's repository declared properly? Is a proxy/network blocking it?
3. **Is it a real BOM?** Does the coordinate point to a POM managing versions/Gradle platform metadata, or just an ordinary JAR module?
4. **Does the module to align appear in the graph?** A BOM only manages versions; it does not add modules.
5. **Is the BOM in the right configuration?** `testImplementation(platform(...))` does not govern production `compileClasspath`.
6. **Is the module actually listed in the BOM?** If there is no constraint for that `group:name`, Gradle will not infer a version merely from a shared namespace.
7. **What versions are requested elsewhere?** Direct and transitive requests can raise the selected version above a regular platform.
8. **Are stronger constraints/forces/enforced platforms active?** Check `strictly`, other platforms, resolution rules, or dependency-management plugins.
9. **Which variant was selected?** `java-api`/`java-runtime`, JVM target, and metadata affect the graph.
10. **Is versionless syntax used properly?** `implementation("g:n")` is valid when the graph provides an appropriate version constraint, yet fails if none exists.

Essential commands:

~~~bash
# Single-module root app
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath

# One module and why its final version was selected
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath

# Find the BOM/platform in the graph
./gradlew dependencyInsight --dependency jackson-bom --configuration runtimeClasspath

# Multi-project: :app project
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency jackson-databind --configuration runtimeClasspath

# When variant details are needed (depending on Gradle version)
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath --all-variants
~~~

In the output you may encounter:

- `2.16.1 -> 2.17.2`: requested → selected.
- `(c)`: constraint, not an artifact.
- `(*)`: subtree already expanded elsewhere.
- “By constraint”: version influenced by a constraint.
- “By conflict resolution”: Gradle selected among multiple version requests.
- “Forced”: a rule or enforced platform forced a version.

Exact selection reason strings and formatting vary by Gradle version; inspect the **actual report** rather than expecting a rigid output template.

### Error `Could not find g:n:.` on Versionless Modules

This error can occur when `implementation("g:n")` lacks any matching version constraint in the resolved configuration. Check that the BOM manages that exact module, sits in the right graph, and the repository has valid metadata. **Adding a manual version** can help diagnose, yet if the goal is using the BOM, fix the constraint source first instead of maintaining two parallel version sources.

## 15. Decision Matrix: Choose `platform` or `enforcedPlatform`?

| Scenario | Preferred Direction | Reason |
| --- | --- | --- |
| Java app using Jackson/JUnit BOM to align libraries | `platform` | Uses vendor-supplied constraints while participating normally in resolution. |
| Dedicated test suite needing uniform JUnit versions | `testImplementation(platform(...))` | Proper test scope; does not impose policy on production. |
| `java-library` published to many clients | `api/implementation(platform(...))` per API contract | Avoids unexpected version coercion on consumers. |
| Final un-published app requiring a tested stack | Consider `enforcedPlatform`, test thoroughly | Force can fit when compatibility is verified. |
| Two overlapping, conflicting BOMs | Review ownership, version requirements, `dependencyInsight` | Do not blindly add enforced just to silence errors. |
| Want exact same versions across builds | `platform` + dependency locking | BOM supplies constraints; lockfile records resolved versions. |
| Organization wants to publish shared version rules | `java-platform` and standard publication | Centralizes constraints with a clear sharing model. |
| Module exists only as a local JAR | Publish module metadata or declare file properly | A BOM has no knowledge of local file paths. |
| Versionless dependency error in processor path | Import platform in the exact processor configuration | Isolated configurations need their own constraints. |

**Implementation tip:** start with `platform`, verify the graph and tests, and choose `enforcedPlatform` only when a documented and tested version-enforcement policy exists.

## 16. Common Errors

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Imported BOM yet a JAR is missing | BOM does not auto-add modules. | Add `implementation("group:name")` / proper scope. |
| Versionless module fails to resolve | BOM does not manage the module or wrong scope/repository. | Check BOM coordinates, configuration, and metadata. |
| Final version exceeds BOM number | Regular `platform` does not force; conflict resolution picked another version. | Run `dependencyInsight`; verify consistency instead of forcing down arbitrarily. |
| `enforcedPlatform` downgrades a module | Forced versions override other requests. | Check compatibility, consider regular platform and BOM upgrade. |
| Your library forces Jackson on consumer apps | Enforced platform exported transitively via library dependency model. | Avoid publishing enforced platforms; switch to regular platform. |
| App hits `NoSuchMethodError` at runtime | Modules mixed versions or forced down onto API missing method. | Check runtime graph of all Jackson modules; upgrade stack with tests. |
| Spring Boot/BOM versions overlap | Multiple version management sources. | Choose owner BOM; understand plugin vs native platform rules. |
| Imported BOM in `testImplementation` yet main compile lacks version | BOM participates only in test scope. | Place platform in `implementation` for main if needed. |
| Annotation processor ignores BOM | `annotationProcessor` has a separate graph. | Import platform into the processor configuration. |
| `api(platform(...))` errors out | `api` missing because `java-library` plugin is not applied. | Apply the proper plugin or use `implementation`. |
| TOML alias has a different Jackson version than BOM | Catalog alias creates a competing version request. | Use versionless module aliases when the BOM is the version owner. |
| Published POM behaves differently from Gradle consumers | Maven POM does not preserve all Gradle constraints/variants/forced semantics. | Inspect `.module`, POM, and test Maven/Gradle consumers. |
| BOM module fails to download | Repo missing POM, wrong coordinates, proxy/network. | Check `repositories`, credentials, `--info`, and actual artifact URL. |
| Cache/build varies by environment | Dynamic versions, changing repositories, differing Java toolchains. | Pin versions, wrapper, lockfiles/verification, and CI. |

## 17. Review and Safe-Practice Checklist

- [ ] BOM has exact module coordinates, a fixed version, and a trusted repository.
- [ ] BOM is imported with `platform(...)` on the configuration whose versions actually need management.
- [ ] Modules to use have their own dependency declarations; the BOM does not add them automatically.
- [ ] Every versionless module is genuinely managed by the BOM/constraint, never guessed from group name.
- [ ] `dependencyInsight` has been inspected to distinguish requested vs selected versions.
- [ ] Regular `platform` is not assumed to hard-pin versions; rich/strict constraints are understood if present.
- [ ] `enforcedPlatform` is used only with a clear enforcement rationale and binary/runtime compatibility tests.
- [ ] Forced versions are not accidentally published/enforced onto consuming libraries.
- [ ] Test/runtime/processor platform declarations sit in the right configurations.
- [ ] Version catalog aliases do not conflict with the BOM via redundant versions.
- [ ] With multiple BOMs, one version-management owner is defined per module family.
- [ ] Tests exist for BOM upgrades or constraint changes, inspecting runtime artifacts rather than compile alone.
- [ ] Gradle Wrapper and dependency locking/verification are used when reproducibility is required.
- [ ] For published libraries, Gradle Module Metadata, Maven POM, and independent consumers are tested.
- [ ] `BUILD SUCCESSFUL` on a single task is not treated as proof that the whole runtime dependency stack is compatible.

## 18. Self-Check Questions

1. **What is a BOM?** A version management collection, typically published via a Maven POM's `dependencyManagement`.
2. **Does `implementation(platform("g:bom:v"))` automatically put every JAR in the BOM onto the classpath?** No. Only actually requested modules appear.
3. **Why can `implementation("jackson-databind")` without a version still work?** Because a platform in the matching graph provides a version constraint for that module.
4. **Does `platform` always pin the exact BOM version?** No. Version selection combines requirements/rules; the selected version can differ.
5. **What does `enforcedPlatform` do in addition?** Forces versions managed by the platform, capable of overriding direct/transitive requests.
6. **Should `enforcedPlatform` be used in published libraries?** Usually avoided because forced constraints can leak to consumers; use only with clear justification and testing.
7. **If you import only the BOM without declaring any Jackson module, can Java `import com.fasterxml...ObjectMapper`?** No. A BOM does not supply library JARs by itself.
8. **Does `testImplementation(platform(...))` govern `runtimeClasspath` of the main app by default?** No.
9. **Does a version catalog replace a BOM?** No. A catalog manages notation/aliases; a BOM contributes version constraints to the graph.
10. **How do you find out which version Gradle picked and why?** Run `dependencies` + `dependencyInsight` on the right configuration.
11. **If two BOMs both manage Jackson, is there a “last line wins” rule?** No. Gradle applies constraints/conflict resolution; inspect the real graph.
12. **Is a local JAR `libs/jackson-core.jar` subject to BOM constraints automatically?** Not like a GAV module; it is a file dependency.
13. **What is a `java-platform` project used for?** Centralizing/publishing version constraints across multiple modules/projects.
14. **What is required to import a Maven BOM into a `java-platform` project?** `javaPlatform { allowDependencies() }` followed by `api(platform("g:bom:v"))`.
15. **Does a BOM replace dependency locking?** No. A BOM supplies constraints, while locking records resolved versions to improve reproducibility.
16. **If `enforcedPlatform` forces a lower version than an API another library requires, what can happen?** The build can fail resolution or crash at runtime with ABI errors; inspect the dependency graph and compatibility.
17. **Why is the JUnit BOM typically placed in a test configuration?** It manages modules used primarily in tests and does not belong in the production graph.

## 19. Official Documentation

- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): `platform`, `enforcedPlatform`, Maven BOMs, and native Gradle platforms.
- [Gradle — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): platform constraints, rich versions, publishing.
- [Gradle — Declaring and Managing Versions](https://docs.gradle.org/current/userguide/dependency_versions.html): requested vs selected, version ranges, rich version constraints.
- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html): graph resolution, conflict selection, artifacts.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, selection reasons.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): `libs.versions.toml`, aliases, and differences from version constraints.
- [Gradle — Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html): `java-platform`, `allowDependencies`, publishing.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking resolved versions, reproducible dependency graphs.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): publication metadata, variants, and constraints.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): component publication and Maven POMs.