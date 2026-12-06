# Detaching One Entity with detach and All Entities with clear

In JPA, annotating a Java object with `@Entity` does not mean every change made to that object will always be saved to the database. JPA automatically tracks only entities managed by a specific **persistence context**. When an entity transitions to the **detached** state, it remains a Java object carrying its old data and identifier, yet that persistence context **no longer automatically detects and records changes to it**.

Two standard operations for intentionally stopping management are:

- **`EntityManager.detach(entity)`:** detaches a specific entity from the current persistence context. It can also affect related entities if associations are configured with `DETACH` or `ALL` cascade.
- **`EntityManager.clear()`:** empties the entire contents of the current persistence context, causing **all entities currently managed in this context to become detached**.

This lesson in the **Persistence Context** chapter focuses on this management boundary: when to use `detach` or `clear`, what happens to dirty checking and transactions, how to avoid losing unflushed changes, and how to work with entities again using `find` or `merge`.

## 1. What Does a Persistence Context Manage?

A **persistence context** is the set of entity instances managed by JPA within a unit of work. For the same entity type and primary key, the persistence context maintains identity consistency within its scope. It is commonly viewed as the **first-level cache** attached to an `EntityManager`.

For example:

```java
Product first = em.find(Product.class, 10L);
Product second = em.find(Product.class, 10L);

System.out.println(first == second); // true when same context, same identity
```

Here, two `find` calls for the same identity within **the same persistence context** normally return **the exact same managed instance**. However, you should not infer that two lookups on two different `EntityManager`s return the same object reference.

For managed entities, changes are typically synchronized via **dirty checking**:

```java
Product product = em.find(Product.class, 10L);
product.rename("New Name");

// No need to call em.persist(product) or em.merge(product)
// if product remains managed and the transaction is valid.
```

At flush time, the JPA provider compares/tracks state to detect changes and generates corresponding SQL. How the provider organizes snapshots or bytecode enhancement is an implementation detail; what matters is that **dirty checking is tied to managed entities**.

### Four Common Entity States

| State | Description | Changes Automatically Tracked by JPA? |
|---|---|---|
| **New / transient** | Newly created object, not yet placed in a persistence context | No |
| **Managed / persistent** | Object currently belonging to a persistence context | Yes |
| **Detached** | Object previously managed or detached, no longer belonging to the current context | No |
| **Removed** | Managed entity marked for deletion; deletion is synchronized per transaction rules | Not used for normal entity updates |

An entity having `id != null` does not automatically prove it is managed; it may be **detached**, or a new object assigned an ID by the application before saving. Check status using `em.contains(entity)` on the **specific EntityManager** instead of inspecting only the `id` value.

```mermaid
flowchart TD
    N["new Product(...)"] -->|persist| M["Managed in persistence context"]
    M -->|detach(entity)| D["Detached: one entity"]
    M -->|clear()| A["Detached: all managed entities in context"]
    M -->|close()| C["Context closed; entities no longer managed in that context"]
    D -->|merge(entity)| X["Returns a managed instance"]
    A -->|merge(entity)| X
    M -->|remove(entity)| R["Removed: awaiting DELETE synchronization"]
```

Note: the diagram illustrates common state transitions, not every exception condition or full cascade rules. `merge` **does not turn the passed-in argument object itself into managed**; it returns another managed instance or the corresponding already-managed instance.

## 2. detach(entity): Detaching Exactly One Entity

Standard method:

```java
em.detach(product);
```

If `product` is currently managed in `em`'s persistence context, the call asks the provider to **stop managing that instance**.

You can observe this using `contains`:

```java
Product product = em.find(Product.class, productId);

System.out.println(em.contains(product)); // true
em.detach(product);
System.out.println(em.contains(product)); // false
```

After `detach`:

- `product` remains a normal Java object; `getId()` and loaded fields can still be used.
- `product` retains its primary key; `detach` **does not delete rows from the database**.
- JPA stops dirty-checking changes on `product` in that persistence context.
- Other entities currently managed in the same context **remain managed**, unless detach cascades or related effects apply.
- Reloading the same identity can return **a new managed instance**, with a different reference from the detached `product`.

### Example Distinguishing Two References

```java
Product original = em.find(Product.class, productId);

em.detach(original);

Product reloaded = em.find(Product.class, productId);

System.out.println(original == reloaded);       // false
System.out.println(em.contains(original));       // false
System.out.println(em.contains(reloaded));       // true
System.out.println(
    original.getId().equals(reloaded.getId()));  // true
```

Both objects share the same DB key yet differ in management status. The reference identity result in the example assumes `original` was a managed entity before detach and no special mechanism returns the exact detached instance; this is precisely how JPA expresses persistence context boundaries.

**Do not confuse ID equality with an object remaining managed.** Even if the entity's `equals` returns true by ID, `em.contains(original)` is still false after detach.

## 3. clear(): Detaching All Managed Entities in the Context

`EntityManager.clear()` takes no arguments:

```java
em.clear();
```

It **empties the persistence context**. Every managed entity in that context transitions to detached, even objects unrelated to the current business step.

