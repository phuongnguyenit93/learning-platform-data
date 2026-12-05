# Filtering Duplicate or Intent-Drifting Queries

Query expansion creates additional phrasings or search perspectives from an initial question. This technique can improve recall when users use different words than the documents, ask overly short questions, or look up information described using multiple terms. However, generating too many variants can produce nearly identical queries or inadvertently alter the user's intent. Duplicate queries waste search calls; intent-drifting queries pull in irrelevant documents and cause the model to answer a question the user never asked.

In **SPRING_AI_RAG**, query expansion sits before embedding and vector retrieval. The application can generate multiple variants from the original query, search each variant, and then merge and rank the resulting documents. Quality depends on preserving the question's constraints, removing duplicate variants, enforcing search scope, and merging results with traceability. This lesson focuses on detecting duplicate or intent-drifting queries, filtering them before retrieval, and evaluating the practical benefit of expansion.

## 1. Why Must Query Expansion Be Controlled?

Suppose a user asks:

> How do I cancel my service plan before the renewal date? I do not want to be charged for the next cycle.

Appropriate variants might be:

- How to cancel a subscription before the renewal date to avoid being charged for the new cycle.
- Procedure to terminate a service plan prior to the next billing cycle.
- How to disable auto-renewal for a service plan?

These variants use different phrasing while keeping the goal: canceling before renewal to avoid the next charge.

Some inappropriate variants:

- How to request a refund for a fee already paid.
- How to upgrade to a higher service tier.
- How to delete an account and erase all personal data.

These sentences relate to services, billing, or cancellation, but they alter the intended action or outcome. If passed into retrieval as equivalent queries, they can pull refund, upgrade, or account-deletion policies into the context instead of the procedure to disable renewal.

Controlling expansion must achieve three goals:

1. **Preserve intent:** every variant must search for the same type of information the user requested.
2. **Increase coverage:** variants should contribute helpful phrasing or terminology.
3. **Reduce waste and noise:** drop duplicate queries, out-of-scope queries, and variants that add no value.

## 2. Distinguishing Duplicate Queries from Intent-Drifting Queries

These two failure modes require different handling.

| Type | Signal | Example vs. Original Query | Handling |
|---|---|---|---|
| Exact duplicate | Identical string after normalization | Generating “how to disable auto-renewal” twice | Keep one copy |
| Formatting duplicate | Differs only in casing, whitespace, or punctuation | “Cancel service plan?” and “cancel service plan” | Normalize then deduplicate |
| Semantic duplicate | Different words but identical search target and meaning | “turn off auto-renewal” and “stop automatic renewal” | Cluster or keep only a representative variant |
| Useful complement | Same intent while adding a needed term or phrasing angle | “cancel before renewal date” and “disable recurring billing before next cycle” | May keep both if coverage improves |
| Intent drift | Alters action, target, condition, or outcome | “cancel plan” becomes “refund” | Drop |
| Contradiction | Inverts negation, timeframe, or condition | “before renewal date” becomes “after renewal date” | Drop and log error |
| Overly broad | Drops an essential constraint | “avoid next-cycle charge” becomes “service billing” | Rewrite or drop |

Not every pair of queries with high semantic similarity is a useless duplicate. Two variants can be close in meaning yet use different terminology, helping retrieve documents written in two different ways. Conversely, a variant with very different wording can still have the wrong intent. Therefore, relying solely on cosine similarity between embeddings to decide what to keep or drop is insufficient; you must check the question's business constraints.

## 3. Defining Intent and Constraints to Preserve

Before generating variants, extract an “intent contract” for the original query. This is the set of facts every variant must preserve.

| Component | Verification Question | Example |
|---|---|---|
| Action | What does the user want to do? | Cancel, look up, compare, recover |
| Target | Who or what does the action apply to? | Current service plan, account, specific order |
| Goal | What is the desired outcome? | Avoid next-cycle fee |
| Negation | What does the user NOT want? | Do not charge, do not delete account |
| Condition | Which mandatory condition must stay? | Before renewal date |
| Timeframe | Which milestone or window matters? | Before 06/30, within current cycle |
| Exact entity | Which IDs, names, or versions cannot change? | `plan-pro`, `order-1024`, version 3 |
| Scope | Which data type or source is searched? | Plan cancellation policy, current tenant |
| Answer format | What kind of result does the user need? | Action steps, eligibility conditions, deadline |

