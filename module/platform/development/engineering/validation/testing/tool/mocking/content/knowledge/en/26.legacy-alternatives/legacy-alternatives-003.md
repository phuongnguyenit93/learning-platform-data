# JMockit: Capability Scope and Version-Specific Integration Requirements

> **Chapter:** Other Tools and Legacy Code. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson introduces **JMockit 1.x** in the context of Java testing with test doubles and Mockito: the library can create mocks, record expectations, verify interactions, intercept `static`/`final`/constructor calls, and use `MockUp` to replace parts of behavior. The focus is on **knowing which capabilities belong to which versions, what JVM agent/JUnit/JDK configuration is required, and when to keep or replace a legacy test**, rather than trying to mock everything simply because the tool allows it.

## 1. Why Understand JMockit When the Module Focuses on Mockito?

In many Java projects predating widespread constructor injection, unit tests may depend on a class that directly invokes:

- `new LegacyHttpClient(...)` in the middle of a business method;
- `static LegacyClock.now()` to read the current time;
- An SDK with `final` methods or a complex initialization workflow;
- A repository or message publisher created through a factory/static singleton that cannot simply be swapped with an `@Mock` field.

**JMockit** was designed to support testing even these cases by transforming the behavior of classes loaded by the JVM. It provides **Expectations**, **Verifications**, **MockUp/Faking**, and **@Tested** to help set up the object under test.

Yet broader technical capability does not imply a better design choice. For new code, we generally prefer:

1. Running the **real SUT** and pure business rules.
2. Extracting HTTP, SQL, clocks, randomness, or messaging behind an injectable interface/adapter/factory.
3. Using Mockito `mock`/`when`/`verify`, stateful fakes, or real objects depending on the goal.
4. Keeping JMockit only where there is a **specific legacy need**, with verified JDK and test runner configuration.

This lesson helps you read legacy JMockit tests, recognize version limits, and decide on usage scope. **It does not aim to encourage intercepting private methods or replacing the algorithm under test.**

## 2. Capability Map of JMockit

JMockit 1.x is commonly described in three API groups:

| Group | Representative APIs | Purpose | Warning |
| --- | --- | --- | --- |
| **Mocking / Expectations** | `@Mocked`, `@Injectable`, `new Expectations() {{ ... }}` | Control collaborator responses, set expected call counts | Can affect an entire **type** rather than a single instance when using `@Mocked`. |
| **Verifications** | `new Verifications() {{ ... }}`, `VerificationsInOrder`, `withCapture()` | Verify calls after the SUT runs, capture arguments, and verify meaningful order | Verifying all internal calls makes tests very brittle. |
| **Faking / MockUp** | `new MockUp<T>() { @Mock ... }`, `Invocation` | Replace implementations of specific methods, constructors, or static methods within scope | Works via instrumentation; wrong scope can leak into other tests. |

In addition, `@Tested` can instantiate and wire the SUT depending on library capabilities. JMockit also includes a code coverage tool, though **coverage is an independent feature**, not proof that business tests are correct.

### 2.1. Mock Is Not Stub, Fake, or Spy in the Same Sense

- **Mock:** an object/type whose behavior is replaced, capable of recording and verifying interactions.
- **Stub:** canned responses from expectations, such as a payment gateway returning a transaction ID.
- **Fake:** a working yet simplified implementation, such as an in-memory repository.
- **Spy or partial mock:** some calls are replaced while the rest can execute for real.

In JMockit, **`MockUp` is the name of a specialized faking API**—it does not mean every object patched with `MockUp` is a stateful fake like `InMemoryRepository`. It is typically **method replacement via bytecode instrumentation**, not a normal injected `Map`-backed implementation.

## 3. `@Mocked`, `@Injectable`, and `@Tested`: Do Not Confuse Scopes

Three annotations commonly seen in legacy JMockit code:

| Annotation | Role | What to Remember |
| --- | --- | --- |
| `@Mocked` | Applies mocking to a **type**; can affect all instances of that type, including ones created by the SUT itself | Broad scope; you must know which objects are intercepted. |
| `@Injectable` | Mocks a **single instance** that can be injected/passed into the SUT | More appropriate when the test explicitly passes collaborators via constructor. |
| `@Tested` | Creates/prepares the object under test; has version-dependent injection mechanics | The SUT is expected to **run real code**, not be mocked itself. |

Consider a service taking a dependency through its constructor:

```java
class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
```

If a test uses `@Injectable PaymentGateway gateway` and creates `new CheckoutService(gateway)`, the boundary and tracked object are clear. By contrast, `@Mocked SomeConcreteClient` can intercept even newly constructed instances to which the test holds no direct reference.

**Do not treat `@Tested` as an exact clone of Mockito's `@InjectMocks`.** The two libraries have different injection/instantiation rules that have also changed across versions. In educational examples, constructing the SUT directly via its constructor keeps it transparent which instance is real and which is mocked.

## 4. Java Example: Testing a Service via Injected Collaborators

Let's use a booking confirmation service. It adds a surcharge via a dependency, then publishes a confirmation. The problem is intentionally kept simple so **static or constructor mocking is not required**.

### 4.1. Production Code

