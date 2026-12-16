# `NotAMockException` and `NullInsteadOfMockException`

## 1. Two Common Exceptions When Mockito Receives the Wrong Target

When using Mockito to isolate dependencies in Java unit tests, we commonly write:

~~~java
when(gateway.charge("ORD-1", 150_000L))
    .thenReturn(new Receipt("ORD-1", true));

Receipt result = service.pay("ORD-1", 150_000L);

assertTrue(result.accepted());
verify(gateway).charge("ORD-1", 150_000L);
~~~

Methods such as `verify(...)`, `reset(...)`, or certain Mockito mock-management APIs require **the target object to be a mock or spy managed by Mockito**. If a real Java object is mistakenly passed in, Mockito may throw `NotAMockException`. If `null` is passed to an API expecting a mock, a common case with `verify(null)` is `NullInsteadOfMockException`.

These two errors usually occur **in test code or test fixture initialization**, rather than necessarily pointing to a business logic bug. The actual cause may be:

- The test is calling `verify` on the **real service** instead of the mocked dependency.
- An `@Mock` field was never initialized because `MockitoExtension` or `MockitoAnnotations.openMocks(...)` was missing.
- The test passed the **return value of a method call** into `verify(...)` instead of the mock itself.
- The service received a different instance than the mock the test prepared.
- The test used the wrong annotation/import or mixed mock initialization mechanisms across frameworks.

In the **Troubleshooting** chapter of the module on **test doubles and Mockito**, this lesson shows how to accurately distinguish `NotAMockException` from `NullInsteadOfMockException`, reproduce the errors in JUnit 5 and Java 17 examples, trace the source of the bad reference, and fix tests without making them brittle during refactoring.

**Key insight:** when seeing an error from `verify(target)`, first ask **"What object is `target`, is it `null`, and was it actually created by Mockito?"**. Do not rush to add `any()` or `lenient()`, because neither fixes passing the wrong target object.

## 2. Distinguishing by the Object Passed to Mockito

| Situation | Object passed to `verify` | Typical error | Cause to inspect |
| --- | --- | --- | --- |
| `verify(new RealGateway())` | Real Java object, not a Mockito mock. | `NotAMockException`. | Verified real object by mistake; mock the collaborator or assert real behavior. |
| `verify(service)` with service created by `new` or `@InjectMocks` | Real SUT (*system under test*), not a mock. | `NotAMockException`. | Do not verify the service itself; test its outputs. |
| `verify(fakeRepository)` with hand-written in-memory fake | Stateful fake not created by Mockito. | `NotAMockException`. | Fakes normally use state assertions, not Mockito `verify`. |
| `verify(spyInstance)` | Mockito spy. | **Valid** when the spy was created via Mockito. | A spy is also a mock under Mockito's mechanism. |
| `verify(mockInstance)` | Valid Mockito mock. | Neither of these two errors; may face other verification errors. | If no invocation is found, check instance/arguments/timing. |
| `verify((Gateway) null)` | `null` reference. | `NullInsteadOfMockException`. | Mock field uninitialized, variable assigned null, or call returned null. |
| `verify(gateway.method())` | **Return value** of the method, not `gateway`. | `NullInsteadOfMockException` if returning `null`, or `NotAMockException` if returning a real object. | Wrong parentheses placement and target object. |

**Do not equate both errors** merely because both occur at the `verify(...)` line:

~~~text
                    verify(reference)
                            |
                reference == null ?
                    /           \
                  YES           NO
                   |             |
       NullInsteadOfMockException|
                                 v
                 Managed by Mockito?
                         /           \
                       YES           NO
                        |             |
                 Valid target    NotAMockException
                        |
                        v
            Matching invocation found?
                /                   \
               YES                 NO
               |                    |
            Succeeds        Verification error
                           (e.g., WantedButNotInvoked)
~~~

The diagram above is a **diagnostic workflow for standard `verify(reference)`**, not a formal catalog of every exception any Mockito API can throw. For instance, an invalid `when(real.method())` call is typically reported as `MissingMethodInvocationException`, not necessarily `NotAMockException`.

## 3. `NotAMockException`: Passing a Real Object to an API Expecting a Mock

### 3.1. A Minimal Example

~~~java
PaymentGateway realGateway = new LocalPaymentGateway();

verify(realGateway).charge("ORD-1", 150_000L);
~~~

Since `LocalPaymentGateway` is a real Java implementation, `verify(realGateway)` fails before Mockito can inspect any `charge(...)` call. The error does not mean the `charge` implementation is broken; simply **`realGateway` is not a Mockito mock**.

Some Mockito error messages phrase this roughly as "argument passed to verify is not a mock". **Do not write tests depending on exact full message text**, as phrasing and formatting can vary across Mockito versions.

