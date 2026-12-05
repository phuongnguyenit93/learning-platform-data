# Scope of Properties and Relationships Updated When Saving a Projection

Projections in Spring Data Neo4j (SDN) are not limited to reading a subset of data. They can also act as a blueprint specifying which properties and relationships are allowed to participate in a save operation. This mechanism is useful when a screen edits only a user's contact details, while the node has many other properties and relationships managed by separate business workflows.

If you use a normal entity save operation on a partially loaded object, relationships that were not loaded may be interpreted as removed data. `Neo4jTemplate` provides `saveAs(...)` and a fluent save API to restrict the write scope using a projection. To use this mechanism properly, you need to understand which fields are inside the projection, how far nested relationships are expanded, and why you must load all data for the relationships you intend to preserve.

## 1. Projection as a blueprint for save operations

Suppose an application manages `Person` with the following details:

- Node properties: `code`, `name`, `email`, `phone`, `status`.
- Relationship to `Team`: a person can join multiple teams.
- Properties of the `MEMBER_OF` relationship: `role` and `joinedAt`.

A profile page only allows editing `name` and `email`. Loading the entire graph just to update these two fields forces the application to read and manage more data than needed. Creating a new entity containing only `id`, `name`, and `email` and calling `repository.save(...)` means that entity no longer reflects the full state of existing relationships.

A projection lets you state explicitly: this operation only works with `id`, `name`, and `email`. When saving with that projection, SDN updates only the properties and relationships declared in the projection. Properties and relationships outside the projection lie outside the scope of the save operation.

Distinguish between the two concepts:

- **Projection on read:** restricts the data retrieved from Neo4j and included in the result.
- **Projection on save:** restricts the properties and relationships considered by SDN during a write operation.

The same projection can serve both purposes, but returning a projection from a repository does not automatically restrict every subsequent `save` operation to that projection. To restrict a save operation, use the projection-saving APIs of `Neo4jTemplate`.

## 2. Illustrative entity model

The `Person` entity has both simple properties and a relationship collection:

```java
import java.time.LocalDate;
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private String name;
    private String email;
    private String phone;
    private String status;

    @Relationship(
        type = "MEMBER_OF",
        direction = Relationship.Direction.OUTGOING
    )
    private Set<Membership> memberships = new HashSet<>();

    protected Person() {
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
    public String getEmail() { return email; }
    public String getPhone() { return phone; }
    public String getStatus() { return status; }
    public Set<Membership> getMemberships() { return memberships; }

    public void setName(String name) { this.name = name; }
    public void setEmail(String email) { this.email = email; }
}
```

`Team` node:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Team")
public class Team {
    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private String name;

