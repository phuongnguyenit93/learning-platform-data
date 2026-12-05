# Reusing @Tool and ToolCallback via Supported Conversion Mechanisms

In the **Server-Side Tool Implementation and Registration** chapter of the **SPRING_AI_MCP** module, we explore how to reuse existing tools in a Spring AI application and **publish them as MCP tools**. The central idea is: a Java method annotated with `@Tool` can be converted by Spring AI into a `ToolCallback`; an already-built `ToolCallback` can also be registered with an MCP Server using mechanisms supported by the starter. Thus, the same business logic can serve both internal Java applications and MCP Clients through a unified tool contract.

The **Model Context Protocol (MCP)** enables AI applications to discover and invoke tools, read resources, and fetch prompts from servers via standard methods. When a host application integrates an **MCP Client** with **`ChatClient`**, the model can propose tool calls, while the application and server must validate arguments, access permissions, and business state. In this lesson, we focus on the **MCP Server tool layer**, specifically the `@Tool → ToolCallback → ToolCallbackProvider → MCP tool` pipeline, how to avoid duplicate registrations, and how to verify conversion results.

> **Implementation Scope:** Java examples are based on familiar **Spring AI 1.x** APIs, including `@Tool`, `@ToolParam`, `ToolCallback`, and `MethodToolCallbackProvider`. Starter names, auto-registration mechanics, `FunctionToolCallback` signatures, or server configuration may vary across Spring AI and MCP Java SDK versions. Cross-check your actual dependencies, then **verify `tools/list` and `tools/call` against a real server**. Order data in this lesson is mock data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **`@Tool`**, **`ToolCallback`**, **`ToolCallbackProvider`**, **MCP tool specification**, and **MCP protocol handler**.
2. Explain how Spring AI tools are converted to MCP contracts, including name, description, `inputSchema`, parameters, and results.
3. Create a `@Tool` in a Java service, register it with `MethodToolCallbackProvider`, and publish it via an MCP Server.
4. Reuse a pre-built `ToolCallback` rather than rewriting business logic into a new MCP handler.
5. Scope published tools, avoid duplicate names and duplicate registrations, and prevent models from seeing unauthorized tools.
6. Distinguish conversion/mapping errors, JSON-RPC protocol errors, tool execution errors, and backend errors.
7. Verify registration over `stdio` or Streamable HTTP, then consume the tool via an MCP Client and `ChatClient`.
8. Design tests, manage version changes, and protect operations with side effects.

## 2. Why Reuse Tools?

Before adopting MCP, many Spring AI applications already had methods such as `lookup_order`, `calculate_shipping`, or `check_inventory` declared with `@Tool` for models to call directly. When implementing an MCP Server, rewriting each method as a separate JSON-RPC handler forces the team to maintain two invocation paths, two input validation suites, and two schema definitions.

Instead, Spring AI provides the **tool callbacks** system: a tool representation relatively independent of how the tool is consumed. When the MCP Server starter supports registering `ToolCallbackProvider`, it can collect callbacks, turn metadata into the MCP catalog, and route `tools/call` invocations back to the corresponding callback.

```mermaid
flowchart LR
    A[Java object with @Tool] --> B[MethodToolCallbackProvider]
    B --> C[ToolCallback]
    D[Existing ToolCallback] --> P[ToolCallbackProvider]
    C --> P
    P --> E[Spring AI MCP Server integration]
    E --> F[MCP tools/list and tools/call]
    F <-->|stdio or HTTP| G[MCP Client]
    G --> H[Host app / ChatClient]
```

**"Reuse" has two important meanings:**

- **Reusing business code:** both tool exposure paths call the same service containing validation and business rules; logic duplication is avoided.
- **Reusing callback objects:** an already-created Spring AI `ToolCallback` can be passed into the callback set exported through the MCP Server, if supported by the starter/registration mechanism in use.

The conversion mechanism handles only **tool description and invocation dispatch**. It does not remove responsibilities for security, authentication, transaction management, and backend error control.

## 3. Concepts in the Conversion Pipeline

