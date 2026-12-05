# Dynamic Relationships Using a Map with String or Enum Keys

In Neo4j, the relationship type is part of the graph structure. A `Person` node can connect to other nodes through multiple edge types such as `FOLLOWS`, `MENTORS`, or `BLOCKS`. When the set of relationship types to map is determined at runtime, Spring Data Neo4j supports modeling them using a `Map` with `String` or `enum` keys.

With `SPRING_DATA_NEO4J`, a dynamic relationship map lets a single Java property represent multiple relationship types pointing to a known target node type. The map key is the relationship type in Neo4j; the value is the entity at the other end. This approach is useful when a node type has several distinct relationship roles, though you need to understand the limits of maps, edge direction, and key selection to avoid turning input data into an uncontrolled schema structure.

## 1. What Is a Dynamic Relationship?

With a static relationship, the edge type is fixed in `@Relationship`:

```java
@Relationship(type = "FOLLOWS")
private Set<Person> following;
```

Every element in the collection above is connected by the `FOLLOWS` relationship type.

With a dynamic relationship, the edge type is determined by each key of the `Map`:

```java
@Relationship
private Map<String, Person> relations;
```

For example, if the map has entries:

| Map Key | Value | Represented Relationship |
|---|---|---|
| `FOLLOWS` | `Person` named Bình | `(source)-[:FOLLOWS]->(Bình)` |
| `MENTORS` | `Person` named Chi | `(source)-[:MENTORS]->(Chi)` |
| `BLOCKS` | `Person` named Dũng | `(source)-[:BLOCKS]->(Dũng)` |

Spring Data Neo4j supports two forms of dynamic relationship maps:

- `Map<String, AnnotatedDomainClass>`: string keys determine the relationship type.
- `Map<Enum, AnnotatedDomainClass>`: enum keys determine the relationship type.

In both cases, the value type is a domain class mapped to a node. The map does not store key-value pairs as node properties; it describes the relationships connecting the node.

## 2. Mapping with String Keys

Declare a `Person` entity that can connect to another `Person` through multiple relationship types:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;

@Node("Person")
public class Person {

    private static final Set<String> ALLOWED_RELATION_TYPES =
        Set.of("FOLLOWS", "MENTORS", "BLOCKS");

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @Relationship(direction = Relationship.Direction.OUTGOING)
    private Map<String, Person> relations = new HashMap<>();

    public Person(String name) {
        this.name = name;
    }

