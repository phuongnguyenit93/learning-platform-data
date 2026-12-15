# Native query parameters: parameterizing raw SQL in ORMs and Hibernate

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish ORM-language queries (**JPQL/HQL**) from raw SQL queries (**native queries**), and explain why both can suffer injection if untrusted data strings are concatenated.
2. Use **bind parameters** when calling `EntityManager.createNativeQuery`, Hibernate `Session.createNativeQuery`, and Spring Data JPA `@Query(nativeQuery = true)`.
3. Recognize differences between **positional parameters** and **named parameters**, especially portability limits of named syntax in native SQL under Jakarta Persistence.
4. Build queries with dynamic filters, `IN` lists, `LIKE` searches, pagination, and `ORDER BY` without letting data become SQL structure.
5. Test binding, tenant access control, data types, query results, and **second-order SQL injection** risks in tasks that read back stored data.

This lesson belongs to the **ORM and HQL** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defense. The direct topic here is **Native query parameters**: passing values separately from SQL syntax even when using an ORM.

## 1. Using an ORM does not mean every SQL statement is safe

An ORM (*Object-Relational Mapping*) lets developers work with entities and associations instead of writing every SQL query manually. In the Java ecosystem, you commonly encounter:

- **JPQL**: Jakarta Persistence Query Language, querying mapped entities and properties.
- **HQL**: Hibernate Query Language, Hibernate's query language with extensions beyond JPQL depending on version.
- **Native SQL**: queries written in the actual SQL syntax of the DBMS (PostgreSQL, MySQL, Oracle, SQL Server...), then executed by the ORM/driver.

Examples of expression:

~~~java
// JPQL: UserEntity is the entity name, username is a Java property.
String jpql = """
    SELECT u FROM UserEntity u
    WHERE u.tenantId = :tenantId AND u.username = :username
    """;

// Native SQL: app_users and tenant_id are database table/column names.
String sql = """
    SELECT u.* FROM app_users u
    WHERE u.tenant_id = ? AND u.username = ?
    """;
~~~

Native queries are useful when you need database-specific syntax, specialized SQL functions, CTEs, window functions, complex optimizations, or reports hard to express in JPQL/HQL. Yet switching from JPQL to a native query **does not remove the trust boundary**: data from requests, files, queues, or the database must still pass through binding APIs.

### Three layers to distinguish

| Layer | Security question | Example |
|---|---|---|
| Input validation | Does the value match the type, format, and business domain? | `status` is strictly `active` or `disabled` |
| Parameter binding | Could the SQL parser treat the value as syntax? | `WHERE username = ?` and `setParameter(1, username)` |
| Authorization | Is the caller permitted to access the record? | `tenant_id` constraint from authenticated session |

A native query with proper parameter binding can still return unauthorized data if the tenant condition is forgotten. Conversely, having a tenant condition while concatenating a username into SQL still introduces injection risk.

## 2. Sources, parsers, and sinks in native queries

~~~mermaid
flowchart LR
    A["HTTP / form / JSON / partner"] --> B["Parser and schema validation"]
    B --> C["Business service"]
    D[("Database / cache / queue")] --> C
    C --> E["Fixed SQL text or allowlisted structure"]
    C --> F["Bound values"]
    E --> G["ORM / native query API"]
    F --> G
    G --> H["Driver and SQL engine"]
    H --> I[("Authorized records")]
~~~

What must remain consistent:

1. **SQL text** is built solely from syntax fragments controlled by the application.
2. **Values** supplied by clients or external systems pass through parameter-binding APIs, never interpolated into query text.
3. **Dynamic structures** such as column names, tables, sort directions, or JOIN types are chosen by an allowlist or trusted query builder.
4. **Access permissions** are verified independently, even when the ORM produces valid SQL.

## 3. Root mistake: concatenating strings before calling `createNativeQuery`

The following code is an unsafe example:

~~~java
// WRONG: client-controlled username enters SQL syntax.
String username = request.getUsername();

String sql = "SELECT * FROM app_users " +
    "WHERE tenant_id = " + authenticatedTenantId +
    " AND username = '" + username + "'";

List<?> rows = entityManager.createNativeQuery(sql).getResultList();
~~~

A valid name like `O'Neil` can break syntax, and strings crafted to resemble SQL expressions can alter query logic. Passing the statement through `createNativeQuery` does not make concatenated SQL text safe.

A variant that remains flawed even though part of it is bound:

~~~java
String sql = "SELECT * FROM app_users " +
    "WHERE tenant_id = ? AND username = '" + request.getUsername() + "'";

Query query = entityManager.createNativeQuery(sql);
query.setParameter(1, authenticatedTenantId);
~~~

Here `tenant_id` is bound, yet `username` still enters syntax. Protecting one placeholder does not cover other SQL segments concatenated from untrusted input.

## 4. Basic solution: `EntityManager` with positional parameters

