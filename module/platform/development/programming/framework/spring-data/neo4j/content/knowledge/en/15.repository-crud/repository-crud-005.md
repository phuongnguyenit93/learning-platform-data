# existsById and count

## Lesson Objectives

After this lesson, you will be able to:

- Use `existsById()` to check whether an entity exists by its identifier.
- Distinguish between existence checking and loading an entity with `findById()`.
- Use `count()` and conditional count queries to aggregate node statistics.
- Understand the difference between counting nodes and counting paths when querying across relationships.
- Design appropriate indexes or constraints and recognize the limitations of pre-write existence checks.

## 1. Checking Existence and Counting Data in a Repository

Spring Data Neo4j provides CRUD operations through `Neo4jRepository<T, ID>`. Besides saving, finding, and deleting entities, repositories offer two useful operations for working with data:

- `existsById(ID id)`: returns `true` if an entity with the corresponding identifier exists, otherwise `false`.
- `count()`: returns the total number of entities of the type managed by the repository.

These two operations return summary information instead of loading entire entities into the application. They fit well when a service only needs to know whether an object exists or needs node count statistics.

Repository example:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    boolean existsByStatus(String status);
}
```

The `Customer` entity can be mapped as follows:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String name;

    private String status;

    private String customerCode;

    private String email;

    protected Customer() {
    }

    public Customer(
            String id,
            String name,
            String status,
            String customerCode,
            String email) {
        this.id = id;
        this.name = name;
        this.status = status;
        this.customerCode = customerCode;
        this.email = email;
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
```

In this example, the repository's ID type is `String`, matching the `@Id` field of the entity. If the entity uses a different identifier type, the repository's `ID` type parameter must change accordingly.

## 2. Using existsById()

`existsById()` checks an entity by the identifier that SDN maps from the `@Id` field.

```java
boolean exists = customerRepository.existsById("C-100");

if (exists) {
    System.out.println("Customer already exists");
} else {
    System.out.println("Customer not found");
}
```

The result is a boolean value. The application does not receive a `Customer` object and does not need to map all properties or relationships of the entity merely to answer an existence question.

This is useful when:

- Checking a reference code before displaying a message to the user.
- Verifying whether a node still exists before running a business workflow.
- Checking whether input data points to an already created entity.

### 2.1. How Does existsById() Differ from findById()?

The two methods serve different goals:

```java
boolean exists = customerRepository.existsById("C-100");

Optional<Customer> customer =
    customerRepository.findById("C-100");
```

| Method | Return type | Purpose |
| --- | --- | --- |
| `existsById(id)` | `boolean` | Only determines whether an entity with the ID exists |
| `findById(id)` | `Optional<Customer>` | Loads the entity if present so its data can be used |
| `count()` | `long` | Counts total entities belonging to the repository |

If a service only needs an existence check, using `existsById()` expresses intent clearly and avoids unnecessary entity mapping. If you need to read the name, status, or relationships, use `findById()` to retrieve the data.

Avoid calling both back-to-back for the same decision without a specific reason:

```java
if (customerRepository.existsById(id)) {
    Customer customer = customerRepository.findById(id).orElseThrow();
    // Process customer
}
```

The code above can trigger two query round-trips. If the next step needs the entity, simply call `findById()` and handle `Optional.empty()`.

## 3. existsById() Is Neither a Lock Nor a Guarantee That Data Still Exists

A `true` result only reflects the state at the moment the query executed. Another transaction can still delete the node after the check and before the application uses it.

Example:

```java
if (customerRepository.existsById(customerId)) {
    // Another transaction could delete the node in the meantime.
    orderService.createOrderFor(customerId);
}
```

Do not treat an existence check as a locking mechanism. If business logic requires reading and writing based on a consistent state, structure the operations within an appropriate transaction and still handle concurrent data changes.

Similarly, `existsById()` does not guarantee that a new ID has not been claimed by another transaction immediately after the check. For IDs or business keys that must be unique, use a unique constraint in Neo4j. A constraint is the mechanism that protects uniqueness at the database level.

## 4. Checking Existence by a Property Other Than ID

