# Business-Assigned IDs and Corresponding Uniqueness Constraints

In many systems, an entity's identifier is already issued by the business domain or an upstream system. For example, a customer has a `customerCode`, an employee has an `employeeNumber`, a product has a `sku`, and a person in a movie catalog has a `personId` provided by the content management system. When persisting these entities to Neo4j with Spring Data Neo4j (SDN), the application can use that code directly as the node's ID.

A business ID must be stable, assigned before saving, and unique within the scope defined by the business rules. On the Java side, annotate that field with Spring Data Commons' `@Id` without using SDN's `@GeneratedValue`. On the Neo4j side, create a uniqueness constraint on the corresponding label and property so the database enforces uniqueness even when multiple processes write concurrently.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on node modeling, identity mapping, and safe graph data management. The examples use `Person` with a `personId` issued by a business system.

## 1. What Is a Business ID?

A business ID is an identifier that carries meaning in the business domain or is issued by an authoritative system. Examples:

| Entity | Example Business ID | Characteristics |
|---|---|---|
| Person | `P-1042` | Profile code issued by a directory system |
| Customer | `CUS-00871` | Customer code used in a CRM |
| Product | `SKU-CHAIR-042` | Item code in a product management system |
| Movie | `MOV-1999-001` | Movie code from a content data source |

Business IDs typically have the following characteristics:

- Created by an authoritative system or business process.
- Have clear formatting rules and uniqueness scope.
- Do not change when descriptive properties change, such as a person's name or a movie title.
- Passed consistently across APIs, services, and integrated systems.

Do not use a name, email, or mutable property as an ID merely because it currently appears unique. For example, `Person.name` can collide or change over time; a separately managed `personId` is usually more suitable for identifying a node.

## 2. Distinguishing a Business ID from Neo4j's Internal ID

Neo4j manages internal identifiers for nodes and relationships. Internal IDs serve internal database data management, but should not be treated as stable business codes to store in external systems or expose in APIs. Deleting and recreating nodes, migrating data, or changing storage layouts can make assumptions about internal IDs unsafe.

A business ID is an application-managed property, such as `personId = "P-1042"`. When mapped with SDN, this property can simultaneously serve as the Java entity's ID. That approach lets the application look up nodes by business code without depending on the internal ID.

| Criterion | Neo4j Internal ID | Business ID |
|---|---|---|
| Creation source | Neo4j | Business system or process |
| Meaning | Internal database identifier | Identifier within the business domain |
| Management | Database | Application and business rules |
| Use in APIs/integrations | Should not be depended upon | Suitable if designed to be stable |
| Uniqueness constraint | Managed internally by the database | Requires declaring a constraint on the business property |

## 3. Mapping Pre-Assigned IDs in Spring Data Neo4j

