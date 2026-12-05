# Connecting Tools to Spring Beans and Business Service Classes

> **Chapter:** Server-Side Tool Implementation and Registration  
> **Module:** `SPRING_AI_MCP`  
> **Scope:** Building an MCP Server with Spring AI so AI applications can discover and invoke tools over the Model Context Protocol (MCP), where the tool is a Spring-managed class that delegates business logic to an existing `@Service`. This lesson uses an order status lookup example, connects to `ChatClient` via an MCP Client, manages transport, enforces permissions, and tests failure scenarios.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the responsibility boundaries between **tool adapter**, **Spring service**, **repository/gateway**, and **MCP Server**.
2. Create a Spring bean carrying `@Tool` methods, use `@ToolParam` to describe inputs, and register it with `ToolCallbackProvider`.
3. Explain why you should **inject real services** into the tool bean instead of writing database queries or HTTP clients directly inside tool methods.
4. Understand how Spring DI, bean lifecycle, and AOP proxies affect `@Transactional`, security, caching, and operations over MCP.
5. Design authentication, per-user/per-resource authorization, validation, and business errors at the proper boundaries.
6. Test each layer: unit testing business logic, checking tool schemas, MCP `tools/list`/`tools/call`, and `ChatClient` tool execution.
7. Identify common pitfalls: unscanned beans, unregistered providers, duplicate tool names, missing security context, leaky results, or thread-blocking callbacks.

## 1. From AI Tools to Spring Business Classes

Suppose an order system built on Spring Boot already provides functionality to read order status. The development team wants an assistant to answer the question:

> "Has order DH-42 been delivered yet?"

We do not need to rebuild the order-reading logic inside MCP. Keep it in the existing business service and add an **adapter** layer that exposes that capability to MCP.

```mermaid
flowchart LR
    U["User"] --> H["Assistant application<br/>ChatClient"]
    H --> M["Language model"]
    M -->|"Tool request"| H
    H --> C["MCP Client / ToolCallback"]
    C <-->|"MCP / stdio or HTTP"| S["Spring AI MCP Server"]
    S --> T["Spring bean OrderMcpTools<br/>@Tool"]
    T --> V["OrderQueryService<br/>@Service, @Transactional"]
    V --> R["OrderReadRepository / Gateway"]
    R --> D[("Database / API")]
    D --> R
    R --> V
    V --> T
    T --> S
    S --> C
    C --> H
```

The components have distinct responsibilities:

| Component | Responsible For | Should Not Be Responsible For |
|---|---|---|
| **MCP Server / transport** | Establishing connections, advertising capabilities, handling `tools/list` and `tools/call` | Deciding per-order visibility solely because a client connected |
| **`ToolCallbackProvider`** | Converting Java tool methods into named callbacks with schemas for the starter to expose via MCP | Creating transactions or security for the entire business flow |
| **Tool adapter `OrderMcpTools`** | Expressing the contract for AI, performing basic parameter checks, calling the service, mapping errors to appropriate results | Containing SQL, refund logic, lengthy pricing policies, or sharing global tokens |
| **`OrderQueryService`** | Executing business rules, checking resource permissions, defining transactional boundaries | Depending on model prompts or a specific MCP transport |
| **Repository / gateway** | Querying DB or REST backend, mapping data | Deciding whether the model should be allowed to call a tool |
| **Consuming MCP Client and `ChatClient`** | Discovering tools, providing tool definitions to the model, orchestrating tool calls | Replacing server/backend authorization |

Core mindset: **Spring AI MCP is an invocation channel into business logic**, while the business service remains the source of truth for correctness and access control. This lets the same capability serve REST controllers, batch jobs, web screens, and MCP without duplicating logic.

## 2. Designing the Bean Graph Before Writing Annotations

A maintainable design typically consists of four layers:

```text
MCP transport / auto-configuration
    └── ToolCallbackProvider (Spring @Bean)
          └── OrderMcpTools (Spring @Component)
                ├── OrderQueryService (Spring @Service)
                │     └── OrderReadRepository (Spring bean)
                └── AuthenticatedActorProvider (Spring bean)
```

Where:

- The Spring container manages the lifecycle of the adapter, service, and repository.
- Constructor injection makes dependencies explicit, enabling per-layer mocking and testing.
- Business logic can be wrapped by Spring proxies, such as `@Transactional` or other interceptors.
- `ToolCallbackProvider` registers the **Spring-created bean instance**, without calling `new OrderQueryService(...)` itself or grabbing an arbitrary singleton.
- The MCP SDK/starter handles the protocol and dispatches calls; the Java tool class is simply a boundary that receives arguments and delegates.

Across Spring AI versions, the mechanism for auto-collecting tool providers may vary. Therefore, after creating the beans, you must **inspect the actual `tools/list`** to confirm the tool is published.

### Avoid Two Confusing Implementation Patterns

**Option 1 — thin adapter (recommended for existing services):**

```text
@Tool method → @Service → Repository/API
```

