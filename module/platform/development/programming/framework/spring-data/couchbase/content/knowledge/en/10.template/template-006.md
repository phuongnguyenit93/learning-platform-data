# Selecting One Result, All Results, or Paginated Results

## Learning Objectives

After this lesson, you will be able to:

1. Choose the right terminal operation on `CouchbaseOperations.findByQuery`: `one()`, `first()`, `all()`, `count()`, `exists()`, or `stream()`.
2. Clearly distinguish **a query that must return at most one result** from **only wanting to take the first result**; handle empty results and duplicate records.
3. Apply `Sort`, `Pageable`, `Query.with(pageable)`, `limit()`, and `skip()` to read part of a dataset without loading everything into memory.
4. Build `Page<T>` or `Slice<T>` in the service layer when using Template; choose a repository when built-in pagination capabilities are needed.
5. Understand the impact of sort order, SQL++ indexes, query consistency, concurrent data changes, and large offsets on results across pages.
6. Recognize differences between synchronous and reactive return types; determine when querying by document ID is more efficient.

**Module context:** `SPRING_DATA_COUCHBASE` builds the Couchbase data access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++. The **Template** chapter focuses on controlling operations through `CouchbaseOperations`, from bucket/scope/collection selection, indexes, TTL, and CAS to consistency, transactions, and the reactive API. This lesson focuses on **how many results to retrieve** from a query, rather than document write/delete techniques.

## 1. From One Search Requirement to Three Data Retrieval Modes

Imagine a service recording business events: operators may need to find a single event by `externalRef`, inspect the earliest event by timestamp, fetch a list for report export, or display an event table with 20 rows per page.

For the same set of documents, how results are requested determines the service contract:

| Need | Result Retrieval Approach | Considerations |
| --- | --- | --- |
| At most one event matching `externalRef` within a tenant | `one()` | If more than one match exists, a data error must be detected |
| Get the oldest event to process next | `first()` **with deterministic sort** | "First" has no stable meaning without sorting |
| Fetch up to 100 events to export a subset of data | `all()` with `limit(100)` | Caps the number of items loaded into memory |
| View page 3, with 20 events per page | `Query.with(Pageable)` + `all()` | Requires stable sorting and offset calculation |
| Need total result count and total pages | Page query + `count()` → `PageImpl` | Counting consumes resources and is not necessarily from the same snapshot as the page content |
| Only need to know if matching records exist | `exists()` | Avoids reading full documents unnecessarily |
| Only need the count of matching records | `count()` | Avoids transferring all entities to the application |

```mermaid
flowchart TD
    A["Need to read by condition"] --> B{"Exact document ID known?"}
    B -- "Yes" --> C["findById(...).one(id)<br/>KV, no secondary index needed"]
    B -- "No" --> D["findByQuery(Entity.class).matching(query)"]
    D --> E{"How many needed?"}
    E -- "At most one, catch duplicates" --> F["one()"]
    E -- "Take one prioritized record" --> G["Sort + first()"]
    E -- "Many, bounded" --> H["limit + all()"]
    E -- "Page by page" --> I["Pageable in Query + all()"]
    I --> J["Total count needed? count() + PageImpl"]
```

**Distinguish before writing code:** `findById(...).one(id)` uses a key to read **a specific document** via KV; `findByQuery(...).one()` queries **by condition** via the Query Service, then checks the cardinality of the matched set. Both share the word `one`, but their semantics and input types differ.

## 2. Sample Data and Index Design

The example uses bucket `appdata`, scope `analytics`, and collection `activity_events`. Each document stores:

- `id`: document key, e.g., `activity::event-001`.
- `tenantId`: tenant owning the record.
- `externalRef`: reference identifier from the source system.
- `state`: `READY` or `ARCHIVED`.
- `createdAtEpoch`: event timestamp in Unix seconds.
- `eventKey`: JSON field holding a unique, immutable sort key, such as the document ID string.

Why need `eventKey` if we already have the document ID? The ID lives in Couchbase metadata, whereas a dedicated JSON field makes `Sort.by("eventKey")` examples easy to understand, easy to control in indexes, and provides a clear tie-breaker. Real systems can design sorting by `META().id` via SQL++ if it meets requirements and the query plan is verified.

### Spring Data Entity

