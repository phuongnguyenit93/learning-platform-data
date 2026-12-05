# Null Conditions, Missing Fields, and Limits of Method-Name Inference

In **SPRING_DATA_COUCHBASE**, derived queries allow expressing document lookup conditions directly in repository method names. However, when data is stored as JSON, there is a decisive distinction: **a field that exists with value `null`** and **a field that does not exist at all** are two different states. Couchbase SQL++ distinguishes **`NULL`** from **`MISSING`**, whereas Java method names cannot always express every rule for handling both states.

This lesson belongs to the **Derived Queries** chapter and focuses on **null conditions, missing fields, and limits of method-name inference**. The examples combine document mapping, repositories, and SQL++ within the Couchbase data access layer, while highlighting the impact of bucket/scope/collection, indexes, TTL, CAS, transactions, and reactive API choices on both correctness and performance. When conditions exceed what derived queries can express clearly, the lesson guides you toward `@Query` or `CouchbaseTemplate`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `NULL`, `MISSING`, and present values such as empty strings, `false`, `0`, or empty arrays in JSON.
2. Understand the role of the SQL++ expressions `IS NULL`, `IS MISSING`, `IS NOT MISSING`, `IS VALUED`, and `IS NOT VALUED`.
3. Recognize the intent of `IsNull` and `IsNotNull` in repository method names, while verifying actual support and semantics in Spring Data Couchbase.
4. Explain why passing a Java `null` argument to an equality condition is insufficient to define a policy for absent fields.
5. Write accurate filters for nested objects, arrays, heterogeneous data, and optional filters.
6. Recognize the limits of the derived query parser when parentheses, `MISSING`, dynamic conditions, or specialized SQL++ functions are needed.
7. Evaluate indexes, return types, pagination, and consistency for queries involving missing fields.
8. Build a test suite covering JSON states that commonly cause wrong results.

## 2. Data Context: A Collection with Heterogeneous Documents

Suppose a customer management system stores documents in bucket `app`, scope `crm`, collection `customers`. First sample document:

```json
{
  "status": "ACTIVE",
  "email": "lan@example.test",
  "primary_phone": null,
  "profile": {
    "city": "HANOI"
  },
  "tags": []
}
```

Other documents may omit `primary_phone`, omit the entire `profile`, or have no `tags`. This happens in NoSQL systems when data is written across different application versions, fields are added over time, or update rules touch only part of the payload.

Reference entity declaration:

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

    @Field("primary_phone")
    private String primaryPhone;

    @Field
    private Profile profile;

    @Field
    private List<String> tags;

    protected Customer() {
        // For the document mapper.
    }

    // Business constructors and getters/setters omitted.
}

class Profile {

    @Field
    private String city;

    protected Profile() {}

    // Getters/setters omitted.
}
```

Here:

- Java property `primaryPhone` maps to JSON field `primary_phone`.
- Java property `profile.city` maps to JSON `profile.city`.
- `@Id` maps the Couchbase document ID; it does not mean an `id` field always exists inside JSON.
- How Spring Data persists a Java `null` property (keeping the field as JSON `null` or omitting the field) also depends on mapping, converters, and how the application writes documents. Always **inspect real JSON documents** before drawing conclusions.

## 3. Five JSON Cases That Must Be Separated

Consider five documents in the same collection:

```json
// c01: field exists with a string value
{"status": "ACTIVE", "primary_phone": "0900000001"}
```

```json
// c02: field exists with JSON null
{"status": "ACTIVE", "primary_phone": null}
```

```json
// c03: field does not exist
{"status": "ACTIVE"}
```

```json
// c04: field exists but is an empty string
{"status": "ACTIVE", "primary_phone": ""}
```

```json
// c05: field exists but has the wrong type compared to the entity
{"status": "ACTIVE", "primary_phone": 12345}
```

The `// c01`–`// c05` lines are presentation comments for the examples, not valid JSON if pasted verbatim into Couchbase; document IDs can be `c01` through `c05` respectively.

