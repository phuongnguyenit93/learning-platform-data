# Read-After-Write Behavior and Consistency Levels by Store

In a RAG application, a user may add or update a document and immediately search for it. If the write operation returned success yet an immediate query does not see the new data, the application may answer from a stale version or falsely report that the document does not exist. This behavior relates to **read-after-write consistency** and the consistency levels offered by the vector database.

Qdrant and Milvus solve this problem with two different models. Qdrant provides separate controls for write acknowledgment, write ordering, and replica reads. Milvus defines consistency levels such as `Strong`, `Session`, `Bounded`, and `Eventually`, grounded in timestamp guarantees. Spring AI provides the shared `VectorStore` abstraction, though not every database-native option appears in `SearchRequest`.

## 1. What Is Read-After-Write?

Read-after-write is the property that a read operation performed after a successful write can observe the outcome of that write. For example:

1. The application adds document `policy-001` to the vector store.
2. The add call returns success.
3. The application immediately searches or reads back `policy-001`.
4. The read result must reflect the newly written version according to the consistency level chosen by the application.

In a distributed system, data may be replicated across multiple nodes. One node may have received and applied an update while another has not finished processing it. If a query is routed to an out-of-date node, the application may read stale data.

Concepts to distinguish:

| Concept | Meaning |
|---|---|
| Write acknowledged | The server received and acknowledged the write request; not necessarily applied on every replica yet |
| Write applied | The change has been applied according to write semantics and database configuration |
| Read-after-write | A read following a write sees the written change within the selected guarantee scope |
| Read-your-writes | A client/session reads changes written by that same client/session |
| Strong consistency | Reads at the latest system-guaranteed data point, often requiring nodes/replicas to catch up |
| Eventual consistency | Replicas converge if no new updates occur, though current reads may miss recent writes |

A write request returning success does not automatically mean every node in the cluster is synchronized. You must examine what the database is acknowledging, how many replicas must confirm, and which policy governs read queries.

## 2. Read-After-Write in Spring AI VectorStore

Spring AI provides a shared API for adding and searching documents:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexService {

    private final VectorStore vectorStore;

    public KnowledgeIndexService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> addThenSearch() {
        Document document = new Document(
            "policy-001",
            "Production access permissions must be approved.",
            Map.of("category", "access-control", "status", "published")
        );

        vectorStore.add(List.of(document));

        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("Who approves production access permissions?")
                .topK(5)
                .build()
        );
    }
}
```

This code shows the call sequence in an application. However, `VectorStore.add()` and `similaritySearch()` do not enforce an identical consistency contract across all backends. Actual guarantees depend on the implementation, cluster configuration, client SDK, and native parameters sent to the database.

Additionally, a similarity search query is not an exact existence check. A newly written document might already exist yet miss the top-k due to embeddings, thresholds, metadata filters, or competing data. When testing read-after-write, fetch by ID/primary key via a native API or exact ID lookup first, and only then verify discoverability via similarity search.

## 3. Qdrant: Three Mechanisms Controlling Consistency

Qdrant separates guarantees into three primary options:

1. `wait`: whether the write waits until changes are applied or returns once the server acknowledges receiving the request.
2. `write_consistency_factor`: how many replicas must confirm a write before it is considered successful.
3. `ordering`: dictates the execution order of writes through a leader.

For reads, Qdrant provides the `consistency` parameter to choose how results are aggregated across replicas. These parameters address distinct concerns and must be combined according to application requirements.

### 3.1. wait: Waiting for Writes to Be Applied

The Qdrant write API supports `wait`:

- `wait=true`: returns only after the operation's changes have been applied.
- `wait=false`: returns once the server acknowledges receiving the operation; processing may continue asynchronously.

REST API example:

```bash
curl -X PUT \
  'http://localhost:6333/collections/knowledge/points?wait=true' \
  -H 'Content-Type: application/json' \
  -d '{
    "points": [
      {
        "id": "policy-001",
        "vector": [0.12, 0.34, 0.56, 0.78],
        "payload": {
          "doc_content": "Production access permissions must be approved.",
          "category": "access-control"
        }
      }
    ]
  }'
