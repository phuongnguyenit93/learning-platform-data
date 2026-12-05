# Keeping or Dropping the Original Query Based on Experiment Goals

When using query expansion in a Retrieval-Augmented Generation (RAG) application, a small decision can change the entire set of retrieved documents: should the user's initial question be included in the query list, or should only model-generated variants be used? In Spring AI, `MultiQueryExpander` supports this choice via the `includeOriginal` configuration option.

Keeping the original query helps preserve the exact wording, terminology, identifiers, and conditions the user actually provided. Dropping the original query can be useful when the generated variants already express the intent more clearly or when you want to cap the number of search calls. Neither option is universally better. The decision should depend on the question type, how the retriever behaves, the retrieval budget, and evaluation measurements on a test dataset.

In the `SPRING_AI_RAG` module, the pipeline combines document ingestion, embeddings, vector stores, retrieval, and context augmentation for the language model. Therefore, experimenting with `includeOriginal` requires evaluating its impact from query generation through evidence quality, citations, answers, latency, and cost. Looking at answers from only a few examples is not enough to draw conclusions.

## What Role Does the Original Query Play?

The original query is the question the user sends to the system after permitted preprocessing steps such as whitespace normalization or stripping control characters. It carries the intent and the specific details chosen by the user: product names, error codes, API names, numbers, timestamps, negation conditions, scope, or organization-specific terms.

Query expansion generates additional phrasings to improve document matching. For example, the question:

> How can we reduce fabricated answers in RAG?

might be expanded into:

- How to limit hallucinations in a RAG system?
- How to ensure answers are grounded in retrieved documents?
- How should evidence adherence and citations be verified?

These variants broaden vocabulary and search angles. However, they may fail to preserve a specific detail from the original question. If a user asks “Why does error RAG-1042 appear after release 2.7.1?”, a generic variant like “What are common retrieval errors in RAG?” can lose the specific error code and version.

The original query therefore serves as an anchor for intent and details. LLM-generated variants act as complementary approaches and must be checked so they do not broaden or alter the question unintendedly.

## includeOriginal in MultiQueryExpander

Spring AI provides `QueryExpander` to turn a `Query` into a list of queries. `MultiQueryExpander` is an implementation that uses a chat model to produce semantic variants. The builder lets you specify how many queries to generate and whether to include the original query in the result.

Explicit configuration example to keep the initial question:

~~~java
MultiQueryExpander expanderWithOriginal = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .includeOriginal(true)
        .build();

List<Query> queriesWithOriginal =
        expanderWithOriginal.expand(new Query(question));
~~~

When `includeOriginal(true)` is set, the returned list includes the original query alongside the generated variants. Configuration to drop the original query:

~~~java
MultiQueryExpander expanderWithoutOriginal = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .includeOriginal(false)
        .build();

List<Query> queriesWithoutOriginal =
        expanderWithoutOriginal.expand(new Query(question));
~~~

When `includeOriginal(false)` is set, the list contains only the expanded queries. You should set this value explicitly in configuration rather than relying on library version defaults. `numberOfQueries` determines how many variants are requested; when keeping the original query, the list includes that extra query. Inspect the actual list in the Spring AI version you are using to confirm the element count, order, and contents.

`QueryExpander` only prepares the queries. The retriever is the component that uses them to find `Document` objects. Thus, changing `includeOriginal` does not directly change the embedding model, vector index, or generation prompt; it changes the query strings sent to the retrieval step.

## When Should the Original Query Be Kept?

Keeping the original query is usually the safe choice when the question contains identifying information or scope constraints:

- **Exact codes and names:** error codes, transaction IDs, class names, methods, APIs, versions, service names, or configuration keys.
- **Numbers and timestamps:** thresholds, version numbers, effective dates, time intervals, or quantities.
- **Conditions and negations:** “only if”, “except”, “must not”, “before”, “in production”.
- **Internal terminology:** proprietary names that the model might not know or might rephrase inaccurately.
- **Short, clear questions:** the original query already contains sufficient entities and intent without needing rewrites to be understood.

