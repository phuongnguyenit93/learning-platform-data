# Avoiding the Assumption That Transactions Span Embedding Services and Data Stores

In a RAG ingestion flow, an application typically updates business data, calls `EmbeddingModel` to generate vectors, and writes `Document` objects into `VectorStore`. In code, these operations may sit inside the same Java method, and that method may be annotated with `@Transactional`. However, sharing a single method call does not automatically make them one atomic transaction.

Spring transactions only manage resources enrolled with the selected transaction manager. A JDBC transaction can roll back SQL statements on the same `DataSource`; it cannot undo an HTTP request already sent to an embedding provider, nor can it automatically roll back a write command sent over gRPC to Qdrant or Milvus. When one step succeeds and the next fails, the system can be left in a partial state.

With `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, design ingestion as a stateful, retryable, and reconcilable workflow. The business database holds source state and processing requests; the embedding model and vector store are invoked in separate steps; repeat writes use stable IDs and upsert mechanisms when supported by the backend.

## 1. Why Doesn't a @Transactional Method Create an End-to-End Transaction?

Consider a simple flow:

```java
@Transactional
public void ingest(Document document) {
    documentRepository.save(toEntity(document));
    vectorStore.add(List.of(document));
}
```

`@Transactional` may open a transaction for the database used by `documentRepository`. However, `vectorStore.add(...)` typically performs two distinct tasks:

1. Uses the `EmbeddingModel` configured on the store to generate embeddings from document content.
2. Sends documents, metadata, and vectors to the vector store backend.

The embedding model may call an external API over HTTP or run in-process depending on the implementation. The vector store may use JDBC, Redis, gRPC, HTTP, or a proprietary SDK. These calls are not automatically enlisted into the JDBC transaction merely because they are invoked inside a `@Transactional` method.

```mermaid
flowchart TD
    A[@Transactional method] --> B[Business database]
    A --> C[EmbeddingModel]
    C --> D[Embedding provider / model runtime]
    A --> E[VectorStore]
    E --> F[Vector database]
    B --> G[Local transaction manager]
    G -. manages if same resource .-> B
    G -. does not auto-rollback .-> D
    G -. does not auto-enlist .-> F
