# Connecting to STDIO processes via direct configuration or JSON

> **Lesson objective:** Create and control an MCP Client connection to an **MCP Server running as a child process over STDIO**, using two approaches: declaring `command`/`args` directly in Spring AI configuration or loading a server list from a **JSON file**. Learners understand who spawns the process, how the two-way pipes work, how the Client performs `initialize`/`tools/list`, and how to test errors when commands, paths, environment, Java version, or process lifecycle are misconfigured.

**Context:** This lesson belongs to the chapter **Building an MCP Client and Managing Its Lifecycle** in the **SPRING_AI_MCP** module. In this module, Spring AI integrates the Model Context Protocol (MCP) so AI applications can access **tools, resources, and prompts** through a unified contract; connect with `ChatClient`; choose between STDIO and HTTP; and enforce permissions as well as handle tool invocation errors. This lesson focuses specifically on **configuration and operation on the MCP Client side using STDIO**. The server can be written in Spring AI or another technology, as long as it follows the MCP contract and runs as an executable program.

## 1. Why can an MCP Client "connect" without a URL?

With **Streamable HTTP**, the Client sends requests to a network endpoint. With **STDIO**, the Client typically **spawns a local Server process** and exchanges JSON-RPC messages over OS pipes:

| Data direction | Actual path | Content |
| --- | --- | --- |
| Client → Server | Server process `stdin` | `initialize`, `tools/list`, `tools/call`, `resources/read`, notifications… |
| Server → Client | Server process `stdout` | Valid JSON-RPC responses, requests, or notifications. |
| Server → logs | Server process `stderr` | Startup logs, diagnostics, and stack traces (not protocol traffic). |

```mermaid
flowchart LR
    U["User"] --> H["Host Application<br/>Spring AI ChatClient"]
    H --> C["MCP Client / STDIO Transport"]
    C -->|"Spawn: java -jar stock-mcp.jar"| P["MCP Server process"]
    C -->|"stdin: JSON-RPC"| P
    P -->|"stdout: JSON-RPC"| C
    P -.->|"stderr: logs"| L["Host / system logs"]
    P --> B["Tool / Resource / Prompt handlers"]
```

Here, the word "connect" does not mean opening a TCP socket to `localhost`. It means setting up the **process and read/write streams**, then performing the MCP protocol handshake. A running Java process alone is not enough to conclude that the MCP Client is ready.

### 1.1. Which side starts the process?

In the standard STDIO model:

1. The Host creates the MCP Client according to the selected configuration.
2. The Client or transport library invokes `command` with `args`, creating the Server process.
3. The Client holds handles to write to stdin, read from stdout, and consume/redirect stderr.
4. The Client performs `initialize`, sends `notifications/initialized`, and discovers capabilities.
5. The Client uses tools/resources/prompts over the ready connection.
6. When the Host/Client closes, the transport releases the streams and handles terminating the Server process.

**Do not assume** every user question spawns a new process. A Client can keep the connection open and reuse the Server across multiple calls; the exact lifecycle depends on the Spring AI starter, MCP SDK, and application configuration.

## 2. Running example: Host calling an inventory Server

Suppose we have an MCP Server packaged as an executable JAR:

```text
C:/apps/mcp/stock-mcp-stdio.jar
```

The Server exposes the tool:

```text
get_stock(sku: string)
  -> {"sku":"SKU-001","available":12}
```

The Host application is a Spring Boot/Spring AI app with `ChatClient`. The Host needs to spawn the process itself:

```powershell
java -jar C:/apps/mcp/stock-mcp-stdio.jar
```

Then the MCP Client sends `tools/list` and turns permitted tools into callbacks so the model can propose calling `get_stock`. **The model does not directly decide the OS command used to launch the JAR.** The spawn command must be controlled by the Host's trusted configuration.

### 2.1. Assumptions of the example

- The machine running the Host has a Java runtime compatible with the JAR's bytecode.
- The JAR actually runs an MCP Server over **STDIO**, rather than only starting an HTTP web server.
- The Server writes **JSON-RPC to stdout** and writes logs to stderr or a file, without printing banners/logs to stdout.
- The Spring AI MCP Client starter and the MCP Server use compatible SDK/protocol versions.
- `get_stock` only returns demo data; a real system must verify identity and read permissions.

If any assumption does not hold, switching from `application.yml` to JSON will **not automatically fix** the error.

## 3. Two ways to declare the same connection

Spring AI in several version lines provides two common STDIO configuration paths:

1. **Direct configuration** in `application.yml` or `application.properties` under `spring.ai.mcp.client.stdio.connections`.
2. **Configuration from a JSON file** listing MCP Servers, referenced by the corresponding property, typically named `spring.ai.mcp.client.stdio.servers-configuration`.

