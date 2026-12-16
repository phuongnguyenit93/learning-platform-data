# Migrating Tests by Group and Comparing Fault-Detection Power

A long-lived Java project may simultaneously use EasyMock, older Mockito, JUnit 4, PowerMock, hand-written helpers, and in-memory fakes. When migrating to modern Mockito and JUnit Jupiter, the goal is **not merely renaming APIs so every test stays green**. A far more important goal is preserving—or improving—the ability to catch **specific business bugs** that the old tests protected.

For instance, EasyMock can fail when a mock receives an unrecorded call; if you convert to Mockito and keep only `when(...).thenReturn(...)` plus return-value assertions, unexpected calls can go unnoticed. Conversely, an old test checking too many helper methods or non-contractual ordering can be simplified **without losing** detection of critical bugs.

This lesson belongs to the **Other Tools and Legacy Code** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. The module centers on using test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing, argument matchers, and `verify` to `ArgumentCaptor`—understanding mocks, stubs, fakes, and spies, and preventing tests brittle to refactoring. Here we build a **small-batch migration workflow**, compare EasyMock/JUnit 4 against Mockito/JUnit 5 on the same SUT, construct a deliberate **fault matrix**, interpret mutation testing, and define completion criteria based on fault-detection power rather than raw assertion counts.

## 1. "Green Tests" and "Fault Detection" Are Two Different Things

Suppose a service sends email when a customer has granted consent. Pre-migration tests verify:

- If consent is denied, **never call the email gateway**.
- If consent is granted, send to the right recipient with the right content.
- If the gateway fails, the service does not report false success.

After migration, a test might shrink to:

```java
when(consents.allowed("C-7")).thenReturn(false);
assertEquals(NotificationResult.SKIPPED, service.notifyPaid(order));
```

This snippet can stay green even if the service **illegally calls `mail.send(...)` and still returns `SKIPPED`**. It preserved the return-value assertion yet lost fault-detection power at the side-effect boundary.

Therefore, distinguish clearly:

| Criterion | Question | Why Insufficient Alone |
| --- | --- | --- |
| **Compilation** | Does test code match library/JDK APIs? | Compiling says nothing about behavior |
| **Green tests** | Do tests pass on the current implementation? | Weak tests pass too |
| **Coverage** | Which lines/branches executed? | Executing a branch does not guarantee assertions catch bugs |
| **Mutation/fault detection** | When a deliberate bug is injected, do tests fail for the right reason? | Must choose representative faults and handle equivalent mutants and noise |
| **Stability** | Do tests run consistently across repeats, parallelism, and CI? | Timing/race tests can be non-deterministic |
| **Maintainability** | Do contract-preserving refactors leave tests intact? | Tests coupled to internals break easily |

**Core principle:** migration succeeds when the same business contract stays protected, meaningful faults are still caught, and tests carry no pointless implementation coupling.

## 2. Classify Legacy Tests Before Touching Code

Do not migrate an entire suite strictly in directory file order. Group tests into **test cohorts** by goal, mocking technique, and risk level.

| Cohort | Clues in Legacy Code | Initial Strategy | Migration Risk |
| --- | --- | --- | --- |
| **A. Pure functions and value objects** | Simple assertions, no mocks | Keep JUnit assertions; no Mockito needed yet | Low; easy JUnit 4 → 5 migration |
| **B. Services with constructor-injected dependencies** | `createMock`, `expect`, `replay` | Convert to Mockito `mock`, `when`, `verify` | Medium: risk of losing negative verification |
| **C. Void side-effect verification** | `expectLastCall`, `times`, strict mocks | Separate "allowed calls" from "forbidden calls" | High when money or email is involved |
| **D. Ordered mocks** | `createStrictMock`, strict control | Keep `InOrder` only when order is contractual | Easy to create brittle tests |
| **E. Spies/partial mocking** | Partial mocks calling real methods | Prefer extracting dependencies; use `doReturn` properly where kept | Real methods can run during stubbing |
| **F. Static/constructor/private legacy** | PowerMock, global state, `new` inside SUT | Prefer adding seams or migrating adapters | High: classloaders, `MockMaker`, lifecycle |
| **G. Async and threads** | `sleep`, timeouts, callbacks, workers | Synchronize with `Future`/latches first, then verify | Flakiness and leaked tasks |
| **H. Spring/context tests** | Legacy runners, contexts, mock beans | Separate unit tests from wiring tests | Risk of overriding the wrong bean |

A cohort can span multiple test files, yet should focus on **one contract or seam** small enough to measure. Do not pick a fixed file count; prioritize cohorts with clear boundaries, minimal dependencies, and independent execution.

### Cohort Test Profile

Each cohort should have a short profile card:

```text
Cohort: EMAIL-CONSENT
SUT: PaidOrderEmailService
Legacy framework: JUnit 4 + EasyMock
Target framework: JUnit Jupiter + Mockito
Replaced dependencies: ConsentPort, MailGateway
Contract:
- Invalid input: no dependency calls
- Consent=false: do not call gateway
- Consent=true: send right payload exactly once
- Gateway throws: error propagates
Faults to catch: F1, F2, F3, F4, F5, F6
Real infrastructure: no SMTP/HTTP access
Untested areas: real deliverability, provider config
```

This is a **team working note**, not a new module metadata file. It lets reviewers see what the tests protect before syntax changes.

## 3. Lock Down a Baseline Before Migrating

Before editing a cohort, establish its actual behavior in a reproducible environment:

1. Record the commit, JDK, test dependencies, and command to run that cohort.
2. Run the legacy cohort alone against the current implementation to capture a pass/fail baseline.
3. Classify any pre-existing red tests: app bug, flaky test, environment dependency, or outdated contract.
4. Record repeat runs, execution time, and any order-dependent failures.
5. Compare post-migration results against the **exact same business code and test data**.

If the baseline was already red, never call a green Mockito version "equivalent fault detection" without knowing why the old test failed. Likewise, randomly failing tests do not prove the new framework catches bugs better.

**In authoring this lesson, build/test commands are provided for later hands-on practice, not as already-executed outputs.** Depending on Maven or Gradle, configure JUnit Platform/JUnit Vintage and plugins compatible with your current dependencies.

## 4. One Shared SUT: Validation, Consent, and Email

To compare fairly, we use **one single production implementation** for both legacy and migrated tests. Java 17 is used for `record`s.

```java
import java.util.Objects;

record PaidOrder(
    String orderId,
    String customerId,
    String recipientEmail,
    long amountVnd
) {}

record OutgoingMail(
    String recipient,
    String subject,
    String body
) {}

enum NotificationResult {
    SENT, SKIPPED
}

interface ConsentPort {
    boolean allowed(String customerId);
}

interface MailGateway {
    void send(OutgoingMail mail);
}

final class PaidOrderEmailService {
    private final ConsentPort consents;
    private final MailGateway gateway;

    PaidOrderEmailService(ConsentPort consents, MailGateway gateway) {
        this.consents = Objects.requireNonNull(consents);
        this.gateway = Objects.requireNonNull(gateway);
    }

    NotificationResult notifyPaid(PaidOrder order) {
        validate(order);

        if (!consents.allowed(order.customerId())) {
            return NotificationResult.SKIPPED;
        }

        gateway.send(new OutgoingMail(
            order.recipientEmail(),
            "Xác nhận thanh toán",
            "Đơn " + order.orderId()
                + " đã thanh toán " + order.amountVnd() + " VND"
        ));
        return NotificationResult.SENT;
    }

    private void validate(PaidOrder order) {
        if (order == null
                || order.orderId() == null
                || order.orderId().isBlank()
                || order.customerId() == null
                || order.customerId().isBlank()
                || order.recipientEmail() == null
                || order.recipientEmail().isBlank()
                || order.amountVnd() <= 0) {
            throw new IllegalArgumentException("Invalid paid order");
        }
    }
}

final class MailUnavailableException extends RuntimeException {
    MailUnavailableException(String message) {
        super(message);
    }
}
```

Shared business fixture:

```java
PaidOrder order = new PaidOrder(
    "O-42", "C-7", "buyer@example.test", 200_000L
);

OutgoingMail expected = new OutgoingMail(
    "buyer@example.test",
    "Xác nhận thanh toán",
    "Đơn O-42 đã thanh toán 200000 VND"
);
```

The service contract knows nothing about EasyMock or Mockito. What must be preserved during migration:

- **Invalid request:** `IllegalArgumentException` before any dependency calls.
- **Consent=false:** return `SKIPPED`, never call gateway.
- **Consent=true:** return `SENT`, send exact email, exactly once.
- **Gateway failure:** never return fake `SENT`; propagate exception.

The ordering **check consent before sending** is already protected by the `consent=false` branch without needing `InOrder` in every test.

## 5. Legacy Baseline: JUnit 4 + EasyMock on the Happy Path

Test before migration:

```java
import org.easymock.EasyMock;
import org.junit.Test; // JUnit 4

import static org.junit.Assert.assertEquals;

public class LegacyPaidOrderSuccessTest {
    @Test
    public void sendsExpectedMail() {
        ConsentPort consents = EasyMock.createMock(ConsentPort.class);
        MailGateway gateway = EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingMail expected = new OutgoingMail(
            "buyer@example.test",
            "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(true).once();
        gateway.send(expected);
        EasyMock.expectLastCall().once();
        EasyMock.replay(consents, gateway);

        assertEquals(NotificationResult.SENT,
                     service.notifyPaid(order));

        EasyMock.verify(consents, gateway);
    }
}
```

The cycle is **record → replay → act → verify**. A standard EasyMock `createMock` expects only recorded invocations; unexpected calls can fail immediately during replay. `void` methods are recorded by calling `gateway.send(expected)` followed by `expectLastCall().once()`.

**Strength of the old test:** verifies payload and call count, not just the return value. **Potential weakness:** if future expectations get added for logs/metrics/helpers outside the contract, the test gradually locks down internal structure. Keep the strength while reviewing extraneous expectations during migration.

## 6. New Version: JUnit Jupiter + Mockito Preserving the Oracle

