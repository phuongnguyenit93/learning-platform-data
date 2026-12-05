# Service Integration

## Boundaries of the Tool Calling Module vs. MCP and Memory Advisors

A Spring AI application can use `@Tool` to look up business data, connect to multiple MCP servers, and remember conversation history. These three capabilities often appear together in a single `ChatClient`, yet they have **distinct contracts, state, and trust boundaries**.

In the `SPRING_AI_TOOL_CALLING` module, the focus is on the model proposing tool calls; `ToolCallback` and `ToolCallingManager` executing requests; and `ToolCallingAdvisor` calling the model again with tool responses. **MCP** is a protocol providing tools/resources/prompts from external systems, while **Memory Advisors** form the layer that loads and stores conversation history. MCP does not create a tool-calling loop by itself; a Memory Advisor does not execute callbacks by itself; and a tool's existence does not automatically grant access permissions to a user.

This lesson is based on Spring AI **2.1.0**, while also highlighting key differences from legacy `ChatMemory` in 2.0.x and the execution loop inside `ChatModel` in 1.x.

### 1. Viewing the Architecture by Boundaries

```mermaid
flowchart TD
    U[Authenticated user] --> A[Application Service / Authorization]
    A --> C[ChatClient]
    C --> S[SessionTurnAdvisor - outside tool loop]
    S --> T[ToolCallingAdvisor - model/tool loop]
    T --> M[SessionMemoryAdvisor - per model round]
    M --> L[ChatModel / LLM]
    L -->|Tool-call request| T
    T --> X[ToolCallingManager]
    X --> B{ToolCallback}
    B --> O[Local @Tool / service]
    B --> P[MCP ToolCallback adapter]
    P --> Q[MCP Client / Transport]
    Q --> R[MCP Server]
    R --> D[Remote business service]
    X -->|Tool response| T
    S <--> H[SessionService / SessionRepository]
```

| Question | Tool Calling | MCP | Memory Advisors |
| --- | --- | --- | --- |
| What does it solve? | Model requests tools, app executes, model continues | Protocol for connecting to tools/resources/prompts in external systems | Loading, writing, and compacting conversation history |
| Core components | `ToolCallback`, `ToolCallingManager`, `ToolCallingAdvisor` | MCP client/server, transport, `SyncMcpToolCallbackProvider` | `SessionService`, `SessionTurnAdvisor`, `SessionMemoryAdvisor` |
| Decides permissions automatically? | No; services still enforce authorization | No; both MCP server and client must check permissions | No; app must verify session owner/tenant |
| Re-invokes the model automatically? | Yes, via `ToolCallingAdvisor` | No | Memory advisor runs during rounds created by the tool loop |
| Persists long-term history? | Only internal loop history, depending on config | Not a conversation repository | Yes, depending on repository and retention |
| Can cause side effects? | Yes, if a callback performs writes | Yes, if a remote MCP tool allows it | Stores events; does not execute business commands |

**Division of responsibility:** the model *proposes*; Spring AI *orchestrates*; local services/MCP servers *execute*; memory *records and replays*. No single component guarantees authorization, transactions, retries, idempotency, and auditing on its own.

### 2. `ToolCallback` Is the Common Contract for Local and MCP Tools

Whether a tool originates from a Java method or a remote MCP server, `ToolCallingManager` operates on the `ToolCallback` abstraction. The model receives the name, description, and JSON Schema; when it emits a tool call, the matching callback is invoked with arguments and `ToolContext`.

| Source | Integration mechanism | Where it runs |
| --- | --- | --- |
| Local method | Object with `@Tool` or `MethodToolCallback` | Inside the application |
| Local function | `FunctionToolCallback` | Inside the application |
| MCP tool | `SyncMcpToolCallbackProvider`/async provider | Over MCP client to an external server |
| Custom tool | Custom `ToolCallback` implementation | Wherever the adapter decides |

Local tool example:

