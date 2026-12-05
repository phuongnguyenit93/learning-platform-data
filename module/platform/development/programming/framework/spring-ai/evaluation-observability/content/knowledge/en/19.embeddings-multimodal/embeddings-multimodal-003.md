# Distinguishing an Embedding Batch from Individual Documents Inside

## 1. The Problem: A Batch Succeeds, Yet Documents Can Still Receive Wrong Vectors

In a RAG application, consider three source chunks:

| Input Position | Chunk ID | Content |
| ---: | --- | --- |
| 0 | `policy-premium-01` | Premium accounts can request a refund within 7 days. |
| 1 | `policy-standard-02` | Standard accounts are not eligible for refunds. |
| 2 | `shipping-status-03` | Status SHIPPED does not confirm delivery. |

A single `EmbeddingModel` call accepts all three strings and returns three vectors. If the application pairs the vector at position 1 with `policy-premium-01`, **the batch still returns the expected count**, yet the index will hold a corrupted link between text and numerical representation. Subsequent queries may inject the wrong source into the prompt, degrading relevance and causing fact checking to flag answers as unsupported.

Therefore, you must observe **two distinct telemetry levels**:

- **Batch/model call:** input count, total duration, provider-reported token usage, call count, retries, and call errors.
- **Individual document/chunk inside:** ID, text actually embedded, position within the batch, corresponding vector, dimensions, model version, source metadata, and vector store persistence status.

This lesson belongs to the **Embeddings and Multimodal** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module targets evaluating Spring AI quality via datasets, relevance, fact checking, and RAG/tool-calling flows; while tracking metrics, traces, cost, and latency to pinpoint quality regressions across prompt, model, and pipeline versions.

**Guiding principle:** a batch is not a document; a single vector result is not the whole batch; completing a model call does not guarantee all vectors were successfully persisted.

## 2. Four Concepts to Keep Separate

| Concept | Example | Meaning |
| --- | --- | --- |
| **Source document** | 20-page PDF file `refund-policy-v3.pdf` | Source of record for auditing and citations |
| **Chunk/Document to embed** | `refund-policy-v3#chunk-07` | The unit of text turned into a vector |
| **Logical batch** | Group of 100 chunks in an ingestion job | Business unit scheduled by the application |
| **Physical model sub-batch** | 10–25 inputs in a single provider request | An actual embedding call measured for latency and usage |

One source document may be split into multiple chunks; one batch may contain chunks from multiple sources. If a policy file is split into 12 chunks and the provider accepts at most four chunks per call due to token budgets, the execution yields **3 model calls and 12 embedding vectors**, not 3 vectors.

```text
Source PDF A -> chunks A0, A1, A2, A3, A4
Source PDF B -> chunks B0, B1, B2

Logical batch: 8 chunks
  Model sub-batch #1: A0, A1, A2
  Model sub-batch #2: A3, A4, B0
  Model sub-batch #3: B1, B2

Expected: 8 distinct vectors, preserving exact chunk IDs.
```

Each unit uses its own identifier:

- `jobId`: ingestion/re-indexing run;
- `sourceId`: original document and version;
- `chunkId` or `Document.getId()`: unit stored with a vector;
- `batchId`: logical business group;
- `subBatchId` / `requestId`: provider call;
- `ordinal`: input position within that specific sub-batch;
- `modelProfile`: model, version, dimensions, preprocessing, and modality.

These identifiers are **application-layer conventions**; Spring AI does not automatically generate all of them.

## 3. Processing Map and Observation Points

```mermaid
flowchart TD
    A["Source document + version"] --> C["Parser / chunking"]
    C --> D["Document chunks with stable IDs"]
    D --> B["BatchingStrategy: split into sub-batches"]
    B --> M1["Embedding model call 1"]
    B --> M2["Embedding model call 2"]
    M1 --> R["Embedding results: output + index"]
    M2 --> R
    R --> V["Validate count, order, dimension, finite values"]
    V --> P["Pair vector with exact chunk ID"]
    P --> S["VectorStore add/upsert"]
    S --> F["Confirm persisted records"]
    M1 --> O["Model call: duration / token usage"]
    M2 --> O
    F --> T["Storage: persisted / failed items"]
```

You need three separate measurements:

**Embedding operation** — how long a model request took, how many tokens the provider reported, and whether it succeeded.

**Item mapping** — which ID corresponds to each input, whether vectors are complete and properly aligned, and whether vector dimensions match.

**Persistence** — which IDs were successfully written to the vector store, which errors remain unresolved, and whether retries could introduce duplicates.

When a job submits 100 inputs, gets 100 vectors back, but only persists 97 IDs, you can only report **100 vectors generated** and **97 entries confirmed persisted**, not 100% job completion.

## 4. EmbeddingModel: Single Input vs. Input List

Spring AI 2.1.x exposes these API methods:

| Method | Input | Output |
| --- | --- | --- |
| `embed(String)` | A single string | A single `float[]` |
| `embed(Document)` | A single `Document` | A single `float[]` |
| `embed(List<String>)` | A batch of texts | `List<float[]>` |
| `embedForResponse(List<String>)` | A batch of texts | `EmbeddingResponse` with multiple results |
| `embed(List<Document>, EmbeddingOptions, BatchingStrategy)` | Multiple documents with batching strategy | `List<float[]>` expected in document order |
| `call(EmbeddingRequest)` | Model request with inputs and options | `EmbeddingResponse` |

Example:

```java
import java.util.List;
import org.springframework.ai.embedding.EmbeddingModel;

List<String> inputs = List.of(
    "Premium requires a refund request within 7 days.",
    "Standard accounts are not eligible for refunds.",
    "SHIPPED does not mean DELIVERED.");

List<float[]> vectors = embeddingModel.embed(inputs);
if (vectors.size() != inputs.size()) {
    throw new IllegalStateException("Mismatched output count");
}

// vectors.get(0) is the vector for input 0,
// not an aggregate vector for the entire batch.
```

The input list may contain diverse texts, but **text embedding APIs do not automatically embed images/video**. For images or video, use a model/adapter supporting that modality, or convert them into text (OCR, captioning, transcription) before calling text embeddings.

### Is the Embedded Text Always Identical to Document.getText()?

`EmbeddingModel.getEmbeddingContent(Document)` returns `Document.getText()` by default, though implementations supporting `MetadataMode` may include portions of metadata in the embedded content. Consequently, reproducing a vector requires knowing **the exact text sent to the provider**, the metadata formatting rules, and the preprocessing/chunking version.

Never assume `Document` metadata is always included in the embedding input, and never insert user questions into metadata as source evidence.

## 5. A Logical Batch May Split into Multiple Model Calls

Spring AI defines `BatchingStrategy`:

```java
public interface BatchingStrategy {
    List<List<Document>> batch(List<Document> documents);
}
```

`TokenCountBatchingStrategy` estimates token counts and splits the list into sub-batches fitting within configured limits. An oversized single input can throw an exception if it exceeds the threshold. Batching prevents request overload and uses the API more efficiently.

Example:

```text
Ingest job: 240 chunks
Application logical batches: 4 batches x 60 chunks
After TokenCountBatchingStrategy: 15 physical sub-batches
Actual execution: 15 provider calls (assuming no retries)
Expected output vectors: 240
```

Two key parts of the contract:

1. `BatchingStrategy.batch(...)` must **preserve document order** so outputs align with inputs.
2. `EmbeddingModel.embed(List<Document>, options, strategy)` expects the returned vector list to match the **same order** as the input `Document` list.

One `gen_ai.client.operation` count usually represents **one model call**, not one document. If a job splits into 15 physical calls, an operation count of 15 does not mean only 15 chunks were processed.

## 6. EmbeddingResponse Contains Shared and Per-Item Parts

Conceptual structure:

```text
EmbeddingResponse
  +-- metadata: EmbeddingResponseMetadata
  |     +-- model: model name in response, if present
  |     +-- usage: token counts for the model response, if present
  |
  +-- results: List<Embedding>
        +-- item 0: getOutput() = float[], getIndex()
        +-- item 1: getOutput() = float[], getIndex()
        +-- item 2: getOutput() = float[], getIndex()
```