```

`wait=true` tells the application that the operation has been applied under Qdrant's semantics before moving to the next step. It does not replace `write_consistency_factor`, does not automatically pick `ordering=strong`, and does not force subsequent reads to query all replicas. Therefore, never interpret `wait=true` as a guarantee that every replica in the cluster holds identical data.

A common pitfall is assuming calling `.get()` on the Java client's `ListenableFuture` is enough—that only waits for the future to complete client-side. It does not prove the native request was sent with `wait=true`; inspect the actual request or API overload in use. The Qdrant Java client provides overloads accepting native requests, allowing explicit fields on `UpsertPoints`.

### 3.2. write_consistency_factor: Replicas Confirming a Write

`write_consistency_factor` is the number of replicas that must acknowledge a write before Qdrant returns success. The default is 1 and cannot exceed the shard's replica count.

Example creating a collection with two replicas and requiring both to confirm writes:

```json
{
  "vectors": {
    "size": 1536,
    "distance": "Cosine"
  },
  "replication_factor": 2,
  "write_consistency_factor": 2
}
```

If active replicas fall below the write consistency factor, write operations may fail. An operation might already be applied on a subset of replicas before returning an error; the application should perform controlled retries and use stable IDs for idempotent upserts.

Increasing `write_consistency_factor` strengthens write confirmation across replicas, but reduces write availability when replicas go down and can increase latency. Choose the value based on replication factor, SLAs, and cluster fault tolerance.

### 3.3. ordering: Ordering of Write Operations

Qdrant supports three ordering modes:

| Value | Behavior | Trade-off |
|---|---|---|
| `weak` | Default; no extra ordering guarantee, writes may be reordered | Higher throughput |
| `medium` | Serializes operations through a dynamically elected leader | Brief inconsistency possible during leader changes |
| `strong` | Serializes through a permanent leader; replicas apply concurrent writes in the same order | Writes may fail if the permanent leader is unavailable |

Example:

```bash
curl -X PUT \
  'http://localhost:6333/collections/knowledge/points?wait=true&ordering=strong' \
  -H 'Content-Type: application/json' \
  -d '{
    "points": [
      {
        "id": "policy-001",
        "vector": [0.12, 0.34, 0.56, 0.78],
        "payload": {"doc_content": "New policy version", "version": 2}
      }
    ]
  }'
```

`ordering=strong` resolves write ordering across replicas, especially when multiple writers concurrently update the same point. It does not replace `write_consistency_factor` or read consistency. When you need write confirmation, serialized updates, and consistent cluster reads, configure all three mechanisms appropriately.

### 3.4. Qdrant Read Consistency

Qdrant search/retrieve operations support the `consistency` parameter:

| Value | Result Selection Behavior |
|---|---|
| `1`, `2`, `3`, ... | Queries the specified number of replicas; returns only points present on all queried replicas |
| `majority` | Queries all replicas and returns points present on a majority; values follow the majority |
| `quorum` | Queries a majority subset of replicas and returns points present on all replicas in the selected subset |
| `all` | Queries all replicas and returns only points present on every replica |

The default is `1`, meaning reading from a single replica. This optimizes latency, but two consecutive reads may observe different results if replicas are out of sync. `majority` selects the state held by a majority of replicas; `all` is stricter but may drop points not yet present on one replica.

Example reading via Qdrant Query API with majority consistency:

```bash
curl -X POST \
  'http://localhost:6333/collections/knowledge/points/query?consistency=majority' \
  -H 'Content-Type: application/json' \
  -d '{
    "query": [0.12, 0.34, 0.56, 0.78],
    "limit": 5,
    "with_payload": true
  }'
