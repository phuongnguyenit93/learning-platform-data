# Bounding Transformation Length, Call Count, and Latency

Query transformation can help a RAG system understand short conversational questions, rewrite ambiguous questions, translate queries into a language suitable for the embedding model, or generate multiple phrasings to improve evidence discovery. Every transformation consumes resources: long text consumes more tokens, a language-model transformer can trigger an extra model call, and query expansion can trigger multiple retrieval passes.

Without limits, a simple question can traverse multiple model calls and vector store queries. As a result, latency increases, costs become unpredictable, and the system easily saturates under concurrent user load. Conversely, overly tight limits can drop essential information or skip a transformation step needed for accurate retrieval.

Good design manages three interrelated budgets: input and conversation history length, number of calls or generated queries, and maximum duration for the entire transformation stage. Budgets must be set according to product requirements, measured on real data, and provide graceful degradation when exceeded.

## Learning Objectives

After this lesson, you will be able to:

- Explain why query transformation requires limits on length, call count, and processing time.
- Set token budgets for the question, conversation history, and transformer output.
- Limit the number of query variants, retrieval passes, and concurrency levels.
- Design an overall deadline together with per-step timeouts.
- Choose appropriate fallbacks when a transformer fails, is too slow, or returns invalid results.
- Integrate QueryTransformer and MultiQueryExpander in a Spring AI pipeline.
- Monitor cost, latency, and retrieval quality to tune budget policies.

## The Three Budgets of Query Transformation

| Budget | What It Controls | Risk Without Limits |
| --- | --- | --- |
| Length | Tokens for the question, history, prompt, and transformed result | Exceeding context limits, rising costs, wasted processing time |
| Call count | Number of transformers, query variants, retrieval passes, and retries | Large fan-out, rapidly escalating cost, overloading providers and vector stores |
| Latency | Maximum time per step and for the whole pipeline | Hanging requests, holding connections/threads, degraded user experience |

The three budgets are interconnected. Long history causes the transformer to consume more tokens and time. Generating many queries increases retrieval passes. If each variant is also rewritten or translated individually, model call counts can grow exponentially unless the pipeline enforces limits.

~~~mermaid
flowchart TD
    A["Question and conversation history"] --> B["Check length budget"]
    B --> C["Select required transformers"]
    C --> D["Limit call count"]
    D --> E["Set transformation stage deadline"]
    E --> F["Validate transformed result"]
    F --> G["Retrieve with bounded query count"]
    G --> H["Evaluate latency, cost, and quality"]
    H --> I["Tune budget policy"]
~~~

## Bounding Input Length

### Count Tokens Rather Than Characters Alone

Model context limits are measured in tokens. Character counts do not convert at a fixed ratio to token counts, especially with Vietnamese, source code, URLs, abbreviations, and multilingual text. Therefore, use a tokenizer matching the model whenever possible.

If no local tokenizer is available, character limits can serve as a coarse first-line guard, but should not be treated as an accurate token measurement. Monitor actual token counts reported by the provider and leave headroom to avoid hitting limits.

### Budget for the Current Question

A query should normally be short and focused on search intent. Before calling the transformer, you can:

- Strip excess whitespace and unnecessary formatting.
- Enforce a maximum length in tokens.
- Separate the core request from overly long attached text.
- Ask the user for clarification if the question exceeds the limit and cannot be shortened without losing meaning.

Do not truncate strings arbitrarily mid-sentence. Cutting at an arbitrary position can chop off negations, conditions, numbers, or identifiers at the end of the query. If shortening is required, prioritize removing repetitions and off-topic remarks; retain the subject, intent, constraints, time, numbers, and identifiers.

### Budget for Conversation History

Follow-up questions often depend on prior turns. For example:

~~~text
User: What is the refund process for an order?
Assistant: Customers submit a request through the support portal...
User: What about cases over 5 million?
~~~

