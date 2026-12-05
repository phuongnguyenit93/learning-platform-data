# Choose a Supported Store to Execute Shared API Examples

An interface such as `CrudRepository<Task, Long>` describes a data access contract, but does not yet answer where the data lives or who implements that contract. Spring Data Commons provides many shared abstractions for repositories, CRUD, queries, pagination, sorting, projections, metadata, and auditing. To run a real example, we need a Spring Data module for a specific data store along with an appropriate storage environment.

This practice lesson belongs to the **Setup Practice** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`). We will choose **Spring Data JPA and in-memory H2** to execute a set of shared APIs. This choice lets you start with Java, a single application process, and a database that requires no separate running service. It does not make JPA the only implementation of Commons, nor does it make H2's behavior the shared behavior of every database.

The expected outcome is a small application that can save, read, update, and delete learning tasks; search by status; and paginate and sort using Commons types. Parts that require store-specific configuration, such as JPA mapping, are kept explicit so that later you can distinguish shared knowledge from store-specific knowledge.

## 1. Distinguish Shared APIs, Store Modules, and Databases

The following three layers are often grouped together as "Spring Data," yet they have different responsibilities:

| Layer | Example in This Lesson | Responsibility |
| --- | --- | --- |
| Shared abstractions and infrastructure | `CrudRepository`, `PagingAndSortingRepository`, `Pageable`, `Page`, `Sort` | Describes contracts and supports repository infrastructure. |
| Store-specific module | Spring Data JPA | Connects the repository model with JPA's persistence mechanism. |
| Storage technology and environment | JPA provider, JDBC driver, and H2 | Performs database interaction and stores state. |

```mermaid
flowchart TD
    APP[Practice code] --> API[Spring Data Commons API]
    API --> JPA[Spring Data JPA and repository proxy]
    JPA --> PROVIDER[JPA provider]
    PROVIDER --> DRIVER[JDBC driver]
    DRIVER --> DB[(In-memory H2)]
    ENTITY[JPA entity and mapping] --> PROVIDER
