# Designing Pagination, Filtering, and Sorting Without Leaking Framework Types

## 1. Why is pagination also an architectural decision?

A progress management page may contain tens of thousands of learning records. The API must allow users to search by course, filter by status, sort by update date, and load only one slice of data at a time. If the controller passes Spring Data’s **Pageable**, **Sort**, or **Specification** straight into a use case, the application becomes coupled to a framework even though this is just a query.

When migrating from Spring Data to JDBC, another API, or a background job, framework types leaking across boundaries force many components to change at once. When the application defines **neutral query and result models**, the HTTP adapter translates query parameters into input; the persistence adapter translates that model into SQL/JPA/remote queries; and the UI receives meaningful results without knowing what database is used.

In Clean Architecture, pagination, filtering, and sorting are typically **application query concerns** implemented via output ports. They are not necessarily domain rules, yet they still need a clear contract because they affect which data is read, result ordering, performance, and user experience.

> **Goal:** Design a strongly typed query contract that controls filter/sort fields and page size; keep frameworks/databases in adapters; choose offset or cursor pagination according to needs; ensure stable ordering; and test behavior under concurrent data changes.

## 2. Distinguishing input, application query, and database query

A browser request might look like:

```http
GET /api/progress?courseId=clean-architecture&status=IN_PROGRESS&page=0&size=20&sort=updatedAt,desc
```

It passes through three representations:

| Layer | Representation | Responsibility |
| --- | --- | --- |
| HTTP adapter | Query string, headers, authenticated principal | Parse, validate syntax, and translate protocol |
| Application | **ProgressSearchQuery**, **PageRequest**, **SortOrder** | Define query semantics, limits, and access scope |
| Persistence adapter | SQL parameters, ORDER BY, LIMIT, OFFSET, or ORM API | Execute against a specific data source |

Do not let the application directly accept:

- **org.springframework.data.domain.Pageable**, **Page<T>**, **Sort**.
- **JpaSpecificationExecutor**, Hibernate **CriteriaQuery**, or JPA entities.
- **HttpServletRequest**, query parameter maps, or framework responses.
- Raw SQL strings, table/column names, or client-supplied `ORDER BY` expressions.

These are adapter details. The application needs to know **which page, what limit, which criteria to filter by, and which business field to sort on**.

### 2.1. A neutral query model is not a clone of the framework

Do not create a class named **FrameworkFreePageable** with every method of Spring’s **Pageable** just to change the package. Start from the use case:

- Learners need to view their own progress.
- They can filter by course, status, and time interval.
- They can sort by updated date or course title.
- Each read returns at most a bounded number of records.
- The result indicates whether a next page exists; total count can be optional because counting everything can be expensive.

The contract should contain only the capabilities needed for that query.

## 3. Defining query and result models in Java

Examples use Java 17 records. Place each top-level public type in its own file per Java conventions.

### 3.1. Typed filters instead of arbitrary maps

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
// application/progress/ProgressFilter.java
package vn.edu.learning.progress.application;

import java.time.Instant;
import java.util.Optional;

public record ProgressFilter(
        Optional<String> courseId,
        Optional<ProgressStatus> status,
        Optional<Instant> updatedFrom,
        Optional<Instant> updatedTo) {

    public ProgressFilter {
        courseId = courseId == null ? Optional.empty() : courseId;
        status = status == null ? Optional.empty() : status;
        updatedFrom = updatedFrom == null ? Optional.empty() : updatedFrom;
        updatedTo = updatedTo == null ? Optional.empty() : updatedTo;
        if (updatedFrom.isPresent() && updatedTo.isPresent()
                && updatedFrom.get().isAfter(updatedTo.get())) {
            throw new IllegalArgumentException("Invalid update interval");
        }
    }
}
```

`ProgressFilter` describes **filtering meaning**, not SQL. For example, it uses **Instant** to represent an absolute point in time; the HTTP adapter parses ISO-8601 format and rejects invalid values. If the business requires filtering by calendar date in the learner’s timezone, specify the timezone and day-boundary rules explicitly rather than treating local dates as UTC.

### 3.2. Sort keys are an allowlist

```java
// application/progress/ProgressSortField.java
package vn.edu.learning.progress.application;

