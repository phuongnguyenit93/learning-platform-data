# Document Size Design and Avoiding Unbounded Growth Structures in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Couchbase's maximum document size limit** from the **document size budget** you should enforce at the application layer.
2. Recognize unbounded growth structures such as transaction histories, `reviews`, `events`, `notifications`, follower lists, and `Map`s with dynamic keys.
3. Choose between **bounded embedding**, **referencing by document key**, **splitting collections**, and **bucketed/chunked documents** based on access patterns.
4. Design Spring Data Couchbase entities, repositories, `CouchbaseTemplate`, and SQL++ to read core data fast and paginate growing data.
5. Understand the limits of **sub-document operations**, array indexes, CAS, TTL, transactions, and reactive APIs regarding document size and write contention.
6. Establish monitoring metrics, migration workflows, and load tests to avoid discovering "document too large" errors in production.

This lesson belongs to the **Document Modeling** chapter of the **SPRING_DATA_COUCHBASE** module. Spring Data Couchbase maps Java objects to JSON in buckets/scopes/collections and enables access via repositories, `CouchbaseTemplate`, Key-Value (KV), and SQL++. Embedding objects, lists, sets, and maps is convenient, but that convenience does not mean all related data should be stuffed forever into **a single document**.

## 1. Document Size: A Technical Ceiling Is Not a Design Target

According to current Couchbase Server documentation, **the value of a single item (JSON or binary document) has a maximum size of 20 MiB**, equivalent to **20,971,520 bytes**. This limit applies to the document value and does not mean applications should routinely write documents near 20 MiB. Even with SDK/Server compression enabled, limits must still be respected per rules for uncompressed/compressed payloads; **compression is not a way to bypass document limits**.