**Option 2 — placing @Tool directly on the business service:**

```text
@Service + @Tool → Repository/API
```

Option 2 sometimes works for tiny examples, but it couples model-facing metadata onto a service used by multiple channels. Option 1 keeps the MCP contract separate, allowing tool names/descriptions/schemas to evolve without affecting the service's Java API.

## 3. Preparing the MCP Server Project

Example structure of a Spring Boot project using an MCP HTTP Server:

```text
orders-mcp-server/
  pom.xml
  src/main/java/com/example/ordersmcp/
    OrdersMcpApplication.java
    domain/OrderRow.java
    domain/OrderStatusView.java
    repository/OrderReadRepository.java
    service/OrderQueryService.java
    security/AuthenticatedActorProvider.java
    tool/OrderMcpTools.java
    config/McpToolsConfiguration.java
  src/main/resources/
    application.yml
    application-dev.yml
    application-prod.yml
  src/test/java/com/example/ordersmcp/
    ...
```

The paths illustrate separation of responsibilities and do not require every project to create the exact same number of files. With the `stdio` protocol, the business layer structure stays the same; only the transport/server starter and startup mode differ.

### 3.1. Choosing the Right Starter and BOM

Example Maven configuration for a WebMVC MCP Server:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
    </dependency>
</dependencies>
```

`spring-ai.version` must be set to an actual Spring AI release compatible with your project's Spring Boot/Java versions. This is a **dependency snippet**, not a complete `pom.xml`. If you use Spring Data/JPA, Spring Security, or REST clients, add the corresponding starters according to your architecture.

Do not mix MCP Java SDK versions outside the BOM without verifying API/binary compatibility. Artifact names, packages, and server properties may change across release lines.

### 3.2. Configuring the Transport

Example choosing WebMVC Streamable HTTP in a Spring AI release supporting `protocol: STREAMABLE`:

```yaml
spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
server:
  port: 8081
```

This is an **illustrative configuration**; verify property names and endpoints against your locked Spring AI release. Legacy `STREAMABLE`, legacy `STATELESS`, and `MODERN` modes in supporting versions are distinct options; do not change one value expecting both sides to stay compatible automatically. Server `name`/`version` are not the MCP protocol revision.

An application with only the MCP Server starter **does not need to run a model** to expose tools. `ChatClient` and the model can reside in another application using an MCP Client.

## 4. Defining MCP-Independent Business Data

To decouple the external contract from database records, we use an internal read type and an exposed result type.

```java
// domain/OrderRow.java
package com.example.ordersmcp.domain;

import java.time.Instant;

public record OrderRow(
        String orderId,
        String ownerId,
        String deliveryStatus,
        Instant updatedAt
) {}
```

```java
// domain/OrderStatusView.java
package com.example.ordersmcp.domain;

import java.time.Instant;

public record OrderStatusView(
        String orderId,
        String deliveryStatus,
        Instant updatedAt
) {}
```

Separating `OrderRow` and `OrderStatusView` prevents accidentally exposing `ownerId` or sensitive database fields in tool results. If a JPA entity also holds addresses, emails, or payment tokens, never return that raw entity over MCP.

A repository interface responsible for querying **only orders within the user's scope**:

```java
// repository/OrderReadRepository.java
package com.example.ordersmcp.repository;

import java.util.Optional;
import com.example.ordersmcp.domain.OrderRow;

public interface OrderReadRepository {
    Optional<OrderRow> findVisibleById(
            String orderId, String authenticatedOwnerId
    );
}
```

In a real project, this interface can be implemented using Spring Data/JPA, JDBC, or a REST adapter. The `findVisibleById` constraint must be enforced via a scoped query/API with permission checks rather than merely filtering display results in the chatbot.

> **Note:** The Java files in this lesson are code fragments of an example project. Components such as the repository implementation, actor provider, and security configuration are presented at the boundary level; full implementations are required for a production application.

## 5. Creating the Spring `@Service` Containing Business Logic

The service must clearly separate permissions, querying, and result construction:

```java
// service/OrderQueryService.java
package com.example.ordersmcp.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.example.ordersmcp.domain.OrderRow;
import com.example.ordersmcp.domain.OrderStatusView;
import com.example.ordersmcp.repository.OrderReadRepository;

@Service
public class OrderQueryService {

    private final OrderReadRepository repository;

