# Comparison, Range, and Value-Set Operators

In **SPRING_DATA_COUCHBASE**, derived queries allow you to express filter conditions using Spring Data repository method names. Beyond equality matching, applications often need to find documents whose loyalty points are **above a threshold**, whose values **fall within a range**, or that belong to **a set of values**. These conditions are declared with suffixes such as `GreaterThan`, `Between`, and `In`.

This lesson belongs to the **Derived Queries** chapter and focuses on **comparison, range, and value-set operators**. In Couchbase, Spring Data interprets Java properties, maps them to JSON fields, and builds a **SQL++** query. To use these operators properly, you must pay attention to data types, inclusive vs. exclusive bounds, `NULL`/`MISSING`, indexes, and index freshness after writes. This is one link in building a Couchbase data access layer with document mapping, repositories, and `CouchbaseTemplate`; bucket/scope/collection design, TTL, CAS, transactions, and reactive APIs still influence system-wide operational behavior.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write and explain `findBy...GreaterThan`, `GreaterThanEqual`, `LessThan`, `LessThanEqual`, `Between`, and `In` methods.
2. Distinguish `>` from `>=`, `<` from `<=`, as well as identify the two bounds of `BETWEEN`.
3. Use value-set parameters properly, including when input is empty or contains duplicate values.
4. Combine operators with `And`/`Or` without breaking parameter order or condition grouping.
5. Explain unexpected situations caused by JSON types, `NULL`/`MISSING`, and query consistency.
6. Design indexes suited to equality + range queries while testing boundary values.
7. Recognize when to write explicit SQL++ via `@Query` or `CouchbaseTemplate`.

## 2. Example Context: Customer Segmentation

Suppose a CRM system uses bucket `app`, scope `crm`, and collection `customers`. Each document holds status, city, loyalty points, and total spending (stored in the smallest currency unit to avoid floating-point numbers for money):

```json
{
  "status": "ACTIVE",
  "city": "HANOI",
  "loyalty_points": 150,
  "total_spent_minor": 2500000
}
```

A Java entity can be written as follows:

```java
package example.crm;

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
    private String status;

    @Field
    private String city;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Field("total_spent_minor")
    private Long totalSpentMinor;

    protected Customer() {
        // For Spring Data mapping.
    }

    // Business constructors and getters/setters omitted.
}
```

Name methods after **Java properties**, not JSON field names: `LoyaltyPoints` corresponds to `loyaltyPoints`, while `loyalty_points` is resolved via `@Field`.

Sample repository:

```java
package example.crm;

import java.util.Collection;
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByLoyaltyPointsGreaterThan(Integer min);
    List<Customer> findByLoyaltyPointsGreaterThanEqual(Integer min);
    List<Customer> findByLoyaltyPointsLessThan(Integer max);
    List<Customer> findByLoyaltyPointsLessThanEqual(Integer max);

    List<Customer> findByLoyaltyPointsBetween(Integer lower, Integer upper);
    List<Customer> findByLoyaltyPointsIn(Collection<Integer> values);

    List<Customer> findByStatusAndLoyaltyPointsGreaterThan(
        String status, Integer min
    );

    List<Customer> findByStatusAndLoyaltyPointsBetween(
        String status, Integer lower, Integer upper
    );

    List<Customer> findByStatusAndCityIn(
        String status, Collection<String> cities
    );
}
```

**Version note:** Supported keyword sets can vary across Spring Data modules and Spring Data Couchbase versions. These examples use common derived query syntax; before deploying on a specific version, verify the keywords supported by Couchbase repositories and inspect the generated SQL++. Do not assume every Spring Data JPA keyword works identically in Couchbase.

## 3. Greater-Than and Less-Than Comparison Operators

### 3.1. Exact Boundary Comparison Table

