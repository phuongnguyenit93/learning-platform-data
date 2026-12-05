# Initializing a Minimal MCP Server with the Spring Boot Starter

## Lesson Objectives

In the **Building Your First MCP Server over STDIO** chapter of the **SPRING_AI_MCP** module, we will create a Spring Boot application acting as a **Model Context Protocol (MCP) Server**. The server exposes a simple tool, runs as a local process, receives MCP requests from `stdin`, and returns messages via `stdout`. An MCP Client can launch this program, discover the tool, and invoke it from an AI application, such as when integrating with Spring AI's `ChatClient`.

After this lesson, you will be able to:

- Identify the roles of the **Spring Boot starter**, **MCP Server**, **tool callback**, and **STDIO transport**.
- Create a Spring Boot project structure with the appropriate MCP Server dependency.
- Declare a business method as an MCP tool using the `@Tool` annotation and register it via `MethodToolCallbackProvider`.
- Configure the application to run **without an HTTP server**, disable the banner, and keep `stdout` clean for JSON-RPC.
- Package the application into an executable JAR and configure an MCP Client to run this JAR as a child process.
- Distinguish between initialization errors, protocol errors, schema errors, and business logic errors during testing.
- Identify fundamental security boundaries before connecting tools to real systems.

**Expected outcome:** a small MCP Server named `hello-mcp-server` that exposes the `say_hello` tool. When a client calls the tool with `{"name":"Lan"}`, the server replies with a greeting. We choose business logic with no sensitive data to focus on learning how to build the server; when moving to production applications, you still need access control, resource limits, and data protection.

## 1. What Does a Minimal MCP Server Consist Of?

MCP provides a common communication contract for AI applications to access **tools**, **resources**, and **prompts**. In this first example, we only need to expose **one tool**. A full MCP Server does not have to support all three capability types from the start.

You can view the architecture as follows:

```mermaid
flowchart LR
    U["User"] --> H["AI Application / ChatClient"]
    H --> C["MCP Client<br/>manages STDIO connection"]
    C -->|"stdin: initialize, tools/list, tools/call"| S["Spring Boot MCP Server<br/>child process"]
    S -->|"stdout: JSON-RPC response"| C
    S --> T["ToolCallbackProvider"]
    T --> F["Tool say_hello"]
    S -. "stderr: operational logs" .-> L["Logs / diagnostics"]
```

**Four parts to distinguish:**

| Component | Role in this lesson | Notes |
| --- | --- | --- |
| **Spring Boot application** | Initializes the ApplicationContext, manages beans, configuration, and application lifecycle. | Runs as a standalone process; no web interface needed. |
| **Spring AI MCP Server starter** | Auto-configures the MCP Server and transport according to application properties. | Must choose an artifact and version compatible with Spring Boot and Spring AI. |
| **Tool callback** | Turns a Java method into a tool with a name, description, and schema for the MCP Server to expose. | The tool description helps the model pick the right function, but does not grant permissions. |
| **STDIO transport** | Receives MCP messages over standard input and writes responses over standard output. | `stdout` carries protocol messages only; logs go to `stderr`. |

In this model, the **MCP Client is typically the side that spawns the MCP Server process** and holds the pipes for communication. Calling a tool does not mean spawning a new process every time: a single connection can reuse the same process across multiple requests.

A Spring AI application using `ChatClient` may reside in the host process, while the tool server runs separately. The LLM proposes a tool call, but **the host decides which tools to provide and the server decides whether to execute the call**.

## 2. Preparing the Environment and Dependencies

### Prerequisites

You need a JDK compatible with your chosen Spring Boot/Spring AI versions (modern Spring AI releases use Java 17 or newer), Maven or the Maven Wrapper, and an IDE for writing Java. The machine running the MCP Client must also be able to locate the Java executable and the server JAR file.

To avoid incompatible configurations, choose **a Spring Boot and Spring AI version pair confirmed as supported by the project's release documentation**. For example, `spring-ai.version` in `pom.xml` must correspond to an actual starter available in the repository. The Maven version of the library is **different** from the `protocolVersion` string negotiated in MCP.