Java 17 is used for `record`s; build setups can replace records with regular classes if a legacy project runs an older JDK. Place in `src/main/java/training/jmockitlegacy/BookingService.java`:

```java
package training.jmockitlegacy;

import java.util.Objects;

record BookingRequest(String bookingId, String region, long baseCents) {}

record BookingReceipt(String bookingId, long totalCents) {}

interface FeePort {
    long feeCents(String region);
}

interface BookingPublisher {
    void publish(BookingReceipt receipt);
}

public final class BookingService {
    private final FeePort fees;
    private final BookingPublisher publisher;

    public BookingService(FeePort fees, BookingPublisher publisher) {
        this.fees = Objects.requireNonNull(fees, "fees");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
    }

    public BookingReceipt confirm(BookingRequest request) {
        if (request == null
                || request.bookingId() == null
                || request.bookingId().isBlank()
                || request.region() == null
                || request.region().isBlank()
                || request.baseCents() <= 0) {
            throw new IllegalArgumentException("Invalid booking");
        }

        long fee = fees.feeCents(request.region());
        if (fee < 0) {
            throw new IllegalStateException("Invalid fee");
        }

        long total = Math.addExact(request.baseCents(), fee);
        BookingReceipt receipt =
                new BookingReceipt(request.bookingId(), total);
        publisher.publish(receipt);
        return receipt;
    }
}
```

The real service is responsible for **input validation**, **adding the fee**, **creating the receipt**, and **publishing only after a valid result**. `FeePort` and `BookingPublisher` are two dependencies that may contact external systems and are therefore controlled in unit tests.

### 4.2. JUnit Jupiter Test Using JMockit `Expectations`/`Verifications`

Place in `src/test/java/training/jmockitlegacy/BookingServiceJMockitTest.java`:

```java
package training.jmockitlegacy;

import mockit.Expectations;
import mockit.Injectable;
import mockit.Verifications;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class BookingServiceJMockitTest {

    @Test
    void calculatesFeeAndPublishesConfirmation(
            @Injectable FeePort fees,
            @Injectable BookingPublisher publisher
    ) {
        BookingService sut = new BookingService(fees, publisher);

        // RECORD: dependency response in the success branch.
        new Expectations() {{
            fees.feeCents("VN");
            result = 2_500L;
            times = 1;
        }};

        // ACT: run the real SUT.
        BookingReceipt actual =
                sut.confirm(new BookingRequest("BK-1", "VN", 100_000L));

        // ASSERT: business output checked by JUnit.
        BookingReceipt expected = new BookingReceipt("BK-1", 102_500L);
        assertEquals(expected, actual);

        // VERIFY: check contractually required side effect.
        new Verifications() {{
            publisher.publish(expected);
            times = 1;
        }};
    }

    @Test
    void negativeFeeMustNotPublish(
            @Injectable FeePort fees,
            @Injectable BookingPublisher publisher
    ) {
        BookingService sut = new BookingService(fees, publisher);

        new Expectations() {{
            fees.feeCents("VN");
            result = -1L;
        }};

        assertThrows(IllegalStateException.class,
                () -> sut.confirm(
                        new BookingRequest("BK-2", "VN", 50_000L)
                ));

        new Verifications() {{
            publisher.publish((BookingReceipt) any);
            times = 0;
        }};
    }
}
```

**Requirements to run the example:** the JUnit Jupiter engine must be configured, the JMockit version in use must support the corresponding JUnit/JDK, and the test JVM must start with the agent required by that version. This lesson provides illustrative source code only; **this test suite has not been executed on the project machine**.

### Explaining the JMockit Details

- `@Injectable` creates a test collaborator; we pass it directly to the SUT constructor.
- `new Expectations() {{ ... }}` configures the response for `fees.feeCents("VN")` before running the SUT.
- `result = 2_500L` sets the return value of the mock call.
- `times = 1` expects the matching call exactly once. In JMockit, invocation counts can be applied during recording or verification.
- `new Verifications() {{ ... }}` checks that the publisher received the data produced by the SUT.
- `publisher.publish((BookingReceipt) any); times = 0;` protects the error branch: do not publish.
- `assertEquals` and `assertThrows` are **JUnit**, not JMockit APIs.

Mock only collaborators, never `BookingService`. If `BookingService` were also mocked, the addition, validation, and publish condition would no longer be tested.

**Boundary note:** `2_500L` is a test stub; it does not prove that the real `FeePort` implementation computes fees accurately. Real fee-calculation logic requires its own tests.

## 5. How to Read `Expectations`: Record, Replay, and Verify

JMockit follows a record–replay–verify model, but does not require an explicit `replay(mock)` call like EasyMock.

```text
             RECORD
    new Expectations() {{
        dependency.call(...);
        result = value;
        times = 1;
    }};
             |
             v
       REAL SUT RUNS
    sut.execute(...);
             |
             v
            VERIFY
    new Verifications() {{
        collaborator.notify(...);
        times = 1;
    }};
             |
             v
     JUnit reports PASS / FAIL
```

Expectations are recorded by **calling methods on JMockit-mocked objects** inside the initializer block of `Expectations`. Special fields like `result`, `times`, `minTimes`, and `maxTimes` carry meaning only within that API context.

### Do Not Confuse JMockit Syntax with Mockito

