# Exact Lookups, Range Queries, and Limits to Verify

In the **key–value model**, the simplest operation is knowing a key and retrieving its corresponding value. For example, an application already knows login session ID **S-183** and needs to read that session's state. Direct key-based access is often a primary reason to choose the key–value model.

However, real-world requirements rarely consist solely of "fetch one exact key." A product may need **a customer's 20 most recent orders**, **all events within a time window**, **products priced between A and B**, or **scanning the entire dataset sequentially for reporting**. These requirements raise different questions: can the system **traverse keys in sorted order**, within what scope does that ordering hold, what indexes exist, and what is the cost under load?

Not every key–value store supports range queries equally. Some only support primary-key lookups; some store keys in sorted order and provide iterators; some organize data by **partition key + sort key**, enabling range queries within a single partition; others offer sorted sets or secondary indexes. This lesson guides you through distinguishing those capabilities, designing keys, and verifying limits before choosing a solution.

## 1. What Does the Key–Value Model Give Us?

At a logical level, a key–value store manages a mapping:

~~~text
key                     value
--------------------------------------------------------
session:S-183           { userId: "U-12", active: true }
order:T-01:O-1042       { customerId: "C-27", total: 530000 }
inventory:SKU-07        { available: 42, version: 9 }
feature:T-01:checkout   { enabled: true }
~~~

Common operations:

| Operation | Meaning | Questions to Verify |
|---|---|---|
| **GET(key)** | Read the value bound to an exact key | What is returned if the key is missing? Can replica reads be stale? |
| **PUT(key, value)** | Create or write a value for a key | Does it overwrite by default? Can it check a version? |
| **DELETE(key)** | Delete or mark a key for deletion | Is deletion visible immediately across all replicas/caches? |
| **MGET / batch get** | Read multiple known keys | Are there limits on key count, total payload, or ordering? |
| **Conditional update / CAS** | Write only if a condition/version matches | Is the condition atomic within the key's scope? |
| **SCAN / iterator / range** | Traverse a set of keys | Is traversal ordered or unordered? Across the whole store or one partition? |
| **TTL / expiry** | Expire a key automatically | Do physical expiration and observable expiration occur at the same time? |

These are **capabilities to investigate**, not a universal API contract offered by every product. Method names, data types, consistency boundaries, and transactions depend on the specific DBMS.

### 1.1. Exact Lookup Differs from Attribute Search

With key **order:T-01:O-1042**, the application can read directly:

~~~text
GET("order:T-01:O-1042")
    → { customerId: "C-27", total: 530000, ... }
~~~

However, the query "orders belonging to customer C-27" **does not identify a specific order key**. If customerId lives solely inside the value, a pure key–value store has no native access path by that attribute.

To answer it, the system may need:

- **A secondary index** supporting lookups by customerId.
- **An auxiliary key set** mapping customerId to orderIds.
- **A read model** ordered by customerId and timestamp.
- **Scan and filter**, suitable only if load and dataset size permit.

Core takeaway: **knowing the key** and **knowing a field inside the value** are two distinct problems. An ultra-fast GET does not prove that filtering by value fields will also be fast.

### 1.2. Conditional Cost of GET

In many key–value systems, key-based GET is optimized to fetch an item in relatively few operations. Yet claiming "GET is always O(1) and takes 1 ms" is overly simplistic.

Actual latency also depends on:

- Internal storage structures: hash index, B-tree, LSM-tree, in-memory index, caches.
- Routing to the node/partition owning the key.
- Cache hit vs. reading from SSD/disk.
- Value size, compression, and serialization.
- Replication and desired consistency level.
- Hot-key contention, queues, throttling, and network RTT.

Therefore, **measuring p95/p99 GET latency on a representative workload** is far more valuable than inferring performance from the "key–value" label.

## 2. What Is a Range Query Really?

A **range query** retrieves records whose key or sort field falls within an ordered interval, for example:

~~~text
All events from 08:00 to before 09:00.
The 20 newest November orders for customer C-27.
Products priced between 100,000 and 200,000 VND.
Keys starting with the prefix "invoice:T-01:202611:".
~~~

To execute efficiently, the system must have **an access path that preserves the required order**. Data is not automatically sorted merely because the key name contains a date, price, or tenantId.

### 2.1. Three Common Range-Support Models

| Storage/Access Pattern | Exact Lookup | Range Query | Notable Limits |
|---|---|---|---|
| **Hash-oriented key–value** | Typically a core strength | No native key ordering; may require scanning or auxiliary structures | Scan is not an ordered range; hard to paginate across large intervals |
| **Ordered key–value** | Supported by key | Can use seek/iterators to walk keys in comparator order | Must understand byte order, iterator scope, snapshots, and traversal cost |
| **Partition key + sort key** | Access by key/partition | Can query sort-key ranges within a partition per DB rules | Ranges are usually **not** global intervals across all partitions |
| **Key–value with index/sorted structure** | Supported by key | Via secondary index, sorted set, or materialized view | Incurs secondary write overhead and distinct consistency semantics |

A specific database may combine several rows above, yet they must not be treated as equivalent.

### 2.2. Do Not Confuse SCAN with a Range Query

Some systems provide a **SCAN** command to walk the keyspace incrementally. That does not mean:

- Results are returned in ascending key order.
- You can jump straight to a boundary key with **seek**.
- Traversal can stop once past the target interval.
- Every key appears exactly once under concurrent writes/deletes.
- Walking 10 million keys just to find 20 matches is cheap.

**SCAN** can be useful for maintenance, statistics, batch jobs, or administration when used carefully. By contrast, a screen displaying the 20 newest records usually requires an **index or dataset already ordered in the query direction**.

### 2.3. Prefix Queries Are a Special Case of Ranges

If a store keeps keys in lexicographical byte order and supports range queries, keys sharing a common prefix usually sit contiguously:

~~~text
order:T-01:202611:O-001
order:T-01:202611:O-002
order:T-01:202611:O-003
order:T-01:202612:O-004
order:T-02:202611:O-005
~~~

We can read the prefix **order:T-01:202611:** by seeking to the start point and stopping once the prefix stops matching, or by using a half-open interval **[startInclusive, endExclusive)** when supported.

However, this holds true only under the system's **actual key comparison order** and within the scope scannable together. In hash-partitioned systems, keys sharing a prefix may not reside physically near one another.

## 3. Designing Keys for Exact Lookups

Keys must reflect how the application identifies and isolates resources. For example, a multi-tenant system reading orders by tenant and orderId:

~~~text
order|T-01|O-1042  → order document
order|T-02|O-1042  → another tenant's order
~~~

In this example, two tenants may share an orderId without colliding on the **full key**.

### 3.1. Components of a Well-Designed Key

| Component | Role | Considerations |
|---|---|---|
| **Namespace / entity type** | Distinguishes session, order, inventory | Prevents accidental collisions across record types |
| **Tenant / scope** | Identifies data ownership | Must pair with permission checks; never replaces authorization |
| **Business identifier** | Pinpoints the exact item | Over what scope is it unique, and can it change? |
| **Bucket / shard** (if used) | Distributes load or manages lifecycle | Does ID lookup require an extra routing step? |
| **Version** (if needed) | Creates immutable records or tracks history | How is the key for the latest version resolved? |

Not every key needs all components. Short, easily routable keys are often advantageous, yet **accessibility and uniqueness** matter more than form.

### 3.2. Do Not Trust tenantId Just Because It Is in the Key

Suppose an API receives:

~~~text
GET /tenants/T-02/orders/O-1042
~~~

The backend must verify that the caller is authorized for **T-02** before constructing the key and reading. Simply interpolating tenantId from the request into the key and running GET lets an unauthorized caller probe other tenant IDs.

Conceptual safe flow:

~~~text
principal = authenticate(request)
tenantId = resolveAndAuthorizeTenant(principal, request.tenant)
orderId = validateOrderId(request.orderId)
order = store.get(encodeKey("order", tenantId, orderId))
return authorizeResourceAndReturn(principal, order)
~~~

This is pseudocode, not a specific product API. Appropriate permission checks must be applied on every access path, including secondary indexes, exports, batch jobs, and read models.

### 3.3. Multi-Key GETs and the N+1 Problem

Suppose a customer list contains 100 orderIds and the application calls GET sequentially for each ID. Even if each GET is fast, total latency can grow large due to 100 network round trips.

Options:

- **Batch get** if supported, respecting key-count and payload-size limits.
- **Bounded parallel reads** to avoid saturating the DB or exhausting the connection pool.
- **A read model** holding enough fields for the list view so full orders need not be fetched.
- **Caching** for repeated access patterns, paired with expiration and invalidation policies.

**MGET may not return items in input order**, and may omit missing keys or return partial results depending on the API. Clients must map results back to their keys and handle retries/partial failures.

## 4. Designing Keys for Time-Range Queries

Consider the requirement: "Fetch the 20 newest orders for customer **C-27** under tenant **T-01** in November 2026."

A direct lookup key **order|T-01|O-1042** is insufficient to fetch a chronological list. We can add a dedicated access path:

~~~text
ordersByCustomer|T-01|C-27|202611|20261114T080001123Z|O-1042
ordersByCustomer|T-01|C-27|202611|20261114T092735000Z|O-1043
ordersByCustomer|T-01|C-27|202611|20261115T102000500Z|O-1050
~~~

Where:

- **ordersByCustomer** identifies the purpose of the index/read model.
- **T-01** scopes the tenant in the key schema.
- **C-27** groups data meant to be read together.
- **202611** is a monthly bucket, bounding a time-sliced group of records.
- **Fixed-width timestamp** provides chronological ordering if the comparator is lexicographic on that encoding.
- **OrderId** disambiguates two orders sharing the same timestamp and provides a stable cursor.

If the system supports **ordered key scans** over this space, we can seek into the 202611 bucket and iterate with a limit.

### 4.1. Key Encoding Must Preserve the Desired Order

Compare:

~~~text
"price|2"  and "price|10"
~~~

In standard lexicographical order, **10** comes before **2** because character **1** precedes **2**. To sort numerically ascending, fixed-width numeric encoding can be used:

~~~text
price|0000000002
price|0000000010
~~~

Another example:

~~~text
2026-1-9
2026-11-2
~~~

When month/day components are not zero-padded, character order diverges from chronological order.

Essential rules:

1. **Integers:** use an order-preserving encoding, such as zero-padded decimal for **non-negative, bounded-width** domains; negative numbers require a separate transformation.
2. **Timestamps:** standardize time zone, precision, and fixed-length format, or use an ordered binary/normalized epoch encoding.
3. **Strings:** verify whether the comparator is bytewise, locale-collated, or product-defined; uppercase, lowercase, and Vietnamese diacritics may sort unexpectedly.
4. **Delimiters:** escape or restrict characters within each component so an ID containing **|** does not corrupt key parsing.
5. **Binary formats:** never assume raw integer, floating-point, or UUID byte encodings naturally preserve desired sort order.
6. **Long keys:** adding many components expresses richer queries but increases index size, bandwidth, and comparison overhead; check key-size limits.

Storing timestamps as UTC ISO 8601 strings is often helpful, yet **not all ISO 8601 strings sort identically** if mixed offsets, varying fractional-second lengths, or differing precisions appear. Standardize on one fixed format and verify actual sort order.

### 4.2. Half-Open Intervals Prevent Boundary Overlap

Suppose we want all of November 2026 for a customer. Keys use a fixed-width month:

~~~text
startInclusive:
  ordersByCustomer|T-01|C-27|202611|

endExclusive:
  ordersByCustomer|T-01|C-27|202612|

query:
  scan(startInclusive, endExclusive)
~~~

All November keys sharing prefix **202611|** fall strictly before **202612|**, provided the store maintains lexicographic order and valid key structure.

When querying events from **08:00:00 up to before 09:00:00**, the half-open interval **[08:00, 09:00)** is cleaner than inventing "23:59:59.999" or "08:59:59", because timestamp precision may vary.

For prefixes without an obvious next bound, an API may offer **seek + iterate while prefix matches**. Some systems compute a byte-level *prefix successor*; that algorithm must match the system's comparator and encoding rather than blindly appending a high character like "\uFFFF" across arbitrary key encodings.

### 4.3. Ascending and Descending Order

Ascending time keys naturally support oldest-to-newest reads. Yet UIs frequently need **newest first**.

Three approaches exist:

- **Reverse iterator / descending sort** if supported by the query API.
- **Inverted timestamp encoding** using a reverse-ordered representation over a clearly bounded domain.
- **Maintaining an index in the desired order** inside a sorted structure or read model.

Never assume every range API supports reverse scans. If unsupported, either the key encoding must reflect the query direction or the application needs another approach. Fetching millions of keys and reversing the array in application memory is unsuitable for a 20-item UI screen.

### 4.4. Duplicate Timestamps and Unique Keys

Two orders can be created within the same millisecond. If the index uses only the timestamp as its trailing identifier:

~~~text
ordersByCustomer|T-01|C-27|202611|20261114T080001123Z
~~~

then two records collide on the same key. Append **orderId** or a unique tie-breaker:

~~~text
ordersByCustomer|T-01|C-27|202611|20261114T080001123Z|O-1042
ordersByCustomer|T-01|C-27|202611|20261114T080001123Z|O-1043
~~~

Beyond preventing overwrites, this disambiguating suffix enables **cursor-based pagination** over a total order.

## 5. Partition Key and Sort Key: Where Do Ranges Apply?

In several NoSQL systems, data is stored using a pair:

~~~text
partition key = (tenantId, customerId)
sort key      = (createdAt, orderId)
~~~

The system can retrieve items within **a single partition** whose sort key lies in a given range. However, having a sort key does not imply **global range scans** across all tenants and customerIds.

### 5.1. Querying Within a Single Partition

~~~text
Query partition = (T-01, C-27)
     sortKey >= 2026-11-01T00:00:00Z
     sortKey <  2026-12-01T00:00:00Z
     limit = 20
~~~

This is a viable access path **if** the product allows such range conditions on the sort key and the timestamp component is properly encoded.

### 5.2. Querying Across Multiple Partitions

Suppose we need "all November orders across **all customers**." If the partition key includes customerId, there is no longer a single partition. Depending on the product, the system may have to:

- Query multiple partitions and merge results.
- Add an index/read model keyed by **tenantId + monthBucket + timestamp**.
- Run a scheduled analytics or aggregation job.
- Use a dedicated query engine suited to the workload.

A range query optimized per customer is not automatically optimized tenant-wide.

### 5.3. Hot Partitions and Capacity Limits

Suppose a tenant has a customer generating millions of events per day. If the key schema is:

~~~text
partition key = (tenantId, customerId)
sort key      = timestamp
~~~

then a hot customer concentrates writes onto one partition, raising latency and throttling errors. Day/month bucketing or adding shard suffixes can spread the load:

~~~text
partition key = (tenantId, customerId, dayBucket, shardNo)
sort key      = (timestamp, eventId)
~~~

However, reading a week's worth of data must now hit multiple buckets/shards and merge results in order. Systems vary in automatic shard management; adding shards must not be treated as a free optimization.

**The design tension always has two sides:** keys co-locate data meant to be read together, yet must avoid concentrating excessive contending load onto a single hot spot.

## 6. Designing a Secondary Access Path

Keep an authoritative record by ID:

~~~text
order|T-01|O-1042
    → { customerId: C-27, createdAt: ..., status: CONFIRMED, total: ... }
~~~

To query by customer, add an index/read model:

~~~text
ordersByCustomer|T-01|C-27|202611|20261114T080001123Z|O-1042
    → { orderId: O-1042, status: CONFIRMED, total: 530000 }
~~~

Here **OrdersById** is the authoritative source; **OrdersByCustomer** serves the list view. Two organization options exist:

**Reference-only:** the index stores only orderId, and the application batch-GETs full details. Advantage: less duplicated data; disadvantage: extra read round trips.

**Covering read model:** the index embeds status, total, timestamp, and fields needed for the list. Advantage: returns a page of results in one read; disadvantage: duplicated fields must be updated when display attributes change.

### 6.1. Updating an Indexed Field

If the read model embeds **status**, when an order transitions **PENDING → CONFIRMED**, you must ensure the copy eventually reflects the new status. You can rely on database-maintained internal indexes or an update pipeline. Each mechanism differs in consistency and cost.

If **customerId or createdAt** changes, that represents an **index position move**:

~~~text
DELETE old index key
PUT    new index key
~~~

If these two operations are not enclosed in an appropriate transaction, a transitional window can show both old and new keys, or temporarily neither. Asynchronous update designs need events/versions, idempotency, reconciliation, and rebuild procedures.

### 6.2. Sorting by a Value Field Requires an Access Path

Example query: "Products priced from 100,000 to 200,000 VND."

If products are stored only as:

~~~text
product|P-1 → { name: "A", price: 120000 }
product|P-2 → { name: "B", price: 80000 }
~~~

then **GET by productId** cannot serve the price query. A candidate index:

~~~text
productsByPrice|VND|000000120000|P-1
productsByPrice|VND|000000080000|P-2
~~~

