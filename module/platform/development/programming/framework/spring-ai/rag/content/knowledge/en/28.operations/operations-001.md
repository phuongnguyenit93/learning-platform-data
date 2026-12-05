# Separating the Data Ingestion Pipeline from the Query-Serving Path

A RAG system typically has two types of workloads with very different load characteristics. Document ingestion requires reading files, parsing/OCR, normalizing, chunking, generating embeddings, and writing to the vector store. Query serving requires authenticating users, fast retrieval, building context, and calling the chat model within a short time. If ingestion is performed directly inside a user request, a large PDF file or a sync batch of thousands of documents can consume CPU, memory, database connections, and embedding quotas, slowing down even ordinary queries.

In production operations, separate ingestion into a background process with its own queue and job state; query-serving continues serving from a published index generation. The two processes may share a vector store or metadata store, but they have separate lifecycles, permissions, scaling capabilities, and failure policies. This boundary helps control load, retries, and new index rollouts without disrupting the query-serving path.

## 1. Goals and Expected Outcomes

After this lesson, you will be able to design a Spring AI RAG system in which:

- The document intake API only authenticates the request, stores the source, and creates an ingestion job.
- Background workers read, parse, chunk, embed, and write data into an unpublished index area.
- Jobs have state, retries, idempotency keys, and dead-letter handling.
- An index is only served after it completes and passes minimum quality checks.
- Query-serving reads an active generation, applies tenant/ACL filters, and does not depend on a running ingestion worker.
- Updating or revoking a document leaves no window during which users can continue reading content they no longer have permission to access.

The operational goal is to keep the query path's response time stable when ingestion load increases, while ensuring new data is published through an observable and recoverable workflow.

## 2. Looking at the Two Processing Paths

The **ingestion path** processes input data and can take from a few seconds to many minutes. This workload suits queues, worker pools, and controlled retries.

The **query-serving path** handles interactive requests and requires low latency. It only reads sources that have been indexed and published, without parsing files or waiting for embeddings of new documents.

```mermaid
flowchart LR
    subgraph Ingestion["Ingestion path - background process"]
        A[Upload / Connector / CDC] --> B[Source validation API]
        B --> C[(Source metadata + Outbox)]
        C --> D[Message broker]
        D --> E[Ingestion worker]
        E --> F[Reader / Parser / OCR]
        F --> G[Normalize / Chunk]
        G --> H[Embedding]
        H --> I[(Staging vector index)]
        I --> J[Validate / Publish generation]
        J --> K[(Active index pointer)]
    end
    subgraph Serving["Query-serving path - interactive process"]
        L[Question API] --> M[Authenticate / Authorize]
        M --> N[Resolve active generation]
        N --> O[Retriever + ACL filter]
        O --> P[Context + Chat model]
        P --> Q[Answer + Citation]
    end
    K --> N
    I -. read only after publish .-> O
```

Both paths may share a vector database cluster, but staging data must be separated from published data via collection/namespace or generation metadata. Do not let query-serving find partially written chunks.

## 3. Why Not Run Ingestion Inside a Q&A Request?

Suppose an API receives a question while also checking for new documents, then parses, chunks, and embeds the documents before retrieving. That request would have to wait for I/O and embedding model steps, while competing for resources with other requests.

| Task | Load characteristics | Impact if placed on the query path |
|---|---|---|
| Parse PDF/DOCX/HTML | CPU and memory can spike | Increases GC, thread contention, and latency |
| OCR | CPU/GPU, unpredictable duration | Keeps requests open for a long time |
| Chunking | CPU and object allocation | Resource contention with requests |
| Embedding batch | Network, provider quota, and cost | Exhausts connections or hits rate limits |
| Vector store writes | I/O and index maintenance | Read/write contention, reduces throughput |
| Reindex entire corpus | Prolonged, potentially massive load | Slows queries or destabilizes the index |

Separating processes allows scaling workers according to backlog and scaling the query service according to question traffic. When the embedding provider rate-limits requests, workers can reduce concurrency and retry; query-serving still serves from the current generation.

## 4. Defining Responsibilities Across Components

