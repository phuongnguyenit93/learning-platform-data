# Organizing Test Code to Match Use Cases, Adapters, and Module Boundaries

## Learning Objectives

After this lesson, learners will be able to:

- Place tests **alongside the code they protect** in a Java package/multi-module layout without reversing production dependencies.
- Distinguish **domain tests**, **use-case tests**, **adapter contract/integration tests**, **HTTP tests**, **composition-root tests**, and **architecture tests**.
- Choose fakes/mocks, real databases, and Spring test contexts purposefully; avoid heavy frameworks for pure business rules.
- Prove the **Dependency Rule** with both the build dependency graph and architecture tests.
- Design fixtures, naming conventions, and CI pipelines so tests are independent, easy to locate, and emit clear failure signals.

## 1. Principle: Test Along Responsibility Boundaries

In Clean Architecture, entities and use cases decide **policies**, repository/gateway ports define **external capabilities**, adapters execute technologies, and the composition root connects components. Test structure should mirror that separation.

| Test Type | Question to Answer | Typical Dependencies Needed |
| --- | --- | --- |
| **Domain unit** | Are invariants/states correct? | JUnit, domain |
| **Use-case unit** | Does it orchestrate ports, permissions, and outcomes properly? | JUnit, fake/mock ports |
| **Persistence adapter integration** | Do SQL/ORM mappings and write conditions work on a real DB? | Adapter, driver, test database |
| **HTTP adapter test** | Are routes, principals, inputs/outputs, and statuses correct? | MVC test, stubbed input boundary |
| **Composition-root integration** | Are implementations/proxies/configs wired properly? | Spring context and real configuration |
| **Architecture test** | Are there imports violating the Dependency Rule? | ArchUnit / build graph |

A passing use-case unit test **does not prove SQL is correct**. A repository integration test **does not prove callers are authorized properly**. A green `@SpringBootTest` **does not prove the core is framework-independent**. Each test group must have an observable objective.

### Two Directions to Keep Separate

~~~mermaid
flowchart LR
    A["booking-application"] -->|imports| D["booking-domain"]
    P["booking-adapters"] -->|imports| A
    P --> D
    B["booking-bootstrap"] -->|imports| P
    B --> A
    DT["domain tests"] -.-> D
    AT["application tests"] -.-> A
    PT["adapter tests"] -.-> P
    BT["bootstrap tests"] -.-> B
    ARCH["architecture tests"] -.-> D
    ARCH -.-> A
    ARCH -.-> P
~~~

The **imports** arrows represent source code dependency direction: application → domain, adapters → application/domain, bootstrap → adapters/application. Corresponding tests depend on the code under test; **production code never imports classes from src/test**.

## 2. Recommended Directory Structure

Example Java 17 project with four production modules and a dedicated architecture-test module:

~~~text
booking-domain/
  src/main/java/com/example/booking/domain/
    Booking.java
    BookingStatus.java
    BookingNotCancellableException.java
  src/test/java/com/example/booking/domain/
    BookingTest.java

booking-application/
  src/main/java/com/example/booking/application/
    CancelBooking.java
    CancelBookingInputBoundary.java
    CancelBookingResult.java
    BookingRepository.java
    LoadedBooking.java
  src/test/java/com/example/booking/application/
    CancelBookingTest.java

booking-adapters/
  src/main/java/com/example/booking/adapter/
    persistence/JdbcBookingRepository.java
    http/CancelBookingController.java
  src/test/java/com/example/booking/adapter/
    persistence/JdbcBookingRepositoryIT.java
    http/CancelBookingControllerTest.java

booking-bootstrap/
  src/main/java/com/example/booking/bootstrap/
    BookingConfiguration.java
  src/test/java/com/example/booking/bootstrap/
    BookingWiringIT.java

booking-architecture-tests/
  src/test/java/com/example/booking/architecture/
    DependencyRuleTest.java
~~~

This is **one approach**; a small monolith can use a single Gradle module with domain, application, adapter, and bootstrap packages and a matching test tree. Principles matter more than module counts:

1. Place tests close to the **semantics under test**, rather than dumping everything into one giant test/service directory.
2. Place adapter tests inside the adapter module so adding JDBC/HTTP dependencies **does not make domain tests depend on them**.
3. Create a separate architecture-tests module only when checking boundaries across multiple modules. ArchUnit can live in bootstrap/test if its classpath includes all modules.
4. **Test names state the responsibility layer**: BookingTest, CancelBookingTest, JdbcBookingRepositoryIT, CancelBookingControllerTest, DependencyRuleTest.

