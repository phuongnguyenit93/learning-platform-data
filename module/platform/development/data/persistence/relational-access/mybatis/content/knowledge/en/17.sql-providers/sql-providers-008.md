# Keeping Provider Methods Testable and Free of Side Effects

A good SQL provider takes input data, chooses the appropriate SQL structure fragments, and returns a string with placeholders. When a provider simultaneously reads the database, pulls request state from global variables, mutates commands, or holds a shared builder, a simple operation becomes hard to test and unpredictable under concurrency.

In MyBatis, a provider should be treated as an SQL-building boundary. Business decisions and data preparation belong in the calling layer; JDBC execution, transactions, and result mapping belong to MyBatis and its integration layer. This separation allows testing SQL generation without booting the entire application, while preserving the integration tests needed for the real execution path.

## 1. What are side effects in a provider?

A side effect is any mutation or interaction outside the function's return value. In providers, common examples include mutating input objects, writing state into static variables, calling other repositories, or issuing auxiliary queries.

| Behavior | Common consequence |
| --- | --- |
| Removing elements from an input list | MyBatis binds against unexpectedly modified data |
| Mutating fields on a command | Subsequent calls can produce different queries even when the caller did not change data |
| Using a static `SQL` builder | Conditions from a prior request leak into the next request or cause race conditions |
| Reading system time while building SQL | SQL depends on a hidden input, making tests unstable |
| Querying the database for lookups beforehand | Query counts, transactions, and errors are no longer clear on the mapper |
| Relying on mutable context variables | Results depend on the calling environment, hard to reproduce outside a real request |

An ideal SQL-building function is deterministic: the same structure-relevant inputs produce the same SQL. It does not alter the data that MyBatis will use for binding afterward.

Determinism of the SQL string does not mean SELECT results are always identical. Database state and transaction isolation still determine what data is read. Here we are controlling statement generation, not turning a query into a data-independent calculation.

## 2. Separating the MyBatis adapter from SQL-building logic

A provider method may need to take `Map<String, Object>` because that is the exposed mapper parameter structure. Type checks and map entry extraction should be small, delegating to a helper with explicit arguments.

```mermaid
flowchart LR
    A[Mapper parameters] --> B[Provider adapter]
    B --> C[Validate and extract data]
    C --> D[SQL builder function]
    D --> E[SQL string with placeholders]
    E --> F[MyBatis builds BoundSql and binds]
```

Benefits of this separation:

- Testing logic does not require building maps for every business scenario.
- The placeholder contract is still checked at the adapter and BoundSql layer.
- Casts do not spread throughout SQL-building branches.
- It is clear exactly which data the provider depends on.

You do not need multiple classes just for a one-line SELECT. Separate when it clarifies two genuinely distinct responsibilities.

## 3. Example of a stateless provider

The example uses Java 17, with table `app_account` having columns `id`, `email`, `status`, and `created_at`. Pagination uses `LIMIT` as in PostgreSQL; adjust that part for other dialects.

### 3.1. Read-only search criteria

```java
package com.example.account;

public enum AccountSort {
    ID_ASC,
    NEWEST
}
```

```java
package com.example.account;

import java.util.Objects;

public final class AccountQuery {
    private final String status;
    private final String emailPattern;
    private final AccountSort sort;

    public AccountQuery(
            String status,
            String emailPattern,
            AccountSort sort) {
        this.status = status;
        this.emailPattern = emailPattern;
        this.sort = Objects.requireNonNull(sort, "sort");
    }

    public String getStatus() {
        return status;
    }

    public String getEmailPattern() {
        return emailPattern;
    }

    public AccountSort getSort() {
        return sort;
    }
}
```

`null` in a filter means that condition is not applied. An empty string has its own meaning; the request-handling layer can normalize it before creating `AccountQuery` if the API specifies doing so.

`emailPattern` is a prepared LIKE pattern. If the business logic looks up literal text rather than allowing wildcards, escape per dialect beforehand or pick another suitable comparison operator.

### 3.2. Mapper exposing parameter names

```java
public interface AccountMapper {
    @SelectProvider(type = AccountSqlProvider.class, method = "search")
    List<AccountRow> search(
            @Param("query") AccountQuery query,
            @Param("limit") int limit);
}
```

`@SelectProvider` and `@Param` belong to `org.apache.ibatis.annotations`; `List` belongs to `java.util`. In the example, `AccountRow` is a JavaBean with properties `id` and `email` matching the returned columns.

