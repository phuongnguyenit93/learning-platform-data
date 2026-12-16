# Evolving Input Ports, Output Ports, and Adapters with Controlled Change

## 1. Why must contracts evolve under control?

In Clean Architecture, an input port describes how external callers ask the application to execute a use case; an output port describes what the use case needs from infrastructure; and an adapter translates external protocols or data models into internal contracts.

As the business evolves, these contracts change too. For example, a course enrollment use case initially needs only a student ID and a course ID. Later, the product adds an option to place the student on a waitlist if the class is full. Another requirement needs to search enrollments by status with pagination.

If you modify every interface, caller, fake, adapter, and test all at once, a small change can turn into a large migration. If you add arbitrary fields to the domain or let HTTP/JPA types enter the application layer, the Dependency Rule is broken.

Goals of controlled evolution:
- Keep existing consumers working during the transition period.
- Extend contracts according to use case needs, not framework APIs.
- Isolate legacy system differences inside adapters.
- Roll out new consumers/adapters in reversible steps.
- Remove old contracts only after there is evidence no consumer remains.

## 2. Identify which contract is changing

Before editing code, identify the owner and consumers of each contract:

| Contract | Owner | Common consumers/implementations |
| --- | --- | --- |
| Input port | Application | REST controller, message consumer, batch job |
| Output port | Application | Persistence, payment, catalog, messaging adapters |
| HTTP DTO/schema | Inbound web adapter/API owner | Web/mobile clients, partner integrations |
| Persistence model/schema | Persistence adapter/data owner | ORM, database, migrations |
| Event schema | Producer and consumers by agreement | Message broker, subscriber services |

A change can be compatible at one boundary yet break another. For instance, adding an optional JSON field may be compatible with legacy HTTP clients if they ignore unknown fields; however, adding a component to a Java record can prevent source code calling the old constructor from compiling.

Do not judge compatibility solely by whether the current codebase builds. Evaluate source compatibility, binary compatibility, wire compatibility, semantic compatibility, and data compatibility.

## 3. Compatibility levels to evaluate

| Type | Question | Example of a risky change |
| --- | --- | --- |
| Source | Can consumers still recompile? | Adding an abstract method to an interface |
| Binary | Can already-compiled consumers run with the new library? | Removing/changing a method signature or constructor |
| Wire | Can older clients parse the new payload? | Renaming a field, changing a type or enum value |
| Semantic | Does the same request still mean the same thing? | Changing the default from rejecting to auto-enrolling |
| Data | Can old data still be read after migration? | Changing enum/code values or dropping a column before backfill |

A change is considered safe when consumers are clearly identified and the required compatibility levels are preserved. An additive change is not automatically safe: adding an enum value can break consumers using exhaustive switches; adding a response field can cause strict-schema clients to reject the payload.

## 4. Evolving an input port: adding options while preserving old behavior

Suppose the current input port is:

~~~java
public interface EnrollStudentUseCase {
    EnrollmentResult execute(EnrollStudentCommand command);
}
~~~

There is no need to change the method signature if the command can be extended while keeping the old constructor. Use an immutable class instead of a record when you need to preserve the constructor descriptor for existing Java callers:

~~~java
// EnrollStudentCommand.java
import java.util.Objects;
import java.util.UUID;

public final class EnrollStudentCommand {
    private final UUID studentId;
    private final UUID courseId;
    private final boolean allowWaitlist;

    // Keep the old constructor so existing consumers continue to compile and run.
    public EnrollStudentCommand(UUID studentId, UUID courseId) {
        this(studentId, courseId, false);
    }

    public EnrollStudentCommand(
        UUID studentId,
        UUID courseId,
        boolean allowWaitlist
    ) {
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
        this.allowWaitlist = allowWaitlist;
    }

    public UUID studentId() { return studentId; }
    public UUID courseId() { return courseId; }
    public boolean allowWaitlist() { return allowWaitlist; }
}
~~~

The two-argument constructor preserves the previous business default: do not automatically place the student on the waitlist. The new constructor allows upgraded callers to pass the option explicitly.