```java
@Component
public class OrderTools {

    private final OrderService orders;

    public OrderTools(OrderService orders) {
        this.orders = orders;
    }

    @Tool(description = "Look up an order the current user is allowed to view")
    public OrderSummary lookupOrder(
            @ToolParam(description = "Order ID") String orderId,
            ToolContext context) {

        String tenant = requiredTrustedContext(context, "tenantId");
        String user = requiredTrustedContext(context, "userId");

        return orders.findVisibleOrder(tenant, user, orderId);
    }
}
```

`requiredTrustedContext` is an application helper that must fail closed if the scope is missing or unauthenticated. The model must never supply `tenantId` as an authorization basis. A callback can share the same schema shape as an MCP tool, whereas remote tools add network, credential, server-policy, and timeout boundaries.

### 3. MCP Is a Protocol, Not a Tool-Loop Mechanism

MCP standardizes discovering/calling tools and other capabilities such as resources, prompts, and progress notifications. When the model requests `get_shipping_status`, execution flows through:

1. `ToolCallingAdvisor` receives a model response containing a tool call.
2. `ToolCallingManager` looks up the callback by name attached to the request.
3. The MCP adapter translates arguments into an MCP call.
4. The MCP client sends the request over STDIO, SSE, or Streamable HTTP.
5. The MCP server checks permissions and calls its service/datasource.
6. The adapter returns the result or error to the manager.
7. The advisor appends the tool response to history and calls the model again.

```mermaid
sequenceDiagram
    participant L as LLM
    participant A as ToolCallingAdvisor
    participant M as ToolCallingManager
    participant C as MCP Callback/Client
    participant S as MCP Server
    L-->>A: Tool call get_shipping_status
    A->>M: executeToolCalls
    M->>C: call(args, ToolContext)
    C->>S: MCP tools/call
    S-->>C: tool result
    C-->>M: callback result
    M-->>A: ToolResponse + history
    A->>L: History with tool response
    L-->>A: Final assistant response
```

An MCP server **is not inherently aware of Spring AI's session history** and does not replace `ToolCallingAdvisor` in deciding how many times the model is called. Nor does an MCP resource automatically become `ChatMemory`. Using resources as prompt context requires separate loading, selection, and permission verification steps.

### 4. Consuming MCP Tools via the Spring AI Client Starter

The Spring AI MCP Client Starter can connect to multiple servers and create `SyncMcpToolCallbackProvider` or `AsyncMcpToolCallbackProvider`. Example:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 20s
        streamable-http:
          connections:
            shipping:
              url: https://shipping-mcp.example.internal
              endpoint: /mcp
```

Addresses are illustrative only. Production deployments require TLS, authentication, server allowlists, connection timeouts, retry budgets, and narrow permissions. Spring AI also provides `spring-ai-starter-mcp-client-webflux` for WebFlux transport; keep client configuration consistent on either `SYNC` or `ASYNC`.

**Common misconception:** the MCP starter creates the provider bean, but **does not automatically register MCP callbacks on every `ChatClient`**. Spring AI intentionally avoids eagerly listing all remote tools at startup. The application must pass the provider via `.tools(mcpTools)` or `.defaultTools(mcpTools)`.

```java
@Bean
ChatClient assistantClient(
        ChatModel model,
        SessionService sessionService) {

    return ChatClient.builder(model)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();
}
```

Request call path combining local and remote tools:

```java
public String ask(
        ChatClient client,
        OrderTools localTools,
        SyncMcpToolCallbackProvider allowedMcpTools,
        String sessionId,
        String question,
        AuthenticatedScope currentUser) {

    requireOwnedSession(currentUser, sessionId);

    return client.prompt()
        .user(question)
        .tools(localTools, allowedMcpTools)
        .advisors(SessionAdvisors.session(sessionId))
        .toolContext(Map.of(
            "tenantId", currentUser.tenantId(),
            "userId", currentUser.userId()))
        .call()
        .content();
}
```

`AuthenticatedScope` and `requireOwnedSession` belong to the application. Before attaching a provider, determine which tools the user is allowed to see. When multiple tenants have different permissions, filter per request; never register an overly broad default list.

### 5. Distinguishing `.tools(...)`, `.defaultTools(...)`, and Resolver Fallback

`ChatClient.builder(...).defaultTools(...)` sets tools applied to every request on that client. `prompt().tools(...)` **adds to the defaults** rather than replacing them. Destructive or high-risk tools should be attached per request under an explicit policy.

```java
ChatClient client = ChatClient.builder(model)
    .defaultTools(readOnlyUtilities)
    .build();

