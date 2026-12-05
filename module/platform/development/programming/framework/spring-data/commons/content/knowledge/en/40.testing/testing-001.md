# Choose Unit Tests for Application Logic and Integration Tests for Repository Behavior

## 1. Choose the Test Type Based on What Needs to Be Proven

In the **Testing** chapter of the **SPRING_DATA_COMMONS** module, the first question is: does the behavior that needs to be protected reside in application code or in the coordination between the repository, mapping, and data store?

A service might need to check course publishing conditions, look up data, and save the new state. Within that flow:

- The rule “a course must have lessons before publishing” is application logic.
- The query “fetch only published courses belonging to the right tenant” requires the repository to actually execute.
- Writing and reading back an entity of the right type depends on the mapping and the backend.
- Rolling back multiple operations together depends on transaction boundaries and the configured infrastructure.

No single test type proves all of the above well. Unit tests provide fast feedback for application decisions. Integration tests verify that real components work together at the chosen boundary.

This lesson uses **Java 17, Spring Boot 3.5, Spring Data JPA 3.5, JUnit Jupiter, Mockito, and AssertJ** for concrete examples. Commons provides the shared abstraction; JPA and the database in the examples are one implementation choice.

## 2. Distinguish by Which Real Components Participate

| Test type | Real components | Replaced components | Main conclusion |
| --- | --- | --- | --- |
| Service unit test | Service and domain objects | Repository via mock or stub | Service rules and decisions |
| Pure function unit test | Calculation or conversion function | Not necessarily mocked | Results for given inputs |
| Repository integration test | Repository proxy, mapping, queries, and test backend | Unrelated web/service parts can be excluded | Persistence behavior in the test configuration |
| Service integration test with persistence | Service bean, transaction proxy, repository, and backend | Out-of-scope integrations can be replaced | Coordination and transactional behavior of the work |
| Full-flow test | Layers required for a user flow | Depends on the declared boundary | End-to-end result from flow input to output |

`@DataJpaTest` is still an integration test even when using an in-memory H2 database. Having an in-memory database does not turn the repository into a mock.

Conversely, using `@SpringBootTest` while replacing the repository with a mock does not prove that real queries or mappings work. Context size and the ability to prove persistence behavior are two different matters.

A fake repository backed by a `Map` can be useful for service tests, but it does not automatically replicate a backend's collation, transactions, constraints, or query derivation.

## 3. Matrix for Choosing Test Scope

| Behavior to protect | Starting choice | Why |
| --- | --- | --- |
| Reject publishing a course with no lessons | Unit test | The decision lives in application code |
| Handle the case where a course is not found | Unit test | The lookup result can be controlled explicitly |
| Convert input into a `PageRequest` per application rules | Unit test | No backend is needed to verify the generated parameters |
| Derived query filters by the right tenant | Repository integration test | Requires the query to actually be generated and executed |
| Sort and paginate the result set accurately | Repository integration test | Results depend on the query and data |
| Projection receives the right fields | Repository integration test | Requires verifying actual result mapping |
| Custom converter computes accurately | Converter unit test | Separates algorithm verification from persistence |
| Converter is registered and reads/writes properly | Integration test | Requires verifying wiring together with mapping |
| Fragment builds strings or computes pure rules | Unit test for the pure part | Logic can be tested in isolation |
| Fragment executes SQL or store APIs | Integration test | Requires real resources and execution mechanisms |
| Auditing auto-populates user and timestamp | Integration test with controlled auditor/time source | Requires auditing callbacks and configuration |
| Roll back the entire service operation | Integration test through the appropriate bean | Mocks do not execute backend transactions |

A feature often needs both types of tests. You do not need to pick one type and discard the other.

For example, unit tests protect publishing conditions; integration tests protect the published list query. The two tests have different goals even though both use the `Course` domain.

## 4. End-to-End Model: Publishing a Course

The following public types are placed in separate Java files under the same `example.courses` package. The examples assume the application has Boot configuration in an appropriate package to discover entities and repositories.

### 4.1. Example Entity

~~~java
package example.courses;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "learning_courses")
public class Course {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String tenantKey;

    @Column(nullable = false)
    private String title;

    private int lessonCount;

    private boolean published;

    protected Course() {
    }

