# Binding Values with `#{...}` to Mitigate SQL Injection

In MyBatis, `#{...}` is the standard way to pass **values** into a SQL statement through JDBC's binding mechanism. For statements using `PreparedStatement`, MyBatis generates `?` placeholders in the SQL and passes values separately through a `TypeHandler`.

Separating SQL structure from values is the foundation for mitigating SQL injection. User-supplied strings may contain quotes or look like SQL expressions, yet they are still transmitted as values rather than concatenated into the statement syntax.

This practice must be applied consistently across XML, annotations, providers, and SQL-building components. It also has clear boundaries: value binding does not automatically solve dynamic column names, data authorization, or raw SQL fragments concatenated elsewhere.

## 1. SQL injection occurs when data becomes SQL structure

Consider an unsafe pattern:

```xml
<!-- Do not use untrusted data this way. -->
<select id="unsafeFindByName" resultType="map">
  SELECT id, display_name
  FROM account
  WHERE display_name = '${displayName}'
</select>
```

`${displayName}` substitutes content directly into the SQL string. If the input contains quotes and other syntax elements, the database may interpret them as part of the statement rather than just the name to search for.

The issue is not limited to a specific "bad" string. The design that allows data to alter syntax is the root cause. Even a valid name like `O'Reilly` demonstrates that manual string concatenation fails to preserve value boundaries.

Do not aim to detect every attack-looking string. Choose an API that keeps data strictly in value positions from the start.

## 2. `#{...}` creates placeholders and bindings

The standard approach for an exact match query by name:

```xml
<select id="findByDisplayName" resultMap="accountSummaryMap">
  SELECT
    a.id,
    a.display_name,
    a.state
  FROM account a
  WHERE a.tenant_id = #{tenantId}
    AND a.display_name = #{displayName}
</select>
```

Conceptually, the SQL sent over JDBC looks like:

```sql
SELECT a.id, a.display_name, a.state
FROM account a
WHERE a.tenant_id = ?
  AND a.display_name = ?;
```

MyBatis selects a `TypeHandler` to pass values to their corresponding positions. The database is not asked to interpret the name's content as a SQL condition fragment.

This can be visualized as:

```text
SQL:       ... tenant_id = ? AND display_name = ?
Values:    [tenantId, displayName]
             |          |
             +----------+--> bound by position and type
```

Do not manually add single quotes around values before passing them to the mapper. Likewise, do not manually escape quotes in user names just to "help" `#{...}`. Doing so can corrupt valid data instead of increasing safety.

## 3. Keep the right statement type

The mechanism above applies to regular statements using `PreparedStatement`, which is the standard usage in MyBatis.

Do not switch value queries to `statementType="STATEMENT"` and assume placeholders are still bound the same way. `Statement`, `PreparedStatement`, and `CallableStatement` have different contracts.

With stored procedures, parameters can pass through `CallableStatement`, but having a procedure receive a bound value does not prove all SQL inside the procedure is safe. If the procedure concatenates that value into dynamic SQL, the data/structure boundary can still be broken inside that layer.

The principle must hold all the way to where the final SQL is constructed and executed, not just at the mapper entry point.

## 4. `#{...}` and `${...}` are not interchangeable

| Syntax | Mechanism | Preferred usage |
|---|---|---|
| `#{value}` | Creates placeholders and binds values via the appropriate JDBC mechanism | Values in conditions, inserts/updates, limits if the vendor supports binding at that position |
| `${text}` | Substitutes text directly into the SQL string | Only structural fragments strictly controlled by the system; never pass untrusted data directly |

Some examples:

```xml
<!-- Value: use binding. -->
WHERE a.id = #{id}

<!-- Unsafe when name comes from untrusted input. -->
WHERE a.display_name = '${name}'

<!-- Does not turn a column name into an identifier via binding. -->
ORDER BY #{columnName}
```

In the last example, `#{columnName}` is a value. It does not mean "use the column whose name equals this string". The database may treat it as a value expression or raise an error depending on position and vendor.

