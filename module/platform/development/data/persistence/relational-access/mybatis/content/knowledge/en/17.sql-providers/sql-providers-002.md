# Using @SelectProvider

`@SelectProvider` allows a Java method to supply SQL for a SELECT method in a Mapper. Instead of putting the entire SQL statement into `@Select` or a Mapper XML file, you write the SQL-building logic in a provider class, and let MyBatis bind parameters and map results as usual.

This mechanism is useful when the query shape depends on multiple input conditions and expressing the branches in Java makes the code easier to follow. The provider must still preserve the boundary between SQL structure and data: Java decides which conditions to add, while values must be bound via `#{...}`.

This lesson uses Java 17 and an account query example. Pagination in the example uses PostgreSQL `LIMIT ... OFFSET ...` syntax; if using another database system, replace the dialect-dependent SQL part.

## 1. What does a provider do in the execution chain?

```mermaid
flowchart LR
    A[Call Mapper method] --> B[Named parameters]
    B --> C[Provider builds SQL string]
    C --> D[MyBatis parses placeholders]
    B --> E[Bind values via JDBC]
    D --> E
    E --> F[Execute SELECT]
    F --> G[Map results to Java]
```

The provider returns SQL, not query data. It does not open a `SqlSession` itself, does not acquire a connection itself, and does not execute extra SELECT statements to finish its work.

Minimal example:

```java
public interface AccountMapper {
    @SelectProvider(type = AccountSqlProvider.class, method = "findById")
    AccountRow findById(@Param("id") Long id);
}
```

```java
public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String findById() {
        return "SELECT id, email FROM app_account WHERE id = #{id}";
    }
}
```

A provider does not need to accept parameters if the SQL shape does not depend on values. The placeholder `#{id}` is still resolved by MyBatis from the Mapper's parameter. This is an important point: the parameters a provider uses to decide SQL and the parameters used to bind SQL are related, but not every bound value has to be read in the Java provider.

In this example, `AccountRow` needs to be a type MyBatis can map from the `id` and `email` columns, such as a JavaBean with corresponding getters and setters. For such a simple query, `@Select` is usually more concise; the purpose of the example is to clarify the mechanism.

## 2. Two attributes to specify clearly

```java
@SelectProvider(
    type = AccountSqlProvider.class,
    method = "search"
)
```

- `type` is the class containing the SQL-generating method.
- `method` is the name of the provider method to invoke.

Declaring both explicitly avoids relying on method auto-discovery conventions that may differ across configurations or versions. MyBatis versions also offer provider resolution mechanisms, but you do not need them to implement a basic query.

A provider method should have a distinct name, a clear signature, and a return type of `String` or a string-compatible type supported by your MyBatis version. Do not overload multiple provider methods with the same name expecting MyBatis to pick one using normal Java overload rules.

A `public static` method is the simplest choice for stateless SQL generation logic. If using an instance method, understand how MyBatis instantiates the provider; do not assume a provider is a Spring bean with automatic dependency injection.

## 3. Designing the search example

Suppose the table has the following columns:

```text
app_account
  id
  email
  display_name
  status
  created_at
```

Query requirements:

- Can filter by status.
- Can filter name using a LIKE pattern.
- Choose one of two predefined sort orders.
- Return a page of results with limit and offset.

We do not let the caller send a raw `WHERE` or `ORDER BY` snippet. The input only describes choices supported by the application.

### 3.1. Sort type

```java
package com.example.account;

public enum AccountSort {
    NEWEST,
    NAME
}
```

### 3.2. Search criteria

```java
package com.example.account;

import java.util.Objects;

public final class AccountSearchCriteria {
    private final String status;
    private final String namePattern;
    private final AccountSort sort;

    public AccountSearchCriteria(
            String status,
            String namePattern,
            AccountSort sort) {
        this.status = status;
        this.namePattern = namePattern;
        this.sort = Objects.requireNonNull(sort, "sort");
    }

    public String getStatus() {
        return status;
    }

    public String getNamePattern() {
        return namePattern;
    }

    public AccountSort getSort() {
        return sort;
    }
}
```

The example contract specifies that `null` in `status` or `namePattern` means the corresponding filter is not applied. An empty string does not automatically mean absent; the request-handling layer should normalize it according to the API contract if different behavior is desired.

`namePattern` is a LIKE pattern, such as `%An%`. If the user enters a literal string and the application does not want `%` or `_` to act as wildcards, apply escaping appropriate to the dialect. Placeholder binding does not turn a LIKE pattern into a literal string comparison.

### 3.3. Result type

