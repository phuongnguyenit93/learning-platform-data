# Multiple Relationships of the Same Type Between the Same Pair of Nodes

In Neo4j, a pair of nodes can be connected by multiple relationships of the same type and direction. These parallel relationships are a valid structure in a property graph. They represent independent interactions between the same two entities—for example, a person reviewing the same movie multiple times, two accounts making multiple money transfers, or a customer having multiple transactions with the same store.

The key point is that each relationship has its own identity and can carry its own set of properties. Therefore, two relationships of the same type between the same pair of nodes can still represent two distinct events. When working with Spring Data Neo4j (SDN), you need to choose an appropriate collection type and use a **@RelationshipProperties** class when you want to map each relationship's attributes into a separate Java object.

After this lesson, you will be able to:

- Explain why Neo4j allows multiple relationships of the same type between the same two nodes.
- Distinguish between creating a new relationship and ensuring a relationship exists using **CREATE** and **MERGE**.
- Design properties that identify each interaction and decide when to create an event node instead.
- Map multiple parallel relationships using **List** and **@RelationshipProperties**.
- Query, update, and delete a single relationship accurately without unintentionally affecting other relationships.

## 1. Parallel Relationships in a Property Graph

A relationship in Neo4j connects a start node to a target node, has a type, and can have properties. A node can have multiple outgoing or incoming relationships. Neo4j also allows multiple relationships with the same start node, target node, and type.

For example, a person can submit two different reviews for the same movie at two different times:

~~~mermaid
flowchart LR
    P["Person<br/>personCode: P-01"]
    M["Movie<br/>movieCode: M-10"]
    P -->|REVIEWED<br/>reviewCode: R-100<br/>score: 5| M
    P -->|REVIEWED<br/>reviewCode: R-101<br/>score: 4| M
~~~

Both edges have the **REVIEWED** type and go from **Person** to **Movie**, yet each edge describes a separate review. The **reviewCode**, **score**, and **createdAt** properties can differ between the two relationships.

Do not confuse parallel relationships with two relationships in opposite directions. A relationship in Neo4j always has a defined stored direction. A directed Cypher pattern such as **(a)-[:REVIEWED]->(b)** only matches from **a** to **b**; an undirected pattern such as **(a)-[:REVIEWED]-(b)** can match relationships in either direction. An undirected pattern does not change the direction stored in the graph.

Each relationship is a separate link entity in the graph that can be queried and updated independently. If you only return the target node, the query result may repeat the same node when multiple relationships match. If you want to distinguish each interaction, return the relationship itself or its identifying properties.

## 2. When Do You Need Multiple Relationships of the Same Type?

Use multiple relationships of the same type when each link represents a separate interaction or event between two entities, and that event can be described concisely by relationship properties.

| Business Scenario | Source Node | Relationship | Target Node | Example Properties |
|---|---|---|---|---|
| Reviewing a movie multiple times | Person | **REVIEWED** | Movie | reviewCode, score, createdAt |
| Making multiple money transfers | Account | **TRANSFERRED** | Account | transferCode, amount, occurredAt |
| Sending messages between two people | Person | **SENT_MESSAGE** | Person | messageCode, content, sentAt |
| Following, unfollowing, and following again | Person | **FOLLOWED** | Person | followCode, startedAt |

Before creating multiple relationships, determine whether each edge has its own distinct meaning or is merely duplicate data caused by a write error. For example, two **REVIEWED** records with different **reviewCode** values can be two valid reviews. Two identical relationships created again due to a request retry may be unintended duplicate data.

If an event has a complex lifecycle, involves multiple participating entities, or needs to be referenced from multiple places, consider modeling the event as a separate node. For example, a money transfer has a transaction code, processing status, approver, source account, target account, and change history. In that case, a **Transfer** node connected to two **Account** nodes can be clearer than packing all information onto a relationship.

## 3. Creating Parallel Relationships with Cypher

### Use CREATE when each call is a new interaction

**CREATE** always creates the specified pattern. If the statement runs twice, the two executions can create two separate relationships even with the same type and the same pair of nodes.

~~~cypher
MATCH (p:Person {personCode: $personCode})
MATCH (m:Movie {movieCode: $movieCode})
CREATE (p)-[:REVIEWED {
    reviewCode: $reviewCode1,
    score: 5,
    createdAt: datetime()
}]->(m)
CREATE (p)-[:REVIEWED {
    reviewCode: $reviewCode2,
    score: 4,
    createdAt: datetime()
}]->(m)
~~~