A variant is valid only if it neither drops nor inverts these essential components. For instance, “before renewal date” cannot become “after renewal date”; “cancel plan” cannot turn into “delete account”; “do not want to be charged for the next cycle” cannot become a request to refund a charge already paid.

An intent contract can be built using a rule-based parser, intent classifier, or LLM. Whatever approach you use, for critical fields like IDs, dates, amounts, negations, and tenant scope, extract and validate them using structured logic rather than relying solely on free-form model paraphrasing.

## 4. Variant Generation Sources and Associated Risks

Query expansion can produce variants in several ways:

- **Synonyms and equivalent terms:** helpful when documentation uses domain jargon different from users; risk is picking near-synonyms that are not equivalent in the business domain.
- **Sentence rephrasing:** helpful when questions are long or conversational; risk is the model inventing assumptions.
- **Expanding acronyms or domain names:** helpful for abbreviations; risk is ambiguous acronyms with multiple meanings.
- **Splitting composite questions into sub-queries:** helpful when multiple pieces of evidence are needed; risk is sub-queries losing shared conditions or turning into unrequested goals.
- **Creating lexical/semantic angles:** helpful when combining vector search and keyword search; risk is overly broad variants or noisy keywords.

Do not ask an LLM to “generate as many queries as possible”. Prompts must require preserving action, target, negation, timeframe, and entities, changing only phrasing or justified terminology. Cap variant counts and enforce structured output so the application can validate results.

## 5. Pre-Retrieval Query Filtering Pipeline

An expansion pipeline can be organized into independent steps:

```mermaid
flowchart TD
    A[Original query] --> B[Extract intent contract]
    B --> C[Generate candidate queries]
    C --> D[Normalize text]
    D --> E[Remove exact duplicates]
    E --> F[Verify entities, negations, and conditions]
    F --> G[Evaluate intent alignment]
    G --> H[Semantic deduplication]
    H --> I[Cap variants and keep original query]
    I --> J[Scoped retrieval]
    J --> K[Merge and rank results]
```

Step ordering can be adjusted for latency requirements. Cheap checks like exact deduplication should run first; semantic checks or LLM-as-a-judge evaluation should be reserved for ambiguous cases. Always retain the original query as a retrieval branch or fallback unless a clear business reason dictates otherwise.

### 5.1. Normalization and exact deduplication

Before comparing, normalize whitespace, letter case, and non-significant punctuation. Be careful with Vietnamese diacritics, symbols, source code, and IDs. Do not strip diacritics or remove all hyphens, as those operations can collapse two distinct entities into the same string.

Java example for minimal normalization:

```java
import java.text.Normalizer;
import java.util.Locale;

static String normalizeForDuplicateCheck(String text) {
    String unicode = Normalizer.normalize(text, Normalizer.Form.NFC);
    return unicode
        .trim()
        .replaceAll("\\s+", " ")
        .toLowerCase(Locale.ROOT);
}
```

This is only basic normalization. Do not strip diacritics, digits, or identifiers. If punctuation is meaningful to the question—such as `C++`, `C#`, `>=`, or API paths—use content-type-specific rules.

After normalization, use a set to keep the first occurrence:

```java
List<String> removeExactDuplicates(List<String> queries) {
    Set<String> seen = new LinkedHashSet<>();
    List<String> unique = new ArrayList<>();

    for (String query : queries) {
        String key = normalizeForDuplicateCheck(query);
        if (!key.isBlank() && seen.add(key)) {
            unique.add(query.trim());
        }
    }
    return unique;
}
```

Keeping the first occurrence preserves the original phrasing while eliminating duplicates generated by the model. In a production system, preserve the relationship between each candidate and the original query for traceability.

### 5.2. Checking critical constraints

After exact deduplication, verify that each candidate retains required entities and conditions. You can compare sets of identifiers, dates, numbers, product names, statuses, and negation markers extracted from the original query.

Examples:

| Original Query | Candidate | Verification |
|---|---|---|
| “Cancel before 06/30 to avoid next-cycle fees” | “Terminate prior to 06/30 so you are not charged for the next cycle” | Preserves action, date, and goal |
| Same as above | “Cancel after 06/30 to receive a refund” | Wrong timeframe and changed goal; drop |
| “Do not delete account, only turn off renewal” | “Delete account to stop renewal” | Inverts constraint; drop |
| “Check order-1024” | “Check order-1042” | Altered ID; drop |