## 3. Running Example: Canceling a Booking

Business rules: only the booking owner may cancel; the booking must be in CONFIRMED status; cancellation must not report success if a concurrent update already changed the booking. The command's owner ID comes from an **authenticated** principal.

### Framework-Independent Domain

~~~java
// domain/BookingStatus.java
package com.example.booking.domain;
public enum BookingStatus { CONFIRMED, CANCELLED, ATTENDED }

// domain/BookingNotCancellableException.java
package com.example.booking.domain;
public final class BookingNotCancellableException
        extends RuntimeException {}

// domain/Booking.java
package com.example.booking.domain;
import java.util.Objects;

public record Booking(
        String id, String ownerId, BookingStatus status
) {
    public Booking {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_BOOKING_ID");
        }
        Objects.requireNonNull(status);
    }

    public Booking cancel() {
        if (status != BookingStatus.CONFIRMED) {
            throw new BookingNotCancellableException();
        }
        return new Booking(id, ownerId, BookingStatus.CANCELLED);
    }
}
~~~

These snippets represent **three separate Java files**, grouped in one block for readability. There are no `@Entity` annotations, HTTP statuses, or JPA setters in the domain.

### Application Defines Output Port and Use Case

~~~java
// application/BookingRepository.java
package com.example.booking.application;
import java.util.Optional;
public interface BookingRepository {
    Optional<LoadedBooking> findById(String id);
    boolean cancelIfVersionMatches(String id, long expectedVersion);
}

// application/LoadedBooking.java
package com.example.booking.application;
import com.example.booking.domain.Booking;
import java.util.Objects;
public record LoadedBooking(Booking booking, long version) {
    public LoadedBooking {
        Objects.requireNonNull(booking);
        if (version < 0) throw new IllegalArgumentException();
    }
}

// application/CancelBookingResult.java
package com.example.booking.application;
public enum CancelBookingResult {
    CANCELLED, NOT_FOUND, NOT_CANCELLABLE, CONFLICT
}

// application/CancelBookingInputBoundary.java
package com.example.booking.application;
public interface CancelBookingInputBoundary {
    CancelBookingResult execute(String bookingId, String actorId);
}

// application/CancelBooking.java
package com.example.booking.application;
import com.example.booking.domain.BookingNotCancellableException;