### Minimal Project Layout

```text
hello-mcp-server/
├── pom.xml
└── src/
    └── main/
        ├── java/com/example/hellomcp/
        │   ├── HelloMcpServerApplication.java
        │   ├── GreetingTools.java
        │   └── ToolConfiguration.java
        └── resources/
            ├── application.yml
            └── logback-spring.xml
```

With Spring Boot, the code requires very few classes because the starter handles setting up the MCP Server. We do not need to write a manual loop reading `stdin` line by line, serialize JSON-RPC ourselves, or create a `@RestController`.

### Maven: Adding the Spring AI MCP Server Starter

A Spring Boot project using Maven can declare the following main sections (placed in `pom.xml`):

```xml
<properties>
    <java.version>17</java.version>
    <spring-ai.version>REPLACE_WITH_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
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
        <artifactId>spring-boot-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-server</artifactId>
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
```

This is a **POM snippet**, not a complete POM file. Create a Spring Boot project with `spring-boot-starter-parent` or the corresponding Boot version management, then add the sections above. Replace `REPLACE_WITH_COMPATIBLE_SPRING_AI_VERSION` with an actual version before building.

For Spring AI releases providing the `spring-ai-starter-mcp-server` artifact, this starter is suitable for a server running over STDIO. In other library lines, starter names and properties may differ; in that case, check the documentation for the **exact version in use** and avoid mixing examples across releases.

**Do not add `spring-boot-starter-web`** for a pure STDIO server. If you include the web starter for another reason, you must still disable the web application when this process is used solely for STDIO.

## 3. Creating the Spring Boot Application

Create the main class at `src/main/java/com/example/hellomcp/HelloMcpServerApplication.java`:

```java
package com.example.hellomcp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class HelloMcpServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(HelloMcpServerApplication.class, args);
    }
}
```

`@SpringBootApplication` enables Spring Boot component scanning and auto-configuration. When the MCP Server starter is present alongside the proper configuration, the application will have the beans required to serve MCP over STDIO.

You do not need to create a `ServerSocket`, register HTTP routes, or write code to receive JSON-RPC manually. If the application starts up but the MCP Client cannot see the tool, the issue usually lies in **tool callback registration**, **starter naming/configuration**, or the **connection mechanism**, not a missing REST endpoint.

## 4. Writing the First Business Tool

An MCP tool describes **an action that an application is allowed to ask the server to perform**. To start, choose a pure function so the output is easy to verify. Create `GreetingTools.java`:

```java
package com.example.hellomcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class GreetingTools {

    @Tool(
        name = "say_hello",
        description = "Generate a greeting for a person using the provided name"
    )
    public String sayHello(
            @ToolParam(description = "Name of the person to greet") String name) {

        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }

        String normalized = name.strip();

        if (normalized.length() > 80) {
            throw new IllegalArgumentException("Name is too long");
        }

        return "Hello, " + normalized + "!";
    }
}
```

Three notable details:

1. **`@Tool`** publishes the tool's name and description. For an MCP Client, `say_hello` is the identifier used in `tools/call`. Changing this name can break clients calling the old name.
2. **`@ToolParam`** describes the `name` parameter, helping generate the input schema so the client/model knows how to call it. Descriptions do not replace value validation inside the method.
3. **Input validation** still belongs in your business code. Arguments from a model or client may be missing, malformed, or exceed limits.

This tool does not call a database and has no external side effects. If you later replace it with `deleteCustomer` or `refundOrder`, the server must add proper authorization and idempotency rules; a call proposed by an LLM must never be treated as proof of valid permission.

### How Will the Tool Appear to an MCP Client?

Once properly registered, `say_hello` is exposed through the tools list. An **illustrative** input schema shape might look like:

```json
{
  "name": "say_hello",
  "description": "Generate a greeting for a person using the provided name",
  "inputSchema": {
    "type": "object",
    "properties": {
      "name": {
        "type": "string",
        "description": "Name of the person to greet"
      }
    },
    "required": ["name"]
  }
}
```