Similarly, table names are not resolved via `FROM #{tableName}`. Structural elements require a different design, typically choosing from allowed static SQL branches.

## 5. Do not put SQL quotes around placeholders

Incorrect:

```xml
WHERE a.display_name = '#{displayName}'
```

Quotes belong to SQL syntax and turn the inner content into a string literal; that is not how a JDBC parameter is declared. The result may be SQL without a placeholder at the intended position and an error during binding.

Correct:

```xml
WHERE a.display_name = #{displayName}
```

Similarly for INSERT:

```xml
<insert id="insertAccount">
  INSERT INTO account (
    tenant_id, display_name, state
  ) VALUES (
    #{tenantId}, #{displayName}, #{state}
  )
</insert>
```

String values do not need separate quotes in XML. MyBatis and the driver handle passing them as typed data.

## 6. Name parameters explicitly with `@Param`

Mappers with multiple parameters should declare explicit names:

```java
public interface AccountQueryMapper {
    List<AccountSummary> findByDisplayName(
        @Param("tenantId") long tenantId,
        @Param("displayName") String displayName
    );
}
```

The XML uses the exact names:

```xml
WHERE a.tenant_id = #{tenantId}
  AND a.display_name = #{displayName}
```

If passing a named object:

```java
List<AccountSummary> search(
    @Param("tenantId") long tenantId,
    @Param("criteria") AccountSearchCriteria criteria
);
```

then access its properties according to that contract:

```xml
WHERE a.tenant_id = #{tenantId}
<if test="criteria.state != null">
  AND a.state = #{criteria.state}
</if>
```

Explicit naming helps prevent binding the wrong property or relying on implicit parameter names that are hard to maintain. It does not replace authorization checks or value validation.

## 7. Dynamic SQL still uses binding for values

Dynamic SQL does not mean concatenating data into raw SQL. You can select static structural fragments and bind each value:

```xml
<select id="searchAccounts" resultMap="accountSummaryMap">
  SELECT a.id, a.display_name, a.state
  FROM account a
  WHERE a.tenant_id = #{tenantId}
  <if test="state != null and state != ''">
    AND a.state = #{state}
  </if>
  <if test="displayName != null and displayName != ''">
    AND a.display_name = #{displayName}
  </if>
  ORDER BY a.id
</select>
```

Each branch adds a developer-defined structure. Input content still flows through placeholders.

The tenant condition in this example is mandatory. Do not wrap it in an `<if>` where missing `tenantId` means dropping the tenant restriction. The service must obtain a valid tenant context and reject calls that violate the contract.

Similarly, update/delete queries must keep their required scoping conditions. Safe binding does not stop an `UPDATE` missing a `WHERE` clause from affecting too many rows.

## 8. `LIKE` searches: syntactic safety differs from wildcard semantics

You can bind a pattern:

```xml
WHERE a.display_name LIKE #{pattern}
```

In Java:

```java
String pattern = "%" + keyword + "%";
```

Or use `<bind>` to construct a value and bind that value:

```xml
<bind name="namePattern" value="'%' + keyword + '%'"/>
WHERE a.display_name LIKE #{namePattern}
```

These approaches do not place `keyword` into SQL structure. However, `%` and `_` inside `keyword` still carry wildcard semantics under database `LIKE` rules.

If the API allows users to intentionally search with wildcards, that may be the desired behavior. If literal string matching is required, wildcards must be escaped according to the vendor's contract.

For example, using `!` as the escape character, prepare the value:

```java
static String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String pattern = "%" + escapeLikeLiteral(keyword) + "%";
```

And the corresponding SQL, for instance on PostgreSQL:

```xml
WHERE a.display_name LIKE #{pattern} ESCAPE '!'
```

Verify the syntax and escaping rules on the target database. Escaping wildcards serves search semantics; it is not a replacement for binding to prevent SQL injection.

Overly broad search strings can still read huge amounts of data. Length limits, page sizes, and query timeouts are separate resource requirements.

