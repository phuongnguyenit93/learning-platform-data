# Derived Queries and @Query with Reactive Return Types

In **SPRING_DATA_COUCHBASE**, a reactive repository can query Couchbase in two primary ways: **deriving queries from method names** (*derived queries*) and **declaring explicit SQL++ with `@Query`**. Both can return Project Reactor's `Mono<T>` or `Flux<T>`, yet they differ in how predicates are expressed, how much query control you have, how document metadata is managed, and the risks when business rules grow complex.

For example, "find all ACTIVE customers of a tenant" fits `findByTenantIdAndStatus`. However, a requirement like "find ACTIVE customers belonging to this tenant that are (in one of the specified cities **or** have points above a threshold), sorted by code and limited" needs explicit logical grouping; `@Query` can be easier to read and test than an overly long method name.

This lesson belongs to the **Reactive Access** chapter and focuses on the contract of `Mono`/`Flux`, the two ways of generating SQL++, parameter binding, projections/metadata, result limits, sorting, and consistency. It fits into the broader goal of building the Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`/`ReactiveCouchbaseTemplate`, and SQL++ over buckets/scopes/collections; indexes, TTL, CAS, transactions, and backpressure directly affect correctness and operability.

> **Principle:** Reactor determines **how** a query is consumed; derived queries or `@Query` determine **which query** is sent to Couchbase. `Flux` does not replace `WHERE`, `ORDER BY`, or `LIMIT`, and `Mono` does not guarantee that the queried value is unique.

## 1. Learning Objectives

After this lesson, you can:

1. Declare a `ReactiveCouchbaseRepository` with derived query methods returning `Flux<Customer>` or `Mono<Customer>`.
2. Read method names in terms of **Java properties**, `@Field`, comparison keywords, and `And`/`Or` logic.
3. Recognize when a derived query becomes too long or cannot express logical parentheses, JSON `MISSING`, array expressions, or aggregations.
4. Write a `@Query` expressing SQL++ with parameter binding and mandatory tenant conditions.
5. Understand the role of N1QL/SQL++ SpEL templates such as `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` in supported versions.
6. Distinguish queries returning **entities**, **scalars**, **DTOs/projections**, and document ID/CAS metadata.
7. Choose `Flux<T>`, `Mono<T>`, `Mono<Long>`, or `Mono<Boolean>` based on 0, 1, or many result cardinality.
8. Combine sorting/limiting and pagination without mistaking `Flux.take(n)` for `LIMIT n` at the Query Service.
9. Use `EXPLAIN` to inspect indexes and check query consistency right after writes.
10. Write integration tests with `StepVerifier` over datasets featuring cross-tenant cases, boundary values, null/missing fields, and sort order.

## 2. Preparing the Entity and Namespace

Suppose the CRM application uses bucket `app`, scope `crm`, collection `customers`. A sample document:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C002",
  "display_name": "Lan Anh",
  "email": "lan@example.test",
  "status": "ACTIVE",
  "city": "HANOI",
  "loyalty_points": 120,
  "address_info": {
    "district_name": "CAU_GIAY"
  }
}
```

Couchbase stores the document ID separately, such as `customer::tenant-a::C002`. Here `customer_code` is a business field assumed unique within a tenant. A reference entity:

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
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

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_code")
    private String customerCode;

    @Field("display_name")
    private String displayName;

    @Field
    private String email;

    @Field
    private String status;

    @Field
    private String city;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Field("address_info")
    private Address address;

    @Version
    private Long version;

    protected Customer() {
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getCustomerCode() { return customerCode; }
    public String getStatus() { return status; }
    public Integer getLoyaltyPoints() { return loyaltyPoints; }

    // Business constructors and other getters/setters omitted.
}

class Address {

    @Field("district_name")
    private String district;

    protected Address() {
    }
}
```

`@Field` maps Java properties to JSON fields. Therefore:

| Java Property | JSON Field in SQL++ |
| --- | --- |
| `tenantId` | `tenant_id` |
| `customerCode` | `customer_code` |
| `displayName` | `display_name` |
| `email` | `email` |
| `loyaltyPoints` | `loyalty_points` |
| `address.district` | `address_info.district_name` |

`@Id` represents the **document ID**, not necessarily a JSON `id` field. `@Version` supports optimistic locking/CAS per your Spring Data Couchbase version; do not assume the entity version is stored as an ordinary JSON integer.

The illustrative entity assumes Spring Boot/Couchbase is configured with the right bucket, scope, collection, converters, and credentials. The `@Query` patterns in this lesson must be verified against the **exact Spring Data Couchbase version in use**, as `@Query` syntax, SpEL macros, parameter binding, projections, and keyword support are not guaranteed identical across releases.

## 3. Reactive Repository and Return Contracts

Declaration:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface CustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

A call:

```java
Flux<Customer> active = repository.findByTenantIdAndStatus(
    "tenant-a", "ACTIVE"
);
```

returns a publisher for the caller to consume. For typical reactive repository operations, actual I/O work begins when the publisher receives a subscription. During publisher creation, Java code may still validate arguments or build query expressions depending on the implementation, so it does not mean *nothing at all runs yet*.

### 3.1. Choosing the Right Publisher Type

| Return type | Expected semantics | Example |
| --- | --- | --- |
| `Flux<Customer>` | 0 to many customers | Search by status/tenant. |
| `Mono<Customer>` | At most one customer | `findById` or a query guaranteed single-valued. |
| `Mono<Long>` | A count (per API support) | `countByTenantIdAndStatus`. |
| `Mono<Boolean>` | Whether matches exist | `existsByTenantIdAndEmail`. |
| `Mono<CustomerView>` | One DTO/projection | Single-row projection query when mapping is supported. |
| `Mono<Void>` | No item; completion-focused | Delete mutation or completion-only step. |

**Never infer uniqueness from `Mono<Customer>` alone.** If SQL++ matches multiple rows while the method declares only one element, verify how the framework behaves: throwing an error, taking one result, or applying a limit. When business logic asks for "the latest customer," specify explicit ordering and limits rather than merely declaring `Mono`.

### 3.2. `Mono.empty()` Is Not an Error

`findById` can complete empty when the document ID does not exist; connectivity, permission, or query errors must travel via `onError`. A JSON `NULL` on a field does not mean the publisher emits `null`; Reactive Streams forbids `onNext(null)`.

```java
import java.util.NoSuchElementException;

