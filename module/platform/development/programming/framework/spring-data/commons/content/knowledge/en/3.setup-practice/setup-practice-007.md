# Organize the Sample Project and Integration Tests

A Spring Data Commons practice project should make two things clear: which code is exercising the shared abstractions, and which components enable those abstractions to actually access data. If you only write a repository interface and mock every call, you still do not know whether a derived query is valid, whether the mapping can persist data, or whether pagination works with the chosen store.

In the **Setup Practice** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson organizes a small sample project and builds integration tests across two scopes: **repositories against a real store in a test environment**, and **use cases through a service with transaction boundaries**. The example chooses Spring Data JPA with H2 for a concrete execution path; repository interfaces and query types still prioritize Commons abstractions.

The goal is not to build a multi-layer scaffold for every application. We need just enough structure to incrementally add CRUD, derived queries, pagination, sorting, projections, Query by Example, and auditing while still knowing what each test proves.

## 1. Define the Scope of Each Test Type

| Scope | Participating Components | What Can It Prove? |
| --- | --- | --- |
| Unit test for domain behavior | Java objects, no Spring or database | Rules and state transitions of objects for specific inputs. |
| Repository integration test | Repository proxy, mapping, query infrastructure, and test database | Whether repository signatures execute properly with the store module and test data. |
| Use-case integration test | Spring context, service, repository, and test database | Wiring, transaction boundaries, and coordinated outcomes across multiple operations. |
| Testing with the target database | Relevant components and the actual deployment database engine | Database-dependent behavior such as data types, SQL, or transactions. |

Mocking `LearningTaskRepository` can be useful in unit tests of an orchestrator. However, a mock returning two canned objects does not prove that Spring Data can parse `findByStatus`, generate the right query, or persist enums correctly.

Conversely, a passing repository test does not prove that a use case configured transactions properly. Choose the test scope according to the behavior that could break.

```mermaid
flowchart TD
    RT[Repository integration test] --> RP[Repository proxy]
    FT[Use-case integration test] --> SV[Service and transaction proxy]
    SV --> RP
    RP --> ST[Spring Data JPA and JPA provider]
    ST --> DB[(Test database)]
    RT --> MP[Entity mapping]
    MP --> ST
```

## 2. Organize the Project Around a Small Feature

We use a learning task management feature. Example structure:

```text
commons-testing-lab/
├── pom.xml
├── src/main/java/com/example/commonslab/
│   ├── CommonsLabApplication.java
│   └── task/
│       ├── TaskStatus.java
│       ├── LearningTask.java
│       ├── LearningTaskRepository.java
│       └── TaskService.java
├── src/test/java/com/example/commonslab/task/
│   ├── LearningTaskRepositoryTest.java
│   └── TaskFlowTest.java
└── src/test/resources/
    └── application-test.yml
```

The paths in the tree represent the files of the illustrative application created by the learner. This project focuses on running tests; database configuration outside the test scope can be added when you need to run the application as a service.

Role of each part:

- `CommonsLabApplication` sits in the root package so Boot discovers application configuration and scans components underneath.
- `task` contains the model, repository, and service for the same feature, letting you read one data flow without traversing unnecessary directories.
- Tests use the same feature package so matching code is easy to locate, while residing in the test source set.
- Test configuration lives in `src/test/resources` and is not treated as the default database configuration for deployed applications.

The entity in the sample carries JPA annotations. That is a simple choice for the practice exercise, not a domain model completely decoupled from persistence. If you later split the domain model and persistence model, add intentional mapping between the two; do not introduce that separation just to increase class count in an introductory lesson.

Do not create a custom base repository just to wrap every `save` or `findById` method. Start with existing contracts, then add fragments or custom abstractions when there is genuine shared behavior needed.

## 3. Prepare Dependencies and Test Environment

### 3.1. Version Scope of the Illustrative Code

The Java examples and test imports below use **Spring Boot 3.x, Jakarta Persistence, JUnit Jupiter, and AssertJ**. Choose a specific Boot 3.x version accepted by your project and a JDK meeting that version's requirements. The Java code uses only features available in Java 17.