The original query is also helpful when the retriever uses hybrid search or combines keyword search with vector search. Exact terms in the question can help lexical search locate codes or phrases that embeddings do not prioritize. With pure vector search, the original query may still carry useful semantic signal, though its contribution should be measured.

For example, with the question “In Spring AI 1.0.0, which direction does VectorStore.similaritySearch return scores in?”, variants may clarify the API context, but the original sentence holds the exact version, method, and core question. Dropping the original sentence could cause the retriever to miss those signals if the variants fail to retain all of them.

## When Should Dropping the Original Query Be Tested?

Dropping the original query may be worth testing in the following situations:

- The question is verbose, repetitive, or filled with filler words; concise variants may retrieve better.
- The user uses phrasing that does not overlap with knowledge base terminology, and the model produces expressions closer to the documents.
- A question has multiple facets, and the variants cleanly split each facet to retrieve separate evidence.
- The original query contains typos or non-standard phrasing, while the variants correct them and still preserve entities and intent.
- Budget limits the number of retrieval calls, and experiments show the original query contributes very few useful documents.

Dropping the original query should not be used as a default cost-cutting measure. If variants fail to preserve codes, proper nouns, negations, or conditions, the system can suffer recall drops on critical cases. Before dropping the original query, verify that the variants still retain all required entities and constraints.

## Comparing the Two Configurations

Suppose a question is expanded into three variants. The two configurations can be compared as follows:

| Configuration | Query List | Potential Benefits | Risks to Measure |
|---|---|---|---|
| Keep original query | Original + 3 variants | Preserves exact signals, improves chance of finding documents matching only the initial wording | One extra retrieval call, more duplicate candidates, higher cost |
| Drop original query | 3 variants | Fewer search calls, focuses on expanded phrasings | Loses codes, entities, conditions, or nuances present in the original sentence |

Do not compare solely by total result count. A query may return many `Document` objects that are mostly duplicates or irrelevant. Observe unique document counts, relevant documents, rankings, evidence coverage, and post-merge context quality.

### Two distinct experiment goals

There are two ways to set the budget depending on the research question:

1. **Evaluate real-world deployment impact:** keep the same number of generated variants, then toggle the original query on/off. The keep-original configuration makes one extra retrieval call. Results show the practical benefit and cost of adding the query.
2. **Compare under an equal retrieval budget:** keep the total number of search calls equal between both configurations. You can reduce generated variants in the keep-original setup or adjust variants in the drop-original setup. Results show which allocation of the same query budget is more effective.

These two experiments answer different questions. Without explicitly stating the budget, you might mistakenly conclude that keeping the original query improves quality merely because that configuration was allowed to make more search calls.

## Designing a Controlled Experiment

### 1. Build a labeled question set

Prepare a question set representative of how users actually interact with the system. Each question should include:

- The original query text.
- Documents or chunks labeled as relevant.
- Entities, codes, numbers, conditions, or negation words that must be preserved.
- The user's permission scope or tenant if data is partitioned.
- Expected answer and supporting sources for evaluating the final response.

The evaluation set should cover natural-language questions, questions with identifiers, questions with version names, multi-condition questions, ambiguous questions, multilingual questions, and questions with no supporting evidence in the corpus.

### 2. Hold other factors constant

Between the two configurations, keep the following unchanged:

- Document corpus and vector index version.
- `EmbeddingModel`, query/document settings, and search metric.
- Retriever, metadata filters, similarity threshold, and `topK` policy.
- Prompt used for variant generation, chat model, temperature, and generation parameters.
- Deduplication, joining, reranking, and context-building policies.
- Answer generation model and final prompt.

If you simultaneously change the embedding model, `topK`, reranker, or prompt, you cannot tell whether differences come from `includeOriginal` or from other changes.

### 3. Control LLM variance

The query-generation model may produce different variants across runs. For a fair comparison, you should:

- Use the same model, prompt, and parameters for both configurations.
- Pick a low temperature to minimize unnecessary variance.
- Save the generated queries alongside configuration versions.
- In an experiment isolating the impact of the original query, generate variants once and create two sets: one adding the original sentence and one omitting it.
- Run multiple trials or samples when measuring stability.

