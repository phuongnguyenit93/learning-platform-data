# The Mocking Ecosystem on the JVM and the Role of Mockito

When testing Java on the JVM, **mocking** is the technique of replacing a collaborator of the unit under test (*system under test* — SUT) with a *test double* whose behavior is controlled. Mockito is a popular mocking library in Java because it can create doubles, configure return values, and verify interactions with a concise API. However, Mockito only handles **one part** of the testing environment: JUnit or TestNG runs the tests; HTTP, database, and container tools assist with integration testing at other boundaries.

This lesson places Mockito in its proper position within the JVM ecosystem, walks through practical configuration with JUnit 5, and explains when to use Mockito, a hand-written fake, or integration testing tools.

## 1. A Java test uses multiple tools with different roles

Imagine `CheckoutService` calls `PaymentGateway` to charge money and `OrderRepository` to save the result. The goal of a unit test might be: *if payment fails, the order is not saved*. We want to test the service logic without connecting to the payment system or database.

```mermaid
flowchart TB
    T["JUnit 5 / TestNG<br/>test execution, assertions, lifecycle"] --> S["CheckoutService<br/>real SUT"]
    S --> P["PaymentGateway<br/>Mockito stub/mock"]
    S --> R["OrderRepository<br/>Mockito mock or fake"]
    P -. "at runtime" .-> H["HTTP / Payment API"]
    R -. "at runtime" .-> D["JDBC / database"]
    I["WireMock / MockWebServer<br/>HTTP adapter test"] -.-> H
    C["Testcontainers / test database<br/>storage adapter test"] -.-> D
```

In the diagram, JUnit orchestrates the test lifecycle and provides assertions; Mockito replaces collaborators at the **direct boundary** of `CheckoutService`. When you want to verify that the HTTP adapter builds the right request or that the repository executes the right SQL, you shift the SUT scope and use the appropriate integration testing tool. A mock returning configured responses does not prove that the real API or database works.

| Role | Common JVM tools / techniques | What does it solve? |
| --- | --- | --- |
| Test execution and assertions | JUnit Jupiter (JUnit 5), TestNG, AssertJ, Hamcrest | Organizes tests, checks results, reports failures. AssertJ/Hamcrest are assertion libraries; they do not create mocks. |
| Dynamic test double creation | **Mockito**, EasyMock, JMockit | Replaces collaborators, stubs responses, observes or verifies calls via each library's API. |
| Kotlin-friendly mocking | MockK; Mockito with `mockito-kotlin` | Supports Kotlin syntax and language features; choice depends on the project. |
| Hand-written fake/stub | Java class implementing an interface (`implements`), in-memory repository, `Clock.fixed(...)` | Simulates specific behavior without needing a mocking library. |
| Service simulation at the HTTP boundary | WireMock, OkHttp MockWebServer | Receives real HTTP requests from the client and returns controlled responses to test the adapter. |
| Testing with real services in an ephemeral environment | Testcontainers and test databases/message brokers | Runs infrastructure components for integration tests; fundamentally not a Java object mock. |
| Spring testing support | Spring Test, Spring Boot Test, and Mockito integration | Creates/controls the application context and replaces beans in framework-level tests when needed. |

### Why not call everything a “mock”?

*Test double* is the umbrella term. A **stub** primarily supplies predefined data; a **fake** has a simplified yet working implementation; a **mock** in the interaction-based classification records and allows verifying calls; a **spy** observes or adjusts a real object. Mockito calls an object created by `mock(...)` or `@Mock` a *mock*, yet that same object can act as a **stub** when you only use `when(...).thenReturn(...)`, or as an **interactive mock** when you use `verify(...)`.

Mockito also supports `spy(...)` and `@Spy`, but a spy can execute real code, including side effects. Only use it when that real behavior is something the test intentionally needs to preserve.

## 2. Role and scope of Mockito

Mockito operates directly on Java objects passed to the SUT. Its core capabilities include:

1. **Creating mocks:** `Mockito.mock(MyPort.class)` or declaring `@Mock MyPort port`.
2. **Stubbing:** `when(port.find("A")).thenReturn(value)` to control responses, or `thenThrow(...)` to produce intentional errors.
3. **Argument matchers:** `eq(...)`, `any(...)`, `argThat(...)` to match parameters during stubbing or verification. When using a matcher in a Mockito call, every argument in that call must also be expressed with a matcher.
4. **Verification:** `verify(port).save(...)`, `never()`, `times(n)` to verify business-meaningful interactions.
5. **ArgumentCaptor:** captures actual arguments sent to a collaborator and then inspects the properties that must be guaranteed.
6. **JUnit Jupiter support:** `MockitoExtension` creates and manages `@Mock` fields according to the test lifecycle, while also helping detect invalid or unused stubbing.

