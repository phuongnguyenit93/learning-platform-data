# Distinguishing Valid Empty Results from Failed Operations

When querying with Spring Data KeyValue, finding no data is usually a valid outcome. For instance, `findById(id)` returns `Optional.empty()` if the ID does not exist; `findAll()` or a query method returns an empty list if no records match. These outcomes are not exceptions.

A failed operation is a different situation: invalid input, improper API usage, data violating business rules, or an adapter failing while reading/writing the store. Separating these two categories prevents the application from turning "no data found" into a system error, and from hiding infrastructure failures by returning an empty list.

## 1. Empty Results Are Part of the Query Contract

Repository APIs explicitly represent the absence of data:

| API | When No Data Is Found |
|---|---|
| `findById(id)` | Returns `Optional.empty()` |
| `findAllById(ids)` | Returns an empty result collection if no IDs match |
| `findAll()` | Returns an empty list when the keyspace has no elements |
| Query method returning `List<T>` | Returns an empty list if no records satisfy the condition |
| Query method returning `Optional<T>` | Returns `Optional.empty()` if there is no result |
| `count()` | Returns `0` if there are no records |

For example, finding a product by ID:

~~~java
Optional<Product> result = productRepository.findById("p-404");

if (result.isEmpty()) {
    // No product exists with this ID; this is a normal query result.
}
~~~

Or finding active products:

~~~java
List<Product> activeProducts = productRepository.findByActiveTrue();

if (activeProducts.isEmpty()) {
    // No products match the condition.
}
~~~

The caller can decide how to display the result, such as returning an empty list for a catalog page or showing a "no products yet" message. There is no need to throw an exception just because the result set has no elements.

## 2. Distinguishing "Not Found" from Business Errors

A not-found result may be normal for one feature yet an error under another feature's requirements.

For example:

- A product listing page accepts an empty list.
- A product detail page requires a specific product; if absent, the use case may return a 404 error.
- An update command requires the product to exist; if not found, the service layer may reject the command.
- A delete command may be designed to be idempotent: calling it multiple times yields the same final state.

The repository simply reports the storage outcome. The service layer decides the business meaning of that outcome.

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final ProductRepository products;

    public ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    // Not found is valid; the caller decides what to do.
    public Optional<Product> find(String id) {
        return products.findById(id);
    }

    // The use case strictly requires the product to exist.
    public Product getRequired(String id) {
        return products.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));
    }

    public List<Product> findActive() {
        return products.findByActiveTrue();
    }
}
~~~

A business exception can be defined separately:

~~~java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Product not found with ID: " + id);
    }
}
~~~

This keeps the repository API faithful to the `Optional` contract while the service expresses the use case's requirements clearly. Do not turn every `Optional.empty()` into an exception at the repository layer, because some callers need to handle absence as a normal branch.

## 3. Delete Behavior When the ID Does Not Exist

By the `CrudRepository` contract, `deleteById(id)` ignores the case where no entity is found in the store. Thus, calling delete on a non-existent ID is not an error by default:

~~~java
productRepository.deleteById("p-404");
~~~

If business rules require confirming that the record exists before deleting, the service layer must check and convert it into a business error:

~~~java
public void deleteRequired(String id) {
    Product product = products.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));

    products.delete(product);
}
~~~

Conversely, if the endpoint is designed to be idempotent, you can call `deleteById` directly and return the same success status even if the record was already deleted earlier. Choose the behavior according to the API contract and use case rather than expecting the repository to throw an error automatically.

Note that `deleteById` ignoring non-existent IDs does not mean every error during deletion is ignored. If the adapter cannot reach the store, encounters a mapping error, or hits an infrastructure failure, the operation can still fail and throw an exception.

## 4. Identifying Categories of Failed Operations

Failures can be categorized by origin and handling approach:

| Error Category | Example | Handling Approach |
|---|---|---|
| Invalid input | Null ID, blank string, malformed parameter | Validate at the application or service boundary; return a validation error |
| Business violation | Request to update a non-existent product | Throw a meaningful business exception |
| Misused API | Passing an incompatible ID type, calling an operation with invalid arguments | Fix the caller and test the API contract |
| Mapping error | Entity lacks an ID, metadata issue, or non-convertible property | Inspect the entity, mapping context, and converters |
| Query error | Query criteria incompatible with the engine or wrong property name | Inspect QueryCreator, QueryEngine, and adapter |
| Store error | Unreachable store, connection failure, or underlying operation failure | Handle as an infrastructure failure; log and apply conditional retry |

A valid ID with no matching record is an empty result. Conversely, passing a `null` ID to APIs such as `findById` or `deleteById` violates the parameter contract and is typically rejected with `IllegalArgumentException`. Never treat these two situations as identical.

Spring DAO provides the `DataAccessException` hierarchy to represent many kinds of data access failures as unchecked exceptions. Depending on the adapter and exception translation mechanism, a specific failure may be translated into a suitable subclass or an uncategorized exception. Do not assume every KeyValue adapter throws the exact same exception class for the same situation.

## 5. Do Not Turn Infrastructure Errors into Empty Results

An anti-pattern is catching every exception and returning an empty list:

~~~java
// Do not do this: hides store access errors.
public List<Product> findActiveProducts() {
    try {
        return products.findByActiveTrue();
    } catch (RuntimeException ex) {
        return List.of();
    }
}
~~~

If the Map adapter or an external adapter fails, the caller will falsely think no products match. This corrupts displayed data and makes operational failures hard to detect.

