# Distinguishing between deleting a relationship and deleting a linked node

## Objectives

After this lesson, you will be able to:

- Distinguish between deleting a relationship and deleting the nodes at both ends.
- Explain the difference between Cypher DELETE and DETACH DELETE.
- Write deletion queries targeting the right element with clear conditions.
- Use Neo4jClient in Spring Data Neo4j to delete relationships or nodes.
- Recognize the impact on related data, transactions, and common accidental deletion scenarios.

## 1. Relationships and nodes are two different element types

In Neo4j, a node represents an entity, while a relationship represents a directed, typed link between two nodes. For example, two people may know each other:

~~~text
(An:Person)-[:KNOWS]->(Binh:Person)
~~~

There are three graph elements here:

- Node An.
- Node Binh.
- Relationship KNOWS connecting An to Binh.

When business rules state that two people no longer know each other, we usually only need to delete the relationship. Both Person nodes still exist and can still participate in other relationships.

Conversely, when business rules require removing An's profile from the system, we need to delete node An. Because a node may be linked to many other nodes, before deleting it we must determine how to handle all relationships attached to it.

This is an important distinction: deleting a link changes the connection structure of the graph; deleting a node removes the entity and requires handling the links attached to that entity.

## 2. Deleting a relationship with DELETE

To delete a relationship, the query must match the exact relationship and bind it to a variable. Then use DELETE with the relationship variable:

~~~cypher
MATCH (a:Person {personId: "person-101"})
      -[r:KNOWS]->
      (b:Person {personId: "person-202"})
DELETE r
~~~

The query above finds the KNOWS relationship going from An to Binh and deletes that relationship itself. The two Person nodes at both ends are preserved.

You can visualize before and after the operation:

~~~text
Before:
(An:Person)-[:KNOWS]->(Binh:Person)

After DELETE r:
(An:Person)       (Binh:Person)
~~~

If the two nodes have other relationships, those relationships still remain. For example:

~~~text
Before:
(An)-[:KNOWS]->(Binh)
(An)-[:WORKS_WITH]->(Binh)
(An)-[:LIVES_IN]->(Hanoi)

After deleting KNOWS:
(An)       (Binh)
  \
   -[:WORKS_WITH]->(Binh)
  \
   -[:LIVES_IN]->(Hanoi)
~~~

In practice, the two nodes can still remain connected through the remaining relationships. The DELETE command only affects the relationship variable specified in the query.

### Deleting a relationship by property

If there are multiple relationships of the same type between the same two nodes, a query based solely on the two endpoint nodes and relationship type can match multiple relationships. For example, a person may follow an account multiple times across different business milestones, or two nodes may have multiple relationships of the same type carrying different properties.

When you need to delete one specific relationship, include the relationship's identifying property in the condition:

~~~cypher
MATCH (a:Person)-[r:KNOWS]->(b:Person)
WHERE r.linkId = "link-9001"
DELETE r
~~~

In the example, linkId is a business identifier managed by the application and must be guaranteed unique within the scope required by the business. Without a sufficiently specific condition, a query may delete multiple matching relationships.

An undirected pattern can be used if business logic needs to find links between two nodes regardless of direction:

~~~cypher
MATCH (a:Person {personId: "person-101"})
      -[r:KNOWS]-
      (b:Person {personId: "person-202"})
DELETE r
~~~

An undirected pattern matches a relationship connecting the two nodes in either direction. The relationship itself still keeps its stored direction; the query is simply matching it without restricting direction.

## 3. Deleting a node with DELETE and the no-relationship requirement

The DELETE command can delete a node when the node has no remaining relationships attached to it:

~~~cypher
MATCH (p:Person {personId: "person-101"})
DELETE p
~~~

If the Person node still has any relationship, Neo4j rejects the operation and raises an error because the node is still connected. This safeguard prevents accidentally deleting an entity while its links still exist.

