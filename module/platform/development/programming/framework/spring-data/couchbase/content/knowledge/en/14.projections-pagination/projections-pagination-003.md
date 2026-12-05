# Field Aliases and Custom SQL++ Result Mapping

In **Spring Data Couchbase**, a SQL++ query can return a full document, a subset of fields, nested objects, computed expressions, or scalar values. Each selection style produces a different **JSON result shape**. If a field alias does not match the Java type used to receive the result, the application may encounter getters returning `null`, DTOs missing fields, missing document keys, or type conversion errors.

This lesson in the **Projections and Pagination** chapter stays within building a Couchbase access layer with Spring Data using entity mapping, repositories, `CouchbaseTemplate`, and SQL++. The focus is understanding **which keys SQL++ actually returns**, distinguishing entity-oriented results from custom projection/DTO results, and verifying mapping rules on the Spring Data Couchbase version in use.

After this lesson, you will be able to:

- Distinguish `SELECT *`, `SELECT c.*`, `SELECT field AS alias`, and `SELECT RAW`.
- Map Couchbase fields stored in `snake_case` to `camelCase` Java properties using explicit aliases.
- Retrieve the document key via `META()` without confusing it with an `id` field in the body.
- Choose among interface projections, DTOs/records, scalar results, and manual mappers from the Couchbase Java SDK.
- Handle `MISSING`, `NULL`, nested objects, arrays, aggregate expressions, and duplicate aliases.
- Combine aliases with pagination, indexes, CAS, and integration tests.

## 1. Running example

Suppose bucket `shop`, scope `crm`, and collection `customers` contain a document with key `customer::42`:

~~~json
{
  "full_name": "Tran Minh",
  "email_address": "minh@example.test",
  "active": true,
  "address": {
    "city": "Da Nang",
    "street": "Street A"
  },
  "orders": [
    { "orderId": "O-1001", "total": 750000 }
  ],
  "_class": "com.example.Customer"
}
~~~

Here `_class` illustrates the document classification field that Spring Data may use; its exact value depends on the project's configuration. **The document key `customer::42` is metadata, not automatically inside the JSON body**.

A Spring Data entity can declare a stored field name different from the Java property name:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Customer {
    @Id
    private String id;

    @Field("full_name")
    private String fullName;

    @Field("email_address")
    private String email;

    private boolean active;
    private Address address;

    // Constructor and accessors for the application's mapping mechanism.
}
~~~

`@Field("full_name")` causes the Java property `fullName` to be stored under the JSON key `full_name`. When writing SQL++ manually, you access the **actual stored field name** such as `c.full_name`, then use `AS fullName` if you want the row to have key `fullName`.

Suppose the list API needs a record:

~~~java
public record CustomerCard(
        String id,
        String fullName,
        String email,
        String city
) {}
~~~

The goal of the query will be to return an object like this:

~~~json
{
  "id": "customer::42",
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "city": "Da Nang"
}
~~~

## 2. Two kinds of aliases in SQL++

~~~sql
SELECT c.full_name AS fullName,
       c.email_address AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

There are two distinct roles:

1. `AS c` in `FROM` sets the **document source alias**, used to distinguish sources and traverse paths such as `c.field`, `c.address.city`, or `META(c).id`.
2. `AS fullName` and `AS email` in `SELECT` set the **output key names** of each JSON row. These are the names Java code or converters may need to read.

Result:

~~~json
[
  {
    "fullName": "Tran Minh",
    "email": "minh@example.test"
  }
]
~~~

Aliases apply only to the **query result**; they do not rename the field stored in Couchbase. Nor do they automatically alter the entity's `@Field` annotations.

### Implicit aliases and explicit aliases

SQL++ typically takes the last segment of a field path as an implicit name:

~~~sql
SELECT c.full_name, c.address.city
FROM `shop`.`crm`.`customers` AS c;
~~~

The two output keys are `full_name` and `city`, respectively. However, computed expressions such as `UPPER(c.full_name)` or `COUNT(1)` may receive auto-generated aliases like `$1`. You should not rely on auto-generated names for DTO mapping.

Use explicit aliases whenever renaming fields, traversing nested paths, computing expressions, aggregating, reading metadata, or selecting two fields that could collide. For alias names containing spaces, hyphens, or reserved keywords, SQL++ requires appropriate identifier escaping syntax; in Java contracts, it is usually best to choose simple, stable aliases like `customerName`.

