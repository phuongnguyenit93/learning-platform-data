# Distinguishing Default, Strict, and Nice Mocks

> **Chapter:** EasyMock. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson helps learners distinguish between `EasyMock.createMock(...)`, `createStrictMock(...)`, and `createNiceMock(...)`: which checks **call order**, which rejects **unrecorded calls**, and which allows unexpected calls without failing immediately. Through Java 17 and JUnit Jupiter examples, learners practice the **record → replay → verify** cycle, check arguments, capture data with `Capture`, and choose the right level of interaction verification. The lesson situates EasyMock in the context of learning test doubles and Mockito without conflating "strict" or "nice" across the two libraries.

## 1. Three Modes Answering Three Different Questions

EasyMock is a library for creating test doubles, typically for interfaces or dependencies called by the SUT. With EasyMock, a test can **record expected calls**, switch the mock into execution state, and then verify that the calls occurred.

Three common mock types:

- **Default mock** (`createMock`): recorded calls must occur the expected number of times with matching arguments; **does not require ordering** among expected calls. Unexpected calls usually fail immediately during the replay phase.
- **Strict mock** (`createStrictMock`): like the default mock, except **call order is checked**. When the SUT invokes a method out of sequence compared to the recorded expectations, the test fails.
- **Nice mock** (`createNiceMock`): does not enforce ordering of recorded calls and **allows unexpected calls**, returning a default value matching the return type instead of failing immediately. However, **recorded expectations must still be satisfied** at `verify`.

| Scenario | `createMock` — Default | `createStrictMock` | `createNiceMock` |
| --- | --- | --- | --- |
| Call matches method, arguments, count | Accepted | Accepted if **in order** | Accepted |
| Two expected calls occur **in reverse recorded order** | Usually accepted | **Fails** | Usually accepted |
| Extra call to method **with no recorded expectation** | Usually **fails immediately** | Usually **fails immediately** | Accepted, returns **default value** if non-void |
| Missing a call recorded as required | `verify` fails | `verify` fails | **`verify` still fails** |
| Primary purpose | Protect declared interactions without locking order | Protect sequence as a **contract** | Intentionally allow auxiliary/unimportant calls |

**Memorable summary:** *Default checks calls; strict checks calls plus order; nice tolerates unexpected calls.*

Do not infer from the word "nice" that the test no longer checks anything. It still checks the expectations that were recorded, though it can easily miss auxiliary calls that should have been forbidden. Conversely, do not use strict just to make a test look "stronger": if order is not in the requirements, strict tests break easily after valid refactorings.

## 2. EasyMock's Record → Replay → Verify Cycle

Unlike common Mockito usage, classic EasyMock organizes mocks around three explicit phases:

```text
                1. RECORD
  createMock(...)/createStrictMock(...)/createNiceMock(...)
              |
     Record expectations via method calls on the mock
     expect(...).andReturn(...)      <- value-returning method
     mock.voidMethod(...)            <- void method
     expectLastCall().once()         <- call count/condition
              |
              v
                 2. REPLAY
            replay(mock)
              |
     Real SUT calls mocked dependency
     EasyMock matches actual calls against expectations
              |
              v
                 3. VERIFY
            verify(mock)
              |
     Check that required expectations were satisfied
```

A small example with a value-returning method:

```java
import static org.easymock.EasyMock.*;

interface StockPort {
    boolean reserve(String sku, int quantity);
}

StockPort stock = createMock(StockPort.class);

// RECORD: this call must return true and be called once.
expect(stock.reserve("PEN", 2)).andReturn(true).once();

replay(stock); // Switch to REPLAY.

boolean reserved = stock.reserve("PEN", 2);

org.junit.jupiter.api.Assertions.assertTrue(reserved);
verify(stock); // Ensure expectations were satisfied.
```

The snippet above is illustrative inside a Java/JUnit method; the `interface` must be declared in an appropriate place in a real source file.

**Role of each tool:**

- `expect(...).andReturn(...)`: sets up the response and expectation for a **value-returning** method.
- `expectLastCall()`: operates on the last recorded expectation, especially useful for `void` methods. `once()` specifies one call; other call-count configurations also exist.
- `replay(...)`: ends recording and switches to the phase where the SUT uses the mock.
- `verify(...)`: verifies that required expectations occurred enough times.
- `reset(...)`: returns the mock to a fresh expectation-recording state, though usually **unnecessary** if each test creates its own mocks.

