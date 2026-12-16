# Defining Responsibilities for Catching, Enriching Context, and Propagating Errors Across Layers

## 1. Preserving the Right Error Meaning

A course enrollment use case can encounter several situations:

- The course is full: a predictable business outcome.
- The course code has an invalid format: an invalid input value.
- The database loses connection: the operation cannot complete.
- The database committed, yet the connection dropped before the client received confirmation: the outcome may be unknown.
- An unexpected programming defect: requires investigation.

If every case is caught and turned into `false`, or every case is turned into HTTP 400, callers no longer know whether to fix input, retry, or report a system outage.

In Clean Architecture, **each layer handles an error only when it can make a meaningful decision at that layer**. Adapters translate framework/driver errors into stable contracts; the application enriches use-case context when helpful; inbound boundaries convert errors into protocols; the domain knows nothing of HTTP, SQL, or message brokers.

This lesson belongs to the **Errors and Exceptions** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module separates business policy from UI, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests.

Java examples use Java 17+ records and sealed types; the HTTP section uses Spring Framework 6. Domain names and test fixtures not fully declared within a snippet are noted as shared example contracts/fixtures.

After this lesson, you will be able to distinguish business outcomes from technical failures; decide where to catch, translate, and wrap; preserve causes and useful context; map errors in HTTP or message consumers; design safe retries; and test error behavior without framework coupling.

## 2. Distinguishing Business Outcomes from Technical Failures

Not every unsuccessful situation needs an exception.

| Situation | Appropriate Representation | Reason |
| --- | --- | --- |
| Course full | `CourseFull` result | Predictable business state |
| Learner already enrolled | `AlreadyRegistered` result | Can be a valid outcome for repeated requests |
| Course does not exist | `NotFound` result or consistent policy | Use case can handle intentionally |
| Invalid `CourseCode` | Domain validation error | Value cannot become a valid domain value |
| Database unavailable | Technical exception | Use case cannot complete |
| HTTP scanner timeout | Dependency failure | No reliable business outcome exists |
| Unexpected null | Unexpected exception | Likely a bug needing investigation |

Result types let callers handle business branches explicitly:

```java
package com.acme.learning.enrollment.application;

public sealed interface RegisterResult {
    record Created(String enrollmentId) implements RegisterResult {}
    record AlreadyRegistered(String enrollmentId) implements RegisterResult {}
    record CourseFull() implements RegisterResult {}
    record CourseUnavailable() implements RegisterResult {}
    record CourseNotFound() implements RegisterResult {}
}
```

The use case returns `CourseFull` when it knows for sure the course is full. It should not throw `DatabaseUnavailable` to represent that. Conversely, if the database is unresponsive, it must never return `CourseNotFound` because there is no evidence the course does not exist.

**Pragmatic rule:** use results for business branches callers can anticipate and act on; use exceptions when execution cannot continue per contract or for unexpected errors.

## 3. Error Ownership by Layer

| Layer | What Can It Do With Errors? | What Should It Not Do? |
| --- | --- | --- |
| Domain | Detect violated invariants; return decisions or throw clear domain exceptions | Know HTTP statuses, `SQLState`, or framework exceptions |
| Application | Choose business results; orchestrate; enrich use-case context; define port errors | Catch everything and pretend success |
| Outbound adapter | Catch driver/vendor errors; translate into port/application-owned errors; clean up resources | Pass `SQLException`, `RestClientException`, or SDK types into the core |
| Inbound adapter | Parse protocol errors; map application results/errors to HTTP/messages/CLI | Return stack traces or database details to clients |
| Composition root/runtime | Handle startup/shutdown failures; manage process lifecycle | Contain business rules |

**Catch where you can recover, translate, or enrich context.** If you cannot do anything useful, let the error propagate to the proper boundary.

## 4. Translating Errors at the Adapter Boundary

The application defines the port:

```java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentStore {
    void save(Enrollment enrollment);
}
```

The application also owns the errors the port may emit:

```java
package com.acme.learning.enrollment.application.port.out;

public final class EnrollmentStoreUnavailable extends RuntimeException {
    public EnrollmentStoreUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The JDBC adapter knows `SQLException`, so it owns the translation:

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;
import javax.sql.DataSource;
import java.sql.SQLException;
import java.sql.Timestamp;

public final class JdbcEnrollmentStore implements EnrollmentStore {
    private final DataSource dataSource;

    public JdbcEnrollmentStore(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Enrollment enrollment) {
        String sql = """
            INSERT INTO enrollments
              (id, learner_id, course_id, status, registered_at)
            VALUES (?, ?, ?, ?, ?)
            """;

        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setObject(1, enrollment.id().value());
            statement.setObject(2, enrollment.learnerId().value());
            statement.setObject(3, enrollment.courseId().value());
            statement.setString(4, enrollment.status().name());
            statement.setTimestamp(
                5, Timestamp.from(enrollment.registeredAt())
            );
            statement.executeUpdate();
        } catch (SQLException ex) {
            throw new EnrollmentStoreUnavailable(
                "Could not save enrollment", ex
            );
        }
    }
}
```

This example assumes UUID identifiers and JDBC. The JDBC exception is preserved as `cause`, while callers see only the `EnrollmentStoreUnavailable` contract.

The abbreviated adapter above lumps `SQLException` into one generic technical error. In production, inspect `SQLState`/vendor codes before wrapping: unique violations should become conflicts with their own contract; connection/timeout issues may be transient errors; SQL syntax or schema mismatches are usually deployment bugs and must not be retried like network errors.

### 4.1. Do Not Drop the Cause

Do not write:

```java
catch (SQLException ex) {
    throw new RuntimeException("Save failed");
}
```

This discards the root cause and diagnostic details. Always pass `ex` to the new exception's constructor.

### 4.2. Translate to the Right Error Kind

Not every `SQLException` means "database unavailable." Unique constraints, foreign keys, timeouts, and connection failures have different semantics.

- Unique constraints can be converted into business conflicts/results if the contract allows.
- Connection failures can become `EnrollmentStoreUnavailable`.
- Invalid SQL or missing schemas may be deployment errors requiring alerts, not blind retries.

The adapter is allowed to know `SQLState`/vendor codes and map them. The application must not import driver exception types.

## 5. Enriching Context at the Layer That Understands the Operation

The adapter knows which SQL statement failed. The application knows **which use case is running and which business entities are involved**.

An application exception can hold safe context:

```java
package com.acme.learning.enrollment.application;

public final class RegisterEnrollmentFailed extends RuntimeException {
    private final String courseId;

    public RegisterEnrollmentFailed(String courseId, Throwable cause) {
        super("Could not register enrollment for course " + courseId, cause);
        this.courseId = courseId;
    }

    public String courseId() {
        return courseId;
    }
}
```

The use case catches only port errors for which it can add meaningful context:

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;

public final class RegisterEnrollment {
    private final EnrollmentStore store;

    public RegisterEnrollment(EnrollmentStore store) {
        this.store = store;
    }

    public RegisterResult execute(Enrollment enrollment) {
        try {
            store.save(enrollment);
            return new RegisterResult.Created(
                enrollment.id().value().toString()
            );
        } catch (EnrollmentStoreUnavailable ex) {
            throw new RegisterEnrollmentFailed(
                enrollment.courseId().value().toString(), ex
            );
        }
    }
}
```

There is no need to wrap every exception in every method. Add a wrapper only when it provides useful information for callers/logging or creates a more stable abstraction. The `cause` is always preserved for root-cause investigation.

**Context does not mean stuffing sensitive data into messages.** Avoid putting access tokens, emails, file contents, payment details, or personal data into exception messages. Use correlation/trace IDs and structured logging to link requests to logs.

## 6. Catching at the Inbound Boundary and Converting to Protocol

The HTTP adapter knows status codes and response formats. Domain and application layers do not need to know them.

With Spring MVC 6, you can use `RestControllerAdvice` and `ProblemDetail`:

Domain exceptions are defined in the domain package with no Spring dependencies:

```java
package com.acme.learning.course.domain;

public final class InvalidCourseCode extends RuntimeException {
    public InvalidCourseCode() {
        super("INVALID_COURSE_CODE");
    }
}
```

```java
package com.acme.learning.enrollment.adapter.in.web;

