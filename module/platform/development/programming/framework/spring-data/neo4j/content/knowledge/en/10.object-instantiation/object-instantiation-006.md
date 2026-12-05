# Nullability and Insufficient Data for Constructor Invocation

When Spring Data Neo4j (SDN) reads a node and converts it into a Java entity, the framework must instantiate the object using values extracted from graph data. If the entity is instantiated through a constructor, SDN needs to identify the appropriate constructor and supply values for its parameters.

Problems arise when a property does not exist on the node, evaluates to `null` in the mapped result, or a query returns only partial data while the constructor requires more parameters. A constructor with required parameters whose demands cannot be met by the data can cause materialization to fail. Entity design and queries must agree on required properties, optional properties, and result shapes.

## 1. Why Does a Constructor Need Sufficient Data?

SDN uses entity metadata to instantiate objects from nodes. With constructor-based materialization, constructor parameter names are matched against persistent property names in the Java model. Once the object exists, remaining properties can be assigned via property access mechanisms if the model permits.

For example, an entity has a constructor requiring `id`, `name`, and `email`:

```java
@Node("Person")
public class Person {

    @Id
    private final String id;
    private final String name;
    private final String email;

    public Person(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }
}
```

This constructor expresses that all three values are needed to create a `Person`. If an older node does not have `email`, or a query returns only `id` and `name`, the input data no longer fulfills the contract described by the constructor.

That does not mean every property must exist in Neo4j. It means the entity must clearly define which properties may be absent and the constructor must accept that state, or queries must provide all required values.

## 2. How Does SDN Select a Constructor?

Spring Data follows rules to select a constructor or factory method for instantiating persistent objects. Common cases include:

- If there is only one constructor, Spring Data uses that constructor.
- If there are multiple constructors, the constructor intended for persistence can be annotated with `@PersistenceCreator`.
- If the class has a no-arg constructor and no other constructor choice is specified, Spring Data can use the no-arg constructor and populate properties afterward.
- For Java records, the record's canonical constructor is the instantiation point.

`@PersistenceCreator` belongs to the `org.springframework.data.annotation` package. This annotation explicitly indicates the constructor reserved for mapping when a class has multiple constructors.

```java
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private final String id;
    private final String name;
    private final Integer age;

    public Person(String name) {
        this("generated-by-application", name, null);
    }

    @PersistenceCreator
    public Person(String id, String name, Integer age) {
        this.id = id;
        this.name = name;
        this.age = age;
    }
}
```

The constructor marked with `@PersistenceCreator` is the one SDN uses to build the entity from retrieved data. Shorter constructors can serve object creation in application business logic. Ensure the persistence constructor parameters match persistent properties and their corresponding data types.

For Spring Data to read Java constructor parameter names, enable retaining parameter name metadata during compilation, typically via the `-parameters` option. If parameter names are not preserved, the framework may fail to determine which parameter corresponds to which property. `@PersistenceCreator` selects the constructor; it does not fix parameter names or supply missing data on its own.

## 3. Distinguishing Required and Optional Properties

Neo4j does not store properties with a `null` value as ordinary values; a property absent from a node is normally seen as a missing value during mapping. Therefore, entities must represent attributes that may not yet have data.

In Java, reference types such as `String`, `Integer`, and `Boolean` can hold `null`. Primitive types such as `int` and `boolean` cannot represent an absent state. When data may be missing, use wrapper types to preserve the distinction between an unset value and a default value.

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;
    private Integer age;
    private Boolean verified;
}
```

With this model:

- `name` can be treated as required by business rules.
- `age == null` indicates the age is unknown or the node has no `age` property yet.
- `verified == null` differs from `verified == false`: an unknown status is distinct from a status confirmed as false.

If `int age` is used, the application cannot distinguish an unprovided age from an age of `0` based on the field value alone. Use wrapper types when you need to preserve the semantics of incomplete data.

## 4. Protecting Invariants in Constructors

If a property is genuinely required, validate it where the entity is instantiated. This surfaces invalid data immediately during mapping rather than letting errors propagate into business logic.

```java
import java.util.Objects;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private final String id;
    private final String name;
    private final Integer age;

    @PersistenceCreator
    public Person(String id, String name, Integer age) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.name = Objects.requireNonNull(name, "name is required");
        this.age = age;
    }
}
```

In this example, `id` and `name` are required, whereas `age` may be absent. If a node lacks `name`, the constructor refuses to create the entity. This protects the domain model's invariants, though it also means legacy data must be backfilled or queries must be designed to return all required properties before mapping to `Person`.

Do not make every property required simply because a constructor can accept it. Base requirements on business rules. A profile without a birth date may still represent a valid person; a record without an identifier may not qualify as an entity.

## 5. Incomplete Data Caused by Cypher Queries

A node may contain all properties, yet a custom query only returns part of the data. This is a frequent source of bugs when using `@Query` or `Neo4jClient`.

Query returning a node:

```cypher
MATCH (p:Person {id: $id})
RETURN p
```

Returning `p` gives SDN the node along with its properties to map the entity. In contrast, the following query returns only two values:

```cypher
MATCH (p:Person {id: $id})
RETURN p.id AS id, p.name AS name
```

The second result is a record consisting of `id` and `name`, not a full `Person` node. Attempting to map this record to an entity whose constructor also requires `email`, `age`, or other properties fails to satisfy the constructor contract.

When only partial data is needed, declare a projection or DTO matching the query result. For example, an interface projection:

```java
public interface PersonSummary {
    String getId();
    String getName();
}
```

```java
@Query("""
    MATCH (p:Person)
    WHERE p.active = true
    RETURN p.id AS id, p.name AS name
    """)
