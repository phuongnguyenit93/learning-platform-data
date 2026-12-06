# Risks of Modifying SQL Without Syncing Parameters or Cache Keys

MyBatis gives Java applications direct control over SQL while mapping parameters and results through Mappers, `SqlSession`, `resultMap`, and `TypeHandler`. When extending MyBatis with plugins, editing the SQL string is only part of the job. The executed statement also depends on parameter order, value resolution, dynamic SQL context, and the identity used by cache layers.

An out-of-sync change can cause obvious errors such as missing JDBC parameters. More dangerously, the query may succeed while filtering the wrong data or returning cached results from a different context. This lesson analyzes those risks and how to design consistent changes.

## 1. A Query Is More Than an SQL String

For a query using `PreparedStatement`, examine at least these components:

| Component | Role | Example |
|---|---|---|
| Final SQL | Statement structure passed to JDBC | `WHERE tenant_id = ? AND status = ?` |
| `ParameterMapping` | Parameter order, names, and binding rules | Position 1 is tenant, position 2 is status |
| Parameter object | Input data passed to Mapper | Map, DTO, or single value |
| Additional parameters | Values added during dynamic SQL construction | `<foreach>` loop variables, `<bind>` variables |
| `CacheKey` | Identity used to look up cached results | Mapped statement, SQL, parameters, and related components |
| Execution context | Factors that can alter results | Tenant, pagination, datasource, access permissions |

`BoundSql` holds the constructed SQL along with the `ParameterMapping` list, parameter object, and additional parameters. However, the cache key does not live inside `BoundSql`. The executor builds the key from multiple pieces of information, including the contents of `BoundSql`.

The consistency requirement can be stated with two conditions:

```text
Final SQL + mappings + value sources
    must produce the right JDBC values in the right positions.

CacheKey
    must distinguish every difference that can alter query results.
```

No single mutation of an SQL field automatically guarantees both conditions.

## 2. The Execution Lifecycle Explains Why Interception Timing Matters

For a standard query flow, a general model is:

```mermaid
flowchart TD
    A[Mapper and input parameters] --> B[Build BoundSql from SqlSource]
    B --> C[Create CacheKey]
    C --> D{Cache lookup}
    D -- Matching entry found --> E[Return cached result]
    D -- Query needed --> F[Prepare JDBC statement]
    F --> G[Bind parameters via ParameterMapping]
    G --> H[Execute SQL and map results]
    H --> I[Update cache per policy]
    I --> J[Return result]
```

In configurations with cache decorators, the specific path also involves second-level cache and local cache. The key point here is that the cache key may already have been created, and a cache layer may already have returned a result, before `StatementHandler.prepare(...)` is called.

If a plugin modifies SQL at statement preparation:

- A cache hit can prevent the plugin from running.
- A cache miss can execute the new SQL yet store the result under a key computed for the old SQL.
- A subsequent query can retrieve that result without going through the SQL-modification step.

Therefore, a plugin adding a tenant or access-control condition inside `prepare(...)` cannot rely solely on “the SQL sent to the database looks right” to prove correctness.

## 3. First Mistake: Changing the Number of `?` Placeholders Without Updating Mappings

Suppose the Mapper originally generates:

```sql
SELECT id, total_amount
FROM orders
WHERE status = ?
```

Corresponding mapping:

```text
JDBC index 1 → property status → value OPEN
```

The plugin alters SQL to:

```sql
SELECT id, total_amount
FROM orders
WHERE tenant_id = ? AND status = ?
```

Yet it leaves the old mapping list untouched. MyBatis only knows to bind `status` at position 1, whereas the new SQL expects tenant at position 1 and status at position 2.

The outcome can be a missing parameter error, type conversion error, or driver failure at execution. If the driver only reports at execute time, the stack trace often misleads readers into blaming the SQL or business data, even though the plugin broke the binding structure.

A rule to uphold is that the count and order of bind positions in the final SQL must match the mappings and parameter mode rules in use. For callable statements with IN, OUT, or INOUT, checks must also account for how each parameter type is registered and processed.

Do not count `?` characters in strings as a general correctness check: `?` can appear inside literals, comments, or have special meaning in dialect syntax. You must understand SQL structure or strictly limit supported statement templates.

