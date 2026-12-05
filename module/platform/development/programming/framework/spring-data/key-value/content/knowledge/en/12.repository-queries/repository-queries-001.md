# Principles of Query Derivation from Method Names

Spring Data can generate queries from repository method names. Instead of writing a query manually for each operation, you declare methods such as `findByCategoryAndActive` or `findByPriceGreaterThan`; Spring Data parses the name, identifies the entity properties, reads the parameters, and builds the corresponding query condition.

With `SPRING_DATA_KEY_VALUE`, this mechanism lets a repository express finding entities by attributes in a key-value store. The method name describes the search condition; the configured adapter and query engine are responsible for executing that condition. Therefore, you need to understand both the naming rules and the adapter's limitations, especially when using Map-backed storage.

## 1. Basic Structure of Method Names

A derived query typically has the structure:

```text
<prefix><subject>By<predicate><OrderBy>
```

- **Prefix** indicates the operation type, such as `find`, `read`, `get`, `query`, `count`, `exists`, or `delete`.
- **Subject** is an optional descriptive part before `By`. This part is often used to make the method name more readable.
- **`By`** marks the start of the filter condition.
- **Predicate** describes the property and comparison operator.
- **`OrderBy`** (if present) describes the result ordering.

Example:

```java
List<Product> findByCategoryAndActive(String category, boolean active);
```

Spring Data parses the name above as follows:

1. `find` is the search prefix.
2. `By` starts the condition part.
3. `Category` is the first property.
4. `And` combines the second condition.
5. `Active` is the second property.
6. The two parameters are bound to `category` and `active`, respectively.

The property names in the method must match the entity model according to Spring Data's property resolution rules. A property name is neither a keyspace name nor an SQL column name.

## 2. Entity and Repository Examples

Suppose an application manages products:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private String sku;
    private boolean active;
    private long price;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            String category,
            boolean active,
            long price
    ) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.active = active;
        this.price = price;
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

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public boolean isActive() {
        return active;
    }

    public long getPrice() {
        return price;
    }
}
```

The repository can declare multiple queries by name:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByCategory(String category);

    List<Product> findByCategoryAndActive(
            String category,
            boolean active
    );

    List<Product> findByPriceGreaterThan(long minPrice);

    List<Product> findByPriceBetween(long minPrice, long maxPrice);

    List<Product> findByNameContaining(String keyword);

    List<Product> findByCategoryOrderByPriceAscNameAsc(String category);

    Optional<Product> findBySku(String sku);
}
```

`findBySku` should only return `Optional<Product>` if `sku` is guaranteed to be unique by data rules. If the condition can match multiple products, use `List<Product>` or `Iterable<Product>` to accurately represent the possible number of results.

In a real project, the repository needs to be enabled with the corresponding adapter configuration, such as `@EnableMapRepositories` when using Map repositories. That configuration helps Spring discover the interface; method names are parsed to create queries when the repository is initialized.

## 3. Prefixes and the Descriptive Part Before By

Common prefixes include:

| Prefix | Typical Meaning |
|---|---|
| `findBy` | Find one or more entities |
| `readBy` | Read entities matching a condition |
| `getBy` | Get entities matching a condition |
| `queryBy` | Execute a query |
| `countBy` | Count entities matching a condition |
| `existsBy` | Check whether an entity matching a condition exists |
| `deleteBy` / `removeBy` | Delete entities matching a condition |

Search prefixes such as `find`, `read`, `get`, and `query` generally have the same filtering semantics; the return type determines how the caller receives the results. The `count`, `exists`, and `delete` prefixes express different intents. Support for each query type and return type must be verified against the Spring Data KeyValue version and adapter in use.

The subject part before `By` can contain descriptive words, for example:

```java
List<Product> findProductsByCategory(String category);
```

In this example, `Products` makes the method name easier to understand; the condition still starts at `ByCategory`. Words such as `Distinct`, `First`, or `Top` have special meanings in Spring Data conventions, but their actual applicability must be compatible with the store module's query method implementation. Do not add them merely to make the method name look clearer.

## 4. Resolving Properties from Method Names

Spring Data uses the entity's metadata to find the property specified in the predicate. For example:

```java
List<Product> findByCategory(String category);
```

