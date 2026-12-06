# Determining the Jackson Version Line and API Scope in Use

Choosing Jackson for a Java application is not just picking a version number and adding the `jackson-databind` dependency. A project may receive Jackson transitively from a framework, HTTP library, or starter; the `core`, `databind`, `annotations`, datatype, and dataformat modules also have version lifecycles that must be kept compatible. Therefore, two separate questions need to be answered: **which Jackson version line is the application running on**, and **which Jackson APIs/modules does the application actually need**.

These two questions are related but not identical. The version line determines the API baseline, compatibility, and runtime requirements. The API scope determines which parts of the Jackson ecosystem are brought into the application, called directly in source code, or used indirectly via a framework. Identifying both correctly helps avoid dependency conflicts, accidental major version upgrades, pulling in unnecessary modules, and depending on APIs that the deployment environment does not provide.

## 1. Distinguishing version line, artifact version, and API scope

When reading a dependency, separate the following concepts:

| Concept | Meaning | Illustrative example |
|---|---|---|
| Version line | Release group sharing the same major version and primary compatibility rules. | Jackson 2.x or Jackson 3.x. |
| Major version | Boundary that may contain incompatible changes in APIs, packages, or runtime requirements. | Moving from 2.x to 3.x. |
| Minor version | Release adding or changing features within a major line. | A newer 2.y version in the 2.x line. |
| Patch version | Bug fix or minor update within a minor release. | A 2.y.z version. |
| Artifact | A separately packaged and released library. | `jackson-core`, `jackson-databind`. |
| Dependency coordinates | Artifact identifier in the build system. | `groupId:artifactId:version` in Maven. |
| API surface | Packages, classes, methods, and modules used by the application. | `ObjectMapper`, `JsonParser`, `JsonNode`, Java Time module. |
| Dependency graph | All direct and transitive dependencies after the build tool resolves versions. | Jackson pulled in by the application and other libraries. |

An application may declare `jackson-databind` directly while simultaneously receiving `jackson-core` from another dependency. Looking only at the initial declaration file does not tell you which exact version ends up on the classpath. Only the resolved dependency graph serves as the basis for determining the effective version.

## 2. Two major version lines to distinguish

Jackson 2.x is the line widely used across many existing Java applications and framework ecosystems. Jackson 3.x is a new major line with changes that should be treated as an intentional migration.

### 2.1. Jackson 2.x

In the 2.x line, common packages have the `com.fasterxml.jackson` prefix, for example:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.annotation.JsonProperty;
```

Common artifacts have group IDs under `com.fasterxml.jackson.*`:

| Purpose | Common artifact in the 2.x line |
|---|---|
| JSON streaming | `com.fasterxml.jackson.core:jackson-core` |
| Databinding and tree model | `com.fasterxml.jackson.core:jackson-databind` |
| Annotations | `com.fasterxml.jackson.core:jackson-annotations` |
| Java 8 datatype | `com.fasterxml.jackson.datatype:jackson-datatype-jdk8` |
| Java Time | `com.fasterxml.jackson.datatype:jackson-datatype-jsr310` |
| Kotlin | `com.fasterxml.jackson.module:jackson-module-kotlin` |
| YAML | `com.fasterxml.jackson.dataformat:jackson-dataformat-yaml` |

Minor releases within the same major line can still add APIs or change behavior in certain cases. Therefore, you should not assume that every 2.x version has every method appearing in the documentation of a newer 2.x release. If the source code calls a new API, the actual version in the dependency graph must provide that API.

Applications using a framework should generally start from the dependency management provided by the framework. The framework may be tested against a specific set of Jackson versions; upgrading an artifact individually can create a combination that the framework has not verified.

### 2.2. Jackson 3.x

Jackson 3.x is a major change. Changing the version number from 2 to 3 should not be treated as a routine patch upgrade. The new line changes Java requirements, packages, and several APIs/module structures. Jackson 3 requires Java 17 or later; applications with an older runtime cannot simply swap dependencies to use this line.

Core and databind packages in the 3.x line use the `tools.jackson.*` namespace, for example:

```java
import tools.jackson.core.JsonParser;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.JsonNode;
```

Artifact coordinates also move to the new group ID namespace for the 3.x line. For example, the databind dependency looks like:

```text
tools.jackson.core:jackson-databind:<version-3.x>
```

Do not assume that simply replacing the group ID makes the entire codebase compatible. Check the migration guide and Javadoc for the exact version of each API, module, and annotation in use. Some extension modules may have separate release schedules or support levels; confirm that the specific module already has a release compatible with the 3.x line the project plans to adopt.

When migrating majors, check all of the following simultaneously:

- JDK version in build, test, and production environments.
- Package imports in source code, annotations, and custom serializers/deserializers.
- APIs that were renamed, changed signatures, or removed.
- Corresponding artifact coordinates and BOM.
- Datatype/dataformat modules and Jackson-integrating libraries.
- Whether the framework or starter supports the 3.x line in the version being used.
- JSON contract tests, especially for null, enums, dates/times, polymorphic types, and unknown fields.

### 2.3. Do not arbitrarily mix the two major lines

Jackson 2.x and 3.x have different namespaces and dependency coordinates. An application can accidentally pull both lines onto the classpath through different libraries. That does not mean they automatically substitute for one another: a library compiled against 2.x packages/APIs still requires the corresponding 2.x classes, while source code using 3.x APIs requires the 3.x artifacts.

If both lines appear in the dependency graph, identify which library brings each line in, which APIs are actually called, and whether the framework intentionally supports them side by side. Do not try to fix it by forcing all artifacts to the same version string when they belong to two different coordinate systems and namespaces.

## 3. How to read a Jackson dependency

With Maven, a dependency has three main identifying components:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.x.y</version>
</dependency>
```

