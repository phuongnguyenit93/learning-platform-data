# Direct Dependencies, Transitive Dependencies, Constraints, and Artifacts in Gradle

## 1. Objective and High-Level Model

When declaring `implementation("org.apache.httpcomponents:httpclient:4.5.13")`, Gradle does not merely download a single JAR file. It must read the module's metadata, follow dependency relationships, select appropriate versions, apply constraints, choose variants per classpath, and ultimately supply **artifacts** for compiling or running the application.

Four key concepts:

- **Direct dependency**: a relationship declared by your project inside `dependencies { }`, such as `implementation("g:n:v")` or `implementation(project(":lib"))`.
- **Transitive dependency**: a dependency declared by **another dependency** in its metadata, followed when Gradle resolves the corresponding graph.
- **Dependency constraint**: a **version requirement** on a module; it only takes effect when that module is already present in the graph. A constraint **never adds** a module or JAR by itself.
- **Artifact**: the actual file or directory supplied by a component/variant after resolution, such as a `.jar`, `.zip`, or classes directory.

This lesson focuses on the distinctions among these four concepts, how they connect via configurations, variants, and metadata, and how to find why Gradle selected a particular version. Examples use **Gradle Kotlin DSL**, Java 17+, and the Gradle Wrapper.

## 2. From Declaration to Classpath Files

Hypothetical diagram: the app directly uses A; A requires B, B requires C; the app adds a constraint for C.

~~~text
Application app
  |
  +-- A:1.0                  direct dependency
       |
       +-- B:2.0             transitive dependency
            |
            +-- C:1.0        transitive dependency

Constraint: C >= 1.5         does not create an edge requiring C by itself
                              but adjusts C because C is already present

After conflict resolution:
  selected version of C may be 1.5 or higher
  (depending on other requirements)

After variant/artifact resolution:
  A.jar, B.jar, C.jar ... are the selected files
~~~

This diagram is illustrative only; it is not output from an actual run. Each **configuration** has its own graph. `compileClasspath` can differ from `runtimeClasspath`; Gradle may select a variant of a project dependency that provides a **classes directory** instead of a JAR. Therefore, the list of files in the cache is not the complete dependency model.

| Entity | Example | Role |
| --- | --- | --- |
| Dependency declaration | `implementation("g:n:1.0")` | Requests a component for a configuration. |
| Module coordinate | `commons-codec:commons-codec:1.15` | Group/name/version identity. |
| Metadata | `.module`, `pom.xml`, `ivy.xml` | Describes dependencies, versions, and variants/artifacts. |
| Constraint | `constraints { implementation("g:n:1.5") }` | Version condition; does not add a dependency by itself. |
| Variant | `apiElements`, `runtimeElements` | How a component is consumed according to attributes. |
| Artifact | `library-1.0.jar` | Actual resolved file. |
| Resolvable configuration | `runtimeClasspath` | Graph and artifacts for a specific consumption need. |

One module can produce multiple artifacts/variants; an artifact does not necessarily contain information about transitive modules. **Direct/transitive are relationships in the graph; an artifact is the physical result.**

## 3. Direct Dependencies and Coordinate Types

For external modules, the standard notation is:

~~~text
group:name:version

org.apache.httpcomponents:httpclient:4.5.13
commons-codec:commons-codec:1.15
org.apache.commons:commons-lang3:3.14.0
~~~