The two **CREATE** clauses create two independent **REVIEWED** relationships. Both connect **p** to **m**, but carry different **reviewCode** and **score** values. Parameters such as **$personCode** and **$reviewCode1** make the statement reusable and avoid concatenating input data directly into the Cypher string.

If the application writes one review per request, a statement creating one relationship is usually easier to control:

~~~cypher
MATCH (p:Person {personCode: $personCode})
MATCH (m:Movie {movieCode: $movieCode})
CREATE (p)-[r:REVIEWED {
    reviewCode: $reviewCode,
    score: $score,
    createdAt: datetime()
}]->(m)
RETURN r.reviewCode AS reviewCode, r.score AS score
~~~

**CREATE** is appropriate when each request genuinely represents a new event. If a client might resend the same request after a timeout, design an idempotency key or event-identification mechanism to avoid creating duplicate relationships on retry.

### Use MERGE when you need to ensure a relationship by business key

**MERGE** finds an existing pattern or creates it if it does not exist. With multiple parallel relationships, you must specify exactly what makes a relationship the same event. Matching only the type and the two endpoint nodes is usually not enough to distinguish multiple interactions.

~~~cypher
MATCH (p:Person {personCode: $personCode})
MATCH (m:Movie {movieCode: $movieCode})
MERGE (p)-[r:REVIEWED {reviewCode: $reviewCode}]->(m)
ON CREATE SET
    r.score = $score,
    r.createdAt = datetime()
RETURN r.reviewCode AS reviewCode, r.score AS score
~~~

In this example, **reviewCode** is the business key used to identify a review within the scope of the person and movie pair. If the statement is run again with the same two nodes and the same **reviewCode**, **MERGE** can match the existing relationship instead of creating another review. With a new **reviewCode**, a new relationship is created.

**MERGE** matches the pattern and the properties declared inside the pattern. If **score** is included in the pattern, an existing review with a different score might not match that pattern and cause another relationship to be created. Therefore, use only the event-identifying attributes in the **MERGE** pattern; place mutable attributes in **ON CREATE SET** or **ON MATCH SET**.

In this example, the two endpoint nodes are found using **MATCH** before calling **MERGE**. When merging a relationship between two already-bound nodes like this, Neo4j locks on the two endpoint nodes as needed to handle concurrent writes of the same pattern. If **reviewCode** must be unique across all **REVIEWED** relationships, add a relationship property uniqueness constraint. This constraint is supported starting in Neo4j 5.7:

~~~cypher
CREATE CONSTRAINT review_code_unique IF NOT EXISTS
FOR ()-[r:REVIEWED]-()
REQUIRE r.reviewCode IS UNIQUE
~~~

The constraint above protects the uniqueness of **reviewCode** across all relationships of type **REVIEWED**, even when the relationships connect different pairs of nodes. If the code is only unique within the scope of a single pair of nodes, choose an appropriate business key and design corresponding validation. Constraints also protect data when other write paths bypass this **MERGE** statement.

The **personCode** and **movieCode** properties used to look up endpoint nodes should also be protected by uniqueness constraints so a business code does not accidentally match multiple nodes:

~~~cypher
CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personCode IS UNIQUE;

CREATE CONSTRAINT movie_code_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.movieCode IS UNIQUE;
~~~

### Counting and viewing individual relationships

To list each review, return the relationship variable:

~~~cypher
MATCH (p:Person {personCode: $personCode})
      -[r:REVIEWED]->
      (m:Movie {movieCode: $movieCode})
RETURN r.reviewCode AS reviewCode,
       r.score AS score,
       r.createdAt AS createdAt
ORDER BY r.createdAt DESC
~~~

Each matching relationship produces one result row. If you only return **m**, the same movie node can appear multiple times because there are multiple **REVIEWED** relationships. You can use **RETURN DISTINCT m** if the goal is a unique list of movies, though **DISTINCT** removes the distinction between the multiple reviews.

To count interactions:

~~~cypher
MATCH (p:Person {personCode: $personCode})
      -[r:REVIEWED]->
      (m:Movie {movieCode: $movieCode})
RETURN count(r) AS reviewCount,
       avg(r.score) AS averageScore
~~~

**count(r)** counts matching relationships; **avg(r.score)** computes the average score across reviews. When aggregating statistics, clearly determine whether you are counting nodes, relationships, or unique events by business key.

## 4. Mapping Multiple Relationships in Spring Data Neo4j