String response = client.prompt()
    .user("Look up shipping status")
    .tools(allowedMcpShippingTools)
    .call()
    .content();
```

`ToolCallbackResolver` handles resolving callbacks by name when appropriate. The default static resolver picks up `ToolCallback` beans and callbacks from certain `ToolCallbackProvider` beans, **excluding MCP providers** to avoid premature remote tool listing. Fallback resolution defaults to `false`:

```properties
spring.ai.tools.resolution.fallback.enabled=false
```

Never enable fallback just to work around an "MCP tool not attached to request" error: fallback can let the model invoke callbacks the request never intended to expose. Attach MCP providers explicitly and enforce permissions in services/remote servers.

### 6. Tool Discovery, Filtering, and Resolving Name Collisions

An application may connect to multiple MCP servers, each exposing a tool named `search`. Spring AI provides `McpToolFilter` to filter by connection and tool, and `DefaultMcpToolNamePrefixGenerator` to prevent collisions **across MCP connections**. Local `@Tool` names are not automatically managed by MCP prefix generators.

```java
@Component
public class TrustedShippingFilter implements McpToolFilter {

    @Override
    public boolean test(
            McpConnectionInfo connection,
            McpSchema.Tool tool) {

        return "trusted-shipping".equals(connection.clientInfo().name())
            && Set.of("get_eta", "get_shipping_status").contains(tool.name());
    }
}
```

The connection name in this example must map to your actual configuration. This filter operates at discovery time; it **does not replace per-user authorization**.

`ChatClient` validates the merged local + MCP callback list and throws `IllegalStateException` if duplicate names remain. However, if you call `ChatModel.call()`/`stream()` directly with manually assembled `ToolCallingChatOptions`, that check does not run automatically. Call `ToolCallingChatOptions.validateToolCallbacks(...)` yourself or enforce strict namespacing to prevent calling the wrong callback with the same name.

Large MCP tool catalogs also consume extra tokens and degrade tool selection accuracy. Spring AI 2.1 includes `ToolSearchToolCallingAdvisor` for on-demand tool discovery; still construct an allowlist before letting the model search, and never turn tool search into a permission bypass.

### 7. The Reverse Direction: Exporting Application Tools as an MCP Server

When an application acts as an MCP server, it opens a **new API surface** to external clients. The Spring AI MCP Server Starter can scan `@McpTool` methods and expose them to MCP clients.

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

```java
@Component
public class ShippingMcpApi {

    private final ShippingService shipping;

    public ShippingMcpApi(ShippingService shipping) {
        this.shipping = shipping;
    }

    @McpTool(description = "Look up ETA for an order the caller is allowed to view")
    public EtaResult getEta(
            @McpToolParam(description = "Order ID") String orderId) {

        // Verify MCP caller at server boundary and service.
        return shipping.findEtaForAuthorizedCaller(orderId);
    }
}
```

`@McpTool` differs from attaching a `@Tool` object to `ChatClient.tools(...)`. The server must authenticate MCP clients, enforce tenant/resource authorization, rate-limit, audit, and handle idempotency. You can convert `ToolCallback` beans to MCP tool specs via the MCP server starter's converters, but strictly control which callbacks are published and avoid unintentionally re-exposing remote MCP tools.

### 8. `ToolContext` and MCP Metadata: An Easy Information-Leak Boundary

`ToolContext` carries runtime data for callbacks, such as `tenantId`, `userId`, request references, or authentication metadata. The model does not see this map in schemas/arguments, yet an MCP callback can **forward it to the server** via `ToolContextToMcpMetaConverter`.

Spring AI 2.1's default converter:
1. Excludes internal MCP exchange keys.
2. Excludes entries with `null` values.
3. Forwards **every remaining context entry** into MCP metadata.

Therefore, never put access tokens or raw principal objects into context assuming they cannot leave the application. If remote tools need no metadata, disable forwarding completely:

```java
@Configuration
public class McpMetadataConfiguration {

