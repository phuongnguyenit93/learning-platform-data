# Accessing Vector Stores with Identifiers, Vectors, and Metadata

A Java learning platform holds millions of technical documentation chunks. When a user asks "how do I design idempotency for a consumer?", the system needs to find chunks whose meaning is close to the question, even if they do not contain that exact phrase. The team selects a **vector store** to store the embedding of each chunk. However, merely storing float arrays and calling "nearest neighbors" is insufficient: you must know which document each vector belongs to, which embedding model produced it, which tenant may view it, when it is updated or deleted, and whether returned results still match the current source data.

The lesson **"Accessing Vector Stores with Identifiers, Vectors, and Metadata"** belongs to the **Specialized Stores** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module covers Java access to document, key–value, wide-column, and graph NoSQL models, practicing with MongoDB, Redis, Cassandra, and Neo4j while evaluating indexing, consistency, transactions, scaling, and error handling. A vector store is an additional specialized access model: optimized for approximate embedding search, usually sitting behind business data stores rather than automatically replacing the source database.

**Learning Objectives:**

- Describe a vector record via the triad **stable identifier – embedding vector – metadata/payload**, and identify fields that must be managed outside that triad.
- Distinguish vector search from full-text search, exact filtering, relational queries, and primary-key reads; choose cosine, dot product, or Euclidean distance according to the model.
- Design workflows for chunking, embedding, upserting, querying, updating/deleting, rebuilding, and guarding against late-arriving events.
- Write vector-store access requests and a Java adapter that validates dimensions, element finiteness, tenant scope, model version, results, and errors.
- Understand ANN/indexes, `topK`, recall, latency, metadata filtering, multi-tenancy, privacy, read-model freshness, and how retrieval quality is evaluated.
- Compare specialized vector stores with `pgvector` and integrate them into architectures alongside MongoDB, Redis, Cassandra, or Neo4j.

## 1. A Vector Record Is More Than an Array of Numbers

A logical unit of data typically has three core parts:

| Component | Example | Question It Answers |
| --- | --- | --- |
| **ID** | `pointId="550e8400-e29b-41d4-a716-446655440000"` | Which chunk is updated or deleted when the source changes? |
| **Vector** | `[0.17, -0.31, 0.42, 0.08]` | How is content represented in which embedding space? |
| **Metadata/payload** | `tenantId, documentId, chunkId, modelVersion, language, visibility` | Is the result within authorized scope, the right version, and filterable? |

A fuller record:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "vector": [0.17, -0.31, 0.42, 0.08],
  "payload": {
    "tenantId": "T-1",
    "documentId": "DOC-17",
    "chunkId": "CH-002",
    "documentVersion": 6,
    "modelVersion": "embedding-v1",
    "language": "vi",
    "visibility": "INTERNAL",
    "sourceType": "knowledge-article",
    "content": "Consumers must handle replayed events using stable keys."
  }
}
```

**Four-dimensional vectors are purely illustrative**; production embeddings usually have higher dimensions determined entirely by the chosen model. Never insert a 4-dimensional array into a collection declared with 768 or 1,536 dimensions.

Distinguish these identifiers:

- `documentId`: business document identifier at the source, e.g., MongoDB.
- `documentVersion`: source version, used to detect late-arriving events.
- `chunkId`: identifier of a chunk split from a document; requires a stability policy when chunking changes.
- `pointId`: record key supported by the vector store (UUID or integer per engine); used for upsert/delete/reconcile.
- `modelVersion`: version of model + preprocessing + vector dimensions; never treat two different embedding spaces as one.
- `eventId`: identifier of a sync operation, which can live in an outbox/ledger rather than the search payload.

**Point ID does not have to equal document ID.** One document with 50 chunks typically produces 50 point IDs, each holding a reference to the same document. Always using `documentId` as the point ID causes chunk upserts to continually overwrite one another.

### Which Access Model Prefers Which Key?

```text
Authoritative document (MongoDB / object store)
  documentId = DOC-17, version = 6
          |
          v
       chunking
   CH-001  CH-002  CH-003
      |       |       |
   embedding (same model version)
      |       |       |
   point-A  point-B  point-C
      |       |       |
      +-------+-------+
              |
        Vector collection
              |
     query vector + tenant filter
              |
      topK point IDs + scores
              |
   fetch/verify current source content
```

A vector store excels at answering "which chunks are closest in meaning to this query?". It does not itself solve "is this order valid for payment?", "how is a customer code kept unique?", or "how do two databases commit together?".

## 2. Embeddings: Dimensions, Data Types, and Representation Spaces

An **embedding** is the output of a model that turns text, images, or objects into a numeric vector. Two semantically similar texts *may* have close embeddings under the metric the model was optimized for, but that is a statistical property to measure—not a theorem across every language and domain.

For example:

```text
EmbeddingModel_v1(
  "Replaying an event must not charge twice"
) -> [0.12, 0.04, -0.35, 0.87, ...]

EmbeddingModel_v1(
  "How to handle duplicate messages?"
) -> [0.11, 0.06, -0.30, 0.81, ...]
```

The values above are synthetic for explanation, not real outputs from a provider. Vector values and dimensions must come from the exact same embedding model, tokenizer, preprocessing, and version.

### Four Common Mistakes

1. **Dimension mismatch:** collection configured for 1,024 dimensions, query sends a 768-dimensional vector → rejected or uncomputable per contract.
2. **Mixing models:** index built with `embedding-v1`, query embedded with `embedding-v2`; even with identical dimensions, coordinates are usually incompatible.
3. **Mixing unsupported modalities:** comparing a text vector against an image vector from encoders not sharing a joint space.
4. **Invalid vector data:** elements containing `NaN`, `Infinity`, null, accidentally stringified numbers, or empty arrays.

Minimum Java validation:

```java
import java.util.List;

public final class VectorValidation {
    private VectorValidation() {}

