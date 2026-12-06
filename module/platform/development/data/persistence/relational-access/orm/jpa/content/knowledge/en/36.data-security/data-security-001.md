# Parameterizing JPQL and Native SQL to Avoid Concatenating Untrusted Values

In applications that access relational data through **Jakarta Persistence (JPA)**, queries often need to accept data from HTTP requests, message queues, import files, CSVs, cookies, headers, or integrated systems. Those values may be emails, search keywords, order codes, ID lists, or time ranges.

A dangerous mistake is **putting untrusted values directly into a JPQL or SQL string**:

```java
String jpql =
    "SELECT u FROM UserAccount u WHERE u.email = '"
    + emailFromRequest
    + "'";

List<UserAccount> users =
    em.createQuery(jpql, UserAccount.class)
      .getResultList();
```

If the input contains quotes or syntax meaningful to the query language, the data can alter the statement structure instead of being compared as an ordinary value. The consequences can be reading unintended data, modifying/deleting the wrong data, bypassing filter conditions, or causing errors and leaking information.

The right approach is to use **query parameters (bind parameters)**:

```java
List<UserAccount> users = em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.email = :email
    """,
    UserAccount.class
)
.setParameter("email", emailFromRequest)
.getResultList();
```

The value is passed separately from the query structure. Even when it contains quotes, semicolons, or words resembling SQL keywords, the value is still treated as **data**, not as an additional JPQL condition.

This lesson belongs to the topic **Data Persistence Relational Access ORM JPA**, chapter **Data Security**, with the direct heading **“Parameterizing JPQL and Native SQL to Avoid Concatenating Untrusted Values”**.

After this lesson, learners will be able to:

1. Identify bugs where input is concatenated into JPQL/native SQL.
2. Use named and positional parameters in the right places with `EntityManager`.
3. Distinguish JPQL syntax (entity/attribute) and native SQL syntax (table/column).
4. Use the Criteria API for dynamic structure without going through arbitrary string concatenation.
5. Know that **parameters cannot replace table names, column names, keywords, or `ORDER BY` direction**.
6. Build allowlists for sorting, filtering, and dynamic SQL structure.
7. Escape `%`, `_` wildcards and the escape character in `LIKE`.
8. Handle `IN`, empty lists, `NULL`, data types, and pagination.
9. Avoid confusing query parameterization with authorization, tenant isolation, or validation.
10. Design security tests for inputs containing special characters and real query paths.
11. Understand impacts on performance, statement reuse, logging, and exception handling.

**Core principle:** *Keep the query structure under the application's control; pass every untrusted value through properly typed parameters. Components that cannot be bound must be chosen from a closed allowlist, never taken directly from input.*

---

## 1. SQL injection and JPQL injection begin with mixing code and data

A query is a structured language:

```sql
SELECT *
FROM user_accounts
WHERE tenant_id = 10
  AND email = 'alice@example.com';
```

The keywords `SELECT`, `FROM`, `WHERE`, column names, operators, and delimiters have **syntactic meaning**. `alice@example.com` is a **data value**.

When a developer concatenates a value into a SQL string:

```java
String sql =
    "SELECT * FROM user_accounts WHERE email = '"
    + input
    + "'";
```

the input value becomes part of the **SQL source** before the database parser analyzes it.

The same thing happens with JPQL:

```java
String jpql =
    "SELECT u FROM UserAccount u "
    + "WHERE u.email = '" + input + "'";
```

The JPA provider has to parse the JPQL, translate it to SQL, and send it to the database. If the input has already been concatenated into the JPQL source, the provider **has no basis to distinguish which part is the trusted template and which part was originally data**.

### 1.1. Trust boundary

This can be visualized as:

```text
Untrusted user input
        |
        |   WRONG way: concatenate into JPQL/SQL text
        v
Query source text is altered
        |
        v
JPQL/SQL parser treats input as syntax
```

The right way:

```text
Trusted query template ──────> JPQL/SQL parser
                                      |
Untrusted input ──────────────> Bind parameter
                                      |
                                      v
                          Execute with data value
```

**This does not mean using parameters fixes every security vulnerability.** It focuses on protecting the **data–syntax** boundary at the query API.

### 1.2. Data from upstream services can also be untrusted

“Untrusted” does not only mean input typed by end users:

- CSV uploads.
- Headers/request query strings.
- A message in a queue.
- Old data already stored in the database.
- Responses from another service.
- Configuration entered by non-technical admins.
- File names or IDs passed across multiple layers.
- Parameters passed into jobs/schedulers.

A value already stored in the DB does not automatically become a trusted SQL fragment when the application reads it back and concatenates it into a query later. That can be **second-order injection**.

---

## 2. Running example model

Use an account entity and an order entity for illustration.

### 2.1. UserAccount entity

```java
package com.example.security.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import java.time.Instant;

@Entity
@Table(
    name = "user_accounts",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_accounts_tenant_email",
        columnNames = {"tenant_id", "email"}
    )
)
public class UserAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "email", nullable = false, length = 320)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected UserAccount() {
    }

    public UserAccount(
            Long tenantId,
            String email,
            String displayName,
            Instant createdAt) {
        this.tenantId = tenantId;
        this.email = email;
        this.displayName = displayName;
        this.createdAt = createdAt;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

### 2.2. PurchaseOrder entity

```java
package com.example.security.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

These entities only serve the query security lesson. To run a complete application, corresponding constructors/domain methods, DDL/migrations, repositories, and business rules are needed.

### 2.3. Corresponding database tables

PostgreSQL DDL example:

```sql
CREATE TABLE user_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uk_accounts_tenant_email
        UNIQUE (tenant_id, email)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_code VARCHAR(255) NOT NULL,
    total_amount NUMERIC(19,2) NOT NULL
);
```

**Important note on multi-tenancy:** both tables have `tenant_id`. Parameterization prevents altering query syntax, but **does not automatically stop users from accessing another tenant**. Independent authorization/tenant scoping is required.

---

# Part I — Parameterizing JPQL

## 3. The mistake of concatenating values into JPQL

An error-prone method:

```java
public List<UserAccount> findByEmailUnsafe(String input) {
    String jpql =
        "SELECT u FROM UserAccount u "
        + "WHERE u.email = '" + input + "'";

    return em.createQuery(jpql, UserAccount.class)
        .getResultList();
}
```

With normal input, the code can “work” and make the author overconfident.

But values with single quotes or strings resembling query operators can cause the JPQL to:

- Fail with a syntax error.
- Change the meaning of the `WHERE` expression.
- Disable part of a condition.
- Return more records than expected.
- Cause data leaks if the query lacks other authorization guardrails.

You should not try to “fix” it by blocking certain keywords or quotes. That is an incomplete blacklist strategy.

### 3.1. The right way with a named parameter

```java
public List<UserAccount> findByEmailSafe(String input) {
    return em.createQuery(
        """
        SELECT u
        FROM UserAccount u
        WHERE u.email = :email
        """,
        UserAccount.class
    )
    .setParameter("email", input)
    .getResultList();
}
```

`input` is bound as a `String` value; the JPA provider is responsible for passing it as a parameter value at the appropriate query layer.

### 3.2. Query structure is fixed

```text
JPQL template:
    SELECT u FROM UserAccount u WHERE u.email = :email

Parameter:
    email = <input>

Parser:
    Parses the template, does not parse input as JPQL source
```

The returned dataset can change because **the compared value differs**, but the input cannot inject `OR`, `JOIN`, `ORDER BY`, or `DELETE` into the query syntax.

### 3.3. Do not manually escape quotes for equality

When using binding:

```java
.setParameter("email", "o'hara@example.test")
```

JPA/driver handles the value; there is no need to manually turn `'` into `''` with string replacement.

Manually escaping before binding can alter the data:

```text
o'hara@example.test
```

into:

```text
o''hara@example.test
```

causing the application to compare the wrong value.

**Binding is the solution, not manually sanitizing SQL syntax and then concatenating strings.**

---

## 4. Named parameters in JPQL

A named parameter has the form:

```jpql
:parameterName
```

Example:

```java
TypedQuery<UserAccount> query = em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.tenantId = :tenant
      AND u.email = :email
    """,
    UserAccount.class
);

query.setParameter("tenant", tenantId);
query.setParameter("email", email);

List<UserAccount> result = query.getResultList();
```

### 4.1. Advantages

- Meaningful names.
- Avoids dependency on positional ordering.
- Allows reusing the same parameter multiple times.
- Easy to extend queries and read during code review.
- Separates input from query structure.

### 4.2. Repeating the same parameter

```java
em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.email = :keyword
       OR u.displayName = :keyword
    """,
    UserAccount.class
)
.setParameter("keyword", keyword)
.getResultList();
```

This is an equality comparison on two fields. If `LIKE` is needed, wildcard semantics must be handled separately in a later section.

### 4.3. Common mistakes

**Forgetting to bind:**

```java
var query = em.createQuery(
    "SELECT u FROM UserAccount u WHERE u.email = :email",
    UserAccount.class
);

query.getResultList(); // setParameter("email", ...) not called yet.
```

**Binding with the wrong name:**

```java
query.setParameter("userEmail", email);
```

Whereas the template declared `:email`.

**Adding a colon to the name when binding:**

```java
query.setParameter(":email", email); // Do not use this form.
```

Typically the name passed to the API is `"email"`, without the `:` prefix.

A parameter binding mistake is an application bug, and should not be translated as “account not found”.

---

## 5. Positional parameters in JPQL

JPQL also supports positional parameters:

```java
List<UserAccount> users = em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.tenantId = ?1
      AND u.email = ?2
    """,
    UserAccount.class
)
.setParameter(1, tenantId)
.setParameter(2, email)
.getResultList();
```

Here `?1` is positional parameter 1 and `?2` is position 2.

### 5.1. Indexing starts at 1

Do not use `setParameter(0, ...)` for the first position in JPA.

### 5.2. Do not construct positional markers from input

Wrong:

```java
String jpql = "SELECT u FROM UserAccount u WHERE u.id = ?"
    + requestParameterIndex;
```

This turns input into **query source**. Markers and query structure must be decided by code.

### 5.3. Choosing named or positional?

| Case | Recommendation |
| --- | --- |
| JPQL with many parameters | Named parameters are easier to read |
| Short JPQL queries | Both are valid |
| Native SQL needing portability | Check positional markers per JPA provider |
| Query built by Criteria API | Use `ParameterExpression`/typed expressions |
| Multi-branch dynamic queries | Criteria API or query builder keeping structure trusted |

Do not mix named and positional parameters haphazardly in the same query; keep a clear convention to avoid errors/provider portability issues.

---

## 6. Data types are part of safety and correctness

Binding parameters does not mean the application ignores **data types**.

### 6.1. Long ID

```java
Long accountId = 42L;

UserAccount account = em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.id = :id
    """,
    UserAccount.class
)
.setParameter("id", accountId)
.getSingleResult();
```

Do not take an ID string and concatenate it into JPQL:

```java
"... WHERE u.id = " + rawIdFromRequest
```

### 6.2. BigDecimal

```java
BigDecimal minTotal = new BigDecimal("100.00");

List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.totalAmount >= :minimum
    """,
    PurchaseOrder.class
)
.setParameter("minimum", minTotal)
.getResultList();
```

Do not use `double` for money when the domain uses `BigDecimal`, and do not concatenate locale-dependent decimal strings into SQL source.

### 6.3. Enum

If the entity has:

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

JPQL should accept the enum value:

```java
query.setParameter("status", OrderStatus.CONFIRMED);
```

Do not concatenate enum names directly into the query source.

### 6.4. Instant/LocalDateTime/LocalDate

```java
Instant from = ...;
Instant to = ...;

em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.createdAt >= :fromTime
      AND u.createdAt < :toTime
    """,
    UserAccount.class
)
.setParameter("fromTime", from)
.setParameter("toTime", to)
.getResultList();
```

Prefer a **half-open** interval `[from, to)` to handle time boundaries clearly.

Even when bound safely, timezone/type mapping must still be consistent, `from < to` must be checked, and unbounded query ranges must be disallowed to prevent overload.

---

## 7. Avoid turning validation into “fake injection defense”

Validation is still important:

- Email has valid format.
- ID is numeric and within valid range.
- Keyword does not exceed max length.
- Start time precedes end time.
- ID list does not exceed allowed count.
- Enum type belongs to the supported set.

But **validation is not a substitute for parameter binding**.

Wrong mindset:

> “I checked that the input has no single quotes, so I can concatenate it into SQL.”

A character blacklist cannot anticipate all variants of query languages, encodings, comments, functions, or driver behaviors.

Right:

> “I bind values to prevent input from becoming syntax; I validate values to guarantee business rules, resources, and error messages.”

### 7.1. Do not reject valid domain characters in email just to avoid SQL injection

Characters like single quotes can appear in valid data depending on the domain. Do not distort valid data just to accommodate dangerous string concatenation.

---

# Part II — Native SQL

## 8. Native queries differ from JPQL in language and portability

JPQL:

```java
em.createQuery(
    "SELECT u FROM UserAccount u WHERE u.email = :email",
    UserAccount.class
)
.setParameter("email", email)
.getResultList();
```

Native SQL:

```java
em.createNativeQuery(
    "SELECT * FROM user_accounts WHERE email = ?",
    UserAccount.class
)
.setParameter(1, email)
.getResultList();
```

In native SQL:

- `user_accounts` is the DB table name.
- `email` is the SQL column.
- SQL is interpreted directly by the database/dialect.
- The JPA provider still provides parameter binding, though detailed syntax may differ by provider.

**Do not mix JPQL entity names with SQL tables.**

### 8.1. Native SQL also needs binding

Wrong:

```java
String sql =
    "SELECT * FROM user_accounts WHERE email = '"
    + email
    + "'";

em.createNativeQuery(sql, UserAccount.class)
    .getResultList();
```

Right:

```java
em.createNativeQuery(
    "SELECT * FROM user_accounts WHERE email = ?",
    UserAccount.class
)
.setParameter(1, email)
.getResultList();
```

This is an illustrative positional parameter. For native SQL, verify the placeholder syntax and positional binding actually supported by your provider/driver.

### 8.2. Named params in native SQL are a portability concern

Many Hibernate projects write:

```java
em.createNativeQuery(
    """
    SELECT *
    FROM user_accounts
    WHERE tenant_id = :tenant
      AND email = :email
    """,
    UserAccount.class
)
.setParameter("tenant", tenantId)
.setParameter("email", email)
.getResultList();
```

This syntax is commonly supported by Hibernate, but **do not assume every JPA provider/Jakarta Persistence version supports native named parameters the same way**.

When portability is a priority, use the positional parameter approach supported by the target provider/JPA version and back it with integration tests.

### 8.3. Positional markers between JDBC and JPA

JDBC `PreparedStatement` typically uses `?`. JPQL positional parameters are `?1`, `?2`. Native queries going through a provider may use `?`, `?1`, or provider-specific rules.

**Do not blindly copy `?1` syntax from JPQL into every native query without checking the provider.** Binding on the JPA API still uses 1-based positions when calling `setParameter(int, value)`.

### 8.4. DB-specific SQL characters can interact with the provider parser

For example, some dialects use `?` as JSON operators or `::` for casts, or `:name` as named markers. The provider parser might confuse them with parameter markers.

In those cases, consider:

- Switching to equivalent operator/function syntax clearly handled by the provider.
- Using `CAST(...)` instead of ambiguous vendor syntax where appropriate.
- Using a JDBC PreparedStatement directly inside a controlled adapter.
- Running integration tests against the exact dialect/provider.

**Do not resolve ambiguity by concatenating input into SQL text.**

---

## 9. Native SQL for INSERT/UPDATE/DELETE must bind all data

UPDATE example:

```java
int updated = em.createNativeQuery(
    """
    UPDATE user_accounts
    SET display_name = ?
    WHERE tenant_id = ?
      AND id = ?
    """
)
.setParameter(1, displayName)
.setParameter(2, tenantId)
.setParameter(3, accountId)
.executeUpdate();
```

