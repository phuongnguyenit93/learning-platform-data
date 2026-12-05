# Providing Only Tools Relevant to the Current Request

A Spring AI application can integrate a large number of tools: looking up orders, checking inventory, calculating shipping fees, updating addresses, sending notifications, issuing refunds, granting permissions, and dozens of MCP services. However, any given user request needs only a small fraction of that catalog. If you expose the entire catalog on every turn, the model has to read numerous names, descriptions, and JSON Schemas, making wrong tool choices more likely and wasting tokens unnecessarily.

The principle of this lesson is to **attach to each request only tools that are both relevant to the current request and authorized by the application**. The model proposes a tool call, while the application decides which tools may be disclosed and executed. This is a core part of building a safe tool-calling system with `@Tool`, `ToolCallback`, `ToolContext`, and `ToolCallingManager` in Spring AI.

## When Does a Large Catalog Become a Problem?

Each tool definition typically contains a name, description, and input schema. Those definitions are sent to the model so it can decide whether to call a tool. As the number of tools grows, prompts bloat; having many tools with overlapping capabilities also makes selection less reliable.

For example, consider the request **“Check the status of order ORD-2048”**:

| Tool in the application | Should it be exposed on this turn? | Reason |
|---|---|---|
| `lookupOrder` | Yes | Directly retrieves the order status |
| `getShipmentStatus` | Possibly | Needed if the user also asks about delivery progress |
| `getInventory` | No | Unrelated to order status |
| `refundPayment` | No | Has financial side effects |
| `deleteCustomer` | No | Unrelated and sensitive |
| `grantAdminRole` | No | Unrelated to order operations |

For a simple “Hello”, the application may **provide no tools at all**. Never force a chatbot to search for a tool when existing knowledge is enough to answer.

| Consequence of always sending the full catalog | Impact |
|---|---|
| Long tool definitions | Increases input tokens and cost across multiple turns |
| Many similar names/schemas | Model is more likely to pick the wrong tool or over-call |
| Sensitive tools appearing in the prompt | Expands exposure of internal capabilities |
| Too many tool choices | Harder to control, evaluate, and explain tool selection |
| MCP capabilities from multiple sources | Increases complexity of filtering, naming, and access control |

There is no universal maximum number of tools that fits every model. For small catalogs, an extra search round-trip can cost more than it saves. Once you reach dozens or hundreds of tools, consider per-request selection and progressive disclosure.

## Three Distinct Sets of Tools

Do not confuse **registered**, **authorized**, and **relevant**:

1. **Registered tools:** callbacks present in the application or supplied by a provider.
2. **Authorized tools:** tools permitted for the current user by principal, tenant, entitlement, and policy.
3. **Relevant tools:** tools needed for the current intent or workflow.

The final list can be expressed as:

```text
exposed = registered ∩ authorized ∩ relevant
```

For example, if a read-only user asks to “delete customer C-100”, `deleteCustomer` is relevant to the intent but not authorized. Likewise, an administrator who has refund permissions but is only asking for an order status does not need `refundPayment` in the prompt.

**Relevance is not authorization.** An intent selector or vector search can help find fitting tools; it must never grant permissions. Even for an already exposed tool, the service must still verify permissions on the target resource before executing.

## Two Ways to Shrink the Catalog

| Approach | How it works | When to use |
|---|---|---|
| Pre-select per request | The application filters and passes a small `ToolCallback` set into `ChatClient.tools(...)` | Routes/intents are fairly clear and capabilities are bounded |
| Progressive tool disclosure | Initially the model receives only `toolSearchTool`, then discovers needed tools | Large catalogs, diverse natural-language queries, multiple MCP servers |

You can combine both: **filter permissions first**, hand the permitted catalog to `ToolSearchToolCallingAdvisor`, and let the advisor disclose only the definitions discovered by search. With this approach, the indexed set can be larger than the definitions actually sent to the model.