### 3.2. Right Model: Real Service, Mocked Dependency

~~~java
PaymentGateway gateway = mock(PaymentGateway.class);
PaymentService service = new PaymentService(gateway);

when(gateway.charge("ORD-1", 150_000L))
    .thenReturn(new Receipt("ORD-1", true));

Receipt actual = service.pay("ORD-1", 150_000L);

assertEquals(new Receipt("ORD-1", true), actual);
verify(gateway).charge("ORD-1", 150_000L);
~~~

Here `service` runs **real logic**. `gateway` is the Mockito object isolating the external payment system, making `verify(gateway)` valid.

There is no need to mock `PaymentService` itself just to check it calls an internal method. When unit tests validate business responses, assert return values, exceptions, and important interactions with dependencies.

### 3.3. `@InjectMocks` Does Not Make the Service a Mock

In JUnit 5:

~~~java
@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {

    @Mock
    PaymentGateway gateway;

    @InjectMocks
    PaymentService service;

    // service is the REAL object under test.
}
~~~

`@InjectMocks` instructs Mockito to attempt creating/injecting matching mocks/spies into the target object. It **does not** turn the target object into a mock or spy. Therefore:

~~~java
// WRONG if service was only created via @InjectMocks:
verify(service).pay("ORD-1", 150_000L);

// RIGHT: assert outcome from service, verify collaborator.
verify(gateway).charge("ORD-1", 150_000L);
~~~

If there is a genuine reason to verify interactions on part of a real implementation, you can create an **explicit spy**. Yet a spy still lets real methods execute and can drag along I/O/side effects; it is not the default fix for every `NotAMockException`.

### 3.4. Fakes Are Not Mockito Mocks Either

A hand-written `InMemoryGateway` in tests can act as a **fake**:

~~~java
final class FakeGateway implements PaymentGateway {
    private final List<String> calls = new ArrayList<>();

    public Receipt charge(String id, long amountCents) {
        calls.add(id);
        return new Receipt(id, true);
    }

    List<String> calledIds() {
        return List.copyOf(calls);
    }
}
~~~

With this fake, checking `fake.calledIds()` or the fake's state makes sense. `verify(fake)` remains invalid unless the fake **is wrapped in a Mockito spy**, and the spy is the **exact instance passed to the service**.

### 3.5. Watch Out for `verify(mock.method())`

This is a syntax slip with real consequences:

~~~java
// WRONG: charge(...) executes first to compute the argument
// passed to verify(...).
verify(gateway.charge("ORD-1", 150_000L));
~~~

Java evaluates `gateway.charge(...)` **first**, then calls `verify(...)` with the **returned value**:

- If the return value is a real `Receipt`, `verify(receipt)` targets the wrong object → typically `NotAMockException`.
- If the method on the mock was unstubbed and returned `null`, `verify(null)` → `NullInsteadOfMockException`.
- Calling `charge(...)` inside the expression can also record an **extra invocation** on `gateway`, polluting interaction history.

Fix the parentheses:

~~~java
// RIGHT: verify receives the Mockito mock itself.
verify(gateway).charge("ORD-1", 150_000L);
~~~

Review tip: the method you want to check must appear **after `verify(mock)`**, never **inside the arguments of `verify(...)`**.

## 4. `NullInsteadOfMockException`: Why Is the Mock Reference `null`?

### 4.1. Uninitialized Local Variable

~~~java
PaymentGateway gateway = null;

verify(gateway).charge("ORD-1", 150_000L);
~~~

`verify(null)` has no mock instance to inspect, so Mockito throws `NullInsteadOfMockException`. This is a **null reference at the verification site**; there is no reason to alter `eq(...)` matchers or invocation counts.

### 4.2. `@Mock` Does Not Self-Initialize Just Because of the Annotation

The snippet below **lacks annotation processing**:

~~~java
class BrokenPaymentTest {

    @Mock
    PaymentGateway gateway;

    @Test
    void testPayment() {
        verify(gateway).charge("ORD-1", 150_000L);
    }
}
~~~

In a plain JUnit Jupiter test class, merely annotating `@Mock` does not guarantee Mockito initializes the field. Without `MockitoExtension` or `openMocks(...)`, `gateway` keeps Java's default reference field value: **`null`**.

Simplest fix for JUnit Jupiter:

~~~java
@ExtendWith(MockitoExtension.class)
class PaymentTest {

    @Mock
    PaymentGateway gateway;

    @Test
    void testPayment() {
        PaymentService service = new PaymentService(gateway);

        when(gateway.charge("ORD-1", 150_000L))
            .thenReturn(new Receipt("ORD-1", true));

        assertTrue(
            service.pay("ORD-1", 150_000L).accepted());

        verify(gateway).charge("ORD-1", 150_000L);
    }
}
~~~