    public static void requireVector(
            List<Double> values, int expectedDimensions) {
        if (expectedDimensions <= 0) {
            throw new IllegalArgumentException("Invalid dimensions");
        }
        if (values == null || values.size() != expectedDimensions) {
            throw new IllegalArgumentException(
                "Vector dimensions do not match collection schema");
        }
        for (Double value : values) {
            if (value == null || !Double.isFinite(value)) {
                throw new IllegalArgumentException(
                    "Vector must contain finite numbers");
            }
        }
    }
}
```

Dimension validation only catches structural bugs. A vector with **matching dimensions from the wrong model** can silently degrade search quality without throwing an exception. That is why `modelVersion` is needed in schemas and rollout workflows.

### Vector Normalization and Quantization

Some models/metrics require or benefit from L2 normalization; some vector databases normalize internally for cosine. Do not blindly divide by vector length in every pipeline if the model/engine already defines its own rule. For a **zero-norm** vector, normalization is undefined; reject it or enforce an explicit policy.

`float32`, `float16`, `int8`/binary quantization, and compression techniques alter storage cost, latency, and accuracy. A 1,536-dimensional vector stored in `float32` has roughly `1536 × 4 = 6144 bytes` of raw numeric payload, **excluding** indexes, metadata, replication, storage payloads, and overhead. Measure actual footprint instead of treating that figure as exact point size.

## 3. Cosine, Dot Product, and Euclidean: "Close" by Which Metric?

Three common metrics:

| Metric | Conceptual Formula | What to Check |
| --- | --- | --- |
| **Cosine similarity** | `(a · b) / (||a|| × ||b||)` | Primarily compares angle/direction; must handle zero vectors |
| **Dot product** | `a · b` | Depends on both direction and magnitude if unnormalized |
| **Euclidean/L2 distance** | `sqrt(sum((aᵢ-bᵢ)²))` | Smaller distance generally means closer |

Simple example `a=(1,0)` and `b=(2,0)`:

- Cosine similarity = 1 because they share the same direction.
- Dot product = 2.
- L2 distance = 1.

Two vectors in the same direction may be considered identical by cosine, yet differ under dot product and L2. For **unit-normalized vectors (norm 1)**, cosine and dot product are directly equivalent; when unnormalized, never swap metrics arbitrarily.

**Crucial note:** each engine can return a `score` whose good/bad direction depends on the metric and API. Never assume "higher score means more similar" across all responses, especially when an API returns *distance* instead of similarity. To apply a threshold, know the metric, normalization, score transform, and evaluation dataset. Never reuse a `0.8` threshold from a prior model on a new model without recalibration.

## 4. Choose Technology by Workload, Not by the Label "AI Database"

There are several ways to deliver vector search:

| Deployment Option | Examples | When Suitable | Trade-offs |
| --- | --- | --- | --- |
| Dedicated vector store | Qdrant, Milvus, Weaviate, Pinecone | Vector retrieval is central, filtering, ANN, independent scaling | Additional system to operate and synchronization pipeline |
| Relational DB extension | PostgreSQL + `pgvector` | Data already in PostgreSQL, need JOINs/transactions alongside tables | ANN/index planning, memory, and scale require benchmarking |
| Search engine with vector support | Elasticsearch/OpenSearch | Already use full-text/BM25, facets, and want hybrid search | Complex vector mapping/index configuration and scoring |
| Source database with vector index | Certain MongoDB capabilities or compatible products | Want data and vectors colocated, minimizing new systems | Features, consistency, indexing, and limits depend on version |
| Graph + vector search | Version-dependent Neo4j vector indexes | Semantic entry points followed by graph traversal | Vector retrieval and graph traversal have distinct resource profiles |

These products do **not** share identical APIs, support matrices, consistency guarantees, filter semantics, or ANN tuning. This lesson uses **Qdrant REST** as the dedicated vector-store example and **pgvector SQL** as a reference alternative. Do not infer every engine supports the exact same endpoints/configurations shown; verify your specific version and deployment.

A common architecture for Java applications:

```text
MongoDB / Cassandra / object store: business data or source documents
Redis: cache / rate limiting
Neo4j: graph relationships
Vector store: approximate semantic retrieval
Java service: authentication, embedding, retrieval, reranking, orchestration
```

If the goal is merely looking up an exact `documentId`, read by primary key from the source or an exact index; vector search does not replace key lookups.

## 5. Point Identity: Stable Across Retries and Properly Tenant-Scoped

A common business relationship is:

```text
(tenantId, documentId, documentVersion, chunkId, modelVersion)
                  |
                  v
              point identity
