# Writing, Replacing, Updating, and Deleting Documents with the Right Java Client

## 1. Problem: Writing to a Search Store Is Not Like Saving a Row in a Primary Database

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications work with MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), and must recognize when to add a **search store** such as Elasticsearch, OpenSearch, or Apache Solr. Search stores are optimized for **indexing, text queries, filtering, aggregations, and result ranking**; writing documents into a search index follows different rules than mutating records in a transactional database.

Suppose an e-commerce system has a product:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "title": "Bàn phím cơ không dây",
  "categoryId": "keyboards",
  "priceMinor": 1299000,
  "updatedAt": "2026-11-29T09:30:00Z",
  "deleted": false
}
```

MongoDB may hold the authoritative product record; Elasticsearch or OpenSearch holds the **search document** so customers can search by title, category, and price. When the price drops from 1,299,000 to 1,199,000 minor units, the application can:

1. **Index** the entire new document, replacing the document at the same ID.
2. **Update** partially, modifying only `priceMinor` and `updatedAt`.
3. **Upsert** if the document is missing, depending on sync policy.
4. **Delete** the document from the index when the product is removed or disallowed.

These operations look simple, yet raise critical questions:

- What ID ensures retries do not create duplicate records?
- If two update events arrive **out of order**, will the older event overwrite the newer price?
- Does a successful Index API response mean the Search API sees the document immediately?
- Does a partial update preserve legacy fields that **should have been removed**?
- Can an old event **resurrect** an already-deleted document?
- When the Bulk API returns HTTP success while one item fails, how must Java handle it?
- If an alias points to a rolled-over index, where should creates, updates, and deletes go?

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **index, document, document ID, mapping, ingest pipeline, alias**, and the near-real-time search model.
2. Select a **Java client compatible with the exact product and version** instead of assuming Elasticsearch, OpenSearch, and Solr share one API.
3. Implement **create, replace/index, partial update, upsert, and delete** using deterministic IDs.
4. Inspect **write responses**, distinguishing acknowledgments, refreshes, search visibility, and replica durability.
5. Prevent **lost updates**, duplicate events, and out-of-order overwrites using appropriate versioning, sequencing, and conditional writes.
6. Use the **Bulk API** for high-volume ingestion, handling per-item errors, bounded retries, and backpressure.
7. Design **primary DB → outbox/CDC → search projection** pipelines with rebuild/reindex capability.
8. Manage mappings/analyzers, schema evolution, alias migrations, multi-tenant security, and realistic testing.

### 1.2. Technical Scope

Primary Java examples use **Elasticsearch Java API Client 8.x** (`co.elastic.clients.elasticsearch.ElasticsearchClient`) paired with a compatible Elasticsearch server. This is **one concrete choice for learning semantics**; a comparison section covers OpenSearch Java Client and SolrJ. Never import Elasticsearch packages into an OpenSearch project assuming compatibility; clients, server versions, and features must be verified separately.

Write API syntaxes, optimistic concurrency, Bulk/Update/Pipeline options, and refreshes look similar across several search engines, yet **exceptions, type names, analyzers, and consistency details vary**. Test all code snippets against your exact SDK/server versions, TLS/auth setup, and cluster before production use.

## 2. Search Documents, Indexes, and Identity

### 2.1. A Search Index Is Not a Relational Transaction Table

In Elasticsearch/OpenSearch, an **index** holds documents and a mapping defining how fields are represented for search. A document has metadata identity (typically `_id`) and a JSON body (`_source` if enabled).

```text
Index: products-v1
  _id = t-7:p-42
    _source:
      tenantId = t-7
      productId = p-42
      title = "Bàn phím cơ không dây"
      categoryId = "keyboards"
      priceMinor = 1299000
      ...
```

**Indexing** builds inverted indexes and query structures while the search engine manages translogs, segments, caches, and internal state per server design. A write may be acknowledged **before a subsequent search query sees** that document because search engines typically provide **near-real-time** semantics.

**Do not conflate a search "index" with a database "index"**: in MongoDB, an index is an auxiliary structure on a collection; in Elasticsearch, an index is a logical container holding shards, mappings, settings, and documents.

### 2.2. IDs Must Be Stable Across Retries and Rebuilds

Anti-pattern:

```text
POST /products/_doc
  body = product p-42

Timeout -> retry POST without specifying ID
  => may generate a new ID, creating two search documents for the same product.
```

Better:

```text
PUT /products-write/_doc/t-7%3Ap-42
  body = product p-42

Retry same logical command
  => targets the exact same _id.
```

Index/alias names here are illustrative. For multi-tenant systems, compute IDs from an **explicitly contracted business identity** such as `(tenantId, productId)` and normalize in Java. If `productId` is globally unique, it may serve as the ID, though tenant authorization checks are still required.

**Never rely on search-engine-generated IDs** for a projection rebuilt from MongoDB or Cassandra. Internal source record IDs should only be used if guaranteed stable by the system and propagated consistently to all consumers.

### 2.3. Identity Lives in Both Metadata and Document Body

A document contains:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "title": "Bàn phím cơ không dây"
}
```

Document `_id` should derive from those identity fields, yet **the search engine does not verify** that `_source.tenantId`/`productId` match `_id`. The Java writer must validate consistency before writing, and read queries must enforce tenant filters per security policy.

If a service accepts an unverified `_id` from a caller, it could update or delete another tenant's document. Enforce application-level access control and cluster role/index permissions rather than relying on ID formatting.

## 3. Choosing the Right Java Client for Product and Version

### 3.1. Three Similar Engines That Do Not Share One Interchangeable SDK

| Search Engine | Common Java Client | Notes |
|---|---|---|
| **Elasticsearch** | `co.elastic.clients.elasticsearch.ElasticsearchClient` (Java API Client) | Tied to compatible server versions; do not confuse with legacy REST High Level Client |
| **OpenSearch** | `org.opensearch.client.opensearch.OpenSearchClient` (OpenSearch Java Client) | Uses OpenSearch-published artifacts/transports; do not substitute Elastic's client |
| **Apache Solr** | **SolrJ** (e.g., version-matched HTTP Solr clients) | Different collection model, `uniqueKey`, add/atomic update/delete, and commit/`softCommit` |

All three perform document CRUD, yet **do not share identical JSON schemas, endpoints, query DSLs, or transaction models**. Spring Data modules for Elasticsearch or OpenSearch provide convenient repository abstractions; however, controlling Bulk items, versioning, refreshes, and per-item failures still requires understanding the underlying client API.

### 3.2. Never Pick a Client by Similar-Looking Package Imports

Using:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
```

requires a verified compatible **Elasticsearch Java API Client** dependency. For OpenSearch:

```java
import org.opensearch.client.opensearch.OpenSearchClient;
```

requires the matching **OpenSearch Java Client** and compatible transports. These two imports cannot be swapped simply by editing package names; models, overloads, exceptions, and runtime behaviors must all be verified.

### 3.3. Choosing the Operation by Intent

| Requirement | Approach |
|---|---|
| Write a brand-new document without overwriting | **Create** with `create` op type / optimistic guard |
| Sync a complete Product snapshot | **Index** by `_id`, writing the full document |
| Modify one field on an existing document | **Update API** with partial doc or controlled script |
| Modify if present; create if absent | **Upsert** when semantics allow |
| Remove a document by business key | **Delete** by `_id` (plus routing if configured) |
| Import 100,000 items | **Bulk** in batches, per-item checks, bounded concurrency |
| Rebuild index when changing analyzer/mapping | **Create new index → reindex → switch alias** |
| Ensure source commits reach eventual search | **Outbox/CDC + idempotent projector** |

In architectures using MongoDB, Redis, Cassandra, and Neo4j, **the search index is typically a read projection**: the source of truth sits in a store suited to business transactions/invariants, while the search engine handles query experiences. Exceptions exist when a search store is the primary store, in which case durability, backup/restore, deletions, auditing, and consistency must be engineered around the engine's actual guarantees.

## 4. Mapping Before Writing: Defining Search Semantics

Pushing arbitrary JSON into an index with **dynamic mapping** can infer the wrong type from the first record, causing later records to fail or generating unwanted mappings. Declare schemas for critical attributes before ingesting data.

### 4.1. Example Elasticsearch Mapping

```json
{
  "settings": {
    "index": {
      "refresh_interval": "1s",
      "number_of_shards": 2
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "productId": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "categoryId": { "type": "keyword" },
      "priceMinor": { "type": "long" },
      "updatedAt": { "type": "date" },
      "revision": { "type": "long" },
      "deleted": { "type": "boolean" }
    }
  }
}
```

This is an **illustrative index-creation body** for `products-v1` managed via migrations/provisioning. Shard and refresh values are demo defaults, **not universal production defaults**; primary shard count shapes routing, load distribution, query fan-out, cost, and future scaling.

### 4.2. Why Choose the Right Field Type?

| Field | Example | Typical Mapping | Reason |
|---|---|---|---|
| `tenantId` | `t-7` | `keyword` | Exact filtering, tenant isolation |
| `productId` | `p-42` | `keyword` | Exact lookup and deduplication |
| `title` | "Bàn phím cơ không dây" | `text` with analyzer | Tokenized/linguistic matching and scoring |
| `title.raw` | full title | `keyword` subfield | Exact sorting and aggregations when needed |
| `categoryId` | `keyboards` | `keyword` | Exact filtering and aggregations |
| `priceMinor` | `1299000` | `long` | Numeric range queries and sorting |
| `updatedAt` | ISO instant | `date` | Chronological filtering and sorting |
| `deleted` | `false` | `boolean` | Filter out soft-deleted items |

**Never flip `text` to `keyword`** if products still need full-text search. For Vietnamese, analyzer/tokenization, diacritic handling, synonyms, n-grams, and ranking need dedicated design and measurement. Standard tokenizers may not segment Vietnamese compound words as expected; verify real environment plugins/analyzers rather than inventing built-in configs.

### 4.3. Dynamic Mapping and Field Explosion

If sellers are allowed to send 10,000 arbitrary attribute names, the index accumulates thousands of fields, bloating cluster state/memory and making mappings brittle. Options include:

- Explicit schemas for filterable/sortable attributes.
- `flattened` or equivalent structures where queries and engine support fit.
- Storing opaque JSON in `_source` while **disabling indexing for arbitrary keys**.
- Separate indexes for product groups with fundamentally different schemas, if truly justified.

Limit document size, field count, nested objects, and payload size before writing. Never treat the search store as a dumping ground for raw long-term payloads when only a handful of fields are searchable.

### 4.4. Analyzer and Mapping Changes Usually Require Reindexing

Changing an indexed field's analyzer or switching `text` to `keyword` **cannot be applied directly to existing documents like a simple SQL column change**. Safe process:

1. Create `products-v2` with the new mappings/settings.
2. Backfill/reindex from the authoritative source (or old index where valid).
3. Catch up changes occurring during backfill.
4. Verify counts/checksums, query correctness, latency, and mappings.
5. Swap read and write aliases cleanly.
6. Retain a rollback/retention window for the old index.

**Successful writes into v2 do not prove search relevance matches v1.** Test analyzers, relevance, filters, sorting, and consumer contracts.

## 5. Java Elasticsearch API Client: Connection and Lifecycle

### 5.1. Initializing a Server-Compatible Client

Setup pattern for **Elasticsearch Java API Client 8.x** in a lab environment:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

// Endpoint from trusted config, e.g. http://localhost:9200
// for an isolated test environment.
String endpoint = config.getSearchEndpoint();

RestClient restClient = RestClient.builder(
    HttpHost.create(endpoint)
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient, new JacksonJsonpMapper());
ElasticsearchClient client = new ElasticsearchClient(transport);

// Client is reused across operations; on application shutdown:
transport.close();
```

