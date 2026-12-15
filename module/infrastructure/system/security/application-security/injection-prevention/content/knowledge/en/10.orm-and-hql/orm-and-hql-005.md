# Criteria API: building typed queries to prevent injection in ORMs and HQL

In Java applications, database queries typically go through JPA/Jakarta Persistence, Hibernate, or ORM-backed frameworks. Search APIs may accept statuses, time ranges, customer names, sort orders, and pagination. If developers concatenate those values into JPQL/HQL or SQL strings, untrusted data can be interpreted as query syntax.

The Jakarta Persistence **Criteria API** builds queries using objects such as **CriteriaBuilder**, **CriteriaQuery**, **Root**, **Path**, **Predicate**, **Order**, and **ParameterExpression**. This lets applications express query structure in code and pass values via **parameter binding**, which is especially useful when there are many optional filters.

However, **using the Criteria API does not mean an application is automatically safe**. Developers can still let users select unauthorized properties or operations, assemble incorrect AND/OR logic, use the ORM's raw SQL/HQL APIs, invoke arbitrary SQL functions, or generate overly expensive queries. Preventing injection requires specifying precisely which parts of a query untrusted data is allowed to control.

This lesson belongs to the **ORM and HQL** chapter in the injection-prevention module; the focus is the Criteria API with **Jakarta Persistence** and examples using Hibernate as a JPA provider. Principles of separating data from syntax also relate to NoSQL, LDAP, XPath, templates, XSS, and prompt injection, though each target language requires its own defenses.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **string-built JPQL/HQL**, **parameterized JPQL/HQL**, **Criteria API**, and **native SQL**.
- Explain the roles of **CriteriaBuilder**, **CriteriaQuery**, **Root**, **Predicate**, **Path**, **ParameterExpression**, and **TypedQuery**.
- Construct optional filter conditions without concatenating input values into query syntax.
- Design **allowlists** for properties, operators, sorting, and permitted JOIN associations.
- Protect tenant/owner constraints in dynamic queries and bulk updates/deletes.
- Recognize limitations of the static metamodel, query compilation, `CriteriaBuilder.function()`, raw HQL/SQL, and authorization or performance flaws.
- Write tests proving special characters are treated as data while queries only access authorized resources.

## 2. Root problem: input concatenated into JPQL/HQL

**JPQL** (Jakarta Persistence Query Language) is a query language operating on entities and properties of the JPA model. **HQL** (Hibernate Query Language) is Hibernate's query language, offering compatibility and extensions beyond JPQL.

Suppose an API accepts an **email** and queries an entity:

~~~java
// UNSAFE: external data is concatenated into the HQL/JPQL string.
String hql = "select a from Account a where a.email = '" + email + "'";

List<Account> accounts = entityManager
    .createQuery(hql, Account.class)
    .getResultList();
~~~

If `email` contains quotes or syntax meaningful to HQL/JPQL, the resulting query string can change or fail. The ORM will still translate the query into SQL; the ORM cannot tell which part was data once the application turned it into a syntax string.

### 2.1. Safe approach with parameterized JPQL/HQL

~~~java
TypedQuery<Account> query = entityManager.createQuery(
    "select a from Account a where a.email = :email",
    Account.class
);
query.setParameter("email", email);

List<Account> accounts = query.getResultList();
~~~

Here **:email** represents a value. Strings with quotes or special characters are passed as data, never concatenated into the query syntax portion.

### 2.2. Same intent with the Criteria API

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Account> cq = cb.createQuery(Account.class);
Root<Account> account = cq.from(Account.class);

ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

cq.select(account)
  .where(cb.equal(account.get("email"), emailParam));

TypedQuery<Account> query = entityManager.createQuery(cq);
query.setParameter(emailParam, email);

List<Account> accounts = query.getResultList();
~~~

**Account** is the application-declared entity; **email** in **account.get("email")** is a developer-chosen property name. The input email goes strictly into parameter binding.

### Quick comparison

| Approach | Query structure | Dynamic input | Remarks |
| --- | --- | --- | --- |
| HQL string concatenation | String assembled piece by piece | Mixed into HQL text | Injection risk |
| JPQL/HQL with named parameters | Fixed query string | Bound via `setParameter` | Safe for values when used properly |
| Criteria API | Expression tree built by code | Bound via parameters | Convenient for optional filters |
| Native SQL with binding | Fixed SQL text | Bound via driver/ORM | Can be safe; watch identifiers |
| Criteria + concatenated raw SQL/HQL | Contains external structural fragments | Depends on usage | Does not guarantee safety automatically |