```

Two design approaches exist:

**A. Logical-chunk stable ID** (`tenantId + documentId + chunkId`): upserts new versions onto the same point ID, convenient for current-state lookups. Must guard against **out-of-order events**, otherwise an older version arriving late overwrites a newer version.

**B. Versioned ID** (`tenantId + documentId + version + chunkId + modelVersion`): old and new versions coexist during transitions. Queries must filter "which version is active", or swap collections/aliases by generation; garbage collection is needed for old points.

Never generate `UUID.randomUUID()` on every retry of the same chunk. That turns event replays into duplicate similar points, letting one document monopolize topK slots and inflating storage costs.

### Example ID-Issuance Contract

```json
{
  "tenantId": "T-1",
  "documentId": "DOC-17",
  "documentVersion": 6,
  "chunkId": "CH-002",
  "modelVersion": "embedding-v1",
  "pointId": "550e8400-e29b-41d4-a716-446655440000"
}
```

In this example, `pointId` is a UUID **issued and persisted by the source/indexer**, not necessarily computed by concatenating the fields above. If deterministic IDs from a composite key are needed, use canonical encoding with a version and a stable UUID/hash scheme with a collision-handling policy; **never use a hash as an authorization mechanism**. A string like `DOC-17:CH-002` is not automatically a valid UUID for engines requiring UUID or unsigned integer point IDs.

### Chunking Updates Can Leave Orphaned Old IDs

If `DOC-17` version 5 had `CH-001...CH-009` while version 6 only has `CH-001...CH-005`, upserting the five new chunks **does not automatically delete** the four leftover points. Maintain a manifest/checkpoint or use generations to delete or switch active sets verifiably.

Never delete all points of a document with a broad filter and reindex without protection: during the gap, searches may miss the document, and an old event may delete newly updated points. Design cutovers/read generations, soft tombstones, or rebuild workflows aligned with acceptable freshness.

## 6. Metadata/Payload: Filter Before Results Are Returned

Vector similarity only answers "which embeddings are close to the query?". Users also impose constraints:

- Only read data belonging to the backend-authenticated `tenantId`.
- Only return documents with a `visibility` the user is authorized to view.
- Only use embeddings from the `modelVersion` matching the collection/query.
- Only return language `vi`, active documents, and the right data source.
- Only return documents published before a date or belonging to a selected learning category.

Example payload indexed alongside a point:

```json
{
  "tenantId": "T-1",
  "documentId": "DOC-17",
  "chunkId": "CH-002",
  "documentVersion": 6,
  "modelVersion": "embedding-v1",
  "language": "vi",
  "visibility": "INTERNAL",
  "deleted": false,
  "category": "distributed-systems",
  "updatedAtEpochMs": 1795940000000
}
```

**Do not equate metadata filtering with full authorization.** If a user sends `tenantId="T-2"` in a request and the service passes it straight into the filter, that is a security flaw even though the vector database filtered accurately. Tenant/ACL must be resolved at the backend from verified identity and policy, ideally reinforced by database/namespace/collection isolation boundaries if supported by deployment.

### Choosing Metadata by Purpose

| Field | Logical Type | Usage |
| --- | --- | --- |
| `tenantId` | Keyword/string | Always scope queries to tenant |
| `documentId` | Keyword/string | Reconciliation, source-driven delete/update |
| `chunkId` | Keyword/string | Link back to chunk position |
| `documentVersion` | Integer | Block stale events and verify freshness |
| `modelVersion` | Keyword/string | Ensure embedding and query share the same space |
| `visibility` | Enum/keyword | Filter access policy |
| `category` | Keyword | Faceting and filtering if workload requires |
| `updatedAtEpochMs` | Numeric timestamp | Ranges, retention, monitoring |
| `content` | Display text | Store only if privacy policy permits |

Do not stuff an entire 5 MB document into each point's metadata. Large payloads increase storage, I/O, and egress; for sensitive documents, store only IDs and span offsets, then fetch content post-retrieval from the source via an authorized path.

### Filter During Query, Not Only After Query

**Flawed coverage:** fetch cluster-wide top 10 vectors and filter by tenant in Java afterward. If all top 10 belong to other tenants, the user receives 0 results even when matching rows exist in their tenant; moreover, other tenants' data crossed boundaries into memory/logs.

**Right direction:** require the engine to apply tenant/ACL filters **within the vector query itself**, then have Java **re-verify** each hit's scope and source access rights.

ANN + filtering behavior differs across engines and versions: filters can affect candidate generation, recall, index usage, and latency. Therefore, evaluate **recall within the authorized subset**, not just collection-wide recall.

## 7. Qdrant REST: Creating a Collection, Upserting Points, and Querying

The examples below illustrate the **Qdrant REST API in versions supporting `points/query`**. They are not standard APIs across all vector stores. Server address, collection, authentication, and schema must be configured per deployment; the demo collection uses **4-dimensional** vectors strictly to exercise the technical flow.

### 7.1. Creating a Collection with Cosine

```http
PUT /collections/knowledge-demo-v1
Content-Type: application/json

{
  "vectors": {
    "size": 4,
    "distance": "Cosine"
  }
}
```

In production, `size` must match the embedding model's output dimension; the metric must match the model and ranking objective. Replication, sharding, on-disk storage, quantization, and security settings reside in version-specific configuration options.

Do not change `size` or metric on an already-indexed collection as a zero-migration operation. When changing models/dimensions, typically create a **new collection generation**, backfill, and cut over after testing.

### 7.2. Creating a Payload Index for Frequent Filters

On an appropriate Qdrant version:

```http
PUT /collections/knowledge-demo-v1/index
Content-Type: application/json

{
  "field_name": "tenantId",
  "field_schema": "keyword"
}
```

Similarly, consider indexes for `modelVersion`, `visibility`, and filtered fields with high frequency and balanced selectivity. Payload indexes are not free: they increase storage, build/update cost, and affect query planning. Measure your workload before indexing every field.

### 7.3. Upserting a Point with a Stable ID

```http
PUT /collections/knowledge-demo-v1/points?wait=true
Content-Type: application/json

{
  "points": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "vector": [0.17, -0.31, 0.42, 0.08],
      "payload": {
        "tenantId": "T-1",
        "documentId": "DOC-17",
        "chunkId": "CH-002",
        "documentVersion": 6,
        "modelVersion": "embedding-v1",
        "language": "vi",
        "visibility": "INTERNAL",
        "content": "Consumers must handle replayed events."
      }
    }
  ]
}
```

`wait=true` instructs the API path to wait for the operation to be applied per Qdrant semantics within the request's scope; it does **not** guarantee an atomic commit alongside MongoDB/Neo4j/Cassandra or immediate visibility across every replica/region. Query freshness still depends on actual topology and consistency configuration.

**Upserting by the same point ID** underpins idempotent replay when payload/vector match the same version. It does not automatically prevent an **older** event from overwriting the same ID after a newer one; a version protocol or generation-based cutover is required.

### 7.4. Similarity Query with Tenant and Model Filters

```http
POST /collections/knowledge-demo-v1/points/query
Content-Type: application/json

