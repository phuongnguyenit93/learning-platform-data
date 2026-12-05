# Pageable, Sort, and Stable Ordering Across Pages

In **Spring Data Couchbase**, pagination is not just turning `page=0` into `LIMIT 20 OFFSET 0`. If a query lacks a deterministic order, two consecutive reads can return different rows even when data has not changed. Even with an `ORDER BY`, multiple documents sharing the same sort value can swap positions between pages if there is no tiebreaker key. When data is being inserted, deleted, or updated, `OFFSET` can also cause a document to appear twice or be skipped.

This lesson belongs to the **Projections and Pagination** chapter of the **SPRING_DATA_COUCHBASE** module. In designing an access layer with Spring Data, repositories, `CouchbaseTemplate`, and SQL++, we must combine three concerns:

1. `Pageable`, `PageRequest`, and `Sort` express pagination intent on the Java side.
2. SQL++ `ORDER BY`, `LIMIT`, and `OFFSET` enforce ordering over Couchbase result sets.
3. Designing unique sort keys, cursors, and indexes so multi-page traversal is both correct and acceptably fast.

This knowledge connects to buckets/scopes/collections, entity mapping, projections, secondary indexes, TTL, CAS, transactions, and reactive APIs. Pagination **does not automatically guarantee a consistent snapshot across multiple HTTP requests**; you must distinguish guarantees about ordering from guarantees about data freshness and stability.

## 1. Why `LIMIT` and `OFFSET` are not enough

Suppose collection `shop`.`crm`.`customers` stores customers. A list feature needs 2 customers per page:

~~~sql
SELECT META(c).id AS id, c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
LIMIT 2 OFFSET 0;
~~~

And the next page:

~~~sql
SELECT META(c).id AS id, c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
LIMIT 2 OFFSET 2;
~~~

Without `ORDER BY`, SQL++ **makes no guarantee about record order**. Index plans, parallelization, data layout, and system resources can all influence the order in which rows are returned. Thus there is no basis to claim page 1 and page 2 are two consecutive slices of one deterministic sequence.

Adding `ORDER BY c.fullName` helps, but is still insufficient if multiple customers share the same name.

| Document key | `fullName` | `active` |
| --- | --- | --- |
| `customer::101` | An | true |
| `customer::102` | An | true |
| `customer::103` | Binh | true |
| `customer::104` | Binh | true |
| `customer::105` | Chi | true |
| `customer::106` | Dung | true |

With `ORDER BY c.fullName ASC`, the two rows named `An` tie in order. The system may return `101` before `102` or vice versa. A page boundary falling between tied rows risks duplicates or gaps if processing order shifts between two queries.

**Core principle:** the sort key of a paginated list must establish a **total order** over the documents under consideration. Append a unique, stable component such as the document key as a final tiebreaker:

~~~sql
SELECT META(c).id AS id, c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT 2 OFFSET 0;
~~~

If `fullName` values match, `META(c).id` decides the ordering between them. A document key is unique **within a single collection**; for queries combining multiple sources or collections, re-verify uniqueness and ordering per source context.

## 2. Three levels of stability to distinguish

| Level | Required condition | Solves inserts/deletes between two requests? |
| --- | --- | --- |
| **Explicit order** | Has `ORDER BY` with ASC/DESC direction | No |
| **Total order** | Sort key tuple includes a unique tiebreaker | No |
| **Multi-page traversal over mutating data** | Choice of offset or cursor, consistency policy, and mutation handling | Only mitigates some artifacts; no default snapshot |

Example of a total order (`fullName ASC`, `id ASC`), page size 2:

~~~text
Before changes:
A(101), B(102), C(103), D(104), E(105)

GET page=0, size=2 -> A, B

A document X is inserted before B:
A(101), X(099), B(102), C(103), D(104), E(105)

GET page=1, size=2, OFFSET 2 -> B, C
~~~

Row B repeats even though `ORDER BY` has a unique secondary key. This is **offset drift**: relative positions shift between two requests. Total order defines the order of each individual query; it does not freeze data across queries.

With a cursor taken from the last displayed row, say B, the predicate "greater than B" can start at C; document X inserted before B will not appear in this traversal stream, and B will not repeat due to an offset index shift. Cursors also do not create a snapshot and still require a policy when a document's sort value changes.

## 3. `Pageable` describes the range; `Sort` describes the order

Spring Data Commons provides the core types:

- `Pageable`: page number, page size, offset, and sort.
- `PageRequest`: a common implementation of `Pageable`.
- `Sort`: list of sort properties and each property's direction.
- `Sort.Order`: a single criterion, such as `fullName ASC`.
- `Page<T>`: page result with content and total element count.
- `Slice<T>`: page content and whether a next page exists, without requiring a total.

The first page has **index 0**:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("fullName"),
    Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
~~~

Some values:

~~~java
pageable.getPageNumber(); // 0
pageable.getPageSize();   // 20
pageable.getOffset();     // 0 (type long)
pageable.getSort();       // fullName ASC, id ASC
~~~

Calling `PageRequest.of(2, 20, sort)` produces offset `2 × 20 = 40`. This is the third zero-indexed page, skipping the first 40 records in the **sorted result set**.

`Sort.unsorted()` and `Pageable.unpaged()` are explicit values when sorting or pagination is not requested. Do not pass `null` to express that intent. For real paginated lists, `Sort.unsorted()` is rarely appropriate if the product needs reproducible ordering.

### Multiple columns and mixed directions

~~~java
Sort sort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 30, sort);
~~~

Requirement: newest documents first; if `createdAt` ties, ascending ID. Remember that `id` is the `@Id` property, which may be stored as the **document key**, so inspect what SQL++ Spring Data Couchbase generates for `Sort.by("id")` on the version in use.

Do not deduce from Java syntax that `ORDER BY META(c).id` will definitely be emitted. If you need an absolute guarantee of ordering by document key, inspect the generated query or write explicit SQL++ in a custom repository.

## 4. Spring Data Couchbase repositories with `Pageable`

A minimal entity:

~~~java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;

    private String fullName;
    private boolean active;
    private Instant createdAt;

    // Constructor and accessors matching project mapping.
}
~~~

A repository can expose:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Page<Customer> findByActiveTrue(Pageable pageable);

    Slice<Customer> findByActive(boolean active, Pageable pageable);

    List<Customer> findByActiveTrue(Sort sort);
}
~~~

Invocation:

~~~java
Pageable requested = PageRequest.of(
    0, 20, Sort.by("fullName").ascending()
);

Page<Customer> page = repository.findByActiveTrue(requested);
Slice<Customer> slice = repository.findByActive(true, requested);
~~~

With `Page`, the framework may need a total-count query; `Slice` only needs to know whether a next row exists and commonly uses a one-extra-row look-ahead. That is a **result-type decision**, independent of the total-order requirement. Both still require stable sorting.

For `Page<T>`, total metadata does not turn all pages into a single consistent snapshot. Inserts, deletes, and TTL expirations can change totals between requests.

### Derived methods with static ordering

Spring Data Commons allows embedding ordering in the method name:

~~~java
List<Customer> findByActiveTrueOrderByCreatedAtDesc();
~~~

This pattern fits when all callers want the exact same order without dynamic pagination. With multiple UI sort options, `Pageable` or `Sort` parameters are clearer. Still, static `createdAt DESC` ordering needs a unique tiebreaker if used for pagination; avoid assuming timestamps cannot collide.

## 5. Sorting by `@Field` and Java property names

Suppose the entity has:

~~~java
import org.springframework.data.couchbase.core.mapping.Field;

@Field("display_name")
private String fullName;
~~~

In Spring Data, `Sort.by("fullName")` refers to the **domain model property**. However, how `@Field` is applied and how property names map to JSON paths in generated SQL++ can vary across query paths and versions. Inspect the actual query.

When writing SQL++ directly, you must use the **name stored in the document**:

~~~sql
SELECT META(c).id AS id,
       c.display_name AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.display_name ASC, META(c).id ASC
LIMIT 20 OFFSET 0;
~~~

`AS fullName` determines the output key name; `ORDER BY c.display_name` determines ordering using the stored value. Aliases do not rename body fields.

**Important:** if constructing `Sort` from strings sent by an HTTP client, never concatenate those strings directly into SQL++. Map an **allowlist of permitted properties** to explicit SQL++ expressions. This both prevents unintended queries and ensures every sort includes a stable tiebreaker key.

## 6. Explicit SQL++: easy-to-control sort clauses

When you must be certain the document key is the tiebreaker, a direct SQL++ query is easy to verify:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.createdAt AS createdAt
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.createdAt DESC, META(c).id ASC
LIMIT $limit OFFSET $offset;
~~~

Corresponding SDK code:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

