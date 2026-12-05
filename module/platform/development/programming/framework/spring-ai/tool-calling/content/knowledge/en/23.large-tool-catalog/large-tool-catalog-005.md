# ToolSearchToolCallingAdvisor and Version Support Requirements

When an AI assistant only has a few tools, the application typically sends every `ToolDefinition` to the model on each turn. That is simple, yet when a catalog grows to dozens or hundreds of tools across `@Tool`, `ToolCallback`, and multiple MCP servers, names, descriptions, and JSON Schemas can consume many tokens. The model also struggles to pick accurately among many tools with similar names or capabilities.

Spring AI’s `ToolSearchToolCallingAdvisor` addresses this through **progressive tool disclosure**: initially it exposes a search tool named `toolSearchTool` to the model; the model searches for suitable capabilities; the advisor then injects definitions for the discovered tools on the next turn. Business tools are still executed by the application via `ToolCallingManager` just like in a normal tool-calling loop.

This is a **Spring AI 2.x** feature, not something automatically available in Spring AI 1.x or on every model. This lesson clarifies version boundaries, runtime prerequisites, configuration options, search strategies, and control points when the tool catalog depends on user or tenant permissions.

## After This Lesson, You Will Be Able To

- Explain why stuffing all tool definitions into every prompt raises cost and hurts tool-selection accuracy.
- Explain the `toolSearchTool` flow: indexing, searching tools, disclosing definitions, calling the real tool, and returning results.
- Distinguish `ToolSearchToolCallingAdvisor` from the default `ToolCallingAdvisor` and from provider-native tool search features.
- Identify which Spring AI versions include this feature and which `ToolIndex` strategies exist in each branch.
- Configure the starter and `spring.ai.chat.client.tool-search-advisor.enabled`.
- Register the advisor manually with `RegexToolIndex` or another fitting index.
- Pass properly scoped session IDs, manage catalog updates, and evict session indexes.
- Scope tools by user permissions prior to indexing, then re-verify permissions at execution time.
- Evaluate trade-offs across tokens, model call count, latency, and accuracy.
- Design tests covering both discovery and execution.

## The Problem When a Catalog Has Too Many Tools

Suppose an enterprise management platform connects CRM, ERP, order systems, shipping, and several MCP servers. An assistant might see:

- `getCustomerSummary`, `getCustomerOrders`, and `getCustomerBalance`.
- `findInvoice`, `createInvoice`, and `cancelInvoice`.
- `searchPolicy`, `searchKnowledge`, and `searchContract`.
- Dozens of variations of read, search, and data-mutation tools.

If each tool carries a multi-sentence description and long JSON Schema, a 50–100 tool catalog consumes substantial context even when the user only needs one operation. Moreover, the model has to choose among many overlapping capabilities, raising the risk of mis-selection.

Spring AI 2.1.0 suggests considering Tool Search Tool starting around **10 or more tools**, or when tool definitions exceed **10,000 tokens** per request. That is a rule of thumb, not a hard framework limit. A smaller catalog with verbose schemas can still benefit; conversely, a catalog with many tiny, frequently used tools may not need an extra search turn.

| Exposure approach | What does the model see on the first turn? | Best suited for |
|---|---|---|
| Default `ToolCallingAdvisor` | All supplied tool definitions | Small catalogs or when most tools are needed on every turn |
| `ToolSearchToolCallingAdvisor` | `toolSearchTool` for discovery; real tools disclosed incrementally | Large catalogs, multiple MCP servers, many rarely used capabilities |
| Backend pre-filtering | Only callbacks chosen by the backend prior to the request | Business rules and permission constraints known upfront |

Tool Search Tool adds **model-driven on-demand tool selection**. It does not eliminate the need to pre-filter tools the user is allowed to use, nor does it make every tool safe automatically.

## Progressive Tool Disclosure Flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant A as ToolSearchToolCallingAdvisor
    participant I as ToolIndex
    participant M as Chat Model
    participant T as ToolCallingManager
    participant S as Business Service

    U->>C: Question
    C->>A: Request + tool callbacks + session ID
    A->>I: Index permitted tools for session
    A->>M: Prompt + toolSearchTool definition
    M-->>A: toolSearchTool(query)
    A->>I: Search by query, session ID
    I-->>A: Matching ToolReferences
    A->>M: Next turn + discovered definitions
    M-->>A: Real tool call + JSON arguments
    A->>T: Execute disclosed callback
    T->>S: Execute business logic
    S-->>T: Result
    T-->>A: Tool result
    A->>M: Conversation history + tool result
    M-->>A: Final answer
    A-->>C: ChatResponse
    C-->>U: Response content