public final class CancelBooking
        implements CancelBookingInputBoundary {
    private final BookingRepository repository;

    public CancelBooking(BookingRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    @Override
    public CancelBookingResult execute(String id, String actorId) {
        var loaded = repository.findById(id);
        if (loaded.isEmpty()) return CancelBookingResult.NOT_FOUND;
        var snapshot = loaded.orElseThrow();

        // Do not disclose that someone else's booking exists.
        if (!snapshot.booking().ownerId().equals(actorId)) {
            return CancelBookingResult.NOT_FOUND;
        }
        try {
            snapshot.booking().cancel();
        } catch (BookingNotCancellableException ex) {
            return CancelBookingResult.NOT_CANCELLABLE;
        }
        return repository.cancelIfVersionMatches(
                id, snapshot.version())
            ? CancelBookingResult.CANCELLED
            : CancelBookingResult.CONFLICT;
    }
}
~~~

The example keeps the port simple because the write operation is solely **transitioning CONFIRMED → CANCELLED conditioned on version**. For aggregates with richer updates, the repository port should accept **values already decided by the domain** rather than duplicating many rules in SQL. The adapter must enforce version and status checks at write time; checking the snapshot inside the use case **does not eliminate race conditions**.

## 4. Domain Tests in the Domain Module

Domain tests verify **business invariants only**, without booting a Spring context or mocking a database.

~~~java
// booking-domain/src/test/.../domain/BookingTest.java
package com.example.booking.domain;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BookingTest {
    @Test
    void confirmedBookingCanBeCancelled() {
        var confirmed = new Booking(
            "b-1", "u-1", BookingStatus.CONFIRMED);

        var cancelled = confirmed.cancel();

        assertEquals(BookingStatus.CANCELLED, cancelled.status());
        assertEquals("b-1", cancelled.id());
        assertEquals(BookingStatus.CONFIRMED, confirmed.status());
    }

    @Test
    void attendedBookingCannotBeCancelled() {
        var attended = new Booking(
            "b-2", "u-1", BookingStatus.ATTENDED);
        assertThrows(
            BookingNotCancellableException.class,
            attended::cancel);
    }
}
~~~

Tests run with JUnit 5 while the **domain module requires no Spring/JPA in production**. Test code is allowed to depend on test libraries in test scope; never turn JUnit or assertion libraries into production dependencies of domain.

## 5. Use-Case Tests in the Application Module

Tests at this ring verify **authorization, port orchestration, version forwarding, and result mapping**, without re-testing every Booking state transition already verified in domain.

~~~java
// booking-application/src/test/.../application/CancelBookingTest.java
package com.example.booking.application;

import com.example.booking.domain.Booking;
import com.example.booking.domain.BookingStatus;
import org.junit.jupiter.api.Test;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class CancelBookingTest {
    @Test
    void ownerCancellationUsesObservedVersion() {
        var repository = mock(BookingRepository.class);
        when(repository.findById("b-1")).thenReturn(Optional.of(
            new LoadedBooking(
                new Booking("b-1", "u-1", BookingStatus.CONFIRMED),
                7L)));
        when(repository.cancelIfVersionMatches("b-1", 7L))
            .thenReturn(true);

        var result = new CancelBooking(repository)
            .execute("b-1", "u-1");

        assertEquals(CancelBookingResult.CANCELLED, result);
        verify(repository).cancelIfVersionMatches("b-1", 7L);
    }

    @Test
    void otherOwnerCannotWrite() {
        var repository = mock(BookingRepository.class);
        when(repository.findById("b-1")).thenReturn(Optional.of(
            new LoadedBooking(
                new Booking("b-1", "u-1", BookingStatus.CONFIRMED),
                7L)));

        assertEquals(
            CancelBookingResult.NOT_FOUND,
            new CancelBooking(repository).execute("b-1", "u-2"));
        verify(repository, never())
            .cancelIfVersionMatches(anyString(), anyLong());
    }

    @Test
    void versionConflictIsNotReportedAsSuccess() {
        var repository = mock(BookingRepository.class);
        when(repository.findById("b-1")).thenReturn(Optional.of(
            new LoadedBooking(
                new Booking("b-1", "u-1", BookingStatus.CONFIRMED),
                7L)));

        assertEquals(
            CancelBookingResult.CONFLICT,
            new CancelBooking(repository).execute("b-1", "u-1"));
    }
}
~~~

Mockito mocks only the **BookingRepository interface** owned by application, never `EntityManager` or `JdbcTemplate` in use-case tests. You can replace Mockito with a manual fake/spy if state is easy to observe; pick the simplest tool.

**Intentionally uncovered:** this test does not prove that the version-conditioned SQL statement actually protects concurrent updates. That proof must live in the adapter's integration tests.

## 6. Persistence Adapter: Testing SQL Against a Database

The adapter resides in the booking-adapters module, so it can use JdbcTemplate, JDBC drivers, and Testcontainers. Do not put them into the application module.

~~~java
// adapter/persistence/JdbcBookingRepository.java
package com.example.booking.adapter.persistence;

import com.example.booking.application.*;
import com.example.booking.domain.*;
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.Optional;

public final class JdbcBookingRepository
        implements BookingRepository {
    private final JdbcTemplate jdbc;

    public JdbcBookingRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<LoadedBooking> findById(String id) {
        return jdbc.query(
            "SELECT id, owner_id, status, version " +
            "FROM bookings WHERE id = ?",
            (rs, row) -> new LoadedBooking(
                new Booking(
                    rs.getString("id"),
                    rs.getString("owner_id"),
                    BookingStatus.valueOf(rs.getString("status"))),
                rs.getLong("version")),
            id
        ).stream().findFirst();
    }

    @Override
    public boolean cancelIfVersionMatches(
            String id, long expectedVersion
    ) {
        int changed = jdbc.update(
            "UPDATE bookings " +
            "SET status = 'CANCELLED', version = version + 1 " +
            "WHERE id = ? AND status = 'CONFIRMED' " +
            "AND version = ?",
            id, expectedVersion
        );
        return changed == 1;
    }
}
~~~

This is a minimal SQL adapter for a single state transition. A production project must define transactions/commits, timeouts, invalid stored data handling, and exception translation. If an audit/outbox record must also be written atomically with the booking, **a single UPDATE alone is not enough**; an appropriate transaction boundary in the composition root/decorator is required.

Test using a database with production-matching semantics. For example, PostgreSQL with Testcontainers:

~~~java
// booking-adapters/src/test/.../persistence/JdbcBookingRepositoryIT.java
package com.example.booking.adapter.persistence;

import com.example.booking.domain.BookingStatus;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class JdbcBookingRepositoryIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private JdbcTemplate jdbc;
    private JdbcBookingRepository repository;

    @BeforeEach
    void arrange() {
        var source = new DriverManagerDataSource(
            postgres.getJdbcUrl(),
            postgres.getUsername(),
            postgres.getPassword()
        );
        jdbc = new JdbcTemplate(source);
        jdbc.execute(
            "CREATE TABLE IF NOT EXISTS bookings (" +
            "id VARCHAR(64) PRIMARY KEY, " +
            "owner_id VARCHAR(64) NOT NULL, " +
            "status VARCHAR(20) NOT NULL, " +
            "version BIGINT NOT NULL)"
        );
        jdbc.update("DELETE FROM bookings");
        jdbc.update(
            "INSERT INTO bookings " +
            "(id, owner_id, status, version) VALUES (?, ?, ?, ?)",
            "b-1", "u-1", "CONFIRMED", 7L
        );
        repository = new JdbcBookingRepository(jdbc);
    }

    @Test
    void conditionalUpdatePreventsStaleWrite() {
        assertTrue(repository.cancelIfVersionMatches("b-1", 7L));
        assertFalse(repository.cancelIfVersionMatches("b-1", 7L));

        var loaded = repository.findById("b-1").orElseThrow();
        assertEquals(BookingStatus.CANCELLED,
                     loaded.booking().status());
        assertEquals(8L, loaded.version());
    }

    @Test
    void wrongVersionDoesNotModifyRecord() {
        assertFalse(repository.cancelIfVersionMatches("b-1", 6L));
        assertEquals(7L,
                     repository.findById("b-1").orElseThrow().version());
    }
}
~~~