Mono<Customer> required = repository.findById(documentId)
    .switchIfEmpty(Mono.error(
        new NoSuchElementException("Customer not found")
    ));
```

`switchIfEmpty` does not convert Couchbase errors into not-found. Avoid blanket `onErrorResume(e -> Mono.empty())` calls, as they mask system outages as "no data."

## 4. Derived Queries: Reading Method Names to Understand Predicates

Candidate signatures:

```java
import java.util.Collection;
import reactor.core.publisher.Flux;

Flux<Customer> findByTenantIdAndStatus(
    String tenantId,
    String status
);

Flux<Customer> findByTenantIdAndLoyaltyPointsGreaterThanEqual(
    String tenantId,
    Integer minPoints
);

Flux<Customer> findByTenantIdAndCityIn(
    String tenantId,
    Collection<String> cities
);

Flux<Customer> findByTenantIdAndAddress_District(
    String tenantId,
    String district
);
```

Spring Data parses method names against **Java properties** (`tenantId`, `loyaltyPoints`, `address.district`). Spring Data Couchbase's query creator uses mapping metadata to build SQL++ referencing JSON fields.

Logical SQL++ for `findByTenantIdAndLoyaltyPointsGreaterThanEqual`:

```sql
-- Illustrates intent, not the literal statement generated by the framework.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`loyalty_points` >= $minPoints;
```

**The parser layer and backend layer are distinct.** A keyword recognized by Spring Data Commons in `PartTree` or supported by Spring Data JPA **does not prove** this version of Spring Data Couchbase generates the corresponding SQL++. Keywords like `IgnoreCase`, `IsNull`, `TopN`, `Between`, `In`, `NotIn`, nested arrays, and `deleteBy` must all be tested if you intend to use them.

### 4.1. Simple Predicate Chains Are Easy to Derive

For a method:

```java
Flux<Customer> findByTenantIdAndStatusAndCity(
    String tenantId,
    String status,
    String city
);
```

a reader naturally interprets it as:

```text
tenantId = ?
AND status = ?
AND city = ?
```

This works well when predicates are fixed and do not require complex grouping. If the application has many variants of status/city/time range/sort, lengthening method names further hurts reviewability.

### 4.2. Nested Property Paths Differ from JSON Field Names

The method:

```java
Flux<Customer> findByTenantIdAndAddress_District(
    String tenantId,
    String district
);
```

uses `_` to mark the property path boundary `address.district`, **not** to represent the JSON name `address_info.district_name`. The parser can become ambiguous if an entity has both `addressDistrict` and `address.district`; verify the actual JSON path in generated SQL++.

## 5. `@Query`: When You Want Explicit SQL++

Spring Data Couchbase's `@Query` lets you declare query text right alongside the repository method instead of deriving the entire predicate from the method name. It is especially useful when you need:

- Exact `AND`/`OR` parentheses, particularly for tenant isolation policies.
- `IS MISSING`, `IS NOT VALUED`, or handling heterogeneous JSON structures.
- Querying arrays of objects with `ANY ... SATISFIES ... END`.
- Custom projections, `GROUP BY`, aggregates, or `CASE` expressions.
- Multi-key `ORDER BY` and explicit limits alongside complex predicates.
- Fixed logic whose derived method name would be too long and hard to verify.

In releases supporting N1QL/SQL++ SpEL helpers, a common pattern uses `@Query` with SpEL:

```java
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface CustomerQueryRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    @Query("""
        #{#n1ql.selectEntity}
        WHERE #{#n1ql.filter}
          AND tenant_id = $1
          AND status = $2
        """)
    Flux<Customer> findActiveForTenant(
        String tenantId,
        String status
    );
}
```

This is a **candidate pattern to verify on your target release**. Spring Data Couchbase releases can differ in `@Query` syntax, SpEL macros, Java text block usage, default query context, and parameter conventions. In this example, `$1` and `$2` are **positional bind placeholders** for supported query styles, not string concatenation into SQL++.

### 5.1. Reading the Three Parts of the `@Query` Pattern

| Part | Role |
| --- | --- |
| `#{#n1ql.selectEntity}` | Spring Data Couchbase's entity select/projection template in supported versions; may include keyspace and mapping metadata. |
| `#{#n1ql.filter}` | The entity/type discriminator filter supplied by Spring Data for that context. |
| `tenant_id = $1 AND status = $2` | Business predicates written by the query author; values bound from method arguments. |

Do not replace `#{#n1ql.selectEntity}` with a stripped-down `SELECT c.*` and assume ID/CAS will still be populated without testing. Especially when an entity uses `@Version`, CAS metadata is essential for optimistic locking.

### 5.2. Macros and Exact Syntax Must Be Verified

The `#{#n1ql.selectEntity}`/`#{#n1ql.filter}` syntax appears across several Spring Data Couchbase releases. Do not assume that:

- Every release uses the same expressions and scope/collection resolution.
- Every DTO/projection can use the same macro as an entity.
- `@Query` automatically injects all tenant security filters.
- A `@Query` returning `Flux<Customer>` can simply be changed to `Mono<Page<Customer>>` and the framework will auto-generate a count query.
- Every reactive repository method supports the exact same semantics as an imperative repository.

If a query fails to run or maps incorrectly, start by checking the **resolved dependency version**, release documentation, generated SQL++, error message, and actual JSON documents.

## 6. Why Is `@Query` Needed for `AND`/`OR` Parentheses?

Suppose business rules require:

> Only customers of **tenant-a**, with status ACTIVE, and (**in HANOI/HCM** or **with 100 or more points**).

Correct predicate:

```text
tenant = "tenant-a"
AND status = "ACTIVE"
AND (
    city IN ["HANOI", "HCM"]
    OR loyaltyPoints >= 100
)
```

A misleading method name:

```java
Flux<Customer>
findByTenantIdAndStatusAndCityInOrLoyaltyPointsGreaterThanEqual(
    String tenantId,
    String status,
    java.util.Collection<String> cities,
    Integer minPoints
);
```

Standard `And`/`Or` precedence can produce:

```text
(tenantId = ? AND status = ? AND city IN ?)
OR loyaltyPoints >= ?
```

The second `OR` branch is **no longer constrained by tenant or status**. On a multi-tenant shared collection, this bug risks leaking data if authorization also relies on that query predicate.

### 6.1. SQL++ with Explicit Parentheses

A reference `@Query` example:

```java
@Query("""
    #{#n1ql.selectEntity}
    WHERE #{#n1ql.filter}
      AND tenant_id = $1
      AND status = $2
      AND (
           city IN $3
           OR loyalty_points >= $4
      )
    ORDER BY customer_code ASC
    """)
Flux<Customer> findEligibleForTenant(
    String tenantId,
    String status,
    java.util.Collection<String> cities,
    Integer minPoints
);
```

This example highlights **grouped logic and binding**. Verify that `Collection<String>` binds properly as a SQL++ array value in your version and executed query; otherwise, use the parameter type/options supported by your SDK. Never interpolate a client-supplied city list directly into query text.

### 6.2. Fixture Showing the Difference

| ID | Tenant | Status | City | Points | Allowed to be returned? |
| --- | --- | --- | --- | ---: | :---: |
| `c01` | tenant-a | ACTIVE | HANOI | 20 | ✓ |
| `c02` | tenant-a | ACTIVE | DANANG | 130 | ✓ |
| `c03` | tenant-a | SUSPENDED | HANOI | 200 | ✗ |
| `c04` | tenant-b | ACTIVE | HCM | 170 | ✗ |
| `c05` | tenant-b | SUSPENDED | DANANG | 0 | ✗ |
| `c06` | tenant-a | ACTIVE | HCM | 10 | ✓ |
| `c07` | tenant-a | ACTIVE | DANANG | 90 | ✗ |

With `cities=["HANOI","HCM"]` and `minPoints=100`, the correct result is **`{c01, c02, c06}`**. A derived query that groups `OR` improperly could include `c03` and `c04` because they meet the points threshold despite failing tenant/status checks.

**Safety rule:** Tenant and authorization predicates must wrap every `OR` branch; `@Query` provides explicit parentheses, while authentication/authorization policies must be enforced by the application.

## 7. `@Query` and Parameters: Bind Instead of Concatenating

When writing explicit SQL++, use placeholders for **values**:

```sql
WHERE tenant_id = $1
  AND status = $2
  AND loyalty_points >= $3
```

Meaning:

1. `$1` receives the authenticated tenant.
2. `$2` receives the validated status.
3. `$3` receives numeric points matching the JSON type.

Do not use:

```java
// Anti-pattern: illustrates the bug; do not put in an application.
String query = "SELECT * FROM customers WHERE status = '"
    + userProvidedStatus + "'";
```

Concatenating user input into SQL++ creates injection risks and breaks quoting, Unicode handling, data types, and query plan caching.

### 7.1. Field Names and Keyspaces Are Not Ordinary Data Parameters

Bind placeholders work for **values** such as email, status, point thresholds, or backend-validated limits. Never pass client-supplied field names, collection names, or `ASC/DESC` directions into SQL++ syntax as ordinary values.

For UI-selectable sorting, use a **whitelist** mapping to verified query/sort profiles:

| Client selection | Server-permitted sort profile |
| --- | --- |
| `code_asc` | `customer_code ASC` |
| `points_desc` | `loyalty_points DESC, customer_code ASC` |
| `name_asc` | `display_name ASC, customer_code ASC` |

When using a dynamic query builder, construct field names and directions only from a controlled list while still binding filter values.

### 7.2. Do Not Confuse Input `null` with JSON `NULL`

Suppose the UI omits a city filter by passing Java `null`. That **does not mean** a derived query `findByCity(null)` or `WHERE city = $city` automatically means "do not filter by city."

Design an explicit contract:

- If city is omitted → omit the predicate.
- If a valid city is provided → add `city = $city`.
- If the business rule searches for JSON null → use `IS NULL`.
- If the business rule searches for absent fields → use `IS MISSING`.
- If you want null **or** missing → use `IS NOT VALUED`.

This is often why teams switch to `ReactiveCouchbaseTemplate`/query builders instead of writing many `@Query` methods for every combination of optional filters.

## 8. SQL++ on JSON: `NULL`, `MISSING`, and Arrays

Couchbase distinguishes multiple JSON states:

```json
{"city": "HANOI"}
```

```json
{"city": null}
```

```json
{}
```

```json
{"city": 123}
```

These are not identical: string value, null, missing, and mismatched type. Whether reading generated or explicit queries, verify the expected document set.

### 8.1. `NULL` Fields Differ from `MISSING` Fields

```sql
-- Only fields with JSON null.
WHERE c.city IS NULL
```

```sql
-- Field does not exist.
WHERE c.city IS MISSING
```

```sql
-- Field has no value: either null or missing.
WHERE c.city IS NOT VALUED
```

A derived query candidate like `findByCityIsNull` should not be assumed by default to match both states. Inspect generated SQL++ and your exact version. For strict missing-field semantics, an explicit `@Query` is usually easier to review.

### 8.2. Object Arrays: One Element Must Satisfy Both Conditions Together

Suppose a document has:

```json
{
  "contacts": [
    {"type": "PHONE", "value": "0900000001"},
    {"type": "EMAIL", "value": "lan@example.test"}
  ]
}
```

The intent "a contact with type PHONE and value 0900000001" requires checking **the same array element**. SQL++ can express this:

```sql
WHERE ANY contact IN c.contacts
      SATISFIES contact.type = "PHONE"
            AND contact.value = $phone
      END
```

Do not assume a method name like `findByContacts_TypeAndContacts_Value` automatically generates the right `ANY` expression. For arrays, `@Query`/template with an array index is often the right approach; verify Couchbase Server version support and execution plans.

