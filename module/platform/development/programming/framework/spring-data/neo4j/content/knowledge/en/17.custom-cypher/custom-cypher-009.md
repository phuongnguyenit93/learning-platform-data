# Marking count, exists, delete and Choosing the Right Return Type

## Lesson Objectives

When writing custom Cypher in a Spring Data Neo4j (SDN) repository, a method does not always return a list of nodes. Sometimes the application only needs to know how many nodes match a condition, whether any result exists, or needs to delete matching nodes and relationships. A method's return type must express the exact query intent so the service layer can handle it clearly.

SDN supports the `count`, `exists`, and `delete` flags on `@Query`. This lesson explains how to use them, how to choose among `long`, `boolean`, `void`, entities, collections, or projections, and how to distinguish the `count` flag from the `countQuery` attribute used for pagination. You will also learn how to control delete queries and transactions to avoid unintended effects on the graph.

## 1. Choose the Return Type Before Writing the Query

Before writing Cypher, clarify which question the repository method needs to answer:

| Requirement | Expected Result | Common Java Type |
|---|---|---|
| Reading an entity that may not exist | Zero or one entity | `Optional<Customer>` |
| Reading multiple entities | Potentially empty list | `List<Customer>` |
| Counting matching entities | A numeric count | `long` or `Long` |
| Checking if at least one result exists | True or false | `boolean` or `Boolean` |
| Deleting data with no post-delete return data needed | No return value | `void` |
| Returning presentation or reporting data | A selected set of fields | Projection or DTO |
| Returning a paginated list with total element count | Result page with metadata | `Page<Customer>` |

Do not use `List<Customer>` just to count elements by calling `size()`. That forces the application to load all results into memory. Similarly, do not load an entity solely to check existence if the database can answer the question with an existence check.

The examples below use a `Customer` node with properties `id`, `email`, `status`, and `name`. The repository is declared as follows:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {
    // Query methods are declared in the following sections.
}
```

The examples use named Cypher parameters such as `$status` and bind them to Java parameters using `@Param`. Always pass input values via parameters instead of concatenating strings directly into the statement.

## 2. Marking Count Queries with count

When only the number of matching nodes is needed, declare `@Query` with `count = true` and use a numeric return type:

```java
@Query(
    value = "MATCH (c:Customer) " +
            "WHERE c.status = $status " +
            "RETURN count(c)",
    count = true
)
long countCustomersByStatus(@Param("status") String status);
```

The Cypher query returns a count value. The `count = true` flag marks the method as a count projection query so SDN handles the result as a count. The `long` type suits potentially large counts; you can use `Long` if the application contract needs to represent a nullable value.

If a node can appear multiple times because the query traverses multiple relationships, count distinct nodes:

```java
@Query(
    value = "MATCH (c:Customer)-[:MEMBER_OF]->(g:Group) " +
            "WHERE g.name = $groupName " +
            "RETURN count(DISTINCT c)",
    count = true
)
long countDistinctCustomersInGroup(
        @Param("groupName") String groupName);
```

`count(c)` counts how many times the expression `c` appears in the result set. If the same customer matches multiple paths, the count may exceed the number of unique customers. `count(DISTINCT c)` is appropriate when the business question asks for the number of distinct customer nodes.

### Derived Count Queries and Custom Count Queries

If the condition can be expressed through a method name, derived queries are usually more concise:

```java
long countByStatus(String status);
```

Use `@Query(count = true)` when you need to write custom Cypher conditions, such as graph traversals or specialized filtering rules. Both approaches share the same goal while differing in how the query is expressed.

Avoid loading a list just to count its elements:

```java
// Unsuitable if only the count is needed:
long count = customerRepository.findByStatus("ACTIVE").size();
```

A count method lets the database compute the total and return only the count, reducing data transferred to the application.

## 3. Marking Existence Queries with exists

When the business question is simply "does at least one customer with this email exist?", use `exists = true` and a boolean return type:

```java
@Query(
    value = "MATCH (c:Customer {email: $email}) " +
            "RETURN c",
    exists = true
)
boolean existsCustomerByEmail(@Param("email") String email);
```

The `exists = true` flag instructs SDN to process the query as an existence projection. The result indicates whether a matching result exists rather than hydrating the entire customer entity.

You can use a derived query when the condition is simple:

```java
boolean existsByEmail(String email);
```

Use a custom query when checking existence requires graph traversal:

```java
@Query(
    value = "MATCH (c:Customer)-[:MEMBER_OF]->(g:Group) " +
            "WHERE c.id = $customerId AND g.id = $groupId " +
            "RETURN c",
    exists = true
)
boolean isCustomerMemberOfGroup(
        @Param("customerId") String customerId,
        @Param("groupId") String groupId);
