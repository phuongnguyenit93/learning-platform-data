# Dependency Scopes, Dependency Graphs, and Version Conflict Resolution

A **Java 27** application may compile cleanly yet fail upon deployment if a library is missing at runtime, multiple versions of the same library exist, or a transitive dependency has changed its API. Therefore, simply declaring "the app needs library X" is not enough: you need to know **which classpath X belongs to**, **what X pulls in**, and **which version the dependency manager actually selects**.

This lesson belongs to the **Builds and Dependency Management** chapter of the **Java 27 and Related Knowledge** module. The content focuses on the current models of **Apache Maven** and **Gradle**, without teaching deprecated Gradle `compile`/`testCompile` configurations or using version-forcing flags merely to mask errors. Code and scenarios are presented for Java 27, though dependency management rules apply across many modern Java versions.

After this lesson, you should be able to:

- Distinguish dependencies for **compilation**, **runtime**, **testing**, and **public API**.
- Read direct/transitive dependency graphs and identify the **resolved version** rather than guessing from declaration files.
- Explain the difference between Maven **nearest definition** and Gradle **conflict resolution**.
- Use `dependencyManagement`, Maven BOMs, Gradle `api`/`implementation`, constraints, and platforms appropriately.
- Diagnose version conflicts, missing runtime dependencies, duplicate classes, and binary compatibility errors.
- Establish workflows for reviewing, locking versions, verifying artifacts, and checking packaged outputs.

## 1. Mental Model: From Declaration to Actual Classpath

Think of dependency management as turning a set of **requirements** into a set of **selected artifacts** for each purpose.

```mermaid
flowchart LR
    A["Build file: pom.xml / build.gradle.kts"] --> B["Direct dependencies"]
    B --> C["Transitive dependencies"]
    C --> D["Version mediation / constraints / metadata"]
    D --> E["Resolved graph"]
    E --> F["Compile classpath"]
    E --> G["Runtime classpath"]
    E --> H["Test classpath"]
    G --> I["JAR / distribution / container"]
```

Concepts to keep separate:

| Concept | Meaning |
|---|---|
| **Dependency declaration** | Intent to use a module/artifact, optionally with version/scope |
| **Direct dependency** | Directly declared by the project |
| **Transitive dependency** | Required by another dependency; can be multiple levels deep |
| **Dependency graph** | Graph of requirements and dependency relationship edges |
| **Resolution** | Processing metadata, scopes, variants, conflicts, and constraints to select actual artifacts |
| **Classpath** | Set of classes/modules for compiling, running, or testing; not all sets are identical |
| **Resolved version** | Final version chosen by the build tool for a dependency in a given configuration |
| **Artifact** | JAR/POM file or component downloaded from a repository or produced by a project |
| **Lock state** | Recorded resolution state to guard against unexpected changes |
| **Dependency verification** | Verifying artifact bytes/signatures against trusted data, distinct from version locking |

A build file might declare `library-a:2.0`, while actual runtime uses `library-c:3.1` because `library-a` and another branch of the graph both request `library-c` at different versions. Reading the actual dependency graph is more important than inspecting individual `dependencies` lines in isolation.

### Separating Dependency Management from Java 27 Support

`javac --release 27` or Gradle Java toolchain `languageVersion=27` chooses the target language/API/bytecode; they **do not** control whether libraries are resolved at the right versions or present at runtime. Conversely, a resolved JAR might also be compiled with bytecode requiring a higher JDK than the application uses.

With **Gradle**, the tool can **run on** a different JDK than the one used to **compile**. As of November 27, 2026, the Gradle Compatibility Matrix lists **Gradle 9.8.0 and later** as supporting running on Java 27. When selecting a wrapper/toolchain for a real project, consult the compatibility table for the exact Gradle version in use rather than inferring from `27` in the build file.

## 2. "Scope" Answers Two Different Questions

When adding a library, ask:

1. **In which phase is the library needed?** Compiling source, running the program, compiling tests, or running tests?
2. **Is the library part of the public API of the library you publish?** A type appearing in a public signature can be a dependency consumers need to compile against; internal implementation details do not necessarily need to appear on the consumer's compile classpath.

Example:

```java
package com.example.catalog;

public interface CatalogService {
    java.util.List<String> findTitles();
}
```

If the public signature **uses only JDK types**, the internal JSON/HTTP libraries used by `CatalogServiceImpl` can be **implementation dependencies**.

Conversely:

```java
package com.example.catalog;

import com.example.contract.ResultPage;

public interface CatalogService {
    ResultPage<String> findTitles();
}
```

If `ResultPage` belongs to artifact `com.example:catalog-contract`, projects consuming `CatalogService` need that type to compile. In **Gradle `java-library`**, this dependency typically belongs in `api` rather than `implementation`. Maven does not have the same `api`/`implementation` mechanism in the Gradle sense; you must understand how Maven library scopes and metadata propagate to consumers.

### Do Not Confuse Source Sets, Artifacts, and Classpaths

- `src/main/java` is normally production source; `src/test/java` is test source.
- **Main compile classpath** differs from **test compile classpath**.
- **Main runtime classpath** may include additional logging providers, JDBC drivers, and runtime-only dependencies.
- **Published metadata** can cause library consumers to receive a different dependency set than the application runner.
- **A standard JAR** does not automatically bundle all dependencies inside it. Fat JARs, shaded JARs, Spring Boot executable JARs, or container images each have their own packaging mechanisms.

## 3. Current Maven Dependency Scopes

Maven manages `scope` per dependency in `pom.xml`. Four scopes commonly used in modern Java applications:

| Maven Scope | Main Compile Classpath | Main Runtime Classpath | Test Compile/Runtime | Meaning |
|---|---|---|---|---|
| `compile` (default) | Yes | Yes | Yes | Dependency needed to compile and run |
| `provided` | Yes | No | Yes | Runtime/container expected to provide it |
| `runtime` | No | Yes | Yes | Needed only at runtime, not to compile main sources |
| `test` | No | No | Yes | Used only for tests |

**Note on transitivity:** `compile` and `runtime` can affect a consuming project's dependencies; `provided` and `test` in Maven do not propagate like ordinary compile dependencies. The effective scope of a transitive dependency also depends on scopes along each edge, not only at the root.

Two other scopes to know **for reading projects**, though they should not be default choices for new setups:

- `system`: points to a JAR at a local path via `systemPath`. This reduces portability, bypasses repository resolution, and handles transitives poorly; prefer publishing artifacts to a managed repository.
- `import`: **valid only** on `pom`-type dependencies inside `<dependencyManagement>`, used to import a BOM's managed version list. It is **not** a normal classpath scope.

### `provided` Is a Contract About the Runtime

For instance, APIs supplied by an application server, such as the Jakarta Servlet API, can be declared `provided` when **the actual deployment environment genuinely provides the matching implementation/API**. If the app runs via standalone `java -jar` without those classes, declaring `provided` will cause runtime failures.

`provided` does not mean a library is "free" or "exempt from vulnerability checks." You still must inventory the version the container or runtime actually supplies.

### `runtime` Is Not for Code Importing Types at Compile Time

