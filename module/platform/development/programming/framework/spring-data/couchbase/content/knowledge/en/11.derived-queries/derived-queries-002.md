# Single-Field and Multi-Field Combined Lookups

In **SPRING_DATA_COUCHBASE**, *derived queries* allow you to declare document lookup conditions directly in a repository method name. This lesson belongs to the **Derived Queries** chapter and focuses on two common needs: **single-field lookups** and **multi-field combinations** using `And`, `Or`, comparison operators, and value sets.

In Couchbase, Java syntax is only the layer expressing the request. At runtime, Spring Data Couchbase relies on **document mapping** to map Java properties to JSON fields, builds a **SQL++** query running against a bucket/scope/collection, and uses an **index** to locate the data. Therefore, query performance and result consistency are also shaped by the storage model, TTL, and index updates. The data access layer may also need CAS, transactions, and reactive APIs in related business flows.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Write `findByEmail` and `findByStatus` and explain single-field filter conditions.
2. Write `findByStatusAndCity` and `findByStatusOrCity`, and analyze their logical meaning and parameter order.
3. Combine equality with `GreaterThan`, `Between`, and `In`; query by nested properties.
4. Distinguish ID-based lookups from queries by document properties.
5. Choose return types, sorting, and pagination suited to the size of the result set.
6. Verify indexes, `NULL`/`MISSING` data, and consistency when querying right after writes.
7. Choose `@Query` or `CouchbaseTemplate` when method names cannot express conditions clearly.

## 2. Example Data and Entity Used Throughout

Suppose a CRM application uses bucket `app`, scope `crm`, and collection `customers`. Each document stores basic customer information:

```json
{
  "email": "lan@example.test",
  "status": "ACTIVE",
  "city": "HANOI",
  "loyalty_points": 120,
  "created_at": "2026-09-01T10:00:00Z"
}
```

A document can have its own ID, such as `customer::1001`; the ID is document key metadata and does not necessarily appear as an `id` field inside the JSON body.

Java declaration:

```java
package example.crm;

import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field
    private String email;

    @Field
    private String status;

    @Field
    private String city;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Field("created_at")
    private Instant createdAt;

    protected Customer() {
        // For document mapping.
    }

    // Business constructors and getters/setters omitted.
}
```

Repository:

```java
package example.crm;

import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);
    List<Customer> findByStatus(String status);
    List<Customer> findByCity(String city);

    List<Customer> findByStatusAndCity(String status, String city);
    List<Customer> findByStatusOrCity(String status, String city);

    List<Customer> findByStatusAndLoyaltyPointsGreaterThan(
        String status, Integer minPoints
    );

    List<Customer> findByStatusAndCityIn(
        String status, java.util.Collection<String> cities
    );

    Page<Customer> findByStatusAndCity(
        String status, String city, Pageable pageable
    );

    long countByStatusAndCity(String status, String city);
    boolean existsByEmail(String email);
}
```

Both overloads of `findByStatusAndCity` are valid because they have different parameter counts: the paginated method takes an additional `Pageable`.

**Mapping rule:** Method names use the Java properties `loyaltyPoints` and `createdAt`, even though the JSON field names are `loyalty_points` and `created_at`. Spring Data handles this mapping. Do not mechanically insert physical field names into method names.

## 3. Single-Field Lookups

### 3.1. Equality Condition

```java
List<Customer> findByStatus(String status);
```

The call:

```java
List<Customer> active = repository.findByStatus("ACTIVE");
```

is interpreted as retrieving customers whose `status` equals `ACTIVE`. You can visualize the SQL++ condition as:

```sql
-- Illustrates the condition, not an exact copy of the framework-generated SQL++.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = $status;
```

Spring Data Couchbase may add metadata projections and an entity-type discriminator condition depending on configuration and version. Input data is bound as query parameters; you should not concatenate user-supplied strings directly into SQL++.

The methods `findByEmail` and `findByCity` work by the same principle of filtering a field against a parameter value.

### 3.2. Expected-Unique Lookups with `Optional`

```java
Optional<Customer> maybeCustomer =
    repository.findByEmail("lan@example.test");
```