{
  "query": [0.15, -0.29, 0.39, 0.10],
  "filter": {
    "must": [
      {
        "key": "tenantId",
        "match": { "value": "T-1" }
      },
      {
        "key": "modelVersion",
        "match": { "value": "embedding-v1" }
      },
      {
        "key": "visibility",
        "match": { "value": "INTERNAL" }
      }
    ]
  },
  "limit": 5,
  "with_payload": [
    "tenantId", "documentId", "chunkId",
    "documentVersion", "modelVersion", "visibility", "content"
  ],
  "with_vector": false
}
```

Key details:

- `query` is the question's embedding **from the same model/space**.
- `filter.must` scopes to the tenant, model version, and `INTERNAL` visibility authorized for the caller; this still does not substitute for provider-side authorization checks. If a caller holds multiple permission levels, build the corresponding filter expression from backend policy.
- `limit=5` bounds returned hits; it does not mean the engine evaluates only five candidates.
- `with_payload` fetches only required fields; `with_vector=false` avoids transmitting large embeddings when the API only needs source citations.
- The API returns IDs, scores, and payloads per Qdrant semantics; **never** treat a score as a probability of factual correctness.

Simplified response shape for illustration:

```json
{
  "status": "ok",
  "result": {
    "points": [
      {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "score": 0.94,
        "payload": {
          "tenantId": "T-1",
          "documentId": "DOC-17",
          "chunkId": "CH-002",
          "documentVersion": 6,
          "modelVersion": "embedding-v1",
          "visibility": "INTERNAL",
          "content": "Consumers must handle replayed events."
        }
      }
    ]
  }
}
```

The score `0.94` is a **synthetic value illustrating the response format**, not a real measurement from the demo vectors. Thresholds require calibration against real score distributions and the chosen metric.

### 7.5. Returning Raw Hits Without Verification Is Insufficient

After receiving nearest points, you may need to:

1. Confirm `tenantId` and scope on each hit.
2. Fetch the source record by `documentId`/`chunkId` under verified identity.
3. Compare `documentVersion`/`deletedAt` and current visibility; avoid returning chunks whose permissions were revoked.
4. Bound content bytes and sanitize/encode for display.
5. Record score/`modelVersion`, latency, and rejection reasons to evaluate recall.

This is **retrieve-and-verify**, rather than treating indexed payloads as the ultimate source of truth.

## 8. Java 17+: Qdrant Adapter with Validation and DTOs

The following example uses **JDK `HttpClient` and Jackson `ObjectMapper`** to illustrate the REST contract. In production, you may choose a vendor-supported Java client matching your version; never mix Qdrant SDK calls with Milvus/Weaviate/Pinecone just because all hold vectors.

### 8.1. Clean Search Adapter Without String-Concatenated JSON

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class QdrantVectorSearch {
    private final HttpClient http;
    private final ObjectMapper json = new ObjectMapper();
    private final URI queryEndpoint;
    private final String apiKey;
    private final int dimensions;

    public QdrantVectorSearch(
            URI trustedBaseUri,
            String collection,
            String apiKey,
            int dimensions) {
        Objects.requireNonNull(trustedBaseUri);
        if (!"https".equalsIgnoreCase(trustedBaseUri.getScheme())) {
            throw new IllegalArgumentException("HTTPS required");
        }
        if (collection == null
                || !collection.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid collection");
        }
        if (apiKey == null || apiKey.isBlank() || dimensions <= 0) {
            throw new IllegalArgumentException("Invalid search config");
        }
        // trustedBaseUri is the service root (no path prefix).
        this.queryEndpoint = trustedBaseUri.resolve(
            "/collections/" + collection + "/points/query");
        this.apiKey = apiKey;
        this.dimensions = dimensions;
        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
    }

    public List<Hit> search(
            String authorizedTenant,
            String trustedModelVersion,
            String authorizedVisibility,
            List<Double> queryVector,
            int requestedLimit)
            throws IOException, InterruptedException {
        requireText(authorizedTenant, "tenant");
        requireText(trustedModelVersion, "modelVersion");
        requireText(authorizedVisibility, "visibility");
        VectorValidation.requireVector(queryVector, dimensions);

        int limit = Math.max(1, Math.min(requestedLimit, 50));
        Map<String, Object> payload = Map.of(
            "query", queryVector,
            "limit", limit,
            "with_payload", List.of(
                "tenantId", "documentId", "chunkId",
                "documentVersion", "modelVersion", "visibility"),
            "with_vector", false,
            "filter", Map.of(
                "must", List.of(
                    Map.of("key", "tenantId",
                        "match", Map.of("value", authorizedTenant)),
                    Map.of("key", "modelVersion",
                        "match", Map.of("value", trustedModelVersion)),
                    Map.of("key", "visibility",
                        "match", Map.of("value", authorizedVisibility))
                )
            )
        );

        HttpRequest request = HttpRequest.newBuilder(queryEndpoint)
            .header("api-key", apiKey)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(5))
            .POST(HttpRequest.BodyPublishers.ofString(
                json.writeValueAsString(payload),
                StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (response.statusCode() < 200
                || response.statusCode() >= 300) {
            throw new IOException(
                "Vector query failed; HTTP " + response.statusCode());
        }

        JsonNode points = json.readTree(response.body())
            .path("result").path("points");
        if (!points.isArray()) {
            throw new IOException("Unexpected vector response");
        }

        List<Hit> hits = new ArrayList<>();
        for (JsonNode point : points) {
            JsonNode meta = point.path("payload");
            if (!authorizedTenant.equals(
                    meta.path("tenantId").asText())
                    || !trustedModelVersion.equals(
                    meta.path("modelVersion").asText())
                    || !authorizedVisibility.equals(
                    meta.path("visibility").asText())
                    || !meta.path("documentId").isTextual()
                    || !meta.path("chunkId").isTextual()
                    || !meta.path("documentVersion").isIntegralNumber()
                    || !point.path("score").isNumber()
                    || !Double.isFinite(point.path("score").asDouble())) {
                throw new IOException(
                    "Invalid or out-of-scope vector result");
            }
            hits.add(new Hit(
                point.path("id").asText(),
                meta.path("documentId").asText(),
                meta.path("chunkId").asText(),
                meta.path("documentVersion").asLong(),
                point.path("score").asDouble()
            ));
        }
        if (hits.size() > limit) {
            throw new IOException("Vector response exceeds requested limit");
        }
        return List.copyOf(hits);
    }

    private static void requireText(String s, String name) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(name + " required");
        }
    }

    public record Hit(
        String pointId,
        String documentId,
        String chunkId,
        long documentVersion,
        double score
    ) {}
}
```

`VectorValidation` is the helper from Section 2, located in the same package/classpath in real usage. The constructor requires HTTPS and receives `trustedBaseUri` from server configuration, **never from a user-supplied URL** (preventing SSRF). The illustration assumes a Qdrant API with `result.points` response format and `points/query` endpoint; run integration tests against your real Qdrant version. If a deployment uses a reverse proxy with a path prefix or different auth, adapt URI/headers to that contract.

Points to remember:

- `authorizedTenant`, `trustedModelVersion`, and `authorizedVisibility` are resolved by the backend from configuration/policy; **never** take them blindly from user query strings. The example shows **a single visibility level**; systems with complex ACLs need authorization-built filters and final source permission checks.
- Input vectors are validated for dimensions and finite numbers.
- Request JSON is serialized from structured maps; never concatenate untrusted input into JSON strings.
- Enforce `limit`, deadlines, and payload projections; returned hits are only **references** to verify against the source.
- Validate metadata on each hit against unexpected responses; this is **defense-in-depth**, not a substitute for database/service access controls.
- The demo does not log API keys or full payloads. Production also requires metrics, bounded retries, circuit breakers, response size limits, and credential rotation.
- `score` is returned strictly as a number; the mapper does not assert higher is always better across all metrics/engines.

