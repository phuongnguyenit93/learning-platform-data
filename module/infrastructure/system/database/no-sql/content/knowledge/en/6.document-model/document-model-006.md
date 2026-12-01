# Nested Arrays, Unbounded Growth, and Document Size Limits

In the NoSQL **document model**, a document can contain nested objects, scalar fields, and **nested arrays**. This organization feels natural when data has an ownership relationship: an order contains line items, a post contains a list of tags, a user profile contains a few contact addresses. When an application reads the entire entity, fetching one document is often simpler than issuing multiple queries to assemble small pieces.

However, that benefit does not mean **every one-to-many relationship should be embedded as an array**. If the element count keeps growing without a business bound, the document can hit the database's size limit. Even before hitting that hard limit, the system may suffer rising read/write latency, bloated indexes, update contention, wasted bandwidth, and difficult pagination.

This lesson helps answer three design questions:

1. **When is a nested array the right choice?**
2. **What happens when an array grows without bound?**
3. **How should you transition to referenced documents, buckets, or aggregated summaries to keep queries fast and operations stable?**

## 1. What Is a Nested Array in a Document?

Consider an order document:

~~~json
{
  "orderId": "O-1042",
  "customerId": "C-21",
  "createdAt": "2026-11-14T08:00:00Z",
  "items": [
    {
      "sku": "SKU-A",
      "quantity": 2,
      "unitPrice": 150000
    },
    {
      "sku": "SKU-B",
      "quantity": 1,
      "unitPrice": 230000
    }
  ],
  "total": 530000
}
~~~

The **items** field is an array of **embedded documents**. Line items primarily have meaning in the context of the order: they are created together when the order is placed, read together when viewing the order, and generally do not need to appear as independent entities updated by thousands of other applications.

Embedding offers potential benefits:

- **Aggregate reads:** retrieve the order and its line items in a single key lookup.
- **Locality:** fields commonly used together live in one logical storage unit.
- **Consistent single-document updates:** many document systems support atomic updates on a single document, though exact syntax and guarantees depend on the product.
- **Natural expression of hierarchical data:** JSON/BSON structures align closely with API payloads.
- **Fewer application-side joins:** for small, stable datasets, there is no need to fetch individual lines and stitch results together.

However, a document is not an infinite storage container. Products may enforce **per-document size limits**, nesting depth limits, request limits, and separate limits for indexes or transactions. Beyond hard limits, a very large document can also impose substantial operational overhead.

### 1.1. Distinguishing Bounded Arrays from Unbounded Arrays

| Reasonably Bounded Array | Array Likely to Grow Unboundedly |
|---|---|
| Line items in an order, if business rules enforce a line limit | Every order ever placed by a customer |
| A few product gallery images with a capped image count | Every product view over multiple years |
| A list of at most 5 shipping addresses | All comments on a post |
| The 10 most recent notifications for quick display | Every notification ever sent to an account |
| A small set of statuses or attributes with a known upper bound | Every message in a chat room |

The deciding characteristic is not **whether the array is small right now**, but **whether its maximum future element count is capped by reliable business rules or system limits**.

An array with only 10 elements today is still an unbounded array if the application enforces no cap and thousands of new elements can be appended every day.

### 1.2. A One-to-Many Relationship Alone Does Not Dictate Storage Layout

Suppose an application has:

~~~text
BlogPost 1 ---- N Comment
User     1 ---- N Order
Room     1 ---- N Message
Order    1 ---- N OrderItem
~~~

All four are one-to-many relationships, yet **N** has completely different meanings:

- N for **OrderItem** can be capped by a cart limit.
- N for **Comment** can reach millions.
- N for **Message** grows continuously with the age of the chat room.
- N for **Order** grows over a customer's lifetime; even ordinary customers can accumulate data over many years.

Therefore, you cannot decide on embedding from an entity-relationship diagram alone. You must evaluate **cardinality**, growth rate, lifecycle, query patterns, update patterns, and per-element size.

## 2. Why a Large Array Is Risky Even Before Hitting Hard Limits

Imagine each blog post is stored as a single document:

~~~json
{
  "postId": "P-100",
  "title": "A Popular Post",
  "comments": [
    {
      "commentId": "C-1",
      "authorId": "U-1",
      "createdAt": "2026-11-14T08:05:00Z",
      "text": "Example first comment"
    }
  ]
}
~~~

Initially, this structure looks convenient: reading a post fetches its comments too. Yet as the application keeps appending elements to **comments**, several issues gradually emerge.

### 2.1. Document Size Limits Are a Hard Technical Boundary

Many document databases cap the number of bytes stored in **a single document**. For example, MongoDB imposes a 16 MiB BSON document limit in standard deployments; other systems have their own limits, exceptions, and size-counting rules. When deploying, consult the official documentation for your exact version, managed service, and storage configuration.

A document containing an array grows with:

- The contents of each new element.
- Field names, data types, array indices/positions, or storage-format metadata.
- Other fields updated within the same document.
- New fields added as the schema evolves.

**The limit applies to the entire document, not just the array.** Nested objects, root fields, unusually large elements, and format overhead all share the same size budget.

Compression or returning only a few projected fields does not eliminate the stored record's size limit. Compression mechanisms, in-memory representations, and limit accounting vary by database management system.

### 2.2. Reading Small Slices While Keeping an Oversized Document

A screen only needs "the 20 newest comments." If all comments sit inside one giant document:

~~~text
GET /posts/P-100/comments?limit=20
~~~

the database must access the storage structure holding the large array to extract the requested slice. Some systems offer projections or slice operators that shrink the network response; however, do not assume the rest of the document incurs zero read, decoding, index, or I/O cost. Actual behavior must be measured on the target product.