```

Read consistency can increase load because Qdrant must query multiple replicas and reconcile results. Do not set `all` on every query just to handle a single write-then-read flow; choose the level suited to business needs and enable it only where needed.

### 3.5. Combining Qdrant Options for Read-After-Write

A cluster write-then-read flow can be designed as follows:

1. Write points with `wait=true` to wait for the operation to be applied.
2. Choose an appropriate `write_consistency_factor` to require enough replica confirmations.
3. If multiple writers can update the same ID, use `ordering=medium` or `ordering=strong` as ordering requires.
4. Read back with `consistency=majority` or another suitable level.
5. When exact verification of a newly written document is needed, read by ID and check `version` in the payload.

No single setting replaces all of these steps. `wait`, `write_consistency_factor`, `ordering`, and read `consistency` carry distinct meanings.

## 4. Milvus: Consistency Levels and GuaranteeTs

Milvus provides four standard consistency levels: `Strong`, `Session`, `Bounded` (bounded staleness), and `Eventually`. Milvus uses timestamps to determine the data point a query must observe.

Every DML operation such as insert, upsert, or delete is assigned a timestamp. When querying, Milvus compares the request's `GuaranteeTs` with the `ServiceTime` processed by Query Nodes. If `ServiceTime` has not reached `GuaranteeTs`, the query waits or uses a consistency level allowing an older point in time.

### 4.1. Strong

`Strong` uses the system's latest timestamp as `GuaranteeTs`. Queries wait until all data prior to that timestamp is visible.

- Suitable when business rules require reading the latest version right after a write.
- Useful for functional tests and operations where immediate post-write reads must be exact.
- Can increase latency because query nodes may have to wait for the latest data.

### 4.2. Session

`Session` uses the timestamp of the latest write within the same client session as `GuaranteeTs`. A client can read changes written by its own session without waiting for every latest write across the entire system.

- Suitable for user flows that add a document and immediately search for it within the same session.
- Typically has lower latency than `Strong` when only read-your-writes is required.
- Does not guarantee immediate visibility of recent updates made by other clients/sessions.

You must verify your SDK's session scope. If the application creates a new client per operation or routes requests across different clients/sessions, do not assume the previous write's timestamp carries over. Check how your SDK stores and propagates session timestamps.

### 4.3. Bounded Staleness

`Bounded` allows queries to read a data snapshot older than the latest point within a system-defined staleness bound. This is Milvus's default level.

- Suitable for recommendations, content discovery, or search where brief delays in seeing recent writes are acceptable.
- Reduces waiting compared to `Strong` in many scenarios.
- May miss documents inserted/updated within a short recent window.

Do not rely on `Bounded` for immediate read-after-write tests. If a specific write must definitely be visible, use `Session` within the same client session or `Strong`.

### 4.4. Eventually

`Eventually` skips most timestamp synchronization waits and reads whatever data is currently available on query nodes. Replicas converge once writes stop, though current reads may miss the newest data.

- Suitable when prioritizing latency and stale reads are acceptable.
- Do not use for a confirmation screen right after a write if the user expects to see the result immediately.
- Requires retries or a processing-status mechanism if the product displays sync progress.

### 4.5. Milvus Comparison Table

| Consistency Level | Visible Data Guarantee | Relative Latency | Suitable Scenarios |
|---|---|---|---|
| `Strong` | Latest data prior to query time | Higher due to potential wait | Strict read-after-write, functional testing |
| `Session` | Writes from the same client/session | Moderate; waits for session writes | User writes then reads back in the same session |
| `Bounded` | Stale data within bounded window | Often lower than `Strong` | Search/recommendation tolerating brief delay |
| `Eventually` | Data already on query nodes; no recent write guarantee | Lowest | Speed-first workloads tolerating staleness |

Milvus uses `Bounded` as its default consistency level unless another level is specified. SDK defaults may vary; verify the actual client API and collection settings rather than inferring solely from overview docs.

## 5. Milvus Native API and Consistency Configuration

The Milvus Java SDK lets you specify consistency level on search requests. Illustrative example using `MilvusServiceClient` and `SearchParam`:

```java
import java.util.List;
import java.util.stream.IntStream;

