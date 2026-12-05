# SQL++ Parameter Binding and Controlling Dynamic Sort Fields

## Lesson Objectives

When building a data access layer with **Spring Data Couchbase**, many APIs let users **filter orders, search by status, pick date ranges, sort, and paginate**. This access path typically uses **SQL++** (formerly N1QL), executed through `CouchbaseRepository`, `CouchbaseTemplate`, or `com.couchbase.client.java.Cluster.query(...)`. A query string concatenated directly from HTTP parameters can allow callers to alter the meaning of the statement, bypass filter predicates, or consume excessive resources.

This lesson in the **Security** chapter of the `SPRING_DATA_COUCHBASE` module focuses on two related decisions that **cannot replace each other**:

1. **Parameter binding** for **values** such as `status`, `tenantId`, start/end dates, ID lists, and `LIMIT`/`OFFSET`.
2. **Query structure allowlisting** for **sort fields, sort direction, collection names, and SQL++ expressions**: a user-supplied string cannot be treated as a safe identifier merely by placing it in `QueryOptions.parameters(...)`.

After this lesson, you will be able to:

- Distinguish **SQL++ injection**, filter logic bugs, and heavy-query resource abuse.
- Use Couchbase Java SDK 3.x **named** and **positional parameters**; keep the query statement constant and data separate.
- Write `@Query` with `$1` or `@Param` in Spring Data Couchbase without confusing them with string interpolation or SpEL.
- Build a safe dynamic sorting API via an `enum`/field mapping → **fixed SQL++ expression**, validating `ASC`/`DESC` and multi-column sorting.
- Pass `Sort`/`Pageable` to repositories **after** translating client parameters into an allowed set of fields.
- Bound `LIMIT`, `OFFSET`, number of sort fields, query cost, and tenant guards; choose pagination with deterministic ordering.
- Write positive/negative tests that catch injection in both values and structure, not merely tests showing a query "runs".
- Layer **collection-scoped RBAC**, `readonly(true)`, indexes, and redacted logging as independent defenses.

> **Context:** Examples use bucket `training`, scope `commerce`, collection `orders` on Couchbase Server supporting scopes/collections, with compatible Spring Boot and Java SDK versions. All documents are synthetic data. Guidance on Query Select roles, indexes, and execution behavior depends on edition/plan; Community Edition has a restricted RBAC set. This content teaches **defensive query authoring** in applications, not system exploitation.

## 1. Why Binding Values Alone Is Not Enough

Imagine this endpoint:

```text
GET /orders?status=NEW&sort=createdAt&direction=DESC&page=0&size=20
```

The application intends to execute:

```sql
SELECT META(o).id AS documentId, o.status, o.createdAt, o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW"
ORDER BY o.createdAt DESC, META(o).id ASC
LIMIT 20 OFFSET 0;
```

Only part of that query is **input data**; the rest is **statement structure**:

| Component | Example | Bindable as Parameter? | Right Approach |
| --- | --- | --- | --- |
| Filter value | `NEW` | **Yes** | `WHERE o.status = $status` |
| Value range | `startAt`, `endAt` | **Yes** | `>= $from`, `< $to` plus type validation |
| Status list | `["NEW","PAID"]` | **Yes**, as JSON array | `o.status IN $statuses` |
| Document key | `order::demo-1001` | **Yes** | `USE KEYS $id` |
| Limit and offset | `20`, `0` | **Yes**, where syntax permits; use integers | `LIMIT $limit OFFSET $offset` |
| Sort field/expression | `createdAt`, `total` | **Do not use placeholders to swap identifiers directly** | Allowlist client key → fixed SQL++ expression |
| Sort direction | `ASC`, `DESC` | **No** as keyword | Pick fixed token after validation/enum |
| Bucket/scope/collection name | `training.commerce.orders` | **No** as keyspace name in `FROM` | Identifier determined by trusted config and allowlist |
| Index/query hint | `USE INDEX` | Never accept raw text from requests | Static reviewed config/SQL template |

```mermaid
flowchart LR
    REQ["HTTP request: status, sort, size"]
    VALID["Validate types, bounds, allowlist"]
    VALUE["Values -> QueryOptions.parameters"]
    STRUCT["Sort key -> fixed SQL++ expression"]
    SQL["SQL++ template + separate parameters"]
    SDK["Java SDK -> Query Service"]
    RBAC["Query Select on orders only"]
    REQ --> VALID
    VALID --> VALUE --> SQL
    VALID --> STRUCT --> SQL
    SQL --> SDK --> RBAC
```

**Data/structure boundary principle:** All request-derived values go into **value positions** of a parameterized query; every fragment assembled into SQL++ syntax must come from **developer-owned constant strings**. Even if a caller sends a string resembling a valid field name or keyword, **never concatenate it verbatim into SQL++**.

Source: [Couchbase Java SDK — Parameterized Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html), [SQL++ Query Concepts](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/queriesandresults.html), [ORDER BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html).

## 2. What Does SQL++ Injection Look Like?

**Code pattern to avoid:** a developer concatenates status from a request into SQL++:

```java
// DO NOT DO THIS: anti-pattern illustration, never use in applications.
String statusFromHttp = request.getParameter("status");

String sql = "SELECT META(o).id AS documentId, o.status " +
    "FROM `training`.`commerce`.`orders` AS o " +
    "WHERE o.status = '" + statusFromHttp + "'";

cluster.query(sql);
```

If the input string contains quotes and SQL++ syntax, it stops being the **value of status**; part of the input can be parsed as **SQL++ operators or expressions**. Depending on query structure and account permissions, filter predicates can be altered or the query can fail unexpectedly. This is a **SQL++ injection** vulnerability class.

The following "fixes" are **insufficient**:

- Replacing `'` with `''` or writing custom backslash escaping. Escaping rules vary across contexts, JSON strings, identifiers, and versions.
- Using `String.format`, template strings, concatenation, or text blocks to assemble input into queries. They **only change Java syntax**, not parameter binding.
- Applying an "alphanumeric only" regex to every value. Status codes are `NEW`, yet customer names, dates, or IDs may need other characters; over-blocking still does not create parameter binding.
- Suppressing parser errors or retrying as Admin. Does not prevent injection and widens blast radius.
- Adding only `QueryOptions.readonly(true)`. Readonly restricts query side effects yet does not prevent a filter predicate from being altered to read unintended data.

**Distinguish two risks:** SQL++ injection can alter statement semantics. Even properly parameterized queries can suffer **resource abuse**—for instance, a caller requesting millions of rows, an overly broad `LIKE`, unindexed sorting, or huge offsets. Thus this lesson combines **binding + allowlisting + cost limits + RBAC**.

## 3. Couchbase Java SDK: Named Parameters

Java SDK 3.x supports `QueryOptions.parameters(JsonObject)` with **named placeholders** prefixed by `$` in SQL++.

### 3.1. Complete Example for Searching Orders

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;

import java.util.List;

public final class OrderQueries {

    private static final String BY_STATUS = """
        SELECT META(o).id AS documentId, o.status, o.createdAt, o.total
        FROM `training`.`commerce`.`orders` AS o
        WHERE o.status = $status
        ORDER BY o.createdAt DESC, META(o).id ASC
        LIMIT $limit
        """;

    private final Cluster cluster;