This is a **lifecycle illustration**, not a sequential execution block (do not call `transport.close()` right before using the client). In Spring Boot, register the client/transport once as a singleton bean and close it on shutdown rather than creating a `RestClient` per HTTP request.

**Production** requires HTTPS/TLS with CA/certificate verification, proper authentication (API keys, IAM signing where applicable, or credential providers), least privilege, and secret rotation. Never hardcode passwords/API keys or disable TLS verification to "fix" certificate errors.

### 5.2. Dependencies and Compatibility

Illustrative Maven dependency (pin **the exact compatible stack version**):

```xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>PINNED_COMPATIBLE_VERSION</version>
</dependency>
```

Never mix Elasticsearch Java API Client with legacy `RestHighLevelClient` snippets. If your deployed product is **OpenSearch**, select `opensearch-java` and a supported transport for that version rather than swapping only the artifact ID while keeping Elasticsearch imports.

### 5.3. Connection Pooling, Timeouts, and Backpressure

Configure the HTTP client with:

- Connect, request, and socket timeouts matching SLAs.
- Connection pooling and concurrency limits.
- Budgeted retries with error classification.
- Proper auth/TLS, DNS/load balancers, and cluster endpoints.
- Operation-level latency/error metrics, avoiding logging PII documents.

Never write a Java loop creating **one client per document**. Nor should you fire unbounded futures for millions of documents without a bounded queue; throttle bulk ingestion to match CPU, heap, network, and cluster capacity.

### 5.4. Java Record Mapping the Search Document

```java
public record ProductSearchDocument(
    String tenantId,
    String productId,
    String title,
    String categoryId,
    long priceMinor,
    String updatedAt,
    long revision,
    boolean deleted
) {}
```

This is a **search projection**, distinct from API response DTOs or MongoDB entities. `updatedAt` uses an ISO-8601 `String` here to avoid extra date-serializer setup; if using `Instant`, configure Java Time support in your JSON mapper and verify date format mappings. `revision` is supplied by the source and mapped as numeric; however, storing `revision` in the document **does not stop stale events unless every write enforces a version guard**.

### 5.5. Building Deterministic, Unambiguous Document IDs

If `productId` is unique only within a tenant, include the tenant in the ID. Avoid naive `tenantId + ":" + productId` concatenation if either value may contain `:`.

A **length-prefixed**, URL-safe Base64 ID helper:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class SearchIdentity {
    static String productId(String tenantId, String productId) {
        if (tenantId == null || tenantId.isBlank()
                || productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Missing identity");
        }
        String raw = tenantId.length() + ":" + tenantId + productId;
        return Base64.getUrlEncoder().withoutPadding().encodeToString(
            raw.getBytes(StandardCharsets.UTF_8));
    }
}
```

This demonstrates **collision-free string-pair encoding**. Production code must enforce length bounds, consistent encoding, server `_id` byte limits, and policies for business key changes. If IDs are too long, hash a canonical representation with SHA-256, store both business IDs inside `_source`, and manage collision/migration rules.

**Never call `UUID.randomUUID()` on retries** for the same Product. When indexing or rebuilding from the source, every attempt for the same tenant/product must resolve to the same document ID.

## 6. Create: Insert Only When the Document Does Not Exist

### 6.1. Index API with op_type=create

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch.core.IndexResponse;

final class ProductCreator {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductCreator(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    IndexResponse create(ProductSearchDocument doc) throws Exception {
        String id = SearchIdentity.productId(
            doc.tenantId(), doc.productId());
        return client.index(i -> i
            .index(writeAlias)
            .id(id)
            .opType(OpType.Create)
            .document(doc)
        );
    }
}
```

This instructs the server to **create only if that document ID does not already exist**. If it exists, the server returns a conflict (typically HTTP 409) without overwriting existing content. Distinguish:

- **Create succeeded:** new document written per index rules.
- **Conflict 409:** ID already exists; could be a duplicate retry or a business key collision.
- **Timeout/connection reset:** **unknown outcome**; the document may have been created before the response dropped.

Never treat every 409 as "already succeeded" without comparing identity/payload. If an old and new request share an ID with differing payloads, check revisions or source state to detect conflicts.

### 6.2. Create Is Not a Global Unique Constraint Across Fields

Two documents with different `_id` values can still share the same `productId` inside `_source`. `opType(Create)` only enforces **uniqueness of target index + `_id`**, not SQL-style unique constraints across arbitrary fields.

Enforce business key uniqueness **in the source database** and derive a single deterministic `_id` in the projection.

### 6.3. Creating Through an Alias

A write alias like `products-write` must point to a valid target write index. When an alias spans multiple indexes, ensure `is_write_index` is properly configured. If a writer writes straight to `products-v1` while readers already moved to `products-v2`, search misses the new records despite successful writes.

With rollover/data streams, create/append semantics differ from mutable product indexes. Choose an **index/alias architecture suited to mutable documents** before implementing CRUD rather than assuming every target supports overwrites and deletes identically.

## 7. Index/Replace: Overwriting the Full Document by ID

### 7.1. Replacing with the Index API

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;

final class ProductIndexer {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductIndexer(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    IndexResponse replace(ProductSearchDocument doc) throws Exception {
        String id = SearchIdentity.productId(
            doc.tenantId(), doc.productId());
        return client.index(i -> i
            .index(writeAlias)
            .id(id)
            .document(doc)
        );
    }
}
```

If the document ID does not exist, the Index API **creates** it; if it exists, it **writes a new `_source`**, replacing the logical document at that ID. It does not merge fields:

```text
Old _source:
  title = "Bàn phím"
  priceMinor = 1299000
  tags = ["wireless", "keyboard"]

New _source:
  title = "Bàn phím cơ"
  priceMinor = 1199000

After replacement:
  tags is no longer in the new source
  (unless re-added by an ingest pipeline or application logic).
```

**Caution:** A projection built from a two-field HTTP PATCH **is insufficient** to replace the full document. Calling Index API with a partial DTO erases omitted fields. When replacing, construct a **complete, consistent snapshot** from the authoritative source.

### 7.2. Replace Can Cause Lost Updates

Two events:

```text
Event E21: Product priceMinor=1199000, revision=21
Event E20: Product priceMinor=1299000, revision=20

Delivery order: E21 -> E20
Blind index() calls:
  price 1199000 -> price 1299000 (stale overwrite)
```

A plain Index call **does not know which business revision is newer**. You need version guards or a projector that reads the latest snapshot. Never use consumer processing timestamps as source revisions; delayed older events would receive higher timestamps than newer ones.

### 7.3. Replacing with a Source Snapshot Should Include Version

A search document can carry:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "title": "Bàn phím cơ không dây",
  "categoryId": "keyboards",
  "priceMinor": 1199000,
  "updatedAt": "2026-11-29T10:00:00Z",
  "revision": 21,
  "deleted": false
}
```

If `revision` is included in `_source`, map it as numeric and enforce a comparison/guard strategy; **adding a `revision` field while still calling blind `index()` will not stop E20 from overwriting E21**. See optimistic concurrency and external versioning below.

### 7.4. Put/Index May Run Through an Ingest Pipeline

The server may apply an **ingest pipeline** to normalize values, extract fields, or compute derived attributes prior to indexing. Thus the actually stored document may **differ from the Java object sent**. Never let pipelines silently miscompute identity, tenant, revision, or price fields or coerce incompatible types. Version pipelines alongside mappings and tests.

## 8. Update: Modifying Part of a Document Without Full Replacement

### 8.1. Using the Update API with a Partial Document

To update only price and sync timestamp, call the Update API:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.UpdateResponse;
import java.util.LinkedHashMap;
import java.util.Map;

final class ProductPriceUpdater {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductPriceUpdater(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    UpdateResponse<ProductSearchDocument> changePrice(
            String tenantId, String productId,
            long newPriceMinor, String updatedAt) throws Exception {
        if (newPriceMinor < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        String id = SearchIdentity.productId(tenantId, productId);
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("priceMinor", newPriceMinor);
        patch.put("updatedAt", updatedAt);

        return client.update(u -> u
            .index(writeAlias)
            .id(id)
            .doc(patch),
            ProductSearchDocument.class);
    }
}
```

**Fundamental differences:**

- `Index/replace`: supplies the entire new document for that ID; omitted fields vanish.
- `Update(doc)`: merges provided fields into existing `_source` per Update API semantics; unmentioned fields typically stay intact.
- `Update` on a missing document returns **not found** unless an upsert option is enabled.
- Update may return **`noop`** if no change is detected, depending on request/server settings.
- A partial update is **not a full RFC JSON Patch** (`add/remove/move/test`).

If two writers concurrently modify `priceMinor`, this code **does not yet protect business revisions**; final value depends on arrival order at the shard rather than event creation order.

### 8.2. Updating Nested Objects and Arrays Must Be Intentional

Suppose a document holds:

```json
{
  "attributes": {
    "color": "black",
    "layout": "US"
  },
  "tags": ["keyboard", "wireless"]
}
```

A partial doc:

```json
{
  "attributes": {
    "color": "white"
  },
  "tags": ["compact"]
}
```

merges `attributes.color` per object-merge semantics, whereas **the `tags` array is replaced** wholesale as a new value. Never assume nested collections automatically "append items" or "merge elements by ID." Run integration tests against your engine/version for important shapes.

To remove a field from `_source`, **do not expect omitting it from a partial doc to delete it**. Use a full snapshot replacement or an update script explicitly removing the key, considering concurrency and permissions.

### 8.3. Removing a Field via Controlled Script

In Elasticsearch, a Painless script can mutate `ctx._source` inside the Update API. Conceptual REST body:

```json
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove('legacyCategory')"
  }
}
```

The Java API Client supports this via `UpdateRequest.Builder.script(...)` using the version-matched `Script` type. **Never accept arbitrary script source from HTTP clients**: scripts must be fixed server-owned templates with bound parameters, execution/load limits, and mapping tests.

Avoid scripted updates merely to dodge generating new snapshots if the task is a **schema migration across millions of documents**. Reindex + alias cutover with progress/error tracking is generally easier to operate.

### 8.4. Scripted Arithmetic Updates

Incrementing a view count:

```json
{
  "script": {
    "source": "ctx._source.viewCount += params.delta",
    "params": {
      "delta": 1
    }
  }
}
```

Incrementing executes atomically on the shard, yet **is not idempotent at the business level**: if the update commits and Java times out, retrying increments twice. Use operation/event IDs, receipts, or an authoritative event log for deduplication; never equate "server-side atomic update" with end-to-end exactly-once semantics.

### 8.5. Partial Updates Are Poorly Suited for Syncing Arbitrary Source Events

If the source emits **complete snapshots** on every revision, `Index/replace` with a version guard is far easier to verify than out-of-order partial updates. Partial updates fit when events are genuine **field-level deltas** with clear ordering/missing-doc handling.

Example events:

```text
ProductNameChanged(revision=20)
ProductPriceChanged(revision=21)
ProductCategoryChanged(revision=22)
```

If a consumer receives revision 22 before 20, blindly patching one field leaves the document inconsistent rather than at snapshot 22. Enforce per-entity ordering, fetch full snapshots from the source, or guard gaps and out-of-order delivery. **Never stamp `updatedAt = now()` on the consumer and call it the latest version.**

## 9. Upsert: Create If Missing, While Preserving Required Fields

### 9.1. Two Common Upsert Approaches

| Approach | When Present | When Missing |
|---|---|---|
| `Index` by ID | Replaces whole document | Creates whole document |
| `Update` with `upsert`/`doc_as_upsert` | Updates per `doc`/script | Creates using supplied `upsert` document |

If a projection requires multiple mandatory fields per mapping, calling `doc_as_upsert` with only:

```json
{
  "priceMinor": 1199000
}
```

can create a broken document **missing `tenantId`, `productId`, `title`, and `categoryId`** if the document did not exist yet—a severe bug when search and authorization rely on those fields.

### 9.2. Upserting via Index When Holding a Full Snapshot

```java
// product is a complete, valid ProductSearchDocument.
client.index(i -> i
    .index("products-write")
    .id(SearchIdentity.productId(
        product.tenantId(), product.productId()))
    .document(product));
```

For idempotent rebuilds/CDC carrying full snapshots, this pattern is simple and clear. You must still guard against out-of-order revisions; sharing `_id` solves duplicate documents, not **stale overwrites**.

### 9.3. Upsert Must Define Behavior When the Document Is Missing

Suppose `PriceChanged(p-42, 1199000)` arrives before the Product is indexed:

1. **Reject/defer:** route to a retry queue waiting for `ProductCreated`/snapshot.
2. **Fetch full snapshot:** read from MongoDB/source of truth and `Index` the full document.
3. **Upsert full document:** only if the event itself contains all attributes needed for a new document.
4. **Partial placeholder:** only if schemas/queries explicitly tolerate incomplete `PENDING` docs with defined cleanup.

Never synthesize a Product with an empty title just to "stop Update 404s"—that pollutes search results and breaks data contracts.

### 9.4. Upsert Does Not Prevent Lost Updates

Two Upsert events at revisions 20 and 21 arriving as 21 then 20 still revert the index unless guarded. "Create-if-missing" is orthogonal to **"only apply-if-newer"**. See versioning below.

## 10. Delete: Hard Delete, Soft Delete, and Conditional Delete

### 10.1. Deleting by `_id` in Java

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.DeleteResponse;

final class ProductDeleter {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductDeleter(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    DeleteResponse delete(
            String tenantId, String productId) throws Exception {
        String id = SearchIdentity.productId(tenantId, productId);
        return client.delete(d -> d
            .index(writeAlias)
            .id(id));
    }
}
```

**Do not merely check that the Java method threw no exception.** Inspect whether the result is `deleted` vs. `not_found` (and any HTTP errors), verify write alias/target, routing, and business expectations.

### 10.2. Delete Does Not Mean Instant Removal from All Search Results

If Delete is ACKed before a refresh, concurrent `_search` queries **may still see** the document briefly under NRT semantics. Conversely, real-time GET by ID and inverted-index search can reflect different freshness.

When "blocked products must disappear from users immediately," you must:

- Enforce authorization/visibility checks at the authoritative source.
- Consider `refresh=wait_for` on specific flows when latency budgets permit.
- Never rely solely on the search index to decide payment eligibility, sensitive data access, or revoked permissions.

A successful Delete also does not prove data is scrubbed from backups, snapshots, or replicas under retention policies. Privacy deletion compliance requires a dedicated workflow.

### 10.3. Soft Delete Using a Status Tombstone

One option:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "deleted": true,
  "revision": 22,
  "updatedAt": "2026-11-29T10:05:00Z"
}
```

Application queries must filter out `deleted=true`. Benefits:

- Preserves **revision/tombstone** state to block stale events from resurrecting the document.
- Supports auditing/state recovery if needed.

Tradeoffs:

- Documents stay in the index, consuming storage and requiring query filters.
- Sensitive source content may linger unless scrubbed.
- Requires scheduled retention/cleanup; never use soft deletes to delay mandatory privacy erasure.

A tombstone **existing only in the search index** does not replace a source-of-truth tombstone. Rebuilding from the source requires knowing which products were deleted and at what revision.

### 10.4. Delete Followed by a Late Event Can Resurrect the Document

```text
T1  Source: ProductUpdated revision=21
T2  Source: ProductDeleted revision=22
T3  Consumer applies delete revision=22
T4  Event revision=21 arrives late
T5  Blind index() -> product reappears in search
```

**A stable `_id` is not enough** to prevent T5. Compare revisions, retain a source tombstone/ledger, or apply versioned writes. When relying on search-engine external versioning, understand deletion tombstone lifetimes and GC limits; events arriving far later require checking the authoritative source.

### 10.5. Delete by Query Is a Different Operation

`DeleteByQuery` searches matching documents and deletes them in batches, risking version conflicts, partial failures, scroll/batch overhead, and long runtimes. It is **not** an atomic "delete all tenant items in one step" transaction. For a known document identity, use Delete by ID. For deleting millions of documents, use a job runbook with checkpoints, strict permissions, and verification.

**Never run `DeleteByQuery` with missing or mis-scoped tenant filters**: you risk wiping another tenant's data. On multi-tenant indexes, bulk deletions require peer review, dry-run counts, and restricted credentials.

## 11. Optimistic Concurrency: Sequence Numbers vs. Business Revisions

### 11.1. Two Distinct Kinds of Version Numbers

| Mechanism | Meaning | Best Suited For |
|---|---|---|
| `_seq_no` + `_primary_term` | Shard concurrency token for a document state | Read–modify–write on the same index, blocking overwrites when state changed |
| Internal `_version` | Engine's internal document version | Supported API checks; not an automatic business revision |
| **External version** | Externally supplied version enforcing order on index/delete | Projection snapshots with monotonically increasing revisions |
| `revision` inside `_source` | Application payload field | Only prevents stale overwrites if actively guarded/compared |
| Kafka/CDC offset | Stream progress per partition/order | Only defines ordering within that stream scope |

Never assign `updatedAt.toEpochMilli()` as a revision if clocks skew or multiple changes share a millisecond. When an entity needs strict update ordering, use a **per-entity monotonic sequence** or well-defined source version.

### 11.2. CAS with `if_seq_no` and `if_primary_term`

A writer can read a document and require "write only if unmodified since read":

```java
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.IndexResponse;

