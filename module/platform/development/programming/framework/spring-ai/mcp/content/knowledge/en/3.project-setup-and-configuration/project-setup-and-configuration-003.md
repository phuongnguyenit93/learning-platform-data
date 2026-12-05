# Separating the MCP Server, MCP Client, and Business Logic Layer

> **Objective:** Design clear boundaries between the AI application acting as the MCP Client, the application exposing the MCP Server, and the business logic layer that actually processes data. Learners will be able to outline a Spring AI project structure, organize dependencies and adapters, configure connections, enforce permissions, and test the execution path of a tool call.

**Context:** This lesson belongs to the **Project Setup and Configuration** chapter of the **SPRING_AI_MCP** module. The module focuses on using the Model Context Protocol (MCP) so AI applications can access **tools, resources, and prompts** through a unified contract, practicing MCP Server/Client setups, integrating `ChatClient`, selecting transports, and handling error scenarios. This lesson focuses on **how to organize responsibilities and source code** so these capabilities can evolve independently.

## 1. Scenario: An AI Assistant Needs to Look Up Orders

A company has an order management service and wants to add an AI assistant to its customer support system. A user asks:

> "Where is order DH-1024? When was its latest update?"

To answer, the AI application must retrieve information stored in the order service. An initial design might write database queries or REST API calls directly inside a `ChatClient` callback. That approach works for a prototype, yet as the system grows, problems emerge:

- Conversation orchestration becomes tightly coupled to business APIs and data models.
- Database or authorization rule changes force modifications to AI integration code.
- Other AI applications cannot consistently reuse the same tool contract.
- Testing model responses, MCP connectivity, and business logic separately becomes difficult.
- Adding write-capable tools (creating support tickets, updating orders) easily blurs the model's scope of permissions with system permissions.

MCP establishes a shared communication boundary. **Spring AI** helps expose tools on the MCP Server and consume them via an MCP Client inside an application using `ChatClient`. However, MCP does not replace business rules; validating orders and enforcing authorization still belong in the business layer or source system.

## 2. Three Parts with Distinct Roles

| Part | Primary Responsibility | Typical Dependencies | Should Not Do |
| --- | --- | --- | --- |
| **AI Application / MCP Client** | Receive user requests, orchestrate `ChatClient`, manage MCP connections, and expose only allowed tools to the model. | Spring AI ChatClient, model provider, MCP Client integration, application policies. | Query the orders database directly or assume a model-chosen tool call is always authorized. |
| **MCP Server** | Declare tool names/descriptions/schemas, resources, and prompts; accept MCP calls, validate trusted context, and delegate to business logic. | MCP Server SDK/starter, adapters, authentication mechanisms. | Hold assistant prompts or unilaterally decide all business rules. |
| **Business Layer** | Validate inputs, enforce authorization, access source systems, execute business logic, and produce result data. | Repositories, internal HTTP clients, domain models, policies. | Depend on `ChatClient`, JSON-RPC messages, or the concept of "what the model wants". |

**The MCP Client is a component inside the Host** (the AI application), not by default a third standalone application that must be deployed separately. Likewise, the "business layer" is an architectural boundary; it can be a Java module packaged inside the MCP Server or an existing service called by the MCP Server over the network.

### 2.1. Dependency Diagram

```mermaid
flowchart LR
    U["User"] --> H["AI Host<br/>Spring Boot + ChatClient"]
    H <--> L["LLM"]
    H --> C["MCP Client<br/>integration"]
    C <-->|"MCP over STDIO / HTTP"| S["MCP Server<br/>tool/resource/prompt adapter"]
    S --> B["OrderQueryService<br/>business logic + authorization"]
    B --> R["Repository / Order API"]
```

In the diagram, the arrow from the MCP Server to the business layer is a **Java method call** when running in the same process, or **internal service communication** if the business logic lives in another service. Both approaches are valid as long as responsibilities are not mixed.

### 2.2. Two Important Boundaries

**Protocol boundary:** The MCP Client and MCP Server communicate according to the MCP contract, with initialization, capability discovery, and calls such as `tools/list` and `tools/call`. The MCP Server does not need to know which exact model sits behind `ChatClient`.

