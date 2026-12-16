# Limitations of Partial Mocking in Legacy Code Testing

> **Spies and Partial Mocks — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> In a long-lived Java system, business classes sometimes mix computation with database reads, external service calls, logging, or singleton access. When dependencies cannot be extracted immediately, Mockito allows using **spies** and **partial mocks** to run part of the real logic while replacing dangerous calls with test-controlled responses. This is a useful transitional technique, not a testing architecture to apply by default. This lesson examines the **limitations of partial mocking in legacy code**, appropriate use cases, easily overlooked side effects, and a step-by-step path toward dependency injection, stubs/fakes, and mocks at dependency boundaries.

## 1. The Typical Legacy Code Problem

Consider a billing class with two mixed responsibilities:

1. **Logic to test:** validating positive quantities, fetching unit prices, multiplying into totals, and issuing payment commands.
2. **External resource access:** opening its own connection to fetch unit prices from a legacy product catalog.

An untestable design might look like this:

```java
class LegacyBillingService {
    BillReceipt bill(String orderId, String sku, int quantity) {
        // Validate input, compute total, and run business logic.
        BigDecimal price = queryLegacyPrice(sku);
        // Issue payment command...
        return null; // Abbreviated to illustrate structure.
    }

    BigDecimal queryLegacyPrice(String sku) {
        // In real production: opens a connection to the legacy pricing system.
        throw new UnsupportedOperationException(
                "Legacy database dependency");
    }
}
```

If `bill(...)` is called directly in a unit test, `queryLegacyPrice(...)` may require a DB, environment configuration, or access credentials. A temporary workaround is creating a **spy** of `LegacyBillingService` and stubbing **only the infrastructure-access method**. That lets `bill(...)` run real code while `queryLegacyPrice(...)` receives fake data.

The idea sounds convenient, yet the risk is that the test must know **which internal method of the SUT needs replacing**. When logic is refactored into another method, a helper is renamed, or price retrieval changes, the test can break even though business behavior stays unchanged. Thus, the first question to answer is not "how do I spy?" but:

> **Can we introduce an explicit seam (a dependency substitution point) without spying on the SUT itself?**

If a `PriceCatalog` or adapter can be injected via constructor, that is usually the better choice. A spy should be seen solely as a **narrowly scoped bridge** while modernizing legacy code.

## 2. Spy, Mock, and Partial Mock Are Not the Same Concept

| Creation style | Default behavior | When to use? | Primary risk |
| --- | --- | --- | --- |
| `mock(PriceCatalog.class)` | Executes no real logic when unstubbed; returns default answers. | Isolating dependency ports. | If you mock the SUT itself, the test checks no real logic. |
| `spy(new LegacyBillingService(...))` | Unstubbed methods usually **execute real code**. | Needing to run most legacy logic while blocking one hard-to-extract call. | I/O or state mutation can still happen unintentionally. |
| `mock(LegacyBillingService.class, CALLS_REAL_METHODS)` | Attempts to call real methods if not stubbed. | Special, deliberate partial mocking cases. | Constructors/fields on the mock may not be initialized like a real object. |
| A **fake** implementing `PriceCatalog` | Runs simplified test-defined logic, e.g., reading a `Map`. | Dependencies with simple state or multiple read/write calls. | May diverge from real system semantics. |
| A **stub** using `thenReturn(...)` | Returns fixed values for matching calls. | Only needing test input data. | Overly broad stubs mask input preconditions. |

**Partial mock** refers to using a test double where **part of the methods run for real and the rest are stubbed**. A spy is a common mechanism for creating partial mocks, though partial mocks do not strictly have to be created with `spy(...)`.

When using a spy:

- Unstubbed methods can run for real, including reading/writing files, network connections, mutating state, or calling singletons.
- Stubbed methods are replaced only if Mockito can actually **intercept that call**.
- Real calls can still be recorded by Mockito for verification.
- Spying on a real object **does not automatically turn all internal dependencies into mocks**.

With partial mocking, the test must control **which boundaries run for real and which are replaced**, rather than assuming "partial mock" is a safe sandbox by default.

## 3. Diagram of Boundaries to Isolate

