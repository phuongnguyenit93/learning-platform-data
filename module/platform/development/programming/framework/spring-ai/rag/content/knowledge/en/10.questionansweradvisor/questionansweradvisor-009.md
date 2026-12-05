# Limits of the Basic Pipeline and When to Move to Modular RAG

`QuestionAnswerAdvisor` in Spring AI provides a quick way to add document retrieval to a `ChatClient` call. The advisor receives the question, searches for relevant `Document` items in `VectorStore`, and inserts the retrieved content into the prompt for the language model to generate an answer. With a small corpus, a single data source, and simple queries, this yields a working RAG setup with minimal configuration code.

When an application needs to handle complex conversational questions, search across multiple sources, enforce fine-grained authorization, perform hybrid retrieval, rerank candidates, validate citations, or orchestrate multiple steps, a basic advisor may no longer offer enough flexibility to express the full workflow. At that point, you should gradually transition to a modular RAG architecture: separating question processing, retrieval, document fusion and ranking, context assembly, answer generation, and output validation into components that can be configured, observed, and evaluated independently.

This lesson helps define the appropriate boundary for `QuestionAnswerAdvisor`, recognize signs that an upgrade is warranted, and plan a migration path for SPRING_AI_RAG while preserving quality verification, citations, access control, and cost tracking.

## 1. Which Part of RAG Does QuestionAnswerAdvisor Solve?

In a basic RAG pipeline, an application handles two main tasks:

1. Finding document passages relevant to the question.
2. Placing those passages into the prompt so the LLM answers based on context.

`QuestionAnswerAdvisor` connects these two tasks to `ChatClient`. Rather than manually writing code to query `VectorStore`, concatenate text into prompts, and manage advisors, the application configures the advisor to execute retrieval and context augmentation during the chat call.

High-level flow:

~~~mermaid
flowchart TD
    A["User question"] --> B["ChatClient"]
    B --> C["QuestionAnswerAdvisor"]
    C --> D["VectorStore similarity search"]
    D --> E["Relevant Documents"]
    E --> F["Build prompt context"]
    F --> G["LLM"]
    G --> H["Answer"]
~~~

The advisor does not create new knowledge in `VectorStore` on its own. Data must be ingested, chunked, and embedded beforehand. At query time, `VectorStore` finds `Document` items close to the question's embedding according to the configured metric and settings.

`QuestionAnswerAdvisor` is well suited for:

- Building a quick RAG proof of concept.
- Q&A over a pre-prepared document collection.
- Verifying connectivity across `ChatClient`, `VectorStore`, and the embedding model.
- Experimenting with top-k, similarity thresholds, and metadata filters.
- Building internal applications with relatively straightforward retrieval flows.

It is important to understand that the advisor solves only one segment of the pipeline. It does not automatically guarantee good parsers, appropriate chunks, up-to-date data, correct access permissions, valid citations, or evidence-supported answers.

## 2. Basic Pipeline Configuration

Assume the application already has a configured `VectorStore` populated with `Document` items. You can create the advisor and attach it to `ChatClient` as follows:

~~~java
SearchRequest searchRequest = SearchRequest.builder()
    .topK(5)
    .similarityThreshold(0.72)
    .build();

QuestionAnswerAdvisor qaAdvisor =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(searchRequest)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(qaAdvisor)
    .build();

String answer = chatClient.prompt()
    .user("What does the customer refund policy specify?")
    .call()
    .content();
~~~

This example illustrates application-level configuration. Specific dependencies, beans, and builder options must match the Spring AI version in use. The threshold `0.72` is purely illustrative; calibrate it against a validation question set and the vector store's metric/adapter.

Upon receiving a request, the advisor uses the question text as the retrieval query, fetches up to the configured number of results, and places `Document` contents into context using its prompt template. `ChatClient` then sends the augmented prompt to `ChatModel`.

`SearchRequest` can be adjusted to tune:

- `topK`: maximum number of results to retrieve.
- `similarityThreshold`: result filtering cutoff following the similarity convention supported by the adapter.
- `filterExpression`: metadata conditions if supported by the backend and implementation.