~~~

Key points:

1. **Indexing:** the advisor receives the request/session `ToolCallback` instances and indexes their names and descriptions.
2. **Initial request:** instead of sending every definition, the model initially sees only `toolSearchTool`.
3. **Discovery:** the model invokes `toolSearchTool` with a natural-language search query.
4. **Search & expand:** `ToolIndex` returns relevant tools; the advisor inserts the discovered definitions into the next model turn.
5. **Execution:** the model calls a business tool by name with JSON arguments. `ToolCallingManager` executes the supplied callback.
6. **Response:** the tool result enters conversation history so the model can synthesize the final answer.

Indexing does not invoke business tools. A business callback runs only after the model receives its definition and emits an actual tool call.

### Comparing Model Call Counts

With the default `ToolCallingAdvisor`, the model sees `getOrderStatus` on the first request and can call it immediately. With Tool Search Tool, the model typically calls `toolSearchTool` first and then calls `getOrderStatus`. Thus, you may save tool definition tokens while **adding an extra reasoning/search turn**.

Net impact depends on catalog size, schema length, token pricing, and model latency. Never assume Tool Search is always faster or cheaper for every request.

## Support Requirements by Spring AI Version

Check this section before copying any configuration snippet.

| Version | `ToolSearchToolCallingAdvisor` | Documented index options | Notes |
|---|---|---|---|
| Spring AI 1.0.x | Not in the 1.0.x public API | Not applicable | For large catalogs, the app must pre-select callbacks per request |
| Spring AI 1.1.x | Not in the 1.1.x public API | Not applicable | Do not use 2.x starters or properties on this branch |
| Spring AI 2.0.x, e.g., 2.0.2 | Available | `RegexToolIndex`, `LuceneToolIndex`, `VectorToolIndex` | Requires Tool Search module/starter and session ID |
| Spring AI 2.1.0 | Available | Regex, Lucene, Vector, and `DecisionToolIndex` | Adds decision-based indexing and corresponding options |
| Other snapshot/preview builds | Depends on build | Depends on build | Check docs, dependency tree, and actual APIs in your version |

Spring AI introduced Tool Search along the 2.0 roadmap; the **Spring AI 2.0.0-RC1** release notes introduced the advisor with three strategies: Regex, Lucene, and Vector. Spring AI **2.0.2** documentation likewise covers those three strategies. Stable **2.1.0** documentation adds `DecisionToolIndex`.

Never assume an artifact includes a class just because it appeared in a blog post or `main` docs. For older projects, inspect your BOM, artifact versions, and version-matched documentation. In particular, `DecisionToolIndex` examples from 2.1 docs cannot be assumed to exist in an app pinned to Spring AI 2.0.x.

### Do Not Confuse Spring AI Versions with Model Capabilities

Having the Spring AI advisor class is one prerequisite. The other prerequisite is that **the chat model and integration must support tool/function calling** under Spring AI’s contract: accepting tool definitions, returning tool names and JSON arguments, and continuing after tool results.

Spring AI’s Tool Search Tool runs inside an advisor and is exposed like an ordinary tool. Consequently, it does not require the provider to offer a separate “native tool search” API. The guide notes that this approach works across providers such as OpenAI, Anthropic, Gemini, and other compatible models, though you must still verify that your chosen model supports tool calling.

Do not confuse it with a standalone provider-API `tool_search` feature. Both aim to reduce tool definition payload, yet API names, session lifecycles, and execution mechanics differ.

### Pre-Enablement Capability Checklist

- Confirm your Spring AI version is a 2.x branch containing the compatible Tool Search artifact.
- Confirm the model/provider returns tool calls and accepts tool results on subsequent turns.
- Confirm `ChatClient` runs `ToolCallingAdvisor`/`ToolSearchToolCallingAdvisor` with framework-controlled tool execution.
- Confirm an appropriate `ToolIndex` bean exists for your chosen search method.
- Confirm every request supplies a properly scoped session ID; if using Spring Boot auto-config, ensure both starter and properties are on the classpath.
- Validate token/cost/latency boundaries through testing rather than guessing from tool count alone.