| Concept | Role | Commonly Seen As |
|---|---|---|
| `@Tool` | Marks a Java method as a tool; declares name/description via annotation | `OrderTools.lookupOrder(...)` |
| `@ToolParam` | Adds metadata for parameters and required status | `@ToolParam(description = "...")` |
| `ToolCallback` | Executable representation of a tool with definition and invocation | Spring AI-created callback or custom-built callback |
| `ToolCallbackProvider` | Supplies a set of `ToolCallback` instances for other systems to consume | `getToolCallbacks()` |
| `MethodToolCallbackProvider` | Builds callbacks from `@Tool` methods on Java objects | `builder().toolObjects(...).build()` |
| MCP tool definition | Information the client sees when calling `tools/list` | `name`, `description`, `inputSchema` |
| MCP tool invocation | Call from MCP Client to server | `tools/call` with `name` and `arguments` |
| Spring AI MCP Server integration | Bridge between callbacks and MCP handlers; registers tools with server runtime | Compatible MCP Server starter |

A `ToolCallback` typically supplies a **tool definition** (name, description, input JSON Schema) and an **invocation mechanism**. `ToolCallbackProvider` gathers callbacks so tool-calling systems can discover and invoke them. When Spring AI MCP Server integration is enabled, callbacks are mapped to the **MCP Server's tools capability**.

Key distinctions to remember:

- `@Tool` **is not automatically an MCP endpoint**. It merely annotates a Java method.
- `ToolCallback` **is not a JSON-RPC request**. It is an in-process tool invocation object inside a Spring AI application.
- `ToolCallbackProvider` **is not an MCP Client**. It provides internal callbacks; an MCP Client maintains connections to another server.
- `tools/list` only **lists tools**; `tools/call` actually **executes a tool**.
- **Resources** and **prompts** are two separate MCP capabilities; they are not auto-generated from `@Tool`.

## 4. Path from a Java Method to an MCP Tool

Suppose the server exposes `lookup_order`. Common steps:

1. The developer writes a Java class with a `@Tool` method.
2. `MethodToolCallbackProvider` scans supported methods and builds the corresponding `ToolCallback`.
3. `ToolCallback` holds the tool definition and can invoke the Java method with converted arguments.
4. The MCP Server starter collects registered providers/callbacks according to the mechanism of the Spring AI version in use.
5. The Spring AI/MCP bridge translates the callback's name, description, and schema into an MCP tool definition.
6. The client calls `tools/list` and receives the definition; upon `tools/call`, the server looks up the tool by name and executes the matching callback.
7. The execution result or error is converted into the appropriate MCP response shape.

```mermaid
sequenceDiagram
    participant Client as MCP Client
    participant Server as MCP Server runtime
    participant Adapter as Spring AI tool bridge
    participant Callback as ToolCallback
    participant Service as OrderService

    Client->>Server: tools/list
    Server->>Adapter: Callback catalog
    Adapter-->>Server: name, description, inputSchema
    Server-->>Client: MCP tool definitions
    Client->>Server: tools/call(lookup_order, arguments)
    Server->>Adapter: Dispatch by tool name
    Adapter->>Callback: Invoke callback with input
    Callback->>Service: lookupOrder(orderId)
    Service-->>Callback: Business result
    Callback-->>Adapter: Tool output
    Adapter-->>Server: MCP tool result content
    Server-->>Client: JSON-RPC result / error
```

**You do not need to write your own JSON-RPC translator** when using the supported official starter and bridge. Manual mapping of JSON-RPC, sessions, or transport is only needed for specialized integrations outside built-in capabilities and must be thoroughly tested.

## 5. Preparing a Reusable Business Service

Design business logic outside the MCP adapter layer so it can be tested independently. The following Java example uses mock data:

```java
package example.orders;

import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final Map<String, String> statuses = Map.of(
        "DH-1001", "DELIVERED",
        "DH-1002", "IN_TRANSIT"
    );

    public OrderStatus findStatus(String orderId) {
        if (orderId == null || !orderId.matches("^DH-[0-9]{4}$")) {
            throw new IllegalArgumentException(
                "Order ID must match format DH-1001"
            );
        }

        String status = statuses.get(orderId);
        return new OrderStatus(
            orderId,
            status == null ? "NOT_FOUND" : status
        );
    }

    public record OrderStatus(String orderId, String status) {}
}
```

The example keeps **minimal validation inside the service**, allowing reuse by a REST controller, an internal Spring AI tool, or an MCP Server. Mock data contains no personal information; in production, the service must retrieve the authenticated principal/tenant and enforce per-order permissions.

If in a real architecture `OrderService` uses a JDBC/HTTP client, configure timeouts, transactions, and resource limits directly in the service. A `ToolCallback` does not automatically turn blocking calls into non-blocking ones.

## 6. Declaring a Tool with @Tool

Create a dedicated tool adapter class to describe how models/MCP Clients should use the service:

```java
package example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "lookup_order",
        description = "Look up order status by ID; read-only"
    )
    public OrderService.OrderStatus lookupOrder(
        @ToolParam(description = "Order ID in format DH-1001")
        String orderId
    ) {
        return orderService.findStatus(orderId);
    }
}
```

Design notes:

- `name` should describe one specific action and be **unique** within the set of tools the host exposes.
- `description` helps the model distinguish read-only queries from state-changing operations.
- `@ToolParam` adds parameter semantics; the server must still validate type, format, and permissions at invocation time.
- Business logic resides in `OrderService`; `OrderTools` acts as a convenient Spring AI adapter.
- `OrderStatus` is a structured result at the Java layer. How the tool callback/SDK serializes it into MCP content depends on converters and versions and must be tested.

**Do not infer from descriptions that the schema automatically includes all constraints** such as regexes or numeric bounds. The schema is built from the Java signature, annotations, and actual converters. Verify the `inputSchema` published by the MCP Server.

## 7. Building ToolCallbacks with MethodToolCallbackProvider

Bean configuration:

```java
package example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolRegistrationConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(orderTools)
            .build();
    }
}
```

In Spring AI 1.x, `MethodToolCallbackProvider` is the standard way to extract `@Tool` methods from **Spring-managed objects**, avoiding manual instantiation that loses dependencies or configuration.

This example contains **one tool**. If there are multiple tool classes, pass multiple `toolObjects` per your version's builder API or register appropriate providers. The core principle is that **each exposed tool name has only one consistent definition**.

### 7.1. Why `@Component` Alone Is Not Enough

Spring's `@Component` registers `OrderTools` in the IoC container, but does not ensure the server publishes it via MCP. For the MCP Server to serve it, you need:

- The `OrderTools` object with `@Tool` methods.
- `MethodToolCallbackProvider` or the callback registration mechanism supported by your version.
- An MCP Server starter/runtime that discovers registered providers/callbacks.
- Server support for the **tools capability** and the appropriate transport.
- No filter or permission rule hiding the tool from the catalog or blocking calls.

If the server starts but `tools/list` is empty, inspect the **callback registration path** first rather than assuming the bug is in `@Tool` or ChatModel.

### 7.2. Inspecting Callbacks Before Exposing via MCP

You can inspect callback names through the provider at the application layer. Short verification example inside an admin utility or test:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;

public final class ToolCatalogInspector {

    public static void printNames(ToolCallbackProvider provider) {
        for (ToolCallback callback : provider.getToolCallbacks()) {
            System.err.println(
                callback.getToolDefinition().name()
            );
        }
    }
}
```

This snippet **only illustrates the name-reading API**; it is not a production endpoint or logging mechanism. Avoid logging schemas containing sensitive content. For an MCP Server running over `stdio`, **never write logs/debug output to stdout** since stdout is reserved for the MCP protocol.

Inspecting the provider confirms internal callbacks exist; to prove clients can see the tool, still check `tools/list` from an **MCP Client**.

## 8. Reusing an Existing ToolCallback

A project may already have created a `ToolCallback` via Spring AI's programmatic tool API, or received one from an internal library. In that case, **there is no need to wrap the callback inside a new `@Tool` method just to export it over MCP**, provided the MCP Server integration accepts `ToolCallbackProvider`.

### 8.1. Registering a Pre-Built Callback

The following snippet assumes the application already has a `ToolCallback` bean named `quotePriceCallback`, constructed in another configuration class:

```java
package example.orders;

import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExistingCallbackRegistration {

    @Bean
    ToolCallbackProvider priceToolProvider(
        @Qualifier("quotePriceCallback") ToolCallback callback
    ) {
        return () -> new ToolCallback[] { callback };
    }
}
```

The key point is that **the provider returns the existing callback**. This code does not alter the business handler, schema, or callback result. This example uses the `ToolCallbackProvider` interface in Spring AI 1.x; when implementing, verify the signature and how your starter collects providers in your exact version.

If `quotePriceCallback` is already published by another provider, **do not re-register** it this way. Each tool should have **only one registration path** in the set of tools exported to MCP, unless an explicit namespacing/filtering mechanism resolves collisions.

### 8.2. Callbacks Can Come from `FunctionToolCallback`

Spring AI also provides a programmatic way to create callbacks from a `Function`, allowing reuse of non-annotated code. Example in versions supporting the corresponding `FunctionToolCallback` API:

```java
package example.orders;

