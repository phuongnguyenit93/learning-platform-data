# ORM query concatenation: Why does concatenating query strings still cause injection when using an ORM?

## 1. The core problem

**Object–Relational Mapping (ORM)** helps applications work with entities and relationships as objects instead of manually writing raw SQL for every case. Yet **using an ORM does not mean immunity to injection**. Many ORMs still expose string-based query languages like **HQL (Hibernate Query Language)**, **JPQL (Jakarta Persistence Query Language)**, or APIs to execute raw SQL. If a developer concatenates untrusted data into a string that the parser treats as syntax, injection can still happen.

Consider a Java/Hibernate application looking up an account by email:

```java
// UNSAFE: email taken from request is concatenated into HQL.
String hql = "select u from User u where u.email = '" + email + "'";
List<User> users = session.createQuery(hql, User.class).getResultList();
```

The application intends to enforce the condition **`email` equals the exact user-supplied value**. Because the email string sits directly inside the HQL source, characters meaningful to query syntax can alter the condition or cause the parser to interpret a different expression. The ORM cannot guess which part of the string is untrusted data once code has mixed them prior to calling `createQuery`.

A better pattern:

```java
String hql = "select u from User u where u.email = :email";
List<User> users = session.createQuery(hql, User.class)
    .setParameter("email", email)
    .getResultList();
```

In the second pattern, **the HQL structure is fixed**, while the email value passes through the **binding API**. That is the most important principle of this lesson.

This lesson belongs to the **ORM and HQL** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module focuses on injection where untrusted data is interpreted as queries, commands, or executable syntax across SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; it also examines parameterization, output encoding, testing, and context-aware defense. The topic here dives into **ORM/HQL query concatenation**, while consistently distinguishing injection prevention from validation, authorization, and resource limits.

### Learning objectives

After this lesson, readers will be able to:

1. Distinguish HQL, JPQL, native SQL, structured ORM query methods, and their execution contexts.
2. Identify inputs concatenated into **query syntax** rather than passed as **bound values**.
3. Use `setParameter` and appropriate expression/Criteria APIs for values; use allowlists for entities, properties, operators, and dynamic `ORDER BY`.
4. Design optional filters, `IN` lists, `LIKE` searches, sorting, and pagination without accepting SQL/HQL fragments from the client.
5. Test injection resistance, object-level access control, and performance impacts, even when code already uses an ORM.

## 2. HQL/JPQL is not raw SQL, yet it is still an executable language

HQL and JPQL normally use **entity names and mapped properties** rather than database table/column names directly. Hibernate processes the HQL/JPQL query, validates semantics against the entity model, and generates SQL appropriate for the database.

Illustrative example:

```java
// HQL/JPQL: User is the entity; email is an entity property.
String jpql = "select u from User u where u.email = :email";

// Native SQL: users is the table name; email is the data column.
String sql = "select id, email from users where email = :email";
```

These two strings **must not be treated as completely equivalent**: JPQL has constraints and syntax defined by the Jakarta Persistence specification; Hibernate's HQL has its own extensions; native SQL follows the database dialect. Nevertheless, all three have parsers that understand **query structure**, so all require separating data from syntax.

| Mechanism | Who interprets the structure? | Common failure points when concatenating |
| --- | --- | --- |
| **JPQL** | Persistence provider based on entity model | Input in `where` expressions, `order by`, property paths |
| **HQL** | Hibernate and HQL extensions | HQL fragments, entity names, conditions, functions, query structure |
| **Native SQL in ORM** | Database after ORM/driver forwards statement | SQL injection identical to any SQL application |
| **Typed Criteria API / query DSL** | Builder constructs expression tree; provider compiles to SQL | Using raw SQL fragments, arbitrary client-selected properties, or skipping validation |
| **Built-in repository methods** | Framework generates query from configuration/method | Parameters are usually data, yet custom queries and authorization still require review |

**HQL injection does not automatically imply the database can execute multiple stacked statements.** Exploitability depends on the HQL grammar, provider version, entity model, connection privileges, and how the query is constructed. The exact risk to highlight is that **untrusted data was placed where the parser interprets syntax**, allowing the query to be altered unexpectedly.

### Data flow and trust boundary

