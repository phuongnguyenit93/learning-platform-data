# Coordinating with Other Applications Modifying Labels or Properties

A Neo4j database can be shared by multiple applications. For instance, a membership management application uses Spring Data Neo4j (SDN) to persist `Person` nodes, while a moderation application adds a `Verified` label and a CRM application updates a `crmStatus` property. To keep applications from accidentally overwriting one another's changes, you must clearly define which data each application owns, how SDN maps dynamic labels, and how properties are updated when an entity might be stale.

The core principle is to partition ownership at the label and property levels, use `@DynamicLabels` when an entity must read and preserve additional labels, and use narrowly scoped update statements for properties owned by a single application. When multiple applications modify the same property, you need synchronization rules or conflict detection such as optimistic locking.

## 1. Why Are Conventions Needed When Multiple Applications Share a Graph?

Suppose a `Person` node is used by multiple applications:

- **Member Service** uses SDN to manage `name`, `email`, and the user's identifier.
- **Moderation Service** adds or removes the `Verified` and `Blocked` labels based on moderation outcomes.
- **CRM Service** manages the `crmStatus` and `lastContactAt` properties.

The graph might look like this:

```mermaid
flowchart LR
    M["Member Service<br/>Spring Data Neo4j"] -->|"name, email"| P["Person node<br/>:Person :Verified"]
    R["Moderation Service"] -->|"Verified / Blocked labels"| P
    C["CRM Service"] -->|"crmStatus, lastContactAt"| P
```

| Data | Owning Application | Example |
|---|---|---|
| Primary label | Member Service | `Person` |
| Additional classification labels | Moderation Service | `Verified`, `Blocked` |
| Profile properties | Member Service | `name`, `email` |
| Customer care properties | CRM Service | `crmStatus`, `lastContactAt` |

Without conventions, one application might strip labels another application just added, overwrite newer property values with stale ones, or interpret `null` differently. The problem does not come from multiple applications connecting to the same database; it arises when they write to overlapping parts of the data without agreeing on ownership and update rules.

## 2. Distinguishing Static Labels and Dynamic Labels in SDN

`@Node("Person")` declares the primary label that SDN uses to map the entity. That label belongs to the fixed structure of the Java model. Dynamic labels, by contrast, are additional labels that can vary with data or be managed by another application.

SDN provides `@DynamicLabels` to map the set of additional labels to an entity property:

```java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @DynamicLabels
    private Set<String> dynamicLabels = new HashSet<>();
}
```

In this example:

- `Person` is the primary label declared via `@Node`.
- `dynamicLabels` holds the additional labels mapped by SDN.
- `@DynamicLabels` does not turn values in the collection into properties; they remain node labels in Neo4j.

A node can carry multiple labels at the same time. For example:

```cypher
MATCH (p:Person {id: $id})
SET p:Verified
RETURN labels(p) AS labels;
```

When reading an entity with `@DynamicLabels`, SDN populates the `dynamicLabels` collection with the additional labels. The application can inspect or update the collection and save the entity according to the declared mapping.

### Adding and Removing Dynamic Labels via the Entity

With a mutable entity, you can add or remove labels in the collection:

```java
Person person = personRepository.findById(personId)
        .orElseThrow(() -> new IllegalArgumentException("Person not found"));

person.getDynamicLabels().add("Verified");
personRepository.save(person);
```

Removing a label:

```java
person.getDynamicLabels().remove("Verified");
personRepository.save(person);
```

Additions or removals in the dynamic label collection are synchronized by SDN when saving the entity. If another application can also modify these labels, read the latest state before mutating. A previously loaded collection may no longer reflect recent external changes.

### Adding or Removing Labels with Cypher

Another application can manage labels directly using Cypher:

```cypher
MATCH (p:Person {id: $id})
SET p:Verified;
```

```cypher
MATCH (p:Person {id: $id})
REMOVE p:Verified;
```

These operations modify only the specified label. When SDN needs to round-trip additional labels, `@DynamicLabels` brings them into the entity model. Do not rely on an entity that does not map dynamic labels to preserve all labels managed by other applications; configure the mapping and test save behavior on the exact SDN version you run.

Labels are frequently used in queries, indexes, and constraints, so teams must agree on names, spelling, and semantics. Never accept an arbitrary label string from a request and pass it straight into the model. Validate labels against an allowlist—for instance, accepting only `Verified`, `Blocked`, or `Premium`.

## 3. Distinguishing Mapped Properties from Externally Owned Properties

SDN maps entity fields to properties on a node. Another application can add properties that the SDN entity does not declare. For example:

```cypher
MATCH (p:Person {id: $id})
SET p.crmStatus = 'ACTIVE',
    p.lastContactAt = datetime();
```