Declaring dependencies in `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
    compileOnly("org.jetbrains:annotations:24.1.0")
    runtimeOnly("ch.qos.logback:logback-classic:1.4.14")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
~~~

This is a **scope** demonstration snippet; it contains no tests or sources, so it is not a complete application. Versions are example baselines, not assumed to be the latest versions.

- `implementation`: dependency needed to implement the application, normally present on both compile and runtime classpaths of the project.
- `compileOnly`: available during compilation, not automatically included in the runtime graph.
- `runtimeOnly`: used at runtime, not exposed to main source imports at compile time.
- `testImplementation`: used for the test source set, not included in the production runtime artifact by default.
- `api`: available when the `java-library` plugin is applied; the dependency is part of the library's public API and affects the consumer's compile classpath.

**A declaration line is not a hard version pin.** If `implementation("commons-codec:commons-codec:1.11")` is declared while another requirement in the graph needs `1.15`, Gradle can select `1.15`. `1.11` is the **requested version**, while `1.15` may be the **selected version**. Exact selection also depends on constraints, version ranges, selection rules, and metadata.

### Module, Project, and File Dependencies

Three common kinds:

~~~kotlin
dependencies {
    // External module dependency: has metadata from a repository.
    implementation("org.apache.commons:commons-lang3:3.14.0")

    // Project dependency: only use when :lib is included in settings.
    // implementation(project(":lib"))

    // File dependency: only valid if the file actually exists.
    // implementation(files("libs/local-helper.jar"))
}
~~~

The two commented lines depend on conditions outside this file, so **do not uncomment them** unless the project already has `:lib` or the JAR. A file dependency **has no transitive module metadata**; Gradle does not automatically deduce other JARs that `local-helper` needs. By contrast, a project dependency can carry variant/task dependencies and transitive dependencies published by that project.

## 4. Transitive Dependencies Come from Metadata

For example, suppose an application declares only:

~~~kotlin
dependencies {
    implementation("org.apache.httpcomponents:httpclient:4.5.13")
}
~~~

This module is published with metadata describing required libraries such as `httpcore`, `commons-logging`, and `commons-codec`. When resolving `runtimeClasspath`, Gradle may produce a condensed tree:

~~~text
runtimeClasspath
\--- org.apache.httpcomponents:httpclient:4.5.13
     +--- org.apache.httpcomponents:httpcore:4.4.x
     +--- commons-logging:commons-logging:1.2
     \--- commons-codec:commons-codec:1.11
~~~

This is an **abbreviated** diagram; exact dependency versions must be inspected with an actual Gradle command. `commons-codec` is transitive: the app did not write it, but `httpclient`'s metadata requires it. A module can appear via multiple paths (A → C and B → C), which does not mean Gradle puts two different versions of C onto the classpath by default.

**Do not rely on a transitive dependency as part of your application source API.** If your Java code directly imports `org.apache.commons.codec.*`, declare `commons-codec` itself as a direct dependency. If you only want to manage the `codec` version without the app using its API directly, a constraint is more appropriate:

~~~kotlin
dependencies {
    // App calls the HttpClient API directly.
    implementation("org.apache.httpcomponents:httpclient:4.5.13")

    constraints {
        // Takes effect only if commons-codec is present in the graph.
        implementation("commons-codec:commons-codec:1.15") {
            because("Avoid an older transitive codec version")
        }
    }
}
~~~

**Transitivity does not mean every dependency of a library enters every classpath.** Metadata, variants/attributes, scopes, exclusions, and consumer requirements determine which relationships count during resolution.

## 5. Runnable Java 17 Example: Direct, Transitive, and Constraint

Create a project that already has a Gradle Wrapper, with the structure:

~~~text
dependency-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/example/App.java
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "dependency-lab"
~~~

`build.gradle.kts` (a complete standalone file):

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
    // Direct dependency: Java code uses HttpClient.
    implementation("org.apache.httpcomponents:httpclient:4.5.13")

    // Constraint for a module that appears transitively.
    constraints {
        implementation("commons-codec:commons-codec:1.15") {
            because("Require an evaluated transitive version")
        }
    }
}
~~~

`src/main/java/example/App.java`:

~~~java
package example;

import org.apache.http.client.HttpClient;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(HttpClient.class.getSimpleName());
    }
}
~~~

Run from the root:

~~~bash
./gradlew --version
./gradlew -q run
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-codec --configuration runtimeClasspath
~~~

When the project builds and runs successfully, the stdout **of `main`** is:

~~~text
HttpClient
~~~

This is a compilable Java 17 program using the Gradle Application plugin; no HTTP connection is needed to run the example. The machine needs the Gradle Wrapper, an appropriate JDK/toolchain, and access to `mavenCentral()` / the dependency cache. `-q` reduces Gradle logging; environment logs or toolchain downloads may differ, but the `System.out.println` statement prints that single line.

### Understanding the Expected Dependency Report

Because `httpclient:4.5.13` metadata requests an older codec, in a graph with no other restrictions, Gradle will tend to select a version satisfying the constraint `commons-codec:1.15`:

~~~text
runtimeClasspath
+--- org.apache.httpcomponents:httpclient:4.5.13
|    ...
|    \--- commons-codec:commons-codec:1.11 -> 1.15
\--- commons-codec:commons-codec:1.15 (c)
~~~

This is a **branch-abbreviated illustration**, not a complete captured output from an actual run. Symbol meanings:

- `1.11 -> 1.15`: an edge requested `1.11`, but the selected version is `1.15`.
- `(c)`: version constraint, **not a second JAR file**.
- `(*)` if shown: the subtree has already been expanded elsewhere in the tree.
- Exact paths and selection reasons must be verified with `dependencyInsight`.

**Key experiment:** if you remove the direct dependency `httpclient` and no other library brings `codec` into the graph, **keeping the `codec` constraint still does not add `codec` to the graph**. That is the fundamental difference from a direct dependency.

## 6. Dependency Constraint: Constraining Version Selection Without Adding Modules

A constraint specifies a version or range requirement for a module that is already present:

~~~kotlin
dependencies {
    implementation("org.apache.httpcomponents:httpclient:4.5.13")

    constraints {
        implementation("commons-codec:commons-codec:1.15") {
            because("Tested with codec 1.15 and above")
        }
    }
}
~~~

Mechanism:

1. The app requests `httpclient` directly.
2. `httpclient`'s metadata brings `commons-codec` into the graph.
3. The constraint is evaluated alongside other version requirements for `codec`.
4. Gradle selects a compatible version via conflict resolution. **Here, version `1.15` usually expresses a minimum compatible requirement, not an exact pin to `1.15` by default**.
5. `because` records a human explanation for auditing/debugging and does not make the constraint stricter.

If you only have:

~~~kotlin
dependencies {
    constraints {
        implementation("commons-codec:commons-codec:1.15")
    }
}
~~~

then **no `commons-codec` artifact is included solely from this block**. For your code to use the library directly, add `implementation("commons-codec:commons-codec:1.15")`.

### Version Strings, `require`, `strictly`, `prefer`, and `reject`

| Syntax | Role | Key Point to Remember |
| --- | --- | --- |
| `require("1.15")` | Requires a compatible version, usually still allowing upgrades. | Not an absolute pin. |
| `strictly("1.15")` | Enforces `1.15` exactly or a strict range if a range is given. | Incompatible conflicts can cause resolution to fail. |
| `prefer("1.15")` | Expresses a preferred version. | Weaker than a required constraint; does not guarantee `1.15` is selected. |
| `reject("1.12")` | Disallows a prohibited version. | Another valid version must remain available to select. |

Alternative example replacing the constraint above (do not apply two conflicting constraints at the same time):

~~~kotlin
dependencies {
    implementation("org.apache.httpcomponents:httpclient:4.5.13")

    constraints {
        implementation("commons-codec:commons-codec") {
            version {
                strictly("1.15")
            }
            because("Example of exact pinning for compatibility testing")
        }
    }
}
~~~

A `strictly` constraint still **does not automatically add** `codec` to the graph. If another dependency has an incompatible strict requirement, Gradle can fail resolution rather than silently picking a version that violates one of them.

Another example of a rich version—this is a **code snippet placed inside `dependencies { }`**:

~~~kotlin
constraints {
    implementation("commons-codec:commons-codec") {
        version {
            prefer("1.15")
            reject("1.12")
        }
    }
}
~~~

Do not use `strictly` or `reject` haphazardly as a "security fix" without testing API compatibility; a higher version may not be binary-compatible in some cases.

## 7. Dependency Conflicts: Requested vs. Selected

Suppose the app has multiple paths to a module:

~~~text
app
├── A:1.0
│    └── shared:2.0
├── B:1.0
│    └── shared:3.0
└── constraint: shared >= 2.5
~~~

Within the same resolved configuration, Gradle must select a valid version of `shared` (in this simple scenario, potentially `3.0`). Influencing factors include direct/transitive requirements, version ranges, constraints, platforms, strictness, metadata, dependency substitution, and selection rules.

**Common misconceptions:**
- "Direct dependencies always beat transitive ones": **false**, because the version is chosen through resolution.
- "The last declared line wins": **false**; it is not a line-order override algorithm.
- "A constraint with a version downloads the JAR": **false**.
- "Two paths to a module mean two JAR copies": **not by default**; Gradle generally resolves to a single selected module version in that graph.

For version conflicts, use `dependencyInsight` to find **which path requested which version**, and **why Gradle selected the final version**.

## 8. Configurations and Variants: Why Compile Differs from Runtime

A Java project has **bucket configurations** for declaring dependencies and **resolvable configurations** for consuming graphs.

| Configuration | Role | Characteristics |
| --- | --- | --- |
| `implementation` | Declares dependencies used in implementation. | A bucket, not a standalone resolved classpath. |
| `compileOnly` | Dependencies present at compile time, not runtime by default. | Proper when runtime provides them elsewhere. |
| `runtimeOnly` | Runtime dependencies, not needed for main source compilation. | Should not import this module's API in main Java source. |
| `testImplementation` | Dependencies for the test source set. | Not runtime dependencies of the production app. |
| `api` | Dependencies forming part of a Java library's public API. | Provided by the `java-library` plugin. |
| `compileClasspath` | Graph/classpath selected for the Java compiler. | Can differ from runtime. |
| `runtimeClasspath` | Graph/classpath selected when running the app. | Typically includes `implementation` and `runtimeOnly`. |
| `testRuntimeClasspath` | Graph when running tests. | Includes test dependencies and relevant runtime dependencies. |

Do not treat `implementation` as the complete list of artifacts. When running:

~~~bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

Gradle resolves **two graphs with different purposes**, potentially picking different **variants** of the same producer, with different artifacts and transitive edges. A constraint declared in `testImplementation` does not automatically become a rule applied across every configuration in the entire build.

### Variant-Aware Dependency Management

Producers can publish variants keyed by attributes such as `org.gradle.usage=java-api`, `org.gradle.usage=java-runtime`, `org.gradle.libraryelements`, and JVM version. Consumers request a variant matching compile/runtime needs, and Gradle picks the one satisfying the attributes.

For example, in a Java library applying `java-library`, an `api("g:public:x")` dependency generally appears on the consumer's compile classpath, whereas `implementation("g:private:y")` is an implementation detail and normally stays off the consumer's compile classpath while still being required at runtime. That is why you cannot deduce the classpath from the direct dependency list while ignoring variants and metadata.

## 9. Artifacts: Resolved Files Differ from Component Metadata

A **component/module** has an identity and metadata; an **artifact** is the published/selected file or directory output:

~~~text
Module:
  org.apache.httpcomponents:httpclient:4.5.13

Typical metadata:
  httpclient-4.5.13.pom
  (and possibly Gradle Module Metadata if published)

Typical artifact:
  httpclient-4.5.13.jar

Transitive module:
  commons-codec:commons-codec:1.15

Corresponding artifact:
  commons-codec-1.15.jar
~~~

Filenames illustrate Maven conventions; not every module has a single default JAR. A project dependency can supply **classes directories**; a component can publish multiple artifacts and variants for different purposes.

### Metadata Is the Source of Transitivity

- **Gradle Module Metadata** (`.module`): can describe variants, attributes, capabilities, dependency constraints, and rich version semantics.
- **Maven POM** (`pom.xml`): publishes Maven dependencies/scopes; Gradle infers the corresponding model.
- **Ivy metadata** (`ivy.xml`): has its own configurations/relations.
- **Artifact-only**: when metadata is not used, visibility into transitive dependencies and variants is severely limited.

Constraints declared by Gradle are fully published via **Gradle Module Metadata**; POM/Ivy formats do not preserve full equivalent constraint semantics. When authoring a shared library, test both Gradle consumers and, if supported, Maven consumers.

## 10. `@jar` and Classifiers: Fetching Only an Artifact Can Bypass Metadata

Gradle supports **artifact-only notation**, for example:

~~~kotlin
dependencies {
    // Syntax example: will not run unless the artifact exists in a repository.
    implementation("com.example:legacy-lib:1.0@jar")
}
~~~

The `@jar` suffix makes Gradle request the JAR file by extension, **bypassing metadata-based resolution** for that dependency. Consequence: **transitive dependencies, variant-aware resolution, and capabilities from metadata are not processed the way they are for a normal module dependency**.

Do not use `@jar` as a "speedup trick" on every dependency. If the JAR needs other modules declared in normal metadata, the build can miss dependencies and hit `NoClassDefFoundError` at runtime.

An artifact may also carry a **classifier** such as `sources`, `javadoc`, or a special flavor. The notation can take the form:

~~~text
group:name:version:classifier@extension
~~~

However, a **classifier differs from a Gradle variant**: a variant has attributes and dependency edges, whereas a classifier only denotes an artifact name/type. When a publisher provides Gradle Module Metadata, prefer variant-aware resolution rather than hardcoding a classifier if the goal is selecting a feature or Java API/runtime slice.

### Local File Dependency

~~~kotlin
dependencies {
    // Only works if libs/local-helper.jar actually exists in the project.
    implementation(files("libs/local-helper.jar"))
}
~~~

Gradle puts the file onto the classpath, but that file **carries no module dependency metadata**. If it needs other libraries at runtime, declare those additional dependencies or publish a module with metadata. Do not replace a dependency with good metadata with a manual JAR file merely to shorten the dependency tree.

## 11. Multi-Project: Project Dependencies Carry Variants and Artifacts

Suppose settings declares:

~~~kotlin
rootProject.name = "platform"
include("app", "lib")
~~~

`lib/build.gradle.kts`:

~~~kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

dependencies {
    api("org.apache.commons:commons-lang3:3.14.0")
    implementation("com.google.guava:guava:33.0.0-jre")
}
~~~

In the `plugins` block above, `` represents **Kotlin backticks** around the built-in plugin identifier `java-library` (not double quotes). When copying to a Kotlin DSL file, preserve the backticks.

`app/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(project(":lib"))
}