When directly testing the two `includeOriginal` values, LLM variance can appear on top of the difference caused by the original query. Therefore, saving and reusing the same list of variants isolates the impact of the query list from random variation in variant generation.

### 4. Record intermediate data

For each question and configuration, record:

- The original query and actual variants.
- Number of retrieval calls executed.
- Number of `Document` objects returned per query.
- Unique document IDs after deduplication.
- Whether relevant documents appeared and their ranks.
- Scores provided by the retriever, if available, along with source and metric.
- Documents dropped during joining or post-processing.
- Final context, input tokens, and citations attached to the answer.

Avoid logging full sensitive content. Store chunk IDs, hashes, counts, and permitted metadata; store content only when there is a valid purpose, access control, and appropriate retention period.

## Metrics for Decision Making

Evaluate across multiple layers to see where the original query contributes.

| Layer | Metric | Meaning |
|---|---|---|
| Query expansion | Rate of variants preserving entities and conditions | Does the model preserve intent when rephrasing? |
| Retrieval | Recall@K | Are relevant documents/chunks retrieved? |
| Retrieval | Precision@K | How many results in top K are actually relevant? |
| Ranking | MRR, nDCG | Are important documents ranked in useful positions? |
| Deduplication | Unique document count and duplicate rate | Does adding the original query only produce duplicate results? |
| Context | Evidence coverage and token count | Does final context retain enough evidence within budget? |
| Generation | Grounded answer rate, citation accuracy | Are answers properly grounded in the provided sources? |
| Operations | Latency p50/p95, retrieval call count, cost | Is the benefit worth the time and cost? |

Recall@K indicates whether relevant documents are found within K results; Precision@K indicates noise in the list. MRR and nDCG reflect ranking quality. These metrics require a labeled query set and consistent relevance criteria.

Beyond overall averages, analyze results by question category. A configuration may improve natural-language queries while severely hurting recall for questions with error codes or version numbers. Global averages can mask failures on critical categories.

## Example: Query Containing Error Code and Version

Suppose a user asks:

> Why is the payment-gateway service reporting error RAG-1042 after upgrading Spring AI to 1.0.0?

Generated variants might be:

- Cause of error RAG-1042 in payment-gateway after upgrading to Spring AI 1.0.0.
- How to diagnose RAG integration errors in the payment service after a framework upgrade.
- Compatibility changes that may cause retrieval errors after upgrading Spring AI versions.

The variants help broaden context, but the second variant may drop the error code, and the third may shift focus toward general compatibility. If the original query is dropped, the retriever might miss issues or logs containing only the string RAG-1042.

In this case, keeping the original sentence is likely helpful for lexical search or hybrid search. Variants can be used to retrieve additional docs explaining causes and fixes. During evaluation, confirm that results contain the exact error code and version, not just generic RAG troubleshooting content.

## Example: Long and Repetitive Query

A user might enter:

> I am building a RAG system, and sometimes the chatbot answers things that are not in the documents. I want to understand how to limit the chatbot from making up ungrounded answers not supported by the knowledge base?

The model may generate concise variants:

- How to reduce hallucinations in RAG systems.
- Techniques for grounding answers in retrieved documents.
- How to handle insufficient evidence in the context when answering.

If the variants preserve intent well, the long and repetitive original query might contribute few new results. Dropping the original sentence can save one retrieval call without significantly hurting recall. However, this conclusion must rest on a sufficiently large question set containing a similar group of long queries.

## Integrating Configuration into the Application

You can expose the choice of keeping or dropping the original query as configuration to test and roll out by user group or question type:

~~~java
@Configuration
public class RagQueryExpansionConfiguration {

    @Bean
    MultiQueryExpander multiQueryExpander(
            ChatClient.Builder chatClientBuilder,
            RagProperties properties) {

        return MultiQueryExpander.builder()
                .chatClientBuilder(chatClientBuilder)
                .numberOfQueries(properties.numberOfQueries())
                .includeOriginal(properties.includeOriginal())
                .build();
    }
}
~~~

