# Distinguishing Numeric Internal IDs, `elementId`, and Property-Stored IDs

In Neo4j, a node or relationship can be identified by a database-assigned internal ID, by the `elementId()` string, or by an application-managed property. All three values can help locate a graph element in a given context, yet they differ in stability guarantees and intended use.

With `SPRING_DATA_NEO4J`, choosing the right identifier type directly affects how `@Id` is declared, how the framework maps entities, how `MATCH`/`MERGE` queries are written, and whether references survive data updates or migrations. The key rule is: internal IDs serve the database's management of elements; property-stored identifiers serve the application's model and business domain.

## 1. Three Types of Identifiers at Three Different Layers

Suppose the graph contains a `Person` node:

```cypher
CREATE (p:Person {id: 'person-7f2a', name: 'An'})
RETURN p, id(p) AS internalId, elementId(p) AS elementId;
```

An illustrative result might contain three values:

| Value | Illustrative Example | Managed By | Meaning |
|---|---|---|---|
| Numeric internal ID | `42` | Neo4j | Numeric technical identifier for a node or relationship |
| `elementId` | `"4:...:42"` | Neo4j | String technical identifier, replacing the legacy representation in modern queries |
| Property ID | `"person-7f2a"` | Application stored on the node | Stable key to identify `Person` according to application rules |

The values above are only examples to distinguish the concepts. Do not infer structure, ordering, length, or ID generation rules from the `elementId` string returned by Neo4j.

### Numeric Internal ID: `id(n)`

Neo4j assigns a numeric internal ID when creating a node or relationship. In older Cypher, it could be read with `id()`:

```cypher
MATCH (p:Person)
RETURN id(p) AS internalId, p.name AS name;
```

This ID is under Neo4j's management. It is not a business code and is not stored as a regular node property. Neo4j can reuse internal IDs after old elements are deleted; therefore, a number that once represented one person may represent a different element later.

In modern Neo4j versions, `id()` is marked deprecated and replaced by `elementId()`. If you are maintaining legacy queries, treat `id()` as a signal to review, especially if that value was stored in an external system or used in long-lived URLs.

### `elementId(n)`: String Internal ID

Neo4j provides `elementId()` to return an element identifier as a string:

```cypher
MATCH (p:Person)
RETURN elementId(p) AS elementId, p.name AS name;
```

`elementId()` applies to both nodes and relationships. This value is guaranteed to be unique across nodes and relationships within the same DBMS for the scope of a single transaction. Outside that transaction, Neo4j does not guarantee that the same string will continue mapping to the same element. Consequently, do not store `elementId` in another system as a durable key or treat it as a business identifier.

You may use `elementId()` in a short-lived operation when passing an element reference between steps of the same transaction. However, if you need to reference a person across multiple requests, sessions, or over a long period of time, use an application-managed property ID.

### Property-Stored ID

The application can store an ID on the node such as `id`, `personId`, `externalId`, or `uuid`:

```cypher
MATCH (p:Person {id: $personId})
RETURN p;
```

This property is actual data on the node. Neo4j does not automatically guarantee its uniqueness just because the property is named `id`; the application needs to create an appropriate constraint. Once backed by a unique constraint, a property ID can be used stably in APIs, events, logs, cross-service links, and queries.

An ID property can be self-assigned by the application, sourced from an upstream system, or generated as a UUID. Choose a value that does not change over the entity's lifecycle. Do not use a display name, list position, or mutable email as a primary key unless the business guarantees they are immutable and unique.

## 2. Comparing Scope and Usage

| Criterion | Numeric Internal ID (`id()`) | `elementId()` | Application Property ID |
|---|---|---|---|
| Data type | Integer | String | Neo4j-supported property type, usually string |
| Issued by | Neo4j | Neo4j | Application or source system |
| Stored as a node property | No | No | Yes |
| Uniqueness guarantee scope | Within the database and transaction per element type; numbers can overlap between nodes and relationships | Across nodes and relationships within the DBMS, within transaction scope | According to constraints and business rules set by the application |
| Stable for long-term reference | No | No | Yes, if the application preserves it and enforces uniqueness |
| Suitable usage | Legacy code compatibility, technical diagnostics | Temporary references within a transaction | APIs, integrations, entity identity, and business queries |

Both Neo4j-issued IDs are database implementation details. Even though `elementId()` is a more modern string form that replaces `id()` in Cypher, it still does not become a business key. Changing a value from a number to a string does not change the stability guarantees of that identifier.