**Easy mistake:** forgetting `replay(mock)` and calling the SUT. Calls can then be interpreted as recording expectations, producing confusing results or error messages. Forgetting `verify(mock)` can prevent a test from detecting skipped required expectations, especially with nice mocks.

### How Are `void` Methods Recorded?

```java
interface AuditPort {
    void write(String event);
}

AuditPort audit = createMock(AuditPort.class);

audit.write("SENT"); // Record void method in RECORD.
expectLastCall().once();

replay(audit);
audit.write("SENT"); // Call during REPLAY.
verify(audit);
```

You do not write `expect(audit.write("SENT"))` because `write` returns `void` and has no value expression to pass to `expect`. This is a syntactic difference unrelated to choosing default, strict, or nice.

## 3. Production Example: A Service with Mandatory and Auxiliary Interactions

We use a service that sends a welcome message to a user. Business contract:

1. Reject commands with blank email/name before calling the dependency.
2. Normalize email/name and build the message.
3. Call `NotificationPort.prepare(email)` and then `NotificationPort.submit(message)`.
4. Depending on configuration, optionally record metric `WELCOME_SENT`.
5. Return the created message.

The SUT must always be a **real object**. Tests mock `NotificationPort`, the external communication boundary.

Place `src/main/java/training/easymockmodes/WelcomeNotificationService.java`:

```java
package training.easymockmodes;

import java.util.Objects;

record WelcomeCommand(String email, String displayName) {}

record NotificationMessage(
        String recipient,
        String subject,
        String body
) {}

interface NotificationPort {
    void prepare(String normalizedEmail);
    void submit(NotificationMessage message);
    void metric(String eventName);
}

public final class WelcomeNotificationService {
    private final NotificationPort port;

    public WelcomeNotificationService(NotificationPort port) {
        this.port = Objects.requireNonNull(port, "port");
    }

    public NotificationMessage send(
            WelcomeCommand command,
            boolean collectMetrics
    ) {
        if (command == null
                || command.email() == null
                || command.email().isBlank()
                || command.displayName() == null
                || command.displayName().isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid welcome command"
            );
        }

        String email = command.email().trim();
        String name = command.displayName().trim();

        NotificationMessage message = new NotificationMessage(
                email,
                "Chào mừng",
                "Xin chào " + name
        );

        port.prepare(email);
        port.submit(message);

        if (collectMetrics) {
            port.metric("WELCOME_SENT");
        }

        return message;
    }
}
```

The `record` and `interface` declarations are package-private so they can live in the same file as a `public` class. Use Java 17+ for records, and place tests in the same `training.easymockmodes` package to access them.

**Important:** this lesson uses `metric` as an *optional-in-scenario* interaction to illustrate nice mocks. In production software, if a metric is mandatory or forbidden on a given branch, **never silently ignore** that call.

## 4. Default Mock: Checks Calls Without Locking Order

`createMock(NotificationPort.class)` creates a mock that checks expectations but **does not enforce order by default**.

The test below deliberately records two expectations **in reverse order of how the real SUT calls them**, showing that a default mock still accepts them when both happen the right number of times with the right arguments.

Place `src/test/java/training/easymockmodes/DefaultMockTest.java`:

```java
package training.easymockmodes;

import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DefaultMockTest {

    @Test
    void mockMacDinhKhongBatThuTuGhiExpectation() {
        NotificationPort port = createMock(NotificationPort.class);
        WelcomeNotificationService sut =
                new WelcomeNotificationService(port);

        WelcomeCommand command =
                new WelcomeCommand(" a@example.test ", " An ");
        NotificationMessage expected = new NotificationMessage(
                "a@example.test", "Chào mừng", "Xin chào An"
        );

        // RECORD: intentionally record submit before prepare.
        port.submit(expected);
        expectLastCall().once();
        port.prepare("a@example.test");
        expectLastCall().once();

        replay(port);

        // Real code calls prepare before submit.
        NotificationMessage actual = sut.send(command, false);

        assertEquals(expected, actual);
        verify(port);
    }
}
```

Here:

- Even though `submit` is recorded before `prepare`, the default mock does not enforce ordering between expectations.
- `expectLastCall().once()` clarifies that each call must occur once; by default a standard expectation also requires once.
- `verify(port)` confirms both expectations were fulfilled.
- JUnit's `assertEquals(expected, actual)` checks the data produced by the SUT, **not just** EasyMock.

**Default does not mean "nice":** if `sut.send(command, true)` additionally calls `metric("WELCOME_SENT")` in this same test, the metric call has no recorded expectation and the default mock fails. That is the fundamental difference between default and nice.

