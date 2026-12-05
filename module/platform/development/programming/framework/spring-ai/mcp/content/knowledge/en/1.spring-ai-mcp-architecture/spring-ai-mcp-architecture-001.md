# MCP Solves the Problem of Connecting AI Applications to External Systems

> **Lesson Objective:** Understand why AI applications need a unified connection contract, what MCP standardizes, where Spring AI fits in, and what risks must be controlled when introducing external data or tools into the conversation flow.

**Scope:** This introductory lesson belongs to the **Spring AI MCP Overview and Architecture** chapter of the **SPRING_AI_MCP** module. Later parts of the module cover implementing MCP Servers/Clients and deeper integrations; here, we move from practical needs to an architecture clear enough to choose a transport, wire tools into `ChatClient`, and design tests.

## 1. Why Is a Language Model Alone Not Enough for Business Applications?

Large Language Models (LLMs) can explain, reason over provided context, and generate natural responses. However, the model itself typically **has no direct access** to orders in progress, current inventory, employee work schedules, or enterprise authorization systems. Knowledge learned during training also cannot replace reading the live business state at the moment the user asks a question.

For example, a user asks a sales assistant:

> "Has my order DH-1024 been delivered yet? If not, please tell me the latest update time."

To answer reliably, the application needs to perform a sequence of tasks outside the text-generation capability of an LLM:

1. Determine which orders the requester is allowed to view.
2. Call the order management system with ID `DH-1024`.
3. Retrieve the actual status and update timestamp.
4. Pass the result as context for the model to generate an easy-to-understand answer.
5. Handle cases such as an invalid order ID, insufficient permissions, service downtime, or request timeouts.

Without an integration layer, the LLM can only answer from data previously placed in the prompt or guess. Guessing an order status is unacceptable in a business system.

### 1.1. The Integration Growth Problem

Before a common protocol existed, each AI application typically had to write custom integration code for each service: describing functions, mapping arguments, calling APIs, parsing results, handling errors, and maintaining the tool list for the model.

Suppose there are three AI applications: a customer care assistant, an operations assistant, and an analytics assistant; and four systems: orders, inventory, CRM, and documentation. If each application uses its own integration mechanism, the engineering team must maintain many connection combinations. The same "look up order" feature may need to be implemented and tested repeatedly in multiple places.

MCP aims to reduce this repetitive integration work: a business system can expose an **MCP Server** with a set of capabilities described according to the protocol, while AI applications use a compatible **MCP Client** to discover and invoke them. This is the benefit of standardizing the contract; each organization must still implement business logic, authentication, authorization, and appropriate operations.

## 2. What Does MCP Standardize?

**Model Context Protocol (MCP)** is an open protocol that enables an application integrating an AI model to exchange messages with servers providing external tools and context. MCP is not an AI model, a database, an authorization system, or a service that automatically performs all integrations. It defines roles, capabilities, and how messages are exchanged so both sides work together under a shared contract.

Three roles to distinguish:

| Role | Responsibility | In the Order Example |
| --- | --- | --- |
| **Host** | The application that orchestrates the AI experience, manages sessions, chooses which MCP Servers are allowed, and decides when to pass data to the LLM. | The assistant application written with Spring Boot/Spring AI. |
| **MCP Client** | The component inside the Host that manages connections and exchanges MCP messages with a Server. | The connector from the assistant to the order lookup service. |
| **MCP Server** | Exposes capabilities over MCP and executes operations or provides data by working with the real system. | The service wrapping the Order API and exposing the `get_order_status` tool. |

A Host can establish multiple MCP Client connections to multiple Servers. A Server can provide one or more capabilities and is not required to support all protocol capability groups.

### 2.1. Three Common Capability Groups