This strategy assumes the existing command is already a class with a two-argument constructor. If the current contract is a Java record, changing a record into a class is not a binary-compatible change; keep the old record and introduce a new versioned command/port, or plan a breaking release.

The use case can handle the new option without bringing HTTP or framework types into the application layer:

~~~java
public EnrollmentResult execute(EnrollStudentCommand command) {
    return transactions.required(() -> {
        CourseCapacity capacity = courses.findCapacity(command.courseId());

        if (!capacity.hasSeat()) {
            if (command.allowWaitlist()) {
                UUID entryId = waitlist.add(
                    command.studentId(), command.courseId()
                );
                return EnrollmentResult.waitlisted(entryId);
            }
            throw new CourseFullException();
        }

        Enrollment enrollment =
            Enrollment.start(command.studentId(), command.courseId());
        enrollments.save(enrollment);
        return EnrollmentResult.enrolled(enrollment.id());
    });
}
~~~

The types used by the use case are application contracts, for example:

~~~java
public record CourseCapacity(boolean hasSeat) {}

public interface CourseCapacityPort {
    CourseCapacity findCapacity(UUID courseId);
}

public interface WaitlistPort {
    UUID add(UUID studentId, UUID courseId);
}

public record EnrollmentResult(Status status, UUID referenceId) {
    public enum Status { ENROLLED, WAITLISTED }

    public static EnrollmentResult enrolled(UUID id) {
        return new EnrollmentResult(Status.ENROLLED, id);
    }

    public static EnrollmentResult waitlisted(UUID id) {
        return new EnrollmentResult(Status.WAITLISTED, id);
    }
}
~~~

Place each public top-level type in its own file under application; the snippets above are condensed to focus on the contracts.

If the new requirement significantly changes business semantics or creates a distinct workflow, creating a new input port/use case is usually clearer than adding multiple booleans to an existing command. For example, `JoinCourseWaitlistUseCase` may have its own authorization, policies, and outcomes.

Note: preserving the old constructor maintains source/binary compatibility for Java callers using that constructor, but it does not guarantee every serialization format or framework binding remains compatible. Verify the actual boundaries separately.

## 5. Evolving an output port: avoiding breaking every existing adapter

An older output port might only support aggregate operations:

~~~java
public interface EnrollmentRepository {
    Optional<Enrollment> findById(UUID id);
    void save(Enrollment enrollment);
}
~~~

A new requirement needs an admin screen to search enrollments by status with pagination. Adding an abstract method to `EnrollmentRepository` would force every adapter, fake, and test to implement the new method, even though some implementations do not serve that query.

If the query is a separate capability, create a dedicated port owned by application:

~~~java
public interface EnrollmentSearchPort {
    PageSlice<EnrollmentSummary> search(
        EnrollmentFilter filter,
        EnrollmentPageRequest page
    );
}

public record EnrollmentFilter(
    UUID studentId,
    Enrollment.Status status
) {}

public record EnrollmentPageRequest(int page, int size) {
    public EnrollmentPageRequest {
        if (page < 0 || size < 1 || size > 200) {
            throw new IllegalArgumentException("INVALID_PAGE_REQUEST");
        }
    }
}

public record EnrollmentSummary(
    UUID id,
    UUID studentId,
    UUID courseId,
    Enrollment.Status status
) {}

public record PageSlice<T>(
    List<T> items,
    int page,
    int size,
    long totalItems
) {}
~~~

These types belong to application and must import `java.util.List`, `java.util.UUID`, and the domain `Enrollment`. In a real codebase, they can be grouped under a query model package, without using Spring's `Page`/`Pageable` types as public ports.

A new adapter implements the search port. The old repository keeps its aggregate read/write contract. This follows Interface Segregation: consumers depend only on the capabilities they need.

Do not put Spring Data's `Pageable`, `Page`, or `Specification` into an output port. Application defines neutral pagination semantics; the adapter maps them to the persistence technology's API.

If every implementation genuinely must support the same capability, adding a method can be reasonable. Decide based on contract and ownership rather than a rigid rule of "never modify an interface."

