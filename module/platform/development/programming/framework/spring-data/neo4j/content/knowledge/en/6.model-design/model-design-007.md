# Designing Stable IDs, Uniqueness Constraints, and Shared Data

In a Spring Data Neo4j application, the same user, customer, or product may be referenced from many parts of the graph. If every time we create a relationship we generate a new node for the same entity, the data becomes fragmented: updates on one node do not automatically appear on the other, count queries can produce wrong results, and managing access permissions becomes difficult.

Designing stable identifiers, uniqueness constraints, and node-sharing strategies ensures each entity has a clear identity in the graph. Spring Data Neo4j maps that identity via `@Id`, while Neo4j enforces uniqueness at the database layer using constraints. For data shared by multiple entities, we create a single representative node and link to it with relationships suited to the business context.

## 1. Why are stable IDs needed?

An ID is a value used to identify an entity across multiple reads, writes, and updates. A good ID should satisfy these characteristics:

- **Unique:** does not collide with the ID of another entity within its defined scope.
- **Stable:** does not change when a name, email, address, or descriptive property changes.
- **Reusable:** the application can use the same ID when syncing data, handling duplicate messages, or referencing the entity from another system.
- **Clearly scoped:** if the ID is only unique within one tenant or one source system, the model must express that namespace.

For example, a user name `Nguyen Van An` is not a good ID because multiple people can share the same name and a person can change their name. An email can also change or be recycled under an organization's policies. An application-assigned UUID is usually better suited as a technical identifier:

```java
String personId = UUID.randomUUID().toString();
```

If the business already has an immutable and unique code, such as a global product code issued by an authoritative system, that code can also serve as the ID. Verify uniqueness within the exact business scope before choosing it.

Do not use Neo4j's internal IDs such as `id()` or `elementId()` as business codes stored in APIs, URLs, exported files, or external systems. These internal values serve to locate nodes inside the database; their lifecycle and stability guarantees are not equivalent to an application-managed ID. If an entity needs to be referenced long-term, store a stable ID property owned by the application.

## 2. Choosing an ID type by data domain

There are three common choices:

| Identification approach | Example | When appropriate | Points to consider |
|---|---|---|---|
| Natural ID (natural key) | ISBN, global product code | Value issued by the business, immutable and unique | Avoid properties that can change or are only unique within an unmodeled scope |
| Surrogate ID (surrogate key) | Random UUID | The application needs an identifier independent of business attributes | Must generate and propagate the ID consistently across creation flows |
| External system ID | `sourceSystem` + `externalId` | Syncing CRM, ERP, catalogs, or partner systems | Must retain namespace to prevent two sources from issuing the same code |

An entity can have both a stable internal ID and a code from an external system. For example, `Person.id` is a platform-generated UUID, while `externalId` is the employee code from an HR system. The internal ID serves as identity inside the graph; the external code is used for synchronization and lookup against the source system.

If each source system can issue the same `externalId`, only the pair `(sourceSystem, externalId)` is the unique business key. Do not place a standalone uniqueness constraint on `externalId` in that case, because it would reject valid codes coming from different sources.

For multi-tenant data, decide whether IDs are globally unique across the system or only within each tenant. If an ID is only unique per tenant, use a composite key `(tenantId, externalId)` or generate a global UUID as `id` while keeping the external attribute pair for synchronization. Do not rely on an implicit convention without a constraint expressing that scope.

## 3. Mapping stable IDs in Spring Data Neo4j

Spring Data Neo4j uses `@Id` to mark the identifier property of a node entity. The example below uses an application-assigned string UUID:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.annotation.Version;

import java.util.UUID;

@Node("Person")
public class Person {
    @Id
    private String id;

    @Version
    private Long version;

    private String name;
    private String email;
    private String sourceSystem;
    private String externalId;

    protected Person() {
    }

