# Managing Dependency Versions in Spring Boot Projects with Gradle

**Knowledge Group:** Gradle Ecosystem.  
**Scope:** Spring Boot Gradle Plugin, Spring Boot BOM, Gradle native `platform`, Spring Dependency Management Plugin, version catalogs, dependency constraints, multi-project builds, resolution diagnostics, upgrades, and CI.

## 1. Why Shouldn't a Spring Boot Application Manually Pin Every Library Version?

A Spring Boot application typically has dozens of **direct** dependencies and hundreds of **transitive** dependencies:

```text
Application
  |
  +-- spring-boot-starter-web
  |     +-- spring-web
  |     +-- spring-webmvc
  |     +-- embedded servlet container
  |     +-- Jackson and many other components
  |
  +-- spring-boot-starter-validation
  |     +-- Bean Validation API
  |     +-- Hibernate Validator
  |
  +-- spring-boot-starter-test
        +-- JUnit Jupiter
        +-- AssertJ
        +-- Spring Test
        +-- Mockito and test utilities
```

Specific dependency names/components change across Spring Boot versions; the diagram is conceptual. If developers pin individual library versions manually, errors easily appear:

- Spring Framework modules drift out of sync: `spring-core`, `spring-web`, and `spring-context` no longer belong to a set tested together.
- Jackson `jackson-databind`/`jackson-core` come from different release trains.
- `NoSuchMethodError` or `NoClassDefFoundError` occurs at runtime even though compilation succeeded.
- Logging API and implementation mismatch; the logging backend fails to load or multiple providers collide.
- JUnit Jupiter, JUnit Platform Launcher, and Spring Test become incompatible when upgraded out of sync.
- One module pins version A, another pins B, and Gradle picks C via resolution rules.
- Attempting to fix a CVE by overriding one artifact while forgetting its corresponding family/BOM.
- Upgrading the Spring Boot plugin while forgetting to upgrade the dependency BOM; the packaging plugin and runtime dependencies diverge.
- Using `latest.release` or `+` versions: CI for the exact same commit can resolve different results from day to day.
- Version catalogs make build scripts cleaner but do not automatically enforce constraints on the transitive dependency graph.

**Default solution:** let Spring Boot provide a **curated set of versions managed together** via `org.springframework.boot:spring-boot-dependencies` (BOM), then use one of the two Gradle mechanisms supported by Spring Boot:

1. **Gradle native BOM support**: `platform(...)`.
2. **Spring Dependency Management Plugin**: `io.spring.dependency-management`.

Both mechanisms serve a similar purpose but **do not handle overrides/constraints identically**. Do not mix both out of habit without understanding the consequences.

### Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **Gradle plugin version**, **Spring Boot BOM version**, and **dependency resolved version**.
2. Choose between `platform` and `io.spring.dependency-management` based on your needs.
3. Write a complete Java 17 + Spring Boot 3.5.x application using Gradle Kotlin DSL.
4. Declare starters without versions when they are managed by the Boot BOM.
5. Read `dependencies` and `dependencyInsight` to see which version is actually selected.
6. Use `libs.versions.toml` to keep the plugin/BOM in a single source of truth.
7. Manage BOMs across multi-module `:app`/`:library` builds without polluting the public API.
8. Understand `constraints`, `strictly`, `platform`, and `enforcedPlatform` before overriding.
9. Know how to handle dependencies outside the Boot BOM, the Spring Cloud BOM, and CVE patches.
10. Upgrade Spring Boot in a controlled way, lock down lockfiles/verification metadata, and verify in CI.

## 2. Four Kinds of "Version" Easily Confused

| Version Type | Where Declared? | What Does It Control? |
| --- | --- | --- |
| **Spring Boot Gradle Plugin** | `plugins { id("org.springframework.boot") version "..." }` | `bootRun`, `bootJar`, packaging, plugin integration |
| **Spring Boot dependencies BOM** | `platform("org.springframework.boot:spring-boot-dependencies:...")` or Spring DM import | Set of dependency version constraints/recommendations |
| **Version on a declaration** | `implementation("group:name:version")` or catalog | Version **requested** for a specific artifact |
| **Version Gradle actually resolves** | `runtimeClasspath`, `compileClasspath`, `testRuntimeClasspath` | Version **selected** after BOM, constraints, conflicts, and variants |

**An easily misunderstood configuration example:**

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.5.16"
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
}
```

The snippet above is **incomplete** without `io.spring.dependency-management` or Gradle `platform(...)` on the appropriate dependency configurations. Applying **only the Boot Gradle plugin** must not be assumed to automatically resolve all versionless dependencies. Spring Boot documentation instructs applying the dependency management plugin **or** using Gradle native BOM support.

The Boot plugin version and BOM version **should normally stay aligned** to the same Spring Boot release, though Gradle does not implicitly enforce that when you manually type `platform("...:BOM_VERSION")`.

## 3. What Is a BOM and How Does It Work?

A BOM (*Bill of Materials*) in the Maven ecosystem is a POM with a `dependencyManagement` section that provides a curated set of managed versions for many Maven coordinates. Spring Boot publishes:

```text
org.springframework.boot:spring-boot-dependencies:<boot-version>
```

The BOM manages not only `org.springframework.boot` artifacts, but also selects versions for a wide list of third-party libraries: Spring Framework, Jackson, logging, embedded servlet containers, testing libraries, database drivers, etc.

Conceptual example:

```text
spring-boot-dependencies:3.5.16
   |
   +-- spring-boot-starter-web     -> version matching Boot 3.5.16
   +-- spring-context             -> matching Spring Framework release
   +-- jackson-databind           -> managed Jackson release
   +-- slf4j-api                  -> matching logging release
   +-- junit-jupiter              -> matching JUnit release
   +-- ...
