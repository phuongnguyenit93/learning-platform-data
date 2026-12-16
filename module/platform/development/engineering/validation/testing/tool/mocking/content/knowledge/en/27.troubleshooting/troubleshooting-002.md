# TooManyActualInvocations and TooFewActualInvocations

In the **Troubleshooting** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, we focus on cases where Mockito reports an error when **the actual invocation count does not match the count required by the test**. The two common exception names are `TooManyActualInvocations` and `TooFewActualInvocations`. They appear in the *verification* error group, usually after you have run the real SUT and used `verify(...)` to check interactions with a mock.

Both provide an important signal, but **neither automatically says whether production code or the test is wrong**. A test might overcount unimportant reads; conversely, a bug might call a payment gateway twice, allowing an "exactly once" verification to catch a real defect. The right approach is to examine **the business contract, which calls are counted in verification, and when you verify** before deciding whether to fix the test or the SUT.

> **Core distinction:** `TooManyActualInvocations` typically means **there are more matching calls than requested**; `TooFewActualInvocations` typically means **there are fewer matching calls than requested, yet at least one matching call occurred**. Cases with **zero matching calls** or using a different verification mode may produce a **different Mockito error type**. Read the actual message instead of relying solely on the exception name.

## 1. Learning Objectives

After this lesson, you can:

1. Interpret `Wanted n times`, `But was m times`, and the call locations Mockito displays in the error message.
2. Reproduce and explain `TooManyActualInvocations` / `TooFewActualInvocations` when using `verify(mock, times(n))`.
3. Understand that `verify(mock)` defaults to `times(1)` for the verified call.
4. Determine that counted calls are matched **by method + argument matching**, not the total number of interactions on the entire mock.
5. Distinguish count errors from `WantedButNotInvoked`, `ArgumentsAreDifferent`, `NeverWantedButInvoked`, `NoInteractionsWanted`, and strict stubbing errors.
6. Use `ArgumentCaptor` and `mockingDetails(mock).getInvocations()` to diagnose multiple calls or wrong arguments.
7. Handle causes stemming from loops, retries, listeners, spies, shared fixtures, and premature verification in async tasks.
8. Choose verification that is **sufficient for the business contract**, avoiding switching to `atLeastOnce()` or `any()` just to make tests green.

## 2. What Is Verification Counting?

A verification statement typically looks like:

```java
verify(notificationPort, times(2))
        .send(anyString(), eq(expectedNotice));
```

Mockito searches the **invocation history** of `notificationPort` for calls satisfying two conditions:

- **Exact method** `send(String, DispatchNotice)`.
- **Arguments match the matchers**: the first parameter is a non-null `String` matching `anyString()`, and the second matches `expectedNotice` via `equals` per the `eq(...)` matcher.

Mockito then compares the **matching call count** against `times(2)`. It does not by default count all methods on the mock, nor combine calls across different mocks.

Example history:

| Actual call | Arguments | Matches `send(anyString(), eq(ready))`? |
| --- | --- | --- |
| 1 | `send("EMAIL", ready)` | Yes |
| 2 | `send("SMS", ready)` | Yes |
| 3 | `send("PUSH", otherNotice)` | No |
| 4 | `send("EMAIL", otherNotice)` | No |

In this example, `verify(port, times(2)).send(anyString(), eq(ready))` must pass, even though the history has **four** `send` calls. Conversely, `verify(port, times(1)).send(anyString(), eq(ready))` sees **two** matching calls and may report `TooManyActualInvocations`.

**Note:** `anyString()` in modern Mockito **does not match `null`**. If the SUT passes `null`, this matcher does not count that call; when you want to observe `null` as well, choose an appropriate matcher/condition and verify whether `null` is permitted by the business logic.

### Default Verification Is One Time

```java
verify(port).send("EMAIL", expectedNotice);
```

For the specified method and arguments, this statement is equivalent to:

```java
verify(port, times(1)).send("EMAIL", expectedNotice);
```

If the SUT calls that exact argument pair **twice**, the test does not automatically "accept at least once". It requires **exactly once**.

### Simplified Diagram of Count Errors

```mermaid
flowchart TD
    A["SUT runs for real, mock records invocations"] --> B["verify(mock, times(n)).method(args)"]
    B --> C["Filter calls matching method + arguments"]
    C --> D{"Match count m vs n?"}
    D -->|"m = n"| E["Verification passes"]
    D -->|"m > n"| F["Usually: TooManyActualInvocations"]
    D -->|"0 < m < n"| G["Usually: TooFewActualInvocations"]
    D -->|"m = 0, n > 0"| H["Usually: WantedButNotInvoked or related error"]
```

The classification in the diagram applies primarily to standard `times(n)`. With `never()`, `atMost(...)`, `InOrder`, or other verification modes, Mockito may use **separate exceptions**; do not force every count error into exactly these two names.

## 3. How to Read a `TooManyActualInvocations` Message

Suppose the test requires:

```java
verify(port, times(1))
        .send(anyString(), eq(ready));
```

But the SUT sent across two channels, `EMAIL` and `SMS`, with the same `ready`. Mockito's message usually conveys ideas like the following (illustrative template, not a fixed verbatim copy of any single version):

```text
notificationPort.send(
    <any string>,
    expected DispatchNotice
);
Wanted 1 time
But was 2 times

Wanted at: ...Test...:line
Actually invoked at: ...DispatchNotificationService...:line
```

**Information you must distinguish:**

- **Wanted:** the test expects one call matching the method/matchers.
- **Actual:** Mockito found two matching calls, which may originate from the same line of code inside a loop running two iterations.
- **Wanted at:** the test location where `verify(...)` was written, not necessarily where the bug is.
- **Actually invoked at:** the location in SUT or production code calling the mock; multiple invocations can point to the same source line while happening on **different iterations**.

If the contract is "send one notification for **each distinct channel**", two calls may be completely valid and **`times(1)` verification is too broad**. If the contract is "publish only a single event", two calls may be a **duplicate side effect** bug that must be fixed in the SUT.

