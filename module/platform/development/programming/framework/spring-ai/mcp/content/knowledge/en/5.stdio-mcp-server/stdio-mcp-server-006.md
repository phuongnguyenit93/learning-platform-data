# Separating Logs from stdout to Preserve the STDIO Message Stream

> **Chapter:** Building Your First MCP Server over STDIO  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI helps build MCP Servers and MCP Clients so AI applications can use tools, resources, and prompts over the MCP contract. With the STDIO transport, a single misconfigured logger can break JSON-RPC communication even when your Java tool and `ChatClient` are written properly.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the distinct roles of `stdin`, `stdout`, and `stderr` in an MCP Server using the STDIO transport.
2. Identify sources of non-protocol output: `System.out.println`, Spring Boot banners, console loggers, third-party libraries, and launch scripts.
3. Configure Spring Boot / Logback so **application logs go to `stderr`**, while **`stdout` carries only MCP messages**.
4. Verify stdout cleanliness during server startup, tool calls, error conditions, and shutdown.
5. Distinguish JSON-RPC errors, tool execution errors, and diagnostic logs without breaking the client/server contract.

## 1. Why Is stdout a Protocol Channel and Not a Log Console?

When using MCP over **STDIO**, the MCP Client typically launches the MCP Server as a child process and communicates over the operating system's standard streams:

| Stream | Direction from the MCP Server's perspective | Purpose |
| --- | --- | --- |
| `stdin` (standard input) | **Inbound** | Receives JSON-RPC requests and notifications from the client |
| `stdout` (standard output) | **Outbound** | Sends valid JSON-RPC responses, requests, or notifications to the client |
| `stderr` (standard error) | **Outbound** | Writes logs, diagnostic messages, and process errors; client can collect them separately |

~~~mermaid
flowchart LR
    C["MCP Client<br/>e.g. Spring AI app"] -->|"server stdin<br/>JSON-RPC"| S["MCP Server<br/>Spring Boot"]
    S -->|"server stdout<br/>JSON-RPC"| C
    S -->|"server stderr<br/>diagnostic logs"| L["Console or logging system"]
~~~

In MCP's STDIO transport, every message is encoded as **UTF-8 JSON-RPC**, typically **one JSON object per line**. Newlines delimit messages; newline characters inside JSON string values must be properly escaped.

The client reads stdout expecting every line there to be a parseable MCP message. If the server writes arbitrary text to stdout, the client may misread that line as a protocol message and fail.

Example of an **invalid stdout stream**:

~~~text
Starting Spring Boot application...
2026-11-28 08:10:12 INFO  com.example.Server - Server started
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"demo","version":"1.0.0"}}}
~~~

The first two lines are logs/banner, **not JSON-RPC messages**. A strict client may report a parse error, refuse initialization, or terminate the process. Having a valid JSON line at the end **does not fix** the two noisy lines preceding it.

By contrast, logs on **stderr** can be emitted during normal exchanges without corrupting what the client receives on stdout:

~~~text
stdout:
{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}

stderr:
2026-11-28 08:10:12 INFO  c.e.mcp.ToolRegistry - Published 0 tools
~~~

The two sections above illustrate **two separate streams**, not content to concatenate into the same file or pipe.

## 2. The Invariant Rule of STDIO MCP Servers

**Rule:** Throughout the entire lifecycle of the MCP Server process, **stdout is reserved exclusively for transport JSON-RPC**.

To uphold this rule:

- Never use `System.out.print/println/printf` for startup messages, debug output, tool status, or stack traces.
- Never let a default console logger write logs to stdout.
- Disable the Spring Boot startup banner or ensure it never appears on stdout.
- Never let shell scripts, wrappers, launchers, or third-party libraries print notices, progress bars, or banners to stdout.
- Never merge stderr into stdout with `2>&1` while stdout is used by an MCP Client as the protocol channel.
- Never write JSON-RPC to stdout manually from a Java tool when the transport/SDK owns the stream; let the MCP SDK manage encoding, line framing, and responses.
- When tracing is needed, write to stderr or an appropriate logging system, and mask sensitive data.

**Common pitfall:** `System.err.println` and loggers routed to stderr **are allowed** for diagnostics, but they are not a mechanism for returning tool results to the client. Business results and errors must still go through the MCP/Spring AI APIs so they are framed per the contract.

## 3. Common Sources That Pollute stdout

