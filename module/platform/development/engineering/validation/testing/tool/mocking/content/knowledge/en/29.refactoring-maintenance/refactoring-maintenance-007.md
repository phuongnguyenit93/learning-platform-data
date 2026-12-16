# Upgrading Mockito, JUnit, and the JDK Step by Step with Verification

A Java project may be running stably on JUnit 4, an older Mockito version, and JDK 11 or 17. When migrating to JUnit Jupiter, a newer Mockito, and a modern JDK, swapping multiple dependencies at once and re-running the entire suite often leaves the team unable to tell whether a failure comes from **business logic, test fixtures, the test engine, bytecode instrumentation, the build tool, or the JDK itself**.

A safer strategy is **upgrading one axis at a time, recording evidence at each step, and keeping a clear rollback path**. This is especially important for test modules using test doubles and Mockito: changes in default answers, strict stubbing, mock makers, mock injection, or how JUnit instantiates tests can turn a test red even when application functionality has not changed.

> Rule: **Keep the behavior you protect intact, change one group of causes per step, verify on the exact target runtime, and merge only when you know precisely what changed.** Never treat "compiles cleanly" or "same number of passing tests as before" as the sole proof.

This lesson belongs to the **Refactoring and Maintenance** chapter. Examples use Java 17, JUnit Jupiter, and Mockito to test a real service; JUnit 4 snippets illustrate controlled migration. Library and JDK versions in real systems must be chosen from the documentation **of the exact version being deployed**; never copy a "latest version" list that may already have changed.

## 1. Learning Objectives

After this lesson, you can:

1. Separate upgrades of the **JDK**, **JUnit Platform/Jupiter**, **Mockito**, and **build plugins**.
2. Capture a baseline covering toolchains, dependency graphs, test counts, runtimes, and pre-existing failures.
3. Build a compatibility matrix across JDK, build tool, JUnit engine, Mockito, and instrumentation.
4. Understand the roles of `JUnit Platform`, `JUnit Jupiter`, and `JUnit Vintage`, and why changing the `@Test` import alone is not enough.
5. Migrate a JUnit 4 / Mockito runner test to JUnit Jupiter / `MockitoExtension` scenario by scenario.
6. Handle changes to `@Before`, `@Rule`, expected exceptions, timeouts, and parameterized tests.
7. Distinguish strict stubbing, mock maker, agent, and JPMS errors from business regressions.
8. Keep mocks, stubs, fakes, spies, and static/construction mocks at their proper boundaries while refactoring.
9. Set up build/test/CI verification across multiple JDKs without changing too many variables at once.
10. Establish go/no-go criteria, rollback plans, and dependency cleanup before merging.
11. Distinguish service unit tests from adapter integration/contract tests after upgrading.
12. Write a migration report stating evidence, limitations, and remaining checks.

## 2. Why Upgrading Three Things at Once Is Hard to Diagnose

Suppose a single upgrade changes:

- JDK 17 → 21.
- JUnit 4 runner → JUnit Jupiter engine.
- Mockito 3/4 → Mockito 5 or newer.
- Gradle/Maven test-execution plugins.
- Byte Buddy, JaCoCo, or Java agent configuration.

If CI reports:

```text
Tests run: 0
```

the cause usually lies in **test discovery / test engine or build configuration**, not Mockito stubbing.

If CI reports:

```text
UnnecessaryStubbingException
```

the test **did run**, yet the fixture may not match the enforced strict stubbing rules.

If CI reports:

```text
Could not initialize inline Byte Buddy mock maker
```

check JDK/instrumentation/agent compatibility rather than rushing to edit `when(...).thenReturn(...)`.

If CI reports:

```text
expected: <255000> but was: <240000>
```

this may be a **business regression**; verify the actual outcome before blaming framework upgrades.

**A single pull request changing five axes at once makes root-cause isolation far harder.** Split it into independently comparable checkpoints.

## 3. Axes to Manage Independently

| Axis | Components | Primary Risks |
| --- | --- | --- |
| Language & runtime | Compiler JDK, `--release`, test runtime JDK | Incompatible bytecode, reflective access, agents |
| Build | Gradle wrapper/Maven, compiler plugin, Surefire/Failsafe | Tests not discovered, wrong classpath, toolchain fails to run |
| JUnit | Platform, Jupiter API/Engine, Vintage, extensions | 0 tests run, lifecycle shifts, different assertions/runners |
| Mockito | `mockito-core`, `mockito-junit-jupiter`, mock maker | Strictness, default answers, final/static mocks, proxies |
| Bytecode/coverage | Byte Buddy, JaCoCo, ASM, agent config | Class transformation failure, altered coverage, VM warnings |
| App framework | Spring TestContext/Boot version, AOP | Wrong bean instance mocked, context fails to start |
| Test design | DI seams, matchers, captors, spies, global state | Tests brittle under refactoring, false positives/negatives |

These axes interact, yet **should not be treated as one monolithic change**. You may need to upgrade a build plugin first so it supports the new JDK; however, mark that step explicitly as a **prerequisite** and re-run the baseline right after it.

## 4. Prerequisites That Cannot Be Replaced by "Tests Still Pass"

Before picking versions, confirm:

1. **Minimum JDK of each dependency**: do any target Mockito/JUnit versions drop support for an older JDK still used for building or testing?
2. **Does the build tool run on the target JDK**: are the Gradle wrapper / Maven runtime and plugins proven compatible?
3. **Is the test engine on the runtime classpath**: Jupiter engine, and Vintage while JUnit 4 tests remain?
4. **Does Byte Buddy / the mock maker support the target JDK's bytecode**?
5. **Does CI allow Java agents or dynamic attach** if inline/static/constructor mocking tests exist?
6. **Can JaCoCo or other agents** process the new class file format?
7. **Does Spring / the test framework** explicitly support the chosen versions?
8. **Do JPMS/module boundaries** block runtime reflection or agent access?

Any real blocker here must be resolved before upgrading; **never** take a few simple passing tests as proof that the whole suite is compatible.

## 5. Checkpoint-Based Upgrade Diagram

```mermaid
flowchart TD
    A["Record baseline on old stack"] --> B{"Is baseline trustworthy?"}
    B -- "Not yet" --> C["Classify failures/flakiness, stabilize fixtures"]
    C --> B
    B -- "Yes" --> D["Check compatibility & build prerequisites"]
    D --> E["Pin dependencies & test engine, keep current JDK"]
    E --> F["Migrate one group JUnit 4 -> Jupiter"]
    F --> G{"Unit + integration + discovery PASS?"}
    G -- "No" --> H["Fix root cause or rollback checkpoint"]
    H --> F
    G -- "Yes" --> I["Upgrade Mockito, verify mock maker/strictness"]
    I --> J{"Mock/spy/static tests PASS?"}
    J -- "No" --> H
    J -- "Yes" --> K["Run on new JDK, adjust toolchain/agent"]
    K --> L{"CI matrix and canary tests PASS?"}
    L -- "No" --> H
    L -- "Yes" --> M["Remove old dependencies, report, and merge"]
```

This is a **reference order**, not a rigid law. If the current project is too old for target JUnit Jupiter or Mockito versions to support the old JDK, **upgrade the minimum JDK/toolchain first** per compatibility requirements and verify immediately after each change. The invariant rule is **each checkpoint has a small scope and its own evidence**.

## 6. Capture a Baseline Before Touching Dependencies

A useful baseline captures:

| Kind of Info | Examples to Record | Purpose |
| --- | --- | --- |
| JDK | `java -version` and CI JDK | Know which VM runs the tests |
| Build tool | `./gradlew --version` or `mvn -version` | Know the actual wrapper/runtime |
| Dependency graph | Mockito, Byte Buddy, JUnit, JaCoCo, Spring versions | Catch transitively pulled versions |
| Test discovery | Count of discovered tests/classes | Catch "BUILD SUCCESSFUL yet 0 tests" |
| Unit test status | Green/red/disabled + reasons | Avoid blaming pre-existing debt on the upgrade |
| Integration test status | Which DB/HTTP/Spring tests run | Avoid skipping critical boundaries |
| Execution time | Median or typical duration | Spot suites slowed down by agents/contexts |
| Flaky tests | Known unstable tests | Separate new from pre-existing |
| Coverage & quality gates | Collection setup and current thresholds | Avoid comparing metrics across mismatched configs |