```

When the database rolls back, the transaction manager only reverts changes on the resources it manages. An already-processed embedding request is not revoked; API charges, quota usage, or provider logs may already exist. An external vector database may already have written the document successfully even though the business database rolled back.

## 2. What Scope Does @Transactional Actually Manage?

In Spring Framework, `@Transactional` is enforced via proxies/AOP and an appropriate `TransactionManager`. For imperative transactions, the manager is typically `PlatformTransactionManager`; for reactive pipelines, it is `ReactiveTransactionManager`.

A transaction manager manages resources it knows how to enlist and coordinate. For example:

| Resource | Typical Transaction Manager | Can Roll Back with Local JDBC Transaction? |
|---|---|---|
| JPA repository using the same `DataSource`/transaction manager | `JpaTransactionManager` or equivalent configuration | Yes, within the managed resource and same transaction |
| `JdbcTemplate` using the same `DataSource` as `DataSourceTransactionManager` | `DataSourceTransactionManager` | Yes; `JdbcTemplate` acquires connections via Spring's transaction-aware mechanism |
| `PgVectorStore` using the same Spring-managed JDBC `DataSource` and transaction manager | Corresponding JDBC transaction manager | May participate in the local JDBC transaction if the store actually uses the same `DataSource`/connection context |
| `PgVectorStore` using a different `DataSource` | That resource's transaction manager | Does not automatically participate in the business database transaction |
| Qdrant via gRPC client | Qdrant's own client/transaction handling | Not automatically |
| Milvus via gRPC client | Milvus's own client/transaction handling | Not automatically |
| Redis via Redis client | Redis command/protocol | Not automatically |
| Embedding provider over HTTP | No corresponding JDBC transaction manager | No; sent requests cannot be rolled back by JDBC |

### 2.1. Local Transactions Only Cover Their Corresponding Resource

`DataSourceTransactionManager` manages a single JDBC `DataSource`. When code uses `JdbcTemplate` or Spring transaction-aware APIs against that exact `DataSource`, operations can share the connection bound to the active transaction. A JDBC transaction never automatically covers a connection to another database or a networked service.

Therefore, with `PgVectorStore`, there can be a special case: if the vector store is configured with the exact same Spring-managed `DataSource` and transaction manager as the business repository, vector write SQL statements may join the local JDBC transaction. Verify actual bean creation and `DataSource` wiring. Even then, an `EmbeddingModel` request still cannot be rolled back.

For Qdrant, Milvus, Redis, or external vector services, treat write operations as calls to an independent resource unless the system has a specific, documented, and fully configured distributed transaction mechanism.

### 2.2. Multiple Transaction Managers Do Not Automatically Form One Joint Transaction

An application can have multiple transaction managers—for example, one for an orders database and another for an analytics database. Selecting a manager via `@Transactional("ordersTransactionManager")` specifies which resource is managed for that method. It does not automatically coordinate the other manager.

Spring Boot supports JTA to coordinate distributed transactions across multiple XA resources when both the environment and participants support XA. However, a standard HTTP embedding API or vector database client does not automatically become an XA participant. Do not treat JTA as a generic way to roll back arbitrary AI calls and vector stores.

### 2.3. Imperative Transactions Are Thread-Bound; Reactive Transactions Follow Reactor Context

With `PlatformTransactionManager`, a transaction is normally bound to the current thread. If code spawns `new Thread(...)`, `CompletableFuture`, `@Async`, or submits work to an executor, the active imperative transaction does not automatically propagate to the new thread.

With `ReactiveTransactionManager`, the transaction context travels with the Reactor context inside the same reactive pipeline rather than relying on `ThreadLocal`. Splitting pipelines or manually calling `subscribe()` mid-flow can lose the context you expect to preserve.

Additionally, in default proxy mode, calling a `@Transactional` method from another method on the same object (self-invocation) bypasses the proxy and does not trigger transaction advice. Place transaction boundaries on separate service beans or use `TransactionTemplate` when explicit control is needed.

## 3. Understanding the Execution Order of Spring AI VectorStore

### 3.1. add() Generates Embeddings Internally

`VectorStore.add(List<Document>)` receives text documents, uses the store's attached `EmbeddingModel` to compute vectors, and stores documents and vectors. Thus, a single `add(...)` call can involve one or more embedding model calls per batching strategy plus one or more backend write operations.

Do not infer that all embedding batches and vector writes form one atomic transaction. A failure in one batch or write can occur after part of the work has already completed.

### 3.2. upsert() Accepts Precomputed Vectors

Since Spring AI 2.1.0, `VectorStore.upsert(List<EmbeddedDocument>)` lets the application compute embeddings itself and send document/vector pairs to the store. `upsert` does not call an embedding model inside the store; it uses the provided vectors and replaces records by ID in implementations that support it.

This separates two phases: model invocation and vector writing. However, `upsert` is not a distributed transaction. API support varies by implementation; the default implementation may throw `UnsupportedOperationException`. A batch call is also not guaranteed to be transactionally atomic: the backend may write part of the batch before returning an error. On stores supporting replace-by-ID, you can retry the entire batch with the same IDs to converge data to the desired state.

| API | Who Generates Embeddings? | Writes Data | What to Verify |
|---|---|---|---|
| `vectorStore.add(documents)` | Store's embedding model | Writes documents and vectors | Model calls and backend writes are separate steps; duplicate-ID behavior depends on backend |
| `vectorStore.upsert(entries)` | Application supplies vectors | Replaces by ID on supporting stores | Not all stores support it; batches may write partially before failing |

Do not rely on `add()` as a universal idempotent contract. When safe retries are needed, verify whether the backend supports `upsert` and test duplicate-ID semantics on the adapter version in use.

## 4. Possible Divergence States

Suppose a system stores document metadata in PostgreSQL and embeddings in Qdrant. An ingestion operation can fail in several ways:

| Failure Point | Business Database | Embedding Provider | Vector Store | Consequence |
|---|---|---|---|---|
| Before calling embedding | May roll back | Not called | Not written | No new embeddings/vectors |
| Provider returns embeddings, vector write fails | DB transaction may roll back or commit depending on flow | Request processed | Unwritten or partially written | Embedding cost may be incurred with no vectors stored |
| Vector store write succeeds, DB commit fails | Rolls back | Processed | Vectors exist | Orphan vectors or missing corresponding source status |
| DB commit succeeds, vector store fails | Source record exists | Possibly processed | Missing vectors | Document is not yet retrievable |
| Vector store write succeeds, job status update fails | Status remains pending | Processed | Vectors exist | Worker retry may write duplicates or re-call embeddings |
| Vector batch partially written then fails | Status may remain pending | Multiple batches may be processed | Only partial chunks exist | Requires controlled retry and per-chunk reconciliation |

The core takeaway is that **rolling back one resource does not reverse side effects already committed in another resource**. Nor does a Java method throwing an exception prove that earlier steps left no persisted side effects.

## 5. Anti-Pattern: Calling Embeddings and Vector Store Inside a Long Transaction

The following example is easy to write but generally unsuitable for production ingestion:

```java
@Service
public class DocumentIngestionService {

