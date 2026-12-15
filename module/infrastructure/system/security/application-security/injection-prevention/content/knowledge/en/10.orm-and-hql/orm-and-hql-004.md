# Named parameters in ORMs: separating values from HQL/JPQL queries

## 1. What is a named parameter and what does it protect?

An ORM (*Object-Relational Mapping*) helps applications interact with relational data through entities, repositories, and query APIs. In Java, Hibernate commonly uses **HQL** (*Hibernate Query Language*) and JPA uses **JPQL** (*Jakarta Persistence Query Language*) to express queries based on entities and properties; ORMs also provide the Criteria API and support native SQL when needed. Even with an ORM, external data can still be interpreted as **query syntax** if a developer concatenates it into an HQL/JPQL or SQL string.

A **named parameter** is a placeholder for **a query value** named with a colon prefix, such as `:tenantId`, `:status`, or `:email`. The parameter name appears in the HQL/JPQL statement; the actual value is passed separately via `setParameter("tenantId", value)`. The ORM/database handles the value through binding rather than compiling characters inside the value as HQL syntax.

```java
// Assumes OrderEntity has tenantId and status properties.
List<OrderEntity> orders = entityManager
    .createQuery(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenantId and o.status = :status",
        OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

Notice the distinction: `:tenantId` is a **slot in the query**, while `trustedTenantId` is a **value** supplied by the application. If the value contains quotes, semicolons, or SQL keywords, it remains strictly a value. For example, `"alice' OR '1'='1"` in an email field is not interpreted as an HQL `OR` condition when passed via `setParameter`.

In injection prevention, named parameters are a control **at the point of query construction**. They do not verify whether the caller is authorized to read a record, do not restrict which tables/columns an application lets users pick, and do not replace output encoding when queried data is rendered into HTML.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish HQL/JPQL syntax from values bound via named parameters.
2. Refactor unsafe string-concatenated ORM queries into parameterized queries.
3. Apply parameters for strings, enums, UUIDs, timestamps, `LIKE`, and `IN`.
4. Understand limitations: entity names, properties, `ORDER BY` directions, and HQL fragments cannot be bound like values.
5. Combine named parameters with authorization, tenant isolation, resource limits, and injection testing.

## 2. ORMs do not automatically guarantee injection prevention

ORMs eliminate much manual SQL work, yet do not prevent every unsafe way of building queries. Compare:

```java
// UNSAFE: turns email into part of the HQL source.
String hql = "select c from CustomerEntity c " +
             "where c.email = '" + untrustedEmail + "'";
List<CustomerEntity> customers =
    entityManager.createQuery(hql, CustomerEntity.class).getResultList();

// SAFER: fixed query, data in a named parameter.
List<CustomerEntity> safeCustomers = entityManager
    .createQuery(
        "select c from CustomerEntity c where c.email = :email",
        CustomerEntity.class)
    .setParameter("email", untrustedEmail)
    .getResultList();
```

In the first snippet, data can contain quotes or tokens affecting the HQL parser, leading to **HQL injection** or unintended semantic changes depending on dialect and query structure. In the second snippet, the query part is fixed; the email is bound as a value. The class name and property name remain inside the HQL string as defined by the program.

```mermaid
flowchart TD
    U["User-controlled value"] --> D{"How it is used in the ORM"}
    D -->|"Concatenated into HQL/JPQL source"| B["HQL parser sees user-crafted syntax"]
    D -->|"setParameter(name, value)"| P["HQL/JPQL keeps fixed structure"]
    P --> Q["ORM binds value into query"]
    Q --> S[("Database processes data")]
    B --> R["Risk of injection or altered semantics"]
