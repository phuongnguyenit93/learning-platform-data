# Avoiding Swallowed Errors, Duplicate Logging, and Framework Exceptions Becoming the Core API

Exceptions are part of control flow, yet how you handle them is also an architectural decision. An adapter might catch a database error and return `null`; a Use Case might log and rethrow; a Controller might return raw ORM messages directly. Each individual action seems convenient, yet combined they lose root causes, create duplicate logs, and couple the Application to frameworks.

In Clean Architecture, **Domain and Application own the error semantics that policies need to understand**. Adapters know the specific errors of HTTP, ORMs, message brokers, or SDKs and translate them at boundaries. Outer error boundaries decide how to report errors to clients, log, and retry. This lesson belongs to the **Errors and Exceptions** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module; the module separates business policy from UI, databases, and frameworks according to the **Dependency Rule**.

The lesson focuses on **"Avoiding swallowed errors, duplicate logging, and framework exceptions becoming the core API."** Examples use Java 17 and Spring in adapters; inner contracts have no Spring/JPA dependencies.

## 1. Three Common Design Mistakes

**Swallowing errors:** catching an exception without returning a failure result, rethrowing, or meaningfully recording it.

~~~java
// ANTI-PATTERN: DB error is turned into "no course found".
public Optional<Course> findCourse(String id) {
    try {
        return repository.findById(id).map(mapper::toDomain);
    } catch (DataAccessException ex) {
        return Optional.empty();
    }
}
~~~

The Use Case treats a database failure identically to a missing Course. The system may return `404` while the database is disconnected.

**Logging and rethrowing at every layer:** the same error is logged in the Repository, Adapter, Use Case, and Controller. A single request generates four nearly identical stack traces, flooding alerts and obscuring the primary cause.

**Letting framework exceptions leak into the core:** the Application catches `DataAccessException`, `ResponseStatusException`, or `HttpMessageNotReadableException`. Changing the ORM or web framework forces business policies to change as well.

Guiding principle: **preserve error meaning, translate only when crossing boundaries, and designate a single owner for final logging**.

## 2. Classify Before Choosing Between Results and Exceptions

Not every "unsuccessful" situation is an exception.

| Situation | Appropriate Representation | Example |
| --- | --- | --- |
| Expected business outcome | Application result | Course does not exist, already enrolled, course full |
| Invalid input | Boundary validation or result | Missing course ID, malformed JSON |
| Invariant violation | Domain exception or rejection result per contract | Cannot publish a course with no lessons |
| Expected infrastructure failure | Neutral exception or failure result | Database unavailable, timeout |
| Unexpected programming defect | Unmasked exception | Unexpected null, violated internal invariant |

A helpful question: **can the caller handle this branch as a normal part of business logic?** If yes, prefer a typed result. If the system cannot fulfill its contract due to an infrastructure outage, an exception is usually better. Never use exceptions as control flow for ordinary `NotFound` or `AlreadyEnrolled` cases.

## 3. Application Defines Business Outcomes

Enrollment Use Case example:

~~~java
// application/model/EnrollLearnerResult.java
package com.acme.learning.application.model;

public sealed interface EnrollLearnerResult
        permits EnrollLearnerResult.Enrolled,
                EnrollLearnerResult.CourseNotFound,
                EnrollLearnerResult.AlreadyEnrolled,
                EnrollLearnerResult.CourseFull {
    record Enrolled(String enrollmentId)
            implements EnrollLearnerResult {}
    record CourseNotFound()
            implements EnrollLearnerResult {}
    record AlreadyEnrolled()
            implements EnrollLearnerResult {}
    record CourseFull()
            implements EnrollLearnerResult {}
}
~~~

The cases above are **expected outcomes**, not database errors. They should not be encoded with `DataIntegrityViolationException` or `ResponseStatusException`.

Commands and actor identities are neutral Application models:

~~~java
package com.acme.learning.application.model;

public record LearnerId(String value) {}
public record EnrollLearnerCommand(LearnerId learnerId, String courseId) {}
~~~

Output port owned by the Application:

~~~java
// application/port/out/EnrollmentWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.LearnerId;

public interface EnrollmentWriter {
    EnrollWriteResult enroll(LearnerId learnerId, String courseId);
}
~~~

~~~java
// application/port/out/EnrollWriteResult.java
package com.acme.learning.application.port.out;

public sealed interface EnrollWriteResult
        permits EnrollWriteResult.Created,
                EnrollWriteResult.MissingCourse,
                EnrollWriteResult.Duplicate,
                EnrollWriteResult.Full {
    record Created(String enrollmentId) implements EnrollWriteResult {}
    record MissingCourse() implements EnrollWriteResult {}
    record Duplicate() implements EnrollWriteResult {}
    record Full() implements EnrollWriteResult {}
}
~~~

