# Declaring Server Name, Version, and Capabilities

When building **your first MCP Server over STDIO** with **Spring AI MCP**, writing a Java method that an AI can call is only part of the job. Immediately upon connecting, the MCP Client must know **which server it is talking to, what implementation version the server is running, which MCP protocol version both sides use, and what capabilities the server actually provides**. This information is exchanged during the **initialize** step.

This lesson belongs to the **Building Your First MCP Server over STDIO** chapter and focuses on declaring and verifying the **name**, **implementation version**, and **capabilities** of an MCP Server. The running example uses Spring AI to expose an inventory lookup tool; an AI application can discover that tool through an MCP Client and use it inside **ChatClient**. The same principles apply to resources and prompts, even though this lab uses the STDIO transport.

Keep this point in mind from the start: **`serverInfo.version` is not `protocolVersion`; an advertised capability is a commitment to functionality implemented by the server, not a decorative label in configuration**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish between **server name**, **implementation version**, **MCP protocol version**, and **Spring AI/MCP SDK version**.
2. Describe the **initialize** message, the **InitializeResult** response, and the **notifications/initialized** sequence over STDIO.
3. Understand the meaning of server capabilities: **tools**, **resources**, **prompts**, **logging**, **completions**, and optional attributes such as **listChanged** and **subscribe**.
4. Configure server identity and capabilities using the mechanisms supported by your Spring AI version.
5. Register a Java tool, ensure advertised capabilities match actual handlers, and verify with an MCP Client.
6. Detect issues that prevent a client from initializing a STDIO MCP Server, especially **logs/banners written to stdout**.
7. Build test scenarios covering the handshake, metadata checks, compatibility, and tool call accuracy.

## 2. Components Participating in a STDIO Connection

Suppose you create a service named **inventory-stdio-mcp** that exposes the **get_stock** tool. A Spring AI assistant acts as the **MCP Host**; inside the host, an MCP Client communicates with the MCP Server process and a ChatClient orchestrates conversations with the model.

~~~mermaid
flowchart LR
    U["User"] --> CHAT["Spring AI ChatClient"]
    CHAT <--> LLM["AI Model"]
    CHAT --> PROVIDER["MCP ToolCallbackProvider"]
    subgraph HOST["Host / Assistant Application"]
        PROVIDER --> CLIENT["MCP Client"]
    end
    CLIENT <-->|"stdin / stdout: JSON-RPC"| SERVER["Inventory MCP Server"]
    subgraph PROC["MCP Server Process"]
        SERVER --> TOOLS["get_stock handler"]
        TOOLS --> SERVICE["InventoryService"]
    end
    SERVER -.->|"stderr: log"| LOG["Logs / monitoring"]
~~~

The **MCP Server** is the component that handles the protocol and advertises capabilities. The **MCP Client** initializes the session, reads the tool list, and sends requests. **ChatClient** does not write directly to the server's stdin; it executes the **ToolCallback** integrated with the MCP Client.

With STDIO, the host typically **launches the server as a child process**, feeding its stdin stream and reading stdout. No HTTP endpoint is needed for this MCP communication. When the server calls an external API or database, that is a separate business integration and does not turn STDIO into an HTTP transport.

## 3. Three Concepts Often Conflated

| Field/Concept | Where does it belong? | Purpose | Example |
|---|---|---|---|
| **Server name** | **serverInfo.name** in the initialize response | Identifies the peer server/implementation for display, tracking, and diagnostics. | **inventory-stdio-mcp** |
| **Server version** | **serverInfo.version** in the initialize response | Marks the MCP Server software release published by the development team. | **1.2.0** |
| **Protocol version** | **protocolVersion** in the initialize request and response | Identifies the MCP contract version used for the communication session. | **2025-06-18** (illustrative version only) |
| **Spring AI version** | Application dependency/build | Determines available Spring AI APIs, starters, and configuration mechanisms. | Version pinned by the project |
| **MCP Java SDK version** | Application dependency/build | Determines protocol implementation, transport, schema, and handler capabilities. | Version compatible with Spring AI |

**Never use the server version to infer the protocol version.** A server at version **2.0.0** may still communicate over an older protocol version if the SDK and configuration allow it. Conversely, server version **1.0.0** can support a newer protocol version without any matching numbering rule.

The server name is also distinct from **tool names**. For example:

~~~text
Server:
    name    = inventory-stdio-mcp
    version = 1.2.0

