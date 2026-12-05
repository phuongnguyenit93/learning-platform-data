# Roles of Spring AI, the MCP Java SDK, and Spring Boot Starters

In a Java application using a Large Language Model (LLM), the question "how can AI call business systems?" actually spans multiple distinct layers. **Spring AI** helps the application work with models and tools using the Spring programming model; **Model Context Protocol (MCP)** specifies how an AI application exchanges messages with systems providing tools, resources, and prompts; the **MCP Java SDK** implements that protocol at the Java level; and **Spring Boot Starters** configure and wire these components so a Spring Boot application can be deployed faster.

This lesson belongs to the *Spring AI MCP Overview and Architecture* chapter and focuses on defining the responsibility boundaries of each layer, how they collaborate when building an MCP Server and Client, and the consequences of these choices for transport, authorization, and testing. Understanding these layers clearly helps avoid confusing a Java method annotated with `@Tool`, a tool exposed over MCP, and whether an LLM is actually permitted to invoke that tool.

## 1. The Big Picture: From ChatClient to Business Systems

Consider a customer support application answering the question "Has order DH-42 been delivered?". The language model does not query the orders database directly. Instead, the application can let the model use a lookup tool exposed by the order system over MCP.

```mermaid
flowchart LR
    U["User"] --> H["Spring Boot AI Application<br/>ChatClient + ChatModel"]
    H <--> LLM["Language Model"]
    H --> A["Spring AI MCP Adapter<br/>ToolCallback"]
    A --> C["MCP Java SDK<br/>Client"]
    C <-->|"MCP over transport<br/>STDIO or HTTP"| S["MCP Java SDK<br/>Server"]
    S --> B["Spring Boot MCP Server<br/>Spring Boot Starter"]
    B --> T["Business Tool<br/>OrderService"]
    B --> R["Resource / Prompt<br/>if published"]
```

The diagram depicts **logical roles**—each box does not have to be a separate process. An MCP Server can be a local Java process running over STDIO or a standalone service accessed over HTTP. Spring AI MCP integrates into the application on the Client or Server side; Spring Boot Starters instantiate and wire the corresponding objects using Spring Boot auto-configuration.

The basic flow consists of two phases:

1. **Initialization and discovery:** the MCP Client establishes a connection with the MCP Server, performs the handshake (`initialize`), exchanges supported capabilities, and queries the tool list if needed (`tools/list`). Likewise, the Client can discover resources and prompts when the Server supports those capabilities.
2. **Tool invocation on demand:** `ChatClient` sends context to the model. When the model proposes using a tool, Spring AI's execution layer routes the call through the MCP Client; the MCP Server validates the request, invokes the business service, and returns the result. The application can pass the result back to the model to generate the response.

**Key point:** the model proposes using a tool based on descriptions and context; **the application and MCP Server** are the components that must decide which tools may run, with what arguments, and under whose authority.

## 2. What Is Each Component Responsible For?

| Component | Primary Responsibility | Example in the Order System |
| --- | --- | --- |
| **Spring AI** | Provides `ChatClient`, `ChatModel`, tool-calling abstractions, `ToolCallback`, and AI application integrations | Sends the user's question to the model and feeds tool results back into conversation |
| **MCP (Protocol)** | Defines the exchange contract between Client and Server, capabilities, and tools/resources/prompts operations | Specifies that Clients can list tools and call `tools/call` |
| **MCP Java SDK** | Implements the MCP protocol for Java: Client/Server, sessions, messages, transports, request/response handling | Sends MCP requests and receives results or errors from the Server |
| **Spring AI MCP Integration** | Bridges Spring AI's tool abstraction with MCP and supports exposing MCP capabilities from a Spring AI app | Converts tools published by an MCP Server into `ToolCallback` instances for `ChatClient` |
| **Spring Boot Starters** | Brings in required dependencies and auto-configures Client/Server, transports, lifecycle, and integration beans from configuration | Initializes an MCP Server or MCP Client connections from `application.yml` |
| **Business Code** | Accesses data, enforces rules, handles authentication/authorization, ensures safe side effects | `OrderService` returns only order data the caller is permitted to view |

### Spring AI: The AI Application Orchestration Layer

Spring AI lets you build applications around `ChatClient` and models without manually handling every model provider's proprietary wire protocol. The `ToolCallback` abstraction provides a uniform interface for exposing callable capabilities to the model. Those tools can run inside the application process or be supplied by a remote MCP Server.