import io.milvus.client.MilvusServiceClient;
import io.milvus.common.clientenum.ConsistencyLevelEnum;
import io.milvus.param.MetricType;
import io.milvus.param.dml.SearchParam;
import org.springframework.ai.embedding.EmbeddingModel;

// embeddingModel and milvusClient are injected from Spring configuration.
float[] queryEmbedding = embeddingModel.embed("Who approves access permissions?");

List<List<Float>> queryVectors = List.of(
    IntStream.range(0, queryEmbedding.length)
        .mapToObj(index -> queryEmbedding[index])
        .toList()
);

SearchParam searchParam = SearchParam.newBuilder()
    .withCollectionName("knowledge")
    .withMetricType(MetricType.COSINE)
    .withVectorFieldName("embedding")
    .withTopK(5)
    .withFloatVectors(queryVectors)
    .withConsistencyLevel(ConsistencyLevelEnum.STRONG)
    .build();

milvusClient.search(searchParam);
```

Enum import names may vary across Java SDK versions; use `ConsistencyLevelEnum` or the equivalent type provided by your client version. The example above illustrates configuration on the native `SearchParam`, not Spring AI's shared API.

To use `Session`, set the consistency level to `SESSION` and retain the exact client session that executed insert/upsert. To reduce latency, you can choose `BOUNDED` or `EVENTUALLY`, accepting the corresponding visibility trade-offs.

## 6. Limitations of Spring AI MilvusVectorStore

Spring AI provides `MilvusVectorStore` to use Milvus through the `VectorStore` abstraction. `MilvusSearchRequest` extends `SearchRequest` with `nativeExpression` and `searchParamsJson`, but has no consistency level field.

In the current Spring AI 2.1.x implementation, `MilvusVectorStore` builds a native `SearchParam` with `ConsistencyLevelEnum.STRONG` when executing `doSimilaritySearch`. Consequently, queries through this implementation use `Strong`; `MilvusSearchRequest` does not allow switching to `Session`, `Bounded`, or `Eventually`. When upgrading patch versions, check the exact pinned version's source/API before relying on this behavior.

Spring AI usage example:

```java
vectorStore.add(documents);

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Recently indexed document")
        .topK(5)
        .build()
);
```

In stock `MilvusVectorStore` 2.1.x, the search step uses `Strong` per the implementation noted above. If the application needs per-request `Session`/`Bounded`/`Eventually` selection, call the native Milvus Java SDK or build a dedicated adapter/retriever with explicit consistency configuration. Consistency levels cannot be passed through standard `SearchRequest` or current `MilvusSearchRequest`.

## 7. Limitations of Spring AI QdrantVectorStore

`QdrantVectorStore` provides `add`, `delete`, and similarity search via `VectorStore`. Spring AI's standard `SearchRequest` includes query, topK, threshold, and metadata filter; it has no Qdrant-native fields such as `consistency`, `wait`, or `ordering`.

As a result, when using `QdrantVectorStore` through the shared abstraction, the application cannot select per-query read consistency or write ordering merely by changing `SearchRequest`. Nor should you infer that `vectorStore.add()` returning success means all replicas are synchronized.

If business requirements demand precise control:

- Use the native Qdrant Java client for upsert operations with explicit `wait`, `ordering`, and timeouts.
- Use the native Query/Retrieve API to set an appropriate `readConsistency`.
- Wrap the native Qdrant client in a dedicated adapter so business services do not depend directly on generated gRPC requests.
- If still using `VectorStore`, draw a clear boundary: standard flows use the abstraction; flows needing native consistency use the specialized adapter.

Native Java client example setting write wait and ordering:

```java
import io.qdrant.client.QdrantClient;
import io.qdrant.client.grpc.Points.PointStruct;
import io.qdrant.client.grpc.Points.UpsertPoints;
import io.qdrant.client.grpc.Points.WriteOrdering;
import io.qdrant.client.grpc.Points.WriteOrderingType;