    public Course(
            String tenantKey,
            String title,
            int lessonCount,
            boolean published) {

        this.tenantKey = tenantKey;
        this.title = title;
        this.lessonCount = lessonCount;
        this.published = published;
    }

    public Long getId() {
        return id;
    }

    public String getTenantKey() {
        return tenantKey;
    }

    public String getTitle() {
        return title;
    }

    public int getLessonCount() {
        return lessonCount;
    }

    public boolean isPublished() {
        return published;
    }

    public void publish() {
        this.published = true;
    }
}
~~~

This is a minimal model to keep the focus on testing boundaries. A draft course might not have any lessons yet, so `lessonCount = 0` is a valid input to test the publishing policy.

### 4.2. Repository with Application-Specific Queries

~~~java
package example.courses;

import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    List<Course>
    findByTenantKeyAndPublishedTrueOrderByTitleAscIdAsc(
            String tenantKey);

    Page<Course> findByTenantKeyAndPublishedTrue(
            String tenantKey,
            Pageable pageable);
}
~~~

Query derivation translates method declarations into queries according to the store's capabilities. Mocking the interface will not run that step. See [Defining Query Methods in Spring Data JPA 3.5](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-methods-details.html).

### 4.3. Service Containing Application Policy

~~~java
package example.courses;