    protected Team() {
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
}
```

Relationship with properties:

```java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {
    @RelationshipId
    private Long id;

    private String role;
    private LocalDate joinedAt;

    @TargetNode
    private Team team;

    protected Membership() {
    }

    public String getRole() { return role; }
    public LocalDate getJoinedAt() { return joinedAt; }
    public Team getTeam() { return team; }
}
```

The graph has the shape:

```text
(Person)-[MEMBER_OF {role, joinedAt}]->(Team)
```

`Membership` is a relationship entity because the relationship itself carries properties. When building a multi-level projection, both `Membership` and `Team` must be included in the mapping scope; the projection does not stop at the root node.

## 3. Projection updating only selected node properties

Declare an interface projection for the contact-editing screen:

```java
public interface PersonContactProjection {
    Long getId();
    String getName();
    String getEmail();
}
```

This projection describes only three properties of `Person`. Because `phone`, `status`, and `memberships` are absent, those fields lie outside the scope of save operations using this projection.

Inject `Neo4jTemplate` and the repository in the service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.data.neo4j.core.Neo4jTemplate;

@Service
public class PersonProfileService {
    private final PersonRepository personRepository;
    private final Neo4jTemplate neo4jTemplate;

    public PersonProfileService(
            PersonRepository personRepository,
            Neo4jTemplate neo4jTemplate) {
        this.personRepository = personRepository;
        this.neo4jTemplate = neo4jTemplate;
    }

    @Transactional
    public PersonContactProjection updateContact(
            Long personId,
            String newName,
            String newEmail) {

        Person person = personRepository.findById(personId)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));

        person.setName(newName);
        person.setEmail(newEmail);

        return neo4jTemplate.saveAs(
            person,
            PersonContactProjection.class
        );
    }
}
```

`saveAs(person, PersonContactProjection.class)` uses the projection as a mask for the save operation. SDN updates `name` and `email` from the passed object while preserving properties and relationships outside the projection. The returned object has the projection type; use the returned value if you need to continue working with the save result.

This is a key difference from `neo4jTemplate.save(person)` or `personRepository.save(person)`: a regular save operation works over the entity and its mapped relationships, whereas `saveAs` restricts the scope using the specified projection.

## 4. Saving a DTO projection directly by domain type

Besides passing an entity together with a projection as a mask, SDN lets you save a projection object for a specified domain class using the fluent API:

```java
public class PersonContactDto {
    private Long id;
    private String name;
    private String email;

    public PersonContactDto() {
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Once you have a DTO containing `id`, `name`, and `email`, you can save it as follows:

```java
PersonContactDto saved = neo4jTemplate
    .save(Person.class)
    .one(contactDto);
```

`save(Person.class)` identifies the domain type that the projection represents. `one(contactDto)` persists one projection object of that domain type and returns the saved object. The fluent save API also provides `all(...)` for a collection of instances.

Properties in the DTO must match properties of the domain type they represent. For an existing entity, the DTO must carry the entity's identifier so SDN can locate the node to update. Do not use a DTO belonging to an unrelated domain type with the class passed to `save(...)`.

A DTO class can have its values modified via setters before saving. A record can also fit when data is constructed as an immutable value; when changes are needed, create a new instance with the updated values.

## 5. Interface projections and DTO projections when updating

An interface projection created by SDN is typically a dynamic proxy pointing to the target entity. It exposes getters for the declared properties; do not treat it as a mutable object where setters can be called to update data.

If you have read an interface projection and want to use it to update an entity, create or load the domain object and copy the values to modify:

```java
public void applyContact(PersonContactProjection source) {
    this.name = source.getName();
    this.email = source.getEmail();
}
```

Then save the domain object with the same projection as a mask:

```java
Person person = personRepository.findById(personId)
    .orElseThrow(() -> new IllegalArgumentException("Person not found"));

person.applyContact(contactProjection);

PersonContactProjection saved = neo4jTemplate.saveAs(
    person,
    PersonContactProjection.class
);
```

If you need to edit the returned data directly, a DTO projection is usually more convenient because it is a standalone object that can provide setters. Whether using an interface or a DTO, the projection is only a way to express data scope; update rules and validation should still live in service/domain logic.

## 6. Update scope with nested relationships

Suppose an administration screen needs to change a person's name and their roles in teams. In that case, the projection must declare the `memberships` relationship and the nested properties to update.

```java
import java.time.LocalDate;
import java.util.Set;

public interface PersonMembershipProjection {
    Long getId();
    String getName();
    Set<MembershipProjection> getMemberships();

    interface MembershipProjection {
        String getRole();
        LocalDate getJoinedAt();
        TeamProjection getTeam();
    }

