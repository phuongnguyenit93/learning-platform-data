# Optimizing Projections, Batch Queries, and Pagination While Preserving Clear Boundaries

## 1. The Data-Reading Problem in Layered Applications

A learning-progress screen needs to display course title, status, updated timestamp, and latest assessment score. Each learner can have thousands of records. If the use case loads full entities and only then filters, sorts, and paginates in memory, the application reads far too much data. If the adapter calls a separate repository query for every row to fetch the latest score, query count grows with the number of records (N+1). If JPA entities or framework pagination types are returned directly from the API, Clean Architecture boundaries leak.

Three techniques commonly work together:

- **Projection:** read only the fields required for a specific screen or report.
- **Batch query:** load related data for a group of IDs in a few queries rather than one query per row.
- **Pagination:** bound the number of returned records and determine where to read next.

Performance optimization does not mean putting SQL or ORM code into use cases. The application defines the data and read behavior the product needs; the persistence adapter chooses the appropriate projection, joins, batching, indexes, and pagination strategy.

## 2. Keeping Read Boundaries Under the Dependency Rule

A read flow can proceed as follows:

```mermaid
flowchart LR
    UI["UI / HTTP request"] --> H["HTTP adapter"]
    H --> IP["SearchProgress input port"]
    IP --> UC["SearchProgress use case"]
    UC --> OP["ProgressReader output port"]
    OP --> DB["SQL / ORM adapter"]
    DB --> OP
    OP --> UC
    UC --> H
    H --> UI
```

The application owns the input port, output port, query model, and result model. The outer adapter implements the output port using JDBC, JPA, a document store, or a search service. The HTTP adapter translates query parameters into application types and maps the result into a response DTO.

A use case should not receive:

- JPA entities, Hibernate proxies, or lazy collections.
- Spring Data `Page`, `Pageable`, `Sort`, or `Specification`.
- `HttpServletRequest`, framework responses, or query parameter maps.
- Raw SQL strings, arbitrary column names, or connection objects.

Those types describe implementation technology. The application contract must express query intent independently of technology.

## 3. A Projection Is an Intentional Read Model

A projection is a structure containing only the data needed for a specific read requirement. It does not need to be a domain entity and should not be used as an aggregate for updates.

A screen-specific projection does not mean implementing full CQRS or event sourcing. You can keep one write domain model and a few optimized read projections within the same application; only split out a separate read store when scale and operational needs justify the trade-off.

For example, a list screen only needs:

| Field | Source | Used for |
| --- | --- | --- |
| progressId | StudyProgress | Row identifier and tie-breaker |
| courseTitle | Course | Displaying course title |
| status | StudyProgress | Displaying status |
| updatedAt | StudyProgress | Displaying update timestamp |
| latestScore | AssessmentAttempt | Displaying latest result |

There is no need to load the entire Course, Learner, all AssessmentAttempts, or event history if the screen does not use them. Reducing loaded columns and relations lowers I/O, object allocations, and the risk of accidentally triggering lazy loading.

### 3.1. Application-Owned Query Model and Projection

```java
// application/progress/ProgressSummary.java
package vn.edu.learning.progress.application;

import java.time.Instant;
import java.math.BigDecimal;
import java.util.Objects;
import java.util.Optional;

public record ProgressSummary(
        String progressId,
        String courseId,
        String courseTitle,
        ProgressStatus status,
        Instant updatedAt,
        Optional<BigDecimal> latestScore) {
    public ProgressSummary {
        Objects.requireNonNull(status);
        Objects.requireNonNull(updatedAt);
        latestScore = latestScore == null ? Optional.empty() : latestScore;
    }
}
```

```java
// application/progress/ProgressStatus.java
package vn.edu.learning.progress.application;

public enum ProgressStatus {
    NOT_STARTED,
    IN_PROGRESS,
    COMPLETED
}
```

```java
// application/progress/ProgressSearchQuery.java
package vn.edu.learning.progress.application;

import java.util.Optional;

public record ProgressSearchQuery(
        String learnerId,
        Optional<String> courseId,
        Optional<ProgressStatus> status,
        int pageIndex,
        int pageSize,
        ProgressSort sort) {
    public ProgressSearchQuery {
        if (learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("learnerId is required");
        }
        courseId = courseId == null ? Optional.empty() : courseId;
        status = status == null ? Optional.empty() : status;
        if (pageIndex < 0) {
            throw new IllegalArgumentException("pageIndex must be >= 0");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be 1..100");
        }
        if (sort == null) {
            sort = ProgressSort.UPDATED_DESC;
        }
    }
}
```

