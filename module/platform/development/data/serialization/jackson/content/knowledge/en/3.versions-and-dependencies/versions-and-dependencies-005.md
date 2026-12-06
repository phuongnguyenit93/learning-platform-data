# Inspecting Transitive Dependencies in Framework-Based Applications

In a Java application using a framework, Jackson libraries rarely appear solely because the development team directly declared `jackson-databind`. A starter, extension, or integration library can pull Jackson in across multiple dependency levels. Dependencies introduced this way are called **transitive dependencies**.

When the application runs, the actual Jackson version is the result of Maven or Gradle dependency resolution combined with the framework's version management rules. Therefore, to know which Jackson version an application is using, you need to inspect the dependency graph for the right module and the right classpath, trace the path pulling the library in, and identify which rule selected the final version.

## 1. How do transitive dependencies appear?

Suppose an application uses a web framework and declares a starter:

```text
my-application
└── web-starter
    └── json-integration
        └── jackson-databind
            ├── jackson-core
            └── jackson-annotations
```

The application only declares `web-starter`, yet the graph may contain `json-integration`, `jackson-databind`, `jackson-core`, and `jackson-annotations`. The libraries on those lower branches are transitive dependencies of the application.

In the Jackson 2.x ecosystem, common artifacts include:

| Artifact | Role |
|---|---|
| `com.fasterxml.jackson.core:jackson-core` | Token-level JSON reading/writing API, parser, and generator. |
| `com.fasterxml.jackson.core:jackson-annotations` | Annotations such as `@JsonProperty`, `@JsonIgnore`, and `@JsonCreator`. |
| `com.fasterxml.jackson.core:jackson-databind` | Mapping JSON to Java objects and providing the tree model via `ObjectMapper`, `JsonNode`. |
| `com.fasterxml.jackson.datatype:jackson-datatype-jsr310` | Support for Java Time date/time types such as `LocalDate` and `Instant`. |
| `com.fasterxml.jackson.datatype:jackson-datatype-jdk8` | Support for certain Java 8 types such as `Optional`. |
| `com.fasterxml.jackson.module:jackson-module-parameter-names` | Support for obtaining constructor parameter names in appropriate cases. |
| `com.fasterxml.jackson.module:jackson-module-kotlin` | Integration between Jackson and Kotlin. |
| `com.fasterxml.jackson.dataformat:jackson-dataformat-yaml` | Reading and writing YAML through the Jackson ecosystem. |

Not every application needs all of the artifacts above. A framework or starter may select a subset of modules depending on the features it provides. When inspecting, distinguish artifacts declared directly by the application from artifacts pulled in via another dependency.

### 1.1. Direct dependency vs. transitive dependency

- **Direct dependency:** appears directly in the `dependencies` section of the module being examined.
- **Transitive dependency:** pulled in by a declaration in a direct dependency or another transitive dependency.

Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
```

In this example, the web starter is a direct dependency. The JSON libraries declared by the starter or its underlying components can be transitive dependencies. Exact paths depend on the Spring Boot version and build configuration; do not infer versions or artifact lists from the starter name alone.

With Gradle, the meaning is the same:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
}
```

`implementation` is the dependency declared directly by the module. Libraries required by the starter appear in child branches of the resolved graph.

### 1.2. Why inspect the right classpath?

A project can have multiple dependency sets:

- `compileClasspath`: dependencies used for compiling main source code.
- `runtimeClasspath`: dependencies needed when running the application.
- `testCompileClasspath` or the corresponding test compile classpath in the build tool: dependencies used for compiling tests.
- `testRuntimeClasspath`: dependencies needed when running tests.

Exact configuration names depend on the build tool and plugins. A library may appear in tests without being present in the application's runtime, or vice versa. If the goal is to find the Jackson version the deployed application actually uses, prioritize inspecting the runtime classpath of the right module.

In multi-module applications, running a command at the root may display graphs for multiple modules or only the current project depending on the command and configuration. Identify the module containing the application under investigation, then specify the module/configuration when the tool supports it.

## 2. Inspecting the dependency graph with Maven

The Maven Dependency Plugin provides the `dependency:tree` goal to display dependencies in a parent-child structure. This is usually the best starting point when tracing the path by which Jackson enters an application.

### 2.1. Viewing the full dependency tree

In the directory containing `pom.xml`, run the Maven Wrapper if the project provides one:

```bash
./mvnw dependency:tree
```

