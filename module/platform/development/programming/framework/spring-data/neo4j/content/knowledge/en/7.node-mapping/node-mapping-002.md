# Primary Labels, Additional Labels, and Default Naming Conventions

In Neo4j, a node can carry multiple labels at the same time. Labels help categorize nodes and allow queries to select the right group of data, such as `Person`, `Employee`, or `Auditable`. When using Spring Data Neo4j (SDN), labels are also a key part of the mapping mechanism: SDN relies on the primary label to determine which node corresponds to a Java class.

Therefore, when designing a node entity, you need to distinguish three concepts: **primary label** identifies the entity type that SDN maps; **additional labels** describe extra characteristics or roles of the node; **dynamic labels** are a set of labels managed by data at runtime. Understanding the default conventions helps avoid errors when renaming classes, using multiple entities with the same name, or connecting to an existing graph schema.

## 1. Labels in Neo4j and the Role of the Primary Label

A label is a tag attached to a node. A node can have one or more labels, while a relationship has its own relationship type. For example, an employee node can be stored as follows:

```cypher
CREATE (:Person:Employee:Auditable {
    employeeId: "E-104",
    name: "Mai Anh"
})
```

This node simultaneously carries three labels: `Person`, `Employee`, and `Auditable`. The query `MATCH (p:Person)` finds nodes with the `Person` label; the query `MATCH (p:Person:Employee)` only matches nodes that have both labels.

In SDN, the primary label is the main label used to identify the entity type. When an entity is saved through a repository or `Neo4jTemplate`, the written node will have at least the configured primary label. When reading, nodes with the matching primary label will be mapped to instances of that Java class.

The primary label should represent the most specific domain type that the class models. For example, `Employee` is more suitable than `Entity` if the Java class models an employee. Labels that serve as shared classifications, such as `Auditable`, can be additional labels.

## 2. Default Naming Convention of `@Node`

Annotating a class with `@Node` indicates that it is a domain class managed by SDN. If no label is specified, SDN uses the **simple name of the Java class** as the primary label.

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node
public class Movie {

    @Id
    private String title;

    private Integer released;
}
```

With the declaration above, the default label is `Movie`. The package name is not prepended to the label; SDN also does not automatically convert class names to uppercase or `snake_case`. For example, the class `MovieRecord` defaults to the label `MovieRecord`, not `MOVIE_RECORD` or `movie_record`.

If the graph already has labels following a different convention, or if you want to keep the label stable when renaming the Java class, declare the label explicitly:

```java
@Node("Film")
public class Movie {

    @Id
    private String title;
}
```

`value` is an alias for the `labels` attribute in `@Node`, so `@Node("Film")` specifies `Film` as the primary label. You can also write it explicitly as `@Node(labels = "Film")`.

This convention has an important consequence: two Java classes in different packages with the same simple class name will derive the same default label. If they represent two different node types, set an explicit primary label to avoid mapping conflicts.

## 3. Declaring Static Additional Labels

An entity may need multiple fixed labels. SDN lets you declare them using the `labels` attribute of `@Node`. If `primaryLabel` is not specified separately, the first element in the `labels` array is treated as the primary label; the remaining elements are additional labels.

```java
@Node(labels = {"Employee", "Person", "Auditable"})
public class Employee {

    @Id
    private String employeeId;

    private String name;
}
```

In this example, `Employee` is the primary label, while `Person` and `Auditable` are additional labels. The primary label should be the most specific label reflecting the Java class. To avoid relying on element order, you can declare `primaryLabel` separately:

```java
@Node(
    primaryLabel = "Employee",
    labels = {"Person", "Auditable", "Searchable"}
)
public class Employee {

    @Id
    private String employeeId;

    private String name;
}
```

With this syntax, `Employee` is the primary label; `Person`, `Auditable`, and `Searchable` are additional labels. `primaryLabel` clearly expresses the label used to map the class, while `labels` lists the accompanying static labels.

Static labels are part of class metadata, not attributes to vary per instance. Choose additional labels when every node of the entity needs the same label—for example, all employees are `Auditable`. If each employee has a different set of labels depending on business data, consider `@DynamicLabels`.

## 4. Managing Runtime-Mutable Labels with `@DynamicLabels`

`@DynamicLabels` marks a `Collection<String>` property such as `Set<String>` or `List<String>` as the store for additional labels that can vary per entity. When reading a node, SDN collects labels that are not statically declared into this collection. When writing an entity, SDN replaces the set of labels on the node with the static labels plus the contents of the collection.

For example, each employee can be dynamically tagged with `Mentor`, `OnCall`, or `ProjectLead` depending on their assignment:

```java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.DynamicLabels;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Employee")
public class Employee {

    @Id
    private String employeeId;

    private String name;

    @DynamicLabels
    private Set<String> labels = new HashSet<>();

    public void addLabel(String label) {
        labels.add(label);
    }