```java
package com.example.account;

public class AccountSummary {
    private Long id;
    private String email;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

## 4. Declaring the Mapper and keeping parameter names consistent

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;

public interface AccountMapper {

    @SelectProvider(type = AccountSqlProvider.class, method = "search")
    @Results(id = "accountSummaryMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "email", property = "email"),
        @Result(column = "display_name", property = "displayName")
    })
    List<AccountSummary> search(
            @Param("criteria") AccountSearchCriteria criteria,
            @Param("limit") int limit,
            @Param("offset") long offset);
}
```

The three names `criteria`, `limit`, and `offset` form the parameter contract. In the provider, the parameter map has corresponding keys; in SQL, placeholders use those exact names:

```text
#{criteria.status}
#{criteria.namePattern}
#{limit}
#{offset}
```

Property names inside placeholders are Java names, not column names. For example, the column `display_name` is compared against the value from `criteria.namePattern`.

`@SelectProvider` does not replace result mapping. The example still uses `@Results` to map `display_name` to `displayName`; you can also reference a named map using `@ResultMap`, including a map defined in XML.

## 5. Building SQL with the SQL builder class

MyBatis provides `org.apache.ibatis.jdbc.SQL` to help assemble parts of a statement. This is the builder included with MyBatis, not the separate MyBatis Dynamic SQL library.

```java
package com.example.account;

import java.util.Map;
import org.apache.ibatis.jdbc.SQL;

public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        AccountSearchCriteria criteria =
                (AccountSearchCriteria) parameters.get("criteria");
        if (criteria == null) {
            throw new IllegalArgumentException("criteria is required");
        }

        SQL sql = new SQL()
                .SELECT("a.id, a.email, a.display_name")
                .FROM("app_account a");

        if (criteria.getStatus() != null) {
            sql.WHERE("a.status = #{criteria.status}");
        }
        if (criteria.getNamePattern() != null) {
            sql.WHERE("a.display_name LIKE #{criteria.namePattern}");
        }

        switch (criteria.getSort()) {
            case NAME -> sql.ORDER_BY("a.display_name ASC, a.id ASC");
            case NEWEST -> sql.ORDER_BY("a.created_at DESC, a.id DESC");
        }

        return sql.toString() + " LIMIT #{limit} OFFSET #{offset}";
    }
}
```

Calling `WHERE` multiple times combines conditions in the way supported by the builder. If there are mixed `AND` and `OR` expressions, you still need to control parentheses and logical grouping properly. The builder does not know business meaning to fix operator precedence for you.

Two core points of this provider:

1. Java uses input values to decide whether to add a fixed SQL snippet.
2. Java does not insert the values of `status`, `namePattern`, `limit`, or `offset` directly into the SQL string.

Example criteria:

```java
AccountSearchCriteria criteria = new AccountSearchCriteria(
        "ACTIVE", "%An%", AccountSort.NAME);
```

produces an equivalent SQL shape:

```sql
SELECT a.id, a.email, a.display_name
FROM app_account a
WHERE a.status = #{criteria.status}
  AND a.display_name LIKE #{criteria.namePattern}
ORDER BY a.display_name ASC, a.id ASC
LIMIT #{limit} OFFSET #{offset}
```

After MyBatis parses it, the placeholders become JDBC parameters. The SQL returned by the provider is not yet a final SQL string with values baked in.

### Validating bounds at the call boundary

The service layer can enforce the pagination contract before calling the mapper:

```java
public List<AccountSummary> search(
        AccountSearchCriteria criteria, int limit, long offset) {
    Objects.requireNonNull(criteria, "criteria");
    if (limit < 1 || limit > 200) {
        throw new IllegalArgumentException("limit must be between 1 and 200");
    }
    if (offset < 0) {
        throw new IllegalArgumentException("offset must not be negative");
    }
    return accountMapper.search(criteria, limit, offset);
}
```

If a mapper has multiple callers and needs to guarantee those conditions itself, appropriate validation can be placed directly in the provider or a shared command class. What matters is defining clear ownership boundaries rather than letting each call site interpret rules differently.

## 6. SQL-building patterns to avoid

### 6.1. Inserting values directly

```java
// Do not use for input data.
return "SELECT id, email FROM app_account WHERE email = '"
        + email + "'";
```

This mixes data with SQL syntax, making quote handling and SQL injection a manual burden. Return a placeholder instead:

```java
return "SELECT id, email FROM app_account WHERE email = #{email}";
```

Similarly, `SQL.WHERE("email = '" + email + "'")` is still direct data concatenation. The SQL builder does not automatically make a poorly concatenated string safe.

### 6.2. Binding a column name as a value

```sql
ORDER BY #{sortColumn}
```

A bind placeholder represents a value, not an SQL identifier. It is not the way to request sorting by a column name supplied in a parameter.

