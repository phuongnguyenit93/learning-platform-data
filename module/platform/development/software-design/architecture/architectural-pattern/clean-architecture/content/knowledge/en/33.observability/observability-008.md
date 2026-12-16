# Avoiding Letting Observability Code Override Business Rules or Alter Use Case Outcomes

Logging, metrics, and tracing help operate a system, yet they are not business outcomes. A course-creation request that succeeds must still return success if the metrics exporter temporarily fails; an exception from a Use Case must remain intact if writing a log encounters an error. When observability code alters the outcome, the system has turned an operational concern into part of business policy.

In Clean Architecture, the Domain and Application decide business outcomes. Adapters or decorators in the outer ring add logs, metrics, and traces around the Use Case. This lesson belongs to the **Observability** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, aimed at separating business policy from UI, databases, and frameworks under the Dependency Rule.

The focus is **“Avoiding letting observability code override business rules or alter use case outcomes”**. Examples use Java, JUnit 5, and Micrometer; the same principle applies to OpenTelemetry or other logging frameworks.

## 1. Distinguishing Business Results from Telemetry

A Use Case may return results such as `Created`, `DuplicateName`, or `CourseFull`. That is the result callers rely on to continue processing. Telemetry describes the execution: duration, invocation count, outcome, dependency latency, or operational errors.

| Information Type | Example | Allowed to Alter Use Case Outcome? |
| --- | --- | --- |
| Business result | `CourseCreated`, `DuplicateName` | This *is* the business result |
| Domain event | `CoursePublished`, `EnrollmentCompleted` | Carries business meaning; must be reliably published |
| Log | Use Case started/ended, exception | No |
| Metric | Invocation count, latency, error rate | No |
| Trace/span | Relationship between request and dependency | No |
| Mandatory audit record | Who approved a transaction, who changed permissions | Must follow a dedicated persistence/audit policy |

Do not collapse everything into a single “event” concept. A domain event represents a business occurrence; a telemetry event supports observation. A `CoursePublished` event may trigger another workflow and must be saved in the same transaction via an outbox. A `use_case.completed` metric may be dropped during a telemetry outage without failing the business operation.

An audit record mandated by regulation or security policy is not a best-effort metric or log either. If the business may proceed only after the audit record is durably written, model that requirement as an explicit port and policy; do not silently treat it as ignorable telemetry.

## 2. Ways Observability Code Can Corrupt Behavior

Common mistakes:

- Catching a Use Case exception to log it and then returning a default result, misleading the caller into thinking it succeeded.
- A metrics exporter throwing an exception in `finally`, masking the original exception.
- Logging inside the Domain and adding a logger dependency to an entity.
- Attaching user ID, order ID, or email as metric labels, causing unbounded cardinality growth.
- Logging entire request bodies or payment tokens.
- Retrying a Use Case solely because writing telemetry failed, accidentally re-running side effects.
- Using trace sampling or logging levels to decide whether to execute business logic.

A helpful rule: **telemetry may be incomplete during an outage, but it must never change business decisions or hide business failures**.

## 3. Keeping Domain and Use Cases Independent of Observability Tools

A Use Case should contain only policy:

~~~java
// application/port/in/CreateCourseUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.CreateCourseCommand;
import com.acme.learning.application.model.CreateCourseResult;

public interface CreateCourseUseCase {
    CreateCourseResult execute(CreateCourseCommand command);
}
~~~

~~~java
// application/model/CreateCourseCommand.java
package com.acme.learning.application.model;

public record CreateCourseCommand(String title, int capacity) {}
~~~

~~~java
// application/model/CreateCourseResult.java
package com.acme.learning.application.model;

public sealed interface CreateCourseResult
        permits CreateCourseResult.Created,
                CreateCourseResult.DuplicateName {
    record Created(String courseId) implements CreateCourseResult {}
    record DuplicateName() implements CreateCourseResult {}
}
~~~

