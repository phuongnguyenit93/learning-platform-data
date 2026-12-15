# JPQL injection: when ORM queries are controlled by untrusted data

> **Chapter:** ORM and HQL  
> **Lesson:** JPQL injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — explores injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. The module scope covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense. This lesson focuses on **JPQL and HQL** in the data access layer of Java applications.

## Learning objectives

After this lesson, learners will be able to:

1. Explain JPQL injection and why **using JPA/Hibernate does not inherently eliminate injection**.
2. Distinguish JPQL, HQL, native SQL, and the Criteria API by how they accept **query structure** and **parameter values**.
3. Identify sources, data flows, and sinks, including JPQL assembled in helpers, repositories, jobs, and from stored data.
4. Remediate injection-prone queries using `TypedQuery`, `setParameter`, named queries, or the Criteria API.
5. Restrict property names, sort directions, projections, and dynamic operators using **business-driven allowlists**.
6. Design tests demonstrating that data remains strictly a value, query structure cannot be modified without authorization, and object-level access controls are enforced.

## 1. What is JPQL and where does injection happen?

**JPQL (Java Persistence Query Language)** is an object-level query language in Jakarta Persistence/JPA. Instead of referencing physical table and column names directly like SQL, JPQL references **entities, properties, and relationships** mapped in Java classes.

Suppose there is a `Customer` entity with properties `id`, `email`, and `tenantId`:

```jpql
SELECT c
FROM Customer c
WHERE c.email = :email
```

In this query:

- `Customer` is the **entity name**, not necessarily the table name.
- `c.email` is an entity **property**, not necessarily the SQL column name.
- `:email` is a **named parameter** for passing a value.
- The JPA provider (such as Hibernate) parses the JPQL and translates it into the corresponding SQL query.

**JPQL injection** occurs when an application places untrusted data into **JPQL text or structure** in a way that causes the data to be parsed as part of the query language rather than as an independent value.

A critical observation: **JPA provides safe parameter-binding APIs, yet also exposes APIs that execute queries built from strings**. If a developer concatenates external data into `createQuery(...)`, the ORM remains vulnerable to injection.

## 2. Distinguishing JPQL, HQL, native SQL, and Criteria API

| Query mechanism | Language/structure | What needs protection |
|---|---|---|
| **JPQL** | Query string using JPA entities and properties | Never concatenate input into the string; use `setParameter` for values |
| **HQL** | Hibernate Query Language, supporting JPQL and Hibernate-specific extensions depending on version | Apply the same principles; check Hibernate-specific syntax/features |
| **Native SQL** | Raw SQL sent directly to the DBMS via ORM/JDBC | Provider/driver prepared/bind parameters; allowlist dynamic identifiers |
| **JPA Criteria API** | Objects constructing a typed query expression tree | Values are parameters/expressions; still allowlist caller-selected properties, functions, and structures |
| **Spring Data derived query** | Method names converted by the framework into fixed-model queries | Typically safe at value positions; still review Sort, `@Query`, specifications/raw queries |
| **Named query** | Queries pre-declared via `@NamedQuery` or configuration | Bind values; do not concatenate input to build new query strings |

JPQL/HQL injection shares the same fundamental nature as SQL injection: **untrusted data alters query logic**. However, they are not identical at the syntax level. A raw SQL snippet is not necessarily valid JPQL, because JPQL operates on entities, properties, joins, and expressions supported by the JPA provider.

Exploitability also depends on the provider, dialect, version, DB privileges, entity mappings, and features exposed by the application. One should not assume every JPQL flaw leads to executing a second SQL statement or OS command execution.

## 3. Root-cause example: concatenating strings into JPQL

Consider a repository that looks up customers by email.

### 3.1. Unsafe approach

```java
public List<Customer> findByEmailUnsafe(
        EntityManager em, String emailFromRequest) {

    String jpql =
        "SELECT c FROM Customer c WHERE c.email = '" +
        emailFromRequest + "'";

    return em.createQuery(jpql, Customer.class)
             .getResultList();
}
```

With a normal email `alice@example.test`, the resulting query looks valid:

```jpql
SELECT c FROM Customer c
WHERE c.email = 'alice@example.test'
```

However, when a request string contains quotes or expressions meaningful to JPQL, the assembled text may no longer represent **a single email equality condition**. Illustrative example in this lesson:

```text
' OR '1'='1
```

If concatenated as above, the condition could take the form:

```jpql
WHERE c.email = '' OR '1'='1'
```

This is a **conceptual** example showing how a value can introduce an extra logical condition. The accepted syntax and actual impact must be verified with the exact JPQL/HQL provider version in use, in an authorized test environment. Real-world exploitability should not be inferred from a single character example alone.

**The problem lies in string concatenation**: the provider receives the entire `jpql` string as query-language text. The ORM has no way to know which part of the string the developer intended as user data.

