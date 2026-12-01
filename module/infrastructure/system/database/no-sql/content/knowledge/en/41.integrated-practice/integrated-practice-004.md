# Comparing Embedding, Referencing, and Storing Relationships by Access Pattern

When designing a NoSQL database, one seemingly simple decision impacts performance, data size, and correctness: **should you embed child objects inside the parent document, store them as separate documents and reference them, or represent the relationship as a dedicated relationship/edge record?** There is no universal answer for every application. A listing detail page needs amenities and a few photos in the same read, whereas a moderation screen must search tens of thousands of reviews by date, author, and status. Both relate to a listing, yet their **access and mutation patterns** are completely different.

In the **Integrated Practice** chapter of the **Database No SQL** module, this lesson uses a room-rental platform to practice *access-pattern-driven* modeling. We will compare **embedding**, **referencing**, and **relationship/edge records**, accounting for cardinality, size, lifecycle, data ownership, read/write frequency, atomicity, bidirectional queries, indexes, cost, and consistency. Examples cover MongoDB, DynamoDB, Cassandra, graph databases, and Java 17, concluding with testing, model migration workflows, and hands-on exercises.

> **Core principle:** **Embed small, bounded data that is routinely read and written together; reference entities with independent lifecycles or queries; store relationships separately when links carry attributes, need bidirectional queries, or grow independently.** All three can coexist in one system as long as authoritative sources and synchronization workflows are clearly defined.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Gather **read/write access patterns** before selecting a model.
2. Distinguish embedding, referencing, edge records, and materialized projections.
3. Identify 1–1, 1–few, 1–many, and many–many relationships by real-world cardinality.
4. Evaluate **growth rates**, not merely current child counts.
5. Define aggregate/atomicity boundaries and data ownership.
6. Design listing details, review pagination, my bookings, favorites, and payment reconciliation.
7. Eliminate N+1 queries without embedding everything.
8. Estimate bytes read, round trips, hot-key contention, and write amplification.
9. Apply typical access primitives in MongoDB, DynamoDB, Cassandra, and graph stores.
10. Write tests, reconciliation checks, and migration plans when access patterns change.

## 2. Running scenario: room-rental application

Business entities:

| Entity | Example | Characteristics |
| --- | --- | --- |
| Tenant | T1 | Customer isolation boundary |
| User/Host | U101 | Has owner, profile, and permissions |
| Listing | L101 | Title, location, amenities, photos |
| Room/Unit | R101 | Bookable unit |
| Review | V101 | Rating, text, author |
| Booking | B101 | Guest, stay dates, status |
| Payment | PAY101 | Capture/refund/ledger |
| Favorite | U101 likes L101 | Relationship between user and listing |
| Availability | R101 + date | Inventory and holds |

Conceptual diagram:

~~~text
Tenant
  |---- Users ---------------------------+
  |       |                              |
  |       +---- Favorites ---- Listings  |
  |                             |        |
  +---- Listings ---- Rooms      +-- Photos
           |          |
           |          +-- Availability
           +-- Reviews
           +-- Bookings ---- Payments
~~~

This diagram **does not dictate storage placement yet**. An association in the domain model can become an embedded field, a reference ID, an edge record, a query-specific table, or a derived projection.

## 3. Start from operations, not database brand names

List the actual questions the application asks:

1. Find 20 listings matching city, stay dates, price range, and amenities.
2. View one listing with title, description, amenities, a few photos, and average review score.
3. Paginate reviews, 20 newest comments per page.
4. Host edits title, photos, or amenities.
5. Guest confirms a booking for an available room.
6. Guest views their booking history sorted by date.
7. Host views bookings for a listing.
8. Guest adds/removes a favorite; views their favorites list.
9. Count favorites or look up listing management relationships.
10. Reconcile payments/refunds by transaction ID.

Looking only at Listing–Review and asking “embed or reference?” misses half of the real requirement: **reading reviews separately, ordered, and paginated**.

## 4. Parameterized access pattern table

This is an **assumed workload for practice**, not a benchmark:

| Code | Operation | Calls/day | Output | Characteristics |
| --- | --- | ---: | --- | --- |
| Q1 | Search listings | 30,000 | 20–50 cards | Filters, sort, search index |
| Q2 | Listing detail | 80,000 | 1 listing + metadata | Few round trips |
| Q3 | Review page | 15,000 | 20 reviews | Ordered pagination |
| Q4 | Update listing | 300 | Single aggregate | Owner/version |
| Q5 | Create booking | 8,000 | Booking + allocation | Zero oversell |
| Q6 | My bookings | 25,000 | 10–30 bookings | Sorted by time |
| Q7 | Host bookings | 4,000 | 20–50 bookings | Reverse lookup by listing |
| Q8 | Add/remove favorite | 12,000 | One relationship | Idempotent, unique |
| Q9 | My favorites | 18,000 | 20–50 listings | Avoid N+1 |
| Q10 | Payment reconciliation | 1,000 | Payment ledger | High correctness |

Beyond frequency, gather numbers for:

- Input keys, filters, sorts, cursors, and output fields.
- Latency SLOs and peak QPS.
- Average **and p95/p99** cardinality.
- Child growth rate per day/month/year.
- Read/write ratio and concurrent writes on the same key.
- Frequency of bidirectional relationship traversal.
- Transaction, freshness, retention, and security requirements.

**Models optimize for the weighted workload**, not one rare query tuned at all costs.

## 5. Three fundamental storage options

### Embedding

Place related data inside one document/item:

~~~json
{
  "listingId": "L101",
  "title": "Downtown Studio",
  "amenities": ["WIFI", "AIRCON", "KITCHEN"]
}
~~~

### Referencing

Store objects separately and link by identity:

~~~json
{
  "bookingId": "B101",
  "listingId": "L101",
  "customerId": "U101"
}
~~~

### Relationship/edge record

Store the link itself as data with its own identity:

~~~json
{
  "tenantId": "T1",
  "userId": "U101",
  "listingId": "L101",
  "kind": "FAVORITED",
  "createdAt": "2026-11-14T03:00:00Z"
}
~~~

An edge record can live in a document, key-value, or wide-column store, or as a native edge in a property graph. **Many-to-many does not automatically require a graph database.**

## 6. All three can be combined

~~~text
Listing document
  |-- title, address, amenities[]          [embedded]
  |-- photoPreview[]                       [embedded/bounded]
  |-- reviewSummary {count,avg}            [derived]
  |-- hostId                               [reference]
  |
  +-- Review documents by listingId        [reference]
  +-- Booking documents by listingId       [reference]
  +-- Favorite edge records                [relationship]
  +-- Search index                         [derived projection]