Reading a price range can be efficient **to the extent the engine can scan those keys in order**.

When P-1's price changes from 120,000 to 230,000, the index entry must move. Prices should also be normalized by currency and minor units (e.g., integer dong or cents depending on currency) to avoid floating-point comparison issues. Never assume comparing prices across different currencies is valid.

### 6.3. Trade-offs of Copies

| Option | Reads | Writes | Consistency | Operations |
|---|---|---|---|---|
| Primary data by ID only | Simple GET by ID | Minimal secondary writes | Single source of truth | Other queries may require scans |
| DB-managed secondary index | Adds search path | Index write overhead | Follows DB index semantics | Index management, performance tuning |
| Application-managed read model | Tailored to specific screens | Extra writes or emitted events | Sync or async per design | Retries, reconciliation, backfill, rebuild |
| Separate analytics store | Strong for large scans/aggregations | Ingestion pipeline | Typically higher lag | More components, higher operational cost |

Never treat a secondary access path as "just another key." It introduces derived data that must be maintained across updates, deletes, recovery, and migrations.

## 7. Range Pagination: Right Order, Right Cursor

Returning the first 20 items is easy. Harder is letting users click "load more" without skipping or duplicating items as new records arrive.

### 7.1. Using a Cursor Based on the Last Key

Suppose keys are sorted ascending:

~~~text
...|08:00:00|O-101
...|08:00:00|O-102
...|08:01:00|O-103
...|08:02:00|O-104
~~~

Read page 1 with limit 2:

~~~text
page 1:
  ...|08:00:00|O-101
  ...|08:00:00|O-102

nextCursor = ...|08:00:00|O-102
~~~

The next page must start **strictly after the last key** of the prior page, with query ordering and bounds unchanged:

~~~text
page 2:
  ...|08:01:00|O-103
  ...|08:02:00|O-104
~~~

This technique is commonly called **keyset pagination** or **seek pagination**. If the DB API provides its own pagination token, use that API token properly rather than assuming the token equals the last key.

### 7.2. Common Pagination Bugs

- **Missing tie-breaker:** two records share a timestamp; a timestamp-only cursor skips or duplicates items.
- **Inclusive/exclusive confusion:** starting the next page with **>= lastKey** repeats the last item.
- **Unstable sort:** updating the field used as a sort key shifts records across pages.
- **Large offsets:** skipping the first 100,000 items may force scanning many items depending on the engine.
- **Crossing buckets:** exhausting the current month requires advancing to the previous/next month bucket.
- **Multi-shard merging:** requires merging into a global order while tracking per-shard progress or a composite cursor.
- **Cursor unbound to query:** user changes filters while reusing an old cursor, yielding invalid results.

An API cursor typically needs to encode or reference **query version, tenant, sort direction, bounds/bucket, and next position**. If exposed to clients, protect its integrity or use a server-managed opaque token to prevent unauthorized scope tampering.

### 7.3. Concurrent Writes During Pagination

Keyset pagination gives steadier ordering than offsets in many scenarios, yet **does not automatically create a consistent snapshot**. While a user pages through:

- New records may be inserted before or after the cursor position.
- Previously read records may be deleted.
- Attributes forming the sort key may change.
- Replicas and indexes may catch up at different times.

If an application needs a **point-in-time snapshot of the full result set**, check what snapshot/transactional reads the DB supports, or use immutable timestamps/versions with matching query rules. Activity feeds may tolerate drift; accounting exports usually require stronger guarantees.

### 7.4. Limit Does Not Always Equal Returned Record Count

Some APIs count `limit` against **items read/evaluated** before applying filters; others limit by **returned items**, page byte size, or request units. Thus `limit = 20` neither guarantees a full 20-item page when more data exists, nor guarantees only 20 items were scanned. Understand API semantics, handle continuation tokens, and guard against infinite loops on heavily filtered scans.

## 8. Java Example: Constructing Keys with Predictable Ordering

The following Java snippet illustrates **application-level key encoding**. It is SDK-agnostic; how scans execute depends on the chosen ordered key–value store or partitioned database.

~~~java
import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class OrderKeys {
    private OrderKeys() {}

    private static final DateTimeFormatter MONTH =
        DateTimeFormatter.ofPattern("uuuuMM")
            .withZone(ZoneOffset.UTC);

    private static final DateTimeFormatter TIME =
        DateTimeFormatter.ofPattern("uuuuMMdd'T'HHmmssSSS'Z'")
            .withZone(ZoneOffset.UTC);

    // Demo: IDs allow only safe characters
    // to avoid corrupting key component boundaries.
    private static String safeId(String value) {
        if (value == null || !value.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid key component");
        }
        return value;
    }

    public static String orderById(String tenantId, String orderId) {
        return "order|" + safeId(tenantId) + "|" + safeId(orderId);
    }

    public static String ordersByCustomerPrefix(
            String tenantId, String customerId, YearMonth month) {
        return "ordersByCustomer|"
            + safeId(tenantId) + "|"
            + safeId(customerId) + "|"
            + month.format(MONTH) + "|";
    }

    public static String ordersByCustomerKey(
            String tenantId, String customerId,
            Instant createdAt, String orderId) {
        YearMonth month = YearMonth.from(createdAt.atZone(ZoneOffset.UTC));
        return ordersByCustomerPrefix(tenantId, customerId, month)
            + TIME.format(createdAt) + "|"
            + safeId(orderId);
    }

    public static String monthEndExclusive(
            String tenantId, String customerId, YearMonth month) {
        return ordersByCustomerPrefix(
            tenantId, customerId, month.plusMonths(1));
    }
}
~~~

Example:

~~~java
String oneOrder = OrderKeys.orderById("T-01", "O-1042");
// order|T-01|O-1042

