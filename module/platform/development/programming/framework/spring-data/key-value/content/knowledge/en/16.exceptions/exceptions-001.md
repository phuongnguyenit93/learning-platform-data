# Distinguishing Configuration Errors, Mapping Errors, Query Errors, and Store Errors

In `SPRING_DATA_KEY_VALUE`, entities are mapped to a keyspace and manipulated via `KeyValueTemplate` or a repository. A repository call can fail at several stages: the application fails to initialize the repository, Spring Data cannot map the entity, the method name cannot produce a query, or the adapter cannot read/write data.

Correctly distinguishing error categories helps locate the root cause in the right layer. Configuration errors typically appear at Spring startup; mapping errors can appear when metadata is created or when converting entities; query errors can appear when creating the repository query or when executing the query; store errors typically appear when the adapter performs an operation. Do not lump all of them into a generic "database" error, because remediation and caller responses differ.

## 1. Viewing Errors by Execution Stage

General flow when calling a repository:

```text
Spring ApplicationContext
        |
        v
Repository scanning / bean creation
        |
        v
Entity metadata and mapping context
        |
        v
Repository query creation
        |
        v
Repository method invocation
        |
        v
KeyValueTemplate / KeyValueOperations
        |
        v
QueryEngine / KeyValueAdapter
        |
        v
Keyspace store
```

| Error Category | Typical Timing | Example Causes |
|---|---|---|
| Configuration | ApplicationContext startup | Bean not found, wrong repository package, incompatible adapter configuration |
| Mapping | Metadata creation or reading/writing entities | Missing suitable constructor, invalid property/ID, type conversion failure |
| Query | Creating or executing a repository query | Wrong property name, unsupported keyword, mismatched parameters, query engine does not understand criteria |
| Store/adapter | During data operations | Connection error, resource error, constraint violation, or adapter-specific error |

This is a classification by point of origin. An exception may be wrapped by another exception as it passes through Spring; read the entire `cause` chain and stack trace to find the root error.

## 2. Configuration Errors: Repository or Adapter Fails to Initialize

Configuration errors usually prevent the ApplicationContext from starting. In that case, requests cannot reach the service using the repository yet.

Common causes:

- The repository interface is outside the package covered by `@EnableMapRepositories` or the repository scan configuration.
- Required `KeyValueTemplate`, `KeyValueOperations`, or adapter beans have not been registered.
- The application has multiple beans for the same role and Spring cannot determine the right bean.
- A custom query creator and query engine are incompatible.
- The repository configuration references a non-existent class or package.

Exceptions that may appear in logs include `BeanCreationException`, `NoSuchBeanDefinitionException`, `UnsatisfiedDependencyException`, or a more specific exception inside the cause chain. The exception name indicates that Spring could not create a bean or satisfy a dependency; the root cause is usually deeper in the `Caused by` section.

Example enabling Map repositories:

```java
@Configuration
@EnableMapRepositories(basePackages = "com.example.product.repository")
public class KeyValueConfiguration {
}
```

If `ProductRepository` is in `com.example.product.repositories` (with an extra `s`), the package scan above does not cover that repository. Check the actual package, configuration location, and startup logs before modifying business code.

Example registering a template and adapter:

```java
@Configuration
public class KeyValueConfiguration {

    @Bean
    public MapKeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    public KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

This example illustrates registering an adapter and template in the same context. If the application already has a Map repositories configuration that automatically creates the corresponding beans, do not mechanically add a second set of beans. Identify which configuration owns the `KeyValueOperations` used by the repository.

**How to handle:** fix the configuration or dependencies before the application serves requests. Do not catch `BeanCreationException` in a controller to return a business response; this error should be detected at startup and fail fast.

## 3. Mapping Errors: Spring Data Cannot Create or Convert an Entity

Spring Data needs metadata to know the ID, properties, and how to instantiate the entity. Mapping errors can occur when:

- The entity lacks a constructor matching the data being read.
- The chosen constructor cannot accept the mapped values.
- The ID property is missing or metadata is inconsistent.
- The data type stored in the store cannot be converted to the entity's property type.
- Nested properties or custom types lack a suitable converter.

Related exceptions include `MappingException`, `MappingInstantiationException`, and Spring Conversion Service exceptions such as `ConversionFailedException` or `ConverterNotFoundException`. Not all mapping errors share the same exception class; the specific class depends on the stage and conversion operation.

Example entity with a clear ID and constructor:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }
}
```

`@Id` identifies the property serving as the key. A no-arg constructor can support entity instantiation in mapping styles that use property access; a parameterized constructor allows the application to instantiate the entity explicitly. How Spring Data selects a constructor depends on metadata, visibility, and the mapping rules of the version in use.

If the store or adapter stores objects directly (such as the Map adapter), some conversion issues may not appear the way they do in adapters that transfer data through a serializer or driver. However, entity metadata is still used for repository queries and other mapping operations. Do not assume that all adapters share the exact same mapping behavior.

**How to handle:** inspect the entity class, `@Id`, constructors, property types, and converters. Reproduce the error with a minimal entity and specific input data. Do not change a property type just to make an exception disappear if doing so breaks the data contract.

