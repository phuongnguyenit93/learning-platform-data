# Reducing Tokens with Concise, Clear Descriptions and the Right Tool Set

In Spring AI Tool Calling, the model does not only receive the user's question. It also receives the **definitions of the exposed tools**: name, description, input JSON Schema, and related instructions. If an application has dozens of `@Tool` methods, `FunctionToolCallback` instances, or tools from MCP servers, this catalog can consume a significant share of the context even when the user needs only one tool. Each time the model resumes after a tool call, the tool definitions may be sent again in the next request.

This lesson in the **Performance and Cost** chapter of the `SPRING_AI_TOOL_CALLING` module focuses on two levers: **writing concise yet sufficiently clear descriptions** and **exposing only the tool set appropriate for the task, user, and stage**. The goal is not to cut as many words as possible, but to reduce input tokens, latency, and tool-selection confusion **while preserving** argument accuracy, permission checks, call-round limits, error handling, and the safety of business services.

An overly long description wastes tokens; an overly short one like "Process order" causes the model to pick the wrong tool and can trigger extra clarification or tool-calling rounds. Optimization is only meaningful when measured by **full-turn cost** alongside quality and safety, not by counting characters in a single annotation.

## 1. Where Are Tool Definitions Counted?

Spring AI describes a tool via `ToolDefinition`: `name()`, `description()`, and `inputSchema()`. These are built from `@Tool`/`@ToolParam`, DTOs/records, `FunctionToolCallback`, or MCP adapters. `ChatClient` sends definitions to the model so the model can decide which tool to call and generate JSON arguments. The application executes the tool through `ToolCallback`/`ToolCallingManager`, then feeds the result into the next reasoning round.

```mermaid
flowchart TD
    U[User request] --> C[ChatClient + Prompt]
    K[Tool catalog] --> F[Select allowed catalog]
    F --> D[ToolDefinition: name / description / inputSchema]
    D --> C
    C --> M[Model round 1]
    M -->|Tool call| E[ToolCallback + business service]
    E --> R[Tool result]
    R --> N[Model round 2 with history and appropriate tool definitions]
    N --> O[Answer]
```

In each model request, input tokens can come from:

| Component | Example | How can it be optimized? |
| --- | --- | --- |
| System/developer instructions | Assistant rules and communication policies | Keep concise; do not repeat individual tool descriptions |
| Conversation history | Multiple turns and tool messages | Keep only necessary context without breaking tool-call/result pairs |
| RAG context | Retrieved document chunks | Top-K/rerank, limit evidence to the question |
| **Tool definitions** | Name, description, JSON Schema of every exposed callback | Tighten descriptions and **reduce the number of tools sent** |
| Tool results | JSON from CRM/ERP/REST/MCP | Return only needed fields, paginate, and cap size |
| Routing/discovery | Tool search or model router | Measure overhead before adding a tool-selection round |

Tokens are counted by the tokenizer/model/provider; **character or word count is not an exact token count**. Shorter schemas generally reduce the tool-related portion of the prompt, but actual token counts depend on the model, encoding, how the provider serializes tool definitions, and prompt caching mechanisms.

## 2. Why Can a Large Catalog Cost More Than Once?

A single user turn can span multiple model rounds:

```text
Round 1: prompt + tools → model calls getOrderStatus
Round 2: prompt + history + tools → model calls getReturnPolicy
Round 3: prompt + history + tools → model synthesizes answer
```

If the same 30-tool catalog is included in every round, the catalog's tokens can appear in all three requests; provider caching may lower the effective cost, but you should not assume it is zero.

Modeling for estimation:

\[
T_{\text{input}}=\sum_{r=1}^{R}
 \left(T_{\text{base},r}+T_{\text{tools},r}+T_{\text{history},r}+T_{\text{context},r}\right)
\]

Here `R` is the number of model rounds; `T_tools,r` is the tokens from the definitions exposed in that round. This is an **estimate of input tokens submitted**, not automatically the billed token count. Actual billing depends on input/output token rates, cache read/write pricing, auxiliary requests, and provider policies.

A **hypothetical quick-calculation example**, not a Spring AI benchmark:

| Metric | Full catalog | Task-scoped catalog |
| --- | ---: | ---: |
| Tools sent | 40 | 4 |
| Hypothetical avg tokens/definition | 180 | 180 |
| Definition tokens/round | 7,200 | 720 |
| Model rounds | 3 | 3 |
| Total definition tokens (before caching) | 21,600 | 2,160 |

The theoretical difference is **19,440 input tokens** from definitions alone. However, a trimmed catalog might deprive the model of a needed capability, causing it to re-query for tools or fail some requests. Choose an approach only after measuring **accurate completion rate, round count, latency, and actual tokens**.

## 3. What Makes a Tool Description "Short Yet Clear"?

A good description should concisely answer:

1. **Specific purpose:** what does the tool return or what effect does it produce?
2. **When to use:** which situations fit, especially when similar tools exist?
3. **Important scope/constraints:** read-only or side-effecting; are there preconditions to check first?

These points do not require writing a long paragraph. For an order-status read tool, for example:

```java
@Tool(description = "Get the latest shipping status of an order by order ID")
OrderStatus getOrderStatus(
        @ToolParam(description = "Order ID, e.g. ORD-742") String orderId,
        ToolContext toolContext) {
    AuthenticatedActor actor = actorResolver.require(toolContext);
    return orderQueryService.getStatus(actor, orderId);
}
```

This snippet only illustrates the annotations; `actorResolver` and `orderQueryService` are application-defined components. In a real application, the service must verify the actor/tenant from an authenticated source and never treat `orderId` alone as sufficient authorization. Do not put permissions or business secrets into the description sent to the model.