import java.util.NoSuchElementException;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseService {

    private final CourseRepository repository;

    public CourseService(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void publish(Long courseId) {
        Course course = repository.findById(courseId)
                .orElseThrow(() -> new NoSuchElementException(
                        "Course not found"));

        if (course.getLessonCount() <= 0) {
            throw new IllegalStateException(
                    "Course has no lessons");
        }

        course.publish();
        repository.save(course);
    }
}
~~~

The service receives its dependency via constructor, so it can be instantiated with `new` in a unit test. This is the container-independent approach to testing services described in the [Spring Framework Unit Testing documentation](https://docs.spring.io/spring-framework/reference/6.2/testing/unit.html).

If the policy later moves into the domain, place the unit tests wherever the rule actually lives. Not every business condition has to reside inside the service.

## 5. Unit Test: Control the Repository, Verify Service Decisions

### 5.1. Complete Example

~~~java
package example.courses;

import java.util.NoSuchElementException;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CourseServiceTest {

    @Mock
    private CourseRepository repository;

    private CourseService service;

    @BeforeEach
    void setUp() {
        service = new CourseService(repository);
    }

    @Test
    void publishesCourseThatHasLessons() {
        Course course = new Course(
                "team-a", "Spring Data", 3, false);

        when(repository.findById(7L))
                .thenReturn(Optional.of(course));

        service.publish(7L);

        assertThat(course.isPublished()).isTrue();
        verify(repository).save(course);
    }

    @Test
    void rejectsCourseWithoutLessonsAndDoesNotSave() {
        Course course = new Course(
                "team-a", "Spring Data", 0, false);

        when(repository.findById(7L))
                .thenReturn(Optional.of(course));

        assertThatThrownBy(() -> service.publish(7L))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Course has no lessons");

        assertThat(course.isPublished()).isFalse();
        verify(repository, never()).save(any(Course.class));
    }

    @Test
    void reportsMissingCourseAndDoesNotSave() {
        when(repository.findById(99L))
                .thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.publish(99L))
                .isInstanceOf(NoSuchElementException.class);

        verify(repository, never()).save(any(Course.class));
    }
}
~~~

`MockitoExtension` initializes the test's mocks. How it is used with JUnit Jupiter is illustrated in the [official MockitoExtension source code](https://raw.githubusercontent.com/mockito/mockito/v5.18.0/mockito-extensions/mockito-junit-jupiter/src/main/java/org/mockito/junit/jupiter/MockitoExtension.java).

The domain object is a real instance. The test controls the lookup result, calls the real service, and verifies the resulting state and save request that are meaningful to the policy.

There is no need to stub `save` to return an entity if the service does not use the return value. Only prepare the behavior that the scenario actually needs.

### 5.2. What This Test Proves

The test protects three decisions:

1. If the course has lessons, transition it to published and request a save.
2. If it has no lessons, reject before saving.
3. If it is not found, report the appropriate error and do not save.

Verifying that `save` is not called on the rejected branches is meaningful because that is behavior we want to protect. There is no need to verify every internal method call just to increase assertion counts.

### 5.3. What Requires Other Tests to Prove

This test has not sent any queries to a database. It has not verified mapping, SQL, constraints, or query derivation.

Because the service is created with `new`, the `@Transactional` annotation does not automatically take effect through a Spring proxy in this test. A passing unit test is not proof that a real transaction commits or rolls back.

A typo in a derived query can still exist even when all service unit tests are green. The mock only receives calls matching the interface declaration.

## 6. Repository Integration Test: Use the Real Repository

### 6.1. Choose a Just-Enough Context

With this lesson's JPA and Boot choices, `@DataJpaTest` focuses on persistence components. It supports entities, repositories, `TestEntityManager`, and test database configuration; ordinary application services do not automatically become part of the test target in this slice.

By default, tests are transactional and roll back after each method. See the [Boot 3.5 DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html).

To run the embedded database example, the application needs the appropriate dependencies:

- `spring-boot-starter-data-jpa`.
- `spring-boot-starter-test` in test scope.
- An embedded database such as `com.h2database:h2` in test scope.

Keep versions aligned with the application's dependency management. The examples assume an isolated test database with no automatic seeding that alters the fixture.

### 6.2. Data Must Distinguish Filtering Bugs

A small dataset:

| Tenant | Title | Published | Role |
| --- | --- | --- | --- |
| team-a | Alpha | true | Valid result |
| team-a | Charlie | true | Valid result |
| team-a | Zulu | true | Valid result |
| team-a | Draft | false | Catches missing published condition |
| team-b | Bravo | true | Catches missing tenant condition |

If you only create one published course for `team-a`, a query that omits the tenant or published condition could still return that one result. Counter-example data gives assertions the ability to catch those mistakes.

### 6.3. Verify Filtering, Ordering, and Pagination

~~~java
package example.courses;

import java.util.List;

import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest(
        properties = "spring.jpa.hibernate.ddl-auto=create-drop")
class CourseRepositoryTest {

    @Autowired
    private CourseRepository repository;

    @Autowired
    private TestEntityManager entityManager;

    @Test
    void selectsOnlyPublishedCoursesOfRequestedTenant() {
        seedCourses();

        List<Course> result = repository
                .findByTenantKeyAndPublishedTrueOrderByTitleAscIdAsc(
                        "team-a");

        assertThat(result)
                .extracting(Course::getTitle)
                .containsExactly("Alpha", "Charlie", "Zulu");

        assertThat(result).allSatisfy(course -> {
            assertThat(course.getTenantKey()).isEqualTo("team-a");
            assertThat(course.isPublished()).isTrue();
        });
    }

    @Test
    void returnsSecondPageWithCorrectTotal() {
        seedCourses();

        Sort sort = Sort.by("title").ascending()
                .and(Sort.by("id").ascending());

        Page<Course> page =
                repository.findByTenantKeyAndPublishedTrue(
                        "team-a",
                        PageRequest.of(1, 2, sort));

        assertThat(page.getContent())
                .extracting(Course::getTitle)
                .containsExactly("Zulu");

        assertThat(page.getNumber()).isEqualTo(1);
        assertThat(page.getSize()).isEqualTo(2);
        assertThat(page.getTotalElements()).isEqualTo(3);
        assertThat(page.getTotalPages()).isEqualTo(2);
        assertThat(page.hasNext()).isFalse();
    }

    private void seedCourses() {
        repository.saveAll(List.of(
                new Course("team-a", "Zulu", 2, true),
                new Course("team-a", "Alpha", 3, true),
                new Course("team-a", "Charlie", 4, true),
                new Course("team-a", "Draft", 1, false),
                new Course("team-b", "Bravo", 2, true)));

        entityManager.flush();
        entityManager.clear();
    }
}
~~~

`create-drop` here only serves to create a minimal schema for an isolated test database. When you need to verify a migration-managed schema, use the migrations with an appropriate configuration instead of treating an auto-generated schema as equivalent proof.

The first test protects filtering conditions and result ordering. The second test protects both the content and the metadata of `Page`; asserting only `getContent().size()` would miss bugs in total element counts or page counts.

The ordering includes ID as a tie-breaker key. If tie-breaking behavior on duplicate titles is an important requirement, add a fixture with duplicate titles and verify the corresponding ID order. Do not assume the current dataset covers a scenario that was never constructed.

The assertions verify the result contract without forcing the implementation to always run a fixed number of SQL statements.

## 7. Flush, Clear, and Rollback Mean Different Things

In the JPA example:

- `flush()` synchronizes pending persistence context changes with the database.
- `clear()` detaches currently managed entities from the persistence context.
- Rollback ends the transaction by discarding changes within that transaction's scope.

Flushing before clearing prevents pending changes from being lost. Reading after clearing helps avoid tests merely observing an entity still cached in the persistence context. The helper operations are described in the [TestEntityManager API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/TestEntityManager.html).

A flush is not a commit. The tests above can still roll back after assertions finish.

When testing constraint errors or ORM callbacks, ensure the relevant operation is actually flushed. Spring describes the risk of false-positive tests caused by deferred synchronization in [TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/tx.html).

A transaction wrapping the test can also mask a service lacking its own boundary. If the goal is to test commit/rollback of service work, invoke the service bean through a managed path and design a verification read in an appropriately isolated transaction.

Do not take “at the end of the test the data was rolled back” as proof that the service opened its own transaction properly. That could be the transaction provided by the test framework.

## 8. Choose a Backend Representative Enough for What Needs Testing

An embedded database lowers startup cost and can catch many mapping or query bugs. However, passing on H2 does not automatically prove equivalent behavior on PostgreSQL or another store.

When functionality depends on native SQL, specific data types, collation, constraints, or particular transaction semantics, prefer testing against a backend representative of the deployment environment.

Testcontainers provides a way to bring real backends into integration tests. With Boot 3.5, containers can be managed as Spring beans and supply connection details via `@ServiceConnection`. See [Testcontainers in Spring Boot](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html).

### 8.1. Example PostgreSQL Configuration

In addition to the test dependencies from the previous example, you need the `spring-boot-testcontainers` module, the corresponding Testcontainers PostgreSQL module, and the PostgreSQL JDBC driver. The test execution environment needs a compatible container runtime.

~~~java
package example.courses;

import org.testcontainers.containers.PostgreSQLContainer;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresTestConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:17-alpine");
    }
}
~~~