YearMonth month = YearMonth.of(2026, 11);
String start = OrderKeys.ordersByCustomerPrefix("T-01", "C-27", month);
String end   = OrderKeys.monthEndExclusive("T-01", "C-27", month);

// If the store supports bytewise ranges over this keyspace:
// scan(startInclusive = start, endExclusive = end, limit = 20)
~~~

This code highlights several design choices:

1. **Constrained ID format** so key concatenation remains unambiguous.
2. **Months and timestamps use UTC, zero-padding, and fixed millisecond precision**.
3. **OrderId** disambiguates orders created in the same millisecond.
4. **Monthly interval uses the start of the next month**, avoiding an arbitrary max timestamp.

Limitations to recognize when applying this:

- If IDs allow Unicode, delimiters, or arbitrary bytes, proper escaping, length-prefixing, or binary encoding is required; **safeId** is only a demo convention.
- The timestamp formatter operates at millisecond precision; if same-millisecond events need deterministic ordering, orderId must be unique or a sequence component is needed.
- Year range, byte sorting behavior, character encoding, max key size, and range semantics must all be verified.
- If the system hash-partitions by full key, a string range like this example is **not guaranteed** to support efficient global scans.
- If the application needs **newest first**, verify reverse-iterator support or orient key encoding appropriately.
- Proper key generation **does not automatically maintain** the read model when orders are added, modified, or deleted.

### 8.1. Pseudocode for Cursor-Based Queries

~~~text
function listOrders(tenant, customer, month, pageSize, cursor):
    authorize(tenant, customer)

    start = keyPrefix(tenant, customer, month)
    endExclusive = keyPrefix(tenant, customer, nextMonth(month))

    page = orderedStore.scan(
        startInclusive = start,
        endExclusive = endExclusive,
        afterExclusive = cursor.lastKeyIfPresent,
        limit = pageSize,
        direction = DESCENDING
    )

    return {
        items: mapIndexEntriesToOrderSummaries(page.entries),
        nextCursor: encodeScopedCursor(page.nextPosition, queryParameters)
    }
~~~

This is strictly **illustrative pseudocode**. Concrete APIs may take reversed start/stop bounds, opaque cursors, or continuation tokens instead of **afterExclusive**. Under descending scans, bounds and cursor handling must adapt to the product's semantics. You cannot copy this pseudocode verbatim against any database.

## 9. When Range Queries Are No Longer Suitable

Ranges over well-designed keys can be very fast, yet they carry natural limits.

### 9.1. You Cannot Range-Query an Unindexed Field

Keys like:

~~~text
order|T-01|O-1042
order|T-01|O-1043
~~~

do not natively support "orders totaling 500,000 to 1,000,000." If **total** sits only inside the value, querying by total requires an index or read model keyed on that value, or accepting a scan/filter.

### 9.2. One Key Order Cannot Optimize Every Query Dimension

Ordering by **customerId → createdAt** works well for a single customer's history, but poorly for daily statistics across all orders. Ordering by **status → createdAt** serves processing queues, yet status transitions force index relocation.

Every secondary path increases write cost and synchronization work. Do not build indexes for every field combination merely because someone might theoretically query it.

### 9.3. Large Ranges Still Read Large Amounts of Data

A query asking for "all records over 5 years" may touch billions of items. Even if the engine seeks directly to the start, it must still traverse huge volumes to emit results.

If the goal is **COUNT**, **SUM**, or **GROUP BY**, you may need:

- Business-maintained counters or aggregates.
- Materialized views or time-bucketed projections.
- Batch or streaming jobs.
- An analytical store tailored to scan-and-aggregate workloads.

Having a range iterator does not mean massive reports can run at interactive latency.

### 9.4. Post-Scan Filtering Causes Read Amplification

Suppose an index is ordered by time, yet the UI filters for **status = CONFIRMED**. If only 1% of records in the interval have that status, the system may inspect ~2,000 items to return 20 matches, depending on data distribution.

One improvement is placing status ahead of timestamp in the key:

~~~text
ordersByStatus|T-01|CONFIRMED|202611|timestamp|orderId
~~~

However, one status group can become a hot spot, and status changes require deleting/inserting index entries. Balance read frequency, status transition rate, per-group cardinality, and latency targets.

### 9.5. Relational, Full-Text, and Spatial Queries

Simple key–value ranges do not inherently solve:

- **Ad-hoc joins** across multiple datasets.
- **Multi-hop graph traversals** like friends-of-friends.
- **Full-text search** with tokenization, relevance scoring, or language analyzers.
- **Geospatial radius queries** over coordinates.
- **Nearest-neighbor vector search** over embeddings.

A particular product may add specialized indexes or engines for these; otherwise a dedicated store is needed. Evaluate the workload instead of forcing every query into "scan a prefix."

## 10. Consistency and Transactions: Key Correctness Is Not Business Correctness

### 10.1. Does a GET After PUT See the New Data?

Suppose:

~~~text
PUT("order|T-01|O-1042", status = "CONFIRMED")
GET("order|T-01|O-1042")
~~~

Depending on replication and read consistency policies, an immediate GET after PUT may see the new value or a stale value if served by a lagging replica. Verify **read-your-writes**, **strong/linearizable read**, **session consistency**, or the product's corresponding guarantee.

Range queries via secondary indexes may have different freshness than reading the primary record. Never infer from strong single-key GETs that all indexes or read models update synchronously.

### 10.2. Check-Then-Put Is Prone to Race Conditions

An inventory service:

~~~text
available = GET("inventory|SKU-7")
if available >= 3:
    PUT("inventory|SKU-7", available - 3)
~~~

Two concurrent requests can read the same stale count and overwrite each other. What is needed is an **atomic conditional operation** within the DB's guarantees:

~~~text
conditionalUpdate("inventory|SKU-7"):
    if current.available >= 3 and current.version == expectedVersion:
        new.available = current.available - 3
        new.version = current.version + 1
~~~

The snippet above expresses business logic, not universal syntax. Systems may offer CAS, optimistic locking, conditional atomic increments, or transactions; evaluate mechanisms by their ability to **prevent lost updates and prevent overselling inventory**.

### 10.3. Two Keys Do Not Atomically Update Together by Default

When creating an order and updating an index:

~~~text
PUT("order|T-01|O-1042", document)
PUT("ordersByCustomer|T-01|C-27|...|O-1042", summary)
~~~

If the process crashes between the two writes, the primary order exists while the customer list entry is missing. Options:

- Multi-key transactions if the DB supports the required scope, isolation, and cost.
- Atomic write batches **if** the API truly guarantees atomicity across the targeted keys.
- Outbox/CDC/event pipelines to update indexes asynchronously, with retries, idempotency, and reconciliation.
- Redesigning the aggregate to place tightly coupled changes within one valid atomic boundary.

**Batch** does not automatically mean **transaction**. An API bundling multiple commands into one network request may simply reduce round trips while still allowing partial failures. Read the contract carefully.

### 10.4. Are Range Scans Snapshot-Consistent?

An iterator traversing keys can encounter concurrent writes and deletes. A product may provide:

- A point-in-time snapshot iterator.
- Per-request read consistency without cross-page scan consistency.
- Iterators that observe partial in-flight mutations.

If you need exact exports, reconciliation, or exactly-once processing, clarify **snapshots, cursors, retries, idempotency, and checkpoints**. Never assume a range scan acts as a long-lived transaction.

### 10.5. TTL and Range Scope

TTL helps expire sessions/events, yet verify:

- Is expiration enforced on read, via background cleanup, or both?
- Do expired records still consume storage/capacity for some window?
- Do range iterators skip expired keys?
- Are secondary indexes and read models cleaned up alongside source TTLs?
- Do snapshots/backups retain records prior to expiration?

An index pointing to a deleted or expired primary key must handle **dangling references**. A TTL on the source record does not automatically apply to application-managed copies.

## 11. Limits to Verify by Product and Configuration

Use this checklist whenever evaluating any key–value or key–value-like system.

| Area | Technical Questions to Answer | Consequence if Overlooked |
|---|---|---|
| **Lookup** | What consistency level applies to single-key GET? How are oversized keys handled? | Latency spikes, stale reads, or limit errors |
| **Ordering** | Can keys be traversed in order? Is the comparator bytewise or otherwise? | Incorrect or inefficient range results |
| **Range scope** | Does scan cover the whole keyspace or only one partition/prefix? | Multi-partition queries become prohibitively expensive |
| **Boundary** | Are >=, >, <=, < supported; are start/end inclusive or exclusive? | Duplicate or skipped items at boundaries |
| **Direction** | Are reverse scans / descending queries supported? | Newest-first lists require an alternate index |
| **Pagination** | Are tokens stable across writes/deletes? Snapshot support? Item or byte page limits? | Duplicates, missing records, unexpected empty pages |
| **Key/value size** | Byte limits for keys, values, records, and batches? | Write failures, degraded throughput, schema rework |
| **Partitioning** | Hash or range partitioning? Auto-splitting? Per-partition limits? | Hot keys, hot partitions |
| **Batch** | Are batch get/put atomic? Is partial success possible? | Source/index desynchronization |
| **Conditional writes** | Is CAS supported, and what is its atomic scope? | Lost updates, invariant violations |
| **Transactions** | Are multi-key/multi-partition transactions supported? Isolation and limits? | Unsafe multi-step workflows |
| **Indexes** | Are secondary indexes supported? Sync or async updates? | Queries miss fresh writes, write amplification |
| **TTL/delete** | What are expiry and compaction semantics? | "Ghost" data, storage bloat, orphaned indexes |
| **Replication** | Where are reads served from, and when are writes acknowledged? Data loss on failover? | Read lag, missed RPO/RTO targets |
| **Capacity** | Is throughput billed by requests, bytes, or read/write units? | Inaccurate cost projections |
| **Security** | Are tenant controls, encryption, auditing, backups, and data residency supported? | Data leaks or compliance violations |
| **Operations** | Can you monitor p95/p99, scanned bytes, throttling, index lag, and restores? | Blind spots for bottlenecks and slow recovery |

Verify against the **exact product version, deployment mode, topology, and resource tier** you will actually run. Identical feature names do not guarantee identical limits.

### 11.1. Examples of Product Differences

These examples illustrate the kinds of capabilities to investigate, not complete API references:

- **Redis:** GET supports key lookup; SCAN iterates the keyspace without guaranteeing key-sorted ranges. If score-ordered queries are required, a sorted set with its API is a distinct data structure to manage. Verify persistence, replication, and transaction behavior required by the application.
- **RocksDB/LevelDB-style ordered store:** organizes keys in comparator order and provides seek/scan iterators; verify instance scope, snapshots, and note that embedded engines leave replication and distribution to the application layer.
- **DynamoDB-style partition/sort key:** queries operate on a partition key plus sort-key conditions within API limits; that does not automatically provide a sort-key scan across all partitions. Check key-condition limits, indexes, consistency, and capacity rules in your chosen product.

Products evolve across versions. Base decisions on current documentation and a PoC rather than projecting one product's behavior onto another.

## 12. Performance and Operations: Benchmark What Actually Slows Systems Down

### 12.1. Do Not Benchmark Random Single-Key GETs Alone

A realistic benchmark covers:

| Workload | What to Measure |
|---|---|
| Random GET | p50/p95/p99, cache hit rate, payload size, network |
| Hot-key GET | Contention, throttling, tail latency |
| Batch GET | Batch size, round trips, partial failures |
| Short range | Seek time, scanning 20/100/1,000 items, bytes read |
| Long range | Scan throughput, page limits, total runtime |
| Range + filter | Items examined vs. items returned |
| Concurrent writes | Conflict rate, retry rate, conditional write latency |
| Write + index update | Write amplification, lag, synchronization errors |
| Write/delete during pagination | Cursor stability, duplicates/missing items per semantics |
| TTL, backup, and restore | Actual storage footprint, index rebuild time, recoverability |

For ranges, measure **read amplification**:

~~~text
readAmplification =
    records_examined / records_returned
~~~

This is an illustrative ratio. If scanning 10,000 items yields 20 matches after filtering, the ratio is **500**. In such cases, adding a proper index or restructuring data matters far more than micro-optimizing serialization.

### 12.2. Skewed Workloads Invalidate Uniform Benchmarks

Generating test data with purely random, uniformly distributed keys fails to simulate:

- One tenant generating most of the traffic.
- One flash-sale product absorbing all updates.
- Most requests reading the 20 **newest** items over the same time window.
- One active month/bucket running hot while older data sits cold.
- Multiple jobs concurrently scanning the same dataset.

Test both uniform distributions and heavily skewed workloads, especially when partition keys incorporate tenantId, customerId, or timestamps.

### 12.3. Logically Adjacent Reads Do Not Guarantee Physically Adjacent Storage

A set of keys sharing a prefix can be queried as a logical range, yet the storage engine might still inspect multiple SSTables, blocks, shards, or remote nodes depending on internal layout. Compaction, tombstones, fragmentation, and caches also impact scan latency.

Therefore, **never treat string comparison results as proof of physical data placement**. String order only proves key ordering under a known comparator.

### 12.4. As Data Grows, Recoverability Becomes a Limit Too

If the application maintains a self-managed **OrdersByCustomer** index, prepare for:

1. Which authoritative data source is trustworthy enough for rebuilds.
2. How to paginate/checkpoint through the source without skipping records.
3. How to backfill historical records while ingesting live updates.
4. How to deduplicate repeated events or reject stale events by version.
5. How to reconcile record counts and payloads between access paths.
6. When traffic can safely cut over to the new index.

Even when a database builds indexes automatically, check build duration, write impact, and recovery behavior if an index build fails partway.

## 13. Case Study: Choosing Access Paths for an Order Management App

Suppose a multi-tenant application exposes three APIs:

~~~text
GET /tenants/T-01/orders/O-1042
GET /tenants/T-01/customers/C-27/orders?month=202611&limit=20
GET /tenants/T-01/orders?status=PENDING&day=20261114&limit=100
~~~

Candidate design:

| API | Access Path | Advantages | Costs |
|---|---|---|---|
| Order details | **order|tenantId|orderId** | Simple exact GET | Does not serve list queries |
| Customer history | **ordersByCustomer|tenantId|customerId|month|time|orderId** | Enables seek and pagination per customer | Extra index/copy; cross-month traversal |
| Orders to process | **ordersByStatus|tenantId|status|day|time|orderId** | Query by status and time | Status changes move index entries; PENDING partition may run hot |

### 13.1. Writing a New Order

Assuming application-managed access paths:

~~~text
Business write:
  order|T-01|O-1042

Related access paths:
  ordersByCustomer|T-01|C-27|202611|...|O-1042
  ordersByStatus|T-01|PENDING|20261114|...|O-1042
~~~

We must decide **at what point order creation is considered committed**. If the primary record is written first and indexes update asynchronously, UIs reading the index may lag behind. If business rules forbid that lag, use transactions/indexes with matching guarantees or revise the retrieval flow.

When status transitions **PENDING → CONFIRMED**:

~~~text
UPDATE source order
REMOVE pending-status index entry
ADD confirmed-status index entry  (if querying this status is needed)
UPDATE customer-history summary
~~~

Never assume all four operations are atomic by default. Choosing the right mechanism depends on how many keys/partitions the DB's transactions span and whether the application tolerates projection lag.

### 13.2. Cross-Month Queries

If a customer requests the 20 newest orders **without a month filter**, the client can:

1. Start in the current month bucket, reading newest to oldest.
2. If fewer than 20 items are returned, continue into the prior month bucket.
3. Stop once 20 items are collected or no older buckets remain.
4. Encode both current bucket and intra-bucket position in the cursor.

This candidate works well if deep historical lookups are infrequent; for customers spanning hundreds of months or heavily skewed distributions, evaluate fan-out overhead vs. a unified timeline index.

### 13.3. Hot Status: Why Keys Can Still Fail

If every new order writes to:

~~~text
ordersByStatus|T-01|PENDING|20261114|...
~~~

then a high-volume tenant can funnel writes onto a single prefix, partition, or key range. Hourly bucketing, sharding, a dedicated job queue, or worker-group partitioning may perform better; each changes how the "next 100 pending orders in order" are retrieved.

There is no single "universal composite key" that optimizes every workload simultaneously. Instead, document **which API uses which access path** and **the write, read, and operational costs of each path**.

## 14. Common Misconceptions

### "Key–value means only GET/PUT and no ranges"

Not true across all products. Ordered stores or systems with sort keys/sorted structures can support ranges. Always ask **ranges over what order, within what scope, and via what API**.

### "A timestamp in the key makes time queries fast"

True only if the system maintains an ordered access path on timestamps within the queried scope. Full-key hashing breaks prefix scans; unpadded timestamps or mixed time zones break sort order.

### "SCAN can replace an index because both return multiple keys"

Scanning the entire keyspace and filtering reads massive data volumes, whereas a proper index seeks directly into a narrow interval. They differ vastly in both cost and ordering semantics.

### "Having a sort key allows global range queries across the database"