    public OrderQueries(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> byStatus(String status, int limit) {
        if (status == null || status.isBlank()) {
            throw new IllegalArgumentException("status is required");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        JsonObject values = JsonObject.create()
            .put("status", status)
            .put("limit", limit);

        QueryResult result = cluster.query(
            BY_STATUS,
            QueryOptions.queryOptions()
                .parameters(values)
                .readonly(true)
        );
        return result.rowsAsObject();
    }
}
```

**Key observation:** SQL++ contains `$status` and `$limit`, while the Java `JsonObject` uses keys `"status"` and `"limit"` **without the `$`**. The query statement is a constant; the SDK sends JSON values **separately** from the statement, so the Query Service never parses `status` contents as query syntax.

In a Spring Boot project, constructor-inject the framework-managed `Cluster` rather than calling `Cluster.connect(...)` per request. This example hardcodes lab bucket `training`. For staging/prod, the bucket name must come from **trusted deployment configuration**, never from an HTTP query parameter.

**Data dependency:** the example sorts by `createdAt`; documents must carry this field with a consistent type (such as normalized ISO-8601 UTC). If existing seed data lacks `createdAt`, the query may still execute yet produce unexpected sort ordering. Exercises can add the field to **test fixtures** without altering production data.

### 3.2. Binding Multiple Values, JSON Arrays, and Ranges

Snippet inside a method with `cluster` available:

```java
var params = JsonObject.create()
    .put("statuses",
        com.couchbase.client.java.json.JsonArray.from("NEW", "PAID"))
    .put("minTotal", 100000)
    .put("maxTotal", 500000);

var result = cluster.query("""
    SELECT META(o).id AS documentId, o.status, o.total
    FROM `training`.`commerce`.`orders` AS o
    WHERE o.status IN $statuses
      AND o.total >= $minTotal
      AND o.total < $maxTotal
    ORDER BY o.total ASC, META(o).id ASC
    LIMIT 50
    """, QueryOptions.queryOptions()
        .parameters(params)
        .readonly(true));
```

**Semantic validation before binding:** `minTotal`/`maxTotal` must be numbers with `minTotal <= maxTotal`, and `statuses` must be bounded in size and contain only allowed statuses. Parameterized queries protect syntax, **not business-level value validity**.

### 3.3. Never Concatenate Keyspace Names Even When Values Are Bound

**Wrong:**

```java
// Never take a raw keyspace from HTTP user input.
String fromHttp = request.getParameter("collection");
String sql = "SELECT o.* FROM " + fromHttp + " AS o WHERE o.status = $s";
```

**Architecturally right:** The application identity holds permissions on a specific keyspace. If a system genuinely selects among multiple keyspaces, use a **reviewed enum/mapping** from public names to **canonical identifiers** in configuration; callers only choose a valid enum. **Never** wrap arbitrary user input in backticks and call it safe.

Source: [Couchbase Java SDK — SQL++ Query and Parameters](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html).

## 4. Positional Parameters, Binding, and Syntax Limits

Alongside named parameters, the Java SDK supports `QueryOptions.parameters(JsonArray)` with `?` (or `$1`, `$2` depending on syntax). Example:

```java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.query.QueryOptions;

var result = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `training`.`commerce`.`orders` AS o " +
    "WHERE o.status = ? AND o.total >= ? LIMIT ?",
    QueryOptions.queryOptions()
        .parameters(JsonArray.from("NEW", 100000, 25))
        .readonly(true)
);
```

**Do not mix up ordering:** `JsonArray` supplies `status`, `minTotal`, and `limit` in order. Adding a predicate earlier in the query without updating the array alters filter semantics (though it is **not injection**). For complex queries, named parameters are easier to review.

| SQL++ Fragment | Valid Binding | Notes |
| --- | --- | --- |
| `WHERE o.status = $status` | `JsonObject.put("status", "NEW")` | Value kept separate. |
| `WHERE META(o).id = $id` | `put("id", "order::demo-1001")` | Document ID data. |
| `USE KEYS $id` | `put("id", docId)` | Still enforces permissions on actual collection. |
| `LIMIT $limit OFFSET $offset` | `put("limit", 20).put("offset", 0)` | Bind integers and enforce bounds in app. |
| `ORDER BY $field` | **Do not use to swap identifiers dynamically** | `$field` evaluates as a value/expression; neither safe nor "sort by named field". |
| `ORDER BY o.total $direction` | **No** for `ASC`/`DESC` keywords | Pick one of the two fixed tokens from an enum. |
| `FROM $keyspace` | **No** for replacing keyspace identifiers | Use static/allowlisted keyspace names. |
| `USE INDEX $index` | **No** as an index identifier | DDL/hints belong in reviewed structure. |

Not every SQL++ syntactic position accepts a parameter; invalid positions throw `PlanningFailureException`. **Never work around a failing placeholder by concatenating raw input into SQL++**; that signals you must switch to allowlisting/templates.

### 4.1. Query Parameters Are Not String Escaping

In:

```sql
WHERE o.status = $status
```

If `status` contains `'`, `--`, `;`, or SQL++ tokens, the SDK still transmits a **JSON string value**. The Query Service compares that literal value against the `status` field. It may return 0 rows, yet the input is **never spliced into the statement for syntax parsing**.

Do not try to "sanitize" by stripping every special character from status; the proper approach is **domain validation** (e.g. enum `NEW/PAID/CANCELLED`) **plus parameter binding**. For names or addresses allowing broad Unicode, validate semantics/length and bind rather than writing a manual escape parser.

### 4.2. `LIKE` and Wildcards Are Another Layer

A bound `LIKE $pattern` filter is safe from injection, yet pattern characters like `%` and `_` retain **wildcard semantics** in SQL++. If a caller only intends a **literal** substring search, the app must define wildcard escaping using `LIKE ... ESCAPE` for your Server version or choose another lookup style. If wildcard searches are permitted, cap length/rate/indexes to avoid expensive scans. **Binding does not disable wildcard semantics.**

## 5. Why `ORDER BY $field` Is Not Dynamic Field Sorting

SQL++ allows `ORDER BY` on an **expression**, which may be a field name, calculation, or defined alias. The query:

```sql
SELECT META(o).id AS id, o.total
FROM `training`.`commerce`.`orders` AS o
ORDER BY $sortField;
```

with `sortField = "total"` **does not turn `"total"` into attribute `o.total`**. It is evaluated as a **constant expression value**. When every document sorts by the exact same constant, relative ordering remains indeterminate; it is **not** equivalent to `ORDER BY o.total`. Likewise, `$direction` is not a valid syntactic slot for `ASC` or `DESC`.

While SQL++ can express **dynamic field access** via certain expressions, letting callers pick arbitrary paths or expressions still risks data leakage, index bypass, and runaway cost. In public APIs, a **field allowlist** provides a far clearer security and performance contract.

### 5.1. Dynamic Sort Anti-Patterns

```java
// DO NOT DO THIS: sortColumn and direction come from the HTTP request.
String sql = "SELECT o.* FROM `training`.`commerce`.`orders` AS o "
    + "ORDER BY o." + sortColumn + " " + direction;
```

Failure modes:

- A sort key containing spaces, parentheses, commas, or SQL++ expressions can alter the intended structure.
- An existing yet **unapproved field** (such as `customer.ssn`, confidential data, or large arrays) can be sorted on.
- A dynamically computed sort expression can bypass indexes and spike CPU/memory, causing logical DoS.
- An arbitrary `direction` can inject clauses or expressions beyond `ASC`/`DESC`.
- Unbounded multiple sort keys can produce unpredictable, costly queries.

**Do not "fix" this by wrapping user-supplied `sortColumn` in backticks.** Identifier quoting handles syntax for some valid names, yet does not decide whether a field is **approved for public exposure** or backed by indexes/performance budgets. The right fix is **mapping public keys → static expressions**.

## 6. Java SDK: Safe Dynamic `ORDER BY` via Enum and Allowlist

This example lets clients select among exactly three sort keys: `createdAt`, `total`, and `status`. Each maps to a **fixed SQL++ fragment**; sort direction is strictly `ASC` or `DESC`. A mandatory `tenantId` predicate is always bound from verified context, never taken from user query parameters.

### 6.1. Complete Java Code

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;

import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class SafeOrderSearch {

    // Only developers may change this enum under code review.
    enum SortField {
        CREATED_AT("o.createdAt"),
        TOTAL("o.total"),
        STATUS("o.status");

        final String sqlExpression;

        SortField(String sqlExpression) {
            this.sqlExpression = sqlExpression;
        }

        static SortField fromPublicName(String publicName) {
            if (publicName == null) {
                throw new IllegalArgumentException("Sort field is required");
            }
            return switch (publicName) {
                case "createdAt" -> CREATED_AT;
                case "total" -> TOTAL;
                case "status" -> STATUS;
                default -> throw new IllegalArgumentException(
                    "Unsupported sort field");
            };
        }
    }

    enum Direction {
        ASC, DESC;

        static Direction fromPublicName(String value) {
            if (value == null) {
                throw new IllegalArgumentException("Direction is required");
            }
            return switch (value.toUpperCase(Locale.ROOT)) {
                case "ASC" -> ASC;
                case "DESC" -> DESC;
                default -> throw new IllegalArgumentException(
                    "Unsupported sort direction");
            };
        }
    }

    private static final Set<String> ALLOWED_STATUSES =
        Set.of("NEW", "PAID", "CANCELLED");

    private final Cluster cluster;

    public SafeOrderSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> list(
            String verifiedTenantId,
            String status,
            String publicSortKey,
            String publicDirection,
            int page,
            int size) {

        // verifiedTenantId is determined by the authentication/authorization layer.
        if (verifiedTenantId == null || verifiedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant identity");
        }
        if (status == null || !ALLOWED_STATUSES.contains(status)) {
            throw new IllegalArgumentException("Unsupported order status");
        }
        if (size < 1 || size > 100 || page < 0) {
            throw new IllegalArgumentException("Invalid page or size");
        }

        long offset = (long) page * size;
        if (offset > 10_000) {
            throw new IllegalArgumentException("Offset exceeds API policy");
        }

        SortField field = SortField.fromPublicName(publicSortKey);
        Direction direction = Direction.fromPublicName(publicDirection);

        // Concatenate only fragments produced from internal enums.
        String sql = "SELECT META(o).id AS documentId, " +
            "o.tenantId, o.status, o.createdAt, o.total " +
            "FROM `training`.`commerce`.`orders` AS o " +
            "WHERE o.tenantId = $tenantId AND o.status = $status " +
            "ORDER BY " + field.sqlExpression + " " + direction.name() +
            ", META(o).id ASC LIMIT $limit OFFSET $offset";

        JsonObject params = JsonObject.create()
            .put("tenantId", verifiedTenantId)
            .put("status", status)
            .put("limit", size)
            .put("offset", offset);

        return cluster.query(
            sql,
            QueryOptions.queryOptions()
                .parameters(params)
                .readonly(true)
        ).rowsAsObject();
    }
}
```

**Security decisions explained:**

1. `SortField.fromPublicName` permits **exactly three choices**; any input with dots, spaces, expressions, keywords, or unreviewed fields is rejected before querying.
2. `Direction` allows only `ASC` and `DESC`. `direction.name()` cannot carry arbitrary client fragments.
3. `WHERE o.tenantId = $tenantId` uses the **tenant identity from the server-side auth context**, never trusting client-supplied `tenantId`.
4. `status`, `tenantId`, `LIMIT`, and `OFFSET` are all **values**, bound via `JsonObject`.
5. `size <= 100` and `offset <= 10000` block oversized requests. These thresholds are **illustrative policies** to tune against real SLAs, indexes, and monitoring.
6. `META(o).id ASC` provides a **deterministic tie-breaker** when multiple documents share the same total/createdAt/status.
7. `readonly(true)` signals to the SDK and Query Service that this is a read-only query; the user still needs Query Select on the collection and should hold no admin or SQL++ mutation roles if unused.

**Compatibility:** This example uses Java 17+ (switch expressions) and Couchbase Java SDK 3.x. It assumes **test documents contain `tenantId`, `createdAt`, `total`, and `status`** with matching types. If an initial training dataset has only four sample documents missing `tenantId`/`createdAt`, **seed dedicated fixtures for this lesson** or adjust the test model carefully—never drop the tenant filter in production just to "get rows".

### 6.2. What Happens When a Caller Sends an Invalid Sort?

| Input `publicSortKey` | Input `direction` | Outcome |
| --- | --- | --- |
| `createdAt` | `DESC` | `ORDER BY o.createdAt DESC, META(o).id ASC` |
| `total` | `asc` | `ORDER BY o.total ASC, META(o).id ASC` |
| `status` | `ASC` | `ORDER BY o.status ASC, META(o).id ASC` |
| `customer.ssn` | `ASC` | **Rejected**: field not allowlisted. |
| `total, o.status` | `DESC` | **Rejected**: not a valid public sort key. |
| `total DESC` | `ASC` | **Rejected**: not a valid sort key. |
| `total` | `DESC NULLS LAST` | **Rejected**: direction not in enum. |
| `createdAt` | empty/null value | **Rejected**, or apply documented server-side default prior to calling. |

In a REST API, return **HTTP 400** with a generic message such as "Unsupported sort field/direction". Never echo raw offending strings into uncontrolled logs or return full SQL++ statements or stack traces to callers.

### 6.3. When Multiple Sort Keys Are Needed

Design a contract such as:

```text
sort=createdAt:desc,total:asc
```

At the controller/service layer:

- Parse into a list of at most **2** (or a small product-defined limit).
- Reject any key outside the allowlist and any direction other than `ASC/DESC`.
- Reject duplicate keys or missing directions if required by API rules; prevent huge sort lists.
- Map each item to a **fixed SQL++ expression**, join fragments from the enum, and append `META(o).id ASC` as the final tie-breaker if absent.
- Bound result size, request rate, and timeouts; indexes only support a subset of common sort orders.

**Never** write `String.join(",", request.getParameter("sort"))`; binding `WHERE` values properly does not protect an `ORDER BY` built from raw strings.

### 6.4. Sorting by JSON Paths and Complex Expressions

If business logic needs `customer.name` or `LOWER(customer.name)`, introduce a **public alias** like `customerName` and map it to a code-reviewed SQL++ expression. Allow this only if the data is **safe to expose** and query/index costs are verified; never expose arbitrary JSON paths `a.b.c`, array paths, or function names from clients. Sorting across inconsistent field types can yield surprising orders; check `NULLS FIRST/LAST` in SQL++ docs.

## 7. Spring Data Couchbase: Repositories, `@Query`, `Sort`, and `Pageable`

Spring Data generates queries from method names or `@Query` annotations. **The framework does not relieve you from validating public parameters.** Filter values can be bound safely, yet a client-constructed `Sort` still represents a **structural choice**—restrict fields and directions before passing it to repositories.

### 7.1. Entity Mapped to the Right Collection

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class Order {
    @Id
    private String id;
    private String tenantId;
    private String status;
    private String createdAt;
    private long total;

    public Order() {}

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getCreatedAt() { return createdAt; }
    public long getTotal() { return total; }
}
```

Here `@Scope` and `@Collection` direct default access to `commerce.orders`. `spring.data.couchbase.bucket-name` must point to the provisioned bucket. **Mapping annotations are not RBAC**; the application's Couchbase identity still needs actual permissions.

### 7.2. Repository Methods and Value Binding

```java
package com.example.orders;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends CouchbaseRepository<Order, String> {

    // Derived query: Spring Data builds SQL++ from the method name and binds status.
    List<Order> findByStatus(String status, Sort sort);

    Page<Order> findByStatus(String status, Pageable pageable);

    // Inline query: $status is a value placeholder.
    // The SpEL below pulls SELECT/FROM and type metadata managed by Spring Data.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
           "AND status = $status")
    List<Order> findByStatusInline(
        @Param("status") String status, Sort sort);
}
```

**Why `#{#n1ql.selectEntity}` and `#{#n1ql.filter}`?** Spring Data Couchbase stores entity type metadata (`_class`) and filters on it so only documents of that entity class are returned. If manually inserted documents omit that metadata, inline queries can return empty results despite matching `status`. Do not strip the filter just to get rows without understanding the mapping model; use repository-saved fixtures or an explicit model.

**Important note on the two syntaxes:**

| Syntax | Role |
| --- | --- |
| `$status` or `$1` in `@Query` | SQL++ parameter; value bound from method parameter. |
| `@Param("status")` | Maps Java parameter name to named placeholder. |
| `#{#n1ql.selectEntity}` | Spring Data SpEL generating SELECT/FROM for the mapped entity. |
| `#{#n1ql.filter}` | Spring Data SpEL filtering entity type metadata. |
| `#{[0]}` or arbitrary SpEL text insertion | Can build **SQL++ structure**; if fed un-allowlisted HTTP fields/expressions, creates injection risk. |

In `@Query`, consistently pick **named placeholders** or **positional placeholders**; **never mix** both in one query. Positional equivalent:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND status = $1")
List<Order> findWithPositionalStatus(String status);
```

`$1` in a Spring Data inline query refers to the first method parameter per framework mapping rules. **Never** replace it with string concatenation or SpEL text injection to handle special characters.

### 7.3. Building a Safe `Sort` from Client Input

Place input-to-entity-property translation at the **service/controller boundary**:

```java
package com.example.orders;

import org.springframework.data.domain.Sort;
import java.util.Locale;

public final class SafeRepositorySort {
    private SafeRepositorySort() {}

