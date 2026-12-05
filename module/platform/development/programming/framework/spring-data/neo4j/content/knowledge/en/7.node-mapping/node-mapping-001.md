# Marking Entities with @Node and Discovering Classes in the Mapping Context

## Objectives

After this lesson, you will be able to:

- Explain the role of `@Node` in mapping a Java class to a Neo4j node.
- Identify the default node label and how to specify an explicit label.
- Describe how Spring Data Neo4j discovers domain classes and builds metadata in the mapping context.
- Distinguish between mapping metadata in the application and existing node data in the database.
- Organize entities, identifiers, and repositories for consistent mapping.

## 1. From Java Classes to Neo4j Nodes

In Java, we describe data using classes and objects. In Neo4j, data is stored as nodes, relationships, and properties. Spring Data Neo4j (SDN) needs a set of rules to know which classes represent nodes, which fields represent properties, and how to convert between Java objects and graph data.

For example, a user management application has a `Person` class. When saving a `Person` object, SDN maps it to a node carrying the appropriate label, with properties corresponding to the mapped fields:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;
    private String email;
}
~~~

A saved node can be conceptualized as having the following shape:

~~~cypher
(:Person {
    personId: "person-104",
    fullName: "Nguyen An",
    email: "an@example.com"
})
~~~

Here:

- `Person` is the node label.
- `personId`, `fullName`, and `email` are the properties.
- `Person` in Java is the domain type that SDN uses to convert nodes into objects and vice versa.

Labels help categorize nodes in the graph. Properties store data describing the node. A label is not a table name, and a single node can carry multiple labels in Neo4j. Relationships are used to represent links between nodes.

## 2. Role of the @Node Annotation

`@Node` is a class-level annotation used to mark a domain class to be mapped by SDN as a node. This annotation also allows specifying the primary label that SDN uses when reading and writing the node.

### Using the Default Label

If a class is annotated with `@Node` without specifying a label, SDN uses the class name as the primary label by default:

~~~java
@Node
public class Person {
    @Id
    private String personId;

    private String fullName;
}
~~~

With the class above, the default primary label is `Person`. Therefore, the class name affects how SDN identifies the node if you rely on the default convention.

### Specifying an Explicit Label

You can explicitly set the label using the annotation value:

~~~java
@Node("Customer")
public class Person {
    @Id
    private String personId;

    private String fullName;
}
~~~

The Java class is still named `Person`, but the node is mapped using the primary label `Customer`. This is useful when the class name in source code differs from the graph model's terminology, or when you want to keep the label stable while refactoring the class name.

In SDN versions that have the `primaryLabel` attribute, you can use this attribute name to clearly express the meaning of the primary label:

~~~java
@Node(primaryLabel = "Customer")
public class Person {
    @Id
    private String personId;
    private String fullName;
}
~~~

Use the syntax corresponding to your project's Spring Data Neo4j version. The shorthand `@Node("Customer")` is a common and readable declaration style.

### Choosing Labels Intentionally

Labels are part of the data model. Therefore, choose business-meaningful names, keep naming consistent, and avoid arbitrary changes. Neo4j is case-sensitive with label names; `Person` and `person` are two different labels.

If you rely on the default label, renaming the class can change the label that the application expects. If the label is part of a graph schema shared with other applications or Cypher queries, you should declare the label explicitly to reduce coupling to Java class names.

You should not use the same primary label for multiple domain classes that do not share the same meaning just to reuse a name. When multiple classes map to the same type of node, you need to clearly design how SDN distinguishes the target type when reading data and how queries return that node.

## 3. Node Identity as a Required Part of Entity Mapping

A domain entity requires an identifier property annotated with `@Id`. SDN uses this identifier to recognize the entity during save, update, and load operations.

The example above uses an application-assigned business key:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;

    public Person(String personId, String fullName) {
        this.personId = personId;
        this.fullName = fullName;
    }

    public String getPersonId() {
        return personId;
    }

    public String getFullName() {
        return fullName;
    }
}
~~~

A business identifier such as `personId` can remain stable when data is exchanged across systems, provided the application guarantees uniqueness and manages the identifier's lifecycle.

SDN also supports internal identifiers generated by Neo4j via `@GeneratedValue`:

~~~java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String fullName;
}
~~~

An internal identifier is suitable when the application only needs a technical key to work with nodes inside the database. If stable references from external systems are needed, an application-managed business key is usually easier to control. You should not treat an internal ID as a long-term business identifier.

An important point is that the ID type in the repository must match the type of the `@Id` field. For example, if the entity uses `String personId`, the repository can declare `Neo4jRepository<Person, String>`.

## 4. How Does the Mapping Context Discover Domain Classes?

SDN does not rely on variable names or arbitrary guessing when converting objects. The framework builds metadata describing the domain classes and mapped properties. The component that manages this metadata is called the mapping context; in SDN, the corresponding implementation is `Neo4jMappingContext`.

You can picture the process as follows:

1. Spring initializes the Spring Data Neo4j configuration and the repositories declared in the application.
2. SDN identifies the domain type managed by a repository, for example `Person` in `Neo4jRepository<Person, String>`.
3. The mapping context inspects the domain class and related metadata, including the `@Node` annotation, identifier field, and mapped properties.
4. When encountering a property that references another domain type through a relationship, the metadata of the related type is also examined to describe the object graph.
5. The mapping metadata is used during conversion between Neo4j nodes/relationships and Java objects.

Overview diagram:

~~~text
PersonRepository<Person, String>
              |
              v
      Neo4jMappingContext
              |
              v
    Neo4jPersistentEntity<Person>
              |
       +------+------+
       |             |
       v             v
  @Node label     Persistent properties
       |             |
       +------+------+
              |
              v
     Neo4j entity converter
              |
              v
      Neo4j node / properties
~~~

The mapping context stores information about domain class structure, such as:

- The class mapped as a node and its primary label.
- Which property is the identifier.
- Java property names and their corresponding mapping information.
- The data type of each property.
- Which properties describe links to other domain types.

This metadata is represented through Spring Data's persistent entity and persistent property model. In SDN, the corresponding types are typically `Neo4jPersistentEntity` and `Neo4jPersistentProperty`.

The mapping context is application-side metadata. It is not a replica of Neo4j data, it does not automatically create nodes simply because a class has `@Node`, and it is not a tool that automatically scans every Java class in the entire project and saves them to the database. Nodes are created or updated when the application performs write operations, such as through an appropriate repository or client.

## 5. Where Do Domain Classes Enter the Mapping Context?

In a typical Spring Data Neo4j application, a repository is an important entry point for SDN to learn which domain types to manage.

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {
}
~~~

The declaration above tells SDN that the repository manages the `Person` entity with identifier type `String`. During repository configuration, SDN needs the metadata of `Person` to perform operations such as saving entities, finding by ID, and converting query results into objects.

If an entity has a property linking to another domain type, SDN also needs the metadata of the referenced type to understand the graph structure. For example, a `Person` class may link to `Department`; in that case, both types need to be properly described in the mapping.

~~~java
@Node("Department")
public class Department {

    @Id
    private String departmentCode;

    private String name;
}

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;

    @Relationship(type = "WORKS_IN")
    private Department department;
}
~~~

This example shows that the mapping context must understand both the root domain type and the referenced node type. The `@Relationship` annotation describes the link; the `@Node` annotation on `Department` describes the node type at the other end. Details about relationship mapping will be covered in a dedicated section.

In applications with custom configurations, the initial set of entities can be provided to the mapping context through SDN's configuration mechanism. Most applications using Spring Boot and standard repositories do not need to construct the mapping context manually.

## 6. From Metadata to Repository Operations

Once metadata is ready, the repository can use it to save and read entities:

~~~java
@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    public Person register(String id, String fullName) {
        Person person = new Person(id, fullName);
        return people.save(person);
    }

    public Optional<Person> find(String id) {
        return people.findById(id);
    }
}
~~~

In the `save` operation, SDN relies on the metadata of `Person` to know the node label, the identifier property, and the properties to write. When `findById` returns a result, SDN uses the corresponding metadata to construct a Java object from the retrieved node.