**Do not record only the number of test source files.** A `@Test` source file can go undiscovered if the engine/config is wrong; reporting the **actual number of executed tests** is what matters.

### Recommended Inspection Commands

```bash
# Reference commands for whoever performs the migration;
# not steps required to run inside this lesson content.
java -version
./gradlew --version
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency mockito-core \
  --configuration testRuntimeClasspath
./gradlew test
```

On Windows PowerShell, use `.\gradlew.bat` and write each command on **a single line**. With Maven, inspect `mvn -version`, `mvn dependency:tree`, and `mvn test`. Run via the **pinned wrapper** to minimize machine differences.

While authoring this lesson, running build/test scripts is not required; this is a **workflow for teams executing real upgrades**.

## 7. Record Evidence Instead of "It Works on My Machine"

Create a comparison table after each checkpoint:

| Checkpoint | JDK | JUnit engine | Mockito | Tests discovered | Failures | Conclusion |
| --- | --- | --- | --- | ---: | ---: | --- |
| B0 — baseline | old | current | current | 315 | 0 | Trusted baseline |
| B1 — build/JUnit | old | Jupiter + Vintage | current | 315 | 0 | Discovery preserved |
| B2 — Mockito | old | Jupiter + Vintage | target | 315 | 1 | Not passed; diagnose |
| B3 — JDK | new | Jupiter + Vintage | target | — | — | Start only once B2 is green |

**The numbers above are hypothetical examples**, not results from the current module.

If `B2` fails, isolate that specific test, fix it, or roll back. Never jump ahead to `B3` hoping a JDK change will make the error disappear.

### What Makes a Good Checkpoint?

- Only one intentional group of versions/configs changes.
- Corresponding dependency graph and test discovery logs exist.
- Unit tests, representative canaries, and relevant integration tests are included.
- An easy rollback point exists.
- "Known unresolved" notes are kept separate from new failures.

## 8. Understand JUnit Architecture Before Migrating

In the modern JUnit ecosystem, these names are not synonymous:

| Component | Role |
| --- | --- |
| **JUnit Platform** | Foundation for test engine discovery/execution and build/IDE integration |
| **JUnit Jupiter** | `org.junit.jupiter.api` API and engine executing Jupiter tests |
| **JUnit Vintage** | Engine running JUnit 3/4 tests on the Platform during transition |
| **JUnit 4** | Legacy `org.junit.Test`, `@RunWith`, `@Rule`, `Assert` API/runner |
| **MockitoExtension** | Jupiter extension creating mocks and managing strict stubbing in tests |
| **MockitoJUnitRunner** | JUnit 4 runner; not a Jupiter extension |

Changing an import from `org.junit.Test` to `org.junit.jupiter.api.Test` **does not automatically migrate** runners, rules, parameterized tests, or engine configuration.

A class with valid Jupiter code may still **fail to run** in some build setups if the Jupiter engine or `useJUnitPlatform()` on the test task is missing.

### Why Vintage Is Only a Bridge

When you cannot rewrite hundreds of JUnit 4 tests at once, Vintage lets legacy tests run on the JUnit Platform during transition. Yet keeping Vintage forever leaves the suite with two lifecycle models and two annotation families. Track explicitly:

- Which legacy tests still use JUnit 4.
- Who owns migrating them.
- When Vintage and JUnit 4 can be removed from the dependency graph.

Never delete Vintage **before** confirming no JUnit 4 tests still need it.

## 9. JUnit 4 to Jupiter Migration Map

| JUnit 4 | JUnit Jupiter | Notes |
| --- | --- | --- |
| `org.junit.Test` | `org.junit.jupiter.api.Test` | Different packages and engines |
| `@Before` | `@BeforeEach` | Per-test-run lifecycle |
| `@After` | `@AfterEach` | Per-test resource cleanup |
| `@BeforeClass` | `@BeforeAll` | Static by default, unless `@TestInstance(PER_CLASS)` |
| `@AfterClass` | `@AfterAll` | Same |
| `@Ignore` | `@Disabled` | Skip reason and policy should be clear |
| `Assert.assertEquals` | `Assertions.assertEquals` | Jupiter overloads put failure message last |
| `@Test(expected=...)` | `assertThrows(...)` | Scopes exactly which block may throw |
| `@Test(timeout=...)` | `@Timeout` or `assertTimeout(...)` | Interrupt/preemptive semantics differ |
| `@RunWith(MockitoJUnitRunner.class)` | `@ExtendWith(MockitoExtension.class)` | Replace runner with proper framework extension |
| `@Rule TemporaryFolder` | `@TempDir` | Lifecycle-managed temporary directory |
| `@Rule ExpectedException` | `assertThrows(...)` | Assert type/cause/message per contract |
| `@RunWith(Parameterized.class)` | `@ParameterizedTest` + provider | Each case is a separate invocation |
| `@Category` | `@Tag` | Build filters/CI must update accordingly |
| `@Rule TestName` | Injected `TestInfo` | Do not alter test names unnecessarily |

Not every JUnit 4 `@Rule` has a one-to-one Jupiter equivalent. For custom rules, you may need an **Extension** or a simple helper/`@BeforeEach`. Migrate **one rule category at a time** and verify the affected tests.

## 10. Running Business Example: Order Approval

We use a **real** SUT with three external-boundary collaborators:

1. `CatalogPort` fetches unit prices.
2. `RiskPort` decides whether to permit the total payment.
3. `ApprovalEvents` emits notifications upon approval.

```java
record OrderRequest(
        String orderId,
        String customerId,
        String sku,
        int quantity) {}

record OrderDecision(
        String orderId,
        long totalMinor,
        boolean approved) {}

interface CatalogPort {
    long unitPriceMinor(String sku);
}

interface RiskPort {
    boolean allow(String customerId, long totalMinor);
}

interface ApprovalEvents {
    void approved(String orderId, long totalMinor);
}
```

This example represents money in smallest minor units (`long`), avoiding `double`. Multi-currency systems need explicit currency and rounding models; this lesson focuses on **preserving behavior across tooling upgrades**.

## 11. Real Service: A Stable Contract While Swapping Test Frameworks

```java
import java.util.Objects;

final class OrderApprovalService {
    private final CatalogPort catalog;
    private final RiskPort risk;
    private final ApprovalEvents events;

    OrderApprovalService(
            CatalogPort catalog,
            RiskPort risk,
            ApprovalEvents events) {
        this.catalog = Objects.requireNonNull(catalog);
        this.risk = Objects.requireNonNull(risk);
        this.events = Objects.requireNonNull(events);
    }

    OrderDecision decide(OrderRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid approval request");
        }

        long unit = catalog.unitPriceMinor(request.sku());
        if (unit < 0) {
            throw new IllegalStateException(
                    "Catalog returned negative unit price");
        }

        long total = Math.multiplyExact(
                unit, request.quantity());
        boolean approved = risk.allow(
                request.customerId(), total);

        if (approved) {
            events.approved(request.orderId(), total);
        }

        return new OrderDecision(
                request.orderId(), total, approved);
    }
}
```

**Test contract that must remain protected through migration:**

- Invalid input → `IllegalArgumentException` and **calls no ports**.
- Negative unit price → `IllegalStateException`, never calls risk/event.
- Multiplication overflow → `ArithmeticException`, never calls risk/event.
- Risk approves → returns `approved = true` and emits event with **exact total**.
- Risk declines → returns `approved = false`, **emits no approval event**.
- If Catalog or Risk throws an exception → never emits a success event.

What matters is the **service's behavior**, not helper call counts, runner names, or the test framework.