application {
    mainClass.set("example.App")
}
~~~

These two Gradle files illustrate configuration only and cannot run `app:run` without providing an actual `src/main/java/example/App.java`. The `implementation(project(":lib"))` relationship:

- Is a **direct project dependency**, not a path to a JAR.
- Tells Gradle about `lib`'s component and how to obtain appropriate variants/artifacts for compile/runtime.
- Typically carries `lib`'s needed transitive dependencies to the consumer according to the variant.
- Enables Gradle to order `lib`'s output-producing tasks before `app`'s consuming tasks.

`lib`'s `api` line exposes dependencies used in the public API to the consumer's compile classpath; `implementation` is an implementation detail and normally stays off the consumer's compile classpath, though it may still be needed at runtime.

Do not replace `project(":lib")` with `files("../lib/build/libs/lib.jar")` without a specific reason: a file path loses metadata, variant information, and natural task dependency scheduling. If you only want an artifact generated by a specific task, consider a dedicated outgoing variant/artifact.

## 12. Exclude, `isTransitive = false`, and Constraints Are Three Different Things

**Constraints** alter version requirements **without removing a module from the graph**.

**Exclude** intentionally removes a dependency along a path, for example:

~~~kotlin
dependencies {
    implementation("org.apache.httpcomponents:httpclient:4.5.13") {
        exclude(group = "commons-logging", module = "commons-logging")
    }
}
~~~

