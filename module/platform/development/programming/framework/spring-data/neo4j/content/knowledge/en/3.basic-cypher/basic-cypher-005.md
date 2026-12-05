# DELETE, DETACH DELETE, and Deletion Scope

## Objectives

After this lesson, you will be able to:

- Distinguish between DELETE and DETACH DELETE in Cypher.
- Delete an independent relationship or delete a node along with all relationships attached to it.
- Accurately predict which nodes remain after a deletion query.
- Restrict the deletion scope using MATCH and WHERE, and inspect the dataset before executing.
- Manage deletion operations inside transactions and recognize the risks of batch deletion.

In Neo4j, nodes and relationships are two distinct data components of a property graph. A node can connect to many other nodes via directed, typed relationships. Therefore, when deleting data, you must clearly decide whether you want to delete a relationship, an isolated node, or a node along with all of its direct links.

Spring Data Neo4j lets you send these Cypher statements through a repository or client in a Spring application. Understanding the exact scope of impact of DELETE and DETACH DELETE prevents accidentally deleting a large portion of the graph.

## 1. DELETE Is Used to Delete Relationships or Disconnected Nodes

DELETE is the deletion clause in Cypher. It can delete matched relationships, and it can delete a node if that node has no remaining relationships attached to it.

### Deleting a Relationship

Suppose the graph has two people and a friendship link:

~~~cypher
MATCH (an:Person {personId: 'P-100'})-[r:KNOWS]->(binh:Person {personId: 'P-200'})
DELETE r
~~~

The query finds the directed KNOWS relationship from An to Bình, then deletes only that relationship. Both Person nodes remain. Other relationships attached to An or Bình are also unaffected.

If you want to delete all KNOWS relationships between the two nodes in either direction, MATCH both directions explicitly:

~~~cypher
MATCH (an:Person {personId: 'P-100'})-[r:KNOWS]-(binh:Person {personId: 'P-200'})
DELETE r
~~~

The dash without an arrowhead in the relationship pattern indicates matching in both directions. Choose the pattern that matches your application's data rules.

### Deleting a Node Without Relationships

An isolated node—meaning it has no incoming or outgoing relationships—can be deleted with DELETE:

~~~cypher
MATCH (draft:Article {articleId: 'A-900', status: 'DRAFT'})
DELETE draft
~~~

If the node still has any relationships, the DELETE node query will fail. Neo4j does not automatically drop relationships to complete this operation. This check protects the structural integrity of the graph, preventing dangling relationships pointing to nonexistent nodes.

The following example will throw an error if An is still connected to any node:

~~~cypher
MATCH (p:Person {personId: 'P-100'})
DELETE p
~~~

The exact error message depends on the Neo4j version, but the cause is that the node still has relationships. If business rules require keeping the related nodes, delete the selected relationships first and then delete the node once it is isolated. If business rules require removing all of the node's direct links, use DETACH DELETE.

## 2. DETACH DELETE Deletes a Node and Its Directly Attached Relationships

DETACH DELETE deletes the specified node together with every incoming or outgoing relationship on that node. The nodes at the other end of those relationships remain intact.

Example:

~~~cypher
MATCH (p:Person {personId: 'P-100'})
DETACH DELETE p
~~~

Suppose An has the following connections:

~~~text
(An:Person)-[:KNOWS]->(Binh:Person)
(Chi:Person)-[:FOLLOWS]->(An:Person)
(An:Person)-[:PURCHASED]->(Book:Product)
~~~

After executing DETACH DELETE on An:

- The An node is deleted.
- The KNOWS, FOLLOWS, and PURCHASED relationships directly attached to An are deleted.
- The Bình, Chi, and Book nodes remain.
- Other relationships among Bình, Chi, and Book are unaffected.

The key point to remember: DETACH DELETE deletes the node along with its directly adjacent relationships; it does not recursively delete nodes at the other end or the entire reachable subgraph.

### Comparing DELETE and DETACH DELETE

