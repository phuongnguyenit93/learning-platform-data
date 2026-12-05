# Multi-Level Projections to Restrict Loaded Relationships

## Lesson Objectives

After this lesson, you will be able to:

- Explain how multi-level projections describe the portion of the graph that a repository query should return.
- Design nested interface projections for nodes and relationship properties.
- Limit which relationship branches are mapped to match screen or business requirements.
- Understand how SDN handles cyclic projections and projections over `@RelationshipProperties`.
- Distinguish between limiting projection depth and limiting the number of elements in a collection.
- Choose the appropriate interface projection, DTO, or custom Cypher query for the required result shape.

## 1. Why are multi-level projections needed?

A Neo4j entity can connect to many other nodes, and each related node has its own relationships. If a screen only displays a person's name, department, and the names of some subordinate teams, loading the entire object graph may pull back many attributes and links the screen never uses.

A projection is a return type describing the subset of data an application wants to receive. In Spring Data Neo4j (SDN), both interface projections and DTO projections influence which properties and relationships are transferred from Neo4j to the application. SDN uses the repository's domain type to construct the query; for interface projections, accessor names must correspond to entity properties. <https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html>

Multi-level projections extend that idea by nesting projections inside projections. Each level describes which attributes to retrieve from the node or relationship at that corresponding level.

For example, an organizational graph might look like:

```mermaid
graph TD
    P["Person"] -->|"MEMBER_OF {role}"| D["Department"]
    D -->|HAS_TEAM| T["Team"]
    T -->|HAS_MEMBER| P2["Person"]
```

A directory screen might need a person's name, role in the department, department name, and team names. It does not need to load the member list of every team. Multi-level projections allow describing the exact subset of data needed and stopping at the `Team` level.

## 2. How do multi-level projections work?

A simple interface projection has accessors matching the entity's properties:

```java
public interface PersonNameView {
    String getName();
}
```

If data from a relationship is also needed, an accessor can return another projection:

```java
public interface PersonDepartmentView {

    String getName();

    DepartmentView getDepartment();

    interface DepartmentView {
        String getName();
    }
}
```

In this simplified example, assume the `Person` entity has a relationship property named `department` pointing to the `Department` entity.

Here:

- `PersonDepartmentView` describes the data retrieved from the root entity `Person`.
- `getDepartment()` corresponds to the `department` relationship property on `Person`.
- `DepartmentView` exposes only the department name.

SDN creates interface projections as proxies backed by the mapped entity. When invoking a nested accessor, the application receives the projection corresponding to the property at the next level. Therefore, nested projections must use the exact Java property name of the entity, even if the relationship type name in Neo4j differs from the Java field name.

A projection only describes the subset of data needed for the query. It does not alter the Neo4j schema and does not create new nodes or relationships.

## 3. Entity model used in the examples

Suppose an application manages users, departments, and teams. A person can belong to multiple departments; each membership has its own role. A department has many teams, and a team has many members.

`Person` entity:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "MEMBER_OF",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Membership> memberships = new ArrayList<>();

    protected Person() {
    }
}
```

A relationship with its own properties is mapped using `@RelationshipProperties`:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long relationshipId;

    private String role;

    @TargetNode
    private Department department;

    protected Membership() {
    }
}
```

`Department` entity:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Department")
public class Department {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "HAS_TEAM",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Team> teams = new ArrayList<>();

    protected Department() {
    }
}
```

`Team` entity:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Team")
public class Team {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "HAS_MEMBER",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Person> members = new ArrayList<>();

    protected Team() {
    }
}
```

In this model, `Membership` is part of the path between `Person` and `Department`, while also holding the `role` property. Projections can select both properties of the relationship and properties of the target node.

## 4. Building projections level by level

We start from the data that needs to be displayed: person name, role, department name, and the names of the department's teams.

```java
import java.util.List;

public interface PersonOrganizationView {

    String getName();

    List<MembershipView> getMemberships();

    interface MembershipView {

        String getRole();

        DepartmentView getDepartment();

        interface DepartmentView {

            String getName();

            List<TeamView> getTeams();

            interface TeamView {
                String getName();
            }
        }
    }
}
```

Reading the projection level by level:

| Level | Properties retrieved | Child projection |
| --- | --- | --- |
| Person | `name`, `memberships` | `MembershipView` |
| Membership | `role`, `department` | `DepartmentView` |
| Department | `name`, `teams` | `TeamView` |
| Team | `name` | No further level declared |