## 12. Before Migration: JUnit 4 + Mockito Runner

A typical legacy test looks like:

```java
import org.junit.Test;
import org.junit.runner.RunWith;
import org.mockito.Mock;
import org.mockito.junit.MockitoJUnitRunner;

import static org.junit.Assert.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@RunWith(MockitoJUnitRunner.class)
public class OrderApprovalServiceJunit4Test {
    @Mock public CatalogPort catalog;
    @Mock public RiskPort risk;
    @Mock public ApprovalEvents events;

    @Test
    public void approvedOrderHasCorrectTotal() {
        when(catalog.unitPriceMinor("SKU-1"))
                .thenReturn(120_000L);
        when(risk.allow("C-7", 240_000L))
                .thenReturn(true);

        OrderApprovalService service =
                new OrderApprovalService(catalog, risk, events);
        OrderDecision result = service.decide(
                new OrderRequest("O-7", "C-7", "SKU-1", 2));

        assertEquals(
                new OrderDecision("O-7", 240_000L, true),
                result);
        verify(events).approved("O-7", 240_000L);
    }
}
```

This is the **before version** of a scenario for comparison, not a test to add alongside the Jupiter class below. Class/engine names must stay distinct while both systems coexist.

### What Must Be Preserved

1. Input `orderId = O-7, customerId = C-7, sku = SKU-1, quantity = 2`.
2. Unit price `120_000`, total `240_000`.
3. Risk receives the exact customer and total.
4. Event is emitted only after approval.
5. Returned value matches the exact record.

### What Can Change

- `@Test` and assertion imports.
- Mockito runner → Jupiter extension.
- Where the SUT is instantiated, if standardizing the fixture.
- Test names following readable conventions.

**Never alter business rules simultaneously just to finish a migration**, unless a bug was uncovered and has its own dedicated test protecting the fix.

## 13. After Migration: JUnit Jupiter + `MockitoExtension`

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderApprovalServiceTest {
    @Mock CatalogPort catalog;
    @Mock RiskPort risk;
    @Mock ApprovalEvents events;

    OrderApprovalService service;

    @BeforeEach
    void setUp() {
        service = new OrderApprovalService(
                catalog, risk, events);
    }

    @Test
    void decide_whenRiskApproves_returnsExactTotalAndEmitsEvent() {
        when(catalog.unitPriceMinor("SKU-1"))
                .thenReturn(120_000L);
        when(risk.allow("C-7", 240_000L))
                .thenReturn(true);

        OrderDecision actual = service.decide(
                new OrderRequest("O-7", "C-7", "SKU-1", 2));

        assertEquals(
                new OrderDecision("O-7", 240_000L, true),
                actual);
        verify(catalog).unitPriceMinor("SKU-1");
        verify(risk).allow("C-7", 240_000L);
        verify(events).approved("O-7", 240_000L);
    }

    @Test
    void decide_whenRiskDeclines_neverEmitsEvent() {
        when(catalog.unitPriceMinor("SKU-1"))
                .thenReturn(120_000L);
        when(risk.allow("C-7", 240_000L))
                .thenReturn(false);

        OrderDecision actual = service.decide(
                new OrderRequest("O-7", "C-7", "SKU-1", 2));

        assertEquals(
                new OrderDecision("O-7", 240_000L, false),
                actual);
        verifyNoInteractions(events);
    }

    @Test
    void decide_whenQuantityInvalid_stopsBeforeIO() {
        assertThrows(IllegalArgumentException.class,
                () -> service.decide(
                        new OrderRequest("O-7", "C-7", "SKU-1", 0)));
        verifyNoInteractions(catalog, risk, events);
    }
}
```

The test continues **calling the real SUT**, while I/O ports are mocked. `MockitoExtension` prepares `@Mock` fields before `@BeforeEach`, so constructor injection receives the exact mocks.

**Verification point:** when migrating from runner to extension, tests must still catch **wrong totals** or **emitting an event when declined**. A migration that keeps tests "green" by replacing `assertEquals(...)` with `assertNotNull(...)` has weakened protection.

## 14. Do Not Use `@Mock` and `@InjectMocks` in Ways That Hide Missing Dependencies

Mockito's `@InjectMocks` can construct and inject the SUT, yet it is **not a general DI container** and does not assemble a full application graph.

Risky example:

```java
@ExtendWith(MockitoExtension.class)
class IncompleteInjectionTest {
    @Mock CatalogPort catalog;
    // Missing @Mock RiskPort and ApprovalEvents.
    @InjectMocks OrderApprovalService service;
}
```

`OrderApprovalService`'s constructor uses `Objects.requireNonNull`, so setup may fail early due to missing dependencies. If a constructor omits null checks, the error might surface only when a test hits the branch needing that collaborator.

**Prevention during migration:** for a service with a handful of required ports, explicit constructor injection in `@BeforeEach` is usually easier to debug than relying on `@InjectMocks` field/constructor matching. Do not add `@InjectMocks` to every test merely because you upgraded Mockito.

### Why Instantiating the SUT in a Field Initializer Can Fail

```java
@Mock CatalogPort catalog;
@Mock RiskPort risk;
@Mock ApprovalEvents events;

// WRONG: field initializer runs before the extension populates @Mock fields.
OrderApprovalService service =
        new OrderApprovalService(catalog, risk, events);
```

`@Mock` is an annotation; it does not populate values before the JUnit/Mockito extension executes. Move service creation into `@BeforeEach` or use controlled constructor instantiation.

## 15. Migrating Expected Exceptions: Do Not Catch Too Broadly

In JUnit 4:

```java
@Test(expected = IllegalArgumentException.class)
public void rejectsZeroQuantity() {
    service.decide(
            new OrderRequest("O-7", "C-7", "SKU-1", 0));
}
```

In Jupiter:

```java
@Test
void decide_whenQuantityIsZero_throwsInvalidArgument() {
    IllegalArgumentException thrown = assertThrows(
            IllegalArgumentException.class,
            () -> service.decide(
                    new OrderRequest("O-7", "C-7", "SKU-1", 0)));

    assertEquals(
            "Invalid approval request",
            thrown.getMessage());
    verifyNoInteractions(catalog, risk, events);
}
```

**Important differences:**

- `assertThrows` scopes **the exact code block** allowed to throw.
- You can inspect `getCause()`, error codes, and side effects after the exception occurs.
- In JUnit Jupiter, `assertThrows(BaseException.class, ...)` accepts subtypes; use `assertThrowsExactly(...)` if the contract demands the exact class and your Jupiter version supports it.
- Never use `assertThrows(Exception.class, ...)` to catch everything; an NPE from a broken fixture could falsely turn the test green.

If exception messages serve localization/copywriting and **are not part of a stable contract**, assert only the exception type or error code rather than exact wording. In the example above, the message is shown as an explicit contract element.

## 16. Migrating Timeouts: Watch Semantic Differences

JUnit 4 may use:

```java
@Test(timeout = 2000)
public void completesWork() {
    // ...
}
```

In Jupiter, you can use `@Timeout`:

```java
@Test
@org.junit.jupiter.api.Timeout(
        value = 2,
        unit = java.util.concurrent.TimeUnit.SECONDS)
void completesWork() {
    // ...
}
```

Or assert execution duration around the work under test:

```java
assertTimeout(
        java.time.Duration.ofSeconds(2),
        () -> service.compute());
