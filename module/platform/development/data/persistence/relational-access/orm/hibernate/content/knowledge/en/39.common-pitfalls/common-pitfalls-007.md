# Calling merge and Continuing to Modify the Detached Object Instead of the Managed Result

## 1. A Subtle Bug: Calling merge Properly Yet Modifying the Wrong Object

A service receives a detached entity, calls `merge`, and then keeps modifying the input object:

~~~java
PurchaseOrder detached = loadFromPreviousRequest();

entityManager.merge(detached);

detached.setStatus("CONFIRMED");
~~~

A developer might assume `merge` reattached the `detached` object itself back into the persistence context. However, under Jakarta Persistence semantics, `merge` copies the source object's state into a managed instance and returns that managed instance. The input object remains detached.

The snippet above can lose the `CONFIRMED` change: Hibernate tracks the returned managed instance, whereas `setStatus` mutates the old detached object. Without a subsequent `merge`, that change is not written to the database by dirty checking.

Correct way:

~~~java
PurchaseOrder managed = entityManager.merge(detached);
managed.setStatus("CONFIRMED");
~~~

Or in many business workflows, load the managed entity inside the transaction, check permissions and business rules, and mutate the managed entity directly.

This bug commonly occurs after:

- An entity is serialized to JSON and sent back in another request.
- An entity is loaded in an earlier transaction and then used outside the transaction.
- A service receives an object from a cache, message, or another layer.
- A developer calls `clear`, `detach`, or closes the persistence context.
- Spring Data `save` returns a different instance yet code ignores the return value.
- A DTO is converted into a detached entity and its entire state is merged.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish new, managed, detached, and removed entity states.
2. Explain accurately what `EntityManager.merge` does and which object it returns.
3. Distinguish `merge` from `persist`, `update`, and reattach.
4. Understand why the input object does not become managed after `merge`.
5. Use the return values of `merge` and Spring Data `save`.
6. Identify lost updates caused by mutating the wrong detached object.
7. Understand the impact of cascade `MERGE` on an association graph.
8. Avoid merging an entire entity from a request DTO and overwriting data unintentionally.
9. Handle lazy associations, collections, orphan removal, and optimistic locking.
10. Test object identity, persistence context membership, and database state.
11. Choose between merging detached state and load-then-update managed state.

Examples use Java 17+, Jakarta Persistence, Hibernate ORM 6.x, and Spring Data JPA. Some exceptions/timings depend on provider and transaction boundaries, while core `merge` rules are defined by Jakarta Persistence.

## 3. Four Entity States

A JPA entity has a lifecycle. The same Java object can transition through different states relative to a persistence context.

| State | Meaning | Dirty checking |
|---|---|---|
| New / transient | New object, not yet managed by a persistence context and no corresponding row yet | Not tracked |
| Managed / persistent | Entity belongs to the current persistence context | Yes |
| Detached | Entity was previously managed but no longer belongs to that persistence context | No |
| Removed | Managed entity marked for deletion | Provider deletes on flush/commit |

### 3.1. New entity

~~~java
PurchaseOrder order = new PurchaseOrder();
order.setOrderNumber("SO-001");
~~~

The newly instantiated object is not yet managed by `EntityManager`.

### 3.2. Managed entity

~~~java
entityManager.persist(order);
~~~

After `persist`, the entity becomes managed. Or:

~~~java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, id);
~~~

If found, the returned entity belongs to the current persistence context.

### 3.3. Detached entity

~~~java
entityManager.detach(order);
~~~

An entity can also become detached when the `EntityManager`/`Session` closes, the persistence context is cleared, or the lifecycle scope ends. The object remains on the heap, yet Hibernate no longer tracks changes to it.

### 3.4. Removed entity

~~~java
entityManager.remove(order);
~~~

The entity is marked removed in the persistence context; SQL `DELETE` typically executes at flush.

### 3.5. State Is a Relationship Between an Object and a Persistence Context

An object does not carry a global "managed" flag on its own. An entity can be managed in `EntityManager` A while detached with respect to `EntityManager` B. Do not share managed entities across multiple threads/`EntityManager`s.

## 4. What Is a Persistence Context?

A persistence context is the workspace in which JPA/Hibernate manages entity instances. It maintains an identity map: within the same context, a persistent identity (entity type + primary key) is represented by a single unique managed instance.

~~~text
EntityManager / Persistence Context
  |
  +-- PurchaseOrder#101 -> managed instance A
  +-- Customer#21       -> managed instance B
  +-- OrderItem#501     -> managed instance C
~~~

When querying Order 101 again inside the same context, the provider generally returns the same managed instance A rather than instantiating another managed object for the same identity.

### 4.1. Dirty checking

~~~java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, 101L);

order.setStatus("CONFIRMED");
~~~

Calling `update` is unnecessary for Hibernate to know a managed entity changed. On flush, the provider emits an `UPDATE` if state changed.

### 4.2. Detached objects have no dirty checking

~~~java
entityManager.detach(order);
order.setStatus("CONFIRMED");
~~~

Changes on a detached object are not automatically written to the database.

### 4.3. Merge transfers state into the context

Merge does not reopen the old persistence context. It brings state from the detached object into an instance managed by the current context.

## 5. Exact Semantics of EntityManager.merge()

~~~java
PurchaseOrder managed = entityManager.merge(detached);
~~~

Conceptually:

1. The provider receives the source object's state.
2. The provider finds or creates a corresponding managed target instance in the persistence context.
3. The source object's state is copied into the target object according to mapping and cascade semantics.
4. The provider returns the managed target object.
5. The source object remains detached if it started detached.

### 5.1. Two Variables Can Have Different Object Identities

~~~java
PurchaseOrder managed = entityManager.merge(detached);
assertNotSame(detached, managed);
~~~

This is normal behavior and usually the single most important thing to remember.

### 5.2. Same Persistent Identity, Different Java Objects

~~~text
detached object: PurchaseOrder#101, status=DRAFT
       |
       | merge()
       v
managed object:  PurchaseOrder#101, status=DRAFT
~~~

Both objects can represent the same row ID 101, yet only the managed object belongs to the current persistence context.

### 5.3. Mutating the Source Object After Merge Does Not Mutate the Target

~~~java
PurchaseOrder managed = entityManager.merge(detached);
detached.setStatus("CONFIRMED");
// managed may still be DRAFT.
~~~

This is the exact bug of this lesson.

### 5.4. Always Use the Return Value

~~~java
PurchaseOrder managed = entityManager.merge(detached);
managed.setStatus("CONFIRMED");
~~~

If the method returns an entity, return the managed instance or a DTO mapped from the managed instance per transaction design.

