# PowerMock: Historical Need and Classloader Constraints

## Learning Objectives

In Java unit testing, **Mockito** is used to replace dependencies with mocks, declare responses, match arguments, and verify interactions. Yet many legacy Java systems were not designed for dependency injection: they call **`static` methods**, directly write **`new LegacyClient()`**, use `final` classes or methods, or embed logic inside hard-to-isolate initialization blocks. **PowerMock** emerged to handle some of these cases that were difficult or unsupported in traditional Mockito.

PowerMock was historically useful, but it comes with an important technical boundary: it can use a **custom classloader and bytecode transformation** to control the classes loaded for tests. As the ecosystem moved toward stronger JVM module encapsulation, Mockito inline mocking, and JUnit Jupiter, this very mechanism became a major source of compatibility issues.

In the **Other Tools and Legacy Code** chapter, this lesson helps you:

- Recognize the **historical need** that led to PowerMock in legacy Java test suites.
- Understand the **`PowerMockRunner` + `@PrepareForTest` + PowerMockito API** model commonly seen in JUnit 4.
- Explain how classloaders affect **class identity, type casting, reflection, and instrumentation**.
- Write an example test using `mockStatic(...)` and `whenNew(...)`, while understanding the limits of those verifications.
- Distinguish **PowerMock**, **Mockito scoped static/constructor mocks**, **instance mocks**, and **dependency injection**.
- Read common errors such as `ClassNotPreparedException`, `ClassCastException`, `NoClassDefFoundError`, and module-access errors without blindly adding JVM flags.
- Evaluate when to keep legacy tests temporarily versus when to **migrate** to modern Mockito or extract adapters/factories.
- Design unit tests focused on **business-meaningful outputs and interactions**, avoiding tests that break on refactoring.

> Version scope: the **PowerMock** snippets below illustrate the **JUnit 4 + PowerMock/PowerMockito + compatible Mockito** style found in legacy code. They are **not guaranteed** to run as-is on every modern JDK or recent Mockito release. The replacement Mockito examples follow Mockito APIs supporting scoped static/constructor mocking on compatible JVMs.

## 1. What Problem Did PowerMock Appear to Solve?

Before modern mocking mechanisms became widespread, common limitations in Java testing included:

- Traditional Mockito mainly mocked **instance methods** on replaceable objects.
- A `static` method like `GlobalRates.taxPercent()` is not invoked through a mock instance.
- Code writing `new PaymentGateway()` directly inside the SUT instantiates its own dependency, leaving tests no simple way to pass in a mock.
- `final` classes or methods could not be mocked with traditional proxy/subclassing mechanisms.
- Some legacy classes invoked singletons, static factories, or side-effecting initializers, tying tests to external environments.

PowerMock added tools to **intercept or transform these calls** during tests. However, the ability to mock hard-to-replace constructs does not make them good design; it was typically a pragmatic way to **maintain code that could not yet be refactored**.

| Need | Legacy PowerMock Approach | Modern Alternative to Consider |
|---|---|---|
| Mock `static` method | `PowerMockito.mockStatic(...)` | Scoped Mockito `mockStatic(...)`, or inject an adapter |
| Intercept `new Client(...)` inside SUT | `PowerMockito.whenNew(...).withArguments(...).thenReturn(mock)` | Inject a factory/`Supplier`, or scoped Mockito `mockConstruction(...)` |
| Mock `final` class/method | PowerMock bytecode manipulation | Appropriate Mockito `MockMaker`, or interface/adapter |
| Bypass hard-to-control constructor/initializer | Specialized PowerMock mechanisms, implementation-coupled | Separate initialization from logic; inject dependencies |
| Access private internals | Legacy reflection/whitebox helpers | Test via public contract; split responsibilities |
| Test real HTTP/database | **Not a goal of mocking** | Integration/contract tests |

PowerMock is not a stateful **fake repository**, not a **spy** in the sense of always calling real methods, and it does not turn a mocked `static` call into a real external connection. It only alters the **execution path within the test's scope**.

## 2. A Hard-to-Test Legacy Example

Suppose an invoice-issuing service calls a static tax utility directly and then constructs an audit client:

```java
final class LegacyTaxTable {
    private LegacyTaxTable() {}

    static int vatPercent() {
        return 8;
    }
}

class LegacyAuditClient {
    void send(String invoiceId, long totalCents) {
        // In the real application: calls an external audit port.
        throw new IllegalStateException(
            "Legacy external audit should not run in a unit test"
        );
    }
}

final class LegacyInvoiceService {
    long issue(String invoiceId, long subtotalCents) {
        if (invoiceId == null || invoiceId.isBlank()
                || subtotalCents <= 0) {
            throw new IllegalArgumentException("Invalid invoice");
        }

        int percent = LegacyTaxTable.vatPercent();
        long taxCents =
            Math.multiplyExact(subtotalCents, percent) / 100;
        long totalCents =
            Math.addExact(subtotalCents, taxCents);

        new LegacyAuditClient().send(invoiceId, totalCents);
        return totalCents;
    }
}
```