`Category` resolves to the `category` property of `Product`. If the entity renames the property to `productType`, the method must be changed to `findByProductType(...)`; otherwise, Spring Data cannot resolve the property name.

For nested properties, a property path can be used:

```java
List<Order> findByCustomerAddressZipCode(String zipCode);
```

This example requires the `Order` entity to have the property path `customer.address.zipCode`. If property names are ambiguous, an underscore can explicitly mark path boundaries:

```java
List<Order> findByCustomer_Address_ZipCode(String zipCode);
```

In Spring Data's property resolution convention, `_` is used to separate nested path segments. Therefore, you should avoid naming properties with underscores if you want to use clear derived queries.

The Java property name is the basis for resolution. If the entity has `private String productCode;`, the method must use `findByProductCode(...)`, even if the adapter or an external system stores the value under a different name.

## 5. Common Condition Operators

When no operator is specified at the end of a property, Spring Data generally treats the condition as an equality comparison. You can append keywords to express comparison operators:

| Keyword | Example | Meaning |
|---|---|---|
| `Is`, `Equals` | `findByCategoryIs(...)` | Equal to the parameter value |
| `Not` | `findByCategoryNot(...)` | Not equal to the parameter value |
| `GreaterThan` | `findByPriceGreaterThan(...)` | Greater than |
| `GreaterThanEqual` | `findByPriceGreaterThanEqual(...)` | Greater than or equal to |
| `LessThan` | `findByPriceLessThan(...)` | Less than |
| `LessThanEqual` | `findByPriceLessThanEqual(...)` | Less than or equal to |
| `Between` | `findByPriceBetween(...)` | Within a range between two values |
| `In` | `findByCategoryIn(...)` | Contained in a set of values |
| `NotIn` | `findByCategoryNotIn(...)` | Not contained in a set of values |
| `Containing` | `findByNameContaining(...)` | Contains a matching string or element |
| `StartingWith` | `findByNameStartingWith(...)` | Starts with the value |
| `EndingWith` | `findByNameEndingWith(...)` | Ends with the value |
| `IsNull` | `findByDescriptionIsNull()` | Property value is null |
| `IsNotNull` | `findByDescriptionIsNotNull()` | Property value is not null |
| `True`, `False` | `findByActiveTrue()` | Boolean property is true or false |

These are common keywords in Spring Data query conventions. Not every store module or adapter implements all operators with the same semantics. In particular, `Like`, case-insensitive matching, collection operators, and nested properties must be verified with the specific query creator/adapter before being used in business logic.

Examples of several filter methods:

```java
import java.util.Collection;

List<Product> findByPriceGreaterThanEqual(long minPrice);

List<Product> findByPriceBetween(long minPrice, long maxPrice);

List<Product> findByCategoryIn(Collection<String> categories);

List<Product> findByActiveTrue();
```

Method parameters are bound to conditions in the order they appear. The number and types of parameters must match the property and operator. For `Between`, there are two boundary values; for `In`, the parameter is typically a collection or an array of values.

## 6. Combining Conditions with And and Or

You can combine multiple conditions using `And` and `Or`:

```java
List<Product> findByCategoryAndActive(String category, boolean active);

List<Product> findByCategoryOrName(String category, String name);

List<Product> findByCategoryAndActiveOrNameContaining(
        String category,
        boolean active,
        String keyword
);
```

In the last example, the predicate structure is split into `Or` groups; each group can contain multiple `And` parts. The condition can be read as:

```text
(category = ? AND active = ?) OR (name contains ?)
```

Therefore, when an expression has multiple branches, name the method so that readers can recognize the condition groups. If the predicate becomes too long or its grouping order is hard to determine, consider using `KeyValueTemplate` with `Criteria` to express the condition more clearly, if the adapter supports that query.

## 7. Sorting Results with OrderBy

`OrderBy` lets you declare static ordering directly in the method name:

```java
List<Product> findByCategoryOrderByPriceAsc(String category);

List<Product> findByCategoryOrderByPriceDescNameAsc(String category);
```

- `Asc` sorts in ascending order.
- `Desc` sorts in descending order.
- Multiple properties can be chained to form secondary sort criteria.

The second example sorts by price descending; if two products have the same price, they are sorted by name ascending. Result ordering is only guaranteed when the query method and adapter actually support that sort clause. With Map-backed storage, you must not assume that the Map inherently preserves order by name or price. Check the behavior on the configured adapter.