## 6. Complete Bug Example

Entity:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(nullable = false)
    private String orderNumber;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {}

    public void setStatus(String status) {
        this.status = status;
    }

    public String getStatus() {
        return status;
    }
}
~~~

Wrong service:

~~~java
@Transactional
public void confirm(PurchaseOrder detached) {
    entityManager.merge(detached);
    detached.setStatus("CONFIRMED");
}
~~~

Suppose the detached object has ID 101 and status `DRAFT`:

1. `merge(detached)` creates/retrieves a managed instance in the context.
2. `DRAFT` state is copied into the managed instance.
3. The method discards the returned reference.
4. `detached.setStatus` mutates the source object.
5. When the transaction flushes, the managed instance can still be `DRAFT`.
6. The database keeps `DRAFT`, even though the detached object outside shows `CONFIRMED`.

### 6.1. Minimal Fix

~~~java
@Transactional
public void confirm(PurchaseOrder detached) {
    PurchaseOrder managed = entityManager.merge(detached);
    managed.setStatus("CONFIRMED");
}
~~~

### 6.2. Load-Then-Update Fix

~~~java
@Transactional
public void confirm(Long orderId) {
    PurchaseOrder managed = entityManager.find(
        PurchaseOrder.class, orderId);

    if (managed == null) {
        throw new OrderNotFoundException(orderId);
    }

    managed.setStatus("CONFIRMED");
}
~~~

This approach is usually easier to control for a business command: the service loads current state, validates conditions, and mutates the managed entity.

## 7. Merge Is Not Reattach

Some older Hibernate APIs had `Session.update` or the concept of reattaching a detached object. JPA `merge` has different semantics.

| Operation | Meaning |
|---|---|
| `persist(newEntity)` | Puts a new entity into managed state; expects `INSERT` |
| `merge(detached)` | Copies state into a managed instance; returns the managed instance |
| `find(type,id)` | Loads/retrieves managed instance by identity |
| `detach(entity)` | Removes entity from persistence context |
| `clear()` | Detaches all managed entities |
| `remove(managed)` | Marks managed entity for deletion |

### 7.1. Accurate Phrasing

Saying `merge` reattaches an entity easily misleads readers into thinking the source object itself becomes managed again. More accurate phrasing: `merge` copies state into a managed instance.

### 7.2. Hibernate Session.merge()

Hibernate `Session.merge` provides similar behavior to JPA. Do not switch to native APIs expecting the source object to be attached; verify API semantics for your exact version.

### 7.3. JPA Has No EntityManager.update()

JPA does not provide `EntityManager.update` in the legacy Hibernate sense. Managed entities are dirty-checked automatically; detached state requires `merge` or loading a managed entity and applying changes.

## 8. How Do Persist and Merge Differ?

### 8.1. Persist for New Entities

~~~java
PurchaseOrder order = new PurchaseOrder();
order.setOrderNumber("SO-001");
entityManager.persist(order);
~~~

The input object itself becomes managed in the context.

### 8.2. Merge for Detached/Existing State

~~~java
PurchaseOrder managed = entityManager.merge(detached);
~~~

The returned object is managed; the source object is not reattached.

### 8.3. Persisting a Detached Entity

~~~java
entityManager.persist(detached);
~~~

This is not a way to reattach a detached entity. The provider may throw `EntityExistsException` or `PersistenceException` when detecting an existing persistent identity; detection timing depends on the provider.

### 8.4. Merging a New Entity

JPA `merge` can also accept a new/transient entity: the provider creates a new managed instance and copies state; `INSERT` executes according to lifecycle. `persist` is usually the clearer choice when creating new entities.

### 8.5. Comparison Table

| Question | persist | merge |
|---|---|---|
| Typical input | New entity | Detached or new state |
| Does input object become managed? | Yes | If detached, stays detached |
| Return value | `void` | Managed instance |
| Need to keep returned object? | No return value | Yes, if further operations follow |
| State copied to another instance? | Not under merge semantics | Yes |
| Purpose | Start persistence lifecycle | Sync state into context |

## 9. Why Can Merge Return a Different Object?

A single persistence context cannot manage two distinct object instances for the same persistent identity.

~~~java
PurchaseOrder managedExisting =
    entityManager.find(PurchaseOrder.class, 101L);

PurchaseOrder detached = detachedCopyWithId(101L);
detached.setStatus("CONFIRMED");

PurchaseOrder result = entityManager.merge(detached);
~~~

The provider copies state into `managedExisting` and returns that managed instance. Typically:

~~~java
assertSame(managedExisting, result);
assertNotSame(detached, result);
~~~

### 9.1. Avoiding Two Managed Copies of the Same ID

If the provider simply attached the detached object when the context already held an instance with the same ID, the identity map would be violated. Merge consolidates state into the existing managed instance.

### 9.2. Merge Is Not a Simple Shallow Object Copy

The provider handles mapped attributes, relationships, cascades, versions, and entity identity. Do not assume only something like `BeanUtils.copyProperties` is invoked.

### 9.3. Merge Can Emit SQL

Merging a detached entity may require the provider to read the target entity to copy/compare state. SQL timing depends on provider, identity availability, mappings, and context. Do not assume `merge` is always purely an in-memory operation.

## 10. Spring Data JPA save() Also Requires Keeping the Return Value

Repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
~~~

Spring Data JPA `save(entity)` typically selects:

- `EntityManager.persist(entity)` if the entity is determined to be new.
- `EntityManager.merge(entity)` if the entity is determined to be existing.

Therefore:

~~~java
PurchaseOrder saved = repository.save(entity);
~~~

is the safe pattern when the caller needs the managed/returned instance.

### 10.1. Bug: Ignoring the Return Value

~~~java
repository.save(detached);
detached.setStatus("CONFIRMED");
~~~

If Spring Data picks `merge`, `detached` stays detached. Subsequent mutations are not dirty-checked.

### 10.2. Correct Pattern

~~~java
PurchaseOrder managed = repository.save(detached);
managed.setStatus("CONFIRMED");
~~~

### 10.3. save() Does Not Always Call Merge

If the entity is new and Spring Data chooses `persist`, the input object itself becomes managed. Consequently, the bug can appear selectively for entities with different ID/version/new-detection states, making tests pass for one case while failing for detached cases.

### 10.4. Do Not Call save() After Every Setter on a Managed Entity

Inside a transaction, an entity loaded from a repository is already managed. Dirty checking suffices to persist changes on flush:

~~~java
@Transactional
public void confirm(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();
    order.setStatus("CONFIRMED");
}
~~~