String statement = """
    SELECT META(c).id AS id,
           c.fullName AS fullName,
           c.createdAt AS createdAt
    FROM `shop`.`crm`.`customers` AS c
    WHERE c.active = TRUE
    ORDER BY c.createdAt DESC, META(c).id ASC
    LIMIT $limit OFFSET $offset
    """;

JsonObject params = JsonObject.create()
    .put("limit", 20)
    .put("offset", 40);

QueryResult result = cluster.query(
    statement,
    queryOptions().parameters(params)
);
~~~

This snippet illustrates code inside a service holding a configured `Cluster`. `limit` and `offset` are **values** and should be bound via query parameters. Bucket/scope/collection names and sort expressions are **identifiers/syntax**, which cannot be made safe by substituting a parameter for an `ORDER BY` clause; take them from trusted configuration and a fixed set of choices.

### `@Query` combined with `Pageable`: generate ORDER BY/LIMIT/OFFSET in only one place

Spring Data Couchbase can **append sorting and pagination clauses automatically** when a repository method takes `Pageable` or `Sort`. For example:

~~~java
import org.springframework.data.couchbase.repository.Query;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND active = $1")
Page<Customer> findActiveByQuery(boolean active, Pageable pageable);
~~~

When using this style, **do not** also write `ORDER BY`, `LIMIT`, or `OFFSET` inside the `@Query` string while passing `Pageable`. Spring Data Couchbase documentation warns that invalid SQL++ can result from the framework appending duplicate clauses.

If you need to sort by a special expression such as `META(c).id` that the domain `Sort` path does not emit, consider a tested custom repository/SDK or suitable query mechanism where **you** control the entire `ORDER BY` and `LIMIT/OFFSET`. Do not assume any arbitrary property name in `Sort` automatically translates into an arbitrary SQL++ expression.

## 7. Total order: duplicate names and duplicate timestamps

### Sorting by name

~~~sql
ORDER BY c.fullName ASC, META(c).id ASC
~~~

Even if 50 people are named "An", each document has a distinct key, so the order of (`fullName`, `id`) pairs is deterministic.

### Sorting by creation time

~~~sql
ORDER BY c.createdAt DESC, META(c).id ASC
~~~

`createdAt` is often non-unique because multiple records can be created within the same millisecond, imported in batches, or use default timestamps. Never drop the ID key just because timestamps have high precision.

### Sorting by a mutable business value

~~~sql
ORDER BY c.balance DESC, META(c).id ASC
~~~

Ordering within **a single query** is deterministic if `balance` has consistent types and ID is the secondary key. However, `balance` can change between two pages, shifting documents. Thus a unique tiebreaker solves **ties**, whereas cursors and consistency policies partially address **mutating data**.

### Why must the secondary key truly be unique?

`ORDER BY c.fullName, c.city` is not guaranteed to be a total order if multiple customers share both the same name and city. Only when the key combination is unique **across the result set under consideration** are ties completely eliminated.

When a query uses `JOIN` or `UNNEST` producing **multiple rows for the same document**, `META(c).id` can also repeat across rows. In that case, include a key distinguishing each result row—such as an array-element or related-object ID—or redesign the query.

## 8. `NULL`, `MISSING`, and data types affect ordering

Document databases have flexible schemas: some documents may lack `createdAt`, have `createdAt: null`, or mistakenly store a string/number.

Couchbase SQL++ supports null-ordering options:

~~~sql
SELECT META(c).id AS id, c.createdAt AS createdAt
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.createdAt DESC NULLS LAST,
         META(c).id ASC
LIMIT 20;
~~~

In current Couchbase SQL++, omitting `NULLS FIRST/LAST` defaults `ASC` to placing `MISSING`/`NULL` first and `DESC` to placing them last. `NULLS FIRST/LAST` makes the sort contract explicit, though **it does not turn `MISSING` into `NULL`**; the two states remain distinct.

Be extra careful when using a keyset cursor:

- A predicate `c.createdAt > $lastCreatedAt` may not handle `MISSING` or `NULL` documents the same way `ORDER BY` does.
- If a field mixes JSON types, comparison order is not as simple as comparing two strings.
- Timestamps stored as strings must follow a **canonical format** so lexicographic order matches chronological order, such as uniform-length ISO-8601 UTC.
- If the UI expects case-insensitive or accent-insensitive sorting, `Sort.Order.ignoreCase()` at the Java layer does not automatically guarantee SQL++ uses the desired collation in every module. Define explicit expressions such as `LOWER(...)`, normalize data, and verify indexes.

