# Identify Compatible Spring AI, Spring Boot, and JDK Versions

Before adding `EmbeddingModel` and `VectorStore` to your application, you need to choose a compatible set of Spring AI, Spring Boot, and JDK versions. These three components are tightly coupled: Spring AI is released in branches corresponding to specific Spring Boot lines; each Spring Boot line in turn specifies a minimum JDK, a supported JDK range, and build tool versions.

For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, version selection directly affects the embedding model dependencies, vector store adapters such as PGvector, auto-configuration, and the APIs that Java examples can use. Therefore, you should lock down the version set before creating the project and keep them consistent throughout the learning process.

## 1. Understand the Three Version Layers to Check

### Spring Boot

Spring Boot manages the application foundation: Spring Framework, auto-configuration, starters, logging, web, JDBC, configuration, and many other foundational dependencies. The Spring Boot version determines the Spring foundation that integrated libraries must be compatible with.

### Spring AI

Spring AI provides abstractions such as `EmbeddingModel`, `VectorStore`, `Document`, `SearchRequest`, and starters for integrating model providers or vector databases. Spring AI is released in branches corresponding to specific Spring Boot lines. You cannot pick an arbitrary Spring AI version just because it is the latest on Maven Central.

### JDK

The JDK is the Java toolkit used to compile and run the application. The JDK version must meet the minimum requirement of Spring Boot and all related libraries. You must distinguish between the JDK running Maven/Gradle and the Java version that the project targets for compilation. These two settings can differ and both must be checked.

The selection relationship can be described as follows:

```mermaid
flowchart TD
    A[Choose Spring AI branch] --> B[Identify compatible Spring Boot line]
    B --> C[Check JDK requirements of Spring AI and Spring Boot]
    C --> D[Check Maven or Gradle]
    D --> E[Choose starters and adapters for the same version line]
    E --> F[Build, test run, and verify dependencies]
```

## 2. Spring AI and Spring Boot Compatibility Matrix

As of November 28, 2026, the compatibility matrix published in the official Spring AI project README has the following main lines:

| Spring AI Branch | Compatible Spring Boot Line | Minimum JDK | When to Choose |
|---|---|---:|---|
| Spring AI 2.1.x | Spring Boot 4.2.x | 17 | New projects that can use Spring Boot 4.2 |
| Spring AI 2.0.x | Spring Boot 4.1.x | 17 | Projects standardizing on Spring Boot 4.1 |
| Spring AI 1.1.x | Spring Boot 3.5.x | 17 | Existing applications currently using Spring Boot 3.5 |
| Spring AI 1.0.x | Spring Boot 3.4.x or 3.5.x per 1.0 documentation | 17 | Legacy projects needing to maintain compatibility with Spring AI 1.0 |

Representative stable releases available at the time of checking include Spring AI 2.1.0, 2.0.3, 1.1.8, and 1.0.9. Spring AI 2.1.0 was announced GA on November 20, 2026, and is built on Spring Boot 4.2.0. Spring Boot 4.2.0 was released on November 19, 2026.

**Note on the 1.1 branch documentation:** some Getting Started pages labeled version 1.1 still state Spring Boot 3.4.x and 3.5.x. The branch compatibility table in the project README and maintainer confirmation indicate that Spring AI 1.1.x corresponds to Spring Boot 3.5.x. When choosing a new patch on the 1.1 branch, prioritize the release branch compatibility matrix rather than relying solely on general notes that may not have been updated.

Do not infer compatibility solely from major version numbers. For example, Spring AI 2.1.x pairs with Spring Boot 4.2.x; the fact that both carry `2` and `4` is not a version-pairing rule. Always verify against the release branch before declaring dependencies.

## 3. Determine the Minimum and Recommended JDK Version

Spring AI currently requires Java 17 or higher. The corresponding Spring Boot lines in the table above also have Java 17 as their minimum. This means JDK 17 is the baseline to get started, but it does not mean every newer Java version is automatically compatible with every additional library.

For learning or new projects, JDK 21 is a good practical choice: it meets the minimum of 17, is an LTS release, and falls within the supported range of the Spring Boot lines under consideration. If an organization's systems have standardized on JDK 17, JDK 17 can still be used as long as the adapters, model provider SDKs, database drivers, and build tools support that setup.

The maximum Java range supported by Spring Boot varies by release. For example, Spring Boot 3.5.16 documentation specifies Java 17 through Java 25; Spring Boot 4.2.0 documentation specifies Java 17 through Java 27. This is the range for each specific Spring Boot release, not a guarantee that all third-party libraries have been tested on every JDK in that range.

