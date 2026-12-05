# Conditions for Nested Data and Java Property Names

In **SPRING_DATA_COUCHBASE**, derived queries allow Spring Data to infer search conditions from repository method names. When documents contain nested objects, a condition may need to reference not only `status` or `email`, but also values inside `address.city` or `profile.contact.email`. Proper method naming must be based on **Java property paths**, while the SQL++ query executes against **JSON field paths** resolved by document mapping.

This lesson belongs to the **Derived Queries** chapter and focuses on **conditions for nested data and Java property names**. It explains path-resolution rules, how to handle collisions between flat property names and concatenated nested property names, the role of `@Field`, and limitations when querying arrays of objects. This is an essential part of the Couchbase data access layer in Spring Data, where repositories and `CouchbaseTemplate` coordinate with SQL++, bucket/scope/collection, indexes, TTL, CAS, transactions, and reactive APIs to keep data accurate and the system operational.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Java properties**, **JSON fields**, and **document IDs** in Spring Data Couchbase.
2. Read entity structures and express conditions on nested objects using property paths.
3. Explain why `findByAddressCity(...)` can differ from `findByAddress_City(...)`.
4. Use `@Field` to map Java property names to JSON, even across multiple nesting levels.
5. Combine property paths with `And`, `In`, comparisons, `Sort`, and `Pageable` when supported by your version.
6. Recognize `NULL`, `MISSING`, and nested data missing an intermediate level.
7. Design indexes for JSON paths, distinguish nested objects from **arrays of objects**, and know when to use explicit SQL++.
8. Test derived queries using edge-case data, `EXPLAIN`, and post-write consistency scenarios.

## 2. Three Naming Layers to Distinguish

Suppose a document resides in bucket `app`, scope `crm`, collection `customers`, with the following structure:

```json
{
  "status": "ACTIVE",
  "email": "lan@example.test",
  "address_info": {
    "city_name": "HANOI",
    "district_name": "CAU_GIAY",
    "details": {
      "zone": "NORTH"
    }
  },
  "address_city": "HCM",
  "contacts": [
    {"type": "MOBILE", "value": "0900000001"},
    {"type": "EMAIL", "value": "lan@example.test"}
  ]
}
```

This example intentionally stores **city information in two places**:

- `address_info.city_name`: the city inside the nested address object.
- `address_city`: a flat string field at the document root, perhaps from a legacy system.

The document also has an ID, such as `customer::1001`, managed by Couchbase separately from the JSON body.

| Naming layer | Example | Role |
| --- | --- | --- |
| **Java property** | `address`, `city`, `addressCity` | Java names parsed by Spring Data from the method name. |
| **JSON field** | `address_info`, `city_name`, `address_city` | Actual paths in the document and in SQL++/indexes. |
| **Document ID** | `customer::1001` | Key-value key, typically mapped via `@Id`. |

A common mistake is seeing `address_info.city_name` in JSON and declaring `findByAddressInfoCityName`, even though the Java entity actually has `address.city`. Validity is determined by the **entity model**, not by concatenating JSON key names.

## 3. Declaring Java Models to Map Nested Objects

Assume the connection to bucket `app` is configured and the application uses scope/collection annotations compatible with the chosen Spring Data Couchbase version.

```java
package example.crm;

import java.util.List;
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
    private String email;

    @Field("address_info")
    private Address address;

    @Field("address_city")
    private String addressCity;

    @Field
    private List<Contact> contacts;

    protected Customer() {
        // For the mapping mechanism.
    }

    // Business constructors and getters/setters omitted.
}

class Address {

    @Field("city_name")
    private String city;

    @Field("district_name")
    private String district;

    @Field
    private AddressDetails details;

    protected Address() {}

    // Getters/setters omitted.
}

class AddressDetails {

    @Field
    private String zone;

    protected AddressDetails() {}

    // Getters/setters omitted.
}

class Contact {

    @Field
    private String type;

    @Field
    private String value;

    protected Contact() {}

    // Getters/setters omitted.
}
```

In this entity:

- Java `Customer.address` corresponds to JSON `address_info`.
- Java `Customer.address.city` corresponds to JSON `address_info.city_name`.
- Java `Customer.address.details.zone` corresponds to JSON `address_info.details.zone`.
- Java `Customer.addressCity` corresponds to JSON `address_city`.
- Java `Customer.contacts` is **a list of objects**, unlike the single `address` object.

Object components are mapped according to Spring Data Couchbase rules and converters. If custom converters are used, actual stored data may differ from the example structure; inspect both the persisted JSON and the queries generated by the framework.

## 4. Derived Queries Use Java Property Names, Not JSON Field Names

A repository searching for a city inside a nested object can declare property paths:

```java
package example.crm;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByAddress_City(String city);

    List<Customer> findByStatusAndAddress_City(
        String status, String city
    );

    List<Customer> findByAddress_District(String district);

    List<Customer> findByAddress_Details_Zone(String zone);

    List<Customer> findByAddressCity(String flatAddressCity);
}
```

The `_` character in `Address_City` is **not** a character in the JSON field name. It is an **explicit property-path separator** in Spring Data's method-name parser: starting at property `address`, then navigating into property `city`.

How the methods above are interpreted:

| Method name | Java property | Targeted JSON |
| --- | --- | --- |
| `findByAddress_City` | `address.city` | `address_info.city_name` |
| `findByStatusAndAddress_City` | `status` and `address.city` | `status` and `address_info.city_name` |
| `findByAddress_District` | `address.district` | `address_info.district_name` |
| `findByAddress_Details_Zone` | `address.details.zone` | `address_info.details.zone` |
| `findByAddressCity` | `addressCity` | `address_city` |

The method `findByAddress_City("HANOI")` can be illustrated in SQL++ as:

```sql
-- Expresses logic, not verbatim SQL++ across every version.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`address_info`.`city_name` = $city;
```

Spring Data Couchbase may add document metadata, an entity-type discriminator condition, and different parameter bindings. When evaluating correctness or indexes, inspect the actual query generated by the library.

### 4.1. Why Is `findByAddressInfoCityName` Wrong?

This method makes the parser look for properties named `addressInfoCityName`, or attempt to split it into corresponding Java properties. However, the entity has neither `addressInfo` nor `cityName` there: `address_info` and `city_name` are only **JSON** names declared via `@Field`.

In the example, you must use `findByAddress_City` to express `Customer.address.city`. On a different entity whose Java property is genuinely named `addressInfo` containing a `cityName` property, the naming would differ. There is no standalone rule for "converting JSON snake_case to method CamelCase" independently of the Java model.

## 5. Why Is the Underscore `_` Needed to Separate Paths?

Spring Data Commons includes a property-path parser: when encountering a method name like `findByAddressCity`, the parser tries to resolve a property named `addressCity` on the root entity; if none exists, it may interpret the path as `address.city` depending on model structure and parsing rules.

This introduces **ambiguity** if the entity simultaneously has:

```java
@Field("address_info")
private Address address;

@Field("address_city")
private String addressCity;
```

Both fields are valid yet mean different things. Parsing rule:

```java
findByAddressCity("HANOI")
```

prefers the **flat** property `addressCity` when that property exists. Meanwhile:

```java
findByAddress_City("HANOI")
```

forces the parser to follow the **nested** path `address.city`.

### 5.1. Data Example Showing the Difference

Suppose a document stores:

```json
{
  "address_city": "HCM",
  "address_info": {
    "city_name": "HANOI"
  }
}
```

These two calls are not equivalent:

```java
repository.findByAddressCity("HANOI");
// Versus:
repository.findByAddress_City("HANOI");
```

The first searches root-level `address_city`, which is `HCM`, so it **does not match** the document. The second searches `address_info.city_name`, which is `HANOI`, so it **matches**.

If you use `findByAddressCity` to define a new filter when business rules require the nested address's city, the code may run without errors yet return wrong results. This is a harder bug to spot than a parser failure rejecting a nonexistent property name.

### 5.2. `_` in Methods Differs from `_` in JSON

- `Address_City`: the `_` character is syntax separating **property paths** in a Spring Data method name.
- `address_info`, `city_name`: the `_` character is part of the JSON key name.
- `AddressCity`: no separator character; can point directly to the Java property `addressCity`.