Tools exposed by the server:
    get_stock
    get_reorder_threshold
~~~

A client can connect to multiple MCP Servers; two different servers may both expose a tool named **get_stock**. The host must maintain a mapping from each tool to its owning server to avoid mixing up results or granting permissions by name without checking origin.

### 3.1. Naming and Managing Server Versions

The server name should be short, domain-meaningful, and stable across deployments. For instance, **inventory-stdio-mcp** communicates scope much better than **server1**. Avoid embedding secrets, user identities, tokens, sensitive internal addresses, or per-request dynamic data.

The implementation version can follow a release convention such as **1.2.0**. When changing tool contracts (removing a tool, changing required schemas, altering semantics), the team should record the change in product versioning; MCP itself **does not force every server to use SemVer**. Likewise, never treat the implementation version number automatically as proof of compatibility: actual capabilities are confirmed via initialize, tool discovery, and contract testing.

## 4. Handshake: How Is Metadata Exchanged?

After the host spawns the STDIO process and wires up the streams, the MCP Client starts the protocol lifecycle.

1. **The client sends initialize**, including its proposed MCP version, client info, and capabilities provided by the **client**.
2. **The server replies with InitializeResult**, containing the selected **protocolVersion**, **serverInfo**, and server **capabilities**.
3. **The client validates the response**: whether the version is supported, whether metadata is valid, and which capability groups are available.
4. **The client sends notifications/initialized** to signal that the initialization phase is complete.
5. **The client calls appropriate features**, such as **tools/list** if the server advertised **tools**, and then **tools/call** matching a listed tool definition.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client (host)
    participant S as MCP Server (STDIO)
    participant B as InventoryService
    C->>S: stdin: initialize
    S-->>C: stdout: protocolVersion, serverInfo, capabilities
    C->>C: Verify protocol/capabilities
    C->>S: stdin: notifications/initialized
    C->>S: stdin: tools/list
    S-->>C: stdout: get_stock + inputSchema
    C->>S: stdin: tools/call(get_stock, sku)
    S->>B: getStock(sku)
    B-->>S: StockSnapshot
    S-->>C: stdout: tool result
~~~

**The sequence above is the protocol logic**; how processes, buffers, timeouts, and error handling behave depends on the MCP SDK's STDIO transport. If initialize does not complete, the host must not send tool requests as if a valid session existed.

### 4.1. Illustrative Initialize Request

An MCP Client may send:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "warehouse-assistant",
      "version": "1.0.0"
    }
  }
}
~~~

Here:

- **jsonrpc** must conform to the JSON-RPC 2.0 contract.
- **id** correlates the request with its matching response.
- **protocolVersion** is the protocol version proposed by the client, **not the server version**.
- **capabilities** in the request are the features offered by the **client**, such as providing roots or sampling if supported.
- **clientInfo** identifies the client implementation.

The value **2025-06-18** is used to illustrate the message shape, **not to claim it is the latest version**. In real implementations, let the SDK select/negotiate a supported version while verifying that both sides are truly compatible.

### 4.2. Illustrative Initialize Response

A server exposing only tools might respond with:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "inventory-stdio-mcp",
      "version": "1.2.0"
    }
  }
}
~~~

From this response we can conclude:

- The server introduces itself as **inventory-stdio-mcp**, implementation version **1.2.0**.
- This session advertises the **tools** capability.
- The server **does not** advertise **resources**, **prompts**, **logging**, or **completions** in this example.
- Having **tools** does not prove a tool named **get_stock** exists; the client must still call **tools/list** and inspect the returned list.
- **tools: {}** means the **tools** capability group is advertised, without advertising the optional **listChanged** attribute. Do not assume the server will emit notifications when the tool list changes.

In real STDIO communication, each protocol message is serialized appropriately onto the stream by the transport. Multi-line JSON blocks in documentation are purely for readability; when writing directly to stdin for testing, you must use the framing format required by the SDK/transport, typically **one JSON-RPC message per line**.

## 5. Capabilities Are a Published Contract, Not a Tool List

A **capability** indicates **a group of MCP methods that the corresponding party may support**. For a server, multiple capability groups appear inside **serverCapabilities** of the initialize result.

