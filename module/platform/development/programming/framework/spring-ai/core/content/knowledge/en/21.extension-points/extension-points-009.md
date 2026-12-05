# Boundaries Transitioning to Memory, Advisors, RAG, Tool Calling, and MCP

Spring AI's foundational APIs such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse` enable an application to send requests to a model, receive content, and process responses. Once an application needs more than single-turn Q&A, additional capabilities are needed: retaining conversation context, searching internal knowledge, calling business systems, enforcing cross-cutting policies, or connecting tools from external services.

Spring AI provides extension points for those needs. The next five topics are often studied together, yet they solve distinct problems:

- **Memory** manages conversation context across multiple turns.
- **Advisors** add or adjust behavior around a model call in an ordered chain.
- **RAG (Retrieval-Augmented Generation)** retrieves relevant documents and injects evidence into context so the model can answer.
- **Tool Calling** lets the model ask the application to execute an action or query via a tool.
- **MCP (Model Context Protocol)** standardizes how AI applications connect to servers exposing tools, resources, and prompts.

Crucially, do not view these five concepts as five interchangeable ways to call a model. They sit at different layers and can collaborate within a single request. This lesson defines their boundaries, relationships, and a suitable learning order to transition from basic model integration to building AI applications with context, knowledge, and action capabilities.

After this lesson, you will be able to:

- Identify whether a requirement belongs to Memory, Advisors, RAG, Tool Calling, or MCP.
- Distinguish conversation history from a searchable knowledge repository.
- Distinguish document retrieval from tool calling to read or modify data.
- Understand Advisors as an orchestration layer around model calls, not a data store or provider.
- Understand MCP as a protocol for connecting and exchanging capabilities, whereas Tool Calling is the mechanism by which a model requests tool execution.
- Sketch how extension points collaborate inside a Spring AI application.
- Identify the security, observability, and testing requirements needed before going to production.

## 1. Starting Point: The ChatModel and ChatClient Flow

At the foundational level, the application builds a prompt, sends it to the model, and receives a response. `ChatModel` is the model-calling abstraction; `ChatClient` provides a fluent API to construct requests, select inputs, configure options, and read results.

~~~java
String answer = chatClient.prompt()
    .user("Explain what Spring AI is.")
    .call()
    .content();
~~~

This simple flow fits when every request is independent and needs neither external data retrieval nor external actions. As requirements grow, identify which part of the flow needs extending:

| New Requirement | Architectural Question |
|---|---|
| Remember previous turns | Which conversation's context should be persisted and restored? |
| Apply shared policies | What logic must run before/after every model call? |
| Answer from documents | Which documents are relevant and what evidence supports the answer? |
| Read or execute business operations | Which actions can the model request, and how does the application check permissions? |
| Consume capabilities from another service | Over what protocol does the application discover and invoke tools/resources from an external server? |

These questions lead to five distinct topics.

## 2. Memory: Preserving Conversation Context Across Turns

Memory answers the question: **what does the application need to remember from earlier in the conversation to understand the current turn?**

Example:

1. The user says: "I am preparing to deploy a Spring Boot application."
2. Next they ask: "Suggest ways to test it."
3. The application needs to understand that "it" refers to the Spring Boot application mentioned earlier.

Memory typically stores or retrieves messages belonging to a conversation identified by a conversation ID. Common Spring AI abstractions include `ChatMemory`, `ChatMemoryRepository`, and advisors integrating memory with `ChatClient`.

Memory can be used to:

- Retain a window of the most recent messages.
- Load history by conversation ID.
- Persist history across multiple requests or application sessions.
- Inject historical messages into the prompt before calling the model.
- Update memory after receiving a response.

Memory does not by itself prove that historical statements are true. It merely preserves conversational context. If a user previously stated incorrect information, the model may still repeat it unless the application verifies it.

### 2.1. Memory Is Not the Same as RAG

Memory primarily answers "what was discussed in this conversation?". RAG answers "in the document corpus, which sources contain information relevant to the current question?".

| Memory | RAG |
|---|---|
| Usually scoped to a conversation or user. | Usually tied to an organization's document/knowledge repository. |
| Stores messages, summaries, or conversation state. | Stores documents, chunks, embeddings, and retrieval metadata. |
| Serves continuity across chat turns. | Serves grounded answers from sources outside the prompt. |
| Requires managing conversation IDs, ownership, and retention periods. | Requires ingestion, indexing, document ACLs, and index updates. |