    private final SourceDocumentRepository sourceRepository;
    private final VectorStore vectorStore;

    public DocumentIngestionService(
        SourceDocumentRepository sourceRepository,
        VectorStore vectorStore
    ) {
        this.sourceRepository = sourceRepository;
        this.vectorStore = vectorStore;
    }

    @Transactional
    public void ingest(Document document) {
        sourceRepository.save(SourceDocumentEntity.from(document));

        // add() may call the embedding provider before writing to the vector store.
        vectorStore.add(List.of(document));
    }
}
```

Risks:

- The business database transaction stays open while waiting on the network or embedding provider.
- Connections/locks are held longer, increasing timeout, deadlock, and connection pool exhaustion risks.
- If the external vector store succeeds but the database commit fails, vectors remain orphaned.
- If the database commits but the vector store fails, source state and index state diverge.
- Retrying the entire method may invoke embeddings repeatedly, adding cost and creating duplicates depending on the backend.

If `PgVectorStore` shares the exact same `DataSource` as the business transaction, the SQL vector write may participate in the same local JDBC transaction. Yet the embedding request still cannot be rolled back, and calling the provider while holding a transaction open still ties up database resources longer than necessary.

## 6. Decoupling Source Data Transactions from Indexing Work

A more resilient design splits ingestion into stages:

1. In a short transaction, persist source data with `INDEX_PENDING` status and write an outbox event.
2. Commit the transaction. From this point on, the indexing request is durably stored alongside source data.
3. A worker fetches the outbox event in a short transaction and claims the work via a lease or processing state.
4. Outside any transaction, read content, chunk the document, and call `EmbeddingModel`.
5. Write vectors to `VectorStore` using stable IDs and upsert if supported by the backend.
6. In another short transaction, update source status to `INDEXED` and mark the outbox event complete.
7. If any out-of-transaction step fails, record retry/failure state in a dedicated transaction and let workers reprocess it.

```mermaid
flowchart TD
    A[API receives document] --> B[TX 1: save Source + Outbox]
    B --> C[COMMIT]
    C --> D[Worker claims event via short TX]
    D --> E[Read source and chunk]
    E --> F[EmbeddingModel outside transaction]
    F --> G[VectorStore upsert outside transaction]
    G --> H[TX 2: mark INDEXED + COMPLETED]
    F -. error .-> I[TX: schedule retry]
    G -. error or partial write .-> I
    I --> D