```

The diagram provides a functional view to understand the execution path; it does not depict every internal framework class. Spring Boot can help configure many parts of this path when dependencies and configuration conditions match.

Two key takeaways:

- Adding `spring-data-commons` does not by itself create a database or a repository capable of storing data.
- Adding the H2 JDBC driver also does not by itself provide a Spring Data repository implementation. The driver helps connect to the database; the store module provides the appropriate access model.

A startup failure due to a missing entity mapping is not proof that `CrudRepository` does not work. It may mean another component along the execution path was not properly provided.

## 2. Choose a Store Based on Practice Goals

### 2.1. Questions to Answer First

Before adding dependencies, determine:

1. Does the example use a synchronous or reactive API?
2. Is a running external database or service needed?
3. Does the sample data fit a relational or document model?
4. Which capabilities need to be exercised right away: CRUD, derived queries, pagination, projections, or auditing?
5. Do you need to learn the abstractions first, or verify behavior specific to a particular technology?

In this lesson, the goal is to run synchronous APIs and observe results quickly. We do not yet need a data cluster, an HTTP API, or a complex relational model.

### 2.2. Compare Several Setup Approaches

| Approach | Typical Minimum Environment Needed | Points to Distinguish |
| --- | --- | --- |
| Spring Data JPA + H2 | Java application, JPA provider, and H2 | Requires JPA entity mapping; suitable for synchronous relational examples. |
| Spring Data JDBC + H2 | Java application, JDBC driver, and appropriate schema | Mapping and aggregate lifecycle differ from JPA; does not use Hibernate configuration to generate schema. |
| Spring Data MongoDB | Java application and a reachable MongoDB instance | Document mapping, connection configuration, and query capabilities follow the MongoDB module. |
| Spring Data R2DBC + appropriate driver | Reactive application and R2DBC connection | Uses reactive contracts and corresponding drivers; cannot be substituted with a standard JDBC driver. |

These are environment choices, not a table claiming every module supports the exact same set of queries. For each specific capability, check the support level of the module and version in use.

### 2.3. Why Does This Lesson Choose JPA and H2?

- Boot's JPA starter brings together the dependencies needed for the common JPA path.
- H2 runs in memory, allowing learners to start without installing a separate database server.
- Commons interfaces can be used directly in repositories of the JPA module.
- The model consists of only one simple entity, making CRUD and query results easy to observe.

In return, this practice lesson uses JPA mapping and exhibits JPA persistence behavior. Things like the persistence context, dirty checking, lazy loading, or provider-generated SQL are not universal guarantees across all Spring Data modules.

H2 also does not replace testing against the target database when an application depends on SQL syntax, data types, indexes, or transaction semantics specific to that database.

## 3. Lock Down the API Scope to Verify

We will create learning tasks, each having:

```text
LearningTask
├── id: Long, identifier assigned by the database
├── title: String, title
└── status: TaskStatus, TODO or DONE
```

The practice path uses:

| Need | Shared API |
| --- | --- |
| Save and update tasks | `CrudRepository.save` |
| Read by identifier | `CrudRepository.findById` and `Optional` |
| Check existence, count, and delete | `existsById`, `count`, `deleteById` |
| Find by property | Derived query `findByStatus` |
| Describe page request | `Pageable`, `PageRequest` |
| Receive content and total element count | `Page` |
| Describe ordering | `Sort` and `PagingAndSortingRepository` |

The repository will extend Commons interfaces rather than immediately requiring the store-specific `JpaRepository` extension interface. Spring Data JPA remains the executing module underneath. Choosing the interface does not make the store module disappear.

Projections, Query by Example, and auditing will be placed in the extension map at the end of the lesson. There is no need to put every capability into the initial setup just to prove the environment works.

## 4. Prepare the Practice Project

### 4.1. Choose a Compatible Set of Versions

You need a JDK and Maven tool supported by the chosen Spring Boot version. The sample below uses `jakarta.persistence` imports, so choose a Boot/JPA line that uses Jakarta Persistence accordingly; do not copy this mapping verbatim into an older project using `javax.persistence`.

In the sample POM, two placeholder values must be replaced:

| Placeholder | Replace With |
| --- | --- |
| `CONFIRMED_BOOT_VERSION` | The stable Boot version chosen for the project and learning environment. |
| `CONFIRMED_JAVA_VERSION` | The Java level compatible with the Boot version, JPA provider, and actual JDK. |

These are instructional placeholders, not valid versions for Maven to download. Do not pin separate versions for Commons or JPA in this Boot template; use the dependency set managed by Boot.

### 4.2. Example Structure

Create a standalone practice project with this structure:

```text
commons-store-lab/
├── pom.xml
└── src/main/
    ├── java/com/example/commonslab/
    │   ├── CommonsStoreLabApplication.java
    │   ├── TaskStatus.java
    │   ├── LearningTask.java
    │   ├── LearningTaskRepository.java
    │   └── LabScenario.java
    └── resources/
        └── application-commons-lab.yml
```

This is the structure the learner creates for the sample application. The code snippets in this lesson belong to the corresponding files of that project.

Place the application class in package `com.example.commonslab`, in the same package as or above the entities and repositories. This allows Boot's default component scanning to locate the components properly without adding separate scan configuration at the start.

### 4.3. Maven Dependencies

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>CONFIRMED_BOOT_VERSION</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>commons-store-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>CONFIRMED_JAVA_VERSION</java.version>
    </properties>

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

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

The two dependencies serve different roles:

- The JPA starter brings in the Spring Data JPA execution path and related dependencies, through which Commons is included via the dependency graph.
- H2 provides the database and JDBC driver for this environment. It is scoped to `runtime` because the sample Java code does not import H2 classes directly.

The example does not need the web starter because it runs via `CommandLineRunner` and exposes no HTTP endpoints. It is normal for the application not to open a web port in this case.

## 5. Configure the Practice Database Using a Dedicated Profile

Contents of `application-commons-lab.yml`:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:commonslab;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE
    driver-class-name: org.h2.Driver
    username: sa
    password: ""
  jpa:
    hibernate:
      ddl-auto: create-drop
```

