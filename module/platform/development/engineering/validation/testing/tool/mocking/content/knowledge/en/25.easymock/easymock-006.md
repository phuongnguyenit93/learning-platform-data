# Argument Matching and Capturing in EasyMock

When testing Java with test doubles, the actual arguments passed into a dependency do not always match a pre-built object in the test verbatim. A service may normalize an email, construct a new DTO, attach a registration timestamp, or emit multiple events to an external port. To verify **what data the service actually sent**, EasyMock provides two toolsets:

- **Argument matchers:** describe conditions for a mock call to be accepted—for example `eq("VN")`, `anyInt()`, `isA(AccountDraft.class)`, or `and(geq(1), leq(10))`.
- **Capture:** retains the actual argument when the mock receives a call, allowing the test to use `getValue()` or `getValues()` to assert business data.

A key difference from Mockito is that EasyMock typically runs in **three phases: record → replay → verify**. You record expectations in the record phase; activate mocks with `replay(mock)`; call the **real SUT** in the replay phase; and finally call `verify(mock)` to confirm expected calls occurred.

> Matchers determine which calls are accepted; Capture lets you inspect **the actual object passed across the boundary**. Never use broad matchers to mask a bug, and do not capture everything when a simple `eq(...)` already protects the contract.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. State the roles of `expect(...)`, `expectLastCall()`, `replay(...)`, and `verify(...)` in EasyMock.
2. Use `eq`, `same`, `isA`, `anyObject`, `anyString`, `startsWith`, `contains`, `matches`, and numeric matchers.
3. Follow the rule that **when one argument uses a matcher, every argument in that same call must use a matcher**.
4. Combine conditions with `and(...)`, `or(...)`, and `not(...)` when needed.
5. Create `Capture<T>` with `newCapture()` or `Capture.newInstance()`, and use `capture(...)` in expectations.
6. Distinguish `CaptureType.LAST`, `FIRST`, `ALL`, and `NONE`, along with how to read captured data safely.
7. Capture primitive parameters with `captureInt(...)`, `captureLong(...)`, and matching methods.
8. Use matchers and `Capture` to inspect DTOs built inside the SUT without locking tests to too many internal details.
9. Know when `IArgumentMatcher` or `IAnswer` is genuinely necessary.
10. Compare EasyMock `Capture` with Mockito `ArgumentCaptor`, keeping tests easy to maintain during refactoring.

## 2. How Does EasyMock Differ from Mockito in Test Lifecycle?

In Mockito, you typically stub with `when(mock.method(...)).thenReturn(...)`, call the service, and then `verify(mock)`. EasyMock separates **record mode** and **replay mode** explicitly:

```java
import static org.easymock.EasyMock.*;

PricePort prices = mock(PricePort.class);

// RECORD: record expected call and response.
expect(prices.lookup("BOOK-1")).andReturn(120_000L);

// Switch to REPLAY before calling SUT.
replay(prices);

// ACT: real code can call prices.lookup("BOOK-1").
long amount = prices.lookup("BOOK-1");

// VERIFY: confirm expectation was used.
verify(prices);
```

This example only illustrates the API:

```java
interface PricePort {
    long lookup(String sku);
}
```

In a business test, **do not call `prices.lookup(...)` yourself in the Act section just to consume an expectation**. Call a real `PriceService` that uses `PricePort`, and then assert the output. The lesson does this in Sections 6–10.

### Which Call Belongs to Which Phase?

| Phase | What Happens? | Marker |
| --- | --- | --- |
| Create mock | Creates a test double for the appropriate interface/class | `mock(Port.class)` |
| Record | Registers method, arguments, response, call count | `expect(...).andReturn(...)` |
| Replay | Enables checking when the SUT calls the mock | `replay(mock)` |
| Act + Assert | Calls the **real SUT**, asserts data/exception | `service.execute(...)`, `assertEquals(...)` |
| Verify | Confirms all recorded expectations were satisfied | `verify(mock)` |

With ordinary `mock(...)`, EasyMock does not require calls to follow the exact expectation-recording order by default; `strictMock(...)` is used when **order is truly part of the contract**. `niceMock(...)` allows unrecorded calls with default answers and thus risks hiding wrong interactions. For business unit tests, generally start with `mock(...)`.

## 3. Setting Up JUnit Jupiter and EasyMock

You can use EasyMock directly inside a JUnit 5 `@Test` method without an extension if you prefer managing mocks yourself:

```kotlin
// build.gradle.kts - substitute versions matching your project.
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
    testImplementation("org.easymock:easymock:<easymock-version>")
}

tasks.test {
    useJUnitPlatform()
}
```

`<junit-version>` and `<easymock-version>` are placeholders for real versions, **not literal strings to run verbatim**. Projects may manage versions via a version catalog or BOM.

Common imports:

```java
import org.easymock.Capture;
import org.easymock.CaptureType;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;
```

In real production/test code, learners should consider **explicit static imports** for the methods actually used; the `*` wildcard is used here to keep examples short.

EasyMock also provides `EasyMockExtension` for JUnit Jupiter (in EasyMock releases supporting JUnit 5), though **the extension only helps prepare annotations/fixtures**—it does not automatically switch every mock to replay or verify on your behalf. While learning matchers and capture, calling `mock(...)`, `replay(...)`, and `verify(...)` explicitly makes behavior easier to observe.

## 4. Ordinary Calls Use `equals()` Before Adding Matchers

Example:

```java
expect(prices.lookup("BOOK-1")).andReturn(120_000L);
```

Without matchers, EasyMock compares object arguments using **`equals(...)`** by default. A call to `lookup("BOOK-2")` does not match an expectation recorded for `"BOOK-1"`.

If you want to emphasize value equality:

```java
expect(prices.lookup(eq("BOOK-1")))
        .andReturn(120_000L);
```

Both forms express the same meaning in this case. **You do not need `eq(...)` on parameters when no other matcher is present in the same call**.

When comparing reference types:

- `eq(expected)` uses **equality**.
- `same(expected)` requires the **exact same object instance**.
- `isA(Type.class)` requires the argument to be an instance of the expected type (or a subtype), rejecting `null`.
- `notNull()`/`isNull()` express presence or absence of an object.