In SDN, a relationship field can be a collection. When each relationship has its own properties, use a class annotated with **@RelationshipProperties**. Each element in the collection represents one relationship and references the target node via **@TargetNode**.

For example, **Person** can review the same **Movie** multiple times:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String personCode;

    @Relationship(
        type = "REVIEWED",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Review> reviews = new ArrayList<>();

    // Constructors, getters, and domain methods are omitted.
}
~~~

Target node:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String movieCode;
    private String title;

    // Constructors, getters, and setters are omitted.
}
~~~

Relationship class:

~~~java
import java.time.LocalDateTime;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Review {

    @RelationshipId
    private Long id;

    private String reviewCode;
    private int score;
    private LocalDateTime createdAt;

    @TargetNode
    private Movie movie;

    // Constructors, getters, and setters are omitted.
}
~~~

Here:

- **Person** and **Movie** are node entities.
- **@Relationship(type = "REVIEWED")** defines the type and direction of the edges outgoing from **Person**.
- **List<Review>** holds multiple relationship objects, even when multiple elements point to the same **Movie**.
- **@RelationshipProperties** indicates that **Review** describes relationship properties.
- **@TargetNode** specifies the target node of each relationship.
- **@RelationshipId** is an internal identifier for SDN to recognize the relationship when materializing and updating the graph. The relationship properties class needs this field so SDN can determine which relationship can be safely overwritten when saving the graph.

**reviewCode** is a business code managed by the application; **id** annotated with **@RelationshipId** serves SDN's internal mapping. Do not use the internal relationship ID as a transaction code or public identifier in an API. If you need to look up a specific review from business logic, use **reviewCode** and enforce uniqueness within the chosen scope.

### Why use List?

When multiple relationships of the same type can point to the same target node, **List<Review>** directly reflects the number of relationships and retains multiple elements that share the same target. Using **Set** can drop elements if the relationship class's **equals()** and **hashCode()** treat two elements as equal—for example, based solely on **movie**. If the business needs to preserve every interaction, avoid equality rules that merge distinct relationships.

Element order in a Java **List** does not automatically imply relationship creation order in Neo4j. When chronological order is needed, sort explicitly by **createdAt** in the query or in application logic.

## 5. Creating and Updating Relationships from a Repository

The application can update the object graph and then save the source entity. For example:

~~~java
Review first = new Review(
    "R-100",
    5,
    LocalDateTime.now(),
    movie
);

Review second = new Review(
    "R-101",
    4,
    LocalDateTime.now(),
    movie
);

person.getReviews().add(first);
person.getReviews().add(second);

Person saved = personRepository.save(person);
~~~

This example illustrates two distinct **Review** objects referencing the same **Movie**. SDN uses the relationship collection to persist the corresponding edges. The **Review** class needs constructors and accessors compatible with the mapping strategy of the SDN version the application uses. If designing immutable entities, replace the collection with a new copy and obtain the new instance from the domain method before calling **save()**.

When a relationship already exists, SDN must identify the exact edge to update instead of creating a new one. **@RelationshipId** provides the internal identifier of the materialized relationship. If the application constructs a new relationship object without preserving the old edge's identity, SDN may treat it as a new relationship. Retain the loaded relationship objects or use an explicit Cypher query by business key when updating a single event.

With a custom query, the repository can return a projection containing the data of each relationship:

~~~java
import java.time.LocalDateTime;

public interface ReviewSummary {
    String getReviewCode();
    Integer getScore();
    LocalDateTime getCreatedAt();
    String getMovieTitle();
}
~~~

~~~java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository
        extends Neo4jRepository<Person, Long> {

@Query("""
    MATCH (p:Person {personCode: $personCode})
          -[r:REVIEWED]->
          (m:Movie {movieCode: $movieCode})
    RETURN r.reviewCode AS reviewCode,
           r.score AS score,
           r.createdAt AS createdAt,
           m.title AS movieTitle
    ORDER BY r.createdAt DESC
    """)
List<ReviewSummary> findReviews(
    @Param("personCode") String personCode,
    @Param("movieCode") String movieCode
);
}
~~~

Projections allow reading individual reviews without loading the entire object graph. The aliases in **RETURN** must match the properties or getters of the projection. If returning entities, write the query following SDN's mapping rules and return sufficient data to reconstruct the graph.

## 6. Updating or Deleting Exactly One Relationship

When there are multiple relationships of the same type between two nodes, a query filtering only by the two endpoints and the type will match multiple edges. To modify a specific interaction, filter by a business key or a sufficiently unique identifying attribute.

