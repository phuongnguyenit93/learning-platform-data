# Reading dependencies and dependencyInsight reports

## 1. Why read Gradle's dependency graph?

When building a JVM application or library, developers usually declare only a few direct dependencies, yet Gradle may download many **transitive dependencies**. The same library can also be requested at multiple versions by different branches. Therefore, the version the project actually uses does not necessarily match every version appearing in the build file.

For example, library A requests `org.slf4j:slf4j-api:2.0.12`, and library B requests `org.slf4j:slf4j-api:2.0.16`. If both participate in the same configuration and there is no other version selection constraint, Gradle will normally select the higher version `2.0.16`. Learners need to answer two questions:

1. **Which dependencies is the project using?** Use the `dependencies` task to view the dependency tree of a configuration.
2. **Why did Gradle select this version, and where does it come from?** Use the `dependencyInsight` task to trace back the paths requesting the dependency and the selection reason.

This is a foundational skill in the **Consuming with Gradle** chapter within the workflow of using JVM libraries from Maven Central. Being able to read reports helps verify GAV coordinates (`groupId:artifactId:version`), detect conflicts and resolution errors, and support release quality checks in CI/CD.

After this lesson, learners can run both tasks themselves, distinguish **requested** from **selected** versions, explain symbols in the reports, pick the right configuration to inspect, and diagnose common situations when consuming libraries from Maven Central.

## 2. Preparing a runnable Gradle project

For a basic Java project, the `build.gradle.kts` file can declare:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

In this example:

- `repositories { mavenCentral() }` tells Gradle the public repository for downloading artifacts.
- `implementation(...)` adds the dependency to the declared configuration named `implementation`.
- `org.slf4j` is the group, `slf4j-api` is the module/artifact, and `2.0.16` is the requested version.
- The `java` plugin creates configurations for compiling and running Java code, such as `compileClasspath` and `runtimeClasspath`.

The commands below assume the project has a **Gradle Wrapper** (`gradlew` or `gradlew.bat`). On Linux/macOS run:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency org.slf4j:slf4j-api --configuration runtimeClasspath
```

On Windows use:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency org.slf4j:slf4j-api --configuration runtimeClasspath
```

If there is no wrapper, you can use the `gradle` command from an installed Gradle distribution, provided the Gradle version is compatible with the project. Report output may vary by Gradle version, plugins, operating system, and actual configuration.

## 3. Understand configurations before reading reports

A common mistake is running `dependencies` and reading the wrong configuration. **Gradle does not have a single dependency graph for the entire project**. Each configuration serves a purpose and can receive a different set of dependencies.

| Common configuration | Primary purpose | When to inspect? |
| --- | --- | --- |
| `compileClasspath` | Dependencies needed to compile main source code | Import errors, compilation errors, missing APIs at compile time |
| `runtimeClasspath` | Dependencies needed to run main source code | `ClassNotFoundException`, `NoSuchMethodError`, runtime conflicts |
| `testCompileClasspath` | Dependencies for compiling tests | Test code fails to compile |
| `testRuntimeClasspath` | Dependencies when executing tests | Tests fail due to missing or wrong library versions |
| `annotationProcessor` | Annotation processing tools during Java compilation | Processor is not found or does not run |
| `implementation` | Where developers **declare** dependencies used in main code | Usually inspected at the declaration level; choose `compileClasspath` or `runtimeClasspath` to view the resolved graph |

These names are standard with the `java` or `java-library` plugin. An Android, Kotlin Multiplatform, or custom plugin project may use different configurations. When unsure of the names, run:

```bash
./gradlew dependencies
```

This command lists many configurations and their accompanying dependencies. It can print a large amount of output; to diagnose a specific issue, add `--configuration` to focus on the right classpath.

In particular, Gradle distinguishes between **resolvable configurations** and **configurations for declaring or being consumed**. Not every configuration can be resolved into concrete files. For instance, `implementation` is typically for declarations, whereas `runtimeClasspath` is a resolvable configuration in modern Java projects.

A practical rule: start from the configuration corresponding to the step where the error occurs. Does the project compile cleanly but fail when running the application? Check `runtimeClasspath` first.

## 4. Reading the `dependencies` task: from root to branches

The `dependencies` task displays the modules used by a configuration along with transitive dependencies. For the simple example in section 2, the `runtimeClasspath` report typically has only the direct branch for `slf4j-api`. To observe a more complex case, consider the following **illustrative hypothetical output** (the `com.example` artifacts do not represent real releases):

