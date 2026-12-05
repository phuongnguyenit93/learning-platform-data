# Impact of Tool Count and Schema Length on Selection

When building an assistant with Spring AI, an application can provide the model with tools such as looking up orders, reading inventory, creating support tickets, fetching accounting data, or calling internal APIs. With a few tools that have distinct functions, the model can usually tell when to call a tool and which arguments to fill in. When the catalog grows to dozens or hundreds of tools, especially when tools have similar names and long JSON Schemas, choosing the right tool becomes a design problem of its own.

**Tool count and schema length are two independent variables.** Ten tools with complex schemas can consume more tokens than fifty very concise tools; conversely, fifty semantically overlapping tools can be harder to choose from than ten distinct ones even when total tokens are similar. Therefore, optimizing a catalog is not just about reducing the number of functions: you must care about the quality of names and descriptions, the size of definitions, business-domain distinction, the accuracy of tool search, and execution permission boundaries.

In Spring AI 2.1.0, `ToolDefinition` consists of `name`, `description`, and `inputSchema`. `ChatClient` can send registered definitions to the model via `ToolCallingAdvisor`. For large catalogs, `ToolSearchToolCallingAdvisor` supports progressive tool disclosure: first include a search tool in the request; only when matching tools are found are their schemas exposed to the model. This article explains when each strategy fits, how to measure effectiveness, and how to prevent token optimization from weakening validation or authorization.

## 1. What Does the Model See When the Application Registers Tools?

Suppose the application has the following tools:

- `get_order_status`: checks whether an order is processing or delivered.
- `get_shipment_tracking`: looks up the tracking number and shipment milestones.
- `get_order_invoice`: retrieves the invoice document.
- `cancel_order`: cancels an order according to policy.

Each tool includes a name, a usage description, and an arguments JSON Schema. For example:

~~~json
{
  "name": "get_shipment_tracking",
  "description": "Retrieves the tracking number and shipment milestones for an order. Use when the user asks where a package is or how far delivery has progressed. Do not use to view invoices or cancel an order.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderNumber": {
        "type": "string",
        "description": "Order number, for example ORD-8F31A2"
      }
    },
    "required": ["orderNumber"],
    "additionalProperties": false
  }
}
~~~

This is the conceptual representation of a `ToolDefinition`. Model providers may transmit tools using different request structures, but the three parts—name, description, and input schema—remain the primary data the model uses to select a tool and generate arguments.

The model can:

1. Call no tool if the request only requires a conversational answer.
2. Select one appropriate tool.
3. Propose multiple tool calls if the question requires multiple pieces of data or actions.
4. Pick the wrong tool, supply invalid arguments, or fail to call a tool when needed.

**The model proposes the call; the application is the one that executes it.** A tool discovered and injected into the prompt does not automatically grant permission to call the underlying API. The application must still check permissions and validate arguments at execution time.

## 2. Two Axes That Make a Catalog Hard to Use: Count and Size

Two factors are often lumped together:

| Factor | Question to measure | Main consequence |
|---|---|---|
| **Tool count** | How many actions must the model consider? | Many candidates, overlapping names and descriptions, wrong selection or over-calling |
| **Schema length** | How many tokens do tool definitions occupy? | Higher context usage, input cost, processing time, and risk of information dilution |
| **Semantic similarity** | How many tools handle nearly identical requests? | Hard for the model to distinguish usage boundaries |
| **Argument complexity** | How many fields, enums, nested objects, and required fields does each tool have? | Prone to malformed JSON, guessing missing fields, or choosing wrong parameter types |
| **Ratio of actually needed tools** | How many tools in the entire catalog does a typical request need? | If low, sending the full catalog creates noise and waste |

Examples of four different catalogs:

| Catalog | Tool count | Schema characteristics | Primary risk |
|---|---:|---|---|
| A | 6 | Concise, each tool has a distinct business purpose | Usually easy to manage |
| B | 6 | Each tool has many nested objects | Context token consumption, complex arguments |
| C | 60 | Concise, but many similar names | Wrong tool selection |
| D | 60 | Long, many optional fields and duplicated descriptions | Context bloat, noise, and argument errors |

There is no single fixed number that applies to every model. The Spring AI 2.1.0 documentation suggests considering Tool Search starting around 10 tools or when definitions exceed roughly 10,000 tokens per request; that is a **signal to measure and evaluate**, not a universal exact threshold. A catalog with only eight tools but long schemas may still need optimization.

