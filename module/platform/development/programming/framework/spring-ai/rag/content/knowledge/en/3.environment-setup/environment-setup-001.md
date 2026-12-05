# Choosing a Compatible Java, Spring Boot, and Spring AI Combination

To start building a **SPRING_AI_RAG** application, you must choose a compatible set of tool versions before adding models, document readers, and vector stores. Spring AI provides the APIs for chat models, embeddings, retrieval, and RAG; Spring Boot manages the application lifecycle and auto-configures integrations; the JDK provides the compilation and runtime environment. If these three components are on misaligned release trains, the project can suffer dependency resolution errors, compilation errors, or startup failures even when the source code looks correct.

As of November 28, 2026, a stable choice for a new project is **JDK 21, Spring Boot 4.2.x, and Spring AI 2.1.x**. Spring AI 2.1.0 is the current stable release on this branch; the documentation requires Java 17 or higher and Spring Boot 4.2.x. Java 17 is the minimum requirement, while Java 21 is a practical choice for teams wanting a widely used LTS release. If your organization has standardized on JDK 25 and thoroughly tested all related libraries, you can use JDK 25 since Spring Boot 4.2.0 supports Java versions 17 through 27.

## 1. Understanding the Role of Each Version

The three version numbers you need to manage serve different purposes:

- **Java/JDK** determines the language version, bytecode, and runtime used by the application. Install a full JDK rather than just a JRE, because the build process needs `javac` and development tools.
- **Spring Boot** determines the Spring foundation, auto-configuration, starters, build plugins, and foundational dependencies. Boot also sets the minimum Java version and supported build tool versions.
- **Spring AI** provides the integration modules for models, embeddings, vector stores, document readers, and RAG. The Spring AI version must match the Spring Boot branch that the project supports.

You cannot infer that two frameworks are compatible just because their major version numbers match. Always check Spring AI's compatibility table before selecting Spring Boot, and then verify the JDK and build tool requirements of that corresponding Spring Boot release.

## 2. Compatibility Matrix You Need to Know

The table below summarizes the release trains published in the Spring AI documentation at the time of writing:

| Spring AI | Compatible Spring Boot | Minimum Java | When to Choose |
| --- | --- | --- | --- |
| 2.1.x | 4.2.x | 17 | New projects using the current release train |
| 2.0.x | 4.0.x or 4.1.x | 17 | Projects currently on Spring Boot 4.0 or 4.1 |
| 1.1.x | 3.5.x | 17 | Existing projects that need to stay on Spring Boot 3.5 |

For a new project at the time of this lesson, you can choose the following stack:

| Component | Recommended Version | Reason |
| --- | --- | --- |
| JDK | 21 LTS | Above the minimum requirement, well suited for compiling and running the application |
| Spring Boot | 4.2.0 or latest stable 4.2.x patch | On the same release train as Spring AI 2.1.x |
| Spring AI | 2.1.0 or latest stable 2.1.x patch | Provides aligned BOM and starters within the same branch |
| Maven | 3.6.3 or higher | Meets Spring Boot 4.2 support requirements |
| Gradle | 8.14 or higher in the 8.x branch, or 9.x | Meets Spring Boot 4.2 support requirements |

Specific version numbers change over time. When starting a new project, check the Spring AI Project Setup page and Spring Boot System Requirements again to pick the latest stable patch on the right branch. Do not default to `SNAPSHOT`, `M` (milestone), or `RC` releases for production environments; those are development or pre-release builds.

### Why Stay on the Right Release Train?

Spring AI 2.1.x is built for Spring Boot 4.2.x. If you add Spring AI 2.1.x to a project still running Spring Boot 3.5.x, Maven might resolve some artifacts, but the underlying APIs or core dependencies will no longer align. The result can be `NoSuchMethodError`, `ClassNotFoundException`, auto-configuration failures, or compilation errors.

When maintaining a legacy system, you should not upgrade Spring AI alone to the latest branch. Choose one of two controlled approaches: keep the current Spring Boot version and use the compatible Spring AI branch, or plan a coordinated upgrade of Spring Boot, JDK, build plugins, and integration libraries together. Upgrading requires re-running tests and checking for API changes in the application.

Spring Boot manages Spring Framework and many foundational library versions via dependency management. Avoid arbitrarily overriding Spring Framework, Jackson, Reactor, or other core library versions to fix a dependency issue; first identify which module is pulling in an incompatible version.