If the SUT constructs a new DTO containing identical data, `same(...)` is usually **too strict**. It ties the test to whether the service kept the exact object reference rather than business outcomes.

## 5. Crucial Rule: All Arguments in the Same Call Must Use Matchers

Suppose we have an interface:

```java
interface AccountDirectory {
    String create(String tenantId, AccountDraft draft);
}
```

This is **incorrect** when only one argument uses a matcher:

```java
// WRONG: mixing a literal argument with a matcher in the same call.
expect(directory.create("tenant-vn", capture(draftCapture)))
        .andReturn("A-42");
```

Once `capture(draftCapture)` is used, it acts as **an argument matcher**. The tenant argument must also be expressed with a matcher:

```java
// CORRECT: every argument is a matcher.
expect(directory.create(eq("tenant-vn"), capture(draftCapture)))
        .andReturn("A-42");
```

The same rule applies here:

```java
// WRONG:
expect(rate.quote("HCM", anyInt())).andReturn(20_000L);

// CORRECT:
expect(rate.quote(eq("HCM"), anyInt())).andReturn(20_000L);
```

In the last snippet, `rate` is an instance of `RatePort` with `long quote(String zone, int packages)`. Do not paste isolated snippets into the same test class without declaring the corresponding variables and interfaces.

**Why:** EasyMock matchers are registered on a stack during recording. When a mock call has some arguments using matchers and others using literals, the framework lacks a consistent matching descriptor for the full argument list. Express **all** arguments in the expectation as matchers, such as `eq(...)` for fixed values.

## 6. Running Example: Account Registration Service

We test a **real** use case: a user registers an account; the service validates inputs, normalizes the email, creates an `AccountDraft`, calls the directory, and publishes an event upon receiving an account ID. Two external dependencies are replaced by EasyMock.

### 6.1. Models and Ports

```java
import java.time.Instant;

record RegistrationRequest(
        String tenantId,
        String email,
        String plan) {
}

record AccountDraft(
        String normalizedEmail,
        String plan,
        String source,
        Instant createdAt) {
}

record AccountRegistered(
        String accountId,
        String normalizedEmail,
        String plan) {
}

record RegistrationReceipt(
        String accountId,
        String normalizedEmail) {
}

interface AccountDirectory {
    String create(String tenantId, AccountDraft draft);
}

interface AccountEvents {
    void published(AccountRegistered event);
}
```

`AccountDirectory` represents persistence or an account management API. `AccountEvents` represents the event-publishing port. Because both ports may touch a database or message broker, unit tests use EasyMock; the plain `record` types are **real objects** that need no mocking.

### 6.2. Real SUT

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Locale;
import java.util.Objects;

final class RegistrationService {
    private final AccountDirectory directory;
    private final AccountEvents events;
    private final Clock clock;

    RegistrationService(
            AccountDirectory directory,
            AccountEvents events,
            Clock clock) {
        this.directory = Objects.requireNonNull(directory);
        this.events = Objects.requireNonNull(events);
        this.clock = Objects.requireNonNull(clock);
    }

    RegistrationReceipt register(RegistrationRequest request) {
        if (request == null
                || request.tenantId() == null
                || request.tenantId().isBlank()
                || request.email() == null
                || request.email().isBlank()
                || request.plan() == null
                || (!"BASIC".equals(request.plan())
                    && !"PRO".equals(request.plan()))) {
            throw new IllegalArgumentException("Yêu cầu đăng ký không hợp lệ");
        }

        String email = request.email()
                .strip()
                .toLowerCase(Locale.ROOT);
        if (!email.contains("@")) {
            throw new IllegalArgumentException("Email không hợp lệ");
        }

        AccountDraft draft = new AccountDraft(
                email, request.plan(), "SELF_SERVICE", clock.instant());

        String accountId = directory.create(
                request.tenantId(), draft);
        if (accountId == null || accountId.isBlank()) {
            throw new IllegalStateException("Không tạo được account ID");
        }

        events.published(new AccountRegistered(
                accountId, email, request.plan()));

        return new RegistrationReceipt(accountId, email);
    }
}
```

Contract in this lesson:

1. Invalid input is rejected **before any I/O**.
2. Email is `strip()`ped and converted with `toLowerCase(Locale.ROOT)` per the example's simple rule.
3. `AccountDraft` gets `source = "SELF_SERVICE"` and a timestamp from the injected `Clock`.
4. Directory receives the right tenant and draft, returning an ID.
5. With a valid ID, the service publishes one `AccountRegistered` event and returns `RegistrationReceipt`.
6. If the ID is blank, the service does not publish a success event.

**Limitation:** checking email with `contains("@")` is purely illustrative, not a production email validator. In a real system, email normalization, tenant handling, and identity policies must follow explicit contracts; do not discard meaningful parts of an address.

## 7. Capturing the Actual `AccountDraft` with `Capture<T>`

When the SUT **creates a new DTO**, a test can capture it to assert important fields. Use EasyMock's `newCapture()` or `Capture.newInstance()`.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.easymock.Capture;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

class RegistrationServiceEasyMockTest {

    @Test
    void captureDraftDuocTaoTuInput() {
        AccountDirectory directory = mock(AccountDirectory.class);
        AccountEvents events = mock(AccountEvents.class);

        Instant fixedTime = Instant.parse("2026-08-01T08:30:00Z");
        Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);
        RegistrationService service =
                new RegistrationService(directory, events, clock);

        Capture<AccountDraft> draftCapture = newCapture();

        // RECORD: capture() acts as an argument matcher.
        expect(directory.create(
                eq("tenant-vn"),
                capture(draftCapture)))
                .andReturn("A-42");

        events.published(eq(new AccountRegistered(
                "A-42", "lan@example.test", "PRO")));

        // REPLAY both ports before calling the real service.
        replay(directory, events);

        RegistrationReceipt receipt = service.register(
                new RegistrationRequest(
                        "tenant-vn", " LAN@EXAMPLE.TEST ", "PRO"));

        assertEquals(
                new RegistrationReceipt("A-42", "lan@example.test"),
                receipt);

        verify(directory, events);

        // Verify the data actually passed to directory.
        assertTrue(draftCapture.hasCaptured());
        assertEquals(new AccountDraft(
                "lan@example.test",
                "PRO",
                "SELF_SERVICE",
                fixedTime), draftCapture.getValue());
    }
}
```