**Check imports carefully**:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
~~~

`org.mockito.Mock` is Mockito's annotation; `org.mockito.junit.jupiter.MockitoExtension` manages lifecycle for JUnit Jupiter. `org.junit.Test` (JUnit 4) and `org.junit.jupiter.api.Test` (JUnit 5) are not the same annotation. Mixing JUnit 4's `@RunWith(MockitoJUnitRunner.class)` with Jupiter tests without understanding discovery/runners can also break fixtures.

### 4.3. Manual Initialization via `MockitoAnnotations.openMocks(...)`

When not using the extension, you can explicitly open a Mockito annotations session:

~~~java
class ManualMockitoInitTest {
    @Mock
    PaymentGateway gateway;

    private AutoCloseable mocks;

    @BeforeEach
    void open() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void close() throws Exception {
        mocks.close();
    }

    @Test
    void hasMock() {
        assertNotNull(gateway);
        assertTrue(Mockito.mockingDetails(gateway).isMock());
    }
}
~~~

This is a **test class outline**; when moving into a project, include the required imports and `PaymentGateway` definition. Be sure to retain the `AutoCloseable` and close it in `@AfterEach`, especially when scoped mock makers or related resources are involved. **Pick one consistent initialization mechanism**; do not routinely combine `MockitoExtension` and `openMocks(this)` on the same test instance, as it may recreate/re-inject mocks and obscure which instance is used.

### 4.4. A Mock May Exist Elsewhere While Your Verified Field Remains `null`

Example:

~~~java
class Fixture {
    @Mock
    PaymentGateway gateway;
}

Fixture fixture = new Fixture();
// Current test never ran openMocks(fixture).
verify(fixture.gateway).charge("ORD-1", 150_000L);
~~~

`MockitoExtension` processes mock annotations on the **extension-managed test instance**, not automatically inside every arbitrary holder object a test instantiates. An `@Mock` field inside a helper class can remain `null`.

If mocks are needed inside a holder, initialize annotations on that exact object, or even simpler:

~~~java
PaymentGateway gateway = mock(PaymentGateway.class);
Fixture fixture = new Fixture();
fixture.gateway = gateway;
~~~

For complex fixtures, constructor injection usually prevents "fields that look like mocks yet are actually null".

## 5. Step-by-Step Diagnosis Without Masking the Original Error

When a test reports one of these two exceptions, inspect in order:

### Step 1: Identify the Exact API and Argument Expression

Find lines like:

~~~java
verify(target).method();
verifyNoInteractions(target);
reset(target);
~~~

Then analyze `target`: is it a mock variable, a real service, a method return value, or a field pulled from a fixture? **Do not trust the variable name alone**; trace what object was assigned to it.

### Step 2: Check `null` First

~~~java
assertNotNull(gateway, "Gateway mock is not initialized");
~~~

If this assertion fails, check mock creation:

- Is `@ExtendWith(MockitoExtension.class)` present?
- Is the test using JUnit Jupiter or JUnit 4?
- Is `@Mock` from the right Mockito import?
- If using `openMocks(...)`, was it called on the **exact instance containing the annotations**?
- Did the test assign `null` after setup, or use an uninitialized holder?

**Do not call `verify` with null just to figure out where null came from.** Inspect the fixture where the object is created or assigned.

### Step 3: If Non-Null, Classify the Object

~~~java
Object target = gateway;

if (target == null) {
    throw new AssertionError("Mock target is null");
}

boolean isMockitoMock =
    Mockito.mockingDetails(target).isMock();
boolean isMockitoSpy =
    Mockito.mockingDetails(target).isSpy();
~~~

`mockingDetails(...)` is a helpful inspection tool: normal mocks have `isMock() == true`, normal spies have **both `isMock()` and `isSpy()` equal to `true`**. Real objects or hand-written fakes have `isMock() == false`.

`MockingDetails` APIs `getInvocations()` and `printInvocations()` help investigate **the history of the right mock**. Yet if `isMock() == false`, do not assume a real object has Mockito history to check.

### Step 4: Check Which Instance the Service Uses

~~~java
PaymentGateway intendedMock = mock(PaymentGateway.class);
PaymentService service =
    new PaymentService(intendedMock);
~~~

If the service received another gateway, such as `new LocalPaymentGateway()` or a bean from a Spring context, `verify(intendedMock)` is syntactically valid yet fails due to **zero invocations**. That is typically `WantedButNotInvoked`, not `NotAMockException`.

Inspect constructor injection, `@InjectMocks`, qualifiers, bean overrides, or factories used by the service. Do not fix **wrong instance** errors with broad matchers.

### Step 5: Verify Only After Act Completes

