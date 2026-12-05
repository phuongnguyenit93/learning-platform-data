# Setup

## Choosing Compatible Java, Spring Boot, and Spring AI Versions

A Spring AI project can only build and run reliably when the versions of Java, Spring Boot, Spring AI, and the provider starter fall within mutually compatible ranges. Independently picking the latest version of each component can produce an invalid dependency graph, compilation errors, or application startup failures.

The safe rule is to choose a Spring AI release train first, check the compatibility documentation for that exact release, and then choose a supported Spring Boot and Java version. Next, use a BOM to manage Spring AI artifact versions uniformly and verify the dependency graph through the project's own build.

```mermaid
flowchart TD
    A[Identify JDK on development machine and runtime environment] --> B[Choose Spring AI release train]
    B --> C[Check Spring Boot and Java requirements for that release]
    C --> D{Do the versions intersect?}
    D -->|No| B
    D -->|Yes| E[Select supported starter and provider]
    E --> F[Manage versions with BOM]
    F --> G[Build and inspect dependency graph]
    G --> H{Compile and start successfully?}
    H -->|No| I[Read errors and cross-check versions]
    I --> C
    H -->|Yes| J[Record verified version set]
```

### 1. Understand the Role of Each Version

| Component | What does it determine? | What to check |
| --- | --- | --- |
| Java JDK | Language features, bytecode, JDK APIs, and JVM used to compile/run | Minimum version required by Spring Boot, Spring AI, and provider libraries; actual JDK in the deployment environment |
| Spring Boot | Foundation for configuration management, auto-configuration, dependencies, and application lifecycle | Versions of Spring Framework, Spring Security, Spring Web, and libraries managed with that release |
| Spring AI | Abstractions such as `ChatModel`, `ChatClient`, `Prompt`, `ChatResponse`, embeddings, and provider integrations | Compatibility matrix with Spring Boot, Java, and starter names in that exact release train |
| Provider starter | Connection to a specific model provider | Artifact availability in the selected release, Java SDK, model capabilities, and required configuration |
| Build tool | How dependencies are resolved and builds are executed | Maven/Gradle wrapper version compatible with the JDK and plugins in use |

The JDK installed on your machine is not necessarily the JDK the build actually uses. Maven can run using `JAVA_HOME`, while Gradle may use the Gradle daemon's JVM or a separately configured toolchain. CI environments, containers, and deployment servers must also be checked independently.

### 2. Start by Choosing a Spring AI Release Train

Spring AI publishes artifacts under a release train. Modules within the same release train are designed to work together. Therefore, when choosing `spring-ai-core`, a provider starter, a vector store module, or other modules, keep them in the same release train and let the BOM manage versions.

The version selection order should be:

1. Identify the functional requirements and providers needed, such as chat, embedding, image input, or tool calling.
2. Choose a Spring AI release that includes the required integrations.
3. Open the official documentation for that exact release to verify supported Spring Boot and Java versions.
4. Select a Spring Boot version within the range supported by that release.
5. Select a JDK that satisfies the requirements of Spring Boot, Spring AI, the provider starter, and the deployment environment.
6. Confirm that the Maven or Gradle wrapper version can run with the chosen JDK.

Do not infer compatibility just because two artifacts can be downloaded from Maven Central. Resolving successfully does not prove they were tested together or can start up reliably.

**Sources to verify versions:** the system requirements and installation guide for the exact Spring AI release; Spring AI and Spring Boot release notes; provider starter documentation; official artifact metadata and dependency management. If the documentation does not state a specific combination, record it as unverified rather than guessing.

### 3. Read the Compatibility Matrix Properly

When consulting documentation, verify exactly which version branch the page applies to. Guides for a snapshot, milestone, or newer release may differ from the stable release your project uses.

| Information to look up | Questions to answer |
| --- | --- |
| Spring AI version | Does the documentation describe a stable release, milestone, or snapshot? |
| Spring Boot | Which Boot branches does the release train support? Is there a minimum or maximum version requirement? |
| Java | What is the minimum JDK? Is the intended deployment JDK within the supported range? |
| Provider | Does the required starter exist in that release? Does it have separate SDK or configuration requirements? |
| Additional modules | Do vector store, observability, MCP, or other modules belong to the same release train and have their own compatibility requirements? |
| Build tool | Do Maven/Gradle and plugins support the chosen JDK? |