Mockito can mock many classes and interfaces without requiring you to write `implements` yourself. Support for mocking `final` classes, certain static methods, or constructors depends on the version, *mock maker*, and JVM bytecode instrumentation capabilities. These capabilities should not become the default design choice: if a service accepts an interface via its constructor, mocking at the interface is usually easier to understand and less coupled to implementation details.

**Main limitation:** Mockito does not execute SQL instead of a database, does not send HTTP requests instead of a client, does not validate Spring configuration accuracy, and does not guarantee contracts with a real service. It only simulates calls inside the JVM according to the scenario configured by the test.

## 3. Setting up the Java, JUnit Jupiter, and Mockito environment

The practical examples below use **Java 17+, JUnit Jupiter (JUnit 5), and Mockito**. A Gradle project using Kotlin DSL can be configured as follows:

```kotlin
// build.gradle.kts — illustrative versions; align with your project's BOM/version catalog
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.12.2"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-junit-jupiter:5.18.0")
}

tasks.test {
    useJUnitPlatform()
}
```

These versions are **configuration examples**, not claims of being the latest releases. When applying to a project, use managed versions and verify compatibility with the existing JDK/build tool. `mockito-junit-jupiter` provides `MockitoExtension` and the required Mockito dependencies; if not using the extension, a project might only need `mockito-core` for the basic mocking API.

For Maven, the corresponding test dependencies are:

```xml
<!-- Excerpt inside <dependencies> of pom.xml;
     declare the version properties in your project's Maven configuration. -->
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>${mockito.version}</version>
    <scope>test</scope>
</dependency>
```

Maven also needs a test runner that supports JUnit Platform (such as a compatible Maven Surefire plugin); many projects use a preconfigured parent/BOM. With Gradle, `useJUnitPlatform()` is the first thing to check when JUnit Jupiter tests are not discovered. Common commands are `./gradlew test` (Linux/macOS), `gradlew.bat test` (Windows), or `mvn test` (Maven) in the corresponding project.

### How is `@Mock` initialized?

With JUnit Jupiter:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock PaymentGateway paymentGateway;
}
```

If you forget `@ExtendWith(MockitoExtension.class)` and do not initialize annotations another way, the `@Mock` field can remain `null`. You can also create mocks directly with `Mockito.mock(PaymentGateway.class)` without the extension. When using `MockitoAnnotations.openMocks(this)`, you must close the returned `AutoCloseable` after the test, especially in configurations that manage resources. Do not mix multiple mock initialization mechanisms for the same field.

JUnit 4 uses a different runner/rule than JUnit Jupiter; the examples in this lesson use **JUnit Jupiter**, so do not mechanically apply JUnit 4 syntax.

## 4. Unit test example: Mockito working with JUnit 5

Define a payment gateway port and an audit recording port. Split types into appropriate Java files in the project (each `public` top-level type in a file with the same name; package-private types can live in the same package):

```java
// Illustrative types in the same package
record Order(String id, long amountCents) {}

record PaymentResult(boolean approved, String transactionId) {}

record PaymentAudit(String orderId, String transactionId) {}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountCents);
}

interface AuditRepository {
    void save(PaymentAudit audit);
}

final class CheckoutService {
    private final PaymentGateway paymentGateway;
    private final AuditRepository auditRepository;

    CheckoutService(PaymentGateway paymentGateway,
                    AuditRepository auditRepository) {
        this.paymentGateway = paymentGateway;
        this.auditRepository = auditRepository;
    }

    boolean checkout(Order order) {
        PaymentResult result = paymentGateway.charge(
            order.id(), order.amountCents()
        );

        if (!result.approved()) {
            return false;
        }

        auditRepository.save(
            new PaymentAudit(order.id(), result.transactionId())
        );
        return true;
    }
}
```

`CheckoutService` is the real SUT. Both ports are direct dependencies; the HTTP client and database behind their production implementations are indirect dependencies. The test passes mocks through the constructor to isolate external side effects.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway paymentGateway;
    @Mock AuditRepository auditRepository;

    @Test
    void savesCorrectRecordWhenPaymentSucceeds() {
        Order order = new Order("order-42", 150_000L);
        when(paymentGateway.charge(eq("order-42"), eq(150_000L)))
            .thenReturn(new PaymentResult(true, "tx-99"));

        boolean accepted = new CheckoutService(
            paymentGateway, auditRepository
        ).checkout(order);

        assertTrue(accepted);
        ArgumentCaptor<PaymentAudit> auditCaptor =
            ArgumentCaptor.forClass(PaymentAudit.class);
        verify(auditRepository).save(auditCaptor.capture());
        assertEquals(new PaymentAudit("order-42", "tx-99"),
                     auditCaptor.getValue());
    }

    @Test
    void doesNotSaveRecordWhenPaymentFails() {
        Order order = new Order("order-43", 80_000L);
        when(paymentGateway.charge("order-43", 80_000L))
            .thenReturn(new PaymentResult(false, null));

        boolean accepted = new CheckoutService(
            paymentGateway, auditRepository
        ).checkout(order);

        assertFalse(accepted);
        verifyNoInteractions(auditRepository);
    }
}
```