| Server capability | Related operations | What the server must have |
|---|---|---|
| **tools** | **tools/list**, **tools/call** | A tool list, parameter schemas, and valid tool execution handlers. |
| **resources** | **resources/list**, **resources/read**, resources via URI/template as designed | Mechanisms to describe, read, and enforce permissions on resources. |
| **prompts** | **prompts/list**, **prompts/get** | A list and handler returning prompt/template content with argument validation. |
| **logging** | **logging/setLevel** and corresponding log notifications | Support for receiving log levels and emitting MCP log messages accordingly. |
| **completions** | **completion/complete** | A handler generating completion suggestions when supported by the protocol/SDK version. |
| **experimental** | Agreed-upon extensions | Custom contract, namespace, and clearly implemented extension handlers. |

**Lacking a capability** means the client cannot assume the feature is present. **Having a capability** means the server promises that feature group, though calls can still be constrained by permissions, available resources, or runtime conditions. Thus, any invocation must still validate schemas and handle errors.

### 5.1. Optional Sub-Attributes to Check Separately

Some capability groups have nested fields:

~~~json
{
  "capabilities": {
    "tools": {
      "listChanged": true
    },
    "resources": {
      "subscribe": true,
      "listChanged": true
    },
    "prompts": {
      "listChanged": true
    }
  }
}
~~~

These fields have distinct meanings:

- **tools.listChanged: true**: the server can notify the client when the tool list changes via the corresponding notification.
- **resources.subscribe: true**: the server allows clients to subscribe to updates for a resource, typically using **resources/subscribe** and **resources/unsubscribe**.
- **resources.listChanged: true**: the server can emit a notification when the resource list changes.
- **prompts.listChanged: true**: the server can emit a notification when the prompt list changes.

Without **listChanged**, a client must not expect automatic notifications when lists change. With only **resources: {}**, **resources/subscribe** is not advertised. **Subscribing to an existing resource** and **subscribing to notifications when the overall list of resources changes** are two separate features.

Enabling a sub-attribute requires a **complete execution path**: proper handlers, event sources if needed, notification emission, subscription lifecycle management, and error handling. Do not set **listChanged: true** just to make "metadata look complete."

### 5.2. Client Capabilities Differ from Server Capabilities

Capabilities advertised by a client/host may include:

- **roots**: the client exposes accessible directory roots to the server; the server can request **roots/list** once the client advertises support.
- **sampling**: the server can ask the host to generate content using a model via **sampling/createMessage** if the client advertises and allows it.
- **elicitation**: in MCP versions supporting it, the server can ask the client to conduct additional user interaction.
- **experimental**: extensions understood by both sides under a specific agreement.

Do not place **sampling** inside **serverCapabilities** intending for the server to receive model tokens. **Sampling** is a capability typically offered by the **client/host** so the server can call back. Such reverse requests must also obey user confirmation policies, cost limits, and data security rules.

### 5.3. Relationship Between Capabilities and Implementation

To advertise **tools**, you need a working path from **tools/list** to tool definitions and from **tools/call** to handlers. For example:

~~~mermaid
flowchart TD
    A["Application starts"] --> B["Initialize MCP Server"]
    B --> C["Register ToolCallback / handler"]
    C --> D{"Handlers active and permitted to expose?"}
    D -- Yes --> E["Advertise tools in initialize"]
    D -- No --> F["Do not advertise tools / fail startup appropriately"]
    E --> G["Client initialize"]
    G --> H["Client tools/list"]
    H --> I["Client tools/call"]
    I --> J["Check permissions and call business service"]
~~~

**A server having `tools: {}` does not mean every tool is ready.** The client still needs to fetch the list, inspect individual tools, and handle cases where a tool is removed or permissions change after discovery.

## 6. Choosing Capabilities for Your First STDIO MCP Server

For the inventory lookup example with a single read-only tool, the minimal capability set can be:

~~~json
{
  "tools": {}
}
~~~

Groups like **resources**, **prompts**, **logging**, and **completions** do not need to be advertised when no handlers exist yet. A minimal set helps clients understand the exact scope and prevents calls to unimplemented methods.

Extension scenarios:

| Server scenario | Capabilities to consider | Notes |
|---|---|---|
| Only **get_stock** | **tools** | Supports tool list and call; **listChanged** is unnecessary if the list is static. |
| Adding guide documents read via URI | **tools**, **resources** | Register resource list/read handlers and enforce read authorization. |
| Adding prompt templates for inventory audits | **tools**, **prompts** | Register prompt list/get handlers; validate arguments and content. |
| Tools toggled via runtime config | **tools.listChanged** if notifications are emitted | Ensure the server notifies on changes and the client can refresh. |
| Documents updated and watched live | **resources.subscribe** if real subscriptions exist | Manage subscriptions and emit notifications/resources/updated. |
| Offering completion suggestions | **completions** if SDK/handler supports it | Do not enable just because ChatClient has UI autocomplete. |

