# Distinguishing Dynamic Relationship Maps from Composite Property Maps

## Objectives

After this lesson, you will be able to:

- Distinguish two different meanings of `Map` in Spring Data Neo4j: a set of relationships whose types vary at runtime and a set of properties on a single node or relationship.
- Map dynamic relationships using a `Map` whose keys are relationship types and whose values are domain nodes.
- Map composite properties using `@CompositeProperty`.
- Read the corresponding data structures in Neo4j and write Cypher queries to inspect them.
- Choose the right model and avoid confusing a graph link with a group of properties.

## 1. Why Distinguish Between These Two Map Types?

In Java, a `Map` is a key-value structure. However, when mapped to Neo4j, a `Map` can express two completely different business meanings:

1. **A dynamic relationship map** describes links between nodes. The `Map` key represents the relationship type; the value is the target node or collection of target nodes.
2. **A composite property map** describes a group of properties belonging to the node or relationship itself that contains the `Map`. The `Map` key is combined with a prefix to form property names in Neo4j.

Both fields may use `Map` in Java, yet the resulting graph structures differ. Dynamic relationships create edges connecting separate nodes. Composite properties create multiple properties on the same node or relationship without creating extra nodes or edges.

For example, a `Person` may have `KNOWS` and `WORKS_WITH` links to other `Person` nodes. That same `Person` may also have an extensible group of attributes such as `locale`, `theme`, or `sourceSystem`. The first group represents graph relationships; the second represents metadata of the `Person`.

## 2. Dynamic Relationship Map: Keys Are Relationship Types

Spring Data Neo4j supports dynamic relationships through a `Map` with `String` or `Enum` keys and values that are a domain class mapped as a node. For dynamic one-to-many associations, the `Map` can hold a `Collection` of nodes for each relationship type.

The crucial point is that **the `Map` key determines the relationship type**. Therefore, do not declare a fixed `type` in `@Relationship`. The annotation is used to specify the direction of the relationships.

### Example Map<String, Set<Person>>

Suppose a `Person` can connect to multiple other `Person` nodes using multiple relationship types:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;

    @Relationship(direction = Relationship.Direction.OUTGOING)
    private Map<String, Set<Person>> links = new HashMap<>();

    public void addLink(String relationshipType, Person target) {
        links.computeIfAbsent(
            relationshipType,
            key -> new HashSet<>()
        ).add(target);
    }

    // Constructors and getters omitted.
}
~~~

The application can add links as follows:

~~~java
Person an = new Person("p-1", "An");
Person binh = new Person("p-2", "Binh");
Person chi = new Person("p-3", "Chi");

an.addLink("KNOWS", binh);
an.addLink("WORKS_WITH", chi);
~~~

When `Person` An is saved, the `Map` represents two different relationship types:

~~~text
(An:Person)-[:KNOWS]->(Binh:Person)
(An:Person)-[:WORKS_WITH]->(Chi:Person)
~~~

Here:

- `links` is the relationship-mapped property.
- The keys `KNOWS` and `WORKS_WITH` become relationship types in Neo4j.
- The elements in `Set<Person>` are the target nodes.
- The `OUTGOING` direction applies to the relationships described by the `links` property.

If a relationship type has multiple target nodes, the collection holds those nodes under the same key:

~~~java
an.addLink("KNOWS", binh);
an.addLink("KNOWS", chi);
~~~

The result has the form:

~~~text
(An:Person)-[:KNOWS]->(Binh:Person)
(An:Person)-[:KNOWS]->(Chi:Person)
~~~

### Using an Enum as the Key

If the application only allows a known set of relationship types, you can use an `Enum` as the key:

~~~java
public enum PersonLinkType {
    KNOWS,
    WORKS_WITH,
    REPORTS_TO
}

@Node("Person")
public class Person {

    @Id
    private String personId;

