# Tracking Failed Documents, Retry Queues, and Resumability

## Why Does Ingestion Need Recovery Mechanisms?

A RAG pipeline does not only run when a user asks a question. The system must also ingest documents from files, object storage, websites, business systems, or internal knowledge bases; extract content; normalize; chunk; generate embeddings; write to a VectorStore; and confirm documents are ready for retrieval. A failure at any step can cause documents to vanish from search results or become only partially indexed.

An ingestion batch can process thousands of documents. If the process stops midway due to a dropped network connection, a provider rate limit, or a server restart, the system needs to know which documents finished, which failed, which steps can resume, and which steps must rerun. Relying solely on logs or re-running the entire batch can create duplicate chunks, overwrite newer versions with stale data, or incur repeated embedding costs.

In the **SPRING_AI_RAG** module, ingestion operations require three capabilities:

- **Failure tracking:** knowing which documents failed, at which step, for what reason, and whether they can auto-retry or need operator intervention.
- **Retry queues:** durably holding jobs needing retry with scheduling, attempt limits, and escalation of persistent failures to quarantine.
- **Resumability:** continuing from a saved checkpoint when execution is interrupted, while ensuring repeated steps never produce corrupt or duplicate data.

These capabilities must be designed together. Retries without idempotency can duplicate data; checkpoints without source version binding can resume onto changed content; error logs without job state do not establish a reliable recovery workflow.

## Distinguishing Document State, Run State, and Queue State

A document can go through multiple processing runs. Therefore, distinguish the document's current state from the state of each ingestion run and the state of queue messages.

- **Document state:** how the document has been discovered, indexed, published, invalidated, or quarantined.
- **Ingestion run/job:** one execution of processing a source version with a specific pipeline version.
- **Queue message:** a signal instructing a worker to execute or retry a job. Messages may be redelivered multiple times, so they are not the sole source of truth for progress.

For example, document policy-42 is already published at version v3. The source updates to v4; the system creates a new ingestion job. The v4 job might retry due to an embedding provider timeout while v3 continues serving queries. Never flip the active document's state to FAILED simply because a newer update job failed.

A state model for each job may include:

| State | Meaning |
|---|---|
| DISCOVERED | Source version needing ingestion has been detected |
| QUEUED | Job is ready and waiting for a worker |
| PROCESSING | Worker holds a lease and is processing |
| RETRY_WAIT | Transient failure; waiting for retry time |
| CHECKPOINTED | Checkpoint saved for a stage or batch |
| READY_TO_PUBLISH | Required chunks have been written and verified |
| COMPLETED | Version has been published successfully |
| FAILED_PERMANENT | Unretryable error per policy |
| QUARANTINED | Job exceeded limits or requires operator review |
| CANCELLED | Job cancelled by request or policy |

You do not necessarily have to store all of these states as separate enum values. Some states can be represented via fields such as next_attempt_at, lease_expires_at, or published_at. What matters is enforced state transitions and a recorded history.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> QUEUED
    QUEUED --> PROCESSING
    PROCESSING --> CHECKPOINTED: stage/batch completed
    CHECKPOINTED --> PROCESSING: resume
    PROCESSING --> READY_TO_PUBLISH: index verified
    READY_TO_PUBLISH --> COMPLETED: publish
    PROCESSING --> RETRY_WAIT: transient error
    RETRY_WAIT --> QUEUED: retry due
    PROCESSING --> FAILED_PERMANENT: non-retryable error
    RETRY_WAIT --> QUARANTINED: limit exceeded
    FAILED_PERMANENT --> QUEUED: controlled replay
    QUARANTINED --> QUEUED: approved for reprocess
    PROCESSING --> CANCELLED: valid cancellation
~~~

A COMPLETED job must never revert to PROCESSING simply because the queue redelivered a duplicate message. Workers must check state and idempotency before executing.

## Designing the Ingestion Job Record

You need durable state storage, typically a business database or metadata store. The queue wakes workers; the database holds authoritative state for coordination, retries, and resumption.

A job record may include:

| Field | Purpose |
|---|---|
| job_id | Unique identifier of the ingestion run |
| source_id | Stable identifier of the original document |
| source_version | Source version or revision |
| content_hash | Hash of fetched content to detect changes |
| pipeline_version | Version of parser, splitter, embedding, and metadata rules |
| tenant_scope | Verified data scope |
| status | Current job status |
| stage | Most recent stage being processed |
| checkpoint | Completed cursor, page, chunk, or batch |
| attempt_count | Number of executions or retries |
| next_attempt_at | Next eligible retry timestamp |
| lease_owner | Worker currently holding processing rights |
| lease_expires_at | Lease expiration timestamp |
| last_error_code | Classified error code |
| last_error_at | Most recent error timestamp |
| index_generation | Index generation being built |
| created_at, updated_at | Timestamps for audit and operations |

Example internal data type:

~~~java
import java.time.Instant;

public record IngestionJob(
        String jobId,
        String sourceId,
        String sourceVersion,
        String contentHash,
        String pipelineVersion,
        String tenantId,
        String status,
        String stage,
        String checkpoint,
        int attemptCount,
        Instant nextAttemptAt,
        String leaseOwner,
        Instant leaseExpiresAt,
        String lastErrorCode,
        Instant lastErrorAt,
        String indexGeneration) {
}
~~~

This is an illustrative application-defined DTO, not a required Spring AI model. Do not put full document content, credentials, tokenized URLs, or raw exceptions into queue messages. Messages typically only need jobId; the worker reads the job and scope from trusted storage.

Also record an event history or a separate attempt table if you need to see how each run started, completed, retried, or failed. Do not merely overwrite last_error_code, because incident investigations require a chronological chain of causes.

## Classifying Errors Before Retrying

Not every error should be retried. Retrying permanent errors only wastes queue capacity and delays proper remediation.

| Error category | Examples | Action |
|---|---|---|
| Transient | Network timeout, connection reset, HTTP 502/503 | Retry with backoff |
| Rate limit | HTTP 429, temporary quota | Respect Retry-After, reduce concurrency |
| Internal overload | Queue or database temporarily unavailable | Bounded retry |
| Eventually consistent source | File not finished syncing, temporary object not yet present | Retry within an appropriate window |
| Content error | Corrupted file, unsupported format, undecodable encoding | Failed permanent or quarantine |
| Configuration error | Wrong parser, wrong model ID, missing config | Stop and alert operations |
| Permission error | No read access to source or invalid tenant scope | Do not retry blindly; resolve authorization |
| Data error | Missing mandatory metadata or invalid schema | Quarantine to fix source or mapping |

Classify by error code and context, not solely by broad exception class. For instance, HTTP 404 may be permanent if a document was deleted, yet transient if the source system has a known synchronization lag. Policies must understand each connector's semantics.

Never retry an authorization error using a broader-privileged service account. Never drop tenant filters on retry. If an error stems from missing permissions, update permissions or confirm valid source access before replaying.

## Retries with Backoff, Jitter, and Limits

Immediate retries after an error can further overload providers or databases. Use exponential backoff to increase wait intervals across attempts, and add jitter so multiple workers do not retry in lockstep.

An illustrative schedule:

| Attempt | Base wait interval |
|---:|---:|
| 1 | 5 seconds |
| 2 | 15 seconds |
| 3 | 45 seconds |
| 4 | 2 minutes |
| 5 | 5 minutes |

Actual values depend on source type, SLAs, and providers. A simple formula:

delay = min(maxDelay, baseDelay × 2^(attempt - 1))

Then apply full jitter between 0 and delay. If the provider returns Retry-After, honor that valid timestamp within policy bounds. Cap total retry duration and attempt count so jobs never spin in infinite loops.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ThreadLocalRandom;

public class RetryPolicy {

    private final Duration baseDelay = Duration.ofSeconds(5);
    private final Duration maxDelay = Duration.ofMinutes(10);
    private final int maxAttempts = 5;

    public boolean canRetry(int completedAttempts) {
        return completedAttempts < maxAttempts;
    }

