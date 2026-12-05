# Choosing Compatible Java, Spring Boot, and Spring AI Versions

## 1. Why Do You Need a Compatible Version Set?

When building a **Spring AI MCP** application, choosing versions is not just about picking the latest JDK. The application must be compatible across multiple layers simultaneously:

- **Java/JDK**: determines the bytecode version, compilation capabilities, and runtime environment.
- **Spring Boot and Spring Framework**: provide the application lifecycle, dependency management, auto-configuration, HTTP stack, and Spring Security integration.
- **Spring AI**: provides `ChatClient`, model integration components, the tool calling mechanism, and the MCP starters.
- **MCP Java SDK and transport**: integrated by Spring AI so the application can act as an MCP Server or MCP Client, exposing/consuming tools, resources, and prompts.
- **Maven or Gradle**: must be recent enough to work with the chosen JDK and Spring Boot plugin version.

A project may **compile successfully yet still fail to connect to the MCP Server**, for example when the two sides use mismatched transports or endpoints. Conversely, a properly configured MCP Client application can still fail at startup if Spring AI and Spring Boot pull in incompatible library versions. Therefore, you must verify both **build-time dependency compatibility** and **runtime protocol compatibility**.

In the *Project Setup and Configuration* chapter, the goal of this lesson is to establish a process for selecting, locking, and verifying a version set before practicing how to create an MCP Server, MCP Client, and `ChatClient` integration.

After this lesson, you will be able to:

1. Distinguish between the minimum JDK requirement and the recommended JDK version for a project.
2. Choose a Spring Boot branch based on the support matrix of the Spring AI version you plan to use.
3. Lock dependency versions through a BOM to avoid version drift across MCP starters.
4. Configure Maven or Gradle consistently for both server and client.
5. Identify errors caused by JDK, dependencies, auto-configuration, and MCP transport mismatches.

## 2. Five Layers to Check Before Selecting Versions

```mermaid
flowchart TD
    A[MCP Application Requirements] --> B[Choose a Supported JDK]
    B --> C[Choose Spring Boot from a Compatible Branch]
    C --> D[Choose a Spring AI GA Release and Import BOM]
    D --> E[Choose MCP Starter and Transport]
    E --> F[Verify Build and Startup]
    F --> G[Verify Connection, Tool Exposure, and Tool Call]
    G --> H{Any Compatibility Errors?}
    H -->|Yes| C
    H -->|No| I[Lock Versions and Document Configuration]
```

### 2.1. Java: Check Both the Build JDK and Runtime JDK

**Java 17** is an important baseline for Spring Boot 3.x. **Java 21** is a popular LTS choice for new applications if your deployment ecosystem already supports it. Newer LTS JDKs, such as **Java 25**, should only be chosen once your project's Spring Boot branch, build plugins, dependencies, and runtime environment have all been confirmed compatible.

| Criterion | Java 17 | Java 21 | Newer Java LTS |
|---|---|---|---|
| Common goal | Maintain broad compatibility with Spring Boot 3.x projects | New projects with infrastructure standardized on JDK 21 | Projects wanting to adopt a newer runtime after verifying the ecosystem |
| What to check | Both build and runtime use 17 or a supported higher version | Maven/Gradle, IDE, container images, and libraries must support 21 | Review official requirements for Boot, Gradle/Maven plugins, and all dependencies |
| Notes | Does not mean every Spring AI release runs with every Boot 3.x version | Do not raise the bytecode level if deployment targets only run Java 17 | Do not infer compatibility just because a simple app starts up |

**Three Java versions to distinguish:**

1. The JDK running Maven/Gradle: check with `mvn -version` or `./gradlew -version`.
2. The project's compilation target (`java.version`, `maven.compiler.release`, Gradle toolchain): determines the Java API and output bytecode.
3. The JVM executing the application: located on the host machine, Docker image, or cloud platform.