## Quick Setup with Spring Boot Starter

On Spring AI 2.0.x or 2.1.0, the simplest setup is adding the Tool Search Tool starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-tool-search-advisor</artifactId>
</dependency>
~~~

Use the Spring AI BOM so all `spring-ai-*` artifacts share a matching version. The starter supplies auto-configuration and the required Lucene dependency.

Example `application.yml`:

~~~yaml
spring:
  ai:
    chat:
      client:
        tool-search-advisor:
          enabled: true
          tool-index-type: lucene
          max-results: 5
          reference-tool-name-accumulation: true
          eviction:
            lru-max-sessions: 1000
            ttl: 30m
~~~

Meaning:

- `enabled: true` activates the Tool Search advisor in place of the default advisor.
- `tool-index-type: lucene` enables keyword search; Lucene is bundled in the starter.
- `max-results: 5` limits how many tool references are returned per search call.
- `reference-tool-name-accumulation: true` preserves tools discovered in previous searches within the session.
- `lru-max-sessions` and `ttl` govern how long session indexes remain in memory.

By default, `enabled` is `false` and the index type is `regex`. Without the starter or `enabled: true`, setting these properties alone does not activate Tool Search.

Auto-configuration registers a `ToolSearchToolCallingAdvisor.Builder` bean as a `ToolCallingAdvisor.Builder<?>`, causing the default builder to step aside when enabled. Do not manually register a second `ToolCallingAdvisor`.

### Using Local Java Tools

Example of backend-controlled business tools:

~~~java
@Component
public class BusinessTools {

    private final OrderQueryService orders;
    private final PolicyQueryService policies;

    public BusinessTools(
            OrderQueryService orders,
            PolicyQueryService policies) {
        this.orders = orders;
        this.policies = policies;
    }

    @Tool(description = "Looks up order status by order ID")
    public OrderStatus getOrderStatus(String orderId, ToolContext context) {
        String tenantId =
                (String) context.getContext().get("tenantId");
        String userId =
                (String) context.getContext().get("userId");

        return orders.getVisibleOrder(tenantId, userId, orderId);
    }

    @Tool(description = "Searches return policies by keyword")
    public List<PolicySummary> searchReturnPolicy(String keyword) {
        return policies.search(keyword);
    }
}
~~~

`OrderQueryService`, `PolicyQueryService`, `OrderStatus`, and `PolicySummary` are illustrative domain types. A real application must enforce access checks on both read methods and side-effecting tools.

Even with auto-configuration, you still must **supply the tool list** to `ChatClient` or per request. Enabling Tool Search does not cause the framework to automatically scan every Java method into the catalog:

~~~java
@Configuration(proxyBeanMethods = false)
public class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            BusinessTools businessTools) {

        return builder
                .defaultTools(businessTools)
                .build();
    }
}
~~~

`ChatClient.Builder` is auto-configured with the appropriate advisor when enabled. For tools permitted only on specific requests, attach backend-filtered selections per prompt via `.tools(...)` rather than putting everything in `defaultTools(...)`.

## Manual Configuration with ToolIndex

If you prefer manual control or are not using the starter, add the advisor module:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-tool-search-advisor</artifactId>
</dependency>
~~~

An example using `RegexToolIndex`, requiring no embedding model or `VectorStore`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.toolsearch.ToolSearchToolCallingAdvisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.toolsearch.RegexToolIndex;

@Configuration(proxyBeanMethods = false)
public class ToolSearchConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatModel chatModel,
            BusinessTools businessTools) {

        var advisor = ToolSearchToolCallingAdvisor.builder()
                .toolIndex(new RegexToolIndex())
                .maxResults(5)
                .sessionIdKeyName("toolCatalogSessionId")
                .build();

        return ChatClient.builder(chatModel)
                .defaultTools(businessTools)
                .defaultAdvisors(advisor)
                .build();
    }
}
~~~