    public void addRelation(String type, Person target) {
        if (type == null || !ALLOWED_RELATION_TYPES.contains(type)) {
            throw new IllegalArgumentException("Unsupported relationship type: " + type);
        }
        if (target == null) {
            throw new IllegalArgumentException("Target person is required");
        }
        relations.put(type, target);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Map<String, Person> getRelations() {
        return relations;
    }
}
```

Repository used in the example:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {
}
```

Key points to note:

- `Person` is a node entity because it is annotated with `@Node`.
- `relations` is a relationship map because the field is annotated with `@Relationship` and the value type is `Person`.
- `@Relationship` does not declare `type`. The relationship type is taken from the key of each entry in the map.
- `direction = OUTGOING` describes an edge going from the current `Person` to the `Person` stored as the value. This is also Spring Data Neo4j's default direction if omitted.
- `@Id @GeneratedValue` provides the persistence identifier for the node; it is unrelated to the map key or relationship name.

Do not declare `@Relationship(type = "RELATED")` on a dynamic map. Assigning a fixed `type` to the annotation conflicts with deriving the type from the key. You can configure `direction`, while the relationship type must be determined by the map.

### Creating Data with the Map

```java
Person an = new Person("An");
Person binh = new Person("Bình");
Person chi = new Person("Chi");

an.addRelation("FOLLOWS", binh);
an.addRelation("MENTORS", chi);

Person saved = personRepository.save(an);
```

When saving the root entity through the repository, Spring Data Neo4j uses the map to create relationships with the corresponding types. If the target nodes have not yet been saved and have identifiers matching a new state, they are also included in the persisted graph according to the framework's mapping rules.

Conceptually, the corresponding graph looks like this:

```mermaid
flowchart LR
    A[Person: An] -->|FOLLOWS| B[Person: Bình]
    A -->|MENTORS| C[Person: Chi]
```

Equivalent Cypher example to visualize the graph structure:

```cypher
CREATE (an:Person {name: 'An'})
CREATE (binh:Person {name: 'Bình'})
CREATE (chi:Person {name: 'Chi'})
CREATE (an)-[:FOLLOWS]->(binh)
CREATE (an)-[:MENTORS]->(chi);
```

This is the shape of the data described by the map; the exact Cypher query emitted by Spring Data Neo4j may vary depending on entity state and framework version.

## 3. Mapping with Enum Keys

If the application only allows a known set of relationship types, an enum restricts key values directly in source code. This reduces typos and makes valid link types explicit.

```java
public enum PersonRelationType {
    FOLLOWS,
    MENTORS,
    BLOCKS
}
```

Entity using the enum as the key:

```java
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.EnumMap;
import java.util.Map;

// Place these fields inside the Person node entity.
@Relationship(direction = Relationship.Direction.OUTGOING)
private Map<PersonRelationType, Person> relations =
    new EnumMap<>(PersonRelationType.class);
```

Adding links:

```java
person.getRelations().put(PersonRelationType.FOLLOWS, followedPerson);
person.getRelations().put(PersonRelationType.MENTORS, menteeOrMentor);
```

`EnumMap` is a suitable choice when all keys belong to one enum: the map only accepts constants of that enum and rejects `null` keys. Spring Data Neo4j supports enums as dynamic relationship map keys. Treat enum constant names as part of your schema convention; renaming a constant can change the mapped relationship type, so code changes must be coordinated with data migration if a graph already exists.

### Choosing String or Enum?

| Criterion | `Map<String, Person>` | `Map<PersonRelationType, Person>` |
|---|---|---|
| Set of relationship types | Can vary by configuration or input data | Restricted to enum constants |
| Validation | Application must validate strings | Compiler helps restrict key values |
| Flexibility | Higher | Suitable for schemas with a known type list |
| Renaming risk | Changing a string key changes the written type | Renaming an enum constant can also change the type |
| Initialization | `HashMap` or an appropriate implementation | Usually `EnumMap` |

Choose `String` when relationship types are managed via configuration or a controlled open list. Choose an enum when the type list belongs to a fixed domain and you want compile-time checking.

## 4. Reading and Inspecting Dynamic Relationships with Cypher

When you need to inspect the actual relationship types of a node, you can use `type(r)`:

```cypher
MATCH (p:Person {name: $name})-[r]->(target:Person)
RETURN type(r) AS relationshipType,
       target.name AS targetName
ORDER BY relationshipType;
```

The result shows each relationship type and target node. This is also a way to check the keys that the dynamic map should represent after reading the graph.

To inspect a single known relationship type:

```cypher
MATCH (p:Person {name: $name})-[:FOLLOWS]->(target:Person)
RETURN target;
```

Or inspect all outgoing relationships of the node:

```cypher
MATCH (p:Person {name: $name})-[r]->(target)
RETURN p, r, target;
```

If a custom query is declared via `@Query`, it must return enough nodes and relationships for the target entity type to map. If you only return scalars like `type(r)` or `target.name`, declare an appropriate projection/DTO return type rather than expecting the framework to construct a full dynamic map from a scalar column.

## 5. Relationship Direction and Map Semantics

By default, relationships in Spring Data Neo4j are `OUTGOING`. When declared as:

```java
@Relationship(direction = Relationship.Direction.OUTGOING)
private Map<String, Person> relations;
```

the map belongs to the source node. Each entry describes an edge pointing from the node holding the map to the value node.

If using `INCOMING`:

```java
@Relationship(direction = Relationship.Direction.INCOMING)
private Map<String, Person> incomingRelations;
```

the map describes edges pointing from the value node into the current node. For example, if `An` has the edge `(An)-[:FOLLOWS]->(Bình)`, then from `Bình`'s perspective, that is an incoming relationship from `An`.

Avoid declaring the same dynamic relationship on both ends just for convenient access. Spring Data Neo4j analyzes the modeled graph to generate queries; bidirectional or self-referential mappings can expand the graph scope that gets loaded. Identify the aggregate root and relationship ownership direction by use case, then use projections or dedicated queries when only part of the data is needed.

## 6. Limitations of Dynamic Relationship Maps

A dynamic relationship map has the shape described in Spring Data Neo4j documentation as `Map<String, AnnotatedDomainClass>` or `Map<Enum, AnnotatedDomainClass>`. That leads to several design constraints:

1. **The value is a known target domain class.** The map key varies the relationship type; it does not make the target node type dynamic.
2. **A key can appear only once in a Map.** Therefore, a map cannot represent multiple distinct target nodes under the same relationship type using duplicate-key entries.
3. **Do not use this map to store arbitrary properties.** `Map<String, Object>` is not a dynamic relationship map because its values are not node entities.
4. **Do not configure a fixed type on `@Relationship`.** The key already supplies the relationship type.
5. **Control the number of relationship types.** A map holding many unconstrained types can make the model hard to read, queries unpredictable, and data difficult to govern.

If you need multiple target nodes under the same relationship type, use a collection with a fixed type:

```java
@Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
private Set<Person> following = new HashSet<>();
```

If you need multiple relationship types and each type has multiple target nodes, consider multiple static relationship fields, an intermediate node model, or another domain design that can be queried and managed clearly. Do not assume `Map<String, Set<Person>>` or `Map<String, List<Person>>` is supported as a dynamic relationship map; the documented form maps a String/enum key to a single domain class.

### Dynamic Relationship Maps vs. Property Maps

Do not confuse these two Map types:

| Purpose | Illustrative Declaration | Meaning |
|---|---|---|
| Dynamic relationships | `@Relationship Map<String, Person> relations` | Key is the relationship type, value is the target node |
| Composite properties | `@CompositeProperty Map<String, Object> attributes` | Keys/values are mapped to node properties according to composite mapping rules |

A map whose values are `Person` entities is not stored as a property map; a map containing simple values does not automatically create relationships. The annotation and value type determine how Spring Data Neo4j maps the field.

## 7. What About Relationships with Their Own Properties?

The dynamic relationship map above represents edge types and target nodes. If each edge also carries properties such as `since`, `score`, `role`, or `createdAt`, you need to model relationship properties with `@RelationshipProperties` and `@TargetNode`:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

import java.time.LocalDate;

@RelationshipProperties
public class FollowDetails {