```java
// application/progress/ProgressSort.java
package vn.edu.learning.progress.application;

public enum ProgressSort {
    UPDATED_DESC,
    UPDATED_ASC,
    COURSE_TITLE_ASC
}
```

The query model permits only supported sort options. It does not accept column names or SQL expressions from the client. Projections can evolve with screen needs without forcing domain entities to carry every presentation field.

### 3.2. Input Port, Output Port, and Result

```java
// application/progress/PageResult.java
package vn.edu.learning.progress.application;

import java.util.List;
import java.util.OptionalLong;

public record PageResult<T>(
        List<T> items,
        int pageIndex,
        int pageSize,
        boolean hasNext,
        OptionalLong totalElements) {
    public PageResult {
        items = List.copyOf(items);
        totalElements = totalElements == null
                ? OptionalLong.empty() : totalElements;
        if (pageIndex < 0 || pageSize < 1 || items.size() > pageSize) {
            throw new IllegalArgumentException("Invalid page result");
        }
        if (totalElements.isPresent() && totalElements.getAsLong() < 0) {
            throw new IllegalArgumentException("Negative total");
        }
    }
}
```

```java
// application/progress/SearchProgress.java
package vn.edu.learning.progress.application;

public interface SearchProgress {
    PageResult<ProgressSummary> execute(ProgressSearchQuery query);
}
```

```java
// application/progress/ProgressReader.java
package vn.edu.learning.progress.application;

public interface ProgressReader {
    PageResult<ProgressSummary> search(ProgressSearchQuery query);
}
```

The input port is the entry point called by the controller; the output port is the data contract needed by the use case. The persistence adapter implements `ProgressReader` and returns projections, not ORM entities. `totalElements` is optional because an exact COUNT can be expensive; `hasNext` can be determined by fetching one extra row.

The interactor simply orchestrates the contract:

```java
// application/progress/DefaultSearchProgress.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public final class DefaultSearchProgress implements SearchProgress {
    private final ProgressReader reader;

    public DefaultSearchProgress(ProgressReader reader) {
        this.reader = Objects.requireNonNull(reader);
    }

    @Override
    public PageResult<ProgressSummary> execute(ProgressSearchQuery query) {
        Objects.requireNonNull(query);
        return reader.search(query);
    }
}
```

The composition root wires `DefaultSearchProgress` to an adapter implementing `ProgressReader`. The interactor does not create an `EntityManager`, Spring repository, or SQL connection.

## 4. Reading Projections Directly in the Persistence Adapter

For the progress list, SQL selects only the required columns and applies limits directly at the database:

```sql
SELECT
    p.progress_id,
    p.course_id,
    c.title AS course_title,
    p.status,
    p.updated_at
FROM study_progress p
JOIN course c ON c.course_id = p.course_id
WHERE p.learner_id = :learnerId
  AND (:courseId IS NULL OR p.course_id = :courseId)
  AND (:status IS NULL OR p.status = :status)
ORDER BY p.updated_at DESC, p.progress_id ASC
LIMIT :fetchLimit
OFFSET :offset;
```

This SQL is illustrative; how optional filters are expressed depends on the database and query planner. The adapter must bind values using prepared statements. For dynamic sorting, map the `ProgressSort` enum to fixed `ORDER BY` fragments in code. Never concatenate raw sort strings from requests into SQL.

In some databases, expressions like `(:courseId IS NULL OR ...)` hinder the query planner from using indexes effectively. The adapter can build predicates dynamically from validated filters, provided every value is still bound as a parameter. Offset is computed in the adapter using a sufficiently wide integer: `(long) pageIndex * pageSize`.

Allowlist example:

```java
private static String orderBy(ProgressSort sort) {
    return switch (sort) {
        case UPDATED_DESC ->
                "p.updated_at DESC, p.progress_id ASC";
        case UPDATED_ASC ->
                "p.updated_at ASC, p.progress_id ASC";
        case COURSE_TITLE_ASC ->
                "c.title ASC, p.progress_id ASC";
    };
}
```

These SQL fragments are constants controlled by the adapter. If using a parameterized query builder, bind `learnerId`/`courseId`/`status` as values; select identifiers/order expressions exclusively from an allowlist.

Do not use `SELECT *` when a screen needs only five fields. Nor should you load full entities and convert them to projections after fetching every relation; by then the bulk of the cost has already been paid.

### 4.1. Computing hasNext Without COUNT

With `pageSize = 20`, the adapter fetches up to 21 rows:

1. If 21 rows are returned, a next page exists; drop the 21st row before returning the result.
2. If at most 20 rows are returned, there is no next page under that query's snapshot.
3. Run COUNT only if the UI or business logic genuinely needs the total count.

If COUNT is required, apply the exact same learner/tenant scope and filters as the page query. When the count and page queries run under different snapshots, the total may change between the two reads; promise strict consistency only if the transaction/isolation level actually guarantees it.

Do not use `totalElements = 0` to mean "total not computed." Having no total and having a total of 0 are two distinct states.

### 4.2. Ordering Must Be Deterministic

Sorting solely by `updated_at` leaves the order ambiguous among records with identical timestamps. Add a unique key as a tie-breaker:

```sql
ORDER BY p.updated_at DESC, p.progress_id ASC
```

When sorting by course title, a tie-breaker is equally necessary:

```sql
ORDER BY c.title ASC, p.progress_id ASC
```

A total order makes page boundaries predictable. The adapter must never omit the tie-breaker when the client picks another sort option.

## 5. Batch Queries to Avoid N+1

Suppose a page has 20 progress rows and each row needs its latest assessment score. A typical N+1 pattern:

1. One query fetches the 20 progress rows.
2. For each progress row, a separate query fetches the latest assessment attempt.

That totals 21 queries for one page. As page size grows, round-trips grow linearly.

Instead, fetch the parent page first, then query related data for all IDs on that page in one batch:

```sql
SELECT progress_id, score, submitted_at
FROM (
    SELECT
        a.progress_id,
        a.score,
        a.submitted_at,
        ROW_NUMBER() OVER (
            PARTITION BY a.progress_id
            ORDER BY a.submitted_at DESC, a.attempt_id DESC
        ) AS row_number
    FROM assessment_attempt a
    WHERE a.progress_id IN (:progressIds)
) ranked
WHERE row_number = 1;
```

This query retrieves the latest attempt for each progress in the page's ID list. The ordering includes `attempt_id` as a tie-breaker when multiple attempts share the same `submitted_at`.

List parameter syntax like `:progressIds` is common in ORMs/query frameworks supporting collection binding. With plain JDBC, the adapter generates the exact number of placeholders for the current chunk and binds each ID; never concatenate ID values into SQL.

### 5.1. Merging Batch Results into the Projection

Java pseudocode:

```java
List<ProgressBaseRow> pageRows = progressDao.findPage(query);
List<String> ids = pageRows.stream()
        .map(ProgressBaseRow::progressId)
        .toList();

Map<String, BigDecimal> latestScores = ids.isEmpty()
        ? Map.of()
        : attemptDao.findLatestScores(ids);

List<ProgressSummary> summaries = pageRows.stream()
        .map(row -> new ProgressSummary(
                row.progressId(),
                row.courseId(),
                row.courseTitle(),
                row.status(),
                row.updatedAt(),
                Optional.ofNullable(latestScores.get(row.progressId()))))
        .toList();
```

The adapter preserves `pageRows` order when merging data. Map lookups must not alter page order. If the page is empty, skip the second batch query.

`ProgressBaseRow` and `attemptDao` in this example are internal types/DAOs of the persistence adapter. They do not cross the output port; the adapter maps them to `ProgressSummary` before returning to the application.

### 5.2. Batching Does Not Mean Unbounded Loading

- Fetch related data only for the IDs on the current page.
- If the ID list exceeds the database's bind parameter limit, split into chunks of a configurable size.
- Select only needed columns; do not fetch entire attempt histories when only the latest score is needed.
- For one-to-many relations, avoid joining directly and applying `LIMIT` over the multiplied row set; a single parent can occupy multiple slots and leave the page short of parents.
- If top N children per parent are needed, use window functions, lateral joins, or batch queries suited to the database.

Batch queries reduce round-trips, but do not automatically reduce data volume. Bound both child counts and fetched columns.

## 6. Why Paginate Before Loading One-to-Many Relations?

Suppose a learner has 10 progress records and each has 5 attempts. Joining `progress` directly with `attempt` produces 50 rows. Applying `LIMIT 20` on the joined result might return data for only the first few progress records; the page no longer represents 20 progress items.

Appropriate strategy:

1. Query the page of progress records with deterministic ordering.
2. Extract the IDs of the progress records on the page.
3. Batch-query related data by that ID list.
4. Group/merge results into the projection.

If filtering depends on a child table, use `EXISTS` or a subquery to filter parents before paginating; do not let join row multiplication break `LIMIT/OFFSET`. If using `DISTINCT`, verify the query plan and matching COUNT.

