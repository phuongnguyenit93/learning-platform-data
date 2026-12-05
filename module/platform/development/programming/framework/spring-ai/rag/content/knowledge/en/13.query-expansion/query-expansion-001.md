# QueryExpander and the Purpose of Finding Additional Phrasings

A user's question may be semantically accurate yet not use the exact wording that appears in the documents. A user asks “How long will it take to receive my order?”, while the document states “standard delivery time is 3 to 5 business days from handover to the shipping carrier”. If the system queries with only one phrasing, it may miss the relevant document chunk due to differences in vocabulary, sentence structure, or perspective.

QueryExpander solves this problem by transforming a single question into a list of queries with different phrasings or approaches. The system runs retrieval for each query and then merges the retrieved Documents. The goal is to increase the likelihood of finding relevant evidence, especially when the question is short, uses synonyms, contains inconsistent terminology, or covers multiple aspects.

In Spring AI, QueryExpander is an abstraction in the pre-retrieval stage. MultiQueryExpander is an implementation that uses ChatModel to generate semantic variants. This lesson covers how to use query expansion, how to distinguish it from query rewriting and query decomposition, how to integrate it into RetrievalAugmentationAdvisor, how to control semantic drift, and how to evaluate its effectiveness in SPRING_AI_RAG.

## 1. Why Is Query Expansion Needed?

Vector search relies on embeddings to find chunks whose representations are close to the question. An embedding model can handle many similar phrasings, but it does not guarantee that every term, internal name, abbreviation, or way of asking is mapped well.

For example, a user asks:

~~~text
How long will it take to receive my order?
~~~

In the documentation, the content might be written as:

~~~text
Standard delivery time is 3 to 5 business days from the moment
the order is handed over to the shipping carrier.
~~~

Possible phrasings to try:

| Phrasing Type | Alternative Query |
|---|---|
| Keep the original intent | How long will it take to receive my order? |
| Use policy terminology | What is the standard delivery time? |
| State the timing milestone | How many business days does it take from handover to the shipping carrier? |
| Use another way of asking | How many days does an order usually take to be delivered to the customer? |

Each query may find a different piece of evidence. The first query preserves the user's natural language; the second is closer to the document terminology; the third emphasizes the starting milestone for calculating time.

Query expansion is especially useful when:

- Users use synonyms or phrasings different from the documents.
- Documents and questions use different domain terminology.
- The question contains abbreviations, internal names, or multiple names for the same concept.
- A broad question can be approached from multiple angles.
- A single question has multiple aspects requiring separate evidence.
- Baseline retrieval misses relevant documents even though the corpus contains the answer.

Query expansion does not make the data in the vector store more complete. It only creates more ways to search within existing data. If the documents do not contain the answer, more queries will not create missing evidence.

## 2. What Does QueryExpander Do?

QueryExpander takes a Query object and returns a list of Query objects. Each element is a query used to search for documents. This contract allows replacing how variants are generated without rewriting the entire retrieval pipeline.

General flow:

~~~mermaid
flowchart TD
    A["Original question"] --> B["QueryExpander"]
    B --> C1["Original query"]
    B --> C2["Variant 1"]
    B --> C3["Variant 2"]
    B --> C4["Variant 3"]
    C1 --> D["Retrieval"]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> E["Document lists"]
    E --> F["DocumentJoiner"]
    F --> G["Merged Document set"]
    G --> H["Rerank / build context"]
~~~

QueryExpander operates before retrieval. It does not directly search for documents, does not generate embeddings for documents, and does not generate the final answer. Its responsibility is to provide multiple queries for downstream retrieval components.

In Spring AI, the QueryExpander interface has an expand(Query) method that returns List<Query>. An implementation can use deterministic rules, a terminology dictionary, an enterprise taxonomy, or a ChatModel to generate variants.

A good query expansion must preserve the intent of the question. Variants are allowed to rephrase wording, clarify terminology, or separate aspects already present in the request. They must not add conditions, assumptions, or facts that the user did not state.