`CONFIRMED_BOOT_3_VERSION` in the POM is a placeholder value, not a real artifact version. When using a different Boot major line, re-verify module dependencies and test annotation packages rather than just changing the version string and assuming all imports remain valid.

### 3.2. POM for the Testing Project

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>CONFIRMED_BOOT_3_VERSION</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>commons-testing-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-jpa</artifactId>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

The Boot parent manages the dependency set, so the sample does not pin separate versions for Commons, JPA, H2, or managed test libraries.

H2 has `test` scope because here it serves only tests. Running the application outside tests requires an appropriate driver and data configuration for that runtime environment. Passing tests does not prove deployment configuration is complete.

No web starter or HTTP server is needed to test repositories and services in this example. Nor is the Boot repackaging plugin needed just to run Maven's `test` lifecycle.

### 3.3. Dedicated Test Configuration

`application-test.yml`:

```yaml
spring:
  datasource:
    generate-unique-name: true
  jpa:
    hibernate:
      ddl-auto: create-drop
    open-in-view: false
```

No external database URL is declared in this profile. With H2 on the test classpath and no overriding datasource configuration, Boot can auto-configure an embedded database for full-context tests.

`generate-unique-name` keeps Boot's auto-configured embedded datasource from sharing one fixed default name across different contexts. It does not create a brand-new database per test method, does not replace data isolation mechanisms, and does not override an explicit URL specified elsewhere.

`create-drop` serves a test schema that can be recreated. The test profile must genuinely connect to an appropriate testing environment before applying this policy. Do not run this sample suite against a database containing data you need to keep.

With `@DataJpaTest`, test datasource replacement may create a separate embedded database. Therefore, distinguish the datasource auto-configured in a full-context test from the datasource replaced by a test slice. Both are test environments, yet do not assume they are the exact same database.

## 4. Minimal Application Code

### 4.1. Root Configuration Class

`CommonsLabApplication.java`:

```java
package com.example.commonslab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CommonsLabApplication {

    public static void main(String[] args) {
        SpringApplication.run(CommonsLabApplication.class, args);
    }
}
```

Placing tests in subpackage `com.example.commonslab.task` allows Boot to find the root configuration by convention. If package structure changes, re-examine scan scopes instead of piling up overlapping scan annotations.

### 4.2. Status and Entity

`TaskStatus.java`:

```java
package com.example.commonslab.task;

public enum TaskStatus {
    TODO,
    DONE
}
```

`LearningTask.java`:

```java
package com.example.commonslab.task;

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

The identifier uses `Long` so an unassigned ID state can be represented. The `Id` annotation here belongs to `jakarta.persistence`, matching the JPA path; it does not substitute for identifier annotations in all other stores.

### 4.3. Repository Using Commons Contracts

`LearningTaskRepository.java`:

```java
package com.example.commonslab.task;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface LearningTaskRepository
        extends CrudRepository<LearningTask, Long>,
                PagingAndSortingRepository<LearningTask, Long>,
                QueryByExampleExecutor<LearningTask> {

    Page<LearningTask> findByStatus(TaskStatus status, Pageable pageable);
}
```

The three shared interfaces expose the capability groups to test: CRUD, pagination/sorting, and Query by Example. The JPA module implements these corresponding contracts. Do not assume another module supports every executor simply because the interface exists in the Commons dependency.

The name `findByStatus` is based on the Java property `status`. The `Page` type represents results with total count metadata; execution may require a count query depending on the case and module.

### 4.4. Service With a Meaningful Transaction Boundary

`TaskService.java`:

```java
package com.example.commonslab.task;