Sources: [Couchbase Server — Items, Keys and Values](https://docs.couchbase.com/server/current/learn/data/data.html), [Java SDK — Compression](https://docs.couchbase.com/java-sdk/current/concept-docs/compression.html).

For real applications, the **internal budget** should be much smaller and verified by measurement. For example, a catalog API might target p95 documents under 64 KiB, alert above 256 KiB, and trigger a design review above 1 MiB. **These are illustrative team-chosen SLOs, not Couchbase defaults or strict recommendations.** Payloads carrying image data/base64 or specialized payloads may require different budgets.

### 1.1. Why Can a Document Still Be Too Large Below 20 MiB?

| Impact | Small, Stable Document | Large, Continuously Growing Document |
| --- | --- | --- |
| **KV get** | Transfers fewer bytes and fewer objects to decode | Reads the entire document even if the screen needs only a few fields |
| **KV replace/save** | Serializes and transfers moderate payloads | Rewrites a large body when changing a single attribute |
| **Java mapping** | Allocates a controlled number of objects | Consumes heavy heap, CPU, and GC building huge lists/maps |
| **Network** | Lower bandwidth and latency | Sensitive to bandwidth, compression, timeouts, and frame sizes |
| **Replica/persistence** | Moderate replication/disk overhead | Large mutations strain replication and storage |
| **Indexes** | Few fields/array entries to maintain | Array indexes can generate huge index entry fan-out |
| **CAS** | Low root contention when writer count is low | Writers editing different sections still collide on the same root |
| **Client/UI** | Simple pagination when data is small | Loads thousands of elements just to display 20 items |

**Do not confuse JSON byte size with element count.** An array of 100 objects can dwarf an array of 10,000 integers; the same Java character count does not equal the same UTF-8 byte count. Vietnamese diacritics, long strings, and repeated field names all add to serialized size.

### 1.2. Document Keys, JSON Bodies, and Indexes Are Different Costs

- **Document key:** identifies a document within a collection; not a mandatory JSON field.
- **JSON body:** the value subject to the 20 MiB limit.
- **CAS/expiry:** document metadata; does not establish separate limits per nested object.
- **Index entries:** auxiliary structures managed by the Index Service, not "deducted" from the 20 MiB body; however, they increase total storage and mutation cost.

JSON file sizes from export tools do not always match the actual payload sent by Spring Data converters; measure on the serialized JSON representation or inspect via an appropriate SDK.

## 2. Why Is an Unbounded Growth Structure a Design Bug?

A list has **unbounded growth** when element count lacks a reliable business or retention ceiling. Even with only a few items today, the system cannot bound its maximum size a year from now.

Example `Product`:

~~~json
{
  "display_name": "Coffee Beans 250 g",
  "price_vnd": 150000,
  "reviews": [
    {"reviewerId":"u100","rating":5,"comment":"Great product"},
    {"reviewerId":"u101","rating":4,"comment":"Fast delivery"}
  ]
}
~~~

Each time a new review arrives, code calls `product.getReviews().add(...)` and `repository.save(product)`. This starts out simple, yet reviews are **multi-user generated data** that grow over time and typically need pagination, moderation, and individual deletion.

The problem goes beyond document bloat: every writer updating the same `Product` contends on **one document key/CAS**, and reading current pricing must drag along unnecessary reviews.

~~~mermaid
flowchart TB
    P["Product"] --> R["reviews[] keeps growing"]
    R --> S["Document body grows"]
    S --> N["Reads/writes transfer more bytes"]
    S --> H["Mapping / heap / GC increases"]
    S --> I["Large array index entries"]
    R --> C["Many writers share one CAS"]
    N --> L["Latency increases"]
    H --> L
    I --> L
    C --> L
~~~

### 2.1. Estimate Growth with Numbers, Not Intuition

A rough model:

`documentBytes ≈ baseBytes + count × averageEntryBytes + JSONOverheadBytes`

Suppose:

- Root `Product` averages 2,000 bytes.
- Each serialized review averages **500 bytes**, including field names, strings, and delimiters.
- After 10,000 reviews, reviews alone take roughly 5,000,000 bytes (~4.77 MiB), before counting other metadata, unusually long reviews, and indexes.

This is an **illustrative estimate**. Real sizes distribute unevenly; measure **p50, p95, p99, and max** per document type. Even well below 20 MiB, a multi-MiB document is already unfit for an API that only needs name and price.

### 2.2. Structures That Grow Silently

| Embedded Structure | Why Does It Grow? | Design Direction to Evaluate |
| --- | --- | --- |
| `Product.reviews[]` | Every customer review | Separate `Review` documents, indexed by `product_id` |
| `Customer.orders[]` | Orders accumulate over lifetime | Separate `Order` documents, `customer_id` field, paginated queries |
| `User.notifications[]` | System pushes notifications continuously | Separate `Notification` documents or time-bucketed partitions |
| `Device.telemetry[]` | Measurements arrive every second | Separate event/time-series docs, partitioning, and retention |
| `Account.transactions[]` | Transactions accrue endlessly | Separate transaction/ledger docs, never embedded in account |
| `Product.stockMovements[]` | Continuous stock ins/outs | Separate movements; current stock is a small controlled state |
| `Order.events[]` | Multiple workflow/events emitted | Embed only if workflow steps are **genuinely bounded** |
| `Map<String,Object> properties` | Any actor adds new keys | Enforce allowlist, cap key count, normalize, or split docs |
| `Cart.lines[]` | Users add items | Can embed, **provided line count and payload are capped** |

A small array in test data proves nothing about long-term size. The right criterion is **domain growth behavior**, not sample dataset size.

## 3. Deciding Embed vs. Split Documents by Workload

Embedding remains a good choice when the child data:

1. Is **read with the root** in most requests.
2. Shares a **lifecycle bound to the root**, needing no separate edit/delete permissions.
3. Has a reliable **cardinality bound** and byte bound.
4. Has invariants that must update atomically with the root under one mutation/CAS.

Conversely, split documents when data can grow long-term, requires pagination, has a distinct TTL, faces many independent writers, or is accessed separately.

| Criterion | Bounded Embedding | Reference / Separate Document |
| --- | --- | --- |
| Reading root details | One KV get suffices | May require extra KV gets or SQL++ |
| Paginating children | Usually unnecessary; small array | Natural and far more efficient |
| Independent child edits | Contends on root CAS | Independent documents reduce contention |
| Max size | Depends on nested array | Root stays small; each child sized separately |
| Per-child TTL | No per-element TTL in JSON body | Each document can carry its own expiry |
| Indexing children | May need array indexes | Simple field/index on child documents |
| Read count | Fewer when all children are always needed | More if loading many children |
| Consistency | Single atomic root mutation | Requires cross-document consistency handling |

**The question is never "pure embed vs. pure reference."** A `Product` often pairs cleanly with **embedded summary info** + **a few highlighted review keys** + **independent `Review` documents**.

## 4. Recommended Model: Small Product, Independent Reviews, and Read Summary

### 4.1. Separating the Data Model

Design three layers of information:

- **Product root** in `shop.catalog.products`: name, price, active flag, a few image URLs, at most 5 highlighted review keys, and small aggregate summary data.
- **Review** in `shop.engagement.reviews`: each review has its own key, `product_id`, author, rating, body, timestamp, and moderation status.
- **ReviewSummary** embedded in `Product`: `count`, `average_rating`, or suitable aggregates, with an explicit refresh policy when Reviews change.

~~~mermaid
flowchart LR
    A["Product document<br/>small, KV read"] --> B["review_summary"]
    A --> C["highlight_review_ids<br/>max 5"]
    C -.->|"reference"| D["Review documents"]
    E["Reviews by product_id<br/>SQL++ + index"] --> D
~~~

Illustrative `Product` JSON:

~~~json
{
  "display_name": "Coffee Beans 250 g",
  "price_vnd": 150000,
  "active": true,
  "highlight_review_ids": [
    "review::a001",
    "review::a120"
  ],
  "review_summary": {
    "count": 12580,
    "average_rating": 4.7
  }
}
~~~

Review `review::a120`:

~~~json
{
  "product_id": "product::coffee250",
  "reviewer_id": "customer::u100",
  "rating": 5,
  "body": "Carefully packed, rich aroma",
  "status": "PUBLISHED",
  "created_at": "2026-11-25T08:00:00Z"
}
~~~

`review_summary.count` is the **aggregated Review count**, not the length of a JSON array. As Reviews accumulate, **Product does not bloat with review volume**.

### 4.2. Relationship to Consistency

If a `Review` is saved first and the `Product` summary updates afterward:

- There is a window where `count` does not yet reflect the new `Review`.
- A failed summary update can leave the count skewed.
- Two writers updating the summary concurrently can collide on CAS or overwrite counts.

Therefore, define the **source of truth** (`Review` documents), acceptable summary lag, retry/idempotency rules, and a **summary rebuild job** for drift recovery. Use multi-document transactions only when business invariants truly require atomic synchronization.

Never keep thousands of Review keys in `highlight_review_ids`; when all IDs are needed, the `Review` collection plus indexes is already the proper access tool.

## 5. Spring Data Couchbase Entities: Bounding at the Aggregate Root

Java 17+ examples; package and collection names are illustrative.

### 5.1. Product.java

~~~java
package com.example.shop.catalog;

import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("catalog")
@Collection("products")
public class Product {

    private static final int MAX_HIGHLIGHTED_REVIEWS = 5;

    @Id
    private String id;

    @Version
    private Long version;

    @Field("display_name")
    private String displayName;

    @Field("price_vnd")
    private long priceVnd;

    @Field("highlight_review_ids")
    private List<String> highlightReviewIds = new ArrayList<>();

    protected Product() {}

    public Product(String id, String displayName, long priceVnd) {
        if (id == null || id.isBlank()
                || displayName == null || displayName.isBlank()
                || priceVnd < 0) {
            throw new IllegalArgumentException("Invalid Product");
        }
        this.id = id;
        this.displayName = displayName;
        this.priceVnd = priceVnd;
    }

    public void highlightReview(String reviewId) {
        if (reviewId == null || reviewId.isBlank()) {
            throw new IllegalArgumentException("Invalid Review ID");
        }
        if (highlightReviewIds.contains(reviewId)) {
            return; // idempotent if ID already exists.
        }
        if (highlightReviewIds.size() >= MAX_HIGHLIGHTED_REVIEWS) {
            throw new IllegalStateException("Highlighted review limit reached");
        }
        highlightReviewIds.add(reviewId);
    }

    public String getId() { return id; }
    public String getDisplayName() { return displayName; }
    public long getPriceVnd() { return priceVnd; }
    public List<String> getHighlightReviewIds() {
        return List.copyOf(highlightReviewIds);
    }
}
~~~

This structure **has no `List<Review> reviews`**. It intentionally holds at most 5 keys, keeping the embedded field bounded in cardinality. Domain-method checks protect the **application write path**; data written by other SDKs/SQL++ still requires validation on reads or via separate validation jobs.

`@Version` uses the root's CAS to prevent overwrites when two requests edit highlighted reviews concurrently. A `save(product)` call mutates only the `Product` document and forms no transaction with the referenced `Review` documents.

### 5.2. ProductReview.java

~~~java
package com.example.shop.engagement;

import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("engagement")
@Collection("reviews")
public class ProductReview {

    @Id
    private String id;

    @Field("product_id")
    private String productId;

    @Field("reviewer_id")
    private String reviewerId;

    @Field
    private int rating;

    @Field
    private String body;

    @Field("created_at")
    private Instant createdAt;

    protected ProductReview() {}

    public ProductReview(
            String id, String productId, String reviewerId,
            int rating, String body, Instant createdAt) {
        if (id == null || id.isBlank() ||
                productId == null || productId.isBlank() ||
                reviewerId == null || reviewerId.isBlank() ||
                rating < 1 || rating > 5 ||
                body == null || body.length() > 2000 ||
                createdAt == null) {
            throw new IllegalArgumentException("Invalid review");
        }
        this.id = id;
        this.productId = productId;
        this.reviewerId = reviewerId;
        this.rating = rating;
        this.body = body;
        this.createdAt = createdAt;
    }

    public String getId() { return id; }
    public String getProductId() { return productId; }
    public Instant getCreatedAt() { return createdAt; }
    public int getRating() { return rating; }
    public String getBody() { return body; }
}
~~~

The 2,000-character limit is an **illustrative rule**, not a Couchbase limit. To enforce **byte-level** limits, measure UTF-8 bytes after serialization or apply a dedicated byte budget, since `String.length()` counts UTF-16 code units rather than JSON bytes.

### 5.3. Repositories and Service

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {
}

public interface ProductReviewRepository
        extends CouchbaseRepository<ProductReview, String> {
}
~~~

Example creating a `Review` with a service-generated key:

~~~java
import java.time.Instant;
import java.util.UUID;

public ProductReview createReview(
        String productId, String reviewerId, int rating, String body) {
    ProductReview review = new ProductReview(
        "review::" + UUID.randomUUID(),
        productId,
        reviewerId,
        rating,
        body,
        Instant.now()
    );
    return reviewRepository.save(review);
}
~~~

**Note:** `save` in the example only shows persisting an entity; for events/reviews, enforce duplicate-creation prevention, author authorization, anti-spam, and idempotency. If an HTTP request retries, generating a fresh `UUID` each time creates duplicate reviews. Design keys around uniqueness rules or an idempotency token.

If you must confirm `Product` exists, read `Product` by ID before creating the `Review`; however, checking and writing are two separate steps and do not act as a foreign key. If business rules demand strong cross-document consistency, choose an appropriate transaction or workflow.

## 6. Querying Reviews by Product Instead of Embedding in Product

Given `productId`, the Product detail page can:

1. Read `Product` via `findById(productId)`: normally **KV**, requiring no secondary index.
2. Fetch one page of `Review`s from `shop.engagement.reviews`, filtered by `product_id`.
3. Fetch highlighted `Review`s by known IDs if the UI needs them.
4. Render both streams independently without dragging the full review list inside Product JSON.

SQL++:

~~~sql
SELECT META(r).id AS reviewKey,
       r.rating,
       r.body,
       r.created_at AS createdAt
FROM `shop`.`engagement`.`reviews` AS r
WHERE r.product_id = $productId
ORDER BY r.created_at DESC, META(r).id DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_reviews_product_time
ON `shop`.`engagement`.`reviews`(
    product_id,
    created_at DESC,
    META().id DESC
);
~~~

`META(r).id` acts as a **tie-breaker** when multiple reviews share a timestamp; this keeps pagination order deterministic. Do not assume this index is optimal in every environment: inspect `EXPLAIN`, verify planner choices, workload, permissions, index size, and overhead. If queries also filter `status="PUBLISHED"`, factor that predicate into index design.

### 6.1. Pagination: `OFFSET` Gets Expensive on Deep Pages

~~~sql
SELECT META(r).id AS reviewKey, r.created_at
FROM `shop`.`engagement`.`reviews` AS r
WHERE r.product_id = $productId
ORDER BY r.created_at DESC, META(r).id DESC
LIMIT 20 OFFSET 10000;
~~~

Deep `OFFSET` pagination can force scanning and discarding 10,000 rows before returning 20. At scale, prefer **keyset/cursor pagination** using stable sort keys:

~~~sql
SELECT META(r).id AS reviewKey,
       r.rating, r.body, r.created_at AS createdAt
FROM `shop`.`engagement`.`reviews` AS r
WHERE r.product_id = $productId
  AND (
        r.created_at < $cursorCreatedAt
        OR (
            r.created_at = $cursorCreatedAt
            AND META(r).id < $cursorId
        )
      )
ORDER BY r.created_at DESC, META(r).id DESC
LIMIT 20;
~~~

For the **first page**, omit the cursor predicate. For subsequent pages, pass the timestamp and key of the last returned item. This avoids deep `OFFSET` overhead, though concurrent additions/deletions across pages still require a clear pagination contract. Pagination does not replace authorization checks or server-enforced `LIMIT` caps.

### 6.2. SQL++ and Consistency

SQL++ typically relies on indexes for filtering/sorting. Right after creating a new `Review`, a query on `product_id` may not reflect it immediately if the index has not caught up and default scan consistency is used. If read-your-own-writes is required, fetch the newly created document key directly or configure appropriate query scan consistency, and measure the latency impact.

**Never cram all Reviews back into Product merely to mask query lag.** Instead, align UX, consistency settings, and index update targets.

## 7. Some Data Should Still Be Embedded, Provided Bounds Are Enforced

Embedding is not an anti-pattern. Examples:

- `Order.lines` when business rules cap at 50 lines and all lines finalize with the `Order`.
- `Product.imageUrls` with at most 8 URLs, never embedding binary/base64 images in JSON.
- `Catalog.tags` with at most 20 normalized tags.
- `Cart.lines` with an explicit cap on lines and TTL.
- `ShippingAddress` as a small value object read alongside the order.

However, bounds must be enforced **at the write boundary**, not merely documented on paper.

### 7.1. Bounding Both Element Count and Total Bytes

Example domain guard:

~~~java
public void addImageUrl(String url) {
    if (url == null || url.isBlank() || url.length() > 300) {
        throw new IllegalArgumentException("Invalid URL");
    }
    if (imageUrls.size() >= 8) {
        throw new IllegalStateException("Maximum 8 images");
    }
    imageUrls.add(url);
}
~~~

This is a basic check, yet insufficient if other fields hold huge strings. APIs can enforce a **body byte budget** prior to writing after accounting for field names and nested objects. Because JSON encoding, escaping, and mapper-added `_class` increase byte count, leave headroom in your budget.

Never write `if (jsonBytes < 20 * 1024 * 1024)` and declare the system safe. Use a much smaller application threshold, alert early, and reject oversized payloads cleanly (HTTP 413 or validation errors per contract).

### 7.2. Upper Bounds Must Be Independent of User Count

A `Product` having at most 8 images **regardless of user count** is bounded. A `Product` having "at most one review per user" is still **unbounded** when user count has no ceiling. A `User` storing "at most one notification per day" still grows linearly over time without retention pruning.

**Never equate "one item per user" with "a bounded document-level array."**

## 8. Sub-Document Operations: Smaller Payloads, Not Safe Unbounded Arrays

The Couchbase Java SDK supports `lookupIn` and `mutateIn` to read/write **parts of a document** without transferring the entire body over the network. Example:

~~~java
import java.util.List;
import com.couchbase.client.java.Collection;
import static com.couchbase.client.java.kv.MutateInSpec.arrayAppend;

Collection products = cluster.bucket("shop")
    .scope("catalog").collection("products");

products.mutateIn(
    "product::coffee250",
    List.of(arrayAppend("highlight_review_ids", "review::a120"))
);
~~~

Benefits:

- Requests carry only targeted path mutations.
- Multiple sub-document specs in **one** `mutateIn` on the same document are atomic together; if one fails, none apply.
- For array ops like `arrayAppend`, the server applies mutations without a full-document read–modify–write loop, avoiding stale-snapshot overwrites.

Yet sub-document operations **do not solve**:

1. **The 20 MiB limit still applies to the resulting document.**
2. `arrayAppend` does not enforce a 5-item, 10,000-item, or byte cap; repeated calls keep growing the array.
3. `arrayAppend` does not replace complex aggregate invariants. Enforcing strict caps or uniqueness requires conditional checks/transactions/CAS or another storage model.
4. Sub-document updates still **advance the document's CAS**; any previously loaded Spring Data entity becomes stale on `save`.
5. If the root stays huge, full-document reads, full serialization, and root hot-key pressure persist despite smaller mutation payloads.

**In this example, `highlightReview` on the entity enforces a 5-ID cap, whereas calling `mutateIn(arrayAppend)` directly bypasses the entity check.** Never mix two write paths without shared enforcement. Use sub-document mutations on bounded properties only with concurrency controls and storage/app-level cap enforcement.

Reference: [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html).

### 8.1. When Do Sub-Document Operations Make Sense?

- Updating an `active` flag, counter, or small JSON branch on a **bounded** document.
- Mutating multiple nested fields atomically without transmitting the full body.
- Controlling CAS or write contention with domain-appropriate specs.

For recording logs of millions of items, **sub-document operations are not the primary solution**. Splitting events into separate documents is far easier to operate.

## 9. CAS and Hot Documents When Many Writers Append to One Array

Suppose 100 requests append a Review to `product::coffee250`:

~~~text
Request A --- load Product CAS=10 --- append --- save CAS=10
Request B --- load Product CAS=10 --- append --- save CAS=10
Request C --- load Product CAS=10 --- append --- save CAS=10
...
~~~

With `@Version` configured properly, only one concurrent update against a given version succeeds; others receive `OptimisticLockingFailureException` and must re-read. Without CAS checks, writers saving stale snapshots **overwrite** new reviews.

Moving Reviews into separate documents spreads writes across distinct Review keys; however, a **hot spot** can still form if every Review immediately updates a counter/aggregate inside `Product`.

Ways to reduce hot spots:

- Write Reviews independently with controlled key generation.
- Compute aggregates from event streams or asynchronous workers with idempotency.
- If frequently updated metrics must be read, consider sharded counters or dedicated update mechanisms, measuring accuracy vs. latency.
- If invariants demand strict accuracy, use appropriate transactions or aggregate boundaries rather than silently accepting stale summaries.

**CAS prevents lost updates, not the inefficiency of unbounded structures.**

## 10. Bucketed/Chunked Documents When Group Reads Are Required

Sometimes workloads read **a batch of nearby events** together and benefit from grouping multiple events into small, bounded documents—known as **bucketed/chunked documents**.

Example device telemetry keys:

~~~text
telemetry::device42::2026-11-25T08:00::part-000
telemetry::device42::2026-11-25T08:00::part-001
telemetry::device42::2026-11-25T08:01::part-000
~~~

Body of one chunk:

~~~json
{
  "device_id": "device42",
  "window_start": "2026-11-25T08:00:00Z",
  "part": 0,
  "samples": [
    {"at":"2026-11-25T08:00:01Z","value":23.4},
    {"at":"2026-11-25T08:00:02Z","value":23.6}
  ],
  "sample_count": 2
}
~~~

Every chunk must enforce **time, sample-count, or byte bounds**—for example, at most 500 samples **and** 256 KiB body, tuned to workload. Once a chunk reaches its limit, writers roll over to the next chunk rather than appending further.

### 10.1. What Complexity Does This Trade Off?

- Selecting `part` or creating new chunk keys under write contention; concurrent writers may both see `part-000` full and create `part-001`.
- Protecting idempotency so retries do not duplicate samples.
- Indexing/querying by `device_id` and `window_start` or deriving chunk keys predictably for access history.
- Chunk TTL is **document-wide TTL**; all samples in a chunk must share the same retention policy.
- An active chunk can still become a hot key. Under extreme throughput, **one document per event** or a dedicated event/time-series store may fit better.

Chunking does not manage size automatically. Design specs must define **chunk-closing conditions**, chunk creation coordination, and ordered retrieval across chunks.

## 11. TTL and Retention: Bounding Growth Over Time

Document-level TTL cleans up temporary documents, yet cannot prune a historical array living **inside a long-lived document**.

Examples:

- **Cart:** the whole cart can expire after one hour; cart lines share that lifecycle.
- **Notification:** each notification has 30-day retention; if all notifications live inside a non-expiring `User` document, User TTL cannot prune individual notifications.
- **Telemetry:** each event/chunk has day-based retention; split documents to apply matching expiry.

~~~java
@Document(expiry = 3600)
@Scope("sales")
@Collection("carts")
public class Cart {
    @Id
    private String id;
    @Field
    private List<CartLine> lines;
}
~~~

`@Document(expiry = 3600)` illustrates TTL **on the Cart document** per Spring Data Couchbase semantics/configuration. It does not expire individual `CartLine`s separately; document updates may interact with expiry policies differently depending on write path and SDK/Server version, so test thoroughly.

### 11.1. TTL Differs from Business Expiration Logic

If a coupon in a `Cart` expires at 10:00 while the `Cart` lives until 11:00, you must either:

- Store validity timestamps in data and check them during pricing; or
- Store coupon data in an independent document with its own lifecycle and expiry.

TTL removes documents at the storage layer; it **never replaces business validation** at checkout time.

### 11.2. Archive Before Deletion

For records retained for audit or compliance, TTL auto-deletion may be forbidden. You may need to:

1. Export data to an approved long-term archive;
2. Reconcile completely, preserving required keys, timestamps, and metadata;
3. Only then delete from the online collection or set expiry.

Never fire-and-forget an unverified archive job and assume data is safe to expire.

## 12. JSON Size and Resource Limits in Java

### 12.1. Measure UTF-8 Bytes, Not `String.length()`

Consider a JSON object with Vietnamese text:

~~~json
{"display_name":"Coffee Beans"}
~~~

Visible character counts and UTF-8 byte counts differ. Java's `String.length()` counts UTF-16 code units, not the bytes Couchbase receives.

An **approximation** when holding a JSON string:

~~~java
import java.nio.charset.StandardCharsets;

String json = objectMapper.writeValueAsString(productDto);
int approximateBytes = json.getBytes(StandardCharsets.UTF_8).length;

if (approximateBytes > 256 * 1024) {
    throw new IllegalArgumentException("Payload exceeds budget");
}
~~~

This snippet assumes the service has a Jackson `objectMapper` and DTO. **It is only an estimate**: Jackson and the Couchbase converter can emit slightly different JSON bodies (e.g., `_class`, `@Field` names, ignored fields). To enforce budgets on the real write path, measure using the actual codec/serialization path or inspect persisted bodies, keeping safety headroom.

Beyond total bytes, bound **node count and nesting depth** if objects come from user input. Deeply nested JSON and complex collections burn CPU/stack during parsing and pose application DoS risks even well under 20 MiB.

### 12.2. Avoid Base64 Images in Product JSON

Never store a 2 MiB image as a base64 string in `Product.image` when the catalog screen only needs a URL or thumbnail. Base64 inflates payloads beyond raw binary size, forcing every `Product` read to haul image bytes and spike memory pressure.

Store images in object storage/CDN or an appropriate media store, and save **keys/URLs/asset IDs** plus small metadata in `Product`. If storing binaries in Couchbase is truly required, use dedicated binary documents with clear keys and lifecycles; binary items are not parsed by SQL++ as JSON.

### 12.3. Never Use `Map<String,Object>` as an Unbounded Bucket

~~~java
@Field
private Map<String, Object> customAttributes;
~~~

Unconstrained keys and values grow documents silently and complicate typing and indexing. Enforce a key allowlist, entry count cap, total byte cap, or split payloads with separate lifecycles/owners into separate documents.

## 13. Querying Array Lengths and Detecting At-Risk Data

SQL++ provides `ARRAY_LENGTH()` to count elements in an array. Example detecting `Product`s with too many embedded reviews (if an older schema still holds a `reviews` array):

~~~sql
SELECT META(p).id AS productKey,
       ARRAY_LENGTH(p.reviews) AS reviewCount
FROM `shop`.`catalog`.`products` AS p
WHERE p.reviews IS ARRAY
  AND ARRAY_LENGTH(p.reviews) > 1000
ORDER BY reviewCount DESC
LIMIT 100;
~~~

`ARRAY_LENGTH` returns element count, **not byte size**. This query may require an index or heavy scan to evaluate each document; run cautiously in production.

To inspect legacy schemas where `reviews` is missing, NULL, or the wrong type first:

~~~sql
SELECT META(p).id AS productKey,
       CASE
         WHEN p.reviews IS MISSING THEN "MISSING"
         WHEN p.reviews IS NULL THEN "NULL"
         WHEN p.reviews IS ARRAY THEN "ARRAY"
         ELSE "OTHER"
       END AS reviewsKind
FROM `shop`.`catalog`.`products` AS p
LIMIT 100;
~~~

This is a data-assessment query; it does **not** migrate schemas or guarantee optimal index usage. For byte sizes, inspect serialized values or version-appropriate SDK/tooling metrics rather than inferring from `ARRAY_LENGTH()`.

### 13.1. Querying Deep Paths and Indexes

An array index can accelerate filtering on **bounded** array elements:

~~~sql
CREATE INDEX ix_products_tags
ON `shop`.`catalog`.`products`
(DISTINCT ARRAY tag FOR tag IN tags END);
~~~

~~~sql
SELECT META(p).id AS productKey, p.display_name
FROM `shop`.`catalog`.`products` AS p
WHERE ANY tag IN p.tags SATISFIES tag = "organic" END;
~~~

Yet if `tags` also grows to millions of elements, an array index will not fix the broken model; it will suffer massive index entry maintenance. Use array indexes when arrays have **appropriate cardinality** and element queries are frequent, verified via `EXPLAIN` and latency measurements.

## 14. Migration Workflow: Splitting an Existing Large Array

Suppose legacy data looks like:

~~~json
{
  "display_name": "Coffee",
  "reviews": [
    {"reviewerId":"u100","rating":5,"body":"Good"},
    {"reviewerId":"u101","rating":4,"body":"Decent"}
  ]
}
~~~

Target state:

- `Product` keeps a small `review_summary` field, with no unbounded `reviews` array.
- Each `Review` has its own key, `product_id`, timestamp/sequence, and status.
- APIs read `Review`s from the separate collection with pagination.

**Never plan a migration as a single `UNSET reviews` statement.** Existing data must be migrated, reconciled, and only then removed.

### 14.1. Phased Rollout

1. **Audit:** measure sizes, element counts, largest documents, reviews lacking IDs/timestamps, and active writers appending to the old array.
2. **Design target schema:** define stable or idempotent `Review` keys, `Product` references, timestamps, ordering, and historical metadata.
3. **Switch writers:** stop appending new reviews to the old array; write independent `Review` documents instead. If two app versions coexist, implement idempotent dual-write/sync logic with monitoring.
4. **Backfill:** read `Product`s in batches, write each item as a new `Review` using duplicate-safe keys, tracking checkpoints and errors.
5. **Reconcile:** verify review counts per `Product`, rating totals/summaries, ID sets, and error rates; resolve duplicates and gaps.
6. **Switch readers:** switch APIs to read the `Review` collection and verify pagination, latency, permissions, and consistency.
7. **Prune old array:** remove `reviews` from `Product` only after backfill and new readers/writers are stable; use CAS/conditions so newer updates are never lost.
8. **Observe/rollback:** keep rollback paths open during cutover, schedule removal of compatibility code, and verify total byte reduction afterward.

### 14.2. Preserving Data Under Concurrent Writers

If you read `Product` at CAS A, backfill the array, and then drop the array while another writer appends an element, you can **lose the new review**. One strategy freezes the old write path before backfilling; otherwise, use versioning, checkpoints, or event-based reconciliation with CAS and idempotency.

Never rely on "element counts matching at one instant" as proof of completeness if writers are still mutating the source. Define a clear cutover point and verify all in-flight writes during transition.

### 14.3. Data Migration Is Not One Giant Transaction

Multi-document transactions help business flows requiring atomic commits across a few documents. However, migrating millions of `Review`s **should not run as a single transaction**; use batching, checkpoints, bounded retries, reconciliation, and a rollback plan.

The goal is **correct schema transformation** without holding locks/documents inside an oversized transaction.

## 15. Operational Monitoring: Early Signals Instead of Waiting for Failures

### 15.1. Metrics to Collect

| Metric Group | Examples to Track | Why Useful |
| --- | --- | --- |
| **Document size** | p50/p95/p99/max serialized bytes per entity/keyspace | Catches growth and outliers early |
| **Cardinality** | Item counts in `tags`, `lines`, legacy `reviews` | Shows whether arrays obey contracts |
| **I/O** | KV get/replace payload bytes, request/response sizes | Pinpoints bandwidth hotspots |
| **Latency** | p50/p95/p99 for `findById`, `save`, review queries | Reveals rising cost before timeouts |
| **Concurrency** | CAS conflicts, retries, hot keys | Separates data-model issues from network glitches |
| **Query/index** | `EXPLAIN`, index scans, mutations, index lag | Tracks SQL++ and array-index overhead |
| **Heap/GC** | Allocation rates, GC pauses, heap peaks on large entity reads | Quantifies materialization cost |
| **Errors** | Document too big, timeouts, serialization errors, query OOM | Flags payload-driven failures |
| **Retention** | Expired doc counts, archive backlogs, cleanup lag | Prevents unexpected growth |

If per-entity byte stats are not built in, sample safely via SDK/log metrics, **never dumping full documents into logs** since they may carry personal data and bloat log storage.

### 15.2. Example Internal Alert Thresholds

Suppose the catalog team defines illustrative SLOs:

- **Target:** p95 `Product` under 64 KiB.
- **Alert:** p99 `Product` exceeds 256 KiB over an active monitoring window.
- **Investigate immediately:** any `Product` exceeding 1 MiB, with > 20 `tags`, or > 5 `highlight_review_ids`.
- **Action:** inspect key/schema, identify writers, and reduce payload, migrate, or split documents.

These values **are not Couchbase-mandated thresholds**. A profile service might set lower bounds, while a system storing large JSON blobs might set higher ones; what matters is having **thresholds, ownership, and an incident response playbook**.

## 16. False Optimizations to Avoid

| Common Suggestion | Why Insufficient or Wrong | Better Approach |
| --- | --- | --- |
| "Server limit is 20 MiB so 15 MiB is fine" | Ignores payload, index, heap, throughput, and latency | Budget from workload SLOs; track p95/p99 |
| "Just enable compression" | Does not bypass value limits; decompressed docs still strain memory | Shrink or restructure data |
| "Sub-document append stops array bloat" | Document still grows with every element | Cap arrays or extract child documents |
| "Fetch all Reviews and slice 20 in Java" | KV already transferred and materialized the **entire** array | Query Reviews separately and paginate at source |
| "Reactive uses no RAM" | Each huge payload is still decoded and buffered in memory | Cap sizes, concurrency, and backpressure |
| "Array-index every array" | Indexes add write cost and scale entries per element | Index real queries on bounded arrays |
| "Put everything in one Map" | Loose schema, hard to index, cap, or validate | Typed properties, allowlists, separate docs |
| "Split every single field into its own doc" | Multiplies KV calls, JOINs, and consistency complexity | Embed small co-lifecycle value objects |
| "TTL on Product cleans up nested Reviews" | TTL deletes the entire Product, not individual items | Separate Reviews with matching TTL/retention |
| "Counter in Product stays exact after saving Review" | Two mutations on separate docs are not atomic | Design sync/transactions or eventual-consistency summaries |
| "Changing key prefix moves data" | Keys do not choose collections; in-place key rename does not exist | Design stable keyspaces/IDs and explicit migrations |

## 17. Practice Exercise: From `User.notifications[]` to Notification Documents

**Context:** an application stores user profiles and thousands of notifications inside one document:

~~~json
{
  "display_name": "Lan",
  "notification_settings": {
    "email": true,
    "push": true
  },
  "notifications": [
    {"type":"ORDER_STATUS","body":"Order is out for delivery","createdAt":"2026-11-20T08:00:00Z"},
    {"type":"PROMO","body":"New promotion","createdAt":"2026-11-21T08:00:00Z"}
  ]
}
~~~

Each User can receive many notifications daily; the notifications screen paginates 20 items; the profile screen needs only settings. Notifications are retained for 30 days. Answer:

1. Which data stays in `User`, and which should be extracted?
2. What rule should generate `Notification` keys?
3. What SQL++ query fetches the 20 latest notifications for a user?
4. Which indexes are needed, and is a secondary index needed to load `User` by key?
5. Where should the 30-day TTL be applied?
6. How do you avoid losing notifications during migration?

### 17.1. Suggested Solution

**User** retains `display_name`, `notification_settings`, and optionally a small `unread_count` with an explicit update/reconciliation policy. **Notification** becomes its own document in `shop.messaging.notifications`:

~~~json
{
  "user_id": "user::u100",
  "type": "ORDER_STATUS",
  "body": "Order is out for delivery",
  "created_at": "2026-11-20T08:00:00Z",
  "read": false
}
~~~

Example key: `notification::01J...` (unique, stable ID). Never embed raw message bodies, emails, or secrets inside document keys. Use service-generated ULID/UUIDs or deterministic idempotent keys derived from source events so retries never create unintended duplicates.

Query:

~~~sql
SELECT META(n).id AS notificationKey,
       n.type, n.body, n.created_at AS createdAt,
       n.`read` AS isRead
FROM `shop`.`messaging`.`notifications` AS n
WHERE n.user_id = $userId
ORDER BY n.created_at DESC, META(n).id DESC
LIMIT 20;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_notifications_user_time
ON `shop`.`messaging`.`notifications`(
    user_id,
    created_at DESC,
    META().id DESC
);
~~~

`get(User)` by document key needs no secondary index. Querying `Notification` by `user_id`/time normally requires a matching index; verify with `EXPLAIN`.

Apply **30-day TTL per Notification**, not on the `User` profile and not per nested element inside `User`. If notifications must be kept for audit, use proper retention/archival rather than auto-deletion.

Migration: switch new writers to `Notification` documents, backfill each item from `notifications[]` using idempotent keys, reconcile counts/timestamps, switch readers, and only then remove the old array with CAS/conditions. Monitor retries, import errors, and notifications written during cutover.

### 17.2. Self-Check Questions

1. **What is the current Couchbase Server value size limit?** 20 MiB; not a target size for normal workloads.
2. **Does `List<Review>` inside `Product` automatically create separate documents?** No; elements stay inside `Product`'s body.
3. **Why is "one Review per customer" still unbounded?** Customer count can grow without bound.
4. **Does sub-document `arrayAppend` eliminate the document size limit?** No.
5. **What does CAS help with?** Prevents or detects concurrent update conflicts on the same document when used properly; it does not shrink documents.
6. **Does an array index fix an unbounded review model?** No; the index still has to maintain huge entry lists.
7. **Does paginating Reviews in Java after `findById(Product)` avoid reading everything?** No, the entire root was already fetched.
8. **Does TTL expire individual elements inside an array?** No, expiry belongs to the document.
9. **When Product and Review are split documents, does `summary.count` stay synced automatically?** No; you need a workflow/transaction or eventual-consistency + reconciliation mechanism.
10. **Why measure UTF-8 bytes instead of `String.length()`?** UTF-8 byte counts differ from UTF-16 code units, and JSON serializers add overhead.
11. **Is an index needed for `findById(Product)`?** No secondary index is required for KV reads by key.
12. **Does splitting Reviews eliminate all costs?** No; it introduces separate reads/queries, pagination, indexes, and consistency policies.

## 18. Pre-Deployment Checklist

- [ ] Document both the **20 MiB server limit** and a **smaller application budget** matched to real workloads.
- [ ] Measure serialized byte sizes at p50/p95/p99/max per entity and keyspace.
- [ ] Identify every `List`, `Set`, and `Map` that can grow with users, time, or events.
- [ ] Use embeddable value objects for shared-lifecycle, strictly bounded data.
- [ ] For growing data, choose separate/referenced documents, pagination, or chunked models with closing rules.
- [ ] Enforce element counts, field lengths, total bytes, JSON depth, and clear request-rejection policies.
- [ ] Never embed images/base64/large binaries inside metadata-oriented business documents.
- [ ] Separate live state from history: small `Product`, independent `Review`/`Event`/`Transaction` documents.
- [ ] Design indexes for filter/sort queries and inspect `EXPLAIN`; never add array indexes merely because an array exists.
- [ ] Watch CAS/hot keys when multiple writers update roots or summaries.
- [ ] Understand sub-document limits: smaller wire payloads, still shares document CAS, and does not stop array growth.
- [ ] Apply TTL/retention **at the right document granularity**; archive before deleting when retention is required.
- [ ] Paginate at the source instead of loading whole documents and slicing lists in Java.
- [ ] Load-test high element counts, long UTF-8 text, concurrent writes, retries, oversized errors, and timeouts.
- [ ] During migrations, switch writers first, backfill idempotently, reconcile, and drop old arrays only after cutover.
- [ ] Alert on size, growth rate, GC, latency, CAS conflicts, and index lag.
- [ ] Evaluate reactive APIs/backpressure without treating reactive as a substitute for data-model fixes.

## Official References

- [Couchbase Server — Data: Items, Keys, and Values](https://docs.couchbase.com/server/current/learn/data/data.html): document keys, values, and the 20 MiB limit.
- [Couchbase Java SDK — Compression](https://docs.couchbase.com/java-sdk/current/concept-docs/compression.html): data compression, pre/post-compression size limits, and operational notes.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, arrays, atomic mutations, and concurrency.
- [Couchbase Server — SQL++ Array Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/arrayfun.html): `ARRAY_LENGTH()` and array manipulation functions.
- [Couchbase Server — SQL++ Array Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html): `ANY` predicates, indexes over array elements, and usage limits.
- [Couchbase Server — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): secondary indexes and index key structures.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Field`, `@Id`, `@Version`, and JSON mapping.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV by ID, repository queries, and SQL++.
- [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): choosing bucket/scope/collection for data groups.