import java.util.function.Function;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.function.FunctionToolCallback;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriceCallbackConfiguration {

    public record PriceRequest(String sku, int quantity) {}
    public record PriceQuote(String sku, int quantity, long totalVnd) {}

    @Bean("quotePriceCallback")
    ToolCallback quotePriceCallback() {
        Function<PriceRequest, PriceQuote> function = request -> {
            if (request.quantity() < 1 || request.quantity() > 100) {
                throw new IllegalArgumentException(
                    "quantity must be in range 1..100"
                );
            }
            return new PriceQuote(
                request.sku(),
                request.quantity(),
                request.quantity() * 50_000L
            );
        };

        return FunctionToolCallback.builder("quote_price", function)
            .description(
                "Calculate simulated price quote by SKU and quantity; read-only"
            )
            .inputType(PriceRequest.class)
            .build();
    }
}
```

Then the callback can be registered via a provider as in Section 8.1. **Version note:** package names, builders, and schema inference of `FunctionToolCallback` must be checked against your Spring AI release; the snippet above illustrates one style in the Spring AI 1.x API family. In a real application, handle invalid SKUs, check permissions, and obtain pricing from a trusted source.

### 8.3. When to Use Which Approach?

| Scenario | Suitable Mechanism | Notes |
|---|---|---|
| Have a Java class with `@Tool` | `MethodToolCallbackProvider` | Leverages existing annotations, signatures, and services |
| Already have a `ToolCallback` from an internal library | Re-expose callback via `ToolCallbackProvider` | Avoid creating the same name twice |
| Have a `Function<I,O>` without wanting annotations | `FunctionToolCallback` or supported programmatic callback API | Check input schema and error handling carefully |
| Want native MCP definitions bypassing Spring AI tool callbacks | Direct MCP Java SDK APIs | Must manage tool definitions/handlers manually and verify starter compatibility |
| Multiple tools needing different permissions | Per-identity provider/filter or appropriate export policy | Do not expose all callbacks to every client |

**Avoid mixing multiple registration paths for a single tool name.** If the MCP SDK has a native registration named `quote_price` while Spring AI simultaneously exports `quote_price` from a callback, the server may fail, have overlapping definitions, or exhibit undefined behavior depending on the implementation. Pick one official registration source per name.

## 9. What Gets Converted from ToolCallback to MCP?

The conversion mechanism typically bridges **metadata** and **tool invocation behavior**:

| Spring AI Side | MCP Side | What to Verify |
|---|---|---|
| Name in `ToolDefinition` | `tools[].name` | Unique and stable name |
| Description in `ToolDefinition` | `tools[].description` | Accurately describes behavior, leaks no internal data |
| Input schema from callback | `tools[].inputSchema` | Valid JSON Schema, accurate required/optional flags |
| Tool invocation receiving arguments | `tools/call.params.arguments` converted into callback input | System does not skip validation |
| Callback return value | `CallToolResult.content` or SDK-supported representation | Text/structured result compatible with MCP Client |
| Callback exception/error | Tool failure result or appropriate protocol error | Does not leak stack traces/secrets |
| Additional Spring AI metadata | May not map completely to MCP | Do not assume 1:1 equivalence |

For example, `ToolDefinition` contains an object schema with parameter `orderId`. When converted to MCP, the client must receive an `inputSchema` with `type: "object"` and `properties.orderId`. The MCP Client then sends matching `arguments`. If the callback expects `orderId` while the published schema uses `id`, the bug is not in the transport—it is in the **converted contract**.

### 9.1. JSON Schema Is Not Just Text Descriptions

Example shape of a tool definition exported to MCP:

```json
{
  "name": "lookup_order",
  "description": "Look up order status by ID; read-only",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Order ID in format DH-1001"
      }
    },
    "required": ["orderId"]
  }
}
```

This schema is an **illustrative expectation**. Java signatures and annotations may produce extra or differing metadata depending on version and converter. The format regex `DH-[0-9]{4}` is checked in `OrderService`; it **does not automatically appear as `pattern`** merely because Java has a `matches(...)` expression in the method body.

If you need to publish exact `pattern`, `enum`, `minimum`, `additionalProperties`, or nested schemas, choose a tool-definition construction/customization mechanism **supported by your running Spring AI API**. Then verify both the JSON Schema delivered to the MCP Client and actual validation on the server.

### 9.2. Required vs Optional Must Match the Signature

With `@ToolParam(required = false)` or other optional metadata, the published schema should reflect that the parameter may be omitted. **Omitting a field**, **sending `null`**, and **sending an empty string** are three distinct cases:

- JSON Schema `required` governs **presence** of the property.
- To allow `null`, the schema must include the `null` type or a supported equivalent.
- `default` in JSON Schema does not force validators to populate a value automatically; backend code must apply defaults per policy.

For programmatic callbacks, you may need to supply an explicit `inputType` or schema. If a callback emits an overly permissive schema, the model may fill in invalid arguments and the MCP Client will not know what structure to send.

### 9.3. ToolCallback Output Does Not Necessarily Preserve MCP Structure

A `ToolCallback` in Spring AI may return a **string** containing JSON or a representation handled by converters. An MCP `CallToolResult` contains `content` with one or more content parts; modern versions may support structured data via `structuredContent` and a corresponding output schema.

**Never assume** every `ToolCallback` returning a Java DTO produces accurate `structuredContent` or `outputSchema`. Check the `tools/call` output on your actual MCP Server/SDK version. If the system requires a machine-readable output contract, explicitly design and test this conversion/serialization layer.

## 10. Configuring MCP Server to Publish Callbacks

Once you have a `ToolCallbackProvider`, the application still needs an **MCP Server runtime and transport**. Select the starter matching your deployment model.

### 10.1. Server Using stdio

In a local server application, example configuration:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        stdio: true
```