- `groupId` indicates the publishing group and typically helps identify the artifact line.
- `artifactId` identifies the specific module, such as databinding or streaming.
- `version` specifies the release of that artifact.

With Gradle, the equivalent notation typically looks like:

```kotlin
implementation("com.fasterxml.jackson.core:jackson-databind:2.x.y")
```

Do not simply search for the string `jackson` in a build file and conclude which version the application uses. You need to inspect directly declared dependencies, dependencies inherited from a parent/BOM, dependencies added by plugins or frameworks, and the final resolution result of the build tool.

## 4. Determining the actual version in Maven

### 4.1. Viewing the dependency tree

Run from the project directory containing `pom.xml`:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson
```

For projects with dependencies in the new namespace, broaden the filter to view artifacts related to `tools.jackson`:

```bash
mvn dependency:tree -Dincludes=tools.jackson
```

The dependency tree shows the dependency path. Structurally, for example:

```text
application
+- framework-starter
|  \- jackson-databind:2.x.y
|     +- jackson-core:2.x.y
|     \- jackson-annotations:2.x.y
\- another-library
   \- jackson-core:2.a.b
```

This example illustrates a situation with differing version requests. The version selected by Maven depends on mediation rules, declaration position, and `dependencyManagement`. Read both the dependency branch and the final resolved version in the output, not just the direct declaration line.

### 4.2. Viewing the effective POM

Parent POMs, profiles, and BOMs can alter versions compared to what is visible in `pom.xml`. You can export the POM after Maven applies all configurations:

```bash
mvn help:effective-pom
```

In the effective POM, search for `jackson-bom`, `jackson-databind`, and related Jackson artifacts. If the project has multiple Maven modules, run the command in the right module or from the reactor root with appropriate options so you do not read the dependency graph of a different module.

### 4.3. Understanding the role of `dependencyManagement`

`dependencyManagement` manages versions and metadata for dependencies when those dependencies are declared in a module. It does not automatically add every managed artifact to the classpath.

Example of importing the Jackson BOM in Maven:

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

<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

In this example, the BOM manages versions for artifacts belonging to the corresponding Jackson release set; the `jackson-databind` dependency still needs to be declared in `<dependencies>` to be included in the project. Using a BOM keeps modules from the same release set aligned to a published version set.

If the project uses Jackson 3, use the BOM and artifact coordinates from the corresponding 3.x line. Do not use a 2.x BOM to manage 3.x artifacts or vice versa.

## 5. Determining the actual version in Gradle

### 5.1. Viewing the dependency graph

With Gradle, inspect the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

To focus on a single dependency:

```bash
./gradlew dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

`dependencyInsight` is useful because it shows where the dependency was requested from and why that version was selected. If the application runs under a different configuration, such as test runtime or a separate source set, check that exact configuration.

### 5.2. Using a platform to align versions

