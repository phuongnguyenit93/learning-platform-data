# BOMs, Version Alignment, and Detecting Incompatible Library Combinations in Gradle

## 1. Lesson Objectives

In a Java project, an application can pull in hundreds of **direct and transitive dependencies**. For instance, you might declare `jackson-databind`, a web framework might bring along `jackson-core`, while another library requests `jackson-annotations` at a different version. The project might still compile, yet fail at runtime with `NoSuchMethodError`, `NoClassDefFoundError`, or erratic data handling errors.

**BOM (Bill of Materials)** and **dependency version alignment** help manage a family of version-related modules, while tools like **dependency graph / dependencyInsight / constraints / capabilities / tests** help detect and resolve unsuitable dependency combinations.

After this lesson, you should be able to:

1. Distinguish **dependency declaration**, **resolved version**, **transitive dependency**, **platform**, **Maven BOM**, **version catalog**, and **dependency constraint**.
2. Import a BOM via Gradle Kotlin DSL/Groovy DSL `platform(...)` and declare dependencies without individual versions.
3. Understand the boundary between `platform(...)` (constraints) and `enforcedPlatform(...)` (strong enforcement), especially when publishing libraries.
4. Create a **Java Platform project** using the `java-platform` plugin and share constraints across modules.
5. Align modules from the same release train using a published BOM or a **virtual platform** when no BOM exists.
6. Read notations `->`, `(c)`, and `(*)` in `dependencies` output and use `dependencyInsight` to trace why Gradle chose a version.
7. Use `strictly`, `prefer`, `reject`, `because`, and `failOnVersionConflict()` warnings for their proper purposes.
8. Distinguish **version conflict**, **capability conflict**, **metadata incompatibility**, and **binary/runtime incompatibility**.
9. Combine dependency locking, verification, CI, and regression tests to avoid bugs surfacing only after deployment.
10. Avoid casually using `force`, exclusions, or `enforcedPlatform` to mask mismatches between libraries.

This lesson belongs to Gradle's **Dependency Resolution** group. Examples prioritize **Gradle Kotlin DSL** (`build.gradle.kts`) on Gradle 8.x/9.x and Java 17; library versions shown are known illustrative releases, not recommendations to use those exact versions in every project.

## 2. Understanding How Gradle Resolves Dependencies

First distinguish **requested version** from **selected version**.

Suppose the graph has:

~~~text
application
  |
  +-- library-A:1.0 ----> common-lib:1.4
  |
  +-- library-B:2.0 ----> common-lib:1.8
  |
  +-- common-lib:1.5 (declared directly)
~~~

Gradle handles conflicts for the **same module** (identical `group:name`) per resolvable configuration. With ordinary version requests, it typically selects the **highest compatible version** in the graph; in the example above, that may be `1.8`.

Selecting `common-lib:1.8` **does not guarantee** `library-A:1.0` was written to be compatible with 1.8. It is strictly a dependency resolution decision based on metadata and rules, not a binary-compatibility test suite.

Key concepts:

- **Direct dependency:** declared inside `dependencies { ... }` of the project.
- **Transitive dependency:** dependency pulled in by other modules.
- **Resolvable configuration:** dependency set actually resolved by Gradle, e.g., `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`.
- **Selected component/variant:** final module version and variant chosen by Gradle based on metadata, attributes, capabilities, and resolution rules.
- **Conflict resolution:** choosing an outcome when the graph has differing requests for one module or multiple components providing the same capability.
- **Version alignment:** bringing related modules onto a compatible set of versions—sometimes requiring the **exact same version**, sometimes a BOM-verified version set.

### 2.1. Compile Classpath and Runtime Classpath Can Differ

`compileClasspath` serves compiling main code; `runtimeClasspath` also includes dependencies needed at runtime. Tests use separate configurations such as `testCompileClasspath` and `testRuntimeClasspath`.

A valid compile graph does not imply a valid runtime graph. For example, code compiling against a newer API while runtime resolves an older implementation can trigger `NoSuchMethodError`.

Therefore, when investigating runtime errors, **inspect `runtimeClasspath` first** rather than stopping at `compileClasspath`.

### 2.2. One Version per Module in a Graph Does Not Automatically Align Other Modules

If `com.example:core:2.0` and `com.example:util:1.7` have **different module names**, Gradle does not automatically infer they must share a version just because they share a group. Standard version conflict resolution only reconciles **requests for the same module**.

To align *different modules*, you need metadata/platforms/BOMs or a properly designed alignment rule.

## 3. What Is a Maven BOM?

A **BOM (Bill of Materials)** in the Maven ecosystem is usually a POM with `packaging=pom` and a `dependencyManagement` section listing modules/versions managed together.

A BOM is **not a JAR file** and does not automatically add every module listed in the BOM to your application's classpath.

Illustrative POM example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example</groupId>
  <artifactId>example-bom</artifactId>
  <version>1.2.0</version>
  <packaging>pom</packaging>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.example</groupId>
        <artifactId>example-core</artifactId>
        <version>1.2.0</version>
      </dependency>
      <dependency>
        <groupId>org.example</groupId>
        <artifactId>example-util</artifactId>
        <version>1.2.0</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
~~~

The BOM above supplies managed versions for two modules. A project depending only on `example-core` will **not automatically get `example-util`** merely because the BOM mentions it.

Gradle can import a Maven BOM as a **platform dependency**. Entries in `dependencyManagement` are then interpreted as **dependency constraints** participating in version selection.

### 3.1. Do Not Confuse a BOM with a Version Catalog

| Aspect | BOM / `platform(...)` | Version catalog / `libs.versions.toml` |
| --- | --- | --- |
| Source | Platform/BOM module (or Java Platform project) | Aliases + versions defined in TOML/Settings |
| Primary role | Participates in **resolution** via constraints on the dependency graph | Centralizes declared dependency coordinates, versions, and type-safe accessors |
| Affects transitive graph | Yes, constraints apply when the platform enters the configuration | Does not automatically apply version catalog entries to the transitive graph |
| Adds all modules automatically? | No, a BOM only places constraints unless real dependencies exist | No, aliases are only used where you declare dependencies |
| Shareable via Maven metadata? | Yes, a properly published platform | Local TOML does not automatically become a BOM for consumers |

