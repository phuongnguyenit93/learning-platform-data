# Detecting New Entities and the Role of @Version with Self-Assigned IDs

When calling `save()` in Spring Data Neo4j (SDN), the framework needs to determine whether the entity represents a new node or an existing node. This decision directly affects how SDN writes data: creating a new node or updating an existing one.

With application-assigned IDs, the identifier field usually already has a value as soon as the object is created. Relying solely on the ID could cause SDN to treat that entity as already existing even when the node has not yet been created in Neo4j. The `@Version` property solves this situation while also providing an optimistic locking mechanism to detect concurrent updates.

## 1. Why Does SDN Need New-Entity Detection?

Consider a `Person` entity with an application-assigned ID:

~~~java
@Node("Person")
public class Person {
    @Id
    private String id;

    private String name;
}
~~~

The application can construct the object with an ID right from the start:

~~~java
Person person = new Person("person-100", "An");
personRepository.save(person);
~~~

Before calling `save`, the object already has `id = "person-100"`, yet the corresponding node may not exist in the database yet. SDN needs to know whether to perform a create or an update operation. This is the concept of *entity state detection* (or new-entity detection).

In Spring Data, the state detection strategy usually prioritizes the property annotated with `@Version` if the entity has one. If there is no version property, the framework falls back to the ID:

| Entity | Default State Detection |
| --- | --- |
| Has a reference-typed `@Version` with value `null` | New entity |
| Has `@Version` with a non-null value | Existing entity |
| No `@Version`, ID is `null` | New entity |
| No `@Version`, ID is non-`null` | Existing entity |

This rule explains why self-assigned IDs require attention: a non-`null` ID at instantiation does not prove that the node already exists in Neo4j.

## 2. The Problem with Self-Assigned IDs Without @Version

If an entity uses an application-assigned ID and has no version property, the already populated ID causes the entity to be recognized as existing. When `save` is called, SDN may take the update-existing-node path. If the node has not been created yet, the outcome is not the creation the application intended; depending on the query and version, the update may affect zero nodes or result in an error when processing the outcome.

Avoid querying the database before every save to guess the state if it can be solved cleanly via state detection. Checking before writing also introduces a window between the two operations during which another request could modify the data.

## 3. Using @Version with Self-Assigned IDs

Declare a version property using Spring Data's `@Version` annotation. With self-assigned IDs, a reference type such as `Long` allows a `null` state to signify a new entity:

~~~java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Version
    private Long version;

    public Person(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public Long getVersion() { return version; }
    public void setName(String name) { this.name = name; }
}
~~~

When creating a new object, `id` already has a value while `version` remains `null`. SDN uses the version property to recognize the new entity and execute a node creation operation. After saving, SDN manages the initialized version in the entity. When the entity is read back, `version` has a value and is used on subsequent updates.

Repository usage example:

~~~java
Person person = new Person("person-100", "An");
Person created = personRepository.save(person);

created.setName("An Nguyen");
Person updated = personRepository.save(created);
~~~

Do not manually set `version` to an arbitrary value before saving. Let SDN manage the version property. If a new entity has a non-`null` version, the framework may consider it already existing, defeating new-entity detection.

`Long` is used in the example because it provides an explicit `null` state. With primitive version types, there is no null state; the newness detection strategy may rely on the type's default value. For entities using self-assigned IDs, a nullable reference type represents the initial state more clearly.

## 4. @Version Also Provides Optimistic Locking

`@Version` does more than detect new entities. For existing entities, SDN uses the current version to control concurrent updates. This mechanism is commonly called optimistic locking.

Suppose two requests concurrently read a node with `version = 3`:

1. Request A reads the entity at version 3.
2. Request B also reads the entity at version 3.
3. Request A updates and saves successfully; the version is incremented to 4.
4. Request B still holds the stale object at version 3 and attempts to save.
5. SDN detects that the version in the database no longer matches the version Request B read, so B's update is rejected.

As a result, Request B's change does not silently overwrite Request A's newer change. The application can handle the conflict by reloading the latest data, merging changes according to business rules, and retrying if appropriate.