```mermaid
flowchart TD
    T[JUnit Test] --> S[Spy LegacyBillingService]
    S -->|Runs real| B[bill: validate, compute total, create receipt]
    B -->|Calls helper| H[queryLegacyPrice]
    H -->|Stubbed selectively| V[Fixed price from doReturn]
    B -->|Calls effect port| P[Mocked PaymentPort]
    T -->|Assert receipt| B
    T -->|Verify right payment| P
```

In this temporary setup, the test does **not** replace `bill(...)`, because that is the behavior under test. The test replaces only `queryLegacyPrice(...)`, the infrastructure dependency that cannot run standalone.

If `queryLegacyPrice` can later be moved into a separate interface, the diagram becomes:

```text
JUnit Test → Real LegacyBillingService
                  ├── Mock/Fake PriceCatalog
                  └── Mocked PaymentPort
```

This is the preferred destination: not spying on the SUT, but **substituting the SUT's dependencies through an explicit port**.

## 4. Complete JUnit 5 + Mockito Example: Bounded Partial Mock

The example uses Java 17+ (for `record`), JUnit Jupiter, and `mockito-junit-jupiter`. Assume a legacy price-catalog lookup has not yet been moved to dependency injection. To keep the example self-contained, `queryLegacyPrice(...)` throws `UnsupportedOperationException` in place of a real DB call; in old production code, that body would contain external system access.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class LegacyBillingServiceTest {

    record PaymentCommand(
            String orderId, String sku, BigDecimal amount) { }

    record BillReceipt(String orderId, BigDecimal amount) { }

    interface PaymentPort {
        void charge(PaymentCommand command);
    }

    static class LegacyBillingService {
        private final PaymentPort payment;

        LegacyBillingService(PaymentPort payment) {
            this.payment = payment;
        }

        BillReceipt bill(String orderId, String sku, int quantity) {
            if (orderId == null || orderId.isBlank()
                    || sku == null || sku.isBlank()
                    || quantity <= 0) {
                throw new IllegalArgumentException("invalid order");
            }

            // In legacy system: this method may access DB.
            BigDecimal unitPrice = queryLegacyPrice(sku);
            if (unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalStateException("invalid catalog price");
            }

            BigDecimal total =
                    unitPrice.multiply(BigDecimal.valueOf(quantity));

            // Effect dependency already has a port, so use a regular mock.
            payment.charge(new PaymentCommand(orderId, sku, total));

            return new BillReceipt(orderId, total);
        }

        // Legacy point temporarily needing stubbing.
        // Not private, static, or final.
        BigDecimal queryLegacyPrice(String sku) {
            throw new UnsupportedOperationException(
                    "legacy DB access is unavailable in unit tests");
        }
    }

    @Mock PaymentPort payment;
    private LegacyBillingService sut;

    @BeforeEach
    void setUp() {
        // Create real object with safe constructor, then spy.
        sut = spy(new LegacyBillingService(payment));
    }

    @Test
    void chi_thay_truy_cap_gia_va_kiem_thu_phep_tinh_that() {
        // Arrange: do not call real queryLegacyPrice during setup.
        doReturn(new BigDecimal("125.00"))
                .when(sut).queryLegacyPrice("BOOK");

        // Act: SUT's bill(...) still executes real code.
        BillReceipt receipt = sut.bill("ORD-41", "BOOK", 2);

        // Assert business behavior.
        assertEquals("ORD-41", receipt.orderId());
        assertEquals(new BigDecimal("250.00"), receipt.amount());

        // Verify truly meaningful effect through payment port.
        ArgumentCaptor<PaymentCommand> captor =
                ArgumentCaptor.forClass(PaymentCommand.class);
        verify(payment).charge(captor.capture());

        PaymentCommand sent = captor.getValue();
        assertEquals("ORD-41", sent.orderId());
        assertEquals("BOOK", sent.sku());
        assertEquals(new BigDecimal("250.00"), sent.amount());
    }

    @Test
    void dau_vao_sai_khong_duoc_truy_cap_he_thong_ngoai() {
        // Do not stub queryLegacyPrice:
        // validation must prevent reaching that legacy method.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.bill("ORD-42", "BOOK", 0)
        );

        assertEquals("invalid order", error.getMessage());
        verifyNoInteractions(payment);

        // Bounded verification for the legacy example:
        // do not call infrastructure helper when validation fails.
        verify(sut, org.mockito.Mockito.never())
                .queryLegacyPrice("BOOK");
    }

    @Test
    void loi_danh_muc_gia_khong_duoc_thanh_toan() {
        doThrow(new IllegalStateException("catalog unavailable"))
                .when(sut).queryLegacyPrice("BOOK");

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.bill("ORD-43", "BOOK", 1)
        );

        assertEquals("catalog unavailable", error.getMessage());
        verifyNoInteractions(payment);
    }
}
```

### Deliberate Choices in This Example

1. **The SUT still runs for real.** The test does not stub `bill(...)`; if quantity multiplication breaks, the amount assertion catches the bug.
2. **Only one helper with external side effects is blocked.** `queryLegacyPrice(...)` is stubbed with `doReturn` or `doThrow`, without configuring a chain of internal methods.
3. **The already-separated payment port has a seam.** `PaymentPort` is a regular mock, needing no spy and incurring no real charges.
4. **Assertions come first.** The receipt and total must be right; `ArgumentCaptor` then inspects the outbound payment command.
5. **Do not verify every helper.** Calling `queryLegacyPrice` in the main test is an implementation detail, so the main test does not lock call count or order. The validation test has a single helper verification because its goal is preventing external system access during a transitional phase.

In practice, once the infrastructure helper is extracted into a `PriceCatalog`, switch the **no-access** check to `verifyNoInteractions(priceCatalog)`. Then the test no longer needs to know any internal method names of the SUT.

### Note on Runnability

This illustrative example compiles with Java 17-compatible JUnit Jupiter and Mockito. `LegacyBillingService` and `queryLegacyPrice(...)` are not `final`, the method is not `private`, and the object is constructed with a simple constructor **that performs no I/O**. These conditions matter: if a legacy constructor opens a socket on its own, creating the spy already triggers the socket **before** the test can stub any method.

## 5. The Biggest Trap: `when(spy.method()).thenReturn(...)` Can Call the Real Method

With a regular mock:

```java
PriceCatalog catalog = mock(PriceCatalog.class);
when(catalog.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));
```

the `when(...).thenReturn(...)` pattern is completely natural. With a **spy**, however, Java evaluates `spy.method()` inside `when(...)` while setting up the stub. If unstubbed, the spy usually **executes the real method**.

In the legacy example above, this can throw an error right in Arrange:

```java
// DANGEROUS on a spy: calls real queryLegacyPrice during setup.
// when(sut.queryLegacyPrice("BOOK"))
//         .thenReturn(new BigDecimal("125.00"));
```

Use:

```java
// Suitable when avoiding real method calls during stubbing.
doReturn(new BigDecimal("125.00"))
        .when(sut).queryLegacyPrice("BOOK");