| Clause | Target deleted | Conditions and scope |
|---|---|---|
| DELETE r | Relationship r | Deletes the matched relationship; nodes at both ends remain |
| DELETE n | Node n | Succeeds only when n has no remaining relationships |
| DETACH DELETE n | Node n and all relationships directly attached to n | Nodes at the other end of those relationships remain |

DETACH means detaching the node from its links before deleting the node. It does not mean deleting all related nodes, is not an object-tree cascade delete mechanism, and does not automatically traverse multi-hop paths.

### Deleting Multiple Nodes at Once

You can MATCH multiple nodes and delete them all in one statement:

~~~cypher
MATCH (p:Person)
WHERE p.status = 'INACTIVE'
DETACH DELETE p
~~~

The set of deleted nodes consists of Person nodes whose status equals INACTIVE. All relationships attached to each selected node are also deleted. Nodes with other labels at the other end of those relationships still remain, even though the relationship between them and the Person is deleted.

Pay close attention to the scope of MATCH. If you omit WHERE in the example above, the query selects every node with the Person label. If a Person is linked to Movie, Order, or nodes with other labels, those relationships are also deleted when the Person is detached.

## 3. MATCH and WHERE Determine the Deletion Scope

DELETE and DETACH DELETE act on the variables bound by MATCH. Therefore, the precision of the MATCH pattern and WHERE conditions determines what data gets deleted.

### Identifying Targets by Business Key

When deleting a specific entity, use a stable, unique identifying property:

~~~cypher
MATCH (p:Person {personId: $personId})
DETACH DELETE p
~~~

The personId parameter is passed from the application. To safely assume each ID identifies a single Person, the data model must enforce uniqueness with an appropriate constraint, for example:

~~~cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personId IS UNIQUE
~~~

Constraints prevent multiple Person nodes from having the same personId. If legacy data already violates uniqueness, clean up the data before creating the constraint.

### Combining Multiple Conditions

You can use WHERE to narrow targets across multiple properties:

~~~cypher
MATCH (p:Person)
WHERE p.status = 'INACTIVE'
  AND p.lastActiveAt < date('2024-01-01')
DETACH DELETE p
~~~

This statement only selects Person nodes that satisfy both conditions. In real systems, clearly define timestamp semantics, time zones, and missing values before using date conditions as criteria for deleting data.

You can filter relationships before deleting if the business requirement only calls for removing one type of link. The following example only deletes matched FOLLOWS relationships:

~~~cypher
MATCH (p:Person {personId: $personId})-[r:FOLLOWS]->()
DELETE r
~~~

The Person node remains, and relationships of other types are preserved as well.

### What Happens When MATCH Finds Nothing?

If MATCH finds no nodes or relationships, the delete query has no targets to process and deletes nothing. This is useful when an application invokes a delete operation repeatedly, though the application should still decide explicitly how to respond when the target record does not exist.

## 4. Deleting a Selected Node Does Not Mean Deleting the Entire Related Graph

A common misconception is thinking DETACH DELETE also deletes nodes connected to the target node. Consider this graph:

~~~text
(UserA)-[:MEMBER_OF]->(Team)
(Team)-[:OWNS]->(Project)
(UserB)-[:MEMBER_OF]->(Team)
~~~

If you run:

~~~cypher
MATCH (u:User {userId: 'A'})
DETACH DELETE u
~~~

Only UserA and UserA's MEMBER_OF relationship are deleted. Team, Project, UserB, and the remaining relationships between them still exist.

If you want to delete Team as well, you must explicitly MATCH and delete Team. However, doing so can affect UserB and Project. Describe the exact set of nodes to delete in the query and inspect related links before executing.

Example of deleting a Team along with its direct relationships:

~~~cypher
MATCH (t:Team {teamId: $teamId})
DETACH DELETE t
~~~

UserA, UserB, and Project still exist after this operation, but the MEMBER_OF and OWNS relationships directly connected to Team are deleted. If business logic requires deleting the Project or members as well, define explicit rules and MATCH clauses for those nodes.

