# Deletion Scope of Repository Methods and Impact on Related Data

In Neo4j, deleting a node can affect multiple relationships connected to that node. A Spring Data Neo4j (SDN) repository provides methods such as `deleteById()`, `delete()`, and `deleteAll()`, but the method names alone do not convey the full scope of the graph affected. To choose the right operation, you must distinguish deleting a node, deleting a relationship, deleting a set of entities via a repository, and deleting an entire graph.

This lesson belongs to the **SPRING_DATA_NEO4J** module and focuses on reading and writing graphs through node entities, relationships, repositories, and Cypher. The examples use `Person`, `Movie`, and `ACTED_IN` and `DIRECTED` relationships to trace what happens to target nodes, related nodes, and relationship properties after deletion.

## 1. Starting from the Graph Structure

Suppose the graph has two people appearing in the same movie:

```mermaid
flowchart LR
    P1[Person: Keanu Reeves] -->|ACTED_IN\nroles: Neo| M[Movie: The Matrix]
    P2[Person: Carrie-Anne Moss] -->|ACTED_IN\nroles: Trinity| M
    D[Person: Lana Wachowski] -->|DIRECTED| M
```

One `Movie` node can be referenced by many `Person` nodes. The `ACTED_IN` relationship can hold properties such as `roles`; when the relationship is deleted, properties on that relationship also disappear.

Before calling a delete operation, answer three questions:

1. Are you deleting a node or only a relationship?
2. Should adjacent relationships connected to that node also be deleted?
3. Should the nodes at the other end remain because they are still referenced elsewhere?

For example, removing Keanu Reeves's acting credit in `The Matrix` typically only requires deleting the `ACTED_IN` relationship. Deleting the person's record altogether is a separate decision and may affect that person's other relationships.

## 2. Basic Delete Methods of Neo4jRepository

A repository can extend `Neo4jRepository`:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {
}
```

Common CRUD delete methods have different input scopes:

| Method | Selected Target | Notes |
|---|---|---|
| `deleteById(id)` | Entity with the given ID | Uses the repository's entity ID; SDN API describes this operation as deleting the entity along with related entities |
| `delete(entity)` | Passed entity instance | Used when the service has already loaded the entity and needs to apply business rules before deleting |
| `deleteAllById(ids)` | Entities whose IDs are in the iterable | Targets only the supplied list of IDs |
| `deleteAll(entities)` | Entities in the iterable | Does not delete all entities in the repository |
| `deleteAll()` | All entities belonging to the repository's domain type | Broad scope; confirm the right repository and dataset before calling |

The `Neo4jOperations` API documentation describes `deleteById` and `deleteAllById` as deleting an entity along with its related entities; `deleteAll(Class<?>)` is described as deleting all entities of a domain type. That is the SDN-level contract. For graphs with shared nodes, relationship properties, or multi-level mappings, test against your actual SDN version to verify the exact nodes and relationships affected. Do not infer JPA-style cascade behavior solely from a repository method name.

Example of deleting a person by ID:

```java
personRepository.deleteById(personId);
```

Example of a service loading the entity before deleting:

```java
Person person = personRepository.findById(personId)
    .orElseThrow(() -> new PersonNotFoundException(personId));

// Check permissions, status, and business rules here.
personRepository.delete(person);
```

The second approach lets the service validate preconditions before deleting. If the entity uses `@Version`, pay attention to the loaded instance's version and verify the delete method's optimistic locking behavior in your SDN version. Passing an ID alone cannot express an expected version held by a client.

## 3. deleteAll() Is Scoped to the Repository

`deleteAll()` does not mean wiping the entire database. It applies to the domain type managed by that repository.

For example:

```java
movieRepository.deleteAll();
```

This call targets `Movie` entities managed by `MovieRepository`. However, deleting nodes in Neo4j also involves handling relationships connected to those nodes. Deleted edges may carry properties such as `roles`, `rating`, or `created_at`.

Do not use `deleteAll()` in a standard business flow if the goal is simply to delete one movie matching a condition. Choose `deleteById`, `deleteAllById`, or a specific conditional query. In production environments, bulk deletions should have limits, count logging, and pre-execution checks.

## 4. Distinguishing DELETE relationship, DELETE node, and DETACH DELETE

Cypher allows specifying the exact part of the graph to delete. The following three cases have distinct semantics.

### 4.1. Deleting Only a Relationship

If you only want to remove an `ACTED_IN` credit between a person and a movie:

```cypher
MATCH (p:Person {personId: $personId})
      -[credit:ACTED_IN]->
      (m:Movie {movieId: $movieId})