With this setup, the application creates exactly **one** advisor owning the tool-calling loop: `ToolSearchToolCallingAdvisor` extends `ToolCallingAdvisor`. `DefaultChatClient` detects that a `ToolAdvisor` is already present and does not add a default one again. Placing two `ToolAdvisor` instances in the same chain causes Spring AI to raise an error instead of running both.

Each call must pass the session ID via advisor context:

~~~java
public String ask(
        ChatClient chatClient,
        String question,
        String catalogSessionId,
        CurrentUser currentUser) {

    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    "toolCatalogSessionId",
                    catalogSessionId
            ))
            .toolContext(Map.of(
                    "tenantId", currentUser.tenantId(),
                    "userId", currentUser.userId()
            ))
            .call()
            .content();
}
~~~

`catalogSessionId` must be a user- and conversation-specific identifier issued or verified by the backend. This example uses a custom key `toolCatalogSessionId` to avoid depending on memory context constants that vary across versions.

When using the default configuration, Spring AI 2.0.x reads the conversation ID via `ChatMemory.CONVERSATION_ID`, whereas Spring AI 2.1.0 documentation describes `MemoryAdvisor.CONVERSATION_ID`. During upgrades, check which key is actually passed and adjust `sessionIdKeyName(...)` if your application uses its own convention.

## Choosing the Right ToolIndex

`ToolIndex` is the abstraction that stores and queries tool references allowed for a session. Key methods:

~~~java
public interface ToolIndex {

    void indexTool(String sessionId, ToolReference toolReference);

    void indexTools(String sessionId, List<ToolReference> toolReferences);

    ToolSearchResponse search(ToolSearchRequest request);

    void clearIndex(String sessionId);
}
~~~

`ToolIndex`, `ToolReference`, `ToolSearchRequest`, and `ToolSearchResponse` live in the `spring-ai-tool-search-tool` module, package `org.springframework.ai.tool.toolsearch`. It is a general search interface containing no business callback logic.

| Index | Method | Dependencies | When appropriate |
|---|---|---|---|
| `RegexToolIndex` | Pattern/name matching | No external components | Disciplined tool names, lightweight indexing |
| `LuceneToolIndex` | Keyword scoring | Lucene, included with starter | Fast lookup with clear terminology |
| `VectorToolIndex` | Embedding semantic similarity | `VectorStore` bean and matching embeddings | Queries phrased differently from tool names |
| `DecisionToolIndex`, from 2.1.0 | Uses `DecisionModel` to pick matching tools and decide if any apply | `DecisionModel` bean | When avoiding irrelevant tool suggestions |

### Regex: Low-Dependency Starting Point

~~~java
@Bean
ToolIndex toolIndex() {
    return new RegexToolIndex();
}
~~~

Regex indexing helps when the model can search by names or patterns close to tool names. With long Vietnamese descriptions and varied phrasing, this index may miss relevant tools; benchmark against your actual catalog.

### Lucene: Keyword Retrieval

~~~java
@Bean
ToolIndex toolIndex() {
    return new LuceneToolIndex();
}
~~~

Lucene fits when tool names and descriptions contain terms users frequently mention. You can tune the minimum score threshold per the documentation. When two tools have very similar descriptions, sharpen their names and descriptions so results remain distinguishable.

### Vector: Semantic Search

~~~java
@Bean
ToolIndex toolIndex(VectorStore vectorStore) {
    return new VectorToolIndex(vectorStore);
}
~~~

`VectorToolIndex` embeds tool names and descriptions to search by similarity. Depending on the `VectorStore`, setup may involve an embedding model, database connection, and indexing cost. Indexed tools still need updates whenever the catalog changes.

### Decision: 2.1.0 Requirements

Spring AI 2.1.0 additionally documents `DecisionToolIndex`. It uses a `DecisionModel` to answer “which tool fits?” and “does any tool fit at all?”. It can return no tools if relevance is low:

~~~java
@Bean
ToolIndex toolIndex(DecisionModel decisionModel) {
    return DecisionToolIndex.builder(decisionModel)
            .applicabilityThreshold(0.5)
            .minimumRelevance(0.0)
            .build();
}
~~~

This example targets Spring AI **2.1.0** and requires a compatible `DecisionModel` bean in context. Do not copy `tool-index-type: decision` into 2.0.2 because the 2.0.2 reference lists only Regex/Lucene/Vector.