```java
Product first = em.find(Product.class, firstId);
Product second = em.find(Product.class, secondId);

System.out.println(em.contains(first));  // true
System.out.println(em.contains(second)); // true

em.clear();

System.out.println(em.contains(first));  // false
System.out.println(em.contains(second)); // false
```

When an application uses an `EntityManager` over a span and needs to release a large number of loaded entities, `clear` is the tool to sever all management ties with those entities. However, it is a **broad operation**: Java variables still pointing to old objects will no longer be managed.

### Distinguish clear from close

- `clear()`: the context is emptied, yet **the EntityManager remains open and usable**, barring other state limits.
- `close()`: ends the lifecycle of an application-managed EntityManager; do not continue using a closed manager.
- `clear()` does not close the connection pool, does not destroy the `EntityManagerFactory`, and does not mean committing/rolling back a transaction.
- `clear()` is not a command to clear the **second-level cache** at the `EntityManagerFactory` level. First-level cache tied to the persistence context and second-level cache are different concepts.

For example:

```java
em.clear();

Product managedAgain = em.find(Product.class, productId);
// EntityManager still works; managedAgain belongs to the current
// context after it was emptied.
```

## 4. Comparison Table of detach, clear, and Related Operations

| Operation | Scope | Entities Still Managed? | Typical Effect on DB |
|---|---|---|---|
| `em.detach(p)` | One entity `p`, plus related entities with DETACH cascade | `p` is no longer managed | Not a DELETE command; unflushed changes on `p` may not be saved |
| `em.clear()` | Entire persistence context | No old managed entities remain | Discards unflushed changes awaiting context synchronization |
| `em.flush()` | Synchronizes pending persistence context changes | Still managed | Emits SQL inside transaction; **not yet committed** |
| `em.refresh(p)` | Re-reads state of managed entity from DB per refresh rules | `p` stays managed | Can overwrite unflushed changes on `p` with DB data |
| `em.remove(p)` | Marks managed entity and applicable cascades for deletion | Transitions to removed state | Requests DELETE on transaction sync |
| `em.close()` | Closes application-managed EntityManager | Instances no longer managed by closed EM | Releases context resources; does not replace commit |
| `emf.getCache().evict(...)` | Second-level cache via `Cache` API if provider supports | Does not affect L1 managed/detached status | Does not directly modify DB |
| `em.merge(detached)` | Merges state into a managed instance | **Returned object** is managed; argument stays detached | Changes can be written at flush/commit |

**Key difference:** `detach` and `clear` both cut off dirty checking, yet one targets a specific entity while the other targets the entire context.

## 5. Biggest Risk: Unflushed Changes Can Be Lost

This is the scenario to remember before using `detach` or `clear`.

Suppose an active transaction:

```java
Product product = em.find(Product.class, id);
product.rename("Name being edited");

// New change lives in the managed entity.
em.detach(product);

em.getTransaction().commit();
```

Do not expect the new name to be saved. When an entity is detached before the provider synchronizes changes, **unflushed changes on that entity may be ignored**. How much SQL was already sent earlier depends on prior operations and flush mode, so do not use detach as an isolated rollback mechanism.

Similarly:

```java
Product one = em.find(Product.class, firstId);
Product two = em.find(Product.class, secondId);

one.rename("New A");
two.rename("New B");

em.clear();  // Both managed instances are detached.
em.getTransaction().commit();
```

If unflushed, pending changes on both `one` and `two` **may not be written**. The safe operating rule is to **synchronize before detaching** if you actually want to keep changes.

### Workflow: flush then detach

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = em.find(Product.class, id);
    product.rename("Name to be saved");

    em.flush();          // Synchronize SQL inside transaction.
    em.detach(product);  // From here on, no more dirty checking.

    tx.commit();         // Commit transaction.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

`flush()` ensures the provider sends pending changes to the DB per JPA semantics; **it does not guarantee the transaction will ultimately commit successfully**. If an error occurs after flush and the transaction rolls back, those changes roll back with the transaction.

### Workflow: flush then clear

```java
tx.begin();

try {
    Product a = em.find(Product.class, firstId);
    Product b = em.find(Product.class, secondId);

    a.rename("New A");
    b.rename("New B");

    em.flush(); // Synchronize both changes.
    em.clear(); // Detach all entities; em can still be used.

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

With an application-managed EntityManager and `RESOURCE_LOCAL` transactions, calling flush while the transaction is active is the clearest approach. In environments using a transaction manager/JTA, follow the transaction boundaries provided by the environment.

**Do not treat flush as saving only a single entity.** `em.flush()` can synchronize **multiple managed entities** and changed associations in the persistence context, not just the object you are about to detach.

## 6. Complete Java SE Example: EntityManager, detach, and clear

We use a `Product` entity with price, name, and `Long` key to observe each state.

### 6.1. Example Structure

```text
detach-clear-demo/
├── pom.xml
└── src/main/
    ├── java/demo/
    │   ├── Product.java
    │   └── Main.java
    └── resources/
        └── META-INF/
            └── persistence.xml
```

The example illustrates Java 17, Jakarta Persistence API 3.1, Hibernate ORM 6.x, and the H2 database. The dependency versions below form a consistent API-generation sample, not a claim of the latest releases.

```xml
<!-- pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>detach-clear-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

