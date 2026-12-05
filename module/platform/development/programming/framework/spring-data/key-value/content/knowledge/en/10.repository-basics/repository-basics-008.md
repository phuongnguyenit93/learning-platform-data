# Working with Multiple Objects Using saveAll and Collection Delete Methods

## Background

Spring Data KeyValue repositories provide methods for working with a single entity and with a collection of entities. When you need to write multiple objects, `saveAll` lets you invoke the save operation through a unified API. When you need to delete multiple records, the repository provides `deleteAll(entities)`, `deleteAllById(ids)`, and `deleteAll()`.

These methods make business code cleaner, but you should not interpret the word "all" as an atomic transaction or a backend-optimized bulk command. With Map repositories, data is stored in an in-process Map; operations over a collection still depend on how the repository and adapter process each element. If one element fails partway through, the application must not assume that earlier changes were rolled back.

The `SPRING_DATA_KEY_VALUE` module practices entities, keyspaces, `KeyValueTemplate`, repositories, and the Map adapter. This lesson uses `Customer` to present how to save and delete in batches, choose the right method, handle duplicate or missing IDs, and control the impact of delete operations.

## 1. Sample Repository

Suppose an application stores customers in the `customers` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String fullName, String email) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }
}
```

Repository extending `CrudRepository`:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

The first type parameter is the `Customer` entity; the second is the `String` ID. Spring Data provides CRUD methods, including `saveAll`, `findAllById`, `deleteAll`, `deleteAll(Iterable)`, and `deleteAllById(Iterable)` in Spring Data Commons versions that support this API.

## 2. Saving Multiple Entities with saveAll

`saveAll(Iterable<S> entities)` accepts an `Iterable` of entities and returns an `Iterable` containing the saved entities:

```java
List<Customer> customers = List.of(
        new Customer("customer-42", "An Nguyen", "an@example.com"),
        new Customer("customer-43", "Binh Tran", "binh@example.com"),
        new Customer("customer-44", "Chi Le", "chi@example.com")
);

Iterable<Customer> saved = customerRepository.saveAll(customers);
```

You can iterate over the returned result:

```java
for (Customer customer : saved) {
    System.out.println(customer.getId());
}
```

Use the returned entities for subsequent steps. Spring Data does not require every implementation to return the exact same object instances that the caller passed in; the save process may create or return a modified instance, such as when an ID is assigned by the mapping mechanism.

### saveAll Is Not a Transaction

`saveAll` is an API for saving multiple entities, but the repository contract does not automatically guarantee that the entire collection is written as an atomic operation. With the Map adapter, values are written into an in-memory Map structure. The application should not assume a rollback of the whole collection if one element fails.

For example, if three entities are processed sequentially and the third fails, the first two may already have completed. When atomicity across the whole batch is required, you must use a backend and transaction mechanism that actually supports it; the in-memory Map adapter does not provide multi-entity transactions on its own.

### saveAll Inherits save Semantics

`saveAll` applies the repository's save semantics to each entity. Depending on mapping and ID state, saving may result in an insert or an update. Therefore:

- Do not treat `saveAll` as an insert-only API.
- Do not use `saveAll` to detect all duplicate IDs in input data.
- If the same ID appears multiple times, the outcome depends on processing order and the adapter's save semantics. With the Map adapter, the later write may replace the previously written value.
- If business logic requires rejecting duplicate IDs within the same batch, check and deduplicate before calling the repository.

Example checking for duplicate IDs before saving:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public void validateUniqueIds(List<Customer> customers) {
    Set<String> ids = new HashSet<>();

    for (Customer customer : customers) {
        if (customer.getId() == null || customer.getId().isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }

        if (!ids.add(customer.getId())) {
            throw new IllegalArgumentException(
                    "Duplicate customer ID: " + customer.getId());
        }
    }
}
```

This checks for duplicates within the input list. If you also need to ensure the ID does not already exist in the store, you must check existing stored data or use an insert operation with duplicate-key rejection semantics. Checking beforehand and writing afterward can still suffer from race conditions when multiple threads write concurrently.

## 3. Reading Back a Collection by ID

After saving or before deleting, you can use `findAllById` to retrieve entities by a list of IDs:

```java
List<String> ids = List.of("customer-42", "customer-43", "customer-99");

Iterable<Customer> found = customerRepository.findAllById(ids);
```

Do not assume the result contains placeholders for non-existent IDs. IDs that are not found typically do not appear in the result. Also do not rely on the result order matching the input ID order unless the implementation in use explicitly guarantees it. If order must be preserved, index the results by ID yourself or reconstruct the order from the requested list.

## 4. Deleting by Entity List with deleteAll(entities)

`deleteAll(Iterable<? extends T> entities)` takes existing entities and deletes them:

```java
List<Customer> customersToDelete = List.of(customerA, customerB);

customerRepository.deleteAll(customersToDelete);
```

This approach fits when the application has already loaded the entities and wants to delete those exact objects. The repository uses each entity's identifier to locate the record to delete. Therefore, passed entities must have valid IDs; do not pass unsaved new objects or objects without IDs.

