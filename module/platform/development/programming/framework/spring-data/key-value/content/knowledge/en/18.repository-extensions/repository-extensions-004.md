# Reusing Common Behavior with Base Interfaces and @NoRepositoryBean

When a Spring Data KeyValue application has multiple repositories, common operations such as finding a required entity, validating data before deletion, or standardizing ID handling are often repeated. You can consolidate shared contracts and behavior into a **base repository interface** for concrete repositories to extend.

The `@NoRepositoryBean` annotation tells Spring Data that the base interface is only a foundation for inheritance, not a concrete repository that needs its own proxy. As a result, `BaseKeyValueRepository<T, ID>` can retain generic types `T` and `ID`, while `CustomerRepository` or `OrderRepository` supplies the actual entity and ID types.

With Spring Data KeyValue, the base interface should extend `KeyValueRepository<T, ID>` to preserve the module's abstraction. Simple behavior can be implemented with default methods. Behavior requiring specialized queries or adapter dependencies can be extracted into a repository fragment or a custom base implementation according to the extension points supported by the repository factory.

## 1. Why Do We Need a Base Repository Interface?

Suppose an application has CustomerRepository, OrderRepository, and ProductRepository. Each repository needs a method to fetch an entity by ID and throw a business exception if it is not found.

If every service writes this itself:

```java
Customer customer = customerRepository.findById(id)
        .orElseThrow(() -> new EntityNotFoundException(id));
```

```java
Order order = orderRepository.findById(id)
        .orElseThrow(() -> new EntityNotFoundException(id));
```

then the handling rule is duplicated. Whenever you want to change the exception, logging, or message convention, you must edit many places.

You can create a generic base interface containing this behavior once. Concrete repositories extend it and receive the proper entity and ID types.

| Component | Responsibility |
|---|---|
| `KeyValueRepository<T, ID>` | Spring Data KeyValue's standard repository contract |
| `BaseKeyValueRepository<T, ID>` | Shared application contract and default behavior |
| `@NoRepositoryBean` | Prevents Spring Data from creating a repository proxy directly for the base interface |
| `CustomerRepository` | Concrete repository with `Customer` and `String` |
| Repository fragment | Adds specialized or complex behavior for a group of repositories |
| Custom repository base class | Replaces the base implementation if the repository factory supports that configuration |

The inheritance flow can be visualized as follows:

```mermaid
flowchart TD
    A[BaseKeyValueRepository<T, ID>]
    B[CustomerRepository]
    C[Customer entity, String ID]
    D[Spring Data repository proxy]
    A --> B --> C --> D
```

## 2. @NoRepositoryBean Prevents Creating a Repository for Intermediate Interfaces

A generic repository interface usually does not yet specify concrete entity and ID types:

```java
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {
}
```

If Spring Data treated this interface as a concrete repository, it would not have enough information to create a repository proxy with a fixed domain type. `@NoRepositoryBean` marks that interface as an intermediate layer for other repositories to extend.

The annotation belongs to the package:

```java
import org.springframework.data.repository.NoRepositoryBean;
```

Complete example:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {
}
```

`@NoRepositoryBean` does not disable repository scanning for the entire package and does not stop child repositories from working. It only states that the annotated interface itself is not a repository bean to instantiate.

Concrete repositories are still discovered when they reside in the configured scan package and extend the base interface.

## 3. Creating Default Methods to Reuse Common Behavior

Spring Data repositories can use Java interface default methods. This is a straightforward way to add shared behavior without writing a separate implementation class.

Example defining an application exception:

```java
public class EntityNotFoundException extends RuntimeException {

    public EntityNotFoundException(String id) {
        super("Entity not found: " + id);
    }
}
```

The base interface provides a method to retrieve a required entity:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {

    default T getRequiredById(ID id) {
        return findById(id).orElseThrow(
                () -> new EntityNotFoundException(String.valueOf(id))
        );
    }
}
```

The `findById(ID)` method is inherited from the repository contract and returns `Optional<T>`. The default method turns an empty result into a consistent business exception.

Advantages of this approach:

- Define the behavior only once.
- No need to repeat implementations per entity.
- Preserves the generic types of the entity and ID.
- Reusable across multiple concrete repositories.
- Does not directly access the adapter or storage internals.

Default methods fit simple orchestration logic built on existing repository methods. If the logic needs specialized queries, transactions, multiple dependencies, or low-level adapter operations, move it to a fragment or dedicated implementation.

## 4. Concrete Repositories Extending the Base Interface

Suppose the Customer entity is mapped to the customers keyspace and uses a String ID:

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

The concrete repository only needs to declare the types:

```java
public interface CustomerRepository
        extends BaseKeyValueRepository<Customer, String> {
}
```

For Order using a UUID ID:

```java
import java.util.UUID;

public interface OrderRepository
        extends BaseKeyValueRepository<Order, UUID> {
}
```