```text
> Task :dependencies

runtimeClasspath - Runtime classpath of source set 'main'.
+--- com.example:legacy-client:1.0.0
|    \--- org.slf4j:slf4j-api:2.0.12 -> 2.0.16
+--- com.example:modern-client:2.0.0
|    \--- org.slf4j:slf4j-api:2.0.16
\--- org.slf4j:slf4j-api:2.0.16 (*)
```

Key lines are read as follows:

1. `runtimeClasspath` is the inspected configuration, corresponding to the classpath when running main source code.
2. `+---` and `\---` draw branches in the tree; indentation indicates direct versus transitive dependencies.
3. `legacy-client:1.0.0` and `modern-client:2.0.0` are top-level dependencies of the project in the example.
4. `org.slf4j:slf4j-api:2.0.12 -> 2.0.16` means this branch **requested 2.0.12, but Gradle selected 2.0.16** for the configuration.
5. `(*)` marks a dependency subtree already shown earlier, elided on repetition; it does not mean Gradle downloads an independent extra copy.

Some common symbols:

| Symbol | How to read |
| --- | --- |
| `group:module:version` | Module coordinates and version requested/displayed in the graph |
| `requested -> selected` | Gradle selected a different version or module from what that branch requested |
| `(*)` | Subtree was already expanded elsewhere so it is not printed again in full |
| `(c)` | This is a **dependency constraint**, not by itself a dependency added to the classpath |
| `(n)` | Entry in the report was not resolved to a concrete dependency |
| `FAILED` | Resolution of the corresponding dependency failed; inspect detailed error messages |

Symbols and wording may vary across Gradle versions. When seeing `FAILED`, do not interpret the missing subtree as if it had resolved successfully; inspect the root-cause message, repository, and configuration in use.

### Constraints versus actual dependencies

Gradle allows declaring version constraints:

```kotlin
dependencies {
    constraints {
        implementation("org.slf4j:slf4j-api:2.0.16") {
            because("Tested the application with this version")
        }
    }
}
```

A constraint influences **version selection if the module is present in the graph**, but declaring a constraint alone does not force Gradle to add that module to the classpath. That is why `(c)` appears in reports that include dependency constraints.

## 5. `dependencyInsight`: finding why a version was selected

### 5.1. When to use it?

`dependencies` shows the **big picture**, but if a module appears through many branches, a long tree can be hard to read. `dependencyInsight` focuses on **a single dependency** and shows the paths leading to it along with the selection reasons.

Example:

```bash
./gradlew dependencyInsight \
  --dependency org.slf4j:slf4j-api \
  --configuration runtimeClasspath
```

On Windows, you can write it on a single line to avoid line-continuation differences:

```powershell
.\gradlew.bat dependencyInsight --dependency org.slf4j:slf4j-api --configuration runtimeClasspath
```

`--dependency` accepts a string matching the module to find (you can use the module name, or combine group and name to avoid ambiguity). `--configuration` specifies the **configuration to resolve**. When a project has multiple modules, run against the proper project, for example:

```bash
./gradlew :app:dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

In this command, `:app:` is a hypothetical Gradle project path. Not every project has a subproject named `app`.

### 5.2. How to read a result

Suppose `legacy-client` requests `2.0.12` and `modern-client` requests `2.0.16`, and Gradle selects `2.0.16` by default. A report **simplified for illustration** can be interpreted as follows:

```text
org.slf4j:slf4j-api:2.0.16
  Selection reasons:
    - By conflict resolution: between versions 2.0.16 and 2.0.12

org.slf4j:slf4j-api:2.0.12 -> 2.0.16
\--- com.example:legacy-client:1.0.0
     \--- runtimeClasspath

org.slf4j:slf4j-api:2.0.16
\--- com.example:modern-client:2.0.0
     \--- runtimeClasspath
```

**Read from the analyzed module back toward the root**:

1. The first line shows the final selected module/version.
2. `Selection reasons` states why Gradle selected that version; for example, conflict resolution between two different requests.
3. The branches below help trace **request paths**: which module requested `2.0.12` and which module requested `2.0.16`.
4. From there, developers know which directly declared library or constraint/BOM set to inspect rather than randomly editing GAVs in the project.

Actual Gradle output may also print **variant**, **attributes**, and other selection reasons. Do not treat the abbreviated example as a verbatim capture from a specific Gradle version.

### 5.3. Common selection reasons

| Selection reason | Practical meaning |
| --- | --- |
| `By conflict resolution` | Multiple versions of the same module were requested; Gradle resolved according to the active version selection rule |
| `By constraint` | A dependency constraint or platform influenced the selected version |
| `Forced` | Configuration forced a version selection, such as a resolution rule or force mechanism |
| `Selected by rule` | A resolution rule altered the selection |
| `By ancestor` | A strict constraint on an ancestor node affected selection in the graph, depending on the case |

Not every report contains all of the reasons above. Read the exact wording Gradle prints in **your project and version**, then cross-check build files, platforms/BOMs, version catalogs, and resolution rules.

For example, if `dependencyInsight` shows “By constraint”, searching only for `implementation("...")` lines may not be enough. The version is managed in a platform or constraint imported by the project.

### 5.4. Helpful for large trees: `--single-path` and `--all-variants`

To reduce output when many paths lead to a dependency, you can use:

```bash
./gradlew dependencyInsight \
  --dependency slf4j-api \
  --configuration runtimeClasspath \
  --single-path