The result can be `Optional.empty()` (no document) or a single `Customer`. However, **email is not inherently a unique key**: a secondary index on `email` only supports lookup and does not enforce uniqueness by itself. If two documents share the same email, a single-value return type can throw an error because more results are returned than expected. Proper business rules and write operations must enforce uniqueness if the application relies on that assumption.

### 3.3. Finding by ID vs. Finding by Field

| Task | Method | Characteristics |
| --- | --- | --- |
| Find by document ID | `findById("customer::1001")` | Typically uses **key-value** access by key. |
| Find by email | `findByEmail("lan@example.test")` | Queries by document content, typically using **SQL++ and an index**. |
| Find all documents with status | `findByStatus("ACTIVE")` | Queries by a content field; may return very many documents. |

When you know the document ID, prefer `findById` for fetching a single document by key. A method named `findByEmail` remains a field query even if a document's ID happens to match its email.

## 4. Combining Two or More Fields with `And`

Method:

```java
List<Customer> findByStatusAndCity(String status, String city);
```

Call:

```java
List<Customer> customers =
    repository.findByStatusAndCity("ACTIVE", "HANOI");
```

expresses the condition:

```sql
WHERE c.`status` = "ACTIVE"
  AND c.`city` = "HANOI"
```

Both conditions must hold **simultaneously**. The order of Java parameters corresponds to the order of properties in the method name. Passing `("HANOI", "ACTIVE")` may still type-check, but it will mistakenly filter for `status = "HANOI"` and `city = "ACTIVE"`.

An example combining three conditions:

```java
List<Customer> findByStatusAndCityAndLoyaltyPointsGreaterThan(
    String status, String city, Integer points
);
```

Read as: `status = ? AND city = ? AND loyalty_points > ?`.

### 4.1. Combining Equality with Comparisons

| Requirement | Method name pattern |
| --- | --- |
| ACTIVE customers with over 100 points | `findByStatusAndLoyaltyPointsGreaterThan` |
| ACTIVE customers with points below a threshold | `findByStatusAndLoyaltyPointsLessThan` |
| Customers in HANOI with points in a range | `findByCityAndLoyaltyPointsBetween` |
| Customers whose status is in a value set | `findByStatusIn` |
| ACTIVE customers in one of several cities | `findByStatusAndCityIn` |

To illustrate the full syntax:

```java
List<Customer> findByCityAndLoyaltyPointsBetween(
    String city, Integer min, Integer max
);

List<Customer> findByStatusIn(
    java.util.Collection<String> statuses
);
```

`GreaterThan` **excludes** values exactly equal to the threshold. If the business rule requires `>=`, use the equivalent keyword supported by Spring Data Couchbase in your application version (for example, `GreaterThanEqual`). Some Spring Data keywords in general can differ in support or interpretation across data modules; always test less common variants against your running version.

### 4.2. `In` Is Not a Cross-Field `Or`

```java
List<Customer> selected = repository.findByStatusAndCityIn(
    "ACTIVE",
    java.util.List.of("HANOI", "DANANG")
);
```

Meaning: `status = "ACTIVE" AND city IN ["HANOI", "DANANG"]`.

The method above applies a single `status` condition while `city` belongs to a set. If **both fields** must belong to two sets, the intent-appropriate name is `findByStatusInAndCityIn(...)`, with two collection parameters.

At the service layer, clearly define how an empty collection is handled:

- An empty list means **no values were selected** → you can return an empty result without calling the repository.
- An empty list means **do not apply the city filter** → call the variant that filters only by status.

Do not assume `IN []` or a `null` collection parameter will always have the same convenient behavior across all versions.

## 5. Lookups with `Or` and Condition Grouping

```java
List<Customer> findByStatusOrCity(String status, String city);
```

```java
List<Customer> customers =
    repository.findByStatusOrCity("ACTIVE", "HANOI");
```

Meaning: retrieve customers who have status ACTIVE **or** reside in HANOI. A document only needs to satisfy one of the two conditions.

Example dataset:

| ID | Status | City | Loyalty Points |
| --- | --- | --- | ---: |
| `c1` | ACTIVE | HANOI | 120 |
| `c2` | ACTIVE | HCM | 40 |
| `c3` | SUSPENDED | HANOI | 230 |
| `c4` | SUSPENDED | DANANG | 80 |
| `c5` | ACTIVE | DANANG | 300 |