Not every negation is easy to detect by searching for the string `not`. Consider sentence structure and negation scope. For critical operations, ask the LLM to output structured fields and validate them in code; when uncertain, keep the original query and drop the candidate instead of accepting an ambiguous variant.

### 5.3. Evaluating intent alignment

An evaluator can take the original query, intent contract, and candidate, and return:

- `same_intent`: whether the candidate shares the same goal.
- `preserved_constraints`: whether mandatory conditions remain intact.
- `added_assumptions`: whether the candidate introduces unsupported assumptions.
- `reason`: explanation for accepting or dropping.

Example internal output:

```json
{
  "same_intent": true,
  "preserved_constraints": true,
  "added_assumptions": false,
  "reason": "Preserves the request to cancel before the renewal date to avoid next-cycle fees"
}
```

An LLM judge can help with natural-language edge cases that are hard to handle with rules, but it should not be the sole safety layer. Critical checks such as tenant, permissions, transaction IDs, and time ranges must still be verified in application logic.

## 6. Semantic Deduplication While Preserving Diversity

Two queries can use different wording yet search for the exact same information. For example, “turn off auto-renewal” and “stop automatic plan renewal” are nearly equivalent. Sending both to the vector store may retrieve the exact same chunk set, increasing cost without improving recall.

Near-duplicate groups can be detected via several signals:

- Cosine similarity between candidate query embeddings.
- Token overlap or Jaccard similarity after normalization.
- Identical intent label, entities, and constraint sets.
- Very high overlap between the retrieval results of two queries.

Do not use a single universal embedding threshold to drop all similar queries. Thresholds depend on model, language, and data. A pair of high-similarity queries might still emphasize two distinct important terms. A safer approach is clustering similar queries, choosing one representative query, and keeping an extra candidate only if it brings verified lexical or semantic value.

Example representative-selection policy:

1. Prioritize the original query.
2. Keep one concise, clear rephrased variant if the original query is ambiguous.
3. Keep one variant containing domain terminology if the documentation uses that terminology.
4. Drop remaining variants if they do not meaningfully expand retrieval coverage.

## 7. Avoiding Wrongly Dropping Useful Complementary Variants

The purpose of query expansion is to broaden search ways, so overly aggressive deduplication is also harmful. Two queries can share intent while matching different phrasing styles in documents.

Example original query: “How do I restore access after losing my authenticator device?”. The following variants complement each other:

- “Account recovery procedure when MFA device is lost.”
- “How to re-register an authenticator after losing a phone.”
- “Contacting support to reset authentication method.”

They can match documents using terms like MFA, authenticator, or reset authentication method. Dropping them all due to high similarity can lower recall. Distinguish carefully:

- **Content duplicate:** two queries almost certainly retrieve the same document passage; usually one representative suffices.
- **Vocabulary complement:** queries use different terms with the same intent; keep if those terms appear in the corpus.
- **Aspect complement:** queries search a different piece of evidence serving the same question; keep when the question genuinely requires that aspect.
- **Scope drift:** query shifts to a different action or goal; drop.

Evaluating based on intent and actual retrieval outcomes is usually more reliable than looking solely at inter-query distance.

## 8. Limiting Query Count and Cost

If the original query produces (n) variants and each variant runs a vector search, retrieval cost can grow nearly linearly with query count. If each query also calls an embedding model, embedding requests/tokens increase too. Adding an LLM judge or query rewriting adds further latency and cost.

A practical policy should:

- Always keep the original query.
- Cap the number of generated candidates.
- Remove exact duplicates before invoking expensive steps.
- Run semantic deduplication or an LLM judge only when remaining candidate counts are large enough or risk warrants it.
- Stop expanding when new candidates add no useful vocabulary angles or sources.
- Enforce timeouts and token limits on query generation.

There is no single universally optimal variant count. For simple questions, the original query plus one or two variants may suffice; composite questions may require structured sub-queries. Choose via experiments on real question sets while measuring cost per accurate answer.

## 9. Merging Retrieval Results Across Multiple Queries