Version catalogs and BOMs **work great together**: the catalog defines an alias for the BOM, while `platform(libs.some.bom)` brings the BOM into resolution.

### 3.2. A BOM Does Not Mean Every Module Shares the Same Version Number

A BOM might manage `junit-jupiter` at version **5.x** alongside `junit-platform` at version **1.x**. That is a **compatible version set designed together**, not identical version strings.

Similarly, some library suites have modules on separate versioning lines. Never write an algorithm “forcing every artifact in a group to the same version” if the BOM publisher **does not define** such a relationship.

## 4. `platform(...)`: How to Import a BOM in Gradle Kotlin DSL

Suppose a Java project needs JUnit 5 for unit tests.

**settings.gradle.kts**

~~~kotlin
rootProject.name = "bom-junit-demo"
~~~

**build.gradle.kts**

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    // Only bring the BOM into the graph of appropriate test configurations.
    testImplementation(platform("org.junit:junit-bom:5.10.2"))

    // Omit versions on modules managed by the BOM.
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Key points:

1. `platform("org.junit:junit-bom:5.10.2")` tells Gradle to consume the BOM as a platform.
2. The BOM provides constraints on related JUnit versions; `junit-jupiter` and `junit-platform-launcher` can be declared **without versions**.
3. `testImplementation` feeds into the appropriate test classpaths; `testRuntimeOnly` serves test runtime.
4. `useJUnitPlatform()` instructs Gradle Test to execute on JUnit Platform.
5. `repositories { mavenCentral() }` or an approved mirror is required to fetch the BOM and actual dependencies.

**No separate BOM-management plugin is needed** to use `platform(...)`: this is native Gradle functionality.

### 4.1. Why Put the Platform in testImplementation?

If you use JUnit only for tests, the BOM and its modules should stay in the test scope instead of leaking into the production classpath. To manage production libraries, put the platform in `implementation` or `api` depending on the library's nature.

Jackson example (additional snippet when a project needs JSON):

~~~kotlin
dependencies {
    implementation(
        platform("com.fasterxml.jackson:jackson-bom:2.17.2")
    )

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.core:jackson-core")
    implementation("com.fasterxml.jackson.core:jackson-annotations")
}
~~~

This is a **dependency declaration sample**, not a standalone `build.gradle.kts`; it requires the Java plugin and repositories. If another dependency introduces a higher Jackson version, a regular BOM may not hold modules back to the older version as you might assume—see `platform` vs. `enforcedPlatform` and version alignment below.

### 4.2. Checking That the BOM Actually Participates in Resolution

On macOS/Linux:

~~~bash
./gradlew dependencies \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration testRuntimeClasspath --console=plain
~~~

You will see a graph including `org.junit:junit-bom:5.10.2`, the JUnit modules, and `(c)` markers for **constraints** in the relevant places. Exact structure/indentation/output varies across Gradle versions, so do not compare verbatim against a screenshot from another version's docs.

`platform()` has no effect if you just paste the BOM coordinates into `implementation("org.junit:junit-bom:5.10.2")` like an ordinary JAR; Gradle needs to know you want the **platform variant**, not a regular runtime artifact.

## 5. Complete Java 17 Example: Using the JUnit BOM and Running Tests

To verify Section 4 hands-on, add two Java files to the `bom-junit-demo` project.

Structure:

~~~text
bom-junit-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/
│   ├── main/java/demo/Calculator.java
│   └── test/java/demo/CalculatorTest.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/...
~~~

**src/main/java/demo/Calculator.java**

~~~java
package demo;

public final class Calculator {
    private Calculator() {}

    public static int add(int left, int right) {
        return left + right;
    }
}
~~~

**src/test/java/demo/CalculatorTest.java**

~~~java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }
}
~~~

Run:

~~~bash
./gradlew clean test --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat clean test --console=plain
~~~

**Expected outcome:** Gradle resolves the BOM and JUnit modules, compiles the Java code, discovers 1 test `addsTwoNumbers()`, and passes. `CalculatorTest` **does not print to console itself**, so do not expect a specific stdout string; Gradle prints task status/`BUILD SUCCESSFUL` per version, while the HTML report normally lives at:

~~~text
build/reports/tests/test/index.html
~~~

Command to inspect the selected version directly:

~~~bash
./gradlew dependencyInsight \
  --dependency org.junit.jupiter:junit-jupiter-api \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

From the output you can verify the **selected module/version** and the paths leading to it. Passing JUnit tests proves tests executed on the current graph, yet it **does not prove all production libraries across the entire application are compatible**.

### 5.1. No Need for Both `junit-jupiter` and `junit-jupiter-api`

`org.junit.jupiter:junit-jupiter` is the standard aggregator dependency bringing in the API and related engine. If you declare `junit-jupiter-api` and `junit-jupiter-engine` separately, make sure the engine is on the test runtime classpath. Do not accidentally declare both the aggregator and sub-modules repeatedly just to “fix” version issues; inspect the graph before adding dependencies.

### 5.2. Checking JUnit Platform Launcher

In modern Gradle 8/9, explicitly declaring `testRuntimeOnly("org.junit.platform:junit-platform-launcher")` avoids relying on Gradle inferring the launcher version implicitly. The BOM manages the launcher version compatible with the JUnit line. If an IDE, Gradle Test runner, or custom plugin requests a different launcher, analyze `testRuntimeClasspath` instead of randomly changing versions.

## 6. How Do `platform` and `enforcedPlatform` Differ?

This distinction has major consequences.

| Import Form | Meaning | Typical Consequence |
| --- | --- | --- |
| `platform("g:bom:v")` | BOM versions become **constraints/recommendations**; still subject to dependency resolution | Another dependency can request a higher version and be selected |
| `enforcedPlatform("g:bom:v")` | Enforces BOM versions more strongly, effectively making constraints strict/enforced | Versions outside the BOM are blocked or can cause resolution failure |
| `constraints { ... }` | Per-module constraints | Can target only the specific modules needing adjustment |
| `strictly("...")` on a module | Restricts accepted versions of one module | Incompatible constraints can fail resolution |