With Jackson 2.x, Gradle can import the BOM as a platform:

```kotlin
dependencies {
    implementation(platform("com.fasterxml.jackson:jackson-bom:$jacksonVersion"))
    implementation("com.fasterxml.jackson.core:jackson-databind")
    implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
}
```

With Jackson 3.x, use the BOM and group ID corresponding to the 3.x line:

```kotlin
dependencies {
    implementation(platform("tools.jackson:jackson-bom:$jacksonVersion"))
    implementation("tools.jackson.core:jackson-databind")
}
```

The examples use the `jacksonVersion` variable to represent a centralized version management source. Choose a BOM version verified for the project's framework and JDK. Do not copy an illustrative version into every project while ignoring existing dependency management.

Gradle may select a version different from the originally requested version due to conflict resolution, constraints, platforms, resolution rules, or dependency substitution. Therefore, the build file only shows what was requested; the dependency report shows the result.

## 6. BOMs and principles for aligning modules

Jackson consists of many separately released artifacts. A project may need `jackson-databind`, `jackson-dataformat-yaml`, and `jackson-datatype-jsr310`. These modules have compatibility relationships with Jackson's foundational components. Declaring each version independently easily creates mismatched combinations.

Example of a configuration that is hard to control:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.x.a</version>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-core</artifactId>
        <version>2.x.b</version>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.datatype</groupId>
        <artifactId>jackson-datatype-jsr310</artifactId>
        <version>2.x.c</version>
    </dependency>
</dependencies>
```

The suffixes `a`, `b`, `c` merely represent different versions. This configuration might run or might fail depending on the specific APIs and modules, but it makes compatibility unpredictable. A BOM reduces that risk by providing an aligned set of versions.

Some practical principles:

1. Choose a BOM matching the right major line.
2. Let the BOM manage versions of Jackson artifacts within its scope.
3. Only specify an individual version when there is a clear reason and the impact on the dependency graph has been checked.
4. Align datatype and dataformat modules as well, not just `core` and `databind`.
5. Verify the final result with a dependency tree or `dependencyInsight`.

A BOM does not replace choosing modules. It only manages versions for declared modules; unused artifacts do not need to be added just because the BOM manages them.

## 7. Determining the API scope the application needs

Not every application using Jackson needs the entire ecosystem. The scope should be determined from the source code, data contracts, and features that actually run.

### 7.1. `jackson-core`: token-level JSON reading and writing

`jackson-core` provides the streaming API:

- `JsonFactory` creates parsers and generators.
- `JsonParser` reads tokens from JSON.
- `JsonGenerator` emits JSON tokens.
- `JsonToken` represents the type of token currently being read.

If an application only needs to traverse large data sequentially or control JSON emission directly, the core API can be the primary direct API. Core does not provide full object databinding like `ObjectMapper`.

Core scope example:

```java
try (JsonParser parser = jsonFactory.createParser(inputStream)) {
    while (parser.nextToken() != null) {
        JsonToken token = parser.currentToken();
        // Process the token according to the application's data structure.
    }
}
```

### 7.2. `jackson-databind`: object mapping and tree model

`jackson-databind` provides the common high-level APIs:

- `ObjectMapper`: facade for reading and writing objects.
- `ObjectReader` and `ObjectWriter`: per-operation read/write configurations.
- `JsonNode`, `ObjectNode`, `ArrayNode`: tree model.
- Serializers/deserializers and type conversion mechanisms.
- `JavaType` and `TypeReference`: representing generic types.

If an application converts DTOs to JSON or JSON to DTOs, databind is usually the primary dependency. When using databind, required foundational dependencies are typically pulled in transitively. However, if application source code directly imports classes from another artifact, consider declaring that artifact directly to reflect the dependencies the source code actually uses.

### 7.3. `jackson-annotations`: metadata on models

Annotations describe how Java properties correspond to JSON, for example:

- `@JsonProperty`: property name.
- `@JsonIgnore`: ignore a property.
- `@JsonCreator`: how to construct an object.
- `@JsonAlias`: alternative names when reading.
- `@JsonFormat`: representation format in supported cases.
- `@JsonInclude`: rules for including values in JSON.

If application models directly attach Jackson annotations, annotations are part of the compile-time API that the source code depends on. When upgrading majors, check the package and artifact providing the corresponding annotations; do not replace imports wholesale based solely on group ID names.

### 7.4. Datatype modules

Datatype modules add mapping support for Java types outside the basic set or requiring specialized rules.

| Common module | Usage scope |
|---|---|
| `jackson-datatype-jdk8` | Certain Java 8 types such as `Optional`. |
| `jackson-datatype-jsr310` | Date/time types in `java.time`. |
| `jackson-module-parameter-names` | Uses constructor parameter names when corresponding metadata is available and configured. |
| `jackson-module-kotlin` | Mapping support for Kotlin classes, constructors, and data types. |

Only register a module when the application has data types or mapping rules that require it. With frameworks, modules may be auto-discovered or registered via integration configuration; understand the framework's mechanism to avoid duplicate registration or omissions.

### 7.5. Dataformat modules

Jackson has modules for working with data formats beyond JSON, such as YAML, XML, CSV, or CBOR. They extend reading/writing for the respective format and may bring their own dependencies.

For example, if an application only accepts and returns JSON, do not add YAML or XML modules just because they belong to the same Jackson ecosystem. If the application needs YAML, check the `jackson-dataformat-yaml` version, its accompanying YAML parser dependency, and compatibility with core/databind of the line in use.

### 7.6. Integration or optimization modules

Some modules support specific frameworks, languages, performance optimizations, or specialized data types. Before adding one, determine what requirement it solves, whether it is needed at compile-time or runtime, which major line it is compatible with, and whether the framework already manages it.

## 8. Direct dependencies and transitive dependencies

A direct dependency is one declared in the application's build file. A transitive dependency is pulled in by another dependency.

For example:

```text
Application
  |
  +-- framework-starter
  |      |
  |      +-- jackson-databind
  |      +-- jackson-core
  |      +-- jackson-annotations
  |
  +-- application-module
         |
         +-- jackson-datatype-jsr310
