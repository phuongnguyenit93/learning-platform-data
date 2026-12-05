# Recording Model, Index, Prompt, and Pipeline Versions

A RAG answer is produced by multiple participating components: the document corpus, document readers and chunkers, embedding model, vector index, query transformer, retriever, reranker, prompt templates, chat model, and application policies. When today's answer differs from yesterday's, recording only the model name or request timestamp is not enough to explain why. The index may have been re-ingested, a prompt may have changed, a model alias may point to a new revision, or a feature flag may have routed the pipeline down a different branch.

For **SPRING_AI_RAG**, the versions of these components must be recorded as part of each request's provenance. The goal is to know exactly which configuration a request ran on, which dataset it retrieved from, and which prompt/model versions it used. That information supports error investigation, quality comparison, approximate run replay, auditing, and rollback.

Spring AI provides abstractions and observations for components such as `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. However, the framework cannot automatically know the full release history of your corpus, internal prompts, feature flag configuration, or application-managed index generations. The application must produce a runtime manifest with a stable identifier, attach the manifest to the trace/request, and persist it alongside the RAG outcome.

## 1. Why Record Versions Per Request?

Suppose the exact same question about refund eligibility is submitted on two different days. On the first day, the system includes an exception for activated products; on the next day, the answer omits that exception. Several causes are possible:

- A new policy document was ingested and replaced the older version.
- The chunker changed, splitting the rule and its exception apart.
- The embedding model or dimension changed, altering retrieval rankings.
- The index was rebuilt from a different corpus.
- The query rewrite prompt changed and dropped the phrase "activated".
- `topK` or the similarity threshold changed.
- A reranker or context compression was enabled.
- The chat model alias was updated by the provider to a different revision.
- The system prompt changed how the model interprets evidence.

If logs contain only the question, answer, and a generic model name, it is nearly impossible to pinpoint where the change occurred. When each request links to a manifest describing component versions, operations teams can isolate changes by time and compare two runs.

Version recording helps answer:

1. Which model and provider deployment did the request use?
2. Which prompt template was applied?
3. Which index/corpus generation was queried?
4. Which query transformer, retriever, and reranker ran?
5. Which runtime configuration and dependencies were deployed?
6. Which documents and chunks actually entered the context?
7. Can the request be approximately replayed using the old data and configuration?

The goal is traceability of system decisions. Recording versions does not by itself guarantee token-for-token reproducibility, because model providers can change infrastructure or omit internal revision details.

## 2. Distinguishing Version, Identifier, Alias, and Hash

These terms are often used interchangeably, yet carry distinct meanings:

| Concept | Meaning | Example |
|---|---|---|
| Version | Release label managed by the team | `prompt-v12`, `chunker-v4` |
| Identifier | Identifier of an object or run | `index-generation-2026-11-28-03` |
| Alias | Logical name that can point to different objects over time | `production`, `current`, `stable` |
| Hash | Fingerprint computed from content/configuration | SHA-256 of a prompt template or manifest |
| Snapshot | Data state frozen at a point in time | Corpus snapshot or index snapshot |
| Revision | Specific version released by a provider or system | Model revision, Git commit SHA |

Aliases are convenient for deployment but insufficient for provenance. For example, recording the model as `production-chat` or the index as `current` only records the alias name; it does not tell you which revision the alias pointed to at request time. Record both the alias and the resolved target identifier whenever the provider/backend exposes it.

Hashes detect content changes, yet do not replace human-meaningful versions. Two prompts with different hashes tell you the content changed, not why it changed. Store version, hash, and release metadata together.

Do not use a timestamp as the sole identifier if the system can produce multiple artifacts at the same time or needs to trace a release. Identifiers should be stable and never reused for different content.

## 3. What Is a Runtime Manifest?

A runtime manifest is a record describing the actual configuration used for a request or group of requests. It consolidates versions from different layers into a structure that can be stored, queried, and compared.

A RAG manifest can include:

- Application: build version, Git commit, dependency/BOM versions.
- Chat model: provider, model ID, deployment, revision, API version, and generation parameters.
- Embedding: provider, model ID, revision, dimensions, and preprocessing.
- Corpus/index: corpus snapshot, index generation, collection, embedding schema, and metadata schema.
- Ingestion: reader/parser version, chunker version, chunking configuration, and ingestion run.
- Retrieval: query transformer, retriever, `topK`, threshold, filter policy, fusion, and reranker.
- Prompts: system prompt version, answer template version, query rewrite prompt version, and hashes.
- Pipeline: flow version, feature flags, and stage ordering.
- Policies: authorization policy version, citation policy, and fallback policy.

A manifest can be created at deploy time or pipeline initialization and then attached to every request. If configuration can vary by tenant, route, or feature flag, record the resolved values for that request rather than only the application defaults.

## 4. Example Manifest Structure

An illustrative manifest:

~~~yaml
rag_runtime:
  manifest_id: rag-runtime-2026-11-28-004
  created_at: 2026-11-28T10:30:00Z

  application:
    service: SPRING_AI_RAG
    build_version: 2.8.1
    git_commit: 8b1d2f4
    spring_ai_version: 2.1.0

  chat_model:
    provider: provider-a
    model_id: chat-model-x
    deployment_id: deployment-prod-03
    provider_revision: revision-2026-11-20
    api_version: v1
    temperature: 0.1
    max_output_tokens: 1200

  embedding_model:
    provider: provider-b
    model_id: embedding-model-y
    revision: embedding-r5
    dimensions: 1536

  corpus:
    corpus_snapshot: knowledge-2026-11-25
    index_generation: rag-index-0042
    collection: knowledge-prod
    chunker_version: semantic-chunker-v4
    metadata_schema_version: metadata-v3

  retrieval:
    pipeline_version: rag-flow-v8
    query_rewrite_prompt: rewrite-v5
    retriever_config: vector-search-v7
    top_k: 8
    reranker_version: reranker-v3
    fusion_policy: rrf-v2

  prompts:
    system_prompt_version: system-v11
    answer_prompt_version: answer-v14
    answer_prompt_sha256: 7b0c...example

  policies:
    authorization_policy: acl-v6
    citation_policy: citation-v4
    fallback_policy: fallback-v3
~~~

Values in the example are illustrative data, not Spring AI defaults. Manifests should be validated against a schema and stored as immutable artifacts. When anything changes, create a new manifest/version rather than mutating an existing manifest.

## 5. Recording Chat Model Versions

Model names in code or configuration can be aliases. A provider may update the model behind an alias without any configuration change in the application. For provenance, store:

- Provider or endpoint in use.
- Model ID and deployment ID.
- Revision/snapshot ID if published by the provider.
- API version or model protocol version.
- Region or deployment zone if it affects the model endpoint.
- Generation parameters: `temperature`, `topP`, max output tokens, stop sequences, and seed if any.
- Response metadata: finish reason, token usage, returned model identifier, and provider request ID if supplied.

Never store API keys, access tokens, or credentials in manifests. Sensitive parameters must be stripped before persistence.

If a provider only exposes an alias and returns no revision, explicitly record the revision as `unknown` or `unavailable`. Never guess a revision from the call date. When high stability is needed, prefer pinned model snapshots/versions if supported by the provider and verify upgrade procedures before switching.

Generation parameters are also part of the configuration. Two requests using the same model revision with different `temperature` or max output tokens can yield different outputs. Therefore, storing only the model name is insufficient.

## 6. Recording Embedding Models and Vector Compatibility

The embedding model directly governs document and query vectors. When changing the model, preprocessing, or dimensions, older indexes may become incompatible or retrieval quality may degrade.

Record:

- Provider and model ID.
- Model revision.
- Vector dimensions.
- Pre-embedding text normalization.
- Handling of languages, special characters, and metadata.
- Embedding pipeline version.
- Date when ingestion began with that embedding version.

Query embeddings and document embeddings must belong to compatible vector spaces. Do not update only the query model at runtime while the index still holds vectors generated by a different model, unless the architecture and model explicitly guarantee compatibility.

When changing embedding models, create a new index generation, re-ingest the data, and evaluate retrieval on the same golden dataset. You can use a blue-green index to compare results and switch the alias only after the candidate meets quality targets.

## 7. Recording Corpus and Vector Index Versions

An index is a stateful dataset that can change after every ingest, update, or delete. A collection name alone does not tell you which dataset snapshot a request searched.

Record:

- Corpus snapshot or data release ID.
- Index generation ID.
- Vector database/provider and collection/index name.
- Metadata schema version.
- Embedding model/revision and dimensions used to build the index.
- Ingestion run ID.
- Timestamp when the index was built or updated.
- Index status: `building`, `validated`, `active`, or `retired`.
- Snapshot/backup identifier if supported by the backend.

Distinguish corpus snapshot from index generation:

- **Corpus snapshot** describes the version of the source documents.
- **Index generation** describes the output of ingestion, chunking, embedding, and indexing from a given snapshot and configuration.

Using the same corpus snapshot with a different chunker or embedding model produces a different index generation. Conversely, using the same pipeline configuration on a new corpus snapshot also produces a new index generation.

If the backend does not support immutable snapshots, the application should store an ingestion manifest and the set of ingested document versions. Replayability is then bounded, yet you can still trace which sources were used.

## 8. Recording Readers, Parsers, and Chunkers

Changes at ingestion can alter retrieval even when models and prompts remain identical. A new PDF parser may extract tables differently; a new chunker may keep headings attached to body text; changing overlap can cause evidence to span chunks differently.

Manifests should include:

- Reader/parser implementation and version.
- OCR engine/version if applicable.
- Document transformer chain and ordering.
- Chunker version.
- Chunk size, overlap, tokenizer, and separator policy.
- Parent-child mapping version if applicable.
- Metadata extraction version.
- Rules for generating chunk IDs and source IDs.

Do not record only the splitter class name. Two configurations using the same class with different chunk sizes or overlaps still produce different indexes. Store the canonical configuration or a hash of the normalized configuration.

When investigating a citation, it must be possible to trace back from chunk ID to document ID, document version, source location, and ingestion run. If chunk IDs are regenerated on every ingest without mapping, citation history becomes difficult to audit.

## 9. Recording Query Transformations and Retrieval Configuration

Pre-retrieval steps also require versioning:

- Query compression/rewrite/translation prompts.
- Multi-query expander prompts and variant counts.
- Query decomposition strategy.
- Router version and source selection policy.
- Retriever implementation and configuration.
- `topK`, similarity threshold, and metadata filter policy.
- Hybrid search weights or fusion algorithm.
- Reranker model/prompt/version.
- Document filter and post-processing policy.

For each request, record which stages actually executed and which were skipped. If the pipeline uses conditional routing, a manifest describing only general configuration is insufficient; traces must record the actual branch taken.

Never put raw user queries into metric labels. If query contents must be inspected, store them in an access-controlled event store with redaction and retention policies. Trace attributes should favor stage names, source types, and versions; request-specific IDs belong in high-cardinality trace/log context.

## 10. Recording Prompt Templates and Prompt Contents

Prompts are artifacts with major impact on model behavior. A small edit to system instructions, context delimiters, or citation rules can alter outputs.

Version separately:

- System prompt.
- Answer prompt template.
- Query rewrite prompt.
- Multi-query prompt.
- Reranker/evaluator prompt.
- Prompts for tool selection or structured output if used.

For each template, store:

- Prompt ID and meaningful version.
- Hash of the normalized template content.
- Git commit or artifact location.
- Input variable schema.
- Release date and reviewer/approver if required by process.
- Model family or capabilities against which the template was evaluated.

It is not necessary to store the full rendered prompt for every request. Runtime prompts can contain PII, conversation history, or internal documents. Typically, store the template version/hash and non-sensitive metadata; store rendered prompts only for specific investigation needs with access controls, redaction, and retention limits.

A template hash does not represent the runtime prompt when dynamic content varies. When an individual call must be verified, you can store the template hash and the hash of the canonicalized rendered prompt in a protected log store; never put per-request hashes in metric labels.

## 11. Recording Pipeline and Dependency Versions

The pipeline version describes how stages are composed and ordered. With the same set of modules, changing advisor order, adding a reranker, or altering a fallback policy can produce different behavior.

Record:

- Pipeline ID/version.
- Application build version and Git commit.
- Spring Boot and Spring AI BOM/dependency versions.
- Vector store adapter and provider SDK versions.
- List of stages and their order.
- Feature flags resolved for the request.
- Timeout, retry, concurrency, and fallback configuration.
- Tool schemas or function definitions if the model can invoke tools.
- Authorization/citation/safety policy versions.

For applications with multiple pipelines, do not use a single shared pipeline version if each route has a different flow. Record the specific pipeline ID per request. If feature flags alter execution paths, store the resolved values or a traceable config fingerprint.

Build version and pipeline version are not necessarily identical. One build can run multiple pipeline configurations; one pipeline version can be packaged across multiple builds. Record both whenever they can vary independently.

## 12. Linking Manifests to Requests and Traces

A manifest is only useful when linked to the request that generated an answer. Each request should record:

- Request ID or interaction ID.
- Trace ID and span ID.
- Runtime manifest ID.
- Pipeline ID/version.
- Start/end timestamps.
- Stage outcomes and errors.
- Selected evidence references.
- Appropriate model usage and response metadata.

An internal event structure might look like:

~~~json
{
  "request_id": "req-01JXYZ",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "runtime_manifest_id": "rag-runtime-2026-11-28-004",
  "pipeline_version": "rag-flow-v8",
  "index_generation": "rag-index-0042",
  "prompt_versions": {
    "system": "system-v11",
    "answer": "answer-v14",
    "rewrite": "rewrite-v5"
  },
  "evidence": [
    {
      "document_id": "refund-policy",
      "document_version": "v3",
      "chunk_id": "refund-policy-v3-08"
    }
  ]
}
~~~

This is an illustrative schema managed by the application. Do not include question text, answer text, or sensitive documents in the event unless necessary. Evidence references must respect ACLs; trace viewers do not automatically gain permission to open source documents.

A manifest can be created at deployment time and reused across many requests. Yet each request must still record the manifest ID along with per-request runtime choices such as routes, fallback models, or resolved feature flags if those values vary.

## 13. Instrumenting the Pipeline with Micrometer Observation

Spring AI integrates observability with Micrometer for components such as `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. These observations help track duration, token usage, and model/vector store operations instrumented by the library version.