### 3.3. Adapter and SQL-building helper

```java
package com.example.account;

import java.util.Map;
import java.util.Objects;
import org.apache.ibatis.jdbc.SQL;

public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        Objects.requireNonNull(parameters, "parameters");

        Object queryValue = parameters.get("query");
        Object limitValue = parameters.get("limit");
        if (!(queryValue instanceof AccountQuery query)) {
            throw new IllegalArgumentException("query must be an AccountQuery");
        }
        if (!(limitValue instanceof Integer limit)) {
            throw new IllegalArgumentException("limit must be an Integer");
        }

        return buildSearchSql(query, limit);
    }

    static String buildSearchSql(AccountQuery query, int limit) {
        Objects.requireNonNull(query, "query");
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit must be between 1 and 200");
        }

        SQL sql = new SQL()
                .SELECT("a.id, a.email")
                .FROM("app_account a");

        if (query.getStatus() != null) {
            sql.WHERE("a.status = #{query.status}");
        }
        if (query.getEmailPattern() != null) {
            sql.WHERE("a.email LIKE #{query.emailPattern}");
        }

        switch (query.getSort()) {
            case ID_ASC -> sql.ORDER_BY("a.id ASC");
            case NEWEST -> sql.ORDER_BY("a.created_at DESC, a.id DESC");
        }
        return sql.toString() + " LIMIT #{limit}";
    }
}
```

A new builder is created on each call. Inputs are not mutated. Values of `status`, `emailPattern`, and `limit` are not inserted into SQL.

The helper takes typed arguments, yet placeholders still use the names exposed by the mapper: `query` and `limit`. If the mapper renames to `@Param("filter")`, update the paths accordingly; local variable names in the helper do not automatically change the binding contract.

The package-private `buildSearchSql` method enables same-package tests without exposing it as an application API. A separate helper class can be used if the logic grows large enough, but do not create an abstraction solely to wrap a single builder call.

## 4. Do not use a shared mutable builder

Problematic example:

```java
private static final SQL SHARED_SQL = new SQL()
        .SELECT("id, email")
        .FROM("app_account");

public static String search(Map<String, Object> parameters) {
    SHARED_SQL.WHERE("status = #{query.status}");
    return SHARED_SQL.toString();
}
```

`final` only prevents reassigning the `SHARED_SQL` reference. It does not make the builder immutable. Conditions accumulate across calls, and multiple threads can mutate the same object.

Do not work around this by clearing state at the end of the method or wrapping the whole provider in a synchronization lock. The simple solution is creating a local builder; allocating a small object is rarely a bottleneck compared to database access.

Immutable string constants, fixed column names, or read-only configurations can be shared. The problem is per-request mutable state, not that every `static` field is wrong.

## 5. Do not mutate input data while generating SQL

Suppose a mapper receives `@Param("ids") List<Long> ids`. The provider builds `#{ids[0]}`, `#{ids[1]}` based on element count and then removes invalid elements from that very list. When MyBatis binds, the count and indices may no longer match the generated SQL.

Similarly, if the provider changes `query.status` to a different value after choosing an SQL branch, the actually bound value may differ from what the caller thought it passed.

A cleaner boundary is:

1. The request-handling layer validates and normalizes data.
2. Create a dedicated command or search criteria for the call.
3. The provider only reads the command to generate SQL structure.
4. MyBatis binds from the command unchanged during execution.

If a command holds a collection that must be immutable, make a defensive copy when constructing the command:

```java
public final class IdQuery {
    private final List<Long> ids;

    public IdQuery(List<Long> ids) {
        this.ids = List.copyOf(ids);
    }

    public List<Long> getIds() {
        return ids;
    }
}
```

`List.copyOf` rejects `null` collections or elements. This is a reasonable contract if IDs are required to be valid; if the API has different rules, express those rules explicitly. This copy protects the collection, though it does not make mutable elements generally immutable.

## 6. Make time and context explicit inputs

A provider that calls `Instant.now()` itself and concatenates the timestamp into SQL both introduces a hidden input and turns a value into part of the string.

If the business requirement needs "accounts created before a cutoff time", determine that time in the orchestration layer and pass it in the command:

```text
SnapshotQuery
  status
  createdBefore
```

The provider only adds a fixed condition when a cutoff time is present:

```sql
created_at < #{query.createdBefore}
```

The time value is bound separately. Tests can use a fixed timestamp, while the application can obtain time from a `Clock` at a managed boundary.

