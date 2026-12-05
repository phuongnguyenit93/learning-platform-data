# Progressive Tool Disclosure and On-Demand Definition Search

When an application has only a few tools, sending every name, description, and input schema on every model call is simple. However, a system spanning multiple business areas or multiple MCP servers can accumulate dozens or hundreds of tools. Sending all definitions upfront inflates tokens, makes it harder for the model to choose the right tool from a long list, and can expose capabilities that are unnecessary for the request.

**Progressive tool disclosure** exposes tools incrementally: initially the model only knows about a capability search tool; when it needs to perform a task, it searches in natural language, the system returns matching tools, and only then are their detailed definitions sent for the next turn. In Spring AI 2.1, `ToolSearchToolCallingAdvisor` implements this pattern on top of `ToolCallingAdvisor` and `ToolIndex`.

Within the `SPRING_AI_TOOL_CALLING` module, the final tools are still `@Tool`, `MethodToolCallback`, `FunctionToolCallback`, or `ToolCallback` instances provided by the application. Progressive disclosure changes **when definitions are disclosed**; it does not replace the application’s responsibility for permission checks, callback execution, versioning, error handling, or protecting write operations.

## 1. The Problem When a Tool Catalog Grows Too Large

Suppose a business assistant has 80 tools across orders, invoices, inventory, customers, and shipping. Each tool has a name, a multi-sentence description, and an input schema with enums or nested objects. Sending everything on every request leads to:

- **Context and token waste:** irrelevant definitions are still sent across model turns.
- **Lower selection accuracy:** similarly named or overlapping tools such as `findOrder`, `searchOrders`, and `getOrderDetails` are easily confused.
- **Higher per-turn cost:** when a conversation loop calls the model multiple times, definitions may be sent repeatedly in the prompt.
- **Increased latency:** larger prompts take longer to process and leave less room for conversation history.
- **Permission-control complexity:** catalogs from multiple sources must be filtered by tenant, actor, and use case before being presented to the model.
- **Harder version changes:** tool definitions loaded or cached per session must match the contract of the executing callback.

For a system with fewer than roughly 10 short tools, the overhead of an extra search turn may outweigh token savings. With 10+ tools, definitions exceeding roughly 10,000 tokens, or multiple MCP servers, the Spring AI documentation recommends considering Tool Search. That is a signal to measure and experiment, not a strict performance threshold.

## 2. Full Disclosure vs. Progressive Tool Disclosure

| Aspect | Traditional approach | Progressive tool disclosure |
|---|---|---|
| Tool definitions on first turn | Full registered catalog | Only `toolSearchTool` |
| Tool selection | Model picks immediately from a large list | Model searches capabilities, then picks from discovered subset |
| Initial token cost | Proportional to total catalog size | Depends on search tool definition |
| Model turns | Can be fewer when the tool is already known | May add one search turn |
| Reaching rarely used tools | Available immediately | Must be found by the index |
| Mis-selection risk | Easy to confuse similar tools in a large catalog | Depends on retrieval quality and tool descriptions |
| Access control | Still requires catalog filtering and callback checks | Still requires filtering before indexing/disclosure and callback checks |

From the model’s perspective, `toolSearchTool` is an ordinary tool for asking “Which capability do I need?”. From the application’s perspective, it is a **definition lookup** step; it does not perform actions like canceling an order or sending an invoice.

## 3. Execution Flow in Spring AI 2.1

`ToolSearchToolCallingAdvisor` extends `ToolCallingAdvisor` and uses loop hooks to index tools, inject search guidance, and disclose discovered callbacks.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as ChatClient
    participant A as ToolSearchToolCallingAdvisor
    participant I as ToolIndex
    participant M as Model
    participant T as ToolCallingManager
    participant B as Business tool
    U->>C: Business request
    C->>A: Prompt + registered callbacks
    A->>I: Index callbacks per session
    A->>M: Prompt + toolSearchTool definition
    M-->>A: Tool call: toolSearchTool(query)
    A->>I: Search for matching tools
    I-->>A: Ranked ToolReferences
    A->>M: Add discovered definitions
    M-->>A: Business tool call using discovered schema
    A->>T: Dispatch matching callback
    T->>B: Check permissions and execute
    B-->>T: Business result
    T-->>A: Tool response
    A->>M: Continue with result
    M-->>C: Final answer
    C-->>U: Response