| Method suffix | Mathematical meaning | Illustrative SQL++ | Includes exact threshold value? |
| --- | --- | --- | --- |
| `GreaterThan` | `x > p` | `x > $p` | No |
| `GreaterThanEqual` | `x >= p` | `x >= $p` | Yes |
| `LessThan` | `x < p` | `x < $p` | No |
| `LessThanEqual` | `x <= p` | `x <= $p` | Yes |

Suppose point values are `99`, `100`, `101`. When passing argument `100`, the results are:

| Condition | 99 | 100 | 101 |
| --- | :---: | :---: | :---: |
| `GreaterThan(100)` | ✗ | ✗ | ✓ |
| `GreaterThanEqual(100)` | ✗ | ✓ | ✓ |
| `LessThan(100)` | ✓ | ✗ | ✗ |
| `LessThanEqual(100)` | ✓ | ✓ | ✗ |

This is one of the easiest mistakes to make in business requirements. The phrase "more than 100 points" corresponds to `> 100`; "100 points or more" corresponds to `>= 100`.

### 3.2. Repository Call Examples

```java
List<Customer> above100 =
    repository.findByLoyaltyPointsGreaterThan(100);

List<Customer> atLeast100 =
    repository.findByLoyaltyPointsGreaterThanEqual(100);

List<Customer> below100 =
    repository.findByLoyaltyPointsLessThan(100);

List<Customer> atMost100 =
    repository.findByLoyaltyPointsLessThanEqual(100);
```

Illustrative SQL++ expressing the logic of `findByLoyaltyPointsGreaterThan(100)`:

```sql
-- Illustrates the condition only, not the verbatim SQL++ generated by Spring Data.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`loyalty_points` > $minPoints;
```

Spring Data may add an entity-type discriminator condition, document metadata fields, and different parameter bindings. When tuning indexes, use the actual query that appears in logs or query configuration for your deployed version.

### 3.3. Combining Equality with a Range Condition

```java
List<Customer> activeAbove100 =
    repository.findByStatusAndLoyaltyPointsGreaterThan("ACTIVE", 100);
```

Meaning:

```sql
WHERE c.`status` = "ACTIVE"
  AND c.`loyalty_points` > 100
```

Only replace `GreaterThan` with `GreaterThanEqual` when you truly want the boundary value included in the result set. Do not pick suffixes by guesswork: this change directly alters which customers are tagged, scored, or granted permissions.

### 3.4. Comparing Numbers, Strings, and Timestamps

Relational operators can behave differently depending on the JSON type:

- For numbers, `100 > 99` expresses numeric order.
- For strings, comparison/sorting follows SQL++ rules and the corresponding collation; do not assume it matches natural-language order.
- For timestamps, keep storage type and format consistent. If storing ISO 8601 strings, normalize timezone and format; do not rely on string comparisons when timestamp data has mixed representations.
- For money, prefer an appropriate integer representation in the smallest currency unit or a reliable representation convention; avoid `double` for exact monetary logic.

Do not assume a Java `Instant` property compares identically across all Couchbase converter configurations. Inspect the **actual JSON values** in the collection before building time-based filters.

## 4. Value Ranges with `Between`

### 4.1. Both Bounds of the Range

Method:

```java
List<Customer> findByLoyaltyPointsBetween(
    Integer lower,
    Integer upper
);
```

Call:

```java
List<Customer> group =
    repository.findByLoyaltyPointsBetween(100, 150);
```

represents a closed interval in standard SQL++ syntax:

```sql
WHERE c.`loyalty_points` BETWEEN 100 AND 150
```

With SQL++ `BETWEEN a AND b`, both bounds are **inclusive** when this range semantics applies. Therefore `100`, `125`, and `150` all match; `99` and `151` do not.

| Points | `Between(100, 150)` | Explanation |
| ---: | :---: | --- |
| 99 | ✗ | Below lower bound |
| 100 | ✓ | Equals lower bound |
| 125 | ✓ | Inside range |
| 150 | ✓ | Equals upper bound |
| 151 | ✗ | Above upper bound |