```java
package com.example.analytics;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("analytics")
@Collection("activity_events")
public class ActivityEvent {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String externalRef;

    @Field
    private String state;

    @Field
    private long createdAtEpoch;

    @Field
    private String eventKey;

    public ActivityEvent() {
    }

    public ActivityEvent(
            String id,
            String tenantId,
            String externalRef,
            String state,
            long createdAtEpoch) {
        this.id = id;
        this.tenantId = tenantId;
        this.externalRef = externalRef;
        this.state = state;
        this.createdAtEpoch = createdAtEpoch;
        this.eventKey = id;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getExternalRef() { return externalRef; }
    public void setExternalRef(String externalRef) {
        this.externalRef = externalRef;
    }

    public String getState() { return state; }
    public void setState(String state) { this.state = state; }

    public long getCreatedAtEpoch() { return createdAtEpoch; }
    public void setCreatedAtEpoch(long createdAtEpoch) {
        this.createdAtEpoch = createdAtEpoch;
    }

    public String getEventKey() { return eventKey; }
    public void setEventKey(String eventKey) {
        this.eventKey = eventKey;
    }
}
```

In a real application, ensure `eventKey` is unique and immutable if used as a sort/pagination key. In the example, the constructor sets `eventKey = id`, while the public setter is only for mapping illustration and does not replace business validation.

### Creating Indexes for Each Query Type

If the bucket/scope/collection already exist, only create the indexes; otherwise, create the container objects first via Couchbase administration tools.

```sql
-- Query list by tenant, status, and chronological order.
CREATE INDEX `idx_activity_feed`
ON `appdata`.`analytics`.`activity_events`
   (tenantId, state, createdAtEpoch, eventKey);

-- Query source reference by tenant.
CREATE INDEX `idx_activity_external_ref`
ON `appdata`.`analytics`.`activity_events`
   (tenantId, externalRef);
```

These indexes are design suggestions for the example and do not guarantee optimality in every system. Spring Data may add entity-type metadata conditions (such as `_class`); inspect the actual SQL++ query and run `EXPLAIN` on that exact query. `findById` by ID does not require a secondary index, whereas attribute-based lookups typically do.

## 3. one(): Requiring at Most One Result

`one()` on **findByQuery** returns `Optional<T>` in the imperative API. Its contract is:

- **0 matches** → `Optional.empty()`.
- **1 match** → `Optional.of(entity)`.
- **2 or more matches** → `IncorrectResultSizeDataAccessException`.

Example finding an event by business key `externalRef` within a tenant:

```java
import java.util.Optional;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

public Optional<ActivityEvent> findUniqueExternalRef(
        String tenantId,
        String externalRef) {

    QueryCriteria criteria = QueryCriteria.where("tenantId")
            .is(tenantId)
            .and("externalRef").is(externalRef);

    return operations
            .findByQuery(ActivityEvent.class)
            .matching(Query.query(criteria))
            .one();
}
```

If two documents share the same `tenantId + externalRef`, the query does not simply pick an arbitrary record; it reports a result-size error. This is useful when detecting data that violates uniqueness assumptions.

**However, `one()` does not create a unique constraint in Couchbase.** The secondary index in the example assists queries and is not a unique constraint. If business logic must prevent duplicates on write, design IDs, identifier mapping, or an appropriate write strategy upfront. Do not wait until read time to handle duplicate events.

### oneValue(): The Nullable Variant

Some versions of Spring Data Couchbase provide `oneValue()`:

```java
ActivityEvent event = operations
        .findByQuery(ActivityEvent.class)
        .matching(Query.query(criteria))
        .oneValue(); // null if not found, error if multiple matches
```

Use `one()` when you want absence expressed explicitly via `Optional`; use `oneValue()` when boundary code expects a nullable value and already has a handling policy. Never convert the multiple-matches case into `null`, as that hides a data integrity discrepancy.

### Avoiding a Common Mistake with limit

```java
// Wrong if you want to detect more than one match.
Optional<ActivityEvent> result = operations
        .findByQuery(ActivityEvent.class)
        .matching(Query.query(criteria).limit(1))
        .one();
```

`limit(1)` restricts the results the Query Service can return. Then `one()` no longer has a chance to detect multiple results beyond that cap. If the goal is checking uniqueness, **do not put `limit(1)` before `one()`**.

