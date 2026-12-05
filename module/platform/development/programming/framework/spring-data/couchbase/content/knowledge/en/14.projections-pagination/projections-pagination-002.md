# Interface and DTO Projections Based on Actual Support

In applications using **Spring Data Couchbase**, repositories typically return entities representing the entire document. Yet a list API may only need ID, name, and email; a report may need a few statistical values; and only a detail screen needs the full object. A **projection** is a way to describe a *data view* tailored to each feature.

What must be understood accurately is that **Spring Data Commons describes many projection forms, whereas how Spring Data Couchbase executes queries and maps results must be verified on the version in use**. Having a repository method declare a smaller return type does not by itself prove that Couchbase only reads and sends back those fields.

This lesson in the **Projections and Pagination** chapter, within the scope of building the Couchbase access layer with Spring Data (document mapping, repositories, `CouchbaseTemplate`, and SQL++), focuses on three questions:

1. When should you choose an **interface projection** (closed, nested, open, dynamic)?
2. When should you choose a **DTO/record**, and what conditions should be tested before letting a repository return a DTO directly?
3. How do you prove that a Couchbase query actually fetches only the required fields and that mapping handles ID, missing values, and nested data properly?

## 1. Starting from a concrete document

Suppose the application uses bucket `shop`, scope `crm`, collection `customers`; the document key is `customer::42`:

~~~json
{
  "fullName": "Tran Minh",
  "email": "minh@example.test",
  "active": true,
  "address": {
    "city": "Da Nang",
    "street": "Street A"
  },
  "preferences": {
    "language": "vi",
    "promotions": false
  },
  "orders": [
    { "code": "O-1001", "total": 750000 }
  ]
}
~~~

The entity mapped with Spring Data Couchbase:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class Customer {
    @Id
    private String id;

    private String fullName;
    private String email;
    private boolean active;
    private Address address;

    // Constructor, getters/setters, and other fields as needed.
}

public class Address {
    private String city;
    private String street;

    // Getters/setters.
}
~~~

Here `id` is the **document key**, not necessarily stored in the JSON body; Spring Data manages ID mapping via metadata. This example omits bucket/scope/collection configuration to focus on projections; a project must specify the corresponding collection through configuration or appropriate annotations.

Business requirements:

| Usage point | Fields to return | Appropriate data type |
| --- | --- | --- |
| Customer list | ID, full name, email | Closed interface or DTO |
| City selection | Name, city | Nested interface or flat DTO |
| Public API | ID, display name | DTO/record defining a clear contract |
| Full editing | Entity, metadata/CAS per business rules | Entity or controlled update operation |
| `COUNT` statistics | An integer | Scalar result, no entity needed |

You should not use the same full type for every purpose simply because the default repository returns `Customer`.

## 2. Distinguishing Spring Data capabilities from Couchbase efficiency

Three layers must be evaluated separately:

- **Java shape:** whether the consumer receives an interface proxy, DTO/record, or entity.
- **Query payload:** whether the SQL++ statement `SELECT`s only needed columns or selects the entire document.
- **Execution path:** whether the Query Engine can read from a covering secondary index (*covering index*) or must `Fetch` the document; for key-based access, KV/sub-document may be considered.

| Option | Main benefit | Must not be assumed by default |
| --- | --- | --- |
| Closed interface projection | Clear getters, reduces fields exposed in code | That the Couchbase repository automatically generates a minimal `SELECT` |
| Nested interface projection | Accesses nested structures via interfaces | That only the nested fields are loaded from Couchbase |
| Open interface projection (SpEL) | Computes display fields from the source object | That the query can be optimized from the getter list |
| DTO/record returned directly from repository | Independent data type, immutable if using a record | That every query path maps DTOs identically |
| Entity → DTO in service | Clear API contract, easy mapping control | That data sent by Couchbase is reduced |
| Explicit SQL++ `SELECT` + verified mapping | Precise control over query result shape | That the Query Engine definitely skips reading document bodies |