    @Relationship(direction = Relationship.Direction.OUTGOING)
    private Map<PersonLinkType, Person> primaryLinks = new EnumMap<>(PersonLinkType.class);
}
~~~

An `Enum` constrains the relationship types application code can create. For dynamic one-to-many associations, use a `Map` with `String` keys and `Collection` values of domain nodes in the form supported by SDN.

### Reading Dynamic Relationships with Cypher

You can retrieve target nodes along with their relationship types using a query:

~~~cypher
MATCH (p:Person {personId: $personId})-[r]->(target:Person)
RETURN type(r) AS relationshipType, target
ORDER BY relationshipType
~~~

The `type(r)` function returns the actual relationship type. This is useful when an application needs to read links of various types from the same `Map` property.

### When Should You Use Dynamic Relationships?

Dynamic relationships are suitable when:

- Link types vary with runtime data or business configuration.
- One domain class has multiple relationship types pointing to the same node type.
- The application needs to traverse target nodes grouped by link type.
- The list of relationship types may expand without adding a Java field per type.

If relationship types are fixed and each has distinct business semantics, declaring individual properties with `@Relationship(type = "...")` is usually clearer, more type-safe, and helps readers of the domain model immediately understand what each link means.

## 3. Composite Property Map: Keys Form Property Names

Another kind of `Map` can be used to store a flexible group of attributes. In this case, entries do not represent target nodes. They become multiple properties on the node or relationship containing the `Map`.

Spring Data Neo4j provides the `@CompositeProperty` annotation for this purpose. This annotation is primarily used with `Map<String, Object>` or a `Map` with `Enum` keys. SDN splits the `Map` into separate properties sharing a common prefix.

For example, a `Product` with a customizable set of specifications:

~~~java
@Node("Product")
public class Product {

    @Id
    private String sku;

    @CompositeProperty(prefix = "spec", delimiter = "_")
    private Map<String, Object> specifications = new HashMap<>();

    public Product(String sku) {
        this.sku = sku;
    }

    // Getters omitted.
}
~~~

The application populates data:

~~~java
Product product = new Product("sku-100");

product.getSpecifications().put("color", "black");
product.getSpecifications().put("weightKg", 1.25);
product.getSpecifications().put("wireless", true);
~~~

When `Product` is saved, the `Map` entries are mapped to properties on the `Product` node itself:

~~~cypher
(:Product {
    sku: "sku-100",
    spec_color: "black",
    spec_weightKg: 1.25,
    spec_wireless: true
})
~~~

No new nodes or relationships are created from the keys `color`, `weightKg`, or `wireless`. They are simply properties belonging to `Product`.

### Prefix and Delimiter

`@CompositeProperty` has two important options:

- **prefix** specifies the beginning of the property name.
- **delimiter** specifies the character joining the prefix and the `Map` key.

If no `prefix` is specified, SDN uses the Java field name. The default `delimiter` is a dot (`.`).

For example:

~~~java
@CompositeProperty
private Map<String, Object> metadata = new HashMap<>();
~~~

An entry with key `createdBy` will be stored under the property name `metadata.createdBy`.

If declared as:

~~~java
@CompositeProperty(prefix = "meta", delimiter = "_")
private Map<String, Object> metadata = new HashMap<>();
~~~

The `createdBy` entry will be stored as `meta_createdBy`.

Choose a stable prefix that does not collide with other standalone properties on the node or relationship. Changing `prefix` or `delimiter` after data already exists changes the property names the application reads and writes; you will need a data migration plan if you still want to access the old properties.

### Data Types and Limitations

A composite property is not a nested JSON document stored as a single blob. Each entry becomes a separate Neo4j property.

Values must be convertible to property types supported by Neo4j. SDN applies registered converters to each value. Nested maps are not supported by the default composite converter.

This example works well:

~~~java
Map<String, Object> attributes = new HashMap<>();
attributes.put("color", "black");
attributes.put("weight", 1.25);
attributes.put("available", true);
~~~