`deleteAll(entities)` only processes the entities in the passed iterable. It does not mean deleting the entire keyspace. If the iterable is empty, there are no entities to delete.

## 5. Deleting by ID with deleteAllById

If you only have a list of identifiers, there is no need to load the full entities before deleting. You can call `deleteAllById`:

```java
List<String> idsToDelete = List.of(
        "customer-42",
        "customer-43",
        "customer-44"
);

customerRepository.deleteAllById(idsToDelete);
```

This is a good choice when the request or background job only knows the IDs. With the Map adapter, each ID identifies a key in `Customer`'s keyspace; the adapter removes the value at that key.

Under the `CrudRepository` contract, if an entity with a given ID does not exist in the store, `deleteById` is silently ignored. Thus, deleting an ID that was already deleted is generally idempotent in terms of final outcome: after the operation, the key still does not exist. If the application needs to report exactly which IDs existed and were deleted, inspect or verify state before/after using a separate workflow.

If the list contains duplicate IDs, repeated deletion usually does not change the result after the first pass. Nevertheless, deduplicate IDs to reduce work and clarify how many records the caller requested to delete.

## 6. Distinguishing the Three Ways to Delete

`CrudRepository` provides deletion methods with different scopes:

| Method | Input | Deletion Scope | When to Use |
| --- | --- | --- | --- |
| `deleteAll(entities)` | Iterable of entities | Entities present in the iterable | You already have the entities and want to delete that exact set |
| `deleteAllById(ids)` | Iterable of IDs | Keys corresponding to the IDs in the iterable | You only have a list of IDs and do not need to load entities |
| `deleteAll()` | No parameters | All entities belonging to the domain type's repository/keyspace | Clearing all data for the entity type in a controlled environment |

Example:

```java
customerRepository.deleteAll(List.of(customerA, customerB));

customerRepository.deleteAllById(List.of("customer-42", "customer-43"));

customerRepository.deleteAll();
```

The last call has the broadest scope: it deletes all data managed by `CustomerRepository`. With Map repositories, that corresponds to the `Customer` entity's keyspace, not every keyspace in the entire adapter. Even so, treat it as a destructive operation and only call it once the scope has been confirmed.

## 7. Example Batch Processing Service

Place validation and business policies in a service rather than letting controllers call repositories arbitrarily:

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class CustomerBatchService {

    private final CustomerRepository customers;

    public CustomerBatchService(CustomerRepository customers) {
        this.customers = customers;
    }

    public List<Customer> saveBatch(List<Customer> input) {
        validateUniqueIds(input);

        List<Customer> saved = new ArrayList<>();
        customers.saveAll(input).forEach(saved::add);
        return saved;
    }

    public void deleteByIds(List<String> ids) {
        if (ids == null || ids.isEmpty()) {
            return;
        }

        List<String> distinctIds = ids.stream()
                .filter(id -> id != null && !id.isBlank())
                .distinct()
                .toList();

        customers.deleteAllById(distinctIds);
    }

    private void validateUniqueIds(List<Customer> input) {
        if (input == null) {
            throw new IllegalArgumentException("Customers are required");
        }

        java.util.Set<String> ids = new java.util.HashSet<>();
        for (Customer customer : input) {
            if (customer == null || customer.getId() == null
                    || customer.getId().isBlank()) {
                throw new IllegalArgumentException("Every customer needs an ID");
            }
            if (!ids.add(customer.getId())) {
                throw new IllegalArgumentException("Duplicate customer ID");
            }
        }
    }
}
```

The example uses `Stream.toList()`, which requires Java 16 or later. If your project uses Java 8 or 11, replace it with `collect(Collectors.toList())`. The service can also choose a different policy for invalid IDs: reject the entire request, return per-item errors, or filter out invalid IDs. What matters is keeping the API contract clear.

## 8. Handling Large Batches

`saveAll` and the delete methods accept `Iterable`, but that does not guarantee implementations process data in a streaming fashion with constant memory. The Map adapter also holds all values on the heap, so total data footprint still grows with the number of stored entities.

For large batches, consider:

- Splitting input into chunks of bounded size.
- Validating each chunk before writing.
- Recording succeeded and failed element counts so you can resume or reconcile.
- Avoiding holding multiple copies of the entire batch simultaneously when unnecessary.
- Measuring heap usage and processing time at realistic data scales.

Example splitting a list into batches:

```java
int batchSize = 500;

