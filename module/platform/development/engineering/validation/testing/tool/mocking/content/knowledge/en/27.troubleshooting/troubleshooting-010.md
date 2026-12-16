# `NullPointerException` Due to Uninjected Dependencies or Undeclared Behavior

`NullPointerException` (NPE) is a common error in Java unit tests with Mockito, yet **not every NPE shares the same cause**. When a test fails at `repository.findById(...)`, the issue may be that the `repository` field itself is `null` because Mockito never initialized the mock. Yet when a test fails at `repository.findById(...).name()`, the `repository` mock may exist completely fine: it is the **return value** of the unstubbed method that is `null`.

Two errors look alike yet require two different fixes. Other causes include stubbing with mismatched arguments, creating the wrong dependency instance, treating `@InjectMocks` as a full DI container, and spies running real methods during test setup.

This lesson belongs to the **Troubleshooting** chapter in the content on practicing test doubles, Mockito, and Java unit tests. The goal is to pinpoint **which expression is `null` at what moment**, find the exact reason instead of mechanically adding `lenient()` or `RETURNS_DEEP_STUBS`, and write tests resilient to refactoring.

> **First rule:** identify **which expression is actually `null`**. Never conclude "Mockito is broken" just because the stack trace contains `NullPointerException`. Check initialization, stubbing, arguments, execution flow, and nullability contracts.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish a **`null` mock/port** from a **`null` value returned by a mock**.
2. Read stack traces and Java 17's Helpful NullPointerException messages to locate the failing expression.
3. Initialize mocks in the right JUnit Jupiter lifecycle using `@ExtendWith(MockitoExtension.class)`.
4. Understand the limits of `@Mock`, `@InjectMocks`, `Mockito.mock(...)`, and `MockitoAnnotations.openMocks(...)`.
5. Stub the exact method responses used by the SUT, including DTOs, `Optional`, and exceptions.
6. Identify non-matching stubbing due to different IDs, wrong matchers, or the SUT using a different mock instance.
7. Avoid NPEs from running real methods on a `spy` when using `when(spy.method())`.
8. Distinguish failures occurring in **Arrange**, **Act**, **Assert**, **Verify**, and async worker completion.
9. Avoid hiding bugs with deep stubs, `RETURNS_SMART_NULLS`, indiscriminate null checks, or relaxed strict stubbing.
10. Write tests demonstrating fixes, checking business outcomes and just-enough interactions.

## 2. An NPE Can Occur at Four Distinct Layers

| Null location | Typical expression | Cause | Diagnostic question |
| --- | --- | --- | --- |
| **SUT or dependency field** | `service.approve(...)`, `users.get(...)` | SUT/mock never created, missing dependency injection | Was this field initialized before Act? |
| **Mock return value** | `users.get(id).id()` | Mock exists yet method is unstubbed, defaulting to `null` | What does `users.get(id)` return for this exact ID? |
| **Link in a call chain** | `client.session().plans().price()` | Intermediate method returned `null` | Was every link stubbed, or should the port be simplified? |
| **Real behavior/side effect** | `when(spy.load())` | Spy ran real method during Arrange while state wasn't ready | Is the stack trace in setup or when calling the SUT? |

A fifth commonly confused case is **type-valid data missing a required field**, such as `new UserRecord("U-7", null)`. That is not "Mockito returning `null`" at the mock level, but invalid input data for business logic. It requires a validation contract and dedicated test.

### NPE Is Not Always the Final Symptom of the Bug

If a test enables `MockitoExtension` strict stubbing and calls a method with arguments differing from declared stubbing, Mockito may throw `PotentialStubbingProblem` **before** code dereferences `null`. If a stub goes unused, `UnnecessaryStubbingException` may be reported at test teardown. Both are helpful signals for finding the root cause and should not lead to automatically disabling strictness.

## 3. Visualizing the Lifecycle of a Mockito Unit Test

```mermaid
flowchart TD
    A["JUnit Jupiter creates test instance"] --> B{"Is MockitoExtension registered?"}
    B -- "Yes" --> C["@Mock fields initialized before @BeforeEach"]
    B -- "No" --> D["@Mock fields may remain null"]
    C --> E["@BeforeEach creates SUT and injects dependencies"]
    D --> E
    E --> F["Arrange: when needed, stub exact methods/arguments"]
    F --> G["Act: call REAL SUT method"]
    G --> H{"Is there an NPE?"}
    H -- "Yes" --> I["Identify null receiver, null return, spy, or chain"]
    H -- "No" --> J["Assert outcome and verify interactions"]
```

Note the ordering when using `MockitoExtension`: `@Mock` fields are prepared before `@BeforeEach` runs. Therefore, creating the service inside `@BeforeEach` is appropriate. Conversely, constructing the service **in a field initializer** before the extension populates mocks typically passes `null` into the constructor.

Without an extension, merely placing `@Mock` on a field does **not cause Java to instantiate the object**. You need `Mockito.mock(...)` or an explicit annotation-management mechanism.

## 4. End-to-End Example: Customer Profile Approval

We use Java 17 and JUnit 5. The real service fetches a profile from a store, queries an eligibility evaluation port, and sends a notice if approved.

### Domain Types

```java
record UserRecord(String id, String tier) {}

record EligibilityDecision(boolean accepted, String reason) {}

interface UserStore {
    UserRecord get(String userId);
}

interface EligibilityClient {
    EligibilityDecision evaluate(UserRecord user);
}

interface ApprovalNotice {
    void approved(String userId);
}

final class UserNotFoundException extends RuntimeException {
    UserNotFoundException(String userId) {
        super("Không tìm thấy hồ sơ: " + userId);
    }
}
```

In this design:

- `UserStore` is a dependency that may read a database.
- `EligibilityClient` may call an external evaluation service.
- `ApprovalNotice` emits an event/notification.
- The SUT is the class using these three dependencies to **make a business decision**.

The `record` types represent data, carry value-based `equals/hashCode`, and generally **do not need mocking**. In tests, the two I/O ports and the notice port are Mockito mocks; the service itself runs for real.

## 5. An NPE-Prone SUT: An Example to Diagnose

This code **deliberately lacks defensive guards**, used to show `null` sources clearly:

```java
final class FragileApprovalService {
    private final UserStore users;
    private final EligibilityClient eligibility;

    FragileApprovalService(
            UserStore users,
            EligibilityClient eligibility) {
        this.users = users;
        this.eligibility = eligibility;
    }

    boolean approve(String userId) {
        UserRecord user = users.get(userId);
        String actualId = user.id();
        if (!userId.equals(actualId)) {
            return false;
        }
        return eligibility.evaluate(user).accepted();
    }
}
```

Inspect each case in turn:

1. `users == null` → NPE right at `users.get(userId)`.
2. `users` is a real mock, **`users.get(userId)` returns `null`** → NPE at `user.id()`.
3. `eligibility == null` → NPE at `eligibility.evaluate(user)` after the profile read step.
4. `eligibility` is a real mock, **`evaluate(user)` returns `null`** → NPE at `.accepted()`.
5. `userId == null` while `user` is non-null → NPE at `userId.equals(actualId)`; that is an input validation bug.

Seeing a stack trace inside `FragileApprovalService.approve` is not enough to conclude whether the bug is in Mockito or production. You must know **which exact receiver or return value was `null`**.

### Equivalent Code That Produces Less Clear Errors

```java
return eligibility.evaluate(users.get(userId)).accepted();
```

Nesting three calls on one line makes debugging harder. Extracting local variables `user` and `decision` does not alter business behavior, yet makes stack traces, breakpoints, and inspected values far easier to read.

## 6. Mistake 1 — Uninitialized `@Mock` Fields

A broken test commonly looks like:

```java
import org.junit.jupiter.api.Test;
import org.mockito.Mock;

class MissingMockitoSetupTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    @Test
    void thisTestFailsWithNpe() {
        // Both fields are only annotated; no init mechanism exists.
        FragileApprovalService service =
                new FragileApprovalService(users, eligibility);

        service.approve("U-7");
    }
}
```

No `MockitoExtension`, no `MockitoAnnotations.openMocks(...)`, and no `mock(UserStore.class)`. Both fields keep their default `null` values. When `approve(...)` accesses `users.get(...)`, an NPE occurs **before stubbing is even involved**.

**Preferred fix for JUnit Jupiter:**

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class WithMockitoSetupTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    @Test
    void fieldsAreMocks() {
        org.junit.jupiter.api.Assertions.assertNotNull(users);
        org.junit.jupiter.api.Assertions.assertNotNull(eligibility);
    }
}
```

This snippet only proves annotations are managed. To test business rules, construct the real SUT, stub required responses, and assert outcomes.

**Note:** `@ExtendWith(MockitoExtension.class)` comes from `mockito-junit-jupiter`, not JUnit 4's `org.mockito.junit.MockitoJUnitRunner`. Do not mix JUnit 4 and Jupiter annotations without knowing which engine runs.

## 7. Mistake 2 — Initializing the SUT Too Early, Before `@Mock` Fields Are Ready

Even with `MockitoExtension` registered, this code can still fail:

```java
@ExtendWith(MockitoExtension.class)
class EarlyConstructionTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    // Field initializer runs when creating the test object,
    // BEFORE MockitoExtension initializes @Mock fields.
    FragileApprovalService service =
            new FragileApprovalService(users, eligibility);
}
```

`service` was constructed with two `null` references. `MockitoExtension` assigning mocks to `users`/`eligibility` **afterward** does not retroactively update the constructor references already stored inside `service`.

**Fix:**

```java
@ExtendWith(MockitoExtension.class)
class CorrectConstructionOrderTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    FragileApprovalService service;

    @BeforeEach
    void setUp() {
        service = new FragileApprovalService(users, eligibility);
    }
}
```

This snippet requires importing `org.junit.jupiter.api.BeforeEach`. `@BeforeEach` executes **after** `MockitoExtension` has prepared the mocks for that test run.

**Quick diagnosis:** place a breakpoint inside the SUT constructor and inspect parameters. If `@Mock` fields appear non-null inside the test method while the dependency stored inside the SUT is `null`, check **when the SUT is constructed**.

## 8. Proper SUT: Required Dependencies and Checked Null-Return Contracts

We move to a service version with explicit contracts. The guards here are **specific policies** of this example, not mandatory rules for every application:

```java
import java.util.Objects;

final class ApprovalService {
    private final UserStore users;
    private final EligibilityClient eligibility;
    private final ApprovalNotice notice;

    ApprovalService(
            UserStore users,
            EligibilityClient eligibility,
            ApprovalNotice notice) {
        this.users = Objects.requireNonNull(users, "users");
        this.eligibility =
                Objects.requireNonNull(eligibility, "eligibility");
        this.notice = Objects.requireNonNull(notice, "notice");
    }

    boolean approve(String userId) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException(
                    "Mã hồ sơ không hợp lệ");
        }

        UserRecord user = users.get(userId);
        if (user == null) {
            throw new UserNotFoundException(userId);
        }
        if (!userId.equals(user.id())) {
            throw new IllegalStateException(
                    "UserStore trả hồ sơ không khớp ID");
        }

        EligibilityDecision decision = eligibility.evaluate(user);
        if (decision == null) {
            throw new IllegalStateException(
                    "EligibilityClient trả null thay kết quả");
        }

        if (decision.accepted()) {
            notice.approved(userId);
            return true;
        }
        return false;
    }
}
```

Meaning of the three check groups:

- `Objects.requireNonNull(...)` in the constructor catches **missing injection** immediately when creating the service, instead of waiting for a deep business branch.
- `users.get(userId) == null` in this example means **profile not found**; that branch is permitted by the contract.
- `eligibility.evaluate(user) == null` is treated as a **dependency contract violation**; it does not pretend the profile was rejected.

This is a key point: **hitting `null` does not mean adding `if (x == null) return false`**. A `null` may be a valid result, a test configuration error, or an infrastructure contract violation. Proper handling depends on the data's role.

## 9. Proper JUnit Jupiter Fixture with `MockitoExtension`

This is the fixture class used for the complete tests in the following sections:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ApprovalServiceTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;
    @Mock ApprovalNotice notice;

    ApprovalService service;

    @BeforeEach
    void setUp() {
        service = new ApprovalService(users, eligibility, notice);
    }

    // Place the @Test methods from sections 10-12 inside this class.
}
```