## 3. Result shapes: `SELECT *`, `SELECT c.*`, aliased `SELECT`, and `RAW`

The four queries below are not equivalent to a mapper.

### 3.1. `SELECT *`: the body wrapped under the source alias

~~~sql
SELECT *
FROM `shop`.`crm`.`customers` AS c
WHERE META(c).id = "customer::42";
~~~

The result row has the shape:

~~~json
{
  "c": {
    "full_name": "Tran Minh",
    "email_address": "minh@example.test",
    "active": true,
    "address": { "city": "Da Nang", "street": "Street A" },
    "orders": [],
    "_class": "com.example.Customer"
  }
}
~~~

The `orders` value is abbreviated in the example. If using the Java SDK's `rowsAsObject()`, you must access `row.getObject("c")` to read the body; `row.getString("full_name")` at the root will not match.

### 3.2. `SELECT c.*`: body fields at the root

~~~sql
SELECT c.*
FROM `shop`.`crm`.`customers` AS c
WHERE META(c).id = "customer::42";
~~~

Result:

~~~json
{
  "full_name": "Tran Minh",
  "email_address": "minh@example.test",
  "active": true,
  "address": { "city": "Da Nang", "street": "Street A" },
  "orders": [],
  "_class": "com.example.Customer"
}
~~~

The body fields are flattened to the root; the document key and CAS **do not automatically appear** as JSON fields `id`/`cas`. `SELECT c.*` still fetches all body fields and does not satisfy the requirement to return only a few fields.

### 3.3. `SELECT expr AS alias`: a row object designed by the application

~~~sql
SELECT META(c).id AS id,
       c.full_name AS fullName,
       c.email_address AS email,
       c.address.city AS city
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

Result:

~~~json
{
  "id": "customer::42",
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "city": "Da Nang"
}
~~~

This shape is well suited for manual mapping to `CustomerCard`; it is also the shape to verify when using Spring Data interface or DTO projections.

### 3.4. `SELECT RAW`: each row is a value, not a keyed object

~~~sql
SELECT RAW c.email_address
FROM `shop`.`crm`.`customers` AS c
WHERE META(c).id = "customer::42";
~~~

Result at the row-set level:

~~~json
[
  "minh@example.test"
]
~~~

`RAW` (equivalent keywords `ELEMENT` and `VALUE`) strips the object wrapper holding aliases and applies to **a single expression**. It cannot be used with a multi-expression list or `*` in the same way as `SELECT field1, field2`.

| SELECT expression | Typical single row | Appropriate mapper type |
| --- | --- | --- |
| `SELECT * FROM ... AS c` | `{"c": {"full_name": "..."}}` | Read nested object under key `c` |
| `SELECT c.* FROM ... AS c` | `{"full_name": "..."}` | Read body object at root |
| `SELECT c.full_name AS fullName` | `{"fullName": "..."}` | Object mapper, DTO/projection |
| `SELECT RAW c.full_name` | `"Tran Minh"` | Scalar mapper |
| `SELECT COUNT(1) AS total` | `{"total": 42}` | Object mapper holding a numeric value |

**Rule:** before choosing a conversion API, confirm **whether a row is an object or a scalar** and what the keys in that object are named.

## 4. Which aliases match Java properties?

Suppose an interface projection:

~~~java
public interface CustomerNameView {
    String getFullName();
    String getEmail();
}
~~~

And a record:

~~~java
public record CustomerNameDto(String fullName, String email) {}
~~~

A query whose result has matching key names:

~~~sql
SELECT c.full_name AS fullName,
       c.email_address AS email
FROM `shop`.`crm`.`customers` AS c;
~~~

Here you need to distinguish **four names**:

| Layer | Example |
| --- | --- |
| Stored field name in JSON | `full_name` |
| Java entity property | `fullName` |
| Getter / record component name | `getFullName()` / `fullName` |
| Key name returned by SQL++ | `AS fullName` produces key `fullName` |

Setting `AS fullName` makes the result easy to align with the DTO. However, **it does not mean every Spring Data Couchbase version and every repository query type can automatically construct a class/record DTO from this result**. How Spring Data uses entity metadata, converters, constructors, and alias names must be tested on the exact version.

### Name collisions across multiple expressions

If an order document has both `customer.name` and `seller.name`:

~~~sql
SELECT o.customer.name AS customerName,
       o.seller.name AS sellerName