## 3. How Does Spring Data Neo4j Map `@Id`?

In Spring Data Neo4j, `@Id` marks the property that the framework uses to identify an entity. Combined with `@GeneratedValue`, the property type and generator determine where the ID comes from.

### Using a Neo4j-Assigned Internal ID

For a numeric internal ID, you can declare `Long` with `@Id` and `@GeneratedValue`:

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

In the default configuration, Spring Data Neo4j uses the database-assigned internal ID. The Java `id` property does not correspond to an `id` property on the node. Because the ID does not exist prior to saving, the wrapper type `Long` is more useful than primitive `long`: a `null` value indicates that the entity has not been assigned an ID yet.

After saving, use the entity returned by the repository to obtain the assigned ID:

```java
Person saved = personRepository.save(new Person("An"));
Long internalId = saved.getId();
```

This snippet assumes the class has a constructor accepting `name` and a `getId()` getter; the boilerplate is omitted to focus on the ID semantics. Do not put this `internalId` into API contracts or long-lived reference tables if the system requires stable identity across deletions, recreations, or data migrations.

### Using `elementId` via a Generated `String` Property

In Spring Data Neo4j on Neo4j 5 and later, a `String` property combined with `@Id` and `@GeneratedValue` maps to `elementId`:

```java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private String id;

    private String name;
}
```

This property is likewise not stored as an `id` property on the node. Spring Data Neo4j uses it as a technical identifier to track the entity. Even though the Java type is `String`, this value still carries the lifecycle limitations of `elementId()`; it is not an application-generated UUID and should not be used as a long-lived identifier.

Therefore, when reading an entity class with `String id`, inspect the accompanying annotations. A standalone `@Id` and `@Id @GeneratedValue` have different storage meanings.

### Using an Application-Assigned Property ID

If you want the ID stored as a property on the node, declare `@Id` without `@GeneratedValue`, and supply the value before saving:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    public Person(String id, String name) {
        this.id = id;
        this.name = name;
    }
}
```

Generate the ID at the application layer, for example:

```java
String personId = java.util.UUID.randomUUID().toString();
Person person = new Person(personId, "An");
Person saved = personRepository.save(person);
```

In this case, the `id` property is written to the node and can be queried with Cypher. Because the ID value is determined by the application, it can stay stable when data is exported, imported, or moved to another database, provided the migration process preserves that property.

If you want to use a different property name in Neo4j, you can combine `@Id` with `@Property`:

```java
@Id
@Property("personKey")
private String id;
```

Here Java still accesses the `id` field, while the node stores the key under the name `personKey`.

### Using an External Generator While Still Storing a Property

Spring Data Neo4j can use `UUIDStringGenerator` to generate UUIDs on the application/framework side. This is an external ID outside the database and is stored as a property on the node:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    private String name;
}
```

The key difference lies in the generator: default `@GeneratedValue` uses an internal ID; specifying `UUIDStringGenerator` generates an external ID and stores it as a property. If using UUIDs, verify which generator is configured so you do not mistake an `elementId` string for a UUID.

## 4. Creating Constraints for ID Properties