This is illustrative syntax, **not** a recommendation to drop `commons-logging` from your application. If the library still needs classes from the excluded module, runtime can fail. Another dependency path can also still bring the excluded module into the graph.

**Disabling transitivity for a specific declaration**:

~~~kotlin
dependencies {
    implementation("org.apache.httpcomponents:httpclient:4.5.13") {
        isTransitive = false
    }
}
~~~

This prevents Gradle from following transitive dependencies through this declaration; it does not guarantee the artifact works by itself. Other modules may still be requested via other paths. Do not apply `isTransitive = false` wholesale to shrink builds or hide security issues.

**Artifact-only `@jar`** bypasses metadata on that specific artifact request, which can also lose variants and transitive edges. Therefore, choose the tool to match the goal: **upgrade a transitive version → constraint**; **remove a truly unneeded dependency → tested exclude**; **fetch a single metadata-free artifact → artifact-only notation** when you understand the consequences.

## 13. BOM/Platform, Version Catalogs, and Dependency Locking

Related mechanisms:

| Mechanism | Purpose | Automatically adds all listed libraries to the classpath? |
| --- | --- | --- |
| Dependency constraint | Manages versions of modules already present. | No. |
| `platform("g:bom:v")` | Imports version constraints from a platform/BOM. | No. |
| `enforcedPlatform(...)` | Applies version constraints with stronger forced semantics. | No; use cautiously as it can affect consumers. |
| Version catalog | Defines aliases + versions for declaring dependencies. | No; the alias must actually be used. |
| Dependency locking | Records/verifies resolved versions to reproduce the graph. | Not a dependency declaration. |
| Dependency verification | Verifies checksums/signatures of downloaded artifacts. | Does not change direct/transitive concepts. |

