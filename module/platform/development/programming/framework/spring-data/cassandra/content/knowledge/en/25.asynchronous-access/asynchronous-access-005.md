# Fetching Subsequent Result Pages Asynchronously

When querying a large table in **Apache Cassandra**, the client rarely receives the entire result in a single response. The server and the **Apache Cassandra Java Driver** provide a **paging** mechanism to retrieve chunks of results sequentially. On the **asynchronous** access path, fetching the next page is expressed as a non-blocking call rather than a synchronous loop that automatically pulls more data.

In Java Driver 4.x, the core APIs are:

- `CqlSession.executeAsync(statement)` returning `CompletionStage<AsyncResultSet>`.
- `AsyncResultSet.currentPage()` allowing iteration over rows **already present in the current page**.
- `AsyncResultSet.hasMorePages()` indicating whether another page is available to fetch.
- `AsyncResultSet.fetchNextPage()` returning a `CompletionStage<AsyncResultSet>` for **the next page**, without blocking on the network.

This is foundational for building “Load more” APIs, controlled bulk reads, or integrating with Reactor `Flux`. However, a program calling `executeAsync` **does not automatically become** an efficient non-blocking system if it subsequently calls `join()`, `get()`, or buffers millions of rows in memory. How `CompletionStage`s are chained, how in-flight pages are bounded, how cursors are handled, and how backpressure is applied are essential.

This lesson belongs to the **Asynchronous Access** chapter of the **SPRING_DATA_CASSANDRA** module, connected to entity mapping, repositories, `CassandraTemplate`, CQL queries, partition keys, consistency, paging, and performance in distributed data environments. The content focuses directly on **“Fetching Subsequent Result Pages Asynchronously”**, from single-page reads to HTTP cursors, Reactive Streams, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **asynchronous results** from **automatically loading all pages**.
2. Use `executeAsync`, `currentPage`, `hasMorePages`, and `fetchNextPage` in the proper sequence.
3. Explain why `fetchNextPage()` returns a **new page result** and must be handled asynchronously.
4. Write a DAO that returns exactly **one page** without accidentally draining the entire query.
5. Write a multi-page chaining function using `CompletionStage.thenCompose` with memory and row limits.
6. Adapt a page chain into Reactor `Flux` in a non-blocking way without unbounded prefetching.
7. Distinguish **paging within a single request** from **paging state for a subsequent HTTP request**.
8. Build cursors carrying complete query identity, partition key, filter conditions, and version metadata, with verification.
9. Understand differences between **page size**, `LIMIT`, `Slice`, and actual row counts within a page.
10. Handle empty pages, tombstones, timeouts, cancellation, retries, and data mutations between pages.
11. Verify behavior with integration tests against real Cassandra, not just mocked `CompletionStage`s.
12. Know when to choose Java Driver async, reactive repositories, or synchronous read paths.

## 2. Scenario: Reading a Student's Course Enrollments

A learning platform needs an API:

```http
GET /tenants/{tenantId}/students/{studentId}/enrollments?from=2026-11-01T00:00:00Z&until=2026-12-01T00:00:00Z&pageSize=20
```

The screen wants to show recent course enrollments for **one student belonging to one tenant**, ordered newest first. The API can return the first 20 records along with a token for fetching more.

Assume keyspace `learning` already exists:

```sql
CREATE TABLE IF NOT EXISTS learning.enrollments_by_student (
    tenant_id uuid,
    student_id uuid,
    enrolled_at timestamp,
    enrollment_id uuid,
    course_id uuid,
    enrollment_status text,
    PRIMARY KEY ((tenant_id, student_id), enrolled_at, enrollment_id)
) WITH CLUSTERING ORDER BY (enrolled_at DESC, enrollment_id ASC);
```

| Column | Role | Impact on Paging |
| --- | --- | --- |
| `tenant_id` | First partition key component | Scopes query/cursor to tenant |
| `student_id` | Second partition key component | Prevents reusing Student A's token for B |
| `enrolled_at` | First clustering column | Orders newest → oldest |
| `enrollment_id` | Second clustering column | Disambiguates rows sharing a timestamp |
| `course_id` | Regular column | Returned payload |
| `enrollment_status` | Regular column | Cannot filter across the cluster without a matching access path |

Core query:

```sql
SELECT course_id, enrolled_at, enrollment_id, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at >= ?
  AND enrolled_at < ?;
```

This CQL supplies the **full partition key** and a range bound on the first clustering column. That is a prerequisite for Cassandra to read along a designed access path.

**Async paging cannot compensate for a broken table design.** Changing the query to `WHERE enrollment_status = 'ACTIVE'` when the table lacks a matching access path will still be rejected or expensive even with `executeAsync`; it does not make a key-less query efficient.

## 3. Synchronous vs. Asynchronous: Where Do They Differ?

### 3.1. Synchronous ResultSet

A synchronous call:

```java
ResultSet result = session.execute(statement);

for (Row row : result) {
    process(row);
}
```

This can block the thread while waiting on the request. Furthermore, in the synchronous Java Driver, iterating a `ResultSet` can **automatically fetch additional pages** as the iterator requests more rows. If a developer builds a `List` via a loop, the code can load a massive dataset without realizing it.

### 3.2. AsyncResultSet

An asynchronous call:

```java
CompletionStage<AsyncResultSet> stage =
    session.executeAsync(statement);
```

`stage` represents the result that arrives after the driver/server finishes the single execution needed to supply the first page. The calling thread does not block waiting on the network.

Once the stage completes:

```java
stage.thenAccept(page -> {
    for (Row row : page.currentPage()) {
        process(row);
    }
});
```

This snippet iterates **only the current page**. Using `currentPage()` **does not automatically send requests for remaining pages**.

To read the next page, you must call explicitly:

```java
CompletionStage<AsyncResultSet> next =
    page.fetchNextPage();
```

And consume the **new AsyncResultSet** returned by that stage.

### 3.3. Comparison Table

| Need | Synchronous ResultSet | Asynchronous AsyncResultSet |
| --- | --- | --- |
| Send initial request | `execute` | `executeAsync` |
| Return type | `ResultSet` | `CompletionStage<AsyncResultSet>` |
| Access current rows | `one()`, iterator, and sync APIs | `currentPage()` |
| Fetch next page | Iterator can auto-fetch and block | **Explicit `fetchNextPage()` call** |
| Check for more pages | Sync paging info per API | `hasMorePages()` |
| Data of the new page | Folded into sync result | **New `AsyncResultSet`** |
| Thread waiting on network | Can block | Can avoid blocking if `get/join` are avoided |
| Backpressure | Managed by application | Managed by application or Reactive Streams integration |
| HTTP cursor API | Must serialize paging state | Also must serialize paging state |

**Asynchronous execution does not automatically guarantee higher throughput**. Efficiency depends on query modeling, concurrency, network, page size, row-processing CPU, heap, and pressure on Cassandra.

## 4. Lifecycle of an Asynchronous Page Sequence

```mermaid
sequenceDiagram
    participant App as Java application
    participant Driver as Cassandra Java Driver
    participant Server as Cassandra cluster

    App->>Driver: executeAsync(boundStatement)
    Driver->>Server: Execute CQL + bound values + page size
    Server-->>Driver: Rows(page 1) + continuation
    Driver-->>App: CompletionStage completes with AsyncResultSet #1
    App->>App: Iterate #1's currentPage()
    App->>App: Check hasMorePages()
    App->>Driver: Call fetchNextPage() on #1
    Driver->>Server: Fetch next page for same query
    Server-->>Driver: Rows(page 2) + continuation
    Driver-->>App: CompletionStage completes with AsyncResultSet #2
    App->>App: Iterate #2's currentPage()
    App->>App: Continue or stop when pages end
```

