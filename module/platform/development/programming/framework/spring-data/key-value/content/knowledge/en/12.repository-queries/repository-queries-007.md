# Handling Queries That Expect One Result but Return Multiple Objects

In Spring Data KeyValue, a repository method's return type expresses the number of results the application accepts. If a method returns a `Customer` entity or `Optional<Customer>`, Spring Data interprets the query as expecting at most one entity. When there are no results, the method returns `null` or `Optional.empty()`; when there is more than one result, Spring Data throws `IncorrectResultSizeDataAccessException`.

This error commonly occurs when the query condition is not specific enough, the stored data already contains duplicate records, or the return type does not match the actual result cardinality. How to resolve it depends on business semantics: if multiple results are valid, switch to `List` or a collection type; if business rules require uniqueness, clean up the data and enforce the uniqueness rule on writes; if you only need to pick one result by clear criteria, use `First`/`Top` combined with deterministic sorting.

## 1. Why Can a Single-Result Query Fail?

Suppose a repository has the method:

```java
Optional<Customer> findByEmail(String email);
```

This method expresses the expectation that an email address matches at most one customer. However, the store might contain two entities with different IDs sharing the same email:

| ID | Email | Display Name |
| --- | --- | --- |
| `customer-101` | `an@example.test` | An Nguyen |
| `customer-205` | `an@example.test` | An N. |

When calling:

```java
Optional<Customer> customer =
        customerRepository.findByEmail("an@example.test");
```

Spring Data does not arbitrarily pick one entity. The query returns multiple results while the method signature allows at most one, so the call throws `IncorrectResultSizeDataAccessException`.

This is a cardinality error (result count mismatch), not a method name syntax error or an `Optional` conversion error. It indicates a mismatch between the query contract and the data.

## 2. Understanding Rules by Return Type

Spring Data uses the return type to decide how to transform the result set:

| Return Type | Zero Results | One Result | Multiple Results |
| --- | --- | --- | --- |
| `Customer` | `null` | Returns the entity | Throws `IncorrectResultSizeDataAccessException` |
| `Optional<Customer>` | `Optional.empty()` | `Optional.of(customer)` | Throws `IncorrectResultSizeDataAccessException` |
| `List<Customer>` | Empty list | Single-element list | List containing all results |
| `Collection<Customer>` / `Iterable<Customer>` | Empty collection | Single-element collection | Collection containing all results |

`Optional<T>` means "zero or one result", not "take the first result if there are many". Changing `Customer` to `Optional<Customer>` only represents the not-found case more safely; it does not resolve cases where the query matches multiple entities.

## 3. Creating a Repository Example at Risk of Returning Multiple Results