### 3.2. Safe approach with named parameters

```java
public List<Customer> findByEmail(
        EntityManager em, String emailFromRequest) {

    String jpql =
        "SELECT c FROM Customer c WHERE c.email = :email";

    return em.createQuery(jpql, Customer.class)
             .setParameter("email", emailFromRequest)
             .getResultList();
}
```

In this approach, the structure `SELECT ... WHERE c.email = :email` is defined by code. `emailFromRequest` is passed through the `setParameter` API and must be handled as **a single value at the placeholder position**, not as a new JPQL fragment.

If the value contains quotes or resembles a logical condition, the query only matches entities whose email equals **that exact string value**. The exact same value can be safe or dangerous depending on how it reaches the sink.

## 4. The source → sink model in JPA/Hibernate

```text
Untrusted sources
  HTTP / path / query / JSON / file / queue / DB / webhook
                 |
                 v
    Controller / service / mapper
                 |
                 v
        Repository / DAO layer
                 |
       +---------+----------+
       |                    |
       v                    v
Concatenate input into    Keep query structure fixed
    JPQL text                 + bind parameters
       |                    |
       v                    v
EntityManager.createQuery  EntityManager.createQuery
       |                    |
       v                    v
  JPQL/HQL parser        JPQL/HQL parser
       |                    |
       v                    v
SQL may deviate from      Values cannot introduce
      intent                   new syntax
       |                    |
       v                    v
Database                Database
```

Common **sources**:

- `@PathVariable`, `@RequestParam`, `@RequestBody` in Spring MVC.
- Headers, cookies, CSV/JSON import fields, webhooks, queues.
- Previously stored data such as report names, tenant codes, search configurations, display field names.
- Text generated by another service or an AI model.

**Sinks** to inspect closely:

- `EntityManager.createQuery(String)` and `createQuery(String, Class)`.
- `Session.createQuery(String)` in Hibernate.
- `createMutationQuery(...)` or the corresponding Hibernate version API.
- `EntityManager.createNativeQuery(...)` when using native SQL.
- Custom wrappers like `findByFilter(queryText)`, custom repositories, helpers concatenating `WHERE`/`ORDER BY`.
- Dynamically configured query strings or strings passed from jobs/imports.

Do not search only for the method name `createQuery`. A repository class named `safeSearch` could still concatenate input into a string before calling a lower-level API. Conversely, not every `createQuery` call is dangerous: **fixed query text with proper parameter binding** has no JPQL injection at those value positions.

## 5. Using TypedQuery and parameter binding properly

The JPA API allows naming parameters or referencing them by position. `TypedQuery<T>` specifies the result type and improves code correctness, while injection security comes primarily from **how the query structure is built and how inputs are bound**.

### 5.1. Named parameter

```java
TypedQuery<Customer> query = em.createQuery(
    "SELECT c FROM Customer c " +
    "WHERE c.email = :email AND c.tenantId = :tenantId",
    Customer.class
);

query.setParameter("email", emailFromRequest);
query.setParameter("tenantId", authorizedTenantId);

List<Customer> customers = query.getResultList();
```

`authorizedTenantId` must come from a **trusted authorization context**, not an arbitrary `tenantId` supplied by the client and used directly. Binding a parameter **does not equate to authorization**.

### 5.2. Positional parameter

```java
TypedQuery<Customer> query = em.createQuery(
    "SELECT c FROM Customer c WHERE c.email = ?1",
    Customer.class
);
query.setParameter(1, emailFromRequest);
```

JPQL uses positional parameters in the form `?1`, `?2`..., unlike the bare `?` placeholder of many JDBC libraries. Follow the syntax supported by the provider/version rather than writing SQL/JDBC style into JPQL queries.

### 5.3. Avoid placing quotes around placeholders

Wrong:

```java
// Does not bind as expected because :email is inside a string literal.
String jpql = "SELECT c FROM Customer c WHERE c.email = ':email'";
```

Right:

```java
String jpql = "SELECT c FROM Customer c WHERE c.email = :email";
TypedQuery<Customer> query = em.createQuery(jpql, Customer.class);
query.setParameter("email", emailFromRequest);
```

Do not manually replace `:email` via string replacement and wrap it in quotes. That is just another form of string concatenation and easily reintroduces the vulnerability.

## 6. JPQL injection in update and delete queries

Injection is not limited to `SELECT` queries. Applications can use JPQL bulk updates/deletes:

```java
// Dangerous: external data becomes text in the update condition.
String jpql =
    "UPDATE Customer c SET c.status = 'inactive' " +
    "WHERE c.email = '" + emailFromRequest + "'";
em.createQuery(jpql).executeUpdate();
```

Safer approach:

```java
int affected = em.createQuery(
    "UPDATE Customer c SET c.status = :status " +
    "WHERE c.email = :email AND c.tenantId = :tenantId"
)
.setParameter("status", "inactive")
.setParameter("email", emailFromRequest)
.setParameter("tenantId", authorizedTenantId)
.executeUpdate();
```

Key considerations:

1. **Fixed UPDATE/DELETE structure**, bound values.
2. **Permission checks** for the caller regarding the tenant and the state-changing action.
3. If modified row count must be bounded, business design must verify the authorized target object and operation scope.
4. Bulk JPQL updates/deletes behave differently from single-entity operations (e.g., managed entities in the persistence context may not synchronize immediately, depending on provider); evaluate consistency and business logic.
5. An injection-safe query that updates the wrong scope is still an authorization or business logic flaw.

The review question is not just "can input be concatenated into `WHERE`?" but also "**how many objects can the query modify or delete** if the condition is controlled?"

## 7. Dynamic structure: parameters cannot replace entity or property names

`setParameter` protects **values**. It is not a macro to insert entity names, properties, aliases, expressions, keywords, or sort orders into JPQL.

For example, the following idea **does not select the sort property as intended**:

```jpql
SELECT c FROM Customer c ORDER BY :sortField
```

The `:sortField` position is a value placeholder, not an identifier that changes the `ORDER BY` structure into `c.displayName` or `c.createdAt`.

If an API accepts:

```http
GET /customers?sort=name&direction=desc
```

the server must determine the corresponding property name via an **allowlist**:

| External key | Code-determined JPQL property |
|---|---|
| `name` | `c.displayName` |
| `created` | `c.createdAt` |
| `email` (if allowed by feature) | `c.email` |

Sort direction is also an enum:

| External value | Fixed JPQL keyword |
|---|---|
| `asc` | `ASC` |
| `desc` | `DESC` |

Never pass `req.query.sort`, `sortKey`, or `direction` directly into JPQL after merely running an "alphanumeric" regex; a syntactically valid property name may still be **unauthorized for use** in this feature.

## 8. Approach 1: allowlist mapping when JPQL strings must be built

For simple features, you can map public keys to **constant** server-defined JPQL fragments.

```java
private static final Map<String, String> SORT_FIELDS = Map.of(
    "name", "c.displayName",
    "created", "c.createdAt"
);

private static final Map<String, String> DIRECTIONS = Map.of(
    "asc", "ASC",
    "desc", "DESC"
);

public List<Customer> listCustomers(
        EntityManager em,
        long tenantId,
        String email,
        String sortKey,
        String direction) {

    String field = SORT_FIELDS.get(sortKey);
    String dir = DIRECTIONS.get(direction);

    if (field == null || dir == null) {
        throw new IllegalArgumentException("Unsupported sort option");
    }

    String jpql =
        "SELECT c FROM Customer c " +
        "WHERE c.tenantId = :tenantId AND c.email = :email " +
        "ORDER BY " + field + " " + dir + ", c.id ASC";

    return em.createQuery(jpql, Customer.class)
             .setParameter("tenantId", tenantId)
             .setParameter("email", email)
             .setMaxResults(100)
             .getResultList();
}
```

Explanation:

- `sortKey` and `direction` are only **looked up in maps**; the actual JPQL strings come from source code.
- `email` and `tenantId` remain bound via `setParameter`.
- `c.id ASC` acts as a tie-breaker for deterministic ordering when multiple rows share the same sort field value.
- `setMaxResults(100)` caps the result size but does not replace pagination and query resource limits.
- `Map.of` requires a Java version supporting it; older Java projects can use an equivalent immutable map.

A map containing `c.displayName` and `c.createdAt` may need updates when entity mappings change. Map only properties permitted for **that specific endpoint**, never exposing all entity properties for client selection.

**If there are only a few fixed options**, you can write separate JPQL queries or use the Criteria API instead of string assembly; concatenating JPQL fragments is not mandatory.

## 9. Approach 2: Criteria API to build a structured query tree

The **JPA Criteria API** builds queries using `CriteriaBuilder`, `CriteriaQuery`, `Root`, `Path`, `Predicate`, and `Order` objects. Its advantage is that code expresses query structure as objects instead of manually building JPQL text.

Example searching customers by tenant and email, sorting by two allowed fields:

```java
public List<Customer> search(
        EntityManager em,
        long authorizedTenantId,
        String email,
        String sortKey,
        String direction) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Customer> cq = cb.createQuery(Customer.class);
    Root<Customer> customer = cq.from(Customer.class);

    Path<?> sortPath;
    if ("name".equals(sortKey)) {
        sortPath = customer.get("displayName");
    } else if ("created".equals(sortKey)) {
        sortPath = customer.get("createdAt");
    } else {
        throw new IllegalArgumentException("Unsupported sort");
    }

    if (!"asc".equals(direction) && !"desc".equals(direction)) {
        throw new IllegalArgumentException("Unsupported direction");
    }

    ParameterExpression<String> emailParam =
        cb.parameter(String.class, "email");
    ParameterExpression<Long> tenantParam =
        cb.parameter(Long.class, "tenantId");

    cq.select(customer)
      .where(
          cb.equal(customer.get("email"), emailParam),
          cb.equal(customer.get("tenantId"), tenantParam)
      )
      .orderBy(
          "desc".equals(direction)
              ? cb.desc(sortPath)
              : cb.asc(sortPath),
          cb.asc(customer.get("id"))
      );

    return em.createQuery(cq)
             .setParameter("email", email)
             .setParameter("tenantId", authorizedTenantId)
             .setMaxResults(100)
             .getResultList();
}
```

**Security highlights:**

- `customer.get("displayName")` and `customer.get("createdAt")` are selected from **trusted code branches**, never calling `customer.get(sortKey)` directly.
- `ParameterExpression` and `setParameter` keep external values in parameter positions.
- `direction` is checked against an enum/allowed values before creating `asc/desc`.
- The tenant is constrained in the query using a value derived from the caller's permissions.

Required imports belong to `jakarta.persistence.*` and `jakarta.persistence.criteria.*` (or `javax.persistence.*` on older JPA); the example assumes the `Customer` entity is mapped accordingly.

The Criteria API **does not automatically grant authorization** and does not prevent all logic flaws. For instance, if code takes an arbitrary field name from a request and calls `customer.get(userField)`, the application still allows the client to pick out-of-contract properties, even if traditional JPQL syntax injection is harder. Custom functions, subqueries, and dynamic predicates still require structure and cost controls.

### Static metamodel (if available in the project)

To reduce typos in string property names, you can use the JPA static metamodel:

```java
Path<String> namePath = customer.get(Customer_.displayName);
```

`Customer_` is generated by an annotation processor/metamodel generator per project configuration. This aids **type safety and refactoring**, and does not replace allowlists, parameter binding, or authorization.

## 10. JPQL injection with LIKE, IN, and advanced conditions

### 10.1. LIKE: values are bound, but wildcards retain special meaning

```java
TypedQuery<Customer> q = em.createQuery(
    "SELECT c FROM Customer c " +
    "WHERE c.displayName LIKE :pattern",
    Customer.class
);
q.setParameter("pattern", searchTerm + "%");
```

This uses **parameter binding**, so `searchTerm` does not become JPQL syntax. However, `%` and `_` remain wildcards in the `LIKE` language. If the feature only intends to search for a **literal** prefix, the application must escape wildcards according to supported rules.

Example using `!` as the escape character:

```java
static String escapeLike(String value) {
    return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}

String jpql =
    "SELECT c FROM Customer c " +
    "WHERE c.displayName LIKE :pattern ESCAPE '!'";

List<Customer> rows = em.createQuery(jpql, Customer.class)
    .setParameter("pattern", escapeLike(searchTerm) + "%")
    .getResultList();
```

This example illustrates `LIKE ... ESCAPE` syntax in JPQL; test against the actual provider/dialect. **Escaping wildcards** preserves search semantics, whereas **parameter binding** is what separates input from JPQL syntax.

### 10.2. IN with a bound list

Do not concatenate a string list of IDs from a request into query text. With a provider supporting collection-valued parameters for `IN`:

```java
if (ids == null || ids.isEmpty() || ids.size() > 100) {
    throw new IllegalArgumentException("Invalid ID list size");
}

for (Long id : ids) {
    if (id == null || id <= 0) {
        throw new IllegalArgumentException("Invalid ID");
    }
}

List<Customer> rows = em.createQuery(
    "SELECT c FROM Customer c " +
    "WHERE c.tenantId = :tenantId AND c.id IN :ids",
    Customer.class
)
.setParameter("tenantId", authorizedTenantId)
.setParameter("ids", ids)
.getResultList();
```

Collection binding and `IN :ids` syntax can vary across providers/versions; some stacks use `IN (:ids)`. **Verify with integration tests in the target environment**. Empty lists in particular need explicit handling (e.g., returning an empty list) rather than letting the provider generate an invalid query.

### 10.3. Dynamic operators, functions, and expressions

If an API receives JSON such as:

```json
{
  "field": "created",
  "operator": "gte",
  "value": "2026-01-01"
}
```

then `field` and `operator` are not values for arbitrary text concatenation. Use a **constrained DSL** with:

- Field names from an allowed enum, mapped to entity properties.
- Operators from a permitted set matching the field's type (e.g., timestamps for `gte/lte`).
- `value` parsed into `LocalDate`/`Instant` per contract, then **bound**.
- Limits on condition count, `AND/OR` nesting depth, join count, and query cost.