    public OrderQueryService(OrderReadRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderStatusView getVisibleStatus(
            String orderId, String authenticatedOwnerId
    ) {
        OrderRow row = repository
                .findVisibleById(orderId, authenticatedOwnerId)
                .orElseThrow(OrderNotVisibleException::new);

        return new OrderStatusView(
                row.orderId(),
                row.deliveryStatus(),
                row.updatedAt()
        );
    }
}
```

`OrderNotVisibleException` is a project-defined business exception. You can use a shared message such as "no accessible order found" for both **non-existent** and **unauthorized** cases to prevent callers from probing resource existence.

### Why Place `@Transactional` on the Service?

- Business logic can be invoked from multiple channels, not just MCP.
- Transactions apply at a stable boundary, even if the tool adapter changes transport.
- Spring proxies handle `@Transactional` when the method is called **through the container-provided bean proxy**.
- Placing transactions on private methods or calling `this.someTransactionalMethod()` internally within the same bean under default proxy mode may bypass transaction advice.

Use constructor injection so the tool adapter calls the Spring-managed `OrderQueryService` bean rather than `new OrderQueryService(repository)`. When testing, verify that the project has an appropriate transaction manager; adding the annotation alone is insufficient without transaction infrastructure.

**Limitation:** `@Transactional(readOnly=true)` is a hint to the transaction manager and driver; it is not a hard security control and does not guarantee every database blocks write statements. Authorization remains an independent check.

## 6. Creating a Tool Adapter Using a Spring Bean and `@Tool`

The adapter translates AI intents into concrete service calls, with a contract that is easy for the model to understand.

```java
// security/AuthenticatedActorProvider.java
package com.example.ordersmcp.security;

public interface AuthenticatedActorProvider {
    String currentActorId();
}
```

The interface above represents the identity source **authenticated by the server**. In an HTTP implementation, it may rely on a Spring Security principal/claims or an authentication mechanism suited to the MCP transport. Having only the interface does not produce a working bean; the application must supply an implementation and test identity propagation to each tool call.

```java
// tool/OrderMcpTools.java
package com.example.ordersmcp.tool;

import com.example.ordersmcp.domain.OrderStatusView;
import com.example.ordersmcp.security.AuthenticatedActorProvider;
import com.example.ordersmcp.service.OrderQueryService;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderMcpTools {

    private final OrderQueryService orders;
    private final AuthenticatedActorProvider actorProvider;

    public OrderMcpTools(
            OrderQueryService orders,
            AuthenticatedActorProvider actorProvider
    ) {
        this.orders = orders;
        this.actorProvider = actorProvider;
    }

    @Tool(
        name = "get_order_status",
        description = """
            Read-only lookup of delivery status for an order with orderId.
            Use when the user asks where a specific order is in transit,
            whether it has been delivered, or what its latest status is.
            Does not create, modify, cancel, or refund an order.
            Requires the user to have permission to view the queried order.
            """
    )
    public OrderStatusView getOrderStatus(
            @ToolParam(
                description = "Exact order ID, e.g., DH-42; not a tracking number."
            )
            String orderId
    ) {
        if (orderId == null || !orderId.matches("DH-[0-9]{1,8}")) {
            throw new IllegalArgumentException("Invalid orderId");
        }

        String actorId = actorProvider.currentActorId();
        return orders.getVisibleStatus(orderId, actorId);
    }
}
```

Key points:

1. `@Component` makes `OrderMcpTools` a Spring bean so the container injects its dependencies.
2. `@Tool` describes the name and behavior visible to the MCP Client/model.
3. `@ToolParam` clarifies parameter meaning, helping generate clearer metadata/schema.
4. The tool method performs simple format validation, obtains the **authenticated identity**, and delegates to the service.
5. `OrderQueryService` enforces business logic and resource permissions, producing a restricted-field DTO.
6. Do not accept a model-supplied `userId` parameter to select user data; identity must originate from the authentication system.

**Critical trust boundary:** Do not assume the HTTP request's `SecurityContextHolder` is present on the thread executing the MCP callback, especially when the SDK/server processes asynchronously or switches schedulers. `AuthenticatedActorProvider` must be built on a verified per-request/per-call context propagation mechanism. If identity cannot be preserved, the tool must **fail closed** rather than executing with overly broad service-account privileges.

## 7. Registering the Tool Bean with `ToolCallbackProvider`

`@Tool` only marks a method as usable as a tool. Spring AI requires a provider to turn those methods into `ToolCallback` instances that the MCP Server starter can publish.

```java
// config/McpToolsConfiguration.java
package com.example.ordersmcp.config;

import com.example.ordersmcp.tool.OrderMcpTools;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderMcpTools orderMcpTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderMcpTools)
                .build();
    }
}
```

`MethodToolCallbackProvider` reads metadata from `@Tool` methods on the supplied object. Passing the **Spring-managed `OrderMcpTools`** keeps dependencies, proxies, and configuration consistent.

### 7.1. Does the MCP Server Starter Auto-Publish Providers?

In Spring AI releases supporting tool callback publishing via the MCP starter, auto-configuration collects eligible `ToolCallbackProvider` beans and registers them with the server. However, property names, APIs, and auto-discovery mechanics may change across versions.

**Verify in practice:**

- Do the `orderMcpTools` and `orderToolCallbacks` beans exist in the Spring context?
- Does the provider bean contain a callback named `get_order_status`?
- Has the MCP Server initialized with the `tools` capability?
- Does an MCP Client using the right revision/transport receive the tool and proper input schema from `tools/list`?

An application starting cleanly does not guarantee the provider is wired into the MCP Server. If the tool does not appear, inspect **Spring wiring** first before investigating model issues.

### 7.2. Avoiding Duplicate Registrations and Duplicate Names

You can accidentally publish the same tool twice when:

- A manual provider and another configuration both scan the same object.
- The same method is passed into multiple provider beans.
- Two servers/tool groups share the name `get_order_status` with different semantics.

Depending on the runtime, duplicate names can cause errors, get dropped, or route unexpectedly. Keep the tool list explicit, register once, and differentiate names when two business operations differ. When connecting multiple MCP Servers to one `ChatClient`, check the namespacing/aliasing rules applied by the adapter.

## 8. Spring Bean Lifecycle and Bean Scope

Tool adapters can mostly be singletons because they **hold no user state** and depend only on thread-safe services. Never store:

```java
// Anti-pattern: mutable token and userId in a shared singleton.
class UnsafeToolState {
    private String currentUserId;
    private String bearerToken;
}
```

When multiple users invoke the MCP Server concurrently, one request can overwrite another request's values. Instead:

- Obtain the authenticated context per call.
- Use immutable local variables/DTOs and transport-appropriate context propagation.
- Avoid holding JPA entities, transactions, or request-scoped dependencies beyond the duration of the call.
- If `@RequestScope` is needed, verify that the MCP callback runs within an active request context; with stdio or post-HTTP-request execution, request scope may not exist.
- When the SDK manages server/client beans via Spring, let the framework close connections/processes on context shutdown; do not create new MCP sessions or beans on every tool invocation.

### Transaction Proxy Boundary Example

```java
@Service
class OrderUpdateService {