## 3. Distinguishing Expansion, Rewrite, and Decomposition

These three techniques have closely related goals, but their outputs and usage differ.

| Technique | Output | Purpose |
|---|---|---|
| Query rewriting | A single rewritten query | Make the question clearer and better suited for retrieval |
| Query expansion | Multiple alternative or supplementary queries | Find additional phrasings and perspectives |
| Query decomposition | Multiple sub-queries for parts of the question | Break a complex question into parts that can be retrieved separately |

### Query rewriting

Rewriting usually produces a single standardized question. For example:

~~~text
Original question:
How long does this take?

Rewritten question:
What is the standard delivery time of an order?
~~~

Rewriting is suitable when the question lacks a subject or contains references to a previous conversation turn. In Spring AI, RewriteQueryTransformer and CompressionQueryTransformer solve these corresponding query transformation problems.

### Query expansion

Expansion keeps the original question and generates additional phrasings with the same search goal:

~~~text
1. How long does this take?
2. What is the standard delivery time?
3. How many business days does an order take from handover to the shipping carrier?
~~~

These queries are searched to broaden the chance of finding evidence. A variant does not necessarily have to be a more standardized question; it can approach the same topic using different vocabulary.

### Query decomposition

Decomposition splits a multi-part question into sub-queries with separate answers:

~~~text
Question:
Compare the delivery time and warranty period of the device.

Sub-queries:
1. What is the standard delivery time?
2. How long is the warranty period for the device?
~~~

These are two different pieces of information, not two equivalent ways of saying the same thing. After retrieval, the application needs to preserve the relationship between each sub-query and its corresponding part of the answer.

### Choosing the right technique

- Question is ambiguous due to missing conversation context: prefer rewrite or compression.
- Question has clear intent but terms have multiple phrasings: use expansion.
- Question has multiple independent requirements: use decomposition.
- Question contains an identifier or exact string: combine with keyword search; do not expect expansion to replace exact search.

Techniques can be combined, but you must track their order and avoid generating too many redundant queries.

## 4. Query Expansion Strategies

Query expansion can be performed using deterministic rules or a language model.

### Dictionary and synonym expansion

The application maintains a list of equivalent terms within the business domain.

For example:

| Original Term | Variants |
|---|---|
| refund | money back, reimbursement |
| fast shipping | quick delivery, express delivery |
| warranty | guarantee, warranty period |
| password reset | recover password, reset password |
| vector store | vector index, vector database |

The advantage is that results are easy to control, fast, and do not require calling an LLM. The disadvantage is that the dictionary must be maintained, may miss new expressions, and struggles with complex natural-language questions.

You should not replace words in a question mechanically. A word can have multiple meanings depending on context. Dictionaries should be domain-specific and tested against real questions.

### Terminology and taxonomy expansion

A term may have an official name, abbreviation, legacy name, or product name. For example, a question about “MFA” might need variants such as “multi-factor authentication” or “two-step verification”.

A taxonomy can describe relationships between parent/child concepts, products, error types, or policy groups. When expanding, only use valid relationships in a managed taxonomy. Do not automatically treat two closely related concepts as synonyms.

### LLM-based expansion

An LLM can generate multiple semantically diverse queries from a single question. This approach is useful when it is impossible to list every phrasing in advance.

Spring AI provides MultiQueryExpander for this purpose. The component uses ChatClient to generate variants and allows customizing both the prompt and the number of queries.

### Multi-perspective expansion

A question can be phrased according to:

- Terminology used in the documentation.
- Words commonly used by users.
- Official names and abbreviations.
- Conditions or timelines being asked about.
- Related aspects of the same topic.

Perspectives must still serve the same information need. If a question asks about the refund deadline, do not expand into the complaint process or warranty conditions unless the user specifically asked for them.

## 5. MultiQueryExpander in Spring AI