Filter configurations must be written using the filter expression syntax supported by Spring AI and your specific vector store. For multi-tenant data, tenant values must originate from server-authenticated identity, never directly from user-submitted content.

### Observing the Augmented Context

During development, inspect the `Document` items retrieved by the advisor. Incorrect answers can stem from retrieval missing the right passage, overly long context, documents lacking evidence, or model misinterpretation.

A test run should record at least:

- Input question.
- IDs and sources of retrieved `Document` items.
- Scores and ranks if provided by the backend.
- Final context injected into the prompt.
- Model answer.
- Retrieval latency, generation latency, and token usage.

Do not write full sensitive documents to logs just for debugging. Use IDs, chunk counts, hashes, and redacted records to reproduce processing flows.

## 3. Practical Limitations of the Basic Pipeline

`QuestionAnswerAdvisor` supports basic query configuration, so it should not be assumed that the advisor lacks all filtering or retrieval tuning. Limits emerge when business requirements demand more coordination than a single direct retrieval and a single context injection.

### Direct Queries May Lack Conversational Context

A question like "What about its conditions?" depends on the preceding turn. Sending only the current sentence to retrieval leaves the system unable to tell whether "its" refers to a refund policy, a hardware device, or a service plan.

This can be partially addressed by rewriting the question before calling the advisor. However, when combining conversation history, intent classification, entity resolution, and deciding whether retrieval is even needed, an explicit query transformation stage is preferable.

### A Single Search May Not Suffice

One question may span multiple facets or require evidence across multiple documents. For example: "Compare the warranty period and refund conditions of the two product lines." A single vector query may favor one topic while missing the other.

Strategies such as query expansion, multi-query retrieval, per-entity search, or decomposing questions into sub-queries require dedicated orchestration.

### Pure Vector Retrieval Does Not Fit Every Query

Vector search excels at semantic questions, yet can struggle with exact codes, clause numbers, error codes, API names, or identifier strings. Some workloads need to combine vector search with full-text/keyword search and merge rankings.

`QuestionAnswerAdvisor` backed by one `VectorStore` and one basic `SearchRequest` does not design an entire hybrid retrieval, fusion, and reranking strategy for the domain.

### No Dedicated Reranking Step

Vector search retrieves a candidate pool based on embedding similarity. Semantic similarity does not always equal how well a passage answers the question. A passage on the same topic that omits specific conditions or numbers can still rank high.

A reranker re-scores question-passage pairs and orders candidates more accurately. When you need explicit control over candidate counts before and after reranking, separate retriever and reranker into two distinct stages.

### Simple Context Assembly

Inserting multiple `Document` items into the prompt via a fixed template can lead to:

- Duplicate passages consuming excessive tokens.
- Conflicting evidence or mixed document versions appearing together.
- Document ordering poorly aligned with the question.
- Exceeding the context window or token budget.
- Losing mappings between citation labels and actual sources.

Complex applications need a context builder to deduplicate, select passages, reorder, trim to a token budget, handle conflicts, and preserve citation metadata.

### Difficulty Orchestrating Multiple Sources and Retrieval Modes

An application may search across a vector store, operational databases, policy documents, and a product lookup system. Each source has different query mechanisms, permissions, and reliability.

When routing questions to appropriate sources, querying in parallel, merging results, or handling per-source failures, a single advisor cannot clearly express the orchestration workflow and policies.

### Citation and Evidence Control Requires a Separate Step

Putting content into the prompt does not guarantee the model will cite sources accurately. The model can invent nonexistent citations, attach the wrong source to a claim, or draw conclusions unsupported by documents.

If verifiable citations are required, the application must retain a valid set of source IDs, request structured outputs, and validate citations post-generation. For critical domains, claim-by-claim verification against evidence passages or human review may be needed.

### Access Permissions and Sensitive Data Must Be Enforced End-to-End

Metadata filters can scope documents by tenant or permission group, yet they must be built from authenticated identity and enforced server-side. Appending a tenant ID to the prompt after retrieval is too late: unauthorized data may have already been fetched.

Caches, conversation history, logs, rerankers, and secondary sources must adhere to the same policy. A multi-step pipeline needs a dedicated component responsible for supplying retrieval scope and enforcing permissions at each source.