```

If an application only invokes `ObjectMapper` via a starter, the framework may already provide databind and configure the mapper. If the application's source code directly uses `JsonParser`, `JsonNode`, or annotations, the dependency graph must provide those APIs on the compile classpath.

A useful rule is to directly declare the artifacts that application source code or configuration directly depends on, while avoiding redeclaring dependencies managed solely by the framework if the project has clear dependency management conventions. What matters is that dependency declarations reflect proper responsibility boundaries and effective versions remain centrally managed.

Do not remove a dependency just because it does not appear in Java imports. A framework may discover a module via service loader, runtime configuration, or reflection. Before removing one, verify indirect usage as well.

## 9. Frameworks and the application's BOM

Java frameworks often provide their own dependency management. A starter can bring Jackson in without the project declaring a specific version. In that case, the Jackson version is part of the dependency set chosen and tested by the framework.

When using Spring Boot or a similar framework:

1. Identify the framework version first.
2. Check the BOM or dependency management the framework uses.
3. Inspect the actual Jackson version on the runtime classpath.
4. Only override Jackson when there is a clear technical reason, such as needing a bug fix or new API.
5. When overriding, verify compatibility across Jackson modules and the framework, then run serialization/deserialization integration tests.

Do not mix a framework BOM with an independent Jackson BOM without understanding precedence rules. Maven can apply `dependencyManagement` from multiple sources depending on declaration order and inheritance structure; Gradle can resolve platforms, constraints, and rules. The outcome must be confirmed via the project's own dependency report.

## 10. Inspecting APIs used in source code

To determine the API scope, search for the Jackson packages and classes imported or referenced in the source code. You can search by category:

| Search group | Example classes/packages |
|---|---|
| Core streaming | `JsonFactory`, `JsonParser`, `JsonGenerator`, `JsonToken` |
| Databinding | `ObjectMapper`, `ObjectReader`, `ObjectWriter`, `JsonSerializer`, `JsonDeserializer` |
| Tree model | `JsonNode`, `ObjectNode`, `ArrayNode` |
| Annotations | `JsonProperty`, `JsonCreator`, `JsonIgnore`, `JsonFormat` |
| Datatype | `JavaTimeModule`, `Jdk8Module`, Kotlin module |
| Dataformat | YAML, XML, CSV, CBOR factory/parser/generator |

Example using `rg` in a repository:

```bash
rg -n "com\.fasterxml\.jackson|tools\.jackson" --glob "*.java" --glob "*.kt"
```

Also search in build and configuration files:

```bash
rg -n "jackson|Jackson" --glob "pom.xml" --glob "*.gradle" --glob "*.gradle.kts" --glob "*.yml" --glob "*.yaml" --glob "*.properties"
```

Import search results only reflect APIs called directly in the scanned source. They do not cover XML configuration, reflection, service loaders, framework auto-configuration, or precompiled libraries. Therefore, combine source search with the dependency graph and runtime tests.

## 11. Checking versions at runtime

In some environments, it is necessary to confirm which artifact was actually loaded. You can inspect a class's package metadata:

```java
Package packageInfo = ObjectMapper.class.getPackage();
String implementationVersion = packageInfo == null
    ? null
    : packageInfo.getImplementationVersion();