What creates safety is not the keyword "Criteria," but that **external data cannot become arbitrary query structure**.

## 3. Core components of the Criteria API

| Component | Role | Example |
| --- | --- | --- |
| **CriteriaBuilder** | Builds expressions, conditions, operations, sort orders | `cb.equal(...)`, `cb.and(...)`, `cb.desc(...)` |
| **CriteriaQuery\<T\>** | Models a SELECT query returning type T | `cb.createQuery(OrderEntity.class)` |
| **Root\<T\>** | Root entity being queried | `cq.from(OrderEntity.class)` |
| **Path\<T\>** | References a property or property path | `root.get(OrderEntity_.status)` |
| **Predicate** | Boolean condition used in WHERE/HAVING | `cb.equal(...)`, `cb.greaterThan(...)` |
| **ParameterExpression\<T\>** | Declares a value slot to be bound | `cb.parameter(UUID.class, "tenantId")` |
| **Order** | Specifies sort ordering | `cb.desc(root.get(...))` |
| **Join\<X,Y\>** | JOIN relation between entities/associations | `root.join(OrderEntity_.customer)` |
| **TypedQuery\<T\>** | Query that can bind parameters and execute | `em.createQuery(cq)` |

APIs containing **literal** or **function** also exist, but you must understand their semantics before feeding input into them. For example, **cb.literal(value)** represents a literal expression; ORM providers may render it differently depending on dialect, so when defending data boundaries, **ParameterExpression and setParameter** are clearer and easier to audit.

### 3.1. Static metamodel

In JPA, a **static metamodel** is generated from entities via an annotation processor, such as **OrderEntity_** containing **SingularAttribute** fields. Then:

~~~java
// Using string attribute name:
root.get("createdAt");

// Using static metamodel:
root.get(OrderEntity_.createdAt);
~~~

The second form lets the compiler and IDE check properties when the model changes. It also reduces the risk of misspelling property names or taking dynamic names from input.

However, **the static metamodel does not automatically check access permissions**. Having an **internalRiskScore** field on an entity does not mean every role may filter or sort by it. The list of properties permitted per API must still be decided by the application.

## 4. Trust boundaries when using the Criteria API

~~~mermaid
flowchart TD
  A["HTTP/JSON, form, webhook,<br/>file, saved filter"] --> B["Parse and validate types,<br/>ranges, enums, depth"]
  B --> C["Authentication/authorization<br/>tenant, owner, scope"]
  C --> D["Select fields, operators, sorts<br/>from code-owned allowlists"]
  D --> E["CriteriaBuilder / CriteriaQuery<br/>structured expression tree"]
  E --> F["ParameterExpression and<br/>TypedQuery.setParameter"]
  F --> G["JPA provider / Hibernate<br/>compiles query"]
  G --> H["SQL driver / database<br/>least privilege, timeouts"]
~~~

Before writing a dynamic query, answer three distinct questions:

1. **Which values are allowed?** For instance, customer name is a string up to 80 characters, or pageSize is an integer 1–100.
2. **Which structures may be selected?** For instance, sort is restricted to **newest**, **oldest**, **amount_high**; operators on **totalCents** only **gte**, **lte**.
3. **Which data is authorized for access?** For instance, users only see orders belonging to their authenticated tenant and only authorized columns.

The Criteria API helps with questions 1 and 2 when used carefully; question 3 still requires **independent authorization rules**.

## 5. Complete example: multi-tenant order search

Suppose the application has an **OrderEntity** with properties:

- **id** of type UUID;
- **tenantId** of type UUID;
- **status** of enum type **OrderStatus**;
- **customerName** of type String;
- **totalCents** of type Long;
- **createdAt** of type Instant.

The search API allows optional status, partial customer name, sorting, and pagination. **tenantId** must come from the server-authenticated identity.

### 5.1. Search contract

| Field | Type | Rules |
| --- | --- | --- |
| status | Optional OrderStatus | Valid enum, never accepts HQL fragments |
| customerName | Optional String | After trim: 1 to 80 UTF-16 units if provided |
| sort | SortKey | NEWEST, OLDEST, or TOTAL_DESC |
| page | int | 1 to 100 |
| pageSize | int | 1 to 100 |
| tenantId | UUID | From authentication/authorization, never from body |

Example data definitions after parsing/validation:

~~~java
enum SortKey {
    NEWEST, OLDEST, TOTAL_DESC
}

record OrderSearch(
    OrderStatus status,
    String customerName,
    SortKey sort,
    int page,
    int pageSize
) {}
~~~