Key points:

- `displayName` is data.
- `tenantId` is scope-filtering data.
- `accountId` is row-identifying data.
- The `UPDATE` structure, table, and columns are decided by the application.

### 9.1. DML queries need a transaction

`executeUpdate()` with UPDATE/DELETE normally requires an active/joined transaction under JPA semantics. Native query parameterization does not change transaction boundaries.

### 9.2. A syntactically safe query can still violate authorization

For example:

```sql
UPDATE user_accounts
SET display_name = ?
WHERE id = ?
```

binds inputs safely, but if a multi-tenant API omits `tenant_id` or fails to check ownership, a user can modify a row belonging to another organization.

**Injection prevention and authorization are two separate barriers.**

### 9.3. Bulk native DML affects the persistence context

A native UPDATE can bypass dirty checking and standard JPA entity lifecycle callbacks. Already-loaded managed entities can become stale.

If using native DML, you need a clear strategy for `flush`, `clear`, entity versioning, and cache coherence. Do not treat parameterization as a guarantee of consistency.

---

## 10. Native SQL result mapping

JPA native query:

```java
@SuppressWarnings("unchecked")
List<UserAccount> users =
    em.createNativeQuery(
        """
        SELECT
            id, tenant_id, email,
            display_name, created_at
        FROM user_accounts
        WHERE tenant_id = ?
        """,
        UserAccount.class
    )
    .setParameter(1, tenantId)
    .getResultList();
```

Native entity mapping must provide the columns the provider needs to materialize the corresponding entity; missing mappings or differing aliases can cause runtime errors.

If choosing a scalar projection:

```java
@SuppressWarnings("unchecked")
List<Object[]> rows = em.createNativeQuery(
    """
    SELECT id, email
    FROM user_accounts
    WHERE tenant_id = ?
    """
)
.setParameter(1, tenantId)
.getResultList();
```

Map JDBC types to Java types carefully. There is no direct link between SQL injection safety and whether the result is `Object[]`, an entity, or a DTO; inputs must be bound properly in all cases.

### 10.1. Do not drop parameterization because of mapping errors

A native query failing due to a missing column/alias must have its mapping fixed. Do not “simplify” it by concatenating raw request strings into SQL just to make the query run.

---

# Part III — What parameterization does NOT handle

## 11. Table names, column names, and keywords cannot be bound as values

This is an important boundary.

Suppose the client chooses to sort by `createdAt`.

Wrong:

```java
String jpql =
    "SELECT u FROM UserAccount u ORDER BY "
    + sortFieldFromRequest;
```

If users control `sortFieldFromRequest`, they control the query **structure**, not just a value.

This cannot be “fixed” with:

```java
String jpql =
    "SELECT u FROM UserAccount u ORDER BY :sortField";

query.setParameter("sortField", "createdAt");
```

A bind parameter represents a **value**, not an identifier/property path. Even if the query is accepted by the provider, it usually does not mean “sort by column createdAt”; it may be treated as a constant expression or rejected.

### 11.1. Parts that should not be taken directly from input

- Entity names in JPQL.
- Table, view, and schema names in native SQL.
- Column/property names.
- SQL aliases.
- `ASC`/`DESC`.
- `NULLS FIRST`/`NULLS LAST` clauses.
- Comparison operators `=`, `<`, `>`, `LIKE`.
- Database function names.
- Raw `JOIN`, `WHERE`, `GROUP BY`, or `HAVING` fragments.
- JSON path structures with special semantics if concatenated into SQL source.
- DDL statements, database identifiers, and partition names.

These are **query structure**, not values passed into a predicate.

---

## 12. Closed allowlist for ORDER BY

Design a set of allowed columns:

```java
public enum AccountSortField {
    CREATED_AT,
    EMAIL,
    DISPLAY_NAME
}
```

Then select the JPQL fragment from application-controlled constants:

```java
private static String toJpqlOrderPath(
        AccountSortField field) {

    return switch (field) {
        case CREATED_AT -> "u.createdAt";
        case EMAIL -> "u.email";
        case DISPLAY_NAME -> "u.displayName";
    };
}
```

Sort direction must also be parsed/restricted:

```java
public enum Direction {
    ASC,
    DESC
}
```

Build the query:

```java
public List<UserAccount> searchAccounts(
        Long tenantId,
        AccountSortField field,
        Direction direction) {

    String orderPath = toJpqlOrderPath(field);

    String directionSql = switch (direction) {
        case ASC -> "ASC";
        case DESC -> "DESC";
    };

    String jpql = """
        SELECT u
        FROM UserAccount u
        WHERE u.tenantId = :tenant
        ORDER BY
        """
        + orderPath
        + " " + directionSql
        + ", u.id ASC";

    return em.createQuery(jpql, UserAccount.class)
        .setParameter("tenant", tenantId)
        .getResultList();
}
```

**Why is string concatenation acceptable here?** Every fragment that can be concatenated is a **constant owned by the application**, selected solely through a closed enum. Input is never inserted verbatim into the source.

### 12.1. Converting input strings to enums properly

In the controller:

```java
private static AccountSortField parseSortField(
        String requested) {

    if (requested == null) {
        return AccountSortField.CREATED_AT;
    }

    return switch (requested) {
        case "createdAt" -> AccountSortField.CREATED_AT;
        case "email" -> AccountSortField.EMAIL;
        case "displayName" -> AccountSortField.DISPLAY_NAME;
        default -> throw new IllegalArgumentException(
            "Unsupported sort field"
        );
    };
}
```

If the client sends an unknown property name, return a validation error; **never fall back to concatenating the untrusted string verbatim**.

### 12.2. Stable ordering

Adding the tie-breaker `u.id ASC` helps pagination when multiple rows share the same `createdAt` or `displayName`.

However, pagination still needs to handle concurrent inserts/updates and may use keyset pagination if the use case requires stronger snapshot/stability guarantees.

### 12.3. Do not use overly broad regexes

Design-level security flaw:

```java
if (field.matches("[a-zA-Z0-9_.]+")) {
    jpql += " ORDER BY " + field;
}
```

A regex only checks **syntax shape**, without restricting the field/path/semantics. Even without SQL special characters, a valid property outside the allowlist can leak information or cause high query cost.

---

## 13. Criteria API for structured dynamic queries

When a search API has dynamic filters or sorting, the **Criteria API** lets you represent the query as an expression tree rather than assembling string source manually.

Example:

```java
public List<UserAccount> searchByTenantAndEmail(
        EntityManager em,
        Long tenantId,
        String email) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<UserAccount> cq =
        cb.createQuery(UserAccount.class);

    Root<UserAccount> u = cq.from(UserAccount.class);

    Predicate inTenant =
        cb.equal(u.get("tenantId"), tenantId);

    Predicate emailMatches =
        cb.equal(u.get("email"), email);

    cq.select(u).where(
        cb.and(inTenant, emailMatches)
    );

    return em.createQuery(cq).getResultList();
}
```

Here `tenantId` and `email` are placed into a typed expression tree, not concatenated as user-controlled JPQL syntax.

### 13.1. Criteria API does not replace an allowlist

Policy mistake:

```java
Path<?> sort = u.get(userSuppliedPropertyName);
```

Even though the Criteria API avoids string injection into JPQL source, users can still select properties/paths **that are unauthorized or costly in performance**.

Use an enum-to-path mapping:

```java
private static Path<?> sortPath(
        Root<UserAccount> u,
        AccountSortField field) {

    return switch (field) {
        case CREATED_AT -> u.get("createdAt");
        case EMAIL -> u.get("email");
        case DISPLAY_NAME -> u.get("displayName");
    };
}
```

And:

```java
Path<?> path = sortPath(u, field);

cq.orderBy(
    direction == Direction.ASC
        ? cb.asc(path)
        : cb.desc(path),
    cb.asc(u.get("id"))
);
```

### 13.2. Explicit ParameterExpression

You can declare:

```java
ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

cq.where(cb.equal(u.get("email"), emailParam));

TypedQuery<UserAccount> query = em.createQuery(cq);

query.setParameter("email", email);

return query.getResultList();
```

