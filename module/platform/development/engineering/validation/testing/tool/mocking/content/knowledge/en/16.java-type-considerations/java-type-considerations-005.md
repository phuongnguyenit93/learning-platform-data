# Records and Sealed Types: Technical Considerations and Intended Use

In the **Java Type Considerations** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practice using test doubles and Mockito to isolate dependencies in Java unit tests. Two language features frequently appearing in modern codebases are **records** (data-carrier types) and **sealed types** (types restricting which classes are allowed to extend or implement them). They are very useful for modeling input data, events, and success/failure outcomes, yet they also change how you decide which objects **should be instantiated for real**, **should be mocked**, and **should be verified** in tests.

**Guiding principle:** never mock an object merely because Mockito allows it. **Records** should generally be instantiated for real to take advantage of value-based comparison; **sealed types** should generally be represented by concrete real cases to test each business branch. Use Mockito mainly for boundary **collaborators** such as repositories, payment gateways, or publishers, applying `when(...).thenReturn(...)`, argument matchers, `verify`, and `ArgumentCaptor` judiciously.

This lesson uses **Java 17**, which supports both records and sealed classes/interfaces without preview flags. The `instanceof` pattern matching examples shown are also stable syntax on Java 17.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a record generates its constructor, accessors, `equals`, `hashCode`, and `toString`; understand **shallow immutability** limits.
2. Model finite outcomes using `sealed interface`, `permits`, and `record` subtypes.
3. Distinguish **data/domain types** from **dependency ports** and choose real objects or test doubles appropriately.
4. Write JUnit 5/Mockito unit tests covering approval, rejection, and transient error branches without mocking records or sealed roots.
5. Recognize issues involving final types, equality, mutable collections, pattern matching, extensibility, and tests brittle to refactoring.

## 2. What Is a Record and Why Does It Fit Test Data?

A record describes a set of **named, typed data components**. For example, a payment request:

```java
record PaymentRequest(String orderId, long amountVnd) {}
```

With this declaration, Java provides the essential members:

| Generated Member | Example Usage | Significance for Tests |
| --- | --- | --- |
| Canonical constructor | `new PaymentRequest("ORD-7", 300_000L)` | Creates real input data rather than a mock. |
| Component-named accessors | `request.orderId()`, `request.amountVnd()` | Reads fields with clear names; records do not generate `getOrderId()`. |
| `equals(Object)` | `assertEquals(expected, actual)` | Compares component values per the record contract. |
| `hashCode()` | Used in `Set`/`Map` | Obeys the corresponding contract with `equals`. |
| `toString()` | Displays `PaymentRequest[orderId=..., amountVnd=...]` | Often helpful when assertions fail. |

A record is a **class**, implicitly `final`, extending `java.lang.Record`; it cannot `extends` arbitrary classes. It **can implement interfaces**, including a sealed interface if listed among permitted subtypes.

A record is a **nominal type**: two differently named records are not interchangeable even with identical components. For example, `PaymentRequest(String id, long amount)` and `RefundRequest(String id, long amount)` are distinct types. This is advantageous when two concepts carry distinct business rules.

### Value Equality Makes Tests Shorter

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

PaymentRequest first = new PaymentRequest("ORD-7", 300_000L);
PaymentRequest sameData = new PaymentRequest("ORD-7", 300_000L);
PaymentRequest different = new PaymentRequest("ORD-7", 400_000L);

