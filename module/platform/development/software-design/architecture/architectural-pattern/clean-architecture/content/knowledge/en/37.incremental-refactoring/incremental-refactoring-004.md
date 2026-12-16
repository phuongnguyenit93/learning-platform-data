# Separating Business Logic From Framework-Coupled Controllers and Services

## 1. Identifying the Problem Before Refactoring

In legacy Spring MVC applications, controllers often accept requests, validate business rules, access repositories, and build responses. Services are annotated with `@Service`/`@Transactional` and further depend on `JpaRepository`, `WebClient`, `HttpStatus`, or `ObjectMapper`.

Example:

~~~java
@RestController
class EnrollmentController {
    private final EnrollmentService service;

    @PostMapping("/enrollments/{id}/confirm")
    ResponseEntity<?> confirm(@PathVariable UUID id) {
        EnrollmentEntity entity = service.confirm(id);
        return ResponseEntity.ok(entity);
    }
}

@Service
class EnrollmentService {
    private final SpringDataEnrollmentRepository repository;

    @Transactional
    EnrollmentEntity confirm(UUID id) {
        EnrollmentEntity entity = repository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        if (!"PENDING".equals(entity.getStatus())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        }

        entity.setStatus("CONFIRMED");
        return repository.save(entity);
    }
}
~~~

`EnrollmentResponse` and `EnrollmentController` are two public top-level types and should be placed in separate files within the same package. If the project uses a request body, `CreateEnrollmentRequest` is also a separate type validated at the adapter.

Status-checking and transition logic is coupled to HTTP, JPA, and persistence entities. Consequences:
- Rules cannot be tested without pulling in a framework or database.
- Switching from REST to a message consumer may require duplicating business logic.
- Changing the ORM/schema forces the business service to change.
- Controllers bloat and services become a dumping ground for every kind of responsibility.
- Transactions, HTTP errors, and persistence concerns become difficult to separate.

The goal is to place business policy in the domain, use-case orchestration in application, keep frameworks in adapters, and wire implementations at the composition root. Refactor in small steps so each step remains verifiable.

After this lesson, learners will be able to:
- Identify business rules living in framework-coupled controllers/services.
- Extract domain behavior and application use cases.
- Define ports for repositories and transactions.
- Move HTTP/JPA/Spring concerns into adapters.
- Incrementally refactor with characterization, unit, integration, and architecture tests.

## 2. Classify Responsibilities Before Moving Code

Not every line in a controller/service is business logic. Classify them:

| Current Responsibility | Appropriate Location After Refactoring |
| --- | --- |
| Parse path/query/body, HTTP status, headers | Inbound web adapter |
| Validate request format, nulls, syntax | DTO validation in inbound adapter |
| Enrollment status rules | Domain entity/policy |
| Orchestrate entity lookup, invoke behavior, save result | Application use case |
| Transaction manager, JPA, SQL | Outbound persistence adapter |
| HTTP client to external systems | Outbound integration adapter |
| JSON serialization, HTTP error mapping | Web adapter |
| Instantiate and wire implementations | Composition root |

A useful criterion: if a rule still holds when invoked from REST, a batch job, or a message consumer, it does not belong in the controller. If it needs to know about HTTP status codes, SQL columns, or Spring annotations, it is an adapter detail.

## 3. Target Design: Thin Controller, Clear Use Case

Minimal package structure:

~~~text
enrollment
├── domain
│   └── Enrollment.java
├── application
│   ├── port
│   │   ├── in
│   │   │   └── ConfirmEnrollmentUseCase.java
│   │   └── out
│   │       ├── EnrollmentRepository.java
│   │       └── TransactionRunner.java
│   └── usecase
│       └── ConfirmEnrollmentService.java
├── adapter
│   ├── in
│   │   └── rest
│   │       ├── EnrollmentController.java
│   │       ├── ConfirmEnrollmentRequest.java
│   │       └── EnrollmentResponse.java
│   └── out
│       └── persistence
│           ├── EnrollmentRow.java
│           ├── EnrollmentMapper.java
│           └── JpaEnrollmentRepositoryAdapter.java
└── bootstrap
    └── EnrollmentConfiguration.java
