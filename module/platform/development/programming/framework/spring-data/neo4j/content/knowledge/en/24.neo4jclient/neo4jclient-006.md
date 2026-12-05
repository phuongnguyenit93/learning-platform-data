# Reading Driver Record, Value, Node, Relationship, and Path

## Lesson Objectives

`Neo4jClient` lets you execute Cypher and read results at the Neo4j Java Driver record level. This is a fitting option when a query needs to return flexible structures, multiple columns, or graph data that does not map directly to a Spring Data Neo4j (SDN) entity.

To read results accurately, you need to understand the main driver data types:

- `Record` represents one result row from a query.
- `Value` represents one value in a column of a record.
- `Node` represents a node in the graph.
- `Relationship` represents a relationship connecting two nodes.
- `Path` represents a path consisting of nodes and relationships in sequence.

This lesson shows how to fetch data with `fetch()`, map manually with `fetchAs(...).mappedBy(...)`, read scalars and properties, traverse nodes/relationships/paths, handle nulls, and choose appropriate result types for the application layer.

## 1. Neo4jClient and Driver Result Structure

A Cypher query can return multiple rows. Each row is a `Record`; within each record, columns are identified by the alias names in the `RETURN` clause.

Example:

```cypher
MATCH (p:Person)-[r:MEMBER_OF]->(g:Group)
RETURN p AS person, r AS membership, g AS group
```

Each record contains three values:

| Alias | Graph data type | Driver value |
|---|---|---|
| `person` | `Person` node | `Value` wrapping a `Node` |
| `membership` | `MEMBER_OF` relationship | `Value` wrapping a `Relationship` |
| `group` | `Group` node | `Value` wrapping a `Node` |

The data flow can be visualized as follows:

```mermaid
flowchart TD
    Q[Cypher query] --> R[Result]
    R --> REC[Record: one row]
    REC --> V1[Value: person]
    REC --> V2[Value: membership]
    REC --> V3[Value: group]
    V1 --> N[Node]
    V2 --> REL[Relationship]
    V3 --> N2[Node]
    V1 --> MAP[Scalar / Map / List]
```

`Record` is not a Java entity and `Value` is not a Java property. They are Neo4j Java Driver data types. With `Neo4jClient`, the application can read these types directly and convert them into DTOs, projections, or custom data models.

## 2. Fetching Results as Maps with fetch()

For queries returning simple scalars, you can use `fetch()` to retrieve results as a collection of maps:

```java
Collection<Map<String, Object>> rows = neo4jClient
        .query("MATCH (p:Person) " +
               "RETURN p.name AS name, p.age AS age")
        .fetch()
        .all();
```

Each map corresponds to one record. Map keys are the aliases in `RETURN`; values are Java data converted from driver values.

Example reading columns:

```java
for (Map<String, Object> row : rows) {
    String name = (String) row.get("name");
    Number ageValue = (Number) row.get("age");
    Integer age = ageValue == null ? null : ageValue.intValue();

    // Map data to a DTO or run business logic.
}
```

The concrete Java type depends on the Neo4j property type and conversion rules. For instance, driver integers are typically represented by the corresponding Java integer type; if you want to handle multiple numeric types safely, read as `Number` and convert intentionally.

`fetch().all()` works well when you need records already converted into maps. When you need direct access to driver APIs, such as `Value.asNode()` or `Value.asPath()`, use `fetchAs(...).mappedBy(...)` to receive the raw `Record` in your mapper.

Define clear aliases for every expression in `RETURN`. Aliases keep result-reading code stable and avoid depending on auto-generated Neo4j expression names.

## 3. Reading Record and Value with fetchAs(...).mappedBy(...)

`fetchAs(ResultType.class)` declares the result type the application expects to receive. `mappedBy(...)` provides a mapping function that receives the driver's `TypeSystem` and `Record`, then returns an object of the chosen type. The driver types used in the examples below belong to the `org.neo4j.driver`, `org.neo4j.driver.types`, and `org.springframework.data.neo4j.core` packages.

Common imports when manually mapping graph types:

```java
import org.neo4j.driver.Value;
import org.neo4j.driver.types.Node;
import org.neo4j.driver.types.Path;
import org.neo4j.driver.types.Relationship;
import org.springframework.data.neo4j.core.Neo4jClient;
```

`Record` has type `org.neo4j.driver.Record`; if you need to declare a variable of this type, import it explicitly. In the examples, the `record` parameter type is inferred from the `mappedBy` function.