## 9. `IN` with multiple values: use `foreach` and bind each element

Do not concatenate a comma-separated string of IDs from a request into `IN (${ids})`. Instead, accept a properly typed collection and generate a placeholder for each element:

```xml
<select id="findAccountsByIds" resultMap="accountSummaryMap">
  SELECT a.id, a.display_name, a.state
  FROM account a
  WHERE a.tenant_id = #{tenantId}
  <choose>
    <when test="ids != null and ids.size() > 0">
      AND a.id IN
      <foreach collection="ids"
               item="id"
               open="(" separator="," close=")">
        #{id}
      </foreach>
    </when>
    <otherwise>
      AND 1 = 0
    </otherwise>
  </choose>
  ORDER BY a.id
</select>
```

In this example, a null/empty list means returning no rows. The service may also return an empty list immediately or reject the input, depending on the contract.

What must be avoided is dropping the ID condition completely when the collection is empty and accidentally widening the query. For write operations, that mistake can affect rows in bulk even though every value was properly bound.

`IN (#{ids})` also does not automatically expand a collection into multiple SQL values. Use the appropriate collection construct or an explicitly designed JDBC/vendor array type.

Also limit collection size and account for driver/database parameter limits. Binding does not make an enormous list cheap.

## 10. `ORDER BY` and dynamic identifiers must be chosen from an allowlist

If the API supports sorting by name or by ID, choose from static branches:

```xml
<choose>
  <when test="sort == 'NAME_ASC'">
    ORDER BY a.display_name ASC, a.id ASC
  </when>
  <when test="sort == 'NAME_DESC'">
    ORDER BY a.display_name DESC, a.id ASC
  </when>
  <otherwise>
    ORDER BY a.id ASC
  </otherwise>
</choose>
```

The service should map the request value to an enum or a defined set of choices. Each choice maps to structure owned by the application.

Do not use directly:

```xml
ORDER BY ${sortFromRequest}
```

An input containing only letters and underscores does not prove the user is permitted to select arbitrary columns or expressions. An allowlist controls both syntax and feature surface.

For dynamic tables or schemas, map from a business selection to a controlled and properly configured identifier. Never treat a client-supplied table name as a normally bindable value.

## 11. Annotations must also keep structure and values separate

Mapper annotations are safe under the same principle:

```java
@Select("""
    SELECT id, display_name, state
    FROM account
    WHERE tenant_id = #{tenantId}
      AND display_name = #{displayName}
    """)
List<AccountSummary> findByDisplayName(
    @Param("tenantId") long tenantId,
    @Param("displayName") String displayName
);
```

Text blocks in this example require a Java version that supports them; standard Java strings can be used if the project does not use this syntax.

A provider should also return SQL structure containing placeholders:

```java
public final class AccountSqlProvider {
    public String findByDisplayName() {
        return "SELECT id, display_name, state FROM account "
            + "WHERE tenant_id = #{tenantId} "
            + "AND display_name = #{displayName}";
    }
}
```

Concatenating constant SQL strings in this example does not put input into statement structure. Risk arises when a provider concatenates `displayName`, conditions, or untrusted fragments directly into the returned SQL.

Once a provider has concatenated input into raw SQL, executing the result via MyBatis cannot repair that broken boundary.

## 12. Java types, `TypeHandler`, and null still need to be right

`#{...}` does not mean every value is converted into a string. MyBatis uses Java types and `TypeHandler`s to pass data according to the JDBC contract.

Declaring a JDBC type may be necessary at nullable positions:

```xml
<update id="updateDisplayName">
  UPDATE account
  SET display_name = #{displayName,jdbcType=VARCHAR}
  WHERE tenant_id = #{tenantId}
    AND id = #{id}
</update>
```

`VARCHAR` is only appropriate if the column type and actual contract match. Do not apply a single JDBC type to all parameters merely to suppress driver errors.

Null also has distinct SQL semantics:

```sql
column = NULL
```