### 8.3. Nested Properties Use Java Names in Derived Queries, JSON Names in SQL++

A method `findByAddress_District` references Java property `address.district`. For the example entity, SQL++ must access `address_info.district_name`. Inside `@Query` you write raw SQL++, so field names in the statement must match **the actual JSON**, rather than assuming Java property names are rewritten automatically.

## 9. Entity Results, Projections, and Metadata

A SQL++ query returns JSON objects, and Spring Data must map them into Java entities. A `@Query` with an incomplete projection can return valid business fields while **losing document ID, CAS, or type metadata**, breaking subsequent `save` calls.

### 9.1. Full Entities

For `Flux<Customer>`, prefer a query shape compatible with Spring Data Couchbase's mapper. SpEL helpers like `#{#n1ql.selectEntity}` are used in supported releases to produce the appropriate entity projection and `FROM` clause.

```java
@Query("""
    #{#n1ql.selectEntity}
    WHERE #{#n1ql.filter}
      AND tenant_id = $1
    """)
Flux<Customer> allForTenant(String tenantId);
```

**Do not** replace `#{#n1ql.selectEntity}` with `SELECT c.*` and assume ID/CAS are still populated without testing. Especially when an entity has `@Version`, CAS metadata is vital for optimistic locking.

### 9.2. DTOs and Projections

A list UI may only need code, name, and city rather than every field in the document. Illustrative SQL++:

```sql
SELECT c.customer_code AS customerCode,
       c.display_name AS displayName,
       c.city AS city
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
ORDER BY c.customer_code ASC
LIMIT 20;
```

You can design a read DTO:

```java
public record CustomerSummary(
    String customerCode,
    String displayName,
    String city
) {
}
```

However, **never assume** a `@Query` returning `Flux<CustomerSummary>` automatically maps this record across every Spring Data Couchbase version. Verify projection/constructor mapping, aliases, nested fields, metadata, and DTO support in your library version. Some SDK APIs return raw JSON rows for explicit mapping rather than repository entity mapping.

### 9.3. Do Not Save a Projection as a Full Entity

If a projection omits fields or CAS, never take it and call `save` as though it represents the full latest state of the document. A narrow read model for UI display does not contain complete state for replace/upsert.

When updates are needed, prefer reading the full entity with version/CAS, performing conditional mutations, or using sub-document updates per supported APIs.

## 10. `Mono` for One Row, `Flux` for Many Rows

When writing `@Query` or derived queries, the publisher type should reflect expected cardinality.

### 10.1. Zero-or-One and Uniqueness

Example lookup by email:

```java
// Valid only if business rules guarantee unique emails within a tenant.
Mono<Customer> findByTenantIdAndEmail(
    String tenantId,
    String email
);
```

If emails can collide, the method above is not a uniqueness enforcement mechanism. You need insert-if-absent/deterministic key rules or a transaction on the write path, not just a `Mono` return signature.

### 10.2. "Fetch the Newest" Must Include Sort and Limit

An intent query:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.status = "ACTIVE"
ORDER BY c.customer_code DESC
LIMIT 1;
```

If "newest" means by time, you need a standardized timestamp field to sort by—not `customer_code`, unless codes encode chronological order by contract. When multiple documents share the same timestamp, add a unique tie-breaker.

Keywords like `First`/`Top` can express this intent in derived queries where supported. However, **a single-element return type** does not automatically inject `LIMIT 1` in all APIs; inspect the executed SQL++.

### 10.3. Do Not Treat `Flux.next()` as Proof of an Optimized Query

```java
Mono<Customer> firstSeen = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .next();
```

`next()` takes the first item emitted by `Flux` and may cancel the upstream subscription. It **does not prove** the backend applied `ORDER BY` or `LIMIT 1`. If business rules need a specific document by criteria, put sorting/limiting in the query and inspect the index.

## 11. Count, Exists, and Scalar Results

Derived queries can express:

```java
Mono<Long> countByTenantIdAndStatus(
    String tenantId,
    String status
);

Mono<Boolean> existsByTenantIdAndCustomerCode(
    String tenantId,
    String customerCode
);
```

These are **candidate signatures** to verify in your actual reactive Spring Data Couchbase version. The intent is querying counts or existence without loading full entities.

### 11.1. Conditional Count

Illustrative SQL++:

```sql
SELECT COUNT(1) AS total
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.status = $status;
```

`COUNT(1)` counts matching rows/documents; `COUNT(field)` can differ when fields are null/missing. Scalar queries require proper result and alias mapping; do not assume a `@Query` returning `Mono<Long>` reads `total` automatically from arbitrary SQL++ result shapes.

### 11.2. Exists Differs from Count and Uniqueness

SQL++ expressing existence might fetch at most one ID:

```sql
SELECT META(c).id
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.customer_code = $code
LIMIT 1;
```

However, Spring Data Couchbase's `existsBy...` may use a different mechanism depending on version. It returns `true` when **at least one** document matches, not guaranteeing **exactly one**. An `exists → save` sequence still has a race condition.

Never replace `countByStatus` with `findByStatus(...).collectList().map(List::size)` on large datasets: that loads every entity into Java just to count them.

## 12. Sorting and Limiting in Both Query Styles

### 12.1. Derived Queries and `Sort`

A simple method can accept `Sort` as a special parameter in supported versions:

```java
import org.springframework.data.domain.Sort;
import reactor.core.publisher.Flux;

Flux<Customer> findByTenantIdAndStatus(
    String tenantId,
    String status,
    Sort sort
);
```

Invocation:

```java
Sort sort = Sort.by(
    Sort.Order.desc("loyaltyPoints"),
    Sort.Order.asc("customerCode")
);

Flux<Customer> ranked =
    repository.findByTenantIdAndStatus(
        tenantId, "ACTIVE", sort
    );