**Do not rush to fix with `times(2)`.** First decide whether two calls are allowed by the business rules.

## 4. How to Read a `TooFewActualInvocations` Message

Suppose the test requires:

```java
verify(port, times(3))
        .send(anyString(), eq(ready));
```

Yet only two matching calls actually occurred. The message typically reports:

```text
notificationPort.send(
    <any string>,
    expected DispatchNotice
);
Wanted 3 times
But was 2 times
```

Diagnostic directions:

- **Test miscounted:** the business rule only calls for two unique channels, but the test counted three input elements including a duplicate channel.
- **SUT omitted a call:** the pipeline stopped early, filtered wrongly, had a wrong `if` condition, or a callback has not completed.
- **Matcher too narrow:** the SUT actually called the method three times, but one call had different arguments from the expectation, so only **two calls were counted**.
- **Premature verification:** the third call had not happened yet when the test checked, especially when callbacks run on a separate executor.

Do not swap `times(3)` for `atLeast(2)` before knowing whether the contract is **three mandatory calls or two is acceptable**. Changing verification without resolving the root cause can hide a missing-notification bug.

## 5. A Java 17 SUT to Observe Meaningful Invocation Counts

We will use a delivery notification example. When a shipment transitions to `READY`, the application sends a notification on **each unique channel** the customer chose. Input may repeat `EMAIL`; the SUT must deduplicate to avoid sending twice to the same channel.

**Business contract of the lesson:**

1. `shipmentId` must not be `null` or blank; the channel list must not be `null` and must not contain null/blank strings.
2. Iterate channels **in order of first appearance**, removing duplicates using `LinkedHashSet`.
3. Call `audit.recordPlan(shipmentId, uniqueChannelCount)` exactly once after input is validated.
4. Call `port.send(channel, notice)` **once per unique channel**, with `DispatchNotice(shipmentId, "READY")`.
5. If there are no channels, still record the plan with count 0, but do not call `send`.
6. If one send throws a synchronous error, the test verifies prior calls; subsequent channels are not sent in this synchronous implementation.
7. The returned `DispatchSummary` reports the number of unique channels planned, **without asserting that real-world external delivery succeeded**.

### Interfaces and SUT

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

record DispatchNotice(String shipmentId, String state) {}

record DispatchSummary(String shipmentId, int uniqueChannels) {}

interface NotificationPort {
    void send(String channel, DispatchNotice notice);
}

interface DispatchAudit {
    void recordPlan(String shipmentId, int uniqueChannelCount);
}

final class DispatchNotificationService {
    private final NotificationPort port;
    private final DispatchAudit audit;

    DispatchNotificationService(
            NotificationPort port, DispatchAudit audit) {
        this.port = port;
        this.audit = audit;
    }

    DispatchSummary announceReady(
            String shipmentId, List<String> requestedChannels) {
        if (shipmentId == null || shipmentId.isBlank()
                || requestedChannels == null) {
            throw new IllegalArgumentException("Invalid dispatch request");
        }

        Set<String> unique = new LinkedHashSet<>();
        for (String channel : requestedChannels) {
            if (channel == null || channel.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid notification channel");
            }
            unique.add(channel);
        }

        audit.recordPlan(shipmentId, unique.size());

        DispatchNotice notice =
                new DispatchNotice(shipmentId, "READY");

        for (String channel : unique) {
            port.send(channel, notice);
        }

        return new DispatchSummary(shipmentId, unique.size());
    }
}
```

**Real objects in the test:** `DispatchNotificationService`, `DispatchNotice`, `DispatchSummary`, and `List`. **Mocks:** `NotificationPort` replaces the external sending channel and `DispatchAudit` replaces the business logging point. The records have value-based `equals`, so matcher `eq(new DispatchNotice(...))` matches by content.

**Limitation:** `port.send(...)` returns `void`; calling a mock does not prove email/SMS or a message broker actually received the notification. Unit tests only verify channel-selection logic and calls at the right boundary; adapter/integration tests are needed when real delivery is the goal.

## 6. Complete Test Class with `MockitoExtension`

The following class has tests that **pass when the SUT obeys the contract**. This is an important baseline: you must know the right behavior before intentionally creating failing verifications to study error messages.

```java
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class DispatchNotificationServiceTest {
    @Mock NotificationPort port;
    @Mock DispatchAudit audit;

    @Captor ArgumentCaptor<String> channelCaptor;
    @Captor ArgumentCaptor<DispatchNotice> noticeCaptor;

    private DispatchNotificationService sut;

    @BeforeEach
    void setUp() {
        sut = new DispatchNotificationService(port, audit);
    }

    @Test
    void sendsOnceToEachDistinctChannel() {
        // Arrange: three input elements but only two distinct channels.
        DispatchNotice expected = new DispatchNotice("PK-101", "READY");

        // Act
        DispatchSummary actual = sut.announceReady(
                "PK-101", List.of("EMAIL", "SMS", "EMAIL"));

        // Assert business result.
        assertEquals(new DispatchSummary("PK-101", 2), actual);

        // Verify exact contract interactions.
        verify(audit).recordPlan("PK-101", 2);
        verify(port).send("EMAIL", expected);
        verify(port).send("SMS", expected);

        // Two calls match the general pattern:
        verify(port, times(2))
                .send(anyString(), eq(expected));
    }

    @Test
    void emptyChannelListRecordsPlanButSendsNothing() {
        DispatchSummary actual =
                sut.announceReady("PK-102", List.of());

        assertEquals(new DispatchSummary("PK-102", 0), actual);
        verify(audit).recordPlan("PK-102", 0);
        verifyNoInteractions(port);
    }

    @Test
    void invalidInputStopsBeforeAnyCollaborator() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.announceReady(
                        "PK-103", List.of("EMAIL", " ")));

        verifyNoInteractions(audit, port);
    }

    @Test
    void sendingFailureStopsLaterChannels() {
        DispatchNotice expected = new DispatchNotice("PK-104", "READY");

        // send(...) returns void: use doThrow, not when(...).
        doThrow(new IllegalStateException("SMS adapter failed"))
                .when(port).send("SMS", expected);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.announceReady(
                        "PK-104", List.of("EMAIL", "SMS", "PUSH")));

        assertEquals("SMS adapter failed", error.getMessage());
        verify(audit).recordPlan("PK-104", 3);

        // An invocation is still recorded even when the mock throws.
        verify(port).send("EMAIL", expected);
        verify(port).send("SMS", expected);
        verify(port, never())
                .send(eq("PUSH"), any(DispatchNotice.class));
    }

    @Test
    void capturesAllChannelsAndNoticesWhenDiagnosingBatch() {
        DispatchNotice expected = new DispatchNotice("PK-105", "READY");

        sut.announceReady(
                "PK-105", List.of("EMAIL", "SMS"));

        verify(port, times(2))
                .send(channelCaptor.capture(), noticeCaptor.capture());

        assertEquals(
                List.of("EMAIL", "SMS"),
                channelCaptor.getAllValues());
        assertEquals(
                List.of(expected, expected),
                noticeCaptor.getAllValues());
    }
}
```

**Five test cases protect five distinct meanings:**

- **Exactly two channels:** duplicate input must not generate duplicate notifications.
- **Empty list:** nothing is sent when there are no channels, yet the plan is still recorded.
- **Invalid input:** no collaborator is called.
- **Synchronous send failure:** later channels are not sent; the call that threw the exception is still recorded.
- **Batch diagnostics:** captors reveal the exact values passed across the boundary.

The `sendsOnceToEachDistinctChannel` test verifies both per channel and the total count **to illustrate two comparison styles**. In regular production tests, you can keep only the assertions genuinely needed, avoiding repeating verification of the same contract if it does not increase bug-catching power.

## 7. Reproducing `TooManyActualInvocations` in a Controlled Way

Run the SUT with two distinct channels:

```java
DispatchNotice expected = new DispatchNotice("PK-201", "READY");