Calling `save` again is unnecessary. What matters is that the transaction and persistence context remain open.

### 10.5. saveAndFlush()

`saveAndFlush` forces a flush after saving per Spring Data implementation. It does not turn a detached input into managed if the execution path uses `merge`; still use the return value.

## 11. Spring Data New-Entity Detection Can Cause Varying Behavior

Spring Data JPA must decide whether an entity is new or existing.

### 11.1. Null ID

With standard generated IDs, a `null` ID is typically treated as new.

### 11.2. Non-Null ID

With assigned IDs/UUIDs, a pre-populated ID can cause the entity to be treated as existing, depending on version properties and entity metadata.

### 11.3. @Version

A nullable non-primitive version property may be used in new detection. If version is `null`, the entity can be recognized as new even when the ID is already assigned.

### 11.4. Persistable.isNew()

Spring Data lets entities implement `Persistable<ID>` to control new detection. Manage the new/persisted flag carefully across lifecycles.

### 11.5. Why Does This Relate to the Merge Bug?

The exact same lines:

~~~java
repository.save(entity);
entity.setStatus("CONFIRMED");
~~~

can work when `save` invokes `persist` yet fail when `save` invokes `merge`. Retaining the return value prevents code from depending on whether the input happened to be persisted or merged.

## 12. Merge and Cascade MERGE

An association may declare:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.MERGE
)
private List<OrderItem> items;
~~~

When merging `Order`, the state of associated entities with cascade `MERGE` can be merged recursively.

### 12.1. Cascade MERGE Does Not Attach Source Children

Each detached child can be copied into a corresponding managed child instance. Continuing to mutate list/child objects in the detached graph after merge does not propagate those changes into the managed graph.

### 12.2. Keep Using the Managed Graph

~~~java
PurchaseOrder managed = entityManager.merge(detached);

for (OrderItem item : managed.getItems()) {
    item.setQuantity(item.getQuantity() + 1);
}
~~~

Operate on the managed association/children inside the context.

### 12.3. Cascade MERGE Is Not Cascade PERSIST

`CascadeType.MERGE` and `CascadeType.PERSIST` have different semantics. If a new child is attached to a detached parent, understand which cascade operations apply and how the provider handles state.

### 12.4. Broad Cascade ALL Can Merge Graphs Unintentionally

`CascadeType.ALL` includes `MERGE`, `PERSIST`, `REMOVE`, `REFRESH`, and `DETACH`. Use `ALL` on an association only when lifecycle ownership truly requires it. Do not add cascade `MERGE` everywhere to fix detached errors.

## 13. Merging a Graph Can Load Lots of Data and Cause N+1

A detached graph may look like:

~~~text
Order
  -> Customer
  -> Items[]
      -> Product
  -> Shipments[]
      -> Warehouse
~~~

Merging a large detached graph may require the provider to read current state of target entities, check identities, and copy associations.

### 13.1. Costs

- Multiple SELECTs to find/load managed targets.
- Dirty checking over a large graph.
- Deep cascade traversal.
- Conflicts between the detached graph and current state.
- Increased memory in the persistence context.

### 13.2. Do Not Merge a Graph Just to Edit One Field

If a command only changes `status`, loading the managed `Order` and invoking a domain method is clearer and usually emits less SQL.

### 13.3. A Merged Graph May Contain Unloaded Associations

A detached object might carry an empty collection because a serializer omitted the association, rather than the collection actually being empty in the database. Merging the graph can copy that state onto the managed entity per mapping/cascade semantics and trigger unintended overwrites or orphan changes.

### 13.4. Do Not Treat a Detached Graph as a PATCH Document

A serialized entity graph lacks metadata to distinguish:

- Omitted field.
- Explicit `null` field.
- Unloaded collection.
- Intentionally emptied collection.

Use commands/DTOs with explicit semantics instead of merging an entity graph from an HTTP request.

## 14. Detached Entities and Lazy Associations

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

After the `EntityManager` closes, a proxy may be uninitialized. Accessing:

~~~java
detached.getCustomer().getName();
~~~

can throw `LazyInitializationException` in Hibernate if the proxy needs a `Session` and none exists.

### 14.1. Merge Does Not Automatically Turn All Source Proxies into a Loaded Graph

Merge has specific semantics for loaded/unloaded state per JPA/provider. Do not rely on the detached object to traverse associations after merge; use the managed return value and an appropriate fetch plan.

### 14.2. Accessing Associations on the Managed Result

~~~java
PurchaseOrder managed = entityManager.merge(detached);
String customerName = managed.getCustomer().getName();
~~~

Still requires an open transaction/session and appropriate fetch behavior.

### 14.3. Do Not Merge Just to Avoid LazyInitializationException

If a use case only reads data, query a DTO/entity graph inside an appropriate transaction. Merge is a state-synchronization operation and can trigger unintended writes and side effects.

### 14.4. OSIV Does Not Eliminate Detached Semantics

Open Session in View can keep a `Session` open during a web request, yet it does not turn an object from a previous request into managed in the current request. Persistence context and transaction boundaries must still be understood clearly.

## 15. Merging a Detached Entity Can Overwrite Newer Data

Suppose:

1. T1 loads Order 101, status `DRAFT`, note `A`.
2. The entity becomes detached.
3. T2 changes note to `B` and commits.
4. T1 merges the old object with note `A`.

Without optimistic version conflicts or a field-level policy, `merge` can copy old state onto the managed target and overwrite newer values.

### 15.1. Merge Is Not a Patch

`merge` synchronizes the detached entity's state per persistence semantics; it does not infer which fields the user just changed.

### 15.2. @Version

~~~java
@Version
private long version;
~~~

Versioning helps detect stale updates when the provider enforces version semantics on the entity. A detached instance carrying an old version can be rejected with an optimistic locking exception instead of silently overwriting, depending on provider/lifecycle.

### 15.3. Version Does Not Solve All Partial Updates

Versioning detects conflicts at the entity level. It does not determine which DTO fields are allowed to change, which collections were unloaded, per-field merge rules, cross-entity invariants, or external side effects.

### 15.4. Testing Version Mappings

Concurrency tests should verify that the version column is mapped properly, `UPDATE` includes a version predicate, and stale writes are caught.

## 16. DTO Updates and Risk of Null Overwrites

An API receives:

~~~json
{
  "id": 101,
  "status": "CONFIRMED"
}
~~~

A developer creates a new entity:

~~~java
PurchaseOrder detached = new PurchaseOrder();
detached.setId(request.id());
detached.setStatus(request.status());
repository.save(detached);
~~~

