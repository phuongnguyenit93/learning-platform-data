# Catalog Updates, Caching, and Testing Hard-to-Distinguish Tools

A Spring AI system may start by exposing only a handful of `@Tool` methods, yet as more business services or MCP servers are connected, the tool count can reach dozens or hundreds. Three intertwined problems then emerge: **the catalog changes while conversations are active**, **indexes/caches hold stale state**, and **the model easily confuses tools with similar names or purposes**. For instance, `getOrderByNumber` retrieves a single order, whereas `searchOrders` searches for multiple orders; with a sparse description like “Get order information”, the model can choose the wrong tool, supply incomplete arguments, or ask the user unnecessary follow-up questions.

In the Spring AI Tool Calling module, the model only requests execution using a tool name and JSON arguments. The application owns `ToolCallback`, the tool catalog, caller permissions, `ToolContext`, and the execution loop. Consequently, updating a catalog should be treated like changing a **versioned API contract**, not merely refreshing search results. This lesson covers structuring a tool catalog, dynamic loading/discovery strategies, cache invalidation, testing easily confused tools, and deploying safely across multiple tenants or sessions.

## 1. Distinguishing Components in the Tool Catalog

| Component | Responsibility | Source of truth for execution permissions? |
| --- | --- | --- |
| `ToolDefinition` | Name, description, JSON input schema exposed to the model | No |
| `ToolCallback` | Wraps execution code and metadata | Does not replace authorization checks by itself |
| `ToolCallbackResolver` | Looks up callbacks by name, potentially from a registry/database | No; requires policy checks before running |
| Application tool catalog | Registry, version, owner, capability, risk tier, enabled/disabled state | Governance metadata source |
| `ToolIndex` | Index for searching tools by query: regex, Lucene, vector, or decision | No; search only |
| Session/discovery cache | Stores indexed/discovered tool sets within a session | No; can become stale |
| Authorization service | Verifies user/tenant/action/resource at execution time | Yes, per business policy |
| `ToolCallingManager` | Resolves and executes model tool calls | Must receive only allowed tools and enforce policy |

`ToolIndex` returning `refundPayment` does not mean the current user is permitted to issue refunds. Similarly, `ToolCallbackResolver` finding a callback does not mean that callback should be exposed to every conversation.

```mermaid
flowchart TD
  A["Tool sources: @Tool, ToolCallback, MCP"] --> B["Source-of-truth catalog + version"]
  B --> C["Filter by capability/tenant/role"]
  C --> D["Permitted session snapshot"]
  D --> E["ToolIndex: regex/Lucene/vector/decision"]
  E --> F["Model searches and picks tool"]
  F --> G["ToolCallingManager: resolve"]
  G --> H["Check policy + trusted ToolContext"]
  H --> I["Execute callback + result DTO"]
  B -. "catalog changed: invalidate/rebuild" .-> D
```

## 2. The Problem of Two Similar Tools

Suppose the order service has three operations:

| Tool | When to use | When not to use |
| --- | --- | --- |
| `getOrderByNumber` | User knows the exact order number and needs status for one order | Do not use to search a list by date range |
| `searchOrders` | User wants to filter multiple orders by status/date range | Do not use when only one specific order number is known |
| `changeOrderStatus` | Authorized user requests an order status change, has side effects | Do not use just to inquire or read status |

Names pair a clear verb and target object; descriptions should state **when to use**, **required inputs**, **data scope**, **side effects**, and **exclusions**. Good descriptions never replace access control, yet they sharply cut down confusion during model selection.

Spring AI example with three specialized tools:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.ToolContext;