    @Transactional
    public void updateOrder(String orderId) {
        // Write data via repository
    }

    public void updateViaSelfCall(String orderId) {
        updateOrder(orderId); // Internal call; may bypass the Spring proxy.
    }
}
```

The example illustrates a common AOP pitfall: `@Transactional` on a method invoked internally via `this` does not necessarily trigger advice under default proxy mode. Tool adapters should directly call **public methods on the injected service bean**, and test transactions/rollbacks at the service layer separately.

## 9. Tool Output: Clear DTOs and Helpful Schemas

MCP tools return data that the host can feed back to the model. Therefore, outputs need:

- Stable structure with domain-meaningful field names.
- Clear values (`IN_TRANSIT`, `DELIVERED`), plus timestamps or freshness indicators if needed.
- No secret fields, entity proxies, stack traces, tokens, or out-of-scope private data.
- Clear distinction between "no delivery estimate" and "confirmed delivery date X".
- Bounded size; for large datasets, return pagination or summaries.

Example of a structured tool result:

```json
{
  "orderId": "DH-42",
  "deliveryStatus": "IN_TRANSIT",
  "updatedAt": "2026-11-28T08:00:00Z"
}
```

The MCP SDK/adapter may serialize Java return values into content blocks inside `CallToolResult`; support for structured content and `outputSchema` varies by protocol revision and SDK. Do not assume a Java `record` automatically generates a full output schema in every version.

### Checking the Actual Input Schema

The Java method accepts `String orderId` with `@ToolParam`. Spring AI can infer the required argument and description; however, a regex in the method body **does not automatically become a JSON Schema `pattern`**. If strict schema constraints are needed, use the schema generation/customization mechanism supported by your Spring AI version, then inspect the metadata via `tools/list`. The server still requires runtime validation.

Minimum expected `inputSchema` example:

```json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "description": "Order ID, e.g., DH-42."
    }
  },
  "required": ["orderId"]
}
```

This is an **illustrative example**, not a guarantee of every schema attribute auto-generated by the provider. Property names must match the parameters accepted by the tool—do not advertise `id` in the schema while expecting `orderId` in code.

## 10. Validation and Authorization Are Two Separate Checks

Validation checks the **shape and validity** of input. Authorization checks **who may perform what action on which resource**.

| Check | Example | Responsible Layer |
|---|---|---|
| JSON Schema | `orderId` is a required string | Tool definition / client / server validator |
| Format | `DH-42` is valid, `abc` is invalid | Tool adapter or service |
| Business state | Order is in a state allowing the request | `OrderQueryService` / domain |
| Authentication | Who is the current caller? | Auth/transport infrastructure + actor resolver |
| Authorization | May this user view DH-42? | Service/backend/repository by owner/tenant |
| Rate limiting | One user calls `get_order_status` excessively | Gateway/server policy |
| Data minimization | Return only required fields | DTO/serializer/server policy |

Do not treat metadata like `@Tool(description = "admins only")` as access control. The model can suggest an invalid tool call; another MCP Client can also call `tools/call` directly. **The MCP Server must enforce authorization**, even when a model response sounds plausible.

### Propagating Identity Over HTTP MCP

For an HTTP MCP Server, Spring Security can authenticate tokens at the endpoint. An MCP request may be dispatched to a callback on an executor thread different from the Servlet thread. Do not write an actor resolver that only reads a `ThreadLocal` without verifying propagation.

Strategies to consider:

1. Propagate the token or authenticated principal in an explicitly scoped context for **each MCP request**.
2. Inside the callback, retrieve context via the SDK/Spring Security mechanism supported by your version or a verified adapter.
3. On the service/backend side, enforce permissions by identity and resource, never trusting parameters supplied by the model.
4. When context is missing or the user cannot be verified, return an access error.
5. In multi-tenant setups, every query needs tenant scoping; do not check only `orderId`.

With `stdio`, client/server typically run locally without an end-user bearer identity by default. Define the trust boundary and permission grant model explicitly; never treat OS process privileges as unrestricted permission to read all orders.

## 11. Mapping Errors from Service to Tool Result

An MCP invocation has multiple error layers:

```text
Client -> Transport -> MCP JSON-RPC -> Tool adapter -> Service -> Backend
```

Classification table:

| Error Source | Example | Desired Behavior |
|---|---|---|
| Transport | HTTP disconnect, timeout, dead stdio process | Client sees connection error; host reports data could not be retrieved |
| Protocol | Invalid method name, wrong revision, or malformed message | MCP/JSON-RPC error per contract |
| Input validation | Missing `orderId` or invalid format | Tool does not hit backend; returns understandable error |
| Authorization | Caller cannot view order | Deny without leaking another user's order details |
| Business | Order is no longer in a permitted state | Return appropriate business code/message |
| Backend | DB failure, REST API unavailable | Transient error, do not fabricate info, do not leak stack trace |
| Serialization | DTO cannot convert to tool result | Write sanitized technical log; return stable error |

A `tools/call` JSON-RPC request can succeed at the protocol layer while `CallToolResult` indicates a **tool execution error** (e.g., `isError`). That differs from transport or JSON-RPC errors. Whether Java exceptions map to `CallToolResult` or another error depends on the SDK/adapter; verify how your starter transforms exceptions.

### Classifying Exceptions in the Application

You can define types such as:

```java
public class InvalidToolInputException extends RuntimeException {
    public InvalidToolInputException(String message) {
        super(message);
    }
}