**Do not** also add `MockitoAnnotations.openMocks(this)` in the same class when already using `MockitoExtension`. Managing the same annotations with two mechanisms simultaneously makes fixtures hard to reason about.

The tests below are **methods placed inside `ApprovalServiceTest`**, not standalone top-level code.

## 10. Success Test: Stub Both Responses Read by the SUT

```java
@Test
void duyetThanhCongKhiDuThongTinVaDuDieuKien() {
    UserRecord row = new UserRecord("U-7", "GOLD");

    when(users.get("U-7")).thenReturn(row);
    when(eligibility.evaluate(row))
            .thenReturn(new EligibilityDecision(true, "OK"));

    boolean actual = service.approve("U-7");

    assertTrue(actual);
    verify(users).get("U-7");
    verify(eligibility).evaluate(row);
    verify(notice).approved("U-7");
}
```

Here **both value-returning methods used by the SUT** have stubbing:

1. `users.get("U-7")` → non-null `UserRecord`.
2. `eligibility.evaluate(row)` → non-null `EligibilityDecision`.
3. `notice.approved("U-7")` is a `void` method on the mock: no `doNothing()` needed because Mockito defaults to doing nothing on ordinary `void` mocks.

The test asserts the business outcome `true`, not merely checking dependencies were called. Thus if the service always returned `false` despite approval, the test still fails.

### Legitimately Declined Test

```java
@Test
void khongDuDieuKienThiKhongGuiNotice() {
    UserRecord row = new UserRecord("U-7", "BASIC");
    when(users.get("U-7")).thenReturn(row);
    when(eligibility.evaluate(row))
            .thenReturn(new EligibilityDecision(false, "LOW_TIER"));

    assertFalse(service.approve("U-7"));
    verifyNoInteractions(notice);
}
```

This is an explicit **business rejection outcome**, unlike a mock accidentally returning `null`. A test must never rely on default `null` to stand in for `new EligibilityDecision(false, ...)`.

## 11. Not-Found Tests Differ from Missing-Stubbing Tests

If the `UserStore.get(...)` contract specifies returning `null` when not found, write the scenario **explicitly**:

```java
@Test
void hoSoKhongTonTaiThiBaoNotFoundVaKhongDanhGia() {
    when(users.get("U-404")).thenReturn(null);

    assertThrows(UserNotFoundException.class,
            () -> service.approve("U-404"));

    verify(users).get("U-404");
    verifyNoInteractions(eligibility, notice);
}
```

An unstubbed Mockito mock method returning a reference type **can also return `null` by default**. A not-found test might pass by accident even if the author **forgot to configure the scenario**. Even though `thenReturn(null)` looks redundant, it documents clearly that **not-found is expected per contract**.

If a project already uses `Optional<UserRecord>`, prefer returning `Optional.empty()`/`Optional.of(row)` per the port's API instead of substituting `null` for `Optional.empty()`.

### Invalid-Input Test

```java
@Test
void idRongThiKhongGoiDependency() {
    assertThrows(IllegalArgumentException.class,
            () -> service.approve("   "));

    verifyNoInteractions(users, eligibility, notice);
}
```

Do not stub `users` or `eligibility` in this test: the service must stop **before any I/O**. If you placed stubbings in `@BeforeEach`, Mockito strict stubbing could flag them as unused.

## 12. Mistake 3 — Mock Exists Yet Its Return Value Was Not Stubbed

A test may initialize both mocks properly:

```java
UserStore users = org.mockito.Mockito.mock(UserStore.class);
EligibilityClient eligibility =
        org.mockito.Mockito.mock(EligibilityClient.class);

UserRecord row = new UserRecord("U-7", "GOLD");
org.mockito.Mockito.when(users.get("U-7")).thenReturn(row);

FragileApprovalService fragile =
        new FragileApprovalService(users, eligibility);

// Did not stub eligibility.evaluate(row).
// Mockito's default answer usually returns null for EligibilityDecision.
fragile.approve("U-7"); // NPE at .accepted() on null.
```

**Diagnosis:** inspecting `users` and `eligibility` shows **both are non-null**. The NPE sits in the **return value** of `evaluate(row)`, not in the mock field.

**Fix:** stub the proper response:

```java
org.mockito.Mockito.when(eligibility.evaluate(row))
        .thenReturn(new EligibilityDecision(true, "OK"));

assertTrue(fragile.approve("U-7"));
```

In a complete test, place the stubbing **before calling `fragile.approve(...)`**. The two snippets above show one failing call followed by one fixed call; do not paste both verbatim into a single happy-path test, as the first NPE will halt execution.

### Do Not Stub a `void` Method Just Because You Saw an NPE

On a pure Mockito mock, an unstubbed `void send(...)` usually **executes no logic** and does not throw an NPE by itself. If a stack trace points inside a real `send(...)`, check whether you are calling a **real object, spy, default method, or delegate**, rather than assuming every unstubbed method returns a null object.

## 13. Mistake 4 — Right Method Name Stubbed, Wrong Arguments

Suppose the fixture constructs `new UserRecord("U-7", "GOLD")` yet the test stubs:

```java
when(eligibility.evaluate(
        new UserRecord("U-7", "SILVER")))
        .thenReturn(new EligibilityDecision(true, "OK"));
```

If the SUT passes `UserRecord("U-7", "GOLD")`, the stubbing above **does not match** because `record.equals(...)` compares both components by value. On a non-strict mock, the unstubbed return is `null`; `FragileApprovalService` dereferencing it throws an NPE.

**In `MockitoExtension` strict mode**, you may get `PotentialStubbingProblem` when an invocation uses different arguments than expected, or `UnnecessaryStubbingException` if the stub goes unused. Both are signals to check **actual arguments**, not reasons to disable strict mode.

### Proper Fix

Use **consistent data** across the repository and evaluation port:

```java
UserRecord row = new UserRecord("U-7", "GOLD");
when(users.get("U-7")).thenReturn(row);
when(eligibility.evaluate(row))
        .thenReturn(new EligibilityDecision(true, "OK"));
```

Do not fix by replacing everything with `any()` without checking whether tier or user ID actually matters to the business rules.

### Argument-Mismatch Debugging Sequence