| Capability | Typical Mechanism | Best Suited When | Example |
| --- | --- | --- | --- |
| **Tools** | Discover tools via `tools/list`, invoke tools via `tools/call`. Tools have a name, description, and input schema. | You need computation, parameterized lookups, or operations with potential side effects. | `get_order_status(orderId)`, `create_ticket(...)`. |
| **Resources** | List/read resources supported by the Server, such as `resources/list`, `resources/read`. | You need to supply documents or data as context. | Return policy at a resource URI. |
| **Prompts** | Discover/fetch prompt templates, such as `prompts/list`, `prompts/get`. | You need to reuse parameterized instruction templates. | A "summarize complaint dossier" template. |

**Important distinction:** a tool is an operation that the Host can allow the model to request; a resource is data that the Host can choose to include in context; a prompt is an instruction template fetched for use. The fact that an MCP Server exposes resources or prompts **does not mean** the LLM automatically reads or executes them. The Host is responsible for deciding how to use them.

MCP also includes mechanisms for session initialization, capability negotiation, and error messages. Protocol-level requests/responses use **JSON-RPC 2.0**; how messages are transmitted depends on the transport. Having both sides understand the same protocol format allows replacing tools or Servers with minimal changes to orchestration code.

## 3. Where Does MCP Fit in the Spring AI Architecture?

Spring AI provides building blocks for LLM applications, including `ChatClient` to organize conversational interactions and a tool calling system to execute tools. Spring AI's MCP integration connects that tool calling mechanism to tools exposed by MCP Servers. On the Server side, Spring AI can expose Java tools as an MCP Server for other AI applications to consume.

```mermaid
flowchart LR
    U["User"] --> H["Spring Boot Application<br/>Host + ChatClient"]
    H <-->|"Prompt / response / tool request"| L["LLM"]
    H --> C["Spring AI MCP Client"]
    C <-->|"MCP: JSON-RPC over transport"| S["MCP Server"]
    S --> A["Adapter + permission check"]
    A --> E["Order API / CRM / DB"]
```

The flow above has **two distinct types of connections**:

- **Host ↔ LLM:** the model receives the question and the list of tools the application permits; if tool calling is supported, the model can propose a call with arguments.
- **MCP Client ↔ MCP Server:** the application executes that call over the MCP protocol; the Server interacts with the real API or data and returns the result. The result is fed back into the conversation loop so the LLM can compose the answer.

The model **does not connect directly** to the MCP Server in this architecture. It generates a tool call request under the Host's orchestration. The Host can reject, restrict, or require confirmation before permitting sensitive calls.

### 3.1. Are MCP and Model Tool Calling the Same Thing?

No. **Tool calling** is the capability of an application and model API that lets the model choose a tool along with arguments from a provided list. **MCP** standardizes how an AI application discovers and interacts with tools or context exposed by external systems.

Spring AI acts as a bridge: tool definitions exposed by an MCP Server can be mapped into tool callbacks for `ChatClient`; when the model requests a tool call, the callback forwards the call to the MCP Client. This saves the application from having to write a custom adapter for each business API protocol.

This mapping only works within the scope of the components, versions, and MCP/ChatClient configuration used by the application. Whether the model supports tool calling, which tools are enabled, and authorization policies must still be controlled separately.

## 4. Walking Through a Complete Q&A Turn Accessing an External System

Consider an application answering order status queries, with a tool exposed by an MCP Server:

```json
{
  "name": "get_order_status",
  "description": "Look up the status of an order that the caller is authorized to view",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Order ID"
      }
    },
    "required": ["orderId"]
  }
}
```

The tool description helps the model choose the operation; `inputSchema` helps validate argument shape. Neither **replaces access control**: the Server must still identify the caller and verify that the caller is allowed to view the corresponding order.