Spring AI can operate **without MCP** when tools are purely internal. MCP becomes valuable when tools must be shared across multiple AI applications, when you want to decouple business ownership from the chat app's release cycle, or when Client and Server need to coordinate over a shared contract.

### MCP Java SDK: The Protocol Layer

The MCP Java SDK implements the MCP protocol in the Java ecosystem. The SDK provides Client/Server primitives, data types, message handling, and corresponding transport implementations. Using the SDK, even a plain Java program can build an MCP Server or Client without Spring Boot or `ChatClient`.

The SDK does not decide which model to call, does not contain order lookup logic, and does not grant data access permissions on its own. Those responsibilities belong to the host application and server-side services.

### Spring AI MCP: The Bridge Between Two Worlds

Spring AI uses MCP integration components to turn tools discovered via a Client into callbacks ready for `ChatClient`. In the reverse direction, business tools declared using Spring AI conventions can be wired into an MCP Server so external Clients can see them over the protocol.

This translation covers **tool names, descriptions, parameter JSON schemas, and result formatting**. It does not mean every Java method or every Spring bean automatically becomes a public tool.

### Spring Boot Starters: The Assembly and Operations Layer

A starter is a dependency bundle paired with auto-configuration: it creates the appropriate Client/Server and transport beans, binds environment properties, manages lifecycle, and integrates with the Spring container. Starters cut down on SDK boilerplate, while the underlying MCP objects still execute the protocol.

Distinguish three operations often conflated into one:

- **Declaring a business method:** a developer defines a tool's functionality.
- **Publishing as an MCP tool:** the MCP Server registers its name, description, and schema, then handles Client calls.
- **Making it usable by `ChatClient`:** the AI application connects to the MCP Server and supplies the corresponding callbacks to tool calling.

You can complete the first step without having completed the other two.

## 3. Where Do the MCP Server and MCP Client Live?

The **MCP Server** is the capability provider. The Server owns or fronts tools, resources, and prompts and decides how to fulfill requests. For example, an orders-department MCP Server might publish the `lookup_order_status` tool and the `orders-policy://shipping` resource.

The **MCP Client** is the component maintaining an MCP session with one specific Server. An AI application acting as **host** can create multiple Clients, each connecting to a different Server: orders, inventory, shipping. Distinguish the host (the application orchestrating users and the model) from the MCP Client (the protocol endpoint for a single Server).

```mermaid
sequenceDiagram
    actor User as User
    participant Host as Spring AI / ChatClient
    participant Model as LLM
    participant Client as MCP Java Client
    participant Server as MCP Java Server
    participant Service as OrderService

    Note over Client,Server: Connect, initialize, and discover capabilities
    Client->>Server: tools/list
    Server-->>Client: Name, description, input schema
    User->>Host: "Where is order DH-42?"
    Host->>Model: Question + available tools
    Model-->>Host: Request lookup_order_status("DH-42")
    Host->>Client: ToolCallback invokes tool
    Client->>Server: tools/call + arguments
    Server->>Service: Look up and check permissions
    Service-->>Server: Order status
    Server-->>Client: Structured result or error
    Client-->>Host: Tool result
    Host->>Model: Result for composing reply
    Model-->>Host: Answer
    Host-->>User: Status information
```

In practice, tool discovery can happen and refresh according to the Client's lifecycle rather than before every single question. The protocol version and capabilities advertised by the Server determine which methods can be invoked.

### Three Main Capability Types

| MCP Capability | Function | When Used |
| --- | --- | --- |
| **Tools** | Publishes an operation with name, description, input schema, and output. Client invokes via `tools/call` | Order lookup, shipping quote, support ticket creation; pay special attention to write operations |
| **Resources** | Provides content identified by URI; Client explicitly reads per Server capabilities | Policy documents, business metadata, reference datasets |
| **Prompts** | Provides prompt templates that can accept arguments; Client retrieves them for conversation workflows | Incident analysis templates, order inspection guides |

All three capabilities flow over MCP, yet **they do not share the same consumption mechanism in `ChatClient`**. Tools can be converted into `ToolCallback` instances so the model can request calls; resources and prompts typically require application code to discover, read/select, and inject them into appropriate context. Simply connecting to an MCP Server does not guarantee all Server resources and prompts appear automatically in prompts sent to the model.

## 4. Choosing Dependencies and Transport by Role

