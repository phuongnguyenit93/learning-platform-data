# Single Results, Optional, and Multiple Results

## Lesson Objectives

The return type of a query method is part of the data contract. When you declare `Customer` or `Optional<Customer>`, you are not only choosing how the result is represented in Java: you are also expressing that the query expects at most one matching result.

After this lesson, you can:

- Distinguish between zero, exactly one, and multiple result cases.
- Choose between a single result, `Optional<T>`, and a collection type based on business requirements.
- Explain why `Optional` does not automatically add a single-record limit and does not guarantee uniqueness in the data store.
- Distinguish missing-data errors from result-count violation errors.
- Design "latest" or "first" queries with an explicit limit and ordering.

The examples use synchronous repositories. Specific return types and execution mechanisms must be supported by the storage module; Spring Data Commons provides a common abstraction rather than replacing the rules of JPA, MongoDB, or other stores.

## 1. Result Cardinality Is a Business Decision

Consider the customer domain:

```text
Customer
├── id: Long
├── tenantId: String
├── email: String
├── normalizedEmail: String
├── active: boolean
└── createdAt: Instant
```

`normalizedEmail` is the value used for lookup according to the normalization rules defined by the system. This lesson does not assume that every application can normalize emails using the same lowercase conversion.

The following three requirements have different contracts:

| Requirement | Valid number of results |
| --- | --- |
| Find customer by identifier | Zero or one |
| Find customer by unique email within a tenant | Zero or one, if data satisfies the constraint |
| Find active customers within a tenant | Possibly multiple |

If a tenant has hundreds of active customers, a method returning `Optional<Customer>` for the `tenantId` and `active` criteria is inappropriate just because the current screen only has one customer. The return type must be chosen according to business rules and valid future data, not a small sample dataset.

A query method should clearly answer two questions:

1. Is missing data a valid scenario?
2. Are multiple results a valid scenario or a sign that the contract has been violated?

## 2. Contract Table for 0, 1, and Multiple Results

For common return types supported by the store:

| Return type | No results | Exactly one | Multiple results |
| --- | --- | --- | --- |
| `T` for a single result | Usually `null` when the contract allows it; may raise an error when non-null is required | Returns the object | Raises an incorrect result size error |
| `Optional<T>` | `Optional.empty()` | `Optional` containing the object | Raises an incorrect result size error |
| `List<T>` | Empty list | Single-element list | Multi-element list |

For query methods returning a single result, a multiple-result error is typically expressed via `org.springframework.dao.IncorrectResultSizeDataAccessException` in Spring Data's mechanism and the corresponding exception translation. Underlying cause details, messages, and detection timing also depend on the module, provider, and execution approach.

For a single result required to be non-null with runtime verification, the not-found case may be reported via `EmptyResultDataAccessException`. Check your project's actual nullability contract before relying on this behavior.

A connection error, an invalid query, or a data conversion error is not turned into `Optional.empty()` just because the method returns `Optional`. An empty value represents the absence of results, not every query failure.

## 3. Returning an Object Directly

Example signature:

```java
Customer findByTenantIdAndNormalizedEmail(
        String tenantId, String normalizedEmail);
```

This method expresses a single-result query. To use it correctly, the caller must know the rule when no data is found.

### 3.1. Nullable Contract

In a repository that allows returning null, the call may need to be handled as follows:

```java
Customer customer = repository.findByTenantIdAndNormalizedEmail(
        tenantId, normalizedEmail);

if (customer == null) {
    // Handle the not-found case according to business logic.
    return;
}

sendNotification(customer);
```

`sendNotification` represents application processing. This example is only appropriate when the method actually allows null.

### 3.2. Non-Null Required Contract

A project may use nullability annotations or conventions supported by the Spring version to indicate that a result is required to have a value. When the corresponding runtime check mechanism is applied, not finding a record may throw an exception instead of returning null.

Distinguish between:

- Nullability metadata for analysis tools and the compiler.
- Runtime contract enforcement capability of the configuration in use.
- Business rules regarding whether a customer is required.

Reading only the signature `Customer findBy...` without knowing the repository's nullability convention is not enough to conclude the behavior when data is absent. For a result that can validly be absent, `Optional<Customer>` usually communicates this more clearly at the call site.

