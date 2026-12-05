# Managing Dependencies with the Spring AI BOM in Maven and Gradle

When integrating Spring AI, an application often uses multiple artifacts simultaneously: core libraries, a model provider starter, chat support components, and related Spring libraries. If you declare versions manually for each artifact, the project can easily end up with Spring AI modules from different releases or a dependency resolved to an incompatible version.

The Spring AI BOM (Bill of Materials) provides a managed set of versions for artifacts belonging to the same release line. Maven imports the BOM into `dependencyManagement`; Gradle brings the BOM into the dependency graph with `platform(...)`. You can then declare the Spring AI libraries you need without repeating the version on every dependency.

This lesson explains how to choose versions, import the Spring AI BOM in Maven and Gradle, verify the actual resolved versions, and troubleshoot common conflicts when setting up a tool calling project.

## What does a BOM manage?

A BOM is a POM containing a list of dependencies with recommended or managed versions. When importing a BOM, the build tool can pull versions for BOM-managed dependencies from a single consistent source.

In a Spring Boot application using Spring AI, there are usually two layers of version management:

| Version manager | Primary responsibility |
|---|---|
| Spring Boot dependency management | Manages versions of Spring Boot, Spring Framework, and many baseline libraries integrated by Spring Boot. |
| Spring AI BOM | Aligns versions of Spring AI artifacts within the same release line. |

The two BOMs have different scopes and are typically used together. The Spring AI BOM does not replace Spring Boot dependency management; nor does it add libraries to your application automatically. You still must declare each starter or module that you actually need.

For example, if the application uses the OpenAI model starter, the dependency can be declared without a version once the BOM has been imported:

```text
org.springframework.ai:spring-ai-starter-model-openai
```

Starter names and artifact structures can differ across Spring AI release lines. Use the exact artifact name from the documentation of the release line chosen by your project; do not mix starter names from older versions with dependencies from newer versions.

## Choose versions before declaring dependencies

Decide on versions in the following order:

1. Choose the Java version the project will use and confirm that JDK meets Spring Boot's requirements.
2. Choose a Spring Boot version suitable for your ecosystem and existing libraries.
3. Check Spring AI's compatibility table or release guide to select a release line that supports the chosen Spring Boot version.
4. Verify that the intended model provider has a suitable starter and tool calling capability in that release line.
5. Record a single Spring AI version in a shared property or variable for Maven or Gradle to import the BOM.

Do not pick the latest version for each module independently. One release of `spring-ai-core` and another release of a starter may have incompatible APIs or internal contracts. A BOM keeps them aligned; it cannot make an inherently incompatible combination of Java, Spring Boot, and Spring AI compatible.

In the examples below, `YOUR_COMPATIBLE_SPRING_AI_VERSION` is a placeholder. Replace it with a specific release version verified in the compatibility documentation before building. Do not leave the placeholder string in the project.

## Maven: importing the BOM via dependencyManagement

With Maven, declare the Spring AI version as a property, then import the BOM in the `dependencyManagement` section of the POM. The BOM must be declared with `type` set to `pom` and `scope` set to `import`.

```xml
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

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

These are the configuration snippets to place in the project's POM; `parent`, `groupId`, `artifactId`, plugins, and other dependencies still depend on your application structure. If the project uses the Spring Boot parent, continue letting the parent manage Spring Boot versions. If the project does not use that parent, ensure Spring Boot dependency management is configured appropriately.

After importing the BOM, Spring AI dependencies do not need their own `<version>` element. Maven retrieves the managed version from the BOM. If you add another Spring AI starter, declare it in `<dependencies>` the same way and only specify a version when intentionally overriding the BOM version.

**Placement to remember:** The BOM goes inside `dependencyManagement`, while the starters used by the application go inside `dependencies`. Importing only the BOM does not put the starter on the classpath.

### When Maven has multiple BOMs

A project may simultaneously receive dependency management from the Spring Boot parent, the Spring AI BOM, and BOMs from other libraries. Keep declarations in their proper scope and inspect the effective POM whenever a dependency is managed by multiple sources.

Do not include `spring-ai-bom` as a normal runtime library. It is metadata for version management during dependency resolution, not a module the application needs to package to run.

## Gradle: adding the BOM with platform

Gradle uses dependency constraints from a platform. Declare the Spring AI BOM using `platform(...)` in the application's dependency configuration, then add the needed starters without specifying individual versions.

### Groovy DSL (`build.gradle`)

```groovy
def springAiVersion = 'YOUR_COMPATIBLE_SPRING_AI_VERSION'

dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

### Kotlin DSL (`build.gradle.kts`)

