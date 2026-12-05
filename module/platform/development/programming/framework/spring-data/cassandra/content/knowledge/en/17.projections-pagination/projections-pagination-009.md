# Paging State Is Bound to the Statement, Parameters, and Query Predicates

A list API in **Spring Data Cassandra** typically needs to return only 20-50 records at a time. Yet when querying **Apache Cassandra** across multiple nodes, fetching the "next page" is unlike a relational database's `OFFSET` clause. Cassandra uses **paging state**: continuation metadata supplied by the query engine and driver to resume reading results from **the exact same CQL statement with the exact same parameters and predicates**.

This is a frequent source of bugs when building applications: page 1 is fetched for `studentId=A`, and the client accidentally or maliciously sends that token with `studentId=B`; or the API alters a date filter, table name, sort order, or `SELECT` list and tries reusing the old token. A paging state is **not** a query-independent "page 2"; using it in the wrong context can cause driver rejection, inconsistent results, or data-scope leaks if the API fails to enforce authorization.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_CASSANDRA** module. Alongside `CassandraRepository`, `CassandraTemplate`, and CQL queries, we cover **Java Driver 4.x paging state**, Spring Data's `Slice`, HTTP cursor wrapping, testing, and the limits of a distributed multi-replica datastore.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the differences between **page size**, `LIMIT`, paging state, and `OFFSET`.
2. Identify what a token is bound to: **CQL text**, **bound parameters**, **filters**, **partition key**, **query ordering**, and API context.
3. Write a page-by-page reader using Java Driver 4.x's `CqlSession`, `BoundStatement`, and `PagingState`.
4. Know when to use a repository returning `Slice<T>` versus controlling tokens directly.
5. Design HTTP cursors that validate user, tenant, parameters, version, and expiration.
6. Distinguish **resuming a result stream** from an immutable data snapshot.
7. Recognize token-reuse errors after changing `WHERE`, `SELECT`, `ORDER BY`, or updating the schema.
8. Test pagination against real Cassandra with multiple partitions, multiple pages, and concurrent updates.

## 2. End-to-end example: course enrollment history

An application exposes an endpoint:

```http
GET /tenants/{tenantId}/students/{studentId}/enrollments?from=...&until=...&pageSize=20
```

The goal is listing enrollments for **one student in one tenant**, newest first, optionally bounded by a date window. Data must live in a table tailored for this query.

Assuming keyspace `learning` already exists:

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

| Component | Role | Why it matters for paging |
|---|---|---|
| `tenant_id` | First partition key component | Cursor must stay within an authorized tenant |
| `student_id` | Second partition key component | Changing student ID switches the queried partition |
| `enrolled_at` | First clustering column | Defines chronological order within the partition |
| `enrollment_id` | Second clustering column | Breaks ties for rows sharing a timestamp |
| `course_id` | Regular column | Returned data, not a routing key |
| `enrollment_status` | Regular column | Cannot be added arbitrarily to `WHERE` without a suitable access path |

CQL reading the list across a half-open interval:

```sql
SELECT course_id, enrolled_at, enrollment_id, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND enrolled_at >= ?
  AND enrolled_at < ?;
```

This query specifies the **full partition key** and a **range on the first clustering column**. Changing `student_id` or either timestamp bound produces a **different query logically**, even though the CQL template string stays unchanged.

### 2.1. Why are both clustering columns needed?

With `enrolled_at DESC`, newer enrollments appear first. `enrollment_id` distinguishes two rows sharing the exact same timestamp. If you ever design an alternative cursor using clustering keys, both key fields and their ordering matter.

Never use `enrolled_at` alone as a homemade cursor if multiple enrollments can occur at the exact same instant; that risks skipping or repeating rows. Driver paging state handles protocol-level query continuation, yet **it does not substitute for choosing a schema with deterministic keys**.

### 2.2. One table cannot serve every search direction

If requirements change to "list all students enrolled in a given course", this table does not partition by `course_id`. Changing the CQL and reusing an old paging state is semantically invalid. You need a dedicated read table such as `students_by_course` or another workload-appropriate access path, paired with a projection sync strategy.

A solid paginated API starts with **query-driven design**, then picks the cursor mechanism.

## 3. Page size, LIMIT, paging state, and OFFSET

Four concepts are frequently mixed up:

| Concept | Meaning | Creates an independent "page N"? |
|---|---|---|
| **Page size** | Target row count returned by driver/Cassandra in one fetch | No |
| **`LIMIT N`** | Cap on maximum rows returned by the **entire query** | No |
| **Paging state** | Continuation state for reading more of **the exact same query** | No; requires the original query context |
| **`OFFSET N`** | Skipping N rows in traditional SQL style | Not Cassandra's general CQL pagination model |

Suppose a schema-valid query matches 137 rows:

- With `pageSize = 20` and no `LIMIT 20`, each fetch usually returns roughly 20 rows; the client can keep fetching until exhausted.
- With `LIMIT 20`, the entire query returns at most 20 rows; setting page size 20 will not produce a "page 2" with rows 21-40.
- With `LIMIT 100` and page size 20, there can be multiple pages, yet **total query rows remain capped at 100**.
- You cannot arbitrarily ask "give me page 500" via offset arithmetic without traversing earlier positions or building a different access model.

