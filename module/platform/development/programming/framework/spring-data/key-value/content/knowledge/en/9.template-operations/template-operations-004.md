# Reading Objects with findById and Handling Empty Optionals

When reading an entity by ID in Spring Data KeyValue, the application needs to handle two outcomes with distinct meanings: finding the record or having no matching record. How the result is represented depends on the API being used:

- **KeyValueOperations / KeyValueTemplate:** the `findById(id, Entity.class)` method returns the entity if found; when no record exists, the result is `null`.
- **KeyValueRepository:** the `findById(id)` method inherits Spring Data's repository contract and returns `Optional<Entity>`. Not finding a record is represented by `Optional.empty()`.

This is an important distinction when writing services. If using the template, you can convert the nullable result into an `Optional` with `Optional.ofNullable()`. If using a repository, handle the returned `Optional` directly. In both cases, not finding a record is a valid outcome of a read operation; connection errors or query failures are normally reported via exceptions and should not be turned into an empty result.

## 1. Entity, Keyspace, and ID in Read Operations

Spring Data KeyValue maps an entity to a keyspace and identifies each entity by an ID. For example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

In this example, the keyspace is `customers` and the `id` property is the identifier. When calling `findById`, the API requires the ID along with the entity type. `Customer`'s mapping metadata allows Spring Data to resolve the corresponding keyspace; there is no need to pass the keyspace name in a standard `findById` call.

The repository can be declared as follows:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

The second generic parameter (`String`) must match the type of the property annotated with `@Id`. If the entity's ID is a `UUID` or `Long`, the ID type in the repository must be adjusted accordingly.

## 2. Reading with KeyValueOperations or KeyValueTemplate

KeyValueTemplate provides the template-level data access API. It can be accessed via the KeyValueOperations interface to reduce coupling to a specific implementation class.

Example instantiating the template with the Map adapter in a learning context:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.adapter.MapKeyValueAdapter;

KeyValueOperations operations =
        new KeyValueTemplate(new MapKeyValueAdapter());
```

In a real Spring application, register the template as a bean and inject it via constructor. The example above only illustrates the relationship between operations, template, and adapter; the Map adapter stores data in the process's memory.

Insert an entity before reading:

```java
Customer customer =
        new Customer("cus-001", "An", "an@example.com");

operations.insert(customer);
```

Read by ID:

```java
Customer found =
        operations.findById("cus-001", Customer.class);

if (found == null) {
    System.out.println("Customer not found");
} else {
    System.out.println(found.getName());
}
```

The key point to remember is that `KeyValueOperations.findById` returns the entity object or `null`. This API does not automatically wrap the result in an `Optional`. If there is no record with the given ID in the keyspace for that entity type, the result is `null`.

Do not invoke that method and immediately access properties without checking:

```java
// Unsafe if the ID does not exist:
String name = operations.findById(id, Customer.class).getName();
```

If the result is `null`, the snippet throws a `NullPointerException`. This error obscures the normal business scenario where the customer does not exist.

## 3. Converting Nullable Results to Optional

Optional represents a value that may be present or absent. When the underlying API returns `null`, use `Optional.ofNullable()` to convert it:

```java
import java.util.Optional;

Optional<Customer> customer =
        Optional.ofNullable(
                operations.findById(id, Customer.class)
        );
```

The result has two states:

| Result from template | Optional after conversion | Meaning |
|---|---|---|
| Non-null entity | Optional containing the entity | Record found |
| null | Optional.empty() | No matching record |

`Optional.of(value)` should only be used when you are certain `value` is non-null; if passed `null`, it throws `NullPointerException`. For a potentially null result from the template, `Optional.ofNullable(value)` is the right choice.

This operation can be encapsulated in a service:

```java
import java.util.Optional;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerLookupService {

    private final KeyValueOperations operations;

    public CustomerLookupService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Optional<Customer> findById(String id) {
        return Optional.ofNullable(
                operations.findById(id, Customer.class)
        );
    }
}
```

From the perspective of the controller or business layer calling the service, the result now has an explicit contract: a Customer may or may not be present. The caller does not need to know that the underlying template API uses `null` to represent absence.

## 4. Handling Optional.empty() According to Business Needs

Optional provides several ways to handle results without manual null checks. Choose the approach that matches the meaning of the not-found case.

### 4.1. Using ifPresent When an Action Only Runs If Found

```java
Optional<Customer> result = customerLookupService.findById(id);