~~~

Dependency direction:
- Domain does not import application, Spring, or JPA.
- Application depends on domain and the ports it owns.
- Inbound adapters call input ports.
- Outbound adapters implement output ports.
- Bootstrap knows concrete implementations and wires them together.

This brings the Dependency Rule into the code structure without changing the entire system at once.

## 4. Step 1: Create Characterization Tests Before Moving Code

Before editing, record behavior currently relied upon by clients:
- Endpoint and HTTP method.
- Request/response fields and status codes.
- Behavior when `Enrollment` does not exist.
- Behavior when status is not `PENDING`.
- Side effects and current transaction behavior.
- Error body or error codes consumers depend on.

Example MockMvc characterization test:

~~~java
@WebMvcTest(EnrollmentController.class)
class EnrollmentControllerCharacterizationTest {
    @Autowired MockMvc mvc;
    @MockBean EnrollmentService service;

    @Test
    void confirmingPendingEnrollmentReturnsOk() throws Exception {
        given(service.confirm(any()))
            .willReturn(confirmedEnrollmentEntity());

        mvc.perform(post("/enrollments/{id}/confirm", enrollmentId))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }

    @Test
    void missingEnrollmentReturnsNotFound() throws Exception {
        given(service.confirm(enrollmentId))
            .willThrow(new EnrollmentNotFoundException());

        mvc.perform(post("/enrollments/{id}/confirm", enrollmentId))
            .andExpect(status().isNotFound());
    }
}
~~~

This is an illustrative test: adjust mocks, error handlers, and JSON paths to match the real application. The goal is to lock observable behavior before refactoring, not lock the old implementation structure.

If tests do not exist yet, add tests for critical flows before making changes. Do not change routes, response contracts, and business policies simultaneously in the same refactoring step.

## 5. Step 2: Move State Rules Into the Domain Entity

The domain entity knows nothing about HTTP or ORM:

~~~java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Enrollment {
    public enum Status { PENDING, CONFIRMED, CANCELLED }

    private final UUID id;
    private Status status;
    private Instant confirmedAt;

    private Enrollment(UUID id, Status status, Instant confirmedAt) {
        this.id = Objects.requireNonNull(id);
        this.status = Objects.requireNonNull(status);
        this.confirmedAt = confirmedAt;
        validate();
    }

    public static Enrollment reconstitute(
        UUID id, Status status, Instant confirmedAt
    ) {
        return new Enrollment(id, status, confirmedAt);
    }

    public void confirm(Instant at) {
        if (status != Status.PENDING) {
            throw new IllegalStateException("ENROLLMENT_NOT_PENDING");
        }
        confirmedAt = Objects.requireNonNull(at);
        status = Status.CONFIRMED;
        validate();
    }

    private void validate() {
        if (status == Status.CONFIRMED && confirmedAt == null) {
            throw new IllegalArgumentException("CONFIRMATION_TIME_REQUIRED");
        }
        if (status == Status.PENDING && confirmedAt != null) {
            throw new IllegalArgumentException("PENDING_CANNOT_HAVE_CONFIRMATION");
        }
    }

    public UUID id() { return id; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

The domain entity protects invariants: only a `PENDING` `Enrollment` may be confirmed; `CONFIRMED` status must have a confirmation timestamp.

If the legacy system has other valid states, model them completely before replacing it. Do not silently alter semantics just to make the new code simpler.

## 6. Step 3: Define Input Port and Output Ports

The input port is the use case contract called by controllers or message consumers:

~~~java
package com.acme.enrollment.application.port.in;

import java.time.Instant;
import java.util.UUID;

public interface ConfirmEnrollmentUseCase {
    ConfirmEnrollmentResult execute(ConfirmEnrollmentCommand command);
}

public record ConfirmEnrollmentCommand(UUID enrollmentId) {}

public record ConfirmEnrollmentResult(
    UUID enrollmentId,
    String status,
    Instant confirmedAt
) {}
~~~

The interface, command, and result are separate public top-level types placed in corresponding files under `application/port/in`.

Output ports belong to application because the use case decides what data needs to be read/written and the transaction boundary:

~~~java
package com.acme.enrollment.application.port.out;

import com.acme.enrollment.domain.Enrollment;
import java.util.Optional;
import java.util.UUID;

public interface EnrollmentRepository {
    Optional<Enrollment> findById(UUID id);
    void save(Enrollment enrollment);
}

public interface TransactionRunner {
    <T> T required(java.util.function.Supplier<T> work);
}
~~~

Each public top-level type in the example goes in its own file under the matching package. Application exceptions are also pure Java:

~~~java
package com.acme.enrollment.application;

public final class EnrollmentNotFoundException extends RuntimeException {
    public EnrollmentNotFoundException() {
        super("ENROLLMENT_NOT_FOUND");
    }
}
~~~

Ports describe application needs rather than copying Spring Data APIs. For example, the use case needs `findById`/`save`, not `JpaRepository`, `EntityManager`, or `PageRequest` if the business logic does not require those concepts.

## 7. Step 4: Move Orchestration Into the Application Use Case

Application orchestrates transactions, repositories, and domain behavior:

~~~java
package com.acme.enrollment.application.usecase;

// Imports: application ports and EnrollmentNotFoundException.
import com.acme.enrollment.application.port.in.*;
import com.acme.enrollment.application.port.out.*;
import com.acme.enrollment.application.EnrollmentNotFoundException;
import java.time.Clock;

public final class ConfirmEnrollmentService
    implements ConfirmEnrollmentUseCase {

    private final EnrollmentRepository repository;
    private final TransactionRunner transactions;
    private final Clock clock;

    public ConfirmEnrollmentService(
        EnrollmentRepository repository,
        TransactionRunner transactions,
        Clock clock
    ) {
        this.repository = repository;
        this.transactions = transactions;
        this.clock = clock;
    }

    @Override
    public ConfirmEnrollmentResult execute(
        ConfirmEnrollmentCommand command
    ) {
        return transactions.required(() -> {
            var enrollment = repository.findById(command.enrollmentId())
                .orElseThrow(EnrollmentNotFoundException::new);

            enrollment.confirm(clock.instant());
            repository.save(enrollment);

            return new ConfirmEnrollmentResult(
                enrollment.id(),
                enrollment.status().name(),
                enrollment.confirmedAt()
            );
        });
    }
}
~~~

This service does not need `@Service` or `@Transactional`. Having `Service` in the class name does not make it framework-dependent; what determines coupling is its imports, annotations, and APIs used.

`Clock` is a built-in JDK abstraction, so `Clock.fixed` can be injected in tests. `TransactionRunner` is a port for application to express the boundary; the Spring adapter executes the real transaction.

If a use case calls an external API, consider performing network calls outside the database transaction and using an outbox/workflow when coordinating side effects. Do not hold a DB transaction open while waiting on network calls without a clear reason.

## 8. Step 5: Keep the Controller in the Role of Inbound Adapter

The controller only receives HTTP, maps DTOs to commands, calls the input port, and maps results to responses:

~~~java
package com.acme.enrollment.adapter.in.rest;

import com.acme.enrollment.application.port.in.*;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.time.Instant;
import java.util.UUID;

public record EnrollmentResponse(
    UUID id,
    String status,
    Instant confirmedAt
) {}

@RestController
@RequestMapping("/enrollments")
public class EnrollmentController {
    private final ConfirmEnrollmentUseCase useCase;

    public EnrollmentController(ConfirmEnrollmentUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping("/{id}/confirm")
    public ResponseEntity<EnrollmentResponse> confirm(
        @PathVariable UUID id
    ) {
        var result = useCase.execute(new ConfirmEnrollmentCommand(id));
        var response = new EnrollmentResponse(
            result.enrollmentId(),
            result.status(),
            result.confirmedAt()
        );
        return ResponseEntity.ok(response);
    }
}
~~~

`EnrollmentResponse` and `EnrollmentController` are two public top-level types and should be placed in separate files in the same package. If the API accepts a request body, `CreateEnrollmentRequest` is also a separate type validated at the adapter.

The request body is empty so the example needs no `@RequestBody`; if the existing API accepts a body, create a dedicated request DTO and validate it at the adapter. The controller does not access repositories, call domain constructors to enforce policies, or open transactions itself.

Use `@ControllerAdvice` to map application/domain errors to HTTP:
- `EnrollmentNotFoundException` → 404.
- Invalid transition → 409.
- Request validation error → 400.
- Unexpected infrastructure error → 500 with a response that does not leak internal details.

HTTP status is an adapter concern. The use case should not throw `ResponseStatusException` or return `ResponseEntity`.

## 9. Step 6: Move Persistence and Transactions Into Outbound Adapters

The persistence model can still use JPA, but only inside the adapter:

~~~java
@Entity
@Table(name = "enrollments")
public class EnrollmentRow {
    @Id
    UUID id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    EnrollmentStatusRow status;

    @Column(name = "confirmed_at")
    Instant confirmedAt;

    protected EnrollmentRow() {}
}

enum EnrollmentStatusRow {
    PENDING, CONFIRMED, CANCELLED
}
~~~

Mapper converting between row and domain:

~~~java
final class EnrollmentMapper {
    Enrollment toDomain(EnrollmentRow row) {
        return Enrollment.reconstitute(
            row.id,
            Enrollment.Status.valueOf(row.status.name()),
            row.confirmedAt
        );
    }

    EnrollmentRow toRow(Enrollment domain) {
        var row = new EnrollmentRow();
        row.id = domain.id();
        row.status = EnrollmentStatusRow.valueOf(domain.status().name());
        row.confirmedAt = domain.confirmedAt();
        return row;
    }
}
~~~

JPA repository adapter implementing the port:

~~~java
// SpringDataEnrollmentRepository.java — separate file; imports JpaRepository and UUID.
public interface SpringDataEnrollmentRepository
    extends JpaRepository<EnrollmentRow, UUID> {}

// JpaEnrollmentRepositoryAdapter.java — imports Spring @Repository,
// Optional, UUID, domain Enrollment and application EnrollmentRepository.
@Repository
class JpaEnrollmentRepositoryAdapter implements EnrollmentRepository {
    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    JpaEnrollmentRepositoryAdapter(
        SpringDataEnrollmentRepository jpa,
        EnrollmentMapper mapper
    ) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Enrollment> findById(UUID id) {
        return jpa.findById(id).map(mapper::toDomain);
    }

    @Override
    public void save(Enrollment enrollment) {
        jpa.save(mapper.toRow(enrollment));
    }
}
~~~

`SpringDataEnrollmentRepository` and `JpaEnrollmentRepositoryAdapter` live in separate files. `EnrollmentRow` is a JPA entity; only the persistence adapter may import this type.

Transaction adapter using Spring `TransactionTemplate`:

~~~java
// Imports: TransactionTemplate and java.util.function.Supplier.
@Component
class SpringTransactionRunner implements TransactionRunner {
    private final TransactionTemplate template;

    SpringTransactionRunner(TransactionTemplate template) {
        this.template = template;
    }

    @Override
    public <T> T required(Supplier<T> work) {
        return template.execute(status -> work.get());
    }
}
~~~

The example uses unchecked exceptions for Spring's default rollback behavior. If the application needs checked exceptions, configure corresponding rollback rules. The repository adapter must share the same transaction manager/context as `TransactionRunner`.

## 10. Step 7: Wire at the Composition Root

The composition root is the place that knows both abstractions and implementations:

~~~java
@Configuration
class EnrollmentConfiguration {
    @Bean
    ConfirmEnrollmentUseCase confirmEnrollment(
        EnrollmentRepository repository,
        TransactionRunner transactions,
        Clock clock
    ) {
        return new ConfirmEnrollmentService(repository, transactions, clock);
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

Spring can auto-instantiate adapter beans via `@Repository`/`@Component`. The use case is created in the composition root configuration and receives only ports. Domain/application do not need to import Spring.

You may choose to annotate use cases with `@Component` if framework annotations in application are acceptable. However, when the goal is a pure application layer, wiring in bootstrap keeps boundaries clear and makes changing frameworks easier.

## 11. Testing After Each Extraction Step

### Domain Tests

~~~java
// Imports: JUnit 5 Test/assertions, java.time.Instant,
// java.util.UUID, domain Enrollment.
@Test
void confirmsPendingEnrollment() {
    // id, studentId and courseId are fixed UUID fixtures.
    var enrollment = Enrollment.reconstitute(
        id, Enrollment.Status.PENDING, null
    );

    enrollment.confirm(Instant.parse("2026-02-01T10:00:00Z"));

    assertEquals(Enrollment.Status.CONFIRMED, enrollment.status());
}

@Test
void rejectsConfirmationWhenAlreadyConfirmed() {
    var enrollment = Enrollment.reconstitute(
        id,
        Enrollment.Status.CONFIRMED,
        Instant.parse("2026-02-01T10:00:00Z")
    );

    assertThrows(
        IllegalStateException.class,
        () -> enrollment.confirm(Instant.parse("2026-02-02T10:00:00Z"))
    );
}
~~~

### Use Case Tests With Fake Ports

~~~java
// Imports: JUnit 5 Test/assertions, java.time.Clock/Instant/ZoneOffset,
// java.util.Optional/UUID, application classes and domain Enrollment.
@Test
void confirmsAndPersistsEnrollment() {
    var repository = new FakeEnrollmentRepository(
        Enrollment.reconstitute(id, Enrollment.Status.PENDING, null)
    );
    var clock = Clock.fixed(
        Instant.parse("2026-02-01T10:00:00Z"), ZoneOffset.UTC
    );
    var useCase = new ConfirmEnrollmentService(
        repository, new DirectTransactionRunner(), clock
    );

    var result = useCase.execute(new ConfirmEnrollmentCommand(id));

    assertEquals("CONFIRMED", result.status());
    assertEquals(Instant.parse("2026-02-01T10:00:00Z"), result.confirmedAt());
    assertEquals(Enrollment.Status.CONFIRMED,
        repository.saved().orElseThrow().status());
}

@Test
void returnsNotFoundWhenEnrollmentDoesNotExist() {
    var useCase = new ConfirmEnrollmentService(
        new FakeEnrollmentRepository(),
        new DirectTransactionRunner(),
        Clock.fixed(Instant.EPOCH, ZoneOffset.UTC)
    );

    assertThrows(
        EnrollmentNotFoundException.class,
        () -> useCase.execute(new ConfirmEnrollmentCommand(id))
    );
}
~~~

Fake repository and transaction runner for tests:

~~~java
final class FakeEnrollmentRepository implements EnrollmentRepository {
    private Enrollment current;

    FakeEnrollmentRepository() {}

    FakeEnrollmentRepository(Enrollment initial) {
        current = initial;
    }

    @Override
    public Optional<Enrollment> findById(UUID id) {
        return current != null && current.id().equals(id)
            ? Optional.of(current)
            : Optional.empty();
    }

    @Override
    public void save(Enrollment enrollment) {
        current = enrollment;
    }

    Optional<Enrollment> saved() {
        return Optional.ofNullable(current);
    }
}

final class DirectTransactionRunner implements TransactionRunner {
    @Override
    public <T> T required(Supplier<T> work) {
        return work.get();
    }
}
~~~

`FakeEnrollmentRepository` and `DirectTransactionRunner` are test fixtures; the direct runner does not prove rollback behavior. Unit tests here verify application orchestration and domain behavior.

Test sources must import `Optional`, `UUID`, `Supplier`, `Clock`, `Instant`, `ZoneOffset`, and JUnit 5 assertions. Fixture IDs must be fixed so tests are reproducible.

### Adapter Integration Tests

Use a test database with the same engine as production to verify:
- JPA rows map to domain and back.
- Transactions roll back when writes fail.
- Optimistic locking/unique constraints work.
- Migrations are compatible with the current schema.

### Controller Tests

Use MockMvc to verify routes, validation, HTTP statuses, and response DTOs. Mock the input port so controller tests do not need a database or Spring Data repository.

### Architecture Tests

ArchUnit prevents frameworks and persistence adapters from leaking into inner layers:

~~~java
// Imports: ArchTest, ArchRule, JUnit test runner and static ArchRuleDefinition.noClasses.
@ArchTest
static final ArchRule domain_must_not_depend_on_frameworks =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("org.springframework..", "jakarta.persistence..");

@ArchTest
static final ArchRule controller_must_not_use_persistence_adapter =
    noClasses()
        .that().resideInAPackage("..adapter.in.rest..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter.out.persistence..");
~~~

Rules must adjust package patterns to match the real project. Run them in the build to prevent new code from putting JPA into domain or letting controllers call repository adapters directly.

## 12. Refactor in Small Slices, Not a Full Rewrite

A safe sequence:

1. **Measure current behavior:** add characterization tests for endpoints and error contracts.
2. **Extract transport DTOs:** stop binding/serializing JPA entities directly.
3. **Move business rules into domain:** extract methods while keeping semantics unchanged.
4. **Define input/output ports:** specify the use case and required dependencies.
5. **Move orchestration:** create a pure use case, tested with fakes.
6. **Wrap persistence:** implement the repository port and mapper in an adapter.
7. **Place the transaction boundary:** verify all writes requiring atomicity share one transaction.
8. **Switch wiring:** wire everything at the composition root.
9. **Remove legacy code:** delete duplicated business rules and unneeded framework dependencies.
10. **Add architecture rules:** prevent controllers from accessing persistence and domain/application from importing frameworks.

If multiple controllers or message consumers call the legacy service, you can keep a temporary facade that merely delegates to the use case. Migrate callers batch by batch, then remove the facade. Never maintain business rules in two places simultaneously.

After each step, run the appropriate tests and review the diff. Keep route/API contracts stable unless there is a separate requirement to change them.

## 13. Anti-Patterns and Checklist

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Only renaming `Service` to `UseCase` | Framework coupling remains | Remove infrastructure imports/annotations from application |
| Moving all controller code into a new service | Only changes location without separating responsibilities | Classify transport, policy, orchestration, and persistence |
| Use case returning `ResponseEntity` | Application depends on HTTP | Return an application result |
| Domain entity carrying `@Entity`/`@JsonProperty` | ORM/API coupling | Separate persistence model and DTOs |
| Application calling `JpaRepository` | Dependency Rule is inverted | Output port owned by application |
| Controller calling repository to check policy | Scattered business rules | Call the input port |
| Placing transactions arbitrarily across layers | Unclear atomicity | One clear boundary via `TransactionRunner` |
| Rewriting endpoints at the same time as refactoring | Hard to distinguish regressions | Characterization tests and small changes |
| Keeping a legacy facade indefinitely | Two execution paths coexist | Set a milestone to delete the facade after migration |

Review checklist:
- Does the controller handle only HTTP and DTO mapping?
- Do business invariants live in the domain?
- Does the use case orchestrate via ports without importing frameworks?
- Does the persistence adapter map row ↔ domain?
- Does the transaction boundary cover all changes requiring atomicity?
- Is the composition root where implementations are wired?
- Do characterization tests preserve legacy behavior?
- Do domain/use case tests run without a Spring context?
- Do adapter integration tests verify real transactions and mappings?
- Is legacy code/facade removed once callers have migrated?

## 14. Summary

Separating business logic from framework-coupled controllers and services is the process of moving each responsibility to its rightful boundary. Controllers receive requests and return responses; domain holds invariants; application use cases orchestrate; adapters implement persistence/integration ports; the composition root wires frameworks.

Start with characterization tests, extract DTOs and domain behavior, and move one use case at a time onto application ports. Each step requires corresponding tests to preserve behavior and avoid uncontrolled big-bang refactoring.

**The goal is not to create more classes. The goal is so business policy can change and be tested without changing controllers, ORMs, or frameworks.**