    public static Sort fromClient(
            String publicField, String publicDirection) {
        if (publicField == null || publicDirection == null) {
            throw new IllegalArgumentException("Sort is required");
        }

        // Values below are entity property names, not raw SQL++.
        String property = switch (publicField) {
            case "createdAt" -> "createdAt";
            case "total" -> "total";
            case "status" -> "status";
            default -> throw new IllegalArgumentException("Unsupported sort");
        };

        Sort.Direction direction = switch (
                publicDirection.toUpperCase(Locale.ROOT)) {
            case "ASC" -> Sort.Direction.ASC;
            case "DESC" -> Sort.Direction.DESC;
            default -> throw new IllegalArgumentException(
                "Unsupported sort direction");
        };

        return Sort.by(new Sort.Order(direction, property));
    }
}
```

Usage:

```java
Sort safeSort = SafeRepositorySort.fromClient(
    requestedField, requestedDirection);

List<Order> orders = repository.findByStatus("NEW", safeSort);
```

**Do not write `Sort.by(request.getParameter("sort"))` and assume a `Sort` instance acts as an allowlist.** `Sort` represents a property to sort by; it does not know which fields your API permits callers to choose. The framework may apply its own formatting rules, yet business security and cost limits still belong in boundary code.

When an entity uses `@Field` to rename a document property, the **public API name**, **entity property**, and **SQL++ field** can all differ. Maintain tested mappings: never blindly concatenate `o.` + entity property name into custom queries without verifying the stored field name.

### 7.4. Create `Pageable` Only After Bounding Sizes

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;

int page = requestedPage;
int size = requestedSize;

if (page < 0 || page > 200 || size < 1 || size > 50) {
    throw new IllegalArgumentException("Invalid paging request");
}

var pageable = PageRequest.of(
    page, size,
    SafeRepositorySort.fromClient(requestedField, requestedDirection)
);
Page<Order> result = repository.findByStatus("NEW", pageable);
```

**Pagination correctness:** `Page` may run an extra **COUNT query**, adding load on large collections. `Slice` or keyset pagination can fit better when the UI only needs a "Next" button. Huge `OFFSET` values are expensive even when inputs are bound and free of SQL++ injection.

Specifically, when **`@Query` uses `Pageable` or `Sort`**, avoid hardcoding `ORDER BY`/`LIMIT`/`OFFSET` inside inline SQL++ and letting Spring Data append them again; Spring Data Couchbase docs warn that doing so can produce malformed queries. Either let the framework append paging/sorting from a validated `Pageable`, or use a **custom SDK query template** like Section 6 when exact SQL++ control is needed.

**Deterministic ordering:** For pagination, ordering solely by `createdAt` when many documents share timestamps can duplicate or skip rows across separate page requests. For stable paging, add a **unique, mapped, allowed attribute** as a secondary sort, or use custom SQL++ with `META(o).id` as tie-breaker. Do not assume Spring Data `Sort.by("id")` always maps to `META().id` without checking the generated query for your version.

Source: [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html), [Query Methods / Sort / Pageable](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html), [@Query API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Query.html).

## 8. Protecting Tenant Boundaries and Data Access Permissions

**Parameter binding protects syntax; it does not verify which documents an end user may view.** If collection `orders` holds multiple organizations' data, `tenantId` is a **mandatory server-determined predicate**.

### 8.1. Never Trust `tenantId` from a Query Parameter

**Wrong:**

```text
GET /orders?tenantId=tenant-other&status=NEW
```

If the backend feeds `request.getParameter("tenantId")` straight into the filter, the SQL++ query is safely bound yet can still read **another tenant's** data due to broken business authorization. Binding **cannot stop** a syntactically valid but unauthorized value.

**Right:** The backend authenticates the caller, derives tenant/organization scope from verified identity/claims or server access policy, checks business membership, and binds that tenant:

```java
// verifiedTenantId has been verified by the authentication/authorization layer;
// never take it directly from @RequestParam.
var params = JsonObject.create()
    .put("tenantId", verifiedTenantId)
    .put("status", requestedStatus);

var rows = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `training`.`commerce`.`orders` AS o " +
    "WHERE o.tenantId = $tenantId AND o.status = $status " +
    "ORDER BY META(o).id ASC LIMIT 50",
    QueryOptions.queryOptions()
        .parameters(params)
        .readonly(true)
).rowsAsObject();
```

Never put `tenantId` only on the frontend and trust clients to send their own ID. Every other path—KV `getById`, `CouchbaseTemplate`, `@Query`, reactive operations, and admin/reporting APIs—must also enforce **tenant ownership policies**. Protecting search queries while leaving KV `findById` unchecked still leaks data.

### 8.2. Couchbase RBAC Is Not Row-Level Access Control

`Query Select` on collection `orders` authorizes queries across that entire collection—it **does not restrict documents to a given `tenantId`**. If strong organizational isolation is required, consider separate buckets/scopes/collections and dedicated accounts depending on requirements and cost. Either way, API code must enforce owner/tenant checks because endpoints mix KV and SQL++ paths.

### 8.3. Multi-Collection Queries and Dynamic Keyspaces

`JOIN`, `UNNEST`, subqueries, or CTEs can widen the access surface. The app user needs matching roles on **every referenced keyspace**; never grant cluster-wide Query Select just to fix one query. If an endpoint selects among resource types, use **separate routes/methods** or an **enum mapped to approved keyspaces**, never arbitrary `FROM` text.

For scope-level queries, the Java SDK offers `scope.query(...)` to avoid concatenating full bucket/scope/collection names from input:

```java
var scope = cluster.bucket("training").scope("commerce");
var rows = scope.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `orders` AS o WHERE o.status = $status LIMIT 20",
    QueryOptions.queryOptions()
        .parameters(JsonObject.create().put("status", "NEW"))
        .readonly(true)
).rowsAsObject();
```

Here, `training`, `commerce`, and `orders` are developer-deployed/trusted identifiers, **not request parameters**.

## 9. Pagination and Stable Sort Criteria

### 9.1. `LIMIT`/`OFFSET` Are Values Yet Still Need Policies

```sql
SELECT META(o).id AS id, o.status, o.createdAt
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = $status
ORDER BY o.createdAt DESC, META(o).id ASC
LIMIT $limit OFFSET $offset;
```

The `limit` and `offset` placeholders are bound as **JSON numbers**, not strings `"20"` or `"-1"`. The app must enforce `limit >= 1`, `offset >= 0`, and upper bounds on both. If a caller sends huge `page * size` or out-of-range values, **reject before querying**. Example caps like `size <= 100` and `offset <= 10000` are application policies, not Couchbase defaults.

**Non-deterministic order without `ORDER BY`:** The Query Service may return rows in varying order across runs. When multiple documents share sort values, add a **unique tie-breaker** like `META(o).id ASC` for total ordering per query. Even so, if documents are inserted, deleted, or updated between page requests, `OFFSET` can still observe duplicates or skipped items as the result set shifts.

### 9.2. Keyset/Seek Pagination for Large Datasets

For the fixed order `createdAt DESC, META(o).id ASC`, a **server-verified cursor** can store the last `createdAt` and last document ID. Next-page query:

```sql
SELECT META(o).id AS documentId, o.createdAt, o.status
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
  AND (
    o.createdAt < $lastCreatedAt
    OR (o.createdAt = $lastCreatedAt
        AND META(o).id > $lastDocumentId)
  )
ORDER BY o.createdAt DESC, META(o).id ASC
LIMIT $limit;
```

**Predicate caution:** `createdAt` must use a consistent comparable type/format and exist on every paginated document. A cursor is **never a raw SQL++ fragment**; it carries only validated, bound **values**. Do not let users tamper with tenant/status/sort inside the cursor to jump into other data. Sign or encrypt cursor tokens as fits your threat model, including tenant, filters, sort, expiry/version, and validation.

For different orders (`ASC`, `total`, `status`), the seek predicate **must match that exact sort order**. Never reuse the formula above for arbitrary sort choices. That is why many APIs support a **small set of well-defined sort contracts** rather than arbitrary client-supplied `ORDER BY`.

**Limitation:** Seek pagination is generally more efficient than deep offsets given a matching index, yet does not provide an immutable snapshot when data mutates mid-scroll. Systems requiring strict multi-page consistency need snapshot/versioning strategies rather than merely replacing `OFFSET`.

## 10. Safe Query Binding Must Pair with Indexes and Performance Budgets

SQL++ injection is a **syntax and privilege** risk; an injection-free query can still cause **CPU/RAM/I/O exhaustion** if clients can choose overly broad filters, many sort expressions, or huge offsets. A well-designed allowlist should mirror fields **backed by indexes and performance SLAs**.

### 10.1. Example Index for a Common Sort Contract

For "filter orders by tenant and status, newest first":

```sql
-- Run only using an authorized migration/provisioning account.
CREATE INDEX idx_orders_tenant_status_created_desc
ON `training`.`commerce`.`orders`
    (tenantId, status, createdAt DESC);
```

This is a **provisioning** command, not something `orders-api` runs at startup. Once the index is online, inspect the plan:

```sql
EXPLAIN
SELECT META(o).id AS documentId,
       o.tenantId, o.status, o.createdAt, o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = "tenant-a"
  AND o.status = "NEW"
ORDER BY o.createdAt DESC, META(o).id ASC
LIMIT 20;
```

**Evaluating `EXPLAIN` and real latency:** Having an index on `createdAt DESC` does not guarantee every plan eliminates sorting, especially with `META(o).id ASC`, different projections, or non-covering indexes. Sorting by `total` may require a separate index, or the API may allow it only when expected row counts are bounded small enough.

Do not blindly create dozens of indexes for every sort permutation—indexes consume RAM/disk, slow writes, and complicate operations. Product/API and DBAs should pick **only truly needed sort choices**, backed by performance tests and budgets.

### 10.2. Multi-Layer Workload Limits

| Layer | Control | Purpose |
| --- | --- | --- |
| HTTP/API | Max URL/query length, rate limits, tenant quotas, authentication | Prevent request spam and oversized inputs. |
| Validation | Field/direction enums, max sort terms, page/size/list/`LIKE` caps | Block arbitrary or overly broad predicates/`ORDER BY`. |
| Query design | Mandatory tenant filter, minimal projections, matching indexes | Avoid reading or dumping unnecessary sensitive data. |
| Java SDK | `readonly(true)`, sensible timeouts, parameter binding | Prevent accidental writes and bound latency. |
| Couchbase RBAC | Query Select on target collection only; no Query DML/index DDL | Contain impact if an endpoint is abused. |
| Operations | Slow-query monitoring, plan reviews, cluster quotas, alerts | Detect abuse and regressions. |

**`readonly(true)` is defense-in-depth, not a replacement for RBAC.** It instructs the Query Service to forbid mutations within that query, yet does not alter `WHERE` conditions, restrict sort fields, or limit reads for a user holding Query Select.

**Prepared queries do not prevent SQL++ injection:** `adhoc(false)` lets the SDK/Server reuse prepared plans, yet a query built unsafely from raw input remains unsafe. Once binding and allowlisting are sound, prepared plan caching is a **performance optimization** to benchmark per query pattern and Server version, not an authorization layer.

### 10.3. Scan Consistency and Newly Written Data

Secondary indexes update asynchronously. Immediately after a KV mutation, a SQL++ query using default `NOT_BOUNDED` scan consistency may not yet see the new document. When business logic requires read-your-own-write, the Java SDK provides:

```java
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
    "SELECT META(o).id AS id FROM `training`.`commerce`.`orders` AS o " +
    "WHERE o.status = $status LIMIT 20",
    QueryOptions.queryOptions()
        .parameters(JsonObject.create().put("status", "NEW"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .readonly(true));
```

`REQUEST_PLUS` waits for indexes to catch up, increasing latency. Do not enable it globally without benchmarking, and never replace consistency with hardcoded `Thread.sleep`. **A query not yet seeing new data does not mean parameter binding failed.** Missing `_class` metadata on manually seeded documents can also make Spring Data repository queries return empty while raw SQL++ returns rows.

### 10.4. Server Version Limits and Sequential Scan Permissions

Couchbase Server 7.6+ supports certain queries without secondary indexes via sequential scans when conditions and roles permit. That is not a shortcut to omit GSIs in production. Distinguish:

- **Security:** User needs appropriate Query Select and may need sequential-scan privileges depending on Server/roles.
- **Correctness:** Queries may run without an online index, yet ordering/limits still need verification.
- **Performance:** Full-collection scans are costly when endpoints are called frequently or sort unindexed fields.

Do not grant scan/index/admin roles to runtime merely to make arbitrary dynamic `ORDER BY` queries run.

Source: [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html), [ORDER BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html), [Java SDK — Query Options](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html).

## 11. Security Testing: Check Both Structure and Data

### 11.1. Input Test Matrix

| Test | Input | Expected |
| --- | --- | --- |
| V1 | `status = "NEW"` | Bound cleanly; returns rows with status NEW. |
| V2 | Status with quotes or SQL++ tokens | If disallowed by domain, **400**; if free-form string allowed, treated strictly as a **value** without changing query structure. |
| V3 | `statuses` as small valid JSON array | Bound as array; filters exact status set. |
| S1 | `sort = "total"`, `direction = "DESC"` | Query uses `o.total DESC` from enum, no raw concatenation. |
| S2 | `sort = "customer.ssn"` | **Reject**: not in allowlist. |
| S3 | `sort = "total, o.status"` | **Reject**: multiple fragments rejected by parser/allowlist. |
| S4 | `direction = "DESC NULLS FIRST"` | **Reject**: not in direction enum. |
| P1 | `size = 0` or `size = 100000` | **Reject** per policy. |
| P2 | `page < 0` or offset over cap | **Reject** before issuing query. |
| A1 | Client tampers with `tenantId` | Client tenant **ignored** as identity; backend uses verified tenant context. |
| A2 | Runtime user tries reading out-of-scope collection | **Authorization denied**, not merely 0 rows. |
| R1 | `readonly(true)` query with buggy DML | Query Service rejects mutation; test in isolated env. |
| I1 | Index not yet online after provisioning | Attribute-query gate FAILS/NOT READY; never auto-grant Admin to app. |

**Test both directions:** An injection test verifying bad input is rejected **does not prove** valid input binds and returns expected rows; conversely, a `NEW` status query returning data **does not prove** sort expressions cannot be tampered with.

### 11.2. Allowlist Unit Tests Without Couchbase Server

Using `SafeOrderSearch` from Section 6 (same package `com.example.orders`), JUnit Jupiter:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SafeOrderSortTest {

    @Test
    void acceptedFieldsAreMappedToFixedExpressions() {
        assertEquals(
            "o.total",
            SafeOrderSearch.SortField.fromPublicName("total")
                .sqlExpression
        );
        assertEquals(
            SafeOrderSearch.Direction.DESC,
            SafeOrderSearch.Direction.fromPublicName("desc")
        );
    }

    @Test
    void rejectsUnknownFieldsAndSqlFragments() {
        for (String rejected : new String[] {
                "customer.ssn",
                "total, o.status",
                "total DESC",
                "LOWER(o.status)",
                ""
        }) {
            assertThrows(IllegalArgumentException.class,
                () -> SafeOrderSearch.SortField.fromPublicName(rejected));
        }
    }

    @Test
    void rejectsDirectionFragments() {
        assertThrows(IllegalArgumentException.class,
            () -> SafeOrderSearch.Direction.fromPublicName(
                "DESC NULLS FIRST"));
        assertThrows(IllegalArgumentException.class,
            () -> SafeOrderSearch.Direction.fromPublicName(null));
    }
}
```

**Strength:** These tests need no cluster, send zero SQL++, and directly prove no raw sort-text path exists. Validation for `size/page/tenant/status` can be extracted into pure functions and tested identically without mocking the Query Service.

### 11.3. Integration Test Verifying Real Binding

In your **dedicated practice project**, configure `src/test/resources/application-security-test.yml`:

```yaml
spring:
  config:
    activate:
      on-profile: security-test
  couchbase:
    connection-string: ${CB_IT_CONNECTION_STRING}
    username: ${CB_IT_USERNAME}
    password: ${CB_IT_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_IT_BUCKET_NAME}
```

Provisioning prerequisite: create an isolated bucket `it_orders_security`, scope `commerce`, collection `orders`, and sample document:

```json
{
  "id": "order::it-safe-001",
  "tenantId": "tenant-a",
  "status": "NEW",
  "total": 125000,
  "createdAt": "2026-11-01T10:00:00Z"
}
```

Here `id` is the **document key** when seeding, not necessarily a JSON body field. Test data must live in a dedicated cluster/bucket using non-production credentials. Test class:

```java
package com.example.orders;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@ActiveProfiles("security-test")
class SqlppBindingIT {