The projection stops at `TeamView`. Even though the `Team` entity has a `members` property, the projection does not declare an accessor for it, so the members branch is not part of the data shape requested by the projection.

This makes the query intent easy to read: the application only needs the team names, without expanding further into each team's members.

## 5. Wiring the projection into the repository

Declare a query method whose return type is the projection:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    List<PersonOrganizationView> findByName(String name);
}
```

When calling it:

```java
List<PersonOrganizationView> people =
    personRepository.findByName("An");

for (PersonOrganizationView person : people) {
    System.out.println(person.getName());

    for (PersonOrganizationView.MembershipView membership
            : person.getMemberships()) {

        System.out.println(membership.getRole());

        var department = membership.getDepartment();
        System.out.println(department.getName());

        department.getTeams().forEach(
            team -> System.out.println(team.getName())
        );
    }
}
```

SDN uses the `Person` entity as the domain type to determine mapping and generate the query for the repository method. The projection returns a nested view of that entity. The application works through the declared interfaces without needing to receive all fields of `Person`, `Membership`, `Department`, and `Team`.

If a repository method returns a projection, use a dedicated finder name like `findByName`. Do not change the return type of an inherited CRUD method like `findById` or `findAll` expecting it to automatically become a projection; base methods execute according to the underlying repository contract.

## 6. Projections restrict paths, not element counts

An important point is that multi-level projections determine **which properties and relationships are included in the result**. They do not automatically place a limit on the number of nodes in a collection.

In `DepartmentView`, the following accessor asks the projection to retrieve the `teams` relationship property and apply `TeamView` to each target node:

```java
List<TeamView> getTeams();
```

meaning the projection requests the `teams` relationship property and exposes only the properties declared in `TeamView`. If a department has thousands of teams, the collection can still contain a very large number of elements.

Distinguish between the two needs:

- **Limiting depth and shape:** use nested projections and omit accessors for unneeded relationships.
- **Limiting element counts:** use Cypher queries with `ORDER BY`, `LIMIT`, pagination, or an appropriate dedicated query method.

For example, if the UI only needs the first five teams, you must design a query that limits the number of teams in Neo4j. Merely declaring `List<TeamView>` does not mean SDN will automatically fetch at most five teams.

For large collections, also consider pagination or splitting into a separate query to avoid a projection that is small in field count yet still returns too many nodes.

## 7. Projections on relationship properties

In SDN, a class annotated with `@RelationshipProperties` is also treated as an entity when applying multi-level projections. Therefore, a projection can traverse through relationship properties before reaching the target node.

In the example, `MembershipView` has two accessors:

- `getRole()` reads the `role` property stored on the relationship.
- `getDepartment()` continues to the `Department` node via the `@TargetNode` field.

This structure is useful when relationships carry business meaning of their own, for example:

- A member belongs to a group with a specific role.
- A person participates in a project with a start date and status.
- An account is linked to an organization via a permission type.
- A product is supplied by a vendor at a price or contract term.

Do not skip the relationship properties level if the UI needs to display attributes located on the relationship. If the projection goes straight to the target node, the application will have no accessor for values such as `role`.

## 8. Avoiding cyclic expansion in projections

Real-world graphs often have back-references or bidirectionally navigable relationships in the business domain. For example, `Team` has a list of `members`, while `Person` may have a list of joined teams. If a projection keeps nesting these types endlessly, the data shape becomes cyclic.

SDN does not continue expanding projections in such a cycle; the projection logic generates non-cyclic queries. However, a clear projection design is still important so readers know exactly what data is expected.

For example, a directory projection only needs:

```text
Person
  -> Membership
      -> Department
          -> Team
```

It does not need to loop back:

```text
Team
  -> Person
      -> Membership
          -> Department
              -> ...