This pattern clearly shows the boundary between structure and value, and is useful when combining multiple optional predicates.

### 13.3. Static metamodel increases type safety

If the project uses the JPA static metamodel:

```java
u.get(UserAccount_.email)
```

it can reduce typos compared to `"email"`, though annotation processing/metamodel generation setup depends on the build configuration.

The static metamodel still does not decide which user is allowed to filter/sort by which field. Security policy must still be designed.

---

## 14. Dynamic table/partition/schema names

Sometimes native SQL needs to select a table across a set of partitions or one of several reports.

Do not do:

```java
String sql =
    "SELECT COUNT(*) FROM " + tableFromRequest;
```

You cannot bind a table name as a value:

```sql
SELECT COUNT(*) FROM ?
```

has no portable identifier-binding meaning in SQL.

### 14.1. Select from a list of constants

```java
public enum ReportTable {
    CURRENT_ORDERS,
    ARCHIVED_ORDERS
}
```

```java
private static String trustedTable(
        ReportTable table) {

    return switch (table) {
        case CURRENT_ORDERS -> "purchase_orders";
        case ARCHIVED_ORDERS -> "archived_purchase_orders";
    };
}
```

```java
String sql =
    "SELECT COUNT(*) FROM " + trustedTable(table)
    + " WHERE tenant_id = ?";

Object result = em.createNativeQuery(sql)
    .setParameter(1, tenantId)
    .getSingleResult();
```

This is controlled structure selection. `tenantId` remains a bind parameter.

### 14.2. Authorization must still be checked

Even if both tables are in the allowlist, a user does not necessarily have permission to read archived orders. An allowlist **prevents query-structure injection**, not authorization gaps.

### 14.3. Identifier quoting is not the default choice

Adding quotes around an arbitrary identifier might avoid some parsing issues, but still permits access to unauthorized tables/columns if there is no allowlist.

For dynamic schema and table names, prefer **designs that do not let users pick arbitrary identifiers**.

---

# Part IV — LIKE and wildcard characters

## 15. `LIKE` has two distinct layers of handling

A query may already prevent SQL injection:

```java
em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.displayName LIKE :pattern
    """,
    UserAccount.class
)
.setParameter("pattern", input)
.getResultList();
```

`input` is a data value and cannot alter the JPQL structure on its own.

However, `LIKE` has its own semantics:

- `%` represents a character sequence of any length.
- `_` represents a single character.
- An escape character can be used to search for literal `%` or `_`.

If the search UI expects **matching the exact string entered by the user as text**, binding `%` directly can turn into an overly broad search. This is not SQL injection, but a **wildcard injection/search semantics bug**.

### 15.1. Define the search API clearly

There are two different contracts:

**Contract A — User enters a pattern:** the user is intentionally allowed to use `%` and `_` as wildcards.

**Contract B — User enters plain text:** `%` and `_` must be searched as ordinary characters.

In most general search boxes, Contract B is easier to understand.

---

## 16. Escaping LIKE wildcards with `!`

To avoid complex differences with `\` across Java strings/SQL dialects, this example uses `!` as the escape character.

JPQL:

```jpql
SELECT u
FROM UserAccount u
WHERE LOWER(u.displayName)
      LIKE :pattern ESCAPE '!'
```

Java helper:

```java
private static String escapeLikeLiteral(String input) {
    return input
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}
```

Note the **order**: escape the escape character itself (`!`) before escaping the wildcards.

Substring search:

```java
String normalized =
    input.toLowerCase(Locale.ROOT);

String pattern =
    "%" + escapeLikeLiteral(normalized) + "%";

List<UserAccount> users = em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.tenantId = :tenant
      AND LOWER(u.displayName)
          LIKE :pattern ESCAPE '!'
    """,
    UserAccount.class
)
.setParameter("tenant", tenantId)
.setParameter("pattern", pattern)
.getResultList();
```

### 16.1. Input and pattern examples

| User input | After escaping | Contains pattern |
| --- | --- | --- |
| `Lan` | `Lan` | `%Lan%` |
| `100%` | `100!%` | `%100!%%` |
| `A_B` | `A!_B` | `%A!_B%` |
| `Hello!` | `Hello!!` | `%Hello!!%` |
| `!%_` | `!!!%!_` | `%!!!%!_%` |

The above explains the algorithm; the pattern is still bound as **a parameter** to prevent query injection.

### 16.2. Common mistake: escaping after adding intentional wildcards

Wrong:

```java
String pattern =
    escapeLikeLiteral("%" + input + "%");
```

This escapes the two `%` signs **intentionally added by the application**, preventing the query from performing a substring search.

Right:

```java
String pattern =
    "%" + escapeLikeLiteral(input) + "%";
```

### 16.3. `LOWER` and collation need separate testing

`LOWER(u.displayName)` and `toLowerCase(Locale.ROOT)` can differ with Unicode/collation/DB locale. That is a search semantics and index design issue, not a reason to skip binding.

### 16.4. Performance of `%keyword%`

A pattern starting with `%` usually cannot use a standard B-tree index as a regular prefix search. For large datasets, consider full-text/trigram indexes or an appropriate search engine, with corresponding query parameterization.

Do not weaken security just to “make the index work”.

---

## 17. Native SQL LIKE also needs binding and escaping

Equivalent SQL example:

```java
String pattern =
    "%" + escapeLikeLiteral(input) + "%";

@SuppressWarnings("unchecked")
List<UserAccount> users = em.createNativeQuery(
    """
    SELECT *
    FROM user_accounts
    WHERE tenant_id = ?
      AND display_name LIKE ? ESCAPE '!'
    """,
    UserAccount.class
)
.setParameter(1, tenantId)
.setParameter(2, pattern)
.getResultList();
```

**DB portability:** `LIKE` syntax/collation/escape semantics must be tested on the target database. JPQL `ESCAPE` and SQL dialect implementations should not be assumed to behave identically on every engine if there are Unicode/collation/escape quirks.

### 17.1. Do not merely block `%` and `_`

If the business wants to limit query cost, it can validate keyword length, number of filters, and number of results. But escaping wildcards for literal matching and binding to prevent injection remain two separate requirements.

### 17.2. DB-specific `ILIKE`/full-text queries

PostgreSQL `ILIKE` is a DB-specific SQL feature; bound parameters can be used in native SQL. Do not concatenate input just because you left JPQL.

---

# Part V — IN lists, NULLs, and dynamic filters

## 18. `IN` with a set of values: do not build the list by concatenating strings

Wrong:

```java
String idsCsv = ids.stream()
    .map(Object::toString)
    .collect(Collectors.joining(","));

String jpql =
    "SELECT u FROM UserAccount u WHERE u.id IN ("
    + idsCsv + ")";
```

With a strictly parsed `List<Long>`, direct injection risk may be lower than with string data; however, the pattern still has problems:

- Query structure is not reused.
- Easy to repeat mistakenly when switching to String identifiers.
- Prone to empty-list bugs.
- Hits bind value/SQL size limits.
- No control over element count/large queries.
- Sets a precedent of concatenating input into source.

### 18.1. Spring Data derived query

Repository example:

```java
public interface UserAccountRepository
        extends JpaRepository<UserAccount, Long> {

    List<UserAccount> findByTenantIdAndIdIn(
        Long tenantId,
        Collection<Long> ids
    );
}
```

Spring Data/provider handles parameterization accordingly. Verify empty-collection behavior on the version in use.

### 18.2. JPQL collection parameter

In many JPA/Hibernate setups, you can use:

```java
List<UserAccount> users = em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.tenantId = :tenant
      AND u.id IN :ids
    """,
    UserAccount.class
)
.setParameter("tenant", tenantId)
.setParameter("ids", ids)
.getResultList();
```

**Portability:** collection-valued parameter expansion and specific behavior must be verified against the target Jakarta Persistence/provider version, especially in native SQL. Do not assume JDBC `IN (?)` automatically expands a Java `List` on every driver.

### 18.3. Handle empty lists intentionally

If `ids` is empty and the contract is “select no records”:

```java
if (ids.isEmpty()) {
    return List.of();
}
```

Do not build:

```sql
WHERE id IN ()
```

and assume every database accepts it. Nor should you omit the `IN` condition when the list is empty, as that could **return all records**.

### 18.4. Limit list size

Example:

```java
if (ids.size() > 500) {
    throw new IllegalArgumentException(
        "Too many identifiers"
    );
}
```

The number 500 is only an illustrative product limit, not a JPA standard. Choose it based on workload, DB parameter limits, API contract, and SLO.

---

## 19. Native SQL `IN`: differences from JPQL

A mistake:

```java
em.createNativeQuery(
    "SELECT * FROM user_accounts WHERE id IN (?)",
    UserAccount.class
)
.setParameter(1, ids);
```

There is no guarantee that a JDBC `?` placeholder **automatically expands** a `List<Long>` into multiple SQL placeholders.

### 19.1. Explicit positional placeholders approach

Given an ID list parsed into `List<Long>` with a valid size:

```java
public List<?> findAccountsByIdsNative(
        List<Long> ids,
        Long tenantId) {

    if (ids.isEmpty()) {
        return List.of();
    }

    if (ids.size() > 500) {
        throw new IllegalArgumentException(
            "Too many IDs"
        );
    }

    String placeholders = String.join(
        ", ",
        java.util.Collections.nCopies(ids.size(), "?")
    );

    String sql = """
        SELECT *
        FROM user_accounts
        WHERE tenant_id = ?
          AND id IN (
        """
        + placeholders
        + ")";

    Query query = em.createNativeQuery(
        sql,
        UserAccount.class
    );

    query.setParameter(1, tenantId);

    for (int i = 0; i < ids.size(); i++) {
        query.setParameter(i + 2, ids.get(i));
    }

    return query.getResultList();
}
```

Here the code only generates a sequence of **constant `?` markers according to the count**, without inserting values into SQL. The SQL structure changes by marker count, while each value is still bound separately.

**Must be tested against the provider's native placeholder syntax.** Some stacks support named/list expansion or array parameters via extensions/database dialects, but one approach should not be assumed portable across all stacks.

### 19.2. Watch query count/plan cache impact

Lists of varying lengths produce distinct query texts. Under high load, consider temporary tables, table-valued parameters, native array binding, or joining a staging table depending on the DB, though that is database-specific design.

### 19.3. Do not insert data after joining

Wrong:

```java
String sql = "WHERE email IN ('"
    + String.join("','", emailsFromRequest)
    + "')";