For **native SQL** in Jakarta Persistence, **positional binding** should be preferred when portability across providers matters. Illustrative example with a `UserEntity` mapped to table `app_users`:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.Query;
import java.util.List;

public class UserSearchRepository {
    private final EntityManager em;

    public UserSearchRepository(EntityManager em) {
        this.em = em;
    }

    @SuppressWarnings("unchecked")
    public List<UserEntity> findByName(
            long authenticatedTenantId,
            String username) {

        String sql = """
            SELECT u.*
            FROM app_users u
            WHERE u.tenant_id = ? AND u.username = ?
            """;

        Query query = em.createNativeQuery(sql, UserEntity.class);
        query.setParameter(1, authenticatedTenantId);
        query.setParameter(2, username);

        return (List<UserEntity>) query.getResultList();
    }
}
~~~

Mechanics to note:

- `?` marks a value slot; `setParameter(1, ...)` and `setParameter(2, ...)` use **1-based parameter indices** in the API.
- `username` may contain apostrophes and special characters while remaining strictly a comparison value.
- `authenticatedTenantId` must come from the backend authentication context, not a hidden `tenantId` field or JSON body.
- `UserEntity.class` requires entity mappings matching the selected columns, especially the primary key column and fields needed by the ORM to hydrate the entity.
- Production code paths must manage transactions, connections, exceptions, and data permissions per project architecture.

**Portability note:** placeholder syntax, type-mapping rules, and other native SQL capabilities can be affected by provider/dialect. The query above uses `?` for value positions and binds by ordinal; never assume every JPQL/HQL placeholder style is understood identically by all native-query providers. Test against the actual deployed database and provider.

### Why not quote values manually?

Never write:

~~~java
// Wrong: turning a value into a manually quoted SQL snippet.
String quoted = "'" + username.replace("'", "''") + "'";
String sql = "SELECT * FROM app_users WHERE username = " + quoted;
~~~

Hand-rolled escaping easily fails across dialects, encodings, multi-layer parsing, or non-string-literal contexts. More importantly, it fosters the habit of converting data into SQL text. Use bind parameters so the library/driver handles value representation per the API.

## 5. Named parameters in Hibernate native queries

Hibernate exposes native query APIs supporting **named parameters** like `:tenantId` and `:username`. Example with `Session`:

~~~java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;
import java.util.List;

public List<UserEntity> findByNameHibernate(
        Session session,
        long authenticatedTenantId,
        String username) {

    NativeQuery<UserEntity> query = session.createNativeQuery(
        """
        SELECT u.*
        FROM app_users u
        WHERE u.tenant_id = :tenantId
          AND u.username = :username
        """,
        UserEntity.class
    );

    query.setParameter("tenantId", authenticatedTenantId);
    query.setParameter("username", username);
    return query.getResultList();
}
~~~

Crucially, `setParameter` **accepts values separately**, and Hibernate translates placeholders to execution parameters. Named-parameter syntax in native SQL here relies on **Hibernate's** capability and must not be assumed portable across all Jakarta Persistence providers.

### Distinguishing three easily confused terms

| Term | Meaning | Example |
|---|---|---|
| **Native query** | Raw SQL statement run via the ORM | `session.createNativeQuery(...)` |
| **Named parameter** | Named placeholder for a **value** | `:tenantId`, `:username` |
| **Named native query** | A raw SQL query **registered under a name** for reuse | `@NamedNativeQuery(name = "...", query = "...")` |

A *named native query* can use positional parameters; naming the query and naming its placeholders are independent concerns.

## 6. Spring Data JPA: `@Query(nativeQuery = true)`

Spring Data JPA allows declaring native SQL inside repositories. Example:

~~~java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface UserRepository extends JpaRepository<UserEntity, Long> {

    @Query(
        value = """
            SELECT u.*
            FROM app_users u
            WHERE u.tenant_id = :tenantId
              AND u.username = :username
            """,
        nativeQuery = true
    )
    List<UserEntity> findByTenantAndUsername(
        @Param("tenantId") long tenantId,
        @Param("username") String username
    );
}
~~~

Here, `@Param` connects repository method parameters to placeholders handled by the Spring Data JPA/provider stack. Calling the method requires no string concatenation.

Points to remember:

1. `nativeQuery = true` requires table/column names to be **database names**, not JPQL property paths.
2. `@Param` names must match placeholders; mismatches typically throw runtime exceptions.
3. Named-placeholder support and native query processing depend on the **Spring Data JPA + provider + dialect** combination. Do not treat Spring behavior as a guarantee for another JPA provider.
4. Repositories may support entity mapping or projections depending on the API; do not assume every column list maps cleanly onto `UserEntity`.
5. Tenant and access rules must be enforced **at the call site and inside the query**. `@Query` does not automatically decide which records a user may see.

### Can client-supplied Sort be passed straight into a native query?

Never assume `Sort` or a request field name is a safe SQL fragment to append to a native query. Each Spring Data API has its own rules for sorting and paginating native SQL; some dynamic structures may not be supported automatically or may require query rewriting/parsing.

