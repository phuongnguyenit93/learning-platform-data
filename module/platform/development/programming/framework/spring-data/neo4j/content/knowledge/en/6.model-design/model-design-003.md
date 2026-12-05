# Relationship with Properties or Intermediate Node?

In a Neo4j graph model, an association between two entities can be represented directly by a relationship with properties, or by an intermediate node standing between two or more entities. Both approaches are valid, but they express different data semantics. Choosing the right one makes the graph easier to query, easier to map with Spring Data Neo4j, and aligned with the business lifecycle.

With `SPRING_DATA_NEO4J`, the framework supports mapping relationship properties via `@RelationshipProperties`, `@TargetNode`, and `@Relationship`. When the association itself becomes an entity with its own identity, state, and relationships, model it as a node annotated with `@Node`. This lesson uses a course enrollment example to distinguish the two cases.

## 1. Start from the meaning of the data

Suppose the system has two entities: `Student` and `Course`. A student enrolls in a course. The enrollment association may include an enrollment date, status, and final score.

If this information only describes the link between the student and the course, we can place it directly on the relationship:

```mermaid
flowchart LR
    S[Student] -->|ENROLLED_IN\nenrolledAt, status, finalScore| C[Course]
```

If an enrollment instance has its own code, can be approved by an instructor, and has payments, certificates, or processing history, it has become a business object. In that case, use an `Enrollment` node:

```mermaid
flowchart LR
    S[Student] -->|HAS_ENROLLMENT| E[Enrollment\nid, enrolledAt, status]
    E -->|FOR_COURSE| C[Course]
    E -->|APPROVED_BY| I[Instructor]
    E -->|ISSUED_CERTIFICATE| K[Certificate]
```

In the second model, `Enrollment` can link to many other node types and be queried independently. This is something a single relationship cannot provide: a relationship always connects exactly two nodes and cannot serve as an endpoint of another relationship.

## 2. When to use a relationship with properties?

A Neo4j relationship does more than indicate that two nodes are connected. It has a direction, a relationship type, and can hold key-value pairs describing how the two nodes relate to each other.

For example:

```cypher
MATCH (s:Student {id: $studentId})
MATCH (c:Course {id: $courseId})
MERGE (s)-[r:ENROLLED_IN]->(c)
ON CREATE SET r.enrolledAt = date($enrolledAt),
              r.status = 'ACTIVE'
ON MATCH SET r.status = 'ACTIVE'
RETURN s, r, c;
```

Here, `enrolledAt` and `status` describe the link between one student and one course. There is no need to create a node just to hold these two properties. You can add other details such as `role`, `since`, `weight`, `rating`, or `quantity` as long as they remain attributes of the relationship itself.

A relationship with properties fits well when:

- The data is meaningful only when considered together with the two endpoints of the relationship.
- The association does not need to be referenced as an independent entity.
- There is no need to connect that relationship to another node.
- The main operations are creating, finding, and updating the link between two nodes.
- Queries typically start at one endpoint and traverse the relationship to the other endpoint.

Some common examples:

| Relationship | Properties that can live on the relationship |
|---|---|
| `ACTED_IN` between `Person` and `Movie` | `role`, `screenTime` |
| `RATED` between `User` and `Product` | `score`, `ratedAt`, short `comment` |
| `WORKED_AT` between `Person` and `Company` | `startDate`, `endDate`, `jobTitle` |
| `TRANSFERRED_TO` between two `Account` nodes | `amount`, `occurredAt`, `referenceCode` |

Do not automatically turn every relationship that has properties into a node. Properties are a natural part of relationships in the property graph model; having `startDate`, `endDate`, or `role` alone is not enough to conclude that an intermediate node is needed.

## 3. Mapping relationship properties in Spring Data Neo4j

Spring Data Neo4j uses `@RelationshipProperties` to map a relationship's properties into a Java class. This class is not a node entity. It needs exactly one `@TargetNode` field pointing to the node at the other end of the relationship and an internal ID managed by the framework to identify the relationship when persisting.

