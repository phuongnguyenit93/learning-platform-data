# Parsing Subject, Predicate, and Property Paths

Spring Data parses repository method names into distinct parts, each with its own role. The **subject** indicates the type of operation to perform, the **predicate** describes the filter criteria, and the **property path** identifies the field in the entity to which each condition applies. Understanding how to separate these three parts helps you write readable query methods, avoid ambiguous method names, and know when to verify the adapter's query capabilities.

In `SPRING_DATA_KEY_VALUE`, query methods are declared on a Repository and parsed by Spring Data before executing through the KeyValue infrastructure. Parsing a method name does not guarantee that every condition is supported by the backend or executed efficiently. Actual capabilities also depend on the query engine, `KeyValueAdapter`, and backend in use.

## 1. Basic Structure of a Query Method

A derived query method typically has the form:

```text
<subject>By<predicate><OrderBy...>
```

- **Subject:** placed before the `By` delimiter; identifies the type of query or operation and can include modifiers such as `Distinct`, `Top`, or `First`.
- **Predicate:** placed after `By`; specifies the properties and conditions to apply. Multiple conditions can be combined with `And` or `Or`.
- **OrderBy:** a static ordering clause that can appear at the end of the method name, specifying properties and ascending/descending direction.

Example:

```java
List<Product> findDistinctTop5ByCategory_NameAndActiveTrueOrderByPriceAsc(
        String categoryName
);
```

The method name above can be broken down as follows:

| Part | Value | Meaning |
|---|---|---|
| Subject | `findDistinctTop5` | Query a list, deduplicate results, and limit to at most 5 results |
| Delimiter | `By` | Ends the subject and starts the predicate |
| Predicate | `Category_NameAndActiveTrue` | Category has a name matching the parameter and `active` property is true |
| OrderBy | `PriceAsc` | Sort by `price` ascending |

The method name serves as both the Repository API declaration and the query specification that Spring Data parses.

## 2. Subject: Choosing the Operation Type

The subject starts with a keyword that expresses intent. Common query prefixes include `find`, `read`, `get`, `query`, `search`, and `stream`. Other operations can use `count`, `exists`, `delete`, or `remove`, depending on the capabilities of the repository infrastructure.

Example:

```java
List<Product> findByActiveTrue();
Optional<Product> findBySku(String sku);
boolean existsBySku(String sku);
long countByCategory_Name(String categoryName);
long deleteByActiveFalse();
```

The methods above all share entity-related conditions, but the subject changes the result type or operation:

- `findBy...` finds and returns matching entities.
- `existsBy...` checks whether at least one result exists.
- `countBy...` returns the number of results.
- `deleteBy...` or `removeBy...` requests deletion of entities matching the condition if the query engine supports that operation.

The return type must match the method's semantics. A single result can use `Optional<Product>`; multiple results can use `List<Product>` or a collection type supported by the repository; `exists` typically returns `boolean`, while `count` returns a numeric type.

### Modifiers in the Subject

The subject can contain modifiers to alter how results are retrieved:

| Modifier | Meaning | Example |
|---|---|---|
| `Distinct` | Requests deduplication of results according to query semantics | `findDistinctByCategory_Name(...)` |
| `First` | Limits to the first result | `findFirstByActiveTrue()` |
| `Top` | Limits the maximum number of results; a count can be specified | `findTop5ByActiveTrue()` |

Modifiers are only meaningful when the query infrastructure and adapter execute the corresponding requirement. When limiting results, combine with `OrderBy` or an explicit sort if you need to determine which record counts as "first". Without ordering, do not rely on arbitrary backend order.

## 3. Predicate: Combining Properties and Operators

The predicate starts immediately after `By`. Each condition part consists of a property path and an optional operator suffix.

Example:

```java
List<Product> findByPriceGreaterThan(BigDecimal minPrice);
List<Product> findByPriceBetween(BigDecimal min, BigDecimal max);
List<Product> findByNameContainingIgnoreCase(String text);
List<Product> findBySkuIn(Collection<String> skus);
List<Product> findByDescriptionIsNull();
```

Several common keyword groups in Spring Data query derivation:

| Condition Group | Example Keywords | Interpretation |
|---|---|---|
| Equality | `Is`, `Equals` | Property value equals parameter |
| Comparison | `LessThan`, `LessThanEqual`, `GreaterThan`, `GreaterThanEqual` | Less-than / greater-than comparison, exclusive or inclusive of bounds |
| Range | `Between` | Value lies within the range of two parameters |
| String | `Containing`, `StartingWith`, `EndingWith`, `Like` | Checks whether a string contains, starts with, ends with, or matches a pattern |
| Collection | `In`, `NotIn` | Value is or is not in the parameter set |
| Null | `IsNull`, `IsNotNull` | Checks whether a property is null or not null |
| Boolean | `True`, `False` | Checks a boolean property |
| Inequality | `Not`, `IsNot` | Negates the match according to the data type and query engine |
| Case sensitivity | `IgnoreCase`, `AllIgnoreCase` | Requests case-insensitive string comparison |

These are common keywords of the query method parsing mechanism. Do not assume all keywords are supported across every KeyValue adapter. Before using them in business logic, check your adapter's query engine and test against real data types.

## 4. Combining Conditions with `And` and `Or`

Spring Data uses `And` and `Or` to split a predicate into condition groups. Example:

```java
List<Product> findByCategory_NameAndActiveTrue(String categoryName);

List<Product> findByCategory_NameOrBrand(String categoryName, String brand);

List<Product> findByActiveTrueAndPriceLessThanOrFeaturedTrue(
        BigDecimal maxPrice
);
```

In query derivation, parts joined by `And` belong to the same `OrPart` group; those groups are then combined with `Or`. Thus, the final example is interpreted with the structure:

```text
(active = true AND price < maxPrice) OR (featured = true)
```

Do not read a method name as an arbitrary expression where parentheses can be inserted anywhere. Grouping is determined by the parser. When a Boolean expression is complex, has multiple nested branches, or requires custom parenthesization, a long method name becomes hard to read and verify. Consider an explicit query or a custom repository implementation supported by the adapter.

## 5. Property Paths: From Entity to Nested Fields

A predicate can reference a direct property or a property nested inside another object. Spring Data parses camel case names to traverse paths through the entity's properties.

Suppose the model has the following classes:

```java
public class Product {
    private String id;
    private String name;
    private BigDecimal price;
    private Category category;
}

public class Category {
    private String name;
}
```

To find products by category name, you can declare:

```java
List<Product> findByCategoryName(String categoryName);
```

Spring Data attempts to resolve `CategoryName` to the path `category.name`: taking the `category` property from `Product`, then taking the `name` property from `Category`.

A clearer way to write this is to use an underscore as a path boundary:

```java
List<Product> findByCategory_Name(String categoryName);
```

Here, `_` marks the split point between `category` and `name`. It lets readers see immediately that the query accesses a nested property.

## 6. When Is `_` Needed to Avoid Ambiguity?

Spring Data prioritizes matching a direct property before splitting a camel case name into multiple segments. This can cause ambiguity if an entity has both a flat property and a nested object.

Example:

```java
public class Person {
    private String addressZipCode;
    private Address address;
}

public class Address {
    private String zipCode;
}
```

The method name:

```java
List<Person> findByAddressZipCode(String zipCode);
```

may be resolved to the direct property `addressZipCode`. If the intent is to access `person.address.zipCode`, specify the boundary explicitly:

```java
List<Person> findByAddress_ZipCode(String zipCode);
```

The underscore forces the parser to split at `address` and continue looking for `zipCode` on type `Address`. When a model has closely named properties or a flat field sharing a prefix, using `_` helps prevent the query from targeting the wrong field.

Spring Data uses the underscore as a property path separator. Therefore, you should name Java fields in standard camel case and avoid using `_` in domain property names; if underscores appear in property names, path parsing can become confusing or require framework-specific escaping rules.

## 7. Sorting in Method Names Using `OrderBy`

`OrderBy` adds static sort ordering to a query method. After this keyword comes the property name and direction `Asc` or `Desc`.

```java
List<Product> findByCategory_NameOrderByPriceAsc(String categoryName);

List<Product> findByActiveTrueOrderByCreatedAtDesc();

List<Product> findTop5ByActiveTrueOrderByPriceDesc();
```

The last example finds at most five active products sorted by price descending. Ordering is important when combined with `Top` or `First`, because it determines which results fall within the limit.

If the order needs to change per request, consider a `Sort` parameter or dynamic sorting mechanism supported by the repository/adapter. Verify the adapter's sort execution capabilities; the parser recognizing `OrderBy` does not guarantee that the backend has an index or can sort efficiently.