    @Autowired Cluster cluster;

    @Value("${spring.data.couchbase.bucket-name}")
    String bucketName;

    @Test
    void ordinaryValueMatchesOneFixture() {
        assertEquals("it_orders_security", bucketName);
        assertEquals(1, run("NEW").size());
    }

    @Test
    void queryLookingValueIsDataNotSqlSyntax() {
        assertEquals("it_orders_security", bucketName);
        // Intentionally contains quotes and SQL-like tokens: still treated strictly as a JSON value.
        assertEquals(0, run("NEW' OR TRUE --").size());
    }

    private java.util.List<JsonObject> run(String status) {
        return cluster.query(
            "SELECT META(o).id AS id FROM " +
            "`it_orders_security`.`commerce`.`orders` AS o " +
            "WHERE o.tenantId = $tenantId AND o.status = $status",
            QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                    .put("tenantId", "tenant-a")
                    .put("status", status))
                .readonly(true)
        ).rowsAsObject();
    }
}
```

**Test limitation:** Expecting "1 row" holds only if the test bucket/fixture contains **exactly one `tenant-a`/`NEW` document**. Concurrent tests on the same bucket or index lag can alter counts; ensure test isolation and proper scan consistency. Never treat a test failing due to missing seed data as evidence of injection. **Never** point tests at production just to turn them green.

### 11.4. Distinguishing "Field Rejected" from "Read Denied"

- **Sort field rejected (400):** occurs at **API validation**, without issuing a Couchbase query.
- **Special value returns 0 rows:** expected behavior of a **parameterized `WHERE`**.
- **Collection read blocked with authorization error:** Couchbase **RBAC**, not sort allowlisting.
- **Query plan lacks index or times out:** **schema/cost** issue, not injection.
- **Authenticated request reads another tenant:** **business authorization** flaw, even with flawless placeholders.

Security verification must separate these layers rather than counting every error as a PASS.

## 12. Layered Defenses in Spring Boot Applications

### 12.1. Splitting Responsibilities Across Controller, Service, and Data Access

```mermaid
flowchart TD
    HTTP["HTTP request"]
    AUTH["Authentication + business/tenant authorization"]
    DTO["DTO validation: status, sort, direction, page"]
    SERVICE["Service: map enum -> known fields"]
    REPO["Repository / CouchbaseTemplate / Java SDK"]
    RBAC["Couchbase Query Service + Query Select"]
    DATA["training.commerce.orders"]
    HTTP --> AUTH --> DTO --> SERVICE --> REPO --> RBAC --> DATA