Sometimes an application needs to check by customer code, email, or another business property. You can declare a derived query in the repository if the property name is supported by SDN:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    boolean existsByCustomerCode(String customerCode);

    boolean existsByEmail(String email);
}
```

These methods demonstrate derived queries against the Java properties `customerCode` and `email`. The entity must have the corresponding properties mapped onto the node.

If the property is used for unique identification, create an appropriate constraint. For example:

```cypher
CREATE CONSTRAINT customer_code_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerCode IS UNIQUE
```

Then `existsByCustomerCode()` can be used to check before showing a notification or running business logic. However, the constraint is still necessary because two concurrent requests could both check an unused code and then both attempt to create data.

If a derived method name cannot express the desired query, you can write Cypher using `@Query`:

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (c:Customer {customerCode: $code})
    RETURN count(c) > 0
    """)
boolean existsCustomerWithCode(@Param("code") String code);
```

The query uses `count(c) > 0` to return a boolean value even when no matching node exists.

## 5. Using count()

`count()` returns the total number of entities of the type managed by the repository. With `CustomerRepository`, this method counts `Customer` nodes according to the entity mapping.

```java
long totalCustomers = customerRepository.count();

System.out.println("Total customers: " + totalCustomers);
```

The return type is `long` to represent large counts. Do not cast it to `int` without checking value bounds, because the node count may exceed the `int` range.

Appropriate situations include:

- Displaying the total number of customers on an admin dashboard.
- Gathering node counts for an entity type.
- Verifying data after an import pipeline.
- Obtaining counts as input for reports or pagination logic.

`count()` does not return a list of entities and does not count relationships. It counts entities of the type managed by the repository.

## 6. Conditional Counting with countBy...

When you need to count a subset of data, you can declare derived count queries by property:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    long countByStatus(String status);

    long countByNameContaining(String keyword);
}
```

Usage example:

```java
long activeCustomers =
    customerRepository.countByStatus("ACTIVE");

long matchingNames =
    customerRepository.countByNameContaining("An");
```

`countByStatus` counts entities whose `status` property matches the supplied value. `countByNameContaining` illustrates a substring-containment condition on the name property.

Derived methods must follow Java property names and predicates supported by SDN. For complex conditions, traversals across relationships, or specialized aggregations, use `@Query` for clearer control over Cypher.

Example counting customers by status with Cypher:

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (c:Customer)
    WHERE c.status = $status
    RETURN count(c)
    """)
    long countCustomersByStatus(@Param("status") String status);
```

Equivalent direct query in Neo4j:

```cypher
MATCH (c:Customer)
WHERE c.status = $status
RETURN count(c)
```

If no nodes match, the `count(c)` aggregation returns `0`.

## 7. Distinguishing Node Counts from Path Counts

This is especially important when working with graph data. A query involving relationships can produce multiple rows for the same node.

Suppose one customer has purchased three products:

```mermaid
graph LR
    C["Customer: An"] -->|"PURCHASED"| P1["Product A"]
    C -->|"PURCHASED"| P2["Product B"]
    C -->|"PURCHASED"| P3["Product C"]
```

The query:

```cypher
MATCH (c:Customer)-[:PURCHASED]->(p:Product)
RETURN count(c)
```

can return `3`, because the pattern produces three matching rows and `count(c)` counts the `c` value in each row.

If the goal is to count distinct customers who purchased a product, use `DISTINCT`:

```cypher
MATCH (c:Customer)-[:PURCHASED]->(:Product)
RETURN count(DISTINCT c)
```

The result of this example is `1`.

Distinguishing the expressions:

| Expression | Meaning |
| --- | --- |
| `count(*)` | Counts the number of rows in the pattern result |
| `count(c)` | Counts non-null values of variable `c` across the rows |
| `count(DISTINCT c)` | Counts distinct `c` node values |
| `count(p)` | Counts relationship or node values bound to variable `p`, depending on the pattern |

When a query traverses multiple relationships, decide whether you want to count unique nodes, relationships, or paths. Choose the corresponding `count` expression to avoid reporting inaccurate numbers.

## 8. Combining exists and count in a Service