## 4. first(): Taking One Prioritized Result Without Requiring Uniqueness

`first()` returns `Optional<T>`: empty if no match, and if there are multiple matches, it selects the first result according to the query order. It does **not** treat multiple matches as an error.

Example retrieving the earliest `READY` event for a tenant:

```java
import java.util.Optional;
import org.springframework.data.domain.Sort;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

public Optional<ActivityEvent> findOldestReady(String tenantId) {

    Query query = Query.query(
            QueryCriteria.where("tenantId").is(tenantId)
                    .and("state").is("READY"))
            .with(Sort.by(
                    Sort.Order.asc("createdAtEpoch"),
                    Sort.Order.asc("eventKey")));

    return operations
            .findByQuery(ActivityEvent.class)
            .matching(query)
            .first();
}
```

Both sort criteria are meaningful:

1. `createdAtEpoch ASC` puts the oldest event first.
2. `eventKey ASC` breaks ties when multiple events share the same timestamp, making the order deterministic.

If `Sort` is omitted, "first" is merely whichever record appears first in the query output; Couchbase does not guarantee it is the oldest record or a stable ID across runs.

**Direct comparison:**

| Match Set | `one()` | `first()` |
| --- | --- | --- |
| Empty | `Optional.empty()` | `Optional.empty()` |
| One record A | `Optional.of(A)` | `Optional.of(A)` |
| Two records A, B | Throws multiple-results error | Picks A if A comes first per sort |
| No sort declared | Still checks cardinality | No guarantee which record is "first" |

`firstValue()` is the variant returning the entity or `null`, corresponding to `first()` without `Optional`. Check the API of your locked version if using this variant.

### first() Is Not a Job-Locking Mechanism

If two workers concurrently call `first()` to find the next event and then process it, both may see the same document. To "claim a single job", you need a status update with CAS, a transaction, or a proper distributed queue. Picking the first record is only a SQL++ read.

## 5. all(): Retrieving a List with Conditions and Reasonable Limits

`all()` returns `List<T>`, **not `Page<T>`**, and does not include total record counts. When there are no matches, it returns an empty list rather than `null`.

```java
import java.util.List;
import org.springframework.data.domain.Sort;

public List<ActivityEvent> findRecentReady(
        String tenantId, int maxResults) {

    if (maxResults < 1 || maxResults > 100) {
        throw new IllegalArgumentException(
                "maxResults must be between 1 and 100");
    }

    Query query = Query.query(
            QueryCriteria.where("tenantId").is(tenantId)
                    .and("state").is("READY"))
            .with(Sort.by(
                    Sort.Order.desc("createdAtEpoch"),
                    Sort.Order.asc("eventKey")))
            .limit(maxResults);

    return operations
            .findByQuery(ActivityEvent.class)
            .matching(query)
            .all();
}
```

The query returns at most `maxResults` events, starting from the newest event with a tie-breaker on equal timestamps. Keep in mind:

- `all()` does not automatically return a single page or enforce a safe cap. Omitting `limit` can load huge lists into memory.
- `Query.limit(n)` caps **the number returned**, but does not tell you the total matching documents.
- If you only need to know whether matches exist, use `exists()`; if you only need the match count, use `count()`.
- If a filter can return millions of rows, consider paging, controlled streaming, or an export pipeline instead of one massive list.

### count() and exists(): Do Not Read Entities Unnecessarily

```java
QueryCriteria filter = QueryCriteria.where("tenantId")
        .is("tenant-42")
        .and("state").is("READY");

long totalReady = operations
        .findByQuery(ActivityEvent.class)
        .matching(Query.query(filter))
        .count();

boolean anyReady = operations
        .findByQuery(ActivityEvent.class)
        .matching(Query.query(filter))
        .exists();
```

`count()` returns `long`; `exists()` returns `boolean`. Counting the whole set can cost more resources than checking for at least one match. Use the terminal that accurately expresses the business question.

### stream(): Does Not Mean Free Pagination

`findByQuery(...).stream()` returns a Java `Stream<T>`. It can be helpful when processing items via the Stream API; however, you must close the stream when finished and still evaluate query behavior, memory, resources, and client-side throughput.