This configuration is selected only when the `commons-lab` profile is active.

- `mem:commonslab` indicates an in-memory H2 database for the practice process, not a persistent data file.
- `DB_CLOSE_DELAY=-1` keeps the in-memory database alive when the last connection closes during the JVM's lifetime; it does not make data survive across subsequent JVM runs.
- `create-drop` tells Hibernate to create the schema for the run and drop it upon normal shutdown. The lesson uses this so each practice run starts with fresh data.

This configuration is intended for a practice database that can be recreated. When moving to a database containing data that must be preserved, you must choose an appropriate schema management policy instead of carrying `create-drop` over verbatim.

`ddl-auto` here belongs to the JPA/Hibernate path. If you switch to Spring Data JDBC, do not expect this configuration to create tables automatically; prepare the schema using a mechanism suited for JDBC projects.

## 6. Write the Minimal Model

### 6.1. Application Class

`CommonsStoreLabApplication.java`:

```java
package com.example.commonslab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CommonsStoreLabApplication {

    public static void main(String[] args) {
        SpringApplication.run(CommonsStoreLabApplication.class, args);
    }
}
```

### 6.2. Task Status

`TaskStatus.java`:

```java
package com.example.commonslab;

public enum TaskStatus {
    TODO,
    DONE
}
```

### 6.3. Entity and JPA Mapping

`LearningTask.java`:

```java
package com.example.commonslab;

import java.util.Objects;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "learning_tasks")
public class LearningTask {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private TaskStatus status;

    protected LearningTask() {
    }

    public LearningTask(String title, TaskStatus status) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.title = title.strip();
        this.status = Objects.requireNonNull(status, "status");
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public TaskStatus getStatus() {
        return status;
    }

    public void markDone() {
        status = TaskStatus.DONE;
    }
}
```

These details reflect decisions of the chosen model and mapping:

| Detail | Meaning |
| --- | --- |
| `Long id` | The repository's ID type must match; a new object can have a `null` ID. |
| `jakarta.persistence.Id` | JPA's ID annotation, not the shared ID annotation used by some other modules. |
| `@GeneratedValue` | Requests ID generation according to the chosen JPA mapping. |
| No-argument constructor | Supports how JPA instantiates entities. |
| `EnumType.STRING` | Stores the status name according to the enum mapping instead of relying on enum constant ordinal order. |
| `markDone()` | Simple domain behavior, separated from data write operations. |

Do not manually assign IDs to sample data. After saving, retrieve the ID from the object returned by `save`. This also avoids assuming IDs always start at a fixed value.

## 7. Declare the Repository Using Commons Interfaces

`LearningTaskRepository.java`:

```java
package com.example.commonslab;

import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

public interface LearningTaskRepository
        extends CrudRepository<LearningTask, Long>,
                PagingAndSortingRepository<LearningTask, Long> {

    List<LearningTask> findByStatus(TaskStatus status);

    Page<LearningTask> findByStatus(TaskStatus status, Pageable pageable);
}
```

There are four points to note:

1. The interface specifies the domain type `LearningTask` and the ID type `Long`.
2. `CrudRepository` exposes the CRUD operations needed for the example.
3. `PagingAndSortingRepository` exposes the corresponding pagination and sorting operations. Explicitly declaring both contracts avoids assuming the paging interface always includes CRUD across all version lines.
4. Both query methods are derived from the Java property `status`, not from the table name `learning_tasks`.

You do not need to write a `LearningTaskRepositoryImpl` class manually for these methods. The JPA module's repository infrastructure creates a proxy and wires the methods to the appropriate implementations.