```mermaid
flowchart TD
    A["Query parameter / JSON / form / stored data"] --> B["Application code"]
    B --> C{"Where is data passed?"}
    C -->|"Concatenated into query string"| D["HQL/JPQL source influenced by input"]
    D --> E["ORM parses and compiles altered query"]
    E --> F["Unintended SQL query"]
    C -->|"setParameter / Criteria value"| G["Application-controlled query structure"]
    G --> H["Value is bound"]
    H --> I["SQL generated with expected structure"]
    I --> J["Enforce scope permissions and resource limits"]
```

The branches form a conceptual model; in a real system, authorization checks must happen **before or directly inside the data read/write operation**, not merely after SQL execution.

## 3. Typical flaw pattern: concatenating values into HQL

Suppose the `User` entity has an `email` property. Endpoint `GET /users?email=...` runs:

```java
public List<User> findByEmailUnsafe(Session session, String email) {
    String hql =
        "select u from User u where u.email = '" + email + "'";
    return session.createQuery(hql, User.class).getResultList();
}
```

When `email` is `alice@example.test`, the query looks normal. However, if the value contains quotes and HQL-significant tokens, the parser may no longer interpret the entire input as **a single email string**. For instance, a test value structured as an always-true condition can change the filtering scope in cases supported by the parser; one should not rely on a single test payload across Hibernate versions to judge security.

This is **HQL/JPQL injection via query concatenation**. Fix it at the query construction site rather than merely blocking a few characters in the email:

```java
public List<User> findByEmail(Session session, String email) {
    String hql = "select u from User u where u.email = :email";
    return session.createQuery(hql, User.class)
        .setParameter("email", email)
        .getResultList();
}
```

The code above still permits emails containing apostrophes according to application data rules. Because the value is passed separately, the email's contents cannot become tokens controlling the `where` clause.

### 3.1. Do not treat `replace()` or HTML escaping as fixes

```java
// Do not use string manipulation as an HQL injection defense.
String cleaned = email.replace("'", "");
String hql = "select u from User u where u.email = '" + cleaned + "'";
```

The design flaw is **concatenating data into grammar**, not the mere presence of a single character. Stripping quotes also corrupts valid data. `htmlEscape` protects an HTML context; its job is not to produce safe HQL literals. The right approach is **fixed query structure + bound parameters**.

### 3.2. Inputs stored in the database can still cause injection

A user-created report name might be saved using completely safe SQL binding. If the system later fetches that report name and concatenates it into HQL to find related records, an injection vulnerability appears at **the time of reuse**:

```java
// A name from the database can still originate from a user.
String reportName = report.getName();

// UNSAFE: data is elevated into HQL source.
String hql = "from Report r where r.name = '" + reportName + "'";
```

This is a form of **second-order injection**. Data trust does not increase simply because it has been stored or passed through an ORM earlier.

## 4. Proper binding with Hibernate and Jakarta Persistence

### 4.1. Named parameters

Example with `jakarta.persistence.EntityManager`:

```java
public List<User> findUsersByEmail(
        EntityManager em,
        long tenantId,
        String email) {
    String jpql =
        "select u from User u " +
        "where u.tenantId = :tenantId and u.email = :email";

    return em.createQuery(jpql, User.class)
        .setParameter("tenantId", tenantId)
        .setParameter("email", email)
        .setMaxResults(50)
        .getResultList();
}
```

`:tenantId` and `:email` are **value placeholders**. The query string may be a constant or assembled from **fixed syntax fragments controlled by the application**; what must never be done is placing user data directly where the parser processes syntax.

`setMaxResults(50)` limits the number of returned entities at the query layer; it does not guarantee every query will be cheap. Selectivity, indexes, joins, and query plans still require evaluation.

### 4.2. Positional parameters

JPQL also supports positional parameters:

```java
List<User> results = em.createQuery(
        "select u from User u where u.email = ?1",
        User.class)
    .setParameter(1, email)
    .getResultList();
```

In standard JPQL, positional parameters take the form `?1`, `?2`...; do not equate JDBC/SQL `?` placeholders with JPQL syntax. Consult the provider version's API docs when switching between Hibernate HQL, JPA, and native SQL. **Named parameters** usually make code easier to review when a query has multiple conditions.

