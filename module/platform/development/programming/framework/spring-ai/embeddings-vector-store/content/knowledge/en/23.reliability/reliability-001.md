# Classifying Failures from Embeddings Models, Network, Data, and Vector Stores

A Spring AI system using embeddings and `VectorStore` traverses multiple components: reading documents, normalizing and chunking, calling `EmbeddingModel`, transmitting data over the network, writing to the vector store, and then querying to retrieve context for RAG. When a request fails, the final error message sometimes only indicates that the overall operation did not succeed. Without identifying which component originated the error, development teams easily retry in the wrong place, mask incidents, or leave data in the vector store inconsistent.

Classifying errors along four boundaries—**EmbeddingModel, network, data, and VectorStore**—helps determine the root cause, impact level, and appropriate action. Provider quota errors require different handling than network timeouts; malformed data should be sent to quarantine rather than retried infinitely; schema or vector dimension mismatch errors require configuration fixes before continuing writes. Good classification also helps monitor ingestion and retrieval reliability with meaningful metrics.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, `EmbeddingModel`, `Document`, and `VectorStore` are the primary boundaries for observing and handling errors. Each backend and provider has different concrete exceptions, so applications should normalize errors at integration boundaries instead of letting business logic depend on a single provider's exception class names.

## 1. Viewing Errors by Pipeline Stage

A typical pipeline can be divided into the following stages:

1. **Source reading:** fetching files, URLs, records, or content from business systems.
2. **Data processing:** decoding, normalizing, extracting text, chunking, and generating metadata.
3. **Embedding generation:** sending text to `EmbeddingModel` to receive vectors.
4. **Vector writing:** saving IDs, content, embeddings, and metadata into `VectorStore`.
5. **Querying:** generating embeddings for the query, performing similarity search, and filtering results.
6. **Context usage:** inspecting documents, building prompts, and calling the generative model to produce answers.

The scope of this article focuses on the four error groups: embedding model, network, data, and vector store. Errors in the generative model or upstream business logic can be classified separately, while preserving linked traces to know they occurred after retrieval.

| Stage | Primary Component | Common Error Groups |
|---|---|---|
| Reading and processing sources | Parser, loader, chunker | Data |
| Generating embeddings | EmbeddingModel and provider | Embeddings model, network |
| Writing vectors | VectorStore, driver, database | VectorStore, network, data |
| Searching | SearchRequest, index, filter | VectorStore, data, network |
| Inter-component transport | HTTP, DNS, TLS, connection pool | Network |

The stage should be recorded as soon as an operation starts and finishes. If you only log a generic message like "ingestion failed", it is very difficult to know whether to inspect the parser, provider, or database first.

## 2. Classification by Cause and Recoverability

Beyond the failing component group, errors should be classified by recoverability:

- **Transient:** temporary errors likely to succeed when retried after a wait, such as a brief timeout or temporary service overload.
- **Permanent:** errors that cannot be resolved by retrying with the same input, such as an invalid API key, malformed request, wrong metadata type, or wrong vector dimensions.
- **Configuration:** incorrect endpoint, model, index, access permissions, or schema configuration; configuration must be fixed before rerunning.
- **Data-dependent:** only a single source or chunk causes an error; it must be quarantined, repaired, or reprocessed separately.
- **Unknown:** insufficient evidence to conclude; preserve the original details, correlation ID, and investigate further.

Do not map every exception into a binary success/failure state and retry everything. An error can belong to the network group while being transient; a TLS connection error caused by an expired certificate is a configuration error that requires fixing, not transient.

## 3. Errors from EmbeddingModel

`EmbeddingModel` accepts text and returns vectors. Errors at this boundary can occur before `VectorStore` is ever called, so embedding generation errors must be clearly distinguished from data write errors.

### 3.1. Provider Authentication and Authorization

Common symptoms:

- Invalid or revoked API key.
- Account lacks permission to use the requested model.
- Non-existent endpoint or deployment name.
- Provider rejects a model or feature that is not enabled.

These are usually permanent or configuration errors. Continuous retries will not make an API key valid and may increase failed request counts. Verify secrets, model/deployment names, account permissions, and endpoints against the provider documentation.

