# Wrapping Vendor SDKs and Explicitly Exposing Consistency and Durability Limits

## Learning Objectives

After this lesson, you can:

- Explain why a **specialized store's SDK** (vector, time-series, search, geospatial...) should not be exposed directly to Java controllers and business services.
- Design **ports/adapters** per read, write, query, and delete path, separating **actual provider capabilities** from what the application desires.
- Clearly distinguish **write acknowledgment**, **durability**, **replica consistency**, **read-your-writes**, **index/search visibility**, **retention**, and **restore/recovery**.
- Publish contracts for potentially delayed or indeterminate data instead of turning timeouts or `not found` into assertions that "the data does not exist".
- Build Java DTOs, typed results, exception mappings, retry policies, stable operation IDs, versions, tombstones, and checkpoints when SDKs may retry or requests replay.
- Evaluate **ANN/vector retrieval**: embedding freshness differs from **approximate recall**, so "not found" does not necessarily mean "data absent".
- Organize pipelines **source of truth → outbox/CDC → specialized store**, using reconciliation and metrics so projections eventually converge.
- Test fault injection, failover, replica lag, soft deletes, TTLs, checkpoints, restores, and tenant authorization in distributed systems.

## 1. The Problem: A Convenient SDK Can Hide Many False Promises

The **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module explores how Java applications access MongoDB, Redis, Cassandra, Neo4j, and other NoSQL stores, choosing drivers and designing reads/writes around indexes, consistency, transactions, scalability, and error handling.

In the **Specialized Stores** chapter, a service may also integrate:

- A **vector database** for semantic similarity search using embeddings.
- A **time-series database** for time-indexed measurements and rollups.
- A **search engine** for full-text search, filtering, ranking, and faceting.
- A **geospatial or analytical store** for distance, region, or analytical queries.

Suppose a Java service writes product records to MongoDB (authoritative source), then calls a vector store SDK:

~~~java
var response = vectorSdk.upsert(namespace, id, embedding, metadata);
return ResponseEntity.ok("Saved");
~~~

This code **compiles** with a matching SDK, yet answers very few critical questions:

1. Does `upsert` returning success mean the request reached the gateway, was queued, written to primary, replicated, or flushed to durable storage?
2. Will a `query` immediately following `upsert` see the new vector?
3. If an ANN query omits `id`, does that prove the vector wasn't saved?
4. On a socket timeout, did the server apply the write or not?
5. When an index is deleted/restored or an embedding model changes, how do callers know the projection is missing data?
6. If an older update arrives after a newer one, will the SDK refuse to overwrite?
7. When a source document is deleted, how guaranteed is vector deletion?

**An SDK call cannot itself define consistency and durability contracts.** Applications must define contracts at a dedicated boundary and verify real limits per provider, version, and topology.

### 1.1. Common Architectural Mistake

~~~text
REST Controller -> VendorVectorClient.upsert(...)
REST Controller -> VendorVectorClient.search(...)
RecommendationService -> VendorVectorClient.search(...)
DocumentService -> VendorVectorClient.delete(...)
AdminJob -> VendorVectorClient.scroll(...)
~~~

When a vendor client leaks across all layers:

- `response.success()` is easily misread as "durable and searchable".
- Every caller implements its own inconsistent retries and error handling.
- Some places return 404 on an empty vector search while others retry infinitely.
- Tenant, namespace, and SDK exception details can leak into HTTP APIs.
- Upgrading client versions or switching providers forces edits across business code.

The goal is not merely "wrapping a method"; it is creating a **boundary that expresses true semantics**, including what the provider cannot guarantee.

### 1.2. Target Architecture

~~~mermaid
flowchart TB
    API[REST / gRPC / Batch callers] --> S[Application service]
    S --> P1[VectorIndexPort]
    S --> P2[TimeSeriesPort]
    S --> P3[SearchProjectionPort]
    P1 --> A1[Vector SDK adapter]
    P2 --> A2[Time-series SDK adapter]
    P3 --> A3[Search SDK adapter]
    A1 --> V[(Vector store)]
    A2 --> T[(Time-series store)]
    A3 --> X[(Search engine)]
    SRC[(Authoritative source)] --> O[Outbox / CDC]
    O --> W[Projection workers + retry / reconciliation]
    W --> P1
    W --> P2
    W --> P3
~~~

The application depends on domain-language ports. Adapters invoke real SDKs, map errors, record ACK evidence, and cap resources without artificially upgrading eventual consistency into strong consistency.

## 2. Precise Vocabulary: "Consistency" and "Durability" Are Not Synonyms

### 2.1. Six Concepts Frequently Conflated

| Concept | Right Question | What Must Not Be Inferred |
| --- | --- | --- |
| **Acknowledgment (ACK)** | At which stage did the provider acknowledge the request? | That all replicas, indexes, or backups have caught up |
| **Write durability** | Which loss-prevention mechanisms has the data passed through? | That any arbitrary query immediately sees it |
| **Read consistency** | Which version is read, and from which replica? | That data already sits on durable media |
| **Read-your-writes** | Under what conditions does a caller see its own ACKed write? | That all callers, regions, or indexes see it |
| **Search visibility** | Has the document/vector entered the queryable index set? | That approximate search will definitely return the exact item |
| **Recovery / retention** | After crash/restore/TTL, what data remains? | That live replicas act as independent backups |

Within a single store, different guarantees can hold **at different scopes**. For example, a write is ACKed on primary while a read replica lags; or data is durable on disk while the search index has not yet refreshed.

### 2.2. Consistency Is a Set of Properties, Not a Binary Switch

Common concepts:

- **Eventual consistency:** once updates stop and absent prolonged faults, replicas/projections are expected to converge per contract; **no specific time bound exists** unless a provider/SLO states one.
- **Strong/linearizable reads within a scope:** reads honor real-time semantics relative to completed writes under the provider's model; may apply only per key, operation, region, or API.
- **Read-your-writes:** a caller's reads observe its own prior writes when required causal/session/routing conditions hold.
- **Monotonic reads:** successive reads by the same observer never step backward to older versions when supported by the system or enforced via application version barriers.
- **Causal consistency:** causally related operations are observed in matching order; does not create shared transactions across distinct systems.
- **Snapshot consistency:** multiple reads observe one consistent snapshot; never assumed across separate pages or separate stores.

Never invent a single `STRONG` enum and assume every vector query, time-series aggregation, and search index obeys the same semantics.

### 2.3. Durability Asks Which Failures the System Survives

Commonly advertised mechanisms:

- Writing to an in-memory **buffer** on a node.
- Appending to a **write-ahead log / commit log / translog**.
- Syncing to **durable media**.
- **Replicating** across nodes or availability zones.
- **Snapshotting / backing up** to independent storage.
- **Cross-region replication** or disaster recovery.

Each mechanism addresses a distinct class of failure modes:

~~~text
Process crash
    != node disk loss
    != availability-zone outage
    != region outage
    != accidental delete
    != logical corruption
    != restore from an older backup
~~~

Do not infer from "3 replicas" that records remain recoverable after an operator accidentally deletes all copies and snapshots; replication **does not automatically replace** backups and point-in-time recovery.

### 2.4. ACK Does Not Mean Searchable

~~~mermaid
sequenceDiagram
    participant A as Java adapter
    participant G as Store gateway
    participant W as Write path
    participant I as Index refresh / replica
    A->>G: upsert id=v42
    G->>W: validate / append / enqueue
    W-->>G: write ACK per provider contract
    G-->>A: response success
    Note over A,G: Only knows ACK evidence at documented level
    W->>I: asynchronous index / replication
    I-->>A: only later becomes read/search visible
~~~

This is a general model. Some providers support stronger synchronous/flush/wait-for-ready modes; others report only "accepted for processing". **Only claim guarantees verified by APIs, configuration, and empirical tests.**

## 3. Why Do Specialized Stores Require Explicit Contracts?

### 3.1. Vector Stores: Query Results Depend on More Than Data Existence

A vector query:

~~~text
semanticSearch(
  tenant=factory-a,
  embeddingModel=manual-v3,
  queryVector=...,
  topK=10,
  threshold=0.82
)
~~~

can return empty because:

1. No matching data exists in the namespace.
2. Data is not yet indexed/search-visible.
3. Vectors were written under a different model version or dimension count.
4. Metadata filters excluded every candidate.
5. **Approximate Nearest Neighbor (ANN)** search missed the candidate even though it exists.
6. The score threshold is too high.
7. A replica/region is lagging or a shard is unavailable.
8. TTL/deletion policies already purged the data.

Hence **`topK=[]` does not prove source data is absent**. ANN **recall** is an algorithmic retrieval accuracy property, separate from replica consistency.

### 3.2. Time-Series Stores: Points Indexed by Event Time vs Write Time?

A device reports:

~~~text
eventTime     = 2026-11-29T08:30:00Z
ingestedAt    = 2026-11-29T08:32:12Z
sourceVersion = 117
value         = 43.2
~~~

A query reading the 08:30 window can change later when delayed events arrive. If the system computes per-minute rollups, aggregated values can lag behind raw events; a write ACK does not prove all rollups updated.

Explicitly document:

- Raw write ACK vs availability in query/index engines.
- Late-arriving data windows and out-of-order handling.
- Retention of raw samples vs downsampled/rollup tiers.
- Duplicate-point semantics: overwrite, merge, append, or reject per provider.
- Timezone, timestamp precision, and series/tag cardinality.
- Replica/cluster failover and actual read consistency scope.

### 3.3. Search Engines: Write ACK, Refresh, and Full-Text Search

A successful `index` call may stay invisible in `_search` until refresh. Bulk requests can return **HTTP 200 with individual items having status 400/409/429**. `refresh=wait_for`, where supported, addresses only part of **search visibility**—not completion across every replica or backup.

Search adapters must distinguish **request-level failure**, **per-item failure**, and **index visibility**, never returning just `boolean success`.

### 3.4. Geospatial / Analytical Stores: Measurements Can Also Be Derived Data

Geospatial indexes may use cell/tile grids with varying spatial tolerances. Analytical stores may ingest via micro-batches or streaming and answer queries relative to watermarks.

Document explicitly:

- Calculation or query precision/tolerance.
- Data freshness and ingestion checkpoints.
- Query timeouts, maximum result sizes, and resource quotas.
- Schema changes, sampling, materialized views, and rollups.

Never treat "no points in region" from a lagging index or approximate algorithm as proof no device physically exists there.

### 3.5. Separating Three Quality Axes

| Axis | Vector Store Example | Time-Series Example |
| --- | --- | --- |
| **Freshness / consistency** | Is vector v42 searchable yet? | Has the 08:30 reading been ingested yet? |
| **Durability / recoverability** | After node loss/restore, do vectors survive? | Can raw points be restored within RPO? |
| **Quality / accuracy** | ANN recall, embedding model | Rollup accuracy, sampling, and late events |

A provider delivering 99.9% recall does not promise newly upserted items are immediately visible; durable storage does not guarantee the embedding model ranks accurately.

## 4. Capability Matrix: Do Not Treat Providers Identically

### 4.1. Build a Capability Table Before Writing Code

Questions to verify **for each provider, version, and topology**:

| Capability | Questions to Verify |
| --- | --- |
| Primary key lookup | Is exact ID read supported, and at what read consistency? |
| Query/read consistency | Are strong, session/causal, or only eventual reads offered? Scope? |
| Write acknowledgment | Succeeds upon enqueue, primary commit, quorum, flush, or something else? |
| Async indexing | Does search visibility have delay/watermarks or wait-for-visible APIs? |
| Conditional mutation | Are version/CAS/compare-and-set supported? |
| Idempotency token | Does the provider track tokens; for how long and at what scope? |
| Bulk errors | Are **per-item** outcomes returned? What happens on transport errors? |
| Duplicate writes | Does upserting the same ID overwrite, append, or create duplicates? |
| Delete semantics | Do delete ACKs, tombstones, TTLs, and backups/restores behave differently? |
| Replicas/regions | Where do reads/writes execute; is replication sync or async? |
| Backup and restore | RPO/RTO, frequency, and restore drills? |
| Ingest/query quotas | Item size, vector dimensions, rate, bytes, concurrency, timeouts? |
| Security | Namespace/tenant isolation, RBAC, encryption, network policies? |
| Observability | Request IDs, operation status, lag, cursors/watermarks, SDK metrics? |

Mark a capability **Supported** only after reading provider docs and **testing against your exact deployment configuration**. If uncertain, record **Unknown/Not guaranteed**—never fill in `true` by guesswork.

### 4.2. Illustrative Matrix—Not Real Product Claims

| Hypothetical Adapter | Primary Key Lookup | Strong Read | Async Search | Conditional Version | Who Owns Backups? |
| --- | --- | --- | --- | --- | --- |
| `VectorProviderA` | Yes | **Unverified** | Yes | Unverified | Check service tier/plan |
| `TelemetryProviderB` | By series/time key | Per contract | May have rollup lag | Per series semantics | Check plan |
| `SearchProviderC` | Yes | No uniform guarantee across all APIs | Yes | OCC on select operations | Check plan |

These labels are **architectural placeholders**. Never assign real guarantees to Pinecone, Qdrant, Milvus, Weaviate, Elasticsearch, OpenSearch, InfluxDB, or any specific service without verifying exact version and deployment.

### 4.3. When a Provider Lacks a Capability

If a vector provider lacks atomic per-document version guards:

- Serialize writes **by aggregate key** in a single-owner pipeline.
- Store source versions in metadata to detect stale projections.
- Run reconciliation/repair jobs from the authoritative source.
- Limit duplicates/reordering in the outbox/consumer.
- Document explicitly that the pipeline **lacks strict per-document CAS at the sink**.

Do not name a Java class `StronglyConsistentVectorRepository` just because the app retries or sleeps longer; a class name cannot manufacture capabilities the server lacks.

## 5. Writing Verifiable User-Facing Contracts

### 5.1. "Eventually Consistent" Alone Is Too Vague

Compare:

> Data synchronizes almost instantaneously and is stored safely.

with:

> Once the source-record API returns success, the MongoDB document is authoritative. Vector/search updates propagate via an outbox and may appear with lag; lag and watermark metrics are tracked. Searches may omit recent updates until the projection catches up. The system never uses search results as proof a source record does not exist. Target lag must be measured via a dedicated SLO and is not an automatic vendor guarantee.

The second statement is **testable**, stating exact scope and fallback rules.

### 5.2. Per-Operation Contracts

| Operation | Outcome to Expose | Behavior to Avoid |
| --- | --- | --- |
| `saveSource` | Source commit outcome, version/operation ID | Equating with searchable |
| `enqueueProjection` | Whether event achieved durable handoff | Calling it indexed |
| `upsertVector` | Provider ACK/accepted/unknown, requested version | Claiming fully replicated/backed up without evidence |
| `fetchVectorById` | Found, miss observed, unavailable, version if present | Inferring from miss that the authoritative entity was deleted |
| `semanticSearch` | Candidates, model/index version, freshness evidence if available | Promising exact nearest neighbors from ANN |
| `queryTelemetry` | Window/aggregation/late-data semantics | Implying a frozen snapshot under streaming ingest |
| `deleteProjection` | Delete/tombstone status and query-removal SLA | Claiming all backups were erased |

### 5.3. Separate Each SLO

An example **chosen by the project team, not a default store guarantee**:

~~~text
Source commit:
  p99 latency target < 300 ms, measured at authoritative API.

Projection freshness:
  99% ProductChanged events become searchable within 30 seconds.

Outbox reliability:
  No event may be acknowledged as handed off without durable ownership.

Query availability:
  Search endpoint availability target 99.9% monthly.

Recovery:
  RPO <= 15 minutes, RTO <= 2 hours for a specified disaster scenario.

Retrieval quality:
  Recall@10 >= 0.92 on a fixed offline evaluation dataset.
~~~

These metrics are independent: meeting RPO does not mean meeting recall; hitting p99 source writes does not mean index lag is zero.

### 5.4. Clearly Define Clock Start and End Points

For `projection_lag_seconds`:

~~~text
start: source transaction commit timestamp or trusted outbox event createdAt
end: timestamp when projection passes matching query-visibility verification
~~~

Using a producer event timestamp with clock skew as `start` can produce negative or inflated measurements. Store `sourceCommittedAt`, `enqueuedAt`, `attemptedAt`, `indexedAckAt`, and `visibleAt`, stating each clock's source.

### 5.5. Never Use "Eventually Consistent" as an Excuse

In operations, define:

- **Lag SLOs** and alerts when breached.
- DLQ triage SLAs.
- How to detect projections missing records.
- Which error levels permit partial results.
- Fallbacks when the search store is unavailable.
- Rebuild/restore procedures.
- Security boundaries for records whose permissions were revoked.

Eventual consistency describes system behavior—it is never an excuse to silently ignore sync failures.

## 6. SDK Boundaries in Java Architecture

### 6.1. Recommended Layering

~~~text
domain/
  Product, Device, DocumentId, SourceVersion

application/
  SearchManualUseCase
  ProjectDeviceStateUseCase
  VectorIndexPort
  TimeSeriesPort
  SearchProjectionPort
  ProjectionOutcome

infrastructure/
  vector/ProviderVectorAdapter
  timeseries/ProviderTimeSeriesAdapter
  search/ProviderSearchAdapter
  messaging/OutboxConsumer
  reconciliation/ProjectionRepairJob
~~~

This package layout is **illustrative**, not requiring you to create these exact directories/files in this lesson. Principles:

- **Domain/Application** sees only DTOs, commands, and honest contracts.
- **Infrastructure adapters** encapsulate SDK classes, API keys, query syntax, and retry-specific exceptions.
- **Composition root** wires providers, credentials, regions/namespaces/indexes, timeouts, and pools.
- **Observability** records evidence and metrics without altering correctness contracts.

### 6.2. Avoid a Catch-All "God Repository"

Anti-pattern:

~~~java
interface GenericNoSqlRepository {
    Object execute(Object vendorRequest);
    boolean save(Object value);
    Object query(String stringExpression);
}
~~~

It erases key types, errors, retryability, and consistency semantics. A `boolean save` cannot distinguish **accepted async**, **bounded ACK**, **unknown outcome**, or **rejected**.

A better design defines **use-case-specific ports** and typed DTOs:

~~~java
interface ManualVectorIndex {
    WriteResult upsert(UpsertManualVector command);
    ReadResult<VectorDocument> fetchById(
            String tenantId, String documentId);
    SearchResult searchSimilar(SemanticQuery query);
}
~~~

The result types are defined in the next section. Some stores do not support fetch-by-ID or vector indexing with matching semantics; adapters must **explicitly reject unsupported capabilities** instead of emulating them with full scans.

### 6.3. When Are Vendor-Specific Extensions Allowed?

Specialized features may be needed, such as:

- Hybrid BM25 + dense embedding vector search.
- Specialized graph traversals.
- Time-series downsampling or interpolation.
- Search engine point-in-time cursors.

Do not force everything into a generic `search(String)`. Define a dedicated **extension port** for real needs with tested capability requirements; consumers depend on it only behind feature gates and suitable fallbacks.

### 6.4. Do Not Wrap Everything So Tightly That Vital Information Disappears

Never collapse every SDK failure into `StorageException("Failed")`. Adapters still need to surface **contract-critical distinctions**:

- Validation vs authorization vs throttling errors.
- Retryable vs non-retryable per operation.
- Unknown outcome when a write times out after transmission.
- Exposeable source/index version, request ID, and watermark.
- Possibility of missing data due to replica/index lag.
- Per-item success/failure counts in bulk calls.

Abstraction hides **vendor coupling**, not **distributed reality**.

## 7. Typed Result Models in Java

### 7.1. Separate Write Outcome from Proven Durability

Java 17 example:

~~~java
import java.util.Objects;

sealed interface WriteResult
        permits WriteAcknowledged, WriteAcceptedAsync,
                WriteRetrySuggested, WriteRejected,
                WriteIndeterminate {}

record WriteAcknowledged(
        String operationId,
        String providerRequestId,
        long sourceVersion) implements WriteResult {}

record WriteAcceptedAsync(
        String operationId,
        String trackingId) implements WriteResult {}

record WriteRetrySuggested(
        String operationId,
        String errorCategory,
        boolean mayHaveApplied) implements WriteResult {}

record WriteRejected(
        String operationId,
        String errorCategory,
        String safeMessage) implements WriteResult {}

record WriteIndeterminate(
        String operationId,
        String reason) implements WriteResult {}
~~~

**Semantics:**

- `WriteAcknowledged` = provider confirmed per **documented ACK contract**. It does **not automatically imply** durable-to-disk, quorum, or searchable.
- `WriteAcceptedAsync` = queued for later processing per provider contract; **projection not yet complete**.
- `WriteRetrySuggested` = policy recommends retrying where appropriate; `mayHaveApplied=true` requires replay-safe retries.
- `WriteRejected` = deterministic error that must not be retried verbatim (schema/permission/invalid input).
- `WriteIndeterminate` = insufficient evidence to determine outcome; requires reconciliation or guarded retry.

A `WriteAcknowledged` is **observed evidence**, not a certificate of "immune to every disaster". Durability conditions belong in capability docs and separate backup/restore drills.

### 7.2. Separate Read Miss, Not Ready, and Unavailable

~~~java
sealed interface ReadResult<T>
        permits ReadFound, ReadMissObserved,
                ReadNotReady, ReadUnavailable {}

record ReadFound<T>(
        T value,
        long sourceVersion) implements ReadResult<T> {}

record ReadMissObserved<T>(
        String readScope,
        String evidence) implements ReadResult<T> {}

record ReadNotReady<T>(
        long requiredVersion,
        long observedVersion) implements ReadResult<T> {}

record ReadUnavailable<T>(
        String safeErrorCategory) implements ReadResult<T> {}
~~~

`ReadMissObserved` states only that **this read in the chosen scope returned no item**. It does not by itself prove the authoritative source lacks the record.

`ReadNotReady` should be returned only when **meaningful version/watermark evidence actually exists** (e.g., projection sits at v40 while caller requires at least v42). Never fabricate `observedVersion=0` when the provider cannot expose versions; instead surface the observability limitation.

### 7.3. Be Careful with Version Numbers from Different Domains

~~~text
sourceVersion = 42 (event order of Product p-01)
providerIndexGeneration = 8 (index rebuild counter)
embeddingModelVersion = 3 (ML model)
storageInternalVersion = 1045 (engine version)
~~~