**OrderStatus**, **OrderEntity**, and **OrderEntity_** are classes from a hypothetical system. The following code illustrates Jakarta Persistence 3.x and Java 17; adapt entities/metamodels to your actual application.

### 5.2. Building the query with explicit parameter binding

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Order;
import jakarta.persistence.criteria.ParameterExpression;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

public final class OrderSearchRepository {

    public List<OrderEntity> search(
        EntityManager em,
        UUID authenticatedTenantId,
        OrderSearch input
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(input);
        Objects.requireNonNull(input.sort());

        if (input.page() < 1 || input.page() > 100
            || input.pageSize() < 1 || input.pageSize() > 100) {
            throw new IllegalArgumentException("Invalid page range");
        }

        String name = input.customerName() == null
            ? null
            : input.customerName().strip();

        if (name != null && (name.isEmpty() || name.length() > 80)) {
            throw new IllegalArgumentException("Invalid customerName");
        }

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<OrderEntity> cq =
            cb.createQuery(OrderEntity.class);
        Root<OrderEntity> root = cq.from(OrderEntity.class);

        ParameterExpression<UUID> tenantParam =
            cb.parameter(UUID.class, "tenantId");
        ParameterExpression<OrderStatus> statusParam =
            cb.parameter(OrderStatus.class, "status");
        ParameterExpression<String> nameParam =
            cb.parameter(String.class, "namePattern");

        List<Predicate> predicates = new ArrayList<>();

        // Always apply the server-determined tenant condition.
        predicates.add(
            cb.equal(root.get(OrderEntity_.tenantId), tenantParam)
        );

        if (input.status() != null) {
            predicates.add(
                cb.equal(root.get(OrderEntity_.status), statusParam)
            );
        }

        if (name != null) {
            // Search literal text; do not let % or _ act as arbitrary wildcards.
            predicates.add(cb.like(
                cb.lower(root.get(OrderEntity_.customerName)),
                nameParam,
                '!'
            ));
        }

        Order primaryOrder = switch (input.sort()) {
            case NEWEST ->
                cb.desc(root.get(OrderEntity_.createdAt));
            case OLDEST ->
                cb.asc(root.get(OrderEntity_.createdAt));
            case TOTAL_DESC ->
                cb.desc(root.get(OrderEntity_.totalCents));
        };

        cq.select(root)
          .where(cb.and(predicates.toArray(Predicate[]::new)))
          .orderBy(
              primaryOrder,
              cb.asc(root.get(OrderEntity_.id))
          );

        TypedQuery<OrderEntity> query = em.createQuery(cq);
        query.setParameter(tenantParam, authenticatedTenantId);

        if (input.status() != null) {
            query.setParameter(statusParam, input.status());
        }
        if (name != null) {
            String pattern = "%" + escapeLike(name.toLowerCase(Locale.ROOT))
                + "%";
            query.setParameter(nameParam, pattern);
        }

        int offset = Math.multiplyExact(
            input.page() - 1,
            input.pageSize()
        );
        query.setFirstResult(offset);
        query.setMaxResults(input.pageSize());

        return query.getResultList();
    }

    private static String escapeLike(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c == '!' || c == '%' || c == '_') {
                out.append('!');
            }
            out.append(c);
        }
        return out.toString();
    }
}
~~~

### 5.3. Reading the design decisions accurately

**ParameterExpression:** Three parameters are declared separately and bound via **setParameter**. When an optional filter is unused, its parameter does not appear in the query tree, so it does not need binding.

**Property names:** Every path such as **OrderEntity_.tenantId** and **OrderEntity_.createdAt** comes from code/metamodel. The client cannot choose column names.

**Sorting:** **SortKey** has only three values. The **switch** statement maps the enum to a concrete **Order**. There is no path for passing an arbitrary **ORDER BY** string into the ORM.

**Tenant:** The tenant predicate is always a mandatory entry in **predicates**. **authenticatedTenantId** must come from a component that verified permissions; a UUID by itself does not grant access.

**LIKE:** **cb.like(..., nameParam, '!')** uses escape character **!** per the Criteria API. Escaping **%**, **_**, and **!** keeps the search term as a literal string in LIKE. Parameter binding prevents SQL injection; LIKE escaping addresses **wildcard semantics**, a separate concern.

**Normalization:** **strip()** and **toLowerCase(Locale.ROOT)** are the search rules of this example. Case-insensitive matching behavior depends on database collation and lower functions; production systems must verify Unicode compatibility and select appropriate comparison rules.

**Pagination:** **page** and **pageSize** are explicitly bounded, and **Math.multiplyExact** catches overflow if contracts change. **setFirstResult** and **setMaxResults** are query APIs, requiring no client-supplied LIMIT/OFFSET concatenated into HQL.