UpsertPoints request = UpsertPoints.newBuilder()
    .setCollectionName("knowledge")
    .addAllPoints(points)
    .setWait(true)
    .setOrdering(WriteOrdering.newBuilder()
        .setType(WriteOrderingType.Strong)
        .build())
    .build();

client.upsertAsync(request).get();
```

Reading with majority consistency via the native Query API:

```java
import static io.qdrant.client.QueryFactory.nearest;

import io.qdrant.client.grpc.Points.QueryPoints;
import io.qdrant.client.grpc.Points.ReadConsistency;
import io.qdrant.client.grpc.Points.ReadConsistencyType;

QueryPoints query = QueryPoints.newBuilder()
    .setCollectionName("knowledge")
    .setQuery(nearest(queryEmbedding))
    .setLimit(5)
    .setReadConsistency(ReadConsistency.newBuilder()
        .setType(ReadConsistencyType.Majority)
        .build())
    .build();

client.queryAsync(query).get();
```

Helpers such as `nearest(...)`, `points`, `client`, and connection setup follow your project's Qdrant Java client version. The sample illustrates the native fields to set; verify builder signatures and generated gRPC packages for your pinned library version.

## 8. Comparing Qdrant and Milvus

The two systems do not share the same set of concepts. Qdrant splits write waiting, write ordering, and replica reads into separate parameters; Milvus uses consistency levels to specify the data point a query must observe.

| Need | Qdrant | Milvus |
|---|---|---|
| Wait for write to be applied | `wait=true` | Insert/upsert returns mutation result; read visibility is governed by consistency level/`GuaranteeTs` |
| Require multiple replicas to confirm write | `write_consistency_factor` | No identical parameter; consistency level primarily governs reads |
| Serialize write operations | `ordering=weak/medium/strong` | Uses system timestamps and DML ordering; no identically named parameter in consistency levels |
| Read from a majority of replicas | `consistency=majority` | No direct equivalent option name; use `Strong`/`Session`/`Bounded`/`Eventually` via `GuaranteeTs` |
| Read-your-writes | Combine write wait, appropriate write quorum/ordering, and read consistency; or pin same replica route when client stability suffices | `Session` uses the latest write timestamp of the same client/session |
| Read latest system-wide data | Choose appropriate read consistency and write settings | `Strong` |
| Prioritize latency, tolerate staleness | Default single-replica read or lighter settings | `Bounded` or `Eventually` |

Do not port a Qdrant configuration verbatim to Milvus merely by renaming parameters. Each backend has its own replication, visibility, and API model.

## 9. Choosing Consistency Levels by Business Scenario

| Scenario | Design Recommendation | Rationale |
|---|---|---|
| User uploads a document and immediately opens indexed results | Qdrant: `wait=true`, then read by ID with matching consistency; Milvus: `Session` if same client session, else `Strong` | Users expect to see newly uploaded documents |
| Large background batch ingestion, immediate visibility unnecessary | Qdrant: batch/checkpoint wait and replica settings per SLA; Milvus: `Bounded` | Balances throughput and latency |
| Multiple workers updating the same document ID | Qdrant: stable IDs and `ordering=strong` if ordering needed; Milvus: upsert/versioning and writer coordination | Prevents stale updates overwriting newer ones out of order |
| Recommendation search over continuously updated data | Qdrant: light read consistency; Milvus: `Bounded` or `Eventually` | Minor delay in surfacing new items is acceptable |
| Integration test immediately after insert | Qdrant: `wait=true` and verified read; Milvus: `Strong` | Prevents flaky tests from replica sync lag |
| Verifying updates or deletes from a different client | Qdrant: `majority`/`all` read consistency as needed; Milvus: `Strong` | Session read-your-writes does not guarantee another client sees the data |

Choose consistency levels based on what users must observe. For example, a UI status of "Indexed" should only appear once the pipeline reaches the confirmation level promised by the product. If the product only confirms job acceptance, display "Processing" and allow querying again later.

## 10. Designing a Safe Ingest and Search Flow

An ingest pipeline can be divided into states:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> EMBEDDING
    EMBEDDING --> WRITING
    WRITING --> APPLIED
    APPLIED --> VERIFIED
    VERIFIED --> SEARCHABLE
    WRITING --> RETRY: transient error
    RETRY --> WRITING
    WRITING --> FAILED: permanent error
    APPLIED --> VERIFY_PENDING: visibility not confirmed
    VERIFY_PENDING --> VERIFIED: read check passes
    VERIFY_PENDING --> FAILED: deadline exceeded
```