sut.announceReady("PK-201", List.of("EMAIL", "SMS"));

// COUNTEREXAMPLE: wrong verification, because the matcher matches both EMAIL and SMS.
verify(port, times(1)).send(anyString(), eq(expected));
```

This is a **snippet meant to fail deliberately**, not an assertion to keep in the suite. `anyString()` accepts both `EMAIL` and `SMS`, so Mockito finds two invocations when the test expects one. With normal `times(1)`, the result is `TooManyActualInvocations`.

If the contract only requires each channel to be called once, fix the verification to express the **true intent**:

```java
verify(port).send("EMAIL", expected);
verify(port).send("SMS", expected);
```

If the contract genuinely cares that there are exactly two send calls with that notice:

```java
verify(port, times(2)).send(anyString(), eq(expected));
```

**Do not switch to `atLeastOnce()` just because the test is red.** That expression lets three, four, or dozens of duplicate calls pass, losing the ability to detect duplicate notifications.

### When `TooMany` Is a Real Bug

Suppose a bad refactor removed deduplication and called:

```java
// COUNTEREXAMPLE: this is a broken implementation against the deduplication contract.
for (String channel : requestedChannels) {
    port.send(channel, notice);
}
```

With input `List.of("EMAIL", "SMS", "EMAIL")`, the SUT calls `EMAIL` **twice**. The right test must catch it via:

```java
verify(port, times(1)).send("EMAIL", expected);
```

If you see `TooManyActualInvocations` then, **do not change the test to `times(2)`**. Restore the deduplication step / proper business logic, or design idempotency at the required boundary.

Note: a single call site inside a loop can produce multiple invocations. The stack trace will typically point to **one source line**, not necessarily two different call sites.

## 8. Reproducing `TooFewActualInvocations` and Identifying Missing Calls

With the SUT sending correctly to two channels:

```java
DispatchNotice expected = new DispatchNotice("PK-202", "READY");
sut.announceReady("PK-202", List.of("EMAIL", "SMS"));

// COUNTEREXAMPLE: test expects 3 items even though only 2 channels exist.
verify(port, times(3)).send(anyString(), eq(expected));
```

Mockito sees only **two** matching calls, so verification may throw `TooFewActualInvocations`. In this case, **the test is wrong**: the contract requires once per *unique* channel, not the number of raw input items before deduplication.

Fix:

```java
verify(port, times(2)).send(anyString(), eq(expected));
```

However, there are cases where `TooFewActualInvocations` reflects a real bug:

- A channel that should be sent was mistakenly dropped by a filter.
- An early `return` caused the loop to run only once.
- A retry is required twice, yet the SUT only made one attempt.
- A callback was still pending when the test verified.
- One invocation had wrong arguments and thus did not match the pattern the test checked.

**Be careful with retries:** not every operation should be retried. If the requirement is "try at most three times", `times(3)` can be **wrong** when the first attempt already succeeds. The contract "at most three times" differs completely from "must be called exactly three times".

## 9. Not Every Count Error Has the Same Exception Type

When troubleshooting, do not look only for the names `TooManyActualInvocations`/`TooFewActualInvocations`. Mockito has multiple error types depending on verification mode and degree of match:

| Situation | Example | Common message/exception type |
| --- | --- | --- |
| Expected once, saw two matching calls | `verify(mock).call(x)`, actual 2 | `TooManyActualInvocations` |
| Expected three times, saw two matching calls | `times(3)`, actual 2 | `TooFewActualInvocations` |
| Expected once, zero matching calls | `verify(mock).call(x)`, actual 0 | `WantedButNotInvoked` or another argument-related error |
| Same method called, different argument | Wanted `call("A")`, actual `call("B")` | May be `ArgumentsAreDifferent` or wanted-but-not-invoked, depending on context |
| Expected never called, but was called | `verify(mock, never()).call(x)` | `NeverWantedButInvoked` |
| Forbade all interactions, mock was called | `verifyNoInteractions(mock)` | `NoInteractionsWanted` |
| Forbade unverified interactions, calls remain | `verifyNoMoreInteractions(mock)` | `NoInteractionsWanted` |
| Using `atMost(...)` or `InOrder` | Exceeded limit or wrong order | May use the verification mode's own exception type |
| Unused stub under strict stubbing | `when(mock.call()).thenReturn(...)` unused by SUT | `UnnecessaryStubbingException` — **not** a verify count error |
| Stub argument mismatch under strict stubbing | Stub `call("A")`, SUT calls `call("B")` | May involve `PotentialStubbingProblem`, depending on setup |

This is a **practical diagnostic table**, not a guarantee of identical exception names across all Mockito versions or verification modes. Prioritize **Wanted/Actual**, arguments, stack trace, and the verification kind the test actually wrote.

### Zero Calls Differs from Too Few Calls

Suppose:

```java
verify(port, times(2))
        .send("PUSH", expected);