| Property | Scope | Notes |
| --- | --- | --- |
| `EmbeddingResponse.getMetadata()` | Entire model response | Not automatically per-document metadata |
| `EmbeddingResponseMetadata.getUsage()` | Model/provider call level | Usually **batch-wide** token count, not per-item |
| `EmbeddingResponse.getResults()` | Multiple vector results | Result count must match input count |
| `Embedding.getOutput()` | Single result | `float[]` vector for that input |
| `Embedding.getIndex()` | Single result | Position in list if provided, **not document ID** |
| `Embedding.getMetadata()` | Single result | Does not default to containing `sourceId` or `chunkId` |
| `Document.getId()` | Single document | ID assigned by source/application |
| `Document.getMetadata()` | Single document | Holds source, version, chunk, or application-defined fields |

**Index is not document ID.** Two separate batches can both contain an item at index 0. To trace a vector back accurately, resolve `subBatchId + index → chunkId`.

Some providers/adapters may omit `Embedding.getIndex()`. Never assume this field is always populated; test the provider's output-ordering contract.

## 7. Java: Embedding Documents and Pairing Results by Order

This example uses the overload accepting `List<Document>` and a `BatchingStrategy`, since Spring AI 2.1.x specifies that results are returned in document order.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.EmbeddingModel;

record ChunkEmbedding(
        String chunkId,
        int ordinal,
        float[] vector) {
}

public final class DocumentBatchEmbedder {

    private final EmbeddingModel model;
    private final BatchingStrategy batchingStrategy;

    public DocumentBatchEmbedder(
            EmbeddingModel model,
            BatchingStrategy batchingStrategy) {
        this.model = model;
        this.batchingStrategy = batchingStrategy;
    }

    public List<ChunkEmbedding> embedDocuments(
            List<Document> documents, int expectedDimensions) {

        if (documents == null || documents.isEmpty()) {
            return List.of();
        }

        List<float[]> vectors =
                model.embed(documents, null, batchingStrategy);

        if (vectors.size() != documents.size()) {
            throw new IllegalStateException(
                    "Output count does not match document count");
        }

        List<ChunkEmbedding> result = new ArrayList<>();
        for (int i = 0; i < documents.size(); i++) {
            float[] vector = vectors.get(i);
            if (vector == null ||
                    vector.length != expectedDimensions) {
                throw new IllegalStateException(
                        "Dimension mismatch at item " + i);
            }
            for (float value : vector) {
                if (!Float.isFinite(value)) {
                    throw new IllegalStateException(
                            "Vector contains NaN/Infinity at item " + i);
                }
            }
            result.add(new ChunkEmbedding(
                    documents.get(i).getId(), i, vector));
        }

        return List.copyOf(result);
    }
}
```

Verified invariants: vector count, dimensions, finite values, and re-associating IDs by position. Shape checks **cannot prove the vector accurately captures the text's semantics**; integration and retrieval tests on labeled data are still required.

Use stable chunk IDs when writing to the vector store. `ordinal` is only meaningful within the current batch; if re-batched or retried, ordinals can shift.

## 8. Java: Aligning Embedding Results by Index

When calling `embedForResponse(List<String>)` and receiving an `EmbeddingResponse`, some providers return an index per result. You can use that index to validate and restore exact order.

Safe rules:

- If **all** results carry indices within the valid range, align by index.
- If **no** result carries an index, rely on returned list order **only when the adapter has been verified to preserve input order**.
- If some results have indices while others do not, or indices duplicate, treat the data as inconsistent.
- Always verify result count before pairing with document IDs.

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ai.embedding.Embedding;

public final class BatchResultMapper {

    private BatchResultMapper() {
    }

    public static List<Embedding> align(
            List<Embedding> results, int expectedCount) {

        if (results == null || results.size() != expectedCount) {
            throw new IllegalStateException(
                    "Result count does not match input count");
        }

        boolean allIndexed = results.stream().allMatch(
                x -> x != null && x.getIndex() != null);
        boolean noneIndexed = results.stream().allMatch(
                x -> x != null && x.getIndex() == null);

        if (noneIndexed) {
            // Only trust ordering after verifying the provider contract.
            return List.copyOf(results);
        }
        if (!allIndexed) {
            throw new IllegalStateException(
                    "Response mixes indexed and non-indexed results");
        }

        Embedding[] ordered = new Embedding[expectedCount];
        for (Embedding item : results) {
            int i = item.getIndex();
            if (i < 0 || i >= expectedCount || ordered[i] != null) {
                throw new IllegalStateException(
                        "Duplicate or out-of-range index: " + i);
            }
            ordered[i] = item;
        }

        if (Arrays.stream(ordered).anyMatch(x -> x == null)) {
            throw new IllegalStateException("Missing index");
        }
        return List.copyOf(Arrays.asList(ordered));
    }
}
```