The artifact names below illustrate common Spring AI starter families; select Spring AI, Spring Boot, and MCP Java SDK versions that are **compatible within the same release train**, consulting your project's BOM and documentation.

| Component to Build | Commonly Used Starter | Best Suited For |
| --- | --- | --- |
| MCP Server using **STDIO** | `spring-ai-starter-mcp-server` | Tool process launched locally by the host |
| MCP Server running **Spring MVC** | `spring-ai-starter-mcp-server-webmvc` | Exposing HTTP MCP endpoints in a Spring MVC app |
| MCP Server running **Spring WebFlux** | `spring-ai-starter-mcp-server-webflux` | Exposing HTTP MCP endpoints in a reactive app |
| Basic MCP Client | `spring-ai-starter-mcp-client` | Connecting and managing MCP Clients in Spring Boot, commonly used with STDIO configs |
| MCP Client with WebFlux transport | `spring-ai-starter-mcp-client-webflux` | Applications connecting to MCP Servers over corresponding HTTP/reactive transports |

**STDIO** exchanges messages over standard process streams. The host typically spawns the Server as a subprocess, well suited for local tools, development environments, or desktop applications. Avoid writing arbitrary logs to `stdout` in a STDIO MCP Server because that can corrupt the protocol message stream; use `stderr` or an appropriate logging destination.

**Streamable HTTP** suits network-deployed Servers requiring reverse proxies, transport security, and HTTP operational infrastructure. **HTTP+SSE** appears in earlier MCP implementations and remains relevant when integrating legacy systems; exact configuration and support depend on the SDK/Starter version. Both endpoints must agree on transport and URL paths. Using WebMVC or WebFlux governs how Spring receives HTTP requests, while MCP message framing is handled by the SDK and transport.

| Criterion | STDIO | HTTP (prefer Streamable HTTP when supported) |
| --- | --- | --- |
| Server Location | Typically a local subprocess | Local or networked service |
| Process Management | Host launches, monitors, and terminates it | Service deployment and runtime orchestration |
| Authentication | Primarily relies on process privileges and runtime environment; still requires business permission checks | Requires designing authentication, authorization, endpoint protection, and identity propagation |
| Shareability | Convenient for a single local host | Suitable when multiple hosts share access |
| Typical Failures | Wrong executable, environment variables, subprocess crash, logs polluting stdout | Wrong URL/transport, network failures, timeouts, 401/403, proxy dropping connections |

For an internal system where `OrderService` already runs on Spring MVC, co-locating the MCP Server with the service or placing an MVC adapter in front of it is often straightforward to operate. For developer utilities running on a workstation, STDIO requires minimal network configuration. The final choice depends on deployment topology, security, and exact versions.

## 5. Minimal Example: Exposing a Tool with Spring Boot

Suppose we build an MCP Server for an order status lookup application. The example focuses on the boundary between a Java method, a Spring AI tool, and an MCP Server; returned data is purely illustrative.

### Step 1 — Add the Server-Side Starter

For a Spring Boot MVC Maven project, the MCP dependency can be declared as follows, with versions managed by the project's BOM:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

Beyond this dependency, the application needs the corresponding Spring Boot and Web dependencies for the chosen release. Selecting MVC, WebFlux, or STDIO starter must match the desired transport.

### Step 2 — Write Business Logic and Declare the Tool

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(description = "Look up delivery status by order ID")
    public OrderStatus lookupOrderStatus(
            @ToolParam(description = "Order ID, e.g. DH-42") String orderId) {

        // Mock data for the lesson.
        // A real system must verify permissions before reading the order.
        String status = "DH-42".equals(orderId) ? "IN_TRANSIT" : "NOT_FOUND";
        return new OrderStatus(orderId, status);
    }

    public record OrderStatus(String orderId, String status) {}
}
```

`@Tool` supplies the description for Spring AI's tool-calling layer. `@ToolParam` documents the input meaning to produce clearer tool metadata. Real business logic should live in a dedicated service, validating inputs, caller identity, and access rights on the Server.

### Step 3 — Register the Tool with Spring

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolConfiguration {

    @Bean
    ToolCallbackProvider orderToolProvider() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new OrderTools())
                .build();
    }
}
```

`MethodToolCallbackProvider` is one way to bring `@Tool`-annotated methods into Spring AI's callback system. When the MCP Server auto-configuration of your starter version collects those callbacks, the Server can publish them as MCP tools. Verify the actual descriptions and schemas via `tools/list`; merely having a bean does not prove external clients can see the tool.