```

`Sort` uses **Java properties** (`loyaltyPoints`), whereas SQL++/indexes use JSON fields (`loyalty_points`). Verify that the query creator translates names, directions, order, and null/missing handling properly.

### 12.2. Reactive `Pageable`

A reactive repository may support forms accepting `Pageable` depending on the release:

```java
// Candidate signature: verify support for your version.
Flux<Customer> findByTenantIdAndStatus(
    String tenantId,
    String status,
    org.springframework.data.domain.Pageable pageable
);
```

Do not assume returning `Mono<Page<Customer>>` works identically to imperative repositories across all Spring Data Couchbase releases. In reactive stacks, if the UI needs a total count, you may need to coordinate **a page query** and **a separate count query**.

```java
// Illustrates the shape of two publishers, with no shared snapshot.
Flux<Customer> pageRows = findPageForTenant(tenantId, pageable);
Mono<Long> totalCount = countActiveForTenant(tenantId);
```

`findPageForTenant` and `countActiveForTenant` are illustrative business helpers to implement using bounded queries and compatible APIs. Page results and counts may observe different states if writes, deletes, or TTL expirations occur between queries.

### 12.3. `@Query` with Explicit `ORDER BY` and `LIMIT`

Example pattern:

```java
@Query("""
    #{#n1ql.selectEntity}
    WHERE #{#n1ql.filter}
      AND tenant_id = $1
      AND status = $2
    ORDER BY loyalty_points DESC,
             customer_code ASC
    LIMIT $3
    """)
Flux<Customer> findTopRankedForTenant(
    String tenantId,
    String status,
    int maxResults
);
```

This pattern illustrates limit binding, but **verify the SQL++ and parameter binding in your version**; ensure `maxResults` is validated (for instance between 1 and 100) so clients cannot request millions of documents.

When dynamic sorting from the UI is needed, never inject a client-supplied `ORDER BY` string into the annotation. Choose from predefined query profiles or a whitelisted query builder/template.

### 12.4. Deterministic Ordering and Pagination

If two documents share the same `loyalty_points`, `ORDER BY loyalty_points DESC` does not establish deterministic ordering. Add `customer_code ASC`, assuming codes are unique within the queried set. When using `LIMIT`/`OFFSET`, always use deterministic ordering.

Even then, data can still be inserted, updated, or expired between pages. A tie-broken sort does not create a snapshot; for very deep offsets, consider keyset pagination over the sort keys with explicit continuation predicates in SQL++.

## 13. Reactive Pipelines Consuming Queries

A service can return the query publisher directly:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<Customer> eligibleForTenant(
        String authenticatedTenant,
        java.util.Collection<String> cities,
        int minPoints) {

    return repository.findEligibleForTenant(
        authenticatedTenant,
        "ACTIVE",
        cities,
        minPoints
    );
}
```

Here `repository` is the repository containing the `@Query` method from section 6.1. The caller (WebFlux or a job) subscribes; the service does not need `block()` or `subscribe()`.

### 13.1. Transforming Results

```java
Flux<String> customerCodes = repository
    .findEligibleForTenant(
        tenantId, "ACTIVE", cities, minPoints
    )
    .map(Customer::getCustomerCode);
```

`map` transforms each emitted entity; it does not cause SQL++ to SELECT only the `customer_code` field. To save bandwidth via server-side projection, design a query returning a DTO/projection and verify the mapper.

### 13.2. Collecting an Aggregated Value from a Publisher

```java
Mono<java.util.List<String>> allCodes = repository
    .findEligibleForTenant(
        tenantId, "ACTIVE", cities, minPoints
    )
    .map(Customer::getCustomerCode)
    .collectList();
```

`collectList` buffers all items in memory; use it only when results are clearly bounded/selective. `Flux` does not impose a safety limit automatically.

### 13.3. Do Not Turn a Query into a `Mono` by Blocking

```java
// Anti-pattern in WebFlux.
java.util.List<Customer> customers = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .collectList()
    .block();
```

`block()` blocks the calling thread, defeating non-blocking execution and potentially failing on event-loop threads. Return the publisher to the WebFlux controller, or manage subscriptions inside a job with a clear lifecycle.

### 13.4. Do Not Subscribe Twice Yourself

```java
// Anti-pattern: two subscriptions can trigger the query twice.
Flux<Customer> query = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE");

query.subscribe(c -> logCustomer(c));
return query;
```

Besides duplicate execution, ad-hoc `subscribe` calls make error tracking, cancellation, and tracing hard to control. `logCustomer` is an illustrative helper; when logging is needed, use `doOnNext` with redaction inside the same pipeline instead of creating a second subscriber.

## 14. Backpressure and Its Relationship to the SQL++ Query Service

Reactor lets downstream regulate demand, yet the Couchbase Query Service and SDK have their own buffering, network, and scan execution. Therefore:

```java
Flux<Customer> preview = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .take(10);
```

`take(10)` only guarantees downstream receives at most 10 items per operator semantics. It **does not prove SQL++ has `LIMIT 10`**, nor that the index scanned only 10 documents.

To reduce server-side load:

1. Filter strictly by tenant and business criteria.
2. Place `ORDER BY`/`LIMIT` inside the query or a supported API.
3. Define indexes supporting `WHERE` and sort order.
4. Run `EXPLAIN` and measure scan/fetch counts on representative data.
5. Only then choose a `Flux` pipeline to consume with sensible concurrency and buffering.

### 14.1. `flatMap` Can Scramble Order

If a list of IDs is queried concurrently:

```java
Flux<Customer> customers = Flux.fromIterable(ids)
    .flatMap(repository::findById, 8);
```

results can emit in I/O completion order, **not** input ID order. If ordering must be preserved, consider `concatMap` or `flatMapSequential`, weighing latency/buffering trade-offs. Never use Reactor to "patch over" a SQL++ query missing `ORDER BY` when the API requires stable server-side ordering and pagination.

## 15. Indexes and `EXPLAIN` for Derived Queries and `@Query`

A query that returns accurate results on 10 fixtures can be terribly slow across millions of documents. In Couchbase, secondary indexes determine field-query efficiency.

### 15.1. Composite Index for Tenant, Status, and Sort

Illustrative index example:

```sql
CREATE INDEX ix_customer_tenant_status_points_code
ON `app`.`crm`.`customers` (
    `tenant_id`,
    `status`,
    `loyalty_points` DESC,
    `customer_code` ASC
);
```