In asynchronous processing:

~~~java
CompletableFuture<Receipt> future =
    service.payAsync("ORD-1", 150_000L);

Receipt result = future.get(5, TimeUnit.SECONDS);
assertTrue(result.accepted());
verify(gateway).charge("ORD-1", 150_000L);
~~~

This is an **illustrative snippet for a service with `payAsync`**, not a method in the synchronous `PaymentService` class in the main example. If `verify` runs before the worker, the mock may be valid yet its interaction history lacks the expected call, causing a different verification error. **Do not call `Thread.sleep(...)` in place of a clear synchronization point.**

### Step 6: After Fixing This Exception, Re-Check the Contract

Making `verify(mock)` stop throwing an exception is **not enough to prove the test is right**. Keep checking:

- Does the test run the real service and assert the main outcome?
- Does stubbing use the right arguments/branches?
- Does every test have an isolated fixture, without shared `static` mocks?
- Does it verify only important business interactions rather than locking down implementation details?
- Does the real adapter need a separate integration test?

## 6. Complete Example: Java 17, JUnit 5, and Mockito

The example below contains tests that **deliberately trigger misuse exceptions inside `assertThrows`** to recognize them, followed by proper usage. In normal business testing, **never manufacture Mockito errors just to turn a test green**; deliberately wrong examples here are tool-diagnostic exercises.

### 6.1. Illustrative Maven Dependencies

For a project with compatible JUnit Platform/Surefire:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

These are pinned illustrative versions, **not a claim of being the latest releases**. Tests use Java 17 and require no Spring, database, HTTP server, or real network.

### 6.2. Self-Contained Test File

