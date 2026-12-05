# Combining Comparison, Logical, and Null-Check Conditions

Spring Data KeyValue allows describing queries using **Query** and **Criteria**. Criteria defines conditions on entity properties, such as equals, greater than, less than, or equals null. Multiple conditions can be combined with AND or OR logic. Then, **KeyValueTemplate** takes the Query and entity type and asks the adapter to find matching records.

The query syntax can stay consistent across adapters, but the execution capability and cost of each operator depend on the adapter and query engine. With MapKeyValueAdapter, searching may need to iterate over objects in memory; do not assume queries have the performance of an indexed database.

## Objectives

After this lesson, you will be able to:

- Distinguish Query and Criteria in Spring Data KeyValue.
- Write equality, greater-than, less-than, and range comparison conditions.
- Combine multiple conditions with AND and OR.
- Check whether a property is null or non-null.
- Pass a Query to KeyValueTemplate to find entities.
- Recognize how data types, null values, and adapter capabilities affect query results.

## 1. What Are the Roles of Query and Criteria?

The two core classes in KeyValue querying are:

| Component | Role |
|---|---|
| **Criteria** | Describes conditions on one or more entity properties. |
| **Query** | Encapsulates Criteria and query metadata to pass to the template. |
| **KeyValueTemplate** | Accepts the Query and entity type and delegates execution to the adapter. |
| **KeyValueAdapter** | Performs searches according to the query capabilities supported by its implementation. |

For example, the Product entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private String status;
    private String description;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            BigDecimal price,
            String status,
            String description) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.status = status;
        this.description = description;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public String getStatus() {
        return status;
    }

    public String getDescription() {
        return description;
    }
}
~~~

The entity is mapped to the **products** keyspace. Conditions on price, status, and description target value properties. Querying by these properties differs from `findById`, which looks up directly by key.

## 2. Creating a Simple Query

Criteria starts with a property name:

~~~java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.Query;

Query query = new Query(
    Criteria.where("status").is("ACTIVE")
);
~~~

Reading results via the template:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;

List<Product> products =
    operations.find(query, Product.class);
~~~

In this example:

- `Criteria.where("status")` selects the property to check.
- `.is("ACTIVE")` sets the equality condition.
- `new Query(...)` wraps the condition.
- `find(query, Product.class)` requests matching Products.

The entity type `Product.class` supplies metadata so the template can determine the keyspace. The Query specifies conditions on the values of entities within that keyspace.

## 3. Comparison Operators

Criteria supports common comparison operators. The following examples illustrate conditions on the BigDecimal property price:

| Operator | Meaning | Example |
|---|---|---|
| `is(value)` | Equal to value | `is(new BigDecimal("100"))` |
| `isNot(value)` | Not equal to value | `isNot(new BigDecimal("100"))` |
| `gt(value)` | Greater than | `gt(new BigDecimal("100"))` |
| `gte(value)` | Greater than or equal to | `gte(new BigDecimal("100"))` |
| `lt(value)` | Less than | `lt(new BigDecimal("500"))` |
| `lte(value)` | Less than or equal to | `lte(new BigDecimal("500"))` |
| `between(from, to)` | Within range | `between(min, max)` |
| `in(values)` | In a set of values | `in("ACTIVE", "PENDING")` |
| `notIn(values)` | Not in a set of values | `notIn("DELETED", "BLOCKED")` |

Example finding products priced at 100,000 or higher:

~~~java
Query query = new Query(
    Criteria.where("price").gte(new BigDecimal("100000"))
);

List<Product> result =
    operations.find(query, Product.class);
~~~

Finding products within a price range:

~~~java
Query query = new Query(
    Criteria.where("price").between(
        new BigDecimal("100000"),
        new BigDecimal("500000")
    )
);
~~~

When comparing monetary amounts, use BigDecimal consistently for both the field and the query value. Avoid comparing a BigDecimal property with a String or Double value, because incompatible types can produce wrong query results or fail on the adapter.

## 4. Combining Conditions with AND

AND requires every condition in the group to be true. You can chain conditions with `.and("property")`:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .and("price").gte(new BigDecimal("100000"))
);
~~~

This condition is equivalent to:

~~~text
status = "ACTIVE"
AND
price >= 100000
~~~

A product matches only if it has status ACTIVE and price greater than or equal to 100,000.

You can add conditions across multiple properties:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .and("price").gte(new BigDecimal("100000"))
        .and("name").is("Mechanical keyboard")
);
~~~

When reading a query, verify clearly which property each condition applies to. A common mistake is chaining conditions on the wrong field or mistakenly using a storage attribute name instead of the Java property name mapped by the query engine.

## 5. Combining Conditions with OR

OR allows either condition to be satisfied. For example, finding products with status ACTIVE or PENDING:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .or("status").is("PENDING")
);
~~~

Logical condition:

~~~text
status = "ACTIVE"
OR
status = "PENDING"
~~~

AND and OR express two different requirements:

| Logic | Matches When |
|---|---|
| AND | All conditions are true |
| OR | At least one condition is true |

When a query combines multiple condition groups, check how Criteria represents grouping and the evaluation order supported by the query engine. Do not assume an arbitrary chain of AND/OR calls automatically has the logical grouping your business rule intends. For complex expressions, split the query into clear groups and verify them with sample data.

## 6. Checking for Null Values

A property may have no value. For the String property `description`, you can create a condition checking for null:

~~~java
Query query = new Query(
    Criteria.where("description").is(null)
);
~~~