Let empty results accurately mean "the query succeeded, and no matching data exists." Errors should be preserved or translated at the appropriate boundary:

~~~java
import org.springframework.dao.DataAccessException;

public List<Product> findActiveProducts() {
    try {
        return products.findByActiveTrue();
    } catch (DataAccessException ex) {
        // Log with a correlation ID if available, then rethrow the error.
        throw ex;
    }
}
~~~

If the service layer needs to hide technical details from callers, it can wrap the infrastructure error in an application exception that keeps the root cause:

~~~java
public class ProductStoreUnavailableException extends RuntimeException {

    public ProductStoreUnavailableException(Throwable cause) {
        super("Unable to access product store", cause);
    }
}
~~~

~~~java
public List<Product> findActiveProducts() {
    try {
        return products.findByActiveTrue();
    } catch (DataAccessException ex) {
        throw new ProductStoreUnavailableException(ex);
    }
}
~~~

Only translate errors that the service understands and has a clear policy for. Preserve the cause for logging and diagnostics. Do not catch `Exception` or `RuntimeException` too broadly if you cannot distinguish expected failures from programming bugs.

## 6. Handling Optional Results and Multi-Result Queries

For queries expecting at most one record, the return type declaration expresses cardinality clearly:

~~~java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Optional<Product> findByName(String name);

    List<Product> findByActiveTrue();
}
~~~

In this example, assume business rules guarantee `name` is unique. If `findByName` finds nothing, the caller receives `Optional.empty()`. If the query actually matches multiple records while the method expects a single result, Spring Data can throw `IncorrectResultSizeDataAccessException`. This situation is distinct from not found.

Therefore, pick the return type based on data constraints:

- Use `Optional<T>` when business rules guarantee at most one result.
- Use `List<T>` when multiple results are possible.
- If a property must be unique, enforce uniqueness in the ID/keyspace design or in the store if supported by the adapter; do not rely solely on the method name.

With a Map store, a query may scan multiple elements in the keyspace. An `Optional` return type does not automatically create an index or a uniqueness constraint.

## 7. Mapping Errors to API Responses

If the application exposes a REST API, business exceptions can be mapped to HTTP statuses in a controller advice:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public ApiError handleNotFound(ProductNotFoundException ex) {
        return new ApiError("PRODUCT_NOT_FOUND", ex.getMessage());
    }
}
~~~

The error response DTO can be simple:

~~~java
public record ApiError(String code, String message) {
}
~~~

Do not expose internal details of infrastructure exceptions to clients, such as store hostnames, internal keyspace structure, or stack traces. Log them on the server and return a stable error code for callers to handle.

For list queries, an empty result should normally return HTTP 200 with an empty array. For a resource requested by ID that does not exist, the service can throw `ProductNotFoundException` and the controller advice converts it to HTTP 404. Exact behavior must remain consistent with the application's API contract.

## 8. Testing So Empty Results Are Not Confused with Errors

Write tests for both the no-data branch and the failed-operation branch:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductQueryServiceTest {

    @Mock
    private ProductRepository products;

    @InjectMocks
    private ProductQueryService service;

    @Test
    void missingIdReturnsEmptyOptional() {
        when(products.findById("p-404")).thenReturn(Optional.empty());

        assertThat(service.find("p-404")).isEmpty();
    }

    @Test
    void requiredProductThrowsDomainException() {
        when(products.findById("p-404")).thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.getRequired("p-404"))
            .isInstanceOf(ProductNotFoundException.class);
    }

    @Test
    void queryWithoutMatchesReturnsEmptyList() {
        when(products.findByActiveTrue()).thenReturn(List.of());

        List<Product> result = service.findActive();

        assertThat(result).isEmpty();
    }
}
~~~

In real tests, initialize the repository and service with a test context or fixture suited to the adapter. Cover these cases as well:

1. Existing ID: `findById` returns a populated `Optional`.
2. Non-existent ID: `findById` returns an empty `Optional`.
3. Non-matching query: empty list, no exception.
4. Use case requiring an entity: service throws a business exception when not found.
5. Deleting a non-existent ID: verify behavior per the repository contract.
6. Adapter failure: exception is propagated or translated, not turned into an empty result.
7. Unique query matching multiple records: verify cardinality error when the method declares a single result.

Tests should distinguish fixture or test-configuration mistakes from store access failures. Do not stub a fixed empty list to simulate error scenarios, as that hides the exact boundary under test.

## 9. Behavior Selection Checklist

- [ ] Use `Optional.empty()` for single-entity lookups with no match.
- [ ] Use an empty list for multi-result queries with no matches.
- [ ] Treat `count() == 0` as a valid result when the store has no data.
- [ ] Let the service decide when "not found" becomes a business error.
- [ ] Decide explicitly whether delete should be idempotent or report not-found.
- [ ] Do not catch every exception and return `Optional.empty()` or `List.of()`.
- [ ] Preserve the root cause when translating infrastructure errors.
- [ ] Choose `Optional`/`List` according to the result cardinality allowed by business rules.
- [ ] Map business exceptions to HTTP statuses at the API boundary.
- [ ] Write separate tests for empty results and failed operations.

An empty result means the query executed successfully, yet no matching data exists. An exception means the operation could not complete under the application's contract or rules. Keeping these two meanings separate helps callers react properly while avoiding hiding real adapter or store failures.

## References

- [CrudRepository API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/CrudRepository.html)
- [Spring Data Repository Core Concepts](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html)
- [DataAccessException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html)
- [IncorrectResultSizeDataAccessException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/IncorrectResultSizeDataAccessException.html)