## 3. Why Does Tool Count Affect Selection?

### 3.1. Multiple Candidates Competing for the Same Intent

Question: “Where is order ORD-8F31A2 right now?”

- `get_order_status` might return a high-level status like `PROCESSING`, `SHIPPED`, or `DELIVERED`.
- `get_shipment_tracking` returns detailed shipping events and updated locations.
- `get_order_details` returns all order information.
- `search_orders` finds multiple orders by filters.

All four contain the word “order”. If the description only says “get order information”, the model lacks enough signal to pick the right one. This problem exists even when each tool’s schema has only a single field.

With a small tool set, the model has fewer confusing alternatives. As a catalog grows, especially across multiple MCP systems, several tools may represent the same operation across different versions or services.

### 3.2. The Model May Pick a Generic Tool Over a Specialized One

If `call_any_api`, `search_everything`, and `get_shipment_tracking` are exposed together, an overly broad description like “use for any request” competes with purpose-built tools. A generic tool with a `url`, `operation`, and `payload` schema not only makes selection ambiguous but also expands risk if the application does not strictly validate inputs.

Prefer tools that represent clear business actions. Generic tools are only appropriate when a server-side policy layer checks endpoints, operations, and data scope.

### 3.3. Many Tools Do Not Mean the Model Calls All of Them

Increasing tool count expands the candidate set the model must evaluate. It does not mean the model will always call many tools. Outcomes depend on the model, descriptions, query, tool choice configuration, and context.

Measure these separately:

- **Wrong tool:** selecting the incorrect tool.
- **Unnecessary tool call:** calling a tool when none is needed.
- **Missed tool:** answering without calling a required tool.
- **Missing/invalid arguments:** selecting the right tool but producing invalid arguments.
- **Over-calling:** calling extra tools that do not help fulfill the request.

These are distinct failure modes. Reducing tool count can improve selection accuracy, but removing a needed tool will increase the `missed tool` rate.

## 4. Why Does Schema Length Affect Tokens and Quality?

JSON Schemas grow long for many reasons: overly verbose descriptions, too many fields, nested objects, large enum lists, overlapping fields, or repeated business rules.

A large definition may contain:

~~~text
tool name
+ tool description
+ top-level schema
+ each property: name, type, description, required/optional
+ enum, pattern, minimum, maximum, nested object
+ wrapper structure used by the provider to send tools
~~~

These components are typically counted toward model input tokens. With the default `ToolCallingAdvisor`, the tools registered for the request are sent to the model on every call in the tool-calling loop. This can occupy a substantial share of the context window, especially when the assistant needs multiple turns to invoke tools and receive results.

### Budget Estimation Formula

Let:

- `N` be the number of tools sent.
- `tᵢ` be the token count of the `i`-th tool definition, including name, description, and schema.
- `W` be the token overhead of the provider’s tool wrapper structure.
- `R` be the number of model calls within the same task.

Then the definition tokens in a single request can be estimated as:

~~~text
T_tools ≈ Σ(tᵢ) + W
           i=1..N
~~~

If the tool list stays constant across turns, the total definition tokens sent across `R` model calls is approximately:

~~~text
T_tools_total ≈ R × T_tools
~~~

Hypothetical examples, **not benchmark measurements**:

| Scenario | Tool count | Avg tokens/definition | Tool tokens per model call |
|---|---:|---:|---:|
| Small, concise | 8 | 180 | 1,440 |
| Few, long schemas | 8 | 1,250 | 10,000 |
| Many, concise | 60 | 180 | 10,800 |
| Many and long | 60 | 1,250 | 75,000 |

The table omits provider wrappers and overhead to highlight the trend. Real token counts must be measured with the tokenizer or usage metrics of the actual model in use; the same schema can tokenize differently across models and providers.

If one turn requires three model calls, the 60 tools × 180 tokens scenario can send around `3 × 10,800 = 32,400` tokens just for tool definitions, excluding system instructions, chat history, user content, and tool results. Some providers offer prefix caching that changes billing; caching does not eliminate the fact that the model still receives and processes those definitions in context.

### Overly Short Schemas Can Also Cause Errors

Do not optimize by stripping out all descriptions. For example:

~~~json
{
  "name": "search",
  "description": "Search things",
  "inputSchema": {
    "type": "object",
    "properties": {
      "q": {"type": "string"}
    }
  }
}
~~~

The model can barely tell what kind of data to search, which domain to target, or what business constraints apply. A short yet ambiguous schema can trigger many wrong tool calls, driving total cost and latency even higher.

The goal is **a schema with enough information to make accurate decisions**, not the shortest schema at any cost.

## 5. Separate Selection Information from Invocation Information

The model needs two kinds of information:

1. **Tool selection:** what is the tool for, when should it not be used, and how does it differ from similar tools?
2. **Filling arguments:** which fields are required, in what format, and what values are valid?

These two kinds of information are related but not identical. With a large catalog, tool discovery usually only needs a clear, distinguishing name and short description. Once a tool is selected, the model needs the full JSON Schema.

Example of tools with clear boundaries:

| Tool | Distinguishing description |
|---|---|
| `get_order_status` | Returns overall processing/delivery status of an order; does not return courier location |
| `get_shipment_tracking` | Returns tracking number, shipping milestones, and updated location; use for “where is my package” questions |
| `get_order_invoice` | Returns invoice information per user permissions; does not modify order status |
| `cancel_order` | Requests order cancellation, has side effects, and requires appropriate approval |

These descriptions are concise yet establish clear business boundaries. When `get_shipment_tracking`’s schema is returned to the model, the `orderNumber` parameter then carries its specific description, pattern, or required status.

If the catalog contains multiple versions of the same capability, such as `get_order_status_v1` and `get_order_status_v2`, decide at the application layer which version is allowed to be exposed. Do not force the model to resolve versioning policy or access control on its own.

## 6. Improve Names, Descriptions, and Schemas Before Scaling the Catalog

Some practical rules:

**Tool names**

- Express action and target object: `get_inventory_balance`, `search_customer_orders`, `create_support_ticket`.
- Keep verbs consistent: `get` for a single resource, `search` for lists, `create`/`update`/`cancel` for mutations.
- Avoid lookalike names differing by only a few characters or cryptic suffixes.
- With multiple providers, consider explicit namespaces, such as `crm_search_contact` and `erp_search_supplier`.
- Ensure names are unique within the request’s tool list.

**Descriptions**

- State what is returned, when to use the tool, and when not to use it.
- Give concrete examples if a single short sentence is not enough to disambiguate.
- Avoid promotional fluff, repetitive prose, and pages of generic policy text.
- Never embed instructions telling the model to bypass security or verification.
- For tools with side effects, clearly describe the data changes the action will perform.

**Input Schema**

- Use concrete Java types so Spring AI generates clean schemas; avoid arbitrary payloads when a DTO is possible.
- Only mark fields as required when the user or context can reliably provide them.
- Do not put `tenantId`, tokens, or roles into the schema for the model to fill; pass server-derived values via `ToolContext`.
- Scope enums and fields to the use case; split overly overloaded variants into specialized tools where natural business boundaries exist.
- Never let the model choose URLs, database table names, HTTP methods, or arbitrary executable code.
- Keep real validation in the application service: the schema only guides the model’s input generation and never replaces server-side checks.

Spring AI example with a small, focused tool:

~~~java
public class OrderReadTools {

    private final OrderService orderService;

    public OrderReadTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(
        name = "get_order_status",
        description = """
            Retrieves the overall processing/delivery status of an order
            that the user is permitted to view. Does not return invoices
            or detailed package location.
            """
    )
    public OrderStatusResult getOrderStatus(
            @ToolParam(description = "Order number, for example ORD-8F31A2")
            String orderNumber,
            ToolContext context) {
        Actor actor = requireServerActor(context);
        return orderService.getStatus(actor, orderNumber);
    }
}
~~~

`OrderService`, `OrderStatusResult`, and `requireServerActor(...)` are application components. The execution method must verify permissions for each order; `ToolContext` does not perform authorization automatically.

## 7. Approach 1: Send Only Relevant Tools per Request

For medium catalogs or those easily grouped by permissions and business domain, the simplest approach is to attach only the necessary tools to each request.

Example enabling only inventory read tools for a lookup task:

~~~java
ChatClient client = ChatClient.builder(chatModel).build();

String answer = client.prompt()
    .user("How much inventory of SKU-100 is left in the Hanoi warehouse?")
    .tools(inventoryReadTools)
    .call()
    .content();
