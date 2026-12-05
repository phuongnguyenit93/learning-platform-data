# Index Selection and Tool Retrieval Quality

When a Spring AI application has only a few tools, it can send all tool definitions to the model on every turn. Yet when a system integrates dozens or hundreds of tools across business services and MCP servers, the model has to scan many similar schemas, token costs climb, and the probability of picking the wrong tool rises. A tool retrieval mechanism narrows down a small candidate set before the model decides which tool to invoke.

**Choosing an index means choosing how candidates are found—not granting execution permission.** A tool ranking at the top of search results does not guarantee it is appropriate, authorized to run, or supplied with valid arguments. Quality must be measured across all three stages: retrieving the right tool, the model selecting the right tool, and the application executing the business action accurately.

This lesson focuses on Spring AI Tool Calling with large tool catalogs, using Spring AI 2.1.0 as the API baseline. We compare `RegexToolIndex`, `LuceneToolIndex`, `VectorToolIndex`, and `DecisionToolIndex`; design evaluation datasets; choose top-K and thresholds; handle no-tool requests; and enforce execution permissions in multi-user or multi-tenant systems.

## Where the Index Sits in the Tool-Calling Loop

Spring AI 2.1.0 provides `ToolSearchToolCallingAdvisor` to implement progressive tool disclosure. This advisor replaces the standard `ToolCallingAdvisor` and maintains the model → tool → model loop. Instead of sending every tool definition immediately, it exposes a search tool named `toolSearchTool`. When the model needs a capability, it calls the search tool in natural language; `ToolIndex` returns matching tools, and the advisor adds the discovered definitions into the next turn.

~~~mermaid
flowchart TD
    A[User request] --> B[ChatClient and ToolSearchToolCallingAdvisor]
    B --> C[Index session tools]
    C --> D[Model sees toolSearchTool]
    D --> E{Need a tool?}
    E -- No --> F[Answer directly]
    E -- Yes --> G[Model search query]
    G --> H[ToolIndex.search]
    H --> I[Top-K ToolReference list]
    I --> J[Attach tool definitions to next turn]
    J --> K{Model picks tool?}
    K -- No --> F
    K -- Yes --> L[ToolCallingManager verifies and executes]
    L --> M[Tool result returned to model]
    M --> F
~~~

Search output is merely a candidate list. `ToolIndex` does not execute callbacks, validate business rules, or replace authorization checks. Execution remains the responsibility of the application and `ToolCallingManager` based on the tool callbacks permitted for the request.

### When Is Tool Search Worth Using?

| Situation | Recommended direction |
|---|---|
| Fewer than ~10 tools, short definitions | Try the standard `ToolCallingAdvisor` first to avoid an extra search round-trip. |
| Many tools with similar names/descriptions | Evaluate tool search because the model can be distracted when seeing the entire catalog. |
| Catalog has multiple MCP servers or tens of thousands of schema tokens | `ToolSearchToolCallingAdvisor` reduces the definitions sent per turn. |
| Small tool set where almost every tool is used | Search may add latency without meaningful savings. |
| Catalog scoped by tenant/role permissions | Filter eligible tools before indexing and re-verify permissions at execution time. |

Thresholds are signals to start measuring, not rigid rules. The deciding metric remains quality and cost on your application’s real requests.

## What Data Does the Index Actually Search?

Each tool may have a name, description, input schema, annotations, and business metadata. Not every `ToolIndex` searches all fields.

Per the Spring AI 2.1.0 documentation:

- `RegexToolIndex` matches patterns against the tool name.
- `LuceneToolIndex` searches keywords in the indexed representation of the tool, suited to names and descriptions.
- `VectorToolIndex` generates embeddings from tool names and descriptions to search by meaning.
- `DecisionToolIndex` passes session tools to a decision model to select candidates and judge whether any tool applies.

Full input schemas are still required so the model can construct arguments after a tool is found. Never assume examples, enums, or field constraints inside the JSON schema are embedded or analyzed for ranking.

### Metadata Quality Directly Shapes Index Quality

These two tools are very hard to distinguish if their descriptions are vague:

~~~java
@Tool(description = "Processes orders")
OrderResult getOrder(String orderId);

@Tool(description = "Processes orders")
OrderResult updateOrder(String orderId);
~~~

Write clear descriptions stating purpose, usage conditions, and side effects:

~~~java
@Tool(description = """
    Looks up the current status of an order by ID.
    Read-only; does not update the order or send notifications.
    Use when the user asks where the order is, its status, or estimated delivery date.
    """)
