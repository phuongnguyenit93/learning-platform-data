# Recording Model Identifiers, Versions, and Configuration for Reproducibility

A semantic search system can return different results after a few weeks even when the application's source code has not changed. The cause might be a provider updating the underlying model behind a model name, operations changing embedding dimensions, the pipeline chunking documents differently than before, or queries using a different configuration. If you store vectors without recording how they were generated, the development team cannot easily explain why results shifted or rebuild the index reliably.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, manage provider identifiers, model IDs, versions, and embedding configuration as operational data. The goal is to know which data source, model, and pipeline generated each vector, while retaining enough metadata to reproduce or re-evaluate results. Spring AI provides the `EmbeddingModel` and `VectorStore` abstractions; the application remains responsible for organizing provenance and versioning aligned with its requirements.

## 1. Why Record Model Identifiers?

The model name passed by an application to an API does not always identify an immutable deployment. A provider may maintain a stable alias while updating the underlying model behind that alias. Some providers expose pinned snapshots or revisions; others only publish a model name without guaranteeing unchanging weights over time.

Therefore, storing only `model = ...` is insufficient. When investigating a shift in retrieval quality, you need to answer questions such as:

- Which provider, endpoint, or region did the application call?
- Which model ID, deployment, or snapshot did the request target?
- Did the provider expose a model revision, API version, or response model identifier?
- How many dimensions does the vector have, and how was it normalized?
- How was the input text normalized, chunked, and augmented with instructions?
- Which retrieval parameters were active when evaluating results?

This information makes it possible to compare two runs, restore an earlier configuration if still supported by the provider, and determine whether differences stem from the model, data, preprocessing, or query.

## 2. Distinguishing Model ID, Model Version, and API Version

Identifier fields serve distinct purposes and should not be collapsed into a single string.

| Field | Meaning | Example |
|---|---|---|
| Provider | Vendor or platform serving embeddings | `openai`, `azure-openai`, `local-onnx` |
| Endpoint/region | Connection endpoint or deployment region | Organization endpoint, service region |
| Model ID | Model name requested by the call | `text-embedding-3-small` |
| Deployment ID | Organization-defined deployment name when required by provider | `knowledge-embedding-prod` |
| Model revision/snapshot | Specific model build if published and selectable by provider | Revision or snapshot identifier |
| Provider API version | Protocol/API version invoked by the client | API version required by the provider |
| SDK/integration version | Client library and Spring AI integration version | Spring AI starter and corresponding SDK version |

`Model ID` states which model the application requested; `model revision` pinpoints the specific model build when provided by the vendor; `API version` defines the communication contract. Upgrading the SDK or Spring AI integration does not imply the provider changed the model. Conversely, a provider can swap the model behind an alias without the application upgrading its SDK.

If a provider does not publish an immutable revision, record that explicitly in the manifest—such as `revision-tracking: provider-managed`. Never invent a fake revision from a deployment date and treat it as the provider's weight version. You may record deployment timestamps as operational milestones, while keeping them distinct from vendor-confirmed model versions.

## 3. Recording Embedding Generation Configuration

The model is only one part of the pipeline. Two calls to the same model can still yield different vectors if options, input text, or preprocessing steps differ. An embedding profile should record at least the following groups of details:

1. **Provider and model:** provider, endpoint/region as needed, model ID, deployment, and revision if available.
2. **Request parameters:** dimensions, encoding format, task type, input instructions, or provider-specific options actually supported.
3. **Text preprocessing:** Unicode normalization, boilerplate stripping, HTML handling, how titles are joined with body text, and the preprocessing ruleset version.
4. **Chunking:** algorithm, chunk size, overlap, heading or sentence boundary splitting rules, and implementation version.
5. **Vector output:** dimensions, data type, normalization rules if any, and the distance metric used by the index.
6. **Runtime environment:** Spring AI version, provider SDK, application version, and index creation timestamp.

For RAG, separately record retrieval settings such as `top-k`, similarity threshold, metadata filters, and reranker configuration. These values do not produce embeddings, yet they directly determine the result set passed to answer generation. Do not fold retrieval settings into the model revision.

## 4. Creating Versioned Embedding Profiles in the Application