```

If `send("PUSH", expected)` was never called, Mockito may report `WantedButNotInvoked`/mismatch. If **one** `send("PUSH", expected)` call already occurred, that is the classic `TooFewActualInvocations` case for `times(2)`.

This avoids inferring that "whenever wanted exceeds actual, the exception must be `TooFewActualInvocations`".

## 10. Matchers Determine Which Invocations Are Counted

Given the same history `send("EMAIL", ready)` and `send("SMS", ready)`, the following verifications produce different outcomes:

| Verification | Match count | Result if expecting once |
| --- | ---: | --- |
| `send("EMAIL", ready)` | 1 | Pass |
| `send("SMS", ready)` | 1 | Pass |
| `send(anyString(), eq(ready))` | 2 | TooMany if using default `times(1)` |
| `send(eq("PUSH"), eq(ready))` | 0 | Missing matching call |
| `send(anyString(), eq(otherNotice))` | 0 | Missing matching call, not 2 |
| `send(anyString(), any(DispatchNotice.class))` | 2 | TooMany if expecting once |

A dangerous mistake is switching a matcher to `any()` after encountering `TooFew`. If the event or argument is wrong, widening the matcher can turn a **data-passing bug** into a counted call, making the test green while the contract remains broken.

### When Using One Matcher, Use Matchers for the Whole Call

In Mockito, when a method invocation uses a matcher for one parameter, the remaining parameters must also be expressed as matchers:

```java
// Correct: both are matchers.
verify(port, times(2))
        .send(anyString(), eq(expected));

// Correct: no matchers needed.
verify(port).send("EMAIL", expected);

// Violates matcher rules if mixed like this:
// verify(port).send("EMAIL", any(DispatchNotice.class));
```

The invalid case can even cause `InvalidUseOfMatchersException`, which is a **matcher configuration error** and should not be treated as `TooFewActualInvocations`. Calling `eq(...)` here is not to make "Mockito see better", but to obey how matchers are registered and preserve the argument comparison contract.

### DTO Equality Affects Match Count

`DispatchNotice` in the example is a Java `record`, which has value-based `equals`. If you use a DTO class that does not override `equals` and instantiate `new Notice(...)` inside `verify`, the expected object might **not equal** the object the SUT just created even if their fields look identical.

In that case, the test may report missing matching calls or differing arguments, not that the SUT failed to call the method. Options:

- Use a record/value object with domain-appropriate equality.
- Use `ArgumentCaptor` to inspect individual fields.
- Use `argThat(...)` with a small predicate reflecting the contract.
- Do not add broad `any()` just to bypass a missing `equals`.

## 11. `ArgumentCaptor` Helps Reveal All Calls Instead of Guessing

When suspecting the SUT sent duplicates or skipped a channel, capture **all arguments actually passed to the mock**:

```java
ArgumentCaptor<String> channels =
        ArgumentCaptor.forClass(String.class);
ArgumentCaptor<DispatchNotice> notices =
        ArgumentCaptor.forClass(DispatchNotice.class);

// After the SUT runs and the contract expects exactly two calls:
verify(port, times(2))
        .send(channels.capture(), notices.capture());

assertEquals(List.of("EMAIL", "SMS"), channels.getAllValues());

DispatchNotice expected = new DispatchNotice("PK-301", "READY");
assertEquals(
        List.of(expected, expected),
        notices.getAllValues());
```

This is a **snippet inside a test** that already ran `sut.announceReady("PK-301", List.of("EMAIL", "SMS"))` and has the required imports. `captor.getAllValues()` returns the list of captured values; `getValue()` only returns the most recently captured argument.

**Sequence to follow:** run SUT → verify the matching invocation count → read the captor. Do not expect `captor.getValue()` to give useful info when `verify(...)` already failed due to a wrong match count. When the count is **unknown**, another diagnostic method in the next section can inspect history without assuming `times(n)` beforehand.

### Does a Captor Automatically Snapshot Mutable Objects?

No. If the SUT sends the same mutable object twice and mutates it in between, the captor may hold two **references to the same object**. When read at the end of the test, both may show the final state. To know the snapshot **at call time**, use immutable DTOs or a test fake/`Answer` that copies fields upon receiving the call.

Do not confuse `ArgumentCaptor` with `ArgumentMatcher`: a captor is for **observing actual arguments**, while a matcher is for **selecting matching invocations**. A verification using a captor with the wrong count is still a wrong verification.

## 12. Reading Invocation History with `mockingDetails` When Diagnosing

When you do not yet know how many times the SUT called the mock or with what arguments, you can inspect the mock's history as diagnostic data:

```java
import static org.mockito.Mockito.mockingDetails;

// TEMPORARY FOR DIAGNOSTICS ONLY, not a stable assertion.
mockingDetails(port)
        .getInvocations()
        .forEach(invocation -> System.out.println(
                invocation.getMethod().getName()
                + " args=" + java.util.Arrays.toString(
                        invocation.getArguments())
                + " at=" + invocation.getLocation()));