The actual schema is generated by Spring AI / the MCP SDK based on Java types, annotations, and library version. When implementing, you should **inspect the actual `tools/list` output directly** rather than assuming the JSON structure above always matches field-for-field.

## 5. Registering the Tool with the MCP Server

Simply declaring `@Service` and `@Tool` may not be enough for the starter to expose the tool if the corresponding callback provider is missing. Create `ToolConfiguration.java`:

```java
package com.example.hellomcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolConfiguration {

    @Bean
    ToolCallbackProvider greetingToolCallbackProvider(GreetingTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`MethodToolCallbackProvider` creates tool callbacks from methods annotated with `@Tool`. The Spring AI MCP Server starter can pick up providers registered in the Spring context to expose them over the MCP protocol.

Registration flow:

```mermaid
flowchart TD
    A["GreetingTools bean"] --> B["@Tool sayHello(name)"]
    B --> C["MethodToolCallbackProvider"]
    C --> D["Spring AI MCP Server starter"]
    D --> E["MCP tools/list: say_hello + schema"]
    E --> F["MCP Client discovers tool"]
    F --> G["tools/call: say_hello"]
    G --> B
```

**The sign of success** is that the MCP Client reads a list containing `say_hello` and can invoke the tool. Seeing Spring Boot log "Started" only confirms that Spring bootstrapped; it does not confirm that the tool schema was registered properly.

Later you can add resources, prompts, or additional tool callbacks. For this first lesson, keep a single tool so you can clearly observe the effect of the configuration.

## 6. Enabling STDIO Transport Without Starting a Web Server

Create `src/main/resources/application.yml`:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: hello-mcp-server
        version: 1.0.0
        stdio: true
```

These properties specify:

| Property | Meaning |
| --- | --- |
| `spring.main.web-application-type: none` | Initializes Spring Boot as a non-web application without an HTTP server. |
| `spring.main.banner-mode: "off"` | Suppresses the startup banner; essential to protect stdout. |
| `spring.ai.mcp.server.name` | Server name advertised in MCP initialization info. |
| `spring.ai.mcp.server.version` | Server software version shown to the client; not the MCP `protocolVersion`. |
| `spring.ai.mcp.server.stdio: true` | Selects the STDIO MCP Server transport in starter releases supporting this property. |

Different Spring AI versions may include additional properties such as synchronous/asynchronous server mode and capability flags. Before moving to production, verify property names and defaults against your **actual release**. In this minimal configuration, no HTTP endpoints are declared because the client communicates directly over process pipes.

### Why Turning Off the Banner Is Not Enough

The STDIO transport requires:

- `stdin`: the MCP Server **reads** JSON-RPC messages sent by the client.
- `stdout`: the MCP Server **writes only** JSON-RPC messages that the client can parse.
- `stderr`: the appropriate channel for logs and diagnostic output.

Spring Boot startup logs are normally written to the console. If the logger still writes to `stdout`, log lines can interleave with JSON-RPC messages and corrupt the session, even with the banner turned off.

Therefore, with Logback, you can add `src/main/resources/logback-spring.xml` to route all console logging to stderr:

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

This example applies when the application uses Logback. If you use a different logging backend, apply the equivalent configuration. Avoid `System.out.println(...)` in server code, startup listeners, libraries, or launcher scripts. Routing logs to stderr does not mean you can log secrets freely: **you must still mask tokens, credentials, and sensitive data in logs**.

For lab exercises, you can also reduce log verbosity for readability, as long as silencing logs does not hide startup or authorization errors.

## 7. Building the JAR and Letting the MCP Client Launch It

After substituting the right Maven versions, run the project's standard build command:

```bash
./mvnw package
```

On Windows, a Maven Wrapper project usually provides `mvnw.cmd` for the same purpose. The output JAR name depends on `artifactId` and `version` in the POM, for instance `target/hello-mcp-server-0.0.1-SNAPSHOT.jar`.

The STDIO server is launched in the form:

```text
java -jar /absolute/path/to/hello-mcp-server-0.0.1-SNAPSHOT.jar
```

