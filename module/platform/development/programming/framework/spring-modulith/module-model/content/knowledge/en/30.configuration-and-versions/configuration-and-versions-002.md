# Managing Versions with the Spring Modulith BOM

Spring Modulith is split into multiple artifacts so an application only adds the features it needs, such as the module model, runtime support, integration testing, or the event publication registry. These artifacts are released as part of an interrelated version train. If you declare individual versions for each dependency, a project can accidentally combine Modulith modules from different versions and run into compatibility errors at compile time or runtime.

Spring Modulith provides a Bill of Materials (BOM) for centralized version management. When you import `spring-modulith-bom`, the build tool receives the recommended versions for Spring Modulith artifacts. Then, when declaring dependencies, the team can omit the version on each artifact and let the BOM supply it.

## 1. What Problem Does the BOM Solve?

A BOM is a POM dedicated to managing dependency versions via its `dependencyManagement` section. It specifies which versions should be used for a group of related artifacts. A BOM does not add libraries to the classpath by itself; the application still has to declare the artifacts it actually uses.

For example, an application might need the following artifacts:

| Artifact | Purpose |
|---|---|
| `spring-modulith-starter-core` | Core features and the module model |
| `spring-modulith-starter-test` | Support for testing application modules |
| `spring-modulith-runtime` | Accessing the module model and runtime support |
| `spring-modulith-starter-jdbc` | Starter for the JDBC-backed event publication registry |