**Page size is a fetch chunk size, not a guarantee of returning exactly N rows in all cases.** The server may return fewer rows due to response size limits or reaching the end of results. Therefore, when building HTTP APIs, inspect actual row counts and the continuation token rather than assuming `rows.size() == pageSize`.

### 3.1. Never infer remaining data solely from row count

This logic is error-prone:

```java
boolean hasNext = rows.size() == pageSize;
```

If the final page happens to hold exactly 20 rows with nothing left afterward, the check falsely yields `hasNext = true`. Conversely, a fetch may return fewer rows than `pageSize` due to frame limits while still carrying a valid paging state.

**Correct approach:** inspect the continuation state supplied by the driver or paging abstraction—such as `ExecutionInfo.getPagingState()`, `Slice.hasNext()`, or equivalent—**never guess** from list length.

## 4. Paging state is not independent of the CQL statement

Paging state is **opaque**: the application should treat it as driver/Cassandra-managed data, never parsing its internal bytes to compute offsets or clustering positions.

The relationship looks like this:

```mermaid
flowchart TD
    Q["Query template: SELECT ... WHERE ..."] --> B["Bind: tenant, student, from, until"]
    B --> O["Statement options: page size, profile, consistency as required"]
    O --> X["Execute first page"]
    X --> R["Rows + paging state"]
    R --> V{"Next request matches context?"}
    V -->|Yes| N["Rebind same query + params, attach state"]
    V -->|No| E["Reject cursor or start a fresh query"]
    N --> X
```

Most importantly:

- **Same statement:** do not alter the CQL statement producing the results.
- **Same parameters:** identical bound values, not merely the same number of `?` markers.
- **Same predicates:** identical filters, partition key, ranges, and data permissions.
- **Same ordering semantics:** changing clustering/ordering or scan direction changes result interpretation.
- **Same access target:** student A's token must never be used to read student B.

Java Driver 4.x can validate compatibility between a paging state and its statement. However, **driver checks do not replace API authentication/authorization**: the application must still prevent tokens from being used across users or tenants and track business context.

### 4.1. Examples of changes that must be treated as a different query

| First page | Subsequent request reusing token | How to handle |
|---|---|---|
| `studentId = A` | `studentId = B` | Reject token or start query B from page 1 |
| `tenantId = X` | `tenantId = Y` | Disallow reuse; enforce tenant permissions |
| `from = 2026-11-01` | `from = 2026-10-01` | Incompatible token; issue fresh query |
| `until = 2026-12-01` | `until = 2026-11-20` | Incompatible token; issue fresh query |
| `SELECT course_id, status` | `SELECT course_id, enrolled_at` | Do not mix continuations across projections |
| `WHERE tenant_id=? AND student_id=?` | Adds status filter | CQL/read path changed; disallow reuse |
| `ORDER BY enrolled_at DESC` | Different order via different CQL/table | Disallow reuse |
| Query on Table A | Switched to Table B after deploy | Disallow reuse |
| Page size 20 | Client requests page size 100 | Recommend freezing page size in cursor contract; changes require explicit rules |
| Query template v1 | Deployed v2 changing query/schema | Version cursors or reject old tokens |

Some statement option changes like page size may not be *strict* validation failures in every driver's paging-state check. Still, at the **HTTP contract level**, freezing page size keeps results predictable and curbs resource abuse. Never assume the server automatically catches and rejects every mismatch.

### 4.2. Why is adding a seemingly harmless filter wrong?

Suppose page 1 executes:

```sql
SELECT course_id, enrolled_at
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

The client receives a token, then wants to add `enrollment_status = 'ACTIVE'`. If the table lacks a valid access path, Cassandra may reject the new CQL. Even if an index or new table exists, **that is a different result set**, not a continuation of the previous list.

Never build an API that "switches filters mid-scroll" while silently passing the old token to the new query. Whenever the user changes filters, **reset the cursor**.

## 5. Java Driver 4.x: fetching the first and next pages

Spring Data Cassandra uses the Apache Cassandra Java Driver underneath. When fine-grained control over paging state is needed, you can use `CqlSession` and `PreparedStatement` directly.

The example below uses Java 17, Java Driver 4.x, and the `enrollments_by_student` schema from Section 2. This is a **blocking** approach for imperative services/DAOs.

### 5.1. Result DTOs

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
        String nextPagingState) {
}
```

Both records are shown together for brevity; in a real Java project, place each public record in its own source file or adjust visibility accordingly.

`nextPagingState == null` means there is no continuation in the current response. **Never return this raw string to production clients unwrapped/unprotected**, as it is a database access-path token.

