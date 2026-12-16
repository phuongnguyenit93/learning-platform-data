# Narrowly Scoped `lenient` and Reasons That Must Be Documented

> **Chapter:** Lifecycle and Strictness. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson focuses on using `Mockito.lenient()` **on one specific stubbing**, knowing when this exception is justified versus when it merely hides a test flaw, and how to document the decision clearly so maintainers do not misinterpret it. The context is Java unit testing with JUnit Jupiter/Mockito to isolate dependencies, combining test doubles, stubbing, argument matchers, and just-enough interaction verification without making tests brittle during refactoring.

## 1. What is lenient, and why shouldn't it be enabled by default?

In Mockito, **strict stubbing** helps catch inconsistent stub declarations. For instance:

- A test declares `when(mock.method(...)).thenReturn(...)` yet **never uses the stub** in the running scenario.
- The actual call to the mock **differs in arguments** from the stubbing the test intended to apply, in cases where Mockito detects the mismatch.

When using `MockitoExtension` with JUnit Jupiter under `Strictness.STRICT_STUBS`, detected issues can raise `UnnecessaryStubbingException` or `PotentialStubbingProblem`. These are usually **helpful signals**, because an unused stub may hide a test branch that no longer runs, while a wrong-argument stub may show the SUT calling its dependency incorrectly.

`lenient()` lets you mark **a single stubbing** as relaxed from strictness checks related to that stubbing.

```java
import static org.mockito.Mockito.lenient;

lenient().when(settings.endpointFor("EMAIL"))
         .thenReturn("https://example.test/messages");
```

How to read it: *Only this `endpointFor("EMAIL")` stub is permitted to go unused in certain test branches; when Mockito checks strictness against it, strict enforcement for this stub is relaxed.*

**Lenient does not mean "a mock less strict about business behavior"**: it does not synthesize valid data, does not allow arbitrary method calls to still yield the right answer, does not bypass JUnit assertions, does not alter `verify` conditions, and does not turn a mock into a spy.

> Core principle: **Keep strictness strict by default; relax only on the smallest stub you can justify.**

## 2. When does strict stubbing catch a real problem?

Consider a hypothetical test:

```java
when(settings.endpointFor("EMAIL"))
        .thenReturn("https://example.test/messages");

// SUT instead calls settings.endpointFor("SMS").
sut.dispatch("SMS", "Hello", false);
```

Input `"SMS"` **does not match** the stub meant for `"EMAIL"`. Under `STRICT_STUBS`, certain mismatch cases are caught by Mockito via `PotentialStubbingProblem`. If the unmatched call proceeds with a default answer, a mock method returning `String` can return `null` and make the SUT fail elsewhere.

The right response is to check the **contract**:

1. Did the test truly intend to test channel `EMAIL` or `SMS`?
2. Did the `SUT` pass the wrong argument, or did the test configure the wrong stub?
3. Should there be another stub with the right data?
4. If both channels must be supported, should there be two tests with explicit stubs?

Adding `lenient()` to a wrong-argument stub just to make the error vanish can make the test miss the exact bug strictness was reporting. Leniency does not make an `EMAIL` stub match `"SMS"`; it only changes certain stub-warning checks.

### Common strictness levels

| Mechanism | Goal | Should it be the default? |
| --- | --- | --- |
| `Strictness.STRICT_STUBS` | Detects unused stubbing and certain mismatches; supports strict-stub interaction verification | **Yes**, when appropriate for the project and test suite. |
| `Strictness.WARN` | Warns on certain stubbing issues instead of failing the test; reporting depends on runner/configuration | Only if the project has a reason and actually reads and fixes warnings. |
| `Strictness.LENIENT` | Relaxes strict stubbing checks across the applied scope | Should not be enabled broadly to ignore errors. |
| `lenient().when(...).thenReturn(...)` | Relaxes **one specific stub** | Smallest option when an exception is genuinely needed. |

Do not confuse the two scopes: **marking one stubbing lenient** is not equivalent to switching the entire test class or every mock to `LENIENT`.