This is a **complete lifecycle test**:

- `mock(...)` creates dummy dependencies while the service remains a real object.
- `expect(directory.create(...))` records the ID-returning call, where `capture(...)` receives the DTO during replay.
- The `void` method `events.published(...)` is recorded directly without `expect(...)`.
- `replay(...)` switches both mocks into call-checking mode.
- `service.register(...)` executes validation, email normalization, DTO construction, and event publishing.
- `verify(...)` confirms expectations occurred with their default counts.
- `draftCapture.getValue()` lets you assert the **contents of `AccountDraft`**, including the test-controlled timestamp.

Key point: **Capture does not perform assertions for you.** It only stores the data; the test must assert the fields that need protection. Nor do we need to capture `AccountRegistered` here because the record can be compared directly via `eq(new AccountRegistered(...))`.

## 8. When Is Capture Recorded and When Is It Read?

`capture(draftCapture)` is placed in the **record phase** as a matcher, yet the value the test cares about is the **actual argument from the call during the replay phase**.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as AccountDirectory mock
    participant S as Real RegistrationService
    participant C as Capture<AccountDraft>
    T->>M: RECORD expect(create(eq(tenant), capture(C)))
    T->>M: replay(mock)
    T->>S: register(request)
    S->>M: create(tenant, actualDraft)
    M->>C: save actualDraft
    M-->>S: "A-42"
    S-->>T: RegistrationReceipt
    T->>M: verify(mock)
    T->>C: getValue()
    C-->>T: actualDraft
```

Do not call `getValue()` **before the SUT has actually executed the matching call**. If nothing has been captured yet, `getValue()` can throw `AssertionError`. To check beforehand, use `hasCaptured()`.

`Capture` can record `null`. In that case `hasCaptured()` is `true` while `getValue()` is `null`. Thus **"never captured" differs from "captured a null argument."**

**Do not reuse a stateful `Capture` from an earlier test** unless intentionally testing multiple rounds. Each test should create a fresh `Capture`; if reuse within the same test is truly needed, `Capture.reset()` restores it to the uncaptured state.

## 9. Capture Does Not Automatically Guarantee Valid Arguments

In Section 7, a bare `capture(draftCapture)` can accept any value of that type, even an argument violating business rules. The test catches wrong values via **assertions after Act**.

If you want to require upfront that the argument be a non-null `AccountDraft`, you can combine matchers:

```java
Capture<AccountDraft> draftCapture = newCapture();

expect(directory.create(
        eq("tenant-vn"),
        and(isA(AccountDraft.class), capture(draftCapture))))
        .andReturn("A-42");
```

`isA(AccountDraft.class)` describes the type; `capture(...)` collects the actual argument. `and(...)` requires both matchers to match.

**Only do this if non-null/type checking matters right at the boundary.** For a Java method taking `AccountDraft`, the compiler already enforces static types; `assertNotNull(draftCapture.getValue())` or comparing the record after Act is often easier to read.

In particular, **do not use `and(...)` to cram every business validation into matchers**. If a DTO has seven fields, capturing it and asserting the necessary fields usually yields much clearer failure messages.

## 10. Core Matchers: Choosing by Meaning

| Matcher | Condition | When to Use |
| --- | --- | --- |
| `eq("VN")` | Argument equals expected value by equality | Tenant/currency/ID must be exact |
| `same(reference)` | Same object instance, not just equal value | Contract requires passing the exact instance without copying |
| `anyString()` | Accepts any String argument per library matcher | Value is outside the current test's contract |
| `anyInt()`, `anyLong()` | Accepts corresponding primitive values | Want to test a branch regardless of exact number |
| `anyObject()`, `anyObject(T.class)` | Accepts object argument per matcher | Content need not be constrained |
| `isA(AccountDraft.class)` | Object is instance of type/subtype, rejects `null` | Require a DTO of a specific type |
| `isNull()`, `notNull()` | Checks null/non-null | Distinguish missing vs. present input |
| `startsWith("ORD-")` | String begins with prefix | Checking an ID prefix |
| `endsWith("@example.test")` | String ends with suffix | Only when suffix is contractual |
| `contains("ERROR")` | String contains substring | Checking message/reason text |
| `matches("[A-Z]{2}-[0-9]+")` | String matches regex | Checking string format |
| `find("[0-9]+")` | Regex appears as substring | When full-string match is unnecessary |
| `geq(1)`, `leq(10)` | Number >= 1 or <= 10 | Parameter value range |
| `aryEq(expectedArray)` | Compares array contents | Legacy APIs taking arrays instead of collections |

EasyMock supports primitive and reference overloads for several matchers. In real code, pick the overload matching the **method's declared parameter type** so Java does not infer the wrong type or fail to compile.

### How Does `eq` Differ from `same`?

```java
record CustomerKey(String value) {}

CustomerKey first = new CustomerKey("C-42");
CustomerKey second = new CustomerKey("C-42");

assertEquals(first, second); // records compare by value.
assertNotSame(first, second);
```

If a port accepts `CustomerKey`, `eq(first)` matches another `CustomerKey` with the same value; `same(first)` only matches the exact `first` instance. Do not pick `same(...)` just to make a test "stricter": it can break tests when the SUT creates a valid copy.

## 11. String Matchers: Avoid Accepting Overly Broad Data

Suppose the SUT calls:

```java
interface EmailDirectory {
    boolean exists(String tenantId, String email);
}
```

If the test needs to protect the **exact normalized email**:

```java
expect(directory.exists(
        eq("tenant-vn"),
        eq("lan@example.test")))
        .andReturn(false);
```

Do not default to:

```java
expect(directory.exists(anyString(), anyString()))
        .andReturn(false);
```

because it lets the SUT send the wrong tenant or email while the test still passes. In multi-tenant domains, **a wrong tenant ID can be a severe bug**.

String matchers are valuable when **shape** is the contract:

```java
expect(directory.exists(
        eq("tenant-vn"),
        matches("[a-z0-9._%+-]+@example[.]test")))
        .andReturn(false);