The image in the example is an illustrative version; the project's choice must match the backend the project needs to support.

### 8.2. Test Using That Backend

~~~java
package example.courses;

import java.util.List;

import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.context.annotation.Import;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest(
        properties = "spring.jpa.hibernate.ddl-auto=create-drop")
@Import(PostgresTestConfiguration.class)
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
class CourseRepositoryPostgresTest {

    @Autowired
    private CourseRepository repository;

    @Autowired
    private TestEntityManager entityManager;

    @Test
    void filtersTenantAgainstPostgres() {
        repository.saveAll(List.of(
                new Course("team-a", "Commons", 2, true),
                new Course("team-b", "JPA", 2, true),
                new Course("team-a", "Draft", 0, false)));

        entityManager.flush();
        entityManager.clear();

        assertThat(repository
                .findByTenantKeyAndPublishedTrueOrderByTitleAscIdAsc(
                        "team-a"))
                .extracting(Course::getTitle)
                .containsExactly("Commons");
    }
}
~~~

`Replace.NONE` expresses the request to keep the configured database instead of replacing it with an embedded one. See the [AutoConfigureTestDatabase.Replace API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/jdbc/AutoConfigureTestDatabase.Replace.html).

This test verifies the repository in a PostgreSQL test configuration. It does not automatically cover every difference in extensions, server configuration, production load, or deployment schema.

If the backend is already an important part of the contract, you can use that backend for the main suite of repository integration tests. You do not have to duplicate every scenario on both H2 and PostgreSQL when duplication does not meaningfully improve defect detection.

## 9. Design Assertions Around the Behavior to Protect

### 9.1. Unit Tests Should Observe Outcomes and Key Decisions

For `publish`, the published state and whether a save was requested are useful things to assert. Verifying the exact number of times every getter is called often couples tests to implementation details.

When a service transforms data before saving, you can use argument capture to inspect the value passed in. Do not only assert “save was called” if a bug could lie in the passed payload.

If code merely forwards a call without decisions or transformations, weigh the value of the test before adding one that simply repeats the implementation.