## 3. Preparing the JDK and Build Tool

### Installing the JDK

Install a JDK 21 distribution from a vendor matching your team's policy, such as Eclipse Temurin, Amazon Corretto, Azul Zulu, or Oracle JDK. The key requirement is that the distribution matches your operating system, CPU architecture, and organization's security update policy.

After installation, check both the Java runtime and compiler:

```bash
java -version
javac -version
```

Both commands must display the same major version that the project intends to use. If `java` runs one version while `javac` belongs to another, check `PATH` and `JAVA_HOME`.

On Windows PowerShell, you can inspect the executable paths and `JAVA_HOME` value:

```powershell
Get-Command java
Get-Command javac
$env:JAVA_HOME
```

On macOS or Linux:

```bash
which java
which javac
echo "$JAVA_HOME"
```

`JAVA_HOME` should point to the JDK root directory, not the `bin` directory. Your IDE, Maven or Gradle, terminal, and CI pipeline must use the same JDK major version to avoid situations where a project builds locally on a personal machine but fails in CI.

### Choosing Maven or Gradle

Spring Boot supports both Maven and Gradle. Choose the tool your team is accustomed to operating; for lessons and Maven examples, you can start with the Maven Wrapper generated by Spring Initializr. The wrapper locks the Maven version for the project, ensuring all team members and CI use the same build tool regardless of system-wide installations.

| Tool | Spring Boot 4.2 Support Level | Verification Command |
| --- | --- | --- |
| Maven | 3.6.3 or higher | `./mvnw -version` or `mvnw.cmd -version` |
| Gradle | 8.14 or higher in the 8.x branch, or 9.x | `./gradlew --version` or `gradlew.bat --version` |

Always prefer `mvnw`/`mvnw.cmd` or `gradlew`/`gradlew.bat` included in the repository. Do not manually upgrade the wrapper version on your personal machine without updating and reviewing the change in the repository.

### Configuring the IDE

In IntelliJ IDEA, Eclipse, or VS Code, set the project SDK/JDK to the same major version used by the build. Also check the Maven runner JRE or Gradle JVM; some IDEs use a separate JDK for importing and building. If the project defines a Java toolchain, let the IDE pick up that configuration instead of manually selecting a different JDK.

## 4. Creating a Project with Spring Initializr

