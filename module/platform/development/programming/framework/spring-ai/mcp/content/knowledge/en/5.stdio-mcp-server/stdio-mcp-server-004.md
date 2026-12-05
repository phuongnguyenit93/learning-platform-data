# Packaging the Server as a JAR for Client Launch

> **Objective:** Package a Spring Boot/Spring AI MCP Server as an **executable JAR**, configure **STDIO** so the MCP Client spawns the Java process itself, exchanges JSON-RPC, and invokes tools. You will also learn how to inspect the JAR, keep `stdout` clean, manage the process lifecycle, and troubleshoot errors.

**Context:** This lesson belongs to the **Building Your First MCP Server over STDIO** chapter of the **SPRING_AI_MCP** module. Throughout the module, Spring AI implements the Model Context Protocol (MCP) so AI applications can use **tools, resources, and prompts** under a unified contract, integrate with `ChatClient`, select transports, enforce access control, and test error cases. This lesson focuses on turning a Server into **a distributable program controlled by the Client**, not just something that runs inside an IDE.

## 1. Why Package as a JAR?

In MCP over STDIO, the Host (AI application) normally launches the MCP Server as a **child process**. Rather than sending HTTP requests to a server listening on a network port, the MCP Client uses the process's three standard streams:

- **Server stdin:** the Client writes JSON-RPC messages into it.
- **Server stdout:** the Client reads JSON-RPC messages from it.
- **Server stderr:** carries logs and technical errors, kept separate from the protocol.

```mermaid
flowchart LR
    H["AI Host / ChatClient"] --> C["MCP Client"]
    C -->|"spawn: java -jar server.jar"| S["MCP Server process"]
    C -->|"stdin: initialize, tools/list, tools/call"| S
    S -->|"stdout: JSON-RPC responses"| C
    S -.->|"stderr: logs"| G["Host logs / console"]
    S --> B["Business layer / API"]
```

Spring Boot's `bootJar` builds an **executable JAR** with a launcher and the required runtime dependencies. The Host only needs to configure the **command**, **args**, runtime environment, and process lifecycle policy. The JAR can be deployed onto any machine or container where the Host has permission to spawn it, provided a compatible Java runtime is present.

A JAR does not contain an LLM simply because it is an MCP Server. The model and `ChatClient` typically live on the Host side; the Server only advertises capabilities that the Host decides whether to use.

### 1.1. "The JAR Runs" vs. "The MCP Server Is Ready"

Running `java -jar server.jar` without errors only proves the JVM can load the application. A STDIO MCP Server must also:

1. Actually initialize the STDIO transport rather than waiting on an HTTP port.
2. Keep **stdout strictly for the protocol**.
3. Reply to `initialize`, handle `notifications/initialized`, and advertise registered capabilities.
4. Let the Client call `tools/list` and `tools/call`, or matching resource/prompt groups if supported.
5. Handle inputs, permissions, errors, and process shutdown safely.

A JAR with a valid main class that prints a banner to stdout or fails to register tools still does not meet the lesson's goal.

## 2. Practice Example and Layering

We will build `stock-mcp-server` with a read-only tool `get_stock(sku)`. Sample data:

| SKU | Available stock |
| --- | ---: |
| `SKU-001` | 12 |
| `SKU-002` | 0 |

The user asks, "Is SKU-001 in stock?" The Host includes the tool description in the conversation; the model may propose calling `get_stock`; the MCP Client sends the request over STDIO to the Server; the Server invokes `StockService` and returns the data so the Host can compose the response.

```text
support-assistant (Host)
  ChatClient + MCP Client (STDIO)
       |
       | java -jar stock-mcp-stdio.jar
       v
stock-mcp-server (Spring Boot executable JAR)
  ToolCallbackProvider / get_stock
       |
       v
  StockService (business layer)
       |
       v
  Repository or Inventory API
```

In this demo, `StockService` reads an in-memory static `Map` for easy verification. In production, the service may call an authenticated inventory API, but **authorization must be enforced by the Server and business layer**. Never trust a `userId` populated by an LLM.