When dynamic `ORDER BY` is needed, use **allowlisted** choices, dedicated query builders, or repository methods with fixed queries. Verify the actual generated SQL and sort output in integration tests.

## 7. HQL/JPQL vs. native SQL: same binding boundary, different structure

HQL and JPQL operate on the entity model:

~~~java
import jakarta.persistence.TypedQuery;

TypedQuery<UserEntity> query = em.createQuery(
    """
    SELECT u FROM UserEntity u
    WHERE u.tenantId = :tenantId
      AND u.username = :username
    """,
    UserEntity.class
);

query.setParameter("tenantId", authenticatedTenantId);
query.setParameter("username", username);
List<UserEntity> results = query.getResultList();
~~~

Native SQL operates on the physical schema:

~~~java
Query query = em.createNativeQuery(
    """
    SELECT u.*
    FROM app_users u
    WHERE u.tenant_id = ? AND u.username = ?
    """,
    UserEntity.class
);

query.setParameter(1, authenticatedTenantId);
query.setParameter(2, username);
List<?> results = query.getResultList();
~~~

**Common ground:** both must separate values from syntax. **Key difference:** native SQL must deal directly with tables, columns, SQL dialect, result mapping, and safeguards the ORM might not apply automatically to raw SQL.

For instance, an application might have ORM-level *soft delete* rules or tenant filters. Never **assume** native SQL automatically inherits every filter, multi-tenancy rule, or query policy configured for HQL/JPQL. Verify provider behavior explicitly and include mandatory conditions in SQL when needed.

## 8. Identifiers, table names, and ORDER BY cannot be bound as values

A native query generally fails semantically if you try to turn a column name into a bound value:

~~~sql
-- Wrong intent: :sortColumn will not become the identifier created_at.
SELECT id, username
FROM app_users
ORDER BY :sortColumn
~~~

In some dialects, this expression is evaluated as a constant or rejected rather than sorting by the intended column. Even if it executes without error, never infer from that result that binding can substitute identifiers.

Solution: the API accepts a **business sort key**, and the backend maps it to a fixed SQL column and permitted direction.

~~~java
import java.util.Map;

private static final Map<String, String> SORT_COLUMNS = Map.of(
    "newest", "u.created_at",
    "name", "u.username",
    "status", "u.status"
);

private static final Map<String, String> SORT_DIRECTIONS = Map.of(
    "asc", "ASC",
    "desc", "DESC"
);

public List<?> findSorted(
        EntityManager em,
        long authenticatedTenantId,
        String sortKey,
        String direction) {

    String column = SORT_COLUMNS.get(sortKey);
    String order = SORT_DIRECTIONS.get(direction);
    if (column == null || order == null) {
        throw new IllegalArgumentException("Invalid sort option");
    }

    String sql = """
        SELECT u.id, u.username, u.status
        FROM app_users u
        WHERE u.tenant_id = ?
        ORDER BY
        """ + column + " " + order + ", u.id ASC";

    Query query = em.createNativeQuery(sql);
    query.setParameter(1, authenticatedTenantId);
    return query.getResultList();
}
~~~

Concatenating `column` and `order` here uses only **constants from source-code mappings**, never client-defined strings. `u.id ASC` is a fixed tie-breaker ensuring deterministic order when multiple records share the same sort value. Since `sortKey` might be null, `Map.of`'s `Map.get(null)` can throw `NullPointerException`; check null/types beforehand or let schema validation block it early:

~~~java
if (sortKey == null || direction == null) {
    throw new IllegalArgumentException("Missing sort option");
}
~~~

In public APIs, prefer validated enums or DTOs over passing raw strings. When sensitive columns exist, the allowlist must also be **restricted by permission**; quoting a column name does not prove the user is authorized to sort by that column.

## 9. Native query parameters for LIKE and wildcard characters

Substring searches often use `LIKE`. You can bind the entire pattern:

~~~java
String keyword = request.getKeyword();
if (keyword == null || keyword.length() > 100) {
    throw new IllegalArgumentException("Invalid keyword");
}

Query query = em.createNativeQuery(
    """
    SELECT u.id, u.username
    FROM app_users u
    WHERE u.tenant_id = ?
      AND u.username LIKE ?
    """
);
query.setParameter(1, authenticatedTenantId);
query.setParameter(2, "%" + keyword + "%");
List<?> rows = query.getResultList();
~~~

Here `keyword` is bound as a value: an apostrophe in a name does not terminate the SQL literal. However, `%` and `_` remain wildcard characters in the `LIKE` operator's pattern. Parameterization **does not automatically turn wildcards into literal characters**.

If the product requirement is literal substring search, escape wildcards according to the **SQL dialect**, while continuing to bind the pattern. Example with PostgreSQL using `!` as the escape character:

~~~java
public static String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String pattern = "%" + escapeLikeLiteral(keyword) + "%";