Test requirement: for invoice `"INV-7"` and subtotal `10_000L`, simulate a **10%** tax rate; the result must be **`11_000L`**, and audit must receive the exact ID and total **once**.

The difficulty lies in **two non-injectable boundaries**:

1. `LegacyTaxTable.vatPercent()` is a `static` call, bypassing any interface or instance.
2. `new LegacyAuditClient()` happens inside the SUT, with no constructor parameter for tests to supply a mock.

A test simply calling `new LegacyInvoiceService().issue(...)` hits the real implementations. Depending on the system, this may trigger network I/O, record real audit entries, or fail due to missing environment setup. Using PowerMock in legacy tests was one way to isolate those two boundaries without modifying the SUT yet.

## 3. PowerMock's Execution Model: Classloader and Bytecode

In many classic setups, PowerMock uses a **custom-controlled classloader** to load and transform specified classes. It can rewrite method call sites or object creation sites so PowerMockito can intercept them.

```mermaid
flowchart TD
    J["JUnit 4 runner"] --> P["PowerMockRunner"]
    P --> L["PowerMock-controlled classloader"]
    L --> B["Prepared classes / bytecode transformation"]
    B --> S["Legacy SUT: static call / new Client()"]
    S --> M["PowerMockito mocking expectations"]
    M --> A["JUnit assertions / verification"]
```

This diagram depicts a **typical historical mechanism**; not every PowerMock release or every `MockMaker` operates via the exact same pipeline.

Because the JVM identifies a class by **its binary name and the classloader that defined it**:

```text
com.example.LegacyClient, loader A
com.example.LegacyClient, loader B
```

can be treated as **two distinct types** at runtime despite having the exact same class name. When an application also involves Spring, logging frameworks, test runners, or libraries managing classloading, these boundaries easily cause baffling errors.

### A Class with the Same Name May Fail to Cast

A message such as:

```text
ClassCastException: class com.example.Event cannot be cast to
class com.example.Event
```

sounds absurd if you look only at the class name. When the details show two different classloaders, it makes complete sense: the JVM does not consider the two type definitions to be the same class.

Do not fix this by **casting differently**, switching everything to `Object`, or dropping assertions. Determine which loader loaded each class, why it was reloaded, and which classes actually need PowerMock preparation.

## 4. Common Components in a PowerMock/JUnit 4 Test

Legacy project examples typically combine the following concepts:

| Component | Role |
|---|---|
| `@RunWith(PowerMockRunner.class)` | Registers the JUnit 4 runner integrating PowerMock |
| `@PrepareForTest({...})` | Specifies classes to prepare for interception/bytecode transformation |
| `PowerMockito.mockStatic(SomeClass.class)` | Configures mocking for static calls |
| `PowerMockito.when(SomeClass.method())` | Records stubbing on a mocked static method |
| `PowerMockito.verifyStatic(SomeClass.class, times(1))` | Begins verification of a static call |
| `SomeClass.method()` immediately after `verifyStatic` | Identifies the specific static invocation being verified |
| `PowerMockito.whenNew(Client.class)...` | Intercepts construction at **prepared call sites** |
| `PowerMockito.verifyNew(...)` | Verifies constructor invocation under prepared conditions |
| `Mockito.verify(instanceMock)...` | Verifies the mock instance returned by `whenNew` |

Note: this is a **different API** from Mockito's `MockedStatic.verify(() -> ...)` or `MockedConstruction.constructed()`. When migrating, you cannot just rename methods while keeping the old runner/classloader mechanics.

### Why `@PrepareForTest`?

PowerMock must know **which classes to transform** in order to intercept calls:

- When mocking a `static` method on `LegacyTaxTable`, typical PowerMockito setups require preparing the **class containing the static method**.
- When intercepting `new LegacyAuditClient()` inside `LegacyInvoiceService`, you must prepare the **class executing the `new` call**—namely `LegacyInvoiceService`, not just the client class.

Remember this practical rule:

> With `whenNew`, locate **where the `new` expression executes**. If you only prepare the instantiated class and omit the caller, interception may not happen as expected.

Class initialization may also have already occurred before the test prepares mocks, or the class may already have been loaded by another loader; in such cases the annotation alone cannot guarantee every initialization effect was avoided.

## 5. Illustrative JUnit 4 Test: `static` + Constructor

The following example uses legacy PowerMock-style APIs. Place it only in a project **configured with a compatible PowerMock/Mockito/JUnit 4 version set** and the appropriate test runner.