If `save` calls `merge`, fields absent from the request yet `null` on the detached object can be copied into the managed entity, wiping out `orderNumber`, `totalAmount`, or `customer` references depending on mapping/provider semantics.

### 16.1. Entities Are Not DTOs

Do not accept a full entity from the client as an update contract. DTOs should represent the exact updatable fields and null/omitted semantics.

### 16.2. Load Then Apply Command

~~~java
@Transactional
public void updateStatus(
        Long orderId,
        UpdateOrderStatusCommand command) {

    PurchaseOrder managed = repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    managed.changeStatus(command.status());
}
~~~

Fields outside the command remain untouched because they are not copied from an incomplete object.

### 16.3. PATCH Must Distinguish Omitted from Null

If `null` means clearing a value while omitted means leaving it unchanged, the DTO must express those two states clearly. A plain Java field being `null` cannot distinguish them.

### 16.4. Collection Replacement Needs Explicit Semantics

A request with `items=[]` may mean deleting all items; a request omitting `items` may mean leaving them unchanged. Do not merge a detached entity whose collection is empty simply because a serializer omitted the association.

## 17. Merge with Collections and orphanRemoval

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderItem> items = new ArrayList<>();
~~~

### 17.1. An Unloaded Detached Collection Is Not an Empty Collection

If a DTO/serializer constructs an entity with `items` as an empty `ArrayList`, the source object appears to have an empty collection. On merge, the provider may process collection state/cascade and orphan removal per persistence semantics. This can trigger unintended child `DELETE`s if that state is treated as authoritative.

### 17.2. Do Not Replace Managed Collections with Detached Collections Arbitrarily

Inside a managed aggregate, manipulate collections through domain methods:

~~~java
managed.removeItem(itemId);
managed.addItem(newItem);
~~~

which is usually clearer than assigning collections from detached objects.

### 17.3. Orphan Removal Must Be Tested Against Database State

After flush, run independent SQL to check whether child rows remain or were deleted. Do not assert only collection size in memory, as in-memory collection state may not reflect actual SQL/foreign key outcomes.

### 17.4. Cascade REMOVE and Merge Graphs

Merging does not mean deleting every child missing from the source in all mappings. Behavior depends on collection loaded state, cascade, `orphanRemoval`, and provider semantics. Write tests matching actual use cases.

## 18. Merge When an Entity with the Same ID Already Exists in the Context

~~~java
PurchaseOrder managed = entityManager.find(
    PurchaseOrder.class, 101L);

PurchaseOrder detached = detachedCopyWithId(101L);
detached.setStatus("CONFIRMED");

PurchaseOrder result = entityManager.merge(detached);
~~~

In this case, the provider can copy state into the already-managed instance:

~~~java
assertSame(managed, result);
assertNotSame(detached, result);
~~~

### 18.1. Existing Managed Instances Can Be Overwritten

If `managed` had unflushed changes prior to merge, state from the detached source can conflict or overwrite depending on merge order/attribute state. Do not mix two concurrent sources of mutation without a clear policy.

### 18.2. Avoid Merging When the Context Already Holds the Managed Entity

If the entity is already loaded in the transaction, mutate the managed instance directly. Do not build a detached copy and merge it back just to update a field.

### 18.3. Do Not Keep Two Objects with the Same ID as Independent State Sources

After merge, use only the managed result for all subsequent operations. The detached object may still be held by the caller, yet should no longer be treated as the current source of state.

## 19. Merge and Optimistic Locking

~~~java
@Version
private long version;
~~~

A detached instance with version 4 while the database is already at version 5 can trigger an optimistic lock conflict at merge/flush. JPA specifies that optimistic locking checks apply to versioned entities; the exception may occur at merge, flush, or commit depending on timing/provider.

### 19.1. Do Not Ignore OptimisticLockException

When a stale write is detected:

- Roll back the transaction.
- Reload fresh state.
- Report a conflict or apply an intentional merge policy.
- Do not blindly retry with the old detached object.

### 19.2. Retries Must Be Command-Based

When retrying a `ConfirmOrder` command, load the fresh `Order` and check status/version/business rules. Do not re-merge the old detached graph, as it can overwrite newly changed state.

### 19.3. Entities Without @Version

Without optimistic versioning, concurrent detached merges can overwrite newer state undetected. Consider `@Version` for entities subject to concurrent updates.

### 19.4. Version Fields in DTOs

If an API lets clients update based on version, pass a version token/ETag and verify it in the service. Do not let clients arbitrarily overwrite the entity's version field.

## 20. Merge and Security: Do Not Trust Client-Supplied Detached Graphs

A client sends:

~~~json
{
  "id": 101,
  "organizationId": 8,
  "customer": {"id": 82},
  "status": "CONFIRMED",
  "totalAmount": 0.01
}
~~~

If the server deserializes directly into an entity and merges, the client can attempt to tamper with organization ownership, `Customer` references, total amounts, audit fields, approval states, or versions.

### 20.1. Merge Is Not Authorization

JPA `merge` does not check whether the caller is authorized for the entity or association. The service must verify principal, organization scope, and permissions before mutating managed state.

### 20.2. Load Scoped Entities

~~~java
PurchaseOrder managed = repository
    .findByIdAndOrganizationId(orderId, trustedOrgId)
    .orElseThrow(OrderNotFoundException::new);
~~~

### 20.3. Whitelist Field Updates

Apply only fields permitted by the command:

~~~java
managed.changeStatus(command.status());
~~~

Do not copy all request properties onto the entity.

### 20.4. Associations Must Be Loaded in Scope

If a command changes `Customer`, load `Customer` by ID + `trustedOrgId`, verify permissions and domain invariants; do not attach a stub entity from the client.

## 21. Load-Then-Update Usually Fits Business Commands

~~~java
@Transactional
public void approve(Long orderId, UserPrincipal principal) {
    Long organizationId =
        authorization.requireActiveOrganization(principal);

    PurchaseOrder order = repository
        .findByIdAndOrganizationId(orderId, organizationId)
        .orElseThrow(OrderNotFoundException::new);

    authorization.requirePermission(
        principal, organizationId, "ORDER_APPROVE");

    order.approve();
}
~~~

### 21.1. Benefits

- Works with a managed entity.
- Reads current state within transaction/isolation.
- Domain methods enforce invariants.
- Updates only permitted fields.
- Combines cleanly with `@Version` and authorization.
- Avoids merging detached graphs.

### 21.2. Dirty Checking Persists Changes

When the transaction flushes/commits, Hibernate emits `UPDATE` if state changed. No need to call `repository.save(order)` again in the same transaction.

### 21.3. Scoped Queries Prevent IDOR