A service can declare broader capabilities for multiple content types; however, **capabilities must reflect configured handlers**, not future product wishes.

## 7. Declaring Configuration in a Spring AI MCP Application

Spring AI and MCP Java SDK starters, configuration properties, and APIs can vary across releases. For this lesson, grasp **two configuration layers**:

1. **Server metadata**: name, implementation version, STDIO transport, and execution mode.
2. **Exposed features**: the tool, resource, prompt, and completion handlers actually registered along with consistent capability flags.

### 7.1. Application Structure

~~~text
inventory-stdio-mcp/
├── src/main/java/.../
│   ├── InventoryMcpApplication.java
│   ├── InventoryTools.java
│   ├── InventoryService.java
│   └── ToolRegistration.java
├── src/main/resources/
│   ├── application.yml
│   └── logback-spring.xml
└── build configuration
~~~

This is an illustrative layout to highlight responsibilities, not a requirement to use these exact package or class names. When creating a real project, pick the **MCP Server starter supporting STDIO** and align Spring AI/MCP SDK versions. Exact dependencies must be checked against the release you use rather than mixing artifacts across versions.

### 7.2. Example Identity and STDIO Configuration

A common configuration pattern in Spring AI releases supporting MCP server looks like:

~~~yaml
spring:
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        name: inventory-stdio-mcp
        version: 1.2.0
        stdio: true
        type: SYNC
        capabilities:
          tool: true
          resource: false
          prompt: false
          completion: false
~~~

**Note on applicability:** this example illustrates configuration intent. Property names, how capabilities are toggled, automatic inference from handlers, server starter types, and defaults can vary across releases. Before using these in a project, verify documentation and configuration properties for your **specific Spring AI version**. In particular, **capabilities.tool/resource/prompt/completion** (where supported by the starter) is not identical to **server.capabilities.tools/resources/prompts/completions** in JSON-RPC; one is application configuration, and the other is the protocol contract.

Design meaning:

- **name**: becomes the implementation name in **serverInfo**.
- **version**: becomes the implementation version in **serverInfo**.
- **stdio: true**: selects communication over stdin/stdout.
- **type: SYNC**: example synchronous execution mode in certain starters, not a transport name.
- **capabilities**: constrains the feature groups the server intends to advertise and must stay in sync with registered handlers.

Setting **web-application-type: none** fits when the program needs no web server. **banner-mode: off** prevents the Spring Boot banner from printing to stdout. However, disabling the banner **is not enough**: default logging, third-party libraries, or **System.out.print** calls can still corrupt the protocol stream.

### 7.3. Registering a Java Tool for the Server

Simple business logic example:

~~~java
// InventoryService.java
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    public StockSnapshot getStock(String sku) {
        // Sample data for illustration.
        // Production: authenticate/authorize, validate the SKU, and query the repository.
        if (!"SKU-18".equals(sku)) {
            throw new IllegalArgumentException("SKU not found");
        }
        return new StockSnapshot(sku, 42);
    }

    public record StockSnapshot(String sku, int available) {}
}
~~~

Defining the tool with Spring AI annotations:

~~~java
// InventoryTools.java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class InventoryTools {
    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "get_stock",
        description = "Look up the available inventory quantity for a SKU"
    )
    public InventoryService.StockSnapshot getStock(
        @ToolParam(description = "Item SKU code, e.g. SKU-18")
        String sku
    ) {
        return inventoryService.getStock(sku);
    }
}
~~~

And declaring the callback provider:

~~~java
// ToolRegistration.java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolRegistration {
    @Bean
    ToolCallbackProvider inventoryCallbacks(InventoryTools inventoryTools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(inventoryTools)
            .build();
    }
}
~~~

These Java snippets illustrate wiring **Java method → tool callback → MCP Server tool**, matching Spring AI releases that support the **@Tool** annotation. When implementing, verify exact class names and imports for your pinned version; in some releases, provider registration APIs or tool export mechanisms may differ.

**`@Tool` supplies the tool definition; it does not automatically guarantee the server advertises every capability.** Verify bean wiring, server SDK, transport, and the initialize response. In production systems, the service must enforce data authorization using an authenticated identity; never trust a **userId** parameter generated by the model inside arguments.