Example DTO:

```java
public record PersonSummary(
        String name,
        long age
) {
}
```

Mapping from a record:

```java
Collection<PersonSummary> people = neo4jClient
        .query("MATCH (p:Person) RETURN p.name AS name, p.age AS age")
        .fetchAs(PersonSummary.class)
        .mappedBy((typeSystem, record) -> new PersonSummary(
                record.get("name").asString(),
                record.get("age").asLong()
        ))
        .all();
```

In the mapper:

- `record.get("name")` retrieves the `Value` for the `name` column.
- `asString()` converts the value to a string.
- `record.get("age")` retrieves the `Value` for the `age` column.
- `asLong()` reads a 64-bit integer value.
- The mapper returns a `PersonSummary`.

The `typeSystem` parameter provides driver type information and is useful when you need to inspect or convert based on Neo4j types. If the mapper does not need it, name the parameter according to project conventions and leave it unreferenced.

Typed conversion methods like `asString()`, `asLong()`, and `asBoolean()` make the expected type explicit in code. If the actual value cannot be converted to the requested type, the driver may throw a conversion error. Therefore, confirm that the data types in Cypher match the mapper.

### Record Is a Row, Value Is a Cell

Example query:

```cypher
MATCH (p:Person)
RETURN p.name AS name, p.age AS age
```

The result can contain multiple records:

| Record | `name` | `age` |
|---:|---|---:|
| 1 | An | 25 |
| 2 | Binh | 31 |
| 3 | Chi | 28 |

`record.get("name")` returns a `Value` for the `name` column of the current row. To iterate across records, use a terminal operation like `all()`; to read multiple columns from the same row, read multiple `Value` instances from the same record.

## 4. Reading Value Safely: Data Types, Nulls, and Collections

`Value` is the unified accessor for Cypher values. Some commonly used operations:

| Value API | Purpose |
|---|---|
| `asString()` | Read a string |
| `asInt()`, `asLong()` | Read an integer |
| `asDouble()` | Read a floating-point number |
| `asBoolean()` | Read a boolean |
| `asNode()` | Read a node |
| `asRelationship()` | Read a relationship |
| `asPath()` | Read a path |
| `asMap()` | Read a map |
| `asList()` | Read a list |
| `asObject()` | Convert to the corresponding Java object |
| `isNull()` | Check for null |

If a property can be absent, do not call `asString()` directly without checking for null first:

```java
Value nicknameValue = record.get("nickname");

String nickname = nicknameValue.isNull()
        ? null
        : nicknameValue.asString();
```

In Cypher, accessing a missing property typically returns `null`. Thus, a projection such as `RETURN p.nickname AS nickname` can place a null `Value` into the record.

For lists or maps:

```java
List<Object> tags = record.get("tags").asList();
Map<String, Object> metadata = record.get("metadata").asMap();
```

The element types depend on the returned data. If a list holds homogeneous values, you can use the overload accepting a converter function to map each element to the desired type. Before converting, check whether the query can return null and handle it according to your DTO's contract.

`asObject()` is helpful when you need a generic representation, while typed `asXxx()` methods are usually easier to read and validate. Avoid blind casting when a query can return mixed types or nulls.

## 5. Reading a Node from Value

When Cypher returns a node variable, `record.get(alias).asNode()` converts the `Value` into `org.neo4j.driver.types.Node`.

Example:

```java
Collection<PersonSnapshot> people = neo4jClient
        .query("MATCH (p:Person) RETURN p AS person")
        .fetchAs(PersonSnapshot.class)
        .mappedBy((typeSystem, record) -> {
            Node person = record.get("person").asNode();

            return new PersonSnapshot(
                    person.elementId(),
                    person.get("name").asString(),
                    person.get("age").asLong(),
                    person.labels()
            );
        })
        .all();
```

Sample DTO:

```java
public record PersonSnapshot(
        String elementId,
        String name,
        long age,
        Iterable<String> labels
) {
}
```

Common operations on `Node`:

- `elementId()`: retrieves the element ID assigned by Neo4j.
- `labels()`: reads the labels attached to the node.
- `get("propertyName")`: retrieves the `Value` of a property.
- `asMap()`: retrieves the node's properties as a map.

A driver `Node` is not an SDN-hydrated entity. It is a Neo4j Java Driver data structure. If your application needs a domain entity with constructors, relationship mapping, and a managed lifecycle, use repositories or SDN mapping; if you need a custom snapshot for a specific query, convert the `Node` into a DTO inside the mapper.