```

Here `compute()` is purely an illustrative method, not part of `OrderApprovalService`.

**Caution:**

- `assertTimeout(...)` measures execution time and **does not cancel the task** merely on timeout.
- `assertTimeoutPreemptively(...)` runs on a different thread and can alter semantics of `ThreadLocal`, transaction contexts, or security contexts.
- `@Timeout` has thread-mode policies and configuration; it does not automatically close executors, sockets, or release latches created by the test.
- Asynchronous tests should use `Future.get(timeout, unit)` or a completion signal covering the work; avoid `Thread.sleep(...)`.

When migrating from JUnit 4 timeouts, **do not merely swap annotations**. Verify which work is bounded, whether cancellation/cleanup exists, and whether thread-local state is involved.

## 17. Migrating `@Rule`, `@ClassRule`, and Resource Fixtures

Several JUnit 4 rules have corresponding Jupiter idioms:

| Before | After | What to Verify |
| --- | --- | --- |
| `TemporaryFolder` | `@TempDir Path` | Path is isolated per test and cleaned up |
| `ExpectedException` | `assertThrows(...)` | Scope of the throwing block |
| `TestName` | `TestInfo` | Display name and test method |
| Custom `TestRule` | Jupiter extension/helper | Before/after hooks and scope level |
| `@ClassRule` | `@BeforeAll`/`@AfterAll` or extension | Is the shared resource thread-safe? |

Jupiter example:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FileExportTest {
    @TempDir Path tempDir;

    @Test
    void createsFile() throws Exception {
        Path output = tempDir.resolve("export.txt");
        Files.writeString(output, "ready");
        assertEquals("ready", Files.readString(output));
    }
}
```

In this example, local resources are isolated via `@TempDir`, with no need to mock static `Files`. For applications with their own filesystem adapter, unit test the service via a port and keep one small integration test for the real adapter.

## 18. Parameterized Tests: Do Not Preserve the Old Runner

In JUnit 4, `@RunWith(Parameterized.class)` parameterized the entire test class across input sets. In Jupiter, use `@ParameterizedTest`:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

@ParameterizedTest(name = "quantity={0} is rejected")
@ValueSource(ints = {-10, -1, 0})
void decide_rejectsNonPositiveQuantity(int quantity) {
    assertThrows(IllegalArgumentException.class,
            () -> service.decide(
                    new OrderRequest("O-7", "C-7", "SKU-1", quantity)));
    verifyNoInteractions(catalog, risk, events);
}
```

This method sits inside `OrderApprovalServiceTest` alongside the mock fixture and service in section 13. With Jupiter, each parameter set is reported as its own invocation, showing **which exact input** failed.

If the JUnit 4 test had shared mutable fixtures or class-level static initialization, review the per-invocation lifecycle. Never blindly add `@TestInstance(PER_CLASS)` just for state convenience: it can let cases affect one another.

## 19. Migrating Mockito Runners and Rules to the Extension Properly

| JUnit 4 Project | Jupiter |
| --- | --- |
| `@RunWith(MockitoJUnitRunner.class)` | `@ExtendWith(MockitoExtension.class)` |
| `@Rule public MockitoRule rule = MockitoJUnit.rule();` | `@ExtendWith(MockitoExtension.class)` |
| `org.junit.Before` | `org.junit.jupiter.api.BeforeEach` |
| `MockitoAnnotations.initMocks(this)` or old setup | Prefer extension, or `openMocks(this)` with closed scope |

### Do Not Mix Two Initialization Mechanisms Arbitrarily

Wrong:

```java
@ExtendWith(MockitoExtension.class)
class MixedLifecycleTest {
    @Mock CatalogPort catalog;

    @BeforeEach
    void init() {
        MockitoAnnotations.openMocks(this);
        // May re-create mocks and leak the AutoCloseable.
    }
}
```

If you want to manage annotations manually, **do not use the extension**:

```java
private AutoCloseable mockScope;

@BeforeEach
void init() {
    mockScope = MockitoAnnotations.openMocks(this);
}

@AfterEach
void closeMocks() throws Exception {
    mockScope.close();
}
```

This snippet requires imports from `org.junit.jupiter.api` and `org.mockito.MockitoAnnotations`. Do not use `openMocks(this)` as an unconditional replacement for the extension; it adds cleanup responsibility.

## 20. Mockito Upgrade: Strict Stubbing Can Expose Old Fixture Bugs

Some legacy suites use shared stubbing:

```java
@BeforeEach
void setUp() {
    service = new OrderApprovalService(catalog, risk, events);

    when(catalog.unitPriceMinor("SKU-1"))
            .thenReturn(120_000L);
    when(risk.allow("C-7", 240_000L))
            .thenReturn(true);
}
```

Yet an invalid-input test stops at validation and **never calls either stub**:

```java
assertThrows(IllegalArgumentException.class,
        () -> service.decide(
                new OrderRequest("O-7", "C-7", "SKU-1", 0)));
```

With `MockitoExtension` and strict stubbing, the test can throw `UnnecessaryStubbingException`. That is not necessarily a service regression: it indicates **the fixture is creating unused fake behavior**.

**Right fix:** keep `@BeforeEach` strictly creating the SUT, and place stubbing inside each `@Test`.

### `PotentialStubbingProblem`

If a test stubs:

```java
when(catalog.unitPriceMinor("SKU-OTHER"))
        .thenReturn(120_000L);
```

yet the service calls `unitPriceMinor("SKU-1")`, a stubbing mismatch message can appear in strict mode. Inspect the **actual arguments**, rather than immediately switching every stub to `anyString()`.

### When to Use `lenient`?

`lenient()` can help for a stubbing with a legitimate reason to be used conditionally across branches or in a shared fixture impractical to split. Yet it must be an **explained exception**, not a default flag across the whole suite to push an upgrade through.

## 21. Matchers and Captors: Keep Assertions That Protect the Contract

In Mockito, when using a matcher for one parameter in an invocation, the remaining parameters also need matchers:

```java
// Invalid: mixing a matcher with a literal.
verify(risk).allow("C-7", anyLong());

// Valid: both parameters use matchers.
verify(risk).allow(eq("C-7"), anyLong());
```

Yet if the goal is protecting **the exact total amount**, it is better to write:

```java
verify(risk).allow("C-7", 240_000L);
```

Never replace concrete verifications with broad matchers just because tests fail after an upgrade. Doing so can mask passing the wrong `totalMinor`.

### Is `ArgumentCaptor` Really Necessary?

For methods with two simple parameters, the literal verification above is clear. When a port accepts a large DTO, you can capture:

```java
record RiskCheck(
        String customerId,
        long totalMinor,
        String source) {}

interface RiskRequestPort {
    boolean allow(RiskCheck check);
}
```

Tests can use `ArgumentCaptor<RiskCheck>` to assert `customerId`, `totalMinor`, and `source` on the actual object sent by the SUT. Do not merely verify an internal mock helper; protect data across **meaningful boundaries**.

## 22. Default Answers and `Optional`: Do Not Let Tests Pass on Accidental Values

An unstubbed Mockito mock can return `0` for primitives, `false` for booleans, `null` for many references, or empty containers depending on return type and configuration.

When upgrading Mockito, **do not build test contracts on default-answer quirks** if they are not the test's purpose.

Example:

```java
interface UserRepository {
    java.util.Optional<String> findEmail(String userId);
}
```

A "not found" test should stub explicitly:

```java
when(repository.findEmail("U-404"))
        .thenReturn(java.util.Optional.empty());
```

If a test omits stubbing and happens to receive a default `Optional.empty()`, it may pass even when the scenario setup is missing. Likewise, an unstubbed `RiskPort.allow(...)` mock typically returns `false`, making a "declined" test pass even if the author forgot to specify the risk response.

**Clear boundaries + explicitly declared data** make suites more resilient to default shifts across versions.

## 23. Spies During Upgrades: Watch Real Methods Running During Arrange

A spy can execute its real method during setup:

```java
class LocalRates {
    long lookup(String sku) {
        throw new IllegalStateException(
                "Do not call real system in unit tests");
    }
}

LocalRates spyRates = spy(new LocalRates());

// Risk: when(spy.method()) invokes the real method during stubbing.
when(spyRates.lookup("SKU-1")).thenReturn(120_000L);
```

If you must spy, use:

```java
doReturn(120_000L)
        .when(spyRates)
        .lookup("SKU-1");