Role breakdown:

- **JUnit Jupiter:** `@Test` defines a test method; `assertTrue`, `assertFalse`, and `assertEquals` check outputs and observable data.
- **MockitoExtension:** initializes the two `@Mock` fields before each test and supports JUnit Jupiter lifecycle integration.
- **Stubbing:** `when(...).thenReturn(...)` lets you explicitly choose the payment success/failure branch. No network or real gateway configuration is needed.
- **Argument matcher:** `eq(...)` expresses an argument matching condition. In the success example, both arguments in the same call use matchers, following Mockito's rule.
- **Verification and captor:** `verify(auditRepository).save(...)` confirms an audit write command occurred on successful payment; `ArgumentCaptor` inspects the exact data sent. With Mockito's default, a verify call without `times(...)` expects one matching invocation.
- **Disallowed interaction:** `verifyNoInteractions(auditRepository)` expresses the business rule that a failed payment must not save an audit record.

The test confirms how the service reacts to gateway results. It does **not** verify the gateway's REST request, the repository's SQL, or real transactions. Those components can be tested separately with integration/contract tests.

## 5. Why are other tools still needed?

### Testing HTTP clients: WireMock or MockWebServer

If the SUT becomes `HttpPaymentGateway`, mocking the `PaymentGateway` interface itself bypasses all the HTTP code under test. Instead, an HTTP server running during the test can return `200`, `400`, `500`, or an error body according to the scenario while recording requests. WireMock supports request/response stubbing rules, while MockWebServer is convenient for queuing responses and inspecting requests at the protocol level.

For example, to prove that the adapter sends the right headers, method, and JSON, you need the real HTTP client to talk to a test server. A Mockito mock of `PaymentGateway` holds no evidence of this.

### Testing databases: fakes differ from real databases

A hand-written `InMemoryOrderRepository` can store `Order` objects in a `Map` and support fast service tests. However, a fake does not automatically verify SQL, migrations, unique constraints, or transactions. For JDBC/JPA repositories, integration tests with a real compatible database—potentially provided by Testcontainers—are what verify those characteristics.

### Testing Spring context: mocking at the bean boundary

In plain unit tests, you usually just need `new CheckoutService(mockGateway, mockRepository)`; there is no need to spin up a Spring context. For tests that truly need Spring running, the framework provides mechanisms to replace beans with mocks inside the context. For example, newer Spring Framework versions provide `@MockitoBean` (in `spring-test`); `@MockBean` belongs to earlier Spring Boot versions and has been deprecated in newer Boot versions. **Choose the annotation matching your project's Spring version** and avoid mixing them up.

Spring tests carry higher context startup cost than plain unit tests. Only start the context when bean configuration, wiring, or framework behavior itself is what needs to be verified.

### Kotlin projects: APIs and language specifics

Kotlin has `final` classes by default, null-safety, extension functions, and coroutines. You can use Mockito together with `mockito-kotlin` for a more Kotlin-friendly API, or choose MockK when it fits the team's conventions. Do not assume Java examples with `when(...)` can be copied verbatim into Kotlin: `when` is a Kotlin keyword, and idiomatic APIs also differ.

## 6. Notes when working with the JVM and mock makers

Mockito uses mock creation and bytecode instrumentation mechanisms, so certain capabilities depend on the Mockito version, JDK, and active mock maker. Projects on modern Mockito can mock many `final` classes; however, static or constructor mocking are specialized tools and should be tightly scoped.

Example when mocking a static method is unavoidable:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticExampleTest {
    @Test
    void onlyMockStaticWithinRequiredScope() {
        try (MockedStatic<LegacyIdGenerator> ids =
                 mockStatic(LegacyIdGenerator.class)) {
            ids.when(LegacyIdGenerator::nextId).thenReturn("test-id");

            assertEquals("test-id", LegacyIdGenerator.nextId());
        }
    }
}