If the requirement is **100 ≤ points < 150**, `Between(100, 150)` will not express it accurately because it includes 150. In that case, consider combining `GreaterThanEqual` and `LessThan`:

```java
List<Customer>
findByLoyaltyPointsGreaterThanEqualAndLoyaltyPointsLessThan(
    Integer lowerInclusive,
    Integer upperExclusive
);
```

Calling `(100, 150)` expresses `100 <= loyalty_points AND loyalty_points < 150`. This example also demonstrates that the same property can appear twice in a method name with two different operators.

### 4.2. Lower Bound Greater Than Upper Bound

An input like `Between(150, 100)` does not form an ascending range as expected. Do not rely on Spring Data to swap bounds automatically. Validate before calling the repository:

```java
public List<Customer> findCustomersByPointRange(
    Integer lower,
    Integer upper,
    CustomerRepository repository
) {
    if (lower == null || upper == null) {
        throw new IllegalArgumentException("Both bounds must be provided");
    }
    if (lower > upper) {
        throw new IllegalArgumentException(
            "Lower bound must not be greater than upper bound"
        );
    }
    return repository.findByLoyaltyPointsBetween(lower, upper);
}
```

If the application permits a single-point range, `Between(100, 100)` can match documents with points equal to 100. If business rules disallow equal bounds, validation in the service layer must be explicit.

### 4.3. Date-Time Ranges: Half-Open Intervals Are Usually Safer

A reporting screen asks for orders on **November 25 in Vietnam time**. Date-time ranges are generally safer when expressed as:

```text
createdAt >= startOfDay
AND
createdAt < startOfNextDay
```

The interval `[start, nextStart)` avoids constructing an "end-of-day instant" at millisecond or nanosecond precision. However, you need to:

1. Determine the business timezone and convert both boundary instants into the representation stored in Couchbase.
2. Apply consistent converters/data types between JSON documents and query parameters.
3. Verify how your Spring Data Couchbase version supports derived queries on temporal fields.

Example signature showing the intent if an entity has a `createdAt` property:

```java
List<Order> findByCreatedAtGreaterThanEqualAndCreatedAtLessThan(
    java.time.Instant fromInclusive,
    java.time.Instant toExclusive
);
```

`Order` is only an illustrative entity for the temporal use case; the example does not require creating an entity or collection outside the scope of this guide. If your application's converters and date-time storage format differ from expectations, use `@Query` with a compatible SQL++ expression.

## 5. Value Sets with `In`

### 5.1. One Property Matching Multiple Values

Suppose you need to find customers in one of three cities:

```java
List<Customer> findByCityIn(java.util.Collection<String> cities);
```

Call:

```java
List<Customer> customers = repository.findByCityIn(
    java.util.List.of("HANOI", "DANANG", "HCM")
);
```

Conceptual condition:

```sql
WHERE c.`city` IN ["HANOI", "DANANG", "HCM"]
```

This expression checks whether **one field** belongs to a set of values. It differs from `city = "HANOI" AND city = "DANANG"`, a condition that a single scalar value normally cannot satisfy simultaneously.

Given a set of values, `In` avoids chaining `findByCityOrCityOrCity...` in the method name. The number of elements lives in the method argument rather than being fixed by the method name.

### 5.2. Combining a Value Set with Other Conditions

```java
List<Customer> activeInSelectedCities =
    repository.findByStatusAndCityIn(
        "ACTIVE",
        java.util.List.of("HANOI", "DANANG")
    );
```

Meaning:

```sql
WHERE c.`status` = "ACTIVE"
  AND c.`city` IN ["HANOI", "DANANG"]
```

If you also add a point range:

```java
List<Customer> findByStatusAndCityInAndLoyaltyPointsBetween(
    String status,
    java.util.Collection<String> cities,
    Integer lower,
    Integer upper
);
```

then the parameter order must be **status → cities → lower → upper**. There is no need to overcomplicate method names when there are only two or three clear conditions; however, if the filter set changes dynamically per request, an explicit query API is easier to maintain.