| Task | JMockit | Mockito |
| --- | --- | --- |
| Mock dependency | `@Injectable` / `@Mocked` | `@Mock` / `mock(Type.class)` |
| Stub response | `new Expectations() {{ port.call(); result = value; }}` | `when(port.call()).thenReturn(value)` |
| Throw exception | `result = new IllegalStateException(...)` inside matching expectation | `thenThrow(...)`, `doThrow(...)` |
| Count calls | `times = 1` / `minTimes` / `maxTimes` | `verify(port, times(1))` |
| Verify arguments | `new Verifications() {{ port.call(expected); }}` | `verify(port).call(expected)` |
| Check order | `VerificationsInOrder` | `InOrder` |
| Capture arguments | `withCapture()` | `ArgumentCaptor` |

Neither library **replaces JUnit assertions**: the test must still assert the SUT's return values, exceptions, or observable state.

Do not mix syntax between the two APIs. `org.mockito.Mock` is a different annotation from `mockit.Mock` used inside `MockUp`; `@Mocked` belongs to JMockit. If a project uses both, avoid confusing static imports and clearly identify which library each test uses.

## 6. Extended Scope: `static`, `final`, Constructors, and Self-Instantiated Objects

What historically made JMockit popular in legacy projects was its ability to intercept calls that were hard to swap via injection:

| Target | What JMockit 1.x Can Support | Why Caution Is Needed |
| --- | --- | --- |
| **Interface or normal class** | Mock instance calls, record responses/verifications | Usually easier to replace with Mockito mocks/injection. |
| **`final` method/class** | Instrumentation capability to mock some `final` types | Depends on version/JDK and class loading; not every type is always supported. |
| **`static` method** | Record expectations or fake a static method with implementation | Easily causes broad impact, especially if the static method holds state or global side effects. |
| **Constructor** | Mock expectations or fake constructors by signature | Real validation/initialization logic may be skipped; the test does not protect the real constructor. |
| **Objects created with `new` inside SUT** | Type-wide mocking without requiring SUT injection from test | Broadens test double impact beyond a single object instance. |
| **Class initializer `static { ... }`** | Faking has special APIs in some versions | Class initialization runs once per JVM; risk of state that cannot easily be restored. |
| **Private methods** | API/behavior was **progressively restricted and removed** across versions | Do not treat this as a reliable capability in later JMockit 1.x releases. |

Example of an SUT creating its own client:

```java
package training.jmockitlegacy;

class LegacyDispatchClient {
    LegacyDispatchClient(String endpoint) {}

    String send(String payload) {
        throw new UnsupportedOperationException("Real remote call");
    }
}

final class LegacyDispatchService {
    String dispatch(String payload) {
        return new LegacyDispatchClient("https://legacy.invalid")
                .send(payload);
    }
}
```

With a `@Mocked LegacyDispatchClient` mock, JMockit can intercept instances of that type, including newly instantiated ones inside the SUT. Illustrative syntax:

```java
import mockit.Expectations;
import mockit.Mocked;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyDispatchServiceTest {
    @Test
    void avoidsRealRemoteCall(@Mocked LegacyDispatchClient client) {
        new Expectations() {{
            client.send("HELLO");
            result = "ACK";
        }};

        assertEquals(
                "ACK",
                new LegacyDispatchService().dispatch("HELLO")
        );
    }
}
```

This test **checks that `LegacyDispatchService` retrieves and returns the expected response when the client is mocked**. It **does not check** that the constructor actually set the right endpoint or that the remote API accepted the request.

If the endpoint is part of the contract, add a test capable of observing constructor arguments or **refactor to inject a factory** and verify `factory.create(endpoint)`. Do not infer from `"ACK"` that the real endpoint is right.

## 7. Faking API: `MockUp` and `@Mock`

`MockUp<T>` defines fake methods for a target class. Methods in the fake class are marked with `mockit.Mock` (not `org.mockito.Mock`).

Example of a class reading system time:

```java
package training.jmockitlegacy;

final class LegacyTime {
    static long nowMillis() {
        return System.currentTimeMillis();
    }
}

final class ExpiryService {
    boolean isExpired(long deadlineMillis) {
        return LegacyTime.nowMillis() > deadlineMillis;
    }
}
```

Test illustrating replacing a static method:

```java
package training.jmockitlegacy;

import mockit.Mock;
import mockit.MockUp;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class LegacyTimeFakeTest {
    @Test
    void usesFixedTimeInsteadOfSystemClock() {
        new MockUp<LegacyTime>() {
            @Mock
            long nowMillis() {
                return 1_500L;
            }
        };

        ExpiryService sut = new ExpiryService();

        assertTrue(sut.isExpired(1_400L));
        assertFalse(sut.isExpired(1_500L));
    }
}
```

`MockUp` may fit legacy code that lacks a clock seam, but in new code consider:

```java
// Sketch of alternative design:
import java.time.Clock;
import java.time.Instant;

Clock fixed = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        java.time.ZoneOffset.UTC
);
```

Passing `Clock` into `ExpiryService`'s constructor lets tests use a fixed clock **without instrumenting static methods**. That yields cleaner responsibilities whenever the code can be changed.

### 7.1. Faking Constructors with `$init`