Use the stdio MCP Server starter compatible with your running Spring AI version (e.g., the `spring-ai-starter-mcp-server` artifact line). The server application must be packaged as an executable that an MCP Client can launch. When using `stdio`, **stdout is dedicated solely to the MCP protocol**—never use `System.out.println` to print banners or business logs.

### 10.2. Server Using Streamable HTTP with WebFlux

In a Spring AI release supporting Streamable HTTP and WebFlux configuration:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp

server:
  port: 8080
```

Use the matching MCP Server WebFlux starter (e.g., `spring-ai-starter-mcp-server-webflux` in supporting Spring AI releases). `/mcp` is an illustrative endpoint; verify actual routes, properties, and compatibility with your current SDK/transport version. When exposing over a network, require HTTPS, authentication, session management, and connection limits.

**The same `ToolCallbackProvider` can be used across different transports**, but the conversion mechanism does not automatically provide timeouts, authentication, or access control. The deployment model changes only the communication channel; it does not eliminate business checks.

### 10.3. Do Not Confuse Server and Client Configurations

A host consuming tools via MCP must have an **MCP Client** to connect to the server. On the host side, configuration may look like:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: ${ORDERS_MCP_URL:http://localhost:8080/mcp}
```

This is configuration **on the client application**, not a replacement for `spring.ai.mcp.server` on the server application. `ChatClient` and the model provider live on the host; **an MCP Server does not require a ChatModel** if it only executes business tools.

## 11. Using Client-Side Callbacks with ChatClient

