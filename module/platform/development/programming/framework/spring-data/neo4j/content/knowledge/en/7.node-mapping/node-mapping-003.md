# Defining Properties with `@Property`

In Spring Data Neo4j (SDN), a node property is mapped from a Java field or property to a node property key in Neo4j. By default, SDN uses the Java property name as the property key name. When the name in the Java model needs to differ from the name stored in the graph, you can declare `@Property` to specify the target key name.

For example, an application may use `fullName` in Java while storing the data under the key `full_name` in Neo4j. The `@Property("full_name")` annotation describes this mapping. Renaming the key does not rename the Java field, node labels, or relationship structure.

## 1. What Problem Does `@Property` Solve?

A Java model usually favors the language's naming conventions, whereas a Neo4j graph may already use a different naming convention. Common scenarios include:

- Java uses camelCase, while property keys in the graph use snake_case.
- The application needs to stay compatible with data created by another system.
- Property names in the domain model are clearer than legacy keys in the database.
- Multiple application components need to share a stable key convention, even if Java field names are refactored.

`@Property` decouples the property name in source code from the key name stored on the node. This lets you rename a Java field while keeping the key in the graph unchanged, as long as you update references in source code and any affected queries accordingly.

## 2. Syntax and Mapping Behavior

The annotation belongs to the package `org.springframework.data.neo4j.core.schema`:

```java
import org.springframework.data.neo4j.core.schema.Property;

@Property("full_name")
private String fullName;
```

In this example:

- `fullName` is the property name in Java.
- `full_name` is the property key used by SDN when reading or writing the node.
- The data type remains `String`; `@Property` does not change the data type.

If `@Property` is not declared, SDN defaults to mapping the property by its Java name. For instance, the field `active` is normally stored under the key `active`. When you want to specify a key name explicitly, place `@Property("key_name")` directly on the property to be mapped.

## 3. Example Entity with Multiple Property Keys

Suppose the graph stores a `Person` node with keys `full_name`, `email_address`, and `active`. The entity can be declared as follows:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Person")
public class Person {

    @Id
    private String id;

    @Property("full_name")
    private String fullName;

    @Property("email_address")
    private String email;

    private boolean active;

    protected Person() {
    }