### 5.2. DAO using PreparedStatement

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PagingState;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public class EnrollmentPagingDao {

    private final CqlSession session;
    private final PreparedStatement statement;

    public EnrollmentPagingDao(CqlSession session) {
        this.session = Objects.requireNonNull(session);

        this.statement = session.prepare("""
            SELECT course_id, enrolled_at,
                   enrollment_id, enrollment_status
            FROM learning.enrollments_by_student
            WHERE tenant_id = ?
              AND student_id = ?
              AND enrolled_at >= ?
              AND enrolled_at < ?
            """);
    }

    public EnrollmentPage fetchPage(
            UUID tenantId,
            UUID studentId,
            Instant fromInclusive,
            Instant untilExclusive,
            int pageSize,
            String incomingPagingState) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(studentId, "studentId");
        Objects.requireNonNull(fromInclusive, "fromInclusive");
        Objects.requireNonNull(untilExclusive, "untilExclusive");

        if (!fromInclusive.isBefore(untilExclusive)) {
            throw new IllegalArgumentException("Invalid time interval");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid page size");
        }

        BoundStatement bound = statement
                .bind(tenantId, studentId, fromInclusive, untilExclusive)
                .setPageSize(pageSize);

        if (incomingPagingState != null) {
            PagingState state =
                    PagingState.fromString(incomingPagingState);
            bound = bound.setPagingState(state);
        }

        ResultSet rs = session.execute(bound);

        // Read only the rows currently available for this page,
        // avoiding an iterator auto-fetching all subsequent pages.
        int available = rs.getAvailableWithoutFetching();
        List<EnrollmentItem> items = new ArrayList<>(available);

        for (int i = 0; i < available; i++) {
            Row row = rs.one();
            if (row == null) {
                break;
            }
            items.add(new EnrollmentItem(
                    row.getUuid("course_id"),
                    row.getInstant("enrolled_at"),
                    row.getUuid("enrollment_id"),
                    row.getString("enrollment_status")
            ));
        }

        PagingState next =
                rs.getExecutionInfo().getPagingState();

        return new EnrollmentPage(
                List.copyOf(items),
                next == null ? null : next.toString()
        );
    }
}
```

This snippet demonstrates common Java Driver 4.x APIs:

- `PreparedStatement` is prepared once; the `SELECT` text is fixed and parameters are bound in order.
- Driver 4.x `BoundStatement` follows an immutable style: setters return a new statement, so capture the return value of `setPageSize` or `setPagingState`.
- `setPageSize(pageSize)` configures fetch chunk size; never inject `LIMIT pageSize` to mimic "next page".
- `PagingState.fromString(...)` restores a driver-generated token; `setPagingState(...)` attaches continuation to a **statement rebound with the exact same parameters**.
- `getAvailableWithoutFetching()` reports how many rows are ready in the current page. Call `one()` at most that many times; **never** loop over `ResultSet` with `for (Row row : rs)` if you only want one page.
- `getExecutionInfo().getPagingState()` returns continuation state when another page exists, if supplied by driver/server; `null` means no continuation was reported at that point.
- `next.toString()` is the string representation provided by the driver API; it is **opaque** to the application.
- If the driver/version changes, re-run integration tests for token handling; never parse or edit token strings manually.

**Note:** Paging APIs and paging state encoding are specific to your Java Driver release. Compile and test against your actual Spring Boot/Driver/Cassandra versions, especially before upgrading drivers or protocols.

### 5.3. Watch out for auto-fetching iterators

A classic mistake:

```java
// DO NOT use if the endpoint only wants to return the current page.
List<EnrollmentItem> all = new ArrayList<>();