To delete a node with DELETE, the application must ensure all related relationships are handled first. You can delete relationships individually according to business rules before deleting the node:

~~~cypher
MATCH (p:Person {personId: "person-101"})-[r]-()
DELETE r
~~~

Only then execute:

~~~cypher
MATCH (p:Person {personId: "person-101"})
DELETE p
~~~

The first query deletes every relationship directly connected to the specified Person, including both incoming and outgoing relationships. The nodes at the other ends still exist. The second query deletes the node once it has no relationships left.

Splitting these steps is useful when the application needs to apply specific rules per relationship type, such as archiving history, reassigning links to another node, or deleting only certain types of links. If all steps must succeed or roll back together, place them inside the same transaction.

## 4. DETACH DELETE: deleting a node along with all directly attached relationships

When business rules require deleting a node and removing every relationship attached to it, Cypher provides DETACH DELETE:

~~~cypher
MATCH (p:Person {personId: "person-101"})
DETACH DELETE p
~~~

DETACH DELETE performs two actions in a single operation:

1. Deletes all relationships entering or leaving the selected node.
2. Deletes that node.

Example before deletion:

~~~text
(Binh:Person)<-[:KNOWS]-(An:Person)-[:LIVES_IN]->(Hanoi:City)
(An:Person)-[:WORKS_WITH]->(Chi:Person)
~~~

After DETACH DELETE An:

~~~text
(Binh)                 (Hanoi)       (Chi)
~~~

The nodes Binh, Hanoi, and Chi still exist. Only An and the relationships directly connected to An are deleted. Other relationships among the remaining nodes are unaffected.

The following table summarizes the behavior:

| Command | Element deleted | Condition and effect |
|---|---|---|
| DELETE r | Relationship r | Keeps both endpoint nodes intact |
| DELETE n | Node n | Succeeds only when n has no remaining relationships |
| DETACH DELETE n | Node n and all relationships directly attached to n | Neighboring nodes remain intact |

DETACH DELETE does not mean deleting the entire subgraph reachable from the node. It only deletes the selected node and the relationships directly attached to that node. Neighboring nodes and their other links remain.

## 5. Choosing an operation based on business requirements

Before writing a deletion command, identify precisely which element needs to disappear from the graph.

| Business requirement | Appropriate operation | Result |
|---|---|---|
| Two people are no longer friends | DELETE relationship FRIENDS_WITH | Both Person nodes still exist |
| An employee leaves a department | DELETE relationship WORKS_IN | Employee and department still exist |
| Delete a Person profile and remove all of its links | DETACH DELETE node Person | Person and directly attached relationships are deleted |
| Delete only a node that already has no links | DELETE node | Node is deleted if no relationships remain |
| Delete certain links first, then delete the node | Conditional DELETE relationship, then DELETE node | Allows applying rules per link type |

For example, an employee transferring departments does not mean deleting the employee node or the department node. The application needs to delete the old WORKS_IN relationship and create a new WORKS_IN relationship to the new department.

~~~cypher
MATCH (p:Person {personId: "employee-10"})
      -[old:WORKS_IN]->
      (oldDepartment:Department)
DELETE old
~~~

After deleting the old link, the application can create the new link using CREATE or MERGE depending on business rules:

~~~cypher
MATCH (p:Person {personId: "employee-10"})
MATCH (d:Department {departmentCode: "engineering"})
MERGE (p)-[:WORKS_IN]->(d)
~~~

Both the employee node and the two department nodes are preserved. Only the old relationship is replaced by the new relationship.

## 6. Performing deletion operations with Spring Data Neo4j

Spring Data Neo4j provides repositories for entity-level operations and Neo4jClient for running custom Cypher. When the business requirement is to delete a specific relationship while keeping both endpoint nodes intact, an explicit Cypher query expresses the intent precisely.

Example service using Neo4jClient:

~~~java
@Service
public class RelationshipService {