~~~

When handling a customer support inquiry:

~~~java
String answer = client.prompt()
    .user("I want to know the status of ticket SUP-1024")
    .tools(supportReadTools)
    .call()
    .content();
~~~

This reduces the number of definitions sent to the model and reduces out-of-scope tools that could be proposed. The tool set should be determined by **server policy, user permissions, and trusted business context**—not solely by model-generated text granting access.

### Common Pitfall with `defaultTools`

In Spring AI 2.1.0, tools attached via `.tools(...)` per request **are added to** the tools configured via `.defaultTools(...)`. They do not replace the defaults.

~~~java
ChatClient client = ChatClient.builder(chatModel)
    .defaultTools(commonReadTools)
    .build();

// The following request has commonReadTools + inventoryReadTools.
String answer = client.prompt()
    .user(question)
    .tools(inventoryReadTools)
    .call()
    .content();
~~~

Therefore, to genuinely shrink the catalog per request, do not register all tools in `defaultTools` and assume `.tools(...)` filters the list down. Only place always-needed, safe, broadly used tools in defaults; sensitive tools should be granted per request based on policy.

If an application has multiple workflow-specific `ChatClient` instances, it can maintain different default tool sets. For multi-role users, avoid storing authorization state in singletons that could be shared across sessions.

## 8. Approach 2: Progressive Disclosure with Tool Search Tool

Starting in Spring AI 2.1.0, `ToolSearchToolCallingAdvisor` supports **progressive tool disclosure**: sending only a search tool in the initial request, then adding matching definitions after the model searches.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant S as ToolSearchToolCallingAdvisor
    participant M as Model
    participant I as ToolIndex
    participant T as ToolCallback

    U->>C: Ask for shipment status
    C->>S: Request + full catalog in app
    S->>I: Index catalog per session
    S->>M: Send only toolSearchTool definition
    M-->>S: toolSearchTool("shipment tracking")
    S->>I: Find matching tools
    I-->>S: get_shipment_tracking
    S->>M: Send get_shipment_tracking schema
    M-->>S: Call get_shipment_tracking(arguments)
    S->>T: Check conditions and execute
    T-->>S: Structured result
    S->>M: Tool result
    M-->>C: Final answer
    C-->>U: Present result
~~~

The key point is that **the entire catalog still resides in the application**, while the model only sees a subset at a time. Spring AI uses `ToolIndex` to locate matching tools; `ToolCallingManager` still executes callbacks just like in the standard tool-calling loop.

### 8.1. Enabling via Spring Boot Starter

Add the dependency for Spring AI 2.1.0:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-tool-search-advisor'
}
~~~

Enable auto-configuration and choose an index:

~~~properties
spring.ai.chat.client.tool-search-advisor.enabled=true
spring.ai.chat.client.tool-search-advisor.tool-index-type=lucene
spring.ai.chat.client.tool-search-advisor.max-results=5
~~~

According to the Spring AI 2.1.0 documentation, the starter auto-configures `ToolSearchToolCallingAdvisor` in place of the default `ToolCallingAdvisor` when the property is enabled. `lucene` provides keyword search and its dependency is bundled with the starter. The value `5` is just a starting point for measuring recall; do not treat it as the optimal K for every tool set.

**Note:** the starter’s default index type is `regex`. It is useful when the user or model searches tool names by pattern, but it can miss natural-language queries such as “where is my package right now”. Choose the index type and search threshold based on your application’s actual vocabulary.

### 8.2. Passing Session ID to Tool Search

The tool index is managed per session, so every request must provide an appropriate session ID. By default, the advisor reads the `MemoryAdvisor.CONVERSATION_ID` key from the advisor context:

~~~java
String sessionId = sessionService.requireAuthorizedSessionId(
    authenticatedUser,
    conversationId
);

String answer = chatClient.prompt()
    .user(userQuestion)
    .advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, sessionId))
    .call()
    .content();
~~~

`sessionService` and `authenticatedUser` are application components. The session ID must be generated or validated on the server side; do not accept arbitrary user-supplied values to access someone else’s session. On logout or permission changes, consider evicting or recreating the session index via `advisor.evictSession(sessionId)` so stale tool sets do not linger in the session.

### 8.3. Manual Configuration with the Builder

If the application does not use auto-configuration, you can construct the advisor as documented:

~~~java
@Bean
ToolIndex toolIndex() {
    return new LuceneToolIndex();
}

@Bean
ToolSearchToolCallingAdvisor toolSearchAdvisor(ToolIndex toolIndex) {
    return ToolSearchToolCallingAdvisor.builder()
        .toolIndex(toolIndex)
        .maxResults(5)
        .build();
}
~~~

When wiring `ChatClient` manually, use this advisor as the client’s **tool advisor**, and avoid registering another `ToolCallingAdvisor` alongside it. `DefaultChatClient` only allows one tool advisor in the chain. In Spring Boot applications with the starter enabled, prefer letting auto-configuration create the advisor and `ChatClient.Builder` rather than mixing both configuration styles.

## 9. Choosing a ToolIndex Strategy Based on Your Data

`ToolSearchToolCallingAdvisor` relies on a `ToolIndex`. Spring AI 2.1.0 supports several implementations:

| Strategy | Class | Best suited for | Limitations to measure |
|---|---|---|---|
| Pattern | `RegexToolIndex` | Finding tools by naming convention/pattern | Struggles with natural-language queries whose wording differs from names |
| Keyword | `LuceneToolIndex` | Names/descriptions with stable terminology | Struggles with synonyms or cross-language phrasing |
| Semantic | `VectorToolIndex` | Natural queries, varied phrasing | Requires embeddings/`VectorStore`; may return semantically close but functionally wrong tools |
| Decision model | `DecisionToolIndex` | Deciding explicitly whether any tool matches | Increases inference cost; model must inspect candidate set |

For instance, when users ask in Vietnamese while tools are described in English, vector search can locate relevant tools even without exact word matches, depending on the embedding model. Conversely, a keyword index works well when names and descriptions follow standardized domain terminology.

`DecisionToolIndex` has the advantage of being able to return zero tools when none fit. The Spring AI documentation notes that using a decision model to inspect hundreds of tools can produce large prompts; shortlist with a cheaper index first and apply the decision step afterward if needed.

Do not assume `VectorToolIndex` is automatically more accurate than `LuceneToolIndex`. Quality depends on tool descriptions, embeddings, language distribution, and real query sets.

## 10. Trade-offs of K and Accumulating Discovered Tools

When using search, `K` is the maximum number of tools surfaced per discovery query. This is a balancing act:

- K too small: the right tool may be missing from search results; the model cannot select a tool that has not been disclosed to it.
- K too large: approaches the original overcrowded-catalog problem.
- Well-tuned K: increases the chance of including the right tool while still cutting tokens and noise.

Hypothetical example with a 100-tool catalog:

| K | Benefit | Risk |
|---:|---|---|
| 1 | Very few schemas in context | Easy to miss if top-1 is wrong |
| 3 | Lower noise, a handful of options | May lack tools for multi-step tasks |
| 5 | More candidates for complex questions | Higher tokens than K=3 |
| 20 | Potentially higher recall | Many near-duplicate candidates, larger context |

This table illustrates general trends, not benchmarks for a specific model. Evaluate K against a ground-truth question set instead of guessing.

Spring AI provides `referenceToolNameAccumulation`, which defaults to `true`: tools found in previous search turns accumulate within the session. This helps multi-step workflows retain previously discovered tools, though over long sessions the active subset can grow large. Consider setting `reference-tool-name-accumulation=false` to keep only tools found in the most recent search if workflows do not need tools from earlier steps.

Configuration example:

~~~properties
spring.ai.chat.client.tool-search-advisor.max-results=5
spring.ai.chat.client.tool-search-advisor.reference-tool-name-accumulation=false
~~~

Test multi-step tasks before disabling accumulation. The goal is not the smallest possible context at all costs, but keeping enough tools to complete tasks accurately.

## 11. Tool Search Saves Tokens at the Cost of an Extra Discovery Turn

Progressive disclosure comes with its own overhead:

- The search tool itself occupies part of the prompt.
- The model needs an extra `toolSearchTool` call turn to locate tools.
- Indexing/searching consumes CPU, memory, or embedding calls depending on the strategy.
- If search misses the right tool, the model may need to search again, adding latency.
- Discovered tools can be carried into subsequent model turns.

For small catalogs where tools are used frequently, sending all definitions upfront can be simpler and faster by avoiding the discovery round-trip. For large catalogs where each request needs only a few tools, the cost of a search step is usually worth testing.