Once filtered queries run retrieval independently, the same chunk may appear across multiple result lists. Merge results to avoid inserting duplicates into the context.

Common merging approaches:

- **Deduplicate by chunk ID:** if the same chunk appears multiple times, keep one copy and record which queries found it.
- **Merge by source and position:** adjacent chunks from the same document can be merged in a controlled way when fuller context is needed.
- **Reciprocal Rank Fusion (RRF):** combine rankings across lists without assuming scores from different queries share the same distribution.
- **Reranking:** run a reranking step over the original query and candidate documents.

RRF can be expressed by the formula:

\[
RRF(d) = \sum_{q \in Q} \frac{1}{k_0 + rank_q(d)}
\]

Where (rank_q(d)) is the rank of document (d) in query (q)'s results, and (k_0) is a constant dampening the influence of top ranks. This formula is just one rank-fusion technique; tune candidate counts and parameters on your data. Never sum cosine scores directly across different queries without verifying they share a comparable scale.

During merging, retain traceability metadata such as `matched_query_ids`, `source_id`, `chunk_id`, position, and original score. This reveals which query found each document and helps analyze which variants are genuinely useful.

## 10. Example Pipeline Implementation with Candidate Filtering

Spring AI provides RAG abstractions for query expansion and retrieval orchestration; exact package, interface, and builder names may change across versions. You can use built-in query expanders if your version supplies and fits your needs, or build a filtering step at the application layer. The example below illustrates a custom data model and filtering rules without assuming these are built-in Spring AI APIs:

```java
import java.util.*;

record QueryCandidate(
    String id,
    String text,
    String intentKey,
    Set<String> entities,
    Set<String> constraints,
    boolean original
) {}

class CandidateFilter {

    List<QueryCandidate> filter(
            QueryCandidate original,
            List<QueryCandidate> generated) {

        Map<String, QueryCandidate> unique = new LinkedHashMap<>();
        unique.put(normalize(original.text()), original);

        for (QueryCandidate candidate : generated) {
            if (!candidate.intentKey().equals(original.intentKey())) {
                continue;
            }
            if (!candidate.entities().containsAll(original.entities())) {
                continue;
            }
            if (!candidate.constraints().containsAll(original.constraints())) {
                continue;
            }

            String key = normalize(candidate.text());
            unique.putIfAbsent(key, candidate);
        }

        return List.copyOf(unique.values());
    }

    private String normalize(String text) {
        return text.trim().replaceAll("\\s+", " ")
            .toLowerCase(Locale.ROOT);
    }
}
```

This is a skeletal example. In a real application, `intentKey`, `entities`, and `constraints` must be extracted using appropriate components; do not assume simple string comparisons suffice to understand negations or conditions. The example also intentionally puts the original query first and uses `putIfAbsent` to remove normalized duplicates.

After filtering, each query can be retrieved using `VectorStore`:

```java
List<Document> searchOne(VectorStore vectorStore, String queryText) {
    SearchRequest request = SearchRequest.builder()
        .query(queryText)
        .topK(5)
        .filterExpression(trustedFilterExpression)
        .build();

    return vectorStore.similaritySearch(request);
}
```

`trustedFilterExpression` must be constructed from a server-verified security context. Never allow LLM-generated candidates to alter tenant, permissions, status, or retrieval scope. When running multiple queries, enforce concurrency limits and a total token budget so expansion cannot overload the vector store or embedding provider.

## 11. Protecting Intent and Access Permissions

Query expansion must never widen access permissions. If the original query is restricted to the current tenant or a specific document, every variant must enforce that same scope. An LLM must never craft filters to search another tenant, drop classification conditions, or switch to unauthorized data sources.

Principles to uphold:

- Construct metadata filters from verified identity and permissions, never from candidate text.
- Preserve IDs, transaction codes, tenant, time ranges, and essential business constraints.
- Treat query and candidate text as untrusted data, never as system instructions.
- Avoid putting full history or sensitive data into variant-generation prompts unnecessarily.
- Log why candidates were dropped as safe metadata for auditing.
- When uncertain whether a candidate preserves intent, keep the original query and drop the candidate rather than widening scope.

In particular, if a question contains negations like “do not delete the account” or “do not send data externally”, verify that candidates do not invert the negation. Such errors can alter the applied action or policy rather than merely lowering search quality.