Do not add `@Repository` to the interface as a workaround for missing dependencies, missing entities, or an incorrect scan scope. Those root causes must be resolved at their proper configuration layer.

## 8. Run a Scenario with Observable Results

`LabScenario.java`:

```java
package com.example.commonslab;

import java.util.List;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@Configuration(proxyBeanMethods = false)
@Profile("commons-lab")
public class LabScenario {

    @Bean
    CommandLineRunner runCommonsScenario(LearningTaskRepository tasks) {
        return args -> {
            LearningTask first = tasks.save(
                new LearningTask("Understand Repository", TaskStatus.TODO)
            );
            tasks.save(
                new LearningTask("Practice pagination", TaskStatus.TODO)
            );
            tasks.save(
                new LearningTask("Read JPA mapping", TaskStatus.DONE)
            );

            expect(first.getId() != null, "save must return an assigned ID");
            expect(tasks.count() == 3, "Expected three initial tasks");

            LearningTask loaded = tasks.findById(first.getId())
                .orElseThrow(() -> new IllegalStateException("Failed to reload ID"));
            expect(loaded.getStatus() == TaskStatus.TODO, "Incorrect initial status");

            loaded.markDone();
            LearningTask updated = tasks.save(loaded);
            LearningTask reloaded = tasks.findById(updated.getId())
                .orElseThrow(() -> new IllegalStateException("Task lost after update"));
            expect(reloaded.getStatus() == TaskStatus.DONE, "Update was not persisted");

            List<LearningTask> remainingTodo = tasks.findByStatus(TaskStatus.TODO);
            expect(remainingTodo.size() == 1, "Derived query must find one TODO");

            Page<LearningTask> donePage = tasks.findByStatus(
                TaskStatus.DONE,
                PageRequest.of(0, 1, Sort.by("id").ascending())
            );
            expect(donePage.getNumber() == 0, "Page index starts at zero");
            expect(donePage.getContent().size() == 1, "First page takes one element");
            expect(donePage.getTotalElements() == 2, "Expected two DONE tasks");
            expect(donePage.hasNext(), "There is still a next page");

            System.out.println("List ordered by ascending ID:");
            tasks.findAll(Sort.by("id").ascending()).forEach(task ->
                System.out.printf(
                    "%s | %s | %s%n",
                    task.getId(), task.getTitle(), task.getStatus()
                )
            );

            tasks.deleteById(updated.getId());
            expect(!tasks.existsById(updated.getId()), "Delete did not take effect");
            expect(tasks.count() == 2, "Two tasks should remain after deletion");

            System.out.println("COMMONS_STORE_LAB: PASS");
        };
    }

    private static void expect(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

This is a practice scenario with direct checks on expected outcomes. It assumes a fresh schema, no other process concurrently writing to the database, and only the dataset created inside this runner. Therefore, fixed count checks are meaningful for this sample environment, not as-is assertions for a database containing other pre-existing data.

The profile on the configuration class ensures the scenario only runs when `commons-lab` is enabled. Repository creation still depends on store configuration and component scanning, not solely on the runner.

### 8.1. Why Call `save` After Modifying?

The runner does not wrap the entire use case inside an outer transaction. It does not rely on the assumption that a fetched entity remains managed until the end of the flow. After `markDone`, the code calls `save` explicitly and reads back to observe the state in the store.

JPA has a mechanism for tracking changes inside a persistence context while an entity remains managed. That is a detail to learn separately when designing JPA transactions. Do not generalize that mechanism to every module that implements `CrudRepository`.

The scenario also uses the return value of `save`, because the contract does not require every implementation to always preserve the exact same instance passed in.

### 8.2. Why Sort by ID?

Rows in a database have no guaranteed default order merely because they were inserted sequentially. The example requests `Sort.by("id").ascending()` so that pagination results have a clear order for this dataset.

`id` is the name of the Java property on the entity. For other data types or properties, sorting capability must be supported by the module and database.

Do not assume that `findByStatus` returning a `List` without a sort has a fixed order. That query is used only to check the filter condition and element count.

## 9. Launch and Read the Results

After replacing the version placeholders, creating all example files, and preparing a compatible JDK/Maven setup, you can run from the practice project directory:

```shell
mvn spring-boot:run "-Dspring-boot.run.profiles=commons-lab"
```

If using the Maven Wrapper, replace the Maven command with the corresponding wrapper for your environment. The command above is an instruction to run the sample application; the success result must be observed in your own run.

Expected results:

1. Boot initializes JPA and the H2 datasource.
2. The repository is created, the entity mapping is valid, and the schema is prepared.
3. The runner completes the reads, writes, and queries.
4. The console prints the list of three tasks before deletion and the line `COMMONS_STORE_LAB: PASS`.
5. After the delete step, the count in the runner confirms two tasks remain.

Data state flow:

| Point in Time | TODO | DONE | Total |
| --- | ---: | ---: | ---: |
| After data creation | 2 | 1 | 3 |
| After completing first task | 1 | 2 | 3 |
| After deleting first task | 1 | 1 | 2 |

Specific ID values may vary; what to observe is that the ID is non-null, the right object is retrieved again, and ordering is explicitly requested.

The PASS line only confirms that the sample scenario completed in the configured store. It does not prove every Spring Data feature is supported, does not replace real application testing, and does not confirm equivalence with other databases.

## 10. Selectively Expand to Other Commons Capabilities

Once the basic CRUD path works, you can expand one capability at a time to see how a shared abstraction is executed by a specific module.

| Capability | Extension Direction in JPA Environment | What Not to Infer |
| --- | --- | --- |
| Projection | Add a read-only result shape with ID and title, then query as supported by the module. | A projection does not automatically become an aggregate or guarantee every query fetches only the desired columns. |
| Query by Example | Add `QueryByExampleExecutor<LearningTask>` and construct an appropriate `Example` and `ExampleMatcher`. | An example probe cannot express all complex query conditions; properties with unintended values can become filter criteria. |
| Auditing | Enable JPA auditing infrastructure and configure the required timestamp or actor information. | Simply adding one Commons annotation may not be enough to activate auditing completely. |
| Metadata | Observe the ID, properties, and repository signatures that infrastructure needs to build queries and mappings. | Shared metadata does not mean every module reads the same set of annotations. |
| Repository fragment | Compose custom behavior when declarative queries cannot express the logic appropriately. | Custom implementation code is not automatically portable across stores. |

Simple projection example in terms of contract:

```java
package com.example.commonslab;

