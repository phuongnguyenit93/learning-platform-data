# Vector Normalization and the Relationship Between Vector Length and Metrics

In a semantic search system, an embedding model converts text into a numeric vector. Spring AI's `EmbeddingModel` generates vectors from a question or from individual document chunks; `VectorStore` stores those vectors along with content and metadata to find the chunks closest to the question. Search results depend on how vectors are compared. Therefore, you need to understand how vector length affects each metric and when to normalize vectors.

Normalization usually means scaling a vector to a length of 1 while preserving its direction. This makes the dot product and Euclidean distance produce the same similarity ranking order as cosine similarity. However, normalization is only appropriate when it is consistent with how the embedding model was trained and the metric used by the vector store.

After this lesson, you will be able to:

- Compute the L2 norm of a vector and normalize a vector to unit length.
- Distinguish between cosine similarity, dot product, and Euclidean distance.
- Explain why magnitude affects dot product and Euclidean distance, but does not affect cosine similarity.
- Choose an appropriate normalization strategy and metric when integrating `EmbeddingModel` with `VectorStore`, including stores backed by PostgreSQL and pgvector.

## 1. Vectors have both direction and magnitude

An embedding vector can be pictured as an arrow in a high-dimensional space. Its two fundamental properties are:

- **Direction** describes the vector's relative orientation in space. For embeddings, direction is typically the primary component representing semantic relationships.
- **Magnitude** (or norm) indicates how long the vector is. Magnitude can vary across inputs and across models.

For example, the two vectors `a = [3, 4]` and `b = [30, 40]` point in the same direction because `b = 10 × a`. The length of `a` is 5, while the length of `b` is 50. If a metric focuses on direction, these two vectors will be considered identical. If a metric also accounts for magnitude, they will yield different results.

In practice, embeddings typically have hundreds or thousands of dimensions. We cannot draw those dimensions directly, but the calculations for length, angle, and distance apply just as in the two-dimensional example.

## 2. Calculating vector length

The Euclidean length, also called the L2 norm, of a vector `x` with `n` components is computed as:

`||x||₂ = sqrt(x₁² + x₂² + ... + xₙ²)`

For `x = [3, 4]`:

`||x||₂ = sqrt(3² + 4²) = sqrt(25) = 5`

Length is always non-negative. A vector whose components are all 0 is the **zero vector**, which has a length of 0. The zero vector has no defined direction and cannot be normalized by dividing by its length.

The L2 norm is the standard normalization method when working with cosine similarity and common vector metrics. Besides L2, there is the L1 norm, computed as the sum of the absolute values of the components (`||x||₁ = |x₁| + ... + |xₙ|`). L1 and L2 norms produce different normalized vectors; they should not be grouped together as a single transformation.

## 3. L2 normalization scales a vector to unit length

L2 normalization divides each component of a vector by the vector's own L2 norm:

`x̂ = x / ||x||₂`

Here `x̂` denotes the normalized vector. If `x` is non-zero, then `||x̂||₂ = 1`. Dividing every component by the same positive factor preserves direction while changing magnitude.

For example, with `x = [3, 4]`, the length is 5, so the normalized vector is:

`x̂ = [3/5, 4/5] = [0.6, 0.8]`

The new length is `sqrt(0.6² + 0.8²) = 1`. The vector `[30, 40]` also normalizes to `[0.6, 0.8]`. Thus, two vectors that differ only by a scaling factor become the exact same vector after L2 normalization.

A simple Java helper can be used to compute this transformation:

```java
public final class VectorMath {

    private VectorMath() {
    }

    public static float[] l2Normalize(float[] vector) {
        if (vector == null || vector.length == 0) {
            throw new IllegalArgumentException("Vector must not be null or empty");
        }

        double sumSquares = 0.0;
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Vector contains a non-finite value");
            }
            sumSquares += (double) value * value;
        }

        double norm = Math.sqrt(sumSquares);
        if (norm == 0.0) {
            throw new IllegalArgumentException("Zero vector cannot be normalized");
        }

        float[] normalized = new float[vector.length];
        for (int i = 0; i < vector.length; i++) {
            normalized[i] = (float) (vector[i] / norm);
        }
        return normalized;
    }
}
```