| Source | Example | How to handle |
| --- | --- | --- |
| Application code | `System.out.println("Tool executed")` | Use a `Logger` configured to write to stderr |
| Spring Boot banner | ASCII banner or startup line | Disable the banner in STDIO configuration |
| Logback console appender | Default `ConsoleAppender` usually uses `System.out` | Set `target` to `System.err` |
| Third-party libraries | Printing banners/diagnostics directly to stdout | Adjust library config or eliminate noisy print paths |
| Uncaught errors | Stack traces printed to stdout by custom code | Log errors to stderr and report failures over the protocol |
| Startup shell scripts | `echo "Starting..."` before invoking Java | Remove stdout `echo` lines or redirect them to stderr |
| Monitoring tools | Progress bars, debug agents, wrappers | Suppress noisy output or redirect streams |
| Wrong redirection | `2>&1` | Keep stdout/stderr independent when the MCP Client attaches pipes |

A frequent source of confusion is running the server directly in a terminal and seeing logs and JSON interleaved. A terminal can **display both stdout and stderr on the same screen**, even when they are actually two separate streams. Therefore, **looking at the terminal screen is not enough to conclude** stdout is polluted; verify the two streams using independent redirection.

## 4. Spring Boot Configuration for MCP STDIO

Assume the Spring Boot application uses the MCP Server starter appropriate for your project's Spring AI version. For Spring AI versions providing `spring.ai.mcp.server.stdio`, an illustrative config is:

~~~yaml
# application.yml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        enabled: true
        stdio: true
        name: orders-stdio-server
        version: 1.0.0
~~~

Meaning:

- `web-application-type: none` avoids starting a web server when the app only needs a STDIO MCP process.
- `banner-mode: "off"` turns off the Spring Boot startup banner, preventing non-protocol text from entering stdout.
- `stdio: true` enables the STDIO MCP Server mode in starter lines supporting this property.
- `enabled`, `name`, and `version` configure server state and identity as supported by your Spring AI release.

**Version note:** starter names and server/transport properties may change across Spring AI releases. Verify configuration from the documentation and metadata of **your exact dependency version** in the project. This lesson focuses on the invariant principle: regardless of how transport is configured, when using STDIO, stdout must remain strictly for protocol messages.

Turning off the banner alone **is not enough**. Spring Boot and application libraries can still write console logs to stdout.

## 5. Redirecting Logback Console Logging to stderr

Spring Boot normally uses Logback with its default logging setup. Place `src/main/resources/logback-spring.xml` (or use your app's equivalent logging configuration) so the console logger writes to `System.err`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <appender name="STDERR"
              class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>
                %d{yyyy-MM-dd HH:mm:ss.SSS} %-5level [%thread] %logger{36} - %msg%n
            </pattern>
            <charset>UTF-8</charset>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
~~~

A similar configuration can select `WARN` or `ERROR` for production if `INFO` produces too much volume. Choose log levels suited to operational and diagnostic needs.

### 5.1. Why Is This Configuration Safer Than the Default Console?

`ConsoleAppender` supports `target` values `System.out` or `System.err`; if unspecified, console output can write to stdout. By setting `target=System.err`, Logback calls such as `logger.info(...)` and `logger.error(...)` are routed to the stderr stream.

Inspect **every active appender**, especially when the app already has other logging config files, environment profiles, or dependencies creating their own loggers. Even a single appender still pointing to stdout can break the MCP transport.

If the project uses Log4j2 or another logging library, configure its stderr target via the equivalent mechanism. `logback-spring.xml` only takes effect when Logback is actually the active logging backend.

### 5.2. Alternative Options

You can send logs to files or a monitoring service when long-term retention is needed. However, a file appender is not an automatic fix if **a stdout appender is still active**. Ensure none of the concurrently active appenders emit diagnostic lines to stdout.

Also, never hide all errors by raising log thresholds until diagnostics become impossible. Fix the log destination first, then tune verbosity and observability.

## 6. Java Code: Use Logger, Never Print to System.out

Example Java tool handling order status:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    private static final Logger log =
            LoggerFactory.getLogger(OrderTools.class);

    @Tool(
        name = "get_order_status",
        description = "Look up order status by order ID."
    )
    public String getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {

        log.info("Looking up status for order {}", orderId);

        // Illustrative example; a real system will call a business service.
        return "Order " + orderId + " is out for delivery.";
    }
}
~~~