```

An outbox does not turn the vector database and business database into one transaction. It guarantees that the indexing request is not lost once the source transaction commits, allowing workers to re-execute non-transactional steps according to a retry policy.

## 7. Writing Source Data and Outbox in the Same Transaction

Example outbox table in PostgreSQL:

```sql
CREATE TABLE document_ingestion_outbox (
    event_id UUID PRIMARY KEY,
    document_id UUID NOT NULL,
    document_version VARCHAR(80) NOT NULL,
    embedding_profile_id VARCHAR(120) NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_until TIMESTAMPTZ,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    UNIQUE (document_id, document_version, embedding_profile_id, event_type)
);

CREATE INDEX document_ingestion_outbox_pending_idx
ON document_ingestion_outbox (next_attempt_at, created_at)
WHERE status IN ('PENDING', 'RETRY');
```

The first transaction saves the source document and indexing request:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentCommandService {

    private final SourceDocumentRepository sourceRepository;
    private final IngestionOutboxRepository outboxRepository;

    public DocumentCommandService(
        SourceDocumentRepository sourceRepository,
        IngestionOutboxRepository outboxRepository
    ) {
        this.sourceRepository = sourceRepository;
        this.outboxRepository = outboxRepository;
    }

    @Transactional
    public UUID submit(CreateDocumentCommand command) {
        SourceDocument source = sourceRepository.save(
            SourceDocument.pending(command)
        );

        outboxRepository.save(
            IngestionOutboxEvent.pending(
                UUID.randomUUID(),
                source.getId(),
                source.getVersion(),
                command.embeddingProfileId(),
                "INDEX_DOCUMENT"
            )
        );

        return source.getId();
    }
}
```

`SourceDocument`, `IngestionOutboxEvent`, and repositories in this example are application types. What matters is that both writes use the same database and transaction manager. If the transaction rolls back, both the source record and the outbox event roll back. If it commits, workers can pick up the request even if the API process terminates before sending any notification.

A dispatcher can poll the outbox table or use CDC/a message relay. If using a message broker, the outbox relay sends the message; never publish directly to a broker mid-transaction before commit assuming the broker will roll back with the database.

## 8. Worker Processing Embeddings and Vector Store Outside Transactions

Workers should keep claim/complete transactions short. Reading files, calling the embedding provider, waiting on rate limits, and writing to the vector database happen outside business database transactions.

```java
import java.util.List;
import java.util.UUID;
import java.util.stream.IntStream;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.BatchingStrategy;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Component;

@Component
public class DocumentIndexWorker {

    private final IngestionStateService stateService;
    private final SourceDocumentReader sourceReader;
    private final DocumentChunker chunker;
    private final EmbeddingModel embeddingModel;
    private final BatchingStrategy batchingStrategy;
    private final VectorStore vectorStore;

    public DocumentIndexWorker(
        IngestionStateService stateService,
        SourceDocumentReader sourceReader,
        DocumentChunker chunker,
        EmbeddingModel embeddingModel,
        BatchingStrategy batchingStrategy,
        VectorStore vectorStore
    ) {
        this.stateService = stateService;
        this.sourceReader = sourceReader;
        this.chunker = chunker;
        this.embeddingModel = embeddingModel;
        this.batchingStrategy = batchingStrategy;
        this.vectorStore = vectorStore;
    }

    public void handle(UUID eventId) {
        // Each stateService method opens a short transaction on a separate bean.
        IngestionClaim claim = stateService.claim(eventId);
        if (claim == null) {
            return; // Event already claimed by another worker or completed.
        }

        try {
            SourceDocument source = sourceReader.load(
                claim.documentId(), claim.documentVersion()
            );

            List<Document> chunks = chunker.split(source);

            // May call a remote provider; outside any DB transaction.
            List<float[]> vectors = embeddingModel.embed(
                chunks, null, batchingStrategy
            );

            List<EmbeddedDocument> entries = IntStream.range(0, chunks.size())
                .mapToObj(i -> new EmbeddedDocument(chunks.get(i), vectors.get(i)))
                .toList();

            // Use only if the current vector store supports upsert.
            vectorStore.upsert(entries);

            stateService.markIndexedAndComplete(
                eventId, claim.documentId(), claim.documentVersion(), chunks.size()
            );
        }
        catch (RuntimeException ex) {
            stateService.scheduleRetry(eventId, ex.getClass().getSimpleName());
            throw ex;
        }
    }
}
```

