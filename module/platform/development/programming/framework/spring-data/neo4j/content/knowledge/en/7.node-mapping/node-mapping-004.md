# Distinguishing SDN, Spring Data Commons, and JPA Annotations

When mapping a Java model to Neo4j, several annotations share the same names as annotations in JPA or Spring Data Commons. Choosing the wrong import can prevent Spring Data Neo4j from recognizing metadata, cause it to ignore mapping configuration, or treat the entity differently from what you intended. Therefore, when reading an entity class, you need to distinguish **graph structure annotations**, **shared Spring Data annotations**, and **JPA relational model annotations**.

In the **SPRING_DATA_NEO4J** module, the goal is to build a graph data layer using node entities, relationships, repositories, and Cypher. This lesson uses a movie–actor model with `Person`, `Movie`, and the `ACTED_IN` relationship to show which annotations belong to Spring Data Neo4j (SDN), which belong to Spring Data Commons, and which are strictly for JPA.

## 1. The Three Annotation Groups and Their Responsibilities

| Group | Role | Typical Examples |
|---|---|---|
| Spring Data Neo4j | Describes graph structure and how nodes, relationships, and properties map | `@Node`, `@Relationship`, `@RelationshipProperties`, `@TargetNode`, `@Property`, `@GeneratedValue` |
| Spring Data Commons | Shared metadata across multiple Spring Data modules such as identity, versioning, constructors, and auditing | `@Id`, `@Version`, `@Transient`, `@PersistenceCreator`, `@CreatedDate` |
| JPA / Jakarta Persistence | Describes relational entities, tables, columns, foreign keys, and table associations | `@Entity`, `@Table`, `@Column`, `@ManyToOne`, `@OneToMany`, `@JoinColumn` |

The first two groups work together to map Java objects into Neo4j. JPA annotations serve relational storage models; they do not replace SDN's graph annotations.

## 2. Spring Data Neo4j-Specific Annotations

SDN uses annotations in the `org.springframework.data.neo4j.core.schema` package to express node and relationship structures.

| Annotation | Meaning in SDN |
|---|---|
| `@Node` | Marks a class as a node model; can specify node labels |
| `@Relationship` | Maps a Java property to a relationship, including type and direction |
| `@RelationshipProperties` | Marks a class describing a relationship with its own properties |
| `@TargetNode` | Points to the node at the other end of the relationship inside a relationship-properties class |
| `@RelationshipId` | Marks the internal identifier SDN uses for a mapped relationship |
| `@Property` | Specifies the property name in a node or relationship when the Java name differs from the name in Neo4j |
| `@GeneratedValue` | Specifies the identifier generation mechanism for a node when used with `@Id` |
| `@DynamicLabels` | Maps a dynamic set of labels on a node when the model needs to manage labels beyond the primary label |

For example, `Person` is a node with an outgoing `ACTED_IN` relationship to `Movie`. The relationship holds a `roles` property because roles depend on the person–movie pair:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Property("full_name")
    private String name;

    @Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
    private List<ActingCredit> actingCredits = new ArrayList<>();
}

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;
    private Integer released;
}

@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long relationshipId;

    private List<String> roles;

    @TargetNode
    private Movie movie;
}
```

The imports in this example highlight a common point of confusion: `@Id` comes from Spring Data Commons (`org.springframework.data.annotation.Id`), whereas `@GeneratedValue`, `@Node`, and the relationship annotations come from SDN. There is no JPA `@Entity` here. `@Node("Person")` already identifies this as a node with the `Person` label.

`@Relationship` declares the type `ACTED_IN` and the outgoing direction from `Person` to `Movie`. The `ActingCredit` class allows storing `roles` on the relationship; `@TargetNode` points to the `Movie` node. If you only mapped a list of `Movie` without a relationship-properties class, the application would have no Java field to represent the `roles` property on the relationship.

`@RelationshipId` enables SDN to identify the relationship during mapping. It is not the business key of the credit and should not be exposed as a public identifier in an API. Similarly, do not assume a Neo4j-managed internal ID is a stable business identifier. If the system needs a meaningful code or one exchanged with external systems, design a separate business key or UUID.

## 3. Shared Annotations from Spring Data Commons

Spring Data Commons provides metadata reused across many Spring Data modules. SDN understands and uses several of these annotations when mapping nodes.

| Annotation | Package | Usage with SDN |
|---|---|---|
| `@Id` | `org.springframework.data.annotation.Id` | Marks the identifier property of the node |
| `@Version` | `org.springframework.data.annotation.Version` | Supports optimistic locking to detect updates based on stale versions |
| `@Transient` | `org.springframework.data.annotation.Transient` | Excludes a property from persistence mapping |
| `@PersistenceCreator` | `org.springframework.data.annotation.PersistenceCreator` | Specifies the constructor or factory method used when instantiating objects from data |
| `@CreatedDate`, `@LastModifiedDate` | `org.springframework.data.annotation` | Stores creation and update timestamps when auditing is configured |
| `@CreatedBy`, `@LastModifiedBy` | `org.springframework.data.annotation` | Stores the creating and modifying actor when auditing and an auditor provider are configured |

### 3.1. @Id and @GeneratedValue

`@Id` marks the identifier field that Spring Data uses for the node. In SDN, this annotation belongs to Spring Data Commons. `@GeneratedValue` accompanies it when you want SDN to generate an identifier using a configured generator:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;
}
```