```kotlin
val springAiVersion = "YOUR_COMPATIBLE_SPRING_AI_VERSION"

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))

    implementation("org.springframework.ai:spring-ai-starter-model-openai")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Both examples represent the same configuration. Pick the DSL your project uses and replace the placeholder string with a verified release. If your project has multiple Gradle modules using Spring AI, define the version in one shared place and apply the same platform to the modules that need Spring AI.

`platform(...)` brings version constraints from the BOM into resolution. Gradle may still need to resolve conflicts with dependency constraints or versions declared elsewhere; therefore, inspect the dependency graph after adding the BOM.

### Should you use enforcedPlatform?

`enforcedPlatform(...)` enforces platform versions more strictly than `platform(...)` and can override version selections from other dependencies in the graph. Only use it when you intentionally want to force the entire graph to follow one set of versions and understand its impact on integrated libraries. For normal setups, start with `platform(...)` to respect Gradle's dependency resolution mechanism.

## Choosing starters for a tool calling application

A BOM only manages versions. You still need to select a starter for the model provider your application connects to. For example, a project using OpenAI can add `spring-ai-starter-model-openai`; if using another provider, select the corresponding starter in the Spring AI documentation for your chosen release line.

You do not need to add a separate dependency solely because the application uses tool calling if the active starter/model integration already provides the required Spring AI APIs. APIs such as `@Tool`, `ToolCallback`, and `ToolContext` belong to the Spring AI ecosystem; exact artifact packaging depends on the version. Only add another module when your source code actually uses APIs provided by that module.

Distinguish three independent tasks:

| Task | Handled by |
|---|---|
| Selecting aligned versions of Spring AI libraries | Spring AI BOM |
| Bringing the model provider integration onto the classpath | Provider starter or module |
| Supplying API key, endpoint, model name, and runtime settings | Application configuration and deployment environment |

For example, the API key should come from an environment variable or secret management system. Do not write keys into `pom.xml`, `build.gradle`, version catalog files, or source code. Importing a BOM does not configure credentials, choose a model, or automatically enable tool calling permissions on the provider side.

## Verifying resolved dependencies

After configuring, check the actual resolved versions rather than only reading the POM or build script.

### With Maven

Generate the effective POM to inspect dependency management after combining the parent and BOMs:

```bash
./mvnw help:effective-pom
```

Inspect the dependency tree for Spring AI artifacts:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
```

On Windows, use the `mvnw.cmd` wrapper instead of `./mvnw`:

```powershell
.\mvnw.cmd dependency:tree -Dincludes=org.springframework.ai
```

The output should show that active Spring AI artifacts resolve to consistent versions matching the selected BOM. If an artifact resolves to a different version, look for dependency management or an explicit version declaration affecting it.

### With Gradle

List dependencies on the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Trace the source deciding the version of a specific artifact:

```bash
./gradlew dependencyInsight --dependency spring-ai-core --configuration runtimeClasspath
```

On Windows, use `gradlew.bat`:

```powershell
.\gradlew.bat dependencyInsight --dependency spring-ai-core --configuration runtimeClasspath
```

`dependencyInsight` is useful when Gradle picks a version different from what you expected. Read the selection reasons to see whether the version came from a platform, constraint, transitive dependency, or direct declaration.

After verifying the graph, run the project's build and tests. The dependency tree confirms version resolution; it does not prove that API keys, model provider connectivity, or tool calling work properly at runtime.

## Troubleshooting common errors

| Symptom | Possible cause | How to check and resolve |
|---|---|---|
| `spring-ai-bom` not found | Wrong group/artifact, non-existent version, or unreachable repository | Check coordinates `org.springframework.ai:spring-ai-bom`, selected version, and artifact download logs. |
| Starter not found | Using an artifact name from another release line or choosing the wrong provider starter | Cross-check the starter name in documentation for the exact Spring AI version. |
| Spring AI modules have differing versions | A direct version declaration, another BOM, or another constraint is interfering | Use `effective-pom`, `dependency:tree`, or `dependencyInsight` to locate the version management source. |
| Build reports missing classes or `NoSuchMethodError` | Libraries on the classpath are incompatible or a module version was overridden | Inspect the full dependency graph, remove unnecessary overrides, and realign the release line. |
| IDE does not recognize APIs after adding BOM | BOM was imported but the needed starter/module wasn't declared, or IDE hasn't synced the build | Check the `dependencies` section, then reload the Maven/Gradle project. |
| Build succeeds but cannot call the model | Runtime settings, credentials, model, or provider tool calling support are unsuitable | Check environment configuration and runtime logs; a BOM does not solve these issues. |

When you need to override a specific dependency's version, identify the reason first, check compatibility with the remaining Spring AI modules, and document the decision. An override might silence one warning while introducing subtle runtime failures.

## Rules for keeping configuration stable

- Declare a single Spring AI version in one shared place; avoid repeating version numbers on individual starters.
- Choose the Spring AI release line from the compatibility table for your project's Java and Spring Boot versions.
- Use the same BOM across application modules that integrate Spring AI, unless there is a clear technical reason to separate versions.
- Avoid dynamic versions such as `+` or version ranges because build outcomes can change depending on when resolution runs.
- Do not mix old and new starters on the same classpath just because their artifact names look similar.
- Inspect the dependency graph whenever adding a provider, upgrading the BOM, or changing dependency management settings.
- Commit wrappers and build configuration in the repository so other team members can reproduce builds.
- Manage API keys and endpoints through environment configuration; do not commit secrets to the repository.

## Hands-on exercise

Create a small Spring Boot application to experiment with dependency configuration:

1. Choose Java and Spring Boot versions, then look up a compatible Spring AI release line.
2. Import `spring-ai-bom` using Maven or Gradle according to your project's build tool.
3. Add an appropriate model provider starter without specifying a version on the starter itself.
4. Run the dependency tree command and record the versions of the BOM, the starter, and `spring-ai-core`.
5. Temporarily add an explicit version declaration to one Spring AI artifact in a test setup, re-run the inspection command to identify the conflict source, and then remove that override.
6. Build and run a context startup test to confirm the starter is present on the classpath.

You have completed the exercise when you can explain which dependencies the BOM manages, which starters are pulled into the application, and from which source the build tool selected the final versions. This provides the foundation for subsequent lessons focusing on provider configuration and building tools with Spring AI.