## 4. Query Creation Errors: Method Name Cannot Be Parsed

Derived queries are created from repository method names. For example:

```java
public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByCategoryAndActive(String category, boolean active);
}
```

Spring Data parses `Category` and `Active` based on properties of `Product`. If the entity lacks a corresponding property or the method name syntax is invalid, the repository query can fail right during initialization.

Exceptions you may encounter:

- `PropertyReferenceException`: unable to resolve a property referenced in the query name.
- `QueryCreationException`: Spring Data could not create a query for the repository method; this exception may wrap a more detailed cause.
- `IllegalArgumentException` or parameter-related exceptions: input values or structure do not match the query API being invoked.

Incorrect example:

```java
List<Product> findByCatagory(String category);
```

If the entity only has `category`, `Catagory` is a typo. Fix it to:

```java
List<Product> findByCategory(String category);
```

Other query errors that are not typos:

- Using `Optional<Product>` for a condition that can match multiple entities.
- Declaring a number of parameters that does not match the number of conditions.
- Using a keyword not supported by the query creator or adapter.
- Using `OrderBy` with a non-existent property.
- Customizing the query creator while the query engine cannot handle the generated criteria type.

**How to handle:** determine whether the error occurs when the repository is created or when the method is called. If it occurs at startup, inspect `QueryCreationException` and its deepest cause. If it occurs at runtime, check parameters, return types, keywords, and adapter capabilities.

## 5. Query Execution Errors: Valid Query Fails to Run

A derived query may be parsed successfully yet fail at execution time. For example, the query creator generates syntactically valid criteria, but the configured query engine or adapter does not support that criteria type or operator.

Possible causes include:

- The query engine does not support the criteria type produced by the query creator.
- The property has a data type unsuitable for the comparison operator.
- The adapter does not support the operation or condition required by the query.
- The data contains values incompatible with comparison or conversion.
- The query requests sorting, paging, or nested properties that the implementation does not support as expected.

Repository example:

```java
List<Product> findByPriceGreaterThan(long minPrice);
```

If the adapter does not support the `GreaterThan` operator for the property type in use, an error can occur at execution time even though the method name was parsed successfully. Verify the specific operator against the query creator and adapter; do not assume every Spring Data Commons keyword is uniformly supported by every store.

Another case is customizing the query creator:

```text
QueryCreator -> creates Predicate criteria
QueryEngine  -> must be able to evaluate Predicate
```

If the query creator creates a `Predicate` while the query engine only understands another criteria form, this configuration pair is incompatible. Adjust the query creator/query engine into a pair that can work together.

**How to handle:** separate query creation errors from query execution errors by inspecting startup logs and the stack trace at method invocation time. Use a minimal query, a sample entity, and a single operator to determine adapter limitations.

## 6. Store and Adapter Errors

When a query or CRUD operation reaches the adapter, errors can originate from the underlying store. For an adapter connecting to an external system, causes can include lost connections, timeouts, failed authentication, resource exhaustion, or constraint violations. For an in-memory Map adapter, errors typically involve Map structure, data types, concurrent access, or unsupported operations.

Spring DAO provides the `DataAccessException` hierarchy to represent many types of data access errors. Common subclasses in stores with corresponding support include:

| Exception | General Meaning |
|---|---|
| `DataAccessResourceFailureException` | A resource required for the data operation failed |
| `TransientDataAccessResourceException` | A resource error classified as transient by exception categorization |
| `DataIntegrityViolationException` | Data integrity constraint violation |
| `DuplicateKeyException` | Duplicate key constraint violation |
| `InvalidDataAccessApiUsageException` | Data access API used improperly |

These are exception types in the Spring DAO hierarchy, not a guarantee that every `KeyValueAdapter` throws those exact subclasses. A specific adapter may throw `DataAccessException`, a driver-specific exception, or another runtime exception. Check the documentation and behavior of the adapter in use.

Example of a service catching data access errors at the business boundary:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product save(Product product) {
        try {
            return repository.save(product);
        } catch (DataAccessException ex) {
            throw new ProductStoreException(
                    "Unable to save product to key-value store", ex
            );
        }
    }
}
```

The business exception preserves the cause:

```java
public class ProductStoreException extends RuntimeException {