Applications can add observations for the overall pipeline or business stages to attach versions and link traces. The example below uses the Micrometer Observation API; this is application-added instrumentation, not a dedicated Spring AI manifest API:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

class RagPipelineObserver {

    private final ObservationRegistry observationRegistry;

    RagPipelineObserver(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    <T> T observe(
            RuntimeManifest manifest,
            String stage,
            java.util.function.Supplier<T> operation) {

        return Observation.createNotStarted(
                "rag.pipeline.stage",
                observationRegistry)
            .lowCardinalityKeyValue("rag.stage", stage)
            .lowCardinalityKeyValue(
                "rag.model.family",
                manifest.chatModelFamily())
            .highCardinalityKeyValue(
                "rag.manifest.id",
                manifest.manifestId())
            .highCardinalityKeyValue(
                "rag.pipeline.version",
                manifest.pipelineVersion())
            .observe(operation::get);
    }
}
~~~

`RuntimeManifest` and its accessors in the example are application-defined types. Use low-cardinality tags only for values with a bounded, stable set such as stage or model family. Manifest IDs, commit SHAs, index generations, and request IDs typically have high cardinality; place them in trace/span attributes or an event store rather than metric labels.

If Spring AI already creates observations for `ChatClient` or `VectorStore`, do not create a duplicate metric for the exact same operation just to add more numbers. You can add a parent span or application metadata to connect framework observations with the manifest. Verify observation names and conventions against your Spring AI version.

## 14. Example Manifest Records in Java

An application can use immutable records to represent resolved versions:

~~~java
import java.time.Instant;

record ModelVersion(
    String provider,
    String modelId,
    String deploymentId,
    String revision,
    String apiVersion
) {}

record IndexVersion(
    String corpusSnapshot,
    String indexGeneration,
    String collection,
    String embeddingModelRevision,
    String chunkerVersion
) {}

record PromptVersion(
    String templateId,
    String version,
    String sha256
) {}

record RuntimeManifest(
    String manifestId,
    Instant createdAt,
    String applicationBuild,
    String pipelineVersion,
    ModelVersion chatModel,
    ModelVersion embeddingModel,
    IndexVersion index,
    PromptVersion systemPrompt,
    PromptVersion answerPrompt
) {}
~~~

This is an application data model, not a Spring AI class. It can be extended with query transformer, reranker, policy, and dependency versions. When constructing the manifest, resolve aliases to target versions wherever possible and validate required fields before serving requests.

Manifests should be serialized using a versioned schema. When adding new fields, preserve backward compatibility or provide clear migrations so historical analysis tools can still read older manifests.

## 15. Linking Manifests to Outcomes and Evidence Provenance

An answer should link to:

1. The runtime manifest.
2. The request trace.
3. The list of documents/chunks actually placed into context.
4. Source versions and evidence locations.
5. Model response metadata and token usage.
6. Evaluation results if the request was evaluated.

Do not store only the list of documents returned by retrieval. Distinguish:

- **Candidate documents:** all retriever results.
- **Selected evidence:** documents kept after merge, rerank, and context selection.
- **Prompt context:** the actual content sent to the model.
- **Cited evidence:** sources cited by the model or application in the answer.

These sets can differ. A document returned by retrieval but dropped before generation cannot be treated as evidence that supported the answer. If the model cites a source absent from selected evidence, the citation validator must catch it.

For each piece of evidence, store ID, version, chunk ID, source location, and content hash if policy permits. You do not need to store full text copies inside traces; store references to a protected document repository instead.

## 16. Versioning Indexes with Immutable Generations

A safe deployment approach is creating a new index generation instead of overwriting the live index:

~~~mermaid
flowchart TD
    A[Corpus snapshot N] --> B[Ingestion pipeline v4]
    B --> C[Embedding model r5]
    C --> D[Index generation 0042]
    D --> E[Validation: retrieval + ACL + quality]
    E -->|Pass| F[Promote alias current -> 0042]
    E -->|Fail| G[Keep previous generation]
    F --> H[Requests record generation 0042]
~~~

Workflow:

1. Capture a corpus snapshot and record source versions.
2. Run ingestion with the chosen reader/chunker/embedding versions.
3. Create a new index generation with a unique ID.
4. Validate dimensions, document counts, metadata, and ACLs.
5. Run golden retrieval tests and compare against the active index.
6. Promote the alias or route traffic to the new generation once criteria pass.
7. Retain the old generation for rollback according to retention policy.
8. Record the resolved index generation in each request's manifest.

If the backend only supports in-place updates, maintain snapshots/backups or an ingestion manifest detailed enough for recovery. Never record the mutable alias `current` as the sole version.

## 17. Replay and Request Reproducibility

Version tracking enables approximate replay of a request when the necessary artifacts remain available:

- Runtime manifest and pipeline configuration.
- Exact versioned prompt templates.
- Corpus/index snapshot or saved evidence.
- Query and permitted conversation context.
- Model revision and generation parameters.
- Tool outputs or external API responses if any.
- Provider response metadata.

Replays may still differ due to model sampling, provider infrastructure, hidden system updates, current time, external data, or tool side effects. Therefore, distinguish:

- **Trace reconstruction:** understanding what happened from traces and events.
- **Deterministic replay:** re-running for identical output; feasible only when all dependencies are deterministic and frozen.
- **Approximate replay:** re-running with the known artifacts/versions to compare approximate behavior.

Do not claim the system can reproduce outputs identically solely because model names and prompt versions were saved. When a provider does not support revision pinning, document that limitation explicitly.

## 18. Cache Keys Must Include Relevant Versions

Caches can return stale results even after code updates if keys omit version dimensions. For example, caching answers solely by query can return responses built from older prompts or corpora.

Cache keys should include relevant factors:

| Cache | Factors to Include in Key |
|---|---|
| Query rewrite | Query, relevant history fingerprint, rewrite prompt version, model revision, language |
| Query embedding | Canonical query, embedding model revision, dimensions, and preprocessing version |
| Retrieval result | Query/embedding fingerprint, tenant/ACL scope, filter policy, index generation, retrieval config |
| Context assembly | Selected evidence IDs/versions, context policy version, token budget |
| Final answer | Query/history, evidence fingerprint, prompt version, model revision, generation parameters, and policies |

Not every cache needs all fields above, yet keys must capture every factor that changes results. Caches holding tenant-scoped data must partition strictly by permissions. Whenever the index, prompt, model, or policy changes, invalidate or switch namespaces.

## 19. Comparing Two Runs to Find Regressions

When answers change, compare manifests in order:

1. Did build and dependency versions change?
2. Did chat model provider/revision/parameters change?
3. Did embedding model or preprocessing change?
4. Did corpus snapshot or index generation change?
5. Did chunker, metadata schema, or ingestion pipeline change?
6. Did query rewrite, `topK`, threshold, filter, fusion, or reranker change?
7. Did prompt templates or prompt hashes change?
8. Did feature flags, timeouts, fallbacks, or policies change?
9. Where do evidence candidates, selected context, and cited evidence differ?
10. How did evaluation scores and latency/cost change?

If manifests differ across many components simultaneously, you cannot attribute the shift to a single change. Roll out changes in small groups, maintain baselines, and use evaluation datasets to measure impact.

A diff report should show both configuration changes and evidence changes. Seeing only that `prompt-v13` differs from `prompt-v12` does not tell you whether the answer changed due to the prompt or because the index generation was also rebuilt.

## 20. Recording Versions Without Exposing Data

Manifests and traces can indirectly expose sensitive information such as tenant IDs, collection names, source IDs, or internal deployment names. Design access controls and retention carefully:

- Never record API keys, tokens, secrets, or credentials.
- Never put raw prompts, history, completions, or document content into metrics.
- Never use PII or tenant IDs as metric tags.
- Use opaque identifiers or pseudonymous keys when correlation is required.
- Restrict read access to manifests, traces, and evidence references.
- Enforce ACL checks when operators open source documents.
- Redact sensitive data before sending traces to external observability systems.
- Set appropriate retention for traces, events, and artifacts.

Hashing does not automatically anonymize data. When inputs have low entropy, hashes can be brute-forced by testing candidate values. Do not treat hashing as a substitute for data protection or access control.

## 21. Testing Manifest Completeness

Manifests should be tested like a contract. Write unit tests ensuring every pipeline request records all required fields:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;

class RuntimeManifestValidatorTest {