```

**Not every library on Maven Central is in the BOM.** If you add an artifact not managed by the Boot BOM, you still need a version from a catalog, a dependency constraint, or another platform.

To know whether **a specific coordinate** is managed by Boot 3.5.16 and its expected version, see the [Spring Boot 3.5 Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html) list. Do not guess versions from memory, because managed versions change across maintenance releases.

### 3.1. A BOM Is Not a Plugin

- **Plugin**: code extending Gradle lifecycle/tasks.
- **BOM**: participates in **dependency resolution** and supplies constraints.
- **Starter**: a dependency grouping commonly used modules, paired with Spring Boot auto-configuration under runtime conditions.
- **Version catalog**: a table of aliases/coordinates so build scripts stay concise and consistent.
- **Dependency lockfile**: records locked resolved dependencies for reproducible builds; does not replace a BOM.

These components can coexist, but one cannot completely replace another.

## 4. Choosing a Version Management Strategy

Official Spring Boot documentation supports two strategies:

| Criterion | Gradle `platform(...)` | `io.spring.dependency-management` |
| --- | --- | --- |
| Mechanism | Native Gradle BOM/platform constraints | Plugin emulating Maven dependency management |
| Applying Boot BOM | Explicit `platform(...)` or `BootPlugin.BOM_COORDINATES` | Auto-imports matching BOM when Boot and DM plugins are both applied |
| Versionless dependency declarations | Yes, if configuration receives the BOM | Yes, for managed dependencies |
| Scope control | Via dependency configurations and inheritance | Via the plugin's dependency management model |
| Override via BOM properties | No; use Gradle mechanisms | Yes; property-based customization |
| Performance | Often faster per Spring Boot docs | Adds a plugin and processing layer |
| Debugging resolution | `dependencies`, `dependencyInsight` | Same two commands; plugin may add its own report |
| Multi-module | Declare `platform` on needed configurations | Apply DM/BOM to needed modules |
| Recommendation for new projects | Strong choice if preferring Gradle-native | Suitable when Maven-style override compatibility is needed |

**The main hands-on lab uses Gradle native BOM support**: less magic, clear visibility into which configuration receives constraints, and works cleanly with version catalogs. Section 8 presents the `io.spring.dependency-management` approach independently.

**Do not apply both strategies just because you saw two snippets on the Internet.** If both Spring DM and a native `platform` place constraints on the same configuration, explaining version selection becomes harder. When migrating, measure the dependency tree before and after, pick one strategy, and run tests.

## 5. Pinned Versions and Environment for the Example

To keep the article reproducible, the example pins:

- **Spring Boot Gradle Plugin**: `3.5.16`.
- **Spring Boot BOM**: `3.5.16`.
- **Java source/target**: Java 17 toolchain.
- **Gradle Wrapper**: Gradle `8.14.3`.
- **DSL**: Gradle Kotlin DSL (`*.gradle.kts`).
- **Test**: JUnit Jupiter via `spring-boot-starter-test`.
- **Application**: Spring MVC endpoint returning fixed text.

`3.5.16` is a Spring Boot 3.5.x release published in Spring documentation; the 3.5 Gradle plugin supports Gradle 8.x releases from 8.4 onward. Gradle 8.14.3 and JDK 17 form a suitable combination for the demo. **These are pinned versions for the example, not advice to always run an older release or a claim of "latest" at all times.**

In projects using Spring Boot 4.1.x, documentation/plugins/module names and minimum Gradle versions change. Do not copy Boot 3.5 dependency/test annotations verbatim to Boot 4 without reading the migration notes; see Section 19.

## 6. Complete Single-Module Demo — Java 17 + Spring Boot 3.5.16 + Native BOM

### 6.1. Directory Tree

```text
boot-bom-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/com/example/bootdemo/
    │   ├── BootBomApplication.java
    │   └── GreetingController.java
    └── test/java/com/example/bootdemo/
        └── GreetingControllerTest.java
```

There are two production Java files, one Java test, and two Gradle scripts. No database, Redis, or Docker is needed.

**Preparation:** JDK 17, a real Gradle Wrapper or pre-installed Gradle to generate the Wrapper, and Maven Central/approved mirror for plugins/dependencies. Do not hand-craft `gradle-wrapper.jar`. One way to initialize it in a new project is:

```bash
gradle wrapper --gradle-version 8.14.3 --distribution-type bin
```

Afterward, use `./gradlew` or `gradlew.bat` instead of a system-wide Gradle installation, and commit the Wrapper scripts/JAR/properties after verifying a trusted source.

### 6.2. `settings.gradle.kts`

```kotlin
rootProject.name = "boot-bom-lab"
```

When Gradle runs, this file sets the project root name; the default `bootJar` artifact typically uses the corresponding project name/version.

### 6.3. Complete `build.gradle.kts`

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.5.16"
}

group = "com.example"
version = "0.1.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // Spring Boot BOM manages versions on main classpaths.
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:3.5.16")
    )

    // Starters managed by the BOM, no version specified per starter.
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    // Declare BOM explicitly for test configurations rather than relying
    // on an implicit assumption about configuration inheritance.
    testImplementation(
        platform("org.springframework.boot:spring-boot-dependencies:3.5.16")
    )
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**The code above does not apply `io.spring.dependency-management`.** The Spring Boot plugin sets up `bootRun`/`bootJar` tasks when the Java plugin is also applied; the Gradle native platform handles versions.

**Exact breakdown of each part:**

1. `plugins { java }` provides `compileJava`, `test`, `jar`, `check`, and Java source sets.
2. Spring Boot plugin `3.5.16` provides Boot tasks and packaging integration; it does not replace `platform(...)`.
3. `group`/`version` are project metadata and affect artifact naming, not the Spring BOM version.
4. `repositories { mavenCentral() }` serves dependency artifacts; plugin resolution typically uses the Gradle Plugin Portal via the `plugins` DSL (unless `settings` overrides it).
5. `java.toolchain=17` selects the Java compiler/JDK toolchain. The JVM running the Gradle Daemon can differ if Gradle/JVM compatibility allows.
6. `implementation(platform(...))` applies constraints on the main compile/runtime dependency graph.
7. `testImplementation(platform(...))` makes test scope management explicit: `spring-boot-starter-test`/`junit-platform-launcher` get versions from the same BOM.
8. `implementation("...:spring-boot-starter-web")` has no version yet is **valid because the BOM** provides a managed version.
9. `spring-boot-starter-validation` is managed by the BOM and provides Bean Validation for the app, even though the demo endpoint does not strictly require it.
10. `testRuntimeOnly("org.junit.platform:junit-platform-launcher")` uses the Boot BOM for a managed launcher version, appropriate when JUnit Platform tests require the engine/launcher.
11. `useJUnitPlatform()` tells the Gradle `Test` task to run JUnit 5 Jupiter tests.
12. Do not pin individual versions of Spring Framework, Jackson, SLF4J, or JUnit without a tested reason.
13. `platform(...)` uses a BOM coordinate **with a version**, unlike the versionless starters.

### 6.4. `BootBomApplication.java`

File `src/main/java/com/example/bootdemo/BootBomApplication.java`:

```java
package com.example.bootdemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class BootBomApplication {

    public static void main(String[] args) {
        SpringApplication.run(BootBomApplication.class, args);
    }
}
```

`@SpringBootApplication` enables Spring Boot auto-configuration and component scanning from root package `com.example.bootdemo`. The code uses Java 17-compatible syntax.

### 6.5. `GreetingController.java`

File `src/main/java/com/example/bootdemo/GreetingController.java`:

```java
package com.example.bootdemo;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GreetingController {

    @GetMapping("/hello")
    public String hello() {
        return "Hello, managed dependencies!";
    }
}
```

Spring MVC automatically maps the `GET /hello` endpoint. The returned string is the HTTP response body, with no newline added by this method.

### 6.6. `GreetingControllerTest.java`

File `src/test/java/com/example/bootdemo/GreetingControllerTest.java`:

```java
package com.example.bootdemo;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(GreetingController.class)
class GreetingControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void helloEndpointReturnsExpectedText() throws Exception {
        mockMvc.perform(get("/hello"))
            .andExpect(status().isOk())
            .andExpect(content().string("Hello, managed dependencies!"));
    }
}
```

**Why is this test valuable?**

- `@WebMvcTest` is a Boot 3.5 test slice for Spring MVC. It loads the needed web layer/test components without requiring a database connection.
- `MockMvc` dispatches a request to the controller within the test context without opening a public network port.
- `spring-boot-starter-test` supplies the Spring Test/JUnit/MockMvc testing stack aligned with the Boot BOM.
- Test failures indicate that the source/runtime/test dependency graph no longer aligns, rather than just checking whether "the build script parses".
- This is a **test method**; Gradle console output depends on logs, while the expected assertion is HTTP status 200 and the exact response body.

### 6.7. Running the Build and Application

Linux/macOS:

```bash
./gradlew --version
./gradlew clean test bootJar --no-daemon --console=plain
./gradlew bootRun --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean test bootJar --no-daemon --console=plain
.\gradlew.bat bootRun --console=plain
```

Once `bootRun` starts, call from a second terminal:

```bash
curl -fsS http://localhost:8080/hello
```

Or PowerShell:

```powershell
Invoke-RestMethod -Uri http://localhost:8080/hello
```

Expected **exact** HTTP response body:

```text
Hello, managed dependencies!
```

Note that `curl` may not print a trailing newline. Spring Boot startup logs, task outcomes, timestamps, and port messages are **not** shown here as fixed output. If port 8080 is occupied, configure `server.port` in properties or `--args` for `bootRun` and use the matching URL.

The expected default `bootJar` artifact is:

```text
build/libs/boot-bom-lab-0.1.0.jar
```

It can be launched with:

```bash
java -jar build/libs/boot-bom-lab-0.1.0.jar
```

`bootJar` creates an executable archive containing application classes and required dependencies. Gradle's regular `jar` may produce a separate `*-plain.jar` depending on Boot plugin configuration; do not confuse `jar` with `bootJar` when running `java -jar`.

### 6.8. What to Watch Out for Regarding Selected Versions?

Plugin version `3.5.16` and BOM version `3.5.16` match **because we declared them explicitly**. If someone changes only:

```kotlin
id("org.springframework.boot") version "3.5.16"
```

to another version while forgetting to update:

```kotlin
platform("org.springframework.boot:spring-boot-dependencies:3.5.16")
```

then the packaging plugin and runtime dependencies may no longer belong to the same Spring Boot release. That is why a version catalog helps reduce the number of places to edit.

## 7. Inspecting the Dependency Tree: Declared Version vs Selected Version

Gradle does not simply "download coordinates"; it must resolve:

- Requested versions from direct/transitive dependencies.
- Constraints coming from BOMs and Gradle platforms.
- Conflict resolution rules and rich version constraints.
- Configuration attributes/variants.
- Dependency substitutions, excludes, and capabilities if present.
- Lockfiles/verification policies in applicable builds.

From the demo:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

PowerShell:

```powershell
.\gradlew.bat dependencies --configuration compileClasspath
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencies --configuration testRuntimeClasspath
```

**Reading the output properly:**

- `spring-boot-dependencies:3.5.16` is the imported platform.
- Entries marked `(c)` represent **dependency constraints**, not a JAR packaged like a regular artifact.
- An arrow `A -> B` indicates Gradle selected resolved version B instead of requested version A.
- A version "selected by rule/constraint" may come from another BOM/plugin/platform.
- `(*)` typically indicates a subtree already printed earlier.
- The tree for `compileClasspath` differs from `runtimeClasspath` and `testRuntimeClasspath`; do not use one tree to represent all.

**Do not assume a Jackson/Netty/JUnit version is "guaranteed" solely from the Boot version.** The Boot BOM has release-specific lists, and the graph may resolve differently due to stronger constraints. Inspect the actual dependency report and official managed coordinates.

### 7.1. The `dependencyInsight` Command — Finding an Exact Version

For example, asking: "Why is `jackson-databind` at the version I see?"

```bash
./gradlew dependencyInsight \
  --dependency com.fasterxml.jackson.core:jackson-databind \
  --configuration runtimeClasspath