String id = SearchIdentity.productId("t-7", "p-42");
String concreteIndexOrSingleTargetAlias = "products-write";

GetResponse<ProductSearchDocument> current = client.get(g -> g
    .index(concreteIndexOrSingleTargetAlias)
    .id(id),
    ProductSearchDocument.class);

if (!current.found()) {
    throw new IllegalStateException("Cannot CAS absent document");
}

ProductSearchDocument newSnapshot = loadNewValidSnapshot();
IndexResponse updated = client.index(i -> i
    .index(concreteIndexOrSingleTargetAlias)
    .id(id)
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm())
    .document(newSnapshot));
```

`loadNewValidSnapshot()` is an illustrative service method; this snippet is not a complete class. If the document changed after GET, the server rejects the write with a version conflict (typically 409) instead of silently overwriting.

**Critical precondition:** GET and INDEX must hit **the exact same concrete document/index**, with identical routing and no alias swap between them. If the alias switches targets mid-flight, the old index's `seqNo`/`primaryTerm` **no longer apply** to the new index. Handle alias rotation/reindexing explicitly.

### 11.3. External Versioning for Monotonically Increasing Snapshots

If MongoDB/source assigns revision `21` and every Product snapshot carries a strictly increasing revision, you can use external versioning:

```java
import co.elastic.clients.elasticsearch._types.VersionType;

long revision = 21L; // Issued by authoritative source.
client.index(i -> i
    .index("products-write")
    .id(SearchIdentity.productId("t-7", "p-42"))
    .version(revision)
    .versionType(VersionType.External)
    .document(snapshot));
```

In **external** mode, a write whose version is **not strictly greater than the stored version** conflicts, so revision 20 cannot overwrite revision 21 when both target the guarded document properly.

Limitations:

- Server and client must support the API and chosen versioning mode.
- The source must supply **positive, monotonically increasing integers per document** within numeric bounds.
- Duplicate deliveries with the same revision trigger conflicts; consumers must distinguish **"exact revision already applied"** from real conflicts via reads/comparisons when necessary.
- Versioning must be enforced consistently across **index, update, and delete**; any unguarded write path breaks protection.
- When reindexing into a new index, version metadata may need preservation or rebuilding from source revisions; never assume the new index magically gets external versions right.

Some APIs offer `external_gte`, which allows equal versions to overwrite—risking corruption if differing payloads share a version. **Never pick `external_gte` just to silence conflicts without verifying payload identity.**

### 11.4. Deletions Must Also Be Version-Guarded

If deleted at revision 22, an unguarded delete followed by a revision 21 index recreates the document. Check how your **server/client's Delete API** supports external versions or `seqNo`/`primaryTerm` CAS, and pair it with source tombstones/ledgers outlasting deduplication windows.

Even with versioned deletes, engines retain deletion version metadata for a bounded window to catch near-concurrent races. For events delayed by days or weeks, do not rely solely on internal engine tombstones; **source-of-truth revisions + durable tombstones/reconciliation** provide safer protection.

### 11.5. `retry_on_conflict` Does Not Protect Business Ordering

Some Update APIs offer `retry_on_conflict` to retry internal optimistic concurrency races. That helps handle technical write contention, yet **does not know whether event revision 20 or 21 is newer**. If a script has non-idempotent side effects or needs business guards, retrying on conflict can re-run logic against undesired states.

**Rule:** pick one consistent write-path strategy (CAS, external revisions, per-key serialized consumers, or snapshot refresh) and test concurrency and reindexing. Never mix guarded and blind writes on the same documents.

## 12. Near-Real-Time: Write ACK Is Not Search Visibility

### 12.1. Refresh Is Neither Flush Nor Snapshot Backup

Elasticsearch/OpenSearch serve search through Lucene segments and refreshes. Typical timeline:

```text
T1  Java calls index() for p-42.
T2  Server returns ACK / IndexResponse.
T3  Java calls realtime GET by ID: may see the new document.
T4  Java calls SEARCH by title: may not see p-42 yet.
T5  Index refresh occurs.
T6  SEARCH by title now sees p-42.
```

This is a conceptual timeline; actual timing depends on index settings, refresh policies, replicas, and engine version. **Refresh** exposes eligible mutations in a new search snapshot; **flush**, **translog**, commits/checkpoints, and **snapshot backups** address other storage/durability concerns. Never treat "refresh succeeded" as proof a document is backed up.

### 12.2. Refresh Options

Supported write APIs often offer:

| Mode | Conceptual Meaning | Tradeoff |
|---|---|---|
| Default / `false` | Rely on index's periodic refresh schedule | Best throughput; search visibility lags |
| `wait_for` | Wait until a scheduled/eligible refresh makes the change visible | Higher latency and refresh-listener pressure; avoids forcing refreshes per simple request |
| `true` | Force immediate refresh on involved shards | Resource-heavy; never set as default for all writes |

Java example using Elasticsearch API Client:

```java
import co.elastic.clients.elasticsearch._types.Refresh;

client.index(i -> i
    .index("products-write")
    .id(documentId)
    .document(product)
    .refresh(Refresh.WaitFor));