### Checking the JDK on Your Development Machine

Run the following commands in the terminal:

```bash
java -version
javac -version
```

These two commands confirm the Java runtime and JDK compiler currently found via `PATH`. Next, check the JDK that the build tool actually uses.

For Maven:

```bash
mvn -version
# If the project has a Maven Wrapper:
./mvnw -version
```

For Gradle:

```bash
./gradlew --version
```

On Windows, use `mvnw.cmd -version` and `gradlew.bat --version` if the project has a wrapper. The Maven/Gradle output displays the JVM running the build. If `java -version` shows JDK 21 but Maven reports running JDK 17, check `JAVA_HOME`, IDE settings, or terminal environment configuration.

### Distinguishing the Build JDK from the Java Target

In Maven, the `java.version` property is commonly used by the Spring Boot parent to configure the Java compilation level. In Gradle, you can declare a Java toolchain. For example:

```xml
<properties>
    <java.version>21</java.version>
</properties>
```

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Setting the Java 21 target does not automatically install JDK 21 on the machine, nor does it guarantee that the Maven/Gradle process is running with JDK 21. You need to verify the project configuration, IDE JDK, CI JDK, and the JDK inside deployment images/containers.

## 4. Check Maven or Gradle Versions

Having a suitable Java version is still not enough if the build tool is older than what Spring Boot requires.

| Spring Boot Line | Minimum Maven | Documented Supported Gradle |
|---|---|---|
| 4.2.0 | 3.6.3 or later | Gradle 8.14 or later in 8.x, or Gradle 9.x |
| 3.5.16 | 3.6.3 or later | Gradle 7.6.4 or later in 7.x, or Gradle 8.4 or later in 8.x |

The minimums above are requirements for the specifically named Spring Boot versions. For a different Spring Boot patch, check the System Requirements page for that specific patch. It is good practice to commit the Maven Wrapper or Gradle Wrapper so development machines and CI use the same build tool version.

## 5. Choose a Version Set for a Spring AI Embeddings and VectorStore Project

If starting a new project at the time this lesson was updated, you can choose the following version set:

| Component | Reference Version |
|---|---|
| JDK | 21 |
| Spring Boot | 4.2.0 |
| Spring AI | 2.1.0 |
| Maven | 3.9.x or newer meeting Boot's requirements |
| Vector store | PGvector with a PostgreSQL/pgvector version supported by the adapter |

This is a reference version set for learning and experimentation, not a requirement that every application upgrade immediately to the new major version. If your existing application runs Spring Boot 3.5.x, use the appropriate Spring AI 1.1.x branch instead of pairing Spring AI 2.1.x with a Boot 3.5 platform. If using Spring Boot 4.1.x, choose Spring AI 2.0.x.

Before locking it in, check the following additional conditions:

- The embedding provider has a starter and model compatible with the chosen Spring AI version.
- The vector store adapter, such as PGvector, is released for the same Spring AI branch.
- The PostgreSQL version, `vector` extension, JDBC driver, and dependent extensions meet the adapter's requirements.
- The vector dimension count (`dimensions`) in the data store configuration matches the embedding model being used.
- Document reading libraries such as PDF, Office, or HTML and provider SDKs do not raise the minimum JDK requirement higher.
- CI, container, and IDE environments use the exact agreed-upon JDK and build tool.

## 6. Manage Dependencies with the Spring AI BOM

Spring AI provides a Bill of Materials (BOM) named `spring-ai-bom`. The BOM manages versions of Spring AI dependencies, such as model provider and vector store starters. This BOM does not manage Spring Boot versions; the Spring Boot parent or `spring-boot-dependencies` handles Boot's foundational dependencies.

You should import a single Spring AI BOM version for the entire application. Do not declare each Spring AI starter with its own version, as that can pull in mismatched Spring AI modules.

### Maven Example with Spring AI 2.1.0

The example below uses Spring Boot 4.2.0, JDK 21, OpenAI as the embedding provider, and PGvector as the vector store. The project assumes PostgreSQL/PGvector and database connection configuration will be set up in the next step.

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
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
</dependencies>
```

`spring-boot-starter-parent` manages the Spring Boot version and dependencies in the Boot ecosystem. `spring-ai-bom` manages the Spring AI artifacts. These two dependency management mechanisms complement each other.

### Gradle Example

If the project already uses the Spring Boot Gradle plugin 4.2.0 and Java toolchain 21, declare the Spring AI dependencies as follows:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")

    implementation "org.springframework.ai:spring-ai-starter-model-openai"
    implementation "org.springframework.ai:spring-ai-starter-vector-store-pgvector"
}
```