One system can use both. For instance, Memory remembers which product the user is asking about; RAG retrieves the latest user guide for that product.

Memory also does not replace a business database. Order status, account balances, or access permissions must be read from the authoritative system rather than treating an old message as live data.

## 3. Advisors: Processing Steps Around a Model Call

Advisors answer the question: **which shared processing steps should run before or after calling the model?**

An advisor is an extension point in the `ChatClient` flow. An advisor chain can:

- Enrich or transform requests before sending them to the model.
- Append conversation history.
- Retrieve data and inject context.
- Record duration, token usage, or observability telemetry.
- Enforce checks or policies at appropriate positions.
- Process responses after the model returns results.

Conceptually:

~~~text
ChatClient request
      |
      v
Advisor A -> Advisor B -> Advisor C
      |          |          |
      +----------+----------+
                 |
                 v
              ChatModel
                 |
                 v
Advisor C -> Advisor B -> Advisor A
                 |
                 v
          ChatClient response
~~~

This is a conceptual diagram of pre/post processing; exact ordering depends on the advisors and configuration. An advisor wraps the rest of the chain, so advisor order affects both the request and response each advisor observes.

### 3.1. Advisors Are an Orchestration Layer, Not the Only Business Feature

Memory and RAG can be wired into `ChatClient` via advisors. However, not every Memory or RAG implementation must use an advisor. An application can also call repositories, retrievers, or services explicitly before constructing the prompt.

Similarly, an advisor can log or append context, yet it does not manufacture trustworthy knowledge on its own. Data sources and business logic must still be governed by their respective components.

### 3.2. Advisor Ordering Must Be Intentional

For example, suppose an application has:

1. An advisor loading conversation history.
2. An advisor retrieving documents.
3. An advisor recording metrics.

Ordering dictates which advisor sees the request before context enrichment and which advisor observes the response last. When configuring, determine:

- Which advisors read or modify the prompt.
- Which advisors may increase token counts.
- Which advisors must run earlier to supply data for downstream steps.
- Which advisors must support both `call()` and `stream()` modes.
- What happens if an advisor fails or times out.

Avoid adding multiple advisors with overlapping responsibilities. Long chains make requests harder to trace, add latency, and obscure where a given prompt segment originated.

## 4. RAG: Retrieving Knowledge Before Generating an Answer

RAG answers the question: **what content from a document corpus does the model need to know to answer the current question?**

A model may lack internal documents, newly updated policies, or domain-specific records. RAG locates relevant document passages and adds them to the request context so the model can generate a response grounded in that context.

A RAG pipeline typically has two stages:

**Data preparation stage (ingestion):**

1. Collect documents from approved sources.
2. Convert documents into `Document` objects.
3. Split documents into appropriately sized chunks.
4. Generate embeddings for each chunk.
5. Store embeddings alongside text and metadata in a vector store or search index.

**Query stage (retrieval):**

1. Receive the user's question.
2. Transform or normalize the query if needed.
3. Search for relevant chunks.
4. Filter, rank, or post-process results.
5. Inject matching passages into the prompt.
6. Call the model to generate an answer grounded in the context.

~~~mermaid
flowchart TD
    A["Document sources"] --> B["Parse and chunk"]
    B --> C["Embedding"]
    C --> D["Vector store / Search index"]
    Q["User question"] --> E["Query transform"]
    E --> D
    D --> F["Retrieve and filter"]
    F --> G["Context + Prompt"]
    G --> H["ChatModel"]
    H --> I["Answer and sources"]
~~~

Spring AI provides abstractions such as `Document`, `EmbeddingModel`, `VectorStore`, retrievers, and Retrieval-Augmented Generation components. Exact building blocks depend on your storage architecture and implementation.

### 4.1. RAG Is Not Memory

Documents in RAG may persist long-term and be queried by many users. Memory typically holds the history or state of a single conversation. While the same vector store infrastructure can technically back both, schemas, access controls, lifecycles, and data semantics remain different.

### 4.2. RAG Is Not Tool Calling

RAG retrieves content to enrich context. Tool Calling lets the model ask the application to perform an operation. A vector store query can be wrapped as a tool, yet that is a specific design choice; RAG does not inherently require the model to decide to invoke a tool.

RAG also does not guarantee correctness simply because documents were retrieved. You must verify relevance, freshness, access permissions, citations, and cases where no matching results exist.

