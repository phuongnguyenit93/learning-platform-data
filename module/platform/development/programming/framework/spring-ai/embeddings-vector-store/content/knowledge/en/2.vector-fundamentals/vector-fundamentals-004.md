# Distinguishing Distance, Similarity Score, and Probability of Correctness

When using embeddings to search documents in Spring AI, results are usually ordered by a number called a *similarity score* or *distance*. This number is useful for ranking vectors close to the query, but it does not by itself tell you whether the document is definitely correct.

Three concepts need to be separated:

- **Distance:** measures separation between two vectors. By common convention, a smaller distance means the two vectors are closer.
- **Similarity:** measures how alike two vectors are. For common measures, a higher score means the two vectors are more similar.
- **Probability of correctness (probability):** expresses the likelihood that an event occurs—for example, that a document is genuinely relevant or an answer is genuinely true. To interpret a number as a probability, you need evaluation data and an appropriate calibration step.

Distinguishing these three concepts helps you choose the right metric, set grounded retrieval thresholds, and avoid mistakenly assuming that a high-scoring result guarantees a correct answer.

## 1. How do embedding vectors represent content?

An embedding model converts text into a numeric vector of fixed dimensionality. We can denote the query vector as \(q\), a document chunk vector as \(d\), with both belonging to \(\mathbb{R}^n\).

```text
Query text    ── EmbeddingModel ──> vector q
                                        │
                                        │ compare using metric
                                        ▼
Document text ── EmbeddingModel ──> vector d ──> distance / similarity
```

The model learns to place semantically related content in regions with specific geometric relationships. Vectors of two passages about the same topic can be close even if they use different wording. Conversely, two passages sharing the same words can still differ in meaning depending on context.

Distance or similarity only measures geometric relationships between vectors according to a chosen formula. They do not comprehend content the way a human does, nor do they verify a factual statement in a document.

In a Spring AI flow, `EmbeddingModel` generates embeddings for text and `VectorStore` stores, indexes, and finds vectors matching a query. Search depends simultaneously on the embedding model, chunking strategy, metric, and vector store configuration.

## 2. How do distance and similarity differ?

The two groups of measures answer closely related questions, but with opposite interpretation directions:

- Distance is usually **minimized**: a lower value means closer.
- Similarity is usually **maximized**: a higher value means more alike.

Never look at a number and conclude it is good or bad before knowing the metric's formula and ranking direction.

### 2.1. Cosine similarity and cosine distance

Cosine similarity measures the angle between two vectors, rather than directly measuring their lengths:

\[
\operatorname{cosine}(q,d)=
\frac{q\cdot d}{\lVert q\rVert\,\lVert d\rVert}
\]

Where \(q\cdot d\) is the dot product and \(\lVert q\rVert\) is the vector length. For non-zero vectors, cosine similarity lies in the range \([-1,1]\):

- Near \(1\): the two vectors point in the same direction.
- Near \(0\): the two vectors are nearly orthogonal.
- Near \(-1\): the two vectors point in opposite directions.

Real-world embeddings may cluster in one region of the space, so they do not necessarily span the full range of values. Score distributions depend on the model and the data.

Cosine distance is commonly defined as:

\[
\operatorname{cosineDistance}(q,d)=1-\operatorname{cosine}(q,d)
\]

Under this definition, cosine distance lies in the range \([0,2]\), and lower values indicate closer vectors. Some libraries or systems may transform distance into a score using their own convention; always check the documentation of the system in use.

Cosine is often useful when you want to compare vector direction and reduce the influence of vector magnitude. This is why it appears frequently in semantic search. However, no metric is inherently best for every embedding model and every dataset.

### 2.2. Dot product (inner product)

The dot product is computed as:

\[
q\cdot d=\sum_{i=1}^{n}q_i d_i
\]

Higher dot product values are typically ranked higher when a system uses inner product as its criterion. Unlike cosine similarity, dot product is affected by both vector direction and vector magnitude. Two vectors pointing in the same direction with different lengths can yield different dot products.

If both vectors have been L2-normalized to length 1, we have:

\[
q\cdot d=\operatorname{cosine}(q,d)
\]

In that case, ranking by dot product and cosine similarity produces the same order. If vectors are not normalized, do not assume these two measures are equivalent.

### 2.3. Euclidean distance (L2 distance)

Euclidean distance measures the length of the straight line connecting two points in vector space:

\[
\operatorname{L2}(q,d)=
\sqrt{\sum_{i=1}^{n}(q_i-d_i)^2}
\]

Values are always non-negative; equal to 0 when two vectors are identical. Smaller values indicate the two vectors are closer in Euclidean geometry. This metric is sensitive to vector magnitude and the scale of each dimension.

### 2.4. Quick comparison

| Measure | Quantity computed | Better ranking direction | Key point to watch |
|---|---|---|---|
| Cosine similarity | Angle between two vectors | Higher | Less dependent on vector magnitude |
| Cosine distance | One minus cosine similarity under the common definition | Lower | Must verify whether the system uses this exact transformation |
| Dot product / inner product | Sum of products of corresponding components | Higher | Affected by vector magnitude |
| Euclidean / L2 distance | Straight-line length between two vectors | Lower | Sensitive to magnitude and scale |

Some vector stores represent inner product as **negative inner product** so it can be sorted ascending like other distances. Therefore, field names like `score`, `distance`, or query operators are not enough to determine which direction is better; you must read the metric's definition.

## 3. Numerical example: one pair of vectors, multiple measures

Suppose a query vector and two document vectors are:

\[
q=(1,0),\quad d_1=(0.8,0.6),\quad d_2=(0,1)
\]

These vectors are purely for illustrating the calculations and do not represent embeddings of any specific sentence.

| Vector pair | Cosine similarity | Cosine distance | Euclidean distance |
|---|---:|---:|---:|
| \(q,d_1\) | 0.8 | 0.2 | approx. 0.632 |
| \(q,d_2\) | 0 | 1.0 | approx. 1.414 |

Under all three perspectives in this example, \(d_1\) is closer to \(q\) than \(d_2\). However, the values 0.8, 0.2, and 0.632 cannot be compared directly against each other: they belong to different measures and value scales.

Another example shows why dot product and cosine are not synonymous. Consider \(q=(1,0)\), \(a=(1,0)\), and \(b=(2,0)\):

- Cosine similarity for both pairs \((q,a)\) and \((q,b)\) is 1 because they point in the same direction.
- Dot product is 1 and 2, respectively.
- Euclidean distance is 0 and 1, respectively.

Cosine treats two vectors pointing in the same direction as maximally similar, whereas dot product and Euclidean still reflect differences in magnitude. Consequently, ranking results can change when you change the metric or vector normalization.

For L2-normalized vectors, cosine and Euclidean have a monotonic relationship:

\[
\lVert q-d\rVert^2=2-2\operatorname{cosine}(q,d)
\]

This explains why the two metrics can produce the same ordering in the unit-vector case. That relationship is no longer guaranteed when vectors are unnormalized.

## 4. Why is a similarity score not a probability of correctness?

A similarity score is the output of a geometric formula. A probability is a quantity with statistical meaning: across similar cases, the predicted event must occur with matching frequency if the probability model is well calibrated.

For example, suppose a system returns a document chunk with a cosine similarity of `0.84`. We can only say that this chunk achieved a similarity score of 0.84 under the active metric and implementation. We cannot automatically infer that:

- The document has an 84% chance of being right.
- There is an 84% chance the document fully answers the question.
- An answer generated from the document has an 84% chance of being accurate.

Similarity scores are not produced with probability guarantees. Scores may be uncalibrated, distributions can vary across queries, and scores also depend on the embedding model, data, chunking strategy, metric, metadata filters, and vector store.

Two distinct questions must also be separated:

1. **Is the document relevant to the query?** This is a relevance question in the retrieval step.
2. **Is the document's content true and is the final answer accurate?** This is a question of source quality, reasoning, and answer generation.