Look up entities by both ID and organization scope after verifying membership. An ID alone does not prove access rights.

### 21.4. When Does Merge Still Make Sense?

Merge can fit when a detached graph is constructed in an intentional persistence workflow; the state source is authoritative and complete; the cascade graph is controlled; optimistic locking/versioning is handled; and the caller uses the managed result.

## 22. Create Command DTOs Instead of Sending Detached Entities

~~~java
public record ConfirmOrderCommand(
    String confirmationReference,
    long expectedVersion
) {}
~~~

Service:

~~~java
@Transactional
public void confirm(
        Long orderId,
        Long organizationId,
        ConfirmOrderCommand command) {

    PurchaseOrder order = repository
        .findByIdAndOrganizationId(orderId, organizationId)
        .orElseThrow(OrderNotFoundException::new);

    if (order.getVersion() != command.expectedVersion()) {
        throw new ConcurrentOrderModificationException();
    }

    order.confirm(command.confirmationReference());
}
~~~

The example assumes exposing a version getter and defining corresponding domain exceptions. The key point: commands express intent rather than carrying full entity state to merge.

### 22.1. Commands Can Be Immutable

Java `record`s make command payloads explicit and prevent mutation during processing.

### 22.2. Validation in Service/Domain

Check current status, permissions, `Customer` state, amount, and transition rules against managed state. Do not rely on client-sent state.

### 22.3. Response DTOs

After updating, map results from the managed entity to a response DTO before the persistence context closes. Do not return wide detached graphs unnecessarily.

## 23. Detached State from REST Serialization

A common pitfall:

~~~java
@PutMapping("/orders/{id}")
public PurchaseOrder update(
        @PathVariable Long id,
        @RequestBody PurchaseOrder order) {
    order.setId(id);
    return repository.save(order);
}
~~~

### 23.1. Why Is This Dangerous?

- The request body becomes a detached/new-shaped entity.
- Clients can send disallowed fields.
- Null fields can overwrite database values.
- Collections may be missing or empty.
- Associations may point to another tenant.
- Version conflicts are not handled cleanly.
- Lazy proxies/serialization cycles can throw errors.

### 23.2. Separate Request DTO

~~~java
public record UpdateOrderRequest(
    String deliveryNote,
    String requestedDeliveryDate
) {}
~~~

### 23.3. Load and Apply

~~~java
@Transactional
public OrderResponse update(
        Long id,
        Long organizationId,
        UpdateOrderRequest request) {

    PurchaseOrder order = repository
        .findByIdAndOrganizationId(id, organizationId)
        .orElseThrow(OrderNotFoundException::new);

    order.updateDeliveryDetails(
        request.deliveryNote(),
        parseDate(request.requestedDeliveryDate())
    );

    return mapper.toResponse(order);
}
~~~

### 23.4. PUT vs. PATCH

PUT typically expresses replacement per resource contract; PATCH expresses partial modification. Entity `merge` does not provide those HTTP semantics automatically. Define field presence/null behavior explicitly.

## 24. Detached Graphs from Caches or Message Queues

Entities may be serialized into Redis/application caches, Kafka/RabbitMQ messages, distributed sessions, or batch files. After deserialization, they are brand-new Java objects outside any earlier persistence context.

### 24.1. Do Not Treat Serialized Entities as Managed Snapshots

They may be stale, missing associations, missing lazy state, or from a different schema version.

### 24.2. Messages Should Carry Commands/Identifiers

~~~json
{
  "eventType": "ConfirmOrderRequested",
  "orderId": 101,
  "organizationId": 7,
  "requestedBy": 42,
  "expectedVersion": 4
}
~~~

The consumer loads the managed entity by ID/scope, validates the contract, and applies the command.

### 24.3. Idempotency

Messages can be redelivered. Load fresh managed state and check status/idempotency keys before executing; do not merge an old entity snapshot from the message.

### 24.4. Schema Evolution

Serialized entities are coupled to Java class structures and mapping versions. Command/event DTOs with versioned contracts are easier to evolve than entity graphs.

## 25. Merge and @DynamicUpdate

Hibernate `@DynamicUpdate` can generate `UPDATE` statements containing only columns changed per dirty state. However, it does not turn `merge` into a partial patch.

### 25.1. Merge Still Copies Source State

If the detached source has a `null` field, that field can still become managed state; dynamic update can emit an `UPDATE` for that column because it changed.

### 25.2. Dynamic Update Does Not Know Omitted Fields

A JPA entity cannot tell whether a JSON field was omitted. A `null` on the entity represents `null` state, not "unchanged."

### 25.3. Partial Updates Should Be Modeled as Commands

Set only requested fields. If specific columns need direct updates, use explicit JPQL/native updates with clear predicates and version checks.

### 25.4. Test Updated SQL Columns

If performance/trigger logic depends on which columns are updated, capture SQL or verify row/audit state. Do not use `@DynamicUpdate` to mask detached-state merge bugs.

## 26. Merge and Database-Generated Values

Databases may set default timestamps, trigger-maintained audit fields, generated columns, or version values depending on strategy.

After merge, the managed result may not immediately reflect all generated values until flush/refresh or generated-value mapping.

### 26.1. Flush

~~~java
PurchaseOrder managed = entityManager.merge(detached);
entityManager.flush();
~~~

### 26.2. Refresh When Needed

~~~java
entityManager.refresh(managed);
~~~

`refresh` reloads state per mapping from the database. Do not call `refresh` before `flush` if you want to keep pending unwritten changes; `refresh` can overwrite in-memory state with DB state.

### 26.3. Independent SQL to Verify

~~~sql
SELECT created_at, updated_at, version
FROM purchase_orders
WHERE id = :id;
~~~

A JDBC query confirms the raw row. This separates "DB wrote right yet managed object wasn't refreshed" from "DB wrote wrong."

## 27. Merge and Transaction Boundaries

~~~java
@Transactional
public void mergeAndUpdate(PurchaseOrder detached) {
    PurchaseOrder managed = entityManager.merge(detached);
    managed.setStatus("CONFIRMED");
}
~~~

### 27.1. Transaction Ending

Once the transaction ends and the persistence context closes/detaches per lifecycle, the returned managed object may become detached. Do not keep that reference, mutate it later, and expect dirty checking to work.

### 27.2. Non-Transactional Methods

Some repository methods open their own transaction, yet once the method returns, the returned entity may no longer be managed in the caller's context. If further mutations are needed, define an explicit service transaction boundary or invoke a service method owning the whole workflow.

### 27.3. @Transactional Self-Invocation