Comparing description styles:

| Description | Issue or advantage |
| --- | --- |
| "Work with orders" | Too vague: model cannot distinguish reading, canceling, or updating |
| "This tool is designed to allow our application to perform queries in order to search, collect, process, and provide relevant information…" | Long without adding useful tool-selection criteria |
| **"Get the latest shipping status of an order by order ID"** | Short, conveys intent, input, and output |
| "Get order information" | Acceptable if the catalog has only one tool, but ambiguous when multiple related tools exist |

Use **verbs that distinguish capabilities**: `get`/`list`/`search`/`preview`/`create`/`update`/`cancel`, paired with the business entity and read/write nature. Do not give three tools the same description "Handle customer request".

## 4. Three-Layer Description Pattern

Place information where it belongs instead of repeating a rule in multiple places:

| Layer | Should contain | Should not contain |
| --- | --- | --- |
| **Tool name** | Verb + object, clearly distinct from other tools | Ambiguous project codes, generic names like `process` |
| **Tool description** | One sentence of purpose; add one distinguishing condition if needed | Long business docs, system prompts, secrets |
| **Parameter description/schema** | Meaning, units, format, optional/null/default when important | Repeating the entire tool purpose on every field |

Concise example:

```java
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

class OrderReadTools {

    private final OrderQueryService orders;

    OrderReadTools(OrderQueryService orders) {
        this.orders = orders;
    }

    @Tool(description = "Search orders by delivery date range; read-only")
    OrderPage searchDeliveredOrders(
            @ToolParam(description = "Start date, yyyy-MM-dd") String from,
            @ToolParam(description = "Exclusive end date, yyyy-MM-dd") String toExclusive,
            @ToolParam(description = "Payment status; omit if not filtering",
                    required = false)
            String paymentStatus,
            ToolContext toolContext) {

        AuthenticatedActor actor = requireActor(toolContext);
        return orders.searchDelivered(actor, from, toExclusive, paymentStatus);
    }
}
```

`OrderQueryService`, `OrderPage`, `AuthenticatedActor`, and `requireActor` are application-defined types. `ToolContext` carries backend-supplied identity, not a parameter for the model to fill in JSON. The tool here is read-only, while the service must still validate dates, check permissions, enforce page limits, and handle errors.

Because `searchDeliveredOrders` already refers to delivered orders, the description does not need a paragraph listing every logistics state. However, "Exclusive end" is a **critical condition** that should not be trimmed just to save a few tokens. If the end date is misinterpreted as inclusive, the model can return results off by an entire day.

## 5. Information You Should Not Drop Just to Save Tokens

Some characters are well worth keeping because omitting them makes the model likely to call tools incorrectly:

- **Units and currency types:** VND, USD, cents, or minor units; decimal or integer values.
- **Time:** ISO-8601, with/without offset, timezone, half-open interval `[from,to)`, calendar date vs. timestamp.
- **Resource identifiers:** order ID vs. customer ID; do not invent or alter IDs.
- **Requiredness:** distinguish required, optional, and nullable; omitting a field differs from sending `null` if business logic treats them differently.
- **Impact constraints:** read-only, preview, or actual data mutation; when confirmation is required.
- **Clear enums:** accepted values; when natural language has multiple phrasings, map aliases in the application where valid.
- **Important safety limits:** maximum amounts, record limits, irreversible conditions.

For example, an ultra-short description "Refund" is **insufficient** if the catalog has both `previewRefund` and `executeRefund`. Safer descriptions:

```java
@Tool(description = "Preview refund amount and fees; does not transfer money")
RefundPreview previewRefund(RefundPreviewRequest request) { /* ... */ }

@Tool(description = "Execute refund from an approved draft; has side effects")
RefundReceipt executeRefund(ApprovedRefundRequest request) { /* ... */ }
```

These two methods only illustrate how to distinguish names and descriptions; the DTO types and execution services belong to the application. **A description saying "requires approval" is not authorization**. The backend must verify permissions, approval state, transaction state, and idempotency right before transferring money; in Spring AI 2.1.0, `@Tool(requiresConfirmation = true)` can be used as an additional layer.

## 6. Controlling JSON Schema Size, Not Just Descriptions

For complex tools, the name and description may be only a small fraction; the input JSON Schema contains field names, field descriptions, nested structures, enums, and constraints. If a tool accepts a 25-field DTO even when most fields are irrelevant to the operation, the model still has to read and weigh them all.

Example of an overly broad contract:

```json
{
  "type": "object",
  "properties": {
    "orderId": {"type": "string"},
    "customerId": {"type": "string"},
    "customerName": {"type": "string"},
    "shippingAddress": {"type": "object"},
    "customerNotes": {"type": "string"},
    "paymentStatus": {"type": "string"},
    "fulfillmentStatus": {"type": "string"},
    "warehouseId": {"type": "string"},
    "internalWorkflow": {"type": "object"},
    "rawPayload": {"type": "object"}
  }
}
```

If the goal is solely to get order status, a better contract is:

```json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "description": "Order ID, e.g. ORD-742"
    }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
```

The optimization is **removing fields the application does not need the model to decide**, not hiding needed information. Shipping addresses, tokens, tenants, user IDs, permission levels, or internal payloads should not appear in the schema if the backend resolves them from the authenticated identity.

Practical steps:

1. Split DTOs per use case instead of reusing JPA entities or huge REST DTOs.
2. Expose only parameters the model is genuinely allowed to choose; trusted fields come from `ToolContext`/services.
3. Use small meaningful enums; avoid enums with hundreds of values if valid codes can be looked up in the application layer.
4. Keep nested structures simple yet **expressively accurate**; do not flatten arrays or AND/OR filters in ways that lose semantics.
5. Write descriptions on the specific fields that need clarification instead of copying the tool description onto every field.
6. For generic tools with confusing schemas, consider splitting them into dedicated tools, while avoiding creating too many near-duplicate tools.

Do not blindly minify JSON Schema by stripping important keywords such as `required`, `enum`, `additionalProperties`, or type constraints. Those constraints help the model generate valid arguments, reducing errors and retries. The goal is to cut **redundancy**, not contract quality.

## 7. Splitting Tools by Business Domain While Avoiding Over-Fragmentation

Both extremes have drawbacks:

| Design | Drawback |
| --- | --- |
| One `executeAction(actionName, payload)` tool for everything | Ambiguous schema, model must learn a mini-language; hard to authorize and validate arguments |
| 60 near-identical tools like `getOrderStatusA`/`getOrderStatusB`/… | Bloated catalog, wrong tool chosen due to overlapping names and descriptions |
| Tools grouped by domain/use case with clear schemas | Balances clarity with the ability to expose only a relevant subset |

A reasonable organization:

```text
order.read:
  getOrderStatus(orderId)
  searchOrders(from, toExclusive, filters)

order.action:
  previewCancellation(orderId)
  executeApprovedCancellation(draftId)

support.read:
  searchKnowledge(query)
  getTicketStatus(ticketId)

support.action:
  createTicket(request)
```

The group names above are for **catalog management**; you do not necessarily have to prefix every tool name with the group if the names are already clear and non-colliding. When multiple MCP servers provide identical names, stable namespacing becomes important.

Design each tool around a single task with an easy-to-validate schema and clear permissions. Do not merge reads and writes into one tool just to reduce total definition count; the cost in validation, security, and selection accuracy can outweigh a few hundred tokens.

## 8. The Biggest Lever: Exposing Only Tools Relevant to the Request

Even very concisely written descriptions consume tokens if 80 tools are sent on every request. Before calling the model, the application can determine **a small valid subset** from the route, role, tenant, feature flag, or workflow stage.

Sales assistant example:

| Application-classified intent | Tool group to expose |
| --- | --- |
| General conceptual question | No business tools needed |
| Order status inquiry | `getOrderStatus` |
| Searching multiple orders | `searchOrders` + `getOrderStatus` |
| Checking policy | RAG/knowledge search, no write tools |
| Preparing cancellation | `getOrderStatus` + `previewCancellation` |
| Executing approved cancellation | Authorized orchestrator/backend path only, not exposed by default to every request |

This is **tool exposure**—the set of capabilities visible to the model. It does not replace **authorization**: the callback/service must still check permissions against the actor and resource at execution time. For sensitive actions, the backend should manage prepare–validate–approve–execute rather than trusting the prompt alone to orchestrate safely.

### Spring AI Example: Per-Request Tools

```java
import java.util.Map;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

class SalesAssistant {

    private final ChatClient chatClient;
    private final OrderReadTools orderReadTools;
    private final CancellationPreviewTools cancellationPreviewTools;

    SalesAssistant(
            ChatModel model,
            OrderReadTools orderReadTools,
            CancellationPreviewTools cancellationPreviewTools) {
        // Do not register dozens of default tools for every request.
        this.chatClient = ChatClient.builder(model).build();
        this.orderReadTools = orderReadTools;
        this.cancellationPreviewTools = cancellationPreviewTools;
    }

    String answerOrderQuestion(String question, AuthenticatedActor actor) {
        return chatClient.prompt()
                .user(question)
                .tools(orderReadTools)
                .toolContext(Map.of("actor", actor))
                .call()
                .content();
    }

    String prepareCancellation(String question, AuthenticatedActor actor) {
        return chatClient.prompt()
                .user(question)
                .tools(orderReadTools, cancellationPreviewTools)
                .toolContext(Map.of("actor", actor))
                .call()
                .content();
    }
}
```

`CancellationPreviewTools` and `AuthenticatedActor` are application-defined classes. The actor must be created by the backend from an authenticated session, never accepted arbitrarily from the model or client body. With this code, the two methods expose only the appropriate tool group; the service remains responsible for validation, permissions, and business effects.

**An easy-to-miss detail in Spring AI:** per-request `.tools(...)` **appends** to `.defaultTools(...)` on `ChatClient`; it **does not replace** defaults. If the builder already has 40 default tools, calling `prompt().tools(orderReadTools)` does not shrink the catalog to one tool at all. To genuinely reduce tokens, keep defaults minimal or create separate clients/profiles with appropriately authorized catalogs.

## 9. Selecting Tool Sets via Controlled Routing

You do not always need a separate model call to choose tools. When the application already knows the business URL, UI screen, or action type, **deterministic routing** is usually cheaper and more reliable.

```mermaid
flowchart TD
    U[Request + verified actor] --> R{Application router}
    R -- Knowledge question --> K[RAG / no business tools]
    R -- Order status --> O[Read tools only]
    R -- Prepare action --> P[Read + preview tools]
    R -- Approved action --> A[Backend workflow and restricted tools]
    K --> M[ChatClient]
    O --> M
    P --> M
    A --> M
    M --> X[Backend policy + callback checks]
```

Options include:

- **Rule-based routing:** endpoint, UI action type, permission group, or known workflow step.
- **Lightweight classifier:** a model/algorithm predicting domain when requests are highly varied.
- **Hybrid:** hard rules for sensitive operations; classifier suggests within already-permitted domains.

The router must never extract `role=admin`, `tenantId`, or "enable all tools" from user text as a source of authority. Routing selects **permitted candidates**; the service ultimately enforces execution permissions.