One important trade-off: with `DecisionToolIndex`, all tools in the session may be sent to the **decision model** on each search turn. That works for dozens of tools but can become expensive for huge catalogs. You can shortlist with Vector/Lucene first and apply a decision stage to the smaller subset.

## Session ID, Index Caching, and Catalog Updates

Spring AI indexes tools by **session ID**; distinct sessions maintain separate indexes. The documentation requires the application to provide a session ID per request, either via the memory advisor’s conversation ID key or a custom key.

Important practices:

- Never use a single global session ID across all users of the application.
- If a user holds multiple conversations with different permission scopes, give each conversation an appropriately scoped ID.
- When a user loses permissions, update the eligible tool list and evict the old index.
- Never accept arbitrary session IDs from model output or unverified headers.
- In multi-tenant environments, use unpredictable IDs bound to the active principal and tenant.

`ToolSearchToolCallingAdvisor` caches indexes per session and can reuse them across turns in the same conversation. Its source/Javadoc describes re-indexing when the tool set changes based on a fingerprint of tool names and descriptions. However, do not rely on that fingerprint as an authorization boundary: role changes where names/descriptions stay identical may still require explicit index eviction.

### Eviction and Memory Limits

The 2.1.0 default uses `LruEvictionStrategy(1000)`: retaining roughly 1,000 active sessions and evicting the least recently used beyond that cap.

You can configure TTL and LRU:

~~~yaml
spring:
  ai:
    chat:
      client:
        tool-search-advisor:
          enabled: true
          eviction:
            lru-max-sessions: 200
            ttl: 30m
~~~

Or configure it via the manual builder:

~~~java
var advisor = ToolSearchToolCallingAdvisor.builder()
        .toolIndex(toolIndex)
        .evictionStrategy(
                new TtlEvictionStrategy(Duration.ofMinutes(30))
        )
        .build();
~~~

Documented strategies include `LruEvictionStrategy`, `TtlEvictionStrategy`, `AlwaysEvictStrategy`, `NeverEvictStrategy`, and `CompositeEvictionStrategy`. Selection depends on session count, catalog churn, and re-indexing cost.

When a user logs out or has permissions revoked, the application can clear the session index:

~~~java
advisor.evictSession(catalogSessionId);
~~~

Eviction primarily clears/refreshes the search index. It does not roll back already-executed business tools and does not replace service-layer authorization checks.

## Integrating MCP Tools in a Large Catalog

A `ChatClient` can combine local Java tools with `ToolCallbackProvider` instances from MCP servers. With multiple MCP servers, catalogs can reach hundreds of tools. `ToolSearchToolCallingAdvisor` can index the supplied callbacks and reveal small groups to the model.

Conceptual request setup:

~~~java
return chatClient.prompt()
        .user(question)
        .tools(localOrderTools, allowedMcpToolProvider)
        .advisors(a -> a.param(
                "toolCatalogSessionId",
                catalogSessionId
        ))
        .call()
        .content();
~~~

`allowedMcpToolProvider` is a provider configured and scoped by the application. Enabling Tool Search does not create MCP connections automatically or grant access to every MCP server. The MCP client must connect, discover tools, and convert them into `ToolCallback` instances before the advisor can index them.

An MCP server can change its tool list over time. Monitor tool additions, removals, renames, provider refresh timing, and user permissions. Do not assume an index cache stays valid forever for every session.

## Security: Finding a Tool Does Not Mean Permission to Call It

Tool Search Tool shrinks the definitions advertised to the model. It is **not an authorization mechanism**. If every tool—including sensitive write tools—is indexed for an unprivileged user, the model can discover them; depending on execution wiring, this can lead to policy-violating tool call requests.

Safety rules:

1. Authenticate user and tenant before building the request’s catalog.
2. Index only callbacks authorized for **disclosure** to that user.
3. Separate read and write tools; use proper approval/confirmation for state-changing operations.
4. Check permissions inside callbacks/services when tools actually run.
5. Constrain callback resolvers and avoid fallback resolution outside the request’s granted tool set.
6. Evict or recreate session indexes whenever permissions or tenant context change.
7. Protect names, descriptions, and input schemas if they contain internal details the model should not see.