```

The output can show:

- Whether `send` was called two or three times.
- Which call had channel `EMAIL`, `SMS`, `PUSH`, or null.
- Which `DispatchNotice` field differed from the expectation.
- Whether the same line of code inside a loop produced multiple invocations.

**Do not turn diagnostic logs into default business-verification APIs.** Once you identify the cause, rewrite the assertion to clearly express the contract with `verify`, `ArgumentCaptor`, or state assertions. `mockingDetails` is useful during analysis, but asserting over raw full history easily couples tests to implementation structure if overused.

### Avoid Confusing Stubbing History with Invocation History

`when(port.someMethod(...)).thenReturn(...)` on a Mockito mock is **stubbing setup**, not a sign that the application performed a business interaction as in Act. Calls **made by the SUT during execution** are what we need to verify.

With a **spy** or real object, the `when(spy.realMethod())` syntax itself can execute the real method during Arrange, causing side effects or generating extra calls on collaborators. With spies, when you need to avoid running the real method while stubbing, prefer `doReturn(value).when(spy).method()` in appropriate situations. Do not attribute interactions generated during setup to a call made by the SUT.

## 13. An Ordered Diagnostic Checklist, Without Guesswork

When receiving `TooManyActualInvocations` or `TooFewActualInvocations`, follow this sequence:

1. **Read Wanted/Actual:** the test expects `n` times; Mockito saw `m` matching calls. Do not look only at the exception title.
2. **Read method and matchers:** is `anyString()` aggregating multiple channels? Is `eq(expected)` excluding DTOs with different values?
3. **Determine the contract:** should it send once per channel, once for the whole batch, or at most once for payment?
4. **Trace the SUT's path:** loops, `if` branches, retries, exception handling, listener callbacks, or lifecycle hooks.
5. **Read stack trace/locations:** if the same line appears multiple times, find why the loop or callback executed repeatedly.
6. **Check timing:** if async, did you await the final future/stage before verifying?
7. **Check fixture:** is there a shared mock, repeated test runs, `@BeforeEach` emitting events, or spy setup invoking real methods?
8. **Cross-check with captor or `mockingDetails`:** record actual method, arguments, count, and order.
9. **Fix the right layer:** if the SUT duplicates/omits, fix the SUT; if the test miscounts or has too broad a matcher, fix the assertion.
10. **Re-run the isolated test then the related group:** ensure you did not merely mask the symptom with a weaker matcher or verification mode.

```mermaid
flowchart TD
    E["Mockito reports wrong call count"] --> W["Read wanted / actual / matcher"]
    W --> K{"How many times does the contract need?"}
    K -->|"Test expected wrong count"| T["Fix verification per business rules"]
    K -->|"SUT executed wrongly"| S["Fix loop / branch / retry / dedup"]
    K -->|"Unclear"| I["Inspect invocation args and locations"]
    I --> C{"Async / shared fixture involved?"}
    C -->|"Yes"| A["Synchronize completion / isolate mocks"]
    C -->|"No"| S
    T --> R["Re-run and check results"]
    S --> R
    A --> R
```

## 14. TooMany from Loops, Retries, and Duplicate Callbacks

Three common causes of **extra** calls often look similar on the surface but require different fixes.

### 14.1. Loop Processing Duplicate Data

For instance, input `["EMAIL", "SMS", "EMAIL"]` when production skipped deduplication. `verify(port).send("EMAIL", notice)` will see two `EMAIL` calls. If the contract forbids duplicates, fix the deduplication logic.

**Do not change `times(1)` to `times(2)`** because that accepts the very bug that needs to be caught.

### 14.2. Legitimate Retry

A sending gateway may be permitted to retry after a transient failure:

```java
// Pseudocode illustrating retry requirement:
attemptSend();
if (transientFailure) {
    attemptSend();
}
```

If the test expects one **attempt** while the contract allows two attempts, `TooMany` may reflect a wrong expectation. However, distinguish:

- **Adapter call count**: may exceed one due to retries.
- **Successful side effect count**: may require idempotency guarantees.
- **Final events processed downstream**: cannot be proven using the producer's mock.

Especially with **payment gateways**, do not relax verification before establishing the idempotency key and the consequences when the first request succeeded yet the response timed out.

### 14.3. Callback/Listener Registered Twice

A listener registered on every startup or a callback attached twice can fire two events for one completion. If `verify(...times(1))` reports two interactions, check:

- Are there two registrations of the same listener?
- Was `thenApply(...)` or `whenComplete(...)` code attached twice?
- Was the same message redelivered by a consumer while the handler is not idempotent?
- Are two service instances subscribed to the same source and calling a shared mock?

Do not guess the cause from `TooManyActualInvocations` alone. Use stack traces, correlation IDs, and tests at real boundaries to pinpoint duplications.

## 15. TooFew from Early Returns, Filters, and Async Timing

**Missing** calls can stem from logic or from how the test itself is written.

### 15.1. SUT Exits Early Due to an Exception

If the loop sends `EMAIL → SMS → PUSH` and `send("SMS")` throws a synchronous exception, `PUSH` will not be called. A test with `verify(port, times(3)).send(...)` may report only two seen. Under a "stop when adapter fails" contract, the test should assert the exception, the two executed calls, and `never()` for `PUSH` — **not demand three calls**.

If the new contract is "attempt all channels even if one fails", production must change its error-handling strategy rather than simply tweaking `verify`.

### 15.2. Faulty Filtering Logic

An incorrect `if (channel.startsWith("E"))` condition might drop `SMS`. Then a test expecting both valid channels detects a missing interaction. A captor helps identify exactly which channel was not sent.

### 15.3. Verifying Before a Future Completes

Suppose the SUT returns `CompletableFuture<Void>`, while the notification-sending callback runs later:

```java
// ILLUSTRATIVE SNIPPET for a different asynchronous API:
CompletableFuture<Void> done = asyncSut.announceReadyAsync(...);

// Do not verify immediately if the callback is still running:
// verify(port, times(2)).send(anyString(), any(DispatchNotice.class));

// Await the stage representing business completion with a sensible bound
// or control the executor/future in the unit test, then verify.
done.join();
verify(port, times(2))
        .send(anyString(), any(DispatchNotice.class));
