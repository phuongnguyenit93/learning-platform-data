# Completing Domain, Use Case, Adapter, and Dependency Rule Tests for the Case Study

## Objectives

In this practical exercise, we complete a course enrollment confirmation flow following Clean Architecture. After this lesson, you will be able to:

- Test entity invariants without any framework.
- Test use cases through input ports and fake output ports.
- Test persistence adapters against a real test database.
- Use architecture tests to prevent dependencies from pointing in the wrong direction.
- Wire layers via the composition root and choose the right test scope for each boundary.

## 1. Problem Statement: Confirming Course Enrollment

A learner enrolls in a course and starts with status `PENDING`. The system confirms the enrollment only after payment has been recorded. An enrollment can be confirmed only once.

Rules to enforce:

1. Only a `PENDING` enrollment may transition to `CONFIRMED`.
2. The use case must look up the enrollment within the matching tenant.
3. If unpaid, do not change status and do not save.
4. If payment is valid, record the confirmation timestamp and save the enrollment.
5. Never let entities or use cases depend on Spring, JDBC, ORM, or HTTP clients.

We test the same flow across four boundaries: domain, application/use case, persistence adapter, and dependency architecture.

## 2. Domain: Keep Invariants in the Entity

The entity contains only domain data and behavior. It knows nothing about databases or external payment status.

~~~java
// domain/Enrollment.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public final class Enrollment {
    public enum Status { PENDING, CONFIRMED, CANCELLED }

    private final String id;
    private final String tenantId;
    private final String learnerId;
    private final String courseId;
    private final String paymentReference;
    private Status status;
    private Instant confirmedAt;

    public Enrollment(
        String id, String tenantId, String learnerId,
        String courseId, String paymentReference
    ) {
        this(id, tenantId, learnerId, courseId, paymentReference,
            Status.PENDING, null);
    }

    private Enrollment(
        String id, String tenantId, String learnerId,
        String courseId, String paymentReference,
        Status status, Instant confirmedAt
    ) {
        this.id = requireText(id);
        this.tenantId = requireText(tenantId);
        this.learnerId = requireText(learnerId);
        this.courseId = requireText(courseId);
        this.paymentReference = requireText(paymentReference);
        this.status = Objects.requireNonNull(status);
        if ((status == Status.CONFIRMED) != (confirmedAt != null)) {
            throw new IllegalArgumentException("INVALID_CONFIRMATION_STATE");
        }
        this.confirmedAt = confirmedAt;
    }

    public static Enrollment reconstitute(
        String id, String tenantId, String learnerId,
        String courseId, String paymentReference,
        Status status, Instant confirmedAt
    ) {
        return new Enrollment(
            id, tenantId, learnerId, courseId, paymentReference,
            status, confirmedAt
        );
    }

    public void confirm(Instant now) {
        Objects.requireNonNull(now);
        if (status != Status.PENDING) {
            throw new IllegalStateException("ENROLLMENT_NOT_PENDING");
        }
        status = Status.CONFIRMED;
        confirmedAt = now;
    }

    private static String requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("REQUIRED_VALUE");
        }
        return value;
    }

    public String id() { return id; }
    public String tenantId() { return tenantId; }
    public String learnerId() { return learnerId; }
    public String courseId() { return courseId; }
    public String paymentReference() { return paymentReference; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

The `reconstitute` factory is used when the adapter restores the aggregate from persistence. It checks consistency between `status` and `confirmedAt` so corrupted data cannot silently instantiate an entity with broken invariants.

### Domain Tests

~~~java
import example.domain.Enrollment;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EnrollmentTest {
    @Test
    void confirmsPendingEnrollmentAndRecordsTime() {
        var enrollment = new Enrollment(
            "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
        );
        var now = Instant.parse("2026-12-10T09:00:00Z");

        enrollment.confirm(now);

        assertEquals(Enrollment.Status.CONFIRMED, enrollment.status());
        assertEquals(now, enrollment.confirmedAt());
    }

    @Test
    void cannotConfirmTwice() {
        var enrollment = new Enrollment(
            "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
        );
        enrollment.confirm(Instant.EPOCH);

        assertThrows(
            IllegalStateException.class,
            () -> enrollment.confirm(Instant.EPOCH.plusSeconds(1))
        );
    }

    @Test
    void rejectsInconsistentRestoredState() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Enrollment.reconstitute(
                "en-1", "tenant-1", "learner-1", "course-1", "pay-1",
                Enrollment.Status.CONFIRMED, null
            )
        );
    }
}
~~~