```mermaid
flowchart TD
    A[Request + authenticated principal] --> B[Policy: what are user and tenant allowed to do?]
    B --> C[Application callback catalog]
    C --> D[Keep only permitted callbacks]
    D --> E{Choose distribution strategy}
    E -->|Known intent/workflow| F[Filter further by task]
    E -->|Large catalog| G[ToolSearchToolCallingAdvisor]
    G --> H[Model searches for suitable tools]
    H --> I[Disclose a few tool definitions]
    F --> I
    I --> J[Model requests tool call]
    J --> K[ToolCallingManager]
    K --> L[Validate and authorize in service]
```

## Passing Tools per Request with ChatClient

In Spring AI 2.1.0, use `.tools(...)` to attach a group of tools to a request:

```java
String answer = chatClient.prompt()
        .user("Look up order ORD-2048 and its shipment")
        .tools(orderLookupTools, shippingLookupTools)
        .call()
        .content();
```

This method accepts objects with `@Tool` methods, `ToolCallback` instances, `ToolCallbackProvider` instances, or collections/arrays of them. Spring AI converts them into tool definitions and sends them to the model.

### Be Careful with Default Tools

Here is a subtle difference that easily causes bugs:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultTools(accountTools, paymentTools, orderTools)
        .build();

client.prompt()
        .user("Check order ORD-2048")
        .tools(shippingTools)
        .call();
```

`.tools(shippingTools)` **adds to** `.defaultTools(...)`; it does not replace the defaults. The model can still see the account, payment, and order tools registered as defaults. If you want strict per-request control, use a `ChatClient` without excess default tools:

```java
@Bean
ChatClient scopedChatClient(ChatModel chatModel) {
    return ChatClient.builder(chatModel).build();
}
```

Put into defaults only tools that are genuinely required and allowed for every request handled by that client. Tools that write data, issue refunds, send emails, delete records, or grant permissions should be evaluated per request and guarded with confirmation when appropriate.

## Building a Registry and Filtering by Workflow

A dedicated registry lets the application select callbacks by controlled names instead of trusting tool names proposed directly by the model.

Assume `OrderReadTools`, `ShippingTools`, and `OrderWriteTools` define `@Tool` methods named `lookupOrder`, `getShippingQuote`, `validateAddress`, and `requestAddressChange`:

```java
@Component
public class ToolRegistry {

    private final Map<String, ToolCallback> callbacksByName;

    public ToolRegistry(
            OrderReadTools orderReadTools,
            ShippingTools shippingTools,
            OrderWriteTools orderWriteTools) {

        ToolCallback[] callbacks = ToolCallbacks.from(
                orderReadTools, shippingTools, orderWriteTools);

        this.callbacksByName = Arrays.stream(callbacks)
                .collect(Collectors.toUnmodifiableMap(
                        callback -> callback.getToolDefinition().name(),
                        Function.identity()));
    }

    public ToolCallback require(String name) {
        ToolCallback callback = callbacksByName.get(name);
        if (callback == null) {
            throw new IllegalStateException("Unknown registered tool: " + name);
        }
        return callback;
    }
}
```

The server-side registry enforces unique names. If two callbacks share a name, the collector fails fast instead of silently picking one. With MCP tools, check for name collisions between internal tools and external tools as well.

The application can then build a workflow-based selector:

```java
public enum TaskKind {
    GENERAL_CHAT,
    TRACK_ORDER,
    QUOTE_SHIPPING,
    CHANGE_ADDRESS
}
```

`TaskKind` should come from a trusted route/workflow or a classifier output used strictly as a relevance hint. It must never replace authorization.

```java
@Component
public class RequestToolSelector {

    private final ToolRegistry registry;
    private final ToolPermissionService permissions;

    public RequestToolSelector(
            ToolRegistry registry, ToolPermissionService permissions) {
        this.registry = registry;
        this.permissions = permissions;
    }