Do not try to name a Java property `address_city` just to match JSON; doing so confuses the parser and breaks Java naming conventions. Keep Java property names idiomatic and use `@Field` for physical field mapping.

## 6. Combining Nested Conditions with Root-Level Fields

Example: find **ACTIVE** customers in city **HANOI**:

```java
List<Customer> findByStatusAndAddress_City(
    String status, String city
);
```

Call:

```java
List<Customer> customers = repository
    .findByStatusAndAddress_City("ACTIVE", "HANOI");
```

SQL++ intent:

```sql
WHERE c.`status` = "ACTIVE"
  AND c.`address_info`.`city_name` = "HANOI"
```

The method name expresses two conditions: one root-level property (`status`) and one nested property (`address.city`). Parameter order must match the property order in the method name.

Similarly, combining two nested properties:

```java
List<Customer> findByAddress_CityAndAddress_District(
    String city,
    String district
);
```

Intent:

```sql
WHERE c.`address_info`.`city_name` = "HANOI"
  AND c.`address_info`.`district_name` = "CAU_GIAY"
```

If mixing multiple `And` and `Or` clauses, check how the parser groups conditions. For complex parenthesized business logic, explicit SQL++ via `@Query` is usually easier to read than a long method name.

## 7. Paths Deeper Than Two Levels

When the model has `Customer.address.details.zone`, the method name can mark each boundary:

```java
List<Customer> findByAddress_Details_Zone(String zone);
```

Call:

```java
List<Customer> northCustomers =
    repository.findByAddress_Details_Zone("NORTH");
```

The expected JSON path is `address_info.details.zone`. When using multi-level nested properties, verify:

1. Each segment corresponds to an exact Java property: `address` → `details` → `zone`.
2. The Java type at each level is recognized by the document mapper as an appropriate object.
3. Whether JSON names are overridden by `@Field` or custom converters.
4. Whether generated SQL++ references the exact stored JSON path.
5. Whether an index supports the actual path and predicate.

**Version limitation:** The property-path parser belongs to Spring Data Commons, but the ability to generate valid SQL++ for a specific nested structure depends on Spring Data Couchbase and its mapping layer. Therefore, test against your actual application version before relying on a deeply nested method name. If derived queries do not support the desired path properly, use `@Query` or `CouchbaseTemplate` to express the condition explicitly.

## 8. Combining Paths with `In`, Comparisons, and Sorting

Familiar Spring Data suffixes can express conditions on nested properties, provided your Couchbase repository version supports the combination used.

Example: find customers in one of several cities:

```java
List<Customer> findByAddress_CityIn(
    java.util.Collection<String> cities
);
```

Interpretation:

```sql
WHERE c.`address_info`.`city_name` IN ["HANOI", "DANANG"]
```

Or look up by postal code if the model stores it as a string:

```java
List<Customer> findByAddress_PostalCode(String postalCode);
```

For the last method to be valid, you must **add the `postalCode` property to class `Address`**, for instance `@Field("postal_code") private String postalCode;`. In the current model, `Address` does not have that property; declaring the method without updating the entity will cause a property-parsing error. This illustrates that method names must come from the Java model—you cannot invent a property merely because JSON contains a similar key.

### 8.1. Pagination and Sorting

You can declare a paginated method:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Customer> findByStatusAndAddress_City(
    String status,
    String city,
    Pageable pageable
);
```

If you need to sort by a nested city, a property path like `address.city` can be passed through the `Sort` API **when your module/version supports translating the path to a JSON field**:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

var page = repository.findByStatusAndAddress_City(
    "ACTIVE",
    "HANOI",
    PageRequest.of(
        0,
        20,
        Sort.by(Sort.Direction.ASC, "address.city")
    )
);
```

Inspect the generated SQL++ to confirm that `Sort` uses `address_info.city_name` and a suitable index. Do not assume every nested sort construct or `OrderByAddress_City` keyword is uniformly supported across all Couchbase versions. When datasets have duplicate sort values, add a tie-breaker key for stable pagination.

`Page` may trigger a count query in addition to the data query. If you only need the next page and not the total count, consider another pagination type supported by your version to avoid expensive counts.

## 9. Nested Objects and Arrays of Objects Are Two Different Problems

