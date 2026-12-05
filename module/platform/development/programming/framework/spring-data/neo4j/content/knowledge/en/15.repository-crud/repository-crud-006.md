# delete, deleteById, deleteAllById, and deleteAll

Spring Data Neo4j provides deletion methods via `Neo4jRepository`, inherited from Spring Data's `CrudRepository`. Methods such as `delete(entity)`, `deleteById(id)`, `deleteAllById(ids)`, and `deleteAll()` let you delete nodes by entity instance, by identifier, or across the entire set of nodes belonging to the repository's entity type.

In Neo4j, deleting a node also affects the relationships attached to that node. Therefore, when using repository delete APIs, understand the scope of nodes deleted, relationships removed, and neighboring nodes kept intact. Choosing the right method helps prevent accidentally deleting shared data or losing business history.

## 1. CRUD Repository and the Entity to Delete

A Neo4j repository is typically declared by extending `Neo4jRepository<T, ID>`:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository extends Neo4jRepository<Product, String> {
}
```

The `Product` entity has an application-assigned `sku` identifier:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    private String name;

    protected Product() {
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
```

The `ID` type in `ProductRepository` must match the type of the `@Id` property. When using a business key such as `sku`, `findById`, `deleteById`, and `existsById` accept SKU values. If the entity uses a Neo4j-generated ID, the ID type and generated ID declaration must follow that entity's mapping.

## 2. `delete(entity)`: Deleting an Existing Entity

`delete(entity)` accepts an entity instance and instructs the repository to delete the corresponding node. This works well when the use case has loaded the entity, validated business rules, and then decided to delete it.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void deleteProduct(String sku) {
        Product product = products.findById(sku)
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        products.delete(product);
    }
}
```

The flow loads the entity by ID, confirms it exists, and calls `delete(product)`. Because the entity has been loaded, the service can also check status, ownership, or non-deletion rules before executing the operation.

Avoid constructing an empty object with only a few fields and passing it to `delete()` unless you clearly understand the ID mapping and SDN version requirements. Using a loaded entity keeps the business flow clear and reduces confusion between new data and existing entities.

## 3. `deleteById(id)`: Deleting Directly by Identifier

`deleteById(id)` deletes the entity with the matching identifier without requiring the application to load the full entity first:

```java
@Transactional
public void deleteProductById(String sku) {
    products.deleteById(sku);
}
```

This method fits when the application already has the ID and does not need to read entity data for additional business rule checks. Under the `CrudRepository` contract, if the ID does not exist in the persistence store, deleting by ID is silently ignored; the method does not return a boolean indicating whether a node was deleted.

If you need explicit feedback when the product is not found, load the entity first and then decide:

```java
@Transactional
public void deleteProductOrFail(String sku) {
    Product product = products.findById(sku)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

    products.delete(product);
}
```

Reading first adds an extra query. In systems with concurrent updates, design transactions and conflict handling appropriately; do not treat an isolated `existsById()` or `findById()` as an absolute guarantee that state will not change before the delete executes.

## 4. `deleteAllById(ids)`: Deleting a Set of Entities by ID

When you need to delete multiple entities with known identifiers, use `deleteAllById(Iterable<? extends ID> ids)`:

```java
import java.util.List;