**Working principle:** design the projection around the API first, then inspect the actual SQL++, actual mapping, and `EXPLAIN` plan before concluding performance is optimized.

## 3. Closed interface projection: a simple starting point

A **closed projection** declares only getters that map directly to entity properties.

~~~java
public interface CustomerListView {
    String getId();
    String getFullName();
    String getEmail();
}
~~~

A repository can declare:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<CustomerListView> findByActiveTrue();
}
~~~

When calling it:

~~~java
List<CustomerListView> views =
        customerRepository.findByActiveTrue();

for (CustomerListView view : views) {
    System.out.println(view.getId() + ": " + view.getFullName());
}
~~~

Under Spring Data's general model, the framework constructs an interface implementation/proxy at runtime. Getters must match the entity's **Java property names**: `getFullName()` reads `fullName`—you cannot arbitrarily rename it to `getName()` and expect the system to infer it.

### What is guaranteed and what is not

- **Guaranteed:** the signature of `CustomerListView` restricts the accessors a consumer can call through this type.
- **Needs verification:** whether the repository-generated query selects only `id`, `fullName`, `email` or still fetches many fields for mapping.
- **Needs verification:** when `id` is the document key, whether Couchbase mapping populates the ID in the projection properly. A hand-written SQL++ query may need `META(c).id` and an appropriate alias.
- **Needs verification:** whether projections from custom queries or ID-based KV paths are handled the same way as derived queries. Key-based access paths may go through KV instead of SQL++.

Do not merely change the signature from `Customer` to `CustomerListView` and consider data-transfer efficiency proven.

### Avoid confusing projections with interfaces implemented by the entity

Spring Data treats only types **outside the entity's type hierarchy** as dedicated projections. If `Customer` directly `implements SomeView` and a repository method returns `SomeView` as a supertype of the entity, the framework may still materialize the full entity. Use an independent projection interface when the goal is a distinct view.

### Avoid overriding base methods to force a projection

Methods like `findById(String id)` are already defined in the base repository and have their own execution path. Changing the return type on an overridden method, or declaring a signature matching a base method, is not a reliable way to request a projection.

Create dedicated query methods such as `findByEmail(String email)`, `findByActiveTrue()`, or execute custom queries with an explicit contract, then test them on the Spring Data Couchbase version in use.

## 4. Nested projections: convenient in Java, handle nested data carefully

Spring Data Commons allows a getter to return a nested projection:

~~~java
public interface CustomerCityView {
    String getFullName();
    AddressCityView getAddress();

    interface AddressCityView {
        String getCity();
    }
}
~~~

If the source object has `address`, calling `getAddress()` can create another proxy for `AddressCityView`. This makes the API convenient and prevents callers from seeing `street` through the nested interface.

However, nested projections **do not guarantee** query optimization down to reading only `address.city`. Some mapping paths may have to fetch the entire `address` field, or even materialize the document before creating proxies. For high-volume APIs, inspect the payload and query time, or use SQL++ to select the nested field and map to a flat DTO:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.address.city AS city
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE;
~~~

A response suited for mapping into a flat type:

~~~json
{
  "id": "customer::42",
  "fullName": "Tran Minh",
  "city": "Da Nang"
}
~~~

This approach is especially useful when the client needs only a small part of a nested object and does not need to preserve the entity structure.

## 5. Nullable getters and default methods on interfaces

In a flexible document model, a property can be `null` or absent from JSON (called `MISSING` in SQL++). Spring Data Commons supports several nullable wrapper types, including `java.util.Optional`:

~~~java
import java.util.Optional;

public interface CustomerContactView {
    String getFullName();
    Optional<String> getEmail();
}
~~~

When mapped properly by the framework, an `Optional` getter allows the caller to handle absent data explicitly.

If you need a display field computed **solely from the declared getters**, you can use a `default` method:

~~~java
public interface CustomerBadgeView {
    String getFullName();
    String getEmail();

    default String getLabel() {
        return getFullName() + " <" + getEmail() + ">";
    }
}
~~~

