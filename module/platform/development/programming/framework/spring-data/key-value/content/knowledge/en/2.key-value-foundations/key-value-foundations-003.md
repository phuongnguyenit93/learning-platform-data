# Direct Key-Based Lookup vs. Property-Based Search

In Spring Data KeyValue, an object is stored in a **keyspace** and identified by a **key**. When reading data, we usually need to solve two distinct questions:

- The object's key is already known: retrieve that exact object.
- Only certain characteristics of the object are known: find objects whose properties match.

These two operations differ in purpose and cost. Key-based lookup uses an entity's identifier to access a single record. Property-based search evaluates conditions against mapped properties and may return multiple results. Understanding this boundary helps you choose the right API and avoid designing a key-value store as if it were a fully indexed relational database.

## 1. Keys, Keyspaces, and Properties

Suppose an application manages products. An entity can be defined as follows:

```java
import org.springframework.data.annotation.Id;

public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private String status;

    protected Product() {
    }

    public Product(String id, String name, String category, String status) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public String getStatus() {
        return status;
    }
}
```

`@Id` marks the property used as the entity's identifier. The `id` value is the key used when calling `findById`. `name`, `category`, and `status` are data properties; they only become search conditions when placed into a query or declared in a corresponding repository query method.

A **keyspace** is the logical region containing values of the same entity type. The keyspace is determined by mapping metadata and the adapter's keyspace resolution mechanism. When calling an API with `Product.class`, Spring Data KeyValue has enough type information to determine which data region to operate on. Consequently, the same ID string in two different keyspaces does not necessarily represent the same object.

| Component | Meaning | Example |
|---|---|---|
| Keyspace | Data group for an entity type | Products |
| Key | Identifier of an entity within the keyspace | `product-100` |
| Property | Descriptive data of the entity | `category = "BOOKS"` |
| Query | Filtering condition over entities | `category = "BOOKS"` |

A property such as `category` is not automatically a key. If multiple products share the same category, querying by category can return multiple products. You should only use a property as the ID when the application truly guarantees that the value is unique, stable, and aligned with the entity's lifecycle.

## 2. Direct Lookup by Key

`KeyValueTemplate` provides the API for key-value data operations. When the ID and entity type are known, use `findById`:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;

public class ProductLookupService {

    private final KeyValueTemplate template;

    public ProductLookupService(KeyValueTemplate template) {
        this.template = template;
    }

    public Product findProduct(String id) {
        return template.findById(id, Product.class);
    }
}
```

The first parameter is the key value; the second parameter is the entity type to read. The entity type allows Spring Data KeyValue to resolve the corresponding metadata and keyspace. If no entity has that key, the lookup returns `null`; the service layer should handle this case explicitly rather than assuming the data always exists.

Example of checking existence before performing a subsequent operation:

```java
public boolean productExists(String id) {
    return template.contains(id, Product.class);
}
```

Checking existence and reading data are two separate operations. If data can change concurrently, the result of `contains` does not guarantee that an immediate subsequent read will succeed. In typical flows, you can call `findById` directly and handle a `null` result to avoid an extra access round-trip.

Direct lookup is appropriate when the ID is already available from a URL, a message, a reference relationship, or the result of an earlier operation. For example, a `GET /products/{id}` API typically passes `{id}` into `findById`.

```java
@GetMapping("/products/{id}")
public ResponseEntity<Product> getProduct(@PathVariable String id) {
    Product product = productLookupService.findProduct(id);
    return product == null
            ? ResponseEntity.notFound().build()
            : ResponseEntity.ok(product);
}
```

This controller snippet only illustrates how to handle the result. In a real application, mapping `null` to a business error or a `404` response can be moved into a shared exception handler.

## 3. Property-Based Search with Criteria and Query

When the user only supplies conditions such as status or category, the IDs of matching entities are not yet known. In that case, use a query on mapped properties.

Spring Data KeyValue provides `Criteria`, `Query`, and `KeyValueQuery` to express search conditions. Example of finding all active products:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.data.keyvalue.core.query.Query;

public Iterable<Product> findActiveProducts(KeyValueTemplate template) {
    Query criteriaQuery = new Query(
            Criteria.where("status").is("ACTIVE")
    );

    KeyValueQuery<?> query = new KeyValueQuery<>(criteriaQuery);
    return template.find(query, Product.class);
}
```

In this example:

1. `Criteria.where("status")` specifies the property to inspect.
2. `.is("ACTIVE")` sets the value-matching condition.
3. `Query` wraps the condition expression.
4. `KeyValueQuery` adapts the query to the form used by KeyValue operations.
5. `find(query, Product.class)` executes the search within `Product`'s keyspace and returns matching entities.

Multiple conditions can be combined when tighter filtering is needed. For instance, retrieving only products that have status `ACTIVE` and belong to category `BOOKS`:

```java
Criteria criteria = Criteria.where("status").is("ACTIVE")
        .and("category").is("BOOKS");

Query criteriaQuery = new Query(criteria);
Iterable<Product> products = template.find(
        new KeyValueQuery<>(criteriaQuery), Product.class
);
```

The name passed to `Criteria.where(...)` is the entity property name according to mapping metadata, not automatically a SQL table column name. When renaming a property or changing mapping, review all queries that reference that property.

