# Choosing a Spring AI Version and Checking Java and Spring Boot Compatibility

> **Chapter:** Setup  
> **Scope:** Spring AI Memory Advisors — `ChatMemory`, `ChatMemoryRepository`, advisors attached to `ChatClient`, and semantic memory from `VectorStore`.  
> **Version reference date:** November 28, 2026. When practicing at a different time, check patches and official documentation before upgrading.

## 1. Objectives and Context

By the end of this lesson, you will be able to:

- Choose a **Spring AI** branch compatible with **Spring Boot** and **Java**.
- Distinguish how Spring Boot manages dependencies from the **Spring AI BOM**.
- Create a reproducible Maven or Gradle configuration; verify the runtime JDK and resolved dependencies.
- Recognize changes in the **chat memory** API to select the right version for what you are learning.

In this module, `ChatMemory` decides which messages are kept to feed back into the prompt; `ChatMemoryRepository` handles storing/retrieving messages by conversation ID; `MessageChatMemoryAdvisor` connects memory to `ChatClient`. `VectorStoreChatMemoryAdvisor` can semantically retrieve relevant memories from a `VectorStore`. If you use documentation or dependencies from the wrong branch, developers easily run into missing classes, changed methods, or behavioral differences.

## 2. Spring AI — Spring Boot — Java Compatibility Matrix

According to official documentation and release announcements as of November 28, 2026:

| Spring AI Branch | Compatible Spring Boot | Minimum Java | Significance for Memory Advisors Lessons |
| --- | --- | --- | --- |
| **1.1.x** | **3.5.x** | 17 | Suitable if the project is already on Spring Boot 3.5 |
| **2.0.x** | **4.0.x or 4.1.x** | 17 | **Recommended for `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` examples** |
| **2.1.x** | **4.2.x** | 17 | `ChatMemory`, related repositories, and `MessageChatMemoryAdvisor` are **deprecated** as of 2.1.0; new applications should consider Session Memory |

Spring announced **Spring AI 2.1.0 GA** alongside **2.0.3 GA** on November 20, 2026. Version 2.1.0 is built on Spring Boot 4.2. In 2.1.0, the legacy `ChatMemory` APIs still run, but they have been announced for removal in **3.0.0**; `VectorStoreChatMemoryAdvisor` is not deprecated. Because this module aims to practice `ChatMemory` and `ChatMemoryRepository` directly, **this lesson chooses the 2.0.x branch**.

### Specific Version Stack for Practice

| Component | Recommended Version | Explanation |
| --- | --- | --- |
| **JDK** | **21** | Java LTS, satisfies the framework's Java 17+ baseline |
| **Spring Boot** | **4.1.3** | Patch release of the 4.1.x branch compatible with Spring AI 2.0.x |
| **Spring AI** | **2.0.3** | GA release of the 2.0.x branch, matching the memory APIs in this lesson |
| **Maven** | **3.6.3+** | Minimum version published by Spring Boot 4.1 |
| **Gradle** | **8.14+ in 8.x, or 9.x** | Gradle lines supported by Spring Boot 4.1 |

> Java **21** is a practical choice, **not a minimum requirement**: Spring Boot 4.1.3 supports Java 17 and above. In real projects, you also need to check the JDK supported by drivers, build plugins, model SDKs, and the deployment environment.

### Choosing the Right Branch in Three Scenarios

1. **Existing Spring Boot 3.5 application:** keep the compatible Spring AI 1.1.x branch and plan a separate upgrade if needed.
2. **Learning `ChatMemory`, `MessageWindowChatMemory`, and the advisors:** use **Spring Boot 4.1.x + Spring AI 2.0.x** so examples focus on the intended APIs.
3. **Starting a new application on Spring Boot 4.2:** use **Spring AI 2.1.x** and explore `SessionService`, `SessionRepository`, and `SessionAdvisors`. Spring AI 2.1.x can still run legacy `ChatMemory` code, though that code is deprecated.

Values such as `-SNAPSHOT`, `-M*`, and `-RC*` indicate development or pre-GA releases. For hands-on exercises requiring reproducible results, use **an exact pinned GA release** and try preview versions only when you have a specific research goal.

## 3. Verifying the JDK and Build Tool

In your project terminal, run:

```bash
java -version
javac -version
```

Both should report **21** if you are following the recommended version stack. `java` shows the runtime version, while `javac` is the compiler. Also check which JDK the build tool is running on:

```bash
# Maven project
./mvnw -version

# Or Gradle project
./gradlew --version
```

In **Windows PowerShell**, replace those with `.\mvnw.cmd -version` or `.\gradlew.bat --version`, respectively. If you do not have a wrapper yet, you can use an installed `mvn -version` or `gradle --version`. Use only **one** build tool appropriate for the project.

If `java -version` reports 21 while Maven/Gradle reports 17 or another JDK, check `JAVA_HOME`, IDE settings, the Gradle JVM, and the Maven runner. Having the right JDK in your terminal does not guarantee the build process uses that same JDK.