A document can be very close semantically yet outdated, missing applicability conditions, or containing false information. A relevant document may also answer only part of the question. Retrieval scores do not replace content inspection and answer evaluation.

## 5. Reading retrieval results in Spring AI

Spring AI provides the `VectorStore` abstraction to perform similarity search. An application can send a query and limit the number of returned results using `SearchRequest`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeRetriever {

    private final VectorStore vectorStore;

    public KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(8)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

In this example, `topK(8)` requests at most the eight best-matching results according to the vector store's ranking. It does not mean all eight documents are relevant or correct. The application still needs to examine the content, metadata, and quality of the retrieved chunks.

Spring AI and individual `VectorStore` implementations may expose distance/score information differently. When displaying or logging scores, check the contract of your Spring AI version and active adapter, as well as the name and meaning of any returned metadata fields. Do not rename a distance value to `confidence` without a proper probability calibration step.

### 5.1. Distinguishing topK and similarity threshold

`topK` caps the maximum number of results. `similarityThreshold` sets a floor to filter out results that fail to meet the similarity condition supported by the abstraction or adapter. Both parameters can be combined once you understand how the adapter computes and converts scores:

```java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(8)
        .similarityThreshold(0.72)
        .build();

List<Document> documents = vectorStore.similaritySearch(request);
```

The value `0.72` here is purely a syntax example, not a recommended threshold for every project. Before configuring it, confirm which similarity score and metric the adapter interprets the threshold against. Never apply the exact same number across different vector stores or embedding models.

If the threshold is too low, weak results can slip into the context and increase noise. If the threshold is too high, the system may miss useful documents or return no results at all. Threshold selection must be based on a labeled query set, not on a hunch that a number looks high.

## 6. Notes when using PGvector

PGvector provides different operators for common vector metrics. For an embedding column of type `vector`, common operators include:

| Operator | Meaning | Ascending sort means |
|---|---|---|
| `<=>` | Cosine distance | Closer vector by cosine |
| `<->` | Euclidean / L2 distance | Closer vector by L2 |
| `<#>` | Negative inner product | Larger inner product |

Illustrative query example with cosine distance:

```sql
SELECT
    id,
    content,
    embedding <=> :query_vector AS cosine_distance
FROM document_chunks
ORDER BY embedding <=> :query_vector ASC
LIMIT 8;
```

Table names, column names, and vector bind syntax should be adjusted to match your application's schema and driver. The crucial point is that `<=>` returns **distance**: smaller values come first. If the application exposes `1 - cosine_distance` as a cosine similarity per the corresponding definition, name the field clearly to avoid confusing the direction.

For queries using `<#>`, the result is the negative inner product. Sorting ascending prioritizes larger inner products because a negative number with a larger magnitude is arithmetically smaller. Do not interpret that negative value directly as cosine similarity.

When creating an HNSW or IVFFlat index, the index's operator class must match the metric used in the query. For example, cosine uses `vector_cosine_ops`, L2 uses `vector_l2_ops`, and inner product uses `vector_ip_ops`. Querying with one metric while indexing for another can prevent the system from using the index as expected or cause search behavior misaligned with your design goals.

## 7. Selecting metrics and thresholds using evaluation data

There is no single fixed threshold that works well for every project. A practical process should start with a set of queries representative of how users actually search.

### Step 1: Fix experimental conditions

Record the embedding model and version, vector size, normalization method, chunking strategy, metric, vector store configuration, and metadata filters. Ensure query vectors and document vectors are generated under compatible configurations. If you change the model or preprocessing, re-evaluate.

### Step 2: Build a labeled query set

For each query, identify which documents are relevant, partially relevant, or irrelevant. Labels should follow clear business criteria. Include short queries, long queries, synonyms, paraphrases, multi-intent queries, and cases where no matching document exists.

### Step 3: Measure ranking quality

Useful metrics include:

- **Precision@K:** the proportion of relevant documents among the top K results.
- **Recall@K:** the proportion of relevant documents found in the top K results out of all known relevant documents.
- **MRR (Mean Reciprocal Rank):** evaluates the rank position at which the first relevant result appears.
- **nDCG@K:** evaluates ranking order quality and can account for graded relevance levels.

These metrics evaluate retrieval and ranking. They do not prove that the answer generated by the model is true. If the goal is end-to-end RAG quality, add evaluations for completeness, correctness, citation accuracy, and groundedness in source documents.

### Step 4: Choose thresholds based on error cost

Test multiple thresholds on a validation set and observe precision, recall, and the rate of queries returning no results. If the system prioritizes keeping irrelevant documents out of the context, you may accept lower recall to increase precision. If missing a document carries a high cost, prioritize recall and design a subsequent reranking or verification step.

Keep a separate holdout test set untouched during threshold selection to verify generalization. Never select a threshold on the exact queries used to report final evaluation results.

### Step 5: Calibrate probabilities only when genuinely needed

If the product needs to display the probability that a document is relevant, collect labeled examples and train a calibration model from the score and relevant features. You can explore logistic/Platt scaling or isotonic regression, then evaluate on independent data using reliability diagrams and Brier score.

Even after calibrating the probability of document relevance, it remains a probability for the defined event and evaluated dataset. It does not automatically become the probability that the final answer is correct. Whenever the query distribution, document corpus, embedding model, or pipeline changes significantly, re-check calibration.

## 8. Common misinterpretations

| Misconception | Accurate understanding |
|---|---|
| A score of `0.9` means 90% accurate. | This is a metric score; interpreting it as a probability requires calibration on labeled data. |
| Larger distance is better. | For common distances such as cosine distance or L2, lower values indicate closer matches. |
| Cosine, dot product, and L2 always give the same order. | Only under certain conditions, such as normalized vectors, can their rankings be equivalent. |
| `topK(5)` means there are five good results. | It only caps the maximum number of returned results at five. |
| Raising the threshold always improves results. | A higher threshold may raise precision, but it also lowers recall and causes queries to return no results. |
| The document closest to the query definitely answers the question. | Embedding proximity does not guarantee a document is complete, up to date, or factually true. |

When retrieval is poor, inspect in order: embedding model compatibility, chunk quality, metadata filters, metric, operator/index class, `topK`, and threshold. Changing the threshold cannot fix an embedding that poorly represents content or a corpus missing the required sources.

## 9. Example application in a Spring AI system

Suppose a user asks: "How do we revoke access permissions when an employee leaves?". The vector store returns three chunks with similarity scores of `0.86`, `0.79`, and `0.74` as reported by the adapter. You can use the scores to rank and select candidates for the next processing step, but you must read the content:

1. The first chunk might describe the procedure for disabling accounts and revoking sessions.
2. The second chunk might be an offboarding checklist containing related information without technical details.
3. The third chunk might only discuss password policy, sharing related words without directly answering the question.

You cannot conclude that the first chunk has "86% accuracy" or that all three chunks qualify to enter the prompt. The application needs to inspect content, source, last-updated timestamp, and metadata such as department, system, or scope of applicability. If needed, use a reranker or a finer-grained relevance assessment step before generating an answer.

In operations, log enough details to reproduce any retrieval call: embedding model and version, metric, threshold, topK, filters, chunk IDs, and raw score/distance. Avoid storing only a generic field named `confidence`; field names should reflect the actual quantity, such as `cosineDistance` or `similarityScore`.

## 10. Key takeaways

- **Distance** measures separation; for common distances, lower means closer.
- **Similarity** measures likeness; for common similarities, higher means more similar.
- **Probability** describes the likelihood of an event and must be built, verified, and calibrated with appropriate data.
- Cosine, dot product, and Euclidean reflect different geometric aspects; the metric must match the embedding model and vector store configuration.
- In Spring AI, `topK` and `similarityThreshold` control candidate selection. They do not prove a document or answer is correct.
- Evaluate retrieval using a labeled query set and ranking metrics; evaluate answer correctness in a separate step.

When you clearly understand the meaning of each number, you can use embeddings and `VectorStore` to rank documents in a controlled manner while designing proper verification steps before bringing content into your application's responses.