The same applies when a user only reads post metadata: if the record keeps growing with comments, the read path, cache behavior, document relocation, and retrieval cost can all be impacted depending on the engine. A steadily growing array can turn an **"aggregate read together"** into an **"aggregate vastly larger than the slice actually needed."**

### 2.3. Updating a Single Element Can Become Expensive

Seemingly minor operations such as:

~~~text
append comment
edit comment C-927
delete comment C-404
mark one message as read
~~~

may have to locate and update an element inside a large array. Depending on the storage engine, storage layout, indexes, and size, the operation can increase write work, data relocation or reorganization, replication log volume, and I/O pressure. **Never claim that every database rewrites the entire document on every append**; update optimizations vary. Still, costs generally become less predictable as documents grow very large and multiple writers contend.

With a one-million-element array, an API wanting to edit an arbitrary comment also needs an efficient access path to that element. Element-level querying and indexing have limits, and deleting an element can shift array layout.

### 2.4. A Hot Document Creates Write Contention

If every comment on post P-100 is embedded inside document P-100, thousands of concurrent commenters write to **the exact same document**.

This can cause:

- Update contention on the same data item.
- Retries or conflicts when using version checks/optimistic concurrency.
- Write queuing or throughput bottlenecks on a hot key.
- Difficulty scaling writes horizontally across more nodes, because all operations still target one logical key.

**A large document and a hot document are two distinct problems**, yet an unbounded array can trigger both: growing elements make the document large, and concurrent appends make the write key hot.

### 2.5. Indexes on Arrays Can Grow Rapidly

Some systems support **multikey indexes**, nested-field indexes, or equivalent structures. When indexing values inside an array, the number of index entries grows with both element count and indexed fields.

Example:

~~~json
{
  "postId": "P-100",
  "comments": [
    {"authorId": "U-1", "text": "A"},
    {"authorId": "U-2", "text": "B"},
    {"authorId": "U-3", "text": "C"}
  ]
}
~~~

An index on **comments.authorId** may need to maintain index entries for many authors per document. As the array grows, index size, element insertion/removal cost, and query complexity increase. Array index internals and limits vary by product; never assume an array index behaves identically to indexing independent child documents.

### 2.6. Replication, Backup, and Migration Become Harder

Large documents affect operations beyond the API:

- Synchronizing and recovering data via the product's replication mechanisms.
- Backing up and restoring a collection with highly skewed document sizes.
- Running backfills to evolve schemas of nested elements.
- Exporting, importing, and troubleshooting documents near the size threshold.
- Rebuilding indexes after migrations or restores.

Packing large datasets inside one document limits your ability to partition maintenance work per item. Splitting into independent documents enables more flexible batching, cursors, and parallel processing, at the trade-off of managing relationships and cross-record consistency.

## 3. Estimating Growth Before Choosing Embedding

Do not wait for a "document too large" error in production before adjusting. Estimate projected document size over time during design.

### 3.1. Estimation Formula

Let:

- **S_base:** size of fields outside the array.
- **N(t):** element count at time t.
- **S_item_avg:** average stored size per element.
- **H(N):** encoding and array structural overhead at N elements.

Then:

~~~text
S_doc(t) ≈ S_base + N(t) × S_item_avg + H(N(t))
~~~

If elements grow by an average of **r elements/day**:

~~~text
N(t) ≈ N_0 + r × t
~~~

where **t** is the number of days elapsed; in practice, also model peak spikes and unusually large elements.

Simple example:

- A post currently has 2,000 comments.
- Average growth is 1,000 comments/day.
- Each comment has an assumed average stored size of 300 bytes.
- Excluding metadata, growth of other fields, and encoding overhead.

After 100 days:

~~~text
N(100) = 2,000 + 1,000 × 100 = 102,000 comments

Approximate payload size for comment contents alone:
102,000 × 300 bytes = 30,600,000 bytes ≈ 30.6 MB (decimal)
~~~

This is **only a payload estimate**, not exact BSON size or physical disk usage. Still, it shows how a document starting with only a few thousand elements can blow past a few or tens of MiB limit.

### 3.2. Measure Percentiles and Maximums, Not Just Averages

A 300-byte average hides tail risks:

- 90% of comments may be short while 1% contain long text.
- Most posts have few comments while viral posts draw millions.
- A single user or bot can trigger sudden bursts.
- Future schema changes may add sub-fields that enlarge each element.

Therefore, collect:

| Metric | Purpose |
|---|---|
| Element count distribution per document: p50, p95, p99, max | Spot documents accumulating too many items |
| Per-element size: p50, p95, p99, max | Account for unusually large elements |
| Total document size and growth rate | Measure headroom before limits |
| Write frequency per parent key | Detect hot documents |
| Elements actually returned per request | Spot over-fetching compared to actual need |
| Array index entries / cost | Estimate write amplification |

If a product enforces a hard limit **L**, set a **design budget well below L** to accommodate growth, metadata, and outliers. Never plan to operate documents right up against the hard limit, where a single oversized item or schema addition causes writes to fail.

### 3.3. "Unbounded" Must Be Defined by Business Semantics

Not every large array is truly unbounded. For example:

- An **availableLanguages** array has a finite set of values defined by the product.
- An **invoiceLines** array can be capped at the API, provided every write path enforces that cap.
- A **recentEvents** array can be trimmed to 50 items on every append if the product only needs the 50 latest events and full history lives elsewhere.

By contrast, arrays like **allOrders**, **allMessages**, **allEvents**, **allComments**, **allFollowers**, and **allNotifications** inherently grow over time. Never mistake "only has a few items today" for a guaranteed upper bound.

## 4. Modeling Patterns to Replace Unbounded Arrays

Several solutions exist depending on read/write patterns. They are not mutually exclusive: a system can split out a child collection while keeping a bounded preview array and maintaining summary aggregates.