Spring Data infers the domain type and ID type from the concrete repository. The base interface does not need a separate proxy created for `T` and `ID`.

Ensure the ID type in the generic parameter matches the property annotated with `@Id` on the entity. The keyspace is entity metadata; the base interface does not need to redeclare the keyspace for each repository.

## 5. Enabling Map Repositories and Using Inherited Repositories

For a learning application using the Map adapter, you can enable Map repositories:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.keyvalue.repository"
)
public class KeyValueRepositoryConfiguration {
}
```

The scan package must include CustomerRepository, OrderRepository, and other concrete repositories. There is no need to register a repository interface for BaseKeyValueRepository; the `@NoRepositoryBean` annotation already marks it as a base interface.

Services can use the shared method:

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer getRequired(String id) {
        return repository.getRequiredById(id);
    }
}
```

The service does not need to repeat Optional and exception handling. The shared rule lives in one place, and every inheriting repository uses the same behavior.

This example uses Map repositories. If switching to another backend, use the appropriate integration module or repository infrastructure. The base interface can still be reused if the backend provides a compatible contract, though the adapter and querying capabilities still depend on the specific store.

## 6. When to Use Default Methods, Fragments, or Custom Base Classes?

Not all shared behavior belongs in a default method. Choose the extension point based on complexity.

| Extension approach | Best suited when | Characteristics |
|---|---|---|
| Default method in base interface | Short logic using existing repository methods | No implementation class needed |
| Repository fragment | Additional behavior has dependencies or specialized logic | Has an interface and implementation composed into the repository |
| Custom repository base class | You want to change the base implementation for many repositories | Depends on the module's factory and configuration |
| Shared service | Logic is business-level, not data access responsibility | Repository keeps storage API, service orchestrates business logic |

Practical guidelines:

- Use a default method for shared helpers like getRequiredById.
- Use a fragment for specialized searches or operations requiring KeyValueOperations.
- Use a custom base class when you need to change base behavior across many repositories and the module supports configuring it.
- Use a service when behavior coordinates multiple repositories or contains business rules.

Avoid putting all logic into a single generic base interface. An overly large base interface forces simple repositories to carry many unnecessary methods.

## 7. Adding Specialized Behavior with Repository Fragments

Repository fragments allow composing multiple interfaces and implementations into a concrete repository. This fits when a group of repositories needs extended behavior outside the standard CRUD contract.

For example, Customer needs a specialized lookup operation:

```java
import java.util.List;

public interface CustomerRepositoryExtras {

    List<Customer> findCustomersForReview();
}
```

Fragment implementation:

```java
import java.util.List;

public class CustomerRepositoryExtrasImpl
        implements CustomerRepositoryExtras {

    private final CustomerReviewService reviewService;

    public CustomerRepositoryExtrasImpl(
            CustomerReviewService reviewService) {
        this.reviewService = reviewService;
    }

    @Override
    public List<Customer> findCustomersForReview() {
        return reviewService.findCustomersForReview();
    }
}
```

The repository combines the base interface and the fragment:

```java
public interface CustomerRepository
        extends BaseKeyValueRepository<Customer, String>,
                CustomerRepositoryExtras {
}
```

Spring Data composition wires the fragment implementation into the repository proxy according to naming conventions and discovery configuration. With the common default postfix `Impl`, the implementation of `CustomerRepositoryExtras` is named `CustomerRepositoryExtrasImpl`. If the project customizes the repository implementation postfix or package scanning, make sure the fragment is discovered properly.

This example delegates the lookup to CustomerReviewService to illustrate composition. In real applications, the fragment can inject KeyValueOperations or a dedicated query service to execute queries. Do not assume that query syntax or indexing capabilities are identical across adapters.

## 8. Reusing Default Methods Across Multiple ID Types

A generic base interface avoids tying behavior to a specific ID type:

```java
@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {

    default T getRequiredById(ID id) {
        if (id == null) {
            throw new IllegalArgumentException("ID must not be null");
        }

        return findById(id).orElseThrow(
                () -> new EntityNotFoundException(String.valueOf(id))
        );
    }
}
```

The same method works with:

- CustomerRepository using String.
- OrderRepository using UUID.
- ProductRepository using Long.

The base interface does not need to convert the ID to a String to query. Converting the ID to a physical key representation is the responsibility of the corresponding mapping/adapter/backend.

However, a generic ID does not mean every Java type is supported by every backend. When using a backend other than Map, verify ID serialization and conversion support.

## 9. Do Not Put @NoRepositoryBean on Concrete Repositories

Annotate only intermediate interfaces that are not concrete repositories. Correct example:

```java
@NoRepositoryBean
public interface BaseKeyValueRepository<T, ID>
        extends KeyValueRepository<T, ID> {
}

public interface CustomerRepository
        extends BaseKeyValueRepository<Customer, String> {
}
```

Do not annotate CustomerRepository with `@NoRepositoryBean` if you want Spring Data to create a repository bean for it. If misannotated, Spring Data skips creating a proxy for that repository; when injecting CustomerRepository, the application may fail to find the bean.