After the MCP Client initializes the connection and discovers server tools, Spring AI integration can provide a `ToolCallbackProvider` representing **remote MCP tools**. The host then attaches this provider to `ChatClient`:

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient supportAssistant(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks
    ) {
        return builder
            .defaultSystem(
                "Only use verified tool results; "
                + "do not guess if a tool fails."
            )
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
    }
}
```

This snippet assumes the application has the exact provider needed, or selected the right bean via qualifier/explicit configuration. If the same application has multiple `ToolCallbackProvider` beans, injecting by type without disambiguation can cause **bean conflicts** or expose unintended tools.

Distinguish clearly:

- **Server-side provider:** holds Java callbacks executing logic where the MCP Server runs.
- **Client-side provider:** holds callbacks created from MCP tool definitions that send `tools/call` over network/stdio when invoked.
- They may share the same **interface**, but their underlying behavior and trust boundaries **differ**.

The MCP Client connecting over the right transport and the model supporting tool calling are two independent conditions. A tool present in `tools/list` that `ChatClient` still fails to call can be caused by the model provider or host-side callback wiring.

## 12. Access Control and Context When Exporting ToolCallback via MCP

A `ToolCallback` running internally in the same JVM may receive `ToolContext`, application beans, or context supplied by a local caller. **Never assume all of that context automatically crosses the MCP boundary.** MCP only transmits data per the tool contract and session/authentication info supported by the transport/SDK.

### 12.1. Information That Must Be Decided Explicitly

| Information | How to Handle When Exporting Callback via MCP |
|---|---|
| Tool arguments like `orderId` | Carried in `params.arguments`, validated by schema and business rules |
| Model provider credentials | Belong to host/model; never sent automatically to MCP Server |
| End-user identity | Requires verified authentication, authorization, and identity propagation architecture |
| Tenant/role | Server determines via principal or trusted mechanism; never trust model-filled parameters |
| Internal `ToolContext` | Not mapped to MCP requests by default; requires SDK-supported mechanism if truly needed |
| Transactions/tracing | Managed in service and infrastructure; propagate trace/context via trusted mechanism |
| Filesystem permissions and environment variables | Belong to server process; never derived from model descriptions |

A `lookup_order(orderId)` tool may be schema-valid while the caller **does not own** the order. In production, the server must verify permission to view the order **after authenticating identity**, rather than allowing anyone who knows an `orderId` to read it.

### 12.2. Never Use Model-Supplied Parameters as Proof of Authority

Dangerous example:

```json
{
  "name": "lookup_order",
  "arguments": {
    "orderId": "DH-1001",
    "tenantId": "premium-tenant",
    "isAdmin": true
  }
}
```

If the backend trusts `tenantId` or `isAdmin` sent by the model to make authorization decisions, users can exploit the tool to cross tenant boundaries. The system must derive permissions from verified identity and backend policy, treating tool input fields as **request data**, not authentication evidence.

### 12.3. Separating Read-Only Tools and State-Changing Tools

Because `@Tool` is convenient, developers sometimes expose sensitive methods like `cancel_order` or `issue_refund`. Before allowing MCP Clients to see those tools:

1. Expose only tools necessary for a given client/user group.
2. Check permissions and object state on the server at execution time.
3. Require confirmation when actions carry risk and require approval policies.
4. Use idempotency keys or deduplication measures for operations with side effects.
5. Bound retries; after a timeout, the server may have completed execution even though the client never received the response.

**The ToolCallback → MCP conversion mechanism does not automatically make a dangerous tool safe.**

## 13. Synchronous, Asynchronous, and Blocking I/O

The `OrderTools.lookupOrder` example returns a synchronous DTO. When the server uses `type: SYNC` in the illustrative configuration, the callback is invoked under the matching synchronous model. If the server switches to WebFlux, the HTTP transport may be reactive, yet a Java callback calling JDBC/blocking HTTP clients **can still block worker threads**.

### 13.1. What to Check

- Does the Spring AI-generated callback belong to a **sync or async** invocation path in your current version?
- If the handler performs blocking I/O, where does the runtime execute it? A bounded scheduler or executor may be needed.
- Are timeouts and request cancellation propagated down to the service?
- When a client disconnects, an already-running callback may keep working; are resource limits and cleanup in place?
- Are database/API calls backed by proper connection pools and rate limits?
- Could the callback's output be too large to feed back into the model?

**Do not switch `SYNC` to `ASYNC` or put `Mono` in the method signature without verifying the SDK/adapter actually supports it.** WebFlux does not automatically grant asynchronous execution to every method annotated with `@Tool`.

## 14. Verifying the MCP Contract After Conversion

Testing **with an MCP Client** proves the real path across transport, protocol, and bridge. Java tests calling the service directly only prove the business logic works.

### 14.1. Listing Tools

An MCP request after the client has initialized:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

Expected response excerpt:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "lookup_order",
        "description": "Look up order status by ID; read-only",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Order ID in format DH-1001"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

Priority checklist:

- Tool named `lookup_order` actually appears.
- `inputSchema` has `properties.orderId` with the right type.
- Optional extended fields may appear depending on version, but **no required field is missing**.
- No unauthorized tools appear.
- No duplicate tool names or conflicting schemas exist.
- If the response includes `nextCursor`, the client continues calling `tools/list` until no cursor remains; do not inspect only the first page.

### 14.2. Calling a Tool

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-1001"
    }
  }
}
```