## 7. Offset vs. Keyset Pagination

| Criterion | Offset | Keyset/cursor |
| --- | --- | --- |
| Jumping to arbitrary page | Convenient | Usually not supported directly |
| Deep pages | Large OFFSET can be costly | Typically more efficient with proper indexes |
| Inserts/deletes ahead of read position | Can duplicate or skip rows | Less susceptible to offset drift |
| Total page count | Can use COUNT | Usually unnecessary |
| Best suited for | Admin tables, moderate datasets | Feeds, large histories, sequential load-more |

### 7.1. Offset Pagination

With `pageIndex = 4` and `pageSize = 20`, the offset is 80. The database skips 80 rows and returns 20 rows. This is easy to understand and fits arbitrary page jumping, though deep pages can be costly depending on indexes and query plans.

If new rows are inserted ahead of the offset between two requests, the next page can repeat a row; if rows are deleted, a row can be skipped. Deterministic ordering makes each individual query well-defined, yet does not establish a snapshot across multiple requests.

### 7.2. Keyset Pagination

With sort `updated_at DESC, progress_id ASC`, the current page ends at the pair:

```text
lastUpdatedAt = 2026-11-20T10:30:00Z
lastProgressId = progress-88
```

The next page fetches rows strictly after that pair:

```sql
SELECT progress_id, course_id, status, updated_at
FROM study_progress
WHERE learner_id = :learnerId
  AND (
       updated_at < :lastUpdatedAt
       OR (updated_at = :lastUpdatedAt
           AND progress_id > :lastProgressId)
  )
ORDER BY updated_at DESC, progress_id ASC
LIMIT :fetchLimit;
```

The predicate must match the sort order. Across multiple fields, comparisons follow lexicographical order and must handle NULL ordering/collation consistently. The cursor must include every sort key and tie-breaker; never reuse a timestamp/ID cursor for a different sort order.

Cursors sent to clients should be opaque tokens with integrity protection if clients could tamper with them. Bind the token to filter, sort, tenant/user scope, and schema version. Every request must still enforce authorization; a cursor is never proof of access rights.

Keyset pagination avoids skipping large numbers of rows, yet does not automatically create a snapshot. If a record's sort key changes between pages, it can still move across the cursor. Choose live or snapshot/cutoff semantics based on requirements.

## 8. HTTP Adapter and Presenter Keep Their Own Contract

Example request:

```http
GET /api/progress?courseId=clean-architecture&status=IN_PROGRESS&page=0&size=20&sort=updatedAt,desc
```

HTTP adapter:

- Parses `page`/`size` and validates protocol limits.
- Maps the sort name to an allowlisted enum.
- Extracts `learnerId`/`tenantId` from the authenticated principal rather than trusting client-supplied query parameters.
- Builds `ProgressSearchQuery` and invokes the input port.

The presenter returns an API DTO, never serializing JPA entities or Spring `Page`:

```json
{
  "items": [
    {
      "progressId": "p-100",
      "courseId": "clean-architecture",
      "courseTitle": "Clean Architecture",
      "status": "IN_PROGRESS",
      "updatedAt": "2026-11-20T10:30:00Z",
      "latestScore": 87.5
    }
  ],
  "page": 0,
  "size": 20,
  "hasNext": true
}
```

API DTOs can be versioned independently of application projections. Never expose framework metadata, lazy relations, or unnecessary internal fields.

## 9. Performance: Indexes, Measurement, and Limits

Projections and batch queries cut down data volume and round-trips; indexes and query plans determine whether the database locates data efficiently.

For a query filtering by learner and status and sorting by `updated_at`, a candidate index might be:

```sql
CREATE INDEX idx_progress_learner_status_updated
ON study_progress (learner_id, status, updated_at DESC, progress_id ASC);
```

This is merely an example, not a default index. If `status` is an optional filter, an index with `status` in the middle may not serve queries filtering only by `learner` and sorting by `updated_at` well on some database engines. Verify with `EXPLAIN`/`EXPLAIN ANALYZE` against realistic data and query frequencies. Indexes increase write cost and storage, so keep only those that prove useful.

Monitor:

- Query count and round-trips per request.
- Rows scanned/returned, DB duration, and mapping duration.
- Payload size and number of batched children.
- Count query frequency and latency on deep pages.
- Cache hit/miss ratios if caching exists in the read adapter.

Do not optimize by intuition. Compare before and after with production-like datasets, realistic filter distributions, and appropriate concurrency.