```

This snippet **does not belong to the synchronous `DispatchNotificationService` in section 5**, but illustrates an alternative API version with a completion stage. In a test that risks never completing, `join()` can wait forever; use a test-controlled future or `get(timeout, unit)` to bound waiting. Make sure `done` truly represents **all calls to be verified**, not merely scheduling the work.

**Avoid `Thread.sleep(...)`**: sleep does not know which business condition has finished and makes tests flaky on CI.

### 15.4. `verify(timeout(...))` Does Not Fix Every Race

Mockito provides `timeout(...)` to wait for interactions within a bound. For example, `verify(port, timeout(500).times(2)).send(...)` can be convenient when no better completion signal exists. Yet this is a wall-clock mechanism; it does not guarantee the listener has finished, does not assert **no third call occurs after verification passes**, and cannot replace a controllable future/scheduler.

If the system must prove **exactly one** notification after a workflow finishes, it is better to wait for the workflow to reach its terminal state and then verify against that stable state.

## 16. `atLeast`, `atMost`, `never`, and `verifyNoMoreInteractions`: Use with Accurate Meaning

Verification modes are not arbitrarily interchangeable:

| Mockito statement | Meaning | Appropriate when |
| --- | --- | --- |
| `verify(mock).call()` | Exactly 1 matching call | A single business side effect. |
| `verify(mock, times(2)).call()` | Exactly 2 matching calls | Contract has 2 actions / 2 channels. |
| `verify(mock, atLeastOnce()).call()` | At least 1 matching call | Only presence matters; extra calls are genuinely allowed. |
| `verify(mock, atLeast(2)).call()` | At least 2 matching calls | Contract allows more than 2 calls. |
| `verify(mock, atMost(2)).call()` | At most 2 matching calls | Zero calls may happen and up to 2 are allowed. |
| `verify(mock, never()).call()` | Zero matching calls | Specific side effect is forbidden in this branch. |
| `verifyNoInteractions(mock)` | Zero interactions of any kind | Collaborator must not be called on any method. |
| `verifyNoMoreInteractions(mock)` | No unverified invocations remain | Only when **forbidding all additional interactions** is truly the contract. |

**Important distinction:** `atMost(2)` permits **0**, **1**, and **2** calls. It does not prove "must be called twice". `atLeastOnce()` permits duplicate sending. `never()` forbids a matching call, whereas to forbid any interaction on the mock at all, `verifyNoInteractions(...)` has broader meaning.

Do not fix `TooManyActualInvocations` with `atLeastOnce()` or fix `TooFewActualInvocations` with `atMost(n)` unless the **contract itself** permits that flexibility.

### `verifyNoMoreInteractions` Is Not a Default Guard

For example:

```java
verify(port).send("EMAIL", expected);
verifyNoMoreInteractions(port);
```

The second statement will fail if an unverified `send("SMS", expected)` call occurred. This is **useful** when the contract is "only the EMAIL channel is allowed". But if the test only needs to prove EMAIL was sent properly, forbidding any other method call can break the test during valid refactoring.

Only add broad negative verification when **no extra calls** is an actual business rule to protect.

## 17. Distinguishing Verification Counts from Strict Stubbing

Many developers hit a red test when using `@ExtendWith(MockitoExtension.class)` and think every error relates to `times(n)`. These are two different error families:

- **Verification mismatch:** occurs when the test writes `verify(mock, times(n))` and the invocation history does not match. Examples: `TooManyActualInvocations` / `TooFewActualInvocations`.
- **Strict stubbing issue:** occurs when a stub is configured but unused, or an invocation conflicts with a stub under strictness rules. Examples: `UnnecessaryStubbingException` or `PotentialStubbingProblem`.

Example of an extra stub:

```java
// In a validation test, the SUT never calls gateway:
when(gateway.fetchPrice("SKU-BAG")).thenReturn(150_000L);

// With MockitoExtension strict stubbing, the test may report
// UnnecessaryStubbingException, even though you never called verify(times(n)).
```

This is an **illustrative snippet** with another `gateway` collaborator, not part of the SUT in section 5. The fix is **not to stub what the test does not need**, rather than using `verify(mock, times(0))` to "fix strictness".

Keep stubbing close to each use case and avoid applying `lenient()` across the whole suite just to silence helpful warnings. A leftover stub might indicate the test took a different branch than expected, yet it is not the same phenomenon as a TooFew verification failure.

## 18. Spies, Real Methods, and Surprising Interaction History

A `spy` normally runs real methods unless stubbed. That makes interaction history less predictable than on a pure mock:

```java
import static org.mockito.Mockito.spy;

// Conceptual example: a real object might call internal helpers.
AuditAccumulator spyAccumulator = spy(new AuditAccumulator());

