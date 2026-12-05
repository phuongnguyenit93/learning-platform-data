# Dependency Management with the Spring AI BOM in Maven and Gradle

## 1. Why Version Management Matters in Conversational Memory Applications

Suppose you are developing a customer support assistant with Spring Boot. The application uses `ChatClient` to call a language model, uses `ChatMemory` to include previous turns in the context, stores messages via `ChatMemoryRepository`, and may look up relevant memories with `VectorStoreChatMemoryAdvisor` combined with a Vector Store.

These capabilities live across multiple different Spring AI modules. If you assign versions to each library manually, you might accidentally combine a Chat Model from one version with a memory library from another. The consequence can be compilation failures, missing class or method errors at startup, or unpredictable behavior.

The **Spring AI BOM (Bill of Materials)** lets you declare *a single shared release version* and let the build tool manage the corresponding Spring AI module versions. This lesson focuses on configuring that mechanism in **Maven** and **Gradle**, while selecting the right dependencies needed for the Memory Advisors topic.

After this lesson, you will be able to:

- Explain why a BOM manages versions without automatically adding libraries to the application.
- Import `org.springframework.ai:spring-ai-bom` in `pom.xml`, `build.gradle.kts`, and `build.gradle`.
- Choose starters for Chat Model, JDBC memory persistence, and semantic memory via a Vector Store.
- Inspect the actually resolved dependency versions and troubleshoot common configuration errors.

## 2. What Is a BOM and What Is Its Scope?

A BOM is a special POM that declares a recommended set of versions for components in the same ecosystem. For Spring AI, the BOM coordinates are:

```text
groupId    = org.springframework.ai
artifactId = spring-ai-bom
version    = 2.1.0
```

In the examples below, **Spring AI `2.1.0`** is the stable release from November 20, 2026; the examples use **Spring Boot `4.2.0`**, the matching compatible branch used by Spring AI 2.1. When applying this to another project, check the compatibility matrix and upgrade notes for the exact Spring AI / Spring Boot branch you are using; do not simply change the version number and assume all APIs remain unchanged.

| Component | Role | Is It an Application Dependency? |
| --- | --- | --- |
| `spring-ai-bom` | Declares managed versions for the Spring AI ecosystem | Does not directly provide a Chat Model or Advisor |
| `spring-ai-starter-model-openai` | Pulls in the components and auto-configuration needed to connect to OpenAI models | Yes, when choosing OpenAI |
| `spring-ai-starter-model-chat-memory-repository-jdbc` | Configures the repository for storing `ChatMemory` with JDBC | Yes, if using the legacy `ChatMemoryRepository` approach |
| `spring-ai-starter-model-session-jdbc` | Configures Session Memory with JDBC | Yes, if using the new Session Memory approach |
| `spring-ai-starter-vector-store-pgvector` | Vector Store integration based on PostgreSQL/pgvector | Yes, if choosing PGvector |

Key distinctions:

1. **Importing a BOM** establishes rules about *versions*. It does not mean your program already has OpenAI, JDBC, PostgreSQL, or a Vector Store.
2. **Declaring a dependency** selects the component to use; if its version is managed by the BOM, you usually do not need to write `<version>` (Maven) or `:version` (Gradle).
3. **Spring Boot and Spring AI have separate management scopes**. The Spring Boot parent/BOM manages Spring Boot dependencies; the Spring AI BOM manages Spring AI artifacts. The Spring AI BOM does not replace the Spring Boot parent, does not choose the Spring Boot version automatically, and does not configure build plugins.
4. **A BOM does not guarantee absolute compatibility across all third-party libraries**. A directly declared version, another constraint, or a transitive dependency can affect resolution; inspect the dependency tree whenever conflicts arise.

Relationship diagram:

```mermaid
flowchart TD
    A["Spring Boot Application"] --> B["Spring Boot parent/BOM"]
    A --> C["Spring AI BOM 2.1.0"]
    A --> D["Actually Used Dependencies"]
    C -. "Manages versions" .-> D
    D --> E["Chat Model starter"]
    D --> F["Memory / Session starter"]
    D --> G["Vector Store starter (optional)"]
    B -. "Manages Boot ecosystem versions" .-> D
```

## 3. Maven Configuration with `spring-ai-bom`

For Maven, import the BOM inside `<dependencyManagement>` using `<type>pom</type>` and `<scope>import</scope>`. Then declare the starters inside `<dependencies>` and **do not repeat the Spring AI version on each starter**.

Example `pom.xml` for a learning application using OpenAI and persisting conversation memory with JDBC/H2:

```xml
<?xml version="1.0" encoding="UTF-8"?>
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
    <artifactId>memory-advisors-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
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
            <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
        </dependency>
        <!-- Embedded database for local testing on your machine. -->
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <scope>runtime</scope>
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

Key points:

- `spring-ai.version` is a project property that lets you upgrade the entire Spring AI group in one place. **The BOM is the only artifact in this example that needs to specify the Spring AI version.**
- `spring-ai-bom` is placed in `dependencyManagement`, not added directly as a runtime dependency.
- The two Spring AI starters omit `<version>` because Maven gets that information from the BOM.
- `com.h2database:h2` is a dependency for the testing database; its version is managed by the Spring Boot parent in this example, not by the Spring AI BOM.
- Application code still requires `ChatClient`/Advisors, connection properties, and an appropriate API key. The BOM only handles dependency declarations.

**If you do not inherit from `spring-boot-starter-parent`:** a Maven project can import `org.springframework.boot:spring-boot-dependencies` in `dependencyManagement` to manage Boot dependencies, and then import the Spring AI BOM. In that case, you must manage build plugins yourself and check precedence rules if multiple BOMs declare the same artifact.

## 4. Gradle Kotlin DSL Configuration (`build.gradle.kts`)

Gradle supports importing a Maven BOM via `platform(...)`. In the Kotlin DSL example, import both the Spring Boot BOM and the Spring AI BOM so dependencies from both ecosystems are clearly managed.

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.2.0"
}

group = "com.example"
version = "0.0.1-SNAPSHOT"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:4.2.0"))
    implementation(platform("org.springframework.ai:spring-ai-bom:2.1.0"))

    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    implementation("org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc")
    runtimeOnly("com.h2database:h2")
}
```

Here:

- `platform("org.springframework.ai:spring-ai-bom:2.1.0")` brings the BOM's version constraints into Gradle's dependency resolution.
- `implementation("org.springframework.ai:...")` selects the needed starter without pinning a separate version.
- `mavenCentral()` is sufficient to download stable releases like `2.1.0`; snapshot/milestone repositories are only required when intentionally using the corresponding preview versions.
- `platform` is Gradle's recommended/coordinating version mechanism; it is **not the same** as forcefully locking every dependency. Only use `enforcedPlatform` when you understand the impact of forcing versions across the entire dependency graph, especially when building libraries for other projects to consume.

## 5. Gradle Groovy DSL Configuration (`build.gradle`)

If the project uses Groovy syntax, the concept is identical to the Kotlin DSL; only the syntax differs:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.2.0')
    implementation platform('org.springframework.ai:spring-ai-bom:2.1.0')

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'com.h2database:h2'
}
```

**Do not keep both `build.gradle` and `build.gradle.kts` in the same project to try both syntaxes**: choose the DSL that the project uses.

## 6. Choosing the Right Dependencies for Memory Advisors

The BOM manages versions, while library selection depends on your architecture for storing and injecting memory into prompts:

| Requirement | Spring AI Dependency to Consider | What to Prepare |
| --- | --- | --- |
| Call OpenAI Chat Model via `ChatClient` | `spring-ai-starter-model-openai` | API key and model configuration |
| Try `ChatMemory`/`MessageChatMemoryAdvisor` with the default repository | Suitable Chat Model starter plus memory APIs on the classpath | Choose a conversation ID per conversation; default memory data lives in RAM |
| Persist `ChatMemoryRepository` in a relational database | `spring-ai-starter-model-chat-memory-repository-jdbc` | JDBC `DataSource`, table structure, and schema initialization policy |
| Use the new Session Memory with JDBC storage | `spring-ai-starter-model-session-jdbc` | `DataSource`, session ID, `SessionService`, and Session Advisors |
| Use semantic memory with PGvector | `spring-ai-starter-vector-store-pgvector` | PostgreSQL with pgvector, Embedding Model, Vector Store configuration, and schema |

For example, when switching from RAM storage to JDBC, **keep the same single BOM version** and add the JDBC starter; you do not need to look up a separate version for the JDBC starter:

```xml
<!-- Only add this dependency to the <dependencies> section of pom.xml. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
```

Equivalent in Gradle:

```kotlin
implementation("org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc")
```

For semantic memory, you can add the PGvector starter (under the same BOM) and an appropriate Embedding Model. **A Vector Store does not automatically contain memory data just because its dependency is declared**: you still need to configure the connection, embedding write/retrieval flow, and how the Advisor uses the data.

### Note on API Changes Starting in Spring AI 2.1

**In Spring AI 2.1.0, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and their corresponding auto-configurations/repositories were marked deprecated and are scheduled for removal in 3.0.0.** These APIs still work in 2.1, making them suitable for reading, understanding, or maintaining existing applications, but for new applications you should explore **Session Memory** and `SessionMemoryAdvisor`/`SessionTurnAdvisor`. `VectorStoreChatMemoryAdvisor` is not on this deprecation list.

Therefore, the JDBC `ChatMemoryRepository` examples above are meant to **illustrate dependency management for the ChatMemory/Advisors learning track**. If designing a new application on 2.1, consider **replacing** the JDBC chat memory starter with:

```xml
<!-- How to choose the new Session Memory in Spring AI 2.1 -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

or in Gradle:

```kotlin
implementation("org.springframework.ai:spring-ai-starter-model-session-jdbc")
```

This step also requires migrating conversation management code to the Session API and its corresponding Advisors; **changing the dependency alone is not a complete migration**. Versions 1.x and 2.x also have some differing artifact names, so always consult the upgrade guide if studying older examples.

## 7. Verifying Dependency Management Results