public enum ProgressSortField {
    UPDATED_AT,
    COURSE_TITLE,
    STATUS
}
```

```java
// application/progress/SortDirection.java
package vn.edu.learning.progress.application;

public enum SortDirection {
    ASC,
    DESC
}
```

```java
// application/progress/SortOrder.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public record SortOrder(
        ProgressSortField field,
        SortDirection direction) {
    public SortOrder {
        Objects.requireNonNull(field);
        Objects.requireNonNull(direction);
    }
}
```

Clients must not send raw database column names. The adapter maps only allowlisted enums to fixed columns. This allowlist both keeps the API contract clear and prevents SQL injection in identifier positions.

### 3.3. Bounded offset page request

```java
// application/progress/PageRequest.java
package vn.edu.learning.progress.application;

public record PageRequest(int pageIndex, int pageSize) {
    public PageRequest {
        if (pageIndex < 0) {
            throw new IllegalArgumentException("pageIndex must be >= 0");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be 1..100");
        }
        // Prevent overflow when the adapter computes offset = pageIndex * pageSize.
        Math.multiplyExact((long) pageIndex, (long) pageSize);
    }

    public long offset() {
        return (long) pageIndex * pageSize;
    }
}
```

`pageIndex` in the application is **zero-based** by convention. If the public API uses 1-based `page`, the HTTP adapter converts `page=1` to `pageIndex=0`; never mix the two numbering schemes across layers.

The limit of 100 is an illustrative policy. The product must choose limits based on load, record width, and SLOs; never allow a client to request a million rows just because the data type permits it.

### 3.4. Search contract and page result

```java
// application/progress/ProgressSearchQuery.java
package vn.edu.learning.progress.application;

import java.util.List;
import java.util.Objects;

public record ProgressSearchQuery(
        String learnerId,
        ProgressFilter filter,
        List<SortOrder> sort,
        PageRequest page) {
    public ProgressSearchQuery {
        if (learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("learnerId is required");
        }
        Objects.requireNonNull(filter);
        Objects.requireNonNull(page);
        sort = sort == null || sort.isEmpty()
                ? List.of(new SortOrder(
                        ProgressSortField.UPDATED_AT, SortDirection.DESC))
                : List.copyOf(sort);
        if (sort.size() > 3) {
            throw new IllegalArgumentException("At most 3 sort fields");
        }
    }
}
```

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

`PageResult<T>` is an application result, not a Spring `Page<T>`. It returns **hasNext** and the total count if requested/computed. The UI should not assume a total count always exists or is always cheap to compute.

### 3.5. Input port and output port

```java
// application/progress/ProgressRow.java
package vn.edu.learning.progress.application;

import java.time.Instant;

public record ProgressRow(
        String progressId,
        String courseId,
        String courseTitle,
        ProgressStatus status,
        Instant updatedAt) {}
```

```java
// application/progress/SearchProgress.java
package vn.edu.learning.progress.application;

public interface SearchProgress {
    PageResult<ProgressRow> execute(ProgressSearchQuery query);
}
```

```java
// application/progress/ProgressReader.java
package vn.edu.learning.progress.application;

public interface ProgressReader {
    PageResult<ProgressRow> search(ProgressSearchQuery query);
}
```

`SearchProgress` is the input port for controllers or other adapters. `ProgressReader` is the output port used by the interactor to request data. Both interfaces are owned by the application; the persistence adapter implements `ProgressReader`. If a query needs streaming, async, or cursors, express those semantics directly in the contract rather than forcing everything into a fake `Pageable`.

## 4. Validation and access control at the proper boundary

The HTTP adapter checks syntax: `page` is an integer, `size` is within protocol limits, `sort` has valid formatting, and timestamps parse cleanly. The application continues by checking **use case limits**: maximum number of sort fields, supported filters, and permitted data scope.

**Do not accept `learnerId` from a query string to decide whose data can be viewed.** The caller’s ID must come from the authenticated principal. If an administrator is allowed to view someone else’s progress, the use case needs an explicit command/permission and matching authorization policy; never silently open a `learnerId` filter to every caller.

### 4.1. Use case enforces query constraints

```java
// application/progress/DefaultSearchProgress.java
package vn.edu.learning.progress.application;