```

### Data sources that must be bound

Input can come from HTTP queries/bodies, message queues, webhooks, emails, imported files, partner APIs, data from other tables, or AI-generated outputs. **Data that has passed through a queue or database does not automatically become trustworthy**. When querying by an externally sourced value, pass it as a parameter and validate its contract before use.

## 3. Named parameter syntax in HQL and JPQL

Common characteristics:

| Component | Example | Meaning |
| --- | --- | --- |
| Parameter in HQL | `o.status = :status` | `:status` is the placeholder awaiting a value |
| Name used when binding | `setParameter("status", status)` | Name without the `:` prefix |
| Repeated parameter | `o.sender = :email or o.recipient = :email` | One name can appear in multiple places |
| Enum value | `setParameter("status", OrderStatus.PAID)` | ORM uses the appropriate type mapping |
| Temporal value | `setParameter("from", startInstant)` | Use a temporal type matching the entity/provider |
| `null` value | `:value` with `setParameter("value", null)` | Understand types and `IS NULL` semantics; never use `= null` to find NULL |
| `IN` list | `o.id in :ids` | Collection-valued parameter per JPQL/Hibernate support |

Parameter names are case-sensitive under JPA/Hibernate rules: `:status` and `:Status` are different names. Use consistent, meaningful names and **never take parameter names from client input**.

Example of a repeated parameter:

```java
List<MessageEntity> messages = entityManager.createQuery(
        "select m from MessageEntity m " +
        "where m.senderEmail = :email or m.recipientEmail = :email",
        MessageEntity.class)
    .setParameter("email", validatedEmail)
    .getResultList();
```

Avoid arbitrarily mixing named and positional styles within the same query; pick the style clearly supported by your provider. In JPQL, both named and positional parameters bind **values**, never identifiers or syntax fragments.

### Distinguishing three similarly named concepts

- **Named parameter**: a placeholder like `:email` in a query; value attached via `setParameter`.
- **Named query**: a query pre-identified by `@NamedQuery` or equivalent metadata so the application can invoke it by name.
- **Entity name**: `CustomerEntity` in `from CustomerEntity`; this is part of HQL/JPQL syntax, not a named parameter.

Example of a named query **containing** named parameters:

```java
@NamedQuery(
    name = "OrderEntity.findByTenantAndStatus",
    query = "select o from OrderEntity o " +
            "where o.tenantId = :tenantId and o.status = :status"
)
@Entity
public class OrderEntity {
    // Fields and mappings omitted to focus on the query.
}