### 6.2. Entity Product

File `src/main/java/demo/Product.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 200)
    private String name;

    @Column(name = "price", nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Version
    private Long version;

    protected Product() {
        // JPA constructor.
    }

    public Product(String name, BigDecimal price) {
        rename(name);
        changePrice(price);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void rename(String value) {
        Objects.requireNonNull(value, "name");
        if (value.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        this.name = value;
    }

    public void changePrice(BigDecimal value) {
        Objects.requireNonNull(value, "price");
        if (value.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
        this.price = value;
    }
}
```

`@Version` serves optimistic locking when the entity is updated through normal JPA paths; it **does not change** the definition of managed/detached. Even a versioned entity does not automatically save edits once detached.

### 6.3. Persistence Unit

File `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
                 https://jakarta.ee/xml/ns/persistence
                 https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">
    <persistence-unit name="productsPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.Product</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:productsdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

The `drop-and-create` setting is only for demos/tests because it can **drop existing schemas and data**. For production databases, use proper migrations and never auto-drop tables on application startup.

### 6.4. Running Two Operations in the Same EntityManager

File `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.math.BigDecimal;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("productsPU");

        try {
            Long[] ids = seed(emf);
            demonstrateDetach(emf, ids[0], ids[1]);
            demonstrateClear(emf, ids[0], ids[1]);
        } finally {
            emf.close();
        }
    }

    private static Long[] seed(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                Product keyboard = new Product(
                    "Keyboard", new BigDecimal("250000"));
                Product mouse = new Product(
                    "Mouse", new BigDecimal("150000"));

                em.persist(keyboard);
                em.persist(mouse);
                tx.commit();

                return new Long[]{keyboard.getId(), mouse.getId()};
            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void demonstrateDetach(
            EntityManagerFactory emf, Long firstId, Long secondId) {

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                Product keyboard = em.find(Product.class, firstId);
                Product mouse = em.find(Product.class, secondId);

                System.out.println("Before detach: "
                    + em.contains(keyboard) + ", "
                    + em.contains(mouse));

                em.detach(keyboard);

                System.out.println("After detach: "
                    + em.contains(keyboard) + ", "
                    + em.contains(mouse));

                // Edit detached keyboard: no longer dirty-checked.
                keyboard.rename("Keyboard - detached change");

                // Edit still-managed mouse: provider can write UPDATE.
                mouse.rename("Mouse - managed change");

                tx.commit();

            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }

        EntityManager verify = emf.createEntityManager();
        try {
            System.out.println("After detach commit:");
            System.out.println("  " + verify.find(Product.class, firstId)
                .getName());
            System.out.println("  " + verify.find(Product.class, secondId)
                .getName());
        } finally {
            verify.close();
        }
    }

    private static void demonstrateClear(
            EntityManagerFactory emf, Long firstId, Long secondId) {

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                Product keyboard = em.find(Product.class, firstId);
                Product mouse = em.find(Product.class, secondId);

                // Intentionally make no changes before clear to highlight boundary.
                em.clear();

                System.out.println("After clear: "
                    + em.contains(keyboard) + ", "
                    + em.contains(mouse));

                // Changes after clear are not automatically saved.
                keyboard.rename("Ignored keyboard change");
                mouse.rename("Ignored mouse change");

                Product loadedAgain =
                        em.find(Product.class, firstId);

                System.out.println("Loaded new managed reference: "
                        + (loadedAgain != keyboard));
                System.out.println("Loaded is managed: "
                        + em.contains(loadedAgain));

                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) tx.rollback();
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

Run:

```bash
mvn compile exec:java
```

Illustrative output (omitting provider logs):

```text
Before detach: true, true
After detach: false, true
After detach commit:
  Keyboard
  Mouse - managed change
After clear: false, false
Loaded new managed reference: true
Loaded is managed: true
```

These lines clarify:

1. `detach(keyboard)` stops managing only `keyboard`, while `mouse` stays managed.
2. Once `keyboard` is detached, renaming it does not automatically write a SQL `UPDATE`.
3. `mouse` remains managed, so its change can be written at transaction commit.
4. `clear()` stops managing both loaded objects.
5. After clear, `em.find(...)` creates or retrieves a managed instance for the corresponding identity in the newly emptied context; the old object does not automatically become managed again.

**Note:** This is an example of explicit sequential lifecycle management; exact SQL emission timing, additional log statements, and cache operations depend on the provider/dialect. When analyzing performance, inspect actual SQL rather than inferring every Java method equals one query.

## 7. Only Changes to Managed Entities Are Dirty-Checked

Suppose two products are loaded in the same transaction:

```java
Product a = em.find(Product.class, firstId);
Product b = em.find(Product.class, secondId);

a.rename("A updated");
b.rename("B updated");

em.detach(a);

em.getTransaction().commit();
```

If neither entity was flushed before `detach(a)`, only the change on `b` may be written. `a` left the persistence context, and `a`'s in-memory state does not automatically equal DB state.

Conversely:

```java
Product a = em.find(Product.class, firstId);
Product b = em.find(Product.class, secondId);

a.rename("A updated");
b.rename("B updated");

em.flush();
em.detach(a);

b.rename("B updated further");
em.getTransaction().commit();
```

- The first flush synchronizes changes on both `a` and `b` into the transaction.
- Detaching `a` ends tracking of further changes on `a`.
- `b` remains managed, so `b`'s subsequent change can be synchronized at commit.
- If the transaction ultimately rolls back, even SQL already flushed is not committed.

This distinguishes **detaching to stop future tracking** from **rolling back to cancel transaction changes**.

## 8. Reloading After Detach or Clear

A detached entity does not automatically become tracked by JPA simply because a new entity with the same ID is loaded.

### 8.1. find After detach

```java
Product stale = em.find(Product.class, id);

em.detach(stale);

// Now stale is no longer managed.
Product managed = em.find(Product.class, id);

// managed is tracked; stale remains detached.
```

If `stale` is modified afterward:

```java
stale.rename("Name on detached object");
```

this change does not automatically appear on `managed`. The two objects can hold different contents despite having the same ID.

### 8.2. find After clear

```java
Product oldA = em.find(Product.class, idA);
Product oldB = em.find(Product.class, idB);

em.clear();

Product newA = em.find(Product.class, idA);

// oldA and oldB are both detached.
// newA is managed in the current context.
```

If the application retains old references to return data to an API, remember they can be stale. `clear` does not automatically reload data into old objects.

### 8.3. refresh Is Not a Substitute for merge

`em.refresh(entity)` applies to a managed entity and requests re-reading DB state, which can lose unflushed changes on that entity. Calling `refresh` directly on a detached object can be rejected by JPA because the entity is no longer managed.

To load the latest DB data into a managed instance, one approach is calling `find` again after detach/clear or `refresh` on the corresponding managed instance. To bring changes of a detached object back into the persistence context, use `merge` per appropriate semantics.

## 9. merge(): How to Continue Working with a Detached Entity

After detaching, you can edit the object outside the persistence context, then re-apply its **state** via `merge`:

```java
Product detached = em.find(Product.class, id);
em.detach(detached);

detached.rename("Name edited outside context");

EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product managed = em.merge(detached);

    // managed is the instance to continue using in the context.
    System.out.println(em.contains(detached)); // false
    System.out.println(em.contains(managed));  // true

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
}
```

**Important semantics:**

- `merge(detached)` **copies persistent state** from the argument onto a corresponding managed entity.
- The method returns the managed instance. The `detached` argument **remains detached**.
- The provider may have to query the DB to retrieve the managed target or state for merging.
- Changes are sent to the DB at flush/commit, not saved merely by calling `merge`.
- `@Version` can help detect conflicts caused by another transaction updating the entity after the detached object was loaded; exact exception types and timing depend on provider and transaction.

### Do Not Ignore the Returned Object

Easily confused example:

```java
em.merge(detached);
detached.rename("Further edit after merge"); // Not automatically tracked.
```

Appropriate approach:

```java
Product managed = em.merge(detached);
managed.rename("Further edit on managed instance");
```

### Do Not Use merge Blindly

Calling `merge` on an entire detached object can overwrite newer state if concurrency policies are inadequate. Especially when an API receives a DTO with only a few fields, do not construct a "missing-attributes" entity and `merge` all fields as if it were a full snapshot. A safer approach is loading the managed entity in a transaction, checking permissions and version, and then updating only allowed fields.

`persist` is typically meant for new entities; calling `persist` on an already detached entity can be rejected by the provider or fail on flush. When updating data from a detached object is needed, `merge` or editing a reloaded managed entity are more appropriate JPA approaches.

## 10. DETACH Cascade: Detaching One Entity Can Affect Others

The method name `detach(entity)` easily leads learners to think **only a single object** is ever affected. That is not strictly true when associations declare **`CascadeType.DETACH`** or **`CascadeType.ALL`**.

For example:

```java
@Entity
public class Project {

    @Id
    private Long id;

    @OneToMany(mappedBy = "project", cascade = CascadeType.DETACH)
    private List<TaskItem> tasks = new ArrayList<>();

    // Remaining members omitted.
}
```

`TaskItem` is an entity with the inverse relationship:

```java
@Entity
public class TaskItem {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "project_id")
    private Project project;

    // Remaining members omitted.
}
```

When `Project` and its related `TaskItem`s are managed, a call to:

```java
em.detach(project);
```

can cascade the detach operation along configured relationship metadata, causing related entities to become no longer managed as well. The snippet above is an excerpt to explain the annotation, not a complete entity with constructors and business mappings.

### Distinguish Cascade from Detach All

- `detach(project)` combined with `DETACH` cascade: follows only **the relationship graph and appropriate cascade rules**.
- `clear()`: detaches **all managed entities** in the context, without needing traversal from a specific root.
- Do not assume `detach(project)` always detaches only project, nor assume it detaches the entire database graph regardless of cascades.

In a domain model, you may choose **not** to cascade detach, because a child object often has reasons to stay managed independently. Check cascade policies against lifecycles and operational needs rather than adding `CascadeType.ALL` to every association just to save configuration.