Example for a read-only request:

~~~java
List<ToolCallback> allowedTools = toolCatalogPolicy
        .resolveForReadOnlyUser(authenticatedUser);

return chatClient.prompt()
        .user(question)
        .tools(allowedTools)
        .advisors(a -> a.param(
                "toolCatalogSessionId",
                sessionIdFor(authenticatedUser, conversationId)
        ))
        .call()
        .content();
~~~

`toolCatalogPolicy` and `sessionIdFor` are application components you implement based on verified identity. If a user lacks permission to issue refunds, the refund tool must not enter the session index; at the same time, `RefundService` must still verify permissions on execution regardless of whether the tool was disclosed.

### Never Use Tool Search to Bypass Backend Boundaries

- `ToolIndex` only helps search and return `ToolReference` objects; it executes no business logic.
- `toolSearchTool` searches tools by metadata; it is not an endpoint for the model to read arbitrary code or secrets.
- `ToolCallingManager` still executes discovered callbacks.
- `ToolContext` and authorization remain application responsibilities.
- Timeouts, retries, and idempotency on write tools must still be enforced.

If tool discovery fails, do not enable unrestricted `resolution fallback` to “rescue” requests, as fallback can expand executable callbacks beyond the intended catalog.

## Cost and Performance: Measure Both Retrieval and the Tool Loop

Token savings can be substantial on large catalogs. Spring AI 2.1.0 documentation cites benchmarks across OpenAI, Anthropic, and Gemini showing roughly **34–64%** token savings in their test suite. That is not a guarantee for every model or workload.

Metrics to measure:

| Metric | Question to answer |
|---|---|
| Prompt tokens before/after | How much did tool definition tokens drop? |
| Model call count | How many extra turns did discovery add? |
| End-to-end latency | Is the overall request faster or slower? |
| Right-tool selection rate | Did the model find and call the right tool? |
| Search latency | How long does Regex/Lucene/Vector/Decision search take? |
| Search miss rate | When does the index fail to find a relevant tool? |
| Tool execution errors | Do selected tools fail, time out, or hit permission denials? |
| Cache re-index/eviction | How do session volume and catalog updates behave? |

For tasks needing a single simple tool, adding a `toolSearchTool` turn can make requests slower. For catalogs with hundreds of verbose schemas, token savings may outweigh discovery overhead. Benchmark with real queries, your real catalog, and your target model.

## Testing ToolSearchToolCallingAdvisor

Test indexing, sessions, tool-calling loops, and security separately.

### Testing ToolIndex

With mock `ToolReference` entries:

- Index two tools with distinct names and descriptions in the same session.
- Search by name/pattern and verify the right reference returns.
- Search under a different session and verify tools from the prior session are invisible.
- Call `clearIndex(sessionId)` and verify the session retains no references.
- With `VectorToolIndex`, test semantic queries against a controlled embedding/vector store.
- With 2.1.0 `DecisionToolIndex`, test cases where the model decides no tool fits.

### Testing the Advisor Loop

Use a fake `ChatModel` or stub model returning scripted responses:

1. On the first turn, the model sees `toolSearchTool` and does not see all business tools.
2. The model calls `toolSearchTool` with the query “look up order”.
3. `ToolIndex` returns the `getOrderStatus` reference.
4. The next request contains the `getOrderStatus` definition.
5. The model calls `getOrderStatus` with schema-valid JSON input.
6. The callback runs **once**, and its result enters conversation history.
7. The model produces the final answer without calling additional tools.

Also test the streaming path via `.stream()` if your UI consumes streamed chunks, since the advisor implements separate reactive hooks.

### Testing Sessions, Permissions, and Catalog Updates

- Different users never share a session index.
- A user whose permissions are revoked can no longer discover the removed tool.
- Requests missing a session ID follow an explicit policy rather than silently sharing a default index.
- Duplicate tool names across local and MCP callbacks are caught.
- Disconnected MCP provider: the advisor never executes unauthorized tools on its own.
- Mid-conversation catalog updates: index refreshes or sessions are evicted.
- Write tools still require service-level authorization and approval.
- When Tool Search is disabled, the application reverts cleanly to standard tool exposure as configured.

### Version-Specific Configuration Tests