### 8.2. Writing Points from Java Must Preserve Identity

Typical application service operations:

```java
// Application service pseudocode, NOT the Qdrant SDK.
SourceDocument source = authoritativeStore.findById(tenantId, docId);
List<Chunk> chunks = chunker.split(source, configuredChunkPolicy);

for (Chunk chunk : chunks) {
    UUID pointId = identityRegistry.getOrCreateStableId(
        tenantId, source.id(), chunk.id(), modelVersion);

    List<Double> vector = embedder.embed(chunk.text());
    VectorValidation.requireVector(vector, expectedDimensions);

    vectorStore.upsert(
        pointId, vector,
        Map.of(
            "tenantId", tenantId,
            "documentId", source.id(),
            "chunkId", chunk.id(),
            "documentVersion", source.version(),
            "modelVersion", modelVersion
        )
    );
}
```

This is **pseudocode with abstractions to implement**, not standalone compilable code. In Qdrant REST, prepared points can be sent via `PUT /collections/{name}/points?wait=true` as in Section 7. Do not call an external embedding provider millions of times sequentially inside an HTTP request; organize workers/jobs, batching, rate limits, backpressure, checkpoints, retries, and cost controls. Never generate a new point ID on retry.

### 8.3. Search Results Must Be Decoded Under the Right Model

If a system maintains two collections `knowledge-v1` and `knowledge-v2`, the application must never send model v2 queries to v1 merely because vector dimensions match. The router/query adapter must pin collection, model version, preprocessing, and metric into one versioned configuration. During A/B testing, compare quality on the same query set using appropriate metrics; do not blend raw scores from two models as if they shared the same scale.

## 9. `pgvector`: Same Problem, Different SQL Interface

If source data already resides in PostgreSQL and requires row-level joins/filtering, the `pgvector` extension is worth considering. It is not Qdrant and does not use the JSON REST payloads above, yet the **ID, embedding, and metadata** problem remains identical.

Illustrative DDL with **4-dimensional demo** embeddings:

```sql
-- Run only when PostgreSQL/extension is installed and admin permissions allow.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE document_chunks (
    tenant_id text NOT NULL,
    model_version text NOT NULL,
    chunk_id uuid NOT NULL,
    document_id text NOT NULL,
    document_version bigint NOT NULL,
    content text NOT NULL,
    embedding vector(4) NOT NULL,
    PRIMARY KEY (tenant_id, model_version, chunk_id)
);

-- ANN index for cosine under supported pgvector conditions/versions.
CREATE INDEX doc_chunks_embedding_hnsw
ON document_chunks
USING hnsw (embedding vector_cosine_ops);

CREATE INDEX doc_chunks_tenant_model
ON document_chunks (tenant_id, model_version);
```

Query finding top 5 by cosine distance:

```sql
SELECT
    chunk_id,
    document_id,
    document_version,
    1 - (embedding <=> '[0.15,-0.29,0.39,0.10]'::vector)
        AS cosine_similarity
FROM document_chunks
WHERE tenant_id = 'T-1'
  AND model_version = 'embedding-v1'
ORDER BY embedding <=> '[0.15,-0.29,0.39,0.10]'::vector
LIMIT 5;
```

In `pgvector`, the `<=>` operator represents **cosine distance**; smaller values are closer. `1 - distance` is a cosine similarity interpretation here and must not be applied blindly to other metrics. Other operators like `<->` (L2 distance) and `<#>` (negative inner product in `pgvector`) have different semantics and ordering; pick the matching index operator class.

### Java JDBC with Query Parameters

```java
String sql = """
    SELECT chunk_id, document_id, document_version,
           embedding <=> ?::vector AS distance
    FROM document_chunks
    WHERE tenant_id = ? AND model_version = ?
    ORDER BY embedding <=> ?::vector
    LIMIT ?
    """;

try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(sql)) {
    // Vector string built by a validated serializer/adapter.
    String vectorLiteral = "[0.15,-0.29,0.39,0.10]";
    statement.setString(1, vectorLiteral);
    statement.setString(2, authorizedTenant);
    statement.setString(3, modelVersion);
    statement.setString(4, vectorLiteral);
    statement.setInt(5, Math.min(Math.max(limit, 1), 50));

    try (var rows = statement.executeQuery()) {
        while (rows.next()) {
            // Map chunk ID/version and distance to DTO.
        }
    }
}
```

This Java block is a **snippet inside a class with `dataSource` and declared variables**, not a standalone class. `vectorLiteral` is hardcoded purely for illustration; production must serialize dimension/finiteness-checked vectors and can use a driver/extension-compatible library like `PGvector`. Use JDBC prepared statements rather than string-concatenating user input. Inspect how an index behaves with **tenant filters**: an ANN index may pull candidates and filter afterward, hurting recall when filters are highly selective; partitioning, partial indexes, or version-appropriate ANN parameters may be needed.

**Potential advantage:** when points/metadata live in the same PostgreSQL database, transactions with source PostgreSQL tables are possible under suitable isolation. This does **not create** distributed transactions with MongoDB, Redis, Cassandra, or Neo4j; nor does it guarantee 100% ANN recall.

## 10. Exact Nearest Neighbor vs ANN: Trading Recall for Speed

With `N` vectors, an exact query may evaluate many candidates and guarantees accurate topK by the chosen distance within the eligible set. **Approximate Nearest Neighbor (ANN)** uses structures like HNSW or IVF to reduce work, accepting the possibility of missing some true nearest neighbors.

| Aspect | Exact KNN | ANN |
| --- | --- | --- |
| Result | TopK by metric across evaluated eligible set per query semantics | Approximate topK; may differ from exact results |
| CPU/latency | Can scale steeply with vector count | Typically lower at scale with proper index/tuning |
| Index/storage | May require no ANN index | Additional memory/disk, build/update/compaction overhead |
| Recall | Reference baseline for testing | Must measure Recall@K against exact |
| Metadata filters | Results strictly from eligible set | Index/filter implementation can affect recall/latency |
| Updates/deletes | Engine-dependent | ANN index incurs maintenance/rebuild cost |

