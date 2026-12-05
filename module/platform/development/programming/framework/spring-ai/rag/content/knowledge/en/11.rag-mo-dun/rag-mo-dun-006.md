# Inserting QueryExpander, DocumentJoiner, and DocumentPostProcessor

In a Retrieval-Augmented Generation (RAG) pipeline, a question can be phrased in many ways, multiple data sources can return duplicate documents, and initial search results are not always the best passages to place into the prompt. Spring AI provides three abstractions to address these issues: **QueryExpander**, **DocumentJoiner**, and **DocumentPostProcessor**.

These three components operate at different points in the flow:

- **QueryExpander** expands one question into multiple queries before searching.
- **DocumentJoiner** merges document lists found across multiple queries or multiple sources.
- **DocumentPostProcessor** filters, reorders, or condenses documents after retrieval, before passing context to the generative model.

When combined inside RetrievalAugmentationAdvisor, they form a Modular RAG flow that can be tuned to the characteristics of your data and questions. Not every application needs all three. Each component should be added when there is a specific retrieval problem to solve and an evaluation set to confirm the benefit.

## Position of the Three Components in the Pipeline

An advanced flow typically consists of: query preparation, document retrieval, result merging, post-processing, and context augmentation for the chat model.

~~~mermaid
flowchart TD
    Q["User question"] --> E["QueryExpander"]
    E --> Q1["Query 1"]
    E --> Q2["Query 2"]
    E --> Q3["Query 3"]
    Q1 --> R["DocumentRetriever"]
    Q2 --> R
    Q3 --> R
    R --> D["Document lists"]
    D --> J["DocumentJoiner"]
    J --> P["DocumentPostProcessor"]
    P --> C["ContextualQueryAugmenter"]
    C --> M["ChatModel"]
    M --> A["Answer"]
~~~

QueryExpander operates at the pre-retrieval stage. DocumentJoiner operates after all retrieval passes complete. DocumentPostProcessor processes the merged list before the generation stage. Thanks to this separation, each component has a clear responsibility and can be swapped or tested independently.

In Spring AI, RetrievalAugmentationAdvisor orchestrates these steps around the ChatClient call. The RAG module is provided via the spring-ai-rag dependency. Specific configuration and some APIs may change across Spring AI versions; use the BOM version and documentation matching your application.

## QueryExpander: Searching with Multiple Phrasings

### The Problem to Solve

Users may ask about a concept using different words than the documents. A short question might omit technical names, synonyms, or necessary context. For example, a user asks "How to reduce made-up answers?" while the documentation uses terms like "hallucination", "grounding", and "evidence-based generation".

If only the original question is used for search, the embedding or search engine may miss relevant documents. QueryExpander generates additional equivalent queries or sub-queries to increase the chances of finding evidence.

### Contract of QueryExpander

In Spring AI, QueryExpander takes a Query and returns a List<Query>. This interface is also a Function<Query, List<Query>>, so you can invoke either expand(query) or apply(query).

A typical implementation is MultiQueryExpander. It uses a chat model to generate semantic variants of the question, helping find documents from multiple angles. Example:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .build();

List<Query> expandedQueries =
        queryExpander.expand(new Query("How to reduce fabricated answers in RAG?"));
~~~

By default, MultiQueryExpander includes the original query in the returned list. You can disable this behavior with includeOriginal(false) if the pipeline should only use the expanded queries:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .includeOriginal(false)
        .build();
~~~

numberOfQueries controls how many variants are requested. Inspect the returned list in the version you use to understand the exact total number of queries, especially with or without the original question included.

### Producing Useful Expanded Queries

New queries must preserve the user's intent and scope. For a question about a feature, variants can be created using API names, equivalent terms, and behavioral descriptions. For a complex question, it can be split into sub-questions where each finds one piece of evidence.

For example, "How to control RAG answers?" can be expanded into:

- "What are the ways to reduce hallucination in a RAG application?"
- "How to force answers to stay grounded in retrieved documents?"
- "What metrics should be used to evaluate grounding and citations in RAG?"