For example, `RagProperties` is an application-defined configuration class. It can be declared in properties:

~~~yaml
rag:
  query-expansion:
    number-of-queries: 3
    include-original: true
~~~

Property names and the `RagProperties` class depend on your application design; they are not built-in Spring AI auto-configuration properties. The `true` value here is a conservative starting point that should be adjusted based on your system's evaluation results.

Do not change global configuration immediately after seeing a few questions improve. Deploy via feature flags or per-query-group configuration, then monitor quality and cost during experimentation. If classifying queries via rules or models, ensure classification never strips details or expands access permissions.

## Preserving Intent and Controlling Access Permissions

Query expansion is not an authorization mechanism. Regardless of whether the original sentence is kept or dropped, every expanded query must run under the user's authenticated identity, tenant, and ACL. Never let LLM-generated content alter metadata filters or the permitted search scope.

Variants must also preserve negations and conditions. “Is an account without admin privileges allowed access?” is not equivalent to “How does an account with admin privileges gain access?”. If a variant drops negation words or conditions, retrieval may return off-topic documents. Validate critical entities and constraints before executing generated queries.

If a question contains personal data, secrets, or internal codes, enforce data-handling policies on what is sent to the expansion chat model. Query logs must be protected and minimized. Also cap variant counts, timeouts, and retries so a single question cannot trigger uncontrolled retrieval volume.

## Common Experimental Mistakes

| Mistake | Why Conclusions Are Wrong | Fix |
|---|---|---|
| Comparing two configurations with different retrieval counts without noting budget | Cannot separate the benefit of the original query from the benefit of extra search calls | Run both operational-impact and equal-budget experiments |
| Generating variants with separate LLM calls for each configuration | Differences may stem from random variant differences | Save and reuse the same variant set when isolating impact |
| Evaluating only the final answer | Cannot tell whether the original query improved retrieval or context | Record intermediate results at every layer |
| Using only natural-language questions without codes or numbers | Misses exact-match cases | Add error codes, API names, versions, dates, and conditions |
| Looking only at similarity scores | Scores are not true probabilities and scales may differ across setups | Use relevance labels and ranking metrics |
| Looking only at average scores | Critical query groups may regress | Analyze by question type and criticality |
| Dropping the original query to cut cost without measuring recall | May lose documents matching only the initial question | Measure marginal contribution of the original query before deciding |

## Decision-Making Workflow

1. Identify the question groups and goal: improve recall, improve precision, lower latency, or cap cost.
2. Build a labeled evaluation set including questions with entities, codes, numbers, and conditions.
3. Generate a stable variant set to compare lists with and without the original query.
4. Run retrieval using the same index, embeddings, filters, metric, and ranking policy.
5. Evaluate under both real operational budgets and fixed query budgets.
6. Compare recall, precision, rank, context coverage, citations, answer quality, latency, and cost.
7. Analyze results per question group; drop the original query only when its contribution is low and detail-loss risk is controlled.
8. Roll out with observable, reversible configuration and continue monitoring as data or models change.

## Implementation Checklist

- Set `includeOriginal` explicitly in `MultiQueryExpander` configuration.
- Inspect the actual query list rather than inferring from configuration.
- Keep the original query when important codes, proper nouns, versions, numbers, or conditions exist until experiments prove it can be dropped.
- Do not drop the original query solely to reduce search calls before measuring recall and evidence quality.
- Hold model, prompt, temperature, and variant set constant in comparative experiments.
- Distinguish real operational evaluation from equal-budget retrieval evaluation.
- Record unique documents, ranks, context, citations, latency, and cost.
- Analyze by question category rather than relying on a single average score.
- Preserve tenant filters, ACLs, and data protection policies for every expanded query.
- Roll out changes via configuration or feature flags for observability and rollback.

Keeping the original query preserves user-supplied signals and is usually the right choice when questions contain exact details. Dropping the original query can save one retrieval call when generated variants are already strong enough. Controlled experiments that measure both evidence quality and cost alongside category-level analysis will help select the right `includeOriginal` setting for your Spring AI RAG application.