~~~

Crucially: **`reviewSummary` is duplicated for reads**—it does not replace authoritative review records. Booking-time price snapshots may be embedded yet **intentionally never updated** when listing prices change.

## 7. When is embedding a good choice?

Signals:

- Element count is small and **genuinely bounded**.
- Parent and child are usually read together.
- Shared owner and lifecycle.
- Fields need atomic updates within one document.
- Children are rarely queried or searched independently.
- Children are not referenced across multiple parents.
- Data size, update rate, and index overhead stay controllable.

Examples: amenities, a few photo previews, contact preferences, or a price snapshot at booking time.

### Embedding also has tradeoffs

Large documents increase write contention, index maintenance, replication, backup, and transfer costs. Query projections can trim returned payload, while backend I/O still depends on the storage engine. **More embedding does not automatically mean faster.**

## 8. When is referencing better?

Prefer separating when:

- Children grow without bound.
- Children have distinct lifecycles, owners, retention, or ACLs.
- Children need independent filtering, sorting, and pagination.
- Multiple parents reference the same child.
- Frequent child writes would make the parent a hot document.
- Children must outlive parent status changes.
- Many queries originate from the child side.

Examples: reviews, bookings, payments, and event histories.

### Constraints to address

Referencing can introduce N+1 reads, require secondary indexes or lookups/joins, and lacks automatic referential integrity. Define transaction, validation, or CDC workflows whenever multiple records must stay synchronized.

## 9. When should relationships be stored separately?

When the relationship:

- Needs its own identity to prevent duplicates.
- Carries attributes like timestamp, role, source, or validity window.
- Has independent create/revoke lifecycles.
- Is queried from **both ends**.
- Has many-to-many cardinality.
- Requires dedicated auditing or authorization.

Example:

~~~text
User U101
   |
   +-- FAVORITED since 2026-11-14 --> Listing L101
   |
   +-- MANAGES role=EDITOR -------> Listing L202
~~~

Storing only an array of user IDs inside a listing makes `since`, `role`, `revokedAt`, uniqueness, and reverse queries awkward.

## 10. 1–1 relationships do not always require embedding

Example User and Settings:

~~~json
{
  "userId": "U101",
  "settings": {
    "locale": "vi-VN",
    "currency": "VND",
    "notifications": true
  }
}
~~~

Embedding works well when settings are small, share ownership, and are usually read alongside the profile.

Separating settings makes sense when:

- Another service exclusively updates settings.
- Settings have different access controls or retention than profile PII.
- Settings are large or written very frequently.
- Profile read paths rarely need settings.
- Independent writers create contention.

**1–1 cardinality is only a hint, not an unbreakable rule.**

## 11. 1–few relationships: amenities

A listing has at most a few dozen amenities:

~~~json
{
  "listingId": "L101",
  "amenities": [
    {"code": "WIFI", "included": true},
    {"code": "AIRCON", "included": true},
    {"code": "KITCHEN", "included": false}
  ]
}
~~~

The detail page almost always displays amenities. Embedding supports a single read and allows updating the whole configuration in one atomic document operation.

When the product adds “find all listings with WIFI,” that **does not automatically force extracting amenities**: document and search engines can index array/nested fields. However, if amenities gain taxonomies, translations, versions, legal standards, or separate owners, keep an authoritative `AmenityDefinition` and store codes/references on the listing.

## 12. Unbounded 1–many relationships: reviews

A listing can accumulate tens of thousands of reviews:

~~~json
{
  "listingId": "L101",
  "reviews": [
    {"reviewId": "V101", "rating": 5, "text": "..."},
    {"reviewId": "V102", "rating": 4, "text": "..."}
  ]
}
~~~

Embedding all reviews creates risks:

- Documents bloat and can breach item/document limits.
- Every new review mutates a hot parent document.
- Pagination, moderation, and filtering by rating/author become difficult.
- Nested-array indexes can grow huge.
- Replication, backups, concurrency, and migrations get expensive.

### Alternative model

~~~text
Listings:
  L101 {title, amenities, reviewSummary}

Reviews:
  V101 {listingId:L101, authorId:U201, rating:5, text:...}
  V102 {listingId:L101, authorId:U202, rating:4, text:...}
~~~

The detail page reads a small summary, while the reviews endpoint paginates independently.

## 13. Review summary is a projection

Example:

~~~json
{
  "listingId": "L101",
  "reviewSummary": {
    "count": 103,
    "ratingSum": 462,
    "average": 4.4854368932,
    "sourceVersion": 221
  }
}
~~~

Invariants:

\[
reviewCount=|\{r:r.listingId=L101 \land r.active\}|
\]

\[
ratingSum=\sum_{r\in ActiveReviews(L101)}r.rating
\]

If the summary updates asynchronously via CDC or outbox, define a freshness SLO and run reconciliation checks. Never treat `reviewSummary` as authoritative for moderation or restoring deleted reviews.

## 14. Photos: embed previews, never embed arbitrary binaries

A listing page needs a few preview photos, while full images can be heavy:

~~~json
{
  "listingId": "L101",
  "photoPreview": [
    {
      "photoId": "P1",
      "url": "https://cdn.example.test/p1.jpg",
      "order": 1
    }
  ]
}
~~~

Options:

- Embed a bounded set of preview metadata.
- Store complete photo metadata in a dedicated collection if needed.
- Store large binaries in object storage and serve via CDN.

Handle signed URLs/permissions, upload failures, orphaned objects, and deletion lifecycles. Object storage **does not automatically share a transaction** with the listing document.

## 15. Bookings: entities with an independent lifecycle

Never embed all bookings inside a listing:

- Booking counts grow over time.
- Guests query by user; hosts query by listing.
- Bookings update, cancel, and refund independently.
- Bookings must persist even after a listing is deactivated.
- Bookings have different audit and retention rules than listings.

~~~json
{
  "tenantId": "T1",
  "bookingId": "B101",
  "customerId": "U101",
  "listingId": "L101",
  "roomId": "R101",
  "checkIn": "2026-11-20",
  "checkOut": "2026-11-24",
  "status": "CONFIRMED",
  "version": 4
}
~~~

A booking references entity IDs while also **embedding immutable snapshots** from the listing or pricing policy.

## 16. Why does a booking need a price snapshot?

If a historical booking referenced the listing's *current price*, a host editing the nightly rate would alter past guest invoices.