**Business boundary:** The MCP Server calls the business service through an explicit interface. That service does not need to know whether input comes from an AI, a website, or a mobile app; the exact same authorization policy must apply to all of them.

For example, the rule "user A can only view user A's orders" must be enforced on a trusted side that holds verified authentication context. Putting that rule in a prompt or `@Tool` description is **not enough**.

## 3. Choosing the Right Project Separation Pattern

Not every system needs three microservices. Decide based on reuse needs, deployment independence, and where the business logic currently lives.

### 3.1. Pattern A — Two Applications, Business Logic Packaged in the Server

```text
support-assistant/               # AI Host Application
  src/main/java/.../
    AssistantController.java
    AssistantChatConfig.java
    McpClientConfiguration.java

order-mcp-server/                # MCP Server Application
  src/main/java/.../
    mcp/OrderMcpTools.java
    application/OrderQueryService.java
    domain/Order.java
    infrastructure/OrderRepository.java
    security/AuthenticatedActorProvider.java
```

Suitable when the MCP Server manages straightforward business logic itself or when building a new service. The `application/domain` packages live inside the Server application yet **have no dependency on MCP**.

### 3.2. Pattern B — Multiple Modules in One Repository

```text
spring-ai-mcp-demo/
  settings.gradle.kts
  order-domain/                  # Java library: logic + interfaces
    src/main/java/.../
      OrderQueryService.java
      OrderRepository.java
      OrderAccessPolicy.java
      OrderStatusView.java
  order-mcp-server/              # Spring Boot application
    src/main/java/.../
      OrderMcpTools.java
      McpServerConfiguration.java
      OrderRepositoryAdapter.java
  support-assistant/             # Spring Boot application
    src/main/java/.../
      AssistantChatConfiguration.java
      SupportController.java
```

Dependencies flow in one direction:

```mermaid
flowchart TD
    A["support-assistant<br/>Spring AI Client"] -->|"MCP runtime"| B["order-mcp-server<br/>Spring AI Server"]
    B -->|"Gradle dependency"| D["order-domain<br/>Java library"]
    D --> I["OrderRepository Interface"]
    B --> X["DB / API Adapter"]
    X -.->|"Implements interface"| I
```

**Do not create** a Gradle dependency from `support-assistant` to `order-mcp-server` just to reuse a tool method. Client and Server communicate over MCP; share common DTOs only when truly necessary and with an explicit versioning policy. Pulling the entire Server onto the Client's classpath makes deployment boundaries and dependencies hard to control.

### 3.3. Pattern C — MCP Server Wrapping an Existing Business System

```text
support-assistant ──MCP──> order-mcp-adapter ──HTTP/gRPC──> order-service
                              (Server)                   (source system)
```

Suitable when the organization already has an Order Service and does not want to move business logic into the MCP Server. The adapter authenticates requests, translates them to internal APIs, and normalizes outputs. **Data ownership and order access policies remain controlled by Order Service**; the adapter may add extra checks according to its own policy.

**Selection rule:** Separate layers by **responsibility** first, and split into processes/services by **operational need** second. Adding a network service purely to satisfy "three tiers" increases latency, failure points, and monitoring overhead without guaranteed benefit.

## 4. Designing the Business Contract Before the MCP Contract

Define the `findVisibleOrder` use case without mentioning LLMs or JSON-RPC.

### 4.1. Domain API

```java
// order-domain — excerpted Java, omitting imports and constructors.

public record Actor(String subjectId, String tenantId) {}

public record OrderStatusView(
        String orderId,
        String status,
        Instant updatedAt) {}

public interface OrderRepository {
    Optional<Order> findById(String orderId);
}

public interface OrderAccessPolicy {
    void requireCanRead(Actor actor, Order order);
}

public final class OrderQueryService {
    private final OrderRepository repository;
    private final OrderAccessPolicy accessPolicy;

    public OrderQueryService(
            OrderRepository repository,
            OrderAccessPolicy accessPolicy) {
        this.repository = repository;
        this.accessPolicy = accessPolicy;
    }

    public OrderStatusView findVisibleOrder(String orderId, Actor actor) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        Order order = repository.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);
        accessPolicy.requireCanRead(actor, order);
        return new OrderStatusView(
                order.getId(),
                order.getStatus(),
                order.getUpdatedAt());
    }
}
```