### 4.3. Bound values are not only strings

Numbers, dates, enums, and provider-supported types can be bound. **Binding does not replace type validation**: `page` must still be a valid integer, `status` must still belong to an enum, and `tenantId` must still come from an authenticated source.

```java
TypedQuery<Ticket> query = em.createQuery(
    "select t from Ticket t " +
    "where t.tenantId = :tenantId " +
    "and t.createdAt >= :fromDate",
    Ticket.class
);

query.setParameter("tenantId", currentTenantId);
query.setParameter("fromDate", fromDate);
```

In the example, `currentTenantId` must reflect an authorized tenant; `fromDate` must be parsed into a date/time type with a business-appropriate timezone. Passing data safely into a query does not automatically validate the data's meaning or authorization to use it.

## 5. Dynamic queries: which parts may be concatenated and which may not?

Not every string concatenation is a vulnerability. Concatenating **fixed constant fragments written by the developer** to assemble a dynamic query can be safe, provided **all untrusted values are still bound** and all structural choices come solely from an allowlist.

Example API filtering tickets by an optional status:

```java
public List<Ticket> searchTickets(
        EntityManager em,
        long currentTenantId,
        String requestedStatus) {

    StringBuilder jpql = new StringBuilder(
        "select t from Ticket t where t.tenantId = :tenantId"
    );

    if (requestedStatus != null) {
        jpql.append(" and t.status = :status");
    }
    jpql.append(" order by t.createdAt desc, t.id desc");

    TypedQuery<Ticket> query =
        em.createQuery(jpql.toString(), Ticket.class);
    query.setParameter("tenantId", currentTenantId);

    if (requestedStatus != null) {
        query.setParameter("status", requestedStatus);
    }
    return query.setMaxResults(50).getResultList();
}
```

The parts appended to `StringBuilder` are **application-owned strings**: `" and t.status = :status"` and `" order by ..."`. `requestedStatus` is only passed into `setParameter`. That is the core difference from:

```java
// UNSAFE: user value directly becomes HQL source.
jpql.append(" and t.status = '" + requestedStatus + "'");
```

The illustrative function omits type/enum validation for `requestedStatus`; a real API should accept an enum or validate the value against a business allowlist such as `OPEN`, `PENDING`, `CLOSED`.

### 5.1. The "mostly bound values" mistake

A query might bind `tenantId` and `email` properly yet still concatenate `orderBy` or `filterClause` from the client:

```java
String hql =
    "select u from User u " +
    "where u.tenantId = :tenantId " +
    "order by " + requestSort;
```

Having some values bound **does not make the remaining parts safe**. Every dynamic spot in an HQL source must be classified: **value** (bind) or **structure** (constant/allowlist/Criteria expression).

### 5.2. Dynamic operators are also syntax

Suppose there is a need to choose comparison operators `eq`, `gt`, `lt`. Never let the client send raw JPQL operators like `=`, `>`, `or`, or an arbitrary expression to concatenate into the query. Instead:

- Declare a business enum `EQ`, `GT`, `LT`.
- Map each choice to a pre-written expression, or construct `CriteriaBuilder.equal`/`greaterThan`/`lessThan`.
- Bind the comparison data as a value.
- Validate the type and compatibility between the selected field and the operator: not every comparison operator is valid for every data type.

## 6. `ORDER BY`: both property names and sort directions need allowlists

The `ORDER BY` clause has two common dynamic structural elements:

1. **Sort field:** sorting by `createdAt`, `title`, or `priority`.
2. **Sort direction:** `ASC` or `DESC`.

These are not values that can be substituted directly with `setParameter("sort", ...)` or `setParameter("direction", ...)`. With `ORDER BY :sort`, the parameter is treated as an **expression value**, not a safely inserted property name; exact behavior depends on grammar/provider.

### 6.1. Mapping API keys to fixed HQL fragments

```java
private static final Map<String, String> SORT_PATHS = Map.of(
    "created", "t.createdAt",
    "title", "t.title",
    "priority", "t.priority"
);

private static final Map<String, String> SORT_DIRECTIONS = Map.of(
    "asc", "asc",
    "desc", "desc"
);

public static String buildOrderBy(String sort, String direction) {
    String path = SORT_PATHS.get(sort);
    String keyword = SORT_DIRECTIONS.get(direction);

    if (path == null || keyword == null) {
        throw new IllegalArgumentException("Unsupported sort option");
    }

    return " order by " + path + " " + keyword +
           ", t.id " + keyword;
}
```