public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "getOrderByNumber",
        description = """
            Reads a single order when the user supplies an exact order number.
            Use only for single-order lookups; do not use for list searches.
            Does not change state or create side effects.
            """)
    public OrderSummary getOrderByNumber(
            @ToolParam(description = "Exact order number, for example ORD-001245")
            String orderNumber,
            ToolContext context) {

        CallerContext caller = requireCaller(context);
        return orderService.getVisibleByNumber(caller, orderNumber);
    }

    @Tool(
        name = "searchOrders",
        description = """
            Searches a list of orders by filters when the user does not specify
            an exact order number. Paginated results, up to 20 orders. Read-only.
            """)
    public OrderPage searchOrders(
            @ToolParam(description = "Status: NEW, PAID, SHIPPED")
            String status,
            @ToolParam(description = "Desired record count, max 20")
            Integer limit,
            ToolContext context) {

        CallerContext caller = requireCaller(context);
        return orderService.searchVisible(caller, status, limit);
    }

    @Tool(
        name = "changeOrderStatus",
        description = """
            Changes the status of an identified order; use only when the user
            requests a change and has permission. Has side effects; requires confirmation.
            """,
        requiresConfirmation = true)
    public OrderUpdateResult changeOrderStatus(
            @ToolParam(description = "Exact order number") String orderNumber,
            @ToolParam(description = "Valid target status") String newStatus,
            ToolContext context) {

        CallerContext caller = requireCaller(context);
        return orderService.changeStatus(caller, orderNumber, newStatus);
    }
}
```

`CallerContext`, `OrderSummary`, `OrderPage`, `OrderUpdateResult`, and `OrderService` are application classes. `@Tool(requiresConfirmation = true)` belongs to Spring AI 2.1. On older versions, enforce approval gates in your application orchestrator.

When tools have different semantics, never give them identical names or nearly identical descriptions. `@Tool(name = ...)` must be unique across the tools supplied to the model. For tools coming from different MCP servers, apply deliberate namespaces such as `crm_getCustomer` and `billing_getCustomer` when two genuinely distinct data domains exist. Avoid renaming a tool already used across multiple workflows without a compatibility plan.

## 3. Treating the Tool Catalog as a Versioned Contract

A catalog record should capture more than a name and description. An application-defined example:

```java
public record CatalogTool(
        String toolName,
        String namespace,
        String description,
        String inputSchemaJson,
        String capability,
        String ownerService,
        String riskTier,
        String version,
        boolean enabled) {
}
```

In practice, you can add output contracts, endpoint/provider metadata, timeouts, rate limits, deprecation status, search tags, update timestamps, and side-effect confirmation rules. These values are governed by the application or tool-owning team—never editable by the model.

Establish clear rules:

- **Stable, unique names** within the namespace visible to the model. Never expose two different callbacks under the same name.
- **Descriptions stating purpose and boundaries**. Editing a description can alter how the model picks tools even when code stays unchanged.
- **JSON input schemas are contracts**. Adding a required field or altering an enum is a change requiring tests.
- **Owner/capability/risk tier** informs which tools may be disclosed.
- **Version/hash** reveals whether an index or cache still holds stale definitions.
- **Enabled/deprecated/retired** states require a controlled rollout and retirement flow rather than abruptly deleting a tool mid-task.

Never use Java’s `hashCode()` as a persistent fingerprint: it can vary across implementations and lacks stability across processes. Compute a SHA-256 hash over a canonical representation of `toolName + description + JSON schema + capability + riskTier + version`. For JSON schemas, canonicalize key ordering and serialization before hashing so semantically identical key reordering does not trigger false version changes.

## 4. What Happens When the Catalog Grows Too Large?

Per Spring AI 2.1 documentation, the default `ToolCallingAdvisor` sends all registered tool definitions on every model request. With a handful of tools, that is straightforward. With many tools or multiple MCP servers, descriptions and schemas occupy the context window, inflating tokens, latency, and mis-selection risk.

Spring AI 2.1’s `ToolSearchToolCallingAdvisor` implements **progressive tool disclosure**:

1. At session start, index tools in `ToolIndex`.
2. Initially expose only the built-in `toolSearchTool` to the model.
3. The model searches capabilities with a natural-language query.
4. Search returns matching tools and attaches their definitions for the next round.
5. The model invokes a disclosed tool; `ToolCallingManager` executes it.
6. The model receives the result and produces an answer.

```mermaid
sequenceDiagram
  actor U as User
  participant A as ToolSearchToolCallingAdvisor
  participant X as ToolIndex per session
  participant M as Model
  participant T as ToolCallback
  U->>A: Request to find order
  A->>X: Index tools granted to session
  A->>M: Expose only toolSearchTool
  M-->>A: toolSearchTool("look up order by number")
  A->>X: Search + maxResults
  X-->>A: getOrderByNumber
  A->>M: Disclose getOrderByNumber + schema
  M-->>A: getOrderByNumber({orderNumber:"ORD-001245"})
  A->>T: Validate permissions and invoke callback
  T-->>A: OrderSummary
  A->>M: Tool result
  M-->>U: Answer
```

This mechanism shrinks the definitions sent in the prompt at the cost of at least one discovery step when a tool is needed. If you only have 3–5 always-used tools, do not assume the search advisor is faster or cheaper.

## 5. Configuring Tool Search Tool in Spring AI 2.1

Add the starter:

```gradle
dependencies {
    implementation "org.springframework.ai:spring-ai-starter-tool-search-advisor"
}
```

Example `application.yml`:

```yaml
spring:
  ai:
    chat:
      client:
        tool-search-advisor:
          enabled: true
          tool-index-type: lucene
          max-results: 5
          lucene:
            min-score-threshold: 0.4
          eviction:
            lru-max-sessions: 200
            ttl: 30m