1. Verify the SUT calls the exact mock instance.
2. Compare **expected and actual** values per parameter.
3. Check DTO `equals(...)`: records compare by value; plain classes may compare by reference.
4. Check whether matchers accept `null`/the real value type.
5. Check whether strict stubbing reports mismatch or unused stubbing.
6. Only relax matchers if the contract does not require exact values.

## 14. Matchers Can Indirectly Cause `null`

Mockito provides matchers such as:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.nullable;
```

Meanings to remember:

| Matcher | What does it match in modern Mockito? | Note |
| --- | --- | --- |
| `eq("U-7")` | Value equal to `"U-7"` | Guards specific input |
| `any()` | Any object, including `null` | Too broad if ID matters |
| `anyString()` | Non-null `String` | **Does not match `null`** |
| `any(UserRecord.class)` | Non-null instance of `UserRecord` | Does not match `null` |
| `nullable(UserRecord.class)` | Matching instance or `null` | Use only if contract permits `null` |
| `isNull()` | Strictly `null` | Tests intentional `null` input branches |

Therefore, code like:

```java
when(eligibility.evaluate(any(UserRecord.class)))
        .thenReturn(new EligibilityDecision(true, "OK"));
```

**does not** mean stubbing will match if the SUT actually passes `null`. If `UserStore` was unstubbed, it may return `null`, the SUT may forward `null` to `eligibility`, and typed matcher `any(UserRecord.class)` will not match.

A wrong fix is switching to `any()` so the test turns green. The right fix is **asking why the SUT had `UserRecord == null`**, then picking the proper found/not-found scenario.

When using multiple argument matchers inside a single Mockito `when(...)`/`verify(...)`, use matchers for **all parameters**:

```java
// Standalone example interface:
interface AccountLookup {
    UserRecord find(String tenant, String userId);
}

when(lookup.find(eq("tenant-vn"), anyString()))
        .thenReturn(new UserRecord("U-7", "GOLD"));
```

This assumes `lookup` is a declared `AccountLookup` mock; it demonstrates the matcher rule and is not part of `ApprovalServiceTest`.

## 15. Mistake 5 — Stubbed One Mock, Yet the SUT Uses Another Instance

A test might configure one mock properly yet inject a **different mock**:

```java
UserStore stubbed = mock(UserStore.class);
UserStore injected = mock(UserStore.class);
EligibilityClient eligibility = mock(EligibilityClient.class);

when(stubbed.get("U-7"))
        .thenReturn(new UserRecord("U-7", "GOLD"));

FragileApprovalService service =
        new FragileApprovalService(injected, eligibility);

// service uses injected, while stubbing sits on stubbed.
// injected.get("U-7") returns null by default.
```

**The cause does not lie in `thenReturn(...)`.** Stubbing was recorded on a mock object **other than** the one the SUT uses.

Another variant:

```java
class WrongInstanceFixture {
    @Mock UserStore users;

    @BeforeEach
    void setUp() {
        // Doing this creates another object and ignores the @Mock field:
        UserStore users = mock(UserStore.class);
        // Local 'users' shadows field this.users.
    }
}
```

The snippet above illustrates **variable shadowing**, not a complete test. Never reuse the same name for a mock field and local variable when that obscures where dependencies come from.

### How to Diagnose

Set a breakpoint in the SUT constructor; compare `this.users` with the stubbed mock. If needed, use `assertSame(...)` in the fixture or injection seam to verify **identical references**. Do not put internal identity checks in every business test once constructor injection is clear.

## 16. Mistake 6 — `@InjectMocks` Does Not Replace Full Dependency Injection

Mockito's `@InjectMocks` attempts to instantiate or inject mocks/spies into an SUT field via constructor/setter/field injection following framework rules. It is **not** a Spring container, does not automatically create every dependency in an application graph, and does not guarantee required constructor parameters are satisfied.

An easy-to-break example:

```java
@ExtendWith(MockitoExtension.class)
class PartialInjectionTest {
    @Mock UserStore users;
    // Missing @Mock EligibilityClient eligibility;
    // Missing @Mock ApprovalNotice notice;

    @InjectMocks ApprovalService service;
}
```

Depending on constructors and instantiation behavior, Mockito may pass `null` for parameters without matching mocks; in `ApprovalService` with `Objects.requireNonNull(...)`, SUT creation fails immediately. In classes lacking constructor guards, errors may surface only when hitting a branch using the missing dependency.

**Do not fix by removing `requireNonNull`** to silence initialization failures. It is catching a genuine test configuration error.

### Less Surprising Style for an SUT with Three Dependencies

```java
@ExtendWith(MockitoExtension.class)
class ExplicitConstructorTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;
    @Mock ApprovalNotice notice;

    ApprovalService service;

    @BeforeEach
    void setUp() {
        service = new ApprovalService(users, eligibility, notice);
    }
}
```

Explicit constructor injection shows **which dependencies are required**. `@InjectMocks` remains handy in certain tests, yet understand it is a Mockito convenience, not a guarantee every collaborator was injected.

**Watch out for multiple dependencies of the same type:** when two fields share the same interface, type/name matching can be fragile. If tests depend on implicit field/bean names, refactoring easily causes mis-injection. Explicit constructors and distinctly named ports are usually better.

## 17. Without the Extension: `openMocks` Needs an Explicit Lifecycle

Not every setup registers `MockitoExtension`. When managing annotations manually:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.MockitoAnnotations;

class ManualMockitoLifecycleTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    private AutoCloseable mocks;
    private FragileApprovalService service;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
        service = new FragileApprovalService(users, eligibility);
    }

    @AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }
}
```

`openMocks(this)` initializes mock annotations on the test instance, and the `AutoCloseable` must be closed in the proper lifecycle. The snippet above only shows setup/cleanup; a full unit test also needs stubbing and assertions as shown earlier.

If **annotations are unnecessary**, instantiate directly:

```java
UserStore users = mock(UserStore.class);
EligibilityClient eligibility = mock(EligibilityClient.class);
```

Do not mix `MockitoExtension` **and** `openMocks(this)` haphazardly: you can cause fields to be recreated while the SUT holds old instances, making stubbing and injection confusing.

## 18. Mistake 7 — Chained Calls: An Intermediate Link Returns `null`