```java
try (java.util.stream.Stream<ActivityEvent> events = operations
        .findByQuery(ActivityEvent.class)
        .matching(Query.query(filter).limit(100))
        .stream()) {

    long processed = events
            .filter(e -> e.getCreatedAtEpoch() > 0)
            .count();
}
```

Java's Stream does not turn a SQL++ query into infinite pagination or eliminate the cost of huge result sets. Limiting the query remains important.

## 6. Pagination in Template Using Query.with(Pageable)

### 6.1. Understanding PageRequest, skip, and limit

`Pageable` is a specification containing page number, page size, and sort. Spring Data uses the convention of **0-based page numbers**:

- `PageRequest.of(0, 20)` fetches the first page, offset 0.
- `PageRequest.of(1, 20)` fetches the second page, offset 20.
- `PageRequest.of(2, 20)` fetches the third page, offset 40.

In Spring Data Couchbase's `Query` API, `with(Pageable)` sets `skip`, `limit`, and `Sort`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import java.util.List;

Pageable pageable = PageRequest.of(
        2, 20,
        Sort.by(
                Sort.Order.asc("createdAtEpoch"),
                Sort.Order.asc("eventKey")));

Query query = Query.query(
        QueryCriteria.where("tenantId").is("tenant-42")
                .and("state").is("READY"))
        .with(pageable);

List<ActivityEvent> thirdPageItems = operations
        .findByQuery(ActivityEvent.class)
        .matching(query)
        .all();
```

With unchanging data and deterministic sorting, this query is conceptually equivalent to `OFFSET 40 LIMIT 20`. Because the terminal is still `all()`, the returned value is `List<ActivityEvent>`, without `totalElements`, `totalPages`, or `hasNext`.

```sql
SELECT e.*
FROM `appdata`.`analytics`.`activity_events` AS e
WHERE e.tenantId = "tenant-42"
  AND e.state = "READY"
ORDER BY e.createdAtEpoch ASC, e.eventKey ASC
LIMIT 20 OFFSET 40;
```

The SQL++ above illustrates the conditions and ordering. Spring Data may automatically add metadata, document key, CAS, and entity-type conditions when generating the actual query. Run `EXPLAIN` on the query actually emitted by the application when optimizing indexes.

### 6.2. Mistake: Only offset + limit Without Sorting

Suppose there are 30 documents and pages 1 and 2 each fetch 10 documents. Without `ORDER BY`, the Query Service does not guarantee result order. Two calls may see the same document on both pages or omit a document, even when no notable business mutations occurred.

The minimal solution is a **total, deterministic order**: timestamp field + unique tie-breaker; ensure sort key data is not modified arbitrarily. When data continuously grows or shrinks, stable sorting still does not provide a snapshot across multiple calls; choose a cursor/keyset or snapshot strategy when high consistency is required.

## 7. Returning Page<T>: Page Data and Total Count

An admin API often wants a response shaped like:

```json
{
  "page": 2,
  "size": 20,
  "totalElements": 133,
  "totalPages": 7,
  "hasNext": true,
  "content": ["... up to 20 events ..."]
}
```

This is an **illustrative response format**, not the default JSON serialization of `PageImpl` across all Spring MVC versions.

The `findByQuery(...).all()` terminal only returns a list. To return `Page<ActivityEvent>` from the service layer, execute **a query for one page** and **a query counting total matches**, then combine the results using `PageImpl`.

```java
package com.example.analytics;

import java.util.List;