In the example, `AccountSort` is mapped to one of two fixed `ORDER BY` snippets. If using another list of choices, still map them to identifiers or expressions controlled by the application.

### 6.3. Renaming a parameter in only one place

If the mapper changes from `@Param("criteria")` to `@Param("filter")`, the following references must also be updated:

- `parameters.get("criteria")` in the provider.
- `#{criteria.status}` and related paths in SQL.
- Tests that construct a parameter map to call the provider directly.

A provider that builds a string successfully can still produce SQL with misnamed placeholders. That error is only detected when MyBatis resolves or binds parameters.

## 7. Parameter lists and empty inputs

Another requirement is generating an `IN (...)` clause matching the number of input elements. You can generate indexed placeholders while still binding each value through MyBatis.

Add the method to the Mapper:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "findByIds")
@ResultMap("accountSummaryMap")
List<AccountSummary> findByIds(@Param("ids") List<Long> ids);
```

Import `org.apache.ibatis.annotations.ResultMap`. Corresponding provider:

```java
public static String findByIds(Map<String, Object> parameters) {
    Object value = parameters.get("ids");
    String baseSql = "SELECT id, email, display_name FROM app_account";

    if (value == null) {
        return baseSql + " WHERE 1 = 0";
    }
    if (!(value instanceof java.util.List<?> ids)) {
        throw new IllegalArgumentException("ids must be a List");
    }
    if (ids.isEmpty()) {
        return baseSql + " WHERE 1 = 0";
    }

    java.util.StringJoiner placeholders =
            new java.util.StringJoiner(", ", "(", ")");
    for (int index = 0; index < ids.size(); index++) {
        placeholders.add("#{ids[" + index + "]}");
    }
    return baseSql + " WHERE id IN " + placeholders + " ORDER BY id";
}
```

With three IDs, the generated string is:

```sql
SELECT id, email, display_name
FROM app_account
WHERE id IN (#{ids[0]}, #{ids[1]}, #{ids[2]})
ORDER BY id
```

The Java-concatenated part consists only of loop-generated index numbers, not ID values. MyBatis retrieves the actual values from the original list when binding.

The example defines `null` or an empty list as matching no rows. Do not generate `IN ()` and do not omit the condition entirely to accidentally return the whole table. If the API treats `null` as an error instead of an empty result, change the contract explicitly.

`IN` does not guarantee result order matches input ID order; the example explicitly sorts by ID. For large lists, check the database's bind parameter limit and statement size limit. Batching or changing the query strategy may be needed.

## 8. Provider signatures and parameter names

A provider can be designed with several signatures supported by MyBatis. For a mapper with multiple named parameters, a method taking `Map<String, Object>` is direct and makes the contract easy to see.

A few things to keep clear:

| Situation | Controllable approach |
| --- | --- |
| SQL does not depend on input | Provider takes no parameters, while SQL still contains placeholders |
| A single unnamed JavaBean | Can use a compatible provider signature and root-property placeholders |
| Multiple parameters with `@Param` | Accept map and use the exact declared names |
| Mapper metadata needed | Add `ProviderContext` per MyBatis-supported signature |

Do not assume `parameters.get("status")` will find `criteria.status`. Those are two different levels: the map contains `criteria`, while `status` is a property inside the criteria object.

Also do not rely on generic keys like `param1` or `arg0` in provider code. Meaningful `@Param` names reduce unintended impact when parameter order changes.

If choosing a different signature, test with the real mapper rather than only calling Java directly. A direct call can bypass the parameter resolution mechanism MyBatis actually uses.

## 9. ProviderContext when context info is needed

`ProviderContext` belongs to `org.apache.ibatis.builder.annotation`. It provides metadata such as the mapper type, mapper method, and database ID in supported versions.

Example signature:

```java
public static String search(
        Map<String, Object> parameters,
        ProviderContext context) {
    // Generate SQL based on parameters and metadata if actually needed.
    // Do not open a connection or execute SQL here.
    return buildSearchSql(parameters);
}
```

This is an alternative signature for the `search` method, not an overload to be added alongside the method of the same name in the previous example. `buildSearchSql` represents SQL generation logic extracted into a helper in that design.

Database ID is a value configured or resolved for MyBatis; it does not supply all dialect details or switch connections automatically. If using context to choose pagination syntax per database system, provide tested branches for each database ID the application supports.

Do not use metadata to guess table or column names from method names when an explicit declaration is easier to read.

## 10. Lifecycle, state, and transactions

A provider can be invoked whenever MyBatis needs to generate SQL for an execution with a specific set of parameters. Do not treat it as a function that runs only once at application startup.

A provider should:

- Create new builders or local variables for each invocation.
- Never keep a shared mutable `StringBuilder` or `SQL` across requests.
- Never mutate input objects just to build SQL.
- Never access business services, send messages, or write data.
- Never depend on call order across mapper methods.

These rules help the provider behave consistently under concurrent mapper calls. Using `static` does not mean internal variables must be shared state; a local builder still belongs to a single call.

Transactions continue to be managed by `SqlSession` or an integration such as MyBatis-Spring. `@SelectProvider` does not create a new transaction boundary. If a business operation consists of multiple reads needing the same snapshot, design the transaction and isolation level at the appropriate orchestration layer.

## 11. SQL providers and language drivers

The string returned by the provider is further processed by MyBatis to build the SQL source and bind parameters. With an appropriate language driver, a provider can also return a `<script>` snippet containing dynamic SQL elements.

However, it is unnecessary to mix both Java branches and many XML branches in the same provider. If conditions are already clearly decided in Java, returning SQL with placeholders is usually easier to verify.

When using `<script>`, follow the language driver's syntax, including XML character escaping where needed. Do not put dynamic raw XML into a string assuming every driver configuration parses it identically.

Choosing a provider should make the structure clearer. If it only turns a large XML block into a large Java string, consider keeping the query in Mapper XML.

## 12. Two-layer testing

### 12.1. Testing the SQL generation function

Since a provider does not execute JDBC, it can be called directly to verify SQL shape. Example with JUnit 5:

```java
@Test
void searchKeepsValuesAsPlaceholders() {
    AccountSearchCriteria criteria = new AccountSearchCriteria(
            "ACTIVE", "%An%", AccountSort.NAME);

    Map<String, Object> parameters = Map.of(
            "criteria", criteria,
            "limit", 20,
            "offset", 0L);

    String sql = AccountSqlProvider.search(parameters);

    assertTrue(sql.contains("#{criteria.status}"));
    assertTrue(sql.contains("#{criteria.namePattern}"));
    assertTrue(sql.contains("#{limit}"));
    assertFalse(sql.contains("ACTIVE"));
    assertFalse(sql.contains("%An%"));
}
```

Cases to cover include no filters, each individual filter, multiple filters present together, each sort type, an empty list, and a multi-element list.

You can normalize whitespace when comparing SQL shapes so tests do not fail merely because the builder wraps lines differently. Do not normalize to the point of losing meaningful parentheses or operators.

Another useful test is replacing a search value with a string containing quotes and verifying the SQL keeps the same shape and uses placeholders. This catches accidental value concatenation into SQL at the provider layer.

### 12.2. Testing the real mapper

String tests do not prove MyBatis binds parameters properly or that the database accepts the SQL. Integration tests should be added:

| Case | What to verify |
| --- | --- |
| Filter by status and name | Only matching rows returned, with all properties populated |
| No filters | Full dataset pagination behavior matches contract |
| Sort by name | Order is right and stable when names collide |
| Pagination | Limit and offset are bound with right types, no unintended overlap |
| Empty ID list | Empty result, does not scan entire table |
| Multi-element IDs | Indexed placeholders resolve properly |
| Value containing quotes | Treated as data, does not alter SQL structure |
| No results | Returns an empty list per Mapper contract |

When using multiple dialects, test the corresponding SQL branches in an appropriate environment. An alternative test database does not automatically guarantee pagination clauses or data types behave like the deployment DBMS.

## 13. Diagnosing common errors

| Symptom | Possible cause |
| --- | --- |
| Provider method not found | Wrong `type`, wrong `method`, unsuitable method, or ambiguous overloads |
| SQL generated but binding fails | Placeholder uses a name different from `@Param`, or wrong property path |
| `ClassCastException` inside provider | Wrong object type assumed in the parameter map |
| SQL error on empty list | Generates `IN ()` or omits expression after `IN` |
| Results missing properties | Incompatible aliases and result mapping |
| User values appear directly in SQL | Provider concatenates data instead of returning placeholders |
| Intermittent failures under high load | Shared mutable builder or state mutated across calls |
| SQL is valid but query is slow | Execution plan, indexes, rows scanned, or predicate shape issue |

When diagnosing, observe both the final SQL and the bound parameter list via the application's appropriate logging configuration. Do not just print the provider string and conclude the system bound every value properly.

## 14. Key takeaways

`@SelectProvider` shifts responsibility for building SQL structure to a Java method, while MyBatis still handles placeholder parsing, parameter binding, and result mapping. The parameter naming contract must stay consistent across Mapper, provider, and returned SQL string.

Keep providers focused solely on SQL generation, use structural snippets controlled by the application, bind data with `#{...}`, define empty inputs explicitly, and test both the SQL string and the real mapper. When Java branches express a query more clearly, a provider is a useful choice; when XML expresses mapping or dynamic SQL more readably, XML can be used in the same module.
