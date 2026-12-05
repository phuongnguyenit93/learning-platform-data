# Optional, Empty Collections, and Non-Unique Result Errors

## Lesson Objectives

A repository method may find zero records, exactly one record, or multiple records. The method's return type should reflect the result cardinality expected by the business logic. With Spring Data Neo4j (SDN), `Optional<T>` fits when a query can return zero or one entity; `List<T>` and collection types fit when a query can return multiple entities.

If you declare `Optional<T>` but the query returns multiple results, Spring Data throws an incorrect result size exception rather than picking one entity arbitrarily. This lesson explains how to choose return types, handle missing data, distinguish empty collections from empty `Optional`s, identify why multiple rows are returned, and fix queries or data constraints properly.

## 1. Three Cases of Result Cardinality

Suppose an application manages customers and products. When looking up a customer by email, business logic usually expects at most one customer. When looking up customers by status, the query may return many people.

| Result count | Appropriate return type | Meaning |
|---|---|---|
| 0 or 1 entity | `Optional<Customer>` | May not be found; if found, there is one entity |
| 0 to many entities | `List<Customer>` or an appropriate collection | Empty collection when none are found |
| Exactly one entity required | `Customer` with handling for the not-found case | Both zero results and multiple results must be handled per contract |

With a repository extending `Neo4jRepository`, `findById(id)` already returns `Optional<T>`. This is the standard representation for lookup by ID: the node may or may not exist.

Do not choose a return type merely because the current dataset happens to have one matching row. Choose according to business rules and ensure the data is constrained appropriately.

## 2. Using Optional When a Query Has At Most One Result

For example, each customer has a unique email. The repository can declare:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);
}
```

When the method is called, Spring Data returns:

- `Optional.of(customer)` if exactly one customer is found.
- `Optional.empty()` if no customer is found.
- A result-size exception if the query returns more than one customer.

You can process the result using `Optional` APIs:

```java
Optional<Customer> result = customerRepository.findByEmail(email);

if (result.isPresent()) {
    Customer customer = result.get();
    // Process the found customer.
}
```

In business code, you can use `orElseThrow` to make required data explicit:

```java
Customer customer = customerRepository.findByEmail(email)
        .orElseThrow(() -> new CustomerNotFoundException(email));
```

If not finding a customer is a normal case, keep the result as an `Optional` and handle that branch according to business logic. Do not call `get()` without checking or defining how the empty case is handled, as that can throw `NoSuchElementException`.

`Optional` represents the presence or absence of a single value. It does not mean Spring Data will automatically pick one result if the database returns multiple entities.

## 3. Using Collections When a Query Can Return Multiple Entities

A query finding customers by status can return zero, one, or many customers. Declare a collection type:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    List<Customer> findAllByStatus(String status);
}
```

If no customer matches, the method returns an empty list. If multiple customers match, the list contains the corresponding entities.

```java
List<Customer> activeCustomers =
        customerRepository.findAllByStatus("ACTIVE");

if (activeCustomers.isEmpty()) {
    // No ACTIVE customers yet.
} else {
    activeCustomers.forEach(this::processCustomer);
}
```

With a collection return type, there is no need to wrap it in `Optional`. An empty list already expresses that the query found no elements:

```java
// Recommended
List<Customer> findAllByStatus(String status);

// Avoid using if only to represent the empty-result case
Optional<List<Customer>> findAllByStatus(String status);
```

`Optional<List<T>>` rarely adds useful meaning: a collection query with no results can already return an empty collection. Wrapping it in `Optional` creates two distinct empty states (an empty `Optional` and an empty `List`) that callers have to handle, whereas business logic only needs to know whether the list has elements.

If a query can return multiple results, do not declare `Optional<T>` just because the current UI only displays one item. Use a collection or modify the query with a clearly defined single-result selection rule.

## 4. When Does Spring Data Throw a Non-Unique Result Error?

Suppose a repository declares:

```java
Optional<Customer> findByCity(String city);
```

However, the data has multiple customers living in the same city. The query returns multiple entities, while the return type allows at most zero or one result. Spring Data throws `IncorrectResultSizeDataAccessException`.

This error indicates that the method's contract does not match the number of rows returned by the query. It does not mean Neo4j failed to find data, nor is it a property conversion error.