FROM `shop`.`crm`.`orders` AS o;
~~~

Using independent `AS` aliases avoids both values collapsing onto the implicit name `name`. With JOINs or multiple sources, source aliases such as `c` and `o` are even more critical. A good convention is that **every expression in a row has a unique alias** and each DTO property corresponds to one alias.

## 5. Document key, CAS, TTL, and type discriminator

### 5.1. The key is in `META(c).id`

~~~sql
SELECT META(c).id AS id,
       c.full_name AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

`c.id` reads only a **body field `id`** if one exists. `META(c).id` is the document key. The two values can differ, so never substitute one for the other by assumption.

### 5.2. CAS is metadata, not an ordinary display field

Couchbase uses CAS for concurrency-controlled updates. SQL++ can select metadata:

~~~sql
SELECT META(c).id AS id,
       META(c).cas AS cas,
       c.full_name AS fullName
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

To use CAS on a write path, verify the **representation type, numeric conversion precision, and CAS pass-back rules** on the actual Server/SDK. Never take a CAS value that was rounded through an intermediate numeric type to perform an update. When you have the document key, KV get/mutation is usually the direct API path for using CAS.

TTL/expiration is also separate metadata and does not automatically appear in a DTO just because ID and name are returned. If an administrative task requires TTL, read it via the API/metadata supported by the running version.

### 5.3. Entity type filtering in a shared collection

Spring Data can store entity classification metadata, usually involving the `_class` field. A repository query targeting one entity must filter to the right document type to avoid receiving data belonging to other entities in the same collection.

When writing custom `@Query` with minimal SQL++, do not assume the type discriminator condition will automatically be injected into every query. Inspect the actual SQL++ sent and add the appropriate filter for your project's model.

## 6. Explicit SQL++ combined with the Couchbase Java SDK

This is an easy-to-control approach when you want to map **any custom row** to a DTO/record.

### 6.1. Query with aliases and parameters

~~~sql
SELECT META(c).id AS id,
       c.full_name AS fullName,
       c.email_address AS email,
       IFMISSINGORNULL(c.address.city, "") AS city
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = $active
ORDER BY c.full_name, META(c).id
LIMIT $limit;
~~~

`IFMISSINGORNULL` is just an illustrative business choice here: converting both `MISSING` and `NULL` into an empty string. If the API needs to preserve the distinction between missing and null, do not use such a fallback.

### 6.2. Converting rows to records with `rowsAsObject()`

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import java.util.List;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public record CustomerCard(
        String id, String fullName, String email, String city) {}

// Illustrative method inside a data access class that already holds Cluster.
public List<CustomerCard> findActiveCards(Cluster cluster, int limit) {
    String statement = """
        SELECT META(c).id AS id,
               c.full_name AS fullName,
               c.email_address AS email,
               IFMISSINGORNULL(c.address.city, "") AS city
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.active = $active
        ORDER BY c.full_name, META(c).id
        LIMIT $limit
        """;

    JsonObject parameters = JsonObject.create()
            .put("active", true)
            .put("limit", limit);

    QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(parameters));

    return result.rowsAsObject().stream()
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("fullName"),
                    row.getString("email"),
                    row.getString("city")))
            .toList();
}
~~~

These are **illustrative declarations and methods**; place the record, method, and imports in the appropriate Java classes/files in your application.

Explanation:

- `Cluster.query(...)` executes the SQL++ statement; `QueryResult.rowsAsObject()` returns a list of `JsonObject` instances when rows are objects.
- `row.getString("fullName")` reads the **output alias**. Calling `row.getString("full_name")` will not match this query.
- `queryOptions().parameters(...)` binds data values safely; there is no need for string concatenation to pass `active` and `limit` into SQL++.
- Bucket/scope/collection and field names are **identifiers** and must never be spliced from arbitrary user input into SQL++. They must come from trusted configuration with proper escaping syntax.
- If fields are required, check presence, type, and value before constructing the record; do not rely solely on a method returning `String`.

This approach fits result rows with expressions, complex aliases, or shapes where Spring Data Couchbase's direct DTO projection support has not been verified.

## 7. Distinguishing `MISSING` and `NULL` during mapping

A document may:

- Have `email_address` with a string value.
- Have `email_address: null`.
- Lack the `email_address` key entirely (evaluated as `MISSING` in SQL++).

Consider the query:

~~~sql
SELECT c.email_address AS email,
       IFMISSINGORNULL(c.email_address, "(none)") AS displayEmail
FROM `shop`.`crm`.`customers` AS c;
~~~

A row whose `email` field is `NULL` will contain `email: null`. If the source is `MISSING`, the `email` key may be absent from the row. Meanwhile, `displayEmail` will carry the fallback value in both scenarios.

With `JsonObject`, use `row.containsKey("email")` to check key presence, then inspect the value when the key is present. If you only call `getString("email")` without checking, both situations may collapse to the same Java `null`.

SQL++ functions provide different fallback semantics:

| Function | Handling of `MISSING` | Handling of `NULL` |
| --- | --- | --- |
| `IFMISSING(expr, fallback)` | Applies fallback | Keeps `NULL` |
| `IFNULL(expr, fallback)` | Leaves `MISSING` untouched | Applies fallback |
| `IFMISSINGORNULL(expr, fallback)` | Applies fallback | Applies fallback |

Choose the function according to the **data contract**, not just mapper convenience. If the original data is numeric, do not use a string fallback that causes the DTO to receive the wrong JSON type.

## 8. Nested objects and arrays require matching result types

### Flat DTO from a nested path

~~~sql
SELECT META(c).id AS id,
       c.full_name AS fullName,
       c.address.city AS city
FROM `shop`.`crm`.`customers` AS c;
~~~

Row:

~~~json
{"id": "customer::42", "fullName": "Tran Minh", "city": "Da Nang"}
~~~

This structure matches `record CustomerCity(String id, String fullName, String city)`.

### Nested DTO

~~~sql
SELECT META(c).id AS id,
       c.full_name AS fullName,
       {"city": c.address.city} AS address
FROM `shop`.`crm`.`customers` AS c;
~~~

Row:

~~~json
{
  "id": "customer::42",
  "fullName": "Tran Minh",
  "address": {"city": "Da Nang"}
}
~~~

An explicit mapper can call `row.getObject("address")` and then read `city`. If the application chooses a nested interface projection, verify that the framework creates the nested proxy properly and whether the query fetches extra unrequested fields.

### Array results

~~~sql
SELECT META(c).id AS id,
       ARRAY o.orderId FOR o IN c.orders END AS orderIds
FROM `shop`.`crm`.`customers` AS c;
~~~

Sample row:

~~~json
{
  "id": "customer::42",
  "orderIds": ["O-1001"]
}
~~~

This is a JSON array; the DTO should represent it as `List<String>` (or another suitable collection type), not force it into a single string. Check for missing `orders` and bound array sizes to avoid oversized payloads.

## 9. Aggregate queries and scalar values

Not every query has to produce an entity or multi-field DTO.

~~~sql
SELECT COUNT(1) AS total
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

Result:

~~~json
[
  {"total": 42}
]
~~~

Reading with the SDK when the row is an object:

~~~java
QueryResult result = cluster.query("""
    SELECT COUNT(1) AS total
    FROM `shop`.`crm`.`customers` AS c
    WHERE c.active = TRUE
    """);

long total = result.rowsAsObject().get(0).getLong("total");
~~~

If using `SELECT RAW COUNT(1)`, each row is a number; use an appropriate scalar decoding API, such as `result.rowsAs(Long.class)` in a compatible Java SDK, instead of `rowsAsObject()`.

For `SUM`/`AVG`, check the actual JSON type, `NULL` behavior, numeric limits, precision, and business requirements. Do not coerce monetary amounts into floating-point types and assume exact precision. Use explicit aliases like `totalAmount` rather than relying on implicit names.

## 10. Spring Data `@Query`: when to return entities, when to return views?

### Queries used to reconstruct entities

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND active = $1")
    List<Customer> findActiveCustomers(boolean active);
}
~~~

`#{#n1ql.selectEntity}` is designed by Spring Data Couchbase to select the fields and metadata needed for the **full entity**, typically including document ID and CAS. `#{#n1ql.filter}` adds the entity classification predicate per Spring Data's mapping.

Do not use `selectEntity` and claim the query loads only a few fields. Conversely, do not use a `SELECT` that fetches only three columns while asking the framework to build a full entity and later saving it back, as this easily leads to missing fields and unintended data overwrites.

### Custom queries returning an interface or DTO

A result row with aliases such as:

~~~sql
SELECT META(c).id AS id,
       c.full_name AS fullName,
       c.email_address AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