Regular Platform example:

~~~kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:2.17.2"))
    implementation("com.fasterxml.jackson.core:jackson-databind")

    // Another dependency may request a newer Jackson.
    // Check dependencyInsight for the actual version.
}
~~~

`platform` **does not permanently nail every module** to the version listed in the BOM. If the graph has a valid higher version request, Gradle can upgrade the version.

Stronger constraint example:

~~~kotlin
dependencies {
    implementation(
        enforcedPlatform("com.fasterxml.jackson:jackson-bom:2.17.2")
    )
    implementation("com.fasterxml.jackson.core:jackson-databind")
}
~~~

This snippet illustrates **the difference in mechanism**, not a default recommendation. It can conflict with libraries requiring newer APIs, or force an application onto an unsuitable combination.

### 6.1. Why Avoid enforcedPlatform in Published Libraries?

When you publish a library depending on an **enforced platform**, the strong constraints can **propagate to consumers**, forcing versions of dependencies consumers also use. That makes it difficult for projects consuming your library to upgrade or causes resolution failures.

Typically:

- For an **application** needing strict control over a tested stack, `enforcedPlatform` can be considered after assessing impact.
- For a **shared library**, prefer `platform`, well-justified constraints, or `strictly` over a **compatible range** on modules that truly require bounds.
- When a new BOM arrives, prefer **upgrading the BOM and re-testing the stack** instead of maintaining conflicting `strictly` rules.

### 6.2. `enforcedPlatform` Is Not a Cure for Runtime Errors

If library A requires API B >= 2.0 while a BOM forces B = 1.5, the build might resolve yet crash at runtime. **A forced version does not prove API compatibility.**

To fix the root cause, inspect each component's requirements, upgrade related libraries, check release notes, and run integration tests against the actual resolved graph.

## 7. Version Alignment: Multiple Modules Must Stay Consistent

**Version conflict** resolution only handles requests for the *same module*. **Version alignment** coordinates a set of *different modules* that must stay compatible together.

Jackson group example:

~~~text
jackson-databind
jackson-core
jackson-annotations
~~~

A web library might pull in a newer `jackson-core`, while an older dependency brings an older `jackson-annotations`. Gradle does not automatically know which version tuples are compatible if metadata lacks cross-module relationships.

Options in order of preference:

1. **Vendor's official BOM** if available.
2. **Organization's Gradle platform** when managing custom module sets.
3. **Virtual platform** via a component metadata rule if modules share a release train yet the publisher lacks a suitable BOM/metadata.
4. Constraints/rich versions for one or two individual modules.
5. Strong resolution rules/force only when genuinely necessary, with rationale and test proof.

### 7.1. Importing the Jackson BOM

~~~kotlin
dependencies {
    implementation(
        platform("com.fasterxml.jackson:jackson-bom:2.17.2")
    )
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.core:jackson-annotations")
    implementation("com.fasterxml.jackson.core:jackson-core")
}
~~~

When all three modules have BOM-managed versions, Gradle has constraint info to pick a coordinated set. Still, a **regular BOM participates in resolution alongside other transitive requests**; never conclude the final graph matches the POM 100% purely from declarations.

### 7.2. When Modules Do Not Share Identical Version Numbers

Not every BOM assigns the same version string to every artifact. JUnit 5 is an example: JUnit Jupiter and JUnit Platform have separate versioning schemes coordinated by the BOM. Alignment should follow **vendor-verified compatible sets**, not mechanically forcing every module to one number.

### 7.3. When Is a Virtual Platform Needed?

If a set of modules sharing a release train **lacks an official BOM** or complete alignment metadata, Gradle lets you add a **component metadata rule** assigning those modules to the **same virtual platform**.

An example from Gradle's mechanism, to use only once you verify the modules are genuinely versioned together:

~~~kotlin
import org.gradle.api.artifacts.ComponentMetadataContext
import org.gradle.api.artifacts.ComponentMetadataRule

abstract class JacksonAlignmentRule : ComponentMetadataRule {
    override fun execute(context: ComponentMetadataContext) {
        context.details.run {
            if (id.group.startsWith("com.fasterxml.jackson")) {
                belongsTo(
                    "com.fasterxml.jackson:jackson-virtual-platform:${id.version}"
                )
            }
        }
    }
}

dependencies {
    components.all<JacksonAlignmentRule>()

    implementation("com.fasterxml.jackson.core:jackson-databind:2.8.9")
    implementation("io.vertx:vertx-core:3.5.3")
}
~~~

This is an **advanced example illustrating a `build.gradle.kts` with the Java plugin and repositories**; place the class and block in the appropriate script. The virtual platform uses a virtual coordinate to group related Jackson modules into an alignment set. Gradle can then align them to the same release version when transitive conflicts occur.

**Warning:** the `startsWith("com.fasterxml.jackson")` rule is a technical example from Gradle documentation that can be overly broad for current library suites or versions. Do not copy that condition straight into production without verifying which modules are actually versioned together. If the publisher provides a BOM, **prefer the BOM**, as it reflects exact compatibility policy.

A virtual platform **does not add JARs on its own** and does not know whether binary APIs are compatible; it only supplies version relationships for the dependency resolver.

## 8. Creating an Internal Java Platform for a Multi-Project Build

When multiple modules in an organization need unified dependency versions, you can create a dedicated subproject managing constraints with the `java-platform` plugin.

Structure:

~~~text
multi-project-platform/
├── settings.gradle.kts
├── platform/
│   └── build.gradle.kts
├── app/
│   └── build.gradle.kts
├── gradlew
├── gradlew.bat
└── gradle/wrapper/...
~~~

**settings.gradle.kts**

~~~kotlin
rootProject.name = "multi-project-platform"
include(":platform", ":app")
~~~

**platform/build.gradle.kts**

~~~kotlin
plugins {
    `java-platform`
}

dependencies {
    constraints {
        // Versions selected and tested by the team.
        api("org.apache.commons:commons-lang3:3.14.0")
        api("com.google.guava:guava:33.3.1-jre")
        api("org.slf4j:slf4j-api:2.0.16")
    }
}
~~~

**app/build.gradle.kts**