Do not confuse SDN's `@GeneratedValue` with JPA's `jakarta.persistence.GeneratedValue`. They share the same name but belong to two different persistence mechanisms. If using an application-assigned ID, configure the ID type and generator appropriate for the SDN version in use; do not add JPA annotations just to generate keys.

### 3.2. @Version for Optimistic Locking

`@Version` is a Spring Data Commons annotation. On supported entities, SDN uses the version property to control concurrent updates. When a process attempts to write based on an outdated version, optimistic locking can detect the conflict rather than silently overwriting another process's changes.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    @Version
    private Long version;

    private String title;
}
```

The version field is managed by the persistence mechanism. You should not increment this field manually in business logic. Verify conflict behavior and how the application handles exceptions in integration tests.

### 3.3. @Transient and Persistence Constructors

Spring Data Commons' `@Transient` marks a property that is not persisted as part of the entity. For example, `displayName` can be computed from other properties:

```java
import org.springframework.data.annotation.Transient;

public class PersonView {

    private String name;

    @Transient
    private String displayName;
}
```

This example only illustrates the meaning of the annotation; in an SDN entity, place it on the property of the corresponding `@Node` class. `@PersistenceCreator` is useful when a class has multiple constructors and you need to specify which constructor Spring Data uses when instantiating objects from retrieved data. Constructor parameters must be mappable from the properties provided by persistence.

Auditing annotations such as `@CreatedDate` or `@LastModifiedDate` only take effect when auditing is enabled and properly configured. Adding the annotation to a field does not automatically populate values if the application has not set up auditing.

## 4. JPA Annotations: For Relational Models

JPA (Jakarta Persistence) describes how Java objects map to relational tables. A JPA class typically uses `@Entity`, `@Table`, `@Column`, `@Id`, and relationship annotations such as `@ManyToOne` or `@OneToMany`.

The example below is a JPA model illustrating a relational database setup:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.List;

@Entity
@Table(name = "person")
public class PersonJpa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id")
    private Long id;

    @Column(name = "full_name")
    private String name;

    @OneToMany(mappedBy = "person")
    private List<ActingCreditJpa> actingCredits;
}
```

In JPA, `@OneToMany` describes an association between relational entities; `mappedBy` points to the property owning the association on the other entity. That association is stored using a foreign key or join table depending on the model. In Neo4j, the link between `Person` and `Movie` is an actual relationship in the graph, with a type and direction. SDN describes it with `@Relationship`, and edge properties are modeled with `@RelationshipProperties`.

| Modeling Intent | Spring Data Neo4j | JPA |
|---|---|---|
| Declare a persisted entity | `@Node` | `@Entity` |
| Customize label or property name | `@Node("Person")`, `@Property("full_name")` | `@Table`, `@Column` |
| Identifier | Commons `@Id` and SDN `@GeneratedValue` when needed | `jakarta.persistence.Id` and `jakarta.persistence.GeneratedValue` |
| Link between two entities | `@Relationship(type = "ACTED_IN")` | `@ManyToOne`, `@OneToMany`, `@ManyToMany`, `@OneToOne` |
| Properties on a link | `@RelationshipProperties`, `@TargetNode` | Associative entity or appropriate JPA relational structure |
| Ignore a property | Commons `@Transient` | `jakarta.persistence.Transient` |

There is no one-to-one substitution between every annotation across the two ecosystems. For example, `@Relationship` is not merely another way to write `@OneToMany`: it describes a relationship with a type and direction in the graph. Data loading, relationship management, and saving changes also follow each store's model.

## 5. Easily Confused Annotation Names and Correct Imports

Some annotations share the same simple name but belong to different packages. Java distinguishes them by their fully qualified names, so an IDE may auto-import a syntactically valid annotation that is wrong for the persistence store in use.

