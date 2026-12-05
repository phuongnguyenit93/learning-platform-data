# Configuring Command, Arguments, Environment Variables, and Working Directory

## 1. Objective: Letting the Host Launch the MCP Server Properly over STDIO

In the **Building Your First MCP Server over STDIO** section of the **SPRING_AI_MCP** module, we need to configure an AI application so it can launch a local MCP Server, discover the tools, resources, and prompts exposed by the Server, and use them through the unified **Model Context Protocol (MCP)**. Spring AI supports both sides: building an MCP Server that provides capabilities and integrating an MCP Client into a Host, including wiring tools into `ChatClient`.

With the **STDIO** transport, the MCP Client inside the Host launches or manages a Server process and communicates with it over **standard input** (`stdin`) and **standard output** (`stdout`). A solid connection requires specifying four launch parameters accurately:

- **`command`**: the executable program, such as `java`, `node`, or a wrapper script.
- **`arguments` / `args`**: the list of individual arguments passed to the program, such as `-jar` and the JAR file path.
- **`env`**: environment variables received by the Server process, such as service endpoints and credentials.
- **Working directory (CWD)**: the directory the process uses to resolve relative paths, such as `./config/application.yml`.

Property names like `args`, `env`, `cwd`, or `workingDirectory` are **not guaranteed to be identical across tools**. When using a Spring AI starter, check the configuration schema for your exact Spring AI and MCP Java SDK versions. This lesson explains the general concepts and provides examples you can adapt to your target environment.

### Expected Outcomes

After this lesson, you will be able to build and run an MCP Server over STDIO, configure the Host to invoke the right executable and arguments, pass environment variables safely, control the working directory when needed, and test common failures such as wrong paths, missing env vars, or protocol messages polluted by logs.

## 2. Responsibility Boundaries in a STDIO Session

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client in Host
    participant OS as Operating System
    participant S as MCP Server (child process)
    participant B as Business Service
    U->>H: Ask for order details
    H->>C: Request order tool execution
    C->>OS: Spawn(command, args, env, cwd)
    OS-->>C: stdin/stdout and Server process
    C->>S: initialize via stdin
    S-->>C: protocolVersion and capabilities via stdout
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: Tool list
    C->>S: tools/call
    S->>B: Authorize and query
    B-->>S: Result
    S-->>C: MCP result
    C-->>H: ToolCallback result
    H-->>U: Answer
```

In this design, **the Host decides whether to connect and expose tools to the model**; **the MCP Client** handles spawning the process, protocol communication, and connection lifecycle; **the MCP Server** registers tools, validates parameters and access rights, and executes business logic.

Important note: in STDIO, **the Server's `stdout` is the protocol channel**. Application log lines, startup banners, or `System.out.println` can prevent the Client from parsing JSON-RPC. Always route logs/diagnostics to `stderr` or configure logging accordingly.

## 3. Preparing a Minimal Spring Boot MCP Server

### 3.1. Dependencies

When creating an MCP Server over STDIO with Spring AI 1.x releases supporting the corresponding starter, the Maven dependency typically looks like:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

Manage the Spring AI version with a BOM compatible with your project's Spring Boot version. Dependency names, properties, and MCP features can change across releases; verify documentation for your **exact version** before using it in a real project.

This Server only provides MCP capabilities; **you do not need to integrate an LLM model on the Server side** if the Server only exposes tools, resources, and prompts. The AI model typically lives on the Client/Host side.

### 3.2. Example Tool

Suppose the Server needs to expose `orders.lookup` to query order status. With Spring AI, the tool can be registered using `@Tool` and `MethodToolCallbackProvider`.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersMcpToolsConfiguration {

    @Bean
    OrderTools orderTools(OrderService orderService) {
        return new OrderTools(orderService);
    }

    @Bean
    ToolCallbackProvider ordersToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }

    static class OrderTools {
        private final OrderService orderService;

        OrderTools(OrderService orderService) {
            this.orderService = orderService;
        }

        @Tool(description = "Look up an order that the caller is permitted to view")
        public OrderStatus lookup(String orderId) {
            return orderService.findVisibleOrderForCurrentUser(orderId);
        }
    }
}
```

This code illustrates the tool exposure mechanism. `OrderService`, `OrderStatus`, and caller-identification logic are application components you need to implement. The actual tool name generated or configured by Spring AI may differ from `orders.lookup`; verify it via `tools/list`. Do not assume a name mentioned in prose will be the protocol name.

