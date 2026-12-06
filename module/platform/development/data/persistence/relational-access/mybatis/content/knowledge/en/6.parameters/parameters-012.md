# Setting Limits and Normalizing Parameters Before Calling the Mapper

## Lesson Objectives

A SQL statement using `#{...}` properly can still receive a list of hundreds of thousands of IDs, an oversized page size, or filters with ambiguous meaning. Parameter binding keeps values in the role of data; it does not replace authorization checks, resource limits, or business decisions.

This lesson belongs to the **Parameters** chapter of the **MYBATIS** module. Its goal is preparing bounded, semantically consistent inputs before passing them to a Mapper so deliberate SQL authoring, parameter/result mapping, transactions, caching, batching, and Spring Boot integration rest on a solid foundation.

After this lesson, you will be able to:

- Distinguish validation, normalization, default values, and authorization.
- Set bounds on pagination, strings, collections, and value ranges.
- Build a stable parameter object instead of passing raw requests directly to Mappers.
- Avoid using normalization to silently alter data or query scope.
- Coordinate Java-side checks with dynamic SQL, binding, and database constraints.
- Test both rejection paths and the resulting SQL and data after normalization.

## 1. Mappers Should Receive an Already-Interpreted Request

A request often contains raw values:

```text
keyword = "  An  "
page = null
pageSize = 20
ids = [19, 11, 19]
sort = "newest"
```

The application must decide upfront:

- Is leading/trailing whitespace on the keyword meaningful?
- Does a missing `page` mean page zero or an error?
- Should duplicate IDs be preserved?
- Does an empty ID list mean select nothing or skip the filter?
- Is `sort` a named choice or arbitrary SQL text?
- Does the tenant come from the request or from an authenticated access context?

Passing raw requests straight into XML makes `<if>`, `<choose>`, and `<foreach>` tags a dumping ground for scattered, hard-to-test decisions.

```mermaid
flowchart TD
    A[Request or raw input] --> B[Validate size and shape]
    B --> C[Normalize per contract]
    C --> D[Validate value domain and bounds]
    X[Authenticated permission context] --> E[Query parameter object]
    D --> E
    E --> F[Mapper with explicit parameter names]
    F --> G[Dynamic SQL and JDBC binding]
    G --> H[Database constraints and execution]
```

The exact order may vary by data type. What matters is not running expensive processing on unbounded inputs before checking sizes at the end.

## 2. Four Responsibilities to Separate Clearly

| Responsibility | Example | Question Answered |
|---|---|---|
| Validation | ID must be positive, `pageSize` within bounds | Is the value permitted? |
| Normalization | Trim leading/trailing keyword whitespace per policy | Are two equivalent representations brought to a single form? |
| Default values | Missing `page` defaults to `0` | When omitted, which value does the application choose? |
| Authorization / Scope | Tenant comes from authenticated context | Which data is the caller allowed to read or modify? |

`@Param` performs none of the steps in this table automatically. It names parameters for MyBatis.

Likewise, `parameterType`, `javaType`, `jdbcType`, and `TypeHandler` define how types are accessed or converted. They do not automatically enforce collection size limits, tenant authorization, or valid business state transitions.

## 3. Write the Limit Contract Before Writing Code

Suppose a customer search screen has the following rules:

| Parameter | Illustrative Contract |
|---|---|
| Tenant | Required; obtained from an authorized context |
| Keyword | `null` or whitespace-only means no filter; if present, length `2..80` code points |
| Raw keyword input | At most `256` UTF-16 code units before normalization |
| ID list | `null` skips the ID filter; empty selects zero rows |
| Raw ID list size | At most `200` elements before deduplication |
| ID element | Non-null, must be positive; deduplicated per search contract |
| Page | Zero-based; defaults to `0`; max `10,000` |
| Page size | Defaults to `20`; from `1` to `100` |
| Offset | Computed as `long`, max `100,000` |
| Sort | Only `newest` or `id` accepted; defaults to `newest` |

These numbers are examples illustrating a concrete contract. Real limits must fit the feature, data volume, driver, database engine, and operational capacity.