If `src/main/java` directly imports a type from a library, that library normally must be on the **compile classpath**. Scope `runtime` is only right if main sources compile without those types—such as an implementation loaded indirectly via `ServiceLoader` or a logging/JDBC provider matching the application contract.

## 4. Maven Example with compile, runtime, and test

The following `pom.xml` snippet is a **minimal scope example** using real library coordinates. Versions here are **illustrative practice values**, not claims about the latest or safest patched versions on the day you read this; production projects must pick verified versions per security policy.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example</groupId>
  <artifactId>catalog-app</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <slf4j.version>2.0.17</slf4j.version>
  </properties>

  <dependencies>
    <!-- API used in main source: compile + runtime -->
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>${slf4j.version}</version>
    </dependency>

    <!-- Logging provider needed only at runtime -->
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-simple</artifactId>
      <version>${slf4j.version}</version>
      <scope>runtime</scope>
    </dependency>

    <!-- Test-only dependency: choose version per project policy -->
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.12.2</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
</project>
```

In this example, `org.slf4j:slf4j-api` is on main compile/runtime; `slf4j-simple` provides the runtime implementation without being needed for main compilation; `junit-jupiter` is for tests only.

**To run JUnit 5/JUnit Platform tests**, the project also needs a compatible Maven Surefire/Failsafe version and target test configuration. Do not treat this simplified POM as a full production build model; it exists to illustrate scopes. `maven.compiler.release=27` also requires an appropriate JDK's `javac` and a compiler plugin version supporting `--release`.

Inspection commands once the project and Maven Wrapper are set up:

```bash
./mvnw dependency:tree
./mvnw dependency:tree -Dscope=runtime
./mvnw dependency:tree -Dscope=test
```

On PowerShell/Windows, use `mvnw.cmd` instead of `./mvnw`. Note that `-Dscope=...` filters the dependency graph reported by the plugin; to know the exact classpath per task, also inspect the project's plugin/packaging configuration.

## 5. Transitive Dependencies: Graph Edges Are More Than POM Lines

Suppose:

```text
app
├── report-core:2.0
│   └── parser-core:1.4
└── analytics-core:3.0
    └── parser-core:2.2
```

This is a **simulated graph** and does not require those coordinates to exist on Maven Central. A project might not declare `parser-core` itself, yet still require a version of it because two direct libraries use it.

Questions to answer:

1. How many paths lead from the application to `parser-core`?
2. Which versions are **requested**?
3. Does the project use Maven or Gradle, and what is the **resolution rule**?
4. Are any `dependencyManagement`/constraints/BOMs/force/exclusions involved?
5. After resolution, which JAR is on the **running classpath**?
6. Is the selected version API/binary-compatible with both `report-core` and `analytics-core`?

The declared graph is the set of **requests**; the resolved graph is the result of applying the build tool's rules. Both are worth inspecting, especially when a branch is dropped or one version is substituted for another.

### Beware of Scopes on Transitive Dependencies

Maven does not simply copy every downstream POM's `scope` verbatim up to the root. For example:

- If `app` depends on A with `compile` and A depends on B with `runtime`, B normally appears in `app`'s runtime classpath.
- If A depends on B with `test`, B **does not automatically appear** in `app`'s runtime graph.
- A `provided` dependency B of A does not automatically propagate to consumers, because A contracted that B is supplied by A's running environment.

Gradle likewise has metadata/variants deciding which dependencies enter `compileClasspath` or `runtimeClasspath`. Hence the question "is this library present at runtime?" must be answered from the **resolved runtime graph**, not a single declaration line.

## 6. Maven Conflict Mediation: "Nearest Definition," Not Automatically Newest

By default, Maven resolves version conflicts for an artifact using the **nearest definition** rule: the definition closest to the project root in the dependency tree wins.

```text
app
├── A:1.0
│   └── core:1.4  (depth = 2)
└── B:2.0
    └── core:2.2  (depth = 2)
```

If two requests for `core` are at the **same depth**, the branch declared **first** in effective dependency order wins per Maven rules. Thus in the simulated graph above, if A is declared before B with no version management intervening, Maven can pick `core:1.4` — **not `2.2`**.

If you add a direct dependency at the root:

```text
app
├── core:2.2  (depth = 1)  <-- closer to root
├── A:1.0
│   └── core:1.4
└── B:2.0
    └── core:2.2
```

then the direct dependency at depth 1 is typically the nearest declaration. However, always inspect the **effective POM**, dependency management, and exclusions before predicting the final result.

### Practical Consequences

- Changing the order of direct dependencies in some POMs can alter outcomes during **equal-depth** conflicts. This is not a reliable proactive version-management strategy.
- Adding or replacing a direct dependency can implicitly alter the graph, even without editing the conflicting library's version.
- A new release of A may add/remove dependency C, changing the shortest path to C.
- If `<dependencyManagement>` manages C, the managed version can govern transitive versions, so you cannot conclude solely from "nearest."

**Do not treat Maven's automatic conflict mediation as proof of binary compatibility.** If A was compiled against an API present only in C:2.2 while Maven selects C:1.4, the program can throw `NoSuchMethodError` after compiling cleanly.

## 7. Maven `dependencyManagement`: Centralizing Version Rules

`<dependencyManagement>` declares **managed version and default configuration info** for dependencies when used; it **does not automatically add every artifact to the classpath**.

Example root or parent POM containing:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example</groupId>
      <artifactId>parser-core</artifactId>
      <version>2.2</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

If the root/module has a direct dependency:

```xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>parser-core</artifactId>
    <!-- version comes from dependencyManagement -->
  </dependency>
</dependencies>
```

then version `2.2` is used per the management declaration. At the same time, Maven can apply the managed version to corresponding **transitive dependencies** rather than the versions requested by A or B.

Points to distinguish:

- If no dependency actually requests `parser-core`, a `dependencyManagement` entry **does not create a new dependency**.
- A direct dependency **explicitly declaring a version** in `<dependencies>` retains control for that declaration; do not assume management always overrides it.
- With a parent POM, child modules inherit dependency management per Maven rules.
- Version management does not guarantee C:2.2 is compatible with other dependencies. Testing and reviewing release notes remain required.

### Maven BOM with `scope=import`

A **Bill of Materials (BOM)** in Maven is a POM containing a curated set of dependency management entries recommended/coordinated by the BOM author.

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example.platform</groupId>
      <artifactId>product-bom</artifactId>
      <version>1.5.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

`com.example.platform:product-bom:1.5.0` in this example is **simulated** to demonstrate syntax. After importing, the project can declare BOM-managed dependencies **without repeating versions** in child modules.

**Important:** importing a BOM only imports the corresponding versions/dependency management; **it does not download and place every artifact in the BOM onto the classpath**. It is also **not an SBOM** used for security component inventory of the product.

When a project imports multiple BOMs with overlapping entries, results depend on order and Maven precedence rules. Do not let this behavior "accidentally" choose critical versions: inspect the effective POM and place explicit version management intentionally.

## 8. Maven Exclusions and Optional Dependencies: Pruning the Right Branch

Occasionally a library declares a dependency unsuitable for your environment, has an alternative provider, or pulls in a superseded library. Maven supports `<exclusions>` to block a transitive dependency along a **specific edge**:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>2.0</version>
  <exclusions>
    <exclusion>
      <groupId>com.example</groupId>
      <artifactId>old-xml-parser</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

These are illustrative coordinates. An exclusion on the `app → report-core` edge **does not ban** `old-xml-parser` if another dependency still pulls it in. Inspect the resolved graph to confirm.

**Exclude a dependency only when you understand why**: if `report-core` actually calls classes from `old-xml-parser` and you exclude it, the result can be `NoClassDefFoundError` or broken features. If you want to swap in a patched version, prefer upgrading upstream dependencies or explicit version management rather than using exclusions as an ad-hoc "patching tool."

### Maven `optional=true` Is a Contract for Consumers

A library may declare:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>optional-image-codec</artifactId>
  <version>1.0</version>
  <optional>true</optional>
</dependency>
```