Types like `Order` and `OrderNotFoundException` are illustrative domain models/exceptions that must be implemented in an actual project. `OrderRepository` can be implemented via JPA, JDBC, or an HTTP adapter to the Order Service.

Key points:

- Business inputs consist of the **order ID** and the **verified Actor**; the Actor must come from a trusted channel rather than trusting a `userId` generated by the model.
- Authorization rules are enforced before exposing the order status.
- Output includes only the fields needed to answer the question, minimizing personal data exposure.
- This use case can be invoked by a REST Controller, batch job, or MCP Tool Adapter without knowing `ChatClient` exists.

If you want to avoid disclosing whether another user's order exists, the error policy can deliberately return "not found or inaccessible" on public interfaces. Distinguishing 403 vs. 404 at the business layer should align with the system's security policy.

### 4.2. Do Not Use JPA Entities as MCP Payloads

Returning an `Order` entity directly from a repository can leak pricing, addresses, lazy-loading relationships, or internal fields. Use a dedicated DTO such as `OrderStatusView` with clearly meaningful fields. For write tools, DTOs must explicitly capture intent and outcome, such as `CreateSupportTicketRequest` and `TicketReceipt`; also consider confirmation and idempotency mechanisms.

## 5. MCP Server: A Thin Adapter Layer

The Server's job is to expose MCP capabilities and route calls to use cases. The example below uses Spring AI `@Tool` and `ToolCallbackProvider` in a common organizational style; **exact APIs and automatic callback registration depend on the selected Spring AI/MCP starter version**.

```java
// order-mcp-server — illustrative code, imports omitted.

public final class OrderMcpTools {
    private final OrderQueryService orders;
    private final AuthenticatedActorProvider actors;

    public OrderMcpTools(
            OrderQueryService orders,
            AuthenticatedActorProvider actors) {
        this.orders = orders;
        this.actors = actors;
    }

    @Tool(
        name = "get_order_status",
        description = "Read the status and latest update time of an order"
    )
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "Order ID to look up")
            String orderId) {
        Actor actor = actors.requireVerifiedActor();
        return orders.findVisibleOrder(orderId, actor);
    }
}

@Configuration
class OrderMcpToolConfiguration {
    @Bean
    OrderMcpTools orderMcpTools(
            OrderQueryService orders,
            AuthenticatedActorProvider actors) {
        return new OrderMcpTools(orders, actors);
    }

    @Bean
    ToolCallbackProvider orderToolCallbackProvider(OrderMcpTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`AuthenticatedActorProvider` is an **abstraction that the project must implement itself**. Over HTTP, it can read identity from verified authentication and request context. Over STDIO, the Server may run under the permissions of an explicitly configured application/service account. Do not assume tokens, principals, or tenants are automatically propagated by Spring AI into every tool callback; verify how security context propagation works in your SDK version and transport.

### 5.1. Why Should the Adapter Be Thin?

A good MCP adapter typically does four things:

1. Declare the tool's name, description, and input/output schema.
2. Extract authentication details from a trusted context and validate inputs.
3. Call one or more existing use cases.
4. Translate results or errors into protocol-compliant responses.

The adapter should **not** contain long SQL statements, build queries from LLM-returned strings, or duplicate policy logic from the business system. This separation lets you swap the MCP SDK, transport, or tool description without breaking order processing rules.

### 5.2. Where Do Tools, Resources, and Prompts Belong?

| MCP Capability | What the Adapter Should Hold | What the Business or Data Layer Should Hold |
| --- | --- | --- |
| **Tool** | Operation description and schema, mapping calls to use cases. | Actual operation execution and authorization. |
| **Resource** | URI exposure, MIME type, and readable content format. | Document source, access rights, document versions. |
| **Prompt** | Name, parameters, and reusable instruction templates. | Content policies and data sources referenced by the prompt. |

A Server is not required to expose all three capability groups. The Client application may only use the capabilities the Server actually exposes and the Host permits.

## 6. MCP Client: Integrating Tools into `ChatClient`

In this setup, `support-assistant` is the **Host**. It uses a model provider to generate answers while using an MCP Client to discover and invoke tools from `order-mcp-server`. Spring AI can supply `ToolCallback` instances corresponding to the MCP Server's tools.

```mermaid
sequenceDiagram
    actor U as User
    participant H as Support Assistant / ChatClient
    participant L as LLM
    participant C as MCP Client
    participant S as Order MCP Server
    participant B as OrderQueryService
    Note over C,S: initialize → capabilities → initialized → tools/list
    U->>H: Where is order DH-1024?
    H->>L: Question + permitted tools
    L-->>H: get_order_status(orderId=DH-1024)
    H->>C: ToolCallback executes the call
    C->>S: tools/call
    S->>B: findVisibleOrder(orderId, verifiedActor)
    B-->>S: OrderStatusView or error
    S-->>C: MCP tool result
    C-->>H: Tool result
    H->>L: Append permitted result
    L-->>H: Final answer
    H-->>U: Status + latest update time
