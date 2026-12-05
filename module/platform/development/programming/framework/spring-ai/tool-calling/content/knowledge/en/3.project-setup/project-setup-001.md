# Choosing a Compatible Combination of Java, Spring Boot, and Spring AI

A Spring AI project only starts reliably when the JDK, Spring Boot, Spring AI, and the build tool are all within supported versions. Picking the latest version of each component independently can create an incompatible combination: Maven or Gradle may fail to resolve dependencies, the application may fail at startup, or the API in examples may not exist in the installed version.

For the `SPRING_AI_TOOL_CALLING` module, project configuration must satisfy two goals. First, the libraries must be compatible so the Java application can start and invoke a chat model. Second, the model provider and specific model must support tool calling so the model can request the application to execute business methods. Adding a starter only connects the application to a provider; it does not guarantee that the selected model supports tool calling.

## Four components to choose together

When creating a project, consider the following four version layers:

| Component | Role | What to check |
|---|---|---|
| Java Development Kit (JDK) | Compiles and runs the application | Minimum version required by Spring Boot and libraries; JDK used by IDE, terminal, and CI |
| Spring Boot | Application foundation, auto-configuration, and baseline dependency management | Spring Boot line supported by Spring AI; bundled Spring Framework and build tool versions |
| Spring AI | Chat APIs, model providers, tool calling, and AI integrations | Compatible Spring Boot line, BOM, artifacts/starters, and API changes across versions |
| Maven or Gradle | Dependency resolution, compilation, testing, and packaging | Build tool version supported by Spring Boot and the wrapper committed with the project |

In addition to these four components, you need to choose a model provider suitable for your environment. For example, a project might use OpenAI, Anthropic, Google, Amazon Bedrock, or Ollama. Each provider has its own starter and configuration; tool calling support must also be verified at both the provider and model levels.

## Version compatibility matrix

Different Spring AI lines may require different Spring Boot lines. According to Spring AI and Spring Boot documentation checked on **27/11/2026**, you can use the following reference matrix:

| Spring AI Line | Compatible Spring Boot Line Cited in Documentation | Minimum Java Requirement |
|---|---|---|
| 2.1.x | 4.2.x | Java 17 or higher |
| 2.0.x | 4.0.x and 4.1.x | Java 17 or higher |
| 1.0.x | 3.4.x and 3.5.x | Java 17 or higher |

For a new project using the current stable releases at the time of verification, you can start with **Java 21, Spring Boot 4.2.0, and Spring AI 2.1.0**. Java 17 is the minimum required by the corresponding Spring Boot lines; Java 21 is used in the examples to provide a modern JDK setup while staying above the supported minimum.

If an existing project uses Spring Boot 4.0.x or 4.1.x, choose Spring AI 2.0.x according to the corresponding documentation. If the project is still on Spring Boot 3.4.x or 3.5.x, choose a Spring AI 1.x release documented as compatible with that Boot line. Do not upgrade Spring AI alone to 2.x while keeping Spring Boot 3.x. When choosing a specific patch release, always re-check the Project Setup page and upgrade notes for that exact release; the matrix may change as new releases ship.

Spring Boot 4.2.0 requires at least Java 17 and supports Maven 3.6.3 or later and Gradle 8.x from 8.14 or later, or Gradle 9.x. Third-party integrations may have higher requirements, so check the documentation of the model provider and any additional libraries used by the project.

## Choosing versions with Spring Initializr