A valid version set must satisfy all conditions simultaneously. If the application is constrained to an older Spring Boot version, look for a Spring AI release that supports that version. If no release meets the functional requirements, consider upgrading Spring Boot or adjusting the integration scope.

### 4. Manage Spring AI Dependencies with a BOM

A BOM (Bill of Materials) declares an aligned set of dependency versions. Spring AI provides a BOM so artifacts belonging to the same release train use consistent versions. Once the BOM is imported, you usually do not need to declare individual versions for each Spring AI starter.

Example Maven dependency management section:

```xml
<properties>
    <!-- Choose a value from a verified release train. -->
    <spring-ai.version>SPRING_AI_RELEASE_VERSION</spring-ai.version>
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
    <!-- Example starter; confirm the artifact name in the selected release documentation. -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

`SPRING_AI_RELEASE_VERSION` is a placeholder in the example; replace it with the chosen stable version number before building. The Spring Boot version is declared separately in `spring-boot-starter-parent` or via the Spring Boot BOM depending on your project's dependency management setup. Choose the Boot version according to the compatibility matrix of the Spring AI release you use.

With Gradle Kotlin DSL, you can import the BOM using `platform`:

```kotlin
val springAiVersion = "SPRING_AI_RELEASE_VERSION"

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Replace `SPRING_AI_RELEASE_VERSION` with the actual version. The starter name in the example illustrates just one provider; use the exact artifact published in that release's documentation. If the project uses a different provider, add only the corresponding starter and avoid putting unnecessary providers on the classpath.

Do not mix Spring AI modules from disparate versions, such as `spring-ai-core` from one release and a provider starter from another. Nor should you manually override versions of Spring Framework or foundational libraries managed by Spring Boot without a specific reason and compatibility verification.

### 5. Choose the JDK for Development, Build, and Deployment

Distinguish three environments:

- **Development machine:** The JDK used by the IDE, terminal, and build tool.
- **CI/build:** The JDK used to compile, run tests, and package the application.
- **Runtime:** The JRE/JDK inside the container or server running the application.

These environments must be consistent regarding the Java level the application targets. If you compile with a newer JDK but deploy on an older runtime, the application may fail due to unsupported bytecode or APIs.

With Maven, configure `maven.compiler.release` or the `java.version` property to match the Java version supported by the chosen Spring Boot/Spring AI combination. With Gradle, use a Java toolchain to specify the compiler and verify the JVM running the Gradle daemon. Do not rely solely on IDE settings because CI and runtime may use different JDKs.