```java
import static org.junit.Assert.assertEquals;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.mockito.Mockito;
import org.powermock.api.mockito.PowerMockito;
import org.powermock.core.classloader.annotations.PrepareForTest;
import org.powermock.modules.junit4.PowerMockRunner;

@RunWith(PowerMockRunner.class)
@PrepareForTest({
    LegacyTaxTable.class,       // Static method to intercept.
    LegacyInvoiceService.class  // Contains new LegacyAuditClient().
})
public class LegacyInvoicePowerMockTest {

    @Test
    public void calculatesTaxAndAuditsOnce() throws Exception {
        // Given: mock static method.
        PowerMockito.mockStatic(LegacyTaxTable.class);
        PowerMockito.when(LegacyTaxTable.vatPercent())
            .thenReturn(10);

        // Given: mock instance to be returned instead of new Client().
        LegacyAuditClient audit =
            PowerMockito.mock(LegacyAuditClient.class);
        PowerMockito.whenNew(LegacyAuditClient.class)
            .withNoArguments()
            .thenReturn(audit);

        // When: real SUT runs.
        long total = new LegacyInvoiceService()
            .issue("INV-7", 10_000L);

        // Then: business outcome.
        assertEquals(11_000L, total);

        // Verify static call using PowerMockito protocol.
        PowerMockito.verifyStatic(
            LegacyTaxTable.class, Mockito.times(1)
        );
        LegacyTaxTable.vatPercent();

        // Verify constructor call and audit mock call.
        PowerMockito.verifyNew(
            LegacyAuditClient.class, Mockito.times(1)
        ).withNoArguments();
        Mockito.verify(audit, Mockito.times(1))
            .send("INV-7", 11_000L);
    }
}
```

**Reading the test in order:**

1. The runner and `@PrepareForTest` configure classes to intercept **before the test runs**.
2. `mockStatic` and `when(...).thenReturn(...)` define the response for `LegacyTaxTable.vatPercent()`.
3. `whenNew(...).withNoArguments().thenReturn(audit)` replaces the object constructed at the SUT's call site.
4. Calling the **real SUT** exercises validation and calculations.
5. `assertEquals` protects the total amount; verification protects the static, client-creation, and audit boundaries.

The easiest lines to misread are these two:

```java
PowerMockito.verifyStatic(LegacyTaxTable.class, Mockito.times(1));
LegacyTaxTable.vatPercent();
```

In this API, **the static call immediately following `verifyStatic` is part of the verification statement**, not a new business tax lookup. This historical syntax is prone to misreading and differs from modern Mockito's scoped verification.

### Do Not Confuse a Passing Test with a Real External Audit Call

`LegacyAuditClient` was replaced with a mock when its constructor was intercepted. `Mockito.verify(audit)...` only proves **the mock received the right call**. It does not prove a real HTTP/email/message-broker audit completed.

To test the real audit adapter, write separate integration/contract tests at the appropriate boundary.

## 6. Why Can Tests Fail Even When Business Logic Has Not Changed?

PowerMock intervenes deeply in classes and bytecode; consequently, many failures stem from the **mocking environment** rather than a business assertion.

Seemingly minor changes can trigger issues:

- Moving `new LegacyAuditClient()` into a helper or factory shifts the **actual call site** to another class while `@PrepareForTest` still prepares the old caller.
- Changing how classes are loaded in tests—for example adding a Spring context, runtime proxies, or reflection libraries.
- Upgrading the JDK, changing module rules, reflective access, and bytecode support.
- Upgrading Mockito or `MockMaker` while the PowerMock adapter depends on Mockito's internal APIs.
- Running a JUnit Jupiter test while still carrying a runner annotation that applies only to JUnit 4.
- Running multiple tests sharing classloaders and static state, or using another runner that PowerMock does not integrate cleanly with.

Therefore, legacy PowerMock failures must be **triaged accurately** before modifying production code.

## 7. Classloaders and Types: Practical Constraints

### 7.1. Class Identity, Casting, and Reflection

The JVM does not identify a type by class name alone; its defining classloader matters too. If PowerMock loads/transforms a class in its own loader while another library expects the class defined by a different loader, you may encounter:

- `ClassCastException` or `LinkageError` even though the class names look identical.
- Reflection failing to find expected methods/constructors because objects/classes belong to different runtime types.
- Annotations or proxy frameworks seeing a class from a different loader than the scanned class.
- Serialization/deserialization or listener registration failing because the types do not share identity.

Not every such error comes from PowerMock. Still, if an error appears **only when adding the runner/prepare annotation**, classloading is a primary hypothesis to check.

### 7.2. Which Classes Should Be Prepared?

Adding more classes to `@PrepareForTest` is not better. Overly broad preparation increases the number of controlled classes and complicates framework integration.

**Best practices:**

1. Identify the hard-to-isolate call: static method or constructor.
2. Find the exact class **defining the static method** or **containing the `new` expression**.
3. Prepare the minimal required scope.
4. Document why, so maintainers understand the interception path.
5. If the call site moves frequently, consider a **factory/adapter** so tests do not depend on where `new` sits.

### 7.3. `@PowerMockIgnore` Is Not a Magic Fix-All

PowerMock offers a way to **ignore/delegate certain packages** to another classloader, commonly seen in legacy tests as `@PowerMockIgnore(...)`.

It can resolve certain classloading conflicts, but:

- Ignoring too broadly can prevent classes you intended to intercept from **being transformed**.
- It does not solve all new-JDK module errors.
- It does not guarantee compatibility with every Mockito, Spring, or bytecode library version.
- Copying an ignore package list from a forum without understanding the classloading path can mask the real root cause.

Use this setting only after identifying the conflicting package/type and verifying it against your project's exact version stack.

## 8. Java 9+, JPMS, and Reflection Constraints

Since Java 9, the **Java Platform Module System (JPMS)** restricts reflective access into internal packages/modules. Many bytecode/mocking techniques used by legacy tools run into these limits, especially on newer JDKs.

A typical message may involve:

```text
java.lang.reflect.InaccessibleObjectException
Unable to make ... accessible:
module java.base does not "opens ..." to ...
```

Do not immediately conclude "Java logic is broken." This may be a **reflection/module access** issue in the test framework. JVM flags like `--add-opens` are sometimes **conditional** compatibility workarounds, but:

- You must know **which module/package** needs opening and why.
- Not every Mockito/PowerMock failure is solved by opening modules.
- Broadening access can create brittle configurations across JDK upgrades.
- Flags that work locally may fail in CI or restricted containers.
- Errors caused by **incompatible `MockMaker`/bytecode APIs** do not become valid merely by adding `--add-opens`.

**Better strategy:** decouple business tests from complex interception mechanics, use Mockito's scoped mocking APIs on a supported JVM, or switch to dependency injection wherever possible.

## 9. JUnit 4 Runner and Limits When Moving to JUnit 5

Legacy PowerMock tests typically appear with:

```java
@RunWith(PowerMockRunner.class)
public class LegacyTest {
    @Test
    public void works() {
        // ...
    }
}
```

Whereas JUnit Jupiter uses:

```java
@ExtendWith(MockitoExtension.class)
class NewStyleTest {
    @Test
    void works() {
        // ...
    }
}
```

**`@RunWith` and `@ExtendWith` are not equivalent.** `@RunWith(PowerMockRunner.class)` is a **JUnit 4** runner mechanism; swapping the annotation import does not turn it into a Jupiter extension.

Some projects run legacy JUnit 4 tests via the **JUnit Vintage engine** on JUnit Platform. However, that is only a **way to execute JUnit 4 tests**; it does not make PowerMock a Jupiter extension or eliminate classloader/version constraints.

JUnit 4 itself also restricts a test class to a single `@RunWith` runner. When a test wants PowerMock's runner alongside another framework's runner, setup becomes awkward. Some PowerMock utilities provide custom integration hooks, yet those depend on version and runner mechanics and should not be treated as a universal substitute for clean Jupiter tests.

### Why You Cannot Upgrade by Mechanically Swapping Annotations

Suppose an old test uses `@PrepareForTest` and `PowerMockito.whenNew`. Simply changing to `@ExtendWith(MockitoExtension.class)` while leaving `whenNew` in place **will not activate the classloader preparation handled by `PowerMockRunner` just because `MockitoExtension` is present**.

A migration plan must replace **both the mocking mechanism** and the test lifecycle, not just JUnit syntax.

## 10. Compatibility Among PowerMock, Mockito, and `MockMaker`

PowerMock typically integrates with a mocking framework like Mockito. That integration is **not version-independent**: it may rely on Mockito's internal APIs/behaviors and mock-creation mechanics from when it was built.

Meanwhile, modern Mockito provides capabilities that used to require PowerMock, such as:

- Mocking certain **`final` classes/methods** with a supporting `MockMaker`.
- Mocking `static` methods in a **scope** with `MockedStatic<T>`.
- Intercepting construction in a **scope** with `MockedConstruction<T>`.

Notably, Mockito 5 on the JVM enables the **inline mock maker** by default in many common configurations. That does not mean "PowerMock + Mockito 5" works together: `MockMaker` mechanics and API compatibility must be verified independently.

**Do not assume compatibility from artifact names.** In real projects, verify the exact matrix of JDK, Mockito, PowerMock, JUnit, and plugins/agents. A legacy test passing on Java 8/JUnit 4 will not automatically run unchanged on Java 17 or Java 21.

### What Not to Do When Upgrade Errors Appear

- Do not add multiple conflicting Mockito dependency versions just to "make it run."
- Do not paste every JVM flag found online across the entire test suite.
- Do not convert the whole suite to lenient/nice mocks to mask runtime errors.
- Do not delete business assertions just to turn tests green.
- Do not blame production code before separating **classloading errors** from **logic errors**.

## 11. Comparing PowerMock with Mockito Scoped Static Mocking

When code cannot be refactored immediately, several scenarios PowerMock used to handle can move to Mockito scoped mocking.