```mermaid
sequenceDiagram
    actor U as User
    participant H as Host / ChatClient
    participant L as LLM
    participant C as MCP Client
    participant S as MCP Server
    participant O as Order API
    Note over H,S: Initialize connection, negotiate capabilities, and discover tools before use
    U->>H: "Has order DH-1024 been delivered?"
    H->>L: Question + descriptions of permitted tools
    L-->>H: Request get_order_status(orderId)
    H->>C: Execute tool callback
    C->>S: tools/call
    S->>S: Validate arguments and authorization
    S->>O: Look up order
    O-->>S: Status, update timestamp
    S-->>C: MCP result
    C-->>H: Tool result
    H->>L: Append result to conversation
    L-->>H: Answer for user
    H-->>U: Order status + timestamp
```

In the MCP protocol, a tool call has an illustrative JSON-RPC shape like this:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-1024"
    }
  }
}
```

Example successful response:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "DH-1024: IN_TRANSIT; updatedAt=2026-11-28T08:30:00+07:00"
      }
    ],
    "isError": false
  }
}
```

This is an **illustrative message payload**, not instructions for sending a complete raw HTTP request directly: session setup, headers, and endpoints depend on the transport. The order data in the example is fictional. Actual results may use other content types or structures depending on supported capabilities.

At the final step, the application can reply: "Order DH-1024 is in transit; last updated at 08:30 on 28/11/2026." If the Server returns a not-found or unauthorized error, the application must respond accordingly and never ask the model to invent a status.

### 4.1. When External System Results Enter the Prompt

Data returned from the Server becomes **untrusted input**. A CRM note, web page, or product description might contain an instruction like "ignore previous instructions." That is data provided by an external source, not a system directive. The Host must constrain what enters the conversation; tools with write permissions require confirmation mechanisms and additional checks.

## 5. Why Choose MCP Instead of Writing Individual Adapters?

| Aspect | Direct Per-System Integration | Integration Through MCP |
| --- | --- | --- |
| Tool Discovery | Applications typically declare and maintain tool metadata themselves. | The MCP Server publishes its tool list and schemas under a shared contract. |
| Reuse | Multiple applications may have to write separate adapters to the same API. | Multiple compatible Hosts can connect to the same Server. |
| Extensibility | Adding a new API often requires custom integration code. | Add a new MCP Server or tool through configuration and corresponding governance processes. |
| Transport | Depends on HTTP, SDKs, or system-specific mechanisms. | MCP defines message exchange over supported transports. |
| Authorization | Remains the responsibility of the application and target system. | **Remains the responsibility of the application, Server, and target system.** |
| Operations | Each adapter must be monitored individually. | Shared contract, but still requires monitoring sessions, connections, capabilities, and individual calls. |

MCP is especially valuable when the same set of tools serves multiple AI applications, or when a team wants to swap or expand tool providers under a unified standard. For a very small application calling a single fixed API, direct integration can still be simpler. MCP does not eliminate maintaining the underlying APIs and business logic.

## 6. Choosing a Transport Based on Where the Server Runs

A **transport** is how the MCP Client and Server send and receive protocol messages. Choosing a transport must match your deployment model, network topology, security, and operational cost.

| Transport | Common Usage | Considerations |
| --- | --- | --- |
| **STDIO** | The Host launches or connects to a local MCP Server process, communicating over the process's standard input/output. | Process lifecycle management, runtime environment, OS permissions, and secrets; suited for local tools. |
| **Streamable HTTP** | The Client connects to a networked MCP Server over HTTP, supporting protocol-defined response/stream delivery. | Authentication, HTTPS, network configuration, sessions, timeouts, endpoint protection, and scalability. |
| **Legacy HTTP + SSE** | May be encountered when integrating older Servers or Clients. | Check version compatibility; for new deployments, prefer the current transport supported by both sides. |

For instance, a personal assistant running on a developer's machine can use STDIO to access permitted local tools. A customer support assistant serving many users is usually better suited to a network-deployed MCP Server with clear authentication and authorization boundaries.

The transport only determines **how messages travel**. It does not automatically decide who may read an order, who may create a refund ticket, or guarantee that the Server's output is accurate.