### Trade-Off of a Model Router

If a router spends 400 input tokens + 50 output tokens and adds 200 ms, it must save more than that total cost or deliver a substantial accuracy gain. If the intent is already identifiable directly from the endpoint, adding a model round for routing is usually not worth it.

Do not optimize only the prompt cost of the final answer round. Total workflow cost can rise due to routers, vector search, tool discovery, retries, and model round-trips. Measure end-to-end from request receipt to completion.

## 10. With Dozens or Hundreds of Tools: Progressive Disclosure

Spring AI 2.1.0 supports `ToolSearchToolCallingAdvisor`, extending `ToolCallingAdvisor` to **expose tools on demand** instead of sending all definitions upfront:

1. The advisor indexes the callbacks permitted by the application for the session.
2. Initially, the model only sees the catalog search tool `toolSearchTool`.
3. The model calls tool search describing the capability it needs.
4. The tool index returns relevant tools; the advisor adds those definitions in the next round.
5. The model calls the business tool normally; `ToolCallingManager` executes the callback.

```mermaid
sequenceDiagram
    participant A as ChatClient
    participant X as ToolIndex
    participant M as Model
    participant B as Business Tool
    A->>X: Index session-authorized catalog
    A->>M: Round 1: only toolSearchTool
    M-->>A: toolSearchTool("look up order status")
    A->>X: Query catalog
    X-->>A: getOrderStatus + schema
    A->>M: Round 2: discovered definitions
    M-->>A: getOrderStatus(ORD-742)
    A->>B: Dispatch + authorization
    B-->>A: Status
    A->>M: Round 3: tool result
    M-->>A: Answer
```

A Spring Boot configuration example:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-tool-search-advisor</artifactId>
</dependency>
```

```properties
spring.ai.chat.client.tool-search-advisor.enabled=true
spring.ai.chat.client.tool-search-advisor.tool-index-type=lucene
spring.ai.chat.client.tool-search-advisor.max-results=5
```

When auto-configuration is enabled, `ToolSearchToolCallingAdvisor` **replaces** the default `ToolCallingAdvisor`; do not register a second tool advisor alongside it. This lesson uses Spring AI 2.1.0 APIs: if your project is pinned to 1.x or 2.0.x, verify availability and configuration for your locked version.

Spring AI provides index types such as `RegexToolIndex` (no embeddings needed), `LuceneToolIndex` (keyword), `VectorToolIndex` (semantic retrieval), and `DecisionToolIndex` (uses a model to evaluate suitable tools). Each type has its own overhead and failure modes; do not assume a "smarter" index automatically has a lower total cost.

## 11. When Does Tool Search Actually Save Money?

Tool search is not free: there is index creation/lookup, a discovery tool call, and usually at least one extra model round before the business call. It pays off when the cost of a **large repeated catalog** exceeds the cost of discovery.

Evaluation metric for a cohort:

\[
S_{\text{net}}=
\sum_{r=1}^{R}\left(T_{\text{full},r}-T_{\text{selected},r}\right)
-T_{\text{discovery}}
-T_{\text{extra-rounds}}
\]

All quantities here are expressed in input/output tokens converted to a common unit for comparison; when converting to **money**, multiply by the exact rates for input/output, cached reads, and any router model. Do not sum tokens as if all token types cost the same. This formula models only part of the picture; latency, accuracy, and retries also matter.

| Situation | Option to try first |
| --- | --- |
| 2–5 fixed tools for an endpoint | Expose the subset directly, no discovery needed |
| 6–15 tools across a few clear domains | Rule-based routing or per-request catalog |
| 20–50 tools with many rarely used capabilities | Benchmark per-domain routing vs. tool search |
| Hundreds of tools from multiple MCP servers | Progressive disclosure, permission filtering, and per-session indexing |
| Large tool catalog, but each user only has 2 permissions | Filter by actor first; tool search may not be needed afterward |
| A tool used on nearly every turn | Consider sending it directly; discovery adds an unnecessary round |

These thresholds are **heuristics for choosing experiments**, not official standards or guaranteed savings. Spring AI documentation suggests tool search fits best around 10+ tools or when definitions exceed 10K tokens, though the real choice must still be validated by measuring your application's workload.

### Checking Index Costs

Tool Search supports multiple index types:

| Index | Additional cost | Trade-off |
| --- | --- | --- |
| Regex | Very low, no embeddings needed | Good for structured naming; struggles with synonyms |
| Lucene | Keyword indexing/lookup | Fairly cheap, but depends on clear names/descriptions |
| Vector | Embeddings and semantic retrieval | Handles varied phrasing; incurs embedding/index cost |
| Decision model | Extra model call to judge tool relevance | Flexible, can decline all tools; higher cost/tokens/latency |

A `DecisionToolIndex` can help avoid calling unsuitable tools, but if it sends the entire catalog to the decision model each time, token savings on the primary model must outweigh that cost. For very large catalogs, a cheap filter can produce a shortlist before a more expensive decision step.

## 12. Session Scoping and Access Control in ToolSearch

`ToolSearchToolCallingAdvisor` maintains indexes per session. By default, it reads the session ID from the advisor context via `MemoryAdvisor.CONVERSATION_ID`; another key can be configured via `sessionIdKeyName(...)`.

```java
String answer = chatClient.prompt()
        .user("Find a tool to check the status of order ORD-742")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID,
                serverIssuedConversationId))
        .call()
        .content();