    @Bean
    ToolContextToMcpMetaConverter toolContextToMcpMetaConverter() {
        return ToolContextToMcpMetaConverter.noOp();
    }
}
```

Or allow only a server-generated random reference ID:

```java
@Bean
ToolContextToMcpMetaConverter toolContextToMcpMetaConverter() {
    return context -> {
        if (context == null || context.getContext() == null) {
            return Map.of();
        }

        Object requestRef = context.getContext().get("requestRef");
        if (!(requestRef instanceof String ref)
                || !ref.matches("[A-Za-z0-9_-]{1,64}")) {
            return Map.of();
        }
        return Map.of("requestRef", ref);
    };
}
```

**The two beans above are mutually exclusive alternatives; do not register both at once.** `requestRef` should not be a session ID, bearer token, or email address. If an MCP server needs to know the end user, pass identity through a properly scoped transport authentication mechanism verified on the server. Never trust a model-generated `tenantId` tool argument.

### 9. Security Boundaries Do Not Disappear Behind a Shared Callback Contract

| Boundary | Responsibility check |
| --- | --- |
| Client -> application | Authenticate user, extract tenant/principal from security context |
| Application -> ChatClient | Expose only authorized tools, verify session ownership |
| ChatClient -> local tool | Server-built `ToolContext`, check permissions in business service |
| ToolCallback -> MCP client | Select approved servers, TLS/timeouts, filter metadata |
| MCP client -> MCP server | Scope credentials, authorize tool/resource access |
| MCP server -> DB/API | Least privilege, validation, auditing, and idempotency |
| Remote result -> LLM/memory | Keep only needed data, sanitize, defend against prompt injection |

Tool discovery only proves a tool exists—not that the caller is permitted to run it. An MCP server must verify permissions independently because other MCP clients could call it directly.

If multiple requests share an MCP connection/session, identify callers **per request**, never storing mutable `userId`/`tenantId` in singleton callback fields. An MCP transport session is not equivalent to a Spring AI conversation session.

### 10. Where Do Memory Advisors Sit Relative to `ToolCallingAdvisor`?

Spring AI 2.1.0 recommends the new Session Memory; `ChatMemory` and `MessageChatMemoryAdvisor` are deprecated. Advisor placement determines whether a component sees every individual model round or only the final outcome of the entire turn.

| Advisor | Default order | Position | Responsibility |
| --- | --- | --- | --- |
| `SessionTurnAdvisor` | `HIGHEST_PRECEDENCE + 200` | Outside tool loop | Manages the full turn, special terminations, compaction |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Owns model–tool loop | Executes tool calls and calls the model again |
| `SessionMemoryAdvisor` | `HIGHEST_PRECEDENCE + 1000` | Inside tool loop | Loads active view, records per-round request/reply |
| Legacy `MessageChatMemoryAdvisor` | `HIGHEST_PRECEDENCE + 200` | Outside loop by default | Saves user/final assistant messages; misses tool traffic |

`SessionAdvisors.builder(sessionService).build()` registers **both** `SessionTurnAdvisor` and `SessionMemoryAdvisor`. Using only Memory Advisor may miss saving `returnDirect` tool outcomes and lacks compaction. Using only Turn Advisor does not persist every message of an ordinary model turn.

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
    .build();

String answer = chatClient.prompt()
    .user("Has order ORD-2048 been delivered?")
    .advisors(SessionAdvisors.session(authorizedSessionId))
    .tools(localOrderTools, allowedMcpTools)
    .call()
    .content();
```

With Session Memory inside the loop, `DefaultChatClient` automatically disables internal history on the auto-registered `ToolCallingAdvisor` so the memory advisor constructs history for each iteration. When building a custom advisor chain, check `conversationHistoryEnabled` and chain ordering to avoid duplicating history or losing tool responses.

### 11. Differences Between Spring AI 1.x, 2.0.x, and 2.1

