# Balancing Relevance with Information Diversity

In a Retrieval-Augmented Generation (RAG) application, a retriever may return multiple passages very close to the question that essentially repeat the same point. If all of those passages are placed into the context, the model receives multiple copies of one kind of evidence while other facets of the question are omitted. Conversely, trying to pull documents from many different topics or sources without maintaining relevance can fill the context with noise.

Therefore, the ranking and refinement step must balance two goals:

- **Relevance:** does the document answer or support the question?
- **Diversity:** do the selected documents contribute distinct perspectives, facets, or pieces of evidence rather than repeating existing content?

In Spring AI, this logic can be placed after retrieval and reranking via document post-processing before building context. One commonly used technique is Maximal Marginal Relevance (MMR). Beyond MMR, an application can combine source caps, allocation across question facets, and a token budget. The goal is not to pick differing documents at any cost, but to select an evidence set that is both relevant and covers enough required information.

## Why Might the Top K Results Lack Diversity?

Vector search typically finds chunks closest to the query under an embedding metric. If one document contains multiple passages phrased around the same topic, those chunks can dominate the top K. This is not necessarily a flaw in the vector store: those passages may genuinely be nearest to the query under the chosen metric. The issue is that a top-K list reflects only each passage's individual fit without accounting for what new contribution it adds over already selected passages.

For example, a user asks:

> Explain how to implement multi-factor authentication, allowed exceptions, and compliance checks.

Retrieval results might contain:

| Rank | Chunk content | Supported facet |
|---|---|---|
| 1 | Description of enabling MFA for admin accounts | Implementation |
| 2 | Reiteration of the requirement to enable MFA for admin accounts | Implementation |
| 3 | MFA configuration example for admin accounts | Implementation |
| 4 | Exceptions for service accounts | Exceptions |
| 5 | Audit evidence and compliance verification | Verification |

Taking only the top three results gives context heavy on implementation details while missing exceptions and verification evidence. Every chunk may be relevant to the question, yet the set fails to cover the question.

Another scenario is multiple sources copying the same content. Picking three distinct URLs does not guarantee three distinct perspectives. Conversely, two chunks from the same document can complement each other, such as one stating a rule and another stating an exception. Therefore, diversity must be evaluated at the content and facet level, not merely by counting sources.

## Two Goals That Must Be Considered Together

### Relevance

Relevance indicates whether a document is useful for the current query. It can be estimated using:

- Similarity scores from vector search.
- Lexical search or hybrid retrieval scores.
- Cross-encoder reranker scores.
- Human-assigned relevance labels in an evaluation set.
- Business rules such as approval status, effective date, or source trustworthiness.

These scores do not necessarily share the same scale. A similarity score is not a probability of truth; scores from two different retrievers should not be summed directly without calibration. A high-scoring passage can still be outdated, missing conditions, or merely on a similar topic.

### Diversity

Diversity measures the degree to which selected documents contribute distinct information. Considerations include:

- **Semantic diversity:** passages address different content or ideas.
- **Facet coverage:** each important part of the question has supporting evidence.
- **Source diversity:** results are not dominated by a single source when multiple trustworthy sources exist.
- **Temporal/version diversity:** comparing evolution or versions may be needed, provided current documents are clearly distinguished from historical ones.
- **Evidence-type diversity:** regulations, implementation examples, figures, test results, or operational guides.

You should not maximize every form of diversity simultaneously. If a user asks a narrow question about a specific API, multiple documents from the same technical documentation set may be the best evidence. If the user asks for a comparison or multi-faceted analysis, coverage and diversity carry higher value.

## Maximal Marginal Relevance (MMR)

MMR selects documents iteratively so that each document is both relevant to the query and minimally redundant with already selected documents. The algorithm does not just ask "is this passage relevant?" but also "what does this passage contribute beyond the current set?".

A common formulation:

```math
\operatorname{MMR}(d) =
\lambda \cdot \operatorname{Rel}(d,q)
- (1-\lambda) \cdot
\max_{s \in S}\operatorname{Sim}(d,s)
```

Where:

- \(d\) is the candidate document under consideration.
- \(q\) is the query.
- \(S\) is the set of already selected documents.
- \(\operatorname{Rel}(d,q)\) is the relevance between the document and the query.
- \(\operatorname{Sim}(d,s)\) is the similarity between the candidate document and an already selected document.
- \(\lambda\) is the trade-off parameter between relevance and diversity, typically between 0 and 1.

In the first selection round, \(S\) is empty, so the algorithm typically picks the document with the highest relevance. In subsequent rounds, documents are penalized if they are too similar to a document already in the set.

### Understanding the Lambda Parameter