On Windows, you can use:

```powershell
./mvnw.cmd dependency:tree
```

If the project does not have a wrapper, use the installed `mvn` command:

```bash
mvn dependency:tree
```

The output has the following general form:

```text
com.example:orders-service:jar:1.0.0
\- org.springframework.boot:spring-boot-starter-web:jar:<version>:compile
   \- org.springframework.boot:spring-boot-starter-json:jar:<version>:compile
      \- com.fasterxml.jackson.core:jackson-databind:jar:<version>:compile
         +- com.fasterxml.jackson.core:jackson-annotations:jar:<version>:compile
         \- com.fasterxml.jackson.core:jackson-core:jar:<version>:compile
```

This is an illustrative diagram, not a fixed tree across all framework versions. Read your project's actual output to see the direct parent dependency and the versions Maven selected.

Each line displays artifact coordinates and scope. Maven coordinates typically follow:

```text
groupId:artifactId:type:version:scope
```

Tracing the branch from the project down to `jackson-databind` reveals which component brought Jackson into the graph. From `jackson-databind`, continue inspecting its dependencies such as `jackson-core` and `jackson-annotations`.

### 2.2. Filtering specifically for Jackson

When the tree is too long, filter by the artifact being investigated:

```bash
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

This command focuses on `jackson-databind`. You can change the artifact to check other modules, for example:

```bash
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-core
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-annotations
```

To inspect Jackson modules across multiple groups, run the full tree and search for lines containing `com.fasterxml.jackson`, or use a multi-coordinate filter according to the syntax supported by the Maven Dependency Plugin version in use. Filtering by a single specific artifact is usually easier to read when investigating a conflict.

### 2.3. Showing versions omitted due to conflicts

Maven can encounter the same artifact with different versions across different branches. Use `-Dverbose` to additionally show dependencies omitted during mediation:

```bash
./mvnw dependency:tree -Dverbose -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

Illustrative output:

```text
com.example:orders-service:jar:1.0.0
+- com.example:legacy-client:jar:1.0.0:compile
|  \- com.fasterxml.jackson.core:jackson-databind:jar:2.x.a:compile
\- org.springframework.boot:spring-boot-starter-json:jar:<version>:compile
   \- com.fasterxml.jackson.core:jackson-databind:jar:2.x.b:compile
      \- (com.fasterxml.jackson.core:jackson-databind:jar:2.x.a:compile - omitted for conflict with 2.x.b)
```

The versions `2.x.a` and `2.x.b` here are illustrative placeholders only. What to observe is:

- How many paths request the same artifact.
- Which version is kept in the final graph.
- Which version is omitted due to conflict.
- Which branch declares the selected version.

Maven generally applies the **nearest definition** rule: a dependency on a shorter path takes precedence. If paths have the same depth, declaration order can decide the outcome. Dependencies declared directly in the project typically have an advantage by sitting at the nearest depth. `dependencyManagement` can govern the version used for dependencies in the graph, so path depth alone cannot explain every outcome.

### 2.4. Checking versions managed by a BOM or parent POM

Frameworks often provide a BOM (Bill of Materials) to manage a compatible set of library versions. With Spring Boot, `spring-boot-dependencies` is the BOM managing many dependencies, including Jackson libraries matching the corresponding Spring Boot version.

If the project uses the Spring Boot parent, the parent section may look like:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>${spring-boot.version}</version>
    <relativePath/>
</parent>
```

This parent supplies dependency management and Spring Boot's default build settings. With it, a dependency declared without a version can still receive a version from dependency management.

If not using a parent, the project can import the BOM inside `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

To inspect the effective POM after inheriting the parent, importing BOMs, and applying profiles, run:

```bash
./mvnw help:effective-pom -Doutput=target/effective-pom.xml
```

Search for `jackson-databind`, `jackson-core`, `jackson-annotations`, and related modules in `effective-pom.xml`. The `dependencyManagement` section shows the managed versions after Maven merges configurations.

Distinguish two concepts:

- `dependencyManagement` manages versions, scopes, or dependency details when a dependency is declared or pulled in; it does not automatically add every listed dependency to the classpath.
- `dependencies` declares the dependencies the module actually needs. A dependency may be added directly or appear transitively via another dependency.

### 2.5. Distinguishing scopes