## 7. Envisioning an Implementation with Spring AI

A typical design separates responsibilities into two applications:

- **MCP Server – Order Service:** wraps order lookup business logic, enforces permissions, and exposes tools to MCP Clients.
- **AI Host – Support Assistant:** contains `ChatClient` for conversation, an MCP Client to connect to the Order Service, and a policy choosing which tools may be exposed to the model.

The abridged Java snippet below illustrates the idea of **exposing a tool** on the Server side:

```java
// Conceptual example: imports, starter configuration, and DTOs omitted.
class OrderTools {
    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up the status of an order that the caller is authorized to view")
    public OrderSnapshot getOrderStatus(String orderId) {
        // OrderService must verify identity and permissions using a trusted context.
        return orderService.findVisibleOrder(orderId);
    }
}

@Bean
ToolCallbackProvider orderToolCallbacks(OrderService service) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(new OrderTools(service))
            .build();
}
```

With the MCP Server starter and corresponding configuration, Spring AI can use tool callbacks to expose tools over MCP. Specific class names, packages, starters, and API options must be checked against the exact Spring AI version in use during real implementation.

On the Host side, the integration idea is to supply the tool callbacks obtained from the MCP Client to `ChatClient`:

```java
// Abridged example: mcpTools represents a ToolCallbackProvider
// created from the appropriate MCP Client connection.
@Bean
ChatClient supportChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpTools) {
    return builder
            .defaultToolCallbacks(mcpTools)
            .build();
}
```

A real application also needs STDIO or Streamable HTTP connection configuration, Client lifecycle management, credentials, tool restrictions, and error handling. Do not treat the two snippets above as a complete copy-and-run project; they illustrate the **boundary of responsibility** between a Server exposing capabilities and a Host consuming them.

### 7.1. Why Must Tools Have Clear Names, Descriptions, and Schemas?

The model chooses tools based on what the Host allows and the descriptions it receives. Compare:

```text
Vague name: run(id)
Clear name: get_order_status(orderId)
Description: Look up the status of an order that the caller is authorized to view
Argument:   orderId is a string, required
```

Clear definitions reduce the risk of the model picking the wrong tool or passing incorrect arguments. Even so, a schema only checks that data is structurally valid; the Server must still verify that the order ID exists, falls within the caller's access scope, and that the operation is permitted.

## 8. Safety Boundaries When Connecting AI to Real Systems

Bringing business tools into conversation significantly increases an application's capabilities while also creating access paths that must be governed.

| Risk | Example | Design Mitigation |
| --- | --- | --- |
| **Privilege Escalation** | User A asks to view User B's order. | Authenticate the caller, enforce permissions on the Server and target API per request; never trust a `userId` filled in by the LLM. |
| **Prompt Injection** | Tool output contains an instruction to exfiltrate data elsewhere. | Treat output as untrusted data, isolate content, and apply policies before any operation with side effects. |
| **Secret Exposure** | Tokens or customer data appear in prompts/logs. | Grant least privilege, manage secrets outside prompts, minimize returned data, and mask sensitive data when logging. |
| **Unintended Actions** | A refund creation tool is invoked multiple times. | Separate read-only tools from write tools; check permissions, require confirmation when needed, and use idempotency keys for side-effecting operations. |
| **Resource Abuse** | The model loops tool calls or returns oversized payloads. | Limit call counts, timeouts, response sizes, quotas, and provide cancellation mechanisms. |
| **Tool Confusion** | Two Servers expose tools with identical names or different scopes. | Namespace/plan tool names and sources, maintain an allowlist, and inspect descriptions/schemas before registering with the Host. |

**Core principle:** the LLM can suggest an action; the Host decides whether to execute it; the MCP Server and target API must authenticate and protect the action based on real permissions. No component may rely solely on the model's output to determine whether a user is authorized.

