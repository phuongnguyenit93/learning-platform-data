# Dynamic Property Selection When Saving by Version

When saving an entity with Spring Data Neo4j (SDN), the regular `save(entity)` operation works with the entity and its mapped relationships. However, many use cases only want to update part of the graph: for example, changing only the name and email of `Person`, or updating only a role in a relationship without touching other properties.

`Neo4jTemplate` supports limiting the save scope using projections. Since SDN 6.1, you can use a projection class to specify upfront which properties to save. Since SDN 6.3, there is an additional overload accepting `BiPredicate<PropertyPath, Neo4jPersistentProperty>` to dynamically decide each property based on its path and mapping metadata. Because this API depends on the library version, verify the SDN version your application actually uses before choosing an implementation approach.

## 1. The problem of selecting a subset of properties when saving

Suppose a `Person` node has properties `name`, `email`, `phone`, `status`, and a `MEMBER_OF` relationship to `Team`. The relationship has properties `role` and `joinedAt`.

A profile screen only allows users to edit `name` and `email`. If you load a partial entity and call `save(person)`, the application might accidentally synchronize a graph that does not reflect all existing relationships. If you load the entire graph just to edit two fields, the application reads more data than necessary.

The goal is to restrict the save operation to an explicit set of properties:

| Property | Updated during profile edit? |
|---|---|
| `name` | Yes |
| `email` | Yes |
| `phone` | No |
| `status` | No |
| `memberships` | No |
| `memberships.role` | No |

A projection during save acts like a mask: properties included in the mask fall within the save scope; properties excluded from the mask fall outside the scope of that save. When there are multiple business rules or access permissions, a dynamic predicate builds that mask at call time.

## 2. Example entity model

`Person` entity:

```java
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

    private String name;
    private String code;
    private String email;
    private String phone;
    private String status;
    private Integer schemaVersion;
    private String legacyCode;

    @Relationship(type = "MEMBER_OF", direction = Relationship.Direction.OUTGOING)
    private Set<Membership> memberships = new HashSet<>();

    protected Person() {
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
    public String getEmail() { return email; }
    public String getPhone() { return phone; }
    public String getStatus() { return status; }
    public Integer getSchemaVersion() { return schemaVersion; }
    public Set<Membership> getMemberships() { return memberships; }

    public void setName(String name) { this.name = name; }
    public void setEmail(String email) { this.email = email; }
}
```