`getLabel()` is not a field stored in JSON; it is Java display logic. Because it uses existing getters, this approach is easier to reason about than expressions accessing the entire entity.

**Be careful with missing data:** `Optional` partially addresses null safety at the Java layer, but it does not erase the difference between `NULL` and `MISSING` in SQL++. For DTOs with constructors or records with required fields, test both missing fields and wrongly typed values. Do not use primitives such as `int` or `boolean` for values that may be `null` in the data source unless a fallback is defined.

## 6. Open projections and optimization limits

**Open projections** use SpEL (usually via `@Value`) to compute derived values:

~~~java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerDisplayView {
    @Value("#{target.fullName + ' (' + target.email + ')'}")
    String getDisplayName();
}
~~~

The `target` expression can access many properties of the source object; Spring Data cannot reliably deduce a minimal field set from just a few getters. Therefore, **you should not promise query optimization** for open projections.

Comparison:

| Approach | Clarity | Field-access optimization |
| --- | --- | --- |
| Closed getter `getFullName()` | High | Framework knows the needed property, though Couchbase must still be verified |
| `default getDisplayName()` from getters | High | Needs no fields beyond the declared getters |
| `@Value("#{target...}")` | Flexible | Cannot assume field restriction by default |
| Selecting and computing expressions in SQL++ | Explicit about what the server returns | Must check syntax, indexes, and execution cost |

SpEL also introduces an additional maintenance surface. For complex aggregation logic, consider a service/mapper or SQL++ computation when there is a clear reason.

## 7. Dynamic projections: same filter criteria, multiple return types

Spring Data Commons supports a `Class<T>` parameter to choose the projection at call time:

~~~java
import java.util.List;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    <T> List<T> findByActive(boolean active, Class<T> type);
}
~~~

Usage idea:

~~~java
List<CustomerListView> compact =
        repository.findByActive(true, CustomerListView.class);

List<Customer> complete =
        repository.findByActive(true, Customer.class);
~~~

This is useful when filter criteria are identical across use cases that need different data shapes. Still, do not replace clear methods with dynamic projections merely to save characters in the repository: differences in mapping, indexes, data ownership, and performance become harder to spot.

**Parameter note:** Spring Data treats a `Class<T>` parameter whose generic type matches the return type as the projection selector; that value is generally **no longer available to bind as an ordinary query parameter**. If you genuinely need to pass a `Class` object as filter data, declare the query parameter type appropriately (e.g., `Class<?>` where suitable) to avoid confusion with the projection selector.

**Version note:** Spring Data Commons defines dynamic projections; write integration tests for the specific query path, result types, and Spring Data Couchbase version in your project.

## 8. Class-based projections: DTOs and Java records

A DTO describes returned data with a **concrete type** instead of an interface proxy. With Java supporting records:

~~~java
public record CustomerCard(
        String id,
        String fullName,
        String email
) {}
~~~

Strengths:

- Immutable at the record-component level, with an explicit constructor.
- Easy to use as a service/API contract and straightforward to assert in tests.
- Does not rely on proxies for getter calls.
- Prevents controllers from returning entities carrying excessive data.

You need to distinguish **two different scenarios**.

### 8.1. Reliable and easy-to-control approach: mapping a projection or entity to a DTO

~~~java
import java.util.List;

public List<CustomerCard> listActiveCards(CustomerRepository repository) {
    return repository.findByActiveTrue()
            .stream()
            .map(view -> new CustomerCard(
                    view.getId(),
                    view.getFullName(),
                    view.getEmail()))
            .toList();
}
~~~

This is an explicit Java conversion. It lets you control values and rename fields without relying on the repository's constructor-mapping capabilities.

**Limitation:** speed and the bytes Couchbase reads still depend on the query backing `CustomerListView`. Mapping a full entity to a small DTO does not by itself reduce the fields loaded.

### 8.2. Repository returning a DTO directly: use only when support is proven

Spring Data Commons describes constructor-based class/record projections. A common pattern expressing this intent is:

~~~java
// Pattern to verify via integration tests on the Couchbase version in use.
public interface CustomerCardRepository
        extends CouchbaseRepository<Customer, String> {

    List<CustomerCard> findByActiveTrue();
}
~~~

**Do not treat the pattern above as a guarantee that every Couchbase setup supports it directly.** Behavior depends on the query path, mapping mechanism, converters, metadata, and Spring Data Couchbase version. Couchbase documentation clearly illustrates interface projections; Spring Data Commons documentation describes DTO projections at the general framework level. With custom SQL++ results, constructor/record mapping may behave differently from derived queries.

If you choose direct DTO return types, verify that:

1. The repository initializes cleanly; method execution throws no conversion/mapping errors.
2. `id`, `fullName`, and `email` values are constructed accurately from the document or result row.
3. The constructor receives the right names/types, including aliases differing from stored field names.
4. `NULL`, `MISSING`, and nested structures are handled properly.
5. The actual query does not inadvertently load the entire document.
6. The same behavior holds for the access mechanism used in production: derived query, `@Query`, reactive, or template.

**Note:** class-based projections do not apply dynamic nested projections via interface proxies. If you need nested DTOs, declare nested DTO types and control the mapping yourself, or flatten the query results.

### Constructor mapping with regular DTOs

Spring Data Commons determines class projection inputs from **constructor parameter names**. For classes with multiple constructors, Spring Data may require `@PersistenceCreator` to designate the constructor used for persistence:

~~~java
import org.springframework.data.annotation.PersistenceCreator;

public final class CustomerCardDto {
    private final String fullName;
    private final String email;

    public CustomerCardDto() {
        this(null, null);
    }

    @PersistenceCreator
    public CustomerCardDto(String fullName, String email) {
        this.fullName = fullName;
        this.email = email;
    }

    public String getFullName() { return fullName; }
    public String getEmail() { return email; }
}
~~~

This illustrates the **constructor contract** in Spring Data Commons, not a guarantee that this DTO works across all Couchbase SQL++ queries. Prefer a record or single constructor when supported by the actual version; do not add a no-arg constructor unless there is a specific compatibility requirement.

## 9. Explicit SQL++ and DTO mapping: the predictable path

If the top requirement is that **the server returns only ID, name, and email**, write SQL++ selecting fields explicitly:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 20;
~~~

The results are objects containing only the selected aliases. `META(c).id` brings the document key into the result row; `AS fullName`/`AS email` keep names aligned with the DTO.

If using the Couchbase Java SDK directly, you can convert result rows into records yourself, avoiding reliance on whether the repository supports constructor mapping for that query style:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public List<CustomerCard> fetchActiveCards(Cluster cluster) {
    String statement = """
        SELECT META(c).id AS id,
               c.fullName AS fullName,
               c.email AS email
        FROM `shop`.`crm`.`customers` AS c
        WHERE c.active = $active
        ORDER BY c.fullName, META(c).id
        LIMIT 20
        """;

    QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(JsonObject.create().put("active", true))
    );

    return result.rowsAsObject()
            .stream()
            .map(row -> new CustomerCard(
                    row.getString("id"),
                    row.getString("fullName"),
                    row.getString("email")))
            .toList();
}
~~~

The sample code assumes the method lives in a service with `Cluster` already configured. In a Spring Data Couchbase application, a custom repository adapter can encapsulate this query path. You can use `CouchbaseTemplate`/`ReactiveCouchbaseTemplate` according to the current version's mechanism, but verify the query API and converters; do not assume template methods returning DTOs follow the same rules as SDK raw rows.

### When writing `@Query` in a repository

Expressions `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` in Couchbase documentation are useful for **entity queries** and document-type predicates. However, `selectEntity` is designed to fetch the fields needed to reconstruct the **full entity** (including metadata). Thus it does not replace a minimal-field `SELECT` when minimal payload is the goal.

A hand-written field-projecting query can be written as:

~~~sql
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = $1;
~~~