| Short Name | Import to Use in an SDN Entity | Commonly Mistaken Import |
|---|---|---|
| `@Id` | `org.springframework.data.annotation.Id` | `jakarta.persistence.Id` |
| `@GeneratedValue` | `org.springframework.data.neo4j.core.schema.GeneratedValue` | `jakarta.persistence.GeneratedValue` |
| `@Version` | `org.springframework.data.annotation.Version` | `jakarta.persistence.Version` |
| `@Transient` | `org.springframework.data.annotation.Transient` | `jakarta.persistence.Transient` |

When reviewing an entity class, inspect the imports and confirm the package of each annotation. If two annotations with the same simple name must be used in the same file, Java does not allow simple imports for both; you can use the fully qualified name where needed or separate the persistence models into distinct classes for clearer code.

## 6. Common Mistakes and How to Fix Them

### Wrong: Using a JPA Entity for a Neo4j Node

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Movie {

    @Id
    private Long id;

    private String title;
}
```

The class above is annotated with JPA metadata. SDN does not use `@Entity` to recognize nodes, and JPA `@Id` is not the identifier annotation SDN expects.

### Right: Using SDN and Spring Data Commons Metadata

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;
}
```

This class is recognized by SDN as a `Movie` node; `@Id` is the Spring Data Commons annotation and `@GeneratedValue` is the SDN annotation. Other fields are mapped as properties according to SDN's mapping rules unless customized with metadata.

### Wrong: Using a JPA Relationship to Describe a Neo4j Edge

```java
@OneToMany(mappedBy = "person")
private List<Movie> movies;
```

`@OneToMany` does not declare the relationship type `ACTED_IN` or the edge direction in Neo4j. Use SDN metadata instead:

```java
@Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
private List<Movie> movies;
```

If the edge has a `roles` property, replace `List<Movie>` with a list of a class annotated with `@RelationshipProperties`, containing `@TargetNode Movie` and a `roles` field.

## 7. When an Application Uses Both Neo4j and a Relational Database

A Spring application may need both Neo4j and a relational database. In that case, each store has its own repositories, configuration, and mapping metadata. For example, `PersonGraph` can be a `@Node` used with `Neo4jRepository`, while `PersonRecord` is an `@Entity` used with a JPA repository.

Separating persistence classes per store usually clarifies responsibilities and avoids mixing up annotations, repositories, or relationship rules. If you intentionally share a single class across multiple stores, configure repository scanning and mapping very explicitly, and write tests for reading and writing on each store. Never add both `@Node` and `@Entity` just to see which framework picks up the class.

`@Transactional` must also be understood in light of the application's transaction configuration. This annotation belongs to Spring Framework, not JPA or SDN schema metadata. When multiple transaction managers exist, explicitly specify the appropriate transaction manager for Neo4j or JPA operations to avoid accidentally joining the wrong transaction.

## 8. Checklist Before Finalizing an SDN Entity

- The node class is annotated with `@Node` and a label matching the graph model.
- The identifier field uses `org.springframework.data.annotation.Id`; any generator uses SDN's annotation.
- Node properties follow SDN property rules; `@Property` is used when renaming keys.
- Relationships are declared with `@Relationship` specifying an explicit type and direction.
- Relationships with their own properties are modeled using `@RelationshipProperties` and `@TargetNode`.
- Commons annotations such as `@Version`, `@Transient`, or auditing annotations are imported from the right package and used only when needed.
- No JPA annotations such as `@Entity`, `@Column`, `@ManyToOne`, or `@JoinColumn` are used to describe Neo4j mapping.
- If the project uses both stores, repositories and transaction managers are configured separately, with integration tests for each store.

## 9. Self-Check Exercises

1. Why does an SDN entity use `org.springframework.data.annotation.Id` instead of `jakarta.persistence.Id`?
2. How do `@Node` and `@Entity` differ in purpose?
3. When do you need `@RelationshipProperties` instead of just declaring `List<Movie>` on `Person`?
4. Which annotation specifies the node at the other end of a relationship?
5. Does `@Version` belong to Spring Data Commons or JPA? What problem does SDN use it to solve?
6. Why can't `@OneToMany` replace `@Relationship(type = "ACTED_IN")`?
7. If an application uses both Neo4j and PostgreSQL, why should models and repositories be kept separate per store?

Once you can answer these questions and verify package imports in source code, you will avoid most errors caused by mixing metadata across SDN, Spring Data Commons, and JPA. Choosing the right annotations keeps your Java model aligned with Neo4j nodes and relationships while keeping the data layer consistent with Spring Data Neo4j's goals.
