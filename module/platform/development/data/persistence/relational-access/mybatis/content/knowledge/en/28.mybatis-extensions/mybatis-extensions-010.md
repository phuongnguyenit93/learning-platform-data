# Distinguishing Custom Plugins from Third-Party Pagination Utilities

A custom-written plugin and a MyBatis pagination library are not two completely separate mechanisms. A pagination library may use MyBatis's own interceptor mechanism to rewrite SQL, add count queries, or manage page metadata. The crucial difference lies in **the scope of responsibility, usage contract, and how much work the development team must maintain**.

In a Java application explicitly writing SQL with MyBatis, having an interceptor should not be mistaken for having a complete pagination solution. Rewriting a query to `... LIMIT ...` only solves part of the problem. You must also define result ordering, total counting, compatibility with dynamic SQL, caching, relationship mapping, dialects, and the lifecycle of pagination context.

## 1. Starting from Three Distinct Concepts

### 1.1. A MyBatis Plugin Is an Extension Mechanism

A class implementing `Interceptor` can intercept selected methods on `Executor`, `StatementHandler`, `ParameterHandler`, or `ResultSetHandler`. Plugins can measure timing, observe parameters, enforce a rule, or alter processing.

A plugin has no built-in pagination semantics. You must define what it does and how.

```text
Custom plugin
    |
    +-- Choose interception point
    +-- Read or modify call
    +-- Forward along processing chain
    +-- Take responsibility for added behavior
```

An interceptor that merely logs `Executor.query` duration is still a plugin, yet has no pagination capability.

### 1.2. A Pagination Utility Is a Solution to a Specific Problem

Pagination utilities typically provide components such as:

- An API accepting page number, page size, or offset.
- Logic to generate paginated SQL tailored to the database management system.
- A mechanism to query total result counts or optionally skip counting.
- A result object holding items and page metadata.
- Integration rules with mapper calls, executors, and MyBatis configuration.

PageHelper and pagination features in MyBatis-Plus are examples of this approach. Each has its own API and integration model; never assume class names, activation mechanics, or behavior of one library serve as the contract of another. Settings, dialects, and support limits must be checked against the exact version chosen by your project.

### 1.3. Directly Written Paginated SQL Is a Separate Option

You can also write explicit paginated SQL in a mapper without any pagination plugin:

```sql
SELECT id, display_name, created_at
FROM app_user
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ? OFFSET ?
```

This example uses `LIMIT ... OFFSET ...` syntax for a dialect that supports it. For other database systems, use the appropriate syntax.

Thus, the real choice is not only “write a plugin” or “add a library”. If there are only a few specialized queries, explicit SQL can be simpler than either.

## 2. Comparing by Areas of Responsibility

| Aspect | Custom pagination plugin | Third-party pagination utility |
|---|---|---|
| Extension mechanism | Team selects and implements interceptor | Library may package interceptors and supporting components |
| Page request API | Team designs it | Follows library contract or application adapter |
| Dialects | Self-supported and tested | Depends on list and configuration provided by library |
| Total count SQL | Hand-written or self-transformed SQL | May support auto-generation, customization, or skipping count |
| Dynamic SQL and parameter mapping | Team preserves them | Library handles within supported scope; still needs testing |
| Cache | Team ensures page queries have proper cache identity | Must verify against real cache configuration and integration version |
| Complex SQL | Team must understand and handle each shape | Not automatically right for every query and every dialect |
| Bugs and MyBatis upgrades | Team investigates, fixes, and maintains | Track compatibility, patches, and library changes |
| Control | Can be tailored closely to the system | Depends on extension points exposed by the library |
| Long-term cost | Development and maintenance stay with team | Carries integration, testing, upgrade, and external dependency costs |

A library reduces infrastructure boilerplate, yet does not replace understanding query semantics. A custom plugin grants finer control, yet does not make SQL and cache problems disappear.

## 3. Complete Pagination Needs a Clear Contract

Before picking a tool, answer:

1. Is the input a page number or an offset? Are page numbers 0-based or 1-based?
2. What is the maximum page size? Are invalid values rejected or normalized?
3. Are total item count and total page count mandatory?
4. Does requesting past the last page return an empty list or clamp to another page?
5. Which sort orders are permitted, and are they deterministic?
6. Is the paginated unit an SQL row or a mapped business object?
7. Does the result require snapshot consistency between the count query and the data query?

Example contract:

```text
pageNumber: 1-based
pageSize: from 1 to 100
sort: accepts only predefined choices
needTotal: determined by API
past last page: return empty list
result unit: one user
```

This contract lives at the application layer. Libraries or plugins are merely ways to implement it. Letting each mapper interpret rules differently will expose behavioral differences in the API if you ever switch libraries.

## 4. `RowBounds` Does Not Mean Database-Side Pagination

MyBatis includes `RowBounds` with offset and limit. However, passing `RowBounds` into a mapper call does not automatically ensure the SQL is rewritten so the database returns only one page.

In standard result handling, MyBatis may use `RowBounds` to skip and limit rows at the reading/mapping layer. Actual cost still depends on the driver and fetch mechanics. Never assume `RowBounds(100000, 20)` equals database-optimized SQL.

A pagination plugin may choose to translate `RowBounds` into paginated SQL, yet that is behavior of the plugin rather than the default meaning in every MyBatis configuration. Another library may require its own API or page object.

```text
RowBounds provided
    |
    +-- No matching SQL rewrite mechanism
    |       --> Sliced in the result processing path
    |
    +-- Plugin supporting that contract
            --> Can translate into SQL pagination
```

When evaluating a solution, inspect the actual executed SQL and rows processed. Do not check only whether the returned Java list happens to contain 20 elements.

## 5. Why Appending `LIMIT` Alone Is Insufficient

A common initial idea is intercepting `StatementHandler.prepare`, reading `BoundSql.getSql()`, and appending a limit clause. That may work for one simple query, yet leaves these questions unanswered:

- Does the SQL already contain pagination?
- What is valid syntax when `FOR UPDATE`, CTEs, `UNION`, comments, or statement terminators are present?
- Does the dialect support parameter binding in that pagination position?
- If adding `?` placeholders, who updates `ParameterMapping` and its values?
- Are additional parameters from `<foreach>` or `<bind>` preserved?
- Was the cache key already created before SQL was modified?
- Is `RowBounds` still applied afterward or already converted into an SQL limit?
- Will another plugin further alter SQL downstream?

Mutating only the SQL string without syncing everything else can break bindings, return wrong pages, or trigger errors only on certain dynamic SQL branches.

Specifically, never mutate a shared `MappedStatement` object with per-request data. Multiple sessions and threads can share that configuration. Extensions must separate shared metadata from per-execution state.

## 6. Cache Is Part of Correctness

These two requests differ in results:

```text
Filter A, page 1, size 20
Filter A, page 2, size 20
```

If SQL or page metadata changes after the cache key has been calculated without proper handling, two executions risk sharing the same cache identity for different datasets.

There is no simplistic rule that “modifying SQL on interface X is always wrong” or “a library is always right”. You must understand the order of `BoundSql` creation, cache key creation, and plugin application in your active execution path.

When self-implementing, the team must design this. When using a library, the team still needs tests with the application's real cache, such as:

1. Read page 1 and record IDs.
2. Read page 2 with the same filter inside the same session.
3. Re-read page 1.
4. If second-level cache is active, repeat across sessions and matching transaction boundaries.
5. Confirm pages do not cross-contaminate and write operations invalidate cache per mapper policy.

A test suite that disables all caches can miss a serious pagination bug.

## 7. Count Queries Are More Than Wrapping with `COUNT(*)`

Distinguish clearly between:

- SQL rows matching the filter.
- Business entities after mapping.
- Groups after `GROUP BY`.
- Distinct values after `DISTINCT`.

Example:

```sql
SELECT customer_id, SUM(amount) AS total_amount
FROM purchase_order
WHERE status = ?
GROUP BY customer_id
HAVING SUM(amount) >= ?
```

If a page displays one row per qualifying customer, the total to count is the number of groups surviving `HAVING`, not the number of raw orders before grouping.