Query query = em.createNativeQuery(
    """
    SELECT u.id, u.username
    FROM app_users u
    WHERE u.tenant_id = ?
      AND u.username LIKE ? ESCAPE '!'
    """
);
query.setParameter(1, authenticatedTenantId);
query.setParameter(2, pattern);
~~~

Keep two concerns separate:

- **SQL injection:** preventing values from altering query structure, solved by binding.
- **Pattern semantics:** deciding whether users may use wildcards, solved by policy and pattern escaping.

Case sensitivity, collation, and `ESCAPE` syntax can differ across databases. The example above illustrates PostgreSQL; verify against the database in use.

## 10. `IN` lists: never mix a collection into a single SQL string

A request filtering multiple statuses may receive:

~~~json
{
  "statuses": ["active", "disabled"]
}
~~~

Do not do this:

~~~java
// WRONG: concatenating user data into an IN (...) fragment.
String values = String.join(",", request.getStatuses());
String sql = "SELECT * FROM app_users WHERE status IN (" + values + ")";
~~~

Besides missing quotes, this lets elements alter SQL syntax. A portable approach with positional binding generates a **bounded number of placeholders** from the collection length and binds each item individually:

~~~java
import java.util.Collections;
import java.util.List;

public List<?> findByStatuses(
        EntityManager em,
        long authenticatedTenantId,
        List<String> statuses) {

    if (statuses == null || statuses.isEmpty() || statuses.size() > 20) {
        throw new IllegalArgumentException("Invalid statuses");
    }
    if (!statuses.stream().allMatch(
            s -> "active".equals(s) || "disabled".equals(s))) {
        throw new IllegalArgumentException("Unsupported status");
    }

    String placeholders = String.join(
        ", ", Collections.nCopies(statuses.size(), "?")
    );
    String sql =
        "SELECT id, username, status FROM app_users " +
        "WHERE tenant_id = ? AND status IN (" + placeholders + ")";

    Query query = em.createNativeQuery(sql);
    query.setParameter(1, authenticatedTenantId);
    for (int i = 0; i < statuses.size(); i++) {
        query.setParameter(i + 2, statuses.get(i));
    }
    return query.getResultList();
}
~~~

Here:

1. The **number of placeholders** is generated by code from a bounded list length.
2. **Every value** is bound individually; no element is concatenated into SQL text.
3. Empty lists are handled before building SQL because `IN ()` can be invalid or have undefined product semantics.
4. Bounding element count reduces processing cost and avoids hitting database/driver parameter limits.

### Hibernate `setParameterList`

Hibernate has its own mechanism to bind collections and expand parameter lists for `IN`:

~~~java
NativeQuery<?> query = session.createNativeQuery(
    """
    SELECT u.id, u.username
    FROM app_users u
    WHERE u.tenant_id = :tenantId
      AND u.status IN (:statuses)
    """
);

query.setParameter("tenantId", authenticatedTenantId);
query.setParameterList("statuses", validatedStatuses);
List<?> rows = query.getResultList();
~~~

This option relies on **Hibernate `NativeQuery`**, not a guarantee that every `jakarta.persistence.Query` implementation auto-expands collections in native SQL. Verify the Hibernate version, generated SQL, empty-array semantics, and target database parameter limits.

## 11. Optional WHERE conditions: controlled syntax changes

Suppose an API searches users with two optional filters `username` and `status`. Never accept a raw `whereSql` string from the client; instead, append only **code-defined SQL fragments**, while passing values through binding.

~~~java
public List<?> searchUsers(
        EntityManager em,
        long authenticatedTenantId,
        String username,
        String status) {

    StringBuilder sql = new StringBuilder(
        "SELECT id, username, status FROM app_users WHERE tenant_id = ?"
    );

    if (username != null) {
        if (username.length() > 100) {
            throw new IllegalArgumentException("Invalid username");
        }
        sql.append(" AND username = ?");
    }

    if (status != null) {
        if (!"active".equals(status) && !"disabled".equals(status)) {
            throw new IllegalArgumentException("Invalid status");
        }
        sql.append(" AND status = ?");
    }

    sql.append(" ORDER BY id ASC");
    Query query = em.createNativeQuery(sql.toString());

    int index = 1;
    query.setParameter(index++, authenticatedTenantId);
    if (username != null) {
        query.setParameter(index++, username);
    }
    if (status != null) {
        query.setParameter(index++, status);
    }
    return query.getResultList();
}
~~~

Notes:

- Every `append` adds a **fixed SQL literal**, never concatenating `username` or `status` into the string.
- Placeholder count and order match the count and order of `setParameter` calls.
- An optional `null` field here means **omit the condition**; it does not mean querying `IS NULL`.
- With many complex filters, a query builder or Criteria API may be easier to maintain; not every native query needs manual assembly.

### Why is building raw SQL from a filter object dangerous?