These four numbers **cannot be compared directly**. Never compute `max(1045,42)` and claim the projection caught up; compare only within the **same version domain** and explicit scope (per document, tenant, or global).

### 7.4. Use Sealed Results to Force Callers to Handle Each Case

~~~java
String presentForUser(ReadResult<String> result) {
    if (result instanceof ReadFound<?> found) {
        return String.valueOf(found.value());
    }
    if (result instanceof ReadNotReady<String>) {
        return "Data is synchronizing";
    }
    if (result instanceof ReadMissObserved<String>) {
        return "Not found in current search store";
    }
    if (result instanceof ReadUnavailable<String>) {
        return "Search store temporarily unavailable";
    }
    throw new IllegalStateException("Unknown read outcome");
}
~~~

This example merely distinguishes semantics; in real HTTP APIs, status codes and disclosure depend on security, localization, and API contracts. For sensitive data, never let a read miss reveal whether a document exists in another tenant.

### 7.5. Why `Optional<T>` Is Sometimes Insufficient

`Optional.empty()` works well for **Get-by-ID against an authoritative source** when the contract confirms absence. Against an eventual vector index and ANN query, empty can stem from refresh lag, model mismatch, recall loss, or filtering. Adapters should not collapse all of those into `Optional.empty()` for the application to interpret as "deleted".

## 8. Designing Ports Around Business Operations, Not Library Names

### 8.1. Immutable Commands and Queries

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;

record UpsertManualVector(
        String operationId,
        String tenantId,
        String documentId,
        long sourceVersion,
        String embeddingModel,
        List<Float> embedding,
        Map<String, String> labels) {

    UpsertManualVector {
        if (operationId == null || operationId.isBlank()
                || tenantId == null || tenantId.isBlank()
                || documentId == null || documentId.isBlank()
                || embeddingModel == null || embeddingModel.isBlank()
                || sourceVersion < 1) {
            throw new IllegalArgumentException("Invalid vector command");
        }
        embedding = List.copyOf(embedding);
        labels = Map.copyOf(labels);
        if (embedding.isEmpty()
                || embedding.stream().anyMatch(x ->
                    x == null || !Float.isFinite(x))) {
            throw new IllegalArgumentException(
                "Vector must contain finite numbers");
        }
    }
}

record VectorDocument(
        String tenantId,
        String documentId,
        long sourceVersion,
        String embeddingModel,
        Map<String, String> labels) {}

record SemanticQuery(
        String tenantId,
        String embeddingModel,
        List<Float> queryVector,
        int topK,
        double minScore) {}

record SearchHit(
        String documentId,
        double score,
        long sourceVersion) {}

record SearchResult(
        List<SearchHit> hits,
        String modelVersion,
        String freshnessDescription,
        boolean approximate) {}
~~~

`UpsertManualVector` is a relatively immutable command (list/map defensively copied), suitable for retries. In production, also validate **embedding dimensions**, payload bytes, namespace quotas, allowed metadata keys, `operationId` uniqueness, and tenant authorization; a generic DTO alone does not enforce application controls.

`SemanticQuery` needs similar validation, kept concise here to highlight contract boundaries. `minScore` does not carry uniform meaning across all providers/metrics; adapters may normalize scores or state the similarity/distance convention explicitly.

### 8.2. Vector Port

~~~java
interface VectorIndexPort {
    WriteResult upsert(UpsertManualVector command);

    ReadResult<VectorDocument> fetchById(
            String trustedTenantId, String documentId);

    SearchResult searchSimilar(SemanticQuery query);
}
~~~

This port assumes the chosen provider supports **lookup by ID**. If unsupported, never emulate single-item lookup via `topK=100000`; split `VectorLookupPort` into an optional capability or choose a supporting provider.

### 8.3. Time-Series Port

~~~java
import java.time.Instant;
import java.util.List;

record TelemetryPoint(
        String tenantId,
        String deviceId,
        String eventId,
        Instant observedAt,
        double temperatureC,
        long sourceSequence) {}

record SeriesWindow(
        String trustedTenantId,
        String deviceId,
        Instant fromInclusive,
        Instant untilExclusive,
        int maxPoints) {}

record TelemetryRead(
        List<TelemetryPoint> points,
        boolean truncated,
        String aggregationPolicy,
        String freshnessEvidence) {}

interface TimeSeriesPort {
    WriteResult append(TelemetryPoint point);
    ReadResult<TelemetryRead> readWindow(SeriesWindow window);
}
~~~

`append` is a business verb, **not a guarantee** that the real provider only appends: some deduplicate by timestamp/tags, some overwrite, some rely on immutable event IDs. Adapters must obey true store semantics and disclose duplicate/out-of-order behavior. `TelemetryRead` must declare **raw vs downsampled** and retention, never returning aggregated numbers disguised as raw exact samples.

### 8.4. Search Projection Port

~~~java
record SearchUpdate(
        String operationId,
        String tenantId,
        String documentId,
        long sourceVersion,
        boolean deleted,
        String canonicalSourceJson) {}

record PerItemWriteOutcome(
        String operationId,
        String documentId,
        WriteResult result) {}

interface SearchProjectionPort {
    List<PerItemWriteOutcome> bulkApply(
            List<SearchUpdate> updates);
}
~~~

A bulk call can **partially succeed**. `bulkApply` must never return a single `boolean` for the whole batch. A transport failure dropping the HTTP response body may render every item in the batch `WriteIndeterminate` if the request could already have applied.

### 8.5. Never Mix Unsupported Consistency Flags into Every Port

Anti-pattern:

~~~java
ReadResult<?> read(
    String id, boolean strongConsistency);
~~~

If a provider does not support strong reads, should a caller passing `strongConsistency=true` still receive a normal result? No—that is an **unsupported requirement**, needing validation or an explicit unsupported response. Clearer designs use **distinct methods with explicit contracts** or typed capability checks verified at startup.

## 9. Java Adapter: Translating SDK Replies into Application Semantics

### 9.1. A Seam Simulating an SDK, Not a Real Vendor API

To keep the code vendor-neutral, the example defines `VendorVectorSdk` as an **interface internal to the adapter**, not an actual class from Pinecone/Qdrant/Milvus/Weaviate. When integrating a real product, infrastructure code translates SDK requests/responses across this seam.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Map;

record VendorVectorPayload(
        String namespace,
        String documentId,
        long sourceVersion,
        List<Float> embedding,
        Map<String, String> metadata) {}

record VendorWriteReply(
        int providerStatus,
        String requestId,
        String operationTrackingId) {}

record VendorReadReply(
        boolean found,
        String namespace,
        String documentId,
        long sourceVersion,
        Map<String, String> metadata) {}

interface VendorVectorSdk {
    VendorWriteReply upsert(
        VendorVectorPayload payload, Duration timeout);

    VendorReadReply fetchById(
        String namespace, String documentId, Duration timeout);
}
~~~

Real adapters may use dedicated builders for vectors and queries. The point is **containing volatile libraries and APIs inside infrastructure**, not teaching a fictional SDK signature as an official API.

### 9.2. Mapping Acknowledgments and Errors by Evidence

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.Objects;

final class VendorVectorIndexAdapter {
    private final VendorVectorSdk sdk;
    private final Duration deadline;

    VendorVectorIndexAdapter(
        VendorVectorSdk sdk, Duration deadline) {
        this.sdk = Objects.requireNonNull(sdk);
        this.deadline = Objects.requireNonNull(deadline);
    }

    WriteResult upsert(UpsertManualVector command) {
        String namespace = "manuals/" + command.tenantId()
                + "/" + command.embeddingModel();

        VendorVectorPayload payload = new VendorVectorPayload(
            namespace,
            command.documentId(),
            command.sourceVersion(),
            command.embedding(),
            Map.copyOf(command.labels()));

        try {
            VendorWriteReply reply =
                    sdk.upsert(payload, deadline);
            int status = reply.providerStatus();

            if (status == 200 || status == 201) {
                // API-level ACK observed;
                // does NOT claim all replicas or backups.
                return new WriteAcknowledged(
                    command.operationId(),
                    reply.requestId(),
                    command.sourceVersion());
            }
            if (status == 202) {
                return new WriteAcceptedAsync(
                    command.operationId(),
                    reply.operationTrackingId());
            }
            if (status == 429 || status == 503) {
                return new WriteRetrySuggested(
                    command.operationId(),
                    "PROVIDER_THROTTLED_OR_UNAVAILABLE",
                    true);
            }
            if (status == 400 || status == 403) {
                return new WriteRejected(
                    command.operationId(),
                    "VALIDATION_OR_AUTHORIZATION",
                    "The document cannot be accepted");
            }
            // No sufficient evidence of applied outcome or error.
            return new WriteIndeterminate(
                command.operationId(),
                "Unclassified provider response: " + status);

        } catch (RuntimeException failure) {
            // In a real adapter: classify exact SDK exceptions.
            // Any transport timeout after transmission is indeterminate.
            return new WriteIndeterminate(
                command.operationId(),
                "Vendor call did not yield a trusted result");
        }
    }
}
~~~

**Important:** this status mapping illustrates an **HTTP-like status protocol**, not universal rules across every SDK. In real products, verify the exact semantics of `200/201/202/429/503` and exceptions **per the vendor contract**. If an SDK exception occurs **before sending the request** (e.g., local validation), map it to `WriteRejected`, not `WriteIndeterminate`. If a timeout occurs after sending, guard replays; never claim the server definitely did not write.

### 9.3. Never Swallow Internal Programming Bugs

In production, never catch broad `RuntimeException` like the minimal illustration above and report `WriteIndeterminate`: a Java `NullPointerException` bug would be hidden. Adapters should:

1. Validate commands **before calling the SDK**.
2. Catch **specific verified SDK/transport exceptions**.
3. Map timeouts, throttling, conflicts, schema errors, and security errors separately.
4. Let unexpected programming bugs surface with tracing.
5. Maintain correlation logs without leaking PII or secrets.

This refinement is essential when replacing the mock seam with a real SDK.

### 9.4. Return `ReadNotReady` Only with Version Evidence

If `fetchById` returns a miss while the source is at v42, the adapter must never invent "index is at v41". A read mapper:

~~~java
ReadResult<VectorDocument> mapRead(
        VendorReadReply reply,
        String trustedTenantId,
        String requestedDocumentId) {
    if (!reply.found()) {
        return new ReadMissObserved<>(
            "namespace:" + reply.namespace(),
            "No result in this provider lookup");
    }
    if (!requestedDocumentId.equals(reply.documentId())) {
        return new ReadUnavailable<>(
            "PROVIDER_CORRELATION_MISMATCH");
    }
    return new ReadFound<>(
        new VectorDocument(
            trustedTenantId,
            reply.documentId(),
            reply.sourceVersion(),
            "model-version-must-come-from-provider",
            reply.metadata()),
        reply.sourceVersion());
}
~~~

This example shows read-response mapping; `"model-version-must-come-from-provider"` is a reminder placeholder **never to fabricate model versions**. Production must obtain it from verified namespace schema/projection metadata or represent it as unknown, rather than shipping a placeholder string.

Never return `ReadFound` if tenant scope or provider namespace mismatches; guarantee callers read only their authorized namespace.

### 9.5. Lifecycle: Long-Lived Clients, Short-Lived Requests

SDK clients typically manage connection pools, TLS, retries, and threads; therefore:

- Initialize at application startup and validate credentials/config.
- Close on application shutdown, never per HTTP request.
- Select region, namespace/index, and tenant prefixes from controlled config.
- Enforce appropriate timeouts, concurrency caps, and memory limits.
- Check API and compatibility changes before upgrading SDKs.
- Never share session/cursor objects across threads if SDK docs mark them non-thread-safe.

Never assume **every** SDK object is thread-safe; read the documentation for each specific class.

## 10. When Read Paths Require Different Guarantees

### 10.1. Three Requirements Should Not Share One Method

Within a single application:

| Need | Suitable Read Path | Contract |
| --- | --- | --- |
| Suggest 10 similar documents | Vector ANN index | Approximate, potentially stale |
| Show latest title/metadata by document ID | Authoritative source or versioned cache | Explicit freshness, never rely blindly on search projection |
| Decide whether user may still download document | Authoritative permission store | Fail closed or appropriate strong/conditional path |

Never use ANN search to answer the binary question "does document X exist?". Even if a provider offers exact fetch-by-ID, that still reads only a **projection** when the authority lives in another store.

### 10.2. Using Source Version as a Barrier When Read-Your-Writes Is Needed

Flow:

~~~text
Source write:
  MongoDB commits document version=42.
  API returns sourceVersion=42 to client.

Client requests search freshness >= 42:
  Java checks lookup/projection version.
  If projection is v40, do not report "synchronized".
  If no version evidence exists, report unverifiable.
  When deadline expires, return NotReady/partial per API contract.
~~~

If a provider natively offers a **watermark/visibility token**, apply that barrier. Otherwise, compare document metadata for ID lookups or wait on pipeline-recorded status. **Never assume reading from an arbitrary replica confirms a global version solely from one local result.**

### 10.3. Bounded Fallbacks

~~~mermaid
flowchart TB
    A[User asks if doc available?] --> B{Request type?}
    B -->|Find related content| V[Vector/search index]
    B -->|Verify ID or permissions| S[Authoritative source]
    V --> C{Relevant hits found?}
    C -->|Yes| D[Hydrate/cross-check permissions at source as needed]
    C -->|No| E[Return no suggestions for this query]
    S --> F[Return status per source consistency contract]
~~~

Never auto-fall back a semantic search to a **full MongoDB collection scan** "just to be sure", as that can stall requests for minutes and cause uncontrolled load.

### 10.4. Partial Results and Stale Data Need Explicit Vocabulary

An API might return:

~~~json
{
  "hits": [
    { "id": "manual-17", "score": 0.91 }
  ],
  "approximate": true,
  "projectionFreshness": {
    "status": "UNVERIFIED",
    "lastObservedVersion": null
  },
  "hasCompleteCoverage": false
}
~~~

This is an **illustrative envelope**, not a mandatory provider schema. `hasCompleteCoverage=false` may stem from ANN approximation, index lag, or both; distinguish those causes whenever the API supports critical decisions.

## 11. Retried Writes: Preventing Duplicate Effects and Stale Overwrites

### 11.1. A Timeout Does Not Prove the Write Failed

~~~mermaid
sequenceDiagram
    participant J as Java service
    participant P as Provider
    J->>P: upsert(docId, version=42)
    P->>P: receives and applies write per contract
    P--xJ: response lost
    Note over J: Outcome unknown
    J->>P: retry same docId, version=42
    Note over J,P: Safe only if replay semantics are protected
~~~

Retrying the same `_id` with an identical payload can work for a **deterministic full-state upsert**, yet if another writer committed v43 in between, a v42 retry risks **overwriting newer data** when the sink lacks version guards.

### 11.2. Operation ID and Document ID Serve Different Roles

~~~text
documentId = "factory-a|manual-17"
operationId = "event-550e8400-..."
sourceVersion = 42
~~~

- `documentId`: identifies the current entity in the index.
- `operationId`: identifies one specific command/event for retries, DLQs, and audits.
- `sourceVersion`: update sequence of that entity.

Never mint a new `operationId` on retry. Never use `operationId` as `documentId` when maintaining **one** current entity document; event-history indexes follow different keying rules.

### 11.3. Defenses Against Stale Replays

1. **Native conditional/versioned writes** where supported and contract-verified by the provider.
2. **Single in-flight per aggregate key** in the worker, with ordering and retry controls.
3. **Source-side generation/tombstone** checks re-reading authoritative state before mutating.
4. **Periodic reconciliation** or triggered repair upon detecting version gaps.
5. **Durable event ledger / operation receipts** when every operation must apply at most once.

Do not claim Option 2 alone suffices across multiple workers, crash replays, or parallel migrations. Without atomic version guards at the sink, explicitly document the overwrite limitation and verify repair jobs.

### 11.4. Non-Idempotent Operations

Operations like:

~~~text
increment counter by 1
append point without event dedup
create document with randomly generated ID
~~~

can double-apply on retries. For exact analytics, maintain authoritative counters/totals in a store with suitable transactions/idempotency, then **index the full current value** to the specialized store tagged with `sourceVersion`.

### 11.5. Backoff and Retry Budgets

An illustrative retry policy:

~~~text
maxAttempts = 6
baseDelay = 200 ms
maxDelay = 30 seconds
jitter = full jitter
perRequestDeadline = 2 seconds for interactive calls
workerRetryAge = 15 minutes for background projection
~~~

These are **illustrative values**, not universal defaults across vendors. Never retry HTTP 400 schema mismatches, 401/403 permissions, or invalid dimensions as if they were transient overload. For 429/503/timeouts, retries may be valid once replay safety is established, while the source/projection keeps durable handoff ownership.

### 11.6. Java Policy Must Not Multiply SDK Retries

The SDK may retry internally, the app may retry, and the queue worker may also retry:

~~~text
SDK maxAttempts=3
App maxAttempts=4
Queue maxAttempts=5

Worst-case attempts multiply rapidly without a unified budget.
~~~

Align explicitly:

- Which layer retries vs merely classifies.
- How `attempt` is logged without conflating SDK attempts with business retries.
- Global deadlines, concurrency caps, and circuit breakers.
- Actual requests/bytes emitted while a provider is degraded.

Do not shrink timeouts until everything times out and floods retries, nor set infinite timeouts that mask backlogs.

## 12. Cross-Store Writes: Outbox, CDC, and Reconciliation

### 12.1. No Automatic Transaction Across MongoDB and a Vector Store

Anti-pattern:

~~~java
mongoRepository.save(product);
vectorSdk.upsert(vector);
return success();
~~~

If MongoDB commits and the vector store times out, the two stores diverge. If the vector write applied before the response dropped, retries can overwrite newer state. If reordered, the vector can exist even after the source rolls back.

**Never** place external SDK calls inside a Neo4j/MongoDB/Cassandra transaction callback assuming a rollback undoes external side effects.

### 12.2. Outbox Pattern

~~~mermaid
flowchart LR
    C[Command] --> A[(Authoritative DB transaction)]
    A --> B[Entity version 42 + Outbox event 42]
    B --> Q[CDC / durable queue]
    Q --> W[Java projection worker]
    W --> P[Vector / Search / Time-series adapter]
    P --> R[ACK / Partial / Retry / Unknown]
    R --> X[Durable outcome + checkpoint]
    X --> D[Reconciliation / DLQ metrics]
~~~

A transaction **at the source** persists both entity and outbox event together when supported by that database. Consumers can receive events multiple times; specialized sinks must tolerate at-least-once delivery.

If a **specialized store itself is the authoritative source** for a workload, design outbox/watermarks using that store's native write capabilities rather than forcing MongoDB patterns onto every provider.

### 12.3. When Can Checkpoints Advance?

~~~text
Source events:
  offset 101 -> vector success
  offset 102 -> provider 429
  offset 103 -> vector success
~~~

Never commit offset 104 if 102 has not been handled or durably handed off. In Kafka partitions, committed offsets represent **contiguous progress**; if a hole exists, wait or durably persist into a retry queue/DLQ with clear ownership and recovery.

Crashes can occur between index ACK, durable handoff, and source checkpointing. Therefore **replays must be safe**.

### 12.4. Out-of-Order Events and Generations

~~~text
Product v11: active
Product v12: deleted
Product v10: stale update arrives late
~~~

If a consumer upserts v10 after delete v12, the search/vector projection can resurrect the deleted document (**resurrection**). Defenses:

- Stable per-aggregate source version or generation.
- Conditional write/version guard at the sink if supported.
- Logical tombstones with minimal metadata where retention/privacy allow.
- Per-key ordering and reconciliation on stale events.
- Never omit delete versions when backfilling a new index.

### 12.5. Use the Authoritative Source to Repair Drift

In a MongoDB-authoritative model:

~~~text
MongoDB says p-01 version=50, deleted=true
Vector index has p-01 version=48, active=true
~~~

Reconciliation trusts version 50 from the source—never pushing the index's version 48 back into MongoDB. An adapter can report `STALE_PROJECTION`, but **must never mutate the authoritative source** outside its proper scope.

### 12.6. Read Models Differ from Access Control

If the search/vector index lags behind an access revocation, trusting `metadata.allowed=true` in the projection leaks data. For sensitive resources:

- Index only authorized fields.
- Filter tenant from security context.
- Verify authoritative permissions when hydrating/downloading.
- Give revoke/delete events dedicated priority/SLOs.
- Fail closed if authorization cannot be verified per contract.

Never rely on an eventually consistent permission projection as the sole access-control layer for high-sensitivity resources.

## 13. Durability Must Be Described per Failure Mode

### 13.1. Write ACK and Recovery Questionnaire

| Scenario | Required Evidence |
| --- | --- |
| Writer process crashes after ACK | Which durable log/storage allows recovery? |
| Single node dies | Replica/erasure-coding placement and failover? |
| Availability zone outage | Independent zones and write quorum? |
| Region outage | Cross-region copy and concrete RPO/RTO? |
| Operator accidentally deletes namespace/index | Independent backups, restore permissions, and recovery points? |
| Bad mapping/schema/embedding upgrade | Versioned indexes, rollback, and source replay? |
| TTL/retention runs | What is purged across raw, index, and backups? |
| Slow replica / stale read | How do reads verify progress or version? |
| Restore from old snapshot | Where are post-snapshot events replayed from? |

Never use a blanket `durable: true` column for all scenarios.

### 13.2. RPO and RTO

- **RPO (Recovery Point Objective):** maximum time-window of data loss a business tolerates in a defined disaster scenario.
- **RTO (Recovery Time Objective):** target time to restore service/operation after a defined incident.

Example:

~~~text
RPO = 15 minutes
RTO = 2 hours

These are targets for the specified disaster scenario,
not a promise that "every prior ACK is guaranteed intact".
~~~

To claim stronger guarantees, verify replication/backup contracts and run end-to-end restore drills. RPO/RTO are **not** measured merely by calling `healthCheck` on a surviving replica.

### 13.3. Replication and Backups Solve Different Problems

~~~text
Replicas: serve availability / read scaling / node fault tolerance.
Backups: recover from logical loss, accidental deletion, corruption,
         or failures exceeding the replication domain.
~~~

If an accidental delete replicates across every node, replicas offer no history to undo it. For a specialized store acting as a **rebuildable projection**, the authoritative source and outbox retention may recover better than index backups—provided you actually measure **rebuild time**, source throughput, and log retention before skipping backups.

### 13.4. TTL Is Not Verified Erasure Across All Copies