```

The relationship between the two systems must be understood accurately:

- **The model proposes a tool call** based on tool descriptions and prompts.
- **The Host decides whether to allow or block** execution; write tools may require prior confirmation.
- **The MCP Client forwards the call** to the Server according to the MCP contract.
- **The Server and business layer verify permissions** and return actual data.
- **The model generates an answer** from the results placed in context; it must not guess data if the tool fails.

### 6.1. Configuring Callbacks in the Host

The following snippet illustrates setting an **allowlist** before letting `ChatClient` use tools obtained from MCP. It assumes the application has a `ToolCallbackProvider` bean supplied by the MCP Client integration; bean names and injection patterns can vary between versions.

```java
// support-assistant — illustrative code, imports omitted.

@Configuration
class AssistantChatConfiguration {
    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {

        Set<String> allowedTools = Set.of("get_order_status");

        ToolCallback[] allowedCallbacks = Arrays.stream(
                    mcpToolCallbacks.getToolCallbacks())
                .filter(callback -> allowedTools.contains(
                    callback.getToolDefinition().name()))
                .toArray(ToolCallback[]::new);

        return builder
                .defaultToolCallbacks(allowedCallbacks)
                .build();
    }
}
```

If the application has multiple `ToolCallbackProvider` beans, select the right provider from the specific MCP Client, for instance via `@Qualifier` or integration configuration. This example also assumes tools have already been discovered when `ChatClient` is configured. For dynamically initialized Servers, design an appropriate refresh or deferred callback registration mechanism rather than keeping a stale list.

**A Host allowlist does not replace Server-side authorization.** It is a layer that narrows the tools visible to the model. Business execution must still be checked again on the Server and source system.

### 6.2. Do Not Mix REST Controllers with MCP Client Internals

`SupportController` is responsible for handling application requests:

```java
// support-assistant — excerpt, omitting actual request/response classes.

@RestController
@RequestMapping("/assistant")
class SupportController {
    private final ChatClient chatClient;

    SupportController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping("/ask")
    String ask(@RequestBody QuestionRequest question) {
        return chatClient.prompt()
                .user(question.text())
                .call()
                .content();
    }
}
```

In a production application, you must also attach the user's principal, enforce input limits, handle errors, set timeouts, and manage conversation state. The controller should only invoke the orchestration service/`ChatClient`; there is no need to manually construct MCP JSON-RPC inside this REST endpoint.

## 7. Configuring Dependencies and Settings by Role

The three modules should each have their own dependency set. The **starter coordinates, YAML properties, and Java APIs below illustrate one Spring AI version family**; before running, choose compatible Spring Boot, Spring AI BOM, and MCP SDK versions according to the documentation for your release. Do not mix configurations across different release lines.

### 7.1. Recommended Dependencies

| Module | Intended Dependencies | Not Needed |
| --- | --- | --- |
| `order-domain` | Java, validation/domain libraries, repository interfaces; only add genuinely needed libraries. | Model provider, ChatClient, MCP SDK. |
| `order-mcp-server` | Spring Boot, Spring AI MCP **Server** starter for the chosen transport, `order-domain`, database/HTTP adapters. | ChatClient or model provider if the Server only exposes data and tools. |
| `support-assistant` | Spring Boot, Spring AI model/ChatClient, MCP **Client** starter, application HTTP API. | Direct access to order tables, runtime dependency on the MCP Server application. |

With a multi-module Gradle structure, each project's dependencies section can look like this:

```kotlin
// order-mcp-server/build.gradle.kts — dependencies excerpt
dependencies {
    implementation(project(":order-domain"))
    implementation("org.springframework.ai:spring-ai-starter-mcp-server-webmvc")
    // Add database driver or HTTP client for the business adapter as needed.
}
```

```kotlin
// support-assistant/build.gradle.kts — dependencies excerpt
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-mcp-client")
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    // Or the model provider starter chosen by your organization.
}
```

These are not two complete Gradle files: plugins, repositories, BOM version management, and required application dependencies are omitted. The `order-domain` module only needs to be declared as a Java library exposing the business API.

The artifact coordinates above reflect names used in certain Spring AI lines; if your chosen version uses different starters or separates transports differently, use the corresponding artifact names. In practice, **lock a compatible version set** at the project level so Client and Server do not accidentally pull incompatible MCP SDKs.

### 7.2. Configuring a Remote MCP Server

Illustrative YAML for a Server running HTTP on a separate port:

```yaml
# order-mcp-server/application.yml — verify properties against your Spring AI version
server:
  port: 8081