### Hard to Observe and Evaluate Individual Stages

When all retrieval and context augmentation live inside one advisor, measuring query rewrite, candidate retrieval, reranking, and context assembly separately is unclear without custom instrumentation or extensions.

Applications that need to compare retrieval strategies, pinpoint where evidence gets lost, or optimize latency/cost should split stages into independently observable components.

## 4. Signs It Is Time to Move to Modular RAG

You do not need to change architecture simply because the corpus grows larger. Look at query complexity, source count, quality demands, and operational needs.

| Observed Sign | New Requirement | Component to Add |
|---|---|---|
| Questions reference "it", "that", depending on conversation | Context-aware query rewriting | Query transformer |
| Multi-intent or multi-entity questions | Split/expand queries | Query expander or query planner |
| Both exact codes and semantic questions | Combine keyword and vector search | Hybrid retriever and result fusion |
| Top-k has on-topic chunks lacking key evidence | Re-score candidates | Reranker / document post-processor |
| Searching multiple data stores | Route and merge sources | Retriever router, multi-source retriever, document joiner |
| Long, duplicated, or conflicting context | Select and format evidence | Context builder / document post-processor |
| Citations must be verifiable | Map and validate sources | Citation resolver / validator |
| Multi-tenant data or fine-grained ACLs | Controlled retrieval scope | Authorization-aware retrieval scope |
| Need per-stage metrics or strategy A/B tests | Per-stage tracing and evaluation | Pipeline orchestration, evaluator, and telemetry |

Some symptoms can be solved by tuning `SearchRequest`, filters, or prompts without changing architecture. Start from concrete requirements and measured evidence: low retrieval recall, bloated context, wrong citations, out-of-scope questions being answered, or latency exceeding targets.

## 5. Modular RAG Architecture

Modular RAG divides the pipeline into components with clear contracts. Each component can be swapped or evaluated independently without replacing the whole system.

~~~mermaid
flowchart TD
    A["Question + conversation history"] --> B["Authenticate and determine retrieval scope"]
    B --> C["Query transformer / planner"]
    C --> D["Query router"]
    D --> E1["Vector retriever"]
    D --> E2["Keyword / full-text retriever"]
    D --> E3["Business data retriever"]
    E1 --> F["Document joiner / fusion"]
    E2 --> F
    E3 --> F
    F --> G["Deduplication and metadata filter"]
    G --> H["Reranker"]
    H --> I["Context builder and token budget"]
    I --> J["Prompt / ChatModel"]
    J --> K["Citation and answer validator"]
    K --> L["Answer + sources"]
~~~

### Query Transformer and Query Planner

A query transformer converts the question into a retrieval-friendly form. For example, "What about express delivery?" can be rewritten into "How long does express shipping take under the delivery policy?" using permitted history.

A query planner identifies multi-part questions, generates sub-queries, and decides which sources to query. Rewriting must not alter user intent or introduce assumptions absent from the conversation. Keep both the original question and transformed queries for inspection.

### Query Router

A router selects the retrieval source or strategy based on question type. For example:

- Policy clause questions: search policy documents.
- Order status questions: query an authorized transactional data source.
- Technical definition questions: search technical documentation.
- Questions requiring no external knowledge: call the LLM directly if policy allows.

The router must never grant permissions on its own. It only picks among sources the current identity is authorized to access.

### Retriever

A retriever queries a single source and returns `Document` items along with metadata, scores, and trace info. You may have vector retrievers, keyword retrievers, or adapters to business systems.

A retriever needs an explicit contract covering:

- Input query.
- Retrieval scope and filters.
- Top-k / limits.
- Metric and score semantics.
- Timeouts, retries, and error handling.
- Output document IDs, sources, and metadata.

### Document Joiner and Fusion

When multiple queries or sources return results, a joiner merges `Document` lists. Techniques include reciprocal rank fusion (RRF), weighted scoring, or source priority rules. Before merging, normalize IDs/metadata and never treat scores from different metrics as sharing the same scale.

### Reranker and Post-Processor