Here is the Mockito version of the **same happy-path scenario**, using `ArgumentCaptor` to inspect the data crossing the mail-sending boundary:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class MigratedPaidOrderSuccessTest {
    @Test
    void sendsExactlyOneMailWithBusinessFields() {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        when(consents.allowed("C-7")).thenReturn(true);

        assertEquals(NotificationResult.SENT,
                     service.notifyPaid(order));

        ArgumentCaptor<OutgoingMail> captor =
            ArgumentCaptor.forClass(OutgoingMail.class);
        verify(gateway, times(1)).send(captor.capture());

        OutgoingMail sent = captor.getValue();
        assertEquals("buyer@example.test", sent.recipient());
        assertEquals("Xác nhận thanh toán", sent.subject());
        assertEquals("Đơn O-42 đã thanh toán 200000 VND",
                     sent.body());
    }
}
```

Compared to EasyMock:

1. There is no `replay` step.
2. `when(...).thenReturn(...)` only stubs the consent return value without imposing call counts.
3. `void` gateway calls need no stubbing in the happy path; Mockito records invocations automatically.
4. `verify(gateway, times(1)).send(captor.capture())` protects **exactly one send**, while the captor checks the payload.
5. We do not reflexively add `verifyNoMoreInteractions(consents, gateway)` because no requirement forbids other methods; for **"no extra sends,"** `times(1)` on `send` already protects that point.

**Why not just `verify(gateway).send(expected)`?** That is concise and works for immutable DTOs. However, if the service sends **one correct email plus one wrong extra email**, verifying against `expected` can still pass because it only counts calls matching the **expected argument**. Here `times(1).send(captor.capture())` checks the total count of `send` invocations—even with different payloads—and then asserts fields. This is intentional because **no duplicate sends** is part of the contract.

If `MailGateway` later acquires unrelated auxiliary methods, this test does not forbid them, reducing refactoring coupling.

## 7. The `consent=false` Scenario: Where Fault Detection Easily Drops

This is typically the biggest semantic gap when migrating from EasyMock's strict-by-expectation defaults to Mockito's defaults.

### Before: EasyMock Without Any Send Expectation

```java
import org.easymock.EasyMock;
import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class LegacyPaidOrderDeniedTest {
    @Test
    public void doesNotSendWithoutConsent() {
        ConsentPort consents = EasyMock.createMock(ConsentPort.class);
        MailGateway gateway = EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(false);
        // No expectation for gateway.send(...).
        EasyMock.replay(consents, gateway);

        assertEquals(NotificationResult.SKIPPED,
            service.notifyPaid(new PaidOrder(
                "O-42", "C-7", "buyer@example.test", 200_000L
            )));

        EasyMock.verify(consents, gateway);
    }
}
```

With standard mocks, if the SUT illegally calls `gateway.send(...)`, EasyMock reports an unexpected invocation during replay. The test did not have to write a separate negative assertion for that method.

### Incomplete Conversion: Keeping Only the Return Assertion

```java
when(consents.allowed("C-7")).thenReturn(false);

assertEquals(NotificationResult.SKIPPED,
             service.notifyPaid(order));

// Mistake: failed to verify gateway was never called.
```

Assuming mocks and SUT are initialized, a buggy implementation that **sends an email and still returns `SKIPPED`** would pass this test, because unstubbed `void` methods on Mockito mocks succeed silently by default.

### After: Mockito with Explicit Negative Verification

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class MigratedPaidOrderDeniedTest {
    @Test
    void doesNotTouchGatewayWithoutConsent() {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        when(consents.allowed("C-7")).thenReturn(false);

        assertEquals(NotificationResult.SKIPPED,
            service.notifyPaid(new PaidOrder(
                "O-42", "C-7", "buyer@example.test", 200_000L
            )));

        verifyNoInteractions(gateway);
    }
}
```

`verifyNoInteractions(gateway)` is the **oracle** for "do not touch the mail gateway without consent." If the contract only forbade `send` while permitting `gateway.healthCheck()`, choose `verify(gateway, never()).send(any())` instead of banning all interactions. Choose based on true semantics; do not copy EasyMock's strictness mechanically.

## 8. Invalid Input: Must Not Call Any Dependency