### 3.3. Method Names Do Not Replace Return Types

The `get`, `read`, or `find` prefix of a derived query does not by itself determine how missing results are handled. A method named `getBy...` can still return `Optional`; a name containing `find` also does not guarantee the caller always receives an object.

Methods already implemented by a base repository have their own contracts. For example, do not infer the behavior of a JPA reference-fetching API solely from the rules of a single-result derived query.

## 4. `Optional<T>` Expresses a Potentially Absent Result

Example repository using the Commons abstraction:

```java
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

interface CustomerRepository extends CrudRepository<Customer, Long> {

    Optional<Customer> findByTenantIdAndNormalizedEmail(
            String tenantId, String normalizedEmail);
}
```

The example assumes the `Customer` domain is already mapped and the store supports this derived query. `CrudRepository` also provides `findById(Long id)` with a return type of `Optional<Customer>`.

Call:

```java
Optional<Customer> result =
        repository.findByTenantIdAndNormalizedEmail(
                tenantId, normalizedEmail);
```

There are two successful states for the call:

```text
No matching customer    → Optional.empty()
Exactly one customer    → Optional containing that customer
```

If the query violates the single-result contract, the call may throw an exception before you have an `Optional` to handle.

### 4.1. Transforming the Result to Meet Caller Needs

```java
Optional<String> email = repository
        .findByTenantIdAndNormalizedEmail(tenantId, normalizedEmail)
        .map(Customer::getEmail);
```

The example assumes `Customer` has the corresponding getter. `map` lets you transform the data when a result is present and preserve the empty state when absent.

If you only need to handle the found case:

```java
repository.findByTenantIdAndNormalizedEmail(tenantId, normalizedEmail)
        .ifPresent(this::sendNotification);
```

If not finding a record is a business error, the service layer can turn the empty state into a meaningful exception.

### 4.2. Example of a Service Requiring a Match

```java
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer requireCustomer(
            String tenantId, String normalizedEmail) {

        return repository
                .findByTenantIdAndNormalizedEmail(
                        tenantId, normalizedEmail)
                .orElseThrow(CustomerNotFoundException::new);
    }
}

class CustomerNotFoundException extends RuntimeException {

    CustomerNotFoundException() {
        super("No matching customer found.");
    }
}
```

The service decides that missing a customer is an error for this operation. That same repository can still serve another operation where having no customer is a valid scenario.

`orElseThrow` in the example only handles an empty `Optional`. It does not replace or mask a multiple-result error, because that error has already occurred during the repository call.

### 4.3. Avoid Unwrapping `Optional` Without Handling the Empty State

```java
Customer customer = repository
        .findByTenantIdAndNormalizedEmail(tenantId, normalizedEmail)
        .get();
```

If there is no result, `get()` throws `NoSuchElementException`. This exception originates from unwrapping the `Optional`, which differs from an incorrect result size error detected by the repository layer.

Choose an explicit behavior such as `map`, `ifPresent`, or `orElseThrow` according to business logic. Using `Optional` is only useful when the caller actually handles the absent state.

## 5. `Optional` Neither Adds a Limit Nor Fixes Duplicate Data

Consider the data:

| id | tenantId | normalizedEmail |
| --- | --- | --- |
| 101 | tenant-a | an@example.com |
| 102 | tenant-a | an@example.com |
| 201 | tenant-b | an@example.com |

With the call:

```java
repository.findByTenantIdAndNormalizedEmail(
        "tenant-a", "an@example.com");
```

both customers `101` and `102` match. `Optional<Customer>` does not instruct the store to automatically add `LIMIT 1` to pick one person. The at-most-one-result contract has been violated.

Customer `201` belongs to another tenant and is therefore not the source of multiple results for a query that includes the tenant condition. However, if `tenantId` is omitted from the condition, the same email across multiple tenants can become the cause of an error even though the data is completely valid according to application rules.

### 5.1. Causes to Distinguish

- Duplicate data under a rule that is supposed to be unique.
- Query criteria missing part of the business key, such as the tenant.
- Using a single result for a requirement that inherently allows multiple results.
- A join or projection making the result shape different from what was expected.
- Actual normalization and comparison rules not matching the desired uniqueness rule.