```

**Controllers** parse strongly typed parameters and return 400 for unsupported sorts. **Services** own public-key → internal-field mappings, tenant policies, and result bounds. **Data access** runs parameterized queries or controlled repository methods. **Database** enforces collection-scoped Query Select.

This layering reduces the chance that a new endpoint bypasses the allowlist because a developer assumed `@Query` or `Sort` protects structure automatically. Every access path (`CouchbaseTemplate`, `ReactiveCouchbaseTemplate`, `Cluster.query`, `scope.query`) must obey the same input contract.

### 12.2. Applying to `CouchbaseTemplate` and Reactive APIs

`CouchbaseTemplate` offers fluent APIs such as `findByQuery(Order.class)` backed by entity mapping and Couchbase SQL++, yet **never allows passing raw HTTP fields/SQL fragments without validation**. With Criteria/fluent operations, keep selected fields inside reviewed code and pass request inputs into **value positions** per your API version.

Read-only template example using entity mapping:

```java
// couchbaseTemplate is managed by Spring Boot.
// This is a default SQL++ call, NOT an example of dynamic user sorting.
java.util.List<Order> all = couchbaseTemplate
    .findByQuery(Order.class)
    .all();
```

This can scan large datasets and is **unsuitable for an unbounded public endpoint**; add filters, paging/limits, and authorization per your version's API. When you need exact control over a custom SQL++ template, use Java SDK `Cluster.query` with `QueryOptions.parameters` as shown earlier instead of arbitrary string building.

For reactive APIs such as `cluster.reactive().query(sql, options)`, the **same rules** apply: bind values, allowlist `ORDER BY`, bound row counts, and honor backpressure/cancellation. Async/reactive execution **does not make a query string safer**; SQL++ injection in the statement remains a Query Service vulnerability.

### 12.3. Avoiding Dynamic SpEL and Uncontrolled Query Templates

Spring Data `@Query` supports SpEL inside templates. For instance, `#{#n1ql.selectEntity}` is a **framework macro with known mapping**. Building a field expression from client parameters via SpEL or string replacement, however, injects data into **query structure**. When dynamic fields are unavoidable:

1. Map client keys to an **approved field enum** in the service.
2. Select from **fixed query templates** or constant SQL expressions.
3. Keep all filter values as `$status`, `$tenantId`, etc.; never turn them into SpEL/string snippets.
4. Review the actual generated queries across all supported sort cases, not merely the annotated method signature.

Above all, **never accept a SQL++ template from a request body** and run it under the backend's credentials. That ceases to be a controlled filter/sort API and becomes arbitrary query execution across everything the backend account can reach.

### 12.4. RBAC and `readonly(true)` as Damage Containment

An application user reading orders typically needs only `Query Select` on `training.commerce.orders`; KV read/write depends on features. Never grant `Query Insert/Update/Delete`, `Query Manage Index`, or `Administrator` when an endpoint only runs `SELECT`.

If a bug lets a caller alter `SELECT` structure, **narrow Query Select** limits which keyspaces can be read, yet **does not protect** multi-tenant data sharing the same collection. Both RBAC and tenant predicates are essential.

`readonly(true)` helps guarantee a query cannot mutate data, yet it **is not a SQL++ injection sanitizer**. For SQL++ transaction/mutation endpoints, build separate APIs and roles—never allow toggling `readonly` from an HTTP parameter.

### 12.5. Logging, Tracing, and Error Handling

| Should Log | Should Never Log |
| --- | --- |
| Route name, query template ID, sort enum, page size, elapsed time, Couchbase error code | Passwords, connection strings with secrets, full environment |
| Non-PII client context ID, short correlation/request ID | Sensitive raw query parameters, full customer JSON payloads |
| Validation error codes `INVALID_SORT_FIELD`, `INVALID_DIRECTION` | Verbatim user-supplied SQL++ or stack traces with private data in HTTP 500s |
| Slow query counts, reviewed and redacted index plans | Production `System.out.println(params)`, token/email values |