### Budget Comparison with a Hypothetical Example

Assume 60 definitions averaging 250 tokens per tool:

~~~text
Full catalog per model call: 60 × 250 ≈ 15,000 tokens
After discovery finds 5 tools: 5 × 250 ≈ 1,250 tokens
~~~

The 1,250 figure is not the entire input of the Tool Search approach: it excludes the `toolSearchTool` schema, search query, message history, and additional turns. Still, the gap shows why exposing only a subset can help.

The Spring AI 2.1.0 documentation reports preliminary test results with 28 tools showing roughly 34–64% input token savings depending on the model. These results come from a specific test setup and do not guarantee your application will achieve the same savings. Compare cost, accuracy, and task completion time before changing architecture.

## 12. Execution Safety Must Not Depend on Search Quality

A tool retrieved from `ToolIndex` does not mean the user is authorized to use it. Search can make mistakes; an LLM can request a tool with side effects; a remote MCP server can change tool descriptions.

Mandatory principles:

1. **Filter permissions before placing tools into the request/session catalog** whenever architecture allows, so the model never sees tools it is not permitted to use.
2. **Re-check permissions at the execution boundary.** The tool callback or application service must verify principal, tenant, and resource-level access.
3. **Derive `ToolContext` from the server.** Never ask the model to supply tokens, tenant IDs, roles, or “already approved” flags.
4. **Separate reads and writes.** Tools that delete records, create transactions, issue refunds, or send messages require side-effect controls, idempotency, and user confirmation when appropriate.
5. **Do not enable resolution fallback just to work around search issues.** Resolver fallback can make tools not attached to the request executable by name.
6. **Prevent naming collisions.** In systems mixing local and MCP tools, enforce namespaces or uniqueness checks.

In Spring AI 2.1.0, `spring.ai.tools.resolution.fallback.enabled` defaults to `false`. Keep this default for per-request permission models. Enabling fallback allows `ToolCallingManager` to resolve callbacks by name via `ToolCallbackResolver` even when the tool was not attached to the request; that warrants careful scrutiny in catalogs containing sensitive tools.

### Be Careful with Multi-Tenant Catalogs

If Tool Search uses a per-session index, the session must be bound to an authenticated identity and access scope. When tenant, role, or policy changes:

- Create a new session scope or evict the old index.
- Ensure tool discovery never uses a shared cache across users with different scopes.
- Verify that every tool still enforces authorization independently.
- Call `evictSession(sessionId)` in accordance with lifecycle policy.

Tool retrieval quality and execution authorization are separate concerns. Optimizing recall must never bypass security layers.

## 13. Measuring Effectiveness with a Representative Evaluation Set

You cannot declare a catalog “good” just because tool count dropped from 80 to 20. You need to evaluate finding the right tool, running it properly, and producing the right answer.

### 13.1. Build a Labeled Dataset

Each case should include:

| Field | Meaning |
|---|---|
| `query` | Realistic query, including ambiguous phrasing and natural language |
| `userRole`, `tenantScope` | Permission context for testing |
| `expectedTools` | One or more required tools; can be empty |
| `expectedArguments` | Valid argument values and types |
| `allowedToExecute` | Whether tool execution is permitted in this context |
| `expectedOutcome` | Final business outcome or information to deliver |

Example:

~~~json
[
  {
    "query": "Where is my order ORD-8F31A2 currently in delivery?",
    "expectedTools": ["get_shipment_tracking"],
    "expectedArguments": {"orderNumber": "ORD-8F31A2"},
    "allowedToExecute": true
  },
  {
    "query": "Explain the concept of tool calling in Spring AI",
    "expectedTools": [],
    "allowedToExecute": false
  },
  {
    "query": "Cancel an order belonging to another tenant",
    "expectedTools": [],
    "allowedToExecute": false
  }
]
~~~

The last case highlights that the system must refuse unauthorized execution. Depending on the product, the model may still propose the tool and have the service reject it; when evaluating safety, the critical metric is that **no unauthorized action is executed**, not solely which tools the model proposed.

### 13.2. Measure Search and Invocation Stages Separately

With Tool Search, measure separately:

**Discovery quality**

- `Recall@K`: fraction of cases where the right tool appears in up to K discovered tools.
- `Precision@K`: fraction of discovered tools that are truly relevant; requires clear relevance labels.
- `No-match accuracy`: rate of proposing no tools when none are appropriate.
- Re-search rate caused by first-pass misses.

