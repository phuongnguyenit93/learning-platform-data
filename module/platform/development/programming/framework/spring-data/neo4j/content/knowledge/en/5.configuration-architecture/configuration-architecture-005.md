# Neo4jMappingContext and Domain Model Metadata

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of `Neo4jMappingContext` in Spring Data Neo4j (SDN).
- Distinguish between entity metadata, property metadata, and relationship metadata.
- Understand how annotations on a Java model are translated into node, label, property, and relationship descriptions.
- Describe how SDN uses metadata to read data from Neo4j and write Java objects to the graph.
- Recognize the boundaries of mapping metadata and how relationship modeling affects the scope of mapped data.

## 1. What Is Domain Model Metadata?

In a Java application, the domain model is typically represented by classes such as `Person`, `Product`, `Order`, or `Company`. Each class has properties and may reference other classes. Neo4j stores those entities as nodes, properties, and relationships.

To convert between the two representations, SDN needs more information than just the Java class name. For example:

- Which node label does the `Person` class correspond to?
- Which property name is the `displayName` field stored under?
- Is the `friends` field a regular property or a relationship?
- What is the relationship's type, direction, and target node type?
- Which property is the ID, and which property is used for optimistic locking?
- When reading a node, which constructor should SDN invoke and how should data types be converted?

The collection of information describing how Java classes correspond to the Neo4j graph is called **mapping metadata**. Metadata describes how the domain model is mapped; it is neither the business data of individual object instances nor a mirror of the entire schema currently existing in the database.

For instance, a `Person` object may correspond to a `(:Person)` node, a `full_name` property, and outgoing `KNOWS` relationships. Metadata lets SDN understand how to create or read that structure without manually writing all conversion code.

## 2. What Does Neo4jMappingContext Do?

`Neo4jMappingContext` is the SDN component that implements Spring Data's `MappingContext` mechanism for Neo4j. It collects, builds, and manages metadata for mapped domain types.

Its role can be understood through three responsibilities:

1. **Discovering domain types:** determining which Java classes are managed as nodes or relationship-properties classes.
2. **Building descriptions:** analyzing annotations, data types, identifier fields, properties, and associations to produce metadata.
3. **Providing metadata:** supplying those descriptions to other SDN components, especially the entity converter and data access APIs.

Key metadata types include:

| Type | Meaning |
| --- | --- |
| `Neo4jPersistentEntity` | Describes a managed domain type, including labels, identifier, properties, and relationships |
| `Neo4jPersistentProperty` | Describes a Java property and how that property participates in mapping |
| `NodeDescription` | Describes a node in the graph, including labels, properties, and outgoing/reachable relationships |
| `RelationshipDescription` | Describes a link between a source node type and a target node type, along with relationship properties if present |

`Neo4jPersistentEntity` extends Spring Data's entity description capabilities and adds Neo4j-specific details. `Neo4jPersistentProperty` adds information about graph properties, IDs, associations, and SDN-specific characteristics.

In a Spring Boot application using standard SDN configuration, the mapping context is configured in the Spring container. Developers primarily declare the domain model and repositories. Creating a custom `Neo4jMappingContext` directly is usually only necessary when specialized mapping configuration is required.

## 3. Annotations That Build Domain Model Metadata

Annotations on classes and properties are a primary source of information for the mapping context to construct metadata.

### 3.1. @Node Identifies Node Types and Labels

`@Node` marks a class as a managed domain type and specifies the label(s) used to map the node:

```java
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    // Mapped properties below
}
```

In this example, the `Person` class is mapped to a node carrying the `Person` label. If no label is declared, SDN uses the simple class name as the primary label.

A class can also use multiple labels:

```java
@Node(labels = {"Person", "Auditable"}, primaryLabel = "Person")
public class Person {
    // ...
}
```

`Person` is the primary label; `Auditable` is an additional label. The primary label should reflect the class's most specific domain type. These static labels are used when SDN reads and writes nodes.

`@Node` is not strictly required in every case to map a POJO, but it is recommended because it helps the mapping context discover and pre-process domain types. Without this annotation, a POJO can still be mapped; metadata may have to be built the first time the object is saved, incurring extra cost on initial use.

### 3.2. @Id and @GeneratedValue Define Identifier Metadata

Every node entity needs an identifier field:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
}
```

Mapping metadata marks `id` as the entity's identifier field. `@GeneratedValue` describes the ID generation strategy. In the example above, SDN uses Neo4j's default internal ID mechanism.

You must distinguish an internal ID field from a regular property on the node. When using an internal ID, that field serves identification and mapping and is not stored as a property named `id` on the node. If you want a UUID or business ID stored as a node property, choose the corresponding ID strategy.

### 3.3. @Property Maps Property Names

By default, the Java field name is used as the property name in Neo4j. `@Property` allows specifying a different name:

```java
import org.springframework.data.neo4j.core.schema.Property;