### A Test Deliberately Illustrating an Unexpected Call

```java
@Test
void mockMacDinhTuChoiLoiGoiMetricKhongDuocGhi() {
    NotificationPort port = createMock(NotificationPort.class);
    WelcomeNotificationService sut =
            new WelcomeNotificationService(port);

    NotificationMessage expected = new NotificationMessage(
            "a@example.test", "Chào mừng", "Xin chào An"
    );
    port.prepare("a@example.test");
    expectLastCall().once();
    port.submit(expected);
    expectLastCall().once();

    replay(port);

    org.junit.jupiter.api.Assertions.assertThrows(
            AssertionError.class,
            () -> sut.send(
                    new WelcomeCommand("a@example.test", "An"),
                    true
            )
    );
}
```

This snippet can be added to `DefaultMockTest` using the existing imports. `assertThrows(AssertionError.class, ...)` is used to **teach the mechanism**; in real business tests you do not intentionally omit an expectation just to see the framework throw. You do not need to call `verify` after a replay that intentionally failed due to an unexpected call.

## 5. Strict Mock: Order Is Actually Enforced

`createStrictMock(...)` preserves the default mock's checks on method, arguments, and count, while also enforcing **the recorded order of expectations**.

With `WelcomeNotificationService`, if the `NotificationPort` API genuinely requires `prepare` before `submit` (for instance, opening a transaction before writing), that order may be part of the contract.

Place `src/test/java/training/easymockmodes/StrictMockTest.java`:

```java
package training.easymockmodes;

import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createStrictMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

class StrictMockTest {

    @Test
    void strictMockChapNhanThuTuPrepareRoiSubmit() {
        NotificationPort port =
                createStrictMock(NotificationPort.class);

        WelcomeCommand command =
                new WelcomeCommand("a@example.test", "An");
        NotificationMessage expected = new NotificationMessage(
                "a@example.test", "Chào mừng", "Xin chào An"
        );

        // RECORD in the contract's required order.
        port.prepare("a@example.test");
        expectLastCall().once();
        port.submit(expected);
        expectLastCall().once();

        replay(port);

        WelcomeNotificationService sut =
                new WelcomeNotificationService(port);
        assertEquals(expected, sut.send(command, false));
        verify(port);
    }
}
```

If recording puts `submit` then `prepare` while real code still calls `prepare` first, the strict mock catches the order mismatch immediately during replay. Snippet illustrating the failure:

```java
@Test
void strictMockPhatHienThuTuExpectationBiNguoc() {
    NotificationPort port =
            createStrictMock(NotificationPort.class);

    NotificationMessage expected = new NotificationMessage(
            "a@example.test", "Chào mừng", "Xin chào An"
    );

    // RECORD reverses the order relative to SUT execution.
    port.submit(expected);
    expectLastCall().once();
    port.prepare("a@example.test");
    expectLastCall().once();

    replay(port);

    WelcomeNotificationService sut =
            new WelcomeNotificationService(port);

    org.junit.jupiter.api.Assertions.assertThrows(
            AssertionError.class,
            () -> sut.send(
                    new WelcomeCommand("a@example.test", "An"),
                    false
            )
    );
}
```

This second snippet goes inside `StrictMockTest` using its existing imports. Do not use this kind of intentional-failure test as a primary "quality check" for production code: the goal is to illustrate that **strict differs from default by checking order**.

### Which Sequences Are Worth Enforcing?

Sequences appropriate to lock in tests:

- `beginTransaction` must happen before `commit`.
- `authenticate` must happen before `sendSensitiveData`.
- `reserve` must happen before `publishConfirmed` if required by the system.
- `prepare` must precede `submit` if specified by the collaborator API.

Sequences that usually **should not** be locked:

- Calling getter A before getter B.
- Reading config before/after creating a temporary variable.
- Two independent calls that can be swapped without changing the outcome.
- Internal helper details modified during refactoring.

**Strict mocks do not automatically make tests better.** They only make interaction constraints tighter. If a constraint does not belong to the contract, the test becomes brittle.

## 6. Nice Mock: Allows Unexpected Calls Without Dropping Recorded Expectations

`createNiceMock(...)` differs from default/strict in how it handles **unexpected calls**: instead of failing immediately, the mock permits the call and returns a suitable default value. For a `void` method like `metric(...)`, the unexpected call is accepted without needing a response.

Place `src/test/java/training/easymockmodes/NiceMockTest.java`:

```java
package training.easymockmodes;

import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

class NiceMockTest {

    @Test
    void niceMockChoPhepMetricPhuNgoaiExpectation() {
        NotificationPort port =
                createNiceMock(NotificationPort.class);

        NotificationMessage expected = new NotificationMessage(
                "a@example.test", "Chào mừng", "Xin chào An"
        );

        // These two calls are still REQUIRED once.
        port.prepare("a@example.test");
        expectLastCall().once();
        port.submit(expected);
        expectLastCall().once();

        replay(port);

        WelcomeNotificationService sut =
                new WelcomeNotificationService(port);
        NotificationMessage actual = sut.send(
                new WelcomeCommand("a@example.test", "An"),
                true // SUT also calls metric("WELCOME_SENT").
        );

        assertEquals(expected, actual);
        verify(port);
    }
}
```

`verify(port)` still ensures `prepare` and `submit` occurred as recorded. The `metric("WELCOME_SENT")` call has no expectation, yet the **nice mock ignores it** because it is an unrecorded interaction.

Distinguish two things:

- **Unexpected calls:** nice mocks can tolerate them.
- **Expected calls that do not happen:** `verify` can still fail.

If the test required `port.submit(expected)` but the SUT did not call it—or called `submit(other)` instead—the `submit(expected)` expectation remains unsatisfied. Nice mocks do not waive responsibility for recorded expectations.

### Why Can Nice Mocks Be Dangerous?

Suppose we only wrote:

```java
NotificationPort port = createNiceMock(NotificationPort.class);
replay(port);

// No expectations recorded for prepare/submit/metric.
WelcomeNotificationService sut =
        new WelcomeNotificationService(port);

NotificationMessage actual = sut.send(
        new WelcomeCommand("a@example.test", "An"), true
);
assertEquals("a@example.test", actual.recipient());
verify(port);
```

The test can pass even though it **never checked** that `submit` was called with the right request. This is *false confidence*: the mock API accepts all interactions, and the test only asserts SUT output. If actually sending the message is an important contract, you must record `submit(expected)` (or use an equivalent observation mechanism).

**Rule:** nice mocks are only appropriate when unimportant auxiliary interactions are allowed to change, while strong assertions/expectations remain at the business boundary.

## 7. Nice Mock Default Return Values and the Risk of Masking Error Branches

EasyMock nice mocks return default values when receiving unrecorded calls. Example with a simple interface:

```java
interface PricingDirectory {
    int feeCents(String sku);
    boolean supported(String sku);
    String providerName(String sku);
}
```

Illustrative test:

```java
package training.easymockmodes;

import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;

class NiceReturnValuesTest {
    @Test
    void loiGoiKhongGhiKyVongNhanDefaultValue() {
        PricingDirectory prices =
                createNiceMock(PricingDirectory.class);

        replay(prices);

        assertEquals(0, prices.feeCents("SKU-1"));
        assertFalse(prices.supported("SKU-1"));
        assertNull(prices.providerName("SKU-1"));

        verify(prices);
    }
}
```

For `int`, the default value is `0`; for `boolean`, `false`; for `String`, `null` in the example. Do not assume every complex type has a domain-appropriate default value.

**Dangerous trap:** If the SUT uses `feeCents` and a nice mock returns `0` because the test forgot to record an expectation, the test might pass due to a coincidental "zero fee." Yet production might need to charge a real fee. Likewise, `supported` returning `false` could cause the service to skip a branch the test thought it was exercising.

To test business branches that depend on dependency values, **record expectations with explicit responses**:

```java
PricingDirectory prices =
        createNiceMock(PricingDirectory.class);

org.easymock.EasyMock.expect(prices.feeCents("SKU-1"))
        .andReturn(2_500)
        .once();

replay(prices);
assertEquals(2_500, prices.feeCents("SKU-1"));
verify(prices);
```

This test still does not replace testing real fee calculation logic: `2_500` is a number configured by the test itself. It only illustrates creating a controlled response; a good test must call the **real SUT** and assert the behavior derived from that response.

## 8. Nice Does Not Make Recorded Expectations Disappear

A common misconception: "Nice mocks don't need `verify` and won't fail on missing calls." That is **false** for recorded required expectations.

Example:

```java
@Test
void niceMockVanPhatHienExpectationBiThieu() {
    NotificationPort port =
            createNiceMock(NotificationPort.class);

    // Test requires submitting a different message than SUT creates.
    NotificationMessage required = new NotificationMessage(
            "other@example.test", "Chào mừng", "Xin chào An"
    );

    port.submit(required);
    expectLastCall().once();

    replay(port);

    WelcomeNotificationService sut =
            new WelcomeNotificationService(port);
    sut.send(
            new WelcomeCommand("a@example.test", "An"),
            true
    );

    // Mismatched calls are tolerated by the nice mock,
    // but the submit(required) expectation still never occurred.
    org.junit.jupiter.api.Assertions.assertThrows(
            AssertionError.class,
            () -> verify(port)
    );
}
```

This snippet goes inside `NiceMockTest`, using the existing imports `createNiceMock`, `expectLastCall`, `replay`, and `verify`. It demonstrates the consequence of an unsatisfied expectation; in real business tests, write the proper expectation and let the test fail naturally if the SUT violates it.

**Make the distinction clear:** nice mocks **allow unexpected calls**, rather than **declaring all expectations optional**.

If you want to expect **a call that may or may not happen**, EasyMock offers count configurations like `anyTimes()` when appropriate to the contract. However, `anyTimes()` and nice mocks are two separate concepts: one defines the count range of **a single expectation**; the other governs how the mock handles **unexpected calls**.

## 9. Differences When the SUT Adds a New Call

Suppose initially the SUT only calls:

```java
port.prepare(email);
port.submit(message);
```

After a valid refactoring, the system adds:

```java
port.prepare(email);
port.submit(message);
port.metric("WELCOME_SENT");
```

What happens if the test only recorded expectations for `prepare` and `submit`?

| Mock | Outcome | What the Test Implicitly Requires |
| --- | --- | --- |
| **Default** | Fails upon encountering unrecorded `metric` | No interactions outside declared expectations. |
| **Strict** | Fails upon encountering `metric`, and enforces recorded order | No extra interactions **and** exact sequence. |
| **Nice** | Allows `metric`; `verify` still checks `prepare`/`submit` | Unrecorded auxiliary interactions may appear. |

If the metric is actually a business requirement (e.g., regulatory audit), a nice mock could hide a bug. If it is merely system observability unrelated to what the test cares about, a default mock could cause tests to break whenever the implementation changes. In that case, an **intentional nice mock with concrete expectations** can be a pragmatic choice.

Before switching a mock from default to nice just because a new call broke the test, confirm:

1. Is the new call allowed to happen in this scenario?
2. Does it have forbidden side effects, high cost, or alter the contract?
3. Is the current test verifying what matters most?
4. Can dependencies be split more cleanly so metrics/audits do not couple every test to an oversized interface?

## 10. EasyMock Strict Does Not Mean Mockito `STRICT_STUBS`

Because this module primarily practices Mockito, it is easy to carry the wrong meaning of "strict" into EasyMock.

| Concept | EasyMock | Mockito |
| --- | --- | --- |
| Basic mock | `EasyMock.createMock(Type.class)` with **record → replay → verify** | `Mockito.mock(Type.class)`; usually stubbed with `when(...).thenReturn(...)` and verified with `verify(...)`. |
| Order checking | `createStrictMock(...)`: checks expectation order on that mock | Use `InOrder` when order is truly needed; `Mockito.mock(...)` is not strict-order by itself. |
| Unused stubbing | Different mechanism/terminology from Mockito `STRICT_STUBS` | `STRICT_STUBS` detects unused stubs and certain mismatches depending on configuration. |
| Unstubbed/unexpected call | Default EasyMock usually fails during replay | Regular Mockito mock returns default answers and records invocations; tests must verify if it matters. |
| Allowing unexpected calls | `createNiceMock(...)` | No one-to-one equivalent via `Mockito.lenient()`. |
| Capturing arguments | `Capture<T>` and `capture(...)` | `ArgumentCaptor<T>` and `capture()`. |

**Specifically:** `Mockito.lenient()` mainly relaxes **strictness checks around stubbing**. It is **not** a direct translation of `EasyMock.createNiceMock()`. EasyMock's nice mock determines how unexpected calls are handled **during replay**.

### Code Style Comparison

For the same `reserve` boundary:

```java
// EasyMock:
StockPort easy = EasyMock.createMock(StockPort.class);
EasyMock.expect(easy.reserve("PEN", 2)).andReturn(true);
EasyMock.replay(easy);

boolean result = easy.reserve("PEN", 2);

EasyMock.verify(easy);
```