    public List<ToolCallback> select(
            TaskKind kind, AuthenticatedUser principal) {

        List<String> names = switch (kind) {
            case GENERAL_CHAT -> List.of();
            case TRACK_ORDER -> List.of("lookupOrder");
            case QUOTE_SHIPPING -> List.of(
                    "lookupOrder", "getShippingQuote");
            case CHANGE_ADDRESS -> List.of(
                    "lookupOrder", "validateAddress",
                    "requestAddressChange");
        };

        for (String name : names) {
            if (!permissions.canUse(principal, name)) {
                throw new AccessDeniedException(
                        "Insufficient permissions to use the requested capability.");
            }
        }
        return names.stream().map(registry::require).toList();
    }
}
```

`ToolPermissionService` and `AuthenticatedUser` are illustrative domain types. The permission policy should evaluate real roles, tenants, feature flags, or entitlements rather than merely matching a tool name. When a route needs a capability the user lacks, reject explicitly; never silently substitute a higher-privilege tool.

### Passing Only Approved Callbacks

```java
@Service
public class ScopedAssistant {

    private final ChatClient chatClient;
    private final RequestToolSelector selector;

    public ScopedAssistant(
            ChatClient chatClient, RequestToolSelector selector) {
        this.chatClient = chatClient;
        this.selector = selector;
    }

    public String answer(
            String question,
            TaskKind task,
            AuthenticatedUser principal) {

        List<ToolCallback> selected = selector.select(task, principal);
        return chatClient.prompt()
                .user(question)
                .tools(selected)
                .toolContext(Map.of(
                        "userId", principal.userId(),
                        "tenantId", principal.tenantId()))
                .call()
                .content();
    }
}
```

This example assumes `chatClient` has no unintended default tools. `ToolContext` is constructed per request from the authenticated principal; the model must never supply user or tenant IDs itself. The service behind each callback must still enforce record-level authorization.

For `GENERAL_CHAT`, the list is empty and the model can respond directly. If a `@Tool` object declares 10 methods but a request needs only 1, passing the entire object exposes all 10 callbacks; select specific `ToolCallback` instances from the registry as shown above.

## When a Request Requires Multiple Steps

Narrowing too aggressively can also break workflows. For example, “Calculate the shipping fee for order ORD-2048” requires:

```text
lookupOrder(orderId) -> retrieve address, weight
getShippingQuote(address, weight) -> retrieve cost
```

The application has three options:

1. Disclose a small group containing both `lookupOrder` and `getShippingQuote` upfront.
2. Create a business-level tool `quoteShippingForOrder(orderId)` so the service executes the sequence reliably.
3. Let the model discover the next tool using `ToolSearchToolCallingAdvisor` on a subsequent turn.

If intent is unclear, ask the user to clarify or use tool search. There is no need to dump the entire catalog into the prompt “just in case the model needs it.”

For write or sensitive tools, a follow-up step must never run automatically just because it is related. Permissions, resource state, and appropriate confirmation checks still apply.

## Remember: ChatModel Has Different Default Rules from ChatClient

At the lower-level API:

```java
ToolCallback[] selected = ToolCallbacks.from(orderReadTools);

ToolCallingChatOptions options = ToolCallingChatOptions.builder()
        .toolCallbacks(selected)
        .build();

ChatResponse response = chatModel.call(
        new Prompt("Look up order ORD-2048", options));