```

An existence check normally does not need to return an entity. Returning `boolean` expresses the exact intent in the API and avoids constructing unnecessary object graphs.

Do not write a method returning `Optional<Customer>` only to call `isPresent()` if the application does not need the customer data. If you need both the check and entity details, fetch the entity with `Optional<Customer>`; if you only need a true/false answer, use an existence query.

## 4. Marking Delete Queries with delete

For custom Cypher that deletes nodes or relationships, set `delete = true` on `@Query`. For example, deleting a customer by ID along with all relationships attached to that node:

```java
@Query(
    value = "MATCH (c:Customer {id: $customerId}) " +
            "DETACH DELETE c",
    delete = true
)
void deleteCustomerAndRelationships(
        @Param("customerId") String customerId);
```

The Cypher statement determines which data gets deleted. The `delete = true` flag marks the method as a delete query so SDN handles it according to that operation type. When no data is needed after deletion, `void` is a clear return type.

### DELETE and DETACH DELETE Differ

Neo4j does not permit deleting a node that still has relationships attached using plain `DELETE`. There are two scenarios:

- `DELETE r`: deletes a matched relationship while keeping both endpoint nodes.
- `DETACH DELETE c`: deletes node `c` along with all relationships directly attached to that node.

Example deleting only the follow link between a customer and a product:

```java
@Query(
    value = "MATCH (c:Customer {id: $customerId})" +
            "-[r:FOLLOWS]->(p:Product {id: $productId}) " +
            "DELETE r",
    delete = true
)
void removeFollowRelationship(
        @Param("customerId") String customerId,
        @Param("productId") String productId);
```

Both `Customer` and `Product` nodes remain; only the `FOLLOWS` edge is deleted.

Conversely, deleting a node with `DETACH DELETE` removes every relationship attached to that node, including relationships not mentioned in the `MATCH` pattern. Neighboring nodes are not automatically deleted. For instance, deleting a customer leaves `Order` nodes intact if the statement only deletes the customer and the relationships connecting to orders.

Choose the deletion scope according to business rules. If a node is referenced by multiple workflows or other aggregates, detach-deleting it can destroy links needed by those workflows.

### Controlling Deletion Scope

Before placing a delete query into a repository, verify the pattern and conditions:

```cypher
MATCH (c:Customer)
WHERE c.status = $status
RETURN c.id, c.email
```

Run the read query to confirm the matched node set before switching to a delete statement with the same conditions:

```cypher
MATCH (c:Customer)
WHERE c.status = $status
DETACH DELETE c
```

Avoid writing unconstrained delete queries when the business rule targets a specific subset of data. A statement like `MATCH (n) DETACH DELETE n` can wipe the entire graph and is only suitable for test environments or tightly controlled administrative operations.

If you need the count of deleted nodes and relationships for auditing or reporting, do not assume `void` or an entity return type will supply those counts. Design a custom repository fragment using `Neo4jClient` or the Neo4j Java Driver to read transaction summary counters and map them to a numeric return type. When using the Driver directly, manage transactions appropriately; Driver operations creating their own sessions do not automatically participate in Spring transactions.

## 5. Distinguishing count from countQuery

These two settings serve different purposes:

| Setting | Purpose | Common Method Return Type |
|---|---|---|
| `@Query(count = true)` | Executes a custom query as a standalone count | `long` or `Long` |
| `@Query(countQuery = "...")` | Supplies the Cypher query counting total elements for a custom finder returning `Page<T>` | `Page<T>` |

For example, a customer listing page needs both the current page of items and the total matching customer count. The custom query must handle pagination with `$skip` and `$limit`, and also supply a separate count query:

```java
@Query(
    value = "MATCH (c:Customer) " +
            "WHERE c.status = $status " +
            "RETURN c " +
            "ORDER BY c.name ASC, c.id ASC " +
            "SKIP $skip LIMIT $limit",
    countQuery = "MATCH (c:Customer) " +
                 "WHERE c.status = $status " +
                 "RETURN count(c)"
)
Page<Customer> findCustomerPageByStatus(
        @Param("status") String status,
        Pageable pageable);