These tests verify **conditional writes/versioning**. Add cases for two concurrent transactions, unexpected status values, DB errors, schema constraints, and commit/rollback if the product requires those guarantees. Testcontainers requires a Docker/container runtime in the CI runner; never move this dependency into domain or application.

**The IT naming suffix** distinguishes slow integration tests from unit tests. Configure Gradle/Maven to *actually run* IT classes in an appropriate task, rather than assuming tests ending in IT are automatically picked up by JUnit/Gradle.

## 7. HTTP Adapter: Test Communication Translation, Not Business Logic Again

The controller only accepts the principal and path, calls the input boundary, and chooses an HTTP status. No database is needed to test this HTTP mapping.

~~~java
// adapter/http/CancelBookingController.java
package com.example.booking.adapter.http;

import com.example.booking.application.*;
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public final class CancelBookingController {
    private final CancelBookingInputBoundary input;

    public CancelBookingController(CancelBookingInputBoundary input) {
        this.input = input;
    }

    @PostMapping("/bookings/{id}/cancel")
    public ResponseEntity<Void> cancel(
            @PathVariable String id, Principal principal
    ) {
        if (principal == null) {
            return ResponseEntity.status(401).build();
        }
        var result = input.execute(id, principal.getName());
        return switch (result) {
            case CANCELLED -> ResponseEntity.noContent().build();
            case NOT_FOUND -> ResponseEntity.notFound().build();
            case NOT_CANCELLABLE, CONFLICT ->
                ResponseEntity.status(409).build();
        };
    }
}
~~~

~~~java
// booking-adapters/src/test/.../http/CancelBookingControllerTest.java
package com.example.booking.adapter.http;

import com.example.booking.application.*;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

class CancelBookingControllerTest {
    @Test
    void delegatesAuthenticatedActorAndReturns204() throws Exception {
        var input = mock(CancelBookingInputBoundary.class);
        when(input.execute("b-1", "u-1"))
            .thenReturn(CancelBookingResult.CANCELLED);
        var mvc = MockMvcBuilders
            .standaloneSetup(new CancelBookingController(input))
            .build();

        mvc.perform(
            post("/bookings/b-1/cancel").principal(() -> "u-1")
        ).andExpect(status().isNoContent());

        verify(input).execute("b-1", "u-1");
    }