Spring proxy-based transaction management may not apply the annotation when a method calls another internally via `this`. If the transaction does not open as expected, `EntityManager` lifecycle and merge behavior can differ. Verify actual transaction boundaries.

### 27.4. Async Threads

Transactions/persistence contexts do not propagate automatically to other threads. Do not mutate managed entities from threads outside the transaction. Workers should receive IDs/commands and load entities in their own transactions.

## 28. Merge and Cascade Across Multiple Aggregate Roots

Suppose `Order` and `Customer` are two independent aggregate roots. `Order` holds a `Customer` reference:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

Adding `CascadeType.MERGE` from `Order` to `Customer` can merge `Customer` state whenever `Order` is merged.

### 28.1. Be Careful with Shared References

A `Customer` can be referenced by many `Order`s. An old detached `Customer` snapshot inside an `Order` graph can overwrite `Customer` state updated by another use case.

### 28.2. Cascade According to Ownership

Cascade `MERGE` typically fits when a child's lifecycle depends on the parent or the aggregate truly owns the child. For shared entities like `Customer`, `Product`, `User`, and `Role`, do not cascade merge everywhere automatically.

### 28.3. Load Shared Managed Entities Separately

If a command changes `Customer`, load `Customer` by ID/scope inside the transaction, then assign the managed association. Do not merge a `Customer` snapshot embedded in an `Order` request.

### 28.4. Aggregate Boundaries

If a merge has to traverse dozens of shared entities, that is often a sign of unclear persistence boundaries.

## 29. Entity Equality Does Not Make a Detached Object Managed

~~~java
PurchaseOrder a = detachedOrderWithId(101L);
PurchaseOrder b = entityManager.find(
    PurchaseOrder.class, 101L);
~~~

Both objects may return `equals == true` if entity equality is based on ID. That does not mean object `a` is managed.

### 29.1. `==` and `equals` Differ

`==` checks object identity; `equals` checks logical equality per implementation. The Hibernate persistence context manages specific instances.

### 29.2. Sets/Maps Can Cause Confusion

If detached and managed objects share the same ID and `equals`/`hashCode` consider them equal, adding both to a `Set` may retain only one. That does not automatically pick the managed object. After `merge`, retain the returned instance.

### 29.3. Do Not Use `equals` to Verify Managed State

~~~java
assertTrue(entityManager.contains(managed));
assertFalse(entityManager.contains(detached));
~~~

## 30. entityManager.contains() Helps Diagnose

~~~java
assertFalse(entityManager.contains(detached));

PurchaseOrder managed = entityManager.merge(detached);

assertTrue(entityManager.contains(managed));
assertFalse(entityManager.contains(detached));
~~~

### 30.1. `contains` Is Not a Database Existence Check

`contains` answers whether an entity belongs to the current persistence context. It does not prove the row still exists or that the transaction committed.

### 30.2. A Detached Entity Can Have a Valid ID

A non-null ID does not mean managed.

### 30.3. New Entities Also Return False

An object not yet persisted/merged also returns `false`.

### 30.4. Use `contains` in Lifecycle Tests

It is useful for proving the discarded-merge-result bug, though tests verifying persistence should still inspect database rows after flush/commit.

## 31. Test Reproducing the Discarded Merge Result Bug

~~~java
@Test
void changingDetachedInputAfterMergeDoesNotChangeManagedCopy() {
    PurchaseOrder detached = detachedOrderWithId(existingOrderId);
    detached.setStatus("DRAFT");

    entityManager.detach(detached);
    assertFalse(entityManager.contains(detached));

    PurchaseOrder managed = entityManager.merge(detached);

    assertNotSame(detached, managed);
    assertTrue(entityManager.contains(managed));
    assertFalse(entityManager.contains(detached));

    detached.setStatus("CONFIRMED");

    assertEquals("CONFIRMED", detached.getStatus());
    assertEquals("DRAFT", managed.getStatus());
}
~~~

Fixtures/constructors must set valid entity state; the example focuses on lifecycle rather than production entity creation.

### 31.1. Test Mutating the Managed Result

~~~java
managed.setStatus("CONFIRMED");
entityManager.flush();
~~~

Then a JDBC query checks:

~~~sql
SELECT status
FROM purchase_orders
WHERE id = :id;
~~~

Expect `CONFIRMED`.

### 31.2. Test Ignoring the Return Value

1. Merge detached `DRAFT`.
2. Ignore the result.
3. Set detached to `CONFIRMED`.
4. Flush.
5. JDBC query `status`.
6. Verify database remains `DRAFT` matching the merged managed state.

### 31.3. Do Not Let Test Transaction Rollback Mask Results

If using `@Transactional` on a test, a JDBC query in the same transaction after flush sees uncommitted updates. That works to verify flush; to verify commit visibility, open a new read transaction after the write transaction ends.

## 32. Testing Spring Data save() Return Values

A repository test should cover both persist and merge paths.

### 32.1. New entity

~~~java
PurchaseOrder newOrder = new PurchaseOrder();
PurchaseOrder saved = repository.save(newOrder);
~~~

On the persist path, the input generally becomes managed inside the transaction. Check:

~~~java
assertTrue(entityManager.contains(saved));
~~~

### 32.2. Detached entity

1. Load `Order`.
2. Detach/clear context.
3. Mutate detached state.
4. Call `save` and retain result.
5. Verify returned instance is managed.
6. Mutate returned instance.
7. Flush and JDBC verify.

### 32.3. Test ignoring the return value

Write a regression test for legacy code proving changes made after `save` on a detached input are not persisted.

### 32.4. New detection

If an entity uses an assigned UUID or custom `Persistable`, test `isNew()` to know whether `save` invokes `persist` or `merge`. Do not assume a non-null ID always means `merge` in every entity configuration.

## 33. Independent SQL Verification After Merge

After:

~~~java
PurchaseOrder managed = entityManager.merge(detached);
managed.setStatus("CONFIRMED");
entityManager.flush();
~~~

JDBC:

~~~java
String storedStatus = jdbcTemplate.queryForObject(
    "select status from purchase_orders where id = ?",
    String.class,
    managed.getId()
);
assertEquals("CONFIRMED", storedStatus);
~~~

### 33.1. Why Not Query via Repository Again?

A repository query may return the same managed instance already in the persistence context. A JDBC `SELECT` goes directly to the database and bypasses L1 entity instances.

### 33.2. Same Transaction

A JDBC query sharing the same transaction sees post-flush changes. It does not prove commit occurred.

### 33.3. After Commit

Use a new transaction to confirm the row persists after commit. This verifies the state visible to other transactions under isolation.

### 33.4. Triggers/Defaults