List<PersonSummary> findActiveSummaries();
```

A projection describes the exact data the use case needs. It avoids constructing a full entity from a result containing only a few columns. If business logic requires the entity, return the node and let SDN map it using entity metadata.

## 6. Constructor Parameter Names Must Match Java Property Names

During constructor mapping, Spring Data matches parameter names to persistent properties of the entity. Parameter names belong to the Java model and are not always identical to property keys in Neo4j.

For example, suppose an entity declares:

```java
@Property("display_name")
private final String name;
```

The constructor should accept a `name` parameter matching the Java property:

```java
@PersistenceCreator
public Person(String id, String name) {
    this.id = id;
    this.name = name;
}
```

SDN uses the `@Property("display_name")` metadata to read or write the `display_name` key in Neo4j. Do not rename the constructor parameter to `display_name` just because that is the storage key. Keep parameter names aligned with Java properties so mapping can bind them properly.

## 7. Handling Legacy Data and Missing Properties

As applications evolve, entities are often extended with new properties. Pre-existing nodes may not yet have those properties. If a new property is optional, using a reference type and allowing `null` maintains compatibility.

For example, the application adds `nickname` to `Person`:

```java
private String nickname;
```

Older nodes without `nickname` can still be mapped if the entity and constructor permit this value to be absent. If `nickname` is added to the constructor as non-null, a migration step to backfill values or an explicit default strategy is needed.

Do not automatically assign default values to every missing property. `0`, `false`, or an empty string may carry a different business meaning from "unknown." Only use `coalesce` in Cypher or defaults in constructors when that reflects a clearly defined rule.

For example, if business rules define new users as always starting unverified, you can use `coalesce` in a specific query:

```cypher
MATCH (p:Person)
RETURN p.id AS id,
       p.name AS name,
       coalesce(p.verified, false) AS verified
```

This result fits a projection with a `verified` field. If used to map an entity, be certain defaulting to `false` holds true for all legacy data and does not mask an unknown state.

## 8. Nullability in Java, Kotlin, and Validation

Java does not express nullability in its language-level type system. A `String` parameter can still receive `null` in Java unless extra checks exist. Express required-field rules through constructor guards, validation, or nullability annotations used consistently by the project.

Kotlin has nullable and non-nullable types at the language level:

```kotlin
@Node("Person")
data class Person(
    @Id val id: String,
    val name: String,
    val nickname: String? = null
)
```

In this example, `id` and `name` are non-null, while `nickname` is nullable and has a default value. Spring Data supports Kotlin constructors and parameters with default values via Kotlin metadata. However, if the data fails to supply a required non-null parameter, object instantiation still cannot satisfy the type contract. Kotlin default values apply only when a parameter can be omitted through supported instantiation mechanisms; do not assume they replace proper data design.

If using Bean Validation, you can combine `@NotNull` or `@NotBlank` to validate data at application boundaries. Validation does not backfill missing properties in Neo4j; it only catches rule violations when validation runs.

## 9. How to Diagnose Entity Instantiation Failures

When SDN fails to instantiate an entity from a node or Cypher result, inspect in order:

1. **Selected constructor:** How many constructors does the class have? Does the persistence constructor need `@PersistenceCreator`?
2. **Parameter names:** Are parameter names preserved when compiling Java? Do they match Java property names?
3. **Node data:** Do required properties actually exist on the node? Check using Cypher `RETURN properties(p)`.
4. **Result shape:** Does the query return the node (`RETURN p`) or only a subset of columns? Is an entity being constructed from a partial projection?
5. **Nullability:** Does the constructor accept `null` for optional properties? Are primitives used for data that may be missing?
6. **Data types:** Can Neo4j values be converted to the constructor parameter types?
7. **Legacy data:** Have new properties been migrated or given a compatible default strategy?

A quick query to inspect stored properties:

```cypher
MATCH (p:Person {id: $id})
RETURN properties(p) AS storedProperties
```

If the data is complete yet mapping still fails, check the selected constructor and parameter names before changing the schema. If data is genuinely missing, decide explicitly whether the property is optional or requires migration.

## 10. Common Pitfalls

| Scenario | Cause | Resolution |
|---|---|---|
| Mapping breaks when adding a second constructor | Spring Data cannot determine the desired persistence constructor | Mark the intended constructor with `@PersistenceCreator` |
| Constructor unexpectedly receives `null` | Legacy nodes lack the property or query returns missing fields | Clarify required/optional properties and inspect query results |
| Entity uses primitives for optional properties | Primitives cannot represent an absent state | Use wrappers such as `Integer` or `Boolean` |
| Constructor parameter is not mapped | Parameter name mismatches property or parameter metadata is missing | Compile with `-parameters` and use exact Java property names |
| Using an entity for aggregate results | Query returns scalars or partial columns instead of a full node | Use an interface projection or DTO |
| Default values hide unknown data | `0`, `false`, or empty strings are treated as real data | Only set defaults when backed by a clear business rule |

## 11. Self-Check

1. When does an entity need `@PersistenceCreator`?
2. Why must constructor parameters match Java property names?
3. What is the difference between a nonexistent property and a property with a default value of `false`?
4. Why is `Integer` better suited than `int` when age may not yet be provided?
5. When Cypher returns only `id` and `name`, why should you use a projection instead of mapping to a full entity?
6. If a new property is required but legacy nodes lack it, how should it be resolved?

Designing nullability and constructors together helps SDN instantiate entities from the graph predictably. Let constructors reflect true model invariants, use nullable types for optional data, and choose projections when queries provide only partial information.