    public ProductStoreException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Do not catch `DataAccessException` merely to log it and continue as if the operation succeeded. When translating it into a business exception, keep the `cause` so logs and diagnostics still show the original exception.

## 7. Where Does Exception Translation Happen?

Spring DAO defines `DataAccessException` as an unchecked exception so callers do not have to depend on storage-vendor-specific exceptions. The exception translation mechanism can convert storage-technology-specific exceptions into Spring's exception hierarchy when supported by the adapter and configuration.

In Spring Data repositories, calls pass through the repository proxy and interceptors set up by Spring Data/Spring Framework. However, you should not assume every runtime exception from any adapter is automatically translated into `DataAccessException`. A custom-written adapter may need to proactively throw Spring DAO exceptions or provide an appropriate translation mechanism.

For custom adapters, establish a consistent error contract:

- Resource/transient errors are represented clearly enough for upper layers to consider retries.
- Data errors or constraint violations are not mistaken for transient errors.
- Improper API usage is caught early and includes details about the related operation/property.
- The original exception is preserved as `cause` during translation.

## 8. Handling Errors at the Right Layer

Each layer has a different responsibility:

| Layer | Should Handle |
|---|---|
| Application configuration | Missing beans, wrong repository scan, wrong creator/engine config; fail fast at startup |
| Mapping/entity | ID, constructors, property types, converters, and metadata |
| Repository/query | Property names, keywords, parameters, return types, and criteria |
| Service | Translating technical errors into meaningful business errors; deciding on retries if appropriate |
| API/controller | Mapping business errors to consistent HTTP statuses and responses |

Example exception handler for business errors:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            ProductNotFoundException ex
    ) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                ex.getMessage()
        );
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(ProductStoreException.class)
    public ResponseEntity<ProblemDetail> handleStoreFailure(
            ProductStoreException ex
    ) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "Unable to complete data operation"
        );
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(problem);
    }
}
```

The example uses Spring Framework 6+'s `ProblemDetail`. On older versions, you can return a custom error DTO. Do not return stack traces, internal class names, connection details, or sensitive data in client responses; detailed information belongs in controlled logs.

Do not map every `DataAccessException` to `404`. `404` means the entity or business resource does not exist; a store error can be an infrastructure outage or an operational error and requires an HTTP status matching the API contract.

## 9. When Should You Retry?

Retrying is only suitable for potentially transient errors where the operation can be safely repeated. For example, a transient resource error may be considered for retry if the adapter classifies it clearly and the operation is idempotent.

Do not blindly retry the following cases:

- Configuration errors or missing beans: restarting or retrying with the same configuration will not fix the cause.
- Mapping errors: the entity or converter remains invalid.
- Query creation errors: the property name or query method remains wrong.
- Constraint violation errors: resending the same data typically continues to fail.
- Non-idempotent write operations: retrying may create duplicate records or perform an action multiple times.

If retrying, enforce attempt limits, backoff, jitter where appropriate, and log attempt counts. Specific transaction, rollback, and retry mechanisms depend on the adapter; do not assume a Map adapter provides the semantics of a transactional database.

## 10. Workflow for Diagnosing an Exception

When a repository method fails, proceed in order:

1. **Identify the timing:** did the error happen during ApplicationContext startup, when creating the repository, or when invoking the method?
2. **Read the outermost exception and `Caused by`:** find the root exception rather than looking only at the first message.
3. **Identify the layer:** bean/configuration, mapping context, query creation, query execution, or adapter/store.
4. **Minimize the reproduction:** use one entity, one keyspace, one ID, and a simple query to reproduce.
5. **Check metadata:** `@Id`, `@KeySpace`, property names, constructors, and converters.
6. **Check the query:** method name, keywords, parameter count/types, query creator, and query engine.
7. **Check the adapter:** supported operations, data structure, resource state, and exception contract.
8. **Choose where to handle:** fix configuration at startup; handle business errors at the service/API layer; preserve `cause` and log technical errors at the right level.
9. **Retry only when safe:** confirm transience and idempotency before retrying.

## 11. Common Error-Handling Mistakes

**Catching `Exception` around every repository call.** This hides error categories and makes triage difficult. Only catch exceptions that the current layer can handle meaningfully.

**Logging only the message and ignoring the cause.** The outermost message might only say "query creation failed". Preserve the stack trace and cause chain to locate the offending property, converter, or adapter.

**Returning `404` for store errors.** A missing entity and an unreachable store are two different situations. Separate business exceptions from technical exceptions.

**Retrying errors that cannot recover via retry.** Configuration, mapping, or query errors will not disappear after a wait. Fix the root cause instead of repeating the operation.

**Assuming every adapter throws the same exceptions.** Adapters can have their own exception contracts. Check the actual exception types and normalize at the adapter boundary if needed.

**Assuming every operation is transactional.** Transaction, rollback, and isolation capabilities depend on the adapter. Do not rely on semantics from another store when using Map or a custom adapter.

## 12. Pre-Release Checklist

- Repository scanning and `KeyValueOperations`/adapter beans are explicitly configured.
- Entities have `@Id`, keyspace, and suitable constructor/property mapping.
- Derived queries reference existing properties and use keywords supported by the adapter.
- Return types match the possible number of results.
- Configuration errors are caught at startup.
- Services distinguish business errors from technical errors.
- Translated exceptions preserve `cause`.
- APIs do not expose stack traces or infrastructure details.
- Retries are applied only to transient errors and operations that are safe to repeat.
- Transaction, rollback, and consistency behavior has been verified on the actual adapter.

When errors are categorized by layer, you can fix the exact root cause: configuration so the application starts, mapping so entities are understood correctly, queries so conditions are created and executed properly, or the adapter/store so data operations succeed. Services and APIs then only need to translate remaining failures into appropriate business responses.