This skeleton illustrates work boundaries; `IngestionStateService` should be a separate Spring bean with `@Transactional` methods for claiming, completing, and scheduling retries. Placing transactions on a separate bean ensures calls pass through the proxy. Do not annotate the entire `handle(...)` method with `@Transactional`.

The example uses `EmbeddingModel.embed(List<Document>, EmbeddingOptions, BatchingStrategy)` to separate vector generation from vector writing. `EmbeddedDocument` pairs each document with its corresponding vector. `VectorStore.upsert(...)` works only if the implementation supports it; otherwise, design idempotent writes using the backend's native API or an adapter with matching semantics.

## 9. Why Are Stable IDs and Idempotency Needed?

Outboxes and workers normally provide **at-least-once delivery**: the same event may be processed more than once. A worker may crash after the vector store succeeds but before marking the outbox `COMPLETED`. Upon restart, the worker receives the event again and must avoid creating duplicate data.

A stable chunk ID can be derived from deterministic components:

```text
chunk_id = UUID(source_id + source_version + embedding_profile_id + chunking_version + chunk_index)
```

Or use a stable hash of `source_id`, version, chunk content, and embedding profile. Never generate a fresh random ID on each retry if writes are intended to replace prior entries.

Idempotency keys should be kept distinct:

| Key | Purpose |
|---|---|
| `event_id` | Identifies a processing request in the outbox |
| `document_id + version` | Identifies the source version to index |
| `chunk_id` | Identifies a chunk in the vector store |
| `embedding_cache_key` | Reuses vectors for identical content and embedding profile |
| `attempt_id` | Traces a single specific execution attempt |

### 9.1. Preferring Upsert with Replace-by-ID

Spring AI 2.1.0 defines `upsert` with replace-by-ID semantics on supporting stores. If a batch upsert fails, some documents may already have been written before the exception was thrown. Retrying the entire batch with the same IDs is safer when the backend implementation genuinely supports replace-by-ID.

Do not assume `add(...)` shares those same semantics. Duplicate-ID behavior is backend-dependent. Check the adapter and native API, especially when retrying after a timeout where write completion is unknown.

### 9.2. Embedding Requests Can Also Be Repeated

If the provider computes embeddings but the worker loses connectivity before saving the results, a retry may call the provider again. Database transactions cannot refund costs or quotas from the first call.

For workloads with high embedding costs, temporarily persist embedding results or cache them under a key:

```text
embedding_cache_key = hash(
  normalized_text,
  provider,
  model_id,
  model_revision,
  dimensions,
  task_type,
  preprocessing_version
)
```

Reuse vectors only when the entire profile matches. If the model, task type, or preprocessing changes, generate a new cache key. Never store secrets/API keys inside cache keys or metadata.

## 10. State Model and Retries

Instead of a single boolean `indexed`, store enough state for workers and operators to know which step a job reached.

| Status | Meaning | Next Step |
|---|---|---|
| `PENDING` | Source saved, waiting for a worker | Claim job |
| `PROCESSING` | Worker claimed via lease | Read source, chunk, and embed |
| `EMBEDDED` | Vectors generated or loaded from cache | Write to vector store |
| `VECTOR_WRITTEN` | Vector store confirmed write | Update business status |
| `INDEXED` | All chunks of version ready | Allow retrieval to use this version |
| `RETRY` | Retryable failure occurred | Wait until `next_attempt_at` |
| `FAILED` | Unrecoverable error or retry policy exhausted | Requires operational handling |
| `DELETE_PENDING` | Index deletion requested for source | Delete vectors by ID/filter |
| `DELETED` | Version's vectors confirmed deleted | End lifecycle |