### detach Does Not Sever Java Links

If `project.getTasks()` already holds `TaskItem`s, calling `em.detach(project)` **does not automatically remove elements from the list**, does not set `task.project = null`, and does not delete foreign keys in the DB. It only changes the management state of the corresponding entities.

Therefore, detach is completely different from domain operations such as `project.removeTask(task)` or `em.remove(task)`.

## 11. Lazy Loading After Detach or Clear

A detached entity still retains **already loaded** attributes. However, uninitialized `LAZY` relationships may be inaccessible when the entity is no longer connected to an appropriate persistence context.

For example:

```java
Order order = em.find(Order.class, orderId);
em.detach(order);

for (OrderLine line : order.getLines()) {
    // If order.lines has not been initialized:
    // Hibernate may throw LazyInitializationException.
}
```

`Order` and `OrderLine` are illustrative entities, not part of the `Product` demo earlier. The essence of the problem is not "detached entities cannot read any data", but **lazy data is not yet in the object** and there is no active session/context ready to load it.

### How to Satisfy Read Needs Properly

- If only a few fields are needed for an API response: use a JPQL DTO projection.
- If specific relationships are needed: query with an intentional fetch join or `EntityGraph` while the persistence context is open.
- If a collection can be very large: paginate the collection with a separate query; do not load everything just to avoid a lazy exception.
- If data must cross a boundary without an EntityManager: transform into DTOs inside the transaction instead of passing detached entities outward and letting downstream layers call lazy getters.

Compact DTO example:

```java
public record ProductView(Long id, String name, BigDecimal price) {}
```

```java
List<ProductView> page = em.createQuery(
    """
    SELECT new demo.ProductView(p.id, p.name, p.price)
    FROM Product p
    ORDER BY p.id
    """,
    ProductView.class
)
.setMaxResults(30)
.getResultList();
```

`ProductView` is a record in package `demo`; import `java.math.BigDecimal` and `java.util.List` in the corresponding file. With projections, data is retrieved explicitly without keeping an entire managed entity graph just for display.

## 12. clear in Batch Data Processing

An application importing 100,000 products may create many entities in the same transaction. If you keep calling `persist` without managing the persistence context, the number of managed entities grows, consuming memory and making flush/dirty-checking operations heavier.

Common pattern:

```java
int batchSize = 100;
int processed = 0;

EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    for (ProductInput input : inputs) {
        Product product = new Product(
            input.name(),
            input.price()
        );
        em.persist(product);
        processed++;

        if (processed % batchSize == 0) {
            em.flush();  // Send pending SQL.
            em.clear();  // Discard processed managed entities.
        }
    }

    em.flush(); // Final remainder smaller than a full batch.
    em.clear();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
}
```

`ProductInput` is a hypothetical DTO with `name()` and `price()`. The code snippet illustrates only **one large transaction whose persistence context is cleaned per batch**; it does not automatically address database transaction limits, input source memory, retries, or mid-process data errors.

### Why Flush Before Clear?

If you call:

```java
em.clear(); // Discards managed entities before SQL is synchronized.
```

then unflushed changes/inserts can be lost from the persistence work. Calling `em.flush()` first helps the provider send them to the DB within the current transaction.

### Why Not Just Clear Without Flushing?

`clear` severs management ties; it does not mean "write everything and then empty". Calling `flush` provides an explicit synchronization boundary, while `clear` releases tracking state.

### Why Is There No Single Fixed Optimal Batch Size?

Batch sizes such as 50, 100, or 500 depend on workload, provider, driver, constraints, indexes, and available memory. Furthermore, the `IDENTITY` ID generation strategy can limit JDBC batching capabilities in some providers. Do not equate "flush/clear every 100 entities" with "the database receives exactly one batch statement for 100 INSERTs".

### Flush/Clear Does Not Split One Transaction into Multiple Transactions

In the example above, if the single transaction rolls back after the final batch, SQL flushed in earlier batches **will still roll back**. To commit in independent batches to avoid long transactions or resume easily after failures, design **multiple transactions with checkpoints**, idempotency, and partial-success handling rules. `flush/clear` only manages the persistence context and SQL synchronization; it does not create commits.

## 13. clear After Bulk JPQL/Native SQL

Another issue is **bulk update/delete**: they act directly on database data without synchronizing individual managed entities currently in the context.

For example:

```java
Product product = em.find(Product.class, id);
System.out.println(product.getPrice()); // Old price.

int changed = em.createQuery(
        """
        UPDATE Product p
        SET p.price = :newPrice
        WHERE p.id = :id
        """
    )
    .setParameter("newPrice", new BigDecimal("300000"))
    .setParameter("id", id)
    .executeUpdate();
```

Right after the bulk update, `product.getPrice()` may still hold the old price in memory. Bulk JPQL does not automatically synchronize the state of all managed entities; moreover, normal entity lifecycle callbacks and optimistic locking may be bypassed.