```

`Page<Customer>` contains the current page data and metadata such as total elements and total pages. SDN needs to run the count query to determine the exact total element count. If the query traverses relationships that could cause a node to appear multiple times, both the data query and the count query must handle duplicates consistently with business semantics, such as using `DISTINCT` or collecting relationships appropriately.

If you only need to know whether a next page exists, `Slice<Customer>` is usually sufficient. A slice does not need the total element count or total page count, so no separate count query is required. With custom queries, you still need a stable ordering and the `$skip` and `$limit` placeholders so SDN can apply pagination:

```java
@Query(
    "MATCH (c:Customer) " +
    "WHERE c.status = $status " +
    "RETURN c " +
    "ORDER BY c.name ASC, c.id ASC " +
    "SKIP $skip LIMIT $limit"
)
Slice<Customer> findCustomerSliceByStatus(
        @Param("status") String status,
        Pageable pageable);
```

With custom queries, the `ORDER BY` clause should be written directly in Cypher; SDN does not automatically take sorting information from `Pageable` and inject it into this statement. Pass an unsorted `Pageable` and use a deterministic order in the query, such as adding ID as a tiebreaker when names may duplicate. For derived finders returning `Page<T>` or `Slice<T>`, Spring Data can generate paginated queries from the method name. The requirement to declare `$skip`, `$limit`, and `countQuery` above applies to custom queries.

## 6. Choosing Return Types for Custom Cypher

Not every custom query needs an entity. Choose the return type based on what the calling layer actually uses:

### Entity and Optional

If the query returns a node mapped to an entity:

```java
@Query("MATCH (c:Customer {id: $id}) RETURN c")
Optional<Customer> findCustomerGraphById(@Param("id") String id);
```

Use `Optional<Customer>` when the node might not exist. If the business rule guarantees exactly one node exists, you can use the entity type directly according to the application's contract and error-handling strategy.

### Collection

If the query returns multiple nodes:

```java
@Query("MATCH (c:Customer) WHERE c.status = $status RETURN c")
List<Customer> findCustomersByStatus(
        @Param("status") String status);
```

An empty list represents no matching customers. There is no need to wrap `List<Customer>` in `Optional` just to express an empty result.

### Projection or DTO

If a screen only needs a few properties, return a projection instead of hydrating the full entity:

```java
public interface CustomerSummary {
    String getName();
    String getEmail();
}
```

```java
@Query("MATCH (c:Customer) " +
       "WHERE c.status = $status " +
       "RETURN c.name AS name, c.email AS email")
List<CustomerSummary> findCustomerSummaries(
        @Param("status") String status);
```

Alias names in `RETURN` must match the properties/getters exposed by the projection. This works well for reports or read APIs needing only a focused view of the data.

### Scalar Values

When Cypher returns a scalar such as a number, string, or boolean, the Java type must be compatible with that value. For instance, `RETURN count(c)` needs a numeric type; returning `c.email` needs a string type. Do not declare `Customer` if the statement only returns a scalar.

| Cypher Returns | Common Java Type |
|---|---|
| Node `c` | `Customer` or `List<Customer>` |
| A count value | `long` or `Long` |
| A boolean value | `boolean` or `Boolean` |
| A string `c.email` | `String` |
| Aliased columns | Corresponding projection or DTO |
| No result needed | `void` for delete operations |

If a query returns multiple rows while the method declares a single-value type, inspect cardinality or add an explicit selection rule. Do not rely on arbitrary graph iteration order to pick a single record.

## 7. Transactions and Custom Queries

Custom queries can read or write data depending on the Cypher statement. SDN cannot always infer the intent of every custom query, especially when the query invokes procedures or contains dynamic logic. Consequently, custom queries are generally treated as potentially write-capable by default.

If a method is read-only, you can mark a read-only transaction boundary:

```java
@Transactional(readOnly = true)
public List<CustomerSummary> getActiveCustomerSummaries() {
    return customerRepository.findCustomerSummaries("ACTIVE");
}
```

For a business operation containing multiple steps that must succeed or roll back together, place `@Transactional` on the service method wrapping the repository calls:

```java
@Service
public class CustomerMaintenanceService {

    private final CustomerRepository customerRepository;