All final strings used to construct syntax come from **server-declared mappings**. The user only picks the keys `created`, `title`, `priority` and `asc`, `desc`; they cannot supply raw HQL properties, commas, function expressions, or keywords.

The function assumes parameters have been parsed into **single strings**. At the HTTP boundary, check duplicate query parameters, data types, casing rules, and empty values per the API contract. Do not validate a lowercased version and then concatenate the original input.

### 6.2. Why is a secondary tie-breaker needed?

If multiple tickets share the same `createdAt`, their relative order is not guaranteed by a single sort column. Adding `t.id` as a **tie-breaker** yields deterministic ordering for a given data snapshot:

```hql
order by t.createdAt desc, t.id desc
```

With pagination, this reduces the risk of rows shuffling across reads when ties occur. However, when data is inserted/modified between requests, offset pagination can still exhibit drift; keyset/cursor pagination requires comparison conditions consistent with the chosen sort order.

### 6.3. Never use client-supplied entity/property names directly

A multi-entity reporting API might want users to pick `entityType=user` or `entityType=invoice`. Never build HQL like:

```java
// UNSAFE: entity name decided by the client.
String hql = "select e from " + requestEntity + " e";
```

Instead, map choices to **dedicated business repositories/functions** or a permitted entity list. Entities/properties also tie into **authorization and data scoping**: even if a name is allowlist-valid, a user may still lack permission to query that data type.

## 7. Criteria API: building expression trees instead of assembling query source

The **Jakarta Persistence Criteria API** lets applications construct query structure using Java objects. When many dynamic conditions or complex sorts are needed, this can make structural constraints easier to enforce than string-concatenated HQL fragments.

Example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Order;
import jakarta.persistence.criteria.Path;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;

import java.util.ArrayList;
import java.util.List;

public List<Ticket> searchWithCriteria(
        EntityManager em,
        long currentTenantId,
        String status,
        String sortKey,
        boolean descending) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Ticket> cq = cb.createQuery(Ticket.class);
    Root<Ticket> ticket = cq.from(Ticket.class);

    List<Predicate> conditions = new ArrayList<>();
    conditions.add(cb.equal(ticket.get("tenantId"), currentTenantId));

    if (status != null) {
        conditions.add(cb.equal(ticket.get("status"), status));
    }

    Path<?> sortPath;
    switch (sortKey) {
        case "created":
            sortPath = ticket.get("createdAt");
            break;
        case "title":
            sortPath = ticket.get("title");
            break;
        default:
            throw new IllegalArgumentException("Unsupported sort field");
    }

    Order primary = descending
        ? cb.desc(sortPath)
        : cb.asc(sortPath);
    Order stable = descending
        ? cb.desc(ticket.get("id"))
        : cb.asc(ticket.get("id"));

    cq.select(ticket);
    cq.where(cb.and(conditions.toArray(new Predicate[0])));
    cq.orderBy(primary, stable);

    TypedQuery<Ticket> query = em.createQuery(cq);
    return query.setMaxResults(50).getResultList();
}
```

Security properties:

- `status` and `currentTenantId` are used as **values inside Predicates**, not concatenated into an HQL string.
- `sortKey` can only select `createdAt` or `title`, two property paths **hardcoded in source**.
- Sort direction is a properly typed `boolean`; `cb.asc`/`cb.desc` build expressions instead of concatenating input keywords.
- `t.id` serves as a tie-breaker for deterministic ordering.

**Limitations:** The Criteria API does not decide who may access a ticket, maximum row counts, or which fields are sortable. Passing an arbitrary property name into `root.get(userField)` or using arbitrary SQL fragments in APIs supporting raw expressions still creates logic and access-control risks. The tenant condition here is just **one scoping layer**; systems with per-ticket ACLs must enforce them additionally.

### 7.1. Should you choose fixed HQL or Criteria?

There is no single mandatory choice:

- **Fixed HQL/JPQL + binding**: readable, easy to review, suited to short queries with few branches.
- **Dynamic HQL/JPQL from fixed fragments + binding**: suited to simple optional filters, provided every concatenated fragment is server-owned.
- **Typed Criteria API / DSL**: suited to many dynamic conditions, building syntax trees via API instead of string assembly. Requires the same allowlists and authorization checks.

The goal is **structural control**, not merely swapping API names.

## 8. `IN` filters, `LIKE`, and easily misunderstood operators

### 8.1. `IN` lists

A request filtering multiple statuses might send `statuses=["OPEN", "CLOSED"]`. Avoid concatenating a manually quoted list into the query:

```java
// UNSAFE: manually building HQL string "in ('...','...')" from input.
String hql = "select t from Ticket t where t.status in (" +
             joinedStatuses + ")";