| Component | Primary responsibility | Should not handle |
|---|---|---|
| Document API | Authenticate uploader, validate metadata, save source record, create job | Parse/OCR and wait for embedding to finish |
| Outbox relay | Forward committed events to the broker | Decide which content is retrieved |
| Message broker | Store and distribute jobs, throttle consumers | Replace the source of truth or ACL service |
| Ingestion worker | Read source, parse, chunk, embed, write staging index | Serve interactive questions |
| Index publisher | Validate generation and switch active pointer | Allow publishing when data is incomplete |
| Query-serving API | Authenticate, retrieve active generation, build context, call model | Parse files or wait for ingestion |
| Metadata/authorization service | Manage tenant, owner, version, ACL, and source status | Trust client-supplied or document self-declared metadata |

These components can be deployed as two independent Spring Boot applications or two deployment profiles running separate processes. Regardless of packaging, ingestion and serving need separate resource limits, health checks, and service account permissions.

## 5. Designing the Ingestion Job Contract

A message should describe a repeatable and reprocessable unit of work. There is no need to send the entire file content through the broker; typically only the source identifier and version are sent so the worker can fetch data from an authorized source store.

Example event:

```json
{
  "eventId": "evt-7f91",
  "eventType": "DOCUMENT_VERSION_READY",
  "tenantId": "tenant-a",
  "sourceId": "runbook-deployment",
  "sourceVersion": "v12",
  "contentHash": "sha256:example-hash",
  "storageRef": "object://knowledge/tenant-a/runbook-deployment/v12",
  "requestedAt": "2026-11-28T10:00:00Z",
  "schemaVersion": 1
}
```

Fields that must be verified:

- `eventId` identifies the event so the consumer can detect duplicate deliveries.
- `tenantId`, `sourceId`, and `sourceVersion` are generated from verified metadata.
- `contentHash` confirms the content downloaded by the worker matches the requested version.
- `storageRef` is an internal reference, not an arbitrary user-supplied URL.
- `schemaVersion` allows controlled upgrades of the message contract.

Do not include credentials, access tokens, sensitive content, or full documents in the message unless necessary. The worker fetches files using a service identity with read access to the proper source/tenant and verifies the hash before processing.

## 6. Avoiding Lost Events with a Transactional Outbox

A common bug occurs when the API saves a source record to the database and then sends a message to the broker as two independent operations. If the database commit succeeds but publishing fails, the document exists yet is never ingested. If publishing succeeds and the database transaction rolls back, the worker may receive an event pointing to a nonexistent source.

A transactional outbox writes the source state and outbox event in the same database transaction. A separate relay reads committed outbox rows and publishes them to the broker. The relay may publish duplicates if it crashes after the broker receives the message but before marking the row as sent; therefore, the consumer must still be idempotent.

```java
@Service
class DocumentRegistrationService {

    private final SourceRepository sources;
    private final OutboxRepository outbox;

    DocumentRegistrationService(
            SourceRepository sources,
            OutboxRepository outbox) {
        this.sources = sources;
        this.outbox = outbox;
    }

    @Transactional
    SourceVersion register(
            AuthenticatedPrincipal principal,
            UploadCommand command) {

        AuthorizedUpload upload =
            validateAndAuthorize(principal, command);

        SourceVersion version = sources.saveNewVersion(
            upload.tenantId(),
            upload.sourceId(),
            upload.storageRef(),
            upload.contentHash()
        );

        outbox.append(
            DocumentVersionReady.from(version)
        );

        return version;
    }
}
```

`SourceRepository`, `OutboxRepository`, `AuthenticatedPrincipal`, and `DocumentVersionReady` are application abstractions. The example only illustrates the transaction boundary: the source version and outbox event either commit together or roll back together. Object storage uploads usually do not participate in the database transaction; upload to a temporary area, verify the hash before registering the version, or run an orphan object cleanup process.

The relay should mark an event as published after broker confirmation. Monitor the age of unpublished outbox rows to detect a stalled relay or a broker not accepting messages.

## 7. Building the Ingestion Worker with Independent Steps

The worker executes the pipeline:

1. Receive the event and validate schema, tenant, and source version.
2. Read job state to determine whether the version has already been processed.
3. Download content from storage using a service identity.
4. Verify the content hash and file type.
5. Use Spring AI `DocumentReader`/ETL pipeline to parse into `Document`s.
6. Normalize content and attach server-verified provenance/ACL metadata.
7. Use `TokenTextSplitter` or an appropriate transformer to split into chunks.
8. Generate embeddings in batches and write to the staging vector index.
9. Verify chunk count, metadata, embedding errors, and retrievability.
10. Publish the generation or source version once all required checks pass.
11. Record job completion state and acknowledge the message.

An illustrative processing service:

```java
@Component
class DocumentIngestionWorker {

    private final SourceLoader sourceLoader;
    private final DocumentPipeline documentPipeline;
    private final StagingIndexWriter stagingIndex;
    private final IngestionJobRepository jobs;
    private final IndexPublisher publisher;

    void process(DocumentVersionReady event) {
        if (!jobs.claimIfNotCompleted(event.eventId())) {
            return; // Event already processed or currently held by another worker.
        }

        try {
            SourcePayload payload = sourceLoader.load(
                event.tenantId(),
                event.storageRef()
            );
            verifyHash(payload, event.contentHash());

            List<Document> documents =
                documentPipeline.readNormalizeAndChunk(payload);

            List<Document> versionedChunks =
                attachTrustedMetadata(documents, event);

            stagingIndex.write(
                event.tenantId(),
                event.sourceId(),
                event.sourceVersion(),
                versionedChunks
            );

            validateStagedVersion(event, versionedChunks);
            publisher.publishSourceVersion(event);
            jobs.markCompleted(event.eventId());
        }
        catch (RetryableIngestionException ex) {
            jobs.markRetryableFailure(event.eventId(), ex);
            throw ex;
        }
        catch (Exception ex) {
            jobs.markFailed(event.eventId(), ex);
            throw ex;
        }
    }
}
```

This is an architectural skeleton; the repositories, loader, writer, and publisher are application components. You need to implement a transaction/job lease so two consumers do not process the same event concurrently, and distinguish transient errors from unrecoverable data errors. Only mark a job as completed after publishing has been confirmed.

## 8. Using Spring AI in the Ingestion Pipeline

Spring AI provides abstractions for reading, transforming, and writing documents:

| Abstraction | Role in the worker |
|---|---|
| `DocumentReader` | Read a source and produce a list of `Document`s |
| `DocumentTransformer` | Normalize, filter, enrich metadata, or split |
| `TokenTextSplitter` | Split text into chunks by token/size limits |
| `EmbeddingModel` | Generate vectors for chunk content |
| `VectorStore` | Write and retrieve vectors along with metadata |
| ETL pipeline | Connect reader, transformer, and writer into a processing flow |

Example illustrating how to wire reader, splitter, and vector store:

```java
List<Document> sourceDocuments = documentReader.get();

List<Document> chunks = tokenTextSplitter.apply(sourceDocuments);

List<Document> trustedChunks = chunks.stream()
    .map(chunk -> withVerifiedMetadata(
        chunk,
        tenantId,
        sourceId,
        sourceVersion,
        contentHash
    ))
    .toList();

stagingVectorStore.add(trustedChunks);
```

The snippet shows the processing order; `documentReader`, `tokenTextSplitter`, and `stagingVectorStore` are configured inside the ingestion worker. Tenant/source/version metadata must come from the verified event and registry, not from text or self-declared metadata inside the uploaded file.

`VectorStore.add(...)` is the standard document write operation in Spring AI. Collection naming, namespaces, upserts, deletes, and filters differ by vector store adapter. Do not assume all backends support transactions or alias swaps the same way; encapsulate those differences inside `StagingIndexWriter` and `IndexPublisher`.

## 9. Idempotency: Reprocessing Without Duplicating Data

Message brokers typically provide at-least-once delivery. A consumer can receive an event again when acknowledgement fails, a worker restarts, or the broker redelivers. Therefore, the pipeline must be idempotent.

A stable chunk ID can be generated from:

`tenantId + sourceId + sourceVersion + chunkOrdinal + chunkContentHash + chunkerVersion`.

