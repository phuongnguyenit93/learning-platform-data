# Reproducing the Difference Between persist and merge with Detached Entities in JPA

In the Java Persistence API (JPA), both **EntityManager.persist()** and **EntityManager.merge()** are involved in putting object data into the database. However, they handle **new objects**, **managed objects**, and **detached objects** (entities detached from the persistence context) differently. This difference becomes very clear when an entity is read in one transaction, leaves that transaction, is modified, and is then passed into another EntityManager.

This hands-on lab uses Java, Jakarta Persistence, Hibernate ORM, and H2 to observe actual behavior. The entire experiment runs against an in-memory database; neither Spring nor a separate database server is required. The goal is to distinguish an **entity instance** in memory from a **row** in the database, understand the copy returned by merge, and see why updating detached entities must be handled carefully.

## 1. The Four Important States of an Entity

A JPA entity can go through the following states:

| State | Meaning | Managed by EntityManager? | Common Operations |
| --- | --- | --- | --- |
| **New / transient** | Newly created Java object, not yet attached to a persistence context | No | Create via constructor; call persist to save as new |
| **Managed / persistent** | Object currently tracked by a persistence context | Yes | find, persist, merge returns a managed instance |
| **Detached** | Previously managed, now outside any persistence context | No | After close, clear, or detach |
| **Removed** | Marked for deletion in the current persistence context | Has removed state | remove; SQL DELETE is typically executed on flush |

Minimal diagram:

~~~text
new Student("Lan")
      |
      | persist(s)
      v
   MANAGED --------------------------+
      |                              |
      | close / clear / detach       | transaction commit / flush
      v                              | (synchronized with database)
   DETACHED                          |
      |                              |
      | merge(detached)              |
      v                              |
   MANAGED COPY ---------------------+

Note: merge does not turn the detached object itself into managed.
~~~

The **Persistence context** is the set of entities tracked by an EntityManager, along with identity guarantees by primary key and dirty checking. One database row can correspond to multiple Java objects across different EntityManagers. A detached object still retains its ID and data from the previous load, but changes made to it are **not automatically** saved to the database.

## 2. How Do persist and merge Differ?

| Scenario | persist(entity) | merge(entity) |
| --- | --- | --- |
| **New** entity | Makes **the passed-in instance itself** managed; schedules INSERT | Creates or retrieves a managed instance and **copies state** from the passed-in instance; returns that managed instance |
| **Managed** entity | No need to create another instance; typically no new operation on the entity itself | Returns the corresponding managed instance; state remains managed by the persistence context |
| **Detached** entity | Not meant for reattaching: may throw **EntityExistsException** or a persistence error at call/flush/commit time | Copies the detached state into the corresponding managed instance and **returns the managed instance** |
| Reference after the call | For a new entity, continue using the same managed object | Must use the **return value** to continue working within the transaction |
| SQL | INSERT upon synchronization; may occur early to obtain the ID | May SELECT to load the entity; UPDATE/INSERT depending on state and row, on flush/commit |

JPA does not require all providers to throw the exact same exception class at the exact same time for **persist(detached)**. How many SELECT/INSERT/UPDATE statements occur and precisely when they execute also depend on the provider, ID generation strategy, flush mode, and caching. The experiment verifies **guaranteed behavior** rather than relying on a fixed SQL order.

## 3. Setting Up the Standalone Project

Requirements: **JDK 17+**, Maven, and a terminal. Create the following structure:

~~~text
jpa-detached-lab/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       ├── Student.java
        │       └── DetachedLab.java
        └── resources/
            └── META-INF/
                └── persistence.xml
~~~

### 3.1. pom.xml

This example uses Hibernate ORM 6.x with Jakarta Persistence and H2. Versions are pinned so the lab configuration is reproducible; when applying to an existing project, choose version combinations compatible with your project's platform.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>jpa-detached-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.3.Final</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
            <scope>runtime</scope>
        </dependency>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
            <version>2.0.16</version>
            <scope>runtime</scope>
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
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 3.2. persistence.xml

Place this file at **src/main/resources/META-INF/persistence.xml**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="detachedLab" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.Student</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver" value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:detached_lab;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <property name="hibernate.hbm2ddl.auto" value="create-drop"/>
            <property name="hibernate.show_sql" value="true"/>
            <property name="hibernate.format_sql" value="true"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

**RESOURCE_LOCAL** allows manual EntityTransaction management, suitable for a Java program running outside Spring. **create-drop** creates and drops the schema for practice purposes; never use this value on a production database containing data you need to keep.