Domain tests do not spin up Spring, a database, or a mock repository. They directly verify the aggregate's invariants.

## 3. Application: Define Ports and Orchestrate the Use Case

The use case needs to read/write enrollments and query payment status. Application owns these interfaces:

~~~java
// application/EnrollmentRepository.java
package example.application;

import example.domain.Enrollment;
import java.util.Optional;

public interface EnrollmentRepository {
    Optional<Enrollment> findById(String tenantId, String enrollmentId);
    void save(Enrollment enrollment);
}

// application/PaymentStatusReader.java
package example.application;

public interface PaymentStatusReader {
    boolean isPaid(String paymentReference);
}

// application/ConfirmEnrollmentCommand.java
package example.application;

public record ConfirmEnrollmentCommand(
    String tenantId, String enrollmentId
) {}

// application/ConfirmEnrollmentResult.java
package example.application;

public sealed interface ConfirmEnrollmentResult
    permits ConfirmEnrollmentResult.Confirmed,
            ConfirmEnrollmentResult.NotFound,
            ConfirmEnrollmentResult.PaymentPending,
            ConfirmEnrollmentResult.Rejected {
    record Confirmed(String enrollmentId) implements ConfirmEnrollmentResult {}
    record NotFound() implements ConfirmEnrollmentResult {}
    record PaymentPending() implements ConfirmEnrollmentResult {}
    record Rejected(Reason reason) implements ConfirmEnrollmentResult {}

    enum Reason { ALREADY_FINAL }
}
~~~

The use case uses an injected `Clock` so the confirmation timestamp can be tested deterministically:

~~~java
// application/ConfirmEnrollmentInputPort.java
package example.application;

public interface ConfirmEnrollmentInputPort {
    ConfirmEnrollmentResult execute(ConfirmEnrollmentCommand command);
}

// application/ConfirmEnrollmentUseCase.java
package example.application;

import example.domain.Enrollment;
import java.time.Clock;
import java.util.Objects;

