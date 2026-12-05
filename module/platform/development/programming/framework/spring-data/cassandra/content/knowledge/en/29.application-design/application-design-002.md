# Designing APIs Aligned with Query Patterns and Cursors

A data-listing API looks simple at first glance: the client calls `GET /listings?page=3&size=20`, the backend queries the database, and it returns a JSON array. With Apache Cassandra, the approach of "creating a normalized table and letting the API filter, sort, and jump to arbitrary pages" is usually **incompatible with the distributed data model**. Cassandra distributes data based on the **partition key**, orders rows within a partition by **clustering columns**, and supports **paging state** to resume reading; it does not provide cheap, general-purpose offset-based pagination like many SQL applications use.

Good design starts from **the questions the API must answer**, then derives the tables, keys, CQL queries, data bounds, and cursor contract. A cursor is a **continuation marker for a specific query path**, not an arbitrary page number that can be swapped across filters, users, and tables.

This lesson belongs to the **Application Design** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module covers Apache Cassandra access using entity mapping, Repositories, `CassandraTemplate`, and CQL; it emphasizes query-driven table design, partition keys, consistency levels, pagination, and performance in a distributed system. This lesson moves from the **HTTP API contract** to the **data model**, then illustrates Java Driver 4.x, Spring Data Cassandra, and operational considerations when implementing cursors.

**After this lesson, you will be able to:**

1. Translate product use cases into a list of **access patterns** and design Cassandra tables tailored to each pattern.
2. Distinguish `partition key`, `clustering order`, `LIMIT`, driver page size, paging state, and offset.
3. Propose a REST contract with `limit`/`cursor`/`hasMore`/`nextCursor` tailored to Cassandra.
4. Design an **opaque cursor** bound to tenant, filters, sort, query/schema version, and expiration; protected by a cryptographic signature.
5. Read a page with Java Driver `AsyncResultSet` or use Spring Data `Slice`/`CassandraPageRequest` when supported by the API/version.
6. Avoid designs that jump to page N, run `COUNT(*)` on large datasets, use `ALLOW FILTERING`, or attempt cluster-wide sorting.
7. Handle **time-bucketed partitions**, multiple partitions, data changes between pages, expired cursors, and access errors.
8. Test security, paging continuity, query load, and timeouts in environments with concurrent writers.

## 1. Start with API Use Cases, Not Entities

Suppose a rental listing management system has these screens:

| Use Case | Expected API | Actual Question |
| --- | --- | --- |
| View details of one listing | `GET /v1/listings/{id}` | Find one exact listing by ID |
| View recent listings for a tenant | `GET /v1/tenants/{tenantId}/listings?day=...` | Listings of tenant X on day D, newest first |
| View listings by host | `GET /v1/hosts/{hostId}/listings` | Listings by host, paginated |
| View status of a booking | `GET /v1/bookings/{bookingId}` | Read status by a primary key |
| Look up listings by area | `GET /v1/areas/{areaId}/listings` | Listings by area, which sort order? |
| Full-text search | `GET /v1/listings/search?q=...` | Arbitrary text search/filters, not a simple Cassandra key lookup |

A single normalized relational schema generally **cannot serve all of these queries efficiently**. Cassandra encourages **one table or a group of tables designed for one or a few well-structured access patterns**.

### Four Required Questions for Every Endpoint

1. Which keys does the client **know upfront**? Tenant, host, day, ID, area, or only a search keyword?
2. Can the result be returned from **a single partition** or must it read multiple partitions?
3. Is the ordering defined by a **clustering key** or does it require arbitrary sorting outside the storage layout?
4. What is the maximum number of **rows, partitions, bytes, and time** a single request is allowed to read?

If you cannot answer these four questions, do not rush to add `page` or `sort` parameters to the endpoint.

## 2. Cassandra's Query-First Model

In an RDBMS, developers might start with a `Listing` table and add indexes for queries later. Cassandra has distributed constraints that must be respected:

- The **partition key** determines where data is distributed across replicas.
- **Clustering columns** determine the storage order inside a partition and enable prefix/range queries.
- **Regular columns** do not automatically provide efficient filtering for arbitrary predicates.
- A query missing key predicates may require reading multiple partitions, indexes, or a dedicated search solution, depending on version and workload.
- `ORDER BY` in CQL is constrained by the schema's clustering order; it is not an arbitrary sort over any column.

```mermaid
flowchart TD
    A["Use case / HTTP API"] --> B["Access pattern: keys + filters + order"]
    B --> C["Partition key + clustering columns"]
    C --> D["Key-constrained CQL"]
    D --> E["Page size, cursor, consistency"]
    E --> F["Repository / Template / Driver"]
    F --> G["API response + telemetry"]
```

**Do not invert this** by saying: "Just call `Repository.findAll()` and add filters/sorting/pagination on top." A convenient-looking API can generate inefficient or invalid queries at the Cassandra layer.

## 3. Distinguish Lookup, Bounded List, Search, and Analytics

Not every endpoint should use the same pagination mechanism:

| Endpoint Type | Query | Usually Appropriate Mechanism |
| --- | --- | --- |
| **Point lookup** | `WHERE listing_id = ?` | Return a single entity/DTO; typically no cursor |
| **Key-bounded list** | `WHERE tenant_id = ? AND feed_day = ?` | Cursor/paging state |
| **In-partition range** | By clustering key/time range | CQL range + paging/cursor by design |
| **Flexible search/filter** | Text, price range, amenities, geo, relevance sort | Dedicated search index/engine or query-materialized table |
| **Analytics/large totals** | `COUNT(*)`/multi-partition grouping | Pre-aggregated tables, analytics pipeline, not hot per-request queries |

Do not force a keyless `GET /listings` onto `ALLOW FILTERING` just to preserve a SQL-like API. If the product needs multi-criteria search, separate responsibilities between **Cassandra for key-based reads/writes** and **an appropriate search path**.

## 4. Example: Tenant Listing Feed by Day

Let's pick a concrete use case: "Fetch listings for a tenant on a given day, **newest first**, 20 listings per request."

Proposed table:

```sql
CREATE TABLE IF NOT EXISTS listings_by_tenant_day (
    tenant_id uuid,
    feed_day date,
    created_at timestamp,
    listing_id uuid,
    host_id uuid,
    title text,
    state text,
    PRIMARY KEY (
        (tenant_id, feed_day),
        created_at,
        listing_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    listing_id ASC
);
```

**Key meanings:**

| Component | Type | Role |
| --- | --- | --- |
| `tenant_id` | Partition key, part 1 | Scopes data to a tenant |
| `feed_day` | Partition key, part 2 | Bounds partition size by time bucket |
| `created_at` | Clustering column 1 | Supports newest → oldest order inside the partition |
| `listing_id` | Clustering column 2 | Deterministic tie-breaker when two listings share `created_at` |
| `host_id`, `title`, `state` | Regular columns | Feed payload; not automatically filters/indexes |

In Cassandra, **rows sharing `(tenant_id, feed_day)` live in the same partition**. Data is stored sorted by the defined clustering key; no cluster-wide sort is needed for a tenant/day.

### Query Serving the Endpoint

```sql
SELECT listing_id, created_at, host_id, title, state
FROM listings_by_tenant_day
WHERE tenant_id = ?
  AND feed_day = ?;
```