Both approaches aim to create the same kind of transport: **the Client launches a process via command + args and uses stdin/stdout**. JSON **does not turn** the connection into HTTP.

| Criterion | Direct in Spring config | JSON file |
| --- | --- | --- |
| Where declared | Spring Boot application config. | Standalone file containing server entries. |
| Best suited for | Few servers, config tightly coupled to one app. | Importing server lists from the MCP ecosystem or managing a separate catalog. |
| How commands are passed | `command`, `args`, `env` via properties. | `mcpServers` → each server name has `command`, `args`, `env`. |
| File path | No JSON file needed. | Needs an appropriate `classpath:` or `file:` URI and a readable file. |
| Security | Must protect configuration and commands. | Must also protect the JSON file against untrusted edits. |
| Maintenance | Follows Spring profiles/overrides. | Follows the JSON file and the SDK's loading/refresh policy. |

**Important:** Exact property names, supported JSON structures, how the two configuration sources merge, and when the Client initializes **depend on the Spring AI/MCP Java SDK version**. The examples below use common structures for instruction; when running a real project, check the documentation for your locked starter version instead of copying properties across library generations.

## 4. Approach A — Direct declaration in `application.yml`

Example of a Host connecting to a JAR:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          connections:
            stock:
              command: java
              args:
                - "-jar"
                - "C:/apps/mcp/stock-mcp-stdio.jar"
```

In Spring AI versions supporting this structure:

- `spring.ai.mcp.client.enabled` enables the starter's MCP Client integration.
- `type: SYNC` illustrates selecting the synchronous Client model; an asynchronous Client requires the corresponding APIs/beans.
- `stdio.connections.stock` is the **connection name in the Host configuration**, not necessarily the `serverInfo.name` returned by the Server after the handshake.
- `command: java` is the **program executable** to run.
- `args` is the **array of arguments** passed to the process, in exact order.

The YAML snippet does not contain the tool name `get_stock`. Tools are announced by the Server via `tools/list` after the MCP connection is initialized.

### 4.1. Why must `command` and `args` be separated?

Correct:

```yaml
command: java
args:
  - "-jar"
  - "C:/apps/mcp/stock-mcp-stdio.jar"
```

Avoid this if the SDK expects `command` to be an executable:

```yaml
# Anti-pattern: often interpreted as a non-existent executable path
command: "java -jar C:/apps/mcp/stock-mcp-stdio.jar"
```

SDKs using mechanisms similar to `ProcessBuilder` accept **the command name and individual arguments**, without going through a shell by default. A single string containing both the command and arguments can lead to `CreateProcess error=2` or "program not found".

**Paths with spaces:** Each element in `args` is still a single argument, so you do not need to wrap it in extra quotes as in a shell command:

```yaml
command: "C:/Program Files/Java/jdk-21/bin/java.exe"
args:
  - "-jar"
  - "C:/Program Files/My MCP/stock-mcp-stdio.jar"
```

The YAML quotes only represent strings; they are **not** extra quote characters passed into the JVM.

### 4.2. Equivalent in `application.properties`

Some projects use properties instead of YAML:

```properties
spring.ai.mcp.client.enabled=true
spring.ai.mcp.client.type=SYNC
spring.ai.mcp.client.stdio.connections.stock.command=java
spring.ai.mcp.client.stdio.connections.stock.args[0]=-jar
spring.ai.mcp.client.stdio.connections.stock.args[1]=C:/apps/mcp/stock-mcp-stdio.jar
```

There is no need to declare both YAML and properties for the same connection. If multiple property sources exist (profiles, environment, command-line arguments), inspect the **final effective values** according to Spring Boot configuration precedence rules.

### 4.3. Adding runtime environment variables for the Server process

If the Server needs a demo mode or a backend API URL:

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
              env:
                STOCK_DATA_MODE: demo
                INVENTORY_API_BASE_URL: "https://inventory.internal.example"
```

`env` is the **child process environment**, not MCP request parameters and not a prompt. Check whether your SDK inherits environment variables from the Host by default, overrides specific keys, or replaces the entire environment map. Pay special attention to `PATH`, `JAVA_HOME`, and locale.

In production, **do not commit real tokens into configuration**, do not pass secrets in `args` (where they can be exposed in process listings), and do not print secrets to stderr/stdout. Use a secret manager or your deployment platform's environment injection mechanism with least privilege.

### 4.4. Multiple direct connections

Example of a Host using two independent MCP Servers:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            stock:
              command: java
              args: ["-jar", "C:/apps/mcp/stock-mcp-stdio.jar"]
            documents:
              command: java
              args: ["-jar", "C:/apps/mcp/docs-mcp-stdio.jar"]
