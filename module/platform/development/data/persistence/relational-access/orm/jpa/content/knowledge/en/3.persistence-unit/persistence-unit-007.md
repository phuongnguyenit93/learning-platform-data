# Distinguishing Transaction-Scoped and Extended Contexts in JPA

In Jakarta Persistence (JPA), a **persistence context** is the set of **entity instances currently managed** by the JPA provider. The context ensures that the same entity identity is represented by the same managed instance within the context scope, tracks attribute changes (dirty checking), and synchronizes data to the relational database when needed.

When using a **container-managed EntityManager** in Jakarta EE, there are two main persistence context types:

- **Transaction-scoped persistence context**: bound to a JTA transaction; typically ends when the transaction ends.
- **Extended persistence context**: has a lifecycle spanning multiple calls and multiple transactions; typically bound to a **stateful session bean**.

Both can use **the same persistence unit**, the same data source, and the same `@Entity` classes. The difference is **how long entities remain in the managed state**, rather than two different ways of mapping tables.

## 1. How Do Persistence Unit, EntityManager, and Persistence Context Relate?

| Component | What Does It Define? | Concept to Distinguish |
| --- | --- | --- |
| **Persistence unit (PU)** | Named set of entity metadata, data source, and JPA/provider settings, e.g., `shopPU` | Persistence configuration, not the current set of entity instances |
| **EntityManagerFactory** | Creates `EntityManager` instances per PU configuration | Factory, not a single transaction or JDBC connection |
| **EntityManager** | API for `find`, `persist`, `merge`, `remove`, `flush`, ... | How the application interacts with the context |
| **Persistence context** | Currently managed instances, pending state to write, identity map | Runtime state; can be shorter or longer than a single transaction |
| **DataSource** | Supplies JDBC connections to the database | Does not determine managed entity lifecycle |

~~~text
                       Persistence unit "shopPU"
                  entity mapping + DataSource + JTA
                                  |
                          EntityManager
                                  |
                       Persistence context
                       /                 \
                      /                   \
            TRANSACTION-SCOPED            EXTENDED
             per T1, T2...             per stateful bean
                                          lifecycle
~~~

Do not equate **persistence context**, **transaction**, and **JDBC connection**. An extended context can live when no transaction is active; the provider can acquire/release connections as needed rather than holding a single connection open from start to finish of a conversation.

## 2. Transaction-Scoped Persistence Context

### 2.1. Definition and Lifecycle

Transaction-scoped context is the default for `@PersistenceContext` with a container-managed EntityManager. When a method executes within JTA transaction T1, the context is bound to T1. Instances returned by `find()` in that context are **managed**; changes to them can be synchronized with the DB on flush or commit.

When T1 ends, the transaction-scoped context ends too, and the entity instances managed by that context become **detached**. A subsequent transaction T2 gets a context bound to T2; Java objects kept from T1 do not automatically become managed in T2.

~~~text
      Start T1           Read/modify              Commit T1
         |                    |                       |
         +--------------------+-----------------------+
                  Persistence context PC1
                  Customer#10 = managed
                                                  -> detached

                                               Start T2     Commit T2
                                                  |             |
                                                  +-------------+
                                                        PC2
~~~

**Transaction-scoped does not mean method-scoped.** If multiple EJB calls participate in the same JTA transaction propagated across compatible components, they can share that transaction's context. Conversely, two calls to a method in two separate transactions do not automatically share a context.

When no transaction is active, a container-managed transaction-scoped EntityManager does not maintain a managed context across calls like an extended context does. For instance, an entity read in a non-transactional operation should not be assumed to remain managed for writes in a later operation.

### 2.2. Example on a Stateless Service

Assume a `Customer` entity already exists with fields `id` and `name` plus a `setName` method. In Jakarta EE:

~~~java
package com.example.shop;

import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateless
public class CustomerService {
    @PersistenceContext(
        unitName = "shopPU",
        type = PersistenceContextType.TRANSACTION
    )
    private EntityManager em;

