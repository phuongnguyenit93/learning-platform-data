# Keeping Jackson Component Versions Compatible with Each Other

Jackson is typically used as a family of libraries: a library for reading and writing JSON, a library for mapping data to Java types, annotations, along with modules supporting dates/times, Kotlin, YAML, or other formats. These components cooperate within the same processing flow. Therefore, picking a valid version for each individual dependency is not enough; the application needs a compatible set of versions.

If Jackson modules fall out of version sync, code may compile successfully yet fail at runtime. Errors like `NoSuchMethodError`, `NoClassDefFoundError`, or class linkage errors often appear when one module invokes an API that another module's version on the runtime classpath does not provide.

The reliable management approach is to establish a single source of version management, use the Jackson BOM or the BOM of the framework in use, and then inspect the actual dependency graph selected by Gradle.

## 1. Jackson consists of multiple interrelated components

An application does not necessarily have to declare every Jackson library. A starter or high-level library may pull them in as transitive dependencies. However, understanding each component's role helps read the dependency graph and resolve conflicts accurately.

| Component | Role |
|---|---|
| `jackson-core` | Streaming API: reading JSON tokens and writing JSON content. |
| `jackson-annotations` | Annotations such as `@JsonProperty`, `@JsonIgnore`, `@JsonCreator`. |
| `jackson-databind` | Mapping between JSON and Java objects, providing `ObjectMapper`. |
| `jackson-datatype-jsr310` | Support for date/time types in `java.time`, such as `Instant`, `LocalDate`. |
| `jackson-datatype-jdk8` | Support for certain Java 8 types such as `Optional`. |
| `jackson-module-parameter-names` | Support for inferring constructor parameter names in appropriate scenarios. |
| `jackson-module-kotlin` | Adds support for Kotlin types and conventions. |
| `jackson-dataformat-yaml` | Reading and writing YAML through the Jackson ecosystem. |
| `jackson-dataformat-xml` | Reading and writing XML. |

The three common foundational components are `jackson-core`, `jackson-annotations`, and `jackson-databind`. `jackson-databind` depends on the other two foundational components. Extension modules may also call Core or Databind APIs.

For example, when an application uses `JavaTimeModule`, the corresponding dependency is `jackson-datatype-jsr310`. This module must be compatible with the foundational Jackson version the application is using. Simply adding the date/time module to the classpath does not guarantee it will work if other Jackson components belong to an incompatible version set.

One distinction to note: functionally related libraries do not necessarily share the exact same version numbers across every release line. The Jackson BOM is where coordinated version constraints for a release are published. Let the BOM determine each artifact's version rather than assuming every artifact must carry the identical version string.

## 2. Why can version skew fail only at runtime?

Gradle resolves versions per module coordinate `group:name`. For example, `jackson-databind` and `jackson-core` are two distinct modules. If dependencies declare requests for different versions, Gradle can select a version for each module without automatically guaranteeing that the individual Jackson modules form a compatible set.

Illustrative example of an out-of-sync runtime classpath:

~~~text
com.fasterxml.jackson.core:jackson-databind:2.17.x
com.fasterxml.jackson.core:jackson-core:2.15.x
com.fasterxml.jackson.core:jackson-annotations:2.16.x
com.fasterxml.jackson.datatype:jackson-datatype-jsr310:2.16.x
~~~

The version numbers above only illustrate a version skew state, not a recommended configuration.

One dependency might pull in an older version of `jackson-core`; another dependency might request a newer version of `jackson-databind`. Because the two artifacts have different coordinates, Gradle resolving a version for each artifact does not mean they are mutually compatible.

There are three points of interest:

- **Compile classpath** determines the types and APIs the compiler sees.
- **Runtime classpath** determines the classes actually loaded when the application runs.
- **Dependency graph** explains which direct and transitive dependencies requested each version.

If the compile classpath and runtime classpath differ, or Jackson modules on the runtime classpath are out of sync, the application may compile yet fail at startup or when executing a specific serialize/deserialize operation.