You can use these two operations in a service to check conditions and provide statistics:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerStatisticsService {

    private final CustomerRepository customerRepository;

    public CustomerStatisticsService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional(readOnly = true)
    public CustomerStatistics getStatistics(String customerId) {
        boolean exists = customerRepository.existsById(customerId);
        long total = customerRepository.count();

        return new CustomerStatistics(exists, total);
    }
}
```

Simple DTO:

```java
public record CustomerStatistics(
    boolean customerExists,
    long totalCustomers
) {
}
```

This example expresses read-only intent. A `readOnly = true` transaction indicates that the service does not intend to write data; it does not eliminate the queries required to compute the result.

If you only need to know whether a customer exists and the total customer count, this cleanly separates checking from aggregation. If you later need detailed customer data, load the entity with `findById()`.

## 9. Indexes, Constraints, and Performance

Existence and count operations can be called frequently, so pay attention to how Neo4j locates nodes and computes results.

### 9.1. Indexes for Lookup Properties

If you frequently check by a business key, create an index or unique constraint for that property. For example:

```cypher
CREATE INDEX customer_status_index IF NOT EXISTS
FOR (c:Customer)
ON (c.status)
```

Indexes help Neo4j look up nodes by property more efficiently in matching queries. An index does not make every count free; cost still depends on node count, filter predicates, and the execution plan.

### 9.2. Unique Constraints for Identity

If `customerCode` must be unique, use a unique constraint instead of relying only on `existsByCustomerCode()`:

```cypher
CREATE CONSTRAINT customer_code_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerCode IS UNIQUE
```

A unique constraint both guarantees data integrity and creates a backing index for the property via Neo4j's mechanism. The application must still handle constraint violation errors when two writes race.

### 9.3. Do Not Use count as a Substitute for exists

If the goal is only to check whether at least one node exists, using `existsById()` or `existsBy...` expresses intent better than counting all records and comparing to 0.

Unnecessary example:

```java
boolean exists = customerRepository.countByStatus("ACTIVE") > 0;
```

If the repository has an appropriate method:

```java
boolean exists = customerRepository.existsByStatus("ACTIVE");
```

The second approach clearly expresses the existence question. Actual performance depends on how SDN generates the query and Neo4j's plan; use `EXPLAIN` or `PROFILE` when analyzing critical queries.

## 10. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using `findById()` just to know if an entity exists | Unnecessary data loading and mapping | Use `existsById()` |
| Calling `existsById()` followed immediately by `findById()` | Issues two query round-trips for the same decision | Use `findById()` and handle `Optional.empty()` if the entity is needed |
| Assuming `existsById()` locks the node against deletion | Data can change after the check | Use appropriate transactions and handle concurrency |
| Using exists to guarantee code uniqueness | Two concurrent requests can still create duplicates | Create a unique constraint |
| Using `count()` to count relationships | Result does not reflect relationship count | Write Cypher counting the relationship variable |
| Counting nodes after MATCHing multiple relationships without DISTINCT | A single node may be counted multiple times | Use `count(DISTINCT node)` when unique nodes are needed |
| Storing a count in an `int` | Can overflow | Use `long` |
| Creating indexes on every dynamic property | Increases storage and index maintenance overhead | Index only frequently queried properties |

## 11. Self-Check Questions

1. What data type does `existsById()` return and what question does it answer?
2. When should you use `existsById()` instead of `findById()`?
3. Why does `existsById() == true` not guarantee the node still exists at write time?
4. What kind of data does `count()` count in a repository?
5. Why do methods like `countByStatus()` usually return `long`?
6. In a query spanning multiple relationships, why can `count(c)` count a single node multiple times?
7. When is `count(DISTINCT c)` needed?
8. What does a unique constraint add that `existsByCustomerCode()` cannot guarantee?
9. When should you use Cypher via `@Query` instead of a derived count query?

## Conclusion

`existsById()` checks entity existence by identifier without loading the entity into the application. `count()` counts the total number of entities belonging to the repository; `existsBy...` and `countBy...` methods can check or aggregate by property when derived queries fit the requirements.

When counting graph data, distinguish unique node counts from row or path counts produced by relationships. Use `DISTINCT` when counting unique nodes, create indexes for frequently looked-up properties, and use unique constraints to protect business keys. Finally, treat an existence check as a point-in-time query result, not a locking mechanism or guarantee for a subsequent write.
