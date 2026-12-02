# Understanding Differences in How Maven and Gradle Resolve Conflicting Versions

When a JVM application uses multiple libraries from Maven Central, those libraries can depend on **the same artifact yet request different versions**. Both Maven and Gradle resolve transitive dependencies, yet the default version selection rules of the two tools **differ**. Therefore, a Maven application and a Gradle application consuming the same set of libraries can still receive two different versions of a dependency.

This is core knowledge in the **Dependencies and Metadata** section of the workflow for consuming and publishing JVM libraries to Maven Central. Publishers must record accurate dependencies in the POM and metadata; consumers must know **which actual version** their build tool selected to evaluate compatibility, reproducibility, and release risks.

Lesson objectives:

- Identify version conflicts via the dependency graph and distinguish the *requested* version from the *selected* version.
- Explain Maven's **nearest definition** rule and Gradle's **default preference for the higher version among selectable requests**.
- Know when declaration order, `dependencyManagement`, BOMs, constraints, or resolution rules change the outcome.
- Read `mvn dependency:tree` and `gradle dependencies`/`dependencyInsight` to verify actual versions.
- Understand the role of the Maven POM and Gradle Module Metadata when publishing and consuming libraries.

## 1. Where Do Version Conflicts Come From?

Consider an application `app` that directly depends on two hypothetical libraries `lib-a` and `lib-b`. Both depend on Apache Commons Lang, yet request different versions:

```text
app
├── com.example:lib-a:1.0.0
│   └── org.apache.commons:commons-lang3:3.12.0
└── com.example:lib-b:1.0.0
    └── org.apache.commons:commons-lang3:3.14.0
```

The coordinates `com.example:lib-a` and `com.example:lib-b` here are **only used to illustrate the graph**, without assuming they actually exist on Maven Central. The two versions of `commons-lang3` represent requests originating from the POM/metadata of other libraries.

In the graph:

- `lib-a` and `lib-b` are **direct dependencies** of the application.
- `commons-lang3` is a **transitive dependency**.
- There are two **requested versions** for the same module `org.apache.commons:commons-lang3`: `3.12.0` and `3.14.0`.
- The dependency resolver must determine the **selected version**, i.e., the final version placed on the classpath of a specific configuration.

In common scenarios, we want **one consistent version of the same module** on each resolved classpath. Being able to download both JAR files from the repository does not mean both versions should be put on the classpath: duplicate class names can cause unpredictable behavior depending on classpath order or classloaders. However, "one version" should not be treated as an absolute rule for every environment: isolated classloaders, distinct modules, shading, or special variant mechanisms can make real cases more complex.

**Note on scope:** results can differ between the compile classpath, runtime classpath, and test classpath due to dependency scopes/configurations. In the examples below, assume the dependencies all participate in the classpath under consideration, with no `exclusion`, special version constraints, or other override mechanisms.

## 2. Maven: Preferring the Path Nearest to the Root Project

Maven uses a mechanism commonly called **dependency mediation**. When multiple versions of the same GAV (same `groupId` and `artifactId` for the artifact type under consideration) appear via transitive dependency paths, Maven by default applies:

1. **Nearest definition:** the version with the shorter path from the root project to the artifact is preferred.
2. **First declaration:** if two shortest paths are equal in length, the branch whose declaration appears first during dependency traversal usually wins.

From the example graph, both Commons Lang requests are two edges away from `app`:

```text
app -> lib-a -> commons-lang3:3.12.0  (depth 2)
app -> lib-b -> commons-lang3:3.14.0  (depth 2)
```

If `lib-a` is declared before `lib-b` in `app`'s POM, Maven by default selects **`commons-lang3:3.12.0`**. If the declaration order is reversed, with other conditions unchanged, Maven may select **`3.14.0`**.

| Case | Request via `lib-a` | Request via `lib-b` | Default Maven Result |
|---|---|---|---|
Two branches at equal depth, `lib-a` first | `3.12.0` at depth 2 | `3.14.0` at depth 2 | `3.12.0` |
Two branches at equal depth, `lib-b` first | `3.12.0` at depth 2 | `3.14.0` at depth 2 | `3.14.0` |
`3.14.0` declared directly in `app` | `3.12.0` at depth 2 | `3.14.0` direct, depth 1 | `3.14.0` |

Maven **does not automatically select the highest version** just because that version is newer. This is easy to confuse with how Gradle handles conflicts in typical configurations.