The default order per the clustering order above is `created_at DESC, listing_id ASC`. If an explicit `ORDER BY` is needed, it must be compatible with the declared clustering order and CQL key constraints.

**Trade-off:** this is a **single-day** feed. It **does not automatically return a timeline spanning multiple days** with a single paging state.

## 5. Why Is listing_id Needed as a Tie-Breaker?

Two listings can share the same `created_at` down to the microsecond/millisecond depending on the data source. If only `created_at` were used as the clustering key, two listings with the same tenant/day/timestamp would have the **exact same primary key** and could overwrite each other.

```text
Listing A: created_at = 10:05:00.000, listing_id = A
Listing B: created_at = 10:05:00.000, listing_id = B

PRIMARY KEY((tenant, day), created_at)
    -> same row key, cannot store both listings separately.

PRIMARY KEY((tenant, day), created_at, listing_id)
    -> two rows with distinct clustering keys.
```

The tie-breaker also keeps the order **deterministic on an unchanging dataset**, though it **does not turn multi-page reads into a transactional snapshot** while writers are inserting or deleting listings.

If ordering should rely solely on an ID, understand the ID type: a random UUID does not encode time like a time-based ID. In this example, **`created_at` is the primary sort key**, and `listing_id` merely disambiguates simultaneous rows.

## 6. Daily Buckets vs. Unbounded Timelines

The `feed_day` bucket prevents a partition from growing over many years, but introduces an API requirement:

```text
GET /tenants/T/listings?day=2026-11-25
    -> partition (T, 2026-11-25)

GET /tenants/T/listings?day=2026-11-24
    -> partition (T, 2026-11-24)
```

If the product wants "the tenant's latest feed **without picking a day**," options include:

1. The API restricts reads to the **current active bucket**, and the client switches buckets explicitly.
2. The backend manages a **bounded sequence of buckets** and steps to the previous day once the current day is exhausted.
3. Design a different feed table suited to cross-period queries, with explicit partition/hot-key limits.
4. Use an aggregation/search/index layer if data ranges and filters are too flexible.

**Do not take the paging state from day 25 to resume a SELECT on day 24.** A Cassandra cursor is tied to **its corresponding statement and predicates**.

### A Multi-Bucket Cursor Is More Complex

If the backend merges multiple buckets, the token may need to store **the active bucket being read, per-bucket cursors, and merge state**, rather than a single driver paging state. You must bound the number of buckets and define global ordering and behavior when new listings arrive.

## 7. The API Contract Must Constrain Filters and Sorts

Initial contract proposal:

```http
GET /v1/tenants/5e039fd0-19a2-4be5-a60c-d104b6fae7c1/listings?day=2026-11-25&limit=20
Authorization: Bearer <access-token>
Accept: application/json
```

Illustrative response:

```json
{
  "items": [
    {
      "listingId": "f1a7208a-271e-4e55-b12f-685c65fc8c15",
      "createdAt": "2026-11-25T08:40:00Z",
      "title": "Apartment near the park",
      "state": "PUBLISHED"
    }
  ],
  "hasMore": true,
  "nextCursor": "eyJ2IjoxLC4uLn0.signature",
  "limit": 20
}
```

`nextCursor` in the example is a **truncated placeholder string**, not a valid token that can be decoded or used in practice.

**Published contract:**

- `day` is required under this schema; the backend validates the date format and allowed range.
- `limit` is the **desired maximum** count for one response, clamped/validated.
- `cursor` is opaque; the client must only **send back the exact value** with the same query.
- `hasMore` indicates whether more pages may exist according to the query mechanism; **it does not guarantee a total count**.
- If `hasMore = false`, `nextCursor` is `null`.
- Parameters like `page=100` or `offset=2000` are not supported in this contract.

### Note on the state Filter

If the API wants `state=PUBLISHED` while `state` is just a regular column, **do not simply add `WHERE state = ?`** and expect Cassandra to filter for free. You need a table keyed by state, version-appropriate SAI/indexes, a search layer, or application-level filtering over a **bounded dataset** with documented semantics.

## 8. Example Response When Data Is Exhausted

```json
{
  "items": [],
  "hasMore": false,
  "nextCursor": null,
  "limit": 20
}
```

The API does not need to return `totalPages` because Cassandra does not provide a **cheap, consistent total count** for large feed queries. Returning fewer items than `limit` on the last page is normal and not an error.

If the system cannot reliably determine whether more pages exist because the query failed, **do not return `hasMore = false` as if data were exhausted**. Failures must produce a dedicated API error.

## 9. LIMIT, Page Size, and Offset Are Not the Same

| Concept | Meaning | Suitable for a Cursor API? |
| --- | --- | --- |
| `LIMIT n` in CQL | Limits the total rows returned by **the query** per CQL semantics | Useful for bounded queries; **does not replace a paging cursor** |
| Driver `setPageSize(n)` | **Requested** page/fetch size per round-trip | Suitable for reading one page at a time |
| Spring Data `Pageable` | Page request abstraction | Use only Cassandra-supported implementations; never assume SQL offset |
| `PagingState` | State to resume a matching query | Foundation for opaque cursors |
| `offset` | Skip n rows before the target position | Not efficiently supported by Cassandra for random jumps |
| `totalElements` | Total rows matching the query | May require expensive/unstable count queries |

**Common confusion:** `setPageSize(20)` does not mean "only 20 results exist in total." It tells the driver to fetch **one page at a time**; the query can continue using paging state.

If the API promises "never return more than 20 items," verify **the actual response shape and data bounds**. Never arbitrarily truncate fetched rows and reuse the next page's paging state: doing so can **skip over the truncated rows**. Actual page sizes and responses must be tested against your target driver/server.

## 10. Why Doesn't Cassandra Fit page=1000?

In many SQL systems, clients are used to:

```sql
SELECT ...
FROM listings
ORDER BY created_at DESC
LIMIT 20 OFFSET 20000;
```

Even in SQL, large offsets can be resource-intensive; in Cassandra, jumping **randomly to position 20,000** does not map to a cheap partition/clustering key lookup. Paging state is built for **continuation**, not for computing the token of an arbitrary page N ahead of time.

A Cassandra API should propose:

```text
First page:  GET /listings?day=D&limit=20
Next page:   GET /listings?day=D&limit=20&cursor=TOKEN_1
Third page:  GET /listings?day=D&limit=20&cursor=TOKEN_2
```

Clients navigate **sequentially**, or retain cursors for previously visited pages in the **UI session**. Never try to compute a cursor for page 500.

### What If UX Demands "Jump to Page 30"?

Verify whether that is truly a hard product requirement. Consider **load more**, **infinite scroll**, **time/key filtering**, or a **search engine** with dedicated pagination/sorting. If it cannot be changed, accept the cost and adopt a different data architecture instead of pretending Cassandra supports offsets efficiently.

## 11. What Is Paging State?

When a query has more data than one page, the Cassandra driver receives a **paging state** allowing it to resume reading from the corresponding position of **the same query**.