An expired TTL document may disappear from queries at some point while tombstones, compaction, and backups clear later per provider. Conversely, calling `delete` on the current index does not mean:

- Backups were scrubbed.
- Logs/DLQs were scrubbed.
- Older vector index generations were scrubbed.
- Every reader and cache observed the deletion.

When privacy/compliance rules apply, enforce end-to-end data lineage and deletion workflows rather than merely `sdk.delete(id)`.

### 13.5. Prove via Restore Drills

An exercise:

1. Persist a test dataset with explicit `sourceVersion`s.
2. Confirm provider ACKs and search visibility per contract.
3. Simulate loss in an isolated test environment or restore a snapshot to a separate namespace.
4. Compare IDs, `sourceVersion`s, deletes, and checksums.
5. Replay post-snapshot events from the checkpoint.
6. Measure real RPO/RTO and time until projection convergence.

Claim only the durability levels backed by **operational evidence** and provider contracts.

## 14. SDK Error Matrix: Never Collapse Everything into "Not Found"

### 14.1. Classification from Transport to Business Layer

| Category | Example | Meaning | Action |
| --- | --- | --- | --- |
| **Local validation** | Wrong vector dims, null ID, invalid timestamp | Do not call SDK | Reject command, fix payload |
| **Provider validation** | 400, invalid filter, unknown collection | Bad payload/config | Fix schema/index/transform |
| **Authentication** | 401 | Bad/expired credentials | Alert, refresh credentials per policy |
| **Authorization** | 403 | Principal lacks access | Fail closed, never fall back to another namespace |
| **Not found** | 404 on exact lookup | Item absent **in read scope** | Return `ReadMissObserved`, never infer source deleted |
| **Conflict** | 409 / version mismatch | Concurrent/stale write or duplicate | Reconcile ID/version, do not retry blindly |
| **Throttling** | 429 / quota exceeded | Provider overloaded / budget hit | Backoff, jitter, reduce fan-out |
| **Transient failure** | 502/503/504, shard unavailable | Potentially temporary | Conditional retry within deadline |
| **Transport timeout** | Socket reset after send | **Write outcome unknown** | Replay-safe retry or reconcile |
| **Client cancellation** | Caller timed out / disconnected | Does not prove server aborted | Track operation outcome separately |
| **Protocol / correlation error** | Missing per-item response | Cannot map outcomes reliably | Do not ACK source; investigate |
| **Programming bug** | `NullPointerException` in adapter | Implementation bug | Fail/alert; never disguise as timeout |

Avoid patterns like:

~~~java
try {
    return sdk.fetch(id);
} catch (Exception any) {
    return Optional.empty();  // Wrong: error and absence are different.
}
~~~

A read timeout **is not** confirmation that an item does not exist. On a write timeout, never report `FAILED_NOT_WRITTEN` if the server may have applied it.

### 14.2. Exception Mapping Must Be SDK-Specific

One provider throws `ThrottledException`, another returns HTTP 429 in `ApiException`, another invokes `onError`. Never match error message strings:

~~~java
if (exception.getMessage().contains("429")) {
    retry();
}
~~~

Prefer **exception types, status codes, structured error codes**, and documented contracts; if unclassifiable, default conservatively to `unknown`/unavailable with telemetry rather than assuming retries are safe.

### 14.3. Partial Bulk Failures

When an SDK supports bulk requests:

~~~text
bulk request:
  op A -> success
  op B -> 400 invalid embedding dimensions
  op C -> 429 throttled
  op D -> 409 stale source version
~~~

Never return a single `WriteAcknowledged` covering A/B/C/D. The port must **return per-operation outcomes**, preserving mapping by operation ID/index and retrying only the **eligible subset**. Bulk protocols differ across providers, yet domain decisions stay unified:

~~~text
A: APPLIED
B: QUARANTINED / schema fix
C: RETRY_PENDING (durable)
D: RECONCILE_OR_SUPERSEDED
~~~

If the entire HTTP response drops, there is no evidence for individual A/B/C/D outcomes; treat all potentially sent commands as **indeterminate**.

### 14.4. Retries Also Depend on Operation Semantics

| Operation | Unconditionally Replayable? | Safeguard |
| --- | --- | --- |
| Read by ID | Usually yes, though results change after mutations | Deadlines, freshness labels |
| Deterministic upsert | No if stale event can overwrite newer state | Source version / conditional write |
| Append telemetry | Depends on duplicate-point semantics | Stable event ID / dedupe / sequence |
| Increment / accumulate | Usually no | Event ledger or authoritative aggregator |
| Delete | Replayable when desired state is absent, mind tombstones | Version/generation/retention |
| Mixed-type bulk | Never treat entire batch identically | Per-item classification |

Setting `idempotent=true` on a driver (if offered) does not create **business idempotency** for an increment operation.

## 15. Vector Retrieval: Consistency, Embedding Versions, and ANN Recall

### 15.1. Two-Stage Model: Transformation and Indexing

~~~mermaid
sequenceDiagram
    participant S as Source MongoDB
    participant E as Embedding service
    participant V as Vector store
    participant A as App search
    S->>E: Document v42
    E-->>S: embedding model manual-v3
    S->>V: upsert embedding v42
    V-->>S: accepted/ACK
    Note over V: index visibility may lag
    A->>V: ANN query topK=10
    V-->>A: candidates / scores
    Note over A: Absent candidate does not prove source absent
~~~

The vector store may hold document v42 while queries are embedded with `manual-v2`. Matching embedding dimensions **never guarantees** two models share a semantic space. Model version, normalization, distance metric, and metadata belong in the contract.

### 15.2. Adapter-Level Checks

- Correct namespace and tenant scope.
- Vector dimensions match the index/collection schema.
- All components finite (no `NaN`/`Infinity`).
- Embedding model version compatible with the index.
- Distance metric (`cosine`, `dot`, `euclidean`...) matches index/query embedding contract.
- `topK` bounded to avoid oversized payloads and high latency.
- Metadata filters allowlisted and constructed via safe parameterized DSLs.
- Response score/distance mapped with proper sort direction (higher-is-better vs lower-is-better).
- When exact lookups or read timestamps exist, capture corresponding evidence.

### 15.3. ANN Recall Is Not Consistency

When ground truth has 10 nearest documents and ANN returns 9 of them:

\[
\operatorname{Recall@10} = \frac{9}{10} = 0.9
\]

This measures **retrieval quality** over a test set with known relevance/ground truth. ANN missing a document in the top 10 **does not prove** the document failed replication or indexing.

Likewise, an indexed document that **fails the filter** is excluded by design—not a durability failure.

### 15.4. Embedding Freshness

A search hit should carry (when supported by schema):

~~~json
{
  "id": "manual-17",
  "score": 0.91,
  "sourceVersion": 42,
  "embeddingModel": "manual-v3",
  "indexGeneration": "manuals-2026-11",
  "metadata": {
    "tenantId": "factory-a"
  }
}
~~~

`sourceVersion=42` identifies the **source document's version**, not a global guarantee that the index caught up to offset 42 everywhere. If a user requires version 43, the app can **hydrate from source** or indicate synchronization in progress, instead of claiming 42 is current.

### 15.5. Never Use a Vector Index as an Authorization Database

Search hits can include documents whose permissions were revoked at the source while the projection lags. For sensitive data, re-verify permissions when returning content/hydrating, enforce revocation SLAs, and fail closed.

### 15.6. Upgrading Embedding Models

When moving from `manual-v3` to `manual-v4`:

1. Provision a separate collection/index generation.
2. Re-embed documents from verified sources.
3. Verify dimensions, metric, and analyzer/filter semantics.
4. Measure Recall@K/quality on a pinned dataset.
5. Reconcile source versions and tombstones.
6. Shift read traffic gradually via feature gates/aliases.
7. Maintain a rollback/migration window; never query `v4` against `v3` vectors pretending compatibility.

Index migration is never just a successful SDK upsert; it requires **data completeness + freshness + retrieval quality**.

## 16. Time-Series: Point Ingestion, Lateness, Rollups, and Retention

### 16.1. Measurement Point Keys and Duplicate Semantics

A time-series point:

~~~json
{
  "tenantId": "factory-a",
  "deviceId": "pump-07",
  "eventId": "evt-117",
  "observedAt": "2026-11-29T08:30:00Z",
  "temperatureC": 43.2,
  "sourceSequence": 117
}
~~~

Some time-series engines identify unique points by **measurement + tags + timestamp**, not by `eventId`; others have document IDs or distinct append semantics. When two events share timestamp and tags, a provider may merge/overwrite fields instead of storing two rows. Adapters need an explicit **duplicate policy** tested against the real store.

### 16.2. Event Time Differs from Ingest Time

~~~text
observedAt = 08:30:00
ingestedAt = 08:32:12
query at   = 08:31:00
~~~

At 08:31, an event-time window query will not yet see the point even though the device already recorded it. Re-querying at 08:33 returns more points **for the exact same time window**; this reflects late ingestion, not necessarily a "broken database".

### 16.3. Raw Samples Differ from Aggregates/Rollups

Example:

~~~text
raw readings:
  08:30:00  43.2
  08:30:05  43.6
  08:30:10  44.1

rollup 1-minute:
  min=43.2, max=44.1, avg=43.633...
~~~

Rollups may update asynchronously or include only points prior to a watermark. If a late event `08:30:03=42.0` arrives after provisional computation, `min`/`avg` must either update or the system must document that closed windows are frozen.

**Never** return rollups labeled as "raw exact" or a complete snapshot of every event if retention/lateness policies exclude late arrivals.

### 16.4. Windows, Timestamp Precision, and Timezones

Adapters must standardize:

- `Instant` (UTC) for timestamps.
- `[fromInclusive, untilExclusive)` for range APIs where appropriate.
- Explicit conversion to provider precision (ns/us/ms), avoiding silent truncation.
- Explicit downsampling intervals and timezones, especially business calendars.
- Max range and max points per request to avoid scanning billions of samples.
- Pagination cursors/backpressure for large exports.

### 16.5. TTL and Retention

~~~text
Raw retention = 7 days
5-minute aggregate retention = 90 days
Hourly aggregate retention = 2 years
~~~

This is an **example policy**. Querying 30 days back can read aggregated data while raw points no longer exist. APIs need `aggregationPolicy`, `resolution`, or separate routes—never silently returning hourly averages when callers ask for 1-second raw readings.

### 16.6. Stream Durability Does Not Equal Archive Durability

A high-throughput stream/buffer may ACK before flushing to long-term storage per provider contract. For strict RPOs, inspect durable logs, replication, flush behavior, backups, and restores. For legally binding or billing measurements, an event log/ledger may be authoritative while the time-series engine serves queries.

## 17. Capability Detection, Configuration, and Fail-Fast

### 17.1. Never Let Environments Guess "Strong Read"

An **illustrative** configuration:

~~~yaml
specializedStore:
  provider: vector-provider-a
  namespacePrefix: "manuals"
  consistency:
    readMode: "EVENTUAL"
    supportsStrongRead: false
    supportsReadYourWritesToken: false
  write:
    providerAckInterpretation: "ACCEPTED_FOR_INDEXING"
    supportsConditionalVersion: false
  recovery:
    rebuildFromAuthority: true
    sourceEventRetentionDays: 14
  limits:
    maxTopK: 50
    maxInFlight: 16
    requestDeadlineMillis: 1500