| Lambda value | Behavior | When appropriate |
|---|---|---|
| Close to 1 | Prioritizes relevance, mild penalty for overlap | Narrow questions needing a precise answer on one topic |
| In the middle | Balances relevance and marginal new information | Multi-faceted questions needing broad context coverage |
| Close to 0 | Prioritizes reducing similarity among documents | Exploring multiple perspectives, provided a minimum relevance threshold is enforced |

There is no single optimal lambda across all knowledge bases. If lambda is too low, MMR can pick an unrelated document just because it is different. If lambda is too high, results revert nearly to pure relevance ranking and may still repeat points. Calibrate using a representative query set and analyze separately by question type.

## Preparing Data for MMR

MMR requires two signals: candidate relevance to the query and similarity between candidates. A pipeline can typically obtain them as follows:

1. The retriever fetches a candidate set broader than the final number of documents needed for context.
2. A reranker or calibrated relevance mechanism ranks candidates against the query.
3. Candidate embeddings are used to measure similarity between documents.
4. MMR iteratively selects documents by marginal relevance score.
5. The context builder packs content within the token budget and retains citation metadata.

Diagram:

```mermaid
flowchart TD
    Q["Question"] --> R["Retrieve candidate pool"]
    R --> F["Filter ACL, version, and validity conditions"]
    F --> K["Re-rank by relevance"]
    K --> V["Fetch candidate embeddings"]
    V --> M["MMR selection"]
    M --> B["Context packing by token budget"]
    B --> C["Preserve provenance and citations"]
    C --> G["ChatModel"]
```

### Why Is a Broader Candidate Pool Needed?

If retrieval returns only the exact final document count, the diversity step has no alternatives to swap in for repetitive chunks. For example, if 5 final chunks are needed, you might fetch 20 or 30 initial candidates and then select 5. Numbers are illustrative; the candidate pool must be tuned to corpus size, cost, latency, and recall.

Expanding the candidate pool can improve the chance of finding distinct facets, but also increases the number of documents to rerank and compare. Measure whether deeper-ranked candidates genuinely contribute new evidence or merely add noise.

### Normalizing Relevance Before Combining

MMR combines relevance with a similarity penalty, so both signals must sit on compatible, meaningful scales. Do not feed raw scores from a vector store directly into the formula if those scores have a value range or good/bad direction different from inter-embedding similarity.

Options include:

- Using normalized or calibrated reranker scores.
- Converting ranks into monotonic scores such as reciprocal rank to reduce score-scale dependence.
- Normalizing via a fixed rule determined on an evaluation set.
- Applying a relevance gate: dropping candidates below an acceptance threshold before running MMR.

Per-batch min-max normalization can help, but it is sensitive to outliers and shifts scores depending on batch composition. If used, document the calculation and test when the candidate pool changes. Do not interpret normalized scores as probabilities of truth.

## Implementing MMR Selection

Spring AI can introduce post-processing into the retrieval pipeline via the `DocumentPostProcessor` abstraction in Modular RAG architecture. MMR selection logic can be implemented in a separate service and invoked from the post-processor. This keeps the algorithm decoupled from the vector store and easy to test with mock data.

To illustrate, assume each candidate already has:

- `Document` containing content and source metadata.
- `relevance` within a defined normalized range.
- `embedding` of the candidate content.

Defining the intermediate model:

```java
import org.springframework.ai.document.Document;

public record RankedCandidate(
        Document document,
        double relevance,
        float[] embedding
) {}
```

Cosine similarity function:

```java
public final class VectorSimilarity {

    private VectorSimilarity() {}

    public static double cosine(float[] left, float[] right) {
        if (left.length != right.length) {
            throw new IllegalArgumentException("Vector dimensions differ");
        }

        double dot = 0.0;
        double leftNorm = 0.0;
        double rightNorm = 0.0;

        for (int i = 0; i < left.length; i++) {
            dot += left[i] * right[i];
            leftNorm += left[i] * left[i];
            rightNorm += right[i] * right[i];
        }

        if (leftNorm == 0.0 || rightNorm == 0.0) {
            return 0.0;
        }

        return dot / (Math.sqrt(leftNorm) * Math.sqrt(rightNorm));
    }
}
```

Greedy MMR selector:

```java
import java.util.ArrayList;
import java.util.List;

public final class MmrSelector {

    private MmrSelector() {}

    public static List<RankedCandidate> select(
            List<RankedCandidate> candidates,
            int limit,
            double lambda) {

        if (limit <= 0 || candidates.isEmpty()) {
            return List.of();
        }
        if (lambda < 0.0 || lambda > 1.0) {
            throw new IllegalArgumentException("lambda must be in [0, 1]");
        }

        List<RankedCandidate> remaining = new ArrayList<>(candidates);
        List<RankedCandidate> selected = new ArrayList<>();

        while (!remaining.isEmpty() && selected.size() < limit) {
            RankedCandidate best = null;
            double bestScore = Double.NEGATIVE_INFINITY;

            for (RankedCandidate candidate : remaining) {
                double redundancy = 0.0;
                for (RankedCandidate chosen : selected) {
                    double cosine = VectorSimilarity.cosine(
                            candidate.embedding(),
                            chosen.embedding());
                    // Map cosine [-1, 1] to [0, 1] to match the relevance scale.
                    double normalizedSimilarity = (cosine + 1.0) / 2.0;
                    redundancy = Math.max(redundancy, normalizedSimilarity);
                }

                double mmrScore = lambda * candidate.relevance()
                        - (1.0 - lambda) * redundancy;

                if (mmrScore > bestScore) {
                    bestScore = mmrScore;
                    best = candidate;
                }
            }

            selected.add(best);
            remaining.remove(best);
        }

        return List.copyOf(selected);
    }
}
```

This is a minimal greedy implementation illustrating the formula. In a production system, verify:

- Relevance is normalized and within the proper domain.
- All candidate embeddings belong to the same embedding space and configuration.
- Vectors are non-null, share the same dimension, and handle zero-norm cases.
- The input list has already excluded unauthorized or expired documents.
- IDs and source metadata are preserved when returning `Document` objects.

Raw cosine similarity spans -1 to 1. In the illustrative selector, this value is mapped to [0, 1] before serving as redundancy to match normalized relevance. This is an implementation choice; if using another transform or clipping, recalibrate lambda and re-evaluate.

The snippet also computes similarity between each candidate and every already selected document on each iteration. For large candidate pools, you can cache the similarity matrix or use optimized structures to cut cost. Basic greedy computation scales with candidate count, selected count, and vector comparison cost.

### Integrating with DocumentPostProcessor

`DocumentPostProcessor` receives the query and list of `Document` objects, returning the processed list. You can wrap the MMR selector inside a dedicated implementation. Because `Document` objects do not consistently carry raw embedding vectors across all backends, the application needs a step to compute or fetch candidate embeddings. Do not assume `Document` objects returned from every `VectorStore` contain the original vector.

Integration skeleton example:

```java
DocumentPostProcessor diversityProcessor = (query, documents) -> {
    // 1. Apply permission and validity checks beforehand.
    // 2. Produce a normalized relevance score for each Document.
    // 3. Generate embeddings for candidate content in the same embedding space.
    // 4. Create RankedCandidate objects and call MmrSelector.select(...).
    // 5. Return Documents in selected order while preserving metadata.
    return diversityService.select(query, documents, 8, 0.72);
};
```

`diversityService` is an application-defined service; the snippet shows the integration point, not a built-in Spring AI bean. In a pipeline using `RetrievalAugmentationAdvisor`, the post-processor can be configured after retrieval/joining. Verify the exact signature and builder of your project's Spring AI version.

## Combining MMR with Other Diversity Rules

MMR optimizes content differentiation via embeddings. In some tasks, semantic metrics alone are insufficient. Business rules can be combined to ensure the context set achieves desired coverage.

### Capping Chunks from a Single Document

If one document has many nearly identical chunks, cap the number of chunks selected from the same `sourceId` or `documentId`. Keep this cap flexible: a question requiring a multi-step procedure may need several consecutive chunks from the same document.

### Allocating by Question Facets

For multi-part questions, identify facets such as implementation, security, operations, cost, or evaluation. Then select at least one piece of evidence for each important facet, provided sufficiently relevant candidates exist.

Facets can be derived from question structure, rules, or an LLM analysis step. If using an LLM, verify the facet output so it neither drops conditions nor invents requirements absent from the question.

### Diversity by Source

You can set a source cap to prevent one provider from monopolizing the context. However, do not force equal counts per source when quality and trustworthiness differ. One authoritative source can be far more reliable than multiple secondary pages. Apply source priority, approval status, and effective dates before balancing counts.

### Diversity Over Time

For questions about changes or trends, documents from multiple timestamps can be selected. For questions about current policy, expired documents must be removed or marked historical before diversification. Temporal diversity must never let old evidence compete equally with current rules when the question asks for current status.

A combined policy might include: permission and validity filtering, relevance reranking, MMR selection, source/facet caps, and context packing. Order and priorities must be tested on a representative query set.

## Example: Selecting a Document Set for a Multi-Faceted Question

Suppose the candidate pool contains six passages:

| Candidate | Normalized relevance | Content |
|---|---:|---|
| A | 0.96 | How to enable MFA for admin accounts |
| B | 0.94 | MFA configuration example similar to A |
| C | 0.91 | Exception conditions for service accounts |
| D | 0.89 | Audit procedure to verify MFA |
| E | 0.87 | Guide for handling lost MFA devices |
| F | 0.84 | Another passage repeating content from A |

Taking the top 3 purely by relevance yields A, B, C. The first two overlap heavily in content. MMR can select A first, then favor C or D depending on their similarity to A. The final set can cover implementation, exceptions, and audit, matching the three-faceted question much better.