~~~json
{
  "bookingId": "B101",
  "listingId": "L101",
  "priceSnapshot": {
    "nightlyAmountMinor": 800000,
    "nights": 4,
    "currency": "VND",
    "policyVersion": "policy-2026-11"
  }
}
~~~

This is **point-in-time business embedding**, not a current projection. It must not update when listing prices change. Refunds and adjustments require ledger/correction entries rather than mutating history blindly.

**Fields sharing the same name like title or price can have different semantics across an authoritative source, a current projection, and a historical snapshot.**

## 17. Payments and ledgers should be owned separately

Payments involve:

- Provider intent/transaction IDs.
- Capture, refund, and chargeback events.
- Amounts and currencies requiring exact decimal precision.
- Separate idempotency keys, auditing, and retention.
- Multiple payment actions per booking.

A booking can reference `paymentIntentId` and cache a `paymentStatusSnapshot` for display, while the payment ledger and provider integration retain clear authority. Never embed all payment events inside a booking just to skip a lookup when the ledger needs independent queries, reconciliation, security, and lifecycle management.

**A `PAID` status on a booking does not by itself prove the payment provider captured funds exactly once.**

## 18. Favorites: edges with a composite business key

Each user–listing pair has one relationship:

\[
FavoriteKey=(tenantId,userId,listingId)
\]

~~~json
{
  "tenantId": "T1",
  "userId": "U101",
  "listingId": "L101",
  "createdAt": "2026-11-14T03:00:00Z"
}
~~~

Queries to support:

1. Has user U101 favorited L101?
2. All favorites of U101 sorted by `createdAt` desc?
3. How many users favorited L101?
4. User unfavorites and re-favorites: which timestamp is current?

An edge record with a unique key or conditional insert prevents duplicates on retries. For reverse queries, add an index or derived view; enforce authorization before exposing user lists.

## 19. Never use an unbounded ID array as a catch-all relationship

Example:

~~~json
{
  "userId": "U101",
  "favoriteListingIds": ["L101", "L102", "L103"]
}
~~~

An embedded array works only with a **strict small hard cap**, user-only queries, and low update rates. If favorites can grow without bound:

- The user document becomes a hot key.
- Concurrent adds/removes contend on the same record.
- Attaching metadata or audit fields is awkward.
- Reverse listing→users queries are not naturally optimized.
- Document size grows continuously.

If the product lifts a 20-item cap to unlimited, re-evaluate the model instead of stretching an uncontrolled embedded array.

## 20. Relationships with attributes and authorization

A user managing a listing:

~~~json
{
  "tenantId": "T1",
  "listingId": "L101",
  "userId": "U301",
  "role": "EDITOR",
  "grantedBy": "U100",
  "effectiveFrom": "2026-11-01T00:00:00Z",
  "revokedAt": null
}
~~~

This is more than a link between two IDs: it carries owner, role, audit trail, and validity window. An edge/membership record is far cleaner than a `managerIds` array.

For critical authorization checks, never grant permissions from a potentially stale projection; use authoritative reads with appropriate consistency per policy.

## 21. Aggregates and atomicity boundaries

An aggregate groups data that must uphold strict invariants within a supported transaction or operation boundary.

~~~text
Listing aggregate:
  title, amenities, current metadata

Booking aggregate:
  booking state, price snapshot

Inventory authority:
  room/date allocations

Payment aggregate:
  intent/capture/refund ledger
~~~

Embedding fields in **one document** allows atomic updates per database guarantees. However, if creating a booking must update inventory and the booking **across two documents or stores**, single-document atomicity does not cover both. Use an appropriately scoped transaction or a state machine with conditional reservations and compensation.

**A Java method invoking two consecutive DB API calls does not turn them into a transaction.**

## 22. Embedding does not prevent lost updates automatically

Schedule:

~~~text
Host reads listing version=7
Admin reads listing version=7
Host updates amenities
Admin blindly replaces full listing from old snapshot
~~~

The new amenities can be overwritten even though each replace command is atomic.

Safeguards:

- Patch targeted fields rather than replacing whole documents when appropriate.
- Optimistic concurrency: `WHERE version=expected`.
- On CAS conflicts, re-read and re-evaluate.
- Separate write ownership by owner/aggregate.
- Avoid funneling unrelated writers onto the same hot document.

Embedding provides **operation locality**, not automatic concurrency safety.

## 23. N+1 queries when referencing

A favorites screen displays 20 listings:

~~~text
1 request: list favorite edges for user
20 requests: fetch each listing by ID

Total = 21 logical requests
~~~

This is N+1. Solutions include:

- Batch-get the 20 listing IDs.
- Engine-supported lookup/join with proper indexes.
- A denormalized favorite display projection.
- Caching titles/previews with versioned invalidation policies.

**Referencing does not force N+1 when the data access layer is designed properly.** Never embed unboundedly just to patch a naive query loop.

## 24. Reading unnecessary bytes

Assumptions:

~~~text
Listing core:        2 KiB
Amenities:           0.5 KiB
Photo previews:      1 KiB
All reviews:       200 KiB
Booking history:   50 KiB
~~~

The detail page needs only listing core + amenities + previews + review summary. If everything is embedded together, the logical document balloons to ~253.5 KiB; a bounded model needs ~3.5 KiB plus a tiny summary.

Query-level projections reduce wire payload, while storage, index, and backend read costs depend on the database engine. The sound conclusion is **avoid unbounded document growth when read paths only need a small slice**.

## 25. Writing multiple copies: write amplification

A title may exist in:

~~~text
Listing authority title
Search index title
Favorite display projection title
Host dashboard projection title
Booking-time title snapshot
~~~

When the title changes:

- The authoritative listing must update.
- Current read projections must catch up per freshness contract.
- **Booking-time snapshots must not change**, because they capture historical state.

Roughly:

\[
TotalLogicalWrites = AuthorityWrite + ProjectionWrites
\]

The actual multiplier also includes retries, index maintenance, event fan-out, and batching. Denormalization **trades fewer read hops for extra writes and synchronization responsibility**.

## 26. Estimating size and growth

If each review averages 1 KiB:

| Review count | Logical review storage |
| ---: | ---: |
| 10 | ~10 KiB |
| 1,000 | ~1 MiB |
| 10,000 | ~10 MiB |
| 100,000 | ~100 MiB |

MongoDB's standard BSON document limit is 16 MiB; DynamoDB's standard item limit is 400 KB. Verify exact limits for your product and deployment, before even counting field-name and index overhead.