```

Even if each item looks like an email, that is still concatenating values into SQL source.

---

## 20. `NULL` does not use equality operators like normal values

SQL three-valued logic has specific semantics:

```sql
email = NULL
```

is not equivalent to:

```sql
email IS NULL
```

JPQL also distinguishes:

```jpql
WHERE u.email IS NULL
```

and:

```jpql
WHERE u.email = :email
```

with `:email` bound to `null`.

### 20.1. Explicit optional filter

If null means “do not filter”:

```java
String jpql = """
    SELECT u
    FROM UserAccount u
    WHERE u.tenantId = :tenant
    """;

if (email != null) {
    jpql += " AND u.email = :email";
}
```

Then bind only when the predicate is present:

```java
TypedQuery<UserAccount> q =
    em.createQuery(jpql, UserAccount.class)
      .setParameter("tenant", tenantId);

if (email != null) {
    q.setParameter("email", email);
}
```

This is **concatenation of a constant query fragment**, without inserting raw values. However, with many filters, the Criteria API or a typed query builder generally helps avoid mistakes.

### 20.2. Do not use `${input}` to alter predicates

Binding `null` to a parameter cannot be treated as a portable substitute for properly constructing `IS NULL` or deciding to omit a filter. Input semantics must be defined.

### 20.3. SQL NULL semantics are not an injection vulnerability

A query `email = :email` returning zero rows when `email` is null may be a logic bug, not evidence of injection. Distinguish syntax safety bugs from business logic bugs.

---

## 21. Optional filters with the Criteria API

A search method with mandatory tenant and optional email/displayName:

```java
public List<UserAccount> search(
        Long tenantId,
        String email,
        String displayName) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaQuery<UserAccount> cq =
        cb.createQuery(UserAccount.class);

    Root<UserAccount> root =
        cq.from(UserAccount.class);

    List<Predicate> where = new ArrayList<>();

    where.add(
        cb.equal(root.get("tenantId"), tenantId)
    );

    if (email != null && !email.isBlank()) {
        where.add(
            cb.equal(root.get("email"), email)
        );
    }

    if (displayName != null &&
            !displayName.isBlank()) {

        String pattern = "%" +
            escapeLikeLiteral(
                displayName.toLowerCase(Locale.ROOT)
            )
            + "%";

        where.add(
            cb.like(
                cb.lower(root.get("displayName")),
                pattern,
                '!'
            )
        );
    }

    cq.select(root)
      .where(where.toArray(new Predicate[0]))
      .orderBy(cb.asc(root.get("id")));

    return em.createQuery(cq).getResultList();
}
```

Imports:

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
```

### 21.1. The tenant predicate must not be optional based on input

The example above always adds `tenantId` to the conditions. Do not design something like:

```java
if (tenantId != null) {
    where.add(...);
}
```

if business rules require all queries to be tenant-scoped. The tenant should come from a verified authenticated context, not arbitrarily from the client.

### 21.2. Criteria API does not bypass authorization

A Criteria query safely built against SQL syntax injection can still return unauthorized data if the repository forgets the tenant/ownership filter.

---

# Part VI — Pagination, sorting, and performance

## 22. Use `setFirstResult` and `setMaxResults` instead of concatenating LIMIT/OFFSET

With JPQL:

```java
List<UserAccount> users = em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.tenantId = :tenant
    ORDER BY u.createdAt DESC, u.id DESC
    """,
    UserAccount.class
)
.setParameter("tenant", tenantId)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
```

### 22.1. Validate pageSize and offset

```java
if (offset < 0) {
    throw new IllegalArgumentException(
        "Offset must be non-negative"
    );
}

if (pageSize < 1 || pageSize > 100) {
    throw new IllegalArgumentException(
        "Page size must be between 1 and 100"
    );
}
```

These bounds are product examples. Set ceilings appropriate for your SLA and database.

### 22.2. Do not let clients control SQL LIMIT fragments

Wrong:

```java
String sql = "SELECT * FROM user_accounts LIMIT "
    + limitFromRequest;
```

Even if you can parse the integer before concatenating to reduce injection risk, the JPA pagination API is a cleaner choice when using JPA. For specialized native SQL, bind LIMIT/OFFSET when supported by the provider/DB or use the corresponding API.

### 22.3. Native query pagination needs testing

`setFirstResult`/`setMaxResults` on native queries has support and translation behavior dependent on provider/version/dialect, especially with stored procedures or result set mappings. Test the behavior on the target DB.

### 22.4. Parameterization can help plan reuse

A fixed query with parameters gives the provider/driver/database an opportunity to reuse parses/plans. However:

- The DB optimizer may choose plans based on parameter values.
- `IN` list expansion changes the query text.
- Query caching and plan caching have their own rules.
- Parameterization does not automatically make queries fast.
- Parameter sniffing can create plan-quality tradeoffs depending on the database.

**Security is the mandatory reason; performance is a potential benefit, not an absolute promise.**

---

## 23. Long `LIKE` inputs and query resource exhaustion

Even when bound properly, a user can still send very expensive search inputs:

```text
keyword tens of thousands of characters long
pattern %...%
sort on an unindexed column
very large pageSize
many OR predicates
```

Parameterization stops injection; **it does not automatically prevent denial-of-service via query cost**.

Design for:

- Maximum keyword length.
- Pagination cap.
- Appropriate query timeout.
- Allowed sorts/filters.
- Good indexes/plans.
- Rate limiting.
- Auditing suspicious query patterns.
- Tenant scoping.
- Circuit breakers or workload isolation if needed.

Never concatenate untrusted input into the query string for performance reasons.

---

# Part VII — Safety in Spring Data JPA

## 24. Derived query methods naturally avoid dangerous JPQL concatenation

Example:

```java
public interface UserAccountRepository
        extends JpaRepository<UserAccount, Long> {

    Optional<UserAccount> findByTenantIdAndEmail(
        Long tenantId,
        String email
    );
}
```

Spring Data constructs the query from developer-defined property names and binds values from repository parameters. When used properly, this reduces string-concatenation bugs.

### 24.1. Derived queries do not guarantee authorization

If the method is:

```java
findByEmail(email)
```

but the multi-tenant system requires tenant scope, the query can still return an account from another tenant.

Security review must check **the allowed data scope**, not just whether injection is present.

### 24.2. Spring Data `@Query` uses parameters

```java
public interface UserAccountRepository
        extends JpaRepository<UserAccount, Long> {

    @Query(
        """
        SELECT u
        FROM UserAccount u
        WHERE u.tenantId = :tenant
          AND u.email = :email
        """
    )
    Optional<UserAccount> findExact(
        @Param("tenant") Long tenantId,
        @Param("email") String email
    );
}
```

This is a JPQL `@Query` with named parameters.

### 24.3. Native queries in Spring Data

```java
@Query(
    value = """
        SELECT *
        FROM user_accounts
        WHERE tenant_id = :tenant
          AND email = :email
        """,
    nativeQuery = true
)
Optional<UserAccount> findExactNative(
    @Param("tenant") Long tenantId,
    @Param("email") String email
);
```

Spring Data JPA with a provider such as Hibernate can support native named params depending on the configuration in use. Do not treat this syntax as **portable proof across every provider/JPA version**, and write integration tests.

### 24.4. Sort/Pageable from the client

Spring Data has mechanisms for `Sort` and `Pageable`, yet the application should still restrict allowed properties:

```java
private static final Set<String> ALLOWED_SORTS =
    Set.of("createdAt", "email", "displayName");
```

Do not assume every property path supplied by the client is an allowed sort/filter field. A native SQL sort path or function expression may require even tighter control.

### 24.5. Do not turn Spring Expression Language into a raw SQL template

Some Spring Data features allow expressions in annotations. Do not turn user input into a **query fragment** via string interpolation. Keep a clear distinction between an **expression evaluating to a bound value** and an **expression building SQL structure**.

---

# Part VIII — Tenant isolation and authorization

## 25. Parameter binding does not replace permission checks

Consider two queries that are both bound safely:

```java
em.createQuery(
    "SELECT u FROM UserAccount u WHERE u.id = :id",
    UserAccount.class
)
.setParameter("id", userId)
.getSingleResult();
```

and:

```java
em.createQuery(
    """
    SELECT u
    FROM UserAccount u
    WHERE u.id = :id
      AND u.tenantId = :tenant
    """,
    UserAccount.class
)
.setParameter("id", userId)
.setParameter("tenant", authenticatedTenantId)
.getSingleResult();
```

Both prevent syntax injection. Yet in a multi-tenant application, the first query can be **IDOR/BOLA** if the caller is not permitted to access the entity with that ID.

### 25.1. Do not take an arbitrary tenant ID from the request

Authorization mistake:

```java
Long tenantId = request.getParameter("tenantId");
```

and then use it directly as the basis for read permission.

Sound design resolves the authenticated principal, memberships, scope, and tenant from a verified security context/authorization service.

### 25.2. Every query path must be scoped

Including:

- Normal SELECT.
- Native SQL.
- Batch UPDATE/DELETE.
- JPQL bulk DML.
- Reports/exports.
- Count/exists endpoints.
- Background jobs.
- Search endpoints with dynamic filters.

A new repository method cannot automatically inherit tenant protection without explicit design.

### 25.3. Database row-level security is an additional layer

Some DBs such as PostgreSQL support row-level security (RLS) to enforce policies at the DB layer. RLS can add defense-in-depth, but requires careful role/session context configuration and thorough testing.

Query parameterization must still be used; RLS **does not replace bind parameters**.

### 25.4. Do not confuse “ID is bound” with “allowed to view ID”

This is one of the most important confusions in data access security.

---

## 26. Query structure and database user privileges

Even when all values are bound, the database account granted to the application should not hold unnecessary privileges:

- Do not use superuser credentials to serve HTTP requests.
- Restrict DDL/administrative permissions.
- Grant SELECT/INSERT/UPDATE/DELETE only on required objects.
- Separate a read-only/reporting role if sensible.
- Manage secrets securely.
- Control stored procedures with elevated privileges.
- Audit permissions of batch jobs and service accounts.

This is **least privilege** — a defense layer if a logic bug or injection ever appears in another code path.

### 26.1. Parameterization does not protect against intentionally called dangerous raw SQL

If the code has an endpoint executing a native `DELETE` across all records due to flawed business logic, even if all values are bound, data can still be deleted erroneously.

Do not equate SQL injection prevention with business/permission correctness.

---

# Part IX — Testing and monitoring

## 27. Unit tests for parameterized methods

We can verify that query builder logic uses a fixed template and binds values.

One testable design separates input parsing:

```java
record AccountSearchRequest(
    String email,
    AccountSortField sortField,
    Direction direction
) {
}
```

With `parseSortField`:

```java
@Test
void rejectsUnknownSortField() {
    assertThrows(
        IllegalArgumentException.class,
        () -> parseSortField(
            "someUnexpectedDatabaseColumn"
        )
    );
}
```

This test proves the allowlist works, but **does not itself prove the actual JPQL is parameterized**. DAO/repository tests with the JPA provider are needed.

### 27.1. Testing with single quotes

```java
@Test
void emailWithSingleQuoteIsUsedAsLiteralValue() {
    String email = "o'hara@example.test";

    // Fixture: a valid account with the email above.
    createAccountFixture(
        100L, email, "O'Hara"
    );

    List<UserAccount> rows =
        service.findByEmail(100L, email);

    assertEquals(1, rows.size());
    assertEquals(email, rows.get(0).getEmail());
}
```

The illustrative helpers (`createAccountFixture`, `service.findByEmail`) must be implemented in the test project.

The goal is that data containing special characters must **match literally**, without causing query errors or altering the predicate.

### 27.2. Testing strings resembling SQL syntax

Harmless test inputs can be used:

```text
O'Reilly
name;with:semicolon
text -- comment-looking
a'b
```

Tests expect these strings to be processed **as data** when bound.

Tests do not need to become exploit tools; they simply verify the query does not alter its structure or return other rows.

---

## 28. Integration tests against a real database

Test the entire query path:

1. Create schema from migrations.
2. Insert fixtures for two tenants.
3. Run DAO methods with normal inputs and special characters.
4. Verify SQL bind behavior through exact results.
5. Verify tenant scoping.
6. Verify sorting allowlist.
7. Verify `LIKE` literal wildcards.
8. Verify empty `IN` lists.
9. Verify native SQL placeholder compatibility.
10. Verify pagination limits.
11. Verify native UPDATE/DELETE does not affect out-of-scope rows.
12. Run against the target provider/driver/database.

### 28.1. Do not test only the return count

If a query lacks a tenant predicate, it can still return one row in an overly simple fixture. Tests need **rows from another tenant with identical values** to catch leaked data.

### 28.2. Test new queries after code changes

Security is a property of **every code path**. The search method might be parameterized while an export endpoint still uses string concatenation. Review/test the repository layer by route and business operation.

---

## 29. Integration tests for literal `%` and `_` in LIKE

Suppose the fixture is:

```text
Tenant 100:
  displayName = "100% Complete"
  displayName = "1000 Complete"
  displayName = "A_B"
  displayName = "AXB"
```

If the user searches for literal `100%`, the expected result contains only `"100% Complete"` under contains-matching semantics.

If searching for literal `A_B`, the expected result includes `"A_B"` without automatically including `"AXB"` just because `_` is a wildcard.

### 29.1. Pseudo-code test

```java
@Test
void percentIsEscapedAsLiteralForPlainTextSearch() {
    List<UserAccount> rows =
        searchService.searchByName(100L, "100%");

    assertTrue(
        rows.stream().anyMatch(
            u -> u.getDisplayName().equals("100% Complete")
        )
    );

    assertFalse(
        rows.stream().anyMatch(
            u -> u.getDisplayName().equals("1000 Complete")
        )
    );
}
```