In real systems, **authentication and authorization must run inside the service**. Passing an `orderId` that satisfies JSON Schema does not prove the user is allowed to view that order.

### 3.3. Server-Side Configuration

Example `application.yml` for the MCP Server process:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: orders-stdio-server
        version: 1.0.0
        stdio: true
```

This configuration expresses the intent to run **without opening an HTTP server** and to use STDIO. Check MCP properties against your chosen starter version.

Logging must be controlled independently: `banner-mode: "off"` only disables the Spring Boot banner and **does not guarantee** all loggers write to `stderr`. A compliant STDIO Server must keep `stdout` strictly reserved for MCP messages from startup through shutdown. If you have not yet configured a logger writing to `stderr`, you can disable console logging for lab exercises and replace it with a proper logger/appender for deployment. Never use `System.out.println` in `@PostConstruct`, tools, or exception handlers.

## 4. `command`: Choosing the Right Executable

### 4.1. `command` Is an Executable, Not an Arbitrary Shell Command Line

In MCP Client configuration, `command` is usually an executable name on `PATH` or an absolute path to a program. Examples:

| `command` | Meaning | Prerequisite |
| --- | --- | --- |
| `java` | Finds the Java runtime on the **Host process's** `PATH`. | Compatible JRE/JDK installed and visible on the Host's `PATH`. |
| `/usr/bin/java` | Uses Java at an absolute path on Linux. | File exists and is executable. |
| `C:\Program Files\Java\jdk-21\bin\java.exe` | Uses a specific Java runtime on Windows. | Path matches the Host machine. |
| `node` | Launches a Node.js-based Server. | Node installed and on `PATH`. |
| `/opt/mcp/bin/start-orders-mcp.sh` | Runs a wrapper that sets CWD/env then starts the Server. | Script exists, is executable, or is invoked through an interpreter. |

These are OS-specific deployment patterns; not every example path exists out of the box on every learner's machine.

The configuration **does not run through a shell by default**. Therefore, a string such as:

```text
java -jar /opt/mcp/orders-server.jar
```

is usually **not** a valid value for `command` alone. It combines both the program and its arguments. Put the program in `command`, and each argument separately in `args`.

### 4.2. Prefer Absolute Paths in Stable Environments

Using `command: java` is convenient during development because it avoids hardcoding a JDK path. However, when the Host runs under an IDE, container, Windows service, or system-managed daemon, `PATH` may differ from your interactive shell. Therefore:

- In development, verify that the Host actually sees `java` and uses a compatible runtime version.
- In deployment, consider an explicit executable path or bundled runtime.
- Never accept `command` values from model output, user input, or untrusted tool results; this controls process execution on the Host machine.

**STDIO should only connect to Servers authorized to run.** An MCP Server command runs with OS process privileges; using MCP does not automatically sandbox it.

## 5. `args`: Passing Each Argument Properly

Example Host STDIO Client configuration in `application.yml`, using common Spring AI property names:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

`args` is an **array of strings**, not a concatenated command line. For Java, the three primary parts are:

```text
executable: java
args[0]:    -jar
args[1]:    /opt/mcp/orders-server.jar
```

The OS or `ProcessBuilder` used by the Client SDK spawns the process accordingly. Do not wrap the **contents** of an `args` item in extra quotes just to "preserve spaces"; quoting is shell input syntax, whereas an array element is already a discrete argument.

### 5.1. JVM Arguments Differ from Spring Boot Arguments

Argument order matters:

```yaml
args:
  - "-Xms128m"
  - "-Xmx512m"
  - "-Dfile.encoding=UTF-8"
  - "-jar"
  - "/opt/mcp/orders-server.jar"
  - "--spring.profiles.active=local"
```

- `-Xmx512m`, `-D...` are JVM options placed **before** `-jar`.
- The JAR filename comes **after** `-jar`.
- `--spring.profiles.active=local` is an application argument handled by Spring Boot, placed **after** the JAR path.

If you place `-Dfile.encoding=UTF-8` after the JAR file, it can become an application argument instead of a JVM property. If the Spring profile flag is misplaced, the application may not load the expected configuration sources.

### 5.2. Paths Containing Spaces

On Windows, if the JAR lives at:

```text
C:\MCP Servers\orders-server.jar
```

then one element of `args` must hold **that entire path**:

```yaml
command: 'C:\Program Files\Java\jdk-21\bin\java.exe'
args:
  - "-jar"
  - 'C:\MCP Servers\orders-server.jar'