### 3.3. Entity Used for the Lab

**src/main/java/demo/Student.java**:

~~~java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "students")
public class Student {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Version
    private long version;

    protected Student() {
        // No-arg constructor for JPA.
    }

    public Student(String displayName) {
        rename(displayName);
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public long getVersion() {
        return version;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.displayName = newName;
    }
}
~~~

In this example, **id** is generated by the database; **@Version** provides optimistic locking to detect concurrent updates. Avoid writing a public setter for ID just to test merge: manually assigning an ID can cause JPA/Hibernate to misclassify the entity's state and obscure the exact phenomenon you want to observe.

## 4. Complete Lab Program

Place the following content in **src/main/java/demo/DetachedLab.java**:

~~~java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class DetachedLab {
    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("detachedLab");
        try {
            // Step 1: persist a NEW object in the first EntityManager.
            Student detached = createAndDetach(emf);
            Long id = detached.getId();

            // Step 2: modify the object after the EntityManager has closed.
            detached.rename("Lan - edited offline");
            System.out.println("B2. Java detached = " + detached.getDisplayName());
            System.out.println("B2. DB before merge = " + readName(emf, id));

            // Step 3: attempt to persist the detached entity again.
            tryPersistDetached(emf, detached);
            System.out.println("B3. DB after persist attempt = " + readName(emf, id));

            // Step 4: merge, inspect identity, and continue modifying the managed copy.
            mergeAndInspect(emf, detached);
            System.out.println("B4. Java detached = " + detached.getDisplayName());
            System.out.println("B4. DB after merge = " + readName(emf, id));
        } finally {
            emf.close();
        }
    }

    private static Student createAndDetach(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();
        try {
            em.getTransaction().begin();

            Student student = new Student("Lan");
            System.out.println("B1. Managed before persist = " + em.contains(student));
            em.persist(student);
            System.out.println("B1. Managed after persist = " + em.contains(student));

            em.getTransaction().commit();
            System.out.println("B1. New row ID = " + student.getId());
            return student;
        } catch (RuntimeException ex) {
            rollbackIfActive(em);
            throw ex;
        } finally {
            em.close(); // student becomes detached after close().
        }
    }

    private static String readName(EntityManagerFactory emf, Long id) {
        EntityManager em = emf.createEntityManager();
        try {
            Student found = em.find(Student.class, id);
            return found == null ? "(not found)" : found.getDisplayName();
        } finally {
            em.close();
        }
    }

    private static void tryPersistDetached(EntityManagerFactory emf,
                                           Student detached) {
        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            tx.begin();
            System.out.println("B3. Already managed? " + em.contains(detached));

            em.persist(detached);
            em.flush(); // force error detection if the provider defers it.

            // If the provider does not report an error here, still roll back the experiment.
            System.out.println("B3. Provider accepted persist(detached): inspect behavior");
            tx.rollback();
        } catch (RuntimeException ex) {
            rollbackIfActive(em); // after a persistence error, do not commit the transaction.
            System.out.println("B3. persist(detached) failed: "
                    + ex.getClass().getSimpleName());
        } finally {
            em.close();
        }
    }

    private static void mergeAndInspect(EntityManagerFactory emf,
                                        Student detached) {
        EntityManager em = emf.createEntityManager();
        try {
            em.getTransaction().begin();
            System.out.println("B4. Detached managed before merge = "
                    + em.contains(detached));

            Student managed = em.merge(detached);

            System.out.println("B4. detached == managed = "
                    + (detached == managed));
            System.out.println("B4. detached is managed = "
                    + em.contains(detached));
            System.out.println("B4. returned object is managed = "
                    + em.contains(managed));
            System.out.println("B4. merged name initially = "
                    + managed.getDisplayName());

            // Modify only detached after merge: this change is NOT tracked.
            detached.rename("Lan - change on detached after merge");
            // Modify the object returned by merge: this change IS tracked.
            managed.rename("Lan - saved through managed copy");

            em.getTransaction().commit();
        } catch (RuntimeException ex) {
            rollbackIfActive(em);
            throw ex;
        } finally {
            em.close();
        }
    }

    private static void rollbackIfActive(EntityManager em) {
        EntityTransaction tx = em.getTransaction();
        if (tx.isActive()) {
            tx.rollback();
        }
    }
}
~~~

Transactions are isolated so that a failed **persist(detached)** attempt does not corrupt the subsequent **merge()** step. After each use, the EntityManager is closed in **finally**.