~~~java
// application/port/out/CourseWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseWriter {
    boolean existsByNormalizedTitle(String title);
    void save(Course course);
}
~~~

The interactor executes business rules and does not need to know Micrometer, SLF4J, OpenTelemetry, or Spring:

~~~java
// application/usecase/CreateCourseInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.CreateCourseUseCase;
import com.acme.learning.application.port.out.CourseWriter;
import com.acme.learning.domain.course.Course;

public final class CreateCourseInteractor implements CreateCourseUseCase {
    private final CourseWriter courses;

    public CreateCourseInteractor(CourseWriter courses) {
        this.courses = courses;
    }

    @Override
    public CreateCourseResult execute(CreateCourseCommand command) {
        if (courses.existsByNormalizedTitle(command.title())) {
            return new CreateCourseResult.DuplicateName();
        }

        var course = Course.create(command.title(), command.capacity());
        courses.save(course);
        return new CreateCourseResult.Created(course.id());
    }
}
~~~

Do not add `MeterRegistry`, `Logger`, `Span`, `HttpServletRequest`, or `ApplicationContext` to the interactor's constructor. If correlation context is needed, inbound adapters or tracing instrumentation establish it at the boundary.

## 4. Using a Decorator to Observe the Use Case from Outside

The decorator implements the same input port, invokes the real Use Case, and records the result. It lives in adapters/infrastructure, not in the Domain.

~~~java
// adapter/observability/UseCaseTelemetry.java
package com.acme.learning.adapter.observability;

public interface UseCaseTelemetry {
    void completed(String useCase, String outcome, long durationNanos);
    void failed(String useCase, String category, long durationNanos);
}
~~~

~~~java
// adapter/observability/ObservedCreateCourseUseCase.java
package com.acme.learning.adapter.observability;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.CreateCourseUseCase;

public final class ObservedCreateCourseUseCase
        implements CreateCourseUseCase {
    private final CreateCourseUseCase delegate;
    private final UseCaseTelemetry telemetry;

    public ObservedCreateCourseUseCase(
            CreateCourseUseCase delegate,
            UseCaseTelemetry telemetry) {
        this.delegate = delegate;
        this.telemetry = telemetry;
    }

    @Override
    public CreateCourseResult execute(CreateCourseCommand command) {
        long started = System.nanoTime();

        try {
            CreateCourseResult result = delegate.execute(command);
            String outcome = result instanceof CreateCourseResult.Created
                    ? "created" : "duplicate";

            safely(() -> telemetry.completed(
                    "create_course", outcome, elapsedSince(started)));
            return result;
        } catch (RuntimeException failure) {
            String category = failure instanceof IllegalArgumentException
                    ? "invalid_input" : "unexpected";

            safely(() -> telemetry.failed(
                    "create_course", category, elapsedSince(started)));
            throw failure;
        }
    }

    private static long elapsedSince(long started) {
        return Math.max(0L, System.nanoTime() - started);
    }

    private static void safely(Runnable observation) {
        try {
            observation.run();
        } catch (RuntimeException telemetryFailure) {
            // Telemetry is best-effort; it must not replace business outcome.
            // Report telemetry pipeline health through an independent channel.
        }
    }
}
~~~

The decorator returns the exact result object and rethrows the exact exception from the delegate. Telemetry runtime errors are isolated. Do not catch `Throwable`: serious JVM errors such as `OutOfMemoryError` should not be swallowed.

In large systems, a generic decorator can serve many Use Cases instead of writing a separate class for each one. In that case, use an abstraction to name operations and map outcomes from a finite set of values, avoiding reflection or arbitrary class names becoming metric labels.

## 5. Recording Metrics with Low-Cardinality Labels

A Micrometer adapter can translate telemetry into timers and counters:

~~~java
// adapter/observability/MicrometerUseCaseTelemetry.java
package com.acme.learning.adapter.observability;

import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.TimeUnit;

