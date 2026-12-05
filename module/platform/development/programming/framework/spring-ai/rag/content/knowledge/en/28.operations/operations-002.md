# Managing Update Schedules and Knowledge Base Freshness

In a **SPRING_AI_RAG** application, answer quality depends on whether the knowledge base accurately reflects the current state of its sources. A policy that was just edited while the vector store still holds an old revision can cause the assistant to answer incorrectly even though retrieval and generation work normally. Similarly, a document that has been revoked while its chunks remain in the index can continue appearing in context.

Managing freshness requires coordinating update schedules, change synchronization, versioning, stale data deletion, and lag monitoring. A schedule only decides when the system checks a source; it does not prove that data was successfully updated. You must persist checkpoints, verify index writes, and measure the time elapsed from when a source changes until the new revision becomes retrievable.

## 1. What Is Knowledge Base Freshness?

Freshness describes how up to date content in the knowledge base is compared to the authoritative source. A document may have been ingested successfully in the past yet no longer be fresh if the source changed after the most recent sync.

Distinguish several timestamps:

| Milestone | Meaning | Example |
| --- | --- | --- |
| `source_updated_at` | Time the source confirms content changed | Policy edited at 09:00 |
| `change_detected_at` | Time the connector detects the change | Poller sees new revision at 09:04 |
| `ingest_started_at` | Time the job starts processing | Worker starts at 09:05 |
| `indexed_at` | Time new chunks are written and verified in the index | Vector store ready at 09:07 |
| `activated_at` | Time the revision is allowed for use in retrieval | Catalog switches active at 09:08 |
| `last_successful_sync_at` | Time of the source's most recent successful sync | Sync succeeds at 09:08 |

Do not use a single `updated_at` field for all milestones. If source timestamps and indexed timestamps are mixed, a dashboard might report a document as fresh even though the new chunks have not yet been activated.

Two useful metrics:

\[
IngestionLag = activated\_at - source\_updated\_at
\]

\[
FreshnessAge = now - source\_updated\_at\_of\_active\_revision
\]

`IngestionLag` measures how long the system takes to bring a change into retrieval. `FreshnessAge` measures how old the revision currently serving queries is. If the source does not provide a reliable `source_updated_at`, use a substitute signal such as event sequence, revision ID, or last successful source check timestamp; clearly label it as an estimate.

## 2. Defining Freshness SLOs by Source Type

Not every document needs to be synced at the same frequency. A security policy, pricing table, incident runbook, and rarely changing reference doc differ in criticality and rate of change.

Define SLOs based on at least four factors:

- **Volatility**: how frequently does the source change?
- **Impact**: if data is stale, how severe is the consequence for users or the business?
- **Change signal**: does the source provide webhooks/events, modified timestamps, revisions, or a delta API?
- **Sync cost**: how much time/resources do reading, parsing, embedding, and indexing consume?

Example schedule matrix:

| Source group | Examples | Preferred mechanism | Illustrative freshness SLO |
| --- | --- | --- | --- |
| Critical, fast-changing | Access rules, incident status | Event-driven + reconciliation polling | 5–15 minutes |
| Important, moderately changing | Operational policies, runbooks, internal procedures | Periodic polling + webhook if available | 1 hour |
| Technical reference | API docs, integration guides | Scheduled polling | 6–24 hours |
| Low churn | Foundational docs, glossaries, handbooks | Sparse schedule + full reconciliation | 7–30 days |

These intervals are examples only. Data and business owners must approve the SLOs. For time-effective documents, freshness must also account for `effective_from`, `effective_to`, and approval status. A revision with a newer creation time is not necessarily effective for use.

Do not set overly aggressive schedules just to make dashboards look fresh. If a source has not changed, polling every minute may only generate requests, cost, and logs without improving freshness. Prefer webhooks/change feeds when supported by the source, and use polling as a recovery mechanism for missed events.

## 3. Choosing Between Event-Driven, Polling, and Full Reconciliation

The three mechanisms commonly work together:

| Mechanism | How it works | Advantages | Limitations |
| --- | --- | --- | --- |
| Event-driven | Source emits a webhook/message when a document changes | Low latency, avoids reading unchanged sources | Can be lost, duplicated, or out of order; depends on source capabilities |
| Scheduled polling | Periodically queries the source for changes since a checkpoint | Simple, easy to control and recover | Latency is at least one poll interval; may consume API quota |
| Full reconciliation | Periodically scans the full inventory to compare source and index | Detects drift, missed events, and orphan data | Time-consuming, costly, and requires consistent snapshots/scans |

A practical architecture typically uses event-driven updates for speed, scheduled polling to catch missed changes, and full reconciliation for periodic auditing. Do not rely on webhooks as the sole mechanism if the provider does not guarantee at-least-once delivery or lacks an event replay API.

```mermaid
flowchart TD
    A[Source systems] --> B[Webhook / Change events]
    A --> C[Scheduled poller]
    B --> D[Normalize change event]
    C --> E[Read changes after checkpoint]
    D --> F[Deduplicate + enqueue sync job]
    E --> F
    G[Periodic full reconciliation] --> H[Compare source inventory with catalog]
    H --> F
    F --> I[Ingestion worker]
    I --> J[Read / parse / transform]
    J --> K[Stage chunks and embeddings]
    K --> L[Validate and activate revision]
    L --> M[Freshness metrics + audit]
```

Events and pollers should feed changes into the same normalized processing pipeline. That way, two triggers for the same revision do not produce two different ways of writing to the index.

## 4. Designing Schedules via a Source Registry

Avoid hard-coding separate schedules for each document type across multiple classes. Store sync configuration in a source registry or catalog so you can change cadence, enable/disable sources, and inspect operational status.

Commonly needed fields:

| Field | Meaning |
| --- | --- |
| `source_id` | Stable source ID |
| `tenant_id` | Backend-managed tenant scope |
| `connector_type` | Connector type: Git, SharePoint, database, HTTP API... |
| `enabled` | Whether the source is synced |
| `sync_mode` | `EVENT`, `POLL`, `HYBRID`, `MANUAL` |
| `poll_interval` | Source check interval |
| `cron_expression` | Time-of-day schedule if needed |
| `zone_id` | Timezone applied to business schedules |
| `freshness_slo` | Maximum acceptable lag |
| `last_successful_sync_at` | Most recent successful sync |
| `next_run_at` | Next eligible run time |
| `checkpoint` | Source cursor/watermark |
| `active_revision_id` | Revision currently used by retrieval |
| `last_error_code` | Latest error by stable code |
| `consecutive_failures` | Number of consecutive failures |

Never store plaintext credentials directly in the registry. The registry holds only a secret reference; connectors fetch credentials from a secret manager or equivalent security mechanism.

Example schedule configuration by source group:

```yaml
rag:
  sync:
    zone: UTC
    dispatch-cron: "0 */5 * * * *"
    default-poll-interval: 1h
    reconciliation-cron: "0 30 2 * * *"
    worker:
      concurrency: 4
      batch-size: 100
      max-attempts: 5
      lease-duration: 10m
```

This is an example application configuration, not standard properties provided by Spring AI itself. `dispatch-cron` wakes the scheduler to find due sources; worker concurrency, batch size, and lease duration must be tuned according to API quotas and embedding/vector store capacity.

## 5. Using Spring Scheduling to Trigger Sync

Spring Framework provides `@Scheduled` with `fixedDelay`, `fixedRate`, `initialDelay`, and cron expressions. Enable scheduling with `@EnableScheduling`.

Distinctions:

| Attribute | Meaning | When to use |
| --- | --- | --- |
| `fixedDelay` | Wait interval measured from completion of the previous run | To avoid over-triggering when tasks run long |
| `fixedRate` | Interval between invocation start times | When a steady cadence is desired; requires overlap control |
| `initialDelay` | Delays the first execution | Wait for app startup or dependencies to become ready |
| `cron` | Schedule via a time expression | Run at specific times/days |
| `zone` | Timezone used to interpret cron | Business schedules in local time |

Example dispatcher that only enqueues due sources:

```java
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@EnableScheduling
@Component
public class KnowledgeSyncScheduler {

    private final SourceSyncCoordinator coordinator;

    public KnowledgeSyncScheduler(SourceSyncCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Scheduled(
            cron = "${rag.sync.dispatch-cron:0 */5 * * * *}",
            zone = "${rag.sync.zone:UTC}")
    public void dispatchDueSources() {
        this.coordinator.enqueueDueSources();
    }

    @Scheduled(
            cron = "${rag.sync.reconciliation-cron:0 30 2 * * *}",
            zone = "${rag.sync.zone:UTC}")
    public void enqueueReconciliation() {
        this.coordinator.enqueueReconciliationJobs();
    }
}
```

Do not perform full file reading, embedding, and vector writes directly on scheduler threads. Scheduled methods should quickly find due sources and enqueue jobs; a worker pool handles ingestion with separate concurrency, retries, and checkpoints. This prevents one slow source from blocking all remaining sources on the scheduler.

### Configuring the Scheduler Pool

If the application has multiple scheduled methods, you can provide a `TaskScheduler` with an appropriate pool size:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
@EnableScheduling
public class SchedulingConfiguration {

    @Bean
    TaskScheduler taskScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(4);
        scheduler.setThreadNamePrefix("rag-scheduler-");
        scheduler.setWaitForTasksToCompleteOnShutdown(true);
        scheduler.setAwaitTerminationSeconds(30);
        return scheduler;
    }
}
```

Do not create duplicate `@EnableScheduling`/scheduler configurations if the application already has a shared configuration. The scheduler pool only controls method invocation; it does not replace the worker executor for ingestion.

## 6. Scheduling in a Multi-Instance Environment

`@Scheduled` runs inside each application instance. When deploying three replicas, all three instances can trigger a cron simultaneously. Therefore, never assume `@Scheduled` guarantees single cluster-wide execution.

Two common layers of control:

1. **Distributed lease/lock**: one instance acquires the right to dispatch or process a source for a period; the lease has an owner token and an expiration time.
2. **Idempotency and unique job keys**: the database/queue rejects duplicate enqueues keyed by `(source_id, scheduled_window)` or `(source_id, change_id)`.

Locks reduce duplicate work, but idempotency is still required because a process can crash after performing a side effect but before releasing the lock. Leases must have an expiration so a dead worker does not lock a source indefinitely. If a job runs longer than the lease, heartbeat/renewal or fencing tokens are needed so an old worker cannot keep overwriting after the lease has been granted to a new worker.

You can use clustered Quartz, ShedLock, or a database/Redis-based lease service suited to your infrastructure. If not using a distributed lock library, ensure enqueues have unique constraints and workers claim jobs via atomic operations. Never rely solely on `synchronized` or local mutexes because they do not coordinate across JVMs.

## 7. Choosing Cadence and Spreading Load

If every source runs at the top of the hour, the system can create a massive load spike against source APIs, embedding providers, and the vector database. Stagger schedules and bound concurrency.

Approaches:

- Add small jitter to `next_run_at` so sources do not run at the exact same moment.
- Prioritize sources with short freshness SLOs or high-impact changes.
- Limit concurrent jobs per connector/provider, not just total workers.
- Choose batch sizes suited to the embedding API and vector store.
- Respect source rate limits; do not increase polling when receiving HTTP 429s.
- Pause repeatedly failing sources with backoff and circuit breakers, while still alerting on SLO breaches.
- Avoid running full reconciliation concurrently with large re-index batches.

Example tiered schedule:

| Group | Check schedule | Load distribution |
| --- | --- | --- |
| Critical policies | Immediate event + 5-min poll | High priority, dedicated concurrency |
| Operational runbooks | 15-min poll | Batched by source ID |
| Technical documentation | 6-hour poll | Run by connector group |
| Low-churn handbooks | Daily poll | Run off-peak |
| Reconciliation | Nightly | Bounded concurrency, low priority |

Cadences should be configured per the source registry. Schedule examples do not replace real SLOs and quotas.

## 8. Incremental Sync with Cursors or Watermarks

Re-reading an entire source on every run is usually wasteful. If a connector supports a change feed, modified timestamps, revision sequences, or pagination cursors, use incremental sync.

A checkpoint may contain:

```text
source_id
cursor_value
cursor_type
last_successful_sync_at
last_source_updated_at
last_change_id
version
```

Cursor types:

- **Opaque cursor**: a token string returned by the source API; store and pass back only, do not parse it yourself.
- **Monotonic sequence**: an increasing sequence number from an event/change log.
- **Timestamp watermark**: the last processed `updated_at` timestamp.
- **Compound cursor**: a `(updated_at, source_id)` pair to disambiguate records sharing the same timestamp.

Timestamp watermarks are error-prone when multiple records share the same timestamp, source clocks drift, or events arrive late. If an API only supports `updated_since`, read backward by an overlap window, e.g., from `last_watermark - 5 minutes`, and deduplicate by source ID + revision/change ID. The overlap window is a parameter tuned to source latency and timestamp granularity.

### Never Commit a Checkpoint Before Indexing Completes

Safe ordering:

1. Read a page of changes from the current checkpoint.
2. Normalize events and deduplicate by change ID/revision.
3. Read source content, parse, and chunk.
4. Write the revision to the staging index or use idempotent upserts.
5. Verify chunk count, metadata, and retrievability.
6. Activate the new revision in the catalog.
7. Only after the page's changes are durable, commit the next cursor.

If you update the cursor before vector writes succeed, the next run may skip lost changes. If vector writes finish but committing the cursor fails, the page may be re-read; stable IDs and idempotency handle this safely.

For multi-page batches, checkpoints can be committed after each completed page instead of waiting for the entire source. The manifest must clearly record which pages completed so a restart does not skip unprocessed parts.

## 9. Syncing Changes by Revision and Content Hash

Do not compare only the source's `updated_at`. Some systems bump timestamps even when content has not changed; others fail to update timestamps properly when metadata changes.

Compute a content hash after normalization:

```text
content_hash = SHA-256(normalized_content + relevant_metadata)
```

The hash should include fields affecting retrieval such as content, title, section path, ACL metadata, or document type. Exclude irrelevant volatile data like poll timestamps; otherwise every poll will create a new revision.

When receiving a change:

- If revision ID and content hash are unchanged, record `NO_CHANGE` and advance the checkpoint.
- If content changed, create a new revision and new chunk IDs.
- If only ACL/status changed, update metadata/policies and ensure data cannot be retrieved out of scope.
- If the document was deleted or revoked, create a tombstone and start the delete workflow.
- If the parser, splitter, or embedding profile changed, treat it as a new index generation even if source content is unchanged.

Content hashes avoid re-embedding unchanged documents. However, never substitute hashes for business revisions/versions when a source has effective dates or approval states.

## 10. Organizing Spring AI ETL in a Sync Job

The Spring AI ETL pipeline splits ingestion into three roles:

| Component | Contract | Role |
| --- | --- | --- |
| `DocumentReader` | `Supplier<List<Document>>` | Read content from a source |
| `DocumentTransformer` | `Function<List<Document>, List<Document>>` | Normalize, enrich metadata, chunk, or transform content |
| `DocumentWriter` | `Consumer<List<Document>>` | Write Documents to storage; `VectorStore` is the common implementation |

Basic example:

```java
List<Document> sourceDocuments = documentReader.read();
List<Document> chunks = documentTransformer.transform(sourceDocuments);
vectorStore.write(chunks);
```

In production, sync jobs must wrap ETL with additional logic: manifests, revision IDs, stable chunk IDs, checkpoints, batch handling, permission checks, and active state. Do not treat `vectorStore.write(...)` as the entire source synchronization workflow.

## 11. Designing the Manifest and Sync States

Each source revision should have a manifest tracking which chunks were created and their status. A manifest can store:

| Field | Meaning |
| --- | --- |
| `source_id`, `tenant_id` | Source identifier and scope |
| `revision_id` | Source revision |
| `content_hash` | Hash of normalized content |
| `parser_version` | Extraction version |
| `chunker_version` | Splitter version |
| `embedding_profile` | Model/dimension/task type |
| `expected_chunk_count` | Expected number of chunks |
| `chunk_ids` or manifest reference | List of created chunk IDs |
| `state` | Ingest/activation state |
| `source_updated_at` | Source timestamp |
| `indexed_at` | Vector write timestamp |
| `activated_at` | Time revision entered service |
| `last_error` | Latest error code |

Recommended state flow:

```text
DISCOVERED -> READING -> TRANSFORMING -> INDEXING -> VALIDATING
    -> ACTIVE -> RETIRING -> DELETED