## 3. Why does JUnit lifecycle create unused stubs?

In JUnit Jupiter, `@BeforeEach` runs **before every test**. When using `MockitoExtension`, `@Mock` fields are prepared per test lifecycle and strict stubbing is checked when the test run finishes.

A common legacy pattern looks like:

```java
@BeforeEach
void setUp() {
    when(settings.endpointFor("EMAIL"))
            .thenReturn("https://example.test/messages");
    sut = new MessageDispatcher(settings, client);
}
```

Not every test needs to read the endpoint. If a test only checks a **dry run** path, invalid inputs, or an early return branch, the stubbing in `@BeforeEach` can go unused. When strict stubs check at the end of the run, that test can hit `UnnecessaryStubbingException`.

This does not mean `MockitoExtension` or `@BeforeEach` is broken. It signals that **the fixture is configuring more behavior than the scenario needs**.

**First fix to try:** construct the SUT in `@BeforeEach`, yet move the stub to the test that actually uses it. Only consider lenient on that exact line if there is a compelling reason why the fixture must share the stub.

## 4. Java 17 production example: branches with and without dependency usage

We build a message-dispatching service:

- If `dryRun == true`, return `SKIPPED` and do **not** read the endpoint or send the message.
- If actually sending, read the channel's endpoint from `DeliverySettings`, then call `DeliveryClient.send(...)`.
- Blank inputs or missing endpoints must be handled explicitly.

Place `src/main/java/training/mocklenient/MessageDispatcher.java`. Helper types are package-private in the same file for learning convenience.

```java
package training.mocklenient;

import java.util.Objects;

interface DeliverySettings {
    String endpointFor(String channel);
}

interface DeliveryClient {
    void send(String endpoint, String payload);
}

enum DispatchResult {
    SENT,
    SKIPPED
}

public final class MessageDispatcher {
    private final DeliverySettings settings;
    private final DeliveryClient client;

    public MessageDispatcher(DeliverySettings settings, DeliveryClient client) {
        this.settings = Objects.requireNonNull(settings, "settings");
        this.client = Objects.requireNonNull(client, "client");
    }

    public DispatchResult dispatch(
            String channel,
            String payload,
            boolean dryRun
    ) {
        if (channel == null || channel.isBlank()
                || payload == null || payload.isBlank()) {
            throw new IllegalArgumentException("Invalid message");
        }

        // Dry run must finish before accessing dependencies.
        if (dryRun) {
            return DispatchResult.SKIPPED;
        }

        String endpoint = settings.endpointFor(channel);
        if (endpoint == null || endpoint.isBlank()) {
            throw new IllegalStateException("Endpoint is not configured");
        }

        client.send(endpoint, payload);
        return DispatchResult.SENT;
    }
}
```

**The system under test (SUT)** is the real `MessageDispatcher`. Both interfaces represent collaborators that may access configuration and send external requests, so they are replaced by mocks. Tests make no real network calls.

Here, the dry-run branch condition belongs to the **observable contract**: it must return `SKIPPED` and not call the client. Therefore a dry-run test **does not need** to stub `DeliverySettings.endpointFor(...)`.

## 5. Best approach: do not stub where unneeded

Place `src/test/java/training/mocklenient/MessageDispatcherTest.java`:

```java
package training.mocklenient;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MessageDispatcherTest {
    @Mock
    DeliverySettings settings;

    @Mock
    DeliveryClient client;

    private MessageDispatcher sut;

    @BeforeEach
    void setUp() {
        // Only build the SUT. Do not place unnecessary shared stubbings.
        sut = new MessageDispatcher(settings, client);
    }

    @Test
    void dryRunDoesNotReadEndpointOrSendRequest() {
        DispatchResult actual =
                sut.dispatch("EMAIL", "Hello", true);

        assertEquals(DispatchResult.SKIPPED, actual);
        verifyNoInteractions(settings, client);
    }

    @Test
    void realSendStubsEndpointOnlyInThisTest() {
        when(settings.endpointFor("EMAIL"))
                .thenReturn("https://example.test/messages");

        DispatchResult actual =
                sut.dispatch("EMAIL", "Hello", false);

        assertEquals(DispatchResult.SENT, actual);
        verify(client).send(
                "https://example.test/messages",
                "Hello"
        );
    }

    @Test
    void missingEndpointDoesNotSendRequest() {
        // No stub: mock's default String is null.
        assertThrows(IllegalStateException.class, () ->
                sut.dispatch("EMAIL", "Hello", false)
        );

        verifyNoInteractions(client);
    }

    @Test
    void blankPayloadIsBlockedBeforeCallingDependencies() {
        assertThrows(IllegalArgumentException.class, () ->
                sut.dispatch("EMAIL", " ", false)
        );

        verifyNoInteractions(settings, client);
    }
}
```

In `realSendStubsEndpointOnlyInThisTest`, every stub is used to serve the behavior under test. Other tests do not carry excess stubbing. **No lenient is needed** because the fixture is organized around each scenario's needs.

Distinguish three kinds of checks:

- `assertEquals` and `assertThrows` check **SUT behavior**.
- `when(settings.endpointFor(...)).thenReturn(...)` only configures **dependency responses**.
- `verify(client).send(...)` and `verifyNoInteractions(...)` protect **meaningful side effects**.

Notice that `missingEndpointDoesNotSendRequest` relies on the mock's default `null` answer to simulate missing configuration. That is fine if the intent is stated clearly as in the comment. In a test explicitly documenting an unconfigured channel, stubbing `thenReturn(null)` explicitly can be clearer; if stubbed explicitly, ensure the test branch actually calls it.

## 6. When can one-line lenient be reasonable?

There are legacy test suites where many cases share a fixture or a `@BeforeEach` that is difficult to split immediately. For example:

- A multi-layer fixture predates the change, and sharing a baseline configuration is an intentional transitional choice.
- One test branch uses that stub value, while another branch intentionally returns **before** touching the dependency.
- Helper structure is being reorganized incrementally; the team needs to keep strict stubbing for other stubs during the transition.

In this situation, **marking one exact stub lenient and documenting the reason** is better than lowering strictness for the entire test class.

Place the illustrative test in `src/test/java/training/mocklenient/MessageDispatcherSharedFixtureTest.java`:

```java
package training.mocklenient;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MessageDispatcherSharedFixtureTest {
    @Mock
    DeliverySettings settings;

    @Mock
    DeliveryClient client;

    private MessageDispatcher sut;

    @BeforeEach
    void setUp() {
        // LENIENT JUSTIFICATION:
        // Legacy fixture is shared across dry-run (does not read endpoint)
        // and real send (reads endpoint). Only this stub is optional;
        // other stubs remain STRICT_STUBS. Move into real-send tests
        // once fixture refactoring is complete.
        lenient().when(settings.endpointFor("EMAIL"))
                 .thenReturn("https://example.test/messages");

        sut = new MessageDispatcher(settings, client);
    }

    @Test
    void dryRunDoesNotUseSharedStubYetStillHonorsContract() {
        assertEquals(
                DispatchResult.SKIPPED,
                sut.dispatch("EMAIL", "Hello", true)
        );
        verifyNoInteractions(client);
    }

    @Test
    void realSendUsesSharedStub() {
        assertEquals(
                DispatchResult.SENT,
                sut.dispatch("EMAIL", "Hello", false)
        );
        verify(client).send(
                "https://example.test/messages",
                "Hello"
        );
    }

    @Test
    void invalidInputStopsBeforeCallingDependencies() {
        assertThrows(IllegalArgumentException.class, () ->
                sut.dispatch("EMAIL", "", false)
        );
        verifyNoInteractions(client);
    }
}
```

**Why is this example acceptable, even though it is not the preferred design?**