An SDK API may have a call chain:

```java
record PriceResult(long amountMinor) {}

interface RateClient {
    ZoneRoutes routes();
}

interface ZoneRoutes {
    ZoneRate forZone(String zone);
}

interface ZoneRate {
    PriceResult quote(int packages);
}
```

If you only write:

```java
RateClient client = mock(RateClient.class);
long price = client.routes()
        .forZone("HCM")
        .quote(2)
        .amountMinor();
```

then an unstubbed `client.routes()` typically returns `null`. The NPE hits at `.forZone("HCM")`, not because `quote(2)` lacked a value.

### Declaring Each Link Properly

```java
RateClient client = mock(RateClient.class);
ZoneRoutes routes = mock(ZoneRoutes.class);
ZoneRate rate = mock(ZoneRate.class);

when(client.routes()).thenReturn(routes);
when(routes.forZone("HCM")).thenReturn(rate);
when(rate.quote(2))
        .thenReturn(new PriceResult(20_000L));
```

**This is the right stubbing fix**, yet if a business service knows about multiple SDK layers, tests remain fragile when the API evolves. A more durable design is injecting a single simple port:

```java
interface ShippingQuotePort {
    PriceResult quoteFor(String zone, int packages);
}
```

Service tests can now stub one `quoteFor("HCM", 2)` call returning a real record. A dedicated adapter owns the `routes().forZone().quote()` chain and is tested at the adapter level.

## 19. Does `RETURNS_DEEP_STUBS` Cure NPEs?

Mockito offers:

```java
import static org.mockito.Answers.RETURNS_DEEP_STUBS;

RateClient client =
        mock(RateClient.class, RETURNS_DEEP_STUBS);

when(client.routes().forZone("HCM").quote(2))
        .thenReturn(new PriceResult(20_000L));
```

Deep stubs can create intermediate mocks for **mockable** return types, saving you from constructing `ZoneRoutes` and `ZoneRate` manually. However:

1. It **does not fix** an SUT receiving a `null` dependency field.
2. It **does not automatically supply** valid business values for primitives/`String`/DTOs.
3. It has limitations with return types like `Optional`, unmockable types, and complex generic signatures.
4. It couples tests to the SDK's **internal call chain**.
5. It can hide missing stubbing that tests ought to catch via assertions.

**Do not apply `RETURNS_DEEP_STUBS` to every mock just to dodge NPEs.** In service unit tests, ask why the service knows multi-level collaborator details instead of talking to one port.

### `RETURNS_SMART_NULLS` Is for Diagnostics, Not a Business Solution

`RETURNS_SMART_NULLS` can produce clearer failure messages in some cases where an unstubbed reference-returning method returns a `SmartNull`. It **does not** work for every return type and does not guarantee avoiding NPEs.

Example configuration:

```java
import static org.mockito.Answers.RETURNS_SMART_NULLS;

EligibilityClient eligibility =
        mock(EligibilityClient.class, RETURNS_SMART_NULLS);
```

When debugging an unstubbed reference, this configuration helps pinpoint the originating call. Yet the final fix remains **stubbing the right response or fixing dependency structure**, never relying on `SmartNull` as real domain data.

## 20. Spies: NPE Appears Right During Arrange

With a pure Mockito **mock**, `when(mock.load()).thenReturn(value)` normally does not run any real implementation. With a **spy**, however, the call inside `when(spy.load())` can run the real method while configuring stubbing:

```java
class LocalCache {
    private java.util.Map<String, String> entries;

    String load(String key) {
        return entries.get(key); // entries uninitialized -> NPE.
    }
}
```

Error-causing example:

```java
LocalCache spyCache = spy(new LocalCache());

// WRONG for a spy with a dangerous real method:
when(spyCache.load("A")).thenReturn("VALUE");
```

The error throws in **Arrange**, even though the SUT has not been called yet. For spies, use syntax that avoids running real methods during declaration:

```java
LocalCache spyCache = spy(new LocalCache());
doReturn("VALUE").when(spyCache).load("A");
```

These snippets need static imports `spy`, `when`, `doReturn` from `org.mockito.Mockito`. This is an illustrative scenario for learning spy stubbing mechanics; in real production/test code, prefer fixing `LocalCache` to maintain valid state or mocking an **external dependency** rather than spying an uninitialized object.

### Why Do Spies Easily Make Tests Brittle?

Spies run real methods by default for unstubbed calls. If real methods touch databases, filesystems, networks, or uninitialized fields, they cause unexpected side effects/NPEs. Use spies only when you **genuinely need to test partial real behavior**, never as a general fix for `null`.

## 21. Spring: `@Mock` Does Not Automatically Replace Beans in `ApplicationContext`

A common mistake in Spring tests:

```java
@SpringBootTest
class ApprovalSpringTest {
    @Autowired ApprovalService service;
    @Mock EligibilityClient eligibility;
}
```

The snippet above is an **illustrative outline**, requiring imports and appropriate Spring Boot context configuration. Mockito's `@Mock` creates a mock for the **test fixture** if annotations are initialized; it **does not replace** the `EligibilityClient` Spring already injected into `ApprovalService`.

If the Spring context wired `ApprovalService` with a real `EligibilityClient` bean or another bean, stubbing `eligibility` in the test may have **zero effect** on the service. If the context lacks a bean, Spring usually fails context startup; if constructors allow null or logic constructs objects manually, an NPE can appear later.

### Choose the Right Mechanism for Your Version

| Environment | Proper way when mocking a **Spring bean** |
| --- | --- |
| Pure JUnit 5 unit test | `@Mock` + `MockitoExtension`; construct SUT via constructor |
| Spring Framework 6.2+ / supported Boot | `@MockitoBean` from Spring TestContext |
| Legacy Spring Boot 3.x projects | May still use Spring Boot's `@MockBean` |
| Spring Boot 4.x | Use `@MockitoBean`/`@MockitoSpyBean`; old Boot annotations were removed |

Never equate `@MockitoBean` with `@Mock`. With `@MockitoBean`, Spring TestContext manages **bean overrides** when building the context; with `@Mock`, Mockito manages a **test field or parameter**.