## 4. Second Mistake: Right Parameter Count, Wrong Order

A more dangerous case is when a plugin adds a mapping but appends it to the end of the list:

```text
SQL:
    WHERE tenant_id = ? AND customer_id = ?

Wrong mapping:
    index 1 → customerId = 100
    index 2 → tenantId   = 200
```

If both columns are integers, the statement may execute normally. It actually searches for tenant 100 and customer 200 instead of tenant 200 and customer 100.

No exception does not mean mappings are right. Verification must check values at each position and business outcomes. Test data should deliberately include swappable values to expose this bug.

For example, create these rows:

| tenant_id | customer_id | id |
|---|---|---|
| 200 | 100 | 1 |
| 100 | 200 | 2 |

Querying for tenant 200, customer 100 must return row 1. If a test only asserts result count equals 1, it can still miss the bug.

Mapping order must follow the order of bind positions in the final SQL, not DTO field order, map key order, or the order in which a plugin adds conditions.

## 5. Third Mistake: Mapping Points to a Nonexistent Value or Wrong Source

Adding a mapping with property `tenantId` does not manufacture a tenant value. MyBatis still needs to resolve that property from an appropriate parameter source.

The parameter object may be:

- A scalar such as `Long`.
- A DTO with getters.
- A map created by `@Param`.
- A map holding collections or multiple parameters.
- An object with nested properties.

A plugin assuming every Mapper receives a `Map<String, Object>` and casting to it will fail with DTOs or scalars. A plugin assuming it can add a field to a DTO also fails for records, immutable objects, or shared DTOs.

### 5.1. Additional Parameters of Dynamic SQL

Dynamic SQL example:

```xml
<select id="findByIds" resultType="com.example.OrderSummary">
  SELECT id, total_amount
  FROM orders
  WHERE id IN
  <foreach collection="ids" item="item" open="(" separator="," close=")">
    #{item}
  </foreach>
</select>
```

When building SQL, MyBatis creates parameters for each iterated element. The exact naming is an implementation detail; do not hardcode an internal naming pattern and assume it will never change.

If a plugin constructs a new `BoundSql` while copying only:

```text
SQL + ParameterMapping list + parameterObject
```

and omits additional parameters, mappings may no longer locate their corresponding values. Having an `ids` list on the original `parameterObject` does not mean every internal loop property exists directly on that object.

`<bind>` also creates additional values, such as a pre-formatted search pattern string. Omitting them during copying can alter query semantics even without adding a single `?`.

### 5.2. Name Collisions Are Also a Bug

If a plugin picks overly generic names such as `id`, `tenantId`, or `limit`, it can accidentally shadow an existing additional parameter or cause an old mapping to resolve to the new value.

Plugin-owned names should follow a dedicated convention and be checked for collisions. Never overwrite silently. Using prefixed names reduces risk but does not replace checking.

## 6. Illustrating Consistent `BoundSql` Construction for a Fixed Template

The code below only illustrates creating a consistent SQL and mapping set for **one known fixed SQL template**. It is neither a general-purpose SQL rewriter nor a complete plugin. The example uses the MyBatis API providing `BoundSql.getAdditionalParameters()`.

Suppose the original SQL is:

```sql
SELECT id FROM orders WHERE status = ?
```

The goal is to insert tenant before status:

```java
import java.util.ArrayList;
import java.util.List;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.type.JdbcType;

public final class KnownOrderSqlRewrite {
    private static final String ORIGINAL_SQL =
        "SELECT id FROM orders WHERE status = ?";

    private static final String REWRITTEN_SQL =
        "SELECT id FROM orders WHERE tenant_id = ? AND status = ?";

    private static final String TENANT_PARAMETER =
        "__order_plugin_tenant_id";

    private KnownOrderSqlRewrite() {
    }

    public static BoundSql rewrite(
            Configuration configuration,
            BoundSql original,
            long tenantId) {

        if (!ORIGINAL_SQL.equals(original.getSql())) {
            throw new IllegalArgumentException("Unsupported SQL template");
        }

        List<ParameterMapping> oldMappings =
            original.getParameterMappings();

        if (oldMappings.size() != 1
                || !"status".equals(oldMappings.get(0).getProperty())) {
            throw new IllegalArgumentException("Unexpected parameter mapping");
        }

        if (original.hasAdditionalParameter(TENANT_PARAMETER)) {
            throw new IllegalArgumentException("Parameter name collision");
        }

        List<ParameterMapping> newMappings = new ArrayList<>();
        newMappings.add(
            new ParameterMapping.Builder(
                configuration,
                TENANT_PARAMETER,
                Long.class
            )
                .jdbcType(JdbcType.BIGINT)
                .build()
        );
        newMappings.addAll(oldMappings);

        BoundSql rewritten = new BoundSql(
            configuration,
            REWRITTEN_SQL,
            newMappings,
            original.getParameterObject()
        );

        original.getAdditionalParameters().forEach(
            rewritten::setAdditionalParameter
        );
        rewritten.setAdditionalParameter(TENANT_PARAMETER, tenantId);

        return rewritten;
    }
}
```