    public Instant nextAttemptAt(
            int nextAttemptNumber,
            Instant now) {

        long base = baseDelay.toMillis();
        long cap = maxDelay.toMillis();

        int exponent = Math.min(nextAttemptNumber - 1, 20);
        long exponential = Math.min(cap, base * (1L << exponent));
        long jitter = ThreadLocalRandom.current()
                .nextLong(Math.max(1, exponential + 1));

        return now.plusMillis(jitter);
    }
}
~~~

This is an illustrative policy. Production needs overflow checks, Retry-After handling, clock injection for deterministic testing, and per-error-category retry limits. Never block a worker thread with Thread.sleep while waiting; update next_attempt_at and re-enqueue the job when due.

When max attempts are reached, transition the job to QUARANTINED or FAILED_PERMANENT depending on error category. Retain the error code, attempt history, and remediation guidance; do not delete the job from the system.

## Durable Retry Queues and Handling Redelivered Messages

Queues typically have at-least-once semantics: a message can be delivered multiple times if a worker crashes before ACK or the ACK is lost. Consequently, never assume a job runs only once.

A worker should follow this sequence:

1. Receive a message containing jobId.
2. Read job state from the database.
3. Ignore the message if the job is already completed or cancelled.
4. Claim the job atomically and create a lease.
5. Verify scope, source version, and checkpoint.
6. Process a bounded stage or batch.
7. Persist the checkpoint and new state.
8. ACK the message or emit the next message per queue mechanics.

If a worker crashes after writing vectors but before updating the database, the message may be redelivered. Index writes must be idempotent so the next run does not create duplicate chunks. If a worker crashes after updating the job but before ACK, the next worker must read the state and see how far the job progressed.

A queue interface can be defined at the application layer:

~~~java
public interface IngestionQueue {

    void enqueue(String jobId);

    void enqueueAt(String jobId, java.time.Instant availableAt);

    void acknowledge(String messageId);

    void reject(String messageId, boolean requeue);
}
~~~

This is an application-defined abstraction; RabbitMQ, Kafka, SQS, or database-backed queues differ in ACK/visibility-timeout mechanics. Never conflate semantics across backends. For queues with visibility timeouts, workers must extend visibility during long processing; for consumer groups, commit offsets only after job state has been durably saved in proper order.

### Claiming Jobs via Leases

When multiple workers read from the same job pool, atomic claiming is required. A time-bounded lease lets another worker take over if the current worker dies.

~~~java
public record JobLease(
        String jobId,
        String workerId,
        long fencingToken,
        java.time.Instant expiresAt) {
}

public interface IngestionJobRepository {

    JobLease claim(
            String jobId,
            String workerId,
            java.time.Duration leaseDuration);

    void renew(JobLease lease, java.time.Duration leaseDuration);

    void saveCheckpoint(
            JobLease lease,
            String stage,
            String checkpoint);

    void markRetry(
            JobLease lease,
            java.time.Instant nextAttemptAt,
            String errorCode);

    void complete(JobLease lease);
}
~~~

fencingToken is a monotonically increasing number issued by the repository on claim. When an old worker stalls and its lease expires, the new worker receives a higher token. Every state update and publish operation must validate the current token so an old worker cannot overwrite newer results.

Leases must be renewed if work takes longer than the initial duration. If renewal fails, the worker must stop writing results or skip publishing. Checking lease_owner alone is insufficient if an old worker keeps running after the lease was granted to another worker.

## Idempotency When Writing Documents to VectorStore

Retries and resumption are safe only when operations can be re-executed without producing corrupt data. For RAG, common risks are chunking and adding the same document multiple times, or an older job overwriting a newer version.

Define stable identifiers for documents and chunks:

- source_id: original document identifier.
- source_version: revision or content hash of the source version.
- pipeline_version: version of parser, splitter, metadata mapping, and embedding model.
- chunk_id: unique identifier of the chunk within that version.

Example logic:

chunk_id = hash(tenant + source_id + source_version + pipeline_version + chunk_position + chunk_content_hash)

This is an illustrative formula; choose components aligned with update and traceability needs. If the splitter changes, chunk positions may shift; pipeline version prevents treating new chunks as old data. If content is unchanged but the embedding model changes, create a new generation or version to avoid mixing vectors from incompatible embedding spaces.