import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TaskService {

    private final LearningTaskRepository tasks;

    public TaskService(LearningTaskRepository tasks) {
        this.tasks = tasks;
    }

    @Transactional
    public Long create(String title) {
        return tasks.save(new LearningTask(title, TaskStatus.TODO)).getId();
    }

    @Transactional
    public void completeAll(List<Long> ids) {
        for (Long id : ids) {
            LearningTask task = tasks.findById(id)
                .orElseThrow(() -> new IllegalArgumentException(
                    "Task not found: " + id
                ));
            task.markDone();
            tasks.save(task);
        }
    }
}
```

The requirement for `completeAll` is to complete the entire group within one use-case transaction. If one ID does not exist, `IllegalArgumentException` must cause earlier changes in the same call to roll back under Spring's default transaction policy.

The sample calls `save` explicitly after modifying. In JPA, managed entities also have dirty checking; that capability belongs to JPA's persistence context, not identical behavior across every store.

Transactions here take effect when calling the service through a Spring-managed bean. Manually instantiating via `new TaskService(...)` or routing calls in a way that bypasses the proxy can lose the intended transaction boundary.

## 5. Test the Repository With a Test Slice

`@DataJpaTest` loads a configuration slice focused on JPA, entities, and repositories; it does not aim to load every application service. Tests in this scope normally run inside a test transaction and roll back after each method by default behavior of the annotation.

We use the real repository, real embedded database, and real `EntityManager` of the test context. Do not mock the repository under test.

`LearningTaskRepositoryTest.java`:

```java
package com.example.commonslab.task;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.test.context.ActiveProfiles;

@DataJpaTest
@ActiveProfiles("test")
class LearningTaskRepositoryTest {

    @Autowired
    private LearningTaskRepository tasks;

    @PersistenceContext
    private EntityManager entityManager;

    @Test
    void storesMappedStateAndReadsItAgain() {
        LearningTask saved = tasks.save(
            new LearningTask("Learn Commons", TaskStatus.TODO)
        );

        entityManager.flush();
        Long id = saved.getId();
        entityManager.clear();

        LearningTask found = tasks.findById(id).orElseThrow();

        assertThat(id).isNotNull();
        assertThat(found.getId()).isEqualTo(id);
        assertThat(found.getTitle()).isEqualTo("Learn Commons");
        assertThat(found.getStatus()).isEqualTo(TaskStatus.TODO);
    }

    @Test
    void filtersAndPagesWithAnExplicitOrder() {
        tasks.saveAll(List.of(
            new LearningTask("01 - Repository", TaskStatus.DONE),
            new LearningTask("02 - Derived query", TaskStatus.DONE),
            new LearningTask("03 - Paging", TaskStatus.DONE),
            new LearningTask("04 - Auditing", TaskStatus.TODO)
        ));
        entityManager.flush();
        entityManager.clear();

        Sort order = Sort.by("title").ascending()
            .and(Sort.by("id").ascending());
        Page<LearningTask> first = tasks.findByStatus(
            TaskStatus.DONE,
            PageRequest.of(0, 2, order)
        );

        assertThat(first.getContent())
            .extracting(LearningTask::getTitle)
            .containsExactly("01 - Repository", "02 - Derived query");
        assertThat(first.getTotalElements()).isEqualTo(3);
        assertThat(first.getTotalPages()).isEqualTo(2);
        assertThat(first.hasNext()).isTrue();

        Page<LearningTask> second = tasks.findByStatus(
            TaskStatus.DONE,
            first.nextPageable()
        );
        assertThat(second.getContent())
            .extracting(LearningTask::getTitle)
            .containsExactly("03 - Paging");
        assertThat(second.hasNext()).isFalse();
    }

    @Test
    void queryByExampleIgnoresUnwantedProbeProperties() {
        tasks.saveAll(List.of(
            new LearningTask("01 - Commons", TaskStatus.DONE),
            new LearningTask("02 - Mapping", TaskStatus.DONE),
            new LearningTask("03 - Transactions", TaskStatus.TODO)
        ));
        entityManager.flush();
        entityManager.clear();

        LearningTask probe = new LearningTask(
            "Do not use this title to filter",
            TaskStatus.DONE
        );
        ExampleMatcher matcher = ExampleMatcher.matching()
            .withIgnorePaths("id", "title");
        Example<LearningTask> example = Example.of(probe, matcher);

        assertThat(tasks.findAll(example, Sort.by("title").ascending()))
            .extracting(LearningTask::getTitle)
            .containsExactly("01 - Commons", "02 - Mapping");
    }