```

For Spring Framework:

```bash
./gradlew dependencyInsight \
  --dependency org.springframework:spring-core \
  --configuration runtimeClasspath
```

For a test library:

```bash
./gradlew dependencyInsight \
  --dependency org.junit.jupiter:junit-jupiter \
  --configuration testRuntimeClasspath
```

When running Gradle in Windows PowerShell, place each command on one line:

```powershell
.\gradlew.bat dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
```

`dependencyInsight` explains a dependency **only within the chosen configuration**. It does not prove the artifact is inside `bootJar` if packaging uses a different `runtimeClasspath`/configuration, nor is it a "universal project-wide version".

### 7.2. When to Use `buildEnvironment`?

```bash
./gradlew buildEnvironment
```

This command primarily diagnoses the **buildscript classpath**, i.e., plugins/build logic dependencies, and does not replace `dependencies --configuration runtimeClasspath` for the application. When the Spring Boot plugin resolves incorrectly, `buildEnvironment` can help; when Jackson resolves incorrectly at runtime, use `dependencyInsight` on `runtimeClasspath`.

### 7.3. The Selected Version Can Differ from the BOM's Suggestion

According to Gradle, `platform` adds BOM constraints but **does not guarantee the version can never be upgraded above the BOM number**. If a transitive dependency has a stronger requested version, Gradle may select a higher version. In that case, evaluate compatibility rather than concluding the native BOM "doesn't work".

`enforcedPlatform` can force versions to match the platform, but carries strong side effects for consumer graphs and is usually not the default solution for Spring Boot applications.

## 8. Alternative Approach: Spring Dependency Management Plugin

The Spring Boot Gradle Plugin can work alongside `io.spring.dependency-management`. When **both are applied**, the Spring Boot plugin automatically imports the BOM matching the Boot plugin's exact version.

To test this approach, use a **different `build.gradle.kts` file** instead of the file in Section 6; do not combine both in the same `dependencies` block to avoid mixing two methods.

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.5.16"
}

// The Boot plugin depends on the Spring Dependency Management Plugin;
// Boot docs show applying it this way.
apply(plugin = "io.spring.dependency-management")

group = "com.example"
version = "0.1.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // No manual platform import needed in this approach.
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**Differences from the native BOM:**

- `apply(plugin = "io.spring.dependency-management")` after the Boot plugin (per the mechanism described in Spring Boot docs) activates Boot BOM auto-import.
- Managed starter/test library versions stay aligned to the Spring Boot plugin version.
- Two `platform(...)` declarations are not needed.
- This plugin supports **property-based overrides** of managed versions using Spring Boot BOM properties.
- Resolution/plugin overhead can differ; Spring Boot docs note Gradle native BOM support is generally faster.
- `dependencyManagement` is plugin-specific configuration, not Gradle native platforms syntax.
- If you use a dependency not in the Boot BOM, you still must specify a version or import another BOM.

### 8.1. Overriding via BOM Property Applies Only to the Plugin Approach

When you genuinely need to change a managed version and have verified compatibility, the Spring Dependency Management Plugin supports the corresponding Boot BOM property, for example in this form:

```kotlin
// Syntax illustration only — DO NOT use arbitrary version numbers
// to replace production libraries without testing.
extra["slf4j.version"] = "2.0.17"
```

This is a **syntax-illustration value**, not a recommendation to downgrade/upgrade SLF4J to 2.0.17 with Boot 3.5.16. Check [Boot dependency version properties](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/properties.html) and release/security notes.

**Do not use `extra["slf4j.version"] = ...` to control a native Gradle `platform`.** Spring Boot docs state explicitly that BOM properties are no longer a Gradle-native override mechanism in that mode. Use Gradle constraints/rich versions/resolution rules with a clear reason, then verify with `dependencyInsight`.

### 8.2. Two Dependency Management Modes in Root Are Not Repository Configuration

`repositories { mavenCentral() }` tells Gradle **where to fetch artifacts**, not which versions to select.

`pluginManagement.repositories` in settings serves **plugin resolution**, while `dependencyResolutionManagement.repositories` or project repositories serve dependency artifacts. These are separate layers; Maven Central hosting an artifact does not prove Gradle received BOM constraints.

## 9. Using `SpringBootPlugin.BOM_COORDINATES` to Avoid Hardcoding the Version Twice

With native Gradle BOM and the Boot plugin applied, Spring Boot docs provide:

```kotlin
import org.springframework.boot.gradle.plugin.SpringBootPlugin