```

Similarly, to simulate a failure:

```java
doThrow(new IllegalStateException("catalog unavailable"))
        .when(sut).queryLegacyPrice("BOOK");
```

And for `void` methods on a spy:

```java
doNothing().when(spyNotifier).send(anyString());
```

In this snippet, `spyNotifier` assumes a spy with `void send(String)`; static imports for `Mockito.doNothing` and `ArgumentMatchers.anyString` are needed. Unlike on a regular mock, a `void` method on a spy can **run for real** if unstubbed. `doNothing` is useful for suppressing that side effect, though it does not replace `verify` if the test needs to prove the send call occurred.

### Example with `ArrayList`

```java
List<String> listSpy = spy(new ArrayList<>());

// WRONG if wanting to avoid the real method:
// when(listSpy.get(0)).thenReturn("fake");
// ArrayList.get(0) is called during setup and throws IndexOutOfBoundsException.

// Form that does not call real get(0) at setup time:
doReturn("fake").when(listSpy).get(0);

assertEquals("fake", listSpy.get(0));
```

This snippet requires `java.util.List`, `java.util.ArrayList`, and matching Mockito/JUnit imports. It shows **why `doReturn` is preferred when stubbing a spy**, while also serving as a warning: returning `"fake"` at index 0 even though the list remains empty makes the spy's behavior **inconsistent with `ArrayList` invariants**. Being technically valid in Mockito does not make it a well-designed test double.

### `doReturn` Has Its Own Limitations

`doReturn` can defer some type errors until runtime compared to `when(...).thenReturn(...)` because the passed value has type `Object`. Therefore, use `when(...)` on simple mocks when safe, use `doReturn(...)` for spies or restubbing that must avoid evaluating real methods, and keep stubbed values matching the return type.

## 6. A Spy Does Not Mean "Delegating Calls on the Original Object"

An easy confusion: `spy(existingObject)` is not a promise that every method will **delegate directly to the `existingObject` instance itself**. Under standard spy creation, Mockito creates a spy object with **copied state** from the passed object, rather than keeping a wrapper that forwards calls to the original object.

Illustrative example:

```java
List<String> original = new ArrayList<>();
original.add("old");