assertEquals(first, sameData);
assertNotEquals(first, different);
assertEquals("ORD-7", first.orderId());
assertEquals(300_000L, first.amountVnd());
```

These assertions verify real data; `mock(PaymentRequest.class)` is unnecessary. When the SUT passes a record to a collaborator, Mockito can also match arguments using `equals`:

```java
// After the SUT calls gateway.charge(...) with the matching PaymentRequest:
verify(gateway).charge(new PaymentRequest("ORD-7", 300_000L));
```

This `verify` assumes `gateway` is a mock that received the call from the SUT. Direct comparison is clearer than an `ArgumentCaptor` when the test knows the entire expected record.

### Enforcing Invariants With a Compact Constructor

Using a record does not guarantee input data is valid. You can define a **compact constructor** to enforce invariants upon instantiation:

```java
record PaymentRequest(String orderId, long amountVnd) {
    PaymentRequest {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}
```

The syntax `PaymentRequest { ... }` is a compact canonical constructor. Component values are assigned to their corresponding fields after the constructor body runs; do not write `this.orderId = ...` inside a compact constructor.

Unit tests for invariants test the **data type directly**, not interactions:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

assertThrows(
        IllegalArgumentException.class,
        () -> new PaymentRequest("", 300_000L));

assertThrows(
        IllegalArgumentException.class,
        () -> new PaymentRequest("ORD-7", 0));
```

If normalization is needed, you can reassign constructor parameters, such as `orderId = orderId.trim();` after checking non-null. The test should then verify the accessor returns the normalized value. Whether to normalize or reject should stem from the business contract, not merely test convenience.

## 3. Records Do Not Guarantee Deep Immutability

Record fields are `final`, yet **objects referenced by those fields** can still change if they themselves are mutable. For example:

```java
import java.util.ArrayList;
import java.util.List;

record DeliveryBatch(List<String> orderIds) {}

List<String> source = new ArrayList<>(List.of("ORD-1"));
DeliveryBatch batch = new DeliveryBatch(source);

source.add("ORD-2");

// The record reference did not change, but the List contents mutated.
assertEquals(List.of("ORD-1", "ORD-2"), batch.orderIds());
```

This has consequences in tests: an object passed by the SUT to a mock may be mutated **after** the call, and `ArgumentCaptor` holds the reference without taking a snapshot. A test inspecting the captured data later might see the final state rather than the state at call time.

For collections of immutable elements like `String`, you can create a defensive immutable copy:

```java
import java.util.List;
import java.util.Objects;

record DeliveryBatch(List<String> orderIds) {
    DeliveryBatch {
        orderIds = List.copyOf(
                Objects.requireNonNull(orderIds, "orderIds"));
    }
}
```

`List.copyOf` returns an unmodifiable list detached from additions/removals on a mutable input list (it may reuse an already unmodifiable list). It also forbids `null` elements. However, if elements inside are mutable objects, this **does not deep-copy each element**.

### Equality Pitfall With Arrays

A record's generated `equals` compares each component. For an **array** component, Java's default array `equals` compares **references**, not contents:

```java
record BinaryPayload(byte[] bytes) {}

BinaryPayload left = new BinaryPayload(new byte[]{1, 2});
BinaryPayload right = new BinaryPayload(new byte[]{1, 2});

// Two distinct byte[] references despite identical contents:
assertNotEquals(left, right);
```

If the contract requires comparing array contents, design a dedicated value type with appropriate `equals`/`hashCode` or represent the data with a structure having value equality semantics. If data is sensitive to mutation, also defend in both constructor **and** accessor; cloning only on construction is insufficient if the accessor exposes the internal array.

**Impact on Mockito:** `verify(mock).send(new BinaryPayload(new byte[]{1,2}))` can fail even when byte contents match, because the default record uses array reference equality. Verify according to the contract using `argThat`, a captor followed by `assertArrayEquals`, or refine the value type design if long-term value equality is desired.

## 4. Sealed Types: Closing the Set of Permitted Subtypes

A record describes a **concrete value**. A sealed type solves a different problem: restricting which types may directly extend or implement a type.

Suppose a payment gateway result has three defined states:

- **Charge approved:** carries a transaction ID.
- **Charge rejected:** carries a business reason.
- **Temporarily unknown/unavailable:** carries a technical error code.

We can model this using a sealed interface and records:

```java
sealed interface ChargeResult
        permits ChargeApproved, ChargeRejected, ChargeUnavailable {}

record ChargeApproved(String transactionId)
        implements ChargeResult {
    ChargeApproved {
        if (transactionId == null || transactionId.isBlank()) {
            throw new IllegalArgumentException(
                    "Transaction ID is required");
        }
    }
}

record ChargeRejected(String reason)
        implements ChargeResult {}

record ChargeUnavailable(String errorCode)
        implements ChargeResult {}
```

These records are implicitly `final`, satisfying sealed hierarchy rules. If a permitted subtype is a non-record class or interface, it must declare its inheritance path explicitly using `final`, `sealed`, or `non-sealed` (depending on type and role). Types **directly permitted** to implement/extend a sealed type must comply with Java's module/package restrictions.

```mermaid
flowchart TD
    R["sealed interface ChargeResult"] --> A["record ChargeApproved<br/>final"]
    R --> B["record ChargeRejected<br/>final"]
    R --> C["record ChargeUnavailable<br/>final"]
```

**You cannot arbitrarily add `class FakeChargeResult implements ChargeResult` in a test** if it is not in the permitted subtype list. That is the whole point of `sealed`: keeping the variant set controlled. If library consumers or plugins should extend freely, sealing a public API may be the wrong choice.

### How Do `final`, `sealed`, and `non-sealed` Differ?

| Keyword | Meaning | Use Case |
| --- | --- | --- |
| `final` | Prevents further subclassing. | Hierarchy leaves; records are implicitly final. |
| `sealed` | Allows only listed/permitted direct subtypes. | Business states with an intentionally finite set of variants. |
| `non-sealed` | Lifts the sealed restriction on that branch. | Intentionally allowing open extension on one branch after extending a sealed type. |

Not every hierarchy should be sealed. For **PaymentGateway**, **Repository**, and dependency ports that need fakes/mocks across projects, a **regular interface** is usually far more flexible. For **ChargeResult**, which represents a finite business outcome, sealing communicates that callers should account for known states.

### Java 17 and Pattern Matching: Avoid Relying on Preview Features

Java 17 supports stable `instanceof` pattern matching:

```java
ChargeResult result = new ChargeApproved("TX-101");

if (result instanceof ChargeApproved approved) {
    System.out.println(approved.transactionId());
} else if (result instanceof ChargeRejected rejected) {
    System.out.println(rejected.reason());
} else if (result instanceof ChargeUnavailable unavailable) {
    System.out.println(unavailable.errorCode());
}
```

**Pattern matching for `switch` over sealed types is not a stable feature in Java 17**; in Java 17 it is a preview feature. Do not write Java 17 documentation expecting `switch (result) { case ChargeApproved a -> ... }` without mentioning preview flags and build setup. Starting in Java 21, pattern matching for `switch` became standard and lets the compiler check exhaustiveness over sealed hierarchies. In the Java 17 examples here, we use `if/else if` with `instanceof`.

Remember: `if/else if` **does not provide compile-time exhaustiveness checks** like a proper pattern switch. Whenever a new subtype is added, tests must add corresponding cases and the SUT must handle that branch per the contract.

## 5. Complete Example: Real Records as Data, Real Sealed Types as Results

In this payment example, `PaymentService` is the real **SUT**. It receives a real `PaymentRequest`, calls an external `PaymentGateway`, and publishes `ReceiptIssued` only when the gateway returns `ChargeApproved`.

These components can be placed in a package-private Java file within the same package during practice; records and sealed interfaces are stable in Java 17.

### Production Code

```java
import java.util.Objects;

record PaymentRequest(String orderId, long amountVnd) {
    PaymentRequest {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}

sealed interface ChargeResult
        permits ChargeApproved, ChargeRejected, ChargeUnavailable {}

record ChargeApproved(String transactionId) implements ChargeResult {
    ChargeApproved {
        if (transactionId == null || transactionId.isBlank()) {
            throw new IllegalArgumentException(
                    "Transaction ID is required");
        }
    }
}

record ChargeRejected(String reason) implements ChargeResult {}
record ChargeUnavailable(String errorCode) implements ChargeResult {}

record ReceiptIssued(String orderId, String transactionId, long amountVnd) {}

interface PaymentGateway {
    ChargeResult charge(PaymentRequest request);
}

interface ReceiptPublisher {
    void publish(ReceiptIssued receipt);
}

final class PaymentService {
    private final PaymentGateway gateway;
    private final ReceiptPublisher publisher;

    PaymentService(PaymentGateway gateway, ReceiptPublisher publisher) {
        this.gateway = gateway;
        this.publisher = publisher;
    }

    ChargeResult pay(PaymentRequest request) {
        Objects.requireNonNull(request, "request");

        ChargeResult result = gateway.charge(request);

        if (result instanceof ChargeApproved approved) {
            publisher.publish(new ReceiptIssued(
                    request.orderId(),
                    approved.transactionId(),
                    request.amountVnd()));
            return result;
        }

        if (result instanceof ChargeRejected
                || result instanceof ChargeUnavailable) {
            // Failed or unknown: do not issue a success receipt.
            return result;
        }

        // This example treats a null result as a collaborator contract violation.
        throw new IllegalStateException("Unexpected charge result");
    }
}
```

Each type has a clear responsibility:

| Type | Role | Should It Be Mocked in `PaymentService` Unit Tests? |
| --- | --- | --- |
| `PaymentRequest` | Input data with invariants | **No.** Instantiate a real record. |
| `ChargeApproved`, `ChargeRejected`, `ChargeUnavailable` | Business result states | **No.** Return real records from gateway stubs. |
| `ReceiptIssued` | SUT output event | **No.** Use a real record as expected value. |
| `PaymentGateway` | External payment gateway | **Should isolate** via mock/stub or appropriate fake. |
| `ReceiptPublisher` | External event publisher | **Should isolate** via mock; verify important interactions. |
| `PaymentService` | SUT under test | **Do not mock.** Execute real logic. |

Business flow diagram:

```mermaid
flowchart LR
    T["JUnit 5 test"] --> S["Real PaymentService"]
    S --> G["Mock PaymentGateway<br/>returns real ChargeResult"]
    G --> A{"Sealed ChargeResult"}
    A -->|ChargeApproved| P["Mock ReceiptPublisher<br/>must receive ReceiptIssued"]
    A -->|ChargeRejected| N["Do not publish receipt"]
    A -->|ChargeUnavailable| N
```

A sealed hierarchy models the gateway's output contract. It **does not enforce the rule** "publish a receipt only on approval"; that logic still resides in `PaymentService` and is verified by unit tests.

## 6. JUnit 5 + Mockito Unit Tests for Each Sealed Type Branch

Assuming the project includes JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`, create `PaymentServiceTest.java` in the same package as the production types:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptPublisher publisher;

    private PaymentService sut;

    @BeforeEach
    void setUp() {
        sut = new PaymentService(gateway, publisher);
    }

    @Test
    void approvedPaymentPublishesReceiptWithExactData() {
        // Arrange: real values, isolating only dependency ports.
        PaymentRequest request = new PaymentRequest("ORD-7", 300_000L);
        when(gateway.charge(request))
                .thenReturn(new ChargeApproved("TX-101"));

        // Act: run the real SUT.
        ChargeResult actual = sut.pay(request);

        // Assert: record equality checks the state.
        assertEquals(new ChargeApproved("TX-101"), actual);

        // Important business interactions.
        verify(gateway).charge(
                new PaymentRequest("ORD-7", 300_000L));
        verify(publisher).publish(
                new ReceiptIssued("ORD-7", "TX-101", 300_000L));
    }

    @Test
    void rejectedPaymentMustNotPublishSuccessfulReceipt() {
        PaymentRequest request = new PaymentRequest("ORD-8", 200_000L);
        ChargeRejected rejected = new ChargeRejected("Limit exceeded");
        when(gateway.charge(request)).thenReturn(rejected);

        ChargeResult actual = sut.pay(request);

        assertEquals(rejected, actual);
        verifyNoInteractions(publisher);
    }

    @Test
    void unavailablePaymentMustNotPublishSuccessfulReceipt() {
        PaymentRequest request = new PaymentRequest("ORD-9", 120_000L);
        ChargeUnavailable unavailable = new ChargeUnavailable("TIMEOUT");
        when(gateway.charge(request)).thenReturn(unavailable);

        ChargeResult actual = sut.pay(request);

        assertEquals(unavailable, actual);
        verifyNoInteractions(publisher);
    }

    @Test
    void nullGatewayResultFailsFastWithoutPublishing() {
        PaymentRequest request = new PaymentRequest("ORD-10", 90_000L);
        when(gateway.charge(request)).thenReturn(null);

        assertThrows(IllegalStateException.class,
                () -> sut.pay(request));
        verifyNoInteractions(publisher);
    }

    @Test
    void nullRequestFailsBeforeGatewayIsContacted() {
        assertThrows(NullPointerException.class, () -> sut.pay(null));
        verifyNoInteractions(gateway, publisher);
    }
}
```

### Explaining the Testing Strategy

**Approved case:** stub `PaymentGateway` to return `new ChargeApproved("TX-101")`—a **real record**, with no need to mock the sealed type. The SUT checks the variant and publishes a real `ReceiptIssued`. `assertEquals` and `verify` protect the exact order ID, transaction ID, and amount. Thanks to record `equals`, no captor is needed just to inspect known components.

**Rejected case:** stub returns `ChargeRejected`, then verify the SUT returns the exact status and **does not publish a success receipt**. `verifyNoInteractions(publisher)` is a meaningful assertion, not an arbitrary internal check.

**Unavailable case:** stub returns `ChargeUnavailable`, and the SUT still does not issue a receipt. In real payment applications, a "gateway timeout" **does not guarantee the customer was not charged**; the state may require reconciliation, safe retries, or idempotency. This example only verifies that the SUT does not publish a **success receipt** without confirmation.

**Null result case:** `sealed interface` does not prevent a Java reference from holding `null`. Therefore, the SUT must decide how to handle `null` from a collaborator violating its contract. In this example, it throws `IllegalStateException`. The test does not treat `null` via `assertEquals` as an allowed business state.

**Null request case:** `Objects.requireNonNull` rejects before touching the gateway. The test confirms no I/O occurs on early rejection.

Note that `MockitoExtension` initializes and manages mocks per test; no mocking or subclassing of records/final classes is required here.

## 7. When Is `ArgumentCaptor` Needed With Records?

Direct record comparison is not always sufficient. If the SUT constructs an event with many components where some values are generated at runtime, `ArgumentCaptor` lets you inspect the exact argument sent.

For instance, replacing the **single line** verifying `ReceiptIssued` in the approval test with:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;

ArgumentCaptor<ReceiptIssued> captor =
        ArgumentCaptor.forClass(ReceiptIssued.class);

verify(publisher).publish(captor.capture());

ReceiptIssued issued = captor.getValue();
assertEquals("ORD-7", issued.orderId());
assertEquals("TX-101", issued.transactionId());
assertEquals(300_000L, issued.amountVnd());
```

This is a **snippet placed inside a test that has already run the SUT**, not a standalone Java file. `capture()` collects the argument on the verified `publish` call; `getValue()` returns the most recently captured argument.

**When to use it?** When inspecting only a few fields, checking relationships across fields, or dealing with components inconvenient to compare as a whole. When all values are known beforehand as in this example, `verify(publisher).publish(new ReceiptIssued(...))` remains shorter.

### Sealed Types Do Not Replace Matchers

Suppose you want to assert the gateway returned a specific variant; you can use JUnit Jupiter's `assertInstanceOf` and then read components:

```java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

ChargeResult actual = sut.pay(request);
ChargeApproved approved =
        assertInstanceOf(ChargeApproved.class, actual);
assertEquals("TX-101", approved.transactionId());
```

This assumes the gateway was stubbed to return `ChargeApproved` for a valid `request` in the success branch; it is an **alternative** to part of the assertion in the full test. `assertEquals(new ChargeApproved("TX-101"), actual)` is even shorter and checks the entire value. Choose assertions that clarify requirements rather than adding matchers or captors merely because they exist.

## 8. Mockito With Records and Sealed Types: Technical Limits

### Records Are Final: Can They Be Mocked?

Records are `final`. Modern Mockito can mock some final classes/records when supported by the mock maker (for instance, Mockito 5 uses the inline mock maker by default in common setups). However, this capability **depends on version, mock maker, runtime configuration, and execution environment**, so do not assume every project can run `mock(MyRecord.class)`.

More importantly, for **pure data records**, mocking usually **defeats the purpose of the test**:

```java
// Anti-pattern: bypasses the record's data and invariants.
PaymentRequest mockedRequest = mock(PaymentRequest.class);
when(mockedRequest.orderId()).thenReturn("ORD-7");
when(mockedRequest.amountVnd()).thenReturn(300_000L);
```

This illustrates an anti-pattern on runtimes supporting final mocking. It skips `PaymentRequest`'s validating constructor and merely tests Mockito returning stubbed values. Replace it with:

```java
PaymentRequest request = new PaymentRequest("ORD-7", 300_000L);
```

This ensures the test always uses data with real invariants and leverages value equality.

### Should You Mock a Sealed Interface Directly?

**Do not treat `mock(ChargeResult.class)` as a default option.** Java restricts which classes may implement `ChargeResult`, preventing subclass-based mock makers from generating arbitrary implementations. Under some Mockito/mock maker setups, mocking a sealed interface may even be unsupported or unstable. Even when workarounds exist, mocking a result type offers no conceptual value compared to constructing real variants.

A more durable approach in this lesson:

```java
PaymentGateway gateway = mock(PaymentGateway.class);
PaymentRequest request = new PaymentRequest("ORD-7", 300_000L);
ChargeResult approved = new ChargeApproved("TX-101");

when(gateway.charge(request)).thenReturn(approved);
```

`PaymentGateway` is a **regular interface**, appropriate for isolation. `ChargeApproved` is a **real domain value**. There is no need to create a `FakeChargeResult` outside the `permits` list—doing so would violate Java's constraints.

### Are Sealed Types Appropriate for Repository/Gateway Interfaces?

Consider extensibility:

- **Finite domain results:** `ChargeResult` with approved/rejected/unavailable makes great sense when controlling states and aiming for exhaustive handling.
- **External extension points:** `PaymentGateway` or `Repository` often require multiple implementations (production, test fakes, environment adapters). Sealing them can cause unnecessary friction.
- **Public library design:** adding a new subtype to a sealed hierarchy can break client assumptions, particularly with exhaustive pattern switches in Java 21+. Weigh API versioning and compatibility.

Do not equate **needing Mockito** with **avoiding Java records/sealed types**. Both fit together cleanly when responsibilities are placed properly: **real values in the domain, doubles at the boundary**.

## 9. Records and Sealed Types Do Not Automatically Guarantee Full Correctness

### Records Do Not Replace Validation or State Modeling

Records model values cleanly, yet without written invariants, `new PaymentRequest("", -1L)` remains syntactically valid. A record holding a mutable `List` is not deeply immutable. A record holding an array does not automatically compare contents. When using records as DTOs across JSON, ORMs, or messaging, verify framework support: constructor binding, serialization, mapping, and proxy generation vary by library and version. Do not pick a record solely to reduce boilerplate while overlooking how the runtime instantiates it.

### Sealed Types Do Not Prevent `null` or Incomplete Business Branching

`ChargeResult` is sealed, yet `gateway.charge(request)` can still return `null` if a collaborator breaks its contract, especially with unstubbed mocks. `sealed` does not prevent that automatically. Exhaustive state handling does not happen automatically either if the SUT writes `if (result instanceof ChargeApproved)` and ignores remaining branches. In Java 17, using `instanceof` does not force developers to handle every variant.

Furthermore, the business meaning of `ChargeUnavailable` must be clearly defined: a timeout may mean **unknown outcome**, not necessarily **transaction rejected**. That is a domain distinction highlighted by sealed types, though code and tests must still implement the right handling behavior.

### Changing Components Affects Equality and Contracts

Adding `currency` or `timestamp` to `ReceiptIssued` changes the Java-generated constructor, `equals`, and `toString`, which can affect tests. Tests comparing the entire record will catch that change—which is good **when the new component belongs to the contract**. If a technical timestamp is irrelevant to a test, `ArgumentCaptor` or selective assertions can avoid coupling tests to out-of-scope details.

Conversely, modifying a sealed hierarchy by adding `ChargePending` may leave tests covering only the three old states green even though the SUT does not handle the new state yet. Update use cases, handling logic, and test cases whenever expanding variants.

## 10. Choosing Assertions and Test Doubles by Role

From Mockito's perspective, **a test double's role is not dictated by the library name**. A `@Mock PaymentGateway` object can:

- Act as a **stub** when `when(gateway.charge(request)).thenReturn(new ChargeApproved(...))` controls indirect inputs to the SUT.
- Act as a **mock/test spy** when `verify(gateway).charge(request)` verifies a meaningful call.
- A hand-written **fake gateway** can return responses from in-memory state if many tests share repeated behavior; that fake should implement `PaymentGateway`, not forge a subtype of `ChargeResult`.
- Do not use `Mockito.spy(realRecord)` to observe a record: a record is data, not a collaborator needing partial mocking.

### Quick Decision Rules

| Question | Good Starting Choice |
| --- | --- |
| Input only carries data and has invariants? | Real record, constructor, and value-based assertions. |
| Result has a small, clear set of business variants? | Sealed interface + permitted records/classes. |
| SUT calls network, database, or message broker? | Regular port interface + Mockito mock/fake. |
| Need to simulate approved/rejected/unavailable states? | `thenReturn` real subtypes from the mock gateway. |
| Need to protect output event contents? | `verify` with expected record; `ArgumentCaptor` if inspecting individual fields. |
| Need to verify every helper/constructor call? | Usually no; assert outcomes and contract side effects. |
| Want tests resilient to refactoring? | Avoid mocking DTOs/records, avoid locking internal call counts, separate pure logic from boundaries. |

Specifically, a `ChargeApproved` object simply describes an outcome; it is **not a "stub" just because it is returned by stubbing**. The **stub** here is the configured return behavior of `PaymentGateway` via Mockito. Keeping this clear separates **business data** from **dependency replacement tools**.

## 11. Practice Exercises

**Exercise 1.** Is this record truly deeply immutable?

```java
record CustomerView(java.util.List<String> tags) {}
```

**Hint:** No. The `tags` field is `final`, but the list itself can be mutable. If the list must not change, a compact constructor can use `List.copyOf(tags)`; if elements themselves are mutable, deep copying must still be considered.

**Exercise 2.** Why does `verify(publisher).publish(new ReceiptIssued(...))` usually make `ArgumentCaptor` unnecessary?

**Hint:** `ReceiptIssued` is a record with `equals` comparing components. When all expected values are known, direct verification is clearer and more concise. A captor helps when inspecting select fields or checking dynamic relationships.

**Exercise 3.** A test writes `class FakeChargeResult implements ChargeResult` when `FakeChargeResult` is not listed in `permits`. What happens?

**Hint:** Java rejects it because a sealed interface forbids direct subtypes outside the permitted list. Instantiate a real subtype like `ChargeRejected`, or implement fake behavior in the `PaymentGateway` port interface.

**Exercise 4.** With `ChargeResult result` on Java 17, does using `instanceof` pattern matching require enabling preview features?

**Answer:** No. `instanceof` pattern matching is stable in Java 17. However, pattern matching in `switch` with records/sealed types is not stable in Java 17; avoid Java 21 syntax in examples explicitly targeting Java 17.

**Exercise 5.** If the gateway returns `ChargeUnavailable("TIMEOUT")`, can you immediately conclude the customer was not charged?

**Answer:** No. A timeout can leave the actual state undetermined. The sample test only proves the SUT **does not publish a success receipt without confirmation**; reconciliation and idempotency require their own policies and tests.

**Exercise 6.** Are two records holding distinct byte array references with identical byte contents equal under default `equals`?

**Answer:** No. Java arrays use identity equality by default. Design an appropriate value type or assert contents using `assertArrayEquals` after extracting the real data.

**Exercise 7.** Why should you not mock `PaymentRequest` and stub `orderId()` and `amountVnd()`?

**Answer:** Because doing so skips the real validating constructor/invariants and adds unnecessary stubbing. Calling `new PaymentRequest(...)` is simpler and matches the role of a value object.

**Exercise 8.** After adding a `ChargePending` state to a sealed hierarchy, is updating `permits` alone enough?

**Hint:** No. You must declare the new valid subtype, review all state-handling sites (especially exhaustive pattern switches), update SUT behavior, and add unit tests matching the updated contract.

## Key Takeaways

**Records** fit structured data with clear constructors/invariants, value equality, and readable tests—yet records provide **only shallow immutability**, requiring care with collections, arrays, and mutable components. **Sealed types** fit controlled sets of business states; they do not automatically guard against `null` or guarantee every logic branch is right. In Java unit tests with Mockito, **instantiate real records and sealed variants, mock/fake regular dependency ports**, and use `assertEquals`, `assertThrows`, `verify`, and `ArgumentCaptor` only when truly needed to verify behavioral contracts. Choosing the right data types keeps tests both clear and resilient during refactoring.