Server identity configuration can start with:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
```

`SYNC` specifies the Server processing mode in versions supporting that property; it does not replace transport configuration. For HTTP, select the protocol/endpoint supported by your Starter version and configure security before opening it to other Clients. Exact property names for HTTP mode can vary across Spring AI/MCP release lines, so check the reference documentation for the dependency version pinned in your project.

### Step 4 — Create an MCP Client Connecting to the Server

The example below depicts the case where **the Server runs as a STDIO subprocess**. The Client project uses the `spring-ai-starter-mcp-client` starter and can configure a connection:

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
                - -jar
                - /opt/mcp/orders-mcp-server.jar
```

The Client side must have Java on `PATH` and the JAR file at the specified location. For this STDIO example, the Server must be packaged/run with a STDIO configuration, typically using the matching Server starter; a WebMVC Server exposing only an HTTP endpoint will not automatically act as a STDIO Server when launched with the command above. When deploying HTTP instead of STDIO, use the starter and connection properties matching the transport exposed by the Server.

If the Client application also uses Spring AI `ChatClient`, wiring tools into chat looks like:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportChatConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder,
                                 ToolCallbackProvider mcpTools) {
        return builder
                .defaultToolCallbacks(mcpTools)
                .build();
    }
}
```

This configuration assumes the MCP Client starter provides a `ToolCallbackProvider` bean containing discovered tools and that a `ChatModel` is configured. If the application has multiple `ToolCallbackProvider` beans, select the right MCP bean or combine callbacks explicitly. With the raw SDK, an application can also construct `McpSyncClient`/`McpAsyncClient` and callback adapters using the API of its target version.

**Execution note:** the snippets illustrate two independent deployment styles (a WebMVC Server and a STDIO Client). To run end-to-end, align **one** transport on both ends: either use a STDIO Server matching the Client YAML above, or switch the Client to an HTTP connection matching the WebMVC Server. Pin dependency versions and configure the model before running. This separates tool-registration problems from network-connectivity problems.

## 6. Which Layer Do Tools, Resources, and Prompts Flow Through?

An MCP Server can publish multiple capabilities at once, but Spring AI supports them through different consumption paths.

**For tools:** Server code registers a tool handler; the SDK renders it as a description and schema in `tools/list`; the MCP Client receives metadata and Spring AI's integration layer turns it into a callback; `ChatClient` lets the model request calling that callback. This is the most direct integration path for Q&A scenarios tied to business actions.

**For resources:** the Server exposes URIs and content or resource catalogs; the Client discovers and reads them via corresponding MCP APIs. The application decides when to fetch a resource, whether to include its contents in prompts or search indexes, and how to filter access rights. Resources do not automatically become the model's "memory."

**For prompts:** the Server publishes prompt names, descriptions, and accepted arguments. The Client can fetch prompt templates, and the application chooses where to insert them into the model interaction flow. Prompts supplied by a Server are external inputs whose provenance and trust level must be evaluated, especially if the Server lies outside the application's security boundary.

Design examples for the order domain:

| Need | MCP Capability | How the Client Uses It |
| --- | --- | --- |
| "Check whether DH-42 has been delivered?" | Tool `lookup_order_status` | Model invokes when allowed; returns live result |
| "View shipping timeframe policy" | Resource `orders-policy://shipping` | App reads authorized content and injects into context |
| "Draft an outline for a late-delivery reply" | Prompt `late_delivery_reply` | Client fetches template, fills validated arguments, feeds into reply workflow |

This classification keeps abstractions clean: parameterized tasks with execution outputs fit tools; reference documents fit resources; interaction templates fit prompts.

## 7. Authorization Boundaries and Reliability

MCP creates a unified access contract but does not make an application secure by itself. When publishing tools, treat tool invocation as equivalent to a real business API.