    public void rename(Long id, String newName) {
        Customer customer = em.find(Customer.class, id);
        if (customer == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        customer.setName(newName);
        // Entity is managed; JPA tracks changes within the transaction.
    }
}
~~~

Default EJB container-managed transactions typically use `REQUIRED`. With an active transaction, `rename()` will:

1. Retrieve `Customer` from the DB or active context.
2. Put the instance in the managed state inside the transaction's context.
3. Record the `name` change; SQL does not necessarily execute immediately on the setter call.
4. Flush required updates when appropriate and commit if the call succeeds.
5. End the transaction-scoped context when the transaction finishes.

`type = PersistenceContextType.TRANSACTION` is the default value; you can simply write `@PersistenceContext(unitName = "shopPU")`.

### 2.3. Use Cases

This scope fits CRUD, REST endpoints, updating an order, calculating totals, changing business status, event handling, and operations running in **a short, well-defined transaction**. Because the context does not hold managed objects across long interactions, the application manages resources more easily and reduces the risk of stale data in memory.

## 3. Extended Persistence Context

### 3.1. Definition

An extended context survives **across multiple transactions**. In the Jakarta EE container-managed model, it is typically created alongside a **stateful session bean** and continues existing until the bean is removed or its lifecycle ends.

~~~text
Create stateful bean                                    Destroy bean
       |                                                     |
       +-----------------------------------------------------+
                        Extended context PCx
       |                |                  |                 |
      T1             no TX                 T2                T3
  find(Order)      edit Order         flush/commit       find(Item)
       |                |                  |
       +----------------+------------------+
       Order can remain a managed instance in PCx
~~~

A context outliving transactions **does not mean** a transaction stays open throughout the user's session. For example, a multi-step form can keep an object managed in the context while intermediate steps do not open write transactions. At confirmation, the context joins a transaction to flush.

Nor does an extended context guarantee by itself that changes are saved only at the "Save" button. If it participates in an earlier transaction, dirty checking/flush during that transaction **could already write data**. Designing transaction boundaries remains the deciding factor.

### 3.2. How to Declare

~~~java
import jakarta.ejb.Stateful;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class OrderEditor {
    @PersistenceContext(
        unitName = "shopPU",
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager em;
}
~~~

Unlike `@Stateless`, a stateful bean has a lifecycle bound to a specific conversation/unit of work. A container-managed extended persistence context is initialized within the scope of a stateful session bean; you cannot copy the example verbatim into a stateless bean and expect managed entities to survive across requests.

### 3.3. Example: Multi-Step Order Editing

Assume the `PurchaseOrder` entity has `getId()` and `setShippingAddress(String)`. The user opens an order, edits the address, and then chooses **Save** or **Cancel**. Here is an EJB example illustrating an extended context:

~~~java
package com.example.shop;

import jakarta.ejb.Remove;
import jakarta.ejb.Stateful;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class OrderEditor {
    @PersistenceContext(
        unitName = "shopPU",
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager em;

    private PurchaseOrder current;

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void open(Long orderId) {
        current = em.find(PurchaseOrder.class, orderId);
        if (current == null) {
            throw new IllegalArgumentException("Order not found");
        }
    }

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void changeAddress(String address) {
        if (current == null) {
            throw new IllegalStateException("Open an order first");
        }
        current.setShippingAddress(address);
        // Object remains managed; no write transaction opened yet.
    }

    @Remove
    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public void saveAndClose() {
        if (current == null) {
            throw new IllegalStateException("Open an order first");
        }
        em.flush();
        // Container commits if the call and transaction succeed.
    }

    @Remove
    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void cancelAndClose() {
        em.clear(); // Discards unflushed changes and detaches entities.
    }
}
~~~

Step-by-step path:

1. The container creates a stateful `OrderEditor` and its extended context PCx.
2. `open()` does not start a transaction; `find()` loads the object into PCx. If the order does not exist, the method throws an error.
3. `changeAddress()` modifies the instance that remains managed in PCx, even without a write transaction.
4. `saveAndClose()` starts/joins a `REQUIRED` transaction; PCx joins the transaction under the default synchronization mode, then `flush()` executes required SQL. The container commits on success and removes the bean marked `@Remove`.
5. If `cancelAndClose()` is chosen, the context is cleared and the bean is destroyed; **unflushed/uncommitted** changes are not persisted.

The code illustrates the lifecycle and does not require every editing UI to use stateful EJBs. If an earlier step opened a transaction and committed changes, calling "Cancel" in a later step **cannot undo** an already committed transaction.

## 4. Direct Comparison Table

| Criterion | Transaction-Scoped | Extended |
| --- | --- | --- |
| Bound to | A single JTA transaction | Stateful component/conversation lifecycle |
| Declaration | `@PersistenceContext(type = TRANSACTION)` | `@PersistenceContext(type = EXTENDED)` |
| Default | Yes | No |
| Typical components | Stateless service, container-managed components | Stateful session bean |
| After transaction ends | Transaction context ends, entities become detached | Entities can remain managed in the same extended context |
| New transaction | Uses new transaction's context; `find` or `merge` as needed | Existing context can join the new transaction |
| Dirty checking | Within the transaction's context | Can track entities across multiple steps |
| When DB writes occur | When context flushes inside transaction | When extended context joins a transaction and flushes |
| Memory | Usually holds entities for a short time | Can hold many entities/collections longer |
| Suitable for | Independent operations, short transactions | Multi-step conversations needing managed state |
| Watch out for | Detached entities, lazy loading outside context | Stale data, concurrency conflicts, memory cost, premature commits |

**Example with the same order #10:**

~~~text
                  TRANSACTION                     EXTENDED

T1                PC1                             PCx
                  find(Order#10)                  find(Order#10)
                  Order managed                   Order managed

T1 ends           PC1 ends                        PCx remains
                  Order detached                  Order still managed

T2                PC2                             PCx
                  find/merge as needed            continue editing Order
                  flush/commit                    flush/commit

After T2          PC2 ends                        PCx continues
                                                  until bean ends
~~~

One persistence unit can serve many contexts. Two stateful beans can use the same `shopPU` while still having separate extended contexts. Context sharing/propagation between stateful components, if any, must obey container rules and call chains; never infer it from the PU name alone.

## 5. Managed, Detached, and `merge()`

### 5.1. Entity States

- **New/transient**: newly instantiated object, not yet managed by a persistence context.
- **Managed**: object resides in a context; changes are tracked by the provider.
- **Detached**: object no longer belongs to a context, e.g., when a transaction-scoped context ends or `clear()` is called.
- **Removed**: entity is managed and marked for deletion when flushed.

Example with the same `@Entity` across two different transactions:

~~~java
// Assume each snippet runs in a separate transaction.

// T1
Customer customerInT1 = em.find(Customer.class, 10L);
customerInT1.setName("Mai");
// T1 commits -> T1's context ends.

// T2
customerInT1.setName("Mai Anh"); // Modify detached object.
Customer customerInT2 = em.merge(customerInT1);
// Use customerInT2: managed instance in T2's context.
~~~

This snippet expresses **the state concept**, not a full transaction-creating program. With `merge`, the provider **copies state** from the detached object into a managed instance and returns that instance. The input argument itself does not become managed.

In many business cases, if a client only sends an ID and a few updatable fields, a clearer approach is calling `find(id)` in the new transaction, checking permissions, and applying only permitted field changes. Avoid blindly merging an entire stale detached graph.

### 5.2. Extended Context Keeps Managed State Longer

In an extended context, an instance loaded in T1 can remain managed after T1, be edited before T2, and be synchronized in T2. Thus you do not need to `merge` **the same instance that is still managed**. However, because the object can live for a long time, in-memory data may become stale compared to data updated by other transactions.

## 6. Flush, Commit, and Transaction Boundaries

To distinguish them properly, understand three actions:

1. **Modifying a managed entity**: changing fields in Java; the provider notes the changes without necessarily generating SQL immediately.
2. **Flush**: synchronizing pending changes into SQL within an active transaction. Flush does not mean the transaction has committed.
3. **Commit**: successfully concluding the transaction so changes become durable per DB rules.

| Scenario | What Can Happen |
| --- | --- |
| Transaction-scoped, T1 modifies entity then commits | Flushes in T1, commits, PC1 ends |
| Extended, step 1 has no transaction, step 2 opens T2 | Changes remain tracked, then flush/commit in T2 if context joins |
| Extended, step 1 has T1 and commits | Changes may already be written and committed in T1 even though UI hasn't clicked "Final Save" |
| Any context, flushed but transaction rolls back | Flushed SQL is not committed |

Therefore, the statement "an extended context only writes when the user clicks Save" **is not true in every design**. To implement real Save/Cancel semantics, explicitly control which transactions are allowed to write and which are not.

### 6.1. Contrasting Two Scenarios

**Scenario A — every step has a transaction:**

~~~text
T1: read Order -> edit name -> commit     (may UPDATE)
T2: edit address           -> commit     (may UPDATE)
T3: user clicks Save       -> commit
~~~

In this scenario, clicking Cancel after T2 cannot automatically undo earlier commits. Extended context does not provide atomicity across already committed transactions.

**Scenario B — edit steps affect only the context; the write transaction happens at the final step:**

~~~text
Open conversation -> read Order -> edit field A -> edit field B
                  (no write transaction)
                                     |
                                 Save -> T2
                                     |
                            join transaction
                                     |
                                flush/commit
~~~

Only this coordination of context and transactions fits the single-save example. The trade-off is that long-lived contexts carry memory cost and stale-data risk.

### 6.2. Synchronized and Unsynchronized Contexts

Jakarta Persistence also lets you declare:

~~~java
@PersistenceContext(
    unitName = "shopPU",
    type = PersistenceContextType.EXTENDED,
    synchronization = jakarta.persistence.SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
~~~

- `SYNCHRONIZED` (default): the container-managed context automatically synchronizes with transactions it joins.
- `UNSYNCHRONIZED`: the context does not automatically join JTA transactions; to synchronize inside an appropriate transaction, you must call `em.joinTransaction()`.

**Lifespan** (`TRANSACTION`/`EXTENDED`) and **transaction participation mode** (`SYNCHRONIZED`/`UNSYNCHRONIZED`) are two orthogonal configuration dimensions. `UNSYNCHRONIZED` does not replace sound transaction design and proper Save/Cancel rules.

## 7. Difference from Application-Managed EntityManager

The `@PersistenceContext(type = ...)` declarations above describe **container-managed contexts**. In Java SE, or when an application creates an EntityManager from a factory itself:

~~~java
EntityManager em = emf.createEntityManager();
try {
    // Application controls transactions and EntityManager lifecycle.
    // Context stays bound to this EntityManager until it is closed.
} finally {
    em.close();
}
~~~

This is an **application-managed EntityManager**. The application decides when to create and close it. An application-managed EM can span multiple transactions if kept open, but that is not the same as being container-injected via `@PersistenceContext(type = EXTENDED)`.

`EntityManager` is **not thread-safe**. Never share a single managed EM across parallel requests/threads. Typically you share `EntityManagerFactory` and create an `EntityManager` per appropriate unit of work.

In Spring Data JPA, an EntityManager proxy and transaction manager typically manage contexts per transaction; do not assume injecting an EntityManager field keeps a single persistence context across all requests.

## 8. Impact on Consistency and Resources

### 8.1. Long-Lived Entities Can Go Stale

User A opens an order using an extended context. Then B updates the same order and commits. The instance in A's context may still hold old values; JPA does not automatically refresh every managed entity when the database changes.

For concurrent updates, use **optimistic locking** with `@Version` where appropriate:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @Version
    private long version;

    // Business fields, getters/setters...
}
~~~

The provider can use the version column to detect conflicting updates when writing. The application must catch optimistic locking exceptions and ask the user to reload or execute a conflict-resolution workflow.

### 8.2. Extended Contexts Retain Many Managed Objects

A conversation loading hundreds of entities and collections can cause the context to grow large, making memory usage and dirty checking expensive. Limit long-retained data, load only what is needed, and terminate the stateful conversation when finished or canceled.

`em.detach(entity)` detaches a single entity from the context. `em.clear()` detaches all managed entities; afterwards, unsynchronized changes on detached objects are no longer tracked automatically by the provider.

### 8.3. Rollback Is Not an "Undo" for Java Objects

Rollback cancels the transaction's effects in the database, but **does not automatically revert property assignments already executed in Java**. After a failed transaction, do not assume in-memory state still reliably matches the database; manage the context lifecycle and reload data per business/provider rules.

### 8.4. Do Not Hold a Database Transaction Open Across an Entire Form

A transaction held open while a user fills out a form can hold DB locks and resources for far too long. An extended persistence context allows keeping business state across multiple steps **without keeping a transaction or connection open continuously**. Write transactions should open at the appropriate business commit point.

## 9. Choosing Context Type by Problem

**Prefer transaction-scoped** when operations have short, clear transactions: creating customers, placing orders, processing payments, updating profiles, handling REST APIs. This is the most common choice because it avoids retaining state long, keeps error handling clear, and scales well across independent requests.

**Use extended** when there is genuinely a **multi-step business conversation** in a stateful component that needs to preserve managed entity identity across transactions, with a clear plan for save/cancel, timeouts, and concurrent update conflicts.

In stateless web applications, an often simpler alternative is keeping a **draft DTO** instead of an extended context:

~~~text
Request 1: GET Order -> map to EditOrderDto -> display form
User edits DTO in the UI across multiple steps
Request 2: POST DTO -> start short transaction
                 -> find Order in current context
                 -> check permissions/validate/apply editable fields
                 -> commit
~~~

This approach avoids retaining managed entities across a user session while letting the backend decide precisely which fields get updated.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "One persistence unit has exactly one persistence context." | One PU can serve many contexts across different transactions/conversations. |
| "Transaction-scoped means one context per Java method." | Bound to the transaction; multiple methods can participate in the same transaction. |
| "Extended means a very long transaction." | Extended means a long-lived context; transactions do not need to stay open long. |
| "Extended automatically defers commit until the Save button." | If the context joins an earlier transaction, changes may already have committed. |
| "Having a Java object in a variable guarantees it is managed." | Managed state depends on the active context and its lifecycle. |
| "`merge()` turns the detached argument into a managed object." | `merge()` returns another managed instance (or the matching managed instance); the argument stays detached. |
| "When the transaction ends, the injected EntityManager field disappears." | The container may hold an EntityManager proxy/reference; it is the transaction-bound context that ends. |
| "Keeping an extended context keeps data always up to date." | Entities can become stale; consider refresh, versioning, and concurrent updates. |

## 11. Scenario Exercises with Solutions

**Scenario 1.** Stateless `CustomerService` uses `TRANSACTION`. T1 loads `Customer#5`, changes the name, and commits. T2 needs to update the phone number. Will T2 automatically track the Java instance kept from T1?

**Answer:** No. T1's context ended and the object from T1 is detached. In T2, you should normally query `Customer#5` again with `find()` and update it, or use `merge()` when appropriate.

**Scenario 2.** Stateful `OrderEditor` uses `EXTENDED`. T1 loads an order and ends. Then the user edits the address outside a transaction, and T2 saves. Is the entity still managed in T2?

**Answer:** It can still be managed in the extended context, provided the bean/context has not ended and the object was not detached/cleared. The context joins T2 to synchronize changes.

**Scenario 3.** Still with an extended context, an early step edited data and committed in T1. Later the user selects Cancel. Does Cancel automatically restore the DB to before T1?

**Answer:** No. T1's commit already completed; you must redesign transaction/draft boundaries or use compensating actions if business rules require it.

**Scenario 4.** Two stateful beans both use persistence unit `shopPU`. Do they always share one extended context?

**Answer:** You cannot infer that from the PU name. Each bean may keep its own context; propagation between stateful beans occurs only when container rules and call-chain conditions are met.

## 12. Remember with One Question

When you want to know whether an `Order` object is still tracked by JPA after a transaction finishes, ask: **how long does its persistence context live?**

- With **transaction-scoped**, the context is tied to the transaction that just ended; entities from that context are no longer managed.
- With **extended**, the context can survive past the transaction; entities can stay managed until the stateful conversation ends.

In both approaches, the **persistence unit** still defines entity mappings and data sources, while **transactions** determine synchronization/commit boundaries. Choose context scope to match the business lifecycle, while designing transactions explicitly to avoid premature writes, excessive state retention, or updates based on stale data.