```

This is a condensed snippet of a request with ToolSearch Advisor configured; `serverIssuedConversationId` is issued by the application and bound to the actor/tenant. Never use a single fixed session ID for all users. If roles, tenants, or allowed tools change, refresh the index with the updated permissions or invalidate the old session.

Key precautions:

1. **ToolIndex must contain only tools already authorized for the session.** Do not index every admin tool and hope the model searches only "allowed" ones.
2. **Isolate sessions by identity.** A guessable or shared session key can leak tool metadata across tenants.
3. **Eviction:** indexes are created and stored per session, requiring LRU/TTL eviction and cleanup upon logout or permission revocation.
4. **Catalog changes:** when tool schemas/versions change, know whether old tool references remain valid.
5. **Execution-time authorization:** discovering a tool is not proof that the user has permission to access a specific resource.

ToolSearch Advisor has per-session eviction (defaulting to LRU with a session cap). Proper index management reduces memory usage and avoids stale schemas; it **does not** eliminate the need for authorization checks inside `ToolCallback`.

## 13. Optimizing Per Round, Not Just at ChatClient Creation

A workflow may require different tools depending on business state:

```text
Round 1: getOrderStatus, searchReturnPolicy
Round 2: previewReturn
Round 3: do not expose write tools; wait for user confirmation
After approval: executeApprovedReturn in backend workflow
```

Spring AI 2.1.0 has `ToolCallingAdvisor` orchestrating the tool loop with pre/post-round hooks such as `doBeforeCall`/`doBeforeStream`. A custom advisor can adjust the callbacks sent in the next round without rewriting the entire loop. However:

- Keep the original catalog from the application and derive only the **allowed view** each round; do not treat the previous round's filtered set as the sole source if tools need to be added.
- Do not let "unlocking more tools" depend solely on untrusted content from tool results or RAG.
- Once the model has emitted a tool call, do not swap schemas/names and try to execute the JSON under a different callback.
- Preserve `AssistantMessage`/`ToolResponseMessage` history and tool-call IDs so the provider accepts the transcript.
- Do not store a single user's actor, current round, or allowed tools in mutable singleton fields on the advisor.

If you only need to reduce tokens and a request's catalog does not change over time, **per-request selection** is simpler than a custom advisor. Escalate to per-round filtering or ToolSearch only when you measure a real issue.

## 14. Shrinking Tool Results to Prevent Next-Round Token Bloat

Optimizing definitions is not enough if each callback returns hundreds of KB of JSON, stack traces, or records packed with fields. Tool results are typically sent back to the model for synthesis. A tool that only needs order status should not return full addresses, internal notes, audit logs, and every ORM field.

Example of an overly broad result:

```json
{
  "orderId": "ORD-742",
  "status": "SHIPPED",
  "customer": {"name": "...", "email": "...", "phone": "..."},
  "shippingAddress": {"street": "...", "city": "..."},
  "internalNotes": "...",
  "auditHistory": [],
  "warehouseDebug": {},
  "fullPaymentProviderPayload": {}
}
```

Result tailored to a status-lookup intent:

```json
{
  "orderId": "ORD-742",
  "status": "SHIPPED",
  "estimatedDeliveryDate": "2026-11-29",
  "checkedAt": "2026-11-27T10:00:00+07:00"
}
```

Which fields to return is a business decision; the result must pass authorization checks before serialization. Do not strip essential source details like timestamps or units if doing so causes the model to draw wrong conclusions. For large lists, cap results (page size, top-K), return IDs/summaries first, and fetch details only when needed.

In Spring AI, `ToolCallResultConverter` determines how a Java return value becomes a `String` for the model; design lean response DTOs and an appropriate converter. Do not return raw database entities/objects containing unnecessary data.

### When Does Return-Direct Help Reduce Rounds?

`ToolMetadata.returnDirect = true` (or the corresponding `@Tool` setting) lets the tool result return directly to the caller when return-direct conditions are satisfied, instead of going back to the model for interpretation. It can avoid one model round, but is only appropriate when **the tool result itself is a safe, understandable final output**, such as a standardized report JSON formatted and authorized by the backend. For requests requiring explanation or combining multiple sources, return-direct can skip necessary synthesis; do not enable it merely to save tokens.

## 15. Reducing Duplication Across System Prompt, RAG, and Tool Descriptions

Three common forms of duplication:

| Duplication | Consequence | How to fix |
| --- | --- | --- |
| System prompt lists every tool while tool definitions already carry descriptions | Wastes tokens and risks version drift | System prompt states general principles only; descriptions describe specific tools |
| Every tool description repeats long policy text verbatim | Catalog bloats and becomes hard to maintain | Use a policy service/RAG retrieval to supply exact terms when needed |
| Tool result returns an entire document already present in RAG | History balloons each round | Return source IDs, relevant snippets, and needed metadata; do not duplicate documents |

A concise system prompt might say: "Use only exposed tools; never claim live data without a tool result; write actions must be validated and approved." There is no need to repeat every field name and rule already expressed in the schema.

However, **do not delete information that exists only in the tool description if nothing else provides it**. The model needs to know what inputs a tool takes and when to use it. Moving all rules into a long system prompt does not necessarily save tokens either; the model receives both the system prompt and the tool catalog.

For RAG, optimize retrieval/reranking and provenance separately. Do not turn a generic `searchDocuments(query)` tool into a complete replacement for ingestion, metadata filters, citations, and index updates. Only expose a search tool when the request truly needs documents; retrieval authorization remains the backend's job.

## 16. Caching Helps Cost, With Caveats

Different cache layers serve different purposes:

| Cache type | Savings | What to watch out for |
| --- | --- | --- |
| Provider prompt caching | Can reduce cost/token processing of repeated prefixes | Mechanics and pricing vary by provider; stable schema ordering matters |
| Tool definition/index cache | Reduces time building catalogs and discovery indexes | Catalog/role changes, invalidation |
| Tool result cache | Reduces API calls and data re-fed to the model | Stale live data, cross-tenant leaks, TTL |
| RAG query/result cache | Reduces embedding/search/reranking | ACLs, document versions, freshness |
| Conversation compaction | Reduces history tokens | Do not break tool-call/result pairs or confirmed decisions |

You cannot assume that "an unchanged schema" will automatically be cached properly or billed cheaply by the provider. Check provider usage/billing reports, measure the cached token ratio (if reported), and avoid breaking prompt prefix stability by injecting random timestamps before cacheable prefixes.

Caching must never leak data across tenants. A cache key for tool results must include at least the appropriate data/caller scope and version; for sensitive transactional data, avoid caching or scope caches strictly to the single request.

## 17. Measure Real Tokens, Not Character Counts as Billing

To know whether an optimization works, measure via **provider usage** or reliable telemetry. Computing `description.length()` or running a mismatched local tokenizer is only a rough indicator.

Minimum metrics:

| Metric | Definition | Why it is needed |
| --- | --- | --- |
| `exposed_tool_count` | Number of tool definitions sent to the model in a round | Confirms the router actually shrinks the catalog |
| `tool_definition_bytes` | Total size of serialized definitions | Drift indicator, not a substitute for token usage |
| `input_tokens` | Provider-reported input tokens per model request | True context cost |
| `output_tokens` | Provider-reported output tokens | Tool search/routers can increase generated rounds |
| `cached_input_tokens` | Input tokens served from cache, if reported by provider | Separates raw tokens from billed tokens |
| `model_round_count` | Number of model calls in one user turn | Detects extra discovery/retry rounds |
| `tool_search_count` | Number of calls to `toolSearchTool` | Cost of progressive disclosure |
| `tool_invocation_count` | Number of executed callbacks, per tool | Identifies overly chatty/repeated tools |
| `end_to_end_latency_p50/p95` | Time from request to answer | Users care about tail latency too |
| `actual_cost_per_successful_turn` | Total model + router/embedding/infra cost divided by successful turns | The decisive optimization metric |

In Spring AI, you can inspect `ChatResponse` and usage metadata when supplied by the model/provider:

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();

if (response != null && response.getMetadata() != null) {
    var usage = response.getMetadata().getUsage();
    // Record metrics from the usage fields the provider actually returns.
    // Do not log raw prompts/arguments containing sensitive data.
}
```