Common symptoms include:

- `NoSuchMethodError`: compiled code calls a method that does not exist in the class loaded at runtime.
- `NoClassDefFoundError`: a required class is missing from the runtime classpath or could not be initialized.
- `NoSuchFieldError`: code expects a field that does not exist in the running version of the class.
- Module creation or `ObjectMapper` configuration errors: may relate to incompatible APIs, or may stem from configuration or data; read the root cause in the stack trace.

Do not conclude every Jackson error is caused by version skew. Inspect the dependency graph and stack trace before changing dependencies.

## 3. Using the Jackson BOM to manage a unified version set

A BOM (Bill of Materials) is an artifact publishing dependency constraints for a group of libraries. Jackson provides its BOM at the coordinates:

~~~text
com.fasterxml.jackson:jackson-bom
~~~

When importing the BOM, Gradle can apply the defined versions to Jackson artifacts. Dependencies in this set no longer need to repeat the version on each declaration line.

Example with Gradle Groovy DSL:

~~~groovy
// Set jacksonBomVersion in gradle.properties.
// The 2.x.y value below is a placeholder; replace with a release
// chosen and supported by the project.
def jacksonBomVersion = providers.gradleProperty("jacksonBomVersion").get()

dependencies {
    implementation platform(
        "com.fasterxml.jackson:jackson-bom:$jacksonBomVersion"
    )

    implementation "com.fasterxml.jackson.core:jackson-databind"
    implementation "com.fasterxml.jackson.datatype:jackson-datatype-jsr310"
    implementation "com.fasterxml.jackson.dataformat:jackson-dataformat-yaml"
}
~~~

In `gradle.properties`:

~~~properties
jacksonBomVersion=2.x.y
~~~

Replace `2.x.y` with a specific BOM version chosen by the project. Do not use this placeholder string verbatim in a real build.

Once the BOM is imported:

- Declared Jackson dependencies do not need to specify individual versions.
- When adding a new Jackson module, verify whether that module belongs to the BOM in use.
- When upgrading, change the BOM version in one place, then re-verify the entire graph and relevant tests.
- Do not add individual versions for `jackson-databind`, `jackson-core`, or extension modules unless there is a verified compatibility reason.

A BOM does not automatically add every artifact to the classpath. It only manages versions for dependencies the application actually declares or receives from other dependencies. If the application does not use YAML, there is no need to add `jackson-dataformat-yaml` just because the BOM manages that artifact.

With Gradle, `platform(...)` brings the BOM's constraints into dependency resolution. This is usually the right way to keep a library suite consistent while still letting Gradle process other constraints in the project. `enforcedPlatform(...)` is stricter and can propagate to consumers; use it only when the project's dependency policy genuinely requires that behavior.

## 4. When Spring Boot already manages Jackson versions

In a Spring Boot application, Spring Boot's dependency management typically already supplies a Jackson version set suited to the Boot version in use.

If the project uses Spring Boot with the `io.spring.dependency-management` plugin, Spring Boot can automatically import the `spring-boot-dependencies` BOM. In that case, Jackson dependencies are usually declared without specifying a version:

~~~groovy
dependencies {
    implementation "com.fasterxml.jackson.core:jackson-databind"
    implementation "com.fasterxml.jackson.datatype:jackson-datatype-jsr310"
}
~~~

Declare only the modules the application actually needs. Some Spring Boot starters already bring Jackson or date/time modules into the dependency graph, so check before adding duplicate direct dependencies.

If the project uses Gradle native BOM support instead of the dependency management plugin, it can import Spring Boot's BOM as a platform:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.boot:spring-boot-dependencies:$springBootVersion"
    )

    implementation "com.fasterxml.jackson.core:jackson-databind"
}
~~~

In this configuration, `springBootVersion` must be the Spring Boot version the project is using.

