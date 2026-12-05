# @ReadOnlyProperty on Relationships and Write Boundaries

## Lesson Objectives

A Spring Data Neo4j (SDN) entity can map many relationships for reading the graph. However, not every relationship read by the application is allowed or meant to be updated when calling `save()`. Some links are managed by another service, synchronized from an external system, or displayed purely as reference data.

SDN provides `@ReadOnlyProperty` to mark a property as read-only from Neo4j so it is not written during entity persistence. This annotation can be applied to relationship-mapped fields. This lesson explains how to use it, its scope of impact, the difference between read-only semantics and relationship direction, and how to design write boundaries across entity mapping, custom Cypher, and transactions.

## 1. Why Are Read-Only Relationships Needed?

Suppose a retail system has the following links:

```mermaid
graph LR
    C[Customer] -->|PLACED| O[Order]
    C -->|FOLLOWS| P[Product]
    C -->|RECOMMENDED| R[Product]
```

The application may manage order creation and product following, while the recommended product list is updated by a recommendation service. When opening a customer profile, the screen still needs to read all three link types.

If every relationship is mapped as a writable field, saving the entity can pull those relationships into SDN's synchronization scope. That is inappropriate when part of the graph is owned by another process.

For example, the profile service only needs to read recommendations for display. It should not accidentally recreate or delete `RECOMMENDED` relationships when updating a customer's name. Annotating that relationship with `@ReadOnlyProperty` makes this boundary explicit in the persistence model.

A read-only property can still be loaded from the graph for application use. The annotation affects property writes through SDN; it does not delete the relationship from Neo4j and does not prevent Cypher from querying it.

## 2. @ReadOnlyProperty Syntax with Relationships

`@ReadOnlyProperty` belongs to the `org.springframework.data.annotation` package. When placed alongside `@Relationship`, the relationship field is read when SDN loads the entity but is not written when the entity is saved.

```java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.ReadOnlyProperty;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Relationship.Direction;

@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String name;

    @Relationship(type = "PLACED")
    private Set<Order> orders = new LinkedHashSet<>();

    @ReadOnlyProperty
    @Relationship(type = "RECOMMENDED", direction = Direction.OUTGOING)
    private Set<Product> recommendations = new LinkedHashSet<>();

    // Constructors, getters, and setters omitted.
}
```

In this example:

- `orders` is a regular relationship. SDN can use this field's data when persisting the aggregate.
- `recommendations` is loaded for display but excluded from property writes through entity mapping.
- `Direction.OUTGOING` describes the edge direction from `Customer` to `Product`.
- `@ReadOnlyProperty` specifies that the relationship field is not written by SDN.

When querying and loading `Customer`, SDN can still traverse `RECOMMENDED` to populate the `recommendations` collection. If the application modifies that collection and calls `customerRepository.save(customer)`, changes to the read-only field are not used to create, update, or delete relationships through this field's mapping.

There is an additional detail to note: target nodes that appear only inside a read-only relationship collection are not persisted via that collection. If a target node is referenced through another writable relationship or saved by a standalone operation, it can still be persisted through that write path. Thus, read-only applies to the relationship property rather than acting as a save command for associated target nodes.

The relationship name and type must match the existing graph. `@ReadOnlyProperty` does not create relationships on its own; it only controls how SDN handles the mapped property.

## 3. Read-Only and Direction Solve Two Different Problems

Two configurations are often confused:

- `Direction.OUTGOING` or `Direction.INCOMING` specifies how a relationship is oriented relative to the current node.
- `@ReadOnlyProperty` specifies whether SDN writes that property when saving the entity.

For example, suppose the graph has the edge:

```cypher
(:Customer)-[:RECOMMENDED]->(:Product)
```

If the root entity is `Customer`, the relationship is mapped in the `OUTGOING` direction. If the root entity is `Product`, the same edge can be viewed from the target node's side using `INCOMING`.

| Configuration | Meaning |
|---|---|
| `@Relationship(direction = OUTGOING)` | Maps edges leaving the current node; can participate in mapping writes |
| `@Relationship(direction = INCOMING)` | Maps edges entering the current node; can participate in mapping writes |
| `@ReadOnlyProperty` combined with `OUTGOING` | Reads outgoing edges, skips this property on write |
| `@ReadOnlyProperty` combined with `INCOMING` | Reads incoming edges, skips this property on write |