~~~kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform(project(":platform")))

    // Versions come from the internal platform.
    implementation("org.apache.commons:commons-lang3")
    implementation("com.google.guava:guava")
}
~~~

Run:

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:dependencies --configuration runtimeClasspath --console=plain
~~~

If repositories are reachable, Gradle brings constraints from `:platform` into `:app`'s graph. The internal `platform` **does not download `slf4j-api` on its own** when app has no direct or transitive dependency needing it; constraints apply only when a module is requested.

**Note:** the example above uses libraries from **unrelated projects**, so `java-platform` simply manages each module's individual version. It **does not** assert that the three dependencies share a single version number or release train. When an organization owns a suite that must share a release version, declare constraints/metadata reflecting that relationship.

### 8.1. Why Is a Platform Project Not a java-library?

`java-platform` exists to expose constraints/BOMs, not to compile Java sources into an ordinary JAR. Trying to apply both `java-platform` and `java` to the same project does not fit the model and Gradle will reject it; keep the platform in a separate project as shown.

### 8.2. `api` Constraints and Publishing

`api(...)` constraints in a Java Platform are consumed by consumers. When publishing the platform with `maven-publish` configured properly, it can provide Gradle Module Metadata and a Maven BOM/POM to consumers.

Do not confuse merely having a `:platform` subproject with having published it to a Maven repository. Publishing is a separate step requiring appropriate plugins, configuration, and credentials.

## 9. Importing a BOM vs. Creating Your Own BOM

| Need | Approach |
| --- | --- |
| Library has a vendor-published BOM | `implementation(platform("group:bom:version"))` |
| Application needs exact BOM enforcement within a tested scope | Consider `enforcedPlatform(...)` after verifying impact |
| Organization needs to share a constraint set across modules | `java-platform` plugin, dependency constraints, plus publishing if needed |
| Just want a single version alias in build sources | Version catalog |
| No BOM exists, modules are versioned together | Component metadata rule + virtual platform, after verifying relationship |
| One or two modules need specific compatibility bounds | Dependency constraints with rich versions |

Do not create an internal platform duplicating an entire vendor BOM **without a governance reason**. If the vendor publishes a BOM, import it directly; an internal platform only needs to add organization-specific choices/constraints.

### 9.1. Using a Version Catalog Together with a BOM

Example **gradle/libs.versions.toml**:

~~~toml
[versions]
junit = "5.10.2"

[libraries]
junit-bom = { module = "org.junit:junit-bom", version.ref = "junit" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter" }
~~~

In a `build.gradle.kts` with the Java plugin:

~~~kotlin
dependencies {
    testImplementation(platform(libs.junit.bom))
    testImplementation(libs.junit.jupiter)
}
~~~

Here `libs.junit.bom` only supplies the **BOM coordinates** from the catalog. Calling `platform(...)` is what turns the BOM into a platform dependency active during resolution. `libs.junit.jupiter` has no version of its own, so it relies on the BOM/constraints in the graph to pick a version.

## 10. Dependency Constraints and Rich Version Declarations

Sometimes a BOM does not manage a specific module, or you need to specify a safe minimum/set of versions.

### 10.1. An Ordinary Constraint

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3")

    constraints {
        implementation("org.apache.commons:commons-lang3:3.14.0") {
            because("Same version tested in the application")
        }
    }
}
~~~

The constraint helps Gradle pick a version when the module appears in the graph. Yet it is **not a hard pin in every case**: a valid higher version request elsewhere can still be chosen.

`because(...)` helps maintainers understand the **rationale** behind the constraint and can appear in dependency insight reports.

### 10.2. `strictly`, `prefer`, `reject`

A rich version requirement:

~~~kotlin
dependencies {
    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                strictly("[3.14, 4.0[")
                prefer("3.14.0")
                reject("3.15.0")
            }
            because(
                "Only accept evaluated 3.x API line; " +
                "3.15.0 rejected per example policy"
            )
        }
    }
}
~~~

This is an **illustrative syntax pattern**; rejecting a version should only follow verified bugs or real policy—do not treat `3.15.0` as actually buggy based on this example.

Meaning:

- `strictly("[3.14, 4.0[")`: accept only versions inside the specified interval, rejecting anything outside.
- `prefer("3.14.0")`: prefer that version when other requirements allow it; **not a mandatory constraint**.
- `reject("3.15.0")`: exclude that specific candidate if encountered.
- `because`: documents the policy source.

If no version satisfies all constraints simultaneously, Gradle fails resolution. That is a **signal to address**, not a reason to delete all constraints automatically.

### 10.3. Do Not Overuse Exact strictly

If a library publishes `strictly("1.0.0")` on a common dependency, it can block consumers from using version 1.1 even when API-compatible. For reusable libraries, prefer **compatible ranges** and real testing; in final applications, tighter pinning to a tested version set may be appropriate.

**Strictly** states **acceptance criteria**; use it when you have evidence, not just when wanting a “stable build.”

## 11. Detecting Conflicts with the Dependency Graph

Basic command when a project applies the Java plugin:

~~~bash
./gradlew dependencies \
  --configuration runtimeClasspath \
  --console=plain
~~~

For the test graph:

~~~bash
./gradlew dependencies \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath --console=plain
.\gradlew.bat dependencies --configuration testRuntimeClasspath --console=plain
~~~

An **illustrative** snippet showing output formatting:

~~~text
runtimeClasspath - Runtime classpath of source set 'main'.
+--- example:lib-a:1.0
|    \--- example:common:1.4 -> 1.8
+--- example:lib-b:2.0
|    \--- example:common:1.8
\--- example:common:1.5 -> 1.8
~~~

Do not assume `example:*` modules exist. This text diagram explains the notation:

- `1.4 -> 1.8`: Gradle selected version `1.8` over the request for `1.4`.
- `(c)`: node originating from a **constraint**, not a directly added JAR dependency.
- `(*)`: a subtree already printed in an earlier branch so output avoids repeating the whole tree.
- `(n)`: a dependency or configuration not resolved/not resolvable in that context; check your specific Gradle version.
- `FAILED`: failed to resolve the module/variant; find the root cause rather than looking only at arrows.