    private final Neo4jClient neo4jClient;

    public RelationshipService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void removeKnows(String fromId, String toId) {
        neo4jClient.query("""
            MATCH (a:Person {personId: $fromId})
                  -[r:KNOWS]->
                  (b:Person {personId: $toId})
            DELETE r
            """)
            .bind(fromId).to("fromId")
            .bind(toId).to("toId")
            .run();
    }
}
~~~

Key points to note:

- The query matches both nodes by business identifier.
- The variable r represents the relationship to be deleted.
- DELETE r deletes only the matched relationship.
- Parameters are bound separately, avoiding direct string concatenation of input data into Cypher.
- A Spring-managed transaction wraps the service operation.

If there are multiple KNOWS relationships between the same two nodes, the query above deletes all matching relationships. When you only want to delete one link, add a uniquely identifying property in WHERE.

### Deleting a node with Neo4jClient

If the requirement is to delete a Person profile along with all links attached to it, you can write:

~~~java
@Transactional
public void deletePerson(String personId) {
    neo4jClient.query("""
        MATCH (p:Person {personId: $personId})
        DETACH DELETE p
        """)
        .bind(personId).to("personId")
        .run();
}
~~~

The query selects only the Person node with the matching personId. DETACH DELETE deletes this node and every relationship directly attached to it.

If the application needs to preserve certain relationships, do not use DETACH DELETE by default. Identify the links to handle, delete or migrate them according to business rules, and only then delete the node with DELETE.

### Repositories and entity-level operations

Repositories such as Neo4jRepository provide entity-level operations, such as finding by ID or deleting an entity. These operate at the node/entity level. If the goal is only to delete a relationship while keeping the nodes intact, use a query targeting the relationship directly with Neo4jClient or a verified custom query.

When updating an entity with mapped relationship properties, understand the graph state that save will persist according to SDN's mapping and the version in use. Do not delete relationships by mutating a Java collection without confirming the relationship update behavior of that mapping. For deletions with specific business impact, explicit Cypher generally helps reviewers see the exact element being deleted.

## 7. Transactions when deleting multiple elements

Suppose business rules require deleting all KNOWS relationships of a person before deleting the Person node. Both operations must succeed or fail together. You can place them inside a transactional method:

~~~java
@Transactional
public void deletePersonAfterRemovingLinks(String personId) {
    neo4jClient.query("""
        MATCH (p:Person {personId: $personId})-[r:KNOWS]-()
        DELETE r
        """)
        .bind(personId).to("personId")
        .run();

    neo4jClient.query("""
        MATCH (p:Person {personId: $personId})
        DELETE p
        """)
        .bind(personId).to("personId")
        .run();
}
~~~

The first query only deletes KNOWS relationships entering or leaving the selected Person. If the node still has relationships of another type, the DELETE p command in the next step will still fail. The transaction will roll back the changes made inside the transaction if the subsequent operation fails.

This point is critical: deleting a subset of relationships does not guarantee the node is isolated. If the business truly requires removing all relationships, handle all link types or use DETACH DELETE. Do not rely on the assumption that a node only has one relationship type.

If you want to keep the node and delete only some links, omit the node deletion step. A transaction can wrap multiple relationship deletion and creation operations to ensure the graph transitions consistently from the old state to the new state.

## 8. Considerations when designing deletion queries

### Always select nodes by identifier or clear conditions

Avoid unconditional deletion queries:

~~~cypher
MATCH (p:Person)
DETACH DELETE p
~~~

The query above deletes every Person node and all relationships attached to every matched Person node. That may be a bulk data administration operation, not a single-profile deletion.

For user-triggered operations, filter by identifier or a well-defined business condition.

### Watch out for queries matching multiple relationships

The pattern:

~~~cypher
MATCH (a:Person)-[r:KNOWS]->(b:Person)
WHERE a.personId = $fromId AND b.personId = $toId
DELETE r
~~~

