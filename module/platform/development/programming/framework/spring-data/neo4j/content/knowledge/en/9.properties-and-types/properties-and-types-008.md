# Distinguishing Simple Properties, Result Maps, and Mapped Domain Objects

In Spring Data Neo4j (SDN), Java data can appear in several forms: simple properties on nodes or relationships, maps produced in Cypher query results, and domain objects mapped to nodes along with their relationships. These forms serve different purposes. A map in a query result does not automatically become a node property; likewise, a Java object cannot be stored monolithically as a single Neo4j property.

Understanding the difference clearly helps you choose the right entity types, repository return types, and Cypher query styles. This lesson uses a `Person` example with a name, age, interest tags, and follow relationships.

## 1. Three Data Forms to Distinguish

| Form | Role | Example |
| --- | --- | --- |
| Simple property | Stores a value on a node or relationship | `name`, `age`, `active`, `createdAt` |
| Result map | Groups multiple values into a temporary structure during a query | `RETURN {id: p.id, name: p.name} AS person` |
| Domain object | Models nodes, relationships, and business behavior in Java | `Person`, `Product`, `Order` |

Simple properties belong to the data stored in the graph. Result maps belong to the shape of data returned by a query. Domain objects are the Java model that SDN uses to map the graph. The same information can appear in all three forms, but they should not be treated as equivalent.

## 2. Simple Properties in Neo4j and SDN

Neo4j stores properties as name-and-value pairs on nodes or relationships. Common types include strings, booleans, numbers, date/time types, and certain spatial types. Collection properties must obey Neo4j data type limitations; they are not lists of arbitrary Java objects.

A simple entity can be declared as follows:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

import java.time.LocalDate;
import java.util.List;

@Node("Person")
public class Person {
    @Id
    private String id;

    private String name;

    private Integer age;

    private Boolean active;

    private LocalDate birthDate;

    private List<String> interests;

    @Property("display_name")
    private String displayName;

    // Constructors, getters, and setters omitted.
}
~~~

SDN maps simple fields to properties on the `Person` node. The `displayName` field is stored under the property name `display_name` thanks to `@Property`. The remaining fields use names derived from SDN's mapping conventions.

A corresponding Cypher example matching this data shape could be:

~~~cypher
CREATE (p:Person {
  id: "person-100",
  name: "An",
  age: 28,
  active: true,
  birthDate: date("1998-03-12"),
  interests: ["graph", "java"],
  display_name: "An Nguyen"
})
~~~

When reading this node into `Person`, SDN converts properties to the corresponding Java types. Choose Java types compatible with Neo4j property types and keep property naming conventions stable across application versions.

### 2.1. Simple Properties Are Not Nested Objects

Neo4j does not directly store an arbitrary Java object or a nested map as a single property. For example, an `Address` field containing `street`, `city`, and `postalCode` cannot be treated as a scalar property merely by declaring `private Address address;` and expecting Neo4j to store the entire object automatically.

There are three common approaches depending on data semantics:

- If the values are fixed attributes of the node, split them into simple properties such as `street`, `city`, and `postalCode`.
- If you need a dynamic group of map-like attributes, consider `@CompositeProperty` to map map entries into individual properties on the node.
- If the object has its own identity, lifecycle, or relationships, model it as a node and relationships.

For a specialized Java type that can still be represented as a single property value, you can register a custom SDN converter. The converter must clearly define the stored format and how to restore the Java type when reading.

### 2.2. Null Values

Neo4j does not store a property with a `null` value. In Cypher, assigning `null` to a property removes that property from the node or relationship. Therefore, distinguish a missing property from an empty string or default values such as `0` and `false`.

When saving an entity, clearly define the meaning of a Java field with a `null` value. If the field is written as `null` in Neo4j, the corresponding property may be removed. If business logic needs to distinguish "unknown", "not applicable", and "empty value", represent those states with explicit data conventions rather than relying on a missing `null` property.

## 3. Property Maps with @CompositeProperty

Some domains have groups of properties that vary by node type, such as optional metadata or extensible profile attributes. If these values remain simple properties supported by Neo4j, SDN can map a `Map` to a set of flat properties using `@CompositeProperty`.

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.CompositeProperty;

import java.util.HashMap;
import java.util.Map;