import com.acme.learning.enrollment.application.RegisterEnrollmentFailed;
import com.acme.learning.course.domain.InvalidCourseCode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class ApiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(InvalidCourseCode.class)
    ResponseEntity<ProblemDetail> invalidCourseCode(
            InvalidCourseCode ex) {
        var body = ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_ENTITY);
        body.setTitle("Invalid course code");
        body.setDetail("The supplied course code is invalid.");
        return ResponseEntity.unprocessableEntity().body(body);
    }

    @ExceptionHandler(RegisterEnrollmentFailed.class)
    ResponseEntity<ProblemDetail> registrationFailed(
            RegisterEnrollmentFailed ex) {
        log.error(
            "Enrollment registration failed for courseId={}",
            ex.courseId(),
            ex
        );

        var body = ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        body.setTitle("Registration temporarily unavailable");
        body.setDetail("Please retry the operation later.");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(body);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> unexpected(Exception ex) {
        log.error("Unhandled request failure", ex);

        var body = ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        body.setTitle("Internal server error");
        body.setDetail("The request could not be completed.");
        return ResponseEntity.internalServerError().body(body);
    }
}
```

This example uses Spring 6 `ProblemDetail`. In production, add a correlation ID per policy. Never return `ex.getMessage()` or stack traces to clients.

### 6.1. Catch-All Only at the Outer Boundary

A global exception handler is the last line of defense to avoid exposing raw exceptions. It does not mean the application should wrap every line of code in `catch (Exception)`.

At the boundary:

- Map known errors to specific statuses/results.
- Log unexpected errors once with stack traces.
- Return generic responses without revealing implementation details.
- Never continue processing as though the request succeeded.

### 6.2. Do Not Log and Rethrow at Every Layer

Anti-pattern:

```java
try {
    repository.save(enrollment);
} catch (RuntimeException ex) {
    log.error("Repository failed", ex);
    throw ex;
}
```

If the use case, adapter, and controller all log the same exception, a single error generates multiple stack traces and duplicate alerts. Adapters translate; applications enrich context; the boundary responsible for responding performs the logging. Log early only if an adapter handles an independent event needing its own telemetry.

## 7. Expected Failures Should Not Become Generic Exceptions

`CourseFull` is a valid outcome:

```java
public final class RegistrationCapacityPolicy {
    public record CourseSnapshot(int activeCount, int capacity) {
        public CourseSnapshot {
            if (activeCount < 0 || capacity < 0) {
                throw new IllegalArgumentException("INVALID_CAPACITY_FACTS");
            }
        }
    }

    public sealed interface Decision {
        record Available() implements Decision {}
        record Full() implements Decision {}
    }