```

Apply this **selectively per flow**, such as a low-QPS admin screen requiring immediate search visibility after save. Never set `Refresh.True` at 50,000 writes/s merely to avoid proper waiting in tests.

### 12.3. "Write Then Search" Workflows Need Explicit Consistency Contracts

Depending on business needs:

1. **Read directly from the source by ID** on the confirmation page; accept slight lag in search listings.
2. Use `refresh=wait_for` on low-frequency interactive edits when latency allows.
3. Show a UI indicator such as "syncing search results."
4. Track event receipts/sync watermarks so the UI knows the projector reached that revision.
5. When **immediate latest state** is mandatory for a business decision, read/transact against the source of truth rather than relying on the search index.

Even `wait_for` on a single document write **never forms a snapshot transaction across multiple indexes, shards, or MongoDB/Redis/Cassandra/Neo4j**.

### 12.4. Request Outcomes Must Be Granularly Reported

In logs and metrics:

```text
SOURCE_COMMITTED
OUTBOX_EVENT_PUBLISHED
SEARCH_WRITE_ACKED
SEARCH_REFRESH_VISIBLE
READER_RECONCILED
```

These are **distinct milestones**, never to be collapsed into a vague `SUCCESS`. If the source committed while Elasticsearch is unreachable, users keep working against the authoritative store while the outbox queues projection updates for replay.

## 13. Routing, Aliases, and Target Indexes: Writing to the Right Place

### 13.1. Routing Is Not Merely an Optimization Toggle

Elasticsearch/OpenSearch route documents to shards using a hash of `_id` by default, or a supplied `routing` value. If you index with:

```text
INDEX _id = t-7:p-42, routing=t-7
```

subsequent GET, UPDATE, and DELETE calls for that ID must supply the **matching routing** when required by index/query rules. If Java omits routing during delete or replace:

- Requests can hit the wrong shard and return `not_found`.
- Indexing with a different routing can create logical duplicate document IDs on another shard where engine rules permit.
- Tenant searches can observe both old and new versions, corrupting results.

Never blindly route by tenant if one tenant generates overwhelming traffic: funneling a hot tenant onto one shard worsens **hot partitions**. Evaluate workload skew, shard counts, query isolation, and shard splitting before adopting custom routing.

### 13.2. Java Example with Consistent Routing

```java
String routing = product.tenantId();
String id = SearchIdentity.productId(
    product.tenantId(), product.productId());

client.index(i -> i
    .index("products-write")
    .id(id)
    .routing(routing)
    .document(product));

client.delete(d -> d
    .index("products-write")
    .id(id)
    .routing(routing));
```

Both operations must share the **exact same routing scheme**. Changing a routing scheme requires migrating/reindexing rather than simply editing Java routing code while leaving old documents on previous shards.

### 13.3. Read Aliases and Write Aliases Serve Different Roles

Example:

```text
products-read  -> products-v2
products-write -> products-v2  (one write target)

During migration:
products-read  -> products-v1
products-write -> products-v2
```

If `products-read` still points to v1 while `products-write` already points to v2, Java writes succeed yet user searches miss them. This is not a refresh bug: **reads and writes intentionally point to two different indexes** mid-migration.

A safe switchover strategy must verify:

1. Backfill data has finished indexing into v2.
2. Updates occurring **during** backfill were replayed into v2.
3. No writers keep targeting v1 after cutover.
4. Alias switches use the engine's atomic alias API.
5. Controlled dual-writes or change-stream catch-up with revision guards are active if needed.
6. Tenant/query reads align with the new mapping.

Alias switching is fast, yet **end-to-end data correctness never comes automatically from alias atomicity**.

### 13.4. Rollover/Data Streams Differ from Mutable Product Indexes

Search engines offer lifecycle policies, index templates, and data streams for logs/time-series. Data streams target **append/create workloads**, whereas Products are frequently **updated and deleted by ID**.

Do not switch `products-write` to a data stream assuming Update/Delete by ID behave identically to a mutable alias. With backing indexes and rollover, locating concrete targets gets tricky; match the model to the data:

| Data | Model to Consider |
|---|---|
| Product catalog updating title/price/status | Mutable index + read/write aliases |
| Time-ordered append audit/log events | Data stream / time-based indexes with lifecycle |
| User profile search | Mutable documents keyed by global business ID |
| Replayable event read model | Rebuildable index via snapshot + change catch-up |

### 13.5. Index/Alias Permissions Are Part of Security

Restrict writer credentials to creating/updating/deleting only assigned indexes/aliases; restrict reader credentials to search queries. Never embed superuser credentials in the Java app just to simplify Bulk or `DeleteByQuery`. Admin operations—dropping indexes, swapping aliases, editing mappings—require separate privileges and auditing.

## 14. Bulk API: Batching Operations Requires Per-Item Checking

### 14.1. Bulk Optimizes Throughput, Not Transactions

The Bulk API bundles `index`/`create`/`update`/`delete` operations into one HTTP call to slash per-request overhead and leverage ingestion pipelines. However:

- There is **no all-or-nothing atomicity** across the batch.
- 999 operations can succeed while 1 fails.
- The top-level HTTP request succeeds while `BulkResponse.errors()` is `true`.
- Each operation runs individually on its target shard/index.
- A mapping error on one document does not roll back other documents.

Example:

```text
Bulk request:
  1. INDEX Product p-1 -> status 201, created
  2. INDEX Product p-2 -> status 200, updated
  3. CREATE Product p-3 -> status 409, version_conflict
  4. INDEX Product p-4 -> status 429, rejected
  5. DELETE Product p-5 -> status 200, deleted

BulkResponse.errors = true
```

**Never** check HTTP 200 alone and checkpoint all 5 logical operations as complete.

### 14.2. Building BulkRequest with the Elasticsearch Java API Client

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import java.util.List;

final class ProductBulkIndexer {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductBulkIndexer(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    BulkResponse indexMany(List<ProductSearchDocument> batch)
            throws Exception {
        if (batch.isEmpty() || batch.size() > 500) {
            throw new IllegalArgumentException("Require 1..500 docs");
        }

        BulkRequest.Builder bulk = new BulkRequest.Builder();
        for (ProductSearchDocument doc : batch) {
            String id = SearchIdentity.productId(
                doc.tenantId(), doc.productId());
            bulk.operations(op -> op.index(i -> i
                .index(writeAlias)
                .id(id)
                .document(doc)));
        }

        BulkResponse response = client.bulk(bulk.build());
        if (response.errors()) {
            for (BulkResponseItem item : response.items()) {
                if (item.error() != null) {
                    // Never log full documents or PII.
                    recordFailure(item.id(), item.status(),
                                  item.error().reason());
                }
            }
        }
        return response;
    }

    private void recordFailure(
            String id, int status, String reason) {
        // Production: persist safe outcome keyed by operation ID.
    }
}
```

**The 500-document cap is an example rule**, not a universal Elasticsearch setting. Real systems must bound **both operation count and total payload bytes**, especially for large text fields. Benchmark ranges such as 100–1,000 actions and a few MB per batch against your actual cluster and workload.

### 14.3. Retrying Only the Appropriate Operations

Suppose `p-4` fails with 429 due to shard/write-thread-pool overload, while `p-3` fails with 409 due to create conflict:

- **429/503 transient overload:** enqueue only failed items into a bounded retry queue with backoff/jitter and deadlines **when idempotent/guarded**.
- **409 conflict:** determine whether a stale revision should be skipped, a duplicate already applied, or a concurrency race requires re-reading the source; never retry blindly.
- **400 `mapper_parsing_exception`:** fix data/mapping; retrying identical payloads is futile.
- **404 update missing:** delay event, fetch full snapshot, or apply intentional upsert rather than creating schema-incomplete docs.
- **401/403:** fix credentials/permissions rather than retrying thousands of times.

Correlate each `BulkResponseItem` back to its **source operation** by position and ID. Bulk response items mirror input order, yet never rely on `id` alone as a lookup key if one batch holds multiple operations on the same document. Either assign unique operation IDs/sequences or avoid duplicate IDs within the same batch.

### 14.4. Whole-Request Failures Leave Unknown Outcomes

Scenario:

```text
Java sends Bulk #42 containing 200 docs.
Server processes 190 docs.
Connection resets before Java receives the response.
Java has no BulkResponse to know which 190 docs applied.
```

You **cannot conclude "0 docs were written."** Safe retry requires:

1. Deterministic business IDs and document revisions.
2. Full snapshots and version guards wherever possible.
3. State inspection or replay from the authoritative source.
4. Avoiding non-idempotent scripted increments under at-least-once delivery.
5. Advancing offsets/checkpoints only once operations have durable recovery paths.

A Bulk call may succeed on some shards and fail on others; **Bulk provides no cross-shard transaction commit**.

### 14.5. BulkIngester and Bounded Concurrency

Compatible Elasticsearch Java API Client releases provide helpers such as `BulkIngester` to accumulate operations, flush by count/bytes/interval, and cap in-flight requests. Still, using a helper **does not exempt you from**:

- Capturing per-item failures inside callbacks/listeners.
- Committing source offsets only after item outcomes or durable retry handoff.
- Bounding memory and queued batches.
- Monitoring retries, rejected writes, thread pools, CPU/heap, and refresh/merge pressure.
- Enforcing version/routing guards on replay.

Design high-volume ingestion like this:

```mermaid
flowchart TD
    A[Outbox / CDC / event source] --> B[Validate and map search document]
    B --> C[Bounded queue]
    C --> D[Bulk batches: size and byte budget]
    D --> E[Elasticsearch / OpenSearch]
    E --> F{Per-item result}
    F -->|Success or recognized stale| G[Advance recoverable checkpoint]
    F -->|Retryable and idempotent| H[Backoff + retry queue]
    F -->|Permanent mapping/data error| I[DLQ + alert + repair]
    H --> D
```

`create`, `index`, and `delete` carry different idempotency semantics: **never apply one blind retry policy to all**.

### 14.6. Do Not Refresh Every Batch Unless Required

Importing 10 million documents with `refresh=true` every 100 docs spawns tiny segments and spikes merge/search overhead. For bulk/reindex jobs, rely on normal refresh settings or temporarily tune them under a runbook, **restoring original settings** afterward. Weigh replica and durability trade-offs before altering production settings.

Never lower refresh intervals, replica counts, or merge policies in production solely because a simple benchmark showed higher ingest speed without evaluating consistency, resiliency, and query latency.

## 15. Java Client Error Taxonomy and Retry Policies

### 15.1. Signal Handling Table

| Signal | Example | Handling |
|---|---|---|
| `created`/`updated`/`deleted` | Item write succeeded | Record result; advance checkpoint per workflow |
| `noop` | Partial update changed nothing | Treat as synced if revision/payload match |
| `not_found` / 404 | Update/delete target absent | Distinguish idempotent delete vs. update needing full snapshot |
| 409 version conflict | Duplicate create or failed CAS/external revision | Classify stale event, duplicate, or race; never blind retry |
| 400 mapping/parse error | `price` is String instead of `long` | Fix producer/schema; DLQ without infinite retries |
| 429 rejected/throttled | Write thread pool or cluster overload | Reduce concurrency, backoff+jitter, guarded retry |
| 503 or transient infra error | Shard unavailable / stressed cluster | Monitor cluster health, limited retry, recovery |
| Connection timeout/reset | Response lost | **Unknown outcome**; reconcile/idempotent replay |
| 401/403 | Credential/permission error | Fix auth/ACLs; never blind retry |
| Missing alias/index | Wrong write target or unready migration | Fix config/migration; do not auto-create random indexes |

Exact status codes and error reasons vary across engines and versions; inspect **client-exposed exceptions and error structures** rather than parsing free-form message strings alone.

### 15.2. Java Exception Boundary Example

```java
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import java.io.IOException;

try {
    client.index(i -> i
        .index(writeAlias)
        .id(documentId)
        .document(product));
} catch (ElasticsearchException serverError) {
    // Server response holds status and error type/reason.
    // Classify conflicts, bad mappings, overload, authorization.
    // Check pinned client version's error API; do not retry all.
    throw serverError;
} catch (IOException transportError) {
    // Network/transport: server may already have applied the write.
    // Replay safely only via business ID + revision/receipt.
    throw transportError;
}
```

This is an exception boundary skeleton, not a complete retry framework. Check exact exception classes and built-in transport retry settings for your client version. Most importantly, **preserve business identity and payload across retries of a logical operation**.

### 15.3. Exponential Backoff with Jitter and Budgets

Illustrative retry schedule:

```text
Attempt 1: immediately after retryable failure
Attempt 2: random delay 0..100 ms
Attempt 3: random delay 0..200 ms
Attempt 4: random delay 0..400 ms
Attempt 5: random delay 0..800 ms
Stop once deadline or attempt budget is reached; route to durable queue.
```