public final class ConfirmEnrollmentUseCase
        implements ConfirmEnrollmentInputPort {
    private final EnrollmentRepository enrollments;
    private final PaymentStatusReader payments;
    private final Clock clock;

    public ConfirmEnrollmentUseCase(
        EnrollmentRepository enrollments,
        PaymentStatusReader payments,
        Clock clock
    ) {
        this.enrollments = Objects.requireNonNull(enrollments);
        this.payments = Objects.requireNonNull(payments);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public ConfirmEnrollmentResult execute(
        ConfirmEnrollmentCommand command
    ) {
        var found = enrollments.findById(
            command.tenantId(), command.enrollmentId()
        );
        if (found.isEmpty()) return new ConfirmEnrollmentResult.NotFound();

        Enrollment enrollment = found.orElseThrow();
        if (enrollment.status() != Enrollment.Status.PENDING) {
            return new ConfirmEnrollmentResult.Rejected(
                ConfirmEnrollmentResult.Reason.ALREADY_FINAL
            );
        }
        if (!payments.isPaid(enrollment.paymentReference())) {
            return new ConfirmEnrollmentResult.PaymentPending();
        }

        enrollment.confirm(clock.instant());
        enrollments.save(enrollment);
        return new ConfirmEnrollmentResult.Confirmed(enrollment.id());
    }
}
~~~

The use case does not know whether the payment provider uses REST, messaging, or an SDK. Adapters must translate transport failures into appropriate application errors; provider errors must never be disguised as `PaymentPending`. In systems with concurrent requests, persistence needs optimistic locking or conditional updates to stop two requests from confirming the same record together.

### Use-Case Tests with Fake Output Ports

~~~java
import example.application.*;
import example.domain.Enrollment;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmEnrollmentUseCaseTest {
    static final class FakeEnrollments implements EnrollmentRepository {
        Enrollment stored;
        int saves;

        FakeEnrollments(Enrollment stored) { this.stored = stored; }

        @Override
        public Optional<Enrollment> findById(String tenant, String id) {
            if (stored == null || !stored.tenantId().equals(tenant)
                    || !stored.id().equals(id)) {
                return Optional.empty();
            }
            return Optional.of(stored);
        }

        @Override
        public void save(Enrollment enrollment) {
            saves++;
            stored = enrollment;
        }
    }

    private ConfirmEnrollmentInputPort useCase(
        FakeEnrollments repository, boolean paid
    ) {
        return new ConfirmEnrollmentUseCase(
            repository, reference -> paid,
            Clock.fixed(
                Instant.parse("2026-12-10T09:00:00Z"), ZoneOffset.UTC
            )
        );
    }

    private Enrollment pending() {
        return new Enrollment(
            "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
        );
    }

    @Test
    void confirmsAndPersistsWhenPaymentIsPaid() {
        var repository = new FakeEnrollments(pending());
        var input = useCase(repository, true);

        var result = input.execute(
            new ConfirmEnrollmentCommand("tenant-1", "en-1")
        );

        assertEquals(
            new ConfirmEnrollmentResult.Confirmed("en-1"), result
        );
        assertEquals(1, repository.saves);
        assertEquals(Enrollment.Status.CONFIRMED, repository.stored.status());
        assertEquals(
            Instant.parse("2026-12-10T09:00:00Z"),
            repository.stored.confirmedAt()
        );
    }

    @Test
    void pendingPaymentDoesNotPersistConfirmation() {
        var repository = new FakeEnrollments(pending());
        var input = useCase(repository, false);

        var result = input.execute(
            new ConfirmEnrollmentCommand("tenant-1", "en-1")
        );

        assertEquals(new ConfirmEnrollmentResult.PaymentPending(), result);
        assertEquals(0, repository.saves);
        assertEquals(Enrollment.Status.PENDING, repository.stored.status());
    }

    @Test
    void alreadyConfirmedEnrollmentIsRejectedWithoutCallingPaymentProvider() {
        var confirmed = pending();
        confirmed.confirm(Instant.EPOCH);
        var repository = new FakeEnrollments(confirmed);
        int[] paymentCalls = {0};
        PaymentStatusReader payments = reference -> {
            paymentCalls[0]++;
            return true;
        };
        var input = new ConfirmEnrollmentUseCase(
            repository, payments, Clock.systemUTC()
        );

        var result = input.execute(
            new ConfirmEnrollmentCommand("tenant-1", "en-1")
        );

        assertEquals(
            new ConfirmEnrollmentResult.Rejected(
                ConfirmEnrollmentResult.Reason.ALREADY_FINAL
            ),
            result
        );
        assertEquals(0, paymentCalls[0]);
        assertEquals(0, repository.saves);
    }

    @Test
    void missingEnrollmentDoesNotCallPaymentProvider() {
        var repository = new FakeEnrollments(null);
        int[] paymentCalls = {0};
        PaymentStatusReader payments = reference -> {
            paymentCalls[0]++;
            return true;
        };
        var input = new ConfirmEnrollmentUseCase(
            repository, payments, Clock.systemUTC()
        );

        var result = input.execute(
            new ConfirmEnrollmentCommand("tenant-1", "missing")
        );

        assertEquals(new ConfirmEnrollmentResult.NotFound(), result);
        assertEquals(0, paymentCalls[0]);
        assertEquals(0, repository.saves);
    }
}
~~~

These tests verify business outcomes, orchestration order where needed, and that no write occurs when payment is incomplete or the enrollment does not exist. A fixed `Clock` keeps timestamp assertions independent of the CI runner's system clock.

## 4. Persistence Adapter: Test Mapping with H2

The JDBC adapter is an infrastructure detail implementing `EnrollmentRepository`. It translates rows into aggregates and back:

~~~java
// adapter/persistence/JdbcEnrollmentRepositoryAdapter.java
package example.adapter.persistence;

import example.application.EnrollmentRepository;
import example.domain.Enrollment;
import org.springframework.jdbc.core.JdbcTemplate;
import java.sql.Timestamp;
import java.util.Optional;

public final class JdbcEnrollmentRepositoryAdapter
        implements EnrollmentRepository {
    private final JdbcTemplate jdbc;

    public JdbcEnrollmentRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<Enrollment> findById(String tenantId, String id) {
        var rows = jdbc.query(
            """
            SELECT id, tenant_id, learner_id, course_id, payment_reference,
                   status, confirmed_at
            FROM enrollments
            WHERE tenant_id = ? AND id = ?
            """,
            (rs, rowNum) -> {
                Timestamp confirmed = rs.getTimestamp("confirmed_at");
                return Enrollment.reconstitute(
                    rs.getString("id"),
                    rs.getString("tenant_id"),
                    rs.getString("learner_id"),
                    rs.getString("course_id"),
                    rs.getString("payment_reference"),
                    Enrollment.Status.valueOf(rs.getString("status")),
                    confirmed == null ? null : confirmed.toInstant()
                );
            },
            tenantId, id
        );
        return rows.stream().findFirst();
    }

    @Override
    public void save(Enrollment enrollment) {
        Timestamp confirmed = enrollment.confirmedAt() == null
            ? null : Timestamp.from(enrollment.confirmedAt());
        int updated = jdbc.update(
            """
            UPDATE enrollments
            SET status = ?, confirmed_at = ?
            WHERE tenant_id = ? AND id = ? AND status = 'PENDING'
            """,
            enrollment.status().name(), confirmed,
            enrollment.tenantId(), enrollment.id()
        );
        if (updated != 1) {
            throw new IllegalStateException("ENROLLMENT_WRITE_CONFLICT");
        }
    }
}
~~~

The `status` condition in the `UPDATE` acts as a concurrency guard: if two requests both read `PENDING`, only the first updates a row. A real application should map conflicts to an intentional application error and consider a version column if multiple update types exist.

### Adapter Integration Test

Use H2 to test SQL, tenant scoping, and timestamp mapping. Example using a Spring Boot JDBC test slice:

~~~java
import example.application.EnrollmentRepository;
import example.adapter.persistence.JdbcEnrollmentRepositoryAdapter;
import example.domain.Enrollment;
import java.sql.Timestamp;
import java.time.Instant;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.*;

@JdbcTest
@Import(JdbcEnrollmentRepositoryAdapter.class)
class JdbcEnrollmentRepositoryAdapterTest {
    @Autowired JdbcTemplate jdbc;
    @Autowired EnrollmentRepository repository;

    @BeforeEach
    void createSchemaAndRow() {
        jdbc.execute("DROP TABLE IF EXISTS enrollments");
        jdbc.execute("""
            CREATE TABLE enrollments (
                id VARCHAR(40) NOT NULL,
                tenant_id VARCHAR(40) NOT NULL,
                learner_id VARCHAR(40) NOT NULL,
                course_id VARCHAR(40) NOT NULL,
                payment_reference VARCHAR(80) NOT NULL,
                status VARCHAR(20) NOT NULL,
                confirmed_at TIMESTAMP NULL,
                PRIMARY KEY (tenant_id, id)
            )
            """);
        jdbc.update("""
            INSERT INTO enrollments
                (id, tenant_id, learner_id, course_id, payment_reference,
                 status, confirmed_at)
            VALUES (?, ?, ?, ?, ?, 'PENDING', NULL)
            """,
            "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
        );
    }

    @Test
    void loadsDomainAndPersistsConfirmation() {
        var enrollment = repository.findById("tenant-1", "en-1")
            .orElseThrow();
        var confirmedAt = Instant.parse("2026-12-10T09:00:00Z");
        enrollment.confirm(confirmedAt);

        repository.save(enrollment);

        var row = jdbc.queryForMap(
            "SELECT status, confirmed_at FROM enrollments " +
            "WHERE tenant_id = ? AND id = ?",
            "tenant-1", "en-1"
        );
        assertEquals("CONFIRMED", row.get("status"));
        assertEquals(
            confirmedAt,
            ((Timestamp) row.get("confirmed_at")).toInstant()
        );
    }

    @Test
    void doesNotReadEnrollmentFromAnotherTenant() {
        assertTrue(repository.findById("tenant-2", "en-1").isEmpty());
    }

    @Test
    void rejectsWriteWhenAnotherTransactionChangedTheStatus() {
        var enrollment = repository.findById("tenant-1", "en-1")
            .orElseThrow();
        enrollment.confirm(Instant.parse("2026-12-10T09:00:00Z"));
        jdbc.update(
            "UPDATE enrollments SET status = 'CANCELLED' " +
            "WHERE tenant_id = ? AND id = ?",
            "tenant-1", "en-1"
        );

        assertThrows(
            IllegalStateException.class,
            () -> repository.save(enrollment)
        );
    }
}
~~~

This test runs the real adapter and H2 database without mocking `JdbcTemplate`. It verifies mapping and SQL tenant scoping; it does not prove production database transactions or payment provider behaviors. Those boundaries require their own integration tests.

## 5. Dependency Rule: Turn Dependency Direction into Tests

Organize packages by role, for example:

~~~text
example/
  domain/
  application/
  adapter/
    persistence/
    payment/
    web/
  bootstrap/
~~~

`domain` does not depend on `application`, `adapter`, or frameworks. `application` may depend on `domain` and standard Java libraries, yet never on adapters or frameworks. `adapter` is allowed to depend on `application`/`domain` and the technologies it implements.

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "example")
class DependencyRuleTest {
    @ArchTest
    static final ArchRule domainDoesNotDependOutward =
        noClasses()
            .that().resideInAPackage("example.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "example.application..",
                "example.adapter..",
                "org.springframework..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final ArchRule applicationDoesNotDependOnAdaptersOrFramework =
        noClasses()
            .that().resideInAPackage("example.application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "example.adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "java.sql..",
                "java.net.http.."
            );
}
~~~

If the project uses a different package prefix or framework, update the rules to match the actual structure. Do not add broad exemptions just to make tests pass; every exemption needs a clear reason and an owner.

## 6. Wire Layers at the Composition Root

The composition root is the only place that knows both the use case and the concrete implementations:

~~~groovy
// Gradle test dependencies; versions can be managed by the Spring Boot BOM.
testImplementation("org.springframework.boot:spring-boot-starter-test")
testImplementation("com.tngtech.archunit:archunit-junit5:" + archunitVersion)
testRuntimeOnly("com.h2database:h2")
~~~

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Clock;

@Configuration
class EnrollmentConfiguration {
    @Bean
    ConfirmEnrollmentInputPort confirmEnrollment(
        EnrollmentRepository repository,
        PaymentStatusReader payments,
        Clock clock
    ) {
        return new ConfirmEnrollmentUseCase(repository, payments, clock);
    }
}
~~~

Adapter beans are configured separately: `JdbcEnrollmentRepositoryAdapter` receives `JdbcTemplate`; `HttpPaymentStatusAdapter` receives an HTTP client. Application does not instantiate adapters itself. In use-case tests, pass fakes directly; in integration tests, the composition root wires real adapters.

## 7. Test Matrix and Execution Order

| Test Layer | What It Proves | Dependencies |
| --- | --- | --- |
| Domain unit | State transitions and invariants | JUnit, no framework |
| Use-case unit | Business outcomes, port calls, and no writes on rejection | Fake ports, fixed `Clock` |
| Adapter integration | SQL, mapping, tenant scope, concurrency guard | H2/JDBC or test DB |
| Dependency architecture | Domain/application do not depend on outer rings | ArchUnit |
| Composition/e2e | Wiring and real end-to-end flow across adapters | Spring context, test environment |

Run the fast suite (domain/use case/architecture) on every change; run adapter integration when modifying persistence/payment adapters; run end-to-end tests for critical release flows. When a suite fails, identify the failing boundary before editing tests.

## 8. Exercise Completion Checklist

- [ ] Entity protects its invariants and imports no framework.
- [ ] Use case exposes an input port and depends only on application-owned output ports.
- [ ] Every key business branch has assertions on both result and side effects.
- [ ] `Clock`, IDs, and test data are deterministic.
- [ ] Persistence adapter maps rows/domain objects and filters by tenant.
- [ ] Adapter tests use a real test database rather than mocking the JDBC adapter itself.
- [ ] Dependency Rule has architecture tests running in CI.
- [ ] Composition root is where concrete implementations are wired.
- [ ] Test matrix states the evidence and limits of each test layer.

## Key Takeaways

**A complete Clean Architecture exercise must prove domain behavior, use case orchestration, adapter translation, and dependency direction.** Domain tests protect invariants; use-case tests protect policies; adapter integration tests protect mapping/technology; ArchUnit protects the Dependency Rule.

When all four layers of evidence pass, you have a solid basis for swapping persistence, payment providers, or inbound adapters without rewriting enrollment confirmation policy.