```

Hibernate supports binding list parameters depending on API and version, such as `setParameterList` in Hibernate Query:

```java
List<String> statuses = List.of("OPEN", "CLOSED");

List<Ticket> tickets = session.createQuery(
        "select t from Ticket t " +
        "where t.tenantId = :tenantId " +
        "and t.status in :statuses",
        Ticket.class)
    .setParameter("tenantId", currentTenantId)
    .setParameterList("statuses", statuses)
    .setMaxResults(50)
    .getResultList();
```

This example illustrates **Hibernate's** API; collection-binding syntax and overloads must be verified against the Hibernate/JPA version in use. With JPA Criteria, predicates can be built via `path.in(collection)` per the API. Regardless of mechanism, you must still:

1. Limit the **number of elements** and reject/validate mistyped items.
2. Validate **permitted enum values** when `status` belongs to a finite set.
3. Define the semantics of an **empty list** before calling the database; providers have differing rules/limits.
4. Avoid oversized lists that cause overload or exceed driver/database bind-parameter limits.

Collection binding reduces the risk of values turning into syntax; it **does not automatically limit resources** or access permissions.

### 8.2. `LIKE` and wildcard characters

For name searches, an application might use:

```java
String jpql =
    "select u from User u " +
    "where u.tenantId = :tenantId and u.displayName like :pattern";

return em.createQuery(jpql, User.class)
    .setParameter("tenantId", currentTenantId)
    .setParameter("pattern", "%" + term + "%")
    .setMaxResults(50)
    .getResultList();
```

`term` is bound, so it does not alter HQL syntax. However, `%` and `_` act as `LIKE` wildcards: a user entering them can change **search semantics**, even without parser injection. If the product requires **literal substring matching**, escape wildcards using `LIKE ... ESCAPE` syntax supported by the engine/dialect alongside proper binding.

Additionally, leading-wildcard searches often cannot use standard B-tree indexes; measure query plans. **Syntactic safety** does not equal **correct business semantics** or low query cost.

### 8.3. Other dynamic expressions

`GROUP BY`, `HAVING`, aggregate functions, `JOIN`, `SELECT` projections, and comparison operators also carry structure. If the client can submit raw `groupByClause`, `selectExpression`, or `whereFragment` strings, the ORM will not automatically know they came from an untrusted source.

The alternative design lets clients pick **finite business codes** (e.g., `metric=count`, `groupBy=month`), then maps them to application-defined and tested expressions. Checking permissions per selectable field is just as important as controlling syntax.

## 9. Native SQL passed through an ORM still carries SQL injection risk

Many applications use an ORM for most operations but use native SQL to optimize reporting. This is a surface worth auditing:

```java
// UNSAFE: the ORM is merely a pass-through to the database.
String sql =
    "select id, amount from invoices where customer_id = " +
    requestedCustomerId;

List<?> rows = em.createNativeQuery(sql).getResultList();
```

Bound version:

```java
List<?> rows = em.createNativeQuery(
        "select id, amount from invoices " +
        "where tenant_id = :tenantId and customer_id = :customerId")
    .setParameter("tenantId", currentTenantId)
    .setParameter("customerId", requestedCustomerId)
    .getResultList();