List<String> spyList = spy(original);
spyList.add("new");

assertEquals(List.of("old"), original);
assertEquals(List.of("old", "new"), spyList);

verify(spyList).add("new");
```

Interactions are recorded on **`spyList`**, not `original`. If production code still holds a reference to `original` while the test verifies `spyList`, the test may observe the wrong object.

**Do not interpret "copy" as deep copy.** Fields referencing other mutable objects may still point to shared mutable state. When a legacy class holds caches, sockets, file handles, or nested collections, copying top-level state does not make those resources safe or independent.

The preferred fix is to **pass only the spy to the SUT/caller actually using it**, and avoid mutating the original object assuming both sync state. For external resources or complex object graphs, explicit dependency ports are far more trustworthy.

## 7. Technical Limits: Constructors, `private`, `static`, `final`, and Self-Calls

Spies work in many situations, yet they are not a universal tool to "replace any Java call."

| Legacy code characteristic | What to understand | Preferred handling |
| --- | --- | --- |
| **Constructor connects to DB or writes files** | `new LegacyClass(...)` runs the constructor before `spy(...)` exists. | Extract resource initialization or inject an adapter; do not expect later stubbing to stop the constructor. |
| **`private` method** | Mockito does not allow direct stubbing/verification of private methods via standard APIs. | Extract the logic or dependency into an injectable collaborator. |
| **`static` method / global singleton** | Instance spies do not intercept static calls or replace global singletons. | Wrap behind an adapter; scoped static mocking is only a narrow legacy fallback. |
| **`final` method or `final` class** | Mock/spy capability depends on mock maker and Mockito setup; do not assume identical behavior everywhere. | Change the design boundary first; use specialized features only with clear reason. |
| **Object already referenced elsewhere** | A spy does not automatically replace existing references pointing to the original object. | Inject the right instance or substitute dependencies at creation time. |
| **Real method calls another method on `this`** | Interceptable if it is a virtual call to a mockable method; `private`/`static`/`final` and complex proxies have limits. | Do not depend heavily on internal interception; extract collaborators. |
| **Code uses other threads** | Spies do not synchronize state or establish `happens-before`. | Await deterministic completion and isolate state/threads. |
| **Code uses native I/O, framework proxies, or reflection** | Stacked proxies and real resources can make spies behave unpredictably. | Test at the appropriate layer or introduce dedicated seams. |

### Considerations If Using `CALLS_REAL_METHODS`

Another partial mock can be built with:

```java
LegacyBillingService partial =
        mock(LegacyBillingService.class, CALLS_REAL_METHODS);