How to invoke:

```java
import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingResponse;

List<String> inputs = List.of(
    "Premium accounts qualify for a refund within 7 days.",
    "Standard accounts are not eligible for refunds.");

EmbeddingResponse response =
        embeddingModel.embedForResponse(inputs);

List<Embedding> aligned =
        BatchResultMapper.align(response.getResults(), inputs.size());

for (int i = 0; i < aligned.size(); i++) {
    float[] vector = aligned.get(i).getOutput();
    // Map to the chunkId corresponding to inputs.get(i).
}
```

If a provider uses a different indexing convention, follow the provider/adapter documentation; never assume an index means the exact same thing across every service.

## 9. JUnit Tests for Mapping Errors Before Calling a Provider

Unit tests for the mapper run without network access, cost, or API keys:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.embedding.Embedding;

class BatchResultMapperTest {

    @Test
    void alignsOutOfOrderResults() {
        Embedding second = new Embedding(
                new float[]{0.3f, 0.4f}, 1);
        Embedding first = new Embedding(
                new float[]{0.1f, 0.2f}, 0);

        List<Embedding> mapped = BatchResultMapper.align(
                List.of(second, first), 2);

        assertSame(first, mapped.get(0));
        assertSame(second, mapped.get(1));
    }

    @Test
    void rejectsDuplicateIndexes() {
        Embedding a = new Embedding(new float[]{0.1f}, 0);
        Embedding b = new Embedding(new float[]{0.2f}, 0);

        assertThrows(IllegalStateException.class,
                () -> BatchResultMapper.align(List.of(a, b), 2));
    }

    @Test
    void rejectsMissingOutputs() {
        Embedding a = new Embedding(new float[]{0.1f}, 0);

        assertThrows(IllegalStateException.class,
                () -> BatchResultMapper.align(List.of(a), 2));
    }

    @Test
    void rejectsMixedIndexAvailability() {
        Embedding a = new Embedding(new float[]{0.1f}, 0);
        Embedding b = new Embedding(new float[]{0.2f}, null);

        assertThrows(IllegalStateException.class,
                () -> BatchResultMapper.align(List.of(a, b), 2));
    }
}
```

This suite only tests the alignment algorithm. For providers returning `getIndex() == null`, add an **integration test** with clearly distinct strings, embed across varying batch sizes, and verify ordering end-to-end through the vector store.

## 10. Usage and Latency Belong to the Model Call, Not Automatically to Each Document

Spring AI integrates Micrometer Observation for certain `EmbeddingModel` implementations. Documentation lists these names:

| Signal | Meaning |
| --- | --- |
| `gen_ai.client.operation` | Latency and count of embedding model calls |
| `gen_ai.client.token.usage` | Tokens reported by the provider for the model call |
| `gen_ai.request.model` / `gen_ai.response.model` | Call-level model identifiers |
| `gen_ai.request.embedding.dimensions` | Dimension attribute on traces when available |
| `EmbeddingResponseMetadata.getUsage()` | Response-level usage, not automatically split per result |

A model call with 20 inputs returning 20 vectors still produces **one duration observation** and one aggregate usage figure. If `BatchingStrategy` splits into three sub-batches, the total call count becomes three.

PromQL example counting embedding **model call** rate by model:

```promql
sum by (gen_ai_request_model) (
  rate(gen_ai_client_operation_seconds_count{
    gen_ai_operation_name="embedding"
  }[5m])
)
```

This expression **does not** tell you how many documents were embedded per second. To measure item throughput, create a dedicated counter at the application boundary.

### Batch Token Usage Is Not Per-Item Tokens

If a provider reports 900 input tokens for three documents, you cannot blindly divide evenly into 300 tokens/document and label it an official measurement.

An **estimated** allocation method when per-document cost attribution is needed uses a matching tokenizer to estimate each item's tokens:

```text
estimatedItemTokens_i =
    reportedBatchTokens
    × estimatedTokens_i / sum(estimatedTokens_j)