**Do not look only at the version on the first line.** A module can be pulled in along dozens of transitive paths; abbreviated `(c)`/`(*)` nodes make it easy to miss conflict sources.

### 11.1. Reading the Graph Does Not Replace Unit Tests

Even if two modules match in version, they can still be incompatible with other libraries, changed APIs, JVM versions, or runtime plugin systems. The graph is **evidence of dependency selection**, not proof that all code interacts properly.

## 12. `dependencyInsight`: Who Selected This Version and Why?

`dependencyInsight` is the first tool to reach for when you spot an unexpected dependency on the classpath.

Examples:

~~~bash
./gradlew dependencyInsight \
  --dependency jackson-core \
  --configuration runtimeClasspath \
  --console=plain
~~~

Or:

~~~bash
./gradlew dependencyInsight \
  --dependency org.junit.jupiter:junit-jupiter-api \
  --configuration testRuntimeClasspath \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat dependencyInsight --dependency jackson-core --configuration runtimeClasspath --console=plain
~~~

The report reveals:

1. Which version was **selected**.
2. Which versions were **requested**.
3. Paths **back from the module to the dependencies requesting it** (“required by” paths).
4. Reasons such as **By conflict resolution**, **By constraint**, **By ancestor**, **Forced**, **Selected by rule**, **Rejection** (depending on case).
5. Related attributes/variants if applicable.

When a BOM appears in the graph yet the actual version isn't what you expected, this report uncovers which **competing constraint** shaped the outcome.

### 12.1. A Concrete Investigation Workflow

Suppose an app throws `NoSuchMethodError` in a Jackson method:

1. Identify the class and owning module from the stack trace.
2. Run `dependencyInsight --dependency jackson-databind --configuration runtimeClasspath`.
3. Also run it for `jackson-core` and `jackson-annotations`.
4. Record the **selected** version of each module and the paths requesting them.
5. Check which BOM/platform/strict constraint/force affected selection.
6. Compare against the vendor's published release train, then upgrade the BOM or appropriate modules.
7. Re-run unit/integration tests on the **actual runtimeClasspath**.

If the bug occurs only in tests, inspect `testRuntimeClasspath` instead of `runtimeClasspath`. If a Gradle plugin fails when applied, inspect the **plugin classpath**, rather than assuming it is the application's Java classpath.

### 12.2. Build Scan / Develocity

A Build Scan can visualize dependency graphs and version selection sources interactively, though check your organization's sharing policies before creating/uploading a scan, since scans can disclose internal dependency names, repositories, or build configs.

The CLI commands `dependencies` and `dependencyInsight` are usually sufficient for an initial investigation without sending data to an external service.

## 13. Detecting and Handling Different Types of Incompatibility

Not every issue is a “version conflict.”

| Issue Type | Symptom | What Can Gradle Do? | What Else Must You Do? |
| --- | --- | --- | --- |
| Same module, multiple requested versions | Graph shows `1.0 -> 1.4` | Picks version via rules/constraints | Check APIs and run tests |
| Related modules drifted off release train | `core 2.0`, `annotations 1.8` | BOM/platform/virtual alignment | Follow vendor BOM and run tests |
| Two implementations providing the same feature | Two logging providers or alternative implementations | **Capabilities** if metadata declares them | Choose one proper provider |
| Missing class | `NoClassDefFoundError` | Graph helps pinpoint missing module/variant | Check runtime dependencies, shading, exclusions |
| Missing method | `NoSuchMethodError` | Does not verify binary compatibility automatically | Inspect compile/runtime graphs and API versions |
| Linkage error | `AbstractMethodError`, `LinkageError` | Cannot always detect via version numbers | Inspect ABI, classloaders, plugins |
| Test engine fails to load | Tests don't run or missing engine/launcher | BOM and graph help choose versions | Check JUnit Platform runtime |
| Same class in two JARs of different modules | Classpath duplicate | Cannot always catch if metadata lacks info | Check capabilities, classpath scanning, packaging |
| JPMS/module-path conflict | Duplicate module name or split package | Java module system can catch at runtime | Inspect module path and module descriptors |

**Important:** a BOM reduces the risk of mismatched combinations, yet it does not guarantee **binary, behavioral, or business-logic compatibility**. Real tests are required.

### 13.1. What Does NoSuchMethodError Indicate?

For example, when code compiles against a newer API while runtime loads an older JAR missing that method, the JVM can throw `NoSuchMethodError`. Inspect the versions/classpath **at runtime**. Avoid immediately adding a new version constraint before knowing which JAR actually loaded the class.

In plugin environments, IDEs, application servers, or the Java module system, additional classloaders may exist. Gradle's `runtimeClasspath` is vital evidence, though it does not necessarily describe every external runtime classloader.

### 13.2. NoClassDefFoundError Is Not Always a Missing Direct Dependency

This error can come from a module missing on the runtime classpath, an `exclude`d dependency, wrong classifier/variant, incompatible class, or a failure during class static initialization. Read the **root cause** in the stack trace, then cross-check the graph.

If an app throws `ClassNotFoundException` even though the module is present, inspect where the classloader looks rather than assuming a BOM is the fix.

## 14. Capability Conflicts vs. Version Conflicts

A **capability** describes a function provided by a component/variant. Two **differently named** modules can provide the same capability, such as two alternative logging implementations.

Whereas version conflicts handle `same group:name, different version`, capability conflicts happen with **different group:name, same capability**.

If two variants declaring the same capability cannot coexist, Gradle can **fail resolution** so the user chooses one implementation. That is usually far better than silently putting two providers on the classpath.

Example **pattern when metadata actually declares capabilities**:

~~~kotlin
configurations.configureEach {
    resolutionStrategy.capabilitiesResolution.withCapability(
        "com.example:logging"
    ) {
        // API illustration only. Do not blindly select highest
        // if implementations cannot be version-compared.
        selectHighestVersion()
    }
}
~~~

**Warning:** `com.example:logging` is an illustrative capability, not a universal standard name for every logging provider. `selectHighestVersion()` between two distinct implementations can produce an unintended choice. In real projects, prefer **choosing the right provider architecturally**, removing the extra provider, or calling `select(...)` per plugin/Gradle API docs.