## 6. Adapters are translation layers, not policy decision makers

Suppose the legacy Catalog system returns string statuses `OPEN`, `FULL`, or `PAUSED`, while the application needs a stable result type:

~~~java
public enum CourseAvailability {
    OPEN, FULL, CLOSED
}

public interface CourseAvailabilityPort {
    CourseAvailability find(UUID courseId);
}
~~~

`CourseAvailability` and `CourseAvailabilityPort` are application types, placed in separate files and importing no Catalog client types.

The legacy client contract and response are adapter types:

~~~java
interface LegacyCatalogClient {
    LegacyCourseResponse fetch(UUID courseId);
}

record LegacyCourseResponse(String status) {}

final class CatalogContractException extends RuntimeException {
    CatalogContractException(String message) {
        super(message);
    }
}
~~~

The adapter isolates the legacy client and maps the data:

~~~java
public final class LegacyCatalogAdapter implements CourseAvailabilityPort {
    private final LegacyCatalogClient client;

    public LegacyCatalogAdapter(LegacyCatalogClient client) {
        this.client = client;
    }

    @Override
    public CourseAvailability find(UUID courseId) {
        LegacyCourseResponse response = client.fetch(courseId);

        return switch (response.status()) {
            case "OPEN" -> CourseAvailability.OPEN;
            case "FULL" -> CourseAvailability.FULL;
            case "PAUSED", "CLOSED" -> CourseAvailability.CLOSED;
            default -> throw new CatalogContractException(
                "UNKNOWN_CATALOG_STATUS: " + response.status()
            );
        };
    }
}
~~~

Application knows nothing about legacy class names, JSON properties, or HTTP clients. The adapter is responsible for mapping and throwing a contract error when encountering an unrecognized status.

Do not arbitrarily map unknown values to `OPEN` or `CLOSED` if that could cause incorrect business behavior. For events/responses that can evolve independently, define an explicit unknown-value policy: reject, ignore, quarantine, or map to a safe state according to business requirements.

## 7. Swapping adapters without changing the use case

An output port can have multiple adapters implementing the same contract:
- An adapter calling the legacy API.
- An adapter calling the new API.
- An adapter reading a projection/cache.
- A fake used in unit tests.

The composition root selects the implementation. For example, configuration switching from Catalog API v1 to v2:

~~~java
@Configuration
class CatalogAdapterConfiguration {
    @Bean
    CourseAvailabilityPort courseAvailabilityPort(
        CatalogV2Client client,
        @Value("${catalog.adapter:v1}") String adapterVersion,
        LegacyCatalogClient legacyClient
    ) {
        if ("v2".equals(adapterVersion)) {
            return new CatalogV2Adapter(client);
        }
        return new LegacyCatalogAdapter(legacyClient);
    }
}
~~~

The use case depends only on `CourseAvailabilityPort`. Selecting the adapter is a deployment configuration concern, not an `if` branch in the domain.

The v2 adapter also translates external responses into application types:

~~~java
record CatalogV2Response(boolean enrollmentEnabled, boolean full) {}

interface CatalogV2Client {
    CatalogV2Response fetchAvailability(UUID courseId);
}

final class CatalogV2Adapter implements CourseAvailabilityPort {
    private final CatalogV2Client client;

    CatalogV2Adapter(CatalogV2Client client) {
        this.client = client;
    }

    @Override
    public CourseAvailability find(UUID courseId) {
        CatalogV2Response response = client.fetchAvailability(courseId);
        if (!response.enrollmentEnabled()) return CourseAvailability.CLOSED;
        return response.full()
            ? CourseAvailability.FULL
            : CourseAvailability.OPEN;
    }
}
~~~

For read operations, you can run shadow comparisons to compare old and new adapter results before shifting traffic. For write operations, do not arbitrarily dual-write to two systems: that can create duplicates or diverging state. If write migration is required, design idempotency, outbox, reconciliation, and data source ownership first.

## 8. The Expand – Migrate – Contract process

A safe migration typically has three phases:

### Expand

- Add new ports or capabilities that legacy consumers do not yet need to use.
- Add new adapters and compatible mappings.
- Extend schemas/APIs in a way older consumers can still read.
- Keep defaults with the same previous semantics.
- Add metrics/logs to see which consumers are still using the old contract.

### Migrate

- Switch callers one by one to the new input port/DTO.
- Switch adapters or route traffic through the composition root.
- Run contract tests with providers and consumers.
- Compare old and new outputs where possible.
- Monitor errors, latency, retries, and data discrepancies.

### Contract

- Confirm no consumer is still using the old method/field/adapter.
- Wait until the announced compatibility window expires.
- Delete old contracts, old mapping code, and configuration flags.
- Remove old columns/event fields after data has been backfilled and consumers have migrated.
- Retain necessary migration/rollback notes.

Do not delete old code as soon as new code merges. The timing of the contract phase should be driven by telemetry, version support policy, and rollback capability.

## 9. Testing input port compatibility

Tests ensure the old constructor preserves the old default:

~~~java
@Test
void legacyCommandKeepsWaitlistDisabled() {
    var command = new EnrollStudentCommand(studentId, courseId);

    assertFalse(command.allowWaitlist());
}

@Test
void newCommandCanExplicitlyEnableWaitlist() {
    var command = new EnrollStudentCommand(studentId, courseId, true);

    assertTrue(command.allowWaitlist());
}
~~~

Test the use case for both paths:

~~~java
@Test
void fullCourseStillRejectsLegacyCommand() {
    var useCase = newEnrollStudentUseCase(fullCourse(), fakeWaitlist());

    assertThrows(
        CourseFullException.class,
        () -> useCase.execute(new EnrollStudentCommand(studentId, courseId))
    );
}

@Test
void fullCourseAddsStudentWhenWaitlistIsRequested() {
    var waitlist = new FakeWaitlist();
    var useCase = newEnrollStudentUseCase(fullCourse(), waitlist);

    var result = useCase.execute(
        new EnrollStudentCommand(studentId, courseId, true)
    );

    assertEquals(EnrollmentResult.Status.WAITLISTED, result.status());
    assertTrue(waitlist.contains(studentId, courseId));
}
~~~

The helpers `newEnrollStudentUseCase`, `fullCourse`, and fakes are test fixtures. What matters is proving that legacy callers keep old behavior, new callers receive the new capability, and defaults do not silently change policy.

## 10. Contract tests for output ports and adapters

A contract suite can run against multiple implementations of the same port:

~~~java
// Test subclasses extend this contract and provide their own adapter/fixtures.
abstract class CourseAvailabilityContract {
    protected final UUID courseId =
        UUID.fromString("10000000-0000-0000-0000-000000000001");

    protected abstract CourseAvailabilityPort adapter();
    protected abstract void givenCourseStatus(String status);

    @Test
    void mapsOpenCourse() {
        givenCourseStatus("OPEN");
        assertEquals(CourseAvailability.OPEN, adapter().find(courseId));
    }

    @Test
    void mapsFullCourse() {
        givenCourseStatus("FULL");
        assertEquals(CourseAvailability.FULL, adapter().find(courseId));
    }

    @Test
    void rejectsUnknownStatus() {
        givenCourseStatus("MYSTERY");
        assertThrows(
            CatalogContractException.class,
            () -> adapter().find(courseId)
        );
    }
}
~~~

Create test subclasses for `LegacyCatalogAdapter` and `CatalogV2Adapter`, providing their own fixtures while running the same contract. If the semantics of two providers differ, extract the shared contract and explicitly document intentional differences.

The test source must import `UUID`, JUnit 5 `@Test`/assertions, and the application port types. Use a fixed `courseId` in the base contract so every adapter runs with the same input.

Example subclass providing a configured adapter and a fake client with controllable responses:

~~~java
class LegacyCatalogAdapterTest extends CourseAvailabilityContract {
    private final FakeLegacyCatalogClient client =
        new FakeLegacyCatalogClient();
    private final CourseAvailabilityPort adapter =
        new LegacyCatalogAdapter(client);