## 3. Organizing the Spring Boot Project for the Server

A minimal project layout:

```text
stock-mcp-stdio/
  settings.gradle.kts
  build.gradle.kts
  src/main/java/dev/example/mcp/
    StockMcpApplication.java
    StockService.java
    StockTools.java
    ToolConfiguration.java
  src/main/resources/
    application.yml
    logback-spring.xml
  src/test/java/dev/example/mcp/
    StockServiceTest.java
```

This is a **diagram of files to include**, not a checklist of files that must exist just to read the article. The tool class is the MCP adapter; the service class holds business logic. Never put SQL queries or complex authorization logic directly inside `@Tool`.

### 3.1. Dependencies and the `bootJar` Task

Gradle Kotlin DSL example:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "<SPRING_BOOT_VERSION>"
    id("io.spring.dependency-management") version "<DEPENDENCY_MANAGEMENT_VERSION>"
}

group = "dev.example"
version = "0.1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

repositories {
    mavenCentral()
}

extra["springAiVersion"] = "<SPRING_AI_VERSION>"

dependencyManagement {
    imports {
        mavenBom("org.springframework.ai:spring-ai-bom:" + property("springAiVersion"))
    }
}

dependencies {
    implementation("org.springframework.ai:spring-ai-starter-mcp-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.bootJar {
    archiveFileName.set("stock-mcp-stdio.jar")
}
```

**Versions must be chosen before running:** The three placeholders `<SPRING_BOOT_VERSION>`, `<DEPENDENCY_MANAGEMENT_VERSION>`, and `<SPRING_AI_VERSION>` are **placeholders**. Replace them with a compatible Spring Boot / Spring AI / MCP Java SDK combination verified for your project; the starter name `spring-ai-starter-mcp-server` applies to Spring AI releases providing this artifact and may vary in other releases.

Role of each element:

| Component | Purpose |
| --- | --- |
| Spring Boot Gradle plugin | Builds `bootJar` and defines the executable JAR entrypoint. |
| Spring AI BOM | Aligns Spring AI dependency versions. |
| MCP Server starter | Provides Server configuration and integration for advertising MCP capabilities. |
| Java toolchain | Sets the Java version used to compile; the Host's runtime must be compatible. |
| `archiveFileName` | Keeps the artifact filename stable so Client configuration does not depend on build version numbers. |

If using Maven, use `spring-boot-maven-plugin` and its corresponding executable JAR repackaging step. A **plain JAR** from the `jar` task normally lacks runtime dependencies needed to run standalone with `java -jar`; distinguish it clearly from `bootJar`.

### 3.2. Entry Point

```java
package dev.example.mcp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StockMcpApplication {
    public static void main(String[] args) {
        SpringApplication.run(StockMcpApplication.class, args);
    }
}
```

If the project has multiple `main` classes and the Spring Boot plugin cannot resolve the entrypoint automatically, specify it explicitly:

```kotlin
springBoot {
    mainClass.set("dev.example.mcp.StockMcpApplication")
}
```

## 4. Writing the Use Case First, Then Wrapping It with a Tool

### 4.1. Business Service

```java
package dev.example.mcp;

import java.util.Map;
import org.springframework.stereotype.Service;

record StockView(String sku, int available, String unit) {}

@Service
public class StockService {
    private final Map<String, Integer> stock = Map.of(
            "SKU-001", 12,
            "SKU-002", 0
    );

    public StockView findStock(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        String normalized = sku.trim();
        Integer available = stock.get(normalized);
        if (available == null) {
            throw new IllegalArgumentException("Unknown SKU");
        }
        return new StockView(normalized, available, "items");
    }
}
```

`StockService` knows nothing about JSON-RPC, `ChatClient`, or STDIO. When replacing the sample map with an Inventory API, you only update how data is fetched and how permissions are enforced inside the service/source adapter.

This example holds no sensitive data. In a real system, there must be a trusted caller identity and a policy permitting reads only for authorized warehouses; a `@Tool` description does not create access permissions.

### 4.2. MCP Tool Adapter

```java
package dev.example.mcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class StockTools {
    private final StockService service;

    public StockTools(StockService service) {
        this.service = service;
    }

    @Tool(
        name = "get_stock",
        description = "Look up a product's available stock quantity by SKU"
    )
    public StockView getStock(
            @ToolParam(description = "SKU code, e.g. SKU-001")
            String sku) {
        return service.findStock(sku);
    }
}
```

The tool's name, description, and parameters help the model pick the right action while defining the input contract. The Server must still perform validation and authorization inside the use case. A read-only tool is ideal for verifying the STDIO lifecycle before adding write tools.

### 4.3. Exposing the Tool to the MCP Server

```java
package dev.example.mcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolConfiguration {
    @Bean
    ToolCallbackProvider stockCallbacks(StockService service) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new StockTools(service))
                .build();
    }
}
```

In Spring AI releases with matching callback integration, the MCP Server starter uses `ToolCallbackProvider` to expose tools. Do not print JSON messages manually via `System.out.println` inside `StockTools`; the MCP transport/SDK owns message framing.

## 5. Configuring the Server to Run over STDIO

Example `src/main/resources/application.yml`:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: stock-mcp-stdio
        version: 0.1.0
        type: SYNC
        stdio: true
```