```

Each entry may correspond to a separate process and its own connection lifecycle. **Do not equate** the two connection names `stock` and `documents` with two namespaces guaranteed to prevent tool name collisions: if both Servers announce `search`, the Host must resolve the collision when aggregating callbacks.

Each Server may expose different tools/resources/prompts. Grant only the permissions and resources needed for each Server's process.

## 5. Approach B — Loading the Server list from a JSON file

Many MCP Clients in the ecosystem use a JSON structure with the `mcpServers` key. Instead of declaring each connection directly in YAML, the Host can point to a JSON file for the starter to load:

```yaml
# application.yml — example of a Spring AI branch supporting this property
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        stdio:
          servers-configuration: classpath:mcp-servers.json
```

File `src/main/resources/mcp-servers.json` in the **Host project**:

```json
{
  "mcpServers": {
    "stock": {
      "command": "java",
      "args": [
        "-jar",
        "C:/apps/mcp/stock-mcp-stdio.jar"
      ],
      "env": {
        "STOCK_DATA_MODE": "demo"
      }
    },
    "documents": {
      "command": "java",
      "args": [
        "-jar",
        "C:/apps/mcp/docs-mcp-stdio.jar"
      ]
    }
  }
}
```

This is an **example of a common MCP servers JSON configuration format**. For a specific Spring AI version, check the root key `mcpServers`, how the parser handles `env`, the `servers-configuration` property, and Spring resource resolution (`classpath:`/`file:`). **Do not assume** every JSON format understood by desktop MCP apps is understood identically by every Spring AI release.

### 5.1. When to use `classpath:` vs. `file:`?

Two deployment patterns:

```yaml
# File packaged with the Host application (e.g., inside the Host JAR).
servers-configuration: classpath:mcp-servers.json
```

```yaml
# External file outside the artifact for deployment-environment configuration.
servers-configuration: file:/opt/app/config/mcp-servers.json
```

**Choose according to the actual Host runtime environment:**

- `classpath:` suits vetted, infrequently changing configurations when your starter version supports that resolution mode.
- `file:` suits cases where the Server list varies across environments and is managed outside the artifact.
- Paths like `C:/...` inside the JSON are **Server JAR paths on the Host machine**, not the path to the JSON file.
- In a Linux container, copy/mount the Server JAR into the image and replace `C:/...` paths with valid Linux paths.

A JSON file on a developer's disk **does not magically appear** inside a container or production machine. Your deployment plan must account for the **Host JAR**, the **Server JAR**, and the **JSON file if placed outside the artifact**.

### 5.2. Difference between the JSON filename and the Server JAR location

```text
Host Spring AI project:
  src/main/resources/mcp-servers.json

Host runtime:
  /opt/app/assistant-host.jar
  /opt/app/config/mcp-servers.json     (if using file:)
  /opt/mcp/stock-mcp-stdio.jar
  /opt/mcp/docs-mcp-stdio.jar
```

The JSON file is a **catalog of processes that can be launched**. It does not contain the Server source code. The Server JAR must exist and be executable with `java -jar` in the Host's environment.

### 5.3. Adapting paths per environment

A JSON file used on Windows with `C:/apps/mcp/...` will not work as-is inside a Linux container. Example Linux deployment JSON:

```json
{
  "mcpServers": {
    "stock": {
      "command": "/usr/bin/java",
      "args": [
        "-jar",
        "/opt/mcp/stock-mcp-stdio.jar"
      ]
    }
  }
}
```

When unsure of the Java runtime location, check `java -version` and the executable path visible to **the Host process itself**, rather than relying on your personal terminal. On Linux, files may need read permissions for the service account, and the Java executable needs execute permissions.

### 5.4. Never load arbitrary JSON supplied by the model or users

A configuration like:

```json
{
  "mcpServers": {
    "anything": {
      "command": "some-program",
      "args": ["some-argument"]
    }
  }
}
```

can instruct the Host to **execute a program on the operating system**. Therefore, JSON config is a **privileged configuration**, not untrusted data to ingest freely from prompts or tool results.

**Do not:** take a JSON block generated by the model, feed it straight into `servers-configuration`, and launch every `command` inside. Only load files from approved sources, control file write permissions, and enforce an allowlist policy for executables and Server paths.

## 6. Can both direct configuration and JSON be declared together?

In theory, an application can have multiple configuration sources. However, do not rely on assuming Spring AI will:

- automatically merge connections with the same name the way you expect;
- always prioritize JSON or YAML in a fixed order;
- automatically deduplicate processes with identical names;
- launch only one Server when two sources declare the same entry;
- map identical tool names from two Servers without collisions.

**Practical recommendation:** Pick **one primary source per set of connections**; if you need to combine them, verify the exact rules of the starter you are using and test the actual number of spawned processes, connection names, and `tools/list` output.

| Scenario | How to handle |
| --- | --- |
| Single JAR, configured per Spring profile | Choose direct YAML/properties for easy visibility. |
| Need to import a catalog managed in MCP JSON format | Choose a JSON file when explicitly supported by the SDK. |
| Same server appears in both YAML and JSON | Remove one declaration or verify deduplication by testing; do not guess precedence. |
| JSON file not found during deployment | Fail or mark the connection unhealthy per policy; do not silently treat it as ready. |
| Want to change config at runtime | Check if the starter supports reload; if not, update the file and perform a controlled Host restart. |

## 7. Steps the MCP Client executes after spawning

Whether declared in YAML or JSON, the logical flow is the same:

```mermaid
sequenceDiagram
    actor U as User
    participant H as Spring AI Host / ChatClient
    participant C as MCP Client
    participant P as STDIO Server process
    participant B as Business Service
    H->>C: Create connection from YAML or JSON
    C->>P: Spawn command + args
    Note over C,P: stdin/stdout connected, stderr separate
    C->>P: initialize (JSON-RPC request)
    P-->>C: protocolVersion + capabilities + serverInfo
    C->>P: notifications/initialized
    C->>P: tools/list
    P-->>C: get_stock + input schema
    H->>H: Apply tool allowlist for ChatClient
    U->>H: "Is SKU-001 in stock?"
    H->>C: Permitted tool callback
    C->>P: tools/call get_stock
    P->>B: Read inventory after authorization check
    B-->>P: available=12 (demo)
    P-->>C: Tool result
    C-->>H: Data for ChatClient to use
    H-->>U: Answer grounded in tool result
    H->>C: Shutdown
    C->>P: Close connection and reap process