The fixture must be committed before the test, and `searchByName` uses `escapeLikeLiteral` + `ESCAPE '!'` as shown in section 16.

### 29.2. Testing the escape character

With fixture name `"Hello!"`, input `"Hello!"` must be found accurately. Forgetting `.replace("!", "!!")` can cause the pattern to be misinterpreted.

### 29.3. Verify on the target DB

A test on H2 can differ from PostgreSQL/MySQL in collation and escape behavior. For critical search semantics, test on the same engine/version as production.

---

## 30. Testing the ORDER BY allowlist

Test these inputs:

| User input | Expected |
| --- | --- |
| `createdAt` | Maps to trusted `u.createdAt` |
| `email` | Maps to trusted `u.email` |
| `displayName` | Maps to trusted `u.displayName` |
| `unknownField` | Rejected |
| Input with spaces/structural characters | Rejected |
| `null` | Uses defined default |
| `direction=ASC` | Enum ASC |
| `direction=DESC` | Enum DESC |
| Other direction | Rejected |

### 30.1. Test structure, not just exceptions

A field outside the allowlist must be rejected **before building the query text**, rather than waiting for the provider to report an invalid path at runtime.

### 30.2. Do not let clients pass JPQL snippets

Avoid APIs like:

```text
sort = "u.createdAt DESC, u.email ASC"
```

if it accepts raw JPQL fragments. Let clients choose discrete allowed fields/directions.

---

## 31. Security regression test for native UPDATE

Fixture:

```text
Tenant 100: user id=1, displayName=Alice
Tenant 200: user id=2, displayName=Bob
```

When a caller in tenant 100 triggers an operation updating `id=2`, it must not affect tenant 200.

Scoped native SQL example:

```java
int affected = em.createNativeQuery(
    """
    UPDATE user_accounts
    SET display_name = ?
    WHERE tenant_id = ?
      AND id = ?
    """
)
.setParameter(1, "New Name")
.setParameter(2, authenticatedTenantId)
.setParameter(3, targetId)
.executeUpdate();
```

If `authenticatedTenantId=100` and `targetId=2`, affected rows must be 0.

This tests **authorization/tenant scoping**. All values remain parameterized.

### 31.1. Do not check only the affected row count

After transaction commit, use a new EntityManager to read the tenant 200 row and confirm `"Bob"` is unchanged.

### 31.2. Native bulk UPDATE can leave L1 stale

Tests must open a new context to verify persisted data rather than relying on a managed entity in the context that executed the bulk SQL.

---

## 32. Logging parameter values can leak data

When debugging queries, many developers enable SQL/bind logs. With Hibernate 6 in dev/test:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

At TRACE, parameter values can be logged:

```text
binding parameter [1] as [VARCHAR] - [alice@example.test]
```

**Even though binding prevents injection**, logs can still reveal personal data.

### 32.1. Logging rules

- Do not enable bind TRACE by default in production.
- Redact emails/tokens/PII when needed.
- Log only appropriate metadata/correlation IDs.
- Limit log retention and access permissions.
- Do not return raw SQL/bind values in HTTP 500 responses.
- Do not log passwords, API keys, or secrets.
- Consider hashing tokenized identifiers when tracking incidents.

### 32.2. Do not treat logs with placeholders as conclusive proof

A Hibernate SQL log containing `?` signals that the query has parameters, but you still need to check **fragments concatenated earlier**. One part of the query structure could be input-controlled while other predicates are safely bound.

---

# Part X — Common misconceptions

## 34. “JPA automatically prevents all SQL injection”

False. JPA provides parameter binding and the Criteria API, yet developers can still write:

```java
em.createQuery(
    "SELECT u FROM UserAccount u WHERE u.email = '"
    + input + "'"
);
```

An ORM cannot rescue a query template already altered by input before parsing.

## 35. “Just replacing single quotes is enough”

False. Manual escaping can fail across drivers, dialects, encodings, and contexts. Use bound parameters instead of trying to guess every syntax variation.

## 36. “`@Query` automatically parameterizes even if values are concatenated into the string”

False. A `@Query` annotation with named parameters and proper binding is safe for values. If the application or a framework expression constructs raw query fragments from input, the risk remains.

## 37. “Column names can be bound as a String”

False. `ORDER BY :field` does not mean selecting the identifier specified by the string parameter. Use an enum/allowlist or Criteria AST.

## 38. “An alphanumeric regex is enough for dynamic identifiers”

Insufficient. A regex does not decide whether that property is permitted by policy. Use a specific allowlist.

## 39. “Binding a LIKE pattern is enough to search literal text”

False when `%` and `_` have wildcard semantics. Escape according to the contract to prevent semantic overmatching, while binding the pattern to prevent injection.

## 40. “A single JDBC placeholder automatically expands a List”

Not portable. JPQL/ORM extensions and native JDBC have different list binding rules. Use verified collection support or generate the placeholder count and bind each element.

## 41. “Dropping WHERE for an empty IN list makes sense”

Very dangerous. `IN []` usually means **no records**, not all records. Dropping the filter can cause mass data exposure.

## 42. “Binding tenantId means the caller is allowed to read that tenant”

False. Binding protects syntax; tenant scope must come from a verified security context/authorization.

## 43. “SQL logs containing `?` mean the query has no injection risk”

Not necessarily. Another part of the query structure might still be concatenated from input. Review the entire query builder.

## 44. “Parameterization makes every query faster”

No such guarantee. Plan quality, indexes, cardinality, SQL shape, and the DB optimizer still determine performance.

## 45. “Native SQL cannot be parameterized”

False. `EntityManager.createNativeQuery(...).setParameter(...)` and JDBC `PreparedStatement` both provide value binding mechanisms. You just need to know provider/dialect limitations.

## 46. “Email validation replaces parameter binding”

False. Validation protects business shape; binding protects the syntax/data boundary.

## 47. “Only data coming directly from HTTP is untrusted”

False. Data fetched from queues, CSVs, external APIs, or old database records can also be untrusted. Do not create second-order injection.

---

# Part XI — Practice exercises

## 48. Scenarios with solutions

### Exercise 1. Concatenating email into JPQL

```java
String jpql =
    "SELECT u FROM UserAccount u WHERE u.email = '"
    + email + "'";
```

**Solution:** Use `WHERE u.email = :email` and `.setParameter("email", email)`.

### Exercise 2. Concatenating account ID into SQL

```java
String sql =
    "SELECT * FROM user_accounts WHERE id = " + rawId;
```

**Solution:** Parse/validate ID as `Long`; use a positional parameter and `setParameter`. Do not concatenate raw input.

### Exercise 3. JPQL has `:email` but binds name `userEmail`

**Solution:** The binding name must match `email`, without a colon. This is a programming bug, not a missing row.

### Exercise 4. Where do JPQL positional parameters start?

**Solution:** Indexing starts at 1: `?1` corresponds to `setParameter(1, ...)`.

### Exercise 5. Native query using named params with Hibernate

**Solution:** It may be supported by Hibernate, but when portability matters, verify against the target JPA/provider/version. Do not generalize to every provider.

### Exercise 6. User-supplied ORDER BY

**Solution:** Do not concatenate directly and do not bind as a value. Map field/direction via an enum/allowlist to trusted fragments or Criteria order expressions.

### Exercise 7. Sort field matches regex `[A-Za-z0-9_.]+`

**Solution:** An allowlist is still required because valid characters do not prove the user is authorized to sort by that field.

### Exercise 8. Searching for literal `100%`

**Solution:** Escape `%` to `!%` and use `ESCAPE '!'`, then bind the pattern. If wrapping with surrounding `%`, escape the input first.

### Exercise 9. Searching for literal `A_B`

**Solution:** Escape `_` to `!_` so `_` is not treated as a wildcard.

### Exercise 10. Input contains `!`

**Solution:** Escape `!` to `!!` before `%` and `_` to ensure the pattern retains exact literal meaning.

### Exercise 11. Empty `IN` list

**Solution:** Return an empty result or handle according to contract. Do not drop the filter and return the entire table.