Do not log API keys, `Authorization` headers, or URLs containing tokens. Log the error code, provider, model, operation, and sanitized request ID.

### 3.2. Quota, Rate Limits, and Usage Limits

Providers may reject requests when:

- Exceeding requests per minute.
- Exceeding allowed tokens or characters within a time window.
- Running out of quota or balance.
- Exceeding concurrency limits.
- Sending batches that are too large.

Rate limits can be transient if quota refreshes over time; exhausted quota or suspended billing may require administrative action. If the provider returns a wait duration such as `Retry-After`, respect that value and bound retries. If the provider does not specify a duration, use exponential backoff with jitter.

Reducing batch size or concurrency can help handle throughput limits. However, do not split one oversized request into thousands of small requests without controlling the total request rate.

### 3.3. Invalid Requests

Common causes:

- Empty or whitespace-only content.
- Input exceeding token or size limits.
- Unsupported encoding or characters.
- Invalid parameter configuration.
- Model does not support the submitted input type or options.

These are usually data or validation errors. Validate inputs before calling the provider, record the `sourceId`/`chunkId` and validation reason, then quarantine the failing chunk. Do not retry the exact same invalid payload.

### 3.4. Response Errors and Vector Quality

Providers may return internal errors, incomplete responses, or dimensions that do not match expected configuration. Some errors only surface when reading the response or converting to the vector type used by the application.

Verify:

- Whether the response has the exact number of embeddings matching the number of inputs.
- Whether each vector has the number of dimensions configured for the model.
- Whether elements have finite values, not `NaN` or `Infinity`.
- Whether the model and model version match the data manifest.
- Whether the query vector shares the same embedding space as stored vectors.

Do not check dimensions alone. Two different models can both produce 1,536-dimensional vectors, which does not mean their vectors are compatible for direct comparison.

## 4. Network Errors

Network errors can occur when the application calls an embedding provider or connects to Redis, PostgreSQL/PGvector, and other vector databases.

### 4.1. DNS and TCP Connections

Symptoms:

- Hostname cannot be resolved.
- Connection refused.
- Connection timeout.
- Route or firewall blocking the connection.
- Target service has not started or is undergoing failover.

Check hostname, port, DNS, network policies, security groups, firewalls, and service status. Connection refused usually indicates the host is reachable, but no service is listening on that port or the connection was rejected. Timeouts can stem from routing, firewall packet drops, server overload, or unsuitable client timeouts.

Do not treat all connection errors as application bugs. Log the logical endpoint, connection duration, stage, and error type, without logging credentials.

### 4.2. TLS and Certificates

TLS errors can result from:

- Using a non-TLS or wrong TLS port.
- Untrusted CA.
- Expired certificate.
- Hostname mismatch with Subject Alternative Name.
- Missing client certificate when the service requires mutual TLS.
- Incompatible TLS version or cipher suite.

These are usually configuration or infrastructure errors. Never disable certificate verification just to "make the connection work". Fix the trust store, CA, hostname, client certificate, or endpoint according to system guidelines.

### 4.3. Timeouts and Dropped Connections

Timeouts can occur across different phases:

| Phase | Example | How to Analyze |
|---|---|---|
| Connect timeout | Failed to establish a connection | Check DNS, routing, firewalls, and pool |
| TLS handshake timeout | TLS handshake did not complete | Check TLS endpoint and network load |
| Read/response timeout | Request sent but response not received in time | Check provider/backend load, batch size, and timeouts |
| Pool acquisition timeout | Failed to acquire a connection within wait time | Check pool size, connection leaks, and concurrency |
| Idle connection reset | Connection closed after idle period | Check keepalive, idle timeout, and reconnection logic |

Set separate purpose-specific timeouts if the client supports them: connect, read/response, and pool acquisition. An overall timeout that is too long can tie up threads and requests for too long; a timeout that is too short can break valid queries when the backend is busy.

### 4.4. Flaky Networks and Retries

When a request times out, the application does not always know whether the server executed the operation. For vector write operations, the server might have saved the data before the response was lost. Blindly resending can create duplicates if the backend does not handle duplicate IDs idempotently.

Before retrying a write operation:

1. Use stable IDs for `Document` instances.
2. Check the backend's duplicate/upsert behavior.
3. If the previous write outcome is unknown, verify by ID or manifest state.
4. Resend only the parts not confirmed as successful.

For embedding requests, retries typically do not write directly into `VectorStore`, but they still consume quota and incur cost. Use retry limits and cache embedding results by content hash when data policies allow.

## 5. Data Errors

Data errors arise when sources, parsers, chunkers, metadata, or ingestion states fail to meet the contract required by the pipeline.

### 5.1. Source Reading and Decoding Errors

Examples:

- File does not exist or lacks read permissions.
- Empty or corrupted file.
- Incorrectly detected charset.
- Text cannot be extracted from PDF/Office documents.
- URL returns an error page or login page instead of the document.
- Source was modified while being read.

Record `sourceId`, source type, parser, and error code; do not necessarily store full source content in logs. If the error occurs for only a single document, quarantine that document for separate handling rather than halting the entire batch if business policy allows.

### 5.2. Normalization and Chunking Errors

Chunks can become invalid when:

- Content becomes empty after normalization.
- Chunk exceeds the embedding model's input limit.
- Chunk is split across critical structures.
- Titles or source context are not attached to chunks as expected.
- Chunker generates unstable IDs across runs.
- Duplicate chunks caused by parser or repeated pipeline runs.

Validate chunks before calling `EmbeddingModel`: non-empty textual content, size within bounds, required metadata present, and valid `sourceId` and `chunkId`. If one chunk fails, record that specific chunk and retain the other chunks that passed validation.

### 5.3. Metadata Errors

Metadata can have wrong types, missing required fields, or field names that do not match the vector store schema. For example, `year` stored sometimes as an integer and sometimes as a string; `tenantId` is null; `sourceVersion` missing from `Document` even though the manifest requires it.

Classification:

- **Missing field:** missing required `sourceId`, `tenantId`, `chunkId`, or revision.
- **Invalid type:** value does not match schema type.
- **Invalid value:** `status` outside allowed set or timestamp in wrong unit.
- **Schema mismatch:** field exists in `Document` but is not declared in the index.
- **Security metadata error:** tenant or access scope was not derived from an authenticated identity.

Metadata errors usually require fixing data or schema, not retrying the same payload. For authorization fields, fail closed: if tenant/access scope cannot be determined, do not query or return unrestricted data.

### 5.4. Duplication and Stale Data Errors

A source can produce multiple duplicate vectors when each ingestion run generates random IDs. Conversely, if source content changes but the pipeline retains old vectors, metadata and content can become inconsistent.

Check:

- Whether IDs are stable per source and logical chunk.
- Whether `contentHash` reflects the embedded content.
- Whether `sourceRevision` and `chunkerVersion` match the manifest.
- Whether chunks deleted from the source are still retrievable.
- Whether retries create additional records.

These are data lifecycle errors. They require manifests, fingerprints, stable IDs, and stale chunk cleanup operations—not merely deduplicating search results after retrieval.

## 6. Errors from VectorStore

`VectorStore` accepts `Document` or `SearchRequest`, communicates with the backend, and returns results. Errors can stem from connections, authentication, schemas, indexes, data, or backend resources.

### 6.1. Authentication and Access Permissions

Symptoms:

- Redis returns `NOAUTH`, `WRONGPASS`, or `NOPERM`.
- PostgreSQL reports `authentication failed` or `permission denied`.
- Vector database rejects the API key, project, or namespace.
- Account has query permission but lacks permission to create indexes or write data.

Distinguish authentication errors from permission errors. If credentials are wrong, check secrets and usernames. If authenticated but lacking permissions, identify the denied command, key, table, or index and grant the minimum required privileges.

Do not resolve `NOPERM` errors by granting unrestricted administrative privileges. In production, separate migration/schema accounts from runtime accounts so the everyday application does not need permissions to alter schemas.

### 6.2. Schema and Index Errors

Cases:

- Index has not been created or wrong index name.
- Vector field does not exist.
- Metadata field has not been declared.
- Vector dimensions do not match schema.
- Incompatible distance metric or algorithm.
- PGvector table or extension has not been prepared.
- Schema changed while the application still uses an old index.