In Cassandra/wide-column engines, a partition holds many rows, yet oversized or hot partitions still create operational risk. No single size threshold is safe across every cluster.

### Growth projection

\[
ProjectedChildren = CurrentChildren + DailyGrowth \times Days
\]

Examine p95/p99 and outliers, not just averages. Just because a new listing has 2 reviews today does not mean all listings stay small forever.

## 27. Hot keys and hot partitions

A popular listing can receive 1,000 reviews/minute and 10,000 favorite actions/minute. Appending every event directly onto `Listing:L101` causes:

- Contention and retries.
- Write throughput bottlenecks.
- Document and index update overhead.
- Replication lag on the hot item.
- Difficult TTL and deletion cleanup.

Mitigations include:

- Extracting child/edge records.
- Asynchronous summary/aggregate counters with reconciliation.
- Sharded counters when domain semantics allow.
- Time/hash bucketing aligned with access patterns.
- Strong single-authority or escrow protocols for hard-capped inventory.

**Scaling writes must never downgrade a no-double-booking guarantee into best-effort.**

## 28. Defining exact index and query paths

Review record:

~~~json
{
  "tenantId": "T1",
  "reviewId": "V101",
  "listingId": "L101",
  "authorId": "U201",
  "rating": 5,
  "createdAt": "2026-11-14T03:00:00Z",
  "status": "PUBLISHED"
}
~~~

Query:

~~~text
WHERE tenantId=T1 AND listingId=L101
      AND status=PUBLISHED
ORDER BY createdAt DESC
LIMIT 20
~~~

A matching compound index serves these filters and sort cleanly in a document store. If moderation needs to query by author, that is a **separate access pattern** requiring its own index or table. Never treat extra indexes as free: they consume RAM/disk and add write amplification.

## 29. MongoDB: embedding listing metadata

~~~javascript
db.listings.insertOne({
  _id: "L101",
  tenantId: "T1",
  title: "Downtown Studio",
  hostId: "U100",
  amenities: ["WIFI", "AIRCON"],
  photoPreview: [
    {id: "P1", order: 1, url: "https://cdn.example.test/p1.jpg"}
  ],
  reviewSummary: {count: 0, ratingSum: 0},
  version: 1
});
~~~

Detail read:

~~~javascript
db.listings.findOne(
  {_id: "L101", tenantId: "T1"},
  {title: 1, amenities: 1, photoPreview: 1,
   reviewSummary: 1}
);
~~~

Version-guarded update:

~~~javascript
db.listings.updateOne(
  {_id: "L101", tenantId: "T1", version: 1},
  {
    $set: {amenities: ["WIFI", "AIRCON", "KITCHEN"]},
    $inc: {version: 1}
  }
);
~~~

MongoDB single-document atomicity does not cover the `reviews` or `bookings` collections. Version guards work only when **every writer follows the protocol**.

## 30. MongoDB: referencing reviews and paginating

~~~javascript
db.reviews.insertOne({
  _id: "V101",
  tenantId: "T1",
  listingId: "L101",
  authorId: "U201",
  rating: 5,
  text: "Very clean",
  status: "PUBLISHED",
  createdAt: ISODate("2026-11-14T03:00:00Z")
});
~~~

Index and query:

~~~javascript
db.reviews.createIndex({
  tenantId: 1, listingId: 1, status: 1,
  createdAt: -1, _id: -1
});

db.reviews.find({
  tenantId: "T1",
  listingId: "L101",
  status: "PUBLISHED"
}).sort({createdAt: -1, _id: -1}).limit(20);
~~~

The goal is fetching one page rather than loading 100,000 reviews into the JVM and slicing 20 items. For deep pages, use keyset/cursor pagination and verify index plans with `explain()` on representative data.

## 31. MongoDB: `$lookup` only when genuinely needed

My-bookings screen wants the listing's current title:

~~~javascript
db.bookings.aggregate([
  {$match: {tenantId: "T1", customerId: "U101"}},
  {$sort: {createdAt: -1}},
  {$limit: 20},
  {$lookup: {
    from: "listings",
    localField: "listingId",
    foreignField: "_id",
    as: "listing"
  }},
  {$project: {
    bookingId: 1, status: 1, priceSnapshot: 1,
    "listing.title": 1
  }}
]);
~~~

Tradeoffs:

- `$lookup` supports server-side joins, while cost depends on indexes, cardinality, sharded topology, and version.
- Placing `$limit` before `$lookup` shrinks the number of joined documents.
- Current title differs from the **booking-time snapshot**.
- For tenant-scoped IDs, enforce uniqueness and authorization filters on both sides.
- Batch-gets or denormalized display projections may fit better on very hot paths.

Never claim “NoSQL cannot join”—and never assume joins are cheap everywhere.

## 32. MongoDB: favorite edges

~~~javascript
db.favorites.insertOne({
  _id: "T1#U101#L101",
  tenantId: "T1",
  userId: "U101",
  listingId: "L101",
  createdAt: ISODate("2026-11-14T03:00:00Z")
});

db.favorites.createIndex({
  tenantId: 1, userId: 1, createdAt: -1
});

db.favorites.createIndex({
  tenantId: 1, listingId: 1
});
~~~

A composite identity prevents duplicates on retried favorite requests. If using a unique index instead of a deterministic `_id`, include all three fields `(tenantId,userId,listingId)`. Reverse queries for analytics or permissions must enforce authorization, not just query speed.

## 33. DynamoDB: single-table does not mean single-document

A single-table design holds multiple item types:

| Entity | PK | SK | Read path |
| --- | --- | --- | --- |
| Listing | `LISTING#L101` | `META` | Detail |
| Photo | `LISTING#L101` | `PHOTO#P1` | Photos |
| Review | `LISTING#L101` | `REVIEW#20261114#V101` | Review page |
| Favorite | `USER#U101` | `FAV#L101` | User favorites |
| Booking | `BOOKING#B101` | `META` | Booking by ID |
| Availability | `ROOM#R101` | `DATE#20261120` | Room/date |

These key prefixes illustrate the pattern. Multiple items sharing a `PK` can be fetched via `Query` over sort keys, yet they **do not automatically form one atomic item**. Never confuse table colocation with multi-record transactions.

### Things to verify

- Item size limits and `Query` pagination.
- Hot partition-key throughput.
- Conditional writes and transaction scope.
- GSI propagation and eventual reads.
- `BatchGet` limits and unprocessed keys.
- Complete tenant/business identity.

## 34. DynamoDB: reverse queries via GSI