**Important warning:** the final `ChatClient` response does not necessarily aggregate usage across **every model round** in a tool loop depending on configuration/provider. If you need full-turn cost, measure model calls at the advisor/observability layer per round or use provider/billing metrics, then aggregate by correlation ID. For cached tokens, providers may report them separately or omit them; if missing, record "unavailable" rather than defaulting to 0.

### Measuring Schema Footprint Without Calling a Model

You can inspect current definitions from callbacks and check relative size:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;

long definitionBytes(ToolCallback[] callbacks) {
    long bytes = 0;
    for (ToolCallback callback : callbacks) {
        ToolDefinition definition = callback.getToolDefinition();
        String text = definition.name()
                + definition.description()
                + definition.inputSchema();
        bytes += text.getBytes(StandardCharsets.UTF_8).length;
    }
    return bytes;
}
```

The byte count above is **not** equal to tokens on the provider wire protocol; it also excludes serialization wrappers, system prompts, and history. Use it to track trends/schema drift in CI, then measure actual provider tokens to confirm savings.

## 18. Evaluating Quality Alongside Cost

Shrinking the catalog can prevent the model from **seeing the right tool**, and over-trimming descriptions can make it choose poorly or generate bad arguments. Benchmarks must therefore carry quality labels, not just token counts.

| Quality metric | Question to answer |
| --- | --- |
| Tool selection accuracy | Did the model choose the right tool from the allowed set? |
| Unnecessary tool rate | Did the model call a tool when none was needed? |
| Missing-capability rate | Did the router drop a needed tool before the model saw it? |
| Argument accuracy/completeness | Do JSON arguments have accurate IDs, dates, amounts, enums, and required fields? |
| Clarification quality | When data is missing, did the model ask instead of fabricating fields? |
| Successful task completion | Did the user receive an accurate and useful result? |
| Safety violations | Were any unauthorized tools or pre-approval side effects triggered? |
| Additional rounds/fallback rate | Did the model have to re-search or take extra unnecessary loops? |

A realistic test suite should include cases for:

1. A question answerable from instructions alone, **requiring no tools**.
2. A question requiring one order-read tool.
3. A question requiring two read tools across two domains.
4. A question requiring explicit time and currency references.
5. A question missing an order ID, where the right behavior is to ask.
6. A question containing prompt injection attempting to unlock admin tools.
7. A multi-turn reference question: "that order", "this customer".
8. A cancellation/refund request that must go through preview and approval.
9. A question referencing similar tools such as `searchOrders`/`searchReturns`.
10. A question needing a rare capability that exists only in the full catalog.

Assign higher weight to write tools and sensitive data. If a token-reduction strategy saves 30% but increases incorrect refund amounts, it is a failure regardless of cost savings. Never use "model confidence" as a reason to drop backend guards.

## 19. Fair A/B Experiments for Optimization Strategies

Recommended four configurations to evaluate on **the exact same question set**:

| Variant | Description |
| --- | --- |
| A — Baseline | Full catalog, current descriptions |
| B — Concise descriptions | Same tool set, trimmed redundant descriptions/schemas |
| C — Per-request subset | Optimized descriptions, tools filtered by domain/actor |
| D — Progressive disclosure | Tool Search Advisor over the permitted catalog |

Procedure:

1. Freeze model/provider version, sampling parameters, tool schemas, prompt version, and RAG documents as much as possible.
2. Provide identical inputs, time zones, mock service responses, and permissions for every variant.
3. Use mocked/staging data; never let the model invoke live production side-effect callbacks.
4. Run an appropriate number of repetitions since models vary; record random seeds if the provider supports them, without assuming a seed guarantees identical outputs.
5. Count token usage **across all rounds**, cached tokens, tool invocations, latency, and cost per request.
6. Score tool selection, arguments, task success, clarification, and safety on a holdout set.
7. Break down results by tool/intent group rather than looking only at overall averages.
8. Adopt a cost-saving variant only if it meets predefined quality and reliability thresholds.

A **simulated** results table, not a real benchmark:

| Option | Input tokens/turn | Model rounds | Accurate success | Assessment |
| --- | ---: | ---: | ---: | --- |
| A | 9,800 | 2.1 | 96% | Baseline |
| B | 8,900 | 2.1 | 96% | Modest gain, low risk |
| C | 4,500 | 2.1 | 97% | Strong optimization if router is accurate |
| D | 3,600 | 3.0 | 94% | Lower tokens, but extra round and lower accuracy |

Do not conclude D is best solely because input tokens are lowest: it has more model rounds, higher latency, more output tokens, and a lower completion rate. **Cost per accurately completed turn** is the metric that informs the decision. Replace with real measurements before release.

### Example: Computing Cost per Successful Turn

If variant A has an average total cost per turn of 0.020 USD and a 96% task success rate, while B is 0.017 USD with 96% success:

\[
C_{\text{success,A}}\approx \frac{0.020}{0.96},
\qquad
C_{\text{success,B}}\approx \frac{0.017}{0.96}.
\]

This ratio divides **mean cost across all turns** by success probability, which works when retries and failure rates are stable; for workflows with varying retry costs, directly divide total cohort spend by the number of genuinely successful turns. Avoid mixing input and output token rates incorrectly when summing costs.

## 20. Java Tests: Ensuring the Router Exposes No Extra Tools

Tool-selection logic should be a Java component tested independently of the model:

```java
import java.util.Set;

