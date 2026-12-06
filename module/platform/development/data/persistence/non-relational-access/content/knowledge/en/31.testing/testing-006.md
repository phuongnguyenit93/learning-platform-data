# Testing Pagination, Ordering, and Data Mutating Between Pages

## 1. Why Must Pagination Be Tested as a Data Contract?

When displaying a list of millions of records, a Java application cannot return all data at once. APIs typically fetch one page at a time using `limit/offset`, cursors (keyset pagination), or driver-provided paging state. Tests that only assert "each page has 20 items" are insufficient: a result can be **the right size yet out of order, duplicate items, skip items, or expose another user's data**.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, pagination operations must be verified across four NoSQL storage models:

- **MongoDB** (document): filters, projections, sorts, `skip/limit`, or keyset conditions.
- **Redis** (key-value/sorted set): index ranges, scores, member ordering, and set mutations.
- **Cassandra** (wide-column): clustering key ordering within a partition and driver paging state.
- **Neo4j** (graph): `ORDER BY`, `SKIP/LIMIT`, or keyset conditions after graph queries.

The hardest challenge is **data changing between the page 1 request and the page 2 request**. Not every pagination mechanism provides a consistent snapshot across the entire browsing session. The goal of testing is to verify the **declared API contract**, distinguishing implementation defects from database consistency limits.

## 2. Concepts to Distinguish

| Concept | Meaning | Common mistake |
|---|---|---|
| Page size | Maximum records the API returns per request | Confusing driver `pageSize` with API `limit` |
| Total order | Every record has a deterministic position in the result | Sorting only by a timestamp that can tie |
| Offset pagination | Skip `offset` records then take `limit` records | Assuming offsets stay stable when records are inserted/deleted |
| Keyset/cursor pagination | Resume after the sort key of the last record | Using a non-unique field as the cursor |
| Paging state | Engine/driver token to read the next chunk of results | Treating the token as an immutable snapshot or reusing it on another query |
| Consistency | Visibility guarantee at each individual query | Equating one consistent read with consistency across an entire sequence of reads |
| Snapshot pagination | All pages come from the same result set at one point in time | Claiming snapshot semantics merely because a cursor was used |
| Good test oracle | Rule determining expected test results | Comparing against data undergoing uncontrolled concurrent writes |

**Total order** is a prerequisite for predictable pagination. For example, if two orders share the same `createdAt`, sorting only by `createdAt DESC` leaves their relative order undefined. Add a unique tie-breaker key, such as `orderId DESC` or `_id DESC`:

```text
ORDER BY createdAt DESC, orderId DESC
Pagination key = (createdAt, orderId)
```

Every page must use the **same filter, same sort order, and same key comparison rules**. For strings and timestamps, also account for collation, timezone, temporal precision, and each database's comparison semantics.

## 3. Define the API Contract Before Writing Tests

Suppose the API is:

```http
GET /orders?customerId=c42&limit=20
GET /orders?customerId=c42&limit=20&cursor=eyJ...
```

Illustrative response:

```json
{
  "items": [
    {
      "orderId": "o-102",
      "createdAt": "2026-11-28T10:30:00Z",
      "status": "PAID"
    }
  ],
  "hasNext": true,
  "nextCursor": "opaque-token"
}
```

Specify clearly:

1. **Filter:** every item in `items` must belong to the exact `customerId`, tenant, and secondary filters.
2. **Order:** `createdAt DESC`, then `orderId DESC` on ties; the secondary key must be unique within the dataset scope.
3. **Size:** `1 <= limit <= maxLimit`; pages must never exceed `limit`.
4. **Continuation:** if `hasNext=true`, `nextCursor` is valid and usable; if `hasNext=false`, no further cursor is required.
5. **Completeness:** traversing static data yields no duplicates and no skipped records.
6. **Mutating data:** declare whether the contract is **best-effort/live view**, **high-water mark**, or **consistent snapshot**; never assume all three are equivalent.
7. **Cursor protection:** server-generated cursors bound to filter/sort/tenant, with expiration, rejected if tampered with or used in the wrong context.
8. **Time bounds:** queries must have timeouts and resource limits; deep paging must not hang the API indefinitely.

A common choice for continuously updated feeds is **keyset on an immutable creation key**, with the contract: subsequent pages return records whose keys are smaller than the previous page's last key. Newly inserted data with larger keys will not intrude into already-visited pages; however, there is no full snapshot guarantee if keys change, backdated records are inserted, or items are deleted.

## 4. Preparing Purposeful Fixtures

Fixtures should include situations that simple tests miss. Example initial list within the same tenant:

| ID | createdAt (UTC) | status | Notes |
|---|---|---|---|
| `o-09` | 2026-11-28 12:00:00 | PAID | Newest |
| `o-08` | 2026-11-28 11:00:00 | PAID | Same timestamp as two other records |
| `o-07` | 2026-11-28 11:00:00 | NEW | Tests secondary key |
| `o-06` | 2026-11-28 11:00:00 | NEW | Tests secondary key |
| `o-05` | 2026-11-28 10:00:00 | PAID | Middle page |
| `o-04` | 2026-11-28 09:00:00 | NEW | Middle page |
| `o-03` | 2026-11-28 08:00:00 | PAID | Last page |
| `o-02` | 2026-11-28 07:00:00 | NEW | Last page |
| `o-01` | 2026-11-28 06:00:00 | PAID | Oldest |

With `limit=3`, the exact order is:

```text
Page 1: o-09, o-08, o-07
Page 2: o-06, o-05, o-04
Page 3: o-03, o-02, o-01
Page 4: none (if the client still requests)
```

Also add a record belonging to **another tenant** with a timestamp newer than `o-09`; it must never appear. Prepare some Vietnamese accented strings, `null` values, and same-millisecond timestamps in dedicated tests if the schema allows them.

To keep tests repeatable:

- Use **fixed timestamps** instead of `Instant.now()` when seeding data to avoid unstable ordering.
- Each test owns an independent set of keys/collections/partitions or performs explicit cleanup.
- Begin concurrent mutations only at a controlled point, such as immediately **after page 1 returns**.
- Use the same filter/sort as the real query; never compute expected results using the exact pagination algorithm under test.
- If the API uses signed, expiring cursors, **fix the clock** or test via TTL config to verify token expiry without long `sleep` calls.

## 5. Invariants to Assert on Every Page

For a static dataset with total ordering, tests should verify:

```text
0 <= items.size() <= pageSize
Every item satisfies filter + tenant
Every adjacent pair has the right order (no unexpected increases)
No duplicate IDs across all pages
Set of IDs across all pages = expected ID set
If hasNext = true: nextCursor is present, and the cursor continues accurately
If hasNext = false: no further records remain beyond the boundary
Maximum number of requests is bounded; never fall into a repeating cursor loop
```

Example comparing newest-to-oldest:

```java
// OrderDto items collected across all pages on a static fixture.
for (int i = 1; i < items.size(); i++) {
    OrderDto previous = items.get(i - 1);
    OrderDto current = items.get(i);

    int byTime = previous.createdAt().compareTo(current.createdAt());
    boolean ordered = byTime > 0
        || (byTime == 0
            && previous.orderId().compareTo(current.orderId()) > 0);

    assertTrue(ordered, "Order must be strictly descending with no duplicate keys");
}

assertEquals(
    items.size(),
    items.stream().map(OrderDto::orderId).distinct().count()
);
```

This snippet assumes `OrderDto` is declared with record-style getters and `orderId` compares lexicographically matching database rules. If the DB applies a different collation or `orderId` is binary, the test's comparison must use the matching comparator.

Beyond data invariants, check:

- Cases for **0**, **1**, **`limit - 1`**, **`limit`**, **`limit + 1`**, and many pages.
- `limit=0`, negative numbers, non-numeric values, exceeding the maximum, and omitting `limit`.
- Both ascending and descending orders if supported by the API, including tie-breakers.
- Empty/malformed/tampered/expired cursors and cursors from another tenant/filter.
- Projected responses: still include sufficient keys to construct cursors without leaking internal fields outside the API.
- Concurrent requests using the same cursor: if the contract supports read retries, they should yield equivalent results on static data.
- Large records and small final pages; never pull unbounded records into Java before slicing.

## 6. Offset Pagination: Testing Shifted Records

With offset:

```sql
-- Pseudocode: actual syntax depends on NoSQL engine
ORDER BY createdAt DESC, orderId DESC
SKIP 3 LIMIT 3
```

Suppose page 1 returned `[o-09, o-08, o-07]`. **Before reading page 2**, insert `o-10`, newer than all others:

```text
Before insert: [09,08,07 | 06,05,04 | 03,02,01]
After insert:  [10,09,08 | 07,06,05 | 04,03,02 | 01]
Page 2 offset=3: [07,06,05]
                  ^^ o-07 already appeared on page 1
```

As a result, `o-07` appears twice, even though each individual query returned the exact set at its execution instant. If `o-09` is deleted before page 2:

```text
After delete: [08,07,06 | 05,04,03 | 02,01]
Page 2 offset=3: [05,04,03]
                  ^ o-06 was skipped
```

**Tests must declare expectations clearly:** with offset pagination on mutating data, duplicates/skips may be an accepted limitation. If the product requires zero duplicates/skips under inserts/deletes, change the pagination strategy or provide snapshots; tests cannot endow offset pagination with properties the design lacks.

Additionally, use a 100,000-record fixture and test deep pages; large `skip`/offsets may force the database to scan, sort, or skip many elements. Measure query plans, p95 latency, and resources rather than judging performance solely by the number of returned records.

## 7. Keyset Pagination: Testing Key Boundaries

With descending order by `createdAt, orderId`, suppose the last record on the previous page was:

```text
lastCreatedAt = 2026-11-28T11:00:00Z
lastOrderId   = "o-07"
```

The right condition for the next page is:

```sql
WHERE createdAt < :lastCreatedAt
   OR (createdAt = :lastCreatedAt AND orderId < :lastOrderId)
ORDER BY createdAt DESC, orderId DESC
LIMIT :limit
```

Specifically check common mistakes:

| Implementation | Bug |
|---|---|
| Only `createdAt < lastCreatedAt` | Skips `o-06` sharing the same timestamp |
| `createdAt <= lastCreatedAt` without secondary key | Duplicates boundary records |
| Mixing `>` with `DESC` | Moves in the wrong direction, returning unexpected older/newer records |
| Secondary key in filter but omitted from `ORDER BY` | Cursor boundary does not match result ordering |
| Non-unique or mutable ID | Duplicate/skipped records |
| Rounding timestamps when encoding cursor | Records in the same milli/microsecond get misgrouped |

### 7.1. Inserts, Deletes, and Updates with Keyset

Suppose page 1 `[o-09, o-08, o-07]` was read:

| Mutation before page 2 | Expected behavior under descending keyset | What to test |
|---|---|---|
| Insert `o-10` newer than `o-09` | Does not appear on later pages of the current traversal | New results do not intrude ahead of the cursor |
| Insert `o-05b` with key smaller than `o-07` | May appear on a later page | Does the live-view contract permit records born "behind" the cursor? |
| Delete `o-07` (last record of page 1) | Can still continue from the saved cursor values | Does not require looking up the cursor's anchor record |
| Delete `o-06` | Next page naturally fills with remaining records | No phantom gaps or loops |
| Update status not affecting sort/filter | Record may return newer content | Separate membership correctness from value consistency |
| Modify `createdAt`/sort key | Record may cross boundary and be skipped or duplicated | Requires key-immutability policy or snapshot |
| Modify filtered field (e.g., status) | Membership can change between pages | Declare and test live-view semantics |

**Keyset does not automatically create a snapshot.** If you need "export the exact list as of start time," use a different mechanism: a supported time-bounded read snapshot, a properly business-defined watermark, a fixed ID set, or an export/materialized job. A watermark blocks only certain new entries; it does not freeze deletes or updates to sort/filter keys.

### 7.2. Testing That the Cursor Is Independent of the Anchor Record

A buggy implementation might store only the last record's ID in the cursor and then look up that record on the next page to read its timestamp. If that anchor record is deleted, the API throws an error or restarts from page 1. Test: fetch page 1, **delete the last record**, reuse the cursor, and verify traversal continues from the two keys stored in the cursor (if that is the API contract).

The cursor token should be a verified opaque structure—e.g., containing version, exact key pair, sort direction, filter hash, tenant, and expiry—signed with HMAC or equivalent to detect tampering. Do not treat Base64 as an authentication mechanism.

## 8. MongoDB Integration Test Example with Java and JUnit 5

This example tests **the actual keyset algorithm against MongoDB**, without simulating sort behavior using a Java list. It assumes the project has JUnit 5, MongoDB Java Sync Driver, and Testcontainers MongoDB, with Docker available at runtime. The container uses an illustrative version; in real projects, pick a version matching your deployment environment.

### 8.1. Sample Repository Using `limit + 1` to Detect the Next Page

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Projections.*;
import static com.mongodb.client.model.Sorts.*;

import com.mongodb.client.MongoCollection;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.ObjectId;

record OrderCursor(Date createdAt, ObjectId id) {}
record OrderPage(List<Document> items, OrderCursor next, boolean hasNext) {}

final class OrderPages {
    static OrderPage read(
            MongoCollection<Document> orders,
            String customerId,
            int limit,
            OrderCursor after) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        Bson filter = eq("customerId", customerId);
        if (after != null) {
            filter = and(filter, or(
                lt("createdAt", after.createdAt()),
                and(
                    eq("createdAt", after.createdAt()),
                    lt("_id", after.id())
                )
            ));
        }

        List<Document> rows = orders.find(filter)
            .projection(include("_id", "createdAt", "status"))
            .sort(orderBy(
                descending("createdAt"),
                descending("_id")
            ))
            .limit(limit + 1)
            .into(new ArrayList<>());

        boolean hasNext = rows.size() > limit;
        List<Document> items = new ArrayList<>(
            rows.subList(0, Math.min(limit, rows.size()))
        );