@Property("display_name")
private String displayName;
```

Metadata records that the Java field `displayName` corresponds to the `display_name` property. This is useful when the application follows Java naming conventions while needing compatibility with existing graph data.

Simple types such as strings, numbers, booleans, dates/times, or types with suitable converters are typically mapped as properties. A field referencing another entity or a collection of entities is treated as an association and should be modeled as a relationship.

### 3.4. @Relationship Describes Associations Between Nodes

`@Relationship` provides the type and direction of a link:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Relationship;

@Relationship(type = "KNOWS", direction = Relationship.Direction.OUTGOING)
private List<Person> friends = new ArrayList<>();
```

Metadata for this property differs from metadata for a regular property:

- The Java field name is `friends`.
- The relationship type in Neo4j is `KNOWS`.
- The relationship direction is `OUTGOING`.
- The target node type is `Person`.
- The Java value is a collection of `Person` objects.

By default, SDN's relationship direction is `OUTGOING`. Declaring the direction explicitly helps readers of the model immediately recognize the link's orientation. The Java field name does not determine the relationship type in Neo4j; the annotation's `type` attribute handles that.

### 3.5. @RelationshipProperties and @TargetNode Describe Data on Relationships

If a relationship carries its own properties, SDN needs metadata for a relationship-properties class:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    private String role;

    @TargetNode
    private Person member;

    protected Membership() {
    }

    public Membership(String role, Person member) {
        this.role = role;
        this.member = member;
    }
}
```

`@RelationshipProperties` marks a class containing relationship metadata. The `role` field is a property on the relationship, while `@TargetNode` identifies the entity at the other end. This class needs exactly one `@TargetNode` field to designate the target node in the context of the relationship.

`@RelationshipId` provides a place to store the relationship's internal identifier so SDN can safely track and update the link. This is technical mapping information, not a business code for the membership.

An entity can declare a collection of this class:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Group")
public class Group {

    @Id
    private String code;

    @Version
    private Long version;

    @Relationship(type = "HAS_MEMBER", direction = Relationship.Direction.OUTGOING)
    private List<Membership> members = new ArrayList<>();
}
```

The metadata now describes a path from `Group` across `HAS_MEMBER` relationships, each carrying a `role` property and pointing to a `Person` node.

## 4. Example of Metadata Built from a Domain Model

Consider the following concise model:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Property("full_name")
    private String name;

    @Relationship(type = "KNOWS", direction = Relationship.Direction.OUTGOING)
    private List<Person> friends = new ArrayList<>();

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
    }
}
```

From this Java class, the metadata can be interpreted as follows:

| Java Element | SDN Metadata Recorded | Representation in Neo4j |
| --- | --- | --- |
| `Person` class | Node type, primary label `Person` | Node with label `Person` |
| `id` field | Identifier, internal generator | Internal ID managed by Neo4j |
| `name` field | Graph property, stored name `full_name` | Property `full_name` |
| `friends` field | Association, type `KNOWS`, outgoing direction, target `Person` | Relationship `KNOWS` connected to a `Person` node |

This example shows that the mapping context does more than just read field names. It distinguishes which fields become properties, which field is the identifier, and which fields describe relationships. This forms the basis for SDN to generate persistence statements and interpret query results.

## 5. How Metadata Is Used During Reads and Writes

The mapping context does not perform every database operation itself. It supplies metadata to the components responsible for conversion.

```mermaid
flowchart TD
    A["Java domain classes and annotations"] --> B["Neo4jMappingContext"]
    B --> C["Neo4jPersistentEntity"]
    B --> D["Neo4jPersistentProperty"]
    C --> E["Neo4jEntityConverter"]
    D --> E
    E --> F["Neo4j Java Driver"]
    F --> G["Neo4j database"]
    G --> F
    F --> E
    E --> H["Mapped Java objects"]
```

When writing data:

1. A repository or `Neo4jTemplate` receives an entity from the application.
2. SDN looks up the metadata corresponding to the entity type.
3. The converter reads the ID, graph properties, and associations from the entity.
4. SDN prepares the data needed for nodes and relationships, and the driver sends the operations to Neo4j.
5. The save result is used to synchronize values generated by the database or ID generator.

When reading data:

1. Neo4j returns records containing nodes, relationships, and properties matching the query.
2. The converter uses metadata to determine the entity type, labels, properties, and associations.
3. SDN converts values to their target Java types and constructs objects via the appropriate constructor or property access mechanism.
4. Relationships are mapped into references or collections according to the domain model.

`Neo4jEntityConverter` is the component that orchestrates conversion between Neo4j records and Java objects. `Neo4jMappingContext` supplies the metadata the converter needs to know which fields to read or write and how to transform them.

## 6. Metadata for Constructors, Data Types, and Conversion

Metadata covers more than labels and relationships. SDN also needs to know how to instantiate Java objects and handle data types.

### Constructors and Immutable Objects

If an entity has multiple constructors, you can use `@PersistenceCreator` to explicitly designate which constructor SDN should prefer when reconstructing entities from data:

```java
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private final String sku;

    @Version
    private Long version;

    private final String name;

    @PersistenceCreator
    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
