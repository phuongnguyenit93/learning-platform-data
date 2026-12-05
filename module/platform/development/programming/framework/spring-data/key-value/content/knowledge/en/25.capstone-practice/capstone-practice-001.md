# Building an In-Memory Product Catalog Using a Map Repository

This capstone practice builds a small **Product Catalog** using Spring Data KeyValue and a Map repository. The application manages products by ID, categorizes them by category, searches for active products, sorts and paginates the list, and provides a REST API to create, read, update, and delete products.

The capstone combines the parts learned in the **SPRING_DATA_KEY_VALUE** module: entities and keyspaces, `MapKeyValueAdapter` configuration, `KeyValueTemplate`, repositories, query methods, sorting/pagination, validation, exception handling, testing, and the limits of in-memory data. The goal is to complete a working application, clearly understand the flow from an HTTP request to the Map adapter, and know what needs to change if moving to a durable backend later.

## 1. Context and Problem Requirements

A small store needs a product catalog for internal demos. The application runs as a single instance in the practice environment; data can be recreated after a restart. Each product has an ID, name, category, price, stock quantity, and active status.

### Functional Requirements

| Code | Feature | Expected Result |
|---|---|---|
| F01 | Create product | Generate a new ID and save the product to the `products` keyspace |
| F02 | Read by ID | Return the product if it exists; report not found if absent |
| F03 | List products | Support sorting and pagination |
| F04 | Search by category and status | Return only products matching both conditions |
| F05 | Update product | Update only an existing product |
| F06 | Delete product | Delete by ID and respond clearly if the ID does not exist |
| F07 | Validate data | Name/category required, price and stock non-negative |
| F08 | API error handling | Convert business errors into consistent HTTP statuses and payloads |

### Technical Constraints

- Use Spring Data KeyValue with a Map repository.
- The `Product` entity is stored in the `products` keyspace.
- The ID is a `String` generated using a UUID.
- The repository extends `KeyValueRepository<Product, String>`.
- Do not use JPA, JDBC, or an external database for primary storage.
- Use repository integration tests to verify queries directly against the Map adapter.
- Accept data loss when the JVM exits; this is a deliberate constraint chosen for the capstone.

## 2. Application Architecture

```mermaid
flowchart TD
    A[HTTP Client] --> B[ProductController]
    B --> C[Bean Validation]
    C --> D[ProductService]
    D --> E[ProductRepository]
    E --> F[Spring Data Repository Proxy]
    F --> G[KeyValueOperations / KeyValueTemplate]
    G --> H[MapKeyValueAdapter]
    H --> I[(In-memory Map: products)]
    D --> J[ProductNotFoundException]
    J --> K[GlobalExceptionHandler]
    K --> A
```

The controller receives requests and returns responses. The service orchestrates business logic. The repository provides CRUD and query methods. Spring Data creates a proxy for the repository; operations are routed through the KeyValue infrastructure to the Map adapter. The Map adapter holds entries in the process's memory.

## 3. Recommended Package Structure

```text
src/main/java/com/example/catalog/
├── ProductCatalogApplication.java
├── config/
│   └── KeyValueConfiguration.java
└── product/
    ├── domain/
    │   └── Product.java
    ├── repository/
    │   └── ProductRepository.java
    ├── service/
    │   ├── ProductService.java
    │   └── ProductNotFoundException.java
    └── web/
        ├── ProductController.java
        ├── CreateProductRequest.java
        ├── UpdateProductRequest.java
        ├── ProductResponse.java
        ├── ApiError.java
        └── GlobalExceptionHandler.java

src/test/java/com/example/catalog/
└── product/
    ├── ProductRepositoryTests.java
    └── ProductServiceTests.java
```

You can adjust the packages according to project conventions, but `basePackages` of `@EnableMapRepositories` must point to the exact package containing the repository interface.

## 4. Project Setup and Dependencies

Create a Spring Boot project with a Java version compatible with the Spring Boot version being used. Add Web, Validation, Spring Data KeyValue, and Spring Data Map. Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-map</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Use Spring Boot dependency management or a compatible Spring Data release train to manage versions; do not manually mix Spring Data versions from different release trains. Artifact names and package imports must match the chosen version. Do not add `spring-boot-starter-data-jpa` because this capstone does not use JPA.

Bootstrap class:

```java
@SpringBootApplication
public class ProductCatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(ProductCatalogApplication.class, args);
    }
}
```

## 5. Configuring MapKeyValueAdapter and Repository Scanning