Do not use `elementId()` as a long-term business key. It is an internal database-assigned identifier; the application should maintain a stable business ID property when referencing nodes from APIs or external systems. Likewise, do not rely on legacy internal numeric IDs for business logic.

## 6. Reading a Relationship and Edge Properties

When a query returns a relationship, read it with `Value.asRelationship()`. A relationship has a type, two endpoint nodes, and optionally its own properties.

Example:

```cypher
MATCH (p:Person)-[r:MEMBER_OF]->(g:Group)
RETURN p AS person, r AS membership, g AS group
```

Mapping:

This example assumes the `joinedAt` property is stored as a Neo4j `DATE`, so the mapper uses `asLocalDate()`. If the property is `LOCAL DATETIME`, use the corresponding accessor such as `asLocalDateTime()` and adjust the DTO type accordingly.

```java
public record MembershipSnapshot(
        String personElementId,
        String groupElementId,
        String relationshipType,
        String role,
        String joinedAt
) {
}
```

```java
Collection<MembershipSnapshot> memberships = neo4jClient
        .query("MATCH (p:Person)-[r:MEMBER_OF]->(g:Group) " +
               "RETURN p AS person, r AS membership, g AS group")
        .fetchAs(MembershipSnapshot.class)
        .mappedBy((typeSystem, record) -> {
            Node person = record.get("person").asNode();
            Relationship membership =
                    record.get("membership").asRelationship();
            Node group = record.get("group").asNode();

            Value roleValue = membership.get("role");
            Value joinedAtValue = membership.get("joinedAt");

            return new MembershipSnapshot(
                    person.elementId(),
                    group.elementId(),
                    membership.type(),
                    roleValue.isNull() ? null : roleValue.asString(),
                    joinedAtValue.isNull()
                            ? null
                            : joinedAtValue.asLocalDate().toString()
            );
        })
        .all();
```

Information commonly read from `Relationship`:

| API | Meaning |
|---|---|
| `elementId()` | Element ID of the relationship |
| `type()` | Relationship type name, e.g., `MEMBER_OF` |
| `startNodeElementId()` | Element ID of the start node |
| `endNodeElementId()` | Element ID of the end node |
| `get("role")` | Read a relationship property |
| `asMap()` | Read all relationship properties |

A relationship's direction is determined by its start node and end node. Using an undirected pattern in a query does not alter the stored direction of the edge. Inspect `startNodeElementId()` and `endNodeElementId()` if your logic needs to know the actual direction of the relationship.

A pair of nodes can be connected by multiple relationships. Therefore, do not deduplicate relationships solely by source and target node when each edge carries distinct meaning or properties. If edge identity is needed within the application, you can include the element ID in a DTO for short-lived correlation; do not use it as a long-term business key.

## 7. Reading a Path and Path Components

Cypher can return an entire path instead of individual nodes or relationships:

```cypher
MATCH path = (p:Person {id: $personId})-[:KNOWS*1..3]->(other:Person)
RETURN path
```

In the mapper, use `Value.asPath()`:

```java
Collection<PathSnapshot> paths = neo4jClient
        .query("MATCH path = (p:Person {id: $personId})" +
               "-[:KNOWS*1..3]->(other:Person) " +
               "RETURN path")
        .bind(personId).to("personId")
        .fetchAs(PathSnapshot.class)
        .mappedBy((typeSystem, record) -> {
            Path path = record.get("path").asPath();

            List<String> nodeNames = new ArrayList<>();
            for (Node node : path.nodes()) {
                Value name = node.get("name");
                nodeNames.add(name.isNull() ? null : name.asString());
            }

            List<String> relationshipTypes = new ArrayList<>();
            for (Relationship relationship : path.relationships()) {
                relationshipTypes.add(relationship.type());
            }

            return new PathSnapshot(
                    path.length(),
                    nodeNames,
                    relationshipTypes
            );
        })
        .all();
```

DTO for the result:

```java
public record PathSnapshot(
        int length,
        List<String> nodeNames,
        List<String> relationshipTypes
) {
}
```

Key components of `Path`:

- `start()`: start node of the path.
- `end()`: end node of the path.
- `length()`: number of relationships in the path.
- `nodes()`: nodes in traversal order along the path.
- `relationships()`: relationships in order of appearance along the path.
- `segments()`: segments connecting consecutive nodes and relationships.

