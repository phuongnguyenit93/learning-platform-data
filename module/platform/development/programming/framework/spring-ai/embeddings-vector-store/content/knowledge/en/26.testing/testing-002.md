# Using a Fake EmbeddingModel with Deterministic Vectors to Test Logic

In a Spring AI application, `EmbeddingModel` converts text into numeric vectors so downstream components can compare similarity, rank results, or insert vectors into a `VectorStore`. When testing this logic, calling a real embedding model for every test makes results depend on the network, credentials, API limits, model version, and input data. A test double returning fixed vectors gives you control over algorithm inputs and makes test results reproducible.

This lesson belongs to the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module. The module focuses on generating embeddings, storing vectors, semantic similarity search using `EmbeddingModel` and `VectorStore`, document processing, chunking, metadata/filtering, PGvector integration, retrieval quality evaluation, and search cost optimization. Within that scope, deterministic vectors are a tool for testing the logic controlled by the application: similarity calculation, threshold enforcement, ranking, edge-case data handling, and component coordination.

## Expected Outcomes

After this lesson, you will be able to:

- Explain why unit tests should not depend on a real embedding provider.
- Create an `EmbeddingModel` test double that returns deterministic vectors based on input content.
- Design small, easy-to-calculate vectors to test close, orthogonal, and opposite-direction cases.
- Test cosine similarity logic, acceptance thresholds, and invalid vector handling.
- Choose the right boundaries between unit tests, `VectorStore` adapter tests, and tests with a real embedding model.

## Why Deterministic Vectors?

A real embedding model can return high-dimensional vectors. Outputs are produced by a trained model, tokenizer, configuration, and specific version. Calling a provider in unit tests introduces several problems:

1. **Hard-to-isolate results:** if the model or configuration changes, vectors can change even when business logic has not.
2. **Environment dependencies:** tests require API keys, network access, and external services, and may hit rate limits.
3. **Cost and latency:** each test run can make billable requests and slow down the feedback loop.
4. **Hard to craft edge cases:** it is not easy to ask a real model to produce a vector with an exact cosine similarity of 0, 0.8, or -1.
5. **Hard to diagnose failures:** when an assertion fails, the root cause could lie in the provider, data, configuration, or application algorithm.

A test double eliminates those variables. The test predefines a mapping from text to vectors, then checks the output the algorithm must produce. The same input always receives the same vector, so failures are reliably reproducible.

A test double does not prove that a real embedding model understands semantics properly. It proves that the application handles the vectors it receives correctly. The semantic quality of the model still needs to be evaluated with a dedicated dataset and separate tests.

## Choosing the Right Type of Test Double

These terms are often used closely together, though their purposes differ slightly:

| Type | How It Works | When to Use |
|---|---|---|
| Stub | Returns predefined results for specific inputs | Testing logic with fixed vectors |
| Mock | Configurable return values plus call verification | Verifying the application calls `embed` with expected inputs and counts |
| Fake | Working alternative implementation, usually simpler than the real one | Testing multiple interactions in a test environment |
| Real embedding provider | Calls the live model | Evaluating embedding quality or controlled acceptance tests |

For unit tests, a Mockito mock configured to return fixed vectors is usually enough. Behaviorally, it acts as a stub; Mockito also lets you verify interactions when that is meaningful.

Do not build a fake embedding algorithm that mimics a real model if the goal is solely to test business logic. An explicit mapping table from text to vectors is easier to read and creates fewer false assumptions.

## Designing a Test Vector Set

Using three-dimensional vectors makes geometric relationships easy to see without reading a long list of numbers. Suppose the query vector is:

`q = [1, 0, 0]`

You can define three sample vectors:

| Case | Vector | Cosine with q | Meaning in Test |
|---|---|---:|---|
| Close to query | [0.8, 0.6, 0] | 0.8 | Above the 0.75 threshold |
| Orthogonal | [0, 1, 0] | 0 | Unrelated direction |
| Opposite direction | [-1, 0, 0] | -1 | Opposite direction |

Cosine similarity is computed using the formula:

`cos(a, b) = (Σᵢ aᵢ × bᵢ) / (√(Σᵢ aᵢ²) × √(Σᵢ bᵢ²))`

For `q` and the close-to-query vector:

`cos([1, 0, 0], [0.8, 0.6, 0]) = 0.8`

Therefore, if the threshold is 0.75, the test must accept the close vector and reject the orthogonal vector.

The vectors above are purely mathematical data for testing the algorithm. They do not represent real embeddings of a Vietnamese or English sentence. When testing against a `VectorStore` with dimensionality constraints, fixture vectors must have the exact dimensionality required by the schema or store configuration. Three-dimensional vectors fit algorithm unit tests; they are usually unsuitable for a PGvector table declared with a higher dimension count.