for (int start = 0; start < customers.size(); start += batchSize) {
    int end = Math.min(start + batchSize, customers.size());
    List<Customer> batch = customers.subList(start, end);
    customerRepository.saveAll(batch);
}
```

This is a way to cap the number of elements passed per call. It does not create transactions across chunks and does not make the Map adapter persist data to disk. If one chunk fails, earlier chunks may already have been written successfully.

## 9. Mid-Batch Failures and Recovery

When a collection operation involves multiple reads/writes or deletes, an error can occur after some elements have already been processed. The application should define a recovery strategy:

1. Determine whether the batch can be safely retried.
2. Record the IDs of processed elements if progress reporting is needed.
3. Use stable IDs to avoid creating duplicate records on retry.
4. Re-read state after an error before deciding to rerun the entire batch.
5. If all-or-nothing is required, choose a backend with transactions and establish proper transaction boundaries.

With the Map adapter, there are no automatic multi-entity transactions. Retrying a `saveAll` call may overwrite keys written in the previous attempt; retrying a delete call typically continues removing any remaining keys. Design retries around those semantics and do not assume rollback.

## 10. Concurrency and Data Conflicts

The default Map may use `ConcurrentHashMap`, but the Map's thread-safety does not make a batch an atomic operation. Two batches writing the same ID can overwrite each other's values; a delete batch can interleave with a write batch.

If the same ID is updated by multiple requests, the outcome can depend on operation completion order. Consider:

- Designating a single owning component with write authority per data type.
- Using versions or optimistic locking if supported by the backend and model.
- Using backend atomic/transaction primitives when conditional updates are needed.
- Avoiding reliance on `synchronized` within a single JVM if the application runs across multiple instances.

These guarantees must be verified against the actual adapter. The Map adapter is an in-process in-memory store and provides no distributed synchronization mechanism.

## 11. Safe Deletion and Scope Control

`deleteAll()` is easy to invoke by mistake because it takes no parameters. Before calling it, confirm:

- The repository manages the exact entity type to be cleared.
- The keyspace is properly determined by the resolver or `@KeySpace`.
- The current environment is test/demo rather than an environment with data that must be kept.
- The caller is authorized to perform a full deletion.
- Whether data needs to be backed up or exported prior to deletion.

For REST APIs, do not expose a public endpoint that calls `deleteAll()` directly without authentication, authorization, and environment safeguards. If you only need to delete a specific set, accept a validated list of IDs and use `deleteAllById`.

Example controller for ID-based batch deletion:

```java
@DeleteMapping("/batch")
public ResponseEntity<Void> deleteCustomers(@RequestBody List<String> ids) {
    customerBatchService.deleteByIds(ids);
    return ResponseEntity.noContent().build();
}
```

The controller should cap the number of IDs per request, enforce permissions on the ID set, and return appropriate errors for invalid payloads. Do not let clients pass arbitrary keyspace names; the repository already defines the entity type managed by the endpoint.

## 12. Testing saveAll and deleteAll

A repository test suite should cover:

| Case | What to Verify |
| --- | --- |
| `saveAll` with a valid list | All entities can be read back by ID |
| `saveAll` with entities that already have IDs | Insert/update behavior matches repository and adapter semantics |
| Batch with duplicate IDs | Validation rejects them or duplicate-handling policy is explicitly enforced |
| `deleteAll(entities)` | Only the passed entities are deleted |
| `deleteAllById(ids)` | Only keys for the specified IDs are deleted |
| Deleting non-existent IDs | Idempotent behavior per repository contract is verified |
| `deleteAll()` | All entities in the corresponding repository/keyspace are deleted |
| Empty `Iterable` | No data changes occur |

Integration test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerRepositoryBatchTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void savesAndDeletesSelectedCustomers() {
        List<Customer> input = List.of(
                new Customer("batch-1", "An", "an@example.com"),
                new Customer("batch-2", "Binh", "binh@example.com")
        );

        customers.saveAll(input);
        assertThat(customers.findAllById(List.of("batch-1", "batch-2")))
                .hasSize(2);

        customers.deleteAllById(List.of("batch-1"));

        assertThat(customers.findById("batch-1")).isEmpty();
        assertThat(customers.findById("batch-2")).isPresent();
    }
}
```

The test uses prefixed IDs to avoid colliding with data from other tests. In real projects, clean up data after each test or isolate context/store per test. Never let test execution order determine results.

## 13. API Selection Flow

```mermaid
flowchart TD
    A[Operating on multiple Customers] --> B{Need to save?}
    B -->|Yes| C[Validate IDs and duplicates]
    C --> D[saveAll]
    D --> E[Read returned Iterable of saved entities]
    B -->|No, need to delete| F{Have entities or only IDs?}
    F -->|Have entities| G[deleteAll entities]
    F -->|Only IDs| H[deleteAllById ids]
    F -->|Delete entire keyspace| I[deleteAll]
```

Choose the method based on the data the caller has and the desired deletion scope. If the goal is simply to delete a set of identifiers, `deleteAllById` usually avoids unnecessary entity loading. If the goal is to delete an entire entity type, only use `deleteAll()` after confirming the right repository and environment.

## Conclusion

`saveAll` saves a collection of entities through a repository and returns the saved entities. The methods `deleteAll(entities)`, `deleteAllById(ids)`, and `deleteAll()` have distinct scopes: deleting specified entities, deleting by key list, or deleting all data managed by the repository.

With Spring Data KeyValue using the Map adapter, collection APIs do not automatically provide atomic transactions, full-batch rollback, or durable storage. Check for duplicate IDs, use the result returned by `saveAll`, pick the right deletion scope, chunk large datasets, and design mid-batch error handling. In particular, `deleteAll()` must be guarded as a full-keyspace wipe for the entity.

## References

- [Spring Data Commons — CrudRepository API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/CrudRepository.html)
- [Spring Data KeyValue — Repository support](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repositories.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