**Deterministic order:** **id** is added as a secondary tie-breaker to prevent non-deterministic ordering across records sharing the same timestamp or total amount.

**Scope:** This is a repository example. An HTTP ingestion layer, request parsing, authentication/authorization, transactions where appropriate, indexes, timeouts, and consistent error handling are still required.

## 6. Why does the Criteria API not equate to valid access permissions?

The following query can be completely safe syntactically:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderEntity> cq = cb.createQuery(OrderEntity.class);
Root<OrderEntity> root = cq.from(OrderEntity.class);

cq.where(cb.equal(root.get(OrderEntity_.id), orderId));
~~~

Yet if **orderId** belongs to another tenant and there is no tenant/owner predicate, the query can still leak data. This is an authorization flaw, even without injection.

### 6.1. Authentication, authorization, and query scope

| Control | Question | Implementation |
| --- | --- | --- |
| Authentication | Who is calling? | Valid session, token, credentials |
| Authorization | What are they allowed to do to which object? | Role/scope, owner/tenant, business state |
| Query scope | Is the query restricted to permitted data? | Mandatory predicates, visibility policy |
| SQL injection prevention | Can input alter query syntax? | Structured Criteria, bound parameters, allowlists |
| Data presentation | Are results displayed safely? | Context-aware output encoding |

**A client-supplied TenantId** is just data; never use it as proof of authorization. If a user may access multiple tenants, the server must verify the chosen tenant is within their authorized resource set.

### 6.2. Be careful with AND/OR

Flawed logic example:

~~~java
// Warning: an outer OR can let the pending branch
// escape the tenant constraint.
Predicate bad = cb.or(
    cb.and(
        cb.equal(root.get(OrderEntity_.tenantId), tenantParam),
        cb.equal(root.get(OrderEntity_.status), OrderStatus.PAID)
    ),
    cb.equal(root.get(OrderEntity_.status), OrderStatus.PENDING)
);
~~~

When you want **both PAID and PENDING within the right tenant**:

~~~java
Predicate allowedStatuses = cb.or(
    cb.equal(root.get(OrderEntity_.status), OrderStatus.PAID),
    cb.equal(root.get(OrderEntity_.status), OrderStatus.PENDING)
);

Predicate authorized = cb.and(
    cb.equal(root.get(OrderEntity_.tenantId), tenantParam),
    allowedStatuses
);
~~~

The Criteria API makes grouping parentheses explicit, yet a developer can still assemble the **wrong expression tree**. Testing authorization across OR/AND combinations is mandatory.

## 7. Dynamic filtering and sorting: structural allowlists instead of arbitrary attribute names

An API might receive JSON:

~~~json
{
  "filters": [
    {"field": "totalCents", "operator": "gte", "value": 5000},
    {"field": "createdAt", "operator": "lt", "value": "2026-12-01T00:00:00Z"}
  ],
  "sort": "newest"
}
~~~

If an application lets the client pass any attribute name and calls **root.get(fieldName)**, the Criteria API resolves the corresponding entity property. That generally does not directly cause SQL string injection, because the provider still knows it is an ORM model path; however, the client can:

- Probe or filter/sort by internal, unexposed attributes.
- Infer sensitive values via result ordering or property errors.
- Trigger expensive expressions or unintended JOINs.
- Cause runtime failures when field names are invalid or type-incompatible.
- Construct query branches beyond business scope if the filter builder is overly flexible.

Thus, **a string name resolved by the ORM does not mean it is business-authorized**.

### 7.1. Using enums + typed mappings

~~~java
enum FilterField {
    TOTAL_CENTS,
    CREATED_AT
}

enum CompareOp {
    GTE,
    LTE,
    LT
}

// Example Predicate construction after a schema has verified
// the field/operator pair and the value type.
Predicate amountAtLeast(
    CriteriaBuilder cb,
    Root<OrderEntity> root,
    ParameterExpression<Long> valueParam
) {
    return cb.greaterThanOrEqualTo(
        root.get(OrderEntity_.totalCents),
        valueParam
    );
}
~~~

The dynamic data remains inside **valueParam**. When multiple operators are needed, switch on the enum to pick **greaterThanOrEqualTo**, **lessThan**, or the matching API. Never pass SQL operator strings like **">="** from JSON into a raw expression.

### 7.2. The schema must validate valid combinations too