If a DB trigger changes `status`, the managed entity may not be refreshed yet. Read the raw row and call `refresh` if object state needs syncing.

## 34. Merge and Bulk/Native Updates

~~~java
PurchaseOrder managed = entityManager.find(
    PurchaseOrder.class, id);

jdbcTemplate.update(
    "update purchase_orders set status = ? where id = ?",
    "CANCELLED", id
);
~~~

The managed entity may still hold the old status. JDBC/native SQL does not update the persistence context automatically.

### 34.1. Do Not Merge an Old Detached Object After a Native Update

Merging an old snapshot can overwrite the native update with stale state.

### 34.2. Clear or Refresh

After ensuring pending ORM changes have flushed:

~~~java
entityManager.clear();
~~~

or:

~~~java
entityManager.refresh(managed);
~~~

### 34.3. Queries After Bulk DML

JPQL bulk DML can also make managed entities stale. Use `clear`/`refresh` per lifecycle.

### 34.4. Avoid Two Uncoordinated Write Paths

If one transaction mutates an entity via ORM, another uses native SQL, and a detached graph is merged later, establish optimistic locking/transaction ordering. Do not rely on Java call order to infer final database state.

## 35. Merge and Second-Level/Application Caches

A detached entity may come from a cache:

~~~java
PurchaseOrder cached = cache.get(orderId);
PurchaseOrder managed = entityManager.merge(cached);
~~~

### 35.1. Cached Snapshots Can Be Stale

Merge can copy stale values over managed state. `@Version` helps catch certain conflicts, yet cache invalidation and command semantics remain essential.

### 35.2. Do Not Cache Managed Entities

Managed entities are tied to persistence contexts/lazy proxies and should not be shared globally. Cache DTOs/immutable snapshots or identifiers instead.

### 35.3. Cache Keys Do Not Replace Authorization

If an entity belongs to an organization, cache lookups must verify scope and authorization before returning data.

### 35.4. Merge Is Not a Cache Refresh

Merge syncs object state into a persistence context; it does not refresh a distributed cache or handle invalidation automatically.

## 36. Diagnosing Issues in Production

When users report editing an object yet the database did not change, check:

1. Which transaction originally loaded the object?
2. Was the `EntityManager`/`Session` closed, cleared, or detached?
3. Was `merge`/`save` called?
4. Was the return value of `merge`/`save` discarded?
5. After merge, which variable did code mutate: source or returned managed object?
6. Did the transaction commit?
7. Was an exception or rollback-only state swallowed?
8. Did bulk/native SQL write to the same row?
9. Was there a `@Version` conflict?
10. Did caching or serialization produce a detached copy?

### 36.1. Controlled Lifecycle Logging

~~~java
log.debug("input managed={}",
    entityManager.contains(input));

PurchaseOrder managed = entityManager.merge(input);

log.debug("same instance={}", input == managed);
log.debug("input managed after merge={}",
    entityManager.contains(input));
log.debug("result managed={}",
    entityManager.contains(managed));
~~~

Do not log full entity graphs containing PII/secrets.

### 36.2. SQL Logs

Enable Hibernate SQL logging in tests or diagnostic environments to see when `INSERT`/`UPDATE` actually execute. Bind parameter logs can expose sensitive data; control log levels carefully.

### 36.3. Database Rows Are the Source of Verification

Use independent SQL to read `status`/`version`/`updated_at` after flush/commit. Do not conclude from a detached object sitting in memory.

## 37. Anti-Patterns to Avoid

### 37.1. Ignoring merge result

~~~java
entityManager.merge(detached);
detached.setName("New name");
~~~

### 37.2. Ignoring save result

~~~java
repository.save(detached);
return detached;
~~~

### 37.3. Merging entities deserialized from HTTP

~~~java
repository.save(requestMappedEntity);
~~~

### 37.4. Merging a large graph to edit one field

~~~java
entityManager.merge(orderWithEntireGraph);
~~~

### 37.5. Merging a stale snapshot after native SQL updates

~~~java
entityManager.merge(cachedOldOrder);
~~~

### 37.6. Continuing to treat the source object as managed

~~~java
PurchaseOrder managed = entityManager.merge(detached);
detached.getItems().get(0).setQuantity(5);
~~~

### 37.7. Using merge to avoid transaction design

Merge is no substitute for defining transaction boundaries, persistence context scopes, and command lifecycles.

## 38. Rules for Choosing Merge vs. Load-Then-Update

| Scenario | Typically appropriate approach |
|---|---|
| Creating a new entity in a transaction | `persist` or `repository.save` |
| Entity already managed in transaction | Mutate directly; dirty checking |
| Detached entity with complete, authoritative state | `merge`; keep managed return value |
| HTTP PATCH updating a few fields | Load managed + apply command |
| Entity from cache/message | Send ID/command; load fresh managed state |
| Modifying an aggregate with children | Load aggregate, reconcile via domain methods |
| Stale detached state with `@Version` | Handle optimistic conflict; do not retry blindly |
| Only reading detached data | DTO/projection; do not merge |
| Native SQL/bulk update needed | Update with predicate/version; clear/refresh context |

### 38.1. A Deciding Question

Is this object complete, trustworthy, and authorized to become the authoritative state of the current entity?

If the answer is unclear, do not merge the entire graph. Load the managed entity and apply a command with a field whitelist.

### 38.2. When Is Merge Appropriate?

When detached state is genuinely the input to synchronize, the cascade graph is controlled, version/conflict policies are clear, and the caller understands it must use the returned instance.

### 38.3. When Is Load-Then-Update Appropriate?

When a request modifies part of an entity, requires authorization/domain checks, or treats the current database state as the source of truth.

## 39. Complete Service Example Using Managed Entities

Command:

~~~java
public record ChangeOrderStatusCommand(
    String newStatus,
    long expectedVersion
) {}
~~~

Repository:

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder>
        findByIdAndOrganizationId(
            Long id, Long organizationId);
}
~~~

Service:

~~~java
@Service
public class ChangeOrderStatusService {
    private final PurchaseOrderRepository repository;
    private final AuthorizationService authorization;