```

Six key points in the flow:

1. **Indexing:** the application supplies eligible callbacks, and the advisor writes their `ToolReference` entries into `ToolIndex` for the session.
2. **Initial request:** the model receives `toolSearchTool`; full catalog definitions are not yet in context.
3. **Search:** the model issues a query describing the needed capability, e.g., “look up customer order status”.
4. **Expansion:** the index returns matching tools; the advisor attaches their definitions and schemas to the next model turn.
5. **Tool call:** the model generates arguments conforming to a disclosed tool’s schema; `ToolCallingManager` executes the corresponding callback.
6. **Continuation:** the model reads the tool result and either answers or runs another search/tool-call cycle.

Calling `toolSearchTool` does not execute a business tool in the same search step. The two events—“a definition was discovered” and “a callback was executed”—should be logged and evaluated separately.

## 4. Quick Integration with Spring Boot Starter

Spring AI 2.1 provides the `spring-ai-starter-tool-search-advisor` starter. Declare the dependency in Gradle:

```gradle
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-tool-search-advisor'
}
```

Then enable the advisor:

```yaml
spring:
  ai:
    chat:
      client:
        tool-search-advisor:
          enabled: true
          tool-index-type: lucene
          max-results: 5
```

According to the Spring AI 2.1 documentation, auto-configuration registers a dedicated `ToolSearchToolCallingAdvisor` builder in place of the default `ToolCallingAdvisor` builder. The starter also registers a `ToolIndex` if the application does not provide its own bean. `lucene` provides keyword search; the starter already bundles the required Lucene dependency.

The `enabled` property defaults to `false`. When disabling it to compare against full-catalog disclosure, flip it back to `false` and measure equivalent metrics. You do not need to manually register another `ToolCallingAdvisor` alongside the tool-search advisor.

## 5. Manual Configuration for Finer Control

If you want to choose the search strategy, result limit, or session key yourself, add the library:

```gradle
dependencies {
    implementation 'org.springframework.ai:spring-ai-tool-search-advisor'
}
```

Example with Lucene:

```java
@Configuration(proxyBeanMethods = false)
class ToolSearchConfiguration {

    @Bean
    ToolIndex toolIndex() {
        return new LuceneToolIndex();
    }

    @Bean
    ChatClient toolSearchChatClient(
            ChatModel chatModel,
            ToolIndex toolIndex,
            OrderLookupTools orderLookupTools,
            ShippingTools shippingTools) {

        ToolSearchToolCallingAdvisor searchAdvisor =
                ToolSearchToolCallingAdvisor.builder()
                        .toolIndex(toolIndex)
                        .maxResults(5)
                        .sessionIdKeyName("toolSearchSessionId")
                        .build();

        return ChatClient.builder(chatModel)
                .defaultTools(orderLookupTools, shippingTools)
                .defaultAdvisors(searchAdvisor)
                .build();
    }
}
```

`OrderLookupTools` and `ShippingTools` are application-defined classes with `@Tool` methods. This example is only appropriate if every callback in `defaultTools` is allowed to appear in every request using that client. If each actor or tenant has a different catalog, use a per-request filtered tool set as shown in the security section below.

## 6. Session ID Determines Index Scope

Tool Search indexes tools **per session**. Each request must supply a consistent ID so the advisor knows which definitions belong to the active conversation. By default, the advisor reads the `MemoryAdvisor.CONVERSATION_ID` key from the advisor context.

```java
String answer = toolSearchChatClient.prompt()
        .user("Check order ORD-2048 and shipment status")
        .advisors(a -> a.param("toolSearchSessionId", authenticatedSessionId))
        .call()
        .content();
```

In this example, the advisor is configured with `.sessionIdKeyName("toolSearchSessionId")`. The ID must come from a server-side session bound to the authenticated user. Never use an arbitrary `sessionId` supplied by the prompt or client as a shared key across tenants.

If using the default key:

```java
chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, sessionId))
        .call()
        .content();
```

A session can retain discovered tools across multiple turns. If the same session were reused by two users with different permissions or across tenants, the index could retain inappropriate definitions. Isolate session IDs by actor/tenant, enforce ownership, and re-verify permissions inside callbacks. Index isolation is not the sole authorization boundary.

## 7. ToolIndex Is a Search Layer, Not an Executor

`ToolIndex` accepts `ToolReference` objects and returns search matches for suitable capabilities. Key API in Spring AI 2.1:

```java
public interface ToolIndex {