Maven has scopes such as `compile`, `provided`, `runtime`, `test`, and `system`. Scope affects which classpath a dependency appears on and whether it gets packaged. Therefore, an artifact appearing in the dependency tree does not guarantee it is present in the final runtime environment.

To focus on dependencies needed at runtime, you can use:

```bash
./mvnw dependency:tree -Dscope=runtime
```

If the result differs from the default tree, verify whether the difference comes from scope before concluding that a dependency has disappeared.

## 3. Inspecting the dependency graph with Gradle

Gradle provides the `dependencies` task to print the dependency graph of a configuration and `dependencyInsight` to explain why a dependency was selected.

### 3.1. Viewing runtimeClasspath

In the project directory containing `gradlew`, run:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

On Windows:

```powershell
./gradlew.bat dependencies --configuration runtimeClasspath
```

Illustrative output:

```text
runtimeClasspath
\--- org.springframework.boot:spring-boot-starter-web:<version>
     \--- org.springframework.boot:spring-boot-starter-json:<version>
          \--- com.fasterxml.jackson.core:jackson-databind:<selected-version>
               +--- com.fasterxml.jackson.core:jackson-annotations:<selected-version>
               \--- com.fasterxml.jackson.core:jackson-core:<selected-version>
```

The `+---` and `\---` symbols represent branches in the graph. Gradle can also display requested and selected versions, e.g., `requested -> selected`, or indicators related to constraints and conflict resolution.

If another classpath needs investigation, change the configuration:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

Choose the configuration matching your question. When investigating errors that occur only at application startup, `runtimeClasspath` is usually more informative than `testRuntimeClasspath`.

### 3.2. Using dependencyInsight to understand why a version was selected

`dependencyInsight` focuses on a single dependency and explains the request paths as well as the reason for version selection:

```bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

For example, the output can show that a version was selected due to conflict resolution, a dependency constraint, a platform, or another rule in the build. Exact details depend on the graph and Gradle version.

You can run it separately for core artifacts:

```bash
./gradlew dependencyInsight --dependency jackson-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jackson-annotations --configuration runtimeClasspath
```

Read the output in order:

1. Confirm the configuration being inspected.
2. Identify the module and final selected version.
3. Look for dependencies requesting other versions.
4. Read the selection reason to see whether the version was chosen via conflict resolution, constraint, platform, rule, or direct declaration.
5. Trace paths back to root dependencies or framework starters.

Gradle generally resolves module version conflicts by selecting a suitable version according to its resolution rules; this behavior differs from Maven's nearest definition rule. Therefore, do not apply Maven explanations to Gradle output.

### 3.3. Checking dependency constraints and platforms

Gradle can manage versions via platforms or constraints. A platform contains dependency constraints, typically used to align versions of a group of libraries.

Example declaring the Jackson BOM directly in Gradle:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:<jackson-version>"))

    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
```

`<jackson-version>` is a placeholder; use a version selected and verified for compatibility with the project's framework. When the platform supplies constraints, corresponding dependencies do not need separate versions specified.

In Spring Boot applications, dependency versions are usually already managed by Spring Boot's BOM via the dependency management plugin or a native Gradle platform. If the project already uses that mechanism, inspect the active BOM before adding a separate Jackson BOM. Two version managers can produce results different from the original intent.

Example with a native platform when the project actively manages the Spring Boot BOM:

```kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:<boot-version>"))
    implementation("org.springframework.boot:spring-boot-starter-web")
}
```

If the Spring Boot Gradle plugin and dependency management plugin already apply the BOM per project setup, do not redeclare it just to inspect versions. Read `build.gradle` or `build.gradle.kts` and `dependencyInsight` output to confirm the active mechanism.

## 4. Understanding the framework's role in selecting Jackson versions

Frameworks typically aim to supply a set of dependencies tested together. Therefore, a framework starter or BOM may manage Jackson versions on behalf of individual application modules.

### 4.1. A starter is not a Jackson version

When declaring a starter, the application selects a group of framework features. The starter may bring in a JSON integration module, which in turn depends on Jackson. The selected Jackson version also depends on dependency management and other dependencies across the entire graph.

Consequently, the following statements are insufficient to determine the actual version:

- Knowing only the starter name.
- Knowing only the `jackson-databind` version in another build file.
- Looking only at the version written inside a child library.
- Inspecting only `compileClasspath` when the error happens at runtime.

Inspect the resolved graph of the module running the application.

### 4.2. Framework BOM and Jackson BOM