```

`doReturn(...)` does not need to execute the `lookup(...)` implementation when configuring the stub. Still, **never use a spy merely because a collaborator is hard to test**: if code calls a database or HTTP endpoint, extract a port and mock the external dependency properly.

During migrations, existing spy tests should be flagged as **high risk**, especially when real methods have side effects, global state, or touch threads.

## 24. Mockito 5, Inline Mock Maker, and Java Agents

A major shift in modern Mockito lines: **Mockito 5 uses the inline mock maker by default in many configurations** and requires a newer minimum Java version than older Mockito releases (Mockito 5 requires Java 11 or higher). Inline mocking enables features such as mocking final classes and scoped static/construction mocking, yet depends on **instrumentation**.

**Never assume an upgrade is just changing a version number**:

- The mock maker can change how mocks are created; final/static tests may start working or hit environment issues.
- A CI environment that locks down agent attach privileges may disallow certain inline operations.
- Java 21 and later JDKs carry policies/warnings around dynamic agent loading; JEP 451 is a key reference when designing test configuration.
- Mockito, Byte Buddy, JaCoCo, and the JDK must form a compatible version set.
- Do not add the old `mockito-inline` dependency out of habit; check the **guide for your exact Mockito line**.

### What to Do?

1. Confirm which mock maker is active in the test runtime.
2. Run at least one **interface** mock test and, if genuinely used, one **final/static/constructor** mock test.
3. Inspect VM warnings and stack traces in CI, not just on a laptop.
4. If your Mockito version recommends an **explicit Java agent** on newer JDKs, configure it per that version's docs rather than adding `-XX:+EnableDynamicAgentLoading` merely to hide warnings.
5. If CI forbids instrumentation, consider reducing inline requirements via **ports/factories/adapters**, or configuring a mock maker compatible with your needs.

There is no universal `jvmArgs(...)` snippet guaranteed to work across every Mockito/JDK/Gradle/Maven combination. Agent snippets in the sections below are illustrative templates to verify against your exact libraries.

## 25. Scoped Static/Constructor Mocks: Tests That Must Run as Canaries

Mockito provides APIs such as:

```java
try (MockedStatic<LegacyTaxApi> api =
             Mockito.mockStatic(LegacyTaxApi.class)) {
    api.when(() -> LegacyTaxApi.rate("VN"))
            .thenReturn(10L);

    assertEquals(10L, LegacyTaxApi.rate("VN"));
}
```

`LegacyTaxApi` is a hypothetical illustrative class; the snippet requires importing `MockedStatic`, `Mockito`, and JUnit assertions. **Never treat a test that merely calls the mock directly as proof of business logic**; this is only a smoke test of the mock maker. Real tests must invoke a **production service** that uses `LegacyTaxApi`.

Conditions to verify:

- Scope is properly closed via `try-with-resources`.
- No static mock stays open across multiple tests.
- Scoped mocks are bound to the thread creating the scope; if the SUT hands off to another worker, do not assume the mock applies there.
- No conflicting overlapping scopes are opened on the same class/thread.
- Static/constructor mocking is not treated as a permanent substitute for fixing hidden dependencies.

**When refactoring is possible**, the sustainable path is injecting `Clock`, a client factory, or an interface port, keeping static APIs inside an adapter. Service tests then need no special instrumentation.

## 26. JPMS and Reflection: Knowing When Packages Must Be Opened

If a project uses `module-info.java`, the Java Platform Module System (JPMS) enforces module boundaries. When upgrading JDK or mocking frameworks, some reflective accesses may cease to be allowed.

```java
module example.checkout {
    exports example.checkout.api;
}
```

This is merely a structural module example. In real cases:

- `requires` declares module dependencies in the compile/module graph.
- `exports` grants other modules access to a package's **public API**.
- `opens` permits deep reflective access within specified boundaries.
- Tests on the module path behave differently from tests on the classpath / unnamed module.
- Tests patched into the module under test have different access rights from tests in a standalone module.

VM flags like `--add-opens` or `--patch-module` can serve as **bounded** solutions for tests or tools, yet you must know **which module and package need opening, to whom, and why**.

**Never add `--add-opens=ALL-UNNAMED` without a concrete target.** `ALL-UNNAMED` is the target of an open-package option, not a standalone directive; broadening reflective access does not replace designing clean public ports or test boundaries.

If tests only need to mock injected interfaces, you rarely need to open the whole module for every class. Prefer minimal access surface.

## 27. Verifiable Gradle Kotlin DSL Configuration

This is a **reference template**, not a verbatim runnable script since version placeholders must be filled in:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:<junit-version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")

    testImplementation("org.mockito:mockito-core:<mockito-version>")
    testImplementation(
        "org.mockito:mockito-junit-jupiter:<mockito-version>"
    )
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

**Notes:**

- `<junit-version>` and `<mockito-version>` must be replaced with selected, compatibility-checked versions; the block does not run verbatim.
- Use the **JUnit BOM** to reduce risk of mixing mismatched Platform/Jupiter/Engine versions.
- Both Mockito modules `mockito-core` and `mockito-junit-jupiter` should resolve to compatible/matching versions via dependency management.
- If JUnit 4 tests remain, you need the JUnit 4 dependency and **Vintage engine** matching the JUnit Platform line in use, and you must verify test discovery before removing them.
- Gradle plugins and the wrapper may need upgrading **before running on a newer JDK**; toolchains do not bypass that requirement.
- Spring Boot manages dependencies with its own BOM; avoid forcing versions that conflict with Boot's BOM without evaluation.

### A Transitional Configuration with Vintage

```kotlin
dependencies {
    // While JUnit 4 tests remain during migration:
    testImplementation("junit:junit:4.13.2")
    testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
}
```

This addition goes alongside the BOM and `useJUnitPlatform()` in the block above. Vintage is a bridge for legacy tests, **not a reason to keep two engines forever**.

## 28. Maven: Controlling BOM, Compiler, and Surefire

With Maven, verify at least:

1. Do `maven-compiler-plugin` and `maven.compiler.release` match the JDK building the project?
2. Does the selected `maven-surefire-plugin` version support JUnit Platform on that stack?
3. Are `maven-failsafe-plugin` and the corresponding engine configured for integration tests?
4. Are JUnit Jupiter/Mockito dependencies being overridden by an application BOM?
5. Are `junit-jupiter-engine` / Platform runtime artifacts present if not using the aggregator artifact?

Illustrative template:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>REPLACE_WITH_VERIFIED_VERSION</junit.version>
    <mockito.version>REPLACE_WITH_VERIFIED_VERSION</mockito.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>${junit.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-core</artifactId>
        <version>${mockito.version}</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>${mockito.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

**Note:** this is **a partial `pom.xml`**, excluding specific plugin/Surefire settings. To run for real, choose a `maven-surefire-plugin` version supporting your JUnit Platform line, then inspect test discovery in reports. If using Spring Boot starter test, check the application BOM before declaring manual overrides.

### Avoid Two Conflicting Version Management Mechanisms

A Spring Boot BOM, a JUnit BOM, and explicit versions can yield **unpredictable resolution if you skip checking the effective dependency tree**. Use only the BOM policy aligned with your project, verify the actual resolved artifacts, and document decisions rather than piling up `dependencyManagement` blocks on a "more is safer" assumption.

## 29. Build JDK vs. Toolchain JDK

An important distinction:

```text
JDK running Gradle/Maven
    may differ from
Compiler JDK selected by toolchain
    may differ from