Do not pick a huge limit just because the Java API uses a large numeric type. `pageSize` being an `int` does not mean a query may fetch billions of rows.

### Reject or Clamp to Bounds?

For `pageSize = 500`, an API can either clamp it to `100` or return an error. Choose one policy and document it clearly.

In this lesson, out-of-bounds values are rejected. The application does not silently change `500` into `100`, avoiding leading the caller to believe they received a full page of their requested size.

If a product intentionally chooses clamping, the response should report the effective size and keep pagination contracts consistent.

## 4. Bound Pagination Before Computing Offset

Problematic pattern:

```java
int offset = page * pageSize;
```

Multiplication can overflow `int` even before assigning to a wider variable:

```java
long offset = page * pageSize;
```

The second line still multiplies as `int` if both operands are `int`.

A clearer way:

```java
long offset = Math.multiplyExact((long) page, (long) pageSize);
```

You must still check that `offset` falls within the permitted bound. Do not stop merely at preventing arithmetic overflow.

### Deep Offsets Can Still Be Expensive

Even when returning only 20 rows, a query at a large offset may still have to scan through lots of preceding data. Limiting offset is a resource-control measure, not just overflow prevention.

For large datasets, consider keyset pagination with a stable ordering. Continuation tokens or keys must likewise be validated and tied to the matching filters and access scope.

`RowBounds` does not automatically mean SQL is rewritten into efficient database pagination. Always verify the application's actual pagination mechanism.

## 5. Bounded, Policy-Driven String Normalization

### 5.1. Raw Bound First, Content Bound Second

A sound flow for keywords:

```text
Check raw string size
    → trim leading/trailing whitespace per policy
    → decide what an empty string means
    → check content length
    → construct search value
```

The raw bound prevents processing a massive string only to end up with a single character. Still, service-layer checks do not replace request-size limits at the ingress layer; the data may already have been loaded into memory before the service is invoked.

### 5.2. Distinguish Java Length, Characters, and Bytes

`String.length()` counts UTF-16 code units. A character outside the BMP can occupy two units. `codePointCount` counts Unicode code points, which still is not identical to user-perceived grapheme clusters.

Database column limits may be defined in characters, bytes, or type-specific rules. When writing into a length-bounded column, align rules with the target database engine.

This lesson uses a raw bound in UTF-16 units and a content bound in code points. Both bounds are named explicitly to avoid confusion.

### 5.3. Do Not Normalize Every String the Same Way

- Search keywords may have leading/trailing whitespace stripped.
- Identifiers may be case-sensitive per business rules.
- Emails need a consistent policy across search, writes, and uniqueness constraints.
- Passwords, tokens, or signatures must not be trimmed or case-folded automatically.
- Unicode normalization must be a deliberate decision, never a blind default for every field.

If changing case on a technical key, account for locale and database collation rules. Lowercasing alone does not guarantee all Unicode forms become equivalent.

## 6. LIKE: Safe Binding Alone Does Not Define Search Semantics

Suppose the product requires literal substring search. A user typing `%` does not mean they are asking for a wildcard matching every string.

You can choose an escape character `!`:

```java
String pattern = "%" + keyword
    .replace("!", "!!")
    .replace("%", "!%")
    .replace("_", "!_") + "%";
```

Matching PostgreSQL SQL:

```sql
email LIKE ? ESCAPE '!'
```

Escaping order matters: escape `!` itself before prefixing `%` and `_` with it.

If the input is `ab%cd`, the pattern has wildcards added by the application at both ends, while the inner `%` is matched as a literal character.

This is search-semantics normalization, distinct from SQL injection prevention. Still bind the pattern via `#{keywordPattern}` rather than splicing it into SQL text.

Escape syntax and collation behavior must be tested against the target database. Searches like `%...%` can be expensive; length limits alone do not make leading-wildcard queries use standard indexes efficiently.

## 7. Collections: Bound Before Deduplicating or Chunking

For an ID list, decide:

1. Is a `null` collection permitted?
2. What does an empty list mean?
3. What is the maximum raw size?
4. Are `null`, zero, or negative elements valid?
5. Are duplicate elements and input order preserved?

### Check Raw Size Before Deduplicating