For example, compiling to Java 21 bytecode while running on a Java 17 runtime can result in `UnsupportedClassVersionError`. Setting the JDK in your IDE does not mean your CI or container configuration has changed as well.

### 2.2. Spring Boot: Choose According to the Branch Supported by Spring AI

Spring AI integrates deeply with Spring Boot. Auto-configuration, starters, Spring Framework, and many transitive libraries depend on the Boot branch. Do not assume that the latest Spring AI release will run with any Spring Boot version you happen to have.

When choosing Boot:

- Check **System Requirements** and **Getting Started** for the exact Spring AI version you plan to use.
- Read the Spring AI release notes, especially notes about Boot 3.x/4.x, renamed starters, or module changes.
- Choose a **maintained patch release** within the Boot branch supported by Spring AI, while following your organization's security patching policy.
- Avoid mixing Spring Boot or Spring Framework modules from different major branches. Do not individually upgrade `spring-context` or `spring-web` to "patch" dependency errors without understanding Boot's dependency management.

Starting with Spring Boot 3, most Java EE APIs moved to the **Jakarta (`jakarta.*`)** namespace. Legacy code or dependencies still using `javax.*` may need to be upgraded; changing the JDK alone will not resolve this difference.

### 2.3. Spring AI: Manage via Release Train and BOM

Spring AI has its own release lifecycle separate from Spring Boot. A Spring AI release may support one or more specific Boot branches while managing multiple modules such as ChatClient, model starters, tool callbacks, MCP Server, and MCP Client.

The **BOM (Bill of Materials)** `org.springframework.ai:spring-ai-bom` is where a consistent set of Spring AI module versions is locked. Use a single shared BOM across modules instead of specifying independent version numbers for each `spring-ai-*` starter.

**Release types to distinguish:**

| Type | Meaning | Usage Rule |
|---|---|---|
| GA / Stable, e.g., `1.0.0` | Stable release for that line | Preferred for environments requiring reproducible builds and long-term maintenance |
| Milestone / RC | Pre-release for trying out features | Use only when you need a specific feature and understand the risks and required repositories |
| SNAPSHOT | Development build subject to change | Avoid as the default foundation for production applications |

**A BOM does not replace a compatibility matrix:** The BOM aligns Spring AI modules with one another, while the Spring Boot parent/BOM manages most dependencies in the Boot ecosystem. Both must belong to branches confirmed by the maintainers to support each other.

### 2.4. MCP Starters: Match the Role and HTTP Stack

| Role | Common Starter in Spring AI 1.x | Purpose |
|---|---|---|
| MCP Server running with Spring MVC | `spring-ai-starter-mcp-server-webmvc` | Exposes MCP capabilities over HTTP in a Spring MVC application |
| MCP Server using WebFlux | `spring-ai-starter-mcp-server-webflux` | Exposes MCP capabilities on the reactive stack |
| MCP Client | `spring-ai-starter-mcp-client` | Connects to and consumes an MCP Server |
| ChatClient calling a model | Provider-specific model starter | Provides the AI model for conversation and tool selection |

Artifact names can change across major Spring AI branches; always check **the documentation and artifact list for the exact version you have locked**. Do not combine both MVC and WebFlux HTTP server starters out of habit if your project only needs one web stack. When deploying an MCP Server over `stdio`, choose the starter/server type appropriate for that transport rather than defaulting to the WebMVC variant.

### 2.5. MCP Protocol and Transport: Runtime Compatibility

Spring AI uses MCP SDK components to handle communication. Compatibility of Java, Boot, and Spring AI **does not guarantee** that a client can connect to any arbitrary MCP server.

- **stdio** is suitable when the MCP Server runs as a child process in the same environment as the host; verify process launch behavior and stdin/stdout stream separation.
- **Streamable HTTP** is suitable for remotely deployed servers; both sides must support the same transport type and matching endpoint.
- **Legacy HTTP + SSE** may appear in older documentation or projects; it cannot simply be substituted for Streamable HTTP.
- The client and server must also agree on the protocol version negotiated by the SDK, session initialization, and advertised capabilities.