Spring AI provides Document with ID, text, and metadata, along with VectorStore to add, search, and delete Documents. How backends handle duplicate IDs varies: some upsert, some create new records, and some throw errors. Never assume add always carries upsert semantics. Verify the actual adapter and wrap it in an application-controlled idempotent strategy.

Example normalizing a chunk before writing:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public class ChunkDocumentFactory {

    public Document create(
            String chunkId,
            String text,
            String tenantId,
            String sourceId,
            String sourceVersion,
            String pipelineVersion,
            int chunkIndex) {

        return new Document(
                chunkId,
                text,
                Map.of(
                        "tenant_id", tenantId,
                        "source_id", sourceId,
                        "source_version", sourceVersion,
                        "pipeline_version", pipelineVersion,
                        "chunk_index", chunkIndex
                )
        );
    }
}
~~~

When retrying a batch, use the same chunk ID for the same content and pipeline version. Before writing, check or upsert according to backend semantics. If the backend lacks safe upserts, build a new generation and publish once verified, rather than deleting serving data before the replacement is ready.

Never generate a new random ID on each retry; that turns retries into duplicate ingestion.

## Checkpoints for Resuming from Completed Stages

Checkpoints record progress in enough detail for a worker to continue after an interruption. A checkpoint is meaningful only when bound to a specific source version and pipeline version.

An ingestion pipeline can be divided into stages:

1. FETCH_SOURCE: fetch the source snapshot or revision.
2. EXTRACT: read PDF, HTML, Office, or structured data.
3. NORMALIZE: normalize text and metadata.
4. SPLIT: split Documents into chunks.
5. EMBED: generate vectors for chunk batches.
6. INDEX: write Documents/vectors into VectorStore.
7. VERIFY: confirm written chunk counts and metadata.
8. PUBLISH: switch the new generation to be retrievable.

A checkpoint can be a page number, byte offset, source cursor, chunk index, or batch ID. Do not store merely a string like last_step=EMBED if that stage processes thousands of chunks; you need to know which batches completed and which are in flight.

Example checkpoint:

~~~json
{
  "sourceVersion": "rev-2026-11-28-04",
  "contentHash": "sha256:...",
  "pipelineVersion": "ingestion-v7",
  "stage": "INDEX",
  "completedChunkBatches": [0, 1, 2],
  "nextBatch": 3,
  "indexGeneration": "gen-81"
}
~~~

Checkpoints must be persisted after a batch's side effects have completed and been confirmed. Writing a checkpoint before indexing succeeds can cause resume to skip unwritten data. Writing the index before saving the checkpoint causes a batch to rerun; idempotency handles that case.

When resuming a job, verify:

- Do source version and content hash still match?
- Is the pipeline version identical to the previous run?
- Are the embedding model and vector dimensions still compatible?
- Does the index generation still exist and remain uncleaned?
- Is the current lease/fencing token valid?

If source content changed, do not resume an old checkpoint onto new content. Create a new job/version or rewind to the appropriate stage per policy. If the pipeline version changed, you may need to rerun from extraction, splitting, or embedding depending on what changed; never reuse checkpoints without verifying dependencies.

## Structuring Ingestion into Resumable Batches

Batch processing bounds memory, limits failure blast radius, and creates granular checkpoints. A large document can be split into pages or chunk batches; multiple documents can be processed by partition.

Illustrative high-level orchestrator:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;

public class ResumableIngestionWorker {

    private final SourceLoader sourceLoader;
    private final DocumentProcessor processor;
    private final ChunkStore chunkStore;
    private final IngestionJobRepository jobs;

    public ResumableIngestionWorker(
            SourceLoader sourceLoader,
            DocumentProcessor processor,
            ChunkStore chunkStore,
            IngestionJobRepository jobs) {
        this.sourceLoader = sourceLoader;
        this.processor = processor;
        this.chunkStore = chunkStore;
        this.jobs = jobs;
    }