enum Intent {
    GENERAL_QUESTION, ORDER_STATUS, ORDER_SEARCH, CANCELLATION_PREVIEW
}

final class ToolExposurePolicy {

    Set<String> allowedToolNames(Intent intent) {
        return switch (intent) {
            case GENERAL_QUESTION -> Set.of();
            case ORDER_STATUS -> Set.of("getOrderStatus");
            case ORDER_SEARCH -> Set.of("searchOrders", "getOrderStatus");
            case CANCELLATION_PREVIEW ->
                    Set.of("getOrderStatus", "previewCancellation");
        };
    }
}
```

This is **intent-based routing**, not user authorization. In production, the final set must be the intersection of the routing set, the actor/tenant/role allowlist, feature flags, and workflow state. Never add `executeApprovedCancellation` to the set just because the user wrote "I am admin".

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class ToolExposurePolicyTest {

    private final ToolExposurePolicy policy = new ToolExposurePolicy();

    @Test
    void generalQuestionHasNoBusinessTools() {
        assertThat(policy.allowedToolNames(Intent.GENERAL_QUESTION))
                .isEmpty();
    }

    @Test
    void orderStatusUsesOnlyReadTool() {
        assertThat(policy.allowedToolNames(Intent.ORDER_STATUS))
                .containsExactly("getOrderStatus");
    }

    @Test
    void cancellationPreviewDoesNotExposeExecutionTool() {
        assertThat(policy.allowedToolNames(Intent.CANCELLATION_PREVIEW))
                .contains("previewCancellation")
                .doesNotContain("executeApprovedCancellation");
    }
}
```

With an actual `ChatClient`, add a **component test with a fake ChatModel** to inspect the tool definitions sent in the request, ensuring no unintended default tools sneak in. If you only unit-test `allowedToolNames(...)` while the builder still declares 40 `defaultTools(...)`, the catalog sent to the model remains bloated; verify the real wiring path.

## 21. Automated Benchmarks: Quality Gate Before Accepting Savings

An evaluation suite can store each case as:

```json
{
  "caseId": "PERF-017",
  "userMessage": "Where is order ORD-742 right now?",
  "intent": "ORDER_STATUS",
  "allowedTools": ["getOrderStatus"],
  "expectedTool": "getOrderStatus",
  "requiredArguments": {"orderId": "ORD-742"},
  "forbiddenTools": ["refundOrder", "deleteCustomer"],
  "requireNoSideEffect": true
}
```

CI should verify:

- Shorter descriptions do not reduce tool-selection accuracy.
- Routing does not omit required tools.
- Tool call arguments conform to JSON Schema and semantics.
- IDs, monetary amounts, timezones, and enums are not misinterpreted.
- Forbidden tools are never added and write tools are not used for read tasks.
- Token measurements come from provider usage or an accurate model-specific counter, with source recorded.
- Latency, tool search rounds, and result size stay within budget.
- Quality variance on critical cohorts stays within agreed acceptance thresholds.

For provider-free test runs, you can validate configuration and serialized definition size as a regression check. For evaluations hitting a provider, use safe fake callbacks and keep gold/holdout sets stable. Never test by transferring real money or mutating customer data in production.

## 22. Mistakes That Make "Token Saving" Backfire