System.out.println("Jackson databind version: " + implementationVersion);
```

The import name of `ObjectMapper` depends on the major line. `Implementation-Version` metadata may be absent or return `null` if the packaging method does not supply that information. Thus, this is only a runtime indicator, not a substitute for a dependency report.

In containers or packaged applications, inspect the actual classpath and artifact contents included in the image/package. A successful build on a developer machine does not prove production is running the same set of JARs if packaging, shading, or deployment alters the classpath.

## 12. Choosing a version line based on project constraints

The decision between 2.x and 3.x should be based on concrete constraints:

| Constraint | Question to answer |
|---|---|
| JDK | Does the minimum runtime meet the major line's requirement? |
| Framework | Which line does the current framework/starter support and test against? |
| Integration libraries | Are HTTP, messaging, persistence, or SDK libraries compatible? |
| Source API | Does the source code use packages or APIs that changed between majors? |
| Modules | Do the needed datatype/dataformat modules have suitable releases? |
| Operations | Do build, test, container, and production environments share the same runtime/classpath? |
| Maintenance | Does the chosen version line still receive updates aligned with project policy? |

A project running stably on Jackson 2.x can continue using a 2.x line suited to its current framework and maintenance policy. A new project or one with a migration plan can evaluate Jackson 3.x if the entire stack meets JDK, framework, and module requirements. There is no rule that a newer major is automatically better for every application.

## 13. Controlled upgrade process

Upgrading within the same major line and moving across major lines have different levels of impact. Whichever type it is, follow a verifiable sequence.

### 13.1. Upgrading minor or patch within the same major

1. Record the current dependency tree and the version managed by the framework.
2. Identify the reason for upgrading: bug fix, security, feature, or JDK compatibility.
3. Choose an appropriate BOM/release set instead of modifying versions piecemeal per artifact.
4. Review release notes of the target version for behavioral and API changes.
5. Run compilation, unit tests, and integration tests for JSON flows.
6. Inspect the dependency tree after upgrading to detect version mismatches or unexpected majors.

### 13.2. Moving from Jackson 2.x to 3.x

This is a larger migration and warrants a dedicated workstream:

1. Confirm the minimum JDK across build, CI, test, and production.
2. Check whether the framework, starters, and integration libraries support Jackson 3.
3. Inventory imports, annotations, custom serializers/deserializers, modules, and Jackson configuration in use.
4. Switch the BOM and dependency coordinates to the 3.x line, and remove 2.x overrides that no longer apply.
5. Migrate source code according to the migration guide, addressing package and API changes per module.
6. Verify datatype/dataformat modules and framework auto-registered modules.
7. Run round-trip tests, API contract tests, and tests with representative real payloads.
8. Inspect the dependency graph and runtime classpath after packaging.

Do not bundle a major migration into a small dependency tweak without contract tests. Differences may not fail compilation yet still alter JSON output or input handling.

## 14. Verifying JSON contracts on version changes

A test that only checks `readValue` does not throw an exception is insufficient. The application needs to verify both the mapped data and the emitted JSON.

Basic round-trip test example:

```java
String input = """
    {
      "id": 42,
      "display_name": "An",
      "active": true
    }
    """;

User user = mapper.readValue(input, User.class);
assertEquals(42L, user.getId());
assertEquals("An", user.getName());
assertTrue(user.isActive());