A semantically matching count query might look like:

```sql
SELECT COUNT(*)
FROM (
    SELECT customer_id
    FROM purchase_order
    WHERE status = ?
    GROUP BY customer_id
    HAVING SUM(amount) >= ?
) grouped_customer
```

Syntax and execution plans must still be checked on the target database.

Libraries may auto-generate count SQL or allow custom counts, yet results must be verified whenever SQL uses `DISTINCT`, `GROUP BY`, `HAVING`, `UNION`, or joins that multiply rows. Optimizations such as dropping joins or select columns are only valid when they preserve the exact counted set.

If the API does not need totals, omitting the count query is often better than trying to optimize an expensive count. A “has next page” model can read `pageSize + 1` rows and return a flag if the API contract permits.

## 8. SQL Row Pagination and Collection Mapping Can Conflict

Suppose a mapper uses a join and `resultMap` to return users along with their order lists:

```sql
SELECT u.id AS user_id, o.id AS order_id
FROM app_user u
LEFT JOIN purchase_order o ON o.user_id = u.id
ORDER BY u.id, o.id
```

One user with three orders appears across three SQL rows. If limited to two rows before mapping:

```text
Row 1: user 10, order 101
Row 2: user 10, order 102
```

The Java result may hold only one user, and that user's order collection is incomplete. Neither a plugin nor a pagination library automatically knows the desired business unit is “two users” instead of “two joined rows”.

A common resolution is:

1. Paginate the parent entity's ID list with matching filters and ordering.
2. Query details for that page's ID set.
3. Map collections while preserving the parent entities' order.

This is a query-design decision. Never expect swapping pagination libraries to fix an incompatible mapping shape.

## 9. Pagination Context Must Have a Clear Lifecycle

Some utilities provide an API meaning “enable pagination for the next query”, typically via thread-bound context. Other solutions pass a page object directly into the mapper or executor. These two approaches carry different contracts.

With context activation ahead of a call, watch out for:

```text
Enable page context
        |
        v
A permission check or config lookup query
        |
        v
Main list query
```

If the library's contract applies to the next eligible query, the lookup query can consume or be altered by the context ahead of the query the developer meant to paginate.

You must also handle branching where context was enabled yet no mapper was called, or an exception occurred before the query ran. Never leave page state beyond its needed scope, and never assume thread pools automatically scrub context after each request.

The pseudocode below expresses the desired lifecycle, not the API of a specific library:

```java
PaginationScope scope = pagination.open(request);
try {
    return userMapper.search(filter);
} finally {
    scope.close();
}
```

When using a real library, follow the context cleanup mechanism provided by your exact version. Never carry thread-bound context across asynchronous tasks expecting it to behave like a method parameter.

If passing explicit page objects, verify which mappers read that object, whether other queries happen inside the same call, and where total metadata gets updated.

## 10. Example of Enforcing the Contract at the Application Layer

You can keep page requests and results independent of library classes. The example below uses Java 17:

```java
public record PageRequest(int number, int size) {

    public PageRequest {
        if (number < 1) {
            throw new IllegalArgumentException("number must be >= 1");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be in [1, 100]");
        }
    }

    public long offset() {
        return ((long) number - 1L) * size;
    }
}
```

Casting to `long` happens before multiplication to prevent `int` overflow when computing offset. This does not guarantee large offsets are permitted by every driver or library API; the adapter must still check limits of the execution mechanism.

An application result type might look like:

```java
import java.util.List;

public record PageResult<T>(
    List<T> items,
    int pageNumber,
    int pageSize,
    long totalElements
) {
    public PageResult {
        items = List.copyOf(items);
    }
}
```

This example assumes the API requires an accurate total and `items` contains no `null` elements. If not querying totals, use a separate result contract making that explicit; never hardcode `totalElements = 0` leaving callers to interpret it as no data.

The adapter layer can implement one of these options:

```text
Application PageRequest
        |
        +-- Explicit paginated Mapper SQL
        |
        +-- Adapter calling library API
        |
        +-- Custom plugin with tested contract
        |
        v
Application PageResult
```