If you declare each dependency with its own version, the configuration can end up looking like this:

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-starter-core:2.2.0'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test:2.1.3'
    runtimeOnly 'org.springframework.modulith:spring-modulith-runtime:2.2.0'
}
```

This example mixes two different Modulith versions. Even though the build might resolve some transitive dependencies, the team still has to manually verify that the APIs and implementations are compatible. When using a BOM, versions are managed in a single place.

## 2. Choosing a Spring Modulith Version Compatible with Spring Boot

Before importing the BOM, choose the Spring Modulith release line compatible with the Spring Boot version your project uses. The BOM only manages versions of artifacts in the Spring Modulith ecosystem; it does not decide or upgrade the Spring Boot version automatically.

The Spring Modulith documentation publishes stable release lines and a Spring Boot compatibility matrix. The configuration examples below use `2.2.0`, which is the version shown in the current reference documentation at the time of writing. When applying this to another project, replace it with the release appropriate for your project's Spring Boot version and upgrade policy.

Do not pick a version just because it is the highest number on Maven Central. Check:

1. The current Spring Boot version and the compatible Modulith release line.
2. Which Modulith artifacts the application actually needs.
3. The release notes if upgrading across a minor or major version.
4. Any API or configuration changes that affect existing code.
5. Your project's dependency management rules, including the Spring Boot BOM or a corporate BOM if one exists.

## 3. Importing the Spring Modulith BOM in Maven

In Maven, import the BOM inside the parent POM's `dependencyManagement` section. You can define the BOM version as a property to upgrade in a single place:

```xml
<properties>
    <spring-modulith.version>2.2.0</spring-modulith.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>${spring-modulith.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Both `type` and `scope` declarations are important:

- `type` is `pom` because the BOM is published as a Maven POM.
- `scope` is `import` to bring the BOM's dependency management entries into the current `dependencyManagement`.

After importing the BOM, declare the artifacts you need without specifying versions:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

</dependencies>
```

Maven pulls the managed versions from the BOM. The BOM does not add artifacts to the application by itself; the dependencies in `<dependencies>` determine which libraries are used.

If the application needs a JDBC event publication registry, you can use `spring-modulith-starter-jdbc`. This starter already includes `spring-modulith-starter-core`, so when choosing the JDBC starter you do not need to declare the core starter again.

### Using the BOM in a Multi-Module Maven Project

If the project has a parent POM and multiple child modules, place the BOM import in the parent's `dependencyManagement`. Child modules inherit dependency management from the parent and can declare Modulith artifacts without specifying versions.

```text
shop-parent
├── pom.xml                 <- import spring-modulith-bom
├── shop-application
│   └── pom.xml             <- declare starter-core, runtime...
├── shop-architecture-tests
│   └── pom.xml             <- declare starter-test
└── shop-adapters
    └── pom.xml             <- declare required integrations
```

Note that dependency management is inherited through the parent POM relationship. If a POM is merely listed in `<modules>` without inheriting from the parent containing the BOM, that module does not automatically receive the managed versions from the parent.

## 4. Importing the BOM in Gradle Kotlin DSL

Gradle supports Maven BOMs via `platform(…)`. Declare the platform in the dependency configuration, then add the Modulith artifacts without versions:

```kotlin
dependencies {
    implementation(platform("org.springframework.modulith:spring-modulith-bom:2.2.0"))

    implementation("org.springframework.modulith:spring-modulith-starter-core")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}
```

`platform(…)` instructs Gradle to read the dependency constraints in the BOM. Modulith dependencies declared in the corresponding configurations will receive the versions managed by the platform.

## 5. Importing the BOM in Gradle Groovy DSL

If the project uses `build.gradle`, the equivalent syntax is:

```groovy
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')

    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Another option is using the `io.spring.dependency-management` plugin with a `dependencyManagement` block:

```groovy
dependencyManagement {
    imports {
        mavenBom 'org.springframework.modulith:spring-modulith-bom:2.2.0'
    }
}
```

Using the plugin is common in projects that already apply the Spring Boot Gradle plugin or the Spring dependency management plugin. In modern Gradle, `platform(…)` is the native way to import a BOM and does not require adding a dependency management plugin just for this purpose.

## 6. The BOM Does Not Automatically Add Starters or Features

A common misconception is that importing `spring-modulith-bom` alone brings all Spring Modulith features into the application. The BOM only provides version information. Choose dependencies according to the features you need:

| Need | Artifacts that may be needed | Typical scope |
|---|---|---|
| Basic API and module model | `spring-modulith-starter-core` | Compile |
| Testing application modules | `spring-modulith-starter-test` | Test |
| Runtime module model and initializer | `spring-modulith-runtime` | Runtime |
| Event publication registry with JDBC | `spring-modulith-starter-jdbc` or the appropriate JDBC artifact | Depends on the starter and configuration |
| Expose module structure via Actuator | `spring-modulith-starter-insight` or `spring-modulith-actuator` | Runtime |

Starters can pull in a group of related artifacts. For example, `spring-modulith-starter-jdbc` already includes `spring-modulith-starter-core` along with the required event API, core, JDBC, and Jackson modules. Before adding a standalone dependency, check the Spring Modulith modules table to avoid declaring components that a starter already provides.

## 7. Combining the Spring Boot BOM and Spring Modulith BOM

Many Spring Boot applications already import `spring-boot-dependencies` via the Spring Boot parent or dependency management. The Spring Boot BOM manages versions for the Spring Boot ecosystem; the Spring Modulith BOM manages versions for Modulith artifacts.

A Maven example can use both BOMs:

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

        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>${spring-modulith.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

If using `spring-boot-starter-parent`, many Spring Boot versions are already managed out of the box; there is no need to redundantly import the Spring Boot BOM again. Only add the Spring Modulith BOM if it is not already managed by the parent or a corporate BOM.

When two BOMs manage the same dependency, examine Maven's precedence rules and the effective POM to see which version is being applied. Avoid resolving conflicts by adding arbitrary versions in multiple child modules.

In Gradle, you can import multiple platforms:

```kotlin
dependencies {
    implementation(platform(org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES))
    implementation(platform("org.springframework.modulith:spring-modulith-bom:2.2.0"))

    implementation("org.springframework.modulith:spring-modulith-starter-core")
}
```

This example illustrates applying two platforms. If the project already uses the Spring Boot plugin and its corresponding dependency management mechanism, follow the existing configuration rather than adding a duplicate platform.

## 8. Managing the BOM Version in One Place

For controlled upgrades, store the BOM version in a property or version catalog instead of repeating literal versions across multiple build files.

In Maven:

```xml
<properties>
    <spring-modulith.version>2.2.0</spring-modulith.version>
</properties>
```

In Gradle Kotlin DSL, you can use a version catalog:

```toml
[versions]
spring-modulith = "2.2.0"

[libraries]
spring-modulith-bom = { module = "org.springframework.modulith:spring-modulith-bom", version.ref = "spring-modulith" }
spring-modulith-core-starter = { module = "org.springframework.modulith:spring-modulith-starter-core" }
spring-modulith-test-starter = { module = "org.springframework.modulith:spring-modulith-starter-test" }
```

Then import the BOM alias as a platform:

```kotlin
dependencies {
    implementation(platform(libs.spring.modulith.bom))
    implementation(libs.spring.modulith.core.starter)
    testImplementation(libs.spring.modulith.test.starter)
}
```

The version catalog provides aliases and centralizes coordinate/version declarations. The platform BOM is what feeds dependency constraints into version resolution. Do not confuse the role of a version catalog with a BOM.

## 9. Understanding `platform` and `enforcedPlatform` in Gradle

Gradle has two common ways to import a BOM:

| Import method | Behavior | When to consider |
|---|---|---|
| `platform(…)` | Uses the BOM's version constraints as recommended versions; other dependencies in the graph can still influence the outcome | The standard choice for working alongside other platforms |
| `enforcedPlatform(…)` | Turns version constraints into strict constraints and forces dependencies in the graph to follow the BOM | When the project intentionally wants to lock the entire version group and understands the impact on consumers |

Example:

```kotlin
dependencies {
    implementation(enforcedPlatform("org.springframework.modulith:spring-modulith-bom:2.2.0"))
    implementation("org.springframework.modulith:spring-modulith-starter-core")
}
```

Do not default to `enforcedPlatform` for every project. It can force transitive versions on downstream consumers, especially when a library is published and the platform propagates to other projects. Start with `platform(…)`; only use `enforcedPlatform(…)` when your dependency policy requires that strictness.

## 10. Verifying Resolved Versions

After importing the BOM, verify the versions the build tool actually selects. Declaring a dependency without a version does not guarantee the dependency graph picked the expected version; another dependency or management rule may affect the outcome.

With Maven, inspect the POM after dependency management has been applied:

```bash
mvn help:effective-pom
```

Check Modulith dependencies in the dependency tree:

```bash
mvn dependency:tree -Dincludes=org.springframework.modulith
```

With Gradle, inspect the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

To find out why an artifact received a specific version, use `dependencyInsight`:

```bash
./gradlew dependencyInsight \
  --dependency spring-modulith-core \
  --configuration runtimeClasspath
```

In the output, verify whether `org.springframework.modulith` artifacts share consistent versions according to the chosen BOM. If you see a version upgraded or downgraded by another constraint, read the dependency resolution explanation before changing the configuration.

## 11. Common Mistakes When Managing the BOM

| Symptom | Possible cause | Resolution |
|---|---|---|
| Dependency still reports a missing version | BOM is not imported or child module does not inherit dependency management | Check parent POM, `dependencyManagement`, or Gradle platform configuration |
| Only some Modulith artifacts are managed | Artifact does not belong to the BOM or coordinates are misspelled | Check artifacts in the modules table and dependency coordinates |
| Multiple Modulith versions appear in the dependency tree | An explicit version or another platform is influencing resolution | Use effective POM / `dependencyInsight` to locate the version source |
| Upgrading the BOM breaks the build or runtime | New release has compatibility changes or Spring Boot version is incompatible | Check the compatibility matrix, release notes, and upgrade step by step |
| BOM is imported, but features do not appear | The BOM does not add artifacts to the classpath automatically | Declare the needed starter or artifact in dependencies |
| Gradle selects a higher version than the BOM | `platform(…)` is a constraint that can be adjusted by the graph | Inspect `dependencyInsight`; consider upgrading the BOM or an intentional constraint policy |
| Versions differ across subprojects | BOM was imported in only one project and not shared across subprojects | Apply the platform in each subproject or a shared convention plugin |

## 12. Process for Upgrading Spring Modulith with the BOM

When you need to upgrade the version, follow a reviewable process:

1. Check the Spring Boot version and Spring Modulith compatibility matrix.
2. Read the release notes for the target version, especially for major or minor upgrades.
3. Change the BOM version in a single place in the parent POM, Gradle platform, or version catalog.
4. Verify that Modulith artifacts resolve to the new version.
5. Review explicitly declared dependencies or other platforms that might override constraints.
6. Run the build and the project's architecture tests, module tests, and integration tests in the corresponding pipeline.
7. Record the chosen BOM version so child modules and CI environments use the same configuration.

Do not upgrade `spring-modulith-core` or a single integration alone to another version just to fix a local issue without evaluating the whole group of artifacts. If an exception is needed, document the reason clearly, check the dependency graph, and plan to bring the configuration back under BOM management.

## 13. Self-Check Exercise

A Spring Boot application uses the module model, module tests, and a JDBC event publication registry. Complete the following tasks:

1. Import `spring-modulith-bom` in a Maven parent POM or Gradle platform.
2. Declare `spring-modulith-starter-test` alongside `spring-modulith-starter-core` if only core features are needed; if the JDBC event registry is needed, use `spring-modulith-starter-jdbc` (which already includes the core starter) without specifying versions on each dependency.
3. Verify that the BOM does not automatically add artifacts to the classpath if the dependency has not been declared.
4. Use `effective-pom` or `dependencyInsight` to confirm the resolved versions.
5. Create a test configuration with an explicit version differing from the BOM and observe how the build tool resolves the conflict.
6. Restore the BOM-managed configuration, then bump the version in a single location and re-verify all Modulith dependencies.

| Question | What to answer |
|---|---|
| Does the BOM automatically add `spring-modulith-starter-core` to the classpath? | No. The BOM only manages versions; dependencies must be declared separately. |
| Why should you use the same BOM for Modulith artifacts? | So the versions of related components are aligned with a single release. |
| Does the Spring Modulith BOM replace the Spring Boot BOM? | No. The two BOMs manage different groups of dependencies and can be used together. |
| How do Gradle's `platform` and `enforcedPlatform` differ? | One provides constraints following normal resolution rules; the other strictly enforces versions. |
| When a child module does not receive versions from the Maven parent BOM, what should you check? | Parent inheritance relationship and the placement of the import in `dependencyManagement`. |

Once completed, you should be able to read a build file and determine where the Spring Modulith version comes from, which artifacts are actually placed on the classpath, and how to inspect resolved versions before upgrading.

## References

- [Spring Modulith — Reference Documentation: Using Spring Modulith](https://docs.spring.io/spring-modulith/reference/)
- [Spring Modulith — Appendix: Modules and Compatibility](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Gradle — Platforms and Importing a BOM](https://docs.gradle.org/current/userguide/platforms.html)
- [Gradle — Centralizing Dependencies](https://docs.gradle.org/current/userguide/centralizing_dependencies.html)