    @Test
    void deletionIsVisibleAfterFlushingAndClearing() {
        LearningTask saved = tasks.save(
            new LearningTask("Task to be deleted", TaskStatus.TODO)
        );
        entityManager.flush();
        Long id = saved.getId();
        entityManager.clear();

        tasks.deleteById(id);
        entityManager.flush();
        entityManager.clear();

        assertThat(tasks.findById(id)).isEmpty();
    }
}
```

Tests create their own fixtures. They do not depend on a startup runner inserting data, do not assume IDs start at `1`, and do not require an earlier test to succeed first.

### 5.1. Why `flush` Then `clear`?

In JPA, entity state may reside in the persistence context. An ID lookup may return the already-managed object instead of forcing state to reload from the database.

- `flush()` forces pending changes to synchronize with the database within the current transaction, allowing SQL or constraint errors to surface right at the point the test observes.
- `clear()` detaches managed entities from the persistence context so the subsequent read does not merely rely on the exact instance mutated in memory.

You must flush before clearing if you want pending changes preserved. Clearing does not replace flushing.

These two operations are not a commit and do not guarantee invalidating every type of cache that might be configured. The example suite does not enable a custom second-level cache. This is a way to reduce tests accidentally verifying only in-memory state, not a general technique for all Spring Data modules.

### 5.2. Why Not Assert the Number of SQL Statements?

The pagination test checks content, ordering, and total metadata. It does not assert that every `Page` always executes exactly two queries. Implementations may require a count query or optimize it away in specific cases.

If performance and query count are application requirements, use a dedicated check with appropriate observation tools and representative data. Do not mix internal SQL assumptions into contract tests without reason.

### 5.3. What Is the Purpose of the Probe in Query by Example?

The model's constructor requires a valid title, so the probe still carries a `title`. The matcher intentionally ignores `id` and `title`, leaving only status in the filter condition for this example.

If you forget to ignore `title`, the probe may filter by a non-existent title and return empty results. This test guards against a practical API usage pitfall rather than merely confirming a method was called.

## 6. Test the Use Case With Full Context

The repository slice does not load `TaskService`. To test the real service and transaction proxy, use `@SpringBootTest`.

Crucial point: **do not place `@Transactional` on the use-case rollback test below**. We want the service call to open and finish its own transaction rather than being masked by an enclosing test transaction.

`TaskFlowTest.java`:

```java
package com.example.commonslab.task;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("test")
class TaskFlowTest {

    @Autowired
    private TaskService service;

    @Autowired
    private LearningTaskRepository tasks;

    @AfterEach
    void removeTestData() {
        tasks.deleteAll();
    }

    @Test
    void completesAStoredTaskThroughTheService() {
        Long id = service.create("Complete Commons lesson");

        service.completeAll(List.of(id));

        LearningTask found = tasks.findById(id).orElseThrow();
        assertThat(found.getStatus()).isEqualTo(TaskStatus.DONE);
    }