Example Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        // Replace with the Java level supported by the chosen version set.
        languageVersion = JavaLanguageVersion.of(JAVA_VERSION)
    }
}
```

`JAVA_VERSION` in the example is a placeholder and must be replaced with the actual Java version integer. Afterward, confirm `java -version`, `./mvnw -version` or `./gradlew -version`, and configure the runtime image for the same compatibility level.

### 6. Select the Right Starter and Avoid Unnecessary Dependencies

Spring AI includes multiple integration groups. Depending on the release, artifact names and starter organization may change; therefore, look up the dependency catalog for the exact version chosen.

| Need | Dependency group to look for |
| --- | --- |
| Call chat models | Provider's chat model starter |
| Generate embeddings | Suitable embedding model starter |
| Store and query vectors | Vector store integration matching the data store |
| Retrieve data | Retrieval abstractions or support modules required by the application architecture |
| Observe AI calls | Metrics, tracing, and observability integrations supported by the release |

Not every provider supports the exact same features. Before picking a starter, verify whether the target model supports the modalities, streaming, structured output, tool calling, and context limits you need. Features may depend simultaneously on the Spring AI version, the provider API, and the specific model.

Only add dependencies for capabilities the application actually uses. A smaller classpath reduces dependency conflicts, build time, and configuration surface area. If you need multiple providers for fallback or comparison, design explicit beans, qualifiers, and separate configurations instead of letting auto-configuration create ambiguous beans.

### 7. Inspect the Dependency Graph After Configuration

After updating the BOM and starters, run the build via the project's wrapper to verify with the exact build tool version locked by the team.

With Maven:

```bash
./mvnw -version
./mvnw help:effective-pom
./mvnw dependency:tree
./mvnw clean verify
```

On Windows, you can use `mvnw.cmd` instead of `./mvnw`.

With Gradle:

```bash
./gradlew -version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
./gradlew clean test
```

On Windows, you can use `gradlew.bat` instead of `./gradlew`.

When reviewing the output, check that:

- All Spring AI artifacts resolve to the intended release train.
- Only the necessary starters/providers appear on the runtime classpath.
- No versions of Spring Framework, Reactor, Jackson, or foundational libraries are unexpectedly pulled away from the managed dependency set.
- No dependencies have their versions forced via constraints, exclusions, or direct version declarations unintended by the team.
- The build and tests run with the exact target JDK.

If the build succeeds but the application fails at startup, check the auto-configuration logs, missing or duplicate beans, provider configuration, and environment variables. If the build fails while resolving dependencies, review artifact coordinates, repositories, the BOM, and the release version; do not fix it by adding arbitrary versions to individual dependencies.

### 8. Lock Versions for Reproducible Builds

Once a compatible combination has been chosen, record at least:

| Component | Value to record |
| --- | --- |
| JDK | JDK vendor and version used in CI/runtime |
| Spring Boot | Parent or BOM version |
| Spring AI | Release train/BOM version |
| Provider | Starter, model, and API version if configured |
| Build tool | Maven/Gradle wrapper and related plugin versions |
| Runtime image | Base image and pinned tag |

Commit the Maven Wrapper or Gradle Wrapper along with the build configuration so all machines use the same build tool version. In CI, explicitly declare the JDK and use the wrapper. For containers, avoid overly generic image tags when reproducible builds are needed; image updates should be accompanied by testing.

Do not use `SNAPSHOT`, milestone, or preview versions in production environments without clear intent. If you need to evaluate a preview build for a feature, separate it from the stable configuration and record the exact repository and version used.

### 9. Upgrade Workflow When Changing Versions

When upgrading Spring Boot or Spring AI, do not change versions en masse without control. Follow this sequence:

1. Read the release notes and upgrade guide for the target version.
2. Re-check the Java, Boot, Spring AI, and provider starter compatibility matrix.
3. Upgrade the BOM or parent as a verified version pair.
4. Check for changes in artifact names, packages, configuration properties, and deprecated or removed APIs.
5. Inspect the dependency tree for conflicting versions or unexpectedly pulled libraries.
6. Run compilation, tests, a context startup test, and a single provider call in a test environment.
7. Record the new version set along with verification results so the team can reproduce it.

When errors occur, identify the failing layer first: Java compiler/runtime, Spring Boot auto-configuration, Spring AI API, provider SDK, or connection configuration. This isolates the necessary change and avoids treating symptoms by arbitrarily forcing dependency versions.

### 10. Pre-Development Checklist

- [ ] Selected a Spring AI release train that includes the required features.
- [ ] Cross-checked the exact release's documentation to confirm supported Spring Boot versions.
- [ ] JDKs on development machine, CI, and runtime meet the requirements.
- [ ] Maven/Gradle wrapper is compatible with the JDK.
- [ ] Spring AI BOM manages Spring AI artifacts from the same release train.
- [ ] Provider starter name is confirmed in the chosen version's documentation.
- [ ] No individual versions are declared that unintentionally diverge from the BOM.
- [ ] Dependency tree has no unexpected conflicts.
- [ ] Build, tests, and application startup succeed in a test environment.
- [ ] Verified version set is recorded in the repository or project documentation.

### Summary

Choose a compatible Java, Spring Boot, and Spring AI combination by starting with the Spring AI release train, consulting the official compatibility matrix, and selecting a Boot and JDK version within the supported range. Use a BOM to align Spring AI artifacts, pick the right provider starter, and verify the dependency graph using the Maven or Gradle wrapper. Once the build and startup succeed, lock the JDK, Boot, Spring AI, provider, and build tool versions so every environment can reproduce the exact same configuration.
