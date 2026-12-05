# Testing STDIO with Subprocesses and Unpolluted Stdout

> **Goal:** Design and test a **Spring AI MCP Client** that spawns an MCP Server via a **STDIO child process**; accurately distinguish `stdin`, `stdout`, and `stderr`; verify the JSON-RPC flow from `initialize` through `tools/list` and `tools/call`; detect banners, loggers, stack traces, or startup messages **polluting stdout**; and handle timeouts, process failures, pipe closure, and cleanup without leaving orphan processes.

**Lesson context:** This lesson belongs to the **Integration Testing and Failure Scenarios** chapter of the **SPRING_AI_MCP** module. Spring AI integrates the Model Context Protocol (MCP) so AI applications can access **tools, resources, and prompts** under a unified contract, build MCP Servers/Clients, integrate `ChatClient`, select transports, enforce permissions, and test tool errors. The focus here is **genuinely verifying the STDIO transport path when the Server runs as a child process**, not just testing a Java method returning expected data.

**Version scope:** Examples use MCP JSON-RPC and Java/JUnit 5 following general principles. Property names, `McpSyncClient`/`McpAsyncClient` APIs, lifecycle management, and protocol support in Spring AI/MCP Java SDK are **version-dependent**. Path values, commands, and protocol versions in this lesson are **illustrative** and must be adapted to your application. No command execution or file creation outside the two assigned lesson files is required.

## 1. The Most Common Failure: Server Starts, Yet MCP Client Cannot Initialize

Suppose the Host is configured as:

```text
Spring AI Host
  └─ MCP Client (STDIO)
       └─ java -jar inventory-mcp-stdio.jar
```

When run directly in a terminal, the Server prints:

```text
Starting Spring Boot 3.x ...
INFO  ... Started InventoryMcpApplication
Inventory MCP Server ready!
```

Visually, the program appears to start fine. However, if those lines are written to **stdout**, the MCP Client may try to read them as **MCP messages** and fail before calling any tool.

The root cause lies in the **transport contract**: in MCP over STDIO, `stdout` is not a place for greetings or operational logs—it is the **protocol data channel** from Server to Client.

### 1.1. Separate the Three Channels from the Start

| Channel | Data Direction | Purpose |
| --- | --- | --- |
| Server process **stdin** | MCP Client → Server | Carries JSON-RPC messages sent by the Client. |
| Server process **stdout** | Server → MCP Client | Carries **only valid MCP/JSON-RPC messages**. |
| Server process **stderr** | Server → Host/log collector | Startup diagnostics, logs, warnings, stack traces, and progress/debug output if needed. |

A STDIO program can **write plenty of logs to stderr** without breaking the protocol. Conversely, a single misplaced `System.out.println("Ready")` is enough to prevent the Client from parsing.

### 1.2. A Test Requirement Must Prove Two Separate Things

1. **Functionality:** The Client initializes, discovers, and calls an MCP tool.
2. **Transport cleanliness:** Every line from `stdout` conforms to the MCP message format. No out-of-protocol logs or banners appear at startup, during requests, on errors, or during shutdown.

A test checking only process **exit code = 0** or active ports is **not enough** to prove these two things.

## 2. What Is the MCP STDIO Contract Really?

In MCP's STDIO transport, the Server reads from `stdin` and writes **newline-delimited JSON-RPC 2.0** messages to `stdout`. Each message should be serialized as **a single JSON line**. Any newlines inside string values must be JSON-escaped rather than emitted as raw line breaks that split messages.

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client transport
    participant P as Server process
    participant E as stderr log collector
    H->>C: Configure child process
    C->>P: Spawn process
    Note over C,P: stdin/stdout = JSON-RPC lines
    C->>P: initialize request (stdin)
    P-->>C: initialize response (stdout)
    P-->>E: "Server initialized" (stderr)
    C->>P: notifications/initialized (stdin)
    C->>P: tools/list (stdin)
    P-->>C: tools/list result (stdout)
    C->>P: tools/call echo_text (stdin)
    P-->>C: CallToolResult (stdout)
    H->>C: close / shutdown
    C->>P: Close pipes / terminate per lifecycle
```

**What not to do:** Prepend `Content-Length: ...` like some other JSON-RPC protocols or manually inject HTTP headers into the STDIO stream if the MCP SDK uses **newline-delimited JSON-RPC**. MCP STDIO is **not HTTP** and cannot be tested with HTTP `POST /mcp`.

### 2.1. Requests, Responses, and Notifications

A **Request** has an `id` and expects a response:

```json
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

A **Response** returns the matching ID:

```json
{"jsonrpc":"2.0","id":1,"result":{"tools":[]}}
```

A **Notification** has no top-level `id` and **expects no response**:

```json
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

During initialization, the SDK may send `initialize` with capabilities and a version negotiated by both sides. Tests using **fixed request IDs** are convenient for fixtures, while real applications may use numeric or string IDs per JSON-RPC.

### 2.2. When Responses Arrive Out of Order

If the Client allows multiple concurrent requests, responses may return in a different order than sent. Tests should not always assume "line 2 is `tools/list`" once concurrency is enabled; instead, **match by `id`** and verify every message is valid.

Server notifications may appear interleaved between responses. They are still valid JSON-RPC, not "stdout noise". Distinguish carefully:

```text
Valid:   {"jsonrpc":"2.0","method":"notifications/...","params":{...}}
Invalid: 2026-11-28 INFO Starting...
Invalid: Inventory MCP started
Invalid: DEBUG handled tools/list
```

### 2.3. Unicode and Line Framing

JSON-RPC can contain Vietnamese (or other UTF-8 text):

```json
{"jsonrpc":"2.0","id":5,"result":{"content":[{"type":"text","text":"Product found"}]}}
```

Both sides must agree on UTF-8. When a JSON string needs to contain a line break, the serializer must escape it:

```json
{"jsonrpc":"2.0","id":6,"result":{"text":"line 1\nline 2"}}
```

This is **one line on the wire**, because `\n` inside the JSON string is an escape sequence, not a physical line break.

## 3. Real Path of Spring AI MCP Client and Child Process

On the Host side, a STDIO configuration creates a connection to a separate process:

```mermaid
flowchart LR
    U["User"] --> H["ChatClient"]
    H --> T["MCP ToolCallbackProvider"]
    T --> C["MCP Client"]
    C -->|"process stdin"| S["Child MCP Server"]
    S -->|"process stdout"| C
    S -->|"process stderr"| L["Log/diagnostic drain"]
    S --> B["Business service"]
    C --> T
    T --> H
```

An error on stdout can occur **before any tool is ever called**. Therefore, you need dedicated **transport contract** tests, not only integration tests after `ToolCallbackProvider` has initialized.

### 3.1. Spring AI Host Configuration Example

```yaml
# application-test.yml
# Property names reflect Spring AI versions supporting stdio.connections;
# verify exact keys against your dependency version.
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          connections:
            echo-fixture:
              command: java
              args:
                - "-jar"
                - "/opt/tests/echo-mcp-stdio.jar"
              env:
                MCP_TEST_MODE: "true"