DELETE credit;
```

Result:

- The `ACTED_IN` relationship is deleted.
- Relationship properties such as `roles`, `rating`, and `created_at` also disappear.
- Both the `Person` node and the `Movie` node remain intact.
- Other relationships connected to those two nodes are not targeted for deletion by this query.

This is the right approach when removing a single link while keeping both entities.

### 4.2. DELETE a Node Only When It Has No Relationships

Cypher `DELETE` can delete a node that has no remaining relationships:

```cypher
MATCH (p:Person {personId: $personId})
DELETE p;
```

If `p` still has relationships, Neo4j rejects the operation because the node is still connected. You must intentionally decide whether to delete the relationships first or use `DETACH DELETE`.

### 4.3. DETACH DELETE a Node and Incident Relationships

```cypher
MATCH (p:Person {personId: $personId})
DETACH DELETE p;
```

`DETACH DELETE` deletes the matched `Person` node together with all relationships directly connected to it. Nodes at the other ends are not automatically deleted simply because their relationships were removed. For example, `Movie` remains intact if it is not in the set of nodes selected by the statement.

| Statement | Nodes Targeted | Relationships Targeted |
|---|---|---|
| `DELETE credit` | Deletes no nodes | Deletes only the `credit` relationship |
| `DELETE p` | Deletes `p` if it has no remaining relationships | Does not automatically remove existing relationships |
| `DETACH DELETE p` | Deletes `p` | Deletes all relationships incident to `p` |

This distinction belongs to Neo4j Cypher semantics. SDN repository methods are mapping-layer APIs with their own contracts; when you need to delete an exact edge or set of nodes, you can use explicit Cypher queries.

## 5. Deleting Relationships from a Repository with Custom Cypher

A repository can declare a relationship-deletion query when default methods do not express the requirement accurately:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("""
        MATCH (p:Person {personId: $personId})
              -[credit:ACTED_IN]->
              (m:Movie {movieId: $movieId})
        DELETE credit
        """)
    void removeActingCredit(String personId, String movieId);
}
```

This method deletes only relationships matching both `personId` and `movieId`. It does not delete either node. If multiple relationships of the same type exist between the same two nodes, the `MATCH` pattern can match multiple edges and delete all of them. When business rules distinguish individual credits, add a key or condition identifying the specific relationship.

If you need to delete a node along with its incident relationships via a custom query:

```java
@Query("""
    MATCH (p:Person {personId: $personId})
    DETACH DELETE p
    """)
void deletePersonAndIncidentRelationships(String personId);
```

The method name is chosen explicitly so callers recognize the operation's scope. Do not give it a generic name like `removePerson()` if the actual behavior deletes all incident relationships.

## 6. Conditional Deletion and Derived Delete Queries

Spring Data supports query methods prefixed with `delete…By` or `remove…By` in its query derivation mechanism. Declarative example:

```java
long deleteByStatus(String status);
```

Before using this, verify which predicates and return types are supported by your project's Spring Data Neo4j version. A derived delete query selects entities matching a condition; it is not meant for deleting a single standalone relationship. If the requirement is to delete an edge by its two endpoint nodes, by edge properties, or by a complex graph pattern, `@Query` with Cypher expresses the scope much more clearly.

When deleting by a broad condition, run a read query first to verify the target set:

```cypher
MATCH (p:Person)
WHERE p.status = $status
RETURN p.personId, p.name
ORDER BY p.personId;
```

Only after confirming the list should you execute the corresponding delete operation. Do not use a predicate that could match too many nodes just to shorten code.

## 7. Shared Nodes and Impact on Related Data

A node can be connected to many other nodes. In the movie–actor example, `Movie` is typically referenced by many `Person` nodes. Deleting one relationship should not delete the movie node because other actors still need that node.

```mermaid
flowchart LR
    P1[Person A] -->|ACTED_IN| M[Movie]
    P2[Person B] -->|ACTED_IN| M
    P3[Person C] -->|ACTED_IN| M
```

If you only want to remove `Person A`'s credit, target that exact relationship:

```cypher
MATCH (p:Person {personId: $personId})-[r:ACTED_IN]->(m:Movie)
WHERE m.movieId = $movieId
DELETE r;
```

If you delete `Person A`, relationships incident to that person must be handled. The `Movie` node can still be used by `Person B` and `Person C`. If the business rule intends to delete the movie too, explicitly inspect remaining links and perform a separate operation for the `Movie` node.

This is why you must distinguish:

- **Deleting a link:** removing one relationship while preserving both endpoint nodes.
- **Deleting a node:** removing the node and handling relationships attached to it.
- **Deleting a group of nodes:** selecting a set of nodes by condition, then deciding which related edges and nodes are deleted or preserved.

Do not infer cascade delete behavior from Java relationships alone. `@Relationship` models links and how SDN maps the graph; data ownership rules and deletion policies must still be defined in the domain.

## 8. Relationship Properties When Deleting an Edge

If a relationship is mapped with `@RelationshipProperties`, that class's properties belong to the edge in Neo4j:

```java
@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private List<String> roles;
    private Double rating;

    @TargetNode
    private Movie movie;
}
```

When the `ACTED_IN` relationship is deleted, its `roles` and `rating` properties are deleted along with it. That does not mean the `Movie` node is deleted. If `rating` or credit history must be retained after removing the association, save an audit record or convert the credit into a separate node before deleting.

For example, saving history before deletion can happen in the same transaction via an audit node or a business event mechanism. Do not expect properties on a relationship to remain accessible once the relationship has been deleted.

## 9. Transactions, Versions, and Controlling Delete Operations

SDN CRUD repository methods are transaction-managed. When a delete operation involves multiple steps—such as checking conditions, writing an audit record, and deleting a relationship—place the transaction boundary at the service layer:

```java
@Service
public class PersonService {

    private final PersonRepository personRepository;
    private final CreditAuditRepository auditRepository;

    public PersonService(
            PersonRepository personRepository,
            CreditAuditRepository auditRepository) {
        this.personRepository = personRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public void removeCredit(String personId, String movieId) {
        // Verify that the person and movie exist.
        // Write an audit record if required by business rules.
        // Delete the exact ACTED_IN relationship.
        personRepository.removeActingCredit(personId, movieId);
    }
}
```

This is an illustrative skeleton; audit repositories and validation steps should be implemented per application requirements. Transactions ensure participating operations in the same unit of work commit or roll back consistently if an error occurs.

If an entity uses `@Version`, consider update conflicts during deletion. A previously loaded instance may no longer be the latest version. For entity-based deletes, let SDN apply whatever version checks the API supports; for custom Cypher, if optimistic locking is needed, include the version condition in the query and delete conditionally in one atomic operation.

## 10. Verification Before and After Deletion

Before deleting, you can count relationships and inspect target nodes:

```cypher
MATCH (p:Person {personId: $personId})-[r]->(other)
RETURN type(r) AS relationshipType,
       count(r) AS relationshipCount,
       collect(labels(other)) AS targetLabels;
```

After deleting a credit:

```cypher
MATCH (p:Person {personId: $personId})
      -[r:ACTED_IN]->
      (m:Movie {movieId: $movieId})
RETURN count(r) AS remainingCredits;
```