A customer entity is stored in the `customers` keyspace:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String displayName;
    private String tenantId;
    private String externalCustomerCode;
    private Instant updatedAt;

    protected Customer() {
    }

    public Customer(String id, String email, String displayName) {
        this.id = id;
        this.email = email;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getExternalCustomerCode() {
        return externalCustomerCode;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public void setExternalCustomerCode(String externalCustomerCode) {
        this.externalCustomerCode = externalCustomerCode;
    }

    public void setUpdatedAt(Instant updatedAt) {
        this.updatedAt = updatedAt;
    }
}
```

The repository initially declares single-result methods:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);
    List<Customer> findAllByEmail(String email);
    Optional<Customer> findByTenantIdAndEmail(String tenantId, String email);
    Optional<Customer> findByExternalCustomerCode(String externalCustomerCode);
    Optional<Customer> findFirstByEmailOrderByUpdatedAtDescIdDesc(String email);
}
```

The ID is unique within the keyspace because of how the adapter stores entries, but `email` is just a regular property. Two entities can have different IDs and the same email if the application does not enforce that business rule. Therefore, querying by email can return multiple results.

## 4. Approach 1: Switch to a Collection Type When Multiple Results Are Valid

If the business domain allows multiple customers to share a search value, or the query is inherently meant to find multiple entities, change the return type to `List<Customer>`:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {

    List<Customer> findAllByEmail(String email);
}
```

Then the call returns all customers with the matching email:

```java
List<Customer> matches =
        customerRepository.findAllByEmail("an@example.test");

if (matches.isEmpty()) {
    // No matching customers.
} else if (matches.size() == 1) {
    // Exactly one customer.
} else {
    // Multiple customers; handle according to business rules.
}
```

`List` fits when all results need to be processed, such as displaying a list, merging duplicate records, or running a data-quality check. You can use `Collection`, `Iterable`, `Set`, or `Streamable` depending on requirements and store capabilities. With `List`, ordering is only meaningful when the query specifies sorting.

Do not switch to `List` merely to hide data corruption if email is supposed to be unique by business rules. In that case, a multi-element list is a signal that must be handled as a data-rule violation.

## 5. Approach 2: Narrow the Condition So the Query Is Truly Unique

If a method requires a unique entity, check whether the predicate includes enough criteria to distinguish records. For example, an email might not be globally unique across all data, yet be unique per tenant:

```java
Optional<Customer> findByTenantIdAndEmail(String tenantId, String email);
```

Or if the domain has an immutable, unique customer code, look up by that code:

```java
Optional<Customer> findByExternalCustomerCode(String externalCustomerCode);
```

Lookups by ID should use the built-in `findById(id)` method, since ID is the identifier managed by the repository. Note that `findById` is a reserved `CrudRepository` method targeting the property annotated with `@Id`; it is not a derived query for a property that happens to be named `id`.

Adding conditions is only valid when those conditions reflect business rules. Do not add an arbitrary condition such as current status just to shrink the result count to one if the application has no business reason for that choice.

## 6. Approach 3: Use `First` or `Top` When You Truly Want to Pick One Entity

There are cases where multiple results are valid, yet business logic needs only one selected according to a specific order. For example, retrieving the most recently updated customer among records sharing the same email:

```java
import java.util.Optional;

public interface CustomerRepository extends CrudRepository<Customer, String> {

    Optional<Customer> findFirstByEmailOrderByUpdatedAtDescIdDesc(String email);
}
```

`First` limits the result count to at most one. `Top` has equivalent semantics:

```java
Optional<Customer> findTopByEmailOrderByUpdatedAtDescIdDesc(String email);
```

You can specify a number if you want more than one result:

```java
List<Customer> findTop5ByEmailOrderByUpdatedAtDescIdDesc(String email);
```

Spring Data KeyValue supports the `First` and `Top` keywords in query method derivation. Without a number, the default limit is one. `Optional` can be combined with a query limited to a single result.

In the example, `updatedAt` orders the most recently updated customer first. `id` acts as a secondary criterion to break ties deterministically when multiple entities share the same update timestamp. Sorting solely by a non-unique property can yield unstable selection when entities share the same property value.

`First`/`Top` expresses the intent to select one element from a result set. It does not fix duplicate data and does not prove the searched property is unique. Use it only when selecting one sorted result aligns with business logic, such as "most recent active session" or "latest update".

## 7. Sort Before Limiting Results

When limiting results to one entity, the order must be well-defined. Without sorting, the application depends on whatever order the adapter/query engine returns. With the Map adapter, Map iteration order must not be treated as a guaranteed business order.

For example, the repository can define static ordering directly in the method name:

```java
Optional<Customer> findFirstByStatusOrderByUpdatedAtDescIdDesc(String status);
```

Or accept a `Sort` parameter for dynamic sorting if supported by the method and adapter:

```java
List<Customer> findByEmail(String email, Sort sort);
```

Then the service picks the first element from the sorted list:

```java
Optional<Customer> findMostRecentlyUpdatedByEmail(String email) {
    return customerRepository.findByEmail(
                    email,
                    Sort.by(
                            Sort.Order.desc("updatedAt"),
                            Sort.Order.desc("id")
                    )
            )
            .stream()
            .findFirst();
}
```

The `findFirstBy...OrderBy...` method usually expresses intent more directly because the limit is part of the query method itself. Whichever approach you take, choose sort criteria that reflect the business decision and include a deterministic tie-breaker.

## 8. Identifying the Root Cause of Duplicate Data

If business rules require uniqueness yet a query returns multiple entities, inspect the data and write flows first. For instance, you can use a list-returning method to inspect records sharing an email:

```java
List<Customer> duplicates =
        customerRepository.findAllByEmail("an@example.test");

if (duplicates.size() > 1) {
    // Record the data violation and route to the duplicate-handling workflow.
}
```

A duplicate data remediation workflow typically involves:

1. Identifying which criterion must actually be unique: email, external code, or tenant/email pair.
2. Finding all entities violating that criterion.
3. Cross-checking data sources and creation/update timestamps to understand the cause.
4. Deciding whether to keep, merge, or remove entities according to business rules.
5. Updating references pointing to merged or removed entities.
6. Fixing the write flow so duplicates do not continue to occur.

Do not automatically delete all results except the first one without rules determining which record is canonical. Two entities may hold different complementary information; arbitrary deletion can cause business data loss.

## 9. Enforcing Uniqueness Rules on Writes

Changing the return type to `Optional` does not create a unique constraint. Likewise, calling `findByEmail()` before `save()` is not enough to guarantee uniqueness when multiple write requests run concurrently:

```java
// Not safe enough when multiple requests run concurrently.
if (customerRepository.findByEmail(email).isEmpty()) {
    customerRepository.save(customer);
}
```

Two requests can check before any record exists, both observe an empty result, and both write an entity. This is a check-then-act race condition.

Spring Data KeyValue provides a common abstraction, while the ability to enforce unique constraints depends on the specific adapter and backend. By default, the Map adapter identifies entries by ID within the keyspace; it does not automatically create unique indexes on secondary attributes like email. If uniqueness must be guaranteed in a multi-threaded or multi-instance environment, use an atomic mechanism in the backend, a repository/store unique constraint or index if available, or a write workflow synchronized at the appropriate scope.

With the Map adapter within a single process, you can use synchronization locks or a service managing the check-and-write operation to prevent two threads from creating duplicate data within that process. However, synchronization in a single JVM does not protect multiple application instances and provides no durability across restarts. When requirements go beyond a single process, a shared backend or coordination mechanism is needed.

## 10. Handling `IncorrectResultSizeDataAccessException`

The exception resides in the `org.springframework.dao` package:

```java
import org.springframework.dao.IncorrectResultSizeDataAccessException;
```

This is an unchecked `DataAccessException`. When a single-result query encounters multiple entities, you can let the exception propagate to a global error handler to report the data violation. If additional business context is needed, the service can translate it into a domain exception:

```java
import org.springframework.dao.IncorrectResultSizeDataAccessException;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final CustomerRepository customers;

    public CustomerLookupService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer findUniqueCustomer(String email) {
        try {
            return customers.findByEmail(email)
                    .orElseThrow(() -> new CustomerNotFoundException(email));
        } catch (IncorrectResultSizeDataAccessException ex) {
            throw new DuplicateCustomerMatchException(email, ex);
        }
    }
}
```

`CustomerNotFoundException` and `DuplicateCustomerMatchException` are application-defined business exceptions. When translating exceptions, preserve the original exception as the cause so logs and diagnostics retain information about the cardinality failure.

Do not catch `IncorrectResultSizeDataAccessException` and silently return `null`, `Optional.empty()`, or the first element. That turns a data error into an apparently valid result and makes the root cause hard to detect.

## 11. Testing Multiple-Result Scenarios

An integration test can verify that a method returning `Optional` throws an exception when two entities satisfy the predicate:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.IncorrectResultSizeDataAccessException;

@SpringBootTest
class CustomerRepositoryCardinalityTest {

    @Autowired
    CustomerRepository customers;

    @Test
    void singleResultQueryFailsWhenMultipleCustomersMatch() {
        customers.save(new Customer(
                "customer-101", "an@example.test", "An Nguyen"));
        customers.save(new Customer(
                "customer-205", "an@example.test", "An N."));

        assertThatThrownBy(() -> customers.findByEmail("an@example.test"))
                .isInstanceOf(IncorrectResultSizeDataAccessException.class);
    }

    @Test
    void collectionQueryReturnsAllMatchingCustomers() {
        customers.save(new Customer(
                "customer-301", "binh@example.test", "Binh Nguyen"));
        customers.save(new Customer(
                "customer-302", "binh@example.test", "Binh N."));

        assertThat(customers.findAllByEmail("binh@example.test"))
                .hasSize(2);
    }
}
```