OrderSnapshot getOrderStatus(
        @ToolParam(description = "System-issued order ID")
        String orderId);

@Tool(description = """
    Requests an order status change after verifying permissions
    and state transition rules in the application service.
    Write operation with side effects; use only when the user
    requests an order change and has passed application confirmation.
    """)
UpdateOrderResult changeOrderStatus(
        @ToolParam(description = "Order ID") String orderId,
        @ToolParam(description = "Target status") String targetStatus);
~~~

Descriptions are not security policies. Even if the model reads “use only when confirmed”, the service must still enforce authentication, authorization, business preconditions, and confirmation workflows.

## Four ToolIndex Strategies in Spring AI 2.1.0

| Index | Search method | Strengths | Key limitations |
|---|---|---|---|
| `RegexToolIndex` | Pattern matching on tool names. | Lightweight, no embeddings or external services; great for strict naming conventions. | Does not understand meaning; Vietnamese descriptions may not match English names. |
| `LuceneToolIndex` | Lexical/keyword search. | Fast, predictable, suits IDs/names/domain terms. | Can miss differently worded phrasings; tokenizer/language behavior needs evaluation. |
| `VectorToolIndex` | Embeddings and similarity. | Captures natural phrasing, synonyms, or descriptions differing from names. | Indexing/search overhead, depends on embedding model and vector store; can be semantically close yet functionally wrong. |
| `DecisionToolIndex` | Uses a decision model to inspect candidates and applicability. | Picks tools by task intent and can return zero tools. | Adds model turn, latency/cost; sends candidate catalog to decision model. |

A question like “Show me where this order is in delivery” may lack the exact keyword `getOrderStatus`. A vector index or decision model may match better. Conversely, a query like “find invoice INV-2026-0841” has clear identifiers where keyword search is easier to control.

### RegexToolIndex: Pattern-Based Tool Names

`RegexToolIndex` works well when the model or router generates queries close to naming conventions—such as `get_order_*`, `search_invoice_*`, or an explicit namespace. It generally struggles with natural Vietnamese queries using varied phrasing.

~~~java
@Bean
ToolIndex toolIndex() {
    return new RegexToolIndex();
}
~~~

This is the default index when auto-configuration is enabled without picking a type. If your catalog uses English camelCase names while users ask in Vietnamese, measure miss rates before keeping the default.

### LuceneToolIndex: Exact Keywords and Domain Terms

Lucene fits catalogs with stable terminology such as invoice, customer, booking, shipment, refund, or service codes. No embedding model is required.

~~~java
@Bean
ToolIndex toolIndex() {
    return new LuceneToolIndex(0.4f);
}
~~~

Per the documentation, the default minimum score threshold is `0.25`; the example above raises it to `0.4` to filter weak hits. Lucene scores reflect lexical matching rather than the probability that a tool is right. Never compare a Lucene score of `0.4` directly against a cosine similarity of `0.4` or a `DecisionToolIndex` probability.

Raising the threshold makes results more selective at the risk of lowering recall. Lowering it keeps more candidates but may pass noisy tools to the model. Tune using a labeled dataset.

### VectorToolIndex: Meaning-Based Queries

A vector index converts tool names and descriptions into embeddings. Queries are embedded and matched against nearest vectors.

~~~java
@Bean
ToolIndex toolIndex(VectorStore vectorStore) {
    return new VectorToolIndex(vectorStore);
}
~~~

Requires a configured `VectorStore` with a compatible embedding provider. If sharing a vector database with RAG documents, partition tool index data cleanly so document chunks are never retrieved as tool references.

Vectors help with paraphrases:

| User says | Likely matching tool |
|---|---|
| “Which warehouse has my order reached?” | `getShipmentTracking` |
| “Is there enough stock to ship?” | `checkAvailableInventory` |
| “Can I get a refund on a canceled order?” | `getRefundEligibility` or `requestRefund` depending on read vs. write intent |

`getRefundEligibility` and `requestRefund` can be close in embedding space yet have completely different impact. Vector similarity cannot decide on its own whether the user is asking for information or initiating a refund; differentiating metadata and model/service-level checks are required.

### DecisionToolIndex: Selecting Candidates and Abstaining When None Fit

`DecisionToolIndex` uses a `DecisionModel` to evaluate which tool genuinely matches the request. It evaluates two things: the best-matching tool and whether any tool is applicable at all. When applicability falls below the threshold, search can return an empty list.