Example scenario:

| Email | City | Customer |
|---|---|---|
| an@example.com | Hanoi | An |
| binh@example.com | Hanoi | Binh |
| chi@example.com | Da Nang | Chi |

With a query for `city = "Hanoi"`, the true result is two customers. The appropriate return type is `List<Customer>`, not `Optional<Customer>`.

If business logic truly requires one customer by email, enforce email uniqueness and use the email lookup method. Do not change the return type to `Optional` for a property that can have duplicates just to shorten the API.

## 5. Enforcing Uniqueness at the Data Layer

A repository method returning `Optional<Customer>` by email is only valid when data has at most one customer for that email. You can create a uniqueness constraint in Neo4j:

```cypher
CREATE CONSTRAINT customer_email_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.email IS UNIQUE;
```

The constraint ensures Neo4j rejects creating or updating nodes that violate uniqueness. This protects data integrity even when multiple applications or concurrent requests write to the database.

In the entity, email can be mapped as a regular property:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String email;

    private String name;

    // Constructors, getters, and setters omitted.
}
```

Note that a uniqueness constraint applies to property values within the declared label and property scope. If email can be absent, define a clear business policy for null/empty values; a uniqueness constraint does not automatically replace input validation.

Before adding a constraint to a database that already has data, inspect and clean up any duplicate values. If existing data violates it, Neo4j will fail to create the constraint.

## 6. Multiple Rows Can Come from Multiple Relationships

Multiple records do not always mean multiple distinct nodes. A custom Cypher query can match multiple relationships or multiple paths leading to the same node.

For example, one customer might have multiple group-membership relationships. Query:

```cypher
MATCH (c:Customer)-[:MEMBER_OF]->(g:Group)
WHERE g.name = $groupName
RETURN c
```

If the same customer has multiple matching relationships, Cypher can return node `c` across multiple rows. If the repository expects a unique customer, determine whether those are different nodes or simply the same node reached via multiple matching paths.

If the goal is to retrieve unique customers, you can deduplicate nodes in Cypher:

```cypher
MATCH (c:Customer)-[:MEMBER_OF]->(g:Group)
WHERE g.name = $groupName
RETURN DISTINCT c
```

And the repository can declare:

```java
@Query("MATCH (c:Customer)-[:MEMBER_OF]->(g:Group) " +
       "WHERE g.name = $groupName " +
       "RETURN DISTINCT c")
List<Customer> findDistinctCustomersByGroupName(
        @Param("groupName") String groupName);
```

`DISTINCT c` removes duplicate rows for the same customer node. However, if multiple distinct customers satisfy the condition, the result still has multiple elements. In that case, using `Optional<Customer>` will still trigger a result-size error and must be resolved via business rules or an appropriate return type.

When you need to preserve information from each relationship, do not just return `DISTINCT c` and discard edge data. Return and group nodes, relationships, or projections separately according to your use case.

## 7. When Business Logic Only Needs One Result Among Many

Sometimes business logic has a rule for selecting one record among many, such as a customer's latest order. In that case, express the selection criteria in the query instead of relying on incidental database ordering.

```cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
RETURN o
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 1
```

The repository can return an `Optional<Order>` because the query limits the output to at most one row:

```java
@Query("MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order) " +
       "RETURN o " +
       "ORDER BY o.createdAt DESC, o.id DESC " +
       "LIMIT 1")
Optional<Order> findLatestOrder(
        @Param("customerId") String customerId);
