# String, Comparison, and Collection Conditions: QueryCreator Support Scope

Spring Data KeyValue allows declaring repository queries using method names. This mechanism is commonly called *query derivation*: Spring parses names such as `findByNameContaining` or `findByPriceGreaterThan`, translates the name segments into conditions, and delegates the query to a query engine.

For Map repositories, repositories run on **KeyValueTemplate**. Since Spring Data KeyValue 3.3.1, `@EnableMapRepositories` provides QueryCreator configuration, and the current API documentation sets `PredicateQueryCreator` as the default. QueryCreator and QueryEngine must be compatible: QueryCreator produces a condition representation that QueryEngine can execute. Therefore, you should not treat the entire general Spring Data query derivation keyword list as guaranteed to be supported by every KeyValue configuration.

## Objectives

After this lesson, you will be able to:

- Explain how repository method names are parsed into conditions.
- Write derived queries for string matching and pattern matching.
- Write numeric comparison and range conditions.
- Query properties against sets of values using `In` and `NotIn`.
- Combine conditions with `And` and `Or`.
- Distinguish Spring Data's general keyword list from the scope supported by a specific QueryCreator and QueryEngine.
- Verify queries against the exact Spring Data version and adapter of your application.

## 1. How Is a Method Name Turned into a Query?

A derived query goes through these conceptual steps:

~~~mermaid
flowchart TD
    A["Repository method name"] --> B["PartTree parses the name"]
    B --> C["Parts: property + operator"]
    C --> D["QueryCreator creates conditions"]
    D --> E["QueryEngine executes"]
    E --> F["KeyValueTemplate / adapter"]
    F --> G["Entity results"]
~~~

Example:

~~~java
List<Product> findByNameContaining(String fragment);
~~~

Spring parses the method name into:

- Subject: `find`, indicating a read operation.
- Property: `name`, a property of Product.
- Predicate: `Containing`, a condition that the string contains the passed substring.
- Parameter: `fragment`, the value used for the condition.

`PartTree` validates property names against the domain class and splits the predicate into parts. QueryCreator turns these parts into a query expression. QueryEngine receives the expression to execute against the corresponding data region.

### Map Repository Configuration

Map repositories sit on top of KeyValueTemplate. A basic configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class MapRepositoryConfiguration {
}
~~~

The package must contain the repository interfaces to be scanned. Map repositories use the template and query engine configuration set up by Spring Data or supplied by the application.

## 2. Entity and Repository Used in Examples

The examples use a Product entity with string, numeric, and tag-set properties:

~~~java
import java.math.BigDecimal;
import java.util.Set;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private BigDecimal price;
    private String status;
    private Set<String> tags;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            String category,
            BigDecimal price,
            String status,
            Set<String> tags) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
        this.status = status;
        this.tags = tags;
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

    public BigDecimal getPrice() {
        return price;
    }

    public String getStatus() {
        return status;
    }

    public Set<String> getTags() {
        return tags;
    }
}
~~~

Repository:

~~~java
import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByNameContaining(String fragment);

    List<Product> findByNameStartingWith(String prefix);

    List<Product> findByNameEndingWith(String suffix);

    List<Product> findByNameLike(String pattern);

    List<Product> findByPriceGreaterThan(BigDecimal price);

    List<Product> findByPriceGreaterThanEqual(BigDecimal price);

    List<Product> findByPriceLessThan(BigDecimal price);

    List<Product> findByPriceBetween(
        BigDecimal minimum,
        BigDecimal maximum
    );

    List<Product> findByStatusIn(Collection<String> statuses);

    List<Product> findByStatusNotIn(Collection<String> statuses);

    List<Product> findByStatusAndCategory(
        String status,
        String category
    );

    List<Product> findByStatusOrCategory(
        String status,
        String category
    );
}
~~~

Each method illustrates a naming pattern. Before adopting them in an application, verify that the corresponding operator is supported by the QueryCreator and QueryEngine of the version in use.

## 3. String Conditions

Common string predicates:

| Keyword in method name | Meaning | Example |
|---|---|---|
| `Containing` | String contains the passed substring | `findByNameContaining("phone")` |
| `StartingWith` | String starts with the prefix | `findByNameStartingWith("Key")` |
| `EndingWith` | String ends with the suffix | `findByNameEndingWith("Pro")` |
| `Like` | Matches against a pattern | `findByNameLike("Key*")` |
| No operator suffix | Exact match | `findByName("Keyboard")` |

Example:

~~~java
List<Product> matches =
    products.findByNameContaining("phone");
~~~

With `Like`, the pattern is interpreted by the query engine. For example, the Spring Data KeyValue project documentation uses the pattern `Oli*` to find names starting with `Oli`. Do not automatically replace wildcards with SQL syntax like `%` without verifying the engine's semantics.

### Distinguishing Like and Containing

- `Containing` expresses the requirement to find a substring inside a string value.
- `Like` takes a matching pattern.
- `StartingWith` and `EndingWith` explicitly specify the position of the segment to match.

Choose keywords that reflect the query intent. If you need complex string matching rules, consider using a query API or a custom QueryCreator instead of cramming all rules into the method name.