If there are multiple inheritance levels, every intermediate interface that is not a concrete repository should be annotated appropriately. Only the final level that specifies the domain type and ID is instantiated as a repository.

## 10. Common Pitfalls

| Symptom | Cause | Solution |
|---|---|---|
| Spring tries to create a repository for generic type T | Missing @NoRepositoryBean on base interface | Annotate the intermediate interface |
| Cannot inject CustomerRepository | Concrete repository annotated with @NoRepositoryBean or outside scan package | Remove the annotation from the concrete repository and check basePackages |
| ID type mismatch | Generic ID does not match @Id property | Align the entity and repository ID types |
| Default method does not run as expected | Method is not default or collides with a query method declaration | Check the signature and implementation |
| Fragment is not discovered | Wrong implementation name, package, or postfix | Check fragment discovery rules |
| Missing bean dependency in fragment | Implementation requires a service that is not registered | Register the bean and check constructor injection |
| Base interface has too many methods | Unrelated behaviors mixed into one abstraction | Split fragments or services by responsibility |
| Using a JPA repository for KeyValue | Wrong repository module chosen | Extend KeyValueRepository |
| Thinking @NoRepositoryBean enables the Map adapter | Confusing marker annotation with storage configuration | Enable repository infrastructure with appropriate configuration |

## 11. Testing the Base Interface and Concrete Repositories

Two layers should be tested separately:

1. Default methods enforce the shared rules properly.
2. Concrete repositories get created as Spring beans and inherited methods can be invoked.

Example testing default behavior:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class BaseKeyValueRepositoryBehaviorTest {

    @Test
    void returnsEntityWhenIdExists() {
        CustomerRepository repository =
                mock(CustomerRepository.class, CALLS_REAL_METHODS);

        Customer customer =
                new Customer("cus-001", "An", "an@example.com");

        when(repository.findById("cus-001"))
                .thenReturn(Optional.of(customer));

        assertEquals(customer, repository.getRequiredById("cus-001"));
    }

    @Test
    void throwsWhenIdDoesNotExist() {
        CustomerRepository repository =
                mock(CustomerRepository.class, CALLS_REAL_METHODS);

        when(repository.findById("missing"))
                .thenReturn(Optional.empty());

        assertThrows(
                EntityNotFoundException.class,
                () -> repository.getRequiredById("missing")
        );
    }
}
```

This is an illustrative example; the test requires static imports for Mockito's `mock` and matchers used. Because the default method calls repository methods through the instance, the mocking framework must support invoking default methods under the test configuration. You can use a repository integration test if you want to verify behavior on a real proxy.

Integration tests with Map repositories should verify:

- Spring creates the CustomerRepository bean.
- The repository successfully extends BaseKeyValueRepository.
- save() and findById() work.
- getRequiredById() returns the entity when the ID exists.
- getRequiredById() throws an exception when the ID does not exist.
- Another repository with a different ID type can also use the base interface.
- BaseKeyValueRepository is not created as a standalone repository bean.

Do not check only that the context starts up. A test invoking the inherited method directly confirms that composition and default behavior actually work.

## 12. Limitations and Notes with the Map Adapter

A base interface only reuses API and behavior at the repository layer. It does not alter the adapter's storage capabilities.

When using MapKeyValueAdapter:

- Data resides in JVM memory.
- Data is lost when the process terminates.
- Application instances do not automatically share the same Map.
- Having a base interface does not provide unique constraints or durable transactions.
- Retries, concurrency, and uniqueness still depend on the adapter and application design.

If a base method performs a find-then-save sequence, it does not automatically become an atomic operation. When you need to protect concurrent updates or create unique records, you must use primitives actually supported by the backend.

## 13. Workflow for Building a Base Repository

1. List behaviors genuinely used by multiple repositories.
2. Identify which behaviors can be written as default methods.
3. Create BaseKeyValueRepository<T, ID> extending KeyValueRepository<T, ID>.
4. Annotate the base interface with @NoRepositoryBean.
5. Give default methods clear names and keep a consistent exception contract.
6. Have concrete repositories extend the base interface and supply entity and ID types.
7. Enable the appropriate repository infrastructure, such as @EnableMapRepositories when using the Map adapter.
8. Extract behaviors needing dependencies or specialized queries into repository fragments.
9. Use a custom base class only when supported by the module's factory and with verified configuration.
10. Test default methods, repository proxies, package scanning, and multiple ID types.
11. Separately evaluate concurrency, transaction, and durability guarantees of the adapter/backend.

`@NoRepositoryBean` is an essential building block when creating a generic repository layer in Spring Data. It keeps the base interface in the role of an inheritance contract, while concrete repositories supply the domain type and ID type so Spring can build proxies. Combining default methods for simple behavior and repository fragments for complex extensions enables code reuse while keeping clear boundaries between repositories, business logic, and storage adapters.