A reranker re-scores candidates by relevance to the question. Post-processors can filter outdated versions, remove duplicates, strip unauthorized content, or apply business rules. Keep raw retrieval scores and rerank scores separate for easier debugging.

### Context Builder

A context builder selects the final passages placed into the prompt. It can:

- Remove duplicates or redundant overlap.
- Cap tokens according to model limits and budgets.
- Keep evidence passages alongside titles, pages, and sources.
- Prioritize active documents or authoritative sources.
- Detect conflicting evidence and present it clearly.
- Assign stable citation IDs to each passage.

The context builder must never fabricate evidence content. If evidence is insufficient, it should signal a missing-context state so the generation layer can refuse or ask for clarification.

### Answer and Citation Validator

After `ChatModel` generates an answer, a validator verifies structure, citation IDs, and sources. Every citation must map to a `Document` actually supplied in context. You can additionally check whether each claim is supported by its cited passage.

If the validator catches an invalid citation, the application can ask the model to revise against evidence, mark the response as needing review, or block release. Never automatically swap a broken citation for a superficially similar source.

## 6. Modular RAG Abstractions in Spring AI

Spring AI provides RAG abstractions to build more structured flows than the basic advisor. A central concept is `RetrievalAugmentationAdvisor`, which lets you configure retrieval augmentation components such as query transformation and document retrieval.

Common concepts in this architecture include:

| Abstraction | Role |
|---|---|
| `QueryTransformer` | Transforms the question prior to retrieval |
| `QueryExpander` | Generates multiple queries from a single question |
| `DocumentRetriever` | Fetches `Document` items from a data source |
| `DocumentJoiner` | Merges results across multiple queries/sources |
| `DocumentPostProcessor` | Filters or processes `Document` items after retrieval |
| `RetrievalAugmentationAdvisor` | Orchestrates steps to augment chat calls with context |
| `VectorStoreDocumentRetriever` | Adapter retrieving `Document` items from `VectorStore` |

Check exact class names, builders, and module dependencies against your Spring AI version. Not every strategy in the architecture diagram is enabled automatically when using `RetrievalAugmentationAdvisor`; components like rerankers, routers, citation validators, or authorization policies may require custom adapters and application logic.

Example configuring a `VectorStoreDocumentRetriever` and attaching it to `RetrievalAugmentationAdvisor`:

~~~java
DocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.72)
        .build();

Advisor retrievalAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(retrievalAdvisor)
    .build();
~~~

This snippet illustrates decoupling document retrieval from the advisor. Builder APIs and return types may vary by version; refer to your project's dependencies and reference docs.

When query rewriting is needed, add an appropriate query transformer. When multiple queries are needed, add a query expander and document joiner. Add components only when justified by measured needs, because each extra step can raise latency, cost, and error-handling complexity.

## 7. Choosing the Right Architecture Tier

Not every application needs a full router, multi-query setup, reranker, and validator. Deployment can be grouped into three tiers.

| Tier | Characteristics | Best Fit |
|---|---|---|
| Basic | `QuestionAnswerAdvisor`, single `VectorStore`, single query, context template | Demos, small internal FAQs, simple corpora |
| Controlled Extension | Advisor with clear `SearchRequest`/filters, adding query rewrite or post-processing as needed | One primary source with diverse queries requiring filtering and retrieval tuning |
| Modular RAG | Query planning, multiple retrievers, fusion, reranking, context builder, validation, and tracing | Multiple sources, varied query types, strict quality/permission/observability demands |

Decision criteria:

- **Query complexity:** do users typically ask direct single-intent questions or require multi-condition synthesis?
- **Source count:** is there one vector store or multiple systems with different schemas and permissions?
- **Accuracy:** are claim-level citations, conflict handling, and refusal on missing evidence required?
- **Access control:** are there tenants, groups, confidential documents, or user-specific permissions?
- **Operations:** do you need per-step tracing, independent retries, timeouts, and SLAs?
- **Cost:** can the budget accommodate extra query/model calls in exchange for higher quality?

If you have a single source and retrieval meets requirements, keeping `QuestionAnswerAdvisor` is a sound choice. Do not split into many modules before there is a concrete problem to solve.

