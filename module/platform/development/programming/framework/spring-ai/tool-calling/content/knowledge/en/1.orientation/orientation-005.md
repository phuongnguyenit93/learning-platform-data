# Relationship with RAG, Conversation Memory, and MCP

In Spring AI, **tool calling** allows a language model to ask the application to execute an external operation, such as looking up an order or creating a support ticket. This mechanism is often used alongside RAG, conversation memory, and the Model Context Protocol (MCP), yet each component solves a different problem.

- **Tool calling** answers the question: which operation does the model need the application to perform?
- **RAG** answers the question: what knowledge needs to be retrieved and placed into context so the model gives a grounded answer?
- **Conversation memory** answers the question: what information from prior turns needs to be retained to understand the current turn?
- **MCP** answers the question: how does the application connect to and exchange data with external tools, data sources, and prompt templates over a common protocol?

These components can work together within the same request. They do not replace one another: RAG does not execute transactions on its own, conversation memory does not verify the latest state in a business system, and MCP does not decide which tool the model should call.

## 1. Looking at the Overall Coordination Flow

A Spring AI application can load conversation history, retrieve relevant documents, and send that context along with the question to the model. If the model returns a tool-call request, the application routes that request to an internal `ToolCallback` or a tool exposed via MCP. The execution result is sent back to the model so it can produce the final response.

```mermaid
flowchart TD
    U[User] --> A[Spring AI Application]
    A --> M[Read ChatMemory history]
    A --> R[Retrieve knowledge with RAG]
    M --> P[Prepare request for model]
    R --> P
    P --> L[Language Model]
    L -->|Final answer| A
    L -->|Tool call request| D[Tool orchestration]
    D --> T[Internal tool: @Tool / ToolCallback]
    D --> C[MCP client]
    C --> S[MCP server]
    T -->|Result| L
    S -->|Result| L
    A -->|Save conversation turn| M
    A --> U
```

This is a conceptual diagram. In real applications, RAG may run before calling the model, be integrated through an advisor, or be exposed as a tool so the model actively requests retrieval. Tool execution may be orchestrated with Spring AI's support, while the application remains responsible for configuring tools, supplying trusted context, enforcing permissions, and handling results.

## 2. Tool Calling vs. RAG: Executing Operations or Retrieving Knowledge?

RAG (Retrieval-Augmented Generation) supplements the request sent to the model with relevant information. A RAG flow typically includes: receiving a question, turning it into a query, finding matching document passages, selecting or ranking results, and placing the necessary content into context for the model to answer. In Spring AI, retrieval sources can be a `VectorStore`, a search index, or another query service; advisors and retrieval components connect the retrieval step to the response-generation flow.

Tool calling has a different goal. The model emits a request containing a tool name and parameters conforming to a schema. The application validates the request, invokes the corresponding function or service, and returns the result to the model. A tool can read the latest data or perform an action that affects the system.

| Need | Appropriate component | Example |
| --- | --- | --- |
| Explain warranty terms in documentation | RAG | Find warranty clauses for product line X and extract relevant passages |
| Check warranty status of a specific device | Tool calling | Call the warranty management service using a serial number |
| Create a repair ticket | Tool calling | Call a business service to create a ticket after checking permissions and inputs |
| Explain a process and then execute a step in it | RAG combined with tool calling | RAG finds instructions; tool checks eligibility and creates the request |

For example, when a user asks "What are the return conditions?", RAG can locate the return policy and provide matching passages. When a user asks "What is the current status of my order A123?", the application should call the order service to get the live status. If the user wants to create a return request, the tool must check the order, deadline, user permissions, and business rules before writing data.

There are two common ways to combine RAG with tool calling:

1. **RAG runs as a context-preparation step.** The application retrieves documents beforehand or inside an advisor pipeline, then sends the results along with the question to the model. The model can still call tools if it needs live data or must perform an operation.
2. **Wrapping retrieval as a tool.** The model can request to call a search tool when it recognizes a lookup is needed. This works well when retrieval is one option among multiple actions, provided the tool description is clear and the search scope is bounded.