    interface TeamProjection {
        Long getId();
        String getName();
    }
}
```

With this projection, the save scope includes:

- `Person.name` on the root node.
- The `Person.memberships` relationship collection.
- The `role` and `joinedAt` properties of the `Membership` relationship.
- The target node `Team` and the `Team.name` property declared in the nested projection.

Save the domain object by projection:

```java
PersonMembershipProjection saved = neo4jTemplate.saveAs(
    person,
    PersonMembershipProjection.class
);
```

If you omit `getMemberships()` from the projection, this save operation does not ask SDN to update that relationship collection. If you keep `getMemberships()` but omit `TeamProjection.getName()`, the projection does not ask to update the `Team`'s name through this path. To update properties of a related node, include the corresponding association in the projection and declare the target properties to save.

With `@RelationshipProperties`, fields of the relationship also follow projection boundaries. If `role` needs to be updated, declare `getRole()` in `MembershipProjection`. If properties of the target node need to be updated, declare a projection for `team` with the exact required properties.

## 7. Missing relationships in a collection can be deleted

This is the aspect that requires the greatest care when saving multi-level projections.

Suppose the database currently holds:

```text
Person P-100
  ├── MEMBER_OF -> Team A (role = MEMBER)
  ├── MEMBER_OF -> Team B (role = LEAD)
  └── MEMBER_OF -> Team C (role = REVIEWER)
```

If the projection declares `memberships` and the object being saved contains only Team A, SDN treats the supplied collection as the relationship data within the projection scope. Relationships absent from that collection may be removed during synchronization. Therefore, an incompletely loaded collection can lose the links to Team B and Team C.

There are two distinct situations:

| Projection | Input data | Scope of impact |
|---|---|---|
| Omits `memberships` | Carries no collection | The `MEMBER_OF` relationship is outside the mask and is not requested to be updated |
| Declares `memberships` | Contains all of Team A, B, C | SDN has complete data to keep and update the needed relationships |
| Declares `memberships` | Contains only Team A | Other relationships missing from the collection may be treated as removed |
| Declares `memberships` | Empty collection | May be interpreted as a request for no memberships remaining in that scope |

Therefore, if you want to persist a relationship collection, load all relationships the application wants to retain before saving. If a use case only modifies a single property on one relationship, consider a Cypher query updating that relationship directly rather than submitting an incomplete collection.

This rule also applies to multi-level projections: if a collection on a related node or relationship properties is included in the save scope, it must contain all data that must be preserved within that scope.

## 8. Null, empty collections, and undeclared properties

Three states must be distinguished in projection design:

1. **Property absent from the projection:** the field is outside the mask and is not requested to be updated.
2. **Property present in the projection with value `null`:** this is a value passed within the save scope. In Neo4j, setting a property to `null` removes the property from the node or relationship.
3. **Relationship collection present in the projection but empty:** an empty collection can represent the state where no relationships remain in that collection.

Do not use `null` as a way to say "do not update this field" if the field is already inside the projection. To leave a field unchanged, exclude that field from the projection used for the current save. If a PATCH API needs to distinguish "field omitted" from "request to delete field", the service must track whether the field appeared in the request before constructing the DTO or entity to save.

For relationship collections, do not arbitrarily turn a `null` value or unloaded collection into an empty collection. Clarify the business meaning and mapping behavior in your SDN version, and verify with integration tests.

## 9. Scope of multi-level projections

Nested projections define scope at each entity along the path:

```text
Person
  └── memberships: Membership
        └── team: Team
```

Example:

```java
public interface PersonTeamNameProjection {
    Long getId();
    Set<MembershipView> getMemberships();

    interface MembershipView {
        String getRole();
        TeamView getTeam();
    }