```

The `command: java` value must be a valid executable in the environment **running the Host**. `args` are separate argument elements and should not be joined into a single string passed through a shell.

**Avoid:**

```yaml
# Anti-example: may be treated as the name of a single executable.
command: "java -jar /opt/tests/echo-mcp-stdio.jar"
```

### 3.2. Differences Between Windows and Linux

| Issue | Windows | Linux/Container |
| --- | --- | --- |
| Java command | `java.exe`; path may contain spaces. | `/usr/bin/java` or `JAVA_HOME/bin/java`. |
| JAR file | `C:/tests/mcp/echo.jar`. | `/opt/tests/echo.jar`. |
| Path separators | `\` or `/` depending on API/path; quote carefully. | `/`. |
| Working directory | May differ from the currently open terminal. | Usually app/container directory. |
| Execution permissions | ACLs, antivirus, file locks. | User/execute bit, mounts, SELinux/AppArmor. |
| Encoding | Console code page may differ from UTF-8. | Locale also needs UTF-8 verification. |

If the Host runs inside a container, the JAR path must **exist inside the container**. Do not assume a JAR on your laptop will automatically be inside the image.

### 3.3. Do Not Switch Transports When Tests Fail

If STDIO fails due to polluted stdout, switching to HTTP hides the bug instead of fixing it. The goal of this lesson is to prove the **STDIO contract** is genuinely sound. Separate HTTP tests do not replace STDIO tests.

## 4. Common Sources of Stdout Pollution

| Source | Symptom | Fix |
| --- | --- | --- |
| `System.out.println` in Server | `Ready`, `debug` lines appear before JSON. | Use `System.err` or a logger configured for stderr. |
| Spring Boot console logging | Banner, INFO/WARN on stdout. | Disable console banner; point ConsoleAppender to stderr. |
| Third-party libraries | Progress lines or warnings that are not JSON-RPC. | Configure output or use a controlled wrapper/adapter. |
| Launcher script | `echo Starting...` before launching Java. | Redirect `echo` to stderr or remove it. |
| Build tool used as launcher | Gradle/Maven prints task logs. | Run the built artifact/executable; never use build output as MCP stdout. |
| Stack traces | Exceptions printed to stdout. | Direct logs to stderr; emit valid protocol responses/errors if possible. |
| Shell prompt/terminal profile | Profile messages or shell errors. | Avoid launching MCP through an interactive shell unless needed. |
| ANSI progress/colors | Escape sequences or control characters. | Disable color/progress output on the protocol channel. |
| Startup BOM/encoding | JSON parser reports stray characters before `{`. | Standardize UTF-8 encoding; write no BOM outside JSON. |
| Shutdown hook | `Goodbye` printed to stdout on exit. | Log to stderr; test the shutdown phase too. |

**Note:** A business-valid logging statement is still **noise** if written to stdout. Channel separation is a transport requirement, regardless of whether the log is "useful".

### 4.1. Spring Boot Banner

For a Spring Boot MCP Server running over STDIO, configure the banner and console logging so stdout stays clean:

```yaml
spring:
  main:
    banner-mode: off
    web-application-type: none
```

`web-application-type: none` is appropriate only when this is a **STDIO Server not running a web server**. Toggling the web application type alone does not guarantee every library stays silent on stdout.

Example Logback console appender directing logs to stderr:

```xml
<configuration>
  <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
    <target>System.err</target>
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level [%thread] %logger - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDERR"/>
  </root>
</configuration>
```

This is an **illustrative Logback configuration snippet**, not an extra file to create during this Knowledge step. When using Log4j2/JUL or custom logging, configure the corresponding appender/handler accordingly.

**Never** use `redirectErrorStream(true)` on the Client side to "avoid losing logs": doing so merges stderr into stdout and **turns valid logs into protocol noise**.

## 5. Designing a Layered Testing Strategy

Do not start with a real LLM. When testing STDIO, separate layers so failures have clear origins:

| Layer | Subject Under Test | What to Prove |
| --- | --- | --- |
| **A – Fixture/process** | Real Server program launched via `ProcessBuilder`. | Spawns cleanly with right args/env/cwd; clear exit/timeout/cleanup. |
| **B – Wire contract** | `stdin`/`stdout`/`stderr`. | Every stdout line is MCP JSON-RPC; stderr is separate; no banners/logs. |
| **C – MCP handshake** | `initialize` / `notifications/initialized`. | Valid version/capabilities and initialization lifecycle. |
| **D – MCP tool discovery/execution** | `tools/list` / `tools/call`. | Tool contract and callback results match schema. |
| **E – Spring AI integration** | MCP Client starter/SDK, `ToolCallbackProvider`, `ChatClient`. | Tools reach the Host and invoke the right process. |
| **F – Failure injection** | Early exit, noise, EOF, malformed JSON, timeout, stderr flood. | Clear failure and resource cleanup without hanging the test suite. |

A Layer E test might fail due to an unrelated model provider or network issue. Layers A–D quickly isolate STDIO bugs **without needing a real model**.

### 5.1. Why Keep a Minimal MCP Server Fixture?

Using the production MCP Server for transport tests can pull in databases, OAuth, external resources, caches, or business schemas. A **fixture Server** handling only `initialize`, `tools/list`, and `tools/call echo_text` helps:

- Run fast with no external systems.
- Intentionally emit stdout noise to verify the detector works.
- Simulate startup delays, process exits, and malformed frames.
- Verify JSON-RPC IDs and lifecycle ordering.
- Reduce false failures caused by models or backends.

The fixture must run as a **separate process**, not just a Java object invoked directly in the same JVM. Without spawning a real process, you miss CLI, pipe, env, working directory, logging, and shutdown bugs.

## 6. Preparing a Minimal MCP STDIO Fixture

Here we use Java 17+ and Jackson for JSON; the `EchoMcpStdioServer` class illustrates an MCP Server fixture **strictly for integration tests**, not an official MCP SDK Server. It allows testing the wire contract without invoking the full application's Spring AI auto-configuration.

### 6.1. Fixture Contract

| Method | Returns |
| --- | --- |
| `initialize` | Selected version, capabilities with tools, and serverInfo. |
| `notifications/initialized` | Sends no response. |
| `tools/list` | One tool `echo_text` with `inputSchema`. |
| `tools/call` for `echo_text` | `content` containing echoed text, `isError:false`. |
| Unknown method | JSON-RPC error `-32601` if it is a request. |

The test uses example version `2025-06-18`. When integrating with a specific SDK, pick a protocol version that **both sides genuinely support**; the fixture is not universally compatible with every MCP release.

### 6.2. Java Fixture Source

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/**
 * TEST FIXTURE ONLY: a minimal MCP STDIO process.
 * Intentionally does not boot Spring Boot or open any HTTP port.
 */
public final class EchoMcpStdioServer {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String VERSION = "2025-06-18";

    public static void main(String[] args) throws Exception {
        boolean badStdout = Arrays.asList(args).contains("--pollute-stdout");

        // This line is valid because it only writes to stderr.
        System.err.println("[fixture] starting MCP STDIO process");

        if (badStdout) {
            // ONLY for negative testing: intentional protocol violation.
            System.out.println("Starting MCP fixture...");
            System.out.flush();
        }

        try (BufferedReader input = new BufferedReader(
                new InputStreamReader(System.in, StandardCharsets.UTF_8))) {
            String line;
            while ((line = input.readLine()) != null) {
                JsonNode request = JSON.readTree(line);
                if (request == null || !request.isObject()) {
                    System.err.println("[fixture] invalid JSON-RPC object");
                    continue;
                }

                String method = request.path("method").asText("");
                JsonNode id = request.get("id");

                switch (method) {
                    case "initialize" -> {
                        if (id == null) break;
                        ObjectNode result = JSON.createObjectNode();
                        result.put("protocolVersion", VERSION);
                        result.putObject("capabilities")
                                .putObject("tools")
                                .put("listChanged", false);
                        result.putObject("serverInfo")
                                .put("name", "echo-stdio-fixture")
                                .put("version", "1.0.0");
                        reply(id, result);
                    }
                    case "notifications/initialized" -> {
                        // Notification: do NOT send a JSON-RPC response.
                    }
                    case "tools/list" -> {
                        if (id == null) break;
                        ObjectNode schema = JSON.createObjectNode();
                        schema.put("type", "object");
                        schema.putObject("properties")
                                .putObject("text").put("type", "string");
                        schema.putArray("required").add("text");

                        ObjectNode tool = JSON.createObjectNode();
                        tool.put("name", "echo_text");
                        tool.put("description", "Echo text back to test STDIO");
                        tool.set("inputSchema", schema);
                        ObjectNode result = JSON.createObjectNode();
                        result.putArray("tools").add(tool);
                        reply(id, result);
                    }
                    case "tools/call" -> {
                        if (id == null) break;
                        JsonNode params = request.path("params");
                        if (!"echo_text".equals(params.path("name").asText())) {
                            error(id, -32602, "Unknown tool");
                            break;
                        }
                        String text = params.path("arguments")
                                .path("text").asText("");
                        ObjectNode result = JSON.createObjectNode();
                        result.put("isError", false);
                        result.putArray("content")
                                .addObject()
                                .put("type", "text")
                                .put("text", text);
                        reply(id, result);
                    }
                    default -> {
                        // Ignore unknown notifications; requests receive an error.
                        if (id != null) {
                            error(id, -32601, "Method not found");
                        }
                    }
                }
            }
        }
        System.err.println("[fixture] stdin EOF; stopping");
    }

    private static void reply(JsonNode id, JsonNode result) throws Exception {
        ObjectNode response = JSON.createObjectNode();
        response.put("jsonrpc", "2.0");
        response.set("id", id);
        response.set("result", result);
        wire(response);
    }

    private static void error(JsonNode id, int code, String message)
            throws Exception {
        ObjectNode response = JSON.createObjectNode();
        response.put("jsonrpc", "2.0");
        response.set("id", id);
        response.putObject("error")
                .put("code", code)
                .put("message", message);
        wire(response);
    }

    private static void wire(ObjectNode jsonRpcMessage) throws Exception {
        byte[] bytes = JSON.writeValueAsBytes(jsonRpcMessage);
        System.out.write(bytes);         // JSON-RPC only, no logging.
        System.out.write('\n');          // Single message boundary.
        System.out.flush();              // Client should not wait forever on buffer.
    }
}
```

**Notes on the fixture:**

- Can be compiled with a test classpath containing Jackson Databind; adjust build setup to your project.
- The fixture implements only a *minimal happy path*. It does not validate full client capabilities, protocol version negotiation, sessions, JSON-RPC batches, payload size, or cancellation.
- For strict protocol compatibility tests, add version/handshake validation and use the real SDK Server in the next integration layer.
- `System.out` in `wire` writes only JSON-RPC bytes; all diagnostics go to `System.err`.
- The `--pollute-stdout` option **exists strictly for testing violation detection** and must never be enabled in normal operation.
- Messages are serialized by Jackson as single lines; `flush()` ensures the Client can read the response immediately.

## 7. Spawning Processes Properly with Java ProcessBuilder

A test running inside the same JVM cannot test real stdout/stderr. Use `ProcessBuilder` to launch a **child JVM**:

```java
String javaExecutable = java.nio.file.Path.of(
        System.getProperty("java.home"),
        "bin",
        System.getProperty("os.name").toLowerCase().contains("win")
                ? "java.exe" : "java"
).toString();

ProcessBuilder builder = new ProcessBuilder(
        javaExecutable,
        "-cp",
        System.getProperty("java.class.path"),
        EchoMcpStdioServer.class.getName()
);

builder.redirectErrorStream(false); // VERY important for STDIO.
Process process = builder.start();
```

**Significance:** `ProcessBuilder` takes each argument individually. It does not invoke a shell to interpret a command string, reducing quoting bugs and avoiding accidental shell profile execution.

### 7.1. Test Classpath Notes

`System.getProperty("java.class.path")` works in some runners/IDEs, whereas other build tools run JUnit via a classpath JAR, module path, or temporary manifest JAR. In real projects:

- Verify the forked JVM can see the fixture class and Jackson dependencies.
- You can package the fixture into a separate test JAR or use the classpath provided by the test framework.
- Do not modify the machine's system `PATH` just to make a test pass.
- Do not concatenate `java -cp ...` into a single string passed to `ProcessBuilder`.
- For JDK/module paths, configure `--module-path`/`--module` according to your actual build.

### 7.2. Three Streams of a `Process`

```java
process.getOutputStream();  // Host WRITES to Server's stdin.
process.getInputStream();   // Host READS Server's stdout.
process.getErrorStream();   // Host READS Server's stderr.
```

The API names feel slightly counter-intuitive because they are named from the **parent process's perspective**:

- `getOutputStream()` is the stream **Host writes to**; it becomes the child's `stdin`.
- `getInputStream()` is the stream **Host reads from**; it receives the child's `stdout`.
- `getErrorStream()` is the stream **Host reads from**; it receives the child's `stderr`.

### 7.3. Do Not Read Stdout and Stderr Sequentially

A process can deadlock if:

1. Host waits on `stdout.readLine()` for a response;
2. Child writes lots of stderr logs;
3. The OS stderr pipe fills up;
4. Child blocks while writing stderr and cannot send the JSON-RPC response;
5. Host keeps waiting on stdout.

**Solution:** Read stderr with an independent consumer (or redirect stderr to a bounded log file) while stdout is parsed as MCP. Never merge the two streams.

## 8. JUnit 5 Integration Test: Testing Protocol Without Calling an LLM

The test below demonstrates checking **a real process, three pipes, timeouts, and JSON-RPC**. This is a **contract test template** for the `EchoMcpStdioServer` fixture above; imports and build configuration should match your environment.

### 8.1. Handshake, List Tools, and Call Tool Test

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.Test;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.*;

import static org.junit.jupiter.api.Assertions.*;

class McpStdioWireIT {
    private final ObjectMapper json = new ObjectMapper();

    @Test
    void stdoutMustContainOnlyMcpMessages() throws Exception {
        String executable = Path.of(
                System.getProperty("java.home"), "bin",
                System.getProperty("os.name").toLowerCase().contains("win")
                        ? "java.exe" : "java").toString();

        ProcessBuilder builder = new ProcessBuilder(
                executable,
                "-cp", System.getProperty("java.class.path"),
                EchoMcpStdioServer.class.getName());
        builder.redirectErrorStream(false);

        Process child = builder.start();
        ExecutorService readers = Executors.newFixedThreadPool(2);

        BufferedWriter toServer = new BufferedWriter(
                new OutputStreamWriter(
                        child.getOutputStream(), StandardCharsets.UTF_8));
        BufferedReader fromServer = new BufferedReader(
                new InputStreamReader(
                        child.getInputStream(), StandardCharsets.UTF_8));
        BufferedReader diagnostic = new BufferedReader(
                new InputStreamReader(
                        child.getErrorStream(), StandardCharsets.UTF_8));

        try {

            // Prevent stderr pipe from filling and deadlocking the child process.
            Future<?> stderrDrain = readers.submit(() -> {
                try {
                    while (diagnostic.readLine() != null) {
                        // Tests can collect bounded stderr lines here.
                    }
                } catch (Exception ignored) {
                    // In real tests, capture filtered failure context.
                }
            });

            ObjectNode initialize = request(1, "initialize");
            ObjectNode params = initialize.putObject("params");
            params.put("protocolVersion", "2025-06-18");
            params.putObject("capabilities");
            params.putObject("clientInfo")
                    .put("name", "stdio-test")
                    .put("version", "1.0.0");

            send(toServer, initialize);
            JsonNode first = receive(readers, fromServer, Duration.ofSeconds(3));
            assertEquals("2.0", first.path("jsonrpc").asText());
            assertEquals(1, first.path("id").asInt());
            assertEquals("2025-06-18",
                    first.path("result").path("protocolVersion").asText());

            ObjectNode initialized = json.createObjectNode();
            initialized.put("jsonrpc", "2.0");
            initialized.put("method", "notifications/initialized");
            send(toServer, initialized);

            ObjectNode listRequest = request(2, "tools/list");
            listRequest.set("params", json.createObjectNode());
            send(toServer, listRequest);
            JsonNode listed = receive(
                    readers, fromServer, Duration.ofSeconds(3));
            assertEquals(2, listed.path("id").asInt());
            assertEquals("echo_text",
                    listed.path("result").path("tools").get(0)
                            .path("name").asText());

            ObjectNode call = request(3, "tools/call");
            call.putObject("params")
                    .put("name", "echo_text")
                    .putObject("arguments")
                    .put("text", "Hello MCP");
            send(toServer, call);

            JsonNode result = receive(
                    readers, fromServer, Duration.ofSeconds(3));
            assertEquals(3, result.path("id").asInt());
            assertFalse(result.path("result").path("isError").asBoolean(true));
            assertEquals("Hello MCP",
                    result.path("result").path("content").get(0)
                            .path("text").asText());

            // Up to here, all 3 stdout responses are verified as JSON-RPC.
            // Also test startup/shutdown and error requests (below).
        } finally {
            // Do not close a BufferedReader blocked on readLine()
            // before stopping the process: that can hang cleanup itself.
            try {
                toServer.close();       // Child sees stdin EOF if cooperative.
            } catch (Exception ignored) {
                // Process must still be released.
            }
            if (child.isAlive()) {
                if (!child.waitFor(2, TimeUnit.SECONDS)) {
                    child.destroy();
                    if (!child.waitFor(2, TimeUnit.SECONDS)) {
                        child.destroyForcibly();
                        child.waitFor(2, TimeUnit.SECONDS);
                    }
                }
            }
            try {
                fromServer.close();
            } catch (Exception ignored) {
            }
            try {
                diagnostic.close();
            } catch (Exception ignored) {
            }
            readers.shutdownNow();
        }
    }

    private ObjectNode request(int id, String method) {
        ObjectNode req = json.createObjectNode();
        req.put("jsonrpc", "2.0");
        req.put("id", id);
        req.put("method", method);
        return req;
    }

    private void send(BufferedWriter out, JsonNode message)
            throws Exception {
        out.write(json.writeValueAsString(message));
        out.write('\n');
        out.flush();
    }

    private JsonNode receive(ExecutorService pool, BufferedReader in,
                             Duration timeout) throws Exception {
        Future<String> line = pool.submit(in::readLine);
        String raw = line.get(timeout.toMillis(), TimeUnit.MILLISECONDS);
        assertNotNull(raw, "Server closed stdout before response");
        JsonNode data = json.readTree(raw);
        assertTrue(data != null && data.isObject(),
                "stdout must be one JSON-RPC object per line");
        assertEquals("2.0", data.path("jsonrpc").asText());
        assertTrue(data.has("id") || data.has("method"),
                "No valid JSON-RPC response/notification fields");
        return data;
    }
}
```

**Execution notes:**

- The test wraps `receive` with `Future.get(timeout)` so it never hangs forever waiting on stdout.
- On timeout, you must **close/destroy the process before closing the reader** to unblock any `readLine` call; `future.cancel(true)` does not necessarily interrupt pipe I/O.
- The stderr consumer runs concurrently. Production/strict tests should **keep a bounded ring buffer** to print on test failure rather than discarding all diagnostics.
- `receive` in the sample is for **sequential** flows. If the Server interleaves notifications or concurrency is enabled, you need **a single stdout reader** pushing parsed messages into a dispatcher keyed by `id` and `method`.
- When tools return Vietnamese/UTF-8 text, tests verify UTF-8 is transmitted and decoded properly.
- The example does not execute tasks or write files during this documentation step; the code is presented for learners to apply in a hands-on project. A class suffixed with `IT` may require test runner/Failsafe configuration to run in CI.

### 8.2. Why Build the Request Before Sending?

When adding `params` to a request, chaining `ObjectNode.set` directly into `send` can reduce readability or accidentally pass the return value of `set`. Tests should separate object creation, parameter attachment, and sending:

```java
ObjectNode listRequest = request(2, "tools/list");
listRequest.set("params", json.createObjectNode());
send(toServer, listRequest);
```

This style is preferred in real source code over chaining `request(...).set(...)`; keeping tests simple makes it easier to tell whether a failure is in the fixture/transport or just Java syntax.

## 9. Designing a Tighter Stdout/Stderr Control Harness

For larger integration suites, create a `StdioProcessHarness` class wrapping the lifecycle:

```text
StdioProcessHarness
  spawn(command, args, env, cwd)
  sendJsonRpc(message)
  awaitJsonRpcResponse(requestId, deadline)
  awaitNotification(method, deadline)
  recordStderrBounded(maxBytes)
  assertNoNonProtocolStdout()
  closeStdinGracefully()
  waitForExit(timeout)
  destroyIfStillAlive()
```

This is a **project-authored test interface/model**, not an MCP SDK API.

### 9.1. Only One Consumer May Read Stdout

If two threads simultaneously call `process.getInputStream().read` or share a `BufferedReader` on stdout, they can split bytes and cause non-reproducible bugs. A sound architecture:

```mermaid
flowchart LR
    P["Process stdout"] --> R["Single reader thread"]
    R --> J{"JSON-RPC parser + frame validation"}
    J -->|"response id"| D["Response dispatcher by id"]
    J -->|"notification method"| N["Notification queue"]
    J -->|"non-JSON / malformed"| F["Fail contract test"]
    D --> T["Test waiting by request ID"]
    N --> T
```

**Never silently skip invalid stdout lines** to look for "the next valid response". If a banner appears, the test must **fail immediately** with sufficient diagnostics. Skipping initial lines accidentally builds a "tolerant" Client that masks Server violations.

### 9.2. Parse JSON-RPC Instead of Only Checking `startsWith("{")`

This line looks like JSON, yet is not a valid response:

```text
{"timestamp":"2026-11-28T10:00:00Z","level":"INFO","message":"Ready"}
```

It is a **JSON log**, not an MCP message. A parser must verify:

- `jsonrpc == "2.0"`.
- Has `id` for responses, or `method` for requests/notifications.
- A response does not contain both `result` and `error`.
- `id` matches a pending request on the connection.
- `result` matches the expected shape for the method (`initialize`, `tools/list`, `tools/call`).
- No stray bytes/characters outside valid framing.

Never allow JSON logs on stdout just because they parse as JSON. **Valid JSON syntax does not mean valid JSON-RPC.**

### 9.3. Limit Message Sizes

`BufferedReader.readLine()` is simple to follow, yet it could allocate a huge line before the test can stop it. A resilient harness needs:

- **Max bytes per message** while reading from `InputStream`.
- Read/idle timeouts.
- A cap on pending queued messages.
- A bounded stderr ring buffer size.
- A cap on total test duration.
- Cleanup even when a message is invalid.

Do not check length only **after parsing the entire JSON**, because the process may have already exhausted Host memory.

## 10. Negative Test: Intentionally Printing a Banner to Stdout

The `EchoMcpStdioServer` fixture has a mode:

```text
--pollute-stdout
```

In that mode, the first line of stdout is:

```text
Starting MCP fixture...
```

A proper contract test must **fail**, not skip the banner and accept the subsequent JSON-RPC message.

### 10.1. Test Specification

```text
Given: Child process started with --pollute-stdout
And  : It writes "Starting MCP fixture..." to stdout
When : Client sends initialize and awaits first JSON-RPC message
Then : STDIO contract validation must reject the non-JSON frame
And  : Diagnostic must identify stdout pollution
And  : Process is terminated/cleaned up
```

Different MCP SDKs may report `JsonParseException`, `Invalid JSON-RPC message`, handshake timeout, or transport closed depending on parser behavior. **Do not assert an exact exception message** unless guaranteed by the SDK; assert a transport/protocol error type and verify no tool execution succeeded.

### 10.2. Verification Pseudocode

```java
// PSEUDOCODE: harness is an application-defined test class.
try (var harness = StdioProcessHarness.start(
        "java", "-cp", testClasspath,
        "EchoMcpStdioServer", "--pollute-stdout")) {

    harness.sendInitialize();

    assertThrows(InvalidStdioFrameException.class,
            () -> harness.awaitAnyJsonRpcMessage(Duration.ofSeconds(2)));

    assertTrue(harness.diagnostics().contains("stdout"));
}
```

`InvalidStdioFrameException` and `StdioProcessHarness` are **illustrative application types**, not mandatory Spring AI classes.

### 10.3. Control Test: Stderr Noise Remains Valid

```text
Given: Child emits 100 diagnostic lines to stderr
And  : stdout still contains only JSON-RPC
When : Client sends initialize + tools/list + tools/call
Then : All MCP requests succeed
And  : stderr is consumed independently
And  : No stderr bytes are injected into stdout
```

This is an important test because many developers "fix stdout noise" by removing all logging. In practice, logs are still needed; the goal is **using the right channel** and not filling the pipe.

## 11. Testing a Real Spring Boot MCP Server

The pure Java fixture verifies the wire. The next step is running a **real Spring Boot MCP Server** as a child process, without calling service beans directly.

### 11.1. Process Prerequisites

Verify:

1. The built artifact exists and has the right entry point.
2. It runs under the right `java`/JDK, `workingDirectory`, and test profile.
3. STDIO transport is enabled without accidentally opening an unintended HTTP MCP endpoint.
4. Banners/loggers do not write to stdout.
5. The Server does not prompt for interactive terminal input.
6. The Server can read and reply with JSON-RPC over pipes immediately after startup.
7. When the Parent closes stdin/connection, the Server cleans up and exits per policy.

### 11.2. Launch Config Example

```yaml
# application-integration-test.yml on the Host side:
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          connections:
            catalog-test:
              command: java
              args:
                - "-jar"
                - "/opt/mcp-test/catalog-mcp-server.jar"
              env:
                SPRING_PROFILES_ACTIVE: "test,stdio"
```

**Note:** `env` only passes environment variables into the process. How the Spring AI starter manages stderr, lifecycle, and timeouts must be checked against your current version. Do not assume a property like `spring.ai.mcp.client.stdio.stdout-clean=true` exists unless documented.

### 11.3. Spring Boot Logs Must Go to Stderr

A valid startup log:

```text
stderr: INFO Started CatalogMcpApplication in 2.6 seconds
stdout: {"jsonrpc":"2.0","id":1,"result":{...}}
```

A violating startup log:

```text
stdout: INFO Started CatalogMcpApplication in 2.6 seconds
stdout: {"jsonrpc":"2.0","id":1,"result":{...}}
```

Tests must catch the violation. Disabling the Spring Boot banner **may not be enough** if loggers or transitive libraries still write to `System.out`.

### 11.4. Testing the Tool Contract via SDK, Not Just Text

When using a real MCP SDK Client, tests should verify:

- `initialize` completes with compatible protocol version/capabilities.
- Server advertises the expected `tools` capability.
- `tools/list` returns tool metadata with accurate names, `inputSchema`, and descriptions.
- `tools/call` returns `CallToolResult` with `content`/`isError` per API version.
- Non-existent tools return a clear error instead of crashing the process.
- When the Host closes the connection, no unexpected processes/pipes remain active.

If the Spring AI Host attaches `ToolCallbackProvider`, also test that the provider sees the right tools with no duplicate callbacks or sensitive tools outside the allowlist.

## 12. Testing Initialize Ordering and Readiness

An MCP Server must not assume that spawning the process or printing `Ready` to stderr means the Client has finished the handshake.

### 12.1. Steps to Verify

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as STDIO Server
    C->>S: spawn child process
    C->>S: initialize (id=1)
    S-->>C: result(protocolVersion, capabilities, serverInfo)
    C->>S: notifications/initialized
    C->>S: tools/list (id=2)
    S-->>C: tools metadata (id=2)
    C->>S: tools/call (id=3)
    S-->>C: tool result (id=3)
```

The goal is a valid lifecycle. Do not issue `tools/call` prematurely and mistake incomplete initialization for a tool bug.

### 12.2. Slow Startup

A fixture can add a `--startup-delay-ms=...` mode (only if implemented in the fixture) to simulate:

- Startup faster than timeout → handshake succeeds.
- Startup exceeding timeout → Host reports not ready and cleans up.
- Process hangs indefinitely before initialize → Host does not wait forever.

**Recommendation:** Use **bounded deadlines** for startup, initialize, and tool calls. Do not put `Thread.sleep(5000)` and hope every CI runner boots within 5 seconds; measure readiness via protocol responses or controlled readiness events.

### 12.3. Version Negotiation

If Client and Server disagree on protocol version, the test must report a **compatibility/handshake failure**. Do not confuse this with stdout pollution.

```text
clean stdout + initialize version mismatch
    ≠
stdout containing invalid log lines
```

A system might have clean stdout yet still be protocol-incompatible. Thus, test **transport validity** and **protocol capability negotiation** independently.

## 13. Process Exit, EOF, Exit Codes, and Signals

A STDIO child process may:

1. Exit before receiving initialize.
2. Exit while sending a response.
3. Exit due to an exception inside `tools/call`.
4. Be terminated by the Host on timeout.
5. Exit normally on stdin EOF or lifecycle close.

### 13.1. Interpreting EOF Properly

`BufferedReader.readLine()` returns `null` when stdout ends (EOF). Distinguish between:

- EOF after a valid connection close.
- EOF before a pending response arrives.
- EOF mid-JSON line (truncated message).
- EOF because the process crashed.

When a request is still pending and stdout reaches EOF, that is not `CallToolResult.isError=false`—it is a **transport/connection failure**.

### 13.2. Exit Codes Should Be Recorded, Though Not Sufficient Alone

`exitCode=0` can indicate clean shutdown, or an accidental early exit without sending an MCP response. Conversely, a non-zero exit code can follow an exception or signal. Tests should record:

```text
command/args (secrets redacted)
workingDirectory
processId (if supported by API)
exitCode or timeout
stdout protocol errors
stderr tail (bounded)
pending MCP request IDs
cleanup result
```

Never log credentials in args/env. `ProcessBuilder.environment()` may contain secrets; logging the entire environment map is risky.

## 14. Shutdown and Cleanup: No Orphan Child Processes

A test can "pass functionally" while leaving JVM/Node processes running after the test ends. This leaks resources on developer laptops and CI runners.

### 14.1. Bounded Cleanup Flow

```mermaid
flowchart TD
    T["Test completes or fails"] --> C["Close stdin writer / SDK close"]
    C --> W{"Child exits within timeout?"}
    W -->|"Yes"| R["Wait/reap process + check outcome"]
    W -->|"No"| D["destroy() / graceful terminate"]
    D --> W2{"Exits within timeout?"}
    W2 -->|"Yes"| R
    W2 -->|"No"| K["destroyForcibly() + wait"]
    K --> R
    R --> F["Shut down reader tasks, pipes,<br/>temp resources, registry"]
```

In the test harness, always use `try/finally` so cleanup runs even when `assertEquals` fails or `Future.get` times out.

### 14.2. `Process` Cleanup Example

```java
static void stopChild(Process child) throws InterruptedException {
    if (!child.isAlive()) {
        return;
    }
    child.destroy();
    if (!child.waitFor(2, java.util.concurrent.TimeUnit.SECONDS)) {
        child.destroyForcibly();
        if (!child.waitFor(2, java.util.concurrent.TimeUnit.SECONDS)) {
            throw new IllegalStateException("Child process did not exit");
        }
    }
}
```

**Limitations:**

- `destroy()`/`destroyForcibly()` behave differently across OSes and do not automatically kill sub-processes spawned by the Server.
- If the Server spawns its own child processes, you need safe **process tree** management or job/container lifecycle isolation.
- Never kill all `java.exe` processes on a machine by generic process name.
- For shared singleton Client/Server connections in real applications, never kill the shared connection just because one user cancelled one call; handle per-request cancellation separately.

### 14.3. Final State Assertions

After closing:

```text
assert child.isAlive() == false
assert stderr drain has terminated / been cleaned
assert stdout reader is no longer blocked
assert no test-owned temp output remains
assert MCP client lifecycle reports closed/terminated as supported
```

If using `ProcessHandle.descendants()` to inspect descendants, keep in mind children may reparent or handles may become unavailable; CI/container environments may behave differently from local OSes.

## 15. "Right Path, Yet Process Fails to Spawn" Errors

Not every initialize failure is caused by stdout.

| Symptom | Common Cause | How to Distinguish |
| --- | --- | --- |
| `Cannot run program "java"` | `java` missing from PATH; JDK missing. | Process never starts; no stdout. |
| `Unable to access jarfile` | Wrong path/different cwd. | stderr has JVM error; process exits early. |
| `UnsupportedClassVersionError` | Runtime JDK too old. | stderr stack trace; stdout likely empty. |
| `ClassNotFoundException` in fixture | Forked test classpath missing class/dependency. | stderr shows class loading failure. |
| Process runs, no response | Not reading stdin, stdout not flushed, handshake stuck. | Inspect pipes, version, reader thread. |
| `JsonParseException` right on initialize | Banner/logs/invalid bytes on stdout. | Inspect **only** first stdout line + stderr separately. |
| Version mismatch | Client/Server support different versions. | stdout is valid JSON-RPC, version response incompatible. |
| Empty `tools/list` | Tool not registered or capability not advertised. | Initialize succeeded; check Server tool registry. |
| Tool returns `isError=true` | Business execution error. | Transport may be completely healthy. |

**Diagnostic rule:** Before tweaking protocol settings, verify the process **actually spawned**; before debugging business handlers, verify **stdout contains valid JSON-RPC** and initialize completed.

## 16. Classifying Errors by Layer

The question "Why didn't the tool run?" must be classified:

```mermaid
flowchart TD
    A["Tool call failed"] --> B{"Did process spawn?"}
    B -->|"No"| P["Command/path/permission/JDK"]
    B -->|"Yes"| C{"Is stdout MCP JSON-RPC?"}
    C -->|"No"| N["Banner/log/noise/encoding/framing"]
    C -->|"Yes"| D{"Did initialize succeed?"}
    D -->|"No"| V["Version/capability/handshake"]
    D -->|"Yes"| E{"Is tool in tools/list?"}
    E -->|"No"| R["Server tool registration/catalog"]
    E -->|"Yes"| F{"Did tools/call respond?"}
    F -->|"No"| T["Timeout/transport/exit/EOF"]
    F -->|"Yes, isError"| X["Tool/business error"]
    F -->|"Yes, success"| S["PASS; verify semantics/output"]
```

### 16.1. Three Error Categories That Must Not Be Merged

**Transport error:** Process died, pipe closed, malformed stdout, framing error, read timeout.

**Protocol error:** Invalid JSON-RPC method, mismatched response ID, incompatible capabilities/handshake.

**Tool execution error:** `tools/call` returns `isError:true` per tool semantics, or backend throws an exception translated by an adapter into an error response.

Do not report "network error" when the STDIO Server prints a banner; likewise, do not report "Server has no tools" if `initialize` has not even completed.

## 17. Testing Spring AI Tool Discovery and Callbacks

After the wire fixture passes, test the Spring AI layer:

1. Spring Boot Host loads `stdio.connections` properly.
2. The MCP Client initializer runs and establishes a connection to the child process.
3. The Server advertises `echo_text` in `tools/list`.
4. Spring AI's provider/adapter produces the matching `ToolCallback`, if automatically supported by your version/starter.
5. The Host filters via an allowlist/use-case policy before passing callbacks to `ChatClient`.
6. Invoke the callback **directly** with valid input to prove the tool executes over STDIO.
7. Only afterwards test `ChatClient` with a tool-calling model (when needed).

### 17.1. Provider Verification Pattern

```java
// Host-side pattern example. Adjust classes and injection per Spring AI version.
ToolCallback[] callbacks = mcpToolCallbackProvider.getToolCallbacks();

List<String> toolNames = Arrays.stream(callbacks)
        .map(callback -> callback.getToolDefinition().name())
        .toList();

assertTrue(toolNames.contains("echo_text"));
assertEquals(1L, toolNames.stream()
        .filter("echo_text"::equals)
        .count());
```

This snippet only proves the callback exists in the provider. To prove **STDIO invocation** succeeds, invoke the callback and cross-check the output/Server trace rather than only inspecting metadata.

### 17.2. When Multiple MCP Servers Exist

If the same Host connects to:

```text
inventory-local -> inventory_get_stock
policy-local    -> policy_search_documents
echo-fixture    -> echo_text
```

Tests must verify **which connection** supplies which tool to avoid callback name collisions. One dead Server should not necessarily kill every other Server; Host policy determines whether startup fails fast or runs degraded.

**Never treat a self-reported `serverInfo.name` as proof of permission/trusted origin.** Mapping must rely on connection configuration and governed process/endpoint identity.

## 18. Failure Injection: Controlled Ways to Break the Server

A strong test suite actively injects faults instead of waiting for them in production.

### 18.1. Suggested Fixture Modes

| Mode (extend fixture with) | Behavior | What It Tests |
| --- | --- | --- |
| `--pollute-stdout` | Prints plain-text banner to stdout. | Must detect protocol violation. |
| `--log-to-stderr` | Prints multi-line diagnostics to stderr. | MCP still works without deadlock. |
| `--exit-before-init` | Process exits right after spawn. | Client reports EOF/exit and cleans up. |
| `--no-flush` | Writes response without flushing. | Deadline catches hang without waiting forever. |
| `--malformed-json` | Returns JSON missing a closing brace. | Parser rejects and reports transport/protocol error. |
| `--wrong-id` | Response uses a different ID from request. | Dispatcher detects ID mismatch. |
| `--wrong-version` | Initialize returns an unsupported version. | Clear compatibility failure. |
| `--slow-init` | Delays initialize. | Startup timeout and cleanup. |
| `--crash-on-tool` | Server exits inside `tools/call`. | Pending request fails clearly without hanging. |
| `--partial-output` | Sends half a JSON line then closes pipe. | Never parsed as success; truncation detected. |
| `--stderr-flood` | Writes heavy stderr volume. | Async drain prevents deadlock. |
| `--oversized-message` | Response exceeds max bytes. | Bounded reader rejects safely. |
| `--bad-encoding` | Sends invalid UTF-8 bytes. | Decoder/transport rejects or handles per policy. |

**Note:** Only `--pollute-stdout` is implemented in the fixture sample in Section 6. The other flags are **extension ideas for learners to implement** and are not built into the shown class.

### 18.2. Negative Tests Must Not Hang the Entire Test Suite

A test intentionally creating an unflushed or hung process must enforce:

- Timeouts on wait operations.
- Overall test timeout at the JUnit/framework level.
- `finally` cleanup with kill escalation.
- Bounded concurrent processes/connections.
- Bounded diagnostic buffers.
- Never running child processes as admin/root unnecessarily.

JUnit `@Timeout` is an **extra safety net**, not a substitute for process cleanup. If a test method times out while the child lives on, CI still leaks resources.

## 19. Avoiding Flaky Tests on CI and Windows

STDIO integration tests easily become flaky due to slow JVM startup, I/O buffering, antivirus scanning, container CPU throttling, or encoding differences.

### 19.1. Do Not Use Fixed Sleeps for Readiness

Anti-example:

```java
Process child = builder.start();
Thread.sleep(2000);
assertTrue(child.isAlive());
```

A live process does not prove it is ready to serve MCP. On slow CI, 2 seconds may be too short; on fast machines, the test wastes time.

Instead, wait for a **valid `initialize` response** with a deadline. On timeout, diagnose stdout and stderr separately.

### 19.2. Use Bounded, Non-Fragile Timeouts

Illustrative timeouts:

```text
Process spawn + initialize: 5-15 s (runner-dependent)
tools/list:                 3-5 s
tool echo_text:             3-5 s
Graceful shutdown:          2-5 s
Force kill fallback:        2 s
```

These numbers are **illustrative starting points**, not standards. Choose based on real SLAs, CI hardware, JVM cold start, and network/backend reliability. Never raise timeouts indefinitely to "fix" stdout pollution.

### 19.3. Watch Out for Line Endings

Some environments emit `\r\n`; if the protocol parser uses `readLine()` properly, line terminators are usually stripped. However, never append blank lines to stdout and never emit pretty-printed JSON spanning multiple physical lines.

When testing raw bytes directly, confirm **each JSON-RPC message ends with a single framing newline** expected by your SDK, with no BOM or stray control characters.

### 19.4. Working Directory and Paths

If the fixture reads relative config/test files, the process working directory may differ from the IDE's current working directory. Set `builder.directory(...)` explicitly when needed; avoid blindly relying on `user.dir`.

On Windows, a path with spaces:

```text
C:\Program Files\Java\jdk-21\bin\java.exe
```

remains **a single executable argument** to `ProcessBuilder`; do not manually wrap the path string in quotes as you would in a shell.

## 20. Security When Running MCP Child Processes in Tests

A STDIO process inherits the OS privileges of the account running the Host/tests. Do not assume that "just a test" cannot read files or call real APIs.

### 20.1. Fixture Execution Policy

- Run under a low-privilege account without mounting production secrets.
- Use only mock credentials/endpoints; isolate in an integration-test profile.
- Never accept `command`/`args` from model text or untrusted inputs.
- Avoid running `npm install`/builds/dependency resolution as part of MCP Server startup unless required.
- Bound stdout/stderr, CPU, RAM, execution time, and process count.
- Never use `inheritIO()`, as stdout/stderr can mix with the terminal and lose independent verifiability.
- Never log the full process environment.

### 20.2. Tests Must Not Trigger Real Side Effects

For an echo-only MCP Server, this is trivial. When moving to a business Server:

1. Use a test backend with fixed data.
2. Disable or mock sensitive write tools.
3. Enforce a tool allowlist for `ChatClient`.
4. When testing side-effecting tools, use idempotency, test transactions, or proper business-semantics cleanup.
5. Never retry a write `tools/call` solely because the child process disconnected—the request may already have been processed before the pipe closed.

### 20.3. Stderr Logs Can Still Be Sensitive

`stderr` is allowed for logging, which **does not mean it may log access tokens, environment secrets, or PII**. A test harness capturing stderr needs redaction and size bounds before publishing to CI reports.

## 21. Testing Request Aborts and Cancellation Over STDIO

In MCP versions supporting cancellation, the Client may send `notifications/cancelled` for an in-flight request, referencing the exact `requestId` on that connection.

```json
{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":9,"reason":"Test requested cancellation"}}
```

**This is a notification with no dedicated response.** The Server may already have finished processing before receiving it or may lack a cancellation mechanism. A thorough test must distinguish:

- Whether the **notification was sent** over the pipe.
- Whether the Server **received** and acknowledged the cancel request.
- Whether the backend actually **stopped**.
- Whether resources were **released**.
- For write tools, whether final business state was **reconciled**.

### 21.1. Cancellation Does Not Mean Killing the Entire Process

If the process serves two tool calls concurrently, cancelling request A **must not** kill the Server and break request B. Killing the process is a connection/process-level escalation only after assessing ownership and impact.

### 21.2. Timeout Does Not Prove Absence of Side Effects

A Server might finish saving an order while the Client fails to read the response because the child crashes. Tests must record `UNKNOWN` for unverified outcomes and never blindly retry write operations. Backends need idempotency keys or job status endpoints.

## 22. STDIO Failure Scenario Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| T01 | Fixture process spawned with valid command. | Process starts, handshake succeeds. |
| T02 | Valid `initialize`. | Response has matching `id`, `protocolVersion`, capabilities. |
| T03 | `notifications/initialized` sent. | Server emits no response to the notification. |
| T04 | `tools/list` after initialize. | Returns valid tool list and schemas. |
| T05 | `tools/call echo_text` with Vietnamese UTF-8. | Returns exact content, `isError:false`. |
| T06 | Server logs to stderr during startup. | Client still reads valid MCP stdout. |
| T07 | Server prints plain-text banner to stdout. | Test fails immediately due to protocol violation. |
| T08 | Server prints a JSON log line to stdout. | Test fails due to missing JSON-RPC fields. |
| T09 | `redirectErrorStream(true)` enabled. | Test catches stderr logs polluting protocol; set back to false. |
| T10 | Server emits multi-line pretty JSON. | Framing/parser test catches it. |
| T11 | Message contains escaped `\n` inside JSON string. | Remains a single valid frame, decoded properly. |
| T12 | Server returns response with mismatched `id`. | Dispatcher rejects/logs mismatch. |
| T13 | Server emits valid notification between responses. | Dispatcher classifies it rather than treating it as noise. |
| T14 | Process exits before initialize. | Reports exit/EOF clearly, cleans up. |
| T15 | Process exits mid-`tools/call` response. | Never assumes tool success; does not hang. |
| T16 | Server fails to flush stdout. | Bounded timeout, child cleanup. |
| T17 | Server sends truncated JSON. | Parser rejects, never treats as partial success. |
| T18 | Server emits huge output. | Byte limit and bounded buffer trigger. |
| T19 | Stderr writes more than pipe capacity. | Async stderr drain prevents deadlock. |
| T20 | Stderr contains stack trace with PII/secrets. | Redaction/logging policy applies. |
| T21 | Java command does not exist. | Spawn error distinguished from MCP handshake. |
| T22 | Wrong JAR path or working directory. | Captures process stderr/exit code; does not blame tool. |
| T23 | Runtime JDK incompatible with bytecode. | Captures startup/class version error. |
| T24 | Test classpath missing Jackson. | Process exits; diagnoses dependency loading. |
| T25 | Spring Boot banner enabled. | Test catches banner on stdout; does not assume auto-fix. |
| T26 | One request cancelled while another continues. | Does not needlessly kill shared process. |
| T27 | Cancel notification arrives after response. | Server/Client handles safely without altering verified result. |
| T28 | Write tool times out/crashes after backend commit. | Outcome UNKNOWN/reconcile; no blind retry. |
| T29 | Host shutdown. | STDIO child closed per lifecycle, no orphans. |
| T30 | Force kill fallback. | Bounded deadline; never kills all Java processes on machine. |
| T31 | Two MCP Servers share a tool name. | Host handles collision without misrouting. |
| T32 | Server does not advertise tools capability. | Host does not assume `tools/list` is supported. |
| T33 | Model skips calling tool despite right answer. | E2E test does not count that as proof MCP works. |
| T34 | Concurrent requests on one STDIO connection. | Dispatcher matches `id`; single stdout consumer. |
| T35 | JSON `error` for unknown method. | Test classifies protocol error at the right layer. |
| T36 | `CallToolResult.isError=true`. | Test distinguishes business/tool error from framing. |
| T37 | Client receives JSON with BOM/invalid encoding. | Decoder/contract test detects per policy. |
| T38 | Launch script prints `echo Starting` before Java. | Test rejects; move log to stderr. |
| T39 | Process launched via shell profile. | Verify profile prints nothing to stdout; prefer direct executable. |
| T40 | CI runs multiple integration tests in parallel. | Child processes have isolated lifecycles; no cwd/temp path collisions. |

## 23. Hands-On Exercise: Testing Clean vs. Polluted Server Processes

**Context:** Build a test suite inside an existing Spring AI MCP project. Use the `EchoMcpStdioServer` fixture for one test connection and a real Spring Boot MCP Server for another. Do not call real model APIs during the STDIO verification portion.

### 23.1. Execution Steps

**Step 1 — Select transport:** Configure the Spring AI Host for STDIO connections without HTTP/SSE. Specify executable, args, and test profile explicitly.

**Step 2 — Separate channels:** Use `ProcessBuilder.redirectErrorStream(false)` or equivalent configuration. Read stdout via a JSON-RPC parser and stderr via a separate consumer.

**Step 3 — Launch fixture:** Spawn the Java process with a classpath containing the fixture and Jackson. Set an initialize deadline and ensure nothing is printed to stdout before the response.

**Step 4 — Handshake:** Send `initialize` with test-supported version/capabilities. Check the response and send `notifications/initialized`.

**Step 5 — Discover tools:** Send `tools/list`, verify only `echo_text` appears with the right input schema.

**Step 6 — Execute tool:** Send `tools/call` with `"Hello MCP"`, comparing response text, `id`, `isError`, and encoding.

**Step 7 — Inject noise:** Launch the same fixture with `--pollute-stdout`. The test **must fail** because `Starting...` is not JSON-RPC.

**Step 8 — Valid logging:** Enable heavy stderr logging and prove the transport still works and the stderr reader prevents child hangs.

**Step 9 — Real Spring Boot Server:** Configure banner off and stderr logger. Run as a child process and test initialize/tools/list/tools/call. Do not rely merely on reading "Started application" in logs.

**Step 10 — Fault testing:** Make the Server exit before responding, crash mid-tool-call, skip flushing, and emit malformed JSON; every test must have bounded timeouts, diagnostics, and cleanup.

**Step 11 — Spring AI integration:** Once the wire passes, use the MCP Client starter/SDK to discover `ToolCallbackProvider` and invoke callbacks directly, verifying outputs from the process.

**Step 12 — E2E if needed:** Attach approved callbacks to `ChatClient` with a tool-calling model; observe **actual MCP calls**, not just the final answer.

**Step 13 — Cleanup:** Close stdin, wait for process exit, and escalate to `destroy()` then `destroyForcibly()` if needed. Ensure all stdout/stderr reader tasks terminate.

**Step 14 — CI portability:** Run the suite on target OS/JDKs without relying on fixed sleeps or local machine paths.

### 23.2. Acceptance Criteria

| Criterion | Evidence of Completion |
| --- | --- |
| Spawns real process | JUnit launches child JVM via `ProcessBuilder` or SDK. |
| Clean stdout | Every line is valid MCP JSON-RPC, no banners/logs. |
| Separate stderr | Logs can appear while Client still completes handshake/tool calls. |
| MCP initialization | `initialize` + `notifications/initialized` follow lifecycle. |
| Tool contract | `tools/list` and `tools/call` have valid schemas/responses. |
| Negative tests | Covers noise, malformed JSON, exit, timeout, EOF. |
| No deadlock | stdout/stderr drained with bounded queues/bytes. |
| Cleanup | Child process, pipes, futures, and temp resources cleaned up. |
| Portability | No OS-specific hardcoded commands/cwd. |
| Spring AI | Provider/ChatClient integration evaluated only after wire passes. |

## 24. Self-Check Questions

**1. Why can `System.out.println("Server ready")` break the MCP Client?**

Because STDIO uses stdout as the JSON-RPC protocol channel. Plain text lines are not MCP messages and break parsing/handshake.

**2. If the Server still needs to log, where should it write?**

Write to **stderr** or a separate logging sink that never mixes into stdout. Still redact secrets/PII and bound log volume.

**3. Does `redirectErrorStream(true)` help avoid deadlocks from a full stderr pipe?**

It merges the two streams so only one consumer is needed, but for MCP STDIO that **corrupts the protocol channel** whenever stderr contains logs. Read stderr separately instead of merging.

**4. Does MCP STDIO use `Content-Length` headers like some other JSON-RPC protocols?**

Not under the MCP STDIO framing described in this lesson. Each message is a single JSON-RPC line separated by a newline.

**5. Why run a separate process in integration tests?**

To actually test command/args, working directory, environment, stdin/stdout/stderr pipes, buffering, exit codes, and lifecycle cleanup—none of which unit tests calling Java methods directly exercise.

**6. Does `process.isAlive()` returning true prove initialization is complete?**

No. You must receive a valid `initialize` response, verify version/capabilities, and proceed with discovery.

**7. Is a JSON log line `{"level":"INFO"}` on stdout valid?**

No. It is syntactically valid JSON, **not a JSON-RPC 2.0/MCP message**.

**8. Why should two threads never read stdout concurrently?**

Because bytes/lines can get interleaved or split, corrupting or losing responses. Use a single reader and a dispatcher keyed by `id`/`method`.

**9. If JUnit times out, is the child process guaranteed to be killed?**

No. Tests must use `finally`/resource ownership to close stdin/streams, wait for exit, and terminate within deadlines.

**10. Should a UTF-8 response with a newline in its text be split into two messages?**

No, provided the serializer escapes newlines as `\n` inside the JSON string. Physical newlines only separate JSON-RPC messages.

**11. If the Server exits with code 0 before returning `tools/list`, can the test pass?**

No. The required response was never received; this is an EOF/transport failure despite exit code 0.

**12. If `tools/list` succeeds but `tools/call` has `isError=true`, is stdout noise always the cause?**

No. Tool execution errors belong to a different layer; the transport may be completely healthy.

**13. What if the response to request 2 arrives before the response to request 1?**

In systems supporting concurrency, the dispatcher must match responses by **`id`**, not solely by line position.

**14. Does querying a real model and getting the right answer prove STDIO is clean?**

No. The model may answer without calling a tool or rely on context. You need wire contract tests and observation of real MCP calls.

**15. When an MCP request is cancelled, should the shared Server process be killed?**

Not by default. Cancel the specific request via the protocol mechanism when supported; process termination is an escalation after evaluating impact on other requests.

**16. Why must stderr be read concurrently with stdout?**

Because the stderr pipe can fill up and block the Server, leaving the Host waiting on stdout forever even if the protocol code has no bugs.

**17. If the Spring Boot banner is disabled, is stdout guaranteed to be clean?**

No. Loggers, libraries, launcher scripts, exceptions, or shutdown hooks can still print to stdout. You must measure/verify the **entire channel**.

**18. When a test receives a JSON-RPC notification between responses, is stdout polluted?**

No. A valid JSON-RPC notification is a protocol message; tests should classify it instead of assuming every line without `id` is an error.

---

**Remember:** Testing MCP STDIO with Spring AI requires testing **a real child process and all three pipes**. `stdin` carries JSON-RPC from the Client; `stdout` contains **only valid JSON-RPC messages, one UTF-8 line per message**; `stderr` is for logs/diagnostics. Progress from **spawn → initialize → tools/list → tools/call → failure injection → cleanup**, using a single stdout reader/dispatcher, a separate stderr drain, bounded timeouts, and explicit process lifecycle ownership. If the Server prints banners/logs to stdout, fix the log source—**never skip invalid lines, never merge stderr into stdout, and never mask bugs by switching transports**. Only after the wire contract passes can you conclude `ToolCallbackProvider`/`ChatClient` integration works reliably.