    public void process(IngestionJob job, JobLease lease) {
        SourceSnapshot source = sourceLoader.load(
                job.sourceId(), job.sourceVersion());

        if (!source.contentHash().equals(job.contentHash())) {
            throw new SourceVersionChangedException(job.sourceId());
        }

        List<Document> chunks = processor.toChunks(
                source, job.pipelineVersion());

        int batchSize = 64;
        int startBatch = checkpointNextBatch(job.checkpoint());

        for (int start = startBatch * batchSize;
             start < chunks.size();
             start += batchSize) {

            int end = Math.min(start + batchSize, chunks.size());
            List<Document> batch = chunks.subList(start, end);

            chunkStore.upsertIdempotently(
                    job.indexGeneration(), batch, lease.fencingToken());

            jobs.saveCheckpoint(
                    lease,
                    "INDEX",
                    checkpointForNextBatch(end / batchSize));
        }
    }

    private int checkpointNextBatch(String checkpoint) {
        return checkpoint == null ? 0 : Integer.parseInt(checkpoint);
    }

    private String checkpointForNextBatch(int nextBatch) {
        return Integer.toString(nextBatch);
    }
}
~~~

SourceLoader, DocumentProcessor, ChunkStore, SourceSnapshot, IngestionJobRepository, JobLease, and the exception are application-defined types. upsertIdempotently expresses the contract required of the adapter; it is not a default Spring AI VectorStore method. In real implementations, chunk generation also needs its own checkpoints if documents are huge, rather than holding the full list in memory.

The code uses startBatch * batchSize for illustration. Production should persist stable batch cursors and explicitly handle the final batch, changing chunk counts, expired leases, and invalid checkpoints. If the splitter is non-deterministic across runs, persist a chunk manifest or ensure the splitter/version is pinned.

## Publishing New Versions Without Losing the Active Version

A job may write some chunks successfully and then fail. If production queries immediately see those chunks, users may receive incomplete context or mixed versions.

A safe strategy uses an **index generation**:

1. Create a new generation for the source version and pipeline version.
2. Write all chunks into the new generation.
3. Verify chunk count, metadata, tenant scope, and index status.
4. In the database, switch the active generation pointer to the new generation.
5. After publishing succeeds, clean up the old generation per retention policy.

Query retrieval reads only the active generation. If the backend does not support transactions spanning both vector store and database, a pointer in the metadata store can decide which generation is allowed in queries. The retrieval adapter must apply the verified generation filter.

Never delete the active generation before the new generation is ready. If updating the publish pointer fails, the new generation stays in staging and can be resumed or cleaned up later. If publishing succeeds but the queue ACK fails, a redelivered worker must see the job is already COMPLETED and avoid publishing again.

The generation strategy must fit the vector store's filter and delete capabilities. If the backend lacks reliable metadata filters or active-pointer swaps, choose an alternative versioning approach; do not assume every VectorStore provides identical transactions or index aliases.

## Managing Failed Documents and Dead-Letter Queues

After maximum retry attempts, jobs should move to quarantine so they do not clog the main queue. A dead-letter queue (DLQ) or quarantine table retains failed messages/jobs along with error codes and attempt histories.

A quarantine record should include:

- Job ID and source ID/version.
- Pipeline version.
- Stage where the error occurred.
- Classified error code.
- Attempt count and error timestamps.
- Redacted diagnostic details.
- Recommended next action.
- Operator or workflow decision to replay, skip, or fix the source.

Do not store raw stack traces containing secrets or document content in the DLQ without controls. Diagnostics must suffice for operations while complying with retention and access policies.

| Action | When to use | Conditions |
|---|---|---|
| Retry now | Transient error resolved | Check dependencies and cap concurrency |
| Replay after fix | Parser, metadata, or config fixed | Create new attempt, preserve prior history |
| Reprocess from stage | Earlier stages remain valid | Verify checkpoints and dependency versions |
| Restart from source | Content or pipeline version changed | Create new generation/job |
| Skip/quarantine | Document unsupported or no longer valid | Document rationale and audit |
| Cancel | Job no longer needed | Verify no impact on published generation |

Never edit database states directly with ad-hoc SQL to push a job past a failed step. Use administrative operations with validation, auditing, and permission checks. Replays must emit traceable events and preserve prior failure history.

## Transactional Outbox to Avoid Losing Work