```

`--single-path` displays only one matching dependency path; it is convenient for initial orientation, but **cannot replace the full report when tracing all conflicting branches**.

In Gradle versions that support it, the `--all-variants` option shows candidate variants and the variant selection process. You can look up available options directly:

```bash
./gradlew help --task dependencyInsight
```

When encountering the error “No dependencies matching given input were found”, first check the configuration and search string, since a module may exist only on `testRuntimeClasspath` and not on `runtimeClasspath`.

## 6. Differences between requested, selected, and classpath

Distinguish three layers of information:

- **Requested version**: the version requested by a direct or transitive dependency.
- **Selected version**: the version Gradle chose after resolving conflicts, constraints, platforms, and resolution rules.
- **Resolved artifact/variant**: the actual files, variants, and attributes matching the configuration after resolution.

Not every case is simply “pick the highest version”. Gradle can be influenced by strict version constraints (`strictly`), platforms/BOMs, dependency substitutions, component metadata, selection rules, or dependency locking. With Gradle, variant information can also determine which artifact of the same component is used, such as the `apiElements` or `runtimeElements` variant.

### Example of `api` and `implementation` in a library

When using the `java-library` plugin:

```kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

dependencies {
    api("org.slf4j:slf4j-api:2.0.16")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

Here `api` indicates a dependency belonging to the library's public API for consumers in the Gradle Java Library model; `implementation` is a dependency used in the implementation. This can create differences between a consumer's compile classpath and runtime classpath. Therefore, conclusions from `compileClasspath` do not automatically apply intact to `runtimeClasspath`.

For artifacts published to Maven Central, Gradle can typically read the **POM** to obtain dependency information. If the module has **Gradle Module Metadata** (`.module`) and the repository/configuration allows it, Gradle also uses detailed metadata on variants and constraints. A Maven consumer and a Gradle consumer may see different metadata or conflict-resolution rules, resulting in dependency graphs that do not match identically.

### A BOM does not add dependencies by itself

A project can import a Maven BOM through `platform(...)`:

```kotlin
dependencies {
    implementation(platform("com.example:demo-bom:1.2.0"))
    implementation("com.example:demo-api")
}
```

These are **hypothetical coordinates** to illustrate syntax. A BOM can supply version constraints for `demo-api`, but the BOM alone does not cause every module listed inside it to automatically appear on the classpath. When the `dependencies` report shows `(c)`, look for the corresponding actual dependency before concluding that the library was downloaded for use.

## 7. Workflow for diagnosing a dependency issue

### Scenario A: an older version keeps appearing in the report

Suppose you declared `slf4j-api:2.0.16` yet still see `2.0.12` under a transitive library. Do not conclude that Gradle is actually running with `2.0.12` if there is an arrow `2.0.12 -> 2.0.16`. Instead:

1. Run `dependencies --configuration runtimeClasspath` to observe the version transition arrow.
2. Run `dependencyInsight --dependency slf4j-api --configuration runtimeClasspath` to view the final version and the path bringing the older version into the graph.
3. If runtime still uses an unsuitable version, check active constraints, BOMs, rules, version catalogs, and version locks.
4. Re-test application behavior and update direct dependencies appropriately, rather than changing version numbers solely to make the report look “clean”.

### Scenario B: artifact not found on Maven Central

Illustrative message:

```text
Could not find com.example:missing-lib:9.9.9.
Required by:
    project :app
```

Verify that the GAV has been published, that repositories include `mavenCentral()` or the right endpoint, and that proxies/mirrors are reachable. Check the difference between a snapshot repository and a release-only repository. If the artifact does not actually exist on the remote repository, merely re-running `dependencies` cannot conjure the artifact.

Some resolution failures may appear as `FAILED` in the report. That is a signal to open the full log, not a valid dependency to put on the classpath.

### Scenario C: local cache uses stale metadata

If a new version is already in the repository but your machine or CI still retains stale information, you can try:

```bash
./gradlew dependencies --configuration runtimeClasspath --refresh-dependencies
```

`--refresh-dependencies` asks Gradle to re-verify metadata and artifacts under its caching mechanism; it **does not necessarily re-download all files** if data is verified to match. It does not fix an incorrect GAV, missing access permissions, or an unpublished artifact.

Conversely, `--offline` tells Gradle to use only cached resources when possible. Offline mode is useful to test buildability with the current cache, but is unsuitable when verifying a newly published release on Maven Central.

### Scenario D: compile succeeds, runtime throws `NoSuchMethodError`

Compare:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency ten-module --configuration runtimeClasspath
```

Replace `ten-module` with the suspected module name. If the two classpaths pick different versions/variants or runtime contains a binary-incompatible library, find the source of the dependency and run integration tests. `NoSuchMethodError` can also occur because the actual deployment classpath differs from the build classpath; the Gradle report is a key clue, though not the sole proof of the final runtime environment.

## 8. Use in CI/CD and release verification

When building pipelines for JVM libraries using Maven Central, dependency reports assist both sides:

- **Consumer**: identify downloaded modules, detect version changes in transitive branches, and review the graph before deployment.
- **Publisher**: test integrating a published library version in an independent Gradle project, checking POM/Gradle Module Metadata and transitive dependencies that consumers will encounter.

A verification pipeline may record the commands:

```bash
./gradlew --no-daemon dependencies --configuration runtimeClasspath
./gradlew --no-daemon dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
./gradlew --no-daemon test
```

Report commands are primarily for observation; they do not by themselves conclude a dependency is safe, verify artifact signatures, or automatically guarantee reproducible builds. To reduce unwanted drift across runs, projects can use:

| Mechanism | Purpose |
| --- | --- |
| Fixed direct versions | Reduce volatility caused by dynamic versions like `1.+` or `latest.release` |
| Dependency locking | Store and enforce resolved versions, including transitive dependencies per locked configuration |
| Dependency verification | Check artifact integrity or signatures according to Gradle verification configuration |
| Integration testing | Catch behavioral and compatibility bugs that metadata reports alone cannot assess |
| Release source governance | Cross-check GAV, Maven Central, license, changelog, and library provenance information |

In release projects, save appropriate logs/reports to trace dependency changes, while avoiding publishing repository secrets, CI tokens, or sensitive internal paths. In particular, an artifact downloading successfully from Maven Central indicates the coordinates are resolvable; confirming release trustworthiness still requires provenance checks and project policy compliance.

## 9. Practice exercises

### Exercise 1 — read a real report

Create a simple Java project with the `build.gradle.kts` from section 2, using the Gradle Wrapper, then:

1. Run `./gradlew dependencies --configuration compileClasspath` and `./gradlew dependencies --configuration runtimeClasspath`.
2. Locate `org.slf4j:slf4j-api:2.0.16` in both reports, noting the path and the version Gradle selected.
3. Run `./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath`.
4. Explain why the simple project's report may show no conflicts and not display “By conflict resolution”.

### Exercise 2 — interpret a hypothetical dependency tree

Given the report:

```text
runtimeClasspath
+--- com.example:client-a:1.0
|    \--- com.example:codec:2.1 -> 2.4
+--- com.example:client-b:1.0
|    \--- com.example:codec:2.4
\--- com.example:codec:2.4 (*)
```

Answer: which library requested `codec:2.1`; what is the selected version of `codec`; what do the arrow `->` and `(*)` signify; which task lets you see the reason `2.4` was selected? All `com.example` coordinates in this exercise are hypothetical data.

### Exercise 3 — analyze a release scenario

A library team has just published version `1.5.0` to Maven Central. A consuming Gradle project uses `1.5.0` in `implementation`, but when running tests it hits `NoSuchMethodError` from a transitive dependency.

Create an ordered inspection plan: choose `testRuntimeClasspath`, view `dependencies`, use `dependencyInsight` on the suspected module, compare selected versions/variants, compare POM or Gradle Module Metadata of the release, then create a reproducing test and report the bug with exact GAVs. Explain why running `--refresh-dependencies` is only appropriate if stale cache or metadata is suspected.

### Self-assessment questions

1. Why is it necessary to specify the right `--configuration`?
2. How do `dependencies` and `dependencyInsight` differ in the kinds of questions they answer?
3. Does the string `2.0.12 -> 2.0.16` indicate the requested version or the actually selected version?
4. Does the `(c)` symbol confirm that a dependency is already on the runtime classpath?
5. When Gradle and Maven pick different transitive versions, which metadata and resolution rules should be checked?
6. Is a Gradle report alone enough to prove an artifact from Maven Central is safe and has verified provenance?

Once you can answer the questions above and run both tasks in a test project, you have practical tools to analyze Gradle dependencies, verify JVM libraries consumed from Maven Central, and catch version issues before bringing a release into CI/CD or production.