An object like `{"field":"role","operator":"=","value":"admin"}` is not safe just because `value` can be bound. **Field** and **operator** are still syntax. If an API requires a filter DSL, map each choice to a permitted set of columns/operators and check field-level authorization.

## 12. NULL, parameter types, and data conversions

Parameter binding keeps values out of SQL syntax, yet does not verify types or business meaning automatically.

### SQL NULL

In SQL, `column = NULL` does not behave like equality with a normal value. To filter records lacking `deleted_at`, use `IS NULL`:

~~~sql
SELECT id, username
FROM app_users
WHERE tenant_id = ?
  AND deleted_at IS NULL;
~~~

If the user can genuinely choose "only records with a NULL value," pick a fixed SQL branch:

~~~java
String sql = includeOnlyWithoutReview
    ? "SELECT id FROM app_users WHERE tenant_id = ? AND reviewed_at IS NULL"
    : "SELECT id FROM app_users WHERE tenant_id = ? AND reviewed_at IS NOT NULL";

Query query = em.createNativeQuery(sql);
query.setParameter(1, authenticatedTenantId);
~~~

Both branches are static SQL determined by code, never taking `IS NULL` snippets from the request. Some DBMSs offer null-safe comparison operators or suitable `COALESCE` constructs; verify semantics before use.

### Binding data types

- **String:** validate length, format, and presence; never add single quotes manually.
- **ID:** choose `Long`, UUID, or format-constrained strings per schema; never use an unchecked ID directly.
- **Date/time:** parse and normalize per contract (timezone, precision), binding with a provider/dialect-supported type.
- **Enum:** validate allowed values; confirm actual stored representation (text or numeric code) in native SQL.
- **Decimal:** for money, use exact types like `BigDecimal` or integer minor units when required by business rules; never concatenate numbers into SQL from raw forms.
- **Null typed parameters:** some native SQL/drivers need explicit type metadata to bind `null` properly; use APIs accepting type info when needed, or use fixed conditional branches as above.

Details of `setParameter`, JDBC types, `@Enumerated`, and type inference differ between entity queries and native SQL. Never assume ORM conversions performed in JPQL apply identically to native SQL.

## 13. Result mapping: safe queries still require safe result handling

If you call:

~~~java
Query query = em.createNativeQuery(
    "SELECT id, username FROM app_users WHERE tenant_id = ?"
);
query.setParameter(1, authenticatedTenantId);
List<?> rows = query.getResultList();
~~~

Default results are typically scalar objects or `Object[]` rows, depending on column count and provider. Never cast directly to `List<UserEntity>` without configuring entity/result mapping.

If you want the ORM to hydrate entities:

~~~java
Query query = em.createNativeQuery(
    "SELECT u.* FROM app_users u WHERE u.tenant_id = ?",
    UserEntity.class
);
query.setParameter(1, authenticatedTenantId);
List<?> users = query.getResultList();
~~~

For complex projections, use `@SqlResultSetMapping`, DTO projections, or library-supported transformers/APIs. Verify clearly:

1. Do the returned query columns and aliases match the mapping?
2. Are primary keys and required fields included to hydrate entities?
3. Could numeric/boolean/timestamp types differ across dialects?
4. Could `SELECT *` or mappings accidentally return extra sensitive columns?
5. Are returned objects subject to lazy loading and proper serialization controls?

**Binding protects SQL syntax; it does not control which data is returned or whether response serialization leaks data.**

## 14. `@NamedNativeQuery` vs. named bind parameters

A raw SQL query can be pre-declared via annotations or metadata. Illustrative example:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.NamedNativeQuery;
import jakarta.persistence.Table;

@Entity
@Table(name = "app_users")
@NamedNativeQuery(
    name = "UserEntity.findByTenant",
    query = """
        SELECT u.*
        FROM app_users u
        WHERE u.tenant_id = ?
        """,
    resultClass = UserEntity.class
)
public class UserEntity {
    // @Id, @Column fields and accessors per entity mapping.
}
~~~

When invoked:

~~~java
Query query = em.createNamedQuery("UserEntity.findByTenant");
query.setParameter(1, authenticatedTenantId);
List<?> users = query.getResultList();
~~~

The name `UserEntity.findByTenant` **identifies the pre-declared query**, not a value parameter. Inside the SQL string itself, `?` remains a positional placeholder. If switching to named placeholders in Hibernate, follow the provider's rules.

Named native queries help centralize SQL for reuse, yet do not automatically guarantee proper authorization conditions or parameterization. During review, inspect **the SQL contents and binding calls**, not just the query name.

## 15. Native SQL and automatic ORM mechanisms

Projects often configure behaviors at the entity layer: tenant filters, soft-delete restrictions, auditing, caching, validation, or access controls. Native queries operate closer to raw SQL, so never assume those rules take effect identically to JPQL/HQL.

Example:

~~~sql
-- The query must explicitly reflect tenant scope and soft-delete per contract.
SELECT u.id, u.username
FROM app_users u
WHERE u.tenant_id = ?
  AND u.deleted_at IS NULL;
~~~

Requirements to verify in design and tests:

- Tenant ID comes from the **server-side authentication context**, not the request body.
- Conditions for authorization, ownership, soft delete, and active rows appear in the query/access layer as expected.
- If using database row-level security, policies and session/connection context are configured accurately.
- The native query does not bypass an entity-specific rule applied automatically by the framework on JPQL/HQL paths.
- For write native queries (`UPDATE`/`DELETE`), transactions, auditing, and the persistence context are handled properly.

For mutating native queries, updating the database does not automatically refresh managed entities already in the persistence context. `flush`/`clear`/`refresh` may be needed depending on the scenario and provider. This is a data-consistency concern, distinct from injection.

## 16. INSERT, UPDATE, DELETE, and stored procedures

Not only `SELECT` statements need bound parameters. Mutating native statements must also pass values separately:

~~~java
Query query = em.createNativeQuery(
    """
    UPDATE app_users
    SET display_name = ?
    WHERE id = ? AND tenant_id = ?
    """
);
query.setParameter(1, validatedDisplayName);
query.setParameter(2, validatedUserId);
query.setParameter(3, authenticatedTenantId);

int updated = query.executeUpdate();
~~~

`executeUpdate()` typically runs inside an appropriate transaction; affected row count must be verified against business expectations. An injection-safe query can still overwrite wrong records if `WHERE` or permission checks are missing.

### Stored procedures: outer binding does not guarantee inner SQL is safe

A native query can call a stored procedure and pass values via parameter binding. Yet if the stored procedure internally constructs **dynamic SQL using unsafe string concatenation**, SQL injection risk still exists.

Therefore:

1. Use procedure-calling APIs supporting binding, type checks, and execution permissions.
2. Review stored procedure source code if it builds dynamic SQL.
3. Inside procedures, prefer dialect-supported dynamic SQL parameterization; table/column names must go through allowlists.
4. Never treat the fact that a procedure lives inside the database as proof its inputs are trusted.

## 17. Second-order SQL injection in background jobs and stored config

Suppose an API safely saves a report title using a native query:

~~~java
Query insert = em.createNativeQuery(
    """
    INSERT INTO saved_reports (tenant_id, title)
    VALUES (?, ?)
    """
);
insert.setParameter(1, authenticatedTenantId);
insert.setParameter(2, request.getTitle());
insert.executeUpdate();
~~~

Later, a job reads `title` from the database and searches reports by title. If the job concatenates the value into SQL, the stored data can create **second-order injection**:

~~~java
// WRONG: title could have been user-entered during the earlier write.
String sql =
    "SELECT id FROM saved_reports WHERE title = '" + storedTitle + "'";
em.createNativeQuery(sql).getResultList();
~~~

The fix is continuing to bind at the **subsequent consumption site**:

~~~java
Query query = em.createNativeQuery(
    """
    SELECT id FROM saved_reports
    WHERE tenant_id = ? AND title = ?
    """
);
query.setParameter(1, authenticatedJobTenantId);
query.setParameter(2, storedTitle);
List<?> rows = query.getResultList();
~~~

The same principle applies to `sortBy` configurations saved in the database: when the job reads them back, they must still pass an **SQL identifier allowlist** rather than being concatenated directly into `ORDER BY`.

## 18. Canonicalization and alternate encodings do not replace binding

A name from a URL query like `O%27Neil` is decoded by the URL parser into `O'Neil`. A JSON body may use `"\u0027"` to express the same apostrophe after JSON parsing. If the application inspects a raw string, decodes it again, and concatenates it into SQL, different layers may interpret the data inconsistently.

Proper flow:

1. Parse/decode per **published protocols**, only in the responsible layer.
2. Validate the final value to be used against the schema: type, length, enum, item count, business constraints.
3. Build SQL from application-determined structure, never substituting data into syntax.
4. Bind values using the ORM/driver API.
5. Enforce tenant/permissions and resource limits at execution time.

There is no need to reject a valid name just because it contains an apostrophe if it is properly bound. Similarly, keyword filtering like blocking `SELECT`, `OR`, or `--` is not a core defense, because user content can legitimately use those words and can be encoded in many ways.

## 19. Common mistakes with native query parameters