`Team` entity:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Team")
public class Team {
    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Team() {
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

Relationship entity `Membership`:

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

Graph model:

```text
(Person)-[MEMBER_OF {role, joinedAt}]->(Team)
```

`Membership` holds relationship data, while `Team` is the target node. When selecting nested properties, treat the root node, relationship entity, and target node as separate segments of the path.

## 3. SDN version determines which overloads are available

Projection-based save overloads were added across versions:

| Spring Data Neo4j version | Related API | Meaning |
|---|---|---|
| 6.0 | `save(entity)` | Saves the entity per normal mapping and related entities |
| 6.1 and later | `saveAs(entity, Projection.class)` | Uses a fixed projection class as the blueprint for the save operation |
| 6.1 and later | `save(Domain.class).one(projectionValue)` | Saves a projection object for the specified domain type |
| 6.3 and later | `saveAs(entity, BiPredicate<PropertyPath, Neo4jPersistentProperty>)` | Dynamically selects properties using a predicate |
| 6.3 and later | `saveAllAs(instances, predicate)` | Saves multiple entities with the same dynamic property selection rule |
| 7.x and 8.x | The above overloads continue to be provided | Check the Javadoc for your application's exact dependency version |

Points to remember:

- `saveAs(entity, Projection.class)` exists since SDN 6.1; no dynamic predicate is needed if the save scope is always fixed.
- The `saveAs(entity, predicate)` and `saveAllAs(instances, predicate)` overloads are marked `Since: 6.3` in the API. Projects on SDN 6.1 or 6.2 cannot call this overload.
- In SDN 7.x and 8.x, the predicate type remains `BiPredicate<PropertyPath, Neo4jPersistentProperty>`.
- In reactive applications, `ReactiveNeo4jTemplate.saveAs(entity, predicate)` returns `Mono<T>` and `saveAllAs(...)` returns `Flux<T>`.

Here, "version" refers to the SDN library version. The `@Version` annotation on an entity serves optimistic locking, which is a separate mechanism and not an input parameter to the predicate.

## 4. Static projection: usage since SDN 6.1

If a use case always updates only `name` and `email`, you can declare a fixed projection:

```java
public interface PersonContactProjection {
    Long getId();
    String getName();
    String getEmail();
}
```

After loading and modifying the entity, call `saveAs`:

```java
Person person = personRepository.findById(personId)
    .orElseThrow(() -> new IllegalArgumentException("Person not found"));

person.setName(newName);
person.setEmail(newEmail);

PersonContactProjection saved = neo4jTemplate.saveAs(
    person,
    PersonContactProjection.class
);
```

A fixed projection is readable when the property scope does not vary by request or user permissions. `save(Domain.class).one(projectionValue)` is an alternative if the input is already a projection object and you want to save it under the corresponding domain type.

## 5. Dynamic property selection since SDN 6.3

Since SDN 6.3, `saveAs` has an overload accepting a `BiPredicate`:

```java
<T> T saveAs(
    T instance,
    BiPredicate<PropertyPath, Neo4jPersistentProperty> includeProperty
)
```

This is dynamic selection at the persistence step. It differs from dynamic projections in repository queries, where a method accepts `Class<T>` to select the read result type.

The predicate is invoked to decide whether a property belongs to the save scope:

- `PropertyPath` describes the property path. Use `toDotPath()` to get dot-separated paths such as `name`, `memberships.role`, or `memberships.team.name`.
- `Neo4jPersistentProperty` provides property mapping metadata, such as name, type, whether it is an association, or whether it is an ID or version property.
- Return `true` to include the property in the save scope; return `false` to exclude that property from the scope.

The predicate does not directly receive the current value of the field. If the decision also depends on request context or business data, prepare condition variables outside and capture them in the lambda.

Example saving only `name` and `email`:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.function.BiPredicate;

import org.springframework.data.mapping.PropertyPath;
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentProperty;

Set<String> includedPaths = new HashSet<>(Arrays.asList("name", "email"));

BiPredicate<PropertyPath, Neo4jPersistentProperty> includeContact =
    (path, property) -> includedPaths.contains(path.toDotPath());

Person saved = neo4jTemplate.saveAs(person, includeContact);
```

`includedPaths` acts as an allowlist. This keeps the write scope explicit and prevents accidentally adding new properties to the save operation just because the entity is extended later.

## 6. Using metadata to distinguish properties and associations

The predicate's second parameter lets you apply different rules to simple properties and associations. `Neo4jPersistentProperty.isAssociation()` indicates whether a property is mapped as a relationship to another entity.

Example allowing only profile info to be saved; associations are always excluded:

```java
import java.util.Arrays;
import java.util.function.BiPredicate;

import org.springframework.data.mapping.PropertyPath;
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentProperty;

BiPredicate<PropertyPath, Neo4jPersistentProperty> includeProfileOnly =
    (path, property) -> {
        if (property.isAssociation()) {
            return false;
        }

        return Arrays.asList("name", "email", "phone")
            .contains(path.toDotPath());
    };

Person saved = neo4jTemplate.saveAs(person, includeProfileOnly);
```

Metadata can also be used to identify ID or version properties:

```java
import java.util.Arrays;
import java.util.function.BiPredicate;

import org.springframework.data.mapping.PropertyPath;
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentProperty;

BiPredicate<PropertyPath, Neo4jPersistentProperty> includeBusinessFields =
    (path, property) -> {
        if (property.isIdProperty() || property.isVersionProperty()) {
            return true;
        }

        return Arrays.asList("name", "email")
            .contains(path.toDotPath());
    };
```

The second snippet only illustrates how to inspect metadata. In a real application, confirm the ID and optimistic locking rules matching your mapping and SDN version; do not arbitrarily include or exclude system fields just to simplify a predicate.

## 7. Selecting nested properties across relationships

If business logic needs to update the role in `Membership` and the name of `Team`, putting only `memberships.role` in the allowlist is not enough. To reach properties of a related entity, the predicate must also accept the association leading to that entity.

Example paths to save:

```text
Person.name
Person.memberships
Person.memberships.role
Person.memberships.team
Person.memberships.team.name
```

The predicate can be written using an allowlist:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.function.BiPredicate;

import org.springframework.data.mapping.PropertyPath;
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentProperty;

Set<String> includedPaths = new HashSet<>(Arrays.asList(
    "name",
    "memberships",
    "memberships.role",
    "memberships.team",
    "memberships.team.name"
));

BiPredicate<PropertyPath, Neo4jPersistentProperty> includeMembershipDetails =
    (path, property) -> includedPaths.contains(path.toDotPath());
```

In this example:

- `memberships` allows SDN to traverse the association from `Person` to the relationship entity.
- `memberships.role` selects the property on the relationship.
- `memberships.team` allows traversing onward to the `Team` node.
- `memberships.team.name` selects the property to update on the `Team` node.

If you omit an intermediate association from the predicate, deeper properties along that path cannot be processed as part of the selected graph. This rule is especially important with `@RelationshipProperties`, because the relationship entity itself has its own properties and association.

## 8. Dynamic conditions by request or business data version

Predicates can be constructed based on user permissions or business context. For example, regular users can only edit their profile; administrators can also edit memberships.

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.function.BiPredicate;

import org.springframework.data.mapping.PropertyPath;
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentProperty;

boolean canEditMemberships = currentUser.hasRole("ADMIN");

Set<String> profilePaths = new HashSet<>(Arrays.asList("name", "email"));
Set<String> membershipPaths = new HashSet<>(Arrays.asList(
    "memberships",
    "memberships.role",
    "memberships.team",
    "memberships.team.name"
));

BiPredicate<PropertyPath, Neo4jPersistentProperty> includeByPermission =
    (path, property) -> profilePaths.contains(path.toDotPath())
        || (canEditMemberships && membershipPaths.contains(path.toDotPath()));

Person saved = neo4jTemplate.saveAs(person, includeByPermission);
```

Another case is data compatibility across business schema versions. Suppose `schemaVersion` is an application-managed property and legacy data still has `legacyCode`:

```java
import java.util.Arrays;
import java.util.function.BiPredicate;

import org.springframework.data.mapping.PropertyPath;
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentProperty;

Integer schemaVersion = person.getSchemaVersion();

BiPredicate<PropertyPath, Neo4jPersistentProperty> includeBySchemaVersion =
    (path, property) -> {
        String dotPath = path.toDotPath();

        if ("legacyCode".equals(dotPath)) {
            return schemaVersion != null && schemaVersion < 2;
        }

        return Arrays.asList("name", "email", "schemaVersion")
            .contains(dotPath);
    };

Person saved = neo4jTemplate.saveAs(person, includeBySchemaVersion);
```

The predicate does not read `schemaVersion` from the entity on its own. The lambda uses the `schemaVersion` variable captured before calling `saveAs`. If a rule depends on a schema version, name it clearly such as `schemaVersion` or `dataFormatVersion`; do not confuse it with `@Version`, which SDN uses for optimistic locking.

## 9. Saving multiple entities with the same predicate

Since SDN 6.3, you can use `saveAllAs` to apply the same condition to a group of entities:

```java
import java.util.List;

List<Person> savedPeople = neo4jTemplate.saveAllAs(
    people,
    includeContact
);
```

`includeContact` is the predicate defined earlier. Every entity in `people` is saved under the same allowlist. If individual entities need different scopes, split batches by save rule or make separate calls with predicates built per context.

Do not create a predicate that mutates state while `saveAllAs` is running. The predicate should remain stable throughout a batch save so all entities are processed under the same predictable rule.

## 10. Reactive API

In reactive applications, `ReactiveNeo4jTemplate` provides equivalent overloads. The predicate has the same meaning, while the return value is a publisher:

```java
import reactor.core.publisher.Mono;

Mono<Person> saveContact(Person person) {
    return reactiveNeo4jTemplate.saveAs(person, includeContact);
}
```

For multiple entities:

```java
import reactor.core.publisher.Flux;

Flux<Person> savePeople(Iterable<Person> people) {
    return reactiveNeo4jTemplate.saveAllAs(people, includeContact);
}
```

Keep reactive operations within the same Reactor chain and use a reactive transaction manager if multiple steps require atomicity. Do not call `block()` just to unwrap a result inside a reactive service.

## 11. Difference between excluded properties, null, and missing collections

The predicate only decides whether a property is within the save scope. It does not replace rules about property values.

| Case | Meaning |
|---|---|
| Predicate returns `false` for property | Property is outside the save operation's scope |
| Predicate returns `true`, scalar value is `null` | Property is within the save scope; in Neo4j, setting `null` removes that property |
| Predicate returns `true` for association collection, but input collection is missing elements | Relationships absent from the provided collection may be removed during synchronization |
| Predicate returns `true` for an empty association collection | May be interpreted as the saved collection having no remaining relationships |

If you only want to leave a property untouched, exclude that property from the predicate. If you want to delete the property, include it in the save scope and pass `null` per business rules. If you want to update a relationship collection, load all relationships that must be retained before saving.

## 12. Return value and the risk of subsequent saves losing data

`saveAs` returns the saved entity within the selected scope; with a dynamic predicate, the returned object may not be fully hydrated for properties and relationships excluded by the predicate. The current API marks the `saveAs` result as nullable.

Do not take the object returned from a scoped save and pass it to a normal `save(entity)` call. For instance, the first call only saves `name` and `email`; the returned object might not contain `memberships`. If the next call saves the full entity using default mapping, the missing collection can remove relationships in the database.

When you need to continue processing with the full graph:

1. Use the returned object strictly within the selected projection scope; or
2. Reload the full entity via repository/`Neo4jTemplate` before the next full save.

## 13. Choosing an approach by version and use case

| Condition | Recommended choice |
|---|---|
| Project uses SDN 6.1 or 6.2, fixed save scope | `saveAs(entity, Projection.class)` |
| Project uses SDN 6.1 or 6.2, input is already a projection DTO | `save(Domain.class).one(dto)` |
| Project uses SDN 6.3+ and scope varies by permission/context | `saveAs(entity, BiPredicate)` |
| Project uses SDN 6.3+ and batch saving with the same rule | `saveAllAs(instances, BiPredicate)` |
| Need specialized write query or modifying a specific property/relationship | Consider explicit Cypher via `@Query` or `Neo4jClient` |

Do not detect library versions by calling an overload and catching runtime errors. Identify the version selected by the Spring Boot BOM or dependency management, then compile against the corresponding API. If you need to support multiple application branches, encapsulate the save logic in a separate adapter for each SDN line.

## 14. Testing property selection conditions

An integration test should verify both included and excluded properties. For example, the initial database has `name`, `email`, `phone`, and some memberships. After saving with `includeContact`, verify:

1. `name` and `email` receive the new values.
2. `phone` retains its old value.
3. `status` retains its old value.
4. All `MEMBER_OF` relationships still exist.
5. If the predicate selects an association, only properties/relationships within the intended scope change.
6. If the predicate excludes a property with value `null`, that property is preserved; if the predicate includes the property with value `null`, verify the property is deleted as requested.

You can use Cypher to inspect the post-save state:

```cypher
MATCH (p:Person {code: $personCode})
OPTIONAL MATCH (p)-[r:MEMBER_OF]->(t:Team)
RETURN p.name AS name,
       p.email AS email,
       p.phone AS phone,
       p.status AS status,
       collect({team: t.name, role: r.role}) AS memberships;
```

Write separate tests for admin-permission predicate branches and `schemaVersion`-dependent predicates, avoiding verifying dynamic conditions with only a single happy-path case.

## 15. Common pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cannot compile `saveAs(entity, predicate)` | Project is using SDN earlier than 6.3 | Use a projection class from 6.1 or perform a controlled dependency upgrade |
| Predicate fails to select nested properties | Comparing leaf name instead of full path | Use `path.toDotPath()` and check the path string |
| Updating related node property has no effect | Forgot to include the association leading to the related node | Include the association property and the nested properties to update |
| Relationships disappear after saving | Collection in input entity is incomplete while association was included | Load all relationships to keep or exclude the association from the predicate |
| Property gets deleted unintentionally | Property was included while its value was `null` | Distinguish omitted from explicit null before constructing entity/DTO |
| Subsequent save loses data | Reused the entity returned from `saveAs` as a full entity | Reload the full graph or keep saving with the same projection |
| Predicate selects wrong field after renaming Java property | Allowlist still uses the old path | Update paths and test mapping when refactoring entities |
| Confusing `@Version` with API version | Using optimistic-lock version to infer available overloads | Check SDN version in dependency management; `@Version` is a separate mechanism |

## 16. Implementation workflow

1. Identify the actual SDN version from dependency management.
2. If on SDN 6.1/6.2, choose static projections; if on 6.3+, you may choose dynamic predicates.
3. List full property paths to save, including intermediate associations.
4. Build an allowlist or predicate according to permissions and business context.
5. Do not let the predicate depend on mutable state while a batch is running.
6. If relationship collections are included, load all data to preserve before saving.
7. Use `saveAs` or `saveAllAs` and maintain the proper transaction boundary.
8. Do not treat the object returned from a projection-limited save as a fully hydrated entity.
9. Test updated properties, excluded properties, nulls, collections, and schema version branches.

## 17. Self-check

1. Since which SDN version is `saveAs(entity, Projection.class)` supported?
2. In which version did the `saveAs(entity, BiPredicate<PropertyPath, Neo4jPersistentProperty>)` overload appear?
3. How does `PropertyPath.toDotPath()` help when selecting nested properties?
4. Why must you include the association property when you want to update a related node?
5. Does the predicate directly receive the field's current value? If the condition depends on user permissions, how should the code be structured?
6. What is the difference between a property excluded by the predicate and a property included with a `null` value?
7. Why can an incomplete relationship collection lose relationships when saving?
8. Is `@Version` the mechanism for selecting overloads by SDN version? Explain.
9. Why should you not reuse the entity returned from `saveAs` for a full `save`?
10. When is a static projection more suitable than a dynamic predicate?

## References

- [Spring Data Neo4j 6.1 — Persistence of projections](https://docs.spring.io/spring-data/neo4j/docs/6.1.6/reference/html/#projections.persistence)
- [Spring Data Neo4j — Neo4jOperations API: saveAs and saveAllAs](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/Neo4jOperations.html)
- [Spring Data Neo4j — Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Commons — PropertyPath API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PropertyPath.html)
- [Spring Data Neo4j — Neo4jPersistentProperty API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/mapping/Neo4jPersistentProperty.html)