is not a null-checking equivalent of `IS NULL`. If the API needs to find missing values, write a SQL branch with the appropriate semantics. This is query correctness, distinct from whether a value is safely bound.

A custom `TypeHandler` should transform values. If it or another component starts building and executing SQL from data, that new SQL must again be reviewed under the structure-vs-value separation principle.

## 13. Binding does not replace input validation

Input validation is still necessary to uphold contracts and control resources:

| Input type | Checks that may be needed |
|---|---|
| ID | Valid type, value domain, and access permission |
| State | Within the set of states allowed by the API |
| Search string | Length, null/empty handling, and wildcard semantics |
| Page size | Positive number, maximum limit |
| ID collection | Maximum element count, null/empty, duplicates if relevant |
| Sort | A structural choice from an allowlist |

Do not use blacklists like "forbid the word SELECT" or "strip all quotes" as a primary defense. Such rules neither cover all SQL syntax nor preserve valid data.

A name containing a quote is not inherently malicious data. A letters-only string does not automatically authorize selecting a sensitive table or column.

## 14. Binding does not replace data authorization

The following query uses binding yet can still permit reading the wrong account:

```xml
WHERE a.id = #{id}
```

If users may only read accounts within a specific tenant or scope, the query or relevant control mechanism must enforce it:

```xml
WHERE a.tenant_id = #{tenantId}
  AND a.id = #{id}
```

`tenantId` must come from a trusted context by design, rather than being copied straight from the request and treated as authorization.

Logical parentheses also matter. For example, searching by name or email within a tenant must maintain proper grouping:

```xml
WHERE a.tenant_id = #{tenantId}
  AND (
    a.display_name = #{term}
    OR a.email = #{term}
  )
```

Binding does not fix `AND`/`OR` precedence bugs, missing permission predicates, or choosing an overly broad statement by mistake.

## 15. Review the entire SQL construction pipeline

An XML mapper using `#{...}` can still be affected by another component:

- A plugin appending tenant or pagination predicates from an uncontrolled string.
- A provider accepting a raw SQL fragment from a request.
- A DSL API or SQL builder allowing injection of raw expressions/fragments.
- A stored procedure building dynamic SQL via string concatenation.
- Configuration or a value stored in the database fed back into `${...}`.

Data fetched from the database does not automatically become trusted structure. It may have originated from a user during an earlier write. When stored content is concatenated into SQL on a later read, the risk remains.

Reviews must trace from the input source down to the final execution boundary. Binding at an outer layer does not protect new SQL built unsafely at a downstream layer.

## 16. Test with quoted data and syntax-like strings

A useful test dataset includes:

- Normal names.
- Valid names containing quotes, such as `O'Reilly`.
- Test strings shaped like `x' OR '1'='1`, used as test data.
- Unicode and empty/null values per contract.
- Two tenants with identical name values to verify scope isolation.

For an exact-match query by name, the expectation is that only rows with that exact value within the allowed scope are returned. The query is expected not to return multiple rows merely because the content looks like a SQL condition.

If the API layer rejects certain strings per business rules, you can still test the mapper directly in an integration environment to confirm binding. The goal is to verify the data access boundary itself, not only the validation layer in front of it.

Do not use real production data or external targets to run these tests. Isolated schemas and test fixtures are sufficient to verify behavior.

## 17. `BoundSql` checks and execution tests complement each other

For a statement with two values, you can verify that two different inputs produce the same SQL structure:

```java
MappedStatement statement = configuration.getMappedStatement(
    "example.account.AccountQueryMapper.findByDisplayName"
);

Map<String, Object> normalParameters = new HashMap<>();
normalParameters.put("tenantId", 7L);
normalParameters.put("displayName", "Mai");

Map<String, Object> unusualParameters = new HashMap<>();
unusualParameters.put("tenantId", 7L);
unusualParameters.put("displayName", "x' OR '1'='1");

BoundSql normal = statement.getBoundSql(normalParameters);
BoundSql unusual = statement.getBoundSql(unusualParameters);

// Assertions per the project's testing framework:
// normal.getSql() equals unusual.getSql().
// unusual has two corresponding ParameterMappings.
// The displayName string is not directly inserted into unusual.getSql().
```