1. Only `settings.endpointFor("EMAIL")` is marked lenient. The test still keeps `Strictness.STRICT_STUBS` at class level.
2. The comment states **which branch skips the stub**, **why the fixture shares the stub**, and **when the exception can be removed**.
3. Assertions still check real SUT output and interactions; lenient does not invalidate those checks.
4. If another unused stub is added in `@BeforeEach`, strict stubbing can still catch it; lenient on this line does not "pardon" everything.

**This is a conscious exception, not a standard recipe.** For a small example like `MessageDispatcher`, the Section 5 version is better because it needs no lenient at all.

## 7. How to document the reason to avoid invisible technical debt?

A bare line:

```java
lenient().when(settings.endpointFor("EMAIL")).thenReturn(TEST_URL);
```

can leave teammates wondering: was this an intentional decision, or did someone just want the test green after hitting `UnnecessaryStubbingException`?

Include **three short pieces of information** in a comment next to the stub:

1. **Scope/scenario:** where is the stub shared, and what branches exist?
2. **Reason for relaxing:** which branch intentionally skips calling the mock, and why is that valid behavior?
3. **Removal condition:** when can the stub be moved into individual tests or the shared fixture retired?

Example:

```java
// LENIENT JUSTIFICATION:
// Parameterized test suite covers SEND and DRY_RUN branches.
// DRY_RUN intentionally skips reading endpoint, so shared stub is unused.
// TODO: move stub into SEND cases once fixture is split.
lenient().when(settings.endpointFor("EMAIL"))
         .thenReturn("https://example.test/messages");
```

This comment differs from `// Fix strict stubbing error`, because it explains **permitted behavior** rather than merely mentioning a technical error.

You do not always need a long block. In a project with clear conventions, one concise sentence suffices:

```java
// Dry-run intentionally skips settings; this fixture stub applies only to real-send branches.
lenient().when(settings.endpointFor("EMAIL")).thenReturn(URL);
```

`TEST_URL` and `URL` in these two snippets are understood as `String` values already declared in the test; they illustrate comment placement rather than complete Java files. In an ordinary test, use a meaningful literal or declare a constant in the same class.

**Avoid writing:** "Lenient because Mockito errored." A good reason rests on **contract and fixture lifecycle**, not on the framework rejecting an excess stub.

## 8. What does lenient relax — and what does it not relax?

One of the most dangerous misconceptions is treating `lenient()` like a "disable all checks" switch.

| Situation | Effect of lenient on one stubbing | What the test must still do |
| --- | --- | --- |
| Stub declared yet unused | Suppresses unused-stubbing check for **that lenient stub itself** | Confirm non-use is intentional; consider removing the stub. |
| Actual call differs from stub arguments | Relaxes argument-mismatch detection related to the lenient stub | Check data and contract; a mismatch can still be a bug. |
| `assertEquals(expected, actual)` fails | Does **not** make assertions pass | Fix SUT, test data, or expected value. |
| `verify(client).send(...)` does not match | Does **not** let verify pass | Protect required side effects properly. |
| `verifyNoInteractions(client)` detects a call | Does **not** erase real interactions | Decide whether the call violates the contract. |
| Java errors like `NullPointerException` in SUT | Does **not** catch/fix exceptions | Investigate data/logic and mock default answers. |
| Misused matchers, e.g., mixing literal and `anyString()` | Does **not** validate invalid matchers | Follow Mockito matcher rules. |
| Real spy operation causes side effect on stubbing | Does **not** stop real method from running | Use do-style stubbing or replace spy with a proper mock. |

The saying **"lenient has no effect on verify"** must be understood accurately: `verify(...)`/`verifyNoInteractions(...)` calls still check actual invocations as usual. `Lenient` mainly affects **strict stubbing checks**, granting no immunity for wrong behavior.

### 8.1. Do not confuse lenient with broad matchers

These two statements do different things:

```java
// Stub with exact argument but relaxed strictness checks.
lenient().when(settings.endpointFor("EMAIL")).thenReturn(URL);

// Stub matching any non-null String in the channel position.
when(settings.endpointFor(anyString())).thenReturn(URL);
```