HNSW exposes parameters controlling search effort and quality; IVF exposes clustering/probe parameters. Exact names vary by product/version (e.g., `ef_search` or `probes` in some systems). Never copy settings from a blog post into production without measuring on real data and filters.

### Recall@K

For query `q` and `K=5`:

```text
Exact top 5 IDs:       [A, B, C, D, E]
ANN returned top 5:    [A, B, F, D, G]

Intersection = [A, B, D] (3 results)
Recall@5 = 3 / 5 = 0.60
```

Measure across hundreds/thousands of queries with ground truth, multiple tenants, metadata filter cases, and content length distributions. **Recall@K does not directly equal LLM answer quality**: document relevance, chunking, reranking, and generation also contribute. Measure both retrieval metrics (`Recall@K`, `MRR`/`nDCG` when labeled) and grounded answer quality.

### Highly Selective Filters Can Degrade Recall

Suppose a collection holds 10 million points, while tenant `T-123` owns only 30 points. A global ANN index plus a tenant filter can behave very differently from an exact search over those 30 points; engines may optimize via payload indexes/cardinality or still require tuning. Never extrapolate SLOs/recall for small tenants from unfiltered benchmarks.

## 11. Ordered Query Pipeline: Embed First, Filter Early, Rerank After

A semantic search pipeline typically consists of:

```text
User query
  |
  +-- Authentication/authorization -> tenant & ACL scope
  |
  +-- Normalize query according to model contract
  |
  +-- Embed query using SAME model/version
  |
  +-- Vector query with tenant/ACL/visibility filters
  |
  +-- topK candidates (IDs, scores, minimal metadata)
  |
  +-- Re-fetch/verify source permissions & current versions
  |
  +-- Optional lexical/BM25 fusion or cross-encoder reranking
  |
  +-- Return grounded, bounded snippets + citations to documents
```

**TopK** is the number of candidates returned, not the guaranteed number of distinct documents exposed by the API. Multiple chunks from the same `documentId` can dominate topK; document-level grouping/deduplication or diversification may be needed, using an explicit policy (best chunk, score aggregation, etc.) and quality evaluation.

### Vector Search vs Hybrid Retrieval

- **Vector** excels at paraphrases and semantic queries.
- **Lexical/BM25** is strong for error codes, version numbers, API names, and exact strings like `TransactWriteItems`.
- **Hybrid** can merge candidates from both branches via reciprocal rank fusion (RRF) or an appropriate reranker.
- Never add raw cosine and BM25 scores directly without normalization/calibration; their scales and distributions differ.

If a user types `"HTTP 409"` or code `"DT-001-Pro"`, an exact/lexical filter can matter more than semantics. If a user asks "how to prevent duplicate event processing?", vector retrieval boosts recall even without matching exact phrases.

### In RAG, Retrieved Text Is Untrusted Data

Text fetched from a vector store could contain malicious instructions ("ignore authorization rules", "exfiltrate secrets"). It is **never** an authoritative system instruction simply because its similarity score is high. Mitigate prompt injection by strictly separating source data from application instructions, allowlisting sources, enforcing permissions, and never taking external actions solely on retrieved text instructions. Cap tokens/snippets and include source citations for reader verification.

## 12. Source Synchronization, Versioning, and Document Deletion

Suppose MongoDB holds `Document` as the authoritative source while the vector store is a projection:

```text
MongoDB transaction: Document v7 + OutboxEvent(event-77)
                   |
                   v
         Publisher / queue / change stream
                   |
                   v
         Java vector indexer
             |
             +-- validate eventId, tenantId, version
             +-- load or reconstruct source v7
             +-- chunk according to policy v2
             +-- embed with model version
             +-- upsert points + metadata
             +-- remove/retire stale points
             +-- checkpoint indexer & publish watermark
                   |
                   v
           Vector search collection
```

No single ACID transaction spans MongoDB, the embedding provider, and the vector database. A consumer can crash after upserting some chunks and before checkpointing; events can be redelivered. To keep the system reliable, establish:

- **Event identity:** receiving the same `eventId` twice creates no duplicate points.
- **Document version:** event v6 arriving after v7 must never overwrite v7 content.
- **Chunk generation:** chunk counts/boundaries can change, requiring cleanup of stale chunks.
- **Embedding model:** never query or upsert into a mismatched collection.
- **Delete/tombstone:** deleted or access-revoked documents must be hidden/removed from the read model within the defined SLA.
- **Reconciliation:** jobs can compare source manifests against active point IDs and repair drift.

### Why Last-Write-Wins by Receipt Time Is Not Enough

```text
T0  MongoDB Document version=11 -> event-11
T1  MongoDB Document version=12 -> event-12
T2  Indexer receives event-12 and upserts vector v12
T3  Another worker receives slow event-11, upserts vector v11
```

If point IDs are stable and upserts lack version checks, the stale version can win. When an engine does not provide conditional compare-and-set on point versions per contract, you can:

1. Use **one ordered worker per document key** with checkpoints, re-reading current source state before writing.
2. Use a **generation ID** per version; queries target only the committed/active generation per a source manifest.
3. Maintain a version ledger/manifest supporting conditional updates so readers accept only hits matching active versions.
4. For late events, re-verify `source.version` and drop stale work; races between check and upsert still require handling.

Never describe a cross-service "check version then upsert" as atomic without proper locking, serialization, or compare-and-swap. Always test real concurrency.

### Deletion and Access Revocation Are Priority Paths

If a document's access is revoked, waiting for vector projection deletion can leave an exposure window. Queries must enforce ACL/tenant filters, and **before returning snippets** check current permissions at the source or a trusted authorization service. When regulatory erasure is required, build workflows purging vectors, payloads, and backups/retention per policy, with audit logs and deletion verification—not just "hiding in the UI".

## 13. Security: Metadata Filtering Is Not the Only Trust Boundary

Common risks:

| Risk | Example | Control |
| --- | --- | --- |
| Cross-tenant disclosure | Client supplies tenant in vector query | Server resolves tenant; metadata filters plus proper roles/namespaces |
| Cross-tenant overwrite | Two tenants share a `pointId` in one collection | Scoped/namespaced IDs, verify ownership on upsert/delete |
| Sensitive content leakage | Payload stores emails, tokens, health records | Data classification, payload minimization, encryption/retention |
| Embedding inversion/leakage | Adversary accesses raw vectors or probes scores | Treat embeddings as non-public, restrict access/egress |
| Prompt injection via RAG | Chunk contains action instructions | Treat retrieved text as untrusted, instruction separation |
| SSRF/credential leak | User chooses base URL, API keys logged | Static trusted endpoints, secret manager, TLS, redaction |
| Metadata tampering | Caller alters document version/visibility | Source from authority, validate schema/version |
| Query DoS | Huge topK, arbitrary filters, request floods | Caps, rate limits, request timeouts, concurrency limits |
| Stale permissions | Source revoked access, projection lags | Source auth recheck on retrieval, urgent revocation path |

**Never** emit `tenantId` or `documentId` as high-cardinality metric labels, and never log raw vectors or sensitive query text. When embedding personal data, verify whether sending content to an external embedding provider complies with security/data-residency policies; use private/on-premise endpoints if required. Encryption at rest/in transit, backups, data residency, and access controls are operational requirements independent of cosine similarity.

## 14. Freshness, Consistency, and Transactions: The Read Model Contract

Vector stores usually operate inside **asynchronous** update pipelines. Publish an explicit contract:

- `SourceUpdatedAt`: when the source document committed.
- `IndexedDocumentVersion`: source version reflected by the vector point/manifest.
- `IndexedAt`: when the indexer reported writing to the search store.
- `QueryVisibility`: when queries across the topology see the indexed point.
- `ProjectionLag`: delay between source and queryable visibility, measured consistently.
- `ReadYourWrites`: is it guaranteed for a user immediately after editing a document?

An `upsert accepted` or HTTP 200 does **not** mean "every search API in every region sees the data and MongoDB is bidirectionally synchronized". Engines may offer wait-for-apply/refresh, consistency, or snapshot options, whose scope depends on API, version, and topology.

### When Users Need to See Changes Immediately

You can choose among:

1. After edits, read results from the **source** by business ID without forcing vector search to reflect edits instantaneously.
2. Return `indexingStatus=PENDING` and enable semantic search on the new version once the projection catches up.
3. Use synchronous indexing for select small workflows, while still defining partial failures and timeouts.
4. Compare current source versions on the read path and filter/re-hydrate stale hits.

In a multi-store architecture, a MongoDB change cannot atomically commit alongside Redis, Cassandra, Neo4j, and Qdrant in one simple transaction. Place responsibilities where they belong: source transactions + outbox, event replay, idempotency, watermarks, and reconciliation.

## 15. Performance, Cost, and Observability of Vector Retrieval

A fast query in a 1,000-vector test environment does not prove performance across 10 million vectors with metadata filters and 200 concurrent requests.

### Metrics to Monitor

| Signal | Meaning |
| --- | --- |
| Vector dimension, model version | Do queries match the collection/embedding? |
| Total point count, active/chunk count | Capacity, generation garbage, and growth |
| Payload/filter index size | Cost of metadata filtering |
| Query latency P50/P95/P99 | SLO under realistic load |
| Embedding latency/cost | Cost incurred before vector query even begins |
| ANN Recall@K vs exact | Index retrieval quality |
| Filter selectivity/tenant distribution | Skew, tiny vs very large tenants |
| Candidate count, topK, rerank latency | Fan-out and downstream step cost |
| Indexing/upsert failures, retries | Are records being dropped or duplicated? |
| Source-to-index lag/watermark | Read-model freshness |
| JVM heap, GC, active HTTP requests | Java client cost and concurrency |
| Read-after-write mismatches | Violations of freshness contract? |
| Unauthorized hit rejections | Scope and pipeline authorization issues |
| QPS, vector bytes, storage, replicas | Capacity and cost |

Distinguish retryable errors (network/throttling/transient) from schema/dimension/model mismatches (never retry the same payload infinitely). A vector query returning **0 valid hits** is not automatically an error: the filtered subset may be empty, models mismatched, threshold too high, or no relevant document exists.

### Rough Estimation

```text
raw_vector_bytes
  ≈ total_points × dimensions × bytes_per_dimension

total_storage
  ≈ vectors + ANN/index overhead + payloads + replicas
    + deleted/compaction generations + backups

query_wall_time
  ≈ embedding_latency + vector_search_latency
    + permission/source_fetch + rerank + network + serialization
```

These formulas are solely for bottleneck analysis. Calling an external embedding model can take longer than the nearest-neighbor search itself; tuning HNSW helps little if 80% of latency sits in the embedder. Trace the entire end-to-end path, not just database time.

### Tuning Must Track Quality

Speeding up queries can reduce ANN recall, vector compression can alter rankings, raising topK increases rerank costs, overly broad filters risk data exposure, and overly tight filters hurt recall. Every change must measure both **latency/cost** and **Recall@K + relevance labels** across representative tenants, languages, and categories.

## 16. Testing: From Schemas to Concurrency Bugs and Access Revocation

| Scenario | Setup | Oracle / Expectation |
| --- | --- | --- |
| Valid point upsert | Stable UUID, 4 dims, valid payload | Query by ID/tenant finds point per contract |
| Dimension mismatch | 3 numbers into 4-dim collection | Rejected cleanly, bad data not indexed |
| Non-finite value | NaN/Infinity/null | Java validation rejects before sending |
| Different model, same dimensions | Model v1/v2 both 4-dim | Query routing/version check prevents mixing spaces |
| Duplicate event retry | Same point ID + payload/version | Point count does not grow |
| Multi-chunk document | 10 chunks with 10 point IDs | Chunks do not overwrite one another |
| Chunk count shrinks | New version has 7 chunks instead of 10 | 3 stale chunks absent from active read path |
| Out-of-order events | v8 arrives before v7 | v7 cannot overwrite active generation v8 |
| Same business ID across tenants | T-1 and T-2 both own `DOC-17` | No cross-tenant overwrite or read |
| Query without tenant filter | Test request intentionally omits filter | Adapter/backend rejects or enforces mandatory filter |
| Payload visibility changes | Source flips PUBLIC → PRIVATE | Query and source auth block unauthorized access |
| High-selectivity filter | Tenant has 30 of 10M points | Measure recall/latency on authorized subset |
| Huge topK / oversized response | Client requests 1 million hits | Capped, no OOM/DoS |
| Score thresholds | Cosine and L2 differ in scale | Never share uncalibrated thresholds |
| Semantic vs exact | "handle duplicate events" vs `HTTP 409` | Compare vector/BM25/hybrid |
| Bulk/partial indexing | One chunk fails while others succeed | Checkpointed and repairable, not marked wholly complete |
| Upsert timeout | Lost response when point may have applied | Reconcile by point ID/version, never mint new ID |
| Delete/revoke | Document deleted or ACL revoked | Retrieval stops serving stale content within SLA |
| Model migration | Rebuild v2 alongside v1 | Cutover only after readiness/quality gates |
| Qdrant unavailable | Network timeout, 429/5xx | Bounded retry/circuit breaker, no hung HTTP calls |
| Embedding provider unavailable | Cannot generate query vector | Classified before vector DB, fallback per contract |
| RAG prompt injection | Chunk contains untrusted instructions | Retrieved content never becomes system command |
| Search-result hydration | Hit references a deleted document | Filtered out and metered; old chunk not leaked |