This only works when C and D still have sufficiently high relevance. If D discusses audits in general without relating to MFA, a relevance gate must drop D before MMR. Diversity must never compensate for low relevance.

## Context Packing After Selection

The selected list must still be packed into context within the model's token limit. A fixed chunk count does not guarantee context fits budget because chunk lengths vary.

A context builder should:

1. Keep the priority order after rerank/MMR or apply an intentional ordering policy.
2. Estimate tokens using a tokenizer matching the generation model.
3. Stop or trim when hitting the context budget.
4. Preserve titles, sources, pages, versions, and citation IDs.
5. Never strip negations, conditions, units, or exception clauses.
6. Never blur boundaries between documents when concatenating text.

If a chunk does not fit the budget, it can be condensed by selecting the passage directly supporting the question, provided meaning and source are preserved. When compressing with an LLM, treat compressed content as a derivative of the original document and keep links to the source ID; never treat a summary as an independent source.

## Evaluating Relevance and Diversity

A more diverse configuration does not automatically yield better answers. Measure both individual document quality and set-level quality.

| Evaluation group | Metrics / checks | What to learn |
|---|---|---|
| Relevance | Precision@K, Recall@K | Does the selected set still retain relevant evidence? |
| Ranking | MRR, nDCG | Are critical documents prioritized properly? |
| Redundancy | Intra-list similarity, near-duplicate chunk rate | Does the result set repeat ideas excessively? |
| Coverage | Facet coverage, evidence coverage | Do key parts of the question have evidence? |
| Source diversity | Unique source count, distribution across providers | Is the set dominated by a single source? |
| Answer quality | Groundedness, citation accuracy, completeness | Is the answer complete, accurate, and traceable? |
| Operations | Tokens, p50/p95 latency, cost | Does diversity inflate cost beyond its benefit? |

Intra-list similarity is typically calculated from the average or maximum similarity between pairs of selected documents. Lower values generally indicate less semantic overlap, though they do not by themselves prove the set is useful. Facet coverage measures how many key facets have at least one supporting piece of evidence. Clear labels or evaluation criteria are needed to define facets and relevance.

Run ablations across configurations:

- Pure relevance top K.
- Relevance reranking followed by count limiting.
- MMR across several lambda values.
- MMR combined with source caps or facet coverage.

Keep the same candidate pool, index, retriever, and context budget when comparing. Changing multiple factors at once makes it hard to tell whether gains come from MMR or another setting. Break down results by question type: narrow questions, multi-faceted questions, comparison questions, temporal trend questions, and questions needing a single authoritative source.

## Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Selecting for diversity without a relevance gate | Context holds distinct documents that fail to answer the question | Filter irrelevant candidates before MMR |
| Lambda too low | Trades direct evidence for mere difference | Calibrate lambda by query type |
| Candidate pool too narrow | No alternatives to replace duplicate chunks | Bounded over-fetching and recall measurement |
| Using unscaled raw scores | MMR mis-prioritizes due to mismatched signal ranges | Normalize or use calibrated relevance ranks |
| Mixing embeddings from different spaces | Inter-candidate similarity becomes meaningless | Use a verified uniform embedding space |
| Treating every URL as a distinct perspective | Mirrored sources still repeat identical content | Evaluate semantic and provenance diversity |
| Forcing equal chunks per source | Low-quality sources enter context | Use trust tiers and flexible source caps |
| Dropping all chunks from the same document | Loses complementary sections like rules and exceptions | Cap per source rather than banning completely |
| Losing metadata during re-selection | Citations and provenance break | Return original `Document` objects or preserve full metadata |
| Evaluating diversity alone | Set has low overlap yet answer quality drops | Measure relevance, coverage, and groundedness together |

## Implementation Checklist

- Determine whether questions require multiple facets before enabling diversity selection.
- Fetch a candidate pool broad enough yet bounded in latency and cost.
- Enforce ACLs, status, versions, and validity conditions prior to selection.
- Use normalized relevance scores or a reliable reranker.
- Compute inter-candidate similarity within the same embedding space.
- Choose lambda through empirical evaluation rather than one value for all question types.
- Apply source caps or facet coverage when needed, while allowing complementary passages from the same source.
- Preserve IDs, metadata, attribution, and citations throughout selection.
- Pack context within the token budget without cutting key conditions.
- Measure relevance, redundancy, coverage, answer quality, latency, and cost.

Balancing relevance with diversity helps context hold complementary evidence instead of multiple copies of the same point. MMR provides a greedy selection approach driven by relevance and overlap, while source caps and facet coverage add business-specific rules. When relevance is secured first, diversity is calibrated with data, and provenance remains intact, a Spring AI RAG pipeline can build fuller context while controlling accuracy, citations, and cost.