import java.util.Objects;

final class DefaultSearchProgress implements SearchProgress {
    private final ProgressReader reader;

    DefaultSearchProgress(ProgressReader reader) {
        this.reader = Objects.requireNonNull(reader);
    }

    @Override
    public PageResult<ProgressRow> execute(ProgressSearchQuery query) {
        Objects.requireNonNull(query);
        if (query.sort().stream().map(SortOrder::field).distinct().count()
                != query.sort().size()) {
            throw new IllegalArgumentException("Duplicate sort field");
        }
        return reader.search(query);
    }
}
```

This is a minimal application slice. In a real system, return structured validation errors rather than throwing `IllegalArgumentException` across the API; the controller/presenter maps those errors into an appropriate response. Authorization must also be checked in the use case or at an explicitly invoked policy boundary, rather than relying on the client not sending another ID.

The concrete interactor can be package-private; a public factory lets the composition root instantiate the input port without depending on the implementation class:

```java
// application/progress/ProgressUseCases.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public final class ProgressUseCases {
    private ProgressUseCases() {}

    public static SearchProgress searchProgress(ProgressReader reader) {
        return new DefaultSearchProgress(Objects.requireNonNull(reader));
    }
}
```

The bootstrap wires this factory to the JDBC/remote adapter. The application never instantiates a `DataSource`, framework router, or container itself.

## 5. HTTP adapter: parse protocol into a neutral query

An HTTP controller translates query parameters into application models. External parameter names can preserve API compatibility even if application internals change.

```http
GET /api/progress?courseId=clean-architecture&status=IN_PROGRESS&page=0&size=20&sort=updatedAt,desc
```

Example mapping:

| HTTP parameter | Application field | Rule |
| --- | --- | --- |
| courseId | filter.courseId | Valid string, length limit |
| status | filter.status | Parse allowlisted enum |
| updatedFrom, updatedTo | Instant filter | ISO-8601; valid interval |
| page | pageIndex | Zero-based per API contract |
| size | pageSize | 1..100 per example policy |
| sort=updatedAt,desc | SortOrder(UPDATED_AT, DESC) | External name mapped via allowlist |

### 5.1. Mapping sort without relying on client SQL strings

```java
// adapters/http/ProgressQueryParser.java
package vn.edu.learning.progress.adapters.http;

import vn.edu.learning.progress.application.*;
import java.util.Locale;

final class ProgressQueryParser {
    private ProgressQueryParser() {}

    static SortOrder parseSort(String raw) {
        String[] parts = raw.split(",", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Invalid sort format");
        }
        ProgressSortField field = switch (parts[0]) {
            case "updatedAt" -> ProgressSortField.UPDATED_AT;
            case "courseTitle" -> ProgressSortField.COURSE_TITLE;
            case "status" -> ProgressSortField.STATUS;
            default -> throw new IllegalArgumentException("Unsupported sort");
        };
        SortDirection direction = switch (
                parts[1].toLowerCase(Locale.ROOT)) {
            case "asc" -> SortDirection.ASC;
            case "desc" -> SortDirection.DESC;
            default -> throw new IllegalArgumentException("Invalid direction");
        };
        return new SortOrder(field, direction);
    }
}
```

Do not concatenate raw input into `ORDER BY`. Column names/identifiers generally cannot be bound like value parameters; the adapter must choose from a **fixed mapping table**. Filter values such as course ID and timestamps are still bound via prepared statements.

### 5.2. HTTP controller does not return framework pagination types

The API response might be:

```json
{
  "items": [
    {
      "courseId": "clean-architecture",
      "courseTitle": "Clean Architecture",
      "status": "IN_PROGRESS",
      "updatedAt": "2026-11-20T10:30:00Z"
    }
  ],
  "page": 0,
  "size": 20,
  "hasNext": true,
  "totalElements": 84
}
```

If total is not computed, omit `totalElements` or return metadata clearly indicating no total is available; never return `0` just because it “was not computed”. The public response needs version/contract tests independent of `PageResult`.

## 6. Persistence adapter: translate query model into safe SQL

The adapter is where enums and filters become SQL. For example:

```java
private static String columnFor(ProgressSortField field) {
    return switch (field) {
        case UPDATED_AT -> "p.updated_at";
        case COURSE_TITLE -> "c.title";
        case STATUS -> "p.status";
    };
}