can correspond to an interface:

~~~java
public interface CustomerListView {
    String getId();
    String getFullName();
    String getEmail();
}
~~~

However, whether `@Query` can directly return an interface projection or DTO record **depends on the version, query path, and converters of Spring Data Couchbase**. Spring Data Commons describes general projection forms, but does not guarantee that every custom SQL++ row will always materialize into an arbitrary class.

Before using it in production, verify that:

1. `getId()` receives the document key properly via `META(c).id AS id`.
2. `getFullName()` reads the source field `full_name` aliased as `fullName`.
3. The DTO/record shape is constructed with the right constructor and parameter types.
4. `NULL`, `MISSING`, nested objects, arrays, and computed expressions have clear rules.
5. The custom query filters the right document type in a shared collection.
6. The actual SQL++ sent to the Server carries the intended projection.
7. The same behavior holds for the synchronous or reactive access path used in the application.

If the automatic mapper does not support the result shape, use a custom repository/SDK mapper or a test-verified template mechanism. Conversion code becomes clearer and error diagnosis is simpler.

## 11. `CouchbaseTemplate` and reactive APIs do not change alias semantics

`CouchbaseTemplate` manages many access operations and document mapping via Spring Data; `ReactiveCouchbaseTemplate` provides the reactive counterpart. They are useful for reusing configured converters and collection settings, but you must verify **which query APIs handle entities and which allow custom rows/DTOs** in the version in use.

Reactive repositories or the reactive SDK do not automatically make SQL++ return fewer fields. Payload reduction comes from `SELECT`, while avoiding reading document bodies can involve covering indexes. With WebFlux, keep the pipeline reactive and avoid blocking threads with `block()` out of context.

Flows involving CAS-based updates, TTL, or read-after-write need appropriate APIs and consistency settings; a read-only projection DTO does not automatically supply full metadata or consistency guarantees.

## 12. Aliases and pagination

Example API returning 20 customers per page:

~~~sql
SELECT META(c).id AS id,
       c.full_name AS fullName,
       c.email_address AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.full_name, META(c).id
LIMIT $pageSize OFFSET $offset;
~~~

Points to note:

- `ORDER BY` uses the source expression `c.full_name`; the alias `fullName` is for the output row.
- `META(c).id` serves as the secondary tiebreaker when multiple customers share a name.
- `LIMIT`/`OFFSET` values can be bound via the SDK/query API.
- Large offsets can be expensive because the Query Engine must process many rows before returning the page; long lists can use keyset pagination on the name and document key pair.
- Inserts or deletes during pagination can cause offset drift. Aliases do not automatically create a consistent snapshot.
- Result freshness after writes relates to query scan consistency and must be chosen per application requirements.

## 13. Aliases are not synonymous with covering indexes

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.full_name AS fullName,
       c.email_address AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.full_name, META(c).id
LIMIT 20;
~~~

A query returning few fields may still have to `Fetch` documents from the Data Service. If a secondary index contains enough data for filtering, sorting, and projection, the Query Engine **can** use a covering index and avoid some document reads. Inspect `EXPLAIN`, `covers`, and `Fetch` rather than inferring from DTO names or aliases.

Wide indexes help some queries but increase storage and write overhead. Measure scanned items, response bytes, p95 latency, and write overhead before changing indexes.

| Claim to prove | Evidence |
| --- | --- |
| API returns the right shape | Actual JSON rows and mapper tests |
| Payload has few fields | Actual SQL++ `SELECT` statement, response size |
| Query can avoid document reads | `EXPLAIN`/profiling plan, `covers`/`Fetch` |
| Query stays stable across pages | Tests with duplicate sort keys and concurrent changes |
| Accurate data right after writes | Consistency tests for the query/read path |

## 14. Common errors and fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `row.getString("fullName")` returns null | Query selected only `full_name` | Add `AS fullName`; inspect raw JSON row |
| `row.getString("id")` has no value | Only `SELECT c.*`, key is not in body | Select `META(c).id AS id` |
| Result has wrapper `{"c": {...}}` | Used `SELECT *` with source `AS c` | Select `c.*` or an expression list |
| `rowsAsObject()` fails/mismatches | Used `SELECT RAW` producing scalars | Choose a scalar reading method |
| `city` field is absent | `address.city` is `MISSING` | Define fallback or nullable handling |
| One of two `name` fields disappears | Likely implicit name collision from multiple sources | Assign distinct aliases |
| DTO mapping fails | Incompatible type/alias/constructor/converter | Test on exact version or use manual mapper |
| Row matches DTO yet query is slow | Missing covering index, costly sort/filter | Run `EXPLAIN` and measure workload |
| Wrong entity type | `@Query` missing discriminator filter | Add appropriate type filter predicate |
| CAS read as an unsafe value | Type coercion lost precision | Use appropriate metadata/CAS API |