~~~

This is strictly a **hypothetical contract example**, not a universal configuration or built-in SDK default. Setting `false` and ACK interpretations must derive from verified provider docs and observations—never tweaked arbitrarily to pass reviews.

### 17.2. Fail Startup When Required Capabilities Are Missing

Suppose a financial workflow requires `strongReadById` and `atomicCompareAndSet`. If the configured provider lacks them, startup/feature validation should **refuse to enable the feature** instead of running on eventual reads with `"sleep 50 ms"`.

Java model example:

~~~java
record StoreCapabilities(
        boolean exactLookup,
        boolean strongReadById,
        boolean conditionalVersionWrite,
        boolean bulkPerItemResults,
        boolean visibilityWatermark,
        boolean independentBackup) {}

record RequiredCapabilities(
        boolean strongReadById,
        boolean conditionalVersionWrite) {}

final class CapabilityValidator {
    static void require(
            StoreCapabilities actual,
            RequiredCapabilities required) {
        if (required.strongReadById()
                && !actual.strongReadById()) {
            throw new IllegalStateException(
                "Selected store cannot satisfy strong read contract");
        }
        if (required.conditionalVersionWrite()
                && !actual.conditionalVersionWrite()) {
            throw new IllegalStateException(
                "Selected store cannot satisfy CAS contract");
        }
    }
}
~~~

`StoreCapabilities` must come from **verified facts**, not hardcoded `true`. Where SDKs/protocols restrict capabilities by collection, namespace, index type, or region, map capabilities **per scope**.

### 17.3. Fallbacks Must Be Explicit and Bounded

If the vector store goes offline:

- **Semantic search** may return `DEPENDENCY_UNAVAILABLE` or stale cached results if the contract allows.
- **Exact entity lookups** can fall back to the authoritative source.
- **Permission/security checks** must use the authoritative source or fail closed.
- **Full data exports** should never degrade into interactive full scans.

Fallbacks must never turn a provider outage into an **unbounded full scan** against MongoDB, Cassandra, or Neo4j.

### 17.4. Contracts Must Be Versioned

When switching providers or upgrading `sdk-v1` to `sdk-v2`:

~~~text
contractVersion=2
  writeOutcome: ACKED_NOT_NECESSARILY_VISIBLE
  missingRead: MISS_OBSERVED
  searchApproximate: true
  supportsVersionGuard: checked
  visibilitySlo: measured
~~~

Changing `writeAcknowledged` to `acceptedAsync` alters application API semantics and must be treated as breaking/feature-gated if callers depend on prior behavior. Never swap SDK classes assuming business contracts remain unchanged.

## 18. Deadlines, Backpressure, Quotas, and Circuit Breakers

### 18.1. Three Budgets to Separate

| Budget | Example | Why Needed |
| --- | --- | --- |
| **Per-SDK request timeout** | 1 second | Prevents a single RPC from hanging indefinitely |
| **Overall application deadline** | 2 seconds | Stops retrying once caller budget expires |
| **Background retry age** | 15 minutes | Permits projection retries outside HTTP lifecycles |

An SDK with internal retries can exhaust the deadline even after the caller disconnects. A post-send timeout does not prove the server aborted the operation; async workflows need reconciliation.

### 18.2. Bound Fan-Out

Suppose an endpoint requests:

~~~text
10 devices
x 7 days
x 8 time-series shards
= 560 logical reads
~~~

One application API call can trigger **560 provider requests**. Unbounded futures merely shift bottlenecks from thread blocking to I/O, memory, and throttling. Hard-cap fan-out dimensions before issuing SDK calls, use bounded queues, per-tenant/provider semaphores, and backpressure under load.

### 18.3. Circuit Breakers Do Not Replace Source Reconciliation

Circuit breakers relieve pressure on failing dependencies. When a breaker opens:

- Reads can fail fast or serve cached results **explicitly labeled stale**.
- Projection writes can remain as durable events awaiting workers later.
- Never mark indexing successful when no request was sent.
- Never drop outbox events merely because the circuit breaker rejected calls.

Breaker states (`CLOSED`/`HALF_OPEN`/`OPEN`) say nothing about record durability; they govern load shedding and availability.

### 18.4. Never Turn 429s into a Positive Feedback Loop

~~~text
Provider 429
  -> app retries immediately
  -> increases concurrency
  -> more provider 429s
  -> backlog + OOM
~~~

Mitigation: exponential backoff + jitter, shrink in-flight limits, maintain bounded/durable queues, monitor pressure metrics, and alert. Auto-scaling worker concurrency while a provider rejects requests usually backfires.

### 18.5. Increasing Timeouts Does Not Create Consistency

Waiting an extra 200 ms may **raise the odds** an eventual projection becomes visible, but does not establish `read-your-writes` or strong reads when unsupported by the provider. Where guarantees are required, read from the source of truth or use a verified visibility barrier with a deadline and `ReadNotReady` handling.

## 19. Security and Data Governance in Adapters

### 19.1. Tenants, Namespaces, and Indexes Are Access Boundaries

A namespace:

~~~text
manuals/factory-a/manual-v3
~~~

encodes tenant and embedding model. Never accept raw `namespace` or `targetCollection` from caller input and query with a global super-key. Adapters construct namespaces from:

1. Authenticated tenant.
2. Allowlisted model/index generation.
3. Authoritative config.
4. Collision-free encoding rules.

### 19.2. Secrets, TLS, Regions, and Retention

- Load credentials via secret managers / workload identities; never hardcode.
- Enforce TLS with certificate validation; never disable checks to work around staging errors.
- Enforce region/data residency per tenant and regulation.
- Scope RBAC/permissions per collection/index/namespace where supported.
- Verify encryption in transit and at rest per contract.
- Scrub and apply retention to logs/error payloads.
- Apply separate permissions and retention to backups/DLQs/event logs; never treat index deletion as erasing all copies.

### 19.3. Embeddings Can Leak Information

Embeddings are not automatically harmless. They can encode traces of sensitive text exploitable via similarity probing or inversion in certain scenarios. Design controls:

- Never index prohibited or unauthorized data.
- Classify embeddings and metadata at appropriate sensitivity levels.
- Consider masking/PII reduction prior to embedding.
- Enforce tenancy and roles on vector queries.
- Support erasure and auditing across older embedding generations too.

### 19.4. Never Log Raw Exceptions Containing Sensitive Data

SDK exceptions can carry raw request payloads, signed URLs with tokens, metadata filters, document IDs, and tenants. Log:

~~~text
provider=vector-a
operation=upsert
errorCategory=THROTTLED
requestId=req-7f...
attempt=2
schemaGeneration=manual-v3
~~~

and never place raw embeddings or source documents into metric labels. Use low-cardinality dimensions for metrics and protected correlation IDs for traces.

## 20. Migrations and SDK Upgrades: Data Does Not Migrate Itself

### 20.1. Upgrading SDK Versions for the Same Provider

SDK upgrades can alter:

- Default retries, timeouts, and connection pooling.
- HTTP status parsing and exception hierarchies.
- Bulk response ordering/context.
- Timestamp and floating-point vector serialization.
- Authentication and region routing.
- Pagination/cursor contracts.

Run **contract tests** against the new adapter rather than merely fixing imports until code compiles.

### 20.2. Switching Providers or Index Generations

A migration plan:

~~~text
Current: VectorStore A, index/manual-v3
Target:  VectorStore B, index/manual-v4

1. Verify capabilities + data residency.
2. Define target schema/metric/model generation.
3. Build target collection and indexing worker.
4. Backfill from authoritative source with checkpoint.
5. Replay source events after checkpoint.
6. Reconcile deletes and source versions.
7. Evaluate ANN recall + filter correctness.
8. Switch a controlled share of query traffic.
9. Check freshness/latency/cost/authorization.
10. Cut over with rollback and retention plan.
~~~

Never "copy all vectors from Store A to Store B" if the embedding model or metadata mapping changed; **re-embed from source** when required. Nor rely solely on upsert ACK counts to prove the new index is complete.

### 20.3. Recoverability Depends on Event Retention

If the source event log retains only 3 days while backfill takes 7 days, events emitted during backfill can expire before consumers process them. Verify:

- Resume checkpoints remain valid.
- Log retention exceeds backfill duration plus expected outage margins.
- Snapshot watermarks capture exact deltas.
- Post-cutover source reconciliation catches discrepancies.

Saving a small amount on event retention can forfeit reliable projection rebuilds.

### 20.4. Dual-Write Has Failure Windows

~~~text
upsert provider A -> ACK
upsert provider B -> TIMEOUT
~~~

Never run two SDK calls in a controller and claim atomicity. For migrations, rely on source versions, durable outboxes, and independent A/B progress tracking. When B times out, use idempotent/version-aware reconciliation—never declare B definitely failed or emit a brand-new operation unconditionally.

### 20.5. Runtime Data-Model Mismatch Risk

If readers query `model-v4` while writers still upsert `model-v3`, both APIs may succeed while search relevance collapses. Scope model generations via versioned namespaces/aliases and explicit contracts; enforce compatibility gates pre-rollout instead of assuming matching dimensions mean compatible embeddings.

## 21. Observability: Proving Consistency and Durability Limits

### 21.1. Separate Request Telemetry from Data Telemetry

An SDK can report **low latency** while the projection is **minutes behind**. Track both:

| Group | Metric | Purpose |
| --- | --- | --- |
| Transport | `sdk_request_latency_seconds` p50/p95/p99 | Latency of SDK calls |
| Transport | `sdk_requests_total{outcome}` | ACK, accepted async, rejected, unknown |
| Failure | `sdk_errors_total{category}` | 400/401/403/409/429/5xx/timeout by class |
| Retry | `sdk_retry_attempts_total` | Detect retry storms |
| Load | `sdk_inflight_requests` | Backpressure / concurrency |
| Load | `sdk_queue_depth` | Worker backlog |
| Data | `projection_lag_seconds` | Source-to-projection delay |
| Data | `projection_version_gap` | Meaningful entity version lag |
| Data | `missing_projection_count` | Items present at source, missing in reconciliation sample |
| Data | `stale_projection_count` | Index lagging behind source version |
| Data | `unauthorized_hit_filtered_total` | Hits dropped after source permission check |
| Data | `ann_recall_at_k` | Retrieval quality on benchmark |
| Recovery | `backup_restore_duration_seconds` | Time to complete restore drills |
| Recovery | `recovered_data_gap_seconds` | Time-window data loss observed in restore drills |
| Lifecycle | `dlq_pending_events` | Events needing intervention before indexing |

SDK request latency differs from **time-to-search-visible**, and backup job success differs from **verified restorability**.

### 21.2. Never Use High-Cardinality Labels

Never emit raw:

~~~text
tenantId
documentId
embedding contents
timestamp nanoseconds
operationId
access token
~~~

as metric labels. Use:

~~~text
provider=vector-a
operation=upsert
collectionType=manuals
errorCategory=THROTTLED
outcome=UNKNOWN
schemaGeneration=manual-v3
~~~

Correlation IDs belong in protected traces and logs, not exploding time-series metric cardinality.

### 21.3. Tracing an Operation Across Stores

~~~text
traceId=...
  sourceCommit: MongoDB version=42 committed
  outboxEnqueue: eventId=evt-117
  queueConsume: attempt=1
  adapterUpsert: providerRequestId=req-7f, ACK
  projectionReadback: observedVersion=41 (lag)
  projectionReadback: observedVersion=42 (visible)
  checkpoint: durable outcome persisted