MultiQueryExpander is an implementation that uses ChatModel to generate query variants with different phrasings. It helps retrieval approach content from multiple angles and increases the chance of finding relevant documents.

Configuration example:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .build();

List<Query> queries = queryExpander.expand(
    new Query("How long will it take to receive my order?")
);
~~~

Where:

- chatClientBuilder provides the ChatClient.Builder used to call the model.
- numberOfQueries sets the number of variant queries the expander is asked to generate.
- expand accepts the original Query and returns a list of Query objects.

By default, MultiQueryExpander includes the original query in the list. This behavior can be disabled if the application has a specific reason to do so:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(false)
    .build();
~~~

If the default is kept, the actual number of queries may be greater than the requested number of variants because the list also includes the original question. When measuring, record the actual number of queries after expansion rather than only recording the builder parameter.

The MultiQueryExpander prompt can be customized using promptTemplate. This is useful when you need to specify the language, variant style, domain terminology, or output format.

### Configuring ChatClient for expansion

Query expansion is a task for generating search queries. Output needs to be stable, low in creativity, and faithful to the constraints of the question. You should configure the model with a low temperature, such as 0.0 if supported by the provider, and test on a representative set of questions.

Do not ask the LLM to “generate as many questions as possible”. Set a finite number, require variants that differ in vocabulary while keeping the same information goal, and forbid adding information not present in the original question.

## 6. Integrating MultiQueryExpander with RetrievalAugmentationAdvisor

RetrievalAugmentationAdvisor can orchestrate query expansion alongside document retrieval and document joining. When a QueryExpander is present, the advisor expands the question and then performs retrieval for each query. Retrieval operations can run in parallel using a TaskExecutor configured on the advisor.

Configuration example:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .build();

DocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.70)
        .build();

Advisor retrievalAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(new ConcatenationDocumentJoiner())
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(retrievalAdvisor)
    .build();

String answer = chatClient.prompt()
    .user("How long will it take to receive my order?")
    .call()
    .content();
~~~

The example illustrates the main steps:

1. MultiQueryExpander generates a list of queries.
2. DocumentRetriever searches for Documents for each Query.
3. DocumentJoiner merges the result lists.
4. RetrievalAugmentationAdvisor passes the merged Document set into the context augmentation step.
5. ChatModel generates an answer based on the context.

These classes and builders belong to Spring AI's RAG module. You need to add the spring-ai-rag dependency and use imports/versions matching your project's BOM. The example above illustrates the Spring AI Reference 2.1.0 API; if your project uses a different version, check that version's API before copying the code.

### Role of DocumentJoiner

When multiple queries search the same data store, a Document may appear in multiple lists. Keeping all duplicates can cause repetition in the context and let one source occupy multiple slots.

ConcatenationDocumentJoiner concatenates the result lists, keeps the first occurrence when encountering duplicate Documents, and preserves the Document's score. This is a simple way to merge results across multiple queries.

When you need to combine rankings from different query lists, consider a rank fusion strategy suitable for your Spring AI version. Do not compare raw scores directly if they were computed from different queries or incompatible metrics. Record the rank and source query so post-merge results remain explainable.

## 7. Designing Controlled Expansion Prompts

Variant quality depends heavily on instructions given to the model. An overly open prompt can produce new questions that no longer share the same intent.

A good prompt should specify:

- Preserve the intent and scope of the original question.
- Generate diverse phrasings and avoid repeating the same sentence.
- Use domain terminology and synonyms appropriate for the data domain.
- Preserve proper nouns, identifiers, numbers, and stated conditions.
- Do not invent dates, locations, product types, or assumptions.
- Do not turn one question into multiple unrelated questions.
- Return results in a format that the component can parse.

Example natural-language instruction:

~~~text
Generate up to three alternative queries for the input question to search
documents in the service policy repository.