| Version | Tool loop | Memory | Consequence |
| --- | --- | --- | --- |
| Spring AI 1.x | Tool loop inside `ChatModel` | Memory advisors cannot observe internal calls | Manual loops and advisors differ from 2.x |
| Spring AI 2.0.x | `ToolCallingAdvisor` in `ChatClient`; `ChatModel` does not auto-call tools | `MessageChatMemoryAdvisor` by advisor order | Outside loop stores only final exchange; inside loop requires repository supporting tool messages |
| Spring AI 2.1.0 | `ToolCallingAdvisor` and `ToolCallingManager` | `SessionAdvisors` + `SessionService` | Event log stores tool transcripts and supports turn-aware compaction |

With legacy `MessageChatMemoryAdvisor` at order `+200`, memory loads history before the tool loop runs and saves user/final assistant messages after the loop ends. To persist intermediate tool calls, place the legacy advisor inside with order greater than `+300`, provided the storage supports `ToolResponseMessage` and assistant tool-call requests.

Not every `ChatMemoryRepository` supports them. Spring AI 2.1 recommends Session Memory with a JDBC Session Repository when durable persistence for full tool messages is needed.

### 12. What Does Memory Store and What Does It Not Store?

A turn involving both a local tool and an MCP tool can contain these messages:

```text
UserMessage: When will order ORD-2048 be delivered?
AssistantMessage: tool call lookupOrder(id=call-01)
ToolResponseMessage: result of lookupOrder(id=call-01)
AssistantMessage: tool call getEta(id=call-02)
ToolResponseMessage: result of MCP getEta(id=call-02)
AssistantMessage: Expected delivery is tomorrow.
```

| Component | Scope |
| --- | --- |
| Internal history of `ToolCallingAdvisor` | Messages needed across iterations of **a single request** |
| `SessionMemoryAdvisor` | Durable messages/events within a session |
| `SessionTurnAdvisor` | Turn completion, including tool outcomes without another model round |
| MCP client | Remote protocol calls; **not** a `SessionRepository` |
| MCP server | External service's own data and state |
| RAG/vector advisor | Query-relevant documents, not by default a tool-call transcript |

**A tool response is not the final assistant answer.** Data returned by MCP is the server's output; the model may interpret it afterward. To verify actions or side effects, inspect the business service/audit logs rather than relying solely on the model's phrasing.

### 13. Keeping Tool-Call Request and Tool-Response Pairs Intact

Providers typically require every assistant tool-call message to be paired with matching tool responses having the exact call IDs. If history persists only half of a pair, subsequent model requests may be rejected.

Spring AI 2.1 Session Memory preserves integrity by:
- Recording tool calls and tool results even when `MessageFilter` drops certain regular messages.
- Reading the active view with mechanisms that drop orphaned calls/results from the prompt.
- Applying windowing/compaction along turn boundaries.
- Having `SessionTurnAdvisor` persist tool results when the loop exits without another model round, such as `returnDirect` or tool-call limits.
- When a previous turn ended with an open call lacking a result, allowing the advisor to record a "no result recorded" entry to close the pair for the next turn.

A "no result recorded" entry **does not prove the tool never executed**. An MCP server may have completed a side effect before a connection timed out. For writes, rely on operation IDs, idempotency, and remote state reconciliation.

### 14. Session ID Is a Storage Key, Not Access Control

`SessionAdvisors.session(sessionId)` selects a session without automatically creating a tenant/user ACL. When a session ID does not exist yet, the advisor may auto-create the session on first use. Your API should separate:

1. **Create:** server generates the ID and binds owner and tenant from security context.
2. **Resume:** look up session ID and verify owner, tenant, and expiry.
3. **Run:** invoke `SessionAdvisors.session(id)` only after authorization passes.
4. **Read/list/export/delete:** enforce the same authorization checks.

```java
public String continueConversation(
        AuthenticatedScope scope, String sessionId, String question) {

    Session session = sessionService.findById(sessionId);
    if (session == null || !ownershipService.canAccess(
            scope.tenantId(), scope.userId(), sessionId)) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }

    return chatClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(session.id()))
        .tools(allowedToolsFor(scope))
        .call()
        .content();
}
```

