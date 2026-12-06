# Testing All Dynamic SQL Branches and Empty Collections

A dynamic SQL mapper does not correspond to a single SQL statement. `<if>`, `<choose>`, `<where>`, `<set>`, `<foreach>`, and `<bind>` tags generate multiple statement shapes from the same statement ID.

Therefore, testing one common set of parameters only proves one execution path. Bugs like missing WHERE clauses, trailing commas, dropped filters on empty lists, or broken additional parameters often show up only on less common branches.

An effective testing approach defines the contract for every input, builds a branch matrix, and combines SQL/binding inspection with running the real mapper against an appropriate database. In particular, `null`, empty collections, and non-empty collections must be treated as distinct cases.

## 1. Start from the meaning of each input value

Example order-search API contract:

| Parameter | Value | Meaning |
|---|---|---|
| `tenantId` | Mandatory and validated | Always scopes to tenant |
| `state` | Null | Do not filter by state |
| `state` | Valid state | Return only that state |
| `ids` | Null | No ID filter applied in this search use case |
| `ids` | Empty collection | No ID can match; return empty |
| `ids` | Non-empty IDs | Intersect with that set of IDs |
| `sort` | Supported choice | Pick one static ordering |
| `limit` | Within allowed range | Cap result size |

The rule `ids=null` here applies only to an optional filter in a search API. If a list represents IDs the user is authorized to see, null or empty may have to be rejected or return empty. Never copy search-filter semantics blindly onto authorization data.

Also decide how empty strings, whitespace, null elements, duplicate IDs, and invalid values are handled. Without a defined contract, tests easily lock in accidental behavior instead of real requirements.

## 2. Example mapper with branches to test

With Java 17 or later, the projection can be:

```java
public record OrderRow(
    Long id,
    String state,
    java.time.LocalDateTime createdAt
) {
}
```

Mapper:

```java
public interface OrderQueryMapper {
    List<OrderRow> search(
        @Param("tenantId") long tenantId,
        @Param("state") String state,
        @Param("ids") List<Long> ids,
        @Param("sort") String sort,
        @Param("limit") int limit
    );
}
```

Example XML using PostgreSQL-compatible pagination syntax:

```xml
<resultMap id="orderRowMap"
           type="example.order.OrderRow"
           autoMapping="false">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="state" javaType="java.lang.String"/>
    <arg column="created_at" javaType="java.time.LocalDateTime"/>
  </constructor>
</resultMap>

<select id="search" resultMap="orderRowMap">
  SELECT o.id, o.state, o.created_at
  FROM purchase_order o
  <where>
    o.tenant_id = #{tenantId}
    <if test="state != null">
      AND o.state = #{state}
    </if>
    <if test="ids != null">
      <choose>
        <when test="ids.size() > 0">
          AND o.id IN
          <foreach collection="ids" item="id"
                   open="(" separator="," close=")">
            #{id}
          </foreach>
        </when>
        <otherwise>
          AND 1 = 0
        </otherwise>
      </choose>
    </if>
  </where>
  <choose>
    <when test="sort == 'OLDEST_FIRST'">
      ORDER BY o.created_at ASC, o.id ASC
    </when>
    <otherwise>
      ORDER BY o.created_at DESC, o.id DESC
    </otherwise>
  </choose>
  LIMIT #{limit}
</select>
```

Notable characteristics:

- The tenant predicate is non-optional.
- Null state vs. non-null state creates two branches.
- Null, empty, and non-empty IDs create three distinct behaviors.
- An empty list does not drop the filter; it emits a condition that never matches.
- Sort selects static SQL clauses rather than interpolating a request expression via `${...}`.
- Every sort includes ID as a tie-breaker.

Service validation must still reject unsupported states/sorts and out-of-range limits. The default branch in the mapper is intentional behavior for permitted call paths, not a license to accept arbitrary request values.

## 3. Build fixtures capable of distinguishing branches

Assume test migrations created the table with the matching columns. A fixture can include:

```sql
INSERT INTO purchase_order (id, tenant_id, state, created_at) VALUES
    (101, 10, 'DRAFT', TIMESTAMP '2025-01-01 09:00:00'),
    (102, 10, 'PAID', TIMESTAMP '2025-01-02 09:00:00'),
    (103, 10, 'DRAFT', TIMESTAMP '2025-01-02 09:00:00'),
    (104, 10, 'CANCELLED', TIMESTAMP '2025-01-03 09:00:00'),
    (201, 20, 'DRAFT', TIMESTAMP '2025-01-04 09:00:00');
```

If the real schema has additional required columns, the fixture must supply them per the project's migrations rather than creating a differently shaped table just for this test.

This data tests:

- Tenant 20 never appears in tenant 10 results.
- States DRAFT/PAID produce distinct row sets.
- Two orders sharing a timestamp require the tie-breaker.
- An ID set containing both same-tenant and cross-tenant IDs does not widen scope.

Avoid fixtures where every row shares the same state; if the state branch breaks, tests can still pass.

## 4. Build a branch matrix before writing assertions

With two state-filter states, three list states, and two sorts, there are 12 basic shape combinations:

| State | IDs | Sort | Expected IDs for tenant 10 |
|---|---|---|---|
| Null | Null | Newest first | 104, 103, 102, 101 |
| Null | Null | Oldest first | 101, 102, 103, 104 |
| DRAFT | Null | Newest first | 103, 101 |
| DRAFT | Null | Oldest first | 101, 103 |
| Null | Empty | Newest first | Empty |
| Null | Empty | Oldest first | Empty |
| DRAFT | Empty | Newest first | Empty |
| DRAFT | Empty | Oldest first | Empty |
| Null | 101, 102, 201 | Newest first | 102, 101 |
| Null | 101, 102, 201 | Oldest first | 101, 102 |
| DRAFT | 101, 102, 201 | Newest first | 101 |
| DRAFT | 101, 102, 201 | Oldest first | 101 |

This covers all combinations of the example's branches, not the entire value domain. Add boundary values like non-existent IDs, single-element lists, and other valid states.

For mappers with more branches, still cover every branch and risky interaction. You do not always need every combination of every value, but never use "tested each `if` separately" to skip cases where multiple conditions combine to produce different syntax or semantics.

## 5. Use parameterized tests for the matrix

The following example illustrates JUnit Jupiter. `mapper`, migrations, fixtures, and session lifecycle are configured by the test harness per the project's isolation strategy.

```java
static Stream<Arguments> searchCases() {
    return Stream.of(
        Arguments.of(null, null, "NEWEST_FIRST", List.of(104L, 103L, 102L, 101L)),
        Arguments.of(null, null, "OLDEST_FIRST", List.of(101L, 102L, 103L, 104L)),
        Arguments.of("DRAFT", null, "NEWEST_FIRST", List.of(103L, 101L)),
        Arguments.of("DRAFT", null, "OLDEST_FIRST", List.of(101L, 103L)),
        Arguments.of(null, List.of(), "NEWEST_FIRST", List.of()),
        Arguments.of(null, List.of(), "OLDEST_FIRST", List.of()),
        Arguments.of("DRAFT", List.of(), "NEWEST_FIRST", List.of()),
        Arguments.of("DRAFT", List.of(), "OLDEST_FIRST", List.of()),
        Arguments.of(null, List.of(101L, 102L, 201L), "NEWEST_FIRST", List.of(102L, 101L)),
        Arguments.of(null, List.of(101L, 102L, 201L), "OLDEST_FIRST", List.of(101L, 102L)),
        Arguments.of("DRAFT", List.of(101L, 102L, 201L), "NEWEST_FIRST", List.of(101L)),
        Arguments.of("DRAFT", List.of(101L, 102L, 201L), "OLDEST_FIRST", List.of(101L))
    );
}

@ParameterizedTest(name = "{index}: state={0}, ids={1}, sort={2}")
@MethodSource("searchCases")
void returnsExpectedRows(
    String state,
    List<Long> ids,
    String sort,
    List<Long> expectedIds
) {
    List<Long> actualIds = mapper.search(10L, state, ids, sort, 100)
        .stream()
        .map(OrderRow::id)
        .toList();

    assertEquals(expectedIds, actualIds);
}
```

Never compute expected results using the application's own filter logic under test. Expected lists must derive independently from the fixture and contract; if both sides share a bug, the test will miss it.