Do not automatically treat every multiple-result error as dirty data. The data may be valid while the query method has set too narrow a contract.

### 5.2. Do Not Turn a Multiple-Result Error into "Not Found"

If you catch `IncorrectResultSizeDataAccessException` and return `Optional.empty()`, the caller can no longer distinguish between two situations:

```text
No customer exists
Multiple customers exist, but the system cannot determine which one
```

The two situations have different remedies. The second case needs to be diagnosed and fixed in the query criteria, contract, or data. Do not silently turn it into a "create new customer" branch.

Wrapping a method returning `Customer` with `Optional.ofNullable(...)` also only handles a null value after the call. It cannot cure a multiple-result error that the repository threw earlier.

## 6. Uniqueness Must Be Protected in the Right Place

The signature `Optional<Customer>` expresses the expectation of the reader and the query mechanism. It does not create a unique constraint or unique index in the data store.

If the rule is "one normalized email belongs to only one customer within the same tenant", the parts that must align are:

1. The lookup criteria include both `tenantId` and `normalizedEmail`.
2. All write flows produce the same normalized form according to business rules.
3. The data store has a unique constraint on that exact pair of values.
4. Policies for null, missing data, and value updates are clearly defined.

### 6.1. Relational Constraint Example

With an illustrative table having the corresponding column mapping:

```sql
CREATE UNIQUE INDEX ux_customer_tenant_email
    ON customer (tenant_id, normalized_email);
```

This is an example DDL that needs to be adapted to your actual database, schema, and migration process. Columns required to have values need appropriate not-null constraints; a unique index does not establish all of those rules by itself.

### 6.2. MongoDB Index Example

With an illustrative collection using the corresponding field names:

```javascript
db.customer.createIndex(
    { tenantId: 1, normalizedEmail: 1 },
    { unique: true }
);
```

This is an option independent of the SQL example. You must define the policy for missing/null data and ensure the index is actually created in the deployment environment. Mapping or annotations in source code do not replace verifying the actual schema/index state.

String comparison semantics, collation, and how values are stored must align with the query method. If the unique constraint protects a different value from the one used for lookup, unexpected behavior can still occur.

### 6.3. Check-Then-Write Still Has Race Conditions

The following flow does not guarantee uniqueness by itself:

```text
Request A: check that email does not exist
Request B: check that email does not exist
Request A: write customer
Request B: write customer
```

An `existsBy...` or `findBy...` before `save` can help user experience and business messaging, but two concurrent requests can still both pass the check. You need protection at the data store level and appropriate write-error handling.

Simply adding a regular transaction also does not replace a unique constraint. The violation detection timing may occur at write, flush, or commit depending on the data access technology.

## 7. When Multiple Results Are Valid, Use a Multi-Result Type

If the requirement is "get active customers of a tenant", a suitable signature can be:

```java
import java.util.List;

List<Customer> findByTenantIdAndActiveTrue(String tenantId);
```

With repositories returning collections under the standard Spring Data contract, the absence of data is represented by an empty collection. There is no need to add `Optional<List<Customer>>` just to express the case of a list with no elements.

```java
List<Customer> customers =
        repository.findByTenantIdAndActiveTrue(tenantId);

if (customers.isEmpty()) {
    // No matching active customers.
}
```

For large result sets, you can choose `Page`, `Slice`, `Stream`, or another mechanism when supported by the store. They have their own contracts for metadata and resources. Switching from `Optional` to a multi-result type must come from business requirements, not merely to make an exception disappear.

### 7.1. When Only Existence or Count Is Needed

```java
boolean existsByTenantIdAndNormalizedEmail(
        String tenantId, String normalizedEmail);

long countByTenantIdAndActiveTrue(String tenantId);
```

When supported by the store, these signatures directly express the need to check existence or count. If only a yes/no answer is needed, it is unnecessary to fetch the entire entity into an `Optional` just to call `isPresent()`.

However, `existsBy...` does not confirm that the count is only one; it can return true even when duplicate data exists. Do not use an existence check as a substitute for protecting uniqueness.

## 8. "At Most One Result" Differs from "Pick One from Many Results"

Two requirements must be separated:

| Requirement | Interpretation |
| --- | --- |
| Find by unique key | Multiple results are an error |
| Get the latest customer of a tenant | Multiple customers are valid; the query picks one by order |

For the second requirement, an explicit limit can be declared when supported by the store:

```java
Optional<Customer> findFirstByTenantIdOrderByCreatedAtDescIdDesc(
        String tenantId);
```

In this name:

- `First` limits the result to be fetched.
- `TenantId` defines the scope.
- `CreatedAtDesc` prioritizes customers with a more recent creation timestamp.
- `IdDesc` serves as a tiebreaker when multiple customers share the same creation timestamp.
- `Optional` represents the case where the tenant has no customers yet.

`Top` is also a commonly supported limiting keyword in stores that support it. Check the capabilities of the module and query type in use.

### 8.1. Ordering Must Reflect Business Meaning

A method `findFirstByTenantId(...)` without explicit ordering does not guarantee "latest". The backend may choose a result in an order not defined by the contract.

A secondary key helps distinguish records with identical timestamps. It does not prevent the result from changing between two calls if data is inserted or updated. If special consistency is required, it must be designed together with transactions and backend capabilities.

### 8.2. Do Not Use a Limit to Mask a Unique Key Error

Replacing:

```java
Optional<Customer> findByTenantIdAndNormalizedEmail(
        String tenantId, String normalizedEmail);
```

with a `findFirstBy...` query may make the application stop reporting multiple results, yet the duplicate data still exists. Arbitrarily picking one customer by email can lead to operating on the wrong account.

Only use a limit when the business logic genuinely allows multiple candidates and has a selection rule. If email must be unique, fix the root cause of duplication or the query criteria.

## 9. Distinguish Query Results from Physical Row Counts

A join can produce multiple SQL rows for the same root entity. Conversely, a projection can produce different results even though they reference the same customer.

Therefore, analyze:

- Is the query returning a root entity, a scalar, or a projection?
- Does the provider deduplicate entities in that query form?
- Does the join increase the number of logical results?
- What is `distinct` applied to?

You cannot simply see multiple rows in the SQL log and conclude with certainty that the repository will return multiple distinct entities. Nor should you mechanically add `Distinct` to fix every single-result error.

If there are two customers with two different identifiers sharing the same email in a tenant, they are still two distinct entities. Deduplicating joined rows does not create a uniqueness constraint on email.

### Projections Still Have a Cardinality Contract

```java
interface CustomerSummary {
    String getEmail();
}

Optional<CustomerSummary> findSummaryByTenantIdAndNormalizedEmail(
        String tenantId, String normalizedEmail);
```

The example assumes the store supports this interface projection. Returning a projection instead of an entity does not automatically convert a multi-result query into a single-result one. You must check result cardinality according to that specific query shape and return type.

## 10. Classify Errors by Meaning

| Symptom | Meaning to check | Course of action |
| --- | --- | --- |
| Receiving `Optional.empty()` | No matching result | Handle the absent branch according to business logic |
| Single result returns null | Contract allows absent result as null | Confirm nullability and handle before use |
| `EmptyResultDataAccessException` in a non-null required contract | No data found, but the method requires a result | Check expectations and query criteria |
| `IncorrectResultSizeDataAccessException` | More results than the contract allows | Check cardinality, filters, joins, and data |
| `NoSuchElementException` from `Optional.get()` | Caller unwrapped an empty `Optional` | Choose an explicit missing-data handling behavior |
| Write error due to unique constraint violation | Store rejected duplicate data | Handle write conflict and check key rules |
| Connection or syntax error | Query did not execute successfully | Handle infrastructure error or fix query; do not treat as no data |

Do not lump all of these errors into a single "not found" message. Proper classification helps avoid creating new data when duplicate data already exists or when the system cannot reach the backend.

When diagnosing, verify the criteria against the right tenant scope and the same normalization rules. Logging values must follow the application's data policy; test data can be used to reproduce issues instead of putting real customer information into logs.

## 11. Choosing a Signature Based on Actual Requirements