Three rules:

1. **A single `executeAsync` does not mean the entire query is materialized.** It provides an `AsyncResultSet` to read the current page.
2. **`currentPage()` represents only the current page**, not rows from all pages.
3. **`fetchNextPage()` is a separate async operation** that must be chained from the previous result; never read page three by re-reading the page-one object.

### 4.1. State Model

```text
START
  |
  v
executeAsync(statement)
  |
  v
AsyncResultSet page
  |
  +--> consume page.currentPage()
  |
  +--> page.hasMorePages() == false --> DONE
  |
  +--> page.hasMorePages() == true
            |
            v
       page.fetchNextPage()
            |
            v
       AsyncResultSet nextPage
            |
            +--> consume nextPage.currentPage()
            +--> ... repeat with nextPage ...
```

If you skip calling `fetchNextPage` when more data exists, you retrieve only the first page. If you call it concurrently multiple times on the same object without a clear contract, code can trigger duplicate requests, scramble ordering, and waste resources. **The default approach should be sequential fetching per query chain**.

## 5. Page Size Is Neither LIMIT Nor Page Number

Cassandra supports two distinct boundary mechanisms:

- **`LIMIT N`:** caps the maximum rows returned by the **entire query**.
- **Page size:** target number of rows per single fetch, configurable on the statement.
- **Paging state:** continuation state to resume a query from the unread position.
- **HTTP page token:** application-issued value enabling a client to request the next chunk; may wrap/embed paging state.

| CQL and Config | Meaning |
| --- | --- |
| `SELECT ...` with `setPageSize(20)` | Driver may sequentially fetch multiple pages of ~20 rows for the full query |
| `SELECT ... LIMIT 20` with `setPageSize(20)` | Query returns at most 20 rows total, typically in one page |
| `SELECT ... LIMIT 100` with `setPageSize(20)` | Query returns at most 100 rows total, potentially split across multiple pages |
| `setPageSize(100)` then taking only 20 rows in Java | Not equivalent to pageSize 20; easily causes broken cursor handling |
| Client asking for “page 57” | No cheap general-purpose offset pagination exists |

Page size is a **fetch target**, not a strict guarantee of always receiving N rows. The server may return fewer rows due to response size limits, data conditions, or near the end of the query.

### 5.1. Do Not Infer hasMorePages from Row Count

Wrong:

```java
boolean hasNext = items.size() == pageSize;
```

Correct per API:

```java
boolean hasNext = page.hasMorePages();
```

A page with exactly 20 rows can still be the last page. A page with fewer rows than page size can still have a continuation under certain read conditions. **Trust the flag returned by the driver, never guess from list length.**

### 5.2. An Empty Page Does Not Necessarily Mean End of Data

When Cassandra scans past tombstones, expired TTLs, or complex storage states, a current page may contain few or zero live rows while the query still has remaining data further along.

The paging controller **must not** conclude “empty currentPage = end”. Stop only when:

- `hasMorePages()` returns `false` for in-request traversal; or
- the cursor/continuation is confirmed exhausted per the paginated API.

If an endpoint needs to return exactly 20 **live items** rather than one Cassandra fetch, build a **bounded** supplementary-fetch policy rather than an infinite loop over empty pages.

## 6. Non-Blocking DAO: Fetching Exactly One Cassandra Page

This is the core example. The service accepts tenant/student, time range, and page size, then returns **the current page plus paging state for the next read**.

### 6.1. DTOs

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record EnrollmentItem(
        UUID courseId,
        Instant enrolledAt,
        UUID enrollmentId,
        String status) {
}

public record EnrollmentPage(
        List<EnrollmentItem> items,
        String nextDriverPagingState) {
}
```

In a Java project, place each `public record` in its own source file or adjust visibility accordingly.

`nextDriverPagingState` is **raw driver paging state** for internal code. Do not directly treat it as a safe HTTP token for multi-tenant applications.

### 6.2. Preparing Once and Reading Asynchronously

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PagingState;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public class AsyncEnrollmentDao {

    private final CqlSession session;
    private final CompletionStage<PreparedStatement> prepared;

    public AsyncEnrollmentDao(CqlSession session) {
        this.session = Objects.requireNonNull(session);

        this.prepared = session.prepareAsync("""
            SELECT course_id, enrolled_at,
                   enrollment_id, enrollment_status
            FROM learning.enrollments_by_student
            WHERE tenant_id = ?
              AND student_id = ?
              AND enrolled_at >= ?
              AND enrolled_at < ?
            """);
    }

    public CompletionStage<EnrollmentPage> fetchOnePage(
            UUID tenantId,
            UUID studentId,
            Instant fromInclusive,
            Instant untilExclusive,
            int pageSize,
            String incomingDriverPagingState) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(studentId, "studentId");
        Objects.requireNonNull(fromInclusive, "fromInclusive");
        Objects.requireNonNull(untilExclusive, "untilExclusive");

        if (!fromInclusive.isBefore(untilExclusive)) {
            throw new IllegalArgumentException("Invalid time window");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid page size");
        }

        return prepared.thenCompose(ps -> {
            BoundStatement bound = ps
                .bind(tenantId, studentId,
                      fromInclusive, untilExclusive)
                .setPageSize(pageSize);

            if (incomingDriverPagingState != null) {
                PagingState state =
                    PagingState.fromString(incomingDriverPagingState);
                bound = bound.setPagingState(state);
            }

            return session.executeAsync(bound);
        }).thenApply(this::mapOnePage);
    }

    private EnrollmentPage mapOnePage(AsyncResultSet page) {
        List<EnrollmentItem> items = new ArrayList<>();

        for (Row row : page.currentPage()) {
            items.add(new EnrollmentItem(
                row.getUuid("course_id"),
                row.getInstant("enrolled_at"),
                row.getUuid("enrollment_id"),
                row.getString("enrollment_status")
            ));
        }

        PagingState next = page.hasMorePages()
            ? page.getExecutionInfo().getPagingState()
            : null;

        if (page.hasMorePages() && next == null) {
            throw new IllegalStateException(
                "Driver reported more pages without paging state");
        }

        return new EnrollmentPage(
            List.copyOf(items),
            next == null ? null : next.toString()
        );
    }
}
```

Line-by-line breakdown:

1. `session.prepareAsync(...)` returns a **reusable** stage, avoiding CQL preparation per request.
2. `prepared.thenCompose(...)` starts execution only once preparation succeeds, **without calling `get()` or `join()`**.
3. `BoundStatement`s are built **per request**, preserving bind-value types and positions.
4. `setPageSize(pageSize)` returns the updated statement; in Java Driver 4.x you must capture the returned object rather than discarding it.
5. `PagingState.fromString(...)` only restores the driver token; HTTP cursor verification must already happen at the API layer.
6. `session.executeAsync(bound)` executes an asynchronous read for a single `AsyncResultSet` page.
7. `currentPage()` iterates strictly over rows of the current page. **There is no `fetchNextPage()` in this method**.
8. `hasMorePages()` determines continuation; `getExecutionInfo().getPagingState()` supplies state for the next query when supported/returned by the driver.
9. `thenApply(...)` maps one page to a DTO without holding the entire query's dataset in heap.

