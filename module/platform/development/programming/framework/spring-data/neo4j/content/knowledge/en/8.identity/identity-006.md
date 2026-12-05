# Generating UUIDs with UUIDStringGenerator

In Spring Data Neo4j (SDN), each node entity needs an identifier property so the repository and mapping mechanism can identify the right entity. Neo4j has its own internal identifier for nodes, but that internal identifier should not become a long-lived application reference code. When you want to use a UUID stored as a property on the node, SDN provides **UUIDStringGenerator**.

This generator is suitable when the application needs a string ID that is independent of Neo4j's internal ID and can be used in APIs, messages, or cross-service references. **UUIDStringGenerator** creates a UUID on the application side while SDN saves the entity; SDN writes that value to the property annotated with **@Id**. This lesson focuses on how to declare the generator, save entities, query by UUID, and maintain consistent identity rules.

## What Does UUIDStringGenerator Solve?

A UUID (Universally Unique Identifier) is an identifier with a very large value space, commonly represented as a 36-character string of hex groups and hyphens, for example:

~~~text
7d9f5a31-8a42-4b0c-9a18-1c5d7e2f4b60
~~~

UUIDs help applications generate identifiers unlikely to collide without requesting sequential numbers from a central database. **UUIDStringGenerator** uses Java's UUID generator and returns a string value for SDN to assign to the entity's identifier property.

Declaring the generator explicitly distinguishes two ways of using IDs:

| Declaration | Meaning |
|---|---|
| **@Id @GeneratedValue** | Uses SDN's default generator, typically tied to the Neo4j-managed internal identifier |
| **@Id @GeneratedValue(UUIDStringGenerator.class)** | Instructs SDN to generate a String UUID and store it in the node's ID property |
| **@Id** without **@GeneratedValue** | The application must supply the ID value before saving |

The UUID is stored as a property on the node, such as **p.id**. Neo4j still maintains the node's internal identifier at the storage layer; the two kinds of identifiers coexist. When a repository uses a UUID as its ID, SDN operations rely on the property annotated with **@Id**.

## Declaring UUIDStringGenerator in an Entity

To use the generator, the identifier property must have type **String** and be annotated with both **@Id** and **@GeneratedValue(UUIDStringGenerator.class)**.

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    private String fullName;
    private String email;

    protected Person() {
        // Required by the Spring Data Neo4j mapping mechanism.
    }

    public Person(String fullName, String email) {
        this.fullName = fullName;
        this.email = email;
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
}
~~~

Key points to note:

- **@Node("Person")** maps the entity to a node with the **Person** label.
- **@Id** specifies the property that SDN uses as the entity identifier.
- **@GeneratedValue(UUIDStringGenerator.class)** specifies the generator that creates a string UUID when the entity is saved.
- **id** has type **String**, matching the value supplied by the generator.
- The creation constructor does not accept an **id** parameter. The application lets the generator assign the ID when saving the entity.

Do not manually assign a UUID to **id** while using this generator. If the application explicitly assigns IDs, remove **@GeneratedValue** and choose an application-managed identity strategy. Avoid combining two ID generation mechanisms on the same property because it makes the identity lifecycle unpredictable.

## Saving an Entity and Receiving the Generated ID

Declare the repository with **String** as the ID type, because the second generic type parameter of **Neo4jRepository** must match the type of the **@Id** property:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmail(String email);
}
~~~

When creating an entity, pass the business properties into the constructor and call **save**:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Person create(String fullName, String email) {
        Person person = new Person(fullName, email);
        return people.save(person);
    }
}
~~~

During **save**, SDN invokes **UUIDStringGenerator** on the application side, then writes the UUID value to the node's ID property. This value can be read from the entity returned by **save**. Therefore, use the returned object to get the ID after saving:

~~~java
Person saved = personService.create("Lan Nguyen", "lan@example.test");

String personId = saved.getId();
if (personId == null || personId.isBlank()) {
    throw new IllegalStateException("Person ID was not generated");
}
~~~

Do not use the ID before the entity is saved. Prior to **save**, the new object does not yet have a generator-assigned **id** value. After saving succeeds, you can use the UUID for lookups:

~~~java
Person person = people.findById(personId)
    .orElseThrow(() -> new PersonNotFoundException(personId));
~~~

With ID type **String**, inherited methods such as **findById**, **existsById**, and **deleteById** accept a string UUID. They do not accept Neo4j's internal ID and do not automatically search by email or business code.

## Protecting Uniqueness with a Constraint

UUIDs have a very low probability of collision, yet the uniqueness rule should still be enforced in the database. Create a uniqueness constraint for the ID property:

~~~cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.id IS UNIQUE;
~~~

This constraint ensures that no two **Person** nodes share the same non-null **id** value. It also protects data when multiple applications or multiple write paths access the database concurrently.

If the node also has a business code, create a separate constraint for that property when business rules require uniqueness:

~~~cypher
CREATE CONSTRAINT person_employee_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.employeeCode IS UNIQUE;
~~~