| Document | JSON inspection | State |
| --- | --- | --- |
| `c01` | Field exists, string type, has content | Present value |
| `c02` | Field exists, JSON null value | `NULL` |
| `c03` | No `primary_phone` key | `MISSING` |
| `c04` | Field exists, value `""` | Empty string value, **not null** |
| `c05` | Field exists, numeric value | Present value, **different from expected type** |

Key point: `NULL` is not synonymous with `MISSING`; and neither is synonymous with an empty string, `false`, `0`, or `[]`. In Java, a `String` property can receive `null` after mapping from several different JSON situations, so looking only at the mapped Java object may no longer provide enough information to distinguish the underlying data.

## 4. SQL++ Operators for `NULL` and `MISSING`

SQL++ has explicit checks for null values and missing fields. Below are illustrative queries directly against the collection:

```sql
-- Only fields with a JSON null value.
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`primary_phone` IS NULL;

-- Field does not exist at all.
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`primary_phone` IS MISSING;

-- Field exists, even when its value is null.
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`primary_phone` IS NOT MISSING;

-- Field has a value, neither null nor missing.
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`primary_phone` IS VALUED;

-- Field has no usable value across the null/missing pair.
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`primary_phone` IS NOT VALUED;
```

### 4.1. Result Table to Remember

Based on the five documents in Section 3:

| Condition | `c01` string | `c02` NULL | `c03` MISSING | `c04` `""` | `c05` number |
| --- | :---: | :---: | :---: | :---: | :---: |
| `IS NULL` | ✗ | ✓ | ✗ | ✗ | ✗ |
| `IS MISSING` | ✗ | ✗ | ✓ | ✗ | ✗ |
| `IS NOT MISSING` | ✓ | ✓ | ✗ | ✓ | ✓ |
| `IS VALUED` | ✓ | ✗ | ✗ | ✓ | ✓ |
| `IS NOT VALUED` | ✗ | ✓ | ✓ | ✗ | ✗ |

**`IS VALUED` does not mean a non-empty string or the right data type.** It only excludes the two states `NULL` and `MISSING`. Therefore `c04` with `""` and `c05` with `12345` are still considered valued by this check.

When business rules define "phone number provided" as a **valid, non-empty string**, you must also check type and format. A standalone `IS VALUED` expression does not satisfy that requirement.

### 4.2. Why Not Write `= NULL`?

In SQL++, comparing with `NULL` is not equivalent to checking `IS NULL`. SQL++ evaluates `NULL`/`MISSING` using special multi-valued logic; comparison expressions can propagate unknown/null/missing into the result and are not treated as `true` in `WHERE`.

**Prefer writing:**

```sql
WHERE c.`primary_phone` IS NULL
```

**Avoid treating the following as a proper null check:**

```sql
WHERE c.`primary_phone` = NULL
```

Likewise, `c.primary_phone != "0900000001"` is not a reliable way to cover both null and missing fields. If you need "different from this number **or** no phone yet," express both branches explicitly.

### 4.3. Do Not Equate `IS NOT NULL` with `IS VALUED`

To find **neither null nor missing**, use an operator that explicitly checks both states such as `IS VALUED`, or check both null and missing states with equivalent logic. Do not infer solely from the word `NotNull` in a Java method name that it is guaranteed to equate to `IS VALUED` in Couchbase.

This is why you should inspect the actual SQL++ generated by the framework; naming a method around "not null" may not capture the full business intent of "the field exists and holds data."

## 5. Derived Queries with `IsNull` and `IsNotNull`

In the Spring Data ecosystem, common method names for expressing null checks are:

```java
package example.crm;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    // Verify keyword support on your actual Spring Data Couchbase version.
    List<Customer> findByPrimaryPhoneIsNull();

    List<Customer> findByPrimaryPhoneIsNotNull();

    List<Customer> findByStatusAndPrimaryPhoneIsNull(String status);

    List<Customer> findByStatusAndPrimaryPhoneIsNotNull(String status);
}
```

Analyzing the naming:

| Signature | Expressed intent |
| --- | --- |
| `findByPrimaryPhoneIsNull()` | Finds entities with null `primaryPhone` as supported by the backend. |
| `findByPrimaryPhoneIsNotNull()` | Finds entities with non-null `primaryPhone` as supported by the backend. |
| `findByStatusAndPrimaryPhoneIsNull(status)` | Combines status equality with a null condition. |
| `findByStatusAndPrimaryPhoneIsNotNull(status)` | Combines status equality with a non-null condition. |

`IsNull` and `IsNotNull` are keywords in the general derived-query grammar. **You must verify support, SQL++ translation, and `MISSING` handling in your actual Spring Data Couchbase version.** Do not assume every JPA keyword carries identical semantics in Couchbase.

The requirement "find customers who have not provided a phone number, including legacy documents that never had the field" specifically requires **`NULL OR MISSING`**. Looking at the name `findByPrimaryPhoneIsNull()` alone is not enough to prove the method returns both cases.

A SQL++ query expressing that exact intent:

```sql
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`primary_phone` IS NOT VALUED;
```

If the requirement is "only fields explicitly stored as null, excluding documents missing the field," use `IS NULL`. If the requirement is "only documents lacking the key," use `IS MISSING`. Do not substitute a single method name for all three business rules.

## 6. Passing `null` as a Method Argument Is a Different Matter

Consider a value-lookup method:

```java
List<Customer> findByPrimaryPhone(String phone);
```

The call:

```java
repository.findByPrimaryPhone(null);
```

does not carry as clear a contract as `findByPrimaryPhoneIsNull()`. How a `null` argument is handled can depend on the Spring Data module, version, parameter binding, and how the query creator builds predicates.

Do not assume `findByPrimaryPhone(null)` is guaranteed to translate into `IS NULL`, nor rely on it to match both `NULL` and `MISSING`.

If user-supplied input can be null, the service layer must distinguish:

- **No filter entered:** omit the `primaryPhone` filter from the query.
- **Request to find null values:** use the appropriate `IS NULL` condition.
- **Request to find absent fields:** use `IS MISSING`.
- **Request to find unset values:** use `IS NOT VALUED` if business rules combine null and missing.
- **Request to find a specific number:** use equality with a validated string value.

These states represent **five distinct requirements**. They need APIs or parameters that express intent explicitly, rather than passing the same `null` and leaving the repository to guess.

## 7. Distinguishing Java `null` from JSON Storage

With the entity from Section 2, an application might write:

```java
customer.setPrimaryPhone(null);
repository.save(customer);
```

However, the resulting JSON document must be **verified in practice**. Converters, null-field persistence policies, full-document updates, or single-field mutations can all affect the stored state in Couchbase:

```json
{
  "primary_phone": null
}
```

and:

```json
{}
```

can both cause the Java property to read back as `null`, yet SQL++ `IS NULL` and `IS MISSING` tell them apart.

Therefore, a system that needs to distinguish "user intentionally removed phone number" from "legacy data never had a phone field" should store an intentional status convention, inspect persisted JSON, and use compatible update APIs. You can also introduce a dedicated status field if business rules need clearer history and semantics than inferring from null.

Do not rely on `Optional<String>` inside an entity as a guaranteed way to preserve the `NULL`/`MISSING` distinction unless mapping explicitly supports it. `Optional` as a **repository return type** describes whether a result entity exists, which is completely different from the state of a field inside an entity.

## 8. Null Conditions Combined with `And` and `Or`

Example requirement: "ACTIVE customers whose `primary_phone` field stores null":

```sql
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`primary_phone` IS NULL;
```

If the keyword is supported and generates the intended query, a corresponding derived query signature might be:

```java
List<Customer> findByStatusAndPrimaryPhoneIsNull(String status);
```

However, "ACTIVE customers **and** (phone is null **or** missing)" requires different grouping:

```sql
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND (
      c.`primary_phone` IS NULL
      OR c.`primary_phone` IS MISSING
  );
```

This can be written more concisely with `IS NOT VALUED`:

```sql
WHERE c.`status` = "ACTIVE"
  AND c.`primary_phone` IS NOT VALUED
```

### 8.1. Be Careful with `Or` Grouping

A long method name such as:

```java
findByStatusAndPrimaryPhoneIsNullOrEmail(...)
```

can easily be misread as `status = ? AND (phone IS NULL OR email = ?)`, whereas Spring Data's general `And`/`Or` branch parsing corresponds to `(status = ? AND phone IS NULL) OR email = ?`. These two expressions differ substantially: the latter can match non-ACTIVE documents if `email` matches.

When complex parentheses, `MISSING` logic, or multiple optional branches are needed, writing explicit SQL++ via `@Query` is usually much easier to verify than a long method name.

## 9. Nested Objects: Missing Parent Differs from Missing Child

Suppose you need to search customers by `profile.city`. Consider these documents:

```json
{"profile": {"city": "HANOI"}}
```

```json
{"profile": {"city": null}}
```

```json
{"profile": {}}
```

```json
{"profile": null}
```

```json
{}
```

The states:

1. `profile` and `city` exist with value `HANOI`.
2. `profile` exists and `city` is explicitly null.
3. `profile` exists, but key `city` is absent.
4. `profile` exists but is null.
5. No `profile` field at all.

Derived queries for Java paths can use `_` to explicitly mark the property path:

```java
// Use only if Couchbase's query creator supports
// the exact nested property and keyword combination needed.
List<Customer> findByProfile_CityIsNull();
List<Customer> findByProfile_City(String city);
```

However, `findByProfile_CityIsNull()` does not by itself clarify how to treat cases where **the parent `profile` is null or missing**. SQL++ evaluates the path expression `c.profile.city`, and missing parent/child situations can behave differently from an existing child field set to null.

If the business rule is "never set up a profile," check **the root `profile` field**; whereas "has a profile object but has not filled in city" requires constraining both parent and child states:

```sql
-- Illustrates intent: profile exists as an object,
-- but city has no value.
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`profile` IS OBJECT
  AND c.`profile`.`city` IS NOT VALUED;
```

Before relying on type/path checks, test the SQL++ against real data. With heterogeneous data or custom converters, stricter expressions may be required to identify each state accurately.

## 10. Empty Arrays, Missing Fields, and Conditions on Array Elements

Suppose the `tags` field can be:

```json
{"tags": ["VIP", "ACTIVE"]}
```

```json
{"tags": []}
```

```json
{"tags": null}
```

```json
{}
```

These are four distinct states:

- `["VIP", "ACTIVE"]`: non-empty array.
- `[]`: array exists but is **empty**, not null/missing.
- `null`: field exists without a value.
- No `tags`: `MISSING`.

The question "customers with no tags" can mean several things: only an empty array; null or missing; or all states with zero tags combined. Do not assume an `IsEmpty` or `IsNull` derived query keyword covers every case on the Couchbase backend.

SQL++ can express each condition explicitly. For example:

```sql
-- Field tags exists and is an empty array.
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`tags` = [];

-- Field tags is null or missing.
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`tags` IS NOT VALUED;
```

If you need to find an array element with a specific value, use SQL++ operators/expressions designed for **array elements**, rather than confusing them with `IN` for checking a scalar field against an input set.

Example intent: "the `tags` array contains an element equal to VIP":

```sql
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE ANY tag IN c.`tags`
      SATISFIES tag = "VIP"
      END;
```

For arrays of objects, predicates must be scoped to **the same element**. This is a scenario where `@Query`/`CouchbaseTemplate` expresses intent far more clearly than chaining keywords in a method name.

## 11. Why Method Names Cannot Replace Full SQL++

The Spring Data parser can infer **common condition structures** from method names, but not every SQL++ expression can be represented. Practical limitations include:

| Requirement | Issue with using derived queries alone |
| --- | --- |
| Separating `NULL` and `MISSING` | The `IsNull` keyword does not inherently cover or separate both states. |
| Checking field presence and exact type | Requires `IS NOT MISSING`, `IS VALUED`, and/or type checks. |
| Grouping multiple `And`/`Or` branches with parentheses | Easy to misinterpret condition grouping order. |
| Optional filters driven by runtime inputs | Fixed method names lead to combinatorial overloads. |
| Arrays of objects with multiple predicates on one element | Usually requires `ANY ... SATISFIES` or specialized array queries. |
| Normalization or type casting before comparison | Requires SQL++ functions and matching indexes. |
| `JOIN`, `UNNEST`, `GROUP BY`, aggregations | Beyond simple derived query semantics. |
| Custom projections, query options, and consistency | May require a more explicit query API. |