## 10. Testing to Preserve Both Performance and Boundaries

| Test type | What to verify |
| --- | --- |
| Application unit test | Query model enforces bounds; use case invokes output port with right filter, scope, and page |
| Projection mapping test | SQL columns map accurately to projection; null/optional handled properly |
| Batch adapter test | Child data is loaded by ID group, not once per parent |
| Pagination test | Page size is respected, `hasNext` is accurate, sort includes tie-breaker |
| Query-count test | Query count does not scale linearly with number of parents on the page |
| Authorization test | Learner/tenant scope comes from principal and is enforced in SQL |
| Integration test | Filters, joins, counts, and query plans behave properly on a real database |
| Cursor test | Cursors with mismatched filter/sort or scope are rejected |

Example testing the use case with a fake output port:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Optional;
import java.util.OptionalLong;
import org.junit.jupiter.api.Test;

@Test
void forwardsBoundedQueryToReader() {
    var reader = new RecordingProgressReader();
    var useCase = new DefaultSearchProgress(reader);
    var query = new ProgressSearchQuery(
            "learner-7",
            Optional.of("course-2"),
            Optional.of(ProgressStatus.IN_PROGRESS),
            0,
            20,
            ProgressSort.UPDATED_DESC);

    useCase.execute(query);

    assertEquals(query, reader.lastQuery());
}
```

Minimal fixture:

```java
final class RecordingProgressReader implements ProgressReader {
    private ProgressSearchQuery last;

    @Override
    public PageResult<ProgressSummary> search(ProgressSearchQuery query) {
        last = query;
        return new PageResult<>(
                List.of(), query.pageIndex(), query.pageSize(),
                false, OptionalLong.empty());
    }

    ProgressSearchQuery lastQuery() {
        return last;
    }
}
```

This test proves the application does not need Spring/JPA to orchestrate queries. Separate adapter integration tests must verify actual SQL and mappings.

Query-count test example: with page size 10 and page size 50, the number of queries reading parents/children should remain a constant by design (for example, two queries), rather than 11 and 51. If batching must chunk IDs, query count grows with the bounded number of chunks, not one query per parent.

## 11. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Loading full entities then filtering in Java | Over-fetching, high memory use | Project and filter in the database |
| Returning JPA entities to controllers | Leaks ORM, lazy loading, and persistence schema | Application projection + API DTO |
| One child query per parent | N+1 round-trips | Batch by page IDs |
| Joining one-to-many then applying LIMIT directly | Duplicate rows / missing parents on page | Page parents first, batch children after |
| Deep OFFSET for very large feeds | High skip cost | Use keyset where appropriate |
| Sorting without a tie-breaker | Unstable ordering | Add a unique key |
| Accepting raw sort/column from client | SQL injection and unintended queries | Enum allowlist |
| Running COUNT on every request | Unnecessary overhead | Use `hasNext` or optional total |
| Unbounded `IN` batches | Exceeds bind parameter limit, huge payload | Chunk and cap ID counts |
| Measuring only total request time | Hard to locate bottleneck | Measure DB, round-trips, mapping, and payload separately |

## 12. Implementation Workflow

1. Identify which fields and data scope the screen/use case needs.
2. Define projection, query model, and result model in the application layer.
3. Place input/output ports; keep frameworks and SQL in adapters.
4. Write projection queries with filters, sort allowlists, and database-side pagination.
5. Read the parent page first; batch-load child data for the page's IDs.
6. Pick offset or keyset based on navigation needs and data scale.
7. Guarantee total order, tie-breakers, and authorization scope.
8. Inspect indexes/query plans against realistic data.
9. Test mapping, query counts, pagination, authorization, and cursors.
10. Measure before and after to confirm improvement without changing business semantics.

## 13. Conclusion

Projections cut down columns and objects read; batch queries cut round-trips and prevent N+1; pagination bounds data loaded per request. To preserve Clean Architecture, the application defines query/result models and ports in business terms; the persistence adapter decides SQL, joins, batching, indexes, and offset/keyset; the HTTP adapter/presenter maps to an independent API contract.

Paginate parent sets before loading one-to-many relations, merge child data by page IDs, use deterministic sorting with tie-breakers, and enforce authorization on every query. Optimizations are meaningful only when query counts, data read, and latency are measured while preserving use case semantics.

**Self-assessment question:** If JPA is replaced by JDBC or another read store, does the use case still accept the same meaningful query and return the same projection/result while the adapter optimizes queries for its specific technology? If yes, performance improves while architectural boundaries stay clear.