It can accelerate some queries filtering by tenant/status and sorting by points/code. However, there is **no guarantee** every `@Query`/derived query picks this index: type discriminators, statistics, `OR` expressions, projections, and planner key usage can alter selection.

If the repository adds a `_class` condition, include the actual discriminator in your evaluation. If a query has an `OR` branch between `city IN ...` and `loyalty_points >= ...`, you may need a different indexing strategy; a single index may not be optimal for every branch.

### 15.2. Running `EXPLAIN` on the Actual Query

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`tenant_id` = "tenant-a"
  AND c.`status` = "ACTIVE"
  AND (
       c.`city` IN ["HANOI", "HCM"]
       OR c.`loyalty_points` >= 100
  )
ORDER BY c.`customer_code` ASC
LIMIT 20;
```

For a real evaluation, capture the statement **actually executed** by `@Query`/repository (including type filters, projections, aliases, and bound parameters). Inspect the chosen index, scans, fetches, sorts, `LIMIT`, and latency on representative data.

Never claim a query is optimal just because it returns a `Flux`. Asynchrony in Java does not eliminate CPU, memory, or index cost on Couchbase Server.

### 15.3. Indexes and `MISSING`

Verify how secondary indexes cover documents lacking a key field under your configuration/version. If business logic uses `IS MISSING`, an index that only includes documents where the field is present can alter the plan or result set unexpectedly. Combine edge-case tests with `EXPLAIN`, rather than benchmarking solely on complete documents.

## 16. Query Consistency and Read-After-Write

A pipeline:

```java
Mono<Customer> roundTrip = repository.save(customer)
    .flatMap(saved -> repository.findById(saved.getId()));
```

enforces pipeline ordering: if save emits success, the read by ID executes next. `findById` typically uses key-value, whereas status/tenant queries typically use SQL++ via indexes.

```java
Flux<Customer> visibleByQuery = repository.save(customer)
    .flatMapMany(saved ->
        repository.findByTenantIdAndStatus(
            saved.getTenantId(),
            saved.getStatus()
        )
    );
```

`flatMapMany` chains `Mono` into `Flux` yet **does not** force secondary indexes to update instantaneously. Field queries may not yet see fresh mutations at default scan consistency. When read-your-own-write via SQL++ is required, evaluate an appropriate scan consistency (such as the equivalent of `REQUEST_PLUS` where supported by your Spring Data/SDK release) or mutation-state query options, weighing latency impact.

A `@Query` method does not gain different consistency than a derived query simply because SQL++ was handwritten. Check query options and freshly written data with integration tests.

### 16.1. TTL and Mutating Data

Documents with TTL can expire between two subscriptions. `Flux` may emit fewer items even with the exact same query text. Similarly, counts and pages can diverge as documents are added, updated, deleted, or expired.

`Sort`, `@Query`, and `Pageable` do not provide an immutable snapshot across multiple HTTP requests; historical reporting requires an appropriate data and transaction/snapshot strategy.

## 17. CAS, Mutations, and Why Read Queries Are Not Transactions

A `@Query` returning entities can feed into an update flow:

```java
Mono<Customer> updated = repository.findById(id)
    .flatMap(customer -> {
        // Modify business fields here.
        return repository.save(customer);
    });
```

However, **read → modify → save** does not lock the document across requests. With `@Version`/CAS properly configured, Spring Data Couchbase can detect lost updates; verify the exact exception type and retry approach on your version.

**Warning:** If `@Query` returns an entity while its projection omits CAS metadata, reading the entity and calling `save` can silently break intended optimistic locking. That is a major reason to use proper query shapes/macros and verify end to end.

### 17.1. Limitations of Reactive Operators

`Mono.when(saveA, saveB)`, `then`, `zip`, or `flatMap` coordinate publishers and signal ordering; **they do not create multi-document atomicity**.

If you need Couchbase transactions, use the transaction API compatible with your Spring Data/Couchbase SDK versions and reactive path; check transaction context, retries, limits, and mutation outcomes. Do not assume any `@Transactional` annotation or `flatMap` chain ensures all-or-nothing execution.

### 17.2. `@Query` for Delete/Update Is Not Equivalent to Repository CRUD

A `@Query` containing SQL++ DML behaves differently from `repository.delete(entity)`: metadata, CAS, callbacks, mutation metrics, and transaction participation can differ. If predicate-based writes are needed, explicitly verify whether your Spring Data Couchbase release supports `@Query` DML; never put DML inside `@Query` solely because the SQL++ syntax works in Query Workbench.

## 18. Error Handling and Cancellation in Reactive Queries

### 18.1. Query Failures Emit `onError`

A `@Query` method can fail due to:

- Invalid SQL++ syntax or macros unsupported by the release.
- Positional binding type or index mismatches.
- Missing indexes or collection permissions.
- Timeouts, connection drops, or Query Service overload.
- Incompatible entity/DTO mapping for the returned projection.

Do not turn all errors into `Flux.empty()`:

```java
// Anti-pattern: masks system failures as "no customers".
Flux<Customer> result = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .onErrorResume(error -> Flux.empty());
```

Instead, let errors propagate to a layer capable of classifying them, recording redacted metrics/traces, and retrying **only** when errors are transient and the operation is idempotent.

### 18.2. Timeout and Cancel

```java
import java.time.Duration;