Updating the score of one review:

~~~cypher
MATCH (p:Person {personCode: $personCode})
      -[r:REVIEWED {reviewCode: $reviewCode}]->
      (m:Movie {movieCode: $movieCode})
SET r.score = $newScore
RETURN r.reviewCode AS reviewCode, r.score AS score
~~~

Deleting one review:

~~~cypher
MATCH (p:Person {personCode: $personCode})
      -[r:REVIEWED {reviewCode: $reviewCode}]->
      (m:Movie {movieCode: $movieCode})
DELETE r
~~~

The **reviewCode** condition must identify a single review within the node pair. If the code is not unique, the statement may update or delete multiple relationships. Where uniqueness must be guaranteed, design an appropriate constraint or model the event as a node with a unique key.

Conversely, the query below deletes all **REVIEWED** relationships between the selected person and movie:

~~~cypher
MATCH (p:Person {personCode: $personCode})
      -[r:REVIEWED]->
      (m:Movie {movieCode: $movieCode})
DELETE r
~~~

Only use the multi-edge delete pattern when the business genuinely requires deleting the entire review history of that pair of nodes. If you need to delete a single event, add identifying criteria before executing.

## 7. When Should a Relationship Become an Event Node?

Relationship properties fit compact events tightly coupled to exactly two nodes that do not need relationships of their own. When an event becomes an independent business object, consider modeling it as a node.

| Criterion | Relationship with Properties | Event Node |
|---|---|---|
| Number of primary endpoints | Two nodes | Can connect multiple nodes |
| Own attributes | Yes | Yes |
| Independent business identity | Can store properties, but identity remains the relationship | More natural with its own ID or business key |
| Relationships with other entities | Limited; usually must go through the two endpoints | Can have many relationships of its own |
| Examples | A movie review | Orders, money transfers with a lifecycle, support tickets |

Example of modeling a transaction as a node:

~~~cypher
(source:Account)-[:SENT]->(transfer:Transfer)
(transfer)-[:RECEIVED_BY]->(target:Account)
~~~

The **Transfer** node can store the transaction code, amount, status, and timestamp; other nodes such as approvers or refund requests can connect directly to the transfer. This modeling approach avoids turning a relationship into a dumping ground for too much information and gives the event its own lifecycle.

## 8. Common Pitfalls

**Assuming a pair of nodes can have only one relationship per type.** Neo4j allows multiple parallel edges. Check the actual relationship count instead of assuming a pair of nodes has only one link.

**Using MERGE without specifying a business key.** If you use only the type and the two endpoints, distinct interactions may be merged or misidentified. Identify which attributes distinguish each event.

**Using CREATE when requests can be retried.** Repeated requests can create duplicate relationships. Use an idempotency key and a **MERGE** strategy tailored to that key.

**Returning only the target node when edges need to be distinguished.** Multiple relationships can cause the same node to appear multiple times in the result. Return the relationship variable and identifying properties.

**Using Set for interactions that may share the same target.** **equals()** and **hashCode()** rules can drop elements. Use **List** when every relationship must be preserved.

**Updating or deleting by type and two endpoints.** This pattern can match all parallel relationships. Add a business key or sufficiently selective conditions.

**Using the internal relationship ID as a business code.** Store a separate, stable business code with clear uniqueness rules.

## 9. Self-Check

1. Does Neo4j allow two nodes to be connected by multiple relationships of the same type and direction? How can each relationship differ?
2. When should **CREATE** be used, and when should **MERGE** be used to write relationships?
3. Why is **List<Review>** more suitable than **Set<Review>** if multiple reviews point to the same movie?
4. How do **@RelationshipId** and **reviewCode** differ?
5. Why can a delete statement filtering only by two nodes and a relationship type delete multiple edges?
6. Name one sign that an event should be modeled as a node instead of relationship properties.

**Practice Exercise:** Design a graph for a business case where an account can transfer money multiple times to the same target account. Each transfer has a transaction code, amount, timestamp, and status. Write two Cypher statements: one using **CREATE** to record a new transfer and one using **MERGE** by transaction code to handle request retries. Then model **Account** with **List<TransferRelationship>** and the corresponding **@RelationshipProperties** class in SDN. Write a query that returns each transfer, then write a query that updates the status of a single transfer by its transaction code.

## References

- [Spring Data Neo4j — Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Neo4j Cypher Manual — CREATE](https://neo4j.com/docs/cypher-manual/current/clauses/create/)
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