```

Declare separate child projections for each level and stop where the business logic needs no deeper data. This clarifies the return contract and prevents clients from depending on graph branches outside the query's purpose.

## 9. When to use interface projections, DTOs, or custom Cypher?

Interface projections are suitable when the result mainly mirrors properties and relationships already present in the domain entity, especially when a multi-level nested structure is needed.

DTOs are suitable when the application wants a specific transfer data type, such as a record containing a name, code, and aggregated metrics. With custom queries, SDN can map additional properties from the record into the DTO if property names match exactly and the data types are supported. Collections of simple types or persistent entities are supported; `Map` is not supported as an additional property under this mechanism.

Custom Cypher is suitable when you need exact control over paths, ordering, node counts, or aggregations. For example, the projection describes what to return, while Cypher `ORDER BY` and `LIMIT` cap the number of teams in a collection. When writing custom queries, ensure the columns and record structure are compatible with the declared result type.

| Need | Suitable approach |
| --- | --- |
| Retrieve a few fields of the root node | Simple interface projection |
| Retrieve a few fields across multiple relationship levels | Multi-level interface projection |
| Return a fixed data structure for an API | DTO or Java record |
| Add aggregated metrics outside the entity | DTO combined with custom Cypher |
| Limit the number of elements in a collection | Cypher with `ORDER BY` and `LIMIT`, or paginated queries |
| Control exact graph paths and conditions | `@Query`, `Neo4jClient`, or `Neo4jTemplate` |

Besides projections, SDN also provides an `aggregateBoundary` mechanism on `@Node` to define loading boundaries at the entity level. For a node type declared as an aggregate boundary, SDN only reports its ID and does not traverse further relationships or load other properties of that node during aggregate mapping. This is an entity-model-level option, whereas multi-level projections define the data shape for a specific return type.

## 10. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Projection getter does not match Java property | SDN cannot find the property to map | Name accessors after the entity's properties |
| Projection only has root fields while expecting deep data | No accessors for relationships at deeper levels | Declare child projections for each level to read |
| Using the full entity for a screen needing only a few fields | Transfers excessive unnecessary data | Use an interface projection or DTO |
| Assuming nested projections limit collection size | Large collections can still return many elements | Use Cypher `LIMIT` or pagination |
| Skipping the `@RelationshipProperties` class | Cannot access properties stored on the relationship | Create a projection for relationship properties |
| Creating nested projections looping back to an earlier entity | Confusing return model and unintended dependencies | Stop at the needed business level; SDN generates non-cyclic queries |
| Using a DTO as a multi-level interface projection | Expecting nested proxies from a DTO | Use an interface projection or a custom query with a clear DTO structure |
| Changing the return type of an inherited CRUD method | Base method still follows the repository contract | Declare a dedicated finder to return the projection |

## 11. Workflow for designing multi-level projections

When designing a projection for a screen or API, you can follow this order:

1. Identify the root node managed by the repository.
2. List the properties of the root node that actually need to be displayed.
3. Trace the relationship paths from the root node to the needed related nodes.
4. For relationship properties, identify which properties reside on the link and which node is the `@TargetNode`.
5. Create interface projections for each level, declaring only the required accessors.
6. Stop at the final level required by the business logic.
7. If collections can grow large, additionally design a query limiting count or using pagination.
8. Verify the actual query and result size with representative data.

Treat projections as a data contract between the repository layer and the application layer. When screen requirements change, you can adjust the corresponding projection without exposing the entire entity.

## 12. Self-check questions

1. What problem do multi-level projections solve when an entity has many relationships?
2. Why must accessor names in an interface projection match the properties of the domain entity?
3. In the example, which property stored on the relationship can `MembershipView` access?
4. Why does `DepartmentView` need to declare `List<TeamView>` if the screen needs the team names?
5. Do multi-level projections automatically limit a collection to five elements?
6. How does SDN handle projections that could form a cycle?
7. When should you choose an interface projection over a DTO?
8. When do you need custom Cypher with `ORDER BY` and `LIMIT`?
9. How does `aggregateBoundary` differ from multi-level projections in scope of application?

## References

- [Spring Data Neo4j 8.2 – Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j 8.2 – Node annotation and aggregateBoundary](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/schema/Node.html)
- [Spring Data Commons – Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html)

## Conclusion

Multi-level projections let you describe the portion of a graph to read using nested interfaces. Each level exposes specific properties and relationships; undeclared levels are excluded from the projection shape requested by the application. This approach is especially useful when a root node has many relationship branches but each screen only needs a limited path.

When designing them, start from the repository's domain type, match accessors to properties, create separate projections for the nodes and relationship properties to read, and stop at the appropriate business level. Projections restrict data shape and depth; if you need to limit element counts or control ordering within a collection, combine them with Cypher queries or pagination.