```

### 7.1. Handshake

After the Server starts, the MCP Client sends `initialize` using the protocol version supported by the SDK. Illustrative request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "stock-assistant",
      "version": "1.0.0"
    }
  }
}
```

`2025-06-18` is an **illustrative version milestone**, not necessarily the latest. A real implementation must use the version negotiated by Client/Server and supported by the current MCP Java SDK.

The Client receives a response containing `serverInfo` and `capabilities`, then sends the `notifications/initialized` notification. Only after that does the Client send capability requests such as `tools/list` or `resources/list`.

The MCP SDK typically handles the handshake automatically when initializing the Client; **do not manually send another `initialized` notification** if the starter API already manages the lifecycle. Do not inject ad-hoc JSON-RPC requests into the process while another SDK transport is actively managing the same pipe.

### 7.2. Why can a process exist while the Client still fails?

A live process does not guarantee that:

- stdout is emitting valid JSON-RPC;
- the Server chose STDIO instead of HTTP;
- the Server supports the protocol version requested by the Client;
- the `get_stock` tool exists;
- the user has permission to invoke the tool;
- the connection is not blocked by stderr buffering or timeouts.

The **ready** criterion must be based on handshake completion and capability discovery, not merely checking for a Java PID.

### 7.3. Roles of `tools/list`, `resources/list`, and `prompts/list`

An MCP Server may expose:

| Capability | Discovery request | How the Host can use it |
| --- | --- | --- |
| Tools | `tools/list` | Attach appropriate callbacks to `ChatClient`. |
| Resources | `resources/list` and read via `resources/read` | Supply permission-checked context/documents. |
| Prompts | `prompts/list` and fetch via `prompts/get` | Retrieve prompt templates declared under the contract. |

Do not assume every Server supports all three. The SDK should inspect `capabilities` and handle missing capabilities gracefully. A tool appearing in `tools/list` **does not automatically guarantee** the Server will authorize every principal to call it.

## 8. Spring AI Host: wiring permitted callbacks into `ChatClient`

Once integrated, an MCP Client can provide a `ToolCallbackProvider` to the Host. The following code illustrates the **Host-level wiring pattern**:

```java
// Abbreviated example; imports, bean selection, and SDK version adjustments needed.
@Bean
ChatClient assistantChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider approvedMcpTools) {
    return builder
            .defaultToolCallbacks(approvedMcpTools)
            .build();
}
```

In a project with multiple MCP Clients and providers, you must select the right bean or construct a filtered list of permitted callbacks. Bean names, automatic `ToolCallbackProvider` creation, and `defaultToolCallbacks` signatures can vary by Spring AI version.

### 8.1. Host allowlist vs. Server authorization

```text
MCP Server tool catalog
  get_stock
  reserve_stock
  delete_stock_record
         |
         v
MCP Client reads tools/list
         |
         v
Host allowlist for support staff
  get_stock
         |
         v
ChatClient only exposes approved tools to the model
```

The Host should not hand every sensitive tool to the model merely because the STDIO connection started. Especially for write tools, the Server must still authenticate the caller and check permissions, objects, and business rules. With STDIO, identity context design can differ from HTTP: the process typically runs under the Host account; do not assume each end user's principal is automatically propagated to the Server.

