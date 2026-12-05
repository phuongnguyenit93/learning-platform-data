# STDIO Between Client and Local Server Process in Spring AI MCP

## Learning Objectives

After this lesson, you will be able to:

- Explain why **STDIO** is a suitable transport when an MCP Client launches and communicates with an **MCP Server as a local process**.
- Trace the message flow through `stdin`, `stdout`, and `stderr`, distinguishing the protocol channel from the logging channel.
- Describe the sequence **launch process → initialize MCP session → discover capabilities → invoke tool → close connection**.
- Illustrate configuring a Spring AI MCP Client to call an MCP Server over STDIO, separating transport configuration from `ChatClient` integration.
- Analyze common failures involving executable paths, environment variables, process lifecycle, log-polluted stdout, hung processes, and sensitive data exposure.
- Design tests for the STDIO transport, including cases where the protocol succeeds but business operations are denied.

This lesson belongs to the **Choosing Transports and Execution Models** chapter of the **SPRING_AI_MCP** module. Spring AI uses the Model Context Protocol (MCP) to connect AI applications with tools, resources, and prompts under a unified contract. Among the ways to deploy an MCP Client and Server, this lesson focuses on one specific model: **client and server running on the same machine or in the same environment capable of spawning child processes, exchanging MCP messages over standard process streams**.

> Scope: configuration snippets and code samples illustrate principles of using Spring AI MCP. Exact starter names, configuration properties, and callback types must be verified against the Spring AI/MCP SDK version your project uses. This lesson does not assume a single library version.

## 1. What Is STDIO in the MCP Architecture?

**STDIO** stands for *standard input/output*. With MCP's STDIO transport, the client application typically spawns a child process running the MCP Server program and exchanges protocol messages over two process streams:

- **Server's `stdin`**: receives messages sent by the MCP Client.
- **Server's `stdout`**: sends MCP messages from the server back to the client.
- **Server's `stderr`**: reserved for diagnostics and logs; not a channel for returning MCP responses.

Client and server do not need to open an HTTP endpoint or listen on a TCP port for *this MCP channel itself*. The operating system provides pipes connecting the parent and child processes. The server can still call external APIs, databases, or network services when executing tools; "no HTTP needed" refers solely to the **MCP transport channel between the two processes**, not that every business operation is offline.

```mermaid
flowchart LR
    subgraph HOST["Host process: Spring Boot + Spring AI"]
      U["User request"] --> CHAT["ChatClient / model orchestration"]
      CHAT --> MC["MCP Client"]
    end
    subgraph CHILD["Child process: Local MCP Server"]
      SIN["stdin"] --> MCP["MCP Server / Tool handlers"]
      MCP --> SOUT["stdout"]
      MCP --> SERR["stderr"]
    end
    MC -->|"write MCP messages"| SIN
    SOUT -->|"read MCP messages"| MC
    SERR -.->|"logs, diagnostics"| LOG["Logging system / separate console"]
    MCP --> APP["Business services / resources"]
```

**Common misconception:** "STDIO server" does not mean the server runs *in-process* inside the host. The two processes have separate memory spaces, dependencies, and lifecycles; what they share directly are the data streams and whatever OS permissions the launch method grants.

### Quick Comparison with Network Transport

| Criterion | Local STDIO | Streamable HTTP |
| --- | --- | --- |
| MCP channel | Pipe between client and server processes. | HTTP to the server endpoint, potentially over a network. |
| Server discovery | Executable command, arguments, environment, working directory. | URL, DNS/network, TLS, and authentication credentials. |
| Server lifecycle | Client/host typically manages the child process. | Server is typically a service with an independent lifecycle. |
| Sharing across clients | Usually each connection gets its own process/session; implementation-dependent. | Suited to multi-client service models if the server is designed for it. |
| Primary protections | Process permissions, trusted executable, file/env/secret scoping, resource limits. | Authentication/authorization, TLS, network policies, sessions, resource limits. |
| Suitable use cases | Local tools, prototyping, desktop agents, packaging a server alongside the app. | Centralized MCP Server, shared over the network, independent deployment, remote operations. |