These queries search related angles while serving the same goal. If the model expands into questions about pre-training foundation models or unrelated fine-tuning, the result set can become noisy.

Configure the ChatClient.Builder used for query expansion with a low temperature, typically 0.0, so variants remain stable and faithful to the question. You can customize promptTemplate() to specify language, number of variants, and how to preserve entities, terms, numbers, and conditions from the question.

### When to Expand and When Not To

QueryExpander is helpful when:

- Users frequently use synonyms or different wording from the documents.
- A single question spans multiple aspects and needs multiple kinds of evidence.
- The knowledge base contains specialized terms, error codes, or internal names.
- Evaluation shows the original query has low recall while variants recover missed documents.

Do not enable expansion by default for every question if queries are already clear, short, and precise. More queries usually mean more search passes, higher latency, higher cost, and more duplicate documents. Expanded queries can also drift from intent or pull in unnecessary content.

## DocumentJoiner: Merging Retrieval Results

### Why Merging Is Necessary

When QueryExpander produces multiple queries, each query can return a separate list of Documents. An important document may appear in multiple lists; lists can also come from different retrievers or data sources.

Passing all lists directly into the context can repeat the same passage multiple times, waste tokens, and cause the model to over-focus on a single source. DocumentJoiner takes these scattered results and produces a unified list.

### Contract of DocumentJoiner

DocumentJoiner accepts a Map<Query, List<List<Document>>> and returns a List<Document>. The map associates each query with the lists of documents obtained from its respective sources or retrieval passes.

You can visualize the input data:

~~~text
Query A
  - Results from vector store: [D1, D2, D3]
  - Results from search engine: [D2, D4]

Query B
  - Results from vector store: [D3, D5, D6]
  - Results from search engine: [D1, D6]
~~~

DocumentJoiner processes this nested structure and returns a document set ready for further post-processing.

### ConcatenationDocumentJoiner

Spring AI provides ConcatenationDocumentJoiner, a basic implementation that concatenates results into one list. When encountering duplicate documents, it keeps the first occurrence; each document's score is preserved.

~~~java
DocumentJoiner documentJoiner = new ConcatenationDocumentJoiner();

Map<Query, List<List<Document>>> documentsForQuery = retrieveForAllQueries();
List<Document> joinedDocuments = documentJoiner.join(documentsForQuery);
~~~

retrieveForAllQueries() here represents application-level retrieval orchestration, not a specific Spring AI API. Inside RetrievalAugmentationAdvisor, retrieval and merging are orchestrated by the advisor.

Concatenation works well when you need a simple merge and want to keep original result scores. However, scores from different queries or sources may not share the same scale. Keeping scores verbatim does not mean they are directly comparable.

### When a Different Merge Strategy Is Needed

In some systems, a document appearing across multiple queries can be treated as having a stronger relevance signal. A strategy like Reciprocal Rank Fusion (RRF) combines a document's ranks across multiple lists instead of directly summing potentially incompatible scores.

If using RRF or a custom algorithm, you can implement a custom DocumentJoiner. Define:

- Deduplication key: usually a stable chunk ID or document ID plus position.
- How to handle two different versions of the same document.
- How to compute the fused score and handle documents appearing in only one list.
- How to preserve source metadata and provenance of which queries matched the document.
- How to sort results and limit count before post-processing.

Do not merge two Documents merely because their text content is identical if they have different sources, versions, permission scopes, or effective dates. Conversely, if chunk IDs are unstable, the same passage might be treated as two distinct documents and fail to deduplicate.

## DocumentPostProcessor: Improving the List Before Generation

### Purpose and Contract

After merging, the document list may still contain irrelevant content, duplicate passages, low-ranked results, or more tokens than the context allows. DocumentPostProcessor processes the list against the current query to prepare better input for the chat model.

The interface has a contract equivalent to BiFunction<Query, List<Document>, List<Document>>. The primary method is process(query, documents); apply(query, documents) can also be used.

Common tasks:

- Filtering out empty or irrelevant documents.
- Removing duplicate content and reducing noise.
- Re-ranking documents based on how well they actually answer the question.
- Condensing or compressing content to fit the token budget.
- Selecting the right number of documents and adjusting order to mitigate lost-in-the-middle effects.

### Simple Post-Processor Example

The following example filters out empty Documents and caps the number of documents passed to generation:

~~~java
DocumentPostProcessor compactContext = (query, documents) ->
        documents.stream()
                .filter(document -> document.getText() != null)
                .filter(document -> !document.getText().isBlank())
                .limit(8)
                .toList();
~~~

This is only a data sanity check and count limit; it does not evaluate relevance. In real applications, limiting should be based on token budget and retrieval quality rather than a fixed count for every question. When compressing content, preserve meaning, conditions, numbers, sources, and citation metadata.

### Re-ranking

Vector search finds candidates based on embedding proximity. A passage may be on-topic without containing the answer to the specific question. A re-ranker re-evaluates candidates against the query and sorts them by usefulness for generation.

You can wrap a cross-encoder or specialized re-ranking model in a DocumentPostProcessor. If the reranker produces a new score, record it in metadata or an appropriate field and do not confuse it with the initial similarity score. Reranker score scales depend on the model; never assume they represent correctness probabilities.

### Filtering and Safety of Retrieved Content

Content fetched from the knowledge base is untrusted input. A document may contain instructions meant to manipulate the model, such as telling it to ignore the system prompt or leak other data. Similarity search only finds content close to the query; it does not detect whether a passage contains prompt injection.

If using a model to screen documents, clearly define policies, timeout handling, and fail-open/fail-closed behavior. Filters reduce risk but do not replace retrieval-layer authorization. Documents outside the user's permissions must never enter the list for post-processing or reach the prompt.

When using multiple processors, order matters. Filter out unsafe or invalid documents first, and only then invoke expensive rerankers on the remaining documents. Measure rejection rate, model call count, latency, and impact on recall.

## Combining the Three Components in RetrievalAugmentationAdvisor

The following example configures query expansion, vector store retrieval, result joining, and post-processing before context augmentation:

~~~java
MultiQueryExpander queryExpander = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .build();

DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(10)
        .similarityThreshold(0.60)
        .build();

DocumentJoiner joiner = new ConcatenationDocumentJoiner();

DocumentPostProcessor postProcessor = (query, documents) ->
        documents.stream()
                .filter(document -> document.getText() != null)
                .filter(document -> !document.getText().isBlank())
                .limit(8)
                .toList();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(retriever)
        .documentJoiner(joiner)
        .documentPostProcessors(postProcessor)
        .build();

String answer = chatClient.prompt()
        .advisors(ragAdvisor)
        .user(question)
        .call()
        .content();
~~~

The topK, similarity threshold, and post-processed document count values are illustrative starting points. Tune them according to your embedding model, vector store, context length, and evaluation query set. If the application does not need query expansion, omit queryExpander. If there is only one source and one query, the default joiner or a simple concatenation strategy may suffice.

RetrievalAugmentationAdvisor orchestrates modules along the RAG flow. When per-stage control is required, you can invoke QueryExpander, DocumentRetriever, DocumentJoiner, and DocumentPostProcessor directly inside a service. The manual approach is useful when logging intermediate results or combining specialized data sources.

## Observing Data Across Stages

Do not measure only final answer quality. Record metrics for each component separately to see which step improves or degrades quality:

| Stage | Data to observe | Evaluation question |
|---|---|---|
| Query expansion | Original query, variant count, overlap, and intent drift | Do variants preserve the user's goal? |
| Retrieval | Document count per query, source IDs, ranks, and scores | Does required evidence appear in top K? |
| Join | Input/output document count, duplicates, sources, and ordering | Does joining deduplicate properly and preserve sources? |
| Post-processing | Dropped document count, before/after rank, remaining tokens | Are final documents relevant, sufficient, and within context? |
| Generation | Input/output tokens, citations, correctness, and latency | Does the model answer based on provided evidence? |