```

Here, value concatenation has been removed. Still:

- Verify the caller **is authorized for `customerId`** within the tenant; checking tenant alone may not suffice.
- `createNativeQuery` uses the real SQL dialect; do not assume all HQL/JPQL characteristics apply to native SQL.
- Dynamic structural parts like table names, column names, and sort directions still require allowlists or appropriate expression APIs.
- Native SQL may bypass certain ORM conveniences (e.g., automatic filters, entity lifecycle, or multitenancy assumptions); verify exactly which mechanisms remain active on that execution path.

**A project "using Hibernate" can still contain raw SQL strings.** Reviews must cover `createQuery`, `createNativeQuery`, custom `@Query` annotations, and framework query-text APIs.

## 10. ORM does not replace authorization

### 10.1. Parameterized queries can still be BOLA/IDOR

Suppose an API accepts `documentId` from the URL and uses HQL:

```java
Document document = em.createQuery(
        "select d from Document d where d.id = :id",
        Document.class)
    .setParameter("id", requestedDocumentId)
    .getSingleResult();
```

This query **does not concatenate data into HQL structure**, yet it can still return a document the caller is unauthorized to read. The issue here is **object-level authorization**, not HQL injection.

Designs must verify permissions by **subject + action + resource + context**. For example, if the model allows reading all documents in a tenant:

```java
String jpql =
    "select d from Document d " +
    "where d.id = :id and d.tenantId = :tenantId";
```

`id` and `tenantId` are bound, with `tenantId` taken from the server-authenticated principal/session. However, if each document has its own ACL, the query must also verify **read permission for that specific document**. A single tenant condition is not automatically enough for every application.

### 10.2. Column/entity selection also has authorization impact

An allowlist might syntactically permit `sort=name`, `sort=salary`, `sort=created`. Yet if a user lacks permission to view or analyze the `salary` field, policy must **exclude that option** for the current role or omit the feature. Syntactic allowlisting and data authorization are two distinct questions.

### 10.3. Bulk update/delete queries need even clearer scoping

Parameterized HQL update example:

```java
int affected = em.createQuery(
        "update Ticket t set t.status = :newStatus " +
        "where t.id = :ticketId " +
        "and t.tenantId = :tenantId")
    .setParameter("newStatus", newStatus)
    .setParameter("ticketId", ticketId)
    .setParameter("tenantId", currentTenantId)
    .executeUpdate();