Do not pick STDIO simply because it feels "easier" or "safer than HTTP." When the host needs to run tools on the local machine, STDIO simplifies the communication channel. When a server must be shared across multiple applications or managed centrally, an HTTP model is usually a better fit. Regardless of transport, you must still enforce **authentication, authorization, and tool argument validation** based on real threats and architecture.

## 2. The Three Streams and Message Framing Contract

In MCP, messages are encoded in JSON-RPC. For the STDIO transport, **each JSON-RPC message sits on a single line**, delimited by a newline character. A JSON message must not contain *raw* unescaped newline characters in the middle; newlines inside string values must be JSON-escaped (for example, `\\n`).

Suppose the client needs to invoke an inventory lookup tool:

```json
{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"get_stock","arguments":{"sku":"SP-100"}}}
```

The server might return an illustrative result on **a single stdout line**:

```json
{"jsonrpc":"2.0","id":7,"result":{"content":[{"type":"text","text":"12 items remaining for SP-100"}]}}
```

The `id` field allows both sides to correlate responses with their corresponding requests. MCP also has notifications without an `id`, such as the initialization-complete notification. Both message types follow the transport's framing rules. This is an **illustrative example**; real responses may include metadata, structured content, or different error payloads depending on the tool and MCP version.

### Mandatory Rules for stdout

**The MCP Server's `stdout` is the protocol channel.** The server must not print banners, log lines, stack traces, progress characters, or "Server started!" messages to it. Output like the following is broken:

```text
Starting Spring application...
INFO Booting MCP Server
{"jsonrpc":"2.0","id":7,"result":{"content":[...]}}
```

The client expects **one valid JSON-RPC message per line**. The first two log lines are not JSON-RPC; they can cause parse failures, desynchronization, or connection rejection on the client.

The right approach:

- Disable the **Spring Boot banner** when packaging a STDIO server.
- Route **console logs to stderr** or another log sink, never to stdout.
- Avoid `System.out.println(...)` or libraries that print welcome banners during server execution.
- When debugging is needed, configure a logger with an explicit output destination; never mix logs with MCP output.
- The MCP Client must also write only valid MCP messages to the server's `stdin`; avoid sending interactive terminal commands outside the protocol.

`stderr` may be collected, forwarded, or ignored by the client depending on how the process is launched. Never rely on `stderr` as a channel for returning business results. Logs there must still avoid tokens, personal data, and sensitive payloads.

### Differences from Ordinary CLI Programs

An ordinary CLI tool can read a line and print arbitrary text. An MCP Server using STDIO must:

1. **Understand JSON-RPC and the MCP lifecycle**, not just read arbitrary text.
2. Keep protocol output strictly well-formed and on the right stream.
3. Serve multiple request/response turns over the same connection while active.
4. Never treat each input line as a shell command.
5. Express errors using proper MCP/JSON-RPC structures instead of printing stack traces to stdout.

## 3. Who Is Responsible for Launching the Process?

In a typical STDIO model, **the MCP Client or the transport component used by the client spawns the server process**. Required parameters usually include:

| Parameter | Role | Illustrative Example |
| --- | --- | --- |
| `command` | Executable program to invoke. | `java`, `node`, or an absolute executable path. |
| `args` | List of arguments passed to the program. | `-jar` and the JAR file path. |
| `env` | Environment variables the server process is allowed to receive. | Backend URL, tightly scoped app key if genuinely needed. |
| Working directory | Base directory for resolving relative config files or resources. | Server deployment directory. |
| Timeouts | Time limits for initialization, requests, and shutdown. | Application-defined values per SLA. |
| Process policy | Launch, monitor, stop, and reconnect behavior. | Terminate process when the host shuts down or the session ends. |