For business-issued IDs, use `@Id` and omit `@GeneratedValue`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    @Version
    private Long version;

    private String name;
    private Integer born;

    public Person(String personId, String name, Integer born) {
        this.personId = personId;
        this.name = name;
        this.born = born;
    }

    public String getPersonId() {
        return personId;
    }

    public String getName() {
        return name;
    }
}
```

In this example:

- `@Node("Person")` maps the class to a node with the `Person` label.
- `@Id` comes from `org.springframework.data.annotation.Id` and marks the entity identifier field.
- `personId` is assigned by the business logic before calling the repository.
- There is no `@GeneratedValue`, because SDN does not need to generate this code.
- `@Version` is Spring Data Commons metadata used for optimistic locking and also helps Spring Data detect the new state of an entity while the object-typed version field is still `null`.

With default mapping, the property name in Neo4j matches the Java field name, so the node has the `personId` property. If a different property name is needed, SDN's `@Property` can specify the storage name explicitly; in that case, the uniqueness constraint must use the exact actual property name in Neo4j.

The repository declares an ID type matching the `@Id` field type:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

The application can construct an object with the pre-assigned code and save it:

```java
Person person = new Person("P-1042", "Nguyen An", 1992);
personRepository.save(person);
```

`findById("P-1042")` looks up the entity by the ID field mapped by SDN. Make sure the code is validated, normalized, and non-blank before creating the entity.

### 3.1. Notes on Detecting New Entities

With self-assigned IDs, the `@Id` field already has a value even before the first save. Spring Data's default new-entity detection mechanism can rely on the ID value; therefore, a non-`null` ID may cause the entity to be treated as already existing. Without proper new-state configuration, a `save` operation might follow the update path instead of creating a new node.

In the example above, `@Version` uses the object type `Long` and remains `null` before the first save. Version-based new-state detection can determine that the entity has not been persisted yet; SDN manages the version value during writes and uses it to detect concurrent updates. Do not manually assign or increment the version in business logic.

Another option is to implement `Persistable<ID>` and provide `isNew()` according to the entity lifecycle. This approach fits when the application has custom new-state management rules, but you must ensure the `isNew` flag transitions properly after saving and when loading the entity from the database. Do not rely solely on a boolean flag initialized to `true` without a mechanism to update its state after persistence.

## 4. Creating Uniqueness Constraints in Neo4j

`@Id` helps SDN identify the entity's identifier field, but it does not replace a uniqueness constraint in the database. Create a constraint on the exact label and property used by the entity:

```cypher
CREATE CONSTRAINT person_person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personId IS UNIQUE;
```

This constraint ensures that no two nodes with the `Person` label share the same non-`null` `personId` value. Neo4j creates a backing index for the uniqueness constraint, making lookups by that property more efficient.

A constraint's scope is tied to its label. For example, `Person.personId = "P-1042"` and `Movie.movieId = "P-1042"` can coexist if the two labels have separate constraints; they belong to different entity types. If the business requires global uniqueness across multiple node types, design a shared identifier domain or model that rule with an appropriate data architecture.

Create constraints once through a controlled migration or schema deployment process. Do not run constraint creation statements on every request. If the database already contains duplicate data, constraint creation will fail; inspect and clean up the data before applying the constraint.

### 4.1. Checking Data Before Creating a Constraint

Find duplicate `personId` values:

```cypher
MATCH (p:Person)
WHERE p.personId IS NOT NULL
WITH p.personId AS personId, count(*) AS occurrences
WHERE occurrences > 1
RETURN personId, occurrences
ORDER BY occurrences DESC;
```

Check for nodes missing the code:

```cypher
MATCH (p:Person)
WHERE p.personId IS NULL
RETURN count(p) AS peopleWithoutBusinessId;
```

A uniqueness constraint does not force every node to have the property. Nodes missing `personId` do not violate a uniqueness constraint, so the application must validate required codes at the business layer. If your Neo4j edition and version support node key or property existence constraints, you can also use those constraint types to enforce property presence.

## 5. IDs Unique per Tenant or Source System

Not every ID is unique across the entire system. For example, two tenants might both issue the code `A-100`, or two source systems might both issue `P-001`. In such cases, the actual business key is a combination of multiple properties, such as `(tenantId, externalId)` or `(sourceSystem, sourceId)`.

Neo4j supports uniqueness constraints across multiple properties:

```cypher
CREATE CONSTRAINT person_tenant_external_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.externalId) IS UNIQUE;
```

This constraint guarantees that no two `Person` nodes share the same combination of values. However, a uniqueness constraint allows properties to be missing or `null`; if existence is also mandatory, check node key/property existence constraint support in the Neo4j edition being deployed.

An SDN repository has a single `@Id` field as the entity identifier. If the business key is composite, do not arbitrarily mark `externalId` alone as `@Id` when it is only unique per tenant. You can create a single normalized key, such as `personKey` derived from the tenant and source code, use it as `@Id`, and still keep `tenantId` and `externalId` as separate properties for business queries. Alternatively, use custom queries by both properties instead of assuming a single component is a global ID.

When constructing a composite key as a string, use an unambiguous encoding rule. Concatenating with an arbitrary delimiter can cause collisions if a component also contains that delimiter. You can use a deterministic UUID generated from the normalized pair of values, or a length-prefixed format with clear rules.

## 6. Using MERGE with Business IDs

`MERGE` is suitable when looking up a node by business ID or creating it if it does not exist yet:

```cypher
MERGE (p:Person {personId: $personId})
ON CREATE SET
    p.name = $name,
    p.born = $born