Intentional points in this example:

1. Rejects SQL or mappings outside the contract instead of guessing how to rewrite.
2. Creates a new mapping list instead of mutating the original list in place.
3. Places the tenant mapping at the position matching the new `?`.
4. Preserves additional parameters from the original SQL.
5. Attaches tenant under a dedicated name and rejects additional parameter collisions.
6. Preserves the original parameter object instead of assuming caller DTOs or maps can be mutated.

In shared code, collision checks must also account for properties and parameter conventions allowed by the plugin contract. This fixed example restricts the original mapping to only `status`.

Important: creating `rewritten` does not make MyBatis use it automatically. The integration point must feed this exact `BoundSql` into both key generation and execution; never create it and still invoke the old path where MyBatis builds another `BoundSql`.

## 7. `CacheKey` Represents Query Identity

In standard MyBatis 3 key generation, critical components include:

- The ID of the `MappedStatement`.
- Offset and limit from `RowBounds`.
- The SQL string from `BoundSql`.
- Input parameter values participating in the key per parameter mapping rules.
- The environment ID when present in configuration.

OUT parameters do not act as ordinary input parameters in key generation. Value resolution also considers additional parameters and how MyBatis processes the parameter object.

Conceptually:

```text
K = identity(
    mappedStatementId,
    rowBounds,
    finalSql,
    resolvedInputParameterValues,
    environmentId
)
```

This is an explanatory model, not a hash formula for applications to re-implement.

The key does not automatically include every out-of-band value such as a tenant in `ThreadLocal`, HTTP headers, database session variables, or dynamically routed datasources. If any such factor alters results without being represented in cache identity or cache partitioning, the risk of serving wrong cached results remains.

For instance, two physical databases sharing one `SqlSessionFactory` and a routing mechanism may share the same environment ID. Never assume environment ID automatically distinguishes every target database. Datasource selection, session boundaries, and cache scope must be designed together.

### 7.1. Why Not Build a `CacheKey` Using Only the New SQL?

Doing only:

```java
CacheKey key = new CacheKey();
key.update(rewrittenSql);
```

drops many identity components, such as parameters and the mapped statement. Calls with different data would share the same key.

If a key must be rebuilt in a cleanly designed extension path, use `Executor.createCacheKey(...)` with the `MappedStatement`, parameter object, `RowBounds`, and appropriate final `BoundSql`. Even then, calling this method does not automatically replace the key the execution flow uses. The new key must be passed into the right query branch before cache lookup.

## 8. Tenant Scenario: SQL Right at the Database, Results Still Wrong

Suppose the Mapper input receives only:

```text
status = OPEN
```

The tenant is pulled by a plugin from thread context and added inside `StatementHandler.prepare(...)`.

### Run 1: Tenant A

```text
1. Executor builds original SQL: WHERE status = ?
2. Executor builds key K from original SQL and status OPEN.
3. Cache does not contain K.
4. Plugin modifies SQL to WHERE tenant_id = ? AND status = ?.
5. Database returns orders for tenant A.
6. Result is stored under key K per cache policy.
```

### Run 2: Tenant B

```text
1. Executor still builds original SQL: WHERE status = ?.
2. status is still OPEN so key is still K in the same cache scope.
3. Cache returns tenant A's result.
4. With no prepare step, the plugin never gets a chance to add tenant B.
```