Never construct a query fragment directly from `field + operator + value`. If using the Criteria API, build predicates from **application-defined branches**.

## 11. JPQL/HQL and version-specific extensions

**HQL** is often used nearly interchangeably with JPQL when working in Hibernate, but it is a language that can include **custom features** depending on the version. Certain expressions, DB function calls, bulk mutations, CTEs, or query features extend beyond standard JPQL across versions.

Security implications:

1. **Do not infer query-string safety from the ORM name.** A client-shaped HQL string is still parsed by Hibernate.
2. **Different providers may accept different grammars.** A payload or query is merely an example until tested on the exact version.
3. **Injection is not needed to leak data if the client can select sensitive properties.** Overly permissive filter/projection APIs remain a data-authorization issue.
4. **Powerful custom functions** must be treated as sinks. Never let users supply function names or expression fragments inserted into HQL.
5. **Native SQL** through `createNativeQuery` is a separate SQL sink. Still bind values and allowlist structure as with JDBC, without mistakenly applying JPQL entity-naming rules to native SQL.

Example of a common design flaw:

```java
String hql =
    "FROM Customer c WHERE c.status = :status ORDER BY " +
    sortExpressionFromRequest;

session.createQuery(hql, Customer.class)
       .setParameter("status", status)
       .list();
```

`status` is bound, yet `sortExpressionFromRequest` remains **user-supplied syntax text**. Fix it via an allowlist mapping or Criteria API as shown earlier.

## 12. Spring Data JPA: @Query, repository methods, and Sort

Spring Data JPA supports multiple ways to construct queries. These convenience APIs **reduce boilerplate** but still require understanding where data can turn into structure.

### 12.1. Fixed @Query with named parameters

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    @Query(
      "SELECT c FROM Customer c " +
      "WHERE c.email = :email AND c.tenantId = :tenantId"
    )
    List<Customer> findByEmailWithinTenant(
        @Param("email") String email,
        @Param("tenantId") Long tenantId
    );
}
```

Here `@Query` holds a fixed JPQL string; `@Param` binds values to placeholders. The caller must still supply an authorized `tenantId`.

### 12.2. Derived queries

```java
List<Customer> findByEmailAndTenantId(String email, Long tenantId);
```

For this method-name-derived query, the structure is defined by **source code** and the framework binds values; it is generally a safe pattern against JPQL injection at these value positions. Still, the endpoint needs validation/authorization, and additional APIs accepting `Sort`, `Specification`, or projections must adhere to strict contracts.

### 12.3. Client-supplied Sort

```text
HTTP ?sort=createdAt,desc
       |
       v
Controller parses sortKey, direction
       |
       v
Server allowlists "created" → Customer.createdAt
       |
       v
Repository call with Sort built from permitted key
```

Do not assume a user is authorized to sort by **any entity property** simply because Spring Data validates property existence. An existing property might be an internal field, sensitive data, or an expensive join.

If the application uses APIs like `JpaSort.unsafe(...)`, raw queries, or builds sort expressions from request strings, thoroughly review the risk of untrusted query structure. Behavior depends on Spring Data/JPA versions and call paths, so test on the real stack.

### 12.4. @Query and expressions/splicing

Never concatenate strings, templates, SpEL, or client-controlled fragments into **JPQL text** and assume annotations/ORM protect it. Pass data only via named parameters or standard API mechanisms, while variable structural elements must come from server-controlled mappings.

## 13. Authorization: an injection-safe query is not automatically data-safe

A query can use proper parameter binding and still return another tenant's data:

```java
// Bound, but lacks a check that the caller can view customerId.
Customer c = em.createQuery(
    "SELECT c FROM Customer c WHERE c.id = :id",
    Customer.class
).setParameter("id", customerId)
 .getSingleResult();
```

If an API allows lookup by ID without verifying permission, that is an **object-level access control flaw (IDOR/BOLA)**, not JPQL injection.

Tenant-scoped example:

```java
List<Customer> rows = em.createQuery(
    "SELECT c FROM Customer c " +
    "WHERE c.id = :id AND c.tenantId = :tenantId",
    Customer.class
)
.setParameter("id", requestedCustomerId)
.setParameter("tenantId", authorizedTenantId)
.getResultList();
```

Such a query must still account for specific policies (role permissions, sharing state, field-level visibility). **Entity mapping does not equate to data authorization**.

Multi-tenant filters or DB row-level security are useful defense-in-depth layers, but their actual scope and configuration must be verified. Never trust all sources blindly just because a query sits inside an internal repository.

## 14. Second-order JPQL injection and background job queries

There are cases where input is stored via a safe query:

```java
em.createQuery(
    "UPDATE ReportConfig r SET r.sortExpression = :sort " +
    "WHERE r.id = :id"
)
.setParameter("sort", inputFromRequest)
.setParameter("id", reportId)
.executeUpdate();
```

Later, a scheduled job reads `sortExpression` from the database and concatenates it into JPQL:

```java
// Second-order risk: stored data is concatenated as syntax.
String jpql = "SELECT c FROM Customer c ORDER BY " +
              reportConfig.getSortExpression();