JDK running unit/integration tests
```

In Gradle, Java Toolchains specify compilers/runtimes for configured tasks. Yet the **Gradle daemon** still requires a JDK supported by that Gradle version. In Maven, toolchains and Surefire JVM forks must also be verified separately.

### Safe Path When Moving from Java 17 Toward Java 21

1. Keep `--release 17` or a Java 17 toolchain for production code, first running tests on the newer compatible runtime JDK (if the build tool supports it).
2. Verify agents/Mockito/coverage on the new runtime.
3. Only afterward consider changing target/release to 21 if the application truly needs Java 21 bytecode/APIs.
4. If still shipping artifacts for Java 17, **do not** raise `--release` to 21 simply because CI now has JDK 21 installed.

This is an intentional example of **separating compile target from test runtime**. Not every project can run a Java 17 binary on 21 without config/module/agent updates; verify on the real suite.

## 30. CI Matrix: Run on Meaningful Environments

A migration matrix can cover:

| Axis | Illustrative Values | Reason |
| --- | --- | --- |
| OS | Primary Linux runner, Windows if releases support it | Catch filesystem/process differences |
| JDK | 17 and 21 during transition | Verify backward compatibility |
| Test engine | Jupiter; Vintage temporarily | Catch skipped/lost tests |
| Test groups | Unit, adapter, Spring, integration | Protect more than pure logic |
| Agent configuration | Attach allowed/disallowed per official CI | Catch inline mocking limits |
| Parallelism | Normal test suite and one parallel job | Catch shared state, scope leaks |

**No need to multiply every dimension into a giant matrix.** Choose cells representing supported environments and known risks. Critical CI jobs must run with **the exact image, JDK, and permissions** used in the production pipeline.

### Reference Commands

```bash
# Run full test suite.
./gradlew test

# Run one canary test.
./gradlew test --tests '*OrderApprovalServiceTest'

# Check resolved Mockito version.
./gradlew dependencyInsight \
  --dependency mockito-core \
  --configuration testRuntimeClasspath

# Maven equivalents:
mvn -version
mvn dependency:tree
mvn test
```

**Never treat `BUILD SUCCESSFUL` as sufficient:** inspect HTML/XML reports, executed test counts, skipped/disabled counts, and signs that an engine failed to discover legacy tests. With JUnit Platform, a `0 tests` result is a migration signal demanding immediate investigation.

## 31. What Kinds of Tests Should Canaries Include?

Before running thousands of tests, pick a small, diverse set covering multiple patterns:

| Canary | What It Verifies | Common Bugs Caught |
| --- | --- | --- |
| Interface mock + stubbing | Basic Mockito and Jupiter extension | Mocks uninitialized, wrong engine |
| Invalid input with no interactions | Fixture and strict stubbing | Unnecessary stubs |
| `ArgumentCaptor` | Matchers and verifying real objects | Wrong arguments, API overloads |
| Spy `doReturn(...)` | Controlled partial mocking | Real method invoked during setup |
| Scoped `mockStatic` if needed | Inline mock maker and agent | Agent attach / class transformation |
| Constructor mock if needed | Mock maker and scope | Unsupported transformation |
| `CompletableFuture` test | Proper exception/completion | Flaky premature verify |
| Jupiter parameterized test | Params engine and discovery | Test cases not found |
| JUnit 4 test via Vintage | Transitional engine | Old tests silently vanishing |
| Spring bean override | Right bean injected | Fixture mock differs from context bean |
| JPMS test | Module exports/opens | `InaccessibleObjectException` |
| Integration adapter | JDBC/HTTP/serialization | Unit passes yet mapping breaks |

**How to use:** run canaries first after every checkpoint to localize issues quickly. Once canaries are green, run the broader suite and CI matrix; canaries **do not replace** the full suite.

## 32. Test the Migration by Proving Assertions Still "Bite"

A migrated test can turn green while losing its value if during editing someone:

- Removed `assertEquals(expectedTotal, actualTotal)`.
- Replaced `verify(events).approved("O-7", 240_000L)` with `verify(events).approved(anyString(), anyLong())`.
- Replaced `assertThrows(IllegalArgumentException.class, ...)` with `assertThrows(Exception.class, ...)`.
- Added `lenient` or a "niceMock" permitting every interaction.
- Mocked **the SUT itself** instead of external dependencies.

Ask which **intentional mutations** the tests still catch:

| Mutation in `OrderApprovalService` | Test That Must Fail |
| --- | --- |
| Skip multiplying by quantity | Happy path `totalMinor` |
| Pass wrong `customerId` to `RiskPort` | Verify `risk.allow("C-7", 240000)` |
| Emit event when risk declines | `verifyNoInteractions(events)` |
| Skip emitting event when approved | Success event verification |
| Remove quantity validation | Invalid input test |
| Allow negative unit price | Negative price test |
| Multiply without overflow check | Overflow test |

You do not have to run a mutation testing tool at every migration step, yet **reasoning via mutations** exposes tests weakened just to make them green.

## 33. JDK Upgrades: Distinguish Compile-Time, Runtime, and Reflection

When switching JDKs, failures surface across different layers:

| Symptom | Where to Look | Remedy |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Bytecode target vs. runtime | Use matching runtime or lower `--release` |
| Compiler reports missing API | `--release`, source/target | Do not use newer Java APIs on a lower target |
| `InaccessibleObjectException` | JPMS/reflection | Open exact package or redesign to respect module boundaries |
| `Could not initialize mock maker` | Mockito + Byte Buddy + agent | Check JDK support/attach/config |
| Class transformation failure | JaCoCo/Byte Buddy/ASM | Upgrade components supporting new bytecode |
| `NoClassDefFoundError`/`NoSuchMethodError` | Dependency conflict | Check runtime classpath and BOM |
| Tests depend on system time/locale | Clock/locale/zone | Inject `Clock`, supply fixed data |
| Flaky async tests | Scheduling/thread policies | Futures/latches, no guessing sleeps |
| `Tests run: 0` | JUnit/runner/provider | Check engines, test task, filters |

**Do not fix everything with JVM flags.** One `--add-opens` may solve a reflection error in a specific package, yet it **does not** fix JUnit discovery, missing test engines, or a Byte Buddy version that cannot parse new class files.

## 34. Spring Context and `@MockitoBean` When Upgrading Spring Simultaneously

If the project uses Spring Boot, there is another migration axis:

```java
@Mock InventoryPort inventory; // Mockito fixture field.
```

is not equivalent to:

```java
@MockitoBean InventoryPort inventory; // Spring TestContext bean override.
```

`@MockitoBean` is a Spring TestContext annotation in supported versions (Spring Framework 6.2+); older Spring Boot 3.x codebases may use `@MockBean`. Boot 3.4 deprecated that Boot annotation, and Boot 4 moves onto Spring TestContext's mechanism. When upgrading applications, check **package imports, bean selection, qualifiers, and context caching**.

**How to isolate risk:**

1. Migrate JUnit/Mockito on **pure unit tests** that do not boot Spring first.
2. Keep Spring slice/context tests in their own group.
3. Run a bean-override canary when updating Spring Test.
4. Never conclude Mockito is broken simply because Spring is injecting a **real bean instead of your `@Mock` field**.
5. Avoid upgrading a Spring major version in the same checkpoint as JDK/JUnit/Mockito unless required.

## 35. Parallel Tests and Shared State

Upgrading JUnit or changing CI configs can shift execution from sequential to parallel. Tests containing:

- Static mutable maps.
- Mocks stored in static fields.
- Shared fake repositories.
- Unclosed scoped static mocks.
- Shared local ports/sockets.
- Globally mutated clocks/system properties.

can start flaking **even when the mocking framework has zero bugs**.

In Jupiter, parallel execution depends on `junit-platform.properties`/build configuration. Before enabling parallelism:

1. Ensure every test constructs its own fixture.
2. Close scoped static/construction mocks and executors.
3. Reset databases/ports/cached state safely.
4. Never mutate global system properties without synchronization.
5. Use `Future.get(timeout)` and completion signals for async tests.

If the migration goal is solely upgrading versions, keep the **previous parallelism policy** in early checkpoints. Enabling parallelism can be a separate change once the suite is compatible.

## 36. How to Diagnose a New Failure

In order:

1. **Confirm whether the test actually ran.** If not, start at the JUnit engine / test filtering layer.
2. **Locate the first stack frame inside your own code.** Is the error in Arrange, Act, or Verify?
3. **Identify the category:** compile/discovery, mock maker/agent, strict stubs, interaction mismatch, business assertion, or integration environment.
4. **Compare the same test on the previous checkpoint.**
5. **Inspect dependency resolution** to confirm expected versions are active.
6. **Build a minimal reproduction** on the failing JDK/CI image.
7. **Fix at the right layer:** fixture, build config, adapter, or production bug.
8. Re-run canary → suite → CI matrix and document the report.

### Quick Classification Examples

```text
Error A: No tests found for given includes
→ Check test engine, @Test imports, Gradle filters.