**Debugging workflow:** if the test stubbed properly yet the service still calls the real bean, confirm **which context** the service came from, which bean name/qualifier was injected, whether multiple beans share the type, and whether your override annotation matches your framework version.

## 22. Asynchronous Code: NPE Occurs Inside the Worker Rather Than at the Call Site

When an SUT returns `CompletableFuture<T>`, the method may return immediately while a worker keeps executing. If the worker dereferences `null`, the test does not necessarily receive the NPE directly on `service.runAsync()`.

Example:

```java
CompletableFuture<Boolean> future =
        CompletableFuture.supplyAsync(
                () -> eligibility.evaluate(row).accepted(),
                executor);
```

If `eligibility.evaluate(row)` returns `null`, the supplier throws an NPE, and `future` normally **completes exceptionally**. When the test calls:

```java
ExecutionException failure = assertThrows(
        ExecutionException.class,
        () -> future.get(5, TimeUnit.SECONDS));

assertInstanceOf(
        NullPointerException.class,
        failure.getCause());
```

then `ExecutionException.getCause()` points to the root error. This snippet needs `CompletableFuture`, `ExecutionException`, `TimeUnit`, and JUnit assertions imported.

**Never use `Thread.sleep(200)` then `verify(...)`** to fix an async NPE. Use `get(timeout)`, latches, or proper completion signals, read the worker's cause, and clean up executors after tests. If a `@Mock`/static mock has thread-confined scope, also verify the worker actually accesses the right object/scope.

## 23. Java 17's Helpful NullPointerException: How to Read the Message

On modern Java, NPE stack traces normally explain which expression was `null`, for example (**illustrative**):

```text
java.lang.NullPointerException:
  Cannot invoke "EligibilityDecision.accepted()"
  because the return value of "EligibilityClient.evaluate(UserRecord)" is null
    at FragileApprovalService.approve(FragileApprovalService.java:18)
```

This message tells you **`EligibilityClient.evaluate(...)` returned `null`**, not that the `eligibility` variable itself is `null`.

When a dependency field was not injected, the message looks closer to:

```text
java.lang.NullPointerException:
  Cannot invoke "UserStore.get(String)"
  because "this.users" is null
    at FragileApprovalService.approve(FragileApprovalService.java:13)
```

**Two messages point to two different fixes:**

- `this.users is null` → check constructor, `@Mock` initialization, `@BeforeEach`, `@InjectMocks`.
- `return value of evaluate(...) is null` → check `when(...).thenReturn(...)`, argument matching, mock instance, and return contract.

Exact message formatting depends on JDK, compilation options, source expressions, and VM flags; **never write tests asserting verbatim JVM NPE text**. In business tests, prefer asserting exception types and **application-defined** codes/messages.

### Always Look at the First Frame Owned by Your Code

Stack traces traverse JUnit, Mockito, Spring, or proxies. Find the first frame inside your SUT/adapter/fixture, then check:

1. Is the failing line in **Arrange or Act**?
2. Which object is the invocation receiver?
3. Is it a mock?
4. If the mock is non-null, what did the called method return?
5. Did the test configure the right arguments/instance?

Do not read only the bottom line of a stack trace and start editing unrelated dependencies.

## 24. Decision Flow When Encountering an NPE in Mockito Tests

```mermaid
flowchart TD
    A["Test throws NPE"] --> B{"Which phase had the NPE?"}
    B -- "Arrange / when(spy.method())" --> C["Check spy calling real method; consider doReturn"]
    B -- "Constructor / @BeforeEach" --> D{"Is a mock field or parameter null?"}
    D -- "Yes" --> E["Register MockitoExtension; create SUT after init; pass all dependencies"]
    D -- "No" --> F["Check @InjectMocks, constructor, wrong instance"]
    B -- "Act inside SUT" --> G{"Null receiver field or null return value?"}
    G -- "Null field" --> E
    G -- "Null return" --> H{"Right method, arguments, and mock instance?"}
    H -- "No" --> I["Fix stubbing/matcher/injection"]
    H -- "Yes, unstubbed" --> J["Stub value per contract or test not-found explicitly"]
    B -- "Async worker" --> K["Await Future.get(timeout); inspect cause; check executor"]
    I --> L["Re-run behavior test with assertions"]
    J --> L
    E --> L
    F --> L
    C --> L
    K --> L
```

The flowchart prioritizes **isolating the `null` source** before picking a fix. If an NPE occurs when the SUT processes genuinely invalid input, the test may need to check production validation rather than adding stubbing.

## 25. Quick Diagnostic Table

| Symptom | Common cause | How to verify | Fix direction |
| --- | --- | --- | --- |
| `this.users is null` | `@Mock` uninitialized | Assert field/constructor arg | `MockitoExtension` or `mock(...)` |
| `this.users is null` even with mock fields on test | SUT created too early | Check field initializer/`@BeforeEach` | Create SUT after mock init |
| Constructor throws `NullPointerException: eligibility` | Missing required dependency | Check `@InjectMocks`/constructor | Inject all mocks or use explicit constructor |
| `Cannot invoke ... because return value ... is null` | Mock method unstubbed | Check `when(...)` | Stub proper value |
| Same method, different ID | Stubbing mismatch | Compare arguments | Fix bug or exact `eq(...)` |
| `PotentialStubbingProblem` | Invocation differs from stubbing in strict mode | Read mismatch | Keep strictness, fix stub/actual |
| `UnnecessaryStubbingException` | Unused stub | Check branch/fixture | Stub inside the test that needs it |
| `get(...).name()` throws NPE | `get(...)` returned `null` | Breakpoint at return | Handle not-found or stub properly |
| `client.routes().forZone(...)` throws NPE | Intermediate link unstubbed | Check `routes()` | Stub links or extract simpler port |
| `when(spy.method())` throws immediately | Real method ran during setup | Read Arrange stack trace | `doReturn(...)` or redesign |
| Mock stubbed yet service calls real code | Wrong instance or another Spring bean | Check constructor/beans | Inject right mock / bean override |
| `anyString()` misses `null` | Matcher rejects `null` | Compare actual args | Fix null source; use `isNull/nullable` only if contract allows |
| NPE wrapped in `ExecutionException` | Async worker failed | Inspect `getCause()` | Await future, fix stubbing/state |
| `NotAMockException` on verify | Verifying real object/proxy, not mock | Inspect object/`Mockito.mockingDetails` | Verify right mock, check AOP |
| Test passes yet behavior is wrong | Mock default values masked missing setup | Assert concrete outputs | Stub explicitly, assert domain outcome |