| Aspect | Legacy PowerMock | Mockito Scoped Mocking |
|---|---|---|
| Static method | `PowerMockito.mockStatic(Type.class)` | `try (MockedStatic<Type> scope = mockStatic(Type.class))` |
| Stub static | `PowerMockito.when(Type.method()).thenReturn(v)` | `scope.when(Type::method).thenReturn(v)` |
| Verify static | `verifyStatic(Type.class, times(n)); Type.method();` | `scope.verify(Type::method, times(n))` |
| Constructor | `PowerMockito.whenNew(Type.class)...` | `mockConstruction(Type.class)` inside scope |
| Intercepted instances | Verified via returned mock/`verifyNew` | `scope.constructed()` |
| Lifecycle | JUnit 4 runner/prepare and PowerMock internals | `AutoCloseable`, `try-with-resources` |
| Thread scope | Depends on interception/classloading mechanics | Scoped static/constructor mock is bound to the **thread opening the scope** |
| Design risk | Coupled to classloader and call site | Still coupled to static/constructor usage; consider injection |

**Not a 1:1 replacement.** For constructor mocking, Mockito's API has different scoping semantics than `whenNew`: it intercepts construction of the type within the matching scope/thread, rather than preparing callers the way PowerMock did. Calls happening on **another worker thread** do not automatically inherit a scoped mock opened on the JUnit thread.

## 12. Modern Mockito Replacement While Keeping the Legacy SUT

The following test still tests the old `LegacyInvoiceService` without `PowerMockRunner` or `@PrepareForTest`. It assumes the project uses Mockito/JUnit versions and a `MockMaker` configuration supporting static/constructor mocking.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;
import org.mockito.MockedStatic;

class LegacyInvoiceMockitoScopedTest {
    @Test
    void calculatesTaxAndAuditsWithScopedMocks() {
        try (MockedStatic<LegacyTaxTable> taxes =
                 mockStatic(LegacyTaxTable.class);
             MockedConstruction<LegacyAuditClient> clients =
                 mockConstruction(LegacyAuditClient.class)) {

            taxes.when(LegacyTaxTable::vatPercent)
                .thenReturn(10);

            long total = new LegacyInvoiceService()
                .issue("INV-7", 10_000L);

            assertEquals(11_000L, total);

            taxes.verify(
                LegacyTaxTable::vatPercent, times(1)
            );
            assertEquals(1, clients.constructed().size());
            verify(clients.constructed().get(0), times(1))
                .send("INV-7", 11_000L);
        }
        // Both scopes close even if an assertion throws.
    }
}
```

Benefits:

1. **No caller preparation** via `@PrepareForTest`.
2. Interception lifetime is expressed directly through `try-with-resources`.
3. It is immediately visible where static/constructor mocking begins and ends.
4. The real SUT still executes calculations and business checks.
5. Once the scope closes, Mockito stops intercepting that scope on the owning thread.

**Limitations still remain:** the test depends on the detail that the SUT calls that exact static method and `new LegacyAuditClient()`. If refactored to use a factory while keeping business behavior identical, the test may still break because it intercepted an internal construct. Thus this is usually a **transitional step**, not the final unit-test design.

### Do Not Confuse a Static Scope with a Mock Instance

`MockedStatic<LegacyTaxTable>` is a **controller** for static calls, not an instance of `LegacyTaxTable`. `MockedConstruction<LegacyAuditClient>` manages intercepted constructed mocks; scopes must be closed and cannot be replaced by `reset(mock)`.

Do not share scoped mocks across tests and do not use `clearInvocations()` in place of `close()`.

## 13. Better Refactoring: Move Dependencies to the Constructor

For new code or when improving legacy code, replacing global calls with **injected ports** generally yields shorter unit tests with less reliance on `MockMaker` internals.

### 13.1. Two Interfaces and a Clean SUT

```java
interface TaxRateSource {
    int vatPercent();
}

interface AuditPort {
    void send(String invoiceId, long totalCents);
}

final class InvoiceService {
    private final TaxRateSource taxes;
    private final AuditPort audit;

    InvoiceService(TaxRateSource taxes, AuditPort audit) {
        this.taxes = taxes;
        this.audit = audit;
    }

    long issue(String invoiceId, long subtotalCents) {
        if (invoiceId == null || invoiceId.isBlank()
                || subtotalCents <= 0) {
            throw new IllegalArgumentException("Invalid invoice");
        }

        int percent = taxes.vatPercent();
        long taxCents =
            Math.multiplyExact(subtotalCents, percent) / 100;
        long totalCents =
            Math.addExact(subtotalCents, taxCents);

        audit.send(invoiceId, totalCents);
        return totalCents;
    }
}
```

In production, adapters can delegate to the legacy utilities:

```java
final class LegacyTaxRateAdapter implements TaxRateSource {
    @Override
    public int vatPercent() {
        return LegacyTaxTable.vatPercent();
    }
}