An application can define a dedicated namespace to store tracked metadata. The `app.embedding.*` properties below are application-defined conventions; they are not universal Spring AI or provider properties.

```yaml
app:
  embedding:
    profile-id: hr-policy-v3
    provider: openai
    model: text-embedding-3-small
    model-revision: provider-managed
    provider-api-version: default
    deployment: null
    dimensions: 1536
    encoding-format: float
    normalization: provider-default
    preprocessing-version: text-normalizer-v2
    chunking-version: policy-chunker-v3
    chunk-size: 800
    chunk-overlap: 120
    spring-ai-version: ${SPRING_AI_VERSION:managed-by-build}
```

The values above illustrate one profile. Only record `dimensions`, `encoding-format`, or `normalization` when actually supported by your provider and integration and when the application knows the effective value. `provider-managed` and `default` are application-defined descriptive labels, not mandatory request values sent to the API. Secrets such as API keys do not belong in this manifest.

You can bind application-managed profile settings with `@ConfigurationProperties`:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.embedding")
public record EmbeddingProfileProperties(
    String profileId,
    String provider,
    String model,
    String modelRevision,
    String providerApiVersion,
    String deployment,
    int dimensions,
    String encodingFormat,
    String normalization,
    String preprocessingVersion,
    String chunkingVersion,
    int chunkSize,
    int chunkOverlap,
    String springAiVersion
) {}
```

Register it via `@ConfigurationPropertiesScan` or the appropriate enablement mechanism. This bean holds the profile descriptor for logging and validation; it does not configure the provider on its own unless its fields are wired into the corresponding properties or adapters. Provider invocation still relies on the namespaces and option types supported by the Spring AI integration.

## 5. Storing Index-Level Manifests and Document-Level Provenance

You do not need to repeat the entire manifest inside every chunk's metadata. A manageable organization stores the full profile at the index or collection level, then attaches `profile_id` and essential source fields to each `Document`.

Example index-level manifest:

```json
{
  "index_id": "hr-policy-v3",
  "embedding_profile_id": "hr-policy-v3",
  "provider": "openai",
  "model_id": "text-embedding-3-small",
  "model_revision": "provider-managed",
  "dimensions": 1536,
  "preprocessing_version": "text-normalizer-v2",
  "chunking_version": "policy-chunker-v3",
  "created_at": "2026-11-28T10:00:00Z"
}
```

Chunk-level metadata might store fields such as:

```json
{
  "source_id": "leave-policy",
  "source_revision": "sha256:...",
  "chunk_id": "leave-policy-0007",
  "embedding_profile_id": "hr-policy-v3",
  "chunking_version": "policy-chunker-v3",
  "tenant_id": "internal"
}
```

In Spring AI, metadata attaches to `Document` and is persisted alongside the document by `VectorStore` according to backend capabilities. Illustrative example:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document chunk = new Document(
    "Employees submit leave requests to their direct manager.",
    Map.of(
        "source_id", "leave-policy",
        "source_revision", "sha256:source-content-hash",
        "chunk_id", "leave-policy-0007",
        "embedding_profile_id", "hr-policy-v3",
        "chunking_version", "policy-chunker-v3"
    )
);

vectorStore.add(java.util.List.of(chunk));
```

This illustrates metadata organization; `vectorStore` is a configured bean and embeddings are generated under the corresponding profile. Avoid placing API keys, passwords, tokens, sensitive payloads, or unnecessary personal data into metadata. Metadata can surface in search results, logs, or data exports, so it must comply with system access policies.

## 6. Configuration Fingerprinting to Detect Drift

A `profile_id` carries operational meaning only when it points to an immutable manifest. If you modify the model, dimensions, preprocessing, or chunking while reusing the same ID, operations cannot tell which configuration produced the vectors inside the index.

You can compute a fingerprint from a canonical representation of non-secret manifest fields—such as JSON with deterministic key ordering hashed with SHA-256. Fingerprinting detects unintended configuration drift and facilitates comparing two environments. Never include secrets in the hash input; manage secret rotation separately via your secret/versioning system.

Example relational database schema for profile records:

```sql
CREATE TABLE embedding_profile (
    profile_id          VARCHAR(120) PRIMARY KEY,
    provider            VARCHAR(80) NOT NULL,
    model_id            VARCHAR(160) NOT NULL,
    model_revision      VARCHAR(160),
    provider_api_version VARCHAR(80),
    dimensions          INTEGER NOT NULL,
    manifest_json       JSONB NOT NULL,
    config_fingerprint  VARCHAR(64) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

This is an illustrative schema; you can use a table, versioned manifest files in an artifact store, or an internal registry service. What matters is storing the profile alongside the index lifecycle and never mutating it silently once used to generate vectors.

## 7. Workflow for Reproducing an Index

When rebuilding an index or investigating historical results, follow an auditable step-by-step workflow:

1. **Locate the source data:** retrieve the exact document version or source snapshot used originally. Content hashes help detect whether sources changed.
2. **Read the manifest:** fetch the provider, model ID, revision/API version, dimensions, and embedding profile fingerprint.
3. **Restore the pipeline:** run the matching version of preprocessing code, chunker, normalization rules, and chunking parameters.
4. **Verify model availability:** confirm the provider still serves the exact revision. If only a provider-managed alias exists, note that limitation before re-running.
5. **Create a new index:** configure schema and index definitions matching the dimensions, vector type, and metric.
6. **Ingest and evaluate:** generate embeddings, store metadata, run the benchmark query suite, and compare against baseline.
7. **Record the run:** store the timestamp, application version, SDK version, manifest fingerprint, and evaluation metrics.

Do not overwrite an active production index when starting a rebuild. Building a new index lets you compare and validate before cutting over queries. If the provider no longer serves the old model revision, the rebuild may achieve configuration-level equivalence rather than reproducing bit-identical vectors.

## 8. Degrees of Reproducibility and Practical Limits

Reproducibility spans several levels. Distinguishing them sets realistic expectations:

| Level | What can be verified? | Common limitations |
|---|---|---|
| Configuration reproducibility | Same provider, model ID, parameters, and pipeline versions | Aliases may point to models updated by the provider |
| Input data reproducibility | Same source snapshot, normalization, and chunking | Original sources may have been deleted or become inaccessible |
| Environment reproducibility | Same Spring AI version, SDK, config, and index schema | Provider infrastructure or runtime may change |
| Exact vector reproducibility | Identical output vectors element-for-element | Not guaranteed if the provider swaps models, alters runtime, or lacks determinism |
| Retrieval quality reproducibility | Evaluation metrics stay within acceptable thresholds | Specific rankings or scores may shift slightly while overall quality holds |

With managed embedding APIs, the application generally does not control model weights, hardware, or the full runtime stack. Consequently, you can guarantee configuration traceability and pipeline reproducibility at the application layer, yet should not promise bit-for-bit identical vectors across future calls. If strict reproducibility is required, prefer immutable model revisions or self-hosted models with controlled artifacts and environments.

## 9. Evaluating Model and Configuration Changes

When a provider announces a new model or the team wants to change dimensions, run an evaluation before replacing the active index. The evaluation set should include realistic queries, expected passages, and challenging edge cases. Track:

- Recall@k and Precision@k to verify whether relevant passages are retrieved and ranked properly.
- MRR or nDCG to measure the rank position of correct results.
- Latency, throughput, error rates, and batch limits.
- Cost of re-embedding the full corpus alongside projected query costs.
- Effects on metadata filters, access control, and data freshness.

Keep baselines and evaluation results tied to `embedding_profile_id` and its fingerprint. Once a new configuration passes validation, create a new profile rather than mutating the old profile; this preserves history and enables rolling back to the prior index if needed.

## 10. Conclusion

Provider identifiers, model IDs, revisions, API versions, and preprocessing configurations are essential elements to record for explaining and reproducing embedding results. In Spring AI, `EmbeddingModel` and `VectorStore` provide the shared APIs; the application must manage versioned manifests, attach provenance to indexes and documents, and store fingerprints to detect drift. Clearly distinguish configuration reproducibility from exact vector reproducibility, since providers can update models or runtimes outside the application's control. Disciplined provenance management gives model upgrades, index rebuilds, and retrieval quality evaluations clear, auditable evidence.