Therefore, you cannot use `INCOMING` as a substitute for read-only. An incoming relationship can still fall within an entity's write scope if the mapping is configured as a writable property. When the goal is to read without writing, express that goal with `@ReadOnlyProperty`.

## 4. Application Write Boundary Example

Suppose the recommendation service updates recommended products for customers. The profile service only reads that list and updates the display name.

```java
@Service
public class CustomerProfileService {

    private final CustomerRepository customerRepository;

    public CustomerProfileService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public void renameCustomer(String customerId, String newName) {
        Customer customer = customerRepository.findById(customerId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Customer not found"));

        customer.setName(newName);

        // recommendations is @ReadOnlyProperty:
        // changes to this field are not persisted via entity mapping.
        customerRepository.save(customer);
    }
}
```

In this case, `name` is data managed by the profile service. `recommendations` is purely for reading. Calling `save()` does not turn the recommendation list into data owned by the profile service.

If the recommendation service needs to update `RECOMMENDED` relationships, place that operation in a repository or data access component dedicated to the recommendation workflow. Cypher example:

```cypher
MATCH (c:Customer {id: $customerId})
MATCH (p:Product {id: $productId})
MERGE (c)-[:RECOMMENDED]->(p)
```

The statement above is an explicit write path for the relationship. It can be invoked from another service with an appropriate transaction. The `@ReadOnlyProperty` annotation on the `Customer` entity does not block this Cypher statement, because Cypher operates directly on the graph rather than writing properties via entity mapping.

## 5. Boundaries of @ReadOnlyProperty

It is important to understand precisely what the annotation protects and what it does not.

**The annotation applies to entity save operations through SDN mapping.** The annotated property can still be read when SDN hydrates the entity. When SDN writes the entity, this property does not participate in entity-mapping writes.

**The annotation is not a database security constraint.** It does not prevent users with Neo4j access from running Cypher `CREATE`, `MERGE`, `SET`, or `DELETE`. Nor does it prevent another repository, another application, or another synchronization process from modifying the relationship.

The read-only scope is tied to the annotated property. If the same relationship is also mapped via another writable property, saving through that other property can still write the relationship. Therefore, inspect all mapping paths targeting the same edge type, especially when a model declares relationships on both sides.

**The annotation does not make the Java object immutable.** The in-memory collection can still be mutated if declared mutable. However, those changes are not persisted through the read-only annotated property. If the application should prevent misunderstandings, expose a read-only collection view or omit the setter.

**The annotation does not replace transactions.** It does not define atomic boundaries across multiple operations. If a business operation updating a node and a writable relationship must succeed or fail together, use a transaction at the service layer.

**The annotation does not replace access control.** If a service must strictly never write a certain relationship type, enforce authorization at the application layer, via database credentials/roles, or through service architecture. Do not use the annotation as an access control mechanism.

These distinctions are especially important when multiple bounded contexts share one graph. Each service should know which data it owns, which data is read-only, and where the authoritative write points live.

## 6. Using @ReadOnlyProperty for Relationship Properties

A relationship can be mapped to a dedicated class using `@RelationshipProperties`. When the entire relationship is read-only, you can annotate the relationship field on the root entity as read-only:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    @ReadOnlyProperty
    @Relationship(type = "MEMBER_OF", direction = Direction.OUTGOING)
    private Set<Membership> memberships = new LinkedHashSet<>();

    // Constructors, getters, and setters omitted.
}

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    private String role;

    private LocalDate joinedAt;

    @TargetNode
    private Group group;

    // Constructors, getters, and setters omitted.
}
```

`Membership` lets the application read relationship properties such as `role` and `joinedAt`. Because `memberships` is annotated with `@ReadOnlyProperty`, SDN does not use this collection to write relationships when saving `Customer`.

This is an appropriate choice when membership relationships are managed by another service while the current application needs to display the role and join date. If the application needs to update a role, perform it through a deliberate write flow, such as a custom Cypher query or a service that owns that relationship.

If only a single property on a node or relationship needs to be read without being written, identify the exact property to annotate. The annotation's scope is the annotated property; do not assume all other entity properties or relationships automatically become read-only.

## 7. Choosing Entity Mapping vs. Custom Queries for Read-Only Data

Not every read screen needs to hydrate a full entity graph. When only a few fields from nodes and relationships are needed, a projection or DTO is often a simpler choice.

For example, a screen needs only the customer name, recommended product name, and recommendation timestamp:

```java
public interface RecommendationView {
    String getCustomerName();
    String getProductName();
    LocalDateTime getRecommendedAt();
}
```

The repository can query directly:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    @Query("MATCH (c:Customer)-[r:RECOMMENDED]->(p:Product) " +
           "WHERE c.id = $customerId " +
           "RETURN c.name AS customerName, " +
           "p.name AS productName, " +
           "r.recommendedAt AS recommendedAt " +
           "ORDER BY r.recommendedAt DESC")
    List<RecommendationView> findRecommendations(
            @Param("customerId") String customerId);
}
```