**Version note:** Class/API names here follow standard Java Driver 4.x. Compile and integration-test against your actual Spring Boot, Spring Data Cassandra, and Java Driver BOM. In applications spanning multiple Driver versions, do not assume every paging state string remains compatible long-term.

### 6.3. Why Avoid Prefetching Inside mapOnePage?

The method's goal is **returning one page per HTTP request**. Calling `fetchNextPage()` inside `mapOnePage` would inadvertently:

- Increase Cassandra calls even if the user never clicks “Load more”.
- Perform redundant read work on large partitions.
- Force handling page-2 errors before returning page 1.
- Complicate continuation semantics if the request cancels mid-flight.

If a product requirement demands exactly 20 live items even when Cassandra pages contain fewer live rows, build a separate orchestration layer **bounded by max pages/rows**, rather than silently changing DAO behavior.

### 6.4. Never Concatenate Parameters into CQL Strings

Do not write:

```java
// Never concatenate values into CQL.
String cql = "SELECT * FROM learning.enrollments_by_student "
           + "WHERE student_id = " + studentId;
```

Aside from injection/type risks, that query also omits the full partition key of the example table. Using prepared statements guarantees safe binding while keeping a **stable query identity** for continuation.

## 7. Continuing Within the Same Request via fetchNextPage

Not every system maps one HTTP request to one Cassandra page. Batch jobs or internal services may need to process multiple pages continuously without blocking threads.

Simple example:

```java
CompletionStage<AsyncResultSet> first =
    session.executeAsync(statement);

CompletionStage<AsyncResultSet> second = first.thenCompose(page -> {
    for (Row row : page.currentPage()) {
        process(row);
    }

    if (!page.hasMorePages()) {
        return java.util.concurrent.CompletableFuture
            .completedFuture(page);
    }

    return page.fetchNextPage();
});
```

This code **processes the first page**, then fetches the second page if more exist. It **does not process rows of the second page**, unless you attach another stage onto `second`. This is a common spot for confusing “fetched the page” with “processed the data in the page”.

To read everything, recurse on the `AsyncResultSet` returned by `fetchNextPage()`.

### 7.1. Use thenCompose, Never Blocking Waits

```java
// Right direction:
return page.fetchNextPage()
           .thenCompose(next -> processNext(next));

// Anti-pattern:
AsyncResultSet next =
    page.fetchNextPage().toCompletableFuture().join();
```

`thenCompose` **flattens** stages, fitting callbacks that return another async request. Using `thenApply(page -> page.fetchNextPage())` produces nested stages and complicates orchestration code.

Calling `join()` can block the thread. If the callback runs on a driver I/O/completion thread, doing so can cause severe bottlenecks.

## 8. Bounded Multi-Page Collection

Sometimes a job/service layer needs a bounded list—for example, exporting at most 1,000 enrollments for a user. You can chain `fetchNextPage()` calls while **capping total rows**.

The snippet below is a helper inside a class defining `toItem(Row)`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public CompletionStage<List<EnrollmentItem>> collectBounded(
        CompletionStage<AsyncResultSet> first,
        int maxRows) {

    if (maxRows < 1) {
        throw new IllegalArgumentException("maxRows must be positive");
    }

    ArrayList<EnrollmentItem> buffer = new ArrayList<>();

    return first.thenCompose(page ->
        appendPages(page, buffer, maxRows));
}

private CompletionStage<List<EnrollmentItem>> appendPages(
        AsyncResultSet page,
        ArrayList<EnrollmentItem> buffer,
        int maxRows) {

    for (Row row : page.currentPage()) {
        if (buffer.size() >= maxRows) {
            return CompletableFuture.failedFuture(
                new IllegalStateException(
                    "Result exceeds configured row limit"));
        }

        buffer.add(toItem(row));
    }

    if (!page.hasMorePages()) {
        return CompletableFuture.completedFuture(
            List.copyOf(buffer));
    }

    return page.fetchNextPage().thenCompose(next ->
        appendPages(next, buffer, maxRows));
}
```

Here `maxRows` is a **protective ceiling**, not a mid-page resumption cursor. If the dataset actually exceeds the cap, the method **fails** rather than silently truncating at row 1,000 and emitting the next page's paging state (which would drop unconsumed rows in the current page).

Notes:

- `buffer` is **local to a single invocation**; never share it across requests.
- Only one next-page fetch chain is created at each step.
- Do not use `collectBounded` for unbounded exports.
- For very large row counts, **process page-by-page and flush to a backpressure-aware sink** instead of buffering in an `ArrayList`.
- Recursive `CompletionStage` chaining works for bounded examples; for very many pages, consider a state machine or stream processor to avoid deep completion chains and improve lifecycle management.
- If a single huge page already exceeds `maxRows`, the method detects it and fails; set an appropriate page size upfront to bound cost.

### 8.1. Mapping a Row

```java
private EnrollmentItem toItem(Row row) {
    return new EnrollmentItem(
        row.getUuid("course_id"),
        row.getInstant("enrolled_at"),
        row.getUuid("enrollment_id"),
        row.getString("enrollment_status"));
}
```

Mappers should be simple and non-blocking. Never make HTTP calls, read files, sleep threads, or query another database inside a callback running on the driver event loop.

### 8.2. How to Process Each Page Without Retaining All Rows?

You can define a `PageConsumer` interface accepting each page and returning `CompletionStage<Void>`, awaiting async sink completion before fetching the next page.

Concept:

```text
fetch page 1
  -> await async sink(page 1)
  -> fetch page 2
  -> await async sink(page 2)
  -> ...
```

**“Await” here means chaining `CompletionStage`s, not blocking threads.** If the sink is slower than Cassandra, this sequential flow prevents pushing excessive results into memory too quickly.

## 9. HTTP Cursor: Reading One Page per Request

For APIs with a “Load more” button, you do not need `fetchNextPage()` inside the same request. Return page one's data plus **paging state** for the subsequent request.

### 9.1. First Request

```http
GET /tenants/T1/students/S1/enrollments?from=2026-11-01T00:00:00Z&until=2026-12-01T00:00:00Z&pageSize=20
```

Illustrative response:

```json
{
  "items": [
    {
      "courseId": "11111111-1111-1111-1111-111111111111",
      "enrolledAt": "2026-11-25T09:00:00Z",
      "enrollmentId": "22222222-2222-2222-2222-222222222222",
      "status": "ACTIVE"
    }
  ],
  "nextPageToken": "opaque-signed-application-cursor"
}
```

The token above is an **illustrative placeholder**, not a valid `PagingState` that can be passed directly into the Java Driver.

### 9.2. Subsequent Request

```http
GET /tenants/T1/students/S1/enrollments?from=2026-11-01T00:00:00Z&until=2026-12-01T00:00:00Z&pageSize=20&cursor=opaque-signed-application-cursor
```

The service performs:

1. Authenticate the caller and authorize access to `tenantId`/`studentId`.
2. Verify the signature/encryption and expiration of the application cursor.
3. Confirm the cursor belongs to the **same query identity** as the request.
4. Extract raw `driverPagingState` from the verified payload.
5. Bind the **exact same CQL statement and parameters**.
6. Attach `setPagingState(...)` onto the new statement.
7. Call `executeAsync` to fetch **the next single page**.
8. Return items and a new cursor if more remain.

This is a **brand-new** `executeAsync` call for a new HTTP request, unlike repeatedly calling `fetchNextPage()` on the same `AsyncResultSet` object within one request.

### 9.3. When to Use Which Approach?

| Criterion | `fetchNextPage()` within One Request | `setPagingState(...)` across Multiple HTTP Requests |
| --- | --- | --- |
| Lifecycle | A single async flow stays alive in the service | Each request has a fresh statement/async execution |
| State | Current `AsyncResultSet` | Opaque paging state stored/returned by the API |
| Experience | Batch jobs, streaming, internal pipelines | “Load more” buttons, infinite scroll |
| Lifetime | Usually bounded to one task | Can span multiple requests over seconds/minutes |
| Token security responsibility | No need to expose state externally | **Mandatory** HTTP cursor protection |
| Query conditions | Naturally the same query | Must verify identical CQL, bind values, filters, tenant |
| Mid-flight cancellation | Stop processing / stop fetching more | Follow-up request may never arrive |
| Resume across deployments | Cannot rely on old object | Needs query versioning/TTL/token policy |

Never mix the two mechanisms by issuing paging state **after partially fetching/consuming the next page** without accurately tracking already-consumed rows.

## 10. Paging State Must Be Bound to CQL and Parameters

A paging state is not a “page number” or a generic UUID usable across arbitrary queries. It represents a continuation scoped to the **same statement and bound values**.

Example:

```text
Page 1:
  CQL:
    SELECT ... FROM enrollments_by_student
    WHERE tenant_id=? AND student_id=?
      AND enrolled_at>=? AND enrolled_at<?
  bindings:
    tenant = T1
    student = S1
    from = 2026-11-01T00:00:00Z
    until = 2026-12-01T00:00:00Z

