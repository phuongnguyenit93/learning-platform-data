# MCP and Its Relationship with Tools, Models, and Applications

Model Context Protocol (MCP) is an open protocol that standardizes how applications connect to external context sources and tools. In a Spring AI system, MCP enables an application to connect to MCP servers to discover and invoke tools, resources, or prompts provided by those systems. Spring AI can adapt MCP tools into `ToolCallback` instances so `ChatClient` can include them in the model's tool-calling lifecycle.

MCP is neither a language model nor an autonomous agent that decides goals on its own. MCP specifies how components exchange messages and capabilities. The application still orchestrates model calls, decides which tools are exposed, enforces execution authorization, and validates results before using them.

## 1. What Problem Does MCP Solve?

If every application integrates directly with every external system, engineering teams must build and maintain many bespoke adapters. For example, a customer support application might need to connect to a CRM, a document repository, an order system, and a calendar. Each API has its own authentication scheme, parameter definitions, and response format.

MCP defines a unified protocol for clients to discover and invoke capabilities published by servers. A single MCP server can wrap an integration with one system, and multiple different MCP hosts can consume that server through a compatible protocol.

MCP standardizes communication and capability descriptions. It does not solve every integration concern on its own: user authentication, business authorization, data scoping, result trustworthiness, and monitoring remain the responsibility of the application and its deployment platform.

## 2. Three Roles: Host, Client, and Server

In MCP architecture, distinguish three roles:

| Role | Responsibility | Example in a Spring AI System |
| --- | --- | --- |
| MCP Host | Application hosting the user experience and coordinating MCP connections | Spring Boot app with `ChatClient`, business logic, and one or more MCP clients |
| MCP Client | Maintains a connection with one MCP server, exchanges messages, and invokes published capabilities | Synchronous or asynchronous MCP client embedded in the application |
| MCP Server | Exposes tools, resources, prompts, or other capabilities over the MCP protocol | Service wrapping CRM, order data, a document store, or internal systems |

One host can manage multiple MCP clients; each client typically connects to one server. A server may run as a separate process over `stdio` or as a remote service over an HTTP transport supported by the protocol version.

Key point: the model generally does not connect directly to the MCP server. The host/client fetches tool descriptions from the MCP server, translates them into tool definitions understood by the model/provider, and orchestrates execution. The model proposes a tool call; the application validates it and decides whether to execute it.

## 3. Relationship Diagram Across Application, MCP, and Model

```mermaid
flowchart TD
    U[User] --> A[Spring Boot App / MCP Host]
    A --> C[ChatClient and ChatModel]
    A --> MC[MCP Client]
    MC <-->|MCP protocol| S1[MCP Server: CRM]
    MC <-->|MCP protocol| S2[MCP Server: Documents]
    C <-->|Model provider API| M[LLM]
    M -->|Proposes tool call| C
    C -->|ToolCallback| MC
    MC -->|MCP result| C
    C -->|Tool result and follow-up prompt| M
    C --> A
    A --> U
```

The application sits at the center of orchestration. An MCP server does not need to know which specific model is being used. Likewise, the model does not need to know MCP protocol details once the host converts tools into the provider's tool-calling format.

## 4. Core Capabilities an MCP Server Can Expose

MCP defines several capability types. The three most common are tools, resources, and prompts:

| Capability | Purpose | Who Typically Decides to Use It? |
| --- | --- | --- |
| Tools | Perform actions or parameterized queries, such as looking up an order or creating a ticket | Model may propose invoking; host executes via client after applying policy |
| Resources | Expose data by URI, such as documents, records, or reference content | Application/host usually selects and reads resources to inject context into the flow |
| Prompts | Provide parameterized prompt templates or guided workflows | Application or user selects the appropriate prompt |

MCP also includes optional capabilities such as sampling, roots, or elicitation depending on the protocol version and client/server implementations. Not every server supports every capability; clients negotiate capabilities during initialization and only use supported features.

### Tools

A tool is a named operation with a description and input schema. For example, `lookup_order` might accept `orderId` and return order status. The MCP server publishes descriptions and schemas; the client lists tools and invokes a tool by name with arguments.