```

Because the **read-and-use** step allows the value to become query syntax, the untrusted source caused injection at a later stage. Prior storage via bound parameters did not "sanitize" the string.

Remediation:

- Store a **business sort key** like `"created"`, not a user-entered query fragment like `"c.createdAt DESC"`.
- When the job runs, map the key from the record to server-defined columns and directions at the point of use.
- If legacy configurations hold old fragments, migrate/audit historical data; do not execute legacy strings by default.
- Enforce sink protection across all entry points, including admin tools, queues, imports, and background tasks.

## 15. Common misconceptions

### "Using Hibernate eliminates SQL injection"

Hibernate/ORM provides strong binding mechanisms and abstractions, yet `createQuery(String)`, dynamic HQL, native SQL, and raw APIs can still execute a string influenced by external sources. The ORM cannot guess which part of a string was meant to be a value.

### "Just escape quotes in the input"

Escaping depends on language and syntax position, breaks easily when changing DB/provider/encoding, and can corrupt valid data such as the name `O'Reilly`. Use `setParameter` for values and allowlists for structure.

### "@Valid or a regex blocking special characters is enough"

Validation ensures input matches business rules; it does not separate data from JPQL grammar. Valid characters should not be blocked merely to work around an improperly written query.

### "ORDER BY :field will bind the property name"

Placeholders represent **values**, not identifiers. Use a mapping or the Criteria API.

### "Criteria API automatically protects all structures"

Criteria avoids many text-concatenation sites, but a service can still accept client fields to pick arbitrary properties, operators, joins, or functions. Allowlists and authorization remain necessary.

### "If the controller binds/validates, downstream layers are safe"

The controller is rarely the final sink. Other helpers or jobs reading stored data can still build JPQL via text concatenation. Trace dataflow to **where the query is parsed and executed**.

### "Disabling Hibernate error messages fixes injection"

Hiding errors only reduces information leakage; the dangerous dynamic query still exists. Query construction, DB privileges, and testing must be fixed.

### "If a property exists, it's fine to search/sort/export by it"

A property may hold sensitive data, require separate permissions, or cause expensive queries. Allowlists must be scoped per **endpoint/use case/role**, not across all entity metadata.

### "A safely prepared query doesn't need tenant checks"

Parameter binding and authorization solve two different problems. A properly bound query can still return records outside the caller's scope.

## 16. Testing for JPQL injection

Testing should combine **unit tests for mappings**, **integration tests with the provider**, and **authorization tests**. Because parsers/grammars vary across JPQL/HQL providers, tests must run against Hibernate/JPA versions matching production.

### 16.1. Baseline test matrix

| Test case | Expectation |
|---|---|
| Normal email such as `alice@example.test` | Finds only the customer within the permitted tenant |
| Valid email containing an apostrophe such as `o'reilly@example.test` | Does not break the parser; value is bound |
| String resembling a JPQL condition | Does not alter query structure; compares the literal string only |
| `sort=name` and `sort=created` | Maps to the exact fixed properties |
| `sort=c.passwordHash` or undeclared internal key | Rejected even though the entity has that property |
| `sort` containing spaces, commas, or JPQL syntax | Never concatenated raw into ORDER BY |
| `direction=asc/desc` | Selects only constant `ASC/DESC` |
| Direction outside enum | Rejected |
| Valid `IN` list values | Bound as a value set, not a JPQL fragment |
| Empty or oversized `IN` list | Handled per policy; does not generate invalid or costly queries |
| `LIKE` with `%`, `_` | Behaves according to literal or wildcard search requirements |
| UPDATE/DELETE query with sensitive condition | Does not update/delete outside authorized objects |
| Same query across two tenants | No cross-tenant data exposure |
| Legacy config containing suspicious fragment | Never used directly as JPQL when job executes |
| Query syntax error | API does not return stack traces or sensitive details |
| Valid but expensive property | Enforces page limits, join limits, timeouts, and proper indexes |

### 16.2. Testing query invariance

An integration test should seed multiple entities with different emails and test the **safe** repository:

```java
@Test
void emailParameterIsDataNotQuerySyntax() {
    // Fixture setup: two Customers with different emails in the same tenant.
    List<Customer> result = repository.findByEmail(
        entityManager,
        "' OR '1'='1"
    );

    assertTrue(result.isEmpty());
    // If this exact email exists in the fixture, only that record is returned.
}
```

The snippet above is illustrative and should be adapted to the project's repository signatures and fixture setup. The goal is to verify **results** and confirm input does not expand the record set, not to attempt destructive DB actions.

### 16.3. Testing column allowlists