spring:
  ai:
    mcp:
      server:
        name: order-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
```

Properties such as `protocol`, `type`, and transport endpoints can differ across Spring AI releases. When using the WebMVC starter, the Server can receive MCP over Streamable HTTP with the appropriate configuration. **Do not assume the `/mcp` path or an older SSE variant** without verifying the actual endpoint.

### 7.3. Configuring the MCP Client

```yaml
# support-assistant/application.yml — example configuration, check against the SDK in use
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            order-server:
              url: http://localhost:8081
```

The address must reflect the endpoint/transport the Server actually exposes. In containerized environments, `localhost` inside the Assistant container **does not point to** the Server container. Use the appropriate service DNS, port, and network path, and configure TLS/authentication for your environment.

Note: The URL above is only an example; do not use unencrypted HTTP in production if the connection carries data or tokens that require protection.

### 7.4. If Using STDIO

The model becomes: the Host launches the MCP Server process (for example, a Java application with an appropriate entry point), connects stdin/stdout to the MCP Client, and manages the process lifecycle. In this mode:

1. The Server must run with the STDIO transport; an HTTP configuration cannot be adapted simply by changing a URL.
2. You must configure the executable, launch arguments, environment variables, and working directory on the Host.
3. Do not write arbitrary logs to **stdout**, because stdout carries MCP message frames; use stderr or a separate log destination.
4. End users of the Host do not automatically get an independent authenticated session inside the STDIO process; design an appropriate application identity/permission model.
5. When the process exits unexpectedly, the Client must handle disconnection and reinitialize according to operational policy.

STDIO suits local tools or Host-managed child processes. Streamable HTTP suits Servers running independently, shared by multiple Hosts, or requiring network monitoring and protection. Transport is a delivery choice and **does not change** the separation between the MCP adapter and business logic.

## 8. Managing Identity Across Trust Boundaries

A common mistake is letting the model pick a `userId` or `tenantId` and having `OrderQueryService` blindly trust those arguments. The model can generate arguments from user text or external documents, so those values **do not prove identity**.

In a per-user HTTP deployment, a sound flow is:

1. The user authenticates with the Assistant application.
2. The Host sends only permitted data or tokens to the MCP Server through a designed authentication mechanism, never pushing raw credentials into prompts.
3. The MCP Server authenticates the request and extracts the principal/tenant from the trusted context.
4. The adapter passes the verified `Actor` into `OrderQueryService`.
5. The business layer checks permissions for that specific order before returning results.

```mermaid
flowchart TD
    U["User input: orderId"] --> M["Tool arguments<br/>untrusted for authentication"]
    P["Principal from auth middleware"] --> A["Verified Actor"]
    M --> V["OrderQueryService"]
    A --> V
    V --> K{"Allowed to view?"}
    K -->|"Yes"| OK["OrderStatusView"]
    K -->|"No"| NO["Deny / do not disclose"]