Spring Initializr at [start.spring.io](https://start.spring.io/) generates a project skeleton with the selected versions and dependencies. With the recommended stack, select:

| Field | Value |
| --- | --- |
| Project | Maven or Gradle per team standard |
| Language | Java |
| Spring Boot | 4.2.x stable |
| Group | e.g., `com.example` |
| Artifact | e.g., `rag-service` |
| Packaging | Jar |
| Java | 21 |
| Dependencies | Spring Web and the model starter for your intended provider |

For RAG, you can add the corresponding vector store once you have decided on PostgreSQL/PGVector, Redis, Qdrant, Elasticsearch, or another system. Only add document readers once you have identified the data source formats, such as PDF, HTML, or Markdown. Adding every starter upfront bloats the classpath and can trigger unnecessary auto-configurations.

After downloading the project, extract it into your working directory, open the root folder in your IDE, and inspect `pom.xml` or `build.gradle`. Do not rely solely on what you picked on the Initializr page; the build file is the actual configuration used by Maven or Gradle.

## 5. Managing Dependencies with the Spring AI BOM

Spring AI publishes a Bill of Materials (BOM) named `spring-ai-bom`. The BOM manages synchronized versions for Spring AI modules and starters. The Spring AI BOM does not manage Spring Boot versions; that is handled by the Spring Boot parent POM or the `spring-boot-dependencies` BOM.

Important rules:

1. Use the Spring Boot parent/BOM to manage Spring Boot dependencies.
2. Import the Spring AI BOM from the branch compatible with Spring Boot.
3. Declare the starters you need without specifying individual versions if the BOM already manages them.
4. Do not mix Spring AI modules from different branches or add outdated dependencies just because an older tutorial used different artifact names.

### Maven Example

The example below uses Spring Boot 4.2.0, Spring AI 2.1.0, and JDK 21. The application uses Spring MVC and OpenAI as the model provider. Once a vector store is chosen, add the corresponding starter to the same dependency list.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>rag-service</artifactId>
    <version>0.0.1-SNAPSHOT</version>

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
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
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

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

`spring-boot-starter-webmvc` is the recommended Spring MVC starter for new servlet web applications on Spring Boot 4. The legacy `spring-boot-starter-web` starter may still appear in upgraded projects, but it has been marked deprecated in favor of migrating to `spring-boot-starter-webmvc`.

If you choose PGVector, add the following dependency and configure PostgreSQL/DataSource according to the PGVector integration documentation:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>
```

If you choose Ollama as a locally running model provider, replace the OpenAI starter with `spring-ai-starter-model-ollama` and configure the model name pulled onto your machine. Only declare a single default chat model starter if the application needs one auto-configured `ChatModel`; when using multiple models, configure beans and model selection explicitly.

### Gradle Groovy DSL Example

With Gradle, you can import both the Spring Boot BOM and Spring AI BOM using `platform`:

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

    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

You do not need to declare versions for individual starters already managed by the BOM. If using Kotlin DSL (`build.gradle.kts`), the equivalent syntax uses `implementation(platform("group:artifact:version"))`.

## 6. Choosing the Right Model Provider and Vector Store

Framework versions are only one part of the environment. A RAG application also needs a model to generate answers, a model to create embeddings, and a place to store vectors along with metadata. One provider can support both chat and embeddings; you can also use two separate providers if warranted by quality, cost, or data requirements.

| Choice | Suitable When | What to Confirm First |
| --- | --- | --- |
| Cloud Model APIs | You want to get started quickly without operating GPUs yourself | API keys, quotas, data regions, token pricing, rate limits, and embedding models |
| Ollama or Local Models | You need local experimentation or data control in a private environment | RAM/VRAM, pulled models, inference speed, endpoints, and embedding capability |
| PostgreSQL + PGVector | You already use PostgreSQL and want to store business data alongside vectors | Extension, PostgreSQL version, embedding dimension, indexes, and backups |
| Redis, Qdrant, Elasticsearch, or Other Vector Stores | You already have a suitable platform or need specific search characteristics | Starter, metadata filtering, hybrid search, scalability, and operations |

For RAG, check at least three data compatibility points:

- **Embedding model** must be supported by the corresponding Spring AI starter/module and have an active endpoint in the application runtime environment.
- **Vector dimension** of the index must match the vector dimensions produced by the embedding model. When changing embedding models or dimensions, you may need to recreate the index and re-embed existing documents.
- **Ingest and query embeddings** must use the same model or models designed to be compatible. Switching models while still querying an old index can degrade search quality.

Choose a vector store based on metadata filtering and access control capabilities, backup/restore, latency, data scale, operational cost, and team skills. Do not choose one simply because its starter is easy to add to `pom.xml`; RAG typically requires retrieval filtered by tenant, version, and document status.

## 7. Configuring Connection Credentials Safely

Do not hardcode API keys directly into source code, committed `application.yaml` files, or build files. Retrieve secrets from environment variables, a secret manager, or your deployment platform's secret injection mechanism.

Example `src/main/resources/application.yaml` for OpenAI:

```yaml
spring:
  application:
    name: rag-service
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

On Windows PowerShell, set the variable for the current terminal session and run the application:

```powershell
$env:OPENAI_API_KEY = "<your-api-key>"
.\mvnw.cmd spring-boot:run
```

On macOS or Linux:

```bash
export OPENAI_API_KEY="<your-api-key>"
./mvnw spring-boot:run
```

Variable names and properties depend on the model provider. With Ollama, an example chat model configuration might be:

```yaml
spring:
  ai:
    ollama:
      chat:
        model: llama3.2
```

The name `llama3.2` is only an example; you must pull the corresponding model and verify that the Ollama endpoint is running. Embedding models have their own provider-specific configurations and must be declared when building the indexing/querying pipeline.

For production environments, prefer a secret manager or container/CI platform secrets mechanisms. Restrict API key permissions, rotate keys periodically, and never print secret values to logs. If a key has not been provisioned yet, you can still compile the project and run tests that do not call the model; integration tests against a provider require valid credentials and network connectivity.

## 8. Verifying the Environment After Creating the Project

After configuring the build file, run checks in order:

```bash
java -version
javac -version
./mvnw -version
./mvnw clean test
```

On Windows, use `mvnw.cmd` instead of `./mvnw`. If using Gradle:

```bash
./gradlew --version
./gradlew test
```

Verify that the build resolves dependencies properly:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.boot,org.springframework.ai
```

Or with Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

The output should show Spring AI modules belonging to the selected branch and Spring Boot dependencies on the correct release train. If the same library appears with multiple versions, inspect the dependency tree to identify which direct or transitive dependency is pulling in an unexpected version.

Once your API key and model provider are ready, run the application with `./mvnw spring-boot:run` or `./gradlew bootRun`, and send a test chat request. For RAG, the next smoke test step must confirm that the embedding model works, documents are written to the vector store, and queries return a `Document` with source metadata. Simply checking that a chat endpoint succeeds is not enough to conclude that the RAG pipeline is working.

## 9. ChatClient Smoke Test Example

The model starter auto-configures `ChatClient.Builder` when dependencies and properties are valid. A simple local endpoint can verify that the application is able to call the model:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AiSmokeController {

    private final ChatClient chatClient;

    AiSmokeController(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @GetMapping("/internal/ai-smoke")
    String ask(@RequestParam(defaultValue = "What is RAG?") String question) {
        return this.chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

Run the application locally and call:

```bash
curl "http://localhost:8080/internal/ai-smoke"
```

This endpoint is for local testing only. Before deploying, restrict access, enforce quotas, and avoid exposing test endpoints publicly. For RAG applications, add tests for embeddings, vector store, access-control filters, document retrieval, and citation mapping.

## 10. Common Environment Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `invalid target release` or `release version ... not supported` | The JDK used by Maven/Gradle is lower than the Java target | Check `java -version`, `javac -version`, `mvnw -version`, and the IDE build JDK |
| `UnsupportedClassVersionError` | The Java runtime is lower than the compiled bytecode version | Align the runtime JDK with the project's Java target |
| Cannot resolve Spring AI artifacts | Missing Maven Central, wrong artifactId, or non-existent version | Verify the BOM, starter names, and repositories against documentation for the exact release |
| `NoSuchMethodError` or `ClassNotFoundException` at startup | Mixed Spring AI, Spring Boot, or foundational library branches | Inspect the dependency tree; use the matching release train and remove unnecessary overrides |
| Missing `ChatModel` or multiple model beans | Starter not added, misconfigured provider, or multiple providers auto-configuring simultaneously | Check dependencies, API key, properties, and default bean selection |
| Authentication error when calling model | Invalid or expired API key, insufficient quota, or environment variable not passed to the process | Check variable name, key permissions, and account status; never log keys |
| Chat works but RAG finds no documents | Embeddings not configured, vector store not ready, or incorrect filters | Check embedding model, dimension, index, metadata, and query directly |
| Works locally on personal machine but fails in CI | Different JDK, wrapper, environment variables, or profiles | Standardize JDK/toolchain, commit the wrapper, and configure secrets in CI |

## 11. Checklist Before Starting RAG Development

- [ ] Selected the right JDK major version and pointed `JAVA_HOME` to the JDK.
- [ ] IDE, Maven/Gradle, and CI use the same Java toolchain.
- [ ] Spring Boot and Spring AI belong to a documented, supported release train pair.
- [ ] Using Maven/Gradle Wrapper with a build tool version supported by Spring Boot.
- [ ] Imported the Spring AI BOM and avoided assigning standalone versions to individual starters.
- [ ] Selected a model provider with appropriate chat and embedding models.
- [ ] Selected a vector store and confirmed metadata filtering, dimensions, backups, and operations.
- [ ] API keys are supplied via environment variables or a secret manager, never committed to Git.
- [ ] `clean test` succeeds and the dependency tree shows no unexpected versions.
- [ ] Verified chat, embeddings, and vector retrieval with corresponding smoke tests.

## References

- [Spring AI — Project Setup](https://docs.spring.io/spring-ai/reference/get-started/project-setup.html): Java and Spring Boot requirements, BOM, and adding dependencies for Maven/Gradle.
- [Spring AI — Quickstart](https://docs.spring.io/spring-ai/reference/get-started/quickstart.html): creating a project, adding the OpenAI starter, configuring an API key, and calling `ChatClient`.
- [Spring AI — Modules and Starters](https://docs.spring.io/spring-ai/reference/reference/modules.html): list of model starters, vector store starters, and integration modules.
- [Spring AI — GitHub README](https://github.com/spring-projects/spring-ai): compatibility matrix of Spring AI and Spring Boot branches.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): minimum Java and supported Maven/Gradle versions.
- [Spring Boot — Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html): starters and build configuration.