A request sending the same ID 500,000 times must not bypass a limit of 200 just because a `Set` collapses it down to one element. Raw input size still imposes parsing and processing overhead.

After checking the bound, you can deduplicate with `LinkedHashSet` if business logic only needs a set of IDs and wants stable iteration order. That order does not automatically control SQL result order; an `ORDER BY` or explicit sorting step is still required.

### Create an Input Snapshot

Copying the collection prevents the caller from mutating the list after validation yet before or while MyBatis builds SQL. When elements are mutable objects, a shallow copy does not freeze element state.

### Do Not Use Chunking to Bypass All Limits

Splitting one million IDs into small batches only works around per-statement parameter limits, not total resource cost. Bound total request size, chunk count, and processing time, and design transaction/response semantics for partial completion.

## 8. Sort and SQL Structural Parts Must Be Controlled Choices

Data values and SQL identifiers use different mechanisms:

```xml
WHERE tenant_id = #{tenantId}
```

binds a value. Meanwhile:

```xml
ORDER BY ${sort}
```

splices text into SQL syntax. Never pass a raw request `sort` string straight into `${...}`.

In this lesson, Java produces only one of the two keys `NEWEST` or `ID_ASC`, and XML picks fixed branches:

```xml
<choose>
    <when test="q.sortKey == 'NEWEST'">
        ORDER BY created_at DESC, id DESC
    </when>
    <otherwise>
        ORDER BY id ASC
    </otherwise>
</choose>
```

This keeps column names and sort directions inside developer-controlled SQL. The `id` column provides a tie-breaker for records sharing the same timestamp; the schema should clarify semantics and nullability of `created_at`.

When adding a sort option, update the input contract, normalization, SQL branches, and matching tests together.

## 9. End-to-End Example: From Request to Query Object

This example uses Java 17+ for the input record. The classes below belong to package `example`; the record holds raw request data, while the normalized query is a separate object.

### 9.1. Raw Request

```java
package example;

import java.util.List;

public record CustomerSearchRequest(
    String keyword,
    List<Long> ids,
    Integer page,
    Integer pageSize,
    String sort
) {}
```

A record does not make the `List` inside it immutable and does not validate contracts on its own. Do not pass this record straight into the Mapper merely because record fields cannot be reassigned.

### 9.2. Normalized Query Object

```java
package example;

import java.util.List;

public final class CustomerQuery {
    private final long tenantId;
    private final String keywordPattern;
    private final List<Long> ids;
    private final int limit;
    private final long offset;
    private final String sortKey;

    CustomerQuery(long tenantId, String keywordPattern, List<Long> ids,
                  int limit, long offset, String sortKey) {
        this.tenantId = tenantId;
        this.keywordPattern = keywordPattern;
        this.ids = ids;
        this.limit = limit;
        this.offset = offset;
        this.sortKey = sortKey;
    }

    public long getTenantId() { return tenantId; }
    public String getKeywordPattern() { return keywordPattern; }
    public List<Long> getIds() { return ids; }
    public int getLimit() { return limit; }
    public long getOffset() { return offset; }
    public String getSortKey() { return sortKey; }
}
```

Package-private constructor centralizes query creation inside the normalizer per the example's convention. This is not an absolute security boundary; components in the same package must still respect the contract.

### 9.3. Normalizer and Validator