**SDK query option `clientContextId`** supports correlation without embedding user input into SQL++ strings. Never put raw emails, tenant secrets, or attack payloads into `clientContextId`; log minimal metadata per policy. Distinguish 400 (validation), 403 (authorization), 429 (rate limit), and 5xx (internal/service) instead of returning one generic error leaking detailed statements.

## 13. Symptoms and Diagnostics

| Symptom | Possible Cause | Investigation/Fix |
| --- | --- | --- |
| Quotes in status cause query syntax errors | Raw status concatenated into SQL++ instead of bound | Switch to `QueryOptions.parameters` or `@Query` placeholders. |
| `ORDER BY $field` yields strange order | Parameter is a **value**, not a field name | Map enum → static expression; add unique tie-breaker. |
| Client sends `sort=customer.ssn` and still gets rows | Missing allowlist, unapproved fields exposed | Reject in service/DTO; never rely on quoting/regex. |
| `direction=DESC NULLS FIRST` alters SQL | Raw direction concatenated | Parse direction into `ASC/DESC` enum; reject arbitrary suffixes. |
| Page size 100000 makes query slow | Unbounded `LIMIT` and projections | Cap size/offset, rate limit, index, timeouts/metrics. |
| `@Query` malformed with `Pageable` | Inline query already includes `ORDER BY`/`LIMIT`/`OFFSET` and Spring Data appends more | Remove conflicting clauses or use custom SDK query. |
| `Page<Order>` triggers heavy COUNT load | Pagination counting total rows | Consider `Slice`, seek paging, or APIs without total counts. |
| `findByStatus` returns empty while raw SDK SELECT returns rows | Spring Data `_class` metadata/mapping, wrong scope, consistency | Inspect generated query, indexes, seeds/mappings. |
| SQL++ misses row right after KV write | GSI updates asynchronously | `REQUEST_PLUS`/mutation consistency when required. |
| Bound query reads another tenant | Server took `tenantId` from client; missing business authorization | Derive tenant from verified identity and bind server-side. |
| Status query slow when sorting by total | Missing/mismatched index, in-memory sort | Check `EXPLAIN`, performance tests, restrict choices. |
| SDK throws `PlanningFailure` | Placeholder in invalid position, wrong type, or syntax error | Check statement/template and types; never concatenate raw input to "fix". |
| Server returns authorization denied | User lacks Query Select on a queried collection | Check keyspace RBAC; never elevate to Admin. |
| Query works as Admin yet fails as app user | Testing wrong identity; runtime roles differ | Run smoke tests with the exact app credentials. |
| Injection test returns 0 rows | May be valid parameter binding or empty fixture | Verify control fixture and unchanged query template. |
| Many sort options flood prepared plans | Query structure varies too widely | Limit sort combinations; review plan cache/`adhoc`. |

**Diagnostic order:** input validation → does SQL keep fixed structure → value binding and types → tenant policy → keyspace/RBAC → indexes/scan consistency → latency/limits. Never alter passwords, TLS, or admin roles to "solve" an invalid sort input.

## 14. Self-Assessment Exercises

### Exercise 1 — Replacing String Concatenation

A service builds:

```java
String sql = "SELECT o.* FROM `training`.`commerce`.`orders` AS o "
    + "WHERE o.status = '" + statusFromHttp + "'";
```

Fix it using named parameters.

**Suggested answer:** Use a constant statement `WHERE o.status = $status` with `QueryOptions.queryOptions().parameters(JsonObject.create().put("status", statusFromHttp))`, and validate that `status` is in the allowed business domain. Never escape quotes manually or splice values into query text.

### Exercise 2 — Why Isn't `ORDER BY $field` Enough?

A developer binds `"total"` to `$field` expecting rows sorted by `o.total`, yet rows are not ordered by amount. Why?

**Suggested answer:** The placeholder holds a **string value**, not the SQL++ identifier `o.total`. Map public key `total` to fixed expression `o.total` and an `ASC/DESC` enum, then construct `ORDER BY` from constants.

### Exercise 3 — Client Picks a Sensitive Field

The API should sort only by creation date, status, or total. A client sends `customer.ssn`, a real JSON field that must stay private. Is backtick-quoting it enough to make it safe?

**Suggested answer:** No. Quoting does not control public visibility. Reject any field outside the allowlist; also omit sensitive fields from projections and isolate collections/RBAC as needed.

### Exercise 4 — Direction Is Not a Parameter Value

Someone tries `ORDER BY o.createdAt $direction` with `direction="DESC"`. How should you fix it?

**Suggested answer:** Parse `direction` into a two-value enum `ASC` or `DESC`, convert to a **fixed token**, and concatenate into the query template; never bind it as a data value in keyword position or splice raw HTTP strings.

### Exercise 5 — Does Spring Data `Sort` Prevent Injection by Itself?

A controller runs `Sort.by(request.getParameter("sort"))` and passes it straight to `repository.findByStatus(status, sort)`. Should this stay?

**Suggested answer:** Never let raw input pick arbitrary properties. Map public aliases → reviewed entity properties, and validate directions, term count, and cost. Spring Data represents sorts; it does not know your API's sensitive fields or product rules.