### Example POM Showing Declaration Order

Suppose the two illustrative artifacts actually exist in the configured repository and have transitive dependencies as shown in the diagram:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-a</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-b</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

This is a **POM illustrating the resolution mechanism**, not sample code that can be downloaded directly from Maven Central. Element order can only affect the outcome when paths to the conflicting artifact have equal depth and no other version management rules apply.

### Shorter Path Case

If `app` directly declares Commons Lang at version `3.14.0`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-a</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
```

The direct request sits at **depth 1** and takes precedence over version `3.12.0` coming through `lib-a`. Direct declaration can help the application specify the version it needs, yet compatibility with `lib-a` must be tested: Maven selecting `3.14.0` does not prove `lib-a` works properly with that version.

## 3. Maven: `dependencyManagement` and BOMs Can Control the Outcome

For a Maven project, a more intentional way to unify versions is declaring them in **`dependencyManagement`**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-a</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>lib-b</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

In this illustrative example, **the version managed at the application** can govern the Commons Lang version used for transitive dependencies, selecting `3.14.0` regardless of `lib-a` being declared first. This management rule takes precedence over depth-based mediation for transitive dependencies within its managed scope.

Make sure to distinguish clearly:

- `dependencyManagement` **does not itself download Commons Lang** if no direct or transitive dependency leads to that artifact.
- If `app` already declared Commons Lang directly with an **explicit `<version>`**, that explicit value in the direct declaration is not simply replaced by another managed version.
- Management rules are scoped: a BOM or parent POM does not automatically control projects outside its inheritance/import scope.

For multiple libraries belonging to the same ecosystem, you can **import a BOM** using `<type>pom</type>` and `<scope>import</scope>` inside `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>library-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`com.example:library-bom:2.0.0` is a **hypothetical coordinate for illustration**. A BOM manages a set of versions specified by the publisher; it does not automatically add all libraries in the BOM to the application. To know the version actually applied to a module, inspect the effective POM and the dependency tree.

## 4. Gradle: Defaulting to the Higher Version Among Requests

With Gradle, when two branches of the same dependency graph request different versions of **the same module**, the default rule is typically to **select the higher version** according to how Gradle compares requested versions.

Returning to the graph:

```text
app
├── lib-a -> commons-lang3:3.12.0
└── lib-b -> commons-lang3:3.14.0
```

Without mandatory constraints, `force`, `strictly`, `reject` rules, or other variant selections altering the result, Gradle selects **`commons-lang3:3.14.0`** between the two requested versions. Reversing the declaration order of `lib-a` and `lib-b` normally **does not change** this outcome.

Important point: Gradle **does not automatically look for the newest version on Maven Central** when you only declare fixed versions. It selects from the version requests appearing in the graph and active constraints. Only when using dynamic versions, version ranges, or corresponding mechanisms can the set of considered versions change based on repository metadata.

| Characteristic | Maven Default | Gradle Default |
|---|---|---|
Primary criterion on conflict between transitive paths | Path nearest to the root | Higher version among eligible requests |
Two paths at equal depth | Earlier-declared branch may win | Still usually selects the higher version |
Swapping order of two direct dependencies | Can change version in equal-depth ties | Usually does not change version merely from swapping order |
To control the outcome | Direct dependency, `dependencyManagement`, BOM | Direct version request, constraints, platforms, strict/force, or resolution rules |
Source to verify | `mvn dependency:tree` | `gradle dependencies`, `dependencyInsight` |

**Do not equate "higher" with "more compatible."** A library compiled against a lower version can fail when using a newer version if API/ABI or behavior changed. Version names under semantic versioning can help evaluate, yet do not replace actual testing.

### Gradle Kotlin DSL Example