## 5. Deleting All Nodes in the Database Scope

A common command used when clearing test data is:

~~~cypher
MATCH (n)
DETACH DELETE n
~~~

MATCH (n) matches every node in the current graph. DETACH DELETE deletes all matched nodes along with their attached relationships. This operation has a very broad scope and can wipe out all business data in the connected database.

This command is not equivalent to dropping the database or deleting the schema. Indexes and constraints are schema elements managed separately; deleting nodes does not automatically delete index or constraint definitions. Those schema structures persist until managed by the corresponding schema commands.

Do not run this statement in an environment containing data you need to keep. When you need to clear a subset of data, MATCH by specific labels, keys, or business conditions. When data is shared across multiple teams or services, verify the connected database and environment before executing.

## 6. Inspecting Before Deleting

A safe workflow starts by running the exact same MATCH pattern as a read query to inspect the set of objects expected to be affected.

### Step 1: Count the Nodes That Will Be Selected

Instead of deleting immediately, run:

~~~cypher
MATCH (p:Person)
WHERE p.status = 'INACTIVE'
RETURN count(p) AS candidateCount
~~~

The result tells you how many Person nodes satisfy the condition. If the count looks unexpected, stop and review the condition.

### Step 2: Inspect Specific Nodes

~~~cypher
MATCH (p:Person)
WHERE p.status = 'INACTIVE'
RETURN p.personId AS personId, p.name AS name, p.status AS status
ORDER BY personId
LIMIT 50
~~~

Reviewing representative IDs and details helps catch overly broad WHERE conditions, anomalous data, or environment mix-ups.

### Step 3: Check Affected Relationships

~~~cypher
MATCH (p:Person)
WHERE p.status = 'INACTIVE'
OPTIONAL MATCH (p)-[r]-()
RETURN p.personId AS personId, count(r) AS connectedRelationships
ORDER BY personId
~~~

This query shows how many incoming or outgoing relationships each Person has. OPTIONAL MATCH keeps Person nodes even if they have no relationships. When counting, count(r) ignores null values, so an isolated node has a count of 0.

### Step 4: Run the Delete Statement with the Same Conditions

After confirming the target dataset, reuse the exact same MATCH and WHERE pattern:

~~~cypher
MATCH (p:Person)
WHERE p.status = 'INACTIVE'
DETACH DELETE p
~~~

In environments with concurrent data changes, the earlier inspection results may differ from the dataset at the moment of deletion. For critical operations, coordinate transaction boundaries, access permissions, approval workflows, and appropriate maintenance windows.

## 7. Transactions and Batch Deletion

A standard DELETE or DETACH DELETE statement executes inside a transaction. If the statement fails, the transaction can roll back its changes. When a business action involves multiple related operations, placing them in the same transaction ensures consistency.

In a Spring Data Neo4j application, you can declare delete queries on a repository:

~~~java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("""
        MATCH (p:Person {personId: $personId})
        DETACH DELETE p
        """)
    void deletePersonGraphByPersonId(String personId);
}
~~~

The method name is chosen by the application; the Cypher body defines the actual behavior. For deletions invoked from the service layer, place the transaction boundary at the service level:

~~~java
@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public void removePerson(String personId) {
        people.deletePersonGraphByPersonId(personId);
    }
}
~~~

This example focuses on where to place the transaction; the application still needs the appropriate Spring Data Neo4j and transaction manager configuration. Verify the actual behavior of the repository method with your version of SDN and design proper feedback when the personId does not exist.

### When Is Batch Deletion Needed?

A single transaction deleting too many nodes and relationships can consume significant memory, hold locks for a long time, and degrade concurrent operations. For large datasets, you can split the work into smaller transactions using a transaction subquery if your Neo4j version supports it:

~~~cypher
MATCH (p:Person)
WHERE p.status = 'INACTIVE'
CALL {
    WITH p
    DETACH DELETE p
} IN TRANSACTIONS OF 500 ROWS
~~~