plugins {
    java
    id("org.springframework.boot") version "3.5.16"
}

dependencies {
    implementation(platform(SpringBootPlugin.BOM_COORDINATES))
    testImplementation(platform(SpringBootPlugin.BOM_COORDINATES))

    implementation("org.springframework.boot:spring-boot-starter-web")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

`SpringBootPlugin.BOM_COORDINATES` carries the `group:name:version` matching the Spring Boot plugin version. This is one way to avoid duplication.

**Snippet caveat:** to become a complete build file, keep `repositories`, Java toolchain, and Test configuration from Section 6; this snippet only illustrates **how to reference the BOM**. Using the Boot plugin class in a build applying the plugin works well; a `java-library` module that does not apply the Boot plugin may not have this class on its script classpath.

**Two valid centralization paths:**

- Use `SpringBootPlugin.BOM_COORDINATES` when the Boot plugin is present and you want implicit plugin/BOM alignment.
- Use a shared **version catalog** `springBoot` version for both the plugin alias and BOM alias, especially in multi-project builds.

Pick one; there is no need for both just because it is possible.

## 10. Version Catalog: Single Source of Spring Boot Version for Plugin and BOM

Gradle automatically looks up `gradle/libs.versions.toml` and generates type-safe `libs` accessors for the build. A version catalog eliminates repeated literal versions, though it **is not a constraint-enforcement system**.

### 10.1. Complete `gradle/libs.versions.toml`

```toml
[versions]
spring-boot = "3.5.16"

[plugins]
spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }

[libraries]
spring-boot-bom = { module = "org.springframework.boot:spring-boot-dependencies", version.ref = "spring-boot" }
spring-boot-starter-web = { module = "org.springframework.boot:spring-boot-starter-web" }
spring-boot-starter-validation = { module = "org.springframework.boot:spring-boot-starter-validation" }
spring-boot-starter-test = { module = "org.springframework.boot:spring-boot-starter-test" }
junit-platform-launcher = { module = "org.junit.platform:junit-platform-launcher" }
```

**Why does only the BOM alias have a version?**

- The Boot plugin alias uses `version.ref="spring-boot"`.
- The BOM alias uses the **same** `version.ref`.
- Boot-managed starters and JUnit Platform Launcher need no version in the catalog because native `platform(...)` supplies managed versions when dependencies are declared on the right configurations.
- If an artifact is **not** in the Boot BOM, its alias needs its own version or an appropriate platform/constraint; do not leave it blank arbitrarily.

### 10.2. `build.gradle.kts` Using Catalog and Native BOM

```kotlin
plugins {
    java
    alias(libs.plugins.spring.boot)
}

group = "com.example"
version = "0.1.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(platform(libs.spring.boot.bom))
    implementation(libs.spring.boot.starter.web)
    implementation(libs.spring.boot.starter.validation)

    testImplementation(platform(libs.spring.boot.bom))
    testImplementation(libs.spring.boot.starter.test)
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Gradle hyphenated catalog aliases produce nested accessors, so:

- `spring-boot-bom` → `libs.spring.boot.bom`.
- `spring-boot-starter-web` → `libs.spring.boot.starter.web`.
- `spring-boot` plugin alias → `libs.plugins.spring.boot`.

**Real benefit:** When bumping `spring-boot = "3.5.16"` to an approved version, both plugin and BOM **pick up the same version**. Still, you must check Boot major upgrades, starter/test APIs, Gradle/JDK compatibility, lockfiles, and the dependency graph. Do not change one property and assume the upgrade succeeded.

### 10.3. Version Catalog Does Not Decide the Resolved Version

Official Gradle docs emphasize: a catalog is a **repository of coordinates and requested versions**, not a constraint enforcer for transitive dependencies. For instance, if an alias requests `lib:1.0` while a transitive dependency requires `lib:2.0` and there are no strict constraints, Gradle can select 2.0.

**It is the BOM/platform that creates constraints in the graph.** Hence `libs.versions.toml` does not replace `implementation(platform(libs.spring.boot.bom))`. If you omit `platform` in this example, versionless aliases may fail resolution even though the catalog is valid.

### 10.4. Do Not Use the Version Catalog to Re-Pin Every Managed Dependency

Anti-example:

```toml
[versions]
spring-boot = "3.5.16"
spring-core = "6.x.y"
jackson = "2.x.y"
junit = "5.x.y"
logging = "2.x.y"
```

The `x` letters here are **anti-example placeholders**, not values to copy. The point is that manually pinning dozens of artifacts defeats the BOM's role of selecting a synchronized version set. For dependencies inside the Spring Boot BOM, let the BOM manage them; add a catalog version only for a **verified exception**.

## 11. Multi-Module Management: Applications and Java Libraries Are Not Identical

Suppose:

```text
boot-multi/
├── settings.gradle.kts
├── gradle/libs.versions.toml
├── app/build.gradle.kts
└── core/build.gradle.kts
```

- `:app` is the Spring Boot application, with `bootJar` and the runtime dependency graph.
- `:core` is a shared Java library, which may not need the Boot plugin.
- Both need sound version management, yet **you do not have to apply the Spring Boot plugin to every module**.

### 11.1. Root `settings.gradle.kts`

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "boot-multi"
include(":app", ":core")
```

This is a root settings file using centralized dependency repositories. If project repositories are also declared in subprojects, Gradle may still allow them depending on repository mode; when you want to forbid all project repositories and keep a single source, add `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)` per Gradle docs. You do not need to enable that option just to learn version management.

### 11.2. Root Catalog

Use `gradle/libs.versions.toml` from Section 10, sharing a single `spring-boot` version for plugin/BOM.

### 11.3. `app/build.gradle.kts`

```kotlin
plugins {
    java
    alias(libs.plugins.spring.boot)
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(platform(libs.spring.boot.bom))
    implementation(project(":core"))
    implementation(libs.spring.boot.starter.web)

    testImplementation(platform(libs.spring.boot.bom))
    testImplementation(libs.spring.boot.starter.test)
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

`:app` selects the Spring Boot runtime ecosystem and produces a bootable application. The app's `runtimeClasspath` receives `:core` dependencies via the project dependency.

### 11.4. `core/build.gradle.kts`

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // Import the BOM only if core directly uses Boot-managed coordinates.
    implementation(platform(libs.spring.boot.bom))
    implementation("org.springframework:spring-context")

    // Example core-specific tests:
    testImplementation(platform(libs.spring.boot.bom))
    testImplementation(libs.spring.boot.starter.test)
    testRuntimeOnly(libs.junit.platform.launcher)
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**Limits of the multi-module snippets:** these illustrate dependency management. Appropriate Java source/test classes are needed to actually run `:core:test`/`:app:bootJar`; do not treat two snippets alone as a complete application. See Section 6 for the standalone runnable example.

### 11.5. Should a Library Use `api(platform(...))`?

Be careful:

- `implementation(platform(...))` adds BOM constraints to the library's **internal implementation** configurations.
- `api(platform(...))` can **export** platform constraints into consumers' compile API surfaces when Gradle Module Metadata is published.
- If `:core` is an internal library used only inside a Boot ecosystem, exposing constraints to consumers may be intentional.
- If `:core` is a **public general-purpose Java library**, forcing the entire Boot BOM onto consumers can be disruptive or cause conflicts, especially if consumers do not use Boot.
- Applications are usually where **full runtime dependency alignment** is decided; libraries should publish only genuinely needed API constraints rather than unconditionally imposing the whole application BOM.

**A BOM does not automatically apply to all modules/configurations** just because the root project contains it. Apply the right Gradle configuration scopes in each resolved project.

## 12. Scopes and Gradle Configuration Inheritance

The same dependency may be needed in several places:

| Configuration | Purpose | Example |
| --- | --- | --- |
| `implementation` | Internal compile/runtime of app/library | Spring MVC starter |
| `api` | Public library API (`java-library`) | Types appearing in public method signatures |
| `compileOnly` | Compile only, omitted from runtime | Compile-only annotations |
| `runtimeOnly` | Runtime only | JDBC driver when code does not reference it directly |
| `testImplementation` | Test compilation/execution | Spring Boot Starter Test |
| `testRuntimeOnly` | Test runtime | JUnit Platform Launcher |
| `annotationProcessor` | Annotation processing classpath | Processor library |
| `testAnnotationProcessor` | Annotation processors for tests | When tests use generated code |

An imported platform affects only the configurations **on which it is declared** and configurations extending from them appropriately. Spring Boot docs themselves note that the same platform may need to be declared on multiple configurations.

That is why the demo intentionally has:

```kotlin
implementation(platform(libs.spring.boot.bom))
testImplementation(platform(libs.spring.boot.bom))
```

When adding a plugin that creates a separate `integrationTestRuntimeClasspath`, do not assume it inherits the BOM from `testImplementation`. Check configuration inheritance and add the platform where needed.

### 12.1. Annotation Processors Do Not Necessarily Use the Main BOM

For instance, if using Lombok or MapStruct processors, `annotationProcessor` has its own dependency graph. The Spring Boot BOM may or may not manage a given coordinate. Check official managed coordinates and explicit `annotationProcessor` configuration.

Do not declare a processor as `implementation` just to "pass the BOM to it"; that breaks dependency scoping. Use a constraint/platform on the processor configuration if needed.

## 13. `platform`, `enforcedPlatform`, Constraints, and `force`

Four tools with distinct meanings:

### 13.1. `platform` — Default Choice

```kotlin
dependencies {
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:3.5.16")
    )
    implementation("org.springframework.boot:spring-boot-starter-web")
}
```

The BOM contributes dependency constraints and participates in Gradle resolution. Versions recommended/required by the BOM can still be upgraded if the graph contains a stronger version. That is why you should check `dependencyInsight` whenever an unexpected version differs from the BOM.

### 13.2. `enforcedPlatform` — Strong Enforcement, Use Deliberately

```kotlin
dependencies {
    implementation(
        enforcedPlatform(
            "org.springframework.boot:spring-boot-dependencies:3.5.16"
        )
    )
}
```

This is an **API illustration snippet**, not a recommendation to replace the native platform in the demo. `enforcedPlatform` applies forced constraints; it can force versions onto downstream consumers and conflict with other constraints. Gradle docs warn against exporting enforced platforms from libraries.

**Do not use `enforcedPlatform` just to make a dependency tree report look "aligned with the BOM"** without compatibility evidence.

### 13.3. Dependency Constraints — Reasoned Exceptions

When a transitive library must be upgraded to patch a CVE or bug, use Gradle constraints with `because(...)` and explicit version rules:

```kotlin
dependencies {
    constraints {
        implementation("com.fasterxml.jackson.core:jackson-databind") {
            version {
                strictly("2.21.4")
            }
            because("Example: demonstrate an explicitly reviewed constraint")
        }
    }
}
```

**Snippet note:** `2.21.4` was an example value from Boot 3.5.16's managed coordinates at the time of writing; using the same version as the BOM primarily illustrates syntax and **is not a CVE patch**. When a security fix has a different version, verify Jackson family compatibility, tests, and release notes, then substitute the exact approved version number.

`strictly` can produce a resolution failure rather than silently upgrading, which is a strength when strictness is required. However, pinning one artifact in a family can skew related artifacts; prefer **upgrading the Spring Boot patch release** when that release already manages the patch.

### 13.4. `resolutionStrategy.force` or `eachDependency`

Gradle provides resolution strategies:

```kotlin
configurations.configureEach {
    resolutionStrategy.eachDependency {
        if (requested.group == "org.example.specific") {
            // useVersion(...) only with an approved version.
        }
    }
}
```

This snippet shows the **API concept**, not a working rule because the hypothetical group is not in the demo. `force` and `eachDependency` can override normal constraints in ways that are hard to trace; avoid turning them into a "universal conflict fixer". Prefer BOM/platform/constraints with clear rationale, tests, and `dependencyInsight` inspection.

### 13.5. Excluding Transitive Dependencies?

`exclude` can block a module along one dependency path, but if another module still requires it or runtime code needs it, the application can break. Verify:

- Which artifact pulls in the dependency?
- Are there other transitive paths?
- Is the exclusion still valid after a Boot upgrade?
- Could a runtime class go missing because of the exclusion?
- Is there a cleaner starter/module choice instead of excluding?

Do not arbitrarily exclude Jackson/logging/servlet modules just to shrink JAR size.

## 14. How Is a Dependency Version Chosen During Conflicts?

Suppose a versionless Spring Boot starter pulls `library-x:1.0` and a newly added dependency requires `library-x:2.0`. Gradle can select 2.0 via conflict resolution and version constraints even though the BOM suggests 1.0.

```text
app runtimeClasspath
  |
  +-- Boot BOM constraint: lib-x >= 1.0
  +-- starter-A -> lib-x:1.0
  +-- library-B -> lib-x:2.0
                 |
                 v
           resolved lib-x:2.0