Illustrative result:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-1001\",\"status\":\"DELIVERED\"}"
      }
    ],
    "isError": false
  }
}
```

This is an **illustrative shape**, not a guarantee that every version's converter outputs this exact string. For Java callbacks returning a DTO, observe actual `content` and any `structuredContent` behavior in practice.

To verify the execution path, you can add a test counter in the service or mock a service dependency, then verify one `tools/call` triggers **exactly one** business call with the exact parameters.

## 15. Classifying Conversion Errors vs Execution Errors

A system can report "the tool failed to run" for many different reasons. Pinpoint **which step failed**:

| Step | Symptom | How to Check |
|---|---|---|
| Method annotation | Wrong `@Tool` or method not collected | Inspect object, annotation, and provider |
| Callback registration | `getToolCallbacks()` empty or missing callback | Inspect beans, scan scope, starter config |
| Metadata translation | `tools/list` has wrong name or wrong schema | Compare `ToolDefinition` against MCP output |
| Name collision | Two tools share `name`, ambiguous handler | Inspect all providers and native MCP registrations |
| Missing parameter | `tools/call` lacks `orderId` | Inspect JSON Schema/mapper and validation |
| Type mismatch | Model sends `orderId` as a number | Do not coerce blindly; return controlled error |
| Business error | Order not found, unauthorized, DB timeout | Handle per service policy, hide sensitive details |
| Transport error | `stdio` EOF, HTTP 401/403/TLS/timeout | Check connectivity, auth, sessions, and logs |
| Model error | Model does not support tool calling | Check provider/`ChatClient`; do not conclude MCP Server is broken |

In MCP there is a difference between:

- **JSON-RPC error:** invalid request or method; response carries protocol-level `error`.
- **Tool execution error:** server accepted `tools/call` but the handler failed; may return `result.isError: true` with error content.
- **Transport error:** broken connection, timeout, or rejected HTTP auth; may not yield a JSON-RPC result at all.

Adapters may represent errors differently across versions; **test the actual runtime path**.

### 15.1. Illustrative Error Result

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Unable to look up order: invalid order ID."
      }
    ],
    "isError": true
  }
}
```

The example above shows a **tool execution error**, not a JSON-RPC `error`. Never emit stack traces, SQL queries, or tokens in `content` sent back to the model. For end users, the host can suggest re-entering the order ID instead of displaying internal errors.

## 16. Testing the Reuse Mechanism

Tests must simultaneously prove **callback correctness**, **conversion correctness**, and **MCP protocol correctness**.

| ID | Scenario | Expectation |
|---|---|---|
| R01 | Call `OrderService.findStatus("DH-1001")` directly | Returns `DELIVERED` |
| R02 | Build `MethodToolCallbackProvider` from `OrderTools` | Contains one callback named `lookup_order` |
| R03 | Inspect `ToolDefinition` | Valid name, description, and JSON Schema |
| R04 | Start MCP Server with provider | `tools/list` includes `lookup_order` |
| R05 | Call `tools/call` with valid ID | Callback invokes the right service once and returns result |
| R06 | Call with missing/malformed ID | Rejected cleanly without leaking stack trace |
| R07 | Build programmatic `ToolCallback` and register provider | New tool appears with appropriate schema |
| R08 | Attempt to register duplicate tool name across two providers | Conflict detected/blocked per policy |
| R09 | Run over `stdio` then switch to HTTP with same provider | Service logic and tool name remain unchanged |
| R10 | User lacks permission to read order | Server denies when callback runs business logic |
| R11 | Tool backend times out | No false success recorded; bounded retries |
| R12 | Side-effecting tool called repeatedly | Backend does not create duplicate operations |
| R13 | `tools/list` spans two pages | Client collects complete catalog |
| R14 | Host `ChatClient` lacks proper callback | Model is not granted unintended tools |
| R15 | Upgrade Spring AI/MCP Java SDK | Tool contract does not change unexpectedly |

### 16.1. Deep Inspection of the Adapter Layer

To verify no logic was duplicated, use a fake or mock `OrderService` and check all of the following:

1. Invoking the internal Java callback calls the right service.
2. Invoking the same tool via an MCP Client also calls the right service once.
3. The `orderId` argument from JSON-RPC converts into the right Java type.
4. The DTO result is placed into MCP `CallToolResult` in the expected actual format.
5. Exceptions are converted into controlled errors without leaking sensitive details.

You can use MCP Inspector or the appropriate MCP Java SDK client to test `tools/list` and `tools/call`. A test that only checks for HTTP 200 or checks that the Spring bean exists **is not enough**.

## 17. Common Pitfalls

### 17.1. "Adding @Tool Automatically Exports Over MCP"

False. `@Tool` helps Spring AI recognize tool methods; the application must still build/register callbacks and run the appropriate MCP Server starter. Check the provider and `tools/list` to verify.

### 17.2. "A ToolCallback Must Be Rewritten as an MCP SDK Handler"