for (Row row : session.execute(bound)) {
    all.add(toItem(row));
}
```

With the synchronous driver, iterating `ResultSet` automatically fetches subsequent pages until the query finishes. Doing so defeats HTTP pagination, inflating latency and heap usage.

This snippet is purely an illustrative anti-pattern; `toItem` is a placeholder helper, not a defined method. If you intentionally want to process a full dataset in a batch job, design specifically for volume, backpressure/batching, and observability.

### 5.4. Tokens must not be reused with different parameters

Suppose the client calls:

```text
fetchPage(
  tenantId=T1,
  studentId=S1,
  fromInclusive=2026-11-01T00:00:00Z,
  untilExclusive=2026-12-01T00:00:00Z,
  pageSize=20,
  incomingPagingState=null
)
```

The DAO returns token `P1`. On the next call:

```text
fetchPage(
  tenantId=T1,
  studentId=S1,
  fromInclusive=2026-11-01T00:00:00Z,
  untilExclusive=2026-12-01T00:00:00Z,
  pageSize=20,
  incomingPagingState=P1
)
```

only this is a context-valid continuation.

Changing `studentId=S2` or `fromInclusive` while supplying `P1` is no longer the same query. Some Java Driver APIs check whether state matches the statement and can fail when attaching or executing. **Never rely solely on driver mismatch detection to enforce tenant isolation.**

## 6. Token lifecycle across multiple HTTP requests

A typical API flow takes two round trips:

**Round 1:**

```http
GET /tenants/T1/students/S1/enrollments?from=2026-11-01T00:00:00Z&until=2026-12-01T00:00:00Z&pageSize=20
```

Returns:

```json
{
  "items": [
    {
      "courseId": "44444444-4444-4444-4444-444444444444",
      "enrolledAt": "2026-11-28T09:00:00Z",
      "status": "ACTIVE"
    }
  ],
  "nextPageToken": "opaque-signed-cursor"
}
```

This JSON is **illustrative**; `opaque-signed-cursor` is a placeholder, **not a real driver token**, and cannot be passed directly to `PagingState.fromString`.

**Round 2:**

```http
GET /tenants/T1/students/S1/enrollments?from=2026-11-01T00:00:00Z&until=2026-12-01T00:00:00Z&pageSize=20&cursor=opaque-signed-cursor
```

The service will:

1. Authenticate the caller.
2. Verify authorization for the tenant/student.
3. Decode/verify the **application cursor** and check expiration.
4. Match query identity (table/query version, tenant, student, filters, page size) against the current request.
5. Extract the **driver paging state** from the verified payload.
6. Rebind **the exact same query and values**.
7. Attach paging state and fetch the next page.
8. Issue a new cursor if more data remains.

### 6.1. Should you return raw paging state directly?

In learning exercises or tightly controlled internal tools, returning the driver token can illustrate the mechanism. In public or multi-tenant HTTP APIs, wrap the driver token inside an **application cursor**.

Reasons:

- Paging state is **not authorization proof**.
- The API must block reusing another user's or another tenant's token.
- The API must support query version changes and expiration.
- Raw tokens can leak metadata/internal details if mishandled; avoid logging them verbatim.
- Clients must be prevented from tampering with payloads to shift cursors into other data scopes.

A cursor wrapper might hold:

```json
{
  "v": 2,
  "queryId": "enrollments-by-student-v2",
  "tenantId": "11111111-1111-1111-1111-111111111111",
  "studentId": "22222222-2222-2222-2222-222222222222",
  "from": "2026-11-01T00:00:00Z",
  "until": "2026-12-01T00:00:00Z",
  "pageSize": 20,
  "expiresAt": "2026-12-01T02:00:00Z",
  "driverPagingState": "<opaque-driver-token>"
}
```

This is an **illustrative logical payload**. In production, never send editable plain JSON as a "trusted" token. Instead:

- **Sign with HMAC or equivalent authentication**, verifying the signature before trusting any field;
- consider **encryption** if the payload contains sensitive fields needing confidentiality;
- or **store cursors server-side** behind an unpredictable random ID, TTL, and access control;
- cap token length and reject malformed inputs before overloading parsers/decoders.

Signatures protect **integrity**, not **confidentiality**. Encryption hides content. Plan key rotation, token lifetimes, and refresh policies when deployments change schemas or queries.

### 6.2. Which cursors must be rejected?

A request should receive a clear error (such as HTTP 400/409 per contract) when:

- The token is malformed, fails decryption, or fails signature verification.
- The token is expired or does not belong to the authorized caller/tenant.
- The token's `studentId` differs from the HTTP path's `studentId`.
- The client alters `from`, `until`, or `pageSize` when the contract requires them to stay fixed.
- The query version inside the token has been retired.
- Driver paging state is incompatible after an upgrade, or mismatches the statement/bound values.

Never silently drop a bad token and return **page 1** when the client asked for a subsequent page: doing so can cause infinite loops or silent data duplication on the client.

## 7. Compatibility across deployments and upgrades

Paging state is a low-level driver/protocol token. Never promise it will live forever, transfer across different clusters, or survive arbitrary query/schema changes.

### 7.1. Changing the SELECT list

Version 1:

```sql
SELECT course_id, enrolled_at
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

Version 2:

```sql
SELECT course_id, enrolled_at, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

Even with the same partition key, these are **two distinct statements**. A version-1 token must not be fed into version 2. Increment `queryId` inside the cursor, or keep the old endpoint/query active during a transition window if in-flight tokens genuinely must remain valid.

### 7.2. Changing filters or tables

Changing `WHERE enrolled_at >= ?` to another filter, migrating from `enrollments_by_student` to a monthly-bucketed table, or targeting a new index table alters the result set. Old tokens lose their continuation meaning on the new query.

A simple rollout rule:

```text
API-compatible change without altering query identity:
    Keep queryId unchanged, run regression tests.

Change to CQL/filters/table/ordering affecting the result set:
    Bump queryId, decide how to handle old cursors.

Java Driver / Cassandra protocol upgrade:
    Test paging state format and continuation compatibility.
    Provide a clean error path: "cursor expired, restart listing".
```

### 7.3. Schema and data changes

Adding a column to a table does not necessarily invalidate every token immediately at the protocol level. Yet if `SELECT *` shifts the projection, or the app changes mappers/DTO contracts, request semantics have changed. Avoid `SELECT *` in long-lived cursor APIs when only a few columns are needed.

Never take Cassandra still accepting a token as proof that the API contract is unchanged; version according to **your application's query path**.

## 8. Spring Data Cassandra: Slice and CassandraPageRequest

When direct driver token manipulation is unnecessary, Spring Data Cassandra provides **`Slice<T>` and `CassandraPageRequest`** pagination in supported versions.

Example repository signature querying by the full partition key:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface EnrollmentRepository
        extends CassandraRepository<EnrollmentByStudent, StudentEnrollmentKey> {

    Slice<EnrollmentByStudent> findByKey_TenantIdAndKey_StudentId(
            UUID tenantId,
            UUID studentId,
            Pageable pageable);
}
```

With `EnrollmentByStudent` and `StudentEnrollmentKey` mapped cleanly to the table, the method can read slice by slice within the partition. **Verify query derivation, `Pageable`, and `CassandraPageRequest` capabilities on your specific Spring Data Cassandra version.**

Conceptual service flow:

```text
Page 1:
  pageable = CassandraPageRequest/first-page request(pageSize)
  slice = repository.findByKey_TenantIdAndKey_StudentId(T1, S1, pageable)

Page 2 if slice.hasNext():
  pageable = slice.nextPageable() (request carrying paging state)
  slice = repository.findByKey_TenantIdAndKey_StudentId(T1, S1, pageable)
```

This is **sequential pseudo-code**, not a promise that identical constructors/factories exist in every release. API names and `CassandraPageRequest` initialization can vary; check the Javadoc for your exact version before implementing.

### 8.1. Why prefer Slice over Page?

| Return type | Considerations in Cassandra |
|---|---|
| `List<T>` | May materialize the entire result set; provides no token automatically |
| `Slice<T>` | Fits the "is there a next page?" model |
| `Page<T>` | Typically tied to total elements/pages, inviting costly `COUNT`s or mismatched semantics |
| Java Driver `Iterable<Row>` | Can auto-fetch multiple pages if iterated to completion |
| DTO with `nextPageToken` | Ideal for HTTP cursors when the API protects tokens and binds query identity |

Cassandra does not offer a free `COUNT(*)` over large datasets. When the product only needs a "Load more" button, `Slice` matches the underlying system far better than a `Page` requiring total page counts.

### 8.2. Paging state remains bound when using repositories

Wrapping state inside `CassandraPageRequest` does not detach the token from the query. If you fetched a `Slice` using `tenantId=T1, studentId=S1`, the follow-up call must keep **the exact same query and parameters**.

Never take `slice.nextPageable()` from one repository method and pass it to another method returning a different projection or a different student. That is a logic bug even though the Java type `Pageable` looks compatible.

### 8.3. Paging with filtered @Query methods

A `@Query` method filtering by a date window might declare:

```java
@Query("""
    SELECT * FROM learning.enrollments_by_student
    WHERE tenant_id = ?0 AND student_id = ?1
      AND enrolled_at >= ?2 AND enrolled_at < ?3
    """)
Slice<EnrollmentByStudent> findInWindow(
        UUID tenantId, UUID studentId,
        Instant fromInclusive, Instant untilExclusive,
        Pageable pageable);
```

This is a **method inside a repository interface**, not a standalone Java class; import `Query`, `Slice`, `Pageable`, and `Instant` accordingly. Verify **`@Query` syntax combined with paging abstractions** in your deployed Spring Data Cassandra version.

When fetching the next page, all four arguments—`tenantId`, `studentId`, `fromInclusive`, and `untilExclusive`—must stay identical; do not swap only `Pageable`.

## 9. How do CassandraTemplate, CqlTemplate, and CqlSession differ?

In the Spring Data Cassandra module, each abstraction offers a different level of control:

| API | Data access | Continuation management |
|---|---|---|
| `CassandraRepository` | Entities / query methods | Uses `Slice` and Spring Data paging support where applicable |
| `CassandraTemplate` / `CassandraOperations` | `Query`/`Criteria` and entity mapping | Version-dependent paging APIs; check exact contract |
| `CqlTemplate` / `CqlOperations` | Explicit CQL and `RowMapper` | List/callback queries do not automatically produce secure HTTP cursors |
| Java Driver `CqlSession` | `PreparedStatement`/`BoundStatement`, `ResultSet`/`AsyncResultSet` | Direct control over page size and paging state |

For an endpoint needing **authenticated multi-tenant cursor wrapping**, `CqlSession`/Java Driver often gives the cleanest token control. That does not mean you must drop to the driver for every query: repositories/`Slice` keep code concise when your version and product contract fit.

**Never mix two pagination mechanisms in the same flow** without confirming they share the exact same CQL/query identity. For example, a token from a custom driver query is not automatically a valid `Pageable` for a derived repository method.

## 10. Data changing between pages: no automatic snapshot

Paging state advances reads, yet **it does not create an immutable snapshot as of page 1**.

Suppose:

```text
T0: Page 1 returns enrollments A, B, C.
T1: A new enrollment D is written with an enrolled_at newer than A.
T2: Client uses paging state to fetch page 2.
```

Depending on query semantics, clustering order, timestamps, updates/deletes, and Cassandra behavior, later pages may not reflect the exact same "snapshot" seen on page 1. Applications must accept this or design dedicated strategies if strict snapshots are required.

Cases to consider:

- **New inserts** landing ahead of page 1: the client may not see them during the current traversal.
- **Deletes/TTLs** causing rows to disappear while a user paginates.
- **Regular column updates** changing an enrollment's status between two requests.
- **Clustering key changes** effectively writing a row at a new key and deleting the old key, shifting observed order.
- **Reads hitting different replicas** at the same consistency level seeing slightly different sync progress over short intervals.

### 10.1. Do you need a fixed anchor?

If an API must bound the time window being browsed, set an **anchor time** when page 1 starts—for instance `enrolled_at < anchorTime`—and keep that anchor fixed across all subsequent requests.

Still, this only excludes records whose clustering timestamp is newer than the anchor; it **does not create a complete snapshot** when older rows can be updated/deleted, when supplied timestamps differ from ingestion times, or under differing consistency states.

If audit rules require an immutable list, use a separately materialized export/snapshot or store an explicit versioned ID list in a controlled workflow. Paging state alone cannot solve that problem.