Do not collapse `RECEIVED`, `WRITING`, `APPLIED`, and `SEARCHABLE` into a single `SUCCESS` state. Each state represents a distinct guarantee.

A practical design:

1. Generate stable document/chunk IDs and attach `source_version`.
2. Generate embeddings, validate dimensions, and write vectors/payloads.
3. Wait for write responses according to the chosen backend policy.
4. If business rules require read-after-write, read back by ID and verify `source_version`.
5. Mark `SEARCHABLE` only after promised verification criteria pass.
6. If data is not yet visible despite accepted writes, retry reads within a deadline; avoid uncontrolled duplicate writes.
7. Log correlation ID, document ID, collection, consistency mode, and wait duration.

In Qdrant, upserts with stable IDs allow safely retrying operations without creating extra points. In Milvus, clarify insert/upsert and primary key semantics so retries do not create unintended duplicates.

## 11. Testing Read-After-Write

Tests should separate verifying write acknowledgment from verifying read visibility.

### Basic Test

1. Create a dedicated collection/database for testing.
2. Add a document with a unique ID and payload containing `test_run_id`.
3. Wait for the write API call to complete.
4. Read back by ID/primary key using the chosen consistency mode.
5. Verify content, metadata, and version.
6. Execute similarity search with a matching query to also verify the retrieval path.
7. Delete test data and verify deletion under the same consistency level.

Do not rely solely on similarity search to check whether data was written. A document can miss the top-k due to ranking, filters, thresholds, or ANN approximations even when the point exists.

### Scenario Matrix

| Scenario | What to Verify |
|---|---|
| Write then immediately read on same client | Does read-your-writes hold under configuration |
| Write on client A, read on client B | Does cross-client visibility meet requirements |
| Write to one node, read via another node | Does replica lag hide new data |
| Update the same ID twice | Are final order and version correct |
| Delete then read back | Does the point disappear under the chosen guarantee |
| One replica temporarily disconnected | How writes/reads fail, wait, or return stale results |
| Write timeout | Was the operation applied or only received; is retry safe |
| Metadata filter | Does the new point appear for matching filters and stay excluded for non-matching ones |

### Measuring Latency and Visibility Lag

Record timestamps:

- `t0`: start sending write operation.
- `t1`: client receives write acknowledgment.
- `t2`: first read observing the right ID/version.

`write_latency = t1 - t0`; `visibility_lag = t2 - t1`. With `wait=true` or `Strong`, visibility lag typically drops while write/read latency may rise. With `Bounded` or `Eventually`, visibility lag can be larger and should be measured under realistic workloads.

Track p50/p95/p99, retry counts, timeouts, quorum errors, missed new reads, and stale-version reads. Never use a fixed sleep duration as proof of consistency.

## 12. Retries, Timeouts, and Concurrent Updates

