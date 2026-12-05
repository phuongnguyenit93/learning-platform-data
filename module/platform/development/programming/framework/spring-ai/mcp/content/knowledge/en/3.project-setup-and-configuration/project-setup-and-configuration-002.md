# Managing Dependencies Using Spring AI BOM with Maven or Gradle

> **Chapter:** Project Setup and Configuration  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI supports building MCP Servers and MCP Clients, integrating tools, resources, and prompts into AI applications through `ChatClient`. Unified dependency management is the first step toward configuring transport, access permissions, and reliable tool-call testing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a BOM is, why a BOM is needed when using multiple Spring AI modules, and how a BOM differs from a starter.
2. Import `org.springframework.ai:spring-ai-bom` in **Maven** or **Gradle** without specifying versions on individual Spring AI starters.
3. Choose dependencies for an MCP Server, MCP Client, model starter, and an application using `ChatClient`.
4. Inspect the actual classpath using Maven/Gradle tools to detect conflicts and version overrides.
5. Design a workflow for upgrading the Spring AI BOM while verifying Spring Boot and MCP protocol compatibility.

## 1. What Problem Does a BOM Solve?

A Spring AI MCP application typically uses several libraries: the MCP Server exposes tools and resources; the MCP Client discovers and invokes tools; `ChatClient` interacts with the model; and Spring Boot handles startup and configuration. If each module is assigned an arbitrary version, APIs and transitive libraries may be incompatible.

For example, if one module compiles against APIs from a newer Spring AI line while Maven/Gradle resolves an older version at runtime, it can cause `NoSuchMethodError`, `ClassNotFoundException`, or bean creation failures. Some errors only surface when the MCP Client actually initializes and calls `tools/list` or `tools/call`.

A **BOM (Bill of Materials)** is a POM that declares a version table for related dependencies. The Spring AI BOM artifact is:

~~~text
org.springframework.ai:spring-ai-bom:<spring-ai-version>
~~~

When the BOM is imported properly, you can declare Spring AI dependencies managed by the BOM **without specifying individual versions**. The dependency resolver pulls versions from the active dependency management rules.

~~~mermaid
flowchart TD
    A["Spring Boot Project"] --> B["Spring Boot parent/BOM"]
    A --> C["Spring AI BOM"]
    B --> D["Manages Spring Boot libraries"]
    C --> E["Manages Spring AI module versions"]
    E --> F["MCP Client / MCP Server"]
    E --> G["Model starter"]
    F --> H["MCP Application"]
    G --> H
~~~

A BOM **does not add dependencies by itself** and **is not a runtime library**. You still must declare the MCP Client starter, MCP Server starter, and model starter you need.

### 1.1. Distinguishing Version Types

| Type | Example | Role |
| --- | --- | --- |
| Spring Boot | `spring-boot-starter-parent` or `spring-boot-dependencies` | Manages the Spring Boot foundation |
| Spring AI | `spring-ai-bom` | Manages the group of Spring AI libraries |
| MCP protocol | `protocolVersion` in `initialize` | Protocol version negotiated between client and server |
| Application deployment | `project.version` or Docker image version | Identifies the product release |

Sharing JSON-RPC 2.0 or the same BOM version **does not guarantee** that two MCP endpoints are compatible in methods, capabilities, or tool schemas. Conversely, a newer Spring AI version does not automatically mean a newer MCP protocol version was negotiated.

> In the examples below, Spring Boot **3.5.0** and Spring AI **1.1.0** are used as illustrative version numbers, not as claims about the latest release. Before applying them to a project, verify the actually supported version pair, Java version, and starters in the documentation for your chosen Spring AI line.

## 2. Choosing Dependencies by Role

| Role | Typical Spring AI Artifact | When Needed? |
| --- | --- | --- |
| MCP Server | `org.springframework.ai:spring-ai-starter-mcp-server` | Exposing tools, resources, prompts |
| MCP Client | `org.springframework.ai:spring-ai-starter-mcp-client` | Connecting to and calling an MCP Server |
| Model for `ChatClient` | `org.springframework.ai:spring-ai-starter-model-openai` | Using OpenAI as the model provider; other starters may be chosen |
| Spring Boot testing | `org.springframework.boot:spring-boot-starter-test` | Writing application tests |

Starter names and transport variants can vary across Spring AI release lines. For versions that provide separate starters for WebMVC/WebFlux or HTTP, verify the artifacts in the BOM and the exact documentation for that version.

**Example service split:**

- `orders-mcp-server` only exposes a tool to retrieve order status: typically needs the **MCP Server starter** and the service's business dependencies.
- `support-chat-client` uses `ChatClient` to answer users and call tools via MCP: needs the **MCP Client starter**, an appropriate model starter, and integration configuration.
- An application can act as both server and client, though you should not add both if the problem does not require it.