### 10.2. Avoid generating new keys on retries

If the application uses a deterministic `enrollment_id` and fixed `enrolled_at` for the same event, write retries stay idempotent. If every retry generates a new UUID or timestamp, logically duplicate rows can pile up inside the partition and appear as duplicates to users.

That is a data/write-path design issue, not a paging state bug. Cursors simply reflect a query over whichever rows exist in Cassandra.

## 11. Changing projections also changes cursor semantics

**Projection** has two common meanings:

1. **CQL projection**: the column list in `SELECT`, e.g., `course_id, enrolled_at`.
2. **Spring Data projection**: an interface/DTO holding a subset of entity properties.

For paging state, keep **the actual CQL query** consistent. Two repository methods that look similar at the business level yet generate different `SELECT` clauses should never share tokens.

### 11.1. Example of two projections

```sql
-- Projection A
SELECT course_id, enrolled_at
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;

-- Projection B
SELECT course_id, enrolled_at, enrollment_status
FROM learning.enrollments_by_student
WHERE tenant_id = ? AND student_id = ?;
```

Never pass A's token to continue B. Even if the rows represent the same IDs, **query identity and returned data contracts are not identical**.

### 11.2. A partial entity is not a full snapshot

If Spring Data reads only a few columns into a DTO or projection, omitted fields are **not equivalent** to `SELECT`ed columns with CQL `NULL` values. An entity assembled from a partial result must never be passed to `save()` as a complete copy without controlling null-write behavior; doing so can clear or overwrite columns you never intended to modify.

Use DTOs for read-only APIs and explicit CQL `UPDATE` statements to modify specific columns. Projections reduce transferred data, yet they do not make queries lacking a partition key efficient.

## 12. Consistency, timeouts, and paging

### 12.1. Consistency does not turn multiple pages into a transaction

`LOCAL_ONE` and `LOCAL_QUORUM` govern replica response counts per replication settings. Keeping consistency fixed across requests helps preserve consistent read semantics, yet **it does not create a multi-page snapshot transaction**.

Nor should you change consistency between requests arbitrarily: observed data behavior can diverge. Define clear execution profiles or policies for each query class.

### 12.2. Timeouts while fetching pages

If page 3 times out:

- Never assume Cassandra has "locked" the dataset across those three pages.
- Never alter CQL or filters to try resuming with the old token.
- If retrying the exact same query and state, use a bounded retry policy suitable for idempotent reads.
- If the driver/token is no longer valid, return a cursor-expired/invalid error instructing the client to restart.
- Never let servers retry infinitely, amplifying load on an already strained cluster.

### 12.3. Page size and load

Too small a page size multiplies network round trips; too large a page size inflates payloads, heap usage, and per-request latency. The sweet spot depends on row width, traffic volume, network, topology, and SLAs.

Measure at least:

- p50/p95/p99 latency per page.
- Rows and bytes returned per page.
- Fetch request count per browsing session.
- Driver timeouts and exceptions.
- Partition sizes, hot keys, and tombstone warnings.
- Token rejections caused by mismatched queries, filters, or tenants.

**Setting `pageSize = 10,000` will not fix an oversized partition or query fan-out.** Tune schema and access paths alongside pagination.

## 13. When should you use clustering-key cursors?

Beyond driver paging state, some APIs adopt **keyset pagination** (*seek pagination*) using the last read key/sort key. The idea is resuming the next page from the next key position within a sorted partition.

Potential benefits:

- Tokens map cleanly to versionable business contracts.
- Decouples tokens from driver-specific paging state formats.
- Fits feeds with stable, deterministic sort keys.

However, Cassandra enforces **strict clustering query rules**:

- The full partition key must be supplied.
- Range predicates on clustering columns must align with CQL ordering and comparison rules.
- With `enrolled_at DESC` and `enrollment_id ASC`, defining "after the last row" requires handling mixed sort directions and duplicate timestamps accurately.
- Avoid naive `enrolled_at` filters that drop rows sharing the same timestamp.
- Concurrent mutations can still alter results between pages.

Do not assume keyset is always simpler or more accurate than paging state. If you adopt it, design and integration-test against the **exact clustering order**.

## 14. Testing paging state against real Cassandra

A unit test mocking `EnrollmentPagingDao.fetchPage` does not prove tokens are generated properly by the driver/Cassandra or usable for subsequent pages. Run integration tests against **real Apache Cassandra** (Testcontainers or a test cluster) with your actual Java Driver and Spring Data versions.

### 14.1. Multi-row fixtures

Seed rows in the same partition:

```sql
INSERT INTO learning.enrollments_by_student
  (tenant_id, student_id, enrolled_at, enrollment_id,
   course_id, enrollment_status)
VALUES
  (11111111-1111-1111-1111-111111111111,
   22222222-2222-2222-2222-222222222222,
   '2026-11-21T09:00:00Z',
   33333333-3333-3333-3333-333333333333,
   44444444-4444-4444-4444-444444444444,
   'ACTIVE');

INSERT INTO learning.enrollments_by_student
  (tenant_id, student_id, enrolled_at, enrollment_id,
   course_id, enrollment_status)
VALUES
  (11111111-1111-1111-1111-111111111111,
   22222222-2222-2222-2222-222222222222,
   '2026-11-20T09:00:00Z',
   55555555-5555-5555-5555-555555555555,
   66666666-6666-6666-6666-666666666666,
   'ACTIVE');

INSERT INTO learning.enrollments_by_student
  (tenant_id, student_id, enrolled_at, enrollment_id,
   course_id, enrollment_status)
VALUES
  (11111111-1111-1111-1111-111111111111,
   22222222-2222-2222-2222-222222222222,
   '2026-11-19T09:00:00Z',
   77777777-7777-7777-7777-777777777777,
   88888888-8888-8888-8888-888888888888,
   'CANCELLED');
```

These are three rows in the same partition, ordered by descending `enrolled_at`. Using `pageSize = 1` in a small test exercises multi-page fetching in environments where the driver/server pages by that target row count.

**In reliable integration tests**, seed more than a few rows and verify continuation against actual behavior rather than assuming every single-row fetch guarantees a token across all setups and versions.

### 14.2. Testing traversal across all pages

Illustrative test/service loop skeleton:

```java
List<EnrollmentItem> all = new ArrayList<>();
String cursor = null;

do {
    EnrollmentPage page = dao.fetchPage(
        tenantId,
        studentId,
        Instant.parse("2026-11-01T00:00:00Z"),
        Instant.parse("2026-12-01T00:00:00Z"),
        1,
        cursor
    );

    all.addAll(page.items());
    cursor = page.nextPagingState();
} while (cursor != null);

// Verify all expected enrollment IDs are present,
// with no duplicates and in exact clustering order.
```

This is an integration test body assuming `dao`, `tenantId`, and `studentId` are initialized; add a loop guard in real tests so a looping token or broken paging logic fails fast instead of hanging.

### 14.3. Minimum test matrix

| Test case | What to verify |
|---|---|
| 0 rows | Empty list and no continuation |
| Fewer than one page | Reads all and terminates |
| Multiple pages | No dropped or duplicated rows on a static dataset |
| Two rows sharing a timestamp | `enrollment_id` breaks ties; order is deterministic |
| Two students in the same tenant | A's cursor cannot be used for B |
| Two tenants | Tokens never cross tenant authorization boundaries |
| Changing `from` or `until` | Wrapper API rejects tokens mismatching filters |
| Changing CQL projection | Distinct query version; never reuses old token |
| Changing page size | API contract enforces consistent rules |
| Single-byte token tampering | Signature/parse validation fails |
| Expired token | Returns actionable cursor-expired error |
| Empty/malformed token | Clean 4xx error rather than unhandled 500 |
| Data inserted between pages | Observed behavior aligns with eventual consistency contract |
| TTL/delete between pages | No snapshot assumptions |
| Driver/Spring Data upgrade | Regression tests for compatibility and stale token handling |
| Small page size on many rows | Does not accidentally auto-fetch the entire table |
| Query on unindexed `status` | Never "fix" with `ALLOW FILTERING` |

Testing against a single Cassandra node verifies CQL, mapping, and paging logic, yet **it does not fully simulate** consistency or replica failures in a multi-node cluster. In multi-DC production deployments, add scenarios matching your real topology and failure modes.

## 15. Typical errors when using paging state

| Symptom | Common cause | How to fix |
|---|---|---|
| Page 2 rejected due to paging state | Token mismatches statement/bind values or malformed format | Rebuild identical query; verify token and `queryId` |
| Page 2 returns old filter's data | Client changed filter while reusing cursor | Compare cursor's filter against request and reject |
| Switched student while sending old token | API cursor not bound to student/tenant | Enforce authorization and scope inside token |
| Repeatedly returns page 1 | Client drops token or server swallows error and resets cursor | Return explicit error; never fall back silently |
| Duplicates/gaps under concurrent writes | Paging does not provide an immutable snapshot | Define contract, time anchor, or business snapshot model |
| Reading `ResultSet` consumes huge RAM | Iterator auto-fetched all subsequent pages | Read only available rows in the current page; bound query |
| `LIMIT 20` prevents a second page | `LIMIT` capped the whole query | Distinguish limit from page size |
| `rows.size() == pageSize` misreports `hasNext` | Guessing continuation from row count | Rely on paging state / `Slice.hasNext()` |
| `Page<T>` slow due to counting | Total page count is expensive in Cassandra | Prefer `Slice`/cursors when totals aren't needed |
| Query changes after deploy; old tokens fail | Query identity, schema, or driver changed | Version cursors and return cursor-expired |
| Tampered token still accepted | Payload lacks signature/verification | Use HMAC/AEAD or server-side token store |
| Raw tokens accidentally logged | Overly verbose logging | Redact or skip logging tokens; trace by `queryId` |
| Query has page size yet remains slow | Large/hot partition, tombstones, consistency | Inspect metrics; consider bucketing/retention |
| Different `@Query` method accepts same token | `SELECT`/`WHERE` clauses differ | Never share page requests across distinct queries |

### Diagnostic workflow