When switching to Spring AI 2.0.x or 1.1.x, update the BOM version and Spring Boot version together according to the compatibility matrix. Do not keep BOM 2.1.0 and only downgrade Spring Boot to 3.5.x.

## 7. Considerations When Moving Between Version Lines

### Spring AI 1.x to Spring AI 2.x

This is a major change and typically accompanies upgrading Spring Boot from 3.x to 4.x. You should not treat changing a single number in `spring-ai-bom` as completing the upgrade. Read the Spring AI upgrade notes and the Spring Boot migration guide, then inspect changes in:

- Artifact and starter names. Newer starters follow forms like `spring-ai-starter-model-openai` or `spring-ai-starter-vector-store-pgvector`.
- Auto-configuration and configuration property names.
- Model provider APIs, vector store adapters, and Spring Framework classes.
- Third-party dependencies, especially AI provider SDKs, Spring Data, JDBC, and document processing libraries.
- Tests, observability configuration, Docker images, and CI/CD pipelines.

### Changing the Embedding Model Version

Changing the Spring AI version does not necessarily require changing the embedding model, but when changing the model or embedding configuration, you must verify the dimensions and vector representation. If old and new vectors do not belong to the same representation space, you must re-index the data using the new model. Do not query an index with vectors from a different model simply because both have the same number of dimensions.

### Do Not Mix Spring AI Module Versions

Avoid directly declaring different versions for `spring-ai-core`, `spring-ai-pgvector-store`, `spring-ai-openai`, or their corresponding starters. If a dependency override is necessary due to a bug or special requirement, clearly document the reason and test the entire flow of startup, embedding generation, vector writes, and retrieval.

## 8. Version Verification Checklist Before Starting

Follow this sequence to avoid wasting time troubleshooting dependency errors:

1. Record the current Spring Boot version from `pom.xml`, `build.gradle`, or Spring Initializr.
2. Check the Spring AI compatibility matrix and pick the branch matching the Boot line.
3. Verify the minimum JDK, supported JDK range, and Maven/Gradle versions for that exact Spring Boot patch.
4. Configure the Java toolchain or `java.version`, and verify the JVM actually used by the IDE and build tool.
5. Import the Spring AI BOM from the same branch and add the proper embedding provider and vector store starters.
6. Run a build to catch dependency resolution, class version, or API incompatibility errors.
7. Start the application, verify auto-configuration creates `EmbeddingModel` and `VectorStore`, and test writing and searching a small `Document`.
8. Record the verified version set in the repository and keep the build tool wrapper.

Common verification commands:

```bash
# Check Java runtime and compiler
java -version
javac -version

# Check JVM and Maven version
./mvnw -version

# Inspect Maven dependency tree
./mvnw dependency:tree

# Verify build and tests
./mvnw clean verify
```

For Gradle, use `./gradlew --version`, `./gradlew dependencies`, and `./gradlew clean test`. If the build succeeds but the application fails to start, inspect auto-configuration logs, bean conditions, vector database connection configuration, and API key environment variables.

## 9. References and Keeping Information Up to Date

The compatibility matrix and release versions change over time. When revisiting this lesson later, consult the official documentation rather than treating the tables here as automatically updated lists.

- [Spring AI — README and Spring Boot version compatibility table](https://github.com/spring-projects/spring-ai#spring-boot-version-compatibility)
- [Spring AI — Getting Started and Dependency Management](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — PGvector starter and VectorStore configuration](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Maintainer discussion on Spring AI 1.1.x and Spring Boot 3.5.x](https://github.com/spring-projects/spring-ai/issues/5620)
- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring AI 2.1.0 GA — release announcement on Nov 20, 2026](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
- [Spring Boot 4.2.0 — release announcement on Nov 19, 2026](https://spring.io/blog/2026/11/19/spring-boot-4-2-0-available-now/)

Once the right Spring AI branch, Spring Boot line, JDK, and build tool are established, the development team can create a stable environment to continue configuring the embedding provider, PGvector, chunking, and metadata filtering. The version set should be verified alongside the actual adapters the application uses, because third-party library requirements can exceed Spring AI's baseline requirements.