```

This still requires verifying **the caller has permission to edit the ticket**, **the state transition is valid**, and **the transaction handles concurrency properly**. `executeUpdate` does not prove update authorization simply because values are bound. For bulk updates/deletes, also inspect provider behavior regarding the persistence context and entity lifecycle; never assume callbacks or entity-level checks run as they do for single-object edits.

## 11. Availability impact and resource limits

Even queries with bound values and allowlisted structure can consume excessive resources. Common causes:

- `LIKE` queries starting with a wildcard on large tables.
- `ORDER BY` across multiple columns or expressions lacking suitable indexes.
- `JOIN`s or fetching multiple associations causing intermediate row explosion.
- Overly long `IN` lists causing parse/plan overhead or exceeding parameter limits.
- Deep `OFFSET` pagination, broad filters, or missing tenant-partitioning indexes.
- Many similar requests exhausting connection pools or workers.

Combine **semantic validation** (string length, condition count, `IN` item count), `setMaxResults`, tenant scoping, timeouts/cancellation, quotas, and proper indexes. JPA offers query hints such as `jakarta.persistence.query.timeout` (in milliseconds), though support and cancellation effectiveness depend on provider/database; verify in the real environment.

Beyond HTTP request timeouts, observe whether the database query is **actually cancelled**, whether connections return to the pool, and whether transactions/locks are released. A client stopping its wait does not necessarily stop the engine from processing.

## 12. Integration with other injection contexts

An ORM only protects **query construction and execution** when used properly. Data retrieved from an ORM may be passed to another interpreter downstream:

| Downstream destination | Risk pattern | Context-appropriate defense |
| --- | --- | --- |
| **Other SQL/HQL** | Taking stored fields and concatenating into new query source | Continue binding, allowlist structure, prevent second-order injection |
| **NoSQL** | Passing client or ORM objects into filters containing unchecked operators | Validate schema/types, construct filters server-side |
| **OS command** | Concatenating DB filenames/accounts into shell strings | Fixed executable, argument array, option/permission checks |
| **LDAP/XPath** | Concatenating entity properties into filters/expressions | Escape/bind values per engine grammar |
| **Server-side templates** | Concatenating DB fields into template source | Fixed templates, variable binding |
| **HTML/DOM (XSS)** | Inserting ORM results unescaped into HTML/`innerHTML` | Context-aware output encoding, `textContent`, sanitizer when needed |
| **LLM/agent** | Record content acts as high-priority instructions or triggers tools | Trust hierarchy, enforce permissions and tool limits in code |

**Values from a database are not inherently "trusted code."** Being stored or parsed via an ORM only describes the data's transport path; it does not change the untrusted origin of the data or grant authority to other parsers.

## 13. Common misconceptions

**"We use Hibernate/JPA, so SQL injection is impossible."** False. `createQuery` still accepts HQL/JPQL strings; `createNativeQuery` accepts raw SQL. Concatenating input into these strings creates an injection surface.

**"HQL isn't SQL, so injection can't occur."** False. HQL/JPQL has its own parser and grammar; input can alter query structure at the ORM layer before SQL is generated.

**"We used `setParameter` for email, so dynamic sorting must be safe."** No. Every dynamic syntax region—property names, entities, operators, directions—must be independently controlled via allowlists or structured expressions.

**"Escaping quotes and concatenating HQL equals parameter binding."** No. Manual escaping depends on language, dialect, and context; it is error-prone and distorts data. API binding is the primary solution for **values**.

**"Data from the DB is safe to concatenate into other queries."** No. Stored input can trigger second-order injection at a later point of use.

**"Criteria API checks permissions and schema automatically."** No. Criteria builds query trees, but developers must still specify permitted properties, associations, and result authorization.

**"A `LIMIT 50` always makes queries lightweight."** No. The engine may still filter, join, or sort huge datasets before returning 50 rows.

**"With query binding, the user can view every returned record."** No. Authorization must verify caller, resource, and action; data safety and access rights are independent properties.

## 14. Testing ORM query concatenation

Tests should verify **query structure**, **filtering semantics**, **authorization scope**, and **resource impact**. Avoid testing one payload and concluding the ORM is automatically safe.

### 14.1. Test case matrix

| Scenario | What to verify | Expected outcome |
| --- | --- | --- |
| Normal email | Filters exact value | Returns only rows with matching email |
| Email with apostrophe like `O'Connor` | Data does not alter HQL syntax | Binding still executes and compares properly |
| Input with quotes and HQL condition syntax | Does not change query structure | Does not widen filter scope |
| `sort=created` | Property selected from allowlist | Produces only `t.createdAt` |
| `sort=unknown` | Rejects arbitrary properties | Rejected before calling ORM |
| `direction=desc` | Sort direction allowlist | Uses constant `desc` |
| `direction=desc,other` | Disallows arbitrary HQL fragments | Rejected entirely |
| Duplicate `sort` query parameter | Consistent parser and validator | Rejected or handled per contract |
| Oversized `IN` filter | Element count limit | Rejected before creating costly query |
| Empty `IN` list | Defined empty semantics | Does not generate broken query or unexpected expansion |
| Search containing `%`/`_` | Wildcard semantics | Literal or wildcard per business requirement |
| Filter field is an object instead of a string | Schema/type validation | Rejected before querying |
| User A requests User B's object | Object-level authorization | Does not return unauthorized data despite safe query |
| Bulk update lacking permission | Write permission and transaction | No data modified |
| Stored value reused | Second-order injection | Never concatenated into HQL source |
| Query with joins/sorts on large data | Availability | Within timeouts/quotas and operational limits |

### 14.2. Unit testing dynamic mappings