import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class ActivityEventSearchService {

    private final CouchbaseOperations operations;

    public ActivityEventSearchService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    public Page<ActivityEvent> findReadyPage(
            String tenantId, int page, int size) {

        validateRequest(tenantId, page, size);

        Pageable pageable = PageRequest.of(
                page, size,
                Sort.by(
                        Sort.Order.asc("createdAtEpoch"),
                        Sort.Order.asc("eventKey")));

        Query contentQuery = Query.query(readyCriteria(tenantId))
                .with(pageable);

        List<ActivityEvent> content = operations
                .findByQuery(ActivityEvent.class)
                .matching(contentQuery)
                .all();

        // Use a NON-paginated query to count the entire match set.
        long total = operations
                .findByQuery(ActivityEvent.class)
                .matching(Query.query(readyCriteria(tenantId)))
                .count();

        return new PageImpl<>(content, pageable, total);
    }

    private QueryCriteria readyCriteria(String tenantId) {
        return QueryCriteria.where("tenantId").is(tenantId)
                .and("state").is("READY");
    }

    private void validateRequest(
            String tenantId, int page, int size) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is empty");
        }
        if (page < 0 || page > 1000) {
            throw new IllegalArgumentException(
                    "Page number out of supported range");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Page size must be between 1 and 100");
        }
    }
}
```

The code above clearly illustrates the roles of each component:

1. `PageRequest` holds page number, page size, and sort.
2. `Query.with(pageable)` fetches **one slice** of the match set.
3. `all()` returns the page data as `List<ActivityEvent>`.
4. `count()` on a **new query without skip/limit** returns the total matches.
5. `PageImpl` combines content and metadata, computing total pages and pagination behavior per Spring Data Commons.

**Important on consistency:** The content query and the count query are two separate accesses to the Query Service. If documents are added, deleted, change state, or the index updates between them, the total count may not match the content at the exact same instant. `PageImpl` does not turn two queries into one snapshot or transaction.

### The Cost of count()

Returning `Page` usually requires a total count query; for very large datasets or complex filters, `count()` can increase Query Service load. If the UI only needs "is there a next page?", consider `Slice` to avoid counting the total.

## 8. Returning Slice<T>: Fetching N + 1 to Know If There Is a Next Page

`Slice<T>` holds `content`, `pageable`, and `hasNext`; it does not require `totalElements` or `totalPages`.

The idea: if the UI asks for 20 items, read **21 items** at the page's offset. If 21 are returned, return the first 20 items and `hasNext=true`. If at most 20 are returned, there is no next page in the set observed when the query ran.

```java
import java.util.List;

import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.SliceImpl;
import org.springframework.data.domain.Sort;

public Slice<ActivityEvent> findReadySlice(
        String tenantId, int page, int size) {

    validateRequest(tenantId, page, size);

    Sort order = Sort.by(
            Sort.Order.asc("createdAtEpoch"),
            Sort.Order.asc("eventKey"));

    Pageable pageable = PageRequest.of(page, size, order);

    Query query = Query.query(readyCriteria(tenantId))
            .with(order)
            .skip(pageable.getOffset())
            .limit(size + 1);

    List<ActivityEvent> rows = operations
            .findByQuery(ActivityEvent.class)
            .matching(query)
            .all();

    boolean hasNext = rows.size() > size;

    List<ActivityEvent> content =
            List.copyOf(rows.subList(0, Math.min(size, rows.size())));

    return new SliceImpl<>(content, pageable, hasNext);
}
```

> **Note on code placement:** The method above is a second method on `ActivityEventSearchService` from section 7, as it reuses `operations`, `validateRequest`, and `readyCriteria`.

**Why use `skip(pageable.getOffset())` instead of `with(PageRequest.of(page, size+1, sort))`?** Because a PageRequest of size `size+1` computes offset as `page × (size+1)`, shifting the starting point from the second page onward. The approach above keeps offset at `page × size`, while reading one extra item at the exact right position.

The N+1 approach still suffers from high OFFSET cost as the page increases. Moreover, when documents are added/deleted during pagination, `hasNext` reflects **the current query result**, not a guarantee that all subsequent pages will remain unchanged.

### Page or Slice?

| UI Question | Should Use | Cost / Guarantee |
| --- | --- | --- |
| "Page 3/7, total 133 records" | `Page<T>` | Needs total count; metadata may change between queries |
| "View 20 records, load more if available" | `Slice<T>` | Reads N+1, avoids running a separate count |
| "I just need exactly 20 records, don't care about next page" | `List<T>` | One query with limit and sort |
| "Read by known key" | `findById` | Avoids unnecessary indexing/pagination queries |
| "Deep scrolling across hundreds of thousands of items" | Appropriate cursor/keyset | Avoids huge OFFSET; requires cursor and stable sort key |

## 9. Deep Pagination: OFFSET vs. Keyset/Cursor

OFFSET is convenient for UIs with buttons to jump to a specific page number. However, when `OFFSET = 200000`, the Query Service typically must locate/traverse the data preceding the page to know which items to skip; cost can grow significantly even though the final page has only 20 items. Meanwhile, inserting or deleting records before the OFFSET position between two requests can cause duplicate or skipped items.

**Keyset pagination** replaces page numbers with a key marker from the last item of the previous page. Example sorting ascending by `(createdAtEpoch, eventKey)`:

```sql
-- First fetch has no cursor condition; retrieve the first 20 records.
SELECT e.*
FROM `appdata`.`analytics`.`activity_events` AS e
WHERE e.tenantId = $tenantId
  AND e.state = "READY"