### 5.3. Empty Sets, Nulls, and Duplicates

Cases that should not be overlooked:

| Input | Issue | Rule the service layer should define |
| --- | --- | --- |
| `[]` | No values selected. | Can return an empty result before querying if that is the business intent. |
| `null` | No list provided. | Distinguish "filter not applied" from "invalid input". |
| `["HANOI", "HANOI"]` | Duplicate values. | Can deduplicate before calling the repository. |
| Overly long list | Increases parameter/query size and execution cost. | Enforce reasonable limits; consider another query model if needed. |
| Set containing `null` | SQL++ semantics may differ from regular values. | Handle null/missing intentionally in separate logic. |

Do not rely on implicit behavior when passing an empty or null collection to a repository, as it can vary by version. The service layer should enforce a clear input contract.

Example handling an empty state under the rule "no city selected ⇒ no results":

```java
public List<Customer> findInCities(
    java.util.Collection<String> cities,
    CustomerRepository repository
) {
    if (cities == null) {
        throw new IllegalArgumentException("cities must not be null");
    }
    if (cities.isEmpty()) {
        return java.util.List.of();
    }
    return repository.findByCityIn(cities);
}
```

### 5.4. Negating a Value Set: `NotIn`

In Spring Data, `NotIn` typically expresses "value is not in the set":

```java
// Use only when your actual Spring Data Couchbase version supports it.
List<Customer> findByStatusNotIn(
    java.util.Collection<String> excludedStatuses
);
```

In SQL++, pay special attention to `NULL`/`MISSING` and three-valued logic. `NOT IN` does not mean "every document outside the set is returned," especially when a field is missing or the input array contains null. Test these cases; if exact exclusion logic is required, use `@Query` and write the condition explicitly.

## 6. Sample Data for Boundary Testing

Suppose `customers` contains the following records:

| ID | `status` | `city` | `loyalty_points` |
| --- | --- | --- | ---: |
| `c01` | ACTIVE | HANOI | 99 |
| `c02` | ACTIVE | DANANG | 100 |
| `c03` | ACTIVE | HANOI | 149 |
| `c04` | SUSPENDED | HANOI | 150 |
| `c05` | ACTIVE | HCM | 151 |
| `c06` | ACTIVE | DANANG | 200 |

Verify the **set of IDs** that should be returned:

| Repository call | Expected ID set |
| --- | --- |
| `findByLoyaltyPointsGreaterThan(100)` | `{c03, c04, c05, c06}` |
| `findByLoyaltyPointsGreaterThanEqual(100)` | `{c02, c03, c04, c05, c06}` |
| `findByLoyaltyPointsLessThan(100)` | `{c01}` |
| `findByLoyaltyPointsLessThanEqual(100)` | `{c01, c02}` |
| `findByLoyaltyPointsBetween(100, 150)` | `{c02, c03, c04}` |
| `findByLoyaltyPointsIn(List.of(100, 150, 200))` | `{c02, c04, c06}` |
| `findByStatusAndLoyaltyPointsBetween("ACTIVE", 100, 150)` | `{c02, c03}` |
| `findByStatusAndCityIn("ACTIVE", List.of("HANOI", "DANANG"))` | `{c01, c02, c03, c06}` |

ID sets are written unordered: without `Sort`/`OrderBy`, SQL++ does not guarantee a stable order.

### 6.1. `Between` and `In` Are Not Interchangeable

- `Between(100, 150)` accepts **every value in the interval**: 100, 101, 102, ..., 150.
- `In([100, 150])` accepts **only two specific values**: 100 and 150.
- `In([100, 150, 200])` includes 200, even though it lies outside 100–150.

A common mistake is using `In` when the product requires a continuous range, or using `Between` when there are only a few discrete codes/labels.

### 6.2. Multiple Conditions on the Same Property

To represent the half-open interval `100 ≤ points < 150`, the intent can be named:

```java
List<Customer>
findByLoyaltyPointsGreaterThanEqualAndLoyaltyPointsLessThan(
    Integer minInclusive,
    Integer maxExclusive
);
```

The sample result set will be `{c02, c03}`, excluding `c04` at the upper bound of 150.

## 7. `And` and `Or` Combined with Comparison Operators

Relational operators apply to the **property immediately preceding the suffix**:

```java
List<Customer> findByStatusAndLoyaltyPointsGreaterThan(
    String status, Integer minPoints
);
```

meaning `status = ? AND loyalty_points > ?`.

If you add `Or`:

```java
List<Customer> findByStatusAndLoyaltyPointsGreaterThanOrCity(
    String status, Integer minPoints, String city
);
```

Spring Data's parser reasonably interprets this as:

```text
(status = ? AND loyalty_points > ?)
OR
(city = ?)
```

This is **different** from:

```text
status = ?
AND
(loyalty_points > ? OR city = ?)
```

In segmentation filtering, the two expressions can return substantially different customer sets. If you need arbitrary parentheses, dynamic conditions, or large `OR` groups, prefer `@Query` with explicit SQL++ so readers can easily verify the logic.

## 8. Data Types, `NULL`, and `MISSING`

Couchbase stores data as JSON, so the same field can be absent, `null`, or present with an unexpected type.

Consider two documents:

```json
{"status": "ACTIVE", "loyalty_points": null}
```

```json
{"status": "ACTIVE"}
```

In SQL++:

- `NULL` is an explicitly stored null value.
- `MISSING` indicates the field does not exist.
- Numeric comparisons like `loyalty_points > 100` against `NULL`/`MISSING` do not evaluate to `true` like normal comparisons; these documents generally fail the `WHERE` filter.
- A field like `"loyalty_points": "120"` is a **string**; do not assume it is treated like the number 120 in every comparison expression.

Therefore, do not use `findByLoyaltyPointsLessThan(100)` as a check for "customers without enough points" if business rules treat **no points recorded yet** as a distinct case. Design explicit rules to separate numeric values, nulls, and missing fields.

If you need to find documents missing a field, check the support of the `IsNull` keyword and the actual generated SQL++. SQL++ distinguishes `IS NULL` from `IS MISSING`; in some cases `@Query` is preferable to hoping a derived query merges the two concepts.

### 8.1. Why Mixed Data Types Are Dangerous

With values `99`, `"100"`, `101`, assuming all are numbers when running `Between(100, 150)` can yield unexpected results. In reality, SQL++ executes against Couchbase JSON **before** mapping results into Java entities. The mapper cannot fix server-side condition semantics when a field was stored with the wrong type.

The solution is normalizing data at write time, migrating inconsistent data, validating inputs, and writing tests on representative JSON documents.

## 9. Indexes for Equality, Range, and `IN`

Derived queries on content fields usually execute via SQL++ and require appropriate indexes to run efficiently. This section does not prescribe creating an index for every method, but explains how to map **condition patterns** to **index key order**.

Suppose Spring Data generates SQL++ with an entity-type discriminator condition on `_class`. An illustrative index:

```sql
CREATE INDEX ix_customers_type_status_points
ON `app`.`crm`.`customers`(
    `_class`,
    `status`,
    `loyalty_points`
);
```

This index can serve the filter:

```sql
WHERE c.`_class` = "example.crm.Customer"
  AND c.`status` = "ACTIVE"
  AND c.`loyalty_points` BETWEEN 100 AND 150
```

**Names, values, and the discriminator here are illustrative only.** Spring Data Couchbase may generate a different type condition or not follow the `_class` assumption above. Use the actual SQL++ and your application's entity configuration to decide on suitable indexes.

Practical guidelines:

1. **Equality first, range second:** For `status = ? AND loyalty_points > ?`, an index starting with equality fields followed by the range field is usually a sound starting point.
2. **Index prefixes:** With an index on `(_class, status, loyalty_points)`, a filter on `loyalty_points` alone may not use the index effectively because leading keys are missing.
3. **`IN` also has a cost:** Increasing the number of values changes how much of the index is scanned. Do not assume `IN` with tens of thousands of values is a good choice.
4. **Sorting and pagination:** `ORDER BY` can add overhead if the index does not support it. Inspect the execution plan before adding sort keys to an index.
5. **Maintenance cost:** Indexes affect writes, resources, and build time; reuse indexes where appropriate.

### 9.1. Inspecting Plans with `EXPLAIN`

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`loyalty_points` BETWEEN 100 AND 150;
```

The statement above illustrates the goal. When testing for real, include the predicates generated automatically by the framework and inspect actual projections/indexes; then evaluate the chosen index, scan cost, and whether a sort or fetch stage is present. Do not conclude an index is suitable merely because the query runs without error.

## 10. Return Values, Limits, and Consistency

### 10.1. Avoid Loading Entire Result Sets Unnecessarily

A `GreaterThanEqual(0)` condition can match most of a collection. If `List<Customer>` holds hundreds of thousands of documents, both application memory and network transfer time suffer.

You can add pagination:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Customer> findByStatusAndLoyaltyPointsBetween(
    String status,
    Integer lower,
    Integer upper,
    Pageable pageable
);
```

This method shares the core name of the `List`-returning variant while adding `Pageable`, so mind the parameter position (at the end) and Java method overloading.

Example call:

```java
var page = repository.findByStatusAndLoyaltyPointsBetween(
    "ACTIVE",
    100,
    150,
    org.springframework.data.domain.PageRequest.of(0, 20)
);
```

`Page` can trigger an extra count query to calculate the total; check its performance, especially on deep pages. If the UI only needs to know whether a next page exists, consider a return type with lighter semantics when supported by your version.

### 10.2. Document Written Just Now Not Visible to Range Query

There can be an update delay between a key-value write and the indexing/query subsystem:

```text
save(customer)                         -> document write succeeds
findById(customer.id)                  -> reading by ID may see it immediately
findByLoyaltyPointsBetween(100, 150)   -> SQL++ may not see it immediately
```

If business logic requires seeing a newly written document in a range query, consider an appropriate query scan consistency level—such as `REQUEST_PLUS` when supported by your library—or redesign the flow to read by ID. Stronger consistency can increase latency, so apply it only when business requirements genuinely demand it.

### 10.3. TTL, CAS, and Transactions

- **TTL:** Expired documents are no longer present to match range/set queries; result sets can change over time.
- **CAS/optimistic locking:** Filter queries only locate documents. If you subsequently update points or status, handle write conflicts with an appropriate concurrency mechanism rather than assuming the read locks the document.
- **Transactions:** A `findBy...` followed by `save(...)` sequence does not automatically become an atomic transaction. When business rules require atomicity across multiple operations, use the transaction solution appropriate for your SDK/Spring Data Couchbase version.

## 11. Reactive Repositories Still Use the Same Conditions

When an application uses the reactive API, the same method names can return `Flux`:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByLoyaltyPointsBetween(
        Integer lower, Integer upper
    );

    Flux<Customer> findByStatusAndCityIn(
        String status, java.util.Collection<String> cities
    );
}
```

Reactive programming changes **how results are consumed**, not the semantics of `Between`/`In`, index structure, or index update mechanics. If a web flow is already reactive end-to-end, avoid calling `block()` inside the request-processing path, as it negates non-blocking benefits.

## 12. When Is Explicit SQL++ Needed?

Method names work well for a few fixed conditions. Consider `@Query` or `CouchbaseTemplate` when:

- Ranges have optional bounds: only min, only max, both, or neither.
- Logical grouping such as `status = "ACTIVE" AND (points BETWEEN 100 AND 150 OR city IN [...])` is needed.
- Custom handling for `NULL`, `MISSING`, type casting, arithmetic expressions, or JSON array conditions is needed.
- Queries use `JOIN`/`UNNEST`/`GROUP BY`, custom projections, or require fine-grained control over SQL++ and query options.
- Filter conditions, sorting, and pagination vary across many runtime combinations.

Illustrative SQL++ expressing the condition clearly:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = $status
  AND (
    c.`loyalty_points` BETWEEN $minPoints AND $maxPoints
    OR c.`city` IN $cities
  );
```