## 4. Adding Dependencies for the Right Branch

You can generate a project at [Spring Initializr](https://start.spring.io/) by selecting **Java, Spring Boot 4.1.x, Java 21, Spring Web**, and Maven or Gradle. Spring AI requires a **model starter** to provide `ChatModel`/`ChatClient.Builder`. This lesson uses OpenAI as an example artifact; you can substitute another suitable model starter.

### 4.1. Maven: Spring Boot Parent and Spring AI BOM

Minimal `pom.xml` example:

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
        <version>4.1.3</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>memory-advisors-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>2.0.3</version>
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
    </dependencies>
</project>
```

**Explanation:**

- `spring-boot-starter-parent` manages Spring Boot/Spring Framework library versions and default Maven configuration.
- `spring-ai-bom` manages the modules published by **Spring AI**. Consequently, the `spring-ai-starter-model-openai` dependency does not need to declare its own version.
- **The Spring AI BOM does not set the Spring Boot version**; both versions still have to be selected according to the compatibility matrix.
- For **GA** releases, Maven Central is the required repository and is usually configured by Maven by default. No snapshot repository is needed.

### 4.2. Gradle Groovy DSL: Importing Both BOMs with `platform`

If the project uses `build.gradle`, you can use this configuration:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.1.3'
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
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.1.3')
    implementation platform('org.springframework.ai:spring-ai-bom:2.0.3')

    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Here, `platform('org.springframework.boot:spring-boot-dependencies:4.1.3')` manages versions for Spring Boot, while `platform('org.springframework.ai:spring-ai-bom:2.0.3')` manages versions for Spring AI. With Gradle, if the project already applies the `io.spring.dependency-management` plugin generated by Initializr, maintain a consistent dependency management approach rather than adding duplicate overrides.

> **Do not commit API keys to `pom.xml`, `build.gradle`, or Git.** When making real OpenAI calls, provide `OPENAI_API_KEY` via environment variables or a secret management mechanism per the provider's guidance. Running dependency resolution and compilation **does not trigger billable requests** to the model.

## 5. Verifying the Right Memory Advisors API

In Spring AI 2.0.x, `MessageWindowChatMemory` retains a window of recent messages. `ChatMemoryRepository` handles storage, while `MessageChatMemoryAdvisor` acts as the bridge feeding memory into `ChatClient`. Java configuration example:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

When an application uses a model starter and has not defined another repository, Spring AI can auto-configure `InMemoryChatMemoryRepository` as the `ChatMemoryRepository`. `maxMessages(10)` limits **the number of messages**, not 10 Q&A turns or 10 tokens. This is context memory for building prompts, **not a replacement for a full chat history store for auditing**.

Example of a `ChatClient` call with a conversation ID:

```java
String conversationId = "demo-conversation-001";

String reply = chatClient.prompt()
        .user("I am learning Spring AI Memory Advisors.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

A subsequent call with the **same conversation ID** can retrieve that context. Using a different ID reads the memory of a different conversation. For Spring AI 2.0.x memory advisors, **conversation ID is a required parameter**; omitting it can throw an `IllegalArgumentException`.

### Choosing a Repository When Long-Term Storage Is Needed

| Repository | Characteristics | Best Fit |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Stored in process RAM, lost when the application stops | Demos, local development |
| `JdbcChatMemoryRepository` | Stored in a relational database; requires a DataSource and schema | Applications that must retain memory across restarts |
| Vector store + `VectorStoreChatMemoryAdvisor` | Looks up by semantic similarity, requires an embedding model | Retrieving older topic-relevant messages |

If practicing JDBC on the 2.0.x branch, add the following dependency to **Maven `<dependencies>`** or replace it with the equivalent declaration in Gradle:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
```

The JDBC dependency also requires a driver, DataSource, and an appropriate schema migration plan; adding the starter alone does not give the application a database. `VectorStoreChatMemoryAdvisor` requires the vector store advisor module and a working `VectorStore`; it should not be confused with a repository that stores a message list.

## 6. Checking Resolved Dependencies and Compiling

### Maven

```bash
./mvnw -version
./mvnw dependency:tree -Dincludes=org.springframework.ai
./mvnw -DskipTests package
```

### Gradle

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
./gradlew compileJava
```

On Windows, replace `./mvnw` with `.\mvnw.cmd` and `./gradlew` with `.\gradlew.bat`. Run the tool used by your project; you do not need both Maven and Gradle.

A valid configuration must show that:

1. Maven/Gradle is running on a valid JDK, not just that the shell reports the right Java version.
2. Spring AI modules are resolved from **a single 2.0.3 branch**, without unintended mixing of `1.1.x`, `2.1.x`, or `-SNAPSHOT` versions.
3. Spring Boot/Spring Framework modules follow the dependency set managed by **Spring Boot 4.1.x**, without forced version overrides.
4. The memory configuration class using `ChatMemory` and `MessageChatMemoryAdvisor` compiles cleanly.

**BUILD SUCCESS** only confirms the build and dependencies. To confirm that memory actually works, you need to run additional tests with a configured model provider and inspect the results/storage; requests sent to a model may incur costs.

## 7. Component Relationship Diagram

```mermaid
flowchart TD
    JDK["JDK 21 (Java >= 17)"] --> BOOT["Spring Boot 4.1.x"]
    BOOT --> AI["Spring AI 2.0.x / spring-ai-bom"]
    AI --> CLIENT["ChatClient + ChatModel"]
    AI --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> MEMORY["MessageWindowChatMemory"]
    MEMORY --> REPO["ChatMemoryRepository"]
    REPO --> INMEMORY["InMemory: demo"]
    REPO --> JDBC["JDBC: persist across restarts"]
    AI -.-> SEMANTIC["VectorStoreChatMemoryAdvisor"]
    SEMANTIC --> STORE["VectorStore + EmbeddingModel"]
```

In the traditional flow, the **advisor** reads/writes memory by conversation ID, **memory** applies the windowing policy, and the **repository** stores messages. The `VectorStore` branch is a separate semantic retrieval approach and must be configured explicitly.

## 8. Troubleshooting Common Issues

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| `UnsupportedClassVersionError` / `invalid target release` | Runtime or build JDK is lower than required | Check `java`, `javac`, `mvnw/gradlew`, `JAVA_HOME`, IDE, and Gradle JVM |
| Spring AI artifact not found | Missing BOM, wrong starter name, or wrong repository | Import the BOM, verify artifact names for the **right branch**, use Maven Central for GA |
| `NoSuchMethodError` / `ClassNotFoundException` | Incompatible library branches on the classpath | Inspect dependency tree/insight, remove conflicting version overrides, and review Upgrade Notes |
| `MessageChatMemoryAdvisor` is deprecated | Project has been upgraded to **Spring AI 2.1.x** | For legacy API lessons, choose 2.0.x; for new systems, explore `SessionAdvisors` |
| Missing `ChatClient.Builder` / `ChatModel` bean | Missing model starter or auto-configuration conditions not met | Check the starter and provider configuration |
| Missing conversation ID error | `ChatMemory.CONVERSATION_ID` not passed in the request | Pass a valid conversation ID scoped to the user/conversation |
| Conversation lost on restart | Using the in-memory repository | Use a persistent repository, define schema, migrations, and data policies |
| Incomplete intermediate tool-call replay | Some traditional repositories/advisors do not persist the full tool-call loop | Check version-specific limitations; use Session Memory when full persistence/replay is needed |

### Things to Design Before Deploying Memory in Production

- **Privacy:** verify conversation ID ownership on the backend; do not let users read another user's conversation simply by changing the ID. Deletion policies, TTL, authorization, and encryption are required.
- **Context limits and cost:** `maxMessages` limits message count, not tokens; monitor prompt length and model call costs. For a vector store, also set retrieval result limits and watch embedding costs.
- **Consistency:** in-RAM memory on each instance does not provide shared history across multi-instance applications. Choose a shared store and consider message write ordering and concurrency.
- **Sensitive data:** avoid printing full prompts or memory to logs; protection policies must also apply to vectorized records and metadata.

## 9. Hands-on Exercise

**Scenario:** Build a study assistant using Spring Boot **4.1.3**, Spring AI **2.0.3**, and JDK **21** that retains up to the **10 most recent messages**.

1. Create a project with Maven or Gradle, import the proper BOMs and model starter, and run the JDK and dependency verification commands.
2. Define `MessageWindowChatMemory` with `maxMessages(10)` and attach `MessageChatMemoryAdvisor` to `ChatClient`.
3. Send the prompt “I am learning Spring AI Memory Advisors” with ID `student-a-thread-1`; then send “What am I learning?” with the **same ID** and observe the context being reused.
4. Send a prompt with ID `student-b-thread-1` and verify that memory between the two IDs is not mixed. In multi-user environments, IDs must be bound to an authenticated user.
5. Restart the application using in-memory storage: explain why history disappears. State the changes required when switching to JDBC and when upgrading from Spring AI 2.0.x to 2.1.x.

**Completion criteria:** explain the **Java → Spring Boot → Spring AI** relationship, manage versions properly with BOMs, compile the memory configuration, distinguish in-memory/JDBC/vector memory, and identify conversation ID risks and context costs.

## 10. Official Documentation Sources

- [Spring AI — Getting Started (BOM and Spring Boot compatibility)](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [Spring AI 2.1.0 GA and 2.0.3 GA — November 20, 2026 announcement](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/)
- [Spring Boot 4.1 — System Requirements](https://docs.spring.io/spring-boot/4.1/system-requirements.html)
- [Spring AI — GitHub Releases](https://github.com/spring-projects/spring-ai/releases)