This keeps inputs and outputs under control. It does not erase semantic differences between libraries, yet provides one place to translate and test them.

## 11. When Explicit SQL Is Enough

Suppose a project has a user search screen using a database supporting `LIMIT ... OFFSET ...` and needs a count under the same tenant filter.

```xml
<sql id="userFilter">
    WHERE tenant_id = #{tenantId}
    <if test="status != null">
        AND status = #{status}
    </if>
</sql>

<select id="findPage" resultType="com.example.user.User">
    SELECT id, display_name, created_at
    FROM app_user
    <include refid="userFilter"/>
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit} OFFSET #{offset}
</select>

<select id="countMatching" resultType="long">
    SELECT COUNT(*)
    FROM app_user
    <include refid="userFilter"/>
</select>
```

The mapper can accept explicit parameters:

```java
List<User> findPage(
    @Param("tenantId") long tenantId,
    @Param("status") String status,
    @Param("limit") int limit,
    @Param("offset") long offset
);

long countMatching(
    @Param("tenantId") long tenantId,
    @Param("status") String status
);
```

Here `@Param` is `org.apache.ibatis.annotations.Param`; `List` is `java.util.List`. The service layer validates `PageRequest` and calls count and data per the API contract.

The advantage is that SQL and count conditions are directly visible in the mapper. The downside is that multiple mappers may repeat pagination boilerplate and require separate handling when supporting multiple dialects.

Never layer another pagination utility onto SQL that already includes these limits unless explicitly designed. Two mechanisms adding limits can produce invalid SQL or unpredictable behavior.

## 12. When to Consider a Library

A third-party utility is usually worth considering when:

- Many mappers share standard pagination needs.
- The team wants a uniform API and page metadata return convention.
- Databases and SQL forms lie within verified support boundaries.
- There is repetitive infrastructure boilerplate the team does not want to maintain itself.
- The library allows custom handling for complex count queries.

Before adopting one, verify at minimum:

| Question | Evidence needed |
|---|---|
| How does it integrate with existing MyBatis setup? | Configuration on the exact `SqlSessionFactory` |
| Which dialect is used? | Generated SQL running on the project's real database |
| How are counts generated? | Compare results against semantically defined counts |
| Are specialized queries supported? | Test SQL with joins, CTEs, grouping, or unions in use |
| Is context cleaned up properly? | Test exceptions, early branches, and thread reuse |
| Does it interact with caching or other plugins? | Test realistic integrated configuration |
| What are upgrade risks? | Regression test suite and compatible version ranges |

Do not assume a library supports every feature simply because it is called a “pagination plugin”. Features like auto-counting, `RowBounds` support, join optimization, or multi-dialect handling must be verified for your exact product and version.

## 13. When a Custom Plugin Has Clear Justification

A custom plugin can make sense when the team has a concrete requirement libraries do not satisfy, such as:

- Specialized limit rules across a known set of statements.
- A dialect or internal query mechanism outside existing tools' scope.
- A custom-designed context contract and SQL orchestration scheme.
- An extension goal focused purely on observing pagination behavior rather than replacing a full library.

Before choosing this path, detail what the team will own: SQL rewriting, parameter mapping, count queries, caching, ordering, error handling, concurrency, and upgrade compatibility.

A plugin serving a bounded set of queries is easier to verify than one claiming to handle arbitrary SQL. Supported scope must be documented. For unsupported SQL, failing explicitly with a clear message is easier to manage than silently guessing a rewrite.

You do not need a custom plugin just to enforce `pageSize <= 100`; the request-handling layer can validate that rule before calling mappers.

## 14. Large Offsets and Ordering Are SQL Problems

Regardless of the tool chosen, pagination requires deterministic ordering. For example:

```sql
ORDER BY created_at DESC, id DESC
```

`id` serves as a tie-breaker when multiple rows share `created_at`. Sorting only on a column with many duplicates makes pages unstable even when data does not change as expected.

Deep offsets can still force the database to process or skip many rows. Adding a library does not alter that characteristic. For sequential browsing flows with suitable ordering, consider keyset pagination, such as using the `(created_at, id)` pair of the previous page's last row.