    @Test
    void requiresResolvedModelIndexAndPromptVersions() {
        RuntimeManifest manifest = testManifest();

        assertNotNull(manifest.manifestId());
        assertFalse(manifest.manifestId().isBlank());
        assertNotNull(manifest.chatModel());
        assertNotNull(manifest.embeddingModel());
        assertNotNull(manifest.index());
        assertNotNull(manifest.systemPrompt());
        assertNotNull(manifest.answerPrompt());
        assertFalse(manifest.pipelineVersion().isBlank());
    }
}
~~~

This is an example test for an internal schema. In practice, validators should also verify that unknown revisions are represented explicitly, hashes match expected formats, manifest IDs are never reused, and every request event references an existing manifest.

Integration tests should verify that a request's recorded manifest matches the model/index/prompt actually invoked. If a request uses a fallback model, the event must record the fallback model rather than the initial default model.

## 22. Common Pitfalls

- **Recording only the model name:** aliases can switch revisions without logs noticing.
- **Recording only the collection name:** fails to identify the index generation or corpus snapshot.
- **Not versioning prompts:** makes behavior shifts hard to explain after editing instructions.
- **Omitting chunker configuration:** retrieval context changes for the same document with no trail.
- **Recording default manifests instead of resolved values:** misses per-request routing, fallbacks, or feature flags.
- **Recording aliases without resolved targets:** leaves it unknown which artifact a request used.
- **Mutating old manifests:** destroys history and causes old traces to point to new configurations.
- **Using unbounded versions as metric tags:** creates high cardinality and raises telemetry cost.
- **Logging full prompts:** risks exposing PII and internal documents.
- **Not linking evidence:** tells you the pipeline version without telling you which documents supported the answer.
- **Assuming versioning guarantees deterministic replay:** providers or external data can still change.
- **Not versioning evaluators/rubrics:** scores between runs are no longer on the same scale.

## 23. Implementation Workflow in Spring AI RAG

When designing version tracking for a RAG pipeline, follow this order:

1. List all components affecting outcomes: app build, models, embeddings, corpus, index, chunker, query transformer, retriever, reranker, prompts, and policies.
2. Define immutable versions/identifiers for each artifact; never use mutable aliases as sole identifiers.
3. Create a versioned `RuntimeManifest` schema and validate it before the pipeline serves requests.
4. Resolve model deployments, index generations, prompt versions, and feature flags per actual request.
5. Generate manifests at deployment or when pipeline configuration changes; store immutable artifacts.
6. Attach manifest ID, request ID, and trace ID to each request's event.
7. Record stage outcomes, provider metadata, token usage, and evidence references as needed.
8. Use Micrometer Observation and tracing to connect `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore` with business stages.
9. Separate low-cardinality metrics from trace attributes/high-cardinality event data.
10. Version corpus snapshots, index generations, prompt templates, model revisions, and pipeline configurations.
11. Build new index generations, evaluate, and promote under control; retain rollback capability.
12. Test manifest completeness, evidence provenance, cache invalidation, and fallback model tracking.
13. Compare manifests alongside evidence across runs when investigating regressions.
14. Protect traces, manifests, and source references with ACLs, redaction, and retention policies.

In Spring AI, framework observations trace model and vector store calls managed by the framework. The application's runtime manifest supplies the version history and business decisions that the framework cannot infer on its own. When every answer is linked to its model revision, index generation, prompt version, pipeline version, and actual evidence, teams can explain changes, compare quality, and roll back with confidence.

## 24. Self-Check

1. Why is recording a model alias or collection name alone insufficient to trace back an answer?
2. Which version groups should a runtime manifest describe?
3. How do a corpus snapshot and an index generation differ?
4. Why should embedding model revision be recorded alongside dimensions and preprocessing?
5. Which prompts should be versioned in a RAG pipeline?
6. Why must resolved feature flags and fallback models be recorded per request?
7. How do metric labels and trace attributes differ in cardinality?
8. Why must evidence provenance distinguish candidates, selected context, and cited evidence?
9. To what extent does version tracking support replay, and where are its limits?
10. Which fields belong in cache keys when prompts, models, or indexes change?
11. How can indexes be versioned while preserving rollback capability?
12. Which data inside manifests, traces, and evidence references must be protected?
