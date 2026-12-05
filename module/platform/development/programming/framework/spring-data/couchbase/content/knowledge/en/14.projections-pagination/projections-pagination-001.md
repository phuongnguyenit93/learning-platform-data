# Fetching Only the Needed Fields Instead of Reading the Full Entity

In **Spring Data Couchbase**, a document may contain profile details, addresses, purchase history, settings, and many nested structures. However, a customer list page may only need the name and email. Returning the entire document for every row increases both network data transfer and JSON decoding plus object mapping work in the application.

The goal of this lesson in the **Projections and Pagination** chapter is to select the exact data each feature needs, using Spring Data projections and field-selective SQL++, while clearly distinguishing between **a Java object that exposes only a few properties** and **a Couchbase query that actually fetches only a few fields**.

After this lesson, you will be able to:

- Design projection interfaces and DTOs tailored to a screen or API.
- Write SQL++ queries that `SELECT` only the required fields, including the document ID when needed.
- Choose among repositories, SQL++ queries, KV, and the sub-document API based on the access pattern.
- Inspect the actual query and execution plan to verify that the optimization takes effect.
- Recognize issues involving indexes, pagination, nested data, consistency, and metadata.

## 1. The problem: a screen needs less than the stored document

Suppose the `customers` collection contains a document with key `customer::1042` and the following content:

~~~json
{
  "fullName": "Nguyen An",
  "email": "an@example.test",
  "active": true,
  "address": {
    "city": "Hanoi",
    "street": "..."
  },
  "preferences": {
    "language": "vi",
    "notifications": true
  },
  "purchaseHistory": [
    { "orderId": "O-001", "amount": 1250000 }
  ]
}
~~~

Different features have different requirements:

| Feature | Data actually needed |
| --- | --- |
| Customer list | ID, name, email |
| Profile details | ID, name, email, address, preferences |
| Active status check | ID and `active` |
| Update with concurrency control | Data to modify and appropriate CAS/metadata |

A list API returning the full `Customer` object can inadvertently expose both addresses and transaction history. Even if the controller layer later converts `Customer` into a small DTO, the extra data **may already have been read from Couchbase**.

Assuming 1,000 documents, each about 15 KB while the three displayed fields are about 250 B, the JSON payload size to transfer can drop from around 15 MB to 0.25 MB. This is only a quantitative example; actual savings depend on the query, indexes, compression, field sizes, and mapping approach.

## 2. Three levels of "fetching only needed fields"

The key point is determining **where field reduction takes place**.

| Approach | What is guaranteed | What needs verification |
| --- | --- | --- |
| Full entity then map to DTO | The API only outputs DTO fields | Couchbase may still have returned the entire document |
| Repository returning an interface/DTO projection | Calling code receives a leaner data shape | Does the generated query actually `SELECT` only those fields |
| SQL++ `SELECT` with an explicit field list | Query results contain only the selected expressions | Does the Query Engine still need to read documents from the Data Service |
| KV sub-document `lookupIn` | Reads specific paths by document key | Are missing fields, data types, and access permissions handled properly |

Two optimization dimensions must be distinguished:

1. **Less data returned:** SQL++ projecting only a few fields reduces payload size and mapping work.
2. **Less stored data read:** if the fields are covered by an index (covering index), the Query Engine can retrieve data directly from the index without a document `Fetch` step. Without a suitable index, the system may still have to read documents just to return a few fields.

Projection is therefore **the shape of the returned data**, whereas a covering index partly determines **query execution cost**.

## 3. Interface projections with Spring Data repositories

Suppose the application uses bucket `app`, scope `crm`, and collection `customers`. The Spring Data entity mapping the document can be declared as:

~~~java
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
    private String email;
    private boolean active;
    private Address address;

    // Constructor and getters/setters required by the mapping mechanism in use.
}
~~~

A **closed interface projection** declares only the accessors to be used:

~~~java
public interface CustomerSummary {
    String getId();
    String getFullName();
    String getEmail();
}
~~~

The repository can request returning the projection type instead of the entity:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<CustomerSummary> findByActiveTrue();

    <T> List<T> findByActive(boolean active, Class<T> projectionType);
}
~~~

Here:

- `findByActiveTrue()` is a derived query returning an interface projection.
- The generic method accepting `Class<T>` demonstrates **dynamic projection**; the caller can choose the result type at call time.
- Getters must match mapped properties. If the field name stored in JSON differs from the Java property name, check `@Field` and SQL++ aliases.
- Do not use a projection object as an entity that can be saved with `save`: this is a read-only data view, not a complete representation for updates.

**Performance note:** different versions of Spring Data Couchbase and different repository method types may construct queries differently. Looking only at the `CustomerSummary` return type is **not enough** to conclude that Couchbase omitted extra fields on the server side. Enable appropriate query logging and inspect the generated `SELECT` expressions; when precise control over returned data is needed, write SQL++ with an explicit field list.

### When to use a DTO or record?

A DTO fits when you want a clear API boundary, immutable objects, or a structure whose names do not match the entity:

~~~java
public record CustomerCardDto(
        String id,
        String fullName,
        String email
) {}
~~~

You can convert from a projection to a DTO in the service layer:

~~~java
List<CustomerCardDto> cards = repository.findByActiveTrue()
    .stream()
    .map(p -> new CustomerCardDto(
        p.getId(), p.getFullName(), p.getEmail()))
    .toList();
~~~

This conversion clarifies the returned data contract, **but by itself it does not dictate the query sent to Couchbase**. If using a class-based or record projection mapped directly by Spring Data, verify compatibility across constructors, property names, aliases, and the Spring Data version in use.

Do not use **open projections** based on SpEL expressions accessing `target` to claim that all unused fields will be excluded from the query: the framework may need additional source data to evaluate the expression. For simple computed values derived from already-selected getters, consider a default method on the interface; still verify the actual SQL++ query.

## 4. Explicitly projecting fields with SQL++

When you need to guarantee that the Query Service returns the exact shape for a screen, declare the fields directly in SQL++:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `app`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 20 OFFSET 0;
~~~

The results are objects of the form:

~~~json
[
  {
    "id": "customer::1042",
    "fullName": "Nguyen An",
    "email": "an@example.test"
  }
]
~~~

Points to keep in mind:

- `META(c).id` retrieves the **document key**; the key is not automatically inside the JSON body. Alias it `AS id` if the projection has `getId()`.
- `AS fullName` and `AS email` align the result field names with getters/DTOs. Mapping also depends on converter configuration and entity annotations.
- `SELECT c.*` or `SELECT c` can pull in every field in the document; `SELECT *` is also not the right choice for an API needing only three fields.
- Avoid `SELECT RAW` if the mapping layer expects an object containing aliases, because `RAW` changes the result shape.
- `ORDER BY` includes both name and ID so the ordering has a tiebreaker when multiple customers share the same name. This is especially useful for pagination, although inserts/deletes between queries can still cause `OFFSET` drift.

### Putting SQL++ into a repository

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    @Query("""
        SELECT META(c).id AS id,
               c.fullName AS fullName,
               c.email AS email
        FROM `app`.`crm`.`customers` AS c
        WHERE c.active = $1
        ORDER BY c.fullName, META(c).id
        LIMIT $2 OFFSET $3
        """)
    List<CustomerSummary> findSummaries(
            boolean active, long limit, long offset);
}
~~~

The example `findSummaries(true, 20, 0)` uses positional parameters `$1`, `$2`, and `$3`. In a real project, replace the keyspace path with the application's configured bucket/scope/collection; if one collection holds multiple document types, ensure type filtering aligns with Spring Data's discriminator strategy (typically involving the `_class` field). A hand-written query may need to include that condition.