### 4.1. Pattern A — Keep a Bounded Embedded Array (*Bounded Embedding*)

For small items with a strict upper bound, embedding remains a strong option:

~~~json
{
  "productId": "P-501",
  "name": "Water Bottle",
  "featuredImages": [
    {"url": "https://example.test/a.jpg", "position": 1},
    {"url": "https://example.test/b.jpg", "position": 2}
  ],
  "maxFeaturedImages": 8
}
~~~

Here, capping **featuredImages** at 8 images is a business rule; enforce it in the write API and background jobs. For concurrently editable data, enforce the cap safely using database-level conditional checks rather than letting two requests both read "7 images" and both append, exceeding 8.

**Use when** child data shares the parent's lifecycle, its count is strictly bounded, it is usually read with the parent, and it needs single-document atomic updates.

**Avoid when** the cap is merely wishful thinking with no enforcement, or individual items themselves can grow arbitrarily large.

### 4.2. Pattern B — Separate Items into Independent Documents (*Referencing / One-to-Many*)

Instead of storing every comment inside the post document:

~~~json
{
  "postId": "P-100",
  "title": "A Popular Post",
  "commentCount": 120000,
  "lastCommentAt": "2026-11-14T08:30:00Z"
}
~~~

Store each comment in a separate collection:

~~~json
{
  "commentId": "C-100820",
  "postId": "P-100",
  "authorId": "U-91",
  "createdAt": "2026-11-14T08:30:00Z",
  "text": "Comment content"
}
~~~

Expected access paths:

~~~text
PostById:
  key = postId

CommentsByPost:
  partition / filter = postId
  order = (createdAt DESC, commentId DESC)
  result = 20 newest comments
~~~

**Advantages:**

- Post documents do not grow with comment volume.
- Comments can be paginated, filtered, edited, and deleted independently.
- No need to mutate a giant parent array on every new comment.
- Easy to define indexes tailored to individual comment documents.
- Allows applying TTLs, archiving, partitioning, and batch processing to comments if policy permits.

**Trade-offs:**

- Reading a post and its comments may require two queries or a read model.
- The aggregated **commentCount** field can drift from source comments if updated separately.
- Deleting a post requires a policy for deleting or invalidating related comments.
- Querying by **postId** can still create a hot partition if one post attracts massive traffic; splitting documents does not automatically eliminate all hotspots.

### 4.3. Pattern C — Separate Child Documents + Bounded Preview

Many screens only need to render **the few latest comments** on the post view, while the full list has its own API. You can combine both:

~~~json
{
  "postId": "P-100",
  "title": "A Popular Post",
  "commentCount": 120000,
  "recentCommentsPreview": [
    {"commentId": "C-100820", "text": "Latest comment"},
    {"commentId": "C-100819", "text": "Previous comment"}
  ]
}
~~~

Rules:

~~~text
recentCommentsPreview retains at most K elements.
The full list lives in CommentsByPost.
The authoritative source for every comment is CommentsByPost.
~~~

**Advantages:** fast overview page reads without assembling multiple queries when the preview suffices.

**Trade-offs:** higher write and copy-maintenance costs; previews can lag or drift if the update pipeline fails. You must be able to rebuild previews from the source of truth.

Important caveat: if many users continuously comment on the same post, updating the preview directly on the parent document on every comment **can still create a hot document**. Under high load, consider a separate preview cache, batched updates, or accepting bounded display lag.

### 4.4. Pattern D — Partitioning into Time- or Count-Bounded Buckets

When you need to store nearby items together for batch reads without letting a single document grow forever, use the **bucket pattern**: each document represents a time window or a batch of at most N items.

Example sensor event stream:

~~~json
{
  "deviceId": "D-9",
  "bucketDate": "2026-11-14",
  "bucketNo": 3,
  "minTimestamp": "2026-11-14T10:00:00Z",
  "maxTimestamp": "2026-11-14T10:02:00Z",
  "sampleCount": 3,
  "samples": [
    {"at": "2026-11-14T10:00:00Z", "temperature": 24.1},
    {"at": "2026-11-14T10:01:00Z", "temperature": 24.3},
    {"at": "2026-11-14T10:02:00Z", "temperature": 24.2}
  ]
}
~~~

Logical key pattern:

~~~text
partition key = (deviceId, bucketDate)
sort key      = bucketNo

or:

document key = (deviceId, bucketStartTime, bucketNo)
~~~

Rules for opening a new bucket can be based on:

- Time: hourly or daily.
- Element count: at most 100, 500, or a benchmarked threshold.
- Byte size: stop appending once approaching a safe byte budget.
- Hybrid: close the bucket whenever any threshold is reached first.

**Never assume one bucket per day is always safe in size.** If a device emits millions of events in a day, the bucket can still overflow limits. Add an element/byte cap or shard further.

With multiple writers, a "read count then pick an open bucket" check is prone to race conditions. Use conditional atomic appends, version checks, coordinated locking, or an alternative bucket allocation strategy depending on DB capabilities. On retries, prevent duplicate entries using `eventId` and idempotent writes.

**Buckets work well when** queries routinely read items grouped by time or batch, per-bucket counts are controllable, and unpacking/reading a whole bucket aligns with the access pattern.

**Buckets may fit poorly when** the application frequently edits or deletes individual items by ID, many writers contend on the same bucket, or retention windows vary so much that per-item deletion becomes complex.

### 4.5. Pattern E — Aggregations and Retention Instead of Storing Everything Together

Suppose a system needs daily product view statistics. Regular APIs do not need to load an array of millions of raw view events. You can store:

~~~json
{
  "productId": "P-501",
  "day": "2026-11-14",
  "viewCount": 25742,
  "uniqueViewersEstimate": 19380
}
~~~