### 9.2. Integration Tests Need Counter-Example Data

For queries by tenant and status, you need both matching and non-matching records. For sorting, input data should not already be in the expected order. For pagination, the record count should exceed one page size.

Choose scenarios according to actual requirements:

| Behavior | Discriminating data or assertion |
| --- | --- |
| Empty result | Records exist in the store, but none match |
| Pagination | More than one page exists and total counts are verified |
| Ordering on ties | Duplicate values exist in the primary sort key |
| Projection | Mapped field values are asserted |
| Query by Example | Data distinguishes matchers, nulls, and selected conditions |
| Auditing | Auditor and time are controllable, and real fields are asserted afterward |
| Optimistic locking | Competing update versions are set up at the right boundary |
| Constraints | Violating operation is actually sent to the backend at the verification point |

You do not need to put every row into every repository test. Pick the risks that exist in the behavior the application actually uses.

### 9.3. Do Not Mock the Object Whose Persistence Is Being Tested

If you mock `CourseRepository`, stub a query to return the expected list, and then assert that exact list, the test only checks the mock setup. The real query could be deleted or have its conditions changed without the test noticing.

In repository integration tests, inject the real repository. You may replace dependencies outside the test target, but never replace the persistence path itself that you are trying to prove.

## 10. Independent Data and Test Lifecycle

Each test must create enough data for its own scenario. Do not rely on execution order or on a previous test having created records.

Do not assume the first ID is always 1. Use the ID returned when saving or a business key controlled by the fixture. Sequences and ID generation strategies may not reset simply because data was rolled back.

Context caching reduces startup overhead, but caching a context does not automatically clean up data outside a transaction. Caching mechanics are described in [Spring Framework Context Caching](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/caching.html).

Operations running in a separate transaction, on another thread, or against resources not managed by the test transaction need their own cleanup strategy. When running in parallel, tests must also avoid sharing data that could cause unintended contention.

A shared container does not isolate individual tests on its own. Coordinate the backend lifecycle with schemas, databases, namespaces, or transactions according to the store's capabilities.

For time or auditing data, avoid assertions that depend on the system clock ticking between two statements. Bring the time/user source under controllable scope when designing the test.

## 11. Apply the Appropriate Spring Data Module

| Module | Suitable integration test direction |
| --- | --- |
| JPA | Real repository, entity mapping, and database; use the JPA slice when appropriate |
| JDBC | JDBC repository, aggregate mapping, and database; choose the corresponding configuration or slice |
| MongoDB | Real repository/template with properly configured MongoDB |
| R2DBC | Reactive repository/template and database; ensure the pipeline executes and results are observed |
| Other modules | Test queries, mapping, and backend capabilities of that specific module |

`@DataJpaTest` serves JPA; it is not a universal test annotation for all Commons abstractions.

Boot has dedicated slices such as `@DataJdbcTest`, `@DataMongoTest`, and `@DataR2dbcTest`. Do not assume they share the same rollback defaults; for example, Boot 3.5 documents that Data R2DBC tests are not transactional by default. See [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

Application logic unit tests can keep a similar approach when switching stores. Integration tests must change according to the mapping, queries, and semantics the store actually supports.

For custom fragments, separate pure algorithms for unit testing if helpful, while testing the backend-interacting part with integration tests. Testing one half does not prove the other half.

## 12. Process for Choosing Tests When Adding New Behavior

1. Clearly state what needs to be protected, such as “do not publish without lessons” or “do not return data from another tenant.”
2. Identify which component makes that decision: application code, repository infrastructure, mapping, or backend.
3. Use the smallest scope that still executes the deciding component; add an integration test when the conclusion depends on real coordination.
4. Construct data and assertions capable of distinguishing correct behavior from the specific bug being prevented.
5. Note the limitations of the test environment so results are not generalized beyond what was verified.

For the course example, a clear-purpose test suite consists of unit tests for the three service branches and integration tests for query filtering and pagination. When adding projections, auditing, fragments, or transactional requirements, add tests at the exact boundary where that behavior arises.

A useful test suite for Spring Data protects both application decisions and how data is actually stored, selected, and mapped. The number of mocks, annotations, or initialized contexts is no substitute for defining what each test can prove.