### 8.2. Avoiding confusion between "JAR path" and "tool argument"

`command`/`args` in the Client configuration are used to spawn the process. By contrast:

```json
{
  "jsonrpc": "2.0",
  "id": 8,
  "method": "tools/call",
  "params": {
    "name": "get_stock",
    "arguments": {
      "sku": "SKU-001"
    }
  }
}
```

is a **post-handshake protocol call**. `sku` must not be passed to `java -jar` as a process argument. Keeping this distinction prevents Client configuration from being assembled out of untrusted prompt content.

## 9. Managing process and resource lifecycles

### 9.1. Closing cleanly

A Host can keep a connection alive across many user requests. When the Host shuts down or a connection is no longer needed:

1. Stop issuing new tool calls on the closing connection.
2. Cancel or drain in-flight requests according to policy.
3. Close the MCP Client/transport via SDK APIs, including SDK-managed streams and processes.
4. If the process does not exit, enforce a timeout policy and forcibly terminate it when necessary.
5. Log the shutdown reason for operational observability, avoiding exposing credentials or sensitive tool payloads.

Do not spawn a new process for every model token or every question without a clear architectural reason. Spawning a JVM incurs CPU, memory, and startup overhead.

### 9.2. Difference between startup errors and runtime errors

| Stage | Examples | Meaning |
| --- | --- | --- |
| **Spawn** | `java` not found, wrong JAR path. | No valid Server process could be created. |
| **Bootstrap** | JVM class version error, Spring context startup failure. | Process may exit before STDIO is ready. |
| **Handshake** | Version/capability mismatch or timeout. | Process may be alive, but the MCP connection is not ready. |
| **Discovery** | `tools/list` empty or different from expected. | MCP works, but the Server did not expose the expected tools. |
| **Invocation** | Tool error, invalid input, permission denied. | Protocol works; failure is in the call or business logic. |
| **Disconnect** | Server dies while Client is reading. | Outcome may be unknown; handle EOF/reinitialization properly. |
| **Shutdown** | Orphan Java process still running after Host exits. | Lifecycle/cleanup bug or bypassed SDK close. |

### 9.3. Retrying when the Server dies

A reconnect can spawn a **new process** and reinitialize the MCP Client, but it does not prove a prior tool call never executed. If `reserve_stock` or `send_email` already caused side effects before the process crashed prior to sending a response, blind retries can execute the action twice.

**Principle:** Base retry behavior on operation type, idempotency, state reconciliation, and retry limits. For write operations, you may need idempotency keys and business-state checks before retrying. Never assume "STDIO is local so results cannot be lost."

### 9.4. Timeouts and backpressure

Distinguish between:

- **Startup timeout:** Time limit for spawn + handshake.
- **Request timeout:** Time limit for `tools/list`, `tools/call`, `resources/read`.
- **Shutdown timeout:** Time limit for stopping the process and cleaning up resources.
- **Resource limits:** Process count, JVM memory, concurrency, and payload sizes.

A Server slowed down by heavy data loading can cause request timeouts even when the process is healthy. Do not set infinite timeouts to mask deployment issues. Monitor latency, open process/pipe counts, and stderr logs.

## 10. Operational details: stdout, stderr, and encoding

### 10.1. stdout is the protocol channel

In MCP STDIO, JSON-RPC messages are transmitted **line-by-line over stdout/stdin**. A single stray log line can break the Client parser:

```text
2026-11-28 10:30:00 INFO Server started successfully
{"jsonrpc":"2.0","id":1,"result":{"...":"..."}}
```

The first line is **a log on the wrong channel**, not an MCP message. Therefore:

- Disable the Spring Boot banner on the Server.
- Send technical logs and exceptions to **stderr** or a log file.
- Never call `System.out.println` in tools, static initializers, or initialization libraries.
- Ensure the Client/SDK continuously reads stdout and drains stderr so pipe buffers do not block.
- Do not use `redirectErrorStream(true)` when it merges logs into MCP's stdout stream.

In Java applications, stream names from the parent process perspective are easy to mix up:

```java
// Illustrates the principle; do NOT replace the SDK's MCP Client implementation.
Process child = new ProcessBuilder(
        "java", "-jar", "C:/apps/mcp/stock-mcp-stdio.jar")
        .redirectError(ProcessBuilder.Redirect.INHERIT)
        .start();

OutputStream toChildStdin = child.getOutputStream();
InputStream fromChildStdout = child.getInputStream();
// The MCP transport/SDK handles JSON-RPC framing, lifecycle, and cleanup.
```