Many systems support sort-key ranges **within a single partition**, not across the entire dataset. Queries spanning all tenants or customers may require another index or fan-out.

### "Limit 20 means the DB reads exactly 20 items"

Not all APIs apply `limit` identically. Some filter after reading, cap bytes per page, or emit continuation tokens. Measure items examined, items returned, and request cost.

### "Timestamp alone prevents pagination duplicates"

Timestamps can collide. Add a unique ID or sequence number, apply proper inclusive/exclusive cursor bounds, and account for concurrent writes.

### "Batch writes are always atomic"

Batches may merely reduce network round trips while still permitting partial failures. Multi-key invariants require checking explicit transaction semantics.

### "If GET sees new data, range indexes see it immediately too"

Primary records, replicas, and secondary indexes/read models may follow distinct propagation paths. Define consistency expectations per query.

### "Tenant prefixes provide sufficient security"

Tenant-prefixed keys organize data but do not replace authentication, authorization, API/batch/export access checks, or database-layer controls.

### "Having range queries means any report can run on it"

Seeking to the start of a range can be fast, yet scanning hundreds of millions of rows to aggregate still consumes heavy resources. Reporting may require preaggregation or an analytical engine.

## 15. Decision Process for a New Access Pattern

When designing a new query for a key–value store, follow this sequence:

1. **Identify inputs:** Does the API know the exact key, a prefix, or only filter predicates on values?
2. **Identify outputs:** One item, an ordered list, a time interval, or an aggregation?
3. **Determine tenant/partition scope:** Does the query run within one partition or across multiple partitions?
4. **Verify storage model:** Hash-key, ordered key, sort-key range, secondary index, or sorted structure?
5. **Design encoding:** Delimiters, escaping, zero-padding, time zone, collation, tie-breakers, sort direction.
6. **Design pagination:** Inclusive/exclusive bounds, cursor, limit, snapshot behavior, and concurrent writes.
7. **Design writes:** How source and indexes stay updated; whether transactions, outbox, or reconciliation are needed.
8. **Check skew:** Which tenants/keys run hot, and whether partitions grow too large or need bucketing/sharding.
9. **Measure on representative data:** p95/p99 latency, bytes examined, records returned, retries/throttling, and cost.
10. **Plan operations:** TTL, deletion, backups, rebuilds, migrations, access control, and data placement.

A decision matrix suitable for design documents:

| Access Pattern | Known Key Inputs | Access Path | Required Consistency | Limits / Metrics |
|---|---|---|---|---|
| View one order | tenantId + orderId | Exact GET | Must reflect authoritative state | p99 GET, hot keys |
| Customer history | tenantId + customerId + month range | Ordered index/range within group | Slight lag acceptable if UI allows | Scanned bytes, pages, index lag |
| Find orders by status | tenantId + status + day | Status-keyed index | Queue states require idempotent handling | Hot status, retries, update cost |
| Monthly report | tenant + date range | Preaggregation or analytical path | Per agreed schedule | Scan cost, backfill, freshness |

## 16. Practice Exercises

### Exercise 1 — Choosing GET vs. Range

An application needs to:

1. Fetch a shopping cart by **cartId**.
2. Retrieve a user's 50 most recent activities.
3. Find carts with a total over 1 million VND.

Specify which operations can use an exact GET, and which require an ordered access path or secondary index. If the store only supports hash-based key lookups, which queries require additional design?

### Exercise 2 — String vs. Numeric Ordering

Stored keys:

~~~text
score|3|U-1
score|12|U-2
score|100|U-3
score|25|U-4
~~~

In an ordered store using lexicographical string comparison, does the returned order match ascending numeric scores? Redesign the score component to produce the desired order, then propose a solution if scores can be negative and exceed the chosen fixed width.

### Exercise 3 — Time-Based Pagination

Three records share the timestamp **2026-11-14T08:00:00.000Z** with IDs A, B, and C. Page 1 returns A and B. If the cursor stores only the timestamp, what goes wrong on page 2? Construct a cursor using the pair **(timestamp, id)** and specify the boundary comparison.

### Exercise 4 — Hot Partition

A system stores all events with **partition key = tenantId**. One tenant drives 80% of writes, all arriving within one hour. Propose two bucketing or sharding schemes, describe how to read all of that tenant's events from the past week, and evaluate the fan-out cost.

### Exercise 5 — Distinguishing SCAN from Range

A worker runs SCAN across the entire keyspace and keeps only keys matching prefix **ordersByCustomer|T-01|C-27|202611|**. Propose an alternative access path if the DB supports ordered iterators or partition+sort keys. State the conditions under which that replacement is genuinely effective.

### Exercise 6 — Consistency When Updating Two Access Paths

An order is written to **OrdersById**, and then the **OrdersByCustomer** index is updated asynchronously via a message. A worker receives the same message twice, and an older event may arrive after a newer event. Design idempotency/version checks and a reconciliation strategy if the index misses an order.

### Exercise 7 — Product Due Diligence

Two services are both marketed as "NoSQL key–value, high performance, supports ranges." Write at least ten technical verification questions covering:

- Comparators, range scope, reverse scans, and pagination.
- Batch semantics, transactions, conditional writes, and index consistency.
- Partition limits, hot keys, TTL, snapshots, and read/write costs.

A strong answer goes beyond naming a data model. It specifies **which keys are used**, **how results are ordered**, **how much data the query scans**, **which invariants are protected**, and **what benchmark metrics prove the choice fits the workload**.

---

**Conclusion:** Exact lookups are the natural strength of the key–value model whenever the application knows the key. Range queries are only efficient when the system provides **an access path preserving the needed order within the required scope**, keys are encoded properly, and data is partitioned to avoid hot spots. When designing, also verify pagination, consistency, transactions, indexes, size limits, scan costs, and operations—none of those guarantees can be assumed merely from the "key–value" label.