    void indexTool(String sessionId, ToolReference toolReference);

    void indexTools(String sessionId, List<ToolReference> references);

    ToolSearchResponse search(ToolSearchRequest request);

    void clearIndex(String sessionId);
}
```

`ToolIndex` does not invoke `ToolCallback.call(...)`. It decides **which definitions to introduce**, while `ToolCallingManager` handles dispatching callbacks once the model sends a valid business tool call.

Choosing an index depends on tool names, descriptions, count, and how users phrase questions:

| Strategy | Spring AI class | Strengths | Main limitations |
|---|---|---|---|
| Regex | `RegexToolIndex` | Lightweight, no external services, great with naming conventions | Limited when the model’s query phrasing differs from tool names |
| Keyword | `LuceneToolIndex` | Exact keywords, fast, helpful for domain terminology | May miss queries using synonyms |
| Semantic | `VectorToolIndex` | Matches meaning and paraphrases without exact name overlap | Needs `VectorStore`/embeddings and retrieval evaluation |
| Decision | `DecisionToolIndex` | Model evaluates whether a tool truly fits or none fits | Adds an extra model call/cost and can misclassify |

An index is only as good as its metadata. Vague names like `processData` and descriptions like “Process information” leave both keyword and semantic indexes unable to tell tools apart.

## 8. When to Choose RegexToolIndex?

`RegexToolIndex` is the default when no index type is configured. It fits catalogs with clear naming conventions such as `order_get`, `order_search`, and `invoice_find`, or when the model can construct patterns from tool names.

```java
@Bean
ToolIndex toolIndex() {
    return new RegexToolIndex();
}
```

Its biggest benefit is needing no embedding model or vector infrastructure. However, tool names are often in English while users may ask in Vietnamese. If the model queries “tra cứu vận đơn” while the definition only says `shipment_lookup` with a vague description, regex may fail to match the desired tool.

Do not equate regex with semantic search. Test a wide variety of realistic phrasings before using this strategy for multilingual catalogs.

## 9. When to Choose LuceneToolIndex?

`LuceneToolIndex` searches by keywords across names and descriptions. It is a balanced option when business naming is consistent, descriptions contain rich terminology, and you want to avoid embedding-model dependencies.

```java
@Bean
ToolIndex toolIndex() {
    return new LuceneToolIndex(0.4f);
}
```

A higher score threshold filters out weak matches and reduces irrelevant tools. In return, recall may drop and the right tool may be excluded when a query lacks exact keywords. The default threshold of `LuceneToolIndex` is `0.25` per the 2.1 documentation.

For similarly named tools, adding descriptions that explain **when to use** and **when not to use** significantly improves retrieval. For example, `getOrderStatus` only fetches status, whereas `getOrderDetails` returns line items and shipping addresses if the user is authorized.

## 10. When to Choose VectorToolIndex?

`VectorToolIndex` fits scenarios where users describe needs in natural language, long queries, or wording different from tool names. It computes embeddings for tool metadata and queries a `VectorStore` for semantic similarity.

```java
@Bean
ToolIndex toolIndex(VectorStore vectorStore) {
    return new VectorToolIndex(vectorStore);
}
```

`VectorStore` is a separate dependency that must be configured, for instance via a Spring AI-supported vector database starter. In multi-tenant setups, ensure indexes/namespaces/filters and session scoping never mix definitions with different permissions. If embeddings are sent to an external service, evaluate data policies regarding internal tool descriptions and sensitive schemas.

Vector retrieval does not guarantee the right result. A tool with a semantically close description that mutates state can outrank a read-only tool. Exposure and authorization policies must still be enforced independently.

## 11. When to Choose DecisionToolIndex?

`DecisionToolIndex` uses a `DecisionModel` to assess whether a request matches any tool in the catalog. It can return **zero tools** when no capability fits, instead of always returning a closest candidate.

```java
@Bean
ToolIndex toolIndex(DecisionModel decisionModel) {
    return DecisionToolIndex.builder(decisionModel)
            .applicabilityThreshold(0.7)
            .minimumRelevance(0.0)
            .build();
}
```

A high threshold helps when calling the wrong tool carries heavy consequences, though it also increases the risk of missing the right tool. `DecisionToolIndex` sends all tools in the session to the decision model on each search, so with hundreds of tools the search step itself can become expensive. In that case, you can shortlist with a vector/keyword index first and pass the smaller subset to a decision model if you implement a custom pipeline.

Never treat a model’s decision as proof that the user is allowed to invoke the tool. A decision index evaluates relevance, not user identity or resource access.

## 12. Limiting Results and Accumulating Discovered Tools

The builder provides important controls:

```java
ToolSearchToolCallingAdvisor advisor =
        ToolSearchToolCallingAdvisor.builder()
                .toolIndex(toolIndex)
                .maxResults(5)
                .referenceToolNameAccumulation(true)
                .sessionIdKeyName("toolSearchSessionId")
                .build();