## Example: Testing Similarity Logic with a Fake EmbeddingModel

Suppose an application has a simple policy: take two text passages, generate an embedding for each, and decide whether they are sufficiently similar. This is application-owned logic, so we can test it by replacing `EmbeddingModel` with a test double.

### Logic under test

The example below uses the `embed(String)` API of `EmbeddingModel`. The `SimilarityGate` class holds the business threshold and computes cosine similarity. In a real application, this logic might reside in a dedicated service or equivalent domain component.

~~~java
import org.springframework.ai.embedding.EmbeddingModel;

public final class SimilarityGate {

    private final EmbeddingModel embeddingModel;
    private final double threshold;

    public SimilarityGate(EmbeddingModel embeddingModel, double threshold) {
        if (!Double.isFinite(threshold) || threshold < -1.0 || threshold > 1.0) {
            throw new IllegalArgumentException("threshold must be between -1 and 1");
        }
        this.embeddingModel = embeddingModel;
        this.threshold = threshold;
    }

    public boolean isMatch(String query, String candidate) {
        float[] queryVector = embeddingModel.embed(query);
        float[] candidateVector = embeddingModel.embed(candidate);
        return cosineSimilarity(queryVector, candidateVector) >= threshold;
    }

    static double cosineSimilarity(float[] left, float[] right) {
        if (left == null || right == null) {
            throw new IllegalArgumentException("vectors must not be null");
        }
        if (left.length == 0 || left.length != right.length) {
            throw new IllegalArgumentException("vectors must have the same non-zero dimension");
        }

        double dot = 0.0;
        double leftNormSquared = 0.0;
        double rightNormSquared = 0.0;

        for (int i = 0; i < left.length; i++) {
            if (!Float.isFinite(left[i]) || !Float.isFinite(right[i])) {
                throw new IllegalArgumentException("vector values must be finite");
            }

            dot += (double) left[i] * right[i];
            leftNormSquared += (double) left[i] * left[i];
            rightNormSquared += (double) right[i] * right[i];
        }

        // Example convention: zero vectors have similarity 0.
        if (leftNormSquared == 0.0 || rightNormSquared == 0.0) {
            return 0.0;
        }

        double denominator = Math.sqrt(leftNormSquared) * Math.sqrt(rightNormSquared);
        double similarity = dot / denominator;

        // Clamp rounding errors at both ends of the cosine range.
        return Math.max(-1.0, Math.min(1.0, similarity));
    }
}
~~~

In this example, a zero vector is defined by convention to have similarity 0. This is a business decision that needs agreement. Another system might choose to reject zero vectors with an exception or mark the record as invalid. What matters is that the behavior is explicitly defined and tested.

### Creating the EmbeddingModel test double

Use Mockito to create a replacement model. Each string is mapped to a predefined vector. `thenAnswer` returns a copy of the vector so the code under test cannot accidentally mutate fixture data reused in subsequent calls.

~~~java
import org.springframework.ai.embedding.EmbeddingModel;

import java.util.Map;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

final class FixedEmbeddingModels {

    private FixedEmbeddingModels() {
    }

    static EmbeddingModel from(Map<String, float[]> vectors) {
        EmbeddingModel model = mock(EmbeddingModel.class);

        vectors.forEach((text, vector) ->
            when(model.embed(text)).thenAnswer(invocation -> vector.clone())
        );

        return model;
    }
}
~~~

This is a stub implementing the `EmbeddingModel` interface. It only supports inputs declared in the map. If the code calls `embed` with an unconfigured string, Mockito returns the default value for the return type, typically `null` for arrays. The test will fail early when the logic uses that result. You can add a default answer that throws an exception if the team wants a clearer error message for missing fixture inputs.

### Writing the unit test

The test uses the chosen three-dimensional vectors. No requests are sent to any embedding provider.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.EmbeddingModel;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

class SimilarityGateTest {

    @Test
    void acceptsCandidateAboveThresholdAndRejectsOrthogonalCandidate() {
        EmbeddingModel model = FixedEmbeddingModels.from(Map.of(
            "query", new float[]{1.0f, 0.0f, 0.0f},
            "close document", new float[]{0.8f, 0.6f, 0.0f},
            "other document", new float[]{0.0f, 1.0f, 0.0f}
        ));

        SimilarityGate gate = new SimilarityGate(model, 0.75);

        assertTrue(gate.isMatch("query", "close document"));
        assertFalse(gate.isMatch("query", "other document"));

        verify(model, times(2)).embed("query");
        verify(model).embed("close document");
        verify(model).embed("other document");
    }