## 5. Running the Lab and Observing Results

In the directory containing pom.xml, run:

~~~bash
mvn -q compile exec:java -Dexec.mainClass=demo.DetachedLab
~~~

The relevant output lines from the program typically look like this:

~~~text
B1. Managed before persist = false
B1. Managed after persist = true
B1. New row ID = 1
B2. Java detached = Lan - edited offline
B2. DB before merge = Lan
B3. Already managed? false
B3. persist(detached) failed: ...
B3. DB after persist attempt = Lan
B4. Detached managed before merge = false
B4. detached == managed = false
B4. detached is managed = false
B4. returned object is managed = true
B4. merged name initially = Lan - edited offline
B4. Java detached = Lan - change on detached after merge
B4. DB after merge = Lan - saved through managed copy
~~~

The **...** on the error line is intentional: the message and exception class may vary by provider. Logs will also interleave SQL statements or Hibernate startup messages. The ID in your run may differ from **1** if the environment is configured differently.

### Step-by-Step Explanation

**Step 1 — persist a new object.** The constructor creates an unmanaged Student. After calling **persist(student)**, **em.contains(student)** is true: that exact object is attached to the persistence context. Hibernate uses an SQL INSERT to create the row, which may execute immediately at persist time because the **IDENTITY** strategy needs to retrieve the generated ID. Committing ensures the transaction completes, and closing makes the object detached.

**Step 2 — modify the detached entity.** Calling **detached.rename(...)** only changes the Java state of the object. No persistence context is tracking this change, so querying from a new EntityManager still sees the name **Lan**. Having an ID does not mean being managed.

**Step 3 — try persisting the detached object again.** This is not an API for reattaching entities. With Hibernate under this configuration, the operation typically fails with an error indicating a detached entity was passed to persist; JPA allows the error to be thrown either at call time or at flush/commit time. The failed transaction must roll back. Reading the database afterward confirms the attempt did not save the offline name.

**Step 4 — merge the detached object.** **em.merge(detached)** locates or creates the corresponding managed instance in the persistence context, copies the current state from detached into it, and returns the managed reference. **detached == managed** is false, **em.contains(detached)** remains false, while **em.contains(managed)** is true. Editing detached again **after merge** is not automatically synchronized. Editing the managed instance is detected by dirty checking; on commit, the database receives **Lan - saved through managed copy**.

Key takeaway: **merge returns a separate managed object; it does not turn the input object into managed**. Therefore, production code must use the object returned by merge whenever further edits are needed in the same transaction.

## 6. Predicting the SQL Impact

For this experiment, Hibernate may generate SQL logs similar to:

~~~sql
-- persist a new Student (may INSERT immediately when an ID is needed)
insert into students (display_name, version, id)
values (?, ?, default);

-- another EntityManager reads the row back
select id, display_name, version
from students
where id = ?;

-- merging detached usually needs to fetch the current row state
select id, display_name, version
from students
where id = ?;

-- update triggered by dirty checking at flush / commit
update students
set display_name = ?, version = ?
where id = ? and version = ?;
~~~

The SQL statements above **illustrate the type of operations**; exact column names, column lists, parameter ordering, and the actual number of SELECT statements may differ from real logs. **@Version** typically adds a version predicate to UPDATE to protect against concurrent updates. Do not use the exact illustrative SQL log output as the sole criterion for determining success.

A small experiment you can try right away: in **mergeAndInspect()**, remove the line **managed.rename("Lan - saved through managed copy")** and only modify **detached** after merge. In that case, the database will store **Lan - edited offline** (the state copied *at merge time*), not **Lan - change on detached after merge**.

## 7. Variation: Detaching Within the Same EntityManager

An object can become detached **without closing** the EntityManager. For example, inside an open transaction:

~~~java
Student student = em.find(Student.class, existingId);
System.out.println(em.contains(student)); // true

em.detach(student);
System.out.println(em.contains(student)); // false

student.rename("Offline change");          // not yet tracked by JPA
Student managedAgain = em.merge(student);
System.out.println(em.contains(student));    // false
System.out.println(em.contains(managedAgain)); // true
~~~

**em.detach(student)** detaches only the specified entity (along with cascade detach effects if configured in the mapping); **em.clear()** removes all managed entities from the persistence context; **em.close()** terminates the persistence context associated with that EntityManager. Distinguish **flush** (synchronizing SQL operations) from **commit** (confirming the transaction); flushing does not detach objects, and a transaction can still be rolled back after flushing.