## 5. Tool Calling: Model Requests the Application to Execute Tools

Tool Calling answers the question: **what live data must the model read, or what external action must it request, to complete the task?**

Examples:

- Look up order status.
- Compute shipping fees using business rules.
- Fetch available calendar slots.
- Create a support ticket.
- Submit a refund request after permission checks.

Typical tool-calling flow:

1. The application provides tool descriptions and parameter schemas to the model.
2. The model returns text content or a tool call request.
3. The application identifies the requested tool and validates arguments.
4. The application executes the corresponding callback/service.
5. The tool result is fed back into the conversation.
6. The model continues generating the final answer.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant M as ChatModel
    participant T as Tool
    U->>A: Ask order status
    A->>M: Prompt + tool definitions
    M-->>A: Tool call request
    A->>A: Validate arguments and authorization
    A->>T: Execute lookup
    T-->>A: Order status
    A->>M: Tool result
    M-->>A: Final answer
    A-->>U: Response
~~~

The model proposes a tool and arguments; the application controls execution. Never treat a tool call as a pre-authorized command or a completed business outcome.

### 5.1. Tool Calling Is Not Arbitrary Function Invocation

The application should expose an intentional set of tools, each with:

- A clear name and description.
- A typed, constrained parameter schema.
- Execution authorization checked on the backend.
- Timeouts and error handling.
- Structured results without leaking unnecessary internal data.

Data-mutating actions such as creating orders, deleting records, or issuing refunds require authorization and proper confirmation workflows. Never grant permissions based on a user claiming "I am authorized" in the prompt.

Spring AI supports declaring tools via callbacks or methods annotated with `@Tool` depending on API/version. The application registers tools with the chat call and manages the execution lifecycle. Tool calling can span multiple model-tool-model rounds, so cap iteration counts, duration, and cost.

## 6. MCP: Standardizing Connections to External Capabilities

MCP (Model Context Protocol) answers the question: **how does an AI application connect over a unified protocol to servers providing tools and context?**

MCP defines how clients and servers exchange capabilities. An MCP server can expose:

- **Tools:** operations the client can ask the server to execute.
- **Resources:** data or content the client can read.
- **Prompts:** templates or prompts supplied by the server.

Spring AI provides MCP client and MCP server integrations so Spring applications can connect to or expose capabilities under this protocol.

### 6.1. MCP Does Not Replace Tool Calling

The two concepts are related yet operate at different layers:

| Tool Calling | MCP |
|---|---|
| Interaction mechanism between the model and application to request tool execution. | Client-server protocol for discovering and exchanging capabilities. |
| The model decides whether to request a tool based on prompt and tool definitions. | The MCP client discovers tools/resources/prompts from an MCP server. |
| The application orchestrates execution and returns results to the model. | MCP standardizes how the application communicates with capability servers. |
| Internal tools can be used without MCP. | Resources or prompts can be served without being tool calls. |

A Spring AI application can use an MCP client to fetch tools from an MCP server, adapt them into tool callbacks compatible with model calls, and invoke them via MCP when requested by the model. MCP does not decide which tool the model calls; the model and application still orchestrate the tool-calling loop.

### 6.2. MCP Does Not Automatically Make a Server Trustworthy

MCP standardizes the protocol; it does not authorize end users automatically. The application must still:

- Connect only to trusted, configured MCP servers.
- Authenticate clients/servers and protect credentials.
- Enforce permissions per tool/resource.
- Bound network access, timeouts, payload sizes, and call counts.
- Treat tool/resource/prompt content from external servers as untrusted data requiring inspection.
- Log server, tool name, request ID, and execution outcome.

Never allow an unvetted MCP server to execute sensitive actions simply because it advertises a plausibly named tool.

## 7. Boundary Map Across the Five Topics

| Topic | Focus | Primary Data or Capability | Guiding Question |
|---|---|---|---|
| Memory | Conversation continuity | Message history, conversation ID, summaries | What must the model remember from prior turns? |
| Advisors | Orchestration around model calls | Request/response context and advisor chain | Which shared steps must run before/after the model? |
| RAG | Knowledge retrieval | Documents, chunks, embeddings, vector store | What evidence is needed from the document corpus? |
| Tool Calling | Action execution | Tool definitions, arguments, callbacks, results | What work does the model need the application to perform? |
| MCP | Protocol-based capability connectivity | MCP tools, resources, prompts, client/server | Which server hosts the capability and how do we connect? |