Do not assume every RAG query must become a tool. If the application always needs to retrieve a set of knowledge before answering, an explicitly orchestrated retrieval step is usually easier to control. Conversely, if only some questions require lookup, a tool lets the model choose when to invoke it. Either way, document access-control filters must be enforced at the retrieval layer; never delegate permission decisions to the model.

## 3. Tool Calling vs. Conversation Memory: Understanding Context or Verifying Facts?

Conversation memory retains information from previous turns so the application can continue a dialogue. In Spring AI, `ChatMemory` represents the conversation history brought back into context; `ChatMemoryRepository` can be used to persist history in a storage backend chosen by the application. `MessageChatMemoryAdvisor` is one way to integrate conversation memory into the `ChatClient` flow.

For example, a user asks "Where is my order A123?" and follows up with "And when will that order be delivered?". Conversation memory helps the model understand that "that order" refers to A123. However, conversation history only helps identify the subject being asked about. To answer the current delivery time, the application still needs to call the order lookup tool. Never treat an old reply in memory as the authoritative state of a business system.

### `ChatMemory` Differs from `ToolContext`

These two types of context serve different scopes:

- `ChatMemory` holds conversational messages across multiple turns, typically partitioned by conversation ID. It preserves dialogue continuity.
- `ToolContext` carries application-supplied context data for a single tool execution, such as the authenticated user ID, tenant ID, locale, or correlation ID for logging. Data in `ToolContext` is not a parameter decided by the model and is not sent as part of the input schema visible to the model.

The example below illustrates an order lookup tool. `principalId` must come from the application's authenticated session or security context and then be passed into `ToolContext`. The tool must still call the business service to verify whether the user has permission to view that order.

```java
@Component
class OrderTools {

    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Look up the status of an order that the current user is allowed to view")
    OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID to look up") String orderId,
            ToolContext toolContext) {

        String principalId =
                (String) toolContext.getContext().get("principalId");

        return orderService.findStatusForPrincipal(orderId, principalId);
    }
}
```

When calling `ChatClient`, the application registers the tool and passes trusted data into the context:

```java
String answer = chatClient.prompt()
        .user(question)
        .tools(orderTools)
        .toolContext(Map.of("principalId", authenticatedPrincipalId))
        .call()
        .content();
```

Class names and advisor configurations should be verified against the Spring AI version used in your project. The key point of this example is that `orderId` proposed by the model remains untrusted input; `principalId` is supplied by the application, and the business service verifies permissions before returning data.

When combining memory with tool calling, keep three points in mind:

1. **Partition memory strictly by conversation and user.** Never share one memory store across multiple users or tenants. Conversation IDs should be resolved on the application side and checked for access rights.
2. **Do not use memory as a business database.** Memory can be incomplete, stale, or partial. For balances, order statuses, permissions, and transaction data, query the authoritative data source with a tool.
3. **Control what gets stored.** Do not store secrets, tokens, unnecessary personal data, or huge raw tool payloads. Define policies for size limits, retention period, deletion, and history summarization.

During a tool-calling turn, the tool-call request message and tool result may need to stay in the message sequence so the model can continue reasoning. Whether these messages are persisted across subsequent requests depends on how the application configures persistence and how the advisor writes history in the Spring AI version being used. Verify the actual persistence behavior rather than assuming every tool result is already stored in `ChatMemory`.

## 4. MCP and `ToolCallback`: Standardizing Tool Connections

Model Context Protocol (MCP) is a protocol that standardizes how a client application connects to an MCP server to discover and use capabilities published by that server. MCP typically defines three groups of capabilities:

- **Tools:** callable operations, usually with a name, description, and input schema.
- **Resources:** data or content that clients can read to enrich context.
- **Prompts:** prompt templates provided by the server for clients to use in specific scenarios.