If you run that command yourself in a terminal, the program may **sit waiting for `stdin` input**. That can be completely normal: it is waiting for an MCP Client to send valid protocol messages, not waiting for a user to type shell commands.

**Do not run the server in one terminal and then open the client in another terminal** when using spawn-style STDIO transport: the MCP Client will create the child process itself using the command and args you configure. If you start the JAR manually beforehand, a new client will not attach to the stdin/stdout of that already-running process.

### Illustrative MCP Client Configuration

A Spring AI MCP Client application supporting STDIO can declare a connection to the server JAR as follows:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            hello:
              command: java
              args:
                - "-jar"
                - "/absolute/path/to/hello-mcp-server-0.0.1-SNAPSHOT.jar"
```

This is **client-side configuration**, placed in a separate client application; do not put it inside the server and expect the server to connect to itself. The host needs the appropriate Spring AI MCP Client starter. When the client initializes, the transport invokes the Java executable and wires up the standard streams for communication.

On Windows, use an appropriate absolute path, such as `C:/work/hello-mcp-server/target/hello-mcp-server-0.0.1-SNAPSHOT.jar`. Make sure the machine running the client has Java on PATH, the JAR is accessible, and the working directory does not break locating config files or resources.

### Can You Use MCP Inspector?

You can use a **testing MCP client**, such as an MCP Inspector compatible with the server's protocol, to observe `initialize`, `tools/list`, and `tools/call`. Select STDIO mode and enter:

- **Command**: the Java executable.
- **Arguments**: `-jar`, followed by the absolute path to the JAR.
- **Environment**: only the variables truly needed; this sample lesson requires no secrets.

Testing through a client is more reliable than typing JSON manually in a terminal because the test tool manages the lifecycle and the required MCP initialization handshake messages.

## 8. What Does a Real MCP Exchange Look Like?

Suppose the client has launched the JAR. The typical flow is:

```mermaid
sequenceDiagram
    participant C as MCP Client / Host
    participant P as Spring Boot MCP Server
    participant T as Tool say_hello
    C->>P: stdin: initialize
    P-->>C: stdout: version and capabilities
    C->>P: stdin: notifications/initialized
    C->>P: stdin: tools/list
    P-->>C: stdout: say_hello and inputSchema
    C->>P: stdin: tools/call(name=say_hello, name=Lan)
    P->>T: sayHello("Lan")
    T-->>P: "Hello, Lan!"
    P-->>C: stdout: tool result
```

Messages in an MCP session follow JSON-RPC and the negotiated protocol version contract. The following example illustrates **a call after the session has been initialized**:

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"say_hello","arguments":{"name":"Lan"}}}
```

An illustrative tool response shape:

```json
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"Hello, Lan!"}],"isError":false}}
```

In a real run, the `content` structure, result representation, and metadata may vary depending on the MCP SDK and Java result conversion. What matters is that the client receives **the result matching the request's `id`**, can read the tool output, and the server prints nothing other than protocol messages to stdout.

### STDIO Framing

MCP STDIO uses newline-delimited JSON-RPC messages: **each message is a single JSON line**. If a string contains line breaks, they must be escaped in JSON, for example `"line1\nline2"`. Printing pretty-printed multi-line JSON directly to stdout can cause the STDIO parser to misread message boundaries.

A line like:

```text
INFO Starting HelloMcpServerApplication
```

on **stdout** is invalid because it is not JSON-RPC. The exact same log line on **stderr** is not treated as an MCP message; the client can capture or display that log separately.

## 9. From MCP Server to ChatClient in an AI Application

An MCP Server does not call an LLM itself and is not required to use `ChatClient`. It **exposes capabilities**. A host application using Spring AI `ChatClient` can connect to the server through an MCP Client, retrieve tool callbacks, and pass the approved tools to the model.

Responsibility diagram:

```text
User → Host/ChatClient → LLM proposes a tool call
                     → MCP Client → STDIO → MCP Server
                                                → GreetingTools.sayHello
                     ← tool result ← stdout ←
       Host/ChatClient → LLM generates final answer → User
```