result.ifPresent(customer ->
        auditService.recordCustomerRead(customer.getId())
);
```

If the Optional is empty, the lambda does not run. This is suitable for optional side actions, such as recording an event when an entity exists.

If both branches need handling, you can use `ifPresentOrElse()` on Java versions that support this API:

```java
result.ifPresentOrElse(
        customer -> logFound(customer),
        () -> logMissing(id)
);
```

### 4.2. Using orElse When a Ready Fallback Value Exists

```java
Customer customer = result.orElse(defaultCustomer);
```

If `result` contains an entity, that entity is returned; if empty, `defaultCustomer` is returned. The argument to `orElse` is evaluated before the method is called, even when the Optional already holds a value.

Do not use a default entity if business logic needs to clearly distinguish a non-existent customer. A fallback value can mask data errors.

### 4.3. Using orElseGet When a Fallback Value Should Be Created Lazily

```java
Customer customer = result.orElseGet(
        () -> createGuestCustomer()
);
```

The Supplier is only invoked when the Optional is empty. Thus, `orElseGet` is appropriate when creating the fallback value is expensive or only needs to occur in the absent branch.

However, creating a default entity when not found must be an intentional business rule. Do not auto-create a new record solely to avoid handling the non-existent case.

### 4.4. Using orElseThrow When the Record Must Exist

```java
Customer customer = result.orElseThrow(
        () -> new CustomerNotFoundException(id)
);
```

You can define a business exception:

```java
public class CustomerNotFoundException extends RuntimeException {

    public CustomerNotFoundException(String id) {
        super("Customer not found: " + id);
    }
}
```

This is appropriate when the service requires the entity to exist, such as updating information or processing a command referencing the customer. A controller can map this exception to HTTP 404 if the application exposes a REST API.

### 4.5. Using map to Transform the Entity into Another Result Type

```java
Optional<CustomerResponse> response =
        result.map(customer ->
                new CustomerResponse(
                        customer.getId(),
                        customer.getName()
                )
        );
```

If the Optional contains a Customer, `map` transforms the entity into a CustomerResponse. If the Optional is empty, the result remains `Optional.empty()`; the lambda does not execute.

This preserves presence/absence throughout the processing chain and avoids producing intermediate `null` values.

## 5. Repository's findById Already Returns Optional

If using `KeyValueRepository`, there is no need to wrap the result yourself with `Optional.ofNullable()`. The repository already defines `findById` following the `CrudRepository` contract:

```java
import java.util.Optional;

Optional<Customer> result =
        customerRepository.findById("cus-001");
```

Handling the missing record case:

```java
Customer customer = customerRepository.findById(id)
        .orElseThrow(() -> new CustomerNotFoundException(id));
```

Or returning Optional to the caller:

```java
public Optional<Customer> findCustomer(String id) {
    return customerRepository.findById(id);
}
```

Do not wrap an already-returned Optional inside another Optional:

```java
// Wrong type and unnecessary:
Optional<Optional<Customer>> nested =
        Optional.of(customerRepository.findById(id));
```

The snippet above creates a nested Optional and adds no benefit. Keep the `Optional<Customer>` returned by the repository as-is.

## 6. Comparing the Two Read-by-ID APIs

| Criterion | KeyValueOperations / KeyValueTemplate | KeyValueRepository |
|---|---|---|
| Invocation | findById(id, Customer.class) | findById(id) |
| Return type | Entity or null when absent | Optional<Entity> |
| Entity type required | Yes | No, type is known via generics |
| Absence handling | Null check or wrap with Optional.ofNullable | Optional.empty() |
| Abstraction level | Direct template/operations API | Entity-oriented repository |
| Best suited for | Data access layers needing template operations | Business services using repositories |

Do not conclude one API is safer merely because its return type differs. The repository represents absence with `Optional`; the template lets the application handle a nullable result. What matters is maintaining a clear contract at the service boundary and not ignoring the not-found case.

## 7. Not Found Is Different from a Data Read Error

A read operation can end in several ways. Distinguish among them:

| Scenario | Common Representation | Meaning |
|---|---|---|
| Record exists | Entity or populated Optional | Read succeeded |
| No record exists | null or Optional.empty() | Read succeeded but yielded no result |
| Backend disconnected | Exception from adapter/backend | Could not complete the read operation |
| Mapping or conversion error | Exception | Unable to convert stored data into entity |
| Invalid ID parameter | May be rejected or yield absent result, depending on adapter | Input validation required |

Do not catch every `RuntimeException` and return `Optional.empty()`. Doing so causes infrastructure failures to be mistaken for a non-existent customer, making incidents harder to detect.

Example of intentional handling:

```java
public Optional<Customer> findById(String id) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("Customer ID must not be blank");
    }

    return Optional.ofNullable(
            operations.findById(id, Customer.class)
    );
}
```

The snippet validates the input before calling the adapter. If the adapter raises an error while reading, the exception propagates so the application's error handler decides how to respond.

## 8. Keyspace Is Resolved from the Entity Type

The template call:

```java
operations.findById("cus-001", Customer.class);
```

does not take a separate keyspace parameter. `Customer`'s mapping metadata specifies the keyspace, for example via `@KeySpace("customers")`. When reading a different entity, pass the matching class:

```java
Customer customer =
        operations.findById("cus-001", Customer.class);

Order order =
        operations.findById("cus-001", Order.class);