**id** and **employeeCode** have different meanings. The UUID is the entity's stable technical key; the employee code is a business key that may be used in organizational workflows. Do not use one constraint as a substitute for the other.

Before creating a constraint on existing data, check for nodes missing an ID or having duplicate values. Neo4j will reject creating a uniqueness constraint if existing data violates the rule. For a new database, place constraint statements in migrations or the schema initialization process so development, testing, and production environments use the same rules.

## Querying Entities by UUID

Once you have the UUID, the repository can look up directly with **findById(String id)** inherited from **Neo4jRepository**; there is no need to redeclare this method. If you need to look up by another property, declare a dedicated query method, such as **findByEmail(String email)** in the repository example above.

Usage example:

~~~java
Person person = people.findById("7d9f5a31-8a42-4b0c-9a18-1c5d7e2f4b60")
    .orElseThrow(() -> new PersonNotFoundException("Person not found"));
~~~

Do not convert a UUID into a number or truncate the string to create a shorter key. Keep the generated string value intact and pass it across application layers in the same format.

If using custom Cypher, query by the UUID property:

~~~cypher
MATCH (p:Person {id: $id})
RETURN p;
~~~

In Spring Data Neo4j, parameters for custom queries must be passed through the repository's parameter binding mechanism or **Neo4jClient**. Do not interpolate UUIDs into Cypher strings via string concatenation.

If you want to write an explicit query instead of a derived query method, add the following method to **PersonRepository**. Two imports are used for the annotation and parameter:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("MATCH (p:Person {id: $id}) RETURN p")
Optional<Person> findPersonByUuid(@Param("id") String id);
~~~

The property name in Cypher must match the property stored on the node. If you rename the ID property or use custom mapping, synchronize the Cypher queries and schema accordingly.

## Combining UUIDs with Relationships

When modeling a graph, UUIDs identify individual node entities. Relationships connect those nodes according to domain semantics. SDN manages relationships through properties annotated with **@Relationship**; you do not need to manually embed both nodes' UUIDs into the relationship just for SDN to recognize the endpoints.

Example of a person belonging to a department:

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Department")
public class Department {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    private String name;

    protected Department() {
    }