Flux<Customer> bounded = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .timeout(Duration.ofSeconds(5));
```

`timeout` stops the subscriber from waiting indefinitely, but it does not guarantee the server stopped running the query or freed resources immediately. For read-only queries, bounded retries with error classification can be appropriate. For mutations, a timeout does not prove the operation failed to commit.

### 18.3. Do Not Subscribe Yourself Inside Services

```java
// Anti-pattern: subscription not managed by the HTTP owner.
public Flux<Customer> search(String tenantId) {
    Flux<Customer> query = repository.findByTenantIdAndStatus(
        tenantId, "ACTIVE"
    );

    query.subscribe();
    return query;
}
```

This can trigger the query twice and makes errors and load hard to track. Services should return publishers; WebFlux or lifecycle-managed jobs handle subscriptions.

## 19. Integration Testing with `StepVerifier`

A solid test verifies **that the query method actually runs on Couchbase**, not just that Java parses the method name. You need a dedicated test cluster/collection, indexes, proper mapping/discriminators, and controlled ID fixtures.

### 19.1. Testing Queries by Tenant and Status

Assuming the fixtures from section 6.2 are seeded into the test collection with all metadata Spring Data needs:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveCustomerQueryIT {

    @Autowired
    CustomerQueryRepository repository;

    @Test
    void eligibleQueryNeverLeaksOtherTenant() {
        StepVerifier.create(
                repository.findEligibleForTenant(
                    "tenant-a",
                    "ACTIVE",
                    Set.of("HANOI", "HCM"),
                    100
                )
                .map(Customer::getId)
                .collectList()
            )
            .assertNext(ids -> assertThat(ids)
                .containsExactlyInAnyOrder("c01", "c02", "c06"))
            .verifyComplete();
    }
}
```

This test is an **illustrative integration skeleton** requiring repository beans, dependencies, a test cluster, indexes, and real fixtures. In the example, table IDs `c01`–`c07` are used as document IDs; if your app uses prefixed IDs, adjust expectations accordingly.

Do not merely assert that `Flux` emits three items: checking the exact ID set proves tenant/status filtering and `OR` grouping work as intended.

### 19.2. Testing Boundary Values in Derived Queries

Using points from the fixtures:

| ID | Tenant | Status | Points |
| --- | --- | --- | ---: |
| `c01` | tenant-a | ACTIVE | 20 |
| `c02` | tenant-a | ACTIVE | 130 |
| `c03` | tenant-a | SUSPENDED | 200 |
| `c04` | tenant-b | ACTIVE | 170 |
| `c05` | tenant-b | SUSPENDED | 0 |
| `c06` | tenant-a | ACTIVE | 10 |
| `c07` | tenant-a | ACTIVE | 90 |

For `findByTenantIdAndLoyaltyPointsGreaterThanEqual("tenant-a", 100)`, the query **does not filter by status**, so the result is `{c02, c03}`, not only `c02`. This shows why authors must read method conditions literally rather than mentally assuming extra status filters.

To test boundary values, add a fixture with exactly 100 points and verify `GreaterThanEqual` includes it while `GreaterThan` excludes it.

### 19.3. Testing Empty and Error Publisher Signals

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.<Customer>empty())
    .verifyComplete();

StepVerifier.create(
        Flux.<Customer>error(
            new IllegalStateException("simulated failure")
        )
    )
    .expectError(IllegalStateException.class)
    .verify();