A practical option for screens supporting only customers with valid names:

~~~sql
WHERE c.active = TRUE
  AND c.fullName IS NOT MISSING
  AND c.fullName IS NOT NULL
~~~

This scopes the dataset rather than handling cursors across both missing and null states. If all records must appear, design a **normalized sort key** with a clear fallback and use **the exact same expression** in `SELECT`, `ORDER BY`, keyset predicates, and indexes.

### Does sorting Vietnamese text always follow the user's expected alphabet?

Not necessarily. SQL++ compares strings using system collation rules, which can differ from natural Vietnamese alphabetical order, especially around diacritics, casing, and Unicode normalization. If business rules require linguistic sorting, create a normalized search/sort key per application policy and index that key; document the standard clearly so UI and backend share the same expectations.

## 9. Controlling `Sort` from HTTP: allowlist and tiebreaker key

Suppose an API accepts `GET /customers?sort=name,asc&page=0&size=20`. Never let callers pass arbitrary field names or SQL++ expressions; translate public choices into allowed sorts.

~~~java
import org.springframework.data.domain.Sort;

public Sort toCustomerSort(String publicField, boolean descending) {
    String property = switch (publicField) {
        case "name" -> "fullName";
        case "created" -> "createdAt";
        default -> throw new IllegalArgumentException(
            "Unsupported sort field");
    };

    Sort.Direction direction = descending
            ? Sort.Direction.DESC
            : Sort.Direction.ASC;

    return Sort.by(new Sort.Order(direction, property))
            .and(Sort.by(Sort.Order.asc("id")));
}
~~~

This is a mapper from **public API fields** to entity properties. Use it in a repository **only after verifying how `id` maps inside `Sort`**. If the repository path does not sort by document key as intended, use custom SQL++ with a fixed set of sort expressions instead of appending `id` without it actually taking effect.

Also enforce bounds:

- `page >= 0`; `size` has sensible min/max bounds, e.g., 1 to 100.
- Sort behavior for each field must be defined; disallow arbitrary `sort=orders[0].amount`.
- Across multiple tenants/collections, authorization filter predicates are always applied.
- The UI needs to know the ordering to render consistently when users navigate back.

## 10. `OFFSET`: easy to use, costly on deep pages

Offset pagination is intuitive:

~~~sql
SELECT META(c).id AS id, c.fullName AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT 20 OFFSET 200000;
~~~

This query must locate a position deep in the ordered results. Depending on indexes and the optimizer, the Query Engine/Index Service may have to examine a large number of entries before skipping 200,000 rows.

`LIMIT 20` caps only the final number of returned rows; it does not always bound how many rows the system must **scan, sort, or skip**.

Couchbase can **push `LIMIT/OFFSET` down to the Index Service** when predicates and `ORDER BY` match the index. Pushdown is not guaranteed for every query, especially with `JOIN`, `IntersectScan`, sorting by expressions not backed by an index, or filters that cannot be pushed down.

### Total counting and pagination are two separate costs

Returning `Page<T>` may require a `COUNT` query in addition to the data query; returning `Slice<T>` typically fetches one extra row to determine `hasNext` without computing a total. Even so, both `Page` and `Slice` with large offsets still incur the same deep-page traversal risks.

For "Load more" UX, consider cursor/keyset pagination; for UX that must jump directly to page 500, offset may fit better, provided limits are enforced and performance is measured.

## 11. Keyset pagination: anchoring pages to seen values

**Keyset pagination** (seek pagination) avoids saying "skip N rows." Instead, it finds rows appearing **after the last row the client displayed** under the exact same sort order.

### 11.1. First page in ascending order

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.fullName IS NOT MISSING
  AND c.fullName IS NOT NULL
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT 21;
~~~

Suppose the app displays 20 rows and fetches 1 extra row to decide whether a next page exists. The cursor is built from the **20th displayed row**, not the 21st look-ahead row. Say:

~~~json
{
  "afterFullName": "Tran Minh",
  "afterId": "customer::42"
}
~~~

### 11.2. Next page

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND c.fullName IS NOT MISSING
  AND c.fullName IS NOT NULL
  AND (
      c.fullName > $afterFullName
      OR (
          c.fullName = $afterFullName
          AND META(c).id > $afterId
      )
  )
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT 21;
~~~

The predicate reads from left to right:

1. Any row with `fullName` greater than `afterFullName` comes after the cursor.
2. When names are equal, take only rows with document keys greater than `afterId`.
3. The comparison key tuple must match `ORDER BY` exactly.
4. The cursor should be bound to the **active tenant, filters, and sort**; if the client changes criteria, reset to page 1.

`LIMIT 21` is for page size 20; if 21 rows come back then `hasNext=true`, and the 21st item is excluded from displayed content. The next-page cursor comes from the last item among the **20 rows actually returned to the client**.

### 11.3. Descending order or mixed directions

If `ORDER BY c.createdAt DESC, META(c).id DESC`, the post-cursor condition uses **`<`** for both keys:

~~~sql
AND (
    c.createdAt < $afterCreatedAt
    OR (
        c.createdAt = $afterCreatedAt
        AND META(c).id < $afterId
    )
)
~~~

If `ORDER BY c.fullName ASC, META(c).id DESC`, the operators must differ:

~~~sql
AND (
    c.fullName > $afterFullName
    OR (
        c.fullName = $afterFullName
        AND META(c).id < $afterId
    )
)
~~~

**The wrong operator on the tiebreaker key** can drop or duplicate documents sharing the same sort value.

### 11.4. When is keyset inconvenient?

- The UI requires jumping directly to an arbitrary page number.
- Sorting by expressions with no stable key or no suitable index.
- Filters/permissions change between requests.
- Business rules require traversing an **immutable snapshot**; keyset alone does not create such a snapshot.
- Sort fields mix multiple data types or `NULL`/`MISSING` without a canonical ordering rule.

Keyset usually fits feeds, "Load more," and sequential large-dataset traversal; measure on real workloads before claiming it beats offset in every scenario.

## 12. Custom repository example with cursor and SDK

When strict control over `META(c).id` is required, a custom repository can execute SQL++ and map each row to a DTO manually.

~~~java
public record CustomerCard(String id, String fullName, String email) {}

public record CustomerCursor(String lastName, String lastId) {}

public record CustomerSlice(
    java.util.List<CustomerCard> items,
    boolean hasNext,
    CustomerCursor nextCursor
) {}
~~~

Illustrative processing logic:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// Method in a repository adapter class holding a configured Cluster.
public CustomerSlice loadActive(
        Cluster cluster,
        int pageSize,
        CustomerCursor after) {

    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("pageSize must be 1..100");
    }

    boolean nextPage = after != null;
    if (nextPage && (after.lastName() == null || after.lastId() == null)) {
        throw new IllegalArgumentException("Invalid cursor");
    }

    String predicate = nextPage ? """
        AND (
            c.fullName > $lastName
            OR (
                c.fullName = $lastName
                AND META(c).id > $lastId
            )
        )
        """ : "";

    String statement = """
        SELECT META(c).id AS id,
               c.fullName AS fullName,
               c.email AS email
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.active = TRUE
          AND c.fullName IS NOT MISSING
          AND c.fullName IS NOT NULL
        """ + predicate + """
        ORDER BY c.fullName ASC, META(c).id ASC
        LIMIT $limit
        """;

    JsonObject parameters = JsonObject.create()
        .put("limit", pageSize + 1);

    if (nextPage) {
        parameters.put("lastName", after.lastName());
        parameters.put("lastId", after.lastId());
    }

    QueryResult queryResult = cluster.query(
        statement, queryOptions().parameters(parameters));

    List<CustomerCard> fetched = queryResult.rowsAsObject()
        .stream()
        .map(row -> new CustomerCard(
            row.getString("id"),
            row.getString("fullName"),
            row.getString("email")))
        .toList();

    boolean hasNext = fetched.size() > pageSize;
    List<CustomerCard> visible = hasNext
        ? fetched.subList(0, pageSize)
        : fetched;

    CustomerCursor cursor = hasNext && !visible.isEmpty()
        ? new CustomerCursor(
            visible.get(visible.size() - 1).fullName(),
            visible.get(visible.size() - 1).id())
        : null;

    return new CustomerSlice(visible, hasNext, cursor);
}
~~~

The SQL++ syntax is assembled from **two fixed application branches**, not user input. All cursor values are bound via named parameters. Keyspace and field identifiers in the query come from trusted configuration.

The example intentionally uses ascending order and excludes rows with `MISSING`/`NULL` names so the keyset predicate stays easy to verify. In production, add:

- Tenant and authorization predicates in `WHERE`; bind cursors to the same filters.
- Stable cursor token formatting, validation, and size limits; optionally encode/sign it to prevent tampering.
- Policies for mistyped names, duplicates, or renamed values.
- Timeouts, scan consistency, indexes, and error handling.
- Integration tests proving rows neither duplicate nor disappear due to comparison-operator logic when data is stationary.