**Choose one version management source intentionally.** If Spring Boot already manages Jackson, do not add an independent Jackson BOM just because you want every dependency to show the same visible version. Two BOMs can introduce conflicting constraints. When you need to upgrade Jackson beyond the version set managed by Spring Boot, verify that the combination is supported by Spring Boot and the integrations in use, then configure a centralized override and test the full runtime.

Spring Boot does not just manage Jackson. It also coordinates many libraries across the Spring ecosystem. Upgrading Jackson on its own can break the compatible combination Boot has tested. If an upgrade requirement stems from a security patch, check the supported upgrade path for the current Spring Boot version before overriding an individual artifact.

## 5. Transitive dependencies can bring in different versions

Applications often do not declare every library directly. A starter, SDK, or integration library can depend on Jackson. This is a transitive dependency.

For example:

~~~text
application
├── spring-boot-starter-web
│   └── jackson-databind
│       ├── jackson-core
│       └── jackson-annotations
├── third-party-sdk
│   └── jackson-databind
└── jackson-datatype-jsr310
~~~

Two branches may request different versions. Without a BOM or proper dependency management policy, the resolved versions for each artifact may fail to form a compatible Jackson set.

Do not address this situation by randomly adding a new dependency with a higher version. Doing so may change only one artifact and widen the skew across components.

Identify which dependency is requesting the unwanted version, then pick one of these paths:

1. Use a shared BOM to manage all Jackson artifacts within the BOM's scope.
2. Upgrade or downgrade the third-party library to a version compatible with the chosen Jackson set.
3. If the third-party library has a special requirement, verify that requirement and test the specific combination before adopting it.
4. Exclude a transitive dependency only when you know which replacement dependency provides the needed classes and no other functionality is lost.

Exclusion is not a default fix. If you exclude `jackson-core` from one branch yet no other dependency provides it at runtime, the application will miss classes. If replaced by an incompatible version, failures simply shift to runtime.

## 6. Do not mix major versions

When upgrading a major library, distinguish upgrading within the same major line from migrating to a new major line.

For example, artifacts from Jackson 2.x and Jackson 3.x cannot be treated as drop-in replacements for each other. A major release can change packages, artifact coordinates, APIs, Java requirements, and framework integration.

Do not upgrade `jackson-databind` alone to a new major while `jackson-core`, annotations, or extension modules remain on the old major. Nor should you assume old modules will run unchanged just because their feature names look similar.

A major migration should be treated as a scoped change:

- Review the migration guide and Java platform requirements.
- Check package imports, dependency coordinates, and APIs in use.
- Check whether the extension modules the application uses have corresponding releases.
- Check whether Spring Boot or the integrating framework supports the new major yet.
- Update configuration, module registration, custom serializers/deserializers, and annotations if needed.
- Run serialization/deserialization checks, API contract tests, and integration tests on the real runtime.

If the framework manages Jackson 2.x, do not manually introduce a Jackson 3.x component onto the classpath expecting it to work with existing configuration. Perform the migration as a supported, verified combination.

## 7. Checking which versions Gradle actually selected

Declarations in `build.gradle` show what the project requested. The dependency report shows what Gradle resolved.

View a module's full runtime dependency tree:

~~~powershell
.\gradlew.bat :<module-path>:dependencies --configuration runtimeClasspath
~~~

Replace `<module-path>` with the actual Gradle project path, such as `:my-module`.

Use `dependencyInsight` to find out why an artifact was selected:

~~~powershell
.\gradlew.bat :<module-path>:dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
.\gradlew.bat :<module-path>:dependencyInsight --dependency jackson-core --configuration runtimeClasspath
.\gradlew.bat :<module-path>:dependencyInsight --dependency jackson-annotations --configuration runtimeClasspath
.\gradlew.bat :<module-path>:dependencyInsight --dependency jackson-datatype-jsr310 --configuration runtimeClasspath
~~~

This command helps answer:

- Which dependencies request the artifact?
- Are multiple versions being requested?
- Which version was selected?
- Was the version selected due to a constraint, platform, or conflict resolution rule?