final class LegacyAuditAdapter implements AuditPort {
    @Override
    public void send(String invoiceId, long totalCents) {
        new LegacyAuditClient().send(invoiceId, totalCents);
    }
}
```

**Boundaries become clear:** business logic depends on `TaxRateSource` and `AuditPort`. Only the real adapters touch legacy static and constructor APIs. Those adapters can be tested separately when real library integration matters.

### 13.2. JUnit 5/Mockito Unit Tests Without PowerMock

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock TaxRateSource taxes;
    @Mock AuditPort audit;

    private InvoiceService service;

    @BeforeEach
    void setUp() {
        service = new InvoiceService(taxes, audit);
    }

    @Test
    void calculatesTotalAndSendsAudit() {
        when(taxes.vatPercent()).thenReturn(10);

        long total = service.issue("INV-7", 10_000L);

        assertEquals(11_000L, total);
        verify(audit).send("INV-7", 11_000L);
    }

    @Test
    void rejectsInvalidInputBeforeDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.issue(" ", 10_000L)
        );
        verifyNoInteractions(taxes, audit);
    }
}
```

No `@PrepareForTest`, `@RunWith`, `mockStatic`, or `whenNew` required. Mockito `@Mock` supplies mock instances for **two explicit interfaces**; `InvoiceService` is the real object.

The first test protects the calculation and contractual audit. The validation test protects against side effects on invalid input. If the service changes internal computation while preserving results and side effects, these tests are far less likely to break.

## 14. When to Choose a Factory Instead of a Direct Interface?

Not every API is as simple as calling one method on a single dependency. A service may need to instantiate a **client per configuration or per request**. Instead of intercepting `new Client(...)` at the call site, introduce a factory:

```java
interface LegacyClientFactory {
    LegacyClient open(String tenantId);
}

interface LegacyClient {
    String fetch(String documentId);
}
```

The SUT uses:

```java
final class DocumentService {
    private final LegacyClientFactory clients;

    DocumentService(LegacyClientFactory clients) {
        this.clients = clients;
    }

    String download(String tenantId, String documentId) {
        if (tenantId == null || tenantId.isBlank()
                || documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        return clients.open(tenantId).fetch(documentId);
    }
}
```

The test creates a **mock factory** and a **mock client**:

```java
LegacyClientFactory factory = mock(LegacyClientFactory.class);
LegacyClient client = mock(LegacyClient.class);

when(factory.open("TENANT-7")).thenReturn(client);
when(client.fetch("DOC-9")).thenReturn("DOCUMENT");

assertEquals(
    "DOCUMENT",
    new DocumentService(factory)
        .download("TENANT-7", "DOC-9")
);
verify(factory).open("TENANT-7");
verify(client).fetch("DOC-9");
```

This snippet illustrates the **body of a Mockito test** given appropriate JUnit/Mockito imports. It expresses the contract **"open the right client, then use it"** without depending on a specific concrete constructor.

If client `close()` lifecycle must be managed, include `AutoCloseable` or an explicit lifecycle port in the contract and verify closing properly. Do not build adapters/factories more complex than needed.

## 15. Keep PowerMock Temporarily or Migrate Now?

There is no single answer for every project. Evaluate **risk and cost**:

| Signal | Keep Legacy Tests Temporarily | Prioritize Migration |
|---|---|---|
| Project stays on fixed JDK/Mockito/JUnit 4 and CI is reliably green | May be reasonable | Migration can be scheduled |
| Upgrading to a newer JDK or JUnit 5 | Higher classloader risk | **Should prioritize** |
| Tests use dozens of `@PrepareForTest`/`whenNew` entries | Hard to maintain | Refactor key dependencies |
| Pure service logic can be separated via a simple interface | Little reason to keep PowerMock | Constructor injection / adapter |
| Legacy client has only one small static call | Can wait until a refactoring pass | Mockito scoped static as intermediate step |
| CI fails due to module/classloader/`MockMaker` errors | Patching flags gets expensive | Investigate and replace mechanism |
| Test needs to prove real DB/HTTP works | PowerMock cannot answer that | Integration/contract tests |

**You do not need to delete every PowerMock test in one pass.** A practical strategy is migrating high-value tests gradually and replacing failing ones during upgrades while keeping risk controlled step by step.

## 16. Controlled, Step-by-Step Migration Roadmap

1. **Inventory** all uses of `PowerMockRunner`, `@PrepareForTest`, `mockStatic`, `whenNew`, suppress/whitebox APIs, and runner integrations.
2. **Read the real contract**: what outputs/side effects does the test protect, versus non-business details like `new` invocation counts?
3. **Group dependencies**: pure static functions; time/random IDs; I/O clients; side-effecting constructors; global state.
4. **Extract non-determinism first**, such as clocks via `Clock`, ID generators, or injected suppliers/interfaces.
5. For statics/constructors not yet refactored, **try scoped Mockito mocks** on a supported JDK/Mockito combination, closing scopes via `try-with-resources`.
6. **Update runners/JUnit lifecycle deliberately**: migrate assertions and `@Test` to JUnit Jupiter where appropriate; do not merely swap annotations while keeping legacy PowerMock interception.
7. **Keep the SUT real** and retain business assertions; drop verifications on call sites or unimportant ordering.
8. **Re-run tests in the project's real environment**. If classloader/module errors occur, separate them from business errors before tweaking configuration.
9. **Add integration tests** wherever PowerMock previously masked an infrastructure boundary that production relies on.
10. **Remove unused dependencies/runners/flags** once the entire corresponding area is migrated and verified per project standards.