```mermaid
sequenceDiagram
    participant UI as Client
    participant API as REST API
    participant C as Cassandra
    UI->>API: GET feed?day=D&limit=20
    API->>C: SELECT partition(T,D), pageSize=20
    C-->>API: Page 1 + paging state S1
    API-->>UI: items + nextCursor=sign(S1, context)
    UI->>API: GET feed?day=D&limit=20&cursor=TOKEN1
    Note over API: Verify signature, tenant, day, query shape, expiry
    API->>C: SELECT same query, resume paging state S1
    C-->>API: Page 2 + paging state S2
    API-->>UI: items + nextCursor=sign(S2, context)
```

**Key properties:**

- Paging state **is not a page number**.
- The token is tied to **the query, bound values, and how the query is executed**.
- The token may **become unusable** after schema changes, query shape changes, driver/server upgrades, or too much elapsed time.
- A token does not guarantee that data across pages is captured at **the exact same point in time**.
- Clients must never be allowed to modify, splice, or forge paging state directly.

Never reuse a paging state from request A to read data for request B, even if both requests return the same columns.

## 12. Opaque Cursor vs. Exposing Raw Paging State

An endpoint could return the driver's raw paging state string directly. That usually introduces **security risks and tight coupling**:

1. Clients can try mutating the token to manipulate query state.
2. Paging state can carry internal metadata, keys, or query-related values; do not assume it is harmless.
3. It does not explicitly bind the token to **tenant and access permissions**.
4. It lacks expiration/versioning to handle API changes.
5. Clients easily become coupled to the driver's token representation.

**Instead:** wrap paging state in an **API-owned cursor**, opaque to the client. The server verifies the signature, token age, query context, tenant, and version before passing the validated paging state to the driver.

### Opaque Does Not Automatically Mean Encrypted

A Base64URL string **is only encoding**, not confidentiality or tamper resistance. **HMAC** proves a token was not modified by someone without the key; if the payload contains sensitive data that must be hidden from the client, consider **authenticated encryption** or storing state server-side behind a random ID.

Never put the HMAC secret in source code, JSON responses, or logs.

## 13. What Fields Should a Cursor Contain?

Internal payload sample **before signing**:

```json
{
  "v": 1,
  "kind": "tenant-listings-day",
  "tenantId": "5e039fd0-19a2-4be5-a60c-d104b6fae7c1",
  "day": "2026-11-25",
  "queryVersion": "feed-v3",
  "sort": "created_at_desc_listing_id_asc",
  "limit": 20,
  "filtersHash": "sha256:canonical-filter-fingerprint",
  "pagingState": "driver-state-encoded-for-transport",
  "issuedAt": 1795572000,
  "expiresAt": 1795572900,
  "keyId": "cursor-key-2026-11"
}
```

This is a **structural example**, not a signed token or a real paging state. Timestamps are illustrative Unix seconds; the application must compute them using its own clock and policy.

**Explanation:**

| Field | Purpose |
| --- | --- |
| `v` | Token format version |
| `kind` | Prevents reusing the token on another endpoint/query type |
| `tenantId` | Binds data to the authorized tenant |
| `day` | Identifies the query's partition/bucket |
| `queryVersion` | Invalidates tokens when CQL/schema/sort changes incompatibly |
| `sort` | Ensures consistent result ordering |
| `limit` | Pins the paging contract to the same size, preventing arbitrary changes |
| `filtersHash` | Hash of the canonicalized filter set |
| `pagingState` | Opaque driver continuation state |
| `issuedAt`/`expiresAt` | Validity window |
| `keyId` | Supports signing key rotation |

**Do not use `tenantId` inside the token as a substitute for authorization**: the server must still obtain the allowed tenant from the principal/session and verify access to the tenant in the URL.

## 14. Signing Cursors with HMAC

One way to construct the token:

```text
payloadBytes = serializeCanonicalJson(cursorPayload)
payloadPart  = base64url(payloadBytes)
signature    = HMAC-SHA256(secret[keyId], payloadPart)
token        = payloadPart + "." + base64url(signature)
```

When received:

1. Enforce a **maximum token length** before parsing.
2. Split payload and signature, and identify the version/key ID according to the designed format.
3. Look up the key **from a trusted key ring**; never let headers/tokens point to an external key.
4. Recompute HMAC and compare signatures using a **constant-time comparison**.
5. Only after verifying integrity should you trust the payload contents for decisions.
6. Validate `expiresAt`, `kind`, `tenantId`, `day`, `limit`, `queryVersion`, and `filtersHash`.
7. Decode paging state using the corresponding driver API and apply it to **the exact same CQL and bound parameters**.

**Do not implement HMAC with `hashCode()`, ad-hoc string-concatenated MD5, or a hard-coded secret.** Prefer standard crypto libraries, manage keys in a secret manager, support key rotation, and track token error metrics.

### Stateless Tokens vs. Server-Side Cursors

| Approach | Benefits | Trade-Offs |
| --- | --- | --- |
| **Stateless signed token** | API needs no cursor session store; easy horizontal scaling | Hard to revoke individually; requires expiry, versioning, and metadata leak awareness |
| **Authenticated encrypted token** | Hides payload from client and prevents tampering | More complex encryption/key rotation |
| **Server-side cursor ID** | Short token, revocable, manages merge state | Needs storage/cache, TTL, sync, and cleanup |

Choose based on **security, cursor length, retry behavior, and complexity**. A cursor holding a single small driver paging state can be stateless, whereas a multi-partition merge cursor may be better stored server-side.

## 15. Changing Filter, Sort, or Limit Mid-Pagination: What to Do?

Suppose the client fetches page 1:

```http
GET /v1/tenants/T/listings?day=2026-11-25&limit=20
```

And then calls:

```http
GET /v1/tenants/T/listings?day=2026-11-24&limit=50&cursor=TOKEN_FROM_DAY_25
```

This is **not** a valid continuation request. The token is bound to **day 25 and page size 20**.

Published rules should state:

- If the user **changes filter/day/sort**, the UI must **discard the old cursor and restart from page 1**.
- If changing page size, **restart from the beginning** or use a separate resume-position design with explicit semantics; never reuse state blindly.
- The server **rejects out-of-context tokens** rather than silently returning a page from another partition.
- Never return `200` with a "best-effort patched" token, misleading the client into thinking the feed is continuous.

### Canonical Filter Fingerprint

Filters can have equivalent representations:

```text
state=PUBLISHED&host=H
host=H&state=PUBLISHED
```

Before computing `filtersHash`, **canonicalize** parameter names/values, parameter order, defaults, and Unicode/case/whitespace per the contract. Otherwise, two logically identical requests may yield different hashes—or worse, two distinct requests may collide as the same query.

## 16. Expired and Invalid Cursors

The API needs an explicit error policy:

| Scenario | Suggested Response | Client Behavior |
| --- | --- | --- |
| Malformed token / invalid signature | `400 Bad Request` | Drop cursor; do not retry the same token indefinitely |
| Expired token | `410 Gone` or `400` with dedicated code | Reload from the first page |
| Valid signature but wrong tenant/query/limit | `400`/`403` per policy | Do not reuse token in another context |
| User lacks tenant access | `403 Forbidden` or `404` per policy | Do not read data |
| Query/schema version no longer supported | `410 Gone` with code `CURSOR_STALE` | Restart feed |
| Driver reports invalid paging state | `400`/`410`, log error category | Restart feed; do not expose internal state |
| Cassandra timeout/unavailable | `503`/`504` per policy | Safely retry with **the same cursor** if query is read-only |