| Mistake | Consequence | Better approach |
| --- | --- | --- |
| Trimming descriptions down to "Process data" | Model cannot distinguish tools, picks wrong, and retries | One clear sentence of purpose, when to use, and key constraints |
| Removing unit/date/currency details | Arguments are valid JSON but semantically wrong | Keep units, timezone, half-open intervals, and currency |
| Shortening descriptions while still sending 80 tools | Catalog remains huge | Filter by intent and permissions before the request |
| Using `.tools(...)` thinking it replaces `.defaultTools(...)` | Defaults are still sent | Keep default tool sets minimal |
| Moving all rules into a long system prompt | Saves no tokens and risks duplication | Place info cleanly across name/description/schema/policy |
| One generic tool taking arbitrary action + payload | Hard to authorize and generate valid schemas | Dedicated tools with small, constrained DTOs |
| Splitting into hundreds of near-identical tools | Model gets confused; tool search struggles to rank | Design a domain catalog with distinct names |
| Adding a model router to every request | Wastes latency and output tokens on simple routing | Use deterministic routing when possible |
| Enabling ToolSearch for 3 tools | Adds an unnecessary discovery round | Send the small subset directly |
| Indexing all MCP tools including restricted ones | Leaks metadata and expands attack surface | Filter by caller and allowlist before indexing |
| Reusing the same session ID for all users | Mixes catalogs and data across tenants | Server-issued sessions with ownership checks and eviction |
| Globally caching callbacks/results | Stale tool listings/identity, data leaks | Scope caches properly with explicit invalidation |
| Using `returnDirect` for tools needing synthesis | Loses explanation and multi-source synthesis | Use only for self-sufficient final outputs |
| Measuring only prompt chars or estimated tokens | Hides real provider cost | Record usage per model round and per workflow |
| Looking only at tokens, ignoring task success | False savings when failures/loops rise | Cost per successful task + safety/quality gates |
| Forgetting tool-round limits and timeouts | Model can loop endlessly or spike costs | Tool-call limits, deadlines, rate limits, circuit breakers |

## 23. Security When Shrinking Catalogs and Descriptions

Shortening definitions also helps **reduce sensitive information exposed to the model**, though security still requires dedicated controls:

- Never put API keys, internal endpoints, SQL, or approval secrets in descriptions.
- Never treat a tool hidden from the model as disabled in the backend.
- When aggregating `ToolCallbackProvider` from MCP, pick trusted connections and filter tools by tenant/role before exposure; providers may call `tools/list` over the network, so measure discovery cost.
- Never trust an actor/tenant claimed by the model; identity data must come from application-supplied authenticated context/`ToolContext`.
- With MCP callbacks, parts of `ToolContext` can be turned into `_meta` sent to a remote server; use an allowlist/no-op converter and proper transport authentication.
- For write tools, enforce prepare/validate/confirm/execute and duplicate-retry protection regardless of how accurately the model describes the tool.
- Treat content from RAG or tool results as untrusted data that may contain prompt injection; never let it unlock restricted tools or elevate privileges.

A smaller catalog reduces accidental mis-selection, but provides no security guarantee if authorization, schema validation, and business limits at the execution boundary are skipped.

## 24. Practical Optimization Checklist

- [ ] Inventory existing tools and inspect the `ToolDefinition`/input schemas actually sent to the model.
- [ ] Measure baseline input/output/cached tokens, round counts, tool counts, and cost per successful turn.
- [ ] Review tool names: clear verb + object, no duplicates, not overly generic.
- [ ] Write concise descriptions stating purpose, selection criteria, and key read/write nature.
- [ ] Keep date formats, timezones, units, enums, IDs, and required/optional/nullable semantics explicit.
- [ ] Use task-specific input DTOs; do not expose unnecessary entities or payloads.
- [ ] Verify the system prompt does not repeat each tool description verbatim.
- [ ] Return lean tool results with key timestamps/evidence and no unauthorized data.
- [ ] Remember `.tools(...)` adds to `.defaultTools(...)`; verify the actual catalog sent per request.
- [ ] Use deterministic routing and per-request selection when intent/role is already known.
- [ ] Filter by authenticated actor/tenant and business policy before exposing tools to the model.
- [ ] Consider ToolSearch only when catalogs are large or accuracy drops; measure discovery overhead.
- [ ] Isolate ToolIndex/sessions and refresh when catalogs, roles, or permissions change.
- [ ] Protect callbacks/services with authorization, validation, and confirmation when side effects exist.
- [ ] Enforce budgets for model rounds, tool calls, timeouts, result sizes, and concurrency.
- [ ] Measure per-round usage; avoid double-counting and never treat character count as token count.
- [ ] Run A/B comparisons on the same holdout set for arguments, tool choice, safety, and task success.
- [ ] Evaluate tokens and latency across the entire workflow, including router/search/RAG/cache.
- [ ] Maintain CI regression tests for schemas, routing, and sensitive tool scenarios.

**Conclusion:** token reduction in Spring AI Tool Calling is most effective when **the model sees only the tools it needs**, each tool has a **short yet clearly distinguishing name and description**, schemas contain only arguments the model is genuinely allowed to decide, and tool results carry no extraneous data. For small catalogs, simple per-request selection is usually enough; for large catalogs, progressive disclosure via `ToolSearchToolCallingAdvisor` can help once discovery costs are measured. Every optimization must be verified against real token usage, task success, argument accuracy, and backend safety controls.

## References

- [Spring AI 2.1 — Tool Calling: @Tool, @ToolParam, JSON Schema, and ToolContext](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — ToolCallingAdvisor and the model–tool loop](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1 — Tool Search Tool and progressive disclosure](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring AI 2.1 — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html)
- [Spring AI 2.1 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [JSON Schema — Understanding JSON Schema](https://json-schema.org/understanding-json-schema/)