    public Person(String id, String fullName, String email, boolean active) {
        this.id = id;
        this.fullName = fullName;
        this.email = email;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public boolean isActive() {
        return active;
    }
}
```

`@Node("Person")` specifies the node label. `@Property("full_name")` and `@Property("email_address")` specify two custom keys. The `active` property has no annotation, so it uses the default name.

A corresponding node in Neo4j can look like this:

```cypher
CREATE (:Person {
    id: 'person-1001',
    full_name: 'Nguyen An',
    email_address: 'an@example.com',
    active: true
});
```

`@Property` only describes how a property is mapped. It does not create nodes on its own, declare labels, or create relationships. Those responsibilities belong to other parts of the SDN model and data persistence operations.

## 4. Using Mapped Properties in Repositories

For derived queries, the property name in the repository method name is the Java property name. SDN relies on mapping metadata to generate queries targeting the corresponding key in Neo4j.

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByFullName(String fullName);

    Optional<Person> findByEmail(String email);

    @Query("""
        MATCH (p:Person)
        WHERE p.full_name = $name
        RETURN p
        """)
    List<Person> findPeopleByStoredName(@Param("name") String name);
}
```

`findByFullName` references the Java property `fullName`; at execution time, SDN uses the key `full_name` per the `@Property` declaration. Similarly, `findByEmail` uses the key `email_address`. You do not need to rename the method to `findByFull_name`.

For custom Cypher queries written manually with `@Query`, such as `findPeopleByStoredName` in the example above, you must use the actual key name in Neo4j. `p.full_name` is the node's property key. Writing `p.fullName` looks for a different key and will not match data stored as in the example above. Clearly distinguish Java property names from database key names in manual queries.

## 5. Verifying Data Directly with Cypher

You can verify the mapping by reading the node in Neo4j Browser or a Cypher runner:

```cypher
MATCH (p:Person {id: 'person-1001'})
RETURN p.full_name, p.email_address, p.active;
```

The expected result consists of three values corresponding to `fullName`, `email`, and `active` in the entity. To inspect all property keys present on the node, run:

```cypher
MATCH (p:Person {id: 'person-1001'})
RETURN properties(p) AS personProperties;
```

Use this verification query when integrating with legacy data or renaming fields. It helps detect cases where the application accidentally writes a new key while the old key remains on the node.

## 6. `@Property` Does Not Create Indexes or Constraints

`@Property` only specifies the key name used in mapping. This annotation does not automatically create indexes, uniqueness constraints, or data validation rules in Neo4j.

If the application frequently looks up people by email and needs to ensure emails are unique, manage constraints using Cypher or an appropriate schema migration tool. For example:

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email_address IS UNIQUE;
```

The key in the constraint must be `email_address`, because that is the name stored in the graph. The Java field name `email` does not appear in Neo4j schema syntax.

Similarly, when optimizing queries by `full_name`, the index must also be created on the actual stored key:

```cypher
CREATE INDEX person_full_name IF NOT EXISTS
FOR (p:Person)
ON (p.full_name);
```

Consider frequent queries, data size, and execution plans before creating indexes. Do not create indexes on every property, because every index incurs storage and update overhead.

## 7. Data Types and Property Values

Neo4j stores properties as value types supported by the database, such as strings, numbers, booleans, date/time values, and lists of compatible values. `@Property` does not turn an arbitrary Java object into a child node or a relationship.

When a Java property has a type that Neo4j does not support directly, configure the appropriate Spring Data conversion mechanism to convert the domain type into a property type supported by the driver and Neo4j. Renaming a key with `@Property` and converting data types are two separate responsibilities.

If the data represents an independent entity or a connection between nodes, model it with `@Node` and `@Relationship`. Do not pack graph-structured data into a single field expecting `@Property` to generate the corresponding graph structure.

Neo4j does not store a property with a `null` value as a regular property value. In Cypher, assigning `null` to a key removes that key from the node. Therefore, when updating entities with null properties, understand your application's write behavior so you do not confuse a missing key with an empty value.

## 8. Common Mistakes

| Scenario | Cause | How to Fix |
|---|---|---|
| Repository derived query finds no data | Method uses a Java property name that does not match the model or has a misconfigured mapping | Check the Java field and `@Property`, then inspect the data on the node |
| Manual Cypher returns empty results | Query uses `p.fullName` when the actual key is `full_name` | Use the exact Neo4j key in the Cypher query |
| Data appears under two different keys | Part of the application writes `fullName`, another part writes `full_name` | Standardize the mapping and migrate old data if needed |
| Expecting the annotation to create an index | Confusing mapping metadata with the Neo4j schema | Create indexes or constraints via migrations/schema management |
| Placing a complex Java object on `@Property` | Assuming the annotation automatically maps objects into nodes or relationships | Use custom conversion for an appropriate value type or model separate nodes/relationships |

When renaming a key in a system that already holds data, plan a data migration. Changing only the annotation can cause the application to read the new key while existing nodes still have only the old key. A safe migration must identify the old key, the new key, how values are transferred, when queries are updated, and compatibility during deployment.

## 9. Workflow for Applying `@Property`

When adding or changing the mapping of a property, follow these steps:

1. Identify the node label and property key currently stored in Neo4j.
2. Choose a Java field name that fits the business domain model.
3. Add `@Property("key_name")` if the Java field name differs from the key in the graph.
4. Test derived queries using the Java property name and manual Cypher queries using the Neo4j key.
5. Check indexes, constraints, and other applications reading or writing that key.
6. Test saving and reloading an entity, and check `properties(node)` to verify the actual keys.

## 10. Self-Check

1. For a Java field `fullName` annotated with `@Property("full_name")`, which key is used on the Neo4j node?
2. When writing `findByFullName`, do you use the Java field name or the database property key name?
3. When writing manual Cypher, why might the condition `p.fullName = $name` fail to find the node?
4. Does `@Property` automatically create indexes or uniqueness constraints? Where do you manage those elements?
5. If you rename a key from `full_name` to `display_name`, what data and queries need to be reviewed?

Once you understand the difference between Java property names and Neo4j property keys, you can use `@Property` to keep your source code model clean while staying compatible with the graph data structure.