### 14.1. What If Metadata Does Not Declare Capabilities?

Gradle **does not automatically know** whether two JARs share functionality or classes. If module metadata lacks capabilities, you may need a **component metadata rule** to declare the relationship, or place proper dependencies/exclusions in the build. Adding `failOnVersionConflict()` alone will not catch conflicts between **two modules with different group:name**.

### 14.2. SLF4J Example

In an app using SLF4J, having multiple SLF4J providers on the classpath can emit warnings or cause unexpected behavior. A BOM selecting the API version does not by itself guarantee **only one logging implementation** is present. Inspect the runtime graph, remove unwanted providers, and run an application startup smoke test.

Do not rely on module names or a BOM to claim a provider is compatible with every API version; check official documentation for that specific logging framework/version.

## 15. `failOnVersionConflict()` — Enable When Investigating, Not to Replace a BOM

Gradle allows failing resolution whenever the graph has multiple requested versions for the same module, instead of silently upgrading per normal rules.

~~~kotlin
configurations.configureEach {
    resolutionStrategy {
        failOnVersionConflict()
    }
}
~~~

This is an **optional configuration pattern** for a project's `build.gradle.kts`. When enabled, a graph Gradle previously solved by picking the higher version becomes a **build failure**.

Useful when:

- Auditing a new project to spot inconsistent module versions.
- Running a CI job diagnosing dependency drift.
- Enforcing an explicit policy that all version requests must strictly match.

However, it shouldn't always be enabled in every project: many ecosystems have **legitimately differing** transitive requests where BOMs/constraints exist specifically to reconcile them. A build with a BOM can still contain differing requested versions from transitive libraries; `failOnVersionConflict` can fail even when the resolved graph is already aligned by policy.

**Do not confuse a warning tool with proof of incompatibility.** Version conflicts can be normal things Gradle resolves; binary incompatibility can happen even with zero version conflicts.

### 15.1. Other Failure Rules

Gradle provides APIs such as:

~~~kotlin
configurations.configureEach {
    resolutionStrategy {
        failOnDynamicVersions()
        failOnChangingVersions()
    }
}
~~~

This pattern fails the build if the dependency graph uses dynamic versions (`1.+`) or changing versions (`-SNAPSHOT` and related metadata) per supported rules. Useful for improving release CI stability. It **does not directly verify API compatibility**; it checks reproducibility and version policy.

### 15.2. Avoid `resolutionStrategy.force()` as a First Resort

Strong intervention example:

~~~kotlin
configurations.configureEach {
    resolutionStrategy.force("com.example:core:1.2.0")
}
~~~

This is an **illustrative snippet** for a hypothetical module. `force` can mask the fact that another dependency requires 1.3 or higher. Before using it, find out why the graph picked that version; cleaner solutions usually exist via BOM upgrades, constraints, or fixing misdeclared dependencies.

## 16. Dependency Locking: Fixing the Selected Graph

Even with a BOM, a graph can still drift if dynamic versions, changing metadata, or repository updates occur. **Dependency locking** records resolved versions per configuration, preventing two builds from silently picking different versions unreviewed.

Pattern for a Java project:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Run on a project with dependencies and appropriate resolvable configurations:

~~~bash
./gradlew dependencies --write-locks
~~~

To target only one classpath:

~~~bash
./gradlew dependencies \
  --configuration runtimeClasspath \
  --write-locks
~~~

This generates **`gradle.lockfile`** in the project; commit this file to Git alongside build files so every environment resolves the same versions. In multi-project builds, run tasks/configurations needing resolution in each project to generate their lock state.

### 16.1. How Does a Lockfile Differ from a BOM?

- **BOM:** states version constraints/recommendations for a set of libraries.
- **Lockfile:** records the **final resolved versions** of modules in locked configurations.
- **Version catalog:** keeps coordinate/version names consistent in build scripts.
- **Dependency verification:** checks artifact integrity via hashes/signatures; does not choose versions.

These mechanisms complement one another.

### 16.2. Updating a BOM While Forgetting to Update Locks

If upgrading a BOM from X to Y changes resolved versions, stale lock state can fail resolution or keep pinning outdated versions. When upgrading intentionally:

1. Update the BOM/constraints version in build files.
2. Run resolution with `--write-locks` across the right scope.
3. Review the `gradle.lockfile` diff.
4. Run unit, integration, and smoke tests.
5. Commit the BOM change and lockfile together.

Do not hand-edit the lockfile to silence errors unless a maintainer knows the exact format and reason.

### 16.3. Cases Where Locking Alone Is Not Enough

A lockfile records module versions, yet a changing dependency artifact can alter contents under the **same version coordinate**. Thus Gradle does not recommend relying on locking to treat `-SNAPSHOT` as completely immutable bytes. Combine fixed release versions with dependency verification when high assurance is needed.

## 17. Dependency Verification and Supply-Chain Security

Version alignment addresses **version compatibility policy**; it does not prove the downloaded JAR has the exact bytes from a trusted source.

Gradle supports **dependency verification** via checksum/signature metadata. This checks **integrity**, unlike BOMs and locking.

Mental model:

~~~text
BOM/platform        -> choose desired version set
Conflict resolution -> pick module variant/version in graph
Dependency locking  -> keep resolved graph stable
Verification        -> verify downloaded artifacts/metadata
Tests               -> verify runtime interaction behavior
~~~

If an artifact in a repository is replaced while keeping the old version string, BOMs and lockfiles may miss the byte change; verification helps detect it. Conversely, a valid checksum does not prove API compatibility—tests remain essential.

For internal or public registries, apply repository filters and TLS, restrict publishing permissions, and update BOMs after testing.

## 18. Gradle Module Metadata, Maven POMs, and Compatibility

Gradle reads data from **Gradle Module Metadata (.module)** or Maven POMs. Metadata can express different kinds of information:

- Direct/transitive dependencies and version requirements.
- Dependency constraints and platforms.
- Attributes for variant selection such as API/runtime, target JVM, and capabilities.
- Constraints that Maven POMs cannot fully express.

A library publishing good metadata helps Gradle pick a more accurate graph; if a publisher only provides an old POM or incomplete metadata, Gradle may not know an incompatible version combination exists.