```

**The diagram illustrates generic Gradle resolution**, not a specific artifact/version in Boot 3.5.16.

Investigation steps:

1. Identify the runtime/compile error and the **suspected module**.
2. Run `dependencies --configuration runtimeClasspath`.
3. Run `dependencyInsight --dependency lib-x --configuration runtimeClasspath`.
4. Read **requested vs selected**, conflict/reason/constraints.
5. Check whether the module belongs to the Boot BOM.
6. Check which direct declaration/catalog constraint or transitive dependency requests the higher version.
7. Read the Boot support matrix and upstream release notes.
8. Change one variable: upgrade the Boot patch, swap the dependency, or apply an approved constraint.
9. Run tests/integration tests/`bootJar`.
10. Remove old workarounds once an upgrade resolves the issue.

**Do not assume a selected version is correct just because Gradle resolves without errors.** Gradle knows how to run version conflict algorithms; it cannot guarantee every combination of third-party libraries behaves properly together at runtime.

## 15. Spring Boot Starters, Dependencies, and BOMs Are Not the Same

| Component | Role | Example |
| --- | --- | --- |
| `spring-boot-starter-web` | Dependency bundle for Spring MVC apps on Boot 3.5 | `implementation("...:spring-boot-starter-web")` |
| `spring-boot-starter-validation` | Validation stack | `implementation("...:spring-boot-starter-validation")` |
| `spring-boot-starter-test` | JUnit/Spring Test stack | `testImplementation("...:spring-boot-starter-test")` |
| `spring-boot-dependencies` | Managed version constraint set | `implementation(platform("..."))` |
| `org.springframework.boot` Gradle plugin | Build tasks and executable packaging | `plugins { id(...) version ... }` |

**A starter does not mean "a single JAR".** It is usually a POM/module with a transitive graph. The BOM does not pull starters into the app by itself; it only manages versions when dependencies participate in the graph.

A common mistake:

```kotlin
// Only imports the BOM, with no web implementation:
dependencies {
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:3.5.16")
    )
}
```

That **does not add Spring MVC/Tomcat**. To get web functionality, you must declare `spring-boot-starter-web` or the specific modules you actually need.

## 16. Spring Cloud BOM: Adding a Targeted Release Train

Projects integrating Spring Cloud may need to **add the Spring Cloud BOM** because many Cloud dependencies are not in the Spring Boot BOM or require versions managed per release train.

Conceptual pattern:

```kotlin
dependencies {
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:3.5.16")
    )

    // Add a Spring Cloud BOM ONLY after selecting the release train
    // compatible with the exact Spring Boot version.
    // implementation(platform("org.springframework.cloud:spring-cloud-dependencies:<approved-version>"))
}
```

The commented line uses placeholder syntax to **show placement**, not a command to run in the demo. To add it for real, consult [Spring Cloud compatibility release trains](https://spring.io/projects/spring-cloud) and fill in a verified release. Do not guess a Cloud version solely from Boot `major.minor`, and never use literal `latest` or `+` in production.

### 16.1. If Two BOMs Both Manage an Artifact

- Gradle can receive constraints from both.
- The chosen version depends on combining constraints/requirements.
- You cannot assume "the BOM declared later always wins" as a universal rule under Gradle native platform syntax.
- If strict conflicts arise, resolution can fail.
- Inspect `dependencyInsight` on the target configuration and check Spring Boot/Spring Cloud compatibility.
- Do not force everything with `enforcedPlatform` to paper over a mismatched release train.

**Configuring Spring Cloud must be a compatibility decision**, not adding a BOM merely because the project has "cloud" in its name.

## 17. When a Library Is Not in the Boot BOM

If Gradle reports:

```text
Could not find org.example:some-library:.
```

or a missing-version error when declaring a versionless module, that library may **not be managed by the BOM** or the platform may not be applied to the right configuration.

For an artifact **not managed by Boot**, put its version in the catalog:

```toml
[versions]
third-party-api = "1.2.3"