These are usually configuration or deployment errors. Check schema/index state and vector store configuration. Do not continuously retry `add` operations when the schema is wrong; fix the schema or run migrations first.

### 6.3. Data Write Errors and Partial Batches

A batch can fail due to a single invalid `Document`, payload size limits, backend resource exhaustion, or mid-flight connection drops. Depending on the backend, a batch may be atomic or partially written before an error is returned.

Do not assume `VectorStore.add(List<Document>)` is always atomic across all implementations. When an error occurs with an unknown outcome:

1. Save the expected list of batch IDs.
2. Verify which IDs already exist and whether their content/metadata are accurate.
3. Mark verified chunks as succeeded.
4. Retry only missing or corrupted chunks.
5. Update the manifest once the final state is confirmed.

If the backend supports ID-based upsert, verify exactly which columns are replaced and whether metadata is merged. Otherwise, use a controlled delete/add or new-generation strategy.

### 6.4. Query Errors and Resource Limits

Searches can fail or slow down because:

- Query vector has the wrong number of dimensions.
- Filter expression has syntax errors or unindexed fields.
- `topK` exceeds backend limits.
- Large index with insufficient RAM or CPU.
- Exhausted database connection pool.
- Query timeout or backend currently compacting/rebuilding the index.
- ANN index is not configured appropriately.

Distinguish request errors from resource errors. Invalid filters require fixing expressions/schemas; load-induced timeouts require measuring latency, concurrency, pool usage, and backend metrics. Do not increase timeouts indefinitely or expand pools without identifying the bottleneck.

### 6.5. Empty Results Are Not Backend Errors

Similarity search can return an empty list because no document exceeds the threshold, filters are too narrow, or the store has no data yet. This is a valid outcome if the query executed successfully.

Conversely, timeouts, connection failures, authentication failures, or index errors are technical failures. Do not turn exceptions into empty lists and tell users no documents exist. Doing so hides incidents and degrades RAG trustworthiness.

## 7. Error Classification and First-Action Table

| Group | Error Example | Retry? | First Action |
|---|---|---|---|
| EmbeddingModel | Invalid API key | No | Check provider secret and permissions |
| EmbeddingModel | Rate limit | Conditional | Respect `Retry-After`, reduce concurrency |
| EmbeddingModel | Input exceeds limit | Not with old payload | Split chunks or reduce input |
| EmbeddingModel | Response dimension mismatch | No | Check model, dimensions, and response |
| Network | Temporary DNS failure | Bounded | Check DNS, retry with backoff |
| Network | TLS certificate invalid | Not until fixed | Check CA, hostname, and certificate |
| Network | Response timeout | Conditional | Verify whether previous operation executed |
| Data | Corrupted file | Not with same file | Quarantine source, repair or re-fetch |
| Data | Missing metadata | Not with old payload | Fix validation/mapping |
| Data | Duplicate chunks | No blind retries | Reconcile IDs and manifest |
| VectorStore | Index does not exist | Not continuously | Create schema/run migration |
| VectorStore | Invalid credentials | No | Fix username/password/secret |
| VectorStore | `NOPERM` | No | Grant least-privilege permissions |
| VectorStore | Backend overloaded | Conditional | Reduce concurrency, check resources |
| VectorStore | Unknown batch outcome | Only after verification | Reconcile IDs before retrying |
| Retrieval | No results above threshold | No technical retry needed | Return no-result or controlled fallback |

Key rule: retries apply only when an error is recoverable and the operation can be repeated safely. Permanent, configuration, and data errors must have their root cause fixed first.

## 8. Normalizing Errors at Integration Boundaries

Do not couple the entire application to specific exceptions from OpenAI, Ollama, Redis, PostgreSQL, or any single vector database. Translate errors at the adapter into an internal error model carrying stage, category, retryability, and reason codes.

Example enum:

~~~java
public enum FailureCategory {
    EMBEDDING_AUTH,
    EMBEDDING_RATE_LIMIT,
    EMBEDDING_INVALID_INPUT,
    EMBEDDING_PROVIDER,
    NETWORK_DNS,
    NETWORK_CONNECT,
    NETWORK_TIMEOUT,
    NETWORK_TLS,
    DATA_VALIDATION,
    DATA_PARSING,
    DATA_DUPLICATE,
    VECTORSTORE_AUTH,
    VECTORSTORE_PERMISSION,
    VECTORSTORE_SCHEMA,
    VECTORSTORE_DIMENSION,
    VECTORSTORE_CAPACITY,
    VECTORSTORE_QUERY,
    UNKNOWN
}
~~~

A normalized failure can be represented as:

~~~java
import java.time.Duration;

public record PipelineFailure(
    String operationId,
    String sourceId,
    String chunkId,
    String stage,
    FailureCategory category,
    boolean retryable,
    Duration retryAfter,
    String safeMessage,
    Throwable cause
) {
}
~~~

`safeMessage` should not contain tokens, passwords, sensitive document contents, or full request bodies. `cause` is kept within internal handling scope for diagnostics; do not serialize raw exceptions out to public APIs.

Classifiers should inspect exception types and provider/client metadata at the adapter. Do not rely solely on matching message strings, as message wording can change across versions or locales.

## 9. Classification and Retry Decision Example

Applications can define a dedicated retry decision result:

~~~java
import java.time.Duration;

public record RetryDecision(
    boolean retry,
    Duration delay,
    String reason
) {
}

public class RetryPolicy {

    public RetryDecision decide(PipelineFailure failure) {
        if (!failure.retryable()) {
            return new RetryDecision(
                false,
                Duration.ZERO,
                "Failure is permanent or requires configuration/data repair"
            );
        }

        if (failure.retryAfter() != null) {
            return new RetryDecision(
                true,
                failure.retryAfter(),
                "Respect provider or backend retry-after hint"
            );
        }

        return new RetryDecision(
            true,
            Duration.ofSeconds(2),
            "Retry with bounded exponential backoff and jitter"
        );
    }
}
~~~

This is an example of policy modeling; in production, compute delay based on attempt count, maximum cap, and random jitter. Do not use a fixed delay for every retry attempt.

A backoff policy can be expressed as:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + jitter
\]

Where `d0` is the initial wait time, `n` is the retry attempt count, and `dmax` is the ceiling. Jitter prevents multiple workers from retrying at the exact same instant. If the provider returns `Retry-After`, prioritize that hint within application policy bounds.

Set limits on retry count and total retry duration. Once exceeded, transition the job to `FAILED` or a pending review state, record the reason, and route to a dead-letter queue/quarantine if appropriate.

## 10. Safe Retries for Embedding and Vector Write Operations

The two operations carry different duplication risks:

### 10.1. Calling EmbeddingModel

If an embedding request times out, the provider may have processed the request even though the response never arrived. Resending can incur charges again. To reduce duplicate vector generation:

- Compute `contentHash` before calling the provider.
- Store model name, model version, and dimension options.
- Cache embedding results keyed by hash + model configuration when data policy allows.
- Bound concurrency and batch size.
- Record provider request IDs when available.

Caches must distinguish model, version, and configuration. Never share an embedding cache across two models merely because the input content is identical.

### 10.2. Writing to VectorStore

If `add` times out, the write outcome may be unknown. Before retrying:

- Use stable IDs for `Document` instances.
- Check whether the backend performs upserts or rejects duplicates.
- Read state by ID through the adapter/backend if needed.
- Compare `contentHash` and metadata.
- Write only unverified items.

Do not assume `VectorStore.add()` has identical idempotency semantics across all backends. Test explicitly when upgrading Spring AI versions or switching vector stores.

## 11. Handling Partial Failures in Batch Ingestion

A batch of 100 chunks with 3 failing chunks should not force 97 valid chunks to be regenerated. Track results at the chunk level:

| chunkId | Stage | Result | Action |
|---|---|---|---|
| c-001 | Embedding | Succeeded | Save vector |
| c-002 | Embedding | Rate limit | Retry with backoff |
| c-003 | Validation | Missing sourceId | Quarantine and fix metadata |
| c-004 | VectorStore | Written, response timeout | Verify by ID before retrying |
| c-005 | VectorStore | NOPERM | Halt writes and fix ACL |