Meanwhile, raw events flow into an ingest pipeline or dedicated event store with an appropriate retention period. Clarify whether **viewCount** is an exact count or an asynchronously updated total, and which estimation algorithm and error bound govern **uniqueViewersEstimate**.

Some use cases only require hourly/daily rollups or recent raw data. Then you can apply:

- Retention / TTL on raw events if permitted.
- Downsampling of time-series data.
- Cold storage or analytical warehouses for long-term history.
- Read models dedicated to dashboards.

Never discard raw data before verifying business, reconciliation, regulatory, and recomputation requirements.

### 4.6. Quick Comparison Table Across Options

| Criterion | Bounded Embedded Array | Separate Child Documents | Bounded Buckets | Summaries Only |
|---|---|---|---|---|
| Element count | Small, upper-bounded | Can be very large | Large overall, bounded per bucket | Details not kept here |
| Reading with parent | Very convenient | May require a second query | Usually requires bucket queries | Summary only |
| Paginating details | Hard if array grows large | Natural with proper indexes | By bucket; requires cursor handling | Not applicable |
| Editing/deleting individual items | Convenient when small | Convenient | Can be more complex | Must target another source |
| Concurrent writes | Single shared document | Distributed across child documents | Contention possible within open bucket | Depends on pipeline |
| Time-range queries | Limited by size | Indexed by timestamp | Well-suited if time-bucketed | Suited for periodic reports |
| Detail data fidelity | Direct in document | Authoritative child records | Authoritative per bucket | Depends on aggregation pipeline |

## 5. Querying and Paginating After Splitting Out an Array

One of the biggest benefits of splitting comments, messages, or transaction history into separate documents is **efficient pagination**. Achieving that benefit requires designing keys and indexes properly.

### 5.1. Avoid Loading the Entire Array and Slicing in Application Code

Example of an approach that breaks down at scale:

~~~javascript
// Pseudocode illustrating an anti-pattern
const post = await posts.findById(postId);
const page = post.comments.slice(offset, offset + 20);
return page;
~~~

The application fetches the entire array only to keep 20 elements. Latency and bandwidth scale with unnecessary data. Even if the database offers an array-slice operator to trim the network payload, **that does not turn an unbounded array into an infinitely scalable model**.

### 5.2. Use Keyed and Ordered Indexed Queries

Child document:

~~~json
{
  "tenantId": "T-1",
  "postId": "P-100",
  "commentId": "C-100820",
  "createdAt": "2026-11-14T08:30:00Z",
  "authorId": "U-91",
  "text": "Comment content"
}
~~~

Query:

~~~text
WHERE tenantId = "T-1" AND postId = "P-100"
ORDER BY createdAt DESC, commentId DESC
LIMIT 20
~~~

Logical index path:

~~~text
(tenantId, postId, createdAt DESC, commentId DESC)
~~~

This illustrates an access model, not universal NoSQL syntax. Some engines require an explicit partition key; some support compound indexes; some require a dedicated table or read model to retrieve ordered data.

### 5.3. Keyset Pagination Instead of Growing Offsets

With offset pagination:

~~~text
Page 1: skip 0, take 20
Page 1000: skip 19980, take 20
~~~

some databases must scan past all skipped entries, making deep pages slow. For large lists with a stable sort order, **keyset/cursor pagination** is usually far better.

Suppose the last item on the previous page was:

~~~json
{
  "createdAt": "2026-11-14T07:59:00Z",
  "commentId": "C-099"
}
~~~

The next page fetches items strictly before that tuple:

~~~text
WHERE (createdAt, commentId) < (lastCreatedAt, lastCommentId)
ORDER BY createdAt DESC, commentId DESC
LIMIT 20
~~~

The tuple comparison is logical notation. Depending on the engine, implement the equivalent predicate aligned with your index. **commentId** acts as a tie-breaker because multiple comments can share the same timestamp; timestamp alone does not guarantee a total order.

Cursors should encode **tenantId, postId, sort direction, and last position**; the API must validate scope and may sign or encrypt the cursor to prevent client tampering. When items are added or deleted concurrently, keyset pagination is generally more stable than offsets, though you must still clarify semantics: point-in-time snapshot vs. live stream traversal.

### 5.4. A Very Hot Post Can Still Create a Hot Partition

Splitting each comment into its own document avoids a hot document, yet if all comments for **postId = P-100** still map to a single physical or logical partition, that partition can still run hot.

For extreme workloads, consider:

~~~text
partition key = (tenantId, postId, timeBucket, shardNo)
sort key      = (createdAt, commentId)
~~~

Adding **timeBucket/shardNo** spreads writes depending on engine behavior, though reading the 20 latest comments may require fan-out and merging across shards. Design cursors and global ordering carefully to avoid duplicates or dropped items when late arrivals occur.

Another option is **write fan-out** or a dedicated **recent read model** per post. Choose based on observed skew, read/write ratios, and database capabilities.

## 6. Concurrent Updates and Correctness After Changing Models

Splitting out an array solves document size, but can split a formerly single-document atomic operation into multiple steps. This trade-off must be handled deliberately.

### 6.1. Before Splitting: One Aggregate Could Update Atomically

With a document:

~~~json
{
  "postId": "P-100",
  "commentCount": 2,
  "comments": [
    {"commentId": "C-1", "text": "A"},
    {"commentId": "C-2", "text": "B"}
  ]
}
~~~

If the database supports updating **commentCount** and the array atomically in one document, the app can keep them synchronized in one operation. However, this works only while the array stays small and write contention remains acceptable.

### 6.2. After Splitting: Sources of Truth and Projections Must Be Explicit

If comments become separate documents while the post keeps **commentCount**, a single request may need to:

1. Create the comment document.
2. Increment **commentCount** on the post.
3. Update **recentCommentsPreview**.