public class OrderNotVisibleException extends RuntimeException {
    public OrderNotVisibleException() {
        super("No accessible order found for current permissions");
    }
}
```

The classes above belong in **separate Java files** in a real project. Adapters may normalize client-facing error messages; however, **never catch all exceptions and return an "OK" string**. Distinguish error types, ensure tools do not report false success, and keep detailed diagnostics in internal logs (free of secrets).

Example of what NOT to do:

```java
@Tool(name = "get_order_status", description = "Look up order status")
public String unsafeGetStatus(String orderId) {
    try {
        return service.readStatus(orderId);
    } catch (Exception ex) {
        return "DELIVERED"; // Wrong: turns any error into a fake success result.
    }
}
```

When the backend is unavailable, state "unable to verify yet" rather than guessing `DELIVERED`. When retrying, retry only safe transient errors; for write operations, require idempotency or state reconciliation.

## 12. Reusing Services for REST and MCP Without Duplicating Logic

The same `OrderQueryService` can serve both traditional REST controllers and tool adapters:

```mermaid
flowchart TD
    W["Frontend / mobile"] --> R["REST Controller"]
    A["AI Host / MCP Client"] --> T["@Tool OrderMcpTools"]
    R --> S["OrderQueryService"]
    T --> S
    S --> X["OrderReadRepository"]
```

Layering principles:

- REST controllers handle frontend HTTP contracts: path/query parameters, status codes, and HTTP representations.
- MCP tool adapters handle model-facing contracts: names, descriptions, parameters, and tool results.
- Services enforce the single source of business rules.
- Downstream repositories/adapters handle data retrieval.

Do not make an MCP tool invoke a local REST controller in the same JVM just to reuse logic. That introduces unnecessary HTTP/serialization overhead and blurs responsibility boundaries. If the backend genuinely lives in another service, calling a REST client/gateway inside the service adapter is appropriate.

### Caution with Spring Cache and Transactions

Caching only helps if data may be reused. For user/tenant-scoped data, cache keys must include the identity scope or only cache shareable data; never return user A's result to user B.

Transaction and security annotations powered by Spring AOP must be invoked through the appropriate bean proxy. Tool methods may be executed by the SDK via reflection; therefore **place transactions/business rules on the injected service** and test how proxies behave rather than piling AOP annotations onto tool methods.

## 13. MCP Client Discovering Tools and `ChatClient` Using Results

Once the MCP Server is running, the MCP Client on the AI application side can:

1. Connect using the matching transport and protocol revision.
2. Discover tools via `tools/list`.
3. Convert tool definitions into `ToolCallback`/`ToolCallbackProvider` to pass into `ChatClient`.
4. When the model requests `get_order_status({"orderId":"DH-42"})`, invoke MCP `tools/call`.
5. Feed the result back into the conversation so the model can respond.

```mermaid
sequenceDiagram
    participant U as User
    participant A as ChatClient
    participant L as Model
    participant C as MCP Client
    participant S as MCP Server
    participant T as OrderMcpTools
    participant B as OrderQueryService
    C->>S: tools/list
    S-->>C: get_order_status + inputSchema
    U->>A: Has DH-42 been delivered?
    A->>L: Prompt + tool definitions
    L-->>A: get_order_status(orderId=DH-42)
    A->>C: ToolCallback
    C->>S: tools/call
    S->>T: getOrderStatus("DH-42")
    T->>B: getVisibleStatus(orderId, actorId)
    B-->>T: OrderStatusView
    T-->>S: DTO
    S-->>C: CallToolResult
    C-->>A: Tool result
    A->>L: Tool output data
    L-->>A: Grounded answer
    A-->>U: Verified status