public final class MicrometerUseCaseTelemetry
        implements UseCaseTelemetry {
    private final MeterRegistry registry;

    public MicrometerUseCaseTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void completed(
            String useCase, String outcome, long durationNanos) {
        registry.timer(
                "application.use_case.duration",
                "use_case", useCase,
                "outcome", outcome)
            .record(durationNanos, TimeUnit.NANOSECONDS);
    }

    @Override
    public void failed(
            String useCase, String category, long durationNanos) {
        registry.timer(
                "application.use_case.duration",
                "use_case", useCase,
                "outcome", "failed")
            .record(durationNanos, TimeUnit.NANOSECONDS);

        registry.counter(
                "application.use_case.failures",
                "use_case", useCase,
                "category", category)
            .increment();
    }
}
~~~

Suitable labels are typically operation, outcome, bounded error category, or a finite set of dependency names. Avoid putting values that vary per request into labels:

- arbitrary user ID, email, tenant ID.
- order ID, course ID, payment ID.
- full URLs with path parameters.
- exception messages, SQL, or tokens.

Identifiers may appear in controlled traces/logs when needed for investigation, whereas metric labels need low cardinality to avoid creating millions of time series.

## 6. Placing the Decorator at the Composition Root

The Composition Root combines the real interactor with the telemetry adapter:

~~~java
@Configuration
class UseCaseConfiguration {
    @Bean
    CreateCourseUseCase createCourseUseCase(
            CourseWriter courseWriter,
            MeterRegistry meterRegistry) {
        var interactor = new CreateCourseInteractor(courseWriter);
        var telemetry = new MicrometerUseCaseTelemetry(meterRegistry);

        return new ObservedCreateCourseUseCase(interactor, telemetry);
    }
}
~~~

The Application still receives only `CreateCourseUseCase`. It does not look up `MeterRegistry` from a container or read observability configuration. The decorator can be replaced with an unobserved implementation in tests or special environments without changing business policy.

If the system uses tracing, place spans in a similar adapter/decorator. Trace context is passed through instrumentation or message metadata; do not add vendor `Span` or `TraceContext` types to Domain entities.

## 7. Tests Proving the Decorator Preserves Business Results

The first test verifies that the Use Case returns the exact result and telemetry only records it:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ObservedCreateCourseUseCaseTest {
    private static final CreateCourseCommand COMMAND =
            new CreateCourseCommand("Clean Architecture", 20);

    @Test
    void returnsTheExactBusinessResultAndRecordsOutcome() {
        var expected = new CreateCourseResult.Created("course-42");
        var telemetry = new RecordingTelemetry();
        CreateCourseUseCase delegate = command -> expected;

        var observed = new ObservedCreateCourseUseCase(delegate, telemetry);
        var actual = observed.execute(COMMAND);

        assertSame(expected, actual);
        assertEquals("create_course", telemetry.useCase);
        assertEquals("created", telemetry.outcome);
        assertTrue(telemetry.durationNanos >= 0);
    }

    private static final class RecordingTelemetry implements UseCaseTelemetry {
        String useCase;
        String outcome;
        String failureCategory;
        long durationNanos;

        public void completed(String useCase, String outcome, long durationNanos) {
            this.useCase = useCase;
            this.outcome = outcome;
            this.durationNanos = durationNanos;
        }

        public void failed(String useCase, String category, long durationNanos) {
            this.useCase = useCase;
            this.failureCategory = category;
            this.durationNanos = durationNanos;
        }
    }
}
~~~

The next test is a method in the same test class, verifying that the original exception is unchanged:

~~~java
// Method in ObservedCreateCourseUseCaseTest.
@Test
void rethrowsTheOriginalUseCaseException() {
    var failure = new IllegalStateException("course store unavailable");
    var telemetry = new RecordingTelemetry();
    CreateCourseUseCase delegate = command -> {
        throw failure;
    };

    var observed = new ObservedCreateCourseUseCase(delegate, telemetry);
    var thrown = assertThrows(
            IllegalStateException.class, () -> observed.execute(COMMAND));

    assertSame(failure, thrown);
    assertEquals("unexpected", telemetry.failureCategory);
}
~~~