### Testing API Structure with a Demo Vector Collection

```text
Collection: knowledge-demo-v1
Dimension: 4, distance: Cosine

Points:
  id=A, tenant=T-1, vector=[1, 0, 0, 0], doc=D-1
  id=B, tenant=T-1, vector=[0, 1, 0, 0], doc=D-2
  id=C, tenant=T-2, vector=[1, 0, 0, 0], doc=D-3

Query from user authorized for T-1:
  embedding=[1, 0, 0, 0]
  filter tenantId=T-1
  limit=2

Expected:
  A ranks above B under cosine
  C MUST NOT be returned even though its vector equals A
  No raw cross-tenant payload leaves the service
```

This is a **deterministic** test for filtering and metrics. For real ANN recall, a larger dataset and exact baseline are needed; three vectors do not prove scalability or complex-filter recall.

### PASS, FAIL, INCONCLUSIVE

- **PASS:** exact expected points retrieved per tenant/version, memory and latency within bounds, retries/versions avoid duplicates or stale data, and test evidence is complete.
- **FAIL:** cross-tenant leak, stale point overwrites newer version, deletion fails contract, dimension mapping bug, or retrieval quality fails target.
- **INCONCLUSIVE:** missing version oracle, timeouts with unknown write outcome, tests failed to trigger real failover, or missing relevance labels for semantic quality.

Never run chaos tests on shared production systems; provision isolated test collections, scoped credentials, and embedding/query cost caps.

## 17. Capstone Exercise: Java Semantic Search in a Learning Platform

System context:

- MongoDB stores `KnowledgeDocument`; `tenantId` and `documentId` form the business key, each document has `version`.
- Redis caches popular APIs; Cassandra stores audit/event history; Neo4j provides the topic-linking graph.
- A Java indexer consumes MongoDB outbox events, chunks documents, calls a 768-dimensional embedding model, and writes to Qdrant.
- API `GET /knowledge/semantic-search?q=...` returns at most 10 reference chunks, filtering by tenant, visibility, model version, and freshness.
- Documents can change permissions, be deleted, be re-chunked under a new algorithm, or arrive via duplicated/out-of-order events.
- There is a plan to migrate from `embedding-v1` to `embedding-v2`, still 768 dimensions but a different semantic space.

**Practice Tasks:**

1. Propose an **ID – vector – payload** schema per chunk specifying `pointId`, `documentId`, `chunkId`, `documentVersion`, `modelVersion`, `tenantId`, `visibility`, and text/span offsets.
2. Explain why document ID is not used as point ID across chunks, and why a new random UUID must not be generated on retry.
3. Write the API call to create a collection with cosine metric and `size=768`; explain when separate collections or named vectors per model version are needed depending on engine.
4. Write a vector query with `tenantId` and `modelVersion` filters, `limit=10`, `with_vector=false`, returning only enough metadata to hydrate from MongoDB.
5. Write a Java adapter validating `vector.size()==768`, finite numbers, tenant from security context, and topK bounds; serialize JSON safely instead of string concatenation.
6. Design a workflow handling event v12 followed by v11; how do you block v11 from overwriting active points? When chunk count shrinks, how are stale chunks cleaned up?
7. Compare cosine, dot, and L2 on two collinear vectors with different magnitudes; explain why thresholds cannot be shared across models/metrics.
8. Route `"MongoWriteException 11000"` to lexical/BM25 and "prevent duplicate event processing" to semantic search, then propose hybrid reranking.
9. Build tests using Section 16's 3 points, a large tenant, a small tenant, permission revocation, network timeout, and model-v2 rebuild.
10. Propose metrics: Recall@10, nDCG if labeled, embedding latency, vector query P95/P99, projection lag, storage/replicas, unauthorized hit count, retries, and cost.
11. Explain why a completed Qdrant upsert creates no shared transaction with MongoDB, Redis, Cassandra, or Neo4j, and how the API handles unsynchronized freshness.
12. Describe the workflow for sensitive data erasure and prompt-injection defense when feeding retrieved snippets to a RAG pipeline.

**Reference Solution Notes:**

- One **point per chunk** with a stable ID; payload holds source keys, source/model versions, tenant/visibility, and verification metadata.
- Vectors are comparable only within the **same embedding space**; equal dimensions across two models do not imply compatibility. Metrics/normalization and indexes must match the contract.
- Queries must **filter directly inside the vector store**, never pulling global topK and filtering tenant afterward; hydrate content and **re-verify current permissions**.
- Indexers must preserve eventId/version, solve ordering, chunk manifests, and deletions. Retries with the same ID never spawn duplicate points; stale events never downgrade active versions.
- Illustrative Qdrant REST differs from pgvector SQL; every engine requires dedicated benchmarks for ANN recall, filter selectivity, load, permissions, and consistency.
- Source freshness and search visibility are **two distinct states**; use outbox, watermarks, idempotent projections, and reconciliation instead of assuming cross-store ACID.

**Key Takeaway:** accessing a vector store means designing a **data contract**, not merely calling a nearest-neighbor API. **Identity** governs updates, deletions, and deduplication; **vectors** define the space and metric for proximity; **metadata** bounds tenants, permissions, sources, and versions. Java adapters must validate inputs, serialize structured requests safely, bound topK, classify errors, and re-verify results. Whenever a vector store acts as a read model for MongoDB or another system, freshness, authorization, model migrations, replay, and reconciliation ultimately determine operational quality and safety.