Tools are commonly used in LLM tool calling. However, tools can also be invoked directly by application logic without model involvement. In both cases, the backend must validate parameters and enforce access permissions.

### Resources

A resource represents data readable by the client via URI. For example, `company://policies/refunds` might represent a refund policy document. A resource does not automatically become a tool that the model is allowed to invoke. The application can read the resource, verify permissions, select relevant sections, and inject the content into `Prompt` as context.

### Prompts

An MCP server prompt is a content template that can accept arguments. The application can discover available prompts, request a specific prompt, and use the output in a conversation flow. MCP prompts do not replace application-controlled system instructions; review prompt contents before use, especially when the server sits outside your trust boundary.

## 5. Protocol and Connection Lifecycle

MCP exchanges messages based on JSON-RPC 2.0. Requests carry a method and parameters; responses carry a result or error; notifications are messages expecting no response.

A typical client/server lifecycle includes:

1. **Transport connection:** client opens a connection using the configured transport.
2. **Initialize:** both sides exchange protocol versions, client/server info, and capabilities.
3. **Initialized:** client signals initialization completion per protocol flow.
4. **Discovery:** client lists tools, resources, prompts, or relevant capabilities.
5. **Usage:** client reads resources, retrieves prompts, or invokes tools.
6. **Shutdown:** client closes the session/transport and releases resources following the application lifecycle.

Two common transport types:

- **stdio:** client spawns or connects to a server process via standard input/output. Typically suited for local servers or managed child processes alongside the application.
- **Streamable HTTP:** client communicates with a remote server over HTTP using the streaming-capable MCP transport. Older versions may use HTTP+SSE; pick a transport compatible with both client and server.

Do not assume every MCP server uses the same transport configuration. Endpoints, authentication, sessions, timeouts, and shutdown behavior must be configured to match the server and SDK version.

## 6. How Spring AI Connects to MCP

Spring AI integrates the MCP Java SDK and provides client/server components along with adapters converting MCP tools into Spring AI tool abstractions.

On the client side, synchronous and asynchronous clients are typically represented by `McpSyncClient` and `McpAsyncClient`. For tool calling, `SyncMcpToolCallbackProvider` or `AsyncMcpToolCallbackProvider` can expose MCP tools as a `ToolCallbackProvider` for `ChatClient`.

The integration architecture can be layered as:

- **MCP transport/client:** manages connections, initialization, discovery, and calls to the MCP server.
- **Tool callback provider:** converts MCP tool definitions and invocations into Spring AI-compatible callbacks.
- **ChatClient/ChatModel:** delivers tool definitions to the model and handles tool calls per the AI provider's protocol.
- **Business service:** enforces permissions, business rules, and output validation.

Starter names, packages, configuration keys, and APIs can vary across Spring AI versions. Use a consistent BOM and consult the documentation for your installed release instead of mixing snippets across versions.

## 7. Using MCP Tools in ChatClient

Suppose the application has configured an MCP client connecting to an order server and exposes an `McpSyncClient` bean. You can create a provider for the tools published by the server:

```java
import io.modelcontextprotocol.client.McpSyncClient;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolConfiguration {

    @Bean
    ToolCallbackProvider orderMcpTools(McpSyncClient orderMcpClient) {
        return new SyncMcpToolCallbackProvider(orderMcpClient);
    }

    @Bean
    ChatClient orderAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider orderMcpTools) {
        return builder
                .defaultToolCallbacks(orderMcpTools)
                .build();
    }
}
```

This illustrates wiring for an MCP sync client; verify exact package and constructor signatures against your project's Spring AI and MCP SDK versions. The MCP client starter may auto-configure clients from transport properties and may register a tool callback provider bean automatically depending on version and configuration. Avoid manually registering a duplicate provider if auto-configuration already creates one, as the model may see duplicate tool names.

Once the tool callbacks are registered, a service can call:

```java
String answer = orderAssistant.prompt()
        .system("You assist with order lookups. Only use information returned by the tools.")
        .user("Check the status of my order ORD-1042.")
        .call()
        .content();
```