Comparison:

| Call | Expected ID set |
| --- | --- |
| `findByCity("HANOI")` | `{c1, c3}` |
| `findByStatus("ACTIVE")` | `{c1, c2, c5}` |
| `findByStatusAndCity("ACTIVE", "HANOI")` | `{c1}` |
| `findByStatusOrCity("ACTIVE", "HANOI")` | `{c1, c2, c3, c5}` |
| `findByStatusAndLoyaltyPointsGreaterThan("ACTIVE", 100)` | `{c1, c5}` |

The tables describe **result sets**. Without `OrderBy` or `Sort`, do not assume a stable return order.

### 5.1. Combining `And` with `Or`

Consider the method:

```java
List<Customer> findByStatusAndCityOrStatusAndCity(
    String firstStatus, String firstCity,
    String secondStatus, String secondCity
);
```

Spring Data parses each `And` group as one branch of `Or`. Interpretation:

```text
(status = firstStatus AND city = firstCity)
OR
(status = secondStatus AND city = secondCity)
```

With the call:

```java
repository.findByStatusAndCityOrStatusAndCity(
    "ACTIVE", "HANOI", "SUSPENDED", "DANANG"
);
```

the result according to the table is `{c1, c4}`.

Distinguish this from the requirement **status = ACTIVE AND (city = HANOI OR city = DANANG)**. In that case, using `findByStatusAndCityIn("ACTIVE", List.of("HANOI", "DANANG"))` is much clearer. When an expression involves multiple parentheses and complex branches, a method name is no longer a good vehicle for describing business rules accurately; write an explicit SQL++ `@Query` instead.

## 6. Nested Fields and JSON Name Mapping

Suppose a document contains a nested object:

```json
{
  "status": "ACTIVE",
  "address": {
    "city": "HANOI",
    "district": "CAU_GIAY"
  }
}
```

If the entity has an `address` property and that object has a `city` property, the path can be expressed in the method name via Spring Data's nested property resolution mechanism:

```java
public class Address {
    private String city;
    private String district;
    // Constructor, getters/setters.
}

@Document
public class CustomerWithAddress {
    @Id
    private String id;

    @Field
    private String status;

    @Field
    private Address address;

    // Constructor, getters/setters.
}
```

Example repository:

```java
List<CustomerWithAddress> findByStatusAndAddress_City(
    String status, String city
);
```

The underscore `_` in the method name is an **explicit property-path separator** (`address.city`), helping avoid ambiguity if the entity also has an `addressCity` property. By contrast, the underscore in `@Field("loyalty_points")` is just a character in the JSON field name. Do not confuse the two cases.

For queries on arrays, deeply nested objects, or specialized SQL++ conditions, do not assume method names are always expressive enough. Test the mapping, generated SQL++, and feature support in your Spring Data Couchbase version.

## 7. Choosing Return Types and Limiting Result Sets

| Type/form | When appropriate | Watch out for |
| --- | --- | --- |
| `Optional<Customer>` | Expecting at most one document. | Multiple results can throw an error. |
| `List<Customer>` | Returning a small or bounded result set. | Not safe by itself for large collections. |
| `long countBy...` | Only need the document count. | Avoids loading entities just to count them. |
| `boolean existsBy...` | Only checking whether at least one match exists. | Does not guarantee uniqueness during writes. |
| `Page<Customer>` | Screen needs paged data and total count. | May trigger an extra count query. |

Fixed sorting can be written as:

```java
List<Customer> findByStatusAndCityOrderByCreatedAtDesc(
    String status, String city
);
```

Read as filtering by `status` and `city` first, then sorting by `createdAt` descending. Use the Java property `createdAt` even though JSON stores `created_at`.

With dynamic pagination:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Customer> page = repository.findByStatusAndCity(
    "ACTIVE",
    "HANOI",
    PageRequest.of(
        0,
        20,
        Sort.by(Sort.Direction.DESC, "createdAt")
    )
);