ON MATCH SET
    p.name = $name,
    p.born = $born
RETURN p;
```

`$personId`, `$name`, and `$born` are parameters. The `MERGE` pattern contains only the stable identity key `personId`; descriptive properties are updated separately. This avoids accidentally creating a new node when a name or birth year changes.

If mutable properties are included in the `MERGE` pattern—such as `MERGE (p:Person {personId: $personId, name: $name})`—a call with a new name might fail to match the existing node and lead to a uniqueness conflict or unintended data creation. Clearly define which properties actually constitute identity.

`MERGE` gives the statement pattern-based upsert semantics, but it does not replace a uniqueness constraint. The constraint is the final safeguard at the database level, especially critical when multiple requests or services can write the same ID concurrently. Use both `MERGE` and constraints to protect uniqueness at both the query and storage layers.

## 7. Combining Repository and Constraints

A repository using a `String` ID can provide basic lookup operations:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByName(String name);
}
```

Example service receiving a business-issued ID:

```java
@Service
public class PersonService {

    private final PersonRepository personRepository;

    public PersonService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public Person registerPerson(String personId, String name, Integer born) {
        if (personId == null || personId.isBlank()) {
            throw new IllegalArgumentException("personId is required");
        }

        Person person = new Person(personId, name, born);
        return personRepository.save(person);
    }
}
```

This is a condensed example; constructors, getters, transaction configuration, and business error handling must be completed for the application. If an ID already exists, the business logic must decide whether it is a valid update request, a duplicate submission that should return the existing record, or a conflict that should raise an error. Do not silently overwrite data just because `save` was called.

When using `save` with self-assigned ID entities, check the new-entity detection strategy as discussed earlier. If the application wants to upsert by ID via Cypher, you can declare `@Query` on the repository or use `Neo4jClient`; map the result to the appropriate type and manage transactions consistently.

## 8. ID Design Principles

1. **Choose an authoritative issuing source.** Each ID type needs a responsible issuer so services do not independently generate colliding codes.
2. **Keep codes stable.** Do not use display names, mutable emails, or descriptive properties as keys if the business does not guarantee they are immutable.
3. **Normalize before storing.** Standardize casing, whitespace, Unicode, prefixes, and legacy code handling. Neo4j compares property values by stored type and value; inconsistent normalization can produce multiple visually similar codes.
4. **Create constraints at the right scope.** Use the label and properties matching the model; if an ID is only unique per tenant or source, use a composite uniqueness constraint or a single key constructed from the full scope.
5. **Check for nulls and legacy data.** A uniqueness constraint does not automatically require the property to exist on every node; inspect and clean data before rollout.
6. **Use parameters and MERGE by key.** Do not concatenate user input into Cypher strings and do not put mutable properties into the identity pattern.
7. **Handle conflicts intentionally.** When a constraint rejects a duplicate write, translate the error into an appropriate business outcome such as a conflict or returning the existing record.
8. **Do not confuse node IDs with relationship IDs.** If a relationship has its own business code, model that code as a property on the relationship and design constraints according to your Neo4j version's capabilities; SDN's `@RelationshipId` is internal metadata, not inherently a business code.

## 9. Practice Exercises

1. Design a `Person` entity with a `String` `personId` issued by a directory system; map it with `@Id` and without `@GeneratedValue`.
2. Create a uniqueness constraint for `Person.personId` and explain why `@Id` in Java does not automatically replace a constraint in Neo4j.
3. Write Cypher queries to find duplicate `personId` values and nodes missing `personId` before rolling out the constraint.
4. Write a `MERGE` on `personId`, then update `name` and `born` without including those two properties in the identity pattern.
5. Design a key for the case where two tenants both have `externalId = "A-100"`; compare a composite constraint with a single `personKey`.
6. Explain the role of `@Version` when the ID is assigned before saving and state the alternative option using `Persistable`.

When finished, you should be able to distinguish business IDs from internal IDs, map self-assigned IDs onto SDN entities, create properly scoped constraints, and write safe upsert queries. This is the foundation for Spring Data Neo4j repositories and services to maintain consistent node identity when data arrives from multiple sources or is updated concurrently.