    @Test
    void returnsZeroWhenOneVectorIsZero() {
        double similarity = SimilarityGate.cosineSimilarity(
            new float[]{0.0f, 0.0f},
            new float[]{1.0f, 0.0f}
        );

        assertEquals(0.0, similarity, 1.0e-9);
    }

    @Test
    void rejectsVectorsWithDifferentDimensions() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SimilarityGate.cosineSimilarity(
                new float[]{1.0f, 0.0f},
                new float[]{1.0f, 0.0f, 0.0f}
            )
        );
    }

    @Test
    void rejectsNonFiniteVectorValues() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SimilarityGate.cosineSimilarity(
                new float[]{Float.NaN, 0.0f},
                new float[]{1.0f, 0.0f}
            )
        );
    }
}
~~~

The first test verifies both business branches with the same query. The second and third tests lock down boundary behavior: zero vectors and mismatched dimensions. The final test verifies that data containing `NaN` does not silently produce an unusable result.

If you only need to verify the threshold, you do not have to verify every Mockito invocation. Use `verify` when passing the exact input or call count is part of the contract you want to protect. Avoid verifying internal details that do not affect the behavior callers depend on.

## Extending Tests for Ranking and Thresholds

When an application ranks multiple results, fixtures should include vectors that yield a known similarity ordering. For example, with query `[1, 0, 0]`, vectors `[0.9, 0.4359, 0]` and `[0.6, 0.8, 0]` yield similarities of approximately 0.9 and 0.6. The test can verify that the first document is ranked ahead of the second.

Consider writing dedicated tests for these cases:

- Similarity just below the threshold.
- Similarity equal to the threshold.
- Similarity just above the threshold.
- Two vectors in the same direction with different magnitudes.
- Two orthogonal or opposite-direction vectors.
- Empty vectors, zero vectors, mismatched dimensions, or `NaN`/infinity values.
- Empty result lists and ties with equal scores.

Cosine similarity is independent of vector magnitude, so `[1, 0]` and `[5, 0]` have a cosine similarity of 1. If the business logic uses Euclidean distance, dot product, or a metric provided by `VectorStore`, build fixtures and assertions for that exact metric. Do not use cosine expectations to test a different algorithm.

For thresholds, test the exact comparison rule. `>= 0.75` differs from `> 0.75` at the boundary. Choose the rule per business requirements and reflect it in a clear test name.

## Using a Fake EmbeddingModel When Testing VectorStore

When the application calls `EmbeddingModel` directly, you can swap the model in unit tests as shown above. However, in many Spring AI architectures, the service only calls `VectorStore`; the `VectorStore` implementation itself is responsible for generating embeddings for added content or queries. In that case, tests must place the test double at the exact boundary used by `VectorStore`.

There are two testing directions:

1. **Test the service with a mocked `VectorStore`:** configure known similarity search results to test how the service processes results, metadata, filters, and business rules. This test does not verify how `VectorStore` stores or searches vectors.
2. **Test the real adapter/store with a fake `EmbeddingModel`:** instantiate the `VectorStore` implementation under test, pass the `EmbeddingModel` test double into the adapter configuration, and test `add`/`search` operations against a test backend. This verifies the integration flow from text to vector and retrieval.

If the backend is PGvector, adapter tests should use a test database with the corresponding extension and schema, such as a PostgreSQL Testcontainer configured for PGvector. The test double replaces only the embedding step; the database still performs storage and search. When the vector table is declared with fixed dimensions, vectors returned by the test double must match that dimension count exactly. A three-dimensional fixture will be rejected if the vector column requires more dimensions.

Some adapters or configurations may also read dimensionality metadata from `EmbeddingModel`. If so, the test double must provide a `dimensions()` value matching the fixture vectors and schema. Check the contract of the `VectorStore` implementation in your project's Spring AI version before configuring this part.

The test flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[Test case] --> B[EmbeddingModel test double]
    B --> C[Deterministic vector]
    C --> D[Application logic or VectorStore adapter]
    D --> E[Assertions on similarity, ranking, or retrieval results]
    F[Real embedding provider] -.-> G[Separate quality evaluation]
~~~

Do not use a unit test with a mocked `VectorStore` to conclude that PGvector stored vectors properly or sorted queries in the right order. Conversely, there is no need to spin up a database and a real provider for a simple threshold check.

## Organizing Fixtures for Maintainable Tests

As the test suite grows, group vectors into fixtures named after the scenario's intent, such as `queryVector`, `closeCandidateVector`, `orthogonalCandidateVector`, and `zeroVector`. Descriptive fixture names help readers understand the intent without recalculating every component.