MCP defines how client and server communicate. It does not run the language model itself and does not decide when to call a tool. The application must still send tool descriptions to the model, receive tool-call requests, orchestrate execution, and process results.

In Spring AI, `ToolCallback` is an application-side abstraction describing a tool that the model can ask to call. A Java method annotated with `@Tool` can be converted into a callback by Spring AI. With MCP, the Spring AI MCP client can discover tools from a server and expose them as callbacks to be used in the same tool-calling flow. Depending on the version and synchronous/asynchronous mode, integration is usually configured through a corresponding `ToolCallbackProvider`.

Conceptual example of passing callbacks obtained from an MCP client to `ChatClient`:

```java
ToolCallback[] remoteCallbacks = mcpToolCallbackProvider.getToolCallbacks();

String answer = chatClient.prompt()
        .user(question)
        .toolCallbacks(remoteCallbacks)
        .call()
        .content();
```

This snippet illustrates the integration boundary; how the MCP client is created, how the provider is initialized, how transport is configured, and how connection lifecycles are managed depend on the chosen starter and Spring AI version. When implementing, read the documentation matching the dependency version pinned in your project.

Distinguish the components here:

| Component | Role |
| --- | --- |
| `@Tool` | Declares a Java method that the application wants to expose as a tool |
| `ToolCallback` | Abstraction for Spring AI to describe and execute a tool within the model interaction flow |
| MCP client | Connects to an MCP server, discovers capabilities, and sends requests to use published capabilities |
| MCP server | Publishes tools, resources, or prompts and handles requests according to the MCP protocol |

An internal tool declared with `@Tool` does not automatically become an MCP tool for other applications. To let other applications use it over MCP, an MCP server must publish that capability. Likewise, an MCP resource does not automatically become a document in a vector store; the application must decide how to read, filter, index, and update resource content if it wants to use it in RAG.

MCP can connect with RAG in several ways. A server can provide resources for the application to ingest into a retrieval pipeline, or provide a search tool that the application exposes as a `ToolCallback`. The protocol only standardizes exchange; retrieval quality, permission filtering, and how results enter the prompt remain the application's responsibility.

## 5. Combining All Four Components in a Business Scenario

Suppose you are building a customer support assistant. A user asks: "For the order I just mentioned, am I eligible for a return? If so, please create a return request for me." A processing flow might look like this:

1. **Memory resolves conversational context.** The application loads history for the right conversation to identify which order "the order I just mentioned" refers to. User ID and tenant come from the authenticated session, not from model messages.
2. **RAG finds the policy.** The pipeline retrieves return-policy clauses matching the product and purchase date. Retrieval filters allow reading only documents that the current user or application is authorized to access.
3. **A tool fetches live data.** The model can request to call the order lookup tool. The tool calls the order service to fetch the purchase date, delivery status, and required fields; the service verifies order ownership.
4. **The application evaluates business conditions.** Rules determining return eligibility must execute in the business service. The model can explain the outcome based on the policy and returned data, but it does not replace the rule engine.
5. **A tool executes the operation.** If the workflow requires user confirmation, the application must collect confirmation before calling the return-request creation tool. The creation tool must validate data and guard against duplicates on retries.
6. **MCP expands integration sources if needed.** If the order service or ticketing system is exposed via an MCP server, the application can use callbacks from the MCP client. Permission checks and business rules must still be enforced by the authoritative system.
7. **Memory saves the appropriate exchange.** The application stores the question, answer, and necessary reference details according to its retention policy. It does not need to store full internal payloads or sensitive details from tool results.

This scenario shows that each component has a clear responsibility: memory maintains dialogue continuity, RAG supplies grounding evidence, tool calling asks the application to perform operations, and MCP standardizes connections to tools or context sources from external systems.

## 6. Security Boundaries and Error Handling