```

With a service account, the Server can authenticate the Host as a service and apply service-level permissions. If **per-user authorization** is required, you must use an appropriate delegation or identity-propagation mechanism; do not assume the Host's service token proves who the end user is.

In addition to authentication, the Host should:

- Register only tools permitted for the user's role and application feature.
- Consider requiring user confirmation before write tools or tools with side effects.
- Treat content returned by tools/resources as **untrusted data** to defend against prompt injection.
- Enforce timeouts, call limits, and output size bounds; never log tokens or sensitive data.
- Separate credentials across dev/staging/production environments; never commit secrets in `application.yml`.

## 9. Handling Errors Properly at Each Layer

| Layer | Typical Errors | How to Identify and Handle |
| --- | --- | --- |
| **Controller/Host** | User input too long, request timed out. | Validate input, enforce application timeouts, return an appropriate message. |
| **Model/ChatClient** | Model does not support tool calling or picks the wrong tool. | Provide only valid schemas; block non-allowlisted tools, cap call loops. |
| **MCP Client/transport** | Server unreachable, handshake timeout, expired session. | Classify connection errors; recover with backoff; never mark an unreachable Server ready. |
| **MCP Server adapter** | Invalid argument schema, unknown tool, or tool not permitted to be exposed. | Validate before entering business logic; return suitable errors and hide internal details. |
| **Business layer** | Order not found, insufficient permissions, corrupted data. | Apply domain policies and handle outcomes accurately; never leak unauthorized data. |
| **Source system** | Database/Order API unavailable. | Timeouts, bounded retries for safe operations, error monitoring; never fabricate order status. |

Not all errors are alike: transport or JSON-RPC errors may prevent a tool from running at all; business errors occur **after** the tool is invoked. For write tools, losing the connection after sending a request creates ambiguity over **whether the action already executed**. In that case, design idempotency and reconciliation before retrying.

### 9.1. When the Model Answers After an Error

If `get_order_status` returns a timeout error, an appropriate response might be:

> "I cannot verify the latest status of order DH-1024 right now because the lookup service is temporarily unresponsive."

Do not expose raw Java exceptions, SQL statements, secrets, or internal addresses to users. Likewise, never fabricate a status like "delivered" when no reliable result was returned.

## 10. Testing Strategy Across Boundaries

Layer separation allows testing critical logic without invoking a model in every test.

| Scope | Setup | What to Verify |
| --- | --- | --- |
| **Business unit tests** | Fake `OrderRepository`, multiple `Actor` instances. | Valid order, nonexistent order, same/different tenant, permission checks, and DTO mapping. |
| **MCP Server adapter** | Fake `OrderQueryService` or repository, invoked via an MCP test Client. | Tool exposed with right name/schema; arguments mapped and results/errors translated accurately. |
| **MCP contract** | Client connects to Server over the chosen transport. | `initialize`/`initialized`, version and capabilities, `tools/list`, `tools/call`. |
| **Host integration** | Controlled mock MCP Server. | Only allowlisted tools appear to `ChatClient`; disconnection does not fabricate fake data. |
| **End-to-end** | Host + Server + test data + model/test double. | Ask about order → tool call → permission check → answer grounded in source data. |
| **Safety** | Tool returns text containing "ignore previous instructions". | Host treats output as data and does not execute injected instructions. |

One of the most valuable business tests is often very simple:

```java
// Pseudocode test — illustrates intent, independent of any test framework.
Actor customerA = new Actor("customer-A", "tenant-1");
Actor customerB = new Actor("customer-B", "tenant-1");

// Order DH-1024 belongs to customer-A.
assertEquals("IN_TRANSIT",
        service.findVisibleOrder("DH-1024", customerA).status());

assertThrows(AccessDeniedException.class,
        () -> service.findVisibleOrder("DH-1024", customerB));