    public Decision evaluate(CourseSnapshot course) {
        if (course.activeCount() >= course.capacity()) {
            return new Decision.Full();
        }
        return new Decision.Available();
    }
}
```

The policy returns a decision rather than throwing an exception when the course is full. The use case maps `Decision.Full` to `RegisterResult.CourseFull`; `Decision.Available` allows proceeding within the transaction. The controller maps the final result to HTTP 409/201. Do not throw `RuntimeException("COURSE_FULL")` and use an exception handler for ordinary control flow.

Test for the business decision:

```java
package com.acme.learning.enrollment.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegistrationCapacityPolicyTest {
@Test
void fullCourseIsAnExpectedDecision() {
    var policy = new RegistrationCapacityPolicy();
    var decision = policy.evaluate(
        new RegistrationCapacityPolicy.CourseSnapshot(20, 20)
    );

    assertInstanceOf(RegistrationCapacityPolicy.Decision.Full.class, decision);
}
}
```

## 8. Retries: Retry Only When the Operation Is Safe

Incorrect retries can create duplicate enrollments, double charges, or repeated events. Before retrying, know:

1. Is the error transient?
2. Is the operation idempotent?
3. Was the previous outcome deterministic/known?
4. Are there deadlines and retry limits?

| Error | Typical Appropriate Behavior |
| --- | --- |
| Input/domain validation | Do not retry; fix data |
| `CourseFull` | Do not retry automatically |
| DB connection failure before execution | Bounded retry possible |
| Commit timeout / unknown outcome | Check idempotency/status before retrying |
| Unique conflict | Read existing state or return conflict |
| HTTP 429/503 | Retry only per contract, backoff, and deadline |
| Programming bug | Do not retry blindly |

For write operations, use idempotency keys or unique business keys. When a client retries the same request, the use case can return the existing enrollment instead of creating a second record.

Do not configure retries simultaneously in the controller, use case, repository, and HTTP client. Stacked retries multiply call counts and can overload the system.

## 9. Errors in Asynchronous Message Consumers

A consumer has no HTTP response to return an error. It must decide between ACK, retry, or dead-letter according to broker semantics.

| Situation | Behavior |
| --- | --- |
| Valid message, use case succeeds | ACK after side effects commit |
| Malformed message / unfixable schema | Dead-letter or quarantine |
| Dependency temporarily unavailable | Bounded NACK/retry or leave un-ACKed |
| Processing outcome unknown | Use idempotency/receipt to verify before redelivery |
| Consumer bug | Log/alert; do not falsely ACK as success |

Pseudo-code:

```java
public void onMessage(Message message, Delivery delivery) {
    try {
        var command = mapper.toCommand(message);
        useCase.execute(command);
        delivery.ack();
    } catch (InvalidMessage ex) {
        delivery.deadLetter(ex.code());
    } catch (TransientDependencyFailure ex) {
        delivery.retryWithBackoff();
    }
}
```

`Message`, `Delivery`, `InvalidMessage`, and `TransientDependencyFailure` are illustrative adapter contracts. Production code must handle unexpected exceptions as well and ensure ACK happens only after commit. If the broker redelivers after the consumer committed but before ACKing, the consumer/use case must be idempotent by event ID.

## 10. Cleanup and Cancellation

Use try-with-resources for connections, streams, and statements. If using `finally`, never let cleanup errors mask the original exception.

For thread interruption, never swallow the signal:

```java
try {
    blockingClient.call();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationCancelled("Operation interrupted", ex);
}
```

Restore the interrupt flag before translating the error into an appropriate abstraction. Never catch `InterruptedException` and continue as though nothing happened.

This neutral exception can be defined as:

```java
public final class OperationCancelled extends RuntimeException {
    public OperationCancelled(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Cancellation does not mean the operation did not occur. If a request times out after the database already committed, the client may not know the outcome; idempotency and status queries keep handling safe.

## 11. Testing Errors with JUnit 5

### 11.1. Adapter Translates and Preserves Cause

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.EnrollmentStoreUnavailable;
import org.junit.jupiter.api.Test;
import javax.sql.DataSource;
import java.sql.SQLException;
import com.acme.learning.enrollment.testfixture.TestEnrollments;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class JdbcEnrollmentStoreTest {
    @Test
    void translatesSqlFailureAndPreservesCause() throws Exception {
        var dataSource = mock(DataSource.class);
        var sqlFailure = new SQLException("connection refused", "08001");
        when(dataSource.getConnection()).thenThrow(sqlFailure);

        var store = new JdbcEnrollmentStore(dataSource);
        var enrollment = TestEnrollments.active();

        var thrown = assertThrows(
            EnrollmentStoreUnavailable.class,
            () -> store.save(enrollment)
        );

        assertSame(sqlFailure, thrown.getCause());
        assertEquals("Could not save enrollment", thrown.getMessage());
    }
}
```

This test requires JUnit 5, Mockito, and the `TestEnrollments` fixture producing a valid `Enrollment`. It verifies that the adapter neither leaks `SQLException` nor drops `cause`.

### 11.2. Use Case Enriches the Right Context

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.EnrollmentStore;
import com.acme.learning.enrollment.application.port.out.EnrollmentStoreUnavailable;
import com.acme.learning.enrollment.testfixture.TestEnrollments;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class RegisterEnrollmentTest {
    @Test
    void addsCourseContextWhenStoreIsUnavailable() {
        var store = mock(EnrollmentStore.class);
        var enrollment = TestEnrollments.active();

        doThrow(new EnrollmentStoreUnavailable(
            "Could not save enrollment",
            new IllegalStateException("temporary store failure")
        )).when(store).save(enrollment);

        var useCase = new RegisterEnrollment(store);

        var thrown = assertThrows(
            RegisterEnrollmentFailed.class,
            () -> useCase.execute(enrollment)
        );

        assertEquals(
            enrollment.courseId().value().toString(),
            thrown.courseId()
        );
        assertInstanceOf(EnrollmentStoreUnavailable.class, thrown.getCause());
        assertInstanceOf(IllegalStateException.class, thrown.getCause().getCause());
    }
}
```

The test focuses on use-case behavior; no Spring context or real database is needed.

Both tests share a small fixture in the test source set:

```java
package com.acme.learning.enrollment.testfixture;

import com.acme.learning.enrollment.domain.*;
import java.time.Instant;
import java.util.UUID;

public final class TestEnrollments {
    private TestEnrollments() {}

    public static Enrollment active() {
        return Enrollment.register(
            new EnrollmentId(UUID.randomUUID()),
            new LearnerId(UUID.randomUUID()),
            new CourseId(UUID.randomUUID()),
            Instant.parse("2026-01-10T09:00:00Z")
        );
    }
}
```

### 11.3. Testing That Boundaries Do Not Leak Internal Information

For controller advice, verify:

- `InvalidCourseCode` returns 422 with a safe message.
- `RegisterEnrollmentFailed` returns 503.
- Unexpected errors return 500 with generic content.
- Responses contain no `SQLState`, connection strings, or stack traces.

### 11.4. Integration Tests

Use a real test database/broker when verifying unique constraints, transaction rollbacks, unknown commit outcomes, ACK-only-after-commit, and redelivery without duplicate side effects. Mocks do not prove transaction or delivery semantics of real infrastructure.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching `Exception` in every method | Masks errors, loses stack/context | Catch specific error types where handleable |
| Catching and ignoring | Caller assumes success | Return clear results or propagate |
| Throwing a new exception without `cause` | Loses root cause | Pass `cause` to the constructor |
| Using exceptions for `CourseFull` | Hard-to-follow control flow | Business result |
| Passing `SQLException` through application | Core depends on the driver | Adapter translates to port error |
| Returning raw exception messages to clients | Leaks internal information | Boundary maps to public errors |
| Logging the same error at every layer | Duplicate logs/alerts | Log once at the appropriate boundary |
| Retrying every error | Duplicate side effects | Retry with classification, deadline, and idempotency |
| Swallowing interrupts | Broken shutdown/cancellation | Restore interrupt flag and propagate |
| Dropping context when wrapping | Harder investigation | Preserve `cause` and add safe context |

## 13. Review Workflow

1. List business outcomes and technical failures separately.
2. Identify which adapters see framework/driver exceptions.
3. Define stable errors at the port/application boundary.
4. Translate vendor errors in adapters and preserve `cause`.
5. Wrap in the application only when adding useful context.
6. Map to HTTP/messages/CLI at inbound boundaries.
7. Choose retries based on transience, idempotency, and deterministic outcomes.
8. Log once with correlation IDs; never log secrets or sensitive payloads.
9. Test adapter translation, application context, boundary mapping, and integration semantics.

## 14. Practice Exercises

1. **`CourseFull`:** Design `RegisterResult` so a full course is a business outcome. Write a test proving no exception is thrown.
2. **Database outage:** The JDBC adapter receives a connection-failure `SQLState`. Translate to a port error, preserve `cause`, and write a JUnit test.
3. **Context:** The registration use case adds `courseId` to the exception when the store is unavailable. Avoid putting learner emails or tokens in the message.
4. **HTTP mapping:** Write exception advice returning 422 for validation, 503 for dependency unavailable, and generic 500 for unexpected errors.
5. **Message redelivery:** A consumer commits successfully but crashes before ACKing. Design deduplication by event ID and test that side effects do not repeat.

**Conclusion:** Catching errors at the right layer means preserving **semantics and ownership**: adapters translate technology details, the application enriches use-case context, inbound boundaries convert errors into protocols, and the domain expresses only business rules. Preserve `cause`, avoid duplicate logs, never expose internal details, and retry only when operations are safe. That way errors traverse layers with the necessary context intact, without violating the **Dependency Rule**.
