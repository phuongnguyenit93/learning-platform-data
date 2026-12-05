# Updating Objects with update and Handling Non-Existent Keys

## Context

In Spring Data KeyValue, `KeyValueTemplate` provides an API for operating directly on entities through `KeyValueOperations`. When creating data, applications normally use `insert`; when modifying existing data, applications can use `update`. However, how a non-existent key is handled depends on the semantics of the adapter in use.

With `MapKeyValueAdapter`, the underlying write operation relies on `Map.put`. By Java Map semantics, `put` adds a new entry if the key is absent and replaces the value if the key already exists. Therefore, when using the Map adapter, calling `update` with a non-existent key can create a new entry. If business rules require updating only an existing record, the service must check that condition and understand the concurrency limits of check-then-update operations.

The `SPRING_DATA_KEY_VALUE` module covers entities, keyspaces, `KeyValueTemplate`, repositories, and Map storage. This lesson uses a `Customer` entity to distinguish `insert` from `update`, explain the API overloads, and design handling for missing keys.

## 1. Entity and Template Configuration

The example uses a customer entity with an explicit ID:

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

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

`@KeySpace("customers")` defines the namespace holding customers; `@Id` identifies each entity's key. The template needs an adapter to communicate with the store:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

In the following examples, services inject `KeyValueOperations`. This is the interface implemented by `KeyValueTemplate`, so services do not have to depend directly on the concrete template class.

## 2. Distinguishing insert and update

The two operations serve different purposes:

| Operation | Purpose | Behavior with Map adapter |
| --- | --- | --- |
| `insert(id, entity)` | Add an entity with the specified key | Rejects if key already exists; does not overwrite old record |
| `insert(entity)` | Add an entity and let the template's ID mechanism assign an ID if needed | Inserts new entry; ID is assigned per generator configuration when applicable |
| `update(id, entity)` | Write entity at the specified key | Overwrites value if key exists; with Map adapter, `put` also creates an entry if key is absent |
| `update(entity)` | Update entity based on the ID inside the entity | Uses the entity's ID as key; with Map adapter, a missing key can still be created |

Insert example:

```java
Customer customer = new Customer(
        "customer-42",
        "An Nguyen",
        "an@example.com");

operations.insert(customer.getId(), customer);
```

`insert` is appropriate when the application wants to ensure the key is not yet in use. If the key already exists, Spring Data KeyValue reports a duplicate key error instead of silently replacing the value.

Update example:

```java
Customer customer = operations
        .findById("customer-42", Customer.class)
        .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

customer.setEmail("an.new@example.com");
operations.update(customer);
```

Here, the service reads the entity, updates a property, and writes the entity back with `update`. With the Map adapter, the write places the new value at the corresponding key.

## 3. Two Overloads of update

`KeyValueOperations` provides two ways to invoke update:

```java
operations.update(customer);
operations.update("customer-42", customer);
```

`update(customer)` extracts the ID from the entity via mapping metadata. Use this overload when the object already carries the correct ID and that ID is the identifier the service intends to update.

`update(id, customer)` accepts an explicit key. Ensure `id` matches the entity's business ID. Passing an `id` different from `customer.getId()` can write the data under the passed key while the internal ID property inside the object holds a different value. That mismatch makes subsequent reads, updates, or deletes unpredictable.

For both overloads, the ID and entity must be non-null. `update` is not where new entities are assigned generated IDs; if auto-generated IDs are needed, use the `insert(entity)` flow and inspect the assigned ID on the returned object.

## 4. What Happens When the Key Does Not Exist?

The method name `update` easily leads readers to assume the operation always requires an existing record. You must separate the template-layer contract from specific adapter behavior.

`KeyValueTemplate` delegates writes to `KeyValueAdapter`. With `MapKeyValueAdapter`, the adapter writes through a Map; the `put(id, item, keyspace)` API inserts the object at the given key. Under `Map.put` rules:

- If the key exists, the old value is replaced with the new value.
- If the key does not exist, a new entry is created.
- The return value of `Map.put` is the previous value; if the key did not exist, the result is `null`.

Thus, with the Map adapter, `update(id, entity)` behaves close to an *upsert*: replace if present, insert if absent. Do not generalize this behavior to all adapters. Another adapter may have its own implementation, and the application must check the documentation of the backend in use.

Example calling update directly with a new ID:

```java
Customer customer = new Customer(
        "customer-99",
        "Binh Tran",
        "binh@example.com");

operations.update("customer-99", customer);
```