For example: a search screen offers "All", "Has phone", and "No phone". Instead of passing `null` into the same `findByPrimaryPhone(...)` method, model the three filter states explicitly in the service layer and select the corresponding query.

## 12. When to Use `@Query` vs. `CouchbaseTemplate`?

### 12.1. `@Query` for Fixed-Structure Queries

If business rules always need "ACTIVE customers whose phone is null or missing," the SQL++ query can be written transparently:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = $status
  AND c.`primary_phone` IS NOT VALUED;
```

When integrating into **Spring Data Couchbase** `@Query`, use the exact binding, projection, and metadata/discriminator syntax required by your library version. Do not copy the illustrative SQL++ above verbatim into the annotation and assume entities will map properly across all versions.

The advantage of an explicit query is that readers immediately see `IS NOT VALUED` instead of guessing which states `IsNull` covers.

### 12.2. `CouchbaseTemplate` for Dynamic Filters

For example, a request might carry filters such as:

```json
{
  "status": "ACTIVE",
  "phoneFilter": "UNSET",
  "city": null
}
```

Where `phoneFilter` is a business enum:

| Value | Query meaning |
| --- | --- |
| `ANY` | Apply no condition on phone. |
| `PRESENT` | Phone has a value (`IS VALUED`), optionally adding type/non-empty checks per rules. |
| `EXPLICIT_NULL` | Only fields with `NULL`. |
| `MISSING` | Only documents lacking the field. |
| `UNSET` | Combines `NULL` and `MISSING`. |

The service layer should inspect the enum and build the appropriate query using a dynamic query API (`CouchbaseTemplate` or another query-building mechanism supported by your version). Bind user-supplied values as parameters and enforce data-access policies in one place.

As the number of optional fields grows, maintaining a separate derived query method for every combination becomes harder than using a structured query builder. Even so, for simple fixed queries like `findByStatus("ACTIVE")`, derived queries remain concise and readable.

## 13. Indexes and `EXPLAIN` When Fields May Be Missing

Queries on JSON fields typically run via SQL++ and **secondary indexes**. However, when documents lack a field, how indexes include or omit them can affect query planning and result sets.

Suppose the system frequently finds ACTIVE customers with a provided phone number. An illustrative index for filtering by status and phone number:

```sql
-- Directional example, not a universally optimal index.
CREATE INDEX ix_customers_status_phone
ON `app`.`crm`.`customers`(
    `status`,
    `primary_phone`
);
```

**Design warning:** if an index leads with a field and many documents lack that field, those documents may not appear in the index depending on the structure and rules of your Couchbase version. A query looking for `IS MISSING` may require a different indexing strategy from a query for concrete values. Some Couchbase versions offer options to include `MISSING` in indexes; consult your actual server version documentation and inspect execution plans rather than assuming all indexes store missing fields like null values.

### 13.1. `EXPLAIN` for Two Queries with Different Goals

```sql
EXPLAIN
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`primary_phone` IS VALUED;
```

```sql
EXPLAIN
SELECT META(c).id AS docId
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`primary_phone` IS MISSING;
```

Both queries look similar in their status filter, yet have different index access requirements: one searches for valued fields, while the other searches for absent fields.

Verification workflow:

1. Capture the actual SQL++ generated by Spring Data, including any entity-type discriminator predicate.
2. Run `EXPLAIN` and compare the chosen indexes for `IS VALUED`, `IS NULL`, and `IS MISSING`.
3. Cross-check against a test dataset containing absent fields; do not measure execution time alone.
4. Inspect scanned item counts, fetch stages, sorts, and count overhead during pagination.
5. Design indexes for **genuinely frequent** access paths, balancing write overhead and operational resources.

A `PRIMARY INDEX` may help run ad-hoc queries in test environments, but it does not replace secondary indexes tailored to the workload. Do not create an index mechanically for every method.

## 14. Count, Exists, Pagination, and Return Types

For missing-data auditing tasks, sometimes only the count is needed rather than full documents:

```java
// Verify keyword support on your actual Couchbase version.
long countByStatusAndPrimaryPhoneIsNull(String status);