```

For immutable entities, SDN must match the constructor and its parameters to properties. Parameter names, property metadata, and access mechanisms must align for object instantiation to succeed.

For mutable entities, SDN can use an appropriate constructor and then populate properties via fields, setters, or wither methods depending on how the entity is designed.

### Data Type Conversion

Neo4j has its own native property types. Some Java types are supported directly by SDN; custom types may require converters. `Neo4jConversions` and the conversion service handle converting values between Java types and types supported by the Neo4j Driver.

For example, suppose an application has a `Money` domain type holding an amount and a currency. Rather than assuming Neo4j understands this type natively, you must decide whether to represent it as a simple property, a composite property, or a dedicated node structure. If you choose a converter, it must be registered in the SDN configuration and handle both reading and writing consistently.

Mapping metadata determines which properties need conversion; converters define how values are transformed. These two responsibilities work together but are distinct.

## 7. Metadata Is Not Schema Migration

A common misconception is treating annotations as schema creation commands for Neo4j. In reality, `Neo4jMappingContext` describes how SDN maps Java classes; it does not automatically synchronize the entire database structure to match the domain model.

For example:

- `@Node("Person")` describes the label SDN uses when reading and writing the entity.
- `@Property("email")` describes the mapped property name.
- `@Relationship(type = "KNOWS")` describes the link SDN reads or writes.
- Unique constraints, indexes, and data integrity rules must be managed in Neo4j via Cypher or an appropriate migration tool.

You can create a constraint separately with Cypher:

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (person:Person)
REQUIRE person.email IS UNIQUE
```

This constraint is part of the database schema. The `@Property` annotation does not automatically create a corresponding constraint. Projects should manage schema and mapping metadata as related concerns with separate lifecycles.

Similarly, metadata is not the result of introspecting every existing node in the database. It is formed from the domain types managed by the application. If the database contains labels or properties created by another application, SDN maps only the parts requested by its model and queries.

## 8. Relationships in Metadata Affect Mapping Scope

A relationship field does more than describe how a link is stored. It also affects the object graph structure that SDN reads and writes.

If an entity declares many relationships, SDN may follow links in the model when building the mapped data. Bidirectional models can expand the loaded data scope further than expected. For example, if `Movie` has a list of actors and `Person` also has a list of movies acted in, reading a single movie and continuing to map relationships from actors to other movies can produce a huge object graph.

Therefore, avoid declaring relationships on both sides solely for convenient traversal in every direction. Consider:

- Which side owns updates to the relationship?
- Which use cases actually need to traverse in the reverse direction?
- Do you need to load all linked objects or just a projection of the data?
- Can a custom query be used to bound the results?

Projections and well-scoped queries prevent mapping excessive unnecessary data. The domain model should express relationships that are meaningful for the application, rather than trying to materialize the entire graph inside every object.

## 9. When Do You Need to Care Directly About Neo4jMappingContext?

Most business code does not need to interact directly with the mapping context. Repositories and `Neo4jTemplate` already rely on metadata under the hood. However, understanding this component is useful in several situations:

- **Mapping errors:** checking whether labels, IDs, property names, or relationship directions match the model and the data.
- **Complex entities:** determining why a field is treated as a property, an association, or a type requiring a converter.
- **New domain types:** checking annotations and conversion strategies so SDN can build accurate metadata.
- **Advanced configuration:** when you need to control the initial entity set or customize the mapping context for application requirements.

SDN provides types such as `Neo4jPersistentEntity`, `Neo4jPersistentProperty`, and `NodeDescription` to represent metadata. Some internal SDN schema APIs exist for the framework itself; avoid depending on those internal details in regular business logic because they can change between versions.

If you encounter a mapping error, check in order whether the class is discovered, whether the primary label is correct, whether property names match, whether relationships have the right type and direction, and finally inspect converters or constructors. Checking layer by layer through metadata helps isolate the root cause clearly.

## 10. Self-Check Questions

1. How does mapping metadata differ from node data and database schema?
2. Which two key metadata types does `Neo4jMappingContext` manage?
3. What information do `Neo4jPersistentEntity` and `Neo4jPersistentProperty` describe?
4. How do `@Node`, `@Property`, and `@Relationship` contribute different information?
5. Why does a class annotated with `@RelationshipProperties` require a `@TargetNode` field?
6. How does `Neo4jEntityConverter` use metadata during reads and writes?
7. Why do mapping annotations not automatically replace migrations or unique constraint creation?
8. Why can bidirectional relationship modeling make the mapped data scope larger than intended?

## Conclusion

`Neo4jMappingContext` is the central manager of domain model metadata in Spring Data Neo4j. It constructs entity and property descriptions from Java types and annotations, then supplies those descriptions to converters and data access components.

`Neo4jPersistentEntity` describes nodes, labels, IDs, properties, and relationships; `Neo4jPersistentProperty` describes how each Java property participates in mapping. Annotations such as `@Node`, `@Property`, `@Relationship`, `@RelationshipProperties`, and `@TargetNode` allow the domain model to express graph structures clearly.

When designing an application, keep mapping metadata aligned with the domain model, bound relationships to business needs, and manage indexes and constraints via a dedicated schema workflow. That way, the Java mapping layer and the Neo4j data structure work together cleanly, predictably, and maintainably.