These three steps **are not automatically an atomic transaction** once they span separate documents or partitions. One step can succeed while another fails.

Choose a reliability mechanism:

- **Multi-document transactions** if supported by the product within acceptable scope, isolation, and cost.
- **Replayable events** to update counts/previews asynchronously from source comments.
- **Outbox or durable change capture** coupled with comment creation, paired with idempotent consumers.
- **Reconciliation and rebuilds** of derived summary fields from source data whenever drift occurs.

A sound design flow:

~~~mermaid
flowchart TD
    API["POST /posts/{id}/comments"] --> V["Check permissions & idempotency key"]
    V --> C[("Comments: source of truth")]
    C --> E["Comment event persisted/published durably"]
    E --> COUNT[("CommentCount projection")]
    E --> PREVIEW[("RecentComments preview")]
    COUNT --> UI["Post page"]
    PREVIEW --> UI
~~~

This diagram shows the logical flow. Guaranteeing that **writing the comment and recording the event succeed together** requires a concrete mechanism; never treat an insert followed by an independent publish call as automatically atomic.

### 6.3. Idempotency Prevents Duplicate Comments on Retries

Suppose a client submits a comment and times out, even though the server already saved it. The client retries; without an idempotency key, the app could create a second comment and increment the count twice.

A design can accept a **clientRequestId** or **commentId** unique per tenant/post scope and execute a conditional create:

~~~text
createComment(postId, commentId, content):
    if (postId, commentId) already exists:
        return the previously recorded result
    else:
        create comment under unique key
        record event to update projections
~~~

Uniqueness/idempotency checks must be enforced by a reliable storage constraint or transaction rather than a separate read-then-insert under concurrency. Consumers updating counts must also guard against processing the same event more than once.

### 6.4. Element Ordering in Arrays vs. Separate Collections

An embedded array has an inherent element order. Once split into separate documents, ordering must be modeled explicitly:

- **createdAt** for chronological order.
- **sequenceNumber** when business rules require a strict system-assigned order.
- **position** if users can manually reorder items.
- **id tiebreaker** when timestamps collide.

Clocks across client devices can skew. If a chat room requires a consistent message order per room, designate an authoritative server-side sequencer or accept server receive timestamps. Sorting solely by client-supplied timestamps leads to surprising orderings.

### 6.5. Deleting Parent and Child Data

When a post is deleted while comments live in a separate collection, several strategies apply:

- Soft-delete the parent first to block new reads/writes; a background job deletes comments in batches.
- Transition through a **DELETING** state and complete cleanup before marking **DELETED**.
- Retain child data under retention rules if business policy permits, while enforcing access controls and visibility flags.

Deleting millions of comments inside a single transaction is usually suboptimal or hits product limits. Batch jobs need resumability, idempotency, progress tracking, and reconciliation. Privacy and retention policies may also require purging caches, indexes, backups, and derived copies.

## 7. The Bucket Pattern: Detailed Design and Pitfalls to Avoid

Bucketing is a middle ground between "everything in one document" and "one document per item." It reduces document counts and index overhead for certain workloads, at the cost of more complex updates and queries.

### 7.1. Choosing Bucket Boundaries from Access Patterns

Suppose a sensor emits 60 samples/minute and users usually view charts of the last 15 minutes.

Options:

| Partitioning | Benefits | Risks |
|---|---|---|
| 1 bucket/day | Fewer buckets, convenient for daily reports | ~86,400 samples/day; easily grows huge if items have many fields |
| 1 bucket/hour | 3,600 samples/hour; fits hourly queries | Each bucket can still be large; concentrated writes |
| 1 bucket/5 minutes | 300 samples/5 min; 15-minute chart spans a few buckets | More buckets; requires merging across buckets on read |
| Bucket capped at N samples/bytes | Strictly bounded size | Must allocate new buckets safely under concurrency |
| 1 document per sample | Independent access/editing per sample | Many records and index entries; may require ingest tuning |

There is no universal optimal bucket size. A 20-byte sample differs vastly from a 20 KB sample. Size buckets based on **byte payload**, **element count**, **write density**, **query span**, and product limits.

### 7.2. Avoid Read-Then-Write Cap Checks

Buggy pseudocode:

~~~text
bucket = getOpenBucket(deviceId)
if bucket.sampleCount < MAX:
    append(bucket, sample)
~~~

Two writers can both read **sampleCount = MAX - 1**, both see "room available," and both append, exceeding the cap. Use conditional atomic updates scoped to the bucket, optimistic locking, or an appropriate bucket-allocation protocol.

Target behavior:

~~~text
appendSample(bucketId, sample):
    append only when:
        sampleCount < maxCount
        AND estimatedSizeAfterAppend <= safeByteBudget
        AND sampleId is not yet in bucket
    update sampleCount/version in the same operation
~~~

This is **pseudocode**; not every database supports size and uniqueness checks like this in a single command. Deduplication may require dedicated key design or a separate dedupe set. Design around your actual DBMS capabilities.

### 7.3. Time-Based Buckets Do Not Solve Every Hotspot

If every sensor emits one sample/second and each sensor has its own bucket, load distributes by **deviceId**. If a single device emits 100,000 samples/second, that device's active bucket still runs hot. You can combine:

~~~text
(deviceId, fiveMinuteBucket, shardNo)
~~~

and spread writes across multiple shards. When reading the last 5 minutes, the system queries all shards and merges. Account for ordering accuracy and fan-out overhead.

### 7.4. Bucket TTL/Retention Needs Clear Rules

If a bucket holds events spanning 23:55 yesterday to 00:05 today, expiring by start date may delete samples early, while expiring only once every sample expires retains older samples longer than intended.

Align bucket boundaries with retention windows, or explicitly design for and document the boundary slack. When data has differing retention policies by type or tenant, avoid mixing items with conflicting deletion rules into the same bucket.