```

However, regexes can be too tight or too loose compared to real email rules. Use matchers only for what the **contract expects**, without turning matchers into a duplicate validation system that accidentally diverges from production.

## 12. Range Matchers and Logical Combinators

EasyMock supports `and(...)`, `or(...)`, and `not(...)` to combine matchers.

Example quoting port:

```java
interface RatePort {
    long quote(String zone, int packages);
}
```

Suppose we want to accept two zones and package counts between 1 and 5:

```java
RatePort rates = mock(RatePort.class);

expect(rates.quote(
        or(eq("HCM"), eq("HN")),
        and(geq(1), leq(5))))
        .andReturn(20_000L)
        .times(2);

replay(rates);

assertEquals(20_000L, rates.quote("HCM", 2));
assertEquals(20_000L, rates.quote("HN", 4));

verify(rates);
```

This example calls the mock directly to demonstrate **matcher behavior and call counts**, rather than being a full business-service unit test.

With `not(...)`:

```java
expect(rates.quote(
        not(eq("HCM")),
        geq(1)))
        .andReturn(25_000L);
```

**Note:** the `not(...)` snippet is an illustrative expectation **in the record phase of a separate/unreplayed mock**. Pasting it after `replay(rates)` from the previous snippet would violate EasyMock's lifecycle. Always put expectations before `replay(...)` in real tests.

Avoid nesting multiple layers of `or(and(...), not(...))` when a single `eq(...)` or separate tests express the business rule more clearly.

## 13. Numeric and `Comparable` Matchers

Alongside comparison matchers `lt`, `leq`, `geq`, and `gt`, EasyMock supports:

- `eq(expected, delta)` for `float`/`double` within a tolerance.
- `cmpEq(value)` comparing via `Comparable.compareTo(...) == 0`.
- `cmp(value, comparator, operator)` allowing comparison with a custom comparator and logical operator.

### `BigDecimal`: `equals` and `compareTo` Are Not the Same

`BigDecimal` has a scale. Example:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

assertNotEquals(a, b); // equals considers scale.
assertEquals(0, a.compareTo(b));
```

If the contract expects **numeric equivalence regardless of scale**, `cmpEq(...)` can be appropriate:

```java
interface CreditLimitPort {
    boolean accept(BigDecimal amount);
}

CreditLimitPort limit = mock(CreditLimitPort.class);

expect(limit.accept(cmpEq(new BigDecimal("10.0"))))
        .andReturn(true);
replay(limit);

assertTrue(limit.accept(new BigDecimal("10.00")));
verify(limit);
```

If scale **is part of the contract** (for example storing decimal places per currency unit), `eq(...)` may be more accurate. Choose based on the domain, not "whichever matcher makes the test green."

In the mocking module, especially avoid `double` for financial amounts when smallest currency units as `long` or `BigDecimal` can be used.

## 14. Capturing Parameters of `void` Methods

EasyMock **does not wrap `void` calls in `expect(...)`**. You record the mock call directly, and then use `expectLastCall()` if you need to constrain call counts or exceptions.

Example real service publishing an event:

```java
interface EventPublisher {
    void publish(AccountRegistered event);
}
```

Test:

```java
EventPublisher publisher = mock(EventPublisher.class);
Capture<AccountRegistered> eventCapture = newCapture();

// RECORD: void method.
publisher.publish(capture(eventCapture));
expectLastCall().once();

replay(publisher);

// In a real business test, the real SUT will call publish(...).
publisher.publish(new AccountRegistered(
        "A-42", "lan@example.test", "PRO"));

verify(publisher);
assertEquals(
        new AccountRegistered("A-42", "lan@example.test", "PRO"),
        eventCapture.getValue());
```

Here the `publisher.publish(...)` call in replay **only illustrates void capture**. A complete test should invoke a real service that creates the event, rather than writing a test that merely proves a mock matches an expectation created by the test itself.

`expectLastCall().once()` makes the expected frequency explicit; if omitted, EasyMock also expects **one call** by default for a normal expectation.

## 15. `CaptureType`: `LAST`, `FIRST`, `ALL`, and `NONE`

`Capture<T>` can be configured to retain one or multiple arguments from matching calls:

| CaptureType | Retained Data | When Appropriate |
| --- | --- | --- |
| `LAST` | Last captured value, default of `newCapture()` | Single call or only the latest value matters |
| `FIRST` | First captured value | Need to verify the opening command/event |
| `ALL` | All captured values **in order** | A batch of multiple events |
| `NONE` | Stores no values | When matcher/configuration plumbing is needed without keeping data |

Creation:

```java
Capture<AccountRegistered> last = newCapture();
Capture<AccountRegistered> first =
        newCapture(CaptureType.FIRST);
Capture<AccountRegistered> all =
        newCapture(CaptureType.ALL);
Capture<AccountRegistered> none =
        newCapture(CaptureType.NONE);
```

`Capture.newInstance()` and `Capture.newInstance(CaptureType.ALL)` are the corresponding factory methods on the `Capture` class itself.

**Notes on reading:**

- For a single capture, `getValue()` returns the retained value.
- For multiple captures in `ALL`, use `getValues()`. Per the API, `getValue()` can throw `AssertionError` if there are zero values or **more than one** value.
- `hasCaptured()` distinguishes uncaptured state from having captured a `null` value.
- `getValues()` returns the list exposed by the API; tests should **read/snapshot** it rather than mutating the internal list without a clear reason.

Use `ALL` only when event order **matters to the result being verified** or when you need to assert the full set of sent values. For independent events running across threads, capture order may depend on scheduling; do not assert order unless the contract guarantees it.

## 16. `CaptureType.ALL` Example: Collecting Multiple Messages in One Service Call

Let us build another service that sends multiple notifications via a port. It validates the entire input list **before** publishing any message.

### 16.1. Model and Real Service