| Requirement | Possible type or method choice | What must be ensured |
| --- | --- | --- |
| Find a customer that may not exist yet | `Optional<Customer>` | Criteria expect at most one result |
| Service requires a customer | Repository returns `Optional`, service uses `orElseThrow` | Clear business exception and no duplicate data |
| Legacy API allows null | `Customer` under a nullable contract | Callers know and handle null |
| Get all matching customers | `List<Customer>` or an appropriate multi-result type | Multiple results are acceptable and size is controlled |
| Get the latest customer | Single-limit ordered query returning `Optional` | Ordering is meaningful and supported by the store |
| Only need to know if data exists | `existsBy...` | Do not confuse existence with uniqueness |
| Only need the count | `countBy...` | Count criteria cover the right scope |

Commons abstractions help express these contracts consistently. The store still determines which types are supported, how queries are executed, and the appropriate data protection mechanisms.

Auditing can provide `createdAt` for the latest query, but that field must be mapped and populated properly. Auditing does not sort automatically, does not create a tiebreaker key, and does not guarantee unique emails.

## 12. Data Cases to Use for Verification

A meaningful test set for a single-result query includes:

1. No matching records.
2. Exactly one matching record.
3. Two matching records when actual constraints allow creating that situation.
4. The same email in two tenants, with only one customer per tenant.
5. Values that differ according to case or normalization rules that business logic cares about.
6. Two customers with the same `createdAt` for the latest query.

If the backend already enforces the unique key, the test case writing two duplicate records should verify that the violating write is rejected according to the store's mechanism. There is no need to disable real-environment constraints just to create a query method test case.

For queries by natural key, verify both schema/index constraints and read behavior. For queries fetching the first element, verify ordering and the no-data case. The two query types have different success criteria.

## 13. Self-Check Exercises

### Exercise 1: Does `Optional` Limit the Query?

```java
Optional<Customer> findByTenantId(String tenantId);
```

A tenant has three customers. Does the method automatically pick one customer to place into the `Optional`?

**Answer Hint:** No. The signature requests a single result while the condition allows multiple results. You need a multi-result type or a requirement to select one element with an explicit limit and ordering.

### Exercise 2: Missing Data vs. Duplicate Data

A service uses `orElseThrow(CustomerNotFoundException::new)` after a repository call returning `Optional`. If the repository finds two customers, does the service convert that error into `CustomerNotFoundException`?

**Answer Hint:** No. `orElseThrow` handles an empty `Optional`. The result-size error occurs while executing the query method and must be distinguished from not found.

### Exercise 3: Choosing the Right Key Scope

Business rules allow the same email in different tenants but forbid duplicates within one tenant. Is a system-wide query by email returning `Optional<Customer>` appropriate?

**Answer Hint:** Insufficient criteria to guarantee a single result. You must include the tenant in the condition and protect uniqueness by the pair of tenant and normalized email.

### Exercise 4: Getting the Latest

There are multiple customers in a tenant and the requirement is to get only the latest customer. Should you keep an unlimited single result hoping the provider picks the newest record, or declare `First`/`Top` with `OrderBy`?

**Answer Hint:** Use an explicit limit and ordering when supported by the store. Add a secondary criterion if creation timestamps can collide. `Optional` handles the case where the tenant has no customers yet.

### Exercise 5: Preventing Duplicate Writes

Two requests simultaneously check that an email does not exist and then both write. Do a repository signature returning `Optional` and the prior check prevent duplicates?

**Answer Hint:** No. You need an appropriate unique constraint in the data store and write-conflict handling. Return type expectations do not replace data protection mechanisms.

### Exercise 6: Switching to a List

A method frequently throws a multiple-results error. Should you always change it to `List<Customer>`?

**Answer Hint:** Only when business logic truly allows multiple results. If the condition must be unique, fix the data, filter, or constraint. Simply changing the return type can hide a critical violation.

## Key Takeaways

- Both `T` and `Optional<T>` for single-result query methods express the expectation of at most one result.
- `Optional.empty()` expresses no results, whereas multiple results is a different situation that needs to be detected.
- `Optional` does not automatically add a limit, does not create a unique index, and does not handle infrastructure errors on your behalf.
- Use a multi-result type when multiple objects are valid; use a limit with ordering when business logic wants to select one from multiple candidates.
- Uniqueness must be consistent across query criteria, tenant scope, normalization rules, and the constraints of the exact store.