A BOM is a POM or platform aggregating version management rules. A framework BOM typically manages many libraries across an ecosystem; the Jackson BOM manages artifacts within the Jackson ecosystem.

In a framework-based application, prefer understanding and using the dependency management mechanism recommended by the framework. For instance, if Spring Boot manages Jackson via `spring-boot-dependencies`, manually overriding `jackson-databind` alone can put other Jackson modules or integrating libraries out of the version set tested by the framework.

If Jackson needs to be upgraded for a specific requirement, determine upfront:

- Which framework version and BOM manage dependencies.
- Which Jackson artifacts appear in the runtime graph.
- Whether the framework provides a supported property or override mechanism.
- Whether all related Jackson modules are version-aligned.
- Whether other integration libraries are compatible with the new version.

Do not upgrade a single artifact simply to the latest version number found. With Jackson 2.x, using an appropriate BOM keeps Jackson artifacts in a consistent version set.

## 5. Identifying conflicts and signs of version skew

A dependency graph can contain multiple version requests for the same artifact. Build tools usually resolve conflicts and select one version, yet a successful build does not prove all components are compatible at runtime.

### 5.1. Common signs

- Maven displays `omitted for conflict with ...` lines in the verbose tree.
- Gradle displays `requested -> selected` or selection reasons in `dependencyInsight`.
- `jackson-databind`, `jackson-core`, and `jackson-annotations` are managed by different version sources.
- The application compiles yet hits `NoSuchMethodError`, `NoClassDefFoundError`, or linkage errors at runtime.
- A required Jackson module is missing from the runtime classpath.
- Test results differ from the packaged application because test runtime and application runtime have different graphs.

These signs help narrow down the issue, though each exception can also stem from classloaders, packaged artifacts, or actual versions in the deployment environment. Cross-check the graph against the contents of the deployed artifact.

### 5.2. Inspecting the full artifact group, not just databind

An error surfacing in `ObjectMapper` can involve `jackson-core`, `jackson-annotations`, or a datatype module. Thus, in addition to `jackson-databind`, check the core artifacts and modules the application actually uses.

For example, if a DTO contains `LocalDate` or `Instant`, the application may need `jackson-datatype-jsr310` and proper module registration. Seeing `jackson-databind` in the graph does not automatically prove every data type has its corresponding support module.

### 5.3. Build graph vs. deployment contents

The dependency graph describes the build's resolution result. In some environments, the actual classpath is also influenced by packaging, application servers, plugin systems, container images, or custom classloaders.

For a Spring Boot executable JAR, you can inspect the packaged library list with:

```bash
jar tf build/libs/application.jar
```

Or with Maven:

```bash
jar tf target/application.jar
```

Look for files under `BOOT-INF/lib/` to see the libraries packaged inside the executable JAR. Filenames usually contain the artifact and version. For WARs or applications running in an application server, check the packaging layout and the server's classloader rules; libraries provided by the server can affect the actual classpath.

## 6. Adjusting dependencies after identifying the cause

Modify dependencies only after knowing which artifacts are pulled in, which paths request which versions, and how the framework manages versions.

### 6.1. Prefer the framework's version management mechanism

If the application uses the Spring Boot parent or BOM, it is usually best to let the BOM manage Jackson versions. Direct dependencies can omit versions:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

This is an example of declaring a dependency when dependency management already supplies the version. Do not remove versions in a project unless it has a parent, BOM, or equivalent management mechanism.