Create a `KeyValueTemplate` using `MapKeyValueAdapter`, then enable Map repositories for the repository package:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog.product.repository",
        keyValueTemplateRef = "keyValueTemplate"
)
public class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Common imports in Spring Data Map/KeyValue include:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;
```

If the package of `MapKeyValueAdapter` differs in your project's release train, use the corresponding class provided by the `spring-data-map` dependency. `@EnableMapRepositories` must point to the template bean with the exact matching name. Do not enable multiple repository configurations scanning the same package if they create duplicate repository beans.

## 6. Building the Product Entity

The entity uses `@KeySpace` to define the keyspace and `@Id` to mark the identifier key:

```java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private BigDecimal price;
    private int stock;
    private boolean active;

    protected Product() {
    }

    public Product(String id, String name, String category,
                   BigDecimal price, int stock, boolean active) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
        this.stock = stock;
        this.active = active;
    }

    public void updateDetails(String name, String category,
                              BigDecimal price, int stock,
                              boolean active) {
        this.name = name;
        this.category = category;
        this.price = price;
        this.stock = stock;
        this.active = active;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public String getCategory() { return category; }
    public BigDecimal getPrice() { return price; }
    public int getStock() { return stock; }
    public boolean isActive() { return active; }
}
```

Annotation imports:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;
```

`BigDecimal` is more suitable for monetary prices than `double` because it avoids binary floating-point rounding errors when representing decimal numbers. The ID is a `String` so it can store a UUID. The `products` keyspace separates products from entities belonging to other keyspaces.

## 7. Declaring ProductRepository

The repository extends `KeyValueRepository` to inherit CRUD operations and sorting/pagination provided by Spring Data:

```java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Iterable<Product> findByCategoryAndActive(
            String category, boolean active);

    Page<Product> findByCategoryAndActive(
            String category, boolean active, Pageable pageable);
}
```

