# Discovering and Calling Tools with a Compatible MCP Inspector

## Objectives and Context

**MCP Inspector** is a developer tool for connecting to, exploring, and testing a **Model Context Protocol (MCP) Server** without integrating a language model first. In the **Building Your First MCP Server over STDIO** chapter, Inspector serves as a **diagnostic MCP Client**: it launches the Spring AI MCP Server process, negotiates the protocol, lists exposed tools/resources/prompts, and runs test `tools/call` invocations with concrete arguments.

After this lesson, you will be able to:

1. Explain how the Inspector UI, local proxy, server process, and STDIO pipes work together.
2. Create a minimal Spring AI MCP Server with a clear tool and JSON input schema.
3. Connect a compatible Inspector, verify `initialize` and `tools/list`, and invoke the tool via `tools/call`.
4. Identify whether a failure lies in process launch, stdout, protocol, schema, or business logic.
5. Test tools safely, including invalid arguments and authorization boundaries.
6. Record compatibility evidence before wiring the MCP Client into `ChatClient`.

> **Version note:** Spring AI, the MCP Java SDK, MCP Inspector, and the MCP protocol evolve independently. Starter/property names and UI steps below represent common patterns; verify against documentation for **your exact running version**. Sample JSON-RPC responses are shown to explain the contract, not as captured logs from a specific live run. Inspector does not guarantee compatibility with every server simply because both carry "MCP" in their names.

## 1. Role of Inspector in a STDIO Connection

**STDIO transport** is how a client and server exchange MCP messages over **the stdin/stdout streams of a process**. It creates no HTTP endpoint and needs no `server.port`. When using Inspector, Inspector's local proxy/runtime executes a command like `java -jar ...` to start the server and communicates over pipes. The browser UI is merely a control layer on top of that proxy.

~~~mermaid
flowchart LR
    Dev["Developer"] --> UI["MCP Inspector UI"]
    UI <-->|"Local connection"| Proxy["Inspector proxy / runtime"]
    Proxy -->|"Spawns java -jar"| Server["Spring AI MCP Server"]
    Proxy -->|"JSON-RPC via stdin"| Server
    Server -->|"JSON-RPC via stdout"| Proxy
    Server -.->|"Logs on stderr"| Logs["Terminal / logs"]
    Server --> Tool["ToolCallbackProvider"]
~~~

Three key boundaries:

- **Inspector UI ↔ local proxy:** the interface and proxy access mechanism depend on the Inspector release in use. A URL with a session token or configuration allowing UI access to the proxy may be required.
- **Proxy ↔ STDIO server:** one side spawns the Java child process and then sends/receives MCP messages. Never enter a server HTTP URL when running in STDIO mode.
- **MCP Server ↔ business logic:** Spring AI dispatches `tools/call` to your tool method; the business service handles validation, authorization, data queries, and returning results.

Inspector is solely a client for testing the protocol directly. It **needs neither ChatClient nor a model API key** to test a pure MCP tool. When Inspector invokes a tool successfully, that proves the protocol path works; how a model chooses tools is a separate concern.

## 2. Preparing the Environment

| Component | Purpose | Check |
| --- | --- | --- |
| Java/JDK compatible with chosen Spring Boot and Spring AI | Runs the server JAR | `java -version` |
| Maven or Maven Wrapper | Packages the Java app | `mvn -version` or project wrapper |
| Node.js, npm, npx compatible with Inspector | Runs MCP Inspector | `node --version`, `npm --version` |
| Local browser and terminal | Accesses UI / observes Inspector logs | Open the URL printed by Inspector |
| Spring AI MCP Server with registered tool | Target to discover and test | Server starts and completes the MCP handshake |

Lock Spring AI BOM, Spring Boot, and JDK into a compatible set before creating the app. For Inspector, pin a tested version in repeatable test procedures so UI or behavioral changes do not skew comparisons.

### 2.1. Dependency for a STDIO MCP Server

In the Spring AI starter family, the typical dependency for a standalone MCP Server over STDIO is:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
~~~

This is **one dependency inside a POM that already declares the Spring AI BOM**, not a complete POM. Do not add HTTP WebMVC/WebFlux starters just because you want to test STDIO with Inspector. If using a different Spring AI release, verify the exact artifact and auto-configuration mechanism for that branch.

### 2.2. Spring Boot Configuration