    public Department(String name) {
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

In the **Person** entity, import **org.springframework.data.neo4j.core.schema.Relationship** and map the relationship to **Department**:

~~~java
@Relationship(type = "WORKS_IN")
private Department department;
~~~

When saving a graph consisting of multiple new entities, SDN handles IDs for the nodes according to the generator declared on each entity. If both **Person** and **Department** use **UUIDStringGenerator**, each node receives its own UUID. If only one entity declares the generator, do not assume the other entity will automatically get a UUID as well.

When properties need to be stored on a relationship, you can use **@RelationshipProperties** and **@TargetNode** following the SDN model. The UUIDs of the start and target nodes still belong to the two entities; relationship identity properties are a separate matter depending on the model type. For a relationship with an independent lifecycle such as a contract or assignment, consider representing that relationship as an intermediate node with its own UUID.

## Using UUIDs Consistently When Writing with Cypher

Repository **save** knows how to invoke the generator declared on the entity. However, hand-written Cypher statements, import scripts, or other services do not automatically run SDN annotations. Those write paths must follow the same identity rules.

If creating nodes directly with Cypher, you can use Neo4j's **randomUUID()** function:

~~~cypher
MERGE (p:Person {employeeCode: $employeeCode})
ON CREATE SET
    p.id = randomUUID(),
    p.createdAt = datetime()
SET
    p.fullName = $fullName,
    p.email = $email
RETURN p;
~~~

Here, **randomUUID()** generates a UUID in the database when the node is newly created. **MERGE** matches on the stable business key to avoid creating a new node when updating a name or email. A constraint on **id** protects the technical identifier property; a constraint on **employeeCode** protects the uniqueness rule of the business code.

Do not generate a new UUID inside the **SET** clause that runs on every update, as that would change the entity's ID and break existing stored references. Only generate the ID when creating the node for the first time. Across write paths combining repositories and Cypher, standardize the ID property name, data type, and creation rules so all entities can be mapped by SDN.

## Testing UUID Generation Behavior

An integration test with a real Neo4j instance or Testcontainers can verify that the generator works with the SDN and Neo4j versions your project uses. The example below illustrates what to assert; Testcontainers configuration and test dependencies are added per project:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;

@DataNeo4jTest
class PersonRepositoryTest {

    @Autowired
    private PersonRepository people;

    @Test
    void generatesDifferentIdsForNewPeople() {
        Person first = people.save(new Person("Lan Nguyen", "lan@example.test"));
        Person second = people.save(new Person("Minh Tran", "minh@example.test"));

        assertThat(first.getId()).isNotBlank();
        assertThat(second.getId()).isNotBlank();
        assertThat(first.getId()).isNotEqualTo(second.getId());

        assertThat(people.findById(first.getId())).isPresent();
        assertThat(people.findById(second.getId())).isPresent();
    }
}
~~~

This test requires an accessible Neo4j database and an appropriate schema. If using a uniqueness constraint, initialize the constraint in the test environment before running the test. Do not merely check that the UUID has 36 characters and conclude the generator works: verify that the ID is written to the node, returned on the entity, and usable for lookups in the repository.

## When Should You Use UUIDStringGenerator?

**UUIDStringGenerator** is suitable when:

- You want the entity's ID property to be of type **String** and generated automatically on save.
- You need an identifier independent of the internal ID of a single Neo4j instance.
- You need to include the ID in APIs, events, or references across application components.
- You want multiple nodes of the same type to be created across concurrent workers without centralized sequence allocation.

Consider the following points:

- String UUIDs take more storage than a small integer; indexes on the ID property also consume corresponding space.
- Random UUIDs do not reflect creation order. Do not use UUIDs as a basis for chronological sorting; store a dedicated timestamp property.
- UUIDs are hard to read and carry no business meaning. If users need a memorable code, store an additional business key.
- **UUIDStringGenerator** generates values on the application side; Neo4j stores the UUID as a property on the node. If writing nodes directly with Cypher, that write path must supply the ID itself, such as via an application parameter or Neo4j's **randomUUID()** function.
- The generator does not replace uniqueness constraints or application data validation rules.

If you need to create the ID before sending a write command or publishing an event, a UUID can be generated in the application layer using **java.util.UUID**. That is a different strategy: the application owns ID creation and the entity uses only **@Id** without **@GeneratedValue**. Do not mix Java-side ID generation with **UUIDStringGenerator** on the same property.

## Migrating an Entity from Internal IDs to UUIDs

If an entity currently uses the default **@GeneratedValue** or numeric IDs, switching to UUIDs must be carried out as a schema and data contract change:

1. **Inventory where the old ID is used.** Locate repositories, Cypher queries, APIs, messages, caches, and integrated systems holding internal IDs or the old ID type.
2. **Add the UUID property to existing data.** Generate a UUID for every node missing a value, ensuring each node retains the same UUID across migration runs.
3. **Check data before adding the constraint.** Ensure no node lacks a UUID and no two nodes share the same UUID.
4. **Create the uniqueness constraint.** Create the constraint on the UUID property after data has been backfilled and verified.
5. **Update the entity and repository.** Change the **@Id** property to **String** with **@GeneratedValue(UUIDStringGenerator.class)** if new nodes will receive UUIDs from SDN; change the repository's generic ID type from the old type to **String**.
6. **Migrate consumers to the new ID.** Update APIs, events, and reference data. You can maintain a mapping from old IDs to UUIDs during the transition period.
7. **Verify before retiring the old ID.** Only remove compatibility mechanisms after all consumers have migrated.

Do not apply the new generator to legacy data and expect SDN to automatically populate UUIDs for all existing nodes. The generator serves ID creation for new entities; legacy data requires an explicit migration. If a node already has an ID property, do not overwrite it with a new UUID on every update.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Declaring an ID property of type **Long** with **UUIDStringGenerator** | Data type mismatches the string UUID | Use **String** for the ID property |
| Forgetting **@GeneratedValue(UUIDStringGenerator.class)** | SDN does not know to use the UUID generator | Declare the generator on the **@Id** property |
| Both assigning an ID manually and using a generator | Inconsistent ID generation rules | Choose a single ID generation mechanism |
| Calling **getId()** before saving a new entity | ID has not been assigned by the generator yet | Read the ID from the entity returned after **save** |
| Repository declares the wrong generic ID type | Find/delete-by-ID operations mismatch the entity | Use **Neo4jRepository<Person, String>** |
| Not creating a uniqueness constraint | Another write path may create duplicate IDs due to bugs or bad data | Create a constraint on the ID property |
| Cypher scripts do not assign the ID property | Nodes do not follow the entity mapping rules | Use **randomUUID()** when creating nodes directly |
| Regenerating UUIDs when updating a node | Old references point to an ID that no longer exists | Generate the ID only on creation and keep it stable throughout the lifecycle |
| Using UUIDs to encode business codes or timestamps | IDs are hard to interpret and lack chronological order | Store business keys and timestamps as separate properties |

## Self-Check

Given a **Person** entity with a **String id** property annotated with **@Id** and **@GeneratedValue(UUIDStringGenerator.class)**, answer the following:

1. Why must the **id** property have type **String**?
2. At what point does a new entity receive its generated ID value?
3. Which generic ID type must the repository declare?
4. Why should a uniqueness constraint be created on the ID property even though UUIDs rarely collide?
5. When creating nodes directly with Cypher, how do you ensure the node still has an ID compatible with the entity?
6. Why should you not regenerate a UUID when updating an existing node?
7. If an API needs a human-readable employee code, should you replace the UUID with the employee code? Explain how to store both values for their separate purposes.

When using **UUIDStringGenerator**, declare the generator explicitly on the **@Id** property, let SDN generate the ID on the application side when saving the entity, and keep that value unchanged throughout the node's lifecycle. Combine a uniqueness constraint, a repository with ID type **String**, and consistent Cypher write rules so identity works reliably across the entire graph data layer.