**Never include raw paging state bytes, stack traces, verbatim queries containing private data, or secrets in error JSON.** A response can simply contain:

```json
{
  "code": "CURSOR_EXPIRED",
  "message": "Pagination session has expired. Please reload the list.",
  "restart": true
}
```

## 17. Example API Contract DTOs

Output as Java records:

```java
package example.feed.api;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record ListingCard(
        UUID listingId,
        Instant createdAt,
        String title,
        String state) {
}

public record CursorPage<T>(
        List<T> items,
        boolean hasMore,
        String nextCursor,
        int limit) {
}
```

These two records illustrate the API shape; in a Java project, place each top-level public record in its own identically named `.java` file or organize nested records appropriately.

**Design notes:**

- `nextCursor` is nullable on the last page; do not emit fake strings like `"end"`.
- `items` may be empty; an empty result is not necessarily an error.
- `limit` in the response tells the client what value the backend accepted.
- `hasMore` should be derived from whether the driver/backend confirms continuation is possible, not naively from `items.size() == limit`.
- Do not return `totalPages` without a proper source for totals.

## 18. Java Driver 4.x: Reading One AsyncResultSet Page

The Java Driver provides an asynchronous API:

```java
CompletionStage<AsyncResultSet> stage =
        session.executeAsync(boundStatement);
```

`AsyncResultSet` provides:

- `currentPage()`: rows **already loaded for the current page**.
- `hasMorePages()`: whether more pages exist according to results/driver.
- `fetchNextPage()`: fetch the next page if continuing inside **the same pipeline**.
- `getExecutionInfo()`: execution metadata, including paging state depending on result/driver.

The key rule for a cursor HTTP API: **typically return one page and hand the continuation token to the client**. Do not repeatedly call `fetchNextPage()` inside a single request just for convenience; otherwise the endpoint can scan an entire partition, defeating resource bounds.

### Single-Partition Query Shape

```sql
SELECT listing_id, created_at, title, state
FROM listings_by_tenant_day
WHERE tenant_id = ? AND feed_day = ?;
```

Bind validated tenant/day from the request, set `setPageSize(limit)`, and configure regular consistency as required.

## 19. Java Driver Gateway with a Separate Cursor Codec

The code below illustrates the boundary between **CQL paging** and **safe API tokens**. `CursorCodec` is an application-defined interface, not a built-in Cassandra class:

```java
package example.feed.data;

import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.PagingState;

public interface CursorCodec {
    PagingState decode(
            String opaqueToken,
            UUID authorizedTenant,
            LocalDate day,
            int limit,
            String queryVersion);

    String encode(
            PagingState state,
            UUID authorizedTenant,
            LocalDate day,
            int limit,
            String queryVersion);
}
```

The real implementation must perform **HMAC/AEAD or server-side ID lookup**, check expiry, key rotation, endpoint kind, tenant, and filter fingerprint. `decode` must **throw a categorized error** if the token is invalid; never pass a tampered paging state to "see if Cassandra accepts it."

**Why not put the codec directly inside the Repository?** Because signing, authorization binding, API versioning, and TTL are **HTTP-boundary responsibilities**, not part of a raw CQL query.

## 20. Gateway Example Reading One Page

Example using Java Driver 4.x, Java 17+, and a prepared statement:

```java
package example.feed.data;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PagingState;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class ListingFeedGateway {
    private static final String QUERY_VERSION = "feed-v3";
    private final CqlSession session;
    private final CursorCodec cursorCodec;
    private final PreparedStatement findByTenantDay;

    public ListingFeedGateway(
            CqlSession session, CursorCodec cursorCodec) {
        this.session = session;
        this.cursorCodec = cursorCodec;
        this.findByTenantDay = session.prepare("""
            SELECT listing_id, created_at, title, state
            FROM listings_by_tenant_day
            WHERE tenant_id = ? AND feed_day = ?
            """);
    }

    public CompletableFuture<CursorPage<ListingCard>> load(
            UUID authorizedTenant,
            LocalDate day,
            int limit,
            String opaqueCursor) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                    "limit must be between 1 and 100");
        }

        BoundStatement statement = findByTenantDay
                .bind(authorizedTenant, day)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setPageSize(limit)
                .setIdempotent(true);

        if (opaqueCursor != null && !opaqueCursor.isBlank()) {
            PagingState state = cursorCodec.decode(
                    opaqueCursor, authorizedTenant,
                    day, limit, QUERY_VERSION);
            statement = statement.setPagingState(state);
        }

        return session.executeAsync(statement)
                .thenApply(rs ->
                    toCursorPage(rs, authorizedTenant, day, limit))
                .toCompletableFuture();
    }

    private CursorPage<ListingCard> toCursorPage(
            AsyncResultSet rs,
            UUID tenant,
            LocalDate day,
            int limit) {
        List<ListingCard> items = new ArrayList<>();
        for (Row row : rs.currentPage()) {
            items.add(new ListingCard(
                    row.getUuid("listing_id"),
                    row.getInstant("created_at"),
                    row.getString("title"),
                    row.getString("state")));
        }

        boolean hasMore = rs.hasMorePages();
        PagingState nextState = hasMore
                ? rs.getExecutionInfo().getPagingState()
                : null;

        String nextCursor = nextState == null ? null
                : cursorCodec.encode(
                    nextState, tenant, day, limit, QUERY_VERSION);

        return new CursorPage<>(
                List.copyOf(items),
                nextCursor != null,
                nextCursor,
                limit);
    }
}
```

`ListingCard` and `CursorPage` are the DTOs from Section 17 (import them into the gateway). `CursorCodec` must be implemented and tested separately. Verify `ExecutionInfo.getPagingState()` and state encoding/decoding against **the exact Java Driver API version in use**; when the driver does not supply a valid continuation state, **do not emit `nextCursor`**.

**What this code does not do:** it does not read all pages, compute total counts, allow arbitrary client sorting/filtering, or guarantee pages share a snapshot while data changes.

**Additions needed for production:** check actual limit against `currentPage()` row count, error/null mapping, HTTP timeouts, request cancellation, service-layer authorization, telemetry, and invalid paging state handling. Never truncate fetched rows while still returning the subsequent page's state, as this **skips data**.

## 21. Spring Boot Controller for a Cursor API

The Controller handles request parsing, authentication/authorization, and validation. Example:

```java
package example.feed.api;

import java.time.LocalDate;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/tenants")
public class ListingFeedController {
    private final ListingFeedService service;

    public ListingFeedController(ListingFeedService service) {
        this.service = service;
    }

    @GetMapping("/{tenantId}/listings")
    public CompletableFuture<CursorPage<ListingCard>> list(
            @PathVariable UUID tenantId,
            @RequestParam
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
            LocalDate day,
            @RequestParam(defaultValue = "20") int limit,
            @RequestParam(required = false) String cursor) {

        return service.listAuthorized(
                tenantId, day, limit, cursor);
    }
}
```

`ListingFeedService` is an application-defined service. It must:

1. Extract the real principal from the security context.
2. **Verify the principal has permission for `tenantId`** before calling the gateway.
3. Validate that `day` is not too far out of range, plus `limit`/cursor length and filter contracts.
4. Invoke the gateway with the verified **authorizedTenant**.
5. Map cursor/Cassandra errors to appropriate HTTP responses.

**Never treat `@PathVariable UUID tenantId` as proof of access rights.** Nor does a cursor's signature grant permission; a stolen valid token must still pass the caller's current authorization checks.

### MVC or WebFlux?

Spring MVC supports returning asynchronous results such as `CompletableFuture`, though its overall I/O and threading model differs from WebFlux. Understand your application stack and server timeouts; avoid calling `join()` inside the controller so you do not defeat async execution.

## 22. Spring Data Cassandra: Slice and CassandraPageRequest

Spring Data Cassandra provides state-based paging abstractions such as **`CassandraPageRequest`**, returning `Slice<T>` or equivalent structures depending on API/version.

Conceptual example:

```java
// Pattern for Spring Data Cassandra supporting CassandraPageRequest.
CassandraPageRequest first =
        CassandraPageRequest.first(20);

Slice<ListingFeedEntity> slice =
        repository.findByTenantIdAndFeedDay(
                tenantId, day, first);

boolean hasNext = slice.hasNext();
```

This is an **abstraction-level illustration**, not a guarantee that the `findByTenantIdAndFeedDay` signature and cursor continuation methods are identical across every release. A repository may require exact composite primary key mapping, `@Query`, and paging support matching your installed Spring Data version.

**Points to remember:**

- `Slice` is generally better suited than `Page` when **total count is not needed**.
- `Page` implies total row/page counts; in Cassandra, computing totals can be expensive or unsupported in the same way as SQL.
- Do not assume `PageRequest.of(100, 20)` performs an efficient offset jump into Cassandra.
- Methods to store/read `PagingState` on `CassandraPageRequest` or corresponding types must be verified against your **Spring Data version**.
- Newer versions introduce different scrolling abstractions; do not mix `CassandraScrollPosition` from a newer release into an older application without checking the API.

If the API requires **signed cursors, TTLs, query fingerprints, and multi-bucket handling**, a custom gateway over `CqlSession` can be cleaner than exposing framework `Pageable` directly.

## 23. Why Not Expose Spring's Pageable Directly Over HTTP?

`Pageable` is a **data-layer abstraction**. If a client sends:

```http
GET /listings?page=50&size=20&sort=price,desc
```

then the application must prove:

1. Does Cassandra have a table/index capable of returning `price DESC` for this query?
2. Can the backend reach row 1000 without scanning the preceding 1000 rows?
3. Does the read path include the partition key and explicit load bounds?
4. What query semantics does Spring Data Cassandra translate that `Pageable` into?

Otherwise, the controller promises frontend users a capability the underlying data store does not support well.

**Good design:** the public HTTP contract exposes **only the filters and sorts backed by the query model**, and exposes an opaque `cursor` rather than leaking `CassandraPageRequest`/`PagingState` class names to clients.

## 24. Sorting in Cassandra Is a Schema Decision

With the example table:

```sql
PRIMARY KEY ((tenant_id, feed_day), created_at, listing_id)
WITH CLUSTERING ORDER BY (created_at DESC, listing_id ASC)
```

the endpoint can return rows aligned with the clustering order.

However, if the UI wants:

```http
GET /listings?sort=price_asc
GET /listings?sort=views_desc
GET /listings?sort=distance_asc
```

these sorts **are not automatically supported** merely because `price`, `views`, or `distance` are properties on the entity.

Options:

- **Dedicated query-serving tables** for bounded sort/access patterns (denormalization).
- A search index/engine suited for flexible sorting and filtering.
- Sorting a **small, fully fetched, bounded subset** in the application while clearly documenting the sort scope; never present that as sorting the entire dataset.
- Adjusting UX toward supported sorts with high product value.

**Forbidden misconception:** fetching 20 records ordered by `created_at` and sorting those 20 records by `price` does **not** mean you retrieved the **20 cheapest listings across the tenant**.

## 25. Does Filtering by state Need Another Table or an Index?

Suppose an endpoint wants:

```http
GET /tenants/T/listings?state=PUBLISHED&day=D
```

With `state` as a regular column, the query:

```sql
-- Not usable/efficient by default with the schema in Section 4:
SELECT * FROM listings_by_tenant_day
WHERE tenant_id = ? AND feed_day = ?
  AND state = 'PUBLISHED'
ALLOW FILTERING;
```

Filtering inside Cassandra may scan many rows and make page counts unpredictable. One option if this is a frequent access pattern:

```sql
CREATE TABLE IF NOT EXISTS listings_by_tenant_state_day (
    tenant_id uuid,
    state text,
    feed_day date,
    created_at timestamp,
    listing_id uuid,
    title text,
    PRIMARY KEY (
        (tenant_id, state, feed_day),
        created_at,
        listing_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    listing_id ASC
);
```

Query:

```sql
SELECT listing_id, created_at, title
FROM listings_by_tenant_state_day
WHERE tenant_id = ? AND state = ? AND feed_day = ?;
```

**Trade-off:** when `state` changes, the application must **delete/update the old state projection and insert the new state**. Two tables/partitions do not automatically form an ACID transaction; you need event-driven updates, idempotency, and reconciliation.

**Do not create an unbounded table per filter combination.** Weigh query frequency, storage amplification, update cost, and version-appropriate index/search options.

## 26. Data Changes Between Pages: What Happens?

Suppose page 1 returns listings with timestamps:

```text
10:00, 09:59, 09:58
nextCursor = S1
```

Before the client requests page 2:

1. A new listing at 10:01 is inserted.
2. The 09:58 listing is deleted.
3. The 09:57 listing changes state and leaves the projection.
4. A writer updates a clustering key by deleting/reinserting the row (per the data model).

When using paging state, resuming reads **is not an immutable snapshot**. Newly inserted rows ahead of the cursor may not appear in subsequent pages; deletes/updates alter the result set. Do not promise "every row will appear once and include every row that ever existed" without a dedicated snapshot/versioning mechanism.

### Choosing a Sensible Contract for Feeds

- **"Resumes from a position in the results, which may shift as data changes."**
- **"Newest listings appear when refreshing from page 1."**
- **"Does not guarantee the feed is a historical snapshot as of page 1."**
- If deduplicating when the UI merges pages, the client can **deduplicate by `listingId`**, understanding this does not prevent gaps under concurrent updates.

If the product genuinely requires an **immutable audit snapshot**, build a versioned export/query job or event snapshot rather than relying solely on driver paging state.

## 27. Driver Cursor vs. Keyset Pagination Are Not Identical

**Driver paging state** is a continuation token understood by Cassandra and the driver. **Keyset pagination** is a query design continuing from the **last seen key values**, such as `(created_at, listing_id)`.

| Criterion | Driver Paging State | Application-Designed Keyset/Clustering Cursor |
| --- | --- | --- |
| Continuation state | Opaque token from driver/server | Last seen clustering key and context |
| Must query match? | **Yes** | **Yes**, plus CQL-valid range predicates |
| Random jump to page N? | No | No |
| Coupled to driver/Cassandra paging format? | Yes | Less so, though coupled to schema/clustering |
| Easy to wrap with signed/TTL token? | Can be wrapped | Can be wrapped |
| Multi-partition merge support? | One state typically serves one query | Must track multiple last-seen keys manually |
| Immutable snapshot? | No | No |