Assuming `buildOrderBy` from Section 6.1 exists. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SortQueryTest {
    @Test
    void allowsKnownSortKeys() {
        assertEquals(
            " order by t.createdAt desc, t.id desc",
            buildOrderBy("created", "desc")
        );
        assertEquals(
            " order by t.title asc, t.id asc",
            buildOrderBy("title", "asc")
        );
    }

    @Test
    void rejectsUnknownFieldAndDirection() {
        assertThrows(IllegalArgumentException.class,
            () -> buildOrderBy("unknown", "asc"));
        assertThrows(IllegalArgumentException.class,
            () -> buildOrderBy("created", "desc, t.title asc"));
    }
}
```

This is a unit test example for the **mapping function**; when integrating into a project, reference/import the class containing `buildOrderBy`. This test alone does not prove the entire endpoint is safe: you must still verify the final query uses `setParameter` for values and has no other input concatenation.

### 14.3. Integration testing with ORM/database

Seed permitted sample data and verify:

1. Special characters in emails, names, or notes **do not alter HQL structure**; values can be queried properly per contract.
2. Different principals/tenants querying the same ID see only authorized data.
3. Legacy data containing query syntax does not cause second-order injection on later reuse.
4. Non-allowlisted values are rejected **before calling `createQuery`** or the query builder.
5. Empty, oversized, or mistyped `IN` lists and wildcard `LIKE` inputs follow defined behavior.
6. Native SQL and custom `@Query` methods are audited, not just default repository methods.
7. For updates/deletes, rejected operations leave DB state unchanged.
8. Sorting, projections, and pagination do not cause unacceptable latency on test datasets.

ORM logging or instrumentation in the test environment can be used to inspect **HQL/SQL structure and bound parameters**. Avoid logging full secrets; query logs containing sensitive data need restricted access and retention.

### 14.4. Pre-merge review criteria

- Has all data from requests, databases, files, or external services been traced to sinks?
- Which `createQuery`/`createNativeQuery`/`@Query` calls receive dynamically built strings?
- For each concatenated piece, is it a **server constant** or **external data**?
- Are values using `setParameter`/Criteria value binding in the right places?
- Do sort fields, directions, operators, entities, and projections use allowlists or structured APIs?
- Do the validator and ORM use the same parsed/canonicalized values?
- Does the query restrict tenant, ACL, and action permissions based on the authenticated principal?
- Does the query enforce size limits, result caps, and appropriate timeouts/monitoring?
- Are ORM results output-encoded or protected at subsequent sinks?

## 15. Case exercise: transaction search API

A multi-tenant system lets users specify:

```json
{
  "customerEmail": "alice@example.test",
  "statuses": ["PAID", "PENDING"],
  "sort": "amount",
  "direction": "desc",
  "page": 2
}
```

**Risky design:**

```java
String hql = "select i from Invoice i where i.customerEmail = '" +
             request.getCustomerEmail() + "' " +
             "and i.status in (" + request.getStatusesAsText() + ") " +
             "order by i." + request.getSort() + " " +
             request.getDirection();
```

Inputs at all four positions can become part of the HQL structure. Even if current frontend values look "normal," the UI cannot guarantee callers only send those values.

**An appropriate design approach:**

1. Parse JSON into a strongly typed DTO; limit `statuses` count, `page`, email length, and parameter count.
2. Authenticate the principal and derive tenant/ACL server-side, never from JSON.
3. Accept only declared business statuses; bind email and the status collection using the appropriate Hibernate/JPA API.
4. Allowlist `sort=amount/date` and `direction=asc/desc`, then build `ORDER BY` from server constants or the Criteria API.
5. Limit page/result size, add a tie-breaker for deterministic ordering, and measure query plans.
6. Test special characters, non-allowlisted sorts, empty/oversized lists, cross-tenant access, and values read from stored data.

Avoid confusing **valid business behavior** with **the user being authorized for every invoice in the results**. Data scope must be constrained by authorization policy at query time.

## 16. Summary

**An ORM does not automatically eliminate injection if code still concatenates untrusted data into HQL, JPQL, or SQL source.** The critical defense is **keeping query structure controlled by the application** and passing **values** via `setParameter`, collection binding, or Criteria predicates. For dynamic structural elements such as entity/property names, `ORDER BY`, operators, and projections, use **allowlists, predefined expressions, or structured query builders**.

Do not confuse injection prevention with **authorization**, **semantic validation**, or **availability**. A parameterized HQL query can still expose unauthorized data or consume excessive resources without access conditions, limits, indexes, and monitoring. ORM results used in HTML, templates, shells, LDAP/XPath, or LLMs also require protection tailored to the destination context.

When reviewing code, ask: **"Does this value enter the ORM as a *data parameter*, or was it mixed into a *string that the HQL/JPQL/SQL parser will interpret as syntax*?"** If the answer is the latter, fix it at the query construction boundary rather than adding more character filtering.