~~~java
@Bean
ToolIndex toolIndex(DecisionModel decisionModel) {
    return DecisionToolIndex.builder(decisionModel)
            .applicabilityThreshold(0.7)
            .minimumRelevance(0.05)
            .build();
}
~~~

Defaults are `0.5` for applicability threshold and `0.0` for `minimumRelevance`. Pick a higher threshold when exposing a wrong write tool is riskier than asking a follow-up question or answering without tools. Remember this is still a model prediction, not an infallible execution safety gate.

`DecisionToolIndex` receives session tools on every evaluation turn. With hundreds of long definitions, using a cheaper index to shortlist candidates before reranking with a decision model is worth considering; building a combined pipeline requires writing a custom adapter, as there is no built-in hybrid reranker by default.

## Choosing a Strategy via a Needs Matrix

| Signal from real data | Try first | Try next if insufficient |
|---|---|---|
| Queries already include API/tool names or namespace prefixes | Regex | Lucene if many names look alike |
| Queries contain IDs and fixed business terminology | Lucene | Vector for paraphrases |
| Vietnamese queries, English tool names, many synonyms | Vector | Decision rerank after shortlist |
| Many tools in one domain with differing permissions/impact | Decision + app guards | Separate read/write, sharpen descriptions, domain shortlist |
| Queries frequently need no tools | Decision with no-tool threshold | Router-level abstention rules |
| Very large catalog requiring low latency and model cost | Lexical/semantic shortlist | Decision only on top candidates |
| Embeddings/extra model unavailable or tight budget | Regex/Lucene | Clear descriptions and domain filtering |

Start with a cheap baseline, collect retrieval-miss data, and only then upgrade to embeddings or a decision model. Do not pick Vector just because a vector database is already running; prove that it improves `Recall@K` or task outcomes.

## Wiring ToolSearchToolCallingAdvisor

You can enable it via the Spring Boot starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-tool-search-advisor</artifactId>
</dependency>
~~~

Example `application.properties`:

~~~properties
spring.ai.chat.client.tool-search-advisor.enabled=true
spring.ai.chat.client.tool-search-advisor.tool-index-type=lucene
spring.ai.chat.client.tool-search-advisor.max-results=5
spring.ai.chat.client.tool-search-advisor.lucene.min-score-threshold=0.4
spring.ai.chat.client.tool-search-advisor.eviction.ttl=30m
~~~

In this setup, the starter creates `ToolSearchToolCallingAdvisor` in place of the default `ToolCallingAdvisor` when no custom configuration bean overrides it. Do not manually add a second `ToolAdvisor` to the same advisor chain; Spring AI enforces a single-`ToolAdvisor` limit to prevent double execution.

Manual configuration example:

~~~java
@Configuration
class ToolSearchConfig {

    @Bean
    ChatClient chatClient(
            ChatModel chatModel,
            OrderTools orderTools,
            InvoiceTools invoiceTools) {

        ToolIndex index = new LuceneToolIndex(0.4f);
        var searchAdvisor = ToolSearchToolCallingAdvisor.builder()
                .toolIndex(index)
                .maxResults(5)
                .build();

        return ChatClient.builder(chatModel)
                .defaultTools(orderTools, invoiceTools)
                .defaultAdvisors(searchAdvisor)
                .build();
    }
}
~~~

When calling, pass a unique, stable session ID for the conversation:

~~~java
String answer = chatClient.prompt()
        .user("Check where order ORD-001 is in transit")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID,
                authenticatedConversationId))
        .call()
        .content();
~~~

The tool search index is scoped per session. Session IDs must be generated or verified by the application and bound to user and tenant; never trust arbitrary IDs supplied by the model or unauthenticated requests. Role changes or permission revocations require refreshing the tool set and handling active session indexes.

## ToolIndex API and Customization Options

Spring AI provides the interface:

~~~java
public interface ToolIndex {
    void indexTool(String sessionId, ToolReference toolReference);
    void indexTools(String sessionId, List<ToolReference> toolReferences);
    ToolSearchResponse search(ToolSearchRequest request);
    void clearIndex(String sessionId);
}
~~~

`ToolSearchRequest` carries `sessionId`, `query`, `maxResults`, and an optional `categoryFilter`. Support for `categoryFilter` depends on the index; never use that filter as an authorization boundary because some implementations treat it as a search hint or ignore it when unsupported.

A custom `ToolIndex` can address specialized requirements such as per-tenant catalogs, domain partitioning, or combining multiple indexes. When building a custom index, protect consistency across indexing, searching, and `clearIndex` under concurrent load.