When a version mismatch is detected, Spring Data typically throws an error in the `OptimisticLockingFailureException` hierarchy. Handle the error at the business or API layer to return an appropriate conflict response rather than retrying indefinitely automatically.

## 5. Uniqueness Constraints for Business IDs

Self-assigned IDs are often business codes such as `person-100`, customer codes, or application-generated UUIDs. To ensure no two nodes with the same label share the same code, create a uniqueness constraint in Neo4j:

~~~cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (person:Person)
REQUIRE person.id IS UNIQUE
~~~

This constraint is enforced by the database, protecting data even when multiple application instances create nodes concurrently. `@Version` and uniqueness constraints solve two different problems:

- `@Version` supports entity state detection and version-based update conflict detection.
- A uniqueness constraint prevents multiple nodes with the same label from sharing the same business ID property value.

Do not confuse a business ID with Neo4j's internal ID. For models that need stable identification across deployments or cross-system exchanges, use an application-managed identifier property and create an appropriate constraint.

## 6. Comparing Ways to Detect New Entities

| Approach | Suitable When | Considerations |
| --- | --- | --- |
| ID generated by SDN/Neo4j and initially `null` | Application accepts IDs generated upon save | ID is only available after the entity is created; choose a generator fitting the model |
| Application-assigned ID combined with `@Version` | ID is needed right at object creation and optimistic locking is desired | Keep version `null` for new entities; do not update version manually |
| Implementing `Persistable` | Custom new-state detection rules exist beyond ID/version | Must accurately manage the `isNew()` flag after creation and loading |

With self-assigned IDs, `@Version` is usually the preferred option because it solves both newness detection and concurrent update protection. `Persistable` is an alternative when the application needs custom new-state control rules; do not add this mechanism if a version property already meets the requirements.

## 7. Notes When Using Custom Cypher Queries

Entity save operations through a repository or template apply SDN's mapping and version mechanisms. With custom Cypher queries that write nodes directly, do not assume every statement automatically performs optimistic locking like a standard entity save operation.

For example, if a statement directly updates a versioned node, the business logic must check the expected version and increment it atomically. An illustrative Cypher form:

~~~cypher
MATCH (person:Person {id: $id})
WHERE person.version = $expectedVersion
SET person.name = $name,
    person.version = person.version + 1
RETURN person.id AS id, person.version AS version
~~~

If no node matches the version, the query returns no records. The application must interpret that case as a conflict or missing entity according to business rules. For custom queries in `@Query`, `Neo4jClient`, or `Neo4jTemplate`, verify how version is handled in the SDN version in use and implement explicit checks if the statement bypasses standard entity persistence.

## 8. Testing New State and Concurrent Updates

At minimum, test the following cases:

1. **Creating with a self-assigned ID:** instantiate an entity with an ID and `null` version, call `save`, and verify the node is created and the version is initialized.
2. **Re-saving a created entity:** modify a property and save again, verifying the node is updated and the version changes.
3. **Existing ID:** try creating another entity with the same business ID; the uniqueness constraint must prevent duplicate data.
4. **Concurrent updates:** load the same entity in two transactions, save the first transaction, then try saving the stale copy from the second transaction; confirm an optimistic locking error is detected.
5. **Custom Cypher:** if the application has direct write statements, verify that the queries handle versions and conflict scenarios as designed.

When testing optimistic locking, use two independent entity instances that both read an initial version. Saving a single object sequentially does not simulate two concurrent requests updating the same entity.

## 9. Self-Check Exercises

1. Why can an entity with a non-`null` self-assigned ID be recognized as an already existing entity?
2. When an entity has `@Version` and `version` is currently `null`, how does SDN interpret the entity's state?
3. How does `@Version` differ from a uniqueness constraint?
4. Describe the scenario where two requests both read version 3 and explain why one update must be rejected.
5. Why should you not manually reset `version` before each `save()` call?
6. If using custom Cypher to update a versioned node, what logic must be added to detect conflicts?

Upon completing this lesson, you should be able to distinguish node identification IDs from update-state control versions, apply `@Version` to entities with self-assigned IDs, and understand how optimistic locking protects data against concurrent updates in Spring Data Neo4j applications.