### Case Sensitivity

Do not assume every adapter handles case sensitivity the same way. Spring Data provides general modifiers such as `IgnoreCase` and `AllIgnoreCase`, yet the query derivation documentation also advises checking keywords per specific store. Use these modifiers only after confirming that your current QueryCreator and QueryEngine support them.

## 4. Comparison Conditions

For numeric properties like `price`, method names can express comparison operators:

| Keyword | Meaning | Example |
|---|---|---|
| `GreaterThan` | Greater than | `findByPriceGreaterThan(value)` |
| `GreaterThanEqual` | Greater than or equal to | `findByPriceGreaterThanEqual(value)` |
| `LessThan` | Less than | `findByPriceLessThan(value)` |
| `LessThanEqual` | Less than or equal to | `findByPriceLessThanEqual(value)` |
| `Between` | Within a range | `findByPriceBetween(min, max)` |

Example:

~~~java
List<Product> premium =
    products.findByPriceGreaterThanEqual(
        new BigDecimal("1000000")
    );
~~~

Searching within a price range:

~~~java
List<Product> range =
    products.findByPriceBetween(
        new BigDecimal("200000"),
        new BigDecimal("800000")
    );
~~~

With `BigDecimal`, pass parameters of the same type for consistent comparisons. Do not substitute strings or binary floating-point numbers if the property is declared as BigDecimal.

### Range Boundaries

The name `Between` expresses a range between two values according to the semantics implemented by the QueryCreator/engine. If business logic depends on whether the two endpoints are inclusive, verify with boundary tests:

- Price equal to minimum.
- Price strictly between minimum and maximum.
- Price equal to maximum.
- Price less than minimum.
- Price greater than maximum.

Do not infer boundary behavior solely from the method name without verifying the actual version and engine.

## 5. Collection Set Queries with In and NotIn

`In` and `NotIn` take a set of values to compare against an entity property.

~~~java
List<Product> selected =
    products.findByStatusIn(
        List.of("ACTIVE", "PENDING")
    );
~~~

Meaning: the Product's status is one of the passed values.

~~~java
List<Product> excluded =
    products.findByStatusNotIn(
        List.of("DELETED", "BLOCKED")
    );
~~~

Meaning: status does not belong to the excluded set of values.

### Parameter Types

`In` methods typically take a Collection or an array of values, depending on the signature and conversion capabilities of the Spring Data version. Use clear, concrete types such as `Collection<String>` or `List<String>` to represent the set of values.

Make sure to test these cases:

- Set with one element.
- Set with multiple elements.
- Empty set.
- Set containing null.
- Entity with a null property.

Empty sets and null elements may have specific semantics in the query engine. Do not assume `In(emptyCollection)` always returns an empty list or `NotIn(emptyCollection)` always returns all records; verify with tests.

### In vs. Containing

These two keywords are easily confused:

| Method name | Meaning |
|---|---|
| `findByStatusIn(statuses)` | The entity's status value belongs to the `statuses` set |
| `findByTagsContaining(tag)` | The entity's `tags` collection contains the `tag` element, if the query creator supports this predicate for collection properties |

`In` typically accepts a collection parameter to compare against a property. `Containing` expresses a value or element contained inside the property, depending on the property type. For collection properties, verify QueryCreator and query engine support before use.

## 6. Combining Conditions with And and Or

Method names can combine multiple predicates:

~~~java
List<Product> activeKeyboards =
    products.findByStatusAndCategory("ACTIVE", "KEYBOARD");
~~~

Equivalent condition:

~~~text
status = "ACTIVE"
AND category = "KEYBOARD"
~~~

With OR:

~~~java
List<Product> selected =
    products.findByStatusOrCategory("ACTIVE", "ACCESSORY");
~~~

Equivalent condition:

~~~text
status = "ACTIVE"
OR category = "ACCESSORY"
~~~

### How PartTree Groups Conditions

PartTree splits the method along OR keywords into `OrPart` groups; parts within each group are combined with AND. Therefore, read the method name structure carefully before using it.

Example:

~~~java
List<Product> findByStatusAndCategoryOrStatusAndPriceGreaterThan(
    String firstStatus,
    String category,
    String secondStatus,
    BigDecimal minimumPrice
);
~~~

This structure can be read as:

~~~text
(status = firstStatus AND category = category)
OR
(status = secondStatus AND price > minimumPrice)
~~~

Long method names can become hard to read and maintain. If a condition has many logical groups, consider a Query API or custom repository to express intent more clearly.

## 7. QueryCreator Support Scope

Spring Data Commons defines a general list of query derivation keywords covering strings, comparisons, collections, nulls, booleans, regex, and specialized predicates. That general list is not a promise that every store or QueryCreator implements all of those keywords.

For Map repositories, current Spring Data KeyValue documentation states:

- Repositories run on KeyValueTemplate.
- The default `PredicateQueryCreator` creates queries and sorts from method names.
- `@EnableMapRepositories` has attributes to configure QueryCreator and QueryEngineFactory.
- QueryEngine must be able to handle the query form produced by QueryCreator.