```java
import java.util.List;
import java.util.Objects;

record OutboundMessage(
        String campaignId,
        String recipient,
        int sequence) {
}

interface MessagePublisher {
    void publish(OutboundMessage message);
}

final class CampaignService {
    private final MessagePublisher publisher;

    CampaignService(MessagePublisher publisher) {
        this.publisher = Objects.requireNonNull(publisher);
    }

    int dispatch(String campaignId, List<String> recipients) {
        if (campaignId == null || campaignId.isBlank()
                || recipients == null || recipients.isEmpty()
                || recipients.stream().anyMatch(
                        email -> email == null || email.isBlank())) {
            throw new IllegalArgumentException(
                    "Chiến dịch hoặc danh sách người nhận không hợp lệ");
        }

        int sequence = 0;
        for (String recipient : recipients) {
            publisher.publish(new OutboundMessage(
                    campaignId, recipient, ++sequence));
        }
        return sequence;
    }
}
```

### 16.2. Test Capturing Both Messages

```java
import java.util.List;
import org.easymock.Capture;
import org.easymock.CaptureType;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

class CampaignServiceEasyMockTest {

    @Test
    void captureTatCaMessageTheoThuTuPhat() {
        MessagePublisher publisher = mock(MessagePublisher.class);
        Capture<OutboundMessage> captured =
                newCapture(CaptureType.ALL);

        publisher.publish(capture(captured));
        expectLastCall().times(2);

        replay(publisher);

        CampaignService service = new CampaignService(publisher);
        int result = service.dispatch(
                "WEL-01",
                List.of("a@example.test", "b@example.test"));

        assertEquals(2, result);
        verify(publisher);

        assertEquals(
                List.of(
                    new OutboundMessage(
                            "WEL-01", "a@example.test", 1),
                    new OutboundMessage(
                            "WEL-01", "b@example.test", 2)),
                captured.getValues());
    }
}
```

This test verifies that the **real SUT** built two `OutboundMessage` instances, numbered 1 and 2, passing the right recipients in list order. `CaptureType.ALL` is appropriate because `CampaignService.dispatch` is designed to publish in input order.

**Do not use `CaptureType.ALL` merely to count calls if only the count matters.** `expectLastCall().times(2)` already expresses the count; capturing adds value when inspecting **the contents of each message**.

### Testing Invalid Input Sends Zero Messages

```java
@Test
void recipientRongKhongDuocPhatBatKyMessageNao() {
    MessagePublisher publisher = mock(MessagePublisher.class);
    CampaignService service = new CampaignService(publisher);

    // Record no publish expectations.
    replay(publisher);

    assertThrows(IllegalArgumentException.class,
            () -> service.dispatch(
                    "WEL-01", List.of("a@example.test", " ")));

    verify(publisher);
}
```

This second test belongs in `CampaignServiceEasyMockTest` above. With an ordinary `mock(...)`, if the service calls `publish(...)` when no expectation exists, EasyMock reports an **unexpected call**; if none occurs, verify completes cleanly.

## 17. Capturing Primitive Arguments with `captureInt`/`captureLong`

`capture(Capture<T>)` is for reference types; primitive parameters have dedicated capture matchers to avoid type mismatches or improper auto-boxing.

Example:

```java
interface QuotePort {
    long quote(String zone, int packages);
}

QuotePort quotePort = mock(QuotePort.class);
Capture<Integer> packagesCapture = newCapture();

expect(quotePort.quote(
        eq("HCM"),
        captureInt(packagesCapture)))
        .andReturn(20_000L);

replay(quotePort);

long result = quotePort.quote("HCM", 3);

verify(quotePort);
assertEquals(20_000L, result);
assertEquals(Integer.valueOf(3), packagesCapture.getValue());
```

This example calls the mock directly to demonstrate the **primitive capture API**. In business tests, let a real service call `quote(...)`.

Corresponding methods include `captureLong(Capture<Long>)`, `captureBoolean(Capture<Boolean>)`, `captureDouble(...)`, `captureFloat(...)`, and the other primitive types supported by EasyMock.

**Warning:** do not use `Capture<Integer>` and pass `capture(capture)` directly to a method expecting `int` without checking overloads/API; use `captureInt(...)` to express the parameter type clearly.

## 18. When Should You Combine `Capture` with Another Matcher?

A plain `Capture` says: **"I want to inspect the actual argument afterward."** Sometimes, though, a test needs to **filter matching calls** by another condition to avoid capturing the wrong call.

For example, when one port handles multiple event categories:

```java
interface AuditPort {
    void record(String category, AccountRegistered event);
}

Capture<AccountRegistered> captured = newCapture();

audit.record(
        eq("ACCOUNT_CREATED"),
        and(isA(AccountRegistered.class), capture(captured)));
expectLastCall().once();
```

In this example, `audit` is a mock in the record phase. The expectation only accepts category `"ACCOUNT_CREATED"` with an event of the right type. After `replay(audit)`, when the real SUT calls `record(...)`, `Capture` retains the event for assertions.

**Reminder:** `eq("ACCOUNT_CREATED")` is mandatory here because the second parameter uses a matcher. Writing a raw literal directly would violate the all-matchers rule.

### Do Not Stuff All Business Checks into Matchers

Some tests write elaborate matchers to validate every field of an event at match time. If you want per-field failure messages, it is usually better to:

1. Record the expectation with `eq(category)` and `capture(captured)`.
2. Replay and invoke the real SUT.
3. `verify(audit)`.
4. Call `assertEquals(...)` or assert individual fields on `captured.getValue()`.

For large DTOs, this approach is easier to read and diagnose than a deeply nested matcher expression.

## 19. Custom Matchers via `IArgumentMatcher`

Built-in matchers cannot always express a specific domain rule cleanly. EasyMock lets you define an `IArgumentMatcher` with:

- `matches(Object actual)`: decides whether the value matches.
- `appendTo(StringBuffer buffer)`: describes the expectation so test failures are readable.

Suppose we want an `AccountDraft` with a specific email and plan, **without constraining the timestamp**:

```java
import org.easymock.IArgumentMatcher;

import static org.easymock.EasyMock.reportMatcher;

static AccountDraft draftWith(
        String expectedEmail, String expectedPlan) {

    reportMatcher(new IArgumentMatcher() {
        @Override
        public boolean matches(Object actual) {
            if (!(actual instanceof AccountDraft draft)) {
                return false;
            }
            return expectedEmail.equals(draft.normalizedEmail())
                    && expectedPlan.equals(draft.plan());
        }

        @Override
        public void appendTo(StringBuffer buffer) {
            buffer.append("AccountDraft(email=")
                    .append(expectedEmail)
                    .append(", plan=")
                    .append(expectedPlan)
                    .append(")");
        }
    });

    // Matcher returns a dummy value matching the signature for EasyMock record.
    return null;
}
```

When placed **in the test class or an appropriate test utility**, you can record:

```java
expect(directory.create(
        eq("tenant-vn"),
        draftWith("lan@example.test", "PRO")))
        .andReturn("A-42");
```

`reportMatcher(...)` **registers the matcher with EasyMock**; it does not construct a real populated DTO. Returning `null` is a placeholder for the call during the record phase. Never use `draftWith(...)` as a business constructor in production code.

**Before writing a custom matcher:** if the test also needs to assert timestamp, source, or multiple fields, `Capture<AccountDraft>` is usually clearer. Custom matchers fit best when a rule repeats across many tests and the matcher's failure description adds real diagnostic value.

## 20. How Do `IAnswer` and `EasyMock.getCurrentArgument` Differ from `Capture`?

`Capture` fits when a test wants to **inspect an argument after Act**. In some situations, **the mock's response depends directly on the argument** passed to the call.

EasyMock supports `andAnswer(...)` with `IAnswer<T>`:

```java
interface DiscountPort {
    long discountFor(String plan, long subtotalVnd);
}

DiscountPort discount = mock(DiscountPort.class);

expect(discount.discountFor(
        eq("PRO"),
        anyLong()))
        .andAnswer(() -> {
            long subtotal = getCurrentArgument(1);
            return subtotal / 10;
        });

replay(discount);

assertEquals(20_000L,
        discount.discountFor("PRO", 200_000L));

verify(discount);
```

`getCurrentArgument(1)` reads the **second parameter** of the call currently being answered by `IAnswer`. In real code, consider writing `long subtotal = (Long) getCurrentArgument(1);` if Java cannot infer the generic type from context. This illustrates dynamic responses, not a requirement to use `IAnswer` for ordinary stubs.

| Need | Tool |
| --- | --- |
| Have mock return a fixed value | `expect(...).andReturn(value)` |
| Have mock throw an exception | `expect(...).andThrow(error)` |
| Read argument **after SUT calls** to assert | `Capture<T>` |
| Compute response from argument **during the call** | `andAnswer(...)` and `getCurrentArgument(...)` |
| Use simple real behavior instead of stubbing every call | Fake or architectural delegate |

**Risk of `getCurrentArgument(index)`:** when a method's parameter order changes, the callback breaks easily on refactoring. If fake response logic grows complex, a fake implementing the interface with named parameters is usually easier to maintain.

## 21. Call Counts and Multiple Captures

By default, an expectation is required **once**. EasyMock lets you adjust this:

```java
expect(port.find(eq("C-42")))
        .andReturn(customer)
        .times(2);
```

Or:

```java
events.published(capture(eventCapture));
expectLastCall().times(3);
```

Both snippets assume `port`, `customer`, `events`, and `eventCapture` are declared and we are in the **record phase**. `times(2)`/`times(3)` specify the call counts `verify(...)` will enforce.

Other options include `anyTimes()`, `atLeastOnce()`, and `times(min,max)`. These help when frequency has an allowed range, yet **never choose `anyTimes()` just to make a test green when you do not know the expected frequency**.

### `ALL` Capture Does Not Set Call Counts by Itself

`CaptureType.ALL` only controls **how values are stored**; it does not enforce that the call occurs two or three times. You still need a call-count expectation, for example:

```java
publisher.publish(capture(allMessages));
expectLastCall().times(2);
```

After the SUT runs and `verify(publisher)` passes, `allMessages.getValues()` holds the data to assert each message.

## 22. `EasyMockExtension` and Annotations in JUnit 5

If you prefer annotations over calling `mock(...)` inside every test, EasyMock provides an extension for JUnit Jupiter:

```java
import org.easymock.EasyMockExtension;
import org.easymock.Mock;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(EasyMockExtension.class)
class RegistrationWithExtensionTest {
    @Mock AccountDirectory directory;
    @Mock AccountEvents events;

    @Test
    void taoAccountDauVaoHopLe() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-08-01T08:30:00Z"),
                ZoneOffset.UTC);
        RegistrationService service =
                new RegistrationService(directory, events, clock);

        expect(directory.create(
                eq("tenant-vn"),
                isA(AccountDraft.class)))
                .andReturn("A-42");
        events.published(isA(AccountRegistered.class));

        replay(directory, events);

        RegistrationReceipt result = service.register(
                new RegistrationRequest(
                        "tenant-vn", "lan@example.test", "PRO"));

        assertEquals("A-42", result.accountId());
        verify(directory, events);
    }
}
```

This snippet requires importing `java.time.Clock`, `Instant`, and `ZoneOffset` as in Section 7. Here `@Mock` is **`org.easymock.Mock`**, **different** from `org.mockito.Mock`. EasyMock's extension creates mock fields in the test; you still call `replay(...)` and `verify(...)` to check expectations.

Avoid attaching both `MockitoExtension` and `EasyMockExtension` to the same test class just because both libraries name their annotation `@Mock`. For every mock, be clear which framework owns it, its lifecycle, and who is responsible for verification. When learning EasyMock specifically, keep tests consistent within one framework.

## 23. Comparing EasyMock `Capture` with Mockito `ArgumentCaptor`

Both libraries let you observe the real data sent by the SUT to a dependency, though **where you wire them up** differs.

| Criterion | EasyMock `Capture` | Mockito `ArgumentCaptor` |
| --- | --- | --- |
| Creation | `Capture<T> c = newCapture();` | `ArgumentCaptor<T> c = forClass(T.class);` or `@Captor` |
| Registration | `expect(port.call(capture(c)))` in **record** | `verify(port).call(c.capture())` usually **after Act** |
| Mock activation | `replay(mock)` | No separate replay step |
| Expectation check | `verify(mock)` | `verify(mock)` expresses the expected call |
| Single value | `c.getValue()` | `c.getValue()` |
| Multiple values | `CaptureType.ALL`, `c.getValues()` | `getAllValues()` after matching verification |
| Combining matchers | `eq(...), capture(c)` for all arguments | `eq(...), c.capture()` per Mockito matcher rules |
| Count constraint | `expectLastCall().times(n)` or `expect(...).times(n)` | `verify(mock, times(n))` |

