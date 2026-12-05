# @DynamicLabels and Managed Label Sets on Read and Write

In Neo4j, a node can carry multiple labels. Static labels typically identify the entity type, such as `Person` or `Product`. In addition, an application may need to attach extra labels based on runtime status or classification, for example `VIP`, `Moderator`, or `Featured`. When using Spring Data Neo4j, the `@DynamicLabels` annotation maps this additional label set to a collection on the entity.

The key point of this annotation lies in both the read and write directions: on read, Spring Data Neo4j collects labels that are not statically declared into the collection; on write, the label set on the node is replaced with the static labels plus the values in the collection. Therefore, this collection serves as the source of truth for the dynamic labels managed by the entity. Understanding this behavior helps update labels intentionally and avoid accidentally deleting labels managed by another system.

## 1. Static Labels and Dynamic Labels in Neo4j

Neo4j allows a node to have multiple labels at the same time:

```text
(:Person:VIP:Moderator {
    personKey: 'P-100',
    name: 'An'
})
```

In this example:

- `Person` identifies the node type in the domain model.
- `VIP` and `Moderator` are additional classifications that can change according to business logic.
- `personKey` and `name` are properties holding the node's data.

In Spring Data Neo4j, labels implicitly declared from the class name or explicitly declared via `@Node` and the class hierarchy are considered **static labels**. They belong to the metadata of the Java model and cannot be arbitrarily modified through the dynamic labels collection.

A **dynamic label** is an additional label managed at runtime. For example, a person might be assigned `VIP` after meeting membership criteria, or have the `Moderator` label removed when their administrative role ends.

Labels and properties serve two different purposes:

| Component | Used to Represent | Example |
|---|---|---|
| Static label | Node type according to the entity model | `Person`, `Product` |
| Dynamic label | Mutable additional classification | `VIP`, `Featured` |
| Property | Data describing each individual node | `name`, `createdAt`, `score` |

Not every business value should be turned into a label. Data such as names, emails, scores, or update timestamps belong in properties. Labels are better suited for classification groups that are meaningful when querying by pattern, such as finding all `Person` nodes with the `VIP` label.

## 2. Declaring @DynamicLabels in an Entity

`@DynamicLabels` belongs to the `org.springframework.data.neo4j.core.schema` package and is placed at the field level. The annotated field must be of type `Collection<String>`; types such as `List<String>` or `Set<String>` are valid choices.

Example `Person` entity:

```java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.DynamicLabels;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personKey;

    private String name;

    @DynamicLabels
    private Set<String> dynamicLabels = new HashSet<>();

    public String getPersonKey() {
        return personKey;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Set<String> getDynamicLabels() {
        return dynamicLabels;
    }
}
```

In this example:

- `@Node("Person")` defines the static label of the entity.
- `personKey` is the business identifier of the node.
- `dynamicLabels` is the source of dynamic labels managed by the entity.
- `HashSet` helps prevent duplicate elements in memory; label order carries no business meaning.

The field name `dynamicLabels` is simply a Java property name. Because the field is annotated with `@DynamicLabels`, this collection is used to manage the node's labels rather than being stored as a list property named `dynamicLabels`.

## 3. Behavior on Entity Read

When Spring Data Neo4j loads a node and maps it to `Person`, the framework determines the static labels from the class hierarchy and `@Node`. Any remaining labels on the node are collected into the collection annotated with `@DynamicLabels`.

Suppose Neo4j has the node:

```cypher
CREATE (:Person:VIP:Moderator {
    personKey: 'P-100',
    name: 'An'
})
```

A repository reads the node:

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

```java
Person person = personRepository.findById("P-100")
    .orElseThrow();

System.out.println(person.getDynamicLabels());
// [VIP, Moderator] (order is not guaranteed when using Set)
```

`Person` is a static label mapped from `@Node`, so it is not included in `dynamicLabels`. The `VIP` and `Moderator` labels are additional labels and are placed into the collection.

To inspect all labels directly from Neo4j, you can run:

```cypher
MATCH (p:Person {personKey: $personKey})
RETURN labels(p) AS allLabels
```

The `labels(p)` function returns both static and dynamic labels. When comparing with `getDynamicLabels()`, you need to exclude the static labels already declared via the entity.

## 4. Behavior on Entity Write: Collection as the Source of Truth

When saving an entity with `@DynamicLabels`, Spring Data Neo4j writes the node's label set based on two sources:

1. The static labels determined by the class hierarchy and `@Node`.
2. All values currently present in the collection annotated with `@DynamicLabels`.

The label set on the node is replaced with the union of those two groups. Other labels that do not belong to the class hierarchy, `@Node`, or the collection are removed from the node on write.

For example, after reading, the entity has:

```java
person.getDynamicLabels(); // [VIP, Moderator]
```

If the application removes `Moderator` and saves:

```java
person.getDynamicLabels().remove("Moderator");
personRepository.save(person);
```

After saving, the node will have the static label `Person` and the dynamic label `VIP`. The `Moderator` label is removed from the node.

If the collection is empty and the entity is saved, all managed dynamic labels are removed; the static label `Person` is still preserved:

```java
person.getDynamicLabels().clear();
personRepository.save(person);
```

This is an important difference compared to simply adding a label with a Cypher statement. `@DynamicLabels` manages the entire set of additional labels on the node according to the collection, rather than only appending new values.

## 5. Adding, Removing, and Replacing Dynamic Labels

Label update operations can be encapsulated in a service to validate business rules before saving.

```java
@Service
public class PersonLabelService {

    private static final Set<String> ALLOWED_LABELS = Set.of(
        "VIP",
        "MODERATOR",
        "BETA_TESTER"
    );

    private final PersonRepository personRepository;

    public PersonLabelService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Person addLabel(String personKey, String label) {
        validateLabel(label);

        Person person = load(personKey);
        person.getDynamicLabels().add(label);
        return personRepository.save(person);
    }

    @Transactional
    public Person removeLabel(String personKey, String label) {
        Person person = load(personKey);
        person.getDynamicLabels().remove(label);
        return personRepository.save(person);
    }

    @Transactional
    public Person replaceLabels(String personKey, Set<String> labels) {
        labels.forEach(this::validateLabel);

        Person person = load(personKey);
        person.getDynamicLabels().clear();
        person.getDynamicLabels().addAll(labels);
        return personRepository.save(person);
    }

    private Person load(String personKey) {
        return personRepository.findById(personKey)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));
    }

    private void validateLabel(String label) {
        if (!ALLOWED_LABELS.contains(label)) {
            throw new IllegalArgumentException("Unsupported dynamic label");
        }
    }
}
```

In this example, an allowlist restricts the labels permitted by business rules. This list helps prevent an arbitrary request from attaching unintended classifications to the node. Chosen labels should stay consistent with queries, authorization, and application naming conventions.

The three operations have distinct meanings:

| Business Action | Collection Operation | Result After `save` |
|---|---|---|
| Add label | `add("VIP")` | Node gains `VIP` if not already present |
| Remove label | `remove("VIP")` | Node no longer has `VIP` |
| Replace all | `clear()` then `addAll(labels)` | Dynamic label set equals the exact new set |

Do not call `clear()` when you only want to remove a single label. Because the collection is the source of truth for all dynamic labels, `clear()` instructs the framework to remove all dynamic labels when saving.

## 6. Static Labels Are Not Modified by the Collection

Static labels come from `@Node` or the class hierarchy. For example:

```java
@Node("Person")
public class Person {
    // ...
}
```

`Person` is a static label. If the collection contains only `VIP`, the node after saving will have the labels `Person` and `VIP`.

If the entity uses inheritance, the labels determined by the class hierarchy also belong to the static group. Do not put static labels into the collection intending to toggle them at runtime. To change dynamic classifications, add or remove additional labels; to change the entity type, revisit the class model and mapping.

For example, a query can match both a static label and a dynamic label at the same time:

```cypher
MATCH (p:Person:VIP)
RETURN p.personKey AS personKey, p.name AS name
```

The `Person` label identifies the entity type; `VIP` filters the group of people with that dynamic classification.

## 7. Risks When Multiple Applications Modify Labels Concurrently

Because the `@DynamicLabels` collection is the source of truth on write, you should avoid using this annotation if another application can freely add labels to the same node without updating the collection.

For example:

1. Spring Data Neo4j reads the node and sees dynamic labels `[VIP]`.
2. An external application adds the `Imported` label directly via Cypher.
3. The Spring Data Neo4j entity still holds the collection `[VIP]`.
4. When the entity is saved, the framework writes back the static labels plus `[VIP]`; `Imported` may be removed.

This is not a random bug: it is the label management behavior defined by `@DynamicLabels`. The Spring Data Neo4j documentation also advises against using this annotation when other applications independently add labels to the node, because the label set managed by the entity becomes the label set written to the database.

If multiple components share label ownership, choose one of the following approaches:

- Designate a single service to own the entire dynamic label set, with other components sending update requests to that service.
- Do not use `@DynamicLabels` on entities whose labels are updated independently by multiple applications; manage individual labels with dedicated Cypher operations.
- Separate system-specific classifications into properties or dedicated node/relationship models if they do not strictly need to be labels.