This is a useful structural check, though it does not prove the driver binds and the query executes properly across all paths.

Integration tests with real mappers should verify:

| Scenario | What to confirm |
|---|---|
| Name with quotes | Reads exact literal value, no syntax error from string concatenation |
| Syntax-like string | Does not widen result set beyond defined predicate |
| Two tenants with same name | Does not return rows from the other tenant |
| `IN` with multiple elements | Each element is bound; empty list does not widen query |
| `LIKE` with `%`/`_` | Matches wildcard or literal semantics chosen by the API |
| Invalid sort | Rejected or falls back to safe choice per contract |
| Dynamic SQL branches | All values in all branches preserve proper binding |
| Provider/plugin | Final SQL does not turn untrusted data into structure |

If plugins further transform `BoundSql`, inspect at the appropriate stage or execute end-to-end to cover those transformations as well.

## 18. Logs and error messages must not expose unintended data

When diagnosing issues, the statement ID, query branch, parameter count, and data types are usually enough to isolate the problem. Logging raw names, emails, tokens, or sensitive data is not always necessary.

Some tools display interpolated SQL for readability. That display format does not prove JDBC executed via string concatenation; inspect the actual binding mechanism. Conversely, a log with question marks does not guarantee a downstream plugin or procedure did not construct new SQL differently.

Never return raw database error messages to the client as a default error interface. Schema and SQL details may serve internal diagnostics, whereas responses must adhere to the application's error contract.

These are additional information-handling requirements. They do not replace fixing a place where input is concatenated into SQL.

## 19. Complementary layers play their own roles

Binding can be combined with:

- Least-privilege database permissions for the application account.
- Separating migration/generator accounts from request-serving accounts if required by design.
- Query resource and input size limits.
- Authorization by use case and data scope.
- Reviewing raw SQL fragments, plugins, and providers.

Disabling multi-statement execution in a single call, if the driver offers such an option, is not a substitute for binding. Merely altering a condition in a single `SELECT` can already cause unauthorized data reads without needing a second statement.

Do not treat using MyBatis as a blanket guarantee against all SQL injection. Safety depends on how the application uses every SQL construction and execution point.

## 20. Common mistakes and fixes

| Pattern or assumption | Fix |
|---|---|
| `WHERE name = '${name}'` | Use `WHERE name = #{name}` for values |
| `WHERE name = '#{name}'` | Remove SQL quotes around the placeholder |
| `IN (${ids})` receiving a request string | Accept a typed collection and bind each element with `foreach` |
| `ORDER BY #{column}` to select a column | Choose static SQL branches from an allowlist |
| `ORDER BY ${requestSort}` | Do not inject structural input directly; use controlled mapping/`choose` |
| Provider concatenating user content | Return SQL structure with corresponding placeholders |
| Stripping quotes from all inputs | Preserve valid data and use binding; validate by business semantics |
| Dropping condition when tenant is empty | Reject invalid context or handle under a safe contract |
| Auditing only mapper XML | Also audit plugins, providers, DSLs, and SQL inside procedures |
| All values bound, so permissions are fine | Separately verify tenant, ownership, and `AND`/`OR` logic |

When fixing an unsafe location, search for similar SQL-building paths across related code. Fixing the principle at the right layer is better than replacing one pattern while leaving other variants concatenating data.

## 21. Practical guiding rules

Use `#{...}` for values in statements that have proper binding mechanisms, keep SQL structure controlled by the application, and select dynamic identifiers from allowed choices. Never put quotes around placeholders and never manually escape strings as a substitute for binding.

Separately verify validation, authorization, and resource limits. Test with quoted data, syntax-like strings, and real dynamic SQL branches to prove inputs continue to be treated strictly as values all the way to the execution boundary.