Example with `Student` enrolling in `Course`:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

import java.time.LocalDate;
import java.util.HashSet;
import java.util.Set;

@Node("Student")
public class Student {

    @Id
    private String id;

    private String name;

    @Relationship(type = "ENROLLED_IN")
    private Set<EnrollmentDetails> enrollments = new HashSet<>();
}

@Node("Course")
public class Course {

    @Id
    private String id;

    private String title;
}

@RelationshipProperties
public class EnrollmentDetails {

    @Id
    @GeneratedValue
    private Long id;

    private LocalDate enrolledAt;
    private String status;
    private Integer finalScore;

    @TargetNode
    private Course course;

    public EnrollmentDetails(Course course, LocalDate enrolledAt, String status) {
        this.course = course;
        this.enrolledAt = enrolledAt;
        this.status = status;
    }
}
```

Key points to understand in the example:

- `@Relationship(type = "ENROLLED_IN")` declares the relationship represented by the `enrollments` collection. Spring Data Neo4j's default direction is `OUTGOING`, i.e., from `Student` to `Course`.
- `EnrollmentDetails` holds properties stored on the relationship; it does not create an `EnrollmentDetails` label or node in Neo4j.
- `@TargetNode` points to `Course`, the target node of the relationship in this context.
- The `Long id` field with `@Id @GeneratedValue` is an internal ID for Spring Data Neo4j to track the relationship during writes. The framework manages this field; do not use it as a business enrollment code or assign values to it manually.
- A `@RelationshipProperties` class must not be annotated with `@Node` and must have exactly one `@TargetNode` field.

When saving `Student` along with its `enrollments` collection, Spring Data Neo4j uses metadata to create or update the corresponding relationships. The `Course` entity at the other end remains an independent node entity. If relationships need to be loaded along with their properties, the query must return enough of the graph for the converter to map them.

Querying relationship properties with Cypher:

```cypher
MATCH (s:Student {id: $studentId})-[r:ENROLLED_IN]->(c:Course)
WHERE r.status = 'ACTIVE'
RETURN c.title AS courseTitle,
       r.enrolledAt AS enrolledAt,
       r.status AS status,
       r.finalScore AS finalScore;
```

Here, `r` is a relationship, so you can access `r.status`, `r.enrolledAt`, and `r.finalScore` directly. There is no need for an extra hop through an intermediate node.

## 4. When should you create an intermediate node?

An intermediate node is appropriate when the association has its own identity or lifecycle. For example, a course enrollment may have an enrollment code, be approved or canceled, have payments, issue a certificate, and track status change history. This is no longer just a property on an edge between `Student` and `Course`.

Cypher model:

```cypher
MATCH (s:Student {id: $studentId})
MATCH (c:Course {id: $courseId})
CREATE (s)-[:HAS_ENROLLMENT]->
       (e:Enrollment {
           id: $enrollmentId,
           enrolledAt: date($enrolledAt),
           status: 'PENDING'
       })-[:FOR_COURSE]->(c)
RETURN s, e, c;
```

The `Enrollment` node is an object that can be identified by its own ID. It can also connect to other entities:

```cypher
MATCH (e:Enrollment {id: $enrollmentId})
MATCH (i:Instructor {id: $instructorId})
MATCH (k:Certificate {id: $certificateId})
MERGE (e)-[:APPROVED_BY]->(i)
MERGE (e)-[:ISSUED_CERTIFICATE]->(k)
RETURN e, i, k;
```

These `APPROVED_BY` and `ISSUED_CERTIFICATE` links attach directly to the specific enrollment instance. If you only used the `ENROLLED_IN` relationship, you could not connect a relationship to `Instructor` or `Certificate`; the `Enrollment` node solves that by turning the enrollment into a node capable of participating in multiple relationships.

In Spring Data Neo4j, an intermediate node is mapped like a regular entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.time.LocalDate;
import java.util.HashSet;
import java.util.Set;

@Node("Enrollment")
public class Enrollment {

    @Id
    private String id;

    private LocalDate enrolledAt;
    private String status;

    @Relationship(type = "FOR_COURSE")
    private Course course;

    @Relationship(type = "APPROVED_BY")
    private Instructor approvedBy;

    @Relationship(type = "ISSUED_CERTIFICATE")
    private Certificate certificate;
}

@Node("Student")
public class Student {

    @Id
    private String id;

    @Relationship(type = "HAS_ENROLLMENT")
    private Set<Enrollment> enrollments = new HashSet<>();
}
```