    @Override
    protected CourseAvailabilityPort adapter() {
        return adapter;
    }

    @Override
    protected void givenCourseStatus(String status) {
        client.setResponse(new LegacyCourseResponse(status));
    }
}
~~~

Fake transport client:

~~~java
final class FakeLegacyCatalogClient implements LegacyCatalogClient {
    private LegacyCourseResponse response;

    void setResponse(LegacyCourseResponse response) {
        this.response = response;
    }

    @Override
    public LegacyCourseResponse fetch(UUID courseId) {
        return response;
    }
}
~~~

In the contract test, `courseId` is a fixed UUID fixture; `FakeLegacyCatalogClient` only simulates the transport response and contains no business policy.

Adapter integration tests must verify:
- Request path/headers/authentication are correct.
- Timeouts, retries, and error mapping follow policy.
- Optional fields or new enums are handled per contract.
- Database adapters preserve mapping, transactions, and constraints.
- No framework responses or ORM entities escape through the port.

## 11. Architecture tests and rollout

Architecture tests prevent ports from depending back on adapters or frameworks:

~~~java
@ArchTest
static final ArchRule application_must_not_depend_on_adapters =
    noClasses()
        .that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "..adapter..",
            "org.springframework..",
            "jakarta.persistence.."
        );
~~~

Additional rules can ensure:
- Adapters depend on application ports, never the reverse.
- Domain imports no HTTP, messaging, ORM, or SDK libraries.
- There are no dependency cycles across package boundaries.
- Transport DTOs are not used in domain/application.

During production rollout, monitor request counts on the old API version, old message schema counts, mapping error rates, retries, and dead-letter queues. Feature flags help switch adapters safely, but they must have an owner, an expiration date, and a removal plan; do not let flags become permanent branches.

## 12. Anti-patterns and checklist

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Adding an abstract method to a large port | Every adapter/fake must be modified at once | Split the capability into a dedicated port when ownership differs |
| Changing a constructor/signature without preserving compatibility | Legacy Java consumers fail to compile/run | Keep an overload or explicitly version the contract |
| Adding a field while changing the default | Old behavior silently changes | Keep the old default and test semantic compatibility |
| Putting DTOs/framework types into ports | Application depends on adapters | Use application-owned models |
| Adapters containing business policy | Different adapters produce different business outcomes | Keep policy in domain/application |
| Mapping unknown enums to a success value | Invalid data is accepted | Reject/quarantine per contract |
| Running dual-writes without idempotency | Duplicates and data divergence | Outbox, idempotency, reconciliation |
| Deleting old APIs right after deploy | Unmigrated consumers fail | Expand–Migrate–Contract |
| Keeping version flags forever | More code branches and higher maintenance cost | Telemetry and removal deadlines |

Pre-merge checklist:
- Who owns the port and who is consuming it?
- Does the change affect source, binary, wire, semantic, or data compatibility?
- Does the new default preserve existing behavior?
- Should the new capability be a separate port?
- Does the adapter isolate legacy APIs/schemas and handle unknown value mapping?
- Can the composition root select the old or new adapter?
- Are there contract tests running across every implementation?
- Are there tests for both legacy consumers and new consumers?
- Is there telemetry confirming old consumers have migrated off?
- Is there a rollback plan and a removal timeline for compatibility code?

## 13. Summary

Input ports, output ports, and adapters are contracts with specific owners and consumers. Evolving them requires preserving clarity around semantics, compatibility, and mapping responsibilities. Input commands can be extended additively with defaults that preserve old behavior; new capabilities can be separated into dedicated output ports; adapters can translate between old and new APIs without exposing infrastructure details to the use case.

Perform migrations with Expand–Migrate–Contract: expand contracts, migrate consumers incrementally, observe usage evidence, and only then remove old paths. Use unit, contract, adapter integration, and architecture tests to govern both behavior and dependency direction.

**Controlled change means knowing at every step which consumers are affected, how existing behavior is preserved, and what evidence permits removing the compatibility path.**