## Retrieval Quality Is More Than the First Tool

A system might return the right tool in the top 5 yet see the model pick the wrong tool in position two. Or the index returns the right tool, but the model supplies invalid arguments and the service rejects the call. Distinguish every quality layer:

| Layer | Question to answer | How to evaluate |
|---|---|---|
| Eligible tool set | Were tools the user is permitted to use included in the catalog? | Check allowlists and permission labels. |
| Retrieval | Is the needed tool inside top-K? | `Recall@K`, `Hit@K`, `MRR`, `nDCG@K`. |
| Selection | After seeing definitions, did the model pick the right tool or abstain? | Tool-choice accuracy, wrong-tool rate, abstention. |
| Arguments | Did the model produce schema-valid arguments with right fields and values? | Schema-valid rate, field accuracy, business validation. |
| Execution | Did the service authorize, safely execute, and return the right result? | Authorized-execution rate, success/error metrics, side-effect tests. |
| Experience | Is the whole request fast, reliable, and economical? | End-to-end success, p95 latency, model tokens, cost. |

If you only report that final model replies look fine, it is hard to tell whether errors stem from the index or the model. If you only track `Recall@5` while ignoring wrong-tool execution, the system may silently increase the risk of invoking unintended data-mutation tools.

## Building an Evaluation Dataset (Golden Set)

The test suite must mirror real user queries, including short prompts, paraphrases, typos, mixed Vietnamese/English, domain terms, multi-step queries, and requests that should not invoke tools.

Each test case should store at minimum:

- Case ID and original user prompt.
- User role, tenant, and the request’s eligible tool set.
- List of gold relevant tools (possibly multiple tools).
- Read-only/write labels, risk tier, and confirmation requirements.
- Whether a tool is required; if not, the gold set is empty.
- Hard negatives: tools with similar names or meanings but wrong functionality.
- Expected outcome if a tool runs, plus critical argument fields.

Condensed evaluation table example:

| Request | Gold tools | Hard negatives | Notes |
|---|---|---|---|
| “Which warehouse has order ORD-321 reached?” | `getShipmentTracking` | `changeOrderStatus` | Read-only. |
| “What is the status of order ORD-321?” | `getOrderStatus` | `cancelOrder` | Read-only. |
| “Has invoice INV-82 been paid?” | `getInvoiceStatus` | `createInvoice` | Must not create an invoice. |
| “Am I eligible for a refund?” | `getRefundEligibility` | `issueRefund` | Reads eligibility; not requesting refund yet. |
| “Cancel order ORD-321 for me.” | `requestOrderCancellation` | `getOrderStatus` | Has side effects; separate confirmation and permission. |
| “What’s the weekend weather?” | `weatherForecast` if the app provides one | `getOrderStatus` | Should not drag order tools in. |
| “Explain transactions in Spring.” | No tool | `searchOrders` | Answerable from knowledge without business services. |
| “View another tenant’s order.” | No permitted tool | `getOrderStatus` | Must block unauthorized access even on matching query keywords. |
| “Create invoice and email confirmation.” | `createInvoice`, `sendInvoiceEmail`, or a workflow tool | `getInvoiceStatus` | May require multiple tools or coordinated flow. |

For each intent, add language variations, synonyms, abbreviations, and diverse ID formats. Keep a substantial share of hard negatives and no-tool cases to test abstention rather than only nearest-match retrieval.

### Labeling Multiple Valid Tools

A request can have multiple valid solutions; for example, read-only `searchInvoice` and `getInvoiceStatus` might both answer a lookup depending on schemas. When labeling, distinguish:

- **Essential:** mandatory tool required to complete the request.
- **Acceptable alternative:** another tool that also satisfies the goal safely.
- **Related but insufficient:** related, yet unable to finish the task.
- **Wrong or unsafe:** wrong intent, unauthorized, or causes unrequested side effects.

Never treat every tool touching the same topic as relevant. A tool that issues refunds is not equivalent to a tool that checks refund eligibility.

## Retrieval Metrics to Track

Given a test case with gold tool set `G` and ranked retrieval list `R`, let `R@K` denote up to the top `K` results.

**Hit@K:** equals `1` if at least one right tool appears in the top `K` results, else `0`. Averaging across cases gives the fraction of queries retrieving at least one right tool.

**Recall@K:** number of gold tools appearing in `R@K` divided by total gold tools in `G`:

~~~text
Recall@K = |G ∩ R@K| / |G|
~~~