When a write times out, you cannot always conclude the database failed to apply the change. For instance, Qdrant may have received an operation without completing before timeout; the Milvus client can likewise lose connectivity after the server already processed the DML.

Handling principles:

- Use stable IDs so upsert retries are idempotent.
- Store source versions or timestamps to detect stale writes overwriting newer ones.
- Retry with exponential backoff and jitter within a bounded deadline.
- Distinguish non-retryable auth/config errors from transient network or replica errors.
- After a timeout, never generate a new ID for the same content without reconciling the previous write's status.
- In Qdrant, set `ordering` when concurrent writes must be serialized; configure an appropriate write consistency factor.
- In Milvus, preserve the client session when using `Session` consistency and consider `Strong` for cross-client reads.

If multiple workers update the same document, use an ordered version source and accept only newer versions. Consistency levels do not automatically resolve business conflicts between two different payloads written to the same ID.

## 13. Common Misconceptions

**"API returning success means every replica sees the data."** Write acknowledgment, write applied, and read visibility are distinct milestones. Inspect Qdrant's `wait`, write consistency factor, and read consistency, or Milvus's `GuaranteeTs`.

**"Qdrant wait=true equals ordering=strong."** `wait` waits for the operation to be applied; `ordering` controls write order through the leader. They serve different purposes.

**"Qdrant write_consistency_factor is read consistency."** Write consistency factor sets how many replicas confirm writes. Read `consistency` governs how replica results are reconciled during reads.

**"Milvus Session always sees all new data system-wide."** `Session` guarantees writes from the same client/session; writes from other sessions may not appear immediately.

**"Bounded staleness becomes strong after a fixed delay."** `Bounded` permits reading an older snapshot within system bounds; never assume a fixed duration without checking configuration and version behavior.

**"Spring AI SearchRequest can select any native consistency."** The generic `SearchRequest` does not carry Qdrant/Milvus consistency parameters. `MilvusSearchRequest` currently adds native filters and search params, not consistency level.

**"Not finding a document in top-k proves the write failed."** It could be due to thresholds, filters, ranking, or ANN behavior. Read by ID first to verify visibility.

## 14. Selection and Implementation Workflow

1. Determine whether the business needs read-your-writes within one client, across multiple clients, or cluster-wide latest state.
2. Select backend and consistency mode; document latency, availability, and visibility trade-offs.
3. For Qdrant, design `wait`, `write_consistency_factor`, `ordering`, and read `consistency` together.
4. For Milvus, choose `Strong`, `Session`, `Bounded`, or `Eventually`; understand how the SDK tracks session timestamps and `GuaranteeTs`.
5. Check whether your Spring AI `VectorStore` implementation exposes native parameters or hard-codes consistency levels.
6. If native controls missing from the abstraction are needed, build an adapter using the Qdrant Java client or Milvus Java SDK.
7. Test post-write reads by ID, cross-client reads, concurrent updates, deletes, and replica failures.
8. Measure write latency, visibility lag, read latency, retries, and errors at p50/p95/p99.
9. Mark data `SEARCHABLE` only after meeting published product verification criteria.

Read-after-write is part of the contract between ingestion pipelines and retrieval APIs. By distinguishing write acknowledgment, write ordering, and read policies, Spring AI applications can select the right consistency level per flow—avoiding both unnecessary system-wide latency and stale reads for users.

## References

- [Spring AI 2.1.0 – Qdrant Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html)
- [Spring AI 2.1.0 – Milvus Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html)
- [Spring AI 2.1.x API – MilvusSearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/milvus/MilvusSearchRequest.html)
- [Qdrant – Consistency Guarantees](https://qdrant.tech/documentation/scaling/consistency-guarantees/)
- [Qdrant – Java Client](https://qdrant.github.io/java-client/)
- [Milvus – Consistency](https://milvus.io/docs/consistency.md)
- [Milvus – Timestamp and GuaranteeTs](https://milvus.io/docs/timestamp.md)