ORDER BY e.createdAtEpoch ASC, e.eventKey ASC
LIMIT 20;

-- Next fetch passes lastEpoch and lastKey from the previous page's last item.
SELECT e.*
FROM `appdata`.`analytics`.`activity_events` AS e
WHERE e.tenantId = $tenantId
  AND e.state = "READY"
  AND (
       e.createdAtEpoch > $lastEpoch
       OR (
            e.createdAtEpoch = $lastEpoch
            AND e.eventKey > $lastKey
       )
  )
ORDER BY e.createdAtEpoch ASC, e.eventKey ASC
LIMIT 20;
```

The variables `$tenantId`, `$lastEpoch`, and `$lastKey` are **named query parameters** in Couchbase SQL++; never interpolate raw user input into SQL++ strings. With real data, you need appropriate indexes, permissions, and `EXPLAIN` verification.

Cursors avoid scanning past all preceding rows and are usually suited for feeds or long sequential processing. In exchange, they do not directly support "jumping to page 147", and do not guarantee an immutable snapshot if remaining documents change during reading. Sort criteria must include a sufficiently unique tie-breaker that is not modified between page fetches.

## 10. When to Use Repository for Built-in Page/Slice?

Spring Data Couchbase repositories support queries with `Pageable` and return types `Page<T>` or `Slice<T>` in appropriate cases. Interface example:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface ActivityEventRepository
        extends CouchbaseRepository<ActivityEvent, String> {

    Page<ActivityEvent> findByTenantIdAndState(
            String tenantId, String state, Pageable pageable);

    Slice<ActivityEvent> findByTenantIdAndStateOrderByCreatedAtEpochAsc(
            String tenantId, String state, Pageable pageable);
}
```

Use **one** suitable method in a real repository, rather than declaring two competing methods that clutter the API. The two signatures above merely illustrate different return types. `Pageable` must not be null, and sort must be specified consistently; in production systems, include the `eventKey` tie-breaker for stable pagination.

**Choose Repository when** queries are relatively fixed and you want built-in Page/Slice with minimal boilerplate. **Choose Template when** predicates are assembled dynamically, or you need to adjust consistency, projections, collections, or build custom paging control. Both leverage Spring Data's mapping capabilities and can coexist in one application.

Note when using manual SQL++ `@Query` in repositories: avoid placing duplicate `ORDER BY`, `LIMIT`, `OFFSET` clauses if the query method already accepts `Pageable` and the infrastructure appends pagination clauses. Verify syntax supported by your Spring Data version.

## 11. Reactive: one(), first(), and all() Returning Mono/Flux

With `ReactiveCouchbaseOperations`, cardinality semantics are preserved while return types differ:

| Reactive Terminal | Return Type | No Match | Multiple Matches |
| --- | --- | --- | --- |
| `one()` | `Mono<T>` | `Mono.empty()` | Result-size error signal |
| `first()` | `Mono<T>` | `Mono.empty()` | Emits first item per query |
| `all()` | `Flux<T>` | Flux completes emitting no items | Emits multiple items |
| `count()` | `Mono<Long>` | Emits `0L` | Emits match count |
| `exists()` | `Mono<Boolean>` | Emits `false` | Emits `true` |

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ReactiveActivitySearch {

    private final ReactiveCouchbaseOperations operations;

    public ReactiveActivitySearch(ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<ActivityEvent> findByExternalRef(
            String tenantId, String ref) {
        return operations.findByQuery(ActivityEvent.class)
                .matching(Query.query(
                        QueryCriteria.where("tenantId").is(tenantId)
                                .and("externalRef").is(ref)))
                .one();
    }

    public Flux<ActivityEvent> findPage(
            String tenantId, int page, int size) {

        if (page < 0 || size < 1 || size > 100) {
            return Flux.error(new IllegalArgumentException(
                    "Invalid pagination parameters"));
        }

        Query query = Query.query(
                QueryCriteria.where("tenantId").is(tenantId)
                        .and("state").is("READY"))
                .with(PageRequest.of(
                        page, size,
                        Sort.by(
                                Sort.Order.asc("createdAtEpoch"),
                                Sort.Order.asc("eventKey"))));

        return operations.findByQuery(ActivityEvent.class)
                .matching(query)
                .all();
    }
}
```

A `Flux<T>` returned by `all()` is still the publisher of a **paginated query** driven by `Query.with(PageRequest)`. To return `Mono<Page<T>>`, the application must combine data and count in an appropriate reactive model, or use a reactive repository supporting that contract; never call `block()` on a WebFlux event loop.

When a publisher has multiple subscribers, the data access operation may execute multiple times. `one()`'s result-size error is signaled via the publisher's error channel, not via `Optional.empty()`.

## 12. Consistency and Performance When Paginating in Couchbase

### 12.1. Query Service, Indexes, and REQUEST_PLUS

`findByQuery` executes as SQL++ on the Query Service, unlike KV commands by ID. Indexes typically update asynchronously: a newly written document may not immediately appear in attribute queries, even if already readable via `findById`.

When the Query Service must wait for indexes to catch up with mutations before running, consider scan consistency:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

List<ActivityEvent> freshPage = operations
        .findByQuery(ActivityEvent.class)
        .withConsistency(QueryScanConsistency.REQUEST_PLUS)
        .matching(Query.query(
                QueryCriteria.where("tenantId").is("tenant-42"))
                .with(PageRequest.of(
                        0, 20,
                        Sort.by("createdAtEpoch", "eventKey"))))
        .all();
```

`REQUEST_PLUS` can increase wait times if there is an index backlog. It **does not create a consistent snapshot across multiple calls**, does not turn page and count into a single atomic query, and does not replace transactions. Check the `withConsistency` method name / corresponding variants in your dependency version.

### 12.2. Concurrency, CAS, and Data State

If a document changes `state` from `READY` to `ARCHIVED` between fetching page 1 and page 2, it may drop out of the match set and shift the positions of later documents. If a new document is inserted with a timestamp earlier than the last item on the page, OFFSET and cursors may observe different datasets.

`@Version`/CAS helps protect the update condition of **one document** when writing with proper optimistic locking; it does not lock an entire SQL++ predicate set. For exports requiring a logical point-in-time snapshot, design data versioning, cutoff markers, or an appropriate mechanism beyond increasing scan consistency.

### 12.3. Choosing Indexes and Measuring Cost

Inspect the plan for the equivalent pagination query:

```sql
EXPLAIN
SELECT e.*
FROM `appdata`.`analytics`.`activity_events` AS e
WHERE e.tenantId = "tenant-42"
  AND e.state = "READY"
ORDER BY e.createdAtEpoch ASC, e.eventKey ASC
LIMIT 20 OFFSET 1000;
```

Observe index scan, sort, scanned document count, p95/p99 latency, and Query Service load. A multi-column index is not automatically optimal for every filter/sort. If tenant-partitioned data is large, evaluate index key order, partitioning, and real access patterns.

For public APIs, cap `size` and `page`, authenticate tenant from the security context, and avoid allowing sorts on unindexed fields or overly heavy queries. Do not log sensitive data from page contents.

## 13. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `first()` when uniqueness is truly required | Hides business-level duplicate records | Use `one()` and handle cardinality errors |
| Using `one()` after `limit(1)` | Loses ability to detect multiple matches | Do not limit to one item when checking uniqueness |
| Calling `all()` on an unbounded dataset | Exhausts RAM, bandwidth, causes timeouts | Use `limit`, paging, or batched export mechanisms |
| Omitting sort during pagination | Pages can duplicate or skip items | Use a total order with a unique tie-breaker |
| Sorting only by a timestamp that can collide | Non-deterministic ordering among same-timestamp items | Add immutable `eventKey` to ORDER BY |
| Thinking `.with(pageable).all()` returns `Page<T>` | Wrong return type and missing metadata | Build `PageImpl` with separate count or use repository |
| Calling `count()` on a query that already has skip/limit and treating it as total | Total is wrong or implementation-dependent | Use a fresh non-paginated query to count the full predicate |
| Building Slice with `PageRequest(page, size+1)` | Offset from page 2 onward is skewed | Keep `offset = page × size`, only increase limit to `size+1` |
| Using very large OFFSET | Slow queries, prone to duplicates/skips under mutations | Use keyset/cursor where appropriate |
| Thinking `REQUEST_PLUS` guarantees a multi-page snapshot | Concurrent changes still happen between queries | Design cutoff/snapshot/transaction if business requires it |
| Forgetting tenant filter | May leak another tenant's data | Obtain tenant from authenticated context |
| Querying by attributes without a suitable index | Missing index error or full scan | Create index, inspect `EXPLAIN` and load metrics |

## 14. Hands-On Practice

Prepare bucket `appdata`, scope `analytics`, collection `activity_events`, and the indexes from section 2. Use test data only. Create 35 `READY` documents for `tenant-42`, plus at least 5 `ARCHIVED` documents and 5 documents for another tenant. Among the 35 `READY` records, intentionally create several events sharing the same `createdAtEpoch` but with different `eventKey` values.

1. **Cardinality:** Run `one()` on an `externalRef` with zero matches, exactly one match, and two matches. Observe `Optional.empty()`, the entity, and `IncorrectResultSizeDataAccessException`.
2. **First:** Use `first()` to retrieve the oldest `READY` event. Omit sort and observe that order is not guaranteed; add `createdAtEpoch + eventKey` to make the result deterministic.
3. **All:** Use `all()` with `limit(10)` and compare against `count()` on the same unlimited predicate. Verify that a 10-item list does not represent the whole set.
4. **Page:** Fetch pages `0, 1, 2` with size 10. Check corresponding offsets `0, 10, 20`, `totalElements=35`, and `totalPages=4` when data is unchanged.
5. **Slice:** Read slices of size 10 using the N+1 technique. Confirm `hasNext` on pages 0, 1, 2 is `true` and page 3 is `false` for a 35-item dataset.
6. **Sort:** Add two more documents with the same timestamp and different `eventKey` values. Verify data across two consecutive pages does not reorder if no mutations occur between reads.
7. **Index:** Use `EXPLAIN` to see which index is actually chosen; compare latency as OFFSET grows.
8. **Concurrency:** Between fetching two pages, change a document's status or insert a new document whose timestamp falls on the first page. Observe why paging does not provide a full-set snapshot.
9. **Reactive:** Port one query to `ReactiveCouchbaseOperations`. Compare `Mono.empty()`, `Mono<T>`, and `Flux<T>`; observe when subscription triggers execution.
10. **API Selection:** For three use cases—*detail by ID*, *table with total pages*, *infinite-scroll feed*—decide between KV, Page, Slice, or cursor and explain the trade-offs.

### Self-Check Questions

- How do `one()` and `first()` differ when there are two matches?
- When should you call `findById(...).one(id)` instead of `findByQuery(...).one()`?
- Why must `Pageable` have a stable sort, and why is a single timestamp sometimes not enough?
- Why does `.matching(query.with(pageable)).all()` return `List<T>` rather than `Page<T>`?
- What information does `Page<T>` need that `Slice<T>` does not necessarily require?
- Why does `REQUEST_PLUS` not guarantee pages and count come from the exact same data snapshot?

## Official References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Javadoc — ExecutableFindByQueryOperation.TerminatingFindByQuery: one, first, all, count, exists](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.TerminatingFindByQuery.html).
- [Javadoc — Query.with(Pageable), skip, limit, and Sort](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html).
- [Spring Data Couchbase — Repository paging and sorting](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Spring Data Commons — Paging, Slice, Page, and limits](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html).
- [Javadoc — ReactiveFindByQueryOperation.TerminatingFindByQuery](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ReactiveFindByQueryOperation.TerminatingFindByQuery.html).

> **Example limitations:** The Java snippets illustrate modern Spring Data Couchbase APIs and assume an active connection, read permissions, scope/collection, and appropriate indexes. When integrating, check the Javadoc for your exact dependency version, verify query plans, and test pagination under concurrent data mutations.