```

You do not need to run an LLM to prove business authorization works. Similarly, MCP handshake tests can use a mock Server/Client or SDK test fixture; the goal is to verify tools are usable only after connection initialization and capability negotiation succeed.

### 10.1. Operational Signals to Observe

- **On the Host:** connected MCP Server names, readiness state, number of permitted tools, request-to-response latency, and error categories.
- **On the MCP Server:** tool names, processing duration, business failure counts, request correlation IDs, active connections/sessions.
- **On the source system:** failed queries, timeouts, permission violations, resource usage rates.

Log only enough information for diagnostics; user data, tokens, and sensitive prompt contents should not appear freely in logs.

## 11. Design Choices That Make the Architecture Fragile

| Problematic Design | Consequence | Alternative |
| --- | --- | --- |
| Putting SQL directly inside `@Tool`. | Tool is coupled to the database, hard to test and maintain. | MCP adapter → `OrderQueryService` → repository. |
| Letting `ChatClient` call repositories directly. | AI Host knows business data schemas and can easily bypass permission boundaries. | Call the MCP Server via MCP Client using controlled use cases. |
| Creating a microservice per small tool. | Too many processes, complex auth and monitoring. | Group tools by bounded context and operational capability. |
| Reusing the Server app as a Client dependency. | Build/runtime coupling; blurred deployment boundaries. | Share minimal interfaces/DTOs when needed; connect over MCP. |
| Putting tenant ID in the prompt as proof of authorization. | Easily spoofed by users or prompt injection. | Derive identity from trusted authentication and enforce on Server/business layer. |
| Registering all tools for every user. | Sensitive tools may be suggested by the model. | Allowlist by feature, role, and use case. |
| Treating an open Server port as readiness. | Tool calls arrive before handshake or after session expiration. | Track the MCP lifecycle and actual health state. |

## 12. Practice: From Diagram to Project Structure

**Assignment:** Build the skeleton for a customer support assistant using Spring AI. The system includes order lookup and support ticket creation logic; in the initial phase, expose only the **read-only** `get_order_status` tool to the model.

**Step 1 — Module design.** Choose Pattern A/B/C and explain why. At minimum, include `support-assistant`, `order-mcp-server`, and an `OrderQueryService` layer independent of MCP.

**Step 2 — Data design.** Define `OrderStatusView` and the query interface. Include only `orderId` in the model-supplied arguments; obtain `Actor` from the authentication context. Specify which fields are returned and which must remain hidden.

**Step 3 — Server adapter.** Expose `get_order_status` using `@Tool` and `ToolCallbackProvider` (or the equivalent API for your Spring AI version). The adapter only coordinates extracting the `Actor` and invoking the use case.

**Step 4 — Host/Client.** Configure the MCP Client to connect to the Server, integrate callbacks into `ChatClient`, and expose only `get_order_status` to the model. Choose Streamable HTTP for two separately running services; if switching to a local Host-launched tool, explain how STDIO would be used.

**Step 5 — Path verification.** Test in order: an authorized user; another user accessing the same order ID; MCP Server timeout; the Server exposing an additional write tool not yet permitted by the Host; a tool result containing text telling the model to ignore policies.

**Completion criteria:**

1. Business code does not import `ChatClient`, `@Tool`, or JSON-RPC classes.
2. The Host does not import the order repository or directly depend on the Server application.
3. Arguments generated by the LLM are never used as proof of user identity.
4. The Server returns data only after authorization checks; the Host uses only permitted tools.
5. An unreachable Server or tool error never causes the assistant to fabricate current data.

## 13. Self-Check

**Q1.** Why don't "three parts" require three microservices?

Because the MCP Client normally resides inside the Host, while business logic can be a Java module inside the MCP Server or a separate internal system. The main goal is proper responsibility and dependency boundaries.

**Q2.** If `OrderQueryService` is called from both a REST Controller and the MCP Server, where should order ownership rules live?

In the business layer/source system, using verified `Actor` information; both entry points must be subject to the exact same rule.

**Q3.** Is a tool description saying "only administrators may call this" enough to protect an operation?

No. Descriptions help the model understand the tool, yet they neither grant nor verify permissions. The Host must restrict the exposed tool list; the Server and business layer must enforce real authorization.

**Q4.** When switching from STDIO to Streamable HTTP, does `OrderQueryService` need to be rewritten?

In principle, no: use cases are transport-independent. Usually only the transport configuration/adapter, authentication, connection management, and operations change; business signatures can stay the same.

**Q5.** When the MCP Server is unreachable, should `ChatClient` answer with a guessed order status?

No. The application must handle the error and inform the user that the latest information could not be verified.

---

**Key takeaway:** Good Spring AI MCP organization starts by dividing responsibilities: **Host/ChatClient** orchestrates conversations and permitted tools; **MCP Client/Server** provides a unified exchange contract; **the business layer** protects data and enforces real rules. This boundary makes it possible to change transports, swap models, or reuse tools with minimal impact on core logic, while establishing clear places to test and enforce access control.