```java
package example;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;

public final class CustomerQueryNormalizer {
    private static final int MAX_RAW_KEYWORD_UNITS = 256;
    private static final int MAX_KEYWORD_POINTS = 80;
    private static final int MAX_RAW_IDS = 200;
    private static final int MAX_PAGE = 10_000;
    private static final int MAX_PAGE_SIZE = 100;
    private static final long MAX_OFFSET = 100_000L;

    private CustomerQueryNormalizer() {}

    public static CustomerQuery normalize(long authorizedTenantId,
                                          CustomerSearchRequest request) {
        if (authorizedTenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenant");
        }
        if (request == null) {
            throw new IllegalArgumentException("Missing search request");
        }

        int page = request.page() == null ? 0 : request.page();
        int pageSize = request.pageSize() == null ? 20 : request.pageSize();
        if (page < 0 || page > MAX_PAGE) {
            throw new IllegalArgumentException("Page out of range");
        }
        if (pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("Page size out of range");
        }
        long offset = Math.multiplyExact((long) page, (long) pageSize);
        if (offset > MAX_OFFSET) {
            throw new IllegalArgumentException("Offset exceeds search limit");
        }

        String pattern = normalizeKeyword(request.keyword());
        List<Long> ids = normalizeIds(request.ids());
        String sortKey = normalizeSort(request.sort());

        return new CustomerQuery(
            authorizedTenantId, pattern, ids, pageSize, offset, sortKey
        );
    }

    private static String normalizeKeyword(String raw) {
        if (raw == null) {
            return null;
        }
        if (raw.length() > MAX_RAW_KEYWORD_UNITS) {
            throw new IllegalArgumentException("Raw keyword too long");
        }
        String keyword = raw.strip();
        if (keyword.isEmpty()) {
            return null;
        }
        int points = keyword.codePointCount(0, keyword.length());
        if (points < 2 || points > MAX_KEYWORD_POINTS) {
            throw new IllegalArgumentException("Invalid keyword length");
        }
        return "%" + keyword.replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_") + "%";
    }

    private static List<Long> normalizeIds(List<Long> raw) {
        if (raw == null) {
            return null;
        }
        if (raw.size() > MAX_RAW_IDS) {
            throw new IllegalArgumentException("Too many IDs in request");
        }
        List<Long> snapshot = new ArrayList<>(raw);
        LinkedHashSet<Long> unique = new LinkedHashSet<>();
        for (Long id : snapshot) {
            if (id == null || id <= 0) {
                throw new IllegalArgumentException("ID must be positive");
            }
            unique.add(id);
        }
        return Collections.unmodifiableList(new ArrayList<>(unique));
    }

    private static String normalizeSort(String raw) {
        if (raw == null) {
            return "NEWEST";
        }
        if (raw.length() > 32) {
            throw new IllegalArgumentException("Invalid sort");
        }
        return switch (raw.strip()) {
            case "newest" -> "NEWEST";
            case "id" -> "ID_ASC";
            default -> throw new IllegalArgumentException("Unsupported sort");
        };
    }
}
```

In this example, an empty `sort` is an error, whereas a `null` `sort` gets the default. A whitespace-only keyword is treated as no filter. These behaviors differ because the contract defines them separately, not because one generic `trim` helper decides for all fields.

The normalizer is called once on the raw request. Do not feed an already-escaped `keywordPattern` back into `normalizeKeyword`; doing so would double-escape it and change the search meaning.

## 10. Mapper Only Accepts the Normalized Query

### 10.1. Interface

```java
package example;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerRow> search(@Param("q") CustomerQuery query);
}
```

Assume `CustomerRow` is a JavaBean with suitable getters/setters for `id`, `email`, and `createdAt`. The example uses PostgreSQL, with a table containing `id`, `tenant_id`, `email`, and `created_at`; choose the Java date/time type to match the schema.

### 10.2. XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerRowMap" type="example.CustomerRow">
        <id property="id" column="id"/>
        <result property="email" column="email"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <select id="search" resultMap="customerRowMap">
        SELECT id, email, created_at
        FROM customers
        WHERE tenant_id = #{q.tenantId}
        <if test="q.keywordPattern != null">
            AND email LIKE #{q.keywordPattern} ESCAPE '!'
        </if>
        <choose>
            <when test="q.ids != null and q.ids.size() > 0">
                AND id IN
                <foreach collection="q.ids" item="id"
                         open="(" separator="," close=")">
                    #{id}
                </foreach>
            </when>
            <when test="q.ids != null">
                AND 1 = 0
            </when>
        </choose>
        <choose>
            <when test="q.sortKey == 'NEWEST'">
                ORDER BY created_at DESC, id DESC
            </when>
            <otherwise>
                ORDER BY id ASC
            </otherwise>
        </choose>
        LIMIT #{q.limit} OFFSET #{q.offset}
    </select>