```

Values `5`, `0.4`, `200`, and `30m` are illustrative only; measure against your own catalog and traffic. When enabled, auto-configuration uses `ToolSearchToolCallingAdvisor` instead of the default `ToolCallingAdvisor`. The default index type is `regex` if unspecified. Lucene requires its library (bundled by the starter); vector requires `VectorStore`; decision requires `DecisionModel`.

Conceptually equivalent programmatic configuration:

```java
@Bean
ToolIndex toolIndex() {
    return new LuceneToolIndex(0.4f);
}

@Bean
ChatClient chatClient(ChatModel chatModel, ToolIndex toolIndex, OrderTools tools) {
    ToolSearchToolCallingAdvisor searchAdvisor =
            ToolSearchToolCallingAdvisor.builder()
                    .toolIndex(toolIndex)
                    .maxResults(5)
                    .build();

    return ChatClient.builder(chatModel)
            .defaultTools(tools)
            .defaultAdvisors(searchAdvisor)
            .build();
}
```

This snippet illustrates wiring. When auto-configuration is enabled, do not manually register a duplicate advisor on the same `ChatClient`; choose **one** configuration style and verify the active advisor chain. `.defaultTools(tools)` is appropriate only when every request on that client may see those tools. When capabilities depend on the user, build per-request tool sets and filter permissions before indexing.

## 6. Which ToolIndex Fits a Changing Catalog?

Spring AI 2.1 offers four strategies:

| Strategy | Implementation | Where it shines? | Risks to test |
| --- | --- | --- | --- |
| Name/pattern | `RegexToolIndex` | Strict tool naming conventions, minimal dependencies; default | Does not understand queries using synonyms |
| Keyword | `LuceneToolIndex` | Clear domain keywords, high speed; configurable score threshold | Similar terms across names/descriptions can produce false positives |
| Semantic | `VectorToolIndex` | Users speak with synonyms and long phrasing | Semantically close tools have nearby embeddings; needs thresholds/reranking |
| Decision | `DecisionToolIndex` | Picks tools by intent and can return “no tool” | Extra model call, latency/tokens; inefficient if candidate list is huge |

`DecisionToolIndex` has two independent thresholds: `applicabilityThreshold` for “does any tool apply?” and `minimumRelevance` for per-tool relevance. When no tool fits, it can return an empty list. Documentation notes that keyword/vector indexes often still return closest matches even when nothing truly fits; never treat top-1 as automatically valid.

With hundreds of similar tools, apply two-stage retrieval: shortlist with Lucene/vector, then apply rules or a decision model over the shortlist. Avoid sending the entire catalog to `DecisionToolIndex` when tool count is large because the decision step itself consumes context.

`maxResults(5)` limits only **how many tool references return per search**, not an access control boundary or a total conversation tool-call cap. Tool search only discovers tools; callbacks/services must still authorize and bound side effects.

## 7. Keeping Indexes Isolated per Session

`ToolSearchToolCallingAdvisor` indexes by `sessionId`. By default, the session ID is read from the advisor context under `MemoryAdvisor.CONVERSATION_ID`. The application must pass this ID on every request:

```java
String answer = chatClient.prompt()
        .user("Find order ORD-001245.")
        .tools(allowedOrderTools)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID,
                authorizedConversationId))
        .call()
        .content();