### 7.4. What If You Have No Resource or Prompt Handlers Yet?

Do not enable the **resources** capability just because your Spring Boot project has a **resources/** directory; those are two completely different concepts. **MCP resources** are content items exposed through the MCP interface, usually with URIs and a **resources/read** handler. Likewise, a **system prompt** written directly in ChatClient does not turn an MCP Server into one with the **prompts** capability.

When adding resources or prompts later, register handlers using your starter's APIs, test **resources/list / resources/read** or **prompts/list / prompts/get**, and confirm the initialize JSON reflects the published capability.

## 8. The Golden Rule of STDIO: stdout Is Strictly for MCP

STDIO uses standard streams as the protocol channel. A valid JSON-RPC message can be broken if the program prints arbitrary text alongside it:

~~~text
[WRONG - stdout]
Starting Spring Boot...
Inventory MCP Server started!
{"jsonrpc":"2.0","id":1,"result":{...}}
~~~

The MCP Client reads stdout as protocol data and may report a parse error or close the connection immediately upon encountering a malformed line. Therefore, with STDIO:

- Do not use **System.out.println** for business, startup, or debug logs.
- Turn off the banner and any free-form startup output on stdout.
- Configure your logger to write to **stderr** or a file, never stdout.
- Reserve **stdin** for protocol input; do not use **Scanner(System.in)** to prompt an operator.
- If launching via a wrapper script, the script must not print a banner to stdout before handing control to the server.
- Ensure proper character encoding and avoid mixing multiple formats into the stream.

### 8.1. Example Logback Configuration Writing to stderr

If your project uses Logback, an **illustrative** configuration for **logback-spring.xml**:

~~~xml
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
~~~

This example applies only when Logback is the chosen logging system; if your project uses another logging framework, its equivalent configuration must direct diagnostic output to **stderr**. Do not alter logging config just to "hide errors": you still need logs for diagnostics, without letting logs corrupt JSON-RPC.

### 8.2. Real Messages Differ from Multi-Line JSON Examples

For readability, JSON in this article is formatted across multiple lines. However, with a STDIO transport that frames messages by line, payloads must be serialized properly. Example **shape of a single-line message**:

~~~json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"warehouse-assistant","version":"1.0.0"}}}
~~~

Do not use ad-hoc **println** calls to send commands yourself; let the MCP SDK manage reading/writing, flushing, request IDs, and lifecycle. During manual testing, a blank line, badly encoded Unicode, or invalid output can cause unpredictable failures.

## 9. Verifying serverInfo and Capabilities with an MCP Client

After launching a STDIO MCP Server, the right way to verify it is to use a compatible MCP Client/host to:

1. Launch the process with the proper **command + arguments**.
2. Receive the initialize result and read **serverInfo.name**, **serverInfo.version**, **protocolVersion**, and **capabilities**.
3. Compare them against the intended published metadata/configuration.
4. Send **notifications/initialized** as required by the lifecycle.
5. If **tools** is present, call **tools/list** and verify the **get_stock** tool and its **inputSchema**.
6. Send **tools/call** with valid arguments, read the result, and inspect logs on stderr.
7. Send invalid requests and confirm no sensitive data leaks in errors.

### 9.1. Example Launch Configuration from a Host

Some MCP Hosts can describe a STDIO server using a JSON block like this:

~~~json
{
  "mcpServers": {
    "inventory": {
      "command": "java",
      "args": [
        "-jar",
        "/absolute/path/inventory-stdio-mcp.jar"
      ]
    }
  }
}
~~~

**This is a common host configuration format, not the required format of the Spring AI MCP Client starter.** With Spring AI, check the STDIO MCP Client properties or programmatic client builder APIs for your release. Windows and Linux environments differ in path conventions, separators, and process environments; configure absolute paths suited to the deployment machine.

### 9.2. Tool Discovery Must Verify Both Name and Schema

Minimal **tools/list** response example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_stock",
        "description": "Look up the available inventory quantity for a SKU",
        "inputSchema": {
          "type": "object",
          "properties": {
            "sku": {
              "type": "string",
              "description": "Item SKU code"
            }
          },
          "required": ["sku"]
        }
      }
    ]
  }
}
~~~

A tool's metadata/schema can vary depending on how Spring AI inspects the Java method. Compare against the **actual returned schema** and verify the model can produce arguments of the right types; overly vague tool descriptions often cause models to pick the wrong tool or malformed arguments.

### 9.3. Calling the Tool After Discovery

Request:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_stock",
    "arguments": {
      "sku": "SKU-18"
    }
  }
}
~~~

Illustrative response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"SKU-18\",\"available\":42}"
      }
    ],
    "isError": false
  }
}
~~~

**42** is sample data. Depending on the protocol/SDK version, a tool result may also include structured content. The key point is that the request was handled by **get_stock** on the **right server**, rather than the model guessing inventory quantities from prior knowledge.

## 10. Keeping Metadata and Handlers Consistent

A good MCP Server does more than start up cleanly—it must **accurately declare what it actually supports**.

| Situation | Problem | How to handle |
|---|---|---|
| Empty or unstable **serverInfo.name** | Hard to identify the server and correlate logs. | Set a fixed, domain-meaningful name. |
| **serverInfo.version** mismatches deployed build | Causes confusion during rollbacks or debugging. | Keep it synchronized with release/build metadata. |
| **tools** enabled with no tool handler registered | Client sees the capability but cannot invoke any tool. | Register a provider and test **tools/list / tools/call**. |
| **resources** enabled with no resource reader | Resource read methods fail with errors. | Advertise only when handlers and access controls are in place. |
| **prompts** enabled with no prompt provider | Client expects **prompts/list/get** to work. | Register the right provider or remove the capability. |
| **tools.listChanged** enabled without emitting notifications | Client may assume the list updates automatically. | Implement notifications or stop advertising the flag. |
| Tool registered but **tools** not advertised | Host may skip tool discovery altogether. | Check server/SDK configuration and initialize response. |
| Server version bumped with breaking tool schema change | Clients with cached tools send invalid arguments. | Version contracts, test older clients, refresh discovery. |
| Client uses an incompatible protocol version | Handshake or subsequent calls fail. | Use compatible SDKs and verify initialize result before proceeding. |

Note also that **server capabilities do not provide authorization**. Advertising **tools** does not mean every user may call every tool, or read every SKU. Identity and permissions must be checked on the server/service from an authenticated context, while the host restricts which tools are exposed to ChatClient.

### 10.1. Identity Is Not Authentication Proof

**serverInfo.name** may claim "inventory-stdio-mcp"; any program can advertise that name. Name and version **do not prove a binary is trusted, came from the right publisher, or has permission to run**. With STDIO, the host must control the exact command launched, allowed binaries/scripts, hashes/signatures where required by policy, OS permissions, environment variables, and secrets passed to the process.

Name and version are primarily for **identification and observability**. They do not replace binary trust checks or authorization checks in business services.

### 10.2. Never Put Secrets in Metadata

Do not embed tokens, passwords, account details, or personal information in server name, server version, tool descriptions, or schemas. Those fields are exchanged across components and often appear in telemetry or debug logs. For a STDIO server, pass secrets via secure operational mechanisms in the runtime environment; never emit secrets over stdout outside controlled and authorized tool results.

## 11. Version Compatibility Across Layers

When talking about "upgrading versions," specify which layer is changing:

- **Upgrading Spring AI/MCP SDK**: may change starters, annotations, provider registration APIs, automatic capability inference, or schemas.
- **Upgrading implementation version**: updates the program's release version; does not by itself change the protocol version.
- **Upgrading protocol version**: may introduce new methods or alter capability contracts/requirements.
- **Upgrading tool schema**: changes types/arguments of **get_stock**; affects clients that discovered and cached the old tool definition.

For example, server implementation **1.2.0** supports a single tool **get_stock(sku)**. In release **1.3.0**, the team adds **get_reorder_threshold**. If the tool list only changes on process restart, clients rediscover tools in a new session. If tools can change while the process is running and the server actually emits events, the updated server should advertise **tools.listChanged: true**.

Never assume "version >= 1.3.0 guarantees `get_reorder_threshold` exists" unless you control a tightly coupled distribution contract. The safe approach is to read **capabilities**, read **tools/list** for the active session, and verify authorization.

## 12. Diagnosing STDIO Initialization Failures

Handshake failures are easily blamed on "the MCP Server isn't running" even when the root cause is stream corruption or metadata mismatch.

| Symptom | Common cause | How to verify/fix |
|---|---|---|
| Client reports a JSON parse error as soon as the process opens | Spring Boot banner, logger, or wrapper script prints to stdout. | Inspect raw stdout; move logs to stderr, disable banner and stray output. |
| Client receives no initialize response | Process exited, wrong path, bad command/args, or blocked waiting on wrong input. | Check exit code, stderr, and how the host spawns the process. |
| Initialize response lacks name/version or has wrong structure | Metadata/config not mapped properly, incompatible SDK. | Inspect actual received **serverInfo**; verify config and dependencies. |
| Client sees no tools | **tools** not advertised, provider not registered, tool discovery didn't run. | Check initialize output, bean registration, and **tools/list**. |
| **tools/list** shows tool name, but **tools/call** fails | Handler not executing, argument schema mismatch, permission denied. | Inspect tool callback, service, and stderr logs with correlation IDs. |
| Client sends **resources/read** when server doesn't support it | Server did not advertise **resources**. | Check capabilities before calling; use fallback or report unavailable. |
| Call executes, but no tool result returns | Process hung, stdout corrupted, serialization failure, timeout, or slow backend. | Inspect stderr, timeouts, and protocol stream framing. |
| Works directly in terminal, fails when launched by host | Different working directory, environment variables, PATH, permissions, or runtime path. | Check command/args and the process environment created by the host. |
| Replaced JAR, but client still sees old serverInfo | Old process still running, stale binary path, or un-restarted session. | Verify running process/binary path and open a fresh session. |

### 12.1. Distinguishing Protocol Errors from Business Errors

- **Process/transport error**: unable to connect stdin/stdout, EOF, encoding failure, or timeout.
- **Handshake/protocol error**: malformed initialize, incompatible version, invalid JSON-RPC, calling an unsupported method.
- **Tool execution error**: **get_stock** receives a nonexistent SKU, user lacks access, or backend data source is unavailable.

A tool reporting that a SKU was not found **does not** mean `serverInfo` or the `tools` capability is wrong. Conversely, an initialize failure **must not** be turned into an answer saying "SKU is out of stock." Error layers must remain distinct in logging and in the final ChatClient response.

## 13. Testing to Confirm Accurate Declarations

A minimal test suite for a STDIO server can be organized as follows:

| ID | Test condition | Pass criteria |
|---|---|---|
| **T01 – Process startup** | Host launches JAR/executable. | Process stays alive and accepts initialize; stdout has no banner/stray logs. |
| **T02 – Identity** | Client sends initialize. | **serverInfo.name = inventory-stdio-mcp**, **serverInfo.version = 1.2.0**. |
| **T03 – Protocol** | Client sends a supported protocol version. | Server returns a compatible version and completes the initialize lifecycle. |
| **T04 – Unsupported version** | Use incompatible client/server versions. | Client handles the error cleanly without continuing tool calls under false assumptions. |
| **T05 – Tools capability** | Server has tool handler configured. | Initialize includes **tools**; **tools/list** lists **get_stock**. |
| **T06 – Tool schema** | Inspect **get_stock.inputSchema**. | Includes string parameter **sku** and required constraints. |
| **T07 – Tool execution** | Send **get_stock(sku = SKU-18)**. | Returns accurate tool result from service; no logs mixed into stdout. |
| **T08 – Invalid arguments** | Send unknown/missing SKU. | Returns a valid error without executing on invalid input. |
| **T09 – Missing capability** | Run server with tools only. | Does not advertise **resources/prompts**; host does not call missing groups. |
| **T10 – Handler consistency** | Enable capability in a test env without registering a handler. | Test catches the unfulfilled capability promise. |
| **T11 – Crash/restart** | Kill process while awaiting a tool call. | Client reports error and releases session; does not hang or blindly retry writes. |
| **T12 – Security** | User lacks permission to read a SKU from another warehouse. | Server/service denies access; metadata and tool availability do not bypass authorization. |
| **T13 – Logging** | Emit INFO/WARN/ERROR logs from the service. | Logs go to stderr or a dedicated sink; stdout contains only MCP messages. |
| **T14 – Version change** | Swap JAR for a release with an added tool. | New session receives updated **serverInfo.version** and updated tool list. |

### 13.1. Testing the Handshake Without an LLM

To verify **serverInfo** and **capabilities** are right, test directly with an MCP Client/Inspector or an integration test using the MCP SDK. You do not need natural-language prompts via ChatClient to validate initialize; model tool-selection behavior is non-deterministic.

Conversely, to test the **ChatClient → ToolCallback → MCP Client → MCP Server** integration path, you can use a fake model returning deterministic tool calls or a real model in end-to-end tests with appropriate tolerance. Separating layers ensures metadata bugs are not mistaken for prompt or tool-selection bugs.

### 13.2. Structure of a Test Report to Record

A test report can record:

~~~text
Server process:          inventory-stdio-mcp
Server implementation:   1.2.0
Transport:               STDIO
Protocol (negotiated):   [actual value from initialize]
Server capabilities:     tools
Discovered tools:        get_stock
Initialize:              PASS
Stdout protocol purity:  PASS
Tool call get_stock:     PASS
Authorization negative:  PASS
Unexpected output:       NONE
~~~

The bracketed **[actual value from initialize]** emphasizes that you should not hardcode the protocol version based on server name/version. Items like tokens, API keys, customer content, or sensitive logs do not belong in the test report.

## 14. Hands-On Exercise

Build a **Spring AI MCP Server over STDIO** named **inventory-stdio-mcp**, implementation version **1.2.0**, exposing the **get_stock** tool with a string parameter **sku**. Test data has SKU **SKU-18** with stock **42**. No resources or prompts are needed yet.

### Implementation Requirements

1. Choose an MCP Server starter with STDIO transport compatible with your project's Spring AI version.
2. Declare the server name and version; turn off the banner and redirect logs to stderr.
3. Create the inventory lookup service and appropriate tool callback.
4. Advertise only **tools** since that is the registered capability; do not enable resources, prompts, or completions without handlers.
5. Use an MCP Client/Inspector to launch the process, initialize, and read **serverInfo**, **protocolVersion**, and **capabilities**.
6. Call **tools/list** and **tools/call** and verify the output.
7. Reproduce two failure cases: once deliberately turning the banner on stdout to observe the parse failure, and once querying a nonexistent SKU.
8. Outline how you would add **prompts** in the next release, including required handlers and capability update conditions.

### Self-Check Questions

**Question 1.** Why does changing **serverInfo.version** from **1.2.0** to **2.0.0** not mean the server automatically supports a new protocol version?

**Suggested answer:** server version is only implementation metadata. Protocol version is proposed, selected, and verified during initialize according to the SDK/protocol versions supported by both sides.

**Question 2.** The server returns **capabilities: {tools: {}}**. Can you call **get_stock** immediately?

**Suggested answer:** you must ensure initialization completed, call **tools/list** to confirm **get_stock** exists and check its schema, and enforce permissions. The `tools` capability only states that the server exposes the tools group.

**Question 3.** The server enables **resources: {}** without a **resources/read** handler. What goes wrong?

**Suggested answer:** metadata and implementation contradict each other, causing compliant clients to invoke an advertised feature that has no handler. Either register the proper handler or stop advertising the capability.

**Question 4.** What consequence can a line like "Spring Boot started" printed to stdout of a STDIO server cause?

**Suggested answer:** the client assumes it is a protocol message, hits a parse/framing error, and may fail to complete the handshake. Use stderr for logs, disable the banner, and check wrapper scripts.

**Question 5.** In the initialize request, the client advertises **sampling**. Does that automatically give the MCP Server **tools** or **prompts**?

**Suggested answer:** no. Sampling is a client/host capability allowing the server to request model completions; tools/prompts are server capabilities that must be backed by their own server-side handlers.

## 15. Takeaways When Building Your First MCP Server

- **serverInfo.name and serverInfo.version** identify the MCP Server implementation; **protocolVersion** specifies the MCP contract version for the session.
- **Capabilities** are a commitment to implemented feature groups: **tools**, **resources**, **prompts**, **logging**, **completions**, and corresponding extensions.
- **listChanged** and **subscribe** are optional attributes; they do not appear automatically just by enabling a capability group.
- **Register handlers first and advertise capabilities consistently**; the client must still discover concrete tools, enforce authorization, and handle runtime errors.
- With **STDIO**, **stdin/stdout are the protocol channel**, and **stderr is for logs**; stray output on stdout can break the MCP connection.
- **Spring AI ChatClient** uses tools discovered by the MCP Client through callbacks; ChatClient does not decide the server's identity or capabilities.
- Configuration and APIs evolve across Spring AI/MCP SDK releases: inspecting the initialize response and live calls is the reliable way to verify your server's declarations.

When server name, version, and capabilities are declared accurately, the MCP Client has a reliable foundation to connect, discover tools, and pass business results to ChatClient. This is the groundwork for expanding a **SPRING_AI_MCP** STDIO Server from a single inventory lookup tool to resources, prompts, and controlled business operations.