```

In the AI application, you can configure `ChatClient` to receive the provider:

```java
// Wiring example in the consumer app, where MCP Client created the appropriate provider.
@Bean
ChatClient assistant(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks
) {
    return builder
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
}
```

If `tools/list` works but the chatbot does not call the tool, verify that the provider **is registered in the consumer application**, that the model received the tool schema, and that the model chose to call it. Having the `OrderMcpTools` Spring bean on the server does not automatically transport it to a `ChatClient` in another process.

### Tools Differ from Resources and Prompts

An MCP Server can also expose resources and prompts. However:

- `@Tool` and `ToolCallbackProvider` serve **tools**.
- Resources (e.g., `orders://policies/return`) use the SDK's resource registration/read mechanism.
- Prompt templates have their own prompt registration/get mechanism.

Do not assume registering a tool bean automatically exposes resources or prompts. When an application needs all three capabilities, verify `tools/list`, `resources/list`, `prompts/list`, and their respective execution methods independently.

## 14. Choosing Sync or Async for Tool Beans and Services

With WebMVC/Spring AI MCP Server `type: SYNC`, a simple Java tool such as `getOrderStatus` is synchronous and can call a blocking JDBC service. Configure appropriate timeouts, thread pools, and concurrency limits.

If the MCP Server/SDK uses async APIs or WebFlux:

- Do not run blocking JDBC/REST clients directly on the event loop.
- Offload blocking operations to a bounded scheduler/worker pool, or use an appropriate reactive backend.
- A method returning `Mono` does not prove its internals are non-blocking.
- Do not call `block()` on the event loop just to force a result for an adapter.
- Confirm that Spring Security/request context propagates properly across schedulers and callbacks.

Example at the application gateway layer:

```java
Mono<OrderStatusView> readOrderAsync(String id, String actorId) {
    return Mono.fromCallable(() -> orders.getVisibleStatus(id, actorId))
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(3));
}
```

This is a **Reactor orchestration pattern for a blocking service**, not an official MCP Java SDK tool registration API. An async SDK client and a sync server can still communicate over MCP if transport/revision match; the execution model on each side is an independent Java design choice.

## 15. Layered Testing: From Spring Bean to MCP Tool Call

A worthwhile test suite must prove **business rules, tool metadata, connectivity, and error handling**.

### 15.1. Unit Testing the Business Service

Mock `OrderReadRepository` and verify:

- Orders belonging to the user return the right DTO.
- Non-existent or out-of-scope orders throw `OrderNotVisibleException`.
- `ownerId` or sensitive fields are not returned.
- The repository is called with the exact user/tenant scope.

Example test using Mockito/JUnit (illustrative):

```java
@Test
void returnsOnlyVisibleOrderStatus() {
    OrderReadRepository repository = mock(OrderReadRepository.class);
    OrderRow row = new OrderRow(
        "DH-42", "user-1", "IN_TRANSIT",
        Instant.parse("2026-11-28T08:00:00Z")
    );
    when(repository.findVisibleById("DH-42", "user-1"))
            .thenReturn(Optional.of(row));

    OrderQueryService service = new OrderQueryService(repository);

    OrderStatusView result = service.getVisibleStatus("DH-42", "user-1");

    assertEquals("DH-42", result.orderId());
    assertEquals("IN_TRANSIT", result.deliveryStatus());
    verify(repository).findVisibleById("DH-42", "user-1");
}
```

This test does not start a Spring context, so it does not test `@Transactional`. To verify proxy/transaction behavior, add an integration test with a Spring context and a real transaction manager.

### 15.2. Unit Testing the Tool Adapter

Mock the service and `AuthenticatedActorProvider`:

```java
@Test
void validatesInputBeforeCallingService() {
    OrderQueryService service = mock(OrderQueryService.class);
    AuthenticatedActorProvider actors = mock(AuthenticatedActorProvider.class);
    OrderMcpTools tools = new OrderMcpTools(service, actors);

    assertThrows(IllegalArgumentException.class,
            () -> tools.getOrderStatus("not-an-order-id"));

    verifyNoInteractions(service, actors);
}
```