Each query must:
- Preserve the information goal of the original question.
- Use different phrasings or terminology.
- Prefer terminology likely to appear in the documentation.
- Preserve stated proper nouns, codes, numbers, and conditions.
- Not add new assumptions or requirements.
- Not repeat variants with the same meaning and structure.

Return only the list of queries in the required format.
~~~

This is suggested content for customizing promptTemplate; it is not the default prompt of MultiQueryExpander.

### Keeping the original query

The original query accurately reflects the user's intent. If you search only with model-generated variants, the system may lose an important term or shift focus.

The default includeOriginal setting keeps the original query. Only disable it when the application already has another step ensuring the original query is executed, or when there is a specific evaluation reason.

## 8. Controlling Semantic Drift

Semantic drift occurs when variants gradually change the meaning of the question. For example:

~~~text
Original question:
How long do I have to request a refund?

Appropriate variant:
How many days is the deadline for submitting a refund request?

Intent-drifting variant:
What are the conditions to qualify for a refund?

Scope-drifting variant:
What do I need to do to appeal a rejected refund decision?
~~~

The latter sentences relate to refunds but ask for different information. If included in the same expansion group, the system may retrieve documents outside the original need and create noisy context.

Semantic drift can be reduced by:

1. Keeping the original question in the query set.
2. Limiting the number of variants.
3. Using a prompt with constraints on goal and scope.
4. Checking important entities, numbers, deadlines, and conditions.
5. Filtering out duplicate or off-intent variants using rules or an evaluator.
6. Tracking which queries actually retrieve relevant evidence.
7. Testing questions with negations, exceptions, or multiple conditions separately.

Do not judge variants solely by how fluent they sound. A very natural sentence can still ask the wrong thing.

## 9. Handling Languages, Abbreviations, and Domain Terminology

For Vietnamese applications, questions and documents may use multiple ways of referring to concepts:

- “đăng nhập một lần” (single sign-on) and “SSO”.
- “xác thực đa yếu tố” (multi-factor authentication) and “MFA”.
- “đặt lại mật khẩu” and “reset password”.
- “kho vector” (vector store) and “vector database”.

Query expansion can generate variants keeping both Vietnamese and English terms if the corpus contains both. However, expansion must be distinguished from translation.

- Expansion creates multiple phrasings or perspectives.
- TranslationQueryTransformer translates the question into a language suitable for the embedding model.
- RewriteQueryTransformer produces a clearer query.
- CompressionQueryTransformer uses conversation history to produce a standalone query.

If the embedding model supports Vietnamese well, there is no need to translate every query into English. If a model is weak for a particular language, evaluate the translation strategy separately using the same question set and keep the original query for comparison.

For internal terminology, you can combine a managed dictionary with MultiQueryExpander. The dictionary preserves official names and codes; the LLM generates additional natural phrasings. Sensitive terms or identifiers should be controlled by deterministic rules rather than letting the model alter them.

## 10. Merging Results and Handling Duplicates

After running retrieval for multiple queries, the system may receive the same Document multiple times. Duplicates must be identified by a stable ID or source metadata, not just by displayed content.

Fields to retain in merged results:

| Field | Purpose |
|---|---|
| documentId/chunkId | Document chunk identifier |
| docId | Source document |
| source | Path or source identifier |
| version | Content version |
| queryId | Expansion query that found the chunk |
| rank | Position in that query's results |
| rawScore | Score returned by the backend |
| metric | Metric used to compute the score |

A Document found by multiple queries can be useful evidence: multiple phrasings finding the same chunk indicates good coverage. However, do not duplicate the Document in the context. You can store the hit count and list of queryIds in metadata or trace logs, then pass only one copy of the content into the context.

If queries use the same backend and metric, scores can be useful for diagnostics. However, scores from different queries do not necessarily share the same distribution. When merging, preserve original ranks and consider rank fusion instead of arbitrarily summing raw scores.

## 11. Cost, Latency, and Concurrency

Query expansion can improve recall but increases the number of operations. A single user call may trigger:

- One ChatModel call to generate variants if using MultiQueryExpander.
- Multiple retrieval calls corresponding to the Queries.
- Multiple query embedding operations depending on the embedding provider's batching mechanism.
- A merge, deduplication, and potentially reranking step.

If there are Q actual queries and topK is K, the number of candidates before deduplication can reach roughly Q × K. This is a simple upper bound; the actual count depends on thresholds, filters, the backend, and available results.

Ways to control cost:

- Apply expansion only to question groups that show signs of needing multiple phrasings.
- Limit numberOfQueries.
- Keep the original query and generate few but complementary variants.
- Cache by normalized question, corpus/index version, and expander configuration.
- Limit concurrency of the retrieval executor.
- Deduplicate before calling the reranker.
- Track token counts for expansion prompts and embedding counts.
- Use timeouts and retry limits for each step.

Running retrieval in parallel can reduce overall latency but increases concurrent load on the vector store and embedding provider. Set limits appropriate for quotas, connection pools, and backend capacity. Do not increase the number of queries merely hoping for better results.

## 12. Evaluating Query Expansion Effectiveness

You need to compare a single-query baseline against an expansion pipeline on the same corpus and question set. Keep the embedding model, chunking, metric, filters, topK, and generation settings fixed to isolate the impact of expansion.

### Retrieval metrics

- Recall@k: does relevant evidence appear in top-k?
- Precision@k: among top results, how many chunks are actually relevant?
- MRR: at what position does the first relevant result appear?
- nDCG: does the ranking prioritize important evidence?
- Unique document ratio: do deduplicated results come from diverse useful chunks/documents?

### Expansion quality metrics

- Query count: actual number of queries after expansion.
- Duplicate query rate: rate of duplicate or near-duplicate variants.
- Semantic preservation: do variants preserve the original goal and conditions?
- Query coverage: do variants add new terms or perspectives?
- Unsupported detail rate: rate of variants adding information not in the question.

### End-to-end pipeline metrics

- Answer correctness and completeness.
- Citation validity and citation support.
- Abstention quality for out-of-scope questions.
- Latency p50/p95.
- Token usage and cost per query.
- Error/timeout rate of expansion and retrieval.

Do not conclude expansion is good just because the Document count increased. If recall increases while precision drops sharply, the context may become noisier. If answers do not improve while latency and cost rise, reduce the number of variants or enable expansion only for question groups that truly need it.

## 13. When Should QueryExpander Not Be Used?

Query expansion is not mandatory for every request. The following cases usually do not need it or require a different strategy:

| Situation | Reason | Recommended Approach |
|---|---|---|
| Short question that already retrieves well | No evidence expansion improves results | Use original query |
| Question contains exact codes | Variants may alter the code | Combine with keyword/exact search |
| Question depends on history | Need to restore subject and context | Use query compression/rewrite |
| Question contains multiple independent requirements | Parts need separate answers | Decompose into sub-queries |
| Small corpus, simple queries | Extra cost brings no clear value | Keep basic pipeline |
| Very low latency requirement | LLM expansion increases latency | Use synonym rules or no expansion |
| Question has legal/exact numeric constraints | LLM may distort conditions | Use rules, dictionaries, and validate variants |

If the data lacks evidence, query expansion cannot compensate by generating more questions. Report missing data rather than expanding indefinitely.

## 14. Observability and Error Handling

An expansion pipeline must record the relationship between the original question, variants, and retrieval results. If only the original question and final answer are logged, it is very hard to determine which variant produced useful results or caused noise.

A trace should record:

| Field | Meaning |
|---|---|
| requestId | User request identifier |
| originalQuery | Original question |
| expandedQueryCount | Actual number of queries |
| expandedQueries | List of queries (redacted if needed) |
| expanderModel | Model and revision generating variants |
| retrievalResultsByQuery | Results per query |
| joinStrategy | How Documents are merged |
| deduplicatedCount | Document count after deduplication |
| rerankedCount | Document count after reranking |
| latencyByStage | Latency of expansion/retrieval/join |
| tokenUsage/cost | Cost per stage |
| errorStatus | Status and cause of error |

