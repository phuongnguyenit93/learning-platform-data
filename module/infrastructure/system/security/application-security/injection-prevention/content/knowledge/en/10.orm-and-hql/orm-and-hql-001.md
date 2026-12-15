# HQL injection: Why can injection still happen when using an ORM?

## 1. Introduction

**HQL injection** (Hibernate Query Language injection) occurs when untrusted data is concatenated into an **HQL query string** in a way that causes Hibernate to interpret part of the data as **query syntax** rather than treating it strictly as a value. HQL is Hibernate's object-oriented query language: queries typically use **entity and property names in the domain model**, rather than SQL table and column names directly.

An ORM maps objects to relational data and provides query-building APIs, but **an ORM does not automatically eliminate all injection risks**. If a developer builds HQL manually via string concatenation, interpolation, or inserting fragments from a request into `createQuery(...)`, the HQL statement can still be controlled. Hibernate may then translate that altered HQL statement into SQL for execution.

This lesson belongs to the **ORM and HQL** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module explores injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—with an emphasis on parameterization, output encoding, testing, and context-aware defense. This lesson focuses on **HQL injection and how to use ORM APIs safely**, while explaining why validation, authorization, and the principle of least privilege remain essential.

After completing this lesson, you will be able to:

- Distinguish HQL, JPQL, native SQL, Criteria API, and standard repository operations.
- Identify where data from requests or the database can be turned into HQL syntax.
- Use **named parameters**, **positional parameters**, or the **Criteria API** instead of string concatenation.
- Design dynamic filters, sorting, `IN`, and `LIKE` clauses while maintaining control over query structure.
- Protect `UPDATE`, `DELETE`, and tenant/owner scoping without confusing injection prevention with access control.
- Test **direct** and **second-order HQL injection** scenarios in ORM applications.

## 2. How does HQL differ from raw SQL?

**SQL** is the query language processed by a relational database. **HQL** is the query language parsed by Hibernate, based on mapped Java/Kotlin entities and properties; Hibernate generates SQL appropriate for the mapping and dialect. **JPQL** is the standard query language of Jakarta Persistence; HQL provides extensions depending on the Hibernate version.

Suppose you have an `Account` entity containing `email` and `tenantId` properties:

~~~java
@Entity
@Table(name = "accounts")
public class Account {
    @Id
    private Long id;

    private String email;
    private Long tenantId;

    // Getters, setters, and other mappings omitted.
}
~~~

An HQL query can be written as:

~~~java
String hql =
    "select a from Account a " +
    "where a.tenantId = :tenantId and a.email = :email";
~~~

Here:

- `Account` is the **entity name**; it does not necessarily match the table name `accounts`.
- `a.email` and `a.tenantId` are **mapped properties**.
- `:tenantId` and `:email` are **named parameters** intended for values.
- HQL is parsed by Hibernate and translated into SQL; the application author must still control the initial HQL structure.

| Query approach | What is the structure written in? | Potential for injection if misused |
| --- | --- | --- |
| **HQL** | Entities, properties, HQL expressions | Concatenating untrusted data into HQL text or dynamic fragments. |
| **JPQL** | Entities and properties per Jakarta Persistence standard | Similar to HQL when assembling JPQL text. |
| **Native SQL in ORM** | Database SQL syntax | SQL injection if data is concatenated into a native query. |
| **Criteria API** | API that builds a typed/structured query expression tree | Reduces syntax interpolation risk, but still requires controlling selected properties/associations and authorization. |
| **Repository/derived queries** | Repository methods or pre-declared queries | Usually bind values, but raw queries, SpEL, or custom query builders used improperly can still introduce risk. |

**Note:** HQL injection alters **HQL semantics or structure**; one should not assume by default that it allows running arbitrary SQL statements or OS commands. The specific impact depends on the HQL grammar, the functions and features enabled in Hibernate, the mapping, DB privileges, and how the application uses the results.

## 3. Root cause: mixing data with HQL text

Consider an endpoint that looks up an account by email:

~~~java
// UNSAFE: userEmail comes from the HTTP request.
String userEmail = request.getParameter("email");

String hql =
    "select a from Account a where a.email = '" + userEmail + "'";

List<Account> accounts = session
    .createQuery(hql, Account.class)
    .getResultList();
~~~

If `userEmail` contains quotes, the query can become syntactically invalid. If the input contains a segment that the HQL parser interprets as an additional expression, the query condition can be altered. That is **HQL injection**: low-trust data has crossed into the executable syntax region.

Notice an important detail: the code still calls Hibernate's `session.createQuery(...)` and Hibernate still generates the SQL. Having an ORM layer in between **does not turn unsafe string concatenation into parameter binding**.

### 3.1. The fix: named parameters

~~~java
String hql =
    "select a from Account a " +
    "where a.tenantId = :tenantId and a.email = :email";

List<Account> accounts = session
    .createQuery(hql, Account.class)
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("email", userEmail)
    .getResultList();
~~~

The HQL text has a fixed structure; the values are passed separately to Hibernate's API. Even if the email is `o'reilly@example.test`, it remains strictly a value. There is no need to strip quotes or manually place quotes around the parameter.

`authenticatedTenantId` must come from a **server-controlled authentication context**, not from a client-supplied tenantId field. Named parameters prevent query structure manipulation, while the tenant condition enforces **data scoping**.

### 3.2. Positional parameters

HQL/JPQL also supports positional parameters, for example:

~~~java
String hql =
    "select a from Account a " +
    "where a.tenantId = ?1 and a.email = ?2";

List<Account> accounts = session
    .createQuery(hql, Account.class)
    .setParameter(1, authenticatedTenantId)
    .setParameter(2, userEmail)
    .getResultList();
~~~

Choose one consistent style within a query. For conditions with many fields or long-term maintenance, **named parameters** are usually easier to read and help reduce ordering mix-ups.

~~~mermaid
flowchart TD
    I["Input: email, filter, sort"] --> B{"How is HQL built?"}
    B -->|"Concatenate input into HQL string"| H["HQL text is influenced by input"]
    H --> P["Hibernate parses HQL"]
    P --> D["Query may alter conditions or scope"]
    B -->|"Fixed HQL + bind values"| Q["Hibernate Query.setParameter"]
    Q --> S["Input is only a parameter value"]
    S --> R["Query executes with defined structure"]
~~~

## 4. Not every position can use a parameter

Placeholders are for **values**, not replacements for arbitrary grammatical constructs. In HQL/JPQL, elements such as **entity names, property paths, JOIN clauses, operators, and ORDER BY directions** are part of the query structure.

The example below is **not** a valid way to select a property name using a parameter:

~~~java
// Do not treat :sortProperty as an HQL property name.
String hql = "select a from Account a order by :sortProperty";
~~~

Depending on the engine, the expression above may be rejected or interpreted as sorting by **an expression value**, rather than the property the user intended. To implement dynamic sorting, let the client choose from **a server-defined set of options**.

### 4.1. Allowlist for property names and sort direction

~~~java
Map<String, String> allowedSortFields = Map.of(
    "email", "a.email",
    "created", "a.createdAt",
    "id", "a.id"
);
Map<String, String> allowedDirections = Map.of(
    "asc", "asc",
    "desc", "desc"
);

String field = allowedSortFields.get(requestedSort);
String direction = allowedDirections.get(requestedDirection);

if (field == null || direction == null) {
    throw new IllegalArgumentException("Unsupported sort");
}

// Only insert constants selected from the allowlist.
String hql =
    "select a from Account a " +
    "where a.tenantId = :tenantId " +
    "order by " + field + " " + direction;

List<Account> accounts = session
    .createQuery(hql, Account.class)
    .setParameter("tenantId", authenticatedTenantId)
    .setMaxResults(100)
    .getResultList();
~~~

The strings appended to the HQL text are **constants defined in the application**, not verbatim request input. If related fields must be selected via JOINs, design each valid option as a predefined structural fragment and explicitly verify permission to view that field.

### 4.2. Positions requiring dedicated strategies

| Component | Can direct value binding replace structure? | Defense strategy |
| --- | --- | --- |
| Email, ID, quantity, date | **Yes**, in value positions | Named/positional parameters and type validation. |
| Entity or property name | **No** | Allowlist mapping to permitted names; or Criteria API with fixed mapping. |
| `asc` / `desc` direction | **No** | Enum/mapping to constants. |
| Operators such as `=`, `like`, `between` | **No** | Select predefined expression templates based on allowed choices. |
| Dynamic JOIN | **No** | Construct via server-defined query branches, restricting allowed associations. |
| Value list in `IN` | Collection binding mechanism depends on API | Use `setParameterList` or official collection API and bound the length. |
| Result limit / offset | No need to concatenate HQL text | Use `setMaxResults`, `setFirstResult` after validation. |
| Custom raw HQL fragment from client | Should not be allowed | Design a constrained DSL/filter schema and map it to HQL/Criteria. |

## 5. Dynamic filters: build structure from controlled choices

A search feature might support optional filters like status and creation date. The mistake is letting the client send a raw condition string like `a.status = 'ACTIVE'` and concatenating it into the HQL statement.

**Better design:** The API accepts strongly typed fields, for example:

~~~json
{
  "email": "member@example.test",
  "status": "ACTIVE",
  "sort": "created",
  "direction": "desc",
  "limit": 50
}
~~~

The application validates the schema, enums, and individual fields, then appends only the corresponding **constant HQL fragments**:

~~~java
StringBuilder hql = new StringBuilder(
    "select a from Account a where a.tenantId = :tenantId"
);

if (statusFilter != null) {
    if (!Set.of("ACTIVE", "SUSPENDED").contains(statusFilter)) {
        throw new IllegalArgumentException("Invalid status");
    }
    hql.append(" and a.status = :status");
}

if (emailFilter != null) {
    hql.append(" and a.email = :email");
}

var query = session.createQuery(hql.toString(), Account.class)
    .setParameter("tenantId", authenticatedTenantId);

if (statusFilter != null) {
    query.setParameter("status", statusFilter);
}
if (emailFilter != null) {
    query.setParameter("email", emailFilter);
}

List<Account> result = query.setMaxResults(50).getResultList();
~~~

The snippet above only illustrates **optional condition construction** and does not yet handle `ORDER BY`; if sorting is needed, apply an allowlist as shown earlier. `StringBuilder` **is not a vulnerability by itself**: what matters is whether the concatenated parts are **fixed HQL syntax controlled by the developer** or **untrusted values/fragments**.

For systems supporting many filter types, the Criteria API or a structured query builder is often easier to maintain as the number of conditional branches grows.

## 6. Criteria API: building structured queries

The **Jakarta Persistence Criteria API** allows constructing queries using expression objects instead of manually assembling an HQL string. This is a useful way to represent filters and combine complex conditions.

Example using `EntityManager` and the Criteria API:

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Account> cq = cb.createQuery(Account.class);
Root<Account> account = cq.from(Account.class);

ParameterExpression<Long> tenantParam =
    cb.parameter(Long.class, "tenantId");
ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

cq.select(account).where(
    cb.and(
        cb.equal(account.get("tenantId"), tenantParam),
        cb.equal(account.get("email"), emailParam)
    )
);

List<Account> accounts = entityManager
    .createQuery(cq)
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("email", requestedEmail)
    .getResultList();
~~~

The Java syntax here illustrates standard JPA Criteria API usage. Both parameters are explicitly named; property paths are determined by application code.

### 6.1. Criteria API does not make every selection authorized

Consider this snippet:

~~~java
// Prone to query-scope risks if fieldName comes from the request.
Path<?> selected = account.get(fieldName);
~~~

If `fieldName` is chosen freely by the client, the query object is still built using a structured API, so the risk of **direct HQL text injection** is reduced; however, the client can request access or filter on **unauthorized properties**, trigger expensive queries, or violate business rules. Allowed properties and associations must still be allowlisted even when using the Criteria API.

~~~java
Map<String, String> allowedFields = Map.of(
    "email", "email",
    "status", "status"
);

String property = allowedFields.get(requestedField);
if (property == null) {
    throw new IllegalArgumentException("Unsupported field");
}

// Only use a property selected from the server-side allowlist.
Path<String> safePath = account.get(property);
~~~

When mappings change or properties have different types, consider switching to a typed metamodel, such as static attributes generated by an annotation processor, to improve type checking and maintainability.

### 6.2. Query DSL, repositories, and CriteriaBuilder

No single API replaces thorough security review. For any query builder, verify:

- Do **values** go through parameter binding or an API that treats them strictly as data?
- Are **property paths** drawn from an allowed set, or can sensitive fields be queried?
- Could **JOINs or associations** leak cross-tenant data?
- Are **authorization conditions** applied to the final query, including during count/pagination?
- Do any **native/raw statements** remain outside the builder?

## 7. IN lists, LIKE, and pagination

These are three areas where developers easily fall back to unsafe HQL string concatenation.

### 7.1. `IN` lists

HQL/Hibernate supports binding multiple elements through collection APIs. In Hibernate Query, `setParameterList` can be used according to the API of the version in use:

~~~java
List<Long> ids = requestedIds;

if (ids == null || ids.isEmpty() || ids.size() > 100) {
    throw new IllegalArgumentException("Invalid ID list");
}
if (ids.stream().anyMatch(id -> id == null || id <= 0)) {
    throw new IllegalArgumentException("Invalid ID");
}

List<Account> accounts = session
    .createQuery(
        "select a from Account a " +
        "where a.tenantId = :tenantId and a.id in :ids",
        Account.class
    )
    .setParameter("tenantId", authenticatedTenantId)
    .setParameterList("ids", ids)
    .getResultList();
~~~

The `in :ids` syntax and `setParameterList` are Hibernate examples; if using standard Jakarta Persistence or a different version, check the supported syntax and collection-binding mechanism. **Never convert a list into a string like "1,2,3" and concatenate it into HQL**. For empty lists, adopt an explicit policy (return an empty result or reject) instead of generating an invalid condition.

### 7.2. `LIKE`: binding prevents HQL injection, but does not disable wildcards

In HQL/JPQL, `%` and `_` inside `like` carry pattern-matching semantics. If the user asks to search for the **exact characters they entered**, wildcards must be escaped using supported syntax, and the pattern must **still be bound**.

~~~java
String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String pattern = "%" + escapeLikeLiteral(requestedName) + "%";

List<Account> accounts = session
    .createQuery(
        "select a from Account a " +
        "where a.tenantId = :tenantId " +
        "and a.displayName like :pattern escape '!'",
        Account.class
    )
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("pattern", pattern)
    .getResultList();
~~~

This is a **literal search rule** using `escape` syntax that Hibernate/the dialect must support. If the product intentionally allows wildcards in search terms, binding is still required; however, search semantics must then be documented and controlled. **Pattern injection** (altering wildcard meaning) is distinct from **HQL injection** (altering query structure).

### 7.3. Pagination via API, not arbitrary `LIMIT` concatenation

~~~java
if (requestedLimit < 1 || requestedLimit > 100 || requestedOffset < 0) {
    throw new IllegalArgumentException("Invalid pagination");
}

List<Account> result = session
    .createQuery(
        "select a from Account a " +
        "where a.tenantId = :tenantId order by a.id",
        Account.class
    )
    .setParameter("tenantId", authenticatedTenantId)
    .setFirstResult(requestedOffset)
    .setMaxResults(requestedLimit)
    .getResultList();
~~~

The query should have a **deterministic ordering** for stable pagination results. Beyond numeric syntax validation, bound the page size and evaluate query cost; very large offsets can still cause performance issues even if they do not cause injection.

## 8. HQL UPDATE/DELETE: protecting data and integrity

HQL also supports bulk update/delete operations. If these HQL statements are concatenated from external data, the impact can be more severe than a read query: the scope of updated or deleted records can be altered.

**Unsafe** example:

~~~java
// UNSAFE: status comes from input.
String hql =
    "update Account a set a.status = '" + requestedStatus + "' " +
    "where a.id = " + requestedAccountId;

session.createMutationQuery(hql).executeUpdate();
~~~

In addition to injection from interpolating `requestedStatus` and `requestedAccountId`, the snippet lacks tenant/owner checks and state-transition validation.

Better design:

~~~java
if (!Set.of("ACTIVE", "SUSPENDED").contains(requestedStatus)) {
    throw new IllegalArgumentException("Invalid status");
}

int changed = session.createMutationQuery(
        "update Account a set a.status = :newStatus " +
        "where a.id = :accountId " +
        "and a.tenantId = :tenantId " +
        "and a.status = :expectedStatus"
    )
    .setParameter("newStatus", requestedStatus)
    .setParameter("accountId", requestedAccountId)
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("expectedStatus", "ACTIVE")
    .executeUpdate();

if (changed != 1) {
    throw new IllegalStateException("Account unavailable or transition invalid");
}
~~~

Notes:

- The example uses `createMutationQuery` for Hibernate versions supporting this API; older versions may use `createQuery(...).executeUpdate()`.
- It must run inside an application-managed **transaction** with proper rollback handling.
- For bulk HQL operations, do not assume all entity lifecycle callbacks, service-level state checks, or persistence context caches behave the same as individual entity mutations; evaluate the Hibernate version's behavior and synchronization strategy.
- **Binding** prevents HQL injection at value positions; tenant, status, and row-count checks enforce authorization and business invariants.
- Bulk modification operations should have scope limits, auditing, and before/after state testing.

## 9. Second-order HQL injection: stored data can still cause vulnerabilities

A value may initially be stored via a parameterized query and only later become an injection source:

1. An API receives a campaign name via a form and stores it in the database using the ORM.
2. A reporting worker reads the name from the entity.
3. The worker constructs HQL by concatenating the name into a query condition.
4. The HQL parser interprets the content as syntax.

~~~java
// The save step may be safe because the ORM persists a string property.
Campaign campaign = new Campaign();
campaign.setName(submittedName);
entityManager.persist(campaign);

// In another worker:
String storedName = campaign.getName();

// UNSAFE: values read from the database are still untrusted.
String hql =
    "select c from Campaign c where c.name = '" + storedName + "'";
var result = entityManager.createQuery(hql, Campaign.class).getResultList();
~~~

Bind again at the **new point of use**:

~~~java
var result = entityManager.createQuery(
        "select c from Campaign c where c.name = :name",
        Campaign.class
    )
    .setParameter("name", storedName)
    .getResultList();
~~~

Data arriving from **caches, message queues, imported files, logs, or internal service APIs** may also originate from user-controlled input. Never treat a value as safe for HQL simply because it already resides in a Java entity or the database.

## 10. Common mistakes in Spring Data JPA and abstractions

Repositories often hide query creation, but developers must distinguish between cases:

~~~java
// Repository method accepts parameters; framework builds query from method name.
List<Account> findByTenantIdAndEmail(Long tenantId, String email);
~~~

This example uses Spring Data's common **derived query** pattern: fields are defined in the method name and values are passed as parameters.

When using `@Query`, bind directly:

~~~java
@Query("""
    select a from Account a
    where a.tenantId = :tenantId and a.email = :email
    """)
List<Account> search(
    @Param("tenantId") Long tenantId,
    @Param("email") String email
);
~~~

Situations requiring dedicated review:

| Situation | Risk | Remediation |
| --- | --- | --- |
| Building HQL/JPQL via string interpolation in a service | Data becomes query syntax | Named parameters or Criteria API. |
| Spring Data `@Query` or named query with complex dynamic expressions | Some fragments may no longer be pure values | Verify how the framework processes variables; never insert raw fragments from requests. |
| `EntityManager.createNativeQuery(...)` | Falls back to native SQL, risking SQL injection | Proper driver/ORM binding; identifier allowlist. |
| Custom repository implementation using `StringBuilder` | Fragments might originate from input | Only concatenate application-controlled HQL; bind all values. |
| Client-chosen sort/property path | Even without injection, can access unauthorized fields | Allowlists and field/object-level authorization. |
| Dynamic update from request data | Mass assignment or modifying sensitive fields | Field allowlist, DTOs, actor/target/action checks. |

**Do not assume every `@Query` or every repository method is dangerous.** Risk depends on the data source, binding approach, and whether the client can control query structure. Conversely, do not treat the "ORM/repository" label as an absolute guarantee of safety.

## 11. Boundaries: injection vs. authorization and business validation

Three distinct issues are frequently confused:

- **HQL injection:** an input string alters HQL syntax.
- **Broken access control:** a query may be completely parameterized yet fail to filter properly by tenant/owner, returning unauthorized data.
- **Business logic flaw:** a syntactically valid and properly scoped query permits an invalid state transition, such as cancelling a completed order.

The following query **has no HQL injection at the ID position**, yet still has an authorization flaw if the client can supply any ID:

~~~java
Account result = session
    .createQuery(
        "select a from Account a where a.id = :id",
        Account.class
    )
    .setParameter("id", requestedId)
    .uniqueResult();
~~~

Add an authenticated tenant condition, or enforce authorization independently in the service layer:

~~~java
Account result = session
    .createQuery(
        "select a from Account a " +
        "where a.id = :id and a.tenantId = :tenantId",
        Account.class
    )
    .setParameter("id", requestedId)
    .setParameter("tenantId", authenticatedTenantId)
    .uniqueResult();
~~~

Hibernate mechanisms such as filters, multi-tenancy, or global query restrictions can help, but their applicability must be understood and verified across **every query type**, including native queries and bulk mutations. Do not assume a filter automatically protects all read/write paths, especially if code has bypasses or privileged sessions.

## 12. Defense in depth and least privilege

Priority one is **never concatenating untrusted data into HQL text**. Additional layers increase resilience:

| Layer | Objective | Example |
| --- | --- | --- |
| Input contract | Restrict types, lengths, enums, and valid filters | `status` belongs to the allowed status set. |
| Parameter binding | Prevent data from becoming HQL syntax | `:email` and `setParameter("email", email)`. |
| Query structure allowlist | Restrict client-chosen property names/conditions | `sort=created` maps to `a.createdAt`. |
| Authorization | Restrict records and actions by principal | `a.tenantId = :tenantId` from authenticated session. |
| Business invariants | Prevent unauthorized state transitions | Only change status if current status permits it. |
| Least privilege | Limit impact if an exploit path remains | DB account can only access required tables/views. |
| Monitoring/audit | Detect anomalous queries or updates | Monitor bulk changes, query errors, and cross-tenant access. |
| Regression testing | Prevent recurrence of vulnerabilities | Test names with quotes, dynamic filters, stored inputs, and bulk mutations. |

Important reminders:

- **Input validation does not replace binding.** Single quotes can be valid characters in person or organization names.
- **Output encoding does not fix HQL injection.** It is required when queried values are rendered into HTML/JavaScript to prevent XSS.
- **CSP/WAFs do not replace fixing the HQL builder.** They only help mitigate some impacts or flag requests, and can miss queries from internal workers.
- **Least-privilege DB permissions do not render HQL injection harmless.** Read-only queries can still expose sensitive data within the account's granted scope.
- **Logging must be safe.** Do not log tokens/passwords or full sensitive parameters; values displayed from logs on a dashboard must still be contextually encoded.

## 13. Threat modeling an ORM-backed search endpoint

Suppose the `GET /accounts?email=...&sort=...` endpoint must return profiles belonging to the logged-in tenant. Map the flow:

~~~text
HTTP query parameters
        |
        v
Controller: parse types + validate filter/sort
        |
        v
Service: obtain authenticatedTenantId
        |
        v
Query builder: fixed HQL or Criteria API
        |
        v
Hibernate Query: bind value parameters
        |
        v
Database: execute with least privilege
        |
        v
Serializer / HTML dashboard: return only permitted fields
~~~

Review questions:

1. Is `email` bound as a value, never interpolated into HQL text?
2. Is `sort` mapped through an allowlist, never inserting a raw property path?
3. Does the query enforce a tenant/owner condition sourced from the authentication context?
4. Are record counts and fetchable entity associations bounded?
5. Are there any raw native SQL paths, count queries, or workers reusing the value unsafely?
6. Are alerts triggered when a request produces an unusual result count or update volume?
7. Can sensitive fields be exposed by the serializer even when the query is correct?

**An injection-free query can still leak data** if it selects more fields than necessary, fetches inappropriate associations, or its serializer exposes sensitive properties. These are complementary controls, not substitutes for fixing injection.

## 14. Testing strategy

Testing must prove that **data cannot influence HQL structure** and that business invariants hold. Prefer test environments with synthetic data; avoid running destructive tests against production databases.

| Test case | Setup | Assertion to verify |
| --- | --- | --- |
| Email with apostrophe | Account with an email string containing a contract-valid `'` | Matches literally; no HQL parsing error. |
| Operator-like string | Value containing parentheses/quotes stored in a free-text field | Does not alter the returned record set via HQL injection. |
| HQL fragment via filter | Client submits an expression absent from the schema | API rejects it; no fragment concatenated into query text. |
| Non-allowlisted sort | Unsupported property name, alias, or direction | Does not construct HQL from raw input. |
| Empty/oversized IN collection | Lists of 0, 1, many, and over-limit items | Matches policy; never concatenates list into statement. |
| LIKE with wildcards | Search term containing `%` or `_` | Search semantics match requirements; value remains bound. |
| Cross-tenant | User A passes User B's account ID | Does not return or modify B's data. |
| Bulk update | Status precondition unmet or ID outside tenant | Row count is 0, no unauthorized record modified. |
| Second-order input | Save name via ORM, worker reads and queries by name | Worker still binds, no string interpolation. |
| Native query in ORM | Code path using `createNativeQuery` | SQL values are also bound; do not assume ORM protects it automatically. |
| Error handling | Wrong input type or invalid query | Errors handled gracefully, no stack trace or internal HQL leaked. |