public interface TaskTitleView {
    Long getId();
    String getTitle();
}
```

If implementing this extension in the practice project, add the following method to `LearningTaskRepository`:

```java
List<TaskTitleView> findProjectedByStatus(TaskStatus status);
```

`Projected` sits in the descriptive part of the query method name; the condition still begins at `ByStatus`. The return type describes the read shape. The actual query path and optimization capabilities belong to the JPA module in use.

With Query by Example, read the matcher carefully before running. If the probe has both `title` and `status`, filtering across multiple properties by default can produce an empty result even if the intent was only to search by status. Ignoring properties must be configured intentionally.

For auditing with creator or modifier fields, you need a suitable source of actor identity, such as an `AuditorAware` implementation. A command-line example does not automatically have a logged-in user like a security-configured web application.

## 11. If Switching to Another Store

To switch from JPA/H2 to MongoDB or another option, divide the migration into clear groups.

### 11.1. Parts That Can Be Kept Conceptually

- Use cases for saving, finding by ID, filtering by status, pagination, and sorting.
- Business meaning of title, status, and task completion behavior.
- Applicable abstractions such as `Pageable`, `Sort`, or projection shapes if supported by the new module.
- Result checks that do not depend on a specific persistence mechanism.

### 11.2. Parts That Must Be Re-examined

| Part | Questions When Switching Stores |
| --- | --- |
| Dependencies | Have the right store module and driver been chosen? Are old store dependencies still present and making repository detection ambiguous? |
| Connection | What URL, credentials, or separate running service does the new database require? |
| Mapping | Are annotations, storage names, constructors, IDs, and converters appropriate? |
| Repository | Are the derived query keywords, return types, and extended executors supported? |
| Data and queries | Do string comparisons, nulls, sorting, or temporal types behave differently? |
| Transactions | What atomicity and concurrency controls exist for single and multi-step operations? |
| Environment lifecycle | Is data still recreated fresh and lost on shutdown like H2 in this lesson? |

Do not keep `jakarta.persistence.Entity`, `GeneratedValue`, and Hibernate settings intact and expect the MongoDB module to interpret them the JPA way. Do not assume `Long` with auto-increment ID remains the right choice for the new store.

If moving to reactive, review both the repository contract and orchestration code. A synchronous `List` return does not become a non-blocking stream merely by being wrapped externally in a publisher.

## 12. Diagnose Errors by Layer

| Symptom | First Place to Check |
| --- | --- |
| Maven cannot resolve version | Have the version placeholders been replaced and is the managed dependency set used properly? |
| No repository bean | Store module, package scan scope, and repository configuration conditions. |
| `Not a managed type` or similar JPA message | Does the entity have proper JPA mapping, correct imports, and sit inside the scan scope? |
| Cannot create datasource | Driver dependency, URL, and whether the profile is actually active. |
| Table `learning_tasks` does not exist | Does the JPA/Hibernate schema configuration apply to the running datasource? |
| Property not found when creating query | Does the method name match the Java property `status` and the right entity? |
| App runs but no PASS line | `commons-lab` profile, runner bean, and any error occurring before the runner finishes. |
| Counts differ from sample data | Is the schema fresh, or is another runner or write flow running? |
| `NoSuchMethodError` from libraries | Is the dependency graph pinning mismatched versions of Commons, the store module, or the platform? |

Read the root cause in the error stack instead of looking only at "application failed." For example, a missing table and a missing repository bean are two different failures; randomly adding annotations to the repository will not fix both.

Change only one justified group of settings at a time and observe again. If you change the store, ID type, version, and mapping all at once, it becomes hard to know which change caused or fixed an error.

## 13. Exercises to Reinforce Store Selection

### Exercise 1: Remove the Store Module

If you keep only `spring-data-commons` and H2, what is still missing to run the repository in the example?

**Hint:** Commons provides the contract, and H2 provides the database/driver. The store-specific repository implementation path, persistence configuration, and corresponding mapping still must be provided.

### Exercise 2: Keep the API but Switch to Spring Data JDBC

Can you just swap the starter and keep `ddl-auto: create-drop` to create the table?

**Hint:** Do not rely on Hibernate configuration for the JDBC path. You must review mapping, schema, and aggregate lifecycle according to the JDBC module, and verify the query methods in use.

### Exercise 3: Data Disappears After Stopping

After restarting, previous tasks are gone. Is this a bug in `save`?

**Hint:** In-memory H2 and this lesson's schema policy intentionally create a fresh environment. Data durability depends on storage configuration, not just the `save` contract.

### Exercise 4: Want to Use MongoDB to Learn Document Modeling

Should you choose JPA/H2 just because this example is shorter?

**Hint:** If the primary goal is document mapping or MongoDB behavior, choose the MongoDB module and an appropriate MongoDB environment. JPA/H2 fits this lesson's goal of bootstrapping synchronous APIs, not every learning objective.

### Exercise 5: Want to Practice Auditing

Is a working CRUD environment enough to confirm that auditing will work?

**Hint:** No. You need to enable the module's auditing infrastructure, map the relevant properties, and supply actor data if using creator or modifier fields.

A practice environment is useful when the learner can point out **which API is shared, which module executes it, which mapping belongs to the store, and which results were observed**. With JPA and H2, we have a concrete path to get started; when switching technologies, continue checking each capability individually rather than assuming everything carries over verbatim.