private static String directionFor(SortDirection direction) {
    return direction == SortDirection.ASC ? "ASC" : "DESC";
}
```

`columnFor` and `directionFor` return only code-controlled literals. Request values must never flow straight into SQL identifiers.

### 6.1. Offset pagination query

```sql
SELECT
    p.course_id,
    c.title AS course_title,
    p.status,
    p.updated_at
FROM study_progress p
JOIN courses c ON c.course_id = p.course_id
WHERE p.learner_id = ?
  AND (? IS NULL OR p.course_id = ?)
  AND (? IS NULL OR p.status = ?)
ORDER BY p.updated_at DESC, p.progress_id ASC
LIMIT ? OFFSET ?;
```

This SQL illustrates structure only; a real adapter should generate dynamic predicates when appropriate, bind proper types, handle nulls explicitly, and choose indexes suited to the workload. Adding `progress_id` as a tie-breaker keeps ordering stable when multiple rows share the same `updated_at`.

`ORDER BY p.updated_at DESC` alone is not deterministic enough: rows with identical timestamps can change order across requests, causing the UI to see duplicates or skipped items at page boundaries.

### 6.2. Do not build ORDER BY from raw input

Dangerous anti-pattern:

```java
// DO NOT do this: rawSort comes from the query string.
String sql = "SELECT ... ORDER BY " + rawSort;
```

Even when column names cannot be bound, **enum allowlist → literal** remains safe. Do not merely strip spaces or dots with regex: valid column names must be chosen from an adapter-defined list.

### 6.3. Computing total and fetching the next page

Two common approaches:

- Run an additional `COUNT(*)` with the **same predicate and same authorization scope** to return the total count.
- Fetch `pageSize + 1` rows; if an extra row exists, `hasNext = true`, and discard the extra row from the result.

The second approach avoids an exact count query but provides no total. If `COUNT` and `SELECT` run in two separate transactions/snapshots, data may change between reads; `total` and `items` will not necessarily describe the exact same instant. If the UI requires a consistent snapshot, appropriate isolation/snapshot semantics are needed and their cost must be evaluated.

## 7. Offset pagination vs. cursor/keyset pagination

There is no single pagination strategy best for every screen.

| Criterion | Offset/page-number | Cursor/keyset |
| --- | --- | --- |
| Navigating to an arbitrary page | Easy, can jump to pages 1/2/3 | Usually only forward/backward from an existing cursor |
| Deep page queries | Large OFFSET can be expensive | Usually more efficient with proper indexes |
| Insertions/deletions ahead of current position | Can cause duplicates or skips across pages | Less sensitive to offset drift, though still depends on sort key and snapshot |
| Total page count | Can use total/count | Usually does not need total |
| Suited for | Admin tables, moderate datasets, page jumping | Feeds, large histories, sequential reads |
| Complexity | Easy to understand and implement | Requires cursor schema, tie-breakers, validation, and token lifecycle |

### 7.1. Offset pagination

With `pageIndex = 3` and `pageSize = 20`, the offset is `60`. The database must skip 60 rows before returning 20 rows. On deep pages, cost can grow because the engine still has to locate/scan the skipped rows, depending on indexes and query plan.

Offset is convenient for UIs with page numbers and arbitrary page jumping. However, if a new row is inserted before the offset between two requests, the next page may duplicate a row; if a row is deleted, a row may be skipped.

### 7.2. Keyset pagination using the last sort values

Suppose we sort by `updated_at DESC, progress_id ASC`. After the current page ends at:

```text
lastUpdatedAt = 2026-11-20T10:30:00Z
lastProgressId = progress-88
```

The next page fetches only rows **after that key pair** in the defined order:

```sql
SELECT p.progress_id, p.course_id, p.updated_at
FROM study_progress p
WHERE p.learner_id = ?
  AND (
       p.updated_at < ?
       OR (p.updated_at = ? AND p.progress_id > ?)
  )