With the Map adapter, this call can create key `customer-99` even if no record existed beforehand. If the business requirement is "fail if not found," do not call update directly without checking that condition.

## 5. Checking the Key Before Updating

The `findById` API returns `Optional`, so it can be used to distinguish whether a record exists:

```java
import java.util.Optional;
import org.springframework.stereotype.Service;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@Service
public class CustomerService {

    private final KeyValueOperations operations;

    public CustomerService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer updateEmail(String id, String newEmail) {
        Customer customer = operations.findById(id, Customer.class)
                .orElseThrow(() -> new CustomerNotFoundException(id));

        customer.setEmail(newEmail);
        return operations.update(customer);
    }
}
```

`CustomerNotFoundException` is an application-defined exception. This pattern clearly expresses the policy: only update when the service finds the entity. If the key does not exist, the service stops before calling `update`.

For APIs updating multiple fields, accept a command/DTO containing the mutable fields, load the current entity, apply the changes to that entity, and write it back:

```java
public Customer updateCustomer(String id, UpdateCustomerCommand command) {
    Customer customer = operations.findById(id, Customer.class)
            .orElseThrow(() -> new CustomerNotFoundException(id));

    customer.setFullName(command.fullName());
    customer.setEmail(command.email());

    return operations.update(customer);
}
```

`UpdateCustomerCommand` is an application input type. This example writes back the entire entity after modification. Do not construct a new entity populated with only a few fields and call `update` unless you intend for the remaining properties to be overwritten with `null` or default values.

## 6. Update Replaces the Value; It Is Not a Patch by Default

In the Map adapter, the value is the object stored at the key. When calling `update`, the adapter writes the passed object. Therefore, distinguish between:

- **Replacing the entity:** constructing or loading a complete object and writing that object at the key.
- **Partial patch:** modifying only selected properties while keeping the remaining properties intact.

`KeyValueOperations.update` should not be understood as a command that automatically merges each field with the old value. To perform a partial update, the clear approach is to read the current entity, update the exact fields, and call update with the complete entity.

Example of what to avoid for a single-email update:

```java
Customer partial = new Customer("customer-42", null, "new@example.com");
operations.update(partial);
```

If this object replaces the old value, `fullName` can be overwritten with `null`. Instead, read the existing object and change only the email:

```java
Customer current = operations.findById("customer-42", Customer.class)
        .orElseThrow(() -> new CustomerNotFoundException("customer-42"));

current.setEmail("new@example.com");
operations.update(current);
```

Some backends provide dedicated partial-update APIs. Use those APIs when selective field updates are needed and the backend supports them; do not infer patch semantics from the generic `update` method.

## 7. Handling Each Policy When a Key Is Not Found

Applications should choose behavior based on business requirements:

| Policy | Implementation | Use Case |
| --- | --- | --- |
| Report not found | `findById` then throw exception or return not-found result | APIs updating entities that must exist |
| Create if missing | Use `insert` when absent, `update` when present in a controlled flow | Business rules allowing create-or-update |
| Overwrite regardless of prior existence | Call `update` directly with Map adapter | Cache-like data or reconstructible state |
| Ignore if non-existent | Check beforehand and return an unchanged result | Best-effort operations or optional data synchronization |

Example service returning `Optional` so the caller decides:

```java
public Optional<Customer> tryUpdateEmail(String id, String email) {
    Optional<Customer> existing = operations.findById(id, Customer.class);

    if (existing.isEmpty()) {
        return Optional.empty();
    }

    Customer customer = existing.get();
    customer.setEmail(email);
    return Optional.of(operations.update(customer));
}
```

In a REST API, a controller can translate `Optional.empty()` into HTTP 404. For internal commands, the service can use a business exception or an `UpdateResult`-style outcome to clearly describe the state.

## 8. Distinguishing Non-Existent Keys from Invalid IDs

These two cases are distinct:

- **Invalid ID:** the ID is `null`, blank, or fails the application's format rules. Reject it before accessing the store.
- **Valid but non-existent ID:** the ID is properly formatted, but `findById` returns `Optional.empty()`.

Input validation example:

```java
private void validateId(String id) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("Customer ID is required");
    }
}
```

Do not use a blank or null ID to represent "not found." `KeyValueOperations` requires non-null IDs for key-based operations. Specific ID formats such as UUIDs, business codes, or prefixed strings must be validated at the service layer.

## 9. Concurrency Issues in Check-Then-Update

The following snippet expresses the policy logically:

```java
if (operations.findById(id, Customer.class).isEmpty()) {
    throw new CustomerNotFoundException(id);
}

operations.update(id, customer);
```

However, these are two separate operations. Another thread could delete the key after `findById` and before `update` executes. With the Map adapter, `update` could recreate the entry that was just deleted. This is a race condition between the check step and the write step.

`ConcurrentHashMap` protects Map-structure operations under its contract, but it does not turn a "read-then-write" sequence into an atomic operation. If business rules require guaranteeing the key still exists at write time, you need synchronization spanning the entire workflow or an adapter/backend offering conditional/atomic operations.

A `synchronized` lock inside a service only coordinates threads sharing the same monitor within a single JVM. It does not protect data when multiple application instances, separate processes, or other clients access the backend concurrently. In multi-instance systems, use atomic primitives, transactions, or backend-supported locking; do not rely on a pre-check as a distributed guarantee.

## 10. Error Handling and Service Responses

Possible outcomes should be represented clearly:

- Successful update: return the updated entity or response DTO.
- Not found: return a domain error or `Optional.empty()`.
- Invalid ID: return a validation error.
- Duplicate key on insert: translate the duplicate error into an appropriate response, such as HTTP 409.
- Adapter failure: translate into an infrastructure error, log with context, and apply a retry policy only when the operation is safe.

Controller example mapping not-found errors to HTTP 404:

```java
@PutMapping("/{id}/email")
public ResponseEntity<CustomerResponse> updateEmail(
        @PathVariable String id,
        @RequestBody UpdateEmailRequest request) {

    Customer updated = customerService.updateEmail(id, request.email());
    return ResponseEntity.ok(CustomerResponse.from(updated));
}
```

`CustomerNotFoundException` can be handled centrally with `@ControllerAdvice`. This organization keeps business rules in the service while controllers focus on HTTP concerns.

## 11. Testing Behavior with Present and Missing Keys

Tests should verify both branches:

1. When the key already exists, `update` replaces the value and the subsequent read returns the new data.
2. When the key does not exist, Map adapter behavior is verified to create an entry when calling `update` directly.
3. A service enforcing a strict update policy must return not-found before writing if the entity is missing.
4. `insert` with an existing key must report a duplicate instead of overwriting.
5. When updating a single field, other fields remain intact because the service modifies the existing entity.

Test example for the Map adapter and Spring-configured template:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class CustomerUpdateTest {

    @Autowired
    private KeyValueOperations operations;

    @Test
    void updateCreatesEntryWhenMapKeyDoesNotExist() {
        Customer customer = new Customer(
                "customer-99", "Binh Tran", "binh@example.com");

        operations.update(customer);

        assertThat(operations.findById("customer-99", Customer.class))
                .contains(customer);
    }
}
```

This test illustrates Map adapter behavior. In a real test suite, use isolated IDs, clean up data between tests, and confirm the configuration actually uses `MapKeyValueAdapter`. Do not use this result to claim that another adapter exhibits the same behavior.

## 12. Operation Selection Workflow

When building services, you can apply the following flow:

```mermaid
flowchart TD
    A[Receive entity and ID] --> B{Valid ID?}
    B -->|No| C[Reject validation]
    B -->|Yes| D{Intent is create?}
    D -->|Yes| E[insert]
    E --> F{Key exists?}
    F -->|Yes| G[Handle duplicate]
    F -->|No| H[Complete creation]
    D -->|No, update| I[findById]
    I --> J{Entity found?}
    J -->|No| K[Not found or create policy]
    J -->|Yes| L[Modify existing entity]
    L --> M[update]
    M --> N[Return updated entity]
```

The diagram illustrates a common strict-update policy. If business logic calls for upsert, state that clearly in the service method name, such as `saveOrUpdate`, so callers understand that a non-existent key will create a new record.

## Conclusion

`insert` and `update` express two distinct intents: adding new data and writing changes. Spring Data KeyValue's `insert` checks for duplicate keys and fails; `update` forwards the object to the adapter for writing. With the Map adapter, writing relies on `Map.put`, so a non-existent key is created anew. This is why you should not rely on the name `update` to assume the operation only modifies existing records.

If business logic requires strict updates, look up the entity with `findById`, handle `Optional.empty()`, modify the existing object, and then call `update`. This check still leaves a race window between read and write; when correctness depends on the key not changing concurrently, use an atomic/transaction/locking mechanism appropriate to the adapter and deployment scope. With other backends, always verify adapter semantics before relying on missing-key behavior.

## References

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