In the host, a snippet illustrating the integration point:

```java
// The approvedTools variable is created by the host from the permitted MCP callbacks.
ChatClient chatClient = chatClientBuilder
        .defaultToolCallbacks(approvedTools)
        .build();

String response = chatClient.prompt()
        .user("Greet Lan using the available tool")
        .call()
        .content();
```

This is an **integration flow example**, not complete code for setting up an MCP Client. How `approvedTools` is built depends on the Spring AI MCP Client starter and application policy. When multiple tools exist, the host should select a list appropriate for the user and context rather than granting every sensitive tool advertised by the server.

**Make a clear distinction:** a server "having registered a tool" does not mean the model "is guaranteed to call it." The model may answer directly or pick another tool; to verify the server side, use MCP Inspector or invoke `tools/call` directly through an MCP Client.

## 10. Minimal Testing Before Calling the Server Done

Do not just check that the application "starts without errors." The lab should prove all three layers: **process**, **MCP contract**, and **business logic**.

| Test case | Action | Expected result |
| --- | --- | --- |
| Process startup | Client spawns the JAR with the right command and args. | Process stays alive, does not exit immediately, stderr reflects startup status. |
| MCP initialization | Client sends `initialize` via SDK. | Both sides agree on a supported protocol version and capabilities. |
| Tool discovery | Client calls `tools/list`. | Contains `say_hello` with description and schema including `name`. |
| Valid call | `tools/call` with `name=Lan`. | Returns `Hello, Lan!`. |
| Blank input | `name` is empty or whitespace-only. | Input error is handled safely without crashing the server. |
| Input too long | `name` exceeds 80 characters after trimming. | Tool rejects input according to validation. |
| Non-existent tool | Call `tool_unknown`. | Returns an appropriate protocol/tool error without invoking the wrong method. |
| stdout log pollution | Deliberately print a startup greeting to stdout in a test environment. | Client detects non-JSON-RPC data; fix by routing to stderr. |
| Process death | Stop the process while the client is sending a request. | Host receives a disconnect or timeout error, never treating the tool call as successful. |
| Multiple calls | Call two valid names sequentially over the same connection. | Server handles multiple requests within the lifecycle supported by the SDK. |

A small pseudotest:

```text
Given  the server JAR is launched by an MCP Client over STDIO
When   the client completes initialize
And    calls tools/list
Then   the list contains "say_hello"

When   the client calls say_hello(name="Lan")
Then   the result contains "Hello, Lan!"

When   the client calls say_hello(name="")
Then   the input error is reported safely
And    the server can still handle subsequent calls
```

If automated testing is needed, a true integration test must create an MCP Client using the STDIO transport to run the packaged JAR and verify the result. A unit test calling `GreetingTools.sayHello` directly only verifies Java logic; **it does not verify STDIO, JSON-RPC, or tool registration**.

## 11. Common Errors and Root-Cause Analysis

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Maven cannot download the starter. | Wrong artifact name or a Spring AI version without that starter. | Check dependency management, repositories, and a consistent release version. |
| Spring Boot runs, but no tool appears. | Missing `ToolCallbackProvider`, bean not scanned, or wrong starter. | Check component scan config, provider bean, and `tools/list`. |
| Client reports a JSON parse error right on connect. | Banner or logs are being written to stdout. | Turn off the banner, redirect logging to stderr, remove `System.out.println`. |
| Client reports `process exited` or cannot spawn. | Wrong executable, JAR path, execute permissions, environment variables, or dependencies. | Check command/args and error details in stderr. |
| Client hangs forever while running a tool. | Tool blocked on an API/DB, missing timeout, or pipe not read/written properly. | Enforce timeouts and inspect backend calls, data streams, and resources. |
| `tools/call` reports unknown tool. | Sent name differs from `@Tool(name=...)` or client cached an old schema. | Read `tools/list` from the running server and use the exact tool name. |
| Invalid argument. | Wrong parameter name/type, missing required field, or validation failure. | Compare against `inputSchema` and return clear tool validation errors. |
| Works in IDE but fails when client runs the JAR. | Different working directory, Java runtime, environment, or relative paths. | Use absolute paths and test inside the actual client environment. |
| Tool works directly, but the model does not use it. | Host did not pass callbacks, unclear name/description, or model chose not to call it. | Verify the tool in the MCP Client first, then check `ChatClient` setup. |
| Two server instances running cause confusion. | One JAR launched manually and another JAR spawned by the MCP Client. | Track the exact process spawned by the MCP Client; do not rely on logs from another session. |