    @RelationshipId
    private Long id;

    private LocalDate since;

    @TargetNode
    private Person target;
}
```

And on the node owning the relationship:

```java
@Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
private Set<FollowDetails> follows = new HashSet<>();
```

This is mapping for a specifically declared relationship type. When per-edge properties are needed, do not try to force `FollowDetails` objects into a `Map<String, Person>`, because a dynamic map's value is the target domain class whereas relationship properties have their own structure and annotations. If both the type is dynamic and edges carry many properties, consider using Cypher/`Neo4jClient` for dedicated operations or modeling the link type as a business node.

## 8. Safety and Schema Maintenance Rules

- **Use an allow-list for String keys.** Never take arbitrary strings directly from requests, messages, or users and use them as relationship types.
- **Standardize type names.** Use stable, readable names like `FOLLOWS`, `MENTORS`, `BLOCKS`; avoid whitespace and unnecessary characters.
- **Keep enums stable.** If renaming an enum constant, check existing relationship types and prepare an appropriate migration.
- **Specify edge direction.** Explicitly state `OUTGOING` or `INCOMING` when direction matters to the domain.
- **Control the loaded graph.** Avoid modeling every relationship on both sides if the use case only needs one direction; consider projections for read queries.
- **Verify the schema after writing.** Use `type(r)` to confirm map keys become the expected relationship types.
- **Use the right collection for cardinality.** Dynamic maps suit one target per type key; static relationship collections suit multiple targets under one type.
- **Manage type changes as schema changes.** Changing a String or enum key can create a different relationship type; to rename a type in the graph, update existing data as well.

## 9. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Map is not mapped as relationships | Value is not a managed domain class or `@Relationship` is missing | Use `Map<String, NodeEntity>`/`Map<Enum, NodeEntity>` and declare `@Relationship` |
| Every edge gets the same fixed type | `type` was declared in `@Relationship` on the dynamic map | Remove `type`; let the map key determine the relationship type |
| Relationships missing on read | `INCOMING`/`OUTGOING` direction does not match the graph | Check edge direction with Cypher and fix `direction` |
| Previous target lost when adding the same type again | Map holds only one entry per key | Use a collection with a fixed type or model an intermediate node |
| Wrong or unexpected relationship types appear | String key comes from unvalidated input | Use an allow-list or enum for valid types |
| Enum change breaks matching with old data | Constant name changed without migrating graph relationship types | Keep constant names stable or run a controlled migration |
| Read queries pull in too many nodes | Dynamic relationship mapped over a self-referential graph or bidirectional mapping | Narrow the mapping, use projections, and query only the needed subgraph |
| Using `Map<String, Object>` expecting relationships | Confusing a dynamic relationship map with a property map | Use node entity values for relationships; use `@CompositeProperty` for composite properties |

## 10. Self-Check

1. In `Map<String, Person> relations`, what determines the relationship type written to Neo4j?
2. Why should you not declare `@Relationship(type = "RELATED")` on a dynamic relationship map?
3. What is the difference between `Map<String, Person>` and `Map<PersonRelationType, Person>`?
4. If you need to connect one person to multiple other people using the same `FOLLOWS` type, should you use a dynamic map or a static relationship collection?
5. How does `direction = INCOMING` change the interpretation of the map?
6. Why is `Map<String, Object>` not equivalent to a dynamic relationship map?
7. If each relationship needs a `since` property, which mapping should you consider?

Dynamic relationship maps are useful when a node needs multiple relationship types to the same target entity type and the set of types is determined at runtime. `String` keys provide flexibility; `enum` keys help constrain the schema in source code. In Spring Data Neo4j, let the map key determine the relationship type, keep the target node as the value, and choose direction and cardinality to match your domain model.

## References

- [Spring Data Neo4j — Metadata-based Mapping: Connecting nodes with `@Relationship`](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — `@Relationship` API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/schema/Relationship.html)