final class LegacyIdGenerator {
    static String nextId() {
        return java.util.UUID.randomUUID().toString();
    }
}
```

`MockedStatic` must be closed, so `try-with-resources` prevents static mock configuration from leaking into other operations. In new code, an `IdGenerator` interface or `Supplier<String>` passed via the constructor is usually a much more testable boundary. Some newer JDK environments restrict or warn about dynamic agent attachment; if Mockito reports an instrumentation/mock-maker error, check the Mockito–JDK combination, test JVM configuration, and official guidance for the version in use before changing JVM flags. Do not randomly copy `-javaagent` setups or legacy workarounds between projects.

Spies also require care: `when(spy.realMethod())` can invoke the real method immediately during configuration. When you need to stub a method on a spy, the `doReturn(value).when(spy).realMethod()` form is usually safer against side effects during stubbing, though other calls on the spy can still execute real code.

## 7. Signs of a misconfigured environment

| Symptom | Common cause | Reasonable check |
| --- | --- | --- |
| `@Mock` stays `null` | `MockitoExtension` not enabled or annotations not initialized | Check `@ExtendWith(MockitoExtension.class)` with JUnit Jupiter; or create mocks explicitly. |
| JUnit Jupiter tests are not run | Missing JUnit Platform integration/engine or runner configuration | Check `useJUnitPlatform()` in Gradle, Surefire in Maven, and test dependencies. |
| `InvalidUseOfMatchersException` | Mixing literal arguments with matchers in the same Mockito call | Use `eq(literal)` for the remaining arguments, or drop matchers if not needed. |
| `UnnecessaryStubbingException` reported | Stubbed a call not used by the test scenario in strict stubbing mode | Remove the unused stub; only use `lenient` with a clear reason. |
| Class/static mocking fails | Mock maker or JVM instrumentation mechanism not supported in current environment | Check versions, JDK, mock maker/agent configuration, and error logs. |
| Tests pass despite broken HTTP/SQL adapter | Adapter was replaced with Mockito so real adapter code never ran | Add dedicated adapter tests at the HTTP/database boundary. |
| Tests break after refactoring despite correct results | Overly detailed verification of call counts, order, or internal methods | Favor assertions on outputs and business effects; reduce unnecessary interaction checks. |

A helpful habit is to write tests first using simple real data and assertions on results. Only add mocks and corresponding stubs when you need to control I/O dependencies or verify required interactions. That approach limits redundant mocks that make tests hard to read.

## 8. Choosing tools by what you want to prove

| Testing question | Appropriate boundary | Suggested choice |
| --- | --- | --- |
| Does the service reject failed payments and skip saving the audit? | Unit test of `CheckoutService` | JUnit 5 + Mockito on `PaymentGateway` and `AuditRepository`. |
| Need a simple repository across many business tests? | Unit test with in-memory state | Hand-written fake; a mock is not mandatory. |
| Does the HTTP adapter build the right request and handle error statuses/bodies? | Test `HttpPaymentGateway` with real HTTP client | WireMock or MockWebServer. |
| Does the repository map data and handle transactions correctly? | Repository integration test | Appropriate test database; Testcontainers can be used. |
| Does Spring dependency injection wire beans properly? | Spring context test | Spring Test and bean-override mechanisms when needed. |
| Need to stub a suspend function in a Kotlin coroutine service? | Kotlin unit test | Consider MockK or Mockito with the appropriate Kotlin API. |

### Practice exercise

A `NotificationService` takes a pure `TemplateRenderer` and an `EmailSender` that calls SMTP. Choose the right tool for three requirements:

1. Verify the service does not call email sending when the recipient address is blank.
2. Verify the SMTP adapter sends the correct recipient name and email content according to the protocol used by the application.
3. Verify a full registration – email sending – history persistence flow works properly against a real database in a test environment.

**Hints:** (1) JUnit Jupiter with the real `TemplateRenderer` if pure, a mocked `EmailSender`, and `verifyNoInteractions` for the rejected branch; (2) test the adapter through an appropriate SMTP test server, because mocking the interface does not verify the protocol; (3) an integration test with the real adapters and corresponding test infrastructure, where the database can run via Testcontainers. Mockito does not need to be used at every boundary.

**Key takeaway:** JUnit/TestNG answers “what does the test run and assert?”; Mockito answers “which Java collaborators need to be replaced, what should they return, and which interactions must be guaranteed?”; HTTP tools and integration environments answer “does the adapter work properly when communicating with infrastructure?”. Choosing the right test level and isolation boundary keeps tests fast, meaningful, and resilient during refactoring.