```

With item estimates of 100, 300, and 500 against a 900-token batch total, the estimated shares are 100, 300, and 500. However, tokenizer differences, metadata formatting, and framing overhead can cause this allocation to diverge from provider billing. Name it `estimatedItemTokens`, never `providerReportedItemTokens`.

If the provider **omits usage**, the result is **no data**—not proof of 0 tokens or zero cost. If a provider reports both `input` and `total`, do not sum them as separate charges.

### Do Not Simply Divide Latency into Measured Per-Item Latency

A 20-item batch taking 400 ms does not mean each item took 20 ms to process. That is merely an **amortized time cost** per item in a batch, not the standalone duration of each item.

To compare performance, record `batchSize`, total tokens, concurrency, model call p50/p95, retry counts, and throughput in items/s. Also do not add an outer application timer to the model call timer when the two scopes overlap.

## 11. Audit Records: Job, Sub-Batch, Item

An observability schema with three independent records:

**Ingest job:**

```json
{
  "jobId": "ingest-20261127-03",
  "sourceFiles": 3,
  "plannedChunks": 120,
  "embeddingProfile": "emb-v3",
  "state": "RUNNING"
}
```

**Provider call / sub-batch:**

```json
{
  "jobId": "ingest-20261127-03",
  "batchId": "batch-02",
  "subBatchId": "provider-call-07",
  "attempt": 1,
  "inputItems": 20,
  "outputItems": 20,
  "reportedInputTokens": 2400,
  "durationMs": 410,
  "executionStatus": "SUCCESS"
}
```

**Individual document/chunk inside the sub-batch:**

```json
{
  "jobId": "ingest-20261127-03",
  "subBatchId": "provider-call-07",
  "ordinal": 5,
  "sourceId": "refund-policy-v3",
  "chunkId": "refund-policy-v3#05",
  "vectorDimensions": 1024,
  "embeddingStatus": "READY",
  "storageStatus": "PENDING"
}
```

These fields and values are an **application-proposed schema**, not telemetry automatically emitted by Spring AI. `ordinal` is only meaningful **within its corresponding `subBatchId`**. Never put `chunkId` or `jobId` into Prometheus metric labels; high-cardinality IDs belong in access-controlled logs and traces.

## 12. A Dedicated Metric Set for Document Throughput

| Suggested Metric (Custom) | Unit | Usage |
| --- | --- | --- |
| `app.embedding.batch.calls` | Calls | Call count at the application boundary |
| `app.embedding.batch.failed` | Calls | Calls failing to produce valid results |
| `app.embedding.items.submitted` | Items | Items sent for embedding per **attempt** |
| `app.embedding.items.validated` | Items | Vectors passing count/index/shape checks |
| `app.embedding.items.persisted` | Items | Entries confirmed persisted in the store |
| `app.embedding.items.retry` | Items | Reprocessing attempts |
| `app.embedding.batch.size` | Items/call | Batch-size distribution |
| `app.embedding.mapping.errors` | Events | Index mismatches, duplicate IDs, missing outputs |
| `app.embedding.dimension.errors` | Events | Wrong dimensions, NaN, Infinity |

Do not treat `submitted` per attempt as unique chunk count. With retries, submitted counts can exceed `uniqueChunks`. Item states should also be separated:

```text
PLANNED -> SUBMITTED -> EMBEDDED -> VALIDATED -> PERSISTED
                         |             |
                         +-- ERROR ----+
                                       |
                                  RETRY / REVIEW
```

Do not mark `PERSISTED` the moment the model returns vectors. Vector store persistence and confirmation still remain. Likewise, output count matching input count is **insufficient** to mark `VALIDATED` without verifying mapping and dimensions.

## 13. Java: Recording Submitted and Validated at Item Granularity

The following Micrometer example illustrates only the **embedding boundary** and does not persist vectors:

```java
import java.util.List;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingResponse;

public final class ObservedBatchEmbedding {

    private final EmbeddingModel model;
    private final Counter submitted;
    private final Counter validated;
    private final Counter batchFailed;
    private final DistributionSummary batchSizes;