Another variation: calling **em.find(Student.class, id)** before calling merge. When a managed instance for the same ID already exists in the persistence context, merge copies the detached state into that **existing managed instance**. An EntityManager maintains a single managed entity per identifier within a persistence context.

## 8. Common Misconceptions

### 8.1. merge Is Not a Direct UPDATE Statement

**merge()** is an operation on **entity state**, not a fixed SQL statement. JPA may need a SELECT to load the current row, copy attributes, track changes, and then UPDATE on flush. When merging an entity that has never been persisted, the provider may create a new managed copy and INSERT it. However, **do not treat merge as a general-purpose UPSERT**: for an entity with a provider-generated ID/version whose row has already been deleted, provider versions may detect stale state and raise an error instead of re-inserting.

### 8.2. Beware of Stale Values on Detached Entities

Suppose a client loads Student when its name is **Lan**, and someone else then updates it to **Lan Anh**. A stale request sending back the detached state **Lan** could overwrite the newer name if no concurrency control is in place. **@Version** helps detect conflicts via the old version value and raises **OptimisticLockException** or a wrapped exception, at merge/flush/commit time depending on the provider.

Do not arbitrarily disable versioning or swallow stale state errors just "to make merge always succeed". The application should return a conflict notice or ask the user to reload the data.

### 8.3. Cascade PERSIST and MERGE Are Different

In a Parent–Child relationship, **CascadeType.PERSIST** propagates persist to associated entities; **CascadeType.MERGE** propagates merge. **CascadeType.ALL** includes both (and other operations), so use it only when it truly matches the lifecycle ownership of the relationship. Passing a large detached graph into merge can copy many unintended branches or overwrite data with stale state.

In particular, never automatically merge a whole Entity built directly from client JSON when the client is not authorized to modify every field or relationship.

### 8.4. Should You Call save() in Spring Data JPA?

In Spring Data JPA, **JpaRepository.save()** typically chooses **persist** for entities determined to be new, while non-new entities typically go through **merge**. How "new" is determined depends on ID metadata, **@Version**, **Persistable.isNew()**, and repository configuration. Therefore, never assume save() always returns the exact same object or that a non-null ID guarantees a row already exists.

For domain updates, writing them explicitly is usually easier to control:

~~~java
@Transactional
public void renameStudent(Long id, String name) {
    Student managed = repository.findById(id)
        .orElseThrow(() -> new IllegalArgumentException("Student not found"));
    managed.rename(name);
    // Dirty checking writes the change at flush/commit.
}
~~~

Inside a write transaction, if an entity is already managed, calling save is **not required** for JPA dirty checking to work. Loading the current entity and invoking domain behavior also prevents overwriting attributes that the request is not allowed to modify.

## 9. Self-Guided Exercises

1. **Modify detached before merge and after merge:** run the exact example, record both database values, and explain why they differ.
2. **Remove the managed.rename line:** predict the final value and explain at what point merge copied the state.
3. **Use em.detach() instead of close():** perform this within a single EntityManager and compare em.contains values before and after detach.
4. **Call merge twice:** observe the managed references returned in the same persistence context; check identity with the **==** operator and em.contains().
5. **Test a stale version:** open two EntityManagers, have each read the Student with the same version; commit a change in the first one, then try committing a change in the second. Observe the optimistic locking error and roll back the failed transaction.
6. **Change GenerationType:** compare SQL and ID assignment timing between IDENTITY and SEQUENCE on a database supporting sequences. Confirm that changing the ID generation strategy **does not change** the fundamental rules between persist and merge.

When verifying results, inspect **the Java instance**, **em.contains()**, **ID/version**, **generated SQL**, and **the value re-read via a fresh EntityManager** together. Relying on a single SQL line or one in-memory value alone can easily lead to wrong conclusions.

## 10. Practical Conclusion

**persist()** is intended for new entities and makes **the passed-in object itself** managed. **merge()** is useful when you need to copy the state of a detached entity into a persistence context, but **the original object remains detached**; only the returned managed instance continues to be tracked by JPA. Modifying the detached object after merge does not automatically result in an UPDATE.

In production applications, prefer loading the existing entity inside a transaction, validating business rules, and mutating the managed entity; use merge deliberately when detached data is part of the design. Combining **@Version**, restricting updatable fields, and handling transaction errors properly helps prevent lost updates when multiple users modify the same record concurrently.