    public ChangeOrderStatusService(
            PurchaseOrderRepository repository,
            AuthorizationService authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    @Transactional
    public void change(
            AuthenticatedUser actor,
            Long organizationId,
            Long orderId,
            ChangeOrderStatusCommand command) {

        authorization.requirePermission(
            actor, organizationId, "ORDER_UPDATE");

        PurchaseOrder order = repository
            .findByIdAndOrganizationId(
                orderId, organizationId)
            .orElseThrow(OrderNotFoundException::new);

        if (order.getVersion() != command.expectedVersion()) {
            throw new ConcurrentOrderModificationException();
        }

        order.changeStatus(command.newStatus());
    }
}
~~~

### 39.1. Why Not Accept a Detached Entity?

The service receives only the intended change and expected version. It loads the current entity within the organization scope and verifies permissions before mutating.

### 39.2. No `repository.save` Needed After Setters

`Order` is already managed in the transaction. Dirty checking writes changes on flush.

### 39.3. `@Version` Is Still Needed

Comparing `expectedVersion` in the service provides fast feedback; `@Version` on the entity protects against races between the check and flush/commit.

## 40. Practice Exercises

### Exercise A — Reproduce the merge result bug

1. Create an `Order` and persist it.
2. Load and detach it.
3. Call `merge` while ignoring the return value.
4. Mutate the detached object.
5. Flush and read the row via JDBC.
6. Prove the database did not receive the post-merge mutation.
7. Fix it by using the returned managed instance.

### Exercise B — Inspect entityManager.contains()

1. Assert the entity is managed after `find`.
2. Detach and assert `false`.
3. Merge and keep the result.
4. Assert result is managed, input is detached.
5. Assert the two references are not the same (`!=`).
6. Test with the same ID already present in the context and compare the returned instance to the already-loaded instance.

### Exercise C — Spring Data save()

1. Test a new entity to observe the persist path.
2. Test a detached entity to observe the merge path.
3. Call `save` while ignoring the result.
4. Mutate the input and flush.
5. Repeat using the returned result.
6. Test an entity using assigned UUID/`Persistable` if the project uses one.

### Exercise D — Cascade merge and collections

1. Create an `Order` with `Item`s.
2. Detach the graph.
3. Mutate a child on the detached graph.
4. Merge and keep the managed result.
5. Mutate a child on the managed graph.
6. Flush and JDBC verify.
7. Test an empty collection and `orphanRemoval` in a separate test.

### Exercise E — Partial DTO update

1. Create a fully populated `Order`.
2. Receive a DTO containing only `status`.
3. Map the DTO to an entity with ID and remaining fields `null`.
4. Merge and observe the null-overwrite risk.
5. Rewrite as a load-then-update service.
6. Verify fields outside the command stay intact.

### Exercise F — Optimistic locking

1. Create detached version 1.
2. Another transaction updates and commits version 2.
3. Merge detached version 1.
4. Verify optimistic conflict.
5. Roll back the failed transaction.
6. Reload fresh state and handle the command per policy.

### Exercise G — Security and tenant scope

1. Create an `Order` belonging to organization 8.
2. Submit a detached object with that `Order`'s ID from a user in organization 7.
3. Try direct merge and identify the vulnerability.
4. Replace with a scoped repository query.
5. Verify authorization before updating.
6. Test that the `Customer` association must also belong to the same organization.

### Exercise H — Transaction/SQL verification

1. Merge a detached object.
2. Flush.
3. JDBC query within the same transaction.
4. Commit.
5. Open a fresh transaction and read back.
6. Compare with a rollback case.
7. Check triggers/defaults/versions if used by the entity.

## 41. Checklist Before Calling merge or save

1. Is the input object new, managed, or detached?
2. Which persistence context is currently active?
3. Is an entity with the same ID already managed in the context?
4. Will `save` take the persist or merge path under new detection?
5. Is the return value of `merge`/`save` retained?
6. After merge, do all subsequent mutations operate on the returned managed instance?
7. Is the transaction still open when mutating the managed instance?
8. Is the detached state complete and authoritative?
9. Does the DTO distinguish omitted fields from `null`?
10. Could an unloaded collection be represented as empty?
11. Does cascade `MERGE` match ownership/lifecycle?
12. Could shared entities like `Customer`/`Product`/`User` get merged from stale snapshots?
13. Do lazy associations need fetching inside the transaction?
14. Could merging the graph trigger N+1 or overly broad loading?
15. Does `@Version` protect against stale updates?
16. Do retries reload fresh state instead of re-merging an old snapshot?
17. Are authorization and organization scope verified before mutating?
18. Could bulk/native SQL make managed state stale?
19. Do database defaults/triggers need refresh or SQL verification?
20. Are there tests for `entityManager.contains` and object identity?
21. Are there independent JDBC/SQL tests verifying persisted rows?
22. Do tests distinguish flush from commit?
23. Is Spring Data new detection tested when IDs are pre-assigned?
24. Are collections/orphan removal tested against actual semantics?

## 42. Summary: Merge Returns the Object to Continue Using

~~~mermaid
flowchart TD
    A[Detached entity] --> B[EntityManager.merge]
    B --> C[Copy state]
    C --> D[Managed instance in context]
    D --> E[Returned reference]
    E --> F[Continue modifying managed object]
    F --> G[Flush / commit]
    G --> H[Database row updated]
    B --> I[Source object remains detached]
    I --> J[Modify source after merge]
    J --> K[No automatic dirty checking]
~~~

Principles to remember:

1. **`merge()` copies state; it does not reattach the source object itself.** The returned managed instance is what belongs to the persistence context.
2. **Always retain the return value of `EntityManager.merge()` and Spring Data `save()`** when performing further operations afterward.
3. **Mutating the detached source after merge does not update the managed target.** This is the direct cause of the bug in this lesson.
4. **Persist and merge differ.** Persist makes a new input managed; merge copies state into a managed instance.
5. **For an already-managed entity, dirty checking suffices to write changes.** Calling merge/save again after every setter is unnecessary.
6. **Cascade `MERGE` can propagate state across a graph**, yet does not make source child objects managed.
7. **Merging an entire graph can cause N+1, overwrite newer data, and affect collections/orphan removal.** Use it only when the detached graph has an explicit contract.
8. **Entities from HTTP/caches/messages are rarely suitable commands.** Load a scoped managed entity and apply whitelisted field updates.
9. **`@Version` helps detect stale state**, yet does not replace DTO semantics, authorization, or business conflict handling.
10. **When the transaction ends, managed instances can also become detached.** Do not retain references, mutate them outside a transaction, and expect dirty checking to run.
11. **`entityManager.contains()` helps inspect lifecycle**, yet does not prove a row committed.
12. **Independent JDBC/SQL verifies actual data**, especially after flushes, bulk DML, triggers, or database-generated values.

When calling `merge`, treat the input object as a source of state transferred into the persistence context. After that call, all subsequent work should use **the instance returned by `merge`**. For commands changing only a few attributes, the cleaner approach is usually loading the managed entity inside the transaction, verifying permissions and business rules, and mutating that entity directly. This prevents confusing detached state with managed state and lowers the risk of unintended overwrites.
