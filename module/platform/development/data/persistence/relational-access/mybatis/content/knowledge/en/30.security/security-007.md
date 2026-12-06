# Limiting Collection Sizes and Parameter Counts

A mapper using `#{...}` properly can still receive an oversized list, generating tens of thousands of placeholders or holding excessive batch data in memory. The application may then hit JDBC/database limits, consume abnormal resources, or perform more work than the API contract permits.

Collection limits in MyBatis must be designed across input validation, SQL construction, and execution. There is no single maximum number valid for every database, driver, dialect, or statement type. What must be defined is the resource budget for each access path and how exceeding that budget is handled.

## 1. Distinguish types of size

| Metric | Example | Why it matters |
|---|---|---|
| Raw request item count | 1,000 user-submitted IDs | Parsing, validation, and input processing cost |
| Distinct item count | 200 IDs after deduplication | May determine actual placeholder count |
| Statement parameter count | Tenant plus all IDs and other predicates | Database/driver limits and binding cost |
| SQL length | SQL string with many value groups or conditions | Creation, transmission, parsing, and planning cost |
| Value size | One very large string or BLOB | Memory and payload size even with a single parameter |
| Statement count | Multiple batches after splitting | Latency, transaction duration, connection load |
| Result row count | One ID can join to many child rows | Memory for reading and mapping results |

Capping `ids.size() <= 200` solves only part of the problem. If each item carries 20 fields or a huge string, cost can still be high. Conversely, a large collection might be bound as a single database-specific array parameter, yet item counts and byte sizes still need separate bounds.

## 2. `<foreach>` can multiply placeholder counts

Example reading by list:

```xml
SELECT id, display_name
FROM app_user
WHERE tenant_id = #{tenantId}
  AND id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

With 3 IDs, the SQL looks like:

```sql
WHERE tenant_id = ?
  AND id IN (?, ?, ?)