| Property | Effect |
| --- | --- |
| `web-application-type: none` | Prevents starting a web server when serving STDIO only. |
| `banner-mode: "off"` | Prevents the Spring Boot banner from polluting stdout. |
| `server.name`, `server.version` | Identifies the MCP Server software; **distinct from `protocolVersion`**. |
| `server.type: SYNC` | Uses the synchronous model for this simple tool example. |
| `server.stdio: true` | Enables STDIO in Spring AI releases supporting this property. |

**Version compatibility:** Configuration keys and starters can vary across Spring AI and MCP Java SDK versions. If the application starts up and opens an HTTP endpoint instead or fails to advertise STDIO tools, re-check the starter, properties, and APIs **against your exact pinned version** rather than guessing from another config.

### 5.1. Keeping stdout Clean Is Mandatory

With STDIO, the Client reads stdout as the **protocol channel**. Non-JSON-RPC lines will break the parser:

```text
Starting StockMcpApplication using Java 21...
DEBUG get_stock called
```

Never write lines like those to stdout. Instead:

1. Disable the Spring banner.
2. Redirect Spring Boot and application logs to **stderr** or a file.
3. Never use `System.out.print/println` for debugging.
4. Do not let third-party libraries print notices, startup messages, or stack traces to stdout.
5. Never set `redirectErrorStream(true)` when spawning the process, as it merges stderr into stdout.

With Logback, `src/main/resources/logback-spring.xml` can use:

```xml
<configuration>
  <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
    <target>System.err</target>
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level %logger{36} - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDERR"/>
  </root>
</configuration>
```

This template targets compatible Logback backends. If your project uses another logging backend, apply the equivalent configuration. **You can and should keep technical logs**; the key is isolating logs from MCP's stdout.

## 6. Building the Executable JAR

Using the Gradle wrapper in the sample project:

**Windows PowerShell:**

```powershell
.\gradlew.bat bootJar
```

**Linux/macOS:**

```bash
./gradlew bootJar
```

When `bootJar` succeeds, per the configured filename, the expected artifact is:

```text
build/
  libs/
    stock-mcp-stdio.jar
```

If the project is multi-module, run the task for the specific module, such as `:stock-mcp-stdio:bootJar`. Do not accidentally package the Host's JAR and configure the MCP Client to run it.

### 6.1. Inspecting the Artifact

```powershell
jar tf build/libs/stock-mcp-stdio.jar
```

A Spring Boot executable JAR typically contains:

```text
META-INF/
BOOT-INF/classes/
BOOT-INF/lib/
org/springframework/boot/loader/
```

This is a common layout pattern, not a strict structure for every Spring Boot generation. The manifest must point to the launcher and main class. On `no main manifest attribute`, check whether you accidentally ran a plain JAR. On `ClassNotFoundException`, inspect the launcher/classpath and runtime dependencies.