This tool must be registered with the MCP Server using the API/configuration matching your Spring AI version. When a client calls `tools/call`, the `return` value is the **business result** that the MCP library wraps into the response; `log.info(...)` goes through Logback and is written to stderr per the configuration above.

Never write:

~~~java
// WRONG for MCP STDIO:
System.out.println("Looking up order " + orderId);
System.out.println("Found order status");
~~~

Those two lines will interleave with the JSON-RPC messages the client is reading.

If you need to log an error for diagnostics:

~~~java
try {
    // Call the real business service.
} catch (RuntimeException ex) {
    log.error("Failed to query order status", ex);
    // After logging, handle/return the error per the app's tool contract.
    throw ex;
}
~~~

This second snippet highlights **how to log**, not a blanket policy to rethrow every exception. Depending on your business rules and Spring AI integration, you may want to map errors into structured tool results and avoid exposing stack traces to the model. Whichever approach you pick, never call `printStackTrace(System.out)`.

### 6.1. Do Not Confuse JSON-RPC Responses with Logs

When a tool call succeeds, the client may receive:

~~~json
{
  "jsonrpc": "2.0",
  "id": 8,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order DH-108 is out for delivery."
      }
    ],
    "isError": false
  }
}
~~~

When a request is invalid at the protocol layer, the result may be an `error` response. When tool execution fails, the tool contract may represent the error via `result.isError: true` and an appropriate payload.

Both belong to **the JSON-RPC stream on stdout** managed by the MCP SDK. Detailed exception diagnostics belong on **stderr**. Never replace an MCP response with plain text lines on stdout because the client has no way to correlate them with the request `id`.

## 7. Launching the STDIO Process Properly

An MCP Client normally invokes the server program as a child process; conceptual configuration example:

~~~json
{
  "mcpServers": {
    "orders": {
      "command": "java",
      "args": [
        "-jar",
        "/opt/apps/orders-mcp-server.jar"
      ]
    }
  }
}
~~~

This is an **example configuration format of a specific MCP Client app**, not a universal schema mandated by the MCP specification. Key names and how environment variables are passed depend on your MCP Client.

In this model:

1. The client launches the `java` process.
2. The client writes JSON-RPC to the server's **stdin**.
3. The client reads JSON-RPC from the server's **stdout**.
4. The client may read/log **stderr** or let the OS collect it separately.
5. When the client stops or closes the connection, the server should exit cleanly according to the implemented transport lifecycle.

If launching from a shell script, avoid printing startup status to stdout:

~~~sh
#!/bin/sh
# If needed, this message goes to stderr.
printf '%s\n' 'Launching MCP server' >&2

# exec replaces the shell wrapper with the Java process.
exec java -jar /opt/apps/orders-mcp-server.jar
~~~

An incorrect script:

~~~sh
#!/bin/sh
echo "Starting MCP server..."   # pollutes stdout
java -jar /opt/apps/orders-mcp-server.jar
~~~

**Strictly avoid `2>&1` in a STDIO client/server launch path.** That redirection merges stderr into stdout, causing even properly configured loggers to corrupt the protocol channel.

### 7.1. Running Inside a Container

With containers, stdout and stderr remain two separate streams collected by the container runtime. However, if an MCP Client communicates over STDIO with a server process inside a container, protocol output must pass intact to the client while logs remain on stderr or an independent logging channel.

Never assume `docker logs` shows "pure stdout": many log viewers combine both stdout and stderr when displaying output. Measure the exact stream the client actually reads.

## 8. Verifying Logs Do Not Leak into stdout

### 8.1. Measuring Each Stream Separately

When diagnosing, you can redirect the two streams into separate files **during an isolated test run**.

Linux/macOS:

~~~bash
java -jar orders-mcp-server.jar 1>protocol.stdout 2>diagnostics.stderr
~~~

Windows Command Prompt:

~~~bat
java -jar orders-mcp-server.jar 1>protocol.stdout 2>diagnostics.stderr
~~~

`1>` is stdout and `2>` is stderr. On Windows, `cmd.exe` is helpful for observing native process redirection cleanly; some redirection operators in Windows PowerShell 5.1 may handle native output encoding unexpectedly.

**Limitation of this check:** without an MCP Client sending requests to stdin, the server may simply wait or exit on EOF. Thus, an empty `protocol.stdout` file in this run does not prove the server returns valid responses. You still need a test with a real MCP Client performing `initialize` and tool calls.