    @Test
    void missingPrincipalDoesNotCallUseCase() throws Exception {
        var input = mock(CancelBookingInputBoundary.class);
        var mvc = MockMvcBuilders
            .standaloneSetup(new CancelBookingController(input))
            .build();

        mvc.perform(post("/bookings/b-1/cancel"))
            .andExpect(status().isUnauthorized());
        verifyNoInteractions(input);
    }
}
~~~

**Test scope:** standalone MockMvc verifies controller routing/mapping, **not the actual Spring Security filter chain**. A separate HTTP integration test must verify that tokens/sessions are authenticated, `principal.getName()` maps properly to `actorId`, and security policies hold across channels.

## 8. Composition Root and Architecture Tests

The composition root wires **CancelBooking(BookingRepository)** with JdbcBookingRepository and the controller. Spring configuration can live in booking-bootstrap; inner rings never import `@Configuration`/`@Bean`.

~~~java
// bootstrap/BookingConfiguration.java
package com.example.booking.bootstrap;

import com.example.booking.application.*;
import com.example.booking.adapter.persistence.JdbcBookingRepository;
import org.springframework.context.annotation.*;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class BookingConfiguration {
    @Bean
    BookingRepository bookingRepository(JdbcTemplate jdbc) {
        return new JdbcBookingRepository(jdbc);
    }

    @Bean
    CancelBookingInputBoundary cancelBooking(
            BookingRepository repository
    ) {
        return new CancelBooking(repository);
    }
}
~~~

**Wiring integration tests** in booking-bootstrap should boot a Spring context with real configuration and a test DataSource, then verify there is exactly one `CancelBookingInputBoundary`, the right adapter, and no missing beans. If a transaction decorator exists, verify calls go **through the proxy** with real commit/rollback. A test manually instantiating `CancelBooking` does not prove Spring wiring is right.

**Architecture tests** live in a module able to see all production modules, while production code **never depends back** on the test module:

~~~java
// booking-architecture-tests/src/test/.../DependencyRuleTest.java
package com.example.booking.architecture;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.core.importer.ImportOption;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax
    .ArchRuleDefinition.noClasses;

class DependencyRuleTest {
    @Test
    void coreDoesNotImportAdaptersOrFrameworks() {
        var classes = new ClassFileImporter()
            .withImportOption(new ImportOption.DoNotIncludeTests())
            .importPackages("com.example.booking");

        noClasses()
            .that().resideInAnyPackage(
                "..booking.domain..",
                "..booking.application.."
            )
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..booking.adapter..",
                "..booking.bootstrap..",
                "org.springframework..",
                "jakarta.persistence.."
            )
            .check(classes);
    }
}
~~~

Beyond the rule above, ensure **domain does not import application**. Independence is stronger still when booking-domain and booking-application compile **without Spring/JPA on the compile classpath**; the compiler blocks bad dependencies even before ArchUnit runs.

## 9. Test Dependencies, Fixtures, and CI

**Test code may depend on frameworks that core production code must not depend on.** Therefore, separate build dependencies cleanly:

| Module | Production Dependencies | Test Dependencies |
| --- | --- | --- |
| booking-domain | JDK | JUnit 5 |
| booking-application | booking-domain | JUnit 5, Mockito or plain fakes |
| booking-adapters | application, domain, Spring JDBC/MVC | JUnit 5, Spring Test, Testcontainers, PostgreSQL driver |
| booking-bootstrap | application, adapters, Spring Boot | Spring context/Boot Test, test DB |
| booking-architecture-tests | No production code to publish | ArchUnit and production modules to inspect |

One way to separate unit tests and integration tests in **Gradle Groovy DSL** (placed in modules running both test types):

~~~groovy
// Example task configuration, after declaring java/JUnit dependencies.
tasks.named('test', Test) {
    useJUnitPlatform()
    exclude '**/*IT.class'
}

tasks.register('integrationTest', Test) {
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform()
    include '**/*IT.class'
    shouldRunAfter tasks.named('test')
}
~~~

This is one configuration option, not a Gradle default. In Maven projects, split using Surefire/Failsafe or appropriate source sets/plugins. Confirm that CI **actually invokes integrationTest**, because creating a task does not automatically run it in every build command. Testcontainers needs an available container runtime on the runner.

### Fixtures Should Belong to Tests and Stay Small

- **Domain fixture:** factories like `confirmedBooking("u-1")` returning valid domain objects without Spring.
- **Use-case fixture:** fakes/spies of `BookingRepository` and expected data versions; never use the JDBC implementation.
- **Persistence fixture:** SQL insert/cleanup or builders creating rows with explicit keys, status, and version.
- **HTTP fixture:** requests with valid and invalid principals/headers/bodies.