Before attaching it to a `@Query` returning an interface or DTO directly, test the **exact result-row mapping** and parameter binding behavior of the version in use. For collections storing multiple entity types, include the appropriate document-type discriminator condition instead of assuming custom queries automatically apply the framework's filter.

### Avoiding metadata and alias errors

- The document key is `META(c).id` in SQL++, not a default body field `c.id`.
- Alias names must match the target type or application-controlled mapper.
- CAS and TTL/expiration do not appear automatically when selecting only a few fields. Read-then-CAS-update operations must fetch and preserve metadata separately.
- `SELECT c.*` and `SELECT #{#n1ql.fields}` serve different goals from a lean projection; inspect the final SQL++.
- `MISSING` can omit a property from the row; `null` can be present with no value. When using `getString` or a constructor, test both cases.

## 10. Choosing projections does not replace indexes and measurement

A query returning few columns may still have to read the entire document to obtain the data. With a suitable covering index, the Query Engine *can* satisfy it from the index; without one, the plan may include a `Fetch` step.

~~~sql
EXPLAIN
SELECT META(c).id AS id,
       c.fullName AS fullName,
       c.email AS email
FROM `shop`.`crm`.`customers` AS c
WHERE c.active = TRUE
ORDER BY c.fullName, META(c).id
LIMIT 20;
~~~

Check the chosen index, `covers` metadata, and whether `Fetch` appears. Do not create wide indexes just to prove out a projection: secondary indexes increase write overhead, storage usage, and operational cost.

Also distinguish **correctness** from **data freshness**: secondary-index queries have scan consistency settings; if you update and immediately query expecting to see the change, choose the consistency level appropriate for the business requirement. Neither interfaces nor DTOs solve this on their own.

## 11. Practical support guide by method type

| Scenario | Recommended direction | Mandatory verification |
| --- | --- | --- |
| Derived query returning closed interface | Good starting point | Getters, ID, generated `SELECT` statement |
| Derived query returning nested interface | Reasonable for nested views | Mapping depth, whether all parent fields are loaded |
| Derived query returning open interface | Use when SpEL is genuinely needed | Do not expect select-field optimization |
| Dynamic projection with `Class<T>` | Useful when multiple return shapes share criteria | Compatibility per projection, query parameters |
| Derived query returning DTO/record | Modeled in Spring Data Commons | Integration test specifically for Couchbase and constructor |
| Custom `@Query` returning DTO | Choose only after testing | Aliases, result shape, type filter, ID/CAS |
| SQL++ + SDK raw rows → DTO | Mapping contract owned by application | Missing fields, aliases, data types, query errors |
| Entity → DTO in service | Reliable way to decouple API contract | Does not automatically reduce IO |
| `findById` returning projection via override | Avoid forcing base method signatures | Create dedicated method, pick query/KV for the need |

This table is a decision guide when writing applications. **It is not a feature-guarantee matrix across all Spring Data Couchbase versions.** Use your project's dependency lockfile and integration tests to establish the final conclusion.

## 12. Test by query path, not just Java types

Suppose the requirement is returning 20 active customers. A minimal test suite covers:

1. **Right shape:** caller receives only ID, name, and email as contracted.
2. **Right metadata:** `getId()` or DTO `id` equals the Couchbase document key, not an assumed body field.
3. **Missing fields:** both a document lacking `email` and a document with `email: null` are handled per API spec.
4. **Nested fields:** `address.city` has a value, `address` is absent, and `address` is `null`.
5. **Right data types:** if `active` or `email` is stored with the wrong type, how does the mapper respond?
6. **Right query mechanism:** exercise the actual derived method, `@Query`/SDK/custom repository in use rather than only unit-testing a mapper.
7. **Right payload:** capture the emitted SQL++, verify `SELECT` and response size; use `EXPLAIN` for critical queries.
8. **Right access:** verify data permissions; projections do not replace authorization.
9. **Right freshness:** if the scenario requires read-after-write, verify scan consistency.
10. **Right pagination:** stable ordering (preferably with a tiebreaker such as document key), no unexpected duplicates or skipped rows across pages.