    public ObservedBatchEmbedding(
            EmbeddingModel model, MeterRegistry meters) {
        this.model = model;
        this.submitted = meters.counter(
                "app.embedding.items.submitted", "stage", "indexing");
        this.validated = meters.counter(
                "app.embedding.items.validated", "stage", "indexing");
        this.batchFailed = meters.counter(
                "app.embedding.batch.failed", "stage", "indexing");
        this.batchSizes = DistributionSummary
                .builder("app.embedding.batch.size")
                .tag("stage", "indexing")
                .register(meters);
    }

    public EmbeddingResponse embed(List<String> texts) {
        if (texts == null || texts.isEmpty()) {
            throw new IllegalArgumentException("Empty batch");
        }

        submitted.increment(texts.size());
        batchSizes.record(texts.size());

        try {
            EmbeddingResponse response =
                    model.embedForResponse(texts);

            var results = BatchResultMapper.align(
                    response.getResults(), texts.size());

            for (var item : results) {
                float[] vector = item.getOutput();
                if (vector == null || vector.length == 0) {
                    throw new IllegalStateException("Empty vector");
                }
                for (float value : vector) {
                    if (!Float.isFinite(value)) {
                        throw new IllegalStateException(
                                "Vector contains NaN/Infinity");
                    }
                }
            }

            // Provider ordering contract when index is null
            // and vector/index dimensions require additional checks in production.
            validated.increment(results.size());
            return response;
        }
        catch (RuntimeException ex) {
            batchFailed.increment();
            throw ex;
        }
    }
}
```

These are application-defined metrics. Define clearly what `validated` means: the example verifies count/index and finiteness, yet **does not yet confirm profile compatibility with the storage index**. Recording `persisted` must happen after the store write and verification step.

The `stage=indexing` tag has low cardinality. Never put text, user IDs, chunk IDs, or trace IDs into metric tags.

## 14. Distinguishing Model Call Success from VectorStore Write Success

Spring AI offers two write paths:

```java
// VectorStore generates embeddings via the configured model.
vectorStore.add(documents);

// For stores supporting the Spring AI 2.1.x API,
// the application can supply pre-computed vectors.
vectorStore.upsert(List.of(
    new EmbeddedDocument(document, validatedVector)));
```

`VectorStore.upsert(List<EmbeddedDocument>)` has ID-based replacement semantics on supporting implementations; some stores do not support it yet and the default method may throw `UnsupportedOperationException`.

The `upsert` Javadoc also warns that **a failure on one entry may occur after the backend has already persisted part of the batch**. Therefore:

- Do not assume an `upsert` exception means **zero entries were saved**.
- Do not mark all items `PERSISTED` until the operation succeeds or backend state is reconciled.
- Use stable IDs for safe retries when the store supports idempotent upsert semantics.
- When partial write state is uncertain, record `PERSISTENCE_UNKNOWN` and reconcile by ID.
- For `add(List<Document>)`, duplicate-ID handling depends on the implementation; never assume retries cleanly overwrite records.

`EmbeddedDocument` checks that vectors are non-empty and finite, and some stores check width. Yet those checks cannot prove a vector **was paired with the right document** or shares the **same embedding space** as query vectors.

## 15. Two Failure Classes: Shape Errors and Mapping Errors

**Shape errors**: vectors have 768 dimensions while the index expects 1,024; vectors contain `NaN`/Infinity; output count differs from input count. These can be caught via direct validation.

**Mapping errors**: input IDs `[A,B,C]` correspond to `[vA,vB,vC]`, yet the application stores `[vA,vC,vB]`. **No dimension mismatch or missing-output error occurs**, yet search results break.

```text
input IDs       = [A,  B,  C]
returned vector = [vA, vC, vB]
count check     = PASS
dimension check = PASS
ID-vector map   = FAIL
```

Consequently, tests must cover: document ID uniqueness; counts; indices; ordering; dimensions; model profiles; exact input text submitted; and persistence status per ID.

You cannot prove accurate mapping by calling `float[].length` once. For providers without indices, embed a fixture with sharply distinct texts across different batch sizes and verify retrieval.

## 16. How RAG and Fact Checking Are Impacted

When a document gets paired with the wrong vector:

1. The retriever computes distances between the query vector and vectors bound to the wrong IDs.
2. Top-K returns off-topic documents.
3. `ChatModel` receives irrelevant context or misses crucial conditions.
4. `RelevancyEvaluator` may score retrieved sources as unrelated to the question.
5. `FactCheckingEvaluator` may flag claims as unsupported by context.
6. A dashboard showing only fact-checking scores may blame the generation prompt, whereas the root bug began at **batch mapping during indexing**.

```mermaid
sequenceDiagram
    participant Ingest as Ingestion job
    participant Emb as EmbeddingModel
    participant DB as Vector store
    participant RAG as Retriever + ChatModel
    participant Eval as Evaluators
    Ingest->>Emb: N chunks in sub-batches
    Emb-->>Ingest: N embeddings + indices
    Ingest->>Ingest: Pair ID, check mapping, dimension
    Ingest->>DB: Upsert ID + exact vector
    RAG->>DB: Query vector
    DB-->>RAG: Top-K docs
    RAG->>Eval: Answer + actual context
    Eval-->>RAG: Relevance / support verdict