In a module pinned to Spring AI 2.0.2, do not write tests depending on `DecisionToolIndex` or `tool-index-type: decision`. If maintaining support across branches, keep separate dependency matrices or CI profiles aligned with each branch’s Spring AI BOM and classpath.

Tests do not need live model calls just to verify indexing, search, and orchestration. Use live-model integration tests specifically when measuring discovery query quality, latency, and real token usage.

## Common Mistakes

- **Using Spring AI 1.x and setting 2.x properties:** Tool Search classes and starters do not exist in older branches’ public APIs.
- **Using `DecisionToolIndex` on 2.0.2:** this strategy was added in 2.1.0 documentation.
- **Using a model without tool-calling support:** the model cannot call `toolSearchTool` to discover tools.
- **Omitting session IDs:** indexes lack a clear scope key tied to the right user and conversation.
- **Sharing one session ID across tenants:** risks leaking or mixing tool catalogs.
- **Using Tool Search as authorization:** finding a definition does not grant execution permission.
- **Registering two `ToolAdvisor` beans in the same chain:** causes orchestration conflicts; keep one advisor managing the tool loop.
- **Assuming Tool Search auto-discovers MCP servers:** you must connect providers and pass callbacks to `ChatClient`.
- **Using Regex for all semantic queries:** tool names that differ from user phrasing cause search misses.
- **Using Decision index across hundreds of tools without measuring tokens:** the decision model may receive the entire list on every search turn.
- **Skipping cache checks after permission changes:** stale indexes can still reference tools that should no longer be advertised.
- **Counting only definition tokens while ignoring search turns:** model call count and latency can increase.
- **Treating provider-native tool search as identical to the Spring AI advisor:** APIs and scopes differ; verify per provider.

## Pre-Production Checklist

- [ ] Spring AI BOM is on a 2.x branch with the matching `spring-ai-tool-search-advisor` artifact.
- [ ] If on 2.0.x, use only Regex/Lucene/Vector as documented for that release.
- [ ] If using `DecisionToolIndex`, confirmed Spring AI 2.1.0 and a `DecisionModel` bean.
- [ ] Target chat model supports tool/function calling via Spring AI.
- [ ] Starter and `enabled` property configured, or advisor created manually.
- [ ] Advisor chain contains only one `ToolAdvisor`.
- [ ] Tool callbacks filtered by user, tenant, and business scope prior to indexing.
- [ ] Requests supply a context-appropriate session ID.
- [ ] Eviction/refresh runs on logout, permission revocation, or catalog changes.
- [ ] Tool names and descriptions are unambiguous and collision-free.
- [ ] `ToolContext`, authorization, and write confirmations remain enforced on the backend.
- [ ] Tests cover indexing, discovery, execution, session isolation, and streaming where applicable.
- [ ] Tokens, latency, model call count, and accuracy compared against the default advisor.

## Design Takeaways

`ToolSearchToolCallingAdvisor` is an alternative to `ToolCallingAdvisor` in **Spring AI 2.x**, using `toolSearchTool` and `ToolIndex` to disclose tool definitions only when the model needs them. It helps when large catalogs or multiple MCP servers bloat tokens and degrade tool selection. The model must support tool calling, sessions need explicit identifiers, and the backend must supply a properly scoped catalog upfront.

Spring AI 2.0.x documents Regex, Lucene, and Vector; Spring AI 2.1.0 adds Decision indexing. Enabling properties require the matching starter and cannot be backported to 1.x. Discovering the right tool is only step one: access control, action confirmation, timeouts, idempotency, and session protection remain the executing application’s responsibility.

## References

- [Spring AI 2.1.0 — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring AI 2.1.0 — Dynamic Tool Discovery Guide](https://docs.spring.io/spring-ai/reference/guides/dynamic-tool-search.html)
- [Spring AI 2.1.0 — Tool Calling & Scaling to Hundreds of Tools](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.0.2 — Tool Search Tool (three strategies)](https://docs.spring.io/spring-ai/reference/2.0/api/tools/tool-search-tool.html)
- [Spring AI 2.0.0-RC1 Release — Tool Search Advisor](https://spring.io/blog/2026/06/06/spring-ai-2-0-0-RC1-available-now/)
