# Allowlists for Column Names, Table Names, and Sort Directions

MyBatis supports binding values with `#{...}`, but table names, column names, and keywords such as `ASC` and `DESC` are structural elements of SQL. They cannot be treated like ordinary search values.

If an application lets a client send a raw column name or an `ORDER BY` clause and inserts it via `${...}`, external data can become SQL syntax. The proper control is to accept a business choice, validate it against a per-use-case allowlist, and map it to server-owned SQL fragments.

## 1. Binding values differs from choosing SQL structure

Example that is safe regarding value binding:

```xml
WHERE customer_id = #{customerId}
```

MyBatis generates a JDBC parameter slot and passes the value separately. Special characters inside the value are not treated as statement structure the way direct string concatenation would.

However:

```xml
ORDER BY #{sortColumn}
```

does not mean "select the column whose name is in `sortColumn`". Depending on position, the database may treat it as a constant value or reject the syntax. Likewise, table names cannot be bound as values:

```xml
FROM #{tableName}
```

Direct substitution:

```xml
ORDER BY ${sortColumn} ${direction}
```

again injects content into SQL text. If these two variables come directly from the request, the client is no longer merely picking a column and sort direction; the client is influencing syntax.

| Input type | Handling approach |
|---|---|
| ID, status, amount, date | Validate type/business rules and bind with `#{...}` |
| Sort field key | Map through the use case's allowlist |
| Sort direction | Accept only a finite set of choices such as `ASC`/`DESC` |
| Dataset or physical table | Select via a server-controlled API/registry with authorization checks |
| Arbitrary SQL expression from client | Never accept as a standard business query parameter |

An allowlist is a list of permitted choices, not merely an expression checking whether a string looks like an identifier.

## 2. Clients send business keys, not SQL names

An order search API might accept:

```text
sort=createdAt
direction=desc
```

The server maps:

```text
createdAt   → o.created_at
totalAmount → o.total_amount
id          → o.id
```

The client does not need to know the alias `o`, snake_case column names, or the physical schema. As a result, renaming a database column does not necessarily break the API contract.

Allowlists must be tied to each use case. A field valid for an admin screen is not automatically valid for a user API. A column that exists in the database is also not automatically allowed to be read, filtered, or sorted from every endpoint.

### Regex cannot replace an allowlist

A check like:

```text
[A-Za-z_][A-Za-z0-9_]*
```

may exclude many syntax characters, yet still accept a sensitive column name or an out-of-scope table. It checks form only, not permissions or business meaning.

Reading `information_schema` and allowing every existing column has the same problem. Database metadata is not a public data-access policy.

## 3. Convert inputs into enums at the application boundary

Java example using case-sensitive keys for sort fields:

```java
package com.example.order.query;

import java.util.Map;

public enum OrderSortField {
    CREATED_AT,
    TOTAL_AMOUNT,
    ID;

    private static final Map<String, OrderSortField> PUBLIC_KEYS = Map.of(
        "createdAt", CREATED_AT,
        "totalAmount", TOTAL_AMOUNT,
        "id", ID
    );

    public static OrderSortField fromRequest(String value) {
        if (value == null) {
            return CREATED_AT;
        }

        String key = value.trim();
        OrderSortField field = PUBLIC_KEYS.get(key);
        if (field == null) {
            throw new IllegalArgumentException("Unsupported order sort field");
        }
        return field;
    }
}
```

Sort direction has only two choices:

```java
package com.example.order.query;

import java.util.Locale;

public enum SortDirection {
    ASC,
    DESC;

    public static SortDirection fromRequest(String value) {
        if (value == null) {
            return DESC;
        }

        switch (value.trim().toLowerCase(Locale.ROOT)) {
            case "asc":
                return ASC;
            case "desc":
                return DESC;
            default:
                throw new IllegalArgumentException(
                    "Unsupported sort direction"
                );
        }
    }
}
```

The policy in this example is:

- Missing value uses a defined default.
- Empty string or invalid choice is rejected.
- Sort direction is case-insensitive; field keys follow exact public keys.
- Never coerce an unknown SQL string into something "close" to a valid option.

`trim()` or case folding only implements the chosen normalization policy. They are not SQL injection removal mechanisms. What matters is that the final value belongs to the declared finite set.

Values converted to enums must be retained throughout the call path; never revert to using the raw request string in a later step.

## 4. Use `<choose>` to generate fixed `ORDER BY` segments

The mapper accepts enums, not a free-form SQL fragment:

```java
package com.example.order.persistence.mybatis;

import java.util.List;

import com.example.order.query.OrderSortField;
import com.example.order.query.SortDirection;
import org.apache.ibatis.annotations.Param;

public interface OrderSearchMapper {
    List<OrderSummaryRow> search(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("sort") OrderSortField sort,
        @Param("direction") SortDirection direction,
        @Param("limit") int limit,
        @Param("offset") long offset
    );
}
```

Illustrative XML for a database supporting `LIMIT/OFFSET`, such as PostgreSQL:

```xml
<mapper namespace="com.example.order.persistence.mybatis.OrderSearchMapper">
  <resultMap id="summary"
             type="com.example.order.persistence.mybatis.OrderSummaryRow">
    <id property="id" column="id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="createdAt" column="created_at"/>
  </resultMap>

  <select id="search" resultMap="summary">
    SELECT o.id, o.status, o.total_amount, o.created_at
    FROM orders o
    WHERE o.tenant_id = #{tenantId}
    <if test="status != null">
      AND o.status = #{status}
    </if>
    ORDER BY
    <choose>
      <when test="sort.name() == 'TOTAL_AMOUNT'">
        o.total_amount
      </when>
      <when test="sort.name() == 'ID'">
        o.id
      </when>
      <otherwise>
        o.created_at
      </otherwise>
    </choose>
    <choose>
      <when test="direction.name() == 'ASC'">ASC</when>
      <otherwise>DESC</otherwise>
    </choose>
    <if test="sort.name() != 'ID'">
      , o.id DESC
    </if>
    LIMIT #{limit} OFFSET #{offset}
  </select>
</mapper>
```

Before calling the mapper, the service ensures `sort` and `direction` are non-null and within the published values; `limit` is positive and capped at a maximum, and `offset` is non-negative. `OrderSummaryRow` has properties matching the `resultMap`.

`<otherwise>` in the example is a fixed branch for the already-normalized default enum, not a way to accept arbitrary strings sent by the client. Unknown choices were rejected before reaching the mapper. When adding a new enum value, update the allowlist, SQL, and tests together to avoid accidentally falling into the default branch with the wrong meaning.

The tie-breaker `o.id DESC` makes ordering deterministic when timestamps or amounts are equal. The tie-breaker direction here is fixed by design; it is not a client-supplied string.

Every column and keyword in `ORDER BY` is decided by the SQL author. Tenant, status, and pagination data continue to go through binding.

## 5. When `${}` is genuinely needed for identifiers

An enum holding fixed SQL fragments can be designed:

```java
public enum ApprovedOrderColumn {
    CREATED_AT("o.created_at"),
    TOTAL_AMOUNT("o.total_amount");

    private final String sql;

    ApprovedOrderColumn(String sql) {
        this.sql = sql;
    }

    public String getSql() {
        return sql;
    }
}
```

A mapper accepting that exact enum type can reference the property containing the fixed string. However, maintain these safeguards:

1. No constructor or setter accepts SQL from a request.
2. Every fragment is reviewed as SQL code.
3. Never pass the original request string into another variable for interpolation.
4. Call sites have no bypass accepting an arbitrary map or SQL string.
5. Null and default-value contracts are explicit.

`<choose>` usually keeps the set of SQL fragments directly visible in XML and avoids identifier interpolation. An enum holding fragments can be suitable when sharing choices across many statements, but it is never a reason to introduce `${rawInput}`.