Valid Page 2:
  same CQL + same T1/S1/from/until + paging state P1

Invalid Page 2:
  same CQL but student = S2 + paging state P1
```

### 10.1. Changes That Must Reset the Cursor

- Changing tenant or student.
- Changing `from`/`until`.
- Changing `WHERE` or filter conditions.
- Changing `SELECT`/projection.
- Changing table, keyspace, or queried schema.
- Changing clustering sort direction/route.
- Changing query implementation across deployments if continuation semantics shift.
- Changing page size when the API contract requires keeping it fixed.
- Reusing one repository method's token on a different method.

The Java Driver may validate whether paging state matches a statement; however, **driver validation does not replace API-layer authorization and query contracts**.

### 10.2. Versioned Cursor Wrapper

Conceptual payload:

```json
{
  "v": 1,
  "queryId": "enrollments-by-student-v1",
  "tenantId": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  "studentId": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  "from": "2026-11-01T00:00:00Z",
  "until": "2026-12-01T00:00:00Z",
  "pageSize": 20,
  "expiresAt": "2026-11-25T10:00:00Z",
  "driverPagingState": "<opaque-driver-state>"
}
```

**Never send raw JSON and trust clients not to tamper with it.** Use HMAC/signatures or AEAD for integrity verification, and encrypt if internal metadata should remain hidden. An alternative is a server-side cursor store with random token IDs, TTLs, and access control.

Signatures protect **integrity**, not confidentiality by themselves. Cap token size, guard against parser abuse, support key rotation, and never log raw state.

### 10.3. What About Corrupted or Expired Tokens?

An API should return an explicit error, such as HTTP 400/409 per contract, rather than:

- Silently returning page one again.
- Returning 500 with a driver stack trace.
- Attempting a different query when the token mismatches.
- Skipping tenant checks just because paging state is signed.
- Trying to “fix” or reverse-engineer offsets from token bytes.

If an older query version is retired, let clients **restart from page one** via a cursor-less request rather than trying to translate state arbitrarily.

## 11. Reactor Flux: Turning Pages into a Non-Blocking Stream

Spring Data Cassandra includes **Reactive Cassandra** built on Reactive Streams/Reactor. With an async Java Driver DAO, you can also adapt pages into a `Flux` and let downstream consume rows.

### 11.1. Minimal Adapter with Lazy Subscription

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class AsyncPageFluxAdapter {

    private final CqlSession session;

    public AsyncPageFluxAdapter(CqlSession session) {
        this.session = session;
    }

    public Flux<Row> stream(BoundStatement statement) {
        return Flux.defer(() ->
            Mono.fromCompletionStage(session.executeAsync(statement))
                .flatMapMany(this::rows));
    }

    private Flux<Row> rows(AsyncResultSet page) {
        return Flux.fromIterable(page.currentPage())
            .concatWith(Flux.defer(() ->
                page.hasMorePages()
                    ? Mono.fromCompletionStage(page.fetchNextPage())
                        .flatMapMany(this::rows)
                    : Flux.empty()));
    }
}
```

Explanation:

1. `Flux.defer(...)` triggers `executeAsync` **only upon subscription**, rather than querying Cassandra when constructing the publisher.
2. `Mono.fromCompletionStage(...)` adapts driver completion/exceptions into Reactor signals.
3. `Flux.fromIterable(page.currentPage())` emits each row in the **current page**.
4. `concatWith(...)` preserves page ordering.
5. `Flux.defer(...)` on the next branch calls `fetchNextPage()` only once downstream reaches the continuation.
6. `hasMorePages() == false` terminates the stream.
7. Errors from `executeAsync`/`fetchNextPage` propagate to Flux `onError`.

This is an **illustrative integration pattern**. For production, test backpressure/cancellation and request scoping on your exact Reactor + Java Driver versions.

### 11.2. Backpressure Does Not Mean One Row per Server Trip

Reactive Streams has demand signaling. Nonetheless, Cassandra paging fetches **by page**, not one network round-trip per `Row`.

For instance, if downstream requests a single item, the driver may already have received a page containing many rows. Backpressure prevents the application from **immediately requesting all remaining pages**, but does not guarantee bytes read from Cassandra equal exact downstream item demand.

### 11.3. Cancelling a Subscription Does Not Undo Sent Queries

When an HTTP client disconnects or downstream invokes `cancel()`:

- Stopping subscription/consumption prevents **unissued** `fetchNextPage()` calls.
- A CQL request **already sent** to Cassandra may still be executing or already finished.
- `Mono` cancellation is not a rollback command for reads already occurred.
- Do not promise `cancel()` immediately frees all network/server resources across every version.

Therefore, still enforce statement request timeouts, API deadlines, page-count limits, and concurrency caps.

### 11.4. Never Call block() Inside a Reactive Pipeline

Wrong:

```java
Flux<Row> rows = adapter.stream(statement);

List<Row> allRows = rows.collectList().block();
```

Calling `block()` on a WebFlux event loop defeats non-blocking benefits. `collectList()` on an unbounded stream also risks retaining the entire result set in memory.

Better:

```java
return adapter.stream(statement)
    .map(this::toItem)
    .doOnError(this::recordFailure);
```

This is a reactive method body assuming `toItem` and `recordFailure` exist, with no blocking terminal operator. If aggregation is genuinely needed, enforce **explicit business bounds** and pick suitable operators.

## 12. ReactiveCassandraRepository vs. Async Driver Adapter

Spring Data Cassandra offers reactive repositories and `ReactiveCassandraTemplate` in supported versions. They provide entity-mapped access without writing every `Row` mapper manually.

Example using an appropriately mapped entity `EnrollmentByStudent` with primary key `StudentEnrollmentKey`:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import org.springframework.data.cassandra.repository.Query;