## 8. Complete Repository Example

With a `Product` entity having `id`, `sku`, `name`, `price`, `active`, and `category.name`, the Repository can declare:

```java
import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    Optional<Product> findBySku(String sku);

    boolean existsBySku(String sku);

    List<Product> findByCategory_NameAndActiveTrue(String categoryName);

    List<Product> findByPriceBetween(
            BigDecimal minPrice,
            BigDecimal maxPrice
    );

    List<Product> findByNameContainingIgnoreCase(String text);

    List<Product> findBySkuIn(Collection<String> skus);

    List<Product> findTop5ByCategory_NameOrderByPriceAsc(
            String categoryName
    );
}
```

These methods show how the three parts are combined:

- `find`, `exists` are the subjects defining the operation type.
- `By` opens the predicate.
- `Category_Name`, `Price`, `Name`, `Sku` are property paths.
- `AndActiveTrue`, `Between`, `ContainingIgnoreCase`, `In` add conditions.
- `Top5` and `OrderByPriceAsc` limit and sort the results.

This is an example of naming and Repository structure. When applying this in an application, verify that the operators are supported by the query engine of the KeyValue adapter in use.

## 9. How to Read and Debug Query Methods

When a query method does not behave as expected, analyze it from left to right:

1. **Find `By`:** identify the boundary between subject and predicate.
2. **Read the subject:** check the operation prefix and modifiers such as `Distinct`, `Top`, or `First`.
3. **Split conditions:** identify `Or` groups and each `And` part inside them.
4. **Find operators:** identify suffixes such as `Between`, `LessThan`, `Containing`, `In`, `IgnoreCase`.
5. **Resolve property paths:** verify that each property exists with the right type in the entity graph; use `_` when ambiguous.
6. **Check sort/limit:** verify whether `OrderBy`, `Top`, or `First` matches the required ordering.
7. **Check the adapter:** confirm that the query engine supports the operator, data type, and nested property path.

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Repository fails to initialize | Method name cannot be parsed or property does not exist | Check subject, `By`, spelling, and type of each property |
| Query targets the wrong field | Camel-case property path is ambiguous | Use `_` to specify the split point explicitly |
| Incorrect filter results | Misunderstood `And`/`Or` grouping or operator suffix | Rewrite the condition structure and test with sample data |
| `Top` returns unexpected items | Missing deterministic sort | Add `OrderBy` or supported dynamic sorting |
| Query parses but fails at runtime | Adapter/query engine does not support the operator or data type | Check adapter capabilities and choose another query approach |
| Query runs slowly | Backend must scan or sort many values | Measure cost, design secondary keys/indexes, or change access patterns |

## 10. Limitations of Query Derivation in Spring Data KeyValue

Method names are a convenient way to declare queries, but they are not a general-purpose query language. When conditions involve many branches, joins, aggregations, or deep optimization requirements, query methods can become long and hard to maintain.

In particular, with KeyValue, the query engine and adapter determine how conditions are executed. A method may be parsed properly while the backend still does not support comparisons, nested properties, sorting, or limits in the desired way. With `MapKeyValueAdapter`, some queries may need to scan values in memory; do not infer that a query method automatically creates an index.

When a query method is no longer clear, consider:

- Using a dedicated Repository method whose name represents a simple business condition.
- Using a query abstraction or custom repository implementation supported by the adapter.
- Preparing secondary keys or data structures to serve frequent read patterns.
- Choosing a backend with suitable query/index support if the business logic requires complex filtering, sorting, or aggregation.

## 11. Key Takeaways

- The subject precedes `By` and specifies the operation type and modifiers; the predicate follows `By` and describes the filter conditions.
- `And` combines conditions within a group; `Or` groups are combined according to Spring Data's parser structure.
- Suffixes such as `Between`, `LessThan`, `Containing`, `In`, and `IgnoreCase` describe operators applied to properties.
- Property paths can traverse nested objects; use `_` to mark boundaries explicitly, such as `Category_Name` or `Address_ZipCode`.
- `OrderBy`, `Top`, and `First` should be read together to understand result ordering and limits.
- The parser understanding a method name does not mean the adapter supports every operator or executes the query efficiently.
- When a method name becomes long, ambiguous, or expresses overly complex logic, use a query/custom implementation suited to the adapter and test against the real backend.