### When to Use Property Queries?

Property queries suit filtering screens, admin searches, or tasks that need a set of entities matching certain conditions. For example:

- Retrieve all products with `status` equal to `ACTIVE`.
- Retrieve products belonging to a specific `category`.
- Combine status and category to narrow results.

Do not assume that every adapter supports the same set of operators, comparison semantics, or nested property handling. The query syntax may look identical at the Spring Data layer, while execution capabilities and optimization depend on the configured adapter and query engine.

## 4. Using Repositories to Express Domain Queries

If the application already uses Spring Data repositories, common queries can be declared as methods following naming conventions. For a key-value repository, for example:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Iterable<Product> findByStatus(String status);

    Iterable<Product> findByCategoryAndStatus(
            String category,
            String status
    );
}
```

`KeyValueRepository<Product, String>` declares the entity type and ID type. The name `findByStatus` expresses a query on the `status` property; `findByCategoryAndStatus` combines two conditions. This declaration style lets the service layer call a domain-meaningful method rather than assembling queries everywhere.

Usage example:

```java
public Iterable<Product> listActiveBooks(ProductRepository repository) {
    return repository.findByCategoryAndStatus("BOOKS", "ACTIVE");
}
```

Repositories must be enabled and wired with the appropriate adapter configuration in the application. Method-name parsing, supported operators, and execution semantics still depend on the Spring Data KeyValue configuration in use. For a complex query or when explicit control over the expression is required, you can choose the `KeyValueTemplate` and `Criteria` API.

## 5. Comparing the Two Access Approaches

| Criterion | Key-based lookup | Property-based search |
|---|---|---|
| Input | ID and entity type | Properties and conditions |
| Typical result | One entity or none | Zero, one, or many entities |
| Representative API | `findById`, `contains` | `find` with `KeyValueQuery`; repository query methods |
| Purpose | Retrieve an object with a known identifier | Find objects by descriptive data |
| Required data structure | Key-to-value mapping | Mechanism for evaluating conditions on properties |
| Points to verify | ID type, keyspace, missing-record case | Valid property, supported operators, filtering cost |

With a Map-backed adapter, key-based access generally leverages the map structure to locate an element by key. By contrast, property-based search typically inspects values in the keyspace to identify matching elements unless the adapter has a dedicated indexing or optimization mechanism. Therefore, do not assume every property query costs the same as an ID lookup.

## 6. Designing When a Property Is Queried Frequently

Suppose the system frequently searches for products by `category`. There are three main design approaches:

1. **Accept filtering queries:** suitable when the number of entities is small, search frequency is low, or the adapter executes queries fast enough.
2. **Use that property as the key:** suitable only if every value is unique and stable. If multiple products share a category, category cannot replace each product's ID.
3. **Create a secondary index or choose an adapter with index support:** suitable when property queries are a frequent path and data volume is large enough for scan cost to matter.

If maintaining a secondary index manually, the application must update the index in sync with primary data whenever entities are added, modified, or deleted. For example, when a product's `category` changes, its ID must be removed from the old category group and added to the new group. If only one side is updated, search results may include stale IDs or miss products. Clearly define error handling between the two updates, a recovery strategy, and the ability to rebuild the index.

In an application using the Map adapter for learning or experimentation, property queries help illustrate data filtering. However, do not extrapolate that an in-memory Map model will have the same performance, durability, or query capabilities as a dedicated key-value system in production.

## 7. Common Pitfalls

**Using a regular property as if it were the ID.** `findById("BOOKS", Product.class)` only looks for an entity whose ID is `BOOKS`; it does not find all products with `category = "BOOKS"`. To filter by category, use a query or repository method.

**Passing the wrong ID type.** The ID type declared in the repository and the value type passed for lookup must match. If the entity uses a `String` ID, normalize the input before calling the API.

**Assuming a property query always returns one result.** A condition such as `status = ACTIVE` often matches multiple entities. If business rules require uniqueness, express and enforce that uniqueness rule in the model or an appropriate storage mechanism.

**Assuming automatic indexes exist for every property.** Being searchable does not mean the adapter has built an index. Evaluate cost based on the actual adapter type, item count, and query frequency.

**Ignoring the not-found case.** `findById` may return no entity. The caller must decide explicitly whether that is a normal outcome, a business error, or an HTTP `404` response.

**Using a query incompatible with the adapter.** An expression may be valid at the API level while a specific adapter has limits on operators, data types, or property handling. Verify behavior against the adapter's documentation and integration tests using the exact deployed configuration.

## 8. Workflow for Choosing an API

When implementing a data-read requirement, you can follow this sequence:

1. Determine whether the entity's ID is already known.
2. If the ID is known, use `findById(id, Entity.class)` and handle the missing case.
3. If only property conditions are known, use `Criteria`/`KeyValueQuery` or a repository query method.
4. Determine how many items the result may contain; do not assume a filter condition is unique.
5. Check query cost with the actual adapter. If a property is queried frequently, consider a secondary index or an adapter with index support.
6. Test cases with results, no results, multiple results, and data changing during querying.

Key-based lookup is the natural choice when the identifier is known. Property-based search is the choice when the requirement is expressed through descriptive data. Selecting the right mechanism keeps code expressive of intent and aligns the key-value model with the characteristics of the adapter in use.