import reactor.core.publisher.Flux;

public interface ReactiveEnrollmentRepository
        extends ReactiveCassandraRepository<
            EnrollmentByStudent, StudentEnrollmentKey> {

    @Query("""
        SELECT *
        FROM learning.enrollments_by_student
        WHERE tenant_id = ?0
          AND student_id = ?1
        """)
    Flux<EnrollmentByStudent> findForStudent(
        UUID tenantId, UUID studentId);
}
```

This shows a reactive query method with the full partition key. Spring Data orchestrates multi-page reading beneath the abstraction; however, **callers of the `Flux` API do not directly receive `AsyncResultSet` or raw paging state from this method**.

### 12.1. When to Choose a Reactive Repository?

Choose when:

- The application already runs on WebFlux/Reactor.
- Queries are relatively straightforward and entity mapping is clear.
- You want `Flux`/`Mono` pipelines without directly manipulating paging state.
- You want Spring Data converters, repositories, and exception translation.

Choose direct driver async when:

- The API must issue **application-controlled HTTP cursors**.
- You need to read exactly one page and inspect its `ExecutionInfo`.
- You need to coordinate page fetches with a custom async sink.
- You need fine-grained control over CQL, request options, paging state, and telemetry.
- Your reactive repository version does not expose continuation structures required by your product contract.

### 12.2. Do Not Treat Flux as Holding All Results

`Flux<T>` describes a subscribable emission source. It is **not synonymous with an in-memory `List<T>`**. Yet:

```java
Mono<List<EnrollmentByStudent>> all =
    repository.findForStudent(tenantId, studentId)
              .collectList();
```

if the query spans millions of rows, subscribing to `all` still tries to build a massive list. **`collectList()` is the accumulation point**, regardless of whether the underlying query is non-blocking.

### 12.3. Never Mix Paging State Across Different APIs

If a `ReactiveCassandraRepository` method generates different CQL from a hand-written DAO, the DAO's paging state is **not automatically compatible** with the repository method. Query template, projections, and bind values must remain identical. For stable cursors, encapsulate the whole paging flow in one abstraction with a fixed query identity.

## 13. Chaining CompletionStages and Execution Flow

### 13.1. thenApply vs. thenCompose

```java
CompletionStage<AsyncResultSet> first =
    session.executeAsync(statement);

// Map a page -> non-async value.
CompletionStage<Integer> size =
    first.thenApply(page -> {
        int count = 0;
        for (Row ignored : page.currentPage()) {
            count++;
        }
        return count;
    });

// Issue a new async request -> thenCompose.
CompletionStage<AsyncResultSet> next =
    first.thenCompose(page ->
        page.hasMorePages()
            ? page.fetchNextPage()
            : java.util.concurrent.CompletableFuture
                .completedFuture(page)
    );
```

`thenApply` suits synchronous, lightweight transformations. `thenCompose` suits callbacks returning another `CompletionStage<...>`.

### 13.2. Callbacks Can Run on Sensitive Threads

The Java Driver uses dedicated threads for I/O/completions. Never assume every `CompletionStage` callback runs on a spacious worker pool suited for heavy work.

Avoid inside callbacks:

- `Thread.sleep`.
- Blocking HTTP calls.
- Large file reads/writes.
- Calling `join()` to wait on another Cassandra request.
- Deserializing huge JSON payloads or unbounded CPU-heavy transforms.
- Running slow business logic over millions of rows.

When heavy processing is required, use a **configured, bounded** executor/scheduler to move work off driver I/O threads. Java example:

```java
CompletionStage<Report> report = session.executeAsync(statement)
    .thenApplyAsync(
        page -> cpuHeavyReport(page.currentPage()),
        reportExecutor
    );
```

`reportExecutor` is an application-managed `Executor` with bounded queues and proper lifecycle. Never create unbounded executors per request just to push the problem into another thread pool.

### 13.3. A Single Query Sequence Should Fetch Sequentially

Because `AsyncResultSet` is the continuation of one query, you should normally run:

```text
page 1 -> consume/ack process -> fetch page 2
       -> consume/ack process -> fetch page 3
```

If concurrency is needed, distinguish **running multiple independent queries concurrently** from **parallelizing pages of a single query**. Calling fetch multiple times on the same page is not a simple “parallel paging” mechanism.

When processing multiple partitions in parallel, enforce concurrency limits and respect hot partitions so you do not overwhelm the same replica set.

## 14. Practical Backpressure: When Producer Outpaces Consumer

An async chain can read faster than downstream processes:

```text
Cassandra page 1: 50 rows
Kafka sink: processes 10 rows/s
Cassandra page 2: fetchable after sink accepts page 1
```

If a developer writes:

```java
// Broken resource control if producer is unbounded.
pages.forEach(page ->
    asyncSink.sendAll(page.currentPage()));
```

without awaiting sink stages, thousands of tasks can queue up rapidly, inflating queues/heap even though the driver is async.

Better strategy:

1. Pick an appropriate page size.
2. Await sink completion for the current page via `CompletionStage.thenCompose`.
3. Only then invoke `fetchNextPage`.
4. Cap maximum pages, rows, and deadline per job.
5. Apply separate retry/idempotency for the sink; never assume “re-reading a page” is safe for every side effect.
6. Measure throughput and backlogs on both Cassandra and the sink.

### 14.1. Buffering and Prefetch

Some reactive operators support `prefetch` or `buffer`. Depending on implementation, these can raise memory usage and in-flight request counts.

Do not assume `prefetch=256` means Cassandra sends only 256 bytes or 256 rows. Demand units, row size, page size, and in-flight requests are distinct quantities.

### 14.2. Page and Deadline Bounds

A production job should have an explicit contract:

```text
maxPages:    200
maxRows:     10_000
pageSize:    50
deadline:    30 seconds
concurrency: 1 per query sequence
```

These numbers are **illustrative** and must match workload and SLAs. Upon exceeding bounds, the service should fail or hand off to another batch job instead of reading indefinitely.

## 15. Errors, Timeouts, and Retries on the Next Page

`fetchNextPage()` can fail even when page one succeeded. The application must distinguish:

- **First-page failure:** no data was delivered to the consumer yet.
- **Page-N failure:** earlier pages may already have been processed or written to a sink.
- **Unknown timeout:** the server may have processed the request while the response was lost.
- **Mismatched token:** client altered CQL/bind values or deployment changed query version.
- **Data error:** schema/mapper mismatch or incompatible column types.

### 15.1. Never Swallow Errors as End-of-Data

Wrong:

```java
return page.fetchNextPage()
    .exceptionally(error -> null);
```

Returning `null` on fetch failure misleads callers into thinking data ended. In report exports, this silently truncates datasets.

Instead, let the stage complete **exceptionally**, log/record metrics cleanly, and surface an explicit API error state. To resume from a cursor, persist **the cursor of the last successfully processed page** and ensure downstream idempotency on retry.

### 15.2. Retrying Reads Differs from Retrying Side Effects

CQL reads do not mutate Cassandra data, yet consumers might:

- Send notifications.
- Write CSVs/uploads.
- Update indexes.
- Publish Kafka events.
- Trigger reconciliation jobs.

If a failure after page 3 causes a job to replay from page 2, page 2's side effects can repeat. **Cassandra paging state does not provide exactly-once semantics for downstream actions**.

Design checkpoints per page/bucket with event IDs and idempotent/deduplicating sinks where needed.

### 15.3. Timeouts and Cancellation

The driver has request timeouts; the API also has HTTP deadlines. Using `CompletableFuture.orTimeout(...)` or Reactor `timeout(...)` bounds *application waiting time*, but does not guarantee in-flight CQL operations abort on the server.

Choose timeouts carefully to avoid wasting server work on responses the API no longer needs, while monitoring in-flight requests and handling resource cleanup per driver version.

### 15.4. Exception Handling Example

```java
return dao.fetchOnePage(
        tenantId, studentId, from, until, pageSize, rawState)
    .exceptionally(error -> {
        // Log safely, including queryId and exception type.
        recordReadFailure("enrollment-page-v1", error);

        // Do not emit fake empty page data.
        throw new java.util.concurrent.CompletionException(error);
    });