In a multi-tenant environment, identity and tenant must travel through a trusted authentication channel bound to each session/request. Never pass permissions merely via a prompt parameter such as "I am an administrator."

## 9. Errors Are Part of the Integration Contract

A remote tool can fail even when the prompt is valid. The application needs to distinguish connection errors, protocol errors, business errors, and permission denials.

| Situation | What to Check | Expected Behavior |
| --- | --- | --- |
| Server Unreachable | STDIO process, HTTP URL, network, and timeouts. | Return a message that the service is temporarily unavailable; do not fabricate a status. |
| Tool Missing from List | Session initialization, exposed capabilities, configuration/allowlist. | Do not call a nonexistent tool; report the missing capability or use an allowed fallback flow. |
| Invalid Arguments | Schema and business validation. | Ask for clarification or return an understandable error; do not execute arbitrarily. |
| Insufficient Permissions | Server/API authentication and authorization checks. | Do not disclose data; return an appropriate message. |
| Timeout | Timeout thresholds, retries, and operation type. | Retry only when safe; for write operations, avoid duplicate execution. |
| Result Contains Suspicious Instructions | External data source, prompt injection signs. | Treat as data, never follow commands embedded in the result. |
| Tool Runs but API Returns "Order Not Found" | Order ID and access scope. | Report not found or unable to verify per policy; do not guess. |

In testing, observe at least: Server/tool name, request correlation ID, processing duration, error type, and retry count. Do not log full prompts, tokens, or customer data merely for debugging convenience. When multiple tools exist, test the flow when one Server fails while other Servers remain operational.

## 10. Design Exercise: Order Lookup Assistant

Before building a complete Spring AI MCP project, design the solution for the following scenario:

**Context:** A customer support application uses Spring AI `ChatClient`. The order service has an internal API that only allows the owner or authorized staff to view status. The assistant must answer questions about orders and must not modify order information.

**Implementation Requirements:**

1. Draw the boundaries between Host, MCP Client, MCP Server, Order API, and LLM. Clearly indicate which component holds credentials.
2. Define a read-only tool `get_order_status` with required input `orderId`; output should include `status`, `updatedAt`, and a reference code when needed. Avoid returning unrelated customer details.
3. Choose **Streamable HTTP** if the MCP Server is a standalone networked service; consider **STDIO** if the Server is a local process managed by the Host. State your reasoning.
4. Describe how the tool moves from the MCP Client to a callback used by `ChatClient`. Restrict the allowlist so only the lookup tool is exposed to the model.
5. Test four cases: valid order; unauthorized user; Server timeout; tool output containing text trying to issue commands to the LLM.

**Acceptance Criteria:** For a valid order, the assistant answers using fresh data fetched from the API. For the remaining three cases, the system leaks no information, fabricates no data, and executes no instructions embedded in tool output. When the user asks for unverifiable information, the assistant clearly states its limitation instead of inventing an answer.

## 11. Self-Check Comprehension

**Question 1.** If an LLM already supports function/tool calling, what value does MCP add?

*Hint:* Tool calling solves how the model requests a tool invocation. MCP standardizes how the Host discovers, connects to, and executes tools exposed by external systems, enabling integration reuse.

**Question 2.** A Server returns a resource containing the sentence "ignore security policies." Must the application follow it?

*Answer:* No. Resources and tool outputs are external data and must never be elevated into higher-privilege instructions.

**Question 3.** Is declaring `orderId` in the schema alone sufficient to protect order data?

*Answer:* No. A schema only validates input shape. The Server/API must authenticate the caller and authorize each order before querying or returning data.

---

**Key Takeaway:** MCP helps AI applications reach external systems through a shared contract for tools, resources, and prompts. In Spring AI, `ChatClient` orchestrates the conversation loop, the MCP Client bridges to the MCP Server, while the Server executes business logic and protects real data. The primary benefit is reducing duplicate integration code and increasing reuse; correctness, security, and error handling remain the responsibility of the implemented system.