If the business logic genuinely needs the database's current time, using an appropriate SQL expression such as `CURRENT_TIMESTAMP` may be the right intent. What to avoid is a hidden time dependency or inserting a provider-generated value without an explicit contract.

The same applies to tenant, data region, or business identity: pass the query scope through the command or named parameters instead of forcing the provider to read a hidden ThreadLocal. The calling layer is responsible for determining valid scope; the provider is responsible for expressing that contract's mandatory condition in SQL.

## 7. Do not run auxiliary queries inside a provider

For example, a provider calling another mapper to look up IDs and using those IDs to build SQL creates several problems:

- A single external SELECT call may actually send multiple statements.
- Transaction and session boundaries of the auxiliary query become hard to trace.
- Testing SQL generation requires setting up repositories or a database.
- Call cycles or hard-to-resolve dependencies can arise.

If lookup data is needed first, the service can orchestrate explicit steps, or the SQL can use an appropriate JOIN, subquery, or CTE. Which option to pick depends on business logic and performance, but data access must be visible in the design.

A provider is not the place to send emails, emit events, or write audits for a query. Those operations belong to business workflows or dedicated observability infrastructure, with clear success and failure timing.

## 8. Test SQL logic on meaningful properties

You do not need to boot an entire Spring context to test a string-generating function. You can call the helper with representative data and assert the key contract.

### 8.1. Input values do not become SQL structure

```java
@Test
void valuesRemainBoundParameters() {
    AccountQuery query = new AccountQuery(
            "ACTIVE", "%a' OR 1=1 --%", AccountSort.ID_ASC);

    String sql = AccountSqlProvider.buildSearchSql(query, 20);

    assertTrue(sql.contains("#{query.status}"));
    assertTrue(sql.contains("#{query.emailPattern}"));
    assertTrue(sql.contains("#{limit}"));
    assertFalse(sql.contains("ACTIVE"));
    assertFalse(sql.contains("OR 1=1"));
}
```

This check catches value concatenation into strings inside the provider. It does not replace binding tests through MyBatis, but it is more targeted than a full-string comparison that merely mirrors the implementation.

### 8.2. Conditions do not leak across calls

```java
@Test
void oneCallDoesNotLeakPredicatesIntoTheNext() {
    AccountQuery withStatus = new AccountQuery(
            "ACTIVE", null, AccountSort.ID_ASC);
    AccountQuery withoutFilters = new AccountQuery(
            null, null, AccountSort.ID_ASC);

    String first = AccountSqlProvider.buildSearchSql(withStatus, 20);
    String second = AccountSqlProvider.buildSearchSql(withoutFilters, 20);

    assertTrue(first.contains("#{query.status}"));
    assertFalse(second.contains("#{query.status}"));
    assertFalse(second.contains("#{query.emailPattern}"));
}
```

This is a useful test case for shared-builder or shared-condition-list bugs. You can also add a check that repeated calls with the same input return identical SQL if the provider has multiple branches.

### 8.3. Checking input contracts

```java
@Test
void rejectsAnInvalidLimit() {
    AccountQuery query = new AccountQuery(
            null, null, AccountSort.ID_ASC);

    assertThrows(IllegalArgumentException.class,
            () -> AccountSqlProvider.buildSearchSql(query, 0));
}
```

Optional filters, empty lists, and each sort option should be tested along the boundaries where they change SQL structure. There is no need to test dozens of different status values if they all use the same placeholder and do not change branches.

## 9. Testing BoundSql without JDBC

Calling the helper directly does not confirm MyBatis locates the right provider, passes the right map, or parses placeholders properly. You can add tests at the `Configuration` and `MappedStatement` level without needing a database connection.

Assuming the classes reside in package `com.example.account` and the mapper is defined as in section 3:

```java
@Test
void mapperResolvesProviderAndParameterPaths() {
    Configuration configuration = new Configuration();
    configuration.addMapper(AccountMapper.class);

    MappedStatement statement = configuration.getMappedStatement(
            "com.example.account.AccountMapper.search");

    Map<String, Object> parameters = Map.of(
            "query", new AccountQuery(
                    "ACTIVE", "%an%", AccountSort.ID_ASC),
            "limit", 20);

    BoundSql boundSql = statement.getBoundSql(parameters);
    List<String> properties = boundSql.getParameterMappings().stream()
            .map(ParameterMapping::getProperty)
            .toList();

    assertEquals(List.of(
            "query.status", "query.emailPattern", "limit"), properties);
    assertFalse(boundSql.getSql().contains("#{"));
    assertTrue(boundSql.getSql().contains("?"));
}
```