```

This excerpt lives in a service defining `recordReadFailure` and the variables above. Applications can use `handle`/`whenComplete` to separate error observation from exception translation, avoiding nested `CompletionException` wrapping. **Key point: failure is not end-of-pagination.**

## 16. Warnings, Tracing, and Per-Page Observability

Each fetch provides an `ExecutionInfo` for that page. With Java Driver 4.x, you can read server warnings from execution info:

```java
page.getExecutionInfo().getWarnings();
```

If a query traverses many tombstones, the server may emit warnings on page N rather than page one.

### 16.1. Observing Each Page

```java
private void recordPageMetrics(AsyncResultSet page, int pageNumber) {
    int rows = 0;

    for (Row ignored : page.currentPage()) {
        rows++;
    }

    List<String> warnings =
        page.getExecutionInfo().getWarnings();

    observe("enrollment-query-v1",
            pageNumber, rows, warnings);
}
```

This is an illustrative snippet where `observe` is provided by your metrics layer. **Never log raw CQL containing sensitive PII/UUIDs or raw paging state** into unprotected destinations.

### 16.2. Do Not Enable Tracing on Every Request by Default

CQL tracing helps diagnose slow queries, fan-out, or tombstone scans. However, tracing adds storage and coordination overhead to the cluster.

For production:

- Use controlled sampling.
- Focus on query fingerprint, page number, and latency.
- Compare p95/p99 percentiles.
- Track read timeouts, server warnings, heap/CPU, and SSTables per read.
- Never enable tracing on every HTTP request under cluster load.

### 16.3. Key Metrics

| Metric | Question |
| --- | --- |
| Page fetch latency | Which pages are slow? |
| Pages per logical query | How many pages does a request/job usually fetch? |
| Rows per page | Does page size fit actual data? |
| Bytes per page | Are row payloads too large? |
| Pending async requests | Are in-flight requests piling up? |
| Driver I/O thread utilization | Are callbacks blocking the event loop? |
| Tombstone warnings | Are queries scanning many tombstones to find live rows? |
| Retry/timeout count | Is the network/cluster overloaded? |
| Cancellation rate | Are many clients aborting mid-query? |
| Heap/buffer growth | Is data accidentally being materialized all at once? |
| Cursor mismatch/expiry | Are clients sending invalid state or did deploys shift queries? |

## 17. Consistency and Data Mutating Between Pages

Async paging **does not create a transactional snapshot**. Between page 1 and page 2, rows can be inserted, updated, deleted, or expire via TTL.

Example:

```text
T0: Page 1 returns enrollments A, B, C.
T1: Enrollment D is inserted with a newer enrolled_at than A.
T2: Page 2 is fetched.
```

Even with the same query/paging state, the observed list is not guaranteed to be an immutable snapshot of data as of T0.

Cases to consider:

- New inserts arriving ahead of the read cursor.
- Deletes/TTLs removing live rows.
- Updates to regular columns changing displayed status.
- Different replicas/consistency levels observing mutations at different times.
- Writes with a new clustering key physically create a different row, potentially altering data order.

### 17.1. LOCAL_QUORUM Does Not Create a Multi-Minute Snapshot

`LOCAL_QUORUM` or `LOCAL_ONE` governs how many replicas must acknowledge per topology/replication factor. They **do not turn multiple pages into a transactional snapshot** spanning minutes across HTTP requests.

If auditing requires an immutable list, you may need an **explicit business materialized snapshot or versioned ID list**, not merely raw driver paging state.

### 17.2. Time Anchors Limit Scope, Not Isolation

You can capture an `anchorTime` when page one begins and require every page to read events with `enrolled_at < anchorTime`. This prevents newly arriving rows at the top of the list from shifting results.

However, it does not protect against updates/deletes of older rows, backfilled business timestamps, or replica divergence. Thus **anchors bound scope rather than providing isolation**.

## 18. Tombstones and Empty Pages: Cases to Inspect Carefully

Cassandra may scan numerous tombstones or expired cells while searching for matching live rows. This makes a page slow even when returning very little data.

Logical example:

```text
Page 1:
  Live rows: 15
  Tombstones scanned: many
  hasMorePages = true

Page 2:
  Live rows: 0
  Tombstones scanned: many
  hasMorePages = true

Page 3:
  Live rows: 4
  hasMorePages = false
```

This is a **simulated behavioral example**; exact row counts and warnings depend on server/driver/schema.

### 18.1. Do Not Stop Because currentPage Is Empty

Wrong:

```java
if (!page.currentPage().iterator().hasNext()) {
    return CompletableFuture.completedFuture(List.of());
}
```

If `hasMorePages() == true`, live rows may still lie ahead. Handle continuation properly or allow returning an **empty page with a `nextPageToken`** per API contract.

### 18.2. When an HTTP API Always Wants 20 Items

Some UIs reject empty pages even with a token. The service can invoke additional `fetchNextPage` calls until:

- 20 live items are accumulated;
- the driver reports no more pages;
- `maxAdditionalPages` is reached;
- a deadline/cost budget is hit.

However, you must solve **mid-page cursors**. If you consume only part of `currentPage` and emit raw paging state for the **next page**, remaining unconsumed rows in the current page can be skipped.

Two clear choices:

1. Return the **entire current page** (which may differ from 20), never slicing mid-page.
2. Build an application cursor that **buffers unconsumed rows** or uses a properly designed keyset continuation if the contract mandates exactly 20 items per HTTP page.

Never slice a `List` and assume `ExecutionInfo.getPagingState()` points to the “exact next row” after discarding part of a page.

## 19. Performance: Page Size and Concurrency

### 19.1. Page Size Too Small

With page size = 1 across tens of thousands of rows, reading the full query requires tens of thousands of round-trips. This increases network overhead, tail latency, and orchestration cost.

### 19.2. Page Size Too Large

With page size = 10,000, every response can be huge, inflating memory and mapping time. It also makes subscription cancellation less effective since huge chunks are prefetched.

### 19.3. Data and Topology Dictate the Optimum

There is no universal “page size 20 is fastest” for every table. Evaluate:

- Row/column payload size.
- Partition size and clustering order.
- Selectivity and access path.
- Tombstones/TTLs.
- Replication factor and consistency level.
- Network latency between app and datacenter.
- Sink/consumer throughput.
- Concurrent query sequences.
- Memory and request timeout budgets.

### 19.4. Never Use Async for Unbounded Fan-Out

Example to avoid:

```java
// Anti-pattern: launching thousands of unbounded in-flight queries.
for (UUID studentId : millionsOfStudents) {
    session.executeAsync(buildQuery(studentId));
}
```

Async keeps threads unblocked, yet **Cassandra still has to execute every CQL request**. Use bounded semaphores/queues/reactive `flatMap(..., concurrency)` and monitor pending requests to avoid overloading replicas/coordinators.

Conceptual Reactor example:

```java
Flux.fromIterable(studentIds)
    .flatMap(id -> Mono.fromCompletionStage(
        dao.fetchOnePage(tenantId, id, from, until, 50, null)
    ), 8);