```java
// Mockito:
StockPort mockito = Mockito.mock(StockPort.class);
Mockito.when(mockito.reserve("PEN", 2)).thenReturn(true);

boolean result = mockito.reserve("PEN", 2);

Mockito.verify(mockito).reserve("PEN", 2);
```

These two examples illustrate APIs and **do not replace business tests**, because they just call the mocks themselves. In a real test, the Act step must call the SUT, with mocks serving only as collaborators.

Important observation: EasyMock expectations are recorded **before** calling `replay`; Mockito allows stubbing and verification through its own API. Do not mix `EasyMock.replay(mockitoMock)` or `Mockito.verify(easyMock)` expecting the libraries to share state.

## 11. Capturing Arguments in EasyMock: `Capture` Similar in Role to `ArgumentCaptor`

If the SUT builds a complex object and calls `port.submit(message)`, we may want to inspect individual fields of the actual message instead of only comparing objects.

EasyMock provides `Capture<T>` and the `capture(...)` matcher:

```java
package training.easymockmodes;

import org.easymock.Capture;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.capture;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.newCapture;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CapturingMessageTest {

    @Test
    void layMessageDuocSutTaoVaGuiRa() {
        NotificationPort port = createMock(NotificationPort.class);
        WelcomeNotificationService sut =
                new WelcomeNotificationService(port);

        Capture<NotificationMessage> messageCapture = newCapture();

        // RECORD: prepare has concrete argument; submit captures real argument.
        port.prepare("a@example.test");
        expectLastCall().once();

        port.submit(capture(messageCapture));
        expectLastCall().once();

        replay(port);

        sut.send(
                new WelcomeCommand(" a@example.test ", " An "),
                false
        );

        verify(port);

        NotificationMessage sent = messageCapture.getValue();
        assertEquals("a@example.test", sent.recipient());
        assertEquals("Chào mừng", sent.subject());
        assertEquals("Xin chào An", sent.body());
    }
}
```

**Effect:** `Capture` collects data from the **real invocation on the mock** while the SUT runs. It cannot inspect internal SUT state or prove that a real HTTP gateway delivered successfully.

Since `NotificationMessage` is a record with value-based `equals`, a simpler approach could also be:

```java
port.submit(new NotificationMessage(
        "a@example.test", "Chào mừng", "Xin chào An"
));
expectLastCall().once();
```

Use `Capture` when you need to inspect specific fields, dynamically generated data, or complex types hard to compare directly. Do not turn every test into a captor exercise when the expected object is already clear.

## 12. Matchers and Call Counts: Strictness Level Does Not Change Rules

EasyMock supports matchers in expectations, such as `eq(...)`, `anyString()`, `anyInt()`, and type matchers. When recording a multi-parameter method, if you use a matcher for one argument, use matchers consistently for all remaining arguments in that same call.

Example:

```java
interface MessageQueue {
    boolean enqueue(String topic, String payload);
}

MessageQueue queue = EasyMock.createMock(MessageQueue.class);

EasyMock.expect(queue.enqueue(
        EasyMock.eq("notifications"),
        EasyMock.anyString()
)).andReturn(true).once();

EasyMock.replay(queue);
```

This snippet is the Arrange portion of a test, before calling the SUT and verifying expectations. A proper test must call the real SUT that enqueues, then assert output and `verify(queue)`.

**Avoid overly broad matchers:** `anyString()` can prevent a test from catching a wrong payload if there is no extra assertion or captor. For a fixed payload required by the contract, `eq(expectedPayload)` is usually stronger.

### Configuring Call Counts

```java
port.metric("WELCOME_SENT");
expectLastCall().once();       // Called once.

port.metric("HEARTBEAT");
expectLastCall().anyTimes();   // Allows 0 or more times.
```

This code is in the **record phase** on a `port` mock before `replay` is called. `once()` and `anyTimes()` apply to **specific expectations**; they do not turn the whole mock from default to nice or strict.

If metrics may be emitted arbitrarily while other operations must remain exact, consider `anyTimes()` for the metric rather than switching the **entire** mock to nice. This relaxes the condition only for a known interaction while keeping the ability to catch other unexpected calls.

### Strictness Should Match Business Meaning

A way to choose:

- Test requires exact **arguments and counts**, order irrelevant → default mock.
- Test truly requires exact **protocol ordering** → strict mock or an order check designed for that boundary.
- Test allows **other unrecorded calls** because they are outside the contract → intentional nice mock, while still recording required expectations.
- Only **one call** is optional/repeatable → consider an `anyTimes()` expectation rather than making the whole mock nice.