List<Customer> rows = page.getContent();
long total = page.getTotalElements();
```

`PageRequest` starts at page **0**. If multiple documents share the same `createdAt`, page ordering can be unstable; add a secondary tie-breaker sort key to distinguish documents when stable ordering is required. Deep offsets and count queries over large datasets carry substantial cost; measure them on realistic data.

## 8. Indexes for Single-Field and Multi-Field Lookups

Queries like `findByEmail` and `findByStatusAndCity` normally run through the **Query Service**, requiring suitable SQL++ indexes for optimal performance or even for query planning to succeed.

If Spring Data adds an entity-type condition via the `_class` field, some **illustrative** indexes are:

```sql
CREATE INDEX ix_customers_type_email
ON `app`.`crm`.`customers`(`_class`, `email`);

CREATE INDEX ix_customers_type_status_city
ON `app`.`crm`.`customers`(`_class`, `status`, `city`);

CREATE INDEX ix_customers_type_status_points
ON `app`.`crm`.`customers`(`_class`, `status`, `loyalty_points`);
```

These are conditional examples, **not commands to create blindly all at once**. Actual Spring Data queries may vary in type-discriminator condition, metadata projection, and field names. If your application does not use `_class`, indexes must be designed accordingly.

### 8.1. Composite Indexes and Prefixes

An index on `(_class, status, city)` can be effective when queries filter on `_class` and `status`, with or without a `city` condition. Conversely, a query filtering **only on `city`** may not make effective use of this index if the `status` condition is absent. Frequent access paths by `city` alone may require a separate index.

| Query pattern | Index design direction |
| --- | --- |
| By email | Prioritize lookup path by `email` (and discriminator if present). |
| By status and city | Composite index supporting the corresponding equality predicates. |
| By status and points above a threshold | Equality on status, range on `loyalty_points`. |
| By status/city and creation order | Consider `created_at` alongside filter/sort criteria. |
| `status OR city` condition | Check each branch and index selection in the execution plan. |

New indexes increase write and operational overhead. Reuse indexes where appropriate; avoid creating a dedicated index for every repository method.

### 8.2. Using `EXPLAIN`

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`city` = "HANOI";
```

This is an illustrative SQL++ statement. For real evaluation, capture the SQL++ generated by Spring Data—including discriminator and projections—to analyze whether the index is chosen and whether there are wide scans or expensive sorts. A `PRIMARY INDEX` can help run ad-hoc queries, but it is not the default optimal choice for production access paths.

## 9. Common Pitfalls When Filtering Multiple Fields

### 9.1. `NULL` Differs from `MISSING`

The following three documents have different meanings:

```json
{"city": null}
```

```json
{}
```

```json
{"city": ""}
```

In SQL++, a field with `NULL` differs from a field that **does not exist** (`MISSING`), and an empty string is a distinct value. A condition `city = "HANOI"` will not match any of the documents above.

Do not assume the derived query keyword `IsNull` also matches `MISSING`. If business rules must distinguish absent fields, null values, and empty strings, inspect the generated SQL++ or declare an explicit SQL++ query using exact `IS NULL`/`IS MISSING` predicates.

### 9.2. Data Types Must Be Consistent

If a document stores `"loyalty_points": "120"` (a string) instead of the number `120`, numeric comparison filters may return unexpected results. The Java mapper cannot fix conditions that the Query Service evaluates on JSON before the entity is mapped. Normalize data on write and test type-mismatch cases.

### 9.3. Document Not Seen by `findBy...` Immediately After Write

```text
save(customer)       -> key-value write completes
findById(id)         -> may be visible immediately by document ID
findByEmail(email)   -> SQL++ query via index may not see it immediately
```

Indexes have their own update pipeline. If business logic requires **read-your-own-write** when querying by content fields, consider an appropriate query scan consistency level (such as `REQUEST_PLUS` if supported by your version/API), or read back by ID. Stronger consistency levels can increase latency; avoid enabling them by default for every query.

### 9.4. TTL, CAS, and Transactions

- **TTL:** Expired documents can disappear from subsequent queries even when `And`/`Or` conditions remain unchanged.
- **CAS/optimistic locking:** Finding a document does not mean overwriting it is automatically safe. When modifying based on lookup results, use a mechanism to detect concurrent update conflicts.
- **Transactions:** A `findBy...` followed by `save(...)` sequence does not automatically become an atomic transaction; design transactions using the supported APIs if business rules require it.

These concerns belong to the storage and consistency layer, not implicit extensions of method names.

## 10. Dynamic Queries and When to Use Another API