1. **Server-side authentication and authorization:** tools reading or modifying orders must identify the user/tenant and check permissions against the resource. The fact that the model sees a tool name does not imply permission to execute it.
2. **Host-side tool scoping:** pass `ChatClient` only the tools required for the current flow, avoiding unnecessary write/delete capabilities. For high-impact operations, require user confirmation before execution.
3. **Parameter validation:** validate order ID formats, string lengths, enum values, and quantity bounds; never assume JSON Schema or the model will block every invalid input.
4. **Keep secrets at the right layer:** service credentials, tokens, and API keys must be managed appropriately—never embed them in tool descriptions, public resources, or logs. Over HTTP, transport authentication and business user identity can be separate concerns.
5. **Mitigate untrusted data:** tool descriptions, resources, and outputs returned from an external MCP Server can contain instructions aimed at hijacking the model. The host must separate business data from application control directives.
6. **Timeouts and side-effect limits:** configure timeouts, call limits, and response size caps. Write tools should support idempotency or duplicate detection so Client retries do not execute them twice.

A STDIO Server running on the host machine can still inherit file-reading privileges or environment variables of the launched process. Controlling executable provenance, launch arguments, and OS permissions is therefore also part of MCP design.

## 8. Reading Errors by Layer for Fast Troubleshooting

| Symptom | Layer to Check | Useful Checks |
| --- | --- | --- |
| Client cannot connect | Transport / MCP Java SDK / Starter | Verify command, path, URL, port, transport type, and initialization logs |
| Connected, but tool is missing | Server registration / Client discovery / Spring AI adapter | Test `tools/list`; check whether tool callbacks were wired into Server and `ChatClient` |
| Model sees tool but does not call it | `ChatClient` / model / tool description | Check callback list, model tool-calling support, descriptions, and prompt context |
| `tools/call` reports invalid arguments | Schema / business handler | Check parameter names, data types, required fields, and Server-side validation |
| Tool runs but returns 401/403 | Authentication/authorization | Check tokens, principal, tenant, and access policies at both gateway and Server |
| Timeout or connection drop during call | Transport / backend | Check deadlines, proxies, subprocesses, business processing time, and retries |
| Correct Server result, wrong final answer | `ChatClient` / model | Check how result content was fed back into context and output constraints |
| STDIO fails intermittently after logging | STDIO channel | Ensure the Server does not write ordinary logs to `stdout` |

For example, a "tool does not exist" error should first be checked by listing tools directly through the Client. If the Server does not expose the tool, fix Server registration; if the Server exposes it but `ChatClient` does not see it, fix the adapter layer and callback configuration. Layer-by-layer diagnosis keeps you from tweaking prompts when the root cause is transport or bean registration.

### Minimum Test Matrix

- **Handshake:** Client initializes a session successfully and discovers only the capabilities the Server actually exposes.
- **Discovery:** `tools/list` contains the exact names, descriptions, and schemas; resources/prompts appear only when registered.
- **Happy path:** calling the tool with valid data returns the expected result and `ChatClient` interprets it accurately.
- **Invalid input:** missing arguments, wrong types, and nonexistent IDs are handled cleanly without leaking stack traces or sensitive data.
- **Access control:** unauthorized users/tenants cannot view or modify out-of-scope data.
- **Failures:** when the Server dies, requests time out, backend errors occur, or transport drops, the app responds appropriately and logs enough detail for tracing.
- **Side effects:** test duplicate calls, retries, and confirmation gates before write/delete operations.

## 9. Self-Check Architecture Exercise

Suppose a system has three AI applications that all need access to shipping information. The operations team wants to manage shipping logic in one place, deploy over an internal network, and enforce per-account permissions. A sound design is for the shipping system to provide an MCP Server over HTTP, with each AI application creating its own MCP Client and using Spring AI's adapter when `ChatClient` needs tool calling. Authorization logic must remain in the shipping service/MCP Server, while each host application restricts which tools may be used in each feature.

Answer the following questions yourself and map them to the layers studied:

1. If you swap the LLM provider, which part of the MCP path usually stays unchanged, and which part must be checked for tool-calling support?
2. If `tools/list` includes the tool but `ChatClient` never invokes it, which components will you inspect in order?
3. Why is merely adding `@Tool` to a method not enough for a remote AI application to consume it?
4. When moving a Server from STDIO to HTTP, where do new transport, identity, networking, and operational concerns arise?
5. How do a policy document and a refund operation differ in MCP capability type and access-control requirements?

**Takeaway:** Spring AI orchestrates model and tool interactions inside the application; MCP defines the exchange protocol; the MCP Java SDK implements Client/Server and message transport; Spring Boot Starters initialize and configure those components; and business services own data, access control, and real-world side effects. A good design clearly identifies **who proposes the tool call, who executes it, who authorizes it, and which layer handles errors**.