```

`8` is an **illustrative concurrency limit**, not a universal recommendation. To ensure queries start only on demand/subscription, wrap the async call in `Mono.defer`. Never instantiate millions of eager `CompletionStage`s while building a pipeline.

## 20. When Do You Not Need Manual fetchNextPage Management?

If the application only needs to:

- Look up a single entity by primary key.
- Read a tiny list with a strict query limit.
- Use a reactive repository `Flux` without needing custom HTTP cursors.
- Call an internal API that already provides a trusted paging abstraction.

then manually writing `fetchNextPage` recursion is unnecessary.

Conversely, when you need:

- Long streams with page-by-page processing.
- Explicit control over fetch cadence and backpressure.
- Large exports with checkpoints.
- Passing continuations across multiple HTTP requests.
- Inspecting warnings/tracing per page.

Java Driver async gives you finer control. **That control comes with responsibility** for cursors, memory, threading, and error handling.

## 21. Integration Testing with Real Cassandra

A test using `CompletableFuture.completedFuture(mockPage)` only tests Java orchestration logic. It **does not prove** CQL, page sizes, tokens, or driver continuation behave properly against Apache Cassandra.

Write integration tests using **Testcontainers Cassandra** or an isolated test cluster running your exact Java Driver and Spring Data versions.

### 21.1. Preparing a Multi-Page Fixture

1. Create keyspace `learning` and table `enrollments_by_student`.
2. Insert 50–100 enrollments for the same `(tenantId, studentId)` with unique timestamps/IDs.
3. Insert enrollments for another student in the same tenant.
4. Insert data in another tenant.
5. Set `pageSize = 5` or `10` to span multiple pages.
6. Run `executeAsync`, iterate `currentPage`, then recurse `fetchNextPage`.
7. Verify all expected IDs appear with zero duplicates or gaps on a **static dataset**.
8. Verify `enrolled_at DESC` ordering and tie-breaking by `enrollment_id` on identical timestamps.
9. Test HTTP paging state with identical query/bind values.
10. Change tenant/student/from/until; the API wrapper must reject the token.

### 21.2. Testing One Page with the DAO

Example test body:

```java
import java.time.Instant;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

CompletionStage<EnrollmentPage> result = dao.fetchOnePage(
    tenantId,
    studentId,
    Instant.parse("2026-11-01T00:00:00Z"),
    Instant.parse("2026-12-01T00:00:00Z"),
    5,
    null
);

// In a synchronous test, waiting with a timeout is acceptable.
// Never use .join()/get() inside production event loops.
EnrollmentPage first = result.toCompletableFuture()
    .get(10, java.util.concurrent.TimeUnit.SECONDS);