| Mistake | Why it is wrong | Remediation |
|---|---|---|
| Concatenating `request.getName()` into SQL before `createNativeQuery` | ORM receives SQL whose syntax is shaped by data | Use placeholders and `setParameter` |
| Binding tenant while concatenating other fields | Only part of the query is protected | Audit all places building SQL text |
| Letting clients supply `ORDER BY` directly | Identifiers/keywords are not bound values | Allowlist sort keys, directions |
| Using `ORDER BY ?` with a column name | Placeholders are values, not identifiers | Query builder or selected SQL constants |
| Concatenating strings to build an `IN` list | Values turn into syntax, hard to quote safely | Expand placeholders then bind, or `setParameterList` |
| Assuming every JPA provider supports `:name` in native SQL | Named native binding is provider-dependent | Use positional binding for portability |
| Ignoring `NULL` types | SQL NULL comparison differs from regular values | Use `IS NULL` branches / proper null-safe APIs |
| Selecting `SELECT *` and returning raw entities | May expose columns or mis-map results | Pick fields/projections per permissions and contract |
| Believing native queries always apply entity filters | Native SQL can bypass ORM-level rules | Verify SQL, tenant, soft delete, and permissions |
| Logging all bound parameters | Exposes PII or secrets | Limited structured logging, redaction |
| Letting procedures concatenate dynamic SQL | Outer binding does not fix inner syntax | Parameterize inside the procedure |
| Trusting DB-read data for SQL concatenation | Can create second-order injection | Bind/allowlist at every point of use |

### Debugging output is not proof of injection

Some logging tools print SQL with substituted values to aid diagnostics. That log string **is not enough to conclude** whether the application concatenated SQL unsafely or the driver bound properly. Inspect the invoked API, SQL template, and actually transmitted parameters, paired with database tests.

When investigating native query errors, prefer recording statement templates, parameter counts/types, correlation IDs, and handled error codes; never log raw tokens, passwords, or sensitive data.

## 20. Designing tests for native query parameters

Test cases must verify **bound data, SQL structure, results, and permissions**:

| Test case | Input | Expected result |
|---|---|---|
| String with apostrophe | Name `O'Neil` | Query runs and matches literally |
| SQL-syntax-like string | `x' OR '1'='1` as search value | Does not alter `WHERE` logic; searches only for that string |
| Wrong parameter name/count | Omitting binding for a placeholder | Provider/driver raises binding error rather than using arbitrary input |
| Repeated parameter | Same value used in two positions | Results match provider rules; no manual interpolation |
| Cross-tenant | Valid ID belonging to another tenant | Returns no unauthorized resources |
| Wrong type | String for integer, object for scalar | Rejected by validation before querying |
| Client-supplied column name | `sortBy` outside allowlist | Rejected; never appears in SQL text |
| Wildcards | `%`, `_` in keyword | Results match literal or pattern policy |
| Empty IN list | `statuses=[]` | Handled per contract, never creates arbitrary `IN ()` |
| Long IN list | 1,000 statuses | Bounded, does not exceed parameter limits |
| NULL | `null` filter | Uses `IS NULL` semantics or omits filter intentionally |
| Native entity mapping | Query missing identifier column | Test confirms mapping rejection/SQL fix |
| Soft delete | Record with non-null `deleted_at` | Excluded from normal read APIs if policy requires |
| SQL dialect | Query using dialect-specific functions/syntax | Tested on exact production dialect |
| Stored data | Job reads `title` with special characters | Job still binds on new query |
| Stored procedure | Procedure accepts string | Inner dynamic SQL also preserves binding/allowlists |
| UPDATE permission | Updating another user's ID | Modifies no out-of-scope records |

### Integration test example using JUnit and EntityManager

Illustrative example showing how to test the same repository method. Assumes a test database and isolated fixture data; never run against production databases.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;
import java.util.List;

class NativeUserQueryTest {
    private UserSearchRepository repository; // Injected by test setup.

    @Test
    void apostropheIsBoundAsData() {
        // Fixture: tenant 42 has user username = "O'Neil".
        List<UserEntity> users = repository.findByName(42L, "O'Neil");
        assertEquals(1, users.size());
        assertEquals("O'Neil", users.get(0).getUsername());
    }

    @Test
    void sqlLookingTextDoesNotExpandResults() {
        // Fixture has no username equal to this exact string.
        List<UserEntity> users =
            repository.findByName(42L, "x' OR '1'='1");
        assertTrue(users.isEmpty());
    }

    @Test
    void tenantBoundaryIsPreserved() {
        // Fixture: username "alice" exists only in tenant 99.
        List<UserEntity> users = repository.findByName(42L, "alice");
        assertTrue(users.isEmpty());
    }
}
~~~

This is an **illustrative test assuming fixtures**: running it requires your project's JUnit, provider, datasource, transaction, and repository setup. System-wide authorization tests must also prove callers cannot pick tenant IDs themselves, and instead derive them from the authentication context.

### Testing SQL text and bound values

For dynamic query builders, verify these properties:

1. The SQL template contains placeholders rather than client-supplied values.
2. `WHERE`, `ORDER BY`, and `JOIN` fragments come solely from fixed branches or allowlists.
3. Placeholder counts match bound parameter counts; positional parameter ordering stays consistent.
4. The query executes and returns accurate results on a test database matching or closely resembling the production dialect.
5. Results contain only records and columns the user is authorized to see.