```

Single quotes here are **YAML syntax** for a string containing `:` and backslashes; the quotes do not become part of the path. If using double-quoted YAML strings, backslashes `\\` must be escaped according to YAML rules.

### 5.3. When Is a Shell Needed?

Sometimes you need to change CWD or set up variables before starting the Server. In those cases, use a **wrapper script**. Only invoke `sh -c`, `cmd /c`, or `powershell -Command` when truly necessary, as they introduce an extra layer of parsing/quoting and can introduce command injection risks. Never concatenate user- or model-controlled values into a shell command.

## 6. Environment Variables: Passing Configuration to the Child Process

### 6.1. Distinguishing Host and Server Environments

`env` in the launch configuration sets or augments environment variables for the MCP Server process. For example, if the Server calls an external inventory service:

| Variable | Purpose | Example value |
| --- | --- | --- |
| `ORDERS_API_BASE_URL` | Order service address. | `https://orders.internal.example` |
| `ORDERS_REGION` | Business region. | `ap-southeast` |
| `ORDERS_API_TOKEN` | API access credential. | Secret value from a secret manager. |
| `JAVA_TOOL_OPTIONS` | JVM options picked up by the runtime from env. | Use only under tight control, as it affects every child Java process. |

Never place real API tokens in documentation or committed config files. For Spring AI / MCP SDK configurations that support `env` mapping, a simple, **secret-free** example is:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
              env:
                ORDERS_API_BASE_URL: "https://orders.internal.example"
                ORDERS_REGION: "ap-southeast"
```

**Note on secret sources:** if `ORDERS_API_TOKEN` is needed, inject it from a secret store managed by the Host's deployment environment, then verify how the starter/SDK forwards that variable to the child process. Different releases have different rules on **environment inheritance** vs. **forwarding only declared variables**. Never assume all variables visible to the Host are inherited by the Server, nor assume all variables are blocked.

If using placeholder syntax to read env vars in Spring `application.yml` (e.g., Spring property placeholders), verify runtime resolution and avoid printing resolved values in debug/logs. Never treat placeholder syntax as proof that a secret was actually passed.

### 6.2. Configuration Lifecycle and Precedence

When the Host spawns the process, its environment is captured **at spawn time**. Changing shell env vars after the Server is already running typically does not update the existing process. To change endpoints or credentials, use the application's reload mechanism or perform a controlled process restart.

Inside a Spring Boot Server, environment variables can be bound to configuration properties via Spring's relaxed binding rules. However, precedence across CLI arguments, system properties, and environment variables follows Spring's property source hierarchy. Do not modify tool logic to read arbitrary env vars beyond what is strictly needed.

### 6.3. Validating Missing Variables Safely

For example, a configuration service might require `ORDERS_API_BASE_URL` before exposing tools. When missing, the application should fail clearly at startup or return a controlled error; never continue sending requests to an empty URL or fall back to an unintended host.

In logs, record only **the missing variable's name**, e.g., `Missing required environment variable: ORDERS_API_TOKEN`; never log credential contents. If returning error info over MCP, keep details minimal so secrets or internal paths are not leaked.

## 7. Working Directory: Why "Works Manually, Fails from Client" Happens

### 7.1. CWD Differs from the JAR File Location

Suppose the Client launches:

```text
java -jar /opt/mcp/orders/orders-server.jar
```

Passing an absolute path to the JAR **does not automatically set** CWD to `/opt/mcp/orders`. If the Server reads `./config/catalog.json`, that path resolves relative to the **process's actual CWD**. CWD could be the Host's working directory, the IDE's directory, a service's directory, or whatever the process-spawning API specifies.

Distinguish these paths:

| Concept | Example | Effect |
| --- | --- | --- |
| Executable path | `/usr/bin/java` | Selects the Java runtime. |
| JAR path | `/opt/mcp/orders/orders-server.jar` | Selects the application bytecode. |
| Working directory | `/opt/mcp/orders` | Determines where `./config/catalog.json` points. |
| Resource inside JAR | `classpath:application.yml` | Loaded from the classpath; does not imply a file sitting next to the JAR on disk. |
| Absolute data path | `/opt/mcp/orders/config/catalog.json` | Less sensitive to CWD, but the deployment environment must have that exact path. |

For data files that truly must reside outside the JAR, two reliable options are using a **configured absolute path** or **setting CWD intentionally**.

### 7.2. How to Set CWD

In Java, process-spawning APIs may offer a working directory setting such as `ProcessBuilder.directory(...)`. However, **do not assume** every Spring AI starter exposes a `working-directory` YAML property.

Recommended order of preference:

1. Check your Spring AI / MCP SDK version's docs to see if the STDIO Client configuration supports `workingDirectory`, `cwd`, or an equivalent; use **the exact documented property name**.
2. If unavailable, consider **absolute paths** for config and data files to avoid CWD dependence.
3. If running inside a specific directory is mandatory, use an administrator-approved wrapper script that changes directory and then calls `exec` or launches the Server.
4. If integrating the SDK at a lower level, set the directory through the process-creation API used by the transport; treat that as custom wiring rather than a guaranteed default property.

### 7.3. Wrapper Example on Linux/macOS

Create the script in an operator-managed location, such as `/opt/mcp/bin/start-orders-mcp.sh`:

```sh
#!/usr/bin/env sh
set -eu