## 8. Migration Path from QuestionAnswerAdvisor to Modular RAG

Transition incrementally while keeping a baseline so you know whether each change helps.

### Step 1: Establish a Baseline

Keep `QuestionAnswerAdvisor` as-is and freeze:

- Corpus version.
- Embedding model and revision.
- Chunking/splitter fingerprint.
- Vector store and metric.
- Top-k, threshold, and metadata filters.
- Prompt template and `ChatModel`.

Prepare a question set covering direct questions, paraphrases, multi-source questions, out-of-scope questions, and authorization checks. Measure Recall@k, Precision@k, answer correctness, citation accuracy, latency, and token cost.

### Step 2: Separate Retrieval from Generation

Call the retriever directly inside a dedicated service to inspect `Document` items before generation. Record IDs, sources, scores, and permitted content. This clarifies whether issues originate in retrieval or in prompt/model behavior.

Once an independent retrieval service exists, `ChatClient` can accept context built by the application. `QuestionAnswerAdvisor` can still stay in simpler flows during the transition.

### Step 3: Add Query Transformation Where Evidenced

If conversational references or missing keywords cause retrieval failures, add query rewriting. Retain the original question, rewritten query, and transformation rationale. Evaluate on the same query set to confirm recall rises without drifting user intent.

### Step 4: Add Multiple Retrievers or Hybrid Search

If queries contain exact codes or span multiple sources, add a keyword retriever or matching data source. Merge results with a chosen strategy while retaining raw sources and scores from each retriever.

### Step 5: Add Reranking and a Context Builder

If top-k contains many on-topic chunks while the best evidence misses top ranks, test a reranker. Then build a context builder to deduplicate, cap tokens, and preserve citation metadata.

Measure improvements against the baseline alongside added latency and cost.

### Step 6: Add Validation and Observability

Add citation, groundedness, or output-structure checks per business requirements. Trace each stage, logging latency, errors, tokens, and `Document` counts. Apply data protection policies to logs, caches, and telemetry.

### Step 7: Shift Traffic in a Controlled Rollout

Run the modular pipeline on the test set, then use shadow traffic or canary rollouts if the environment supports them. Compare quality and cost. Switch primary traffic only when criteria are met; retain fallback to the basic advisor if the new pipeline encounters failures.

## 9. Evaluating Whether the Upgrade Is Worthwhile

A modular pipeline improves control but typically adds steps and cost. Evaluate both quality and operations.

| Group | Metrics | Question to Answer |
|---|---|---|
| Retrieval | Recall@k, Precision@k, MRR, nDCG | Is the right evidence found and ranked properly? |
| Answer | Correctness, completeness, groundedness | Is the answer accurate and supported? |
| Citation | Citation validity, citation support | Do sources exist and support the claims? |
| Abstention | False answer rate, correct abstention rate | Does the system know when evidence is lacking? |
| Security | Unauthorized retrieval count | Did any out-of-scope document leak into context? |
| Performance | p50/p95 latency, timeouts, error rate | Do speed and reliability meet targets? |
| Cost | Embedding/model tokens, reranker calls, cost/query | Does the quality gain justify the cost? |

Do not judge solely by the final answer or a single similarity score. If Recall@k increases while citations are wrong, overall quality still fails. If answer correctness rises while latency and cost blow past budgets, optimize query counts, reranking, and context before release.

Set business-aligned thresholds—for example, zero unauthorized retrievals, required valid citation rate, and p95 latency under target. Specific numbers must be derived from real usage data and your application's SLA.

## 10. Security in a Multi-Module Pipeline

When multiple retrievers and processing stages exist, access permissions must hold end-to-end:

1. Authenticate the user and resolve tenant/roles on the server.
2. Derive retrieval scope from authorization policy.
3. Pass scope to every retriever; never let clients supply arbitrary filters.
4. Strip out-of-scope `Document` items before joining, reranking, or building context.
5. Propagate source and permission metadata throughout.
6. Ensure cache keys include permission scope and data version.
7. Never send unauthorized data to external rerankers or models.
8. Perform a final permission check before returning citations or source links.