## 13. Common Mistakes and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Unexpected method call` when SUT runs | Default/strict mock received an unrecorded call, wrong arguments, or too many calls | Check if SUT violates the contract, then fix expectations or choose appropriate mode. |
| Test fails when swapping two independent calls | Used strict mock to lock unimportant order | Use default mock if order is not part of the contract. |
| Nice test passes even though SUT forgot a critical collaborator | Never recorded the required expectation | Record `submit(expected)` and always call `verify`. |
| `verify` fails on nice mock | Required expectation never occurred even though other calls were tolerated | Check actual arguments and counts; do not assume nice skips checks. |
| `int` call returns `0` making test pass unexpectedly | Nice mock used default value for an unrecorded method | Record an explicit expectation and response if the value is an important input. |
| Calling SUT before `replay` | Mock is still in record mode | Finish Arrange/expectations, call `replay`, then Act. |
| Forgetting `verify` | Missing expectations may go undetected at test end | Call `verify` after SUT runs, except in tests intentionally proving replay fails. |
| Using `expect(mock.voidMethod())` | Java void methods return no value | Call the void method in record, then `expectLastCall()`. |
| `AssertionError` from overly tight expectations | Valid SUT refactoring broke a test tied to details | Record only contract interactions; do not lock getters/helpers arbitrarily. |
| Confusing EasyMock strict and Mockito `STRICT_STUBS` | The two terms protect different things | EasyMock strict checks order; Mockito strict stubs checks stubbing. |
| Test calls mock directly instead of SUT | Test only verifies framework returns its own stub | Instantiate real SUT, let SUT call collaborators, and assert behavior. |
| Two tests affect each other | Shared mock or improper lifecycle setup/teardown | Create fresh mocks in every test; avoid shared mutable state. |
| Capture has no value | Recorded call did not occur as expected | Check invocation and `verify` before `getValue()`. |
| Matcher masks bad data | Overly broad matcher used for critical field | Use specific `eq(...)` or `Capture` to assert contents. |

**Systematic debugging:** check which factory created the mock; what expectations were recorded; whether the SUT ran after `replay`; and whether the failure is an **unexpected call in replay**, **wrong order**, or an **unmet expectation at verify**. Each points to a different problem.

## 14. When Should You Not Choose Any of the Three EasyMock Types?

Even though EasyMock can mock interfaces or many concrete classes depending on version/runtime capabilities, not every dependency should be mocked.

### Pure Logic → Use the Real Class

A `ShippingFeeCalculator` that computes fees from weight or order total without I/O should normally be instantiated directly and checked with JUnit assertions. Mocking it to return an expected number only tests the numbers the test itself supplied.

### Stateful Repository → Consider a Fake

An in-memory `Map`-backed fake repository can simulate `save` and `find` across multiple steps, making workflow tests clearer than scattered expectations. However, a fake does not prove real SQL/transactions are correct.

### Real HTTP/Database/Queue → Mock at the Boundary

This is where default/nice/strict mocks can help in service unit tests. Yet to test the HTTP or JDBC adapter itself, you need separate contract/integration tests with an appropriate test harness or real test environment.

### Spy/Partial Mocking → Carries Side-Effect Risk

A partial mock or spy (depending on the tool) can run real methods and side effects during setup or invocation. Do not choose a spy just because a default mock feels too strict; review responsibilities and dependency structure. The goal is to keep the SUT real and isolate external boundaries, not mock parts of the algorithm under test.

## 15. Self-Check Practice Exercises

### Exercise A — Predict Outcomes of the Three Modes

Two calls are recorded in order `port.submit(message)` then `port.prepare(email)`, while the real SUT calls `prepare` then `submit`, with no metric call.

Predict what happens when the mock is created with:

1. `createMock`.
2. `createStrictMock`.
3. `createNiceMock`.

Explain based on **ordering rules**, not just "strictness level."

### Exercise B — Adding a Metric Call

To the SUT with `prepare`/`submit`, `metric("WELCOME_SENT")` is added. The test only records the original two calls. Predict what happens with default, strict, and nice.

Then decide: if metrics are an **allowed auxiliary interaction**, should you use nice, an `anyTimes()` expectation for metrics, or update the contract test another way? State why you choose the narrowest meaningful option.

### Exercise C — Nice Does Not Drop Expectations

Create a nice mock and record an expectation `submit(expected)`. After replay, the SUT calls `submit(other)` instead. Predict behavior during replay and at `verify`. Explain why the test must not omit `verify`.