cd /opt/mcp/orders
exec /usr/bin/java -jar ./orders-server.jar
```

After making the file executable, the Host can configure:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: /opt/mcp/bin/start-orders-mcp.sh
              args: []
```

The benefit of `exec` is replacing the shell process with Java, making stop signals and exit codes cleaner to manage. Never print "Starting..." messages to stdout from the script. For diagnostics, write logs to **stderr**.

This script is a **lesson template only**; operators must place it in an authorized location, set execute permissions, and verify paths before running.

### 7.4. Wrapper Example on Windows

When the Host runs on Windows, you can use a `start-orders-mcp.ps1` script placed at an administrator-managed path:

```powershell
$ErrorActionPreference = 'Stop'

Set-Location -LiteralPath 'C:\MCP\Orders'
& 'C:\Program Files\Java\jdk-21\bin\java.exe' -jar '.\orders-server.jar'
exit $LASTEXITCODE
```

On the Host, an example configuration:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: powershell.exe
              args:
                - "-NoProfile"
                - "-NonInteractive"
                - "-File"
                - 'C:\MCP\start-orders-mcp.ps1'
```

This illustrates **changing CWD before launching Java**. PowerShell execution policy, file permissions, resolving `powershell.exe`, and the JDK path must all be verified in the Host environment. Never use `Write-Host` or print logs to stdout in the script.

## 8. Combining Choices into a Complete Configuration

Suppose a Spring Boot Host uses Spring AI `ChatClient` and needs a STDIO MCP Server to look up orders. A practical decision table might look like:

| Decision | Recommended value | Rationale |
| --- | --- | --- |
| Server transport | STDIO | Local server managed by the Host, no HTTP port required. |
| Client starter | `spring-ai-starter-mcp-client` on a STDIO-capable release | Connects to and executes MCP tools. |
| `command` | `java` or absolute executable | Selects the exact runtime. |
| `args` | `["-jar", "/opt/mcp/orders-server.jar"]` | Passes two separate arguments. |
| `env` | Service URL, region, securely supplied credentials | Configures backend integration. |
| CWD | Consistent path or CWD-independent paths | Prevents relative-file errors. |
| Server logs | `stderr` | Keeps `stdout` compliant with MCP. |
| Execution privileges | Least-privilege OS account | Limits filesystem and network exposure. |

An **illustrative** Host configuration:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-Xmx256m"
                - "-jar"
                - "/opt/mcp/orders-server.jar"
                - "--spring.profiles.active=mcp"
              env:
                ORDERS_API_BASE_URL: "https://orders.internal.example"
                ORDERS_REGION: "ap-southeast"
```

To use tools from the MCP Server in `ChatClient`, the Host needs a bridge turning discovered MCP tools into `ToolCallback` instances. Depending on the starter version and Spring AI config, this may be autoconfigured or require explicitly registering a provider with `ChatClient`. **`ChatClient` is not the MCP Client**: `ChatClient` talks to the model; the MCP Client speaks the protocol with the Server.

With `ChatClient`, a successful tool call does not mean the Host should trust all returned data; always enforce authorization and treat tool output as input that may contain untrusted content.

## 9. Process Lifecycle: Starting, Monitoring, and Stopping

Even a valid `command`/`args`/`env`/`cwd` setup can hit issues when the Server starts or stops. Know the lifecycle states:

```mermaid
flowchart TD
    A[Host creates MCP Client] --> B[Spawn command + args + env + cwd]
    B --> C{Process launches?}
    C -->|No| X[Report spawn error: command / path / permissions]
    C -->|Yes| D[initialize via stdin]
    D --> E{Valid MCP response?}
    E -->|No| Y[Check stdout, crash, version, and timeout]
    E -->|Yes| F[Read capabilities / tools/list]
    F --> G[Execute tools/call]
    G --> H{Host closing or process failed?}
    H -->|Continue| G
    H -->|Terminate| I[Close streams and stop process via SDK]
```

During normal operation, the MCP Client can reuse one Server process across many tool calls depending on lifecycle config. Do not spawn a new process for **every token** or every reasoning step without a compelling reason.

When the Host shuts down, the application must close the MCP Client and let the SDK close stdin/stdout and stop the process; for custom integrations, enforce timeouts and child-process cleanup. If the Server exits unexpectedly, the Client must surface a connection error instead of trying to fabricate tool output.

For actions with side effects, losing a response does not prove the action did not occur. Never blindly retry a `tools/call` that creates or deletes data; design idempotency and status checks.

## 10. Testing with an MCP Client and JSON-RPC

### 10.1. Minimal Verification Flow

Before connecting a model, use an MCP Client or MCP testing tool supporting **STDIO** and the matching protocol version:

1. Provide the exact `command`, `args`, environment, and CWD the real Host will use.
2. Confirm the Server process starts with no stray banners/logs on stdout.
3. Send `initialize`; verify the Server's `protocolVersion` and `capabilities`.
4. Send `notifications/initialized` per the protocol, then `tools/list` if the Server advertises `tools`.
5. Inspect the name, description, and schema of `lookup` or the actual tool exposed by the Server.
6. Call `tools/call` with valid parameters, then test missing or wrongly typed parameters.
7. Test a missing env var, missing JAR, and wrong CWD; observe diagnostics and process cleanup.

An illustrative JSON-RPC initialize request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "stdio-test-client",
      "version": "1.0.0"
    }
  }
}
```

`2025-03-26` is an example protocol version, **not a claim that it is the latest**. Client and Server must negotiate a mutually supported version before proceeding.

Example tool call after successful initialization (using the **actual** tool name retrieved from `tools/list`):

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "lookup",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

Never guess `orders.lookup` or `lookup` without reading the Server's metadata. The tool name comes from the tool registration mechanism and may be customized per release.

### 10.2. Separating Protocol Errors from Business Errors

- If the Client fails to parse JSON-RPC: inspect stdout for logs/banners, stray bytes, or bad encoding.
- If `initialize` fails: check MCP version, closed connection, transport config, or process crash.
- If `tools/list` is empty: verify the tool is registered via `ToolCallbackProvider` and picked up by the starter.
- If `tools/call` returns `isError: true`: this may be a tool execution error, such as missing permissions or backend rejection; handle it differently from a process startup failure.
- If a write tool times out: inspect business state before retrying.

## 11. Troubleshooting Common Configuration Errors

| Symptom | Possible cause | How to inspect / fix |
| --- | --- | --- |
| `Cannot run program "java"` or similar | Host cannot find the executable on PATH. | Check the **Host process's** environment; use an exact Java path or adjust PATH. |
| `Unable to access jarfile` | Wrong JAR path, missing file, or no read permission. | Use an absolute path; check permissions and mounts on the Host machine. |
| `UnsupportedClassVersionError` | JAR compiled with a newer JDK than the runtime. | Pick a compatible Java version; verify which Java binary `command` actually runs. |
| Process runs but MCP Client reports parse error | Logs, banner, or `println` mixed into stdout. | Turn off the banner, route logs to stderr, and inspect startup/tool output. |
| Works manually, fails when spawned by Host | Different PATH, CWD, user account, profile, or environment. | Compare `command`, `args`, `env`, and CWD verbatim between both runs. |
| `FileNotFoundException: ./config/... ` | Relative path resolved from the wrong CWD. | Set the right CWD via SDK/wrapper or use an absolute path. |
| Server reports missing `ORDERS_API_TOKEN` | Env var not supplied or not inherited per Client config. | Check SDK env forwarding; inject the secret through a managed mechanism. |
| Server dies immediately at startup | Invalid JVM option, missing config, bean error, missing backend connection. | Check stderr and exit code; fix startup errors before calling tools. |
| `tools/list` missing expected tool | Tool not registered, different name, or missing callback bean. | Inspect `@Tool`, `ToolCallbackProvider`, and the actual returned list. |
| Host sees tool, but calls fail | Schema, permissions, credentials, or backend issue. | Analyze the `tools/call` error; verify input and authorization. |
| Client times out | Server hung, stdin/stdout pipe blocked, or slow backend. | Enforce timeouts and inspect I/O streams and tool latency. |
| Windows script refuses to run | Execution policy, file permissions, PowerShell/Java paths. | Verify organization execution policy and real filesystem paths. |

Never "fix" a STDIO bug by adding an arbitrary HTTP endpoint: if the Client is configured for STDIO, protocol traffic must still flow over stdin/stdout. Switching to HTTP requires compatible transports and starters **on both sides**.

## 12. Security When the Host Launches an MCP Server

Process configuration defines an **execution boundary**. When the Host launches an MCP Server, the child process can access resources matching its OS account permissions and supplied credentials.

Essential operational principles:

1. **Allow only trusted commands.** Never pass model-generated or externally sourced strings into `command` or `args` for execution.
2. **Restrict process privileges.** Run under an appropriate account with restricted filesystem, network, and secret access; use sandboxes/containers where deployment policies require them.
3. **Protect env vars and secrets.** Avoid committing tokens in YAML or writing them to logs. Pass only the variables the Server truly needs.
4. **Never let tool output escalate privileges.** The Host should treat tool/resource payloads as untrusted data to guard against prompt injection.
5. **Validate schemas and enforce permissions on the Server.** A valid tool call must still block callers from viewing or modifying unauthorized data.
6. **Avoid relying on ambiguous CWDs.** Use stable paths and guard against reading/writing files outside allowed boundaries.
7. **Manage process limits and resources.** Enforce timeouts, JVM/memory limits, error monitoring, and cleanup when the Host exits.
8. **Protect diagnostics.** Write logs to stderr or controlled sinks while masking secrets and personal data.

STDIO is a local transport, **not** an automatic authorization mechanism. Whether the Server runs on Java, Node, or any other runtime does not change this rule.

## 13. Hands-On Exercises

### Exercise 1: Fixing an Invalid Launch Config

Given the following Client configuration:

```yaml
connections:
  orders:
    command: "java -jar /opt/mcp/orders-server.jar"
    args: []