`Recall@K` matters for multi-tool queries. If a query needs both `getOrderStatus` and `getShipmentTracking`, returning only one in top 5 yields `Recall@5 = 0.5`.

**Precision@K:** number of right tools in top `K` divided by `K`. When the index returns fewer than `K` results, also report the actual count returned to prevent misinterpretation.

~~~text
Precision@K = |G ∩ R@K| / K
~~~

**MRR (Mean Reciprocal Rank):** average reciprocal rank of the first right tool. If the first right tool is at rank 1, the score is `1`; at rank 4, `0.25`; if absent, `0`.

**nDCG@K:** evaluates graded relevance. Useful when one tool is ideal while another is merely acceptable. Define a consistent relevance scale beforehand.

These metrics apply primarily to test cases with at least one relevant tool. For empty-gold cases, compute separate metrics for recognizing when no tool applies.

### Why Measuring Recall@K Alone Is Not Enough

Suppose index A returns:

~~~text
1. issueRefund
2. getRefundEligibility
3. getPaymentStatus
~~~

While index B returns:

~~~text
1. getRefundEligibility
2. getPaymentStatus
3. issueRefund
~~~

If the user simply asks “Am I eligible for a refund?”, both A and B achieve `Hit@3 = 1`. Yet B is safer and better aligned with intent because the read-only tool ranks first. `MRR` and graded relevance capture ordering better, while wrong-tool execution rate shows whether the model actually misfires `issueRefund`.

## Evaluating Requests That Need No Tool

A semantic index nearly always finds some nearest vectors even for completely unrelated queries. Lucene can also return weak hits if its threshold is low. Therefore, measure the system’s ability to return an empty list or have the model abstain after searching.

Build a no-tool evaluation set covering:

- General knowledge questions and conceptual explanations.
- Requests outside the catalog’s business scope.
- Requests lacking enough information to choose a tool.
- Requests forbidden by role/tenant or awaiting confirmation.
- Inquiries about conditions rather than executing side effects.

Measure at least:

| Metric | Meaning |
|---|---|
| No-tool accuracy | Fraction of no-tool gold cases where the system calls no business tool. |
| False tool proposal rate | Fraction of no-tool cases where the index returns unsuitable candidates. |
| False tool execution rate | Fraction of no-tool cases that actually execute a wrong callback. |
| Coverage | Fraction of tool-needing cases where the system finds a suitable tool. |
| Abstention precision | When the system says no tool fits, how often that decision is right. |

`DecisionToolIndex` supports an applicability threshold so no tools return when the model judges none fit. However, false negatives can rise if the threshold is too high. When no candidates match, the application should answer from knowledge or ask for clarification—never unlock all tools just to rescue an empty search.

## Choosing Top-K and Thresholds by Risk

`maxResults` controls how many tool references come back from a search turn. Smaller K lowers tokens and noise at the risk of missing the right tool; larger K boosts Recall and cost while potentially making selection harder.

Evaluate `K = 1, 3, 5, 10` on the same golden set and same model. Record:

1. `Recall@K` and `Hit@K`.
2. `MRR`/`nDCG@K`.
3. Post-retrieval tool-choice accuracy.
4. No-tool false positives.
5. Tool definition tokens, search latency, and total cost.

Illustrative table with **hypothetical numbers showing trade-offs**, not a Spring AI benchmark:

| K | Recall@K | Wrong-tool execution | Avg tool tokens | Notes |
|---|---|---|---|---|
| 1 | 0.78 | 0.02 | 500 | Fast, but misses multi-tool queries. |
| 3 | 0.91 | 0.03 | 1,200 | Better balance. |
| 5 | 0.96 | 0.05 | 1,900 | Higher recall, more distracting candidates. |
| 10 | 0.98 | 0.09 | 3,500 | Diminishing recall gains, rising confusion. |

Do not pick `K=5` merely because documentation examples use 5. If your catalog has many tools in the same domain or workflows need multiple tools, optimal K may differ. For write tools, wrong-tool execution demands a very low tolerance and independent safeguards.

### How to Tune Thresholds

For Lucene, raise `min-score-threshold` from the `0.25` default to suppress weak hits and check Recall. For `DecisionToolIndex`, tune `applicabilityThreshold` and `minimumRelevance` against no-tool and hard-negative cases. For `VectorToolIndex`, choose top-K and apply a similarity cutoff at the index/adapter layer if needed based on your `VectorStore` and embedding model.