With `amountVnd = 0`, the service knows immediately the request is invalid; it must neither query consent nor send email. The migrated Mockito test should express both **rejection** and **zero side effects**:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class MigratedPaidOrderInvalidTest {
    @Test
    void invalidAmountStopsBeforeAnyDependency() {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        assertThrows(IllegalArgumentException.class,
            () -> service.notifyPaid(new PaidOrder(
                "O-42", "C-7", "buyer@example.test", 0L
            )));

        verifyNoInteractions(consents, gateway);
    }
}
```

This scenario **needs no stubs at all**. If a bulk migration keeps `when(consents.allowed(...)).thenReturn(true)` in `@BeforeEach` for every test, invalid branches will leave that stub unused. Under `STRICT_STUBS`, Mockito reports `UnnecessaryStubbingException`. The right fix is **removing unused stubs or moving them into the specific tests needing them**, not slapping class-wide `lenient()` to hide the issue.

### JUnit 5 Parameterized Tests Instead of Duplicated Cases

Once behavior is preserved, invalid-input cases sharing the **same oracle** can be consolidated:

```java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class MigratedInvalidInputsTest {
    static Stream<Arguments> invalidOrders() {
        return Stream.of(
            Arguments.of("null request", (PaidOrder) null),
            Arguments.of("blank orderId",
                new PaidOrder(" ", "C-7",
                    "buyer@example.test", 200_000L)),
            Arguments.of("missing customer",
                new PaidOrder("O-42", "",
                    "buyer@example.test", 200_000L)),
            Arguments.of("zero amount",
                new PaidOrder("O-42", "C-7",
                    "buyer@example.test", 0L)),
            Arguments.of("missing recipient",
                new PaidOrder("O-42", "C-7",
                    null, 200_000L))
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("invalidOrders")
    void rejectsBeforeCallingPorts(
        String scenario, PaidOrder order
    ) {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);

        assertThrows(IllegalArgumentException.class,
            () -> new PaidOrderEmailService(consents, gateway)
                .notifyPaid(order));

        verifyNoInteractions(consents, gateway);
    }
}
```

In a real project, `junit-jupiter-params` is required for parameterized tests. Do not merge cases with **different oracles** merely to shrink test counts: `consent=false` must query consent, whereas invalid inputs must not query it.

## 9. Gateway Throws an Error: Preserve the Failure Mode

When the mail gateway throws `MailUnavailableException`, the current service **propagates the error**; it does not falsely return `SENT` or retry uncontrollably.

### EasyMock: Expectation for a `void` Method

```java
EasyMock.expect(consents.allowed("C-7")).andReturn(true);

gateway.send(expected);
EasyMock.expectLastCall().andThrow(
    new MailUnavailableException("Mail provider unavailable")
);

EasyMock.replay(consents, gateway);

assertThrows(MailUnavailableException.class,
    () -> service.notifyPaid(order));

EasyMock.verify(consents, gateway);
```

This EasyMock excerpt assumes `consents`, `gateway`, `service`, `order`, and `expected` are initialized; `assertThrows` requires JUnit 4.13+ or JUnit Jupiter depending on the legacy test. Older JUnit 4 suites would check exceptions using their matching version's idiom.

### Mockito: Use `doThrow` for `void` Methods

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class MigratedMailFailureTest {
    @Test
    void exposesGatewayFailure() {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingMail expected = new OutgoingMail(
            "buyer@example.test",
            "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        when(consents.allowed("C-7")).thenReturn(true);
        doThrow(new MailUnavailableException("Mail provider unavailable"))
            .when(gateway).send(expected);

        assertThrows(MailUnavailableException.class,
            () -> service.notifyPaid(order));
    }
}
```

In Mockito, `void` methods cannot use `when(gateway.send(...))`. Beyond `assertThrows`, if you want to protect the exact payload attempted, add `verify(gateway).send(expected)`. Do not, however, verify every helper just to make the test feel "stricter."

**Note:** a provider timeout does not prove the email was not delivered. Unit tests verify only the service's exception-handling policy, not actual mail delivery.

## 10. Deliberate Fault Matrix to Compare Detection Power

Before deleting legacy tests, agree on a **hypothetical fault set** (*faults*) representing business risks. Each row describes a way the implementation could break and which test/oracle **must fail** if that fault is injected.

| ID | Deliberate Fault in SUT | Expected Detecting Test / Oracle | Consequence if Missed |
| --- | --- | --- | --- |
| **F1** | Remove validation for zero amount | `invalidAmountStopsBeforeAnyDependency`: exception and zero interactions | Notifying for invalid orders |
| **F2** | `Consent=false` yet still calls `gateway.send(...)` | `doesNotTouchGatewayWithoutConsent`: `verifyNoInteractions` | Unauthorized emails sent |
| **F3** | Send to an email different from the request | `sendsExactlyOneMailWithBusinessFields`: captor asserts recipient | Sending to wrong customer |
| **F4** | Alter order ID or amount in mail body | Happy-path test asserts body | Wrong data in notification |
| **F5** | Call `gateway.send` twice with different payloads | `times(1)` across **all `send` calls** | Duplicate notifications |
| **F6** | Skip calling `send` while still returning `SENT` | `verify(gateway, times(1))` | Reporting sent when unsent |
| **F7** | Swallow gateway exception and return `SENT` | `assertThrows(MailUnavailableException.class, ...)` | Hiding delivery failures |
| **F8** | On invalid request, query consent before throwing | `verifyNoInteractions(consents, gateway)` | Unnecessary I/O, wrong validation order |
| **F9** | Call an extra pure helper without changing outputs | Usually **no test should fail** | Valid refactoring |

Rows F1–F8 are **fault-detection targets**; F9 is a **refactoring-resilience check**. If a test fails on F9, that is not necessarily a win—it may indicate over-coupling to implementation details.

### Template for Recording Actual Execution Results

| Fault | Caught by Old Tests? | Caught by New Tests? | Conclusion |
| --- | --- | --- | --- |
| F1 | Not measured | Not measured | Evaluate after injecting controlled fault |
| F2 | Not measured | Not measured | Especially critical when converting EasyMock → Mockito |
| F3 | Not measured | Not measured | Verify exact recipient address |
| F4 | Not measured | Not measured | Verify mail body |
| F5 | Not measured | Not measured | Verify duplicates with differing payloads |
| F6 | Not measured | Not measured | Verify missing side effect |
| F7 | Not measured | Not measured | Verify exception propagation |
| F8 | Not measured | Not measured | Verify validation before I/O |

**Never fill in "detected" from guesswork.** Run tests against each injected fault or use an appropriate mutation tool and record real evidence. This lesson designs the methodology and examples; it does not assume those runs have already been executed.

## 11. How to Inject Controlled Faults Without Polluting the Main Branch

A safe manual approach is using a **dedicated temporary branch or worktree for experiments**, mutating one behavior at a time, running both cohorts, recording the results, and reverting before the next experiment.

A few **deliberately buggy** SUT variants to illustrate:

```java
// F2: Bug - sends despite denied consent:
if (!consents.allowed(order.customerId())) {
    gateway.send(new OutgoingMail(
        order.recipientEmail(), "Xác nhận thanh toán", "Không nên gửi"
    ));
    return NotificationResult.SKIPPED;
}

// F3: Bug - sends to wrong recipient:
gateway.send(new OutgoingMail(
    "other@example.test", "Xác nhận thanh toán", body
));

// F5: Bug - sends an extra second notification:
gateway.send(expected);
gateway.send(new OutgoingMail(
    "other@example.test", "Xác nhận thanh toán", body
));

// F6: Bug - skips send yet reports success:
return NotificationResult.SENT;
```

These are **alternative illustrative snippets**, not code to append consecutively to the real implementation. They assume `body` and `expected` from each experiment's context. Apply **only one fault per trial**.

Experimental procedure:

1. Save the clean base commit with baseline tests green.
2. Introduce one mutant F1…F8.
3. Run **the exact same scope** of old tests and new tests against that mutant.
4. Mark `KILLED` if tests fail for the mutated behavior; `SURVIVED` if tests pass; `ERROR/INCONCLUSIVE` if build, environment, or timing errors block a conclusion.
5. Restore the clean implementation before trying the next mutant.
6. If new tests miss a mutant caught by old tests, fix the new test's oracle before deleting the old test.
7. If old tests fail on a valid non-contractual refactor, consider dropping that redundant constraint in the new tests.

**Never push deliberately broken mutants to production branches or share them unisolated with teammates.** This is a test-evaluation technique, not a feature change.

## 12. Automated Mutation Testing: Helpful, Yet Not the Whole Answer

Java mutation testing tools such as **PIT (PITest)** automatically mutate code constructs—conditionals, return values, operators—and run tests to check whether mutants are caught. This complements a manual fault matrix.

How to read outcomes:

- **Killed:** the mutant caused at least one test to fail due to the altered behavior.
- **Survived:** tests still passed; may indicate missing assertions, missing scenarios, or a mutant whose behavior does not diverge on tested inputs.
- **No coverage:** the mutated code was never executed by the evaluated test scope.
- **Timed out / error:** investigate root cause; could be an infinite loop from the mutant, test infra error, or execution issue—do not count automatically as quality wins.
- **Equivalent mutant:** syntactic change that **does not alter observable behavior** under the semantics considered; reasonable tests cannot be expected to kill equivalent mutants.

Mutation score is typically calculated as killed mutants over eligible mutants, yet it is **not an absolute metric**. Changing included classes, mutator sets, test scope, or mutant exclusions makes before/after percentages non-comparable.

### How to Apply It During a Migration

1. Keep production code unchanged.
2. Select the target business class and the migration cohort's tests.
3. Run identical mutation configs against the **old suite** and **new suite** in separate evaluations.
4. Compare **which specific mutants survived or died**, not just a single percentage.
5. Cross-check against F1–F8: automated mutators may not generate domain faults like "wrong recipient" or "extra second send."
6. Supplement with manual faults or targeted tests for business risks automated mutators miss.

**Important:** running mutation plugins requires proper dependency, performance, and isolation setup. It **does not** replace reviewing whether assertions match the contract, and is not expected to be executed while authoring this Markdown guide.

## 13. EasyMock to Mockito: Differences to Audit Carefully

| Legacy Case | If Translated Mechanically to Mockito | How to Preserve Fault Detection |
| --- | --- | --- |
| No expectation recorded for forbidden `void` method | Mockito allows unstubbed `void` calls silently | `verifyNoInteractions(mock)` or scoped `never()` |
| EasyMock `expect(...).once()` | `when(...).thenReturn(...)` sets no call-count limit | `verify(mock, times(1))` **if count is contractual** |
| EasyMock strict control across mocks | Independent Mockito `verify` ignores order | `InOrder` **only if order matters** |
| EasyMock capture during recording | Mockito captures at `verify` after SUT runs | `ArgumentCaptor` + business field assertions |
| Nice mock allows undeclared calls | Default Mockito mocks are also permissive, with different semantics | Compare test outcomes; do not equate nice = lenient |
| Setup expectations shared across all branches | Unused Mockito stubs trigger strictness errors | Move stubs into the tests that actually need them |
| Legacy static/constructor mocking | Different API/instrumentation mechanisms | Prefer dependency injection; close scoped mocks properly |
| JUnit 4 `@RunWith` | Copying verbatim to JUnit Jupiter drops runner behavior | Use appropriate extensions or Vintage during transition |

**Important symmetry:** some EasyMock checks must become **explicit negative verifications** in Mockito; yet other EasyMock expectations were merely artifacts of recording syntax and need not be ported if outside the business contract.

## 14. What Strict Stubbing Helps With—and What It Does Not—During Migration

JUnit Jupiter and `MockitoExtension` can manage mocks and strictness:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MigratedWithExtensionTest {
    @Mock
    ConsentPort consents;

    @Mock
    MailGateway gateway;

    // Each @Test stubs only what its scenario uses.
}
```

`STRICT_STUBS` can detect:

- **`UnnecessaryStubbingException`:** stubs declared but never used.
- **`PotentialStubbingProblem`:** in some contexts, an invocation with arguments differing from declared stubbing; detection is heuristic.
- Helps handle stubbed invocations when using `verifyNoMoreInteractions`.

It **does not** turn Mockito into an EasyMock strict mock. An unstubbed `gateway.send(...)` call can still pass silently without an appropriate assertion or verification. Thus `verifyNoInteractions(gateway)` on the `consent=false` branch remains mandatory even with `STRICT_STUBS` enabled.

### Handling Unused Stubs

For example in `@BeforeEach`:

```java
@BeforeEach
void setUp() {
    when(consents.allowed("C-7")).thenReturn(true);
}
```

In invalid-input tests, the service never calls consent, leaving that stub unused. **Do not rush to apply `lenient()` to hide the error.** Moving the stub into tests that need consent is cleaner. If a legacy cohort temporarily keeps an optional shared stub, `lenient()` on that single stub can be a documented transitional measure, not the final state.

## 15. Auditing Spies and Hard-to-Mock Legacy Code

Some legacy cohorts use partial mocks to work around non-injectable designs. To keep migrated tests from triggering real side effects:

```java
// A spy may run the real method during stubbing itself:
// when(spyClient.fetch()).thenReturn(fakeValue);

// If forced to use a spy, doReturn avoids running fetch() during setup:
// doReturn(fakeValue).when(spyClient).fetch();
```

However, `doReturn` only skips the **stubbed method**; any unstubbed methods on the spy still execute for real. Never spy on real HTTP/SMTP/database clients just to dodge constructor refactoring. Prefer creating a **seam**:

```java
interface MailGateway {
    void send(OutgoingMail mail);
}

// SUT receives MailGateway via constructor.
// Production adapter calls external SDK; tests mock only MailGateway.
```

When legacy tests use PowerMock to intercept statics, constructors, or hard-to-replace methods, triage:

- **Can it become an injected port?** Prefer extracting the dependency.
- **Must static/constructor mocking remain temporarily?** Use Mockito APIs supported by your chosen version—such as `mockStatic`/`mockConstruction`—inside `try-with-resources`.
- **Are async threads involved?** Static/constructor mock scopes can be bound to the creating thread, not automatically propagated to workers.
- **Is private logic involved?** Test public SUT behavior rather than forcing tests into private methods.

Do not assume replacing PowerMock with Mockito is a simple import swap. JDK, instrumentation, `MockMaker`, module access, or mockability limits may apply; validate in a small cohort first.

## 16. Migrating Async Tests Without Adding Flakiness

An old test might write:

```java
service.startAsync();
Thread.sleep(100);
EasyMock.verify(listener);
```

This has two problems:

1. 100 ms may be too short on slow CI runners.
2. `sleep` does not prove task completion; verification can run while the worker is mid-flight.

If the SUT returns a `Future`:

```java
Future<?> task = service.startAsync();
task.get(1, TimeUnit.SECONDS);
verify(listener).onCompleted("O-42");
```

In this snippet, `verify` is Mockito verification in the migrated Mockito test; `service`, `listener`, and the `Future` return type must match your actual APIs. Waiting for completion before verifying is far more reliable than arbitrary delays.

If the SUT is fire-and-forget with no completion handle, `verify(listener, timeout(500)).onCompleted("O-42")` can wait for an invocation. Beware that **`timeout(...).times(1)` can pass early**, missing a duplicate arriving afterward. If you need an exact count through the end of a window, consider `after(...).times(1)` or, better yet, await worker lifecycle completion and use ordinary verification.

Any test creating its own executor/threads must clean up resources in `finally` or appropriate lifecycle hooks so workers never call mocks after a test ends.

## 17. JUnit 4 and JUnit 5: Controlled Migration of Runners, Rules, and Assertions

In large projects, you do not have to switch **mocking frameworks** and **test runner frameworks** across every file at once.

| Legacy Construct | JUnit Jupiter Option | What to Check |
| --- | --- | --- |
| `org.junit.Test` | `org.junit.jupiter.api.Test` | Correct package imports |
| `@Before`/`@After` | `@BeforeEach`/`@AfterEach` | Per-test setup/teardown |
| `@RunWith(MockitoJUnitRunner.class)` | `@ExtendWith(MockitoExtension.class)` | `@Mock`/`@Captor` initialization and strictness |
| `@Rule ExpectedException` | `assertThrows(...)` | Exception type and error-branch conditions |
| `@RunWith(Parameterized.class)` | `@ParameterizedTest` and matching source | Fresh mocks/fixtures per case |
| JUnit 4 tests running under JUnit Platform | May need Vintage engine during transition | Ensure no legacy tests vanish from discovery |
| Legacy static/constructor mocking | Mockito scoped mocking or seam injection | Close scopes and verify compatibility |

A safe strategy:

1. Ensure **legacy tests remain discovered and executed** during transition.
2. Add Mockito/JUnit 5 tests alongside for **one cohort**, without deleting old tests immediately.
3. Compare fault-detection power and stability.
4. Delete legacy tests in the same commit/PR backed by evidence of replacement.
5. Once zero project JUnit 4 tests remain, consider cleaning up Vintage/legacy dependencies per dependency policy.

**Do not treat rising or falling reported test counts as the sole criterion.** JUnit 4 and Jupiter report parameterized cases differently; displayed test counts can shift even when business scenarios stay unchanged.

## 18. Keeping Unit and Integration Cohorts Distinct

Legacy suites often label everything "unit test" even when some tests boot a Spring context, hit an in-memory DB, spin up HTTP stubs, or use a real message broker.

| Layer | What to Migrate / Verify | What Cannot Be Concluded |
| --- | --- | --- |
| **Pure unit test** | SUT logic with mocked ports via constructor | Does not prove Spring wiring |
| **Spring wiring test** | Qualifier, bean name, overriding the right bean | Mock beans do not prove real infrastructure |
| **Adapter contract test** | Data mapping, HTTP request/response, provider errors | Not equivalent to end-to-end delivery |
| **Integration test** | Transactions, DB, broker, real compatibility | No need to verify every internal call |

For instance, a test moving from legacy Spring `@MockBean` to `@MockitoBean` must verify **the bean actually used by the SUT** is the one overridden. Successfully creating a Mockito mock field is not enough, especially when a context holds multiple implementations of one interface. Exact APIs depend on Spring Test/Spring Boot versions; never swap annotations out of habit without reading active configuration.

## 19. Group-by-Group Migration Workflow and Quality Gates

```mermaid
flowchart TD
    A["Select a test cohort by contract"] --> B["Run legacy baseline tests"]
    B --> C["Record contract + fault matrix"]
    C --> D["Write new tests on same SUT"]
    D --> E["Run old & new on clean implementation"]
    E --> F{"Both pass reliably?"}
    F -- "No" --> G["Fix fixtures, lifecycle, or clarify contract"]
    G --> D
    F -- "Yes" --> H["Test controlled mutants/faults"]
    H --> I{"New catches what old caught?"}
    I -- "No" --> J["Add oracle/negative verification"]
    J --> H
    I -- "Yes" --> K["Review over-verification & flakiness"]
    K --> L["Merge cohort; remove legacy tests"]
    L --> M["Pick next cohort"]
```

### Gate 1 — Ready to Start

- Cohort has a clear SUT, dependencies, and business contract.
- Legacy baseline is understood; pre-existing failures are not hidden.
- Dedicated test command runs the cohort independently.
- Does not require upgrading dozens of unrelated libraries simultaneously.

### Gate 2 — Behavioral Equivalence on Clean Implementation

- New tests pass against the exact same SUT and test data.
- Success, rejection, exception, and critical side-effect branches each have an oracle.
- Zero real network/database calls from unit tests.
- No duplicate fixtures or double initialization of Mockito annotations.

### Gate 3 — Fault-Detection Power

- Relevant faults/mutants fail for the right reasons.
- If old tests catch F2 while new tests miss it, **do not delete old tests**.
- If old tests break on helper renaming without any business bug, new tests **may drop that check**.
- Never count equivalent mutants or random infrastructure failures as quality wins.

### Gate 4 — CI Ready

- Tests run stably across repeated executions and project-supported parallelism.
- Resources, static mocks, construction mocks, and executors close within proper scopes.
- Remaining dependencies/JUnit engines do not silently drop tests.
- Review approves deleting legacy tests and documents limits of the new tests.

Passing Gate 4 completes **that cohort only**. Never claim the entire project is migrated from one cohort's success.

## 20. Tracking Progress with Evidence Instead of File Counts

A tracking table can record:

| Cohort | Baseline | Key Oracles | Faults to Catch | New Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| Input validation | Not run | Exception + no interactions | F1, F8 | Not measured | Inconclusive |
| Consent & side effects | Not run | SKIPPED + forbid send | F2 | Not measured | Inconclusive |
| Successful email send | Not run | SENT + exact payload, once | F3–F6 | Not measured | Inconclusive |
| Gateway exception | Not run | Exception not swallowed | F7 | Not measured | Inconclusive |
| Static/legacy hard-to-mock | Not run | Public behavior, scope cleanup | Chosen by cohort | Not measured | Inconclusive |
| Async workflow | Not run | Completion + clear boundaries | Chosen by cohort | Not measured | Inconclusive |

When executed for real, replace "Not measured" with commit hashes/test runs and observed results. This is a **reporting template**, not empirical metrics. If a cohort has faults beyond F1–F8, add corresponding rows instead of forcing everything into the same illustrative matrix.

### Useful Tracking Indicators

- **Cohorts passing all gates**, not just migrated file counts.
- **Capture rate on critical faults** across a fixed, documented fault set.
- **Execution time + flaky rate** per cohort.
- **Legacy tests retained** due to missing equivalent oracles.
- **Implementation constraints removed** without losing fault detection.
- **Legacy dependencies ready for removal** once all callers have migrated.

Never set targets like "mutation score must always increase" if scope, mutator sets, or test strategy changed. Compare on a fixed sample and inspect specific mutants.

## 21. Risks When Running Legacy and Migrated Tests Together

During transition, legacy and migrated cohorts coexist. That is safe when they are **isolated and free of global side effects**. Common conflict sources:

1. **Static/global state:** legacy tests mutate singletons or system properties without restoring them.
2. **Mockito static/constructor scopes:** missing `close()` leaks wrong interception into later tests.
3. **Lingering threads/executors:** workers from old tests call mocks after new tests start.
4. **Shared fixed data:** two tests write to the same database/file/queue.
5. **Spring context cache:** tests override beans differently; context isolation must be understood.
6. **Incomplete JUnit discovery:** dropping Vintage too early makes JUnit 4 tests silently vanish from runs.

Never declare "the new suite is faster and green" a success if part of the old suite stopped being discovered or got skipped. Compare **actual executed test counts**, skipped lists, and before/after failure reports per cohort.

## 22. Diff-Reading and New-Test Evaluation Exercises

### Exercise A — Mockito Test Missing Negative Verification

```java
when(consents.allowed("C-7")).thenReturn(false);
assertEquals(NotificationResult.SKIPPED,
             service.notifyPaid(order));
```

**Question:** Will fault F2 (sending email despite `consent=false` and returning `SKIPPED`) reliably be caught?

**Answer:** No. Because a `void` gateway mock does not throw by default when called, the test can pass. Add `verifyNoInteractions(gateway)` when touching the send port is forbidden.

### Exercise B — Overly Narrow Payload Verification

```java
verify(gateway).send(expected);
```

**Question:** If the SUT sends `expected` once and also sends **another email**, will that `verify` line catch F5?

**Answer:** Not reliably. That verification counts only invocations **matching `expected`**; a `send(otherEmail)` call can go unnoticed. If the contract is **only one email sent in total**, use `verify(gateway, times(1)).send(captor.capture())` and check payload fields, or add an explicit check for no other `send` invocations.

### Exercise C — Shared Stub Causing Strictness Failure

```java
@BeforeEach
void setUp() {
    when(consents.allowed("C-7")).thenReturn(true);
}
```

**Question:** A `null`-request test never queries consent; what should you do when `STRICT_STUBS` reports unused stubbing?

**Answer:** Move the stub into tests that need consent. Do not disable `STRICT_STUBS` class-wide just to mask redundant setup.

### Exercise D — Mutation Score Rises Yet Tests Become Brittle

After migration, the new cohort verifies the exact call order of every internal helper; mutation score rises slightly, yet safe refactors break many tests.

**Question:** Should all those verifications be kept by default?

**Answer:** No. Re-examine the observable contract. Which real business bug was caught? If it only catches swapping two independent helpers, that is not meaningful improvement. Pick proper oracles and document the decision in review.

### Exercise E — Legacy Tests Dropped from Discovery

After adopting JUnit Platform and adding Jupiter tests, the report displays fewer total tests, all green.

**Question:** Can migration be declared successful?

**Answer:** No. JUnit 4 tests may have stopped running due to missing engine support. Verify the discovered test list against the baseline before deleting any legacy tests.

## 23. Checklist for Reviewing a Migration Pull Request

1. **Clear cohort boundary?** One contract/SUT/seam, not the whole repo in one PR.
2. **Baseline recorded?** Pre-change legacy test status is clearly understood.
3. **Same implementation?** Old and new tests check the same logic, without sneaky business edits during conversion.
4. **Real SUT runs?** Mock only external dependencies, never the logic under test.
5. **Negative verifications preserved?** No email/SMS sent, no DB writes, or no gateway calls on forbidden branches.
6. **Meaningful call counts?** Do not forget real duplicate guards, and do not verify pointless calls.
7. **Payloads protected?** Recipient, order ID, amount, and domain fields have oracles.
8. **Exception paths intact?** Gateway failures are not swallowed or turned into fake successes.
9. **Strictness understood?** `STRICT_STUBS` does not automatically fail unexpected `void` calls.
10. **No needless brittleness?** `InOrder`, `verifyNoMoreInteractions`, and tight matchers used only when contractually required.
11. **No duplicate mocks or leaks?** Extensions/sessions, `MockedStatic`/`MockedConstruction`, and executors have clean lifecycles.
12. **JUnit engine runs all tests?** Both old and new tests are discovered properly while coexisting.
13. **Fault matrix backed by evidence?** Representative faults checked, separating `KILLED` from `INCONCLUSIVE`.
14. **Flakiness controlled?** No reliance on `Thread.sleep`/shared state; CI runs steadily.
15. **Scope limits stated?** Mocked unit tests do not replace real provider contract and infra tests.
16. **Legacy deletion justified?** Delete only once new tests have full oracles; otherwise keep or supplement old tests.

## 24. Self-Check Questions

**Question 1.** Why do two passing test suites not prove equal fault-detection power?

**Answer:** Passing tests only show the current implementation satisfies current assertions. New tests might drop side-effect or payload checks. Use contract/fault matrices or mutation tests to verify whether specific faults are still caught.

**Question 2.** An old EasyMock test did not declare `mail.send(...)` when `consent=false`. What needs attention when converting to Mockito?

**Answer:** Mockito mocks silently allow unstubbed `void` calls by default. If **not sending** is required, add `verifyNoInteractions(gateway)` or a properly scoped `never().send(...)`.

**Question 3.** Why might `verify(gateway).send(expected)` fail to block a second email sent to another person?

**Answer:** Because it counts only invocations matching `expected`; calls with other payloads go uncounted. To forbid duplicates across all payloads, assert `times(1)` on `send` and capture the actual value.

**Question 4.** Does `STRICT_STUBS` replace all negative verifications?

**Answer:** No. It targets unused stubs, detectable argument mismatches, and some verification aids; it does not turn every unstubbed call into an error.

**Question 5.** Does a higher mutation score always mean better tests?

**Answer:** No. Ensure identical scope/mutators, exclude equivalent mutants, inspect individual mutants, and verify tests did not become brittle by checking internal details.

**Question 6.** Why migrate in cohorts instead of converting every test file in one pass?

**Answer:** Small batches allow baseline comparison, oracle alignment, fault isolation, compatibility checks, and easy rollbacks without risking the whole suite's detection power at once.

**Question 7.** An old async test used `Thread.sleep` followed by EasyMock verify. What should the new version prefer?

**Answer:** Completion signals such as `Future`/`CompletableFuture`/`CountDownLatch` plus managed executors. Use timed Mockito verification only when timing itself is the observable contract, never `sleep` as synchronization.

**Question 8.** When can legacy tests be deleted?

**Answer:** Once the new cohort tests the same contract, has evidence of catching critical faults, runs stably, all tests are discovered, and limits have been reviewed. Never delete merely because new code compiled and passed once.

**Key takeaway:** Migrating legacy tests is about **preserving and improving fault-detection power**, not mechanically turning `expect` into `when`. Divide suites into contract-clear cohorts, capture baselines, write replacements against the same SUT, compare via fault matrices/mutation testing, pay special attention to **negative interactions**, **payloads**, **invocation counts**, and **exception paths**, and only then delete legacy tests. Combining Mockito with restrained stubbing, boundary-focused `verify`/`ArgumentCaptor`, and cleanly injectable dependencies keeps Java unit tests catching important business bugs without breaking on valid refactoring.