**Do not treat this table as a substitute for the stack trace.** Multiple symptoms can occur together: for instance, missing stubbing because the SUT used another mock, or two dependencies of the same type injected in swapped order.

## 26. Distinguishing Mockito Errors from Real NPEs

Several Mockito exceptions help diagnose misconfiguration:

- `InvalidUseOfMatchersException`: mixing matchers with literals in the same invocation or calling matchers in the wrong place.
- `PotentialStubbingProblem`: actual call conflicts with strict stubbing.
- `UnnecessaryStubbingException`: stubbing recorded yet unused.
- `UnfinishedStubbingException`: started `when(...)` without completing configuration, or invalid nested stubbing.
- `WrongTypeOfReturnValue`: stubbed a value incompatible with the return type, or misused stubbing in certain cases.
- `NotAMockException`: calling a mock-only operation on an object that is not a Mockito mock.

**These errors are not `NullPointerException`**, even though all of them can stem from poorly designed fixtures or misusing the API.

`InvalidUseOfMatchersException` example:

```java
// WRONG if lookup is a Mockito mock:
when(lookup.find("tenant-vn", anyString()))
        .thenReturn(new UserRecord("U-7", "GOLD"));

// RIGHT: both arguments use matchers:
when(lookup.find(eq("tenant-vn"), anyString()))
        .thenReturn(new UserRecord("U-7", "GOLD"));
```

`lookup` here is the `AccountLookup` mock introduced in section 14. Never catch these exceptions and return `null` inside a fixture, as that merely **turns a configuration error into a more confusing NPE**.

### Read the Root Cause Instead of Fixing by Surface Exception

In Spring tests or `CompletableFuture`, an NPE may sit inside `BeanCreationException`, `CompletionException`, or `ExecutionException`. Follow the `getCause()`/stack trace chain down to the frame in your own code. Avoid swallowing exceptions in `catch (Exception ignored)` because that can make tests pass falsely.

## 27. Use Diagnostic Assertions Sparingly, Do Not Turn Them into Pointless Tests

When suspecting lifecycle issues, you can temporarily add:

```java
assertNotNull(users, "UserStore mock is not initialized");
assertNotNull(eligibility, "EligibilityClient mock is not initialized");
assertNotNull(service, "SUT is not created");
```

Yet these three lines **do not prove the service works**. They are **debugging assertions**, not substitutes for:

```java
assertTrue(service.approve("U-7"));
verify(notice).approved("U-7");
```

Similarly, you can check whether an object is a Mockito mock:

```java
boolean isMockitoMock =
        org.mockito.Mockito.mockingDetails(users).isMock();
```

This method only returns info about the object passed in; it **does not confirm** the SUT uses that exact object, nor that all methods are stubbed. When the SUT uses the wrong dependency, verify the **injected instance**, not just annotations.

When debugging an interaction, `ArgumentCaptor` or `verify(users).get("U-7")` helps inspect actual arguments. Still, prioritize asserting **business behavior** and verifying only key calls, avoiding locking tests to every internal step.

## 28. When Should Production Be Fixed Instead of the Test?

Not every NPE is a fixture error:

| Situation | Priority |
| --- | --- |
| SUT receives `null` for required dependency | Fix test injection; production constructor should fail fast |
| Mock returns `null` because happy path was unstubbed | Fix Arrange per contract |
| SUT passes wrong ID causing stubbing mismatch | **Fix SUT logic**, do not widen matchers to mask bug |
| Repository API defines `null` = not-found | SUT must handle not-found per contract |
| `Optional<T>` API returns raw `null` | Fix adapter/contract; do not equate with `Optional.empty()` |
| SUT dereferences fields on corrupt data | Add validation or domain error representation |
| Spy calls real method while object isn't ready | Avoid spy, fix state, or use `doReturn` at setup |
| SUT does `new Client(...)` internally instead of using injected mock | Improve design with ports/factories where possible |
| Worker reads unsynchronized shared state | Fix concurrency/visibility and test with completion signals |

**The hardest discipline is not masking real bugs with overly broad stubbing.** If the SUT passes `null` into `eligibility.evaluate(...)` because it skipped profile validation, changing the matcher to `any()` to return `approved=true` makes the test green while hiding a business violation.

Before every fix, ask yourself: **did `null` appear because the mock wasn't prepared, or because production should never have produced that value?**

## 29. Anti-Patterns: "Fixes" for NPEs That Make Tests Untrustworthy

| Wrong approach | Why it is dangerous | Alternative |
| --- | --- | --- |
| Adding `lenient()` to every stubbing | Hides mismatches/unused stubs; does not initialize null mocks | Fix fixture and arguments |
| Enabling `RETURNS_DEEP_STUBS` for all mocks | Hides chains, increases coupling; fails to supply domain values | Mock top-level port, stub proper values |
| Using `any()` for every parameter | Hides wrong IDs/tiers or invalid null data | Specific matchers, check actual args |
| Removing `Objects.requireNonNull` in constructor | Delays missing DI errors deeper into runtime | Inject all collaborators, keep fail-fast |
| `catch (NullPointerException) { return false; }` | Turns programming/infra bugs into business rejections | Classify errors at appropriate boundaries |
| Returning empty mock objects without asserting fields | Can pass despite corrupted data | Use real records/DTOs with concrete values |
| Using `spy(realHttpClient)` to avoid mocking | Real method may hit the network | Introduce port or stub HTTP in adapter tests |
| Calling `Mockito.reset(mock)` between Act and Verify | Wipes interaction history, hides calls | Fresh fixture per test |
| Mixing `MockitoExtension` and `openMocks` uncontrolled | Can spawn new mock instances | Pick one lifecycle mechanism |
| Initializing SUT in field initializer before mock fields exist | Constructor retains null dependencies | Create SUT in `@BeforeEach` |
| Stubbing mock field while SUT calls another instance | Stubbing is never used | Check constructor injection |
| Seeing `ExecutionException` and increasing sleep | Ignores real worker failure | Inspect `getCause()` after `get(timeout)` |
| Turning off strict stubbing suite-wide | Loses misconfiguration signals | Fix individual stubbings per test |
| Only calling `assertNotNull(mock)` and treating test as green | Protects no business behavior | Assert outcomes and key side effects |