assertThat(first.items()).isNotEmpty();
assertThat(first.items().size()).isLessThanOrEqualTo(5);
```

Using a blocking `get` with a timeout on a **test thread** is acceptable for verification; that differs from blocking inside a WebFlux/driver callback in production. Because the server may return fewer rows than page size, tests should not unconditionally require `items.size() == 5`.

### 21.3. Testing Full Traversal with CompletionStage

An integration test can invoke `collectBounded` with `maxRows` larger than the fixture size. Upon completion, compare the collected `enrollmentId` list against the seeded set.

If you want to avoid blocking in tests, use `StepVerifier` after converting completion stages to Reactor publishers; still enforce test timeouts to prevent hangs.

### 21.4. Testing Next-Page Tokens

Scenario:

1. Page 1 starts with no incoming state.
2. While `nextDriverPagingState != null`, call `fetchOnePage` again with the **same** query values and that token.
3. Verify page 2 contains the next slice of data.
4. Loop until no next token remains.
5. Verify zero duplicate IDs and total count matching the static fixture.

Never reuse Student A's token for Student B; test that the **API wrapper explicitly rejects it**, rather than merely hoping the Java Driver errors out.

### 21.5. Testing Last Pages and Empty Pages

Test:

- Zero rows.
- Fewer than one page.
- Exactly page size.
- One row more than page size.
- Duplicate timestamps.
- Expired TTLs/tombstones.
- Rows deleted between pages.
- Corrupted/expired tokens.

When testing tombstone warnings, do not expect warnings with just a handful of rows; thresholds depend on Cassandra server version and test config.

### 21.6. Testing Backpressure and Cancellation

For the Flux adapter, use `StepVerifier` or a test subscriber to verify:

- Multiple rows can be requested incrementally.
- The stream completes when pages run out.
- An error fetching page N emits `onError`.
- Cancelling before needing the next page stops unbounded requests.
- Mappers do not block I/O threads.
- `collectList` is never used for unbounded large datasets.

Single-node tests verify syntax and paging logic, **not fully reproducing** tail latency, replica failures, or multi-node cluster consistency. When targeting throughput/backpressure under load, benchmark on a representative topology.

## 22. Common Mistakes

| Symptom | Root Cause | Resolution |
| --- | --- | --- |
| Only the first page is read | Iterated `currentPage()` without calling `fetchNextPage()` | Chain stage when `hasMorePages()` |
| Fetch called but subsequent rows missing | Did not read the returned `AsyncResultSet` object | Iterate `next.currentPage()` |
| Callbacks block and throughput drops | `join()/get()/block()` on driver/WebFlux threads | Use `thenCompose`/Reactor operators |
| RAM grows with row count | `collectList()` or unbounded page accumulation | Stream/page with caps and backpressure |
| HTTP page 2 returns wrong data | Reused state with different CQL/bindings/filters | Bind cursor to query identity |
| Empty page causes lost trailing rows | Stopped when `currentPage()` was empty | Stop only when continuation ends |
| Using `rows.size() == pageSize` as `hasNext` | Faulty assumption | Rely on `hasMorePages()`/paging state |
| Flux `take(20)` loses continuation | Sliced mid-page while only keeping next-page token | Build a cursor buffer or return whole page |
| Repeated subscriptions re-run query | `Flux.defer` creates a cold publisher | Clarify semantics; cache only when truly needed |
| Query fires before subscription | Created eager `CompletionStage` outside `defer` | Wrap call in `Mono.defer` |
| Map callback stalls I/O | Blocking CPU/I/O inside `thenApply` | Offload to a bounded executor |
| Page N fails yet API treats as end | Swallowed exception into empty list | Propagate error, checkpoint/retry cleanly |
| Cancelled subscription still loads DB | In-flight requests are not rolled back | Enforce deadlines, timeouts, metrics |
| High p99 despite async | Large partitions, tombstones, coordinator load | Fix query/schema, measure Cassandra read path |
| Paging state breaks after deploy | Query/driver version changed | Version cursors, return expired |
| Duplicate/missing rows across pages | Concurrent mutations, no snapshot | Define consistency/snapshot contract |
| Reactive repository differs from DAO | Different CQL/projection; tokens incompatible | Scope cursors per query |
| Async fan-out triggers cluster timeouts | Too many in-flight requests | Concurrency limits/backpressure |
| Huge page size | Heavy responses, memory pressure | Benchmark and tune size |

### 22.1. Debugging Sequence

1. Verify the actual CQL supplies the full partition key.
2. Check `pageSize`, `LIMIT`, and whether many rows exist.
3. Confirm the program processes each `AsyncResultSet.currentPage()`.
4. Confirm `hasMorePages()` and `fetchNextPage()` are chained properly via `thenCompose`.
5. Verify no `join/get/block` exists on production event loops.
6. Compare query identity and tokens if follow-up requests use raw paging state.
7. Inspect warnings, timeouts, driver request metrics, and p95/p99 latency.
8. Check for TTLs/tombstones, hot partitions, or concurrent writes.
9. Reproduce against test Cassandra with multi-page data.
10. Only then tune page size, concurrency, or implementation.

## 23. Hands-On Exercises

Table:

```sql
CREATE TABLE learning.messages_by_conversation (
    tenant_id uuid,
    conversation_id uuid,
    sent_at timestamp,
    message_id uuid,
    sender_id uuid,
    body text,
    PRIMARY KEY ((tenant_id, conversation_id), sent_at, message_id)
) WITH CLUSTERING ORDER BY (sent_at DESC, message_id ASC);
```

Requirement:

```text
GET /tenants/{tenantId}/conversations/{conversationId}/messages?pageSize=25&cursor=...
```

Answer the following:

1. What is the table's partition key? Why must both tenant and conversation be bound?
2. How does `pageSize=25` differ from `LIMIT 25`?
3. What Java type does `executeAsync(statement)` return?
4. Does `AsyncResultSet.currentPage()` automatically fetch all remaining pages?
5. Which method checks whether more pages remain?
6. Which method fetches the next page without blocking?
7. Why use `thenCompose` when a callback returns a new `CompletionStage`?
8. What risk arises if a callback calls `fetchNextPage().toCompletableFuture().join()`?
9. When page 2 finishes fetching, which object's rows must you iterate?
10. If the current page has no live rows yet `hasMorePages() == true`, may you terminate?
11. Why does `items.size() == 25` not prove with certainty that another page exists?
12. When a client switches from conversation A to B, can A's token be reused?
13. Why must paging state accompany query version, tenant, and filters in an HTTP cursor?
14. How does HMAC signing differ from encrypting a token?
15. In a driver-backed `Flux`, why is `Flux.defer` needed so the query does not start before subscription?
16. Does `Flux.fromIterable(currentPage())` make Cassandra read strictly one row per request?
17. Why is `collectList()` dangerous when message history has millions of rows?
18. If the consumer is slow, when should `fetchNextPage` be invoked?
19. Does `cancel()` guarantee cancelling all executing CQL on the server?
20. If page 3 times out after pages 1–2 were published to Kafka, what retry policy is required?
21. If a new message arrives at the top of the list, does paging state preserve a snapshot?
22. Why does `LOCAL_QUORUM` not create a multi-page transactional snapshot?
23. When message TTLs expire, does a small page size automatically avoid tombstone-heavy reads?
24. If an HTTP response always wants 25 messages while a Cassandra page returns 30, why can truncating to 25 and keeping the next paging state drop 5 rows?
25. When is `ReactiveCassandraRepository` sufficient without manually managing driver state?
26. Which metrics indicate paging is causing overload?
27. How many partition shapes and cursor edge cases should integration tests seed?
28. What test proves cancellation does not trigger unbounded fetches?
29. Why are concurrency limits vital even when every query uses `executeAsync`?
30. When should you prefer a checkpointed export job over returning too many pages via HTTP?

**Solution Guidance:** Always query by `(tenant_id, conversation_id)`. In Java Driver 4.x, `executeAsync` returns `CompletionStage<AsyncResultSet>`; iterate `currentPage`, check `hasMorePages`, and chain `fetchNextPage`. Never block with `join` on callbacks/event loops. HTTP cursors must bind to query, bind values, tenant, filters, and version. Reactor `Flux` enables non-blocking streams but does not automatically provide snapshots, exactly-once delivery, or replace partition-key design.

## 24. Code Review and Production Checklist

- [ ] Verified CQL matches partition key/clustering columns.
- [ ] Distinguished page size, LIMIT, and paging state.
- [ ] `executeAsync` used without blocking `get/join` on production event loops.
- [ ] Only `currentPage` read when a single page is desired.
- [ ] `hasMorePages` checked before calling `fetchNextPage`.
- [ ] Subsequent pages read from the **new `AsyncResultSet`**.
- [ ] `thenCompose` used for callbacks returning asynchronous stages.
- [ ] No unjustified parallel fetches on the same continuation.
- [ ] Does not stop on empty pages while continuation remains.
- [ ] Does not infer `hasNext` solely from row counts.
- [ ] Does not slice mid-page and emit next-page state that drops rows.
- [ ] API cursor authenticated and bound to query identity/tenant/user/filters.
- [ ] Cursor has expiration, query version, and size bounds.
- [ ] Raw paging state and PII never logged.
- [ ] Raw cursors never shared across different queries/DAOs/repositories.
- [ ] Callbacks perform no blocking I/O or heavy CPU on driver threads.
- [ ] Reactor streams enforce backpressure, concurrency caps, and cancellation policies.
- [ ] Never calls `collectList` on unbounded queries.
- [ ] Business budgets enforced for rows, pages, and deadlines.
- [ ] Page-N errors propagated properly, never treated as end-of-stream.
- [ ] Downstream side-effect retries use checkpoints/idempotency.
- [ ] Semantics defined for data mutating between pages.
- [ ] Consistency level matches RF/DC, with no snapshot assumptions.
- [ ] Tombstone warnings/hot partitions inspected.
- [ ] Metrics recorded for page latency, in-flight counts, heap, and p95/p99.
- [ ] Real Cassandra integration tests cover multi-page reads and tokens.
- [ ] Cancellation/backpressure and driver version compatibility tested.

## 25. Key Takeaways

**Asynchronous paging in Cassandra is an explicit sequence of steps**: `executeAsync` → process `currentPage` → check `hasMorePages` → `fetchNextPage` → process the new `AsyncResultSet`. Use `CompletionStage.thenCompose` or Reactor operators to chain steps **without blocking threads**.

**Two distinct continuation patterns exist:** `fetchNextPage` keeps reading within a single task, while `PagingState` allows APIs to resume a query on the next HTTP request. In both cases, cursors remain bound to the **same CQL, bind values, filters, and access permissions**. Page size is not LIMIT; an empty page does not necessarily mean results are exhausted.

**Non-blocking does not mean free.** Cassandra still performs reads, replica reconciliation, and tombstone scans if present. Processing pipelines need concurrency, memory, page, and deadline limits, proper cancellation/failure handling, and real performance measurement. Spring Data Cassandra aids mapping and repositories, yet **query-driven table design, partition keys, consistency, and paging contracts** continue to determine correctness and scalability.

### References

- [Apache Cassandra Java Driver 4 — Paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Apache Cassandra Java Driver 4 — Asynchronous Programming](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/async/)
- [Apache Cassandra Java Driver 4 — AsyncResultSet API](https://docs.datastax.com/en/latest-java-driver-api/com/datastax/oss/driver/api/core/cql/AsyncResultSet.html)
- [Apache Cassandra Java Driver 4 — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/)
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/repositories.html)
- [Spring Data Cassandra — Reactive Infrastructure](https://docs.spring.io/spring-data/cassandra/reference/cassandra/reactive-cassandra-template.html)
- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