With a single object:

```json
{
  "address_info": {
    "city_name": "HANOI"
  }
}
```

the path `address_info.city_name` clearly denotes **one** value.

However, with an array of objects:

```json
{
  "contacts": [
    {"type": "MOBILE", "value": "0900000001"},
    {"type": "EMAIL", "value": "lan@example.test"}
  ]
}
```

a requirement to "find documents having **a contact element** with `type = MOBILE` and `value = 0900000001`" requires evaluating **the same element** of the array. Do not assume a name like `findByContacts_TypeAndContacts_Value` produces the same meaning. The parser may not support collection traversal as expected, and the two conditions could also inadvertently match different array elements if the expression is not grouped properly.

SQL++ requiring a single element to satisfy both conditions can be written explicitly:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE ANY contact IN c.`contacts`
      SATISFIES contact.`type` = "MOBILE"
            AND contact.`value` = "0900000001"
      END;
```

The meaning of `ANY ... SATISFIES ... END` is that **at least one** element in the `contacts` array satisfies both predicates simultaneously. This is an ideal case for explicit SQL++ via `@Query` or a flexible query API like `CouchbaseTemplate`, paired with an appropriate array index if queries are frequent and data volume is large.

**Key distinction:** `In` in `findByAddress_CityIn(cities)` checks whether **one scalar field** belongs to a passed-in set of values. It does not turn access to the `contacts` object array into an existential condition over one element. The two goals require different expressions.

## 10. `NULL`, `MISSING`, and Missing Parent Objects

JSON can exist in any of these states:

```json
{"address_info": {"city_name": "HANOI"}}
```

```json
{"address_info": {"city_name": null}}
```

```json
{"address_info": {}}
```

```json
{"address_info": null}
```

```json
{}
```

For a query looking for `address_info.city_name = "HANOI"`, only the first document containing `"HANOI"` is expected to match. The remaining cases differ:

- `address_info` exists, but `city_name` is `NULL`.
- `address_info` object exists, but `city_name` is absent → the path can evaluate to `MISSING`.
- `address_info` is `NULL` or completely `MISSING` → the nested path has no string value to compare.

Do not conflate `NULL` and `MISSING` in Couchbase. SQL++ provides `IS NULL` and `IS MISSING` to make intent explicit:

```sql
-- Only match when city_name is stored as null.
WHERE c.`address_info`.`city_name` IS NULL

-- Check for a missing path expression.
WHERE c.`address_info`.`city_name` IS MISSING
```

When the parent object is absent or of the wrong type, verify the expression result and desired semantics, especially if business rules distinguish a **missing parent** from a **missing child field**. In that case, check each level separately in SQL++ rather than relying on an `IsNull` method name.

If the query creator supports the `IsNull` keyword for nested properties, do not assume it also matches `MISSING`. To handle each state separately, write `@Query` and test against real documents.

## 11. Indexes for Nested JSON Paths

Derived queries filtering on content fields usually execute through the Query Service and SQL++ indexes. Indexes must reference **physical JSON paths**, not Java properties.

Assuming Spring Data Couchbase in your application generates an entity-type discriminator predicate via `_class`, an illustrative index is:

```sql
CREATE INDEX ix_customer_type_status_address_city
ON `app`.`crm`.`customers`(
  `_class`,
  `status`,
  `address_info`.`city_name`
);
```

This index can be useful for the filter:

```sql
WHERE c.`_class` = "example.crm.Customer"
  AND c.`status` = "ACTIVE"
  AND c.`address_info`.`city_name` = "HANOI"
```

**Illustrative only:** the discriminator name/value and the actual framework-generated query depend on mapping configuration. If the application does not use `_class` as assumed, design a different index. Never copy an index blindly without inspecting the actual SQL++.

Guidelines:

1. Cross-reference property `address.city` with JSON `address_info.city_name`, including `@Field` aliases declared at every level.
2. For combined conditions, consider the order of equality and range fields in the index; do not assume an index on root-level `address_city` works for `address_info.city_name`.
3. A composite index like `(_class, status, address_info.city_name)` may fit queries that filter on type and status first, but is not necessarily optimal when searching only by city.
4. Nested fields may be `MISSING` in many documents; inspect how the index stores and handles missing values in the execution plan and against query goals.
5. Do not create a new index for every repository method; weigh selectivity, write cost, and resources.

### 11.1. Inspecting with `EXPLAIN`

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`address_info`.`city_name` = "HANOI";
```