Favorite base item:

~~~text
PK=USER#U101
SK=FAV#L101

GSI1PK=LISTING#L101
GSI1SK=USER#U101
~~~

The base table serves user favorite queries; the GSI serves queries by listing. GSIs incur write, compute, and storage costs and update eventually. When enforcing favorite uniqueness, evaluate conditions on the **stable base item identity**, never a potentially stale GSI read.

If a tenant has millions of favorites, evaluate skew/hot keys and how aggregate counts are maintained.

## 35. Cassandra: modeling by partition key and query

Example reviews-by-listing table:

~~~sql
CREATE TABLE reviews_by_listing (
  tenant_id text,
  listing_id text,
  created_at timestamp,
  review_id text,
  author_id text,
  rating int,
  content text,
  PRIMARY KEY ((tenant_id, listing_id), created_at, review_id)
) WITH CLUSTERING ORDER BY
      (created_at DESC, review_id ASC);
~~~

Query:

~~~sql
SELECT review_id, rating, content, created_at
FROM reviews_by_listing
WHERE tenant_id = 'T1'
  AND listing_id = 'L101'
LIMIT 20;
~~~

A huge listing may need an additional month or hash bucket in its partition key depending on traffic. Cassandra is not a general-purpose join engine; to support `reviews_by_author`, add a table for that access pattern and sync via workflows, versioning, or CDC. **Multiple denormalized tables do not commit atomically like a multi-partition SQL transaction.**

## 36. Graph databases: when traversal is the primary query

A property graph:

~~~text
(:User U101)-[:FAVORITED {since:...}]->(:Listing L101)
(:User U301)-[:MANAGES {role:"EDITOR"}]->(:Listing L101)
(:User U101)-[:FOLLOWS]->(:User U301)
~~~

Cypher:

~~~cypher
MATCH (u:User {tenantId: 'T1', id: 'U101'})
      -[:FAVORITED]->(l:Listing)
RETURN l.id, l.title
ORDER BY l.title
LIMIT 20;
~~~

Native graph databases excel when use cases require multi-hop traversals: recommendations, fraud rings, transitive permissions, or pathfinding. However, a simple user–listing favorite link can easily live as an edge document in a key-value or document store. **Choose a graph database for traversal workloads, not merely because an ERD has lines.**

## 37. Search and Redis: derived stores

A search projection might contain:

~~~json
{
  "listingId": "L101",
  "city": "Ho Chi Minh City",
  "amenityCodes": ["WIFI", "AIRCON"],
  "minPriceMinor": 800000,
  "ratingAvg": 4.6
}
~~~

Redis can cache a listing summary or favorite count. These stores are typically **derived from authoritative sources**:

~~~text
Listing/Review Authority
  → Outbox/CDC
  → Search, Redis, favorite display projection
~~~

Every projection needs:

- Allowed field mappings.
- Source versions and idempotent consumers.
- Freshness SLOs.
- Delete propagation and TTLs.
- Rebuild and reconciliation mechanisms.
- Out-of-order and retry handling.

Never treat a cache or search index as booking or payment authority unless explicitly architected for that role.

## 38. Decision matrix

| Criterion | Embedding | Referencing | Edge record |
| --- | --- | --- | --- |
| Parent+child always read together | Strong fit | Needs lookup/batch | Usually needs traversal |
| Unbounded child growth | Risky | Strong fit | Strong fit |
| Child has independent lifecycle | Awkward | Strong fit | Strong fit if link has lifecycle |
| Child shared by many parents | Redundant copies | Strong fit | Strong fit |
| Bidirectional queries | Difficult | Reverse index needed | Natural via endpoints/indexes |
| Atomic parent+child writes | Possible within one doc | Depends on txns | Depends on txns |
| Parent hot-key contention | High risk | Easier to isolate load | Easier to isolate load |
| Child pagination | Poor for large arrays | Strong fit | Strong fit with proper index |
| Independent ACL/retention | Harder | Strong fit | Strong fit |
| N+1 risk | Low | Yes without batching | Yes if traversal unoptimized |

This matrix is directional. In real systems, an indexed lookup can outperform reading an oversized embedded document.

## 39. Estimating read/write cost

A discussion model:

\[
ReadCost\approx
ReadFrequency\times(RoundTrips+Bytes+IndexWork)
\]

\[
WriteCost\approx
WriteFrequency\times(WriteFanout+Contention+IndexUpdates)
\]

These terms have different units; in practice, **normalize to latency, request units, transferred bytes, IOPS, monetary cost, or SLO violations** rather than literally adding bytes and milliseconds.

Enforce hard constraints before scoring:

- Documents/items must never exceed engine limits.
- Never violate tenant isolation.
- Never oversell inventory.
- Never corrupt the payment ledger.
- Enforce retention and deletion policies.

An option with great read latency that breaks correctness must be disqualified, not merely penalized a few points.

## 40. Java 17: simulating all three access paths