Looking only at `pom.xml` or `build.gradle` does not confirm the final resolved versions: you need to inspect the dependency graph resolved by the build tool.

**Maven** (run in the directory containing `pom.xml`):

```bash
# Inspect effective dependency management and active configuration.
mvn help:effective-pom

# List the tree of Spring AI dependencies actually participating in the build.
mvn dependency:tree -Dincludes=org.springframework.ai
```

**Gradle** (run from the project directory with the Gradle Wrapper):

```bash
# macOS/Linux:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-ai-starter-model-openai

# Windows PowerShell:
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --configuration runtimeClasspath --dependency spring-ai-starter-model-openai
```

Verify the output against the following:

1. The BOM has been imported with the expected coordinates and version.
2. Directly declared Spring AI starters resolve to the same expected version branch, such as `2.1.0` in the example.
3. No dependency is unexpectedly forced to a different version by a direct declaration, another constraint, or a transitive library.
4. The runtime environment has a proper `DataSource`/driver when using a JDBC repository; the dependency graph only verifies libraries and does not replace connection or runtime configuration testing.

### Common Errors

| Symptom | Causes to Check First | Resolution |
| --- | --- | --- |
| Maven reports `'dependencies.dependency.version' is missing` for a Spring AI starter | BOM not imported, imported in the wrong place, or typo in `groupId`/`artifactId` | Ensure the BOM is in `<dependencyManagement>` and starters are in `<dependencies>` |
| Gradle reports `Could not find org.springframework.ai:...` | Wrong version/artifact or missing Maven Central | Check starter names in the docs for the exact version; add `mavenCentral()` |
| `NoClassDefFoundError`/`NoSuchMethodError` occurs | Mixed module versions or API changed on upgrade | Inspect dependency tree/`dependencyInsight` and upgrade notes |
| Two Spring AI modules resolve to unintended versions | Direct `version` declaration, another constraint, or transitive dependency taking precedence | Remove unnecessary overrides, align on the BOM, and inspect the resolution cause |
| JDBC starter is present, but tables are not created or DB connection fails | `DataSource`, driver, or schema initialization not configured | Check runtime configuration and migration/schema strategy instead of blindly editing the BOM |

You do not need to add extra repositories for Spring AI **GA releases on Maven Central**. For milestones/snapshots, declare the corresponding repository only when genuinely using a preview version; avoid bringing snapshots into a project simply because an old example contains a repository block.

## 8. Practical Conventions for Upgrades and Operations

A team should centralize the Spring AI version in one visible place: `spring-ai.version` in Maven, or a version management variable/convention in Gradle. When upgrading, update the single BOM version intentionally, read the release/upgrade notes, and re-run dependency checks, compilation, and critical conversation flows.

Specifically for applications using Memory Advisors, separate three groups of decisions clearly:

- **Library versions:** the BOM ensures consistent versioning across the selected Spring AI modules.
- **Memory behavior:** `ChatMemory`/Session Memory, message window limits, Advisor ordering, and Vector Store retrieval determine the context injected into prompts, thereby affecting token cost and response quality.
- **Operations and privacy:** scoping conversation/session IDs per user, data retention periods, access control, encryption, and API key secrecy are application design responsibilities. Importing a BOM does not implement those policies automatically.

Never put API keys directly in `pom.xml`, `build.gradle`, or source code committed to a repository. Use environment variables or a secret management system. When expanding to JDBC or a Vector Store, consider database migrations, per-tenant access control, and conversation data deletion lifecycles from the start.

## 9. Practice

**Exercise 1 — Maven:** Create a Spring Boot `4.2.0` application, import `spring-ai-bom:2.1.0` into `dependencyManagement`, add `spring-ai-starter-model-openai`, and run `mvn dependency:tree -Dincludes=org.springframework.ai`. Confirm that you did not need to specify a Spring AI version on the starter dependency.

**Exercise 2 — Gradle:** Create an equivalent configuration using Kotlin or Groovy DSL; import both the Spring Boot BOM and the Spring AI BOM, then run `dependencyInsight`. Explain which BOM manages the Spring AI dependencies and which BOM manages H2.

**Exercise 3 — Expanding Memory:** Choose one of two paths: add the JDBC chat memory starter to study `ChatMemoryRepository` in an existing system, or add the Session JDBC starter to build with the new API. Document why you chose it, which dependencies changed, and why importing the BOM does not mean a complete conversation storage/retrieval mechanism is already in place.

**Self-check:** If you have imported `spring-ai-bom` but cannot inject a `ChatModel`, what is the first cause to check? — Check whether you have declared the **model provider starter** and connection properties; the BOM only manages versions.

## References

- [Spring AI — Getting Started and Dependency Management](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI 2.1.0 GA — Release Announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
- [Spring AI — Chat Memory and Deprecation Notice](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Gradle User Manual — Platforms and Importing a BOM](https://docs.gradle.org/current/userguide/platforms.html)

> **Remember:** The BOM unifies **versions** for the Spring AI modules in use; dependencies select **features**, while configuration and application code determine **conversational memory behavior**. All three must work together properly for an application using Memory Advisors to run reliably.