### 14.1. Integration test pattern verifying results and side effects

~~~text
Arrange:
  - Create tenant A and tenant B, each with one Account.
  - Create a displayName containing a single quote in tenant A's account.
Act:
  - Query by the created name using an HQL parameter.
  - Have user A attempt to request the account ID belonging to tenant B.
  - Attempt to update an account in a disallowed state.
Assert:
  - Query finds only account A by literal value.
  - No account B is read or written outside authorization.
  - Bulk update does not modify unauthorized records.
  - Statement shape does not depend on value contents.
~~~

Do not inspect only HTTP status codes. A request might return an error after already causing a side effect before authorization checks or before rollback. Tests should inspect **before/after database state**, row counts, transactions, and corresponding audit events.

### 14.2. Reviewing queries and logging

- For queries built via APIs, you can observe generated SQL/HQL or parameters in a test environment to detect interpolation.
- Do not conclude from a rendered SQL log line containing quotes that the driver executed via string concatenation; many logging tools format queries and values together for readability.
- Combine inspection of actual API calls (`setParameter`, Criteria, raw SQL) with test outcomes rather than relying on a handful of payload strings.
- If a risky dynamic query is found, fix it at the query construction site and add a regression test for that data path.

## 15. Common misconceptions

**"Using Hibernate makes SQL injection impossible."** Hibernate supports parameter binding, but manually concatenated HQL/JPQL/native SQL strings still create risk. The ORM cannot repair an already compromised SQL/HQL string.