If only the last sentence is sent to the retriever, the system will not know that “cases” refers to refunds. If the entire long history across many turns is sent, the transformer must process a large amount of potentially irrelevant content.

A sound policy is:

1. Keep the current question intact.
2. Keep the most recent turns directly relevant to the current topic.
3. Summarize or compress older history if it still holds necessary information.
4. Drop unrelated turns, duplicate data, and conversational filler unnecessary for retrieval.
5. Allocate a separate token budget for history so history never crowds out the current question.

**CompressionQueryTransformer** is designed to combine conversation history with a follow-up question into a shorter standalone query preserving the core meaning. This is useful when the question depends on prior context. However, the compressed result must still be validated to ensure no important conditions or details were lost.

### Budget for Transformer Output

Transformer output must also be bounded. For **RewriteQueryTransformer**, the result should normally be a single standalone query, not a long explanatory paragraph. For **TranslationQueryTransformer**, only the translated query is needed. For **CompressionQueryTransformer**, only the clarified question from history is needed.

Output token limits can be configured via options on the Chat Model or provider used to construct the transformer's ChatClient. Option names depend on the model and Spring AI version. Set a limit large enough to keep query constraints yet small enough to prevent rambling output.

### Details That Must Not Be Lost When Shortening

When normalizing or compressing a query, preserve:

- The subject and entity the question asks about.
- Negations, exceptions, and applicability conditions.
- Timestamps, versions, and effective dates.
- Monetary amounts, percentages, units, and thresholds.
- Error codes, IDs, API names, class names, or product codes.
- Target language or domain terminology if they affect retrieval.

For example, “Does not apply to transactions over 5 million” cannot be shortened to “Applies to 5 million transactions”. The output is shorter, but its meaning is inverted.

## Bounding Call Counts and Variant Counts

### Each Transformer May Incur a Model Call

LLM-based transformers such as **RewriteQueryTransformer**, **CompressionQueryTransformer**, and **TranslationQueryTransformer** must call a Chat Model to transform the query. Chaining multiple transformers sequentially adds up their calls.

For example, a pipeline that compresses history and then rewrites the query may require two transformer calls before retrieval begins. Use both only when each step solves a real issue. If the question is already standalone and clear, compression or rewriting can be skipped.

### Query Expansion Increases Fan-Out

**MultiQueryExpander** uses an LLM to generate query variants with similar meaning phrased from different perspectives. This can raise recall, yet each generated query typically triggers its own retrieval pass.

When configuring **numberOfQueries** and **includeOriginal**, verify the actual number of queries returned in your Spring AI version. By default, MultiQueryExpander may include the original query in the list. Thus, the retrieval budget should be enforced on the post-expansion, deduplicated query count, not solely on the configuration parameter.

Configuration example:

~~~java
MultiQueryExpander expander = MultiQueryExpander.builder()
    .chatClientBuilder(queryTransformChatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();

List<Query> expandedQueries = expander.expand(
    new Query("How to handle authentication errors in Spring Security?")
);
~~~

`numberOfQueries` controls expansion size per your version's API; `includeOriginal` controls whether to retain the original query. Check the actual list size and enforce a final cap before calling the retriever.

### Estimating Call Counts

You can model total operations for a single request:

| Component | Typical Call Count |
| --- | ---: |
| CompressionQueryTransformer | 1 LLM call if executed |
| RewriteQueryTransformer | 1 LLM call if executed |
| TranslationQueryTransformer | 1 LLM call if executed |
| MultiQueryExpander | 1 LLM call to generate the query list |
| Retrieval | 1 pass per query after deduplication |
| Chat Model generating answer | Typically 1 call for the final answer |

This is an estimation model and excludes internal SDK retries, moderation calls, reranking, or other extra steps. Some steps may be skipped conditionally. Record actual call counts rather than relying solely on the diagram.

### Setting Fan-Out Limits

After expansion, the application should:

- Cap the maximum number of queries allowed to reach the retriever.
- Normalize and deduplicate identical queries.
- Drop variants that no longer preserve intent or omit critical conditions.
- Set per-query top-k and cap total Documents after merging.
- Limit concurrent retrieval calls.
- Avoid infinite retries when a single variant fails.

For example, if the system permits at most four retrieval passes, yet the expander returns six queries, the application must pick the four highest-value queries or fall back to the original query plus a subset of variants. Do not execute all six simply because the expander produced them.

### Do Not Combine Every Technique by Default

Rewriting, compression, translation, and expansion solve different problems:

| Situation | Suitable Component |
| --- | --- |
| Follow-up question dependent on long history | CompressionQueryTransformer |
| Long, ambiguous, or noisy question | RewriteQueryTransformer |
| Query language differs from document store language | TranslationQueryTransformer |
| Single question with multiple phrasings or facets | MultiQueryExpander |

Do not always run all four steps. Select steps based on query characteristics, then measure retrieval improvement against added cost.

## Bounding Latency with Deadlines

### Per-Step Timeouts and Request-Wide Deadlines

A timeout on a single transformer call only bounds wait time for that step. Users care about total elapsed time from submitting the question to receiving the answer. Therefore, define an overall pipeline deadline and allocate time budgets across stages:

1. Input validation and fetching conversation context.
2. Query transformation or expansion.
3. Retrieval.
4. Document merging and filtering.
5. Answer generation.

An illustrative budget for a fast-response endpoint:

| Stage | Illustrative Budget |
| --- | ---: |
| Query validation and preparation | 50 ms |
| Query transformation | 400 ms |
| Retrieval and merging | 350 ms |
| Answer generation | 1,500 ms |
| Network and processing buffer | 200 ms |
| Total deadline | 2,500 ms |

These numbers are only examples illustrating allocation, not Spring AI defaults. Measure actual latency percentiles such as p50, p95, and p99 to choose budgets matching your SLA.

### Computing Remaining Time

Each step should receive the remaining time of the overall deadline rather than starting a fresh full timeout. If transformation has nearly exhausted the budget, the pipeline should skip non-essential steps or continue retrieval with the original query.

~~~java
Instant deadline = Instant.now().plus(totalBudget);

Duration remaining = Duration.between(
    Instant.now(),
    deadline
);

if (remaining.isNegative() || remaining.isZero()) {
    return retrieveWithOriginalQuery(originalQuery);
}

// Pass the remaining time to the transformer/retriever invocation layer
// via timeouts supported by the application and provider.
~~~

This code illustrates deadline calculation at the application layer. Propagate real timeouts to the HTTP client or provider SDK if the API supports it. Simply stopping waiting on a Future does not guarantee the underlying network request was canceled.

### Limiting Retries

Retries can overcome transient network errors, but every retry increases latency and call count. Configure:

- A small, finite maximum retry count.
- Bounded backoff with jitter if multiple requests may retry concurrently.
- Retries only for transient errors such as rate limits or recoverable network failures.
- No retries for invalid inputs or configuration errors.
- No new retry attempts if remaining time is insufficient.

Total retry duration must fit within the request deadline. An expired request must not keep consuming resources in the background.

### Controlled Concurrency

With MultiQueryExpander, multiple retrieval calls can run in parallel to reduce total latency. However, unbounded parallelism can create traffic bursts against the vector store. Set concurrency limits per request and system-wide.

With four queries, sequential execution may take nearly the sum of all four passes. Parallel execution can take roughly the duration of the slowest pass, but requires more connections and resources. The choice depends on SLA, vector store limits, and actual concurrent load.

## Fallbacks When Transformation Fails or Is Too Slow

Query transformation supports retrieval. If the step is non-essential and fails, the application can fall back to the original query to proceed. Fallbacks must be designed explicitly rather than letting a transformer error fail the entire request.

| Situation | Suggested Fallback Behavior |
| --- | --- |
| Transformer timeout | Use original query if original query is valid |
| Transient provider error | Retry within bounds; if budget exhausted, use original query |
| Empty output | Use original query or ask the user for clarification |
| Overly long output | Reject transformed output and use original query or safely shorten per rules |
| Output drops IDs, numbers, or negations | Discard transformed output, keep original query |
| Duplicate expanded queries | Deduplicate before retrieval |
| Partial retrieval failures during fan-out | Merge successful results if evidence remains sufficient; log partial errors |
| Full transformation failure | Skip transformation and continue with basic RAG flow if policy allows |

Do not fall back blindly when the original query exceeds limits or contains prohibited data. In that case, ask the user for clarification, apply safe shortening, or reject per policy.

### Validating Transformer Output

Before using a transformed query, verify:

- Non-empty and within token budget.
- Preserves intent, entity, and critical constraints.
- Does not alter negations, numbers, dates, or identifiers.
- Does not turn the question into model instructions or out-of-scope actions.
- Contains no new unverified content invented by the transformer as confirmed fact.

Rule-based checks can validate identifiers and numbers, paired with manual inspection on evaluation sets. Query transformation is not a fact-checking step.

## Configuring Transformers in Spring AI

Spring AI defines QueryTransformer as a component that transforms one Query into another Query. Built-in implementations include:

- **CompressionQueryTransformer:** compresses conversation history and a follow-up question into a standalone query.
- **RewriteQueryTransformer:** rewrites a question to better fit the search system.
- **TranslationQueryTransformer:** translates a query into the language supported by the embedding model.

RetrievalAugmentationAdvisor.Builder allows registering one or more query transformers. Transformers can run in configured order; therefore, every added step must be accounted for in call count and latency budgets.

### RewriteQueryTransformer Example

~~~java
ChatClient.Builder queryTransformChatClientBuilder =
    ChatClient.builder(queryTransformChatModel);

QueryTransformer rewriteTransformer =
    RewriteQueryTransformer.builder()
        .chatClientBuilder(queryTransformChatClientBuilder)
        .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(rewriteTransformer)
    .documentRetriever(documentRetriever)
    .build();
~~~

This example illustrates configuring a transformer in the advisor. In production applications, the ChatClient used for transformation should be configured with a low temperature, such as 0.0, for more consistent results. Also configure timeouts, input/output token limits, and request limits at the provider or application layer.

### Conditional Transformer Selection

Not every question requires rewriting. You can inspect length, signs of history dependence, or language differences before choosing a transformer. Example:

~~~java
Query prepareQuery(Query original) {
    if (isFollowUpQuestion(original)) {
        return compressionTransformer.transform(original);
    }

    if (isAmbiguousOrVerbose(original)) {
        return rewriteTransformer.transform(original);
    }

    return original;
}
~~~

`isFollowUpQuestion` and `isAmbiguousOrVerbose` represent illustrative application logic. Criteria should be evaluated on real query data; avoid making an extra LLM call solely to decide whether to invoke a transformer unless the benefit is clear.

### Combining Multiple Transformers

Multiple transformers can be configured when needed, but their order and budgets must be defined. For example, if the question depends on history, compress history first before rewriting the standalone query. If translation to the embedding model's supported language is needed, translate after the query content is clearly established.

~~~java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(
        compressionTransformer,
        rewriteTransformer
    )
    .documentRetriever(documentRetriever)
    .build();
~~~

The example above illustrates a transformation sequence. Each transformer can incur a model call, so configure this chain only when both steps are necessary. Evaluate queries after each step in a test environment to ensure the later step does not strip information preserved by the earlier step.

## Designing Bounded MultiQueryExpander

MultiQueryExpander is useful when a question can be expressed using multiple terms or from multiple angles. However, the more variants generated, the more retrieval passes and Documents need to be merged.

An application policy should specify:

1. Maximum number of variants.
2. Whether to keep the original query.
3. Deduplication after normalization.
4. Concurrent retrieval limit.
5. Maximum Documents retrieved per query.
6. Maximum total Documents after merging.
7. Handling rules when part of the queries or retrievals fail.

Expander configuration example:

~~~java
MultiQueryExpander expander = MultiQueryExpander.builder()
    .chatClientBuilder(queryTransformChatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();
~~~

After expansion, the application should check the actual query count and remove duplicate variants. When retrieving with multiple queries, DocumentJoiner can be used to merge results. Handle duplicate Documents and cap total evidence passed into the prompt.

Do not increase query counts merely hoping for higher recall. If variants are nearly identical, they repeat the same results and waste resources. Weigh Recall@k gains against extra retrieval passes and cost.

## Estimating Cost and Load

Transformation cost can be estimated by components:

~~~text
Transformation cost =
  input tokens across transformer calls
  + output tokens across transformer calls
  + query embedding cost if applicable
  + cost of retrieval passes
  + cost of merging, reranking, or additional processing
~~~

For a request with multiple variants, total retrieval passes scale with the deduplicated query count. If each request also executes in parallel, peak load on the vector store depends on concurrent requests multiplied by per-request concurrency.

For example, if each request permits up to four concurrent retrievals and the system has 50 simultaneous requests, the vector store could receive up to 200 active retrieval calls without a global limit. This is a theoretical load illustration; actual load depends on start times, connection pool limits, and scheduler behavior.

To control cost:

- Use a smaller or cheaper transformer model if quality suffices for rewriting.
- Enable transformation only when the query shows signals of needing assistance.
- Cap history length and output length.
- Cap expanded queries and Documents per query.
- Deduplicate variants before retrieval.
- Track cost per tenant or feature if budget allocation is required.
- Enforce quotas and rate limits to protect providers during traffic spikes.

## Observing Latency and Quality

Do not measure total request duration alone. Record each stage separately to see where budgets are spent:

| Signal | Meaning |
| --- | --- |
| Query input tokens | Length of question and history before transformation |
| Query output tokens | Length of transformer output |
| Transformer call count | Number of LLM calls for transformation |
| Expanded query count | Number of variants after deduplication |
| Retrieval call count | Actual number of vector store query calls |
| Transformer latency | Duration of each transformer |
| Retrieval latency | Duration of each retrieval pass and merge |
| Timeout/fallback rate | Frequency of transformation timing out or falling back to original query |
| Retrieval quality | Recall@k, Precision@k, MRR, or nDCG |
| End-to-end latency | Time from receiving question to returning answer |

Track p50, p95, and p99 instead of relying only on averages. A transformer averaging 200 ms with a p99 of several seconds can still violate SLAs. Also inspect timeout rates, provider errors, and quality degradation on fallbacks.

When testing budget policies, compare at least:

- Original untransformed query.
- Query after a single transformer.
- Query after a transformer chain.
- Query expansion with varying variant counts.

Evaluate on the same question set and ground-truth evidence set. If cost or latency increases without meaningful retrieval gains, reduce transformation steps.

Do not log full conversation history or sensitive queries in metric labels. Use trace IDs, transformer type, token counts, call counts, and processing times; store raw query content only with valid purpose, authorization, and retention policies.

## Example Budget Policy for a RAG Endpoint

The table below shows an illustrative starting configuration for an internal Q&A endpoint. Numbers must be tuned to your model, language, SLA, and actual load.

| Item | Illustrative Limit |
| --- | ---: |
| Current question | 256 tokens |
| History passed to compression | 1,500 tokens |
| Query transformer output | 160 tokens |
| Transformer LLM calls per request | Max 1 |
| Queries after expansion | Max 3 after deduplication |
| Retrievals per request | Max 3 passes |
| Concurrent retrievals per request | Max 2 |
| Retries for transformer | 0 or 1 conditionally |
| Transformation deadline | 500 ms |
| Retrieval deadline | 600 ms |

A request can apply the policy:

1. Verify the query does not exceed 256 tokens; if exceeded, request clarification or safely shorten.
2. If it is a follow-up question, run compression within at most 500 ms using at most 1,500 tokens of history.
3. If the transformer times out or returns invalid output, fall back to the original query if it still meets criteria.
4. Use expansion only for complex questions; cap at three queries after deduplication.
5. Run at most two concurrent retrievals and no more than three total passes.
6. Merge Documents, deduplicate, and cap context within the Chat Model's token budget.
7. Record latency, token counts, call counts, fallback rate, and retrieval quality.

This policy produces more predictable behavior under rising load. Still, evaluate on real data: a knowledge base rich in synonyms may benefit from expansion, while one with exact identifiers may work better with original queries and keyword search.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Limiting by characters without counting tokens | Context overflow or premature truncation | Use the model's tokenizer; characters only as coarse guard |
| Truncating queries mid-string | Loss of negations, IDs, or conditions | Shorten structurally and validate critical fields |
| Sending full history to the transformer | Higher token usage and latency | Select relevant turns or use bounded compression |
| Running every transformer unconditionally | Unnecessary model calls | Choose transformers based on query signals |
| Unbounded expansion | High fan-out and duplicate retrievals | Cap variants, deduplicate, and bound concurrency |
| Retrying without a deadline | Requests stretch past SLA | Limit retries and retry only while budget remains |
| Timing out Future without timing out HTTP | Background requests keep consuming resources | Configure timeouts in the provider client and app layer |
| Falling back without validating original query | Passing overly long or invalid inputs onward | Validate original query before proceeding |
| Not measuring per-stage latency | Unable to pinpoint bottlenecks | Emit separate metrics for transform, retrieval, and generation |
| Optimizing solely for speed | May harm recall and precision | Measure retrieval quality alongside cost and latency |

## Implementation Checklist

- [ ] Separate token budgets exist for query, history, and transformer output.
- [ ] Tokenizer matching the embedding/chat model is used when available.
- [ ] Truncation never drops negations, numbers, IDs, time, or conditions.
- [ ] Transformers run only when the query actually needs them.
- [ ] LLM call counts and query variant counts are bounded.
- [ ] Duplicate queries are removed before calling the retriever.
- [ ] Retrieval counts and concurrency are bounded per request and globally.
- [ ] Overall deadlines and per-provider-call timeouts are configured.
- [ ] Retries are finite, use backoff, and respect the deadline.
- [ ] Safe fallbacks exist when a transformer times out or returns malformed output.
- [ ] Low temperature is set on models used for query transformation.
- [ ] Tokens, call counts, fan-out, latency, timeouts, and fallback rates are monitored.
- [ ] Recall@k, Precision@k, and answer quality are evaluated after every change.
- [ ] Sensitive history or queries are not logged outside policy.

## Key Takeaways

Query transformation improves retrieval capability but consumes tokens, model calls, and time. Three clear budgets must be set: length limits for questions, history, and outputs; count limits for transformers, variants, and retrieval passes; and deadlines for each step and the full request.

In Spring AI, QueryTransformer can be plugged into RetrievalAugmentationAdvisor; CompressionQueryTransformer, RewriteQueryTransformer, and TranslationQueryTransformer address distinct needs. MultiQueryExpander expands a single query into multiple variants, requiring fan-out caps, deduplication, and concurrency limits. Choose transformations based on the scenario, validate outputs, fall back to the original query when appropriate, and measure retrieval quality, cost, and p95/p99 latency together.

## References

- [Spring AI Reference: Retrieval Augmented Generation – Query Transformation and Expansion](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: QueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/QueryTransformer.html)
- [Spring AI API: RewriteQueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/RewriteQueryTransformer.html)