### Deciding Whether to Keep or Drop a Verification

Suppose a PowerMock test reads:

```java
PowerMockito.verifyNew(LegacyAuditClient.class)
    .withNoArguments();
```

Ask: is **"the SUT must construct exactly one `LegacyAuditClient` object"** truly part of the contract? Or is the contract simply **"an audit with the right ID and total must be sent"**?

If a newer implementation uses a pool or factory to reuse clients while still sending audits accurately, a test relying on `verifyNew` will fail needlessly. When refactoring, keep assertions/verifications at the **business boundary** and drop valueless construction-count constraints.

## 17. Limits of Both PowerMock and Mockito Scoped Mocking

Even when a framework supports intercepting hard-to-mock methods, some properties still cannot be proven by unit tests:

- **External side effects:** `verify(mock).send(...)` does not prove a real broker/HTTP/email server received the payload.
- **Transactions:** mocking a repository does not prove database commit/rollback.
- **Thread safety:** a static/constructor mock working on the test thread does not mean its scope propagates to worker threads.
- **Data durability:** in-memory mocks do not simulate crashes, restarts, or database locking.
- **Class initialization effects:** `static final` constants may be inlined by the compiler; do not treat static mocking as a way to replace compile-time constants.
- **Timing-dependent failure modes:** a test verifying a single call may miss an incomplete `CompletableFuture` or a failure happening later.

This is a strong reason to separate **mocks, stubs, fakes, spies** and **integration tests**, rather than treating a high-privilege mocking framework as a replacement for all testing layers.

## 18. Legacy PowerMock Diagnostic Table

| Symptom | Likely Hypothesis | What to Check |
|---|---|---|
| `ClassNotPreparedException` | Called class was not properly prepared | Check `@PrepareForTest`, especially the class **containing `new`** |
| `ClassCastException` with identical class names | Two classloaders defined the same class name | Inspect loaders in stack trace; minimize prepare/ignore sets |
| `NoClassDefFoundError` or `LinkageError` | Missing deps, classloading, or binary compatibility | Check dependency tree and loader/runtime |
| `InaccessibleObjectException` on newer JDK | Reflection blocked by module encapsulation | Check JDK/JPMS; do not assume `--add-opens` suffices |
| `NoSuchMethodError` after upgrading Mockito | API/binary version mismatch | Check PowerMock/Mockito version compatibility |
| `whenNew` has no effect | Prepared wrong class or call site moved | Find the class actually executing the `new` expression |
| `verifyStatic` fails even though code uses static | Static method/type not intercepted as expected | Check prepare list, class initialization, call site |
| JUnit Jupiter does not run like JUnit 4 did | `@RunWith` runner is not a Jupiter extension | Use JUnit 4/Vintage environment or migrate |
| Fails only when Spring or another agent is added | Classloader/proxy/instrumentation conflict | Reduce prepare scope; check each framework's setup |
| Test turns red after factory refactor | Test depended on internal constructor | Move verification to contractual audit/result |
| Test passes yet hits real network | Static/constructor interception did not trigger | Verify scope/call site; inject adapter to isolate |

**Do not fix every failure by lowering verification expectations.** If mocks fail to intercept and the SUT hits the real network, the bug is in **test setup/dependency isolation**, not that the test is "too strict."

## 19. Mutation Exercise: Does the Test Protect Behavior or Just Depend on the Framework?

### Mutation A — SUT Computes Wrong Tax Rate

```diff
- long taxCents =
-     Math.multiplyExact(subtotalCents, percent) / 100;
+ long taxCents =
+     Math.multiplyExact(subtotalCents, percent) / 10;
```

Both the PowerMock test in section 5 and the Mockito test in section 12 must **FAIL on the total amount assertion**. This is a business bug, independent of the static mocking mechanism.

### Mutation B — Skip Calling Audit

```diff
- new LegacyAuditClient().send(invoiceId, totalCents);
  return totalCents;
```

The total assertion may still PASS, while audit or constructor verification catches the missing interaction. After refactoring to `AuditPort`, `verify(audit).send(...)` expresses the business meaning far more clearly than `verifyNew(LegacyAuditClient.class)`.

### Mutation C — Change How the Client Is Created Without Changing Business Outcome

```diff
- new LegacyAuditClient().send(invoiceId, totalCents);
+ auditFactory.open().send(invoiceId, totalCents);
```

A PowerMock test intercepting only `new` may FAIL because **the call site no longer exists**. If the application requirement is simply that the audit be sent properly, switching to a factory is not a bug. This signals a need to review **how tightly the test is coupled to implementation**.

### Mutation D — Move Code to a Worker Thread

If `LegacyInvoiceService` moves client creation into `CompletableFuture.supplyAsync(...)` on a worker thread, a test using Mockito scoped static/constructor mocks opened **on the JUnit thread** may **fail to intercept** the call on the worker. Do not fix with `Thread.sleep`; inject dependencies or control executors and completion per contract.