    interface TeamView {
        Long getId();
        String getName();
    }
}
```

This projection traverses `Person.memberships`, retrieves `Membership.role`, and continues to `Team.name`. `@RelationshipProperties` is treated as an entity when applying projections, so `MembershipView` also forms a distinct boundary. Projections do not expand endlessly across the entire graph, and SDN generates queries that avoid projection cycles.

Do not declare deeper relationships unless business logic requires updating them. The broader the projection, the more data must be loaded and the larger the potentially affected scope.

## 10. Comparing save approaches

| API | Input | How scope is determined |
|---|---|---|
| `repository.save(entity)` | Domain entity | According to the entity and its relationship mapping |
| `neo4jTemplate.save(entity)` | Domain entity | Saves the entity along with related entities per mapping |
| `neo4jTemplate.saveAs(entity, Projection.class)` | Domain entity and projection class | Only fields/relationships defined in the projection |
| `neo4jTemplate.save(Domain.class).one(projection)` | Projection object and domain class | Projection object is saved under the specified domain type |
| `neo4jTemplate.save(Domain.class).all(projections)` | Collection of projection objects | Saves multiple projections under the same domain type |

`saveAs` fits when the service already has a domain object and wants to limit what is written. The fluent `save(...).one(...)` fits when input data is already a DTO projection and creating a full entity beforehand is unnecessary.

With either approach, use the object returned by the save operation. The API may return a new instance, and that instance is not necessarily fully hydrated with every property or relationship outside the projection.

## 11. Safe update workflow

When building a feature that updates part of the graph, follow this workflow:

1. Identify the exact root node and the properties to modify.
2. Identify which relationships actually need updating; exclude unrelated relationships from the projection.
3. If the projection includes a relationship collection, load all relationships to preserve during the save.
4. Create a projection or domain object containing the ID and valid data.
5. Use `saveAs` or the fluent save API with the correct domain type.
6. Use the object returned from the save operation if further processing is needed.
7. Re-read the graph or run verification queries to confirm out-of-scope properties and relationships remain intact.
8. Place transaction boundaries around the business operation if the workflow involves multiple reads/writes requiring atomicity.

If you only need to update a simple property without manipulating graph objects, a custom Cypher query using `MATCH` and `SET` may be clearer. Projections fit when you want to persist part of an entity model using Java structures and tightly control the write mask.

## 12. Checking data before and after saving

Query before updating to inspect all properties and memberships:

```cypher
MATCH (p:Person {code: $personCode})
OPTIONAL MATCH (p)-[r:MEMBER_OF]->(t:Team)
RETURN p.code AS personCode,
       p.name AS name,
       p.email AS email,
       p.phone AS phone,
       p.status AS status,
       collect({team: t.code, role: r.role}) AS memberships;
```

After saving the contact projection, run the query again. `name` and `email` may change; `phone`, `status`, and the `memberships` list must remain unchanged because they are outside the projection.

After saving a projection that includes `memberships`, verify each relationship:

```cypher
MATCH (p:Person {code: $personCode})-[r:MEMBER_OF]->(t:Team)
RETURN t.code AS teamCode,
       t.name AS teamName,
       r.role AS role,
       r.joinedAt AS joinedAt
ORDER BY teamCode;
```

If the number of relationships drops unexpectedly, check whether the projection collection had missing data when loaded or converted to a DTO.

## 13. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Saving contact loses relationships | Using regular `save` with a partially loaded entity | Use a projection mask and include only fields to update in the projection |
| Other relationships deleted after save | Projection declares a collection, but the input collection is incomplete | Load all relationships to preserve before saving |
| Changed `Team.name` is not saved | Projection has `memberships` or `team` without declaring `Team.name` | Add a nested projection containing `getName()` |
| Changed `Membership.role` is not saved | Nested projection does not declare `role` on relationship properties | Add `getRole()` to the nested relationship projection |
| Interface projection cannot be edited via setters | Interface projection is a read proxy | Copy values to a mutable entity/DTO and save with a projection mask |
| Property unintentionally deleted | Property is in the projection with a `null` value | Distinguish omitted fields from explicit nulls before saving |
| Returned data after save is missing fields | Result is hydrated according to the projection | Use the result strictly per the projection or reload the full entity before another save |

## 14. Self-check

1. How does a projection used for reading differ from a projection used for saving?
2. How does `neo4jTemplate.saveAs(person, PersonContactProjection.class)` restrict the write operation?
3. Why does `repository.save(entity)` not automatically treat an object missing fields as a partial update request?
4. If a projection does not declare `memberships`, is that relationship collection within the update scope?
5. Why must a relationship collection declared in a projection be fully loaded before saving?
6. To update `Membership.role` and `Team.name`, which nested projections must be declared?
7. What is the difference between a property omitted from a projection and a property included in a projection with `null`?
8. When should you use the fluent API `save(Domain.class).one(dto)` instead of `saveAs(entity, Projection.class)`?

## References

- [Spring Data Neo4j — Projections, sections Data manipulation and Persistence of projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j — Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Neo4j — FluentSaveOperation API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/FluentSaveOperation.html)