The example assumes the Spring context has Map repositories enabled and uses an isolated store for tests. If tests share a Map store across test cases, clean up data or create separate contexts/stores so results do not depend on test execution order.

Additional tests should cover these cases:

- Zero results: `Optional.empty()` is returned.
- Exactly one result: `Optional` contains the entity.
- Multiple results: single-result method throws `IncorrectResultSizeDataAccessException`.
- `List` method returns all matching results.
- `First`/`Top` method returns the entity matching the declared ordering.
- Write flow behaves correctly when two concurrent requests create the same business key.

## 12. Choosing the Right Approach

| Business Meaning | Repository Design |
| --- | --- |
| Lookup by unique ID | `Optional<Customer> findById(String id)` |
| Property must be unique; zero records is normal | `Optional<Customer> findByEmail(String email)` and enforce uniqueness in write flow/backend |
| One condition may match multiple entities | `List<Customer> findAllByStatus(String status)` |
| Need to pick the most recently updated entity among multiple matches | `Optional<Customer> findFirstByEmailOrderByUpdatedAtDescIdDesc(String email)` |
| Need to fetch a bounded group of results | `List<Customer> findTop10ByStatusOrderByUpdatedAtDesc(String status)` |
| Need to process all results in batches | `List`, `Page`, `Slice`, or an iterable type suited to requirements |

Answer three questions before changing a method signature:

1. Are multiple results valid according to business rules?
2. If uniqueness is required, which property or combination of properties defines that uniqueness rule and where is it enforced?
3. If selecting only one among multiple results, which criteria determine the chosen entity?

## 13. Key Takeaways

- `T` and `Optional<T>` indicate a query with at most one result; multiple results trigger `IncorrectResultSizeDataAccessException`.
- `Optional.empty()` only indicates no result was found; `Optional` does not enforce uniqueness by itself.
- Use `List`, `Collection`, or `Iterable` when multiple results are valid.
- Use `First`/`Top` with explicit sorting if business logic needs to pick one entity among multiple results.
- If a property must be unique, fix duplicate data and enforce that rule in the write flow/backend.
- Do not catch the exception and silently take the first element or return an empty result.
- Test zero, one, and multiple result cases.

`IncorrectResultSizeDataAccessException` helps detect when a query and its return type disagree on cardinality. By accurately determining whether business logic expects one or multiple entities, choosing the matching return type, and enforcing data rules on writes, the repository maintains a clear and testable contract.

## References

- [Spring Data KeyValue — Repository query return types](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-return-types-reference.html)
- [Spring Data KeyValue — Defining Query Methods](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-methods-details.html)
- [Spring Data KeyValue — KeyValue concepts and keyspaces](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue.html)
- [Spring Framework — `IncorrectResultSizeDataAccessException` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/IncorrectResultSizeDataAccessException.html)