```

This only unit-tests **Reactor signals**; it does not confirm Spring Data Couchbase emits `IllegalStateException` on timeouts or missing indexes. Write separate integration tests for real Couchbase errors and exception mapping in your running release.

### 19.4. Testing Subscriptions and Consistency

If tests seed via KV and immediately invoke `@Query`, results may be absent due to index lag. Configure query scan consistency or conditional waiting with an appropriate timeout; do not add `Thread.sleep(1000)` and assume the test is reliable.

With reactive repositories, tests must **subscribe and wait for completion** via `StepVerifier`. Constructing a `Flux` variable and asserting it is non-null does not prove the query ever executed.

### 19.5. Testing SQL++ and Execution Plans

Alongside `StepVerifier`, capture evidence of:

- Actual SQL++ sent (with sensitive values redacted).
- Parameter types and query options.
- Index names and `EXPLAIN` output.
- Returned ID counts and order when `ORDER BY` is present.
- Versions of Spring Data Couchbase/Commons, SDK, and Couchbase Server.

Passing tests on one version does not guarantee identical behavior after upgrading dependencies.

## 20. When to Keep Derived Queries, Choose `@Query`, or Use Template?

| Scenario | Prefer considering | Explanation |
| --- | --- | --- |
| Fixed tenant + status lookup | Derived query | Short name, clear predicates. |
| Simple point comparisons or ranges | Derived query if keywords supported | Less boilerplate; test boundary values. |
| Complex `AND`/`OR` parentheses | `@Query` | Tenant rules and grouping are directly visible. |
| Specific JSON `NULL`/`MISSING` checks | `@Query` | Uses unambiguous SQL++ operators. |
| Object arrays needing `ANY` | `@Query`/template | Ensures predicates apply to the same array element. |
| Dynamic optional request filters | `ReactiveCouchbaseTemplate`/query builder | Avoids multiplying near-duplicate annotations. |
| Simple counts or existence checks | Derived `countBy`/`existsBy` if supported | Avoids fetching full entities just to count. |
| Specialized projections | `@Query` or template | Controls select/aliases; verify DTO mapping. |
| Full-text search and text ranking | FTS/appropriate API | Do not abuse `Containing` substring scans. |
| By-ID mutations with CAS | Repository/template/KV API | Read `@Query` does not replace conditional mutations. |
| Custom query options and diagnostics | Template/SDK API | Controls operation execution and options. |

**Neither option is inherently "more reactive" than the other.** Both derived repository methods and `@Query` can return `Flux`/`Mono`; pipeline non-blocking behavior must still pair with accurate query logic, good indexes, result limits, and error handling.

## 21. Common Mistakes

| Mistake | Why it is wrong | How to improve |
| --- | --- | --- |
| "`Mono` = exactly one document." | `Mono` emits **at most** one item; queries can be empty or match duplicates. | Define cardinality and enforce uniqueness. |
| "`Flux` optimizes queries automatically." | Query Service still scans indexes, fetches, and sorts. | Use `WHERE`, `LIMIT`, `ORDER BY`, `EXPLAIN`. |
| "If the parser understands a keyword, Couchbase supports it." | Generic parser differs from backend query creator. | Test on your exact release. |
| "`And`/`Or` in method names infer parentheses." | Logical grouping can be wrong and leak tenants. | Use `@Query` with explicit parentheses. |
| "`@Query SELECT c.*` always maps full entities." | ID/CAS/type metadata may require specific projections. | Use release-supported entity select macros and test. |
| "Fields in `@Query` use Java names." | SQL++ reads physical JSON fields. | Cross-check `@Field` and actual documents. |
| "Using `@Query` removes the need for indexes." | SQL++ still requires appropriate indexes. | Design indexes and run `EXPLAIN`. |
| "`Flux.take(10)` = `LIMIT 10`." | Downstream cap does not guarantee a server-side limit. | Apply limits in the query. |
| "`Mono<Page<T>>` is always supported." | Reactive paging differs by module/release. | Use proven APIs and separate counts if needed. |
| "`save` then query always sees the document." | SQL++ secondary indexes can lag behind writes. | Use scan consistency or KV lookups. |
| "`@Query` checks tenant automatically." | SQL++ only runs configured predicates. | Supply tenant from security context and test cross-tenant cases. |
| "Cancel/timeout rolls back queries or mutations." | Commands may already have executed on the server. | Verify outcomes, use idempotency and appropriate APIs. |

## 22. Practice Exercises

**Exercise A — Choosing Query Style.** You need all ACTIVE customers belonging to the authorized tenant, with no special predicates. Choose `findByTenantIdAndStatus` or handwritten SQL++?

**Hint:** Start with a simple derived query if supported by your version, backed by an index and tenant tests. No need for `@Query` just to repeat basic equality checks.

**Exercise B — Precedence Bug.** Given `findByTenantIdAndStatusAndCityInOrLoyaltyPointsGreaterThanEqual`, analyze why a high-point `tenant-b` document could slip into results.

**Answer:** The `OR loyaltyPoints >= ...` branch can fall outside the tenant/status conditions due to predicate grouping; switch to SQL++ with parentheses wrapping the entire `OR` branch beneath the tenant filter.

**Exercise C — Return Type.** Why does `Mono<Customer> findByTenantIdAndEmail(...)` not guarantee unique emails?

**Answer:** `Mono` is only a publisher contract of at most one item; uniqueness is a data rule enforced on the write path via keys/locks/transactions, not via return types.

**Exercise D — Mapping.** The entity uses `@Field("loyalty_points") private Integer loyaltyPoints;`. In `@Query` SQL++, should you reference `loyaltyPoints` or `loyalty_points`?

**Answer:** SQL++ accesses the physical JSON field `loyalty_points` per the mapping; Java name `loyaltyPoints` is used in derived query names or `Sort`.

**Exercise E — Projection.** Why should you avoid returning `Flux<Customer>` from a `@Query` that selects only name and city and then passing that entity straight to `save`?

**Answer:** Many fields and ID/CAS metadata may be missing, leading to data-wiping overwrites or broken optimistic locking. Use a read-only DTO/projection or query the full entity.

**Exercise F — `take`.** A `Flux` from a 50,000-document query has `.take(5)` chained onto it. Is Couchbase guaranteed to scan only five documents?

**Answer:** No. Reactor caps items emitted downstream; to optimize server work, put limit/order/filters/indexes in the executed query.

**Exercise G — Read-After-Write.** After `save` completes, `findById` sees the document while a status `@Query` does not. Can you conclude the `@Query` is wrong?

**Answer:** Not yet. Check type discriminators, mapping, namespaces, and secondary-index scan consistency first. `flatMap` does not force index updates.

**Exercise H — Tenant Test.** Using fixtures `c01`–`c07` from section 6, what are the expected IDs for ACTIVE customers in `tenant-a` where `(city in [HANOI, HCM] or points >= 100)`?

**Answer:** `{c01, c02, c06}`. Neither `c03` (SUSPENDED) nor `c04` (`tenant-b`) may appear despite high points.

### Checklist Before Using Reactive `@Query`

| Question | Required evidence |
| --- | --- |
| Are library and Server versions pinned? | Dependency tree and relevant release docs. |
| Are derived query keywords supported? | Repository startup and passing integration tests. |
| Does the query target the right bucket/scope/collection? | Actual SQL++/query context. |
| Do `@Field` annotations map the right JSON paths? | JSON documents and executed statements. |
| Are `selectEntity`/`filter` macros compatible with your release? | Actual query and entity ID/CAS mapping. |
| Are all `OR` branches wrapped by tenant/status predicates? | Parenthesized predicates and cross-tenant tests. |
| Are bindings typed and ordered properly? | Statements/options and boundary-value tests. |
| Are `NULL`/`MISSING` handled properly? | Fixtures distinguishing both states. |
| Do `Mono`/`Flux` match cardinality? | Tests for 0/1/many results and errors. |
| Are `Top`/`Pageable`/`LIMIT` pushed to the server? | SQL++ and `EXPLAIN`, not just `take`. |
| Does sorting have a deterministic tie-breaker? | Ordering tests and tied-key fixtures. |
| Are indexes and query plans sound? | `EXPLAIN` and real-world latency. |
| Does scan consistency meet read-after-write needs? | Read-after-write integration tests. |
| Are `block()` and ad-hoc `subscribe()` absent from services? | Pipeline and WebFlux lifecycle review. |
| Are CAS/TTL/transactions accounted for? | Mutation, expiration, and consistency checks. |
| Are errors/cancellations/timeouts preserved? | Publisher assertions, tracing, and metrics. |

## 23. Summary

**Derived queries** suit simple, stable filtering with keywords verified on your Spring Data Couchbase version. **`@Query`** suits SQL++ needing exact parentheses, `NULL`/`MISSING` handling, arrays, projections, or expressions that method names cannot express safely. Both can return `Mono`/`Flux`, yet neither replaces choosing proper cardinality, limits, sorting, and indexes.

For reliable reactive queries, verify: **Java properties vs. JSON fields**, **entity ID/CAS metadata**, **release-accurate SpEL/binding syntax**, **tenant constraints across every branch**, **Query Service `ORDER BY`/`LIMIT`**, **`EXPLAIN`**, **scan consistency**, and **`StepVerifier` results over representative fixtures**. Reactive provides non-blocking I/O coordination; business correctness, data security, and cross-operation consistency remain governed by your Couchbase and application design.