```

This is not equivalent to calling `new LegacyBillingService(payment)` followed by `spy(...)`. The mock object may not be initialized by the normal business constructor; real methods expecting assigned fields may encounter `null` or invalid state.

In our `LegacyBillingService` example, `bill(...)` reads the `payment` field. If that field is uninitialized, calling a real method on a `CALLS_REAL_METHODS` mock can throw `NullPointerException`. Do not use this API to dodge a constructor responsible for initializing an object. Safer options are **real instantiation with controlled fake dependencies**, or better, **redesigning injection points**.

### About Static/Constructor Mocking

Mockito provides tools such as `MockedStatic` and `MockedConstruction` in supported configurations; they **differ** from instance spies and carry special scoping rules. If forced to use them in legacy tests, close their scope properly with `try-with-resources`, never let static mocks leak into other tests, and never treat them as a long-term architecture. This lesson does not advocate expanding into mocking every static/constructor call; the primary goal remains **limiting partial mocks and moving toward DI**.

## 8. When Is Partial Mocking Truly Acceptable?

Teams do not always have permission to modify production code before adding tests. Partial mocking is a **controlled compromise** when most of these conditions hold:

1. **There is real business behavior to lock down with characterization tests** prior to refactoring.
2. **One hard-to-extract dependency** sits behind an safely replaceable method, while critical logic still runs for real.
3. **The object's constructor is safe** in tests; it creates no side effects before the spy is formed.
4. **Very few points are stubbed, each with a clear responsibility**, e.g., a single "fetch legacy price" method.
5. **No immediate DI path is viable** without wide changes or breaking compatibility.
6. **There is a plan to phase out spying on the SUT**, replacing it with an interface/adapter at the proper boundary.

If a test must stub five interrelated internal helpers and `verify` the whole call sequence, it is no longer testing independent behavior. The test may simply be **mirroring the SUT's algorithm in Mockito**, making harmless refactors fail.

### Quick Decision Patterns

| Situation | Preference |
| --- | --- |
| One legacy method reads DB, remaining calculation is self-contained, constructor is safe. | A spy with `doReturn` is an acceptable temporary workaround. |
| External port is already a constructor-injected interface. | Use a mock/stub for the interface; do not spy the SUT. |
| Dependency data involves multiple reads/writes and observable state. | Use an in-memory fake for a suitable interface. |
| Want to verify how many times `private calculateTotal` ran. | Avoid spying to verify helpers; assert the total returned by the public method. |
| Constructor opens a network connection at creation time. | Cannot be blocked by `doReturn` after `spy(new ...)`; needs a seam or another test layer. |
| Want to simulate an error from the payment gateway. | Mock the port + `doThrow` or `thenThrow` as appropriate. |
| Need to verify correctness of JDBC transactions. | Integration test with an appropriate database setup, not a spy. |

## 9. Refactoring Path: Moving Legacy Dependencies Outside the SUT

Suppose we are allowed to modify part of the code. Instead of having `LegacyBillingService` fetch prices via an internal method, create a port:

```java
interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}
```

Move legacy system access into a real adapter:

```java
final class LegacyPriceCatalogAdapter implements PriceCatalog {
    private final LegacyPriceClient client;

    LegacyPriceCatalogAdapter(LegacyPriceClient client) {
        this.client = client;
    }

    @Override
    public BigDecimal unitPrice(String sku) {
        return client.lookupPrice(sku);
    }
}
```

Here `LegacyPriceClient` is an illustrative infrastructure type with `BigDecimal lookupPrice(String)`; concrete connection setup, transactions, and exception handling depend on the real application. The key idea is **putting infrastructure-access logic into the adapter**, rather than duplicating it in fakes.

After refactoring, the SUT uses only injected ports:

```java
final class BillingService {
    private final PriceCatalog catalog;
    private final PaymentPort payment;

    BillingService(PriceCatalog catalog, PaymentPort payment) {
        this.catalog = catalog;
        this.payment = payment;
    }

    BillReceipt bill(String orderId, String sku, int quantity) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("invalid order");
        }

        BigDecimal unitPrice = catalog.unitPrice(sku);
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalStateException("invalid catalog price");
        }

        BigDecimal total =
                unitPrice.multiply(BigDecimal.valueOf(quantity));
        payment.charge(new PaymentCommand(orderId, sku, total));
        return new BillReceipt(orderId, total);
    }
}
```

`PaymentPort`, `PaymentCommand`, and `BillReceipt` have the same meaning and signatures as in the complete example in Section 4. When moved into real production code, they belong in appropriate packages. `BillingService` no longer contains a DB-access method that tests must replace separately; the constructor explicitly declares dependencies.

The test becomes shorter:

```java
@ExtendWith(MockitoExtension.class)
class BillingServiceTest {
    @Mock PriceCatalog catalog;
    @Mock PaymentPort payment;