This is **not a universal cluster preset**. Measure latencies, concurrent batches, SLAs, and queue depths. If 10,000 producers retry simultaneously after an outage, backoff without jitter triggers **thundering herds**, while unbounded retries amplify outages.

### 15.4. Retries and DLQs Must Retain Repair Context

A DLQ record should provide sufficient investigative context:

```json
{
  "operationId": "product-t7-p42-rev21",
  "sourceCollection": "products",
  "businessId": "t-7/p-42",
  "revision": 21,
  "operation": "INDEX",
  "attempts": 5,
  "errorClass": "MAPPING_CONFLICT",
  "firstSeenAt": "2026-11-29T11:00:00Z"
}
```

Avoid storing full PII payloads directly in DLQs. Store a secure pointer to the authoritative source or an encrypted payload under retention and access policies. DLQs need repair/replay tooling preserving **exact semantic identity and revision**, never blindly replaying permanent errors.

## 16. Syncing the Source Database and Search Store: Never Blindly Dual-Write

### 16.1. Direct Dual-Write Hazards

Suppose a Java service executes:

```java
mongoTemplate.save(product);
elasticClient.index(/* index product */);
```

If MongoDB commits and Elasticsearch fails or times out, only the source has the new version. If reversed, search exposes uncommitted products. Calling two APIs in one Java method **does not form an atomic transaction across MongoDB and Elasticsearch**.

Even when MongoDB uses a local transaction and Elasticsearch acknowledges writes, **there is no shared commit coordinator** merely because both sit inside Spring `@Transactional`. Design for eventual consistency and recovery.

### 16.2. The Outbox/CDC Pattern

```mermaid
flowchart LR
    A[Product API] --> B[MongoDB transaction]
    B --> C[Product + Outbox event]
    C --> D[Relay / Change Stream / Broker]
    D --> E[Java Search Projector]
    E --> F[Validate + Stable _id + Revision guard]
    F --> G[(Search Index)]
    E --> H[Retry queue / DLQ]
```

Process:

1. API updates Product in the authoritative source.
2. Within the same **source transaction** (where deployment topology supports it), write a `ProductChanged` outbox event with event ID and revision.
3. A relay reads the outbox and publishes to the broker/queue (redeliveries possible).
4. The Java projector converts the event into a search snapshot or fetches the latest snapshot.
5. Index using deterministic IDs and version/ordering guards.
6. Checkpoint the event only after write acknowledgment or durable retry persistence.
7. DLQ + reconciliation catch mapping bugs, outages, and missed events.

**Outbox does not guarantee exactly-once delivery to every consumer**; its primary guarantee is not losing event emission across source commits. Consumers still must handle idempotency and revisions.

### 16.3. Minimum Event Contract

```json
{
  "eventId": "evt-91",
  "aggregateType": "PRODUCT",
  "tenantId": "t-7",
  "aggregateId": "p-42",
  "revision": 21,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T10:00:00Z",
  "schemaVersion": 2
}
```

This envelope describes business identity, revision, and operation. Payloads may:

- Carry the full snapshot inside the event (larger messages, easy replay).
- Carry only references and fetch the latest state from MongoDB (reduces out-of-order bugs, increases source reads and delete handling needs).
- Carry deltas with strict ordering guarantees (complex across gaps and replays).

**Never mix strategies haphazardly**: if handler A applies deltas from old events, handler B fetches current snapshots, and handler C blind-indexes from cache, search state loses consistency.

### 16.4. Representing Revisions in Projections

Suggested contract:

```text
aggregateKey = (tenantId, productId)
sourceRevision = monotonic long within aggregate
searchId = stableEncoding(aggregateKey)
payload = complete snapshot from that revision
deleteEvent = source tombstone with strictly newer revision
```

If using external versioning, apply revisions consistently across **all write paths**, not just `Index`. If using index `seqNo`/`primaryTerm`, the projector must run read–CAS–retry/re-fetch and handle alias switches. Even with partition-ordered streams keyed by **aggregate key**, rebuilds/replays still require version guards since broker order is not a permanent version contract.

### 16.5. Out-of-Order Events

```text
Source:
  r20 -> title updated
  r21 -> price updated
  r22 -> product deleted

Delivery:
  r22 -> r20 -> r21
```

Desired outcome: **search never displays the deleted product**, regardless of delivery order. Strategies:

- Retain source tombstone r22 long enough and enforce revision guards on every event.
- When receiving r20/r21, fetch current source state, see deleted r22, and refuse to resurrect.
- During reindexing, read source snapshots and replay change streams from a proper checkpoint.
- For hard deletes, keep a source operation ledger/tombstone protecting against ancient events arriving past search-store version GC windows.

Deterministic `_id` and `IndexResponse.result()` alone never prove a document holds the latest state.

### 16.6. When the Search Index Is Lost or Must Be Rebuilt

**Rebuilding** needs an authoritative source and catch-up phase:

```text
T0  Finalize new schema/mapping for products-v2.
T1  Record starting change offset/watermark.
T2  Backfill versioned snapshots from source.
T3  Replay changes occurring during backfill.
T4  Verify projector caught up to defined cutoff.
T5  Test queries, counts, visibility, deletes, tenants.
T6  Switch read/write aliases per runbook.
T7  Monitor lag; retain v1 briefly for rollback if safe.
```

If backfill writes newer snapshots while unguarded old events replay afterward, step T3 can **regress data**. Likewise, if backfill scans only live Products, previously deleted documents must remain excluded: when populating a clean v2, never replay old Creates after Deletes without version/order guards.

### 16.7. Search Projection vs. Source of Truth

| Need | Reliable Authority |
|---|---|
| Keyword search, facets, ranking | Synchronized search index |
| Confirming official checkout price | Product/Price service or primary DB |
| Deciding whether User may read sensitive Product | Authorization source, not search filters alone |
| Durable event analytics | Event store / Cassandra where architected |
| Caching hot reads | Redis with invalidation/revisions/TTL |
| Multi-hop Product–Topic–User graph | Neo4j projection or graph source per design |

Search can trail the source by seconds or longer during outages. **Define lag SLAs and UI messaging** ("syncing", "not yet indexed") rather than mistaking a search 404 for deleting the source Product.

## 17. Reindexing, Alias Migrations, and Safe Schema Evolution

### 17.1. Mappings Are Not RDBMS Schema Migrations

Suppose `priceMinor` was mapped as `keyword` because an initial document sent `"1299000"`; now numeric range sorting is needed:

```text
products-v1: priceMinor keyword -> wrong lexicographic sort.
products-v2: priceMinor long    -> proper numeric sort/range.
```

Do not just switch the Java field from `String` to `long` and keep writing into v1. Instead:

1. Create v2 with the proper mapping.
2. Clean/normalize source data; check malformed values.
3. Backfill and catch up event revisions.
4. Run regression tests for queries, filters, ranges, and sorting.
5. Switch aliases at the planned cutover point.

### 17.2. Alias Switching Does Not Guarantee Business Correctness

Logical progression:

```text
Before:
  products-read  -> products-v1
  products-write -> products-v1

During:
  backfill products-v2
  replay changes to products-v2

After:
  products-read  -> products-v2
  products-write -> products-v2
```

Alias updates execute atomically within the engine's metadata API, yet **do not lock MongoDB or brokers**. Account for in-flight writes, queues, and concurrent events during cutover.

### 17.3. Dual-Writing Is Optional, Not the Default

Writing simultaneously to v1 and v2 during migration reduces lag, yet:

- Every logical update must succeed **in both places**, risking partial divergence.
- Differences in mappings or ingest pipelines cause drift.
- Doubles CPU, disk, write queues, and cost.
- Deletes may apply to v1 while missing v2.

If used, share operation IDs/revisions, reconcile both indexes, and set a sunset date. Having **durable replayable source events** is usually cleaner than letting application APIs juggle dual-writes with ambiguous timeouts.

### 17.4. Verifiable Cutover Checklist

| Condition | Evidence |
|---|---|
| v2 mapping correct | Verify field types, analyzers, pipelines |
| Backfill complete | Counts per tenant, sampled keys/checksums |
| Latest revisions | Sample comparison vs. source, lag/offsets |
| Deletes honored | Tombstone and late-event tests |
| Queries correct | Full-text, filters, sorts, highlights/facets |
| Unambiguous write target | Write alias and index permissions verified |
| Sufficient resources | Shard size, CPU/heap, disk, queues, p95/p99 |
| Rollback ready | Keep v1/snapshots, plan reverse replay from source |

**Matching document counts are not enough**: counts can match while tenants, prices, analyzers, or resurrected deletions are wrong. Sample and reconcile by business IDs and revisions.

## 18. Security and Resource Limits When Writing/Searching Documents

### 18.1. Protecting Tenant Isolation End-to-End

In a shared multi-tenant index, every document needs a canonical tenant ID. The Java write path must:

1. Authenticate callers and extract tenant from a trusted principal.
2. Verify Product ownership in the source/authorization layer.
3. Derive deterministic `_id` from tenant + Product identity.
4. Write `tenantId` into `_source` consistent with document ID/routing rules.
5. **Always include tenant filters** and access policies on search queries.
6. Never let HTTP clients select target indexes, routing, aliases, scripts, or arbitrary tenants.

An API like:

```text
DELETE /search/products/{id}?index=all-customer-data
```

must never accept arbitrary target indexes from callers. The service selects allowed aliases by tenant/role and verifies business ownership before deleting.

### 18.2. Search Documents Should Hold Only Searchable/Display Data

Never dump the entire MongoDB Product document into Elasticsearch just because `index(document)` accepts any JSON object. Never index indiscriminately:

- Passwords/hashes, access tokens, session secrets.
- Full customer PII unnecessary for search.
- Payment instruments or sensitive identifiers.
- Internal audit logs or unpublished draft notes.
- Massive nested attributes unused in queries.

Define a **dedicated projection DTO** with only needed search, filter, sort, and display fields. Display-only fields that need no filtering/searching can disable indexing in mappings to save inverted-index and `doc_values` overhead.

### 18.3. Query Filters Differ from Authorization

A `tenantId` filter is essential yet insufficient alone for caller authorization. If a Product switches from PRIVATE to PUBLIC or vice versa, the index may lag behind. For strict access control:

- Authorize at the source or dedicated permission service.
- When search serves candidate retrieval, re-check sensitive hits before returning details.
- Maintain revocation policies rather than tolerating exposure during refresh lag.
- Restrict logs, highlights, and `_source` fields so restricted data never leaks.

### 18.4. Scripts Expand the Attack Surface

Executing an update script supplied by an HTTP request risks CPU exhaustion or unauthorized mutations. Safer flow:

```text
User request: change price to 1199000
-> Domain command validated + authorized
-> Java builds a known UpdateRequest template
-> Bind price/revision as parameters
-> Server executes controlled script or full snapshot update
```

Never execute user-supplied Painless source, nor allow callers to choose target indexes or bulk action types arbitrarily. Bound script usage, request sizes, and write rates.

### 18.5. Privacy-Compliant Data Erasure

Hard-deleting from the search index does not erase documents from:

- MongoDB / source of truth.
- Redis caches / search-result caches.
- Cassandra audit/event stores.
- Neo4j graph projections.
- Snapshots/backups, replicas, and log pipelines.

Privacy deletion workflows must span **sources, projections, caches, event retention, and backups per policy**. Soft deletes are unsuitable when sensitive fields must be scrubbed. Confirm completion within defined legal/compliance scopes rather than equating `DeleteResponse` `deleted` with total byte erasure everywhere.

## 19. Operations: Measuring Indexing Throughput, Errors, and Sync Lag

### 19.1. Essential Metrics