Still, this test is very effective for catching **banners or logs emitted at startup**, before any request arrives.

### 8.2. End-to-End Testing with an MCP Client

Use a real STDIO client to:

1. Launch the MCP Server with `java -jar ...` and logging routed to stderr.
2. Send an `initialize` request with a suitable `protocolVersion`, confirming the response matches `id` and capability negotiation succeeds.
3. Send `notifications/initialized` per the MCP lifecycle.
4. Send `tools/list` and inspect the published tools list.
5. Send `tools/call` with valid arguments, then invalid arguments, then a business error case.
6. While requests are running, enable an appropriate log level to verify diagnostic messages appear **only in stderr**.
7. Stop the process and verify shutdown logs or stack traces, if any, still do not write to stdout.

### 8.3. Criteria for Inspecting stdout Data

For every line actually received on stdout:

- Can be decoded as UTF-8 and parsed as **one** JSON message.
- Content is a valid JSON-RPC message for the active MCP/transport version: includes `jsonrpc: "2.0"` and valid request, response, or notification structure.
- Responses match the request's `id`; no banners, `INFO`, `WARN`, stack traces, or debug text appear.
- No terminal color escape codes, progress bars, or unexpected control characters appear inside messages.
- A tool call emitting logs to stderr **adds zero plain-text lines** to stdout.

In documentation examples, JSON is formatted across multiple lines for readability. On a real STDIO channel, each message is encoded as **a single JSON line**; never emit multi-line pretty-printed JSON that would trick a client into treating each line as a separate message.

### 8.4. Recommended Regression Tests

| Scenario | What to observe |
| --- | --- |
| Normal startup | stdout has no Spring Boot banner or startup logs |
| Successful tool call | Valid MCP contract result; logs, if any, appear only on stderr |
| Tool business error | Client receives contract-compliant result/error; no stack trace leaks to stdout |
| Invalid tool parameters | Client receives structured error with no interleaved diagnostic text |
| Concurrent calls | Each response matches its `id`; interleaved logs appear only on stderr |
| Server startup failure | stderr captures diagnostics; stdout contains no raw stack traces |
| Application shutdown | Shutdown messages, if any, never enter stdout |
| Running via wrapper/container | Wrapper adds no `echo` and does not merge stderr into stdout |

Do not just verify "no logs appeared" in a run with the log threshold cranked too high; intentionally emit **at least one log line** and confirm it lands on the right stream.

## 9. Handling Clients Reporting Unreadable JSON-RPC

A systematic diagnostic workflow:

~~~mermaid
flowchart TD
    A["STDIO Client reports parse / handshake error"] --> B["Capture stdout and stderr separately"]
    B --> C{"Does stdout contain banners or logs?"}
    C -- "Yes" --> D["Fix println, banner, appender, wrapper"]
    D --> E["Re-run initialize / tools/list"]
    C -- "No" --> F{"Are JSON-RPC encoding and line framing valid?"}
    F -- "No" --> G["Check BOM/SDK/transport and stdout writers"]
    G --> E
    F -- "Yes" --> H["Check protocolVersion, capabilities, and MCP lifecycle"]
    H --> E
    E --> I{"Client exchange succeeds?"}
    I -- "Not yet" --> B
    I -- "Yes" --> J["Add regression tests"]
~~~

Specific questions:

**1. Client reports "Unexpected token S in JSON".**  
Check whether stdout starts with `Starting...` or `Spring Boot...`. If so, disable the banner and redirect loggers/wrappers to stderr.

**2. Logback is already pointed at stderr, yet the client still fails.**  
Search for `System.out.println` in your code and third-party libraries/agents/wrappers. Logback cannot automatically intercept writes made directly to `System.out`.

**3. WARN/ERROR logs appear during a tool call, yet JSON-RPC remains valid.**  
That can be completely normal: logs on stderr do not corrupt stdout. Inspect the business error inside the JSON-RPC response and handle it according to the tool contract.

**4. The terminal shows logs and JSON mixed together, yet the client runs fine.**  
Not enough evidence of a bug. Terminals usually display both stdout and stderr together; split the streams to verify.

**5. Redirected stderr already, yet the application does not respond.**  
Check whether `stdin` is still attached to the client, negotiated MCP version, timeouts, transport configuration, and whether the server actually started. Not every hang is caused by logging.