Derived queries suit a small number of stable filters. When many optional filters are combined per request, the number of combinations grows rapidly and repository method names become overly long. For example, consider the requirement:

```sql
WHERE c.`status` = "ACTIVE"
  AND (
      c.`city` = "HANOI"
      OR c.`loyalty_points` >= 500
  )
```

This is logic with explicit parenthesized grouping. If it cannot be expressed cleanly with `In` or a small condition group, prefer `@Query` for full SQL++ control, or `CouchbaseTemplate` when assembling filters dynamically. Cases such as `JOIN`, `UNNEST`, aggregations, and complex projections are also better suited to explicit queries.

In `@Query`, use **Spring Data Couchbase** SQL++ syntax and parameter binding. You cannot copy Spring Data JPA JPQL queries directly to Couchbase.

## 11. Using the Same Conditions in a Reactive Repository

Method names still express filters the same way, but the reactive API uses Reactor types:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Mono<Customer> findByEmail(String email);

    Flux<Customer> findByStatusAndCity(String status, String city);

    Flux<Customer> findByStatusAndLoyaltyPointsGreaterThan(
        String status, Integer points
    );
}
```

`Mono<Customer>` represents at most one customer, and `Flux<Customer>` represents multiple customers. The reactive API does not eliminate requirements for indexes or SQL++ index freshness. Avoid calling `block()` directly inside a reactive web processing pipeline unless there is a sound architectural reason.

## 12. Practice Exercise: Trace Result Sets Before Writing Code

Using the `c1`–`c5` data in Section 5, write methods for the following requirements and verify the results:

**Task A.** Find all customers in HANOI.

```java
List<Customer> findByCity(String city);
```

Calling `findByCity("HANOI")` → expect `{c1, c3}`.

**Task B.** Find ACTIVE customers in HANOI.

```java
List<Customer> findByStatusAndCity(String status, String city);
```

Calling `findByStatusAndCity("ACTIVE", "HANOI")` → expect `{c1}`.

**Task C.** Find ACTIVE customers with more than 100 loyalty points.

```java
List<Customer> findByStatusAndLoyaltyPointsGreaterThan(
    String status, Integer points
);
```

Calling `findByStatusAndLoyaltyPointsGreaterThan("ACTIVE", 100)` → expect `{c1, c5}`.

**Task D.** Retrieve only ACTIVE customers in HANOI or DANANG.

```java
List<Customer> findByStatusAndCityIn(
    String status, java.util.Collection<String> cities
);
```

Calling `findByStatusAndCityIn("ACTIVE", List.of("HANOI", "DANANG"))` → expect `{c1, c5}`. Compare with `findByStatusOrCity("ACTIVE", "HANOI")` to see why `Or` across two fields can return more documents than intended.

**Boundary test:** Add `c6` with `status = "ACTIVE"`, `city = "HANOI"`, `loyalty_points = 100`. The result of `findByStatusAndCity` must include `c6`, whereas `GreaterThan("ACTIVE", 100)` must exclude `c6`. If querying immediately after writing, verify the consistency policy before concluding the filter logic is wrong.

### Testing Checklist

| Check | Question to answer |
| --- | --- |
| Mapping | Do Java property names match the entity and `@Field` annotations? |
| Logic | Do `And`, `Or`, and `In` reflect the right condition grouping? |
| Parameters | Does parameter order match the method name? |
| Return type | Is 0..1 guaranteed when using `Optional`? |
| Sorting | Are `Sort`/`OrderBy` used when stable order is required? |
| Indexes | Is there an index serving the access path, and was `EXPLAIN` checked? |
| Edge-case data | Have `NULL`, `MISSING`, empty strings, wrong types, and empty collections been tested? |
| Consistency | After writes, is index lag acceptable? |

## 13. Key Takeaways

Single-field lookups provide concise filters via `findBy<Property>`; combining multiple fields with `And`, `Or`, and comparison operators expresses common business rules. Correct design requires the right **Java property names**, **parameter order**, **condition grouping**, **return types**, and **indexes**. In Spring Data Couchbase, every query is also affected by the target collection, JSON document structure, and query consistency. When filters become heavily branched or dynamic, write explicit SQL++ via `@Query` or `CouchbaseTemplate` for clearer logic and predictable index plans.