| Field | Permitted operators | Value type | Bounds |
| --- | --- | --- | --- |
| TOTAL_CENTS | GTE, LTE | Long | 0 to business ceiling |
| CREATED_AT | GTE, LT | Instant | Explicit timestamp format, bounded date range |
| STATUS | EQ, IN | OrderStatus or enum array | Maximum element count |
| CUSTOMER_NAME | CONTAINS_LITERAL | String | Length and wildcard policy |

If an advanced filtering language is required, design a **typed AST/expression tree**, bounding node count, nesting depth, total elements, and AND/OR groups. The Criteria API is an engine for compiling a validated tree, not a reason to accept an arbitrary filter language.

### 7.3. Field names from the database are not automatically trusted either

A **saved filter** stored with a prepared statement may contain a user-entered **sortField**. When a worker reads it back, it must revalidate against the current schema/allowlist before accessing the entity metamodel. Previously stored data can still cause **second-order injection** if concatenated into HQL/raw SQL later.

## 8. ParameterExpression, literals, and ORM-specific APIs

### 8.1. Bind values whenever possible

~~~java
ParameterExpression<String> customerParam =
    cb.parameter(String.class, "customerName");

Predicate predicate =
    cb.equal(root.get(OrderEntity_.customerName), customerParam);

cq.where(predicate);

TypedQuery<OrderEntity> query = em.createQuery(cq);
query.setParameter(customerParam, customerName);
~~~

The benefit of this style is that **the boundary between code-built expressions and user-sent values** is explicit during both code review and testing.

Some Criteria API expressions also accept a direct **Object value**, and providers usually handle that value validly. Still, how a provider renders literals/parameters can differ by version/dialect; for untrusted inputs, explicit binding is the easier rule to verify.

### 8.2. Do not turn untrusted input into structural capabilities

Examples requiring control:

~~~java
// Attribute name passed from client, risking out-of-scope API access.
Path<?> selected = root.get(requestedField);

// SQL function name received from client is also a structural choice.
Expression<String> dynamic = cb.function(
    requestedFunction,
    String.class,
    root.get(OrderEntity_.customerName)
);
~~~

Do not assume these calls automatically lead to direct SQL injection; providers may validate or escape them. Yet they let the client control **out-of-contract structure/capabilities**. Allow only fields and functions **mapped from server-side enums**.

### 8.3. Hibernate escape hatches

Hibernate and other ORMs may expose:

- Native SQL queries;
- JPQL/HQL string queries;
- Function templates or custom SQL functions;
- Raw SQL fragments, SQL restrictions, or version-dependent extensions;
- Custom sorting or dynamic projection mechanisms.

When using these APIs, developers must review the SQL/HQL text, bound data, dynamic identifiers, and permissions. A repository class using Criteria in most methods **does not protect another method that concatenates raw SQL**.

Example of a native query that can be parameterized:

~~~java
List<?> rows = em.createNativeQuery(
        "select id from orders where tenant_id = :tenantId and status = :status"
    )
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("status", validatedStatusName)
    .getResultList();
~~~

The SQL text here is an application-defined constant; values are bound. Still, return types, column names, result mappings, and permissions must be verified for the use case.

## 9. JOINs, projections, aggregates, and pagination

The Criteria API supports building JOINs and aggregate queries. This flexibility also creates points where the application must constrain scope.

### 9.1. JOIN only permitted associations

~~~java
Join<OrderEntity, CustomerEntity> customer =
    root.join(OrderEntity_.customer);

Predicate byRegion = cb.equal(
    customer.get(CustomerEntity_.region),
    regionParam
);
~~~

This example uses an association declared on the entity and a region key from a parameter. Never let the client send a multi-level path string and blindly chain traversals across every association in the metamodel.

JOINs can alter data scope and result row counts. Verify read permissions on the joined entity's properties, prevent cross-tenant leaks, and bound JOIN count or query depth if the feature is flexible.

### 9.2. Select only permitted fields

Projections can reduce the data read from the database, but if an API takes an arbitrary column list and passes it into **multiselect()**, users can request sensitive fields. Define concrete views/DTOs per role or use case, with code-controlled mappings.

### 9.3. COUNT and pagination

A search page often needs a list query plus a COUNT query. Never casually reuse a **Root/Predicate** tied to another `CriteriaQuery`: Criteria nodes belong to the query/root they were built for. Use builders designed cleanly for each query and enforce the same authorization scope on both.

For large datasets, deep **OFFSET** values can be expensive; use keyset/cursor pagination when suitable. Client-supplied cursors also need type checks, authorization, filter-context binding, and integrity protection if carrying server-issued state.

### 9.4. Fetch joins and pagination