If you need flexible ordering chosen by the caller, consider a `Sort` parameter or the sorting API supported by the repository/store module. Do not assume all KeyValue repositories provide the same dynamic paging and sorting capabilities.

## 8. Return Types Must Match the Result Cardinality

The return type is part of the query method contract:

| Return Type | Use When |
|---|---|
| `List<Product>` / `Iterable<Product>` | There may be zero, one, or many entities |
| `Optional<Product>` | There is at most one matching entity |
| `Product` | The application accepts the single-value return rules of the query implementation |
| `long` | Count query, if supported by the prefix/adapter |
| `boolean` | Existence check query, if supported by the prefix/adapter |

Do not use `Optional<Product>` for conditions that may match multiple products. If a single-result query encounters multiple results, Spring Data may throw an incorrect result size error. For a list query with no matches, an empty collection is normally a valid result.

Core CRUD methods such as `findById`, `existsById`, and `deleteById` have reserved meanings in a repository. `findById(ID)` is the repository's identifier method and accesses the property annotated with `@Id`. If an entity has a business property named `id` while the identifier property has a different name, `findById` is still reserved for the identifier key. To query the business property, use a name with a descriptive part before `By`, such as `findProductById(String id)`.

## 9. Method Names Are Not Performance Guarantees

Derived queries describe conditions through method names; they do not automatically create indexes for every property. With the Map adapter, ID lookups can use the Map key directly, whereas queries by `category`, `price`, or `name` typically have to inspect entities in the keyspace if the adapter has no secondary index.

Therefore:

1. Use `findById` when the ID is already known.
2. Use derived queries for readable property conditions that are supported by the adapter.
3. Check the data volume and filtering cost when a query is called frequently.
4. If a property needs to be searched at scale, evaluate secondary indexes or an adapter with appropriate query capabilities.
5. Do not infer that a method name containing `OrderBy` or `Containing` will automatically perform well; verify how the adapter executes it.

For a complex predicate, `KeyValueTemplate` and `Criteria` can make the condition clearer than a long method name. Both approaches depend on the query execution capabilities of the adapter in use.

## 10. Common Mistakes

**Misspelling property names.** `findByProductType` is only valid if the entity has a `productType` property. Verify property names in the entity and how nested properties are resolved.

**Missing or extra parameters.** Each condition part requires a corresponding parameter, except self-valued keywords such as `True`, `False`, `IsNull`, or `IsNotNull`. Match the parameter count and types to the predicate.

**Using `findById` to search a business property named `id`.** This is a reserved CRUD name for the identifier property. Use a descriptive subject, such as `findProductById`, to avoid conflicts.

**Using a single-value return type for a non-unique condition.** If multiple entities can match, use `List` or `Iterable`; only use `Optional` when data rules guarantee at most one result.

**Assuming every keyword is supported by the adapter.** Operator support and data type handling depend on the query creator and adapter. Verify the keywords you need with integration tests against the real configuration.

**Creating overly long method names.** Multiple `And`/`Or` branches make predicates hard to read and error-prone. Switch to `Criteria`/`KeyValueTemplate` when the condition requires complex expression.

**Assuming derived queries always use indexes.** Method names do not create indexes. Evaluate how the adapter executes the query and consider secondary indexes if needed.

## 11. Query Method Design Process

When adding a query to a repository, follow these steps:

1. Identify the entity and properties to filter by.
2. Choose an appropriate prefix such as `find`, `count`, or `exists`.
3. Add `By` and write the predicate using Java property names.
4. Choose the operator for each property, such as default equality, `GreaterThan`, `Between`, or `In`.
5. Combine conditions with `And`/`Or` and verify predicate grouping.
6. Add `OrderBy` if results require a fixed order and the adapter supports it.
7. Choose the return type based on the possible result cardinality.
8. Test the method with data that yields matches, no matches, multiple matches, and boundary values.
9. Evaluate query cost on the actual adapter; do not assume properties are indexed.

When a method name accurately reflects the properties, operators, and result cardinality, the repository becomes a readable API for the business layer. When a condition exceeds what can be clearly expressed by name, switch to the appropriate Spring Data KeyValue query API and verify that the adapter supports that query approach.