The JMockit Faking API uses the special method name `$init` to target a constructor with a matching signature. Illustrative sketch:

```java
new MockUp<LegacyDispatchClient>() {
    @Mock
    void $init(String endpoint) {
        // The real constructor may not execute.
        // Here we only illustrate intercepting the call and reading the argument.
        if (endpoint == null) {
            throw new IllegalArgumentException("endpoint required");
        }
    }

    @Mock
    String send(String payload) {
        return "ACK:" + payload;
    }
};
```

This snippet applies to `LegacyDispatchClient` from section 6, not a complete test class. **Do not take a constructor-faking test as proof that the real constructor validates properly or builds valid state.**

### 7.2. `Invocation` and Proceeding to the Real Method

A fake method can accept `mockit.Invocation` as its first parameter, access arguments/the instance, and in some cases call `invocation.proceed()` to invoke the real implementation. However, this increases coupling to bytecode and real side effects.

If a test has to fake multiple internal steps and selectively `proceed()` per branch, re-examine **the SUT's boundaries**: extracting an HTTP client, clock, or builder factory into an explicit collaborator allows much cleaner tests.

### 7.3. Do Not Casually Fake Class Initializers

JMockit has a `$clinit` faking mechanism in some versions, but a JVM static initializer runs only once. If you replace it with fake code when the class is loaded, static fields normally initialized during real class loading may never receive their normal values within that test JVM.

Therefore, do not use `$clinit` faking as a quick fix for hard-to-configure tests; prefer redesigning initialization or running isolated tests with a well-understood lifecycle.

## 8. Version Matrix: Milestones That Changed Integration

**Do not look at the name `jmockit` and assume all code/tutorials share one API.** The official history of the 1.x line records several notable changes:

| JMockit 1.x Milestone | Info from Official Development History | Impact When Reading / Upgrading Tests |
| --- | --- | --- |
| **1.23 — 04/2016** | Dropped support for mocking `private` methods/constructors via Expectations API; deprecated `NonStrictExpectations` | Do not copy private mocking or `NonStrictExpectations` from very old tutorials. |
| **1.26 — 07/2016** | Added JUnit 5 support at milestone **5.0.0-M1** | That was milestone-era support, **not** a guarantee for modern JUnit Jupiter. |
| **1.40 — 06/2018** | Required JDK 7+ for test runs; dropped JDK 6 | Match the library against the project's JDK, not just the lesson's source level. |
| **1.42 — 08/2018** | `-javaagent` became a **mandatory** JVM startup argument | Declaring the dependency alone is not enough: Maven/Gradle/IDE must launch the test JVM with the agent. |
| **1.45 — 01/2019** | Disallowed annotation mocking on Java SE collection/map interfaces | Watch out for old tests with `@Mocked List`/`@Injectable Map`. |
| **1.46 — 03/2019** | Added support for **JUnit 5.4.0** | For newer JUnit releases, verify empirically rather than assuming compatibility. |
| **1.47 — 06/2019** | Removed `Deencapsulation`; `@Mock` fakes targeting private methods/constructors became errors | Many old posts about bypassing `private` no longer hold from this release onward. |
| **1.48 — 08/2019** | Dropped partial **class** mocking via `new Expectations(TargetClass.class)` | For cases needing partial method/static/constructor faking, documentation directs toward `MockUp`. |
| **1.49 — 12/29/2019** | Official development history still lists this as the **current release** of that published line | Do not treat a 2019 release as verified compatibility for JDK 17/21+ or current JUnit. |

This table captures **API changes/limits by release** as documented by the official JMockit 1.x project, not an exhaustive test matrix across every JDK/framework. **Forks or same-named artifacts from other publishers** may have newer versions and different support histories; always verify the exact `groupId:artifactId:version` before adding them to a build.

**Key point:** JMockit 1.47 was not "the first version that could mock private methods," it was the milestone that **clamped down on faking private methods**. When reading legacy code, distinguish *technical capabilities that once existed* from *recommended/still-working APIs*.