| Group | Metric or Question |
|---|---|
| Ingest throughput | Logical documents/s split by create, replace, update, delete |
| Bulk outcomes | Successful items, failed items by code/reason, batch bytes |
| Queue health | In-flight batches, pending queue, retry queue, DLQ age |
| NRT lag | Time from source commit to search visibility |
| Source lag | Outbox/CDC offset and oldest unprocessed event age |
| Concurrency conflicts | 409s from create/CAS/external version; stale event ratio |
| Cluster write pressure | CPU/heap/GC, indexing latency, write thread-pool rejections |
| Lucene segments/merges | Segment counts, merge pressure, refresh frequency |
| Disk/storage | Index size, free disk, shard allocation, disk watermarks |
| Search latency | p50/p95/p99 query latency under concurrent ingestion |
| Data correctness | Tenant counts/checksums, missing/stale/duplicate docs |
| Security | Unauthorized write/delete attempts, schema errors, oversized payloads |

**Do not watch index HTTP requests/s alone.** One Bulk call with 500 documents differs drastically from 500 single calls; measure **logical documents indexed/s** and **per-operation outcomes**.

### 19.2. Runbook: Slow Indexing or 429 Rejections

1. Identify the **resource** (index/alias/concrete shard/cluster), operation, timestamp, and status/reason.
2. Check disk/cluster health, shard allocation, node CPU/heap/GC, and write thread pools.
3. Inspect batch bytes, operation counts, document sizes, and analyzer/pipeline costs.
4. Check refresh intervals, merge pressure, shard counts, and competing query traffic.
5. Lower concurrency/producer rates, apply backpressure, and enforce capped retries.
6. Separate 429s from 400 mapping errors and 409 conflicts; never retry all identically.
7. Verify pipelines and alias targets were not altered during a rollout.
8. Once stabilized, replay the DLQ and reconcile source revisions.
9. Monitor p99 search latency, source lag, error rates, and document accuracy before declaring recovery.

Never blindly add primary shards or heap memory; indexing bottlenecks frequently stem from pipelines, analyzers, hot routing, disk I/O, or over-sharding.

### 19.3. Runbook: User Saved Changes, Yet Search Misses Them

```text
Q1: Did source MongoDB commit?
Q2: Was the outbox event published/consumed?
Q3: Did the search write ACK or go to DLQ?
Q4: Has refresh run? Do GET by ID and Search API disagree?
Q5: Do read and write aliases point to the same target?
Q6: Do query tenant/category/deleted filters match?
Q7: Does mapping index the title field with the expected analyzer?
Q8: Does the search query target the right index/routing/version?
```

Avoid reflexively calling cluster-wide `indices.refresh`. If writes never arrived or hit the wrong alias, refreshing fixes nothing. Nor should you backfill the entire index every time a single item goes missing.

### 19.4. Runbook: Deleted Product Reappeared

Investigation steps:

1. Check latest source revision and delete/tombstone event.
2. Inspect event delivery order and retry logs.
3. Hunt for any write path still calling blind `Index` without version guards.
4. Check external version/tombstone retention windows and recent reindexes/alias cutovers.
5. Check whether differing IDs or routing caused duplicate records.
6. Reconstruct authoritative snapshot/tombstone state during repair.
7. Add regression test `delete rev22 → delayed update rev21`.

When multiple Java services write to one index, **a single service omitting version guards breaks safety for all others**. Enforce **single-writer/projector ownership** or a verified shared contract.

### 19.5. Indexing Capacity Planning

Estimation example:

```text
documents/day         = 8,000,000
avg source bytes      = 1,200
source bytes/day      = 9.6 GB (excluding indexing overhead)
indexing burst factor = 4x
retention             = per business policy
```

Actual index size may exceed or shrink relative to raw JSON depending on mappings, analyzers, `doc_values`, stored fields, compression, replicas, and segment merges. Never multiply raw bytes by a fixed constant and treat it as a guaranteed billing forecast.

During parallel v1 + v2 rebuilds, reserve disk headroom **for both indexes**, merge/refresh overhead, replicas/snapshots, and live search traffic. Running out of disk during reindex triggers cluster write blocks and degraded health rather than simply slowing the job.

## 20. Testing: From Java Responses to Truly Searchable Documents

Mocked unit tests verify Java request construction, yet **prove nothing about analyzers, mappings, refreshes, routing, or server version conflicts**. Run tests against a real search engine instance matching your project's client/server version.

### 20.1. Functional Matrix

| Case | Setup | Assertion |
|---|---|---|
| New create | Index lacks ID `t-7/p-42` | Created with deterministic `_id` |
| Duplicate create | Send create twice with same ID | Conflicts without overwriting |
| Index replace | Old doc has `tags`; new snapshot drops `tags` | Old field disappears per replace semantics |
| Partial update | Edit only `priceMinor` | Existing `title`/`categoryId` remain |
| Update missing | ID absent | `not_found` unless upsert is designed |
| Partial-doc upsert missing | Only price provided, no identity/title | Test rejects schema violation; no orphan product |
| Delete existing | Delete by `_id` | Document gone after visibility window |
| Delete missing | Repeat delete for same ID | API/domain handles `not_found` per contract |
| Write then search | Immediately post-ACK pre-refresh | Never promise immediate search visibility |
| Write `refresh=wait_for` | Low-rate test operation | Search sees change per refresh semantics |
| Wrong routing | Indexed with routing, get/delete omits it | Test catches `not_found`/duplicate hazard |
| Source rev 21 then 20 | Index enforces version guard | Rev 20 does not overwrite rev 21 |
| Delete rev 22 then update 21 | Late event arrives | Product is not resurrected |
| Two concurrent writers | Same `_id` and stale `seqNo`/`term` | One CAS succeeds; stale writer conflicts |
| Bulk mapping error | One malformed document | Bad item fails; healthy items succeed |
| Bulk overload | Item returns 429 | Retry only retryable item with backoff |
| Reindex v1→v2 | Concurrent updates during backfill | v2 holds latest revision after catch-up |
| Multi-tenant | Same `productId` across two tenants | `_id`/authorization prevent data mixing |
| Mismatched alias | Read alias v1, write alias v2 | Test flags target mismatch |

### 20.2. Skeleton JUnit 5 Integration Test

This assumes a fixture provisioning an Elasticsearch test instance/index with the target mapping. It checks **both GET and search visibility**:

```java
import static org.junit.jupiter.api.Assertions.*;
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.GetResponse;
import org.junit.jupiter.api.Test;

class SearchDocumentIntegrationTest {
    private final ElasticsearchClient client;
    private final String indexName;

    // Fixture/test framework provides client, index, and mapping.
    SearchDocumentIntegrationTest(
            ElasticsearchClient client, String indexName) {
        this.client = client;
        this.indexName = indexName;
    }

    @Test
    void replaceAndReadBackByStableId() throws Exception {
        String id = SearchIdentity.productId(
            "test-tenant", "p-42");
        ProductSearchDocument doc = new ProductSearchDocument(
            "test-tenant", "p-42", "Bàn phím cơ",
            "keyboards", 1199000L,
            "2026-11-29T10:00:00Z", 1L, false);

        client.index(i -> i.index(indexName).id(id).document(doc));
        GetResponse<ProductSearchDocument> stored = client.get(
            g -> g.index(indexName).id(id),
            ProductSearchDocument.class);

        assertTrue(stored.found());
        assertEquals("Bàn phím cơ", stored.source().title());
        assertEquals(1199000L, stored.source().priceMinor());
    }
}
```

This is a **lesson skeleton**, not a standalone runnable JUnit test: constructor parameters require JUnit extensions/fixtures. In real projects, provision clients and indexes via `@BeforeEach`/`@BeforeAll` or version-matched Testcontainers; teardown must drop only **test indexes**, never production data.

### 20.3. Testing Create/Replace/Update/Delete in Sequence

A scenario test should:

1. Create a Product with `op_type=create`; verify Created/GET.
2. Resend create; verify conflict and intact original source.
3. Replace with a new snapshot; verify fields omitted from the new snapshot are handled properly.
4. Partial-update price; verify other fields remain unchanged.
5. Hard-delete by ID; verify GET returns not found.
6. Test Search API after controlled refresh/`wait_for` rather than random sleeps masking eventual visibility.
7. Resend Delete; verify whether domain treats `not_found` as desired-state success or error per contract.
8. Replay an older event at a lower revision; verify zero resurrection.

Testing only `IndexResponse.result() == CREATED` proves nothing about analyzers, `long` types, aliases, or searchability.

### 20.4. Intentional Refresh Testing

Avoid flakiness:

- In tests, use `refresh=wait_for` on writes needing search visibility or call an explicit test-index refresh at a deterministic sync point.
- Never validate NRT using `Thread.sleep(100)`: 100 ms is not a guarantee.
- Test **real-time GET** and **Search API** independently since their visibility rules differ.
- Never assume all shards, replicas, and cluster nodes update at the exact same instant in distributed setups.

In production, never carry over the test habit of `refresh=true` on every write, as it spikes merge/refresh costs.

### 20.5. Testing Mappings and Analyzers via Search Results

For `"Bàn phím cơ không dây"`:

1. Index into a test index with the finalized analyzer.
2. Search for `bàn`, `phím`, phrases, or normalized variants as required.
3. Verify `tenantId` keyword filtering and `categoryId` exact matching.
4. Sort numerically on `priceMinor` rather than lexicographically.
5. Verify `title.raw` for exact sorting where mapped.
6. Test Vietnamese accented/unaccented cases per contract; if unaccented search is needed, configure a suitable analyzer/normalizer instead of assuming `standard` handles it.
7. Update `title` and re-run Search after refresh, not GET alone.

Relevance tests should check **result sets and score/order constraints within contract bounds** rather than hardcoding exact floating-point scores that shift across analyzer/engine releases.

### 20.6. Testing Concurrency and Network Failures

```text
T1  GET p-42 seqNo=11 primaryTerm=3.
T2  GET p-42 seqNo=11 primaryTerm=3.
T3  Writer A INDEX with if_seq_no=11/if_primary_term=3.
T4  Writer B INDEX with same tokens -> conflict.
```

Tests must prove the stale writer **cannot silently overwrite**. Next:

```text
T1  Java sends INDEX revision=22.
T2  Server may commit the write.
T3  Proxy drops connection before response.
T4  Consumer retries same _id and revision.
```

Verify **no duplicate identity** is created and revision 21 cannot overwrite backward. When retrying with an external revision conflicts, logic must recognize **"already applied"** and compare data rather than incrementing the revision just to force success.

### 20.7. Benchmarking Bulk with Realistic Key Distributions

Design at least three workloads:

| Workload | Description | Metrics to Watch |
|---|---|---|
| Uniform | 1M distinct-ID Products, fairly uniform size | Throughput, index size, segment merges |
| Skewed | One hot tenant/category, frequent updates to one doc | Routing, conflicts, hot shards |
| Mixed | 60% index, 25% update, 10% delete, 5% create | p99 latency, version conflicts, tombstones, bulk item errors |

Compare batch sizes and concurrency under byte budgets for each workload. Measure:

- Successful logical operations/s, not HTTP requests/s alone.
- Bulk item error rates split by mapping, 409, 429, and 503.
- Indexing pressure, CPU/heap/GC, disk, segments/merges.
- Search p95/p99 under concurrent write load.
- Source→search visibility lag, queue age, and DLQ counts.
- Correctness after retries/out-of-order events, not peak raw speed alone.

Never run chaos or max-rate bulk tests against production uncapped; use representative staging/test environments with bounded budgets.

### 20.8. Mocked Clients Are Insufficient

Mocking `ElasticsearchClient` verifies Java builds `IndexRequest`/`UpdateRequest`/`DeleteRequest`, yet misses:

- Mappings, analyzers, `keyword`/`text`, and date parsing.
- Routing and shard behavior.
- NRT refresh and visibility.
- Server-side 409 optimistic concurrency.
- Partial Bulk item failures.
- Alias cutover and reindex catch-up.