Any non-terminal stage -> RETRY_WAIT -> previous stage
Any stage -> FAILED (after retry budget exhausted)
```

Only `ACTIVE` is used by retrieval. `STAGING`, `FAILED`, and `RETRY_WAIT` must not enter context. Once a new revision becomes active, the old revision can be retired and deleted per the retention policy.

## 12. Writing a New Revision and Activating Safely

If you delete the old revision before writing the new one, retrieval may temporarily fail to find the document. If you write the new one and leave both revisions retrievable, the model may receive old and new content simultaneously. Using staging and an active pointer decouples index building from when data is allowed to be used.

Workflow:

1. Create a new revision with state `STAGING`.
2. Read, transform, embed, and write new chunks with stable IDs.
3. Verify chunk count, metadata, tenant, ACLs, and a retrieval smoke test.
4. Update `active_revision_id` in the catalog via transaction or compare-and-set.
5. Retrieval filters by active revision.
6. Mark the old revision `RETIRED`, then delete old chunks by ID/metadata filter.

Spring AI's `VectorStore.add(List<Document>)` generates embeddings using the store's configured embedding model. Behavior when re-writing the same ID depends on the provider. Spring AI 2.1.0 includes `upsert(List<EmbeddedDocument>)` for pre-computed vectors; upsert replaces by ID and fits jobs with stable IDs, provided the adapter supports this API. Do not assume every vector store implements upsert.

When using `add`, you can write the new revision with distinct IDs, verify, and then switch the active pointer; on retry, clean staging or use a duplicate-handling strategy appropriate for the backend. Do not rely solely on `chunk_index` if the splitter can change.

## 13. Handling Deleted or Revoked Documents

Sources can emit delete events, transition documents to withdrawn, or revoke access permissions. Deletions must be reflected in retrieval as quickly as policy requires.

A safe workflow:

1. Write a tombstone in the catalog to block retrieval immediately.
2. Stop enqueueing older updates for the same source.
3. Identify all revisions, chunk IDs, and derived copies.
4. Delete vectors by ID or a filter including `tenant_id` + `source_id`.
5. Delete/invalidate caches, full-text indexes, summaries, and copies per retention policy.
6. Verify no retrievable data remains.
7. Mark `DELETED` once all required steps complete.

Do not infer that a document was deleted merely because it did not appear on one API page or in a failed scan. Only mark deleted upon receiving a reliable tombstone/change event or after a full inventory scan completes and is fully verified.

When ACLs change, metadata updates or re-indexing may be required; while processing, catalog/API policies must block unauthorized access. Do not wait until vector deletion finishes before revoking read permissions.

## 14. Full Reconciliation to Detect Drift

Incremental sync relying on events and checkpoints can miss changes due to lost webhooks, expired cursors, parser bugs, or manual edits on the vector store. Periodic reconciliation compares source, catalog, and index states.

Reconciliation checks:

- Source has a document, but catalog has no manifest.
- Catalog has an active revision, but vector store is missing chunks.
- Vector store still holds chunks from retired/deleted revisions.
- Actual chunk count differs from `expected_chunk_count`.
- Source content hash differs from the active revision's hash.
- ACL/status/effective date changed, but index metadata was not updated.
- Source no longer exists, yet manifest remains active.
- Index embedding/chunker/parser profile does not match the configured generation.

Reconciliation must run in batches with its own cursor, rate limits, and progress state. For large sources, partition by segment or source ID range to avoid scanning everything in one pass.

### Never Delete Based on an Incomplete Scan

A full scan that times out midway does not prove unseen documents were deleted. Only generate tombstones from absence when the scan completes with status `COMPLETE`, backed by source-guaranteed snapshot/cursor semantics and full pagination processing. If the API lacks consistent snapshots, require multiple confirmation rounds or direct per-resource checks before deleting.

## 15. Checkpoints, Pagination, and Late-Arriving Changes

When reading paginated APIs, commit the cursor only after all changes in the page have been durably processed. With timestamp watermarks, use an overlap window and deduplication to avoid missing late-arriving records.

Example logic:

```java
public void syncIncrementally(SourceConfig source) {
    SyncCheckpoint checkpoint = checkpointRepository.load(source.id());
    Instant from = checkpoint.watermark() == null
            ? source.initialSyncFrom()
            : checkpoint.watermark().minus(source.overlapWindow());

    ChangePage page = sourceConnector.readChanges(
            source, from, checkpoint.opaqueCursor(), source.pageSize());

    for (SourceChange change : page.changes()) {
        if (changeProcessor.alreadyApplied(source.id(), change.changeId())) {
            continue;
        }

        changeProcessor.process(source, change);
        changeProcessor.markApplied(source.id(), change.changeId());
    }

    // Commit only after all changes on the page have been processed.
    checkpointRepository.advance(
            source.id(), page.nextCursor(), page.nextWatermark());
}
```

`SourceConfig`, `SyncCheckpoint`, `ChangePage`, `SourceChange`, `SourceConnector`, `ChangeProcessor`, and the repositories are application abstractions, not Spring AI classes. In real implementations, updating the manifest, marking applied, and advancing the checkpoint need consistent semantics; without a shared transaction with the vector store, use outbox/job state and idempotency to reconcile if the process crashes between steps.

On the first sync, `initialSyncFrom()` returns the starting boundary for full/incremental sync defined by the source's policy. For sources using opaque cursors, the connector must prioritize the cursor per the API contract; never parse tokens as timestamps. `markApplied` must be durably persisted and `process` must be idempotent because a worker can crash after writing vectors but before committing the checkpoint.

If a source only provides `updated_at`, use a compound cursor `(updated_at, stable_source_id)` when the API supports stable sorting. If timestamp precision is coarse, the overlap window must be large enough to re-read records sharing the same timestamp. Do not advance the watermark past a page containing an unprocessed failing record unless that record has been moved to durable retry/DLQ and policy allows proceeding.

## 16. Retries, Backoff, and Dead Letter Queues

Sync errors can come from rate limits, timeouts, temporarily inaccessible files, parser failures, or invalid metadata. Classify them:

| Error | Handling |
| --- | --- |
| HTTP 429 / rate limit | Respect `Retry-After`, back off, and cap concurrency |
| HTTP 5xx / network timeout | Bounded retry if the operation is idempotent |
| HTTP 401/403 | Stop blind retries; alert on credentials or source permissions |
| HTTP 404 | Verify delete/tombstone per source contract |
| File locked or temporarily unavailable | Retry per policy, hold checkpoint |
| Unsupported parser format | Route to quarantine/DLQ for handling; do not retry endlessly |
| Invalid metadata/schema | Route to DLQ and alert owner |
| Partial vector store write | Reconcile manifest, retry staging batch with stable IDs/upsert if supported |

Jobs failing after maximum attempts should move to a DLQ or an investigable `FAILED` state. Never silently skip a failing document, as doing so can make a freshness dashboard report a source as synced while an outdated revision remains.

Retries must preserve the source ID, revision, and job idempotency key. If source content changes during retry, verify the source version before promotion so an older job does not overwrite a newer revision.

## 17. Managing Freshness SLOs and Alerting

Measure freshness per source and priority tier, not just as a corpus-wide average. A critical policy source lagging by 4 hours should not be masked by thousands of recently updated reference docs.

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `rag.sync.last_success_timestamp` | Timestamp of the latest successful sync |
| `rag.sync.ingestion_lag` | Time from source update to active revision |
| `rag.sync.freshness_age` | Age of active revision relative to source update |
| `rag.sync.pending_jobs` | Number of waiting jobs |
| `rag.sync.oldest_pending_age` | Age of the oldest waiting job |
| `rag.sync.failed_jobs` | Failed job count by state/error code |
| `rag.sync.reconciliation_drift` | Number of source/catalog/index discrepancies |
| `rag.sync.chunk_count_delta` | Difference between expected and actual chunk count |
| `rag.sync.delete_lag` | Time from tombstone until no longer retrievable |
| `rag.sync.embedding_cost` | Embedding cost per source/revision |

Alerts should be SLO-driven:

- Freshness age exceeds threshold over a sustained window.
- No successful sync across multiple cycles.
- Jobs pending longer than allowed limits.
- Rising failure rate or growing DLQ.
- Tombstones not applied within deadline.
- Reconciliation finds an active revision missing chunks or retaining stale chunks.
- A critical source is disabled or its credentials expired.

Do not use `source_id`, `document_id`, or raw queries as metric labels if they cause high cardinality. Use labels such as `connector_type`, `priority`, `tenant_tier`, or `error_class`; keep per-source details in controlled logs/audits.

## 18. Protecting Access Permissions During Sync

Update schedules must never weaken ACLs. Documents can change tenants, switch permission groups, be revoked, or change data classification.

Operational principles:

- Every chunk carries `tenant_id`, `source_id`, revision, and required ACL metadata.
- Retrieval applies filters from the current principal; never trust tenant or role values extracted from document content.
- When access is revoked, update the tombstone/ACL catalog first to block retrieval immediately.
- If vector metadata updates have not finished, the authorization layer must still deny out-of-scope access.
- Connectors use per-source credentials with minimum read permissions.
- Sync logs must not record sensitive content, tokens, or secrets.
- Audit who modifies schedules, enables/disables sources, requests full re-indexes, and approves deletions.

When multiple tenants share a vector store, delete/update filters must be tenant-scoped. Never delete by `source_id` alone if logical IDs can collide across tenants.

## 19. Controlling Cost and Operational Impact of Update Schedules

Every sync run can incur costs for source reads, OCR/parsing, embedding, vector storage, full-text indexing, and reconciliation. Optimize around actual changes:

- Use change feeds or `updated_since` instead of reloading all documents.
- Compare content hashes to skip unchanged documents.
- Only re-embed affected chunks if the pipeline supports stable mapping; if structure changes broadly, consider re-indexing a new revision.
- Batch embeddings according to provider limits and avoid sequential per-chunk calls when the API supports batching.
- Stagger schedules and cap concurrency based on provider quotas.
- Separate frequent incremental syncs from less frequent full reconciliations.
- Prioritize sources by freshness SLO to allocate capacity when backlogs grow.
- Track costs per source, connector, revision, and embedding profile.

Do not reduce the sync frequency of a critical source solely because costs rise without evaluating the impact on freshness SLOs. If cost reduction is needed, review change detection, batch sizes, duplicate ingestion, parsers, and embedding strategies first.

## 20. Testing Schedules and Freshness

Tests must verify trigger schedules, checkpoints, index states, and post-update retrieval results.

| Test case | Scenario | Expected outcome |
| --- | --- | --- |
| Timezone-accurate cron | Schedule runs in business timezone | Triggers according to `ZoneId`, unaffected by server timezone |
| DST | Region with daylight saving transitions | Behavior during repeated/skipped hours is well-defined |
| Fixed delay | Dispatcher job runs longer than period | No unintended overlap |
| Multiple replicas | Two instances trigger cron together | Unique job key/lease prevents duplicate side-effect processing |
| Duplicate event | Webhook redelivered | Change ID deduped, job idempotent |
| Out-of-order event | Older revision arrives after newer revision | Older revision is not promoted |
| Pagination | Multiple pages of changes | Checkpoint advances only after durably processed page |
| Late-arriving update | Identical timestamps or delayed events | Overlap window + dedupe prevents missed updates |
| Index write failure | One vector batch fails | Checkpoint has not passed unprocessed changes |
| Worker restart | Process dies between staging and activation | Job can resume/reconcile; old revision remains active |
| Delete event | Source emits tombstone | Retrieval blocked and vectors/derivatives cleaned per policy |
| Incomplete full scan | API times out mid-pagination | Absent documents are not marked deleted |
| ACL revoke | Permissions revoked mid-sync cycle | Authorization blocks immediately without waiting for vector cleanup |
| Freshness SLO | Source update not indexed on time | Lag metric rises and alert fires |
| Unchanged content | Re-poll of same revision/hash | No re-embedding or duplicate chunks |
| Re-index profile | Splitter/embedding model changed | New generation validated and promoted separately |

### Testing with a Simulated Clock

For watermark, retry, and SLO logic, inject `Clock` into services instead of calling `Instant.now()` directly everywhere. Tests can advance time to check `next_run_at`, overlap windows, stale thresholds, and lease expiry without waiting in real time.

Example contract:

```java
import java.time.Clock;
import java.time.Instant;