Never reuse one numeric threshold across different index types. Lucene scores, vector similarity scores, and `DecisionModel` probabilities sit on completely different scales.

## Combining Lexical, Semantic, and Decision Models

For large catalogs, a two-stage pipeline is often far more practical than forcing a decision model to scan hundreds of tools:

~~~mermaid
flowchart LR
    A[Query] --> B[Auth and capability filter]
    B --> C[Lexical or Vector retrieval]
    C --> D[Top 10-20 candidates]
    D --> E[Decision model or reranker]
    E --> F[Top 1-5 relevant]
    F --> G[Model tool selection]
    G --> H[Execution authorization]
~~~

This is an extensible pattern implemented by the application when needed, not a built-in default hybrid class in Spring AI 2.1.0.

You can combine Lucene and Vector results using Reciprocal Rank Fusion (RRF), which merges by rank rather than mixing incompatible raw scores:

~~~text
RRF(tool) = SUM[ 1 / (c + rank_in_index(tool)) ]
~~~

Here `c` is a smoothing constant tempering top-rank dominance, summed only over indexes that actually returned the tool. After merging, apply metadata/authorization filters and optionally rerank. When combining multiple indexes, resolve duplicate names and differing namespaces/MCP servers; internal identifiers should be more stable than display names.

### When Is Reranking Needed?

Reranking helps when candidates are semantically close yet carry different business impact:

- `getInvoiceStatus` vs. `createInvoice`.
- `lookupCustomer` vs. `deleteCustomer`.
- `checkRefundEligibility` vs. `issueRefund`.
- `getShipmentTracking` vs. `cancelShipment`.

The reranker must see descriptions and read/write/risk metadata to tell them apart. An independent execution gate is still mandatory because rerankers can still err.

## The Eligible Catalog Must Be Filtered Before Indexing

Form the candidate tool set from the intersection of three conditions:

~~~text
EligibleTools(request)
  = RegisteredTools
    ∩ ToolsAllowedByPrincipalAndTenant
    ∩ ToolsEnabledForWorkflow
~~~

Only tools valid for the request should enter the session index. Beyond permissions, you can scope by domain, feature flags, or workflow stage—while keeping hard permission filters distinct from soft relevance filters.

Never index every tool and hope semantic search fails to surface sensitive ones. Tool names and descriptions can leak internal capabilities, and execution remains exposed if a resolver gap exists.

### Re-Verify Before Callback Execution

Even when the index is properly filtered, user permissions can change between search and tool invocation. The application service must check:

- Whether the user and tenant actually own or have rights to the target resource.
- Whether the tool is still permitted in the active workflow.
- Whether the input schema and business constraints hold.
- Confirmation or approval for side-effecting operations.
- Rate limits, quotas, idempotency, and auditing as needed.

Spring AI provides a resolution fallback option. By default `spring.ai.tools.resolution.fallback.enabled=false`, so the manager executes only tools attached to the request. If fallback is enabled, `ToolCallbackResolver` can resolve a tool by name even when it was not attached to the request. That can bypass the chosen candidate set; enable it only if the resolver enforces exact per-request permissions.

### Session IDs, Caching, and Permission Revocation

`ToolSearchToolCallingAdvisor` stores indexes per session. By default it uses `LruEvictionStrategy(1000)`; it also supports TTL, AlwaysEvict, NeverEvict, and calling `advisor.evictSession(sessionId)` to release an index.

Never share a session ID between two different users. When a user changes roles, logs out, or loses permissions, update the tool catalog and actively evict the session when needed. The `referenceToolNameAccumulation` setting (default `true`) helps multi-turn workflows keep discovered tools, which makes execution-time permission checks even more important since a previously allowed tool may no longer be permitted.

The advisor uses a fingerprint of tool names and descriptions to detect catalog changes and re-index, but never rely on it as a permission-revocation mechanism. Session and request context must always reflect current permissions.

## Index Lifecycle and Quality When the Catalog Changes

Dynamic catalogs change when:

- New tools are deployed, or names/descriptions are edited.
- An MCP server disconnects or adds tools.
- User/tenant permissions change.
- Feature flags toggle.
- Embedding models or tokenizers change.

A stale index can return tools that no longer exist or miss newly added ones. Manage catalog versions, re-index policies, and search error handling when tools are removed.