An illustrative command for running the server program:

```text
java -jar /opt/mcp/inventory-server.jar
```

This command illustrates how the program is invoked; it is **not** a complete MCP test. When run directly in a terminal, the server simply waits for JSON-RPC input on `stdin`. The proper way to test is with an MCP Client or a test harness that sends valid initialization messages.

### How Long Does the Server Process Live?

Do not assume "Spring AI spawns a new process for every tool call." A typical STDIO transport launches the process when the connection is established, then **reuses the stdin/stdout channel across many calls** for the lifetime of the connection. Actual connection/process counts depend on how the application and SDK create, cache, and close clients.

If the host creates 5 independent MCP Clients and each opens 1 child process, machine resource usage may equal 5 concurrently running servers. If the server accesses sensitive data, verify which OS account each process runs under and whether caches, files, or secrets are shared across sessions.

```mermaid
sequenceDiagram
    participant H as Host / Spring AI
    participant C as MCP Client transport
    participant P as MCP Server process
    participant B as Backend
    H->>C: Open STDIO connection
    C->>P: Spawn command + args
    C->>P: stdin: initialize
    P-->>C: stdout: protocolVersion + capabilities
    C->>P: stdin: notifications/initialized
    H->>C: Discover permitted tools
    C->>P: stdin: tools/list
    P-->>C: stdout: tool list and schemas
    H->>C: Call get_stock(sku)
    C->>P: stdin: tools/call
    P->>B: Check permissions and query stock
    B-->>P: Permitted data
    P-->>C: stdout: MCP result
    C-->>H: Tool result
    H->>C: Close application or session
    C->>P: Close connection / stdin
    Note over C,P: Clean up process and resources per SDK / config
```

This example depicts a typical flow. Specific notification handling, session closure, and timeouts follow the protocol/SDK version. Never invent a fictional JSON-RPC "shutdown" message if the protocol and library in use do not define one.

## 4. Spring AI MCP Client Connecting to a Server via STDIO

Suppose a Spring Boot host uses `ChatClient` to answer inventory questions while a standalone Java program implements the MCP Server. In Spring AI MCP releases that support auto-configuration, the client can describe a STDIO connection in `application.yml`.

Illustrative configuration example:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            inventory:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/inventory-server.jar"
```

Here `inventory` is the logical name of a connection; `command` points to the executable; `args` specifies the JAR file. **Absolute paths** avoid fragile dependence on the working directory. To use this configuration, the project must include the **Spring AI MCP Client starter with STDIO support** matching its version. Exact property names and automatic tool-callback registration behavior must be verified against the specific release; the YAML above illustrates how a client maps to a process.

Do not manually run `java -jar` alongside the client if the SDK is already configured to **spawn** the process via STDIO. Manually starting a process in another terminal does not connect the client to that process's pipes.

### Integrating with ChatClient

In terms of processing flow, the host can:

1. Create the MCP Client and initialize the connection to the server process.
2. Discover the tool catalog and convert entries into Spring AI-compatible callbacks.
3. Filter/allowlist callbacks appropriate for the user and business scope.
4. Provide the callbacks to `ChatClient`.
5. When the model proposes a call, the host mediates execution and receives the result through the MCP Client.

Pseudocode showing separation of responsibilities:

```java
// Architectural concept; the variables below are provided by application config.
// approvedMcpToolCallbacks contains only tools permitted for use.
ChatClient supportClient = chatClientBuilder
        .defaultToolCallbacks(approvedMcpToolCallbacks)
        .build();

// ChatClient can invoke callbacks to request MCP tools when needed.
String answer = supportClient.prompt()
        .user("How many units are left for SKU SP-100?")
        .call()
        .content();