    @Test
    void tinh_tien_dung_va_gui_lenh_thanh_toan() {
        BillingService sut = new BillingService(catalog, payment);

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        BillReceipt receipt = sut.bill("ORD-51", "BOOK", 2);

        assertEquals(new BigDecimal("250.00"), receipt.amount());
        verify(payment).charge(
                new PaymentCommand(
                        "ORD-51", "BOOK", new BigDecimal("250.00")));
    }
}
```

Because `PaymentCommand` is a `record`, the final verification can compare field equality directly. An `ArgumentCaptor` is unnecessary when an expected object captures the entire contract. For DTOs with many fields or unsuitable `equals`, a captor can be used instead.

**Biggest benefit:** the test now depends on the **`PriceCatalog` contract**, not on the internal method name `queryLegacyPrice`. When price-lookup mechanics change, behavior tests on `BillingService` remain valid.

### Practical Transition Steps

1. **Capture current behavior** with selective characterization tests, temporarily using a spy if needed.
2. **Identify external resource boundaries**: DB, HTTP, clock, filesystem, singletons.
3. **Extract a small interface** describing exactly what the SUT needs, without dumping the entire infrastructure API into it.
4. **Wrap the legacy implementation in an adapter**; keep retry/exception policies and I/O properly inside the adapter.
5. **Convert the SUT to constructor injection** for the adapter or interface.
6. **Replace the SUT spy with a real object plus mocked/faked interfaces** in unit tests.
7. **Test the adapter separately** with integration/contract tests where needed, rather than forcing unit tests to simulate a real DB.
8. **Delete stubbing of internal methods** once the seam is stable, reducing implementation coupling.

Do not perform wide architectural refactoring while simultaneously changing all business rules without protective tests: small incremental steps make isolating faults much easier.

## 10. Do Not Mock the Very Behavior Under Test

This is the most common logical mistake with partial mocks:

```java
LegacyBillingService sut = spy(new LegacyBillingService(payment));

// WRONG test goal if intending to test the calculation:
// doReturn(new BillReceipt("ORD-41", new BigDecimal("250.00")))
//         .when(sut).bill("ORD-41", "BOOK", 2);