Platform example (a configuration snippet in a project with a plugin that creates `implementation`):

~~~kotlin
dependencies {
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:3.3.0")
    )
    implementation("org.springframework:spring-core")
}
~~~

A BOM supplies version constraints for its corresponding modules, **without pulling all libraries listed in the BOM into your project**. This is an illustrative version baseline; choose platform/JDK/framework versions suited to your project.

An alias in `gradle/libs.versions.toml` also **does not automatically add a dependency or constraint**. It creates a convenient reference; actually using the alias inside `dependencies` creates the requirement. When you want a publishable set of rules across a multi-project build, `java-platform` with `dependencies { constraints { api(...) } }` is an idiomatic approach.

## 14. Viewing the Graph and Explaining the Actual Selected Version

In a project with a Wrapper:

~~~bash
# View configurations and dependencies of the root project.
./gradlew dependencies

# View the resolved compile graph.
./gradlew dependencies --configuration compileClasspath

# View the resolved runtime graph.
./gradlew dependencies --configuration runtimeClasspath

# Find all paths to commons-codec and why the version was selected.
./gradlew dependencyInsight --dependency commons-codec --configuration runtimeClasspath

# For the :app module in a multi-project build.
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-codec --configuration runtimeClasspath
~~~

How to read `dependencies`:

1. Sub-branches represent direct and transitive relationships in the configuration being resolved.
2. `requested -> selected` indicates the requested version differed from the actual selected version.
3. `(c)` denotes a constraint; **not an artifact**.
4. `(*)` typically indicates the subtree was already expanded elsewhere, not "duplicate JARs."
5. `FAILED` or resolution errors require investigating repositories/metadata/versions/variants rather than patching around them with a manual JAR.

`dependencyInsight` adds **selection reason** information such as "By constraint", "By conflict resolution", "Was requested", or "Forced", along with the paths that brought the module into the graph. If a module name is very common, use `--dependency group:name` to avoid multiple matching results; `--single-path` can shorten output in large graphs, and `--all-variants` helps inspect variants when needed (depending on Gradle version).

**Note:** `dependencies --configuration implementation` is not ideal for inspecting the artifact graph; `implementation` is a declaration bucket and is normally not resolvable. Inspect `compileClasspath`/`runtimeClasspath` that are actually consumed.

## 15. Error Scenarios and Remediation Decisions

| Symptom | Possible Cause | Verification / Fix |
| --- | --- | --- |
| `ClassNotFoundException` / `NoClassDefFoundError` at runtime | Missing runtime artifact, wrong `compileOnly` scope, exclude/disabled transitivity. | Inspect `runtimeClasspath`, metadata, and the path introducing the class. |
| `NoSuchMethodError` | Runtime version differs from compile-time API version, or library is not binary-compatible. | Compare `compileClasspath` and `runtimeClasspath`, run `dependencyInsight`. |
| `commons-codec` appears even though app didn't declare it | Transitive module from `httpclient` or another library. | Run `dependencyInsight --dependency commons-codec`. |
| Constraint exists, but `codec` is not downloaded | No module brings `codec` into the graph. | Check direct/transitive paths; add a direct dependency if the app uses `codec`'s API. |
| Declared `1.11`, but `1.15` is selected | A constraint or conflict resolution picked another version. | Check `dependencyInsight` and `(c)`. |
| Compilation fails, but `runtimeClasspath` has the module | `runtimeOnly` dependency or different variant. | Inspect the compile graph and `api`/`implementation`. |
| Local JAR is missing libraries | File dependency lacks transitive metadata. | Publish the module with metadata, or declare all required dependencies. |
| Transitive dependencies vanished after using `@jar` | Artifact-only bypasses metadata. | Revert to standard module notation if transitives are needed. |
| Strict constraint causes resolution failure | No single version satisfies all requirements. | Check rich versions, BOMs, platforms, and selection reasons. |
| `dependsOn` exists, yet task still lacks JAR file | Task dependencies differ from the dependency graph/artifact selection. | Check project dependencies/variants, inputs/outputs, and consumer config. |
| Capabilities/variants conflict | Two components provide the same feature or incompatible attributes. | Read Gradle's error message and variant/capability metadata. |
| Module not found in repository | Wrong coordinates/version, missing repo, or missing metadata. | Check `repositories`, proxy/cache, and root error. |