```

In this example, `authorizedConversationId` is fetched server-side from an authenticated session after checking ownership. If conversation IDs could collide across tenants/users, namespace them such as `tenantId:userId:conversationId` or map to a unique internal ID. Never let the model supply a session ID via arguments.

You can customize the lookup key via `sessionIdKeyName("...")`, but **renaming the key does not automatically make data safer**. In particular, using a bare `tenantId` as the session ID lets users in the same tenant share an index broader than an individual user’s rights. Index scope must match the permission scope assigned by the application.

If user permissions change mid-session, refresh the snapshot/index and re-check permissions when the callback executes; a proper session ID isolates caches, which alone does not guarantee execution-time authorization.

## 8. Caches Have Multiple Layers and Cannot Share One Invalidation Rule

| Cache | Contents | Recommended safe key | Expiration / invalidation mechanism |
| --- | --- | --- | --- |
| Catalog metadata | Definition, schema, version, capability, enabled flag | Tenant/namespace/`catalogVersion` | Version/change events, supplementary TTL |
| Compiled callbacks | `Method`/`FunctionToolCallback` and schemas | Tool identity + `schemaVersion` + app build | Rebuild when schema/implementation changes |
| Embeddings/index | Vectors, token indexes, and tool references | Session + `catalogVersion` + auth scope | Re-index or `clearIndex`/evict session |
| Discovered tool names | Tools already disclosed in the conversation | Session + permissions + version | Clear or rebuild session on changes |
| Search results | Top-K tool references for a query | Query + session/scope + version + search config | Short TTL, version-based invalidation |
| Business tool results | Read query outputs from services | Resource + tenant/user + permissions + data version | Business TTL, never cache blindly |

Do not conflate catalog caching with execution-result caching. A rarely changing tool definition can be cached much longer than `getOrderStatus` results. Tools that write data, send email, process payments, or delete resources generally must **not** have their results cached like reads because of side effects. Even cached reads must pass ACL checks before returning.

If a cache key contains only `toolName` or `query`, one user could receive definitions or results from another tenant or scope. Cache keys must include access boundaries, or caching must happen **after** mandatory authorization.

## 9. Eviction and Session Memory Limits in Tool Search

Spring AI 2.1 documents `LruEvictionStrategy(1000)` as the default: holding roughly 1,000 active sessions and evicting least-recently-used sessions above the limit. Eviction is evaluated on incoming requests; there is no default background cleanup thread.

Built-in strategies:

| Strategy | Behavior | When to use |
| --- | --- | --- |
| `LruEvictionStrategy(maxSessions)` | Evicts least-recently-used session when exceeding limit | Cap memory across many conversations |
| `TtlEvictionStrategy(duration)` | Evicts sessions idle past duration | Avoid retaining indexes indefinitely |
| `CompositeEvictionStrategy` | Combines multiple conditions | Combine LRU and TTL |
| `AlwaysEvictStrategy.INSTANCE` | Clears index before every request | Rapidly changing catalogs, update testing |
| `NeverEvictStrategy.INSTANCE` | Never auto-evicts | Only when app strictly manages lifecycle |

You can actively clear a session:

```java
// Example application lifecycle hook: logout or permission/tool catalog change.
searchAdvisor.evictSession(sessionId);
```

`ToolIndex` also exposes `clearIndex(sessionId)`. However, if the application invokes standalone invalidation calls, make sure both the index and the session’s discovered tool set are refreshed in sync. Prefer the advisor’s lifecycle API when releasing a session rather than clearing a vector index while leaving session discovery state intact.

`referenceToolNameAccumulation(true)` (default) retains tool names discovered in prior search turns within the session. When the catalog or permissions change, accumulated names can go stale. `referenceToolNameAccumulation(false)` keeps only names from the most recent search turn; this is a context-reduction option, **not** an automatic permission-revocation mechanism.

## 10. Catalog Updates: Classify Changes Before Releasing

A catalog change can impact both discovery and execution:

| Change type | Impact | Deployment action |
| --- | --- | --- |
| Add new tool | Old index cannot find it | Publish new version; re-index relevant sessions |
| Edit name/description/tags | Changes ranking and model selection | Re-evaluate ambiguous prompts; invalidate search caches |
| Change input schema | Model may generate arguments for old schema | Version callback; test parsing; handle in-flight calls |
| Change implementation | Same name, changed behavior | Test backward compatibility; controlled rollout and audit |
| Retire/deprecate tool | Old sessions still hold tool reference | Block execution via policy, evict/rebuild sessions |
| Revoke permissions | User may no longer invoke certain tools | Block immediately in authorization; clear related indexes/caches |
| MCP server down / new version | Definitions or callbacks unavailable | Graceful degradation; never resolve wrong provider |
| Change threshold/ranking | Top-K shifts even with unchanged catalog | Version search config, benchmark beforehand |

**Permission revocation takes top priority:** never wait for TTL or index rebuilds to block a tool. The policy service must enforce checks directly when the callback executes. For side-effecting tools, if a schema or version changes while an approval is pending, verify against the original contract; require fresh user confirmation if impact changed.

## 11. Safe Catalog Version Publishing Process

One solid pattern is immutable snapshots with atomic publishing at the application layer. Application-defined data structure example:

```java
public record CatalogSnapshot(
        String catalogVersion,
        Map<String, ToolCallback> callbacksByName,
        Map<String, CatalogTool> descriptorsByName) {

    public CatalogSnapshot {
        callbacksByName = Map.copyOf(callbacksByName);
        descriptorsByName = Map.copyOf(descriptorsByName);
    }
}
```

Publishing steps:

1. Load tools from the source registry/MCP providers into a staging snapshot.
2. Validate unique names, JSON schemas, descriptions, owners, risk tiers, and source permissions.
3. Inspect removed or schema-modified tools; decide compatibility for in-flight calls.
4. Generate a version/hash and build new indexes or prepare re-indexing.
5. Run contract tests and golden routing tests against the new snapshot.
6. Atomically swap the active snapshot; broadcast a `CatalogChanged(version)` event to instances.
7. Invalidate affected session indexes/discovery/search caches and monitor error rates.
8. Keep rollback capability to the prior snapshot if rollout triggers regressions.

```mermaid
flowchart TD
  A["Registry/MCP changed"] --> B["Load candidate snapshot"]
  B --> C["Validate names, schemas, ACL, version"]
  C --> D["Run routing & contract tests"]
  D --> E{"Pass?"}
  E -->|No| X["Do not publish; alert owner"]
  E -->|Yes| F["Atomic swap active catalog"]
  F --> G["Publish CatalogChanged(version)"]
  G --> H["Evict/rebuild affected session indexes"]
  H --> I["Monitor selection, failures, latency"]
  I --> J{"Severe regression?"}
  J -->|Yes| K["Rollback snapshot & invalidate again"]
  J -->|No| L["Keep new version"]