If `Person` does not declare `crmStatus` or `lastContactAt`, Member Service has no corresponding fields to proactively overwrite them. With Cypher statements using `SET p += $properties`, Neo4j applies only the keys present in the map; other properties outside the map are left intact. However, if two applications write the same key, the final value depends on commit order.

Key distinctions to keep in mind:

- **Unmapped property:** SDN has no field managing that value. Cypher updates targeting only other properties can leave it untouched.
- **Mapped property on a stale entity:** when SDN saves the entity, the value in the Java object can overwrite a newer value in the database.
- **Mapped property currently `null`:** depending on the generated write statement, `null` may be used to remove the property. Therefore, do not use `null` to mean "not loaded" if the domain needs to distinguish it from "delete".

For example, if `crmStatus` is owned by CRM Service, do not add that field to the SDN entity purely for display if Member Service is not responsible for writing it. When you need to read the value, use a projection or a read-only query. Mapping a property onto an entity means the application must understand and honor that property's write semantics.

## 4. Update Only the Properties an Application Owns

When an application only needs to change a single property, use a narrowly scoped Cypher statement instead of loading a large entity, mutating one field, and saving the entire entity if other data may have changed concurrently.

For example, CRM Service updating only `crmStatus` with `Neo4jClient`:

```java
neo4jClient.query("""
        MATCH (p:Person {id: $id})
        SET p.crmStatus = $status
        RETURN p.id AS id
        """)
    .bind(personId).to("id")
    .bind(status).to("status")
    .run();
```

This query targets only the `crmStatus` property. Other properties such as `name`, `email`, and the `Verified` label are not modified by the statement. Use parameters instead of string concatenation to pass IDs and values safely.

If using repository `@Query` methods, you can create dedicated methods for similar targeted updates. Choose a return type suited to the intent: if you only need confirmation, return a row count or a simple scalar; if you need an entity, ensure the query returns all data required by the mapping.

### Avoid Saving Entities Loaded from Partial Results

A custom query might return only a subset of properties or relationships:

```cypher
MATCH (p:Person {id: $id})
RETURN p.id AS id, p.name AS name;
```

This result suits a read-only projection. Do not treat a partial projection as a `Person` entity with missing fields and call `save` as though it were a complete aggregate. Unloaded fields may hold default values or `null` in the object, leading to unintended writes.

Use DTOs/projections for read-only queries and dedicated update statements for partial data changes. Only save an aggregate entity when you have loaded the exact slice of data that the update operation is responsible for managing.

## 5. When Multiple Applications Modify the Same Property

Partitioning properties by application is the simplest way to avoid conflicts. Sometimes, however, two applications both need to update the same property—for example, both Member Service and CRM Service updating `displayName`.

In that situation, establish one of the following rules:

- One application is the authoritative source of truth; the other sends update requests to that source.
- Each application updates only when the current value satisfies a specific business precondition.
- Use a version field to detect updates based on stale data.
- Use an atomic Cypher statement allowing concurrent updates via associative operations, such as incrementing a counter.

### Optimistic Locking with @Version

SDN supports optimistic locking via `@Version`:

```java
@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    @Version
    private Long version;

    private String name;
}
```

SDN uses the version to check whether the entity has changed since it was read. If another transaction has already updated and incremented the version, saving based on the stale version can fail with an optimistic locking error. The application should reload the entity, merge changes according to business rules, and retry or return a conflict error.

If an application outside SDN also updates the same node, it must participate in the same version convention for optimistic locking to detect those changes. For example, the external application can check the expected version and increment it in the same statement:

```cypher
MATCH (p:Person {id: $id, version: $expectedVersion})
SET p.crmStatus = $status,
    p.version = $expectedVersion + 1
RETURN p.version AS newVersion;
```

If no node matches `expectedVersion`, the application should treat it as a conflict or stale data and re-read before deciding what to do. Real-world statements should also handle cases where a node does not yet have a version property according to the system's initialization convention.

`@Version` does not automatically protect against an external application writing properties without incrementing the version. If an external writer ignores the convention, SDN may not notice that the data changed. Therefore, versioning is effective only when every writer follows the same protocol.

### Atomic Updates with Cypher

For counters or updates that can execute directly in the database, avoid reading the value into Java, computing, and writing it back. For example, incrementing a view count:

```cypher
MATCH (m:Movie {id: $id})
SET m.viewCount = coalesce(m.viewCount, 0) + 1
RETURN m.viewCount AS viewCount;
```

Neo4j performs the increment in a single write statement, avoiding a split read-modify-write cycle in application code. This is a solid choice for simple counters. For more complex rules, design explicit transactions and update conditions.

## 6. Schema-Sharing Conventions Across Applications

Before allowing multiple applications to write to the same graph, agree on a data contract. A simple ownership matrix helps teams know which fields they are allowed to modify:

| Component | Owner | Rule |
|---|---|---|
| Label `Person` | Member Service | Must not be removed in moderation or CRM flows |
| Labels `Verified`, `Blocked` | Moderation Service | Changed based on moderation status; Member Service maps via `@DynamicLabels` if round-tripping is required |
| Properties `name`, `email` | Member Service | CRM does not modify directly; changed via Member Service API or events |
| Properties `crmStatus`, `lastContactAt` | CRM Service | Member Service does not declare writable fields for these properties |
| Property `version` | Shared protocol | Every writer updating the node must obey if optimistic locking is used |

The contract should answer these questions:

1. Which application creates the node and owns node identity?
2. Which application has permission to add or remove each label?
3. Which application owns each property and its data type?
4. Do `null`, a missing property, and an empty string carry different meanings?
5. When a property is renamed or changes type, which versioned rollout do other applications follow?
6. When deleting a node or removing a label, what rules govern related data?
7. If multiple writers modify the same property, do we use a single source of truth, versioning, or atomic update statements?

Schema changes should be versioned, communicated to dependent teams, and rolled out in compatible phases. Never rename a property or label in just one application assuming other applications will adapt automatically.

## 7. Transactions and Update Ordering Across Applications

Each application opens its own transactions when connecting to Neo4j. A Neo4j transaction guarantees atomicity for statements within that single transaction, but it does not automatically create a distributed transaction spanning multiple independent requests or services.

For example, Moderation Service adds the `Verified` label while Member Service concurrently saves the `Person` entity. The two operations may execute in either order. If Member Service loaded `dynamicLabels` before Moderation Service updated them, the in-memory collection could be stale. Before saving label changes, read the latest state or use a narrowly scoped Cypher label update.

For changes that must propagate to other applications, use events or messages emitted after the authoritative transaction commits. Consuming applications must process events idempotently because messages can be redelivered. When you need to guarantee that events and graph updates stay consistent, consider a transactional outbox instead of publishing messages mid-transaction.

## 8. Testing Interactions Between Applications

Testing a single repository in isolation is not enough to prove that two applications do not overwrite each other's data. Write integration tests simulating two independent writers sharing the same Neo4j instance.

A test scenario:

1. Member Service creates a `Person` with `name` and `email`.
2. Moderation Service adds the `Verified` label using Cypher.
3. CRM Service sets `crmStatus` using Cypher.
4. Member Service reloads the entity with `@DynamicLabels`, updates `name`, and saves.
5. Read the node directly with Cypher to verify that `Verified`, `crmStatus`, `email`, and `name` are all intact.
6. Also test two writers concurrently modifying `name` or `version` to verify conflicts are detected or resolved according to the chosen rule.

Example verification query:

```cypher
MATCH (p:Person {id: $id})
RETURN p.name AS name,
       p.email AS email,
       p.crmStatus AS crmStatus,
       labels(p) AS labels,
       p.version AS version;
```

Beyond the happy path, test failure scenarios: an external writer removing a label, a property being set to `null`, duplicate update requests, stale versions, and transaction rollbacks. These cases show whether the data contract is truly honored.

## 9. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Not mapping dynamic labels while expecting SDN to keep all extra labels | External labels may not round-trip as expected | Use `@DynamicLabels` and test against your actual SDN version |
| Two applications owning the same property without rules | Final value depends on write order | Choose a single source of truth or synchronization protocol |
| Saving an entity loaded before another application's update | Overwrites newer data with stale values | Reload, use `@Version`, or update individual properties with Cypher |
| Using `null` to mean "not loaded" | May delete existing properties | Use projections/DTOs or targeted update statements |
| Accepting arbitrary labels from requests into the entity | Produces non-standard labels, complicating governance and queries | Validate against an allowlist |
| Using `@Version` while external writers do not increment version | Optimistic locking fails to detect external changes | Require every writer to follow the same version protocol |
| Saving a partial entity projection via `save` | Unloaded fields may be overwritten incorrectly | Use projections for reads only; update via dedicated queries |
| Publishing events before the transaction commits | Other apps may process an uncommitted change | Emit events after commit or use an outbox |

## 10. Self-Check

1. What is the difference between the primary label from `@Node` and additional labels mapped via `@DynamicLabels`?
2. When should dynamic labels be mapped in an SDN entity?
3. Why can an unmapped property usually coexist alongside an SDN entity, whereas a stale mapped property risks overwriting newer data?
4. Why should a projection reading only part of a node not be saved back as a full entity?
5. Under what condition does `@Version` detect conflicts across multiple applications?
6. Why should a counter be incremented with an atomic Cypher statement rather than read-modify-write in Java?
7. What ownership and semantic rules should a shared data contract define?
8. How can you test that labels and properties managed by another application remain intact after SDN saves an entity?

Once you understand how to map dynamic labels, scope property updates, handle stale entities, and coordinate versioning, you can design multiple applications operating on a shared Neo4j graph while preserving clear ownership and data consistency.