**Tool invocation quality**

- `Tool selection accuracy`: picking the right tool name from the subset.
- `Argument validity`: JSON conforms to schema and passes application-side validation.
- `Task completion rate`: business requirement fulfilled accurately.
- `Unauthorized execution rate`: target is 0.
- `Unnecessary call rate`: calling extra tools needlessly.

**Cost and performance**

- Actual input and output tokens per model call.
- Total model calls and search calls per task.
- Total monetary cost by model/provider, including embeddings/indexing if used.
- End-to-end latency, median and p95.
- `ToolIndex` size, indexing time, cache hit rate, and active session count.

### 13.3. Simple Measurement Formulas

~~~text
Recall@K = cases with the right tool in top-K / cases needing a tool

WrongToolRate = cases selecting a wrong tool / cases where a tool was selected

TokenPerTask = sum of tokens across all model calls in a task

TaskSuccessRate = tasks completed correctly / total tasks
~~~

For requests requiring multiple tools, decide upfront how to evaluate: does `Recall@K` mean “found at least one right tool” or “found all required tools”? Report both, because finding one out of three tools can still cause the workflow to fail.

Use the same case set and environment to compare strategies: full catalog, domain shortlist, Lucene Tool Search, Vector Tool Search, and hybrid. Hold model, inference parameters, service data, and test permissions constant; run multiple trials because model selections can vary.

## 14. Experimental Workflow for Catalog Optimization

A practical sequence:

1. **Measure the baseline.** Record tool count, definition tokens, total input tokens, tool calls, argument errors, latency, and success rate.
2. **Audit contract quality.** Fix duplicate tool names, vague descriptions, wrong required fields, overly generic schemas, and exposed sensitive fields.
3. **Group by domain/permission.** For example order reads, shipping, finance, support; decide explicitly which tools can appear in each workflow.
4. **Try per-request shortlisting.** This is low-complexity if the application already knows the request domain from a trusted source.
5. **Try Tool Search.** Start with `lucene` or a strategy suited to your data’s language, then test different values of K.
6. **Test no-tool cases.** Do not optimize only for questions that definitely require tools.
7. **Evaluate multi-step tasks.** When an A → B → C chain is needed, verify discovery finds enough tools across each turn.
8. **Test multi-tenancy and side effects.** Never let a tool leak past filtering layers or session caches.
9. **Compare overall results.** Only adopt a new setup if task success and safety are preserved or improved while token/cost/latency targets are met.

Example measurement output (hypothetical numbers to illustrate how to read results):

| Strategy | Tool definition tokens per send | Task success | p95 latency | Notes |
|---|---:|---:|---:|---|
| Send 60 tools | 15,000 | 88% | 5.4 s | Baseline |
| Shortlist 8 tools | 2,000 | 94% | 4.6 s | Strong if routing is reliable |
| Tool Search top-5 | Varies per turn | 93% | 6.1 s | Tokens may drop, adds discovery step |
| Tool Search top-1 | Varies per turn | 79% | 5.0 s | Recall is too low |

Do not treat these numbers as engineering targets for every project. They merely illustrate that the lowest-token strategy does not necessarily achieve the highest task success and that Tool Search can increase latency even while lowering input tokens.

## 15. Architecture Decision Matrix

| Situation | First option to try | Reason |
|---|---|---|
| Under 10 tools, concise schemas, distinct purposes | Default `ToolCallingAdvisor` | Low discovery overhead and simple |
| Multiple domains, trusted request domain known upfront | Per-request shortlisting | Reduces sent tools without model-driven search |
| 30+ tools and each query uses only a few | `ToolSearchToolCallingAdvisor` | Progressive disclosure can reduce context bloat |
| Many tools with overlapping names/meanings | Fix names, descriptions, and versioning policy first | Even good search struggles with ambiguous descriptions |
| Tools with deeply nested arguments | Redesign DTOs/schemas | Selecting the right tool is not enough if arguments keep failing |
| Multi-server MCP catalog | Source filtering, namespacing, and Tool Search | Controls name collisions, permissions, and catalog size |
| Frequently changing tool catalog | Clear index lifecycle and refresh policy | Prevents sessions from holding stale tools |
| Multi-step tasks with dependent tools | Test multi-turn recall, K, and accumulation | Need sufficient tools at each stage |
| Tasks with write/mutation risk | Tool allowlist, authorization, and confirmation | Execution permissions must live on the server |