Using **fetch join** on a collection association alongside pagination can produce unexpected results or force the ORM to paginate in memory, depending on provider and version. This can drastically increase cost even without injection.

Test the actual SQL and row counts, avoid letting clients dictate arbitrary fetch graphs, and use an appropriate query strategy (such as paginating IDs first, then fetching needed records) when loading multiple collections.

## 10. CriteriaUpdate and CriteriaDelete: side-effect risks

The Criteria API is not limited to SELECT. **CriteriaUpdate** and **CriteriaDelete** construct bulk UPDATE/DELETE statements; without proper authorization conditions, the impact can be severe.

Example illustrating a conditional update:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaUpdate<OrderEntity> update =
    cb.createCriteriaUpdate(OrderEntity.class);

Root<OrderEntity> root = update.from(OrderEntity.class);

ParameterExpression<UUID> tenantParam =
    cb.parameter(UUID.class, "tenantId");
ParameterExpression<UUID> orderIdParam =
    cb.parameter(UUID.class, "orderId");

update.set(root.get(OrderEntity_.status), OrderStatus.CANCELLED);

update.where(cb.and(
    cb.equal(root.get(OrderEntity_.tenantId), tenantParam),
    cb.equal(root.get(OrderEntity_.id), orderIdParam),
    cb.equal(root.get(OrderEntity_.status), OrderStatus.PENDING)
));

int changed = em.createQuery(update)
    .setParameter(tenantParam, authenticatedTenantId)
    .setParameter(orderIdParam, validatedOrderId)
    .executeUpdate();
~~~

**Conditions to verify:**

- **authenticatedTenantId** comes from the verified identity, and **validatedOrderId** is bound.
- There is a **PENDING** status condition so an already finalized order cannot be arbitrarily transitioned.
- The **changed** row count must be checked against business expectations; for a single-order action, 0 or 1 is expected.
- The operation must execute within an appropriate transaction and handle concurrent updates.

**Warning about bulk operations:** Per JPA semantics, bulk updates/deletes may bypass persistence context synchronization and do not automatically trigger all lifecycle callbacks, entity-level auditing, or optimistic locking like standard managed-entity updates. When version checks, auditing, events, or complex per-entity invariants are needed, consider loading authorized entities, verifying business invariants, and updating via the appropriate mechanism.

A **CriteriaDelete** missing a WHERE clause can delete every row the DB account is permitted to delete. A syntactically valid Criteria tree does not mean the statement is reasonably scoped.

## 11. Resource and input limits

A parameterized query can still strain the database when inputs allow complex filters or overly broad ranges.

| Input/feature | Risk | Control |
| --- | --- | --- |
| pageSize | Returning too many rows | Max pageSize, `setMaxResults` |
| page/offset | Deep offset scans | Bound page, use cursors where suitable |
| ID list | Huge IN clause | Bound ID count and total bytes, batch if needed |
| Search pattern | Overly broad wildcard LIKE | Escape literals or enforce grammar and quotas |
| AND/OR filters | Deep or wide AST | Max nodes/depth, allow only valid structures |
| JOIN/fetch | Row multiplication or N+1 | Fixed JOIN patterns, test query plans |
| Date range | Scanning too much history | Bound date span, indexes |
| CriteriaUpdate/Delete | Modifying too many rows | Authorization predicates, transactions, row-count checks |
| Query timeout | Holding resources too long | ORM/DB timeouts, indexes, pool limits, quotas |

**Input validation** and **resource limits** do not replace **parameterization**. A short string can still break syntax if concatenated directly into HQL; conversely, a properly bound query can still exhaust resources if the client can build an unbounded condition tree.

## 12. Criteria API and other injection contexts

The Criteria API addresses **ORM query construction**, not a universal filter for all injection classes:

| Target | Threat | Appropriate defense |
| --- | --- | --- |
| JPQL/HQL | Concatenating input into query text | Typed queries + named parameters or Criteria + binding |
| Native SQL | Concatenating input into SQL text | Prepared statements/binding and identifier allowlists |
| NoSQL | Client passes objects with query operators | Typed schemas, build filters from server-owned structure |
| OS command | Filenames/options concatenated into shell | Shell-free APIs, argument arrays, operation allowlists |
| LDAP/XPath | Input becomes filter/expression text | Parameterized/AST APIs if available, grammar escaping, field allowlists |
| Template | Client content becomes template code | Server-owned templates, bound data, sandboxing when truly needed |
| HTML/XSS | DB strings rendered as markup | Context-aware output encoding, HTML sanitizer if rich text is allowed |
| Prompt injection | Documents/records become agent directives | Separate data from instructions, tool limits, server-side authorization |