```

With no other parameters:

```text
Total parameter slots = 1 + number of IDs
```

With a multi-row insert:

```xml
INSERT INTO user_tag (
    tenant_id,
    user_id,
    tag_code
)
VALUES
<foreach collection="rows" item="row" separator=",">
    (#{row.tenantId}, #{row.userId}, #{row.tagCode})
</foreach>
```

Each row generates 3 parameter slots:

```text
Total parameter slots = 3 × number of rows
```

A property name referenced multiple times can create multiple binding slots. Do not count distinct Java property names and mistake that for the statement's parameter count.

## 3. Compute budgets per statement

For statements with a fixed number of parameters per item, you can estimate:

```text
P = F + N × K
```

Where:

- `P`: total parameter slots.
- `F`: fixed slots outside the collection.
- `N`: number of items placed into the statement.
- `K`: parameter slots per item.

If the project's safe budget is `B`, the maximum items by parameter count is:

```text
Nmax = floor((B - F) / K)
```

Illustrative example, not a limit of any specific database product:

```text
B = 1,000 parameter slots
F = 8 fixed slots
K = 6 slots per row

Nmax = floor((1,000 - 8) / 6) = 165 rows
```

If the API allows only 100 rows per call, the application limit remains 100, not 165. If SQL length or value size demands smaller batches, reduce further.

The budget needs headroom for predicates or plugins that may add parameters. If `F >= B`, there is no room for the collection under this formula; reject the configuration or redesign the statement.

For dynamic SQL with varying fields per item, the formula must use worst-case counts or sum actual slots per item. Never use an average factor to guarantee a hard limit.

## 4. No single limit fits every environment

Limits may live in:

- Parameter count of a single prepared statement.
- Element count inside an `IN` expression.
- Row count of a multi-value insert.
- Statement length or network packet size.
- Limits of the driver or protocol mode in use.
- Memory and time spent parsing/planning before the query executes.

Some limits vary across versions, drivers, or configurations. Therefore, check documentation and test against the project's exact database/driver combination. Never copy a number remembered from another system as a default constant for every mapper.

Also avoid setting application limits right against technical ceilings merely because a statement still runs. Operational budgets generally need to be smaller to control latency, memory, and concurrent load.

## 5. Limit inputs before building SQL

Suppose an API accepts at most 1,000 raw items yet at most 200 distinct IDs for a query. These are illustrative application-chosen numbers.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class IdSelectionLimits {

    public static final int MAX_INPUT_ITEMS = 1_000;
    public static final int MAX_UNIQUE_IDS = 200;

    private IdSelectionLimits() {
    }

    public static List<Long> normalize(List<Long> input) {
        if (input == null || input.isEmpty()) {
            throw new IllegalArgumentException("ids must not be empty");
        }
        if (input.size() > MAX_INPUT_ITEMS) {
            throw new IllegalArgumentException("too many input items");
        }

        Set<Long> uniqueIds = new LinkedHashSet<>();

        for (Long id : input) {
            if (id == null || id <= 0) {
                throw new IllegalArgumentException("invalid id");
            }

            uniqueIds.add(id);

            if (uniqueIds.size() > MAX_UNIQUE_IDS) {
                throw new IllegalArgumentException("too many unique ids");
            }
        }

        return Collections.unmodifiableList(
            new ArrayList<>(uniqueIds)
        );
    }
}
```

Decisions in this example:

- Check raw item count before allocating a new collection.
- Do not let a request containing millions of duplicate items pass merely because few distinct IDs remain at the end.
- Fail fast once distinct IDs exceed the limit.
- Preserve first-seen order, even though SQL queries do not inherently return results in that order.
- Never embed the entire list inside error messages.

The positive-ID rule is an illustrative convention. If the data domain differs, replace it with the appropriate check.

## 6. Service-level limits alone are insufficient for huge requests

By the time a service receives a `List`, the request has typically already been read and deserialized. If the payload is huge, memory may already be consumed before `normalize` runs.

Limits must exist at earlier layers:

```text
Request byte size limit
                |
                v
Structure and item count limits while reading input
                |
                v
Domain and collection validation in application
                |
                v
SQL generation within statement budget
                |
                v
Execution with time and resource limits
```

For large imports, streaming or background jobs may be needed instead of accepting a massive JSON array in a synchronous API. Even when streaming, still bound total records, per-record size, and total job work.

String character limits do not always equal UTF-8 byte limits. When packet or file budgets are measured in bytes, measure and enforce the right unit.

## 7. Mappers must still handle empty collections safely

After validation, a mapper may expect a non-empty list. However, for operations affecting data, provide non-widening behavior in case a call path bypasses the service.

Example reading by IDs:

```xml
<select id="findByIds" resultMap="userSummaryMap">
    SELECT id, display_name
    FROM app_user
    WHERE tenant_id = #{tenantId}
      AND
      <choose>
          <when test="ids != null and !ids.isEmpty()">
              id IN
              <foreach collection="ids"
                       item="id"
                       open="("
                       separator=","
                       close=")">
                  #{id}
              </foreach>
          </when>
          <otherwise>
              1 = 0
          </otherwise>
      </choose>
</select>
```

`userSummaryMap` is the project-defined projection result map. The interface must name parameters explicitly with `@Param("tenantId")` and `@Param("ids")`.

The `1 = 0` branch handles empty lists, not oversized lists. Size limits must be enforced before `<foreach>` builds SQL, or backed by an appropriate additional guard.

Never rely on omitting a `null` collection to make an operation safe. If omitting `IN` widens a query or causes a write command to affect extra records, that is a scoping defect.

## 8. Use `BoundSql` to verify budgets

For standard SQL containing only input parameters, the count of `ParameterMapping` instances helps verify how many slots MyBatis generated:

```java
BoundSql boundSql = mappedStatement.getBoundSql(parameters);
int mappingCount = boundSql.getParameterMappings().size();

if (mappingCount > parameterBudget) {
    throw new IllegalArgumentException("parameter budget exceeded");
}
```

This is a verification check or defensive guard, not the sole solution:

- The SQL has already been constructed before counting; a gigantic collection may already have caused memory allocation.
- For callable statements and `OUT`/`INOUT` modes, understand mapping types and corresponding limits rather than treating all cases like a regular `SELECT`.
- Other plugins may modify SQL or mappings; place the check at the right stage of the execution pipeline.
- Avoid regenerating `BoundSql` repeatedly inside a plugin solely to count when the current execution already holds one.

Never count `?` characters in the SQL string instead of inspecting metadata. Question marks can appear inside string literals, comments, or database-specific syntax.

A late check can protect the database from an over-budget statement, yet does not shield the application from the cost of building that statement. Limiting the collection at the source remains primary.

## 9. Batching is more than slicing a list

If the contract permits more elements than fit in one statement, you can split into batches. Batch size must satisfy multiple simultaneous constraints:

```text
Effective batch size
    = minimum of:
      - parameter count limit
      - row or expression count limit
      - byte and memory limit
      - application latency/transaction budget
```

You must also cap the total number of batches. If a single request can trigger an unbounded number of queries, keeping each individual query small will not prevent overload.

For example:

```text
Total accepted items: 1,000
Batch size: 100
Maximum queries: 10
```

These numbers are application contracts that must be defined and measured. Never let total input grow unboundedly simply because a batching loop exists.

## 10. For read queries, batching can alter semantics

Simple lookups by ID can be split into multiple calls and merged. However, examine:

- What determines the final output order?
- Is deduplication needed after joins?
- If each batch has `ORDER BY` and `LIMIT`, does merging them produce the global top N?
- Is total count per ID or distinct entities?
- Can batches observe different data snapshots under concurrent writes?

For instance, taking the 10 newest users per batch and concatenating lists does not automatically produce the 10 newest users across the entire set.

For large sets or global sorting/grouping needs, temporary tables, staging tables, array parameters, or appropriate database set-passing mechanisms may be required. Each option carries its own transaction, connection, privilege, and cleanup requirements.

Never treat batching as an always-equivalent transformation for every query.

## 11. Multiple `IN` groups in one SQL do not reduce total parameters

A common workaround:

```sql
WHERE id IN (?, ?, ?)
   OR id IN (?, ?, ?)
```

This may address a dialect-specific limit on elements per `IN` expression, if the dialect has one. However, the statement's total parameter count remains 6.

Therefore, splitting a list into multiple `IN` clauses within the **same statement** does not solve total parameter count or SQL length limits.

Also preserve proper logic with tenant conditions:

```sql
WHERE tenant_id = ?
  AND (
      id IN (?, ?, ?)
      OR id IN (?, ?, ?)
  )
```

Never drop parentheses and let an `OR` branch select out-of-scope data. With `NOT IN`, combining conditions carries different semantics; never mechanically flip `IN` to `NOT IN` while keeping the same `OR` structure.

## 12. Multi-row inserts differ from `ExecutorType.BATCH`

Distinguish clearly:

### Single statement with multiple rows

```sql
INSERT INTO user_tag (tenant_id, user_id, tag_code)
VALUES (?, ?, ?), (?, ?, ?), (?, ?, ?)
```

The statement's own parameter count scales with row count. SQL length also grows.

### Multiple entries added to a JDBC batch

```text
INSERT INTO user_tag (tenant_id, user_id, tag_code)
VALUES (?, ?, ?)

Value set 1
Value set 2
Value set 3
```

In this form, each binding shape is smaller, yet the driver and MyBatis may buffer many queued values pending execution. The driver may also rewrite batches according to its own configuration. Verify real behavior instead of assuming visible mapper placeholders dictate total cost.

`flushStatements()` executes accumulated batch entries per its mechanism; it does not mean commit. Conversely, waiting until the end of a huge transaction to flush can hold excessive data or surface errors late.

Define limits for queued items before flush, byte sizes, when results are inspected, and commit policies.

## 13. For writes, batching must align with transactions

Suppose 10 update batches run and batch 7 fails. Two distinct contracts exist:

| Contract | Required behavior |
|---|---|
| All or nothing | All batches must participate in a transaction able to roll back everything per design |
| Partial completion allowed | Must clearly record committed batches, re-runnability, and how outcomes are reported |

Never let each batch auto-commit and then throw a generic exception that misleads callers into thinking no data was written.

A massive transaction can hold locks for a long time and increase database overhead, even if each batch uses few placeholders. Parameter limits do not replace total transaction duration and data-volume limits.

If processing can be retried, check idempotency or duplicate-prevention mechanisms. This is a business workflow contract, not something `<foreach>` or the batch executor guarantees automatically.

## 14. Protect per-item sizes

A collection of 20 items can still be massive if each item contains unbounded strings or binary payloads.

For each item type, define:

- String limits in characters or bytes as needed.
- Maximum JSON or BLOB sizes.
- Element counts of nested collections.
- Numeric ranges and value formats.
- Whether all values must reside in memory simultaneously.

With nested structures, evaluate total item counts rather than each sub-list in isolation. For example, 100 orders with 100 line items each create 10,000 rows, even though both levels appear small individually.

Total budget estimation should compute actual products or sums accordingly. Fail fast when limits are exceeded rather than materializing a giant flattened list first and counting afterward.

## 15. Observability signals should be counts, not full values

When a request exceeds limits, record selected fields:

```text
operation=user_lookup
inputItemCount=1001
limit=1000
reason=collection_limit_exceeded
```

Never log all IDs, emails, JSON, or SQL containing data just to explain a size error. Such data bloats logs and can contain sensitive information.

Useful metrics can include:

- Requests rejected due to limit exceedance.
- Distributions of item counts and batch counts.
- Parameter mapping counts by defined statement group.
- Preparation, execution, and batch flush durations.
- Limit errors from the database or driver.

Metric labels must not include individual IDs or per-request SQL variants. Use fixed operation labels to keep label cardinality bounded.

## 16. Boundary testing

For the example limits in `IdSelectionLimits`, test:

| Input | Expected |
|---|---|
| `null` | Rejected before mapper |
| Empty list | Rejected before mapper |
| One valid ID | Accepted |
| Exactly 200 distinct IDs | Accepted |
| 201 distinct IDs | Rejected |
| Exactly 1,000 raw items with at most 200 distinct IDs | Accepted per normalization policy |
| 1,001 raw items even if all identical | Rejected before deduplication |
| Contains null or out-of-domain ID | Rejected |

For the mapper, verify mapping counts grow per formula. If the statement has one tenant and one placeholder per ID:

```java
BoundSql sql = statement.getBoundSql(
    Map.of(
        "tenantId", 10L,
        "ids", validatedIds
    )
);

assertEquals(
    1 + validatedIds.size(),
    sql.getParameterMappings().size()
);
```

This illustration uses `BoundSql` from `org.apache.ibatis.mapping`, `Map` from `java.util`, and test framework assertions. `statement` is a mapped statement loaded from the test configuration.

Do not assert internal generated additional-parameter names for each item when the goal is solely binding budget. Focus on total count, meaningful positions, and execution outcomes.

## 17. Integration testing against the target environment

Beyond validation and `BoundSql`, test where relevant:

- Statements at the chosen limit succeed on the target database/driver.
- Requests exceeding application limits are blocked before sending SQL.
- Actual batch sizes remain valid when new predicates or fields are added.
- Driver batch rewriting does not cause unexpected over-budget behavior.
- Failure in one batch yields rollback or partial results matching the contract.
- Batched read results preserve intended ordering and semantics.
- Oversized byte payloads are blocked even when item counts are small.
- Concurrent requests do not breach measured resource budgets.

Do not attempt to break the database's highest technical limit on every build. Test suites should verify chosen application limits and actually supported configurations.

## 18. Practices to avoid

| Practice | Problem |
|---|---|
| Limiting distinct IDs only after accepting unbounded input | Parsing and deduplication cost can already be huge |
| Counting property names instead of binding slots | Misses repeated parameters |
| Using one maximum number for every mapper | Ignores column counts, conditions, and dialects |
| Splitting into multiple `IN` clauses in the same SQL to lower total params | Total placeholders do not decrease |
| Using `${ids}` to avoid generating many placeholders | Introduces SQL injection risk and still produces huge SQL |
| Unlimited batching inside a synchronous API | Query counts and duration remain unbounded |
| Flushing batch thinking it committed | Confuses execution boundary with transaction boundary |
| Auto-committing each batch in an atomic flow | Can persist partial data against contract |
| Checking collection size only, ignoring per-item size | Can still exceed byte and memory budgets |

## 19. How to choose limits for a mapper

Follow this sequence:

1. Define the API contract and total allowed work.
2. Determine fixed parameter count and per-item parameter count.
3. Check database/driver limits and choose a budget with headroom.
4. Check SQL length, value sizes, and result data volume.
5. Decide whether to reject, batch, or move to an asynchronous workflow.
6. If batching, define result semantics and transaction boundaries.
7. Test boundary values and measure under realistic conditions.
8. Keep constants, configs, and limit assumptions easy to locate, and revisit them when SQL changes.

Collection limits are part of the data-access contract. With MyBatis, control both inputs and generated SQL, and treat parameter counts, byte sizes, query counts, and transaction boundaries as budgets designed together.