### Exercise 6 — Named vs. Positional Parameters

A query has three `?` placeholders for status, minTotal, and limit. A developer reorders clauses without updating `JsonArray`. Is this injection?

**Suggested answer:** Not necessarily injection, yet it is a **logic bug** binding positional values into the wrong slots. Use named parameters or keep query/array order synchronized, adding tests for types and expected rows.

### Exercise 7 — Who Decides the Tenant ID?

A client sends `tenantId=partner-b`; SQL++ uses `WHERE o.tenantId = $tenantId` and binds cleanly. Is tenant data now secure?

**Suggested answer:** Not yet. Parameter binding protects syntax, not tenant authorization. The backend must verify the caller's tenant from the server-side auth context and enforce it across all KV and query paths.

### Exercise 8 — Why Is a Query Still Slow Without Injection?

An API allows `size=500000` and `sort=createdAt` with no index. Every value is bound. Is there still risk?

**Suggested answer:** Yes—resource exhaustion. Cap page size/offset, restrict sort fields to indexed choices, and verify `EXPLAIN`, timeouts, rate limits, and metrics. Injection safety is distinct from resource safety.

### Exercise 9 — Newly Written Data Missing from Results

`repository.save` writes a document via KV, and `findByStatus` immediately afterward misses the row. Should we tweak the status placeholder or drop the tenant filter?

**Suggested answer:** No. Check scan consistency, index lag, `_class` metadata, and mapping. When read-your-own-write is needed, evaluate `REQUEST_PLUS`/mutation tokens and their latency rather than weakening authorization.

### Exercise 10 — Multi-Collection Queries

`orders-api` holds Query Select on `orders`. A developer concatenates raw `JOIN <collectionFromHttp>` so users can pick a joined collection, then grants Admin when denied. What went wrong?

**Suggested answer:** Dynamic keyspaces must come from a purposeful allowlist, never raw input; Query Select should be granted **on the specific collections genuinely required** by business logic. Never grant Admin to mask bad query design or missing permissions.

### Exercise 11 — Role of `readonly(true)`

A team enables `readonly(true)` on every `SELECT` while still concatenating raw user strings into `WHERE` and `ORDER BY`. Is the system protected from injection?

**Suggested answer:** No. Readonly reduces mutation risk, yet input can still alter read/sort logic and leak data. You still need bound values, allowlisted structural fragments, RBAC, and tenant enforcement.

### Exercise 12 — Stable Pagination

Across 100,000 orders, many share identical `createdAt` timestamps; `ORDER BY createdAt DESC LIMIT 20 OFFSET 20` occasionally duplicates rows across pages. How do you improve it?

**Suggested answer:** Add a unique tie-breaker `META(o).id ASC`, cap offsets, and consider seek pagination with a cursor holding last `createdAt` + last ID—binding cursor values and verifying the cursor matches the active tenant/filter/sort. If strict snapshots are required, add an explicit consistency design.

## 15. Security Acceptance Checklist

### Parameter Binding

- [ ] All HTTP values (`status`, names, dates, ID lists, limit/offset) are bound as **JSON values**, never concatenated into SQL++.
- [ ] `QueryOptions.parameters(JsonObject/JsonArray)` uses matching types and order, or Spring Data `@Query` uses valid placeholders.
- [ ] No string concatenation or SpEL splices **values** directly into query text.
- [ ] `LIKE` patterns account for wildcard semantics, length caps, and query cost.
- [ ] Never use `$field` to fake an identifier or `$direction` as a sort keyword.

### Dynamic `ORDER BY` and Pagination

- [ ] Only allowlisted public sort keys are accepted.
- [ ] Every public key maps to a **fixed entity property or SQL++ expression**, never raw query strings.
- [ ] Directions accept only `ASC`/`DESC`; arbitrary suffixes/expressions are rejected.
- [ ] Caps exist for sort term count, page size, and offset; integer overflow is checked before querying.
- [ ] Pagination uses a unique tie-breaker; deep pagination is evaluated for seek/cursor paging where suitable.
- [ ] Never call `Sort.by(clientInput)` directly or combine inline `@Query` `ORDER BY` with `Pageable` to produce malformed SQL++.
- [ ] Indexes and `EXPLAIN` plans are verified for public sort contracts; no ad-hoc index creation at runtime.

### Data Permissions, Testing, and Operations

- [ ] Tenant/ownership is verified from **server-side auth context**, never solely from request body/query strings.
- [ ] Query Select and KV permissions are scoped by collection; runtime omits Administrator/Index DDL unless explicitly justified.
- [ ] Unit tests confirm invalid fields/directions are rejected without generating SQL++.
- [ ] Integration tests confirm SQL-like inputs stay pure values and never alter `WHERE` or `ORDER BY`.
- [ ] Sort, paging, and tenant tests use isolated fixtures, never production data for "injection testing".
- [ ] Logs, traces, and HTTP errors never expose full SQL++, raw sensitive parameters, or PII to unauthorized callers.
- [ ] Rate limits, timeouts, slow-query monitoring, and performance alerts cover search/sort APIs.

**GO:** Input values are bound, sort fragments come solely from verified allowlists, tenants are authenticated server-side, queries have cost bounds, RBAC is narrow, and tests verify both ALLOW and DENY behavior. **NO-GO:** Even a single field, direction, keyspace, or query hint is concatenated directly from HTTP input into SQL++ without a fixed reviewed mapping.

## 16. Official References

1. [Couchbase Java SDK — Querying with SQL++](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html) — named/positional parameters, `readonly`, consistency.
2. [Couchbase Java SDK — Query Concepts](https://docs.couchbase.com/java-sdk/current/concept-docs/n1ql-query.html) — query plans, indexes, prepared statements.
3. [Couchbase Server — SQL++ Query Concepts](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/queriesandresults.html) — placeholders.
4. [Couchbase Server — ORDER BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html) — ordering expressions, ASC/DESC, NULL/MISSING.
5. [Couchbase Server — SELECT Syntax](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/select-syntax.html) — LIMIT, OFFSET, and SELECT clauses.
6. [Couchbase Server — Comparison Operators (LIKE)](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/comparisonops.html) — wildcard semantics/ESCAPE.
7. [Couchbase Server — Identifiers](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/identifiers.html) — keyspace and field names.
8. [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html) — indexes supporting queries.
9. [Spring Data Couchbase — Repository Queries](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html) — derived queries, inline `@Query`, SpEL metadata.
10. [Spring Data Couchbase — Query Methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html) — `Sort`, `Pageable`, and `Slice`.
11. [Spring Data Couchbase — @Query API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Query.html) — placeholders/readonly.
12. [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html) — `CouchbaseTemplate`, fluent operations.
13. [Spring Boot — Couchbase Support](https://docs.spring.io/spring-boot/reference/data/nosql.html) — auto-configuration.
14. [Couchbase Server — Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html) — Query Select and administration.

## Summary

**SQL++ parameter binding** keeps **filter values** separate from query syntax; **controlling dynamic sort fields** keeps **`ORDER BY` structure** within a developer-approved set of expressions. Both layers must work together: bind `status`, `tenantId`, and `LIMIT`/`OFFSET` as values; emit identifiers and `ASC`/`DESC` solely from enums/allowlists, never raw request strings.

Combined with **tenant authorization**, **RBAC**, resource caps, query plans/indexes, and non-destructive tests, `CouchbaseRepository`, `CouchbaseTemplate`, the Java SDK, and reactive APIs can deliver flexible search and sorting without letting callers reshape SQL++ statements arbitrarily or read beyond their authorized data.