1. Check **request identity**: tenant, student, filters, page size, caller.
2. Check **`queryId`/version** and current CQL template.
3. Check **bound values** (without logging raw sensitive values).
4. Verify the token came from the **exact same statement** and has not expired.
5. Check Java Driver/Spring Data versions and paging path.
6. Inspect Cassandra schema, primary key, and clustering order.
7. Monitor row counts, paging metrics, timeouts, tombstones, and replica load.
8. Write a reproducing integration test with multiple partitions and multiple pages.

Avoid "quick fixes" like bypassing cursor validation, concatenating input into CQL, or raising timeouts indefinitely.

## 16. Practice exercises

Cassandra table:

```sql
CREATE TABLE learning.progress_by_student (
    tenant_id uuid,
    student_id uuid,
    course_id uuid,
    completed_lessons int,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, student_id), course_id)
);
```

API reading progress page by page:

```text
GET /tenants/{tenantId}/students/{studentId}/progress?pageSize=25&cursor=...
```

Answer:

1. What is the table's partition key? Why does the API need both `tenantId` and `studentId`?
2. Does `pageSize=25` mean CQL `LIMIT 25`?
3. Why shouldn't you infer a next page exists when `rows.size() == 25`?
4. If the next-page request switches `studentId`, can you reuse the token?
5. If you add `updated_at >= from` without an index or suitable access path, does paging state make the query efficient?
6. Why shouldn't `SELECT course_id, completed_lessons` and `SELECT *` share paging states?
7. If an API exposes raw driver state over HTTP, what multi-tenant risks must be addressed?
8. Distinguish signing a token with HMAC from encrypting token contents.
9. With the Java Driver, when do you use `getAvailableWithoutFetching()`?
10. What happens if code iterates `for (Row row : resultSet)` to completion in an endpoint meant to return only one page?
11. What need does `Slice<T>` solve that `Page<T>` can make expensive?
12. If data is deleted between two requests, does paging state guarantee a snapshot?
13. If you change a CQL query after deploy, how should old cursors be handled?
14. Why must API-layer tokens carry an expiration time and query version?
15. When should you consider keyset pagination instead of driver paging state?
16. What test proves no rows are lost or duplicated on a static dataset?
17. Even when using `LOCAL_QUORUM`, why does that still not create a multi-page snapshot?
18. Why aren't updates across two denormalized tables solved merely by changing page size?

**Hints:** the partition key is `(tenant_id, student_id)`. Page size is the rows fetched per page, whereas `LIMIT` caps total results. A cursor is valid only within **the same CQL, bound values/filters, and permissions**. Paging state creates neither an offset nor a snapshot. For multi-tenant HTTP APIs, use verified, expiring cursors bound to a query version. `Slice` fits "Load more" buttons; static datasets need multi-page integration tests verifying zero missing or duplicate IDs.

## 17. Pre-deployment checklist

- [ ] Queries use a valid partition key and clustering restrictions.
- [ ] Clearly distinguished page size, `LIMIT`, paging state, and `OFFSET`.
- [ ] Identical CQL statement and bound values used when fetching subsequent pages.
- [ ] Cursor is reset whenever filters or ordering change.
- [ ] Never reuses paging state across two different repositories or query templates.
- [ ] Cursor binds user, tenant, student, and access permissions.
- [ ] Token is signed/authenticated (or stored server-side) with an expiration.
- [ ] Includes `queryId`/version to handle schema or query upgrades.
- [ ] Does not log raw paging state or payloads containing sensitive data.
- [ ] Relies on actual continuation flags rather than `rows.size()==pageSize`.
- [ ] Never iterates through an entire `ResultSet` when the API only wants one page.
- [ ] With Spring Data, verified `Slice`/`CassandraPageRequest` on the exact version.
- [ ] With direct driver usage, tested `PagingState` and `BoundStatement`.
- [ ] Avoids demanding free total page counts/`COUNT` over large tables.
- [ ] Has explicit error handling for invalid, expired, or version-mismatched tokens.
- [ ] Defined how the API handles concurrent inserts, updates, and deletes.
- [ ] Tracks latency, page fetch counts, timeouts, and hot partitions.
- [ ] Real Cassandra integration tests cover multiple partitions and multiple pages.

## 18. Key takeaways

**Paging state is continuation metadata for a specific Cassandra query, not an independent page number.** To fetch the next page, keep **the same statement, same bound parameters, same predicates, and same query contract**. If the user changes filters, changes the target entity, or an API deployment changes the CQL, start a fresh query or reject the old cursor.

**Page size differs from `LIMIT`, and both differ from `OFFSET`.** A synchronous `ResultSet` can auto-fetch subsequent pages if iterated to the end; Spring Data `Slice` and Java Driver `PagingState` express continuation far more accurately than guessing from list size.

**Pagination does not create an immutable snapshot or an authorization layer.** In production, bind cursors to tenant/user, version queries, bound sizes and lifetimes, and run integration tests against real Cassandra. Correctness still begins with **query-driven table design, partition keys, clustering, consistency, and performance control**.

### References

- [Apache Cassandra Java Driver 4 — Paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Apache Cassandra Java Driver 4 — PagingState API](https://docs.datastax.com/en/latest-java-driver-api/com/datastax/oss/driver/api/core/cql/PagingState.html)
- [Spring Data Cassandra — Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra — CassandraPageRequest API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/query/CassandraPageRequest.html)
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/repositories.html)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