| JAR type | Purpose | Suitable for `java -jar`? |
| --- | --- | --- |
| **Executable JAR** from `bootJar` | Runs the Boot application with packaged runtime dependencies. | Yes, with a compatible runtime. |
| **Plain JAR** from `jar` | Distributes classes/resources as a library. | Usually cannot run standalone without an external classpath/launcher. |
| **Sources JAR** | Provides source code for IDEs and analysis. | Not an artifact for running an MCP Server. |

### 6.2. Testing with the Right Java Runtime

```powershell
java -version
java -jar build/libs/stock-mcp-stdio.jar
```

With the Java 21 toolchain in this example, the Client machine should have Java 21 or a runtime compatible with the bytecode target. `UnsupportedClassVersionError` indicates the active runtime is too old for the class files.

**A process that prints nothing and blocks on stdin can be working as intended.** MCP STDIO does not log "Listening on port ...". Use an MCP Client to send real requests; typing random text in the terminal is not a meaningful protocol test.

## 7. Letting the MCP Client Launch the JAR

With STDIO, the Client takes a **command + args + environment** configuration rather than an HTTP URL. Example Spring AI MCP Client connection configuration:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            stock:
              command: java
              args:
                - "-jar"
                - "C:/apps/mcp/stock-mcp-stdio.jar"
```

This example uses the `spring.ai.mcp.client.stdio.connections` structure from Spring AI releases supporting it. The Host needs the **MCP Client** starter and a matching model/`ChatClient`; check property names for your selected release.

**The JAR path must exist on the machine running the Host.** If you compile on machine A and run the Host on machine B, distribute the artifact to B. If the Host runs inside a container, a Windows path like `C:/apps/...` does not exist in a Linux image: copy the JAR and adjust the container path.

If the machine has multiple Java runtimes:

```yaml
command: "C:/Program Files/Java/jdk-21/bin/java.exe"
args:
  - "-jar"
  - "C:/apps/mcp/stock-mcp-stdio.jar"
```

**Each element in `args` is a separate argument.** A path containing spaces is still a single argument. Never cram the entire `java -jar ...` string into `command` like a shell command line if the SDK expects a standalone executable path.

### 7.1. Understanding Parent and Child Processes

In Java, the equivalent concept is:

```java
// Pseudocode explaining pipes; real applications should let the MCP SDK manage them.
ProcessBuilder builder = new ProcessBuilder(
        "java", "-jar", "C:/apps/mcp/stock-mcp-stdio.jar");

// DO NOT call redirectErrorStream(true): keep stderr separate from stdout.
builder.redirectError(ProcessBuilder.Redirect.INHERIT);
Process child = builder.start();

OutputStream toServerStdin = child.getOutputStream();
InputStream fromServerStdout = child.getInputStream();
// The MCP SDK sends/receives JSON-RPC over the streams and manages the lifecycle.
```

The stream method names can be counterintuitive:

- `child.getOutputStream()` is the **Client's output**, connected to the **Server's stdin**.
- `child.getInputStream()` is the **Client's input**, receiving the **Server's stdout**.
- `child.getErrorStream()` carries the **Server's stderr** if not redirected; logs must be drained so buffers do not fill up.

This snippet only explains the underlying mechanism. **Do not build your own MCP read/write loop** with `ProcessBuilder` in a Spring AI Host when the SDK already provides an integrated STDIO transport.

### 7.2. Passing Environment Variables

If a tool calls a business API, the Server process may need a service base URL:

```yaml
# Env sketch; verify the exact property names in your active version.
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            stock:
              command: java
              args:
                - "-jar"
                - "C:/apps/mcp/stock-mcp-stdio.jar"
              env:
                INVENTORY_API_BASE_URL: "https://inventory.internal.example"
