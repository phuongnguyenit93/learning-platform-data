# Managing Spring AI Versions with a BOM

Spring AI consists of multiple libraries and starters for connecting chat models, embeddings, vector stores, and related components. These modules must be used in a compatible version set. If you declare individual versions for each dependency, a project can easily mix different Spring AI releases by mistake or upgrade one module while forgetting another.

Spring AI provides a Bill of Materials (BOM) for centralized version management. When you import the BOM into Maven or Gradle, Spring AI dependencies managed by the BOM can omit the version in individual declarations. As a result, the project only needs to select a single Spring AI version in one place and keeps all modules within the same release train.

This lesson explains how to configure the BOM, how to organize dependencies in a Spring Boot project, how to perform controlled version upgrades, and how to inspect the actual versions resolved by the build tool.

After this lesson, you will be able to:

- Explain what a BOM is and the role of dependency management.
- Configure the Spring AI BOM in Maven and Gradle.
- Distinguish between the version management responsibilities of the Spring Boot BOM and the Spring AI BOM.
- Inspect the dependency graph to find conflicts or version overrides.
- Upgrade Spring AI versions using a verifiable workflow.

## 1. What is a BOM?

A Bill of Materials (BOM) is a POM with `pom` packaging that contains version management rules for a group of dependencies. The BOM specifies which version should be used for libraries belonging to the same release train.

In Maven, a BOM is typically imported in the `dependencyManagement` section with:

- `type` set to `pom`.
- `scope` set to `import`.

Once imported, Maven can retrieve the managed version for the corresponding dependencies when the project declares them without specifying a version directly.

For example, a project using multiple Spring AI components might need:

| Component | Purpose |
|---|---|
| Spring AI model starter | Connect to a chat or embedding provider. |
| Spring AI core | Common abstractions and APIs of Spring AI. |
| Spring AI vector store integration | Integrate with a specific vector store. |
| Spring AI observability or add-on module | Support observability and related capabilities, depending on the version. |

Modules can depend on each other. The BOM helps keep modules published by Spring AI aligned to a project-selected version set, reducing the risk of version mismatch errors.

A BOM does not automatically add every library to the application. It manages versions. The application must still declare the dependencies that its source code or configuration actually uses.

## 2. Distinguish Between the Spring Boot BOM and the Spring AI BOM

Spring Boot and Spring AI have separate version management scopes:

| BOM | Primary responsibility |
|---|---|
| Spring Boot dependency management | Manages versions of dependencies in the Spring Boot ecosystem and libraries managed by that Boot release. |
| Spring AI BOM | Manages versions of artifacts belonging to the Spring AI suite. |

Spring AI runs inside a Spring Boot application, so you need to choose a Spring AI release compatible with the Spring Boot line and Java version your project uses. Check the compatibility matrix and release notes of the exact Spring AI line before picking a version.

If the project uses `spring-boot-starter-parent`, the parent already provides dependency management for Spring Boot. The project can additionally import the Spring AI BOM inside `dependencyManagement`. Do not arbitrarily set custom versions for Spring Framework, Spring Boot, or foundational dependencies just to work around an undiagnosed error.

In projects that do not use the Spring Boot parent, the team must decide how to manage both the Boot BOM and the Spring AI BOM. Keep those rules in a central place and inspect the dependency graph after changes, because different BOMs may both manage certain transitive dependencies.

## 3. Configure the Spring AI BOM with Maven

### 3.1. Centralized Version Declaration

In `pom.xml`, define the Spring AI version as a property:

~~~xml
<properties>
    <java.version>YOUR_JAVA_VERSION</java.version>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
</properties>
~~~

The values above are placeholders. Replace them with a Java version and a Spring AI version compatible with your project's Spring Boot line.

Import the BOM in `dependencyManagement`:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Then declare the starter your application needs under `dependencies`. The example below illustrates a model starter; use the exact artifact name from your selected Spring AI line:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

The dependency does not need a version because Maven looks up the managed version in the BOM. If the project uses another provider or integration, add the corresponding artifact while still letting the BOM manage the version.

### 3.2. Placing the BOM in a Multi-Module Project

In a multi-module Maven project, you can place the property and BOM in the parent POM so child modules inherit them together:

~~~xml
<!-- Parent pom.xml -->
<packaging>pom</packaging>

<properties>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Child modules only declare the dependencies they need:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

This works when the child module actually inherits the parent POM that contains `dependencyManagement`. Simply listing a POM in an aggregator's `<modules>` list does not automatically inherit dependency management if the parent relationship has not been established.

### 3.3. Avoid Unnecessary Version Overrides

Declaring a version directly inside a dependency can override the managed version:

~~~xml
<!-- Do not do this without a verified compatibility reason -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-core</artifactId>
    <version>ANOTHER_VERSION</version>
</dependency>
~~~

When a starter uses the BOM-managed version while another Spring AI module is pinned to a different version, the dependency graph can contain modules from mismatched releases. Only override when release notes, compatibility guides, or investigation results confirm it is a necessary choice. Document the reason and add tests to catch regressions.

## 4. Configure the Spring AI BOM with Gradle

Gradle supports importing Maven BOMs via platform dependencies. You can declare the version in `gradle.properties`:

~~~properties
springAiVersion=YOUR_COMPATIBLE_SPRING_AI_VERSION
~~~

In `build.gradle` using Groovy DSL:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.ai:spring-ai-bom:${springAiVersion}"
    )

    implementation "org.springframework.ai:spring-ai-starter-model-openai"
}
~~~

