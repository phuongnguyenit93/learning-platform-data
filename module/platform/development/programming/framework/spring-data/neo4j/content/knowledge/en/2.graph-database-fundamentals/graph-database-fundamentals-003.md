# Directed, Typed, and Property-Bearing Relationships

## Lesson objectives

In Neo4j, data is represented using nodes and relationships. Nodes store entities such as users or groups; relationships connect nodes and express how they relate to one another. A relationship always has a **direction**, exactly one **type**, and can carry its own **properties**.

After this lesson, you will be able to read and design a simple relationship model, map it with Spring Data Neo4j (SDN), write Cypher patterns to traverse and update relationships, and recognize key considerations when saving aggregates and optimizing queries.

## 1. Three characteristics of a relationship

Consider a social network where users follow each other and join groups:

```mermaid
graph LR
    A[Person: An] -->|FOLLOWS| B[Person: Bình]
    A -->|MEMBER_OF role=admin| G[Group: Java]
    B -->|MEMBER_OF role=member| G
```

### Relationships are directed

A relationship is stored in a direction from a start node to an end node. In the example `An -[:FOLLOWS]-> Bình`, An follows Bình. That does not automatically mean Bình follows An; if Bình also follows An, a separate relationship in the opposite direction is required.

Direction is part of the business meaning. With `SENT_TO`, `REPORTS_TO`, `MEMBER_OF`, or `FOLLOWS`, reversing the direction can completely change the meaning. When designing your model, clearly determine which node is the source and which is the target.

Cypher expresses direction directly in the graph pattern:

```cypher
// Relationship going from p to target.
MATCH (p:Person)-[:FOLLOWS]->(target:Person)
RETURN p, target

// Relationship going from source to p.
MATCH (source:Person)-[:FOLLOWS]->(p:Person)
RETURN source, p
```

A pattern without an arrowhead, such as `(a)-[:FOLLOWS]-(b)`, can match relationships in either direction. That is merely a flexible query syntax; the relationship in the graph is still stored with a specific direction.

Some business concepts appear symmetric, such as two people being friends. Neo4j still stores each relationship as directed. An application can choose a convention of storing one direction and querying undirectedly, or creating two opposing relationships. Pick one consistent convention to avoid duplicate data and confusing results.

### Relationships are typed

The relationship type describes the exact kind of link, such as `FOLLOWS`, `MEMBER_OF`, `PURCHASED`, or `WORKS_FOR`. In Cypher, the type follows a colon:

```cypher
MATCH (p:Person)-[r:MEMBER_OF]->(g:Group)
RETURN p, r, g
```

Distinct types let queries express intent clearly. From the same `Person` node, an application can traverse `FOLLOWS` to find people they follow and traverse `MEMBER_OF` to find groups they belong to.

Name types using the domain vocabulary, typically in uppercase with underscores. Avoid collapsing every link into a generic type like `RELATED_TO` and storing the kind of relation in a `type` property; doing so makes Cypher patterns less readable and forces queries to filter extra data.

The relationship type is part of the graph structure, not a value meant to change arbitrarily per record. If two links carry different meanings, consider using two separate types.

### Relationships can have properties

A relationship can carry data describing the link itself. For a membership link, `role` and `joinedAt` belong to a person's participation in a group:

```cypher
MATCH (p:Person {id: $personId})-[r:MEMBER_OF]->(g:Group)
RETURN p.name, g.name, r.role, r.joinedAt
```

`role` is not necessarily a property of `Person`, because the same person can be an `admin` in one group and a `member` in another. Similarly, `joinedAt` describes when they joined a specific group, not the creation date of their account.

Place each property where its meaning belongs:

| Data | Appropriate location | Reason |
|---|---|---|
| User name | `Person` node property | Describes the user itself |
| Group name | `Group` node property | Describes the group itself |
| Role in the group | `MEMBER_OF` relationship property | Can differ from group to group |
| Group join date | `MEMBER_OF` relationship property | Tied to a specific membership |
| Follow timestamp | `FOLLOWS` relationship property | Tied to the follow connection |

Neo4j stores relationship properties as key–value pairs. Common value types include strings, numbers, booleans, date/time types, and lists of supported values. Do not treat a relationship as an arbitrary object that can hold nested structures like a JSON document.

## 2. Mapping relationships with Spring Data Neo4j

SDN uses `@Relationship` to declare links between nodes in the Java model. For simple links without their own properties, the relationship field can point directly to the target node. For relationships with properties, SDN provides `@RelationshipProperties` and `@TargetNode`.

### Simple relationships