</mapper>
```

The SQL keeps the tenant condition outside optional branches. A `null` collection omits the ID filter per contract; an empty collection emits a non-matching condition.

Limit and offset are bound as values using this example's PostgreSQL syntax. Do not assume all database engines share the same pagination syntax or parameter-binding support.

### 10.3. Calling from the Service

```java
CustomerQuery query = CustomerQueryNormalizer.normalize(
    authorizedTenantId,
    request
);

try (SqlSession session = factory.openSession()) {
    List<CustomerRow> rows = session.getMapper(CustomerMapper.class)
        .search(query);
    // Map rows into the application result per service contract.
}
```

This snippet assumes `factory` is configured, the Mapper is registered, and tenant permission has been verified. In Spring Boot, use the Mapper with integration-managed session/transaction lifecycles instead of opening sessions manually as in the plain MyBatis example.

## 11. Other Data Domains Also Need Bounded Normalization

### 11.1. Date and Time Ranges

A search range must specify:

- Whether an open start or end is permitted.
- Whether it uses calendar dates or absolute instants.
- Which time zone converts user-supplied dates.
- Whether the start is inclusive and the end is exclusive.
- Maximum range span.

Example with calendar dates:

```java
if (from == null || until == null || !from.isBefore(until)) {
    throw new IllegalArgumentException("Invalid date range");
}
long days = java.time.temporal.ChronoUnit.DAYS.between(from, until);
if (days > 90) {
    throw new IllegalArgumentException("Date range too long");
}
```

Here `from` and `until` are `LocalDate`, forming a `[from, until)` interval. Corresponding SQL uses `>=` for the start and `<` for the end. In XML, `<` must be escaped as `&lt;` or wrapped in an appropriate `CDATA` block.

Do not assume adding a fixed 24 hours always equals the next calendar day across all time zones. Pick types and conversions matching the field's semantics.

### 11.2. Money and Decimals

For `BigDecimal`, define value bounds, precision, scale, and rounding policy. Do not silently truncate fractional digits if business rules require rejecting excess precision.

For instance, `setScale(2, RoundingMode.UNNECESSARY)` enforces that no fractional digits beyond scale 2 are discarded; where rounding is intended, pick the concrete business rounding mode.

`DECIMAL`/`NUMERIC` column types and database constraints must still align. `TypeHandler` does not decide monetary limits or rounding rules for the application.

### 11.3. Statuses and Choice Codes

Use enums or allowlists to represent valid statuses. However, a type-valid enum value is not necessarily a permitted target state at the current workflow step.

For example, `CANCELLED` being a valid enum does not prove an order in transit may be cancelled. Validate state transitions, typically combining conditional `UPDATE` predicates and affected row counts to handle concurrency.

## 12. Java Checks Coordinate with SQL and Schema

| Layer | Responsibility in This Example |
|---|---|
| Request ingress layer | Request size limits, type parsing, basic formatting |
| Service / normalizer | Page, string, ID bounds; normalization; defaults; attaching authorized scope |
| Mapper | Accessing right parameter names, building contract SQL, binding values |
| Database / schema | Column types, `NOT NULL`, `UNIQUE`, foreign keys, and constraints |
| Operations | Timeouts, pool limits, resource and query monitoring |

Do not drop `UNIQUE` constraints just because the service checks for duplicates. Concurrent writes can still pass a read-check simultaneously.

Do not omit SQL scope checks just because an ID was validated earlier. Data can change between operations, and access scope must be enforced along the required execution path.

Do not rely on query timeouts as your only input bound. An expensive query running up until timeout can still degrade other work.

For set-based writes, reject empty sets or emit an explicit non-matching condition. Never let an `<if>` branch drop the ID predicate and turn the operation into a tenant-wide update.

## 13. Normalization and Caching Must Share Query Semantics

Two requests differing only in whitespace can be collapsed into the same query when the contract treats them as equivalent. This makes search conditions consistent, though it does not guarantee cache hits on its own.

If the application maintains its own cache, derive the cache key from the normalized parameters along with the required access scope. Never build a cache key from the keyword alone while omitting tenant or filter choices.

In MyBatis, SQL and bound values participate in cache keys as configured. Do not mutate a query object after it has been used to build SQL or derived structures expecting everything to re-sync automatically.

Snapshots and unmodifiable collections stabilize state within a single call. They do not replace cache invalidation policies or guarantee fresh data across external writers.

## 14. Input Errors Should Be Reported Clearly with Bounded Logging

Appropriate error messages:

```text
pageSize must be within the allowed range
ID list exceeds maximum element count
Unsupported sort
Date range exceeds search limit
```

Do not embed a megabyte-long keyword or an entire ID list into error messages. Log the field name, violation type, size, and an appropriate correlation ID instead.

Distinguish input errors from execution failures:

```text
pageSize = -1 → reject before Mapper