A self-contained lab requiring no database or external libraries. Amenities stay **embedded** in Listing, Reviews are **referenced by listing** for pagination, and Favorites are **stored as edges**. The program compares N+1 lookups against batched logical calls. Create `AccessPatternModelLab.java`:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class AccessPatternModelLab {
    record Listing(
            String id, String title,
            List<String> amenities,
            int reviewCount) {}

    record Review(
            String id, String listingId,
            int rating, String text) {}

    record Favorite(String userId, String listingId) {}

    static final class Meter {
        int trips;
        int itemsRead;

        void recordRead(int items) {
            trips++;
            itemsRead += items;
        }
    }

    static final class FakeStore {
        final Map<String, Listing> listings = new HashMap<>();
        final Map<String, List<Review>> reviews = new HashMap<>();
        final List<Favorite> favorites = new ArrayList<>();

        Listing listing(String id, Meter meter) {
            meter.recordRead(1);
            return listings.get(id);
        }

        List<String> favoriteIds(String userId, Meter meter) {
            List<String> result = new ArrayList<>();
            for (Favorite edge : favorites) {
                if (edge.userId().equals(userId)) {
                    result.add(edge.listingId());
                }
            }
            meter.recordRead(result.size());
            return result;
        }

        List<Listing> batchListings(
                Collection<String> ids, Meter meter) {
            List<Listing> result = new ArrayList<>();
            for (String id : ids) {
                Listing listing = listings.get(id);
                if (listing != null) {
                    result.add(listing);
                }
            }
            // Idealized one-batch call. Real services
            // have limits and may return unprocessed keys.
            meter.recordRead(result.size());
            return result;
        }

        List<Review> reviewPage(
                String listingId, int limit, Meter meter) {
            List<Review> all = reviews
                    .getOrDefault(listingId, List.of());
            List<Review> page = all.subList(
                    0, Math.min(limit, all.size()));
            meter.recordRead(page.size());
            return page;
        }
    }

    static List<Listing> favoriteDetailsNPlusOne(
            FakeStore db, String userId, Meter meter) {
        List<String> ids = db.favoriteIds(userId, meter);
        List<Listing> result = new ArrayList<>();
        for (String id : ids) {
            Listing item = db.listing(id, meter);
            if (item != null) {
                result.add(item);
            }
        }
        return result;
    }

    static List<Listing> favoriteDetailsBatch(
            FakeStore db, String userId, Meter meter) {
        List<String> ids = db.favoriteIds(userId, meter);
        return db.batchListings(ids, meter);
    }

    public static void main(String[] args) {
        FakeStore db = new FakeStore();
        db.listings.put("L1", new Listing(
                "L1", "Studio",
                List.of("WIFI", "AIRCON"), 1000));
        db.listings.put("L2", new Listing(
                "L2", "Apartment",
                List.of("KITCHEN"), 200));
        db.listings.put("L3", new Listing(
                "L3", "House",
                List.of("WIFI"), 10));

        db.favorites.add(new Favorite("U1", "L1"));
        db.favorites.add(new Favorite("U1", "L2"));
        db.favorites.add(new Favorite("U1", "L3"));

        db.reviews.put("L1", List.of(
                new Review("V1", "L1", 5, "Nice"),
                new Review("V2", "L1", 4, "Clean")));

        Meter detail = new Meter();
        Listing listing = db.listing("L1", detail);
        System.out.println(
                "Detail amenities=" + listing.amenities());
        System.out.println(
                "Detail trips=" + detail.trips);

        Meter page = new Meter();
        System.out.println(
                "Review page size="
                    + db.reviewPage("L1", 20, page).size());
        System.out.println(
                "Review trips=" + page.trips);

        Meter nPlusOne = new Meter();
        List<Listing> naive = favoriteDetailsNPlusOne(
                db, "U1", nPlusOne);
        Meter batched = new Meter();
        List<Listing> optimized = favoriteDetailsBatch(
                db, "U1", batched);

        System.out.println(
                "N+1 listings=" + naive.size()
                + " trips=" + nPlusOne.trips);
        System.out.println(
                "Batch listings=" + optimized.size()
                + " trips=" + batched.trips);
    }
}
~~~

Run with Java 17:

~~~bash
javac AccessPatternModelLab.java
java AccessPatternModelLab
~~~

Illustrative output:

~~~text
Detail amenities=[WIFI, AIRCON]
Detail trips=1
Review page size=2
Review trips=1
N+1 listings=3 trips=4
Batch listings=3 trips=2
~~~

### What do these results show?

- Listing detail embeds amenities so one document fetch suffices.
- Reviews are accessed separately per listing; large counts paginate at the DB.
- Favorite edges supply the list of listing IDs.
- Fetching listings one by one triggers N+1, while batch fetching cuts logical calls.

### Limitations

- `FakeStore` is an in-memory model and does not measure network, indexes, disk, serialization, or p99 latency.
- Real batch-get APIs enforce size caps, pagination, and unprocessed keys.
- No transactions, persistence, cache freshness, or distributed concurrency are modeled.
- Never cite trip counts from this lab as a performance benchmark of any NoSQL product.

## 41. Query pagination and sort keys

An endpoint:

~~~text
GET /listings/L101/reviews?limit=20&cursor=...
~~~

Requires:

- Stable sorting by `(createdAt DESC, reviewId DESC)` or equivalent.
- An index or partition supporting ordered reads.
- Cursors carrying enough state to resume cleanly.
- Never loading all reviews into the app just to slice 20 items.
- A policy when reviews are added or deleted between pages.
- Tenant scoping and cursor integrity checks.

DynamoDB and Cassandra use paginated `Query` semantics; MongoDB uses indexed keyset/range queries. Deep `skip/offset` is typically far costlier than key-based cursors depending on the engine.

## 42. Bidirectional access drives additional indexes

Favorites data can be queried in both directions:

~~~text
From user → list favorited listings
From listing → count/list interested users
~~~

If optimized only for `PK=USER#...`, reverse queries risk full scans. Options:

- Secondary index / reverse GSI.
- A synchronized listing-keyed table.
- An edge collection with compound indexes in both directions.
- Graph traversal when workloads span multiple hops.

Every reverse view adds write cost and lag. Never build a sensitive projection exposing full user details when only an **aggregate count** is needed.

## 43. Source of truth and historical snapshots

A `title` field can exist in:

| Location | Semantics |
| --- | --- |
| Listing authority | Current mutable value |
| Booking title snapshot | Value at confirmation time |
| Favorite display projection | Current title, within lag SLO |
| Search index | Current searchable title, with index lag |

When the title changes, these places **should not all have identical bytes**. Booking snapshots intentionally preserve past values; favorite and search projections update eventually per policy.

The right invariant is “current projections converge to the source version within SLO,” not “every historical record equals the current title.”

## 44. Synchronizing denormalized views with CDC/outbox

~~~text
Listing Authority
  |
  +-- transactional outbox / change feed
             |
             v
         Event consumer
          /         \
         v           v
  Search index    Favorite feed view
~~~

Design requirements:

1. Stable event IDs and aggregate IDs.
2. Versions or sequence numbers to block out-of-order overwrites.
3. Idempotent consumers for duplicate deliveries.
4. Snapshot + CDC watermarks for rebuilds.
5. Delete propagation.
6. Retries, DLQs, and reconciliation.
7. Freshness SLOs.

Never claim exactly-once effects across database, broker, and search without pointing to a real transaction boundary. **An event may be delivered multiple times, so business effects must be deduplicated.**

## 45. TTL, retention, deletion, and security

Booking history, payment ledgers, short-lived inventory holds, and favorite edges have different lifecycles. Embedding them all inside one listing causes:

- Hard-to-isolate TTLs.
- Parent deletion accidentally wiping children that must be retained.
- Backups resurrecting legitimately deleted data.
- Tangled access controls.
- Excess PII shipped inside a single document.

Separate **business ownership, retention, and privilege boundaries**. Edge queries must include full tenant keys—never query favorites for tenant T2 using only a `userId` that could collide across tenants.

## 46. Migrating from embedded reviews to references

As review counts grow:

1. Define the authoritative source and stable review IDs.
2. Create the new collection/table and its indexes.
3. Backfill embedded reviews against a snapshot/checkpoint.
4. Capture/apply new writes occurring after the backfill cut via CDC or a dual-write protocol.
5. Deduplicate by review ID and version.
6. Shadow-read and reconcile full keysets, values, and deletes.
7. Cut over reads to paginated review queries.
8. Verify review summaries and counters stay accurate.
9. Cut over authoritative writes per plan.
10. Purge legacy embedded arrays only after sign-off and retention checks.

Never run a one-shot copy and call it done while users are actively posting reviews during migration.

## 47. Reconciling when changing representations

Before:

~~~text
Listing embedded reviews: V1, V2, V3
~~~

After:

~~~text
Review collection keys: V1, V2, V4
~~~

Counts both equal 3, yet:

- V3 is missing.
- V4 is extra.

Compare full keysets, canonical values, versions, TTLs/deletes, and tenants. Matching `ratingCount` summaries can still hide missing or duplicated reviews. Verify query behavior, moderation, and pagination post-migration.

## 48. Benchmarking with a representative workload

Build a dataset:

- 1 million listings across multiple tenants.
- 90% of listings with few reviews; 1% with massive review counts.
- Hot listings receiving write spikes.
- Skewed favorites among active users.
- Long booking histories queried by date and status.
- Soft-deleted reviews and TTL-expired holds.
- Concurrent updates hitting the same listing.

Measure:

| Use case | Metrics |
| --- | --- |
| Listing detail | p50/p95/p99, bytes, round trips |
| Review page | Index entries scanned/returned, cursor stability |
| Favorite list | N+1 vs. batch, request count |
| Favorite add/remove | Conflicts/idempotency, p99 |
| Host bookings | Access path / index selectivity |
| Listing updates | Hot-document contention |
| Booking confirm | Inventory invariant, write latency |
| CDC/search | Freshness, applied watermark |
| Migration backfill | Catch-up time, missing/duplicate keys |

A tiny dev dataset with a handful of listings will never expose hot partitions or outlier child counts.

## 49. Reading query plans and metrics

By engine:

- MongoDB: `explain()`, keys/documents examined, index scans.
- DynamoDB: consumed capacity, `Query` pages, unprocessed keys.
- Cassandra: partition sizes, tracing, read/write latency.
- Graph: query plans and expansion cardinality.
- Search: index/query profiling, refresh and freshness lag.

Evaluate latency and cost **end-to-end** per use case: request counts, payload bytes, reads per action, read/write amplification, CPU/IOPS, and peak error rates. A well-indexed lookup often beats reading a bloated document; measure instead of guessing.

## 50. ADR documenting modeling decisions

~~~yaml
decision:
  title: "Listing and Review relationship"
  workload:
    hotReads: ["listing detail", "review pagination"]
    writes: ["create review", "moderate review"]
    childGrowth: "unbounded"
  alternatives:
    - "embed all reviews"
    - "reference review documents"
    - "graph edges"
  chosen: "reference reviews + embedded review summary"
  rationale:
    - "reviews need independent pagination and lifecycle"
    - "listing detail needs a bounded summary"
    - "avoid listing document growth and write contention"
  consistency:
    - "authoritative review record"
    - "eventual summary with freshness SLO"
  tests:
    - "pagination latency under peak"
    - "review id uniqueness"
    - "source/summary reconciliation"
  revisitWhen:
    - "access pattern changes"
    - "hot listing p99 cardinality grows"
~~~

This illustrates an ADR structure, not a tool-mandated syntax. What matters is capturing **assumptions, rationale, and triggers to revisit**.

## 51. Common anti-patterns

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Embedding all reviews | Document bloat | Review docs + summary |
| Embedding all bookings in listing | Wrong lifecycle and hot key | Separate booking authority |
| Unbounded favorite IDs array | Size limits and contended updates | Edge records |
| Referencing every tiny field | N+1 reads | Embed bounded data |
| Fetching each favorite individually | Multi-request latency | Batch/lookup/projection |
| Copying owner fields without policy | Stale versions | Authority + CDC |
| Updating historical booking snapshots with listing edits | Corrupts history | Immutable snapshots |
| Using search/cache as booking authority | Broken consistency | Domain authority |
| Missing reverse indexes | Full scans | GSI/index/query-specific table |
| Partitioning all events on one hot listing | Hot partition | Bucketing/sharding per semantics |
| Omitting tenant from keys | Data mixing/leaks | Full composite key |
| Blind full-document replacement | Lost concurrent updates | Field patch / CAS |
| Ignoring CDC duplicates | Duplicate side effects | Stable event IDs |
| Comparing raw physical counts after denormalization | False mismatches | Logical contract |
| Skipping delete/TTL tests | Data resurrection | Lifecycle reconciliation |
| Copying migration data without watermarks | Drops concurrent writes | Snapshot + CDC |

## 52. Practice exercises

### Exercise 1 — Choosing embedding

Listing detail is read 100,000 times/day, with at most 25 amenity codes that rarely change. Propose a model and justify it.

### Exercise 2 — Unbounded reviews

A listing has 50,000 reviews. List at least four risks of embedding them all inside the listing.

### Exercise 3 — Access patterns

Create a filter/sort/limit/frequency/freshness table for Q1–Q10.

### Exercise 4 — Atomicity

An inventory document holds `available` and `reserved`; compared to storing them in two separate documents, how does the atomic boundary differ?

### Exercise 5 — Price snapshots

A host changes prices after a booking. Why should the booking embed a price snapshot rather than only referencing the listing's current price?

### Exercise 6 — Payment ledger

Why is a single `paymentStatus="PAID"` field inside a booking insufficient for reconciliation?

### Exercise 7 — Review index

Design a compound index for the 20 newest reviews by tenant, listing, and status.

### Exercise 8 — Review summary

A listing has 100 active reviews with `ratingSum=430`. Compute the average. If one 5-star review is deleted, how must the summary change?

### Exercise 9 — Media

Compare embedding photo metadata against embedding image binaries. When is object storage appropriate?

### Exercise 10 — Many-to-many

Design the complete business key for favorites and describe idempotent insert-if-absent.

### Exercise 11 — Edge metadata

A manager relationship carries `role`, `grantedBy`, and `revokedAt`. Why is a `managerIds` array insufficient for auditing?

### Exercise 12 — N+1

A favorite list has 30 listings: 1 edge query + 30 listing queries. How many logical round trips occur? How does batch-get reduce them?