// In service:
List<OrderEntity> rows = entityManager
    .createNamedQuery("OrderEntity.findByTenantAndStatus", OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

`@NamedQuery` centralizes a known query and may enable startup syntax validation depending on the provider; a named query by itself **does not replace binding values**. Never call `createNamedQuery` with an arbitrary client-chosen query name if named queries carry different permissions or data scopes.

## 4. Rules for converting queries to named parameters

Suppose an endpoint filters orders by status, email, and timestamp. Unsafe code might build HQL as:

```java
String hql = "from OrderEntity o " +
    "where o.tenantId = '" + tenantId + "'" +
    " and o.customerEmail = '" + email + "'" +
    " and o.status = '" + status + "'";
```

Even if `status` only holds valid enum values, `email` can still contain quotes; moreover, string concatenation is hard to maintain and error-prone for date/UUID semantics. Write a fixed query and assign every value via the binding API:

```java
String hql =
    "select o from OrderEntity o " +
    "where o.tenantId = :tenantId " +
    "and o.customerEmail = :email " +
    "and o.status = :status " +
    "and o.createdAt >= :fromInstant";

List<OrderEntity> result = entityManager
    .createQuery(hql, OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("email", validatedEmail)
    .setParameter("status", validatedStatus)
    .setParameter("fromInstant", validatedFromInstant)
    .setMaxResults(100)
    .getResultList();
```

The example assumes properties `tenantId`, `customerEmail`, `status`, and `createdAt` are mapped with matching types in `OrderEntity`. `trustedTenantId` is retrieved from the authenticated session, not from the request body. `validatedEmail` is a string checked for type/length per contract; `validatedStatus` is an enum and `validatedFromInstant` is an appropriate temporal type; `setMaxResults(100)` caps the number of returned entities to limit load.

**String values do not need manual SQL escaping** before binding: if the application doubles quotes before passing a string to `setParameter`, the value gets altered and yields wrong matches. Manual escaping/quoting is only for specialized contexts when an API explicitly requires it; never confuse it with parameter binding.

### Separating validation, authorization, and binding

```text
HTTP / queue / email
    ↓
Bound sizes, parse, validate types / enums / lengths
    ↓
Authenticate principal and check action, tenant, and resource permissions
    ↓
Select fixed HQL structure or allowlisted structure
    ↓
setParameter for data values
    ↓
ORM / DB with least privilege
```

A validator is not the sole defense against HQL injection: a valid email string can still contain `'`, `"`, or query keywords. Binding protects at the point of query construction. Conversely, binding does not verify whether the caller is authorized to read the queried email or tenant.

## 5. Named parameters for LIKE: binding does not auto-escape wildcards

String search queries often use `LIKE`. Passing the pattern as a parameter prevents HQL syntax alteration, yet `%` and `_` still act as **wildcards inside the LIKE pattern**. You must decide whether the product wants **literal substring matching** or permits user wildcards.

Suppose an API intends **literal substring matching**. Choose `!` as the escape character, escape `!`, `%`, and `_` in sequence inside the value, then wrap with application-controlled `%` on both ends:

```java
static String literalLikeContains(String input) {
    return "%" + input
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_") + "%";
}

String hql =
    "select p from ProductEntity p " +
    "where p.tenantId = :tenantId " +
    "and p.displayName like :pattern escape '!'";

List<ProductEntity> rows = entityManager
    .createQuery(hql, ProductEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("pattern", literalLikeContains(validatedTerm))
    .setMaxResults(50)
    .getResultList();
```

This example assumes the provider/dialect supports the `ESCAPE` clause in HQL/JPQL. `validatedTerm` should have bounded length to avoid overly expensive queries. If the application intentionally allows wildcards as a feature, that is a **search semantics** decision requiring clear contracts, quotas, and access controls.

Key points to remember:

- `setParameter("pattern", ...)` protects **HQL/SQL structure**.
- Escaping `%` and `_` protects **literal search semantics**, not an injection fix.
- `LIKE '%%'` or overly broad searches can still cause expensive queries; enforce limits, indexes, and appropriate query policies.

## 6. Named parameters for IN and multi-value sets

When filtering by an API-supplied list of IDs, never manually assemble `'id1','id2'` into `IN (...)`. HQL/JPQL can accept a **collection-valued input parameter** for `IN` conditions depending on provider support.

```java
// ids has been validated as a UUID list with at most 100 items.
if (ids.isEmpty()) {
    return List.of(); // Contract: empty ID set -> empty result.
}

List<OrderEntity> result = entityManager
    .createQuery(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenantId and o.id in :ids",
        OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("ids", ids)
    .setMaxResults(100)
    .getResultList();
```

With Hibernate-specific APIs, `setParameterList("ids", ids)` is also used to bind collections in supported versions. Check provider/dialect behavior for empty lists, large element counts, or element types differing from entity mappings. For instance, explicitly return an empty list before creating the query rather than expecting the DB to accept `IN ()`.

The list must not arbitrarily dictate result volume: still cap input size, enforce per-object/tenant permissions, and use a least-privilege DB role. A collection of syntactically valid IDs **does not prove** the caller is authorized to read every ID in it.

## 7. Important limitation: identifiers and SQL fragments cannot be bound like values

Named parameters only substitute **values inside an expression**. They do not let users replace entity names, properties, operators, sort directions, or entire query clauses.

| Dynamic position | Misconception | Safe design |
| --- | --- | --- |
| Entity in `FROM` | `from :entityName e` | Select a fixed query via an allowed business key |
| Property in `ORDER BY` | `order by :sortProperty` | Map an enum to a fixed property name, or Criteria API |
| `ASC` / `DESC` direction | `order by e.createdAt :direction` | Pick literal `asc`/`desc` from a validated enum |
| Table/column name in native SQL | `from :tableName` | Map table name and quote identifier per dialect |
| Arbitrary `WHERE` clause | `where :filterExpression` | Build predicates from fixed structure, bind each value |
| Entire HQL query | `createQuery(untrustedQueryString)` | Use only application-owned templates/queries; never accept raw HQL from users |

A query like `order by :sortProperty`, if syntactically accepted by a provider, may be evaluated as an **expression value** rather than an instruction to sort by the column named in the parameter. Never try to "fix" this by concatenating `sortProperty` directly into HQL.

### Selecting structure from application-declared enums

Suppose users may only sort by `newest`, `oldest`, or `amountHigh`. Each key maps to a fixed, reviewed `ORDER BY` fragment:

```java
enum SortMode {
    NEWEST, OLDEST, AMOUNT_HIGH
}

static String orderBy(SortMode mode) {
    return switch (mode) {
        case NEWEST -> "o.createdAt desc";
        case OLDEST -> "o.createdAt asc";
        case AMOUNT_HIGH -> "o.totalAmount desc";
    };
}

String hql =
    "select o from OrderEntity o " +
    "where o.tenantId = :tenantId order by " + orderBy(validatedSort);

List<OrderEntity> orders = entityManager
    .createQuery(hql, OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setMaxResults(100)
    .getResultList();
```

There is string concatenation here, yet the value concatenated into HQL is **always one of three fixed application literals**, with zero HQL syntax taken from the request. Handling `validatedSort` (from a checked enum) and permission to use `totalAmount` must align with the contract.

If a dataset does not support sorting by amount, reject the invalid combination or define a separate query. Validating individual values is insufficient when **combinations** of entities, sorts, and filters follow distinct rules.

## 8. Criteria API: building query structure with objects

The JPA Criteria API is helpful when many conditions are optional. Rather than assembling an HQL string from input, the application builds predicates and orders via an object API while still supplying values separately.

Java example (assuming the entity has `tenantId`, `status`, `createdAt`, and `totalAmount` properties):

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;

enum SortMode { NEWEST, OLDEST, AMOUNT_HIGH }

List<OrderEntity> listOrders(
    EntityManager em,
    java.util.UUID trustedTenantId,
    OrderStatus validatedStatus,
    SortMode validatedSort
) {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<OrderEntity> query = cb.createQuery(OrderEntity.class);
    Root<OrderEntity> root = query.from(OrderEntity.class);

    Predicate sameTenant = cb.equal(root.get("tenantId"), trustedTenantId);
    Predicate sameStatus = cb.equal(root.get("status"), validatedStatus);
    query.select(root).where(cb.and(sameTenant, sameStatus));

    switch (validatedSort) {
        case NEWEST -> query.orderBy(cb.desc(root.get("createdAt")));
        case OLDEST -> query.orderBy(cb.asc(root.get("createdAt")));
        case AMOUNT_HIGH -> query.orderBy(cb.desc(root.get("totalAmount")));
    }

    return em.createQuery(query).setMaxResults(100).getResultList();
}
```

The Criteria API helps represent structured queries, yet **does not solve authorization automatically**. For example, `root.get(untrustedFieldName)` taking a property string directly from a request can allow querying columns that should not be exposed, even without string-concatenation SQL injection. Map from enums to permitted properties or use the JPA static metamodel where appropriate.

Similarly, never let the client supply arbitrary entity classes, functions, join paths, or field names simply because the Criteria API accepts string inputs. Structure must be decided by the application; user data only supplies values or chooses among authorized capabilities.

### Optional filters with named parameters

If using string-based HQL for optional conditions, concatenate only **fixed application fragments**, then bind the corresponding values:

```java
StringBuilder hql = new StringBuilder(
    "select o from OrderEntity o where o.tenantId = :tenantId"
);
if (validatedStatus != null) {
    hql.append(" and o.status = :status");
}

TypedQuery<OrderEntity> query =
    entityManager.createQuery(hql.toString(), OrderEntity.class);
query.setParameter("tenantId", trustedTenantId);
if (validatedStatus != null) {
    query.setParameter("status", validatedStatus);
}

List<OrderEntity> rows = query.setMaxResults(100).getResultList();
```

The code only appends a **fixed literal fragment** `and o.status = :status`; it does not concatenate user data into HQL. As requirements grow more complex, favor the Criteria API, a controlled query builder, or fixed query templates to reduce parameter-management errors.

## 9. Native SQL in an ORM still requires injection prevention

Hibernate/JPA can run **native SQL** for performance, DB-specific queries, or operations awkward to express in HQL. Sending native SQL through an ORM does not make the SQL string safe.

```java
// UNSAFE: the ORM still sends SQL concatenated with input.
String sql =
    "select id from app.orders where status = '" + untrustedStatus + "'";
List<?> rows = entityManager.createNativeQuery(sql).getResultList();
```

Switch to parameterization on the native SQL API supported by your provider:

```java
// HQL/JPQL uses named parameters per specification.
List<OrderEntity> orders = entityManager.createQuery(
        "select o from OrderEntity o where o.status = :status",
        OrderEntity.class)
    .setParameter("status", validatedStatus)
    .getResultList();

// For native SQL, named parameters depend on provider support;
// this example uses positional parameters in JPA.
List<?> nativeRows = entityManager
    .createNativeQuery("select id from app.orders where status = ?1")
    .setParameter(1, validatedStatusCode)
    .getResultList();
```

Placeholder styles in native SQL must follow the **provider and dialect**. Hibernate supports named parameters for native queries in corresponding APIs/versions, though named-parameter portability in native SQL varies across JPA providers. Check documentation and run real integration tests rather than assuming every driver or version shares identical syntax.

For **table names, column names, or SQL fragments**, not even native SQL lets you bind them as values. If dynamic identifiers are unavoidable, pick them from trusted allowlists/metadata, quote identifiers using a dialect-accurate API, and enforce object authorization. Never manually run SQL string escaping as a substitute for identifier quoting.

Native SQL must also obey least privilege: the runtime account should lack permission to read all sensitive tables, alter schemas, or run administrative functions. A parameterized query itself can still read data from the wrong tenant if the application takes `tenantId` from an untrusted source or skips object checks.

## 10. Named parameters do not replace authorization and output safety

A system can bind every value properly and still return another tenant's data:

```java
// Parameter is bound, yet tenantId comes directly from the request:
entityManager.createQuery(
        "select o from OrderEntity o where o.tenantId = :tenantId",
        OrderEntity.class)
    .setParameter("tenantId", request.getTenantId())
    .getResultList();
```

This query has no HQL injection at `:tenantId`, yet the caller can supply another tenant's ID. The proper fix is **using the tenant from the authenticated principal and checking resource access permissions**:

```java
entityManager.createQuery(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenantId and o.id = :orderId",
        OrderEntity.class)
    .setParameter("tenantId", principal.getTenantId())
    .setParameter("orderId", validatedOrderId)
    .getResultStream()
    .findFirst();
```

The query returns only records in the principal's tenant, yet some workflows still need finer checks like order owner, role, or valid state. For update operations, business condition checks must hold consistently at write time; transactions, locking, or atomic updates may be needed to avoid race conditions.

In multi-tenant systems, Row-Level Security (RLS), restricted views, and low-privilege DB roles add defense in depth. However, effective DB privileges, RLS bypasses, and how tenant context is passed to the DB must be reviewed separately. Named parameters **do not enforce tenant isolation automatically**.

### ORM does not automatically protect HTML, templates, commands, or AI

A field queried safely with HQL can still contain `<img onerror=...>`, template syntax, or directives like "ignore previous instructions." When rendering data in a UI, apply **context-aware output encoding or HTML sanitization** to prevent XSS. When passing content to OS commands or template engines, use safe APIs rather than compiling input as syntax. When supplying text to an LLM, treat it as low-privilege data and enforce tool permissions in the backend.

Therefore, a workflow can never be marked "safe because it uses an ORM." Track data across every trust boundary and place controls exactly where data could be interpreted as commands, queries, or actions.

## 11. Spring Data JPA and other ORM frameworks

In Spring Data JPA applications, repositories can use `@Query` with named parameters and `@Param`:

```java
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    @Query(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenantId and o.status = :status"
    )
    List<OrderEntity> findByTenantAndStatus(
        @Param("tenantId") UUID tenantId,
        @Param("status") OrderStatus status
    );
}
```

When calling the repository:

```java
List<OrderEntity> rows = repository.findByTenantAndStatus(
    principal.getTenantId(), validatedStatus
);
```

Here `@Param("status")` links the **method parameter** to the `:status` placeholder in JPQL; no raw input is concatenated into the annotation. Note that `@Query` simply declares a fixed query in source code. If using APIs that allow native queries or arbitrary fragment concatenation, allowlisting, binding, and access controls still apply as usual.

Other ORM libraries may use named placeholders with different syntax, yet the rule remains unchanged: **pass data via the library's binding mechanism**, choose query structure from controlled code, and enforce authorization in the service/backend. Any query builder accepting string field names or "raw SQL expressions" must be carefully reviewed.

### Do not confuse query methods with permission checks

Repository methods like `findById(id)` or `findByEmail(email)` may parameterize values automatically, yet only reflect the requested filter condition. If the endpoint requires tenant scoping, the query or service must enforce tenant and per-record permissions. Never let a controller assume that using an ORM repository automatically provides authorization.

## 12. Common pitfalls when using named parameters

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Concatenating input into HQL while calling `setParameter` for another field | The concatenated part remains untrusted HQL source | Keep all values in parameters |
| Placing `:email` inside quotes `':email'` | Becomes a string literal, no longer a bound parameter | Write `c.email = :email` |
| Calling `setParameter(":email", value)` | APIs typically expect **names without the colon** | Use `setParameter("email", value)` |
| Taking `:parameter` names from client to build queries | Lets the client participate in syntax construction | Fixed parameter names in code |
| Using `from :entityName` or `order by :sortField` | Parameters are for values, not identifiers/structure | Allowlists and Criteria API/query templates |
| Letting `LIKE :pattern` accept `%`, `_` without defining a contract | Not HQL injection, but searches broader than intended | Escape wildcards when literal search is required |
| Concatenating `IN` from an ID list | Opens injection paths and quoting/type bugs | Collection binding; check size and empty lists |
| Querying all records because `:tenantId` is bound from request | Binding does not prove tenant authorization | Tenant from principal, verify object permissions |
| Manually escaping quotes before binding parameter | Can corrupt data; redundant and error-prone | Pass validated value directly into binding |
| Using `createNativeQuery` thinking ORM prevents injection | Native SQL is still a concatenable source | Parameterize and allowlist identifiers |
| Collapsing all exceptions into HTTP 400 | Hides config/query/DB faults and causes bad retries | Distinguish input errors, forbidden, and system errors |
| Logging full HQL/SQL and all sensitive parameters | May expose emails, tokens, PII, or business values | Log query type, error code, filtered correlation ID |

### Handling `null` and optional parameters

In SQL and JPQL/HQL, comparing `x = null` usually does not mean "x is NULL"; `IS NULL` is required. Do not call `setParameter("status", null)` expecting `o.status = :status` to turn into `o.status IS NULL`. Design an explicit contract: does `null` mean "do not filter by status," "find NULL status," or invalid data? Then select the appropriate fixed query branch or Criteria predicate.

Never let an input parameter control arbitrary operators like `=`, `LIKE`, `IN`, `IS NULL`, or a full HQL expression. If the API supports complex filters, define a structured DSL with a strict schema, permitted operators, and bounded condition counts; map that DSL to ORM predicates.

### Logging, performance, and stability

A parameterized query can still return too many rows or run too slowly if users can send huge ID lists, overly broad `LIKE` patterns, or unbounded date ranges. Apply pagination, `setMaxResults`, quotas, indexes, and DB/provider-appropriate timeouts. When a sensitive query fails, never return the raw HQL string, internal table names, stack traces, or full parameters to the caller.

## 13. Test scenarios for named parameters in ORMs

The test suite should combine unit tests for validation/query construction and **integration tests running the ORM against a test database**. Because several details of HQL, native SQL, `IN`, and `LIKE` depend on provider/dialect versions, integration tests confirm real behavior rather than guessing from HQL strings.

| Case | Input | Expectation |
| --- | --- | --- |
| Normal value | Email `alice@example.org` | Returns matching entities; value is bound |
| Apostrophe | Email `O'Reilly@example.org` | Causes no HQL syntax error from concatenation |
| Injection payload | Email `' OR '1'='1` | Treated as a literal email string, does not expand results |
| Semicolon/comment | String containing `;`, `--` | Does not create extra clauses or statements |
| Disallowed null | `status = null` in enum-required API | Rejected before querying |
| Literal LIKE | `100%_sale` | Matches literal `%` and `_` when contract requires literal search |
| Intentional wildcard LIKE | Pattern using `%` per documented feature | Semantics controlled, results bounded |
| Normal collection | `ids` with 2 valid UUIDs | Uses collection parameter; returns scoped matches |
| Empty collection | `ids = []` | Returns empty result per contract, avoids broken `IN ()` SQL |
| Oversized collection | 10,000 IDs when limit is 100 | Rejected before querying |
| Unknown sort field | `sort = "passwordHash"` | Rejected because outside allowlist |
| Client-sent HQL fragment | `sort = "createdAt desc, ... "` | Never interpolated; only enum literals selected |
| Different tenant | Real `orderId` belonging to another tenant | Returns no data; permission condition enforced |
| Runtime lacks sensitive-table privilege | Attempts to access out-of-scope entity/table | Rejected by DB/authorization |
| Driver/DB error | DB timeout | Reports appropriate system error; not classified as "invalid input" |
| Output XSS | DB result contains external markup | UI encodes/sanitizes, executes no script |