Example `src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: packing-mcp
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        enabled: true
        name: packing-mcp
        version: 1.0.0
        type: SYNC
        stdio: true
        capabilities:
          tool: true
          resource: false
          prompt: false
~~~

The intent is to enable a synchronous MCP Server with tools, running without an HTTP server and using STDIO. Properties like `stdio`, `type`, and `capabilities` can vary by version; confirm them in Spring AI documentation and inspect the `initialize` response rather than assuming YAML bound as expected.

**Do not confuse** `version: 1.0.0` in server metadata with MCP's `protocolVersion`. The protocol version is negotiated during `initialize` and must be supported by both sides.

### 2.3. Clean STDOUT Is a Protocol Requirement

With STDIO, everything the server writes to **stdout** must be a valid protocol message. A Spring Boot banner, `INFO` log line, `System.out.println`, or stack trace can cause Inspector to try parsing logs as JSON-RPC and drop the connection.

`spring.main.banner-mode: off` only disables the banner. Logback's default console appender may still write to stdout; configure application logs to target **stderr**. Example `src/main/resources/logback-spring.xml` in the practice project:

~~~xml
<configuration>
    <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>%d{HH:mm:ss.SSS} %-5level %logger{32} - %msg%n</pattern>
        </encoder>
    </appender>
    <root level="INFO">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
~~~

This routes Logback-managed logs to stderr. You must still check third-party libraries that might write directly to stdout. MCP protocol responses must continue traveling over stdout—never redirect all output to stderr.

## 3. Creating Your First Tool to Test

We will build the **`calculate_boxes`** tool: compute the minimum number of boxes required to pack a given number of items, where each box has a fixed capacity. A pure computation tool lets us verify discovery, JSON binding, and results without needing a database or permissions affecting real data.

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class PackingTools {

    @Tool(name = "calculate_boxes",
          description = "Calculate the minimum number of boxes needed to pack items")
    public String calculateBoxes(
            @ToolParam(description = "Number of items, from 1 to 10000")
            int itemCount,
            @ToolParam(description = "Capacity per box, from 1 to 10000")
            int itemsPerBox) {

        if (itemCount < 1 || itemCount > 10_000) {
            throw new IllegalArgumentException(
                    "itemCount must be between 1 and 10000");
        }
        if (itemsPerBox < 1 || itemsPerBox > 10_000) {
            throw new IllegalArgumentException(
                    "itemsPerBox must be between 1 and 10000");
        }

        int boxes = (itemCount + itemsPerBox - 1) / itemsPerBox;
        return "Need " + boxes + " box(es).";
    }
}
~~~

Spring AI MCP Server needs a provider registering callbacks from methods annotated with `@Tool`:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolConfiguration {

    @Bean
    ToolCallbackProvider packingCallbacks(PackingTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
~~~

Both classes must be within Spring's component scan scope. For Spring AI / MCP Java SDK versions with a different tool registration API, use the equivalent provider for **your exact version**. If the app runs yet `tools/list` is empty, the cause is usually bean registration, component scanning, or auto-configuration—not Inspector "failing to understand" your math.

### 3.1. The JSON Input Schema the Client Expects to See

A valid tool descriptor includes name, description, and parameter schema. Condensed example:

~~~json
{
  "name": "calculate_boxes",
  "description": "Calculate the minimum number of boxes needed to pack items",
  "inputSchema": {
    "type": "object",
    "properties": {
      "itemCount": {
        "type": "integer",
        "description": "Number of items, from 1 to 10000"
      },
      "itemsPerBox": {
        "type": "integer",
        "description": "Capacity per box, from 1 to 10000"
      }
    },
    "required": ["itemCount", "itemsPerBox"]
  }
}
~~~

The actual schema generated by the tool adapter may include extra metadata, `title`, or more detailed constraints. Check that **the tool name is accurate, both fields are integer types, and both are required**. Even if the schema only checks type without a `minimum` bound, the business code still rejects `0` or negative values.

## 4. Packaging the Server and Running Inspector

Suppose the Spring Boot application is packaged as an executable JAR at `target/packing-mcp-0.0.1-SNAPSHOT.jar`. That filename is illustrative; use your project's actual JAR path.

If the project uses Maven Wrapper, the packaging command on Windows PowerShell is:

~~~powershell
.\mvnw.cmd -DskipTests package
~~~

On Linux/macOS, run the matching wrapper `./mvnw -DskipTests package`. In this guide, these are commands **for the learner to run**, not claimed execution output.

### 4.1. Starting Inspector with the Server over STDIO

Common MCP Inspector CLI command:

~~~powershell
npx @modelcontextprotocol/inspector java -jar ./target/packing-mcp-0.0.1-SNAPSHOT.jar
~~~

In releases supporting this syntax, everything after the Inspector package name is the **command** and **arguments** for the MCP Server process—not an HTTP endpoint and not a JSON-RPC method.

For consistent regression testing, pin a verified Inspector version:

~~~powershell
# Replace VERIFIED_VERSION with an actual published npm release.
npx @modelcontextprotocol/inspector@VERIFIED_VERSION java -jar ./target/packing-mcp-0.0.1-SNAPSHOT.jar
~~~

On the first run, `npx` may download the package over the network. If the JAR path contains spaces, wrap the entire path in double quotes. Make sure the Java runtime, working directory, and environment variables seen by the child process match where Inspector is launched.

Inspector will print a UI access URL and session/proxy details. **Use the exact URL and token printed by the running Inspector instance** rather than guessing the UI port or disabling proxy authentication. The UI/proxy port (if any) is separate from the MCP Server; a STDIO server needs no HTTP port.

### 4.2. Verifying the Connection in the Inspector UI

The UI varies slightly across versions, but the workflow is:

1. Select transport **STDIO**.
2. Verify command is `java` and arguments include `-jar` and the exact JAR path if the UI asks for them separately.
3. If the CLI command already passed the command/args, confirm the UI reuses that config; avoid launching a second unintended server instance.
4. Click **Connect** (or the equivalent action).
5. Inspect server info, capabilities, and status; on errors, check both Inspector's terminal and the server's stderr.

**Do not launch the JAR manually first and expect Inspector to "attach" to stdin/stdout of an unmanaged process**, unless you have an explicit pipe-bridging mechanism. The standard flow is for Inspector's proxy to **spawn the JAR itself** using the configured command.

## 5. Initialization Step: `initialize` and Capabilities

After establishing STDIO, Inspector acts as an MCP Client and runs the initialization lifecycle. Illustrative JSON-RPC request:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "mcp-inspector",
      "version": "example"
    }
  }
}
~~~

For a server supporting tools, the response may look like:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": false
      }
    },
    "serverInfo": {
      "name": "packing-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

After negotiation completes, the client sends the notification:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
~~~

**`2025-06-18` is chosen purely to illustrate the JSON structure.** Inspector and Spring AI may negotiate a different mutually supported version. Do not hand-edit version strings on the wire unless you understand the SDK's negotiation rules; instead, pair Inspector, Spring AI, and MCP Java SDK versions that share a common protocol version.

| Handshake field | Meaning |
| --- | --- |
| `protocolVersion` | The protocol contract version used for this connection |
| `clientInfo` | Metadata of the Inspector/client app |
| `serverInfo` | Metadata of the Spring AI server; helps verify which JAR/app is running |
| `capabilities.tools` | Server supports the tools operation group |
| `tools.listChanged` | If advertised as `true`, the server can emit notifications when the tool catalog changes |

**Having `capabilities.tools` does not guarantee any tool is registered.** To discover concrete tools, the client must call `tools/list`. Inspector normally manages `initialize` and `notifications/initialized` automatically; you do not need to re-run the handshake on every tool call.

## 6. Discovering Tools with `tools/list`

Once Inspector connects:

1. Open the **Tools** tab.
2. Click **List Tools**, **Refresh**, or the UI's equivalent action.
3. Locate the **`calculate_boxes`** tool.
4. Expand its description and inspect `inputSchema`, especially parameter names and data types.
5. If Inspector provides a raw message log, compare payloads against the JSON-RPC contract.

Corresponding request:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
~~~

Condensed response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "calculate_boxes",
        "description": "Calculate the minimum number of boxes needed to pack items",
        "inputSchema": {
          "type": "object",
          "properties": {
            "itemCount": {"type": "integer"},
            "itemsPerBox": {"type": "integer"}
          },
          "required": ["itemCount", "itemsPerBox"]
        }
      }
    ]
  }
}
~~~

If the list is empty, do not jump to editing prompts or ChatClient wiring. Re-check the `ToolCallbackProvider` bean, `@Tool` annotation, component scan packages, feature capabilities, and startup errors. For paginated lists, MCP allows certain list methods to use `cursor`/`nextCursor`; clients must iterate through all pages when a server paginates.

A server may advertise dynamic tool list updates via `listChanged`. If a `notifications/tools/list_changed` notification arrives, refresh the catalog before testing newly added tools or updated schemas. Notifications and refresh behavior depend on the active session's capabilities.

## 7. Calling the Tool with `tools/call`

In Inspector, select `calculate_boxes` and enter:

| Field name | Example value | JSON type |
| --- | ---: | --- |
| `itemCount` | 23 | Integer |
| `itemsPerBox` | 10 | Integer |

Click **Call Tool**. The corresponding message sent over STDIO is:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "calculate_boxes",
    "arguments": {
      "itemCount": 23,
      "itemsPerBox": 10
    }
  }
}
~~~

With 23 items and a capacity of 10 items per box, the result is **3 boxes**. A valid MCP response can look like:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Need 3 box(es)."
      }
    ],
    "isError": false
  }
}
~~~

The Spring AI adapter may include extra metadata or format content differently across versions. Verify **the tool name is right, parameters bind properly, the computed answer is 3 boxes, and no error occurred**. The `isError` field may be omitted on success depending on the server.

### 7.1. Interaction Diagram

~~~mermaid
sequenceDiagram
    participant User as Tester
    participant Insp as MCP Inspector
    participant Server as Spring AI MCP Server
    User->>Insp: Connect with STDIO command
    Insp->>Server: initialize
    Server-->>Insp: protocolVersion + tools capability
    Insp->>Server: notifications/initialized
    Insp->>Server: tools/list
    Server-->>Insp: calculate_boxes + inputSchema
    User->>Insp: itemCount=23, itemsPerBox=10
    Insp->>Server: tools/call(calculate_boxes)
    Server-->>Insp: "Need 3 box(es)."
    Insp-->>User: Display content
~~~

Inspector calls the tool directly without an LLM. Later, when you connect `ChatClient`, the model will decide when to call the tool and the MCP Client will execute it via the same `tools/call` method; that is a separate integration layer.

## 8. Intentionally Testing Input Errors

Do not test only the happy path. The same tool helps distinguish schema, binding, and business errors:

| Case | `itemCount` | `itemsPerBox` | Expectation |
| --- | ---: | ---: | --- |
| Valid | 23 | 10 | 3 boxes |
| Exact multiple | 20 | 10 | 2 boxes |
| Single item | 1 | 10 | 1 box |
| Zero capacity | 10 | 0 | Controlled rejection |
| Negative count | -2 | 10 | Controlled rejection |
| Exceeds limit | 10001 | 10 | Controlled rejection |
| Wrong data type | "abc" | 10 | Binding/schema error |
| Missing field | 10 | Omitted | Missing required parameter error |
| Unknown tool | Call `does_not_exist` | — | Unknown tool error |

A business error inside the tool can be represented as:

~~~json
{
  "jsonrpc": "2.0",
  "id": 4,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "itemsPerBox must be between 1 and 10000"
      }
    ],
    "isError": true
  }
}
~~~

This is an example of *how a tool error can be formatted*, not a guarantee that the Java exception above will automatically serialize into this exact JSON across every Spring AI version. Depending on the SDK and error handler, you may see a protocol error or a different tool error payload. Always inspect the actual response.

### 8.1. Three Error Layers to Distinguish

- **Process/transport:** JAR fails to run, EOF, proxy connection failure, or noisy stdout preventing Inspector from reading MCP messages.
- **JSON-RPC:** e.g., parse error `-32700`, method not found `-32601`, invalid params `-32602` when the server responds at the RPC layer.
- **Tool execution:** the `tools/call` method itself exists, but the tool throws or fails, potentially returning `isError: true` in the response.

**An unknown tool name is not necessarily `-32601`**: that code means *JSON-RPC method not found*. The tool name is an argument inside the existing `tools/call` method; how the adapter surfaces unknown tool names depends on the implementation.

## 9. Version Compatibility: What Must Be Verified?

MCP Inspector is compatible with a server when **runtime**, **transport**, **protocol**, and **tool contract** all align. Simply launching both programs does not prove end-to-end compatibility.

| Layer | Inspector requirement | Spring AI MCP Server requirement | Pass indicator |
| --- | --- | --- | --- |
| Runtime | Node/npm matching the Inspector package | JVM matching Spring Boot / Spring AI | Both processes start |
| STDIO transport | Spawns command and reads/writes pipes | STDIN/STDOUT follow expected framing | No parse/EOF errors |
| Lifecycle | Sends initialize/initialized | Negotiates supported protocolVersion | Handshake finishes |
| Capabilities | Knows how to list tools | Advertises tools and registers provider | `tools/list` returns catalog |
| Tool schema | Sends JSON arguments matching names/types | Adapter binds and validates inputs | `tools/call` produces expected result |
| Catalog updates | Inspector supports refresh | Server notifies per capability | Client reloads when needed |
| Security | Local UI/proxy protected | Server enforces permissions per trust model | No unauthorized execution |

If Inspector is newer than the Spring AI MCP Server, **it does not automatically fail**: the session still works if both sides negotiate a common `protocolVersion` and use mutually supported methods. Conversely, if one side requires a protocol feature or extension the server does not implement, you must switch versions, disable that feature, or choose a compatible pair.

### 9.1. Triage Order When Incompatibility Is Reported

1. Record exact versions of Node, Inspector, Java, Spring Boot, Spring AI, and the MCP Java SDK under test.
2. Inspect STDIO command, stderr, and stdout first; many "MCP errors" are actually a JAR failing to launch or logs polluting the pipes.
3. Check the `initialize` response, especially `protocolVersion`. If there is no overlap, switch to a verified SDK/Inspector pair.
4. Inspect server capabilities and verify `tools` is advertised.
5. Call `tools/list` and verify tool names, schemas, and pagination.
6. Test `tools/call` with valid and invalid arguments; record which error layer responds.
7. Pin the verified version combination to reproduce reliably in CI or operational runbooks.

## 10. Common Errors When Using Inspector over STDIO

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Java/JAR not found | `java` not on PATH or wrong path | Verify runtime and paths from Inspector's environment |
| Process exits immediately | Non-executable JAR, missing dependencies, Spring context failure | Check stderr and Spring Boot packaging config |
| Inspector reports parse error right on Connect | Spring Boot banner/logs written to stdout | Disable banner and route logs to stderr |
| Connection drops mid-session | Child process died, EOF, proxy error | Check stderr and process status |
| Missing serverInfo | `initialize` did not finish | Check protocolVersion and transport |
| Has `tools` capability, but list is empty | Missing callback bean, wrong component scan | Check `@Tool` and `ToolCallbackProvider` registration |
| Parameter input form looks wrong | Adapter generated unexpected schema or UI is stale | Inspect raw `tools/list` output and versions |
| Tool runs, but output is wrong | Wrong arg binding or math/business logic bug | Compare raw input with Java code and test standard cases |
| Tool hangs or times out | Blocking I/O, deadlock, misconfigured timeout | Measure execution time and check downstream calls |
| Browser opens, but Connect fails | Local proxy/token/port mismatch | Use the exact URL, token, and instructions printed by Inspector |
| Two Inspector runs cause confusion | Port already bound or lingering child processes | Check active sessions and close stale instances |
| Transport mismatch error | Using a Streamable HTTP URL in STDIO mode | Pick matching transport and connection parameters |

An effective debugging strategy works **from the outside in**: Inspector UI/proxy → STDIO process → MCP handshake → tools/list → tools/call → business logic. Never tweak tool Java code before you have even received an `initialize` response.

### 10.1. Inspecting stdout and stderr

With STDIO, logs emitted on stdout turn into lines that Inspector attempts to parse as JSON-RPC. Avoid any `Started application...` or `INFO ...` output on stdout. MCP messages are JSON-RPC framed according to the SDK's transport version (typically one JSON message per line); never inject another transport's `Content-Length` headers into STDIO.

For diagnostics, keep stderr logs focused at a practical level around lifecycle events and tool names; never log access tokens, sensitive records, or user arguments unless strictly needed and controlled.

## 11. Authorization and Safety When Calling Real Tools

The `calculate_boxes` computation tool only touches local memory, making test calls low-risk. For tools with side effects like `approve_refund` or tools reading customer data, clicking **Call Tool** in Inspector **can execute real business actions**.

Before testing production-style tools:

1. Use a test environment, test data, and a least-privilege service account/identity.
2. Understand the **STDIO trust boundary**: the server process runs under the OS/child-process account and does not automatically receive a distinct HTTP principal on each tool click.
3. Enforce tool-execution and per-resource authorization on the server when business rules require it; never trust a `userId` or `tenantId` typed into an Inspector form or supplied by a model.
4. Keep secrets out of command lines, stdout, and screenshots whenever possible; pass secrets via secure environment or secret-manager mechanisms with proper permissions.
5. If later serving multiple users over Streamable HTTP, add TLS, per-request token authentication/authorization, and tenant isolation in the service.

### 11.1. Cases You Cannot Directly Simulate in a Simple STDIO Inspector Session

For a business method like `get_order_status(orderId)`, proving cross-tenant isolation requires checking:

~~~text
Actor A / tenant A + orderId=ORD-A1
    -> Allowed if actor holds orders:read and owns access to ORD-A1

Actor A / tenant A + orderId=ORD-B1
    -> Denied because ORD-B1 belongs to tenant B

Revoke orders:read scope
Actor A + orderId=ORD-A1
    -> Subsequent call must be denied, even if the tool still appears in tools/list
~~~

A single STDIO pipe to one child process cannot natively simulate multiple principals. To test per-user permissions, you need **trusted auth fixtures** or a transport and identity mechanism that distinguishes requests. Adding a `userId` field to tool arguments does not constitute real authentication.

## 12. Complete Practice Lab

**Requirement:** Expose `calculate_boxes(itemCount, itemsPerBox)` over a Spring AI STDIO MCP Server. Use MCP Inspector to discover the tool, test valid and invalid inputs, and record compatibility evidence.

### Steps

1. **Prepare:** pick compatible JDK, Spring Boot, and Spring AI BOM versions; install Node/npm capable of running your chosen Inspector release.
2. **Build the server:** add the STDIO MCP Server starter; configure `spring.ai.mcp.server`, disable web application/banner, and keep stdout clean.
3. **Register the tool:** implement `PackingTools` and `MethodToolCallbackProvider` per your Spring AI version's API.
4. **Package:** build the executable JAR and note its exact path.
5. **Connect:** launch Inspector with `java -jar`, select STDIO, open the UI, and click Connect.
6. **Discover:** verify `initialize` succeeds; under Tools, list `calculate_boxes` and inspect its JSON schema.
7. **Valid call:** enter 23 and 10 and confirm the result is 3 boxes.
8. **Invalid calls:** test 0, negative numbers, wrong types, and missing arguments; identify which layer reports each error.
9. **Test startup failure:** pass an invalid JAR path in a test run, confirm Inspector shows a diagnosable error, then restore the valid path.
10. **Record versions:** document Inspector, Spring AI, SDK, Java, `protocolVersion`, and test results for reproducibility.

### Test Sheet

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Connect over STDIO | Receives `serverInfo.name=packing-mcp` |
| T02 | `tools/list` | Contains `calculate_boxes` with two required integer parameters |
| T03 | `calculate_boxes(23, 10)` | `Need 3 box(es).` |
| T04 | `calculate_boxes(20, 10)` | `Need 2 box(es).` |
| T05 | `calculate_boxes(10, 0)` | Controlled rejection |
| T06 | Omit `itemsPerBox` | Input/binding error |
| T07 | Route logs to stderr | Inspector encounters no parse error from logs |
| T08 | Invalid JAR path | Clear startup error with no phantom result |
| T09 | Compatible protocol version | Handshake completes |

**Completion criteria:** Inspector launches the MCP Server over STDIO, the tool list accurately reflects registered tools, `tools/call` returns accurate calculations, invalid inputs are handled cleanly, and logs never break the protocol. This establishes the foundation before wiring tools into an MCP Client and `ChatClient`.

## 13. Key Takeaways

- **Inspector tests the MCP contract directly**, requiring no model or ChatClient to call a tool.
- Over STDIO, **Inspector's proxy manages the child process**, exchanging JSON-RPC over stdin/stdout while logs belong on stderr.
- **`initialize`** confirms version and capabilities; **`tools/list`** exposes tools and input schemas; **`tools/call`** executes a tool with arguments.
- **Having the `tools` capability does not guarantee any tool is registered**, and **seeing a tool does not guarantee permission to execute it**.
- Classify errors across **UI/proxy, process/transport, JSON-RPC, input/binding, and business logic** before editing code.
- Only declare compatibility after successfully running handshake, discovery, and tool execution on the actual pinned versions.
- When moving from a STDIO demo to a multi-user AI application, **the server must always enforce authorization against the request's verified identity and target resource**.

**References for implementation:** MCP Inspector — https://github.com/modelcontextprotocol/inspector; MCP Specification — https://modelcontextprotocol.io/specification; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html. Always consult documentation matching your chosen version.