Key imports:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.keyvalue.repository.KeyValueRepository;
```

Spring Data parses the name `findByCategoryAndActive` into equality conditions on both properties. The method returning `Page` accepts a `Pageable`, allowing callers to request pages and ordering. Query method capabilities, return types, and operators should be verified with integration tests against the exact configured Map adapter version.

## 8. Creating DTOs for the API

Do not accept entities directly in requests. DTOs restrict which fields clients are allowed to send and trigger Bean Validation.

`CreateProductRequest`:

```java
public record CreateProductRequest(
        @NotBlank @Size(max = 120) String name,
        @NotBlank @Size(max = 60) String category,
        @NotNull @DecimalMin("0.00") BigDecimal price,
        @Min(0) int stock,
        boolean active
) {
}
```

`UpdateProductRequest`:

```java
public record UpdateProductRequest(
        @NotBlank @Size(max = 120) String name,
        @NotBlank @Size(max = 60) String category,
        @NotNull @DecimalMin("0.00") BigDecimal price,
        @Min(0) int stock,
        boolean active
) {
}
```

`ProductResponse`:

```java
public record ProductResponse(
        String id,
        String name,
        String category,
        BigDecimal price,
        int stock,
        boolean active
) {
    public static ProductResponse from(Product product) {
        return new ProductResponse(
                product.getId(),
                product.getName(),
                product.getCategory(),
                product.getPrice(),
                product.getStock(),
                product.isActive()
        );
    }
}
```

Validation imports include `jakarta.validation.constraints.*`. If a project needs to distinguish an omitted `stock` from `stock = 0`, use `Integer` with `@NotNull` instead of `int`.

## 9. Creating Business Exceptions

When a client requests an ID that does not exist, the service throws a clear, meaningful exception:

```java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Product not found: " + id);
    }
}
```

Do not return `null` and leave the controller to guess. Exceptions allow a centralized handler to map errors to HTTP responses.

## 10. Building ProductService

The service orchestrates operations and enforces basic business rules. IDs are newly generated on creation; updates must look up the entity before saving.

```java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(CreateProductRequest request) {
        Product product = new Product(
                UUID.randomUUID().toString(),
                request.name().trim(),
                request.category().trim(),
                request.price(),
                request.stock(),
                request.active()
        );
        return repository.save(product);
    }

    public Product getRequired(String id) {
        return repository.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));
    }

    public Page<Product> list(Pageable pageable) {
        Pageable safePageable = normalizePageable(pageable);
        return repository.findAll(safePageable);
    }

    public Page<Product> search(
            String category, boolean active, Pageable pageable) {
        Pageable safePageable = normalizePageable(pageable);
        return repository.findByCategoryAndActive(
                category, active, safePageable);
    }

    public Product update(String id, UpdateProductRequest request) {
        Product current = getRequired(id);
        current.updateDetails(
                request.name().trim(),
                request.category().trim(),
                request.price(),
                request.stock(),
                request.active()
        );
        return repository.save(current);
    }

    public void delete(String id) {
        Product current = getRequired(id);
        repository.delete(current);
    }

    private Pageable normalizePageable(Pageable pageable) {
        int page = Math.max(pageable.getPageNumber(), 0);
        int size = Math.min(Math.max(pageable.getPageSize(), 1), 100);
        return PageRequest.of(page, size, pageable.getSort());
    }
}
```

Key imports include `Page`, `Pageable`, `PageRequest`, `UUID`, and `@Service`. `normalizePageable` caps the page size between 1 and 100 to prevent clients from requesting an excessively large page. In a real application, you should explicitly decide how to handle invalid page parameters rather than silently normalizing them if the API contract requires returning a 400 error.

Note: `existsById` followed by `save` is not an atomic unique-creation operation when multiple writers exist. The capstone generates a UUID to reduce the risk of ID collisions in the demo; this is neither a unique constraint nor a transaction. The Map adapter also does not provide coordination across multiple JVMs.

## 11. Building ProductController

The controller exposes the REST endpoints:

```java
@RestController
@RequestMapping("/api/products")
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<ProductResponse> create(
            @Valid @RequestBody CreateProductRequest request) {
        Product product = service.create(request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(ProductResponse.from(product));
    }

    @GetMapping("/{id}")
    public ProductResponse get(@PathVariable String id) {
        return ProductResponse.from(service.getRequired(id));
    }

    @GetMapping
    public Page<ProductResponse> list(
            @PageableDefault(size = 20, sort = "name") Pageable pageable) {
        return service.list(pageable).map(ProductResponse::from);
    }

    @GetMapping("/search")
    public Page<ProductResponse> search(
            @RequestParam String category,
            @RequestParam boolean active,
            @PageableDefault(size = 20, sort = "name") Pageable pageable) {
        return service.search(category, active, pageable)
                .map(ProductResponse::from);
    }

    @PutMapping("/{id}")
    public ProductResponse update(
            @PathVariable String id,
            @Valid @RequestBody UpdateProductRequest request) {
        return ProductResponse.from(service.update(id, request));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable String id) {
        service.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

Common Spring Web imports include `@RestController`, `@RequestMapping`, `@GetMapping`, `@PostMapping`, `@PutMapping`, `@DeleteMapping`, `@PathVariable`, `@RequestParam`, `@RequestBody`, `@Valid`, `@PageableDefault`, `ResponseEntity`, and `HttpStatus`.

Spring Data Web can parse `page`, `size`, and `sort` query parameters into a `Pageable` when the appropriate web dependency/configuration is enabled. Examples:

```text
GET /api/products?page=0&size=10&sort=price,desc
GET /api/products/search?category=books&active=true&page=0&size=5&sort=name,asc
```

The `/search` path must be declared so it is not shadowed by the `/{id}` route; in Spring MVC, static mappings usually take precedence, but this should be verified with a MockMvc integration test.

## 12. Centralized Error Handling

Create a simple error payload:

```java
public record ApiError(String code, String message) {
}
```

Handler:

```java
@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(
            ProductNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ApiError(
                        "PRODUCT_NOT_FOUND", exception.getMessage()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiError> handleValidation(
            MethodArgumentNotValidException exception) {
        return ResponseEntity.badRequest()
                .body(new ApiError(
                        "INVALID_PRODUCT",
                        "Invalid product data"));
    }
}
```

In production, you can return a list of field-level errors instead of a single generic message. Do not expose stack traces or internal adapter details to clients.

## 13. Loading Sample Data (Optional)

To test the API quickly, you can create a seeder enabled only under the local profile:

```java
@Component
@Profile("local")
public class ProductDataInitializer implements ApplicationRunner {

    private final ProductRepository repository;

    public ProductDataInitializer(ProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public void run(ApplicationArguments args) {
        seedIfMissing("seed-book-001", "Spring in Action", "books",
                new BigDecimal("39.90"), 12, true);
        seedIfMissing("seed-device-001", "Wireless Mouse", "accessories",
                new BigDecimal("24.50"), 30, true);
        seedIfMissing("seed-book-002", "Java Fundamentals", "books",
                new BigDecimal("29.00"), 0, false);
    }

    private void seedIfMissing(String id, String name, String category,
                               BigDecimal price, int stock, boolean active) {
        if (!repository.existsById(id)) {
            repository.save(new Product(
                    id, name, category, price, stock, active));
        }
    }
}
```

The seeder uses stable IDs and creates only missing entries. With a fresh Map adapter in a single JVM, data is normally recreated after a restart because the old Map is lost with the process. If replaced with a durable backend, the create-if-missing approach preserves existing records. When running multiple instances against a shared backend, `existsById` followed by `save` still has a race condition; an insert-if-absent operation or a coordinated migration job is required.

To enable the seeder, run with the `local` profile. Do not enable demo data in environments holding real business data.

## 14. Testing the Repository Against the Real Map Adapter

Repository integration tests verify that Spring Data parses and executes query methods, rather than only verifying that the service calls the right method.

```java
@SpringBootTest
class ProductRepositoryTests {

    @Autowired
    ProductRepository repository;

    @BeforeEach
    void setUp() {
        repository.deleteAll();
        repository.saveAll(List.of(
                new Product("p-01", "Keyboard", "accessories",
                        new BigDecimal("45.00"), 10, true),
                new Product("p-02", "Mouse", "accessories",
                        new BigDecimal("20.00"), 0, false),
                new Product("p-03", "Java Book", "books",
                        new BigDecimal("35.00"), 5, true)
        ));
    }

    @Test
    void findsActiveProductsInCategory() {
        Iterable<Product> result =
                repository.findByCategoryAndActive("accessories", true);

        List<String> ids = StreamSupport.stream(result.spliterator(), false)
                .map(Product::getId)
                .toList();

        assertEquals(List.of("p-01"), ids);
    }

    @Test
    void pagesProductsInRequestedOrder() {
        Pageable pageable = PageRequest.of(
                0, 2, Sort.by(Sort.Order.asc("price"), Sort.Order.asc("id")));

        Page<Product> page = repository.findAll(pageable);

        assertEquals(2, page.getContent().size());
        assertEquals("p-02", page.getContent().get(0).getId());
        assertTrue(page.hasNext());
    }
}
```

Tests need imports for JUnit, Spring Boot Test, `Page`, `Pageable`, `PageRequest`, `Sort`, `StreamSupport`, and collections. If `toList()` is not available in the project's Java version, use `collect(Collectors.toList())`.

Each test clears the keyspace before seeding fixtures. If the adapter or application context is shared across tests, data isolation is critical so results do not depend on execution order. If `findAll(Pageable)` or query methods have different semantics in the version in use, adapt the test to the actual API while keeping the same verification criteria.

## 15. Testing the Service and Validation

Service unit tests can use Mockito to verify not-found logic and ensure the repository is not called when input data is invalid. Example:

```java
@ExtendWith(MockitoExtension.class)
class ProductServiceTests {

    @Mock
    ProductRepository repository;

    @InjectMocks
    ProductService service;

    @Test
    void throwsNotFoundForUnknownId() {
        when(repository.findById("missing")).thenReturn(Optional.empty());

        assertThrows(ProductNotFoundException.class,
                () -> service.getRequired("missing"));
    }
}
```

DTO validation should be tested via MVC tests or an actual `Validator`. At a minimum, verify that blank names, blank categories, negative prices, and negative stock are rejected before the service saves data.

## 16. Running and Testing the REST API

Run tests:

```bash
./mvnw test
```

On Windows, you can use:

```powershell
.\mvnw.cmd test
```

Run the application:

```bash
./mvnw spring-boot:run
```

Create a product:

```bash
curl -X POST http://localhost:8080/api/products \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mechanical Keyboard",
    "category": "accessories",
    "price": 79.90,
    "stock": 15,
    "active": true
  }'
```

A successful response returns HTTP `201 Created` with an automatically generated ID.

List and sort:

```bash
curl "http://localhost:8080/api/products?page=0&size=10&sort=price,desc"
```

Search by category and status:

```bash
curl "http://localhost:8080/api/products/search?category=accessories&active=true&page=0&size=10&sort=name,asc"
```

Read, update, and delete using the ID returned from the create operation:

```bash
curl http://localhost:8080/api/products/{id}

curl -X PUT http://localhost:8080/api/products/{id} \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mechanical Keyboard Pro",
    "category": "accessories",
    "price": 99.90,
    "stock": 8,
    "active": true
  }'

curl -X DELETE http://localhost:8080/api/products/{id}
```

Replace `{id}` with the actual ID without sending the curly braces. After deletion, a GET request for the same ID must return HTTP `404 Not Found`.

## 17. Acceptance Criteria

The capstone is considered complete when all of the following criteria are met:

| Area | Criterion |
|---|---|
| Configuration | Application context starts; Map repository is scanned from the correct package |
| Mapping | `Product` is stored in the `products` keyspace; ID is mapped properly |
| CRUD | Creating, reading, updating, and deleting products work |
| Query | `findByCategoryAndActive` returns the right set of products |
| Sorting | List is ordered by the requested properties |
| Pagination | Pages have the right size, metadata, and next-page indicator |
| Validation | Blank name/category, negative price, and negative stock are rejected |
| Exception | Missing ID returns HTTP 404; invalid request returns HTTP 400 |
| Isolation | Repository tests prepare and clean up their own data, independent of other tests |
| Limitations | Can explain that Map data is lost when the JVM stops and is not shared across instances |

## 18. Error Scenarios to Try Yourself

1. Send a create-product request with an empty `name`.
2. Send a negative price or negative stock.
3. Read a non-existent ID.
4. Update a non-existent ID.
5. Delete the same ID twice.
6. Send `size=10000` and verify that the service caps the page size according to the chosen policy.
7. Search for a category with no products.
8. Create multiple products with the same price and verify sorting with an ID tie-breaker if deterministic ordering is needed.
9. Restart the JVM and observe Map data being recreated or lost depending on whether the seeder is enabled.

Record the request, response status, and repository outcome to explain whether the error occurred in controller validation, the service, query infrastructure, or the adapter.

## 19. Limitations to Understand After the Capstone

A Map repository is suitable for practice exercises and temporary data within a single process. Do not treat this capstone as a production configuration for a real product catalog if data requires durability or access from multiple instances.

- **Volatile:** heap data is lost when the process terminates, unless the application implements its own persistence mechanism.
- **Local:** each JVM has its own Map; two replicas do not automatically share data.
- **No automatic transaction:** multiple repository calls do not automatically form a rollbackable transaction.
- **No implicit uniqueness:** saving with the same keyspace and ID can overwrite an entry; Map does not enforce unique constraints on category/name.
- **Query cost:** filtering by field may scan the keyspace; sorting and pagination may require temporary collections in the heap.
- **Concurrency:** a thread-safe Map structure does not mean read-check-write sequences are atomic.
- **No automatic TTL/backup:** you must design the data lifecycle yourself or choose a backend that provides those capabilities.

If the catalog becomes real business data, evaluate a relational/document/key-value store based on access patterns, indexing requirements, transactions, durability, backup, and operability. You can keep the application service stable behind an application port and swap the persistence adapter, though you must still re-test mapping, query semantics, and consistency.

## 20. Extension Exercises

After completing the core requirements, you can extend the project in the following directions:

1. Add a `findByPriceBetween` query and test values equal to both boundaries.
2. Add multi-condition filters such as category, active, and stock greater than 0.
3. Add multi-property `Sort` with ID as a tie-breaker.
4. Separate a `ProductStore` application port from `ProductRepository` to make swapping backends easier.
5. Write a custom adapter for a simulated remote key-value service and contract tests for keyspace/ID.
6. Add audit events when a product is created, updated, or deleted.
7. Design stock updates with concurrency control; explain why `findById` followed by `save` can suffer lost updates.
8. Add security scopes and tenant ownership if the catalog is shared across multiple stores.
9. Replace Map with a durable backend and write an idempotent/rerunnable migration/backfill.

## 21. Handover Checklist

| Item | Completed |
|---|---|
| Configured `MapKeyValueAdapter` and `KeyValueTemplate` | ☐ |
| Enabled `@EnableMapRepositories` on the right package | ☐ |
| `Product` entity has `@KeySpace` and `@Id` | ☐ |
| Repository has CRUD and query methods | ☐ |
| Service handles create/read/update/delete | ☐ |
| DTOs have Bean Validation | ☐ |
| Controller exposes REST endpoints | ☐ |
| Exception handler maps errors | ☐ |
| Repository integration tests run against the Map adapter | ☐ |
| API tests verify validation and HTTP statuses | ☐ |
| Tested sorting and pagination | ☐ |
| Documented Map durability/concurrency limitations | ☐ |

The capstone is complete when the Product Catalog runs from Spring Boot, the repository actually operates against the Map adapter, and the REST API performs CRUD, search, sorting, and pagination flows. The test suite must verify queries on the real adapter, validation, and API errors. More importantly, learners must be able to explain why Map is suitable for a single-JVM demo and which requirements — durability, multi-instance sharing, transactions, indexing, or atomic updates — will require moving the application to a dedicated data store.