### Exercise 12. Native `IN (?)` with Java `List<Long>`

**Solution:** Not portable. Use provider-supported list binding or generate a fixed number of placeholders matching the list length and bind each value.

### Exercise 13. User sends 100,000 IDs

**Solution:** Binding does not prevent query/resource exhaustion. Enforce an input limit and consider a staging/table-valued strategy.

### Exercise 14. Filter `email = :email` with `email=null`

**Solution:** Use `IS NULL` if you intend to find null rows, or omit the predicate if null means “do not filter”. Rules must be explicit.

### Exercise 15. User in tenant 100 sends `tenantId=200`

**Solution:** Do not trust input for authorization. Obtain the tenant from the authenticated context and verify membership/ownership.

### Exercise 16. Native UPDATE already binds name and ID

**Solution:** Still must add `tenant_id`/ownership predicates and check affected rows; binding does not replace authorization.

### Exercise 17. `@BatchSize` in Hibernate

**Solution:** Not directly related to injection; nor does it automatically improve the safety of dynamic queries.

### Exercise 18. SQL logs contain bind values

**Solution:** Can leak PII/secrets. Restrict TRACE, redact, and do not send raw SQL errors to clients.

### Exercise 19. Native PostgreSQL JSON operator `?`

**Solution:** Can conflict with provider parameter parsing. Use compatible syntax or a JDBC adapter with integration tests. Do not concatenate raw input to avoid the parser.

### Exercise 20. Query has `LIMIT` taken from request

**Solution:** Validate page size and prefer `setMaxResults`/`setFirstResult` where appropriate. Do not concatenate raw limits.

### Exercise 21. Dynamic report table name

**Solution:** Choose from an enum/allowlist of constants; never bind table names as values or accept arbitrary table names.

### Exercise 22. Input already stored in the database, then concatenated into SQL

**Solution:** Still untrusted data, potential second-order injection. Bind even when values come from the DB.

### Exercise 23. Search has `%keyword%` and index is not used

**Solution:** That is a query performance issue. Consider full-text/trigram/index strategies; do not drop parameterization.

### Exercise 24. `CriteriaBuilder` uses `root.get(requestedField)`

**Solution:** Does not automatically enforce permissions/sort policy. Map input through an enum field allowlist.

### Exercise 25. Spring Data `findByTenantIdAndEmail`

**Solution:** Derived queries parameterize values; ensure the tenant ID comes from the authenticated context and the method is used properly.

### Exercise 26. Tests only use email `alice@example.com`

**Solution:** Not enough to catch dangerous string concatenation. Add special characters such as quotes and test both native and JPQL paths.

### Exercise 27. Client sends `sort=createdAt DESC`

**Solution:** The API should accept field/direction separately or parse from an allowlist; do not accept raw JPQL fragments.

### Exercise 28. Native DELETE affects all tenants

**Solution:** This is an authorization/tenant-scoping bug, even if all values are parameterized. Add policies and test cross-tenant writes.

### Exercise 29. Applying SQL string escaping and still calling `setParameter`

**Solution:** Can corrupt the input incorrectly. For equality, bind the original value; for LIKE wildcards, use a dedicated escape helper for pattern semantics.

### Exercise 30. Passing `List<String>` emails into native SQL IN

**Solution:** Do not join with quotes. Use placeholders/typed binding, or a verified provider-specific list parameter.

### Exercise 31. A JPQL query gets property names from untrusted configuration

**Solution:** Configuration can also be untrusted input. Accept only allowed paths or application-owned query templates.

### Exercise 32. Query has no injection but still returns 10 million rows

**Solution:** Needs pagination, authorization, rate limits, query timeout, and indexes. Parameterization does not solve resource exhaustion.

### Exercise 33. Database user has privileges to create/drop schemas

**Solution:** Apply least privilege to limit damage if a bug occurs in another SQL path.

### Exercise 34. Query `u.email = :email` is safely bound, but the request provides an arbitrary ID

**Solution:** Injection safety does not replace object-level access checks. Add ownership/tenant authorization.

### Exercise 35. Integration tests pass on H2 but PostgreSQL LIKE behaves differently

**Solution:** Test collation, escape semantics, and SQL placeholder behavior on the production-equivalent provider/database.

---

## 49. Solution decision checklist

When building any JPQL/native SQL query that accepts data from outside the application, follow this order:

1. **Identify structure**: which parts are chosen by code and which are user values?
2. **Keep the template trusted**: never concatenate raw input into JPQL/SQL source.
3. **Bind values**: use named/positional parameters matching the provider/version.
4. **Allowlist structural choices**: field, direction, operator, table, function.
5. **Business validation**: format, type, size, value ranges.
6. **LIKE semantics**: plain text needs wildcard escaping, pattern search needs an explicit contract.
7. **Collection semantics**: empty `IN`, size limits, native expansion portability.
8. **Authorization**: tenant, owner, role, and object scope.
9. **Resource safety**: pagination, timeouts, rate limits, indexes/plans.
10. **Database correctness**: constraints, schema, transaction boundaries.
11. **Real testing**: JPQL, native, sorting, LIKE, and cross-tenant access.
12. **Safe logging**: do not expose SQL/bind values containing sensitive data.

---

## 50. Decision diagram

```text
                  Data entering a query
                            |
                            v
               Is it a data value?
                   /                 \
                 Yes                  No
                 |                     |
                 v                     v
          Use bind parameter      Is it query structure:
          + proper Java type      identifier/keyword/operator?
                 |                     |
                 |                     v
                 |                Take only from allowlist
                 |                or trusted templates
                 |                     |
                 +----------+----------+
                            |
                            v
                 Any LIKE/IN/NULL involved?
                            |
                +-----------+------------+
                |           |            |
                v           v            v
           Escape LIKE   Handle list   Define null
            wildcards    empty/limit   semantics
                |           |            |
                +-----------+------------+
                            |
                            v
                Apply tenant/authorization
                            |
                            v
               Apply resource limits
                            |
                            v
               Execute via JPA/JDBC binding
                            |
                            v
               Verify results + audit safely
```

**A safe query not only prevents injection, it also protects the right data scope and resources.**

---

## 51. Summary

The lesson can be distilled into three non-negotiable rules:

**Rule 1 — Values are always bound:**

```java
String jpql =
    "SELECT u FROM UserAccount u WHERE u.email = :email";

em.createQuery(jpql, UserAccount.class)
  .setParameter("email", input)
  .getResultList();
```

**Rule 2 — Dynamic structure must be selected from an allowed set:**

```java
String orderBy = switch (sortField) {
    case CREATED_AT -> "u.createdAt";
    case EMAIL -> "u.email";
    case DISPLAY_NAME -> "u.displayName";
};
```

**Rule 3 — Safe query source does not replace data policy:**

```jpql
WHERE u.id = :id
  AND u.tenantId = :authenticatedTenant
```

with `authenticatedTenant` taken from a verified security context and paired with appropriate business authorization logic.

Final key takeaways:

- **JPQL still carries injection risk if input is concatenated into JPQL text**; the ORM cannot fix that mistake automatically.
- **Native SQL supports parameter binding**; when portability matters, verify marker/named parameter support per provider/version.
- **Named and positional params represent data only**, never table/column names or SQL keywords.
- **Dynamic `ORDER BY` requires an allowlist**, even when using the Criteria API.
- **`LIKE` requires escaping `%`, `_`, and the escape character** if input is interpreted as plain text.
- **Empty `IN` lists must be handled explicitly**, never dropping the filter and accidentally reading the whole table.
- **Binding does not replace validation, authorization, or tenant isolation**.
- **Parameterized native/bulk DML can still leave the JPA persistence context stale** and must handle transaction semantics.
- **Never judge safety solely from SQL logs showing `?`**, as another part of the query may still concatenate raw input.
- **Query security must be tested on a real database/provider**, including `LIKE` specifics, native parameter syntax, and cross-tenant requests.

**Parameterization is a mandatory barrier between untrusted values and JPQL/SQL syntax. Let the application control query structure, let JPA/JDBC bind data, and let authorization decide which records a user is allowed to act upon.**