This SQL++ only describes the logic. Before concluding an index is suitable, use the exact SQL++ executed by Spring Data, including discriminator/projection if present, then inspect the chosen index, scan volume, fetch stage, and sort stage on representative data.

For the `contacts` array, you may need an **array index** and corresponding `ANY` predicate; an index on a single object field does not automatically optimize queries over arrays.

## 12. Return Types and Querying Missing Data

Common signatures:

```java
List<Customer> findByAddress_City(String city);

long countByAddress_City(String city);

boolean existsByStatusAndAddress_City(
    String status, String city
);
```

Meaning:

| Return type | When to use | Notes |
| --- | --- | --- |
| `List<Customer>` | Multiple documents needed. | May load a large set; limit or paginate. |
| `Page<Customer>` | Pagination and total count needed. | May issue an extra count query. |
| `long` with `countBy...` | Only the count is needed. | Avoids loading full entities. |
| `boolean` with `existsBy...` | Only checking if at least one document exists. | Does not guarantee uniqueness. |
| `Optional<Customer>` | Business rules guarantee 0 or 1 document. | Multiple matches may throw an error. |

**Especially with missing data:** If many documents lack `address_info` or `city_name`, they do not become an "empty city" match unless the SQL++ is written to treat them that way. If a screen needs to find "customers who haven't updated their address," write a filter specifically for missing-address states rather than passing an empty string to `findByAddress_City("")` hoping it matches.

## 13. Consistency, TTL, CAS, Transactions, and Reactive

### 13.1. Why Does `findByAddress_City` Miss a Newly Updated Address?

In Couchbase, the key-value path and SQL++ indexes can update at different cadences:

```text
save(customer)                   -> document write succeeds
findById(customer.id)            -> lookup by ID via key-value
findByAddress_City("HANOI")      -> SQL++ query via index
```

Queries on nested fields may not see changes immediately if the index has not yet reflected the write. If the application must immediately read back by `address.city`, consider an appropriate query scan consistency level (such as `REQUEST_PLUS` equivalent when supported by the API/version) or look up by document ID. Higher consistency levels can increase query latency.

### 13.2. TTL, CAS, and Transactions

- **TTL:** Expired documents can disappear from all queries even when property paths and city values have not changed.
- **CAS/optimistic locking:** Reading documents via `findByAddress_City` does not lock data before a subsequent `save`; when multiple processes edit an address, handle write conflicts with an appropriate concurrency mechanism.
- **Transactions:** `findBy...` followed by `save(...)` does not automatically form an atomic transaction. If business rules require updating addresses synchronously across multiple documents, evaluate transactions and SDK/Spring Data Couchbase support limits.

### 13.3. Using a Reactive Repository