@Transactional
public void deleteProducts(List<String> skus) {
    products.deleteAllById(skus);
}
```

This method takes a collection of IDs and deletes the corresponding entities. Non-existent IDs are ignored per the `CrudRepository` contract. The method does not return the list of deleted IDs or the count of actually deleted nodes.

Considerations:

- Validate the input ID collection before calling the repository, especially when IDs come from external requests.
- If you must verify deletion permissions or individual entity states, load and validate the records against business rules before deleting.
- For very large lists, consider splitting into appropriately sized batches and monitoring transaction duration, memory, and database load.
- Do not assume the API always executes a single Cypher statement or has identical performance across SDN versions; measure against your target version and real data.

If you need to know which IDs actually existed, query beforehand or run a custom command returning the matched count. Never infer the number of deleted nodes solely from the size of the input list.

## 5. `deleteAll(entities)` and `deleteAll()`: Two Different Scopes

`CrudRepository` has two `deleteAll` overloads that must be distinguished:

```java
products.deleteAll(productsToRemove);
products.deleteAll();
```

- `deleteAll(Iterable<? extends Product> entities)` deletes the passed entities.
- Parameterless `deleteAll()` deletes all entities of the type managed by the repository.

With `ProductRepository`, `deleteAll()` scopes to nodes mapped as `Product`; it does not mean deleting every node and all data across the entire Neo4j database. Nevertheless, if multiple application components share the `Product` label, this operation can affect all nodes matching that entity type, including nodes created by other workflows. Confirm the data scope before calling it.

`deleteAll()` is a broad operation that takes no filter criteria. Do not call it in normal business endpoints when the intent is only to remove a specific subset of products. When deleting by status or creation time, write a method with explicit conditions or parameterized custom Cypher.

## 6. Node Deletion and Relationship Cleanup

Neo4j does not allow deleting a node with `DELETE` while it still has relationships. Cypher provides `DETACH DELETE` to delete a node along with all incoming and outgoing relationships attached to it.

Example of a product referenced by multiple orders:

```cypher
MATCH (p:Product {sku: $sku})
DETACH DELETE p;
```

After this statement:

- The `Product` node is deleted.
- Relationships connected to the product, such as `CONTAINS`, are deleted.
- Nodes at the other end, such as `PurchaseOrder`, remain intact.
- Properties on the deleted relationships are also gone.

SDN's entity deletion methods handle detaching relationships attached to the deleted node according to the framework's persistence mechanism. That does not mean neighboring nodes are deleted as well. When writing custom Cypher, deliberately choose between `DELETE` and `DETACH DELETE` based on your intent.

In particular, if relationships carry historical data such as line-item quantity and unit price, deleting a `Product` node can also remove those historical relationships. Consider retention policies, auditing, and data lifecycle before deleting a shared node.

## 7. Deleting a Relationship While Keeping Both Nodes

You do not always need to delete a node. If the goal is only to remove a link between two entities, delete the relationship directly:

```cypher
MATCH (u:User {userId: $userId})
      -[r:MEMBER_OF {membershipKey: $membershipKey}]->
      (g:Group)
DELETE r;
```

This deletes only the matched `MEMBER_OF` relationship, while both the `User` and `Group` nodes remain. Properties on the relationship are deleted along with the relationship.

If the relationship is mapped using `@RelationshipProperties`, consider updating the collection on the root entity through SDN or using custom Cypher with explicit predicates. After updating directly with Cypher, avoid continuing to save an outdated object graph that may still contain the deleted relationship without resynchronizing state.

## 8. Conditional Deletion with Custom Cypher

Standard CRUD methods delete by entity or by ID. If you need business conditions such as only deleting discontinued products that are no longer referenced, write a dedicated query:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    @Query("""
        MATCH (p:Product {sku: $sku, status: 'DISCONTINUED'})
        WHERE NOT EXISTS {
            MATCH (:PurchaseOrder)-[:CONTAINS]->(p)
        }
        DETACH DELETE p
        RETURN count(p) AS deletedCount
        """)
    long deleteDiscontinuedIfUnused(@Param("sku") String sku);
}
```

This example deletes only products whose status is `DISCONTINUED` and that have no `CONTAINS` relationship from an order. `deletedCount` reports how many nodes were matched and deleted. Adjust the conditions to match your real model: a product might still have other relationships such as `SIMILAR_TO`, `SUPPLIED_BY`, or `STORED_AT`, and those links should also be considered before deletion.

Custom delete queries should make match conditions explicit and return a count if the use case needs confirmation. Avoid concatenating input strings into Cypher; use parameters such as `$sku`.

## 9. Transactions and Business Rules When Deleting

A single delete operation can affect many relationships. If a use case needs to validate conditions, record an audit log, and delete data in one unit of work, place the operations in a service annotated with `@Transactional`:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductDeletionService {

    private final ProductRepository products;
    private final ProductAuditRepository audits;

    public ProductDeletionService(ProductRepository products,
                                  ProductAuditRepository audits) {
        this.products = products;
        this.audits = audits;
    }

    @Transactional
    public void remove(String sku) {
        Product product = products.findById(sku)
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        audits.recordDeletion(product.getSku(), product.getName());
        products.delete(product);
    }
}
```

This is an illustrative example; `ProductAuditRepository` represents the application's auditing mechanism. If audit records are written to the same Neo4j database using the same transaction manager, the audit change and the deletion can commit or roll back together. If auditing resides in a separate system, a Neo4j transaction alone does not guarantee cross-system atomicity; an event mechanism or appropriate coordination workflow is needed.

Transactions also do not replace authorization checks and domain rules. Define who is permitted to delete, which conditions block deletion, and how related data must be preserved.

## 10. Hard Delete vs. Soft Delete?

A hard delete removes a node or relationship from the graph. In many business scenarios, history or recoverability is required; in those cases, you can use soft deletion via a status property:

```cypher
MATCH (p:Product {sku: $sku})
SET p.status = 'ARCHIVED',
    p.archivedAt = datetime();