**Limitation:** the sample code does not promise keeping a static result set if documents change sort position, get deleted, or are inserted between pages.

## 13. Concurrent changes, CAS, TTL, and consistency

### Deterministic order does not equal a snapshot

Suppose `page 0` sorted by `fullName` is fetched, and `page 1` is loaded one minute later. In the meantime:

- A new customer whose name sorts before the cursor may **not appear** in the remainder of the keyset scan.
- An already-read customer whose name changes to sort **after the cursor** may appear again; if changed to sort before the cursor, it may be skipped.
- Documents expiring via TTL or deleted will no longer appear.
- Queries using different scan consistency levels may observe different index entry states.

This applies even when each request has a completely deterministic `ORDER BY c.fullName, META(c).id`.

### Should CAS be kept inside the cursor?

Usually **no**. CAS is a token for verifying **a single document's** version on mutation, not an ordering key and not a snapshot token for a whole result set. Pagination cursors should hold the corresponding sort values (and tiebreaker key); never use CAS to compare "which row comes next."

If a screen allows inline editing of a row, you can keep CAS separately for the **update flow**, without confusing it with the ordering cursor.

### What does query consistency solve?

The Couchbase Query Service provides scan consistency policies such as `NOT_BOUNDED` and `REQUEST_PLUS`, depending on the API/version. `REQUEST_PLUS` can instruct the query to wait until indexes reflect mutations completed up to request time, reducing the chance that a query immediately after a write misses the new data.

However, this setting **does not create a shared snapshot** across multiple paginated requests separated by seconds or minutes. When business rules require consistently processing a fixed set, consider export jobs, materialized snapshots, data watermarks, or appropriate transaction mechanisms rather than relying on repeated offset queries.

## 14. Indexes, sorting, and pagination pushdown

SQL++ must have an execution plan suited to the filter and ordering:

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT 20 OFFSET 1000;
~~~

A candidate index for filtering and sorting by name:

~~~sql
CREATE INDEX ix_customer_active_name
ON `shop`.`crm`.`customers` (active, fullName);
~~~

This is a **candidate index to test**, not a guarantee that the query is covered or that the entire `ORDER BY` will be pushed down to the index. In particular, inspect where the tiebreaker `META(c).id` and the `email` field appear in the plan.

When reading `EXPLAIN`/query profiles, check:

1. Which `IndexScan` or scan operator is chosen? Does it scan many index entries?
2. Is there a separate `Order` step (sorting in the Query Service), or does the index already provide the needed order?
3. Is there a body `Fetch`? `SELECT`ing few fields may still require fetching if the index does not cover them.
4. Are `LIMIT`/`OFFSET` pushed down to the Index Service, or applied after scan/sort?
5. Are tenant, status, and type-discriminator predicates pushed down and selective?
6. What is the actual latency at page 0, 100, 10,000, and the deepest page UX allows?

When sorting by `createdAt DESC`, an ascending-ordered index may not satisfy ordering optimally. Wider or expression-based indexes can speed up certain queries while increasing storage and update cost. Design indexes around **actual product sort frequencies**, rather than creating one index for every possible sort combination.

### Sorting by expressions and indexes

If you want to sort by `LOWER(c.fullName)` or a normalized field, measure whether an index matches the exact sort expression and filter predicates. An index on raw `fullName` does not automatically turn `ORDER BY LOWER(c.fullName)` into index order.

## 15. Projections and `Page`/`Slice`: paginating with less data

To shrink payloads, return only needed fields instead of full entities:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName ASC, META(c).id ASC
LIMIT 20;
~~~

Here:

- `SELECT`ing fewer fields shrinks row size.
- `ORDER BY` with a unique key establishes total order per query.
- `LIMIT` caps rows per query.
- `Slice` can use `pageSize + 1` look-ahead to know whether a next row exists.
- `Page` may need an extra total-count query sharing the same filters.
- Suitable indexes determine scan/sort optimization and whether `Fetch` can be avoided.

Spring Data interface projections or DTOs benefit the Java contract, yet **do not automatically guarantee SQL++ selects fewer fields**. Inspect generated queries and mapping, especially for `META(c).id`, aliases, `@Field` fields, and nested properties.

If a partially loaded entity is returned and passed to `save`, missing data can be written back. Projections used for list screens should remain read models; update flows need a dedicated path and CAS when business rules require optimistic locking.