**"HQL isn't SQL, so injection can't happen."** HQL has its own parser and syntax. Data that alters HQL can alter the SQL query Hibernate generates.

**"Blocking quotes in input is enough."** Denylists can break valid data and fail to cover every query context. Use binding for values and allowlists for dynamic structure.

**"Criteria API eliminates all security issues."** Criteria reduces string concatenation risks, but does not automatically enforce tenant checks, property-access permissions, or business invariants.

**"Having `setParameter` means the client can choose any entity or property name."** Parameters represent values; identifiers and property paths require controlled structure-building APIs.

**"Data saved via ORM is safe for all future queries."** A worker can still introduce second-order injection if it concatenates database-read values into a new HQL string.

**"Bulk updates are safe because Hibernate validates entities like `save`."** Evaluate the semantics of bulk DML, callbacks, persistence context, and authorization rules; do not rely on automatic assumptions.

**"Proper binding means the query is authorized to return every matched record."** Parameterization and authorization are independent layers. Actor, target, tenant, and action must all be checked.

## 16. Pre-merge checklist

1. **Data sources:** Is any HQL/JPQL constructed from HTTP, events, database records, caches, or logs?
2. **HQL text:** Does any concatenation or interpolation accept untrusted values?
3. **Binding:** Do all values use named/positional parameters via the proper API?
4. **Dynamic structure:** Are entities, properties, JOINs, operators, and ORDER BY clauses allowlisted or built safely?
5. **Criteria/repository:** Is there any client-chosen arbitrary property path or raw query path?
6. **IN/LIKE/pagination:** Are collection sizes bounded, wildcards handled, and pagination APIs used?
7. **Bulk mutations:** Are tenant constraints, state checks, transactions, affected row counts, and audits enforced?
8. **Authorization:** Are principal and resource scopes checked independently of parameter binding?
9. **DB privileges:** Does the request-serving connection run with least privilege?
10. **Output:** Does returned ORM data filter permitted fields and apply context-appropriate HTML/JSON encoding when needed?
11. **Second-order:** Is stored data concatenated into new queries by workers or reports?
12. **Testing:** Are names with quotes, invalid sorts, cross-tenant access, invalid state transitions, and error side effects tested?