`lenient()` **does not make an `"EMAIL"` stub match `"SMS"`**. Meanwhile, `anyString()` **changes the matching condition**, which can hide bugs that send to the wrong channel. Pick matchers based on the business contract rather than swapping in overly broad matchers instead of fixing stubbing.

If using `anyString()` in a snippet, static-import `org.mockito.ArgumentMatchers.anyString`. Never pass matchers as input data directly to the SUT.

## 9. Why is relaxing at class or mock level riskier?

Mockito supports configuring strictness at multiple levels depending on API and version: per session/test, per mock, or per stubbing. With JUnit Jupiter, `@MockitoSettings` can set a test class's strictness.

Example **not recommended as a default fix**:

```java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@MockitoSettings(strictness = Strictness.LENIENT)
class BroadlyLenientTest {
    // All stubbings in test scope use relaxed strictness.
}
```

The snippet illustrates configuration, not a full test file (if using `MockitoExtension`, `@ExtendWith(MockitoExtension.class)` is needed as appropriate). In a large test class, this approach can prevent many excess stubs or mismatches from being reported when it matters.

Comparison of options:

| Scope | Example | Blast radius | Assessment |
| --- | --- | --- | --- |
| **One stub** | `lenient().when(mock.call("A")).thenReturn(v)` | Only the marked stubbing | Preferred **if genuinely needed**. |
| **One mock** | Configure lenient mock via `MockSettings`/`@Mock` if supported by version | Can affect multiple stubbings on that mock | Consider only when justification spans the whole mock. |
| **One test/test class** | `@MockitoSettings(strictness = Strictness.LENIENT)` | Many stubs, possibly the whole test class | Easily masks bugs; avoid if only one stub is special. |
| **Suite-wide config** | Broadly adjust strictness at runner/session level | Very many tests | Only with a shared engineering decision and quality plan. |

Do not equate "fewer warnings" with "higher test quality". Especially for mocks with many stubbings, strictness is a feedback system helping tests stay faithful to behavior.

### 9.1. Better alternative: isolate fixture into test helpers

If the same setup is used across many tests yet only some need the stub, create a helper **called on demand**:

```java
private void stubEmailEndpoint() {
    when(settings.endpointFor("EMAIL"))
            .thenReturn("https://example.test/messages");
}

@Test
void sendsEmail() {
    stubEmailEndpoint();       // Only this test needs it.
    // ... call SUT and assert ...
}
```

This keeps stubbing strict while avoiding repeated literals. Still, avoid building a new "helper that stubs everything" under another name: if the helper still creates many unused stubs, the underlying problem remains unsolved.

## 10. Lenient and easily misunderstood Mockito traps

### 10.1. UnnecessaryStubbingException does not always call for lenient

When seeing this error, first check which stubbing line was not called:

- Did the test change conditional branches and no longer need that data?
- Is the SUT using a different mock instance due to mis-injection?
- Did the test expect the dependency to be called, yet it actually returned early on validation?
- Does `@BeforeEach` contain a shared stub that this test does not use?
- Did the test run both branches in one pass, while one branch no longer needs shared config?

If the stub is unneeded, **delete it**. If the SUT ought to call the dependency, inspect the SUT or input data. Consider lenient only when non-use is **a valid, intentional situation**.

### 10.2. PotentialStubbingProblem should be investigated before relaxing

Some Mockito `STRICT_STUBS` cases detect calling the same method with arguments different from what was stubbed:

```java
when(settings.endpointFor("EMAIL")).thenReturn(URL);
// Real code instead calls settings.endpointFor("SMS").
```

Fix by confirming which channel the test intends, stubbing the right data, and asserting output. If both differing calls are valid behavior, use multiple appropriate stubs or `doReturn(...).when(mock).method(...)` to avoid evaluation issues during multi-stub setup. Do not use `lenient()` to blur an unexplained discrepancy.

