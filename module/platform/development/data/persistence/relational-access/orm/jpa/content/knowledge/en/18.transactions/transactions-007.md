# Synchronized and Unsynchronized Contexts with JTA Transactions in JPA

## 1. Why Distinguish Synchronized and Unsynchronized?

In Jakarta Persistence (JPA), a **persistence context** manages entities by identity, state, and lifecycle. The JPA provider uses the persistence context to track loaded entities, newly persisted entities, and pending changes awaiting database writes.

When an application uses **Jakarta Transactions (JTA)**, transactions may be managed by a container or transaction manager. An important question arises: **does the persistence context automatically join an active JTA transaction, or must the application request joining?**

JPA provides two synchronization types with JTA:

- **SynchronizationType.SYNCHRONIZED:** the persistence context is managed under a model that automatically joins an appropriate JTA transaction. Once joined, changes can be flushed inside the transaction and must be synchronized per transaction rules before a successful commit.
- **SynchronizationType.UNSYNCHRONIZED:** the persistence context **does not automatically join** a JTA transaction merely because a transaction is active. The application explicitly calls **EntityManager.joinTransaction()** when it wants the context to participate in a specific transaction.

This distinction is especially useful in **multi-step draft authoring** flows: a user can edit a set of entities in a persistence context that outlives a single transaction, and only when clicking "Save" enlist those changes into a JTA transaction to commit.

Visualize it:

~~~text
          Persistence context
         /                   \
        v                     v
  SYNCHRONIZED          UNSYNCHRONIZED
  Auto-joins JTA        Does not auto-join JTA
  when conditions       even while JTA is running
  are appropriate
        |                     |
        v                     | em.joinTransaction()
  Flush in JTA                v
        |                 Joins JTA
        |                     |
        +----------+----------+
                   v
           Flush and DB commit
           per transaction
~~~

**"Synchronized" here means synchronizing the persistence context with a JTA transaction, not Java multithread synchronization, data syncing across microservices, or choosing when to run a SELECT statement.**

## 2. Core Concepts to Grasp First

### 2.1. Persistence Context and EntityManager

**EntityManager** is the API for operating on a persistence context: finding entities, persisting, merging, removing, flushing, and querying. A context can hold:

- Entities loaded from the database, currently in **managed** state.
- New entities placed into the context via **persist()**.
- Attribute changes tracked by dirty checking.
- Collection association changes, cascades, orphan removals, and versions.

JPA manages entity identity inside a persistence context: an entity type with the same primary key typically corresponds to a single managed instance. However, **an entity being managed does not mean its changes have been committed**.

### 2.2. JTA Transaction

JTA provides a transaction mechanism managed outside any specific EntityManager. Depending on the platform, an application may use container-managed transactions (CMT), **jakarta.transaction.Transactional**, or **UserTransaction** in environments permitting manual transaction control.

A JTA transaction can coordinate multiple eligible participating resources, depending on the transaction manager, datasource, and XA capability or configured transaction mechanism. **`joinTransaction()` only requests that the persistence context join the current JTA transaction; it does not automatically turn every external resource into one that can roll back with the transaction.**

### 2.3. Flush and Commit

**Flush** synchronizes persistence context state to the database via SQL when needed; **commit** confirms the transaction. SQL can run prior to commit, and rollback can revert uncommitted DML.

~~~text
persist() / edit managed entity
             |
             v
     Changes in context
             |
             v
   Has context joined JTA?
       /             \
     not yet         yes
      |               |
 Does not flush       v
 into this JTA    flush when needed
      |               |
  joinTransaction()   |
      |               |
      +-------->------+----> JTA commit or rollback
~~~

In an unsynchronized context, **having a running JTA transaction is not enough** for changes to be automatically flushed into that transaction.

### 2.4. Independent Configuration Axes

Different options that are easy to confuse:

| Axis | Common Values | Question Resolved |
|---|---|---|
| **Transaction type** of persistence unit | JTA, RESOURCE_LOCAL | Who manages the EntityManager's transactions? |
| **Persistence context type** | TRANSACTION, EXTENDED | What is the context's lifetime scope? |
| **Synchronization type** | SYNCHRONIZED, UNSYNCHRONIZED | Does the context auto-join JTA or need manual join? |
| **Flush mode** | AUTO, COMMIT | Once joined to a transaction, how does the provider consider flushing before queries? |

In particular, **SynchronizationType.UNSYNCHRONIZED is not FlushModeType.COMMIT**. The two settings have different purposes and scopes.

## 3. Declaring a JTA Persistence Unit

In Jakarta EE, a persistence unit using JTA can be declared in **META-INF/persistence.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="catalogPu"
                      transaction-type="JTA">
        <jta-data-source>java:comp/DefaultDataSource</jta-data-source>

        <class>com.example.catalog.Product</class>

        <properties>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="none"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

**The datasource JNDI name is an example**; use the actual datasource provided by your server. Use **jta-data-source** for JTA transactions as supported by the platform/provider. Table creation via migrations is assumed to happen outside this example; **database.action=none** does not auto-generate schemas.

An illustrative entity:

~~~java
package com.example.catalog;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_id_generator"
    )
    @SequenceGenerator(
        name = "product_id_generator",
        sequenceName = "product_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "code", nullable = false, unique = true, length = 40)
    private String code;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Version
    private long version;

    protected Product() {}

    public Product(String code, String displayName) {
        this.code = code;
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getDisplayName() { return displayName; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("display name required");
        }
        this.displayName = newName;
    }
}
~~~

The example uses a sequence to clearly illustrate putting an entity into the context before INSERT. When running on MySQL or another DB, pick a suitable strategy/generator; **differences between IDENTITY and SEQUENCE do not alter the rules of JTA participation**.

## 4. SYNCHRONIZED: How Does a Persistence Context Join JTA?

This is the default option for a container-managed EntityManager injected via **@PersistenceContext** when synchronization is not specified:

~~~java
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class ProductService {

    @PersistenceContext(unitName = "catalogPu")
    private EntityManager em;

    public Long create(String code, String name) {
        Product product = new Product(code, name);
        em.persist(product);
        return product.getId();
    }
}
~~~

In this example, **@Stateless** is a Jakarta Enterprise Bean (EJB). With default container-managed transactions on a stateless session bean, a business method typically runs under transaction attribute **REQUIRED**. The container provides a JTA transaction when needed, and the synchronized persistence context joins the appropriate transaction.

**There is no need to call joinTransaction() explicitly in this standard flow.** The provider may flush when a query demands it, when the application calls em.flush(), or when the transaction prepares to commit.

### 4.1. Explicitly Declaring Synchronized