```

Even with the same ID string, the two calls target the keyspace corresponding to each entity type. Passing the wrong entity type may cause Spring Data to look up the wrong data group or fail to find the record.

Therefore, do not reuse a single generic entity class across multiple data types just to share a `findById` call. Keep mapping metadata and keyspaces aligned with the domain model.

## 9. Reading Data in the Map Adapter and Lifecycle Limits

With `MapKeyValueAdapter`, records are held in a Map inside the JVM process. A successful `findById` operation only confirms that the data was present in the Map at the moment of the read.

There are several limits to keep in mind:

- Data disappears when the JVM process exits.
- Each application instance has its own Map space unless another sharing mechanism exists.
- An entity may be deleted or modified after the read completes.
- A populated Optional is not a lock holding the record; it only holds the result at read time.
- The Map adapter does not natively provide persistence, replication, or durable transactions.

Consequently, do not treat a `findById` result as a guarantee that the entity will still exist when another operation uses it. If the application requires consistent updates across concurrent writers, evaluate the adapter/backend capabilities and design operations accordingly.

## 10. Common Mistakes When Handling findById Results

| Mistake | Consequence | Fix |
|---|---|---|
| Calling getName() directly on template result | NullPointerException when not found | Check null or use Optional.ofNullable |
| Using Optional.of() for a nullable result | Throws NullPointerException as soon as entity is absent | Use Optional.ofNullable() |
| Wrapping an Optional returned by a repository | Creates nested Optional or wrong type | Use Optional<Entity> directly |
| Calling Optional.get() without checking | NoSuchElementException when Optional is empty | Use orElseThrow, ifPresent, map, or appropriate handling |
| Using orElse to construct an expensive object | Fallback value is still computed even when Optional has a value | Use orElseGet when lazy evaluation is needed |
| Turning every exception into Optional.empty() | Hides backend and mapping errors | Only represent missing records as empty |
| Passing the wrong class or ID type | Not found or conversion error | Use the exact entity class and ID type |
| Assuming Optional keeps the record alive forever | Data can be deleted after the read | Handle concurrent updates/deletes per backend capabilities |

## 11. Testing Both Found and Not-Found Cases

A read test should verify at least two cases: a stored ID and a non-existent ID.

Example testing a service wrapping template results:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class CustomerLookupServiceTest {

    @Test
    void returnsCustomerWhenIdExists() {
        Customer customer =
                new Customer("cus-001", "An", "an@example.com");
        operations.insert(customer);

        Optional<Customer> result =
                customerLookupService.findById("cus-001");

        assertTrue(result.isPresent());
        assertEquals("An", result.orElseThrow().getName());
    }

    @Test
    void returnsEmptyWhenIdDoesNotExist() {
        Optional<Customer> result =
                customerLookupService.findById("missing-id");

        assertTrue(result.isEmpty());
    }
}
```

This is an illustrative test body; the test fixture must initialize `operations` and the service with the same adapter, and use a fresh store or clear data between tests to avoid execution-order dependencies.

With a repository, you can check directly:

```java
assertTrue(customerRepository.findById("missing-id").isEmpty());
```

On Java versions prior to 11, negated `isPresent()` can be used instead of `isEmpty()`. Choose the API appropriate for the Java level the project compiles against.

Testing the not-found case is important because it confirms the service has a clear contract when the ID is wrong or data has been deleted. Only testing the success case misses common null errors when using the template.

## 12. Service Design Rules When Reading by ID

A service should explicitly decide how to represent the not-found case based on business requirements:

- Return `Optional<Entity>` if the calling layer is allowed to decide next steps.
- Throw a business exception if the entity is required to exist.
- Return a DTO or another result if the service needs to hide the entity structure.
- Do not return a default entity if doing so strips away the meaning of the not-found state.
- Do not catch infrastructure errors and pretend the data does not exist.

Example service using a repository:

```java
@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer getRequired(String id) {
        return repository.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }

    public Optional<Customer> findOptional(String id) {
        return repository.findById(id);
    }
}
```

The two methods express two different contracts. `getRequired()` requires the entity to exist; `findOptional()` lets the calling layer handle the missing-data case.

When using the template, the same contract can be preserved at the service layer by wrapping the result:

```java
public Optional<Customer> findOptional(String id) {
    return Optional.ofNullable(
            operations.findById(id, Customer.class)
    );
}
```

When the entire application adheres to a consistent contract, controllers, services, and upper business layers need to worry less about the null details of the template API.

## 13. Checklist Before Completing Read Operations

1. Is the ID type matched to the entity?
2. Is the right entity class passed so mapping resolves the keyspace?
3. If using the template, is the `null` result handled?
4. If an Optional is needed, is `Optional.ofNullable()` used on the template result?
5. If using a repository, is the returned Optional handled directly?
6. Is `Optional.empty()` distinguished from backend exceptions?
7. Is it clear whether business logic requires returning an Optional or throwing an exception?
8. Are both existing IDs and non-existent IDs tested?
9. Is the possibility of data changing after the read considered?
10. Is the data lifecycle of the adapter in use understood?

In Spring Data KeyValue, `findById` is the operation for reading by ID within an entity's keyspace. `KeyValueTemplate` returns the entity or `null`, whereas `KeyValueRepository` returns an `Optional`. By converting template results with `Optional.ofNullable` and handling `Optional` according to business contracts, the application avoids null errors, keeps the not-found state clear, and avoids masking genuine adapter or backend failures.