```

| API | When passing tools on a request |
|---|---|
| `ChatClient.tools(...)` | Appends to `ChatClient.defaultTools(...)` |
| `ChatModel` with `ToolCallingChatOptions.toolCallbacks(...)` | Replaces tool callbacks in the model’s default options |

With `ChatModel`, if you want to combine defaults and new tools, you must merge a policy-checked list yourself. In Spring AI 2.x, `ChatModel.call(...)` returns a raw response; the application must invoke `ToolCallingManager` manually and send tool results back to the model. For typical chat applications, `ChatClient` manages the loop through `ToolCallingAdvisor`.

Do not follow Spring AI 1.x guides that use `toolNames(...)` to resolve ordinary `Function` beans: that pattern was replaced by explicit `ToolCallback` registration in Spring AI 2.x.

## Progressive Disclosure with ToolSearchToolCallingAdvisor

Spring AI 2.1.0 provides `ToolSearchToolCallingAdvisor` for large catalogs. It replaces the default `ToolCallingAdvisor` and implements the **progressive tool disclosure** pattern:

1. Index a session’s callbacks using `ToolIndex`.
2. The initial request discloses only the search tool definition `toolSearchTool`.
3. The model calls `toolSearchTool` with a description of the capability it needs.
4. The index locates relevant tools.
5. The advisor adds definitions of the discovered tools into the next model turn.
6. The model invokes a disclosed tool; `ToolCallingManager` executes the callback.
7. The model reads the result and either responds or searches for another tool.

```mermaid
sequenceDiagram
    actor U as User
    participant A as ToolSearchToolCallingAdvisor
    participant I as ToolIndex
    participant M as Model
    participant T as ToolCallingManager
    U->>A: Check order status
    A->>I: Index permitted callbacks per session
    A->>M: Prompt + toolSearchTool
    M-->>A: toolSearchTool("order status")
    A->>I: Search
    I-->>A: lookupOrder
    A->>M: Add lookupOrder definition
    M-->>A: lookupOrder({orderId: ORD-2048})
    A->>T: Execute callback
    T-->>A: Tool result
    A->>M: Tool result
    M-->>A: Final answer
    A-->>U: Response
```

Unlike an upfront router, tool search adds a round-trip to discover tools. In exchange, the model does not have to read every schema on the first turn. This works well for open-ended queries, uncertain required capabilities, or tools spanning multiple servers.

## Setting Up Tool Search with Spring Boot

Add the starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-tool-search-advisor</artifactId>
</dependency>
```

Enable the advisor and choose an index strategy:

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
spring.ai.chat.client.tool-search-advisor.tool-index-type=lucene
spring.ai.chat.client.tool-search-advisor.max-results=5
```

The starter includes Lucene and auto-configures the advisor. When enabled, `ToolSearchToolCallingAdvisor` replaces the default `ToolCallingAdvisor`. Do not register a second tool-loop advisor on the same client.

By default, tool search uses `RegexToolIndex`. `LuceneToolIndex` is generally well suited for keyword-based terminology; if queries phrase intents very differently from tool names and descriptions, consider vector search or a decision model.

## Manual Configuration and Per-Request Authorized Catalogs

If you need tight control over which tools can be searched, declare the advisor manually:

```java
@Bean
ChatClient toolSearchChatClient(ChatModel chatModel) {
    ToolSearchToolCallingAdvisor advisor =
            ToolSearchToolCallingAdvisor.builder()
                    .toolIndex(new LuceneToolIndex())
                    .maxResults(5)
                    .build();

    return ChatClient.builder(chatModel)
            .defaultAdvisors(advisor)
            .build();
}
```

Here `ChatClient` does not attach the full catalog to `defaultTools`. The application selects the permitted set **first** and then passes it per request:

```java
List<ToolCallback> permittedTools =
        permissionScopedCatalog.forUser(principal);

String sessionId =
        sessionService.sessionFor(principal, conversationId);

String answer = toolSearchChatClient.prompt()
        .user(question)
        .tools(permittedTools)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, sessionId))
        .call()
        .content();