With Kotlin DSL in `build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(
        platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")
    )

    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

`platform(...)` imports the dependency constraints from the BOM into the Gradle configuration. Spring AI dependencies managed by the BOM can omit the version in individual declarations.

For multi-module projects, place the version in a shared location, such as a convention plugin, version catalog, or shared build configuration. Ensure every module using Spring AI receives the same platform. Do not assume that declaring a platform in one module automatically applies to all other modules.

Gradle also has `enforcedPlatform(...)`, but this mechanism enforces platform versions more strictly and can affect dependencies declared by other components. Only use it when the team understands the impact and genuinely needs to force versions. For standard configurations, start with `platform(...)` and inspect the resolution results.

## 5. Choose the Right Spring AI Version

Do not pick a version solely because it is the latest number seen in an example. You must cross-check at least these factors:

1. **Spring Boot:** Does the selected Spring AI line support the Spring Boot version your application uses?
2. **Java:** Does the minimum Java version of the Spring AI and Boot releases match your project's toolchain?
3. **Providers and integrations:** Does the starter or vector store your application needs exist in that release line?
4. **API:** Are the classes, methods, and artifact names used by your source code still compatible?
5. **Operations:** Does the provider support the required features, token limits, streaming, and structured output under the planned configuration?

Read the release documentation and migration guide for the target version before making changes. Starter names and configuration properties can change between major release lines. For example, do not copy an artifact name from an old guide without checking whether it belongs to the exact Spring AI line you are using.

Keep a stable version across development and CI environments. Avoid dynamic or snapshot versions in release builds unless the team has a process to control artifact mutability.

## 6. Inspect the Resolved Versions

Versions in the build file represent the desired configuration. Actual versions must be verified via the dependency graph resolved by Maven or Gradle.

### 6.1. With Maven

Inspect the Spring AI dependency tree:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai
~~~

View the effective POM to check inherited `dependencyManagement`, properties, and configuration:

~~~bash
mvn help:effective-pom
~~~

When you need to inspect the full dependency tree, omit the `-Dincludes` filter or adjust the filter for the group/artifact under investigation.

### 6.2. With Gradle

Inspect the runtime dependency tree:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Find out why a specific Spring AI dependency version was selected:

~~~bash
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

On Windows PowerShell, you can run the Gradle wrapper command on a single line:

~~~powershell
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

Check both compile and runtime configurations if they may resolve dependencies differently. Pay special attention to lines showing the selected version, rejected versions, and selection reasons.

## 7. Upgrade Spring AI with a Structured Process

A version upgrade should be a clearly scoped change:

1. Record the current Spring Boot, Java, and Spring AI versions.
2. Choose the target version after checking compatibility and release notes.
3. Update the Spring AI version property in the central location.
4. Review artifact names, provider configurations, and deprecated or changed APIs.
5. Sync and inspect the dependency graph to detect overridden or conflicting versions.
6. Run compilation, unit tests, and relevant integration tests.
7. Verify real provider calls: chat, streaming, structured output, and any integrations used by the application.
8. Record the verified versions in the deployment and release documentation.

If upgrading Spring Boot alongside Spring AI, consider splitting them into smaller changes when possible. When errors arise, changing one group at a time makes isolating the root cause easier. If upgrading together is unavoidable, verify compatibility of the combined version set and save before/after dependency graphs.

In CI, run clean builds to catch issues that local caches might mask. With Gradle, dependency locking can help keep resolved versions stable across builds. With Maven, ensure properties and parent POMs are tracked in the repository and verify dependency resolution output in the pipeline.

## 8. Troubleshooting Common Issues

| Symptom | Possible cause | How to check and resolve |
|---|---|---|
| Maven cannot find the version for a Spring AI dependency | BOM was not imported in the right place, coordinates are wrong, or module does not inherit the parent POM. | Check the effective POM; verify `dependencyManagement`, `type`, `scope`, and parent relationship. |
| Artifact does not exist | Starter name does not belong to the chosen Spring AI line or coordinates are misspelled. | Look up the artifact list for the exact release; do not guess replacements from old guides. |
| Two Spring AI modules have different versions | Direct version declaration, another BOM, or child-module dependency management is overriding it. | Inspect dependency tree/insight; remove unnecessary overrides and centralize version management. |
| `NoSuchMethodError` or `ClassNotFoundException` | Incompatible runtime libraries or classes changed between versions. | Identify the actual JARs on the runtime graph; align the BOM and review the migration guide. |
| Build succeeds but fails at runtime when calling provider | Differences in configuration, starter, or provider capabilities; missing environment variable or unsupported model feature. | Check provider configuration, secrets, sanitized logs, and integration tests. |
| IDE shows stale dependencies | IDE project model or cache is out of sync. | Reload the Maven/Gradle project, then verify with a build command in the terminal. |

Do not fix version errors by adding multiple version overrides at once. First locate which dependency introduces the unwanted version into the graph, then fix it at the appropriate management source.

## 9. Team Version Management Principles

- Designate a single source of Spring AI version management for the entire project.
- Use the same BOM across Spring AI modules within an application, unless an exception has been analyzed and documented.
- Do not pin individual versions on starters if the BOM already manages that dependency.
- Do not upgrade a single Spring AI module to a different version just to try fixing a bug without verifying compatibility.
- Record Spring Boot, Spring AI, Java, and provider versions in build or release documentation.
- Check the dependency graph in CI after changing the BOM.
- Read release notes and migration guides before upgrading to a new major version line.
- Use external secrets outside the build file to manage API keys; the BOM does not manage provider authentication configuration.

## 10. Hands-on Exercise

Create a small Spring Boot application that uses a chat model via Spring AI:

1. Identify the Spring Boot and Java versions the project currently uses.
2. Pick a compatible Spring AI version from the release documentation.
3. Import `spring-ai-bom` in Maven or declare `platform(...)` in Gradle.
4. Add the starter for the provider your application uses, omitting an explicit version if the BOM manages it.
5. Write a service that calls `ChatClient` to send a test prompt.
6. Run dependency tree or dependency insight and record the resolved Spring AI version.
7. Temporarily declare an explicit version on one Spring AI module on an experimental branch; observe how the dependency graph changes, then remove the override.
8. Upgrade the BOM property to a newer compatible release on an experimental branch, read the release notes, and re-run tests.

The expected outcome is a build file using the BOM in a single place, a verified dependency graph, and a brief note listing the Boot/Java/Spring AI versions and tests executed.

## 11. Key Takeaways

- A BOM manages dependency versions as a cohesive set; it does not automatically add libraries to the application.
- The Spring Boot BOM and Spring AI BOM have different management scopes; compatible versions must be selected.
- Maven imports a BOM under `dependencyManagement` with `type=pom` and `scope=import`.
- Gradle can use `platform("org.springframework.ai:spring-ai-bom:...")` to apply dependency constraints.
- Centralize the version in a property or shared configuration and avoid ungrounded overrides.
- Dependency tree and effective POM/dependency insight reveal the versions the build actually selects.
- After upgrading the BOM, check release notes, the dependency graph, the build, and provider integrations.
