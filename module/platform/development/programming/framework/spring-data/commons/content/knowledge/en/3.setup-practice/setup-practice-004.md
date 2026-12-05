# Execute the Save–Read–Update–Delete Cycle

## Practice Objective

A repository is truly useful only when you can observe an object passing through its full lifecycle: saved, read back, updated, and deleted from the data store. This practice lesson belongs to the **Setup Practice** chapter of the SPRING_DATA_COMMONS module, using the methods of `CrudRepository` to carry out that cycle.

Spring Data Commons provides the shared CRUD contract. To run the example, this lesson chooses **Spring Data JPA and in-memory H2** as the execution technology. The JPA annotations, ID generation, and transactions in the example belong to this specific integration; they are not universal rules across all Spring Data stores.

After this lesson, you will be able to:

- Declare a repository with the right domain type and identifier type.
- Use `save`, `findById`, and `deleteById` in a verifiable sequence of operations.
- Distinguish an in-memory Java object from data read back from the data store.
- Explain why you must use the return value of `save`.
- Identify JPA-dependent parts when applying the same CRUD contract to another data store.

## 1. Expected Outcome

We manage a study task with three business and identity properties:

| Property | Type in Example | Meaning |
| --- | --- | --- |
| `id` | `Long` | Identifier generated when saving a new object. |
| `title` | `String` | Content of the study task. |
| `completed` | `boolean` | Whether the task has been completed. |

The practice cycle uses exactly one object:

~~~text
Create new object
    -> save, receive ID
    -> read by ID
    -> update title and status
    -> save changes
    -> read back to verify
    -> delete by ID
    -> read back, confirm data is gone
~~~

A successful run must demonstrate:

1. The new object receives an ID after saving.
2. Reading by ID returns the exact data saved.
3. Reading after update reflects the new data and preserves the same ID.
4. Reading after deletion returns `Optional.empty()`.

Do not use re-printing a newly mutated Java variable as proof for the update step. Proof must come from the subsequent read call.

## 2. Prepare a Standalone Practice Application

### 2.1. Required Components

Prepare a Spring Boot project with compatible Spring Boot, Spring Data, and Java versions, containing these dependencies:

- Spring Data JPA.
- H2 Database.

The example below uses the `jakarta.persistence` namespace. The project must use the corresponding JPA line; do not mix `jakarta.persistence` imports with an older JPA configuration using `javax.persistence`.

If the Maven project already has an appropriate parent or dependency-management BOM, the required dependencies look like:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

The snippet above is the project's dependencies block, not a complete POM. When running with Maven, the project also needs an appropriate Spring Boot plugin configuration. Let dependency management supply versions; do not manually add a separate Commons version just to do this CRUD exercise.

No Web starter is needed for this lesson. We use `ApplicationRunner` to run one practice cycle right after the application starts.

### 2.2. Source Code Structure

~~~text
src/main/java/com/example/commonspractice/
    CommonsPracticeApplication.java
    domain/
        StudyTask.java
    repository/
        StudyTaskRepository.java

src/main/resources/
    application.yml
~~~

The application class sits in the parent package `com.example.commonspractice`. Under standard Boot configuration, the subpackages containing entities and repositories fall within the default discovery scope.

The paths in this section represent the structure of the practice project the learner creates. Each `public` class below goes into a Java file with the matching name.

### 2.3. In-Memory H2 Configuration

Contents of `application.yml`:

~~~yaml
spring:
  main:
    web-application-type: none

  datasource:
    url: jdbc:h2:mem:commons_practice;DB_CLOSE_DELAY=-1
    username: sa
    password: ""

  jpa:
    hibernate:
      ddl-auto: create-drop
    show-sql: true
    properties:
      hibernate:
        format_sql: true
~~~

This configuration sets up an in-memory H2 database for the practice exercise:

- `web-application-type: none` runs the application in console mode.
- `ddl-auto: create-drop` tells Hibernate to create the schema on startup and drop it when closing the context.
- `show-sql` and `format_sql` help inspect SQL statements.
- `DB_CLOSE_DELAY=-1` keeps the in-memory database alive when the last connection closes, until the JVM exits, unless another close or cleanup operation occurs.