### 7.5. Bucket Metadata Indexing and Statistics

Metadata such as **minTimestamp, maxTimestamp, count, minValue, maxValue** lets queries skip irrelevant buckets:

~~~json
{
  "deviceId": "D-9",
  "bucketStart": "2026-11-14T10:00:00Z",
  "bucketEnd": "2026-11-14T10:05:00Z",
  "count": 300,
  "minTemperature": 23.9,
  "maxTemperature": 24.6,
  "samples": ["..."]
}
~~~

Metadata must stay accurate whenever items are added or removed; if updated asynchronously, queries must not treat it as absolute proof to skip buckets unless the design guarantees safety. Balance bucket size and complexity against scan-skipping gains.

## 8. Case Study: Chat Room Messages

A chat room can live for years and accumulate millions of messages. This is the clearest example of an unbounded array.

### 8.1. Initial Design

~~~json
{
  "roomId": "R-100",
  "name": "Project Team",
  "messages": [
    {"id": "M-1", "senderId": "U-1", "text": "Hi"},
    {"id": "M-2", "senderId": "U-2", "text": "Hello"}
  ]
}
~~~

In a demo, reading all messages in one fetch feels effortless. Over time:

- **messages** grows forever, risking document size limits.
- Every new message touches the same **R-100** document.
- Paginating 50 older messages becomes inefficient at depth.
- Deleting one message or updating per-message status touches a huge array.
- High-traffic rooms become hot documents.

### 8.2. Separating Responsibilities

**Room** stores compact metadata:

~~~json
{
  "roomId": "R-100",
  "name": "Project Team",
  "lastMessageId": "M-200",
  "lastActivityAt": "2026-11-14T08:40:00Z"
}
~~~

**Message** is stored separately:

~~~json
{
  "roomId": "R-100",
  "messageId": "M-200",
  "senderId": "U-1",
  "sentAt": "2026-11-14T08:40:00Z",
  "text": "Updated plan",
  "status": "VISIBLE"
}
~~~

Access paths:

~~~text
RoomById(roomId)

MessagesByRoom:
    filter/partition = roomId
    sort = (sentAt DESC, messageId DESC)
    limit = 50
    cursor = (lastSentAt, lastMessageId)
~~~

If one room becomes extremely hot, time-bucketed partitioning/sharding or dedicated ingest/fan-out mechanisms may be required. If strict per-room message ordering is required, define an authoritative sequencer rather than relying solely on client clocks.

### 8.3. Read Receipts Do Not Necessarily Belong on Message

Suppose 10,000 members track "read up to which message." Embedding every member's read status inside **each message** scales elements with participant count and creates heavy write load.

Instead, a design can use **ReadCursor(roomId, userId, lastReadMessageId)**. When a user reads messages, only their personal cursor updates. Unread counts can use message ordering and an appropriate projection, avoiding per-user state writes on every message.

This illustrates how **the data model depends on the operations it must support**: read status can be modeled as a per-user cursor rather than a member array nested in every message.

### 8.4. The `lastMessage` Field Can Still Run Hot

Even after moving messages to separate documents, every new message might still update **Room.lastMessageId**. In massive rooms, the Room metadata document becomes a hot write target.

Mitigations include:

- Updating the last-message projection asynchronously within acceptable lag.
- Maintaining a separate batched summary.
- Querying the message index for the latest message if latency meets SLOs.

Shrinking document size **does not automatically eliminate all write contention**; inspect every summary field and secondary write path for hotspots.

## 9. Case Study: Customer Order History

A similar mistake is storing all of a customer's orders inside the customer document:

~~~json
{
  "customerId": "C-42",
  "name": "Lan",
  "orders": [
    {"orderId": "O-1", "total": 200000},
    {"orderId": "O-2", "total": 500000}
  ]
}
~~~

Over years of operation, **orders** becomes an unbounded array. Moreover:

- Orders are independent entities with their own state workflows and transactions.
- Multiple services update fulfillment, payments, and refunds.
- History views require pagination and filtering by date or status.
- High-volume buyers generate many orders, turning the customer document into a hotspot.

A better option:

~~~text
CustomerById:
    key = (tenantId, customerId)

OrderById:
    key = (tenantId, orderId)

OrdersByCustomer:
    filter/partition = (tenantId, customerId)
    sort = (createdAt DESC, orderId DESC)
~~~

**OrdersByCustomer** can be an index over canonical orders or a dedicated read model. Depending on the DBMS, a covering index over summary fields can serve list views while fetching full order documents only when the user opens order details.

If the profile UI needs "the 3 most recent orders," you can embed a **recentOrdersPreview capped at 3 items** with a sync/rebuild mechanism. The rule is not that embedding is forbidden, but that **you embed bounded data frequently read together**.

## 10. Design Questions to Answer Before Embedding an Array

Before adding a **comments: []**, **messages: []**, **history: []**, or similar field, answer:

1. **What is the maximum element count?** Enforced by business rules, API, storage, or just a guess?
2. **How large is each element?** Does it hold long text, extensible metadata, media references, or mutable fields?
3. **How fast does the array grow?** Per day, per tenant, for viral items, during traffic peaks?
4. **How many elements does the app read?** All of them at once, or only the 20 latest / paginated slices?
5. **Do individual elements need edits or deletes?** If so, how are element lookups indexed?
6. **How many writers concurrently update the parent document?** Is there contention or hot-key risk?
7. **Does the array need atomicity with parent fields?** If split out, how does correctness change?
8. **What are the costs and limits of array indexes?** Do queries need filtering/sorting on child fields?
9. **What happens as the document approaches max size?** Reject writes, roll over to a new bucket, migrate models, or archive?
10. **Does data require retention, deletion, export, or time-based partitioning?**