When using custom `@Query`, verify with integration tests that results map to the projection/DTO in the **actual Spring Data Couchbase version**. Pay particular attention to alias names, the `id` field, nested properties, `null` values, and mapping annotations.

### With reactive applications

If the system uses WebFlux or an asynchronous pipeline, a reactive repository can keep the same projection type:

~~~java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    @Query("""
        SELECT META(c).id AS id,
               c.fullName AS fullName,
               c.email AS email
        FROM `app`.`crm`.`customers` AS c
        WHERE c.active = TRUE
        """)
    Flux<CustomerSummary> findActiveSummaries();
}
~~~

`Flux` allows consuming results in a reactive pipeline; **reactive does not automatically reduce the number of fields or make the query lighter**. The payload savings in this example come from the explicit `SELECT`. For large datasets, you must still limit result counts or paginate and consider backpressure and timeouts.

## 5. Accessing a single document by key: consider sub-document

When you already have the document key, KV access is usually a better fit than a conditional SQL++ query. However, a KV call fetching the full document still reads the document body even if the Java class only needs two fields.

The Couchbase Java SDK provides **sub-document lookup** to retrieve specific paths:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import java.util.List;

LookupInResult result = collection.lookupIn(
    "customer::1042",
    List.of(
        LookupInSpec.get("fullName"),
        LookupInSpec.get("email")
    )
);

String fullName = result.contentAs(0, String.class);
String email = result.contentAs(1, String.class);
~~~

`collection` here is a **Couchbase Java SDK** object, not Spring Data's `@Collection` annotation. This is a useful option when you want a few fields by key without needing the Query Service or a secondary index. In return, the application must manage SDK/result mapping directly or wrap the call in a custom repository/service.

If a path does not exist or has a different type than expected, handle sub-document read errors appropriately. When accessing arrays, large maps, or nested paths, the actual bytes transferred depend on the structure and the requested paths.

## 6. Indexes decide whether the document body must be read

For example, create a secondary index serving the filter predicate and the two output fields:

~~~sql
CREATE INDEX ix_customer_active_name_email
ON `app`.`crm`.`customers` (active, fullName, email);
~~~

Then inspect the execution plan:

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `app`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 20;
~~~

If the index covers both the filter expressions and the fields required by the query, the Query Engine **can** use a covering index. In the `EXPLAIN` output, look for `covers`/index scan details and check whether a `Fetch` step is present. Do not assume an index is covering just because the fields are listed in `CREATE INDEX`: `WHERE` expressions, `ORDER BY`, metadata, partitioning, and optimizer choices all affect the plan.

Nor should you create an index covering every column for every API. Wider indexes consume more storage, increase update overhead, and can degrade write performance. Add indexes only when query frequency, execution plans, and measured metrics justify the need.

| Case | Work potentially saved | Limitation |
| --- | --- | --- |
| `SELECT` three fields, non-covering | Network and result JSON mapping | May still require document `Fetch` |
| `SELECT` three fields, covering | Network, mapping, and may avoid `Fetch` | Increases secondary index maintenance cost |
| KV full-document get | Fast, simple key-based access path | Still transfers the full body |
| KV `lookupIn` two paths | Transfers/reads two values by key | Does not support arbitrary conditional search |

## 7. Pagination when data is already narrowly projected

Projection shrinks the size of **each row**; it does not limit **the number of rows** on its own. You must combine it with record limits:

- `LIMIT` and `OFFSET` are easy to use for small pages, but large `OFFSET` values can force the engine to process many records before returning the page.
- For long lists, consider **keyset pagination** based on a stable sort pair, such as `fullName` and document key. The next-page predicate must match `ORDER BY` exactly and be backed by an appropriate index.
- If the UI only needs a "Load more" button, fetching `pageSize + 1` records to know whether a next page exists can avoid the cost of a separate `COUNT(*)` query. If total page count is required, you still have to weigh the cost of obtaining the total.
- Concurrent writes can alter data between page fetches. Projection does not by itself prevent duplicate or skipped rows, and SQL++ index scan consistency can affect data freshness after writes.