An intentional pattern:

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    // Synchronize pending JPA changes before running bulk DML.
    em.flush();

    int updated = em.createQuery(
            "UPDATE Product p SET p.price = :price WHERE p.id = :id"
        )
        .setParameter("price", new BigDecimal("300000"))
        .setParameter("id", id)
        .executeUpdate();

    // Discard managed snapshots that may now be stale.
    em.clear();

    Product reloaded = em.find(Product.class, id);
    System.out.println(reloaded.getPrice());

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) tx.rollback();
    throw ex;
}
```

`clear` makes old loaded state no longer managed; the subsequent `find` yields a managed instance corresponding to current data according to provider access/cache semantics. If a second-level cache or caching outside JPA exists, check how the provider invalidates caches after bulk operations.

**Important boundary:** `clear` is not a rollback command, and does not automatically update Java references held elsewhere. After clear, old object variables may still hold stale data and must be treated as detached.

If multiple unrelated entities are being edited in the same context, `clear` can stop tracking them too. Therefore, only clear after ensuring necessary changes have been flushed and subsequent operations do not depend on old managed references.

## 14. When Should You Use detach Instead of clear?

### Scenario A: Keeping Some Entities Managed, Detaching One Large Entity

Suppose a transaction is processing:

- A `Customer`, which is the main entity to continue editing.
- A `ReportSnapshot`, loaded to read lots of data, which from here on needs no dirty checking.

Then you can use:

```java
Customer customer = em.find(Customer.class, customerId);
ReportSnapshot report = em.find(ReportSnapshot.class, reportId);

// Read the report data the application needs.
em.detach(report);

// customer can still be managed in the context.
customer.updateLastViewedReport(reportId);
```

Both classes are illustrative. If `report`'s relationships have detach cascade, account for related entities. This pattern is useful when **you only want to remove a subset from the persistence context** without affecting all managed entities.

### Scenario B: Processing a Large Number of Entities in a Loop

After each flushed import or batch-processing chunk, `clear` fits because **none of the just-processed entities need to stay managed**:

```java
for (ProductInput input : inputs) {
    em.persist(new Product(input.name(), input.price()));
    // At batch boundary: em.flush(); em.clear();
}
```

If some entities still need to stay managed across batches, `clear` would detach them as well. You can split units of work across multiple EntityManagers/transactions, or organize data into IDs/DTOs to reload as needed instead of trying to maintain a gigantic managed graph.

### Scenario C: Wanting to Discard All Snapshots After a Bulk Update

`clear` is a clear operation when bulk SQL leaves a large portion of the persistence context potentially stale. If only one entity needs resynchronization, `refresh` on the managed entity or `detach` followed by `find` can have a narrower scope.

**Selection principle:** use the narrowest operation that achieves your goal, and explicitly settle unflushed changes before detaching.

## 15. In Spring / Spring Data JPA Applications

In Spring, `EntityManager` is typically managed per transaction/context via `@PersistenceContext`. The standard methods retain the same meaning:

```java
@Service
public class ProductService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void readThenDetach(Long id) {
        Product product = entityManager.find(Product.class, id);

        // Read and process as needed.
        entityManager.detach(product);

        // product is no longer managed in the current context.
    }

    @Transactional
    public void bulkRaisePrice(BigDecimal price) {
        entityManager.flush();

        entityManager.createQuery(
                "UPDATE Product p SET p.price = :price"
            )
            .setParameter("price", price)
            .executeUpdate();

        entityManager.clear();
    }
}
```

This is code in a Spring environment; Jakarta Persistence, Spring Framework dependencies, and corresponding imports are required. `@Transactional` is handled by the transaction manager; do not manually call `em.getTransaction().begin()` or `commit()` inside a Spring-managed transaction like in the Java SE example.

### How Does EntityManager in Spring Differ?

When Spring injects an EntityManager proxy, method calls route to the context corresponding to the current transaction. Calling `clear()` can detach **every entity currently managed in the same transaction/context**, including entities other services already loaded in the call stack. Therefore, calling `clear` inside a shared repository helper can cause subtle side effects.

### Spring Data JPA save After clear

After:

```java
Product product = repository.findById(id).orElseThrow();
entityManager.clear();

product.rename("New Name");
```

the `product` object is no longer managed. Depending on Spring Data JPA's new-state detection mechanism, `repository.save(product)` may call `merge`, yet you should not rely on that to mask editing a detached entity. If controlled updating is the goal, load the managed entity in an appropriate transaction and modify fields; if merging is genuinely needed, use **the object returned by save/merge** when continuing work.

### Do Not Use clear to "Guarantee Latest Data" Unconditionally

In Spring, transaction isolation, second-level cache, query cache, or multi-request environments may exist. `clear()` only discards first-level snapshots of the current context; **it does not guarantee** re-querying will see another transaction's commits under every isolation level, nor does it automatically invalidate every cache layer.

## 16. How Do detach and clear Differ from a New Transaction?

Persistence context and transaction are related yet distinct concepts:

- Transactions determine which group of changes commits/rolls back.
- Persistence contexts manage Java entity instances and synchronization progress.
- `detach`/`clear` determine which instances remain managed; **they do not end the transaction**.
- `flush` sends SQL within the transaction; **it does not end the transaction**.
- `commit` ends the transaction; persistence context lifecycle behavior depends on manager type and environment.

With an application-managed `RESOURCE_LOCAL` EntityManager in Java SE, you can use **the same EntityManager across multiple transactions** under a controlled lifecycle. With a container-managed transaction-scoped context, when the transaction ends, associated entities do not necessarily remain managed outside that context. Therefore, do not write code assuming `@Transactional` ends while entities stay managed in every configuration.

### clear Does Not Release Connections/Locks

If a transaction has executed SQL and holds locks, `em.clear()` is not a command to release the transaction or commit. Locks still depend on the DB, isolation, and transaction. To release transaction locks, end the transaction properly; detach/clear do not replace that operation.

### detach Is Not an Isolation Mechanism

A detached object is a Java snapshot that can grow stale when the DB changes. It is not a permanently consistent copy or a lock preventing concurrent updates. To write back detached data later, use versioning/optimistic locking and define conflict handling.

## 17. Cases with Cascades, Associations, and New Entities

### 17.1. Entities with Unflushed Relationships

Suppose:

```java
Order order = em.find(Order.class, orderId);
order.addLine(new OrderLine("SKU-01", 2));