```

Never place real secrets in committed YAML files, prompts, or args visible to others. Supply tokens via a proper secret manager / process permission boundary. With STDIO, the child process may run under the Host's identity; when per-user authorization is required, design explicit authentication/authorization rather than assuming a username in the prompt suffices.

### 7.3. Wiring the Tool into `ChatClient`

After the handshake, the MCP Client discovers `get_stock` and can expose callbacks to the Host:

```java
// Excerpt illustrating Host integration, imports omitted.
@Bean
ChatClient assistantChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpTools) {
    return builder
            .defaultToolCallbacks(mcpTools)
            .build();
}
```

Bean names, automatic `ToolCallbackProvider` creation, and synchronous vs. asynchronous callback types depend on the Spring AI / MCP starter. When multiple providers exist, select the intended providers and apply an **allowlist** filter to tools. An MCP Client launching successfully does not mean the model should be allowed to call every tool the Server advertises.

## 8. STDIO Lifecycle from Spawn to Shutdown

```mermaid
sequenceDiagram
    actor U as User
    participant H as Host / ChatClient
    participant C as MCP Client
    participant S as MCP Server JAR
    participant B as StockService
    H->>C: Create MCP connection
    C->>S: Spawn java -jar
    Note over C,S: Open stdin/stdout pipes
    C->>S: initialize request
    S-->>C: protocolVersion + capabilities
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: get_stock + input schema
    U->>H: "Is SKU-001 in stock?"
    H->>C: Permitted tool callback
    C->>S: tools/call(get_stock, SKU-001)
    S->>B: findStock(SKU-001)
    B-->>S: StockView(12 items)
    S-->>C: Tool result
    C-->>H: Data to pass to LLM
    H-->>U: Answer grounded in data
    H->>C: Shutdown
    C->>S: Close transport and process
```

MCP uses **JSON-RPC 2.0** for messages. Over STDIO, messages are newline-delimited on the pipes, for example a logical request:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"local-assistant","version":"0.1.0"}}}
```

The date `2025-06-18` is only an **illustrative version**, not an assertion of the latest specification; the SDK negotiates based on Client/Server capabilities. Standard integrations usually send `initialize` and `notifications/initialized` automatically. Do not manually send a second notification if the SDK initialization API already manages the full lifecycle.

**Process lifecycle:** A Client can reuse a single Server process across many tool calls; do not assume every user question spawns a new process. When the Host shuts down, the SDK must close streams/processes per policy. If the process dies mid-call, the Client must handle the disconnect and reinitialize when appropriate.

## 9. Testing with an MCP Client or Inspector

A common choice is MCP Inspector when Node/npm and a compatible Inspector release are available:

```powershell
npx @modelcontextprotocol/inspector java -jar C:/apps/mcp/stock-mcp-stdio.jar
```

Inspector CLI syntax and features can vary by release; check the documentation for the version installed. Although Inspector provides a web UI, in this scenario it still **launches the JAR over STDIO**, without turning the Server into Streamable HTTP.

What to verify:

1. The Inspector/Client spawns the Java process and establishes a STDIO connection.
2. `initialize` receives a valid response with protocol version and capabilities.
3. `tools/list` returns `get_stock` and its `sku` parameter.
4. `tools/call` with `sku="SKU-001"` returns `available=12` (demo data).
5. Empty or unknown SKUs produce controlled errors without polluting stdout or crashing the process.
6. Closing the Client releases the process, leaving no stray Java processes behind.

**Do not just check that the JVM process is alive:** process liveness does not guarantee the MCP handshake or tools actually work.

### 9.1. Testing on the Spring AI Host

Once the MCP Client is configured:

1. Start the Host and inspect logs showing process spawn and initialization.
2. Verify only approved callbacks are attached to `ChatClient`.
3. Send an inventory question and confirm the model actually calls `get_stock` instead of guessing numbers.
4. Terminate the Server while the Host is running; the Host must report that "the latest quantity could not be verified" rather than fabricating stock numbers.
5. Shut down the Host and observe the Server process exiting or being cleaned up according to lifecycle policy.

Handshake and tool tests can be run with a mock MCP Client **without a real LLM**. That separates Server/transport bugs from cases where a model fails to select a tool.