```

The secondary sort key keeps results deterministic when multiple orders share the same timestamp. Selecting one record via `ORDER BY` and `LIMIT` is only valid when the business genuinely accepts that rule. Do not use `LIMIT 1` to mask duplicate data on a field that should be unique such as email; that scenario requires data constraints and violation handling.

## 8. Handling Results in Services

Services should preserve the clear semantics of each return type. Example:

```java
@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public Customer getRequiredCustomer(String email) {
        return customerRepository.findByEmail(email)
                .orElseThrow(() -> new CustomerNotFoundException(email));
    }

    public List<Customer> getCustomersByStatus(String status) {
        return customerRepository.findAllByStatus(status);
    }
}
```

The first method expresses that email is expected to be unique and the customer must exist. The second method expresses that the query can return multiple customers and an empty list is a valid outcome.

Do not catch `IncorrectResultSizeDataAccessException` and return the first element unless there is a clearly defined selection rule. That hides data-quality bugs or query-design flaws. Fix the root cause in the constraint, query, or return type.

## 9. Testing the Three Cardinality Cases

When testing repositories, create test data covering 0, 1, and multiple results.

| Case | Test data | Expectation |
|---|---|---|
| No result with Optional | Non-existent email | `Optional.empty()` |
| Exactly one result with Optional | One customer with that email | `Optional.of(customer)` |
| Multiple results with collection | Multiple customers with the same status | List containing all matching customers |
| No result with collection | No customer in that status | Empty list |
| Multiple results with Optional | Multiple customers matching the queried value | `IncorrectResultSizeDataAccessException` |
| Multiple paths to the same node | One customer matching multiple relationships | `DISTINCT` returns the unique node if that is the goal |

Unit or integration test example with AssertJ:

```java
@Test
void shouldReturnEmptyOptionalWhenEmailDoesNotExist() {
    assertThat(customerRepository.findByEmail("missing@example.com"))
            .isEmpty();
}

@Test
void shouldReturnEmptyListWhenNoCustomerHasStatus() {
    assertThat(customerRepository.findAllByStatus("SUSPENDED"))
            .isEmpty();
}
```

Tests for multi-result errors should use data that allows multiple nodes to share the queried value. If a uniqueness constraint is already enabled for email, the database will reject duplicate data before the repository query is called; test the constraint in a separate test and use a non-unique property to test cardinality errors.

Exception test example:

```java
@Test
void shouldFailWhenOptionalQueryReturnsMultipleCustomers() {
    assertThatThrownBy(() -> customerRepository.findByCity("Hanoi"))
            .isInstanceOf(IncorrectResultSizeDataAccessException.class);
}
```

This test assumes `findByCity` is declared to return `Optional<Customer>` and test data contains at least two customers in Hanoi. If the method is declared to return `List<Customer>`, multiple rows are valid and this exception should not be expected.

## 10. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Using `Optional<T>` for a query that can return multiple nodes | The result contract allows at most one entity | Use a collection or define a single-result selection rule |
| Using `Optional<List<T>>` for a collection query | Creates two ways to represent missing data | Return `List<T>` and use an empty list |
| Calling `Optional.get()` without checking | Can throw `NoSuchElementException` | Use `orElseThrow`, `ifPresent`, or check for emptiness |
| Assuming `Optional` deduplicates records automatically | `Optional` does not deduplicate query results | Use `DISTINCT` if duplicates are the same node, or fix query filters |
| Using `Optional` on a non-unique property | Multiple distinct nodes satisfy the predicate | Use a collection or add a uniqueness constraint if business rules require uniqueness |
| Using `LIMIT 1` to hide data bugs | Chosen result may be unstable and masks uniqueness violations | Limit only when there is an explicit selection criterion |
| Only testing the single-match case | Misses empty or multi-result behavior | Test 0, 1, and multiple results thoroughly |

## 11. Self-Check

1. When should a repository method be declared to return `Optional<Customer>`?
2. If a collection query finds no data, what value does Spring Data return?
3. Why is `Optional<List<Customer>>` usually unnecessary?
4. When does `IncorrectResultSizeDataAccessException` occur?
5. If Cypher returns the same node across multiple relationships, which keyword can deduplicate the node?
6. Why does `DISTINCT` not guarantee an `Optional` query returns only one result when multiple distinct nodes satisfy the condition?
7. When should you use `ORDER BY` and `LIMIT 1`?
8. Why is a uniqueness constraint still needed even when the repository already returns `Optional`?

Create two repository methods: one that looks up a customer by email returning `Optional<Customer>`, and one that searches by status returning `List<Customer>`. Test the zero-result, single-result, and multi-result cases. Then try declaring an `Optional` method by city where multiple customers exist to observe the result-size exception, and fix it with a collection or an explicit single-result selection rule.

## References

- [Spring Data Commons — Repository query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html)
- [Spring Data Neo4j — Repository support](https://docs.spring.io/spring-data/neo4j/reference/repositories.html)
- [Neo4j — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