### Investigation Workflow

1. Identify whether the failure happens at **compile, test, or runtime** and choose the corresponding configuration.
2. Run `dependencies --configuration ...` to understand the graph.
3. Run `dependencyInsight` for the relevant module; read requested/selected versions, reasons, and transitive paths.
4. Inspect version requirements from constraints, BOMs, strict rules, and exclusions.
5. If source code uses a module's API directly, declare it as a direct dependency.
6. If you only need to adjust a transitive version, add an appropriate constraint with `because(...)` and re-test.
7. If you want to exclude a module, verify it is not needed at runtime before excluding it.
8. Do not use file dependencies or `@jar` just for a "quick fix" that drops needed metadata.
9. Test compilation, tests, and real execution, comparing resolved graph artifacts.
10. For important builds, use the Gradle Wrapper, appropriate dependency locking/verification, and controlled version updates.

## 16. Self-Check Exercises

Given the model:

~~~text
app
+-- direct X:1.0
|   \-- transitive Z:1.0
+-- direct Y:2.0
|   \-- transitive Z:2.0
\-- constraint Z >= 1.5
~~~

Assuming no strict rules or special metadata:

1. **Is Z added solely because of the constraint?** No. Z is present because of X and Y.
2. **Is Z guaranteed to resolve to `1.5`?** No. There is a `Z:2.0` requirement, so the final version can be `2.0`.
3. **Do the two edges to Z download two versions by default?** No. Gradle resolution unifies requirements within the same graph.
4. **If X and Y are removed and only the constraint remains, will `Z.jar` be present?** No.
5. **What if app code directly imports Z's API?** Declare a direct dependency on Z.
6. **Want to force an exact version without allowing upgrades?** Use `strictly` intentionally and verify there are no conflicts.
7. **Need to know why `Z:2.0` was selected?** Run `dependencyInsight` on the appropriate configuration.
8. **How does a constraint differ from an artifact?** One is a version requirement; the other is an actual file.
9. **Does `files("libs/z.jar")` read transitive metadata automatically?** No.
10. **Does `@jar` preserve transitives like a normal module dependency?** No, it bypasses metadata.
11. **Are `api` and `implementation` identical in a Java library?** No, they differ in API visibility to consumers.
12. **Why must you specify `runtimeClasspath`?** Each resolvable configuration has its own graph/variants; you cannot conclude anything from the wrong scope.

## 17. Final Checklist

- [ ] Distinguish direct dependencies, transitive dependencies, constraints, and artifacts in a concrete graph.
- [ ] Know that the requested version may differ from the selected version.
- [ ] Declare direct dependencies for libraries whose API your code actually uses.
- [ ] Use constraints to adjust transitive versions without adding fake direct dependencies.
- [ ] Do not treat constraints as dependencies that create artifacts.
- [ ] Place dependencies/constraints in the right configuration and understand compile/runtime variants.
- [ ] Use `dependencies` and `dependencyInsight` to verify instead of guessing from the build script.
- [ ] Avoid arbitrarily using `isTransitive = false`, `exclude`, or `@jar`.
- [ ] Understand how Maven/Gradle Module Metadata impacts graphs, variants, and artifacts.
- [ ] In multi-project builds, prefer `project(":lib")`/outgoing variants over manual JAR file paths.
- [ ] Check runtime behavior and tests after upgrading versions, strictly pinning, or changing the graph.
- [ ] Consider version locking and artifact verification for reproducible, secure builds.

## Official Documentation

- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html): module/project/file dependencies and declaration syntax.
- [Gradle — Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): constraints not adding modules, rich versions, transitivity, and publication.
- [Gradle — Graph Resolution](https://docs.gradle.org/current/userguide/graph_resolution.html): graphs, requested/selected components, resolution, and variants.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies`, `dependencyInsight`, and selection reasons.
- [Gradle — Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): Gradle Module Metadata, POM, Ivy, variants/artifacts.
- [Gradle — Resolving Specific Artifacts](https://docs.gradle.org/current/userguide/resolving_specific_artifacts.html): artifact-only `@extension` and classifiers.
- [Gradle — Publishing Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): publishing dependency constraints.
- [Gradle — Multi-project Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): project dependencies, outgoing artifacts, and variants.
