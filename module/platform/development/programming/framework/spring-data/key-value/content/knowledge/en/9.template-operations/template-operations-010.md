# Counting Data by Type Using `count`

Spring Data KeyValue provides the `count` operation to retrieve how many entities of a given data type currently exist in the store. With `KeyValueOperations` and `KeyValueTemplate`, calling `count(Customer.class)` returns the total number of entities assignable to `Customer`, honoring the keyspace declared via `@KeySpace` if present. When you need a conditional count, you can pass a `KeyValueQuery` into `count(query, type)`. At the repository layer, `CrudRepository.count()` performs the same count operation for the entity type managed by the repository.

`count` returns `long`, because the entry count may exceed the `int` limit. Using the counting API directly lets the application obtain the number without loading every entity just to measure the result set size.

## 1. Counting All Entities by Type

Suppose the application stores customers in the `customers` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String status;

    protected Customer() {
    }

    public Customer(String id, String email, String status) {
        this.id = id;
        this.email = email;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

Once `KeyValueOperations` is configured with an appropriate adapter, you can count by entity type:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerStatisticsService {

    private final KeyValueOperations keyValues;

    public CustomerStatisticsService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public long countCustomers() {
        return keyValues.count(Customer.class);
    }
}
```

The method signature is:

```java
long count(Class<?> type);
```

The `type` parameter is the entity class to count, such as `Customer.class`. It must be non-null. The result is a `long` representing the total number of elements of that type in the store.

## 2. `count` Respects Keyspace and Entity Type

The keyspace identifies an entity's logical storage region. If the entity declares `@KeySpace("customers")`, Spring Data uses that metadata to resolve the corresponding keyspace when executing type-based operations.

The Javadoc for `KeyValueOperations.count(Class<?>)` states that this operation honors `@KeySpace` if present and counts items assignable to the requested type. Thus, `count(Customer.class)` should be understood as counting entities compatible with `Customer` within the keyspace resolved by the mapping context, rather than counting every entry across every keyspace in the application.

For example, multiple entities can be organized in separate keyspaces:

| Entity | Keyspace | Count Call |
| --- | --- | --- |
| `Customer` | `customers` | `keyValues.count(Customer.class)` |
| `Session` | `sessions` | `keyValues.count(Session.class)` |
| `FeatureFlag` | `feature-flags` | `keyValues.count(FeatureFlag.class)` |

If multiple entity types are stored in the same keyspace, type-based counting also considers assignability to the requested type. For example, when storing subclasses of `Event` in a shared `events` keyspace, `count(Event.class)` may include entries of subclasses assignable to `Event`. A specific subclass counts only entries assignable to that subclass.

At a lower layer, `KeyValueAdapter` has a `count(String keyspace)` method to count objects in a keyspace. That is the adapter's keyspace-level API. For normal application code, prefer `KeyValueOperations.count(Class<?>)` so Spring Data uses type and keyspace metadata consistently with other repository/template operations. When one keyspace contains multiple entity types, do not assume the raw keyspace count always equals the count for a specific type.

## 3. Counting Entities Matching a Condition with `KeyValueQuery`

When you need to know how many entities match a condition, use the overload:

```java
long count(KeyValueQuery<?> query, Class<?> type);
```

For example, counting active customers using a SpEL condition:

```java
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> activeCustomers =
        new KeyValueQuery<>("status == 'ACTIVE'");

long activeCount = keyValues.count(activeCustomers, Customer.class);
```

The first parameter describes the query condition; the second parameter identifies the entity type and keyspace to inspect. The result is the total number of entities matching the condition within that type's scope.

With the default SpEL query engine, the queried property needs getters and setters so the expression can access it. In the `Customer` example, `getStatus()` and `setStatus(...)` provide access to the `status` property.

Conditional counting can be encapsulated in a service:

```java
public long countCustomersByStatus(String status) {
    KeyValueQuery<String> query = new KeyValueQuery<>(
            "status == '" + status + "'");

    return keyValues.count(query, Customer.class);
}
```

The string concatenation example above is suitable only for controlled values. If criteria come from external input, do not concatenate user strings directly into a SpEL expression. Validate/sanitize input values or use an adapter-appropriate query mechanism to avoid unintended expressions.

`KeyValueQuery` can hold criteria and other query attributes. For counting, focus on the criteria defining the set of entities to count. Sorting does not change the matching count; if paginated data is needed, use the corresponding query/pagination API instead of turning a count query into an entity-fetching query.

## 4. Counting with a Repository

If the application already uses repositories, `CrudRepository` provides `count()` out of the box:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository extends CrudRepository<Customer, String> {

    long countByStatus(String status);
}
```

The two counts serve different purposes:

```java
long allCustomers = customerRepository.count();
long activeCustomers = customerRepository.countByStatus("ACTIVE");
```

- `count()` is a built-in `CrudRepository` method that counts all entities of the type managed by the repository.
- `countByStatus(status)` is a derived count query. Spring Data parses the method name, builds a condition on the `status` property, and returns the matching count as a numeric value.

In `SimpleKeyValueRepository`, `count()` delegates to `KeyValueOperations.count(entityInformation.getJavaType())`. Thus, repositories and templates share the same type-based counting infrastructure. Derived count queries add conditions from the method name.

Services can use the repository without knowing `KeyValueTemplate` details:

```java
import org.springframework.stereotype.Service;

@Service
public class CustomerReportService {

    private final CustomerRepository customers;

    public CustomerReportService(CustomerRepository customers) {
        this.customers = customers;
    }

    public CustomerCounts getCounts() {
        return new CustomerCounts(
                customers.count(),
                customers.countByStatus("ACTIVE"),
                customers.countByStatus("INACTIVE")
        );
    }
}

public record CustomerCounts(
        long total,
        long active,
        long inactive) {
}
```

Derived queries are executed through the module's query infrastructure. Supported operators and expressions may depend on the query engine/adapter; check your backend's capabilities when conditions are complex.

## 5. Choosing Between `count`, `count(query, type)`, and `exists`

An application does not always need an exact number. Choose the operation that expresses the real need:

| Need | Suitable API | Result |
| --- | --- | --- |
| Count all entities of a type | `count(Customer.class)` | `long` |
| Count entities of a type matching criteria | `count(query, Customer.class)` | `long` |
| Check whether at least one entity matches criteria | `exists(query, Customer.class)` | `boolean` |
| Count all entities in a repository | `customerRepository.count()` | `long` |
| Count by condition from method name | `customerRepository.countByStatus("ACTIVE")` | Numeric value |
| Check whether a specific ID exists | `customerRepository.existsById(id)` | `boolean` |

`exists(query, type)` has been in `KeyValueOperations` since Spring Data KeyValue 2.7. If you only need to answer "are there any records?", use `exists` to express that intent directly instead of counting and comparing to 0. If you need the quantity, use `count`.

## 6. Do Not Load All Entities Just to Get a Count

An inefficient pattern is fetching all data and then counting elements:

```java
// Avoid using this just to get a count.
Iterable<Customer> customers = keyValues.findAll(Customer.class);
```

The application must then iterate over the iterable and increment a counter itself. On large datasets, this forces the application to process far more entities than necessary, consuming time and memory. Instead, use:

```java
long total = keyValues.count(Customer.class);
```

Similarly, if you only need the number of customers with status `ACTIVE`, use `count(query, Customer.class)` or `countByStatus("ACTIVE")` rather than fetching every customer and filtering in the service.

This does not mean every adapter executes counts at fixed cost. The `count` API avoids returning all entities to the caller, yet the underlying computation depends on `KeyValueAdapter`, `QueryEngine`, and the backend. One adapter may use a native count operation or index; the Map adapter and SpEL query engine may need to inspect in-memory entries to evaluate criteria. Do not assume a conditional count query always runs in O(1) time.

## 7. Impact of `count` on Pagination

When a repository returns `Page<T>`, Spring Data needs the total element count to populate metadata such as total pages and total elements. The KeyValue repository implementation may execute the query for the page content and additionally invoke `operations.count(entityType)` to determine the total number of entities.

Therefore, an endpoint returning `Page<Customer>` can require both a page-fetch operation and a count operation. On backends where counting is expensive, total-page metadata can increase response latency. If business logic only needs to know whether a next page exists, consider `Slice<T>` when supported by the repository and adapter. `Slice` does not require counting all elements across the full result set the way `Page` does.

## 8. Counting by Type in the Map Adapter

With the Map adapter, each keyspace is represented by an in-memory Map structure. `count(Class<?>)` uses entity metadata to resolve the keyspace and counts entries matching the type. This is convenient for examples, prototypes, and tests without an external database.

However, the result reflects only data currently in the current process's Map store:

- Data re-seeded on application startup changes counts according to the seed data.
- When the Map store is cleared or the JVM process exits, in-memory entries are gone and can no longer be counted.
- Multiple application instances with separate Maps have separate counts; instances do not share totals automatically.
- A point-in-time count is not a transactional snapshot unless the adapter/backend provides corresponding guarantees. Data can change due to concurrent writes or deletes.

If you need counts shared across multiple instances or statistics that persist across restarts, use a shared backend and verify that backend's count semantics and consistency guarantees.

## 9. Common Mistakes When Using `count`

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Result is 0 despite data existing | Counting the wrong entity type or mismatched keyspace metadata | Check the passed class and `@KeySpace`. |
| Result does not match raw Map entry count | Keyspace holds multiple types, while type count only counts entries assignable to the requested type | Verify entity types and distinguish type-based count from adapter keyspace count. |
| `countByStatus` fails to build query | Invalid property name or operator for the entity/query engine | Verify property name, data type, and supported operators. |
| Error executing SpEL criteria | Inaccessible property or malformed expression | Add getters/setters as required by SpEL and verify criteria syntax. |
| Count changes between two calls | Concurrent writes/deletes or calls hitting different instances | Identify store scope and reporting consistency requirements. |
| Slow count on large datasets | Adapter/query engine must inspect many entries or backend lacks count optimization | Profile performance; consider native indexes/query engines or a suitable storage model. |
| API returning count overflows on cast | Unsafe narrowing from `long` to `int` | Keep `long` across service and API layers if the contract allows. |

## 10. Checklist for Using `count`

- Use `count(Entity.class)` when you need the total number of entities of one type.
- Use `count(query, Entity.class)` or `countBy...` when counting conditionally.
- Use `exists(query, Entity.class)` or `existsById(id)` when only a true/false check is needed.
- Verify `@KeySpace` and entity types, especially when multiple types share a keyspace.
- Keep the return type as `long`; avoid casting down to `int` without bounds checking.
- Never call `findAll()` merely to get the result set size.
- Evaluate the adapter/query engine's count cost for large datasets or high-traffic endpoints.
- Remember that `Page<T>` may require an additional count to compute total pages.
- With the Map adapter, treat the count as the state of the current in-memory store.

`count` lets applications obtain entity counts by type or condition through the same KeyValue abstraction used to store and query data. Choosing the right overload, the right entity type, and understanding adapter capabilities keeps statistics accurate, avoids unnecessary data loading, and prevents false assumptions about scope or counting cost.

## References

- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue — Template API and SpEL Queries](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Core Concepts and Derived Count Queries](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — `KeyValueQuery` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/query/KeyValueQuery.html)
- [Spring Data KeyValue — `SimpleKeyValueRepository` source](https://github.com/spring-projects/spring-data-keyvalue/blob/main/src/main/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.java)