```java
@Test
void invalidSortKeyMustNotBecomeQueryText() {
    assertThrows(
        IllegalArgumentException.class,
        () -> listCustomers(
            entityManager,
            42L,
            "alice@example.test",
            "c.passwordHash",
            "desc"
        )
    );
}
```

Here the test assumes `listCustomers` is the method from Section 8. Additional assertions to test:

- Only valid keys map to the intended properties.
- The query **never contains raw keys** sent by the client.
- The query uses bind parameters for email/tenant.
- Sorting and pagination return correct, deterministic results via the tie-breaker.

### 16.4. Evaluating the real sink

Tests that only mock `EntityManager` can verify query strings, but do not prove the parser and provider handle them properly. Include integration tests against a matching DBMS/provider that actually invoke `getResultList` or `executeUpdate` on sample data to verify **row counts, returned values, and side effects**.

Never run destructive injection tests on production systems; use authorized environments and least-privilege DB accounts.

## 17. Remediation roadmap for legacy code concatenating JPQL

Long-lived codebases often contain helpers that build JPQL by appending `WHERE`, `AND`, `ORDER BY`, projections, and joins as strings. A refactoring plan should preserve functionality while eliminating the ability for input to become syntax text.

1. **Inventory query sinks:** `createQuery`, `createMutationQuery`, Hibernate `Session.createQuery`, `createNativeQuery`, custom repositories, `@Query` with dynamic conditions, fragment-concatenating helpers.
2. **Tag sources:** HTTP query/path/body, file imports, queues, DB configurations, data generated by tools or LLMs.
3. **Classify dynamic parts:** comparison values, property names, entity names, operators, sort directions, projections, joins, report types.
4. **Move values to bindings:** `setParameter`, typed queries, or `ParameterExpression` in the Criteria API.
5. **Move structure to allowlists:** switch/map from business keys to code-defined properties, keywords, or Criteria expressions.
6. **Enforce authorization and cost:** verify tenant, role, readable fields, condition limits, joins, row limits, and timeouts.
7. **Migrate historical configurations:** convert stored user query fragments into bounded keys/DSL; handle unconvertible legacy records individually without keeping an unsafe fallback.
8. **Before/after testing:** compare valid business results, test special characters, unknown keys, role/tenant switches, and background tasks.
9. **Remove legacy paths:** ensure no caller still uses raw JPQL strings, including "temporary" admin/import paths.
10. **Post-deployment monitoring:** track validation errors, query exceptions, DB cost, and invalid query counts.

If business requirements genuinely demand complex filters, consider a **DSL with bounded grammar/fields/operators/depth** translated into the Criteria API. Never expose arbitrary JPQL/HQL authoring to a public API.

## 18. Defense-in-depth measures

### 18.1. Least privilege

Applications needing only read access should use a read-only DB principal; accounts performing bulk updates/deletes should be restricted by table/schema. An ORM does not automatically restrict DB permissions exploited through the application. The principle of least privilege limits impact if a bug occurs.

### 18.2. Server-side validation

Validate types, lengths, enums, ranges, and collection sizes. This protects business contracts and resources, though it **does not replace parameter binding**.

### 18.3. Preventing leaks via exceptions and logs

Hibernate can throw exceptions containing HQL/JPQL, mappings, and generated SQL. Public APIs should never return stack traces or secrets; logs should be structured, length-bounded, and avoid recording sensitive data. If query data is shown in an internal web interface, **output encoding** is still required to prevent XSS in the log viewer.

### 18.4. Bounding query complexity

Even without injection, an API permitting many sorts/joins/filters can generate expensive queries. Bound condition count, DSL depth, page size, timeouts, join count, searchable column types, and export actions. Monitor indexes, query plans, and proper pagination.

### 18.5. Automated testing and review

SAST can find string concatenation leading to `createQuery`, though it may miss multi-layer helpers or report false positives on constant fragments. DAST and integration tests must verify actual behavior. A WAF can help reduce some attack patterns, **but does not replace fixing query construction**.

## 19. Relationship to other injection categories

JPQL injection is an instance of the broader principle in `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`: external data must never alter the language or privileges of an interpreter.

| Category | Primary sink | Corresponding defense |
|---|---|---|
| JPQL/HQL injection | ORM's JPQL/HQL parser | `setParameter`, Criteria API, property/keyword allowlist |
| SQL injection | DBMS SQL parser | Prepared statements, bind values, identifier allowlist |
| NoSQL injection | NoSQL filters/operators/pipelines | Server builds filters from a constrained schema/DSL |
| OS command injection | Shell or CLI interpreter | Avoid shell strings; structured argv, option restrictions |
| LDAP injection | LDAP filter/DN grammar | Proper filter/DN escaping or filter-builder API |
| XPath injection | XPath parser | Variable binding and fixed expressions |
| Template injection | Template engine | Trusted templates, bound data variables, restricted template capabilities |
| XSS | Browser parsing HTML/JS/DOM | Context-aware output encoding, text APIs, sanitizer if HTML is permitted |
| Prompt injection | Tool-enabled LLM/agent | Untrusted content isolation, tool/action limits, server-side authorization |