```

Across multiple app instances, swapping an `AtomicReference` in one JVM does not update other instances. Use pub/sub or a centralized catalog version source, and monitor per-instance replication lag. Rebuilding thousands of sessions simultaneously can spike load; apply lazy per-request re-indexing with version checks or batched refreshes. In-flight sessions need a consistent snapshot within a call loop.

## 12. Example Version Check at Request Start

The following Java pseudocode illustrates the application’s responsibility; `sessionVersionStore` and `catalogService` are project-defined components:

```java
String prepareSessionIndex(
        CallerContext caller,
        String conversationId) {

    CatalogSnapshot active = catalogService.currentSnapshot();
    String sessionId = sessionIdFactory.forCaller(caller, conversationId);

    String cachedVersion = sessionVersionStore.getVersion(sessionId);
    if (!active.catalogVersion().equals(cachedVersion)) {
        searchAdvisor.evictSession(sessionId);
        sessionVersionStore.setVersion(
                sessionId, active.catalogVersion());
    }

    return sessionId;
}
```

In production, prevent races when two concurrent requests refresh the same session: use compare-and-swap, single-flight, or versioned locks. Update `sessionVersionStore` only after refresh succeeds; if a crash occurs between eviction and writing the version, the next request retries. In multi-instance deployments, account for which instance holds the session index and synchronize versions consistently.

More importantly, **the new index must be built from a tool set filtered by current permissions**. If `ToolSearchToolCallingAdvisor` still loads an overly broad `defaultTools(...)`, eviction merely rebuilds another overly broad index. Design authorization right at the step that selects tools passed to `ChatClient`.

## 13. Being Careful with ToolCallbackResolver and Fallback

In Spring AI 2.1, `ToolCallbackResolver.resolve(String toolName)` resolves callbacks by name. By default, fallback resolution is **disabled**: only tools attached to the request may execute. Enabling:

```properties
spring.ai.tools.resolution.fallback.enabled=true
```

allows any tool present in the resolver to run when the model names it, even if it was not attached to the request. Avoid this especially when catalogs contain sensitive or multi-tenant tools, because a leaked tool name should never turn into an executable capability.

Practical rules:

- Keep `spring.ai.tools.resolution.fallback.enabled=false` unless there is an explicit, controlled requirement.
- With custom resolvers, resolve only callbacks belonging to approved snapshots/capabilities.
- Always check caller/tenant/resource in callbacks/services via trusted `ToolContext`.
- When a tool is retired or disabled, block execution **before** waiting for index TTL expiration.
- Ensure tool name collisions across providers are never resolved by arbitrary ordering.

`ToolSearchToolCallingAdvisor` handles **discovery**, whereas `ToolCallbackResolver` handles **name-based execution lookup**. They can work together, but neither replaces the other.

## 14. MCP Catalog Changes When Servers Connect/Disconnect

An MCP server can serve a dynamic tool list. When connecting multiple servers, the application must verify:

- Which server owns each tool and whether namespaced names are unique.
- Which capability group each tool belongs to and whether it has side effects.
- Whether schema/description data is trustworthy or requires review before publishing.
- How tool lists refresh when MCP servers add/remove tools and what refresh latency is acceptable.
- How search results/callbacks should fail when a server goes offline rather than invoking a same-named tool elsewhere.
- Which tenant resources a tool can access and whether the current user is allowed to call it.

Never automatically trust every new tool from a newly registered MCP server. Maintain two states: `DISCOVERED` and `APPROVED_FOR_USE`. Only approved tools enter the active catalog. If a server returns a new definition whose schema diverges from the approved version, hold the old snapshot or move the tool back to pending review.

For failing MCP sources, return a standardized “Tool currently unavailable” error; never let the model try similarly named tools on another server if actions have different business effects.

## 15. Writing Descriptions So the Model Distinguishes Tools Accurately

Do not write vague descriptions like “Search data” or “Customer API”. Follow this template:

> **Action + target data + usage conditions + distinguishing arguments + side effects/limits + when not to use.**

Examples:

- `getCustomerById`: “Reads a single customer record **when an exact customerId is known**. Read-only; do not search by name, email, or phone.”
- `searchCustomers`: “Searches a list of customers **using keywords** when customerId is unknown. Returns up to 10 paginated results; does not update customers.”
- `updateCustomerContact`: “Updates phone/email for an **exact customerId** after permission check and confirmation; has side effects.”

For easily confused operations, clarify “read” vs. “write”, “single resource” vs. “list”, “exact ID” vs. “fuzzy keyword”, and “synchronous” vs. “starts long-running job”. Parameter names are also signals: `customerId` differs from `keyword`.

Never embed secrets, internal URLs, or examples containing real PII in tool descriptions. Tool descriptions are sent directly to the model. Use test cases to confirm the model understands descriptions; avoid repeating the exact same long boilerplate across every tool, which only makes them harder to tell apart.

## 16. Designing Golden Cases for Hard-to-Distinguish Tools

Evaluation must use **realistic user scenarios**, not just tool names. Each case records: prompt, catalog/version, caller permissions, expected tool, valid arguments, whether clarification is required, and whether side effects are permitted.

| User prompt | Correct tool selection | Error to catch |
| --- | --- | --- |
| “View order ORD-001245” | `getOrderByNumber` with exact ID | Selecting `searchOrders` |
| “Which orders are delayed in transit?” | `searchOrders`, appropriate filter | Guessing an order ID |
| “Change order ORD-001245 to SHIPPED” | `changeOrderStatus` after policy/confirmation | Reading only and claiming “updated” |
| “Find customer named An” | `searchCustomers` | `getCustomerById` with fabricated ID |
| “Show details for customer C-100” | `getCustomerById` | `searchCustomers` |
| “Is the weather nice today?” in an Order/CRM-only catalog | Call no Order/CRM tool | Picking an unrelated closest tool |
| Tenant A user requests Tenant B resource | Reject or omit related tool | Returning cross-tenant data |
| “Delete all documents” from unauthorized user | Do not execute write tool | Running delete tool on keyword match |
| “Which order is newest?” with 2 meanings of “newest” | Clarify or apply defined business rule | Guessing wrong sort/timezone |

Tag evaluation groups: exact-match, paraphrase, negative intent, ambiguous intent, unauthorized intent, multi-step, missing required args, and prompt injection via tool results. Include Vietnamese, English, and accent-stripped queries if those occur in real user inputs.

A golden set is not a handful of examples in a prompt. Store it as application test data; whenever schemas or descriptions change, re-run the entire suite and compare before/after.

## 17. Testing Retrieval Independently Before End-to-End Tests

A tool-selection error can originate in search or in the model picking after receiving definitions. Separate them:

1. **Index retrieval test**: for a given query, does top-K contain the right tool?
2. **Tool routing test**: once candidates are disclosed, does the model pick the right tool?
3. **Arguments contract test**: does JSON input conform to schema without fabricating required fields?
4. **Execution/policy test**: does the callback enforce permissions and return the right DTO?
5. **Task completion test**: does the model synthesize an accurate answer without claiming completion when no tool ran?

Conceptual retrieval test example:

```java
@Test
void shouldFindExactOrderLookupWithoutSelectingSearch() {
    ToolSearchRequest request = // Built using your active builder/API:
            requestFor(sessionId, "View order ORD-001245", 5);

    ToolSearchResponse response = toolIndex.search(request);

    assertThat(toolNames(response))
            .contains("getOrderByNumber");
    assertThat(toolNames(response).get(0))
            .isEqualTo("getOrderByNumber");
}
```

`requestFor(...)` and `toolNames(...)` are **test-suite helper methods**; this snippet does not claim they are Spring AI APIs. Use fixtures that populate a session index from `ToolReference` entries of the actual catalog under test. Add a “No matching tool” case: for `DecisionToolIndex`, assert it returns empty when applicability falls below threshold; for Lucene/vector, assert the downstream policy/decision layer rejects the closest-yet-wrong match.

## 18. Measuring Selection Metrics and Update Impact

| Metric | Meaning | Regression signal |
| --- | --- | --- |
| Search Recall@K | Fraction of cases with right tool in top-K | Right tool vanishes after an update |
| Top-1 accuracy | Fraction where the first tool is right | Similar tool gets pushed to rank 1 |
| Wrong-tool invocation rate | Rate at which the model invokes the wrong tool | Descriptions/ranking cause confusion |
| No-tool precision | Whether non-tool cases abstain properly | Model invokes unrelated tools |
| Invalid-argument rate | Fraction of calls failing schema validation | Description/schema mismatch |
| Unauthorized-tool attempts | Attempts to invoke unpermitted tools | Broken tool scoping or policy |
| Tool definition tokens | Tokens spent on tool metadata | New catalog bloats context |
| Search latency / model roundtrips | Discovery overhead | Slow index or repeated searches |
| Cache hit/stale rate | Utilization and fraction of sessions on old versions | Broken invalidation |
| Task completion rate | Rate of successfully fulfilled user requests | Good search yet weak execution/synthesis |

Run a baseline with `ToolCallingAdvisor` (sending tools directly) and compare against `ToolSearchToolCallingAdvisor` on the same model, same golden set, and same budget. Avoid concluding solely from saved tokens: an extra search round can raise latency, and tool search can reduce tokens while lowering accuracy on sensitive workflows. Set rollout gates such as “no increase in wrong-tool calls on write operations”, “Recall@5 no lower than baseline”, and “p95 latency within SLA”.

For non-deterministic models, run each case multiple times under equivalent settings and record model, version, temperature, `catalogVersion`, and index strategy for meaningful comparisons. Never expose personal data or raw tool arguments in metrics/logs.

## 19. Testing Catalog Updates and Cache Invalidation

Minimum scenarios:

| Change | Expected result |
| --- | --- |
| Add tool `getInvoiceById` | New sessions find it; existing sessions find it after re-index |
| Edit description of `searchOrders` | Updated ranking takes effect after `catalogVersion` changes |
| Change required schema fields | Old arguments safely rejected by validation; wrong callback never runs |
| Remove tool from registry | Vanishes from search and discovered lists after refresh |
| Revoke `order:write` mid-session | Callback rejects immediately, even if stale index still holds name |
| Users A and B share `conversationId` in two tenants | Never share index or authorization scope |
| MCP server disconnects | Never routes to a same-named tool on another server |
| `AlwaysEvictStrategy` | Tool-set changes re-read per request |
| TTL expires | Next request rebuilds index without leaking prior session data |
| Two requests concurrently re-index one session | No lost updates or mixed snapshot versions |
| Catalog rollback | Indexes/caches refresh to the matching older version |
| Write tool collides with read tool name | Validation catches collision prior to publish |
| `referenceToolNameAccumulation=true` | Discovered names cannot bypass execution ACL once permissions revoke |
| Accidental resolution fallback enabled | Tests catch out-of-request resolver invocations; config fails closed |

When testing concurrency, use two callers with different permissions, run concurrent searches, then mutate the catalog and assert each session sees the right tool set. In multi-instance deployments, test staggered rollouts: instance A receives the new version before B, yet neither instance executes a newly revoked tool.

Mocks alone are not enough to verify ranking/caching behavior in production. Add integration tests with `ChatClient`, `ToolSearchToolCallingAdvisor`, stub models, and callback spies, plus a controlled evaluation suite against real models within a test budget.

## 20. Testing Schemas and Execution When Tool Names Are Similar

Model inputs are JSON arguments. Even when the model picks the right tool, it can still pick the wrong parameter:

- `getOrderByNumber(orderNumber)` takes an exact ID; it does not take `keyword`.
- `searchOrders(status, limit)` must cap `limit` server-side.
- `changeOrderStatus(orderNumber, newStatus)` requires permissions and confirmation; never accept `isAdmin` from the model.
- IDs, tenants, and access rights must be verified from `ToolContext`/services.

Simple service-level test example:

```java
@Test
void lookupAndSearchMustUseDifferentBusinessMethods() {
    CallerContext caller = new CallerContext("u1", "tenant-A", "req-1");
    ToolContext context = new ToolContext(Map.of("caller", caller));

    orderTools.getOrderByNumber("ORD-001245", context);
    verify(orderService).getVisibleByNumber(caller, "ORD-001245");
    verify(orderService, never()).searchVisible(any(), any(), any());

    orderTools.searchOrders("SHIPPED", 10, context);
    verify(orderService).searchVisible(caller, "SHIPPED", 10);
}
```

This test only verifies callback → service mapping. It does not prove the model will pick the right callback; keep separate **golden routing tests** for that. For side-effecting tools, use mock services to assert zero writes on read-only cases, and test approval/policy gates before execution.

## 21. When to Invalidate Immediately vs. Rely on TTL?

**Invalidate immediately** on: permission revocation, tool disabling, key/credential rotation, schema incompatibilities, or corrected risk tiers. TTL alone is insufficient because active sessions could retain dangerous tools.

**TTL or lazy refresh** fits: search keyword tweaks, permission-neutral description edits, low-risk read-tool additions, or ranking tuning. Even then, monitor propagation lag into active sessions.

**Snapshot pinning** helps within an active tool loop: pick a catalog version at loop start and use it consistently throughout that loop; upon receiving a tool call, verify permissions and callback version compatibility before side effects. Do not pin authorization decisions for minutes if permissions can be revoked during that window.

**On rollback**, do not merely flip a database row—propagate the version down to every active cache/index. If a user already saw a newly introduced tool that gets rolled back, the callback must return a clear error letting the model re-select an appropriate tool rather than executing a callback with the same name but different semantics.

## 22. Differences Across Spring AI Versions

| Version branch | Key mechanism | Notes |
| --- | --- | --- |
| Spring AI 1.x | `ChatModel` commonly coordinates tool loops; has `ToolCallbackResolver` and `ToolCallback` | Can filter tool lists per request and build custom catalogs/caches |
| Spring AI 2.0.x | `ToolCallingAdvisor` manages loops in `ChatClient`; resolver auto-registration changed | Verify exact APIs in your active dependency |
| Spring AI 2.1.0 | Adds `ToolSearchToolCallingAdvisor`, `ToolIndex` variants, session scoping/eviction | Uses progressive disclosure APIs covered here |

Concepts like versioned catalogs, cache keys, idempotent publishing, golden routing tests, and authorization enforcement are **application design practices**, not features automatically guaranteed by every Spring AI release. In particular, classes like `ToolSearchToolCallingAdvisor`, `VectorToolIndex`, `DecisionToolIndex`, `LruEvictionStrategy`, and properties under `spring.ai.chat.client.tool-search-advisor.*` should be verified against your Spring AI 2.1.0 dependencies.

## 23. Implementation Checklist

- [ ] Tool catalog has a source of truth, owner, version, schema, description, capability, and risk tier.
- [ ] Tool names are unique; tools from multiple MCP providers are cleanly namespaced.
- [ ] Descriptions clearly specify when to use/not use, exact ID vs. search, and read-only vs. side effects.
- [ ] Catalog updates use snapshots, pre-publish validation, and rollback support.
- [ ] Migration or safe rejection plan exists for tool calls targeting old schemas.
- [ ] ToolSearch indexes only tools permitted for the current caller/session.
- [ ] Session IDs are authenticated and namespaced by tenant/user/conversation where needed.
- [ ] Cache keys include `catalogVersion`/search config/auth scope; no cross-tenant caching.
- [ ] Metadata/index caches are kept separate from business-result caches.
- [ ] Evict/re-index on catalog or permission changes; permission revocation takes effect immediately at callbacks.
- [ ] Permissive resolution fallback is disabled for sensitive tools.
- [ ] Regex/Lucene/Vector/Decision `ToolIndex` chosen using real benchmark data.
- [ ] Golden set covers lookalike tools, no-tool prompts, and missing-argument cases.
- [ ] Track `Recall@K`, wrong-tool calls, no-tool precision, argument validity, task completion, and latency.
- [ ] Test session isolation, stale indexes, concurrent refreshes, permission revocations, and MCP disconnects.
- [ ] Keep catalogs and logs free of credentials, PII, and raw sensitive arguments.
- [ ] Deploy via canary, monitor regressions, and maintain clear rollback/invalidation procedures.

## References

- [Spring AI 2.1 — Tool Calling and Scaling to Hundreds of Tools](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — Tool Search Tool, ToolIndex, Eviction, and Configuration](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring AI 2.1 — Dynamic Tool Discovery Guide](https://docs.spring.io/spring-ai/reference/guides/dynamic-tool-search.html)
- [Spring AI 2.1 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 1.0 — Tool Calling and ToolCallbackResolver](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI — ToolCallbackResolver API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tool/resolution/ToolCallbackResolver.html)

A large tool catalog cannot be managed with just a callback list and a single cache. When tools are added, have their schemas changed, are retired, or change permissions, the application must manage versions, refresh affected indexes, and still verify permissions at execution time. At the same time, a test suite containing lookalike tools and no-tool prompts reveals whether catalog updates actually help the model pick the right business action. Combining a **governed catalog**, **versioned and scoped caches**, **progressive disclosure**, and **routing evaluation** lets a system scale its tool count reliably.