During Run 2, no SQL may appear in JDBC logs. That does not mean the bug vanished; wrong data was returned before reaching JDBC.

This consequence can appear in local cache if the same session is used across different contexts. With second-level cache, the sharing scope can be broader and result visibility also depends on transactions.

### Two More Reliable Design Directions

- Express the tenant in Mapper SQL and parameters from the beginning, so both binding and standard cache keys see the tenant.
- If using a plugin, place final query construction at a point where SQL, parameters, and key are determined consistently ahead of any relevant cache layers; also clearly design datasource selection and session boundaries.

Getting cache keys right does not replace access control checks. The tenant must come from an authenticated and authorized context; never trust an arbitrary tenant value sent by a client.

## 9. Integration Point: Why Intercepting Only Six-Arg `query` Can Still Miss Calls

`Executor` has a four-parameter `query(...)` overload and an overload taking `CacheKey` and `BoundSql`.

The normal flow from `SqlSession` enters the four-parameter overload. The executor may compute the key and call the six-parameter overload via an internal call. A call on the same object does not necessarily pass through the plugin proxy.

Therefore:

- Registering an interceptor only for the six-parameter overload does not guarantee it is invoked on every Mapper query.
- Registering both overloads does not automatically solve `BoundSql` reconstruction, duplicate execution, or interactions with other plugins.
- Mutating arguments of one invocation does not mean every executor layer or plugin sees the same SQL and key.

An extension architecture must establish a clear pipeline:

```text
Query input
    → build final BoundSql
    → build CacheKey from final BoundSql
    → check cache using that key
    → if needed, execute that exact BoundSql
```

This is an architectural requirement, not a recipe for changing one line inside an arbitrary interceptor.

If replacing `SqlSource` or building a new `MappedStatement` to shift when SQL is generated, preserve all settings of the original statement: result mappings, cache, key generation, timeout, statement type, and related properties in the version in use. A copy retaining only ID and SQL can strip away other Mapper behaviors.

Specifically, never mutate a shared `MappedStatement` or shared configuration with per-request data. Multiple threads can share those configuration objects.

## 10. Pagination and Plugin Order Introduce Additional Constraints

Suppose a tenant plugin adds a condition, and then a pagination plugin appends:

```sql
LIMIT ? OFFSET ?
```

For a dialect supporting that syntax, the final mappings must match the order in the SQL:

```text
1. tenant
2. status
3. limit
4. offset
```

If the pagination plugin blindly appends two mappings to the list while another plugin has already wrapped the SQL in a subquery or shifted condition placement, “always append at the end” can break.

Items to keep synchronized include:

- Final data SQL.
- Total count SQL if pagination generates a count query.
- Mappings and additional parameters of each query.
- Cache key of each query.
- Whether `RowBounds` is still applied at the MyBatis layer or converted into physical pagination.

If SQL already has `LIMIT/OFFSET` while the original `RowBounds` still slices results, the application can double-paginate at the reading layer. If SQL uses pagination while the cache key omits page details, different pages can share cached results.

Paginated queries also require a deterministic `ORDER BY`, typically combining business criteria with a tie-breaker column when values match. Cache synchronization will not make an unstable ordering stable.

Plugin order must be part of the verified contract. A plugin receiving paginated SQL and one receiving unpaginated SQL are operating on two different inputs, even for the same Mapper call.

## 11. Shortcuts That Look Fast but Do Not Fully Solve the Problem

| Approach | Why it is insufficient |
|---|---|
| Modifying only the SQL field inside `BoundSql` | Does not update mappings, additional parameters, or an already-created cache key |
| Adding a `?` and putting the value into a map | Does not create `ParameterMapping`, and the parameter object may not even be a map |
| Replacing `?` by concatenating values into SQL | Introduces syntax, escaping, and injection risks and breaks the binding model |
| Disabling second-level cache | Local cache can still participate |
| Using `useCache=false` on SELECT | Not equivalent to removing all local caching |
| Changing `localCacheScope` to STATEMENT | Narrows local cache scope but fixes neither binding bugs nor all second-level cache issues |
| Clearing cache after running SQL | A cache hit may already have returned a result before SQL ran |
| Adding tenant to logs | Logging changes neither the key nor the returned data |
| Building a new `CacheKey` without passing it into the query path | Execution may still look up or write cache with the old key |