Therefore, concluding "compatibility" is only complete after the MCP Client can initialize a connection, list tools, and successfully invoke a real tool.

## 3. A Verifiable Process for Selecting a Version Set

### 3.1. Start from Official Version Documentation

Before creating a project, follow this order:

1. Choose a **Spring AI GA** version that provides the MCP Server/Client features and transport your project requires.
2. Open the documentation for **that exact Spring AI version** and identify the supported Spring Boot branch.
3. Choose a Spring Boot patch release within the supported branch, then check Boot's JDK and build tool requirements.
4. Choose an LTS JDK that satisfies the minimum requirement and matches your actual runtime infrastructure.
5. Import the corresponding Spring AI BOM; use dependencies/starters with the exact names for that Spring AI branch.
6. Test the actual connection between the MCP Client and MCP Server, and record the verified configuration.

Reference sources to check when creating a project:

- [Spring AI Reference](https://docs.spring.io/spring-ai/reference/) — documentation site, Getting Started, MCP sections, and version-specific pages.
- [Spring AI Releases](https://github.com/spring-projects/spring-ai/releases) — release notes, breaking changes, and migration guides.
- [Spring Boot System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) — Java version and environment requirements for the Boot line in question.
- [Spring Initializr](https://start.spring.io/) — how to generate a new Boot project with matching plugins and build configuration.

Do not take an old blog post example as today's compatibility matrix: an example may have been valid when written, yet no longer belong to a maintained branch.

### 3.2. Example Version Set for Learning

A **fixed-version illustrative configuration** for exploring the Spring AI 1.0 branch is:

| Component | Example Version | Reason for Choosing in Practice Exercises |
|---|---|---|
| Java | `17` | Common baseline for Spring Boot 3.x; does not require newer JDK infrastructure |
| Spring Boot | `3.4.5` | A specific patch release in the Boot 3.4 branch |
| Spring AI | `1.0.0` | GA release of the Spring AI 1.0 line, including MCP starters |
| Maven | Version meeting Spring Boot 3.4 requirements | Uses Spring Boot parent and Spring AI BOM for dependency management |
| MCP transport | Streamable HTTP if supported by both sides | Convenient for demonstrating two separately running Spring applications |

This is a **historical example for reading configuration structure**, not a list of the latest versions or security recommendations for production in 2026. In real deployments, you must re-verify the support matrix, currently maintained patches, and transport availability in **the exact SDK/starter version** chosen. If the version documentation specifies a different set, prioritize the officially published and tested set.

### 3.3. Combinations You Must Not Assume Are Compatible

| Combination | Evaluation |
|---|---|
| JDK 17 + Boot 3.x + Spring AI from a branch confirmed to support that Boot version | Reasonable candidate; verify starters, patch versions, and actual build |
| JDK 21 + Boot 3.x + Spring AI from a branch confirmed to support that Boot version | Reasonable candidate when runtime, Maven/Gradle, and libraries all support 21 |
| Boot 4.x + Spring AI 1.x | Do not assume compatibility just because both are Spring releases; explicit support must be documented |
| Boot 3.x + Spring AI 2.x | Do not assume compatibility; check the requirements of the corresponding Spring AI 2.x line |
| Mixing multiple Spring AI starter versions | Avoid; use a single BOM and inspect the dependency tree |
| GA client + server using incompatible MCP transports | Build may succeed, yet connection or handshake will still fail |

Every project should record a **verified version set**, rather than a vague formula like "Java 17 or higher, latest Spring Boot, latest Spring AI".

## 4. Consistent Maven Configuration for a Spring AI MCP Project

### 4.1. Sample `pom.xml` for an MCP Server Using Spring MVC

The following example shows how to lock the **Spring Boot parent**, **Java release**, and **Spring AI BOM**. This is a practice template using the version set from Section 3.2; update the entire set according to the support matrix if your project targets a different branch.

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
        <version>3.4.5</version>
        <relativePath/>
    </parent>

    <groupId>dev.example</groupId>
    <artifactId>orders-mcp-server</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
        <spring-ai.version>1.0.0</spring-ai.version>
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
            <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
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

Notable elements:

- `spring-boot-starter-parent` manages many Spring versions, plugins, and build defaults for the selected Boot branch.
- `<java.version>` specifies the target Java version according to Spring Boot parent conventions; ensure the JDK running the build can produce the corresponding bytecode.
- `spring-ai-bom` locks Spring AI module versions, so no separate `<version>` is attached to `spring-ai-starter-mcp-server-webmvc`.
- The MVC MCP Server starter is used for the HTTP example; if running on WebFlux or stdio, verify and select the appropriate starter type.

### 4.2. Sample Dependencies for MCP Client and `ChatClient`

In the `support-assistant` application, keep the **same version policy** as the server. Replace the MCP Server dependency with the MCP Client starter; if you need to call an AI model, add the model starter matching the provider your project uses.

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>

    <!-- Also select the exact model starter supported in the BOM,
         for example the OpenAI starter if the application actually uses OpenAI. -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

The snippet above is the **`<dependencies>` section** to place in the client's `pom.xml`, using the same parent/properties/BOM structure as the server. Do not insert arbitrary artifact names into your configuration; verify the exact names in the documentation for your chosen Spring AI branch and only add the model starter appropriate for your system.

For multi-module projects, place `java.version`, the Boot version, and `spring-ai.version` in a **shared parent** or centralized build configuration. Do not let `orders-mcp-server` use Spring AI 1.x while `support-assistant` accidentally picks up a different SDK/transport without compatibility testing.

### 4.3. Checking Which Versions Maven Is Using

```bash
java -version
mvn -version
mvn help:effective-pom
mvn dependency:tree
mvn -DskipTests package
```

- `mvn -version` shows which Java Maven uses, which may differ from your terminal or IDE.
- `help:effective-pom` reveals the versions inherited from the parent and dependency management.
- `dependency:tree` helps detect multiple versions of Spring, Spring AI, or the MCP SDK on the classpath.
- `package` confirms dependencies resolve and application code compiles; after this step, you must still verify the MCP runtime.

If your organization uses Maven Wrapper (`./mvnw` on Unix or `mvnw.cmd` on Windows), prefer the wrapper so CI and developer machines use the exact Maven version pinned by the project. These commands are **suggestions for learners to run themselves** in an actual project.

## 5. Configuring Gradle Using the Same Principles

With Gradle Groovy DSL, an illustrative setup for an MCP Server MVC application can look like this:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.4.5'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'dev.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

ext {
    springAiVersion = '1.0.0'
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.ai:spring-ai-bom:${springAiVersion}"
    }
}

dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-mcp-server-webmvc'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

`io.spring.dependency-management` is used here to import the BOM into Gradle's dependency management mechanism. When using Gradle Kotlin DSL or another Gradle platform/BOM mechanism, the syntax will differ, but the principle remains the same: **one source of truth for Spring AI versions, a compatible Boot plugin, and an explicit Java toolchain**.

Verification commands to practice:

```bash
./gradlew --version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
./gradlew build
```

On Windows PowerShell you can use `./gradlew.bat` instead of `./gradlew`. Before adopting a specific Gradle Wrapper version, check the Spring Boot plugin documentation for Gradle version requirements and compatibility with the JDK used by CI; configuring a Gradle toolchain for Java compilation does not automatically solve everything if Gradle itself runs on an unsupported JDK.

## 6. Verifying the MCP Runtime After a Successful Build

### 6.1. A Two-Application Verification Scenario

Suppose you have `orders-mcp-server` and `support-assistant`:

1. **Server:** expose a read-only tool `getOrderStatus(orderId)` from a Spring service using mock data.
2. **Client:** configure the same transport type as the server, connect to the real endpoint, and initialize the MCP Client.
3. **Discovery:** verify the client sees the tool name, description, and schema for `orderId`.
4. **Invocation:** call the tool with a valid `orderId`; confirm the server response matches the sample data.
5. **ChatClient:** if the client has attached tool callbacks and a model starter, ask the model "What is the status of order A123?" and observe the execution path through the tool.
6. **Negative test:** stop the server or change the endpoint, and verify the application reports an error instead of fabricating a fake answer about the order status.

```mermaid
sequenceDiagram
    participant A as Support Assistant
    participant C as MCP Client
    participant S as MCP Server
    participant O as OrderService
    A->>C: Initialize connection and discover tools
    C->>S: Initialize / list tools
    S-->>C: Capabilities / getOrderStatus
    A->>C: Call getOrderStatus(A123)
    C->>S: Tool call
    S->>O: Look up and check permissions
    O-->>S: Order status
    S-->>C: Tool result
    C-->>A: Result for ChatClient
```

If the exercise uses MCP over HTTP, check the **base URL, MCP path, port, transport, and authentication settings** according to the documentation for your locked starter version. Configured URLs do not always match default endpoints when switching starters or transports. If the two applications fail the protocol handshake, do not immediately blame the Java version.

### 6.2. Criteria for Deciding "Compatible"

| Verification Level | Verification Question | Expected Evidence |
|---|---|---|
| Environment | Do the build JDK and runtime JDK support the application? | `java -version`, `mvn -version`/Gradle, runtime image |
| Dependencies | Are Spring Boot, Spring AI, and starters managed consistently? | Effective POM or dependency graph with controlled versions |
| Startup | Does the Spring context create the required beans? | Server/client start up and beans are properly configured |
| Protocol | Can the client handshake with the server? | Initialization succeeds with matching capabilities |
| MCP Capabilities | Can tools be discovered and invoked? | Tool appears with correct name/schema; valid result returned |
| AI Integration | Does `ChatClient` use the tool's data? | Response is grounded in real results with clear error handling |
| Security | Are data read permissions and actions enforced? | Unauthorized users are rejected by the backend |

## 7. Common Errors When Choosing Wrong Versions

| Symptom | Potential Cause to Investigate | How to Check |
|---|---|---|
| `UnsupportedClassVersionError` | Compiled bytecode is newer than the runtime JVM | Compare Java target, Maven/Gradle JDK, container image, and runtime JVM |
| `NoSuchMethodError` or `ClassNotFoundException` | Mixed-branch dependencies, API changes, or wrong artifact | Inspect dependency tree, effective POM, and release notes; remove ad-hoc version overrides |
| Spring AI artifact not found | Starter name changed in the selected branch; version not published in the active repo | Verify artifact coordinates, BOM, Maven Central, and repository for that release type |
| Errors involving `javax.*` and `jakarta.*` | Legacy code or libraries incompatible with Spring Boot 3+ | Upgrade APIs/libraries according to the Boot migration guide |
| Missing `ChatClient.Builder` or model bean | Missing/misconfigured model starter or auto-configuration not applied | Check model starter, bean conditions, startup logs, and credential config |
| MCP Client sees no tools | Wrong starter, missing tool registration, client misconfiguration, capability mismatch | Check server-side tool list and client-side discovery logs |
| HTTP 404 or handshake failure | Wrong port/endpoint/transport, proxy issue, or incompatible protocol version | Compare actual URL and supported transport on both sides |
| Server runs but tool call fails | Business logic bug, authorization, schema, timeout, or downstream API error | Inspect backend logs and test the tool independently of the LLM |

**Ordered troubleshooting approach:** start with the JDK and dependency graph → confirm application startup → confirm endpoint/transport → test MCP discovery → test tool call → only then inspect `ChatClient` behavior. This sequence prevents you from tweaking prompts, permissions, or models for a problem that is actually on the classpath.

### Case Study Analysis

A team upgraded Spring Boot from 3.x to 4.x while keeping Spring AI 1.x because Maven could still download the artifacts. After upgrading, the application threw bean creation errors during startup. **Do not** guess that the model API key is wrong. The first step is to check the Spring AI 1.x release notes to see whether Boot 4.x is supported, inspect transitive libraries, and assemble a combination documented as compatible. A build succeeding at the artifact-download stage is not proof of runtime compatibility.

Another team used Java 21 for builds while the production image only had Java 17. Upon deployment, the application threw `UnsupportedClassVersionError`. Fix this by aligning the Java target with the runtime or upgrading to a supported runtime image, then re-verifying all dependencies. Changing the Spring AI version will not address the root cause.

## 8. Upgrade Workflow Without Breaking MCP Integration

When you need to update versions for security fixes or new MCP features, follow these steps:

1. **Record the current version set:** Java, Boot, AI BOM, Maven/Gradle Wrapper, HTTP stack, transport, and specific starters.
2. **Define the upgrade target:** Spring AI GA version and supported Boot branch, along with migration notes and API/tool callback changes.
3. **Update consistently:** update the Boot parent/plugin and Spring AI BOM together as a matched set; avoid upgrading a single Spring AI starter on its own.
4. **Inspect dependencies:** ensure no stale JARs remain and no MCP SDK versions are manually overridden.
5. **Verify the MCP contract:** keep tool names, input/output schemas, endpoint configuration, and authentication stable unless intentionally changing the contract.
6. **Run integration tests:** startup, discovery, successful tool calls, timeouts, permission errors, dropped connections, and real `ChatClient` interactions.
7. **Deploy with observability:** monitor connection initialization failures, tool-call failure rates, and response latencies; be ready to roll back to the recorded previous version set if needed.

The MCP Server and Client may be upgraded at different times, but you must test **actual protocol and transport compatibility** between old and new versions. Do not assume that because both speak MCP, every SDK change is backward compatible.

## 9. Practice: Create a Project Version Selection Sheet

Create a version configuration record in the README of your **practice project** (no separate file is needed for this lesson) using the following table:

| Component | Value to Fill In | Proof / Verification Method |
|---|---|---|
| JDK build | Locked Java version | `mvn -version` or Gradle/JDK toolchain |
| JDK runtime | JVM version of host/container image | `java -version` in the runtime environment |
| Spring Boot | Specific branch and patch | Boot parent or plugin |
| Spring AI | Specific BOM version | `spring-ai-bom` and dependency tree |
| MCP Server | Starter and transport | Server dependencies and configuration |
| MCP Client | Starter and transport | Client dependencies and configuration |
| Model starter | Chosen provider or "none needed" | Artifact and `ChatClient` configuration conditions |
| Verification results | Build, startup, discovery, tool call | Logs/screenshots/test output |

**Practice requirements:**

1. Choose a version set suited to your existing environment and briefly cite the support matrix source for that Spring AI branch.
2. Create `orders-mcp-server` and `support-assistant` with Maven or Gradle, using a unified Spring AI BOM.
3. Compile both projects, run the MCP Server, test discovery, and invoke a read-only tool from the MCP Client.
4. Intentionally trigger one error: wrong endpoint, stopped server, or invalid tool argument. Document which layer the error belongs to and how to resolve it.
5. If using `ChatClient`, verify the response both when the tool succeeds and when the tool fails; do not let the model assert unverified data.

**Completion criteria:** the version set is justified and reproducible via dependency management; build and runtime use compatible JDKs; MCP Client/Server handshake over the right transport; tools are discovered and invoked accurately; errors are classified by their true layer rather than guessed at randomly.

### Key Takeaways

A "compatible" technology stack for Spring AI MCP means **a supported JDK + Spring Boot in a branch confirmed by Spring AI + a unified Spring AI BOM + matching starters/transports + passing protocol tests**. Choose versions from official documentation, lock them in your project, and upgrade them together rather than mixing the latest individual releases of each component.