Workers need leases or atomic claim mechanisms so multiple instances do not unintentionally process the same event concurrently. Time-bounded leases allow reclaiming work if a worker crashes mid-flight. Every lease renewal or reclaim should verify source state and version.

Retries should separate transient errors from permanent errors:

- **Retryable:** network timeouts, HTTP 429, temporary service errors, database connection resets, vector store unavailable.
- **Requires configuration/data fix:** wrong dimensions, invalid metadata, document exceeds token limits, schema/index mismatch, access denied.
- **Do not retry indefinitely:** unfixable data errors, deleted documents or obsolete versions, unavailable models.

Apply exponential backoff with jitter, cap retry counts, and store `last_error`, `attempts`, and `next_attempt_at`. For errors requiring operator intervention, route to `FAILED` or a dead-letter queue with a replay mechanism once the root cause is fixed.

## 11. Document Updates and Deletions Are Also Multi-Step Workflows

### 11.1. Replacing a Document Version

Do not overwrite source content, delete old vectors, and create new vectors inside a single assumed cross-system transaction.

A safe strategy is versioning:

1. Save the new version in `INDEX_PENDING` status and emit an outbox event.
2. Chunk, embed, and write vectors for the new version with versioned IDs.
3. Verify chunk counts and retrievability of the new version.
4. In a short source transaction, switch `active_version` to the new version.
5. Emit an outbox event to delete vectors of the old version.
6. A worker deletes old vectors and marks `DELETED` upon completion.

During transition, queries must filter by `active_version` or active state so old and new versions are not mixed. If the system cannot tolerate stale results, verify state/version before passing documents as context to the LLM.

### 11.2. Deleting Documents

When a user requests deletion, the source transaction should record a tombstone or `DELETE_PENDING` status alongside a delete outbox event. Workers delete vectors by `chunk_id` list or a strictly scoped metadata filter. Once the backend confirms completion per its semantics, the worker updates status to `DELETED`.

Do not mark deletion complete merely upon sending a delete command if the backend processes deletes asynchronously or only returns an acknowledgment. Understand whether the backend API requires polling an operation, specifying a consistency level, or verifying via query.

While deletion is pending, the query path must exclude tombstoned documents or inactive versions. That prevents stale data from surfacing in RAG merely because vector deletion has not yet finished.

## 12. Compensation and Sagas When One Step Succeeds

Without distributed transactions, model ingestion as a saga/process manager. Each step has a success/failure state and corresponding forward or compensating actions.

| Succeeded Step | Failing Subsequent Step | Recovery Action |
|---|---|---|
| Save source + outbox | Worker has not run | Outbox retains work for execution |
| Embedding provider creates vectors | Vector write fails | Retry write; if vectors were not saved, re-call model or read from cache |
| Partial vector batch write | Remaining batch fails | Retry full batch with stable IDs if replace-by-ID upsert is supported; otherwise reconcile per chunk |
| Vector write succeeds | DB status update fails | Retry status update; do not mint new IDs; run reconciliation if state is unknown |
| Switch active version | Old version deletion fails | Continue retrying deletion via outbox; queries still filter active version |
| Partial vector deletion | Worker stops | Retry delete by ID/filter; verify remaining data |

Not every side effect has a clean compensation. You cannot "undo" embedding API costs; you can only avoid unnecessary repeat calls via caches or checkpoints. For vector stores, compensation usually means re-upserting accurate content, deleting written chunks, or rebuilding a new generation.

## 13. How Do @TransactionalEventListener and Outbox Differ?