Suppose `lib-a` and `lib-b` were published with transitive dependencies as above:

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:lib-a:1.0.0")
    implementation("com.example:lib-b:1.0.0")
}
```

This remains a **hypothetical model**, not a build snippet resolvable from Central if the example artifacts do not exist. The typical Gradle result for Commons Lang on the runtime classpath is `3.14.0`.

If using Groovy DSL (`build.gradle`), the equivalent dependency block:

```groovy
dependencies {
    implementation 'com.example:lib-a:1.0.0'
    implementation 'com.example:lib-b:1.0.0'
}
```

For a Java Library project using the `java-library` plugin, both `api` and `implementation` can contribute dependencies to the relevant graph. However, they are **not synonymous**: `api` exposes the dependency to the Gradle consumer's compile classpath, whereas `implementation` typically does not propagate it to the consumer's compile classpath yet is still needed in the runtime graph. Therefore, compare **the same configuration** when evaluating conflict rules.

## 5. What Can Change Gradle's Result?

Gradle supports multiple version control mechanisms. They are not completely equivalent to Maven's `nearest definition` rule.

### 5.1. Declaring a Version Directly

For example, the app already receives requests `3.12.0` and `3.14.0` from transitive libraries, and also declares:

```kotlin
dependencies {
    implementation("com.example:lib-a:1.0.0")
    implementation("com.example:lib-b:1.0.0")
    implementation("org.apache.commons:commons-lang3:3.12.0")
}
```

Gradle can still select **`3.14.0`**, because a normal direct version request `3.12.0` **does not automatically pin** the version when another `3.14.0` request exists in the graph. This is a major difference compared to Maven's shortest-path preference.

### 5.2. Dependency Constraint with `strictly`

When a specific version must be enforced, a **rich version constraint** in Gradle Kotlin DSL can be used:

```kotlin
dependencies {
    implementation("com.example:lib-a:1.0.0")
    implementation("com.example:lib-b:1.0.0")

    constraints {
        implementation("org.apache.commons:commons-lang3") {
            version {
                strictly("3.12.0")
            }
            because("Tested and approved version for the application")
        }
    }
}
```

`strictly("3.12.0")` creates a strict constraint: Gradle must pick a version satisfying the constraint, and if other strict requirements cannot be satisfied simultaneously, **the build can fail due to conflict**. Do not use `strictly` just to mask compatibility errors; first identify why another branch requests a different version.

Some related options:

| Gradle Mechanism | Practical Meaning |
|---|---|
Regular version request `"3.12.0"` | Request level that can be upgraded when a higher version request is present |
`prefer("3.12.0")` | Expresses a preference; can lose to a stronger request |
`strictly("3.12.0")` | Strictly limits the allowed version set; can cause resolution errors |
`reject("3.13.0")` | Excludes a banned version from eligible choices |
`resolutionStrategy.force(...)` | Forces a version for the configuration; use carefully as it can mask conflicts |

`prefer` and `strictly` are parts of rich version declarations and dependency constraints. Evaluate them in the context of the whole graph, especially when combining `platform`, publisher metadata, and constraints from other dependencies.

### 5.3. BOM via `platform` and `enforcedPlatform`

Gradle can **consume a Maven BOM** as a platform:

```kotlin
dependencies {
    implementation(platform("com.example:library-bom:2.0.0"))
    implementation("com.example:lib-a")
}
```

This is an illustrative example with a hypothetical BOM. A platform typically supplies **dependency constraints** to align versions. In Gradle, a version suggested by a platform can be overridden by stronger requests from other branches, depending on the constraint type. Therefore, **bringing a BOM into Gradle does not always have the hard-locking effect expected from Maven's `dependencyManagement`**.

If `enforcedPlatform(...)` is used, Gradle imposes versions from the platform as forced versions; this can propagate to consumers when publishing a Gradle library. Use it only when intentionally imposing the entire version policy; for libraries published to many users, `platform` with appropriate constraints is usually easier to keep compatible.

### 5.4. Detecting Conflicts Instead of Silently Selecting

When you want the build to fail if the same configuration receives conflicting version requests, you can configure:

```kotlin
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
```

This approach is useful in projects wanting to manually review version upgrades, though its impact across different build configurations must be considered. It also **does not replace** a mechanism for pinning versions or compatibility testing.

## 6. What Roles Do the Maven POM and Gradle Module Metadata Play?

When a JVM library is published to Maven Central, not just the main JAR but the **published metadata** determines how consumers see the library's dependencies.

### Maven POM

An artifact's POM can describe:

- `groupId`, `artifactId`, `version` coordinates and project information.
- Dependencies with scopes such as `compile`, `runtime`, `provided`, `test`.
- Dependency exclusions, optional dependencies, and dependency management information in applicable contexts.

Maven reads the POM to build the graph and apply the mediation rules mentioned above. A valid POM with accurate dependency declarations is an important condition for **Maven consumers** to use the library reliably.

### Gradle Module Metadata

When a library is published using Gradle `maven-publish` from a Java component, Gradle can also output a **`.module`** file alongside the POM. Gradle Module Metadata describes **variants**, attributes, dependencies, and dependency constraints in finer detail.

Example with the `java-library` plugin:

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

`com.example` is a **hypothetical** namespace; real publishing requires a verified namespace, complete POM metadata, sources/Javadoc JARs, and valid signatures per the Maven Central workflow. The snippet above illustrates the publication's dependency policy, not a complete real-world release configuration.

Under the standard mapping to a Maven POM, Gradle places:

| Dependency in Java Library | In Generated Maven POM | When Gradle Consumer Reads Module Metadata |
|---|---|---|
`api(...)` | Maven `compile` | Belongs to the API variant, provided to the appropriate compile graph |
`implementation(...)` | Maven `runtime` | Belongs to the runtime variant, provided to the appropriate runtime graph |

**Maven does not use the `.module` file to select dependencies**, whereas Gradle can prefer Gradle Module Metadata when the repository publishes the corresponding file and the feature is enabled. If only a POM exists, Gradle builds its dependency model from POM information. Consequently, two consumers using the same GAV can see metadata at different levels of detail, in addition to differences in version selection algorithms.

When publishing complex version constraints for Gradle consumers, inspect both the **generated POM** and **Gradle Module Metadata**; not every rich version constraint expression has a full equivalent in a POM.

## 7. Self-Verifying the Version Selected by Maven

Position yourself in the root directory of a Maven project with real dependencies, then run:

```sh
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn help:effective-pom
```

Meaning:

1. `dependency:tree` lists the resolved dependency graph, along with the versions and scopes of appearing dependencies.
2. `-Dincludes=...` narrows the output to one artifact to easily identify the selected version.
3. `help:effective-pom` shows the POM model after combining parent, profiles, and active dependency management information.

If an unwanted version is found, inspect **the paths to the artifact**, declaration order on equal-depth branches, and rules in `dependencyManagement`. Do not merely edit the version number in a child POM when the actual cause is a BOM or parent POM managing the version.

To verify overrides via direct declaration or `dependencyManagement`, edit in an example project with real artifacts, re-run `mvn dependency:tree`, and then run **the application's tests**. Selecting the desired version only proves Maven resolved successfully; it does not guarantee API/ABI compatibility at runtime.

## 8. Self-Verifying the Version Selected by Gradle

For a Gradle application using the Java or Java Library plugin:

```sh
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