boolean existsByStatusAndPrimaryPhoneIsNull(String status);
```

However, if business rules require counting both `NULL` and `MISSING`, using `IsNull` alone can undercount. Inspect the SQL++ or use an explicit `IS NOT VALUED` query.

| Return type | Usage | Notes |
| --- | --- | --- |
| `List<Customer>` | Want to process the set of customers. | May load a huge number of documents lacking the field. |
| `Page<Customer>` | Need paged display and total count. | May trigger a count query. |
| `long` with `countBy...` | Only need the count. | Must ensure the condition counts the right null/missing states. |
| `boolean` with `existsBy...` | Only checking whether a match exists. | Does not by itself prove all documents meet data conventions. |
| `Optional<Customer>` | When the filter guarantees at most one document. | Should not be used to fetch an arbitrary document from many incomplete records. |

When a query may return hundreds of thousands of documents, use pagination or appropriate streaming; never pull everything into memory just to render the first page. Sorting on a field with many `NULL`/`MISSING` values should also be tested for actual SQL++ ordering, with a deterministic tie-breaker key added if stable pages are required.

## 15. Consistency, TTL, CAS, Transactions, and Reactive

### 15.1. Field Updated Just Now, Not Yet Seen by Query

Couchbase maintains separate key-value and SQL++ indexing/querying paths. After updating `primary_phone`:

```text
save(customer)                      -> document write succeeds
findById(customer.id)               -> lookup by ID key
findByPrimaryPhoneIsNull()          -> SQL++ and index, if keyword is supported
```

A derived query may not immediately reflect changes while the index has not caught up under a consistency level that does not wait for indexes. If the business flow must immediately locate a newly modified document, consider an appropriate query scan consistency level (such as `REQUEST_PLUS` equivalent if supported by your SDK/Spring Data version) or read by ID.

Do not confuse **discrepancies from index lag** with **discrepancies from `NULL`/`MISSING`**. When debugging, compare the JSON read by ID, the executed SQL++, and the configured consistency level.

### 15.2. TTL, CAS, and Transactions

- **TTL:** Expired documents can no longer be matched by any null/missing condition; missing results are not necessarily caused by method naming.
- **CAS/optimistic locking:** Finding a customer with a missing phone and then updating it does not protect against conflicts with another concurrent modifier. Use concurrency control and business-appropriate retry logic.
- **Transactions:** A `findBy...` followed by `save(...)` sequence is not inherently atomic. If a data-normalization workflow touches multiple documents, evaluate Couchbase/Spring Data transaction APIs and their support limits.
- **Collection:** Derived queries take their target from bucket/scope/collection mapping and configuration; querying the wrong collection can make it look like every field is missing simply because the expected documents aren't there.

### 15.3. Reactive API Does Not Change Null/Missing Semantics

In a reactive repository, methods express the same conditions while returning Reactor types:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    // Verify keyword support on the version in use.
    Flux<Customer> findByPrimaryPhoneIsNull();

    Flux<Customer> findByStatusAndPrimaryPhoneIsNotNull(
        String status
    );
}
```

`Flux<Customer>` allows consuming multiple results reactively. It does not change the generated SQL++, turn `MISSING` into `NULL`, or eliminate index needs. For end-to-end reactive applications, avoid calling `block()` on the request-handling path without an intentional isolation design.

## 16. Practice Exercise: Choose the Right Condition Before Writing the Repository

Suppose a collection holds this dataset:

| ID | `status` | `primary_phone` | `profile` |
| --- | --- | --- | --- |
| `c01` | ACTIVE | `"0900000001"` | `{"city":"HANOI"}` |
| `c02` | ACTIVE | `null` | `{"city":"HANOI"}` |
| `c03` | ACTIVE | `MISSING` | `{"city":null}` |
| `c04` | SUSPENDED | `""` | `{}` |
| `c05` | ACTIVE | `""` | `MISSING` |
| `c06` | ACTIVE | `12345` | `null` |
| `c07` | SUSPENDED | `MISSING` | `{"city":"DANANG"}` |

`MISSING` markers in the table indicate **the key is absent** from JSON, not the literal string `"MISSING"`.

### Exercise A — Find phones explicitly stored as null

SQL++:

```sql
WHERE c.`primary_phone` IS NULL
```

Expected ID set: `{c02}`.

### Exercise B — Find documents missing the phone field altogether

SQL++:

```sql
WHERE c.`primary_phone` IS MISSING
```

Expected ID set: `{c03, c07}`.

### Exercise C — Find ACTIVE customers with no phone value yet

Business rule: null **or** missing, while not treating empty strings as unset in this exercise.

```sql
WHERE c.`status` = "ACTIVE"
  AND c.`primary_phone` IS NOT VALUED
```

Expected ID set: `{c02, c03}`.

If business rules consider **empty strings as not provided either**, add `primary_phone = ""`, making the ID set `{c02, c03, c05}`. Do not reuse the same filter for both policies without documenting it explicitly.

### Exercise D — Find customers with a present phone field

```sql
WHERE c.`primary_phone` IS VALUED
```

Expected ID set: `{c01, c04, c05, c06}`. This includes the empty string and the number `12345`; thus `IS VALUED` is not yet a "valid phone number" constraint.

### Exercise E — Nested field distinction

Requirement: select only documents where `profile` is an object and `profile.city` is null **or** missing.

```sql
WHERE c.`profile` IS OBJECT
  AND c.`profile`.`city` IS NOT VALUED
```

Expected ID set: `{c03, c04}`. `c05` has a missing profile and `c06` has a null profile, so neither satisfies "profile is an object."

### Exercise F — Design a missing-data filter API yourself

Design a UI phone filter selector with options: All, Has Value, Explicit Null, Missing Field, Unset (null or missing), and Empty String. For each option:

1. Write a SQL++ condition that accurately reflects the intent.
2. Determine whether a derived query can be used safely or if `@Query`/`CouchbaseTemplate` is needed.
3. Test against `c01`–`c07` and against newly updated documents.
4. Use `EXPLAIN` to verify whether your planned index supports missing-field queries.

### Pre-Deployment Checklist

| Check question | Why it matters |
| --- | --- |
| Is the field null or completely missing? | `IS NULL` and `IS MISSING` are two different conditions. |
| What do empty strings, `false`, `0`, and `[]` mean? | They are present values, not automatically null. |
| Does a query using `IsNull` actually generate the right SQL++? | Support and semantics depend on the version. |
| Are you passing Java `null` to "skip a filter"? | A null argument does not express business intent clearly. |
| Can parent objects be null/missing? | Nested field conditions must handle each level if needed. |
| Are there arrays or mixed types in the same field? | `IsNull` alone cannot express the business logic. |
| Does the index cover documents missing the field? | Some index structures do not index missing key values. |
| Are count/pagination or query consistency needed? | Protects against large payloads and stale reads after writes. |

## 17. Key Takeaways

In Couchbase, **`NULL` is an explicitly stored value**, whereas **`MISSING` means the field does not exist**. `IS NULL`, `IS MISSING`, `IS VALUED`, and `IS NOT VALUED` allow expressing distinct conditions in SQL++; empty strings, `0`, `false`, and empty arrays remain present values.

Derived queries are very effective for simple conditions, but `IsNull`/`IsNotNull` method names **do not prove on their own** that a query handles null, missing, and business states properly. Verify against your **Spring Data Couchbase version**, real JSON documents, generated SQL++, and indexes. When logic requires handling missing fields, nested objects, arrays, mixed types, or optional filters, use `@Query` or `CouchbaseTemplate` for more exact expression. A sound design also accounts for target collections, pagination, TTL, CAS, transactions, reactive flows, and index freshness after writes.