        OrderCursor next = null;
        if (hasNext) {
            Document last = items.get(items.size() - 1);
            next = new OrderCursor(
                last.getDate("createdAt"),
                last.getObjectId("_id")
            );
        }
        return new OrderPage(items, next, hasNext);
    }
}
```

The example keeps `ObjectId` and `Date` in an **internal cursor structure for testability**. A real HTTP API should serialize the cursor into an authenticated token bound to the filter and tenant. The sample helper does not implement token protection, timeouts, or authorization checks; API-level contract tests must cover those.

### 8.2. Static Data Test with Tied Timestamps

```java
import static org.junit.jupiter.api.Assertions.*;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import org.bson.Document;
import org.bson.types.ObjectId;
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class MongoOrderPaginationIT {
    @Container
    static MongoDBContainer mongo =
        new MongoDBContainer(DockerImageName.parse("mongo:7.0"));

    private static ObjectId id(int value) {
        return new ObjectId(String.format("%024x", value));
    }

    @Test
    void visitsEveryDocumentOnceWhenTimestampsTie() {
        try (MongoClient client = MongoClients.create(
                mongo.getReplicaSetUrl())) {

            MongoCollection<Document> orders =
                client.getDatabase("pagination_it")
                    .getCollection("orders_static");
            orders.deleteMany(new Document());

            Date sameTime = new Date(1_700_000_000_000L);
            for (int i = 1; i <= 6; i++) {
                orders.insertOne(new Document("_id", id(i))
                    .append("customerId", "c42")
                    .append("createdAt", sameTime)
                    .append("status", "NEW"));
            }
            orders.insertOne(new Document("_id", id(99))
                .append("customerId", "other-tenant")
                .append("createdAt", sameTime));

            List<ObjectId> seen = new ArrayList<>();
            OrderCursor cursor = null;
            boolean hasNext;

            do {
                OrderPage page =
                    OrderPages.read(orders, "c42", 2, cursor);
                assertTrue(page.items().size() <= 2);

                for (Document row : page.items()) {
                    seen.add(row.getObjectId("_id"));
                }
                cursor = page.next();
                hasNext = page.hasNext();
            } while (hasNext);

            assertEquals(
                List.of(id(6), id(5), id(4), id(3), id(2), id(1)),
                seen
            );
            assertEquals(6, new HashSet<>(seen).size());
        }
    }
}
```

This is an **integration** test because the query executes against real MongoDB inside a container. CI pipelines may need Docker access configured. You can add tests creating the `{customerId:1, createdAt:-1, _id:-1}` index and analyzing `explain` to verify performance, though page correctness must not depend solely on whether the index exists.

### 8.3. Testing Mutations Between Page 1 and Page 2

Add to the same test class (using a separate collection to avoid affecting other tests):

```java
@Test
void newlyInsertedHeadDoesNotReappearAfterCursor() {
    try (MongoClient client = MongoClients.create(
            mongo.getReplicaSetUrl())) {

        MongoCollection<Document> orders =
            client.getDatabase("pagination_it")
                .getCollection("orders_mutating");
        orders.deleteMany(new Document());

        Date base = new Date(1_700_000_000_000L);
        for (int i = 1; i <= 4; i++) {
            orders.insertOne(new Document("_id", id(i))
                .append("customerId", "c42")
                .append("createdAt", base)
                .append("status", "NEW"));
        }

        OrderPage first = OrderPages.read(orders, "c42", 2, null);
        assertEquals(
            List.of(id(4), id(3)),
            first.items().stream()
                .map(d -> d.getObjectId("_id")).toList()
        );

        // A new order placed ahead of the already-read page boundary.
        orders.insertOne(new Document("_id", id(5))
            .append("customerId", "c42")
            .append("createdAt", new Date(base.getTime() + 1000))
            .append("status", "NEW"));

        // Immediately delete the anchor record; cursor must use retained key values.
        orders.deleteOne(new Document("_id", id(3)));

        OrderPage second =
            OrderPages.read(orders, "c42", 2, first.next());
        assertEquals(
            List.of(id(2), id(1)),
            second.items().stream()
                .map(d -> d.getObjectId("_id")).toList()
        );
        assertFalse(second.hasNext());
    }
}
```

Place this test method **inside the `MongoOrderPaginationIT` class** from Section 8.2, before the closing `}`; it reuses `mongo` and the `id` helper. The test verifies two properties: a new ID at the head does not intrude into subsequent pages, and deleting the anchor record does not invalidate the cursor. It does **not** verify snapshot semantics across arbitrary data mutations.

## 9. Redis: Testing Sorted Sets with Tied Scores and Mutating Members

Redis has no single universal pagination command for all data types. For ordered lists, **sorted sets** are commonly used:

```redis
ZADD orders:feed 100 o-09 90 o-08 90 o-07 90 o-06 80 o-05
ZRANGE orders:feed 0 2 REV WITHSCORES
ZRANGE orders:feed 3 5 REV WITHSCORES
```

Since Redis 6.2, `ZRANGE ... REV` can retrieve descending order. For members sharing the same score, Redis breaks ties lexicographically by member, and reverse traversal reverses that tie-break order accordingly. **Tests must not assume tied results follow insertion order.**

Scenarios to test:

1. Multiple members with the same score, where a tied group straddles a page boundary.
2. Inserting a member with a higher score between page 1 and page 2: offset/rank pagination may repeat items.
3. `ZREM` on a member before page 2: offset pagination may skip items.
4. `ZADD` updating the score of an already-read or unread member: the member may cross boundaries.
5. Member removed from the sorted set while its detail record still remains in another hash (or vice versa); the API must handle missing references.
6. Multiple clients updating the same sorted set: test order and membership per the live-view contract.

If using keyset pagination by score, **storing only the score is insufficient** when multiple members share scores. You need a strategy handling tied members—such as a cursor holding `(score, member)` and querying the combined order accurately, or designing keys with naturally unique ordering. Redis does not provide a SQL-equivalent `(score, member)` keyset filter across all versions/structures, so test your specific implementation method rather than writing a `BYSCORE` command and assuming ties are solved. Do not pack both score and ID into a single floating-point number if precision loss is possible.

**Do not use `SCAN` as stable pagination for UI.** `SCAN` is a cursor-based keyspace iterator that can return varying counts or duplicates while the dataset mutates; it provides no product ordering. Use `SCAN` only for traversal/batch tools with appropriate contracts and duplicate handling.

## 10. Cassandra: Testing Paging State, Partitions, and Consistency

Cassandra serves queries based on partition keys and clustering keys. Example table:

```sql
CREATE TABLE orders_by_customer (
    customer_id text,
    created_at timestamp,
    order_id timeuuid,
    status text,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
```

With `WHERE customer_id = ?`, rows within a partition are organized in clustering order. **Do not assume Cassandra supports arbitrary `ORDER BY` across multiple partitions or by a non-clustering field.**

Pagination with DataStax Java Driver 4 uses the query's paging state. The following snippet illustrates handling **one page of an `AsyncResultSet`**, rather than fetching all results and slicing in Java:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionStage;

SimpleStatement stmt = SimpleStatement.builder(
        "SELECT order_id, created_at, status " +
        "FROM orders_by_customer WHERE customer_id = ?")
    .addPositionalValue(customerId)
    .setPageSize(20)
    .build();

CompletionStage<AsyncResultSet> stage = session.executeAsync(stmt);
stage.thenAccept(result -> {
    List<String> ids = new ArrayList<>();
    result.currentPage().forEach(row ->
        ids.add(row.getUuid("order_id").toString())
    );

    boolean more = result.hasMorePages();
    // Build response from ids; paging state must be managed by the API layer
    // when paging across multiple HTTP requests.
});
```

In a real API, if continuation tokens are needed, extract the driver-provided paging state and reapply it to **the exact same statement, parameters, consistency, and context**; verify version compatibility and protect the token. The snippet above illustrates **reading a single page**, not an HTTP token-passing implementation.

Key tests for Cassandra:

- Next pages across **many records in the same partition**; check first/last elements and zero duplicates on static data.
- Paging state used with a different query/filter, partition, or tenant; the API must reject cross-context reuse.
- Data mutating between pages: paging state **is not a consistent snapshot**, so verify acceptable behavior.
- A failing replica and varying consistency levels; separate `UnavailableException`, timeouts, and client errors.
- Configured page size does not equal HTTP record count if the application layer automatically fetches subsequent pages.
- Large partitions, tombstones, or skewed data: test timeouts and cost on deep pages.
- Queries with tied timestamps: secondary clustering key `order_id` ensures deterministic order per the declared comparator.

Concurrent writes/inserts between reads can cause page results not to reflect a single instant; if the business needs snapshots, a dedicated result-set storage or consistency mechanism must be designed and tested.

## 11. Neo4j: Testing `ORDER BY`, Keyset, and Graph Fan-Out

Query with deterministic ordering and tenant/customer filter:

```cypher
MATCH (o:Order {customerId: $customerId})
RETURN o.orderId AS orderId, o.createdAt AS createdAt, o.status AS status
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit
```

Next page using keyset:

```cypher
MATCH (o:Order {customerId: $customerId})
WHERE o.createdAt < $afterCreatedAt
   OR (o.createdAt = $afterCreatedAt AND o.orderId < $afterOrderId)
RETURN o.orderId AS orderId, o.createdAt AS createdAt, o.status AS status
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit
```

Use the first query when no cursor is supplied. If `orderId` is a string, comparison conditions must match actual ordering rules and data types. Inspect plans with `EXPLAIN`/`PROFILE` on large datasets and create indexes matching the query.

Unlike document queries, a graph query can produce **multiple rows for the same node** due to multiple relationships:

```cypher
MATCH (o:Order)-[:HAS_ITEM]->(i:Item)
RETURN o.orderId AS orderId
ORDER BY orderId DESC
LIMIT 20
```

If an order has 10 line items, `LIMIT 20` limits **rows after `MATCH`**, not guaranteeing 20 distinct orders. Tests must catch fan-out duplication bugs, and implementations may need to select order nodes first before querying details, or place `DISTINCT`/aggregation properly relative to sorting.

A Neo4j test suite should include:

- Two nodes with the same timestamp and unique `orderId`s; paginate across the tie boundary.
- A node with multiple relationships; verify orders are not duplicated in the list.
- Adding/removing relationships between pages; determine whether membership is affected.
- Modifying a node's sort field; document duplicates/skips that can arise under live keyset.
- Writer/reader switches in a cluster; verify transaction retries and data freshness per requirements.
- Deep traversals/high fan-out graphs; measure query plans and timeouts rather than just counting returned items.

## 12. Dynamic Data Test Matrix

A compact matrix applicable across each NoSQL engine and pagination mechanism:

| ID | Mutation between page 1 and 2 | Offset | Keyset | Paging state |
|---|---|---|---|---|
| D1 | No change | No duplicates/no skips | No duplicates/no skips | No duplicates/no skips for query and static data |
| D2 | Insert ahead of boundary | Can duplicate | Usually does not intrude into later pages | Engine-dependent; do not assume snapshot |
| D3 | Delete ahead of boundary | Can skip | No offset shift compensation needed | Engine-dependent |
| D4 | Insert behind boundary | Can appear | Can appear | Engine-dependent |
| D5 | Modify primary sort key of a record | Can duplicate/skip | Can duplicate/skip | Engine-dependent |
| D6 | Multiple records share primary sort key | Unstable without tie-breaker | Skips if cursor lacks tie-breaker | Verify clustering/ordering accordingly |
| D7 | Boundary record deleted | Offset proceeds by current position | Can proceed via key pair stored in token | Verify actual driver behavior |
| D8 | Replica/node failover between two pages | Can error or change results | Can error or change results | Can error or require valid token/restart |

The table describes **risks and tendencies**, not universal guarantees across all databases. Every test must document consistency level, mutation timing, key types, node routing, and the agreed API expectations.

### 12.1. Reproducible Concurrent Tests

Do not let two threads race freely and claim skips/duplicates are bugs; that produces flaky tests. Use explicit barriers:

```mermaid
sequenceDiagram
    participant T as Test controller
    participant R as Reader
    participant W as Writer
    participant D as NoSQL
    T->>R: Read page 1
    R->>D: Query 1
    D-->>R: items + cursor
    R-->>T: Page 1 complete
    T->>W: Apply planned mutation
    W->>D: Insert / update / delete
    D-->>W: Written per configured consistency
    W-->>T: Mutation confirmed
    T->>R: Read page 2 with cursor
    R->>D: Query 2
    D-->>R: Page 2
    R-->>T: Results to check against contract
```

Here each step advances only after the prior operation confirms success per the required write policy. With asynchronous replication or weak consistency, separate "write ACKed" tests from "write visible on read path" tests to avoid misinterpreting propagation delay.

### 12.2. Modifying Filtered Fields and Sort Keys

Do not test only inserts/deletes. For example, with filter `status=PAID`: after page 1, change `o-06` from `NEW` to `PAID`. If its sort key falls behind the cursor, a live view may include it on page 2. If `o-08` changes from `PAID` to `CANCELLED`, it was already seen on page 1 even though it no longer belongs to the new set. Do not conclude "snapshot is broken" if the API never promised snapshot semantics.

For creation keys like `createdAt`, it is best to forbid updates after creation and use an immutable secondary key. Even with immutable sort keys, **deletes, backfills, and filter-field updates** can still change the result set.

## 13. Testing Cursors as a Security and Reliability Boundary

Cursors often encode information sufficient to resume a query. API tests must treat cursors as untrusted input, even on internal-only endpoints.

| Case | Expected API result |
|---|---|
| Valid token, matching tenant/filter/sort | Returns next page in the right direction |
| Token with one altered character or bad signature | Returns validation error per contract, e.g., HTTP 400 |
| Tenant A's token used for Tenant B | Rejected; leaks zero Tenant A data |
| Token for `PAID` filter used with `NEW` | Rejected or starts fresh traversal per contract; never silently mixes |
| Expired token | Returns expiration error or restart prompt with clear error code |
| Token from another schema/version | Handled per compatibility policy; never parsed arbitrarily |
| Abnormally large `limit` | Capped at server maximum |
| Very long, malformed, or unusual Unicode token | Rejected fast without excessive CPU/heap in parser |
| Reusing a valid cursor on static data | Consistent results per contract |
| Old cursor used after schema/query migration | Reports incompatibility or supports tested migration |

When comparing cursors in tests, do not depend on **internal encoded contents** if the API specifies opaque tokens; instead verify next-page behavior and responses to invalid tokens. Add dedicated unit tests for versioned, TTL-bound token signing and decoding.

Avoid returning raw unprotected database paging state when it exposes internal info, tenant data, or queries; wrap tokens according to the API contract with bounded lifetimes.

## 14. Testing Multi-Page Consistency

Different product requirements exist and must be distinguished before evaluating results:

| Contract | Meaning | How to test |
|---|---|---|
| **Live/best effort** | Later pages reflect current data and cursor boundary | Controlled inserts/deletes/updates; assert only promised invariants |
| **High-water mark** | Exclude records with keys greater than the initial mark | Insert new data after starting; verify excluded if key exceeds mark |
| **Snapshot** | Record set and values frozen at snapshot time/mechanism | Capture expected set at start; insert/delete/update and verify pages reflect snapshot |
| **Batch export** | Scan full dataset per export rules with checkpoint/restart | Track IDs, checkpoints, dedup, completeness, and resume capability |

**High-water mark does not solve deletions/updates.** If a record is deleted after start time, capping the upper key does not guarantee reading old values back. Likewise, backdated inserts can create records below the mark and enter the traversal.

If true snapshots are required, also verify:

1. Snapshot point-in-time is clearly defined with bounded lifetime.
2. Pages 1–N execute within the exact snapshot/context created.
3. Concurrent writes do not alter membership or values as defined by the snapshot.
4. Expired snapshots fail clearly rather than silently switching to live data.
5. Resource limits protect long-lived snapshots, especially for large exports.

Do not assume MongoDB `readConcern=majority`, Cassandra consistency level `QUORUM`, or a Neo4j bookmark automatically provides a snapshot across multiple HTTP requests; they address different consistency aspects. Specific snapshot mechanisms must be verified against database version, transaction model, and client lifecycle.

## 15. Testing Performance and Deep-Page Queries

A system may return accurate data yet crawl on deep pages, especially as record counts grow or many keys share the same sort value.

| Metric | Why it is needed |
|---|---|
| p50/p95/p99 latency by page depth | Detect latency growth during deep traversal |
| Database rows/documents scanned | Verify filters/indexes and avoid excess scanning |
| Network bytes and JVM allocation | Avoid fetching everything and slicing in Java |
| Queries/round-trips per HTTP request | Detect N+1 or uncontrolled fetching |
| Java CPU/heap/GC | Catch oversized page sizes or retained pages |
| Timeouts and retries | Catch dropped requests from retries or failovers |
| Cursor validation errors | Detect expired/mismatched tokens in operations |

Example comparison on 100,000 orders:

- Offsets 0 / 1,000 / 50,000 at fixed `limit=50`.
- Keyset page 1 and deep pages using valid cursors at fixed `limit=50`.
- Pages with many tied timestamps.
- Pages with small projections vs. pages with large blob/array fields.
- Reads during a slow NoSQL node or failover, comparing responses and latency.

Keep data distribution, tenant, indexes, concurrency, and consistency level identical so results are comparable. Inspect real plans: MongoDB `explain`, Neo4j `PROFILE`, controlled Cassandra metrics/tracing, and Redis latency/command metrics by key structure. Never promise keyset is always faster for every query: indexes and data models often dominate cost.

## 16. Recommended Test Suite Structure

Apply targeted test layers:

| Layer | Scope | Examples |
|---|---|---|
| Unit test | Cursor encode/decode, comparators, input bounds | Token altered by one byte must be rejected |
| Contract/API test | HTTP status, schema, filters, page size, `nextCursor` | Tenant B cannot read Tenant A data |
| Integration test | Real queries on MongoDB/Redis/Cassandra/Neo4j | Ties across boundaries and last pages |
| Concurrency test | Mutations between pages at fixed sync points | Insert at head, delete anchor, mutate sort key |
| Property-based test | Fixed-seed random data with many ties | On static data, every ID appears exactly once |
| Failure/chaos test | Timeouts, failovers, unavailable replicas/nodes | Never returns bad cursors or uncontrolled duplicates |
| Performance test | Many records, deep pages, varied page sizes | p95 and scanned records within budget |

### 16.1. Property-Based Testing for Static Data

Generate datasets with `N=0..1000`, timestamps drawn from a small pool (to intentionally force ties), unique IDs, and multiple tenants. For each seed:

1. Compute expected order on the fixed dataset using an independent comparator.
2. Call repository/API page-by-page until `hasNext=false`, with an iteration cap to guard against stuck cursors.
3. Concatenate results, compare completely against the expected list, and assert zero duplicate IDs.
4. Repeat with page sizes: 1, 2, 3, 7, 20, 100, and boundary cases.
5. On failure, log seed, filter, sort, cursor, and relevant IDs for reproduction.

This is a useful **metamorphic test**: on a static dataset, concatenating pages of size 1 or 20 must yield **the exact same global order**, differing only in page split points. If results differ, a cursor may be dropping ties or different reads may use inconsistent comparators.

## 17. Practice: Continuously Mutating Order List

**Context:** A Java application exposes `GET /orders` backed by MongoDB to list a customer's orders ordered by `createdAt DESC, _id DESC`, defaulting to 20 records/page. The endpoint accepts a cursor while the system continuously writes new orders.

### Part A — API Design and Fixture

1. Write the contract for `limit`, `hasNext`, `nextCursor`, ordering, and invalid token handling.
2. Seed 45 records for Tenant A and 5 records for Tenant B. Deliberately give 15 records identical timestamps and place ties across page boundaries.
3. Create a test index serving the filter and sort: `{customerId:1, createdAt:-1, _id:-1}`.
4. Return projections containing only `_id`, `createdAt`, `status`, and genuinely needed fields.
5. Write tests comparing the full expected ID list when `limit=1`, `7`, `20`, `100`.

### Part B — Mutation Testing

| Scenario | Action after first page | Expectation under live keyset |
|---|---|---|
| M1 | Insert order newer than all existing ones | Does not appear on later pages |
| M2 | Insert order whose key falls behind the cursor | May appear on a later page |
| M3 | Delete the first page's anchor record | Page 2 continues by saved keys |
| M4 | Delete a record on a later page | Returns remaining records in order |
| M5 | Modify `status` not in filter/sort | Membership unchanged, value may be newer |
| M6 | Modify `createdAt` moving record across boundary | Observe and document limitation; consider key immutability |
| M7 | Use Tenant A's cursor with Tenant B | Rejected with zero cross-tenant leakage |

### Part C — Mechanism Comparison

Switch one API variant to offset pagination, run mutations M1 and M3, and explain the differences. Then choose an analogous structure in Redis sorted sets, Cassandra, or Neo4j and demonstrate the tie/mutation cases on the second database. Compare practical trade-offs between the two storage models, especially ordering accuracy and snapshot guarantees.

### Part D — Acceptance Criteria

- No duplicate or skipped IDs when data is **static**.
- Accurate total ordering, including records with identical timestamps.
- Valid cursors advance reliably; wrong tenant/filter/sort and forged tokens are rejected.
- Behavior under mutating data matches the declared contract with proving tests.
- Logs/metrics cover cursor errors, query timeouts, and deep-page cost.
- Tests use deterministic seeds and mutations and run repeatably in CI.

## 18. Mistakes to Avoid

| Mistake | Symptom | Fix |
|---|---|---|
| Sorting by timestamp alone | Records skipped when timestamps tie | Add a unique tie-breaker and compare both keys |
| Using `<=` in cursor without tie condition | Anchor record duplicated | Use strict boundaries and proper secondary keys |
| Testing only the first page | Misses boundary bugs | Test all pages, the last page, and empty pages |
| Offset on continuously written data while expecting snapshot | Duplicate/skipped IDs across pages | Define explicit live contract or use snapshot mechanism |
| Using Redis `SCAN` for ordered lists | Order unguaranteed, duplicates possible | Use an appropriate sorted structure |
| Assuming Cassandra paging state is a snapshot | Wrong expectations under concurrent writes | Test actual behavior; define consistency contract |
| Neo4j `MATCH` producing multiple rows per node | Returns fewer distinct entities than `limit` | Define pagination unit; prevent fan-out |
| Fetching all data and slicing in Java | Small response but high IO and heap | Apply limits/fetching at database and driver |
| Cursor tokens not bound to tenant/filter | Wrong access or data leakage | Sign and validate token context |
| Testing dynamic data with random timing | Flaky, unreproducible | Barriers, fixed clocks/seeds, controlled fixtures |
| Calling unnecessary `count(*)` on every page | Wastes resources and total quickly stales | Use `limit + 1` or separately budgeted counts |

## 19. End-of-Lesson Checklist

- [ ] Total order and unique secondary key exist.
- [ ] Queries and cursors use identical filter, direction, and comparator.
- [ ] Tested full page-size boundaries and last pages.
- [ ] Tested tied timestamps, null/encoding/collation per schema.
- [ ] Tested static data: zero duplicates, zero skips, stable order.
- [ ] Tested inserts, deletes, updates after page 1 using explicit sync points.
- [ ] Live view, watermark, or snapshot contract explicitly stated.
- [ ] Cursors authenticated, bound to tenant/filter, and expiration handled.
- [ ] Verified specifics of MongoDB, Redis, Cassandra, or Neo4j in use.
- [ ] Measured deep pages, query plans, timeouts, round-trips, and memory.
- [ ] Integration tests exist against real databases or appropriate containers.
- [ ] Tests are reproducible and provide sufficient diagnostics on failure.

## 20. Conclusion

Effective pagination testing must verify **ordering**, **page boundaries**, **cursor integrity**, and **behavior under mutating data**. On static data, you can demand complete, duplicate-free results. On continuously changing data, you must choose a concrete consistency contract and write tests matching what the database and API design genuinely guarantee.

With Java accessing MongoDB, Redis, Cassandra, and Neo4j, the same concept of "next page" can rely on completely different mechanisms. Understanding each mechanism's limits, running controlled mutation tests, and verifying multi-page traversals prevents silent defects that first-page-only tests can never catch.