will delete all matching relationships. If the model allows multiple relationships of the same type between a pair of nodes, add conditions on relationship properties to narrow down the exact target.

### Understand the difference between incoming and outgoing

Relationships in Neo4j are directed. The pattern:

~~~cypher
MATCH (a)-[r:KNOWS]->(b)
~~~

matches only the direction from a to b. The pattern:

~~~cypher
MATCH (a)-[r:KNOWS]-(b)
~~~

matches links between a and b regardless of direction. When using DETACH DELETE on a node, both incoming and outgoing relationships are removed.

### Handling when no data is found

When MATCH finds no matching node or relationship, the query has no rows to process and deletes nothing. The application must decide whether this is a valid outcome (for example, an idempotent repeated delete request) or whether to return a business error such as profile not found.

If you need to report the exact number of deleted relationships or nodes, read the update counters in the ResultSummary returned by the Neo4j Driver from executing Cypher, and translate them into an appropriate service-layer result.

### Be careful with bulk deletions

Before running a broad deletion query, run the corresponding MATCH clause as a read query to inspect the exact nodes and relationships that will be selected. Batch the deletion when data volume is large. Always evaluate the number of affected elements and transaction duration on representative data.

## 9. Quick comparison table

| Criterion | Delete relationship | Delete node with DELETE | Delete node with DETACH DELETE |
|---|---|---|---|
| Primary element deleted | Relationship | Node | Node |
| Relationships attached to node | Only the selected relationship | No remaining relationships allowed | All directly attached relationships |
| Endpoint nodes of the relationship | Preserved | Target node deleted if valid | Target node deleted; neighboring nodes preserved |
| Use case | Remove a link, change a business relationship | Delete an already isolated node | Delete a node along with all direct links |
| Main risk | Overly broad match removes too many links | Command fails if links remain | Loses every link attached to the selected node |

## 10. Practice Exercises

Suppose the graph contains the following data:

~~~cypher
CREATE (an:Person {personId: "p-1", name: "An"})
CREATE (binh:Person {personId: "p-2", name: "Binh"})
CREATE (chi:Person {personId: "p-3", name: "Chi"})
CREATE (an)-[:KNOWS {since: 2020}]->(binh)
CREATE (an)-[:WORKS_WITH]->(chi)
~~~

Complete the following tasks:

1. Delete the KNOWS relationship from An to Binh. Verify both Person nodes still exist.
2. Try deleting node An with DELETE while An still has the WORKS_WITH relationship. Observe the error caused by the node still being connected.
3. Delete the WORKS_WITH relationship, then delete An with DELETE.
4. Recreate the initial data and run DETACH DELETE on An. Verify Binh and Chi still exist, while An and the relationships directly connected to An have disappeared.

Verification queries:

~~~cypher
MATCH (p:Person)
RETURN p.personId, p.name
ORDER BY p.personId
~~~

~~~cypher
MATCH (a:Person)-[r]->(b:Person)
RETURN a.personId, type(r), b.personId
~~~

After each operation, answer:

- Which nodes still exist?
- Which relationships were deleted?
- Why were neighboring nodes not deleted as well?
- If another relationship of a different type were connected to An, would DELETE An succeed?

The goal is to clearly understand the impact scope of each command before running it on production data.

## Conclusion

Deleting a relationship only removes the link selected by the query and keeps the nodes at both ends intact. Deleting a node with DELETE succeeds only when the node has no remaining relationships. DETACH DELETE deletes the node along with all relationships directly attached to it, without deleting neighboring nodes.

In Spring Data Neo4j, determine whether the operation is at the relationship level or entity level before choosing an API. Use Neo4jClient with explicit Cypher when you need to delete a specific link; use node deletion when business rules truly require removing the entity. For multi-step graph changes, place transactions in the service layer, constrain MATCH conditions, and check update counters to know exactly what data was affected.