Source for milestones: [JMockit Development history](https://jmockit.github.io/changes.html).

## 9. Compatibility Matrix Must Be Verified, Never Assumed

For a JMockit release to run in a project, it must be compatible **simultaneously** across multiple layers:

```text
        Source/test code
              |
              v
  JMockit API version / artifact
              |
              v
     JUnit 4 / Jupiter / TestNG
              |
              v
  JDK & JVM instrumentation rules
              |
              v
  Maven Surefire / Gradle Test / IDE runner
              |
              v
  Other javaagent (JaCoCo, Mockito/Byte Buddy ...)
              |
              v
  Real runtime behavior of test suite
```

| Layer | Question to Verify | Signs of Incompatibility |
| --- | --- | --- |
| **JMockit version** | Do `Expectations`/`MockUp` still have the signatures used by the tests? | Compile errors, `NoSuchMethodError`, or unsupported annotations. |
| **JUnit/TestNG version** | Does the runner/engine recognize and execute JMockit's hooks? | `@Mocked`/`@Injectable` remain uninitialized; test parameter injection fails. |
| **JDK** | Does class instrumentation work on the newer bytecode/JVM/modules? | `IllegalAccessError`, `InaccessibleObjectException`, class transformation failure. |
| **Java agent** | Does the test JVM load the JMockit agent **before the test framework runs**? | `JMockit didn't get initialized`, instrumentation inactive. |
| **Coverage agent** | Do multiple agents conflict when transforming the same class? | Class transformation errors, inaccurate coverage, or tests failing only with JaCoCo enabled. |
| **Mockito inline mocking** | Do mock makers/bytecode instrumentation conflict on the same types? | Tests pass individually but fail when run together in the suite. |
| **Build runner/IDE** | Does the IDE run config use the same JVM args as Gradle/Maven? | CLI passes while IDE fails, or vice versa. |

### 9.1. Java 17/21 Is Not Guaranteed Just Because Docs Say "Java 7+"

The JMockit tutorial states JDK 7+ as the minimum requirement at the time of writing; it **does not** certify that JMockit 1.49 was tested against or works on Java versions released years after 2019.

Community reports exist regarding the combination **JMockit 1.49 + JaCoCo + Java 17** hitting class instrumentation conflicts. That is an **incident report**, not a claim that every Java 17 project fails. On newer JDKs, testing against the project's actual configuration is mandatory. Reference: [JMockit issue #729](https://github.com/jmockit/jmockit1/issues/729).

**Do not blindly copy `--add-opens` flags or reorder agents from blog posts** without inspecting the specific error. Every module-opening argument must have a sound operational and security rationale. Bypassing a module error does not guarantee every mocking API works properly.

## 10. Integration Requirements: Dependency and `-javaagent`

### 10.1. Maven — Declare the Artifact for the Chosen Version

Illustrative configuration **for the official 1.49 line**:

```xml
<properties>
    <jmockit.version>1.49</jmockit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.jmockit</groupId>
        <artifactId>jmockit</artifactId>
        <version>${jmockit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

In Maven Surefire/Failsafe, the test JVM must be configured with the agent. Schematic configuration:

```xml
<configuration>
    <argLine>
        -javaagent:"${settings.localRepository}/org/jmockit/jmockit/${jmockit.version}/jmockit-${jmockit.version}.jar"
    </argLine>
</configuration>
```

**Do not copy the `argLine` snippet into a real build while overlooking existing settings.** The project may already use `argLine` set by JaCoCo/Surefire; overwriting it silently disables other agents. Combine options properly and verify loading order against the exact plugin/JDK documentation.

The JUnit engine and Surefire provider must also be compatible; JMockit **does not supply a JUnit Jupiter test engine** if the build lacks one.

### 10.2. Gradle — Agent Passed to the `Test` Task JVM

The Groovy DSL example below shows **how to attach the agent**, without claiming a given version combination will run cleanly on newer JDKs:

```groovy
def jmockitVersion = "1.49"

repositories {
    mavenCentral()
}

configurations {
    jmockitAgent
}

dependencies {
    // Add JUnit Jupiter API/engine and versions matching
    // the project's dependency management.
    testImplementation "org.jmockit:jmockit:$jmockitVersion"
    jmockitAgent "org.jmockit:jmockit:$jmockitVersion"
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()

    doFirst {
        def agentJar = configurations.jmockitAgent.singleFile
        jvmArgs "-javaagent:${agentJar.absolutePath}"
    }
}
```

**Note:** A Java agent must be active **at JVM startup**. In Gradle, test-process JVM args must be configured before the test JVM forks; placing `jvmArgs` inside `doFirst` illustrates configuring before the test task runs, though projects should still verify actual JVM arguments or centralize configuration to avoid conflicting with other task settings.

Do not call `System.setProperty("javaagent", ...)` inside a test as a substitute for `-javaagent`; that does not make the JVM load a premain agent.

### 10.3. IDE and CI Must Use Equivalent Configurations

In an IDE, running a test with a standalone JUnit run configuration may **not inherit** JVM args from Gradle/Maven. Before concluding JMockit is broken:

1. Check whether the IDE delegates execution to Gradle/Maven or uses its built-in JUnit runner.
2. Confirm `-javaagent` is actually passed to the test JVM.
3. Confirm the agent JAR matches the exact version on the test classpath.
4. Run a minimal test with `@Injectable` and `Expectations` to confirm instrumentation.
5. Repeat on CI with the same JDK, runner, and coverage agents.

Do not maintain "manual run instructions" outside standard build configuration. If CI needs extra JVM args, encode them per the project's maintenance conventions and document the compatibility rationale.

## 11. Minimal Smoke-Test Suite Before Keeping JMockit

When upgrading from JDK 8 or 11 to JDK 17/21, do not immediately run the entire suite and blame every failure on the application. Prepare **a small, independent group of tests** to verify each needed capability.

| Smoke Test | What You Need to See | If It Fails, Suspect |
| --- | --- | --- |
| **JUnit discovery** | `@Test` is discovered and run by the runner | JUnit Platform/Jupiter engine or provider. |
| **JMockit initialization** | `@Injectable` receives a mock instance | Missing agent, unintegrated test runner, version mismatch. |
| **Expectations + verification** | Stubs apply properly; verify counts work | API error, JUnit integration, class transformation. |
| **MockUp static** | Static method is faked within valid test scope | Instrumentation, class loading, module permissions. |
| **Constructor interception** | SUT executes `new` on legacy class yet test controls behavior | Constructor signature, mock scope/version. |
| **JaCoCo + JMockit** | Tests run and report coverage without transform errors | Agent/bytecode conflicts, ordering/configuration. |
| **Mockito + JMockit** | Tests from both libraries run individually and together | Two instrumentation mechanisms overlapping. |
| **IDE and CI** | Identical results across both | Differing JVM args/JDK/test runner. |

If an advanced feature **is not used in the codebase**, do not include it in the smoke matrix just because JMockit has it. Conversely, if the suite relies heavily on faking statics or constructors, verify those exact scenarios.

For projects spanning multiple JDK versions, use a **pipeline matrix**: one axis for JDK/test runner, the other for the pinned JMockit artifact. Record pass/fail outcomes and root causes; do not extrapolate "runs on Java 11" into "will run on Java 21."

## 12. Limits That Should Not Be Solved by "Deeper Mocking"

### 12.1. Private Methods Are Implementation Details

JMockit used to allow ways to intercept private members in older versions, but its API history **progressively removed/restricted them**: Expectations stopped supporting private methods in 1.23, and `@Mock` fakes targeting private methods/constructors became errors in 1.47.

Therefore, do not introduce `Deencapsulation` tricks in new code. `Deencapsulation` was also removed in 1.47. Tests should invoke **public behavior**, let private logic run for real, and assert outputs/side effects.

If a private method is overly complex with its own axis of change, consider extracting it into a domain collaborator and testing that collaborator's API directly. Do not widen visibility solely so tests can "touch" a helper.

### 12.2. Pure Static Helpers Need No Faking

If a static method merely computes a pure formula, run it for real and assert the result. Reserve static faking for hard-to-control dependencies such as system clocks or global SDKs **when no cleaner design path is available yet**.

### 12.3. Real Constructors Are Untested When Replaced

If you fake a constructor that validates an endpoint is non-null, the test with the faked constructor can pass while the real implementation is broken. Add dedicated tests for the real constructor or integration/contract tests for the adapter.

### 12.4. Do Not Habitually Mock Value Objects, Collections, or Records

A `BookingRequest` or `BookingReceipt` with concrete values should be constructed for real. JMockit 1.45 even disallowed annotation mocking on several Java SE collection/map interfaces. Mocking pure data obscures tests and forfeits value-based assertions.

## 13. Comparing JMockit with Modern Mockito by Testing Goal

| Goal | JMockit 1.x | Modern Mockito | What to Consider |
| --- | --- | --- | --- |
| Mock an injected interface | `@Injectable` + `Expectations` | `@Mock`/`mock` + stubbing | Usually pick whichever tool the project standardizes on. |
| Stub response | `result = ...` | `thenReturn` / `thenThrow` | Keep assertions on the SUT, not just checking stubs. |
| Verify interactions | `Verifications`, `times` | `verify`, `times` | Lock down only contractually required interactions. |
| Capture arguments | `withCapture` | `ArgumentCaptor` | Use when outputs alone cannot observe side effects. |
| Verify order | `VerificationsInOrder` | `InOrder` | Only when order is a genuine requirement. |
| Mock static | JMockit Expectations/Faking per version | `mockStatic` with compatible mock maker | Requires controlling scope, instrumentation, and JDK. |
| Intercept `new` | Constructor/type mocking, `MockUp` | `mockConstruction` when mock maker supports | Prefer injecting a factory whenever possible. |
| Partial mock/fake | `MockUp` + `Invocation` | `spy`/`doReturn` or refactor | Avoid side effects and internal code coupling. |
| Pure test | Neither needed | Neither needed | JUnit + real objects is usually cleanest. |

**Important point:** Modern Mockito can also mock many static methods, constructors, and final types in supported configurations. Hence it is no longer valid to claim "we must use JMockit because Mockito can never mock statics/constructors." Nevertheless, mock maker details and support must always be verified against the **project's Mockito/JDK versions**.

### When to Keep JMockit?

You can retain a group of legacy JMockit tests if:

- The tests genuinely need to intercept dependencies that cannot be injected immediately.
- The version combination **has been smoke-tested on the current JDK**.
- Maintainers understand the agent, faking scope, and failure diagnostics.
- The tests protect public behavior rather than "passing by mocking every helper."

### When to Migrate Gradually Toward Mockito or Fakes/Injection?

Consider migrating if:

- Java/JUnit/coverage upgrades cause the JMockit agent to fail or block the pipeline.
- Many tests fake private/static state, breaking on any refactor.
- Production code already has clean seams: constructor injection, `Clock`, client interfaces, repositories.
- Maintainers struggle with double-brace `Expectations`/`Verifications` and an infrequently maintained framework dependency.
- A test can be simplified to JUnit + real objects + one or two Mockito mocks.

You do not have to migrate the whole suite in one commit. Pick tests with the highest instrumentation risk or clearest contract value and migrate in batches.

## 14. Controlled Migration of a JMockit Test to Mockito

Suppose the SUT already accepts `FeePort` and `BookingPublisher` via constructor as in section 4. JMockit static/construction mocking is no longer needed. We can write the Mockito version:

```java
package training.jmockitlegacy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class BookingServiceMockitoTest {
    @Test
    void calculatesFeeAndPublishesReceipt() {
        FeePort fees = mock(FeePort.class);
        BookingPublisher publisher = mock(BookingPublisher.class);
        BookingService sut = new BookingService(fees, publisher);

        when(fees.feeCents("VN")).thenReturn(2_500L);

        BookingReceipt expected =
                new BookingReceipt("BK-1", 102_500L);

        BookingReceipt actual = sut.confirm(
                new BookingRequest("BK-1", "VN", 100_000L)
        );

        assertEquals(expected, actual);
        verify(publisher).publish(expected);
    }
}
```

**What stays the same:** the real SUT, input data, expected result, publish side effect, and the rule "fee depends on region."

**What changes:** the mock-creation tool and stubbing/verification syntax. This is a **test-double migration**, not a change in production behavior.

A safe migration workflow:

1. **Capture the contract** via existing assertions: outputs, exceptions, side effects.
2. Identify what JMockit mocked at **type** scope versus what was a single collaborator.
3. Introduce constructor/factory seams if needed, without refactoring business logic simultaneously.
4. Write the equivalent Mockito test and run side-by-side on the target JDK.
5. Run integration tests for real adapters to avoid false confidence when both mock suites hide I/O.
6. Confirm no remaining tests need JMockit before removing `-javaagent` from the build.
7. Re-check coverage/runners after removing the agent, as removing an agent can change suite behavior elsewhere.

### Cases That Cannot Be Translated Mechanically

If an old test uses `MockUp` to fake a `static` method or constructor in non-injectable code, translating directly to Mockito `when` **will not** intercept static/`new` calls. You must pick one of two paths:

- Use `mockStatic` or `mockConstruction` with a compatible mock maker, scope, and runtime; or
- **Refactor a seam** to inject a `Clock`/`ClientFactory` and use ordinary mocks.

With static/construction mocking, both libraries can hit JDK/agent limits. Refactoring the design is usually the more durable solution.

## 15. Common Errors When Integrating or Upgrading

| Symptom | Possible Cause | Priority Troubleshooting Step |
| --- | --- | --- |
| `JMockit didn't get initialized` | Test JVM did not load the required agent | Check `-javaagent` in Maven/Gradle/IDE and the actual JAR. |
| Tests run on JUnit 4 but not Jupiter | JUnit engine or JMockit version/hook mismatch | Check JUnit 5 support history and current runner/engine. |
| `@Mocked`/`@Injectable` are not populated | Agent/extension/hook did not run or wrong version | Run minimal smoke test; verify initialization before debugging SUT. |
| `@Mock` fake targeting private method errors out | JMockit 1.47+ removed this target type | Test public behavior or extract a collaborator; drop private tricks. |
| `Deencapsulation` fails to compile | API was removed in 1.47 | Remove private reflection dependency; use constructor injection/redesign. |
| `NonStrictExpectations` fails to compile | Old API removed after deprecation | Switch to `Expectations`/`Verifications` per version. |
| `new Expectations(SomeClass.class)` fails | Partial mocking on **classes** dropped in 1.48 | If justified, use `MockUp` or refactor. |
| Java 17 + coverage class transform failure | Agent/JaCoCo/bytecode incompatibility in that combo | Run smoke tests with/without coverage; inspect logs/issues for exact versions. |
| IDE passes but CI fails | Different JVM args/JDK/test runner | Compare command-line and effective test JVM args. |
| Tests fail when run alongside Mockito | Overlapping mock/instrumentation mechanisms or leaked state | Run groups separately, identify transformed classes, consider separate forks. |
| Broad class mock affects other tests | `@Mocked` or fake applied beyond intended scope | Narrow scope, use `@Injectable`/factory injection, avoid global fakes. |
| Tests pass even when real behavior is broken | Mocked SUT logic or faked critical constructors/helpers | Run real implementations at the right layer and add integration tests. |
| `withCapture` captures wrong data | Mismatched args/types/calls or misplaced verify | Inspect actual invocations; limit capture to boundaries needing observation. |
| Adding `--add-opens` fixes one test while others fail | Distinct issues lumped together as "JPMS" | Identify exact instrumentation and version root causes. |

**Correct debugging order:** (1) Which JDK? (2) Which JMockit artifact and version? (3) Which JUnit/TestNG runner? (4) Does the test JVM have the agent? (5) Are other agents present? (6) Which mock APIs are used? Only once all tooling layers are clear should you inspect SUT logic and data.

## 16. Practice Exercises

### Exercise A — Determine Capability Scope

Given an `OrderService` that takes an injected `PaymentGateway`, yet calls `LegacyClock.nowMillis()` and `new AuditClient()`.

Split into three tests: payment business logic, time handling, and audit logging. State which test can use normal Mockito mocks, which may need `MockUp`/static/construction mocking before refactoring, and which should have an accompanying integration test.

### Exercise B — Read an `Expectations` Test

In the `BookingServiceJMockitTest` example in section 4, explain the meaning of `@Injectable`, `result`, `times = 1`, and `Verifications`. Identify which logic executes for real and which is stubbed.

### Exercise C — Distinguish JUnit 5 Milestone Support from Current Runtime

A project uses a JUnit Jupiter version newer than 5.4, JDK 17, and JMockit 1.49. Should you conclude this combination is compatible solely because release history notes JUnit 5 support at 1.26 and JUnit 5.4.0 at 1.46?

**Task:** propose a smoke matrix and explain why compatibility **cannot be guaranteed** without running on the real combination.

### Exercise D — Fix a Missing Agent Error

A Gradle test reports JMockit failed to initialize, even though `org.jmockit:jmockit` is on the test runtime classpath. Point out the difference between a **test dependency** and a **JVM premain agent**. Write the `-javaagent` configuration for the test task and describe how to align IDE and CI.

### Exercise E — Identify Deprecated/Removed Legacy APIs

Read four pseudo-snippets:

```text
NonStrictExpectations
Deencapsulation.setField(...)
new Expectations(LegacyClient.class) { ... }
new MockUp<LegacyClient>() { @Mock void privateHelper() { ... } }
```

Use the version table in section 8 to explain why each must change on JMockit 1.49. Do not try to recreate private mocking with reflection just to keep old tests green.

### Exercise F — Capture Arguments

Write a verification for `BookingPublisher.publish(BookingReceipt)`, using `withCapture()` to retrieve the published receipt and assert `bookingId` and `totalCents` with JUnit. Compare with Mockito's `ArgumentCaptor`: different syntax, same goal of observing boundary arguments.

### Exercise G — Plan a Legacy Test Migration

A suite has 200 JMockit tests: 160 mock injected interfaces only, 30 fake a static clock, and 10 fake an SDK constructor.

Propose a batched plan: migrate interface tests first, inject `Clock` via constructor where possible, handle the SDK via a factory or scoped construction mocking, run old/new suites side-by-side, and remove the agent only when zero tests depend on it.

### Exercise H — Spot False Confidence

A test mocks `FeePort` to return 2,500 cents, asserts `BookingReceipt.totalCents()` is right, and concludes "the real payment system collected 102,500 cents." Explain why that conclusion is false and identify the contract/integration test layer required to verify the real gateway.

## 17. Checklist for Version-Specific Integration Verification

- [ ] I know the exact **`groupId:artifactId:version`** of JMockit, without mixing fork histories with the official line.
- [ ] I have verified the APIs in use: `@Mocked`, `@Injectable`, `Expectations`, `MockUp`.
- [ ] I remember the milestones: JUnit 5 M1 (1.26), JUnit 5.4.0 (1.46), mandatory `-javaagent` (1.42).
- [ ] I do not use `Deencapsulation` or legacy private faking on 1.47+.
- [ ] I do not assume `new Expectations(TargetClass.class)` still supports partial class mocking from 1.48 onward.
- [ ] I do not treat JMockit 1.49 as a compatibility guarantee for JDK 17/21+.
- [ ] I have verified the appropriate JUnit Jupiter/TestNG runner and that annotations are initialized properly.
- [ ] I have confirmed the test JVM launches with `-javaagent` pointing to the right JAR, not merely having the dependency on the classpath.
- [ ] I do not overwrite `argLine` or coverage agent JVM args recklessly.
- [ ] I have dedicated smoke tests for the static/constructor/faking features actually used.
- [ ] I have checked for conflicts with JaCoCo/Mockito inline if the suite shares instrumentation.
- [ ] I keep the SUT and key business logic running for real, mocking only dependencies needing isolation.
- [ ] I verify only interactions belonging to the contract, avoiding locking down helpers or unnecessary ordering.
- [ ] I understand tests using mocks do not prove adapters or external services work properly.
- [ ] I have a plan to switch to constructor/factory injection or Mockito when JMockit blocks upgrades.
- [ ] I do not treat a passing test in the IDE or on one JDK as proof for all CI environments.

## 18. References and Conclusion

Useful references for checking version differences:

- [JMockit — Introduction / Running tests](https://jmockit.github.io/tutorial/Introduction.html): dependency setup and `-javaagent` requirements.
- [JMockit — Mocking](https://jmockit.github.io/tutorial/Mocking.html): `@Mocked`, `@Injectable`, `Expectations`, `Verifications`, argument capturing, and mocking scope.
- [JMockit — Faking](https://jmockit.github.io/tutorial/Faking.html): `MockUp<T>`, `@Mock`, `$init`, `$clinit`, and `Invocation`.
- [JMockit — Development history](https://jmockit.github.io/changes.html): official 1.x milestones from JUnit support to API/private-mocking changes.
- [JMockit GitHub issue #729](https://github.com/jmockit/jmockit1/issues/729): example community report on challenges combining JMockit/JaCoCo/Java 17; treat as evidence of one scenario, not an official support matrix.

**Conclusion:** JMockit 1.x offers strong capabilities when isolating legacy dependencies instantiated with `new`, `static` calls, or hard-to-inject APIs. Yet **each capability must be evaluated within version-specific API limits and actual JVM configuration**, especially with JUnit Jupiter, newer JDKs, and coexisting Java agents. When source code can be redesigned, running the real SUT, constructor/factory injection, appropriate Mockito/fakes, and integration tests for adapters typically yield tests that are clearer, less instrumentation-dependent, and more resilient to refactoring.