A path can contain the same node more than once if the traversal revisits that node. Do not assume `path.nodes()` is a set of unique nodes. If unique nodes are needed, deduplicate by an appropriate identifier after reading or directly in Cypher depending on requirements.

Path traversal order and stored relationship direction are related but not identical. When traversing a path in the opposite direction of a stored relationship, the order of nodes on the path still follows traversal order; edge direction can still be determined via the relationship's start/end nodes.

## 8. Combining Record, Node, Relationship, and Path in One Query

A single record can contain multiple value types. For example, a query returning source nodes, a relationship, and a path:

```cypher
MATCH path = (p:Person {id: $personId})-[:KNOWS]->(friend:Person)
MATCH (friend)-[r:MEMBER_OF]->(g:Group)
RETURN p AS person,
       friend AS friend,
       r AS membership,
       g AS group,
       path AS connection
```

The mapper can read each column according to its type:

```java
public record ConnectionView(
        String personName,
        String friendName,
        String groupName,
        String membershipRole,
        int pathLength
) {
}
```

```java
Collection<ConnectionView> connections = neo4jClient
        .query("MATCH path = (p:Person {id: $personId})-[:KNOWS]->(friend:Person) " +
               "MATCH (friend)-[r:MEMBER_OF]->(g:Group) " +
               "RETURN p AS person, friend AS friend, r AS membership, " +
               "g AS group, path AS connection")
        .bind(personId).to("personId")
        .fetchAs(ConnectionView.class)
        .mappedBy((typeSystem, record) -> {
            Node person = record.get("person").asNode();
            Node friend = record.get("friend").asNode();
            Relationship membership =
                    record.get("membership").asRelationship();
            Node group = record.get("group").asNode();
            Path connection = record.get("connection").asPath();

            Value role = membership.get("role");

            return new ConnectionView(
                    person.get("name").asString(),
                    friend.get("name").asString(),
                    group.get("name").asString(),
                    role.isNull() ? null : role.asString(),
                    connection.length()
            );
        })
        .all();
```

A multi-branch query can produce multiple records for the same root node when multiple paths match. If the goal is one DTO per root node, control cardinality in Cypher using `DISTINCT`, `collect()`, or an appropriate subquery before mapping. Reading driver records does not automatically eliminate duplicate rows.

## 9. Choosing fetch() vs. fetchAs(...).mappedBy(...)

| Need | Appropriate read mode | Reason |
|---|---|---|
| Query returning simple scalars and maps | `fetch().all()` | Conveniently receives a list of `Map<String, Object>` |
| Need to read a driver `Node` | `fetchAs(Dto.class).mappedBy(...)` | Use `Value.asNode()` and read properties |
| Need to read a `Relationship` and edge metadata | `fetchAs(Dto.class).mappedBy(...)` | Use `Value.asRelationship()` |
| Need to traverse an entire path | `fetchAs(Dto.class).mappedBy(...)` | Use `Value.asPath()` |
| Need custom rules to convert a record to a DTO | `fetchAs(Dto.class).mappedBy(...)` | Mapper controls conversion logic |
| Need SDN domain entities and relationship mapping | Repository or `Neo4jTemplate` | Leverages SDN mapping metadata |

`fetch()` is concise when data is already scalars or maps and driver APIs are unnecessary. `mappedBy` fits when you need fine-grained control over how each record is converted, especially when records contain nodes, relationships, or paths.

Do not return driver types such as `Record`, `Value`, `Node`, `Relationship`, or `Path` directly from an HTTP API. Convert them into DTOs or appropriate domain types before leaving the data access layer. This keeps controllers and clients decoupled from the Neo4j Java Driver API.

## 10. Data Types and Common Conversion Errors

When reading values, align the Cypher return type with the driver accessor:

| Cypher value | Common accessor | Note |
|---|---|---|
| String | `asString()` | Check for null if the property may be absent |
| Integer | `asLong()` or `asInt()` | Choose bit width suited to the value domain |
| Float | `asDouble()` | Do not read integers as floats unless intentional |
| Boolean | `asBoolean()` | Do not confuse the string `"true"` with a boolean |
| Date | `asLocalDate()` | Fits date-only values without time |
| LocalDateTime | `asLocalDateTime()` | Do not attach a timezone if data has none |
| Node | `asNode()` | Column must return a node |
| Relationship | `asRelationship()` | Column must return a relationship |
| Path | `asPath()` | Column must return a path |
| Map | `asMap()` | Check inner value types |
| List | `asList()` | Check element types |

Common errors:

- Calling `asNode()` on a column returning only `p.name`: the value is a scalar, not a node.
- Calling `asRelationship()` on an alias returning a node: wrong data type.
- Calling `asString()` when a property is null: check `isNull()` first.
- Reading integers with a type that is too narrow: can cause conversion errors or overflow.
- Using a mismatched alias: `record.get("person")` fails if the query returns alias `p`.
- Assuming a path never repeats nodes: a path can visit a node multiple times.
- Assuming a node's element ID is a stable business key: element IDs are managed internally by Neo4j.

When conversion errors occur, inspect the `RETURN` clause first, then check accessor types and null handling. Explicit aliases and DTOs with clear constructors reduce mapping errors.

## 11. Testing Neo4jClient Mappers

Test both the Cypher query and the mapper against a real Neo4j instance or Testcontainers/Test Harness appropriate for the project. Test suites should cover:

1. Records contain the exact aliases expected by the mapper.
2. Nodes have the required labels and properties.
3. Relationships have the expected type, start/end nodes, and properties.
4. Paths have the expected segment count, nodes, and relationships in order.
5. Nullable properties convert to null without throwing exceptions.
6. Queries returning multiple records produce the expected number of DTOs.
7. Queries returning no results produce an empty collection.
8. Type mismatches are caught in tests rather than in production runtime.

Test skeleton:

```java
@DataNeo4jTest
class Neo4jClientMappingTest {

    @Autowired
    private Neo4jClient neo4jClient;

    @Test
    void shouldMapNodeAndRelationshipToDto() {
        // Create Person, Group, and the MEMBER_OF relationship.
        // Query RETURN p AS person, r AS membership, g AS group.
        // Use fetchAs(...).mappedBy(...) to map the result.
        // Verify node names, relationship type, and relationship properties.
    }
}
```

If a mapper has complex conversion logic, extract the conversion into a separate method to unit test nulls, data types, and paths. Integration tests remain necessary to verify that Neo4j returns the exact structure expected by the mapper.

## 12. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Confusing `Record` with an entity | `Record` is a driver result row, not a node entity | Choose entity mapping or manually map `Record` to a DTO |
| Confusing `Value` with a direct Java Object | `Value` is a driver data type wrapper | Use the appropriate `asXxx()` accessor |
| Calling the wrong `asNode()`, `asRelationship()`, or `asPath()` | Cypher column returns a different type | Check the expression and alias in `RETURN` |
| Skipping null checks | Property may not exist | Call `isNull()` before converting |
| Using mismatched alias names | Mapper requests a different key than the query | Align aliases with `record.get(...)` |
| Using element ID as a business identifier | Confusing internal IDs with application IDs | Use a stable application-managed ID property |
| Ignoring relationship direction | Not inspecting start/end nodes | Read `startNodeElementId()` and `endNodeElementId()` when needed |
| Assuming `Path` is a unique set of nodes | A path can visit the same node multiple times | Preserve path order or deduplicate as required |
| Returning driver types outside the data layer | API becomes coupled to the driver | Convert to DTOs or domain models |

## 13. Self-Check

1. What does a `Record` represent in a Cypher result?
2. What data type does `record.get("person")` return?
3. When should you use `fetch().all()` versus `fetchAs(...).mappedBy(...)`?
4. Which accessors are used to read nodes, relationships, and paths?
5. How do you read a nullable property without calling a typed accessor on null?
6. Which APIs can retrieve a node's labels and properties?
7. What information does `Relationship` provide to identify edge type and direction?
8. How do `Path.nodes()` and `Path.relationships()` preserve ordering?
9. Why should driver element IDs not be used as long-term business keys?
10. Why should driver types be converted into DTOs before returning data from an API?

Create a graph containing a `Person`, a `Group`, and a `MEMBER_OF` relationship with a `role` property. Write a query returning the node, the relationship, and a path. Use `fetchAs(...).mappedBy(...)` to read the `Record`, extract the corresponding `Value` instances, and convert them into a DTO. Then test a missing property, verify null handling, and create a multi-segment path to observe node and relationship ordering.

## References

- [Spring Data Neo4j — Neo4jClient API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.html)
- [Neo4j Java Driver — Values and Types](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Value.html)
- [Neo4j Java Driver — Record](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/Record.html)
- [Neo4j Java Driver — Node](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/types/Node.html)
- [Neo4j Java Driver — Relationship](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/types/Relationship.html)
- [Neo4j Java Driver — Path](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/types/Path.html)