This pattern passes input rows into a subquery and performs deletions in batches of 500 rows. The IN TRANSACTIONS syntax must be executed in an implicit transaction, such as running a query directly from Neo4j Browser or via a driver in auto-commit mode; do not place this query inside an already open explicit transaction, such as a service method wrapped in @Transactional.

Batches commit independently. If a later batch encounters an error, previously committed batches retain their changes. Therefore, before using this approach, prepare for resumability, progress tracking, and handling remaining data. Test on representative data and pick a batch size suited to your system load.

If you only want to delete up to a small cap for verification, you can limit the MATCH set:

~~~cypher
MATCH (p:Person)
WHERE p.status = 'INACTIVE'
WITH p
ORDER BY p.personId
LIMIT 100
DETACH DELETE p
~~~

This query processes at most 100 selected rows per run. ORDER BY makes the selection order predictable when personId has suitable values. This is not an automatic multi-batch mechanism; to delete the rest, the application must invoke it repeatedly in a controlled manner and verify the remaining count.

## 8. Common Mistakes and Misconceptions

| Situation | Cause | How to handle |
|---|---|---|
| DELETE node throws an error | Node still has incoming or outgoing relationships | Delete the necessary relationships first, or use DETACH DELETE if business rules allow |
| Deleting a Person removes links to other nodes | DETACH DELETE deletes all direct relationships of that Person | Check the relationships and nodes at the other end before deleting |
| More data deleted than expected | MATCH is missing conditions or WHERE is not strict enough | Run a RETURN query first, checking the count and sample records |
| No nodes are deleted | MATCH finds no nodes or conditions do not match | Check labels, keys, data types, and filter values |
| Using DETACH DELETE on a relationship | DETACH DELETE takes a node as its deletion target | Use DELETE r for relationships |
| Intended to delete a property but deleted the node | Confused node deletion with property removal | Use REMOVE for properties or labels with the proper Cypher syntax |
| Large batch deletion gets interrupted | Transaction is too large or a later batch fails | Split into batches, track progress, and design safe resumption |

A useful habit is to always read the statement back like a business sentence: "Which nodes and relationships am I matching with MATCH; which exact variable will DELETE remove; which direct links will DETACH strip away?" If you cannot answer clearly, do not execute it yet.

## 9. Practice Exercises

Suppose the graph has Person, Team, and Project nodes. A Person can be MEMBER_OF a Team; a Team can OWNS a Project; a Person can also KNOWS another Person.

Write and explain the following queries:

1. Delete the KNOWS relationship from An to Bình while keeping both nodes intact.
2. Delete a Person with a given personId along with all of that person's direct relationships.
3. Find Person nodes with status INACTIVE, count them, and display up to 20 IDs before deleting.
4. Delete a Team by teamId and explain what happens to Person, Project, and their relationships.
5. Write a query that deletes at most 50 Person nodes ordered by personId, then explain why it only processes a subset of data per execution.
6. Explain the difference in rollback behavior between a single delete transaction and a deletion split into multiple IN TRANSACTIONS batches.

Verification hints:

- For question 1, the variable passed to DELETE must be the relationship.
- For questions 2 and 4, list the target node and all direct relationships that will be deleted.
- For questions 3 and 5, use the exact same filter conditions in both the inspection query and the delete query.
- For question 6, contrast single-transaction rollback with independently committed batches.

## 10. Summary

DELETE removes relationships or isolated nodes. DETACH DELETE removes a node together with all relationships directly attached to it; the nodes at the other end of those relationships remain. The affected data scope starts from the variables bound by MATCH, so MATCH patterns and WHERE conditions must be carefully designed and verified.

When integrating delete operations into a Spring Data Neo4j application, pick the right Cypher clause, place transaction boundaries appropriately, use parameters for input values, and verify the count of target records beforehand. For large datasets, batching can reduce the pressure of a long-running transaction, but you must account for each batch committing independently and potentially leaving partial progress if an error occurs.