@Node("Product")
public class Product {
    @Id
    private String id;

    private String name;

    @CompositeProperty(prefix = "metadata_")
    private Map<String, String> metadata = new HashMap<>();
}
~~~

The `metadata` map here is a way of organizing data in Java. SDN maps entries into separate properties on the node with the configured prefix, rather than storing a nested map as a single Neo4j property value. Values inside the map must still be Neo4j-supported property types.

For example, a map with entries `color = "blue"` and `material = "steel"` will be represented as flat properties prefixed with `metadata_` according to composite property rules. Key names become part of property names, so control valid keys, naming conventions, and the risk of key collisions with fixed entity properties.

`@CompositeProperty` suits extensible attribute groups with relatively simple structure. It does not turn the map into a separate node and does not automatically represent relationships between elements. If each element needs its own identity, links, or independent queries, model it with nodes and relationships.

## 4. What Is a Result Map from Cypher?

Cypher can construct temporary maps in the `RETURN` clause. This map describes the shape of the query result; it does not mean that the map was stored on the node.

~~~cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)<-[:FOLLOWS]-(follower:Person)
RETURN {
  id: p.id,
  name: p.name,
  followerCount: count(DISTINCT follower)
} AS profile
~~~

The expression `{ id: ..., name: ..., followerCount: ... }` constructs a map in the result. A map can combine properties from multiple nodes, aggregated results, or computed values. This is a useful way to return data in the shape needed by an API or screen.

A query can also return individual columns:

~~~cypher
MATCH (p:Person {id: $personId})
RETURN p.id AS id, p.name AS name
~~~

In this case, each result row has columns `id` and `name`. When using `Neo4jClient`, columns are returned as a map whose keys are column names or aliases:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;

import java.util.Map;
import java.util.Optional;

public class PersonReadService {
    private final Neo4jClient neo4jClient;

    public PersonReadService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<Map<String, Object>> findProfile(String personId) {
        return neo4jClient.query("""
                MATCH (p:Person {id: $personId})
                OPTIONAL MATCH (p)<-[:FOLLOWS]-(follower:Person)
                RETURN p.id AS id,
                       p.name AS name,
                       count(DISTINCT follower) AS followerCount
                """)
            .bind(personId).to("personId")
            .fetch()
            .one();
    }
}
~~~

`fetch().one()` returns an optional result; `fetch().all()` can be used when the query returns multiple rows. Value types inside the map depend on the returned Cypher expressions: they can be strings, numbers, booleans, lists, nested maps, or graph data types provided by the Driver.

Use clear and stable aliases. When renaming `followerCount` in Cypher, code reading the map by that key must also be updated. With dynamic maps, check types and handle missing keys in the result before casting.

## 5. Distinguishing Result Maps from Maps Stored as Properties

The following two examples have different meanings:

~~~cypher
// Create a map only in the query result
MATCH (p:Person {id: $id})
RETURN {id: p.id, name: p.name} AS person
~~~

~~~cypher
// Write each entry of the parameter map as a property on the node
MATCH (p:Person {id: $id})
SET p += $properties
RETURN p
~~~

In the first query, the map is a temporary result value. In the second query, `SET p += $properties` applies the map's key-value pairs as properties of the node. It does not create a single property named `properties` containing a nested map.

Do not use `SET p.metadata = $properties` to store an arbitrary map as a single property; the Neo4j property model does not support nested maps as a property value. If you want to group dynamic attributes on a node, use composite properties or update individual properties. If you want to store nested structures with domain meaning, consider separate nodes and relationships.

When using a map as a write parameter, control which keys are allowed to be updated. Do not allow arbitrary input data to overwrite system properties such as ID, version, or access-control fields.

## 6. Domain Objects Mapped to Nodes and Relationships

When a concept has identity and relationships in the business domain, represent it with an SDN entity. For example, a `Person` can follow multiple other people:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Node("Person")
public class Person {
    @Id
    private String id;

    private String name;

    @Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Person> follows = new HashSet<>();

    // Constructors, getters, and setters omitted.
}
~~~

SDN uses `@Node` to identify the node label, `@Id` to identify the entity's identifier property, and `@Relationship` to describe relationships. When saving the entity, SDN maps the Java model to the corresponding graph structure. When reading returned nodes, SDN can reconstruct the domain object according to mapping metadata.