**6. Changed logging, yet the client still fails to initialize.**  
Isolate Spring AI BOM versions, dependencies, permissions, MCP protocol, and transport issues. Do not assume the logger is still broken once stdout is verified clean.

## 10. Security and Observability

Logs can contain sensitive data. Even with stderr isolated from stdout, you still need to:

- Never log access tokens, API keys, auth headers, or full personal data.
- Log only fields needed for diagnostics: MCP method, tool name, `request id` (if applicable), latency, and error codes; mask sensitive `arguments` values.
- Choose a stderr storage location appropriate for your environment, with proper access controls and retention policies.
- Keep tool results in the valid MCP API so `ChatClient` and the model can consume them; logs are not a feedback channel to the model.
- For tools with side effects, store business audit trails through a proper audit mechanism. Stderr logs aid debugging; they do not replace authorization checks or duplicate-execution guards.

Note: Spring AI BOM manages library versions. It does not guarantee Logback is pointed at `System.err`, nor can it stop external code from calling `System.out.println`. The "stdout strictly for protocol" rule must be re-verified whenever you change starters, logging backends, Java versions, wrappers, or deployment environments.

## 11. Practice: Fixing an MCP Server Polluting stdout

**Scenario:** An MCP Server providing `get_order_status` runs over STDIO. The MCP Client fails initialization because the app prints the startup banner and INFO logs to stdout. Even after fixing the logger, the tool still contains a `System.out.println` call.

### Tasks

1. Verify the application uses the right Spring AI MCP Server starter and STDIO config for your chosen version.
2. Set `spring.main.banner-mode: "off"`; consider `web-application-type: none` for a STDIO-only process.
3. Configure Logback's `ConsoleAppender` to target `System.err`, and inspect all other appenders.
4. Replace `System.out.println` inside the tool with an SLF4J Logger; return the tool's result via `return` or the MCP response API.
5. Run a test redirecting stdout and stderr into separate files and confirm startup logs go to the right stream.
6. Use a real MCP Client to send `initialize`, `tools/list`, and `tools/call`; deliberately trigger an INFO log and a business error.
7. Verify stdout contains only valid JSON-RPC while stderr contains the expected logs; also test server shutdown and running through the actual launcher.

**Pass criteria:** Client completes initialization and invokes tools; every stdout message parses cleanly per the MCP contract; diagnostic logs never appear in stdout; tool errors are returned via protocol mechanisms rather than plain text printed to stdout.

## 12. Self-Check Questions

**Question 1.** In MCP STDIO, what is `stdout` used for?  
**Answer:** Carrying JSON-RPC messages from the MCP Server to the MCP Client. Never use it to print logs or banners.

**Question 2.** Why is `logging.level.root=ERROR` not enough to solve the problem?  
**Answer:** It only reduces logger output; banners, `System.out.println`, and library/wrapper output can still pollute stdout.

**Question 3.** What `target` must Logback's console appender set?  
**Answer:** `System.err` to route console logs to stderr.

**Question 4.** Why must you avoid `2>&1` when an MCP Client reads stdout?  
**Answer:** Because it merges stderr into stdout, turning logs into data the client attempts to parse as JSON-RPC.

**Question 5.** If a terminal shows logs mixed with JSON-RPC, is stdout definitely polluted?  
**Answer:** Not necessarily. Terminals normally render both stdout and stderr together; separate the streams to be sure.

**Question 6.** Should a failing tool print its stack trace to stdout for easier debugging?  
**Answer:** No. Log the stack trace (with sensitive data sanitized) to stderr; return errors through the structured MCP/tool contract.

**Question 7.** Is checking stdout at startup alone sufficient?  
**Answer:** No. Test successful tool calls, failures, concurrent requests, and shutdown to catch output emitted later.

## Key Takeaways

With **MCP STDIO**, `stdin` receives messages from the client, **`stdout` emits only JSON-RPC messages**, and **`stderr` carries diagnostic logs**. When building an MCP Server with Spring AI, turn off the Spring Boot banner, point your logging backend's ConsoleAppender to `System.err`, eliminate every `System.out.println`, and avoid wrappers or redirects that merge the two streams. Test with a real MCP Client—from initialization through tool calls and error handling—to ensure stdout remains unpolluted across the entire process lifecycle.