// If when(spyAccumulator.someMethod()) invokes the real method during Arrange,
// it can produce side effects before the SUT even runs.
```

This is an **illustrative snippet, not a standalone compilable test class**, as `AuditAccumulator` is a symbolic type name. Key point: `when(spy.method())` can run the real method during stubbing itself. When you want to avoid that behavior, you can use `doReturn(...).when(spy).method(...)` per contract.

If you encounter `TooManyActualInvocations` in a test with a spy, check:

- Did the interaction happen during Arrange/stubbing?
- Did a real method call another method on the same spy?
- Was the SUT called twice in one test?
- Did `@BeforeEach` setup use the real object and leave history?

Do not reset the spy before verifying just because of that: resetting can hide the very wrong call. **Prefer mocking collaborators at I/O boundaries** and running the real SUT's logic.

## 19. `reset`, `clearInvocations`, and Shared Fixtures

Mockito provides:

```java
clearInvocations(port); // clears call history, keeps stubbing
reset(port);            // clears both stubbing and call history
```

These are **illustrative syntax**, requiring appropriate imports. Both can cause a later verification to see **fewer invocations than before**. If you call them inside a test before asserting, `TooFewActualInvocations` or "no interactions" verifications may no longer reflect real behavior from the start of the scenario.

Better practices:

- Create fresh mocks for **each test method** via `MockitoExtension`.
- Configure stubbing tailored to the current use case; do not share mocks across different tests.
- When a test has multiple phases, describe clear observation points instead of "wiping history to make tests green".
- Do not reset/clear a mock while asynchronous callbacks might still be calling it.

If a test passes in isolation but fails when running the whole suite, check shared static mocks, context/cache, globally registered listeners, or leftover data from prior runs **before** bumping the expected count.

## 20. Diagnosing When the Same Method Has Multiple Overloads or Arguments

An overloaded method can cause a test to verify a **different method signature** than the production call:

```java
interface EventBridge {
    void publish(String topic, DispatchNotice notice);
    void publish(DispatchNotice notice);
}
```

The call:

```java
bridge.publish(expectedNotice);
```

is not counted toward the verification:

```java
verify(bridge).publish("dispatch-ready", expectedNotice);
```

Even though both share the name `publish`, these are **two distinct method signatures**. Do not look only at the method name in logs; check the exact overload, argument types, and matchers.

Similarly, channel `"EMAIL"` and `"email"` will not be equal without a normalization step. If the business rule specifies case-insensitivity, there should be a normalization rule in the SUT or a matcher reflecting the exact contract, rather than using `anyString()` indiscriminately.

### Varargs and Collections Also Affect Matching

If a port accepts `List<String> channels` in **one** call rather than one call per channel, a test expecting `times(2)` has the wrong scope:

```java
interface BatchNotifier {
    void sendBatch(List<String> channels, DispatchNotice notice);
}
```

Under contract `sendBatch(List.of("EMAIL", "SMS"), notice)`, there is **one** invocation containing **two** elements. Mockito counts **method call** invocations, not elements inside a collection. Clearly separate "number of requests" from "number of items in a request".

## 21. An Example Checking Mockito Errors Directly to Learn, Not for Business Tests

In a lesson or workshop, it is sometimes helpful to see both exception types directly on a mock. The snippet below uses Mockito standalone without calling an SUT, and is **solely for learning the verification mechanism**:

```java
import org.junit.jupiter.api.Test;
import org.mockito.exceptions.verification.TooFewActualInvocations;
import org.mockito.exceptions.verification.TooManyActualInvocations;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