```

Fix it so `command` is solely the executable and `args` has exactly two elements. Then explain why the original might work in a shell yet fail when an SDK spawns the process directly.

**Hint:** `command: java`, `args: ["-jar", "/opt/mcp/orders-server.jar"]`.

### Exercise 2: Distinguishing JAR Path from CWD

The Host launches `/opt/mcp/orders-server.jar`, yet the Server tries to read `./config/orders.json`; the actual file lives at `/opt/mcp/config/orders.json`.

Explain why the file can still be missing even though the JAR exists. Propose two fixes: switching to an absolute path or setting the right working directory via an SDK setting or wrapper.

**Hint:** JAR location and CWD are two independent concepts.

### Exercise 3: Debugging Missing Credentials

The Server uses `ORDERS_API_TOKEN` to call an API, returning 401 when launched by the Host while succeeding from your personal terminal.

List the factors to compare across both environments: PATH, process account, `env`, environment inheritance rules, Spring profile, CWD, and process spawn timing. Never log the token to diagnose it.

### Exercise 4: Finding the Root Cause of a JSON-RPC Failure

The Server prints `Started Application in 2.1 seconds` to stdout before the `initialize` response. The Client reports a message parsing error. What should you change on the Server?

**Hint:** keep stdout strictly for MCP, route logging and diagnostics to stderr or disable console output, and turn off the banner. Never hack JSON-RPC parsing to "ignore" logs.

### Exercise 5: Designing a Complete Test Sequence

Design a test sequence from Host config to tool output: spawning the process, `initialize` handshake, `tools/list`, calling a tool with valid input, calling with missing input, testing a missing JAR, and shutting down the process. For each step, state whether a failure belongs to the **launch**, **protocol**, or **business** layer.

## 14. Summary of Key Concepts

In MCP STDIO, **`command` selects the executable; `args` passes individual arguments; `env` supplies process environment variables; CWD governs relative paths**. These are four independent settings that must match the exact runtime environment used by the Host to launch the Server. On the Spring AI side, the MCP Server exposes capabilities over the MCP contract; the MCP Client handles processes and protocol; `ChatClient` consumes results through tool callbacks.

A reliable configuration requires: existing executable and JAR, options in the right order, securely supplied env vars, intentional working directory, **clean stdout**, successful handshake, and authenticated/authorized tools. After configuring, always verify with a compatible MCP Client before introducing models and complex conversations into debugging.