Data retrieved from a **CriteriaQuery** can contain HTML markup, template syntax, or spoofed directives targeting an LLM. Querying safely **does not turn result contents into trusted instructions**.

## 13. Meaningful testing for the Criteria API

### 13.1. Test case matrix

| Category | Test case | Expected result |
| --- | --- | --- |
| String with apostrophe | Name **O'Reilly** | Remains a value, does not break HQL/SQL |
| Unicode | Emoji, combining marks, Vietnamese | Stored and searched per normalization/collation policy |
| LIKE wildcard | Input with **%**, **_**, **!** | Treated as literal if API does not support wildcards |
| Invalid enum sort | **sort=internalRiskScore** | Rejected before building Criteria |
| Unknown attribute | Input picks **passwordHash** or bogus name | Disallows access to out-of-contract fields |
| Invalid operator | CreatedAt with unsupported operator | Rejected by schema |
| Object instead of scalar | Customer name is a JSON object | Rejected by schema, never passed to Path expression |
| Invalid page | 0, negative, huge, or invalid null | Rejected/defaulted per contract |
| Oversized IN | Thousands of IDs | Blocked by quota before querying |
| OR group | Status PAID or PENDING | Tenant predicate applies to both branches |
| Cross-tenant | Valid ID belonging to another tenant | Does not return/update other tenant's data |
| Projection | Client requests internal fields | Never generates SELECT on unauthorized fields |
| Bulk UPDATE/DELETE | Targets out-of-tenant or wrong-state record | 0 rows changed; no unauthorized side effects |
| Saved filter | Previously saved field name/raw HQL | Revalidated, never turned into HQL/SQL text |
| Fetch join pagination | Query with collection association | Controlled row count, cost, and stability |

### 13.2. Integration testing tenant restrictions

With two tenants **A** and **B** in the test database:

1. Create an order belonging to A and an order belonging to B, with the same status and distinct fields.
2. Call the search method with tenant A's identity and a multi-branch filter.
3. Verify every returned record belongs to A, even with OR, sorting, LIKE, and pagination.
4. Attempt to update B's order ID using A's identity; verify 0 rows change.
5. Verify record B is untouched and errors do not leak tenant B data.

This tests **authorization and side effects**, which remain essential even when every value is bound.

### 13.3. Inspecting query compilation and bindings

You can enable Hibernate SQL logging in a test environment or use query observability tools to inspect generated queries. However:

- Do not verify security solely by snapshotting a SQL string, as SQL rendering can change across Hibernate versions/dialects.
- Verify that input values are handled as bindings rather than client-controlled SQL fragments.
- Do not enable parameter-value logging containing PII/secrets in production if policy forbids it.
- Test real queries against the database: results, authorization, row counts, and timeouts matter more than an apparently safe log line.

Unit tests can also verify that the **sort enum** allows no arbitrary values, the builder rejects unknown fields, and the tenant predicate is never dropped when optional conditions are absent.

### 13.4. Property-based and fuzz testing

For dynamic filters, generate inputs with varying types, huge lists, special strings, out-of-bounds timestamps, nested OR/AND trees, and unfamiliar field names. Invariants to hold:

- Every path/attribute/operator in the Criteria tree comes from a server allowlist.
- Dynamic inputs enter bound values, never concatenated HQL/SQL text.
- Tenant/owner restrictions apply to the entire predicate tree.
- Generated query trees never exceed published node/depth/cost limits.
- On invalid input or missing authorization, no out-of-scope updates/deletes occur.

## 14. Common mistakes and how to spot them in review

### "Using an ORM makes SQL injection impossible"

False. An ORM still has query strings, native SQL, raw fragments, and provider extensions. If the application concatenates input into syntax, the risk remains. Review **every path to a sink**.

### "`root.get(requestedField)` quotes column names, so no allowlist is needed"

Wrong regarding authorization and business structure. It may not cause direct SQL grammar injection, yet clients can pick sensitive fields, trigger heavy queries, or leak information via ordering/filtering. Permit only fields defined for the use case.

### "Just limiting search term length is enough"

Length limits help schemas and resources, but do not replace parameter binding. Names with apostrophes can still be valid and must be handled as data.

### "Having the tenant predicate in an AND branch is enough"

If an OR is added in the wrong spot, a branch can escape the tenant constraint. Inspect the **logical structure of the full Predicate tree** and test cross-tenant cases.

### "The query returns right data on the happy path, so it's safe"

Happy paths do not prove authorization under mutated input, nor catch raw HQL paths or nested-filter cost. Test boundaries, error paths, cross-tenant access, raw queries, and bulk side effects.