[libraries]
third-party-api = { module = "org.example:third-party-api", version.ref = "third-party-api" }
```

**These are hypothetical coordinates illustrating TOML**, not a real library or dependency to add to the demo. For a real project, replace with the artifact and version verified against repository/vendor docs. If the version is published in its own BOM, prefer importing that BOM.

### 17.1. Another Versionless Error

Even when an artifact is in the Boot BOM, a versionless declaration can fail if you imported the BOM only on `implementation` while the dependency sits in a **detached configuration** or `annotationProcessor` that does not inherit the BOM constraint. Inspect the configuration graph before hastily pinning a version.

## 18. Dependency Locking, Verification, and Reproducibility

The Spring Boot BOM aligns a **set of versions**, but does not lock every resolved dependency graph over time. Gradle offers mechanisms:

### 18.1. Dependency Locking

Gradle dependency locking can be enabled on managed configurations:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Then generate lock state via an invocation resolving the relevant configurations, for example:

```bash
./gradlew test bootJar --write-locks
```

Store `gradle.lockfile` in VCS. Note: `--write-locks` only records dependencies in **configurations resolved** during that invocation; do not assume one command covers every detached/custom/integration-test configuration.

**When upgrading Boot/BOM:**

1. Intentionally update the Boot/BOM version.
2. Run tasks resolving the configurations to update with `--write-locks`.
3. Review the lockfile diff to see which packages actually changed.
4. Run tests and dependency diagnostics.
5. Commit the lockfile alongside the dependency version changes.

Locking makes selected versions reproducible, but **does not verify that downloaded artifact bytes are trustworthy**; that is dependency verification.

### 18.2. Dependency Verification

Gradle supports checksum/signature verification via:

```text
gradle/verification-metadata.xml
```

A bootstrap command can be:

```bash
./gradlew --write-verification-metadata sha256
```

However, bootstrapping from current repository state carries **trust on first use**. Do not auto-approve every checksum; check official sources, artifact metadata, and publishers, then review diffs. Changing the Spring Boot BOM can change many transitive artifacts, requiring verification metadata updates and auditing alongside lockfiles.

### 18.3. Do Not Use Dynamic Versions in Releases

Avoid:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-web:3.+")
implementation("org.example:helper:latest.release")
```

These anti-patterns tie versions to repository metadata and time. For Spring Boot-managed artifacts, **omit versions** when the BOM manages them; for libraries outside the BOM, pin releases/constraints and use locking where appropriate.

### 18.4. Do Not "Fix" Verification Mismatches by Turning Off Security

If a checksum fails after an upgrade, it could be a legitimate new artifact, altered metadata, a bad mirror, or a supply-chain attack. Read the Gradle verification report, check the source, and update metadata only after verification. Do not set `verificationMode=off` in CI just to make the build green.

## 19. Upgrading Spring Boot 3.5 to 4.x Is Not Just Changing a Version String

Spring Boot 4.1.x has separate documentation with many changes to module/starter names and Jakarta/Spring Framework ecosystems. Boot 4.1.2 documentation publishes support for **Gradle 8.14+ and Gradle 9.x**, Java 17 and above per system requirements; project policies must verify the corresponding release.

**Do not copy Boot 3.5 code verbatim into Boot 4 and change only the version.** For instance, Spring Boot 4 introduces/prefers `spring-boot-starter-webmvc`, while `spring-boot-starter-web` is documented as deprecated in Boot 4 docs. Test slices and import packages can also change.

Upgrade checklist:

1. Read release notes/migration guide from Boot 3.5 → Boot 4.
2. Identify the minimum JDK and Gradle Wrapper required by Boot 4.
3. Inventory integrated plugins: Spring Cloud, Kotlin, Hibernate, Security, OpenAPI, Flyway, native-image.
4. Upgrade **Boot Gradle plugin and Spring Boot BOM together in the same release**, ideally via one catalog version.
5. Migrate starters/auto-configuration/test dependencies per the new major documentation.
6. Verify source compilation and imports against Spring Framework/Jakarta versions.
7. Run `dependencies`/`dependencyInsight` to confirm Jackson/Spring/JUnit versions.
8. Clean up obsolete overrides/constraints.
9. Update lockfiles and verification metadata after review.
10. Run unit/integration/contract tests and `bootJar`.
11. Run executable JAR smoke tests on supported Java runtimes.
12. Check metrics/logging/management endpoints if the app uses Actuator.
13. Verify Docker/native-image/runtime packaging compatibility.
14. Review vulnerability reports: newer dependencies do not guarantee all CVEs are resolved.
15. Release only after passing the compatibility matrix and staging environment.

**For this lesson, keep the Boot 3.5.16 demo independent so Boot 3 and Boot 4 APIs are not mixed in one project.**

## 20. Equivalent Groovy DSL at the Mechanism Level

Many Spring Boot repositories still use Groovy DSL `build.gradle`. The mechanism remains Boot plugin + native platform:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
}

group = 'com.example'
version = '0.1.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.5.16')
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation platform('org.springframework.boot:spring-boot-dependencies:3.5.16')
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

**This is a replacement `build.gradle` for the Kotlin DSL file**; do not leave both files in the same project expecting Gradle to merge them. Keep Java sources and settings as in Section 6. Groovy `implementation platform(...)` is equivalent to Kotlin `implementation(platform(...))` and does not change dependency resolution semantics.