A failure mode occurs when the application writes a job to the database successfully but fails to send the queue message. Conversely, the message is sent yet the job creation transaction rolls back. A transactional outbox aligns both operations under one database transaction.

Flow:

1. Within a single transaction, create the ingestion job and an outbox event.
2. A publisher reads unsent outbox events and emits messages.
3. Upon broker confirmation, mark the event as sent.
4. If the publisher crashes before marking, the event may be re-emitted; consumers must be idempotent.
5. The job repository remains the authoritative source of state.

An outbox does not turn a queue into exactly-once. It closes the gap of losing events between database and broker; handling duplicates still requires idempotency and atomic job claiming.

For smaller systems, a database-backed queue or job table polling may suffice. Do not introduce a message broker solely for retries if throughput is low and polling meets SLAs. Choose the solution based on throughput, ordering requirements, processing duration, and operational capability.

## Monitoring Failures, Backlogs, and Recoverability

Ingestion dashboards must reflect both current status and trends:

| Metric | Operational meaning |
|---|---|
| ingestion.jobs.pending | Number of waiting jobs |
| ingestion.jobs.processing | Number of jobs with active worker leases |
| ingestion.jobs.retry_wait | Number of jobs waiting for retry |
| ingestion.jobs.quarantined | Number of jobs needing manual intervention |
| ingestion.job.duration | End-to-end processing time |
| ingestion.stage.duration | Per-stage duration |
| ingestion.retry.count | Retry count by error category |
| ingestion.oldest.pending.age | Age of oldest waiting job |
| ingestion.lease.expired | Count of expired leases or lost heartbeats |
| ingestion.resume.success | Rate of jobs successfully resuming from checkpoints |
| ingestion.chunk.write.failure | Failures writing chunks to the index |
| ingestion.publish.failure | Failures activating a generation |

Metrics should carry low-cardinality tags such as stage, source type, error category, and outcome. Never use source ID, job ID, tenant ID, or raw exception text as metric labels. When investigating a specific job, use job ID in controlled logs/traces.

Alerts can be configured for:

- Pending job age exceeding SLA.
- Sudden spike in retry rate at a stage.
- Growing DLQ or critical documents entering quarantine.
- Rising lease expirations, indicating worker crashes or overly slow runs.
- Growing embedding/index write backlog.
- Rising resume failures or jobs forced to restart from scratch.
- Staging generations lingering too long without publishing or cleanup.

Do not alert solely on failed job counts. A parser bug affecting a rare format may affect few jobs yet block critical documents; conversely, a large ingest wave may cause many transient retries while staying within SLA. Combine counts, job age, source tier, and impact severity.

## Runbook for Handling a Failed Document

A runbook helps operators respond consistently:

1. Locate the job by job ID or source ID in an authorized admin interface.
2. Inspect source version, pipeline version, failed stage, and attempt history.
3. Classify the error: transient, content, configuration, permission, or backend.
4. Check the corresponding dependency such as source connector, parser, embedding provider, or VectorStore.
5. Verify the current document still has the expected version and the operator is authorized to view it.
6. Choose retry, replay from checkpoint, restart from source, or quarantine.
7. Monitor the new attempt and verify chunk counts, metadata, and generation.
8. Confirm the generation publishes and the document appears in test queries.
9. Document root cause and preventive actions.

If a job failed with 429, check Retry-After, quotas, and concurrency before bulk replaying. If it failed due to a corrupted file, request a valid copy from the source rather than retrying endlessly. If it failed due to ACLs, fix permissions through administrative procedures and start a new attempt; never widen worker permissions to bypass errors.

## Testing Retries, Resumption, and Idempotency

Critical tests must do more than verify a worker succeeds on the happy path. Simulate interruption points and message redeliveries:

| Scenario | Expected outcome |
|---|---|
| Worker crashes before writing batch | Batch processed on next run |
| Worker crashes after writing batch but before checkpoint | Batch reruns without creating duplicate chunks |
| Worker crashes after checkpoint | Resumes from next batch |
| Message delivered twice | Only one worker claims a valid lease |
| Lease expires while old worker is still running | Fencing token prevents old worker from publishing |
| Provider returns 429 | Job enters retry wait per Retry-After/backoff |
| Invalid file format | Job transitions to failed permanent or quarantine |
| Source changes version during retry | Does not resume old checkpoint onto new content |
| Pipeline version changes | Creates appropriate generation/job without mixing embeddings |
| Publish fails | Old generation continues serving queries |
| Queue ACK fails after completion | Redelivered message is ignored based on job state |
| ACL revoked before replay | Job does not resume out-of-scope retrieval or publishing |