Beyond IDs, dedicated mapping tests still need to check state and timestamps. Correct IDs alone do not prove every attribute mapped properly.

## 6. Inspect BoundSql to localize SQL-generation errors

You can inspect generated SQL and metadata before hitting the database:

```java
MappedStatement statement = configuration.getMappedStatement(
    "example.order.OrderQueryMapper.search"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 10L);
parameters.put("state", "DRAFT");
parameters.put("ids", List.of(101L, 102L));
parameters.put("sort", "NEWEST_FIRST");
parameters.put("limit", 100);

BoundSql boundSql = statement.getBoundSql(parameters);

assertEquals(5, boundSql.getParameterMappings().size());
```

The five mappings here cover tenant, state, two IDs, and limit. The empty-IDs branch has no ID mappings, yet still has tenant, state if present, and limit.

Useful assertions include:

- Tenant predicate is always present in every shape.
- Empty branch emits a non-matching condition per design.
- No `IN ()`, stray commas, or dangling syntax fragments.
- Parameter counts and types match.
- User values are never interpolated directly into SQL structure.

Avoid full-string SQL comparisons that lock down whitespace or line breaks. Also avoid arbitrary normalization that alters SQL literals. Focus on structural properties belonging to the contract and let the database verify final syntax and semantics.

## 7. foreach and bind produce additional parameters

Dynamic SQL can generate additional parameters inside `BoundSql`. Item names generated from `foreach` are not necessarily direct fields on the request object.

When inspecting metadata, you can check those values via the API:

```java
for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    String property = mapping.getProperty();
    if (boundSql.hasAdditionalParameter(property)) {
        Object value = boundSql.getAdditionalParameter(property);
        // Compare value against the test scenario.
    }
}
```

Do not hardcode every auto-generated internal parameter name unless that name is part of a contract the application relies on. The goal is to prove values are retained and bound properly, not to lock down unnecessary implementation details.

A plugin constructing a new `BoundSql` can accidentally drop additional parameters. Therefore, integration tests for dynamic SQL are essential when the application uses query-rewriting plugins; mapper tests without plugins prove only a different path.

## 8. Null and empty collections are not automatically handled safely

Consider this error-prone snippet:

```xml
<if test="ids != null and ids.size() > 0">
  AND id IN
  <foreach collection="ids" item="id"
           open="(" separator="," close=")">
    #{id}
  </foreach>
</if>
```

When `ids` is empty, the entire predicate disappears. That is right only if the contract genuinely defines empty as no filter, and wrong if empty means no IDs are selected or permitted.

Another variant placing `IN` outside the loop can leave incomplete syntax when there are zero elements.

Options like `nullable` on `foreach`, in versions that support it, control iteration behavior over null collections. It does not implement "return empty", add rejection logic, or guarantee the overall query has the intended meaning.

Tests must verify the actual effect rather than merely confirming MyBatis does not throw when building SQL.

## 9. Specific collection cases to verify

| Collection | What to verify |
|---|---|
| Null | Follows contract: skip filter, reject, or return empty |
| Empty | Does not accidentally widen reads/writes |
| Single element | Minimal syntax and binding are valid |
| Multiple elements | Separator and mapping order are right |
| Non-existent IDs | Does not widen result set |
| Other-tenant IDs | Cannot bypass tenant predicate |
| Duplicate elements | Result semantics and normalization follow contract |
| Null elements | Rejected or handled per defined SQL semantics |
| Exceeds size limit | Rejected before query or handled by designed strategy |

For `NOT IN`, an empty collection means something different from `IN`: if excluding an empty set is allowed, the exclusion clause may be omitted. Tenant and authorization predicates remain mandatory.

Null elements inside `NOT IN` need extra attention because SQL three-valued logic can produce counter-intuitive results. A clean contract usually forbids nulls in ID lists and tests rejection at validation.

If the service deduplicates before calling the mapper, check both input element count and normalized output count when resource limits apply. Do not look only at unique ID counts and overlook an oversized raw request.

## 10. choose requires testing priority order

`choose` picks the first matching `when` branch rather than combining all true branches like independent `if` blocks.

If a query prioritizes ID first, then order code, then general search, test:

```text
Only ID present.
Only code present.
Neither present.
Both ID and code present.
ID present with value matching no data.
```

The case with multiple conditions simultaneously true proves priority order, not just each branch in isolation.

If the API forbids supplying both ID and code together, validation tests must verify rejection before the mapper runs. Even then, define the internal contract so no other caller accidentally relies on untested precedence.

In the sort example, test both `OLDEST_FIRST` and the default branch. If null sort is allowed, verify it follows the default rule; unsupported sort values must be rejected at the designated layer.

## 11. where and trim do not substitute for mandatory predicates

`where` adds the WHERE keyword and strips matching leading operators. It does not invent a safe predicate when every inner branch is skipped.

Thus, mappers with optional filters should be tested for:

- No optional filters supplied.
- Only the first or last filter supplied.
- Multiple filters supplied together.
- Branches with AND/OR and parentheses.
- Tenant/authorization predicates present in every case.

With `trim`, `prefixOverrides`, and `suffixOverrides`, check the actual tokens produced by combined branches. Do not inspect XML syntax visually without checking generated SQL.

A syntactically valid query missing the tenant predicate is still a bug. Assertions must verify the returned dataset, not just "SQL ran without error".

## 12. set and empty patches need an explicit contract

A dynamic update might allow editing state or note:

```xml
<update id="updateFields">
  UPDATE purchase_order
  <set>
    <if test="patch.state != null">
      state = #{patch.state},
    </if>
    <if test="patch.notePresent">
      note = #{patch.note,jdbcType=VARCHAR},
    </if>
  </set>
  WHERE tenant_id = #{tenantId}
    AND id = #{orderId}
</update>
```

`set` handles trailing commas among assignments, yet when no assignment emits, it does not turn an empty patch into a meaningful valid UPDATE.

A clean contract has the service reject patches with no updated fields and never call the mapper. If the mapper acts as a direct boundary for multiple callers, enforce that contract at the relevant boundary.

Do not add a dummy no-op assignment just to mask an empty patch and report unexpected success.

## 13. Null to clear a value differs from omitting the field

For a nullable note, two cases differ:

```text
notePresent = false
  -> keep existing note.

notePresent = true, note = null
  -> set note to SQL NULL.
```

Using only `<if test="note != null">` cannot express clearing `note` to null.

An update matrix should cover:

| Patch | Expectation |
|---|---|
| State only | State changes, note stays intact |
| Non-null note only | Note changes, state stays intact |
| Note present and null | Note is cleared per contract |
| Both state and note | Both update properly |
| No fields supplied | Rejected, mapper not called |
| Unsupported state value | Rejected by validation or constraint per design |

After updating, read back the relevant columns plus at least one out-of-scope row to confirm no broad overwrite occurred. For commit/batch tests, check at the appropriate execution/transaction phase.

## 14. bind and LIKE require verifying search semantics

Example:

```xml
<bind name="pattern" value="'%' + keyword + '%'"/>
AND display_name LIKE #{pattern}
```

Test ordinary keywords, Unicode, quotes, and wildcard characters `%`/`_`. If the API requires literal substring matching, also verify escaping and the vendor's ESCAPE clause.

Null, empty, and whitespace-only keywords need explicit rules before building patterns. Never let untested normalization turn a narrowing filter into a pattern matching almost every row.

`bind` computes a value used in the query; it is never a reason to replace `#{pattern}` with `${pattern}`.

## 15. Write operations with empty collections must have their impact verified

For updates or deletes over a list of IDs, testing merely "no exception thrown" is insufficient. The query could have dropped the ID predicate and modified many rows.

An essential test:

```text
Record initial state of rows inside and outside the tenant.
Invoke the operation path with an empty list per contract.
Verify the reported result matches expectations.
Read back and verify no unintended rows were modified/deleted.
```

If the service returns early on an empty list, verify the mapper is never called. Likewise, if the mapper is called directly elsewhere, provide tests and guards for that path.

For a list mixing allowed and disallowed IDs, define whether the contract is all-or-nothing or permits partial results. Check rollback and row counts per database/driver semantics rather than assuming all operations report counts identically.

## 16. Distinguish validation tests, SQL-building tests, and integration tests