Example of a functional check to have for a projection interface:

~~~java
// Integration test pseudocode: using a configured Couchbase test instance.
// 1. Seed document key "customer::42" with fullName/email/active.
// 2. Call repository.findByActiveTrue().
// 3. Find the item with getId() == "customer::42".
// 4. Assert getFullName() == "Tran Minh", getEmail() == "minh@example.test".
// 5. Inspect the actual query and result mapping on the same version used in production.
~~~

Passing getter assertions **is not enough** to conclude network IO was reduced. You must also measure the generated query, bytes returned, index scans, and latency.

## 13. Common errors and self-diagnosis

### Getter returns null even though the document has the field

Check the Java property name, `@Field` if using a custom stored name, SQL++ aliases, nested paths, and ID metadata. Do not just look at JSON and guess the getter name.

### DTO cannot be constructed from the repository

Check constructor/record components, parameter presence, converters, whether the query path returns entities or raw rows, and the Spring Data version. If class-based mapping cannot be guaranteed, switch to a verified interface projection or manual mapping from result rows.

### Query does not find the document after a write

Check scan consistency, whether the index is built/ready, and entity/collection type-filter predicates. This is not necessarily a projection bug.

### Query stays slow even though the API returns three fields

Inspect `EXPLAIN`: the query may still read documents, lack a covering index, perform an expensive sort, have an unselective filter, or return too many rows. Small DTOs in Java do not fix these directly.

### Sensitive data leaks in the response

A controller accidentally returns an entity or the JSON serializer uses a runtime type broader than the view. Pick an explicit response DTO, test the final JSON output, and enforce authorization; projection is only one part of the data boundary.

### Attempting to use a projection for updates

Do not `save` a field-incomplete projection or DTO as if it were a full entity. With Couchbase, updates require attention to document structure, CAS, and choosing the right mutation operation so data is not overwritten unintentionally.

## 14. Practice exercise

Design the **"Active Customers List"** feature using two approaches:

- **Approach A:** repository returns `CustomerListView` with `getId()`, `getFullName()`, and `getEmail()`; service converts it to `CustomerCard`.
- **Approach B:** SQL++ selects the three fields explicitly; a custom repository maps result rows to `CustomerCard`.

Create test data containing: one complete document, one document missing `email`, one document with `email: null`, and one document sharing the same name as another. Measure the generated SQL++, response size, `EXPLAIN` output, and sorting stability. If direct repository DTO returns work on your version, you can try **Approach C** for comparison; record observed limitations without assuming Spring Data Commons behavior automatically applies identically across all Couchbase mechanisms.

Self-check questions:

1. Why is `getFullName()` in a closed projection better for optimization than SpEL reading `target`?
2. Why can an interface projection exposing only three getters still trigger a query reading the entire document?
3. What is the difference between a DTO mapped manually in a service and a DTO created directly by a repository?
4. Why might `META(c).id AS id` be needed in a hand-written SQL++ query?
5. How can you tell whether a query returns few fields yet still includes a `Fetch` step?

## 15. Official documentation and cross-referencing

- [Spring Data Couchbase — Projections](https://docs.spring.io/spring-data/couchbase/reference/repositories/projections.html): interface projections, nested projections, closed/open projections, nullable wrappers, class-based DTOs, and dynamic projections at the Spring Data layer.
- [Spring Data Couchbase — Couchbase repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): derived queries, `@Query`, `#n1ql` expressions, conditional queries, indexes, and projection examples specific to Couchbase.

When implementing, open the documentation matching the **exact Spring Data Couchbase version locked in your application**, because Spring Data Commons describes general mechanisms whereas query behavior, mapping support, and optimization capabilities can vary across modules and versions.

> **Remember:** Interface projections are well suited for declaring flexible views; DTOs/records are well suited for encapsulating explicit data contracts. **Prove correctness with integration tests and prove performance with actual SQL++ + `EXPLAIN`**. When direct Couchbase DTO mapping is unverified, using an explicit mapper is easier to predict and operate.