The same property paths can be expressed in a reactive repository, changing result consumption to Reactor types:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByAddress_City(String city);

    Flux<Customer> findByStatusAndAddress_City(
        String status, String city
    );

    Mono<Customer> findById(String id);
}
```

`Flux<Customer>` emits multiple results; `Mono<Customer>` emits at most one. The reactive API does not eliminate index requirements, nor does it automatically fix mappings or `NULL`/`MISSING` issues. When using reactive end-to-end, avoid calling `block()` on a web processing thread to get synchronous results unless properly isolated by design.

## 14. Practice Exercise with a Small Dataset

Consider six documents:

| ID | `status` | `address_info.city_name` | `address_city` | `address_info.district_name` |
| --- | --- | --- | --- | --- |
| `c01` | ACTIVE | HANOI | HCM | CAU_GIAY |
| `c02` | ACTIVE | HCM | HANOI | DISTRICT_1 |
| `c03` | SUSPENDED | HANOI | HANOI | BA_DINH |
| `c04` | ACTIVE | `NULL` | DANANG | — |
| `c05` | ACTIVE | `MISSING` | HANOI | — |
| `c06` | ACTIVE | Hanoi | HCM | LONG_BIEN |

In `c04`, `address_info.city_name` may exist and store `null`; in `c05`, that field is absent or its parent object is missing. The "—" symbol in the table means no value is provided for the example, without implying how the JSON was written.

**Exercise A — Find by city inside the address object.**

```java
List<Customer> findByAddress_City(String city);
```

Calling `findByAddress_City("HANOI")` → expected ID set `{c01, c03}`.

**Exercise B — Find by root-level city.**

```java
List<Customer> findByAddressCity(String city);
```

Calling `findByAddressCity("HANOI")` → expected ID set `{c02, c03, c05}`. The two result sets differ even though the property names look nearly identical.

**Exercise C — Combine status and nested property.**

```java
List<Customer> findByStatusAndAddress_City(
    String status, String city
);
```

Calling `findByStatusAndAddress_City("ACTIVE", "HANOI")` → only `{c01}`.

**Exercise D — Look up a group of cities.**

```java
List<Customer> findByAddress_CityIn(
    java.util.Collection<String> cities
);
```

Calling `findByAddress_CityIn(List.of("HANOI", "HCM"))` → ID set `{c01, c02, c03}`. To include `Hanoi` with different casing, define an explicit case-insensitive search rule; do not assume `In` handles it automatically.

**Exercise E — Check `NULL` and `MISSING`.**

Test two separate SQL++ queries to identify which documents have a null value and which paths are missing. If you need to distinguish a **missing parent object** from a **missing child field**, add separate checks for each level.

### 14.1. Pre-Production Checklist

| Question | Why it needs checking |
| --- | --- |
| Is the name in the method a Java property? | The Spring Data parser reads properties, not JSON field names directly. |
| Which path is being selected: `addressCity` or `address.city`? | Flat and nested properties can hold different data. |
| Is `_` needed to separate properties explicitly? | Prevents the parser from preferring another property due to name collision. |
| Does `@Field` at each level point to the right JSON key? | JSON aliases determine the SQL++ and indexes needed. |
| Is the target field an object or an array? | Arrays require element-level semantics and may need `ANY`. |
| Can parent/child objects be `NULL` or `MISSING`? | Equality filters do not equate to "address not provided yet". |
| Is the index built on the exact JSON path? | An index on a flat field does not automatically serve a nested field. |
| Are pagination and stable sorting required? | Prevents loading overly large sets or getting non-deterministic ordering. |
| Must records be visible immediately after `save`? | SQL++ depends on index freshness per scan consistency. |

## 15. When Should You Use `@Query` or `CouchbaseTemplate`?

Derived queries are clear enough when conditions traverse only a few mapped single or nested properties. Switch to explicit SQL++ if you need:

- Conditions on **the same element within an array of objects** (e.g., `ANY ... SATISFIES`).
- Separate `NULL`/`MISSING` checks on parent objects and child fields.
- Multiple `And`/`Or` combinations, logical parentheses, or optional filters.
- SQL++ functions, special projections, index tuning, `JOIN`, `UNNEST`, or aggregations.
- Your Spring Data Couchbase version does not clearly support the desired nested path or keyword.
- Very deep or dynamically varying JSON structures that make method names hard to maintain.

`@Query` fits when the SQL++ statement is fixed but requires full expressive power over conditions. `CouchbaseTemplate` helps when the service layer must assemble filters dynamically from runtime options. With both, use parameter binding and projection structures following Spring Data Couchbase conventions. Never copy JPA JPQL directly into Couchbase queries.

## 16. Key Takeaways

**Derived query method names rely on Java properties; SQL++ and indexes rely on physical JSON paths.** `@Field` bridges the two sides. When an entity has both `addressCity` and `address.city`, use `Address_City` to explicitly designate the nested path and prevent the parser from resolving the flat property.

Nested objects and arrays of objects require different querying patterns; `NULL`/`MISSING` must also be handled according to business rules. A reliable implementation brings together **document mapping**, **repositories**, **SQL++**, **indexes**, **pagination**, and **consistency**, verified with documents containing distinct flat and nested values. When logic outgrows a few clear property paths, use `@Query` or `CouchbaseTemplate` to keep queries transparent, tunable, and maintainable.