| Level | What does it prove? |
|---|---|
| Validation/service | Invalid inputs are blocked, no out-of-contract query runs |
| BoundSql | SQL branches and metadata match supplied parameters |
| Mapper with real database | Binding, vendor syntax, TypeHandlers, and result data are right |
| Full flow with plugins/integration | Final SQL, cache, transactions, and wiring cooperate properly |

A hand-built parameter map in a `BoundSql` test can match XML even when the mapper interface has the wrong `@Param`. Calling the real mapper covers interface-to-XML wiring that manual maps do not prove.

Conversely, a syntax failure in an integration test that is hard to pinpoint can be diagnosed quickly by inspecting SQL and mappings from that exact parameter set.

There is no need to write redundant tests repeating the exact same assertions at every layer. Choose each layer to prove a distinct part of the contract.

## 17. Control cache and state across cases

When you want to prove every branch's SQL actually executed, check whether a cache hit could skip JDBC execution.

You can use isolated sessions/data scopes and appropriate cache settings for syntax/binding test groups. Dedicated cache tests still need configurations close to the real application to check hit/miss behavior.

`useCache="false"` does not mean all local caches and application-level caches are disabled. Do not rely on a single flag and overlook the real execution path.

Fixtures must be reset or transactions managed so an earlier update case does not alter a later case's expectations. Under parallel runs, avoid truncating or mutating data in an unisolated schema.

For rollback tests, remember they do not replace commit tests and do not automatically reset sequences or out-of-transaction state.

## 18. Use invariants to supplement the matrix

Beyond concrete expected outputs, you can verify contract properties:

- Adding a narrowing filter never produces rows outside the prior result set.
- Reordering IDs in the list does not change the result set when the query defines sorting.
- Duplicate IDs never cause a row to appear multiple times merely from an `IN` predicate.
- An empty list always yields an empty set in the example contract.
- Changing sort only changes order, not the row set, when pagination does not truncate differently.
- Regardless of which optional filters appear, rows from other tenants never appear.

Mind the preconditions for each property. For instance, changing sort with `LIMIT` can pick a different page, so you cannot assert identical ID sets across sorts if comparing only one page.

Properties help catch unlisted variations, yet do not replace explicit expected-output cases for empty branches, precedence rules, and writes.

## 19. Measure coverage by SQL branches, not just Java coverage

Java line coverage can be high while XML ran with only one parameter combination. Maintain a checklist of branches and edge cases per critical statement:

```text
Statement search:
  state: null / non-null
  ids: null / empty / single / multiple
  choose sort: when / otherwise
  tenant: in-scope / other-tenant ID
  validation: invalid state / null element in list / invalid limit
```

Whenever you add an XML branch, update the matrix and fixtures if needed. When you remove or change a branch's meaning, update expectations to the new contract rather than tweaking assertions just to turn them green.

A good way to judge test value is to ask: if `AND 1 = 0` were removed from the empty-list branch, which test would catch the widened query? If no specific test answers that, critical coverage is still missing.

## 20. Diagnosing common failures

| Symptom | Where to check |
|---|---|
| Fails only on empty list | `IN` outside `foreach`, skipped branch dropping predicate, or unclear empty contract |
| Non-empty list fails to bind | `collection`/`@Param` names and additional parameters |
| Single filter works, multiple filters fail | `AND`/`OR` connectors, parentheses, and `trim` |
| Single-field update works, empty patch fails | No assignments inside `set` and missing validation |
| Cannot set column to null | Using `null` for both omitted field and clear field |
| Count right but list wrong, or vice versa | Two queries not sharing identical filter branches |
| Tests pass yet cross-tenant data leaks | Fixture lacks cross-tenant rows or assertion only checks count |
| Logged SQL looks right yet runtime fails | Binding, JDBC types, plugins, or different overload/execution path |
| Cases affect each other | Shared fixture, transaction, session, or cache |

## 21. Principles to apply

Spell out the meaning of null, empty, and invalid inputs before testing SQL. Cover every branch, interactions that alter SQL structure, and cases that could widen reads or writes.

Use `BoundSql` to inspect shape and metadata, then run the real mapper to prove binding and results against the database. Keep fixtures discriminative enough to catch bugs, verify write side effects, and ensure empty collections behave safely under each use case's contract.