Importing the BOM does not automatically select **stdio** or **Streamable HTTP**, create endpoints, configure API keys, or replace tool-invocation authorization checks.

## 3. Maven: Importing Spring AI BOM in dependencyManagement

Below is a `pom.xml` configuration for an MCP Client application using a model and `ChatClient`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>support-mcp-client</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
        <spring-ai.version>1.1.0</spring-ai.version>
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
            <artifactId>spring-ai-starter-mcp-client</artifactId>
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
~~~

Explanation:

- `<dependencyManagement>` is where Maven receives version management rules; it does not put dependencies onto the runtime classpath by itself.
- `<type>pom</type>` combined with `<scope>import</scope>` tells Maven to import the **BOM**.
- The `spring-ai.version` property centralizes the version in one place for controlled upgrades.
- Spring AI starters omit `<version>` tags because their versions are managed by the Spring AI BOM.
- `spring-boot-starter-parent` provides Spring Boot configuration and dependency management rules. If you do not inherit from this parent, you must configure the Spring Boot BOM using an alternative approach.

### 3.1. Swapping Dependencies to Create an MCP Server

An application acting solely as an MCP Server can use:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
~~~

Place this snippet inside `<dependencies>`. A server that only exposes Java tools typically does not need a model starter; add one only if the service actually calls a model. Transport configuration must be selected separately according to your Spring AI version.

### 3.2. Example of an Incorrect Configuration

~~~xml
<!-- Placing the BOM as a regular dependency instead of importing it in dependencyManagement -->
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-bom</artifactId>
        <version>1.1.0</version>
        <type>pom</type>
    </dependency>
</dependencies>
~~~

A BOM must be imported inside `dependencyManagement` with `scope=import`. If Maven reports a missing version for a starter, check the import location, artifact ID, and selected BOM.

### 3.3. Maven Multi-Module Projects

If your application consists of `mcp-server`, `mcp-client`, and `shared-domain`, you can manage `spring-ai.version` and import the BOM in a **parent POM inherited by the child modules**.

~~~text
parent-pom/
├── mcp-server/       uses server starter
├── mcp-client/       uses client starter and model starter
└── shared-domain/    DTOs and business rules
~~~

A root POM that only lists `<modules>` is not enough to automatically propagate `dependencyManagement` to other modules. Confirm the actual `<parent>` inheritance relationship.

## 4. Gradle: Two Ways to Manage a BOM

Gradle supports importing a BOM either via the Spring Dependency Management plugin or via Gradle's native `platform(...)` mechanism. Choose one clear strategy for your project so dependency resolution results are easy to reason about.

### 4.1. Approach A: Spring Dependency Management Plugin

`build.gradle` file (Groovy DSL):

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.0'
    id 'io.spring.dependency-management' version '1.1.7'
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

ext {
    springAiVersion = '1.1.0'
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.ai:spring-ai-bom:${springAiVersion}"
    }
}

dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-mcp-client'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

The `io.spring.dependency-management` plugin imports the Spring AI BOM using `mavenBom`. In a standard Spring Boot setup combined with this plugin, the Spring Boot BOM is also managed according to the Spring Boot plugin version. Only the dependencies corresponding to the starters the application adds are downloaded.

### 4.2. Approach B: Gradle Native Platform

If you do not use the dependency-management plugin, you can declare the Spring Boot BOM and Spring AI BOM as Gradle platforms:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.0'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.5.0')
    implementation platform('org.springframework.ai:spring-ai-bom:1.1.0')

    implementation 'org.springframework.ai:spring-ai-starter-mcp-client'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'

    testImplementation platform('org.springframework.boot:spring-boot-dependencies:3.5.0')
    testImplementation platform('org.springframework.ai:spring-ai-bom:1.1.0')
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

`platform(...)` brings dependency constraints from the BOM into the **Gradle configuration** where it is declared. In this example, the platforms are declared explicitly for tests so there is no reliance on assumptions about configuration inheritance. In a project with a well-defined inheritance hierarchy, this can be simplified once you verify the constraints are applied.

With Kotlin DSL, the Spring AI portion alone can be written as:

~~~kotlin
val springAiVersion = "1.1.0"

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-mcp-client")
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

This is an illustrative snippet; you still need to add the plugins, repositories, and Spring Boot BOM appropriate for a complete `build.gradle.kts`.