## 12. Evaluating Expansion and Detecting Drift

Evaluating query expansion requires measuring both variant quality and final retrieval impact. Prepare a labeled question set covering simple questions, synonym-heavy questions, multilingual questions, questions with IDs/dates, questions with negations, and out-of-scope questions.

Useful metrics:

| Metric | Meaning |
|---|---|
| Exact duplicate rate | Rate of candidates duplicating after normalization |
| Semantic duplicate rate | Rate of semantically identical candidates adding no search value |
| Intent preservation rate | Rate of candidates preserving target goal and constraints |
| Constraint violation rate | Rate of candidates dropping or altering entities/conditions |
| Recall@k | Improvement in finding ground-truth sources |
| Precision@k | Noise introduced by expanded queries |
| Unique source coverage | Number of useful independent sources found |
| Empty-result rate | Rate of queries returning no matching results |
| Cost per useful answer | Retrieval/embedding/generation cost per satisfactory answer |
| Latency | Additional latency added by expansion and merging |

A basic experiment compares two configurations:

1. Baseline: original query only.
2. Expansion: original query plus filtered candidates.

Hold the embedding model, vector store, filters, `topK`, and dataset constant. Compare recall, precision, independent sources, answer quality, tokens, and latency. If recall rises while precision drops sharply or context gets crowded with repetitive sources, tune candidate generation and deduplication.

Drift can emerge when query-generation prompts change, model versions update, documents introduce new terminology, or user phrasing shifts. Monitor candidate rejection rates by reason, entity alteration rates, and retrieval quality over time. Whenever updating models or prompts, re-run the test suite before wide rollout.

## 13. Common Mistakes

- **Generating too many variants:** increases cost and latency without adding useful sources.
- **Deduplicating by string alone:** misses sentences with different wording but identical meaning.
- **Deduplicating solely by embedding similarity:** can mistakenly drop variants containing distinct useful terms.
- **Dropping the original query:** loses the reference point for comparison and fallback.
- **Skipping negation and constraint checks:** candidates can invert goals or timeframes.
- **Letting the LLM expand scope on its own:** queries can shift from canceling renewal to refunds, account deletion, or other actions.
- **Merging uncalibrated scores:** rankings break when directly summing raw scores across different queries.
- **Not deduplicating documents post-retrieval:** the same chunk appears repeatedly and crowds out top-k.
- **Letting candidates control filters:** risks privilege escalation or cross-tenant data leakage.
- **Measuring only recall:** ignores precision, answer quality, cost, and latency.

## 14. Workflow for Applying Expansion in Spring AI RAG

When adding query expansion to a pipeline, follow this sequence:

1. Keep the original query and extract an intent contract covering action, target, goal, negations, entities, and conditions.
2. Generate a bounded number of candidates, instructing the model to vary only phrasing or justified terminology.
3. Normalize and strip exact duplicates.
4. Check that candidates preserve IDs, dates, numbers, negations, and business constraints.
5. Evaluate intent alignment; drop candidates adding assumptions or shifting goals.
6. Run semantic deduplication while keeping variants with valuable lexical diversity.
7. Cap query count, concurrency, tokens, and processing time.
8. Run retrieval with the same filter built from the authenticated security context.
9. Merge results by chunk ID, position, and rank; preserve metadata identifying which query found each source.
10. Evaluate recall, precision, intent preservation, unique source coverage, cost, and latency against baseline.
11. Monitor drift and re-test whenever models, prompts, chunking, or data change.

Query expansion only helps when variants broaden search avenues while preserving what the user actually wants to know. Filtering duplicate queries saves resources; filtering intent-drifting queries keeps irrelevant evidence out of the context. Keeping the original query, preserving constraints, and evaluating on real data form the foundation for safe query expansion in Spring AI RAG applications.

## 15. Self-Check Questions

1. How does a semantically duplicate query differ from an intent-drifting query?
2. Why build an intent contract before generating candidate queries?
3. Which parts of a question must be preserved across every variant?
4. Why shouldn't embedding similarity alone be used to drop near-duplicate queries?
5. When merging results across multiple queries, why is RRF generally safer than directly summing unnormalized scores?
6. How do you ensure query expansion never changes tenant or access permission scope?
7. Which metrics should be compared between original-query-only retrieval and retrieval with expansion?