Because the example actively creates and drops the schema, use this configuration with an isolated practice database. Data here is not designed to persist across JVM runs.

## 3. Declare the Domain Object

File `domain/StudyTask.java`:

~~~java
package com.example.commonspractice.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "study_task")
public class StudyTask {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean completed;

    protected StudyTask() {
    }

    public StudyTask(String title) {
        rename(title);
        this.completed = false;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public boolean isCompleted() {
        return completed;
    }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException(
                "Task title must not be blank"
            );
        }
        this.title = newTitle;
    }

    public void markCompleted() {
        this.completed = true;
    }
}
~~~

Points to understand:

- `@Entity` and `@Table` describe the JPA mapping.
- `@Id` designates the identifier property; `@GeneratedValue` selects the ID generation mechanism in this JPA/H2 example.
- The no-argument constructor is `protected` for JPA.
- A new object has `null` for its ID; business code does not assign an ID manually.
- `rename` and `markCompleted` express behavior that mutates the object.
- There is no setter for ID, helping prevent accidental identifier modification on update.

`@Column(nullable = false)` and the check inside `rename` play different roles. The Java check rejects empty or whitespace-only titles passing through this method; a non-null column constraint alone does not enforce that full rule.

In the example, annotations are placed on fields, so JPA uses field access. You do not need to add setters just so JPA can map these properties.

## 4. Declare the Repository Using the Commons Contract

File `repository/StudyTaskRepository.java`:

~~~java
package com.example.commonspractice.repository;

import com.example.commonspractice.domain.StudyTask;
import org.springframework.data.repository.CrudRepository;

public interface StudyTaskRepository
        extends CrudRepository<StudyTask, Long> {
}
~~~

`CrudRepository` is provided by Spring Data Commons. The two type parameters mean:

- `StudyTask` is the managed domain type.
- `Long` is the ID type, which must match the entity's `id` property.

The repository does not need a manual implementation for these inherited CRUD methods. With the application's JPA dependencies and configuration, the Spring Data JPA module provides repository creation and executes operations against the data store.

This lesson uses only the shared contract, so there is no need to switch to `JpaRepository` for extra methods like `flush`. In another JPA application, `JpaRepository` can still be an appropriate choice if JPA-specific capabilities are needed.

Relevant methods:

| Method | Purpose in the Practice Cycle |
| --- | --- |
| `save(entity)` | Saves a new object or persists updated state via the module's mechanism. |
| `findById(id)` | Finds one object, representing presence or absence with `Optional`. |
| `deleteById(id)` | Requests deletion of the object by ID. |

Declaring only the shared interface is not enough to access every type of database. The JPA starter, entity mapping, datasource, and repository registration scope are what make that contract work in this application.

## 5. Run the Full Cycle with ApplicationRunner

File `CommonsPracticeApplication.java`:

~~~java
package com.example.commonspractice;