Add positive test cases verifying that the adapter obtains the authenticated actor and invokes the service with the **same request actor**, rather than a model-supplied user ID.

### 15.3. Spring Context Test Checking the Provider Bean

In the test environment, verify:

- `OrderMcpTools` and `OrderQueryService` are managed by Spring.
- `ToolCallbackProvider` exists and contains a callback named `get_order_status`.
- If AOP proxies are used, service methods are called through the proxy in the real execution path.
- Beans are not skipped due to packages outside component scan, wrong `@Profile`, wrong qualifiers, or unresolved multiple implementations.
- No duplicate provider/tool registrations exist.

A test can retrieve `ToolCallbackProvider` from the context and compare tool definitions, though the API to retrieve `ToolCallback[]` and exact method names may vary by Spring AI version. Write assertions against your locked API.

### 15.4. MCP Integration Test

Start a test MCP Server (HTTP on a random port or a stdio process fixture) and a real MCP Client matching the exact version/transport. Steps:

1. Client connects and completes lifecycle according to the revision.
2. `tools/list` returns `get_order_status` with a schema containing `orderId`.
3. `tools/call` with `DH-42` and a valid identity returns the expected result.
4. Missing/malformed input is rejected; repository is not called.
5. Unauthorized actor cannot obtain another user's order status.
6. Backend timeout/failure returns an accurate message without fabricating results.
7. If the server uses HTTP, verify endpoint, auth headers, session, and TLS/test gateway when present.
8. With multiple concurrent users, no permissions, sessions, or tokens bleed across requests.
9. When the MCP Client disconnects, verify server resources are released.

Never point integration tests at production URLs or credentials. Use database/backend fixtures, mock models, and test actor identities.

### 15.5. End-to-End Through `ChatClient`

Use a fake ChatModel capable of emitting deterministic tool calls or a controlled test model environment:

- Prompt "Has DH-42 been delivered?" triggers `get_order_status`.
- The real tool callback sends `tools/call` to the MCP Server.
- The exact result is fed back to the model; the answer reflects the verified `deliveryStatus`.
- When the backend fails or returns incomplete data, the chatbot says **cannot verify yet**, without guessing status.
- Conceptual questions not needing a tool do not invoke `get_order_status` unnecessarily.

**Reading the chatbot's answer alone is not enough to prove MCP was called.** Use traces/counters on callbacks, MCP Client/Server, or controlled mocks to verify execution.

## 16. Common Pitfalls When Connecting Tools to Spring Beans

| Symptom | Likely Cause | Check / Resolution |
|---|---|---|
| `NoSuchBeanDefinitionException` for service | Class lacks `@Service`, sits outside component scan, or conditional bean unsatisfied | Check root package, bean definitions, profiles |
| Java tool works directly but `tools/list` is empty | Provider not collected by server | Check `ToolCallbackProvider` bean, starter, and server config |
| Tool appears with unexpected name | `@Tool` name differs from expectation or adapter normalized it | Inspect tool definitions from `tools/list` |
| Tool has name but parameter binding fails | `@ToolParam`/schema and Java signature mismatch | Compare JSON inputSchema, property names, and validation |
| DB transaction does not work | Service instantiated with `new`, self-invocation, or missing transaction manager | Use injected Spring bean; test proxy/transaction |
| HTTP client authenticated yet tool lacks identity | Security context not propagated to callback | Check per-call principal and execution thread flow |
| Two users see the same cached result | Cache key omits tenant/user or singleton holds mutable identity | Fix scope/cache/authorization and test concurrency |
| Tool calls backend slowly | Timeout/pool/transport bottleneck, held threads | Measure each hop, bound concurrent calls |
| MCP Client connects yet `ChatClient` does not call tool | Client provider not registered with model runtime | Check tool definitions and callback wiring on host side |
| Exceptions turn into confusing HTTP 500s | Tool errors unmapped in adapter/SDK | Separate transport, protocol, and tool execution errors |
| A write operation executes twice | Retry after timeout without idempotency | Design operation IDs, reconciliation, and transactions |

### A Practical Diagnostic Sequence

**Spring context → provider callbacks → MCP `tools/list` → MCP `tools/call` → service/backend → `ChatClient` → final answer.**

Checking one boundary at a time avoids wasting time tweaking prompts when the real issue is a missing bean, or tweaking YAML transport when the real issue is authorization.

## 17. Hands-On Exercise: Turning an Existing Service into an MCP Tool

**Context:** Your team already has an `OrderQueryService` serving a REST API and wants to add chatbot capability for checking order status without changing how REST uses the business logic.

**Implementation Requirements:**