ORDER BY p.updated_at DESC, p.progress_id ASC
LIMIT ?;
```

The condition must match the sort order exactly. With multiple fields, each additional field adds a lexicographic comparison branch. When sorting involves `NULL`, collations, or computed expressions, `NULLS FIRST/LAST`, collations, and cursor expressions must be defined identically in both `ORDER BY` and the predicate.

Keyset avoids skipping large numbers of rows and reduces drift from inserts at the head of the list, yet **does not automatically create an immutable snapshot**. If a row’s sort key changes between pages, it can still move across the cursor. Consider snapshot/version/cutoff mechanisms or accept live-feed semantics.

### 7.3. Cursor is an API token, not a database type

Example cursor query model for `UPDATED_AT DESC, progressId ASC`:

```java
// application/progress/ProgressCursor.java
package vn.edu.learning.progress.application;

import java.time.Instant;
import java.util.Objects;

public record ProgressCursor(Instant updatedAt, String progressId) {
    public ProgressCursor {
        Objects.requireNonNull(updatedAt);
        if (progressId == null || progressId.isBlank()) {
            throw new IllegalArgumentException("progressId is required");
        }
    }
}
```

```java
// application/progress/CursorProgressQuery.java
package vn.edu.learning.progress.application;

import java.util.List;
import java.util.Optional;