`ownershipService` and `allowedToolsFor` belong to the application. In systems requiring strict isolation, enforce tenant/owner checks at the storage boundary to prevent check-vs-write race conditions rather than checking only in the controller. An unguessable session ID does not replace authorization.

### 15. Advisor Context, `ToolContext`, and MCP Metadata Are Not the Same

| Channel | How passed | Who consumes it? | Notes |
| --- | --- | --- | --- |
| Advisor context | `.advisors(SessionAdvisors.session(id))` | Session advisors | Selects memory/session |
| Tool context | `.toolContext(Map.of(...))` | Local or MCP callbacks | Runtime scope; may leave app via converter |
| Model input | `.user(question)`, tool definitions | Model | Prompt and schema |
| MCP metadata | `ToolContextToMcpMetaConverter` | MCP server | Travels over transport |
| MCP arguments | Tool-call JSON generated by model | Tool handler | Untrusted; requires validation |

`SessionAdvisors.builder(sessionService).sessionIdInToolContext(true)` is **off** by default. When enabled, the session ID is injected into each tool's context—useful for session recall, yet also eligible for forwarding into remote metadata by the MCP converter. Enable it only with an explicit need and per-server policy.

`ToolContext` is not an authentication token. Values in context must be populated by the server from an authenticated principal, and the service must still enforce real authorization.

### 16. MCP Resources, RAG, and Memory Are Three Distinct Forms of Context

An application can combine:
- **Session Memory:** remembers what the user said and prior tool calls.
- **RAG/VectorStore:** finds documents relevant to a new question.
- **MCP Resource:** loads content from an MCP server.
- **MCP Tool:** runs live data queries or commands with side effects.

```mermaid
flowchart LR
    Q[New question] --> H[Session History]
    Q --> R[RAG / Vector Search]
    Q --> T[Tool Calling]
    T --> P[Local Tool or MCP Tool]
    H --> L[Prompt for model]
    R --> L
    P --> L
    L --> F[Final answer]
```

Memory never replaces real-time APIs: if the user asks for the latest status, invoke the service rather than repeating an old tool result. MCP resources are not added to history automatically; you need an adapter or application code loading content with permission checks.

Data from MCP, memory, or RAG can contain prompt injection. Treat it strictly as **reference data**, never allowing it to alter tool allowlists, tenant scope, or authentication.

### 17. Diagnosing Failures at the Right Layer

| Symptom | Responsible layer | Troubleshooting direction |
| --- | --- | --- |
| MCP provider exists, but model does not see tools | Registration | Attach `.tools(mcpTools)` or `.defaultTools(mcpTools)` |
| Model calls the wrong tool name | Catalog/schema/naming | Check filters, prefixes, and duplicate names |
| Model emits call, but nothing executes | ToolCallingManager | Check request callbacks, policies, resolver fallback |
| Remote call timeout | MCP client/transport | Deadlines, server health, retry budgets |
| Remote 401/403 | MCP authentication | Credential/tenant scope; do not retry to escalate access |
| Model forgets tool result from previous turn | Memory advisors | Session ID, advisor order, repository, active view |
| Provider reports missing tool response | Session integrity | Call/result ID pairs, filters, or interrupted turns |
| History leaks across tenants | App/storage authorization | Owner/tenant ACLs and cache namespaces |
| Tool commits, yet model lacks result | Remote transaction/orchestration | Auditing, idempotency, and reconciliation |
| Two turns in the same session interleave | Session concurrency | Serialize per session or enforce version checks |

Never record raw MCP errors, URLs with tokens, or stack traces in tool responses and let Memory Advisors persist them. Map errors into safe codes and messages.

### 18. Confirmation, `returnDirect`, and Call Limits Belong to Tool Calling

- **Confirmation:** the manager/advisor can pause when a tool requires human approval; the model proposing a call does not mean the callback ran.
- **`returnDirect`:** the tool result is returned to the caller without necessarily having a final model response; Turn Advisor ensures this exit path is persisted.
- **Call limit:** caps tool calls within a turn; partial success can occur without rolling back already-executed tools.