In the example, `Enrollment.id` is an application-assigned ID property. You can use a UUID or a business code and create a unique constraint on the `Enrollment` label:

```cypher
CREATE CONSTRAINT enrollment_id_unique IF NOT EXISTS
FOR (e:Enrollment)
REQUIRE e.id IS UNIQUE;
```

If `Enrollment` needs to be managed independently via a repository, it can be an aggregate or entity that a service loads, updates status on, and saves by ID. It can also hold additional properties such as `paymentReference`, `cancelledAt`, `attemptNumber`, or link to `Payment`, `Instructor`, `Certificate`, and `AuditEvent`.

## 5. Comparing the two models through queries

### Relationship properties

Find the courses a student is currently enrolled in:

```cypher
MATCH (s:Student {id: $studentId})-[r:ENROLLED_IN]->(c:Course)
WHERE r.status = 'ACTIVE'
RETURN c.id, c.title, r.enrolledAt, r.finalScore
ORDER BY r.enrolledAt DESC;
```

The query traverses from the student across a single relationship to the course. Attributes of the enrollment sit directly on `r`.

### Intermediate node

Find the courses, enrollment status, and approver:

```cypher
MATCH (s:Student {id: $studentId})
      -[:HAS_ENROLLMENT]->(e:Enrollment)
      -[:FOR_COURSE]->(c:Course)
OPTIONAL MATCH (e)-[:APPROVED_BY]->(i:Instructor)
RETURN e.id AS enrollmentId,
       c.title AS courseTitle,
       e.status AS status,
       i.name AS approvedBy
ORDER BY e.enrolledAt DESC;
```

The query adds one hop through `Enrollment`, but from here it can branch out to payment, certificate, or moderation details. The intermediate node creates an anchor to query a specific enrollment and the data attached to it.

When putting custom Cypher into `@Query`, you must return the nodes and relationships that the result type needs to map. For projections, return columns with aliases matching the projection properties. A query that runs fine in Neo4j Browser will not necessarily reconstruct the full entity graph automatically if the `RETURN` clause does not supply enough data.

## 6. Decision table

| Design question | Relationship with properties | Intermediate node |
|---|---|---|
| Does the link only need to connect two nodes? | Fits well | Works, but adds structural overhead |
| Do attributes only describe how the two nodes relate? | Fits well | Usually unnecessary |
| Does the association have its own business ID? | Can have an internal ID for SDN, but is not an independent entity | Fits when a dedicated business ID is needed |
| Does the association need to connect to a third node? | Cannot connect a relationship directly to another node | Fits well |
| Does it have its own lifecycle like approval, cancellation, or payment? | Fits if it is just a few simple states on the edge | Fits when states and processing steps belong to a business object |
| Do you need to query independently by the association's code? | Usually requires going through endpoints or filtering relationships | Can `MATCH` the node directly by label and ID |
| Do you need to reuse one association object in multiple contexts? | Limited | Fits well |
| Do you want a compact model and short query paths? | Fits well | Adds an extra node and hop |

A useful rule of thumb: if the business question is "How is A related to B?", relationship properties are usually enough. If the question is "What object is this association instance, what is its code, what is its status, who processed it, and what else does it connect to?", consider an intermediate node.

## 7. Cases that require careful thought

### Repeated relationships between the same two nodes

Neo4j allows multiple relationships of the same type between a pair of nodes. For example, a student can re-enroll in the same course across different terms. If using relationship properties, you must define what identifies each enrollment instance and include distinguishing properties such as `term` or `attempt` in the pattern when using `MERGE`:

```cypher
MATCH (s:Student {id: $studentId})
MATCH (c:Course {id: $courseId})
MERGE (s)-[r:ENROLLED_IN {term: $term, attempt: $attempt}]->(c)
ON CREATE SET r.enrolledAt = date(),
              r.status = 'ACTIVE'
RETURN r;
```

If an enrollment has its own code, requires payment, approval, or independent history tracking, an `Enrollment` node usually expresses it more clearly. Whichever model you choose, clearly define the criteria that distinguish two enrollment instances so `MERGE` does not accidentally reuse an old one.

### Multiple parties participating in one event

A relationship in Neo4j always connects exactly two nodes. If an event involves a student, a course, an approving instructor, and a certificate, a single relationship cannot connect all four nodes simultaneously. An intermediate node represents that event and creates edges to each party.

### Sharing the same context

If multiple people participate in the same event or receive the same content, an intermediate node lets you store the shared data once and link multiple people to the same node. This avoids duplicating content across many relationships and makes querying co-participants much easier.

### History and versioning

If you need to store versions or state-change events over time, intermediate nodes can represent each event or state, with temporal properties and relationships chained together. Avoid overwriting a single status property if the business requires querying historical states.

## 8. Common design mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Creating an intermediate node for every relationship with `since` or `role` | Misconception that relationships cannot hold properties | Place attributes directly on the relationship if they only describe the connection |
| Using a relationship for a transaction that has a code, payment, and approval | Modeling a business object as a simple edge | Create an intermediate node to manage ID, state, and related links |
| Cannot query an event by its own code | The event exists only as a relationship | Switch to an intermediate node if independent lookup by code is needed |
| `MERGE` accidentally reuses an old relationship | Pattern omits properties that distinguish association instances | Define a key for the association instance or use an intermediate node with its own ID |
| Saving relationship properties without an internal ID field | `@RelationshipProperties` class does not meet SDN mapping requirements | Add a `Long` field with `@Id @GeneratedValue` per current configuration |
| `@TargetNode` points to the wrong endpoint | Confusing relationship direction with the Java owning side | Check `direction` and the target node's meaning in the mapping context |
| Loading an unexpectedly large graph | Declaring the same bidirectional relationship across many entities causes SDN to expand the mapped graph | Declare only the needed owning direction and control returned data in `RETURN` |

When designing, start from business questions and the queries you need to support. Sketch nodes, relationships, properties, and directions before writing Java entities. Only then decide whether an association is a relationship-properties class or an independent node. This prevents the Java class model from driving the wrong graph structure.

## 9. Self-check

1. A `WORKED_AT` relationship has `startDate`, `endDate`, and `jobTitle`. When should these properties live directly on the relationship?
2. Why does `@RelationshipProperties` require a `@TargetNode` field?
3. In modern Spring Data Neo4j, what purpose does a `Long` field with `@Id @GeneratedValue` serve in a relationship properties class?
4. If an enrollment has its own code, approver, and certificate, why is an `Enrollment` node a better fit than a single relationship?
5. Does Neo4j allow multiple relationships of the same type between the same two nodes? When using `MERGE`, how should different association instances be distinguished?
6. Why can declaring bidirectional relationships across many entities cause Spring Data Neo4j to load a larger graph than expected?

When an association only describes how two nodes connect, a relationship with properties keeps the graph compact and natural. When the association has its own identity, lifecycle, or separate connections, an intermediate node models it as a true entity. Spring Data Neo4j supports both approaches: `@RelationshipProperties` for edge properties and `@Node`/`@Relationship` for intermediate objects.

## References

- [Spring Data Neo4j — Metadata-based mapping: relationship properties](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — `@RelationshipProperties` API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/schema/RelationshipProperties.html)
- [Neo4j — Modeling designs: intermediate nodes](https://neo4j.com/docs/getting-started/data-modeling/modeling-designs/)
- [Neo4j — Graph data modeling tutorial: relationship properties](https://neo4j.com/docs/getting-started/data-modeling/tutorial-data-modeling/)