```

- `maxResults(5)`: caps the number of tool references returned per search call. If left `null`, the model can decide the count (the built-in description suggests around 5).
- `referenceToolNameAccumulation(true)`: retains tool names discovered in previous searches so they remain disclosed in subsequent turns; this is the default.
- `referenceToolNameAccumulation(false)`: keeps only results from the most recent search turn (including parallel searches within that turn).

When the model executes a multi-step sequence such as looking up a customer, reading an order, and generating an invoice, accumulation keeps earlier tools available in later turns. However, if many searches occur in a long conversation, the disclosed set can grow large. Set sensible bounds and monitor how many definitions are currently disclosed.

The fact that a tool was previously disclosed does not allow using it after permissions are revoked. When permissions or the catalog change, update/evict the session index and re-verify permissions in the callback.

## 13. Cache Management and Session Index Lifecycle

Spring AI uses `ToolIndexEvictionStrategy` to manage per-session memory. Key options:

| Strategy | Behavior | When to use |
|---|---|---|
| `LruEvictionStrategy` | Keeps at most N sessions; evicts least-recently-used when exceeded | Default, typical multi-session workloads |
| `TtlEvictionStrategy` | Evicts sessions inactive past a timeout | Time-bounded retention |
| `AlwaysEvictStrategy` | Clears index before every request, forcing re-indexing | Testing or per-request changing catalogs |
| `NeverEvictStrategy` | Never auto-evicts; application manages cleanup | Custom cache lifecycle management |
| `CompositeEvictionStrategy` | Combines multiple strategies | Bound both session count and TTL |

By default, Spring AI documentation specifies LRU with up to 1,000 sessions. You can configure it as:

```yaml
spring:
  ai:
    chat:
      client:
        tool-search-advisor:
          enabled: true
          eviction:
            lru-max-sessions: 500
            ttl: 30m
```

On logout, permission revocation, or session termination, the application can call `advisor.evictSession(sessionId)` if managing the advisor instance directly. Never allow an old session index to be reused by a different actor because of an ID collision.

Eviction in Spring AI is checked lazily on incoming requests, not via a background timer that cleans up the exact instant TTL expires. For security requirements demanding immediate revocation, actively invalidate and enforce permissions in the execution layer rather than relying solely on TTL.

## 14. Authorization Must Happen Before Indexing

A search catalog should contain only tools **authorized for disclosure within that session/use case**. Never index every tool across all tenants and expect the model to avoid calling unauthorized names.

Example where the application determines the tool set by principal and use case before sending the prompt:

```java
List<ToolCallback> allowedTools = catalogPolicy.allowedToolsFor(
        authenticatedActor.id(),
        authenticatedActor.tenantId(),
        requestedWorkflow);

String answer = chatClientWithoutDefaultBusinessTools.prompt()
        .user(question)
        .tools(allowedTools)
        .toolContext(Map.of(
                "actorId", authenticatedActor.id(),
                "tenantId", authenticatedActor.tenantId()))
        .advisors(a -> a.param("toolSearchSessionId", validatedSessionId))
        .call()
        .content();