With the same input and pipeline version, the worker generates the same chunk IDs. On retry, the writer writes the same IDs using the backend's upsert semantics or checks for existence before writing. Do not generate a new random UUID on each retry if doing so causes duplicate chunks.

| Component | Idempotency mechanism |
|---|---|
| Event consumer | Unique constraint on `eventId` or job key |
| Source version | Unique `(tenantId, sourceId, sourceVersion)` |
| Chunk | Deterministic ID based on source/version/chunk/pipeline |
| Embedding | Cache/fingerprint by content and embedding model version |
| Publish | Compare-and-set active generation or source version |
| Cleanup | Repeatable delete by source/version/generation |

Do not rely solely on an in-memory `processed=true` flag in the worker. Job state must be persisted durably and have a lease/heartbeat so another worker can take over if a process dies.

## 10. Writing to a Staging Index and Atomic Publishing

If writing directly to the serving index, queries may see part of a new document while the remaining chunks have not yet been written. For document updates, queries might even mix chunks from old and new versions.

A safe approach is using generations:

1. The worker writes all chunks of the source version into a staging namespace or a new generation.
2. Validate chunk count, metadata, vector dimensions, and a set of smoke-test queries.
3. Record the version status as `READY`.
4. The publisher updates the active pointer in the metadata database using compare-and-set.
5. Query-serving reads the active generation and filters retrieval by that generation.
6. The old generation is retained for a rollback/retention period before cleanup.

```mermaid
flowchart TD
    A[Active generation G41] --> Q[Query-serving reads G41]
    B[Worker writes G42 staging] --> C[Validate G42]
    C --> D{Validation pass?}
    D -->|No| E[Keep G41, mark G42 failed]
    D -->|Yes| F[Atomic switch active pointer to G42]
    F --> R[New query-serving requests read G42]
    R --> G[Keep G41 during rollback window]
    G --> H[Cleanup G41 after retention expires]
```

If the vector store supports collection aliases or namespace swaps, that mechanism can be used. Otherwise, the active pointer in the metadata database is the source of truth deciding which generation is queried. Ensure pointer updates are atomic and each query request reads the pointer once and uses it consistently across the entire query.

Do not publish simply because a worker finished writing one batch. A generation is only ready when the entire expected manifest is complete and all required checks pass.

## 11. Per-Document Updates and Document Revocation

For a large corpus, not every update requires rebuilding the entire index. You can version each source individually:

- Create a new source version and index its chunks into the new version's area.
- Validate and then switch `activeSourceVersion` for that source.
- Query filters only accept the active version of each source.
- Clean up the old version after a rollback window.

However, if queries require a consistent snapshot across the entire corpus, collection-level generations are easier to control. Choose the strategy based on freshness requirements and data scale.

When a document is revoked or its ACL is narrowed, access must be blocked immediately at the metadata/authorization layer. Do not wait for the worker to finish deleting old vectors before revoking access. Query-serving must apply current source status and ACLs in the filter or check authorization before hydrating context. Afterward, a worker runs asynchronous cleanup to delete unused chunks/vectors.

For deleted documents, a tombstone/deny record can be written in the control plane as soon as the deletion request is accepted. The query path must exclude tombstoned sources even when the vector store has not yet finished physical deletion.

## 12. Query-Serving Path Reads Only Published Indexes

The query-serving API does not need to know which document a worker is currently parsing. It needs to:

1. Authenticate the principal and tenant.
2. Fetch the active generation/source version from the control plane.
3. Build server-side tenant, ACL, status, and generation filters.
4. Retrieve topK candidates from the vector store.
5. Re-verify permissions and source status before placing content into the context.
6. Call the chat model and generate citations from verified source references.

Example:

```java
public List<Document> retrieveForQuestion(
        AuthenticatedPrincipal principal,
        String query) {

    ServingSnapshot snapshot =
        indexCatalog.currentSnapshot(principal.tenantId());

    Filter.Expression filter = authorizationPolicy
        .buildRetrievalFilter(principal, snapshot);

    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(8)
        .filterExpression(filter)
        .build();

    List<Document> candidates =
        servingVectorStore.similaritySearch(request);

    return sourceAuthorizer.retainReadableCurrentVersions(
        principal,
        snapshot,
        candidates
    );
}
```