An idempotency test should run the same batch twice and verify the set of chunk IDs and final record count remain unchanged. A resume test should stop the worker after the second batch, spawn a new worker, and verify earlier batches are not misprocessed while remaining batches complete.

For retry tests, use a fake clock and controllable random source instead of waiting in real time. For queues, use a test broker or fake with explicit redelivery semantics. Never use long Thread.sleep calls in tests to wait for retries; inspect next_attempt_at and trigger the scheduler with simulated time.

## Protecting Data in Queues and Error States

Job metadata and DLQs can leak filenames, tenants, source paths, or error content. Queue messages should contain minimal identifiers. Workers fetch source content through authenticated connectors, apply server-derived scopes, and distrust tenant IDs in messages unless bound to a persisted job.

Principles:

- Never put API keys, access tokens, signed URLs, or raw document text into queue messages.
- Verify tenant/source ownership when a worker claims a job.
- Never use raw error messages as metric tags or public logs.
- Redact sensitive details in error descriptions and DLQs.
- Protect dashboards, replay actions, and failed-document downloads with authorization.
- Audit retry/replay/skip/cancel actions and who triggered them.
- Bound retention of temporary content, checkpoints, and quarantine records per policy.
- When a user requests document deletion, handle pending jobs, retries, staging generations, vector indexes, and related caches.

A job created while a user held permission does not mean a worker may proceed indefinitely after permission is revoked. Re-verify permissions at fetch, processing, and publish time per policy. If a document is deleted or no longer permitted for indexing, cancel the job and clean up related staging data.

## Common Mistakes

**Logging errors only.** Leaves no state to retry or identify missing documents. Persist durable job state and attempt history.

**Retrying every exception.** Content or permission errors do not heal themselves. Classify errors and apply targeted policies.

**Retrying immediately.** Can overwhelm providers. Use backoff, jitter, Retry-After, and attempt caps.

**Assuming queues deliver messages exactly once.** Workers can receive redelivered messages. Claim jobs atomically and design idempotent operations.

**Saving checkpoints before side effects.** Resumption may skip unindexed batches. Checkpoint only after side effects are confirmed.

**Using checkpoints without locking source versions.** Jobs may resume onto new content with stale cursors. Bind checkpoints to content hashes and pipeline versions.

**Using random IDs on each retry.** VectorStore may accumulate duplicate chunk copies. Use stable IDs and verify backend upsert semantics.

**Deleting the old index before the replacement is ready.** Documents can disappear or appear partially. Use staging generations and controlled publishing.

**Letting old workers keep writing after lease expiration.** Two workers can race to publish. Use leases, fencing tokens, and validate tokens at every critical side effect.

**Putting raw exceptions and documents into the DLQ.** Can expose sensitive data. Store error codes and redacted diagnostics with restricted access.

**Replaying by manually editing the database.** Loses audit trails and risks violating invariants. Use administrative actions with validation, authorization, and history.

## Key Takeaways

RAG ingestion operations require durable job state, backoff-enabled retry queues, and checkpoint-based resumability. Classify errors before retrying; use leases and fencing tokens to coordinate multiple workers; use stable IDs and idempotent upserts so redelivered messages never create duplicate chunks. Checkpoints must be bound to source version, content hash, and pipeline version, and persisted only after a batch writes successfully. For document updates, build a new generation, validate it, and then publish so the active version keeps serving during ingestion failures. Dashboards, DLQs, runbooks, and audits enable operations teams to detect, resolve, and recover failed documents while preserving access control and provenance.

## References

- [Spring AI Reference – ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI Reference – Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Batch Reference – Restartability](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html)
- [Spring Batch Reference – Retry](https://docs.spring.io/spring-batch/reference/retry.html)
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