Conceptual example for the next page using the (`lastName`, `lastId`) pair:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `app`.`crm`.`customers` AS c
WHERE c.active = TRUE
  AND (
       c.fullName > $lastName
       OR (
           c.fullName = $lastName
           AND META(c).id > $lastId
       )
  )
ORDER BY c.fullName, META(c).id
LIMIT $pageSize;
~~~

This is a **conceptual SQL++ pattern**; named parameter binding, index strategy, and `NULL`/`MISSING` values must be aligned with the project's SDK/framework. With continuously changing datasets, keyset pagination is usually more stable than offset pagination, though it does not automatically create a consistent snapshot across calls.

## 8. Common pitfalls and how to handle them

### "Returning an interface projection means querying fewer fields"

Not necessarily. Inspect the generated SQL++. For predictable payload optimization, use an explicit `SELECT` and verify the results in a real runtime environment.

### "Selecting only two fields guarantees no document reads"

Incorrect. Without a covering index, the system may read the document before projecting the result. Use `EXPLAIN`/query profiling and monitor latency, scanned item counts, and index costs.

### "The ID field is inside the JSON"

The document key lives in metadata. When writing SQL++ manually, fetch it via `META(alias).id` if needed. CAS, expiration/TTL, and other metadata also do not automatically appear in data projections; CAS-based update flows must gather the appropriate metadata rather than inferring it from a regular read projection.

### "A projection can be saved back as an entity"

You should not. A projection is usually an incomplete view; calling `save` from an object missing fields can write incomplete data or lose information if mapped improperly. Use entities, conditional updates, sub-document mutations, and appropriate CAS for the business logic.

### "A missing field and a null field are the same"

In SQL++, there is a distinction between `MISSING` and `NULL`. An alias may be omitted from the result if the expression evaluates to `MISSING`; getters or DTOs using primitive types can throw errors or silently receive default values. Test with real data containing missing fields, `null`, and mismatched types; use explicit fallbacks if required by the API contract.

### "Projections also replace access control"

No. Returning only a few fields helps limit accidental data exposure, but it does not replace bucket/scope/collection permissions, service-layer access control, or query execution privileges. Avoid exposing sensitive fields through a projection just because a getter is declared.

### "Reactive projections are always faster"

Reactive primarily changes how results are consumed and how execution flow is managed. IO optimization on the Couchbase side still comes from choosing the right access path, `SELECT`, indexes, and page size.

## 9. Adoption and verification workflow

1. **Define the data contract:** list the fields the screen or API truly needs, including the ID and fields used for sorting.
2. **Choose the tool:** repository projection when favoring Java representation; SQL++ with explicit `SELECT` when payload control is needed; `lookupIn` when you already have the key and need only a few paths.
3. **Verify mapping results:** ensure aliases match getters/constructors; test missing fields, `null` values, nested objects, and document keys.
4. **Observe executed queries:** inspect the actual `SELECT` field list, record counts, execution time, and response size.
5. **Analyze indexes:** use `EXPLAIN`/profiling to identify `Fetch`, `covers`, and causes of slow queries; add indexes only with evidence.
6. **Measure under the same workload:** compare p95 latency, bytes transferred, application resources, scanned item counts, and write overhead before and after the change.
7. **Verify correctness:** stable pagination, post-write freshness (appropriate scan consistency), data permissions, and CAS-based update cases.

**Practical decision example:** a page listing 20 customers uses SQL++ selecting ID, name, email, and `LIMIT 20`; a detail page can read the full entity; and a task looking up an email by document key should consider sub-document lookup. Each approach serves a different read need.

> **Remember:** Projection defines *what data you want to see*. SQL++ `SELECT` defines *which fields the server returns*. Covering indexes and KV sub-document decide *whether full document reads can be avoided at the data access layer*. Check all three levels before concluding that the application is optimized.