## 17. Review questions

**Question 1.** Why can `session.createQuery("... " + email)` be dangerous even when using Hibernate?

**Answer:** Because `email` becomes part of the **HQL text** before Hibernate parses it. The ORM does not separate data from syntax once the developer has concatenated them. Named/positional parameters or the Criteria API are required.

**Question 2.** Can `setParameter("column", requestedColumn)` be used to select a property in `order by`?

**Answer:** No. A value parameter does not represent an HQL property path. The request must be mapped through an allowlist to permitted properties, or a predefined Criteria API branch must be selected.

**Question 3.** If a query binds email properly but lacks a tenant condition, is that HQL injection?

**Answer:** Not necessarily. The query may be syntactically safe yet violate **authorization** or data scoping. Tenant/owner constraints must be tied to the authenticated caller.

**Question 4.** Data is saved safely via `entityManager.persist`, and later a worker concatenates the name into HQL. Has the vulnerability disappeared?

**Answer:** No. This can be **second-order HQL injection**. The worker must still bind the value in the new query; storage does not make data inherently safe for an interpreter.

**Question 5.** Why do sort keys and queryable properties still need validation when using the Criteria API?

**Answer:** Criteria avoids HQL text concatenation in many cases, but an arbitrary property path can exceed functional scope, touch sensitive fields, or trigger expensive queries. Allowlists and authorization remain necessary.

## 18. Key takeaways

**An ORM is not an automatic shield against injection.** HQL is a query language with its own syntax; if untrusted data is concatenated into HQL text, Hibernate can still execute an altered query. The core defense is **application-controlled query structure with values passed through parameter binding**; use the Criteria API or safe repositories where appropriate, and allowlist dynamic entities, properties, operators, and sort options.

Combine **schema validation, consistent canonicalization, actor/tenant/target authorization, transactions, least privilege, and direct plus second-order injection testing**. Protect each specific sink: SQL/HQL with binding, HTML with output encoding/appropriate DOM APIs, shells with library APIs/argument arrays, and AI with instruction hierarchy and tool permission controls. Only then does data remain strictly data throughout the application lifecycle.