On Windows, use `gradlew.bat` instead of `./gradlew`. In a multi-module project, specify the module, for example:

```sh
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

In the `dependencies` output, Gradle may show version upgrades, for instance in the illustrative form:

```text
org.apache.commons:commons-lang3:3.12.0 -> 3.14.0
```

The `->` indicates the initial request was resolved to a different version. This is an **output format illustration**, not output already executed for the current project. `dependencyInsight` helps identify the reason for version selection, the branches bringing in the dependency, and related constraints/rules. When inspecting, choose the exact `configuration` because compile and runtime can have different graphs.

If using a Gradle version catalog (e.g., `libs.versions.toml`), remember that **a version catalog only provides convenient names and version requests**; it does not itself lock the final version when the graph has conflicts. To keep resolved versions fixed across builds, **dependency locking** can be used according to project policy.

### Checklist When Maven and Gradle Results Differ

| Verification Question | Maven | Gradle |
|---|---|---|
Which versions of the target artifact are requested? | `dependency:tree` and branch POMs | `dependencies` and `dependencyInsight` |
Are we comparing the right classpath? | Check dependency scope | Pick the right `compileClasspath` or `runtimeClasspath` |
Are there version management rules? | `dependencyManagement`, parent POM, BOM | `platform`, constraints, `strictly`, `force` |
Is there differing metadata? | Maven POM | POM or Gradle Module Metadata |
Does the selected version work? | Compile, unit tests, integration tests | Compile, unit tests, integration tests |

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
"Maven always selects the newest version." | Maven defaults to the nearest path; on equal-depth ties, the earlier-declared branch can win. |
"Gradle downloads the newest version available on Central." | For fixed version requests, Gradle usually selects the higher version **in the graph**, rather than scanning the repository for the newest version. |
"Adding a direct dependency in Gradle with a low version locks that version." | A normal direct request can still be upgraded by a higher request; appropriate constraints/rules are needed to restrict strictly. |
"BOMs in Gradle and Maven work completely identically." | Maven applies dependency management; Gradle uses platforms/constraints and can resolve differently when stronger version requests appear. |
"A successful compile build means the versions are definitely runtime-compatible." | Insufficient; `NoSuchMethodError`, `NoClassDefFoundError`, behavioral changes, or binary compatibility errors can still occur at runtime. |
"With the same GAV, Maven and Gradle receive the same graph." | Version selection differs, and Gradle can use metadata richer than the POM. |
"A version catalog is a lockfile." | A version catalog describes dependencies and version requests; locking pins resolution results through a separate mechanism. |

### When Detecting Errors at Runtime

Suppose library `lib-a` was compiled against an API present only in Commons Lang `3.14.0`, yet a Maven consumer accidentally selected `3.12.0` due to a shorter path or earlier-declared branch. The consumer's source code may still compile successfully, yet at runtime a specific call path can throw `NoSuchMethodError` if bytecode invokes a method that does not exist in the loaded JAR.

The remedy is to identify the actual version on the runtime classpath, look up compatibility requirements of the libraries, and **unify on one tested version** using a direct dependency, version management, or appropriate constraint. Avoid fixing it by stuffing two versions of the same artifact onto a regular classpath.

## 10. Practice Exercises and Check Questions

### Exercise 1: Same Depth, Different Rules

Given the graph:

```text
app
├── a:1.0 -> common:1.5
└── b:1.0 -> common:2.0
```

Assume `a` is declared before `b`, there are no special rules, and all requests are valid.

1. Which version does Maven select by default? **`common:1.5`** because at equal depth, branch `a` comes first.
2. Which version does Gradle select by default? **`common:2.0`** because it is the higher version among the requests.
3. What if the order of `a` and `b` is swapped? Maven may select **`2.0`**; Gradle still typically selects **`2.0`**.

### Exercise 2: One Version Declared Directly

From the graph above, `app` directly declares `common:1.5` while branch `b` still requests `common:2.0`.

- Maven by default selects **`1.5`** due to the shorter direct path.
- Gradle by default can still select **`2.0`** due to the higher version request; pinning strictly to `1.5` requires an appropriate rule or constraint.

### Exercise 3: BOM and Reproducibility

A project team publishes a JVM library using Gradle's `platform` to suggest versions for a library family. A Gradle consumer has another dependency requesting a higher version. Question: is the version from the BOM guaranteed to win?

**No.** A regular platform applies dependency constraints yet does not by default hard-force all versions. Use `dependencyInsight` to determine the actual version and selection reason, then consider tighter constraints or updating incompatible dependencies.

### Exercise 4: Pre-Release Verification

You are preparing to publish `com.example:document-parser:1.0.0` to Maven Central; POM and Gradle metadata have been generated. You need to prove that Maven and Gradle consumers do not encounter an unexpected Commons Lang version.

**Approach:** use one Maven consumer application and one Gradle consumer application, declaring the library's GAV after placing the artifact in a staging repository or appropriate local Maven repo. Run `mvn dependency:tree` on the Maven consumer; run `dependencies` and `dependencyInsight` on the Gradle consumer for the runtime classpath. Compare the selected versions and metadata used, and run integration tests with those selected versions. If they differ, adjust the version policy or metadata according to the library's support contract before official release.

## 11. Practical Workflow When Version Conflicts Occur

1. **Identify the exact conflicting artifact** by `groupId:artifactId` and relevant classpath scope.
2. **Read the full dependency graph** to identify all requesting branches and the version currently selected in practice.
3. **Check the corresponding resolution mechanism**: Maven nearest/first and `dependencyManagement`; Gradle higher version, platform, constraints, and resolution rules.
4. **Select a compatible version based on evidence**: release notes, binary compatibility, application tests, and security requirements; avoid picking by version number alone.
5. **Apply an intentional version management policy**, then re-inspect the compile/runtime graphs and run tests.
6. **When publishing a library**, inspect the POM and Gradle metadata, then test consuming the release with both Maven and Gradle if the project needs to support both ecosystems.

To distribute JVM libraries with clear provenance via Maven Central, it is not enough to just put the right GAV in the POM. Publishers and consumers must also understand **which tool decides the final version**, **which rules were applied**, and **which metadata participates in resolution**. Maven by default prefers the nearest path; Gradle by default usually picks the higher version among requests, though both have version management mechanisms that can alter the outcome. Only graph inspection results and actual test runs confirm that the build uses dependencies as expected.