### Assumptions to avoid

- **"Aliases change stored data"** — aliases in `SELECT` only name keys in the result row.
- **"`SELECT *` is the same as `SELECT c.*`"** — one wraps the source, the other flattens body fields to the root.
- **"Matching Java DTO names guarantees Spring Data maps it"** — depends on version and query mechanism; test it.
- **"Returning only three fields means documents are no longer accessed"** — check indexes and execution plans.
- **"A projection has enough information to update"** — projections typically omit fields and metadata; do not save them as full entities.

## 15. Adoption and testing workflow

1. **Define the output contract:** key names, data types, required/optional fields, and needed metadata.
2. **Cross-check entity mapping:** `@Field`, `@Id`, discriminator, and stored document field names.
3. **Design SQL++:** explicit aliases, object vs. scalar result, `NULL`/`MISSING` rules, and query parameters.
4. **Run the query directly:** inspect raw JSON rows and verify ID, nested paths, aliases, and numeric types.
5. **Choose the mapping path:** entity converters for full entities; integration-tested projections/DTOs; SDK/custom mappers for custom rows needing exact control.
6. **Test edge data:** missing fields, `null`, wrong types, colliding field names, body ID differing from document key, and large arrays.
7. **Test pagination:** stable sorting with a tiebreaker, row limits, and appropriate consistency.
8. **Test permissions:** verify the query accesses the right scope/collection and public DTOs omit sensitive data.
9. **Evaluate indexes:** `EXPLAIN` and measurements from real workloads before adding new indexes.
10. **Package tests:** run against the Server, Couchbase SDK, and Spring Data Couchbase versions matching production.

### Hands-on exercise

Build the `GET /customers/active` API returning:

~~~json
{
  "id": "customer::42",
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "city": "Da Nang"
}
~~~

Requirements:

- Documents store `full_name`, `email_address`, and `address.city`, while the key lives in metadata.
- Write SQL++ with `META(c).id` and explicit aliases for every field.
- Create test cases for a complete document, missing `address`, and `email_address: null`.
- Explicitly decide which fields need fallbacks; write a mapper from `rowsAsObject()` to `CustomerCard`.
- Run the same data with `SELECT *`, `SELECT c.*`, and `SELECT RAW c.email_address` to observe shape differences.
- Sort by name then ID, limit to 20 rows; inspect `EXPLAIN` to see whether `Fetch` is present.
- If trying direct repository DTO returns, record integration test results and exact dependency versions.

Self-check questions:

1. What roles do `AS c` in `FROM` and `AS fullName` in `SELECT` play?
2. Why is `c.id` not always equal to the document key?
3. When using `SELECT RAW COUNT(1)`, does the result still have the `total` key?
4. With `@Field("full_name")`, should hand-written SQL++ select `c.fullName` or `c.full_name`?
5. Why does automatic DTO mapping need dedicated integration tests for Spring Data Couchbase?
6. Why does selecting few fields in `SELECT` not prove that the Query Engine avoids reading documents?

## 16. Official references

- [Couchbase SQL++ — SELECT Clause](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectclause.html): aliases, `SELECT *`, `SELECT RAW`, and result field names.
- [Couchbase SQL++ — Conditional Functions for Unknowns](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/condfununknown.html): `IFMISSING`, `IFNULL`, `IFMISSINGORNULL`.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `QueryResult`, `rowsAsObject()`, and parameter binding.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, `#n1ql.selectEntity`, `#n1ql.filter`.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Field`, entity converters.
- [Spring Data — Projections](https://docs.spring.io/spring-data/couchbase/reference/repositories/projections.html): general projection mechanisms; cross-check against the actual module and version in use.

> **Remember:** An alias is **the key-naming contract of a SQL++ row**. `SELECT` determines shape and payload; `META()` provides the document key and metadata; converters or mappers determine how Java objects are constructed. Verify all three layers before optimizing or using results for critical business operations.