If the framework does not manage Jackson, you can import the Jackson BOM in Maven:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>${jackson.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Then declare the needed Jackson modules without repeating versions on each dependency. When the framework already has its own BOM, check how the framework supports overrides before adding another BOM.

### 6.2. Avoid declaring scattered versions per module

For example, avoid managing individual artifacts independently when they belong to the same version set:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>...</version>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-core</artifactId>
    <version>...</version>
</dependency>
```

Manually specifying versions across multiple modules easily creates skew when one module is updated while another is left behind. A BOM or centralized dependency management reduces this risk.

### 6.3. Using exclusions when a branch genuinely does not need a dependency

Maven allows excluding a transitive dependency along a specific edge:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>${legacy-client.version}</version>
    <exclusions>
        <exclusion>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

In Gradle:

```kotlin
dependencies {
    implementation("com.example:legacy-client:<version>") {
        exclude(group = "com.fasterxml.jackson.core", module = "jackson-databind")
    }
}
```

An exclusion only affects the configured branch. If another dependency still requires `jackson-databind`, the artifact can continue appearing in the graph. After excluding, re-run the dependency tree to confirm the result.

Do not exclude `jackson-core` or `jackson-annotations` merely because they appear multiple times in the tree. These are foundational dependencies of Jackson Databind. Improper exclusions can leave the application missing classes or methods at runtime.

### 6.4. Limit global version forcing before understanding the graph

Maven can use dependency management to control versions; Gradle can use constraints, platforms, resolution strategies, or `force`. Global version-forcing techniques can resolve an immediate conflict yet also break compatibility assumptions of frameworks or other libraries.

Before forcing a version, identify why the change is needed and inspect the entire related artifact group. After making the edit, re-run `dependency:tree` or `dependencyInsight` to prove the graph selected the desired version. Next, verify building and running the application in the target configuration.

## 7. Practical investigation workflow

When a framework application hits a Jackson-related error or you need to know where Jackson is pulled in from, follow this sequence:

1. **Identify the application module.** Locate the module containing the entry point or the module packaged for deployment.
2. **Identify the build tool.** Read the module's `pom.xml`, `build.gradle`, or `build.gradle.kts` and relevant parent/plugin configurations.
3. **Select the runtime graph.** With Maven, run `dependency:tree`; with Gradle, run `dependencies --configuration runtimeClasspath`.
4. **Locate Jackson artifacts.** Find `jackson-databind`, `jackson-core`, `jackson-annotations`, and any datatype/dataformat modules in use.
5. **Trace the path.** Identify which starter, framework integration, or library introduces each artifact.
6. **Find the selected version.** Use Maven `-Dverbose` or Gradle `dependencyInsight` to understand conflicts and selection reasons.
7. **Check dependency management.** Inspect the active parent POM, imported BOMs, Gradle platforms, and constraints.
8. **Compare Jackson modules.** Confirm related artifacts are aligned under the intended version management mechanism.
9. **Inspect the deployment package if needed.** Cross-check the runtime graph against the JAR/WAR or real environment classpath.
10. **Adjust intentionally and re-verify.** Prefer the framework's version management mechanism; use exclusions or overrides only after identifying the root cause.

### Quick lookup command table

| Purpose | Maven | Gradle |
|---|---|---|
| View dependency graph | `./mvnw dependency:tree` | `./gradlew dependencies --configuration runtimeClasspath` |
| Find an artifact | `./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind` | `./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath` |
| View conflicts | `./mvnw dependency:tree -Dverbose` | `dependencyInsight` and read selection reason |
| Check runtime | `./mvnw dependency:tree -Dscope=runtime` | `dependencies --configuration runtimeClasspath` |
| View effective version config | `./mvnw help:effective-pom` | Inspect platforms, constraints, and `dependencyInsight` output |

## 8. Common misconceptions

**"I didn't declare Jackson, so the application doesn't use Jackson."** Incorrect. A starter or integration library can bring Jackson in as a transitive dependency. Only the dependency graph reveals the actual outcome.

**"The version in a child dependency is the version the application runs."** Not necessarily. Maven and Gradle both have conflict resolution and version management mechanisms. A version requested on one branch may not be the version ultimately selected.

**"Having `jackson-databind` means every Jackson module is present."** Incorrect. Modules such as Java Time, Kotlin, or YAML are separate artifacts and only appear if the dependency graph includes them.

**"A successful build proves there are no runtime conflicts."** Insufficient. Linkage errors or classloader differences may appear only at runtime or when deployed to a specific environment.

**"Excluding a Jackson version from one branch removes it from the entire application."** Not necessarily. Another dependency may still request the same artifact; exclusions typically apply only to the branch declaring them.

**"Every framework pulls in the same Jackson tree."** Incorrect. The graph depends on framework version, starters, plugins, BOMs, configuration, and other direct dependencies of the application.

## Conclusion

Inspecting transitive dependencies means reading the graph resolved by Maven or Gradle, tracing the path introducing Jackson, and identifying the framework's version management rules. Maven `dependency:tree` and `help:effective-pom`, alongside Gradle `dependencies` and `dependencyInsight`, provide the evidence needed to understand the runtime classpath. Once the graph is clear, align Jackson modules using an appropriate BOM or dependency management, and adjust exclusions/overrides only when there is a specific reason.