Whereas a nested `Map` like the following is not supported directly by the default composite converter:

~~~java
Map<String, Object> attributes = new HashMap<>();
attributes.put(
    "dimensions",
    Map.of("width", 10, "height", 20)
);
~~~

If you need to map a complex Java type to multiple properties, you can implement `Neo4jPersistentPropertyToMapConverter` and configure the converter on `@CompositeProperty`. The converter must know how to decompose the object into a `Map` on write and reconstruct the object on read.

### Composite Properties on Relationships

Neo4j allows properties on relationships. Therefore, `@CompositeProperty` can also be used on a field of a class annotated with `@RelationshipProperties`. Entries then become properties of the corresponding relationship, following the same `prefix` and `delimiter` rules.

Example of a `MEMBER_OF` relationship with a flexible group of conditional attributes:

~~~java
@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    @TargetNode
    private Department department;

    @CompositeProperty(prefix = "rule", delimiter = "_")
    private Map<String, Object> rules = new HashMap<>();
}
~~~

When `Membership` is used as the relationship type of a `@Relationship` property, entries in `rules` become properties like `rule_approvalRequired` on the `MEMBER_OF` relationship itself. `Department` remains the target node indicated by `@TargetNode`.

This differs from a dynamic relationship map: a dynamic map selects the relationship type and target node; a composite map adds multiple properties to an already-defined node or relationship.

## 4. Direct Comparison of the Two Mapping Approaches

| Aspect | Dynamic Relationship Map | Composite Property Map |
|---|---|---|
| Annotation | `@Relationship` | `@CompositeProperty` |
| Meaning of key | Relationship type | Property name suffix after prefix |
| Meaning of value | Domain node or collection of domain nodes | Property value |
| Result in Neo4j | Relationships connecting nodes | Multiple properties on the same node/relationship |
| Cypher usage | Traverse edges and target nodes | Read/filter properties |
| Example keys | `KNOWS`, `WORKS_WITH` | `color`, `weightKg`, `source` |
| Java structure | `Map<String, Person>` or `Map<String, Collection<Person>>` | `Map<String, Object>` |
| Creates target nodes? | Yes, values are mapped domain nodes | No |
| Creates relationships? | Yes | No |

Rule of thumb:

- If the `Map` value is a domain node and the key describes the type of link between two nodes, it is a dynamic relationship.
- If the `Map` value is data such as `String`, `Number`, or `Boolean` and the key is just an attribute name, it is a composite property.

## 5. Choosing the Right Model for Business Questions

Consider these two requirements.

**Requirement A: A person can follow, know, or work with other people.**

The application needs to know who the target person is, what the link type is, and be able to traverse from one person to another. This is a graph structure, so a dynamic relationship map is appropriate.

**Requirement B: A product has specifications that vary by item category.**

A product may have color, weight, dimensions, material, or supplier-provided details. These values describe the product itself and do not need to become independent nodes. A composite property map is appropriate.

If a value needs to be shared, independently identified, have its own relationships, or be queried as an entity, consider modeling it as a node. If a relationship needs its own business properties such as start date, status, or role, consider `@RelationshipProperties`. Do not use composite properties as a substitute for a graph model with genuine entities and links.

## 6. Querying and Inspecting Data

### Querying Dynamic Relationships

To find a `Person`'s `KNOWS` links:

~~~cypher
MATCH (p:Person {personId: $personId})
      -[:KNOWS]->
      (friend:Person)
RETURN friend.personId, friend.fullName
~~~

To retrieve all relationship types a `Person` has:

~~~cypher
MATCH (p:Person {personId: $personId})-[r]->(target)
RETURN type(r) AS type, target
ORDER BY type
~~~

### Querying Composite Properties

For a `Product` with prefix `spec` and delimiter `_`, you can read individual properties:

~~~cypher
MATCH (p:Product {sku: $sku})
RETURN p.spec_color AS color,
       p.spec_weightKg AS weightKg,
       p.spec_wireless AS wireless