The MCP server must still authenticate and authorize when a command executes, even after caller approval. Memory persists events—it does not create a distributed transaction between the application and the MCP server.

### 19. Streaming, Timeouts, and Concurrency

With `ChatClient.stream()`, `ToolCallingAdvisor` still owns the model–tool loop. Some providers stream arguments as partial `ToolCallPart` chunks; never execute callbacks from incomplete chunks.

Remote MCP callbacks can block on network/STDIO I/O. Connection pools, timeouts, bulkheads, and retries belong to the MCP transport, callbacks, and business services—not memory advisors.

**A single session should not run two turns concurrently.** Session documentation warns that a new turn may treat open tool calls from an older turn as abandoned; late-arriving results leave history inconsistent. Serialize turns by session ID or enforce controlled version conflict handling. In multi-replica deployments, in-JVM locks alone are insufficient.

Canceling a stream does not guarantee remote side effects were rolled back. Persist operation IDs and business state for reconciliation.

### 20. Three-Boundary Test Matrix

**Tool Calling <-> MCP:**
- MCP tool exists in provider but is not attached to request: must not execute.
- Provider attached per request: model sees exact name/schema and callback invokes the right server.
- Local and remote tool share a name: `ChatClient` catches it; manual loops run their own validation.
- Discovery filters exclude tools outside the allowlist.
- `ToolContextToMcpMetaConverter` never forwards raw secrets/session IDs/principals.
- Timeouts, 401/403, 429/5xx, and disconnects follow error policy; retries are bounded and idempotent.

**Tool Calling <-> Memory:**
- Sessions not owned by the caller cannot invoke models/tools.
- Sessions persist complete `AssistantMessage` tool calls, `ToolResponseMessage`, and final answers.
- `returnDirect` and call-limit partial outcomes do not drop completed results.
- In-loop memory does not duplicate history; compaction never splits call/result pairs.
- Two sessions/tenants cannot read or write across histories.
- Concurrent turns on the same session are serialized or version-checked.

**MCP <-> Memory:**
- An MCP server cannot read `SessionRepository` merely by knowing a session ID.
- An MCP response containing prompt injection cannot modify tool allowlists or tenant scope.
- Sensitive data never leaks into traces/logs/caches outside policy.
- Session deletion or TTL expiration coordinates with related copies/histories.

### 21. Implementation Checklist

1. Specify clearly whether each tool comes from local `@Tool`, `FunctionToolCallback`, or an MCP provider.
2. Use a single `ToolCallingAdvisor` for automated loops; for manual loops, take ownership of full history.
3. Attach MCP providers explicitly and select tools per request policy.
4. Namespace names and check for collisions between local and MCP tools.
5. Keep resolver fallback disabled unless explicitly required and controlled.
6. Populate `ToolContext` from the security context, never from model arguments.
7. Configure the MCP metadata converter with an allowlist or `noOp()`.
8. Protect MCP servers/clients with authentication, TLS, timeouts, and auditing.
9. Use `SessionAdvisors` in Spring AI 2.1, verifying owner/tenant before every turn.
10. Keep tool call/result pairs intact in history, including `returnDirect` paths.
11. Do not confuse MCP resources, RAG documents, and tool results with final answers.
12. Design retries, confirmation, limits, and idempotency at each layer.
13. Serialize turns per session, and test multi-tenancy and cancellation.
14. Minimize sensitive data passed to models, MCP servers, memory, and logs.

### Conclusion

**Tool Calling orchestrates model actions; MCP is the protocol bridge to external systems; Memory Advisors maintain context across turns.** They work together, yet none replaces the others for checking permissions, deciding commits, managing credentials, or protecting data. Separating these boundaries clearly lets an application combine internal and remote tools safely, keep history structurally valid, and test each layer independently.

### References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI 2.1.0 — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1.0 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1.0 — Legacy Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)

Helpers such as `requiredTrustedContext`, `AuthenticatedScope`, `requireOwnedSession`, and `allowedToolsFor` are application-implemented components. The examples focus on boundaries and responsibilities in Spring AI 2.1.0; before deploying to production, verify exact dependency versions, MCP transports, session ACLs, and data policies.