`@Id` helps Spring Data Neo4j identify entities during mapping. For the database to enforce property uniqueness when multiple requests or application instances write concurrently, create a unique constraint in Neo4j.

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.id IS UNIQUE;
```

If the key is named `personKey`, the constraint must reference that exact property:

```cypher
CREATE CONSTRAINT person_key_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personKey IS UNIQUE;
```

When an ID is only unique within a tenant scope, you can use a composite unique constraint:

```cypher
CREATE CONSTRAINT person_tenant_key_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.externalId) IS UNIQUE;
```

When using a composite key, every `MATCH` or `MERGE` query must pass all components to identify the right entity. A constraint can only be created when existing data satisfies the uniqueness condition; resolve duplicate records before applying it.

## 5. Writing Queries by ID Type

### Querying by Property ID

This is the appropriate approach for business use cases:

```cypher
MATCH (p:Person {id: $personId})
RETURN p;
```

Create or update by the same key:

```cypher
MERGE (p:Person {id: $personId})
ON CREATE SET p.name = $name
ON MATCH SET p.name = $name
RETURN p;
```

A unique constraint on `Person.id` lets Neo4j enforce the rule that one ID corresponds to at most one `Person` node.

### Querying by `elementId`

To illustrate querying by `elementId`, you can write:

```cypher
MATCH (p)
WHERE elementId(p) = $elementId
RETURN p;
```

Use this only when the reference is created and consumed within the same transaction or for temporary diagnostic purposes. Do not use `elementId` as a key in URLs, queue messages, relational tables in other services, or data that must persist across multiple transactions.

### Reviewing Legacy Queries Using `id()`

Legacy queries might use:

```cypher
MATCH (p:Person)
WHERE id(p) = $internalId
RETURN p;
```

`id()` is deprecated in modern Cypher. If only a temporary in-transaction identifier is needed, consider `elementId()`. If the query serves business logic or long-term references, switch to a property ID and create a unique constraint. Do not mechanically replace `id(p)` with `elementId(p)` without updating parameter types and evaluating the value's lifecycle scope.

## 6. Which ID Should You Choose for Each Scenario?

| Scenario | Option to Consider | Reason |
|---|---|---|
| Simple internal entity with no need to expose an identifier | Internal ID via `@Id @GeneratedValue` | Simple configuration, managed by database |
| Need a Neo4j string identifier within the same transaction | `elementId()` | Easy to pass across short-lived processing steps |
| API requiring a stable ID across multiple requests | Application-assigned property ID | Independent of the database's physical ID |
| Multiple services referencing the same entity | UUID or external key stored as a property | Shareable across messages, APIs, and other databases |
| Data synchronized from a source system | External ID with a unique constraint | Preserves the link to the source record |
| Key unique only within a tenant | Composite property key and composite unique constraint | Accurately reflects the business uniqueness scope |

Not every entity must have a UUID. Choose based on the data's lifecycle and integration boundaries. If an entity exists solely for internal processing and needs no long-term external reference, an internal ID may suffice. If the ID leaves the database or is stored elsewhere, an application-managed property ID is the better choice.

## 7. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| API returns an ID, and a subsequent request cannot find the node | API uses an internal ID or `elementId` as a long-lived key | Use a stable property ID and query by property |
| `@Id` has a value, but the node has no `id` property | Field is declared with `@GeneratedValue`, so it is an internal technical ID | Check the generator; remove `@GeneratedValue` if you want the assigned ID stored as a property |
| A `String id` is mistaken for a UUID | `@Id @GeneratedValue` uses `elementId` on Neo4j 5+ | Check the generator; use `UUIDStringGenerator` or manually assigned IDs if a UUID property is required |
| `MERGE` creates extra nodes for the same person | Pattern uses the wrong key or the property ID lacks a unique constraint | Choose a stable key, clean duplicate data, and create a unique constraint |
| Legacy queries report deprecation warnings | Uses the Cypher `id()` function | Replace with `elementId()` for temporary references or a property ID for business logic |
| Wrong reference after deleting and recreating a node | Internal IDs can be reused; `elementId` has no cross-transaction mapping guarantee | Use an application-managed property ID |

When migrating from internal IDs to property IDs, plan the data migration: add the property to existing nodes, ensure unique values, create the constraint, update repositories and Cypher queries, and then switch APIs or messages to the new ID. You cannot simply change a Java field type and expect old internal IDs to automatically become durable property IDs.

## 8. Self-Check

1. Why can a numeric ID assigned by Neo4j be reused after a node is deleted?
2. What type does `elementId()` return, and what is the scope of its uniqueness guarantee?
3. In Spring Data Neo4j, what is the difference between `@Id` and `@Id @GeneratedValue`?
4. Why is `String id` with `@Id @GeneratedValue` not synonymous with a UUID stored in a property?
5. Which constraint must be created to ensure `Person.id` is unique?
6. If another service needs to store a `Person`'s ID in a message to query again the next day, which identifier type should be chosen?

Understanding the three ID types helps avoid coupling to Neo4j storage internals. In Spring Data Neo4j, inspect both the data type and the annotations to tell whether `@Id` maps an internal ID, `elementId`, or a property ID. When an identifier must survive across transactions and system boundaries, let the application manage a stable property ID and let a unique constraint enforce uniqueness in the database.

## References

- [Spring Data Neo4j — Handling and provisioning of unique IDs](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/mapping-ids.html)
- [Neo4j Cypher Manual — Scalar functions: `elementId()` and `id()`](https://neo4j.com/docs/cypher-manual/current/functions/scalar/)