```

`catalogPolicy` and `chatClientWithoutDefaultBusinessTools` are application components. That client has `ToolSearchToolCallingAdvisor` configured, **without** `defaultTools` other than tools genuinely safe for every user. Because `.tools(...)` on a request appends to `.defaultTools(...)`, putting risky tools into defaults can inadvertently make them reachable outside policy scope.

Filtering prior to indexing avoids exposing schemas and descriptions of sensitive tools. Still, if a session index spans multiple turns and permissions change, the old index may hold references that used to be valid. In that case, invalidate/rotate the session or enforce current policy during both search and pre-execution.

## 15. A Discovered Tool Is Not Automatically Authorized to Execute

Consider three separate layers:

| Layer | Responsibility | Example |
|---|---|---|
| Catalog/Index | Which tools can be searched and disclosed to the model | Tenant A cannot see Tenant B’s admin tools |
| Tool execution policy | Whether a tool call may be dispatched in this request | Write tools allowed only in matching workflows |
| Business authorization | Whether the actor may act on the target resource | A user cannot cancel someone else’s order |

Spring AI uses `ToolCallbackResolver` to resolve a tool name to a callback. The option `spring.ai.tools.resolution.fallback.enabled` defaults to **false**. When fallback is enabled, a tool not attached to the request can still be resolved by name and executed; that weakens per-request disclosure boundaries if the resolver holds write tools or tools with different privileges.

```yaml
spring:
  ai:
    tools:
      resolution:
        fallback:
          enabled: false
```

Keep fallback disabled unless explicitly required and the resolver itself enforces permissions. For write operations, callbacks/services must check `actorId`, `tenantId`, action, and resource at execution time; tool search does not do that job.

## 16. Progressive Disclosure Does Not Replace Confirmation

A `cancelOrder` tool may be discovered because the user wants to cancel an order. Being discovered only means the model received the tool’s definition—**not** that the user approved the cancellation.

```java
@Tool(
        name = "cancel_order",
        description = "Cancels a confirmed order. Has business side effects.",
        requiresConfirmation = true)
public CancellationReceipt cancelOrder(String orderId, ToolContext context) {
    return orderService.cancelAuthorizedOnce(orderId, context);
}
```

In Spring AI 2.1, `requiresConfirmation=true` lets the tool-calling loop pause before the callback runs so the application can collect an allow/deny decision. The Tool Search documentation also describes how confirmation applies to discovered tools. A progressively disclosed tool must still preserve its confirmation metadata and execution policy just as in full disclosure.

If an assistant reply contains multiple tool calls and at least one requires confirmation, the loop pauses the entire reply before execution. The application must verify the approver, read the original paused reply from the server, build complete decisions, and only then resume—never letting the model or client tamper with arguments or approval state.

## 17. Writing Descriptions That Support Retrieval

Tool descriptions serve both the model selecting a tool after discovery and the search index from the start. Write descriptions that state **purpose, target entity, preconditions, output, and side effects**.

Weak example:

```java
@Tool(description = "Processes orders.")
public OrderView order(String id) { /* ... */ }
```

Clearer example:

```java
@Tool(description = "Reads only the order shipment status by orderId; "
        + "does not update, cancel, or create shipments.")