### 18.1. Practical Consequences

- When using a Gradle BOM with platform metadata, inspect `dependencyInsight` to see the real constraints.
- When publishing a library project to Maven consumers, consider what information is kept vs. lost in a POM compared to `.module`.
- Do not infer that a dependency works on Java 17 solely because a BOM aligned its version: variants may require a higher JVM.
- When seeing “No matching variant”, check attributes and target JVM rather than just changing the BOM.

## 19. Investigation Workflow for a Dependency-Related Runtime Error

Suppose a Java 17 app hits:

~~~text
java.lang.NoSuchMethodError: ...
~~~

An investigation workflow:

**Step 1 — Pinpoint where the error occurred.** Read the stack trace, class/method, and execution environment (local, test, app server, container). Never jump to conclusions about which library is at fault from the exception name alone.

**Step 2 — Select the matching configuration.**

- Running app: `runtimeClasspath`.
- Unit/integration tests: `testRuntimeClasspath` or the corresponding test suite configuration.
- Java annotation processor: `annotationProcessor` or `testAnnotationProcessor`.
- Gradle plugin: plugin/buildscript classpath, not the app's `runtimeClasspath`.

**Step 3 — Inspect the graph and candidates.**

~~~bash
./gradlew dependencies --configuration runtimeClasspath --console=plain
./gradlew dependencyInsight --dependency jackson-core --configuration runtimeClasspath --console=plain
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath --console=plain
~~~

**Step 4 — Check BOMs and strong constraints.** Look for `platform`, `enforcedPlatform`, `strictly`, `force`, or custom resolution rules. If the graph chose a version higher than the BOM, locate the upgrading request rather than assuming BOMs always pin.

**Step 5 — Inspect runtime packaging.** For WARs, fat JARs, Spring Boot executable archives, application servers, and containers, the runtime classloader/classpath can differ from `runtimeClasspath` output. Inspect the files actually packaged and their versions.

**Step 6 — Fix the root cause.** Prefer upgrading the BOM together with vendor modules, or adding a justified constraint to bound a problematic module. Avoid blind `exclude`s that remove needed classes.

**Step 7 — Verify.** Run `./gradlew clean test`, integration tests, an app startup smoke test, and verify the dependency graph/lockfile in CI. If the bug only happens in production, reproduce that exact environment/classpath.

## 20. Example Conflict Scenario and How to Read It

An app declares:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    // Another dependency might pull in the same module at an older version.
}
~~~

If a transitive dependency requests `commons-lang3:3.12.0`, the graph has multiple requests for the same module. Gradle may select 3.14.0 because it is the higher requested version. This is not necessarily a broken build.

**Illustrative** output snippet:

~~~text
+--- org.apache.commons:commons-lang3:3.14.0
\--- some.group:legacy-lib:1.0
     \--- org.apache.commons:commons-lang3:3.12.0 -> 3.14.0
~~~

Explanation:

1. `legacy-lib` requested 3.12.0.
2. App requested 3.14.0.
3. Gradle selected 3.14.0 for the inspected graph.
4. Tests are needed to confirm `legacy-lib` works with 3.14.0; **the `->` arrow only shows selection**, not compatibility verification.

If these dependencies also meet a competing BOM/constraint, the outcome can differ. Always read `dependencyInsight` when surprised.

## 21. Avoiding Common Pitfalls

| Mistake | Why It Is Problematic | Fix |
| --- | --- | --- |
| Assuming a BOM pulls every JAR onto the classpath | A BOM only provides constraints/version policy | Declare the modules actually needed |
| Using a BOM coordinate like a normal JAR dependency | Does not select the platform variant | Use `platform("g:bom:v")` |
| Confusing a BOM with a version catalog | Catalogs do not control transitive graphs on their own | Use `platform(libs.bom)` in dependencies |
| Thinking `platform` hard-pins every version | Regular platforms allow upgrades via the graph | Read dependencyInsight; use enforcement only with justification |
| `enforcedPlatform` in a shared published library | Strong constraints can propagate to consumers | Prefer regular platforms/constraints or compatible strict ranges |
| Forcing all modules in a group to one version number | Vendors may use multiple versioning schemes | Follow the vendor's BOM/metadata |
| Looking only at `compileClasspath` for runtime errors | Runtime graph can differ | Inspect `runtimeClasspath` and packaged artifacts |
| Reaching for `force` immediately on conflict | Can hide API requirements of other dependencies | Find the request source and fix BOM/constraints |
| Blindly `exclude`-ing unfamiliar libraries | Can make runtime classes vanish | Use dependencyInsight and verify whether the module is needed |
| Turning on `failOnVersionConflict` across all projects without review | Legitimately resolved conflicts can fail the build | Use purposefully with an understanding of BOMs/constraints |
| Judging compatibility purely by arithmetic version numbers | Major/minor does not always reflect ABI | Read compatibility matrices and run integration tests |
| Assuming every provider conflict is a version conflict | Two differently named implementations cause capability conflicts | Use capabilities and select a single provider |
| Using only lockfiles and skipping verification | Locks do not prove artifact bytes are unchanged | Use dependency verification when needed |
| Using dynamic versions in releases | Graphs can drift over time | Pin versions and/or use dependency locking |
| Updating BOM while forgetting lockfile | Stale locks conflict with the new graph | Regenerate and review lockfile |
| Using `--offline` to test a new uncached BOM | Lacks new metadata/artifacts | Resolve online from trusted repos first |
| Citing “latest version” from outdated docs | Dependency versions change over time | Verify versions against the Wrapper/vendor docs |

## 22. CI Implementation Checklist

A reliable CI build can follow this order:

1. Run with the committed **Gradle Wrapper** and the project-specified JDK/toolchain.
2. Resolve dependencies from authorized repositories (prefer HTTPS; filter internal groups).
3. Import the organization-selected BOM or platform.
4. Maintain `gradle.lockfile` if using dependency locking, and require diff review on changes.
5. Use `dependencyInsight` when spotting version drift or runtime failures.
6. Run compile/test/integration tests against the real resolved graph.
7. Include an app startup smoke test to catch API/linkage/classloading errors.
8. Inspect the packaged classpath if shipping fat JARs/WARs/containers.
9. Use dependency verification if policy requires checksums/signatures.
10. Upgrade BOMs only after reviewing release notes, security policies, and compatibility matrices.
11. Do not add `force` or `enforcedPlatform` just to push past a CI failure without analysis.
12. Store graph/CI reports per security policy if internal module names are sensitive.