    public CustomerMaintenanceService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public void removeInactiveCustomer(String customerId) {
        // Check business rules and deletion permissions.
        customerRepository.deleteCustomerAndRelationships(customerId);
        // Other write operations for the same business flow can go here.
    }
}
```

Do not use `readOnly = true` on transactions containing delete or update operations. When a service invokes multiple repositories within the same business flow, a service-layer transaction brings those operations under Spring's shared atomic boundary.

For read operations on a Neo4j cluster, read-only transactions also help route read queries to appropriate cluster members. Label read-only flows accurately and avoid mistakenly marking operations containing `MERGE`, `SET`, `CREATE`, or `DELETE` as read-only.

## 8. Testing count, exists, and delete

Repository tests should cover both normal cases and edge cases.

| Method | Test Data | Expectation |
|---|---|---|
| Count by status | 3 ACTIVE customers | Returns `3L` |
| Count distinct across relationships | One customer matching multiple paths | Counts one node when using `DISTINCT` |
| Exists by email | Email with a matching node | `true` |
| Exists by email | Email with no matching node | `false` |
| Delete relationship | Two nodes and one edge connecting them | Edge deleted, both nodes remain |
| Detach delete node | One node with multiple edges | Node and directly attached edges deleted |
| Page custom query | More nodes than page size | Accurate page content and total element count |
| Slice custom query | Next page exists | Accurate `hasNext` metadata returned |

Example test for count and exists:

```java
@DataNeo4jTest
class CustomerQueryProjectionTest {

    @Autowired
    private CustomerRepository customerRepository;

    @Test
    void shouldCountAndCheckCustomerExistence() {
        // Create and save several Customer entities with different statuses.
        // Verify countCustomersByStatus("ACTIVE") returns the expected count.
        // Verify existsCustomerByEmail(email) returns true for an existing email.
        // Verify existsCustomerByEmail("missing@example.com") returns false.
    }
}
```

Deletion tests should re-query the graph independently after calling the delete method. Do not merely assert that the method throws no exception; verify that the target node or relationship was actually deleted and neighboring nodes remain intact as designed.

For delete queries, include tests for non-existent IDs and nodes with multiple relationship types. These tests help catch delete queries whose scope is broader than intended.

## 9. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Using `List<Customer>` just to count | Loads all entities into the application | Use a count query returning a numeric type |
| Using an entity to check existence | Unnecessary data loading | Use `exists = true` or derived `existsBy...` |
| Marking `count = true` with an entity return type | Result type contract does not match count goal | Use a numeric type and Cypher returning a count |
| Using `count(c)` when nodes repeat across relationships | Counts records instead of unique nodes | Use `count(DISTINCT c)` |
| Confusing `countQuery` with `count = true` | Using standalone count as a projection method | Use `countQuery` for total elements in a Page |
| Using `DELETE c` when the node has relationships | Neo4j refuses to delete a node with attached edges | Use `DETACH DELETE` if business rules intend to delete those edges |
| Using `DETACH DELETE` just to remove one edge | Deletes all other relationships on the node | Match the edge and use `DELETE r` |
| Deleting nodes without constraining the pattern | Affects more data than intended | Define conditions and verify matched set first |
| Using Page on a custom query without skip/limit/countQuery | Incorrect page items or total pages | Declare `$skip`, `$limit`, and `countQuery` |
| Marking a write query with a read-only transaction | Transaction mode conflicts with actual write operation | Use a writable transaction or let Spring manage it at the service layer |

## 10. Self-Check

1. When should you use `@Query(count = true)` instead of loading a list and calling `size()`?
2. Which return type fits the `exists = true` flag?
3. What is the difference between `count = true` and `countQuery`?
4. Why can `count(DISTINCT c)` be more accurate than `count(c)` when a query traverses relationships?
5. When should you use `DELETE r` versus `DETACH DELETE c`?
6. Why do delete queries typically return `void` when the application needs no post-delete result?
7. What Cypher parts must be prepared when a custom query returns `Page<T>`?
8. Why should a read-only custom query be marked read-only when appropriate?
9. What should you check after running a delete query to verify the deletion scope was right?

Create three repository methods: one counting customers by status, one checking customer existence by email, and one deleting a relationship by two IDs. Use `@Query` with the corresponding flags, choose suitable return types, and write integration tests covering both matching and empty data cases. Next, expand a list query into `Page<Customer>` by adding `$skip`, `$limit`, and `countQuery`, then compare it with `Slice<Customer>`.

## References

- [Spring Data Neo4j — Query annotation API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/query/Query.html)
- [Spring Data Neo4j — Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j — FAQ: Pages, slices and transactions](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Commons — Repository query keywords](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-keywords-reference.html)