### Ordered Troubleshooting Steps

**First**, verify whether the client can spawn the process at all. If no process starts, inspect the command, arguments, JAR file, and Java runtime; do not look for bugs inside `@Tool`.

**Next**, confirm `initialize` and `tools/list` succeed. If parsing fails, inspect stdout before suspecting business logic.

**Then**, call `say_hello` directly using an MCP Client/Inspector. If that works, the MCP Server path is sound; only then inspect how the host wires callbacks into `ChatClient` and how the LLM selects tools.

**Finally**, when replacing the sample tool with business services, enforce authorization and data checks inside the server/service; a successful MCP connection **does not prove the caller is authorized to view all data**.

## 12. Security and Limitations of Your First STDIO Server

Even though this is only a greeting tool, its design sets principles that become critical once you add resources and prompts or connect a database.

### Trust Boundaries

**STDIO is a transport, not an authorization mechanism.** The server process typically runs under the OS user privileges and environment supplied by the client. In a multi-user application, a STDIO server does not automatically know who the current chat user is merely from the connected pipe. When handling personal data, you must design how to pass a **trusted identity and tenant** to the business service, or isolate processes/permission scopes appropriately.

- Only allow the host to execute **verified executables and JARs**; avoid running programs from untrusted sources.
- Grant the child process **minimal** filesystem, API, and environment variable privileges.
- Do not pass all host secrets to the child process out of convenience.
- Validate parameters on the server; do not assume every argument suggested by the model is safe.
- Do not let tool outputs, resource contents, or external prompts become system-level instructions.
- For tools with write side effects, require authorization, business-level confirmation, timeouts, and duplicate-execution protection.

### Operational Constraints

A STDIO server is usually tied to the lifecycle of one MCP Client/transport. If an application initializes many clients, it may spawn many child processes. Therefore, you should limit process counts, startup time, tool execution time, result payload size, log volume, and resource cleanup when shutting down the application.

Having no HTTP endpoint does not mean the server has no network access: a tool can still call external APIs. Restrict network access and application permissions according to actual need.

## 13. Extension Exercises

Starting from the `hello-mcp-server` application you built, add an `add_numbers` tool that takes two integers and returns their sum. Keep `say_hello` working, then complete the following:

1. Expose both tools using the same `MethodToolCallbackProvider` or a cleanly organized provider.
2. Verify that `tools/list` contains both names and an `inputSchema` with the right data types.
3. Call each tool through a STDIO MCP Client and record the results.
4. Test missing arguments, wrong types, and out-of-range numbers; explain where error handling should live.
5. Ensure debug logs do not appear on stdout and never mix with JSON-RPC.
6. Wire both tools into a host with `ChatClient`, check that the model picks tools based on user input, then restrict the host to allow only one tool in a specific scenario.

Discussion question: if a new tool is added to the server but the host application has not approved that tool yet, should it automatically appear in the list of tools the model is allowed to call? Why must **a server exposing capabilities** and **a host granting permission to invoke capabilities** remain separate?

## Key Takeaways

A **minimal MCP Server using the Spring Boot starter** only requires a Boot application, the MCP Server dependency, a business tool, a callback provider, and proper STDIO transport configuration. The MCP Client launches the child process and exchanges JSON-RPC over `stdin/stdout`; logs belong on `stderr`. To confirm everything works, test **initialize → tools/list → tools/call** through a real client before wiring it to `ChatClient`. As you expand the server, preserve clear boundaries between **exposed capabilities**, **authorized usage permissions**, and **actual business operations executed**.