**CQL caution:** do not blindly write arbitrary SQL-style tuple predicates like:

```sql
-- NOT guaranteed to be valid/optimal CQL for every table:
-- WHERE (created_at, listing_id) < (?, ?)
```

Ranges over Cassandra clustering columns have specific rules and tuple-relation support depending on schema and version. Building keyset pagination yourself requires **proving the predicate, sort direction, tie-breaker, and Cassandra version limits** before deploying.

For typical Spring Data Cassandra applications, **wrapping driver paging state** is an easier starting point unless special portability or traversal requirements exist.

## 28. A Cursor Is Not Just a Single Record ID

Some designs return:

```json
{"nextCursor": "last-listing-uuid"}
```

A single random UUID can be **insufficient** to resume accurately when sorting by `created_at DESC` and multiple listings share the same timestamp. To position after a row, a keyset cursor must carry **the full sort key and tie-breaker**.

Similarly, a feed spanning multiple days or shards needs **the corresponding scope and position**, not just one `listingId`.

**Rule:** a cursor must contain **enough information to faithfully reconstruct the query intent**, without **exposing unnecessary data** or allowing **client tampering**.

## 29. Designing a Cursor Across Multiple Partitions

An endpoint `GET /listings?from=D1&to=D2` may need to read multiple buckets/partitions. You cannot simply do:

```text
paging state of partition D1
    -> pass into statement for D2
```

A design could use a **multi-cursor**:

```json
{
  "v": 2,
  "queryVersion": "merged-feed-v2",
  "buckets": [
    {"day": "2026-11-25", "state": "opaque-s1"},
    {"day": "2026-11-24", "state": "opaque-s2"}
  ],
  "mergeAfter": {
    "createdAt": "2026-11-24T20:00:00Z",
    "listingId": "f1a7208a-271e-4e55-b12f-685c65fc8c15"
  },
  "expiresAt": 1795572900
}
```

**This is a conceptual structure**, not a complete merge algorithm. A correct implementation must handle:

- Global ordering by `(created_at, listing_id)`.
- Progress per partition, including prefetched rows not yet sent to the client.
- Never dropping rows that were fetched but buffered.
- Buckets starting or finishing mid-pagination.
- Expiration, token signing, and size limits.
- Maximum partitions queried per request.

If this becomes too complex, consider **bucket-per-request APIs** or a **dedicated projection feed**. Never hide complexity by issuing an insufficient paging state.

## 30. Paging State and Application Versions

Applications are rolled out incrementally:

```text
API v1: SELECT listing_id, title ...
API v2: SELECT listing_id, title, created_at ...
API v3: changed table or sort order ...
```

A v1 cursor may not be resumable on a v3 query. Therefore use:

- `queryVersion` dedicated to the statement/shape, not just `apiVersion`.
- A cursor codec that versions the payload format.
- Retaining legacy token support for a **short, bounded window** if needed for rolling deploys.
- Or returning `CURSOR_STALE` and asking the client to restart when queries are incompatible.

**Never alter an important prepared statement without considering active cursors in flight.** The faster the deploy cadence, the more deliberately expiry should match UX and schema/query changes.

### Driver/Server Upgrades

Paging state is tied to protocol, driver, and server execution internals. During driver or Cassandra upgrades, test **resuming tokens issued prior to the upgrade** or adopt a policy to invalidate old tokens; never promise tokens live forever.

## 31. Security: Tokens Do Not Replace Authorization

A properly signed cursor can leak via:

- Browser history or URL logs.
- Monitoring/tracing recording full query strings.
- Users sharing links with another account.
- Third-party apps or proxies observing request URLs.

**Minimum safeguards:**

1. Use HTTPS; avoid logging full cursors or query strings.
2. Sign tokens; encrypt them if the payload contains sensitive details.
3. Bind `tenantId`, endpoint kind, `queryVersion`, and expiration into the token.
4. Still authenticate the current principal/tenant on every request.
5. Limit token length, JSON depth, and bucket/shard count before processing.
6. Never accept raw CQL, table names, or arbitrary filters from a cursor as executable instructions.
7. Rotate keys and emit metrics on signature failures without logging raw secrets/tokens.
8. Separate invalid-token errors from Cassandra errors to prevent blind retries or abuse.

**Rule:** a cursor is **untrusted input**, even when signed by the server. Always re-validate permissions and resource bounds at request time.

## 32. Query Budget: Cap Every HTTP Request

A feed API should enforce an explicit resource budget:

| Resource | Example Cap | Why Needed? |
| --- | --- | --- |
| `limit` per page | 1–100 items | Prevent oversized responses |
| Partition/bucket count | 1 for daily endpoint | Keep queries bounded |
| Pages fetched per request | 1 | Prevent hidden full-partition scans |
| Rows/bytes | Based on real payload size | Guard against heavy rows |
| Timeout | Per SLO and driver timeout | Prevent hanging requests |
| In-flight reads | Per service/tenant | Backpressure, prevent overload |
| Cursor TTL | e.g., 10–30 minutes per UX | Reduce stale tokens and exposure |
| Token length | Per codec + bucket count | Block abnormal payloads |

Numbers in this table are **illustrative guidelines**, not mandatory Cassandra settings. Set real thresholds based on benchmarking, row sizes, RF, DC latency, and data churn rates.

### Do Not Fix Errors by Removing All Limits

When a page takes too long, do not just raise the timeout from 2 seconds to 60 seconds. Inspect partition size, query plan, compaction/tombstones, replica health, data distribution, page size, and concurrency first.

## 33. Consistency and Cursors: Two Independent Concerns

A read request can use `LOCAL_ONE`, `LOCAL_QUORUM`, or another level as required. Choosing regular consistency affects replica responses and data visibility, but:

- **Does not turn multiple pages into a transactional snapshot.**
- **Does not make a cursor usable with a different filter.**
- **Does not enable sorting by a regular column.**
- **Does not convert paging state into a page number.**
- **Does not replace tenant authorization checks.**

In multi-DC deployments, the same query and cursor may be routed to another DC after failover; verify **topology, driver local DC, replication, and paging state resumability**. If valid continuation cannot be guaranteed, the application should **invalidate the cursor and request a restart** rather than returning undefined data.

### Is LWT Relevant Here?

LWT/serial consistency applies to **conditional writes** such as `IF NOT EXISTS` or optimistic locking. Reading a feed via cursor **does not inherently need LWT**. Only when a write workflow updates multiple projections with invariants do you design CAS/workflows on the **write path**, while the feed API follows its own read model.

## 34. Denormalization: One Write, Multiple Read Models

Creating one listing may write to:

```text
listings_by_id
listings_by_tenant_day
listings_by_tenant_state_day
listings_by_host_day
search_index
```

Each table serves a distinct access pattern. The **benefit** is a key-aligned query for each endpoint. The **trade-off** is keeping read models synchronized.

**Do not assume** multiple mutations across partitions form an RDBMS transaction just because you use `LOGGED BATCH` or `@Transactional`. You may need:

- Idempotent projection updaters.
- Event log/outbox with retries.
- Conditional versions to prevent stale events from overwriting newer state.
- Reconciliation when a table falls behind.
- An explicit **source of truth**.

### How Does Projection Lag Affect Cursors?

If a feed projection updates slowly, the API may briefly miss listings. Resuming a cursor on that projection **does not retroactively deliver a record that landed ahead of the current cursor position**. The product must define the UX: refresh from page 1 for new items, or use a snapshot/export feed if strict completeness is required.

## 35. Caching and ETags on Cursor APIs

Early pages can sometimes be cached, provided the **cache key** is complete:

```text
tenantId
day
limit
filters/sort
cursor token or position
authorization scope if it affects content
API/query version
```

**Risk:** caching a response by generic URL while omitting tenant/authorization can **leak data**. For Bearer-token endpoints, `Cache-Control` and CDN/proxy layers must follow security policies.

ETags can help for a single resource or computed page, but **do not turn multiple pages into a consistent snapshot**. When feed data changes between requests, cache invalidation and cursor staleness still require dedicated policies.

## 36. Logging and Metrics to Monitor Cursor API Health

An endpoint that looks fast locally can overload Cassandra under production traffic.

| Metric | Meaning |
| --- | --- |
| `requests/sec` per endpoint/tenant | Detect hot tenants or abuse |
| `p50/p95/p99 latency` | Tail latency, not just averages |
| `rows/page` and `bytes/page` | Are page sizes matching expectations? |
| `cursorIssued`/`cursorConsumed` | Load-more frequency |
| `cursorInvalid`/`cursorExpired` | UX issues, tampering, or deploy incompatibilities |
| Partitions/query | Detect unintended fan-out |
| CQL timeout/unavailable | Cluster load, replica health, consistency policy |
| Mapping/serialization time | Separate service bottlenecks from cluster issues |
| In-flight, queue, rejection | Backpressure and capacity |
| Tombstone scan/compaction | Schema/TTL/delete efficiency |

**Never log raw paging states** for debugging. Logging a correlation ID, endpoint kind, query version, shortened fingerprint, policy-compliant tenant ID, and error category suffices for most investigations.

### Warning Signs an API Needs Redesign

- Users continually request sorts/filters that cannot become bounded queries.
- Subsequent pages get progressively slower due to multi-bucket fan-out.
- Cursors grow huge because they carry hundreds of shard states.
- `COUNT(*)` is called on every page load.
- p99 latency scales linearly with total rows in a partition.
- Projection tables drift frequently without reconciliation.

## 37. Lab A: From Access Pattern to Schema

**Requirement:** tenant T wants to view 20 recently created listings on a given day D.

1. Write the **API contract** with `tenantId`, `day`, `limit`, and `cursor`.
2. Identify the exact **partition key** and **clustering columns**.
3. Create the `listings_by_tenant_day` table as in Section 4.
4. Insert 60 test listings for the same tenant/day; deliberately include 3 listings with identical `created_at` but distinct `listing_id` values.
5. Query with CQL `WHERE tenant_id = ? AND feed_day = ?`.
6. Verify `created_at DESC` ordering and `listing_id` tie-breaking per schema.
7. Inspect first, middle, and last page responses through the API.
8. Explain why `page=100` cannot compute a valid paging state.
9. Insert 60 listings across **two days**, confirming a query for day D does not automatically return day D-1.
10. Decide whether a cross-day feed is necessary or day selection in the UX suffices.

**Success criteria:** an access pattern → schema → CQL → cursor flow with no `ALLOW FILTERING` and no full-table queries.

## 38. Lab B: Cursor Tampering and Context Binding

**Goal:** ensure a client cannot reuse a cursor belonging to another tenant or day.

1. Generate a signed cursor for `tenant=T1`, `day=D1`, `limit=20`.
2. Make the next request in the same context: receive a valid page.
3. **Modify one character** in the token: the server rejects the signature.
4. Send T1's token with URL `tenant=T2`: the server rejects it.
5. Change `day=D2` while keeping D1's token: rejected.
6. Change `limit=50` when the token specifies 20: rejected or requires restart per contract.
7. Submit an expired token: returns `CURSOR_EXPIRED`.
8. Submit a token with an old `queryVersion`: returns `CURSOR_STALE`.
9. Submit an abnormally long token: rejected before deep parsing.
10. Verify error responses contain no raw paging state, stack trace, or secret.

**Expected outcome:** every context/token mutation is blocked; a cursor never substitutes for authorization.

## 39. Lab C: Pagination While Data Changes

**Context:** 100 listings in the same tenant/day, sorted newest first.

1. Fetch page 1 with `limit=20` and record the `listingId`s.
2. Insert a **brand-new** listing before fetching page 2.
3. Fetch page 2 with the old cursor; observe that the new listing may **not appear in the continuation**.
4. Refresh from page 1; confirm the new listing appears in its expected clustering position.
5. Delete or change the state of a listing that appeared on page 1.
6. Observe `hasMore`/`nextCursor` and ordering under mutating data.
7. Test UI deduplication by `listingId`.
8. Document the contract explicitly: the feed **is not an immutable snapshot**.
9. If auditing is required, propose a versioned snapshot/export instead of relying on a cursor.
10. Measure p95/p99 latency under concurrent writers.

**Do not judge pass/fail from a single run**: timing determines which page observes concurrent writes. Tests must assert the actual invariants promised by the API.

## 40. Lab D: Comparing Slice with Driver Paging

Using your project's exact Spring Data Cassandra version:

1. Build a Repository/query method using the composite primary key.
2. Try `CassandraPageRequest.first(20)` and the `Slice` type supported by your version.
3. Verify how Spring Data extracts continuation state **without SQL offsets**.
4. Build a custom gateway with `CqlSession.executeAsync` returning `AsyncResultSet.currentPage()`.
5. Wrap driver paging state using a signed `CursorCodec`.
6. Compare CQL request count, rows/page, payload bytes, and latency.
7. Compare ease of versioning tokens, evolving filters, and enforcing tenant checks.
8. Test cursors issued by an older app version during a rolling deployment.
9. Verify null / no-next-page state handling.
10. Choose the abstraction based on **API contract correctness** before micro-optimizations.

**Note:** class/method signatures vary across Spring Data releases; check your exact dependencies before copying samples into production.

## 41. Self-Check Questions

**Question 1.** Why shouldn't a Cassandra API expose `page=500&size=20` by default?

<details>
<summary>Suggested Answer</summary>

Because Cassandra does not support cheap random offsets across datasets. Paging state **resumes the same query**, rather than computing the state of an arbitrary page 500.
</details>

**Question 2.** Why is `listing_id` needed after `created_at` in the clustering key?

<details>
<summary>Suggested Answer</summary>

Because multiple listings can share the exact same timestamp. The tie-breaker distinguishes each row's primary key and establishes deterministic ordering on a stable dataset.
</details>

**Question 3.** Can tenant A's cursor be used for tenant B if day and limit match?

<details>
<summary>Suggested Answer</summary>

No. The token must bind tenant/authorization context, filters, query shape, and version; the server must still verify current permissions before using paging state.
</details>