### Exercise D — Distinguishing `void` and Value-Returning Methods

Create an interface:

```java
interface ShippingPort {
    boolean reserve(String sku, int count);
    void publish(String orderId);
}
```

Use `expect(...).andReturn(true)` for `reserve` and `expectLastCall().once()` for `publish`. Call `replay`, let a real SUT call both methods, and then `verify`. Do not write `expect(port.publish(...))`.

### Exercise E — Capturing Generated Data

Use `Capture<NotificationMessage>` on `NotificationPort.submit`. After the SUT sends a command with extra whitespace in email and name, check the recipient, subject, and body of the captured message. Explain why this test is stronger than just calling `verify` with an overly broad matcher.

### Exercise F — Choosing Strict Based on Contract

One service calls `validate` then `persist` as an explicit requirement; another service calls `lookupConfig` and `lookupFeatureFlag` independently. For each case, choose strict or default and explain why a refactoring that swaps order is valid only in the second case.

### Exercise G — Comparing with Mockito

Given two tests with equivalent business intent: one using EasyMock default, one using Mockito `mock`. State the difference when the SUT calls an additional unexpected method. Explain why `Mockito.lenient()` is **not** a direct translation of `EasyMock.createNiceMock()` and why `Mockito.InOrder` is closer to ordering requirements than `Mockito.STRICT_STUBS`.

### Exercise H — Spotting a False-Green Test

A test uses `createNiceMock` without recording `submit`, calls the SUT, asserts the returned message has the right email, and concludes "notification was sent successfully." Point out the missing verification step and add a meaningful expectation for the sending side effect.

### Guided Answers

- **A:** Default and nice do not lock expectation order; strict enforces the recorded order.
- **B:** Default/strict report an unexpected call; nice ignores the metric. If only metrics are optional, an `anyTimes()` expectation can be clearer when wanting to keep a default mock.
- **C:** Nice accepts the wrong call as an unexpected interaction, yet the `submit(expected)` expectation remains missing; `verify` fails.
- **D:** `void` methods use `expectLastCall`, value-returning methods use `expect(...).andReturn(...)`.
- **E:** Capture collects the exact object passed by the SUT, enabling assertions on content fields.
- **F:** Strict is only for sequences that are part of the contract; default works well for two independent queries.
- **G:** EasyMock default rejects unrecorded calls; Mockito mocks usually return defaults and require appropriate verification. EasyMock strict-order differs from Mockito strict stubs.
- **H:** The test needs an expectation for `submit(expected)` and `verify(port)`; the SUT's return value does not prove the side effect occurred.

## 16. Checklist Before Choosing Default, Strict, or Nice Mock

- [ ] I have correctly identified the **real SUT** and collaborators to replace with test doubles.
- [ ] I understand EasyMock's **record → replay → verify**.
- [ ] I distinguish value-returning methods (`expect`) from `void` methods (`expectLastCall`).
- [ ] I know **default mocks** require method/arguments/count without enforcing order by default.
- [ ] I choose **strict mocks** only when invocation order belongs to the contract.
- [ ] I understand **nice mocks** tolerate unexpected calls but **do not drop** recorded expectations.
- [ ] I always `verify` expectations that need checking, except in demonstrations intentionally throwing during replay.
- [ ] I do not rely on a nice mock's `0`, `false`, or `null` values as real business data.
- [ ] I do not use nice mocks to hide forbidden side effects or omit required operations.
- [ ] I consider `anyTimes()` for a single optional interaction instead of relaxing the entire mock.
- [ ] I check important arguments via concrete expectations or `Capture`.
- [ ] I do not confuse EasyMock strict with Mockito `STRICT_STUBS`, or nice with `lenient()`.
- [ ] I do not use `createStrictMock` just to make a "stricter test."
- [ ] I do not mock the SUT's own algorithm, avoiding testing values stubbed by the test itself.
- [ ] I keep unit tests isolated by creating separate mocks per test.
- [ ] I add integration/contract tests only where real adapters and external systems need testing.

**Conclusion:** In EasyMock, a **default mock** rejects unrecorded calls without locking order; a **strict mock** also checks call order; a **nice mock** ignores unexpected calls and returns default values while still requiring recorded expectations to be satisfied at `verify`. Choose the mock mode based on the **interaction contract** rather than a sense of "stronger" or "easier." Keep the SUT running for real, record only truly important calls, check outputs with JUnit, and use `Capture` when inspecting outgoing data. This approach helps tests catch business bugs without becoming brittle during refactoring.