~~~

Never log `indexed=true` before the adapter has real supporting evidence. **Provider request IDs** aid debugging, but do not prove replication or restorability.

### 21.4. Define Actionable Alerts

Examples:

1. `projection_lag_seconds` persistently exceeds SLO: inspect queue/ingest pressure.
2. `WriteIndeterminate` rises: inspect network/timeouts and reconciliation.
3. `THROTTLED` rises: reduce concurrency, inspect hot partitions/quotas.
4. `dlq_pending_events` rises: inspect schema transforms, dimension/model mismatches.
5. `stale_projection_count` rises: inspect event ordering and source versions.
6. Backup restore drill fails RPO/RTO: block durability claims against targets.
7. `ann_recall_at_k` drops post-migration: roll back or retune configuration.
8. Revoked permissions still expose search hits: treat as a **security incident**, not routine eventual lag.

### 21.5. Measure Time Within Compatible Domains

A source version compares only within the same aggregate/version domain. Similarly, subtracting wall-clock timestamps across skewed servers can go negative. Use:

- Monotonic clocks for in-process durations.
- Server timestamps with documented sources and uncertainty.
- Separate event time and ingest time.
- End-to-end synthetic probes that write a test item and measure bounded visibility lag.

An SLO is never proven by subtracting mismatched clocks.

## 22. Testing SDK Contracts, Consistency, and Durability

### 22.1. Three Complementary Testing Layers

| Layer | What It Tests | What It Cannot Prove |
| --- | --- | --- |
| Unit tests with fake SDK | DTOs, typed outcomes, parsing, retry classification, tenant scoping | Replica lag, real durability/backups |
| Integration tests with real provider/version | SDK behavior, exact reads, index visibility, mapping, constraints, error semantics | Region-wide DR if running a single node |
| Failure/recovery drills | Node loss, network partitions, restores, replays, RPO/RTO, source reconciliation | Every future outage won't match a single drill |

Never treat a unit test with `fakeSdk.success=true` as proof that "vectors are durable".

### 22.2. Unit Tests for ACK Outcomes

Example for `VendorVectorIndexAdapter` from Section 9 (JUnit 5):

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class VendorAdapterTest {
    static final class FakeSdk implements VendorVectorSdk {
        VendorWriteReply reply;
        RuntimeException failure;

        @Override
        public VendorWriteReply upsert(
                VendorVectorPayload payload, Duration timeout) {
            if (failure != null) throw failure;
            return reply;
        }

        @Override
        public VendorReadReply fetchById(
                String namespace, String id, Duration timeout) {
            return new VendorReadReply(
                false, namespace, id, 0, Map.of());
        }
    }

    static UpsertManualVector command() {
        return new UpsertManualVector(
            "evt-117", "factory-a", "manual-17", 42,
            "manual-v3", List.of(0.3f, -0.4f),
            Map.of("kind", "manual"));
    }

    @Test
    void acknowledgementIsNotCalledSearchVisibility() {
        FakeSdk fake = new FakeSdk();
        fake.reply = new VendorWriteReply(
            200, "provider-req-7", null);

        var adapter = new VendorVectorIndexAdapter(
            fake, Duration.ofSeconds(1));

        WriteResult result = adapter.upsert(command());
        assertInstanceOf(WriteAcknowledged.class, result);
        assertEquals(42, ((WriteAcknowledged) result).sourceVersion());
    }

    @Test
    void transportFailureMustNotBecomeNotFoundOrSuccess() {
        FakeSdk fake = new FakeSdk();
        fake.failure = new RuntimeException("socket timeout");

        var adapter = new VendorVectorIndexAdapter(
            fake, Duration.ofSeconds(1));

        assertInstanceOf(
            WriteIndeterminate.class, adapter.upsert(command()));
    }

    @Test
    void validationStatusMustNotBecomeAutomaticRetry() {
        FakeSdk fake = new FakeSdk();
        fake.reply = new VendorWriteReply(400, "r", null);

        var adapter = new VendorVectorIndexAdapter(
            fake, Duration.ofSeconds(1));

        assertInstanceOf(
            WriteRejected.class, adapter.upsert(command()));
    }
}
~~~

These tests verify only the **illustrative adapter's contract**. Against a real SDK, write integration tests for exact response codes/exceptions and the provider's true `write ACK` scope.

### 22.3. Integration Test Matrix

| Scenario | Correct Outcome |
| --- | --- |
| New upsert with stable ID | Appropriate ACK/accepted status, no overstated visibility |
| Upsert returns 202 | `WriteAcceptedAsync` and tracking/progress contract |
| Post-send upsert timeout | `WriteIndeterminate`, operation ID unchanged |
| SDK reports 429 | Budgeted retry with jitter, no storm |
| Vector dimension mismatch | Rejected/permanent, no infinite retry |
| Exact read from eventual replica right after write | Miss possible; never mapped as source deleted |
| Provider exposes visibility token | Barrier tested for namespace/version |
| ANN returns 0 hits while exact ID lookup succeeds | Not treated as durability loss; check recall/filters |
| Search visibility after ACK | Measured real latency; don't assert immediately and call it failed |
| Time-series late event | Event-time query updates per policy |
| Two points sharing timestamp/tags | Duplicate/overwrite semantics verified |
| Raw TTL expired | API does not return fake raw data from rollups |
| One bulk item fails | Per-item outcomes returned; only eligible subset retried |
| Stale retry v41 after v42 | Does not overwrite newer version, or divergence caught for repair |
| Delete v43 then stale upsert v42 | No resurrection per version/tombstone policy |
| Identical ID across tenants | Never accesses other tenant's data |
| SDK upgrade | Contract compatibility tests pass |
| Provider lacks strong reads | Required capability rejected |
| Search quota / topK exceeded | Validation/bounded work enforced per contract |

### 22.4. Fault Injection

In an authorized environment:

~~~text
case A:
  Provider applies write then drops response.
  Java must return UNKNOWN/INDETERMINATE, never definite FAILED.

case B:
  Event v42 writes before v41, then v41 retries.
  Final source projection must not regress to v41.

case C:
  Projection index restored to an old snapshot.
  Replay events and tombstones from source checkpoint.

case D:
  A replica serves lagging reads.
  Caller specifying requiredVersion detects lag or falls back.

case E:
  Overload returns 429.
  Bounded queues/backoff prevent retry storms.
~~~

Never induce failovers or chaos in production without operational plans and authorization. Assert **end states and invariants**, not merely exception class names.

### 22.5. Measure Real Restores Instead of Trusting Descriptions

A runbook rehearsal:

1. Pick an isolated test namespace/index and versioned test source data.
2. Create a restore point/snapshot per provider.
3. Write additional post-snapshot events, including deletes and valid re-creations.
4. Restore into an isolated test environment without overwriting other data.
5. Replay post-snapshot events/CDC within permitted scope.
6. Compare entity counts, `sourceVersion`s, and checksums across samples.
7. Measure time-to-query-ready and source-to-search lag.
8. Assess RPO/RTO and rollback-stop criteria.

An existing snapshot file **does not prove** restorability, nor that post-snapshot events recover automatically.

### 22.6. Testing Access Control with a Lagging Index

1. Index a Tenant A document so it is searchable.
2. Revoke User X's access at the source.
3. Intentionally delay the projection's permission event.
4. User X calls semantic search/hydration.
5. The API **must not expose sensitive content** to X when the contract mandates authoritative source checks.

This is a security test, not merely a consistency test; acceptable data projection lag **must never** justify authorization leaks.

## 23. Case Study: Multi-Store Equipment Maintenance Assistant

### 23.1. Context

A manufacturing company operates:

| Store | Data | Role |
| --- | --- | --- |
| MongoDB | Equipment records, permissions, doc versions | **Authoritative** for metadata/records |
| Cassandra | Raw/time-partitioned telemetry | Stores events and queries by device/time |
| Redis | Short-lived alert state cache | Speedup, potentially stale |
| Neo4j | Device–site–technician relationships | Graph, independent transactions |
| Vector store | Embeddings of manuals and repair guides | Semantic search projection |
| Dedicated time-series store | Downsampled/rolled-up temperature, vibration | Analytical projection |
| Java service | API orchestration, adapters, outbox, authorization | Business contracts |

The system must answer:

> "`pump-07` vibrated heavily over the last 30 minutes—find relevant repair manuals and check who is authorized to view them."

### 23.2. Requests Have Different Trust Requirements

| Question | Data Path | Limits to Disclose |
| --- | --- | --- |
| Read 30 minutes of readings | Cassandra/time-series | Possible late events; raw vs rollup |
| Find 5 similar manuals | Vector ANN | Potentially incomplete/stale/approximate |
| Check which site owns the device | Neo4j or authoritative state per design | Causal/replica and graph projection lag |
| Verify manual download rights | MongoDB/authorization authority | Never trust stale vector metadata |
| Confirm newly uploaded manual is searchable | Projection version/watermark or visibility probe | Source commit != vector upsert != visible |

### 23.3. Manual Write Flow

~~~text
Admin uploads manual m-17 (version 42)
  |
  v
Validate metadata/access + MongoDB commit
  |
  v
Outbox ManualChanged(m-17, sourceVersion=42, modelVersion=3)
  |
  v
Embedding generation -> vector command with stable opId
  |
  v
VectorIndexPort.upsert()
  |
  +-- ACK -> record provider stage
  +-- 202 -> track async status
  +-- 429 -> bounded retry queue
  +-- 400 dimension mismatch -> DLQ + schema fix
  +-- timeout -> UNKNOWN, reconcile/replay-safe
  |
  v
Visibility validation / source-version reconciliation
  |
  v
Projection lag/quality metrics + API freshness status
~~~

Never mark `manualSearchReady=true` in MongoDB right after dispatching the SDK call if the product requires **confirmed searchability**. Establish reliable visibility confirmation matched to provider capabilities.

### 23.4. Secure Query Flow

~~~text
User -> GET /manuals/semantic-search
  |
  v
Authenticated tenant + role
  |
  v
VectorStore ANN search (maxTopK bounded)
  |
  v
Candidate IDs, scores, sourceVersions
  |
  v
Authoritative source fetch / permission filter
  |
  v
Return safe snippets + approximate/freshness labels
~~~

Tenant vector metadata filters are still necessary to bound scope, yet **insufficient** when manual permissions recently changed at source and the vector projection lags.

### 23.5. A Typical Incident

Suppose:

~~~text
10:00:00  Manual m-17 v42 uploaded, MongoDB ACK.
10:00:01  Vector upsert accepted, returns 202.
10:00:02  User searches, ANN does not return m-17.
10:00:03  Indexer retries after 429, then gets ACK.
10:00:05  Index refresh completes.
10:00:08  User searches again, receives m-17.
~~~

There was no evidence at 10:00:02 that v42 **had never been saved** merely because ANN didn't return it. Separate async acceptance, retry outcomes, search visibility, and retrieval quality.

If later a vector query returns `m-17 v42` while MongoDB already moved to `v43` and revoked access, the endpoint must still check the source before serving content.

### 23.6. If the Vector Index Is Completely Lost

Recovery steps:

1. Recreate the collection under the managed embedding model/schema.
2. Snapshot active manuals from MongoDB with a checkpoint.
3. Recompute embeddings if needed (or load verified embedding snapshots).
4. Replay post-snapshot outbox events, including deletes.
5. Enforce version guards and generations.
6. Verify completeness, Recall@K, and permission filtering.
7. Reopen traffic behind feature gates once SLOs pass.

The business does not lose authoritative data if the vector store is a rebuildable projection, **yet search remains down during RTO**, re-embedding incurs cost, and projection RPO can still fail if event log retention was too short.

### 23.7. What Is Actually Guaranteed?

Proposed contract:

~~~text
Source metadata:
  MongoDB is authoritative, carrying operation IDs and sourceVersion.

Vector index:
  Best-effort near-real-time projection, ANN approximate.
  Not source of truth for permissions or deletions.

Time-series analytics:
  Rollups have explicit late-data windows and separate raw retention.

Cross-store:
  No shared ACID transactions.
  Outbox/retry/reconciliation ensures eventual event processing accountability.

Durability:
  Per store contract and restore drills.
  Never infer every ACK is backed up or search-visible.
~~~

This is an **architectural statement template**; replace with verified store capabilities and SLOs before issuing product commitments.

## 24. Exercises and Solutions

### 24.1. Distinguishing Four Write Outcomes

An adapter returns:

~~~text
A: WriteAcknowledged(op-1, req-101, version 42)
B: WriteAcceptedAsync(op-2, tracking-11)
C: WriteRetrySuggested(op-3, THROTTLED, mayHaveApplied=true)
D: WriteIndeterminate(op-4, TRANSPORT_TIMEOUT)
~~~

**Question:** Which operations are definitely searchable and durable across a region disaster?

**Answer:** **None of them** have enough evidence from those four outcomes alone. A is an ACK per provider contract; B is only asynchronously accepted; C/D have unknown outcomes. Search visibility, durability scope, and recoverability must be verified separately.

### 24.2. Empty Vector Query

**Question:** Is `semanticSearch(topK=10)` returning 0 hits enough to return HTTP `404 Manual does not exist`?

**Answer:** No. Possible causes include ANN recall, score thresholds, filters, embedding model mismatches, index lag, or genuine absence. For exact ID/existence checks, read the authoritative source or an exact lookup per contract.

### 24.3. Post-Upsert Timeout

**Question:** Should you generate a fresh `UUID.randomUUID()` and re-upsert manual `m-17`?

**Answer:** Not for the same business operation. Keep a stable operation ID, deterministic document ID, source version, and replay-safe writes; if the provider lacks version guards, serialize per key and reconcile.

### 24.4. Newer Data Can Be Overwritten

~~~text
Worker 1 sends document v42.
Worker 2 sends document v43.
Worker 1 times out and retries v42 after v43.
~~~

**Question:** Is a stable `_id` alone sufficient?

**Answer:** No. A stable `_id` prevents duplicate documents, but unconditional upserts can overwrite v43 with v42. Use version guards, ordering, or verified repair jobs, and document sink limitations explicitly.

### 24.5. Read Miss vs Read Unavailable

**Question:** May an adapter do `catch (Exception) { return Optional.empty(); }`?

**Answer:** No. Distinguish scoped misses, version-evidenced not-ready, unavailable, and indeterminate outcomes. Masking timeouts as missing leads callers to delete or duplicate records.

### 24.6. Two-Region Durability

**Question:** Because a provider runs three replicas, can you claim "zero data loss if an entire region fails"?

**Answer:** No. You must inspect replica placement, sync/async mode, ACK level, backups/cross-region copies, RPO/RTO, and restore drills. Three replicas in one failure domain do not survive a regional outage.

### 24.7. Time-Series Late Event

**Question:** Why can querying `08:30–09:00` return different point counts at `09:01` vs `09:10`?

**Answer:** An event observed at `08:35` may arrive late due to network/device downtime; rollups also obey watermarks/lateness. Explicit contracts are needed for event time, ingest time, late-data windows, and raw/rollup retention.

### 24.8. Vector Model Migration

**Question:** Why is matching 768 dimensions insufficient to query `model-v4` against a `model-v3` index?

**Answer:** Two models construct different embedding spaces even at identical dimensions. Use generations/versions, re-embedding, and relevance/recall benchmarks before cutover.

### 24.9. Source Event Checkpointing

~~~text
Offset 101 applied.
Offset 102 retryable 429.
Offset 103 applied.
~~~

**Question:** Can you commit offset 104?

**Answer:** Not merely because 101 and 103 succeeded. Either resolve 102 or durably hand it off to an owned retry queue before advancing checkpoints per source semantics.

### 24.10. Access Revoked

**Question:** The vector index payload says `allowed=true`, while the source just revoked access. May the manual be downloaded?

**Answer:** Under contracts requiring authoritative authorization, **no**. Verify permissions at the source/authorization service or fail closed; index lag never grants access.

### 24.11. SDK Version Upgrade

**Question:** If a new client internally retries 3 times while the app still retries 5 times, what must be checked?

**Answer:** Total attempts, deadlines, and load amplification during 429s/timeouts; separate internal retries from business replays, update configuration, and run contract tests.

### 24.12. Restore Drill

**Question:** A snapshot ran at 02:00, a crash happened at 02:15, and restore finished at 03:00; can you declare `RPO=0` just because restore succeeded?

**Answer:** No. Reconcile writes between `02:00–02:15` and replayable event logs. RPO measures net lost/unrecoverable data over a disaster scenario, not how long snapshot restoration took.

### 24.13. Designing a Java Port

**Prompt:** Design `DeviceManualSearchPort` returning 10 candidates with explicit model, index generation, approximate flag, and freshness evidence. Require a source authorization check before exposing content.

**Hint:** Return a `SearchResult` carrying `List<SearchHit>`, metadata, and freshness state; the service hydrates from source authority and filters permissions. Never return raw vendor SDK responses directly from controllers.

### 24.14. Writing a Capability Matrix

**Prompt:** Compare two candidate providers on exact ID lookup, version guards, read-your-writes, visibility tokens, 429/timeout semantics, backups, and data residency.

**Hint:** Use `Verified/Unsupported/Unknown`, recording doc links, verification date, version, and deployment. Never mark `true` from unverified marketing claims lacking scope.

### 24.15. Synthesis Exercise

Design a pipeline:

~~~text
MongoDB source -> outbox -> Java worker
  -> Vector index + Time-series rollup
  -> Search API + authorization
~~~

Requirements:

1. Every event carries `sourceVersion` and a stable `operationId`.
2. SDK calls return typed outcomes and error classifications.
3. Retries enforce bounds, backoff, and durable queue handoff.
4. Checkpoints never advance past unresolved events.
5. Late updates never overwrite newer projections.
6. Empty search results never count as proof of source absence.
7. Clear deletion, tombstone, and restore workflows exist.
8. Integration/fault tests and separate lag/quality/recovery SLOs are defined.

**Pass criteria:** the design explicitly states **what is guaranteed, backed by what evidence, within which scope, and how indeterminate outcomes are handled**. Drawing `Service -> SDK -> Database` does not meet requirements.

## 25. Pre-Integration Review Checklist for Specialized Store SDKs

1. **Authoritative sources identified** per entity and invariant.
2. **Never expose vendor SDK types** directly to controllers or application domain.
3. **Ports designed around use cases**, not `execute(Object)`.
4. **Capability matrix verified** for the exact provider, version, and topology.
5. **Never claim strong reads if unsupported by the provider**.
6. **ACKs documented at the exact step**: accepted, committed, replicated, or visible per contract.
7. **Durability scoped to failure modes and RPO/RTO**, never just `durable=true`.
8. **Replication never confused with backups**.
9. **Search visibility separated from write ACKs**.
10. **ANN recall separated from consistency/freshness**.
11. **Vector models, metrics, dimensions, and namespaces versioned**.
12. **Time-series raw, rollups, late events, timezones, and retention clear**.
13. **Read misses never disguise timeouts or stale projections**.
14. **Typed outcomes separate acknowledged, accepted, retryable, rejected, and unknown**.
15. **Operation ID and document ID assigned distinct roles**.
16. **Source versions block stale events where supported**; missing guards have documented limits.
17. **Retries only on eligible errors, bounded by budget/jitter/deadline**.
18. **SDK internal retries controlled** so attempts don't multiply unboundedly.
19. **Non-idempotent appends/increments protected by dedupe or authoritative sources**.
20. **Bulk calls return per-item outcomes**, not a single batch flag.
21. **Outbox/CDC checkpoints never advance past unhandled events**.
22. **Tombstones/deletes and rebuilds handle out-of-order events**.
23. **APIs report partial/stale/not-ready appropriately**, never silently claiming data absent.
24. **Auth, tenant namespaces, and IAM/RBAC never trust unverified user inputs**.
25. **Sensitive permissions verified against the authority** when needed.
26. **TLS, credential management, data residency, and PII retention verified**.
27. **SDK lifecycles, connection pools, timeouts, and concurrency bounded**.
28. **Fallbacks never widen into full-corpus scans**.
29. **Metrics measure transport, data lag, retrieval quality, and recovery separately**.
30. **Contract tests, provider integration tests, and fault injection implemented**.
31. **Restore drills verify RPO/RTO and source replay**.
32. **Migrations include versioned schemas/indexes and rollback plans**, not merely bumped SDK dependencies.

## 26. Conclusion

**Wrapping a specialized store's SDK** is not merely hiding vendor class names behind a Java interface. Its real value is **turning opaque distributed behaviors into explicit contracts**: a write may be accepted yet not yet searchable; a read miss may reflect projection lag; an ANN query can skip true candidates despite the data existing; an ACK proves neither backups nor cross-region safety. **Consistency**, **durability**, **freshness**, and **retrieval quality** must be evaluated independently.

Ports and adapters should return **meaningful typed results**, `sourceVersion`s, stable `operationId`s, and SDK-specific error mappings; retries need budgets, idempotency, and reconciliation. When connecting MongoDB, Redis, Cassandra, and Neo4j with vector, time-series, and search stores, designate **authoritative sources** and rely on outboxes/CDC, safe checkpoints, and reconciliation rather than assuming cross-store transactions. Any claims around read-your-writes, write ACKs, replica recovery, or RPO/RTO must be grounded in **verified provider capabilities, deployment configuration, and recovery drills**. A sound Java abstraction never overpromises: it tells callers and business layers **what happened, what could not be verified, and what to do next**.

## References and Verification Guides

- [Apache Cassandra documentation](https://cassandra.apache.org/doc/latest/) — consistency levels, replica behavior, durability, and repair by release.
- [MongoDB consistency and read/write concerns](https://www.mongodb.com/docs/manual/reference/read-concern/) — read concern, write concern, and replica semantics.
- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — SDK, Bulk API, index/search, and refresh behavior.
- [OpenSearch documentation](https://docs.opensearch.org/latest/) — search/index APIs and error handling by release.
- [Redis persistence documentation](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB/AOF durability and trade-offs.
- [Neo4j Java Driver documentation](https://neo4j.com/docs/java-manual/current/) — transactions, retries, bookmarks, and session lifecycles.
- [AWS DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html) — scope of strong/eventual reads across tables and indexes.

These links provide foundational references for their respective concepts; **capabilities of any specific vector or time-series provider must be verified directly for your exact version, deployment type, account/region, topology, and service tier**, rather than extrapolated from other NoSQL stores.