Not necessarily. If your Spring AI MCP Server integration supports converting `ToolCallback`, existing callbacks can be reused. Write native handlers only when you need features or control unsupported by the bridge and have a concrete reason.

### 17.3. "The Generated JSON Schema Is Enough Input Validation"

False. Schema only describes expressible constraints; it does not replace service validation, principal/tenant permissions, and business state checks. Models can also send invalid arguments.

### 17.4. "Host ToolCallbackProvider and Server ToolCallbackProvider Are One Single Remote Object"

Incorrect deployment boundary. The **server-side provider** supplies code running on the server. The **client-side provider** can represent remote tools, issuing MCP calls. Sharing an interface does not mean sharing permissions, context, or lifecycle.

### 17.5. "Using WebFlux Means Every Tool Is Asynchronous"

Incorrect. A reactive HTTP transport does not automatically turn blocking Java functions into non-blocking ones. Inspect how callbacks execute and configure appropriate resource limits.

### 17.6. "A Timeout Error Proves the Tool Did Not Run"

Not guaranteed. For operations with side effects, the server may have completed execution while the response was lost. Implement idempotency, state verification, and dedicated retry policies.

## 18. Hands-On Exercise: Re-Publishing Existing Tools via MCP Server

**Context:** A warehouse support application already has `InventoryService` and a `@Tool` method named `check_inventory` used in Spring AI `ChatClient`. The team wants other AI applications to invoke this tool via an MCP Server, along with a programmatic `ToolCallback` named `quote_price` reused from an internal library.

**Implementation Requirements:**

1. Isolate inventory checking and pricing logic in services with validation; use mock data without coupling logic to transport.
2. Create class `InventoryTools` with `@Tool(name = "check_inventory")` and describe the `sku` parameter with `@ToolParam`.
3. Use `MethodToolCallbackProvider` to register `InventoryTools`.
4. Create or obtain an existing `ToolCallback` named `quote_price` and expose it via `ToolCallbackProvider` without rewriting pricing logic.
5. Inspect callback names before the MCP Server publishes them: no duplicate names, exact count, only permitted tools.
6. Run the MCP Server over `stdio` or version-appropriate Streamable HTTP, and use an MCP Client to test `tools/list` and `tools/call` for both tools.
7. Connect a Spring AI MCP Client host, register remote callbacks on `ChatClient`, and verify the model picks the right tool.
8. Simulate invalid SKU, missing permissions, API/DB timeout, and MCP Client disconnect; verify errors at each layer.
9. Write a test for callback/schema versioning changes; detect breaking changes to `required` flags or data types.

**Completion Criteria:** the same business service is called by both internal callbacks and MCP tools; no duplicated logic; both tools appear with accurate schemas; results and errors pass through MCP cleanly; permissions are enforced on the backend; `ChatClient` receives only authorized tools.

## 19. Takeaways

- **`@Tool` describes a method**, whereas **`ToolCallback` is an executable object** with tool metadata/schema. `ToolCallbackProvider` supplies callbacks to other systems.
- `MethodToolCallbackProvider.builder().toolObjects(...).build()` is the common Spring AI 1.x mechanism for converting Java objects with `@Tool` into callbacks.
- MCP Server integration can **reuse callbacks** to publish `tools/list` and handle `tools/call`, rather than manually rewriting business handlers for JSON-RPC.
- You can export a **pre-built `ToolCallback`** through a supported provider; check for name collisions and register only one canonical path per tool.
- Metadata, `inputSchema`, result content, and error reporting **do not always map 1:1** between Spring AI and MCP. Verify actual runtime responses and SDK/model provider capabilities.
- **An MCP Server is not automatically a ChatModel.** The host uses an MCP Client and `ChatClient` to provide tools to the model; the server focuses on authorization and business logic.
- **Transport, sync/async, and authentication are separate concerns.** Valid callbacks still require backend validation, authorization, timeouts, and duplicate-call protection.
- Test end-to-end from **service → callback → MCP Server → MCP Client → ChatClient** to verify reuse actually works.

**Self-Check Question:** A Spring AI application already has `@Tool(name = "lookup_order")` and a `ToolCallbackProvider`, but an MCP Client calling `tools/list` does not see the tool. Should you immediately rewrite `lookup_order` as a manual JSON-RPC handler? **Not yet.** First verify whether the callback was built and registered as a proper bean, whether the MCP Server starter collects providers in this version, whether the server advertises the tools capability, whether the client paged through the entire catalog, and whether any authorization/filter rule is hiding the tool.