```

`permissionScopedCatalog` and `sessionService` are application-defined services. `sessionId` must be resolved server-side and bound to the right user/tenant/conversation rather than trusting arbitrary client-supplied IDs. `ToolSearchToolCallingAdvisor` indexes `permittedTools` per session and discloses relevant definitions only when the model searches.

If using auto-configuration, you can inject `ChatClient.Builder` and still pass `.tools(permittedTools)` per request. Whichever style you choose, **never leave an unfiltered catalog containing sensitive tools in `defaultTools`** on a shared client.

## Choosing the Right ToolIndex

Spring AI 2.1.0 offers four primary search strategies:

| Index | Mechanism | Best suited for |
|---|---|---|
| `RegexToolIndex` | Name/pattern matching | Consistently named catalogs with no extra services needed |
| `LuceneToolIndex` | Keyword search across names/descriptions | Many tools with clear domain terminology |
| `VectorToolIndex` | Semantic similarity | Queries phrased differently from tool names; requires `VectorStore` |
| `DecisionToolIndex` | Model judges relevance and whether any tool fits | When queries sometimes need no tool; requires `DecisionModel` |

Example tuning result count and definition accumulation:

```java
ToolSearchToolCallingAdvisor advisor =
        ToolSearchToolCallingAdvisor.builder()
                .toolIndex(new LuceneToolIndex(0.4f))
                .maxResults(4)
                .referenceToolNameAccumulation(false)
                .build();
```

`maxResults(4)` caps the number of tool references returned in a single search turn. `referenceToolNameAccumulation(false)` retains only tools found in the most recent search turn (including parallel searches in that turn) instead of accumulating tools discovered earlier. In multi-step workflows, turning off accumulation can drop tools the model still needs on later turns; choose based on test results.

Keyword and vector indexes can return nearest matches even when no tool truly fits. `DecisionToolIndex` can return an empty list when relevance is insufficient. Do not force the model to call a “close enough” tool when the question needs no tool at all.

## Session ID, Eviction, and Permission Changes

Tool search maintains indexes per session. By default, the session ID is read from the `MemoryAdvisor.CONVERSATION_ID` advisor context key. Indexes are created per session and support eviction strategies.

| Option | Purpose |
|---|---|
| `sessionIdKeyName(...)` | Change the session key in the advisor context |
| `maxResults(n)` | Limit tools returned per search |
| `referenceToolNameAccumulation(true)` | Default behavior that accumulates discovered tools |
| `LruEvictionStrategy(1000)` | Caps active cache at 1,000 recent sessions by default |
| `TtlEvictionStrategy(...)` | Evicts sessions after an idle timeout |
| `evictSession(sessionId)` | Actively clears an index on logout or permission change |

Never share a session ID across users with different permissions. When a user logs out, switches tenants, or loses permissions, refresh or evict the tool index:

```java
toolSearchAdvisor.evictSession(sessionId);
```

Refreshing the index **does not erase what the model has already seen in conversation history**. If an old tool name remains in history or the model attempts to call a revoked tool, the execution layer must still enforce current permissions. Session-scoped catalogs optimize context and selection; they do not replace authorization.

## Callback Resolution Fallback Is a Critical Boundary

Spring AI uses `ToolCallbackResolver` to look up callbacks by name. By default, `DefaultToolCallingManager` executes only callbacks attached to the request; fallback to the global resolver is **disabled**:

```properties
spring.ai.tools.resolution.fallback.enabled=false
```

If fallback is enabled, any tool present in the registry/resolver can be resolved and executed by name even if it was not provided on the request. That weakens the guarantee of exposing only relevant tools, especially for write or sensitive tools.

Never turn on fallback arbitrarily to “fix” a model calling a tool name absent from the request. Fix your selector, routing, or tool search instead. Even with fallback disabled, services still need input validation, trusted `ToolContext`, per-resource authorization, and confirmation for sensitive actions.

## MCP: Do Not Dump Every Server Straight into Context

Spring AI represents MCP tools via `ToolCallbackProvider`. You can pass a provider to `ChatClient` just like Java tools:

```java
chatClient.prompt()
        .user("Look up order")
        .tools(orderTools, mcpToolProvider)
        .call()
        .content();