An important clue: lenient may keep the mismatch **from being reported early**, yet the wrong call still misses the stub; the mock may return a default answer. If the test lacks strong assertions, a bug can slip through.

### 10.3. lenient does not change how void methods or spies behave

For `void` methods, you cannot write `when(mock.voidMethod()).thenReturn(...)` because a `void` expression yields no value. When stubbing exceptions or no-ops, use the `doThrow(...)`/`doNothing(...)` family per Mockito API.

If the object is a spy and the real method has side effects, `lenient().when(spy.realMethod())` still risks **invoking the real method during stubbing**. Leniency pertains to strictness, not Java's expression evaluation. When you truly need to stub a spy, consider the matching do-style form:

```java
// For intentional spy usage:
// doReturn(value).when(spy).method(args);
// If lenient is also needed for this specific stub, use:
// lenient().doReturn(value).when(spy).method(args);
```

Do not use spies/partial mocking merely to bypass hard-to-test structure; usually refactor to inject external dependencies through the constructor.

### 10.4. Lenient does not replace test lifecycle management

If you share a mock across multiple tests, one test can leave invocations/stubbings that affect another. Lenient **does not clean mock history and does not reset state**. With `MockitoExtension`, keep mocks managed per test; avoid shared static mutable mocks and shared stateful fixtures unless genuinely necessary.

`reset(mock)` or `clearInvocations(mock)` are not default cures for a stub-heavy fixture. Specifically, `reset` clears stubbing as well; `clearInvocations` clears only invocation history. Creating fresh mocks per test and stubbing near the scenario is usually easier to maintain.

## 11. Choose the right layer of protection: output, verify, or strictness?

Strictness and assertion/verification play distinct roles:

| Mechanism | Question answered | Cannot replace |
| --- | --- | --- |
| **Stubbing** `when(...).thenReturn(...)` | What will the dependency return when the SUT passes the right args? | Assertions on SUT output. |
| **Strictness** `STRICT_STUBS` | Are there excess stubbings or suspicious mismatches? | Full business behavior testing. |
| **Leniency** on one stub | Allows this stub to be used conditionally per branch without strictness complaints | Explanation for creating too many stubs. |
| **JUnit assertions** | Are results, exceptions, and state aligned with the contract? | Confirming side effects that happen solely in a collaborator when unobservable via output. |
| **Mockito `verify`** | Did a critical call/interaction happen as required? | All internal SUT logic. |
| **`ArgumentCaptor`** | What data was inside the argument passed by the SUT to a collaborator? | Assertions already clearly reflected by return values. |

For example, in `MessageDispatcherTest`, a real send must yield `DispatchResult.SENT` and the client receives the right endpoint/payload. Stubbing the endpoint is a **premise**, not proof the SUT worked right. Conversely, `verify(client).send(...)` makes sense because sending the message is an important side effect.

Do not add `verifyNoMoreInteractions(settings, client)` just to appear strict. That checks every unverified interaction detail and can break tests if the SUT adds a valid extra call. Keep strictness on **the actual contract**.

### When to use ArgumentCaptor

With a collaborator receiving a complex request, `ArgumentCaptor` helps when asserting specific fields built by the SUT:

```java
// Standalone API example, assuming types are already defined:
ArgumentCaptor<DeliveryRequest> captor =
        ArgumentCaptor.forClass(DeliveryRequest.class);

verify(client).send(captor.capture());
assertEquals("EMAIL", captor.getValue().channel());
```

This illustrates a **different `DeliveryClient` interface from Section 4**: suppose a project has a client version with `send(DeliveryRequest)` and its `DeliveryRequest` type. With the lesson's two-parameter `send(String, String)` interface, `verify(client).send(expectedEndpoint, expectedPayload)` is enough; no captor is needed.

Leniency does not affect how a captor captures data from real invocations. There is no need for a captor merely to confirm a mock returned its stubbed value.

## 12. A diagnostic workflow before choosing lenient

When hitting a strict stubbing error, apply step by step:

1. **Read the exact error.** `UnnecessaryStubbingException`, `PotentialStubbingProblem`, `WantedButNotInvoked`, and `InvalidUseOfMatchersException` are distinct situations.
2. **Locate the reported stub line.** Is it in the test, `@BeforeEach`, a helper, or a shared fixture?
3. **Check whether the SUT ran the expected branch.** Did the test pass the right data? Was there an early return?
4. **Confirm the mock instance.** Did the SUT receive the stubbed mock, or did it construct another dependency itself?
5. **Prioritize fixing test design:** delete unneeded stubs, move stubs into the tests using them, fix arguments, or split scenarios.
6. **Only if an exception is needed:** mark one stub `lenient()` and document a reason grounded in contract/fixture lifecycle.
7. **Keep assertions strong:** meaningful outputs, exceptions, and side effects must still be verified.
8. **Note a removal plan:** once the fixture is split, remove leniency and re-verify under strictness.

This can be sketched as a diagram:

```text
Mockito reports strict stubbing
        |
        v
Is the stub truly needed for this test?
        |
   +----+----+
   |         |
  No        Yes
   |         |
Delete     Do SUT calls match arguments?
 stub        |
         +---+---+
         |       |
        No      Yes
         |       |
   Fix data/   Is stub used in current branch?
    logic            |
                  +--+--+
                  |     |
                 Yes    No
                  |     |
             Keep strict  Intentionally shared stub?
                              |
                          +---+---+
                          |       |
                         No      Yes
                          |       |
                      Drop stub   Try splitting fixture;
                                  if not feasible yet:
                                  lenient on one stub
                                  + document reason
```

The key is not "avoiding all strictness errors", but **distinguishing real bug signals from well-understood configuration exceptions**.

## 13. Common mistakes

| Mistake | Why risky | Better approach |
| --- | --- | --- |
| Putting `lenient()` on every stub in `@BeforeEach` | Loses unused-stub/mismatch signals in many places | Stub only in tests needing them; if impossible, choose one exact lenient stub. |
| Switching whole class to `Strictness.LENIENT` over one failing test | Other tests lose valuable strictness checks too | Investigate the failing test; relax as narrowly as possible. |
| Using `anyString()` instead of `eq("EMAIL")` just to "make it match" | Can hide bugs sending to the wrong channel | Stub/verify exact business arguments. |
| Marking an unused stub lenient when SUT used wrong instance | Hides wiring/dependency-injection bugs | Fix constructor injection or mock instance. |
| Removing `assertEquals` once strictness passes | Strictness only checks stubbing mechanics, not business output | Keep assertions on real SUT outputs. |
| Treating `verify` failure as a strictness error | `verify` checks interactions; lenient does not fix contracts | Check actual calls and expected contract. |
| Using `lenient().when(spy.method())` to dodge side effects | Real method can still run right at setup | Use do-style or mock collaborator interface. |
| Sharing a static mock across tests | Stubbing/invocation history can leak across tests | Use `MockitoExtension` lifecycle and independent tests. |
| Omitting reason for lenient exception | Maintainers cannot tell intentional choice from workaround | Short comment stating branch, cause, removal condition. |
| Leaving lenient forever after fixture is split | Technical debt, reduced future bug detection | Delete lenient once shared stub is no longer needed. |

### Lenient is not an "easier testing" level

A strong test catches business discrepancies. Mockito helps control collaborators and observe side effects, while strict stubbing catches certain flaws in test configuration itself. If relaxed too broadly, you can end up with **green tests that no longer protect enough behavior**.

Therefore, a decision to use lenient should be evaluated like any other technical exception: narrow scope, verifiable justification, and a path to removal.

## 14. Practice exercises

### Exercise A — Identify unused stubbing

A test class has:

```java
@BeforeEach
void setUp() {
    when(settings.endpointFor("EMAIL")).thenReturn("https://example.test");
    sut = new MessageDispatcher(settings, client);
}

@Test
void dryRun() {
    assertEquals(
            DispatchResult.SKIPPED,
            sut.dispatch("EMAIL", "Hello", true)
    );
}
```