String output = mapper.writeValueAsString(user);
JsonNode tree = mapper.readTree(output);
assertEquals(42, tree.path("id").asInt());
assertEquals("An", tree.path("display_name").asText());
assertTrue(tree.path("active").asBoolean());
```

For real applications, add cases for:

- Missing fields and fields with `null` values.
- Unknown fields and legacy aliases.
- Known enums and new enums.
- Integers, decimals, boundary values, and overflow.
- Dates/times, timezones, and timestamp formats.
- Empty collections, nested objects, and generic types.
- Polymorphic types if used by the application.
- Unicode, escaping, and special characters.
- Custom serializers/deserializers and framework auto-registered modules.

When comparing JSON, distinguish whitespace/field-order differences from semantic changes. If field ordering is part of a special contract, configure and test it specifically; normally clients should rely on field names and values rather than property order in a JSON object.

## 15. Common mistakes when determining version and scope

### Looking only at the version in the build file

Declared versions can be changed by a BOM, parent POM, platform, or conflict resolution. Inspect the dependency graph for the right configuration.

### Upgrading only `jackson-databind`

Related modules may remain on older versions or be managed differently by the framework. Use an appropriate BOM and verify all artifacts after resolution.

### Assuming every Jackson artifact is necessary

An application using basic JSON does not automatically need YAML, XML, Kotlin, or Java Time modules. Choose based on the data types and formats that actually appear in contracts.

### Assuming the same class name means the same API

A class with a similar name across two major lines does not guarantee identical packages, methods, behavior, or binary compatibility. Check imports and documentation for the exact version.

### Relying on transitive dependencies without knowing the source

If a framework brings Jackson in, upgrading or removing dependencies can affect framework integration. Use the dependency tree to trace the path bringing the artifact in.

### Removing a module because no imports are visible

A module may be auto-registered or used via reflection. Check both runtime configuration and auto-configuration before removing it.

### Forcing all dependencies to one version via arbitrary exclusions

Exclusions can strip required dependencies or break dependent libraries. Use them only when you understand the dependency path and have tests proving the new combination is valid.

## 16. Example of reading a dependency scenario

Suppose a project has the following configuration:

```text
Java runtime: 17
Framework starter: manages Jackson 2.x
Application code: ObjectMapper, JsonNode, JavaTimeModule
Integration library: declares jackson-core at a different version
```

It can be handled through these steps:

1. Run dependency tree or `dependencyInsight` to determine the final resolved versions of `jackson-core`, `jackson-databind`, `jackson-annotations`, and `jackson-datatype-jsr310`.
2. Identify which BOM the framework starter manages and which version the integration library requires.
3. Inspect source imports to confirm the application uses databind, tree model, and the Java Time module; do not add other modules unless needed.
4. If artifacts diverge, choose a BOM-managed version set and verify that the integration library is compatible.
5. Run tests reading/writing dates/times, tree models, and DTOs, then recheck the runtime dependency graph.

If considering a move to Jackson 3, Java 17 meeting the runtime requirement only satisfies one condition. The framework starter, integration library, imports, and modules must still be verified compatible before switching the BOM.

## 17. Technical checklist before finalizing dependencies

Before merging a Jackson dependency change, use the following checklist to record decisions:

- [ ] Target major line has been identified.
- [ ] Build and production JDKs meet that line's requirements.
- [ ] Framework/starters and integration libraries support the chosen line.
- [ ] A BOM or centralized version management mechanism has been identified.
- [ ] Core, databind, annotations, and needed modules are aligned.
- [ ] Direct dependencies have been distinguished from transitive dependencies.
- [ ] Jackson packages/APIs used in source code and configuration have been searched.
- [ ] Dependency graphs of required compile/runtime/test configurations have been checked.
- [ ] Modules registered via framework or service loader have been checked.
- [ ] Tests for key JSON contracts have been run.
- [ ] Classpath of the deployed artifact/container has been verified.

## 18. Summary on determination

To determine the right Jackson line, start from the JDK and framework the application must be compatible with, then inspect the BOM and dependency graph to find the actual resolved version. To determine the right API scope, inspect source code and configuration to see which `core`, `databind`, annotation, datatype, or dataformat parts are used, while accounting for modules registered indirectly by the framework.

Jackson 2.x and 3.x must be managed as two major lines with distinct compatibility boundaries. Within each line, use an appropriate BOM to align artifacts, declare the needed modules, and verify the dependency graph after every change. When changing majors, combine the migration guide with JSON contract tests and confirm the runtime classpath after packaging. That way, version decisions accurately reflect the platform the application runs on and the APIs it actually uses.