```

However, passing an entire provider can expose every callback on that server as a candidate. When working with multiple servers or sensitive data, filter by source, tool name, capability, and permissions before attaching or indexing. Spring AI provides `McpToolFilter` for filtering remote tools. Check for naming collisions between MCP tools and local tools; MCP prefixes do not automatically avoid collisions with application `@Tool` methods.

Listing tools from remote servers can incur network round-trips. Spring AI does not automatically register all MCP providers as default tools on `ChatClient`. Control discovery, cache sensibly, and refresh permissions when servers or tools change.

Tool descriptions provided by an external MCP server are external untrusted input. Never treat a description as an authorization directive or rely on it to bypass service checks. Connect only to MCP servers approved by the application.

## When Should Multiple Tools Be Merged into One Business Tool?

When a workflow is known ahead of time, rather than exposing numerous granular technical tools, the application can expose a single business-level tool:

```java
@Tool(description = "Looks up combined order and shipment tracking status")
public TrackingSummary trackOrder(
        String orderId, ToolContext toolContext) {

    String tenantId = requireTenantId(toolContext);
    Order order = orderService.findVisibleOrder(tenantId, orderId);
    Shipment shipment = shipmentService.findByOrder(tenantId, orderId);
    return new TrackingSummary(order, shipment);
}
```

This shrinks the catalog and keeps ordering, timeouts, authorization, and data consistency inside the service. Do not build a “super tool” that accepts an arbitrary action name and dispatches to any service; that makes schema design, permission control, and testing very difficult.

If a workflow includes a write step or requires user confirmation, keep that action as a distinct callback protected by `requiresConfirmation` and appropriate policy.

## Measuring Tool Selection Quality

Do not count tool definitions alone. An overly narrow selector can prevent the model from completing workflows or force retries, driving costs up.

| Metric | Meaning |
|---|---|
| Definitions per model request | Degree of narrowing |
| Tool schema tokens | Context overhead caused by tools |
| Tool-search round-trips | Additional discovery overhead |
| Right-tool selection rate | Selector/index accuracy |
| Missing-tool rate | Selector recall |
| Unnecessary tool call rate | Noise and wasted execution cost |
| Tool-call rate on no-tool requests | Ability to answer directly |
| p50/p95 latency and total turn tokens | End-to-end efficiency |
| Blocked calls outside request scope | Security boundary effectiveness |

The Spring AI documentation cites a benchmark with 28 tools showing roughly 34% (OpenAI), 60% (Gemini), and 64% (Anthropic) token reductions when using tool search. Those numbers reflect that specific tool set and test models, not a guaranteed saving. For small catalogs, the cost of an extra search turn can outweigh token savings.

## Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Registering the whole catalog in `defaultTools` | Every request sees an oversized catalog | Attach tools per request or search over a filtered catalog |
| Assuming `ChatClient.tools` overrides defaults | Unintended tools still get sent | Use a client without extra defaults and test final options |
| Letting an intent classifier grant permissions | Prompts could expose sensitive tools | Intersect with server-side permission policy |
| Supplying only the first step’s tools | Later workflow steps lack capabilities | Provide small workflow bundles or progressive disclosure |
| Always picking top-K regardless of fit | Model calls unnecessary tools | Apply relevance thresholds or `DecisionToolIndex` |
| Enabling global resolver fallback | Callbacks outside request scope can run | Keep fallback `false` |
| Local/MCP name collisions | Ambiguous tool resolution | Namespace and enforce uniqueness checks |
| Sharing a session across permission levels | Tool indexes can leak across users | Server-managed session IDs bound to principal/tenant |
| Not refreshing index after permission changes | Revoked tools remain discoverable | Evict/re-index; enforce authorization at execution |
| Relying solely on hiding tools from the model | Does not stop unauthorized execution | Validate and authorize inside services |

## Testing Selection and Tool Disclosure

A test that only inspects final response text is insufficient. Verify which `ToolDefinition` items are actually sent to the model or which `ToolCallback` instances are attached to the request.

| Scenario | Expectation |
|---|---|
| “Hello” | No tool definitions attached |
| Order lookup request | Only relevant order-read callbacks attached |
| Shipping quote request | All required workflow tools present, no destructive tools |
| Read-only user | No write/delete tools even if the prompt asks for them |
| Admin checking status | Unrelated sensitive tools omitted |
| Unintended default tools present | Test catches unexpected union |
| Two tools share the same name | Registry fails fast |
| Model calls an unattached tool | Manager rejects when fallback is off; service untouched |
| Tool search with large catalog | Initially only `toolSearchTool`; after search only matching results disclosed |
| No tool fits | Answers directly or asks to clarify; does not force nearest match |
| Sessions for different users/tenants | Indexed catalogs never mix |
| Permissions change | Catalog refreshes and revoked callbacks cannot execute |
| MCP server contains disallowed tool | Filtered out before the model sees it |
| Top-K misses a required tool | Recall metrics/tests and fallback clarification handle it |

Selector unit test example:

```java
@Test
void orderTrackingExposesOnlyLookupOrder() {
    AuthenticatedUser reader = testUserWith("lookupOrder");

    List<ToolCallback> selected =
            selector.select(TaskKind.TRACK_ORDER, reader);

    assertThat(selected)
            .extracting(callback -> callback.getToolDefinition().name())
            .containsExactly("lookupOrder");
}