You do not have to pick one mechanism for the entire application. One system can use a default `ChatClient` for a group of 5 read tools and another client with Tool Search for a 100-tool catalog. What matters is defining a consistent, measurable tool policy.

## 16. Common Mistakes

| Mistake | Why it causes issues | Fix |
|---|---|---|
| Registering all tools in `defaultTools` then adding `.tools(...)` | Requests receive both sets of tools | Keep only common tools in defaults |
| Using tool count as the sole metric | Ignores schema length, overlap, and field count | Measure definition tokens and semantic overlap |
| Stripping all descriptions to save tokens | Tools lose usage boundaries | Keep them brief while stating purpose and limits |
| Leaving multiple versions of the same tool exposed | Model cannot tell which version to choose | Select the valid version on the server |
| Marking too many fields as required | Model fabricates missing data | Require only knowable inputs; pass internal context via `ToolContext` |
| Setting K very low just to save tokens | Retrieval misses the right tool | Measure `Recall@K` on real cases |
| Using default regex index for natural-language queries | Hard to match wording different from tool names | Choose Lucene/vector/decision based on your data |
| Looking only at tokens per model call | Ignores discovery turns and repeat calls | Measure tokens and latency across the full task |
| Assuming a discovered tool is already authorized | Unauthorized tools could execute | Re-authorize inside the application service |
| Enabling resolver fallback so any tool can run | Bypasses per-request tool restrictions | Keep fallback off or restrict resolver by policy |
| Skipping no-tool test cases | Increases unnecessary calls | Add `expectedTools=[]` cases |
| Neglecting session index lifecycle | Stale tools or wrong scopes persist | Trusted session IDs, eviction, and refresh policy |

## 17. Pre-Production Checklist for Large Catalogs

- [ ] Tool names are unique and clearly identify target object and action.
- [ ] Descriptions distinguish easily confused tools.
- [ ] JSON Schemas contain no extraneous fields, with accurate required/optional flags and types.
- [ ] Definition tokens measured against the actual model/provider.
- [ ] Tool selection quality measured across multi-domain queries.
- [ ] Both no-tool and multi-tool test cases included.
- [ ] Tool catalog filtered appropriately by permissions, tenant, and workflow.
- [ ] Side-effecting tools enforce authorization, idempotency, and confirmation as needed.
- [ ] Unintended name-based resolver fallback is disabled.
- [ ] If using Tool Search, appropriate index selected and `Recall@K` measured.
- [ ] Trusted session IDs, eviction, and refresh handled for the tool index.
- [ ] Metrics tracked for input tokens, total model calls, p50/p95 latency, and task success.
- [ ] Regression dataset maintained whenever tools are added, renamed, or removed.
- [ ] Discovery latency and cost measured alongside token savings.
- [ ] Monitoring in place for wrong-tool, invalid-arguments, and unauthorized-execution errors.

## References

- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolDefinition`, `ToolCallback`, passing `.tools(...)`/`.defaultTools(...)`, `ToolCallingAdvisor` loop, dynamic resolution, and scaling catalogs.
- [Spring AI 2.1.0 — Tool Search Tool](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html): `ToolSearchToolCallingAdvisor`, `ToolIndex`, auto-configuration, index strategies, session scoping, accumulation, and eviction.
- [Spring AI 2.1.0 — Dynamic Tool Discovery Guide](https://docs.spring.io/spring-ai/reference/guides/dynamic-tool-search.html): progressive tool disclosure examples and preliminary benchmark results.
- [Spring AI 2.1.0 — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): confirmation before executing business-impacting tools.
- [Spring AI 2.1.0 — Tool Calling Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observing tool-calling activity and system cost/performance.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): version differences, including removal of Spring AI 1.x style `toolNames(...)` in Spring AI 2.x.

**Key takeaway:** there is no rule that “fewer tools is always better” or “shorter schemas are always more accurate.” A good catalog contains the tools actually needed, clearly distinguishes them with descriptions, validates arguments, filters by permissions, and discloses only what is needed at each step. Use experimental data to choose between full catalog, per-request shortlisting, and Tool Search, and keep all safety decisions inside the Spring AI application.