If the answer to maximum element count is **"unknown, could grow forever,"** embedding everything inside one document usually needs rethinking.

### 10.1. Workload-Based Decision Table

| Workload | Likely Suitable Design | Why |
|---|---|---|
| Order with at most a few dozen line items | Embed **items** | Read together, updated as one aggregate |
| Post with millions of comments | Separate **Comments** keyed by post + timestamp | Bounds size, enables pagination and independent edits/deletes |
| Post page needing 5 latest comments | Bounded preview embedded + separate comments source | Fast initial read without storing full history |
| Sensor readings queried by time range | Separate documents or size-bounded buckets | Controls element count, retention, and batch reads |
| Active chat room with continuous messages | Separate Message documents, cursor pagination | Avoids hot documents and unbounded arrays |
| Profile with 3 default shipping addresses | Bounded embedded array | Small, shares the profile lifecycle |
| Millions of page views for reporting | Event store/analytics + aggregated summaries | No need to return raw events on transactional APIs |

## 11. Migrating a Growing Array to a New Model

Refactoring from a parent document with a large array to a child collection is more than splitting JSON. Live traffic and new writes demand zero lost items, no duplicates, and accurate counts.

A sound migration plan:

### Phase 1: Define Source Mapping and New Schema

Assign a stable unique key to each legacy item:

~~~text
old:
  Post(postId, comments[])

new:
  Post(postId, metadata, commentCount)
  Comment(postId, commentId, createdAt, authorId, text)
~~~

If legacy items lack **commentId**, define a deterministic ID generation rule so re-running the migration does not create duplicates. Adding **version/schemaVersion** markers where needed tracks which records have been migrated.

### Phase 2: Prepare Compatible Read/Write Paths

Temporarily support both old and new schemas in the application. Designate **one authoritative write destination** at each stage and define how changes propagate. Direct dual-writes to two locations without transactions or durable eventing can drift if one write succeeds and the other fails.

If legacy data must stay updated during transition, use outbox/CDC, change logs, or brief controlled maintenance cutovers where appropriate.

### Phase 3: Re-Runnable Batch Backfill

Read parent documents, extract items, and upsert child documents by unique key. Process in batches so backfill jobs do not starve production traffic. Track checkpoints, versions, or cursors.

~~~text
for each parent document:
    for each child in parent.children:
        upsert child by stableChildId
    mark backfill progress
~~~

This pseudocode emphasizes **idempotent upserts** and progress tracking. If source data continues changing, coordinate snapshot backfills with change capture or a cutover phase so items written mid-job are not missed.

### Phase 4: Reconcile Before Cutover

Verify:

- Element count per parent vs. child document count.
- Uniqueness of IDs with zero duplicates.
- Critical fields such as text, authorId, and createdAt.
- Top-20 newest query results before and after.
- Records added, edited, or deleted while the backfill ran.

For fields like **commentCount** or previews, plan to recompute them from the authoritative source rather than carrying over potentially skewed values.

### Phase 5: Switch Reads and Stop Writing the Old Schema

Switch comment reads to the child collection while monitoring p95/p99 latency, pagination bugs, missing/duplicate items, and consistency. Remove the old array only once no readers or writers depend on it, backups/rollback plans are verified, and deletion policies permit.

### Phase 6: Clean Up Data and Re-Evaluate Indexes

Removing the legacy array from parent documents can shrink document sizes dramatically, though modifying documents near size limits must be tested against your engine's update mechanics. Afterward, tune indexes, backups, retention rules, and monitoring dashboards. Copies may still exist in backups and analytical stores; manage them under your data lifecycle policy.

## 12. Monitoring: Catching Risks Before Production Breaks

Any design using embedded arrays should be tracked with growth-correlated metrics:

| Metric | Meaning |
|---|---|
| Document size p50/p95/p99/max | Reveals overall growth and records nearing limits |
| Array length p50/p95/p99/max | Spots outlier entities |
| Daily byte growth by record group | Estimates remaining headroom |
| Append/update latency p95/p99 | Catches rising write costs |
| Document/partition hot keys | Detects contention and throttling |
| Index size / entries / write amplification | Tracks array indexing overhead |
| Bytes read vs. useful bytes returned | Detects over-reading when only a few elements are needed |
| Document-too-large / validation errors | Signals hard technical limits have been breached |
| Retry/conflict rate | Reveals write contention on parents or buckets |
| Projection lag / reconciliation mismatch | Catches stale or incomplete derived copies |

For intentionally bounded arrays, track **cap-hit counts**, rejected appends, and abnormally large records. Monitoring only averages hides viral posts or hot chat rooms breaching limits even while collection averages look tiny.

### 12.1. Protective Guardrails at Application and Data Layers

A resilient system puts layered guardrails in place:

- **Per-element payload limits:** e.g., comment length, payload size, max custom fields.
- **Array length caps:** enforced safely under concurrent writes.
- **Size budgets:** set well below hard DB limits based on measurements.
- **Rollover mechanisms:** open a new bucket or transition to a child collection when nearing thresholds.
- **Clear rejection semantics:** when writes are rejected, return actionable errors without leaving partial side effects.
- **Growth and hot-key alerts:** surface trends before users feel impact.

Enforcing limits in a single API is insufficient if batch imports, background jobs, or multiple services write directly. All write paths must share the same rules or be guarded at the storage layer.

## 13. Common Misconceptions

### "Document NoSQL is flexible, so an array can hold any number of elements"

Schema flexibility does not remove size, index, or performance limits. An array can grow until a valid business write is rejected by the database.

### "Each item is tiny, so a million items is still safe"

Total size equals the sum of all items, metadata, and the rest of the document. Even items of a few hundred bytes push a document to tens or hundreds of megabytes at high counts.

### "Using projections or array slicing solves large arrays"