    public Person(String name, String email) {
        this.id = UUID.randomUUID().toString();
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

In the example:

- `@Node("Person")` maps the Java class to a node labeled `Person`.
- `@Id` marks the `id` property as the identifier Spring Data Neo4j uses to recognize the entity.
- The constructor generates the UUID before saving, so the ID does not depend on an insert operation to obtain a value.
- `@Version` enables optimistic locking. Use the wrapper type `Long` so its initial state is `null`; Spring Data can use this version property in its strategy to determine whether an entity is new. After saving, the version is managed to detect updates based on a stale version.

With pre-assigned IDs, pay attention to how Spring Data distinguishes a new entity from an existing one. If it only checks whether `id` is non-`null`, a new entity could be treated as an already-persisted entity. An uninitialized wrapper-typed `@Version` property helps distinguish new state and supports optimistic locking. Another option is implementing `Persistable` and providing `isNew()` according to the application's lifecycle. Choose one clear mechanism and verify it against the Spring Data Neo4j version in use.

`@Version` does not replace a uniqueness constraint. Version helps detect concurrent update conflicts on an entity; a constraint ensures that no two nodes with the same label carry a duplicate ID value. The two mechanisms solve two different problems.

## 4. Protecting uniqueness with Neo4j constraints

Checking IDs in Java is helpful, but insufficient. Two requests can run concurrently on multiple application instances; both check and see the ID does not exist yet, and both attempt to create the node. The database must be the place that enforces the uniqueness rule.

Create a unique constraint for `Person.id`:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.id IS UNIQUE;
```

And for `Project.id`:

```cypher
CREATE CONSTRAINT project_id_unique IF NOT EXISTS
FOR (p:Project)
REQUIRE p.id IS UNIQUE;
```

Constraints are bound to a label and property. Two `Person` nodes cannot have the same `id`, whereas a `Person` node and a `Project` node can share the same ID string unless the model sets additional rules. Therefore, choose property names and constraint scopes per entity type.

If an external code is unique only within a source system, create a composite constraint:

```cypher
CREATE CONSTRAINT person_source_external_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.sourceSystem, p.externalId) IS UNIQUE;
```

For multi-tenant data where an external code is unique only within a tenant, you can use:

```cypher
CREATE CONSTRAINT person_tenant_external_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.externalId) IS UNIQUE;
```

A unique constraint only governs stored values; it does not automatically guarantee that every node has the required ID property. The application should validate the ID before writing. If the deployed Neo4j version and edition support property existence or node key constraints, you can add the corresponding existence rules. Even so, a uniqueness constraint remains an essential safeguard for the identifier key.

When creating a constraint on existing data, Neo4j checks existing nodes. If duplicate IDs already exist, constraint creation fails. Clean up duplicate data first: decide which node is the canonical record, migrate relationships to the canonical node, merge properties according to business rules, and then delete the duplicates. Do not delete duplicate nodes before preserving the relationships referencing them.

## 5. Shared data: one node, many relationships

Suppose a person can participate in multiple projects. Name and email are properties of the person; project name is a property of the project; role and join date are specific to the association between that person and a given project.

The graph model can be represented as follows:

```text
(Person)-[:CONTRIBUTES_TO {role, joinedOn}]->(Project)
```

A `Person` is created once and can connect to multiple `Project` nodes. When that person changes their email, the application updates one node. When that person changes their role on one project, the application updates the corresponding relationship without affecting their role on other projects.

Example mapping a relationship with properties using Spring Data Neo4j:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

import java.time.LocalDate;
import java.util.HashSet;
import java.util.Set;

@Node("Project")
public class Project {
    @Id
    private String id;

    private String name;

    @Relationship(
        type = "CONTRIBUTES_TO",
        direction = Relationship.Direction.INCOMING
    )
    private Set<Contribution> contributors = new HashSet<>();

    // Constructors, getters, and setters omitted.
}

@RelationshipProperties
public class Contribution {
    @RelationshipId
    private Long id;

    private String role;
    private LocalDate joinedOn;

    @TargetNode
    private Person person;

    // Constructors, getters, and setters omitted.
}
```