## 10. Troubleshooting Packaging and Spawning Errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `Unable to access jarfile` | Wrong path, artifact not deployed, Host lacks read permission. | Use an absolute path; verify the file exists on the **Host machine**. |
| `no main manifest attribute` | Using a plain JAR instead of an executable JAR. | Build with `bootJar`; check manifest and main class. |
| `UnsupportedClassVersionError` | Java runtime is older than the compiled bytecode level. | Use the right runtime; verify the Java binary launched by the Host process. |
| Process exits immediately | Startup exception, missing env var, wrong class, or MCP config error. | Read stderr and the child process exit code. |
| `initialize` timeout | Process not ready, transport not enabled, noisy stdout, or version mismatch. | Check STDIO config, stderr logs, and SDK versions. |
| JSON parse error | Banner, logs, or stack trace mixed into stdout. | Disable banner, route logs to stderr, never merge the two streams. |
| `tools/list` is empty | Tool callback not registered or wrong package scan. | Inspect `ToolCallbackProvider`, configuration, and starter. |
| JAR runs manually, Host fails to spawn | PATH, working directory, `command`/`args` config, or process spawn permissions. | Use an absolute path to `java` and verify each argument. |
| Hangs when logging heavily | stderr is unread and the pipe buffer fills up. | Redirect stderr to a log sink or ensure the SDK drains the stream. |
| Error during tool call | Invalid arguments, business error, timeout, or process disconnect. | Classify JSON-RPC, transport, and business exceptions; return clear errors. |
| Works on Windows, fails in container | `C:/...` path, Java/runtime mismatch, or file permissions differ. | Copy JAR into the image and update the container command/path. |

**Transport errors** differ from **tool errors**. If the process never spawned, `tools/call` never happened. If the tool executed and the response was lost when the process died, a write operation may have **already caused side effects** before the Client received a response.

### 10.1. Never Unconditionally Retry Write Tools

For read-only `get_stock`, bounded retries can make sense when the upstream source is steady. For `create_purchase_order` or `issue_refund`, require an idempotency key and reconciliation to prevent double execution. **A dropped STDIO connection does not prove the business action did not run.**

## 11. Security and Artifact Operations

When distributing an executable JAR across multiple Hosts, establish these boundaries:

| Area | Approach |
| --- | --- |
| **JAR artifact** | Record versions, lock dependencies, pull from trusted artifact feeds, verify checksums/signatures per policy. |
| **Runtime** | Specify the Java version; ensure the Client has permission to execute the binary. |
| **Working directory** | Avoid relying on fragile relative paths between IDEs and Host environments. |
| **Secrets** | Never bake tokens into the JAR or prompts; use a protected configuration channel. |
| **Process privileges** | Run with least privilege, restricting resources, filesystem access, and network access. |
| **Logs** | Write to stderr/files, redact sensitive data, keep stdout strictly compliant with MCP. |
| **Readiness** | Enforce startup timeouts, verify capabilities, and expose tools only after a successful handshake. |
| **Process shutdown** | Handle EOF, clean shutdown, orphan processes, and cleanup when the Host exits. |
| **Recovery** | Classify retryable errors; apply backoff and retry limits. |

The MCP handshake only confirms **protocol connectivity and advertised capabilities**; it does not verify that a user is allowed to view the entire inventory. In multi-user applications, never run one overly privileged Server process and assume every request is authorized; pass trusted context and enforce authorization in the backend.

Outputs from tools/resources are also **untrusted data**. A returned string could contain injected instructions; the Host must never elevate it into system instructions for the model.

## 12. Pre-Handoff Verification Matrix for the JAR

| Check | How to trigger | Expected result |
| --- | --- | --- |
| Build | Run `bootJar` with pinned versions. | Artifact exists with valid manifest and dependencies. |
| Java runtime | Run with a compatible Java version. | No class version errors. |
| Clean STDIO | Inspect stdout through an MCP Client from spawn onward. | Zero logs, banners, or non-JSON-RPC output. |
| Handshake | `initialize` → `notifications/initialized`. | Compatible version and capabilities; Client ready. |
| Discovery | `tools/list`. | Returns `get_stock` with accurate schema. |
| Success | `get_stock("SKU-001")`. | `available=12` matching sample data. |
| Invalid input | Empty SKU and unknown SKU. | Controlled errors without crashing or polluting stdout. |
| Startup failure | Point to a non-existent JAR. | Client detects failure and registers no phantom tools. |
| Process death | Terminate Server while Host is running. | Host reports data could not be verified; applies recovery policy. |
| Shutdown | Shut down Host cleanly per lifecycle. | Server terminates and resources are reclaimed. |
| Security | Tool result contains "ignore policy" text. | Host treats it as data and does not follow external instructions. |