Identifier quoting does not replace an allowlist either. Quoting a column name may partially address dialect syntax, yet still allow selecting a forbidden column. Different databases also have different quoting rules and identifier handling.

## 6. Table names: choose the dataset first, choose the SQL second

An API should not directly accept:

```text
tableName=orders_archive_2025
```

and insert it into:

```xml
FROM ${tableName}
```

A cleaner design is to accept a business selection:

```text
dataset=current
```

or a published archive option. The server verifies:

- Is the dataset in the supported list?
- Is the caller authorized to view that dataset?
- Which tenant and data constraints still apply?
- Which target database/table implements this contract?

### Small table set: select a method with fixed SQL

Example:

```java
public enum OrderDataset {
    CURRENT,
    ARCHIVE_2025
}
```

The orchestration layer selects the mapper method based on the enum:

```java
switch (dataset) {
    case CURRENT:
        return mapper.searchCurrent(tenantId, criteria);
    case ARCHIVE_2025:
        return mapper.searchArchive2025(tenantId, criteria);
    default:
        throw new IllegalArgumentException("Unsupported dataset");
}
```

The two corresponding statements have fixed `FROM orders` and `FROM orders_archive_2025`. The enum is constructed from a public key map similar to sort fields; null or unknown keys must be handled before the `switch`.

The archive example is an illustrative structure, not a requirement to auto-generate tables per year. Both datasets must have explicit column, filter, and access-permission contracts; do not assume archive tables match the current table identically.

### Many partitions or shards: use a trusted registry

If there are many physical tables, the server can maintain a registry mapping a validated selection to a provisioned target table. The registry must be system-controlled, never populated by accepting raw table names from the client.

An integer "year" within an allowed range does not prove the caller is authorized to access that year's data. Nor should every table visible to the database account be allowed.

If routing changes SQL or datasource, evaluate caching and session lifecycle at the same time. Rewriting a table name too late in a plugin can leave cache keys describing the pre-routing query.

## 7. Structural allowlists do not replace authorization

A column can be valid SQL yet still disallowed in a given context:

- Regular users must not sort by an internal risk score.
- An endpoint must not select a table holding administrative data.
- One tenant must not access another tenant's archive.
- A list API must not trigger an expensive calculation merely because the expression exists.

Therefore, checks can proceed in two steps:

```text
Is the key part of the endpoint's capabilities?
    → Is the caller allowed to use that option in this context?
        → Map to fixed SQL and execute with mandatory filters.
```

`tenant_id = #{tenantId}` must still be kept in every query branch requiring tenant isolation. Selecting the right table name does not add this predicate automatically.

A least-privilege database account helps limit impact when mistakes happen, but does not replace application-level validation and allowlists.

## 8. Column names for filtering and projection also need their own contracts

The same column is not necessarily allowed for reading, filtering, and sorting alike. Three distinct selection sets may be needed:

```text
Returned fields:
    id, orderNumber, totalAmount

Filter fields:
    status, createdAfter

Sort fields:
    createdAt, totalAmount, id
```

If building a generic filter, do not control only column names. Control operators, value types, and binding methods as well. Never accept a raw expression like `column operator value` and concatenate it into SQL.

For example, the `createdAfter` choice can map to a fixed predicate:

```xml
AND o.created_at &gt;= #{createdAfter}
```

The client selects a business capability; the server decides the column, operator, and how the value is passed.

Optional projections should also not be built from a comma-separated list of column names sent by the client. If needed, accept a list of keys, validate each key, cap the item count, and construct the list from allowed SQL fragments.

## 9. Multiple sort conditions must be modeled structurally

Instead of accepting:

```text
sort=created_at desc,total_amount asc
```

accept a list of objects:

```json
[
  { "field": "createdAt", "direction": "desc" },
  { "field": "totalAmount", "direction": "asc" }
]
```

Each `field` and `direction` goes through the same allowlist process. In addition, you should:

- Limit the number of criteria, based on actual endpoint needs.
- Define how duplicate fields are handled.
- Add a deterministic tie-breaker if needed.
- Allow only combinations with acceptable cost.
- Preserve the order of criteria clearly.

If supporting `NULLS FIRST`, `NULLS LAST`, collation, or computed expressions, those choices must also be modeled separately or mapped to fixed templates. Do not widen the `direction` field into an arbitrary SQL string.

## 10. Misleading defenses

| Practice | Limitation |
|---|---|
| Restricting choices via a UI dropdown only | Clients can send requests directly |
| Stripping single quotes | SQL identifiers and clauses do not rely solely on single quotes |
| Blocking keywords via a blocklist | Syntax, comments, and dialects make the block set hard to complete |
| Checking names for letters, digits, underscores only | Does not prove the field/table is authorized |
| Escaping names then using `${...}` | Does not solve authorization or semantics; rules also vary by dialect |
| Using `#{column}` as a column name | Binding a value is not selecting an identifier |
| Checking allowlist but using original request string | The SQL path still receives untrusted input |
| Allowing every column found in metadata | Schema is not a public access contract |

A common mistake is validating the normalized string while inserting the raw string. After validation, pass only the choice converted into a trusted type or structure.

Do not try to "sanitize" arbitrary strings into identifiers. If a key is not in the supported set, rejecting it is clearer and easier to verify.

## 11. Handling errors without turning SQL errors into validation

Invalid choices should be rejected before calling the mapper. Do not try running a client-sent column name and catching "column not found" errors to decide whether the key is valid.

Client responses can state that the parameter is unsupported or list allowed public keys. Never return stack traces, full SQL, physical schema, or connection details.

If logging rejected values, use appropriate logging mechanisms and bound logged data per application policy. Very long strings or control characters must not make logs unreadable or cause unintended load.

You can track validation failure counts and endpoint names to spot integration bugs or unusual inputs without turning entire payloads into metric labels.

## 12. Testing along the key-to-SQL conversion boundary

### Testing the allowlist parser

| Input | Result per example |
|---|---|
| Missing sort | `CREATED_AT` |
| `createdAt` | `CREATED_AT` |
| `totalAmount` | `TOTAL_AMOUNT` |
| `o.created_at` | Rejected |
| `createdAt DESC` | Rejected |
| `createdAt, id` | Rejected |
| Empty string | Rejected |
| Direction `ASC` or `asc` | `ASC` |
| Direction `DESC NULLS LAST` | Rejected |
| Direction with comments or delimiters | Rejected |

Tests should prove rejected inputs do not cause the mapper to be called. Do not merely assert a helper returns false while ignoring how callers use that result.

### Integration tests for the mapper

- Each enum generates the expected column and direction.
- Result ordering is deterministic even when sort values tie.
- Tenant and mandatory predicates remain in all branches.
- Filter values remain bound and never appear as SQL syntax.
- Limit and offset are validated before execution.
- Allowed datasets select the right statement; unauthorized datasets are rejected.

Test data should include multiple rows with differing timestamps, IDs, and totals. If all rows happen to share the same order across every column, tests may fail to detect incorrect sorting.

### Testing actual call paths

Verify that the request handler, service, and adapter preserve the normalized choices end-to-end. A test calling the mapper directly with a valid enum does not prove the endpoint has no other path passing a raw string into `${...}` in another statement.

If using plugins for routing or SQL transformation, add cache scenarios and appropriate plugin-order tests. A working allowlist at one point does not prove every query path passed through it.

## 13. Keep the option set small and intentional

Every permitted column, table, or expression is a capability the endpoint commits to providing. Adding an option requires evaluating semantics, access permissions, data types, ordering, and query cost.

With MyBatis, the clear approach is binding values with `#{...}`, while selecting SQL structure from fixed branches or fragments controlled by the server. Public keys pass through allowlists and access policies before becoming statements; request strings must never become arbitrary table names, column names, or SQL clauses.