In addition, watch out for concurrent updates. Two requests reading the same stale label set and sequentially saving two different changes can cause the later request to overwrite the earlier request's label set. For critical workflows, use transactions, optimistic locking with `@Version` where appropriate, or centralize label set updates in one controlled place. `@Version` only protects write flows that follow Spring Data's versioning mechanism; external Cypher updates do not automatically participate in that mechanism.

## 8. Do Not Confuse Dynamic Labels with Properties or Relationship Types

`@DynamicLabels` only manages node labels. It does not map properties, does not replace `@Relationship`, and does not alter relationship types.

| Need | Modeling Approach |
|---|---|
| Classify nodes into query-meaningful groups | Labels, optionally managed dynamically with `@DynamicLabels` |
| Store a status like `status = "ACTIVE"` | A `status` property |
| Store scores, timestamps, names, or identifiers | Properties with appropriate types |
| Describe links between two nodes | `@Relationship` with a relationship type |
| Store data specific to a relationship | `@RelationshipProperties` and `@TargetNode` |

For example, an order status that changes frequently is usually better suited as a property:

```cypher
MATCH (o:Order {orderNumber: $orderNumber})
SET o.status = 'PAID'
```

There is no need to turn every state into labels like `PENDING`, `PAID`, or `CANCELLED`. If you use labels for classification, consider the number of groups, query patterns, and impact on other applications reading the same node.

## 9. Verifying Labels Before and After Saving

When implementing `@DynamicLabels`, you should write integration tests verifying both read and write directions.

A test scenario:

1. Create a `Person` node with static label `Person` and dynamic labels `VIP` and `Moderator`.
2. Read it through `PersonRepository` and verify that the collection contains `VIP` and `Moderator` but not `Person`.
3. Remove `Moderator` and save the entity.
4. Run `labels(p)` and verify the node retains `Person` and `VIP`.
5. Clear the entire collection and save the entity.
6. Verify the node retains only the static label `Person`.
7. Add an out-of-band label via Cypher, then save the previously read entity and verify the unmanaged label is removed according to `@DynamicLabels` rules.

Example verification query:

```cypher
MATCH (p:Person {personKey: $personKey})
RETURN labels(p) AS labels
```

Since label order is not part of the business model, compare as a set in tests rather than comparing list order.

Tests should also cover an empty collection, adding an already-existing label, removing a non-existent label, and concurrent updates. Run tests against an isolated Neo4j instance to avoid altering labels on shared data.

## 10. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Collection does not receive expected label | That label is actually a static label from `@Node` or class hierarchy | Distinguish static and dynamic labels; inspect `labels(node)`. |
| Saving entity drops labels added by another app | `@DynamicLabels` rewrites the entire label set from the collection | Do not use the annotation when multiple apps manage labels independently; unify ownership. |
| Empty collection removes extra labels | An empty collection means no dynamic labels are managed | Only clear when you genuinely want to remove all dynamic labels. |
| Duplicate labels in the collection | Using `List` or add logic without checking | Use `Set<String>` or normalize the collection before saving. |
| Cannot change the `Person` label | It is a static label from `@Node("Person")` | Changing dynamic labels only affects additional labels; review class mapping to change static labels. |
| Invalid input creates unintended labels | Missing allowlist or naming convention | Validate labels in the service layer and only permit predefined groups. |
| Lost updates under two concurrent requests | Two stale entities overwrite the entire label set | Control transactions, use versioning, or centralize update operations. |

## 11. Design and Operational Workflow

1. Define static labels for each entity using `@Node` and class hierarchy.
2. Choose only additional classifications that genuinely need to be labels; ordinary descriptive data should be properties.
3. Declare a `Collection<String>` field with `@DynamicLabels` and initialize it to an empty collection.
4. Clearly define which service owns the dynamic label set; avoid letting other applications modify labels independently.
5. Validate label values against an allowlist or business rules.
6. Add, remove, or replace elements in the collection inside the service and save the entity within an appropriate transaction.
7. Verify `labels(node)` after reads and writes; test both empty collections and concurrent updates.

## 12. Key Takeaways

`@DynamicLabels` marks a `Collection<String>` field as the management source for a node's dynamic labels. On read, Spring Data Neo4j populates the collection with labels not statically defined by the class hierarchy and `@Node`. On write, the node's label set is replaced with the static labels plus the contents of the collection.

This makes adding, removing, or replacing dynamic labels straightforward, but it also means labels outside the collection are stripped from the node when the entity is saved. Only use this annotation when your application owns the node's entire set of additional labels. If multiple applications add labels independently, choose a different management mechanism or centralize ownership to prevent data loss.

## References

- [Spring Data Neo4j – DynamicLabels API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/schema/DynamicLabels.html)
- [Spring Data Neo4j – Metadata-based Mapping, section Dynamic or runtime managed labels](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