## 16. Reactive repositories and pagination

Reactive pipelines do not change the semantics of `ORDER BY`, `LIMIT/OFFSET`, or cursors. Rules for tiebreakers, nullability, and scan consistency still apply.

In WebFlux:

- Use the reactive query/repository/template APIs supported by your Spring Data Couchbase version.
- Do not turn calls into blocking queries via `block()` on an event-loop thread.
- If the UI uses "Load more," return `hasNext` and a cursor, or use a supported reactive slice mechanism; do not assume every version exposes identical `Mono<Page<T>>`/`Mono<Slice<T>>` return types.
- Apply backpressure and bound page sizes; reactive does not allow returning millions of rows without accounting for memory and processing time.
- Running multiple asynchronous queries **does not** preserve overall order if the application merges them out of order; row order within each SQL++ query is still governed by `ORDER BY`.

If using the reactive SDK for keyset pagination, preserve identical sort expressions and cursors across requests and test the same edge cases as the synchronous path.

## 17. Common pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Same data returns different order across loads | Missing `ORDER BY` | Specify explicit ordering |
| Duplicate rows between two pages despite no writes | Sort field has duplicates, missing tiebreaker | Append document key/unique key to `ORDER BY` |
| Duplicate rows after a new record is inserted | Offset shifted between two requests | Consider keyset, define consistency policy |
| Keyset skips rows with duplicate names | Cursor holds only name, missing document key | Keep the complete sort key pair |
| Keyset breaks when sorting DESC | Post-cursor predicate still uses `>` | Flip comparison operators per sort direction |
| Repository sort on `id` behaves unexpectedly | `@Id` is metadata; Sort mapping varies by query path | Inspect generated SQL++; use explicit `META(c).id` |
| Field with `@Field("display_name")` sorts wrong | Used Java property name in raw SQL++ | Use the actual stored JSON field name |
| Null/missing breaks cursor | Predicate inconsistent with `ORDER BY` | Normalize types/nulls, test edge data |
| Deep page slow despite small LIMIT | Offset scans/sorts many rows; poor index fit | `EXPLAIN`, keyset, or cap deep pages |
| Query error combining `@Query` and `Pageable` | Hand-wrote ORDER BY/LIMIT/OFFSET then framework added them again | Let only one place generate those clauses |
| Newly written results missing | Index scan consistency | Choose consistency matching business needs |
| List shifts across pages | Inserts/deletes/updates/TTL between requests | Align on snapshot expectations and read strategy |
| Vietnamese name order differs from expectations | Default collation differs from linguistic sort | Design a normalized sort key |
| Caller requests sorting by unknown field | API accepts arbitrary properties/expressions | Allowlist and validate sort fields |

## 18. Design, testing, and operations checklist

1. **Define filters:** tenant, permissions, type discriminator, active status, and all business predicates must remain identical across pages.
2. **Choose sort keys:** business order + unique tiebreaker, preferring document key in single-source collections.
3. **Specify directions:** ASC/DESC per field; with keyset, comparison operators must match each direction.
4. **Handle missing data:** `NULL`, `MISSING`, mixed JSON types, timestamps, and Unicode must have clear rules.
5. **Bound requests:** negative pages, invalid page sizes, overly deep offsets, sorts outside allowlist.
6. **Verify Spring Data queries:** especially `@Id` in `Sort`, `@Field`, `@Query` with `Pageable`, and document-type filters.
7. **Prepare duplicate-key test data:** at least three records sharing `fullName` and multiple records sharing `createdAt`.
8. **Test page boundaries:** datasets of size `0`, `size−1`, `size`, `size+1`, first/middle/last pages, and final cursor.
9. **Test concurrent changes:** insert before cursor, delete before offset, change sort key, TTL document expiration.
10. **Test consistency:** query immediately after write while the index lags, verify desired policy.
11. **Measure performance:** `EXPLAIN` and query profiles for first page, deep offset, and cursor; check `Order`, `Fetch`, index pushdown, and p95 latency.
12. **Stabilize API contract:** document sort/cursor format, next-page token, pagination reset on filter change, and invalid-cursor errors.

### Concrete test cases

With page size 2 and ordered set (`fullName ASC`, `META().id ASC`):

~~~text
An/101
An/102
An/103
Binh/104
Chi/105
~~~

Expectations when data does not change:

| Request | Content | Next page |
| --- | --- | --- |
| Page 0, OFFSET 0 | An/101, An/102 | Yes |
| Page 1, OFFSET 2 | An/103, Binh/104 | Yes |
| Page 2, OFFSET 4 | Chi/105 | No |
| Keyset after An/102 | An/103, Binh/104 | Yes |
| Keyset after Binh/104 | Chi/105 | No |

Additional tests must mutate data **between two requests** and document that a single query having total order still does not keep offset positions fixed.

## 19. Hands-on exercise

Build the `GET /customers` API supporting two modes:

- **Page-number mode:** `page=0&size=20&sort=name,asc`, using repository `Pageable`/`Sort` and returning stably sorted results.
- **"Load more" mode:** `limit=20&after=<cursor>`, using SQL++ keyset with the `fullName` and `META(c).id` pair.

Implementation requirements:

1. Create at least 30 documents, including duplicate names and duplicate creation timestamps.
2. For the repository path, enable query logging or inspect the actual SQL++ to confirm `Sort.by("id")` maps properly to the document key.
3. Write custom SQL++ with `ORDER BY c.fullName ASC, META(c).id ASC`, `LIMIT`, and `OFFSET` for numbered pages.
4. Write a keyset query for "after name + ID", using `pageSize+1` to compute `hasNext`.
5. Allow sorting by `name` or `created` from the API; map through an allowlist and always append the tiebreaker key.
6. Create documents with missing name, `null` name, mixed case, and accented Unicode; choose an explicit sort policy.
7. Insert a document before a page boundary while paging; observe offset drift and compare with keyset.
8. Change the `fullName` of an already-read document to observe that keyset is not a snapshot.
9. Use `EXPLAIN`/profiling to evaluate indexes and sort/offset cost on deep pages.
10. Ask the product question: do users genuinely need to jump to arbitrary pages, or is "Load more" sufficient?

### Self-check questions

1. Why is `LIMIT`/`OFFSET` without `ORDER BY` not stable pagination?
2. Why is `ORDER BY fullName` still insufficient if multiple documents share the same name?
3. Is `Sort.by("id")` in a repository always equivalent to `ORDER BY META(c).id`?
4. Does total ordering prevent offset drift when documents are inserted or deleted?
5. Why must a keyset cursor store **both** the name and the ID?
6. With `ORDER BY createdAt DESC, id ASC`, what comparison operators appear in the post-cursor predicate?
7. What does `NULLS LAST` solve, and what does it leave unsolved regarding `MISSING`/`NULL`?
8. Why can `LIMIT 20 OFFSET 200000` still be expensive?
9. Does `REQUEST_PLUS` turn multiple pages fetched one minute apart into a single snapshot?
10. When should you choose keyset pagination, and when is offset pagination still appropriate?

## 20. Official documentation

- [Spring Data Couchbase — Couchbase repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `PagingAndSortingRepository`, `Page`/`Slice`, and notes on `@Query` with `Pageable`.
- [Spring Data — Defining query methods](https://docs.spring.io/spring-data/couchbase/reference/repositories/query-methods-details.html): `Pageable`, `Sort`, `Page`/`Slice`, and parameter constraints.
- [Couchbase SQL++ — ORDER BY clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/orderby.html): ordering, `ASC`/`DESC`, `NULLS FIRST/LAST`, and JSON types.
- [Couchbase SQL++ — LIMIT clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/limit.html): limiting row counts.
- [Couchbase SQL++ — OFFSET clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/offset.html): row-skipping mechanics.
- [Couchbase Server — Index pushdowns](https://docs.couchbase.com/server/current/indexes/index_pushdowns.html): index ordering and pagination pushdown conditions.
- [Couchbase Server — Early filters, order, and pagination](https://docs.couchbase.com/server/current/indexes/early-filters-and-pagination.html): query/index optimization strategies when direct pushdown does not apply.

Verify `@Query` behavior, `Sort`, `@Id` mapping, and query/index optimizations against the **actual Spring Data Couchbase, Couchbase Java SDK, and Couchbase Server versions** in your application. Optimization behavior comes from the query plan and cannot be inferred from the `Pageable` type alone.

> **Remember:** `Pageable` specifies **which page to fetch**; `Sort` specifies **what to order by**; `ORDER BY` with a unique tiebreaker creates **total order within each query**. When traversing multiple pages over mutating data, offsets can still drift; keyset usually lowers positional risk, yet does not create a snapshot on its own. Verify actual queries, sort keys, and indexes before promising stable results.