import com.example.commonspractice.domain.StudyTask;
import com.example.commonspractice.repository.StudyTaskRepository;
import java.util.Objects;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class CommonsPracticeApplication {

    public static void main(String[] args) {
        SpringApplication.run(
            CommonsPracticeApplication.class,
            args
        ).close();
    }

    @Bean
    ApplicationRunner crudCycle(StudyTaskRepository repository) {
        return args -> {
            String originalTitle = "Review Repository";
            String updatedTitle = "Practiced CRUD with Repository";

            // 1. Save a new object.
            StudyTask draft = new StudyTask(originalTitle);
            require(
                draft.getId() == null,
                "New object must not have an application-assigned ID"
            );

            StudyTask saved = repository.save(draft);
            Long id = Objects.requireNonNull(
                saved.getId(),
                "Must receive an ID after saving"
            );
            printState("[1] SAVE", saved);

            // 2. Read the object back by the received ID.
            StudyTask loaded = repository.findById(id)
                .orElseThrow(() -> new IllegalStateException(
                    "Task not found after saving: " + id
                ));

            require(
                originalTitle.equals(loaded.getTitle()),
                "Read-back title must match saved data"
            );
            require(
                !loaded.isCompleted(),
                "New task must not be completed yet"
            );
            printState("[2] READ", loaded);

            // 3. Modify the loaded object and save changes.
            loaded.rename(updatedTitle);
            loaded.markCompleted();

            StudyTask updated = repository.save(loaded);
            require(
                id.equals(updated.getId()),
                "Update must not change ID"
            );
            printState("[3] UPDATE", updated);

            // 4. Read back to verify data after update.
            StudyTask reloaded = repository.findById(id)
                .orElseThrow(() -> new IllegalStateException(
                    "Task not found after update: " + id
                ));

            require(
                updatedTitle.equals(reloaded.getTitle()),
                "Read-back data must have the new title"
            );
            require(
                reloaded.isCompleted(),
                "Read-back data must have completed status"
            );
            printState("[4] READ_BACK", reloaded);

            // 5. Delete the exact object created by this cycle.
            repository.deleteById(id);

            boolean presentAfterDelete =
                repository.findById(id).isPresent();

            require(
                !presentAfterDelete,
                "Task must not be found after deletion"
            );

            System.out.printf(
                "[5] DELETE: id=%d, present=%s%n",
                id,
                presentAfterDelete
            );
            System.out.println("CRUD_CYCLE=PASS");
        };
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    private static void printState(String step, StudyTask task) {
        System.out.printf(
            "%s: id=%d, title=%s, completed=%s%n",
            step,
            task.getId(),
            task.getTitle(),
            task.isCompleted()
        );
    }
}
~~~

`ApplicationRunner` is invoked by Spring Boot after the context initializes. The `StudyTaskRepository` dependency is injected into the bean, allowing the runner to execute the data cycle as soon as the application is ready.

In this console application, `SpringApplication.run(...)` executes the runner before returning. Then `close()` closes the context to finish the example and clean up associated resources.

The `require` method throws an exception if a check fails, rather than relying on Java's `assert` keyword, which might not be enabled during a normal run. The line `CRUD_CYCLE=PASS` appears only after all verification steps succeed.

## 6. Run and Read the Results

If the project has the Maven wrapper and the proper Spring Boot plugin, you can run from the practice project's root directory:

~~~powershell
.\mvnw.cmd spring-boot:run
~~~

Or run the `main` method from your IDE with the project's JDK and classpath.

Part of the expected output looks like:

~~~text
[1] SAVE: id=1, title=Review Repository, completed=false
[2] READ: id=1, title=Review Repository, completed=false
[3] UPDATE: id=1, title=Practiced CRUD with Repository, completed=true
[4] READ_BACK: id=1, title=Practiced CRUD with Repository, completed=true
[5] DELETE: id=1, present=false
CRUD_CYCLE=PASS
~~~

An ID of 1 is only an illustrative value. Do not write verification checks that depend on the ID being 1 or sequential, since ID generation depends on configuration and data store state.

SQL logs may appear interleaved with application logs. Do not use exact SQL statement counts or formatting as the sole criterion: the provider may execute additional statements to load entities, inspect state, or process deletions.

The criterion for this lesson is whether the data observed through the repository is accurate at each milestone.

## 7. Step-by-Step Analysis

### 7.1. Save: Always Use the Return Value of `save`

~~~java
StudyTask saved = repository.save(draft);
Long id = saved.getId();
~~~

`save` returns the saved object per the repository contract. Callers should continue working with the return value, especially when needing the ID, version, or values updated during persistence.

Do not assume:

~~~java
saved == draft
~~~

is always true in every scenario and across every module.

With JPA, new objects and objects that already have an identifier can follow different paths such as persist and merge. The object returned from merge may differ from the input instance. Commons does not require every data store to implement those mechanisms identically.

A non-null ID gives us a key to read back, yet by itself it is not general proof that data has committed under every transaction design. This lesson verifies further with a read call after saving and uses the transaction setup explained later.

### 7.2. Read: Handle Missing Results Explicitly

~~~java
StudyTask loaded = repository.findById(id)
    .orElseThrow(() -> new IllegalStateException(
        "Task not found: " + id
    ));
~~~

`findById` returns `Optional<StudyTask>`:

- Data exists: `Optional` holds the object.
- No data exists: `Optional.empty()`.
- Data access error: may throw an exception; must not be interpreted as a normal absent result.

In this practice lesson, not finding the record immediately after saving is a failure condition, so `orElseThrow` is used. In real business flows, a non-existent object can be a normal case and requires handling appropriate to application requirements.

Do not pass `null` as an ID, and do not call `Optional.get()` without clearly defining how to handle the empty case.

### 7.3. Update: Find by ID, Modify Properties, Then Save

~~~java
loaded.rename(updatedTitle);
loaded.markCompleted();

StudyTask updated = repository.save(loaded);
~~~

We update the exact object fetched by ID to keep the intent clear: changing the state of an existing task.

Do not construct a completely new `StudyTask`, call `save`, and expect it to automatically locate the old object by title. In this example, a new object with a `null` ID is treated as a new entity under the default detection mechanism matching the current mapping.

Likewise, do not assume that manually setting an arbitrary ID turns every save operation into a safe update. New-entity detection, ID handling, and version checks depend on the module and domain configuration.

After saving, the next read confirms two independent things:

- It is still the object with the same identifier.
- Both stored title and completion status reflect the new values.

### 7.4. Delete: Use the Received ID, Then Read Back

~~~java
repository.deleteById(id);

boolean stillPresent = repository.findById(id).isPresent();
~~~

The practice exercise deletes only the ID created by this cycle itself. There is no need to call `deleteAll()` or delete other data to reach the goal.

`deleteById` does not return an object proving deletion succeeded. Therefore, verifying with a subsequent lookup is more valuable than merely observing that the method did not throw an exception.

Do not treat an expectation like "deleting a non-existent ID must always throw an exception" as a universal criterion across all Spring Data versions or modules. The practice cycle starts from an object that was explicitly created and read back.

## 8. Understand Transactions to Avoid Wrong Conclusions

### 8.1. Why Does the Runner Not Have an Enclosing Transaction?

The runner bean in the example is not wrapped in an overarching transaction covering the entire CRUD cycle. Under Spring Data JPA's default configuration for the inherited CRUD methods used here:

- A save call runs in a corresponding write transaction.
- A read call runs in a corresponding read transaction.
- A delete call runs in a corresponding write transaction.

Without an enclosing transaction, each call finishes its transaction scope before the next step is invoked. With this console application and default configuration, the fetched entity is also not kept inside a single persistence context across the entire runner.

This arrangement helps newcomers observe each operation individually. It does not mean real business logic should always split every repository method into a separate transaction.

If a business operation requires all changes to succeed together or roll back together, the transaction boundary usually must wrap the entire operation, using the capabilities of the chosen storage technology.

### 8.2. Reading Back in the Same Persistence Context Can Mislead

If you place the entire cycle inside a single JPA transaction, a subsequent `findById` call may return the managed entity from the persistence context. Seeing the new title then does not necessarily prove an independent read round-trip from the database took place.

JPA also has dirty checking: a managed entity can have its changes persisted when the transaction completes without calling `save` again. However, that is JPA behavior while the entity remains managed, not a universal rule of `CrudRepository`.

In this lesson, we explicitly call `save` after modifying and read back in the next step to demonstrate the full CRUD cycle without relying on an enclosing persistence context.

### 8.3. Flush and Commit Have Different Meanings

- **Flush** synchronizes pending changes in the persistence context down to the database.
- **Commit** completes the transaction successfully.
- A change that has been flushed can still be rolled back before the transaction ends.

`CrudRepository` does not offer a "save always flushes and commits immediately" rule across all data stores. If the repository call participates in a larger transaction, committing still depends on that enclosing transaction.

You do not need `saveAndFlush` to complete this lesson. When a real application needs explicit flush control, that is the time to evaluate JPA-module-specific capabilities.

## 9. Common Errors When Running This Lesson

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cannot inject `StudyTaskRepository`. | Missing JPA module, repository outside scan scope, or misconfiguration. | Check dependencies, the application's parent package, and repository package. |
| Entity is not managed by JPA. | Missing `@Entity`, entity package outside discovery scope, or mixed JPA namespaces. | Verify imports and entity package location. |
| Error saying no suitable constructor found. | Missing no-arg constructor for JPA. | Keep the `protected StudyTask()` constructor. |
| ID is not generated as expected. | ID mapping, schema, or database capability mismatch. | Check `@Id`, `@GeneratedValue`, and datasource settings. |
| Mutated Java variable but read-back still shows old data. | Changes were not saved in the active model or read occurred against the wrong environment. | Check `save` calls, transactions, and datasource. |
| An extra row appears after update. | Created a new entity without an ID instead of updating the fetched entity. | Preserve the ID from the save result and update that object. |
| Restarting the app loses previous data. | In-memory H2 and schema created/dropped per lesson config. | Distinguish JVM lifecycle from read-back within the same run. |
| `CRUD_CYCLE=PASS` line does not appear. | A verification step or initialization failed. | Read the first relevant exception cause rather than only the last log line. |

Interpret results in the proper context. Not finding data after shutting down the application does not prove the earlier save failed; this is an in-memory practice environment and the example explicitly closes the context.

## 10. What Belongs to Commons and What Belongs to JPA/H2?

| Component in Lesson | Role |
| --- | --- |
| `CrudRepository<StudyTask, Long>` | Shared CRUD contract from Spring Data Commons. |
| `save`, `findById`, `deleteById` | Operations expressed through the repository contract. |
| `Optional` | Java type used to represent presence or absence in the find-by-ID contract. |
| `@Entity`, `@Table`, `@GeneratedValue` | Mapping and ID generation according to JPA. |
| Repository proxy and JPA access implementation | Integrated by the Spring Data JPA module on top of shared infrastructure. |
| H2 and observed SQL statements | Data store and execution mechanism of the example. |
| Persistence context, dirty checking, and flush | JPA-specific concepts concerning how data is managed. |
| `ApplicationRunner` and application lifecycle | Spring Boot's mechanism for running the example. |

If you port this lesson to another Spring Data module that supports corresponding repositories, you can still keep the save–read–update–delete mindset. However, you must re-evaluate ID types, mapping, new-entity detection, update mechanics, transactions, and read-after-write consistency.

Do not assume that using the same `save` name produces the same statements, the same partial-update semantics, or the same timing for when data becomes visible elsewhere.

## 11. Reinforcement Exercises

### Exercise 1: Change Business Values

Change the initial title and updated title. Run the practice cycle again and compare:

- The first read line must show the initial title.
- The post-update read line must show the new title.
- The ID must remain unchanged throughout the cycle.
- After deletion, looking up by ID must yield no result.

Do not hardcode the ID to a fixed number just to make checks pass.

### Exercise 2: Observe the Difference Between Memory and Data Store

In a variant of the runner, after reading the entity, call only `rename` and temporarily omit the update `save` call. Keep the runner without an enclosing transaction as in the example.

Read back by ID and compare the retrieved data with the mutated Java variable. With this lesson's standard JPA setup, changes to an object detached from the persistence context do not automatically become a persisted update.

Restore the `save` call after observing. If you add an enclosing transaction, behavior may differ due to dirty checking; that is precisely why experimental conditions must be described clearly.

### Exercise 3: Handle an Object That No Longer Exists

After deletion, design a way to report "task not found" from `Optional.empty()` without calling `Optional.get()` directly.

Clearly distinguish a missing-data situation from a connection error or query error. Those two cases must be represented and handled differently in an application.

## 12. Self-Verification Criteria

| Verification Milestone | What to Observe |
| --- | --- |
| Before saving | New object has no ID and is not completed. |
| After saving | Use the object returned by `save`, obtaining an ID to continue. |
| After reading | Retrieve the exact initial title using the received ID. |
| After modifying and saving | Identifier stays the same; new data is sent through the repository. |
| After reading back | Title and completion status reflect the updated values. |
| After deleting | `findById` returns an empty result for the practice cycle's ID. |

When these milestones pass, you have observed a full CRUD cycle through the Spring Data Commons contract on a concrete storage technology. From that foundation, lessons on derived queries, pagination, projections, and auditing can add search or metadata management while building on the repository model you practiced.