Under `STRICT_STUBS`, predict the symptom when the test ends. Rewrite the fixture so lenient is unnecessary. Explain why **removing the shared stubbing** is the better solution in this small scenario.

### Exercise B — A justified lenient

Suppose Exercise A's fixture is legacy code used across many tests and cannot be split immediately. Rewrite **only the stubbing line** with `lenient().when(...).thenReturn(...)`. Add a comment stating: the `DRY_RUN` branch intentionally does not read the endpoint, the stub is for real-send branches, and it will be moved into tests needing it upon refactoring.

### Exercise C — Distinguish mismatch from unused stub

A test stubs `settings.endpointFor("EMAIL")` yet calls `sut.dispatch("SMS", "Hello", false)`. What situation is this, and why does adding lenient not make `"EMAIL"` match `"SMS"`? Fix per the requirement: if testing `SMS`, stub `SMS`; if testing `EMAIL`, change the input.

### Exercise D — Choose strictness scope

Out of 15 tests, only one shared stub may go unused in a valid branch. Compare three options:

1. `@MockitoSettings(strictness = Strictness.LENIENT)` on the whole class.
2. `lenient().when(...)` on one stub.
3. Moving the stub into the exact tests that need it.

**Suggested answer:** (3) is usually the cleanest option; (2) is a small transitional exception; (1) relaxes too broadly for one special stub.

### Exercise E — Keep verify independent of lenient

In the dry-run branch, if the SUT is modified by mistake to call `client.send(...)`, does a test with `lenient()` catch it automatically? Write the assertion and `verifyNoInteractions(client)` to prove side-effect bugs are still caught.

### Exercise F — Spy and do-style

There is a spy whose real method can throw `IllegalStateException` immediately when called. Explain why `lenient().when(spy.load("A")).thenReturn("OK")` does not stop the real method from running during stubbing. Find the do-style syntax that avoids the real method and note that lenient should only be added if an **independent strictness reason** also exists.

### Exercise G — Read a long test and reduce technical debt

Find (in a hypothetical exercise) 10 stubs placed in `@BeforeEach`, while 7 tests use only 2 stubs. Propose how to split setup, name helpers by need, and preserve `STRICT_STUBS`. Leave lenient only on stubbings that truly cannot yet be split, with documented reasons.

## 15. Checklist before marking a stub lenient

- [ ] I read the exact Mockito error type and located the stubbing declaration.
- [ ] I know in which scenario this stub is **intentionally** unused.
- [ ] I already tried removing the stub or moving it to the tests that genuinely need it.
- [ ] I verified there is no wiring/mock instance mistake or wrong argument.
- [ ] I keep `STRICT_STUBS` for other tests/stubs instead of relaxing the whole class.
- [ ] I use `lenient()` only on the **one stubbing needing an exception**, not across batches of stubs.
- [ ] I wrote a short **scenario – reason – removal condition** comment right beside the lenient line.
- [ ] I do not confuse lenient with broad matchers, default answers, spies, or SUT behavior.
- [ ] I still check business results with assertions and proportional interaction verification.
- [ ] I do not use lenient to suppress `WantedButNotInvoked`, assertion failures, or wrong matchers.
- [ ] I do not keep shared mutable mocks across tests just because lenient is enabled.
- [ ] Once the fixture is simplified, I will remove leniency and keep strict stubbing.

**Conclusion:** `Mockito.lenient()` is a **narrowly scoped exception to strict stubbing checks**, not a general fix for failing tests. When a fixture genuinely shares a stub used conditionally across branches, mark **only that stub** lenient and **document which branch skips it, the valid justification, and the removal plan**. In most cases, moving stubbing to the exact test that needs it remains the better design. Keeping strictness for everything else and keeping assertions/verification aligned with the contract makes Java unit tests clear in intent, effective at catching wrong behavior, and durable after refactoring.