Extract shared fixtures into Java test fixtures/test artifacts only when **multiple modules genuinely need them**, with test-scoped dependencies; avoid creating a `CommonTestUtils` module dumping everything together and forcing domain tests to import Spring or adapter types.

Tests must be **independent and repeatable**: each case creates its own data and does not rely on execution order, real wall clocks, or random IDs when unneeded. For databases, clean up data and use production-compatible migrations/schemas; do not assume `@Transactional` test rollback observes real commit bugs.

### Pipeline Recommendations

1. **Pull request — fast:** compile all modules, domain/use-case unit tests, architecture tests.
2. **Pull request or CI with Docker:** adapter ITs and HTTP/controller tests; verify schemas/mappings.
3. **Pre-deploy:** bootstrap wiring, transaction/concurrency tests with production-like config, migrations, and smoke tests.

Do not overuse a heavy `@SpringBootTest` to replace all test levels: it is slow and masks failure boundaries. Conversely, do not run only mock tests and conclude adapters and wiring are right.

## 10. Common Mistakes

| Symptom | Why It Causes Problems | Adjustment |
| --- | --- | --- |
| All tests placed in bootstrap | Hard to tell which layer is responsible; every test pulls Spring | Split tests by module and objective |
| Use-case tests mock `JdbcTemplate` | Tests couple to SQL/framework rather than contract | Mock/fake `BookingRepository` |
| Domain tests require `@SpringBootTest` | Slows execution, hides reversed dependencies | Instantiate domain objects directly |
| Only fake repository tests exist | Fails to verify SQL, mapping, versioning | Add adapter integration tests |
| Using H2 instead of PostgreSQL and assuming equivalence | Dialects, locking, types, and collations can differ | Test against DB with production semantics |
| All ITs share one DB without cleanup | Order-dependent, flaky tests | Seed/clean per test or isolate cleanly |
| Production code imports test fixtures | Inverts build boundaries | Keep fixtures in test scope only |
| Controller test uses fake principal and concludes auth is safe | Skips security filter chain | Add web/security integration tests |
| Transaction tests never actually commit | Misses commit-time failures | Create real transaction boundaries and verify data post-commit |
| Placing ArchUnit in a module that cannot see adapters | Rules can miss dependencies | Test module has full classpath to scan |

**Rule for placing tests:** test **business decisions** in domain/application; test **technology implementations** in adapters; test **dependency wiring** in bootstrap; test **dependency direction** in architecture tests. Avoid repeating the exact same detailed scenario across every layer if it adds no new evidence.

## 11. Practice Exercise

An **ApproveRefund** feature has a `Refund` domain object (only APPROVED when currently REQUESTED), a use case checking staff approval permission, a `RefundRepository` port, a JPA adapter, and an HTTP controller. Do the following:

1. Sketch the **src/main/java** and **src/test/java** structure for the four modules: domain, application, adapters, bootstrap.
2. Write names and objectives for **six tests**: invalid status; missing permission; optimistic lock; JPA mapping; HTTP status; Spring wiring.
3. Indicate which tests use fakes/mocks, which need a real database, and which need a Spring context.
4. Write a rule preventing domain/application from importing JPA, Spring MVC, and adapter packages.
5. Design how CI runs unit tests on every commit, and adapter ITs plus transaction tests in an environment supporting a database.

**Solution guide:** `RefundTest` lives in domain; `ApproveRefundTest` mocks `RefundRepository`; `JpaRefundRepositoryIT` needs a real DB to verify `@Version` and mapping; `ApproveRefundControllerTest` uses MockMvc and a stubbed input boundary; `RefundWiringIT` lives in bootstrap; `DependencyRuleTest` lives in a module seeing production classes across rings. Business tests need no Spring; connection/transaction tests need real configuration.

## Conclusion

**Test structure should mirror the responsibility boundaries of Java code.** Domain and use cases are tested fast with plain objects and fake/mock ports; persistence/HTTP adapters are tested with matching technologies; the composition root is verified via wiring tests; the Dependency Rule is enforced via classpaths/modules and architecture tests.

By separating **test goals, test code locations, and test-scoped dependencies**, we gain both fast feedback when editing business policies and reliable evidence when changing frameworks, databases, or system wiring.