`optional` means that dependency **does not automatically propagate to consuming projects** through a dependency on the library; any consumer needing the related feature must declare that module itself.

This technique is still supported in Maven, though an optional dependency should not be assumed to be **guaranteed present** at runtime. The library must check capabilities or give a clear error when the optional implementation is absent.

## 9. Maven Tools to Read the Graph and Explain Versions

In a project with Maven Wrapper and managed plugins, run:

```bash
# Resolved dependencies, including transitives.
./mvnw dependency:tree

# Only the runtime-relevant dependency set when diagnosing deployment.
./mvnw dependency:tree -Dscope=runtime

# Filter a specific module, replacing groupId/artifactId as needed.
./mvnw dependency:tree -Dincludes=com.example:parser-core

# View the POM after inheritance/profiles/management.
./mvnw help:effective-pom
```

In a multi-module Maven project, select a specific module with `-pl` and diagnose within the right module. Dependencies in test and runtime scopes can differ; running `dependency:tree` in the wrong module easily leads to wrong conclusions.

A tree report might look like:

```text
[INFO] com.example:catalog-app:jar:1.0.0
[INFO] +- com.example:report-core:jar:2.0:compile
[INFO] |  \- com.example:parser-core:jar:1.4:compile
[INFO] \- com.example:analytics-core:jar:3.0:compile
```

This is **simulated output**, not the result of running a build in this lesson. Conflicting omitted branches are not necessarily displayed as selected artifacts. To accurately explain "why was a version omitted/selected," combine plugin output, dependency management/effective POM, and mediation rules.

### Maven Enforcer: Detect Conflicts Rather Than Silently Accepting Them

Maven Enforcer can be configured with rules:

- `dependencyConvergence`: finds cases where branches request the same dependency at inconsistent versions.
- `requireUpperBoundDeps`: compares the resolved version against graph requests and reports when the chosen version is lower than related requirements per the rule.
- `requirePluginVersions`: prevents build plugins from picking undeclared versions.

**`dependencyConvergence` is not the same as `requireUpperBoundDeps`.** For example, two branches needing C:1.4 and C:2.2 may trigger `dependencyConvergence` even if resolution picks C:2.2. `requireUpperBoundDeps` focuses on ensuring the selected version is high enough for observed requests; it does not replace real compatibility testing.

Enforcer rules must be enabled and configured in the build lifecycle, with **pinned plugin versions**. Simply running `mvn verify` does not guarantee these rules run if the POM has not configured them.

## 10. Dependency Graphs Must Be Viewed in **Context**

The same artifact can appear in `runtimeClasspath` yet not in `compileClasspath`, or a test dependency can alter the test graph:

```text
main compile graph
  app -> formatter-api:2.0

main runtime graph
  app -> formatter-api:2.0
      -> formatter-provider:2.0

test runtime graph
  app -> formatter-api:2.0
      -> formatter-provider:2.0
      -> test-engine:1.0
```

The diagram above is only an architectural example. In real builds, exact edge/path types are governed by Maven scopes or Gradle configurations and metadata; an API does not automatically pull a provider just because an arrow is drawn here.

When facing an error **that only occurs in production**:

1. Inspect the `runtime` graph, not only the compile graph.
2. Verify the deployed artifact actually contains/references that JAR.
3. Check whether the application server/container supplies a different version itself.
4. Check the JPMS module path and service providers if the app runs modularly.
5. If using a fat JAR/shading, check for duplicate classes or transformed copies of dependencies.

Conversely, test-only failures can stem from transitive libraries pulled by test frameworks, test-scope dependencies, or a classloader setup that differs from the application.

## 11. Gradle: Using Configurations Instead of Maven Scopes

Gradle does not directly apply Maven's `<scope>` model. Each dependency is placed in a **configuration** provided by plugins and the build model; Gradle separates **declaring** dependencies, **resolving** artifacts, and **publishing variants for consumers**.

When `java-library` is applied, common configurations are:

| Gradle Configuration | Used in Current Project | Impact When Publishing Library |
|---|---|---|
| `api` | Main compile/runtime | Included in consumer's compile/runtime graph |
| `implementation` | Main compile/runtime | Implementation detail: excluded from consumer's **compile** API graph, yet needed at runtime |
| `compileOnly` | Main compile only | Does not enter project runtime or consumer runtime metadata |
| `compileOnlyApi` | Main compile | Published to consumers at **compile** API, not runtime |
| `runtimeOnly` | Main runtime | Published to consumers at runtime, not compile API |
| `testImplementation` | Test compile/runtime | Excluded from consumer's production runtime |
| `testCompileOnly` | Test compile | Excluded from production runtime |
| `testRuntimeOnly` | Test runtime | Excluded from production runtime |

**`api` and `compileOnlyApi` only exist when using `java-library`**, not every project applying only `java` has them.

### Distinguishing Three Roles of Configurations

In modern Gradle, a configuration can serve one of three roles:

1. **Declarable** (*dependency scope/bucket*): where you declare `api`, `implementation`, `compileOnly`, `runtimeOnly`...
2. **Resolvable**: where Gradle actually resolves the graph into files/classpaths, such as `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, `testRuntimeClasspath`.
3. **Consumable**: where a project exposes variants/metadata to other projects, such as `apiElements` and `runtimeElements`.

`implementation` is for **declaring**; `runtimeClasspath` is for **observing resolved dependencies**. Do not try to fix version conflicts by adding dependencies directly to a configuration meant by plugins for resolution.

Other configurations may be created by Android/Kotlin plugins, annotation processors, or custom plugins; stick to the scope of Java/Gradle `java` and `java-library` applications studied here.

## 12. Gradle Kotlin DSL Example for a Java 27 Library

Example `build.gradle.kts` file:

```kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    // Only use api when public API exposes types from this library.
    api("org.slf4j:slf4j-api:2.0.17")

    // Used internally in implementation.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.4")

    // Logging provider, needed only at runtime.
    runtimeOnly("org.slf4j:slf4j-simple:2.0.17")

    // Test BOM aligns JUnit versions only.
    testImplementation(platform("org.junit:junit-bom:5.12.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

Library versions above are **structurally valid illustrative values**, not claims of being "latest or safest versions." Actual plugin/wrapper/toolchain settings must be compatible with JDK 27, and repositories must be approved by your organization.

If the library's public packages **do not** expose SLF4J types, `implementation("org.slf4j:slf4j-api:...")` may be more appropriate than `api`; the example uses `api` to clarify consumer compilation semantics.

### `api` Differs from `implementation` in the **Consumer Compile Graph**

Suppose library `catalog-lib` has a public class:

```java
package com.example.catalog;

import org.slf4j.Logger;

public interface LoggerAwareCatalog {
    Logger logger();
}
```

If the `Logger` return type is part of the API, consumers need `org.slf4j:slf4j-api` at compile time. With `java-library`, declaring `api` publishes the dependency appropriately for the API.

Conversely, if SLF4J is only imported by `CatalogImpl` and does not appear in any required public API, keeping it in `implementation` avoids unnecessarily widening the consumer's compile graph.

**`implementation` does not mean the dependency never reaches the consumer.** It is normally still included in the **runtime graph** when the consumer runs the library. What is hidden is primarily the **compile API dependency**.

## 13. How Does Gradle Handle Version Conflicts by Default?

Gradle has a different resolution model than Maven. Given ordinary requirements and no special constraints, Gradle inspects the requested versions for **the same module** and typically **selects the highest acceptable version**.

```text
:app
├── lib-a:1.0 ──► core:1.4
└── lib-b:2.0 ──► core:2.2

Gradle (ordinary version requirements):
core:1.4  ──► core:2.2
Selects core:2.2 for the relevant graph.
```

This differs from Maven, where nearest/declaration-order tie-breaking might pick `core:1.4`. **Gradle does not always pick "newest on the repository"**: it selects based on **present version requirements**, metadata, version ranges, constraints, selection rules, and other conditions.

### Important Exceptions

- `strictly` can constrain versions to an allowed set or fail resolution.
- `reject` excludes forbidden versions.
- `platform` and `enforcedPlatform` introduce constraints into the graph.
- `resolutionStrategy`, capability rules, or component metadata can alter results.
- A version range/dynamic version request can cause Gradle to query repositories for more versions, unlike fixed-version dependencies.
- **Variant/capability conflicts** can fail resolution even without two versions of the same coordinates.

Thus, the accurate statement is: **by default Gradle selects the higher version when multiple ordinary requests for the same module conflict**, not "Gradle always fetches the latest version."

### Maven vs. Gradle in the Same Scenario

| Condition | Maven (Default) | Gradle (Default) |
|---|---|---|
| A needs C:1.4; B needs C:2.2 at the same depth | First-declared branch may win | Usually selects C:2.2 |
| C:2.2 declared directly at root | Closer direct dependency usually wins | C:2.2 participates in resolution; typically beats lower request |
| C managed by BOM/constraint | Maven version management influences selection | Gradle platform/constraint influences selection |
| Two versions have incompatible APIs | Maven does not auto-detect all Java binary compatibility errors | Gradle does not auto-detect all Java binary compatibility errors |
| Explaining the selected version | `dependency:tree` + effective POM + management | `dependencies` + `dependencyInsight` |

Both tools select **a single version per graph**; neither rewrites library bytecode to fix calls to removed APIs.

## 14. Gradle `dependencyInsight`: "Why Was This Version Chosen?"

In a Gradle project with the wrapper:

```bash
# View the entire runtime dependency graph.
./gradlew dependencies --configuration runtimeClasspath

# View main compile graph.
./gradlew dependencies --configuration compileClasspath

# Trace why a module was selected at runtime.
./gradlew dependencyInsight --dependency com.example:core --configuration runtimeClasspath

# View test graph when errors only occur in tests.
./gradlew dependencies --configuration testRuntimeClasspath
```

In a multi-project build, specify the subproject, e.g.:

```bash
./gradlew :app:dependencyInsight --dependency com.example:core --configuration runtimeClasspath
```

`dependencyInsight` typically provides **selection reasons** such as:

- `By conflict resolution`: multiple versions were requested.
- `By constraint`: a constraint/platform participated in the decision.
- `Forced`: a `force` rule or enforced platform forced the result.
- `Selected by rule`: a component selection/dependency resolve rule intervened.
- `Was requested` or reasons related to rich versions/`reject`.

In the `dependencies` report, notation like `1.4 -> 2.2` indicates a requested version was replaced by the selected version. Symbols like `(*)` or `(c)` have specific meanings in the report; read Gradle's legend rather than assuming every line is an extra downloaded JAR.

**Do not run `dependencyInsight` solely on `compileClasspath` and conclude production uses the same version.** Compare with `runtimeClasspath` and the packaged artifact.

## 15. Gradle Dependency Constraints: Making Version Requirements Explicit

A **constraint** tells Gradle which versions to accept/prefer for a module when that module appears in the graph. This expresses intent much more cleanly than adding a "dummy dependency" just to bump a version.

Example in `build.gradle.kts` of a project with the Java plugin applied:

```kotlin
dependencies {
    implementation("com.example:report-core:2.0")

    constraints {
        implementation("com.example:parser-core:2.2") {
            because("Verified compatibility with parser-core 2.2")
        }
    }
}
```

The `com.example` coordinates here are **illustrative**. A constraint **does not add a module if it is not requested** along a corresponding graph path. Here it takes effect when `report-core` or another dependency pulls `parser-core` into the resolved configuration.

If you need to block versions outside a range:

```kotlin
dependencies {
    constraints {
        implementation("com.example:parser-core") {
            version {
                strictly("[2.2, 3.0[")
                prefer("2.2")
            }
            because("Only tested 2.x branch APIs of parser-core are supported")
        }
    }
}
```

Gradle has a rich version model:

| Attribute | Purpose |
|---|---|
| `require` | Declares the minimum acceptable version per Gradle semantics; can still be upgraded by conflict resolution |
| `strictly` | Restricts the set of permitted versions; resolution can fail outside the allowed range |
| `prefer` | Soft hint when no stronger requirement applies |
| `reject` | Rejects explicitly named versions |

`strictly` is not a cure for every conflict. For a shared library, overly tight constraints can make consumers unable to resolve their graphs. When replacing a version with a CVE, prefer upgrading upstream/constraints appropriately and testing binary compatibility before forcing an older release.

### `force` Is a Last Resort, Not the Default

Gradle still supports `resolutionStrategy.force`, but it can aggressively override outcomes and make metadata/rich versions harder to reason about. Whenever possible, express version policy using documented, tested constraints, platforms, or metadata rules.

In particular, avoid `force("core:1.4")` merely because the app compiles, while another dependency actually requires a method only present in `core:2.2`.

## 16. BOM, Platform, and Version Catalog in Gradle

While sharing the idea of "centralizing versions," these three mechanisms play different roles:

| Mechanism | Question Answered | Participates in Resolution? |
|---|---|---|
| Maven BOM imported into Gradle via `platform(...)` | Unified set of version constraints for a family of libraries | **Yes**, via dependency constraints |
| Gradle `java-platform` project | Which constraints are published/applied across multiple projects? | **Yes** |
| Gradle Version Catalog (`libs.versions.toml`) | Which aliases and declared versions do dependencies use? | Catalog **does not lock** selected versions; its declarations still participate in graph resolution |

Example importing the JUnit BOM for tests:

```kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:5.12.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

Version `5.12.2` is illustrative. A BOM supplies version constraints for matching modules; it does not automatically add all JUnit modules to the test classpath. If a dependency is not requested, a BOM does not "download all libraries automatically."

### `enforcedPlatform` Requires Caution

`enforcedPlatform` applies forced versions much more strongly than regular `platform`. When a **library** publishes enforced constraints, it can cause conflicts or impose overly rigid policies on consumers. Therefore, Gradle recommends **caution when using enforced platforms in libraries**; if you only need alignment, prefer regular platforms/constraints.

### A Version Catalog Is Not a Lockfile

An alias `libs.parserCore` pointing to version `2.2` does not guarantee the selected version is always `2.2`: transitive dependencies, platforms, or rich versions can change the outcome. **A catalog centralizes declarations; dependency locking records resolution results.**

## 17. Gradle: Failing Fast When Conflicts Are Unacceptable

If an organization wants to catch every conflict rather than letting default selection pick one version, you can enable the rule:

```kotlin
configurations.configureEach {
    resolutionStrategy {
        failOnVersionConflict()
    }
}
```

When the same module is requested with multiple versions in a resolved configuration, Gradle can reject the build and force an intentional resolution.

This is a **policy decision** and should not be enabled assuming it is equivalent to patching vulnerabilities. Many large projects have valid backward-compatible conflicts; banning all conflicts may require exceptions and monitored upgrade workflows.

Gradle also has options to detect non-reproducible resolution, dynamic versions, or changing versions per documentation. Use them appropriately for stable release builds, though they do not replace SCA or testing.

## 18. Not Every "Dependency Conflict" Is a Version Conflict

When saying an application has a dependency error, identify the **exact type of conflict** before fixing:

| Issue | Example | Symptoms |
|---|---|---|
| **Same-module version conflict** | A requires `parser-core:1.4`, B requires `parser-core:2.2` | Tool selects one version or rejects resolution |
| **Binary compatibility conflict** | App compiles against method only in 2.2, runtime loads 1.4 | `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`... |
| **Missing runtime dependency** | App compiles against API, but driver/provider is not packaged/provided | `ClassNotFoundException`, `NoClassDefFoundError`, empty service lookup |
| **Duplicate classes in different artifacts** | Two JARs carry the same `com.example.Util` class with different coordinates | Class loading/packaging order may dictate which implementation runs |
| **Capability/provider conflict** | Multiple modules provide the same capability or mismatched logging bindings | Gradle may reject the graph; runtime may warn about multiple providers |
| **JPMS module/package conflict** | Two named modules export the same package to consumers | Compile/module resolution error or accessibility error per JPMS rules |
| **Incompatible bytecode level** | JAR compiled for newer Java features than the running JDK | `UnsupportedClassVersionError` |
| **Broken dependency metadata** | POM missing transitive dependency, mismatched Gradle Module Metadata | Graph looks valid, yet runtime misses classes or selects wrong variant |

**Do not use the same fix for every case.** Upgrading a version will not immediately fix a missing runtime provider; using `exclude` will not solve two different-coordinate JARs defining the same class; changing `requires` in `module-info.java` will not bring back a removed API.

### Java Error Symptoms to Read Accurately

- `NoClassDefFoundError`: the JVM cannot find the required class definition during linking/execution, or cannot initialize the class in context.
- `ClassNotFoundException`: a requested class-loading operation, often via APIs like `Class.forName`, could not find the class.
- `NoSuchMethodError`: bytecode references a method missing from the class linked at runtime.
- `NoSuchFieldError`: same, but for a field.
- `UnsupportedClassVersionError`: class-file format requires a runtime version higher than supported.

These errors can appear **after a successful build** and often depend on the exact classpath/module path of the running environment.

## 19. Java 27 Experiment: `NoSuchMethodError` from Version Mismatch

This section **intentionally creates a failure on sample data** without using malicious libraries or touching live systems. It demonstrates what Maven/Gradle version resolution can cause if an app runs with an overly old API version.

Create three independent source files:

```text
v1/demo/lib/Formatter.java
v2/demo/lib/Formatter.java
app/demo/app/Main.java
```

File `v1/demo/lib/Formatter.java`, old version:

```java
package demo.lib;

public final class Formatter {
    private Formatter() {
    }

    public static String format() {
        return "Formatter v1";
    }
}
```

File `v2/demo/lib/Formatter.java`, new version adding an overloaded method with a parameter:

```java
package demo.lib;

public final class Formatter {
    private Formatter() {
    }

    public static String format() {
        return "Formatter v2";
    }

    public static String format(String text) {
        return "v2: " + text;
    }
}
```

File `app/demo/app/Main.java`:

```java
package demo.app;

import demo.lib.Formatter;

public class Main {
    public static void main(String[] args) {
        System.out.println(Formatter.format("Java 27"));
    }
}
```

### Compile Against v2, Run Against v1

Example commands in a shell with `mkdir -p` (Linux/macOS/Git Bash):

```bash
mkdir -p out/v1 out/v2 out/app

javac --release 27 -d out/v1 v1/demo/lib/Formatter.java
jar --create --file out/lib-v1.jar -C out/v1 .

javac --release 27 -d out/v2 v2/demo/lib/Formatter.java
jar --create --file out/lib-v2.jar -C out/v2 .

javac --release 27 -cp out/lib-v2.jar -d out/app app/demo/app/Main.java

# Right version at runtime:
java -cp "out/app:out/lib-v2.jar" demo.app.Main

# Intentionally swap in the old version at runtime:
java -cp "out/app:out/lib-v1.jar" demo.app.Main
```

The first run prints:

```text
v2: Java 27
```

The second run is **expected** to throw `java.lang.NoSuchMethodError` because v1 lacks the `Formatter.format(String)` method referenced by `Main`'s bytecode.

In **Windows PowerShell**, create directories with `New-Item -ItemType Directory -Force` accordingly; when running `java -cp`, **use a semicolon `;`** to separate classpath entries:

```powershell
java -cp "out/app;out/lib-v1.jar" demo.app.Main
```

This is a **self-contained compilable/runnable example** if the files are created at those paths. No commands were executed while writing this article, and the `NoSuchMethodError` is the intentional outcome of the experiment.

### Lesson Learned

When library A was compiled against parser API v2 while the runtime graph selects parser v1, the **application** build can still succeed because A's bytecode was already compiled beforehand. The JVM only detects the missing method during linking/execution along the corresponding code path.

To fix it, do not merely "append a new JAR" to the end of the classpath: adjust the graph/metadata/packaging so runtime uses **one consistent compatible API set**, then run integration tests simulating the real runtime classpath.

## 20. Scope, Packaging, and JPMS Are Separate Layers of Responsibility

A Java 27 build may use Maven/Gradle to resolve libraries and then run on the **classpath** or **module path**. Separate three questions:

1. **Is the dependency resolved?** — Maven/Gradle decides version, variant, scope/configuration.
2. **Is the dependency packaged/provided at runtime?** — Regular JAR, application distribution, fat JAR, container, runtime image, or container/server platform.
3. **Does the JVM have access to the type/module?** — Classloader, classpath, `module-info.java`, `requires`/`exports`, and module resolution.

Example of a named module declaring:

```java
module com.example.catalog {
    requires com.fasterxml.jackson.databind;
}
```

This code is illustrative and assumes the module name matches the artifact at runtime. A `requires` in `module-info.java` **does not auto-download artifacts from Maven Central**, nor pin transitive versions. Conversely, declaring `implementation("...")` in Gradle **does not write `requires`** into the module descriptor.

### Note on Automatic Module Names

Not every JAR has a `module-info.class`. When placing a non-modular JAR on the module path, it may be treated as an **automatic module** with a name derived from manifest metadata or naming rules. Verify module names on the actual JAR rather than guessing from `groupId:artifactId`.

JPMS errors can resemble "missing dependencies," yet the cause is an unresolved module, unreadable type, or unexported package—distinct from a version conflict. Use module resolution diagnostics and info from `jar --describe-module` and `jdeps` when needed.

## 21. Dependencies for Annotation Processing, Tests, and Runtime Providers

Some libraries only participate at **build-time** or during **service discovery**, so scopes should be chosen deliberately:

| Component | Maven | Gradle (Java) | Reason |
|---|---|---|---|
| API used in main source | `compile` | `implementation` or `api` | Needed for compile and run; `api` if types exposed in public API |
| Servlet API provided by container | `provided` when matching runtime | `compileOnly`, consider contract/public API | Avoid bundling a separate copy conflicting with container |
| Logging provider | `runtime` | `runtimeOnly` | Not needed to compile main source |
| JUnit/test frameworks | `test` | `testImplementation` and appropriate `testRuntimeOnly` | Excluded from main runtime |
| Annotation processor | Maven Compiler Plugin processor path config | `annotationProcessor` | Processor runs inside compiler, not a default runtime library |
| Annotation types needed at source compile | May need compile/provided dependency | `compileOnly` or `implementation` per runtime | Distinct from the processor implementation |

In the Gradle Java plugin, annotation processor dependencies are isolated via `annotationProcessor` (and `testAnnotationProcessor` for tests). **Do not put processor JARs in `implementation` just so the compiler happens to find them**, as that can leak unnecessary build-time code into runtime.

Maven Compiler Plugin also provides mechanisms to configure annotation processors/processor paths depending on plugin and JDK versions; in modern Java, declare processors explicitly per build policy rather than relying on unconditional classpath scanning.

### Logging Is a Classic Example of Scope/Runtime Errors

An application compiling against `slf4j-api` yet forgetting a logging provider at runtime may fall back to a no-op logger or emit warnings depending on SLF4J version; carrying multiple incompatible providers can produce confusing diagnostics. The exact runtime provider set should come from tested configuration and production requirements.

Similarly with JDBC, code compiling against JDK's `java.sql` does not necessarily reference driver classes directly, yet **the corresponding driver provider must still exist at runtime**. An API provided by the JDK does not automatically bundle third-party implementations.

## 22. Excluding Transitive Dependencies: A Correctness Decision

Because graphs have multiple branches, exclusions or `transitive = false` can make a dependency "disappear" from reports without actually fixing the application.

Gradle Kotlin DSL example:

```kotlin
dependencies {
    implementation("com.example:report-core:2.0") {
        exclude(group = "com.example", module = "old-xml-parser")
    }
}
```

These are simulated coordinates. This exclusion applies only to the **specified dependency path**; if another branch pulls in `old-xml-parser`, it can still appear.

If a library only works with a newer version of the parser, better approaches are usually:

1. Upgrade `report-core` to an upstream release with the updated parser.
2. Or set a transparent **constraint/version management** entry for the parser.
3. Run tests exercising the code that actually uses the parser.
4. Use an exclusion **only when** the secondary library is unnecessary or a compatible replacement is provided.
5. Inspect the runtime graph and final artifact to confirm no other copy remains.

Do not arbitrarily set `transitive = false` on all project dependencies. Doing so shifts management of all transitive dependencies onto the application, easily causing `ClassNotFoundException` or missing security fixes.

## 23. Dependency Locking: Stabilizing **Results**, Not Just Declarations

A project may use version ranges or dependencies whose graphs evolve over time. To reproduce a release, you must control the **resolved graph**.

### Gradle Dependency Locking

Gradle supports dependency locking and writes lock state so subsequent builds verify resolution outcomes match the approved state. Example in `build.gradle.kts`:

```kotlin
plugins {
    java
}

dependencyLocking {
    lockAllConfigurations()
}
```

Once configured, in a controlled environment you can generate/update lock state:

```bash
./gradlew dependencies --write-locks
```

Gradle can generate `gradle.lockfile` for the project along with associated data. **Review the diff and commit the lockfile** so CI uses the approved result. When intentionally changing dependencies, use `--update-locks` or `--write-locks` per Gradle documentation, rather than regenerating lockfiles on every CI build.

Notes:

- `lockAllConfigurations()` applies to suitable project configurations; **it does not automatically lock buildscript, settings plugins, included builds, or tools downloaded by custom scripts**.
- Locking records **resolved versions**, not artifact bytes, nor does it guarantee versions are free of CVEs.
- Dynamic/changing versions (e.g., `1.+` or `SNAPSHOT`) increase the risk of shifting results. Release builds need policies restricting them, even when locking is enabled.
- A build can have many configurations with **different dependency sets**; lock and check the graphs that actually participate in build and runtime.

### Maven Does Not Have a Standard Lockfile Equivalent to Gradle

Maven typically manages versions via explicit dependencies, parent POMs, BOMs, `dependencyManagement`, Maven Enforcer, and repository policies. Do not assume Maven has a built-in equivalent to `gradle.lockfile` simply because both are dependency managers.

An organization can use supplementary plugins or tooling to create a dependency inventory and pin versions for Maven; evaluate the specific tool's support level, reproducibility, and update workflow.

## 24. Locking Versions Differs from Integrity Verification and Vulnerability Scanning

Three activities are often confused:

| Mechanism | Question Answered | Does Not Answer |
|---|---|---|
| Version management/locking | When resolving, **which version** is used? | Were the downloaded bytes altered? |
| Checksum/signature verification | Does the JAR/POM match a **trusted digest/key**? | Does the original version have a CVE? |
| Software Composition Analysis (SCA) | Does the component have **known vulnerabilities** in advisory databases? | Is there undisclosed malware or a tampered binary? |

Gradle supports **dependency verification** via checksums/signatures. Example command to bootstrap metadata in an approved project:

```bash
./gradlew --write-verification-metadata sha256
```

This generates `gradle/verification-metadata.xml`. This is an **initial trusted metadata creation step**—do not run it and blindly accept every hash from an unverified repository or cache. Review keys/checksums, commit approved metadata, and let CI verify real changes.

With Maven, use repository/artifact integrity checks, signature verification, and appropriate supply-chain tools. Maven `dependency:tree` **is not** a CVE checker; Enforcer `dependencyConvergence` also does not prove artifacts are safe.

### Why Is "Latest" Not Necessarily Safe or Compatible?

- A newer release can rename packages, change signatures, or bump minimum Java version requirements.
- An older release can contain bugs patched in a newer release.
- A newer version on one branch can conflict with another library.
- A brand-new version on a repository may not yet have verified review/provenance.
- Sometimes a backport/security patch within the same branch is needed rather than a major jump.

Conflict resolution decisions should rely on **compatibility, security advisories, release notes, real tests, and artifact identity**, not just comparing version numbers.

## 25. A Repeatable, Reviewable Conflict Resolution Workflow

When a Java 27 build hits "why is `core:1.4` being used?", the following process helps investigate without arbitrarily forcing newer versions:

```mermaid
flowchart TD
    A["Compile/runtime/test error"] --> B["Confirm environment and module"]
    B --> C["Inspect graph for right configuration/scope"]
    C --> D["Trace branches requesting versions"]
    D --> E["Check management/BOM/constraints/exclusions"]
    E --> F["Pick resolution: upgrade upstream / align versions / change scope"]
    F --> G["Review graph diff + compatibility/security"]
    G --> H["Build/integration test + runtime artifact"]
    H --> I{"Results right and policy PASS?"}
    I -- "No" --> D
    I -- "Yes" --> J["Record lock/metadata, build release, and monitor"]
```

**Step 1 — Identify which phase failed.** Compile, test, startup, or only a specific endpoint? Capture the full stack trace, runtime JDK version, and involved classes/modules.

**Step 2 — Select the matching graph.** In Maven check `dependency:tree` in the right module/scope; in Gradle inspect `compileClasspath`, `runtimeClasspath`, or test configurations.

**Step 3 — Trace each branch.** Who requests `parser-core:1.4` and who requests `2.2`? Are direct dependencies, parent BOMs, Maven management, Gradle platforms, constraints, or resolution rules involved?

**Step 4 — Verify the artifact that actually runs.** Does a fat JAR contain nested JARs? Does the container/app server provide another module? Are there duplicate classes on the classpath? Does JPMS resolve modules properly?

**Step 5 — Read release notes and advisories.** Find a version compatible with all dependent libraries and Java 27 policy. Check API/binary changes, CVEs, and support status.

**Step 6 — Choose a small, well-justified change.** Prefer upgrading upstream libraries or aligning versions via BOM/constraints/dependencyManagement; only exclude when a dependency is unneeded or has a suitable replacement.

**Step 7 — Test where the error actually happens.** Main compile tests are not enough if the error is a runtime `NoSuchMethodError`; write integration tests with the real runtime classpath exercising the relevant code paths.

**Step 8 — Save evidence.** Dependency graph/lockfile diffs, test results, scanner reports, checksums, and manifest/deployed artifact details. If a conflict cannot be resolved immediately, document a risk decision with an owner and deadline.

### Choosing Fixes by Cause

| Cause | Change to Consider First | What Not to Do Hastily |
|---|---|---|
| Maven picks old version via nearest definition | Direct bump or reviewed `dependencyManagement` | Reorder declarations to "luckily" pick the right version |
| Gradle upgrades version unexpectedly | Inspect `dependencyInsight`, constraints/compatibility | Blindly `force` a downgrade |
| Container supplies the API itself | Choose `provided`/`compileOnly` matching real runtime | Bundle two conflicting copies of the API |
| Missing provider at runtime | Add `runtime`/`runtimeOnly` or adjust packaging | Unnecessarily push the provider into `api` |
| Duplicate classes in two JARs | Find source, version/capability/module conflict | Simply delete one JAR from local cache |
| `NoSuchMethodError` | Align runtime version with compiled API and other dependencies | Catch and ignore the exception or manually "swap JARs" |
| Dependency has CVE | Upgrade to patched version, test, SCA, and verify artifact | Blindly exclude the entire transitive graph |
| Tests only fail on CI | Check test runtime graph, JDK/toolchain, cache/repository | Disable tests or arbitrarily switch profiles |

## 26. Graph and Scope Testing Matrix

| Scenario | Test Setup | What to Verify |
|---|---|---|
| Maven `compile` | Main source imports type from dependency | Compiles and runs with the type |
| Maven `runtime` | Runtime provider not directly imported by source | Main compiles without provider; runtime needs provider |
| Maven `test` | Add JUnit in test source | Main runtime does not pull in test engine |
| Maven `provided` | Test inside container supplying API | No missing classes in target environment |
| Maven equal-depth conflict | A needs C:1.4, B needs C:2.2 | Result follows tie-break order when unmanaged |
| Maven dependency management | Pin C version in parent/BOM | Effective POM/runtime graph reflects intended management |
| Gradle `api` vs `implementation` | Library public signature references type from A | Consumer compile graph has A when needed, hides internal implementation |
| Gradle `runtimeOnly` | Provider/logging implementation | Present at runtime, absent from compile API |
| Gradle conflict | Two branches need different versions of module | `dependencyInsight` result and selection reason |
| Gradle `strictly` | Set intentional incompatibility bound | Resolves allowed version or fails clearly |
| Gradle locking | Change version outside lock state | CI fails/policy detects change when lock is enforced |
| Maven/Gradle exclusions | Exclude a transitive edge | Verify no missing classes and no other branch pulls module |
| Binary mismatch | Demo `Formatter` v2 compile / v1 runtime | `NoSuchMethodError` can occur despite compile PASS |
| Runtime artifact | Package fat JAR/container | Confirm exact JARs/versions actually shipped |
| Security verification | Alter bytes of a test artifact | Checksum/signature verification rejects it |

In conflict tests, use **test repositories and test artifacts**. Never modify JARs in a production local cache or alter a shared dependency repository just to observe effects; doing so affects multiple developers and corrupts traceability.

## 27. Practice Exercises

**Exercise 1 — Maven Classpath.** In a project with `slf4j-api`, `slf4j-simple`, and JUnit, declare `compile`, `runtime`, and `test` respectively. Use `dependency:tree` with different scopes to explain why production source can import `org.slf4j.Logger` without knowing the provider class at compile time.

**Exercise 2 — Maven Nearest Definition.** Create a simulated graph where A → C:1.4 and B → C:2.2. When A and B are at the same depth, predict the effect of declaration order. Add C:2.2 directly and then as a `dependencyManagement` entry; explain the difference between the two approaches.

**Exercise 3 — Maven BOM.** Create a simulated BOM managing versions C and D, and import it in `dependencyManagement`. Declare only C in `dependencies`. Explain why D does not automatically appear on the classpath.

**Exercise 4 — Maven Exclusion.** Suppose both A and B pull dependency X. Exclude X on A's edge, then redraw the graph. Does X still appear? Explain why disabling all transitive dependencies is not a safe default.

**Exercise 5 — Gradle `api` vs `implementation`.** Create two projects `:catalog-lib` and `:app` with `java-library`. Expose type `ResultPage` in the library's public API, then switch the dependency containing `ResultPage` between `implementation` and `api`. Observe `:app`'s `compileClasspath` and explain the difference.

**Exercise 6 — Gradle `dependencyInsight`.** Create simulated requirements A → C:1.4 and B → C:2.2, inspect `runtimeClasspath` and `dependencyInsight --dependency C`. Record the selected version, requested versions, and selection reason. Compare with Maven's algorithm.

**Exercise 7 — Constraints/Rich Versions.** Write a constraint `strictly("[2.2, 3.0[")` for C. Explain what happens if another dependency requires C:3.1 and metadata/constraints cannot both be satisfied. Do not use `force` before understanding the cause.

**Exercise 8 — Version Catalog vs Lockfile.** Create an alias for C:2.2 in `libs.versions.toml`; add another dependency requiring C:2.3. Observe the resolved version. Enable locking and analyze why a catalog and a lockfile do not replace each other.

**Exercise 9 — Binary Compatibility Error.** Create the three files `Formatter` v1, `Formatter` v2, and `Main` per section 19. Compile `Main` against v2, run against v1. Explain `NoSuchMethodError` and how to fix the dependency graph/runtime packaging instead of catching errors in application code.

**Exercise 10 — Dependency Scope and JPMS.** Take a library with `module-info.java`, distinguish `requires` from Maven `compile`/Gradle `implementation`. Describe a scenario where the build resolves the JAR successfully yet the module is missing from the runtime graph.

**Exercise 11 — Supply-Chain Safety.** Given a resolved graph where versions did not change yet the artifact checksum changed. Identify which tool should fail and explain why dependency locking, checksum verification, and SCA are three distinct mechanisms.

**Exercise 12 — Reviewing a Version-Bump PR.** Write a checklist for a PR that only changes C:2.2 → C:2.3: inspecting transitive graph, classpath, compatibility, release notes, vulnerability reports, lockfile, runtime image, and integration tests.

## 28. Code Review and Quick-Decision Checklist

### Scope and API

- [ ] Categorized compile/runtime/test for every direct dependency?
- [ ] Does Maven `provided` match classes actually supplied by the container/runtime?
- [ ] Is Gradle `api` only used when the public API needs types from that dependency?
- [ ] Does `implementation` properly hide compile dependencies from consumers while keeping them at runtime when needed?
- [ ] Are test-only and annotation-processing dependencies placed in the right configurations?
- [ ] Avoided deprecated Gradle `compile`/`testCompile` configurations?
- [ ] Understood that regular JARs and JPMS `requires` do not automatically bundle/download dependencies?

### Graph and Conflicts

- [ ] Inspected the **resolved graph** in the right module and right runtime/test configuration?
- [ ] Identified all branches requesting a conflicting module?
- [ ] Understood Maven nearest definition/tie-break vs. Gradle default conflict resolution?
- [ ] Reviewed `dependencyManagement`, BOMs, constraints, platforms, or rules?
- [ ] When `strictly`/`force` appears, is the compatibility reason documented and tested?
- [ ] When excluding a transitive dependency, verified no code still needs it?
- [ ] Distinguished version conflicts from duplicate classes, missing providers, JPMS, or bytecode errors?
- [ ] Tested for `NoSuchMethodError`/`NoClassDefFoundError` on the product's real runtime classpath?

### Reproducibility and Safety

- [ ] Confirmed build tool/JDK 27 version compatibility in the actual environment?
- [ ] Using lock state or appropriate management to prevent uncontrolled resolution changes?
- [ ] Checksums/signatures verified from trusted sources rather than blindly recording new hashes?
- [ ] Scanners/advisories updated and findings triaged by application impact?
- [ ] Final artifact/manifest/runtime image contains exact tested versions?
- [ ] Recorded dependency graph diffs, test results, and upgrade/exclusion decisions?
- [ ] Never disabled tests or transitive resolution merely to "turn the build green"?

### Quick Scope Selection Flowchart

```mermaid
flowchart TD
    A["Where is the component needed?"] --> B{"Tests only?"}
    B -- "Yes" --> T["Maven test / Gradle testImplementation"]
    B -- "No" --> C{"Runtime only?"}
    C -- "Yes" --> R["Maven runtime / Gradle runtimeOnly"]
    C -- "No" --> D{"Needed at main compile?"}
    D -- "No" --> X["Re-evaluate if dependency is truly needed?"]
    D -- "Yes" --> E{"Provided by runtime/container?"}
    E -- "Yes" --> P["Maven provided / Gradle compileOnly"]
    E -- "No" --> F{"Gradle library public API exposes type?"}
    F -- "Yes" --> API["Gradle api"]
    F -- "No" --> IMPL["Maven compile / Gradle implementation"]
```

This diagram is an **initial** decision guide. Special cases like `compileOnlyApi`, annotation processing, JPMS, conditional plugins, or complex runtime environments should be evaluated against the actual contract rather than applied mechanically.

## 29. Official References

### Apache Maven

- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes, transitive dependencies, nearest definition, dependency management, and BOM import.
- [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): displaying the resolved dependency graph and filter options.
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing the effective POM.
- [Maven Enforcer — dependencyConvergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): alerting on version conflicts in the dependency tree.
- [Maven Enforcer — requireUpperBoundDeps](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html): checking selected versions against transitive requirements.
- [Maven Compiler Plugin — compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): compiling Java and configuring `--release`/compiler options.

### Gradle

- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html): `api`, `implementation`, `compileOnly`, `runtimeOnly`, and test configurations.
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): declarable, resolvable, and consumable configurations.
- [Gradle — Dependency Constraints and Conflict Resolution](https://docs.gradle.org/current/userguide/dependency_constraints_conflicts.html): default version/capability conflicts and constraints.
- [Gradle — Declaring Versions and Ranges](https://docs.gradle.org/current/userguide/dependency_versions.html): `strictly`, `require`, `prefer`, `reject`, and version selection.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): BOM, `platform`, `java-platform`, and `enforcedPlatform`.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): aliases and centralizing declarations.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): saving resolved graph state.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): artifact checksums/signatures.
- [Gradle — Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): checking Gradle versions usable with Java 27 and toolchains.

### Java SE

- [Java SE 27 — `NoSuchMethodError`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/NoSuchMethodError.html): error when bytecode references a method absent at runtime.
- [Java SE 27 — `NoClassDefFoundError`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/NoClassDefFoundError.html): class definition error during linking/execution.
- [Java SE 27 — `UnsupportedClassVersionError`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/UnsupportedClassVersionError.html): bytecode/class file unsupported by the runtime.
- [Java SE 27 — `Module`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): readability relationships between named modules.

**Conclusion:** Dependency management in Java 27 is not just writing version numbers in a build file. **Scopes/configurations determine classpaths**, **the dependency graph reveals transitive requests**, and **resolution determines the final artifact selected**. Maven typically favors the definition nearest the root; Gradle by default favors higher versions in ordinary conflicts. Both still require intentional management/constraints/BOMs, runtime graph inspection, and integration tests to avoid API/binary mismatches. For critical releases, combine **version management**, **dependency locking**, **artifact verification**, and **vulnerability scanning** so builds are explainable, reproducible, and safe to operate.