`assertSame` matters more than merely checking exception type: it proves the decorator does not wrap, replace, or mask the original exception.

## 8. Testing That Telemetry Failures Do Not Alter Use Case Outcomes

This test directly guards the lesson's requirement:

~~~java
// Method in ObservedCreateCourseUseCaseTest.
@Test
void telemetryFailureDoesNotReplaceSuccessfulBusinessResult() {
    var expected = new CreateCourseResult.Created("course-42");
    UseCaseTelemetry brokenTelemetry = new UseCaseTelemetry() {
        public void completed(String useCase, String outcome, long duration) {
            throw new IllegalStateException("metrics exporter unavailable");
        }
        public void failed(String useCase, String category, long duration) {
            throw new IllegalStateException("metrics exporter unavailable");
        }
    };

    CreateCourseUseCase delegate = command -> expected;
    var observed = new ObservedCreateCourseUseCase(delegate, brokenTelemetry);

    assertSame(expected, observed.execute(COMMAND));
}
~~~

And when the Use Case fails, a telemetry error must not mask the business exception:

~~~java
// Method in ObservedCreateCourseUseCaseTest.
@Test
void telemetryFailureDoesNotMaskUseCaseFailure() {
    var businessFailure = new IllegalArgumentException("invalid course");
    UseCaseTelemetry brokenTelemetry = new UseCaseTelemetry() {
        public void completed(String useCase, String outcome, long duration) {
            throw new IllegalStateException("metrics exporter unavailable");
        }
        public void failed(String useCase, String category, long duration) {
            throw new IllegalStateException("metrics exporter unavailable");
        }
    };

    CreateCourseUseCase delegate = command -> {
        throw businessFailure;
    };
    var observed = new ObservedCreateCourseUseCase(delegate, brokenTelemetry);

    var thrown = assertThrows(
            IllegalArgumentException.class, () -> observed.execute(COMMAND));

    assertSame(businessFailure, thrown);
}
~~~

These two tests clearly separate failure policy: telemetry is typically best-effort; the Use Case outcome stays intact. If telemetry fails frequently, operations should have a dedicated alert for the telemetry pipeline rather than failing business requests.

## 9. Avoiding Duplicate Logging and Logging at the Right Boundary

Do not log the same exception at every layer and rethrow. A final error boundary for the request or job is usually where the stack trace is logged; a decorator can record failure metrics or span status without logging the stack trace a second time.

Logs should carry useful context:

- Correlation/request ID.
- Use Case or operation name.
- Outcome/error category.
- Relevant dependency and duration.
- Process ID or message ID for asynchronous workflows.

Do not log passwords, bearer tokens, payment credentials, cookies, unnecessary personal data, or full request bodies. Exception messages from SDKs can also contain payloads/credentials; classify and sanitize them before logging.

If an error is already handled into an expected business result such as `DuplicateName`, usually record an outcome metric or appropriate audit event rather than logging a stack trace at `ERROR` level.

## 10. Distinguishing Best-Effort Telemetry from Mandatory Auditing

Some recording activities are part of an invariant or compliance obligation:

- Recording who approved a loan.
- Preserving a trail of administrative permission changes.
- Recording terms acceptance before activating an account.
- Storing transaction records needed for reconciliation.

These records must not be treated like a metric that can be dropped. If business requirements state that an operation may not complete without persisting the audit, define an `AuditTrailPort` or write the audit in the appropriate transaction/outbox. Tests must prove behavior when the audit store fails.

Conversely, losing a metric data point or a span export should normally never trigger a business rollback. Explicitly state the failure policy for each kind of observation data rather than relying on a single catch-all approach.