Error B: Wanted but not invoked
→ Check mock instances, arguments, async sync points.

Error C: UnnecessaryStubbingException
→ Move stubs to tests that actually use them; avoid global lenient.

Error D: Cannot mock/inline mock maker failure
→ Check Mockito/Byte Buddy/JDK agent and module access.

Error E: expected 240000 but actual 120000
→ Check pricing algorithm; verify whether this is a real bug.
```

Never treat every post-upgrade failure by bumping timeouts or loosening matchers. **Every failure category needs a verified root cause.**

## 37. Small Dependency Changes Can Surface Different Outcomes

Suppose a test has:

```java
when(catalog.unitPriceMinor("SKU-1"))
        .thenReturn(120_000L);
when(risk.allow("C-7", 240_000L))
        .thenReturn(true);
```

After refactoring, a `quantity = 0` branch is blocked before calling ports. A newer Mockito/extension version with stricter defaults can flag unused stubs if those two `when` calls sat in shared setup.

**Appropriate fix:** do not weaken validation and do not turn off strictness; move stubs into the individual tests that use them.

Conversely, if switching mock makers causes `InaccessibleObjectException` on a final/internal JDK class, moving stubs will not solve it. Change how that dependency is mocked or adjust module/instrumentation configuration.

**That is the payoff of incremental upgrades:** knowing which axis owns the failure before editing.

## 38. Go/No-Go Criteria for Each Checkpoint

### Safe to Proceed When

- Build compilation and test runtime use the **exact intended dependencies/JDK**.
- Test engines discover the expected test count; remaining JUnit 4 tests via Vintage are not silently dropped.
- Canaries for interface mocks, spies, static/constructor mocks (if used), parameterized tests, and async tests pass on CI.
- Known baseline failures are separated from new failures.
- Key business assertions and verifications retain their bug-catching power.
- Logs contain no unexplained instrumentation warnings or security blockers.
- Relevant integration/contract tests were not replaced by mocks in a way that erases proof.
- A reproducible rollback checkpoint exists.

### Must Stop When

- Test count drops unexpectedly or the runner reports 0 tests.
- Mockito mock maker works only on laptops while CI lacks agent/attach rights.
- JUnit 4 tests lose their engine before migration finishes.
- Tests turn green only after deleting assertions or changing matchers to `any()`.
- The new JDK is incompatible with chosen build tools, JaCoCo, Spring, or native runtimes.
- `--add-opens`/agent flags are added without clear purpose and scope.
- You cannot explain why a test turned red or green after a version bump.

**Go/no-go must rest on evidence, not deadline pressure.** When criteria are unmet, rolling back a small step is far less risky than leaving the suite in an unintelligible state.

## 39. Rollback Strategy per Unit of Change

A reliable migration might structure commits/checkpoints as:

```text
C0  Baseline and documentation of versions/test counts.
C1  Standardize Gradle/Maven/JUnit Platform.
C2  Keep Vintage and migrate one JUnit 4 group to Jupiter.
C3  Migrate most unit tests, clean up legacy Rules/Runners.
C4  Upgrade Mockito + mock maker + verify agent.
C5  Test new JDK runtime, separate runtime/target if needed.
C6  Expand CI matrix and integration checks.
C7  Remove Vintage/legacy runners/dependencies after verification.
```

This is an **illustrative schedule**, not a fixed commit-count rule. If C4 fails, you can revert to C3 without undoing the business refactors in C2.

### Rollback Notes Should Include

1. Before/after versions of key dependencies.
2. Changed agent/module/build-tool settings.
3. Which tests began failing and their messages.
4. Whether any non-test data migrations ran.
5. Which CI images/caches are involved.
6. Lowest-impact rollback step.

Do not view rollback as a team failure; it is the safety mechanism ensuring users never receive a release backed by an untrustworthy suite.

## 40. Deduplication and Cleanup After Upgrading

Once migration stabilizes, clean up what is **no longer needed**:

- JUnit 4 runners/rules and `junit:junit` once no tests need them.
- Vintage engine once the entire suite is migrated.
- Duplicate or mismatched Mockito dependencies.
- `MockitoAnnotations.openMocks(...)` calls once standardized on `MockitoExtension`.
- Global `lenient()` settings added as temporary crutches.
- Static mocks replaced by ports/adapters.
- `--add-opens` or VM flags no longer needed and proven safe to remove.
- Legacy test utilities duplicating features built into JUnit Jupiter.
- Suppressions/skips on flaky tests that now have real fixes.

**Caution:** never remove `--add-opens`, agents, or JUnit 4 dependencies simply because "they don't appear in this one class". Check the **full test runtime graph and CI scenarios** before deleting.

## 41. Upgrade Anti-Patterns Table

| Anti-Pattern | Consequence | Better Approach |
| --- | --- | --- |
| Changing JDK, JUnit, Mockito, Spring in one commit | Hard to attribute failures | Separate checkpoints, keep baseline |
| Picking "latest" versions without checking support | Build/mock maker breaks | Pick stack-verified versions |
| Checking only `BUILD SUCCESSFUL` | Tests might not have run | Check discovered/executed counts |
| Running only one small unit test | Misses static/JPMS/Spring/agent issues | Categorized canaries + full suite |
| Removing Vintage too early | JUnit 4 tests vanish | Migrate all tests and verify counts |
| Mixing `@RunWith` and `@ExtendWith` unintentionally | Confused engines/lifecycles | One framework per test |
| Using `@Mock` instead of `@MockitoBean` in Spring context | SUT still uses another bean | Version-appropriate bean override |
| Enabling suite-wide `lenient` | Hides broken setup and unused stubs | Stub per scenario |
| Using `any()` to silence mismatches | Loses data-validation strength | Verify contract values |
| Mocking the SUT itself | Business logic never runs | Instantiate real SUT, mock dependencies |
| Using spies to block all I/O | Unexpected real method calls | Inject ports or use intentional `doReturn` |
| Guessing `--add-opens`/agent flags | Overly broad permissions, hard to maintain | Diagnose exact module/agent |
| Leaving `MockedStatic` unclosed | Scope leaks to other tests | `try-with-resources` |
| Converting `@Test(timeout)` to sleep | Slow and flaky | Proper timeout/completion signal |
| Upgrading while enabling parallel tests | Confuses version bugs with shared state | Separate changes |
| Deleting old tests to turn CI green | Reduces real coverage | Preserve behavior or write equivalent tests |
| No rollback plan | Hard to recover a stable branch | Checkpoints and change logs |

## 42. Exercise 1 — Migrating a JUnit 4 Class

Given a JUnit 4 test:

```java
@RunWith(MockitoJUnitRunner.class)
public class InventoryOrderTest {
    @Mock CatalogPort catalog;

    @Before
    public void setup() {
        // Instantiate OrderApprovalService.
    }