    public void removeLabel(String label) {
        labels.remove(label);
    }
}
```

When the application calls `addLabel("Mentor")` and then saves the entity, the node can carry both the static label `Employee` and the dynamic label `Mentor`. A Cypher query can use `MATCH (e:Employee:Mentor)` to find employees currently acting as mentors.

An important point is that the collection annotated with `@DynamicLabels` becomes the source of truth for all labels on the node when writing. Labels read from the node that do not belong to the static metadata are placed into the collection; upon saving, SDN writes back the static label set plus that collection. Therefore, if another system adds a label to the node after the entity has been loaded, saving the entity with the stale collection can remove that new label. Do not use `@DynamicLabels` when another application also manages labels on these nodes without a clear synchronization mechanism.

Use dynamic labels for classifications with a finite set of values that are meaningful for querying. If a value has high cardinality, changes frequently, or is effectively descriptive data such as `departmentCode`, `score`, or `createdAt`, store it as a property rather than creating a new label for every value.

## 5. Default Naming Conventions for Properties and Relationships

Labels are not the only component with default conventions. In a `@Node` class, the Java field name is used as the node property name unless configured otherwise. SDN does not automatically convert camelCase to snake_case.

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Employee")
public class Employee {

    @Id
    private String employeeId;

    private String displayName; // default property: displayName

    @Property("display_name")
    private String legalName;   // property in Neo4j: display_name
}
```

Use `@Property` when you need to map to an existing property name in the database or want to maintain a naming convention independent of Java field names. Stay consistent across entities so Cypher queries remain readable and name-mismatch bugs are minimized.

For relationships, declare `@Relationship` to specify the type and direction when the model needs an explicit convention:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Employee")
public class Employee {

    @Id
    private String employeeId;

    @Relationship(type = "REPORTS_TO", direction = Relationship.Direction.OUTGOING)
    private Employee manager;
}
```

In SDN, the default relationship direction is `OUTGOING`. In domain models, explicitly specify `type` and `direction` whenever the relationship name or direction carries important meaning. Naming relationship types is a graph schema convention of its own; do not assume that Java field names are always converted into a relationship type in a specific uppercase format.

The following table summarizes commonly used conventions:

| Java Element | Default or Configuration | Mapping Result |
| --- | --- | --- |
| `@Node` class without label | Simple class name | Primary label, e.g., `MovieRecord` |
| `@Node("Film")` | `value` is an alias for `labels` | Primary label `Film` |
| `@Node(labels = {"Person", "Auditable"})` | First element is primary if `primaryLabel` is not set | `Person` is primary, `Auditable` is an additional label |
| `@Node(primaryLabel = "Employee", labels = {"Person"})` | Explicit primary label specified | `Employee` is primary, `Person` is an additional label |
| Field `displayName` | Java field name | Property `displayName` |
| `@Property("display_name")` | Explicit property name | Property `display_name` |
| `@Relationship(direction = ...)` | Default direction is `OUTGOING` | Relationship direction outgoing from the current node |

## 6. Labels in Entity Inheritance

When a model has a base class and concrete subclasses, declare labels explicitly at each appropriate level. `@Node` is not automatically inherited from a superclass or interface. SDN supports polymorphic models with an abstract base class annotated with `@Node`; the base class's labels are used as additional labels alongside the label of the concrete implementation class.

```java
@Node("Content")
public abstract class Content {

    @Id
    protected String id;

    protected String title;
}

@Node("Article")
public class Article extends Content {

    private String body;
}
```

With this model, the `Article` label identifies the concrete entity type, while `Content` enables querying by the base class. For instance, `MATCH (c:Content)` can find nodes belonging to concrete content types in the hierarchy. Only apply entity inheritance when an "is-a" relationship genuinely exists in the business domain; do not create a superclass merely to group fields that happen to look similar.

## 7. Choosing and Maintaining Labels Safely

When designing labels, you can apply the following guidelines:

1. Choose a primary label that reflects a specific, stable node type, such as `Employee`, `Movie`, or `Department`.
2. Use static additional labels for traits shared across the entire entity type, such as `Auditable` or `Searchable`.
3. Use `@DynamicLabels` when individual nodes need a mutable set of labels and the application controls that entire set.
4. Use properties for variable data or values with many possible variations; do not create new labels for individual codes, names, or measurements.
5. Declare labels explicitly when renaming Java classes, when classes share the same simple name, or when integrating with an existing schema.
6. Keep label capitalization and spelling consistent. Labels in Cypher are case-sensitive, so `Employee` and `employee` are different labels.

Labels only categorize nodes and assist querying. A label by itself does not guarantee that a property is unique or required. If `employeeId` must be unique, you need to declare a uniqueness constraint in Neo4j, for example:

```cypher
CREATE CONSTRAINT employee_id_unique IF NOT EXISTS
FOR (e:Employee)
REQUIRE e.employeeId IS UNIQUE
```

When changing the primary label of an entity that already has data, treat it as a schema change that requires coordinating with existing data, Cypher queries, indexes, and constraints. Changing the annotation in Java alone does not automatically update all labels on existing nodes in the database.

## Conclusion

SDN uses the simple class name as the primary label when `@Node` does not specify a label. You can configure the primary label and static additional labels with `@Node`, while `@DynamicLabels` manages labels that vary per node. Property names default to the Java field names and can be overridden with `@Property`; the default relationship direction is `OUTGOING`. Choosing stable label names, clearly distinguishing static from dynamic labels, and keeping them aligned with the graph schema will make node entity mapping accurate, easy to query, and easy to maintain.