For a new project, Spring Initializr at [start.spring.io](https://start.spring.io) generates a build skeleton matching your declared selections. A starting configuration for this module includes:

1. Choose Maven or Gradle according to your team's standard. If the project has no convention yet, either works well; prefer the tool the team has operational experience with and already uses in CI.
2. Choose Java 21 or a JDK supported by the selected Spring Boot line. Check both the JDK version running the application and the version used for compilation.
3. Choose Spring Boot 4.2.x when using Spring AI 2.1.x.
4. Add Spring Web if the application needs to expose HTTP endpoints.
5. Choose the exact model provider integration you need, such as OpenAI. Only add the starters that are actually needed to avoid pulling in unused libraries.
6. Download the project, open it in your IDE, and verify the build wrapper before writing business tools.

Spring Initializr is a helpful starting point, but it does not replace reading the compatibility matrix. If you must add Spring AI to an existing project, keep the current build structure and add the BOM and corresponding starter according to the Spring AI documentation.

## Managing dependencies with a BOM

Spring Boot and Spring AI provide two BOMs with distinct responsibilities:

- `spring-boot-dependencies` manages dependencies belonging to the Spring Boot ecosystem and baseline libraries controlled by Boot.
- `spring-ai-bom` manages Spring AI modules and starters within the same release.

A BOM (Bill of Materials) is a set of dependency version management rules. When importing a BOM, the build tool can pick versions tested together in the same release without declaring an explicit version for each artifact. This is especially useful when a project uses multiple Spring AI modules such as chat models, embeddings, vector stores, and tool calling.

You should not declare Spring AI modules with mixed versions or manually upgrade a baseline dependency managed by Spring Boot unless there is a verified compatibility reason. Arbitrary overrides can cause runtime errors such as `NoSuchMethodError`, `ClassNotFoundException`, or auto-configuration failures.

### Maven example

The example below uses Spring Boot 4.2.0, Spring AI 2.1.0, and the OpenAI starter. If you use another provider, replace the OpenAI starter with the corresponding starter from that provider's integration documentation.

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<properties>
    <java.version>21</java.version>
    <spring-ai.version>2.1.0</spring-ai.version>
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
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Here, the Spring Boot parent provides Boot's dependency management and default build configuration. The Spring AI BOM manages the AI starter version. Both versions are declared once at the top of the configuration, making upgrades intentional and easier to review.

If the project does not use `spring-boot-starter-parent`, you can import `org.springframework.boot:spring-boot-dependencies` using `dependencyManagement` in a similar way, and then import `spring-ai-bom`. Do not import multiple BOMs with conflicting rules without checking precedence and the dependency tree.

### Gradle Groovy DSL example

With Gradle, you can import BOMs using native platform support:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    implementation platform('org.springframework.ai:spring-ai-bom:2.1.0')

    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

The Boot BOM manages Spring Boot dependencies; the Spring AI BOM manages AI artifacts. `java.toolchain` instructs Gradle to use JDK 21 for compilation, even if the terminal's or IDE's default JDK differs. Make sure the build machine can download the required JDK toolchain or already has a suitable JDK installed.

If the project uses Kotlin DSL (`build.gradle.kts`), the syntax differs slightly, but the principle of importing `platform(...)` and choosing a single version for each BOM remains the same.

## Choosing a starter by model provider

Spring AI separates model integrations by provider. The starter brings the required auto-configuration and dependencies into the application. Only add the starter for the provider the application actually uses.

| Need | Example starter | What to verify |
|---|---|---|
| Using OpenAI | `spring-ai-starter-model-openai` | API key, selected model, and the model's tool calling capability |
| Using Ollama | `spring-ai-starter-model-ollama` | Ollama version, pulled model, and that model's tool calling capability |
| Using another provider | Starter published by Spring AI for that provider | Artifact name, connection settings, authentication, and supported features |

Do not mix artifact names across different releases. Spring AI has changed the naming of some starters and modules across major versions; therefore, copy dependencies from the documentation for the exact line you use rather than taking configuration from an old tutorial and combining it with a new BOM.

For tool calling, you need to verify three additional points:

1. The provider integration in the selected Spring AI version supports tool calling.
2. The specific model being configured supports function/tool calling via the API offered by the provider.
3. The account, endpoint, or deployment mode in use permits that feature; some models or endpoints have specific limitations.

A project may build successfully and yet the model still returns no tool calls if you choose an unsupported model, send an incorrect configuration, or use an endpoint that does not provide this capability.

## Configuring secrets and runtime environment

Do not hardcode API keys directly into `application.properties`, `application.yml`, build files, or the repository. Store secrets in environment variables or the runtime environment's secret manager.

Example OpenAI configuration in `application.properties`:

```properties
spring.ai.openai.api-key=${OPENAI_API_KEY}
```

Set the environment variable in PowerShell:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
```

On Linux or macOS:

```bash
export OPENAI_API_KEY="your-api-key"
```

When running in CI or containers, declare the secret in the deployment platform. Do not print environment variable values to logs and do not commit `.env` files containing real keys. If using Ollama or an internal model server, configure the base URL and model name according to the provider's instructions; you do not need to create an API key if the service does not require one.

## Verifying the JDK and build tool in use

A machine can have multiple JDKs installed at the same time. The `java -version` command shows the Java executable resolved from PATH, while the IDE, Maven, Gradle daemon, or CI may be using a different JDK. Check both the runtime environment and the toolchain configuration.

With Maven:

```powershell
java -version
.\mvnw.cmd -version
.\mvnw.cmd clean verify
.\mvnw.cmd dependency:tree
```

With Gradle:

```powershell
java -version
.\gradlew.bat --version
.\gradlew.bat clean test
.\gradlew.bat dependencies
```

The `mvnw` and `gradlew` wrappers help the team use the same build tool version without relying on globally installed versions. Commit the wrapper and verify its version in the repository. With Spring Boot 4.2.0, Maven requires 3.6.3 or higher; Gradle requires 8.14 or higher in the 8.x line, or the 9.x line.

After dependencies are resolved, verify:

- The build completes using the right JDK toolchain.
- The dependency tree has no unexpected multiple versions of Spring AI.
- The application context starts up and auto-configuration recognizes the starter.
- Provider configuration loads without leaking the API key.
- An integration test can call a real model or suitable test model and confirm that a tool call is generated, executed, and returns a result.

A successful `compile` only confirms that source code and dependencies are compatible at compile time. It does not prove that credentials, networking, the model endpoint, or tool calling functionality work.

## Recognizing and resolving compatibility errors

| Symptom | Common cause | Where to check |
|---|---|---|
| `UnsupportedClassVersionError` or class file version error | Runtime JDK is lower than what the dependency was compiled against | Check `java -version`, Maven/Gradle JVM, IDE, and toolchain |
| `NoSuchMethodError` or `NoClassDefFoundError` | Spring/Spring AI modules are from mismatched version lines or a dependency was overridden | Inspect `dependency:tree` or Gradle dependency report; compare BOM and release notes |
| Artifact not found | Incorrect artifact ID, version, repository, or proxy/mirror configuration | Cross-check starter name in the exact release docs and inspect Maven Central/mirror |
| Application fails to create `ChatModel`/`ChatClient` bean | Missing starter, missing provider configuration, or auto-configuration not activated | Check dependencies, properties, and auto-configuration condition evaluation logs |
| Chat responds but does not call tools | Model/endpoint does not support tool calling or tool definitions are not passed properly | Check model capabilities, provider docs, request/response, and tool configuration |
| IDE compiles cleanly but CI fails | Different JDK, build wrapper, or environment variables between environments | Compare toolchain, wrapper version, and CI secrets/config |

Do not fix these errors by arbitrarily pinning a version for a transitive dependency. First, identify which dependency pulls in the unwanted version, then adjust the BOM or the Spring Boot/Spring AI version according to the supported matrix.

## Practical workflow for choosing a stack in a real project

You can apply the following workflow whenever initializing or upgrading a module:

1. **Identify the Spring Boot line currently used or required.** New projects can pick the latest stable line; existing projects must consider library compatibility and upgrade timelines.
2. **Choose a compatible Spring AI line.** Read Spring AI's Project Setup guide to confirm the minimum Boot and Java versions.
3. **Choose the JDK.** Use a JDK that meets the highest requirement among your dependencies; standardize the version across IDE, terminal, toolchain, and CI.
4. **Choose Maven/Gradle and its wrapper.** Use a build tool version supported by Boot, and commit the wrapper for reproducible builds.
5. **Import the BOMs and add the right provider starter.** Let the BOMs manage versions and avoid pinning individual AI modules separately.
6. **Configure secrets and endpoints.** Put API keys in secrets or environment variables; verify the actual model supports tool calling.
7. **Build, run, and test.** Verify the dependency tree, application context, and a complete tool calling flow.
8. **Document version decisions.** Record the chosen versions, rationale, references, and upgrade path so other team members can reproduce the environment.

## Conclusion

Choosing a compatible combination starts with the Spring AI line, because that line determines which Spring Boot series the project needs; from there, you choose the JDK, build tool, and provider starter. With a new setup based on the stable documentation as of 27/11/2026, Java 21 + Spring Boot 4.2.0 + Spring AI 2.1.0 is an appropriate starting point. Use the Spring Boot BOM and Spring AI BOM to manage dependencies, verify that your model supports tool calling, and validate the entire flow with a build and integration test.

## References

- [Spring AI 2.1 Project Setup](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/get-started/project-setup.html) — Java/Spring Boot requirements, Spring AI BOM, and Maven/Gradle configuration.
- [Spring AI Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html) — Spring Initializr, repositories, and dependency management.
- [Spring AI 1.0 Getting Started](https://docs.spring.io/spring-ai/reference/1.0/getting-started.html) — compatibility of Spring AI 1.0.x with Spring Boot 3.4.x and 3.5.x.
- [Spring Boot 4.2 System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) — Java requirements and Maven/Gradle versions.
- [Spring AI Releases](https://github.com/spring-projects/spring-ai/releases) — status and release notes of Spring AI.