The example below maps a relationship where one person follows multiple other people:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "FOLLOWS", direction = Direction.OUTGOING)
    private Set<Person> following = new LinkedHashSet<>();

    // Constructors, getters, and setters omitted.
}
```

`@Relationship` declares the `FOLLOWS` type; `Direction.OUTGOING` indicates that the relationship runs from the current `Person` to the elements in `following`. `OUTGOING` is also the default direction, but stating it explicitly helps readers understand the model faster. You can use `Direction.INCOMING` when the field represents nodes whose relationships point into the current node.

The Java field name can differ from the Neo4j relationship type. What matters is that the annotation accurately describes the type and direction of the data in the graph. Use a collection when a node can link to multiple target nodes.

### Relationships with properties

When a link needs to store additional data such as role and join date, model it with a relationship-properties class:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "MEMBER_OF", direction = Direction.OUTGOING)
    private List<Membership> memberships = new ArrayList<>();

    // Constructors, getters, and setters omitted.
}

@Node("Group")
public class Group {

    @Id
    private String id;

    private String name;

    // Constructors, getters, and setters omitted.
}

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    private String role;

    private LocalDate joinedAt;

    @TargetNode
    private Group group;

    // Constructors, getters, and setters omitted.
}
```

In this model:

- `Person` and `Group` are node entities, annotated with `@Node`.
- `@Relationship(type = "MEMBER_OF")` declares the link from `Person` to `Group`.
- `Membership` is the class describing the relationship, annotated with `@RelationshipProperties`.
- The fields `role` and `joinedAt` become properties on the relationship.
- `@TargetNode` marks the node at the target end of the relationship—here, `Group`.
- `@RelationshipId` is an internal identifier managed by SDN for the relationship. Do not use it as a business key or assign values to it manually.

The example omits constructors, getters, and setters to focus on mapping structure. In a real application, add them or use your project's code-generation convention. The node `id` in this example is an application-managed business key; make sure it is generated and kept unique according to your application's data rules.

Not every connection needs its own class. Use `Set<Person>` or `List<Person>` for simple relationships; use a `@RelationshipProperties` class when the link itself has data to read or update. If a connection has an independent lifecycle, has multiple links of its own to other entities, or needs to be managed as a business entity, consider modeling it as a node instead of stuffing everything onto a relationship.

## 3. Reading and updating relationships with Cypher

### Reading by direction and type

To find the groups a person belongs to, the query must specify the `MEMBER_OF` type and the direction from person to group:

```cypher
MATCH (p:Person {id: $personId})-[r:MEMBER_OF]->(g:Group)
RETURN g.name AS groupName, r.role AS role, r.joinedAt AS joinedAt
ORDER BY r.joinedAt DESC
```

The variables `p`, `r`, and `g` represent the source node, relationship, and target node, respectively. The parameter `$personId` is passed from the application; using parameters makes queries reusable and avoids concatenating input values directly into Cypher strings.

If you want to find people with a specific role in a group, traverse the relationship in the same direction and filter on the relationship property:

```cypher
MATCH (p:Person)-[r:MEMBER_OF]->(g:Group {id: $groupId})
WHERE r.role = $role
RETURN p.name AS personName
ORDER BY personName
```

`MATCH` requires a matching path to exist. If you also need to return groups with no members yet, use `OPTIONAL MATCH` to keep the group node when no relationship is found; values from the unmatched part will be `null`.

### Creating or updating relationships

`CREATE` always creates a new relationship. `MERGE` looks for an existing relationship pattern and creates one only if no match exists. When an operation should be safe to run repeatedly without unintentionally creating duplicate links, `MERGE` is generally more appropriate:

```cypher
MATCH (p:Person {id: $personId})
MATCH (g:Group {id: $groupId})
MERGE (p)-[r:MEMBER_OF]->(g)
ON CREATE SET r.joinedAt = date($joinedAt)
SET r.role = $role
RETURN p, r, g
```

Here, `joinedAt` is set only when the relationship is newly created; `role` is updated even when the relationship already exists. The `date()` function converts an ISO-formatted date string into a Neo4j date value. Pass parameters from a repository or Neo4j client instead of concatenating input strings into the statement.

`MERGE` applies to the entire specified pattern. Therefore, ensure the source and target nodes are identified by appropriate unique keys. For concurrent write flows or complex business rules, consider adding data constraints and an update strategy to prevent unintended duplicates.

## 4. Placing queries in repositories and managing transactions

A repository can extend `Neo4jRepository` for standard CRUD operations and declare custom Cypher with `@Query`:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("MATCH (p:Person)-[r:MEMBER_OF]->(:Group {id: $groupId}) " +
           "WHERE r.role = $role RETURN p")
    List<Person> findMembersByRole(
            @Param("groupId") String groupId,
            @Param("role") String role);
}
```

The query above returns node `p`, so the result is a list of `Person`. If a screen or business operation also needs data from the relationship, return the required fields with clear aliases and map them to a projection:

```java
public interface MembershipSummary {
    String getPersonName();
    String getGroupName();
    String getRole();
    LocalDate getJoinedAt();
}
```

```java
@Query("MATCH (p:Person)-[r:MEMBER_OF]->(g:Group) " +
       "WHERE g.id = $groupId " +
       "RETURN p.name AS personName, g.name AS groupName, " +
       "r.role AS role, r.joinedAt AS joinedAt")