The method uses `double` to accumulate the sum of squares to reduce rounding error and overflow risk during the norm calculation, then returns a `float` array matching the vector type commonly used in embedding pipelines. It validates against null/empty vectors, `NaN`, infinity, and zero vectors before dividing.

There is no need to repeatedly normalize a vector that already has unit length, although an extra normalization pass usually introduces only a tiny discrepancy due to floating-point precision. If a model documents that it returns normalized embeddings, verify that behavior from the documentation or by measuring on actual data.

## 4. How does magnitude affect each metric?

The three common metrics are cosine similarity, dot product, and Euclidean distance. All three use the vector's components, but they emphasize different properties.

### Cosine similarity: comparing the angle between two vectors

For two non-zero vectors `a` and `b`:

`cos(a, b) = (a · b) / (||a||₂ × ||b||₂)`

Where `a · b` is the dot product. Cosine similarity measures the cosine of the angle between the two vectors. It does not change if either vector is multiplied by a positive factor, because that factor appears in both the numerator and the denominator and cancels out.

Mathematically, cosine values fall within `[-1, 1]`:

- Near `1`: the two vectors point in nearly the same direction.
- Near `0`: the two vectors are nearly orthogonal.
- Near `-1`: the two vectors point in nearly opposite directions.

For many text embedding models, cosine similarity is a popular choice because it focuses on vector direction. Still, check the recommendations for the model you are using; not all embeddings are trained with the same objective.

### Dot product: accounting for both direction and magnitude

The dot product is computed as:

`a · b = a₁b₁ + a₂b₂ + ... + aₙbₙ`

It can also be written as:

`a · b = ||a||₂ × ||b||₂ × cos(a, b)`

This formula shows that the dot product is affected simultaneously by the angle and the lengths of the two vectors. Keeping direction fixed, increasing a vector's length increases the dot product proportionally. Therefore, if embedding magnitude does not carry meaning intended for ranking, dot product on unnormalized vectors may favor a vector simply because it is longer.

When both vectors are L2-normalized:

`||a||₂ = ||b||₂ = 1  ⇒  a · b = cos(a, b)`

In this case, dot product and cosine similarity yield the same value. This is why L2 normalization is useful when a system wants to use an efficient inner product calculation while still ranking by angle.

### Euclidean distance: measuring distance between two points

The Euclidean distance between two vectors is:

`d₂(a, b) = sqrt(Σᵢ (aᵢ - bᵢ)²)`

The smaller the distance, the closer the two points are. Unlike cosine similarity, Euclidean distance changes with vector magnitude. Two vectors pointing in the same direction but located at different positions along the same ray can still be far apart.

Expanding the squared distance gives:

`d₂(a, b)² = ||a||₂² + ||b||₂² - 2(a · b)`

If both vectors have length 1:

`d₂(a, b)² = 2 - 2(a · b) = 2(1 - cos(a, b))`

Therefore, for L2-normalized vectors, ranking by ascending Euclidean distance is equivalent to ranking by descending cosine similarity. Specifically, the larger the cosine, the smaller the Euclidean distance. This relationship only holds when both vectors are normalized in the same way.

### Comparison table

| Metric | Primary quantity | Does magnitude affect it? | How to read results |
|---|---|---|---|
| Cosine similarity | Angle between two vectors | No | Higher is more similar |
| Dot product | Product of lengths and cosine of angle | Yes | Higher is closer under this metric |
| Euclidean distance | Distance between two points | Yes | Smaller is closer |

When both vectors are L2-normalized, dot product equals cosine similarity, and Euclidean distance produces the same ranking order as both, in the reverse direction since it is a distance measure.

## 5. Numerical example: same direction, different lengths

Consider three vectors:

- `a = [3, 4]`, with length 5.
- `b = [4, 3]`, with length 5.
- `c = [30, 40]`, with length 50 and the same direction as `a`.

For `a` and `b`:

- Dot product: `a · b = 3×4 + 4×3 = 24`.
- Cosine similarity: `24 / (5×5) = 0.96`.
- Euclidean distance: `sqrt((3-4)² + (4-3)²) = sqrt(2) ≈ 1.414`.

For `a` and `c`:

- Dot product: `a · c = 3×30 + 4×40 = 250`.
- Cosine similarity: `250 / (5×50) = 1`.
- Euclidean distance: `sqrt((3-30)² + (4-40)²) = 45`.

According to cosine, `c` is completely aligned with `a`. According to dot product, the score for pair `(a, c)` is much larger because `c` is longer. According to Euclidean distance, the two vectors are 45 units apart even though they point in the same direction. The three results do not contradict one another: each metric is answering a different question.

After L2 normalization:

- `â = [0.6, 0.8]`.
- `b̂ = [0.8, 0.6]`.
- `ĉ = [0.6, 0.8]`.

Now, `â · b̂ = 0.96`, cosine similarity is also `0.96`, and Euclidean distance is `sqrt(0.08) ≈ 0.283`. The two vectors `â` and `ĉ` coincide, so dot product is `1`, cosine similarity is `1`, and Euclidean distance is `0`.

This example illustrates the goal of normalization: removing the effect of magnitude scaling so that comparison focuses on direction. If magnitude contains a signal intentionally encoded by the model, removing it can discard useful information.

## 6. Application in a Spring AI pipeline

In a Spring AI application, `EmbeddingModel` generates embeddings for document content and queries. `VectorStore` typically manages embedding generation when adding documents and when searching with a query. A basic flow looks like:

```java
// Generate an embedding for inspection or processing in a custom pipeline.
float[] rawEmbedding = embeddingModel.embed(text);
float[] unitEmbedding = VectorMath.l2Normalize(rawEmbedding);

// Standard VectorStore flow: documents and queries are embedded
// through the VectorStore's own configuration.
vectorStore.add(documents);

List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);
```

The two blocks above serve different purposes. Calling `embeddingModel.embed(text)` lets the application obtain and process the vector directly. Meanwhile, `vectorStore.add(documents)` and `similaritySearch(...)` belong to Spring AI's abstraction layer: VectorStore can invoke the model itself to embed documents and queries. Computing `unitEmbedding` in a separate variable does not automatically cause VectorStore to store that vector.

If explicit normalization is required in a system using `VectorStore`, place the transformation at a point where both document embeddings and query embeddings pass through, such as an embedding model adapter/decorator or the vector store integration layer. Both sides must use the same model, the same dimensionality, and the same transformation. Normalizing only document vectors or only query vectors can skew rankings under dot product and Euclidean distance.

When designing the pipeline, check the following points:

1. **Embedding model:** determine whether the model normalizes its output automatically and which metric is recommended. Do not assume every model needs normalization.
2. **Consistency:** the exact same processing must apply to data written to the store and to queries during search. When changing models or normalization methods, regenerate old embeddings before comparing against new ones.
3. **VectorStore metric:** choose cosine, inner product, or Euclidean based on the objective and how the model produces embeddings. Metric names and optimization direction (higher score or lower distance) depend on the datastore API.
4. **Vector dimensions:** the dimensionality stored in the schema must match the dimensionality returned by `EmbeddingModel`. Normalization does not change dimensionality.
5. **Chunks and metadata:** each embedded document chunk should preserve metadata to filter by source, document type, access permissions, or version. Normalization is not a substitute for chunking and metadata design.

### Choosing a metric with PostgreSQL and pgvector

With pgvector, the three commonly used comparison modes are cosine distance, L2 distance, and inner product. At the SQL level, pgvector provides corresponding operators such as `<=>` for cosine distance, `<->` for L2 distance, and `<#>` for negative inner product. The inner product operator returns the negative of the dot product to support ascending distance ordering in queries.

If using L2-normalized embeddings, inner product can substitute for cosine similarity in ranking because the two quantities produce the same order. L2 distance also yields the same order as cosine distance on unit vectors. If using unnormalized vectors, the three metrics can give different results; choose according to your search objective and model recommendations.