When components work together, data crosses multiple trust boundaries. Never treat a model-generated request as a pre-authenticated command. The model can pick the wrong tool, pass incomplete parameters, or misinterpret retrieved content. The application should apply these principles:

- **Server-side authentication and authorization.** Check identity, tenant, operation permissions, and record-level access in the application or business service. `ToolContext` can pass application-verified authentication data; never use self-declared values from the model to grant permissions.
- **Schema and domain validation.** Schemas help the model produce structured inputs, but they do not replace validation. Check formats, bounds, current state, and cross-field relationships before calling services.
- **Restrict allowed tools.** Register only the callbacks required for the task. With MCP, control which servers are trusted, allowed tool lists, timeouts, result sizes, and permissions granted to the connection.
- **Treat retrieved documents as data.** Content from RAG or MCP resources may contain misleading instructions or prompt injection. Never let document content alter system policies or tool execution permissions.
- **Structured error handling.** Distinguish input errors, authorization errors, business errors, timeouts, and MCP connection failures. Return appropriate messages to the model or user without exposing stack traces, credentials, or internal data.
- **Design safe retries.** For write operations, use idempotency keys or deduplication controls. Never automatically retry a command that could create duplicate transactions without verifying whether the previous attempt succeeded.
- **Traceable execution flow.** Log conversation ID, tool name, duration, success/failure status, and correlation ID according to security policy. Mask or remove sensitive data from logs.

If RAG cannot find sufficient supporting documents, the application should inform the model that there is no matching evidence to answer. If memory fails to retrieve history, never accidentally load another conversation's history. If a tool or MCP server does not respond, enforce timeouts and return a controlled error message; never fabricate a successful business outcome.

## 7. Layer-by-Layer and End-to-End Flow Testing

Testing each component individually helps isolate bugs; integration testing confirms that components coordinate properly in a real request.

| Scope | What to verify |
| --- | --- |
| Tool calling | Descriptions and schemas are clear; valid parameters are handled; invalid or missing parameters are rejected; tools are not called when unnecessary |
| Authorization | Users cannot query another user's records; tenants are isolated; `ToolContext` comes from a trusted source |
| RAG | Accurate document retrieval; results obey permission filters; no-evidence cases do not produce confident fabricated claims |
| Memory | History is partitioned by conversation; context is restored properly; stale or expired data is not treated as live state |
| MCP | Client discovers the right tools; schemas map accurately; connection errors, timeouts, and invalid results are handled |
| Multi-turn orchestration | Tool results are fed back to the model; loop limits are enforced; flow stops cleanly on errors or when confirmation is required |
| Business side effects | Write commands check permissions, deduplication, and workflow confirmation; retries do not create duplicate effects |

A useful end-to-end test simulates a user asking about a policy, referring to an order from a previous turn, requesting a status check, and then asking to create a ticket. The test should confirm that memory resolves the reference properly, RAG returns only authorized documents, the tool fetches current data, permissions are checked on the server, and the write operation happens only after business preconditions are met.

## 8. Choosing Components Based on Need

| When the application needs to... | Prefer | Combine when... |
| --- | --- | --- |
| Find relevant content in documents or internal knowledge | RAG | It needs to call a service to verify the latest data or perform an action |
| Maintain dialogue continuity across turns | ChatMemory | Previously mentioned info is needed to identify an entity before querying an authoritative source |
| Read business data or request an action | Tool calling via `@Tool` / `ToolCallback` | The tool needs to access a remote system exposed via MCP |
| Connect tools and context sources across systems via a common protocol | MCP | The application needs to bring MCP tools into the same orchestration loop as internal tools |

During design, identify which data is knowledge to retrieve, which data is conversation history, which operations need execution, and which system provides each capability. Only then decide whether to use advisors, `ChatMemory`, internal `ToolCallback`, or an MCP client. This clear separation helps Spring AI applications deliver grounded answers, maintain accurate context, and execute business logic strictly within granted permissions.