Include at least one integration test suite hitting a **real version-matched search engine** with schema fixtures and assertions directly on indexed documents.

## 21. OpenSearch Java Client and SolrJ: Picking the Right Tool

Earlier Java code focused on Elasticsearch 8.x for depth. With OpenSearch or Solr, core design principles—**stable IDs, source revisions, upsert policies, partial errors, retries, deletes, and schema migrations**—still hold, yet **SDK code must never be copied blindly without verifying compatibility**.

### 21.1. OpenSearch Java Client

OpenSearch provides its own Java namespace:

```java
import org.opensearch.client.opensearch.OpenSearchClient;
```

An **illustrative CRUD flow** for OpenSearch Java Client versions offering matching APIs:

```java
// opensearch is an OpenSearchClient configured with proper transport/auth.
String id = SearchIdentity.productId(
    product.tenantId(), product.productId());

// Index/upsert a complete snapshot by _id.
opensearch.index(i -> i
    .index("products-write")
    .id(id)
    .document(product));

// Partial update of selected fields.
opensearch.update(u -> u
        .index("products-write")
        .id(id)
        .doc(Map.of("priceMinor", 1199000L)),
    ProductSearchDocument.class);

// Hard delete by _id.
opensearch.delete(d -> d
    .index("products-write")
    .id(id));
```

Check overloads, generic parameters, exceptions, versioning, refresh, and transports against the **pinned OpenSearch server + `opensearch-java`** version. Never assume Elastic's `VersionType.External`, `BulkIngester`, or transport imports share identical names or behavior across OpenSearch releases.

**Mandatory checks:**

- Use OpenSearch endpoints, credentials, and TLS; never mix AWS-managed IAM signing with basic-auth samples.
- Inspect the SDK's `BulkResponse`/partial-error contract.
- Check optimistic concurrency APIs, external versions, and update script/version semantics.
- Verify index templates, dynamic mappings, analyzers, refresh, and alias behavior on the exact version.
- Test create conflicts, missing upserts, delete-not-found, and stale event replays.

### 21.2. Apache Solr and SolrJ

In Solr, the equivalent unit is a **collection**, with documents keyed by a schema-configured **uniqueKey** (often `id`), managed schemas, update handlers, and `commit`/`softCommit` semantics. High-level modern SolrJ sketch:

```java
import org.apache.solr.client.solrj.SolrClient;
import org.apache.solr.client.solrj.impl.Http2SolrClient;
import org.apache.solr.common.SolrInputDocument;

String solrUrl = config.getSolrBaseUrl();
try (SolrClient solr =
        new Http2SolrClient.Builder(solrUrl).build()) {

    SolrInputDocument doc = new SolrInputDocument();
    doc.addField("id", "t-7:p-42");
    doc.addField("tenantId", "t-7");
    doc.addField("productId", "p-42");
    doc.addField("title", "Bàn phím cơ");
    doc.addField("priceMinor", 1199000L);

    solr.add("products", doc);
    solr.deleteById("products", "t-7:p-42");
}
```

This illustrates SolrJ syntax conceptually; collection `products` and its schema/`uniqueKey` must already exist and match your SolrJ/server version. **Never call `add` then `delete` in a real workflow expecting to keep the document**: both lines merely show separate APIs. Invoke each operation for its actual use case in production.

Solr supports atomic updates on fields meeting schema rules. Conceptual "set priceMinor":

```java
SolrInputDocument change = new SolrInputDocument();
change.addField("id", "t-7:p-42");
change.addField("priceMinor", Map.of("set", 1199000L));
// solr.add("products", change) when schema and version support atomic updates.
```

**Do not assume SolrJ `atomic update` matches Elasticsearch Update API semantics**: verify `stored`/`docValues`, `_version_`, `updateLog`, `commit`/`softCommit`, and per-document error rules against your schema/version. Calling `solr.commit()` after every document is expensive and slows ingestion; configure commit/visibility per SLA rather than forcing hard commits per write.

### 21.3. Similarity and Difference Matrix

| Business Intent | Elasticsearch API Client | OpenSearch Java Client | SolrJ |
|---|---|---|---|
| Create/write full document | `Index`/`Create` | `Index`/`Create` per version | `add` by `uniqueKey`/schema |
| Replace same ID | `Index` | `Index` | `add`/full update per Solr semantics |
| Update select fields | `Update(doc/script)` | `Update` per client/version | Atomic update operations per Solr schema |
| Upsert if missing | `Index` or `Update` upsert | Matching `Index`/`Update` upsert | `add`/atomic update under schema rules |
| Delete by ID | `Delete` | `Delete` | `deleteById` |
| Batch ingestion | `Bulk` | `Bulk` | Add batches/update handlers |
| Post-write visibility | Refresh/NRT | Refresh/NRT per engine | `softCommit`/`commit` per Solr semantics |
| CAS/version | `seq_no/primary_term`, external versioning | Check version-specific APIs | Solr `_version_`/optimistic concurrency |
| Schema/analyzers | Mappings/settings | Mappings/settings | Schema fields/analyzers |
| Migration plan | New index + alias cutover | New index + alias cutover | New collection + alias/collection cutover |

**Never treat this table as a 100% compatibility guarantee.** For any real codebase, pin server and client versions, read that stack's docs, and run integration tests; matching method names do not guarantee identical business behavior.

### 21.4. When Does Spring Data Fit?

Spring Data Elasticsearch or sibling integrations offer convenient repositories, mapping annotations, and templates for straightforward document CRUD. Yet when you require:

- Per-item bulk retries.
- External versioning/`seqNo`/`primaryTerm`.
- Custom routing, aliases, and rolling index cutovers.
- Specialized scripts or partial updates.
- Tuning refresh, ingest pipelines, and index lifecycles.

developers should understand and drop down to the lower-level client APIs where needed. **`Repository.save()` never replaces deciding create-vs-replace, version guards, and NRT visibility.**

### 21.5. Selection Rule

Pick based on your **actual running server**, not whichever tutorial appeared first:

```text
Elasticsearch cluster -> compatible Elasticsearch Java API Client.
OpenSearch cluster    -> compatible OpenSearch Java Client.
Solr collection       -> compatible SolrJ.
```

Across all three, enforce **immutable business identity, explicit schemas, write ordering/revisions, bounded retries, per-operation error visibility, and an authoritative source**.

## 22. Common Pitfalls

| Wrong Assumption / Practice | Consequence | Fix |
|---|---|---|
| "Omitting ID on POST is fine for projections" | Retries create duplicate documents | Deterministic `_id` from tenant + business ID |
| "Index API only updates fields present in JSON" | Full replacement drops omitted fields | Separate full `Index` replace from partial `Update` |
| "Partial update removes omitted fields" | Legacy fields linger | Full snapshot replace or explicit script remove |
| "`doc_as_upsert` with one field is always safe" | Creates docs missing identity/title/tenant | Full-snapshot upsert or defer/fetch source |
| "If the client timed out, the write definitely failed" | Retries duplicate docs or double-increment counters | Handle unknown outcomes via idempotency/reconciliation |
| "409 always means the server is broken" | Wasteful retries masking version conflicts | Distinguish create, CAS, and external-revision conflicts |
| "Having `revision` in `_source` stops stale writes" | Blind `Index` still overwrites | CAS, external versions, or per-key ordering |
| "Once deleted, old events cannot recreate the doc" | Deleted Product resurrects | Source tombstones/version guards and late-event tests |
| "Delete API ACK means Search hides it immediately" | NRT refresh lag | Separate ACK, GET, and search visibility |
| "Enable `refresh=true` on all Bulk writes" | Segment/merge pressure, degraded throughput | Match refresh policy to SLA |
| "Bulk HTTP OK means every item succeeded" | Silent partial failures | Inspect `response.errors()` and every item |
| "Bulk is an atomic cross-shard transaction" | Partial writes without rollback | Durable retries and per-item outcome tracking |
| "429, 400, and 409 are all retryable" | Retry storms and unfixable DLQ loops | Classify transient, conflict, and permanent errors |
| "Just fire more futures to ingest faster" | Queue overload, OOM, shard rejections | Bounded concurrency + byte budgets |
| "Same `_id` works fine with inconsistent routing" | Duplicate docs across shards, missed deletes | Keep routing consistent across all paths |
| "Alias swap implies both indexes hold identical data" | Readers see stale or missing documents | Backfill + catch-up + reconciliation |
| "Dynamic mapping removes the need for schemas" | Field explosion and type conflicts | Explicit mappings and schema migrations |
| "`title` as `keyword` searches just like `text`" | Poor full-text matching/ranking | Proper analyzers and `text`/`keyword` mappings |
| "Using Elastic SDK on OpenSearch just needs a URL change" | API/transport/version mismatches | Use the product-specific client |
| "Solr commit per doc is faster and safer" | High overhead and segment churn | Configure `commit`/`softCommit` per SLA |
| "The search index is the source of truth for updates" | Business invariants break under eventual consistency | Source of truth + outbox/CDC |
| "Tenant filter in the UI suffices for isolation" | Cross-tenant data leaks | Backend authorization + index/role permissions |
| "Hard delete in search erases backups and caches" | Data persists in other stores | System-wide privacy erasure workflow |
| "Mocked Java client tests prove indexing works" | Misses mapping/refresh/routing bugs | Integration tests against real engine |

## 23. Hands-On Exercises

### Exercise 1 — Choosing the Right Client and Building a Search Projection

An enterprise runs:

```text
MongoDB: Authoritative Product store.
Elasticsearch: Product search by text/category/price.
Redis: Product summary cache.
Kafka/outbox: Product change stream.
```

Requirements:

1. Select Elasticsearch Java API Client matching the server; explain why OpenSearch Java Client or SolrJ must not be substituted casually.
2. Define `ProductSearchDocument` with `tenantId`, `productId`, `title`, `categoryId`, `priceMinor`, `updatedAt`, `revision`, and `deleted`.
3. Choose field types: `keyword`, `text`, `long`, `date`, `boolean`.
4. Implement deterministic `_id` derivation from `(tenantId, productId)`.
5. Enforce invariants: positive revision, non-negative price, valid tenant, no secrets indexed.
6. Analyze secure HTTPS/TLS/credential configuration.

**Expected output:** projection record, mapping JSON, client lifecycle factory, and tests proving retries for the same business ID always yield the same document ID.

### Exercise 2 — Duplicate Create vs. Index Replace

Initially no product `p-42` exists. Execute:

```text
1. CREATE(_id=p-42, title="A", price=100)
2. CREATE(_id=p-42, title="B", price=200)
3. INDEX (_id=p-42, title="C", price=300)
```

Tasks:

1. Predict which operations succeed vs. conflict.
2. Prove `op_type=create` does not overwrite.
3. If full replacement omits `categoryId`, what happens to the previous value?
4. If `p-42` exists across multiple tenants, is an ID using only `productId` safe?
5. Write an integration test verifying final contents and alias target.
6. Simulate a timeout after CREATE followed by a retry with the same ID; what must be compared upon receiving 409?

### Exercise 3 — Partial Update and Field Removal