Also check `compileClasspath` when comparing against `runtimeClasspath`:

~~~powershell
.\gradlew.bat :<module-path>:dependencies --configuration compileClasspath
~~~

Not every module has both configurations with the exact same names. Use the configurations that exist in the module under inspection.

When reading the report, focus on the entire Jackson group present, especially core, annotations, databind, and extension modules. A report showing only `jackson-databind` at the desired version is not enough to conclude the whole suite is synchronized.

## 8. Managing stable versions in multi-module projects

In a Gradle multi-project build, multiple modules may use Jackson. If each module declares versions independently, upgrades easily drift and become hard to control.

Policy can be centralized through one of the following mechanisms, depending on build architecture:

- A BOM imported in a convention plugin or shared dependency management.
- A shared version catalog centralizing aliases and BOM versions.
- Dependency constraints at the build level appropriate to the scope of application.
- Spring Boot's BOM if the entire application follows Spring Boot's dependency management.

Version catalog example:

~~~toml
[versions]
jackson-bom = "2.x.y"

[libraries]
jackson-bom = { module = "com.fasterxml.jackson:jackson-bom", version.ref = "jackson-bom" }
jackson-databind = { module = "com.fasterxml.jackson.core:jackson-databind" }
jackson-jsr310 = { module = "com.fasterxml.jackson.datatype:jackson-datatype-jsr310" }
~~~

Usage in Gradle:

~~~groovy
dependencies {
    implementation platform(libs.jackson.bom)
    implementation libs.jackson.databind
    implementation libs.jackson.jsr310
}
~~~

The version `2.x.y` remains a placeholder and must be replaced with an approved version. If the Spring Boot BOM is already the primary management source, use that mechanism rather than creating a parallel version source.

Centralizing management does not mean forcing every module to depend on Jackson. Modules that do not need Jackson should not have dependencies added just to make build files look uniform. The shared policy only applies to modules that actually use those artifacts.

When a module is a library published for other applications, also verify how dependency constraints propagate to consumers. Do not inadvertently impose an overly broad version constraint on applications consuming the library if the library's dependency contract does not require it.

## 9. Locking dependencies for reproducible builds

A BOM helps select a compatible version set, but builds can still vary if dynamic versions are used, repositories mutate artifacts, or the dependency graph is not locked.

Gradle dependency locking can record resolved versions. Example configuration:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

Then run a task that resolves the configuration to lock with the `--write-locks` option:

~~~powershell
.\gradlew.bat :<module-path>:dependencies --configuration runtimeClasspath --write-locks
~~~

Review and commit lock state according to project workflow. When upgrading a BOM, update lock state intentionally and review the changed versions.

Dependency locking and BOMs solve two different problems:

- A BOM describes a coordinated version set and constraints.
- Locking records the versions resolved during one run so subsequent builds can reproduce that outcome.

If the project uses dependency verification, checksum verification adds the ability to verify whether downloaded artifacts match approved metadata. Verification does not replace BOMs, dependency locking, or compatibility testing.

Do not use dynamic versions such as `2.+` for Jackson dependencies in builds requiring reproducibility. A later resolution may pick a different version without any build file change, making test results hard to compare across machines or between CI and local environments.

## 10. Controlled Jackson upgrade process

When an upgrade is needed, follow a reviewable sequence:

1. **Identify the current management source.** Check the Jackson BOM, Spring Boot BOM, version catalog, convention plugins, and active constraints.
2. **Collect the current dependency graph.** Save the `runtimeClasspath` report and run `dependencyInsight` for key Jackson artifacts.
3. **Identify the reason for upgrading.** It may be a security patch, compatibility bug, new module requirement, or major change. The upgrade goal determines the testing scope.
4. **Select a supported version set.** Prefer a BOM and framework compatibility matrix. For Spring Boot applications, check the Jackson version Boot manages and supported override mechanisms.
5. **Update at the centralized management source.** Do not scatter version edits across individual artifacts if a BOM can manage them.
6. **Re-resolve the dependency graph.** Confirm core, annotations, databind, and extension modules do not skew unexpectedly.
7. **Run tests.** Include serialization, deserialization, date/time, enums, custom serializers/deserializers, sample JSON from producers/consumers, and integration tests.
8. **Verify runtime behavior.** A successful build is insufficient if key Jackson code paths were not exercised.
9. **Update lock state and review changes.** Identify clearly which artifacts changed versions and why.