### 22.1. Summary Commands

~~~bash
# View runtime graph:
./gradlew dependencies --configuration runtimeClasspath

# Trace a single module:
./gradlew dependencyInsight \
  --dependency jackson-core \
  --configuration runtimeClasspath

# View test graph:
./gradlew dependencies --configuration testRuntimeClasspath

# Run unit tests:
./gradlew clean test

# Create/update dependency locks when locking is enabled:
./gradlew dependencies --write-locks
~~~

PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency jackson-core --configuration runtimeClasspath
.\gradlew.bat dependencies --configuration testRuntimeClasspath
.\gradlew.bat clean test
.\gradlew.bat dependencies --write-locks
~~~

If a project does not apply the Java plugin, `runtimeClasspath` may not exist; select an actual configuration from `./gradlew resolvableConfigurations` or dependency reports per your Gradle Wrapper.

## 23. Self-Check Questions

**Question 1:** Does `implementation(platform("g:bom:v"))` add all libraries listed in the BOM to the classpath?

**Answer:** No. A BOM adds constraints; modules appear only when requested directly or transitively.

**Question 2:** The JUnit BOM manages both Jupiter and Platform—must all modules use the exact number `5.10.2`?

**Answer:** No. JUnit Platform has its own versioning scheme; the BOM defines compatible versions, not identical numbers across every artifact.

**Question 3:** Why can an imported regular platform still pick a version higher than the BOM?

**Answer:** Because ordinary BOM versions act as constraints/recommendations participating in Gradle conflict resolution, not enforced pins in all scenarios.

**Question 4:** When is `enforcedPlatform` worth considering?

**Answer:** When needing to enforce an entire BOM in a tested application while understanding the consequences; avoid applying it by default to libraries consumed by others.

**Question 5:** Does a version catalog containing alias `libs.jackson.bom` automatically manage runtime Jackson versions?

**Answer:** No. You must declare `platform(libs.jackson.bom)` in the appropriate configuration.

**Question 6:** How is `dependencyInsight` more useful than `dependencies`?

**Answer:** It explains **why a selected module version was chosen**, along with source requests and participating constraints.

**Question 7:** Does `failOnVersionConflict()` catch every case of binary incompatibility?

**Answer:** No. It only catches version conflicts during resolution. Binary incompatibility can exist even when every module has only one version.

**Question 8:** Two logging implementations from different modules sit on the same classpath—will version conflict resolution automatically remove one?

**Answer:** Not necessarily. This may be a **capability/implementation conflict**, which Gradle only detects if metadata/rules describe the overlapping functionality.

**Question 9:** How do a lockfile and a BOM differ?

**Answer:** A BOM specifies constraints for a family of libraries; a lockfile records the **final resolved versions** for locked configurations to freeze the graph across builds.

**Question 10:** `NoSuchMethodError` occurs in production while local tests pass—what should you inspect?

**Answer:** Compare actual `runtimeClasspath`, packaged archives, classloaders, JDK, BOM version, and transitive graph in production; reproduce with integration/smoke tests.

**Question 11:** When there is no published BOM yet modules on the same release train need alignment, what does Gradle offer?

**Answer:** Component metadata rules with a virtual platform (`belongsTo(...)`), strictly scoped to modules sharing a versioning policy.

**Question 12:** Does using `strictly("[2.0,3.0[")` mean Gradle will always select version 2.0?

**Answer:** No. It sets an accepted version range; Gradle still evaluates other requests, available candidates, and `prefer` if declared.

## 24. Decision Summary

~~~text
Official BOM exists?
   |
   +-- Yes --> import platform(BOM), don't hard-code individual versions
   |            |
   |            +-- Inspect selected versions with dependencyInsight
   |            +-- Upgrade BOM + run tests if graph is mismatched
   |
   +-- No  --> Organization Java Platform / specific constraints
                |
                +-- Modules share a release train?
                    -> consider virtual platform if metadata is complete

If an issue occurs:
   dependencies -> dependencyInsight -> BOM/constraints/variants
       -> runtime compatibility tests -> lockfile + verification
~~~

**Most important takeaway:** BOMs/platforms handle **version governance**; Gradle dependency resolution picks **modules and variants**; `dependencyInsight` explains the outcome; and **real compatibility** must be verified through accurate metadata, justified constraints, and tests on the actual classpath. No single Gradle setting proves an entire combination of libraries is always compatible.

## 25. Official Documentation

1. Gradle — Platforms & Maven BOMs: https://docs.gradle.org/current/userguide/platforms.html
2. Gradle — How to Align Dependency Versions: https://docs.gradle.org/current/userguide/how_to_align_dependency_versions.html
3. Gradle — Dependency Constraints and Conflict Resolution: https://docs.gradle.org/current/userguide/dependency_constraints_conflicts.html
4. Gradle — Declaring Dependency Constraints: https://docs.gradle.org/current/userguide/dependency_constraints.html
5. Gradle — Viewing and Debugging Dependencies: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
6. Gradle — Graph Resolution: https://docs.gradle.org/current/userguide/graph_resolution.html
7. Gradle — Using Resolution Rules: https://docs.gradle.org/current/userguide/resolution_rules.html
8. Gradle — Locking Dependency Versions: https://docs.gradle.org/current/userguide/dependency_locking.html
9. Gradle — Dependency Verification: https://docs.gradle.org/current/userguide/dependency_verification.html
10. Gradle — Java Platform Plugin: https://docs.gradle.org/current/userguide/java_platform_plugin.html
11. Gradle — Version Catalogs: https://docs.gradle.org/current/userguide/version_catalogs.html

`current` docs reflect the latest Gradle version at access time, not automatically the version of every repository. In real adoption, cross-check your **Gradle Wrapper version**, BOM/vendor compatibility matrix versions, and actual metadata; versions in this article are technical examples, not claims that they are the newest releases.