To find non-null properties:

~~~java
Query query = new Query(
    Criteria.where("description").isNot(null)
);
~~~

These examples check the property's value within the capabilities of the Criteria and query engine in use. Distinguish carefully between:

- **Null:** the property has a null value.
- **Non-null:** the property has a value other than null.
- **Missing:** the data structure does not contain that property or field.

For standard Java entities, properties are declared on the class and can hold a null value. The concept of a missing field usually only matters when an adapter stores dynamic structures such as a Map or document. Do not assume null and missing are treated as the same state across every adapter.

If the application needs to distinguish null from missing, check the existence operators and semantics supported by the adapter. With MapKeyValueAdapter storing Java objects, verify how mapping handles null properties before relying on this distinction in business logic.

### Example: Finding Products Without a Description

~~~java
Query query = new Query(
    Criteria.where("description").is(null)
);

List<Product> productsWithoutDescription =
    operations.find(query, Product.class);
~~~

Example finding products that have a description:

~~~java
Query query = new Query(
    Criteria.where("description").isNot(null)
);

List<Product> productsWithDescription =
    operations.find(query, Product.class);
~~~

Do not use an empty string `""` in place of null if business logic distinguishes the two states. An empty string is still a String value; null indicates the absence of a referenced value.

## 7. Combining Comparison, Logical, and Null Conditions

Suppose the business requirement is to find active products priced at least 100,000 that have a description:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .and("price").gte(new BigDecimal("100000"))
        .and("description").isNot(null)
);

List<Product> products =
    operations.find(query, Product.class);
~~~

The condition can be read as:

~~~text
status = "ACTIVE"
AND price >= 100000
AND description IS NOT NULL
~~~

Another query needs to find products in one of two statuses:

~~~java
Query query = new Query(
    Criteria.where("status").is("ACTIVE")
        .or("status").is("PENDING")
);
~~~

You can keep combining conditions if the Criteria API and adapter support the desired expression. For a logical requirement such as:

~~~text
(status = "ACTIVE" OR status = "PENDING")
AND price >= 100000
AND description IS NOT NULL
~~~

explicitly express the OR group and AND group according to the API of your Spring Data version. If unsure about grouping, split into simpler queries or write tests to verify the results instead of relying on chaining order.

## 8. Executing Queries via KeyValueTemplate

A service can encapsulate queries so controllers or business layers do not have to build Criteria themselves:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class ProductSearchService {

    private final KeyValueOperations operations;

    public ProductSearchService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public List<Product> findActiveProductsWithDescription() {
        Query query = new Query(
            Criteria.where("status").is("ACTIVE")
                .and("price").gte(new BigDecimal("100000"))
                .and("description").isNot(null)
        );

        return operations.find(query, Product.class);
    }
}
~~~

Execution flow:

~~~mermaid
flowchart TD
    A["Service creates Criteria"] --> B["Wrap into Query"]
    B --> C["KeyValueTemplate.find(query, Product.class)"]
    C --> D["Read Product metadata"]
    D --> E["Resolve keyspace products"]
    E --> F["Delegate query to adapter"]
    F --> G["Return matching Product list"]
~~~

The template is responsible for connecting the query with the keyspace and entity type. The adapter is responsible for executing the conditions according to its implementation capabilities.

## 9. Data Types and Adapter Limitations

A query can be syntactically valid yet fail to return the expected results if the data types or semantics do not match.

**Mismatched type comparison.** The price field is BigDecimal, but Criteria receives a String. Pass a value of the matching type.

**Wrong property name.** Criteria uses entity property names. Check the field and mapping metadata before running the query.

**Confusing null and missing.** Null is a value; missing can be a separate state in certain dynamic structures. Adapters may handle the two cases differently.

**Assuming all adapters support all operators.** Adapters and query engines may support different operator sets. Verify comparison, logical, and null operators on the actual implementation.

**Assuming queries always use indexes.** The Map adapter may iterate through objects in memory to evaluate Criteria. Cost depends on the number of entities and how the query engine executes.

**Unclear logical grouping.** When a query mixes AND and OR, verify condition grouping so results do not exceed the intended business scope.

When switching from the Map adapter to another adapter, re-run key query tests. Using the same Criteria does not guarantee every adapter has identical semantics for null, data types, or extended operators.

## 10. Self-Check

1. What roles do Criteria and Query play in Spring Data KeyValue?
2. How does `gte(100000)` differ from `gt(100000)`?
3. When should two conditions be combined with AND versus OR?
4. What do `is(null)` and `isNot(null)` express?
5. How does null differ from an empty string?
6. Why should you not assume null and missing share the same semantics across every adapter?
7. Why is it important to verify condition grouping when combining AND and OR?
8. Why might a query on the Map adapter have to scan many entities in memory?

**Answer hints:** Criteria describes conditions, Query wraps conditions; gte includes the boundary value while gt does not; AND requires all conditions to be true whereas OR requires only one; is(null) checks for null and isNot(null) checks for non-null; an empty string is a String value; missing depends on storage structure and adapter; logical grouping must match business precedence; the Map adapter may have to scan objects to evaluate queries.

## Conclusion

Spring Data KeyValue uses Criteria to describe conditions and Query to wrap queries sent to KeyValueTemplate. You can combine comparisons, AND, OR, and null checks to express search requirements on entities. Use exact property names and data types, distinguish null from missing, verify logical grouping, and check the operator set supported by your adapter before relying on a query in production logic.