`Project.contributors` uses the `INCOMING` direction because the relationship in the graph goes from `Person` into `Project`. `Contribution` holds properties dependent on the person–project pair. `@RelationshipId` is the relationship identifier mapped by SDN; do not use it as a business code or synchronization key. `@TargetNode` points to the identified `Person` node.

Do not place `role` on `Person`, because a person can hold different roles across different projects. Nor should you place `joinedOn` on `Project`, because each person has a different join date. A useful design rule is: properties describing an entity belong on the node; properties describing an instance or kind of link between entities belong on the relationship.

## 6. Creating or matching shared nodes with MERGE

When syncing data or processing a request that may be retried, `MERGE` helps find a node by key and create it if missing. Use the stable identifier property in the `MERGE` pattern:

```cypher
MERGE (p:Person {id: $personId})
ON CREATE SET
    p.name = $name,
    p.email = $email
ON MATCH SET
    p.name = $name,
    p.email = $email
RETURN p;
```

Do not put all mutable properties into the `MERGE` pattern:

```cypher
// Avoid this when name or email can change.
MERGE (p:Person {id: $personId, name: $name, email: $email})
RETURN p;
```

`MERGE` matches the entire declared pattern. If `personId` is the same but name or email differs, the pattern may fail to match the existing node and create another node. Use the stable ID in `MERGE`, then use `ON CREATE SET` or `ON MATCH SET` to handle properties according to your update policy.

To connect a person to a project, first match both nodes by ID and then create the relationship:

```cypher
MATCH (p:Person {id: $personId})
MATCH (project:Project {id: $projectId})
MERGE (p)-[r:CONTRIBUTES_TO]->(project)
ON CREATE SET
    r.role = $role,
    r.joinedOn = date()
ON MATCH SET
    r.role = $role
RETURN p, r, project;
```

This query assumes `Person` and `Project` already exist. If either node is not found, `MATCH` yields no rows and the relationship will not be created. You can run a create-or-match step for the nodes first, then link the relationship within the same business transaction.

Combining `MERGE` with a unique constraint on the ID prevents creating multiple nodes with the same identity, even under concurrent requests. `MERGE` does not replace a constraint: the constraint is the rule enforced by the database across all data and transactions.

## 7. Repositories and transactions for shared data

Repositories use the stable ID as the identifier type:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {
}

public interface ProjectRepository
        extends Neo4jRepository<Project, String> {
}
```

The `String` type in `Neo4jRepository<Person, String>` must match the type of the `@Id` property. When a service needs to create/update a person, look up a project, and create a relationship, place operations belonging to the same business action inside a transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProjectMembershipService {
    private final PersonRepository personRepository;
    private final ProjectRepository projectRepository;

    public ProjectMembershipService(
            PersonRepository personRepository,
            ProjectRepository projectRepository) {
        this.personRepository = personRepository;
        this.projectRepository = projectRepository;
    }

    @Transactional
    public void verifySharedEntities(String personId, String projectId) {
        Person person = personRepository.findById(personId)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));
        Project project = projectRepository.findById(projectId)
            .orElseThrow(() -> new IllegalArgumentException("Project not found"));

        // Perform relationship creation/update business logic here.
        // Graph changes belong to this method's transaction.
    }
}
```

The example illustrates fetching two shared entities within one transaction; updating the relationship can be performed by modifying the mapped relation and saving the aggregate, or by calling a dedicated Cypher repository query. Choose one approach consistent with the graph scale and aggregate lifecycle. When using a direct Cypher query, keep node lookup and relationship creation in the same transaction if the business logic requires atomicity.

When multiple aggregates reference the same `Person`, do not load and save an oversized object graph just to change one property on that person. Update the shared node through its repository or a dedicated Cypher statement, and load only the necessary relationships. For read screens, projections return the exact data needed without assembling the whole graph.

## 8. Handling concurrent updates and data synchronization

Two issues commonly arise when multiple requests operate concurrently on shared data:

**Duplicate identity on concurrent creation.** Two requests may simultaneously try to create a `Person` with the same ID. A unique constraint blocks two nodes with duplicate keys. The application must handle the constraint error according to business rules, such as re-reading the node created by the other request or retrying appropriately. Do not rely on an `existsById()` check before `save()` as a synchronization lock, because another transaction can still write the same ID between the two calls.

**Overwriting another request's changes.** Two requests read the same version and then both update the node. `@Version` lets SDN apply optimistic locking: the save operation uses the current version to detect whether the entity changed since it was read. On conflict, the application must decide whether to reload and reapply changes, return a conflict error, or run a merge policy. Do not blindly retry infinitely.

For data coming from external systems, clearly define which source owns each property. For example, the HR system owns the official name and employee code, while the project application owns participation roles. When receiving sync events, update fields owned by the sending source; avoid letting one source overwrite data managed by another source.

To handle duplicate event deliveries, use a stable source ID or a `(namespace, externalId)` pair to identify the node. `MERGE` by that key, then update based on a business version or timestamp if provided by the source system. If events can arrive out of order, enforce a rule to reject stale data rather than always overwriting with the newest-arrived payload.

## 9. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using name or email as the ID even though it can change | One person may be treated as multiple entities or become unfindable after updating info | Use a UUID or immutable code; store name/email as properties |
| Using Neo4j's internal ID as a public ID | External systems depend on an internal identifier with no suitable business guarantees | Create an application-managed ID property and add a unique constraint |
| Checking duplicates only in Java | Two concurrent requests can still create duplicate records | Define a unique constraint in Neo4j |
| `MERGE` using mutable properties as well | Can create a new node whenever name/email changes | `MERGE` by stable ID, then `SET` properties |
| Storing a copy of the same person inside each project | Fragmented data and inconsistent updates | Use one `Person` node with multiple relationships to `Project` |
| Putting project role on the person node | Cannot represent different roles per project | Put role on a relationship with properties |
| Failing to model external ID namespaces | Codes from two systems can collide | Use a composite unique constraint on `sourceSystem` and `externalId` |
| Omitting optimistic locking | Concurrent updates can silently overwrite changes | Use `@Version` and handle conflicts per business rules |

## 10. Design workflow before implementation

When adding a new node or relationship type, follow this sequence:

1. Identify the entity in the business domain and distinguish it from a record or event.
2. Choose an immutable ID, defining its uniqueness scope and namespace if applicable.
3. Declare `@Id` on the entity and choose the new-entity detection mechanism when IDs are pre-assigned.
4. Create unique constraints in Neo4j for the ID and any business keys that must be protected.
5. Classify properties: node-owned properties versus relationship properties.
6. Design shared node creation/lookup with `MERGE` on the stable key and update individual properties.
7. Define transaction boundaries, optimistic locking strategy, and conflict handling.
8. Test concurrent creation, changing descriptive properties, duplicate event delivery, and references from multiple aggregates.

Good design keeps a consistent single identity for each entity in the graph while accurately representing link-dependent information. In Spring Data Neo4j, `@Id`, `@Version`, relationship mapping, and repositories form the application-level mapping; Neo4j's unique constraints and transactions enforce critical rules at the data layer.

## 11. Self-check

1. Why are name or email usually not stable IDs for a `Person` node?
2. When IDs come from multiple source systems, why should `sourceSystem` be combined with `externalId`?
3. What does a unique constraint protect that an `existsById()` check in Java cannot guarantee under concurrent requests?
4. When using pre-assigned IDs, how does a `Long`-typed `@Version` help Spring Data recognize new entities and detect conflicts?
5. Why should `role` live on the `CONTRIBUTES_TO` relationship in the multi-project participation example?
6. Why should you `MERGE` by stable ID and then `SET` name/email instead of putting all properties into the `MERGE` pattern?
7. If you find two `Person` nodes with duplicate codes that already have many relationships, what must you do before creating a unique constraint?