| Criterion | Dependency-Management Plugin | Gradle Native Platform |
| --- | --- | --- |
| Import syntax | `mavenBom "org.springframework.ai:spring-ai-bom:..."` | `implementation platform("org.springframework.ai:spring-ai-bom:...")` |
| Scope | Follows how the plugin applies dependency management | Applies to the configuration containing the platform |
| Precedence rules | Follows the plugin's mechanism | Follows Gradle dependency constraints and conflict resolution |
| Notes | Avoid arbitrarily mixing the two strategies | `platform` does not strictly force every version |

`enforcedPlatform(...)` is stronger than `platform(...)` and can force versions across other components. Do not use it as the default fix for every conflict without understanding the consequences.

## 5. Boundary of a BOM's Responsibilities

| Concern | How Does the BOM Help? | What Must You Still Do? |
| --- | --- | --- |
| Versions of managed Spring AI modules | Supplies versions from the BOM table | Add the right starters and avoid unintended overrides |
| Spring Boot version | Managed by Boot parent/BOM | Pick a supported Boot/AI pair |
| Spring AI milestone/snapshot | References dependencies for the chosen release | Configure the appropriate repository if needed |
| MCP protocol version | Not managed | Check `initialize.protocolVersion` and capabilities |
| Tool names, `inputSchema`, `tools/call` results | Not managed | Design and test the contract |
| stdio or Streamable HTTP transport | Not configured | Choose endpoint, session, and connection settings |
| Tokens, scopes, and tool-call permissions | Not granted | Authenticate and authorize on the server |
| Model and `ChatClient` | Not instantiated automatically | Add model starter and configure tool integration |

Importing the BOM properly does not mean the MCP application works automatically. When a request fails, inspect the right layer: library classpath, connection, JSON-RPC, MCP capabilities, authorization, or business logic.

## 6. Verifying Resolved Dependency Versions

### Maven

Run in the project directory:

~~~bash
mvn help:effective-pom
mvn dependency:tree -Dincludes=org.springframework.ai
mvn dependency:tree -Dverbose
~~~

`effective-pom` shows the configuration after Maven inherits from the parent and applies dependency management. `dependency:tree` shows the selected artifacts/versions and transitive paths.

Note: if a dependency declares a **direct version**, Maven may prioritize that version over the BOM default. Do not assume importing a BOM eliminates every version override.

### Gradle

Linux/macOS:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-ai --configuration runtimeClasspath
~~~

`dependencies` lists the artifacts in the target configuration; `dependencyInsight` shows which version Gradle selected and why. You can pass a specific artifact name instead of `spring-ai` to locate the source of a conflict.

### Example of an Unwanted Override

Suppose you imported the BOM at version A, yet a Maven module declares:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
    <version>B</version>
</dependency>
~~~

Version `B` can be chosen for the direct dependency, creating a combination that drifts from the BOM. Unless there is a special requirement, remove `<version>B</version>` and re-inspect the dependency tree and transitive libraries.

In Gradle, native `platform` provides **constraints**, not an absolute guarantee that no dependency can select another version. Use `dependencyInsight` to locate stronger version requirements or conflict resolutions before modifying configuration.

## 7. Controlled BOM Upgrades

1. **Capture a baseline:** record the Spring Boot, Java, Spring AI BOM versions, dependency tree, and running state of the MCP Server/Client.
2. **Choose the target version:** review the compatibility matrix, release notes, Java version, starters, and transport changes; prefer stable releases unless you specifically need a milestone/snapshot.
3. **Update the version in one place:** the `spring-ai.version` property in Maven or the BOM/version catalog configuration in Gradle.
4. **Inspect the classpath:** run `effective-pom`/`dependency:tree` or `dependencyInsight`; resolve overrides and missing artifacts.
5. **Run runtime tests:** start the services, execute `initialize`, `tools/list`, `tools/call`, and verify callbacks in `ChatClient` and the return flow.
6. **Test failure scenarios:** pass invalid arguments, insufficient permissions, timeouts, tools returning `isError`, and mismatched server/client versions or transports.
7. **Roll out with monitoring:** track errors, latency, and compatibility with older MCP Clients before full deployment.

~~~mermaid
flowchart TD
    A["Choose supported Spring Boot and Spring AI pair"] --> B["Update BOM version"]
    B --> C["Inspect dependency tree"]
    C --> D{"Versions match expectations?"}
    D -- "No" --> E["Remove overrides / resolve conflicts"]
    E --> C
    D -- "Yes" --> F["Test MCP Server and Client"]
    F --> G{"Protocol, tools, and permissions work?"}
    G -- "No" --> H["Fix config or postpone upgrade"]
    H --> F
    G -- "Yes" --> I["Deploy with monitoring"]
~~~

**A passing build is not enough** to prove the system works. `NoSuchMethodError` usually points to the classpath; HTTP `401`/`403` points to authentication/authorization; JSON-RPC `-32602` points to invalid parameters; `result.isError: true` can represent a business error from the tool. Separating layers avoids changing the BOM for unrelated issues.