`IndexCatalog`, `ServingSnapshot`, `AuthorizationPolicy`, and `SourceAuthorizer` are application abstractions. The filter must include the active generation/version along with tenant/ACL permissions. `SourceAuthorizer` is the final check layer to exclude revoked or tombstoned sources before context is built.

If the active pointer changes between two requests, an in-flight request still uses the snapshot read at its start. This provides consistent behavior within a single request. If policy requires emergency revocation to take effect even for in-flight requests, perform a final status check before returning data.

## 13. Retries, Backoff, and Dead-Letter Queues

Not every ingestion error should be retried. Classifying errors helps workers avoid infinite loops:

| Error category | Examples | Handling |
|---|---|---|
| Transient | Object storage timeout, HTTP 429, vector store unavailable | Retry with exponential backoff and jitter |
| Fixable by configuration | Wrong embedding model name, schema not ready | Stop job, alert, and fix configuration |
| Invalid data | Corrupted file, unsupported MIME, hash mismatch | Mark rejected/failed, do not retry continuously |
| Limit exceeded | File too large, abnormal archive expansion | Reject or route to specialized processing |
| Code/serialization bug | Parser bug or incompatible event schema | DLQ, retain payload and trace for investigation |

Retries should have a maximum attempt count, exponential backoff, jitter, and distinguish HTTP 429/5xx from unrecoverable 4xx errors. When retries are exhausted, move the message to a dead-letter queue (DLQ) with a reason code and event ID. Do not log full sensitive document content in DLQ logs.

A DLQ needs an operational procedure: inspect the reason, fix data/configuration, confirm the source version is still valid, and replay via event/job ID in a controlled manner. Replay must preserve idempotency so chunks are not duplicated.

## 14. Backpressure and Ingestion Load Throttling

Queues absorb bursts but do not infinitely increase processing capacity. If the job intake rate exceeds the worker completion rate, the backlog grows and new data becomes increasingly stale.

Throttling knobs:

- Limit the number of workers and per-worker concurrency.
- Limit batch size sent to the embedding provider.
- Use rate limiters per provider/model and tenant quotas.
- Limit file size, page count, chunk count, and total tokens.
- Pause or reduce consumer concurrency when the vector store is overloaded.
- Prioritize jobs by source type or SLA while avoiding starvation.
- Use separate queues for heavy OCR/reindexing if resource profiles differ.

Key metrics to monitor include queue depth, oldest message age, ingestion throughput, embedding rate-limit count, worker utilization, retry rate, and time from source update to publish. Only scale up workers when the bottleneck is in the workers; if the provider is already rate-limiting, increasing concurrency only causes more failures.

## 15. Independent Scaling and Deployment

Ingestion workers and query-serving have different resource profiles:

| Attribute | Ingestion worker | Query-serving |
|---|---|---|
| Scaling signal | Queue lag, job throughput | Request rate, p95/p99 latency |
| CPU/memory | Parse/OCR/chunking can be heavy | Usually prioritizes latency and connections |
| Network | Object storage, embedding API, vector write | Vector read, chat model API |
| Failure tolerance | Can retry and process slowly | Requires timeouts and fast failure responses |
| Deployment | Rolling worker pool, job schema compatibility | Rolling API instances, backward-compatible index reads |
| Credentials | Read source, write staging index, authorized publish | Read active index, read ACL, call chat model |

Use least-privilege service accounts. Workers need permission to read sources and write staging; only the publisher or an authorized role may update the active pointer. Query-serving only needs to read the active index and permission metadata. Do not grant query-serving vector write/delete permissions unless required by business logic.

Readiness of query-serving should be based on its ability to serve from the active index and required dependencies. Do not mark the query API unhealthy just because the ingestion queue has a backlog; as long as the active generation is healthy, questions can continue being served while new data waits.

## 16. Consistency and Time-to-Appearance of New Data

Separating ingestion introduces a delay between when a document is registered and when queries can find it. This is intentional eventual consistency; status must be communicated clearly.

A job state machine may include:

| Status | Meaning |
|---|---|
| `RECEIVED` | API has received the request |
| `QUEUED` | Event has been written to outbox and is awaiting broker/worker |
| `PROCESSING` | Worker is reading, parsing, or embedding |
| `STAGED` | Chunks have been written to the staging area |
| `VALIDATING` | Generation/source version is being validated |
| `PUBLISHED` | Query-serving can retrieve the new version |
| `RETRYING` | Transient failure, waiting for retry |
| `FAILED` | Job stopped due to an unrecoverable error |
| `REJECTED` | Data failed policy or validation checks |

The upload API can return `202 Accepted` along with a job ID. Clients track status through a dedicated endpoint. Do not report "ready for search" when upload or staging write alone has completed.

If the business requires read-your-write semantics, the API can wait for `PUBLISHED` status for a short timeout and return the result; if the timeout expires, return an in-progress status so the client can continue polling. Do not keep an HTTP request open throughout OCR/embedding.

## 17. Securing the Ingestion and Serving Boundary

Process separation helps limit privileges but does not guarantee security on its own. Protect the following:

- Verify the uploader and tenant in the API before creating a source record.
- Workers download files via internal storage references; never fetch arbitrary URLs from events.
- Run parsers/OCR in a sandbox with CPU, memory, time, and network egress limits.
- Validate MIME types, file signatures, archive expansion, content hashes, and sizes.
- Attach tenant, ACL, source version, and status from verified metadata to every chunk.
- Query-serving always builds permission filters from the current principal.
- Do not trust in-document metadata such as `tenant_id`, `approved`, or `is_public`.
- Block quarantined/tombstoned sources before hydrating context.
- Do not log raw documents, tokens, or credentials in job events or traces.

Workers may process malicious content or prompt injections inside documents. Content scanning and classification should happen before publishing; indexed documents must still be treated as untrusted data when placed into prompts.

## 18. Operational Testing

Create integration tests with a mock or containerized broker, database, and test vector store. Scenarios to cover:

| Scenario | Outcome to verify |
|---|---|
| API commits source and outbox | Exactly one logical event is relayed |
| Broker delivers duplicate | Consumer does not create duplicate chunks |
| Worker crashes after writing partial chunks | Retry resumes the same version with deterministic IDs |
| Embedding provider returns 429 | Backoff, concurrency reduction, no lost jobs |
| Corrupted file or hash mismatch | Job rejected/failed, not published |
| Worker writes staging successfully but validation fails | Active generation remains unchanged |
| Publish pointer update fails | Queries still read the old generation |
| Publish succeeds | New requests use the new generation |
| ACL revoked before cleanup finishes | Query filter/authorization blocks the source immediately |
| Queries run while ingestion backlog grows | Serving latency is not dominated by parse/OCR |
| DLQ replay | Job can rerun without duplicating data |
| Broker or worker stops | Outbox/backlog is observed and processed after recovery |

### Idempotency Check

Send the same event twice and verify that the chunk count in staging does not increase after the second processing run. If using a vector store without upsert support, verify that the writer detects and skips existing deterministic IDs or deletes the staging version before rewriting.

### Path Isolation Check

Generate heavy ingestion load in a test environment and send concurrent queries. Compare query-serving p95/p99 latency, error rate, and connection pool metrics against a baseline. The query API must not invoke readers, splitters, or embedding models for new documents on the request path.

## 19. Observability and Alerting

Track each stage to know where backlogs accumulate:

| Metric | Purpose |
|---|---|
| `ingestion_queue_depth` | Number of waiting jobs |
| `ingestion_oldest_message_age` | Age of the oldest message |
| `ingestion_jobs_received_total` | Job intake rate |
| `ingestion_jobs_published_total` | Successful publish throughput |
| `ingestion_job_duration` | Processing time by file/source type |
| `ingestion_retry_total` | Retry rate |
| `ingestion_dlq_total` | Number of jobs sent to DLQ |
| `embedding_rate_limit_total` | Degree of provider throttling |
| `staging_validation_failure_total` | Generations/source versions failing validation |
| `index_publish_lag` | Time from source registration to publish |
| `active_index_generation` | Generation currently serving |
| `query_serving_latency` | Query path p50/p95/p99 |
| `query_serving_error_rate` | Error rate of the serving path |