public record CursorProgressQuery(
        String learnerId,
        ProgressFilter filter,
        List<SortOrder> sort,
        Optional<ProgressCursor> after,
        int limit) {
    public CursorProgressQuery {
        if (learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("learnerId is required");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
        sort = sort == null || sort.isEmpty()
                ? List.of(new SortOrder(
                        ProgressSortField.UPDATED_AT, SortDirection.DESC))
                : List.copyOf(sort);
        after = after == null ? Optional.empty() : after;
        if (!sort.equals(List.of(
                new SortOrder(ProgressSortField.UPDATED_AT, SortDirection.DESC)))) {
            throw new IllegalArgumentException(
                    "This cursor contract supports updatedAt DESC only");
        }
    }
}
```

This is a narrow contract for one specific cursor shape. If other sorts are supported, the cursor position must contain the corresponding sort keys and tie-breakers; do not reuse a timestamp/ID tuple for every sort. The HTTP adapter can use a dedicated `CursorTokenCodec` to verify signatures, check expiry/fingerprints, and convert tokens into `ProgressCursor`. The codec is an API adapter detail; the use case receives a typed position.

Cursor results also have their own type rather than reusing `PageResult` with `pageIndex`:

```java
// application/progress/CursorPageResult.java
package vn.edu.learning.progress.application;

import java.util.List;
import java.util.Optional;

public record CursorPageResult<T>(
        List<T> items,
        Optional<ProgressCursor> nextPosition) {
    public CursorPageResult {
        items = List.copyOf(items);
        nextPosition = nextPosition == null
                ? Optional.empty() : nextPosition;
    }
}
```

```java
// application/progress/SearchProgressByCursor.java
package vn.edu.learning.progress.application;

public interface SearchProgressByCursor {
    CursorPageResult<ProgressRow> execute(CursorProgressQuery query);
}
```

The corresponding output port can accept `CursorProgressQuery` and return `CursorPageResult`. The HTTP adapter encodes `nextPosition` into an opaque token in the response; the token never enters SQL as an arbitrary string.

Clients should receive an opaque token:

```json
{
  "items": [ ... ],
  "nextCursor": "eyJ...opaque-token..."
}
```

The token can encode the position containing timestamp and ID, along with a filter/sort fingerprint and cursor schema version. The HTTP adapter creates/decodes the token; the application receives a typed `ProgressCursor`, never a `Pageable` or SQL offset.

If clients can tamper with the token, use a signature/MAC or appropriate integrity check. Base64 is only encoding; it does **not** protect integrity or confidentiality. A signed token does not replace authorization either; every subsequent request must still verify that the caller has permission to view that dataset.

### 7.4. Cursors must be bound to filters and sorting

Do not use a cursor generated for `updatedAt DESC` on a new request that switched to `courseTitle ASC`. A cursor should be bound to:

- Normalized filters (e.g., course ID, status, time range).
- Sort order and tie-breaker.
- Token schema version.
- Optionally a snapshot/cutoff timestamp and expiry per contract.

If the fingerprint does not match, reject the cursor and require the client to load the first page. Never silently apply an old cursor to a new filter.

## 8. Stability and consistency when data changes

Pagination is a sequence of separate requests; without defined semantics, each page can reflect a different data state.

### 8.1. Always maintain a total order

A non-unique sort field must have a unique tie-breaker:

```sql
ORDER BY updated_at DESC, progress_id ASC
```

Without a tie-breaker, the database may return rows with the same timestamp in arbitrary order. Multi-field sorts must preserve precedence; adapters must not silently drop a sort field permitted by the contract.

### 8.2. Data changing between pages

For example, a user views offset page 0, and then a new record is inserted at the top. When requesting page 1 with offset 20, the last record from the previous page can shift into page 1, causing a duplicate. Conversely, a deletion can cause a row to be skipped.

Options:

- Accept live data and let the UI refresh the list when needed.
- Use cursor/keyset pagination to reduce the impact of inserts before the read position.
- Use snapshots/versions/cutoffs when viewing a consistent result set across multiple pages is required; weigh snapshot storage cost and expiration.

Do not claim cursors guarantee zero duplicates/skips if sort keys can be mutated or snapshot semantics are absent.

### 8.3. Distinguishing page consistency from total consistency

`hasNext` derived from `pageSize + 1` accurately reflects the moment of the query. `totalElements` computed at a different time may drift. The API should document which snapshot `total` applies to, or omit `total` if unnecessary. The UI should not treat a stale `total` as proof that the final page still holds data.

## 9. UI: keeping query state clear

The UI should not assemble SQL semantics. It manages **display state** and sends filters/sorts/pages according to the API contract.

### 9.1. Behaviors to keep consistent

- When changing filters or sort, reset to the first page or discard the old cursor.
- When changing page size, recompute the page per the contract; avoid keeping an invalid page index.
- Debounce text search if calling the API per keystroke; cancel stale requests or ignore late responses.
- Display loading, empty, error, and result states distinctly.
- Keep filter/sort/page in the URL if users need to bookmark or share state.
- For cursor feeds, provide “Load more” or token-based next/previous navigation; do not fake page numbers if the server does not support them.
- Ensure sort column headers expose accessible state, not just a visual icon change.

### 9.2. Example UI state model

```ts
type ProgressListState = {
  filters: {
    courseId?: string;
    status?: "NOT_STARTED" | "IN_PROGRESS" | "COMPLETED";
  };
  sort: {
    field: "updatedAt" | "courseTitle" | "status";
    direction: "asc" | "desc";
  }[];
  page: number;
  size: number;
  status: "idle" | "loading" | "ready" | "empty" | "error";
};

function changeStatus(
  state: ProgressListState,
  status: ProgressListState["filters"]["status"]
): ProgressListState {
  return {
    ...state,
    filters: { ...state.filters, status },
    page: 0,
    status: "idle"
  };
}
```

This is UI state, not the Java application query model. The API client serializes it into a query string; the backend parses and re-validates every limit. **Never trust browser-side validation** to protect data or the database.

### 9.3. Handling out-of-order responses

A user selects `IN_PROGRESS`, then quickly selects `COMPLETED`. The second request may finish before the first. The UI needs request sequencing/cancellation so an older response cannot overwrite the newer list. This is a UI adapter lifecycle concern, not a reason to pass framework state objects into a use case.

## 10. Contract testing and edge cases

### 10.1. Application tests

- Negative page index or out-of-range page size is rejected.
- Duplicate or unsupported sort fields are rejected per contract.
- Learner scope comes from the principal/use case, never from an arbitrary query param.
- Inverted time range filters are rejected.
- Result contains no more than `pageSize` items and `hasNext` is determined accurately.

### 10.2. Persistence adapter tests

- Combined filters produce the right predicates and bind the right types.
- Sort enums map strictly to allowlisted columns.
- Sorting always appends a unique tie-breaker.
- `NULL` ordering/collation matches the contract.
- Deep page queries have indexes/query plans suitable for the workload.
- Count and page items follow the documented consistency semantics.
- Keyset predicates match multi-field sorts, both `ASC`/`DESC` and tie-breakers.

### 10.3. HTTP contract tests

- Missing/malformed parameters return `400` per contract.
- Unknown sort values never reach SQL.
- Page size exceeding max is rejected or clamped per published rules.
- Zero-based vs. one-based `page` does not drift.
- JSON responses do not leak Spring `Page`, JPA entities, or database columns.
- Invalidly signed, expired, or mismatched filter/sort cursors are rejected.

### 10.4. UI tests

- Changing filter/sort resets page/cursor.
- Empty state is distinct from error and loading.
- Late stale responses do not overwrite newer state.
- Next/previous or load-more buttons disable at the right times.
- Sort indicators and column headers expose accessible states.

## 11. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Passing `Pageable` into use case | Application depends on Spring Data | Dedicated query model |
| Returning `Page<Entity>` from API | Leaks ORM model and framework metadata | Application result + API DTO |
| Using arbitrary filter maps | Unclear semantics, hard to validate | Typed filters/allowlists |
| Concatenating sort strings into SQL | SQL injection via identifiers | Enum → fixed column mapping |
| Sorting without a tie-breaker | Duplicates/skips at page boundaries | Append unique key at end |
| Assuming total is always cheap | Heavy count query on large datasets | `hasNext`, optional total |
| Base64-only cursors | Clients can tamper with position/filters | Token integrity and validation |
| Reusing old cursor after filter change | Queries wrong data slice | Bind cursor to filter/sort |
| Using offset for huge feeds | Slow deep pages, shifting data | Keyset/cursor when appropriate |
| Thinking cursors create a snapshot | Changing sort keys still moves rows | Snapshot/cutoff or clear live semantics |
| Validating only in UI | Direct requests can bypass limits | Re-validate in HTTP and application |
| Client passes `learnerId` to select data | Cross-user access risk | Scope from principal/policy |

## 12. Design workflow from use case to UI

1. **Identify user needs:** do they need page jumping, total counts, infinite scroll, or just next/previous?
2. **Lock down meaningful filters and sorts:** expose only product-supported criteria in the contract.
3. **Design application models:** typed filters, sort allowlists, neutral page/cursor requests and results.
4. **Set limits:** max page size, max sort fields, filter lengths, date ranges, and access permissions.
5. **Choose strategy:** offset for page navigation; keyset/cursor for large datasets/sequential reads with matching indexes.
6. **Define stability:** total order, tie-breakers, null ordering, cross-request consistency.
7. **Implement adapters:** map models to SQL/ORM/remote queries, bind values, and allowlist identifiers.
8. **Design API responses:** page metadata or opaque cursors, never framework types.
9. **Design UI state:** reset page on filter changes, loading/error/empty states, and stale response handling.
10. **Test by boundary:** application, persistence, HTTP contract, and UI; benchmark with realistic data.

## 13. Conclusion

Pagination, filtering, and sorting form a query contract between users, the application, and data sources. To preserve Clean Architecture, represent them with **strongly typed query/result models with clear semantics**, never using `Pageable`, `Sort`, JPA `Specification`, or HTTP request objects as use case types. The HTTP adapter parses parameters; the application enforces limits and scope; the persistence adapter maps filters/sorts into safe queries; and the UI consumes the response contract.

Offset pagination fits scenarios needing page numbers and jumping; cursor/keyset pagination generally fits large feeds and sequential queries. Both require deterministic ordering, unique tie-breakers, and consistent semantics when data changes. Cursors must be integrity-checked and bound to filters/sorts; they neither replace authorization nor automatically create snapshots.

**Self-assessment question:** “If we replace Spring Data with JDBC or another data source, does the use case still receive the same meaningful query and return the same result contract, while the adapter handles syntax, indexes, and source-specific optimizations?” If yes, your pagination/filtering/sorting boundary is in the right place.