1. Create an `OrderStatusView` DTO containing only the fields to expose.
2. Keep query rules and authorization inside `OrderQueryService`, with injected repository/gateway.
3. Create `OrderMcpTools` as a separate Spring bean, injecting the service and actor provider.
4. Annotate with `@Tool(name = "get_order_status")` and a description stating when to use/not use it; describe `orderId` with `@ToolParam`.
5. Register the adapter in a `ToolCallbackProvider`.
6. Enable the MCP Server starter over Streamable HTTP or stdio, matching the protocol revision with the MCP Client.
7. Use `tools/list` to confirm metadata and `tools/call` to read order `DH-42` using an authorized test identity.
8. Test bad input, another user's order, backend errors, and timeouts; leak no data or stack traces.
9. Connect an MCP Client from a `ChatClient` application, ensuring the model receives tool definitions and calls actually reach the server.
10. Add tests proving both the REST controller and the MCP tool go through the **same service** while preserving separate response contracts.

### Acceptance Criteria

| Verification | Pass Condition |
|---|---|
| Bean graph | Spring creates tool adapter, service, repository, actor provider, and provider cleanly |
| Layering | Tool contains no SQL/REST client and service has no dependency on `ChatClient` or prompt metadata |
| Metadata | `tools/list` returns accurate name, description, inputSchema |
| Results | `tools/call` returns data for authorized orders using the right DTO |
| Authorization | Cannot view another user's order even if `orderId` is known |
| Error handling | Does not fabricate status on backend failure; invalid input is rejected |
| AI integration | Trace shows `ChatClient` → MCP Client → MCP Server → service |
| Operations | Timeouts, auth, transport, and logging configured appropriately for the environment |

## 18. Principles to Keep When Scaling to Many Tools

When exposing additional tools like `search_orders`, `get_return_policy`, or `request_order_cancellation`:

- Group tool adapters by business domain or action group; keep names, descriptions, and schemas consistent.
- Let services decide policies, transactions, and permissions; avoid duplicating code across tools.
- Use dedicated DTOs for results; never expose internal entities to the model.
- Read tools and write tools require distinct boundaries. Write tools may demand confirmation, locks/idempotency, and audit trails.
- For tools interacting with external systems, protect credentials and bound retries according to operation semantics.
- Reuse singleton Spring beans when stateless/thread-safe; never accumulate identity or request state in fields.
- With multiple MCP Servers, manage tool name collisions and server selection logic.
- When service contracts change, evaluate impacts on tool schemas, outputs, and integrated clients.
- Metadata changes can alter model tool selection; re-run tool-selection tests after editing names/descriptions.

## Checklist Before Delivering an MCP Server Tool

- [ ] `@Tool` resides on a Spring-managed or intentionally configured object, not instantiated ad hoc outside DI.
- [ ] `ToolCallbackProvider` registers the exact object with no duplicate callback names.
- [ ] The tool acts solely as an adapter; business logic, transactions, and permissions live in the service/backend.
- [ ] Adapter/service dependencies are injected via explicit constructors.
- [ ] `@ToolParam` and JSON input schema are verified via `tools/list`.
- [ ] Tool method validates inputs; server/backend authenticates identity and authorizes per resource.
- [ ] No per-request principal/token is stored in a singleton bean.
- [ ] Returned DTOs contain no entities, PII, or out-of-scope secrets.
- [ ] Error mapping never turns failures into fake success results.
- [ ] Tool names are stable and do not collide with other tools in the host.
- [ ] MCP Client matches the server's protocol revision and transport.
- [ ] `ChatClient` has the proper provider and logs/traces confirm callbacks actually run.
- [ ] Unit/service tests, MCP integration tests, and unauthorized/timeout cases are covered.
- [ ] Transactions, caching, context propagation, and concurrency behavior have been verified where needed.
- [ ] Access tokens, sensitive order details, or internal stack traces are never written to tool results or public logs.

## Conclusion

To connect tools with Spring beans and business service classes in `SPRING_AI_MCP`, use a **thin tool adapter** carrying metadata from `@Tool`/`@ToolParam` and registered via `ToolCallbackProvider`. The tool adapter delegates to a **container-managed Spring service**, where business rules, transactions, and authorization reside; repositories/gateways access data. The MCP Server handles protocol and transport, while the host-side MCP Client/`ChatClient` orchestrates model tool selection.

By verifying Spring beans, tool metadata, `tools/list`, `tools/call`, resource permissions, and the `ChatClient` loop step by step, development teams can reuse existing business logic to build contract-accurate, maintainable, production-ready AI tools.

### References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `@ToolParam`, `ToolCallbackProvider`, and tool registration.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): MCP Server/Client and interoperability.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): configuration and publishing MCP tools.
- [Spring Framework — Dependency Injection](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html): Spring beans and constructor injection.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): proxies and `@Transactional`.
- [MCP Specification — Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools): tool metadata, listing, and calling.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): Java APIs and transports by version.

**Version note:** Annotation names, builders, starters, schema handling, and transport properties must be cross-checked against your actual Spring AI BOM, MCP Java SDK, and MCP protocol revision. Code snippets in this lesson illustrate integration boundaries and essential pieces; running a complete system requires adding repository implementations, an authenticated actor provider, security/transaction dependencies, and environment-appropriate configuration.