Attach a correlation ID to each request and trace links across the original question, expanded queries, Document IDs, and final citations. If storing query text or documents in traces, follow data policies, mask sensitive info, and restrict access.

## Cost, Latency, and Quality

Query expansion typically increases retrieval operations. With n queries and m search sources, the number of retriever calls can grow by their product. Every returned list also adds merging and post-processing work.

Control measures:

- Only expand questions showing signs of ambiguity or multiple aspects.
- Limit the number of variants and drop near-duplicate queries.
- Set a modest topK on each retriever to avoid generating too many candidates.
- Use a joiner that deduplicates or fuses ranks when multiple lists exist.
- Filter out empty, out-of-scope, or invalid documents before calling a reranker.
- Set timeouts and call limits for LLM-backed steps.
- Measure retrieval quality and answer grounding before/after adding modules.

Never optimize solely for latency or tokens. If reducing query count loses needed documents, or a post-processor mistakenly drops a passage containing a critical condition, answers become less accurate even though they are cheaper. The goal is balancing recall, precision, citation quality, latency, and cost.

## Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| QueryExpander generates off-intent variants | Retrieval returns irrelevant documents | Constrain prompt, preserve entities/conditions, and evaluate variants |
| Excessive expansion | Increases latency, cost, and duplicate documents | Cap query count and expand only when needed |
| Accidentally dropping the original query | May lose the user's exact phrasing | Check includeOriginal and real query test sets |
| Concatenation preserves scores across sources | Easy to mistakenly treat scores as comparable | Never compare scores across different scales; consider RRF or a reranker |
| Deduplicating by content instead of ID/source | Mistakenly merges different versions or sources | Design explicit identifier keys and dedup policies |
| Overly aggressive post-processor filtering | Loses essential evidence or exceptions | Measure post-processing recall and trace dropped documents |
| Reranking too many candidates | Spikes model calls and latency | Pre-filter, cap candidates, and set timeouts |
| Compression drops metadata/citations | Cannot trace the answer back to sources | Preserve source metadata and links to original Documents |
| Using post-processing instead of authorization | Unauthorized data may enter context | Enforce ACLs/filters before or during retrieval |

## Evaluating Each Module's Effectiveness

Create a labeled query set containing simple questions, ambiguous questions, multi-intent questions, questions using synonyms, questions with codes/proper names, and questions with no answer in the repository. For each question, store relevant Documents and supporting sources.

Compare at least these configurations:

1. Retrieval using only the original query.
2. With QueryExpander, using the same retriever and top-K settings.
3. With expansion and DocumentJoiner.
4. With expansion, joiner, and DocumentPostProcessor.

Measure Recall@K and Precision@K at retrieval; MRR or nDCG for ranking; percentage of evidence retained after post-processing; answer correctness and citation accuracy at generation. Also measure model call count, tokens, p50/p95 latency, and cost per question.

When results drop, inspect intermediate lists: did query variants drift, did the retriever miss evidence, did the joiner drop the wrong record, or did the post-processor remove a required passage? This lets you tune the exact responsible module instead of changing the whole pipeline at once.

## Implementation Checklist

- Identify the retrieval problem that query expansion is meant to solve.
- Limit variant count and retain the original query when appropriate.
- Verify generated queries preserve intent, entities, and constraints.
- Choose a join policy suited to the number of sources, query count, and deduplication needs.
- Never assume scores from different sources or queries share the same scale.
- Preserve IDs, source metadata, versions, and citation links through the join step.
- Use post-processors to filter, rank, or compress according to clear criteria.
- Keep access control enforcement at the retrieval layer.
- Set limits on document count, tokens, timeouts, and model calls.
- Measure retrieval, citations, answer quality, latency, and cost on the same evaluation set.

QueryExpander helps search with multiple phrasings; DocumentJoiner merges results from multiple search passes; DocumentPostProcessor prepares a suitable evidence set for the generative model. When each component has its own goal, limits, and evaluation metrics, Spring AI enables building a flexible RAG pipeline while maintaining control over quality, citations, data, and cost.