In Spring AI, metric configuration belongs to the specific `VectorStore` integration. Check the distance type and index type settings for the version you are using, ensuring the index is created for the matching operator/metric. Changing metrics may require rebuilding the index so queries use the intended execution path.

## 7. When to normalize and when to preserve magnitude?

L2 normalization is generally appropriate when:

- The model recommends cosine similarity or produces embeddings whose magnitude carries no ranking meaning.
- The system wants to use dot product while needing results equivalent to cosine similarity.
- The system wants to use Euclidean distance while preserving cosine ranking order, provided all vectors are normalized.

Consider keeping the raw vectors when:

- Model documentation states that vector magnitude contains useful information or the model was trained to use dot product on unnormalized embeddings.
- The application needs to reproduce the exact metric recommended by the model or embedding service.
- The current pipeline has already been evaluated and tuned on raw vectors; changing normalization may alter retrieval results.

There is no rule that normalized vectors are always better. Evaluate using a set of questions and documents representative of your application. You can compare metric/normalization configurations using Precision@k, Recall@k, MRR, or nDCG, while monitoring latency and query cost. The right metric depends on whether the system needs to find all relevant documents, surface the best result at the top, or balance both.

## 8. Common mistakes and verification checks

| Mistake | Consequence | Fix |
|---|---|---|
| Dividing a vector by a norm of 0 | Produces `NaN` or infinity | Reject zero vectors before normalizing |
| Normalizing stored data but not queries | Dot product/Euclidean no longer share meaning between both sides | Put the transformation in a shared pipeline |
| Choosing a metric misaligned with model training | Result ordering may be degraded | Check model recommendations and measure on an evaluation set |
| Mixing embeddings from different models or versions | Vectors may have the same dimensions but not the same semantic space | Track model/version and re-embed on changes |
| Thinking normalization changes dimensionality | Incorrect schema configuration | Keep dimensions unchanged; only component values change |
| Changing metrics while keeping a mismatched index | Queries may fail to leverage the index properly | Check operator class and rebuild index when needed |

Several technical checks should be automated before writing vectors:

- The vector is non-empty and matches the configured dimensionality.
- Every component is a finite number (`Float.isFinite`).
- The norm is non-zero if the pipeline requires normalization.
- The post-normalization norm is approximately 1 within floating-point tolerance, e.g., `|norm - 1| < 1e-5` for appropriate vectors and precision.
- Document vectors and query vectors go through the same model and the same preprocessing steps.

## 9. Connecting fundamentals to retrieval quality

Normalization and metrics directly affect the ordering of returned chunks. When evaluating retrieval quality, hold the document set, chunking strategy, metadata filters, and question set constant; then vary one factor at a time such as normalization or metric. This evaluation approach helps determine whether improvements come from the metric or from other changes in the pipeline.

For example, with the same set of embeddings, you can run three configurations: cosine on raw vectors, dot product on normalized vectors, and Euclidean distance on normalized vectors. In terms of mathematical ordering, these three configurations are equivalent if the data contains no zero vectors and calculations are implemented consistently. If actual results differ significantly, check how VectorStore re-embeds data, the normalization step on both sides, the metric/index actually in use, and approximation error from ANN search.

When deploying on large datasets, balance quality against cost. ANN indexes such as HNSW or IVFFlat reduce the number of vectors compared, but can introduce discrepancies relative to exact search. Therefore, measure both top-k quality and latency on data scaled close to the production environment. Normalization gives metrics clean mathematical relationships; it does not by itself guarantee accurate retrieval if chunking, metadata, indexing, or embedding data are inadequate.

## Key takeaways

- The L2 norm is the square root of the sum of squared vector components.
- L2 normalization divides each component by the norm, bringing a non-zero vector to length 1 while preserving direction.
- Cosine similarity ignores magnitude; dot product and Euclidean distance are affected by magnitude.
- For two L2-normalized vectors, dot product equals cosine similarity; Euclidean distance produces the same ranking order as cosine.
- In Spring AI, ensure document embeddings and query embeddings are processed consistently through `EmbeddingModel` and `VectorStore`.
- Choose normalization and metrics based on model characteristics, vector store configuration, and evaluation results on real data.