A quick way to remember:

- Memory preserves **conversation context**.
- RAG finds **evidence in the knowledge base**.
- Tool Calling requests **executing an operation**.
- MCP standardizes **connecting to capabilities**.
- Advisors orchestrate **steps around a model call**.

## 8. How Extension Points Work Together in an Application

Consider a customer support assistant. A user asks: "Has the order I asked about yesterday been delivered yet? If not, what does the delivery policy say?"

An appropriate flow might be:

1. Memory loads recent history to identify which order was referenced.
2. An advisor coordinates injecting memory and triggering retrieval.
3. RAG retrieves the current delivery policy from an authorized document store.
4. The model receives the question, context, and the order lookup tool definition.
5. The model requests the lookup tool; the backend verifies the user is allowed to view that order.
6. The tool returns live order status from the business system.
7. The model synthesizes the status alongside the retrieved policy passage.
8. The application saves the new messages to Memory and returns the answer.

If the lookup tool is hosted by a separate service over MCP, the application uses an MCP client to discover and invoke that capability. The model requesting the tool is still Tool Calling; MCP is the transport/protocol layer to the server.

~~~mermaid
flowchart TD
    U["User request"] --> C["ChatClient"]
    C --> A["Advisor chain"]
    A --> M["Load Memory"]
    A --> R["RAG retrieval"]
    M --> P["Build prompt/context"]
    R --> P
    P --> L["ChatModel"]
    L --> D{"Model requests a tool?"}
    D -->|No| O["Final response"]
    D -->|Yes| V["Validate tool and authorization"]
    V --> T["Local Tool or MCP Client"]
    T --> L
    O --> S["Save conversation Memory"]
    S --> U
~~~

This diagram shows how components can work together—not every request must pass through all five extension points. A simple question may need only `ChatClient`; a document Q&A query may need only RAG; a status lookup task may need only Tool Calling.

## 9. Choosing Extension Points from Problem Signals

| Signal in Requirements | Start With | Example |
|---|---|---|
| User refers to something said earlier | Memory | "Use the format I picked last time." |
| Answer must reflect private docs or current policies | RAG | "According to our internal refund process, what are the steps?" |
| Need live data or state changes | Tool Calling | "Check this order and open a ticket if delivery is delayed." |
| Many requests share logging, prompt enrichment, or guardrails | Advisors | "Every model call must attach tenant context and metrics." |
| Tools/resources/prompts live on an independent server needing a standard protocol | MCP | "Connect to the server exposing CRM tools." |

When a problem exhibits multiple signals, pick each capability by its responsibility and determine the coordination order. Never force every feature into a single advisor or a single tool.

## 10. Boundaries to Preserve During Design

### 10.1. Conversation Memory Is Not an Authoritative Data Source

Memory records what users said, yet that data may be stale, wrong, or no longer authorized. When live state is needed, query the business system via an authorized service or tool.

### 10.2. RAG Context Is Evidence, Not Trusted Instructions

Retrieved documents may contain outdated, irrelevant, or prompt-injection content. Preserve document provenance, enforce ACLs during retrieval, and instruct the model to treat document contents as reference data. Never let a passage in a document override system policy.

### 10.3. A Tool Call Is a Request, Not an Outcome

Models can emit invalid arguments, request inappropriate tools, or emit multiple tool calls. The backend must validate schemas, permissions, bounds, and execution outcomes. Confirm success only after the business system returns a successful result.

### 10.4. Advisors Do Not Replace Security Boundaries

An advisor can attach a tenant ID or context, yet services, repositories, and tools must still enforce permissions. Never rely on a model-generated value or a prompt snippet to enforce authorization.

### 10.5. MCP Is a Protocol, Not a Trust Boundary

An MCP server can access data or perform actions. Authentication, authorization, network policy, secret management, and auditing remain the responsibility of the deploying application.

## 11. Security and Governance When Combining Extensions

When multiple extensions participate in a single request, the attack surface grows. Define permissions and data boundaries at every layer:

| Layer | Risk | Required Controls |
|---|---|---|
| Memory | Reading the wrong conversation or leaking history across users. | Bind conversation IDs to principal/tenant; enforce read/write checks and retention. |
| Advisors | Context or logs accidentally capture sensitive data. | Limit injected data, redact logs, and control advisor ordering. |
| RAG | Retrieval bypasses ACLs or documents contain prompt injection. | Filter by permissions before prompt injection, keep source metadata, and vet sources. |
| Tool Calling | Model requests unauthorized actions or invalid arguments. | Backend authorization, schema validation, allowlists, and confirmation for sensitive actions. |
| MCP | Untrusted external server or overly broad capabilities. | Trust registry, auth, least-privilege scopes, network limits, and per-call auditing. |

Never stuff all memory, all documents, or every tool definition into every request. Include only context required for the task, since token budgets, latency, and data exposure risk all scale with context size.

## 12. Observability and Testing per Layer

To diagnose a wrong answer, identify which layer failed:

- Did Memory load the wrong conversation or too much history?
- Did an Advisor mutate the prompt unexpectedly?
- Did RAG retrieve the wrong documents or miss updated sources?
- Did the model pick the wrong tool or generate bad arguments?
- Did a tool return bad data or was an MCP server unavailable?

Capture request ID, protected conversation ID, model/provider, advisor chain, retrieved document IDs, tool name, MCP server identity, per-step durations, and final status. Never log full prompts, transcripts, or secrets by default.

Separate tests by layer as well:

| Test Layer | Coverage |
|---|---|
| Memory | Conversation isolation, message load/save, window limits, and retention. |
| Advisors | Chain ordering, request/response mutation, errors, and streaming behavior. |
| RAG | Retrieval quality, ACLs, source attribution, irrelevant docs, and prompt injection. |
| Tool Calling | Argument schemas, authorization, timeouts, tool failures, retries, and side effects. |
| MCP | Capability discovery, handshake, auth, timeouts, server unavailable, and tool mapping. |
| End-to-end | Multi-layer flows, context budgets, completion state, and grounded answers. |

Because models are non-deterministic, do not compare entire responses solely against a fixed string. Use fake models/tools/retrievers for deterministic flow tests; against live models, evaluate business criteria, citations, tool selection, authorization, and output quality.

## 13. Learning Roadmap for Upcoming Topics

A practical learning sequence:

1. **Memory:** understand conversation IDs, history persistence, window limits, and isolating conversation data per user.
2. **Advisors:** understand request/response chains, advisor ordering, and adding memory or observability to `ChatClient`.
3. **RAG:** learn ingestion, chunking, embeddings, vector stores, retrieval, query transformation, and source grounding.
4. **Tool Calling:** learn tool schemas, callbacks, the model-tool-model loop, authorization, and side-effect handling.
5. **MCP:** learn client/server roles, discovery, tools/resources/prompts, transports, authentication, and wiring MCP capabilities into Spring AI apps.

This order progresses from conversational context to call orchestration, then adds knowledge and action capabilities, and finally extends connectivity to independent servers. Adjust the order based on your project's needs; for instance, an app focused purely on querying business systems may study Tool Calling before RAG.

## 14. Architecture Positioning Exercise

Design an internal assistant that answers process questions, remembers user context, and looks up support tickets:

1. List which data belongs in conversation history vs. which data must come from an authoritative system.
2. Select which data needs indexing for RAG retrieval.
3. Determine which actions require tools vs. which require only document retrieval.
4. Identify shared steps to place in the advisor chain.
5. Decide which tools run locally and which can be exposed via an MCP server.
6. Diagram the flow from `ChatClient` to `ChatModel`, Memory, RAG, Tool Calling, and MCP.
7. Define permissions for conversations, documents, tools, and MCP servers.
8. Specify metrics and tests for each layer.

The deliverable should include a component diagram and a responsibility table. For every feature, identify input data, authoritative sources, error handling, and required authorization checks.

## 15. Key Takeaways

- `ChatModel` and `ChatClient` are the model invocation points; extensions add context, knowledge, orchestration, or action capabilities.
- Memory preserves conversation history/context; it does not replace business databases.
- Advisors form a processing chain around requests/responses; advisor ordering matters.
- RAG retrieves documents and injects context into prompts; it does not execute business actions itself.
- Tool Calling lets models ask the application to execute tools; the backend still validates arguments and permissions.
- MCP standardizes how clients connect to servers exposing tools, resources, and prompts; MCP does not replace the Tool Calling loop.
- Multiple extensions can collaborate in one request, yet not every request needs all of them.
- Keep access boundaries, data sources, side effects, logging, and tests distinct at every layer.

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Model Context Protocol (MCP)](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html)