Database timeout → execution failure; must not be turned into "no results"
```

If normalization modifies an input per product policy, reflect the effective values (such as actual page size) in the response. Do not force callers to guess why the returned count differs from what they asked for.

## 15. Testing Limits and Normalization

Useful unit tests for the normalizer:

| Scenario | Expected Outcome per Example |
|---|---|
| Missing request | Throws error |
| `null` `page`/`pageSize` | Defaults to `0` and `20` |
| Negative `page` or `pageSize` `0` | Throws error before Mapper |
| `pageSize` `100` vs. `101` | Boundary passes; over-limit rejected |
| `offset` exceeds limit even with valid `page` | Throws error |
| `null` or whitespace-only keyword | `null` pattern |
| Single code-point keyword | Throws error |
| Keyword with `%`, `_`, `!` | Escaped per literal `LIKE` policy |
| Keyword too long before trimming | Rejected before further processing |
| `null` List vs. empty List | Preserves both distinct meanings |
| List containing `null`, `0`, or negative ID | Throws error |
| List with duplicate IDs | Deduplicated preserving iteration order |
| Raw list too large even with one repeated ID | Still rejected by raw limit |
| Caller mutates List after `normalize` | Query retains original snapshotted IDs |
| `sort` outside allowed set | Throws error |

Follow with Mapper integration tests:

- Query with empty IDs does not fetch the whole tenant.
- Another tenant's data never appears even if its IDs are passed in input.
- Escaped pattern matches literal `%`/`_` per contract.
- Ordering and pagination remain stable on test data, including tied timestamps.
- SQL emits the expected dynamic branches and parameter count.
- Practical limits work within driver/database limits.

Mocking the Mapper proves invalid input is rejected before the call. It does not prove `ESCAPE`, `LIMIT`/`OFFSET`, result mapping, or tenant conditions work properly at runtime.

Once functional checks pass, do not use every boundary case as an excuse to run heavy load queries in shared environments. Performance testing requires its own plan and dataset.

## 16. Self-Check

1. Why does `#{...}` not stop an oversized `pageSize` from consuming excessive resources?
2. Why might checking `List` size only after deduplication let an oversized input slip through?
3. Does `long offset = page * pageSize` always prevent arithmetic overflow?
4. Is escaping `%` and `_` in `LIKE` the same thing as preventing SQL injection?
5. Why should you not trim every field, including passwords and tokens?
6. Should a `tenantId` from a request be considered authorized simply because it is positive?
7. Does an immutable query automatically make caches always accurate and data always fresh?

### Suggested Answers

1. Binding keeps the value as data; it does not enforce row limits or query cost.
2. Input can be huge while repeating one value; reception and processing costs still occur before deduplication.
3. No. If both operands are `int`, multiplication can overflow before assignment. Cast first and enforce bounds.
4. No. `LIKE` escaping controls whether wildcards act as data or pattern operators; SQL binding controls how values enter the statement. Both are needed for their own purposes.
5. Fields have different semantics; trimming or case-folding can corrupt values that must be preserved verbatim.
6. No. Range validation does not replace authentication and data-scope authorization.
7. No. It only stabilizes inputs; cache keys, invalidation mechanisms, and data sources still require dedicated design.

A well-designed Mapper should receive parameters with clear bounds, types, and semantics. Normalizing per contract, attaching authorized scope, and keeping SQL binding consistent make read/write operations predictable, diagnosable, and testable before expanding to caching, batching, or query tuning.