class MockitoCountDiagnosticDemo {
    @Test
    void demonstratesBothMismatchTypes() {
        NotificationPort port = mock(NotificationPort.class);
        DispatchNotice notice = new DispatchNotice("PK-DEMO", "READY");

        port.send("EMAIL", notice);
        port.send("SMS", notice);

        assertThrows(TooManyActualInvocations.class,
                () -> verify(port, times(1))
                        .send(anyString(), eq(notice)));

        assertThrows(TooFewActualInvocations.class,
                () -> verify(port, times(3))
                        .send(anyString(), eq(notice)));
    }
}
```

**Do not copy this test as a product acceptance criterion.** It only demonstrates which error types Mockito throws when history has two matching calls while the test requests one or three. In real unit tests, the goal is to test the **real SUT** and business contract, not to test Mockito itself.

One extra note: when learning or fixing legacy code, specific exception names can vary by **verification mode and library version**. Do not write business tests that depend on Mockito throwing a specific verification exception subclass when you only need to assert the SUT's behavior.

## 22. Practical Scenario: Counting Retries Without Masking Duplicate Payments

Suppose `PaymentGateway.authorize(...)` can be retried on timeout. Three rules must be separated:

1. **How many attempts are allowed?** For example, up to three attempts.
2. **Under what circumstances to retry?** Only errors considered transient, never retry confirmed business rejections.
3. **Can the final side effect be duplicated?** Requires an idempotency key and the real gateway's contract.

If a test states:

```java
verify(paymentGateway, times(1)).authorize(...);
```

but the implementation is allowed to try twice after a timeout, `TooManyActualInvocations` may be due to the test pinning the wrong attempt count. However, changing to:

```java
verify(paymentGateway, atLeastOnce()).authorize(...);
```

could let an infinite retry loop or duplicate charge slip through. The right choice is to express the **retry policy** with separate tests for success-first-attempt, transient-then-success, permanent-failure, retry-limit, and idempotency when needed; keep mocks at the orchestration layer and add integration/contract tests for the real payment adapter.

The lines above are **illustrative syntax**, not standalone compilable code because `paymentGateway`/the `authorize` overload depend on the project. Do not turn `...` into real code; in implemented tests, replace it with concrete arguments/verifications.

## 23. Comparison Table of Right Fixes vs. Dangerous Fixes

| When seeing an error | Fix worth considering | Fix that easily hides bugs |
| --- | --- | --- |
| TooMany when input has duplicate channels | Deduplicate input if the contract requires once per channel. | Change `times(1)` to `times(2)` for the duplicated channel. |
| TooMany because `anyString()` matched two channels | Verify `"EMAIL"` and `"SMS"` separately, or `times(2)` per contract. | Use `atLeastOnce()` without controlling count. |
| TooFew because test counted raw list instead of unique list | Fix expectation from 3 to 2 per contract. | Add dummy calls to the SUT to reach 3. |
| TooFew because callback has not run yet | Await final future/stage or use a manual executor, then verify. | Arbitrarily increase `Thread.sleep` duration. |
| TooFew due to wrong argument | Fix SUT mapping or exact data expectation. | Change all arguments to `any()`. |
| Unexpected extra call due to shared mock | Isolate mocks per test, finish workers before cleanup. | Call `reset` right before verify. |
| TooMany due to broken retry | Fix stop condition / retry policy per business rules. | Allow unbounded calls via `atLeastOnce()`. |
| TooFew because exception branch exits early | Determine "fail fast" vs "best effort" contract, test the right branch. | Just raise/lower `times(n)` without checking the exception. |
| Confusing strict stubbing error with count verification | Remove unused stub, check setup properly. | Enable `lenient()` for the entire test suite. |

There is no rule to "always fix SUT" or "always fix test". You must compare against **business intent** and actual evidence first.

## 24. A Practical Workflow for Debugging on CI

When a Mockito test fails in CI with `TooManyActualInvocations` or `TooFewActualInvocations`:

1. Capture the **test name, wanted/actual message, source locations**, and input data branch.
2. Run the test in isolation to see if there is test-order dependence or a shared fixture.
3. Read `verify(...)`: method signature, matchers, `times(n)`, whether `never`/`atLeast` is used.
4. Retrieve the actual call list from the stack trace or `mockingDetails(...)` if needed.
5. Distinguish calls made by **Arrange**, **SUT Act**, **async callbacks**, or another test.
6. Check the business rule: **per item, per unique key, per batch, per retry attempt, or per transaction?**
7. Inspect SUT code paths: loops, dedup, mapping, early returns, exceptions, retries, or subscriptions.
8. If async, await bounded completion and verify only after the observed state has stabilized.
9. Fix the broken layer and add assertions for key outputs/side effects; do not just relax matchers.
10. Re-run the single test and related tests; check for regressions with duplicate, empty, and adapter-error inputs.

**Input data is key.** Testing with two distinct channels may not catch a duplicate bug; testing with `["EMAIL", "SMS", "EMAIL"]` catches the SUT forgetting the deduplication rule. Similarly, only testing immediate retry success fails to expose an infinite retry loop in the timeout branch.

## 25. Self-Check Exercises

**Exercise 1.** The SUT calls `port.send("EMAIL", ready)` twice. The test writes `verify(port).send("EMAIL", ready)`. What is the typical error?

**Answer:** `TooManyActualInvocations`, because `verify(mock)` defaults to requiring exactly one matching call, whereas two occurred.

**Exercise 2.** The SUT calls `port.send("EMAIL", ready)` and `port.send("SMS", ready)`. The test writes `verify(port, times(3)).send(anyString(), eq(ready))`. What is the issue?

**Answer:** Only two matching calls occurred, so it may throw `TooFewActualInvocations`; check whether the contract truly requires three channels.

**Exercise 3.** The history has the two different channel calls above. Why does `verify(port).send("EMAIL", ready)` still pass?

**Answer:** Mockito counts invocations matching **both the method and the arguments**, not every `send` call on the mock. Only one `EMAIL` call matches.

**Exercise 4.** There is one `send("SMS", ready)` call, yet the test expects `send("PUSH", ready)` once. Must this necessarily be `TooFewActualInvocations`?

**Answer:** No. No invocation matches the `"PUSH"` argument; Mockito may report `WantedButNotInvoked` or `ArgumentsAreDifferent` depending on context.

**Exercise 5.** You get `TooManyActualInvocations` for channel `EMAIL` when the input list has two `EMAIL` entries, while business rules require once per channel. What should be fixed?

**Answer:** Fix deduplication in the SUT or idempotency at the right boundary. Do not change `times(1)` to `times(2)` to mask duplicates.

**Exercise 6.** Why shouldn't you change `times(1)` to `atLeastOnce()` for a payment-charging operation?

**Answer:** Because it permits multiple calls and can let duplicate charges slip through; you must review retry policy, idempotency, and the business contract.

**Exercise 7.** A method takes `List.of("EMAIL", "SMS")` in **one** `sendBatch(...)` call. How many invocations does Mockito count?

**Answer:** **One** `sendBatch` call, not two, because elements inside a collection are not counted as separate invocations.

**Exercise 8.** Using `verify(port, times(2)).send(captor.capture(), noticeCaptor.capture())`, what should you read to inspect both calls?

**Answer:** `captor.getAllValues()` and `noticeCaptor.getAllValues()` after verification passes; `getValue()` only returns the last one.

**Exercise 9.** The SUT uses `CompletableFuture` and a notification-sending callback. Why can verifying right after calling the method report TooFew?

**Answer:** The expected call may not have happened yet because the callback has not executed. Await future/stage completion or control the executor before verifying.

**Exercise 10.** A test fails with `UnnecessaryStubbingException`, even without `verify(times(n))`. Is this `TooFewActualInvocations`?

**Answer:** No. That is strict stubbing reporting an unused stub; inspect the test's setup/stubbing.

**Exercise 11.** Why is `clearInvocations(port)` before `verifyNoInteractions(port)` dangerous?

**Answer:** It erases history, allowing verification to pass even though the collaborator was already called earlier. Verify on a fresh mock instead of wiping traces to turn tests green.

**Exercise 12.** A test executes `verify(port, times(2)).send(anyString(), eq(ready))` and passes. Has it proven that specifically `EMAIL` and `SMS` were sent?

**Answer:** Not yet. It only proves there were two calls matching a non-null string and `ready`; both could be `EMAIL`. If two specific channels are the contract, verify each channel or capture the list.

**Exercise 13.** With `verify(port, never()).send("EMAIL", ready)` when the SUT called it once, must the exception be `TooManyActualInvocations`?

**Answer:** No. Mockito typically uses `NeverWantedButInvoked` for `never()` mode.

**Exercise 14.** When is `verifyNoMoreInteractions(port)` appropriate?

**Answer:** When **having no calls beyond those already verified** is a genuine requirement; it is not a default step to make tests "stricter".

**Exercise 15.** A test passes alone yet fails in the suite with TooMany. What should be checked before increasing `times(n)`?

**Answer:** Shared mocks/fixtures, doubly registered listeners, async worker cleanup, setup code, and shared state; expected counts must not depend on test execution order.

## Key Takeaways

**`TooManyActualInvocations` and `TooFewActualInvocations` signal a mismatch between the number of calls *matching verification* and the count requested by the test.** To diagnose accurately, inspect `Wanted/Actual`, method signature, matchers, source locations, and the business contract. With `verify(mock)` defaulting to **once**, `times(n)` counts invocations matching both method and arguments, not every interaction or every item inside a payload. When you need visibility into calls, use `ArgumentCaptor.getAllValues()` or `mockingDetails(...).getInvocations()`. Do not relax `times(1)` to `atLeastOnce()`, replace data with `any()`, or wipe history with `reset` just to mask errors: fix the real issue in the SUT, test, fixture, or synchronization timing. Verifying interactions **with business significance** is how you keep Mockito unit tests both accurate and resilient to refactoring.