The manifest or ingestion status table should record `chunkId`, `contentHash`, model version, embedding status, write status, and retry count. This allows jobs to resume from unfinished items.

Do not publish a new generation if required chunks have not been verified. If business rules allow partial data, explicitly represent the partial state and ensure queries only use authorized chunks.

## 12. Fault Isolation and Preventing Cascading Failures

When a provider or vector store is failing, continuing to send requests at high speed can worsen the outage. The following mechanisms help limit blast radius:

- **Circuit breaker:** temporarily pause calling a service when error rates cross a threshold, then probe cautiously.
- **Bulkhead:** cap concurrent requests per provider or backend so failures in one group do not exhaust all threads.
- **Rate limiter:** keep request rates within provider and backend limits.
- **Bounded queue:** cap pending jobs; when full, reject or defer ingestion per policy.
- **Dead-letter queue:** retain failed jobs that cannot be retried automatically for later handling.
- **Quarantine:** isolate faulty data sources or chunks from normal batches.
- **Fallback:** switch to a backup backend/provider if model and data compatibility have been verified.

Embedding fallback cannot arbitrarily switch to another model and keep writing into the same index. Another model may produce a different vector space; a separate index/generation or full re-embedding workflow is required.

## 13. Logs, Traces, and Metrics to Pinpoint Failure Points

Every ingestion or query run should carry a correlation ID linking steps together. Useful fields include:

- `operationId` or `traceId`.
- `sourceId`, `chunkId`, and `generationId` if present.
- `stage`: parse, chunk, embed, write, or search.
- provider, model, vector store, and index name.
- processing duration of each stage.
- batch size, count of succeeded/failed chunks.
- category, error code, retryable flag, and retry count.
- backend request ID if provided.
- final outcome: `READY`, `PARTIAL`, `FAILED`, or `NO_RESULT`.

Metrics to track:

| Metric | Purpose |
|---|---|
| embedding_requests_total | Total embedding requests by provider/model |
| embedding_failures_total | Embedding failures by category |
| embedding_latency | Embedding generation latency |
| vector_write_failures_total | Vector write failures |
| vector_search_failures_total | Vector query failures |
| vector_search_latency | Search latency |
| ingestion_chunks_total | Chunk count by status |
| ingestion_retry_total | Retry count |
| ingestion_quarantine_total | Count of quarantined sources/chunks |
| vector_indexing_failures | Indexing failures reported by backend |

Avoid using high-cardinality identifiers like `sourceId`, `chunkId`, or `userId` as metric labels. Put detailed identifiers into logs/traces; metrics should only use bounded label sets such as provider, stage, category, and outcome.

Do not log full text, prompts, vectors, API keys, or sensitive metadata. Use IDs, hashes, or sanitized excerpts for investigation.

## 14. Distinguishing Retrieval Errors from No Matching Results

At the search step, three outcomes must be kept distinct:

1. **SUCCESS_WITH_RESULTS:** query executed successfully and returned matching `Document` items.
2. **SUCCESS_NO_RESULTS:** query executed successfully, but no `Document` satisfied the filter/threshold.
3. **SEARCH_FAILURE:** query did not complete due to network, authentication, schema, resource, or backend errors.

Do not convert `SEARCH_FAILURE` into `SUCCESS_NO_RESULTS`. In RAG, if a search failure is treated as an empty knowledge base, the application may generate ungrounded answers or falsely report that no document exists.

Example outcome model:

~~~java
public enum SearchOutcome {
    SUCCESS_WITH_RESULTS,
    SUCCESS_NO_RESULTS,
    SEARCH_FAILURE
}
~~~

On `SUCCESS_NO_RESULTS`, you can ask the user to clarify, try a bounded fallback, or inform them that the store has no sufficiently relevant documents yet. On `SEARCH_FAILURE`, return an appropriate service error, record a trace, and apply retry/fallback according to technical policy.

## 15. Error Handling Example at Service Boundary

A service can wrap errors at each stage to attach context:

~~~java
public List<Document> createEmbeddingsAndStore(
        List<Document> documents,
        EmbeddingModel embeddingModel,
        VectorStore vectorStore) {

    List<Document> validated = validateDocuments(documents);

    try {
        // Depending on the implementation, add may create embeddings internally.
        vectorStore.add(validated);
        return validated;
    } catch (RuntimeException exception) {
        throw failureMapper.toApplicationException(
            "VECTOR_WRITE",
            exception
        );
    }
}
~~~

This example highlights the error-catching boundary; in many Spring AI `VectorStore` implementations, `add` calls `EmbeddingModel` internally to generate vectors, so calling `embeddingModel` separately beforehand is not always necessary. If the application generates embeddings separately, clearly identify which stage invokes the provider so embedding errors are not misclassified as `VectorStore` errors.

Do not catch `Exception` and swallow it or return an empty list. Translate exceptions into internal error types carrying a category and preserve the underlying `cause` for diagnostics.

## 16. Symptom-Based Diagnostic Workflow

When ingestion or retrieval fails, follow this decision tree:

~~~mermaid
flowchart TD
    A["Pipeline failure received"] --> B{"At which stage did the error occur?"}
    B -->|Parse / Chunk| C["Check source, encoding, parser, and metadata"]
    B -->|Embedding| D["Check model, input, credentials, and quota"]
    B -->|Write / Search| E["Check VectorStore, index, schema, and permissions"]
    B -->|Connection at any stage| F["Check DNS, TCP, TLS, timeout, and pool"]
    C --> G{"Can data be fixed automatically?"}
    D --> H{"Is error transient?"}
    E --> I{"Schema/permission or resource error?"}
    F --> H
    G -->|Yes| J["Normalize then rerun failed part"]
    G -->|No| K["Quarantine and request handling"]
    H -->|Yes| L["Bounded retry with backoff and jitter"]
    H -->|No| M["Fix configuration or credentials"]
    I -->|Schema / permissions| M
    I -->|Resources| N["Reduce load and inspect backend"]
    J --> O["Verify final state"]
    K --> O
    L --> O
    M --> O
    N --> O
~~~

Always verify state after recovery actions. A successful retry does not prove a batch is complete; reconcile IDs and manifests. A successful ping does not prove that a Redis Search index or PostgreSQL vector query is working.

## 17. Error Handling Design Checklist

Before putting ingestion and retrieval into production, verify:

1. Each stage has a clear name and start/end logs.
2. Provider, network, data, and `VectorStore` errors have distinct categories.
3. Authentication, permission, quota, input, schema, and dimension errors are not blindly retried.
4. Retries are bounded with backoff, jitter, and respect `Retry-After`.
5. Write operations use stable IDs and post-timeout verification rules.
6. Batches track success/failure at the chunk level.
7. Manifests persist state to resume after failures.
8. Invalid sources or chunks are quarantined.
9. Circuit breakers, rate limiters, and bulkheads are placed at appropriate boundaries.
10. Generations missing required chunks are not published.
11. `SEARCH_FAILURE` is distinct from `SUCCESS_NO_RESULTS`.
12. Logs/traces do not contain credentials or sensitive data.
13. Metrics have controlled cardinality.
14. Test scenarios cover provider, network, data, and backend failures.

## 18. Guidelines for Applying with Spring AI

When classifying and handling errors in embeddings/vector store systems, keep in mind:

1. Identify the stage before choosing a handling strategy.
2. Distinguish `EmbeddingModel` errors from network errors when calling the provider.
3. Distinguish input data errors from `VectorStore` schema or index errors.
4. Classify transient, permanent, configuration, and data-dependent failures.
5. Only retry recoverable errors on operations that can be safely repeated.
6. Use content hashes, stable IDs, and manifests to handle timeouts/partial writes.
7. Do not assume batch `add` is atomic or always an upsert across every backend.
8. Do not convert query errors into empty results.
9. Isolate faulty sources/chunks and limit the impact of failing providers/backends.
10. Track stage, category, latency, retries, and final state using logs, traces, and metrics.

The reliability of a Spring AI system does not depend solely on components working normally. The system must accurately detect where errors occur, preserve recoverable data state, and choose actions matched to the root cause. When errors are classified at the `EmbeddingModel`, network, data, and `VectorStore` boundaries, the pipeline can retry safely, quarantine corrupted data, and maintain consistent retrieval capability.