**After each mutation, restore the correct code.** A mutation is only meaningful when a test FAILS because an important contract was violated, not merely because the implementation was reorganized.

## 20. Checklist When Encountering a PowerMock Test in an Old Repository

1. **Identify the tool:** does the test use PowerMock/PowerMockito or Mockito scoped mocking? Do not mix APIs.
2. **Identify JUnit:** does it use `@RunWith(PowerMockRunner.class)` or has it moved to Jupiter `@ExtendWith`?
3. **Inspect prepared classes:** where is the static method, and which class contains the `new` expression?
4. **Read the full stack trace:** is it a logic error, classloader issue, module access error, or binary mismatch?
5. **Document the business goal:** are the return value, exception, side effects, or counts genuinely important?
6. **Assess mocking level:** is an instance/adapter mock enough, or is static/constructor interception truly needed?
7. **If using Mockito scoped mocking**, close scopes via `try-with-resources` and avoid running intercepted work on other threads.
8. **If refactoring**, extract client/static dependencies into constructor-injected interfaces or factories.
9. **Keep tests independent:** avoid shared global mocking state, and do not reset or broaden config to mask bugs.
10. **Run integration tests when needed:** unit mocks do not protect permissions, real storage, or real networking.
11. **Avoid assuming version compatibility:** treat JDK, Mockito, PowerMock, JUnit, and agents as one combined matrix.
12. **Do not drop business assertions** just to make legacy tests pass on a newer JDK.

## 21. Self-Check Questions

**Question 1.** Why was PowerMock historically needed when code called `SomeUtility.calculate()` as a `static` method?

**Answer:** Traditional Mockito did not support mocking many static methods in common setups. PowerMock could transform/intercept bytecode of prepared classes to return stubbed responses in legacy tests.

**Question 2.** To intercept `new LegacyAuditClient()` inside `LegacyInvoiceService`, what must you remember about `@PrepareForTest`?

**Answer:** You typically must prepare the **class containing the `new` expression**—the caller `LegacyInvoiceService`—not just `LegacyAuditClient` itself.

**Question 3.** Why can two classes with the same name still trigger `ClassCastException`?

**Answer:** The JVM identifies types by binary name **and defining classloader**. The same name loaded by two different classloaders yields two distinct runtime types.

**Question 4.** Does `@RunWith(PowerMockRunner.class)` automatically work like JUnit Jupiter's `@ExtendWith(MockitoExtension.class)`?

**Answer:** No. `@RunWith` is a JUnit 4 runner mechanism; JUnit Jupiter uses a different extension API. Running JUnit 4 via Vintage does not convert tests into Jupiter tests.

**Question 5.** Does adding `--add-opens` guarantee all PowerMock tests run on newer JDKs?

**Answer:** No. It may resolve certain module-access restrictions, but `MockMaker`/bytecode API errors, classloader conflicts, or binary incompatibilities can still persist.

**Question 6.** Now that Mockito has `mockStatic` and `mockConstruction`, should we use them for every dependency instead of creating interfaces?

**Answer:** No. They are helpful transition tools for legacy code, yet they carry thread-scoping rules and coupling to implementation details. Constructor injection and factories generally make the SUT easier to test and refactor.

**Question 7.** Does `Mockito.verify(audit).send(...)` prove the real audit server received the request?

**Answer:** No. It only proves the mock instance received the call. Proving real protocols and external systems requires integration/contract tests.

**Question 8.** If a PowerMock test fails after replacing `new Client()` with a factory while business behavior remains right, is that necessarily a bug?

**Answer:** No. The test may have been coupled to a specific call site/constructor. Verify whether the real contract is constructing that exact object or delivering the right payload/side effect.

**Question 9.** Does a Mockito scoped static mock opened on the JUnit thread automatically apply to worker threads?

**Answer:** No. Mockito's scoped static/constructor mocks are scoped to the thread that created the scope and do not propagate automatically into `CompletableFuture` or executors.

### Key Takeaways

- **PowerMock is a historical tool** for testing legacy Java code with hard-to-replace dependencies, notably `static` calls, constructors, and hard-to-mock types.
- PowerMock typically relies on **`PowerMockRunner`, `@PrepareForTest`, and bytecode/classloader manipulation**; that same mechanism can conflict with class identity, JPMS, and newer JDK/Mockito/framework versions.
- With `whenNew`, understand the **call site containing `new`**; `verifyStatic` has syntax and lifecycle rules distinct from Mockito scoped mocking.
- **Never assume** JUnit 4/PowerMock tests run unchanged under JUnit Jupiter or newer JDKs; verify the specific version combination.
- **Mockito `MockedStatic` and `MockedConstruction`** offer cleaner scoped transition options, though they do not eliminate coupling to statics/constructors.
- In the long run, **constructor injection, adapters, factories, `Clock`, and port interfaces** make unit tests classloader-independent, faster, and resilient to refactoring.
- Use mocks to **isolate dependencies and verify just enough interaction**, while asserting business outcomes; mocks never prove real HTTP, database, or external side effects.