    @Test(expected = IllegalArgumentException.class)
    public void invalidQuantity() {
        // Call service with quantity 0.
    }
}
```

Requirements:

1. Convert `org.junit.Test`, `@Before`, and the runner to Jupiter/`MockitoExtension`.
2. Declare all `@Mock` fields (`CatalogPort`, `RiskPort`, `ApprovalEvents`) and inject via constructor.
3. Use `assertThrows(IllegalArgumentException.class, ...)` for invalid input.
4. Call `verifyNoInteractions(catalog, risk, events)` after rejection.
5. Add a happy-path test with price `120_000L`, quantity `2`, total `240_000L`.
6. Keep assertions on `OrderDecision` and the approved event; do not downgrade to `assertNotNull`.
7. List the engines/dependencies required so Jupiter tests are discovered by the build.
8. If JUnit 4 tests remain in the suite, explain Vintage's temporary role.

**Question:** if the new test compiles yet reports "0 tests", what will you check before opening Mockito stubbing?

## 43. Exercise 2 — Distinguishing Strict Stubs from Regressions

A test class has `@BeforeEach`:

```java
@BeforeEach
void setUp() {
    service = new OrderApprovalService(catalog, risk, events);
    when(catalog.unitPriceMinor("SKU-1")).thenReturn(120_000L);
    when(risk.allow("C-7", 240_000L)).thenReturn(true);
}
```

Tests:

- `decide(quantity = 2)` is approved.
- `decide(quantity = 0)` throws `IllegalArgumentException`.
- `decide(blank sku)` throws `IllegalArgumentException`.

Requirements:

1. Predict which tests **do not invoke the stubs**.
2. Explain what `UnnecessaryStubbingException` signals.
3. Move stubbing to the happy-path test, keeping only shared constructor wiring.
4. Keep strictness enabled without using `lenient()` to force everything green.
5. Add a `risk = false` test and verify no event is emitted.
6. Change `risk.allow("C-7", 240000)` to a stubbing with the wrong amount; explain `PotentialStubbingProblem` and how to find the actual value.

**Criterion:** tests must still catch business logic bugs, not merely eliminate Mockito exceptions.

## 44. Exercise 3 — Compatibility Matrix and CI Canaries

Suppose a team is on Java 17 + JUnit 4 + older Mockito and wants to adopt JDK 21 + Jupiter + modern Mockito.

### Part A — Build the Matrix

Fill in the questions:

| Component | Current | Target | How to Verify |
| --- | --- | --- | --- |
| JDK runtime | 17 | 21 | `java -version` in CI job |
| Compile target | 17 | 17 or 21? | `--release`/toolchain + deployment target |
| Gradle/Maven | Current version | Runtime-compatible version | Wrapper/build smoke |
| JUnit 4 | Tests remain | Temporary Vintage or fully migrated | Discovered test count |
| Jupiter | Not yet present | Engine and API present | Canary `@Test` |
| Mockito | Old version | JDK-compatible version | Interface mock + final/static if needed |
| Byte Buddy/JaCoCo | Per dependency graph | Supports new bytecode | Coverage/instrumentation job |
| JPMS | Present/absent | Clear module graph | Runtime reflective access |
| Spring | Present/absent | Matching bean override version | Context test |

Do not fill in specific version numbers by guessing: **choose based on docs and real build results**.

### Part B — Pick Canaries

Write at least one test for:

1. Interface mock with `@ExtendWith(MockitoExtension.class)`.
2. `assertThrows` for invalid input.
3. `ArgumentCaptor` for an outbound DTO.
4. Scoped static mock test if the project still uses static mocking.
5. Async test with `CompletableFuture.get(timeout)` if the system has workers.
6. One remaining JUnit 4 test via Vintage.
7. One Spring context/HTTP/DB test if the module depends on those layers.

### Part C — Report

Simulate an outcome: Java 17 passes, Java 21 prints agent warnings and fails one static-mock test. Write a report distinguishing **warnings** from **actual failures**, stating diagnostic steps and stop conditions for the upgrade. Never claim "no static mock runs on Java 21".

## 45. Exercise 4 — Refactoring Away from Instrumentation Dependence

A legacy class:

```java
final class LegacyOrderService {
    long total(String sku, int quantity) {
        return LegacyPriceSdk.currentPrice(sku) * quantity;
    }
}
```

`LegacyPriceSdk` is a hypothetical API in this exercise. Do the following:

1. List the risks of multiplying without overflow checking.
2. Write a characterization test protecting the current total; use scoped static mocking if supported.
3. Create a `PricePort` interface with `long unitPriceMinor(String sku)`.
4. Refactor the service to receive `PricePort` via constructor; use `Math.multiplyExact` if matching the contract.
5. Write new unit tests with a Mockito mock port asserting the exact total.
6. Create a single `LegacyPriceAdapter` calling the static SDK; test the adapter/contract separately.
7. Point out which tests stay green when the SDK changes its API while the port stays unchanged.
8. Compare agent/classloader/JPMS risks before and after.

**Goal:** reduce test coupling to the SDK, not merely trade `mockStatic` for a different Mockito statement.

## 46. Upgrade Handover Checklist

Before declaring a Mockito/JUnit/JDK migration complete:

1. Is there a clear **baseline** of versions, test counts, statuses, and CI images?
2. Do build tools and test runtimes genuinely support the new JDK?
3. Does compile `--release` match the deployment target?
4. Are JUnit Platform/Jupiter/Engine resolved to matching versions?
5. Do remaining JUnit 4 tests have suitable Vintage support and get counted properly?
6. Was every `@RunWith`/`@Rule` migrated or intentionally kept?
7. Are Mockito runners/extensions and `@Mock` lifecycles consistent?
8. Does `@InjectMocks` hide any missing dependencies?
9. Was strict stubbing resolved at root cause instead of broadly disabled?
10. Do matchers/captors still protect contract data accurately?
11. Do spy tests avoid calling real methods during Arrange when unnecessary?
12. Do static/constructor mocks (if used) have bounded scopes and real canaries?
13. Are agents / Byte Buddy / JaCoCo compatible with the JDK/CI?
14. Is JPMS access opened **for the exact packages and scopes needed**?
15. Do Spring contexts/bean overrides use the right annotations and versions?
16. Do async/parallel tests have completion signals and isolated state?
17. Do unit, adapter, integration, and contract tests maintain clear boundaries?
18. Was the **discovered and executed** test count compared against baseline?
19. Are pre-existing failures/flakiness separated from new regressions?
20. Are logs, reproduction steps, and rollback instructions documented per checkpoint?
21. Were legacy JUnit 4/Vintage/Mockito dependencies and unneeded VM flags cleaned up safely?
22. Are key assertions still strong enough to catch business regressions?
23. Are unresolved environment warnings transparently documented?
24. Does the final report state what was **verified**, **not yet verified**, and **residual risks**?

If you do not know which tests **actually executed** on which runtime, never claim migration is complete just because the compiler reported no errors.

## 47. Migration Result Report Template

A report can use a concise structure:

```text
MODULE: checkout/order-approval
BASELINE:
  JDK=17, JUnit=4, Mockito=<old>, tests_executed=315

CHECKPOINT:
  JUnit=Jupiter+Vintage, Mockito=<target>, JDK=17
  tests_executed=315
  failures=0, skipped=<known baseline>

CANARIES:
  mock-interface=PASS
  strict-stubbing=PASS
  static-mock=NOT_APPLICABLE
  parameterized=PASS
  integration-adapter=PASS

NEXT:
  Try JDK 21 runtime job; keep compile target 17.

RISKS:
  JVM agent config must be verified in CI.

ROLLBACK:
  Restore prior dependency lock/config checkpoint.
```

**This data is an illustrative template**, not actual results from this module. Good reports add links to CI runs, dependency diffs, and exact errors when present; avoid storing secrets or tokens in artifacts.

## 48. Summary

**Safely upgrading Mockito, JUnit, and the JDK is a sequence of verifications, not a one-shot version swap.** Start with a baseline recording executed test counts and dependency graphs; migrate test engines and lifecycles with JUnit Jupiter in controlled steps; upgrade Mockito alongside strictness/mock makers and agent checks; then run on the target JDK with compatible build tools, Byte Buddy, JaCoCo, JPMS, and CI.

At every checkpoint, **keep the SUT real, mock only external boundaries, and protect key outputs and side effects**. When a test turns red, diagnose whether the root cause lies in discovery, fixtures, matchers, instrumentation, module access, or business logic before editing. If tests pass only after dropping assertions, loosening all stubbing, or shrinking test counts, the migration has missed its goal.

A good post-upgrade test suite does more than use newer APIs: it **still catches real bugs, runs stably on supported environments, is easy to diagnose, and stays inexpensive to maintain**. That is the deliverable to hand over.