**Question 4.** Is Base64URL encoding enough to protect a cursor from tampering?

<details>
<summary>Suggested Answer</summary>

No. Base64 only encodes representation. You need **HMAC or authenticated encryption**, expiration, context binding, and input bounds.
</details>

**Question 5.** Do `setPageSize(20)` and `LIMIT 20` mean the same thing?

<details>
<summary>Suggested Answer</summary>

No. Page size controls incremental fetching per page; `LIMIT` caps total rows returned per query semantics. Never use `LIMIT` as a page-jumping mechanism, and never treat page size as the query's total row cap.
</details>

**Question 6.** When is `Slice` more appropriate than `Page` in Cassandra?

<details>
<summary>Suggested Answer</summary>

When the API needs items and whether another page exists, **without incurring an expensive total count** or promising an exact total on a large dataset.
</details>

**Question 7.** Why can't sorting by `price ASC` simply be added to a `created_at DESC` feed endpoint?

<details>
<summary>Suggested Answer</summary>

Because efficient CQL ordering is constrained by clustering columns and the data model. If price is a regular column, a dedicated table/index/search layer or explicitly bounded sort is needed.
</details>

**Question 8.** Does driver paging state guarantee every page comes from the same point-in-time snapshot?

<details>
<summary>Suggested Answer</summary>

No. Data can be inserted, deleted, or updated between page calls. Paging state is a continuation marker, not a transactional snapshot.
</details>

**Question 9.** Can you reuse day D's paging state to read day D-1?

<details>
<summary>Suggested Answer</summary>

No. Those are different queries/bound parameters. Multi-bucket feeds require dedicated multi-cursors/merge logic or per-day endpoints.
</details>

**Question 10.** Does a validly signed cursor replace tenant authorization checks?

<details>
<summary>Suggested Answer</summary>

No. Tokens can be stolen or permissions revoked after issuance. The backend must validate principal/tenant access on **every request**.
</details>

**Question 11.** Why shouldn't `COUNT(*)` be run every time a client loads more of a large feed?

<details>
<summary>Suggested Answer</summary>

Because counting may scan/read large amounts of data, creating load, and still isn't guaranteed stable under concurrent updates. Use `hasMore` and separate aggregations if the product truly requires totals.
</details>

**Question 12.** What does wrapping paging state in HMAC guarantee, and what does it not guarantee?

<details>
<summary>Suggested Answer</summary>

HMAC proves the token has not been tampered with. It **does not encrypt secret payloads**, **does not grant tenant access**, **does not create a snapshot**, and does not guarantee driver state remains valid forever.
</details>

**Question 13.** If you read 20 listings by `created_at` and sort those 20 listings by `price`, is the result the 20 cheapest listings for the tenant?

<details>
<summary>Suggested Answer</summary>

No. That only sorts the **20 fetched rows**, not the entire dataset. A dedicated access pattern/query model is required for true top-N by price.
</details>

**Question 14.** Why can't you merge multiple partitions by copying the same paging state across them?

<details>
<summary>Suggested Answer</summary>

Paging state is bound to one specific statement, bound values, and query shape. Multiple partitions require separate state tracking and merge logic for a global feed.
</details>

## 42. Pre-Production Cassandra API Design Checklist

1. Are the endpoint's **access patterns** documented with expected frequency and scale?
2. Does the partition key match the exact parameters clients can supply?
3. Are partition size limits and hot keys accounted for under real workloads?
4. Is sorting backed by clustering order or a verified index/search design?
5. Does every filter have a valid query path without relying casually on `ALLOW FILTERING`?
6. Are projections selecting only required columns, avoiding `SELECT *` for card feeds?
7. Is the cursor an **opaque signed/encrypted or server-side token**, never exposing raw driver state?
8. Does the token bind endpoint kind, tenant, filters, sort, limit, and query/schema version?
9. Are expiry, key rotation, and incompatible-token handling implemented?
10. Does every request enforce authorization **independently** of cursor verification?
11. Does the API avoid promising random pages/offsets or total counts when unsupported?
12. Are `hasMore` and `nextCursor` derived from valid continuation state rather than guessing from item count?
13. Do you avoid truncating fetched rows and skipping over them with the next paging state?
14. For multi-bucket feeds, does the cursor merge algorithm **preserve prefetched rows**?
15. Does the contract explicitly document behavior under concurrent inserts/deletes/updates?
16. Are `limit`, rows/bytes, partitions, pages, in-flight requests, and timeouts capped?
17. Are invalid/expired/stale cursor errors and Cassandra timeouts mapped to distinct error codes?
18. Are raw tokens, PII, and secrets excluded from logs and analytics?
19. Are regular consistency levels and DC/routing policies explicitly defined?
20. Is reconciliation in place for denormalized feed tables when source data changes?
21. Have Spring Data versions and `CassandraPageRequest`/`Slice` compatibility been verified?
22. Do integration tests cover large datasets, duplicate timestamps, final pages, and filter-mismatch tokens?
23. Do security tests cover cross-tenant access, tampering, expiry, and key rotation?
24. Are p95/p99 latency, cursor errors, rows/page, and read fan-out metrics collected?
25. Is there a schema/query migration plan for in-flight unexpired cursors?

## 43. Key Takeaways

- **Cassandra API design must start from access patterns.** Partition keys and clustering order determine efficient queries, not free-form frontend `Pageable` parameters.
- **A cursor is a continuation of the same query.** Paging state is neither a page number nor an offset, and cannot be reused across different tenants, filters, or limits.
- **`setPageSize` only controls fetch page size**, not total counts or snapshots. `LIMIT` does not automatically produce a cursor.
- **Opaque cursors must be protected**: use HMAC or authenticated encryption, bind tenant/query/filter/sort/limit/version, and enforce expiry and size caps. Base64 **is not security**.
- **Authorization must be checked on every request**; a validly signed token does not grant access to another tenant.
- **Do not promise immutable snapshots**: concurrent writes/deletes can affect subsequent pages. Refresh to see new items; audit snapshots need a different design.
- **`Slice` usually fits better than `Page`** when total row counts are unnecessary. Check `CassandraPageRequest` and scrolling APIs for your Spring Data version.
- **Arbitrary sorts/filters usually need separate read models/indexes/search.** Sorting a few fetched rows is not sorting the whole dataset.
- **Time buckets and multi-partition reads** require dedicated cursors/merge logic; a single paging state cannot move across buckets.
- **Resource bounds matter as much as correctness**: limits, bytes, partitions, concurrency, timeouts, error mapping, and metrics belong in the API contract.
- **Repository, `CassandraTemplate`, and Java Driver do not alter Cassandra semantics.** Pick the abstraction that accurately expresses the query/cursor and enforces limits.

### References

- [Apache Cassandra – Data modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra – CQL DML and SELECT](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra – CQL data definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html)
- [Apache Cassandra Java Driver – Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Apache Cassandra Java Driver – Prepared statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Apache Cassandra Java Driver – Consistency](https://apache.github.io/cassandra-java-driver/4.18.0/core/consistency/)
- [Spring Data for Apache Cassandra – Pagination](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Repository query methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data for Apache Cassandra – Reference](https://docs.spring.io/spring-data/cassandra/reference/)