~~~

You can filter by a specific property:

~~~cypher
MATCH (p:Product)
WHERE p.spec_color = "black"
RETURN p.sku, p.spec_weightKg
~~~

Thus, dynamic relationships are queried via node-relationship-node patterns. Composite properties are queried like ordinary properties on a node or relationship.

## 7. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Dynamic relationship does not create the right type | A fixed `type` was declared in `@Relationship` while intending to use `Map` keys | Remove the fixed `type`; let the `Map` key determine the relationship type |
| Relationship map fails to map target nodes | Value type is not an SDN-managed domain class | Use a properly typed node entity or collection of node entities |
| Expected relationships are missing | `Map` key does not match the relationship type being queried | Check actual keys and `direction` |
| Composite properties are not persisted | `Map` is not annotated with `@CompositeProperty` | Add the annotation to the `Map` field |
| Properties have unexpected names | `prefix` or `delimiter` differs from names used in Cypher | Check `prefix`/`delimiter` configuration and actual property names |
| Saving composite map fails | Value cannot be converted to a Neo4j-supported property type | Use supported data types or register a converter |
| Nested map fails to read/write | Default composite converter does not support nested maps | Flatten the structure or write a custom converter |
| Old data is not read after changing prefix | Property names in the graph have not been migrated | Plan a migration and verify data before and after |

## 8. Practice: A Single Person with Links and Metadata

Create a `Person` with both dynamic relationships and composite properties:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;

    @Relationship(direction = Relationship.Direction.OUTGOING)
    private Map<String, Set<Person>> links = new HashMap<>();

    @CompositeProperty(prefix = "profile", delimiter = "_")
    private Map<String, Object> profileData = new HashMap<>();

    // Constructors, getters, and helper methods omitted.
}
~~~

Create data:

~~~java
Person an = new Person("p-1", "An");
Person binh = new Person("p-2", "Binh");

an.addLink("KNOWS", binh);
an.getProfileData().put("locale", "vi-VN");
an.getProfileData().put("theme", "dark");

people.save(an);
~~~

After saving, inspect in Neo4j:

~~~cypher
MATCH (p:Person {personId: "p-1"})
RETURN p
~~~

And inspect relationships:

~~~cypher
MATCH (p:Person {personId: "p-1"})-[r]->(target:Person)
RETURN type(r), target
~~~

Expected results:

- Node `An` has properties `profile_locale` and `profile_theme`.
- There is a `KNOWS` relationship from `An` to `Bình`.
- Node `Bình` remains a separate node.
- The keys `locale` and `theme` do not create new relationships or nodes.

Self-check:

1. If a dynamic map key is `WORKS_WITH`, what does that key represent in Neo4j?
2. If a composite map key is `locale`, the prefix is `profile`, and the delimiter is an underscore, what is the saved property name?
3. Should `Map<String, Set<Person>>` be mapped with `@Relationship` or `@CompositeProperty`?
4. Why is a `Map<String, Object>` containing a nested `Map` not supported by the default composite converter?

Key answers to know: `WORKS_WITH` is a relationship type; the property is named `profile_locale`; a `Map` holding target nodes is a dynamic relationship; a nested `Map` is not a flat property type supported by the default converter.

## Conclusion

Both dynamic relationship maps and composite property maps use a key-value structure in Java, yet they describe two different parts of the graph.

A dynamic relationship map uses keys to determine relationship types and values to point to target nodes. A composite property map uses `@CompositeProperty` to flatten entries into multiple properties sharing a common prefix on the current node or relationship.

Choose dynamic relationships when the domain requires links between entities and path traversals. Choose composite properties when you need to store a flexible group of attributes on an entity or relationship. Clearly distinguishing these two mapping approaches keeps your domain model clean, makes Cypher readable, and prevents generating a graph structure that contradicts the business meaning.