## 21. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `Could not find ...starter-web:.` | Versionless starter declared without BOM/DM | Import `platform` on the right configuration or apply DM |
| Boot plugin version differs from BOM | Literal versions in two places | Use one catalog version or `BOM_COORDINATES` |
| `NoSuchMethodError` after upgrade | Resolved Spring/Jackson family versions out of sync | `dependencyInsight`, constraints, Boot BOM alignment |
| `ClassNotFoundException` at runtime | Missing runtime module, wrong exclude, or wrong scope | `runtimeClasspath` and `bootJar` contents |
| JUnit not discovered | Missing `useJUnitPlatform()` or missing test engine/launcher | `testRuntimeClasspath` and `Test` task |
| `@WebMvcTest` import does not exist in Boot 4 | Boot 4 changed module/test APIs | Read migration guide; do not copy Boot 3 imports |
| Maven Central reachable yet version still missing | Repository is separate from version selection; BOM missing | `platform`, config scope, alias |
| IDE shows one version, runtime sees another | Requested vs resolved, stale IDE sync | Gradle dependency report is the source of truth |
| `dependencies` shows lots of `(c)` | BOM constraints, not artifacts all being downloaded | Read subtrees and `dependencyInsight` |
| `spring-core` picks a version higher than BOM | Stronger transitive version/conflict | `dependencyInsight --dependency spring-core` |
| `enforcedPlatform` breaks public library | Forced versions leak downstream | Use `platform` or properly scoped constraints |
| DM plugin auto-import does not happen | Only Boot plugin applied, DM not applied | Check `plugins`/`apply(plugin=...)` |
| `slf4j.version` property has no effect | Using native Gradle platform | Use Gradle constraints / upgrade BOM |
| Root has BOM but subproject does not inherit it | Platform not declared on subproject config | Separate project/config scopes |
| Starter outside Boot BOM missing version | BOM does not manage every artifact | Pin separately / import matching BOM |
| Spring Cloud runtime incompatibility | Release train does not match Boot | Check Spring Cloud compatibility table |
| Gradle plugin resolution fails | Plugin Portal/settings plugin repositories/Gradle version | `plugins`, `pluginManagement.repositories` |
| Dependency resolution 401/403 | Maven mirror/auth mismatch | Repository settings, credentials |
| `bootJar` missing | Boot/Java plugin not applied or task disabled | `./gradlew tasks` and plugin setup |
| `jar` fails with `java -jar` | Plain JAR is not a Boot executable | Use `bootJar` |
| `test NO-SOURCE` | Test file outside `src/test/java` | Check `sourceSets`/packages |
| CVE scanner still flags old version | Lockfile not updated or override/constraint holds old version | Resolve runtime graph, refresh locks |
| Build passes locally, fails in CI | Different JDK/Gradle Wrapper/repo/caches | `./gradlew --version`, toolchains, flags |
| Cache shows stale dependency | Dynamic version metadata/lockfiles/repository state | Check Gradle refresh semantics; do not wipe blindly |
| `No matching Java toolchain` error | JDK 17 missing / provisioning not configured | `javaToolchains`/`JAVA_HOME`/CI |
| Upgraded Boot 3.5 → Boot 4 keeping all test imports | Breaking major changes | Migration guide and Boot 4 test starters |
| Locking fails after bumping BOM | Old lockfile injects strict versions | Regenerate/review `--write-locks` |
| Verification checksum fails | New/changed artifact or mirror issue | Validate artifact before updating metadata |
| A dependency shows two versions in tree | Multiple paths/requests | `dependencyInsight` per configuration |
| Downgrading via `force` crashes app at runtime | Constraint does not ensure binary compatibility | Remove `force`, upgrade Boot / test full graph |
| `dependencyManagement` DSL missing | Using native platform without Spring DM plugin | Use Gradle `dependencies`/`dependencyInsight` |

### 21.1. Short Runbook When a Spring Boot Upgrade Turns Red

1. Record exact Gradle Wrapper/JDK and Boot plugin/BOM versions.
2. Check `settings.gradle.kts`, repositories, and plugin management.
3. Determine whether the error occurs during **plugin resolution**, **dependency resolution**, compilation, or runtime.
4. Run `./gradlew dependencies --configuration runtimeClasspath`.
5. Run `./gradlew dependencyInsight --dependency <module> --configuration runtimeClasspath` on the actual artifact.
6. Compare the selected version with official managed dependency coordinates.
7. Check all `force`/excludes/strict constraints and other imported BOMs.
8. Check scope: `compileClasspath` vs `runtimeClasspath` vs `testRuntimeClasspath`.
9. Verify all modules use the BOM from the same release.
10. Change one factor and run `test bootJar`.
11. Rerun without cache when isolating a cache-specific issue.
12. For security fixes, update locks/checksums with review.
13. Never drop quality gates or exclude critical libraries just to "turn green".
14. Add a regression test if the bug can recur.

## 22. Self-Guided Exercises

### Exercise 1 — Remove `platform` to Understand the BOM

In a **sandbox copy** of the demo, temporarily remove both `platform(...)` declarations while keeping versionless starters. Run `./gradlew dependencies --configuration runtimeClasspath` and observe the resolution failure (depending on dependency state). Restore `platform` and rerun.

**Goal:** understand that the Boot plugin does not supply all managed versions unless you apply a dependency management mechanism.

### Exercise 2 — Compare Two Strategies

Create two copies of the demo: A uses `platform`; B applies `io.spring.dependency-management`. Run `dependencies`, `dependencyInsight`, and `test`. Note similarities/differences; do not run both mechanisms in the same experiment.

### Exercise 3 — Find the Real Jackson Version

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

Record **requested/selected/reason** and compare against Boot 3.5.16 managed coordinates. Do not guess versions from memory.

### Exercise 4 — Add a Version Catalog

Move plugin/BOM/starters into `libs.versions.toml`. Edit only the single `spring-boot` version entry; verify plugin/BOM alignment via the dependency graph after upgrading. Do not change production versions without reading release notes.

### Exercise 5 — Multi-Project Scopes

Create `:app`/`:core`, placing the BOM in each project that needs it. In one test run, omit `platform` from `:core` while still declaring a versionless Spring dependency. Observe which configuration fails and why a root/app BOM does not automatically "cover" every module.

### Exercise 6 — Add a Third-Party Library

Pick an artifact **genuinely not managed by the Boot BOM** (check official managed coordinates first). Pin its version via the version catalog and run `dependencyInsight`. Distinguish managed vs unmanaged dependencies.

### Exercise 7 — Constraint with a Reason

In a sandbox, add an explicit constraint for a selected artifact using `because(...)`. Observe `dependencyInsight` reporting the selection reason. Remove the constraint and confirm it returns to Boot-managed behavior.

### Exercise 8 — Test Lockfiles

Enable `dependencyLocking`, run `./gradlew test bootJar --write-locks`, test committing in a branch, and inspect the diff after bumping a Boot patch version. Do not hand-edit lockfiles when the tool can regenerate them.

### Exercise 9 — Identify Boot Major Upgrade Errors

In a separate branch, prepare to switch to Boot 4.x. Look up the starter list/test imports/deprecations. Do not keep Boot 3.5 `@WebMvcTest` imports when the Boot 4 API moved; list migration tasks before changing the version.

### Exercise 10 — Runtime Smoke Test