Since Spring Data KeyValue 3.3.1, the `queryCreator` attribute of `@EnableMapRepositories` allows configuring the QueryCreator; current API documentation sets `PredicateQueryCreator` as the default. On other versions, check the corresponding defaults and APIs rather than assuming they are identical.

### Both Components Must Be Compatible

The two roles can be visualized as follows:

| Component | Responsibility |
|---|---|
| QueryCreator | Parses PartTree and creates condition expressions from method names |
| QueryEngine | Evaluates condition expressions against data in the keyspace |

If an application swaps QueryCreator while keeping a QueryEngine that does not understand the new expression form, queries will fail to execute properly. When customizing one component, configure and test the other component accordingly.

### Do Not Assume Support by Default

General keywords such as `Regex`, `Near`, `Within`, `Exists`, `IsEmpty`, `IgnoreCase`, or `Distinct` must be checked individually. A keyword appearing in Spring Data's general list does not prove that your application's QueryCreator and QueryEngine can execute it.

If a keyword is unsupported or its semantics do not fit, you can use explicit queries via KeyValueTemplate, a custom repository, or an appropriate QueryCreator/QueryEngine.

## 8. Testing Derived Queries with Sample Data

To verify support scope, construct data with predictable results:

Suppose the test injects `KeyValueOperations operations` and `ProductRepository products` from the same application context. Use `insert` to prepare new entities with assigned IDs.

~~~java
operations.insert(new Product(
    "P-01", "Keyboard Pro", "KEYBOARD",
    new BigDecimal("1200000"), "ACTIVE",
    Set.of("wireless", "mechanical")
));

operations.insert(new Product(
    "P-02", "Keyboard Mini", "KEYBOARD",
    new BigDecimal("500000"), "PENDING",
    Set.of("compact")
));

operations.insert(new Product(
    "P-03", "Mouse Pro", "ACCESSORY",
    new BigDecimal("300000"), "ACTIVE",
    Set.of("wireless")
));
~~~

Verify the conditions:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

assertEquals(2, products.findByNameStartingWith("Keyboard").size());

assertEquals(1, products.findByPriceGreaterThan(
    new BigDecimal("500000")
).size());

assertEquals(3, products.findByStatusIn(
    List.of("ACTIVE", "PENDING")
).size());

assertEquals(1, products.findByStatusAndCategory(
    "ACTIVE", "KEYBOARD"
).size());
~~~

This illustrates how to write tests. Adjust assertions to match the actual semantics of the QueryCreator and QueryEngine version used by your project. Add dedicated tests for empty strings, case sensitivity, boundary values, empty collections, nulls, and AND/OR groups.

## 9. Common Mistakes

**Using non-existent property names.** PartTree resolves property paths against the domain class. Check field names and entity getters/metadata.

**Confusing Like with Containing.** Like matches against a pattern; Containing finds a substring inside a string. Check the wildcards used by your engine.

**Passing wrong parameter types.** Comparing a BigDecimal with a String or passing a scalar to an `In` method causes signature mismatches or unexpected handling.

**Assuming In with an empty set.** Test empty Collections and nulls separately; do not guess the outcome.

**Hard-to-read And/Or combinations.** PartTree splits by OrPart and combines parts within each group using AND. Write clearly structured method names and test edge cases.

**Using general keywords without verification.** Keywords in Spring Data Commons documentation may not be supported by a specific store.

**Replacing QueryCreator while forgetting QueryEngine.** Both components must understand the same condition representation.

**Expecting query methods to create indexes automatically.** Derived queries describe conditions; they do not guarantee that the adapter has indexes or low query cost. With the Map adapter, evaluation may require scanning in-memory data.

## 10. Self-Check

1. Which components parse and process a derived query method before it reaches the adapter?
2. How does `findByNameContaining` differ from `findByNameLike`?
3. How does `GreaterThan` differ from `GreaterThanEqual`?
4. What does `findByStatusIn(statuses)` check?
5. What does `Containing` on a collection property mean, and what needs to be checked?
6. How does PartTree combine AND and OR conditions?
7. Why is Spring Data's general keyword list not a guarantee for every QueryCreator?
8. When replacing QueryCreator, why must you check QueryEngine?

**Answer hints:** PartTree parses the method name, QueryCreator creates conditions, QueryEngine executes them; Containing searches for a substring while Like uses a pattern; GreaterThan excludes equal values while GreaterThanEqual includes them; In checks whether the property belongs to the parameter set; Containing on a collection checks element containment if supported by the engine; PartTree splits OrParts and joins Parts within each group with AND; store-specific support varies; QueryEngine must properly handle the expressions produced by QueryCreator.

## References

- [Map Repositories – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [Repository query keywords – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-keywords-reference.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [PredicateQueryCreator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/query/PredicateQueryCreator.html)

## Conclusion

Repository query methods convert method names into conditions via PartTree and QueryCreator, which QueryEngine then executes against KeyValue data. String, comparison, collection, and logical conditions allow writing concise queries, though actual support depends on QueryCreator, QueryEngine, and the Spring Data version. Choose only the keywords you need, verify parameter types, confirm string and collection semantics, and write tests for the right adapter before relying on derived queries in business logic.