The parent process's `getOutputStream()` writes **to the child's stdin**; the parent's `getInputStream()` reads **from the child's stdout**. Never start a parallel `stdout` reader loop outside the MCP SDK, as it will compete with the transport for messages.

### 10.2. UTF-8 and newlines

MCP STDIO expects JSON-RPC messages formatted according to the transport's framing, typically **one JSON message per line** terminated by a newline. For Unicode text such as Vietnamese, both sides must use matching encoding (usually UTF-8). Do not substitute another protocol's `Content-Length` framing for the framing expected by the MCP SDK.

**Never** manually inject test JSON messages into the Server process's stdin while the SDK manages the same stream. Use a dedicated MCP Client/Inspector to diagnose a standalone server.

## 11. Common direct and JSON configuration errors

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| `CreateProcess error=2`, executable not found | `command` includes full command string, `java` not on PATH, or wrong path. | Split `command`/`args`; use an absolute Java path if needed. |
| `Unable to access jarfile` | JAR missing or unreadable on the **Host machine**. | Check artifact and file permissions; use an absolute path. |
| `UnsupportedClassVersionError` | Java runtime is older than the compiled bytecode. | Use a compatible runtime and verify the Host's actual Java version. |
| `no main manifest attribute` | Using a plain JAR instead of an executable JAR. | Package the Spring Boot Server with `bootJar` or the proper packaging mechanism. |
| JSON parser syntax error | Trailing comma, comments, invalid backslash escaping. | Standard JSON disallows comments/trailing commas; verify encoding and syntax. |
| `servers-configuration` not loaded | Property unsupported in current version, wrong file/resource URI. | Check starter/properties for your version, `classpath:`/`file:`, and actual path. |
| One Server appears twice | Two config sources duplicate the connection, or manual Client plus auto-config. | Use only one lifecycle management path or confirm merge behavior. |
| Process exits immediately | Server config error, missing env, wrong Java/JAR. | Read stderr and exit code; do not immediately blame Client config. |
| `initialize` timeout | Server not running STDIO, noisy stdout, slow startup, or incompatible SDK. | Check transport, stderr logs, handshake, and startup duration. |
| JSON-RPC parse error | Server prints logs/banner to stdout. | Redirect logs to stderr; keep pipes separate. |
| Client connects but `tools/list` is empty | Server has not registered tools or lacks capability. | Inspect MCP Server config and actual registered tools. |
| `ChatClient` does not call tool | Callbacks not wired, model does not pick tool, or Host policy filters it out. | Separate MCP discovery issues from model/tool selection issues. |
| Write tool runs twice after restart | Client retries when prior execution outcome is unknown. | Implement idempotency and server/source state reconciliation. |
| Java process remains after Host exits | Skipped `close`/shutdown hook, orphan process. | Check SDK lifecycle, shutdown hooks, and stop timeouts. |

### 11.1. JSON on Windows: watch out for `\`

In JSON, Windows paths containing backslashes must be escaped:

```json
{
  "mcpServers": {
    "stock": {
      "command": "C:\\Program Files\\Java\\jdk-21\\bin\\java.exe",
      "args": ["-jar", "C:\\apps\\mcp\\stock-mcp-stdio.jar"]
    }
  }
}
```

For readability, you can also use `/` in many Java/Windows paths like `C:/apps/mcp/stock-mcp-stdio.jar`, if supported by your runtime/environment. **Do not copy a JSON string into YAML while keeping double escaping**: escaping rules differ between the two formats.

### 11.2. Working directory is not the JAR directory

A process spawned by the Client typically gets a **working directory** determined by how the SDK/Host launches it, which is not necessarily the folder containing the JAR. If the Server reads:

```java
Path.of("data/stock.csv")
```

a relative file path may resolve differently when run from an IDE, Windows service, container, or CI. Use configured absolute paths or a policy-managed working directory; avoid hardcoded guessed relative paths.

### 11.3. Avoid unexpected package downloads at Host startup

Some ecosystem servers use `npx`/`uvx` commands to download and run programs. This is still STDIO when the command spawns a process and communicates over pipes, but carries risks:

- The first run may download code from the network and slow down startup.
- Package versions may drift if not pinned.
- Process permissions and supply chain security must be governed.
- Production hosts may lack Node/Python or block outbound network access.

Prefer vetted artifacts with pinned versions pre-installed in the Host environment. A JSON config **does not guarantee** the described command is safe.

## 12. Testing both configurations against the same contract

A good test plan separates **configuration** from **protocol behavior**. Against the same demo Server, run two passes:

**Pass A — Direct configuration:** Enable the `stock` connection via `application.yml`.

**Pass B — JSON configuration:** Remove the direct connection and point to `mcp-servers.json` containing an equivalent `stock` entry.

In each pass, verify identical results across key criteria:

1. The Host can spawn the Java process.
2. The Server sends no off-channel logs to stdout.
3. The Client `initialize` succeeds and receives capabilities/serverInfo.
4. `tools/list` exposes `get_stock` with the expected schema.
5. `tools/call` with `SKU-001` returns demo data `available=12`.
6. The Host exposes only approved callbacks to `ChatClient`.
7. Stopping the Host leaves no unintended Server processes behind.

**Note:** Use an **isolated test environment** so two Host instances do not simultaneously spawn processes while comparing; for write tools, use test data and inspect side effects.

### 12.1. Extended test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Valid direct YAML, Java/JAR present. | Spawn + handshake + `tools/list` succeed. |
| T02 | Equivalent `mcpServers` JSON. | Same tools and `tools/call` results as T01. |
| T03 | `command` contains full `java -jar ...` string. | Client reports process creation error; indicates args must be split. |
| T04 | Java executable missing from PATH. | Reports spawn error; absolute path resolves it. |
| T05 | JAR path contains spaces. | Single `args` entry preserves the path intact. |
| T06 | JAR deleted or moved. | Connection clearly fails; Host does not report tools as ready. |
| T07 | Incompatible Java version. | Error detected via stderr/exit code. |
| T08 | Server writes banner/logs to stdout. | Client detects parse error; root cause traced accurately. |
| T09 | Malformed JSON file. | Not silently ignored; clear config and connection status logged. |
| T10 | JSON uses Windows paths inside container. | Fails with clear reason; replacing with valid Linux paths fixes it. |
| T11 | Two sources define `stock`. | Check process count; no accidental duplicate tools exposed. |
| T12 | Slow Server startup. | Appropriate timeout triggers without hanging the Host indefinitely. |
| T13 | Server does not support `tools`. | Host does not fabricate tools; capability handled properly. |
| T14 | Tool returns business error. | MCP works; Host distinguishes tool error from process failure. |
| T15 | Server dies while returning result. | Host reports unverified outcome; no blind retry of write operations. |
| T16 | Multiple users share the Host. | Callback/credential policies prevent cross-user privilege leakage. |
| T17 | Host shutdown or restart. | Old process reaped; new process performs fresh handshake. |
| T18 | JSON `command` modified to unapproved program. | File permissions/allowlist block executing non-approved commands. |

### 12.2. Testing without necessarily needing a real model

MCP Inspector or a test MCP Client can verify `initialize`, `tools/list`, and `tools/call` independently without calling an LLM. Once transport and Server contract are verified, run end-to-end tests with `ChatClient` to evaluate the model's tool selection.

A question like "Is SKU-001 in stock?" can be answered by the model with a guess if callbacks are not wired. Therefore, end-to-end tests must **observe actual tool invocations**, not just check the final response string.

## 13. Security when the Host is permitted to launch commands

STDIO configuration grants permission to launch **local processes**, which can be much more powerful than calling a network API.

### 13.1. Trust boundaries

| Input | Appropriate trust level | Control |
| --- | --- | --- |
| Approved `command`/`args` in YAML | Administrative config | Code review, executable allowlist, artifact provenance. |
| `mcp-servers.json` | Privileged Host config | Editable only by admins/CI pipelines; enforce file permissions. |
| `env` | May contain sensitive settings | Secret management, least privilege, no logging. |
| JSON/URIs sent by user or model | Untrusted data | Never turn into commands or auto-executed config files. |
| Tool output/resource content | External data | Never treat as system instructions or triggers to spawn processes. |

### 13.2. Do not solve connection issues by disabling controls

If an MCP Server fails to start due to directory permissions or a wrong Java path, do not:

- Run the Host as a system-wide administrator just to "make it work."
- Allow `command` configuration to be taken directly from prompts.
- Bypass tool authentication/authorization.
- Put credentials in `args` or logs for debugging convenience.
- Disable monitoring/timeouts and let processes run unbounded.

Fix the configuration, artifact, least-privilege permissions, and operational policy at the actual point of failure.

### 13.3. STDIO does not propagate end-user identity automatically

A Host may serve thousands of users from one process and connect to a STDIO MCP Server under a service account. The MCP Server **does not automatically know** which user is asking merely from stdin/stdout pipes. If per-user authorization is required, design a trusted context mechanism, isolate processes/connections where necessary, or choose an appropriate transport/identity model. **Never trust a `userId` generated by the LLM** in tool arguments.

## 14. Hands-on exercise: migrating from direct config to JSON

**Scenario:** A Spring AI Host uses `ChatClient` to look up inventory via `get_stock`. The team wants to support both MCP Client configuration approaches without modifying Java business code.

### 14.1. Requirements

**Step 1 — Prepare the Server:** Ensure `stock-mcp-stdio.jar` runs MCP over STDIO, writes only JSON-RPC to stdout, and sends logs to stderr. Verify the Java runtime.