DBMSs, drivers, and Hibernate may evolve how SQL is generated or optimized. Avoid brittle tests tied unnecessarily to internal provider SQL strings; focus on binding contracts, results, and permissions, plus structural tests for application-constructed fragments.

## 21. Review procedure for a native query

1. **Identify query type:** JPQL/HQL, native SQL, or stored procedure? Which execution API?
2. **Locate untrusted sources:** forms, JSON, URLs, files, queues, database reads, or AI outputs.
3. **Flag potential syntax positions:** table/column names, identifiers, `WHERE` fragments, `ORDER BY`, function names, or dynamic clauses.
4. **Verify value binding:** look for actual `setParameter`, `@Param`, or binding API calls, not just a string containing placeholders.
5. **Check provider/dialect:** are named params supported in native SQL; how are collections, nulls, UUIDs, and pagination handled?
6. **Review schema and authorization:** are types, enums, bounds, tenants, soft deletes, ownership, and permission rules enforced?
7. **Review result mapping:** are entity mappings, projections, sensitive columns, and serialized fields appropriate?
8. **Check re-read flows:** saved configs, scheduled jobs, procedures, and SQL built from database records.
9. **Test representative data:** strings with apostrophes, wildcards, wrong types, empty filters, encoded inputs, and cross-tenant IDs.
10. **Bound blast radius:** timeouts, IN list limits, pagination, DB account privileges, and logged data.

These criteria can be integrated into code review checklists, static analysis, and repository test suites.

## 22. Case exercise: multi-tenant reservation search API

A booking service has a `reservations` table with columns `id`, `tenant_id`, `guest_name`, `status`, `created_at`, and `internal_note`. The API receives:

~~~json
{
  "filter": {
    "guestName": "O'Neil",
    "statuses": ["confirmed", "cancelled"]
  },
  "sort": {
    "field": "newest",
    "direction": "desc"
  }
}
~~~

Requirements: return only reservations belonging to the current tenant, never expose `internal_note`, support sorting by `created_at` or `guest_name`, and limit requests to at most 20 statuses.

Design a solution:

1. **Validation:** verify `filter` and `sort` are objects, `guestName` is a bounded string, `statuses` is a list of a finite enum; reject unknown fields at every level.
2. **Query:** use native SQL with placeholders for `tenant_id`, `guest_name`, and each status; or Hibernate's `setParameterList` if your stack supports it.
3. **ORDER BY:** map `newest → r.created_at`, `guest → r.guest_name`; `asc/desc` to fixed keywords, adding `r.id` as a tie-breaker.
4. **Projection:** select only `id`, `guest_name`, `status`, `created_at`; avoid `SELECT r.*` when the API must not expose `internal_note`.
5. **Authorization:** derive tenant ID from the authenticated session. A request adding `tenantId` must not widen scope.
6. **Testing:** names with apostrophes, empty/oversized status lists, invalid sort directions, sensitive column names, cross-tenant checks, and jobs rerunning saved filters.

Write two query versions: one **portable positional binding** version via `EntityManager` and one **Hibernate native named binding** version. Then compare data flow and provider coupling rather than code brevity alone.

## 23. Self-check questions

1. Why can calling `createNativeQuery` still cause SQL injection even when using an ORM?
2. How do HQL/JPQL and native SQL differ regarding entity/property names versus table/column names?
3. In `EntityManager.createNativeQuery`, how do you bind two values to two `?` placeholders?
4. Why is `:name` syntax in Hibernate native SQL not guaranteed portable across all JPA providers?
5. Does `@NamedNativeQuery` mean the same thing as a query using named parameters?
6. Why is concatenating `username` into SQL still dangerous even if `tenant_id` is bound?
7. Why is `ORDER BY :column` not a valid way to choose a column name?
8. For `IN`, can you pass a single string `"'active','disabled'"` into one parameter to act as a list?
9. When a parameter is SQL NULL, why might `column = ?` fail to return expected matches?
10. Does binding a parameter automatically escape `LIKE` wildcards into literal characters?
11. What risks can wrong result mappings or `SELECT *` introduce even when a query is parameterized?
12. Why must native SQL independently verify tenant filters, soft deletes, and row-level authorization?
13. Does binding parameters in a stored-procedure call guarantee dynamic SQL inside the procedure is safe?
14. Why must data fetched from the database still be bound in subsequent native queries?
15. Which test cases prove a native query both prevents injection and returns only authorized data?

## Conclusion

**Native query parameters** keep untrusted values strictly as **data** when an application executes raw SQL through an ORM. With Jakarta Persistence, positional binding is the right starting point for portability; with Hibernate and Spring Data JPA, named binding can improve readability while remaining bound to specific APIs/providers. **SQL structural elements** like column names, `ORDER BY`, `JOIN`, and dynamic expressions must be selected by trusted code via allowlists or query builders. Beyond binding, applications still require validation, authorization, result mapping, resource limits, and testing across stored-and-reused paths. A query is only safe when **all values are bound properly, all structure is controlled, and data scope is authorized**.