Run `bootJar`, `java -jar`, call `GET /hello`, and verify the exact response. If Gradle `test` passes while the JAR fails to run, investigate packaging/`runtimeClasspath` problems rather than only looking at the test report.

## 23. Self-Check Questions

1. **What does a BOM do?** Supplies a set of managed dependency versions/constraints for artifacts in the graph.
2. **Does the BOM automatically add `starter-web`?** No; you still need the `implementation` declaration.
3. **Are the Spring Boot Gradle Plugin and BOM the same thing?** No; the plugin handles build integration, the BOM handles version management.
4. **Does applying only the Boot plugin automatically manage all dependencies?** Never assume so; you need the DM plugin or native BOM.
5. **How does `platform` differ from `enforcedPlatform`?** Native constraints/recommendations vs strict enforcement.
6. **Does a version catalog enforce resolved versions?** No; it declares coordinates/requested versions.
7. **Want plugin and BOM to share one Boot version in the catalog?** Use one `version.ref` for both plugin and BOM aliases.
8. **Does a BOM on `implementation` automatically apply to every detached configuration?** No.
9. **What does `testImplementation(platform(...))` achieve?** Makes Boot version management explicit in the test graph.
10. **Which command views the runtime dependency tree?** `dependencies --configuration runtimeClasspath`.
11. **Which command explains the selected Jackson version?** `dependencyInsight --dependency jackson-databind --configuration runtimeClasspath`.
12. **How does `buildEnvironment` differ from `dependencies`?** It is primarily for the buildscript classpath.
13. **When Gradle picks a higher version than the BOM, is the BOM broken?** Not necessarily; normal conflict resolution can choose higher versions.
14. **Why not force all versions back to the BOM?** It can cause downstream conflicts and mask compatibility issues.
15. **Can you use the DM plugin to override a version via a BOM property?** Yes, using properties published by the Boot BOM.
16. **Can you do the same when using only `platform`?** No; use Gradle-native mechanisms.
17. **What does `SpringBootPlugin.BOM_COORDINATES` help with?** References the BOM version matching the Boot plugin.
18. **Should a public library export Boot's `enforcedPlatform` to consumers?** Usually not without an explicit contract.
19. **What if an artifact is not in the BOM?** Declare its own version or an appropriate BOM/constraint.
20. **Can any Spring Cloud BOM be paired arbitrarily with Boot?** No; check release train compatibility.
21. **Does dependency locking replace checksum verification?** No; locking pins selected versions, verification checks artifact integrity.
22. **Does `--write-locks` automatically resolve every configuration in every project?** Only configurations resolved in the matching invocation/tasks.
23. **Why not use `3.+` versions in releases?** Not reproducible over time.
24. **For Boot 3.5 → Boot 4, is changing only the plugin version enough?** No; migration affects modules/starters/test imports and compatibility.
25. **Is a green build enough to prove dependencies are right?** No; inspect the dependency graph, tests, runtime smoke checks, and security reviews where applicable.

## 24. Checklist Before Merging Dependency Changes

- [ ] Spring Boot Plugin and BOM use matching versions.
- [ ] Only one dependency management strategy is intentionally used.
- [ ] Boot-managed starters do not repeat hardcoded versions.
- [ ] Version catalog has a single source for the Spring Boot version when using catalogs.
- [ ] Platform is applied to the right main/test/custom configurations.
- [ ] Every library outside the BOM has an explicit version/constraint.
- [ ] Requested vs selected versions were checked with `dependencyInsight`.
- [ ] No unexplained `force`/`enforcedPlatform` remains.
- [ ] No `exclude` drops required runtime classes.
- [ ] Multi-project libraries have properly scoped public API/constraints.
- [ ] Spring Cloud BOM is compatible with the Boot release.
- [ ] Gradle Wrapper and Java toolchain meet Boot plugin requirements.
- [ ] Appropriate unit/web-layer/integration tests exist.
- [ ] `bootJar`/`java -jar` runs on supported runtimes.
- [ ] Major Boot changes had migration notes reviewed.
- [ ] Lockfiles are regenerated and reviewed if locking is enabled.
- [ ] Verification metadata is updated only after verifying sources.
- [ ] No dynamic versions/SNAPSHOTs in releases without explicit policy.
- [ ] Repositories/mirrors/credentials match the environment.
- [ ] Tests/verification were not disabled just to bypass resolution errors.
- [ ] Dependency vulnerability reports were evaluated.
- [ ] Changelog/PR documents reasons for any version overrides.
- [ ] CI enforces the Gradle/JDK/runtime smoke contract.
- [ ] Build reproducibility and output artifacts are verified.
- [ ] A rollback plan exists if upgrading a dependency family breaks behavior.

## 25. Key Takeaways

- **The Spring Boot BOM manages versions for a set of dependencies tested together by Spring Boot**.
- **Plugin version, BOM version, and resolved version are three distinct concepts**.
- **The Boot plugin alone does not replace importing the BOM**; use `platform` or `io.spring.dependency-management`.
- **Gradle native `platform(...)` is the standard, easily scoped, and generally lighter mechanism**; the DM plugin offers property-based overrides.
- **A version catalog centralizes aliases/versions but does not force Gradle's version selection**; BOM/platform/constraints participate in resolution.
- **Declare the BOM on the right configurations**: main, test, annotation processor, and integration test scopes can differ.
- **Read `dependencies` and `dependencyInsight` instead of guessing transitive versions**.
- **Do not abuse `enforcedPlatform`, `strictly`, `force`, or excludes** without compatibility evidence.
- **Applications and reusable libraries do not share the same authority to impose BOMs on consumers**.
- **Spring Boot major upgrades must include starter/test/Gradle/JDK compatibility reviews**.
- **Lockfiles and checksum verification add reproducibility and security**, not a replacement for BOMs.
- **Get the build right first; only optimize or override managed versions with rationale, tests, and CI evidence**.

## Official Documentation

- [Spring Boot 3.5 — Gradle Plugin](https://docs.spring.io/spring-boot/3.5/gradle-plugin/): plugin requirements, Boot Gradle integration.
- [Spring Boot 3.5 — Getting Started with Gradle](https://docs.spring.io/spring-boot/3.5/gradle-plugin/getting-started.html): applying the Boot plugin and dependency management.
- [Spring Boot — Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html): Spring Dependency Management plugin vs Gradle native BOM, `BOM_COORDINATES`, overrides.
- [Spring Boot 3.5 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html): artifacts and versions actually managed by the BOM.
- [Spring Boot 3.5 — Managed Dependency Properties](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/properties.html): BOM property names for the DM plugin.
- [Spring Boot 4.1 — Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html): curated BOM, starters, and changes in Boot 4.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Java/Gradle requirements for Boot 4, check per release.
- [Gradle — Platforms and BOM Import](https://docs.gradle.org/current/userguide/platforms.html): `platform`/`enforcedPlatform` semantics.
- [Gradle — Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html): catalog aliases vs resolved dependency graph.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): TOML aliases, versions/plugins/libraries, accessors.
- [Gradle — Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): version requirements, `strictly`, `because`.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`/`dependencyInsight` and selection reasons.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): `gradle.lockfile` and `--write-locks`.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): SHA checksums, trust-on-first-use, and verification metadata.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` scopes for published libraries.
- [Spring Cloud — Supported Release Trains](https://spring.io/projects/spring-cloud): choosing a Cloud BOM compatible with Spring Boot.