The port does not mention `JpaRepository`, `DataAccessException`, or HTTP status codes. It describes the capability the Application needs and the normal outcomes that can occur.

## 4. The Core Does Not Need to Know Framework Exceptions

If the Application must recognize a specific infrastructure error for orchestration, define an exception in the application's own neutral language.

~~~java
// application/error/CourseCatalogUnavailableException.java
package com.acme.learning.application.error;

public final class CourseCatalogUnavailableException
        extends RuntimeException {
    public CourseCatalogUnavailableException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This exception carries no `SQLException`, `DataAccessException`, `RestClientException`, or HTTP status in its public API. `cause` is preserved for diagnostics in outer layers, yet never returned verbatim to clients.

Do not build a massive exception hierarchy just to wrap every error. Create dedicated exception types only when callers or error boundaries need to distinguish handling—for example, unavailable may be retryable whereas misconfiguration is not.

## 5. Adapters Translate Framework Exceptions Exactly Once

JPA adapter example:

Course read port owned by the Application:

~~~java
// application/port/out/CourseReader.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseReader {
    Optional<Course> findById(String courseId);
}
~~~

~~~java
// adapter/out/persistence/JpaCourseCatalogAdapter.java
package com.acme.learning.adapter.out.persistence;

import com.acme.learning.application.error.CourseCatalogUnavailableException;
import com.acme.learning.application.port.out.CourseReader;
import com.acme.learning.domain.course.Course;
import org.springframework.dao.DataAccessResourceFailureException;

import java.util.Optional;

public final class JpaCourseCatalogAdapter implements CourseReader {
    private final SpringDataCourseRepository repository;
    private final CourseJpaMapper mapper;