The projection contains only the data the screen uses. This query does not require the `Customer` entity to have a `recommendations` field. Nor does it depend on `@ReadOnlyProperty`, since results are mapped directly into the projection.

Choose based on your needs:

| Need | Approach |
|---|---|
| Need domain entities and relationship collections for traversal | Entity mapping with `@Relationship` |
| Need to read a relationship without `save()` writing it | `@ReadOnlyProperty` on the relationship field |
| Need only a few attributes for display or reporting | Custom query with projection/DTO |
| Need to update relationships by custom business rules | Custom Cypher in a service/repository with clear transaction boundaries |

## 8. Testing Read and Write Behavior

A good test should verify both halves of the contract: the relationship is read into the entity, and mutations to the read-only field are not written back via `save()`.

Example integration test scenario:

```java
@DataNeo4jTest
class CustomerReadOnlyRelationshipTest {

    @Autowired
    private CustomerRepository customerRepository;

    @Autowired
    private Neo4jClient neo4jClient;

    @Test
    void shouldReadButNotWriteRecommendations() {
        // Create Customer, Product, and RECOMMENDED relationship.
        // Read Customer via repository.
        // Verify recommendations contains the expected Product.
        // Mutate the recommendations collection on the object.
        // Call save(customer).
        // Use independent Cypher to verify the relationship in the graph
        // remains unchanged from before save.
    }
}
```

You can use `Neo4jClient` or a repository test query to verify graph state. Do not check only the collection on the Java object after calling `save()`, because the object still holds in-memory data; what must be verified is the relationship persisted in Neo4j.

Additional cases to include:

1. An entity with one read-only relationship and one writable relationship.
2. Saving a node property change does not drop the read-only relationship.
3. Mutating the read-only collection neither creates nor deletes edges.
4. A relationship updated via custom Cypher can still be modified.
5. Read-only relationship properties load with all required attributes.
6. A transaction rollback reverts write operations within that transaction's scope.

When multiple services or concurrent transactions update the graph, test independent write workflows to verify data ownership boundaries are respected.

## 9. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming `INCOMING` means read-only | Relationship can still fall inside the mapping write scope | Use `@ReadOnlyProperty` when read-only behavior is needed |
| Assuming a read-only relationship will not be loaded | Application lacks data for display | The annotation still allows reading the property |
| Mutating a read-only collection expecting `save()` to update the graph | In-memory changes are not written via that mapping | Use an explicit write flow for the relationship |
| Using the annotation as an authorization mechanism | Cypher or other apps can still write to the graph | Enforce permissions at the database and application layers |
| Using full entities for small reports | Loads unnecessary object graphs and relationships | Use projections or DTOs |
| Not verifying graph state after save | Fails to catch relationships accidentally written via another mapping | Re-read directly from Neo4j after operations |
| Marking every field read-only without defining ownership | Business write flows become unclear | Clearly identify the owning service for each node and relationship |

## 10. Self-Check

1. Does `@ReadOnlyProperty` cause a relationship to disappear from entity read results?
2. What is the difference between `Direction.INCOMING` and `@ReadOnlyProperty`?
3. When calling `save()` on an entity with a read-only relationship field, how does SDN handle that field?
4. Does the annotation prevent a standalone Cypher statement from creating or deleting the relationship?
5. When a relationship has its own properties but should only be read, how can `@RelationshipProperties` be combined with `@ReadOnlyProperty`?
6. Why can a projection be more suitable than entity mapping for a reporting screen?
7. What must be verified in an integration test to prove a relationship is read-only?

Create a `Customer` with a writable `PLACED` relationship and a read-only `RECOMMENDED` relationship. Load the entity, modify both collections, and call `save()`. Query the graph directly with Cypher to determine which relationship is synchronized by entity mapping. Finally, use a transactional custom query to update `RECOMMENDED` and confirm the annotation does not block that independent write path.

## References

- [Spring Data Neo4j — Object Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
- [Spring Data Commons — ReadOnlyProperty](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/ReadOnlyProperty.html)