A repository can return an entity when the query returns the corresponding node:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("MATCH (p:Person {id: $id}) RETURN p")
    Optional<Person> findPerson(@Param("id") String id);
}
~~~

Here, `RETURN p` returns the `Person` node for SDN to map into an entity. If the query only returns `p.id AS id` and `p.name AS name`, that is a projection or column-based map result; SDN cannot infer all relationships of the entity solely from a few scalars.

If an entity has `@Relationship` fields and needs them mapped in a custom query result, the query must return the required graph data in a shape the SDN mapper can process, such as related nodes, relationships, or paths. Do not assume `RETURN p` loads every relationship layer of the graph; only the data returned by the query and configured in the mapping can be mapped.

### 6.1. Relationships with Their Own Properties

If a relationship also carries domain data such as when following started or the source that created the relationship, model relationship properties:

In the `Person` entity, the relationship field now references the class holding relationship properties:

~~~java
@Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
private Set<FollowRelationship> follows = new HashSet<>();
~~~

~~~java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class FollowRelationship {
    @RelationshipId
    private Long id;

    private String source;

    private LocalDate followedAt;

    @TargetNode
    private Person person;
}
~~~

`@RelationshipProperties` marks the class holding relationship properties; `@TargetNode` points to the target node of the mapped relationship. The relationship identifier type and ID generation must follow the requirements of the SDN version in use. Properties such as `source` and `followedAt` belong to the relationship, not to the `Person` node.

## 7. When to Choose Entity, Projection, or Map?

| Need | Return Type to Consider | Reason |
| --- | --- | --- |
| Reading or saving a node per the domain model | `@Node` entity | SDN manages mapping and identity |
| Requiring modeled graph relationships | Entity with `@Relationship` or relationship properties | Preserves graph semantics in the domain |
| Screen needing only a fixed set of fields | Interface projection or DTO | Clear data contract and easy to verify |
| Aggregated results or dynamic shape | `Map<String, Object>` from `Neo4jClient` | Matches columns and maps created by Cypher |
| Extensible group of properties on a node | Map with `@CompositeProperty` | Entries are mapped to flat properties |
| Nested structure with its own identity or relationships | Multiple `@Node` and `@Relationship` entities | Models the graph structure accurately |

Do not choose a map merely for flexibility when the result structure is already stable and used in many places. Projections or DTOs make field names and data types easier to verify. Conversely, there is no need to create an entity solely for a temporary statistical result without its own domain identity or lifecycle.

## 8. Common Mistakes When Mapping Properties and Results

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot save a complex object field | Neo4j does not support arbitrary objects as property values | Split into properties, use a converter, composite property, or model as nodes |
| Query returns a map but repository expects an entity | Result shape does not contain the node needed by the mapper | Return appropriate nodes/paths or use a projection/map |
| Cannot read a key from a map | Cypher alias differs from the key accessed in Java | Standardize aliases and check keys before casting |
| Dynamic map overwrites unwanted data | Using `SET n += $map` with uncontrolled input keys | Whitelist keys and strip system fields from the payload |
| Property does not appear after saving | `null` value causes property deletion or wrong property mapping name | Check values, `@Property`, and data in Neo4j |
| Domain data flattened into many properties despite needing relationships | Using a map for data with its own identity and links | Design corresponding nodes and relationships |

## 9. Self-Check Exercises

1. Distinguish a node's `name` property from the map created by `RETURN {id: p.id, name: p.name}`.
2. Why cannot an arbitrary Java object be stored directly as a single Neo4j property?
3. What case does `@CompositeProperty` solve and how are map entries represented?
4. When should you use `Neo4jClient` returning `Map<String, Object>` instead of a repository returning an entity?
5. Why do `RETURN p` and `RETURN p.id AS id, p.name AS name` have different data shapes for SDN?
6. If a structure has its own identity and relationships, why should it be modeled as a node instead of a map?

Upon completing this lesson, you should be able to identify which data is a stored property, which data is merely a Cypher result map, and which data requires a domain entity mapped by SDN. Choosing the right form keeps the graph model clear, queries controllable, and APIs receiving only the data they need.