**A good test should fail for wrong business decisions**, not unclear lifecycles or undefined stub data; at the same time, it must never turn green by hiding a real bug.

## 30. Exercise 1 — Isolating the NPE Source

Using `FragileApprovalService` from section 5, analyze these fixtures:

### A. Uninitialized Mock Fields

```java
@Mock UserStore users;
@Mock EligibilityClient eligibility;

FragileApprovalService service =
        new FragileApprovalService(users, eligibility);
```

There is no extension, and both fields are used immediately in the initializer.

**Task:** point out two reasons the SUT can end up holding `null`, add `@ExtendWith(MockitoExtension.class)`, and move SUT creation into `@BeforeEach`.

### B. Right Mock Yet Missing Return Value

```java
when(users.get("U-7"))
        .thenReturn(new UserRecord("U-7", "GOLD"));

// Did not stub eligibility.evaluate(...).
FragileApprovalService service =
        new FragileApprovalService(users, eligibility);
```

**Task:** predict which expression throws the NPE; stub a valid `EligibilityDecision`, assert `true` when approved and `false` when declined.

### C. Stubbed with Wrong Argument

```java
when(users.get("U-7"))
        .thenReturn(new UserRecord("U-7", "GOLD"));
when(eligibility.evaluate(
        new UserRecord("U-7", "SILVER")))
        .thenReturn(new EligibilityDecision(true, "OK"));
```

**Task:** compare expected vs. actual, explain why stubbing does not match and why strict Mockito may report an error other than NPE. Fix the **argument data**, rather than switching blindly to `any()`.

### D. Spy Running Real Method

```java
LocalCache cache = spy(new LocalCache());
when(cache.load("A")).thenReturn("READY");
```

**Task:** explain why the error happens during Arrange; switch to `doReturn("READY").when(cache).load("A")` and propose a design avoiding spying an object with invalid state.

## 31. Exercise 2 — Rewriting a Service and Tests Resilient to Refactoring

Suppose we have a coupon lookup system:

```java
record Coupon(String code, long discountMinor) {}

interface CouponRepository {
    Coupon find(String code);
}

interface CouponAudit {
    void applied(String code);
}
```

Design `CouponService.apply(code)` with the contract:

1. `code == null` or blank → `IllegalArgumentException` and **call no ports**.
2. Repository returns `null` → `CouponNotFoundException` (a custom domain exception), no audit.
3. Returns `Coupon` with negative discount → `IllegalStateException`, no audit.
4. Returns valid coupon → audit once and return discount.
5. Repository throws exception → do not record audit; preserve/map error per clear contract.

**Tests to implement:**

- Use `MockitoExtension` and construct SUT in `@BeforeEach`.
- Stub valid coupon using `when(repository.find("OFF-7")).thenReturn(new Coupon("OFF-7", 5_000L))`.
- Assert concrete outcome and verify `audit.applied("OFF-7")`.
- Explicitly stub `thenReturn(null)` for the not-found scenario.
- Test invalid input and `verifyNoInteractions(repository, audit)`.
- Test repository returning negative discount and throwing exception.
- Intentionally create one missing-stub test to observe Helpful NPE or domain guard error.
- Try stubbing one code yet calling another; read the mismatch message in strict mode.

Finally, change the internal validation implementation in `CouponService` while keeping the contract intact. Tests **should not** break just because internal helpers were renamed.

## 32. Checklist Before Marking an NPE Fixed

Check in sequence:

1. **Which phase failed?** Arrange, constructor, Act, Assert, Verify, or async worker?
2. **Which exact expression was `null`?** Field, return value, chain, DTO field?
3. If an `@Mock` field is null, were `MockitoExtension`/`openMocks` registered properly?
4. Was the SUT created **after** mock fields were initialized?
5. Did the constructor receive **all required collaborators**?
6. Did `@InjectMocks` leave a dependency unsupplied or mis-injected?
7. Is stubbing on the **exact mock instance** the SUT uses?
8. Do method name, arguments, matchers, and `equals(...)` match the real invocation?
9. Did someone accidentally use `anyString()`/`any(Type.class)` for a `null` value?
10. For methods returning DTOs/records, was a **valid value** stubbed before dereferencing?
11. For `Optional`, did you distinguish `Optional.empty()` from `null`?
12. For chains, did you identify **which link** returned null?
13. For spies, did `when(spy.method())` execute a real method during Arrange?
14. For Spring tests, did `@Mock` actually replace the bean in the context?
15. For async code, did you inspect the exception via future/cause after completion?
16. Are `PotentialStubbingProblem`/`UnnecessaryStubbingException` being masked by `lenient`?
17. Does the fix preserve business logic, rather than making the mock return "anything"?
18. Did you assert **outcomes and important side effects** after fixing, not just `assertNotNull(mock)`?
19. Does the test run independently without relying on execution order or state from other tests?
20. Does the fix reduce coupling so tests stay resilient to refactoring?

If you cannot answer the very first question — **which object/expression was null** — go back to the stack trace and initialization sites instead of guessing extra stubbing.

## 33. Summary

`NullPointerException` in Mockito unit tests usually stems from two distinct categories: **uninjected/uninitialized dependencies** and **mock methods returning `null` because they were unstubbed or mismatched**. Variants include constructing the SUT too early, `@InjectMocks` missing collaborators, spies running real methods in Arrange, unstubbed chain links, Spring beans not being fixture mocks, and exceptions inside asynchronous workers.

The sustainable fix is **identifying the exact null expression**, initializing mocks via a clear lifecycle, constructing the real SUT after dependencies are ready, stubbing responses **per contract**, using sufficiently precise matchers, and checking outcomes plus key side effects. `RETURNS_DEEP_STUBS`, `lenient()`, `any()`, or scattered null checks cannot replace finding the true cause.

Once you distinguish **missing injection**, **missing stubbing**, and **business bugs producing bad data**, you will resolve NPEs faster without turning tests into mock setups that merely "run green".
