# Injecting a Repository into the Service Layer with Constructor Injection

In a Spring Data KeyValue application, the service layer should depend on the **repository interface** to orchestrate business logic. Spring creates a repository proxy from the interface and injects that proxy into the service through its constructor. The service calls repository methods to read, save, find, or delete entities; the controller only receives requests and maps results to responses.

**Constructor injection** makes the service's required dependencies explicit, allows holding references in `final` fields, and makes it easy in unit tests to replace the repository with a mock. This structure keeps business logic from having to instantiate `KeyValueTemplate`, an adapter, or a repository implementation manually.

## Objectives

After this lesson, you will be able to:

- Explain the role of a repository in the service layer.
- Configure Spring to create a Map repository and a service component.
- Inject a repository through the constructor and keep dependencies immutable.
- Orchestrate CRUD operations and derived queries from a service.
- Handle `Optional`, input validation, and business exceptions.
- Keep controllers thin by delegating to the service.
- Write service unit tests by passing a mock repository through the constructor.
- Understand the limitations of `save`, transactions, and `MapKeyValueAdapter` during application integration.

## 1. Dependency Flow Across Layers

In a Spring Data KeyValue application, layers typically have the following responsibilities:

| Layer | Responsibility |
|---|---|
| Controller | Receives HTTP requests, validates input at the API level, and returns responses |
| Service | Orchestrates business logic, enforces rules, and coordinates operations |
| Repository | Provides the CRUD and query method contract for entities |
| KeyValueTemplate | Executes KeyValue operations according to entity metadata |
| KeyValueAdapter | Connects to a Map or another storage backend |

Call flow diagram:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["ProductController"]
    B --> C["ProductService"]
    C --> D["ProductRepository interface"]
    D --> E["Spring Data repository proxy"]
    E --> F["KeyValueTemplate"]
    F --> G["MapKeyValueAdapter"]
    G --> H["Map by keyspace"]
~~~

The service only needs to know the `ProductRepository` contract. Spring provides the implementation at runtime. When repository configuration changes, the service usually does not need to change as long as the interface the service uses remains the same.

## 2. Declaring the Entity and Repository

Example `Product` entity using an explicit keyspace:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String status;

    protected Product() {
    }

    public Product(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }
}
~~~

`@KeySpace("products")` specifies the storage region for `Product`; `@Id` identifies the key of each entity within that region.

The repository declares the operations needed by the service layer:

~~~java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByStatus(String status);
}
~~~

Spring Data provides the implementation via a repository proxy. You do not need to write a class implementing `ProductRepository` yourself for supported CRUD methods and derived queries.

## 3. Configuring the Repository and Service in Spring

For Map repositories, the configuration needs to enable repository scanning:

~~~java
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@ComponentScan(basePackageClasses = ProductService.class)
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
public class ApplicationConfiguration {
}
~~~

- `@ComponentScan` discovers `@Service` and other components in the package of `ProductService`.
- `@EnableMapRepositories` discovers repository interfaces in the package of `ProductRepository` and registers repository proxies.
- The Map repository infrastructure provides `KeyValueTemplate` along with a default `MapKeyValueAdapter` if the application does not configure another adapter or template.

In a Spring Boot application, this configuration can reside in a configuration class scanned by `@SpringBootApplication`. Set the scan packages to match the actual package structure; do not place repositories outside the scan scope and expect Spring to discover them automatically.

## 4. How Does Constructor Injection Work?

The service declares the repository as a required dependency:

~~~java
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }
}
~~~

When Spring creates `ProductService`:

1. Spring searches for a bean matching the `ProductRepository` type.
2. The repository infrastructure has already registered a proxy for this interface.
3. Spring passes the proxy into the `ProductService` constructor.
4. The service stores the proxy in a `final` field and uses it when handling requests.

For a class with only a single constructor, modern Spring automatically chooses that constructor for injection; there is no need to add `@Autowired`. If there are multiple constructors, you must specify which constructor Spring should use or redesign the class so that required dependencies are unambiguous.

### Why Use a final Field?

- The dependency is assigned as soon as the object is created.
- The service never exists in a state missing its repository.
- No setter is needed to change the dependency after initialization.
- Unit tests can instantiate the service directly via its constructor.
- The source code clearly shows which collaborators the service requires.

### Comparison with Field Injection

Avoid using:

~~~java
@Service
public class ProductService {

    @Autowired
    private ProductRepository products;
}
~~~

With field injection, dependencies are hidden inside the class body, and an object created with the default constructor may not be ready for use outside Spring. Unit tests would also have to use reflection or a Spring test context to inject the field.

Constructor injection exposes dependencies directly in the constructor signature and lets tests instantiate the service normally.

## 5. Writing a Service to Orchestrate Business Logic

The service should call the repository through its interface and keep business rules in one place.

Example command used to create a product:

~~~java
public record CreateProductCommand(String name) {
}
~~~

Exception when a product is not found:

~~~java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Product not found with ID: " + id);
    }
}
~~~

Service:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(CreateProductCommand command) {
        if (command == null
                || command.name() == null
                || command.name().isBlank()) {
            throw new IllegalArgumentException(
                "Product name must not be blank"
            );
        }

        String id = UUID.randomUUID().toString();
        Product product = new Product(id, command.name(), "ACTIVE");

        return products.save(product);
    }

    public Product getById(String id) {
        return products.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));
    }

    public List<Product> findByStatus(String status) {
        if (status == null || status.isBlank()) {
            throw new IllegalArgumentException(
                "Status must not be blank"
            );
        }

        return products.findByStatus(status);
    }

    public Product rename(String id, String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Product name must not be blank"
            );
        }

        Product current = getById(id);

        Product updated = new Product(
            current.getId(),
            newName,
            current.getStatus()
        );

        return products.save(updated);
    }

    public void delete(String id) {
        getById(id);
        products.deleteById(id);
    }
}
~~~

The methods illustrate the responsibilities of the service:

- `create` validates the command, generates an ID, and constructs the entity.
- `getById` converts `Optional` into a result or a business exception.
- `findByStatus` validates the input and then calls the derived query.
- `rename` loads the current entity, creates an object with the new name, and saves it.
- `delete` verifies that the entity exists before deleting it.

Creating a new object during `rename` helps avoid mutating a mutable object directly while the Map adapter may still hold a reference to it. For entities with mutable collections or nested objects, copy those parts according to the appropriate domain rules.

## 6. Distinguishing the Roles of save and insert

The service layer typically calls `repository.save(entity)` for saving according to the repository contract. Do not treat `save` as an alias for `KeyValueOperations.insert`.

In a KeyValue repository, the implementation uses metadata and the `isNew` strategy to decide whether an entity is considered new, and then selects the corresponding save operation. This is not a query to the adapter to verify whether the key already exists. For an entity assigned an ID before calling `save`, an identification strategy based on a null ID may treat the entity as already existing and take the update branch. With the Map adapter, the update operation is based on `Map.put`; a non-existent key can still be newly created. Therefore, `save` does not guarantee insert-only or update-only behavior.

If the business requirement demands **insert-only and rejecting duplicate IDs**, use the appropriate insert operation and handle `DuplicateKeyException`. If the business requirement demands **updating only an existing entity**, the service must verify existence and understand the concurrency limitations of the adapter. Checking `existsById` and then writing is not an atomic operation if multiple requests run concurrently.

## 7. Handling Optional and Business Errors

`CrudRepository.findById` returns `Optional<T>`. The service decides how to interpret the result:

~~~java
public Product getById(String id) {
    return products.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
}
~~~

This approach centralizes the "product not found" rule in the service. The controller does not need to inspect `Optional` itself or call the repository directly.

Input validation errors can be represented by `IllegalArgumentException` or a dedicated business exception. Do not catch every `RuntimeException` and convert it into the same result. Preserve the root error cause so the web layer or a shared error handler can map it accurately.

Example of mapping not-found errors in the web layer:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<String> handleNotFound(
            ProductNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(exception.getMessage());
    }
}
~~~

The service does not need to depend on HTTP status codes. It throws business-oriented exceptions; the controller advice is responsible for translating those exceptions into HTTP responses.

## 8. Keeping Controllers Thin

The controller receives requests, converts data into commands, and calls the service:

~~~java
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService products;

    public ProductController(ProductService products) {
        this.products = products;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Product create(@RequestBody CreateProductRequest request) {
        return products.create(
            new CreateProductCommand(request.name())
        );
    }

    @GetMapping("/{id}")
    public Product getById(@PathVariable String id) {
        return products.getById(id);
    }

    @GetMapping
    public List<Product> findByStatus(@RequestParam String status) {
        return products.findByStatus(status);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable String id) {
        products.delete(id);
    }
}
~~~

Request DTO:

~~~java
public record CreateProductRequest(String name) {
}
~~~

The controller does not call `ProductRepository` or `KeyValueTemplate` directly. That keeps business logic inside the service and allows the HTTP layer to change without affecting data access.

In a real-world application, you can use a response DTO instead of returning the entity directly to control what data the API exposes.

## 9. Unit Testing the Service with Constructor Injection

Because `ProductService` receives `ProductRepository` through its constructor, unit tests can create the service with a mock repository without starting a Spring Context:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductServiceTest {

    @Mock
    private ProductRepository products;

    private ProductService service;

    @BeforeEach
    void setUp() {
        service = new ProductService(products);
    }

    @Test
    void returnsProductFoundById() {
        Product product =
            new Product("P-100", "Keyboard", "ACTIVE");

        when(products.findById("P-100"))
            .thenReturn(Optional.of(product));

        Product result = service.getById("P-100");

        assertEquals("P-100", result.getId());
        assertEquals("Keyboard", result.getName());
        verify(products).findById("P-100");
    }
}
~~~