### "A parameterized query cannot leak data"

Parameterization solves the syntax boundary. It does not authenticate users, add owner constraints, or limit selectable columns. These are independent controls.

### "A saved filter from the database is trusted"

A previously saved field may be controlled by a user or partner. On reuse, revalidate structure and permissions, preventing second-order injection if a job builds HQL/raw SQL from old records.

## 15. Pull request checklist

- [ ] Inputs pass through a typed schema enforcing enums, ranges, lengths, and element limits.
- [ ] Query values pass through `ParameterExpression`/`setParameter` or an equivalent binding mechanism.
- [ ] No user input is concatenated into JPQL/HQL/native SQL/raw fragments.
- [ ] Criteria roots, paths, functions, orders, and joins use only code-owned or allowlisted structural choices.
- [ ] Static metamodel is used where appropriate to reduce property-name errors.
- [ ] Tenant/owner predicates come from the authentication context and apply to every branch.
- [ ] `AND/OR`, `NULL`, `IN`, and `LIKE` expressions match contract semantics.
- [ ] Pagination, JOIN counts, filter counts, timeouts, and query costs are bounded.
- [ ] `CriteriaUpdate`/`CriteriaDelete` include authorization/state conditions, transactions, and affected-row checks.
- [ ] All paths using raw HQL/SQL or provider-specific functions are reviewed individually.
- [ ] Data from databases, queues, or saved reports is revalidated before constructing queries.
- [ ] Integration tests prove special-character inputs stay valid, no cross-tenant leaks occur, and no unauthorized side effects happen.
- [ ] SQL/binding logs do not expose sensitive data.

## 16. Self-assessment questions

**Question 1.** Does the Criteria API completely eliminate the risk of HQL/SQL injection?

**Suggested answer:** No. The Criteria API helps express structure and use bindings; however, raw queries, dynamic attributes/functions, custom SQL fragments, and other ORM paths must still be controlled. What matters is keeping input out of query syntax.

**Question 2.** Why should you use **ParameterExpression** and **setParameter** when values come from a request?

**Suggested answer:** This mechanism explicitly marks dynamic values as parameters. The provider/driver handles data separately from SQL/HQL text, reducing the risk of data being interpreted as syntax.

**Question 3.** An API lets clients send **sortBy=internalRiskScore**, then calls **root.get(sortBy)**. Is this definitely SQL injection?

**Suggested answer:** Not necessarily direct SQL injection; the ORM may resolve the field as a defined attribute. Yet the client is choosing unauthorized structure, risking information disclosure or expensive queries. Sort enums must map to an allowed attribute set.

**Question 4.** Why can the condition **tenant=A AND status=PAID OR status=PENDING** leak data?

**Suggested answer:** Because of logical grouping, the PENDING branch can escape the tenant constraint. Tenant must be an AND condition applied across the entire OR group.

**Question 5.** A `CriteriaQuery` uses **like** with a bound value. Why can a user entering **%** still widen results?

**Suggested answer:** Parameterization prevents SQL injection, yet **%** and **_** belong to LIKE's wildcard semantics. If the API needs literal matching, escape wildcards using a declared escape character.

**Question 6.** Why do **CriteriaDelete** or **CriteriaUpdate** require stricter checks than a SELECT query?

**Suggested answer:** They cause bulk side effects. Without WHERE/tenant/authorization conditions or proper state handling, data can be modified or deleted at scale; bulk operations also differ regarding entity lifecycle and optimistic locking.

**Question 7.** A query already uses the static metamodel and `ParameterExpression`. Can tenant and field authorization checks be omitted?

**Suggested answer:** No. Type safety and binding do not replace authorization. Clients must still be blocked from accessing unauthorized records or properties.

**Question 8.** A worker reads a saved filter JSON, grabs **hqlWhere**, and concatenates it into HQL. The earlier save used a prepared statement. Is the worker safe?

**Suggested answer:** No. Previously stored data still comes from an untrusted origin; concatenating it into HQL can create second-order injection. The worker must revalidate the saved filter and build allowlisted Predicates.

## Conclusion

**The Criteria API is a structured query-building tool that helps avoid concatenating untrusted data into JPQL/HQL or SQL text.** Use `ParameterExpression` and explicit binding for values, static metamodels and enums/allowlists for properties, operators, JOINs, and sort orders; and always apply tenant/owner authorization, resource limits, and bulk-operation side-effect checks. When queries leave Criteria for raw SQL, templates, shells, HTML, or AI, continue protecting according to the target context's language and permissions.