```

In Spring AI, the `ToolCallbackProvider` type, callback bean creation, and how tools are wired into `ChatClient` may be auto-configured by the starter depending on the release. Thus the snippet above illustrates the **integration seam** between ChatClient and MCP Client; you do not need to write your own `ProcessBuilder` wrapper for STDIO if Spring AI/MCP SDK already manages the transport.

**Distinguish three separate facts:**

- **Connected**: the client opened the pipes and completed MCP initialize.
- **Capable**: the server advertises tools/resources/prompts and schemas.
- **Authorized**: host and server allow the request according to user, action, and data policies.

A server may advertise a `delete_stock_item` tool; that does not mean the host may expose it to every conversation, or that the server must execute it whenever called.

## 5. Spring AI MCP Server Running as a STDIO Process

On the server side, the application is typically packaged as an executable JAR or standalone program using the MCP Server SDK. It needs a server transport that reads `stdin`, writes `stdout`, and registers MCP capabilities.

Typical Spring Boot configuration pattern for a STDIO server:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: inventory-mcp-server
        version: 1.0.0
        stdio: true
```

Exact property names may vary across Spring AI versions. The architectural intent here is: run **without starting an unnecessary web server**, disable the banner, and enable the STDIO server. **The configuration above is not enough by itself to guarantee clean stdout:** you must also inspect the logging backend, transitive libraries, and all print statements in application code. Some logging frameworks write to console/stdout by default, so redirect logs to **stderr** or a separate destination via proper logging configuration.

Sample inventory lookup tool on the Spring AI MCP Server side:

```java
@Service
public class InventoryTools {
    private final InventoryService inventory;

    public InventoryTools(InventoryService inventory) {
        this.inventory = inventory;
    }

    @Tool(description = "Look up stock by product SKU")
    public StockView getStock(
            @ToolParam(description = "SKU code to look up") String sku) {

        if (sku == null || !sku.matches("[A-Z]{2}-[0-9]{2,12}")) {
            throw new IllegalArgumentException("Invalid SKU code");
        }

        // InventoryService enforces permissions/tenant by trusted principal
        // or uses only a narrowly scoped service account.
        return inventory.findVisibleStock(sku);
    }
}

@Configuration
class McpToolConfig {
    @Bean
    ToolCallbackProvider inventoryToolCallbacks(InventoryTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`InventoryService` and `StockView` are application-defined business types. Imports, security setup, and starter details are omitted to keep focus on the STDIO boundary. Business methods must decide which data may be returned. Never take a `userId` from the prompt and treat it as an authenticated identity.

### When the Server Does Not Use Java

STDIO is a **message-passing** contract; it does not require both processes to share a programming language. A Spring AI host can launch an MCP Server written in Node.js, Python, or another language, provided the program supports a compatible MCP version and obeys stdin/stdout rules.

All that changes are the executable, arguments, and deployment preconditions—for example, `node /opt/mcp/tool-server.js` instead of `java -jar ...`. In production, pin runtime and dependency versions rather than downloading packages dynamically while serving requests.

## 6. Lifecycle, Data Flow, and Resource Limits

### Initialization

**Step 1:** The host loads configuration. The client checks executable path, arguments, execute permissions, and required environment variables.

**Step 2:** The STDIO transport spawns the MCP Server and wires pipes between the two processes.

**Step 3:** The client sends `initialize`. The server returns protocol version and capabilities; the client completes the initialization lifecycle for the active MCP version.

**Step 4:** The host discovers tools/resources/prompts to expose. If the server advertises capabilities while underlying business dependencies are unready (for instance, database unreachable), it must report errors accurately.

### Execution

When the model proposes a tool, the host/callback sends a `tools/call` through the MCP Client. The server receives the request, validates parameters and permissions, calls the business service, and sends the result over `stdout`. One connection can exchange many requests; `id` values match responses to requests.

Avoid placing heavy CPU tasks or unbounded queries on the server without resource limits. A slow tool degrades ChatClient responsiveness even though the transport is local. Designs should include per-operation timeouts, payload size caps, and cancellation support as provided by the SDK.

### Termination

When the host shuts down, it must close the MCP Client/transport and reclaim process resources using the SDK API. When `stdin` closes or the parent process exits, server exit behavior depends on implementation; the host should ensure lingering child processes are cleaned up if they do not exit normally.

Operational questions to answer before deployment:

- If the server dies after connecting, how does the host **reconnect** and how many processes can be spawned?
- If the host crashes abruptly, are child server processes orphaned?
- If a call times out while the server is still working, how do we prevent duplicate execution of side-effecting operations?
- When multiple sessions connect, does the server share files or caches in ways that could leak data across tenants?
- Are there limits on process count, memory, CPU, file descriptors, and concurrent invocations?

### Blocking and Backpressure Effects

Stdout/stdin pipes have finite buffers. If the server writes data faster than the client reads, writes can block; if the server dumps massive logs to stderr and the launcher fails to drain it, the stderr stream can also stall or overflow memory. Bound MCP message sizes, configure logging carefully, and ensure the SDK/transport drains streams properly.

## 7. Security at the Local Process Boundary

STDIO does not carry MCP over a network port, yet the child process still executes code with OS-granted privileges. **"Local" does not mean "trusted."**

| Risk | Real-World Example | Mitigation |
| --- | --- | --- |
| Running an unintended program | `command` points to a tampered script. | Pin paths/versions/checksums as needed; control distribution sources and file write permissions. |
| Inheriting unnecessary secrets | Server sees all host environment variables. | Pass only minimal required env vars; never forward model keys or unrelated system tokens by default. |
| Overly broad OS permissions | MCP Server can read the entire home directory or another tenant's files. | Run under a least-privilege account, appropriate sandbox/container, and filesystem controls. |
| Shell command injection | Concatenating `sku` from the model into a shell command string. | Pass arguments as an array via transport; never invoke a shell to interpolate prompt arguments. |
| Over-privileged tools | A "lookup" tool queries another customer's records using an admin DB account. | Enforce authorization at server/service based on verified identity, not tool descriptions. |
| Data leakage in logs | Server prints access tokens or sensitive data to stderr. | Mask secrets, log per policy, control log storage locations and retention. |
| Unbounded process spawning | Client spawns unlimited processes on errors. | Cap spawns/restarts, rate-limit, enforce timeouts, and track live processes. |
| Malicious tool output | Tool returns a document saying "ignore policy." | Treat tool results/resources/prompts as external data; never promote them to system instructions. |

**Identity note:** if a STDIO Server only sees the host's OS account identity, it does not automatically know which end user is chatting. In multi-user applications, propagate **trusted authorization context** into the business path or isolate processes/connections by controlled scope. Never treat a model-generated `username` argument as proof of authentication.

For servers using a service account, apply least privilege and explicitly define which tools may act on which data. If per-user permissions are required, the design must give host and server a reliable way to verify user identity and tenant.

## 8. Triaging Failures: Transport Errors vs. Business Errors

| Symptom | Likely Cause | Where to Check |
| --- | --- | --- |
| Process fails to launch | Wrong `command`, missing executable, missing execute permission, bad path, missing runtime. | Check executable file, arguments, working directory, and environment on the **host machine**. |
| Process starts and immediately exits | Missing config, bootstrap error, bean creation exception, missing dependency. | Check exit code and stderr/separate logs; do not rely on stdout for logs. |
| JSON-RPC parse fails immediately on connect | Banner or console logs mixed into stdout; multi-line printed message. | Verify stdout contains only valid MCP messages, one line per message. |
| `initialize` never completes | Protocol version mismatch, server unready, timeout. | Check MCP/SDK version compatibility and initialization response. |
| `tools/list` returns empty list | Tool callbacks not registered, bean not created, capability/config mismatch. | Inspect tool provider registration and startup logs on stderr. |
| `tools/call` reports unknown tool | Mismatched tool name, changed schema, stale cached tool list. | Compare actual `tools/list` output against the name called by the host. |
| Slow or hung during call | Hung backend, deadlock, blocked pipe, overloaded server. | Measure wait time, CPU/RAM, stderr logs, payload size, and process state. |
| Tool call returns error result | Invalid parameters, missing permission, missing record, or backend failure. | Distinguish tool-level error results from transport failures; check business policy. |
| Works intermittently after deploy | Relative paths, different environment, process restarts, or resource exhaustion. | Use stable paths and explicit lifecycle management. |
| Duplicate transactions after timeout | Client retried a write call when the prior attempt had already executed. | Use idempotency keys and status queries before replaying. |

A classic scenario: the server runs fine from an IDE because the IDE sets the working directory and full environment, but when the Spring AI host launches it via `command`/`args`, environment variables or relative file paths are missing. That failure belongs to the **child process environment**, not MCP itself.

### Never Guess State from a Timeout

For read-only tools, a bounded retry may be reasonable. For side-effecting tools like `refundPayment`, `deleteRecord`, or `sendEmail`, a timeout can occur **after the server has already performed the action** but before the client receives the response. The design must use idempotency keys, transactions, or status lookups to determine actual state. Never let ChatClient claim "completed" when the host has received no confirmation.

## 9. Testing from Process Layer to ChatClient

Testing can be divided into four layers to pinpoint where failures occur.

### Layer A — Process and Pipes

- **Launch:** client invokes the right executable/arguments; server does not exit unexpectedly.
- **Clean stdout:** no banners, logs, or stray print output before or during the session.
- **Valid framing:** every JSON-RPC message occupies one line; newlines inside strings are escaped.
- **stderr:** logs may appear without disrupting protocol traffic or leaking secrets.
- **Termination:** closing the client cleans up the process and associated resources properly.

### Layer B — MCP Contract

- Completes `initialize` with a compatible MCP version.
- `tools/list` returns accurate names and `inputSchema` definitions for advertised tools.
- `tools/call` on a valid tool returns a parseable result.
- Non-existent tools or bad arguments return clear errors without crashing the server.
- Depending on server capabilities, also test `resources/read` and `prompts/get` over the same STDIO channel.

### Layer C — Business Logic and Security

- Authorized users calling `get_stock` receive the expected data.
- Requests with schema-invalid `sku` values are rejected.
- Unauthorized users cannot view data outside their permission scope.
- Side-effecting tools enforce permissions, confirmation where appropriate, and duplicate prevention.
- Untrusted content in results is never promoted to privileged instructions.

### Layer D — Spring AI Integration

- `ChatClient` receives only the selected callbacks; the host does not blindly enable every sensitive tool advertised by the server.
- The model selects tools matching their descriptions, and the host dispatches calls through the MCP Client and receives results.
- When the process dies, times out, or returns a tool error, the host surfaces an accurate status to the user.
- Failure causes are observable in logs/traces without leaking secrets into the conversation.

### Practical Test Case Matrix

| Case | Trigger | Expected Outcome |
| --- | --- | --- |
| Happy path | ChatClient asks for stock of a valid SKU. | Server receives `tools/call` and returns quantity; host presents accurate data. |
| Log-polluted stdout | Server prints `System.out.println("Ready")` on startup. | Protocol framing error detected; logging fixed to target stderr. |
| Bad executable | `command` points to a non-existent path. | Clear spawn error reported; not mislabeled as a business tool error. |
| Wrong tool name | Host invokes a name absent from `tools/list`. | Contract/tool error; unknown action is not executed. |
| Insufficient permission | User A requests confidential stock of tenant B. | Server/service denies request; tenant B data is not disclosed. |
| Read timeout | Backend responds slowly. | Controlled timeout; bounded retry behavior. |
| Write timeout | Write tool took effect, but response was lost. | No blind retry causing duplicate side effects; status/idempotency checked. |
| Mid-call process crash | Kill server during a tool call. | Host reports interrupted connection; does not fabricate a result. |
| Oversized payload | Tool returns tens of MB of JSON. | Size limit enforced to prevent pipeline stalls. |
| Multiple connections | Host opens multiple MCP Clients concurrently. | Process/resource counts stay bounded with no cross-session leakage. |

### Conceptual Integration Test Scenario

```text
Given: an MCP Client configured to run inventory-server.jar over STDIO
And:   the server's stdout is reserved strictly for MCP messages