You can create a small factory to build an `EmbeddingModel` test double per test. Keep the factory behavior simple:

- Map inputs explicitly to vectors.
- Return copies of arrays to avoid sharing mutable state.
- Fail with a clear error when an input is undeclared.
- Do not generate random data.
- Do not make network calls or read credentials.
- Do not silently return a default vector for arbitrary inputs.

Do not share a single mutable map across multiple parallel tests. If a fixture needs to be reused, create a fresh copy per test or use immutable data and never mutate vector arrays after setup. Java arrays remain mutable even if the reference variable is declared `final`.

If a test needs multiple distinct texts with identical vectors, declare each input explicitly anyway. This ensures the test reflects the exact strings the service must send to the model and lets Mockito catch cases where the application passes the wrong string.

## Common Mistakes

**Using vectors with mismatched dimensions.** Cosine algorithms require both vectors to have the same dimension. `VectorStore` may also require dimensions matching the index or storage column definition. Verify both constraints at the appropriate test layer.

**Testing only identical vectors.** If every fixture is `[1, 0, 0]`, tests only prove the case where similarity equals 1. Add orthogonal, opposite, near-threshold, and zero vectors.

**Confusing fake vectors with semantic quality.** A fixture assigning `"today's weather"` to `[1, 0, 0]` and `"rain forecast"` to `[0.8, 0.6, 0]` does not prove a real model considers these sentences similar. It only tests logic handling two vectors with that mathematical relationship.

**Accidentally calling the real model in tests.** Check dependency injection in the test context. If multiple `EmbeddingModel` beans exist, the test configuration must explicitly select the replacement bean, such as with `@Primary` in test configuration or explicit test config imports. Do not let tests depend on bean initialization order.

**Overusing `@SpringBootTest` for unit tests.** For pure logic like computing cosine similarity and applying thresholds, starting the full application context slows tests down and increases configuration overhead. Constructing the service directly with test doubles is sufficient. Only use `@SpringBootTest` when you need to verify wiring, configuration, or context integration behavior.

**Mocking `VectorStore` when the goal is to test persistence.** A mock can verify that the service calls `add` or `similaritySearch`, but cannot prove data is written and retrieved properly in the backend. Use the real adapter with a test backend for that goal.

**Failing to define conventions for anomalous data.** Zero vectors, dimension mismatches, `NaN`, and infinity need defined behavior. Otherwise, tests may overlook a data error and let it surface at retrieval time.

## Layered Testing Strategy

A balanced test suite should separate responsibilities clearly:

| Layer | Component Tested | EmbeddingModel | Backend |
|---|---|---|---|
| Algorithm unit test | Similarity, threshold, ranking | Stub/mock with fixed vectors | Not needed |
| Service unit test | Business rules, result handling | Test double if called directly by service | Mocked `VectorStore` if isolation needed |
| Adapter integration test | Vector creation, write, and query | Test double with matching dimensions | Real test backend |
| Model evaluation | Semantic quality, recall, real ranking | Real provider/model | Evaluation dataset and matching store |
| End-to-end test | Complete application flow | Controlled integration config | Full test infrastructure |

Test doubles fit best in layers requiring repeatability and controllability. When evaluating a real model, record the model name, version, configuration, dataset, and metrics so results across runs can be explained. You can run that suite less frequently than unit tests and manage credentials through test environment configuration.

## Workflow for Applying to a Project

When adding tests for an embedding flow in a Spring AI module, follow this sequence:

1. Identify whether the component calls `EmbeddingModel` directly or through `VectorStore`.
2. Identify the behavior to protect: text mapping, similarity calculation, threshold, ranking, metadata filtering, or persistence.
3. Place the test double at the right boundary; avoid replacing the components that the test needs to verify.
4. Create fixture vectors with dimensions matching the test layer and values that yield easy-to-compute outcomes.
5. Write assertions for success, failure, and boundary data.
6. Verify the test does not call a real provider and produces identical results across repeated runs.
7. Add separate integration tests or model evaluations if the goal includes backend behavior or semantic quality.

Once the tests run reliably, whenever the algorithm or threshold configuration changes, fixture vectors help pinpoint exactly which behavior changed. If a test fails, you can compare inputs, vectors, and metrics before investigating external components.

## Conclusion

A fake `EmbeddingModel` with deterministic vectors makes testing embedding logic fast, repeatable, and easy to diagnose. Use small vectors with clear mathematical relationships to verify similarity, thresholds, ranking, and edge-case data. When moving on to test `VectorStore`, preserve exact dimensionality and use a real test backend when verifying persistence. Finally, evaluate the semantic quality of the embedding model with a dedicated test suite under controlled models and data.