`@TransactionalEventListener` with the default `AFTER_COMMIT` phase ensures the listener runs only after the source transaction commits successfully. It helps separate secondary logic from the main transaction:

```java
@Component
public class DocumentIndexRequestedListener {

    private final IndexJobScheduler scheduler;

    public DocumentIndexRequestedListener(IndexJobScheduler scheduler) {
        this.scheduler = scheduler;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(DocumentSaved event) {
        scheduler.wake(event.documentId(), event.version());
    }
}
```

This listener acts only as a wakeup signal for workers. If the process stops after the transaction commits but before the listener runs, the in-memory event may never execute. Therefore, do not treat `@TransactionalEventListener` alone as a durable queue.

Use a transactional outbox or Spring Modulith's Event Publication Registry. Spring Modulith's registry persists publication records inside the source transaction and marks them complete once the listener succeeds; failed publications can be resubmitted via registry mechanisms. This fits applications already using Spring Modulith that want durable application events.

Note: `AFTER_COMMIT` listeners run after the original transaction has committed. If a listener needs to write additional business data, open a new transaction for that write (for instance via a separate service with `REQUIRES_NEW` where appropriate). Never assume post-commit writes will commit into the original transaction.

## 14. When Should You Consider JTA/XA?

JTA can coordinate multiple XA-capable resources inside a single distributed transaction—such as an XA datasource and an XA messaging resource properly configured with `JtaTransactionManager`.

However, do not choose JTA merely to try forcing an embedding provider and vector store into a single transaction:

- HTTP embedding APIs do not participate in XA prepare/commit/rollback.
- Vector database SDK/gRPC clients normally do not expose XA resources for JTA enlistment.
- Distributed transactions add complexity, timeouts, and operational burden; they still cannot make non-XA side effects rollbackable.
- Ingestion is typically long-running with retries and batching; holding distributed transactions open during model calls degrades resilience.

For most RAG systems, outbox + worker + idempotent upsert + reconciliation is easier to operate. Use JTA only when all participants genuinely support XA, strict atomicity is mandatory, and the operations team can manage a transaction coordinator.

## 15. Testing Failures at Every Transaction Boundary

A test that merely verifies `@Transactional` rolls back a single repository is not enough to test full ingestion. Simulate failures after each side effect:

| Scenario | How to Induce Failure | What to Verify |
|---|---|---|
| Source transaction rollback | Throw exception before commit | Neither source row nor outbox row exists |
| Worker stops after claim | Stop process before embedding | Lease expires and event can be reclaimed |
| Embedding provider timeout | Mock timeout or return 429 | Source remains intact, outbox retries, no long DB transaction held |
| Embedding succeeds, vector write fails | `VectorStore` mock throws exception | Job retries; embedding cost tracked or vector served from cache |
| Vector write succeeds, status update fails | Throw exception when marking complete | Retry creates no duplicates; stable ID/upsert works |
| Batch upsert writes partially | Backend test double writes some entries then throws | Whole batch retries or chunks reconcile per backend semantics |
| Vector deletion succeeds, DB update fails | Error during delete completion step | Delete retry is safe and final state converges |
| Two workers pick up same event | Run concurrently on same event ID | Only one holds a valid lease or both operations are idempotent |
| New version completes, old version not yet deleted | Fail delete worker | Queries return only active version; delete outbox remains pending |

### Verifying Real Transactions

To test JDBC rollbacks, run integration tests against a real database or Testcontainers and verify state from a separate connection after the transaction ends. Do not mock the repository and conclude transactions work.

For external vector stores, inspect backend state after the application throws an exception. This uncovers cases where a method throws after partially writing documents. Test retries using the same IDs and check final record counts.

## 16. Essential Metrics and Logs

Ingestion reliability is not just how often APIs return 200. Measure progress and divergence between sources and the vector index.