Do not log sensitive data or full conversation history unnecessarily. Enforce trace access permissions and apply a retention policy.

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Repeated variants | Prompt does not enforce diversity or count is too high | Limit count, deduplicate queries |
| Variants change intent | Model adds conditions on its own | Tighten prompt, keep original query, check semantic drift |
| More results but recall does not increase | Variants are too similar | Evaluate query coverage and change strategy |
| Context contains many duplicates | Not joined/deduplicated by Document ID | Use DocumentJoiner and stable IDs |
| Latency spikes | Unlimited concurrent retrieval | Limit TaskExecutor/concurrency |
| Embedding cost increases | Each variant triggers extra query embeddings | Reduce query count, leverage batching/caching |
| Out-of-permission queries appear | Filters not applied to every retrieval | Enforce server-side retrieval scope per query |
| Expansion model fails | Timeout, rate limit, or invalid output | Fall back to original query and log error |

Falling back to the original query lets the application keep serving when expansion fails. Clearly mark runs that used fallback so they are not miscounted as successful expansions.

## 15. Hands-on Exercise: Expanding Shipping Policy Questions

Use a mock corpus containing documents on standard shipping, express shipping, and order tracking.

1. Create a baseline with the question “How long will it take to receive my order?” using only the original query.
2. Record top-k, docId, chunkId, score, and evidence content.
3. Configure MultiQueryExpander with three variants and keep the original query.
4. Record the actual list of Queries returned by the expander.
5. Run retrieval for each Query and save results separately.
6. Merge using DocumentJoiner and inspect duplicate Documents.
7. Compare result sets before and after expansion; identify newly discovered documents.
8. Verify whether variants preserve the question about shipping time.
9. Build context from the merged Document set and ask ChatModel to answer with supporting evidence.
10. Run an additional question with an order ID to determine when keyword search is needed.
11. Run a history-dependent question to distinguish rewrite needs from expansion needs.
12. Compare Recall@k, Precision@k, citation accuracy, latency, and cost/query.

The exercise is complete when you can explain which variants found additional evidence, which variants were duplicates or drifted in intent, why the original query should be kept, and when expansion provides no benefit.

## 16. Pre-production Checklist for QueryExpander

- [ ] A baseline retrieval using the original query exists.
- [ ] There is evidence that vocabulary or perspective differences cause missed documents.
- [ ] Expansion needs have been distinguished from rewrite and decomposition.
- [ ] QueryExpander returns a list of Queries with clear goals.
- [ ] MultiQueryExpander is configured with an appropriate variant count.
- [ ] The original query is kept unless there is a clear reason to drop it.
- [ ] The prompt requires preserving intent, terminology, codes, and conditions.
- [ ] Variants are checked for semantic drift and duplication.
- [ ] Every query applies the same server-side retrieval scope and access permissions.
- [ ] DocumentJoiner handles duplicates and preserves provenance.
- [ ] Raw scores and ranks per query are recorded separately.
- [ ] Concurrency limits, timeouts, and fallback to the original query are in place.
- [ ] Recall@k, Precision@k, citations, latency, and cost have been measured.
- [ ] Expansion is enabled only for query groups with measurable benefit.

QueryExpander broadens the chance of finding evidence by generating additional phrasings for a question. In Spring AI, MultiQueryExpander combined with RetrievalAugmentationAdvisor organizes expansion, multi-query retrieval, and Document merging into a clear pipeline. When original intent is preserved, variant count is controlled, permissions are applied to every query, and evaluation uses a labeled question set, SPRING_AI_RAG can improve retrieval coverage while keeping noise, latency, and cost under control.

## 17. References

- Spring AI Reference — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI API — QueryExpander: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/QueryExpander.html
- Spring AI API — MultiQueryExpander: https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html