If upgrading to address a vulnerability, do not check only `jackson-databind` and stop. Verify all related artifacts, versions supported by the framework, and modules actually used by the application. A patch may require upgrading the entire Jackson set or upgrading Spring Boot to an appropriate release.

## 11. Practices prone to causing version errors

| Practice | Possible consequence | Appropriate handling |
|---|---|---|
| Specifying individual versions on multiple Jackson dependencies | Modules can drift out of sync when only one line is upgraded. | Manage centrally using a BOM or framework BOM. |
| Upgrading only `jackson-databind` | Core, annotations, or extension modules may be incompatible. | Upgrade as a BOM-managed version set. |
| Adding a Jackson BOM alongside Spring Boot's BOM without checking | Two constraint sources can yield unexpected results. | Choose one primary management source and verify overrides if truly needed. |
| Using `resolutionStrategy.force` on a single artifact | Can force a single module and mask the root cause of a conflict. | Use appropriately scoped platforms/constraints; force only with a specific reason. |
| Excluding transitive dependencies by guesswork | Runtime may miss classes or use an incompatible library set. | Identify the replacement dependency and inspect the graph after exclusion. |
| Using dynamic versions | Builds can change between resolutions. | Use specific versions, a BOM, and dependency locking. |
| Upgrading major versions artifact by artifact | Mixes APIs and modules from two major lines. | Plan a synchronized migration across the entire Jackson ecosystem and framework. |
| Running only compile or simple tests | Failures appear only when a specific serializer or module is invoked. | Add runtime tests covering real serialization/deserialization paths. |

## 12. Example of verifying a Jackson set after changes

Suppose an application uses `ObjectMapper`, `JavaTimeModule`, and YAML. After updating the BOM, verify:

~~~text
Runtime classpath
├── jackson-core
├── jackson-annotations
├── jackson-databind
├── jackson-datatype-jsr310
└── jackson-dataformat-yaml
~~~

The list above represents the components the application expects, not a promise that every one of their versions must share the exact same version number. Compare each artifact against the BOM and `dependencyInsight` output.

A minimal functional test should confirm:

- `ObjectMapper` builds successfully with the required modules.
- A DTO with an enum serializes to the agreed wire value.
- A DTO with `Instant` or `LocalDate` serializes and deserializes in the contract format.
- `BigDecimal` preserves the desired decimal value.
- Sample JSON from external systems can be deserialized.
- YAML or additional formats work if the application actually uses the corresponding module.

Example of testing the date/time module:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();

String json = mapper.writeValueAsString(
    new EventResponse("EV-01", Instant.parse("2026-11-12T08:15:30Z"))
);

EventResponse restored =
    mapper.readValue(json, EventResponse.class);
~~~

The snippet only illustrates the usage path to test; the `EventResponse` class must be defined in the application's test or source code. The test must verify both the output JSON and the restored object, not merely assert that the call does not throw an exception.

## Conclusion

Jackson components work together through APIs and transitive dependencies. Gradle resolves versions per artifact, so a runtime classpath can contain out-of-sync Jackson versions even when the build compiles cleanly.

Use one clear source of version management: the Jackson BOM for applications managing Jackson directly, or the Spring Boot BOM when the framework already manages the dependency set. Inspect `dependencyInsight` on the runtime classpath, test actual serialization/deserialization paths, and lock dependencies when build reproducibility is needed. When upgrading major versions, migrate the entire Jackson suite together with framework integrations rather than upgrading individual artifacts one by one.