Separate ingestion and serving dashboards while linking them via trace/job IDs in a controlled manner. Do not use tenant ID, source title, or raw query as high-cardinality metric labels. Alerts should focus on oldest message age, DLQ growth, publish lag exceeding SLA, active generation unavailability, and rising query latency.

## 20. Common Architectural Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Parsing/embedding inside Q&A requests | Unpredictable latency, request timeouts | Move ingestion to background workers |
| Sending event before source transaction commits | Worker reads a nonexistent source | Transactional outbox |
| Consumer assumes at-once delivery | Duplicate chunks/vectors | Idempotency keys and deterministic chunk IDs |
| Writing directly to the active index | Queries see partially updated data | Staging generation and publish pointer |
| Publishing after writing only one batch | Generation missing chunks | Manifest and validation before publishing |
| Waiting for vector deletion to revoke permissions | Revoked content remains retrievable | Immediate tombstone/ACL filter |
| Worker and serving share broad permissions | A bug can write/delete serving data | Separate service accounts and least privilege |
| Scaling up workers during provider rate limits | Retries and costs increase | Rate limiter, backoff, and concurrency control |
| No job state | Users do not know whether documents are ready | Job state machine and status API |
| No DLQ/replay | Bad data clogs the queue or drops jobs | DLQ, reason codes, and replay workflow |
| Query readiness depends on ingestion queue | Serving unnecessarily marked unhealthy | Health check based on active index and serving dependencies |

## 21. Step-by-Step Implementation Workflow

1. Define the source of truth, tenant, owner, source version, and document states.
2. Design the ingestion event containing only necessary metadata/references.
3. Write the source version and outbox event in the same transaction.
4. Configure the broker, retries, DLQ, and consumer concurrency.
5. Build the worker with reader, parser/OCR, normalization, chunker, embedding, and staging writer.
6. Generate deterministic chunk IDs and persistent job state to handle at-least-once delivery.
7. Build validation and a manifest to confirm complete generations/source versions.
8. Publish via an atomic pointer or backend-supported alias/namespace mechanism.
9. Update query-serving to read only the active generation and apply server-side ACL filters.
10. Build a tombstone/deny path to revoke permissions even before vector cleanup completes.
11. Separate deployments, resource limits, service accounts, and scaling signals for the two paths.
12. Test duplicate delivery, worker crashes, provider throttling, publish failures, and queries under ingestion load.
13. Set up dashboards for queue lag, job duration, publish lag, DLQ, and query latency.

## 22. Pre-Production Checklist

- [ ] Query-serving does not parse files, run OCR, or generate embeddings for new documents.
- [ ] Source records and outbox events are committed atomically.
- [ ] Events include schema version, source version, content hash, and verified references.
- [ ] Workers handle at-least-once delivery idempotently.
- [ ] Job state includes leases/heartbeats and supports takeover on worker crash.
- [ ] Parsers/OCR run in a sandbox with resource limits.
- [ ] Every chunk retains tenant, ACL, source ID/version, and provenance.
- [ ] Data is written to staging before publishing.
- [ ] Only validated generations become active.
- [ ] Query-serving uses the active generation consistently within a single request.
- [ ] ACL revocation/tombstones take effect before vector cleanup completes.
- [ ] Retries have backoff/jitter, bounded attempts, and DLQ/replay.
- [ ] Workers and serving have separate permissions, resource limits, and scaling policies.
- [ ] A job status API and SLA exist for publish latency.
- [ ] Dashboards/alerts cover queue lag, publish lag, DLQ, and serving latency.
- [ ] Tests cover duplicate events, partial writes, worker crashes, and serving under ingestion load.

Separating ingestion from query-serving creates a clear operational boundary: workers can process slowly, retry, or scale with backlog; the query API continues reading the published generation with current permissions. Combining outbox, idempotency, staging, atomic publishing, and ACL checks enables controlled data updates without turning document ingestion into a bottleneck for the Q&A experience.

## References

- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Reference — Document Readers and Transformers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [AWS Prescriptive Guidance — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