    @Test
    void rollsBackEarlierChangesWhenALaterTaskIsMissing() {
        Long firstId = service.create("First task");
        Long removedId = service.create("Deleted task");
        tasks.deleteById(removedId);

        assertThatThrownBy(() ->
            service.completeAll(List.of(firstId, removedId))
        ).isInstanceOf(IllegalArgumentException.class);

        LearningTask first = tasks.findById(firstId).orElseThrow();
        assertThat(first.getStatus()).isEqualTo(TaskStatus.TODO);
    }
}
```

### 6.1. What Bug Does the Rollback Test Catch?

In the failure case:

1. Two `create` calls finish their own transactions, establishing baseline data before the operation under test.
2. One task is deleted to produce a guaranteed non-existent ID without guessing an arbitrary ID.
3. `completeAll` modifies the first task and then encounters the missing ID.
4. The exception causes the whole group's transaction to roll back.
5. Reading through the repository after the service throws must find the first task still in `TODO`.

If you remove the transaction boundary on the service, individual repository calls can commit their own transactions; the update to the first task may already be persisted before the later failure occurs. The test will catch the unwanted `DONE` state.

If you wrap the test in an enclosing transaction, the test itself can accidentally supply the boundary the service code is missing. Therefore, this test intentionally omits `@Transactional` on the test class or method.

### 6.2. Why Clean Up Data Separately?

This full-context test has no auto-rolling-back enclosing test transaction. Successful operations commit, so `@AfterEach` cleans up data via the repository on the sample suite's dedicated test database.

Using `deleteAll` here assumes there is no pre-existing data to preserve and no other test running concurrently against the same database. When running in parallel or sharing datasets, isolate databases/schemas or design cleanup per fixture accordingly.

Do not add `@DirtiesContext` to every method just to wipe data. That annotation marks the context as needing recreation, not a default data cleanup strategy for every test.

## 7. Run the Test Suite and Read Results

After creating all illustrative files, replacing the Boot version, and selecting an appropriate JDK, you can run from the project directory:

```shell
mvn test
```

Or run a single class while investigating a specific failure scope:

```shell
mvn "-Dtest=LearningTaskRepositoryTest" test
```

Use the Maven Wrapper if the project provides one. These are command instructions for the illustrative project, not proof that the code has already been executed in a specific environment.

The sample includes four repository tests and two use-case tests. A successful run must show zero failures or errors among discovered tests. Seeing that the Spring context starts is not enough to conclude the tests ran properly.

Class names ending in `Test` follow Maven Surefire's conventional test discovery in this configuration. If you switch to an `IT` suffix and separate integration tests into Maven Failsafe, configure the lifecycle accordingly; do not assume `mvn test` automatically runs classes with arbitrary names.

When reporting test results, record enough context:

| Information | Why Needed? |
| --- | --- |
| Run scope | Entire test suite or just one class/method. |
| Store module | JPA, JDBC, MongoDB, or another choice. |
| Actual database | Embedded H2 or target database; version/configuration when relevant. |
| Profile and test configuration | Avoid misunderstanding that tests ran against a different environment. |
| Test results | Number of discovered tests, failures/errors, and skipped cases. |

Do not call H2 a fake database merely because it runs in memory. Operations here execute through a real database engine, though that engine differs from the target database you may deploy against.

## 8. When You Need to Test With the Target Database

H2 keeps the learning feedback loop short. It does not guarantee equivalence with PostgreSQL, MySQL, or another store regarding:

- SQL syntax, column names or types, and functions used.
- String comparison, case sensitivity, and null handling.
- Locking, isolation, constraints, or when errors surface.
- Indexes, query plans, and performance with large datasets.

When correctness depends on these factors, add a test suite using the real database type, such as a dedicated test instance or a container managed by a testing tool.

For a JPA slice on an external database, control test datasource replacement. A setting often needed is:

```java
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
```

In this example's Boot layout, the annotation resides in package `org.springframework.boot.test.autoconfigure.jdbc`. This configuration only prevents the test's database replacement mechanism; it does not start a server, provide URLs or credentials, or ensure profiles point to the right environment.

If using Testcontainers or a similar mechanism, clearly organize database lifecycle, how connection details reach Spring, and how the schema is prepared. Do not copy an arbitrary driver/container version and treat it as every project's target database.

Schema policies must also align: a mapping-focused test suite may use Hibernate-generated schemas, whereas a migration test suite must verify the actual migrations the application will run. Passing on an auto-generated schema does not automatically prove migrations are correct.

## 9. Expand the Test Suite Based on Commons Capabilities Actually Used

You do not need to add every feature upfront. As the application grows, add tests wherever new risk appears.

| Capability | Integration Scenarios Worth Testing | Scope Notes |
| --- | --- | --- |
| CRUD | Read state back after write, delete, and missing-record cases. | Do not verify only in-memory object mutations. |
| Derived query | Combined predicates, property paths, non-matching data. | Keywords and return types must fit the module. |
| Pagination and sorting | First/last page, total count or has-next flag, explicit order. | `Page` and `Slice` carry different metadata. |
| Projection | Display properties are constructed properly from the query. | Do not assume a projection is a writable entity. |
| Query by Example | Nulls, ignored paths, string matchers, and condition scope. | Probes with unintended data can cause wrong filters. |
| Auditing | Creator/created time on insert, modifier/modified time on update. | Must enable auditing per module and provide an auditor source if used. |
| Mapping metadata | IDs, converters, enums, storage names, and object instantiation. | Annotations and mapping mechanics depend on the store. |
| Repository fragment | Custom behavior passes through the right implementation and transaction. | Do not replace verification by merely checking a mock was called. |

For auditing, control the clock or auditor source in tests when deterministic results are required. Do not insert arbitrary sleep intervals and compare timestamps as though machine speed and database resolution were always identical.

For pagination, do not assert only `content.size()` if requirements include total count or ordering. A query missing a filter predicate can still return the right page size.

For projections or QBE, tests must execute through the store module. Constructing a DTO by hand or building an `ExampleMatcher` and testing getters does not confirm the query actually used them properly.

## 10. Keep Tests Independent and Easy to Diagnose

### 10.1. Fixtures Belong to Each Test

Each test should create the exact data needed for the condition under test. Do not use one large seed dataset for every test and rely on hard-to-explain counts.

The pagination sample creates three `DONE` and one `TODO` tasks to prove both filtering and paging. Number-prefixed titles make ordering expectations clear in the sample environment; ID acts as the secondary tie-breaker property.

### 10.2. Do Not Use Test Execution Order to Build Scenarios

One test creating data, the next updating it, and the last deleting it makes the entire suite order-dependent. When run individually or in parallel, tests will fail for reasons unrelated to the behavior under test.

When testing a multi-step flow, place the steps inside a single test with self-created fixtures, like `rollsBackEarlierChangesWhenALaterTaskIsMissing`.

### 10.3. Context Caching and Data Are Two Separate Concerns

Spring can reuse compatible test contexts to reduce startup time. Do not assume each method always gets a brand-new context or database.

Rollback in repository slices and cleanup in full-context tests are data isolation choices. They do not rely on recreating the context every time.

If enabling parallel execution, redesign how databases and fixtures are shared. The sample suite assumes tests do not run concurrently against the same database in a way that causes cleanup conflicts.

### 10.4. Read Errors by Layer

| Symptom | Investigation Direction |
| --- | --- |
| Cannot find Boot configuration | Location of the root configuration class and test package. |
| Repository slice missing service bean | Slice scope; use full context when services are actually needed. |
| Cannot create datasource | Test dependencies, active profiles, and effective connection configuration. |
| `Not a managed type` | JPA mapping, annotation imports, and entity scan scope. |
| Property error when creating query | Derived query signature versus the Java model. |
| Write succeeds in test but error appears only later | Flush timing, commit timing, and database constraints. |
| Rollback test passes even when service lacks transaction | Is an enclosing test transaction masking the service boundary? |
| Test passes alone, fails with full suite | Shared data, test ordering, profiles, or shared resources. |
| No tests executed | Naming, test engine, source set, and lifecycle configuration. |

Do not fix a missing table by mocking the repository. Doing so alters test scope and can hide real bugs from observation.

## 11. Applied Exercises

### Exercise 1: Add a Projection

Create a read-only interface containing ID and title, and add a query method returning that projection for `DONE` tasks. Write a test creating both `TODO` and `DONE` tasks, then verify the exact projection contents.

**Point to consider:** Does the projection result prove all entity properties were loaded? Is that needed for the display requirement?

### Exercise 2: Expand Pagination Tests

Add cases with zero matching elements and with total count equal to page size. Keep ordering explicit and verify the metadata the UI actually consumes.

**Point to consider:** If you switch the return type to `Slice`, which assertions no longer belong to the result contract?

### Exercise 3: Find a Test Configuration That Can Mask Bugs

In a practice copy, examine the effect of removing `@Transactional` from `completeAll`, then compare the use-case test with and without an enclosing test transaction.

**Point to consider:** Who supplies the atomicity the use case requires? Which assertion detects that the first task was persisted despite the call failing?

### Exercise 4: Port a Test Suite to Another Store

Choose a module supporting the needed contracts. Keep the fixture intent and business expectations, while replacing mapping, test configuration, and environment management accordingly.

**Point to consider:** `EntityManager.flush/clear` and `@DataJpaTest` belong to JPA, so they cannot be carried verbatim to MongoDB or JDBC. Which Commons abstractions genuinely remain applicable?

A well-organized sample project lets you trace from a use case down to the repository, mapping, and database, and back to a meaningful assertion. Integration tests are valuable when they verify boundaries that can break: queries executed, state persisted, or transactions rolled back, with the scope and limitations of the chosen store clearly stated.