~~~java
@PersistenceContext(
    unitName = "catalogPu",
    synchronization = SynchronizationType.SYNCHRONIZED
)
private EntityManager em;
~~~

This option expresses the same default JTA synchronization intent. Import:

~~~java
import jakarta.persistence.SynchronizationType;
~~~

### 4.2. Typical Timeline

~~~text
Container starts JTA transaction T1
         |
         v
Synchronized EntityManager uses persistence context
         |
         v
em.persist(new Product(...))
         |
         v
Provider may obtain ID from sequence
         |
         v
em.flush() or auto-flush when query requires
         |
         v
SQL INSERT executes inside T1
         |
         v
Container commits T1
~~~

SQL may execute prior to commit, yet uncommitted data remains governed by database isolation. **`EntityManager.persist()` does not itself create a new transaction** and **is not a commit command**.

### 4.3. Synchronized Does Not Mean "Always Flush Immediately"

~~~java
Product p = em.find(Product.class, 10L);
p.rename("Office Laptop");
~~~

With a managed entity, the provider can keep dirty state in the context until an appropriate flush point. What **SYNCHRONIZED** automates is **transaction participation**, not having every setter immediately emit an UPDATE.

## 5. UNSYNCHRONIZED: Keeping Changes Outside Automatic JTA Participation

With **SynchronizationType.UNSYNCHRONIZED**, a persistence context can be used to manage state without **automatically enlisting into the active JTA transaction**.

Declaration example:

~~~java
@PersistenceContext(
    unitName = "catalogPu",
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
~~~

At that point, **a method having an active JTA transaction does not mean this context has joined the transaction**. The application can call **em.joinTransaction()** to request joining.

### 5.1. Why Is Unsynchronized Needed?

Some screens involve a multi-step editing process:

~~~text
User opens order creation form
       |
       v
Adds 3 order lines (has not clicked Save)
       |
       v
Edits quantities, enters notes
       |
       v
Reviews draft contents
       |
       v
Clicks "Save Order"
       |
       v
joinTransaction() and JTA commit
~~~

If the persistence context lives across multiple steps, unsynchronized allows deferring enlistment of those changes into a specific JTA transaction until the application deliberately decides.

**Important condition:** the persistence context must **still be alive** by the intended commit time. Unsynchronized **does not automatically extend the lifetime** of a transaction-scoped persistence context; you must design an appropriate scope and lifecycle, often considering an **extended persistence context** for multi-step conversations.

### 5.2. What UNSYNCHRONIZED Does Not Mean

| Statement | True or False? |
|---|---|
| Does not auto-join JTA just because JTA is active | **True** |
| Can proactively join JTA via em.joinTransaction() | **True** |
| Can flush anytime even before joining | **False** |
| If a JTA transaction exists, unjoined changes auto-commit | **False** |
| Managed entities lose all state right away if unjoined | **False**, depends on context lifecycle |
| Unsynchronized creates a hidden transaction to INSERT | **False** |
| Unsynchronized equals FlushModeType.COMMIT | **False** |
| Unsynchronized makes EntityManager thread-safe | **False** |
| Unsynchronized is an automatic solution for every draft problem | **False**, still have lifecycle, isolation, and stale data |

### 5.3. Querying Before Joining

An unsynchronized persistence context can still support read operations and state management under JPA/runtime conditions. However, **unflushed pending changes** do not automatically appear in the results of a database-backed JPQL query.

Example:

~~~java
em.persist(new Product("PRD-100", "Draft Product"));

// Do not assume the count() below includes the new entity
// if the persistence context has not joined JTA and flushed.
Long count = em.createQuery(
    "select count(p) from Product p where p.code = :code",
    Long.class
).setParameter("code", "PRD-100")
 .getSingleResult();
~~~

An entity managed in the context can be retrieved by identity lookup from the context, whereas a `count()` query still runs against the DB where the pending INSERT does not yet exist. Therefore, **never use a pre-join query to verify that saving is "done."**

If pre-commit validation is needed, check in-memory objects against domain rules, or join the transaction and flush so the DB checks constraints. Queries checking "no duplicate code exists yet" do not replace real UNIQUE constraints in the DB.

## 6. joinTransaction() and isJoinedToTransaction()

Two central APIs for this topic:

~~~java
em.joinTransaction();
boolean joined = em.isJoinedToTransaction();
~~~

**joinTransaction()** requests the persistence context to join the **current JTA transaction**. **isJoinedToTransaction()** indicates whether the context is currently participating in the current transaction.

### 6.1. Example Inside an Active Transaction

~~~java
@PersistenceContext(
    unitName = "catalogPu",
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;

public void createInsideJta(String code, String name) {
    Product product = new Product(code, name);
    em.persist(product);

    boolean before = em.isJoinedToTransaction(); // false before join

    em.joinTransaction();

    boolean after = em.isJoinedToTransaction();  // true once join succeeds
    em.flush();
}
~~~

**The example is only valid when the method actually runs inside an active JTA transaction**, such as via container-managed transactions or an appropriate `@Transactional`. If called outside JTA, `joinTransaction()` is not a command that auto-opens a transaction.

### 6.2. What Differs Before and After Joining?

| State | Before Joining JTA | After Joining JTA |
|---|---|---|
| Entities managed in context | Possible | Possible |
| Dirty state exists in context | Possible | Possible |
| Provider auto-flushes into this JTA | Not automatically just because JTA is running | Can flush when needed |
| em.flush() requests sync into transaction | Invalid if not yet joined to suitable tx | Valid inside suitable tx |
| JTA commit processes context's pending changes | Does not auto-commit unjoined context | Must consider sync per contract |
| SQL participates in current transaction | Cannot be inferred merely from JTA existing | Coordinated once context has joined |

### 6.3. When Is joinTransaction() Inappropriate?

- No active JTA transaction exists to join.
- The persistence unit is actually **RESOURCE_LOCAL**, not JTA.
- EntityManager is closed or the context is no longer in a valid state.
- The framework/container is using another persistence context with conflicting scope or synchronization.

In invalid situations, the provider may throw exceptions like **TransactionRequiredException** or **IllegalStateException** depending on the cause and API. Never use `joinTransaction()` as a generic band-aid for arbitrary persistence errors.

### 6.4. Join Does Not Mean Flush or Commit

~~~java
em.joinTransaction(); // Starts participating in current JTA.
em.flush();           // Requests synchronization if needed.
// JTA transaction has not committed just from the two calls above.
~~~

`joinTransaction()` establishes the transaction participation relationship; `flush` requests state synchronization, and commit is executed by the transaction manager. Some ID-allocation SQL may happen early depending on the provider, but that does not change the API meaning.

### 6.5. Can One Context Join Multiple Transactions at Different Times?

With an **extended persistence context**, the same context can live across multiple transactions at different times. Once a transaction ends, the context can continue existing and managing entities for the conversation. If using **UNSYNCHRONIZED**, the application must clearly define when it joins the **next transaction**; do not assume that joining an earlier transaction means all future transactions automatically receive pending changes to commit.

A persistence context must also never be used concurrently from multiple threads or in two competing transactions modifying the same managed entity. `EntityManager` **is not designed as a shared thread-safe object**.

## 7. Transaction-Scoped and Extended Are Not Synonyms for Synchronized and Unsynchronized

**PersistenceContextType.TRANSACTION** usually has a lifetime bound to a transaction. **PersistenceContextType.EXTENDED** lives across multiple transactions per the lifecycle of a suitable component/container. These two options are conceptually independent of SYNCHRONIZED/UNSYNCHRONIZED.

| Scope | SYNCHRONIZED | UNSYNCHRONIZED |
|---|---|---|
| **TRANSACTION** | Typical model for request/transaction services; auto-joins suitable JTA | No auto-join; must clearly define lifecycle, not to be confused with long-term draft storage |
| **EXTENDED** | Long-lived context; can auto-join suitable JTA per container mechanism | Long-lived context that can hold unjoined changes; application explicitly joins when saving |

### 7.1. Transaction-Scoped Context

~~~java
@PersistenceContext(
    unitName = "catalogPu",
    type = PersistenceContextType.TRANSACTION
)
private EntityManager em;
~~~

This is the common default in transactional services. With CMT and synchronized, the container-provided EntityManager joins transactions as needed. Once the transaction ends, a transaction-scoped context does not continue acting as a long-term draft buffer across independent requests.

**Do not expect pending entities of a transaction-scoped unsynchronized context to live indefinitely** just because UNSYNCHRONIZED was added. If state must be retained across a multi-step process, you need a true extended scope or separate draft storage.

### 7.2. Extended Context

In Jakarta Enterprise Beans, an extended persistence context is typically attached to a **stateful session bean**:

~~~java
@Stateful
public class DraftEditor {

    @PersistenceContext(
        unitName = "catalogPu",
        type = PersistenceContextType.EXTENDED,
        synchronization = SynchronizationType.UNSYNCHRONIZED
    )
    private EntityManager em;
}
~~~

This class only illustrates injection; a fuller example follows in the next section.

An extended context is appropriate when:

- A user conversation spans multiple calls.
- Object identity and changes must be preserved between steps.
- There is a clear commit transaction boundary.

Yet it comes with costs:

- Holding managed objects long-term increases memory pressure.
- State inside the context can grow stale relative to the database because other transactions still write.
- Optimistic locking may detect conflicts at join/flush/commit rather than while the user edits the form.
- Lifecycle management is required when the user cancels a draft, times out, the component is destroyed, or failover occurs.

### 7.3. Is Extended Synchronized the Same as Extended Unsynchronized?

**No.** Extended refers to **context lifetime**. Synchronized refers to **transaction participation**. An extended synchronized context can still automatically join eligible JTA transactions, causing accumulated changes to synchronize in a transaction the designer did not intend as "Save draft."

If the requirement is **keeping uncommitted changes across multiple operations** and joining only on the Submit button, extended **unsynchronized** expresses that intent much more clearly. Still, holding state long-term requires plans for managing concurrency and stale data.

## 8. Complete Example: Draft Editing with a Stateful Session Bean

The example below assumes a Jakarta EE application with JTA persistence unit **catalogPu**. An editor tied to a business session uses an extended unsynchronized context. The EJB container manages transactions for each business method.

~~~java
package com.example.catalog;

import jakarta.ejb.Stateful;
import jakarta.ejb.Remove;
import jakarta.ejb.TransactionAttribute;
import jakarta.ejb.TransactionAttributeType;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;
import jakarta.persistence.SynchronizationType;

@Stateful
public class ProductDraftEditor {

    @PersistenceContext(
        unitName = "catalogPu",
        type = PersistenceContextType.EXTENDED,
        synchronization = SynchronizationType.UNSYNCHRONIZED
    )
    private EntityManager em;

    private Product draft;

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void startDraft(String code, String name) {
        if (draft != null) {
            throw new IllegalStateException("Draft already active");
        }
        draft = new Product(code, name);
        em.persist(draft);
        // Context holds changes; no JTA transaction opened to commit.
    }

    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void renameDraft(String name) {
        if (draft == null) {
            throw new IllegalStateException("No draft");
        }
        draft.rename(name);
        // Only updates managed object state inside context.
    }

    @TransactionAttribute(TransactionAttributeType.REQUIRED)
    public Long submitDraft() {
        if (draft == null) {
            throw new IllegalStateException("No draft");
        }

        em.joinTransaction();
        em.flush();

        Long id = draft.getId();
        // Container commits JTA transaction if method completes.
        draft = null;
        return id;
    }

    @Remove
    @TransactionAttribute(TransactionAttributeType.NOT_SUPPORTED)
    public void discardEditor() {
        // Container ends bean/context per configured lifecycle.
        // Do not join JTA just to discard a draft.
    }
}
~~~

### 8.1. Execution Flow

~~~text
ProductDraftEditor is created
          |
          v
startDraft()
  em.persist(Product)
  context not joined to JTA
          |
          v
renameDraft()
  edit managed Product
  still not joined to JTA
          |
          v
submitDraft()
  container opens/joins JTA T1
  em.joinTransaction()
  em.flush()
  container commits T1
          |
          v
Product exists under committed ID
~~~

With SEQUENCE mapping, the provider may allocate an ID at a valid time; **never rely on an ID appearing before join/commit** to conclude the data exists in the DB. With another ID strategy like IDENTITY, ID allocation timing also depends on the provider.

### 8.2. Unaddressed Responsibilities in the Example

The example focuses on illustrating synchronization, **not a complete user session design**. A real application needs to:

- Ensure a client receives its own dedicated stateful bean instance.
- Define bean destruction timing, timeouts, passivation, and extended context resources.
- Validate write permissions, duplicate codes, required fields, and business rules.
- Handle flush/commit exceptions per container policy; after a transaction error, discarding the draft and creating a fresh context may be necessary.
- Handle the case where a client edits a draft while another transaction modifies the same kind of data.
- Never share an EntityManager or non-thread-safe stateful editor across threads.

**Important:** With container-managed transactions, the application does not call **`em.getTransaction().commit()`** in this EJB. JTA commit is decided by the container after the method.

## 9. Application-Managed JTA EntityManager Example

Besides injection via `@PersistenceContext`, an application can create an EntityManager from **`EntityManagerFactory`**:

~~~java
EntityManager em =
    emf.createEntityManager(SynchronizationType.UNSYNCHRONIZED);
~~~

This method selects an unsynchronized context for a **JTA entity manager**. It should not be treated as an equivalent substitute for a RESOURCE_LOCAL entity manager.

### 9.1. Creating a Transaction with UserTransaction

In a Jakarta EE environment **permitting application control of UserTransaction** (not EJB CMT), this can be illustrated as:

~~~java
package com.example.catalog;

import jakarta.annotation.Resource;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceUnit;
import jakarta.persistence.SynchronizationType;
import jakarta.transaction.UserTransaction;

public class JtaWriteExample {

    @PersistenceUnit(unitName = "catalogPu")
    private EntityManagerFactory emf;

    @Resource
    private UserTransaction utx;

    public Long createProduct(String code, String name) throws Exception {
        EntityManager em = emf.createEntityManager(
            SynchronizationType.UNSYNCHRONIZED
        );

        boolean transactionStarted = false;
        try {
            utx.begin();
            transactionStarted = true;

            Product product = new Product(code, name);
            em.persist(product);

            // At this point context has not auto-joined JTA.
            boolean joinedBefore = em.isJoinedToTransaction();

            em.joinTransaction();
            boolean joinedAfter = em.isJoinedToTransaction();
            if (!joinedAfter) {
                throw new IllegalStateException("Context did not join JTA");
            }

            em.flush();
            Long id = product.getId();

            utx.commit();
            transactionStarted = false;
            return id;
        } catch (Exception ex) {
            if (transactionStarted) {
                try {
                    utx.rollback();
                } catch (Exception rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

The example assumes the container supplies valid **@PersistenceUnit** and **@Resource UserTransaction** for the running component type. Do not copy verbatim into an EJB using **container-managed transactions**, where UserTransaction permissions differ. In production, let existing transaction managers and frameworks coordinate transactions rather than rewriting this logic unnecessarily.

### 9.2. Points to Observe

1. EntityManager is created with **UNSYNCHRONIZED**.
2. **`utx.begin()`** opens a JTA transaction without automatically joining the persistence context.
3. **`em.isJoinedToTransaction()`** observes participation.
4. **`em.joinTransaction()`** requests the context join the transaction.
5. **`em.flush()`** synchronizes needed changes inside JTA.
6. **`utx.commit()`** is the transaction confirmation step.
7. **`em.close()`** releases the application-managed EntityManager after use.

In environments using CMT or Spring `@Transactional`, let the framework manage begin/commit/rollback, and only use **`joinTransaction()`** when truly needing to control participation of an unsynchronized context.

## 10. Unsynchronized While JTA Is Running: What Happens?

This is the easiest point to get wrong. Suppose a JTA method does:

~~~java
@Transactional
public void attemptWrite() {
    Product p = new Product("P-01", "Draft");
    em.persist(p);

    // em is UNSYNCHRONIZED and has not called joinTransaction().
    // Do not assume JTA commit will auto-flush p.
}
~~~

If the persistence context has not joined the transaction, **JTA commit does not mean the provider automatically synchronized changes in that context**. Data may exist only in the context's memory and not be saved. If the context is extended, state may remain after the method; if the context has a short lifecycle, state may be lost when the context ends.

### 10.1. Why Does Commit Not Pull Every Context In?

An application may have multiple EntityManagers and multiple contexts. Not every context existing at the same time as a transaction should automatically attach itself to that transaction; otherwise, an unrelated transactional operation might accidentally commit draft data.

That is precisely why UNSYNCHRONIZED exists: **the authority to decide transaction participation rests with the application**.

### 10.2. Is Flushing Before Joining Valid?

~~~java
@Transactional
public void flushTooEarly() {
    em.persist(new Product("P-02", "Not joined"));
    em.flush();  // Invalid if context has not joined JTA.
}
~~~

An unsynchronized persistence context **that has not joined a suitable transaction must not flush its state into that transaction**. Calling flush without a valid/participating transaction typically leads to **TransactionRequiredException**.

This differs from `em.persist()` updating context memory: depending on scope and JPA conditions, an extended unsynchronized context can hold unflushed pending changes, yet **flushing to write to the DB requires a participating transaction**.

### 10.3. Do Not Treat Exceptions as Strategy Discovery

Do not wait for `em.flush()` to throw an exception to find out a context has not joined. In code with clear boundaries, check **`em.isJoinedToTransaction()`** when JTA is active, and deliberately call **`joinTransaction()`** at the designated point.

If a transaction is marked rollback-only due to a flush/constraint error, do not catch the exception and keep using the context as if all changes were cleanly erased. Roll back and refresh the appropriate scope/context.

## 11. FlushModeType.AUTO/COMMIT Differs from Synchronization

Two concepts are easily lumped together because both relate to "syncing."

**SynchronizationType** answers: *Does the context participate in this JTA transaction?*

**FlushModeType** answers: *Once the context can synchronize and a query runs in the transaction, how should the provider consider flushing?*

| Scenario | SYNCHRONIZED | UNSYNCHRONIZED Not Yet Joined |
|---|---|---|
| FlushModeType.AUTO | Provider ensures queries reflect relevant pending changes per JPA contract when joined | Does not grant permission to flush into JTA just because of AUTO |
| FlushModeType.COMMIT | Synchronizes per COMMIT contract; effect of pending changes on pre-commit queries is not fully specified | Does not make the context auto-join JTA |
| em.flush() | Valid when a joined transaction exists | Invalid if not yet joined to suitable JTA |
| JTA commit | Synchronizes needed changes of joined context | Does not auto-commit pending changes of unjoined context |

Example:

~~~java
em.setFlushMode(FlushModeType.AUTO);
// Does not automatically turn UNSYNCHRONIZED into SYNCHRONIZED.

em.joinTransaction();
// Context begins participating in current JTA.

em.flush();
// Can execute INSERT/UPDATE/DELETE inside JTA.
~~~

**`FlushModeType.COMMIT` also does not mean all SQL is forbidden before commit**: a query can still SELECT, a generator may need SQL, and an explicit flush can still execute once the context has joined.

## 12. Actual Synchronization Mechanism: Two Timeline Versions

### 12.1. Default SYNCHRONIZED

~~~text
T1 BEGIN
   |
   +-- Container provides synchronized EM
   |
   +-- find(Product #10)
   |
   +-- product.rename("New Name")
   |
   +-- JPQL query may require AUTO flush
   |       |
   |       +-- SQL UPDATE may execute inside T1
   |
   +-- T1 COMMIT
           |
           +-- flush remaining pending changes if needed
           +-- confirm transaction
~~~

### 12.2. UNSYNCHRONIZED with Explicit Join

~~~text
Extended unsynchronized context created
   |
   +-- persist(Product A)      [pending]
   |
   +-- rename(Product A)       [pending]
   |
T1 BEGIN
   |
   +-- component executes other business steps
   |
   +-- context has not joined T1 yet
   |       |
   |       +-- pending Product A not auto-flushed into T1
   |
   +-- em.joinTransaction()
   |
   +-- em.flush()
   |       |
   |       +-- SQL INSERT/UPDATE inside T1
   |
   +-- T1 COMMIT
           |
           +-- DML of joined context is confirmed
~~~

The difference lies **before `joinTransaction()`**. Once joined to a transaction, an unsynchronized context can synchronize under the appropriate flush/transaction rules like any participating context. Still, a longer scope can make stale object state or optimistic lock conflicts larger concerns.

## 13. Transaction Propagation and Other Components

In real applications, a JTA transaction can be shared across multiple components/services. For example, EJB A calls EJB B, both having transaction attribute REQUIRED, so B can join the current transaction.

However, **transaction propagation does not mean all different persistence contexts automatically become one context**, and certainly does not turn an unsynchronized context into synchronized without an appropriate join step.

### 13.1. Which Component Already Joined a Context?

In container-managed applications, a persistence context can be **propagated** per container rules alongside the JTA transaction. When a component receives a propagated context, compatibility rules among persistence unit, scope, and synchronization matter greatly.

Do not deliberately design two EntityManagers with the same persistence unit expecting them to always hold two independent sets of managed entities in the same transaction. Conversely, do not assume two injected fields always point to the same persistence context either. Understand the **container's propagation rules** and lifecycle.

### 13.2. Synchronized and Unsynchronized Conflicts

If a transaction already has a persistence context bound to a persistence unit, and another component tries to use another context with an incompatible synchronization type, the container may reject it or throw an exception per JPA/container rules.

Safe design direction:

- Identify which component **owns the lifecycle** of an extended context.
- Do not pass a draft context into code that assumes contexts are always synchronized without evaluating propagation.
- Use a consistent join policy at the start of the commit business step.
- If services handle different transactions, consider passing **IDs/DTOs** instead of EntityManagers or managed entities across boundaries.

### 13.3. REQUIRES_NEW Is Not the Same Transaction

A CMT method with **REQUIRES_NEW** usually runs in a new JTA transaction, suspending the existing one. The fact that an extended unsynchronized context previously joined T1 **does not prove** it is participating in T2. Join/flush operations must be evaluated against the current transaction.

Never share a single EntityManager across parallel threads/requests hoping the transaction manager will resolve race conditions. JTA context relates to execution context, whereas EntityManager is not thread-safe.

### 13.4. Nested Transactions and Rollback-Only

Many JTA environments use **rollback-only** rather than nested database transactions with automatic savepoints. If a service triggers a `PersistenceException` causing the transaction to be marked rollback-only, another component in the same transaction cannot "just flush and commit" to ignore the error.

An unsynchronized context that joined a failed transaction must be handled according to rollback and context lifecycle rules. Do not reuse managed entities after rollback without understanding that context's state.

## 14. When Does the Provider Actually Emit SQL?

Even with a synchronized context, **joining JTA does not mean immediately sending all SQL**.

A typical timeline:

| Action | Joined SYNCHRONIZED | Unjoined UNSYNCHRONIZED |
|---|---|---|
| em.persist(new Product(...)) | Entity becomes managed; SQL INSERT may be deferred or run early due to generator | Entity can be held in appropriate context; does not auto-flush into JTA |
| Edit managed field | Pending dirty state | Pending dirty state |
| JPQL query | AUTO may flush before query if needed | Must not rely on AUTO to auto-enlist context |
| em.flush() | Can emit DML inside JTA | Invalid if context has not joined |
| JTA commit | Synchronizes and confirms participating changes | Does not automatically push unjoined pending changes to DB |
| JTA rollback | Undoes DML sent in transaction | Does not auto-"erase" all changes in a long-lived context |

A **`@GeneratedValue(strategy = IDENTITY)`** operation may require INSERT to fetch an ID. Yet when the context has not joined JTA, never design applications around ID timing or assume the provider is permitted to flush into a transaction the context has not joined. Exact ID allocation behavior depends on the generator/provider.

## 15. Rollback, Stale State, and Optimistic Locking

### 15.1. Rollback After Join and Flush

~~~java
// Inside an active JTA transaction T1:
em.joinTransaction();
em.persist(new Product("P-ROLLBACK", "Temp Name"));
em.flush();

// Transaction manager rolls back T1 instead of committing.
~~~

If INSERT executed in T1, rollback cancels T1's uncommitted DML per DB semantics. However, the Java object may still contain a generated ID or modified fields; do not claim that object was durably saved.

After transaction rollback, the state of an extended context must be handled according to the specification and provider; do not keep submitting the same draft after a failed flush without checking whether entities remain managed, detached, or need re-initialization.

### 15.2. A Draft Can Become Stale Relative to the Database

Suppose an editor opens Product #10 and the user edits it for 20 minutes. Meanwhile, another transaction updates Product #10.

~~~text
10:00  Editor A loads Product #10 (version=3)
10:05  Editor A edits displayName, not joined to JTA
10:10  Service B commits Product #10 (version=4)
10:20  Editor A calls joinTransaction() and flush
~~~

If Product has **`@Version`**, the provider can detect an optimistic-locking conflict when trying to UPDATE with the stale version. Detection can happen at flush or commit depending on provider and operation.

**UNSYNCHRONIZED does not solve update contention.** It merely defers JTA participation. Keeping contexts long-lived makes versioning, conflict resolution workflows, refresh/reload, and UX notifications about modified data even more important.

### 15.3. @Version Does Not Replace Business Validation

Optimistic locking protects a class of conflicts by entity version, yet does not verify a product code is still unique or quantities remain valid. UNIQUE/FK/CHECK must still be enforced by the DB. Pre-submit validation can suffer race conditions, so constraint errors at flush/commit still need handling.

### 15.4. A Subtle Trap: Can Unjoined Operations Be "Rolled Back"?

If an extended unsynchronized context holds pending changes yet **has not joined any transaction**, rolling back an unrelated JTA transaction **is not a command undoing all in-memory changes in that context**. When the user cancels a draft, the application must **end the context / cancel the workflow** or have an architectural mechanism to restore clean state, rather than calling rollback on a transaction the context never joined.

This is a key distinction between:

- **rolling back a DB transaction**;
- **discarding changes in a persistence context that never joined a transaction**.

The two responsibilities cannot be equated.

## 16. Permissions and Exceptions Related to Transactions

JPA/JTA APIs have clear boundaries:

### 16.1. Do Not Use EntityManager.getTransaction() on a JTA EntityManager

~~~java
// Do not do the following with a JTA-managed EntityManager:
// em.getTransaction().begin();
// em.getTransaction().commit();
~~~

**EntityTransaction** is the transaction API for RESOURCE_LOCAL. For a JTA EntityManager, transactions are managed by the container, UserTransaction (where permitted), or framework/JTA transaction manager. Calling **`getTransaction()`** on a JTA EntityManager is not a valid way to control transactions and can throw **IllegalStateException**.

### 16.2. No JTA Transaction When Joining

~~~java
// When no JTA transaction is active:
em.joinTransaction();
~~~

`joinTransaction()` does not create a JTA transaction; the application must already have an appropriate transaction. Per API semantics, requesting a join without a valid transaction can lead to **TransactionRequiredException**.

### 16.3. Flushing Without a Participating Transaction

If a context has not joined an appropriate JTA transaction and the application calls **`em.flush()`**, JPA may throw **TransactionRequiredException**. This is a common symptom when using UNSYNCHRONIZED and forgetting to join.

### 16.4. Database Errors at Flush

After joining and flushing, the DB may report:

- UNIQUE violation due to duplicate product code;
- FOREIGN KEY violation due to invalid relationship;
- NOT NULL/CHECK violation;
- OptimisticLockException due to stale version;
- Deadlock or timeout.

These errors do not mean the synchronization type is wrong. They can surface **earlier than commit** because flush actually executes SQL. Once a persistence operation fails, the transaction may be rollback-only and the context may no longer be safe to continue using.

### 16.5. Callbacks Are Not afterCommit

**`@PrePersist`/`@PostPersist`**, **`@PreUpdate`/`@PostUpdate`** can run during flush before JTA commit. Do not send emails or external events assuming "Post" means the data committed.

If events must be published after database confirmation, consider **transactional outbox** or appropriate transaction-aware callbacks; post-commit delivery also needs retries if external systems are temporarily unavailable.

## 17. Is Transaction-Scoped Unsynchronized Suitable for Every Workflow?

A design trap:

~~~text
HTTP Request 1:
  inject transaction-scoped UNSYNCHRONIZED EM
  em.persist(draft)
  do not join
  request ends

HTTP Request 2:
  inject another EM
  em.joinTransaction()
  expect request 1's draft to magically appear
~~~

This **is not guaranteed**. Persistence context scope and lifecycle determine whether managed objects survive. A new request does not automatically inherit managed entities from an old context merely because they share a persistence unit.

For drafts spanning multiple requests, architectural options include:

1. **Extended unsynchronized context** bound to a component with a suitable lifecycle, such as a stateful session bean.
2. **Saving real drafts to the DB** in their own transaction, marking status DRAFT and transitioning to FINAL per business rules.
3. **Holding draft DTOs in the application/client layer**, creating/updating entities only in the Submit transaction.

The last two options are usually simpler in stateless multi-node web systems or when drafts must survive restarts. An extended persistence context is not durable storage: if the process stops without appropriate session preservation, uncommitted state can be lost.

### 17.1. Differences Between In-Context Drafts and Committed Drafts

| Property | Unjoined Draft in Extended Context | Committed DRAFT Row in DB |
|---|---|---|
| Committed DB row exists | Not yet | Yes |
| Survives process restart | Not automatically guaranteed | Yes, per DB durability |
| Shareable across services | Difficult, tied to component/session | Easier via ID and transactions |
| Requires handling stale data | Yes | Yes |
| Discarding draft | End/discard context | Transaction deletes/marks cancelled per rules |
| Fits short multi-step within one session | Possible | Possible |
| Fits multi-day processes | Requires very careful consideration | Usually easier to operate |

Neither option replaces business-layer access control, validation, optimistic locking, or idempotency.

## 18. Mixing JPA with JDBC, JTA, and Other Systems' Transactions

A classic scenario:

~~~java
em.persist(product);
em.joinTransaction();
em.flush();

// Then use another JDBC connection to SELECT.
~~~

If the other connection **does not participate in the same JTA transaction**, it may not see uncommitted DML due to isolation. **`em.flush()` does not make changes visible to every external JDBC connection.**

To coordinate properly:

- Datasources/JDBC connections must be managed and enlisted into **the same JTA transaction** if they must share one unit of work.
- Do not manually open connections outside the transaction manager expecting automatic enlistment.
- For multiple resources, verify XA capability, enlistment, recovery, and transaction manager limits.
- Kafka, HTTP, email, and file systems do not get atomic commits automatically just because EntityManager joined JTA.
- If event publishing must stay consistent with DB data, consider outbox instead of publishing directly before commit.

JPA's **SynchronizationType** is not an automatic distributed-transaction solver.

## 19. Observing at Runtime: Logs and Tests

To distinguish cases, log milestones:

~~~text
[A] JTA transaction begins
[B] EntityManager.isJoinedToTransaction() = false
[C] em.persist(Product)
[D] em.joinTransaction()
[E] EntityManager.isJoinedToTransaction() = true
[F] em.flush()
[G] SQL INSERT ...
[H] JTA transaction commits
~~~

With a synchronized EntityManager, joined status can already be true once it participates in JTA. With unsynchronized, it usually flips to true once `joinTransaction()` succeeds.

### 19.1. Controlled SQL Logging

Hibernate and EclipseLink have their own SQL logging mechanisms. Property names or loggers vary by provider/version. Example Hibernate properties:

~~~properties
hibernate.show_sql=true
hibernate.format_sql=true
~~~

These are not standard Jakarta Persistence properties. If using EclipseLink, configure EclipseLink's corresponding logging. To inspect transaction boundaries, raw SQL logs alone are sometimes insufficient: logs from the transaction manager or JDBC instrumentation are needed.

Do not enable bind-parameter logging containing sensitive data in production without proper safeguards.

### 19.2. Basic Integration Test

With a JTA test environment capable of creating UserTransaction and EntityManagerFactory, you can test the sequence:

~~~java
EntityManager em =
    emf.createEntityManager(SynchronizationType.UNSYNCHRONIZED);

try {
    utx.begin();

    Product p = new Product("TEST-220", "Unsync JTA");
    em.persist(p);

    boolean notJoinedYet = !em.isJoinedToTransaction();

    em.joinTransaction();
    boolean joinedNow = em.isJoinedToTransaction();
    if (!joinedNow) {
        throw new AssertionError("Expected joined persistence context");
    }

    em.flush();
    Long id = p.getId();
    if (id == null) {
        throw new AssertionError("ID not allocated after flush");
    }

    utx.commit();
} finally {
    em.close();
}
~~~

This example illustrates the **happy path** and assumes a transaction manager/JTA datasource, sequence, schema, and proper rollback handling in the test harness. In real tests, wrap with try/catch to roll back on error; you can reuse the `UserTransaction` handling pattern from section 9.

A separate test can call **`em.flush()` before `joinTransaction()`** in a new transaction and assert **`TransactionRequiredException`**. **Do not continue using a transaction that just threw an exception**; roll back and recreate contexts for subsequent tests.

### 19.3. Scenarios Worth Testing

| Test | What to Observe |
|---|---|
| Synchronized + active transaction | Context joins JTA appropriately, commit writes data |
| Unsynchronized + active transaction, unjoined | Does not auto-flush pending changes on JTA commit |
| Unsynchronized + join + flush | DML is synchronized into current JTA |
| Unsynchronized + flush before join | Exception matching contract |
| Extended unsynchronized across two calls | State persists per stateful component lifecycle |
| After join then rollback | No committed DML; object state needs handling |
| Two transactions editing same entity | `@Version`/optimistic conflict per provider |
| Using two distinct JTA transactions | Do not assume context joins new transaction automatically |
| Query before and after join/flush | Distinguish pending state from synchronized data |
| Combining separate JDBC connection | Distinguish whether resource enlisted in same JTA |
| RESOURCE_LOCAL using JTA sync API | Do not confuse transaction models |
| Constraint error at flush | Transaction rolls back and scope cleans up safely |

### 19.4. Verifying Actual Commit

Do not look solely at **`Product.getId() != null`** after flush to conclude data was saved. An ID could be allocated yet the transaction later rolls back. You must:

1. Commit the JTA transaction successfully.
2. Open a new independent transaction/EntityManager.
3. Read back by primary key.
4. Confirm data is accurate and truly committed.

In tests with a clean database, clean up test data in a separate transaction. Do not assume rollback resets sequence values.

## 20. Troubleshooting: Symptoms and Approaches

| Symptom | Common Cause | How to Check |
|---|---|---|
| Committed yet draft data missing | UNSYNCHRONIZED context did not join | Check `em.isJoinedToTransaction()`, `joinTransaction`, and scope |
| `em.flush()` throws TransactionRequiredException | No JTA transaction or context unjoined | Check transaction manager and join |
| `em.getTransaction()` throws error | EntityManager uses JTA, not RESOURCE_LOCAL | Use valid CMT/@Transactional/UserTransaction |
| `joinTransaction()` invalid | No active JTA or EntityManager in wrong state | Check active transaction, EM lifecycle |
| EntityManager lost draft on next request | Transaction-scoped context ended | Use extended with right lifecycle or DB/DTO drafts |
| Draft data unexpectedly flushed | Extended SYNCHRONIZED joined JTA unintentionally | Check synchronization and transaction propagation |
| Joined yet SQL shows no UPDATE | Dirty state might not have flushed yet | Check flush mode, join, and SQL logs |
| Submit update failed on version | Context held stale data too long | `@Version`, reload, and conflict handling |
| Constraint errors only at submit | DML did not run until join/flush | Early validation and DB violation handling |
| Object still has ID after rollback | ID allocated before commit | Never treat ID as proof of commit |
| External JDBC connection misses flushed INSERT | Different transaction or isolation | Check JTA enlistment and DataSource |
| Cache holds stale state | Long-lived context and DB modified elsewhere | Refresh/reload per scope and policy |
| "Already associated" / context conflict | Incompatible contexts/propagation | Review persistence unit, type, and synchronization |
| Transaction marked rollback-only after exception | Flush/constraint/JTA error | Roll back, close broken scope, retry safely |
| SQL ran early right after persist | Generator or provider ran SQL for ID/sync | Check strategy, SQL, and transaction logs |

When encountering errors, identify **transaction type**, **persistence context scope**, **synchronization type**, **join point**, **flush mode**, and **provider/dialect** before changing annotations. A "DB not written" bug can be caused by an unjoined context, a rolled-back transaction, or a schema/constraint issue; do not blame everything on UNSYNCHRONIZED.

## 21. Common Misconceptions

### 21.1. "If a JTA transaction exists, every EntityManager auto-joins"

False. UNSYNCHRONIZED lets a context avoid auto-joining. Call **`joinTransaction()`** at the point you actually want synchronization.

### 21.2. "UNSYNCHRONIZED is read-only mode"

False. Its purpose is **controlling JTA participation**, not making a context read-only. The context can hold pending changes consistent with its lifecycle and flush after joining.

### 21.3. "UNSYNCHRONIZED means FlushModeType.COMMIT"

False. `FlushModeType.COMMIT` still describes flush behavior for queries inside a context **already participating in a transaction**; it does not break or create JTA participation.

### 21.4. "joinTransaction() commits immediately"

False. Joining only enlists in the transaction; flush/commit are separate steps.

### 21.5. "Every persist() runs SQL INSERT immediately"

Not guaranteed. The provider may defer INSERT or need early SQL for ID allocation. IDENTITY and SEQUENCE behave differently.

### 21.6. "Editing an object in an extended context means data is safe"

False. In-memory state is not committed DB data, and an extended context is not a crash/restart-durable draft store.

### 21.7. "Rolling back any JTA transaction clears unjoined drafts"

False. Rollback does not wipe state in a context that never participated in that transaction.

### 21.8. "SYNCHRONIZED always flushes on every query"

Incorrect. `FlushModeType.AUTO` lets the provider synchronize when needed to guarantee query accuracy; flushing does not mean every SELECT generates an UPDATE.

### 21.9. "One EntityManager can be used concurrently from multiple threads"

False. Never share an EntityManager or extended context across multiple threads writing concurrently. Use proper scopes and transaction boundaries.

### 21.10. "@PostPersist means the database committed"

False. Callbacks can run at flush before commit. External side effects must be coordinated with the transaction.

### 21.11. "An unsynchronized context preserves drafts across every HTTP request"

False. Context scope determines lifetime. A transaction-scoped context does not become extended merely because of UNSYNCHRONIZED.

### 21.12. "joinTransaction() replaces every transaction mechanism"

False. It does not open/commit transactions, grant resource permissions, fix datasource or isolation bugs, or solve distributed transactions automatically.

## 22. Choosing in Real-World Applications

| Need | Typically Suitable Choice |
|---|---|
| Standard CRUD: each request writes and commits | Transaction-scoped SYNCHRONIZED |
| Service calling multiple repositories in one JTA | Synchronized, consistent transaction propagation |
| Short multi-step draft inside one stateful component | Extended UNSYNCHRONIZED, join on Submit |
| Stateless multi-node web app where drafts survive restarts | DB-stored drafts or separate DTOs; do not rely solely on extended context |
| Deferring flush before queries while still auto-joining | SYNCHRONIZED + FlushModeType.COMMIT if semantics fit |
| Deciding whether to join JTA or not | UNSYNCHRONIZED + `joinTransaction()` |
| Committing across multiple resources | Appropriate JTA transaction manager/datasource/resource enlistment |
| External events after commit | Outbox or transaction-aware event mechanism |

**Design recommendation:** ordinary CRUD applications rarely have a reason to use UNSYNCHRONIZED. It is an advanced mechanism useful when needing to **hold and coordinate state inside a persistence context independently of when it joins a specific JTA transaction**.

## 23. Hands-on Exercises

### Exercise 1: What Do the Two Annotations Mean?

~~~java
@PersistenceContext(
    type = PersistenceContextType.EXTENDED,
    synchronization = SynchronizationType.UNSYNCHRONIZED
)
private EntityManager em;
~~~

**Question:** Are EXTENDED and UNSYNCHRONIZED the same concept?

**Answer:** No. EXTENDED specifies that context lifetime spans across transactions per component lifecycle; UNSYNCHRONIZED specifies that the context does not auto-join JTA.

### Exercise 2: Missing INSERT After Commit

A `@Transactional` method persists into an unsynchronized context and returns without joining. The transaction manager commits successfully, yet the DB shows no new record.

**Question:** How can this be explained?

**Answer:** The context had not joined the transaction, so pending changes did not auto-flush into that JTA transaction. Evaluate context lifecycle and explicitly call `joinTransaction()` inside an appropriate transaction before expecting a commit.

### Exercise 3: flush() Before Join

~~~java
// JTA T1 exists yet UNSYNCHRONIZED context has not joined:
em.persist(product);
em.flush();
~~~

**Question:** Why can `TransactionRequiredException` occur even though "a transaction is running"?

**Answer:** EntityManager does not merely need *some* transaction existing somewhere; the persistence context must **participate in an appropriate transaction**. Flushing an unjoined UNSYNCHRONIZED context is invalid.

### Exercise 4: JTA or RESOURCE_LOCAL?

An application declares a JTA persistence unit and then calls:

~~~java
em.getTransaction().begin();
~~~

**Question:** What is wrong?

**Answer:** `EntityTransaction` is for resource-local. With JTA, use container-managed transactions, `@Transactional`, or `UserTransaction` where permitted.

### Exercise 5: 10-Minute Draft Authoring

A user opens a form, adds 5 lines, edits 3 times, and clicks Submit. The team wants to keep managed entities across steps without writing to the DB until Submit.

**Question:** Which configuration is a candidate?

**Answer:** Extended unsynchronized context attached to a stateful component with a clear lifecycle; editing steps do not join, Submit opens JTA and calls `joinTransaction()`. Consider timeouts, memory, and stale data. For stateless web apps, draft DTOs or a DRAFT table are often more reliable.

### Exercise 6: Extended Synchronized Exposing Draft Changes

An editor uses EXTENDED SYNCHRONIZED. Before the user clicks Save, another method with a JTA transaction is called on the same component and the provider flushes pending changes.

**Question:** Why can this happen?

**Answer:** EXTENDED only extends context lifetime. SYNCHRONIZED can still auto-join eligible transactions and synchronize state. If needing "commit only on Submit," design transaction boundaries and synchronization carefully.

### Exercise 7: Context Holds Stale Data

Editor A loads Product version 7 and edits it in an extended unsynchronized context. Transaction B updates the same Product to version 8. A then joins and flushes.

**Question:** What is the risk?

**Answer:** An optimistic locking conflict can occur. UNSYNCHRONIZED does not stop other transactions from updating the DB and does not auto-refresh entities. `@Version`, conflict handling, and possible reloading are required.

### Exercise 8: Flush Succeeds Followed by Rollback

~~~java
em.joinTransaction();
em.persist(product);
em.flush();
// A business error marks JTA rollback-only.
~~~

**Question:** Is the product guaranteed to be durably saved?

**Answer:** No. SQL may have executed, yet the transaction has not committed. Rollback can undo the DML, while allocated IDs or external side effects may not revert.

### Exercise 9: Two Datasources

EntityManager joined JTA and flushed an INSERT, yet code using an independent JDBC connection from another datasource does not see the new row.

**Question:** Did flush fail?

**Answer:** Not necessarily. The other connection may not be enlisted in the same JTA transaction or isolation forbids reading uncommitted data. Check the transaction manager, datasources, and connection scopes.

### Exercise 10: Choosing Flush Mode

A developer sets **`em.setFlushMode(FlushModeType.AUTO)`** on an unsynchronized context and assumes queries will auto-flush all changes into JTA even before joining.

**Question:** Is this assumption correct?

**Answer:** No. AUTO governs ensuring query accuracy within valid synchronization scope; it does not replace **`joinTransaction()`**.

### Exercise 11: A New Transaction After One Join

An extended unsynchronized context joined and committed T1. Later another method opens T2, modifies a managed entity, and wants to flush.

**Question:** Can you assume the context is participating in T2 because it participated in T1?

**Answer:** Do not assume that. Verify the current transaction and perform joining per contract/lifecycle, checking `isJoinedToTransaction()` as appropriate.

### Exercise 12: Callbacks and External Events

A `@PostPersist` listener sends a confirmation email. Product is flushed inside JTA T1, yet T1 rolls back because another entity violated an FK.

**Question:** Does the email automatically roll back?

**Answer:** No. Callbacks can fire before JTA commit and emails live outside the DB transaction. Use afterCommit/outbox mechanisms with retries if consistency is required.

## 24. Key Takeaways

**SYNCHRONIZED** and **UNSYNCHRONIZED** in JPA answer *when a persistence context joins JTA*, not *whether entities are allowed to be read/written* or *how the transaction commits*.

Flow summary:

~~~text
SYNCHRONIZED:
  JTA active -> context participates appropriately
             -> flushes when needed
             -> JTA commit/rollback

UNSYNCHRONIZED:
  context holds managed state
          -> JTA active (not auto-joined)
          -> em.joinTransaction()
          -> flushes when needed
          -> JTA commit/rollback
~~~

When designing, consider **JTA transaction type**, **TRANSACTION vs EXTENDED context**, **SynchronizationType**, **FlushModeType**, and **component lifecycle** together. An extended unsynchronized context is very useful for controlled draft-authoring scenarios, yet requires explicit joining and careful management of stale data, rollbacks, and resources. For ordinary transactional CRUD, a transaction-scoped synchronized context remains the simpler, clearer, and easier-to-operate choice.