```

For investigation, retain `indexProfile`, `ingestJobId`, `sourceId`, `chunkId`, and `batchId`. Replaying a golden query set before and after changing batching strategies helps separate vector-mapping bugs from actual model-quality shifts.

## 17. Multimodal Inputs: One Item Is Not Always One File

For images, video, audio, or scanned PDFs, a "document" may undergo multiple transformations prior to embedding:

| Source | Embeddable Item Unit | Important Metadata |
| --- | --- | --- |
| Scanned PDF | OCR text by page/paragraph | Source ID, page, OCR version |
| Product image | Caption text or direct image vector | Image ID, modality, preprocessing |
| Video | Frame, clip, caption, or transcript segment | Video ID, timestamp, frame range |
| Audio | Transcript segment or audio vector | Audio ID, start/end, ASR version |
| Web document | Text segments by heading | URL/source version, section/chunk ID |

For example, a PDF with 5 pages and 12 images **does not necessarily yield 17 vectors**. Item count depends on chunking, extraction, and the chosen model. For multimodal models embedding images directly, inspect the corresponding API/provider; text `EmbeddingModel` does not automatically accept images.

To search images via text queries, you need a model or setup **designed to compare vectors from both modalities in the same space**. Matching dimensions across distinct embedding spaces will still produce meaningless matches.

## 18. Right-Sized Regression Test Suite

Proposed fixture:

| Chunk | Content | Query That Should Match |
| --- | --- | --- |
| `refund-01` | Premium accounts can request a refund within 7 days. | "Premium refund" |
| `shipping-02` | SHIPPED means dispatched, not confirmed delivered. | "SHIPPED status" |
| `support-03` | Support hotline operates from 08:00 to 18:00. | "Hotline hours" |

Test steps:

1. Ingest the fixture into an isolated collection without touching production.
2. Embed with batch size 1 and then batch size 3, keeping the same model profile and data.
3. Validate counts, indices, IDs, dimensions, and finite vector values.
4. Reconcile persisted mappings in storage by chunk ID.
5. Query each topic and assert expected IDs appear in top-K.
6. Intentionally swap output indices or scramble mappings in a controlled test to confirm the suite catches it.
7. Simulate a sub-batch failure and retry with stable IDs.
8. Compare throughput, operation counts, provider-reported tokens (if any), and unique entries persisted.
9. Run `RelevancyEvaluator`/`FactCheckingEvaluator` inside the RAG flow using the actual retrieved context rather than re-fetching sources post-generation.
10. Record chunking, embedding model, index, query model, and evaluator versions to compare across releases.

If a retrieval test fails, rule out mapping errors and model/index incompatibilities first before blaming embedding model quality. A bad retrieval result does not automatically prove inverted mapping; the model may genuinely struggle semantically on the dataset.

## 19. Troubleshooting Playbook and Checklist

| Symptom | Hypothesis | First Check |
| --- | --- | --- |
| 20 calls, 400 chunks | Confusing operations with items | Compare sub-batch counts vs. unique chunks |
| All 30 outputs returned, wrong citations | Mismatched ID, profile, or ordering | Verify index → chunk ID mapping |
| 900 tokens for 3 items | Attributing batch-wide usage to each item | Inspect response-level usage |
| Embedding API succeeded, index missing 2 vectors | Persistence failure or retry issue | Reconcile IDs against store |
| Item count doubled after retry | Counting attempts as unique items | Separate attempts from unique items |
| `getIndex()` is null | Provider does not supply indices | Verify ordering contract |
| Batch size changed, retrieval degraded | Mapping/ordering bug or model drift | Replay fixture, inspect profiles |
| One source yields 40 vectors | File split into 40 chunks | Trace source→chunk lineage |
| Model changed, dimension unchanged | Silent embedding-space mismatch | Re-index/compare model profiles |
| Latency/call rises with larger batches | More tokens/inputs, provider load | Track items/call, tokens, p95 |

Pre-release checklist:

- [ ] Distinguish source files, chunks, logical batches, and physical sub-batches.
- [ ] Maintain stable IDs per chunk and an explicit model profile.
- [ ] Validate response count, index/order, dimensions, and finite values.
- [ ] Never use `ordinal` as a global ID.
- [ ] Never assign batch-wide tokens or latency as per-document measurements.
- [ ] Never equate "embedded" with "persisted."
- [ ] Establish reconciliation rules for retries and partial failures.
- [ ] Never use user IDs, document IDs, or text as metric labels.
- [ ] Maintain a golden dataset to verify retrieval and RAG after changes.
- [ ] Connect tracing across ingest job → batch → chunk → index → query.

## 20. Practice Exercises

1. A job processes 4 source files, split into 60 chunks and 5 physical model calls. Specify the expected counts of files, chunks, model calls, and vectors.
2. A batch sends 8 inputs but receives only 7 results. Propose technical statuses, a retry mechanism, and fields to log.
3. Input IDs are `[A,B,C]` and response indices are `[2,0,1]`. Construct the correct mapping when index represents input position.
4. A provider returns `getIndex() == null` for all items. When is relying on output order valid? What integration test is required?
5. A provider reports 1,200 total tokens for four items. Why must you not write "300 actual tokens/item"?
6. A model call returns 20 vectors, and `upsert` throws an exception. Why can't you assume none of the 20 IDs were saved?
7. Write unit tests for `BatchResultMapper` covering out-of-range indices and duplicate indices.
8. A batch takes 400 ms for 20 items. Does each document take 20 ms? Explain.
9. Design a record containing `jobId`, `subBatchId`, `ordinal`, `chunkId`, `embeddingStatus`, and `storageStatus`.
10. After a batching change, `FactCheckingEvaluator` fails more answers. Describe a trace path to distinguish mapping bugs from generation bugs.
11. A 10-page PDF with 3 OCR'd images is ingested. Why might the vector count differ from 13? What is the item unit in that pipeline?
12. Write PromQL for embedding model call rate, then name the additional metric needed to compute document throughput.
13. You need to allocate a 0.008 USD batch cost across chunks. Which method would you use and what caveats must be stated?
14. Explain why two models both outputting 1,024 dimensions can still break retrieval if one embeds documents and the other embeds queries.

## References

- [Spring AI – Embeddings Model API 2.1.x](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/models/embeddings.html): `EmbeddingModel`, `EmbeddingResponse`, and batch methods.
- [Spring AI Javadoc – EmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/EmbeddingModel.html): `embed(List<Document>, options, strategy)` signature and output ordering.
- [Spring AI Javadoc – Embedding](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/Embedding.html): `getOutput()`, `getIndex()`, and per-result metadata.
- [Spring AI Javadoc – BatchingStrategy](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/embedding/BatchingStrategy.html): batch splitting and order-preservation requirements.
- [Spring AI – Batching and Schema Initialization](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/batching.html): `TokenCountBatchingStrategy` and token limits.
- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): embedding model observations, token usage, and tracing.
- [Spring AI Javadoc – VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): `add`, `upsert`, retries, and partial write semantics.
- [Spring AI Javadoc – EmbeddedDocument](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/EmbeddedDocument.html): self-supplied document–vector pairs.

> **Version and Testing Note:** This lesson is based on Spring AI 2.1.x. Batching, metadata, index, and upsert features depend on the provider and implementation; verify against Javadoc and test with your project's configuration. All custom metric names, IDs, costs, and illustrative results are educational examples, not results from Gradle runs or live benchmarks.