Keyset is a different contract from “jump to page 5000”. It needs comparison conditions aligned with `ORDER BY`, duplicate handling, and suitable cursor design. Do not switch to keyset merely by flipping a plugin property if the application API still requires random page-number access.

Deterministic ordering also does not solve concurrent data modifications by itself. When records are inserted or deleted between requests, offsets can cause items to reappear or be skipped. Choose a model fitting user-experience and consistency expectations.

## 15. Count and Data Can Observe Two Different States

A utility returning `total` usually runs separate count and data queries. If another transaction modifies data between those two statements, the total and list may not reflect the same snapshot.

Never assume calling both inside the same Java method or same transaction guarantees the same snapshot. Outcomes also depend on the database and actual isolation level.

Clarify your API requirements:

- For ordinary lists, total shifts during user browsing may be acceptable.
- For consistent reports, design transactions and read strategies accordingly.
- For flows needing only “more data available?”, dropping totals reduces both cost and a source of inconsistency.

Pagination libraries can orchestrate statements; consistency guarantees still belong to application and database design.

## 16. Verification Matrix Before Choosing or Replacing a Tool

Run tests against the database and driver matching your target environment, especially when verifying dialects or execution plans.

| Category | Scenarios | What to confirm |
|---|---|---|
| Inputs | First page, size 1, invalid values | Matches API contract |
| Boundaries | Empty data, last page, past last page | List and metadata remain consistent |
| Ordering | Multiple rows sharing sort values | Order never shifts outside chosen rules |
| Dynamic SQL | Conditions toggled, `<foreach>`, `<bind>` | SQL and bindings stay accurate |
| Complex SQL | Joins, distinct, group, having, union | Count and data share the same semantics |
| Mapping | Collections inside `resultMap` | Correct pagination unit without truncating collections |
| Cache | Reading multiple pages within and across sessions | No cross-page data mix-ups |
| Context | Exceptions or skipping mapper after activation | No impact on subsequent queries |
| Plugins | Combined with other interceptors | Final SQL and count are accurate |
| Performance | Deep offsets, counts on large sets | Acceptable execution plans and latency |
| Concurrency | Inserts/deletes between count and data | Meets published consistency guarantees |

A test checking “page 1 returns 10 rows” is not enough to declare a solution sound. Hard bugs usually hide in counts, multi-row-to-object mapping, caching, and leaked context.

## 17. Common Misconceptions

**“A custom plugin is always faster than a library.”**

No general rule supports this. Costs may come from SQL and count queries, parsing, rows scanned by the database, or extra queries triggered. Measure under realistic scenarios comparing identical semantics.

**“Using a library means you never need to inspect SQL.”**

You still must inspect paginated and count SQL in test environments, along with execution plans when performance degrades. Observation should avoid putting sensitive data into operational logs.

**“Intercepting `prepare` and appending `LIMIT` is enough.”**

Not enough. Parameter mappings, cache keys, dialects, SQL already carrying limits, `RowBounds`, and plugin interactions remain.

**“The library auto-counts, so totals are always right.”**

Totals are only right when the count query preserves the semantics of the result unit the application paginates. Grouping, distinct, and joins need explicit verification.

**“You can enable two pagination plugins as a backup.”**

Two mechanisms rewriting SQL can apply limits twice, issue two counts, or enforce conflicting rules. Pick a single mechanism responsible for each query path.

## 18. Making the Decision

You can follow this sequence:

```text
Define page contract and result unit
                    |
                    v
Few custom queries where explicit SQL is easy to maintain?
          |                         |
         Yes                        No
          |                         |
          v                         v
Write explicit SQL           Evaluate suitable utility
in mapper                           |
                                    v
                        Meets verified scope?
                              |             |
                             Yes            No
                              |             |
                              v             v
                         Integrate      Narrow requirements,
                         library        customize SQL, or
                                        design custom plugin
```

With MyBatis, direct SQL control lets you keep query semantics explicit. Choose pagination tools based on the work required and maintenance cost: plugins are extension points; pagination utilities package a solution; final correctness must be verified across SQL, mappings, caching, and your application's contract.