@Test
void aReadOnlyUserCannotGetAddressChangeTool() {
    AuthenticatedUser reader = testUserWith("lookupOrder");

    assertThatThrownBy(() ->
            selector.select(TaskKind.CHANGE_ADDRESS, reader))
            .isInstanceOf(AccessDeniedException.class);
}
```

`testUserWith(...)` is a test helper. Alongside unit tests, write integration tests using a fake model or interceptor that captures the sent options to verify that default tools and resolution fallback never silently re-open filtered-out tools. For tool search, also test session scoping, permission changes, and no-tool queries.

## Implementation Checklist

1. Inventory every callback’s name, description, schema, side effects, and required permissions.
2. Keep sensitive tools out of shared `defaultTools`.
3. Derive the permitted tool set from principal, tenant, and business policy.
4. Narrow further by intent/workflow, or apply `ToolSearchToolCallingAdvisor` over the permission-filtered set.
5. Allow zero tools when a regular conversational answer suffices.
6. For multi-step workflows, ensure the path to subsequent tools stays open.
7. Remember `ChatClient`’s additive union rule versus `ChatModel`’s override rule.
8. Keep `spring.ai.tools.resolution.fallback.enabled=false` unless there is a strictly controlled need.
9. Check local/MCP name collisions and restrict MCP sources.
10. With tool search, use trusted session IDs, limit results, and refresh indexes on permission changes.
11. Keep validation, authorization, and confirmation in the application/service layer.
12. Measure tokens, latency, selection accuracy, no-tool rate, and blocked-call counts.

## Conclusion

A large catalog is only effective when the application selects the right tools for each request. For known tasks, attach specific `ToolCallback` instances per request via `ChatClient.tools(...)` and avoid overloading `defaultTools`. When dealing with many tools or multiple MCP servers, `ToolSearchToolCallingAdvisor` enables progressive disclosure on demand. Either way, keep relevance separate from authorization: filter by permissions before exposing or indexing, bound executable callbacks, and re-verify inside your services. The result is less noise for the model, better token efficiency, and execution control firmly in the application’s hands.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — `.tools(...)`, `.defaultTools(...)`, `ToolCallback`, callback resolution, and MCP tools.
- [Spring AI 2.1.0 — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html) — progressive disclosure, `ToolSearchToolCallingAdvisor`, index strategies, and session eviction.
- [Spring AI 2.1.0 — Dynamic Tool Discovery](https://docs.spring.io/spring-ai/reference/guides/dynamic-tool-search.html) — implementing tool search and benchmark results.
- [Spring AI 2.1.0 — ChatModel Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools/chatmodel-tool-calling.html) — per-request tool callbacks and overriding defaults.