Never use HTML escaping for JPQL data or rely on character denylist regexes as a universal fix. Valid entity/property names must still be chosen via allowlist, while values are **bound** at the point of use.

If an application takes a JPQL query generated by an AI model and executes it as code, the risk is even higher: generated output comes from **a system untrusted to hold unrestricted query authority**. Instead, have the agent return a **permitted filter/schema structure**, then let the server build the Criteria API query and enforce authorization.

## 20. Case study: multi-tenant customer reporting filter

### Context

A customer reporting API receives:

```json
{
  "email": "alice@example.test",
  "sort": "created",
  "direction": "desc",
  "limit": 50
}
```

Goal: display only customers belonging to the tenant the caller is authorized to access, filter by email, and sort by creation date.

### Vulnerable design

```java
String hql =
    "FROM Customer c WHERE c.tenantId = " + requestTenant +
    " AND c.email = '" + emailFromJson + "'" +
    " ORDER BY " + sortFromJson + " " + dirFromJson;

List<Customer> customers =
    session.createQuery(hql, Customer.class).list();
```

Independent risks:

- `requestTenant` is used directly without authorization verification.
- `emailFromJson` is concatenated into HQL text.
- `sortFromJson` and `dirFromJson` control dynamic structural elements.
- No limit on results, potentially causing expensive queries.
- Returning the full entity in the response may expose unnecessary fields.

### Improved design

1. Authenticate the caller and derive `authorizedTenantId` from verified permissions.
2. Validate email/limit per contract; do not block quotes in emails just to dodge query errors.
3. Move `sort` and `direction` to fixed allowlists.
4. Use the Criteria API or JPQL with `:tenantId`, `:email`, and `setParameter`.
5. Apply page limits, a tie-breaker, and project only permitted output fields.
6. Never return detailed DB exceptions to the client; use structured logging without secrets.
7. Write tests with two tenants, emails containing quotes, and non-allowlisted sort keys.
8. Review export jobs or scheduled reports to ensure stored raw HQL is not reused.

**Core principle of the fix:** do not "sanitize an HQL string"; shift the contract from **"the user writes part of the query"** to **"the user supplies values and finite choices; the server defines the query"**.

## 21. PR review checklist for JPQL injection

- [ ] All call sites of `EntityManager.createQuery`, Hibernate `createQuery`, `createNativeQuery`, and query helpers have been reviewed.
- [ ] Data from requests, queues, files, DB, or LLMs is never concatenated directly into JPQL/HQL strings.
- [ ] All dynamic values in `WHERE`, `UPDATE`, or other clauses are passed through `setParameter` or an equivalent binding API.
- [ ] Placeholders are written properly (`:email`, `?1`), not placed inside string literals or replaced via text concatenation.
- [ ] Dynamic property/entity names, `ORDER BY`, operators, directions, and projections are chosen from per-endpoint allowlists.
- [ ] Criteria API does not accept raw properties/functions/operators from the client without structural control.
- [ ] Queries include tenant/ownership/scope conditions derived from the authenticated user.
- [ ] Named queries, `@Query`, derived queries, native queries, and stored procedures are reviewed for actual execution behavior.
- [ ] `IN` lists, `LIKE`, filter conditions, and sorts have type/semantic/length validation.
- [ ] Internal properties, sensitive relationships, or unauthorized data are prevented from leaking in projections/responses.
- [ ] Row limits, condition limits, join limits, timeouts, and proper pagination are enforced.
- [ ] Tests cover valid values, quotes, JPQL-syntax-like strings, unknown sort keys, and out-of-scope updates/deletes.
- [ ] Tests run against the real JPA provider/DBMS/version; second-order queries from stored configurations are checked.
- [ ] ORM usage, regexes, WAFs, hidden errors, or binding a single field are not treated as proof of whole-query safety.

## 22. Key takeaways

**JPQL injection** occurs when untrusted data is concatenated into **JPQL/HQL structure** and evaluated by the ORM parser as query language. While an ORM abstracts the database and offers parameter binding, it **cannot protect a query assembled by code from client-controlled string fragments**.

To defend against it, **keep query structure server-determined**, bind values via `setParameter`/typed queries, use the Criteria API or allowlists for dynamic properties and operators, and enforce tenant/object authorization independently. Testing must inspect **behavior at the actual sink**, including generated queries, results, update/delete side effects, and stored-data flows. This consistently applies the core injection-prevention principle: **data is data; syntax and execution authority must be controlled by the trusted application**.