This test verifies service logic and interactions with the repository contract. It does not test the repository proxy, `KeyValueTemplate`, or `MapKeyValueAdapter`. Those components require separate integration tests with a Spring Context and a real adapter.

You can add a test for the not-found case:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

@Test
void throwsNotFoundWhenProductDoesNotExist() {
    when(products.findById("P-404")).thenReturn(Optional.empty());

    assertThrows(
        ProductNotFoundException.class,
        () -> service.getById("P-404")
    );
}
~~~

Unit tests should verify business outcomes and the necessary repository calls rather than testing Spring's internal details.

## 10. Testing Wiring with a Spring Context

A small integration test can confirm that Spring creates both the service and the repository:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(ApplicationConfiguration.class)
class ProductServiceWiringTest {

    @Autowired
    private ProductService service;

    @Autowired
    private ProductRepository repository;

    @Test
    void injectsRepositoryIntoService() {
        assertNotNull(service);
        assertNotNull(repository);
    }
}
~~~

This test verifies bean wiring in the context. To verify storage behavior, add a test that performs operations through the service and reads the entity back from the repository. When using `MapKeyValueAdapter`, the data still lives only in the memory of the running context.

## 11. Transactions and Business Boundaries

A service may coordinate multiple repository operations. With storage that supports transactions, `@Transactional` can be used to define transaction boundaries:

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void performBusinessOperation() {
    // Read and write through the repository
}
~~~

However, the annotation does not automatically enable transaction support for every adapter. `MapKeyValueAdapter` holds data in memory and does not automatically provide transaction rollback just because the service is annotated with `@Transactional`. If a business operation requires atomicity across multiple operations, verify the transaction manager and the capabilities of the actual storage backend.

Similarly, calling two repository methods inside the same service does not implicitly make those two operations a single atomic transaction. That contract must be supported by the backend and the transaction infrastructure.

## 12. Common Pitfalls

**Injecting the repository via a field.** Dependencies are hidden and tests struggle to instantiate the service directly. Use constructor injection with a `final` field.

**Having the service instantiate the repository or adapter itself.** Do not call `new ProductRepositoryImpl()` or instantiate `MapKeyValueAdapter` inside the service. Let Spring manage beans and inject them through the constructor.

**Putting business logic in the controller.** Move validation rules and orchestration to the service; the controller should only translate requests and responses.

**Depending on a concrete implementation in the service.** Depending on the `ProductRepository` interface keeps the service decoupled from a specific proxy or adapter class.

**Confusing save with insert-only.** Repository `save` may choose update based on `isNew`; the Map adapter may create an entry when updating a missing key. Use the appropriate API for strict creation requirements.

**Treating existsById followed by save as atomic.** Concurrent requests can change data between the two steps. Use an appropriate atomic mechanism if the business logic requires it.

**Using @Transactional without checking the adapter.** The annotation only has an effect when the transaction infrastructure and participating resources support it.

**Expecting unit tests to verify the Map adapter.** A mock repository only tests the service. Use integration tests with a Spring Context to verify repository wiring and the real adapter.

**Putting HTTP status codes into the service.** The service should throw business exceptions; controller advice translates those errors into HTTP responses.

## 13. Self-Check

1. Why should the service layer depend on the `ProductRepository` interface?
2. How does constructor injection make a service's dependencies explicit?
3. Why is a `final` field appropriate for a required dependency?
4. At what stage does Spring create the repository proxy and inject it into `ProductService`?
5. Why should the controller call the service instead of calling the repository directly?
6. What return type does `findById` have, and how does the service handle it?
7. Why is `repository.save` not synonymous with insert-only?
8. What can a unit test using a mock repository verify, and what can it not verify?
9. Why does `@Transactional` not automatically guarantee rollback with `MapKeyValueAdapter`?

**Suggested answers:** the service depends on a stable contract; the constructor exposes required dependencies and allows direct instantiation in tests; `final` prevents changing the reference after creation; Spring injects dependencies during bean instantiation; the controller handles the HTTP role; `findById` returns `Optional`; `save` relies on `isNew` and adapter semantics; mocks test service logic but not the repository proxy/adapter; the Map adapter does not automatically participate in transaction rollback.

## Conclusion

Injecting a repository into the service layer via constructor injection separates business logic from storage details. `ProductService` depends on the `ProductRepository` interface through its constructor, holds the dependency in a `final` field, and orchestrates CRUD/query operations according to business rules. Spring manages the repository proxy together with `MapKeyValueAdapter`, while the controller only calls the service to handle requests. Test the service with a mock repository, test wiring with a Spring Context, and verify transaction/insert semantics against your actual adapter.