The model can select an appropriate tool based on its description and schema. Spring AI coordinates the callback to dispatch the call through the MCP client, receive the result, and feed the tool result back into the conversation. If the model does not request a tool, the application still receives a normal response.

Never treat a tool's presence in the list as proof that a user is authorized to call it. When a tool accesses user-scoped data, the callback or MCP server-side service must identify a trusted principal and check permissions on every invocation.

## 8. Lifecycle of an MCP Tool Call

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Boot Host
    participant L as LLM via ChatModel
    participant C as MCP Client / ToolCallback
    participant S as MCP Server
    U->>A: Ask order status
    A->>L: Prompt + tool definitions
    L-->>A: Tool call lookup_order(arguments)
    A->>C: Execute callback
    C->>S: tools/call
    S-->>C: Tool result
    C-->>A: Callback result
    A->>L: Tool result in next turn
    L-->>A: Final answer
    A-->>U: Validated content
```

This process can span multiple tool-call rounds. A single model response may propose multiple tools or continue requesting tools after receiving earlier results. The application must cap iteration counts, total duration, and budgets to prevent non-terminating loops.

## 9. Exposing Spring AI Tools via an MCP Server

MCP also works in reverse: a Spring Boot application can expose its capabilities to external MCP hosts. Spring AI can register Java methods as tools via `ToolCallbackProvider`, and the MCP server starter can publish those tool callbacks over MCP.

Example declaring a tool service:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
class OrderTools {

    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up the status of an order the caller is authorized to view")
    OrderStatus lookupOrder(
            @ToolParam(description = "Order ID to look up") String orderId) {
        return orderService.getAuthorizedOrderStatus(orderId);
    }
}
```