```

Soft deletion preserves nodes and relationships, so read queries must filter by status appropriately. It is useful when auditing, restoration, preserving historical references, or deferring cleanup to a later purge job is required. However, soft deletion does not hide data automatically; all business queries must consistently apply the status filter.

Choose a strategy based on data lifecycle:

| Need | Approach |
|---|---|
| Test data or unreferenced data | Hard delete by ID or explicit condition |
| Preserving transaction history | Keep historical nodes/relationships or snapshot required data |
| Hiding from business flows while keeping recoverable | Soft delete with status and archival timestamp |
| Removing data per retention policy | Scoped purge process with checks and auditing |

## 11. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Confusing `deleteById` with deleting a relationship | The node is deleted along with its attached relationships | Use Cypher `DELETE r` if you only want to remove a link |
| Calling `deleteAll()` when intending to delete a small subset | All nodes of the repository's entity type may be deleted | Use `deleteAllById` or a conditional query |
| Assuming the node at the other end is also deleted | Incorrect expectations about remaining data | Remember neighboring nodes stay intact while relationships on the deleted node are removed |
| Deleting a shared node without checking references | Loss of related relationships and business data | Check relationships and domain rules before deleting |
| Expecting `deleteById` to return success status | Cannot tell from the return value whether the ID existed | Load the entity first or use a custom query returning a count |
| Using `DELETE` in Cypher on a node that still has relationships | Neo4j rejects the operation | Use `DETACH DELETE` if the intent is to delete the node with its relationships |
| Updating via Cypher and then saving an old entity | In-memory object graph may be out of sync | Reload the entity or close the transaction/context appropriately |
| Hard-deleting data that requires auditing | Loss of traceability or recovery capability | Consider archiving, soft delete, or recording audit trails before purging |

## 12. Practice Exercise

Create a product and two orders referencing it:

```cypher
CREATE (p:Product {sku: 'PRD-900', name: 'Keyboard', status: 'ACTIVE'})
CREATE (o1:PurchaseOrder {orderId: 'ORD-900'})
CREATE (o2:PurchaseOrder {orderId: 'ORD-901'})
CREATE (o1)-[:CONTAINS {quantity: 2}]->(p)
CREATE (o2)-[:CONTAINS {quantity: 1}]->(p);
```

Complete the following tasks:

1. Write `ProductRepository` extending `Neo4jRepository<Product, String>`.
2. Use `deleteById("PRD-900")` in a test environment and observe the product node and `CONTAINS` relationships affected.
3. Recreate the data, then use `deleteAllById(List.of("PRD-900", "UNKNOWN"))` and explain why the non-existent ID is ignored.
4. Create several more products and call `deleteAll()` in a test database; verify that the scope is limited to `Product` nodes managed by the repository.
5. Use Cypher `DELETE r` to remove one `CONTAINS` relationship while keeping both endpoint nodes.
6. Write a custom query that deletes only `DISCONTINUED` products that are no longer referenced by any order.
7. Try transitioning a product to `ARCHIVED` instead of hard-deleting it, and update read queries to exclude archived products.

After completing the exercise, you should be able to distinguish deleting a single entity, deleting by ID, deleting multiple IDs, and deleting all entities of a repository, as well as explain the impact of node deletion on relationships and neighboring nodes.

## Conclusion

`delete(entity)` deletes a loaded entity, `deleteById(id)` deletes by identifier, `deleteAllById(ids)` deletes a set of entities by ID, and `deleteAll()` deletes all entities of the type managed by the repository. When a node is deleted, relationships attached to it are removed while neighboring nodes remain. If you only need to remove a link, delete the relationship directly with Cypher. For shared data or data requiring history, check references and consider soft deletion before hard deletion. Place validation, auditing, and deletion steps inside an appropriate transaction to protect application consistency.