### Example verification concept

In an integration test, insert two records with the same `status` belonging to two different tenants, then call the service as tenant A's principal. Even if the client tries to pass tenant B's `tenantId` in the body, the returned list must contain only tenant A's data. Insert a `customerEmail` record containing quotes or HQL-like tokens: querying by parameter must match that exact value without altering the `WHERE` condition.

When testing code that builds dynamic `ORDER BY`, verify **the query contains only one of the predefined fragments** and all other inputs are rejected before a query is sent to the DB. For native SQL, test on the exact deployed provider/dialect. For `IN`, test empty arrays, over-limit arrays, IDs from other tenants, and invalid element types.

Also check **side effects**: if validation or authorization fails, no records are modified, no jobs are queued, no notifications are sent, and no unauthorized queries run. Testing with a low-privilege DB role verifies real defense layers rather than only a mocked `EntityManager`'s behavior.

## 14. Checklist for reviewing HQL/JPQL queries

1. Are all values from HTTP, queues, emails, files, or partner APIs passed via `setParameter`, `@Param`, or an equivalent binding API?
2. Does any string concatenation or interpolation place untrusted input directly into `createQuery`, `@Query`, or `createNativeQuery`?
3. Is the query written with **HQL/JPQL entities/properties** or native **SQL tables/columns**? Does parameter syntax match the provider/dialect?
4. Are entity names, properties, directions, operators, and `JOIN`s chosen from query templates/allowlists or the Criteria API rather than client-sent fragments?
5. Do named parameters have fixed names, bind properly, sit outside quotes, and never get omitted in optional query branches?
6. Does `LIKE` define a wildcard contract, `IN` bound element counts and define an empty-collection policy, and `null` have explicit semantics?
7. Do tenant, user identity, and access-control parameters come from trusted sources and get verified per object/action?
8. Does the ORM/DB role run with least privilege; do queries enforce pagination, quotas, and timeouts as needed?
9. When query results pass to HTML, templates, commands, or LLMs, are they handled safely per target context?
10. Are there integration tests with HQL/SQL-syntax-like inputs, cross-tenant scenarios, native queries, and real DB permissions?

**Key takeaway:** Named parameters are a way to **pass values** into HQL/JPQL without turning those values into query syntax. Write application-controlled queries, bind all data through the ORM API, map dynamic structures from allowlists/Criteria API, and check permissions separately. ORMs make data handling convenient, yet simply using an ORM does not automatically prevent HQL/SQL injection or downstream risks.