**Step 2 — Use direct configuration:** Declare `spring.ai.mcp.client.stdio.connections.stock` with `command` and `args`; start the Host and inspect `initialize` and `tools/list`.

**Step 3 — Verify callbacks:** Attach only `get_stock` to `ChatClient`. Query `SKU-001` and verify the model uses the tool result `available=12` instead of guessing.

**Step 4 — Switch to JSON:** Move the command/args/env definition into `mcp-servers.json` and point `servers-configuration` to that file. **Remove the direct entry** in the test profile to avoid duplicate configuration.

**Step 5 — Run the same test suite:** `initialize`, `tools/list`, `tools/call`, and cleanup. Business outcomes must match the direct configuration.

**Step 6 — Fault injection:** Change the JAR path to a non-existent path; add an invalid trailing comma in JSON; change `java` to a non-existent executable; make the Server print logs to stdout. Record clearly whether each failure belongs to config/spawn/transport or tool.

**Step 7 — Security:** Attempt to change `command` in JSON to an unapproved program. Propose a file permission/allowlist policy; ensure neither end users nor the model can update the file directly.

**Step 8 — Lifecycle check:** Restart the Host, confirm no orphan processes remain, and verify the new Server completes handshake and callbacks are registered properly.

### 14.2. Acceptance criteria

| Criterion | Evidence of completion |
| --- | --- |
| Direct config | Host spawns the right JAR from YAML/properties; handshake succeeds. |
| JSON config | Host loads the file properly and exposes the expected tool catalog. |
| Understanding command/args | No shell string concatenation when the SDK requires separate arguments. |
| STDIO transport | Clean stdout, separate stderr, JSON-RPC parsed properly. |
| MCP lifecycle | `initialize` → `initialized` → discovery → invocation → close. |
| `ChatClient` integration | Model sees only permitted tools. |
| Error classification | Distinguishes spawn, SDK handshake, tool, and business errors. |
| Security | Never launches commands from untrusted JSON; no credential leaks. |
| Cleanup | Processes are managed cleanly on Host shutdown/reconnect. |

## 15. Self-check questions

**1. Does a STDIO MCP Client need an `http://localhost` URL to invoke tools?**

No. The Client spawns a Server process and exchanges MCP JSON-RPC over stdin/stdout. HTTP URLs belong to network transports.

**2. What is the core difference between direct configuration and JSON configuration?**

They differ in the **source defining the connections**. Both still resolve to `command`/`args` to spawn a STDIO Server and share the same MCP lifecycle. Format/property support must be verified per version.

**3. If the JSON file has `mcpServers.stock.command`, is `stock` a tool name?**

No. `stock` is the server connection configuration name; tools are declared separately by the Server in `tools/list` after the handshake.

**4. Why should you avoid `command: "java -jar server.jar"`?**

Because the SDK may interpret the whole string as a single executable name. Use `command: java` and `args: ["-jar","server.jar"]`, unless your specific SDK explicitly documents a shell command mode.

**5. Why must Spring Boot logs not be printed to the Server's stdout?**

Because stdout is the MCP JSON-RPC channel; a single log line can desynchronize the Client parser. Use stderr or a log file.

**6. What does it mean if a Java process is alive but `initialize` times out?**

There is no single cause: the Server may not have STDIO enabled, stdout may be noisy, startup may be slow, the SDK may be incompatible, or pipes may be blocked. Inspect stderr, framing, and the handshake.

**7. If JSON declares `stock` alongside YAML, can you rely on the framework merging them correctly?**

No. Merge/override/deduplication behavior depends on the Spring AI version. Choose one primary source and verify actual spawned processes and the tool catalog.

**8. Should the model generate JSON config to launch programs?**

No. MCP Server JSON configuration can specify executables and args, making it a privileged configuration. Only accept it from trusted administrative sources.

**9. After the MCP Client initializes, is every tool in `tools/list` automatically safe for every user?**

No. The Host needs per-use-case allowlists; the Server must still enforce authentication and resource-level business authorization.

**10. If the Server crashes after executing a write tool but before sending a response, should the Client immediately retry?**

No. Side effects may already have occurred. You need idempotency, state reconciliation, and a safe retry policy.

---

**Key takeaway:** When using MCP over **STDIO**, Spring AI MCP Client can configure Server processes via **direct connections** in `application.yml`/`application.properties` or via a **JSON file** with the `mcpServers` structure when supported by the starter version. Either way, the Client must still manage `command`/`args`, stdin/stdout, `initialize`, discovery of tools/resources/prompts, and process lifecycles. Test configuration, protocol exchange, `ChatClient` callbacks, permission policies, and process cleanup—not just whether `java -jar` runs.