## 8. Multi-Module Projects

A learning or production system can be organized as:

~~~text
spring-ai-mcp-platform/
├── parent-pom.xml or Gradle version catalog/convention
├── inventory-mcp-server/       MCP Server starter
├── support-mcp-client/         MCP Client starter + model starter
└── common-domain/              Shared DTOs and logic
~~~

**Maven:** place the Spring AI BOM in the inherited parent POM. **Gradle:** manage shared versions using a version catalog or convention plugin, though each module must still apply the corresponding platform or dependency management. Merely declaring a BOM alias in a version catalog does not make a module use its constraints.

Pin versions from a clear management source rather than scattering arbitrary overrides. Gradle dependency locking can help with reproducible builds, yet locking dependencies still does not replace MCP compatibility testing.

## 9. Common Configuration Errors

| Symptom | Where to Check | How to Fix |
| --- | --- | --- |
| Maven reports missing version for Spring AI starter | `dependencyManagement` and whether the BOM includes that artifact | Import the BOM properly or choose an available artifact |
| Gradle cannot find the starter | Repositories, platform/plugin, artifact name | Fix dependencies and repositories for the release line |
| Runtime `ClassNotFoundException` | Resolved dependency tree and version overrides | Align module versions |
| Updated BOM yet still picks old version | Direct version / another constraint | Run `dependencyInsight` and remove the override |
| MCP Client cannot connect | Transport, endpoint, security | Verify configuration on both sides |
| `tools/list` has no tools | Server tool registration/capabilities | Inspect MCP Server configuration |
| `ChatClient` does not call tools | Callback integration, model support | Verify tool discovery and model starter |
| HTTP returns 401/403 | Tokens and access permissions | Fix authentication/authorization; do not disable protection |

## 10. Practice Exercise

Suppose you have `inventory-mcp-server` providing the tool `check_stock(sku: string)` and `support-chat-client` using `ChatClient` to ask about inventory.

Implement the following using Maven **or** Gradle:

1. Choose a supported Spring Boot/Spring AI combination and import the Spring AI BOM into the shared configuration.
2. Add the MCP Server starter to `inventory-mcp-server`; do not add a model starter if the service only provides tools.
3. Add the MCP Client starter and a model starter to `support-chat-client`; keep the API key in secret configuration or environment variables.
4. Inspect the dependency tree and record the actual versions of the Spring AI artifacts used.
5. Configure matching transports on both sides; confirm the client initializes, sees `check_stock` via `tools/list`, and can invoke it with `tools/call`.
6. Test a valid SKU, a nonexistent SKU, missing `sku` parameter, insufficient permissions, and a timeout. Distinguish business errors from protocol and dependency errors.
7. Upgrade the BOM in a test environment and re-run the same test cases before deciding to deploy.

**Passing criteria:** no separate versions are attached to Spring AI starters already managed by the BOM; the classpath is clearly explained; MCP Server/Client work end to end; errors are handled at the proper layer.

## 11. Self-Check

**Q1.** Does importing the BOM automatically add the MCP Client to an application?  
**Answer:** No. You must add the client starter; the BOM only manages versions.

**Q2.** Where does Maven import the Spring AI BOM?  
**Answer:** Inside `dependencyManagement` with `type=pom` and `scope=import`.

**Q3.** What does native Gradle use to apply a BOM?  
**Answer:** `platform("org.springframework.ai:spring-ai-bom:<version>")` in the appropriate configuration.

**Q4.** Are two applications using the same Spring AI BOM guaranteed to talk MCP with each other?  
**Answer:** No. You must still check `protocolVersion`, capabilities, transport, and tool contracts.

**Q5.** Why should you run `dependencyInsight` or `dependency:tree` after changing the BOM?  
**Answer:** To see the **actual** resolved versions and spot overrides or conflicts.

**Q6.** When `tools/call` returns `result.isError: true`, can you conclude the BOM is wrong?  
**Answer:** No. That can be an execution error inside the tool. It must be distinguished from classpath, protocol, connection, and permission errors.

## Key Takeaways

The Spring AI BOM ensures Spring AI modules use consistently managed versions. In **Maven**, import the BOM via `dependencyManagement`; in **Gradle**, use the plugin's `mavenBom` or `platform(...)`. Next, declare the appropriate starters for MCP Client/Server roles, combine with a model starter if the application uses `ChatClient`, inspect resolved dependencies, and run tests covering protocol, transport, permissions, and errors. **Aligned dependencies are the baseline requirement; real MCP compatibility must still be verified at runtime.**