You can also query directly with Cypher and return a node with the matching label:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {personId: $id})
        RETURN p
        """)
    Optional<Person> findPersonNode(String id);
}
~~~

Because the query returns node `p`, SDN can map that node to `Person` based on the metadata and result structure. If the query only returns a single property such as `p.fullName`, the result is a scalar value or an appropriate projection, not a full `Person` entity.

Labels and property names in Cypher must match the graph model used by the entity mapping. For example, the query `MATCH (p:Person ...)` will not find a node that only carries the label `Customer` if it does not have the corresponding `Person` label.

## 7. Distinguishing Three Commonly Confused Concepts

| Concept | Role | Example |
|---|---|---|
| Java domain class | Object type in source code | `Person` |
| Node label | Label classifying nodes in Neo4j | `Person`, `Customer` |
| Mapping context | Metadata helping SDN understand how to map classes and properties | `Neo4jMappingContext` |

A Java class may be named `Person` while mapping to the `Customer` label. The mapping context stores information about this relationship so that converters and repositories can perform reads and writes. It is neither a node nor a label.

You should also distinguish annotations from data persistence operations:

- Adding `@Node` helps SDN recognize how to map the domain class.
- Declaring a repository gives the application an entry point for operations on the entity.
- Calling `save` or executing a write operation is what actually creates or updates data in Neo4j.

Adding an annotation alone does not automatically write a node to the database.

## 8. Common Issues and How to Handle Them

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Repository fails to initialize due to missing entity metadata | Domain type is not discovered or declared incorrectly | Check the repository generic types and the `@Node` annotation |
| Node not found when querying | The label in Cypher differs from the label used by entity mapping | Check actual labels in Neo4j and the value of `@Node` |
| Error saving entity due to missing ID | Entity class does not declare a valid `@Id` field | Check the identifier field and the repository ID type |
| Retrieved entity is missing properties | Properties in the graph do not match mapped names or query does not return the full node | Check property names and Cypher result shape |
| Renaming a class breaks existing queries | The application relies on default labels derived from class names | Declare explicit labels and plan data/query updates |
| Repository uses wrong ID type | Generic ID type does not match the `@Id` field | Compare `Neo4jRepository<Person, String>` against the actual ID field |

When encountering mapping errors, check in this order: whether the domain class is properly annotated, what the primary label is, whether the `@Id` field exists, whether the repository uses the correct domain type and ID type, and finally check the actual data and Cypher queries.

## 9. Practice: Mapping the Person Class

Let's create a simple entity to manage users:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;
    private String email;

    public Person(String personId, String fullName, String email) {
        this.personId = personId;
        this.fullName = fullName;
        this.email = email;
    }

    public String getPersonId() {
        return personId;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }
}
~~~

Declare the repository:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {
}
~~~

Once the application is configured to connect to Neo4j and the repository is initialized, try saving an entity:

~~~java
Person person = new Person(
    "person-104",
    "Nguyen An",
    "an@example.com"
);

people.save(person);
~~~

Verify the node in Neo4j using Cypher:

~~~cypher
MATCH (p:Person {personId: "person-104"})
RETURN p
~~~

The expected result is a node carrying the `Person` label with three properties: `personId`, `fullName`, and `email`. Specific values depend on the data saved by the application.

Self-check:

1. If you remove `@Node("Person")` and use `@Node`, what is the default primary label of the `Person` class?
2. If you change it to `@Node("Customer")`, does the query `MATCH (p:Person)` still match a node carrying only the `Customer` label?
3. Why does the repository have the type `Neo4jRepository<Person, String>` in this example?
4. Does the mapping context automatically create nodes as soon as it reads the `@Node` annotation?

Key takeaways: the default label from the class name is `Person`; a query for the `Person` label does not match a node carrying only the `Customer` label; the repository ID type must match the `@Id` field; the mapping context manages metadata, whereas nodes are only written when the application performs a save operation.

## Conclusion

`@Node` marks a domain class to be mapped as a node and determines the primary label that SDN uses. The class name can become the default label, or the label can be explicitly declared so that the Java model and graph schema remain stable.

Spring Data Neo4j's mapping context manages metadata about entities and properties so that repositories and converters can read and write graph data as Java objects. When building entities, declare labels intentionally, define the `@Id` field with the right type, and ensure repositories, Cypher queries, and Neo4j data share the same label and property model.