This is illustrative SQL++, not a complete `@Query` statement you can copy into every Spring Data Couchbase version: parameter binding, projections for entity mapping, and discriminators must follow your actual library and configuration conventions.

## 13. Practice Exercises and Answers

Using the `c01`–`c06` dataset from Section 6:

**Exercise A.** Find customers with **at least 150 points**.

```java
List<Customer> findByLoyaltyPointsGreaterThanEqual(Integer min);
```

Calling `findByLoyaltyPointsGreaterThanEqual(150)` → expect `{c04, c05, c06}`.

**Exercise B.** Select ACTIVE customers with points **from 100 to 150**, inclusive on both ends.

```java
List<Customer> findByStatusAndLoyaltyPointsBetween(
    String status,
    Integer lower,
    Integer upper
);
```

Calling `findByStatusAndLoyaltyPointsBetween("ACTIVE", 100, 150)` → expect `{c02, c03}`.

**Exercise C.** Select ACTIVE customers in HANOI or DANANG.

```java
List<Customer> findByStatusAndCityIn(
    String status,
    java.util.Collection<String> cities
);
```

Calling `findByStatusAndCityIn("ACTIVE", List.of("HANOI", "DANANG"))` → expect `{c01, c02, c03, c06}`.

**Exercise D.** Requirement: `100 ≤ points < 150`. Can you use `Between(100, 150)`? **No**, because it will include 150 as well. Use the two corresponding boundary conditions as in Section 4.1; on the sample dataset, expect `{c02, c03}`.

**Exercise E.** Add document `c07` with `status = "ACTIVE"` and `loyalty_points = null`, and `c08` with `status` but without the `loyalty_points` field. Explain why they should not be considered to satisfy the numeric condition `loyalty_points BETWEEN 100 AND 150`. Then test separate SQL++ expressions for `NULL` and `MISSING` according to business requirements.

### Pre-Deployment Checklist

| Check question | Why it matters |
| --- | --- |
| Does the condition include the right boundary values? | Distinguishes `>` from `>=`, and `BETWEEN` from half-open intervals. |
| Are the two bounds ordered properly? | Inverted bounds can return empty or unexpected results. |
| Does `In` represent a discrete set or a continuous range? | These are two different kinds of filters. |
| Could the value list be empty, null, or overly long? | Requires an input contract and resource limits. |
| Does real JSON data have the right numeric/string/time type? | The Query Service filters on JSON before mapping to Java. |
| Are there `NULL` or `MISSING` documents? | They must not be conflated with 0 or an empty string. |
| Is the index suited to equality + range? | Index key order and selectivity affect performance. |
| Are pagination and scan consistency needed? | Controls large payloads and satisfies recently written data requirements. |

## 14. Key Takeaways

**`GreaterThan`, `GreaterThanEqual`, `LessThan`, and `LessThanEqual`** specify comparison operators and whether boundaries are included. **`Between`** represents a bounded range and under standard SQL++ semantics includes both bounds; **`In`** represents a discrete set of values. When combining with `And`/`Or`, keep parameter order and condition grouping accurate.

In Spring Data Couchbase, a properly named derived query still requires **correct mapping**, **consistent JSON types**, **suitable indexes**, **reasonably bounded return types**, and **query consistency** aligned with business needs. For dynamic conditions, special `NULL`/`MISSING` handling, or complex expressions, use `@Query`/`CouchbaseTemplate` to write clear, verifiable SQL++.