| Group | Metrics/Logs to Track |
|---|---|
| Outbox | Counts of `PENDING`, `PROCESSING`, `RETRY`, `FAILED` events; oldest event age; reclaim counts |
| Embedding | Request count, latency, batch size, token usage, provider errors, rate limits, estimated cost |
| Vector store | Succeeded/failed documents/chunks, partial batches, upsert/delete latency, timeouts |
| Source status | Counts of `INDEX_PENDING`, `INDEXED`, `DELETE_PENDING`, `FAILED` documents |
| Consistency | Source chunks missing vectors, orphan vectors, version drift, convergence time |
| Retries | Attempt count, backoff duration, dead-letter count, final failure reasons |
| Resources | DB connection pool active/pending, transaction duration, lock wait, worker concurrency, queue depth |

Logs should include `event_id`, `document_id`, `document_version`, `chunk_id`, `embedding_profile_id`, `attempt_id`, and `vector_store_name` to trace an ingestion end to end. Never log API keys, tokens, or sensitive full document content.

## 17. Reliable Ingestion Design Checklist

- [ ] Identified which transaction manager manages the business database.
- [ ] Verified which resources actually participate in that transaction.
- [ ] Did not assume embedding APIs or vector database clients roll back alongside JDBC transactions.
- [ ] Never hold long transactions open waiting on embedding providers or external vector stores.
- [ ] Source row and outbox event are written in the same local transaction.
- [ ] Workers claim and complete jobs in short transactions.
- [ ] Events and chunks have stable IDs; retries do not mint new IDs.
- [ ] Verified whether `upsert` is supported by the backend/adapter and provides replace-by-ID semantics.
- [ ] Did not assume batch upsert is atomic; partial-write retry/reconciliation is in place.
- [ ] Embedding results are cached/checkpointed if retry cost is significant.
- [ ] States cover `INDEX_PENDING`, `INDEXED`, `RETRY`, `FAILED`, `DELETE_PENDING`, and `DELETED`.
- [ ] Backoff, leases, dead-letter handling, and replay procedures exist.
- [ ] Queries use only active and authorized document versions.
- [ ] Deletions and version replacements go through retryable workflows.
- [ ] Failures tested after each embedding, vector write, and database update step.
- [ ] Reconciliation and metrics detect drift between sources and the vector store.

No single `@Transactional` annotation automatically turns a business database, an embedding provider, and every vector store into one atomic transaction. Confine transactions to the resources actually managed by the transaction manager, persist indexing requests via an outbox, perform embedding/vector writes outside long transactions, and use stable IDs, appropriate upserts, retries, and reconciliation so the system converges to the right state.

## 18. References

- [Spring AI 2.1.0 GA — VectorStore and embeddings](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): Vector store APIs and changes in Spring AI 2.1.0.
- [Spring AI 2.1 — Using Your Own Embeddings](https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/): `add`, `upsert`, replace-by-ID, and notes that batch writes are not guaranteed transactionally atomic.
- [Spring AI — EmbeddingModel API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, embedding single documents or batches, and `BatchingStrategy`.
- [Spring AI — VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `add`, `upsert`, delete, and read-only retriever.
- [Spring Framework 7 — Declarative Transaction Implementation](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-decl-explained.html): proxies, transaction managers, imperative/thread-bound, and reactive transaction contexts.
- [Spring Framework 7 — Synchronizing Resources with Transactions](https://docs.spring.io/spring/reference/7.0/data-access/transaction/tx-resource-synchronization.html): `DataSourceTransactionManager`, `JdbcTemplate`, `DataSourceUtils`, and resource synchronization.
- [Spring Framework 7 — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/7.0/data-access/transaction/event.html): `@TransactionalEventListener` and transaction phases.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): Event Publication Registry, persisting publications in transactions, and retrying incomplete publications.
- [Spring Boot 4.2 — Distributed Transactions with JTA](https://docs.spring.io/spring-boot/reference/io/jta.html): `JtaTransactionManager` and XA resources.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): writing outbox in source transaction, relay, duplicate delivery, and idempotent consumers.