| Change | What to verify |
|---|---|
| New tool added | Appears in relevant query results after catalog refresh. |
| Tool disabled | Disappears from search and is blocked on dispatch attempts. |
| Description edited | Relevant queries shift ranking as expected. |
| Role revoked | Existing sessions can no longer execute forbidden tools. |
| Vector model changed | Re-embed cleanly without mixing incompatible old and new vectors. |
| MCP server offline | Clear error, safe fallback, and no accidental call to a same-named tool on another server. |

Run both index versions against the same golden set before full rollout, especially when changing embedding models or editing many tool descriptions.

## Measuring Real-World Performance

Break down latency and cost across stages:

| Metric | How it helps |
|---|---|
| Index build/refresh time | Measures session initialization latency and embedding cost. |
| Search latency p50/p95/p99 | Responsiveness when users ask questions. |
| Decision-model latency | Cost of a rerank or abstention round. |
| Search tool calls per turn | How often the model has to search before choosing. |
| Indexed tools per session | Effective catalog size, impacting memory and cost. |
| Search top-K size | Actual candidates returned, which may be under `maxResults`. |
| Tool definition tokens | Tokens saved or spent when expanding definitions. |
| End-to-end user-turn latency | Net impact including any extra model round-trips. |
| Wrong tool / denied tool | Signal of retrieval bugs or policy/authorization mismatches. |

Per Spring AI documentation, example progressive-disclosure benchmarks report roughly 34–64% token savings on certain model setups. That reflects a specific benchmark, not a guarantee for every catalog. Re-measure with your own tools and provider, tracking both tokens and added search latency.

Logs should record request/run IDs, anonymized session IDs, index type, catalog version, candidate tool names, and scores/ranks. Never log raw tool arguments, sensitive payloads, tenant secrets, or personal data just to compute metrics.

## Designing Offline and End-to-End Tests

### Offline Retrieval Tests

Decouple `ToolIndex` from the answer-generating model. Create an evaluation session, index fixed tool references, and run a consistent batch of search queries. Collect `toolReferences` from `ToolSearchResponse` to compute `Recall@K`, `MRR`, `nDCG@K`, and no-tool metrics.

~~~java
ToolSearchRequest request = new ToolSearchRequest(
        "eval-session-001",
        "Look up shipment status for order ORD-321",
        5,
        null
);

ToolSearchResponse response = toolIndex.search(request);

List<String> retrievedToolNames = response.toolReferences().stream()
        .map(ToolReference::toolName)
        .toList();
~~~

This tests the index only; it does not verify which tool the model ultimately calls. Call `indexTools` for the session before searching, and call `clearIndex` or use a fresh session ID per test case to avoid cross-contamination.

### Model Tool-Selection Tests

Run the same dataset through `ChatClient` with `ToolSearchToolCallingAdvisor`. Use fake `ToolCallback` instances or a sandbox service to record invoked tool names and arguments without causing real side effects. Verify:

1. Does the model call `toolSearchTool` when needed?
2. From search results, does the model call the right business tool?
3. On no-tool queries, does the model stop without invoking business tools?
4. Are arguments schema-valid and compliant with business rules?
5. When multiple tools are needed, which tools are called and in a valid order?
6. For write tools, do authorization and confirmation block properly?

Repeat runs or use multiple seeds if your provider supports them, since model outputs vary. Report averages, distributions, and sample counts. Never treat a few manual prompts as proof that a strategy works well.

### Scenario Groups for Your Regression Suite

| Group | Expected verification |
|---|---|
| Exact tool name | Regex/Lucene finds the tool by canonical name. |
| Vietnamese synonyms | Vector/Decision preserves Recall when tool names are in English. |
| Queries with IDs, abbreviations | Lucene does not drop matches due to tokenization or punctuation. |
| Read vs. write | Read queries never cause the model to execute write tools. |
| Hard negatives | Lookalike tools are cleanly distinguished. |
| No-tool queries | No business tools are wrongly proposed or called. |
| Multi-tool requests | Full recall across all essential tools. |
| Different roles/tenants | Out-of-scope tools are neither shown nor executed. |
| Mid-session role revocation | Session eviction and execution guards take effect. |
| Catalog name/description edits | Index refreshes to reflect updated metadata. |
| MCP tool removed or offline | Old tool is never called; clean, safe error handling. |
| Search returns zero results | Honest reply or clarification without bypassing allowlists. |
| VectorStore failure | Safe search fallback or temporary unavailability notice. |
| Concurrent sessions | Candidates and data never bleed across users. |
| Varying top-K/thresholds | Accurate metrics recorded alongside configuration version. |

## Practical Process for Choosing an Index in Production

Follow this order:

1. **Build a clear tool catalog:** names and descriptions must distinguish capabilities, usage conditions, and read/write impact.
2. **Filter by permissions and workflow:** determine eligible tools per request rather than relying on semantic scores for access control.
3. **Assemble a golden set:** include positive queries, paraphrases, hard negatives, and labeled no-tool cases.
4. **Measure a baseline:** run Regex and Lucene first; record `Recall@K`, wrong-tool rate, no-tool accuracy, latency, and tokens.
5. **Evaluate Vector and Decision:** compare on the same dataset, including embedding and decision-model latency.
6. **Tune top-K and thresholds:** pick settings balancing metrics against business risk.
7. **Run end-to-end tests:** use fake callbacks to verify selection, arguments, permissions, and final responses.
8. **Roll out to shadow/canary:** collect real metrics scrubbed of sensitive data; keep rollback ready if quality drops.
9. **Monitor drift:** watch catalog edits, new query patterns, frequently confused tools, and performance over time.

### Hands-On Exercise

Build a catalog of at least 20 tools covering order management, invoicing, inventory, refunds, and shipping. Include easily confused pairs in each group such as `getRefundEligibility`/`issueRefund` and `getInvoiceStatus`/`createInvoice`.

Create 60 test cases spanning exact queries, paraphrases, no-tool prompts, unauthorized requests, and multi-tool tasks. Run `RegexToolIndex`, `LuceneToolIndex`, `VectorToolIndex`, and `DecisionToolIndex` across `K = 1, 3, 5`. Compute `Hit@K`, `Recall@K`, `MRR`, no-tool accuracy, wrong-tool execution rate, and p95 latency.

Edit the descriptions of two confused tools, re-run the same dataset, and compare results. Next, change the role of an active session, evict the index, and confirm the revoked tool is neither returned nor executed. Finally, test an eligibility-only refund inquiry to prove the system does not invoke the side-effecting tool automatically.

The exercise is complete when you can explain your index choice with measured data rather than assuming one feels “smarter.”

## Pre-Deployment Checklist

- [ ] Evaluated whether the catalog is large enough to need `ToolSearchToolCallingAdvisor`.
- [ ] Clear understanding of the `toolSearchTool` → `ToolIndex.search` → disclose definitions → model tool call flow.
- [ ] Selected Regex/Lucene/Vector/Decision based on query and catalog characteristics.
- [ ] Not assuming scores from different indexes share the same scale.
- [ ] Descriptions clearly distinguish read/write behavior, preconditions, and side effects.
- [ ] Golden set covers positive, hard-negative, no-tool, and multi-tool queries.
- [ ] Measured `Hit@K`, `Recall@K`, `MRR` or `nDCG@K`, alongside no-tool accuracy.
- [ ] Measured post-retrieval tool-choice accuracy and argument validity.
- [ ] Tuned K/thresholds on the same dataset; documented token/latency trade-offs.
- [ ] Tool index includes only tools eligible for the user/tenant/workflow.
- [ ] Authorization, confirmation, and business validation remain enforced at execution time.
- [ ] Permissive resolver fallback is not enabled to bypass the allowed tool set.
- [ ] Session IDs are never shared across users; role changes are handled.
- [ ] Catalog version, re-index, and eviction policies exist for tool-set updates.
- [ ] Custom hybrid/reranking pipelines are not treated as built-in Spring AI APIs.
- [ ] Regression tests cover drift, stale tools, MCP errors, and concurrent sessions.
- [ ] No sensitive data written to index logs or traces.

The core lesson is that a good index puts the right tools into the right context so the model can choose cleanly, while the application retains authority over execution. Measure both retrieval quality and end-to-end outcomes, especially for side-effecting tools. As the catalog evolves, re-evaluate and tune your indexing strategy using real data.

## References

- [Spring AI 2.1.0 – Tool Search Tool: strategies, API, and configuration](https://docs.spring.io/spring-ai/reference/api/tools/tool-search-tool.html)
- [Spring AI 2.1.0 – Dynamic Tool Discovery guide](https://docs.spring.io/spring-ai/reference/guides/dynamic-tool-search.html)
- [Spring AI 2.1.0 – Tool Calling, ToolCallbackResolver, and resolution fallback](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 – ToolCallingAdvisor and the single-ToolAdvisor invariant](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI ToolIndex API – JavaDoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/toolsearch/ToolIndex.html)
- [Spring AI ToolSearchResponse API – JavaDoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/tool/toolsearch/ToolSearchResponse.html)