// Asserting this result only confirms the value SET BY THE TEST.
```

If `bill` is stubbed, the real calculation never runs. `assertEquals(250.00, sut.bill(...).amount())` will pass even if the real billing math is broken.

**Stub only what cannot be brought safely into the test**, such as a data source or effect port; never stub the functionality being proven.

A subtler variation:

```java
// If the test wants to verify the calculateTotal(...) algorithm,
// do not stub calculateTotal(...) itself and merely verify bill(...).
```

Distinguish **business logic** from **infrastructure dependencies** by responsibility, not by whether a method sits in the same class. When a method sits in the same class due to legacy design, that is a reason to extract a seam, not a license to mock every method.

## 11. `verify` on a Spy and the Risk of Brittle Tests

A spy supports recording invocations, for example:

```java
verify(sut).queryLegacyPrice("BOOK");
```

This line may be valid, yet ask:

- Does the business requirement mandate calling a **method specifically named `queryLegacyPrice`**, or merely producing the right total?
- If price lookup moves behind a cache or adapter without changing the total, should the test fail?
- If the method runs twice instead of once with no significant external effect, is the call count part of the contract?

In most billing unit tests, **asserting the total** and **verifying the charge command** are far more meaningful than verifying internal helpers. Use `verify(sut)` on a helper only when it is a **deliberate characterization test** locking legacy behavior temporarily, and document why.

For error branches, proving **the DB was never touched** still matters. Yet the cleaner form after extracting the adapter is:

```java
verifyNoInteractions(catalog);
verifyNoInteractions(payment);
```

where `catalog` is an injected `PriceCatalog` mock. The test does not care whether the port is called from a helper or through which internal code structure.

### Do Not Overuse `verifyNoMoreInteractions`

`verifyNoMoreInteractions(spy)` demands that every remaining interaction on the spy be verified and can lock down many legitimate internal calls. Adding this API after every test "to be thorough" usually backfires. Similarly, `InOrder` should be used only when **the ordering of certain effects** is a contract, not to record every line of a legacy algorithm.

## 12. Which Test Double Fits Each Dependency?

Suppose `LegacyBillingService` must read prices, update orders, and emit events. You can combine:

| Dependency | Suitable test double | What the test should check |
| --- | --- | --- |
| SKU price catalog | Stub/mock returning prices; `Map`-backed fake if simple state is needed. | SUT computes the right total. |
| Order read/write repository | In-memory fake when state needs inspection. | Final state after operations. |
| Payment gateway | Mockito mock. | Charge command has right amount; not called on error paths. |
| Notification port | Mockito mock. | Sent only on required branches, with accurate payload. |
| System clock | Fixed `Clock` injected into SUT. | Results do not depend on wall-clock time. |
| Unextracted legacy I/O helper | Spy SUT with **one truly necessary stub**, temporarily. | Real logic runs; document replacement path. |

When a request built by the SUT needs inspection, use `ArgumentCaptor` or `argThat(...)`. When a dependency needs dynamic calculation from arguments, a short `Answer` can be reasonable. Once an `Answer` starts holding `Map`s, counters, and multi-method logic, prefer an explicit fake instead of growing stubbing setup.

**A spy does not replace all of the tools above.** It is a mechanism for mixing real and mocked behavior on one specific object, carrying higher risk when that object already has external side effects.

## 13. Risk Categories Often Hidden by Partial Mocking

### 13.1. Initialization Behavior Already Ran Before Stubbing

```java
// Constructor already ran before spy:
LegacyBillingService real = new LegacyBillingService(payment);
LegacyBillingService wrapped = spy(real);
```

If the constructor made network calls, creating `wrapped` cannot undo those side effects. Change the constructor or initialization point instead of trying to stub afterward.

### 13.2. Real Resources Still Sit Inside Fields

`spy(real)` can hold field references to a real `DataSource`, `Socket`, `Path`, or singleton. Even if one method is stubbed, other unstubbed methods can still use those fields. Never treat a spy as a security sandbox or I/O sandbox.

### 13.3. Calling the Wrong Object Reference

If the SUT or caller still uses `real` while the test tracks `wrapped`, `verify(wrapped)` will miss the calls. Check the exact instance the code actually uses; constructor injection makes this easier.

### 13.4. Global State or Parallel Test Execution

A static cache, default timezone, system property, or singleton can break test independence. A spy does not clear global state. Use isolated fixtures, injected clocks, and properly closed mock scopes; process-wide state changes must be managed separately and not run in parallel indiscriminately.

### 13.5. Missing Failures of Real Infrastructure

A `doReturn(125.00)` stub does not prove the real DB returns valid `BigDecimal` values, handles timeouts properly, or avoids duplicate transactions. Unit tests on a spy check only the real code executed in the simulated environment. Adapters and infrastructure need separate tests at the proper layer.

### 13.6. Equating a Spy with Successful Integration

If a test uses `spy` yet stubs every network call, that test is **not an integration test**. Do not use the count of real classes in a test to measure integration coverage. Which real boundaries actually execute is what matters.

## 14. When Should You Drop a Spy Immediately Instead of Using It Temporarily?

Fix the design first if you encounter any of these signals:

- The constructor or static initializer **always causes side effects** and has no safe initialization path.
- Most methods of the SUT must be stubbed just for the test to run.
- Tests need access to `private` internals or reflection to mutate state.
- Tests keep failing whenever helpers change even though business outputs stay identical.
- Multiple tests share one mutable spy or must call `reset(...)` to pass the next test.
- You cannot state accurately which calls still run for real.
- You need guarantees around concurrency, transactions, or network behavior that a spy cannot provide.

In those cases, investing in seams or higher-level tests pays off far more than extending partial mocking.

## 15. Checklist When Forced to Write Legacy Tests with a Spy

1. **Identify the SUT and public behavior** under test, e.g., `bill(...)` computes the total and requests the right charge.
2. **List potential side effects** from constructors, field initializers, real methods, static calls, and singletons.
3. **Ensure safe initialization:** no network calls or file writes just to build the spy.
4. **Stub only infrastructure methods that truly cannot be extracted yet**; never stub the business logic being verified.
5. **Use `doReturn`, `doThrow`, `doNothing`, or `doAnswer` appropriately** when avoiding real method calls during setup.
6. **Do not assume every method is interceptable**, especially `private`/`static`/`final` or code wrapped in special proxies.
7. **Exercise the SUT via its public API**, rather than just calling a mock and proving Mockito returns what was set up.
8. **Assert outcomes, state, or exceptions first**, then verify critical side effects at boundaries.
9. **Avoid verifying internal helpers and full execution order**, unless clearly required or part of a temporary characterization test.
10. **Create fresh spies/mocks per test**; do not share state or use `reset` to hide bugs.
11. **Document test gaps:** whatever was stubbed has not been verified against real code.
12. **Propose the exit path:** extract interfaces and adapters, switch to constructor injection, and eliminate the SUT spy.

## 16. Self-Check Questions

**1. Why can `when(spy.queryLegacyPrice("BOOK")).thenReturn(...)` fail right in the Arrange section?**  
Because `spy.queryLegacyPrice(...)` is evaluated while constructing the `when` expression; the real method can run and throw an error or perform I/O. Use `doReturn(value).when(spy).queryLegacyPrice("BOOK")` when avoiding execution during stubbing.

**2. A spy of the SUT stubs `bill(...)`, and the test asserts the value returned by that stub. Does that test prove the billing calculation logic?**  
No. The SUT never ran the business logic under test, so the assertion only confirms the response configured by the test itself.

**3. Does creating a spy after the constructor already opened a network connection stop that connection?**  
No. The constructor already ran before `spy(...)`. Refactor the initialization point or test at an appropriate layer.

**4. If you call `spy(original)` and mutate the spy, can you assume `original` receives every change?**  
No. Standard spies do not guarantee direct delegation to the original object; spy state may be copied while nested references may be shared. Always use the right instance.

**5. If the goal is checking the total amount, should you verify `queryLegacyPrice` was called once or assert the total from `bill(...)`?**  
Prefer asserting the total and business effects. Internal helper call counts should be checked only when explicitly required or in bounded characterization tests.

**6. Is `mock(LegacyBillingService.class, CALLS_REAL_METHODS)` equivalent to `spy(new LegacyBillingService(payment))`?**  
No. A partial mock using `CALLS_REAL_METHODS` may not have fields initialized by the business constructor like a real object, causing real methods to run with invalid state.

**7. If a helper method is `private` or `static`, can an instance spy replace it directly with standard `doReturn`?**  
Not via standard instance stubbing for `private`/`static`. Introduce a proper seam; other specialized techniques carry limitations and do not replace refactoring.

**8. When is a legacy spy temporarily acceptable?**  
When the constructor is safe, critical logic runs for real, only one or very few infrastructure calls need interception, and there is a plan to move to DI/adapters.

**9. After extracting `PriceCatalog` out of `LegacyBillingService`, how should the test change?**  
Instantiate a real `BillingService` via constructor injection with a mocked/faked `PriceCatalog` and mocked `PaymentPort`. Stub the catalog, call the SUT, and assert the result; no SUT spy is needed.

**10. Does using a spy and stubbing all DB access prove real transactions work properly?**  
No. The test only proves the real code ran in a simulated environment. Transactions, SQL, and connection errors require appropriate integration/contract tests.

**Conclusion:** Spies and partial mocks can help **incrementally test and modernize legacy Java code**, yet they are safe only when stubbed methods are tightly bounded, real-method side effects are understood, and the SUT executes the logic under verification. Prefer `doReturn`/`doThrow` to avoid calling real helpers during setup, do not lock tests to every internal interaction, and treat each legacy partial mock as **technical debt with a roadmap toward dependency injection, adapters, stubs/fakes, and mocks at proper boundaries**.