em.clear();
```

If adding the child creates changes awaiting flush, clear can prevent them from being synchronized. With `cascade = PERSIST`, the new child might be managed by the provider depending on linking and flush; either way, **do not call clear immediately after unflushed changes** if you want the child saved.

Clearer approach:

```java
order.addLine(new OrderLine("SKU-01", 2));
em.flush();
em.clear();
```

This section assumes `Order.addLine` synchronizes both sides and cascade/owning-side mappings are properly designed. With complex entity graphs, understand cascade and transaction effects before calling clear.

### 17.2. Does Detaching a Child Remove It from the Parent Collection?

No. Detach only changes management status; it **does not mean removing the link** from the parent's collection.

```java
Order order = em.find(Order.class, orderId);
OrderLine line = order.getLines().get(0);

em.detach(line);

// order.getLines() does not automatically remove line just because of detach.
```

If business logic wants to remove a line from an order, use a domain helper and configure appropriate orphan removal/cascades. That is a **business operation modifying a relationship**, not a persistence context management operation.

### 17.3. Detaching a Newly Persisted Entity

An object just passed to `persist` may be awaiting INSERT. If detached before flush, do not expect the new row to necessarily be inserted. Explicitly control flush/commit points when business logic requires a successful save, and do not try to use detach as a way to "save and stop tracking".

## 18. Common Mistakes

### Mistake 1: Thinking detach Means DELETE

```java
em.detach(product); // Does not delete the product row from the database.
```

To delete a managed entity, use `em.remove(product)` in an appropriate transaction. To stop tracking without deleting, use detach.

### Mistake 2: Editing a Detached Entity and Expecting Dirty Checking

```java
em.detach(product);
product.changePrice(new BigDecimal("999000"));
// Does not automatically generate an UPDATE for the new price just on commit.
```

Edit a managed instance or `merge` state properly if you want changes saved.

### Mistake 3: Calling clear Before flush in a Batch

```java
for (ProductInput p : inputs) {
    em.persist(new Product(p.name(), p.price()));
}
em.clear(); // May discard unsynchronized INSERTs.
```

When wanting to save, synchronize with `flush` first and then clear; finally the transaction must still commit.

### Mistake 4: Using clear in One Service and Accidentally Detaching Another Service's Entities

`clear` applies to **the entire current context**. In a transaction spanning multiple services, having a helper method call clear can cause objects held by other services to lose managed status. Agree on ownership and context boundaries; do not call clear silently inside utility layers unknown to callers.

### Mistake 5: Forgetting to Handle the Object Returned by merge

```java
em.merge(detached);
detached.rename("Further edited name"); // Still detached.
```

Fix to:

```java
Product managed = em.merge(detached);
managed.rename("Further edited name");
```

### Mistake 6: Thinking clear Invalidates Every Cache

JPA's first-level cache belongs to the persistence context, while second-level cache has a different scope. `clear` does not mean L2 cache, HTTP cache, or application caches have been cleared. Evaluate each caching mechanism separately.

### Mistake 7: Calling a Lazy Getter After Detach

```java
em.detach(order);
order.getLines().size(); // May error if lazy collection is unloaded.
```

Prepare needed data inside the context using appropriate DTOs/projections/fetches; do not turn on EAGER system-wide to fix one endpoint.

### Mistake 8: Calling refresh on a Detached Object

`em.refresh(detached)` is normally invalid because refresh requires a managed entity. Use `em.find` again or `merge` depending on your goal.

### Mistake 9: Mistaking clear for Rollback

`em.flush(); em.clear(); em.getTransaction().commit()` can **commit the flushed changes**. `clear` does not revert SQL. To cancel a transaction, use `rollback`; any SQL already flushed in the transaction is still rolled back per DB semantics.

### Mistake 10: Reusing an Old Reference After clear and Assuming It Is Managed

`Product old = ...; em.clear();` does not update the `old` variable when `find` returns a new instance. When continuing work with the context, use the managed object returned from `find` or `merge`, rather than assuming the old reference was reattached automatically.

## 19. Distinguishing Common Goals

| Application Goal | Appropriate Choice | Notes |
|---|---|---|
| Stop tracking exactly one entity | `em.detach(entity)` | Watch DETACH cascades |
| Clear all managed entities in the context | `em.clear()` | All old references become detached |
| Save pending changes before detaching | `em.flush()` then detach/clear | Flush is not commit |
| Update DB from a detached object | `em.merge(...)` or load managed and edit | Returned object from merge is the managed one |
| Need fresh DB data on a managed entity | `em.refresh(entity)` | Can discard unflushed changes |
| Permanently delete a data row | `em.remove(entity)` | Requires managed entity and proper transaction |
| Release EntityManager | `em.close()` | Do not keep using closed EM |
| Discard stale state after bulk SQL | `em.flush()` (if needed), bulk DML, `em.clear()` | Do not drop other unsynchronized changes |
| Return a multi-row list to an API | DTO projection and pagination | Avoid managing and detaching huge graphs |

One overarching principle: before severing ties with the persistence context, decide **whether current managed state may be discarded or must be saved**. That is a business and transactional decision, not a minor API detail.

## 20. Practice Exercises

### Exercise 1 — Observing contains

Load two `Product`s in the same `EntityManager`. Print `contains` before and after `em.detach(first)`, then before and after `em.clear()`. Explain why detach does not directly affect the remaining entity, whereas clear does.

### Exercise 2 — Changes Before and After Detach

Within a transaction, load a product, rename it, detach it, then commit and reload in a new `EntityManager`. Repeat the experiment calling `em.flush()` before detach. Compare database values after commit.

### Exercise 3 — Keeping One Managed Instance

Load `Product` A and B. Detach A, rename both, and commit. Explain why B can be dirty-checked while A is not; verify the actual result.

### Exercise 4 — Clear Is Not Close

Call `clear()`, then use the same `EntityManager` to `find` a product again. Compare with calling `close()` and trying to reuse the manager. Describe the lifecycle difference.

### Exercise 5 — Merging a Detached Object

Load `Product`, detach it, change the price, call `merge` in a transaction, and print `contains` for both the argument object and return value. Continue modifying the returned object, commit, and re-read.

### Exercise 6 — Flush/Clear in Batch

Create 5,000 products two ways:

1. `persist` all in one transaction.
2. `persist` followed by `flush()/clear()` every 100 products.

Observe managed object count, heap usage, duration, and SQL statements. Explain why flush/clear shrinks the persistence context without splitting the transaction.

### Exercise 7 — Bulk Update Then Clear

Load a product, run bulk JPQL `UPDATE Product p SET p.price = ...`, read the price on the old reference, clear, and find again. Record the difference between the Java snapshot and DB, and explain why unflushed changes on other entities require attention.

### Exercise 8 — DETACH Cascade Relationship

Create `Project` having `TaskItem`, configuring `cascade = DETACH` on the appropriate association. Load parent and child, call `detach(parent)`, and use `contains` to observe which entities remain managed. Compare with the case without cascade configured.

### Exercise 9 — Lazy Collection and DTO

An `Order` entity has `@OneToMany(fetch = LAZY)` to `OrderLine`. Detach order before reading the collection and observe behavior when lazy is unloaded. Design a DTO query or bounded fetch to return appropriate data outside the persistence context.

## 21. Knowledge Self-Check

1. **What does `detach(entity)` do?** Stops managing that entity in the current persistence context; associations with DETACH cascade can cause related entities to detach as well.
2. **How does `clear()` differ?** It empties the entire context, detaching every managed entity in the context.
3. **After detach, does an entity lose its ID?** No. The object keeps its ID and loaded fields.
4. **Does editing a detached entity and committing automatically UPDATE?** No. Dirty checking tracks managed entities.
5. **Is `flush` synonymous with commit?** No. Flushed SQL still belongs to the transaction and can roll back.
6. **Why flush before clear in a batch?** So pending changes are synchronized before the context drops tracking state.
7. **Does `merge(detached)` make the argument object managed again?** No; the returned instance is managed.
8. **Does `clear()` close the EntityManager?** No. You can still use `em.find` and create other transactions per the EM's proper lifecycle.
9. **Does `detach` delete relationships in the database?** No. It is not an operation altering FKs or performing DELETE.
10. **After clear, does calling find with the same ID auto-update the old object?** No. The old object stays detached; find returns another managed instance.
11. **Does clear clear the second-level cache?** No; its scope is the current persistence context.
12. **Can clear be used instead of rollback to cancel flushed SQL?** No. Only transaction rollback cancels transactional changes.
13. **Why can a lazy association error after detach?** Because unloaded data is no longer attached to a context eligible to initialize it.
14. **When using Spring, why is calling clear in a helper dangerous?** It can detach other entities currently managed within the same transaction.

**Takeaway:** **`detach(entity)` detaches one entity from the persistence context (and related entities when appropriate cascades are configured); `clear()` detaches all currently managed entities.** Neither deletes data, rolls back, nor commits. After detaching, changes on old objects are no longer dirty-checked. If pending changes must be kept, **`flush` before detaching/clearing**, then commit the transaction when successful; if detached data needs further updates, use a **managed instance** via `find` or the return value of `merge`.