Same goal side by side:

**EasyMock:**

```java
Capture<AccountDraft> c = newCapture();
expect(directory.create(eq("tenant-vn"), capture(c)))
        .andReturn("A-42");
replay(directory);

// real service is called here.
// ...
verify(directory);
AccountDraft observed = c.getValue();
```

**Mockito:**

```java
ArgumentCaptor<AccountDraft> c =
        ArgumentCaptor.forClass(AccountDraft.class);
when(directory.create(eq("tenant-vn"), any(AccountDraft.class)))
        .thenReturn("A-42");

// real service is called here.
// ...
verify(directory).create(eq("tenant-vn"), c.capture());
AccountDraft observed = c.getValue();
```

These two snippets **contrast usage** and are not meant to run together in the same test class. Static imports of EasyMock and Mockito share method names like `eq` and `verify`; when practicing, import only one framework or use fully qualified class names to avoid confusion.

The goal is not "which framework uses fewer lines," but **whether the test accurately specifies the data, call counts, and business branches**.

## 24. Common Mistakes When Using Matchers

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Framework reports invalid matcher count | Mixed literal and matcher in one method call | Convert all arguments in the call to matchers: `eq(...)`, `capture(...)` |
| Call does not match expectation | Actual argument differs from recorded data | Compare expected/actual; check whether SUT passes the right data |
| `same(...)` fails even though two DTOs "look identical" | Different object references with equal content | Use `eq(...)` or `Capture` to assert fields |
| `anyString()` lets test pass with wrong tenant | Overly broad matcher fails to protect key data | Use `eq(tenant)` for critical IDs |
| `isA(Type.class)` does not match null | `isA` rejects null | Use `isNull()` if the scenario intentionally expects null |
| Regex matcher rejects valid string | Regex in test does not match domain rules | Review actual requirements; avoid stricter matchers than the contract |
| `BigDecimal` with different scale rejected by `eq` | `equals` checks scale | If contract compares numerically, use `cmpEq` |
| Exception thrown when calling `expect(...)` | Recorded in wrong phase or invalid matcher combination | Record everything before `replay(...)` |
| A `niceMock` test hides wrong interaction | Nice mock does not fail on all unrecorded calls | Start with ordinary `mock(...)` |
| `verify(...)` fails even though output assertions passed | Missing required call or wrong call count | Check interaction contract; do not drop verify arbitrarily |

### Read the Error Before Changing the Matcher

When you see a mismatch error, ask:

1. Is the service passing the **right business data**?
2. Is the expectation recording **more detail than the contract requires**?
3. Is a matcher hiding or accidentally rejecting a valid case?
4. Is the test recording on the right mock and calling `replay(...)` before Act?
5. Is there a legitimately permitted extra call that an ordinary `mock(...)` rejected?

Do not immediately replace every matcher with `anyObject()` or switch to `niceMock`: that can turn tests green by **ignoring bugs you needed to catch**.

## 25. Common Mistakes When Using `Capture`

| Symptom | Cause | Fix |
| --- | --- | --- |
| `getValue()` fails because nothing was captured | SUT never called matching method, or test read too early | Call SUT in replay, `verify`, and check `hasCaptured()` |
| `getValue()` fails with multiple arguments | Used `CaptureType.ALL` and captured more than one value | Use `getValues()` |
| Captured value is null | Real SUT passed null, or scenario intended it | Distinguish `hasCaptured()` from null value; add validation |
| `CaptureType.LAST` only retains the final message | Default keeps the last value | Choose `CaptureType.ALL` if all messages are needed |
| Captured value changed after Act | Mutable DTO was modified after sending or capture kept a reference | Use immutable records/snapshots or inspect at the right point |
| Captured list out of order in multi-threaded test | Nondeterministic scheduling order | Assert a set/collection without order if order is not part of the contract |
| Capture contains data from previous test | Reused a stateful Capture | Create a new instance per test or call `reset()` intentionally |
| Capture collects unneeded calls | Overly broad matcher/expectation | Narrow the match; split expectations per scenario |
| Too many Captures for small DTOs | Verbose tests locked to implementation | Use `eq(new Record(...))` when value equality is clear |

### Capture Retains a Reference, Not an Automatic Immutable Snapshot

If the argument is a mutable object (such as an `ArrayList`), `Capture` keeps a reference to **the exact object passed**, without guaranteeing an independent snapshot at the moment of invocation. If the SUT mutates the object afterward, the value read later may differ from what was sent.

For business tests, prefer **records or immutable DTOs**. If you must inspect state at the exact instant of invocation, use a fake or an `IAnswer` that intentionally records a snapshot rather than relying on reference retention.

## 26. Avoid Locking Tests to Too Many Implementation Details

Tests can be exact about **outputs and critical side effects** without checking every insignificant field.

For example:

- **Must check:** tenant ID, normalized email, plan, timestamp from the injected clock, ID published in the event.
- **Need not check:** which constructor built the DTO, which helper ran first, how many times getters were called, or non-contractual internal temp IDs.

If `RegistrationService` switches from constructing `AccountDraft` via `new` to a factory while sending **the exact same contractual data**, the test in Section 7 should still pass.

Conversely, if the service:

- sends the wrong tenant,
- drops the `plan`,
- publishes the event before obtaining an account ID,
- takes a timestamp from the system clock instead of the injected clock,
- or publishes a success event when the directory returns a blank ID,

then at least one assertion or expectation must catch that bug.

**Exact on business rules, flexible on implementation** matters more than piling on matchers or `Capture` objects.

## 27. Practice Exercise: Testing an Order Creation Port

Given these Java 17 types:

```java
record OrderRequest(
        String tenant,
        String sku,
        int quantity) {
}

record CreateOrderCommand(
        String sku,
        int quantity,
        String source) {
}

record OrderCreatedEvent(
        String orderId,
        String sku,
        int quantity) {
}

interface OrderCreationPort {
    String create(String tenant, CreateOrderCommand command);
}

interface OrderEvents {
    void published(OrderCreatedEvent event);
}
```

Write `OrderCreationService` taking both ports via constructor:

1. Reject blank tenant/SKU or non-positive quantity.
2. Build `CreateOrderCommand(sku, quantity, "WEB")`.
3. Call `OrderCreationPort.create(tenant, command)`.
4. If the port returns a non-blank ID, publish `OrderCreatedEvent(orderId, sku, quantity)`.
5. Return the created order ID; if the ID is blank, throw an exception and do not publish the event.

### Test Requirements

1. **Record–replay–verify:** create EasyMock mocks for both ports; call the real SUT.
2. **Matchers:** protect tenant with `eq("tenant-vn")` and the command argument with `capture(...)`.
3. **Capture:** assert `CreateOrderCommand` holds the right SKU, quantity, and source.
4. **Void expectation:** record `events.published(eq(expectedEvent))` without `expect(...)`.
5. **Invalid input:** replay mocks with no expectations, call SUT with quantity 0, assert `IllegalArgumentException`, and verify zero calls.
6. **Blank ID:** record port returning `""`, **do not** record an event-publishing expectation; assert exception.
7. **Primitives:** if the API changes to `create(String tenant, String sku, int quantity)`, use `captureInt(...)` to inspect quantity.
8. **Multiple calls:** extend the service to process a batch of requests; use `CaptureType.ALL` and `expectLastCall().times(n)` to verify all events.
9. **Logical matchers:** add a test accepting quantities 1–5 via `and(geq(1), leq(5))`, and explain why business unit tests still need concrete output assertions.
10. **Mockito comparison:** rewrite one test using `ArgumentCaptor<CreateOrderCommand>` and annotate the differences between `replay/verify` and Mockito usage.

### Self-Check Questions

- Why is `expect(port.create("tenant-vn", capture(c)))` invalid due to mixing matchers?
- Does `capture(c)` record the argument during **record** or during **replay**?
- When does `same(reference)` differ from `eq(reference)`?
- Does `CaptureType.ALL` automatically set how many times a method must be called?
- Why can `getValue()` fail after multiple captures in `ALL` mode?
- For `void` methods, when do you use `expectLastCall()`?
- Why can capturing a mutable DTO cause misleading assertions later?
- When is `IArgumentMatcher` appropriate, and when is `Capture` clearer?
- Does `EasyMockExtension` remove the need to call `replay(...)`/`verify(...)`?
- Why shouldn't you use `niceMock` to hide unexpected calls?

## 28. Checklist Before Handing Off EasyMock Tests

1. **Is the SUT a real object**, rather than a mock returning programmed values?
2. Are all external dependencies mocked and injected into the SUT explicitly?
3. Are all expectations recorded **before `replay(...)`**?
4. Is `verify(...)` called after Act to catch missing expectations?
5. When one argument uses a matcher, **do all arguments in the call use matchers**?
6. Do concrete matchers protect critical tenants, IDs, amounts, and quantities?
7. Did you avoid overly broad `anyString()`/`anyObject()` matchers that hide bugs?
8. Did you use `eq` instead of `same` when only value equality is needed?
9. Is `capture(...)` placed in the right argument slot and read **after the real call**?
10. For multiple arguments across calls, did you pick `CaptureType.ALL` and `getValues()` when needed?
11. Is `CaptureType.ALL` paired with an appropriate **call-count expectation**?
12. Could a mutable DTO mutate after capture?
13. Are `void` methods recorded directly, with `expectLastCall()` when adjusting call counts?
14. Do all important values have assertions rather than relying solely on `verify(mock)`?
15. Does the test avoid locking the order of independent calls?
16. Are `org.easymock.*` imports kept strictly separate from Mockito?
17. When a port has complex behavior, would a fake or contract test be better than a long custom matcher?
18. If code changes how a DTO is constructed without changing the contract, will the test remain green?

A good test uses just enough matchers and captures only meaningful data. **Contract clarity matters more than the number of mocking APIs used.**

## 29. References

- [EasyMock User Guide](https://easymock.org/user-guide): record/replay/verify lifecycle, matchers, combining matchers, and `Capture`.
- [EasyMock API — EasyMock](https://easymock.org/api/org.easymock/org/easymock/EasyMock.html): `eq`, `and`, `or`, `not`, `capture`, `captureInt`, `newCapture`, and related methods.
- [EasyMock API — Capture](https://easymock.org/api/org.easymock/org/easymock/Capture.html): `getValue`, `getValues`, `hasCaptured`, `reset`, and factories.
- [EasyMock API — CaptureType](https://easymock.org/api/org.easymock/org/easymock/CaptureType.html): `FIRST`, `LAST`, `ALL`, `NONE`.
- [EasyMock API — EasyMockExtension](https://easymock.org/api/org.easymock/org/easymock/EasyMockExtension.html): JUnit Jupiter integration.

Examples use Java 17, JUnit Jupiter, and standard EasyMock APIs. Before adopting them in a real project, check your exact library versions, build dependencies, and interface signatures.

## 30. Summary

**Argument matching and capturing** are two complementary sides of EasyMock interaction testing: matchers decide **which calls are accepted**, while `Capture<T>` stores **the actual values passed** so the test can assert business rules. When a call uses any matcher, every other argument in that same call must also use a matcher, such as `eq(...)`. For DTOs created by the SUT, `capture(...)` with `getValue()` is usually clearer than complex custom matchers.

`CaptureType.LAST` keeps the last value; `FIRST` keeps the first; `ALL` keeps all values, read via `getValues()`; `NONE` retains no values. None of these options **replace** call-count expectations. For `void` methods, record the call directly and use `expectLastCall()` when adjusting counts.

Most importantly, follow **record → replay → call real SUT → assert → verify**, mock only external dependencies, verify meaningful data and side effects, and avoid overly broad matchers or over-tight verification. Doing so catches parameter bugs while remaining resilient during refactoring.