If only one relationship was deleted, expect `remainingCredits = 0` for that node pair while both nodes still exist. If a node was deleted, check both `existsById` on the repository and related nodes/relationships in Cypher.

Integration tests should build a small graph with shared nodes, run the delete operation, and assert:

- Whether the target node remains or is deleted as required.
- The target relationship is gone.
- Relationships outside the delete scope remain intact.
- Nodes shared by other nodes still exist.
- Properties on the deleted relationship are no longer accessible.
- The transaction rolls back when a step in the flow fails.

## 11. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling `deleteAll()` when intending to delete one record | Deletes all entities of the domain type in the repository | Use `deleteById` or a query with specific conditions |
| Using `DELETE node` while the node still has relationships | Neo4j rejects the query | Delete relationships first or use `DETACH DELETE` if business rules intend it |
| Using `DETACH DELETE` to remove one credit | Deletes both the node and all incident relationships | Use `DELETE relationship` |
| Assuming deleting a Person deletes all related Movies | May destroy nodes shared by multiple people | Clearly distinguish owned vs. shared nodes; test the graph after deletion |
| Writing a delete query using a non-unique name | Deletes more nodes or edges than intended | Use business IDs and uniqueness constraints |
| Deleting a relationship before writing an audit record | Loses edge properties that needed to be preserved | Write audit data beforehand or within the same transaction |
| Using a stale entity to delete after concurrent updates | May bypass or hit version conflicts depending on the API | Reload the entity or use an appropriate version-aware delete |
| Running custom Cypher and continuing to use old in-memory objects | In-memory state is out of sync with the graph | Reload the entity when fresh data is needed |

## 12. Checklist for Choosing a Delete Operation

- Determine clearly whether you need to delete a node or a relationship.
- If deleting via a repository, verify the domain type and selected ID.
- Distinguish `deleteAll(entities)` from `deleteAll()`.
- Check the SDN API contract for your project version, especially with multi-level relationships or shared nodes.
- If deleting only one edge, write Cypher `MATCH ... DELETE relationship`.
- If deleting a node with incident relationships, decide explicitly whether to use `DETACH DELETE` or handle edges by type.
- Never run `MATCH (n) DETACH DELETE n` unless the actual goal is wiping the entire graph.
- Write audit records and execute related steps inside a transaction when consistency is required.
- Check optimistic locking if the entity has `@Version`.
- Write integration tests verifying which nodes and relationships remain afterward.

## 13. Practice Exercises

1. Create a graph where two `Person` nodes participate in one `Movie`, with each `ACTED_IN` relationship carrying a `roles` property.
2. Write a query to delete one relationship by `personId` and `movieId`; verify both endpoint nodes still exist.
3. Try `DELETE p` while `Person` still has relationships and observe the error; then try `DETACH DELETE p`.
4. Use `PersonRepository.deleteById(id)` and inspect which nodes and relationships are affected under your SDN version's mapping.
5. Compare `deleteAll(entities)` with `deleteAll()` on a test repository.
6. Write a repository method `removeActingCredit` with `@Query` and explain why its scope is narrower than deleting a node.
7. Design a service that deletes a credit while recording an audit entry in the same transaction.
8. Write an integration test ensuring that deleting one actor does not delete a movie still referenced by another actor.

Once completed, you should be able to read the deletion scope of repository APIs, understand the difference between deleting nodes and relationships in Cypher, and design delete operations without losing shared data. This is an essential skill for safely managing graph lifecycles in Spring Data Neo4j applications.

## References

- [Spring Data Neo4j — SimpleNeo4jRepository API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/SimpleNeo4jRepository.html)
- [Spring Data Neo4j — Neo4jOperations API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jOperations.html)
- [Spring Data Neo4j — Repository query keywords](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-keywords-reference.html)
- [Neo4j Cypher Manual — DELETE](https://neo4j.com/docs/cypher-manual/current/clauses/delete/)