Initial document:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "title": "Bàn phím",
  "priceMinor": 1299000,
  "legacyCategory": "old",
  "tags": ["wireless", "keyboard"]
}
```

Tasks:

1. Write a Java Update API call changing only `priceMinor` while keeping `title`.
2. Demonstrate that **omitting** `legacyCategory` in the partial doc does not remove it.
3. Propose full replacement or a script removing `legacyCategory`.
4. Replace `tags` with a different array; contrast with "append one tag."
5. Explain why `_source` must be enabled/available for the Update API.
6. Define mapping rules if the index uses `dynamic: strict`.

### Exercise 4 — Optimistic Concurrency

Two Java workers read the same document:

```text
GET p-42 -> seqNo=11, primaryTerm=3
Worker A: price=100
Worker B: price=200
```

1. Construct an `IndexRequest` with `if_seq_no` and `if_primary_term`.
2. Run two concurrent writers.
3. Prove one writer cannot silently overwrite using stale tokens.
4. On 409, distinguish a create conflict from a CAS conflict.
5. State why GET and INDEX must hit the **same concrete index and routing**.
6. If an alias switches between GET and INDEX, why do tokens become invalid?

### Exercise 5 — Out-of-Order Revisions and Deletion

Outbox:

```text
r20: ProductUpdated price=1299000
r21: ProductUpdated price=1199000
r22: ProductDeleted
```

Delivery:

```text
r22 -> r20 -> r21
```

Tasks:

1. Show how blind `Index` calls resurrect the document.
2. Pick external versioning, per-key serialized replay, or source snapshot fetch with tombstones.
3. Explain why storing `revision` in `_source` alone **is not enough**.
4. Test duplicate r21 and r20 arriving after r22.
5. Explain the limits of search-engine deletion tombstone/version GC.
6. Write a MongoDB reconciliation workflow for uncertain update states.

### Exercise 6 — Bulk 2,000 Documents

Suppose 2,000 Product snapshots need indexing:

1. Split into batches bounded by **operation count and total bytes**.
2. Build `BulkRequest` with deterministic IDs.
3. Check `response.errors()` and iterate every `BulkResponseItem`.
4. Route 429 failures to a jittered retry queue.
5. Route 400 mapping failures to DLQ; reconcile 409 stale revisions against the source.
6. Handle unknown outcomes when a network reset drops the entire response.
7. Never checkpoint the source merely because `client.bulk()` threw no exception.
8. Measure logical documents/s, p95/p99, merge pressure, and search lag.

**Criterion:** after failures and retries, no duplicate document identities appear and final versions never regress.

### Exercise 7 — Refresh and Searching Right After Write

An admin edits a Product name:

1. Call Index/Update and receive ACK.
2. Immediately execute GET by ID and Search by title.
3. Explain why the two may return different results.
4. Experiment with `refresh=wait_for` in a test environment.
5. Compare latency and indexing throughput across default, `wait_for`, and forced refresh.
6. Design a "syncing search" UX instead of forcing refreshes on every write.

### Exercise 8 — Alias Migration v1 → v2

Index v1 mapped `priceMinor` as `keyword`; v2 needs `long`.

1. Create v2 with the right mapping; configure read/write aliases.
2. Backfill from MongoDB by Product IDs.
3. During backfill, `p-42` changes price and `p-51` is deleted; ensure changes catch up.
4. Test out-of-order replay of r20/r21.
5. Verify counts, sample revisions, deletes, facets, and range sorting.
6. Cut over aliases per runbook without losing in-flight writes.
7. Design rollback if v2 reveals an analyzer bug.
8. Explain why matching document counts alone are insufficient.

### Exercise 9 — Tenant Security and Custom Routing

Two tenants both have productId `p-42`:

1. Design a collision-free `_id`.
2. If choosing `routing=tenantId`, ensure GET/UPDATE/DELETE always pass identical routing.
3. Intentionally omit routing on Delete in a test and observe what happens.
4. If tenant A generates 90% of traffic, explain shard hotspot risks.
5. Block HTTP requests from picking arbitrary index aliases or tenants.
6. Test that queries never return tenant B's documents.
7. If a Product becomes PRIVATE, show how source authorization checks run before returning results.

### Exercise 10 — Comparing Elasticsearch, OpenSearch, and Solr

A team must implement the same workflow:

```text
Create document with fixed ID.
Update priceMinor while keeping title.
Delete document.
Bulk 10,000 documents.
Read-after-write under an appropriate visibility SLA.
```

1. Select Elasticsearch Java API Client, OpenSearch Java Client, or SolrJ **based on the server**.
2. Build a table mapping corresponding API methods and syntax.
3. Identify optimistic concurrency support for your pinned version.
4. Compare refresh vs. Solr `commit`/`softCommit`.
5. Write integration tests for two failures: duplicate create and partial batch failure.
6. Propose metadata/version fields keeping consumers resilient across engine switches.

### Exercise 11 — The Search Store Is Only a Read Projection

A system comprises:

```text
MongoDB  : Primary Product store.
Redis    : Product summary cache.
Cassandra: Audit trail.
Neo4j    : Product-category relations.
Search   : Text search/filters.
```

Tasks:

1. Identify the authoritative owner for Price, Title, Deletion, and Visibility.
2. Diagram outbox/CDC and all consumers.
3. Explain why `@Transactional` on one Java resource does not commit all five stores.
4. Design deterministic business IDs and a shared revision scheme.
5. If Search lags by 30 seconds, where does checkout fetch prices?
6. If Redis holds a stale price, how does revision-based invalidation work?
7. If the Neo4j projection fails, from where does the system rebuild the graph?
8. Under a privacy erasure request, list every store and backup requiring cleanup.

### Self-Check Questions

1. How does a search document differ from the transactional product source?
2. What risk arises from generating a random `_id` on each retry?
3. How do `Index` and `Create` differ when the document ID already exists?
4. How do `Index replace` and `Partial update` treat omitted fields?
5. Why can `doc_as_upsert` with only `priceMinor` create a broken document?
6. Why must mappings be declared explicitly for `tenantId`, `title`, `priceMinor`, and `updatedAt`?
7. How do `text` and `keyword` differ in indexing and search goals?
8. How can dynamic mapping cause field explosion or type conflicts?
9. Does an `IndexResponse` ACK mean Search API queries see it immediately?
10. Do refresh, translog/flush, and snapshot backups serve the same job?
11. When is `refresh=wait_for` preferable to `refresh=true`?
12. How do `_seq_no` and `_primary_term` prevent concurrency races?
13. How does a business revision differ from a shard sequence number?
14. Why does storing a revision in the source without a write guard still permit lost updates?
15. What does external versioning require from source version numbers?
16. Under what conditions can a delete at revision 22 be resurrected by an event at revision 21?
17. Can `BulkResponse.errors` be `true` when the HTTP request succeeded?
18. How do 400, 409, 429, and timeout failures differ in retry strategy?
19. If a Bulk request loses its response, may you assume zero items were written?
20. What can inconsistent routing between index and delete cause?
21. Does an alias switch guarantee source events have caught up?
22. How does an append-only data stream differ from a mutable Product index?
23. Why aren't SolrJ or OpenSearch Java Client drop-in replacements for Elasticsearch Client?
24. When should you build a v2 index rather than altering dynamic mappings on v1?
25. Why does search indexing require separate projection DTOs and tenant authorization?
26. Why does a search miss for a Product not prove it is absent from MongoDB?
27. What must be verified beyond mocked Java clients?
28. Why is a 500-operation Bulk call not a 500-document atomic transaction?

## 24. Implementation Checklist and Conclusion

### 24.1. End-to-End Design Flow from Source to Search

```mermaid
flowchart TD
    A[Identify source of truth and access patterns] --> B[Define business IDs + tenant]
    B --> C[Design projection DTO + mapping/analyzer]
    C --> D[Choose server/version-matched Java client]
    D --> E[Select create / replace / update / delete semantics]
    E --> F[Version guards, routing, aliases]
    F --> G[Outbox/CDC or controlled write pipeline]
    G --> H[Bulk bounded queue + per-item outcomes]
    H --> I[Retry/DLQ + reconciliation]
    I --> J[Integration tests + refresh visibility]
    J --> K[Monitoring, reindex/alias migration]
```

### 24.2. Final Operation Selection Table

| Business Intent | API to Consider | Mandatory Checks |
|---|---|---|
| Create new document only | `Create` or `Index` with `create` op type | Stable ID, duplicate/409, auth |
| Write new-version full snapshot | `Index`/replace | Complete source, external revision/CAS, alias/routing |
| Change a simple attribute | `Update` with partial doc | Missing doc, concurrency, field merge semantics |
| Remove an obsolete field | Snapshot replace or `remove` script | Mapping, data safety, script guard |
| Update if present, create if missing | Full-snapshot `Index` or safe `Update` upsert | Never create incomplete placeholders |
| Delete a document | Delete by ID | Tenant authorization, routing, delete revision, refresh |
| Soft-delete / hide results | Update deleted flag/tombstone with revision | Search filters, retention, privacy |
| Ingest many documents | `Bulk` | Byte budget, per-item outcomes, backpressure |
| Change mapping/analyzer | New index + backfill + alias cutover | Catch-up, query regression, rollback |
| Sync from MongoDB/Cassandra | Outbox/CDC + projector | Revisions, idempotency, rebuild, lag SLA |

### 24.3. Production Readiness Checklist

1. **Right client:** Elasticsearch, OpenSearch, or Solr server? Are SDK/transport/versions pinned and tested?
2. **Right identity:** are business IDs deterministic, tenant-scoped, and canonically encoded?
3. **Right schema:** are mappings, analyzers, field types, size caps, and index aliases provisioned?
4. **Right semantics:** were create, replace, partial update, upsert, and delete chosen for actual payload shapes?
5. **Right versioning:** do all write paths enforce revision/ordering guards without accidental blind writers?
6. **Right routing:** do index, update, get, and delete pass identical routing when custom routing is configured?
7. **Right visibility:** do API/UX separate write ACK from refresh visibility without forcing refreshes on every Bulk?
8. **Right errors:** are 400/401/403/404/409/429/5xx/timeouts and Bulk item failures handled distinctly?
9. **Right retries:** do retries preserve ID/payload/revision with bounded attempts, jitter/backpressure, DLQs, and reconciliation?
10. **Right source:** is there an authoritative source with outbox/CDC or recoverable sync?
11. **Right migration:** is there a runbook covering new index, backfill, catch-up, alias swap, tests, and rollback?
12. **Right security:** no leaked secrets/PII, no client-controlled aliases, full tenant filtering and authorization?
13. **Right tests:** real version-matched engine tests covering mapping, refresh, ordering, deletes, Bulk, and outages?
14. **Right metrics:** are index lag, bulk item error rates, version conflicts, queue age, disk/segments, and p99 monitored?
15. **Right boundaries:** search is never used to decide checkout prices, strict permissions, or transactional truths when it is only an eventual projection.

### 24.4. Summary of Core Principles

**Writing correctly means far more than calling a Java method that doesn't throw.** Well-operated search stores distinguish:

- **Create:** writes only when the ID is absent; conflicts require business-identity inspection.
- **Replace/Index:** overwrites the entire `_source`; requires full snapshots and stale-overwrite protection.
- **Partial Update:** preserves omitted fields; suited to small mutations yet demands care for missing docs, arrays/nested objects, and concurrency.
- **Upsert:** works well for full snapshots; dangerous when creating placeholders from partial events.
- **Delete:** neither disappears instantaneously from every Search API nor automatically blocks late-event resurrection or fulfills privacy erasure workflows.
- **Bulk:** slashes per-request overhead yet exhibits **partial success**; Java must classify each item, retry boundedly, and checkpoint accurately.
- **Search visibility:** write ACK, refresh, source transaction, outbox delivery, and query results are distinct milestones.
- **Java clients:** Elasticsearch Java API Client, OpenSearch Java Client, and SolrJ are not interchangeable substitutes.

**Conclusion:** In Java architectures combining MongoDB, Redis, Cassandra, Neo4j, and a search store, let authoritative datastores guard business invariants while the search store serves full-text queries and access-pattern read projections. Combine **deterministic business IDs, explicit mappings, version guards, outbox/CDC, idempotent retries, per-item Bulk handling, and verified reindexing**. That ensures writes, replacements, updates, and deletions remain **correct under concurrent edits, refresh lag, out-of-order events, and cluster failures**.