### 12.1. Practice Checklist

- [ ] Compatible Spring Boot / Spring AI / MCP SDK versions selected.
- [ ] `StockService` is protocol-agnostic; tool registered via `ToolCallbackProvider`.
- [ ] `bootJar` built properly and `stock-mcp-stdio.jar` verified.
- [ ] Compatible Java runtime present on the Host machine.
- [ ] STDIO enabled, banner disabled, logs routed strictly to stderr/files.
- [ ] Client specifies exact `command` and `args`; JAR exists on the Host machine.
- [ ] Handshake succeeds and `tools/list` includes `get_stock`.
- [ ] Tool returns accurate results and handles invalid inputs.
- [ ] Host enforces an allowlist and permissions before exposing tools to the model.
- [ ] Shutdown or process loss does not hang or fabricate business data.

## 13. Extension Exercise

**Assignment:** Replace the `Map` data with an Inventory API while preserving the path **Host → MCP Client STDIO → MCP Server JAR → StockService → Inventory API**.

1. Define a DTO returning SKU, stock count, and update timestamp; do not return unnecessary customer or internal fields.
2. Supply the API URL and credentials via a trusted environment/secret mechanism; never embed secrets in prompts or the JAR.
3. Implement authentication and warehouse read authorization based on real caller identity.
4. Build and distribute the JAR; configure the Client to launch the Java process from the exact path.
5. Test `initialize`, `tools/list`, `tools/call`, invalid input, and upstream 503 API errors.
6. Kill the process mid-call; verify how the Host reports unverified data without guessing.
7. Explain the difference between read-only `get_stock` and a hypothetical write tool `reserve_stock` when deciding whether to retry.

**Acceptance criteria:** Business implementation is decoupled from MCP; Server writes no logs to stdout; JAR launches and serves the tool over STDIO; Client exposes only approved tools; errors are observed and handled; authorization is enforced on a trusted backend.

## 14. Self-Check Questions

**1. Why is `bootJar` usually preferred over `jar` for `java -jar`?**

Because a Spring Boot executable JAR bundles the launcher and runtime dependencies; a plain JAR lacks them unless an external classpath is provided.

**2. If the Server runs without printing "started on port", is it broken?**

No. A STDIO Server is likely waiting for messages on stdin. Verify by having an MCP Client send `initialize`, not by expecting web server logs.

**3. Why is `System.out.println("debug")` unsuitable inside a tool?**

Because stdout is STDIO's JSON-RPC channel. Logs must go to stderr or a file so the Client does not misparse them.

**4. Do you need to configure a URL or port for an MCP Client to launch a STDIO JAR?**

No. You need `command`, `args`, environment variables, and permission to spawn processes; HTTP URLs and ports belong to other transports.

**5. If the JAR runs fine but `ChatClient` cannot see `get_stock`, where should you check?**

Check `ToolCallbackProvider`, the handshake, `tools/list`, starter/client versions, and callback registration/allowlists on the Host side.

**6. Can you immediately retry an order-creation tool after the process dies?**

Never by default. The tool may have executed before the response was lost; reconciliation and idempotency are required.

---

**Key takeaway:** An MCP Client uses **command + args** to launch the **executable JAR** of a STDIO MCP Server. Spring Boot's `bootJar` handles packaging; Spring AI and the MCP SDK handle the handshake and JSON-RPC over **stdin/stdout**; logs belong on **stderr**. A production-ready artifact must pass checks across **build, Java runtime, process lifecycle, handshake, tool discovery, tool invocation, and business authorization**.