Additional types belong to:

```java
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
```

This test confirms the provider declaration and parameter paths are parsed by MyBatis under the active configuration. The manually constructed map must reflect the exact names exposed by the mapper via `@Param`.

It does not yet prove the JDBC driver receives the right values or that the SQL runs on the target dialect. Nor does it replace testing via the mapper proxy, because the mapper proxy also participates in building the parameter object from a real Java call.

## 10. Integration tests for what the provider cannot prove

Behaviors requiring a real database or execution path include:

| Behavior | Why string tests are insufficient |
| --- | --- |
| JDBC data types | A properly named placeholder can still hit an incompatible type or TypeHandler |
| Pagination syntax | `LIMIT` valid in one dialect may not be valid in another |
| `NULL` semantics | A string with `= #{value}` does not guarantee proper meaning when the value is null |
| LIKE and collation | Wildcards, case sensitivity, and accents depend on how the query interacts with the database |
| Result ordering | SQL needs sufficiently stable criteria for rows with duplicate sort keys |
| Object mapping | Columns, aliases, constructors, or setters can still be misconfigured |
| Transactions | Snapshots and related reads are not determined by the provider |
| Performance | Syntactically valid SQL can still scan too many rows or have a poor execution plan |

A reasonable test suite can consist of many fast SQL-generation function checks, some BoundSql tests for parameter contracts, and representative integration tests for each important query shape.

There is no need to repeat the exact same string assertions at every layer. Each layer should answer a different question: is the structure right, does MyBatis parse it properly, and does the database execute it properly?

## 11. Keeping providers readable as branches grow

A long provider does not automatically become easy to test just because it is written in Java. It can be organized into small steps:

1. Validate required inputs and bounds.
2. Build the fixed SELECT and FROM parts.
3. Add conditions in meaningful groups.
4. Pick ordering from a closed set of choices.
5. Add pagination or dialect-specific parts.
6. Return SQL containing placeholders.

Helpers should have role-expressive names like `applyFilters` or `applyOrder`, taking the call's local builder. Having a helper mutate a local builder is acceptable when ownership boundaries are clear and the builder is never retained for later use.

Not every internal object mutation needs to be eliminated. The goal is avoiding side effects outside the SQL-generation call and avoiding shared state, not replacing every builder with hard-to-read string concatenations.

If a provider needs too much context or has many unrelated branches, consider splitting query methods by purpose. One `searchEverything` method with many flags can be harder to understand than a few methods with narrow contracts.

## 12. Put logging, caching, and optimization in the right place

Measuring SQL execution time should rely on JDBC observability layers, interceptors, or suitable infrastructure. The time a provider takes to build a string does not represent the time the database spends processing the query.

If logging from a provider is needed for diagnostics, favor useful metadata such as query name, structural branch, or filter count. There is no need to turn every provider into its own audit system.

Do not add a global mutable cache for SQL keyed by input values just because the provider might be called repeatedly. For ordinary queries, building a small string is usually much cheaper than data access; a new cache also requires proper keys, memory bounds, and concurrency controls.

If SQL generation cost is actually measured to be significant, optimize based on evidence while preserving the placeholder contract. Do not confuse SQL-string caching with MyBatis local cache or second-level result cache.

## 13. Signs that the design needs adjustment

| Sign | Adjustment direction |
| --- | --- |
| Testing requires setting up many services and repositories | Move data orchestration outside the provider |
| Test outcomes depend on current wall-clock time | Pass the needed timestamp as input data |
| Tests pass individually but fail together | Check for static state, shared builders, or shared collections |
| Parameters are altered after a mapper call | Stop normalizing or mutating data inside the provider |
| Tests only compare long full strings | Focus more on predicates, placeholders, boundaries, and real results |
| SQL generates cleanly but binding fails | Test BoundSql and `@Param` names |
| Provider accumulates more flags and business branches | Narrow the contract, split queries, or move suitable parts to XML |

## 14. Key takeaways

A provider should have clear inputs, use local state, and return SQL with placeholders. Keep the data MyBatis will bind untouched, do not call external data sources, and do not let a previous request affect the next request.

Tests should be layered by responsibility: check structure with pure functions or helpers, check how MyBatis resolves parameters with BoundSql or the mapper proxy, and confirm syntax, mapping, and data semantics with integration tests. This organization keeps providers easy to modify while preserving the behavior of real queries.