### Exercise 13 — Reverse queries

The app needs to count users who favorited L101. Propose a GSI/index or projection.

### Exercise 14 — Size

Each review is 1 KiB; roughly how many MiB are 20,000 reviews? Why must you check engine item limits?

### Exercise 15 — Hot keys

A popular listing gets 10,000 favorite actions/minute. Why can appending to an array inside the listing stall?

### Exercise 16 — MongoDB

Write an `updateOne` statement updating `amenities` with a `version` guard and incrementing `version`.

### Exercise 17 — MongoDB `$lookup`

Compare looking up the current listing title against using the booking-time snapshot when displaying booking history.

### Exercise 18 — MongoDB indexes

Design two compound indexes to query favorites by user and by listing.

### Exercise 19 — DynamoDB keys

Write PK/SK pairs for listing, review, favorite, and booking in a single-table design.

### Exercise 20 — DynamoDB GSI

To query favorites by listing, propose a GSI and state the eventual-consistency caveat.

### Exercise 21 — Cassandra

Create `reviews_by_listing` clustered newest-first. What should a hot listing bucket on?

### Exercise 22 — Cassandra reverse tables

Add queries for reviews by author. With two denormalized tables, how should partial writes and reconciliation be handled?

### Exercise 23 — Graph

For the query `user→followed hosts→listings→shared amenities`, when is graph traversal valuable?

### Exercise 24 — Search

`DRAFT` listings are excluded from the search index. Why can source counts differ from search counts without being a bug?

### Exercise 25 — Cache freshness

A host edits a listing title while the cache holds the old title. Propose an invalidation, versioning, and freshness policy.

### Exercise 26 — Write amplification

Listing title lives in the authoritative store and three current projections. How many logical updates can one title edit trigger? Must historical booking snapshots update?

### Exercise 27 — Java lab

Run `AccessPatternModelLab.java` and explain why N+1 takes 4 trips while batch takes 2 trips on the sample dataset.

### Exercise 28 — Java extension

Add 100 favorite listings with a max batch-get size of 25. Design pagination/batching and handle unprocessed keys.

### Exercise 29 — Deletion

A listing is soft-deleted while bookings must be retained for compliance. Design lifecycles for both authorities.

### Exercise 30 — Tenant isolation

Two tenants both have `listingId=L101`. Why do edges require `tenantId` and full composite keys?

### Exercise 31 — Migration

Move embedded reviews to a separate collection while users keep writing new reviews. Design backfill + CDC + cutover.

### Exercise 32 — Reconciliation

Embedded IDs are V1, V2, V3 while target IDs are V1, V2, V4. Counts match; identify missing and extra records.

### Exercise 33 — Benchmarking

Design a p95/p99 benchmark for listing details, review pages, and favorites under hot-key skew.

### Exercise 34 — Invariants

Why does embedding all bookings inside a listing not prevent double-booking if inventory is managed in another system?

### Exercise 35 — Capstone assignment

A rental app uses MongoDB for listings/bookings, DynamoDB for inventory, Cassandra for review history, Redis for caching, and a search index:

1. Build the access pattern matrix.
2. Choose bounded data to embed in listings.
3. Extract reviews and design pagination.
4. Define booking authority with references and price snapshots.
5. Design bidirectional favorite edges/indexes.
6. Preserve inventory invariants at the right authority.
7. Define payment ledger ownership.
8. Design CDC/current projections and freshness policies.
9. Measure read calls, bytes, write fan-out, and contention.
10. Deliver a migration plan, reconciliation checks, and acceptance criteria.

**Hint:** A strong solution is usually a **hybrid model with crisp boundaries**, rather than forcing every entity into one document or every link into a JOIN.

## 53. Decision checklist

1. Listed hot read and write queries?
2. Specified filters, sorts, limits, and output fields?
3. Measured average and p95/p99 cardinality?
4. Forecasted growth and retention?
5. Do child and parent share owner and lifecycle?
6. Does the child need independent queries or pagination?
7. Is the relationship queried in both directions?
8. Does the edge have its own metadata, role, status, or audit?
9. Do full business keys include tenant scope?
10. Checked document/item/partition size limits?
11. Measured hot-key write contention?
12. Distinguished single-document atomicity from multi-record transactions?
13. Defined a single source of truth per entity?
14. Separated immutable snapshots from current projections?
15. Matched PK/index/GSI to every access path?
16. Eliminated N+1 with batching, lookups, or projections?
17. Estimated write amplification?
18. Added event IDs, versions, and CDC against duplicates/reordering?
19. Defined TTL, retention, and privacy deletion policies?
20. Enforced tenant access checks on joins and edges?
21. Tracked latency, request units, bytes, and IOPS?
22. Benchmarked with representative skew and data sizes?
23. Added business invariant tests for bookings and payments?
24. Planned keyset/value reconciliation for migrations?
25. Recorded an ADR and criteria for revisiting the model?

## 54. Summary

1. **Access patterns dictate the NoSQL physical model**, not merely entity names on an ERD.
2. **Embedding** fits small, bounded data sharing ownership and read/written together.
3. **Referencing** fits independent entities, unbounded growth, or separate queries and pagination.
4. **Edge records** fit many-to-many links, attributed relationships, and bidirectional queries.
5. **Hybrid models** are often ideal: listings embed amenities/previews, reviews/bookings are separate, favorites are edges, and bookings embed immutable price snapshots.
6. **N+1 is a query-pattern issue**, solvable via batch-gets, indexed lookups, or projections.
7. **Document sizes and hot partitions are real physical limits** that adding indexes alone cannot fix.
8. **Denormalization introduces write amplification and consistency duties**, requiring clear authority, CDC, versioning, and reconciliation.
9. **Atomicity matches API boundaries**: one document update does not automatically wrap booking, inventory, and payment into a transaction.
10. **MongoDB, DynamoDB, Cassandra, graph, and search engines offer different access primitives**—design to the real engine.
11. **Business correctness matters more than making every copy look identical**, especially for historical snapshots, payments, deletions, and tenant privacy.
12. **Models must be measured and evolvable**, because cardinalities, traffic, and product features grow over time.

**Practical rule of thumb:** For every NoSQL relationship, ask **“is it routinely read with the parent?”, “is there a hard element bound?”, “who owns and updates it?”, “does it need pagination or reverse queries?”, and “how strict are atomicity and freshness?”** Answering those five questions with real queries, numbers, and business invariants leads cleanly to **embedding, referencing, or storing relationships by access pattern**.