Projection trims network responses, but does not reduce stored element counts, growth risks, write contention, or index overhead. Evaluate write paths and storage limits too.

### "Single-document atomic updates let everyone append without limit"

Atomicity protects an individual operation within its scope; it does not make documents infinite or eliminate hot-key contention. Concurrent writers still contend on the same record.

### "Splitting items into a separate collection means no consistency worries"

Whenever the parent retains counts, previews, lastActivity, or summaries, data is replicated across documents. You need transactions or asynchronous updates with idempotency and reconciliation.

### "Daily buckets guarantee every bucket stays small"

A single day on a hot tenant or device can produce a million events. Cap buckets by bytes or element count, optionally combined with time windows.

### "Storing each message as its own document eliminates hotspots"

If all messages still share a single hot partition key, or every message updates `Room.lastMessageId`, hot partitions or hot documents remain. Measure and tune secondary write paths too.

### "Displaying total comments requires updating the count synchronously inside every comment write"

Not necessarily. Counts can be projections maintained from the authoritative source with a defined latency SLA and reconciliation. Only when strict immediate consistency is required must writes/transactions enforce it synchronously.

## 14. Decision Checklist and Best Practices

Before embedding a nested array in a document, walk through these steps:

1. **Document access patterns:** which screens read the parent, do they read all children, and do they paginate/filter/sort?
2. **Determine cardinality:** max, average, and p99 child counts; growth rate and peaks for hot parents.
3. **Estimate storage size:** bytes per item, overhead, growth rate, and safe budget below product limits.
4. **Analyze write patterns:** how many writers update the same document, and must individual items be edited or deleted?
5. **Define atomicity boundaries:** must children update atomically with the parent, or can counts/previews lag?
6. **Compare models:** bounded embedding, child collection, buckets, previews, summaries—accounting for read/write amplification.
7. **Design keys, indexes, and cursors:** especially for ordered lists and high-load parents.
8. **Verify product constraints:** document limits, nesting depth, array indexing, atomic updates, transactions, and replication.
9. **Load-test with realistic skew:** simulate viral posts, busy chat rooms, hot tenants, near-limit documents, concurrent writers, and deep pagination.
10. **Prepare migration and monitoring:** know when to split models and how to reconcile before/after cutover.

An architecture decision record can follow a template like:

~~~text
Entity: BlogPost
Nested array: recentCommentsPreview
Hard business cap: 5 comments
Source of truth: Comments collection
Read path: PostById for page preview; CommentsByPost for full list
Write path: Insert comment then update preview asynchronously
Consistency: Preview may lag by a documented short interval
Index: (tenantId, postId, createdAt DESC, commentId DESC)
Hot key handling: Keep preview updates out of the critical write path
Monitoring: Post size, comment write p99, projection lag, mismatches
~~~

This template illustrates the thought process only. Acceptable lag, caps, indexes, and hot-key mitigations must come from your actual workload rather than being copied verbatim across projects.

## 15. Practice Exercises

### Exercise 1 — Product Reviews Array

A product document holds a **reviews** array; a top-selling product receives 2,000 new reviews per day, averaging 400 bytes each. The product page shows only the 10 newest reviews, and users can filter by star rating.

Tasks:

1. Estimate the array payload after 30 and 365 days, ignoring overhead.
2. Explain why growth poses risks well before hitting a hard document limit.
3. Design a separate reviews collection and index paths to fetch the 10 newest reviews or filter by star rating.
4. Propose a **ratingSummary** structure and how to keep the average rating accurate when a review is edited or deleted.

### Exercise 2 — Sensor Telemetry

A sensor sends 120 samples/minute. The team wants to embed all daily samples into one document. Each sample averages 160 bytes.

Tasks:

1. Calculate samples/day and payload bytes/day.
2. Analyze 5-minute buckets, 1-hour buckets, and 500-sample-max buckets.
3. Explain how to handle multiple workers writing concurrently to the same bucket.
4. Design a 90-day retention policy and analyze whether deleting buckets affects samples near time boundaries.

### Exercise 3 — High-Traffic Chat Room

A chat room has 50,000 members and 100 messages/second. The team wants to store **messages[]** and **readByUsers[]** inside the Room document.

Tasks:

1. Analyze how the two arrays grow along different dimensions.
2. Propose a Message collection and per-user ReadCursor design.
3. Design a paginated API fetching 50 older messages using a stable cursor.
4. Explain why separating Message alone while still updating Room on every message can leave a hotspot.

### Exercise 4 — Live Traffic Data Migration

The system already has millions of Post documents containing **comments[]**, with new comments arriving daily. Migrate to a separate Comments collection without losing or duplicating comments.

Tasks:

1. Propose a stable comment key so the backfill can run multiple times safely.
2. Plan how new comments arriving during migration stay synchronized.
3. Describe how to verify counts, IDs, and ordering before cutover.
4. Explain the risks of dual-writing directly to both collections without transactions or an outbox.

### Exercise 5 — Embedding vs. Splitting Choices

Given four relationships:

- Customer → 3 default addresses.
- Order → 15 line items.
- Article → 2 million comments.
- User → 5-year login history.

Choose embedding, splitting, bucketing, or summaries for each; justify based on **element count bounds, query patterns, concurrent updates, retention, and operational cost**.

---

**Conclusion:** Nested arrays are a powerful tool when child data is **small, upper-bounded, and routinely read/updated alongside the parent document**. When elements grow unboundedly, that model risks hitting size limits, expensive reads/writes, bloated indexes, and contention on a hot record. The solution is not necessarily abandoning embedding altogether: keep **bounded** data inside the document, split large histories into child documents or size-controlled buckets, and replicate previews/summaries only with explicit consistency controls. Base the final decision on workload, measured sizes, atomicity boundaries, and the limits of your chosen database.