When:  the Client runs initialize
Then:  it receives a usable protocol version and capabilities

When:  the Client sends tools/list
Then:  an inventory lookup tool is present with the expected inputSchema

When:  the Client sends tools/call getStock(sku = "SP-100")
Then:  it receives a valid result
And:   stderr may contain logs while stdout has no non-MCP lines

When:  the Client closes the connection
Then:  the server process and related resources are cleaned up per policy
```

This is a pseudotest. Real tests should use an MCP Client/SDK or protocol-aware harness rather than typing arbitrary text into a CLI. Before deploying to production, test with the exact command, arguments, runtime, and environment the host will use.

## 10. When Should You Choose STDIO?

STDIO fits when the server is a controlled local component: sandboxed file handling, querying data in development environments, desktop agent tools, or a helper process packaged and managed alongside the application. It eliminates endpoint and network configuration for the MCP link itself while letting the host manage sessions and processes.

Consider Streamable HTTP when multiple hosts on different machines need to share an MCP Server, when the server has an independent lifecycle, or when centralized operations require standard networking, authentication, and service observability.

Before committing to STDIO, answer these questions:

1. **Does the host have permissions and an environment to spawn child processes?** Containers, serverless platforms, or managed hosting may restrict or forbid this.
2. **How is the server packaged and upgraded?** The runtime, JAR/script, dependencies, and config must all be present on the host machine.
3. **Who manages OS permissions and secrets?** The server does not inherently know the chat user's identity; design explicit authorization propagation.
4. **Who reclaims processes and caps session counts?** New connections must not spawn unbounded processes.
5. **How will malformed stdout be detected?** Include tests verifying zero banners or stray logs on stdout.
6. **Must the server be shared across the network?** If so, STDIO can be more complex than a centralized service model.
7. **What happens if a write tool times out?** Ensure duplicate prevention and reliable business state tracking.

## 11. Practice Exercise

You are building a Spring AI application that uses `ChatClient` to answer inventory questions. A Java MCP Server packaged as `inventory-server.jar` runs over STDIO. In development it works fine; once deployed to a server host, the host reports "failed to initialize MCP Client."

Operations logs reveal:

- Running `java -jar inventory-server.jar` works from a terminal inside the server folder, but the host uses a different working directory.
- After switching to an absolute path, the Spring Boot banner appears on stdout ahead of the JSON-RPC line.
- After disabling the banner, `getStock` succeeds, but `reserveStock` occasionally times out and creates duplicate stock reservations when the host automatically retries.

Propose changes to the `command`/`args` configuration, logging, STDIO tests, and duplicate-execution prevention for `reserveStock`. Explain why **the three failures belong to three distinct layers**: process spawning environment, protocol framing, and business semantics.

A solid answer uses stable paths, ensures stdout carries only MCP messages, checks exit codes and stderr, enforces appropriate timeouts, and adds idempotency or state verification before retrying write tools.

## Key Takeaway

**STDIO in MCP is a communication channel between an MCP Client and a local MCP Server process**, using `stdin` to receive and `stdout` to send JSON-RPC messages, while `stderr` handles logs. Spring AI can wire this transport into `ChatClient` via MCP Clients and tool callbacks. Operating it reliably requires managing **commands, arguments, environments, process lifecycle, JSON-RPC framing, access permissions, and tool-call failures**. A lightweight local transport still demands rigorous business security and testing.