Create `src/test/java/demo/InvalidMockReferenceTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;
import org.mockito.exceptions.misusing.NotAMockException;
import org.mockito.exceptions.misusing.NullInsteadOfMockException;
import org.mockito.exceptions.verification.WantedButNotInvoked;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class InvalidMockReferenceTest {

    record Receipt(String orderId, boolean accepted) {}

    interface PaymentGateway {
        Receipt charge(String orderId, long amountCents);
    }

    // Real Java object; no network dependency.
    static final class LocalPaymentGateway
            implements PaymentGateway {
        @Override
        public Receipt charge(String orderId, long amountCents) {
            return new Receipt(orderId, true);
        }
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        Receipt pay(String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Dữ liệu thanh toán không hợp lệ");
            }
            return gateway.charge(orderId, amountCents);
        }
    }

    // Fixture not processed by Mockito when only doing "new Holder()".
    static final class UninitializedHolder {
        @Mock
        PaymentGateway gateway;
    }

    @Mock
    PaymentGateway gateway;

    @InjectMocks
    PaymentService service;

    @Test
    void verifyingRealObjectRaisesNotAMockException() {
        PaymentGateway real = new LocalPaymentGateway();

        assertFalse(mockingDetails(real).isMock());
        assertThrows(
            NotAMockException.class,
            () -> verify(real).charge("ORD-1", 150_000L));
    }

    @Test
    void verifyingRealServiceAlsoRaisesNotAMockException() {
        // @InjectMocks injects dependencies; it does not mock the SUT.
        assertNotNull(service);
        assertFalse(mockingDetails(service).isMock());

        assertThrows(
            NotAMockException.class,
            () -> verify(service).pay("ORD-1", 150_000L));
    }

    @Test
    void verifyingNullRaisesNullInsteadOfMockException() {
        PaymentGateway missing = null;

        assertThrows(
            NullInsteadOfMockException.class,
            () -> verify(missing).charge("ORD-1", 150_000L));
    }

    @Test
    void rawAnnotatedHolderIsNullUntilInitialized() {
        UninitializedHolder holder = new UninitializedHolder();

        assertNull(holder.gateway);
        assertThrows(
            NullInsteadOfMockException.class,
            () -> verify(holder.gateway)
                .charge("ORD-1", 150_000L));
    }

    @Test
    void openMocksInitializesAnnotationsOnTheCorrectHolder()
            throws Exception {

        UninitializedHolder holder = new UninitializedHolder();
        assertNull(holder.gateway);

        try (AutoCloseable registration =
                 MockitoAnnotations.openMocks(holder)) {

            assertNotNull(holder.gateway);
            assertTrue(mockingDetails(holder.gateway).isMock());

            holder.gateway.charge("ORD-2", 120_000L);
            verify(holder.gateway).charge("ORD-2", 120_000L);
        }
    }

    @Test
    void verifiesDependencyInsteadOfService() {
        Receipt expected = new Receipt("ORD-3", true);
        when(gateway.charge("ORD-3", 200_000L))
            .thenReturn(expected);

        // @InjectMocks provided the exact gateway mock to service.
        Receipt actual = service.pay("ORD-3", 200_000L);

        assertEquals(expected, actual);
        verify(gateway).charge("ORD-3", 200_000L);
    }

    @Test
    void verifyingReturnedRealValueIsWrongTarget() {
        Receipt expected = new Receipt("ORD-4", true);
        when(gateway.charge("ORD-4", 100_000L))
            .thenReturn(expected);

        Receipt returned = service.pay("ORD-4", 100_000L);
        assertEquals(expected, returned);

        // Returned value is not a Mockito mock.
        assertThrows(
            NotAMockException.class,
            () -> verify(returned));

        // The proper target is the dependency that received the call.
        verify(gateway).charge("ORD-4", 100_000L);
    }

    @Test
    void verifyingUnstubbedNullResultIsWrongTarget() {
        // Default answer for Receipt reference return type is null.
        Receipt returned = gateway.charge("ORD-5", 75_000L);
        assertNull(returned);

        assertThrows(
            NullInsteadOfMockException.class,
            () -> verify(returned));

        verify(gateway).charge("ORD-5", 75_000L);
    }

    @Test
    void spyIsAlsoAValidVerificationTarget() {
        PaymentGateway gatewaySpy = spy(new LocalPaymentGateway());

        assertTrue(mockingDetails(gatewaySpy).isMock());
        assertTrue(mockingDetails(gatewaySpy).isSpy());

        PaymentService withSpy = new PaymentService(gatewaySpy);
        assertEquals(
            new Receipt("ORD-6", true),
            withSpy.pay("ORD-6", 300_000L));

        verify(gatewaySpy).charge("ORD-6", 300_000L);
    }

    @Test
    void wrongButValidMockGivesWantedButNotInvoked() {
        PaymentGateway used = mock(PaymentGateway.class);
        PaymentGateway other = mock(PaymentGateway.class);

        PaymentService localService = new PaymentService(used);
        when(used.charge("ORD-7", 180_000L))
            .thenReturn(new Receipt("ORD-7", true));

        assertTrue(
            localService.pay("ORD-7", 180_000L).accepted());

        // "other" is still a valid mock, yet received no calls.
        assertThrows(
            WantedButNotInvoked.class,
            () -> verify(other).charge("ORD-7", 180_000L));

        verify(used).charge("ORD-7", 180_000L);
        verifyNoInteractions(other);
    }

    @Test
    void invalidInputStopsBeforeGatewayInvocation() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.pay(" ", 100_000L));

        verifyNoInteractions(gateway);
    }
}
~~~

The example has **eleven independent tests**. Several tests deliberately pass real objects or `null` to `verify(...)` inside `assertThrows` to demonstrate the exact exception types. The remaining tests show the fixes: initializing annotations in the right lifecycle, running the real service, verifying mock dependencies, distinguishing spies from real objects, and recognizing the **valid mock but wrong instance** case.

With Maven and Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=InvalidMockReferenceTest test
~~~

The **expected** result is `11 tests, 0 failures, 0 errors` in a compatible environment. This is an expectation from the design of the example code, **not a build result actually executed** when authoring the lesson.

## 7. Easy-to-Confuse Points When Reading Test Results

### 7.1. `@InjectMocks` Used Correctly Yet `verify(service)` Is Still Wrong

`@InjectMocks` lets Mockito supply dependencies to `service`. When the test calls `service.pay(...)`, real business code executes. There is no need for `verify(service)` to confirm you called the method from the test: the test **already called that method directly** in the Act step.

Instead:

~~~java
Receipt result = service.pay("ORD-3", 200_000L);

assertEquals(
    new Receipt("ORD-3", true), result);
verify(gateway).charge("ORD-3", 200_000L);
~~~

This protects both the **return value** and the **boundary interaction**. If the service is refactored while keeping the contract intact, the test stays meaningful.

### 7.2. `@Mock` Looks Valid Yet Remains `null`

In `rawAnnotatedHolderIsNullUntilInitialized`, `UninitializedHolder` is constructed with `new` without having its annotations processed. Having `@ExtendWith(MockitoExtension.class)` on the main test class does not automatically process every helper object instantiated later.

Test `openMocksInitializesAnnotationsOnTheCorrectHolder` shows you must call `openMocks(holder)` **on the holder itself** if you want `@Mock` fields inside the holder initialized.

For most small unit tests, it is better to place `@Mock` fields directly on the test class managed by `MockitoExtension`, or instantiate mocks explicitly with `mock(PaymentGateway.class)` in fixture helpers.

### 7.3. Return Values Are Not Mocks

If `gateway.charge(...)` returns a `Receipt`, calling:

~~~java
verify(gateway.charge("ORD-4", 100_000L));
~~~

is wrong because Mockito receives a `Receipt` instead of `PaymentGateway`. Even if `Receipt` is business-valid, it is still not a mock.

If `charge(...)` is unstubbed and returns `null`, that becomes the `NullInsteadOfMockException` case. Thus, **the exact same syntactic mistake can throw two different exceptions depending on the return value**.

### 7.4. Valid Mock That the Service Does Not Use

In `wrongButValidMockGivesWantedButNotInvoked`, both `used` and `other` are Mockito mocks, yet only `used` was passed into the service. `verify(other)` fails with a verification error like `WantedButNotInvoked`.

Do not "fix" it by creating a new mock or changing the matcher to `anyString()`. Confirm the test is verifying **the exact instance the service received**. This commonly happens with:

- The service instantiating its own collaborator via `new`.
- Having two mocks of the same interface in the fixture.
- `@InjectMocks` initializing at a different moment than expected.
- A Spring `@Autowired` service where the test only created a standalone Mockito `@Mock` field without overriding the bean in `ApplicationContext`.

With a Spring context, distinguish `org.mockito.Mock` from Spring Test's **bean override** mechanisms, such as `@MockitoBean` in supported Spring Framework versions. A standalone Mockito mock field does not automatically replace a bean injected by Spring.

## 8. How Do These Two Exceptions Differ from Other Mockito Errors?

| Exception or signal | Main symptom | How it differs from this lesson's two errors |
| --- | --- | --- |
| `NotAMockException` | API expecting a mock received a real/fake object or something not created by Mockito. | The problem is the **target object's kind**. |
| `NullInsteadOfMockException` | API expecting a mock received `null`, e.g., `verify(null)`. | The problem is a **missing reference**. |
| `WantedButNotInvoked` | Valid mock, yet the expected call was not observed. | Check **exact instance, Act ran, and arguments**. |
| `TooManyActualInvocations` | Call happened more times than `verify` expected. | Valid mock; the problem is **interaction count**. |
| `ArgumentsAreDifferent` or equivalent verification error | Call occurred on mock yet arguments mismatched. | The problem is **arguments**, not object kind. |
| `MissingMethodInvocationException` | Used `when(...)` on an expression that is not a valid mock method call, such as a real method. | A **stubbing setup** error, not necessarily `NotAMockException`. |
| `InvalidUseOfMatchersException` | Mixed matchers and literals in the same call or used matchers in the wrong context. | Fix matcher rules, do not swap the mock object. |
| `UnnecessaryStubbingException` | Stubbing declared yet unused under strict stubbing. | The mock exists; the problem is an **unused fixture stub**. |
| `NullPointerException` | May occur before Mockito validates targets, e.g., dereferencing a null field in other Java code. | Inspect the **throw site** and actual stack trace. |

Example:

~~~java
// Not a typical NotAMockException:
when(new LocalPaymentGateway()
    .charge("ORD-1", 100L))
    .thenReturn(new Receipt("ORD-1", true));
~~~

`when(...)` requires a **method invocation on a Mockito mock** to configure stubbing; with a real Java call, the error is usually reported as `MissingMethodInvocationException`. Do not lump every "wrong object" error under `NotAMockException` without reading the exact Mockito API that failed.

## 9. Concise Fix Workflow for a Pull Request

| Step | Question | Concrete action |
| --- | --- | --- |
| 1. Isolate | Did the error throw in `verify`, `reset`, `when`, or setup? | Read the stack trace and first test line entering Mockito. |
| 2. Check null | Is `target` currently `null`? | `assertNotNull(target)` near fixture; check `@Mock` lifecycle. |
| 3. Classify mock | Was `target` created by Mockito? | Check `mockingDetails(target).isMock()` after ruling out null. |
| 4. Check parentheses | Did someone write `verify(mock.method())`? | Change to `verify(mock).method()`. |
| 5. Check role | Are you verifying a real service, fake, or collaborator? | Assert service/fake state; only verify mocks/spies intentionally. |
| 6. Check instance | Did the SUT receive the exact mock target? | Inspect constructor injection, `@InjectMocks`, bean overrides. |
| 7. Check timing | Did the worker finish? | Await the appropriate future/latch before verifying. |
| 8. Check contract | Are outcome and exception assertions already enough? | Drop unneeded internal verifications; keep tests refactor-safe. |

### A Safe Diagnostic Helper

~~~java
static void describeMockReference(String label, Object value) {
    if (value == null) {
        System.out.println(label + ": null");
        return;
    }

    boolean mock = mockingDetails(value).isMock();
    boolean spy = mockingDetails(value).isSpy();

    System.out.println(label + ": type="
        + value.getClass().getName()
        + ", mock=" + mock
        + ", spy=" + spy);
}
~~~

This is a **diagnostic helper** requiring static import `org.mockito.Mockito.mockingDetails`, not a standalone test file. Use only in test environments and **never print secret dependency contents** to shared logs.

If `mock == true` yet `verify(...)` still sees no calls, the next thing to inspect is instance identity and invocation history—not searching further for a `NotAMockException` that no longer applies.

## 10. When Tests Rely on Static or Constructor Mocking

These two mechanisms **differ from verifying a normal mock instance**.

### Static Methods

For scoped static mocking, use the `MockedStatic<T>` API:

~~~java
try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {

    clock.when(LegacyClock::todayUtc)
        .thenReturn("2031-03-04");

    assertEquals(
        "2031-03-04",
        LegacyClock.todayUtc());

    clock.verify(LegacyClock::todayUtc);
}
~~~

This snippet illustrates usage with a `LegacyClock` class having static method `todayUtc()`, requiring appropriate class declarations and `MockedStatic` imports in the project; it is not part of the standalone example in section 6.

Do not call `verify(LegacyClock.class)` expecting Mockito to verify static invocations like an instance mock. `Class<LegacyClock>` is an ordinary `Class` object, not a Mockito-created mock. Moreover, scoped static mocking is generally **thread-scoped**, so a test thread opening a scope does not guarantee worker threads see the static stub.

### Constructor Interception

With `MockedConstruction<Client>`:

~~~java
try (MockedConstruction<LegacyClient> constructed =
         mockConstruction(LegacyClient.class)) {

    // Call real code that executes new LegacyClient().
    legacyService.run();

    assertEquals(1, constructed.constructed().size());
    LegacyClient clientMock =
        constructed.constructed().get(0);
    verify(clientMock).send();
}
~~~

This is a **structural outline**, requiring `LegacyClient`, `legacyService`, and corresponding imports. `constructed()` provides the mock instances created by the scope, making `verify(clientMock)` a valid target. Conversely, calling `new LegacyClient()` **outside the scope** yields a real object, where `verify(realClient)` is invalid.

**Recommendation:** prefer constructor injection, `Clock`, interfaces, or factories with explicit seams whenever possible. Only use narrowly scoped static/constructor mocking for legacy code that cannot yet be improved.

## 11. JUnit 5, Spring, and Parallel Testing Cases

### JUnit Jupiter and `MockitoExtension`

In JUnit 5, the common way to initialize `@Mock` fields is `@ExtendWith(MockitoExtension.class)`. If using `MockitoAnnotations.openMocks(this)` instead of the extension, manage the `AutoCloseable` and avoid opening multiple overlapping sessions on the same fixture.

With `@Nested`, the lifecycle of nested test classes and initialized fields must match the actual JUnit structure. Never keep a shared `static` mock merely for convenience across nested tests; that can make tests depend on execution order.

### Spring Beans Are Not Automatically Replaced by `@Mock`

In a Spring context test:

~~~java
@Mock
PaymentGateway gateway;

@Autowired
PaymentService service;
~~~

`gateway` may be a valid mock, yet the `service` constructed by Spring may still use a different gateway bean. Then `verify(gateway)` **does not throw `NotAMockException`**, and instead typically fails with zero interactions.

If the goal is overriding a Spring-injected dependency, use the Spring Test bean-overriding mechanism suited to your project version, such as `@MockitoBean` when supported by Spring Framework. If you are only testing service logic, skipping the Spring context and instantiating `new PaymentService(gateway)` directly is usually simpler.

### Multithreading and Premature Verification

If a worker calls a properly configured mock yet the test calls `verify` before the worker completes, the error may be `WantedButNotInvoked`. Do not mistake it for `NotAMockException`. Wait for `Future.get(timeout, unit)`, `CompletableFuture` completion, or a reliable synchronization signal, then verify. Do not replace synchronization with `Thread.sleep(...)`.

Also avoid resetting/re-stubbing the same mock while a worker is actively using it. Mockito is not a lock or transaction substitute for business logic.

## 12. Common Diagnostic Mistakes

| Mistake | Why it does not work | How to fix |
| --- | --- | --- |
| Seeing `NotAMockException` and switching matchers to `any()` | Matchers do not change a real object into a Mockito mock. | Check the `verify` target and how it was created. |
| Seeing `NullInsteadOfMockException` and calling `lenient()` | `lenient` relates to strictness/stubbing, not initializing null fields. | Use `MockitoExtension` or `openMocks` properly. |
| Using `verify(service)` with an `@InjectMocks` SUT | The SUT is a real object. | Assert outputs, verify `@Mock` collaborators. |
| Using `verify(fake)` with an in-memory fake | A fake is not a Mockito mock. | Assert the fake's state/outputs. |
| Using `verify(mock.method())` | Mockito receives the return value, which may be a real object or null. | `verify(mock).method()`. |
| Adding `@Mock` to a helper without initializing annotations | The field stays null. | Create mock explicitly or call `openMocks` on the exact holder. |
| Recreating a mock after injecting it into the service | Service holds the old mock; test verifies the new mock. | Inject a single stable instance in the fixture. |
| Unintentionally mixing `MockitoExtension` with `openMocks` | Can reinitialize fields and cause instance mismatch. | Pick one lifecycle management approach. |
| Reading only the exception name without the failing line | May misdiagnose `when(real)` or matcher errors. | Read the stack trace and identify which Mockito API was called. |
| Verifying right after submitting a worker | Invocation may not have happened yet. | Await completion of the path under test. |
| Adding `reset` to "fix" wrong instance | Resetting does not make the SUT use the right mock. | Fix wiring/injection, avoid shared state. |
| Tests expecting Mockito exceptions only | Can pass even though business logic wasn't tested. | Keep error-reproduction tests for learning; product tests must assert behavior. |

## 13. Practice Exercises

Perform the following experiments in `InvalidMockReferenceTest`, each as an independent test:

1. **Real object:** instantiate `new LocalPaymentGateway()`, call `verify(real)` inside `assertThrows(NotAMockException.class, ...)`, and use `mockingDetails(real).isMock()` to explain the result.
2. **Real SUT:** inspect `@InjectMocks PaymentService service` and predict the outcome of `verify(service)`. Rewrite the test asserting the return value and `verify(gateway)`.
3. **Null field:** create `UninitializedHolder`, assert `gateway` is initially null, then use `openMocks(holder)` to initialize and close its lifecycle properly.
4. **Wrong parentheses:** explain the evaluation order of `verify(gateway.charge(...))`. Write the right syntax `verify(gateway).charge(...)` and compare recorded invocations.
5. **Two return types:** have `charge` return a real `Receipt` in one test and `null` in another; explain why passing that result to `verify` produces two different exceptions.
6. **Spy:** create `spy(new LocalPaymentGateway())`, inspect `isMock/isSpy`, and call `verify(spy).charge(...)` after running the service. List the risks if the real gateway performs I/O.
7. **Two mocks:** create `used` and `other`, inject only `used` into the service; observe how `verify(other)` triggers an error **different** from this lesson's main two.
8. **Strictness:** create an unused stub in a test with `MockitoExtension` and observe the error type. Why doesn't `lenient()` fix `verify(null)`?
9. **Spring wiring:** imagine a service created by `@Autowired`, while `gateway` is a Mockito `@Mock` on the test. Determine whether the test needs a pure unit test or a bean override and why `verify(gateway)` may observe zero invocations.
10. **Multithreading:** run the service via an executor returning a future, awaiting completion before verifying. Contrast verifying too early with a null target.
11. **Code review:** inspect a test using `@Mock`, `@InjectMocks`, and `MockitoAnnotations.openMocks(this)` alongside `MockitoExtension`. Propose a simpler fixture with a single initialization mechanism and no shared mocks.
12. **Message diagnosis:** using the table in section 8, map each scenario to `NotAMockException`, `NullInsteadOfMockException`, `MissingMethodInvocationException`, or `WantedButNotInvoked` without running code.

### Checklist Before Concluding It Is Fixed

- Is the failing line `verify(reference)`, or is it `when(...)`/another API?
- Is `reference` `null`? If so, why wasn't the fixture initialized?
- If non-null, is `mockingDetails(reference).isMock()` equal to `true`?
- Is the target a real SUT, fake, spy, or mock dependency?
- Did someone write `verify(mock.method())` instead of `verify(mock).method()`?
- Does `@Mock` have the right import and get managed by `MockitoExtension`/`openMocks`?
- Does the service use the **exact instance** the test is verifying?
- If Spring or an executor is involved, are wiring and verification timing correct?
- Are assertions for values, exceptions, and business side effects still complete?
- Does the test avoid verifying every internal detail just to inflate interaction counts?

**Completion criteria:** learners distinguish `NotAMockException` caused by passing a non-Mockito object from `NullInsteadOfMockException` caused by passing `null`; spot uninitialized `@Mock` fields, mistakenly treating `@InjectMocks` services as mocks, misplacing parentheses in `verify(...)`, and verifying the wrong instance. After fixing, tests must protect service behavior with assertions and just-enough verification.

**Key takeaway:** before editing stubbing or matchers, identify **the object being passed to Mockito**. `verify(real)` fails because the object **is not a mock**; `verify(null)` fails because **there is no object**; `verify(wrongMock)` is a **different interaction error**. For resilient tests, keep the service real, mock the right dependencies, initialize fixtures consistently, await path completion, and verify only interactions belonging to the contract.