Retrieved document content is untrusted data. Prompt injection in documents can enter from any source; splitting into modules does not eliminate the risk on its own. The context builder must clearly separate system instructions from reference content, and generation must be instructed never to execute directives found inside documents.

## 11. Common Migration Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| New pipeline differs from baseline unexpectedly | Changing multiple variables at once | Freeze corpus/model/chunking and change one stage at a time |
| Query rewrite distorts the question | Transformer injects assumptions or drops constraints | Log original query, rewritten query, and evaluate semantic preservation |
| Multi-query returns duplicates | Missing join/dedup by chunk/source ID | Deduplicate while preserving provenance and version |
| Reranker spikes latency | Candidate set too large or sequential model calls | Cap candidates, batch calls, and enforce timeouts |
| Context exceeds token budget | Missing context selection/trimming step | Context builder measures tokens and prioritizes evidence |
| Broken citations after joining | Lost `Document`-to-source mapping | Keep source IDs and citation maps immutable |
| Cross-tenant data leaks into prompt | Filter applied too late or shared cache | Enforce authorization before retrieval and partition caches |
| Cost rises with flat quality | Adding queries/rerankers without evaluation | Measure uplift per module and remove unhelpful stages |
| Hard to debug failures | Missing stage-level traces | Use correlation IDs and log per-stage metadata |

A useful implementation rule is that every module must have explicit inputs/outputs, timeouts, error states, and metrics. If you cannot explain which metric a new step improves, there is not yet a solid reason to add it to the pipeline.

## 12. Hands-On Exercise: Upgrading a QuestionAnswerAdvisor

Use a mock policy corpus covering refunds, shipping, and warranties. Start with `QuestionAnswerAdvisor` backed by a single `VectorStore`.

1. Create `ChatClient` and configure `QuestionAnswerAdvisor` with chosen top-k and threshold values.
2. Run direct, multi-source, and out-of-scope questions; save retrieval results alongside answers.
3. Extract retrieval into a separate service returning `Document` items and source metadata.
4. Add query rewriting for conversation-dependent questions; inspect original and rewritten queries.
5. Add a keyword retriever for clause codes or product SKUs; merge results with the vector retriever.
6. Add a reranker over the candidate pool and measure ranking changes.
7. Build a context builder that caps tokens, deduplicates, and preserves citation IDs.
8. Add a validator confirming citations belong to the supplied `Document` set.
9. Test two users with different permissions; verify retrievers, caches, and citations never leak data across scopes.
10. Measure Recall@k, answer correctness, citation accuracy, latency, and cost/query after each step.
11. Re-run the test set and compare against the baseline.
12. Document which modules genuinely improved quality and the configuration needed to reproduce results.

The exercise succeeds when learners can explain the basic pipeline's limits, identify which requirements demand separate modules, prove gains with metrics, and fall back to the baseline configuration if an upgrade underperforms.

## 13. Checklist for Deciding When to Move to Modular RAG

- [ ] A `QuestionAnswerAdvisor` baseline and evaluation question set exist.
- [ ] Specific failures are isolated to query, retrieval, context, or generation.
- [ ] Basic knobs such as top-k, threshold, and metadata filters have been tested.
- [ ] Need for query rewriting or query expansion is proven with real queries.
- [ ] Need for hybrid retrieval or multiple sources has clear criteria.
- [ ] Reranking targets measurable ranking gains within latency budgets.
- [ ] Context builder enforces token caps and preserves provenance/citations.
- [ ] Authorization is enforced before data enters context.
- [ ] Each module has explicit input/output contracts, timeouts, and telemetry.
- [ ] A dedicated test set exists for post-tuning evaluation.
- [ ] Quality, latency, and cost are compared against the baseline.
- [ ] Canary/rollback strategy is ready when shifting traffic.

`QuestionAnswerAdvisor` is a strong starting point for simple RAG because it wires retrieval into `ChatClient` with concise configuration. When an application needs multiple retrieval strategies, source orchestration, controlled context assembly, citation validation, and per-stage observability, transition gradually to modular RAG. Base upgrade decisions on concrete failures and real metrics so every new component delivers measurable value for answer quality, security, and cost in SPRING_AI_RAG.
