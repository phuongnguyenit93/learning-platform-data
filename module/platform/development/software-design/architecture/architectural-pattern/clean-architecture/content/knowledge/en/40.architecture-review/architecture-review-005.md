# Checking Clear Responsibilities for Composition Root, Transactions, Authorization, and Errors

## 1. Architecture Reviews Must Also Inspect the Runtime Execution Path

A system can have `domain`, `application`, and `adapter` packages that match the diagram yet still be broken at runtime: the composition root wires the wrong implementation, transactions do not wrap operations that must be atomic, controllers trust client-submitted data for authorization decisions, or the domain throws HTTP exceptions.

A Clean Architecture review must examine four questions:

1. **Composition root:** who constructs the object graph and selects implementations?
2. **Transaction:** which use case owns the atomic boundary, and which data commits together?
3. **Authorization:** who authenticates identity, and who decides whether an actor is allowed to perform an action on a resource?
4. **Error handling:** which layer classifies errors, and which layer translates errors into external protocols?

These responsibilities are related, yet they must not be collapsed into a single class. For example, a confirm-enrollment use case must orchestrate reading the `Enrollment`, checking permissions, enforcing invariants, persisting state, and recording an event. Spring, HTTP, JPA, and the database only provide execution mechanisms in the adapters.

After this lesson, learners can review a use-case flow from entry point to persistence, detect wiring/transaction/security/error leakage, and propose tests proving the boundaries work correctly.

## 2. Composition Root: Where the Dependency Graph Is Assembled

The composition root is the outermost point of the application, where abstractions are wired to concrete implementations. It typically resides in the bootstrap/configuration of the executable application.

Example structure:

~~~text
enrollment
├── domain
├── application
│   ├── port/in
│   ├── port/out
│   └── usecase
├── adapter
│   ├── in/rest
│   └── out
│       ├── persistence
│       └── messaging
└── bootstrap
~~~

Dependency direction still points inward:
- Domain knows nothing about Spring, HTTP, JPA, or message brokers.
- Application defines input/output ports and orchestrates use cases.
- Adapters depend on application ports and translate infrastructure details.
- Bootstrap is allowed to know both abstractions and implementations to assemble them.

The composition root should do the following:
- Select adapters based on environment configuration.
- Initialize connection pools, HTTP clients, serializers, and clocks.
- Configure the transaction manager and dependency injection.
- Wire input ports to use cases and output ports to adapters.
- Fail fast when required configuration is missing or multiple ambiguous implementations exist.

It should not contain business rules, decide `Enrollment` states, query repositories arbitrarily, or turn into a service locator where every component looks up its own dependencies.

## 3. Wiring Example at Bootstrap

The application layer owns the ports:

~~~java
public interface EnrollmentRepository {
    Optional<Enrollment> findById(UUID id);
    void save(Enrollment enrollment);
}

public interface EnrollmentEventOutbox {
    void append(EnrollmentConfirmed event);
}

public interface TransactionRunner {
    <T> T required(Supplier<T> work);
}
~~~

The remaining contracts belong to application/domain; place each public type in its own file and import the corresponding Java types:

~~~java
public interface ConfirmEnrollmentUseCase {
    ConfirmEnrollmentResult execute(ConfirmEnrollmentCommand command);
}

public record ConfirmEnrollmentCommand(UUID enrollmentId, UUID actorId) {}

public record ConfirmEnrollmentResult(
    UUID enrollmentId,
    Enrollment.Status status
) {
    public static ConfirmEnrollmentResult from(Enrollment enrollment) {
        return new ConfirmEnrollmentResult(enrollment.id(), enrollment.status());
    }
}

public record EnrollmentConfirmed(UUID enrollmentId) {}

public final class EnrollmentNotFoundException extends RuntimeException {}
public final class EnrollmentAccessDeniedException extends RuntimeException {}
public final class EnrollmentConflictException extends RuntimeException {}
public final class DependencyUnavailableException extends RuntimeException {}
~~~

The use case accepts only the required ports and policies:

~~~java
public final class ConfirmEnrollmentService
    implements ConfirmEnrollmentUseCase {

    private final EnrollmentRepository enrollments;
    private final EnrollmentEventOutbox outbox;
    private final TransactionRunner transactions;
    private final EnrollmentAccessPolicy access;
    private final Clock clock;

    public ConfirmEnrollmentService(
        EnrollmentRepository enrollments,
        EnrollmentEventOutbox outbox,
        TransactionRunner transactions,
        EnrollmentAccessPolicy access,
        Clock clock
    ) {
        this.enrollments = enrollments;
        this.outbox = outbox;
        this.transactions = transactions;
        this.access = access;
        this.clock = clock;
    }

    @Override
    public ConfirmEnrollmentResult execute(ConfirmEnrollmentCommand command) {
        return transactions.required(() -> {
            Enrollment enrollment = enrollments.findById(command.enrollmentId())
                .orElseThrow(EnrollmentNotFoundException::new);

            access.ensureCanConfirm(command.actorId(), enrollment);
            enrollment.confirm(clock.instant());
            enrollments.save(enrollment);
            outbox.append(new EnrollmentConfirmed(enrollment.id()));

            return ConfirmEnrollmentResult.from(enrollment);
        });
    }
}
~~~

Bootstrap wires the implementations:

~~~java
@Configuration
class EnrollmentCompositionRoot {
    @Bean
    ConfirmEnrollmentUseCase confirmEnrollmentUseCase(
        EnrollmentRepository enrollments,
        EnrollmentEventOutbox outbox,
        TransactionRunner transactions,
        EnrollmentAccessPolicy access,
        Clock clock
    ) {
        return new ConfirmEnrollmentService(
            enrollments, outbox, transactions, access, clock
        );
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

Persistence, outbox, and transaction runner adapters are registered as separate beans, for example using `@Repository`/`@Component` or explicit `@Bean` methods. The configuration must ensure only one matching implementation exists per port, or select an implementation explicitly via qualifiers/profiles.

Reviewing the composition root:
- Are concrete implementations visible only in bootstrap/configuration?
- Is any adapter instantiated manually inside a controller or use case?
- Are there circular dependencies or multiple beans implementing the same port without an explicit selection?
- Do tests and production wire the same contracts while deliberately swapping adapters?
- Does missing endpoint/credential configuration make the application fail fast rather than failing later?

## 4. Transaction Boundaries Belong to Use Cases

A transaction must encompass a unit of business work that needs to be atomic. For instance, confirming an enrollment and writing an event to the outbox must commit together or roll back together. If saving `Enrollment` succeeds while writing to the outbox fails, the system might never emit the event; if the event is published first and the database transaction later rolls back, consumers might observe an event with no corresponding state.

In the example, the use case opens a transaction via `TransactionRunner`. The persistence adapter and outbox adapter share the same transaction manager/database transaction. Both write data within the same local transaction.

A Spring adapter can implement the port using `TransactionTemplate`:

~~~java
@Component
public final class SpringTransactionRunner implements TransactionRunner {
    private final TransactionTemplate template;

    public SpringTransactionRunner(TransactionTemplate template) {
        this.template = template;
    }

    @Override
    public <T> T required(Supplier<T> work) {
        return template.execute(status -> work.get());
    }
}
~~~

By default, Spring rolls back transactions on unchecked exceptions. If you use checked exceptions or custom rollback rules, configure and test the semantics explicitly. Never swallow an exception inside a transaction and return a success result.

The example using `Supplier` requires importing `java.util.function.Supplier`; the Java snippets in this lesson are split across their corresponding files and packages.

Some systems choose to place `@Transactional` on application services to reduce abstraction. That is a trade-off that couples the application layer to Spring; if the goal is framework-free use cases, put transaction orchestration behind a port and adapter as shown above. Whichever option you choose, the transaction boundary must be defined at the use-case level, not scattered arbitrarily across controllers and individual repository methods.

## 5. What Should and Should Not Be Inside a Transaction?

| Operation | Usually Inside DB Transaction? | Reason |
| --- | --- | --- |
| Reading `Enrollment` to confirm | Yes | Must be consistent with the state change |
| Updating `Enrollment` status | Yes | Core business state change |
| Writing outbox row in the same database | Yes | Guarantees state and event record atomicity |
| Calling HTTP to Billing | Should not hold transaction open | Network introduces timeouts, latency, and partial failures |
| Publishing directly to a broker | Not atomic with a standard DB transaction | Requires outbox/relay |
| Sending email | No | External side effect; handle after commit |

When coordinating across multiple services, each service commits its own local transaction; workflows use outbox/inbox, idempotency, and Sagas/process managers when appropriate. Do not assume a single database transaction can span HTTP calls or message brokers.

Concurrency must also be considered: two requests confirming the same `Enrollment` can read the `PENDING` state simultaneously. Use optimistic locking/versioning, row locks, or conditional updates to guarantee only one state transition succeeds. In-memory domain invariants alone do not solve race conditions between concurrent transactions.

## 6. Testing Transactions and Atomicity

Unit tests can verify that a use case invokes the transaction runner, but they do not prove real database rollback. Integration tests with a real transaction manager and database adapters are required.

Conceptual test example:

~~~java
@Test
void enrollmentAndOutboxRollbackTogether() {
    seedPendingEnrollment(enrollmentId);

    assertThrows(TestFailure.class, () ->
        transactionRunner.required(() -> {
            enrollmentRepository.save(confirmedEnrollment(enrollmentId));
            outbox.append(new EnrollmentConfirmed(enrollmentId));
            throw new TestFailure();
        })
    );

    assertEquals(
        Enrollment.Status.PENDING,
        enrollmentRepository.findById(enrollmentId).orElseThrow().status()
    );
    assertEquals(0, outbox.countByEnrollmentId(enrollmentId));
}
~~~

This test must run with both adapters sharing the same database and transaction manager. If the outbox resides in a different database or transaction manager, rolling back together is not guaranteed and a separate consistency design is needed.

Add concurrency tests to verify that two simultaneous confirm commands do not produce two business events or overwrite state. For outbox relays, verify that events can be replayed while consumers handle them idempotently.

## 7. Distinguishing Authentication from Authorization

**Authentication** answers "who is calling?" It is typically handled in inbound adapters/security middleware by verifying sessions, tokens, certificates, or API keys and constructing a trusted principal.

**Authorization** answers "is this actor permitted to perform this action on this specific resource?" That decision must live in an appropriate application/domain policy so all entry points enforce it—including REST, message consumers, schedulers, and batch jobs.

Correct flow:
1. Security adapter verifies credentials.
2. Adapter builds an actor identity from the authenticated principal.
3. Controller passes the actor identity into the application command.
4. Use case loads the resource and calls the authorization policy.
5. Domain enforces the action's invariants once authorized.

Never take `actorId`, `role`, or `isAdmin` from a request body and trust it as an authenticated identity. Clients may supply only the business data they are permitted to submit; identity comes from a trusted security context.

## 8. Authorization Example at the Application Boundary

The command carries the actor identity determined by the inbound adapter:

~~~java
public record ConfirmEnrollmentCommand(
    UUID enrollmentId,
    UUID actorId
) {}
~~~

The controller extracts the actor from the principal:

~~~java
@PostMapping("/{id}/confirm")
ResponseEntity<EnrollmentResponse> confirm(
    @PathVariable UUID id,
    @AuthenticationPrincipal AppPrincipal principal
) {
    var result = useCase.execute(
        new ConfirmEnrollmentCommand(id, principal.userId())
    );
    return ResponseEntity.ok(EnrollmentResponse.from(result));
}
~~~

The application policy decides permission on the resource:

~~~java
public final class EnrollmentAccessPolicy {
    public void ensureCanConfirm(UUID actorId, Enrollment enrollment) {
        boolean owner = enrollment.studentId().equals(actorId);
        boolean coordinator = enrollment.coordinatorId().equals(actorId);

        if (!owner && !coordinator) {
            throw new EnrollmentAccessDeniedException();
        }
    }
}
~~~

This example illustrates owner or coordinator permissions; real policies may require tenant checks, status checks, scopes, and permissions. If authorization depends on an external IAM system, the application layer can define an authorization port for an adapter to query the identity service; the policy and how its outcome is handled must still remain explicit.

You can use `@PreAuthorize` for coarse-grained blocking in controllers, but do not rely solely on such annotations for resource-level or business authorization. Other entry points may bypass controllers.

## 9. Testing Authorization Across Layers

Unit tests confirm that an unauthorized actor cannot mutate state:

~~~java
@Test
void nonOwnerCannotConfirmEnrollment() {
    Enrollment enrollment = pendingEnrollmentOwnedBy(ownerId);
    var repository = new FakeEnrollmentRepository(enrollment);
    var useCase = newConfirmUseCase(repository, accessPolicy);

    assertThrows(
        EnrollmentAccessDeniedException.class,
        () -> useCase.execute(
            new ConfirmEnrollmentCommand(enrollment.id(), anotherUserId)
        )
    );

    assertEquals(Enrollment.Status.PENDING,
        repository.findById(enrollment.id()).orElseThrow().status());
}
~~~

Additional test cases to cover:
- Owner is permitted when business state allows.
- Coordinator has access according to granted policy.
- Users in another tenant cannot access the resource.
- Authenticated actors lacking sufficient permission receive forbidden.
- Requests without valid credentials are rejected by the authentication layer before reaching the use case.
- Message consumers and service accounts carry their own actor identity and scope rather than borrowing an end user's permissions.

Authorization tests must check both the outcome and side effects: no save, no outbox append, and no calls to integration ports when denied.

## 10. Errors Must Have Clear Owners and Be Mapped at Boundaries

Each layer should express errors using concepts within its responsibility:

| Error Category | Typical Owner | Examples |
| --- | --- | --- |
| Input syntax/format | Inbound adapter | Malformed UUID, missing JSON field |
| Business invariant | Domain | Cannot confirm an `Enrollment` that is already `CANCELLED` |
| Use case outcome | Application | `Enrollment` does not exist, actor lacks permission |
| Infrastructure | Outbound adapter | Database unavailable, remote timeout |
| Protocol/transport | Inbound/outbound adapter | HTTP status, malformed remote response |
| Programming defect | Runtime/observability | Unexpected null, broken internal invariant |

Domain and application should not throw `ResponseStatusException`, `HttpStatus`, `SQLException`, or ORM-specific exceptions. Adapters may translate known driver errors into meaningful application-facing errors or port results, but they should never turn every infrastructure error into "not found" or "invalid request."

Use typed exceptions or sealed result types so callers can distinguish:
- Not found.
- Conflict/invalid state transition.
- Forbidden.
- Validation failure.
- Dependency unavailable/transient.
- Unexpected internal failure.

Do not use generic `IllegalArgumentException` for all business errors and map them all to HTTP 400; doing so can mask programming bugs.

## 11. HTTP Adapters Map Errors; They Do Not Define Business Rules

`@RestControllerAdvice` example:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {
    @ExceptionHandler(EnrollmentNotFoundException.class)
    ResponseEntity<ApiError> notFound(EnrollmentNotFoundException ex) {
        return ResponseEntity.status(404)
            .body(new ApiError("ENROLLMENT_NOT_FOUND"));
    }

    @ExceptionHandler(EnrollmentAccessDeniedException.class)
    ResponseEntity<ApiError> forbidden(EnrollmentAccessDeniedException ex) {
        return ResponseEntity.status(403)
            .body(new ApiError("ENROLLMENT_ACCESS_DENIED"));
    }

    @ExceptionHandler(EnrollmentConflictException.class)
    ResponseEntity<ApiError> conflict(EnrollmentConflictException ex) {
        return ResponseEntity.status(409)
            .body(new ApiError("ENROLLMENT_CONFLICT"));
    }

    @ExceptionHandler(DependencyUnavailableException.class)
    ResponseEntity<ApiError> unavailable(DependencyUnavailableException ex) {
        return ResponseEntity.status(503)
            .body(new ApiError("DEPENDENCY_UNAVAILABLE"));
    }
}

record ApiError(String code) {}
~~~

Request validation errors can map to 400; authentication failures to 401; unexpected errors to 500 with a response that does not leak internal details. Never return stack traces, SQL queries, tokens, secrets, or sensitive content to clients.

`DependencyUnavailableException` is an integration/application-facing error translated by an outbound adapter from timeouts or recognized dependency failures; do not let `SocketTimeoutException` or HTTP client exceptions propagate into the domain.

Some transient errors can be retried in adapters or callers, but only when the operation is idempotent and has a retry budget and backoff. Never retry business conflicts or authorization failures. HTTP status codes are merely an external representation of errors; a message consumer may map the same application error to retry, dead-letter, or reject according to different semantics.

## 12. Testing Error Mapping and Side Effects

MockMvc tests verify that application errors map to the expected HTTP contract:

~~~java
@Test
void mapsAccessDeniedToForbidden() throws Exception {
    given(useCase.execute(any()))
        .willThrow(new EnrollmentAccessDeniedException());

    // authenticatedPrincipal() creates an AppPrincipal matching the controller's expected type.
    mvc.perform(post("/enrollments/{id}/confirm", enrollmentId)
            .principal(authenticatedPrincipal()))
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code").value("ENROLLMENT_ACCESS_DENIED"));
}
~~~

Additional cases to test:
- Not found → 404.
- Invalid transition → 409.
- Request validation → 400.
- Missing/invalid credentials → 401.
- Dependency outage → 503 if the API contract advertises retryable failures.
- Unexpected defect → 500, without exposing internal details.

For forbidden errors, verify that repository saves and outbox appends are not called. For transient persistence errors, verify that the transaction rolls back and the error is logged with a correlation ID. Do not write tests that assert internal exception message text if the external contract only commits to an error code.

## 13. Testing the Composition Root and the Dependency Rule

A context test verifies that the object graph actually wires together:

~~~java
@SpringBootTest
class EnrollmentCompositionTest {
    @Autowired ConfirmEnrollmentUseCase useCase;
    @Autowired EnrollmentRepository repository;
    @Autowired TransactionRunner transactions;

    @Test
    void wiresUseCaseAndRequiredPorts() {
        assertNotNull(useCase);
        assertNotNull(repository);
        assertNotNull(transactions);
    }
}
~~~

This test catches missing beans, miswiring, or startup ambiguity. It does not prove transaction rollback or business behavior; the integration and use-case tests above remain necessary.

ArchUnit can prevent inner layers from depending on frameworks and prevent controllers from accessing persistence adapters:

~~~java
// Imports: ArchUnit JUnit integration, ArchRule, and static noClasses().
@AnalyzeClasses(packages = "com.acme.enrollment")
class EnrollmentArchitectureTest {
    @ArchTest
    static final ArchRule domain_must_not_depend_on_frameworks =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final ArchRule rest_must_not_use_persistence =
        noClasses()
            .that().resideInAPackage("..adapter.in.rest..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter.out.persistence..");
}
~~~

Package patterns must match your actual project structure. Run these rules in build/CI so regressions are caught immediately when a dependency in the wrong direction is added.

## 14. Checklist for Reviewing the Four Responsibilities

| Review Area | Required Evidence |
| --- | --- |
| Composition root | Clear wiring, explicit implementation selection, no business policies |
| Transaction | Clear use-case boundary, atomic data in the same transaction, rollback/locking tested |
| Authorization | Principal comes from authentication adapter; resource-level policy enforced in application/domain |
| Errors | Typed business/application errors; adapters map to HTTP/message semantics |
| Dependency Rule | Inner layers do not import frameworks, transport, or persistence implementations |
| Observability | Correlation IDs, structured logs, metrics for retries/outbox and errors |
| Resilience | Timeouts and retry budgets for external dependencies; never retry business errors |
| Tests | Composition, use-case, transaction integration, authorization, error mapping, and architecture tests |

Red flags to investigate:
- Controllers opening transactions or accessing repositories directly.
- Use cases returning `ResponseEntity` or throwing HTTP exceptions.
- Domain reading `SecurityContext` or calling Spring beans.
- Request bodies determining actor identity.
- Events published directly while the database transaction has not committed.
- Multiple modules/services writing to the same aggregate or schema without clear ownership.
- Exceptions caught and ignored, or every error turning into HTTP 500/400.

## 15. Summary

The composition root is responsible for wiring; the use case owns the transaction boundary; the authentication adapter verifies identity; application/domain policies decide authorization; the domain enforces invariants; adapters classify infrastructure errors and translate them into appropriate protocols.

A thorough review requires evidence from tests: the object graph initializes properly, state and outbox roll back together, unauthorized actors cause no side effects, and application errors map accurately without leaking internal details.

**A clear boundary shows who decides, who executes, and who translates the outcome.** If a single class wires dependencies, opens transactions, grants permissions itself, and turns exceptions into HTTP responses, split those responsibilities before the system becomes harder to change.