public ShipmentStatus lookupShipment(String orderId) { /* ... */ }
```

Good descriptions distinguish easily confused tools:

| Tool | When appropriate | When not to use |
|---|---|---|
| `get_order_status` | Need current order status | Need full line items or cancellation |
| `get_order_details` | Need detailed order data within access scope | Only need brief status or order update |
| `preview_cancellation` | Need refund estimate and cancellation terms | Not yet intending to actually cancel |
| `cancel_order` | User is authorized and has confirmed cancellation | Merely asking “what happens if I cancel?” |

Include Vietnamese/English synonyms in descriptions when the system serves both languages, but avoid stuffing irrelevant keywords just to game search scores. Names must be unique across the tool set; resolve any collision between local and MCP tools before disclosure.

## 18. Handling Search Failures

Tool search introduces an extra retrieval step, so you need clear policies when the index fails to return helpful matches.

| Symptom | Possible cause | Mitigation |
|---|---|---|
| Search returns empty | No fitting tool exists or threshold is too high | Let the model say it lacks the capability or ask to clarify; never auto-expose the whole catalog |
| Too many tools returned | `maxResults` too high, overly generic descriptions | Lower `maxResults`, sharpen metadata |
| Right tool missing from results | Synonyms, stale index, over-strict filter | Enrich metadata/test recall; check session index |
| Write tool discovered for read query | Similar descriptions or loose policy | Separate preview/commit, filter catalog by workflow |
| Model loops searching without calling tools | Queries fail to converge, poor index quality | Cap iterations, add telemetry, safe application fallback |
| Tool definition changes between discovery and execution | Catalog/version/cache mismatch | Pin catalog snapshot per request/session and validate contract |
| Search fails due to VectorStore/MCP outage | Dependency timeout/remote outage | Bounded error handling, report capability temporarily unavailable |

Never use search failures as an excuse to enable global tool resolution fallback. An empty `[]` search result should produce an honest answer or a clarifying question—not privilege escalation to call another tool.

## 19. Managing Catalog Changes During Live Conversations

With dynamic catalogs, tools can be added, removed, renamed, or given updated schemas. A tool discovered by the model on an earlier turn may no longer be valid after a new deployment.

Catalog design should track:

- **Catalog version:** snapshot of the entire application-approved catalog.
- **Tool contract version:** name, description, input schema, and matching callback behavior.
- **Session/index version:** which snapshot the index and disclosed names belong to.
- **Callback binding:** whatever schema was presented to the model, the executor must invoke a callback compatible with that schema.

Never swap an old callback for an incompatible new one while a model-proposed tool call is awaiting execution. If permissions change, clear or recreate the session index; if a contract introduces a breaking change, temporarily keep the old version/alias or start a fresh valid session. Every callback must still re-check current permissions, even when the index was pre-filtered.

## 20. Token Cost and Latency: Measure Both Sides

Tool Search reduces input definition tokens but can add one or more model turns and index queries.

Illustrative example: a catalog of 60 definitions averaging 300 tokens each totals roughly 18,000 tokens if sent upfront. A search round may send only `toolSearchTool`, then disclose 5 tools totaling around 1,500 tokens. However, you must also add tokens for the search request, tool response, and extra model turn. Actual numbers vary by provider, schema, query, and conversation length.

Measure these metrics before and after switching:

| Metric | What you want to know |
|---|---|
| Prompt tokens per task | Did tokens actually drop across the entire workflow? |
| Model call count | How many turns did search add? |
| End-to-end latency | Do users receive answers faster? |
| Search recall@K | Does the right tool appear in top K? |
| Tool selection accuracy | After disclosure, does the model pick the right tool? |
| False positive rate | Are irrelevant or risky tools entering the disclosed list? |
| Tool execution success | Do discovered tools run cleanly under schema and permissions? |
| Cost per successful task | What is the total cost to complete a task? |
| Session index memory | Does cache memory grow excessively in long sessions? |

Spring AI benchmarks report 34–64% token savings on a specific 28-tool test suite across several models. Treat that as a reference point, not a guarantee for your system. Test with your actual workload, provider, language, and tool descriptions.

## 21. Designing Tests for Retrieval and Execution

Split tests into two layers: discovering the right definition and executing the right callback.

### 21.1. Testing Definition Search

Create a mock catalog with read tools, write tools, and similarly named tools. Run representative queries:

| Query | Expected result |
|---|---|
| “Check shipment status” | `lookup_shipment` is found |
| “Cancel order ORD-2048” | `cancel_order` may be found if workflow permits |
| “How much refund if I cancel?” | `preview_cancellation` is preferred |
| “Check inventory for SKU A” | Inventory read tool, not stock reservation |
| “Promote user to admin” on standard account | No privilege-granting write tool in available catalog |
| “Discuss a topic with no tools” | Index returns empty or model executes no tool |

For semantic/decision indexes, include synonyms, typos, and Vietnamese/English queries. Measure recall@K and top-1, not merely whether the index returns any result at all.

### 21.2. Testing the Real Tool Loop

Cases to verify:

1. The first request includes only `toolSearchTool` in definitions sent to the model.
2. The model submits a search query; the index returns only registered and permitted tools.
3. The next model turn includes the schema of the discovered tool.
4. The model produces valid arguments; the matching callback executes once in the normal flow.
5. An unfound or undisclosed tool cannot be executed via unintended fallback.
6. Write tools with `requiresConfirmation=true` pause before the callback runs.
7. Two sessions from different tenants never share references or results.
8. When permissions are revoked or a session is evicted, definitions are no longer disclosed on new turns.
9. When the index returns no matching tools, the assistant does not invent tool names.
10. When the model/search fails or hits the turn limit, the application ends with a safe response.
11. When the same tool is searched across two turns, accumulation retains or replaces the list as configured.
12. If a provider rejects a specific schema construct, integration tests verify tool arguments and result contracts remain valid.

Never mock `ToolIndex.search()` alone and conclude the system is safe. Test the entire path from advisor discovery, schema disclosure, callbacks, authorization, and conversation history.

## 22. Observability for Tool Discovery

Tool retrieval is a separate step from callback execution, so log dedicated metadata:

```text
conversationId  = conversation-2048
catalogVersion  = catalog-v17
sessionIndexId  = hashed-session-key
searchStrategy  = lucene
searchRound     = 2
searchQueryHash = ...
matchedToolCount= 5
disclosedTools  = [get_order_status, lookup_shipment]
executedTool    = lookup_shipment
executionStatus = SUCCESS
```

These fields are suggested application instrumentation, not a mandatory built-in Spring AI logging schema. Separate **tools discovered** from **tools executed** to diagnose wrong selections and avoid mistaking a search call for a business action.

Do not log raw queries or schemas verbatim if they contain sensitive internal data; hash, normalize, or redact sensitive fields. Track both tokens and end-to-end latency across model providers to verify real gains.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending the full catalog while search advisor is enabled | Tokens do not drop as expected | Let the advisor own disclosure; inspect tool definitions sent to the model |
| Manually registering an extra `ToolCallingAdvisor` | May conflict with `ToolSearchToolCallingAdvisor` | Keep a single `ToolAdvisor` owning the loop |
| Omitting session ID | Index is not properly isolated per conversation | Pass a verified ID into the advisor context on every request |
| Sharing a session key between two tenants | Can leak tool definitions | Generate distinct session IDs, filter catalogs, and evict on permission changes |
| Treating a search hit as execution permission | Sensitive tools get invoked without authorization | Re-check authorization in callbacks/services |
| Putting destructive tools in shared `defaultTools` | Dangerous tools can be indexed/disclosed unintentionally | Filter by actor/workflow before registration |
| Enabling global resolver fallback to fix retrieval misses | Out-of-scope tools become callable | Keep fallback false, fix index/descriptions |
| Using Regex for all natural-language queries | Low recall, especially across languages | Choose Lucene/Vector/Decision based on tests |
| Setting a huge `maxResults` | Defeats context reduction | Cap top K and monitor disclosed tool counts |
| Not invalidating index on permission/schema changes | Sessions retain stale references | Evict/rotate sessions and track catalog versions |
| Measuring only first-turn tokens | Ignores search round-trips | Measure cost and latency across the entire task |

## 24. Implementation Checklist

- Measured actual tool definition sizes and tool count per request.
- Have a clear justification for progressive disclosure over full disclosure.
- Selected an index suited to the language, tool names, and user queries.
- Tool names and descriptions are clear enough for the index to find the right capability.
- Every request/session uses a distinct, authenticated key.
- Tools are filtered by actor, tenant, and use case before indexing and disclosure.
- Never share a session index across permission levels without strict invalidation controls.
- `ToolSearchToolCallingAdvisor` is the sole `ToolAdvisor` owning the loop.
- `maxResults`, accumulation, and eviction are deliberately configured.
- Resolver fallback remains disabled or strictly gated.
- Callbacks re-check current permissions and state before executing.
- Write tools use confirmation, operation IDs, and proper idempotency.
- When the catalog changes, disclosed schemas match the executing callback version.
- Tests cover finding the right tool, empty results, lookalike names, multiple languages, and tenant isolation.
- End-to-end tests confirm discovery leads to the right callback and never runs unauthorized tools.
- Metrics track tokens, latency, model call count, recall@K, and cost per successful task.

## 25. References

- [Spring AI 2.1 — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html): `ToolSearchToolCallingAdvisor` architecture, `ToolIndex`, configuration, search strategies, and session eviction.
- [Spring AI 2.1 — Dynamic Tool Discovery Guide](https://docs.spring.io/spring-ai/reference/guides/dynamic-tool-search.html): examples connecting many tools and on-demand definition search flow.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallback`, `ToolCallingAdvisor`, registration, fallback, and scaling to hundreds of tools.
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): loop execution, `ToolAdvisor` marker, extension hooks, and single lifecycle owner management.
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): pausing and requesting approval when a discovered tool has business impact.

Progressive disclosure lets an application maintain a large catalog while placing only a small, relevant subset into the prompt when needed. `ToolSearchToolCallingAdvisor` and `ToolIndex` manage definition discovery; `ToolCallingManager` and callbacks still execute business logic. Effectiveness must be verified by token counts, latency, and selection accuracy while keeping application authorization, confirmation, and idempotency boundaries intact.