Registering those methods as callbacks:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderToolConfiguration {

    @Bean
    ToolCallbackProvider orderTools(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderTools)
                .build();
    }
}
```

When using a compatible MCP server starter, the server adapter registers and publishes the callback provider as MCP tools. Server configuration, transports, capabilities, and registration details vary by WebMVC/WebFlux starter type or SDK version. Check your project release guide before deploying.

In this example, `getAuthorizedOrderStatus` must perform real authorization. The `@Tool` annotation only describes the tool and schema; it does not add access control or caller authentication automatically.

## 10. MCP Tools, Spring AI Tools, and Standard APIs

These concepts are related but distinct:

| Component | Role |
| --- | --- |
| Spring AI `@Tool` / `ToolCallback` | How a Spring AI app describes and executes functions callable by a model |
| MCP tool | Tool published by an MCP server following MCP schema and protocol |
| MCP client | Component that discovers/invokes an MCP server over MCP transport and messages |
| REST/gRPC API | Conventional service interface; does not automatically become MCP just by exposing HTTP endpoints |
| LLM function/tool calling | Mechanism where the model proposes calling a tool in a provider-supported format |

Spring AI acts as the bridge between model tool calling and MCP tools. `ToolCallback` is Spring AI's internal abstraction; MCP defines the exchange protocol between client and server. An application can use tool callbacks unrelated to MCP, or connect to an MCP server and adapt its tools into callbacks.

## 11. Resources and Prompts in Spring AI Applications

Not every MCP capability is used as a tool callback. For resources, an application can:

1. List resources published by the server.
2. Choose URIs based on the use case and user permissions.
3. Read contents via the MCP client.
4. Verify provenance, freshness, data type, and access rights.
5. Inject only necessary content into system/user context along clear trust boundaries.

For prompts, an application can list and fetch prompt templates from the server, pass arguments, and use the result to build a `Prompt` or messages for `ChatClient`. Prompts originating from external servers must be reviewed and must never automatically override application-controlled system instructions.

Reading resources or fetching prompts may require direct MCP client APIs. Do not assume registering a `ToolCallbackProvider` automatically turns all resources and prompts into model-callable tools.

## 12. MCP Security and Trust Boundaries

MCP expands system reachability, so connections and tools must be governed as security boundaries:

- **Server authentication:** connect only to configured, trusted servers; verify endpoints, certificates, and server identity when required by the transport.
- **Client authentication:** use transport-appropriate credentials such as tokens or OAuth per server configuration; never embed secrets in source code.
- **Least privilege:** expose and allow only necessary tools; restrict resources or directories accessible to the server.
- **Per-user authorization:** propagate identity/tenant securely and enforce permissions on every action; never trust model-generated `userId` values.
- **Schema validation:** validate arguments, types, lengths, ranges, and required fields.
- **Human approval:** require confirmation for impactful actions such as deleting data, sending notifications, payments, or permission changes.
- **Tool outputs:** treat MCP server responses as untrusted data requiring inspection; filter sensitive fields and guard against prompt injection before feeding into the model.
- **Transport:** secure remote traffic with TLS and proper authentication; for `stdio`, lock down executables, arguments, environment variables, and process privileges.

Never grant an MCP server broader permissions than required. A tool named `search_files` should not be able to read the entire host filesystem if the use case only needs a single bounded data directory.

## 13. Reliability, Timeouts, and Error Handling

An MCP server can become unavailable, respond slowly, change schemas, or return downstream errors. The host should:

- Set timeouts for connection establishment, initialization, capability listing, and individual tool calls.
- Cap retries; retry only transient failures and evaluate operation idempotency.
- Cap total tool calls and conversation rounds per request.
- Apply circuit breakers or bulkheads when one server impacts many requests.
- Handle server restarts, expired sessions, or capability changes.
- Distinguish transport errors, protocol errors, tool errors, and downstream business errors.
- Never return stack traces, tokens, or infrastructure details in user-facing responses.

For side-effecting tools, a timeout does not guarantee the operation did not execute. Before retrying, inspect operation state or use idempotency keys to avoid duplicate execution.

## 14. Observability and Version Management

To trace a multi-layer invocation, emit structured metadata:

- Business request correlation ID and trace/span IDs.
- MCP server name, version, transport, and connection state.
- Tool name, schema version, or discovered capabilities.
- Per-tool-call duration, outcome status, timeouts, and retry counts.
- Model/provider, response ID, and tool-calling round count if applicable.
- Authorization decisions, human approvals, and validation results.

Do not log access tokens, API keys, full sensitive arguments, or resource contents by default. Keep high-cardinality IDs in logs/traces rather than metric labels.

Tool schemas form a contract between server and client. Renaming tools, changing parameter types, or altering result semantics should be treated as compatibility-impacting changes. Version servers, document breaking changes, test client compatibility, and roll out with rollback plans.

## 15. Testing MCP Integrations

Test protocol behavior, tool callbacks, and business behavior:

1. Client initializes successfully and negotiates compatible versions/capabilities.
2. Client discovers the expected tools, resources, and prompts published by the server.
3. Tool schemas map accurately to `ToolCallback`.
4. Tool calls with valid arguments route to the intended server and return expected results.
5. Invalid argument types, missing fields, or out-of-bounds values are rejected.
6. Unauthorized users cannot read resources or execute tools.
7. Tool outputs containing sensitive data or prompt injection are filtered and handled safely.
8. Server timeouts, disconnects, protocol errors, and schema mismatches are handled safely.
9. Side-effecting tools do not execute twice on retries.
10. Models cannot invoke tools outside the request's permitted list.

Use mock MCP servers or local test servers to verify protocol behavior without depending on production services. Integration tests against real servers should use least-privilege credentials and test datasets.

## 16. Self-Check

1. How do MCP Host, MCP Client, and MCP Server differ in responsibility?
2. Why is MCP neither a model nor an agent?
3. How do tools, resources, and prompts differ in purpose?
4. When a model proposes a tool call, which component actually executes the MCP operation?
5. How does Spring AI use `ToolCallbackProvider` to connect MCP tools with `ChatClient`?
6. Why do MCP resources and prompts not automatically become tools for the model?
7. What checks are required before an MCP tool is permitted to modify data?
8. How should you handle an MCP server timeout when the tool may have already executed?

MCP establishes a common contract between applications and services providing context or tools. In Spring AI, MCP clients connect to servers, tool callback providers adapt MCP tools into `ChatClient`, and models only propose actions based on tool definitions. The Spring Boot application remains responsible for orchestration, authorization, data validation, and deciding which outputs may be used.