public class FreshnessPolicy {

    private final Clock clock;

    public FreshnessPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isStale(Instant sourceUpdatedAt, java.time.Duration slo) {
        return sourceUpdatedAt.plus(slo).isBefore(this.clock.instant());
    }
}
```

In production you can inject `Clock.systemUTC()`; tests use `Clock.fixed(...)` or an advanceable mock clock. This is application business logic, independent of `@Scheduled`.

## 21. Runbook When Freshness Lags

When a dashboard reports a source exceeding its SLO, operators should follow this sequence:

1. Check the source registry: is the source enabled, and are its schedule/zone/credentials valid?
2. Inspect `last_successful_sync_at`, `next_run_at`, checkpoint, and source update timestamps.
3. Check whether jobs are pending, running, retrying, or in DLQ; identify whether the connector, parser, embedding, or vector store caused the error.
4. Check rate limits, timeouts, quotas, and backlog per provider.
5. Inspect the manifest: which revision is active, expected chunk count, and written chunk count.
6. Re-run the job for the exact source/revision with an idempotency key; do not arbitrarily reset the checkpoint.
7. If drift is suspected, enqueue reconciliation scoped to that source or partition.
8. Verify retrieval returns only the active revision and no stale chunks remain.
9. Record root cause, recovery time, and freshness SLO impact.

Do not wipe the entire index or reset watermarks to the beginning just to "re-run to be safe." Those actions can cause heavy load, duplicates, and loss of traceability. If a full re-index is required, build a new generation, verify it, and switch active pointers in a controlled way.

## 22. Recommended Implementation Workflow

1. Establish a source registry with owner, connector, tenant, cadence, freshness SLO, and secret references.
2. Classify sources by volatility, impact, change signal, and sync cost.
3. Choose event-driven, polling, or hybrid; define full reconciliation schedules.
4. Use `@Scheduled` to dispatch due sources; let workers process ingestion asynchronously.
5. Protect multi-instance execution with distributed leases or unique job keys plus idempotency.
6. Read changes using cursors/watermarks, pagination, and overlap windows; deduplicate change IDs.
7. Run Spring AI ETL: reader, transformer, chunking, and vector writer; persist manifests/versions/hashes.
8. Write staging revisions, verify chunks and metadata, and then update the active pointer.
9. Handle tombstones/deletes and ACL revocations on a high-priority path.
10. Commit checkpoints after change pages have been durably processed.
11. Retry transient errors, route unrecoverable errors to DLQ, and alert owners.
12. Run reconciliation to detect drift, stale chunks, and missing data.
13. Monitor freshness age, ingestion lag, backlog, failures, delete lag, and cost.
14. Test timezones, concurrency, duplicate/out-of-order events, partial failures, and post-update retrieval.

Managing update schedules and knowledge base freshness is part of RAG operations, not just cron configuration. When schedules reflect source criticality, changes are processed with repeatable cursors and revisions, checkpoints advance only after the index is ready, and reconciliation continuously detects drift, the system can keep retrieval evidence aligned with source state while controlling operational load and cost.

## References

- [Spring AI 2.1.0 — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `DocumentWriter`, `VectorStore`, and the data ingestion flow.
- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filters, updating, and deleting Documents in vector stores.
- [Spring AI 2.1.x API — VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): `add`, `upsert`, `delete`, and ID/filter semantics.
- [Spring AI 2.1.0 GA — What's New](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): `VectorStore.upsert`, stable IDs, and safe re-writes when supported by the adapter.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@EnableScheduling`, `@Scheduled`, fixed delay/rate, cron, zone, and scheduler pools.