When choosing to disable caching as part of a design, clarify which cache layers are disabled and which session boundaries remain. That can be a valid policy, yet it is no substitute for consistency between SQL and parameters.

## 12. The Simpler Alternative: Put Conditions Directly in the Mapper

If tenant is a mandatory condition of a business query, express it directly:

```java
List<OrderSummary> findOpenOrders(
    @Param("tenantId") long tenantId,
    @Param("status") String status
);
```

```xml
<select id="findOpenOrders" resultType="com.example.OrderSummary">
  SELECT id, total_amount
  FROM orders
  WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
    AND status = #{status, jdbcType=VARCHAR}
  ORDER BY id
</select>
```

The application takes the tenant from an authenticated context, verifies permissions at the appropriate layer, and passes it into the Mapper. SQL, mappings, and input values all describe the exact same condition before MyBatis builds the key.

For converting a single value between Java and JDBC, such as an enum to a column code or JSON to an object, consider `TypeHandler`. You do not need to rewrite whole SQL statements to handle a data-type convention. However, if a result additionally depends on external context, using a `TypeHandler` does not automatically make that context part of the cache key.

## 13. Verifying Against Each Class of Mismatch

Verification suites must prove results are correct, not merely that no exceptions were thrown.

### 13.1. Binding

- Add conditions at the beginning, middle, and end of the parameter list.
- Include parameters of the same type with distinct values to expose swaps.
- Test DTOs, `@Param` maps, scalars, and nested properties if the plugin claims to support them.
- Test null values, `jdbcType`, custom `TypeHandler`s, and IN/OUT modes within supported scope.
- Test `<foreach>` with multiple elements, `<bind>`, and dynamic SQL producing varying mapping counts.

You can observe JDBC binding via an appropriate mechanism in tests. If logging values, use only test data and uphold project data-protection rules.

### 13.2. Cache

| Scenario | Expected outcome |
|---|---|
| Same tenant, same parameters, repeated in one session | Accurate data even though subsequent call may hit local cache |
| Different tenant, identical remaining parameters, same session | No cross-tenant data returned |
| Different tenant, different sessions, second-level cache enabled | No cross-tenant data returned across relevant transaction boundaries |
| Same tenant, different page | Results belong to the right page |
| Same base SQL but plugin produces different final SQL | Variants do not collide on results |
| Cache hit occurring before statement preparation | Query policy is still enforced |

To test second-level cache, include transactions and namespace cache setup in the scenario; do not draw conclusions from two calls that never crossed the boundaries required for cache sharing.

### 13.3. Concurrency and Plugin Order

Run multiple contexts concurrently to catch plugins storing tenant or mapping lists in shared fields. Each invocation needs isolated data; shared configuration should be immutable.

Test combinations with pagination, tracing, or other SQL-transforming plugins. Observe final SQL, positional bound values, keys within test scope, and returned data. Avoid dumping full parameters or key contents into production logs since they may contain sensitive data.

### 13.4. Out-of-Scope Behavior Must Be Explicit

A plugin supporting only simple SELECTs should intentionally reject or skip out-of-contract forms. If a tenant condition is mandatory for data safety, silently skipping is inappropriate; execution must be blocked whenever the condition cannot be safely applied.

Structures like UNIONs, CTEs, subqueries, aliases, JOINs, and database-specific syntax make simple string replacement error-prone. Choosing an SQL parser or restricting statement templates must follow the concrete support scope.

## 14. Invariants to Uphold When Extending MyBatis

A reliable query transformation must maintain all of the following simultaneously:

1. Final SQL is semantically right for the business operation and valid for the dialect.
2. Each bind position has a mapping in the right order, with the right type, and resolves a value.
3. Dynamic SQL additional parameters are preserved or intentionally transformed.
4. The key used for cache lookups and writes reflects the exact final query executed.
5. No cache-hit path bypasses a mandatory condition unrepresented in query identity.
6. Shared configuration objects and cross-request data are not mutated unintentionally.

Until these invariants are proven, seeing SQL run properly on a single cache miss is not enough. Clean Mapper design and explicit parameters normally keep all parts aligned; plugins should only take on transformations with well-defined contracts, scopes, and tests.