    public JpaCourseCatalogAdapter(
            SpringDataCourseRepository repository,
            CourseJpaMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Course> findById(String courseId) {
        try {
            return repository.findById(courseId).map(mapper::toDomain);
        } catch (DataAccessResourceFailureException ex) {
            throw new CourseCatalogUnavailableException(
                    "Course catalog is temporarily unavailable", ex);
        }
    }
}
~~~

Key points to preserve:

- The adapter is the place that knows `DataAccessResourceFailureException`.
- The Application knows only `CourseCatalogUnavailableException` if it genuinely needs to distinguish that situation.
- `cause` is not dropped; the original stack trace remains traceable.
- The adapter **does not log and rethrow** when an outer error boundary owns logging.
- Do not broadly catch `Exception` or `RuntimeException` and convert everything to unavailable. Programming defects, mapping bugs, or misconfigurations must keep their true classification.

In practice, transient failures, constraint conflicts, and invalid stored data can be mapped separately. Map only exceptions the adapter understands with certainty; if uncertain, let the error reach the error boundary instead of guessing.

## 6. Do Not Turn Technical Errors into Empty Data or Success Results

The following patterns lose information:

~~~java
// ANTI-PATTERN: DB outage becomes an empty list.
public List<Course> listCourses() {
    try {
        return repository.findAll().stream().map(mapper::toDomain).toList();
    } catch (DataAccessException ex) {
        return List.of();
    }
}

// ANTI-PATTERN: email failure becomes "sent".
public NoticeResult sendNotice(Notice notice) {
    try {
        gateway.send(notice);
        return NoticeResult.sent();
    } catch (Exception ex) {
        return NoticeResult.sent();
    }
}
~~~

As a result, the system reports missing data or a successful side effect when reality is indeterminate. If an error can be handled as a business state, return an explicit result such as `DeliveryUnknown`; if it is an unexpected incident, throw and let the boundary handle it.

**Never return `null`, `Optional.empty()`, or an empty list to represent arbitrary errors.** Those values should hold a single clear meaning in the contract, such as "not found."

## 7. Use Case Does Not Log and Rethrow the Same Error

~~~java
// application/usecase/EnrollLearnerInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.EnrollLearnerUseCase;
import com.acme.learning.application.port.out.*;

public final class EnrollLearnerInteractor
        implements EnrollLearnerUseCase {
    private final EnrollmentWriter writer;

    public EnrollLearnerInteractor(EnrollmentWriter writer) {
        this.writer = writer;
    }

    @Override
    public EnrollLearnerResult execute(EnrollLearnerCommand command) {
        EnrollWriteResult result =
                writer.enroll(command.learnerId(), command.courseId());

        if (result instanceof EnrollWriteResult.Created created) {
            return new EnrollLearnerResult.Enrolled(created.enrollmentId());
        }
        if (result instanceof EnrollWriteResult.MissingCourse) {
            return new EnrollLearnerResult.CourseNotFound();
        }
        if (result instanceof EnrollWriteResult.Duplicate) {
            return new EnrollLearnerResult.AlreadyEnrolled();
        }
        if (result instanceof EnrollWriteResult.Full) {
            return new EnrollLearnerResult.CourseFull();
        }
        throw new IllegalStateException("UNMAPPED_ENROLLMENT_RESULT");
    }
}
~~~

The interactor does not catch `CourseCatalogUnavailableException` merely to log and rethrow it. Infrastructure errors pass through the Application to the error boundary; business results return normally.

If a Use Case can **recover via a concrete business action**, it can catch the neutral exception at the exact point and convert it into an appropriate result. Never use catch-all blocks, and never continue as though the operation succeeded.
## 8. Log Once Where the Request/Job Outcome Is Decided

An easy operational rule to apply:

- Adapters translate errors without logging a stack trace and rethrowing.
- Use Cases do not log errors solely to rethrow them.
- The error boundary performs the final log when a request fails.
- Workers/job runners log once when retries are exhausted or when moving a job to dead-letter.
- If an error is handled as a normal outcome, record an appropriate metric/event rather than logging a stack trace at `ERROR`.

For example, `@RestControllerAdvice` serves as the HTTP error boundary:

~~~java
// adapter/in/web/ApiExceptionHandler.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.error.CourseCatalogUnavailableException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class ApiExceptionHandler {
    private static final Logger log =
            LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(CourseCatalogUnavailableException.class)
    public ResponseEntity<ApiError> catalogUnavailable(
            CourseCatalogUnavailableException ex) {
        String errorId = java.util.UUID.randomUUID().toString();

        log.error("Course catalog unavailable errorId={}", errorId, ex);

        return ResponseEntity.status(503)
                .body(new ApiError(
                        "SERVICE_UNAVAILABLE",
                        "Please try again later",
                        errorId));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiError> unexpected(Exception ex) {
        String errorId = java.util.UUID.randomUUID().toString();
        log.error("Unexpected request failure errorId={}", errorId, ex);
        return ResponseEntity.status(500)
                .body(new ApiError(
                        "INTERNAL_ERROR", "An unexpected error occurred", errorId));
    }

    public record ApiError(
            String code, String message, String errorId) {}
}
~~~

Clients receive stable error codes and safe messages; internal logs retain the exception/cause for diagnostics. Never return stack traces, SQL, table names, connection strings, or sensitive details in responses.

**An error should have only one place logging a stack trace at `ERROR` for a single execution.** Other layers can attach context via exception messages/causes or structured tracing, without repeatedly logging the same throwable.

## 9. Log Context, Not Secrets

Useful logs help correlate events and identify operations:

- Correlation/request ID.
- Use Case or operation name.
- Error category/code.
- Resource ID when permitted and non-sensitive.
- Retry attempt and outcome.
- Duration, dependency name, or adapter type.

Never log passwords, session IDs, cookies, bearer tokens, API keys, full request bodies containing personal data, sensitive SQL bind values, or provider exception messages that might contain credentials or payloads.

~~~json
{
  "event": "request.failed",
  "operation": "EnrollLearner",
  "errorCode": "COURSE_CATALOG_UNAVAILABLE",
  "requestId": "req-8f31",
  "status": 503
}
~~~

When a correlation ID is needed, adapters extract it from the request context and attach it to the logging scope. Do not force `HttpServletRequest` or `MDC` into Domain or Use Case parameters.

## 10. Retry Where the Retry Policy Is Owned

Not every exception is retryable.

| Error Category | Retry? | Notes |
| --- | --- | --- |
| Input/validation error | No | Resending the same input still fails |
| Business rejection | No | E.g., course full, already enrolled |
| Timeout/connection reset | Possibly | Side-effect outcome may be unknown |
| Deadlock/serialization failure | Possibly | Retry the whole transaction, bounded attempts |
| Unique constraint duplicate | Usually no | Map to business outcome if matching constraint |
| Authentication/permission failure | No | Requires valid credentials/permissions |
| Misconfiguration | No | Requires fixing configuration |

Retry policies should enforce limits, exponential backoff, and jitter. For write operations, use idempotency keys or reconciliation to avoid repeating side effects when a previous attempt committed but the response was lost.

Place retries where **the unit of work** is understood: transaction runners retry whole transactions; message consumers retry messages; clients retry requests per API contract. Avoid retrying simultaneously in adapters, Use Cases, Controllers, and gateways, which multiplies attempts unexpectedly.

## 11. Tests to Catch Swallowed Errors and Duplicate Logs

**Use Case test:** business results return normally; port failures do not turn into success or empty results.

~~~java
@Test
void propagatesCatalogFailureInsteadOfReportingNotFound() {
    var failure = new CourseCatalogUnavailableException(
            "catalog unavailable", new RuntimeException("connection reset"));

    EnrollmentWriter writer = (learnerId, courseId) -> {
        throw failure;
    };

    var useCase = new EnrollLearnerInteractor(writer);

    var thrown = assertThrows(
            CourseCatalogUnavailableException.class,
            () -> useCase.execute(new EnrollLearnerCommand(
                    new LearnerId("learner-1"), "course-1")));

    assertSame(failure, thrown);
}
~~~

This test protects a vital invariant: technical failures must not turn into `NotFound`. (If testing a read use case such as `GetCourseInteractor`/`CourseReader`, adjust names to match the actual codebase.)

**Adapter test:** framework exceptions are translated and `cause` is preserved.

~~~java
@Test
void translatesDataAccessFailureAndPreservesCause() {
    var dbFailure = new DataAccessResourceFailureException("connection lost");

    when(repository.findById("course-1")).thenThrow(dbFailure);

    var adapter = new JpaCourseCatalogAdapter(repository, mapper);

    var thrown = assertThrows(
            CourseCatalogUnavailableException.class,
            () -> adapter.findById("course-1"));

    assertSame(dbFailure, thrown.getCause());
}
~~~

**Error boundary test:** verify status and body do not contain internal details.

~~~java
@Test
void hidesInfrastructureDetailsFromHttpClient() {
    var handler = new ApiExceptionHandler();

    var response = handler.catalogUnavailable(
            new CourseCatalogUnavailableException(
                    "private database host", new RuntimeException("secret")));

    assertEquals(503, response.getStatusCode().value());
    assertEquals("SERVICE_UNAVAILABLE", response.getBody().code());
    assertFalse(response.getBody().message().contains("private database host"));
}
~~~

To verify no duplicate logs occur, use a test appender or log capture and pass a single exception through the pipeline; assert exactly one `ERROR` event is emitted at the boundary. Do not test internal loggers by forcing every class to log.

## 12. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Catching and returning null/empty | Loses distinction between not-found and outage | Keep meaningful results or throw errors |
| Catching `Exception` and returning success | Reports false success | Catch only understood errors; rethrow others |
| Logging and throwing at every layer | Duplicate stack traces, noisy alerts | One error boundary owns final logging |
| Application imports `DataAccessException` | Framework leaks into core | Adapter translates to neutral contract |
| Returning exception message to clients | Leaks SQL, hosts, tokens, or internals | Safe error codes/messages |
| Wrapping exceptions without `cause` | Loses original stack trace | Constructor accepts `cause` |
| Catching all errors as `NotFound` | Masks outages and bugs | Map each specific error type |
| Retrying across multiple layers | Multiplies attempt counts | One retry owner per unit of work |
| Retrying non-idempotent write commands | Creates duplicate side effects | Idempotency and reconciliation |
| Using exceptions for every business branch | Hard-to-read control flow | Result types for expected branches |

## 13. Review Checklist

- [ ] Business results are distinguished from technical errors.
- [ ] `NotFound` is never used to mask a database outage.
- [ ] Application/Domain do not import Spring, ORM, HTTP, or SDK exceptions.
- [ ] Adapters translate only well-understood framework exceptions.
- [ ] Wrapped exceptions preserve `cause` and do not lose stack traces.
- [ ] No catch-all blocks that continue as if successful.
- [ ] No logging stack traces and rethrowing at every layer.
- [ ] A single error boundary owns final logging per request/job.
- [ ] Client responses contain no stack traces, SQL, or secrets.
- [ ] Retries have clear owners, limits, backoff, and idempotency.
- [ ] Tests prove errors are not swallowed, `cause` is preserved, and internal details are hidden in responses.
- [ ] Logs/metrics include sufficient context without credentials or sensitive data.

## 14. Summary

Clean Architecture requires **keeping error semantics clear across every boundary**:

- Domain/Application define business outcomes and neutral errors that policies must understand.
- Adapters convert framework/SDK exceptions into inner contracts, preserving `cause` without masking failures.
- Use Cases do not log and rethrow the same error; they handle business results and let technical errors propagate to boundaries.
- Error boundaries decide statuses/responses, log once, and never expose internal details.
- Retries belong where the unit of work is owned, bounded and protected by idempotency.
- Tests must catch errors turned into `NotFound`/success, dropped causes, or leaked framework details.

Final review question: **"If the database loses connection, does the system report a single diagnosable error, preserve the root cause, and return a safe message—or turn it into empty data, log four times, and couple the Application to the ORM?"** When the error path is clear from adapter to error boundary, the architecture protects both adaptability and operability.