List<MembershipSummary> findMembershipSummaries(
        @Param("groupId") String groupId);
```

Projections fetch only the data you need and avoid forcing a reporting query to load the entire object graph. Alias names in `RETURN` should match the property names exposed by the projection.

Repository operations usually have transaction boundaries configured by Spring Data. When a business operation consists of multiple reads, checks, and writes that must succeed or fail together, place `@Transactional` on the service method wrapping the entire workflow:

```java
@Service
public class MembershipService {

    private final PersonRepository personRepository;

    public MembershipService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public void updateMembershipRole(String personId,
                                     String groupId,
                                     String newRole) {
        // Read and validate the required data.
        // Update the aggregate or run a parameterized Cypher update.
        // If an unhandled error occurs, the transaction will roll back.
    }
}
```

In SDN, relationships are mapped from the node entity holding the `@Relationship` field. When saving an aggregate root, the object graph is used to synchronize the relationships within that aggregate's scope. Consequently, avoid constructing an object with only partial relationship data and calling `save` unless you intentionally want to update relationship state to match that partial data. For small, targeted updates, a dedicated Cypher statement is often easier to control than rewriting an incompletely loaded aggregate.

## 5. Design and optimization guidelines

**Place data in the right spot.** Properties describing a node belong on the node; properties describing a link belong on the relationship. For example, a person's `role` in each group belongs on `MEMBER_OF`, while that person's `email` belongs on `Person`.

**Keep direction and types consistent.** Standardize how source, target, and type names are interpreted across the domain model, SDN annotations, and Cypher. Do not assume a relationship is symmetric merely because a natural-language sentence describing both sides sounds mutual.

**Add keys and constraints for frequently looked-up nodes.** Properties such as `Person.id` and `Group.id` are commonly used to locate query starting points. Creating appropriate indexes or uniqueness constraints helps Neo4j locate nodes efficiently and protects business key uniqueness. Constraint syntax depends on the Neo4j version; for Neo4j 5, for example:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.id IS UNIQUE;

CREATE CONSTRAINT group_id_unique IF NOT EXISTS
FOR (g:Group) REQUIRE g.id IS UNIQUE;
```

**Start from a highly selective point.** When a query needs to find members by group, locate the group by label and key first before traversing `MEMBER_OF`. Avoid scanning the entire graph or using unbounded path-length patterns unless the business requirement calls for it.

**Return only the data you need.** Reporting queries should return projections or the specific properties to display rather than entire nodes, relationships, and related branches. For collections that can grow very large, consider pagination or separate filtered queries.

**Measure queries using execution plans.** Use `EXPLAIN` to view the plan Neo4j intends to use; use `PROFILE` when you need to measure operators and the actual volume of data processed. Check whether the query uses an index, expands too many relationships, or produces a large number of intermediate rows.

**Do not confuse querying with storage.** An undirected Cypher pattern `()-[]-()` can traverse a relationship in either direction, but it does not turn the stored data into an undirected link. Likewise, `RETURN p` only returns node `p`; if you need relationship properties in a custom result, return and map them explicitly.

## 6. Common mistakes

| Mistake | Consequence | How to handle it |
|---|---|---|
| Thinking `A -[:FOLLOWS]-> B` implies `B -[:FOLLOWS]-> A` | Incorrect query results for the domain | Define direction explicitly; create the reverse edge if the model requires it |
| Storing `role` on `Person` even though roles vary by group | One person cannot hold different roles across groups | Place `role` on `MEMBER_OF` |
| Using one generic type for multiple meanings | Harder-to-read Cypher and extra filtering needed | Name relationship types after the business action or relation |
| Returning only a node while expecting edge properties too | Projections or entities miss relationship data | Return the relationship or the required properties explicitly |
| Saving an aggregate built from incomplete relationship data | May synchronize relationship state unintendedly | Load the appropriate aggregate or use a tightly scoped update statement |
| Using unbounded paths on a large graph | Query expands too many nodes and relationships | Bound traversal depth, filter early, and inspect with `PROFILE` |

## 7. Self-check

1. If An follows Bình, how must it be represented to assert that Bình also follows An?
2. A person has the role `admin` in group A and `member` in group B. Should `role` live on the node or the relationship? Why?
3. In SDN, which annotation marks the class containing relationship properties, and which annotation marks the target node?
4. When a repository query returns `p`, will the application receive all properties of relationships connected to `p` by default?
5. When a service needs to update both nodes and relationships within one business operation, where should the transaction boundary be placed?

Try writing a query that finds the groups a person belongs to, filtering only for groups where `role` is `admin`, and sorting by `joinedAt`. Then replace `MATCH` with `OPTIONAL MATCH` and observe the difference when the person has not joined any groups yet.