## 11. Tracing and Correlation Must Not Pollute the Business Model

Trace context connects an HTTP request with Use Cases, databases, and message consumers. Inbound adapters extract context from standard headers; instrumentation creates spans; outbound adapters inject context into downstream calls.

Do not add `traceId`, `Span`, `HttpServletRequest`, or `MDC` to Domain constructors merely to carry correlation. For asynchronous messages, store correlation/causation IDs in the envelope or protocol metadata, and restore context at the consumer boundary.

Trace sampling only decides whether a span is recorded. It must never decide whether to run a Use Case, save data, or emit a domain event.

## 12. Verifying Instrumentation Does Not Alter Semantics

Beyond decorator unit tests, include these checks:

| Scenario | Assertion |
| --- | --- |
| Use Case returns `Created` | Caller receives exact result; one completion observation is recorded |
| Use Case returns `DuplicateName` | Caller still receives `DuplicateName` |
| Use Case throws an exception | The exact same exception is rethrown |
| Metrics registry fails | Business result does not change |
| Logging/tracing exporter fails | Request does not fail |
| Sampling disabled | Business logic still runs completely |
| HTTP/message retry | Telemetry does not re-trigger an extra Use Case execution |
| Mandatory audit fails | Outcome follows audit policy, not mistaken for ordinary telemetry |

Use fake telemetry to test failure behavior deterministically. With Micrometer, `SimpleMeterRegistry` can verify metric names, tags, and counts without calling a production exporter in unit tests.

## 13. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Domain entity calls `Logger`/`MeterRegistry` | Domain depends on operational tools | Observe in adapters/decorators |
| Metrics exception replaces business result | Request fails because of exporter | Isolate telemetry failures |
| Catching Use Case exception and returning success | Masks business errors | Preserve original result/exception |
| Logging stack traces at every layer | Duplicate logs, hard to investigate | One final error boundary logs it |
| Metric tags contain user/order ID | Cardinality explodes | Tag by finite operation/outcome |
| Logging full requests/tokens | Leaks sensitive data | Redact and allowlist fields |
| Using trace sampling to skip Use Cases | Changes business behavior | Sampling applies only to telemetry |
| Treating mandatory audit as best-effort | Loses required evidence | Dedicated audit port and failure policy |

## 14. Review Checklist

- [ ] Domain/Application do not depend on logging, metrics, or tracing SDKs.
- [ ] Telemetry is attached at adapters/decorators or instrumentation boundaries.
- [ ] Decorators return the exact result and preserve Use Case exceptions.
- [ ] Metrics/logging/exporter errors do not alter business outcomes under the chosen policy.
- [ ] Use Cases are never retried solely because telemetry failed.
- [ ] Metric labels have low cardinality and contain no arbitrary IDs.
- [ ] Logs contain no credentials, tokens, or unnecessary personal data.
- [ ] Trace context is propagated at boundaries without adding vendor types to the Domain.
- [ ] Domain events are distinguished from telemetry events.
- [ ] Mandatory auditing has its own contract, durability, and failure policy.
- [ ] Tests cover telemetry success, telemetry failure, and business exception preservation.

## 15. Summary

Observability code must help understand the system without becoming part of business policy:

- Domain/Application decide results, invariants, and domain events.
- Adapters/decorators record logs, metrics, and traces outside the Use Case.
- Telemetry failures are isolated so they never mask original results or exceptions.
- Metric labels have low cardinality; logs and traces do not expose sensitive data.
- Mandatory audits are modeled separately, never confused with best-effort telemetry.
- Tests must prove that enabling, disabling, or breaking telemetry does not change Use Case semantics.

Final review question: **“If the metrics exporter stops working right when creating a course, does the caller still receive the exact business result; and if the Use Case fails, does the original exception remain intact for the error boundary to handle?”** If tests prove both, instrumentation stands cleanly on the outside of the boundary.
