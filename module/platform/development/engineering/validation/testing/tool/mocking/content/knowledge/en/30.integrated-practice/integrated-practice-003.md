# Simulating Payment Failure and Verifying the Compensation Branch

## 1. Problem: Payment Declined After Inventory Was Already Reserved

Suppose a checkout system processes an order in sequence:

1. Validate the checkout request.
2. **Reserve** two units of the product in inventory to avoid overselling.
3. Call the payment gateway to charge the authorized amount.
4. If payment succeeds, return a confirmation receipt.
5. If the payment gateway **definitively confirms the transaction was declined**, **release the reserved stock** and then report the failure.

A naive unit test might only write:

~~~java
when(payments.charge("ORD-42", amount))
        .thenThrow(new PaymentDeclinedException("Declined"));

assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(command));
~~~

This test confirms an exception is thrown, yet **fails to prove the compensation branch executed**. The service might still forget to release stock, release the wrong reservation, or run compensation **before** sending the payment request. Asserting the exception alone is not enough to protect a critical business rule.

A strong test verifies all three parts of the contract:

- **Cause:** the payment gateway mock throws the defined decline exception type.
- **Reaction of the real SUT:** calls `InventoryReservations.release` with **the reservation that was created**.
- **Outcome and ordering:** reserve stock first, request payment second, compensate only if payment declines; the original error is not lost.

This lesson belongs to the **Integrated Practice** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. The module goal is practicing test doubles and Mockito to isolate dependencies in Java unit tests—from stubbing and argument matchers to `verify` and `ArgumentCaptor`; distinguishing mock, stub, fake, and spy; and testing interactions just enough to avoid brittle tests during refactoring. This lesson's direct topic is **simulating payment failure and verifying the compensation branch**.

Upon completing this lesson, you will be able to:

1. Define `InventoryReservations` and `PaymentGateway` boundaries for a Java 17 checkout SUT.
2. Simulate a payment decline using Mockito's `thenThrow`.
3. Verify the compensation command on a `void` method via `verify`; use `doThrow` when compensation itself fails.
4. Use `InOrder` only when the sequence reserve → charge → release is part of the contract.
5. Use `ArgumentCaptor` or `eq` to ensure the exact reservation, order ID, and amount.
6. Distinguish a **definitive decline** from an **unknown outcome due to timeout/network error**.
7. Preserve the decline error and record secondary compensation errors instead of masking the root cause.
8. Test the happy path, out of stock, invalid input, ambiguous responses, and dual-failure branches.
9. Evaluate the limits of Mockito `verify` compared to stateful fake checks and real integration tests.

## 2. What Is "Compensation" and What Is It Not?

In a multi-step process, **compensation** is a business action intended to **undo a prior effect** when a subsequent step fails.

In our example:

~~~text
Inventory.reserve(...)     -> reserve stock
PaymentGateway.charge(...) -> payment definitively declined
Inventory.release(...)     -> release the reserved stock
~~~

`release` is a business action; it is **not a Java transaction rollback**, nor is it Mockito magically undoing what happened. If stock was already reserved in a separate inventory service, `release` must be sent to that service and can itself fail.

**Three concepts to distinguish:**

| Concept | Meaning | Example |
| --- | --- | --- |
| Local rollback | Transaction mechanism reverting uncommitted changes within the same management scope | Rolling back a SQL transaction |
| Compensation | A reverse business command, which may be new I/O and can fail | Canceling a created reservation |
| Retry | Retrying a command, risking duplicate effects if not idempotent | Resending charge after a network timeout |

Compensation might **not** restore the system to its exact prior state. An expired reservation, redistributed inventory, or a consumed resource may not be reversible. Distributed systems require **saga/workflow state**, idempotency, and reconciliation; Mockito unit tests protect only part of the orchestration decision.

### 2.1. Not Every Exception Permits Releasing

A payment gateway can throw at least two categories of exceptions:

**`PaymentDeclinedException` — definitive outcome:** the provider/adapter has evidence the transaction was **not accepted**, so compensate the reservation under the example policy.

**`PaymentOutcomeUnknownException` — unknown outcome:** network timeout or connection drop after the request may have reached the provider. The charge **might have succeeded**. Releasing automatically right away could lead to granting stock or collecting money inconsistently.

This lesson demonstrates the policy:

- On **verified decline**: release the reservation and rethrow the original error.
- On **unknown**: **do not release immediately**; propagate the unknown status up to orchestration to verify the transaction before deciding; the demo does not implement persistent workflows.
- On **invalid payment receipt**: also treated as unknown; do not release stock automatically.
- On **reservation release failure**: throw a dedicated compensation error, keeping the original payment decline as cause and the release error as a suppressed exception.

This is the **policy chosen for this exercise**, not a universal rule that every timeout holds reservations forever. Production systems need deadlines, persistent state, payment status lookup support, controlled reservation cancellation, and retry orchestration.

## 3. Business Scenario and Test Boundaries

We have:

- `CheckoutService` — **real SUT**: receives requests, validates data, orchestrates stock reservation and payment.
- `InventoryReservations` — port for holding and releasing inventory, possibly an HTTP/DB adapter in production.
- `PaymentGateway` — port for collecting payment, possibly an external SDK/provider in production.
- `CheckoutCommand` — immutable input data.
- `Reservation` — immutable hold receipt containing reservation ID, order ID, SKU, and quantity.
- `PaymentReceipt` — confirmation containing payment ID on successful payment.
- `CheckoutReceipt` — successful checkout outcome.
- Dedicated exception types to distinguish handling decisions.

In unit tests, mock only the **two external dependencies**:

~~~java
@Mock InventoryReservations inventory;
@Mock PaymentGateway payments;

CheckoutService service =
        new CheckoutService(inventory, payments);
~~~

**Do not mock `CheckoutService`**, because if the service is mocked, the compensation branch will never execute.

### 3.1. Contract of a Single Checkout

With valid input:

1. `inventory.reserve(orderId, sku, quantity)` is called first.
2. If reserve succeeds, it returns a non-null `Reservation`.
3. `payments.charge(orderId, amount)` is called after reserve.
4. If payment succeeds and the receipt has a valid payment ID: return `CheckoutReceipt`; **do not release**.
5. On `PaymentDeclinedException`: call `inventory.release(reservation)` once, then throw **the exact decline exception** to the caller.
6. If release throws: throw `CompensationFailedException`, preserving information from both errors.
7. If payment outcome is unknown or response is malformed: **do not assume payment failed**.
8. If input is invalid or reserve fails: never call payment, and never issue compensation for an uncreated reservation.

### 3.2. Event-by-Condition State Table

| Condition | Reserve | Charge | Release | Outcome at caller |
| --- | --- | --- | --- | --- |
| Invalid input | No | No | No | `IllegalArgumentException` |
| Out of stock, throws | Attempted and failed | No | No | `OutOfStockException` |
| Reserve returns `null` | Once | No | No | `IllegalStateException` |
| Payment succeeds | Once | Once | No | `CheckoutReceipt` |
| Definitive payment decline | Once | Once | Once | Original decline error |
| Decline and release fails | Once | Once | Attempted and failed | `CompensationFailedException` |
| Payment timeout / unknown outcome | Once | Once | No | `PaymentOutcomeUnknownException` |
| Payment returns null / blank ID | Once | Once | No | `PaymentOutcomeUnknownException` |

**"Release once"** in the table is the orchestration rule for **one `checkout` invocation**; it does not guarantee the provider processes the action once across networks or multiple instances.

### 3.3. Flow Diagram

~~~mermaid
flowchart TD
    A["checkout(command)"] --> V{"Valid input?"}
    V -- "No" --> BAD["IllegalArgumentException"]
    V -- "Yes" --> R["InventoryReservations.reserve"]
    R --> RS{"Reservation succeeded?"}
    RS -- "No" --> NO["Stop; no charge"]
    RS -- "Yes" --> P["PaymentGateway.charge"]
    P --> PS{"Outcome?"}
    PS -- "Confirmed success" --> C{"Valid receipt?"}
    C -- "Yes" --> OK["Return CheckoutReceipt; no release"]
    C -- "No" --> UNKNOWN["PaymentOutcomeUnknownException; needs reconciliation"]
    PS -- "Confirmed decline" --> REL["InventoryReservations.release"]
    REL --> RELS{"Release succeeded?"}
    RELS -- "Yes" --> DECL["Rethrow PaymentDeclinedException"]
    RELS -- "No" --> CF["CompensationFailedException; keep both errors"]
    PS -- "Unknown / timeout" --> UNKNOWN
~~~

Notice **each stopping point**. If the service fails before reserve, there is nothing to return. If payment succeeds, releasing is a wrong side effect. If payment outcome is unknown, hasty releasing risks payment having executed while goods are no longer held.

## 4. Why Use Mockito for These Two Ports?

The core questions concern **orchestration and external-effect interactions**:

- Does the service reserve stock before requesting payment?
- On a specific decline error, does the service send the release command for the right reservation?
- Does it call payment when stock could not be reserved?
- Does it accidentally release after payment success or after timeout?
- When release fails, does it preserve the root cause?

Mockito addresses these effectively using:

| API | Role |
| --- | --- |
| `when(...).thenReturn(...)` | Successful reserve and payment receipt |
| `when(...).thenThrow(...)` | Payment decline, unknown outcome, or out-of-stock inventory |
| `doThrow(...).when(mock).release(...)` | Simulates failure from a `void` method |
| `verify(mock).method(...)` | Verifies required interactions |
| `verify(mock, never()).method(...)` | Protects forbidden interactions |
| `verifyNoInteractions(mock)` | Blocks all interactions with an unreached dependency |
| `InOrder` | Protects reserve → charge → release sequence |
| `ArgumentCaptor<Reservation>` | Inspects the reservation object passed by SUT to release |
| `assertThrows` / `assertSame` | Verifies exception type and **identity** |
| `getCause` / `getSuppressed` | Inspects both related errors without losing cause |

Here, mocks do not actually mutate inventory or collect money. That is **intentional isolation** in unit testing. To verify **restored inventory state**, use a stateful fake or real adapter/integration tests; a small fake is built later in this lesson.

### 4.1. Distinguishing Stub, Mock, Fake, and Spy Here

A Mockito `InventoryReservations` acts as a **stub** when returning a `Reservation`, and as an **interaction mock** when checked with `verify(release)`. The label depends on the role in the test, not the object-creation library.

A hand-written `FakeInventoryReservations` can decrement stock on reserve and increment it back on release, suited for asserting **state**. A **spy** on a real inventory adapter is risky because unstubbed methods may touch DB/network. A spy is unnecessary for testing the compensation branch.

## 5. Java 17 Code: Domain Model and Ports

All production code is placed in **one file** so learners can follow along without hunting across external classes.

Create `src/main/java/com/example/checkout/CheckoutService.java`:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.Objects;

public final class CheckoutService {
    private final InventoryReservations inventory;
    private final PaymentGateway payments;

    public CheckoutService(
            InventoryReservations inventory,
            PaymentGateway payments) {
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
    }

    public CheckoutReceipt checkout(CheckoutCommand command) {
        validate(command);

        Reservation held = inventory.reserve(
                command.orderId(),
                command.sku(),
                command.quantity());

        if (held == null) {
            throw new IllegalStateException(
                    "Inventory returned no reservation");
        }

        PaymentReceipt payment;
        try {
            payment = payments.charge(
                    command.orderId(),
                    command.amount());

        } catch (PaymentDeclinedException declined) {
            // Only compensate when gateway definitively confirms
            // no payment succeeded.
            try {
                inventory.release(held);
            } catch (RuntimeException releaseFailure) {
                throw new CompensationFailedException(
                        declined, releaseFailure);
            }

            // Preserve the exact exception thrown by gateway.
            throw declined;
        }

        if (payment == null
                || payment.paymentId() == null
                || payment.paymentId().isBlank()) {

            // Uncertain whether charge was recorded at provider.
            // Do not release reservation automatically.
            throw new PaymentOutcomeUnknownException(
                    "No valid payment confirmation");
        }

        return new CheckoutReceipt(
                command.orderId(),
                held.reservationId(),
                payment.paymentId(),
                command.amount());
    }

    private static void validate(CheckoutCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.amount() == null
                || command.amount().signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid checkout request");
        }
    }
}

record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        BigDecimal amount) {}

record Reservation(
        String reservationId,
        String orderId,
        String sku,
        int quantity) {}

record PaymentReceipt(String paymentId) {}

record CheckoutReceipt(
        String orderId,
        String reservationId,
        String paymentId,
        BigDecimal amount) {}

interface InventoryReservations {
    Reservation reserve(
            String orderId, String sku, int quantity);

    void release(Reservation reservation);
}

interface PaymentGateway {
    PaymentReceipt charge(
            String orderId, BigDecimal amount);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String message) {
        super(message);
    }
}

final class PaymentDeclinedException
        extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

final class PaymentOutcomeUnknownException
        extends RuntimeException {
    PaymentOutcomeUnknownException(String message) {
        super(message);
    }
}

final class CompensationFailedException
        extends RuntimeException {
    CompensationFailedException(
            PaymentDeclinedException declined,
            RuntimeException releaseFailure) {

        super(
                "Inventory release failed after payment decline",
                declined);

        addSuppressed(releaseFailure);
    }
}
~~~

In Java, one file may contain one `public class` and multiple package-private top-level types as shown. In real projects, split `record`, port, and exception types into separate files while keeping a clear package structure.

### 5.1. The SUT Catches Only Errors With Certain Meaning

In the code:

~~~java
} catch (PaymentDeclinedException declined) {
    inventory.release(held);
    throw declined;
}
~~~

The catch block targets only a **definitive decline**. It does not catch generic `RuntimeException` from payment to release stock indiscriminately. This is a safe choice under the stated policy.

If a provider **only throws `IOException`/`TimeoutException`** without distinguishing whether funds were captured, **the adapter must not arbitrarily convert every error into `PaymentDeclinedException`**. The adapter layer must classify errors based on evidence/contract and return `PaymentOutcomeUnknownException` when uncertain.

### 5.2. Preserving Root Cause When Compensation Fails

Sample implementation:

~~~java
try {
    inventory.release(held);
} catch (RuntimeException releaseFailure) {
    throw new CompensationFailedException(
            declined, releaseFailure);
}
~~~

Inside `CompensationFailedException`:

- `getCause()` points to the original **`PaymentDeclinedException`**.
- `getSuppressed()` contains **`releaseFailure`**.
- The primary outer exception is named to indicate **compensation may not have completed**, helping callers route recovery operations.

Another policy might make `releaseFailure` the cause and `declined` suppressed. Either convention must preserve both errors intentionally and be covered by tests. This lesson chooses **decline as cause, release as suppressed** to make tracing the initial trigger straightforward.

### 5.3. When Does a Payment Failure Apply?

The `try` scope wraps only:

~~~java
payment = payments.charge(...);
~~~

Thus **only an error thrown while calling the payment gateway** can trigger the decline catch block. If database persistence or event publishing fails after a successful charge, that is **a different failure mode**: you cannot automatically release stock because money may already have been collected. Design separate refund/reconciliation logic if business rules require it, rather than reusing one handler for every `RuntimeException`.

### 5.4. This Example Intentionally Does Not Solve Distributed Transactions

The SUT illustrates an **in-memory compensation decision**, with no durable journal and no guarantee that:

- Reservations survive restarts.
- Releases reach the inventory provider exactly once.
- An order is never charged twice under concurrent requests.
- Information is never lost if the process crashes after a successful charge before returning the receipt.
- A failed release is retried by a scheduler.
- Payment is refunded if a provider processes late.

Production readiness typically requires durable workflow state, idempotency keys, retry policies, reconciliation, and contract/integration tests. **Do not claim Mockito unit tests prove those guarantees.**

## 6. Gradle Configuration and Practice Layout

Groovy DSL `build.gradle` example with Java 17, JUnit Jupiter, and Mockito 5:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

These versions are pinned **to illustrate the learning setup**, not claimed as the latest releases. If a project uses a Spring Boot BOM or centralized dependency management, select versions matching your project.

Layout:

~~~text
src/
├── main/java/com/example/checkout/
│   └── CheckoutService.java
└── test/java/com/example/checkout/
    └── CheckoutServiceTest.java
~~~

Run after creating the project per the example:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.checkout.CheckoutServiceTest"
~~~

~~~bash
# Linux / macOS
./gradlew test --tests 'com.example.checkout.CheckoutServiceTest'
~~~

Unit tests here **open no real payment connections** and write no production inventory data. Only the two ports are simulated via Mockito. No containers or servers are needed to test orchestration branches.

## 7. Arrange → Act → Assert Strategy per Branch

In each test:

**Arrange:** construct a real `CheckoutService`; stub `inventory.reserve` to return a reservation; stub `payments.charge` for success/decline/unknown; stub `inventory.release` only when simulating compensation failure.

**Act:** call `service.checkout(command)`, typically inside `assertThrows` when an exception is expected.

**Assert:** verify both the outcome and meaningful interactions. For decline:

~~~java
PaymentDeclinedException observed = assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(command));

assertSame(declined, observed);

InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve(
        "ORD-42", "SKU-7", 2);
sequence.verify(payments).charge(
        "ORD-42", new BigDecimal("30.00"));
sequence.verify(inventory).release(reservation);
~~~

This style makes clear that **ordering** is a critical part of the rule; not every Mockito test needs `InOrder`.

### 7.1. Each Test Stubs Only What It Actually Uses

When testing validation failure, the SUT must stop **before reserving**, so do not stub `reserve` or `charge`. With `MockitoExtension`, declaring an unused stub triggers `UnnecessaryStubbingException`.

Do not place every stub inside `@BeforeEach` just for "convenience." Shared setup should create the SUT and immutable values; scenario-specific stubbing belongs in each test.

### 7.2. Protecting the Decline Error by Identity

~~~java
assertSame(expectedDecline, observed);
~~~

is stronger than asserting only the message `"Card declined"`, because it proves the service propagated the **exact original exception object** when compensation succeeded. However, if an API contract requires wrapping errors, assert `getCause()` instead of forcing identity; do not enforce a policy the system does not require.

### 7.3. No Need to Verify Every Internal Helper

Tests must confirm **reserve, charge, release** because those three steps have external side effects and business ordering. Tests **do not need** to verify validation helpers, loggers, DTO factories, or pure internal methods in the SUT. Excessive verification makes tests fragile under valid refactoring.

## 8. Complete JUnit 5/Mockito Test Suite: Success, Decline, Compensation

Create `src/test/java/com/example/checkout/CheckoutServiceTest.java`. The suite below covers **11 scenarios** using JUnit Jupiter, `MockitoExtension`, immutable records, and fresh mocks per test method.

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    InventoryReservations inventory;

    @Mock
    PaymentGateway payments;

    private CheckoutService service;

    private static final BigDecimal AMOUNT =
            new BigDecimal("30.00");

    private static final CheckoutCommand COMMAND =
            new CheckoutCommand(
                    "ORD-42", "SKU-7", 2, AMOUNT);

    private static final Reservation HELD =
            new Reservation(
                    "RSV-99", "ORD-42", "SKU-7", 2);

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
                inventory, payments);
    }

    private void givenReservationSucceeded() {
        when(inventory.reserve(
                "ORD-42", "SKU-7", 2))
                .thenReturn(HELD);
    }

    @Test
    void successfulChargeReturnsReceiptWithoutRelease() {
        givenReservationSucceeded();

        when(payments.charge("ORD-42", AMOUNT))
                .thenReturn(
                        new PaymentReceipt("PAY-10"));

        CheckoutReceipt result =
                service.checkout(COMMAND);

        assertEquals(
                new CheckoutReceipt(
                        "ORD-42",
                        "RSV-99",
                        "PAY-10",
                        AMOUNT),
                result);

        InOrder steps = inOrder(inventory, payments);
        steps.verify(inventory).reserve(
                "ORD-42", "SKU-7", 2);
        steps.verify(payments).charge(
                "ORD-42", AMOUNT);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void declinedChargeReleasesSameReservationAndRethrows() {
        givenReservationSucceeded();

        PaymentDeclinedException declined =
                new PaymentDeclinedException(
                        "Card declined");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(declined);

        PaymentDeclinedException observed =
                assertThrows(
                        PaymentDeclinedException.class,
                        () -> service.checkout(COMMAND));

        assertSame(declined, observed);

        InOrder steps = inOrder(inventory, payments);
        steps.verify(inventory).reserve(
                "ORD-42", "SKU-7", 2);
        steps.verify(payments).charge(
                "ORD-42", AMOUNT);
        steps.verify(inventory).release(HELD);

        // Each external-effect operation runs
        // exactly once in this invocation.
        verify(payments, times(1))
                .charge("ORD-42", AMOUNT);
        verify(inventory, times(1))
                .release(HELD);
    }

    @Test
    void failedCompensationKeepsBothFailuresVisible() {
        givenReservationSucceeded();

        PaymentDeclinedException declined =
                new PaymentDeclinedException(
                        "Provider rejected payment");

        IllegalStateException releaseFailure =
                new IllegalStateException(
                        "Inventory service unavailable");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(declined);

        // release is void, so use doThrow.
        doThrow(releaseFailure)
                .when(inventory)
                .release(HELD);

        CompensationFailedException observed =
                assertThrows(
                        CompensationFailedException.class,
                        () -> service.checkout(COMMAND));

        // Evidence of both the original error and compensation error.
        assertSame(declined, observed.getCause());
        assertEquals(
                1, observed.getSuppressed().length);
        assertSame(
                releaseFailure,
                observed.getSuppressed()[0]);

        InOrder steps = inOrder(inventory, payments);
        steps.verify(inventory).reserve(
                "ORD-42", "SKU-7", 2);
        steps.verify(payments).charge(
                "ORD-42", AMOUNT);
        steps.verify(inventory).release(HELD);
    }

    @Test
    void outOfStockDoesNotAttemptPaymentOrRelease() {
        OutOfStockException shortage =
                new OutOfStockException(
                        "Not enough units");

        when(inventory.reserve(
                "ORD-42", "SKU-7", 2))
                .thenThrow(shortage);

        OutOfStockException observed = assertThrows(
                OutOfStockException.class,
                () -> service.checkout(COMMAND));

        assertSame(shortage, observed);
        verifyNoInteractions(payments);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void missingReservationStopsBeforePayment() {
        when(inventory.reserve(
                "ORD-42", "SKU-7", 2))
                .thenReturn(null);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.checkout(COMMAND));

        assertEquals(
                "Inventory returned no reservation",
                error.getMessage());

        verifyNoInteractions(payments);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void invalidCommandDoesNotTouchExternalPorts() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(null));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(
                        new CheckoutCommand(
                                " ", "SKU-7", 2, AMOUNT)));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(
                        new CheckoutCommand(
                                "ORD-42", "SKU-7", 0, AMOUNT)));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(
                        new CheckoutCommand(
                                "ORD-42", "SKU-7", 2,
                                BigDecimal.ZERO)));

        verifyNoInteractions(inventory, payments);
    }

    @Test
    void unknownPaymentOutcomeMustNotReleaseYet() {
        givenReservationSucceeded();

        PaymentOutcomeUnknownException unknown =
                new PaymentOutcomeUnknownException(
                        "Connection lost after sending charge");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(unknown);

        PaymentOutcomeUnknownException observed =
                assertThrows(
                        PaymentOutcomeUnknownException.class,
                        () -> service.checkout(COMMAND));

        assertSame(unknown, observed);

        verify(payments).charge("ORD-42", AMOUNT);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void nullPaymentReceiptRemainsUnconfirmed() {
        givenReservationSucceeded();

        when(payments.charge("ORD-42", AMOUNT))
                .thenReturn(null);

        PaymentOutcomeUnknownException error =
                assertThrows(
                        PaymentOutcomeUnknownException.class,
                        () -> service.checkout(COMMAND));

        assertEquals(
                "No valid payment confirmation",
                error.getMessage());

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void blankPaymentIdDoesNotCauseRelease() {
        givenReservationSucceeded();

        when(payments.charge("ORD-42", AMOUNT))
                .thenReturn(
                        new PaymentReceipt(" "));

        assertThrows(
                PaymentOutcomeUnknownException.class,
                () -> service.checkout(COMMAND));

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void unclassifiedGatewayErrorIsNotTreatedAsDecline() {
        givenReservationSucceeded();

        IllegalStateException error =
                new IllegalStateException(
                        "Unexpected gateway adapter failure");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(error);

        IllegalStateException observed = assertThrows(
                IllegalStateException.class,
                () -> service.checkout(COMMAND));

        assertSame(error, observed);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void captorChecksBusinessArgumentsSentToGateway() {
        givenReservationSucceeded();

        // Only this test uses broad matchers to capture
        // the real arguments and assert them concretely.
        when(payments.charge(
                anyString(), any(BigDecimal.class)))
                .thenReturn(
                        new PaymentReceipt("PAY-10"));

        CheckoutReceipt receipt =
                service.checkout(COMMAND);

        ArgumentCaptor<String> id =
                ArgumentCaptor.forClass(String.class);

        ArgumentCaptor<BigDecimal> amount =
                ArgumentCaptor.forClass(BigDecimal.class);

        verify(payments).charge(
                id.capture(),
                amount.capture());

        assertEquals("ORD-42", id.getValue());
        assertEquals(AMOUNT, amount.getValue());
        assertEquals("PAY-10", receipt.paymentId());

        verify(inventory, never())
                .release(any(Reservation.class));
    }
}
~~~

This suite executes **the exact `CheckoutService` from Section 5**. It depends on no HTTP connection, DB, or payment provider. In particular, it **never** simulates a successful payment followed by "compensating" with release to represent a refund — that is a separate workflow.

### 8.1. Core Scenario: `declinedChargeReleasesSameReservationAndRethrows`

This is the most important test in the lesson to understand thoroughly:

1. `givenReservationSucceeded` stubs inventory to return `HELD`.
2. `thenThrow(declined)` makes the payment mock respond with a **definitive decline**.
3. `service.checkout(COMMAND)` executes the real SUT and enters the catch branch.
4. `assertSame(declined, observed)` confirms the original exception propagated.
5. `InOrder` confirms reserve → charge → release with exact arguments.
6. `verify(..., times(1))` asserts neither charge nor release occurred twice in **this invocation**.

### 8.2. Why Is `InOrder` Used Here?

If implemented wrongly:

~~~java
inventory.release(held);
payments.charge(orderId, amount);
~~~

then a test that merely verifies both methods **were called** can still pass under simulation. Yet releasing **before** charging violates the contract. `InOrder` guards ordering only across the three meaningful external effects.

Do not add every helper, logger, or mapper to a long `InOrder` just because they happen to execute in that sequence today. Tests should stay resilient to internal refactorings that preserve business order.

### 8.3. `verifyNoInteractions` vs. `never`

~~~java
verifyNoInteractions(payments);
~~~

means the payment mock **received zero calls**. Use on invalid requests or failed inventory reservations.

~~~java
verify(inventory, never())
        .release(any(Reservation.class));
~~~

means **no `release` call matching the matcher occurred**, while inventory **may still have received `reserve`**. Use on the happy path or when payment outcome is unknown.

Never write `verifyNoInteractions(inventory)` after `reserve` has already executed; that assertion contradicts the expected workflow.

### 8.4. Using `doThrow` for `void` Methods

`InventoryReservations.release` returns `void`, so you cannot write:

~~~java
// DOES NOT COMPILE: release(...) returns void.
when(inventory.release(HELD))
        .thenThrow(releaseFailure);
~~~

Correct:

~~~java
doThrow(releaseFailure)
        .when(inventory)
        .release(HELD);
~~~

When payment is declined, the SUT calls `release` and Mockito throws `releaseFailure` at that point. The second catch block builds `CompensationFailedException` with **cause** = decline and **suppressed** = release error.

### 8.5. Negative-Path Tests Must Also Verify What Must Not Happen

In a failure scenario, test quality does not lie solely in the exception class. A system can **throw the right error while still causing wrong side effects**:

- Calling the payment gateway despite invalid input.
- Charging despite no stock.
- Releasing stock despite payment success.
- Automatically releasing on an unknown-outcome timeout.
- Calling release on the wrong reservation.

Therefore `verifyNoInteractions`, `never`, and `InOrder` are valuable when they guard **meaningful external effects or ordering**, not when used to count every helper.

## 9. Why Must `PaymentOutcomeUnknownException` Have Its Own Test?

A dangerous counterexample:

~~~java
try {
    payments.charge(orderId, amount);
} catch (RuntimeException anyError) {
    inventory.release(held);
    throw anyError;
}
~~~

Here a **network error with unknown outcome** is treated identically to a decline. If the provider already collected funds before the connection dropped, inventory gets released even though payment may have succeeded.

This lesson chooses:

~~~java
try {
    payment = payments.charge(orderId, amount);
} catch (PaymentDeclinedException confirmedDecline) {
    inventory.release(held);
    throw confirmedDecline;
}
~~~

A `PaymentOutcomeUnknownException` does not enter this catch block. Thus `unknownPaymentOutcomeMustNotReleaseYet` proves the rule **do not automatically cancel a reservation** when the outcome is uncertain.

### 9.1. "Do Not Release" Is Not a Complete Workflow

A real system needs a follow-up handling branch, for example:

~~~mermaid
flowchart TD
    A["Charge sent"] --> B["Timeout / connection lost"]
    B --> C["Persist PAYMENT_UNKNOWN state"]
    C --> D["Look up by payment idempotency key"]
    D --> E{"What does provider confirm?"}
    E -- "Succeeded" --> F["Complete order, keep reservation"]
    E -- "Did not succeed" --> G["Idempotent reservation release"]
    E -- "Still unknown" --> H["Retry query / ops alert"]
~~~

The sample code lacks durable state storage and a provider query API, so **this diagram is not implemented** in `CheckoutService`. That is an area requiring additional design and tests when building a production system.

### 9.2. Do Not Turn Every Exception Into `PaymentDeclinedException`

An adapter may translate HTTP `402` or a definitive provider decline code into `PaymentDeclinedException` **only if the contract truly guarantees decline**. Never convert connection resets, request timeouts, or ambiguous statuses into declines just to force compensation tests into an easier branch.

Exception names and meanings are part of the **contract between `CheckoutService` and `PaymentGateway`**.

### 9.3. Why Is a Null Response Also Treated as Unknown?

`PaymentGateway.charge` returned `null` even though the request may already have been sent. We have **no proof** the provider did not charge. Hence the SUT throws `PaymentOutcomeUnknownException` and does not call release. The test does not claim whether a real provider charged; it strictly protects the cautious decision defined in the demo contract.

## 10. Preserving Root Cause When Both Payment and Compensation Fail

An anti-pattern:

~~~java
try {
    inventory.release(held);
} catch (RuntimeException releaseError) {
    throw releaseError;
}
~~~

When release fails, investigators see only `releaseError` and may miss that payment had just been declined. Another anti-pattern is swallowing the error:

~~~java
try {
    inventory.release(held);
} catch (RuntimeException ignored) {
    // Say nothing and pretend compensation succeeded.
}
throw declined;
~~~

Both are flawed: one **hides the root cause**, the other **hides compensation failure**.

This lesson uses:

~~~java
final class CompensationFailedException
        extends RuntimeException {

    CompensationFailedException(
            PaymentDeclinedException declined,
            RuntimeException releaseFailure) {

        super(
                "Inventory release failed after payment decline",
                declined);

        addSuppressed(releaseFailure);
    }
}
~~~

The test confirms:

~~~java
assertSame(declined, observed.getCause());
assertEquals(1, observed.getSuppressed().length);
assertSame(
        releaseFailure,
        observed.getSuppressed()[0]);
~~~

This is an **explicit failure-reporting** choice, not an automatic self-recovery mechanism. In production, compensation failures must be persisted into workflow state/outbox or an orchestration engine, scheduled for retry with an idempotency key, and alerted if overdue.

### 10.1. Checked vs. Unchecked Exceptions

The example uses `RuntimeException` to keep focus on Mockito and the compensation branch. If production ports declare checked exceptions, design service signatures and handling strategies accordingly. Never use `catch (Throwable)` to lump all incidents together, because `Error`, interrupts, and cancellations carry different semantics.

### 10.2. Never Call Compensation Twice "Just to Be Safe" in One Invocation

~~~java
inventory.release(held);
inventory.release(held);
~~~

If release is not idempotent, calling twice can over-increment stock. The test suite uses `times(1)` to guard the single-compensation rule per invocation. Over the network, however, client retries can send two requests even if the service invokes the method once; adapter/warehouse contracts still need an **idempotency key** and integration tests.

### 10.3. Which Exceptions Are Caught Depends on `try/catch` Scope

If one catch block wraps reserve, charge, order save, and event publish together, it could accidentally release stock when payment **succeeded** and a later step failed. To keep policy clear, the decline catch scope in the sample wraps only `payments.charge`.

As the workflow expands, design states and **stage-appropriate compensation actions** (such as refund/void after capture), rather than "release inventory on every error."

## 11. Adding an Inventory Fake: `verify(release)` vs. Restoring State

The Mockito test in Section 8 proves the service **requested** inventory to release the right reservation. Now suppose the production inventory adapter has a bug:

~~~java
void release(Reservation reservation) {
    // Bug: accepts call without updating stock quantity.
}
~~~

A unit test with a mocked inventory still passes because **the real inventory implementation never runs**. To protect state-transition logic in a lightweight setting, we can write a **hand-rolled fake**.

This fake does not replace a database or real inventory service; it simply provides a **stateful** model tracking available counts and active holds.

### 11.1. Additional Test With a Fake in the Same Package

Create `src/test/java/com/example/checkout/FakeInventoryCompensationTest.java`:

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class FakeInventoryCompensationTest {
    @Mock
    PaymentGateway payments;

    private static final BigDecimal AMOUNT =
            new BigDecimal("30.00");

    private static final CheckoutCommand COMMAND =
            new CheckoutCommand(
                    "ORD-42", "SKU-7", 2, AMOUNT);

    @Test
    void declinedPaymentRestoresAvailableStock() {
        FakeInventoryReservations inventory =
                new FakeInventoryReservations("SKU-7", 5);

        CheckoutService service =
                new CheckoutService(inventory, payments);

        PaymentDeclinedException decline =
                new PaymentDeclinedException("Declined");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(decline);

        assertThrows(
                PaymentDeclinedException.class,
                () -> service.checkout(COMMAND));

        assertEquals(
                5, inventory.available("SKU-7"));

        assertFalse(
                inventory.hasReservation("RSV-1"));

        verify(payments).charge("ORD-42", AMOUNT);
    }

    @Test
    void successfulPaymentKeepsReservedStock() {
        FakeInventoryReservations inventory =
                new FakeInventoryReservations("SKU-7", 5);

        CheckoutService service =
                new CheckoutService(inventory, payments);

        when(payments.charge("ORD-42", AMOUNT))
                .thenReturn(
                        new PaymentReceipt("PAY-10"));

        CheckoutReceipt receipt =
                service.checkout(COMMAND);

        assertEquals("PAY-10", receipt.paymentId());

        assertEquals(
                3, inventory.available("SKU-7"));

        assertTrue(
                inventory.hasReservation("RSV-1"));

        verify(payments).charge("ORD-42", AMOUNT);
    }
}

final class FakeInventoryReservations
        implements InventoryReservations {

    private final Map<String, Integer> available =
            new HashMap<>();

    private final Map<String, Reservation> held =
            new HashMap<>();

    private int nextId = 1;

    FakeInventoryReservations(
            String sku, int initialQuantity) {

        if (initialQuantity < 0) {
            throw new IllegalArgumentException(
                    "Initial quantity cannot be negative");
        }

        available.put(sku, initialQuantity);
    }

    @Override
    public Reservation reserve(
            String orderId, String sku, int quantity) {

        int stock = available.getOrDefault(sku, 0);

        if (quantity <= 0 || stock < quantity) {
            throw new OutOfStockException(
                    "Not enough stock for " + sku);
        }

        available.put(sku, stock - quantity);

        Reservation reservation =
                new Reservation(
                        "RSV-" + nextId++,
                        orderId, sku, quantity);

        held.put(reservation.reservationId(), reservation);

        return reservation;
    }

    @Override
    public void release(Reservation reservation) {
        Reservation tracked =
                held.get(reservation.reservationId());

        if (tracked == null
                || !tracked.equals(reservation)) {
            throw new IllegalStateException(
                    "Unknown or already released reservation");
        }

        held.remove(reservation.reservationId());

        available.merge(
                reservation.sku(),
                reservation.quantity(),
                Integer::sum);
    }

    int available(String sku) {
        return available.getOrDefault(sku, 0);
    }

    boolean hasReservation(String reservationId) {
        return held.containsKey(reservationId);
    }
}
~~~

### 11.2. Two Complementary Forms of Evidence

| Test kind | What it observes | What it does not prove |
| --- | --- | --- |
| Mockito `verify(inventory).release(HELD)` | SUT issued the right release command after decline | Release actually modified real stock |
| Fake + `assertEquals(5, available)` | Fake's state returned to initial quantity | Production DB/inventory service updated |
| Integration with real stock adapter | Real protocol/transaction/state in test env | Every production race or incident |
| Controlled end-to-end | A cross-system flow works | All rare failure modes, absolute exactly-once |

**Do not delete Mockito tests** once you add a fake. Mockito tests are the clearest place to guard sequence and presence of the release command. Fake-state tests verify compensation works on a small stateful model.

### 11.3. The Fake Here Intentionally Lacks Concurrency Support

`HashMap` and `nextId` are unsynchronized, so the fake must only be used **sequentially, one instance per test**. Two concurrent requests in a JVM could corrupt counts; that is not part of the fake's guarantee.

It also lacks transactions, persistent storage, idempotent release, locks, retries, or events. Do not treat this fake as a full replica of a production inventory service.

### 11.4. What Does Calling Release Twice in the Fake Mean?

The fake chooses to **throw an error** on an already-released reservation. That makes duplicate releases within the same test easy to spot.

A production inventory API might specify release by idempotency key and return success on duplicate requests, or return an `ALREADY_RELEASED` status. When testing a real adapter, follow **the actual contract**, rather than forcing fake policies onto external systems just for test convenience.

## 12. State Assertions, Outcome Assertions, and Interaction Verification

In a failure scenario, three forms of assertions guard **three different facets**:

**Outcome for the caller:**

~~~java
PaymentDeclinedException observed =
        assertThrows(
                PaymentDeclinedException.class,
                () -> service.checkout(command));

assertSame(expectedDecline, observed);
~~~

**Interaction across the boundary:**

~~~java
verify(inventory).release(expectedReservation);
~~~

**State inside a fake:**

~~~java
assertEquals(
        initialQuantity,
        fakeInventory.available("SKU-7"));
~~~

Do not rely on just one technique for every goal.

### 12.1. When Do You Need `ArgumentCaptor` for a Reservation?

In Section 8, we already hold a `HELD` record, so:

~~~java
verify(inventory).release(HELD);
~~~

is sufficient when `Reservation` is immutable and `equals` covers the critical fields.

If the SUT constructs a new object or transforms data before calling release, a captor helps inspect it:

~~~java
ArgumentCaptor<Reservation> captor =
        ArgumentCaptor.forClass(Reservation.class);

verify(inventory).release(captor.capture());

Reservation sent = captor.getValue();

assertEquals("RSV-99", sent.reservationId());
assertEquals("ORD-42", sent.orderId());
assertEquals("SKU-7", sent.sku());
assertEquals(2, sent.quantity());
~~~

A captor returns the **argument passed into the mock**; it does not snapshot a mutable DTO automatically. Using Java records makes objects immutable and prevents post-invocation mutation mismatches.

### 12.2. `equals` vs. Identity

`verify(inventory).release(HELD)` matches using Mockito/`equals` semantics on the record; if the SUT creates a new `Reservation` with the **same fields** instead of passing the `HELD` instance itself, verification still passes.

If a contract truly mandates **the exact same object instance** (rare across distributed boundaries), use `same(HELD)`:

~~~java
verify(inventory).release(same(HELD));
~~~

This requires `import static org.mockito.ArgumentMatchers.same;`. Most HTTP/DB contracts rely on **reservation ID and payload**, not Java object identity, because serialization creates a new instance on the receiving side. Do not enforce identity when unrequired.

### 12.3. When Should You Verify `never()`?

Guard **forbidden external side effects**, such as:

~~~java
verify(inventory, never())
        .release(any(Reservation.class));
~~~

on the happy path and unknown outcome. Do not add `verifyNoMoreInteractions(inventory, payments)` to every test just to "be stricter"; tests become tightly coupled to implementation if a valid metric or audit call is added later.

### 12.4. Strict Stubbing Improves Fixture Quality

With `MockitoExtension`, unused stubs trigger `UnnecessaryStubbingException`. Invalid-input tests should not stub reserve or charge because they must **not be called**. Fix fixtures instead of turning on `lenient()` class-wide.

## 13. Failure Branches and Ordering: A Reviewable Test Matrix

One way to review checkout coverage:

| Test case | Mock configuration | Key assertions | Required / forbidden interactions |
| --- | --- | --- | --- |
| Success | Reserve returns reservation; charge returns receipt | Exact `CheckoutReceipt` | reserve → charge; **never release** |
| Decline | Reserve returns reservation; charge throws decline | Exact decline exception | reserve → charge → release |
| Release failure | Charge declines; `doThrow` on release | `CompensationFailedException` keeping both errors | attempted release |
| Out of stock | Reserve throws `OutOfStockException` | Exact inventory exception | **no charge, no release** |
| Reserve returns null | Reserve returns null | `IllegalStateException` | **no charge** |
| Invalid input | No stubs needed | `IllegalArgumentException` | **zero port interactions** |
| Timeout / unknown | Charge throws `PaymentOutcomeUnknownException` | Same exception | **no release** |
| Null receipt | Charge returns null | Unknown error | **no release** |
| Blank payment ID | Charge returns malformed receipt | Unknown error | **no release** |
| Non-decline gateway error | Charge throws another classified error | Not swallowed/masked | **no automatic release** |
| Payment arguments | Charge responds to matchers, captor inspects args | Exact order ID / amount | No release after success |
| Stateful fake | Charge decline/success | Accurate stock count & reservation state | Fake updates state per business rules |

A strong integrated practice suite **lists not only happy paths and exceptions**, but also **negative assertions** protecting forbidden side effects.

## 14. Catching a Buggy Implementation: Skipped Compensation

Counterexample:

~~~java
try {
    payment = payments.charge(
            command.orderId(), command.amount());
} catch (PaymentDeclinedException declined) {
    // BUG: forgets to release reservation.
    throw declined;
}
~~~

Tests that only assert:

~~~java
assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(COMMAND));
~~~

would still pass. Yet:

~~~java
verify(inventory).release(HELD);
~~~

will fail, and the fake-state test will see `available` stuck at **3** instead of **5**. Both provide complementary evidence of the same failure mode.

### 14.1. Compensating the Wrong Object

Counterexample:

~~~java
inventory.release(
        new Reservation(
                "RSV-OTHER", "ORD-42", "SKU-7", 2));
~~~

If a test only writes `verify(inventory).release(any())`, it passes because it only checked **that a call occurred**. Use `verify(inventory).release(HELD)` or a captor asserting `reservationId` to protect the contract.

### 14.2. Compensating in the Wrong Order

Counterexample:

~~~java
inventory.release(held);
payments.charge(
        command.orderId(), command.amount());
~~~

Tests verifying each method independently can miss ordering bugs. `InOrder` here guards `reserve → charge → release` **for the decline scenario**.

### 14.3. Compensating After Successful Payment

Counterexample:

~~~java
PaymentReceipt payment = payments.charge(...);
inventory.release(held); // BUG: happy path must not release.
return receipt;
~~~

The test `successfulChargeReturnsReceiptWithoutRelease` includes `never().release` so it turns red. A test asserting only `CheckoutReceipt` would miss this harmful side effect.

### 14.4. Catching Every `RuntimeException`

Counterexample:

~~~java
try {
    payment = payments.charge(...);
} catch (RuntimeException error) {
    inventory.release(held);
    throw error;
}
~~~

`unknownPaymentOutcomeMustNotReleaseYet` or `unclassifiedGatewayErrorIsNotTreatedAsDecline` catches the out-of-policy release. This is not "Mockito being picky"; it is an orchestration bug that can leave money and inventory inconsistent.

### 14.5. Swallowing Compensation Errors

Counterexample:

~~~java
try {
    inventory.release(held);
} catch (RuntimeException ignored) {
    // Pretend release succeeded.
}
throw declined;
~~~

`failedCompensationKeepsBothFailuresVisible` requires `CompensationFailedException` carrying both errors, so swallowing the exception fails the test.

## 15. From Unit Tests to Integration Tests: Remaining Gaps

Mockito verification tells us the service **requested** `release`; fake-state tests show stock **inside the fake** was restored. To claim production inventory is actually released, you must test real adapters or external system states in a test environment.

| Gap | Supplementary testing direction |
| --- | --- |
| Adapter sends correct `reservationId`, HTTP verb/path, headers | Adapter/contract tests using a test server |
| Inventory stores reservations in DB with transactions/unique constraints | DB integration tests |
| Release sent but response lost | Idempotency/reconciliation contract tests |
| Two workers concurrently reserve/charge the same order | Concurrency + durable state/unique key tests |
| Release rejected or provider down | Error mapping + retry policy + workflow tests |
| Charge timeout may have succeeded | Payment lookup/idempotency contract tests |
| Crash after reserve before charge | Durable saga state + recovery tests |
| Receipt issued yet DB order persistence fails | Transaction/outbox/refund design tests |

### 15.1. Do Not Use a Mock `PaymentGateway` to Prove Real Payments Failed

~~~java
when(payments.charge(...))
        .thenThrow(new PaymentDeclinedException("Declined"));
~~~

is a **test input assumption**, not proof that a real provider always uses the same exception or never charges before declining.

Adapters need tests mapping actual status codes and error bodies into `PaymentDeclinedException` or `PaymentOutcomeUnknownException`; ambiguous cases need handling strategies aligned with the provider contract.

### 15.2. Testing Idempotency at the Boundary

A production inventory adapter might send:

~~~text
POST /reservations/RSV-99/release
Idempotency-Key: release:ORD-42:RSV-99
~~~

This is an **illustrative format**, not a specific provider's actual API. A contract test can verify the key stays stable on retries and the provider does not double-credit inventory. A unit test verifying `release(HELD)` once **does not prove** that behavior.

### 15.3. Do Not Equate Transaction Rollback With Compensation

If inventory reservation and payment charging live in different services, rolling back a local checkout database transaction **does not roll back the transaction at the provider**. The compensation branch is a separate business interaction that may require sagas/outboxes and long-lived retries.

## 16. Asynchrony, Callbacks, and Lesson Scope

The main code in Section 5 uses synchronous `PaymentGateway.charge` so the compensation branch is easy to follow. Production APIs, however, may use callbacks or `CompletableFuture`.

Alternative interface example:

~~~java
interface AsyncPaymentGateway {
    CompletableFuture<PaymentReceipt> chargeAsync(
            String orderId, BigDecimal amount);
}
~~~

A unit test can simulate a failed future:

~~~java
PaymentDeclinedException declined =
        new PaymentDeclinedException("Declined");

when(asyncPayments.chargeAsync("ORD-42", AMOUNT))
        .thenReturn(
                CompletableFuture.failedFuture(declined));
~~~

This is an **isolated snippet for a different async SUT**, not an existing method on this lesson's `CheckoutService`. With future-based APIs, the service must attach handlers for each outcome, and tests must wait for the right completion signal rather than assuming worker exceptions surface directly on the caller thread.

### 16.1. Observing an Exceptionally Completed Future Differs From Sync Exceptions

~~~java
CompletionException completion = assertThrows(
        CompletionException.class,
        () -> future.join());

assertSame(declined, completion.getCause());
~~~

With `future.get(timeout)`, the wrapper is normally `ExecutionException`. Do not assume `join` and `get` throw the same wrapper class. When checking a release callback on a worker, **wait for the entire workflow's future to complete** before verifying.

### 16.2. Do Not Use `Thread.sleep` Instead of Completion Signals

~~~java
Thread.sleep(100);
verify(inventory).release(HELD);
~~~

can be flaky: the callback may not have run yet, or release may still be waiting on I/O. In async unit tests, use `CompletableFuture`, `CountDownLatch`, controllable executors, or fake schedulers to create deterministic ordering.

### 16.3. Avoid Sharing Mocks Across Still-Running Workers

If a test finishes before a callback completes, a worker might call a mock after the fixture was torn down or while another test runs. Never re-stub or reset mocks while other threads still hold them. Configure stubs first, run the SUT, wait for completion, and only then assert/verify.

## 17. When to Use a Fake, Stub, Spy, or Real Object

| Dependency | Test objective | Appropriate choice |
| --- | --- | --- |
| `PaymentGateway` | Payment success, decline, timeout, request verification | Mockito mock |
| `InventoryReservations` | Call ordering, releasing exact reservation | Mockito mock |
| `InventoryReservations` | Stock counts increasing/decreasing across a scenario | Small in-memory fake |
| `CheckoutCommand`, `Reservation` | Immutable data | **Real** records |
| Pure calculators / validators | Checking calculation logic | **Real** objects |
| HTTP/DB inventory adapter | Real URLs, serialization, transactions, state | Integration/contract test |
| Production service with heavy I/O | Running part of real methods | Avoid spies if possible; extract ports and mock |

**There is no rule that "every dependency must be mocked."** Replace only parts involving I/O or nondeterminism according to the test's question. Keeping the SUT and value objects real is essential so tests actually exercise business logic.

## 18. Quality Check: Tests Must Catch Meaningful Faulty Changes

A test can contain many `verify` calls and still fail to protect core behavior. One way to audit a suite is to imagine a **mutation** that breaks business logic:

| Intentional faulty change in SUT | Which test should turn red? | Why? |
| --- | --- | --- |
| Remove `inventory.release(held)` in decline catch | `declinedChargeReleasesSameReservationAndRethrows` | Missing compensation interaction |
| Release before calling charge | Decline test using `InOrder` | Wrong business order |
| Release even when charge succeeds | `successfulChargeReturnsReceiptWithoutRelease` | Forbidden side effect |
| Catch all `RuntimeException` and release | `unknownPaymentOutcomeMustNotReleaseYet` | Wrong compensation on unknown outcome |
| Release a reservation with a different ID | Decline test checking `release(HELD)` | Wrong resource targeted |
| Swallow release error and throw decline normally | `failedCompensationKeepsBothFailuresVisible` | Hides compensation failure |
| Attempt a second charge after decline | `times(1)` in decline test | Could cause duplicate payment |
| Remove positive-amount validation | `invalidCommandDoesNotTouchExternalPorts` | Bad input reaches I/O |
| Charge despite `reserve` throwing `OutOfStockException` | `outOfStockDoesNotAttemptPaymentOrRelease` | Charges when out of stock |
| Return success on blank `paymentId` | `blankPaymentIdDoesNotCauseRelease` | Missing valid confirmation |
| Pass wrong order ID / amount to gateway | `captorChecksBusinessArgumentsSentToGateway` | Violates identity/amount |
| Skip updating stock in `fake.release` | `declinedPaymentRestoresAvailableStock` | State fails to recover in model |

This is a **manual mutation review**, not proof of running a mutation testing tool. In STEP 4, the goal is authoring knowledge and test scenarios; running Gradle and Content QA belongs to later verification steps.

### 18.1. One Mutation Can Be Caught by Multiple Assertions

For instance, removing `release` turns both `verify(inventory).release(HELD)` and the fake-state test red. Overlapping failure modes still provide **two different levels of evidence**. When a suite grows large, keep the key tests and trim redundant ones with identical goals to control maintenance cost.

### 18.2. Do Not Rely on Coverage Alone

Line coverage can reach high numbers with a test that walks through `catch` and asserts an exception. Yet if the test does not verify compensation, dropping `release` still slips past. Ask yourself:

> If I intentionally delete the `release` call, which test fails and does its failure message point directly to the root cause?

If the answer is "no test," the suite is missing a critical contract despite high coverage.

## 19. Argument Matcher Pitfalls in Compensation Scenarios

### 19.1. Overly Broad Matchers Can Hide Releasing the Wrong Reservation

~~~java
verify(inventory).release(any(Reservation.class));
~~~

only ensures `release` received some non-null `Reservation`. If the SUT passes a reservation belonging to **another order**, the test still passes.

Prefer when the contract requires the exact resource:

~~~java
verify(inventory).release(HELD);
~~~

or use a captor to assert `reservationId` and `orderId`. Never use `any()` just to make a data-broken test pass.

### 19.2. Never Mix Raw Arguments With Matchers

Example on another port:

~~~java
when(payments.charge(
        eq("ORD-42"),
        any(BigDecimal.class)))
        .thenReturn(new PaymentReceipt("PAY-10"));
~~~

When one argument in a method invocation uses a matcher, all remaining arguments in that same call must also use matchers such as `eq(...)`.

Counterexample:

~~~java
// WRONG: raw "ORD-42" mixed with a matcher.
when(payments.charge(
        "ORD-42",
        any(BigDecimal.class)))
        .thenReturn(new PaymentReceipt("PAY-10"));
~~~

Mockito will report `InvalidUseOfMatchersException`, not a checkout business error. When a test involves a single order, exact literals on both arguments are usually clearer.

### 19.3. `BigDecimal.equals` Considers Scale

~~~java
new BigDecimal("30.0").equals(
        new BigDecimal("30.00")); // false
~~~

If the SUT passes an amount from a DTO with a different scale, literal `AMOUNT = new BigDecimal("30.00")` may fail to match. Before loosening the matcher to `argThat(a -> a.compareTo(AMOUNT) == 0)`, determine **whether scale is part of the payment contract**. If amounts must carry two decimal places, keep the scale requirement and fix normalization where it belongs.

### 19.4. `any(Class)` Does Not Match `null`

`any(Reservation.class)` matches only non-null `Reservation` objects in modern Mockito. If you need to verify that **zero `release` calls occurred including `null`**, consider `verify(inventory, never()).release(any())` because `any()` is untyped and can match `null`, or use `nullable(Reservation.class)` depending on method signature and test intent.

In this example **passing `null` to release is never valid**, yet a negative assertion aims to block all releases. You can write:

~~~java
verify(inventory, never()).release(any());
~~~

to forbid every argument, including `null`. In the main suite, `any(Reservation.class)` suffices to show no release occurred with a valid reservation, though it does **not have the exact same scope** as claiming "zero `release` invocations." Under strict rules, pick the matcher matching the scope you need to protect.

### 19.5. When Multiple Invocations Occur on the Same Mock

Mockito's `verify(inventory).release(HELD)` defaults to **one matching invocation**. It does not forbid another `release` call with a different object. If business rules strictly forbid any additional release in the same scenario, you can write:

~~~java
verify(inventory, times(1)).release(HELD);
verify(inventory, times(1)).reserve(
        "ORD-42", "SKU-7", 2);
verifyNoMoreInteractions(inventory);
~~~

However, `verifyNoMoreInteractions` can make tests brittle if valid methods unrelated to compensation are added later. Use it only when **zero additional interactions on inventory** is part of the contract; do not apply it reflexively to every mock.

## 20. Testing Dual Failures and Incident-Handling Policies

Three cases are often wrongly lumped together:

**A. Payment declined and release succeeded**

- Payment has evidence of decline.
- Release was called and threw no exception under the mock.
- SUT rethrows the original `PaymentDeclinedException`.
- Do not claim production stock was restored solely because the mock returned normally.

**B. Payment declined and release failed**

- Payment is still a definitive decline.
- Compensation was attempted but failed.
- SUT throws `CompensationFailedException` with cause and suppressed error.
- A real system needs durable state/alerts and possibly idempotent release retries.

**C. Payment outcome unknown**

- No evidence whether charge succeeded or definitively declined.
- Do not release automatically under the lesson's policy.
- Requires payment lookup and an orchestrated `PAYMENT_UNKNOWN` state.
- Blindly retrying charge risks double-charging.

### 20.1. Operational Logs Should Never Contain Secrets

When designing production logging for dual failures, log only permitted fields such as:

~~~text
orderId=ORD-42
reservationId=RSV-99
workflowState=COMPENSATION_REQUIRED
paymentErrorType=PaymentDeclinedException
compensationErrorType=InventoryUnavailableException
~~~

Never log card numbers, auth tokens, full request bodies, or raw payment payloads without a sensitive-data handling policy. Test fixtures use fake IDs; never put real customer data in Markdown.

### 20.2. Do Not Treat Swallowed Exceptions as "Resilient" Handling

Swallowing release failures and pretending nothing happened only silences test noise; it **does not recover resources**. A resilient system tracks which workflows are pending, supports safe querying/retrying, and raises alerts when deadlines pass.

## 21. Designing Idempotency and Durable Workflows as Next Steps

The demo code is a **unit-test seam**, not a complete saga engine. When evolving toward production, explicitly define three IDs:

- **Order ID:** business identifier of the checkout request.
- **Reservation ID:** identifier of the stock hold so the right resource is released.
- **Payment idempotency key:** provider-supported key ensuring retried charge requests do not produce multiple charges per provider contract.

A minimal workflow model:

~~~mermaid
stateDiagram-v2
    [*] --> VALIDATING
    VALIDATING --> RESERVING: valid request
    RESERVING --> RESERVED: reserve success
    RESERVING --> FAILED: out of stock
    RESERVED --> CHARGING: call provider
    CHARGING --> PAID: confirmed success
    CHARGING --> RELEASE_REQUIRED: confirmed decline
    CHARGING --> PAYMENT_UNKNOWN: timeout / ambiguous
    RELEASE_REQUIRED --> DECLINED: confirmed release
    RELEASE_REQUIRED --> COMPENSATION_PENDING: release failed
    PAYMENT_UNKNOWN --> PAID: query confirms paid
    PAYMENT_UNKNOWN --> RELEASE_REQUIRED: query confirms not paid
    COMPENSATION_PENDING --> DECLINED: idempotent release retry
    PAID --> [*]
    DECLINED --> [*]
    FAILED --> [*]
~~~

This diagram shows a **proposed extended design**, not a state machine implemented in Section 5's `CheckoutService`. If implemented in practice:

1. Persist state before/after external effects with clear commits.
2. When a charge is uncertain, query status by idempotency key.
3. Never automatically re-charge when you do not know whether the previous attempt succeeded.
4. Use workflows/outboxes to recover after crashes.
5. Guard concurrent requests sharing an order ID with appropriate unique constraints/locks.
6. Design release to be idempotent or detect duplicates via reservation ID.
7. Test failure modes using integration/concurrency tests against real adapters.

Adding an `AtomicBoolean` or `verify(times(1))` alone does not give exactly-once processing across multiple JVMs.

## 22. Risk-Based Test Organization

| Test type | Question to answer | Tools / environment |
| --- | --- | --- |
| Service unit | Does decline call the exact release after charge? | Mockito + JUnit Jupiter |
| Service unit | Does unknown outcome avoid mistaken release? | Mockito `thenThrow` + `never` |
| State unit | After decline, does stock in the model return to prior level? | Hand-written fake inventory |
| Adapter contract | Which payment error codes count as definitive decline? | HTTP stub server / provider contract |
| Inventory contract | Is release ID right and idempotent? | Test adapter / provider sandbox |
| DB integration | Is workflow state persisted with unique order constraint? | Appropriate test DB |
| Concurrency | Do two concurrent checkouts double-charge? | Latch/barrier + DB/idempotency |
| E2E | Does a critical order traverse multiple systems? | Isolated test environment, safe data |
| Resilience | Do timeouts, retries, crashes, and recovery follow policy? | Controlled failure injection, scheduler, integration |

**Pick the right test layer to guard each risk**, rather than turning every test into E2E or mocking everything until no real code runs.

### 22.1. CI Layering

Mockito unit tests and fake-state tests can run on every PR. Run adapter/DB contract tests in an appropriate integration pipeline, and provider sandbox/smoke tests on a schedule or upon contract changes. Never send real payments from unit suites. Adjust this organization according to CI capacity, access permissions, quotas, and project risk.

### 22.2. Do Not Drop Unit Tests Just Because You Have E2E

E2E tests can check a happy path, yet struggle to reliably reproduce `payment decline + release failure`. Unit tests deterministically trigger exact dual failures and give clear root-cause messages. Both layers complement each other.

## 23. Troubleshooting: Symptoms and How to Verify

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `verify(inventory).release` fails | SUT did not release on decline | Check `catch` targets the exact exception type |
| `assertThrows(PaymentDeclinedException)` passes yet stock is not restored | Test only checked the exception | Verify release; add fake-state test |
| Release called with a different ID | SUT created/copied wrong reservation | `verify(HELD)` or `ArgumentCaptor` |
| Payment called despite no stock | Service charges first / ignores reserve failure | `verifyNoInteractions(payments)` |
| Release happens before charge | Wrong orchestration | `InOrder` reserve → charge → release |
| Successful payment still releases | `catch`/`finally` scope is wrong | `never().release(...)` on happy path |
| Mockito reports `UnnecessaryStubbingException` | Shared stub unused in early-error test | Move stub into the corresponding test |
| Mockito reports `InvalidUseOfMatchersException` | Mixed literals with `any/eq` | Use matchers consistently |
| Mockito reports `PotentialStubbingProblem` | Stub argument differs from invocation in strict mode | Check order ID, amount scale, matchers |
| `when(inventory.release(...))` fails to compile | `release` is a `void` method | Use `doThrow(...).when(...)` |
| Test fails with a different exception type | Release also threw or SUT wrapped exception | Assert cause and suppressed per contract |
| Timeout triggers release | Catch on `RuntimeException` is too broad | Separate definitive decline vs. unknown |
| Mockito mock release passes yet real stock does not change | Real adapter is mocked out | Add contract/integration tests |
| Individual test passes, full suite fails | Shared state/mocks or parallel race | Fresh fixture per test, clean up async work |
| Flaky test in CI | Unfinished callback, `Thread.sleep` | Future/latch with explicit deadline |
| Fake stock turns negative | Fake lacks reserve check or has race | Fix fake, add invariant tests, integration concurrency |
| Test proves single charge yet production double-charges | Retries/multi-instance and idempotency unguarded | Payment key + durable workflow |
| Recovery failure unreproducible | Missing durable state / failure injection | Add state-machine tests at proper layer |

### 23.1. Seven-Question Debugging Process

1. **Where did the failure occur?** Input validation, inventory reserve, payment charge, or inventory release?
2. **Was payment definitively declined?** If it merely timed out, do not use a decline test.
3. **Which exact reservation must be released?** Check ID and quantity.
4. **Were interactions in the right order?** Reserve → charge → release.
5. **Which exception reached the caller?** Original decline or compensation failure? Are both preserved?
6. **Is the test checking interaction or state?** Mockito `verify` differs from fake available counts and DB commits.
7. **Are there network/concurrency risks outside unit tests?** Record them in the integration and recovery plan.

Do not start with `lenient()`, `reset(mock)`, or removing `verify` just to make the suite pass.

## 24. Graded Practice Exercises

### Exercise 1 — Build the Fixture Yourself

Construct a real `CheckoutService` with two mocks, a valid `CheckoutCommand`, and a `Reservation` with a fixed ID. Explain why you must not mock the SUT.

### Exercise 2 — Happy Path

Stub inventory to return the reservation and payment to return `PAY-10`. Assert the right `CheckoutReceipt` and verify inventory **never releases**.

### Exercise 3 — Basic Decline

Use `thenThrow(new PaymentDeclinedException(...))`, call the SUT, and assert the exception. Add verification that the exact reservation is released.

### Exercise 4 — Compensation Order

Use `InOrder` to verify reserve → charge → release. Temporarily change the SUT to release before charging and observe the test fail.

### Exercise 5 — Never Charge When Out of Stock

Stub `inventory.reserve` to throw `OutOfStockException`. Assert `verifyNoInteractions(payments)` and no release.

### Exercise 6 — Bad Input Stops Early

Try blank order ID, null SKU, quantity 0, negative amount. Declare zero stubs; assert zero port interactions.

### Exercise 7 — `doThrow` for `void`

Stub `inventory.release` with `doThrow`, then trigger payment decline. Assert `CompensationFailedException`.

### Exercise 8 — Preserve Both Errors

In Exercise 7, assert `getCause()` is the exact original decline object and `getSuppressed()[0]` is the exact original release error object.

### Exercise 9 — Unknown Outcome

Stub payment to throw `PaymentOutcomeUnknownException`; assert the service **does not release**. Explain why a network timeout cannot be treated as a decline.

### Exercise 10 — Invalid Payment Response

Have payment return `null` and return a receipt with a blank payment ID. Assert `PaymentOutcomeUnknownException` and verify no release.

### Exercise 11 — `ArgumentCaptor`

Use two captors to capture the order ID and amount the SUT sends to the payment gateway. Assert exact values `ORD-42` and `30.00`.

### Exercise 12 — Wrong Reservation ID

Temporarily alter the SUT to release a different reservation ID. Write an assertion tight enough to catch the bug; why is `any(Reservation.class)` insufficient?

### Exercise 13 — Inventory Fake

Create a fake with an available map and a reservation map. On decline, assert stock returns to its initial count; on success, assert stock decreases and the reservation stays active.

### Exercise 14 — Mutation Checks

Try removing release, releasing after success, catching all `RuntimeException`, and releasing twice. Which test catches each mutation?

### Exercise 15 — Retries and Idempotency

A charge request may have succeeded before timing out. Design an idempotency key and workflow lookup; propose a test forbidding a blind second charge.

### Exercise 16 — Async Callbacks

Propose an `AsyncPaymentGateway` returning `CompletableFuture`. Simulate failure via `failedFuture`; wait for completion and verify release occurs only after a definitive decline. Do not use sleep.

### Exercise 17 — Recovering From Compensation Failure

Design a durable `COMPENSATION_PENDING` state, retry by reservation ID, and a test restarting the workflow after a crash. Identify which assertions cannot be proven with unit mocks alone.

### Exercise 18 — Testing Boundary Review

Build a table: which behaviors can be tested with Mockito, which need a fake, and which need adapter/DB/provider tests. Explain why green unit tests do not guarantee production inventory/payments are right.

### Exercise 19 — Protecting Sensitive Data

Design an event log for decline/release failures keeping only order ID, reservation ID, error type, and workflow state—never logging tokens, cards, or payment payloads.

### Exercise 20 — Evaluating Tests After Refactoring

Refactor validation logic or extract a pure mapper inside the service while preserving the contract. Which tests should remain green? Explain why you should not verify every internal helper.

## 25. Self-Assessment Rubric

A solution can be reviewed against this matrix:

| Criterion | Meets expectations when |
| --- | --- |
| Real SUT | Test instantiates `new CheckoutService(...)` and only doubles ports |
| Accurate branch stubbing | `thenThrow` for decline, `doThrow` for void release failure |
| Outcome | Asserts exact receipt/exception/cause/suppressed |
| Compensation | Verifies exact reservation is released **after** payment decline |
| Preventing side effects | Never releases after success/unknown; never charges when invalid/out of stock |
| Business ordering | `InOrder` protects only reserve → charge → release |
| Data contract | Order ID and amount are stubbed/verified/captured accurately |
| Test lifecycle | Fresh mocks/fakes per test, no state leakage |
| Unknown-outcome risk | Does not interpret timeouts as definitive declines |
| Evidence scope | Distinguishes mock verify, fake state, and real integration |
| Resilience | Does not over-verify helpers; tests catch behavioral bugs under mutation |
| Documentation | Provides clear rationale for compensation policy and recovery approach |

Do not grade by "the more mocks, the better." A good test makes **conditions, outcomes, and critical side effects immediately clear**, catches business bugs, and stays independent of unrequired implementation details.

## 26. Final Checklist

- [ ] Can define compensation behavior following a definitive payment decline.
- [ ] Can distinguish compensation from SQL rollback and retry.
- [ ] Knows why not to release automatically when payment outcome is unknown.
- [ ] Clearly identifies mockable ports: `InventoryReservations` and `PaymentGateway`.
- [ ] Runs the real `CheckoutService` in tests.
- [ ] Builds fixtures with consistent order ID, amount, and reservation ID.
- [ ] Uses `when(...).thenReturn` for successful reservation.
- [ ] Uses `when(...).thenThrow` to simulate payment decline.
- [ ] Uses `doThrow(...).when(...)` to simulate `void` release errors.
- [ ] Asserts the exact decline exception when release succeeds.
- [ ] Asserts both decline cause and suppressed release error when compensation fails.
- [ ] Uses `InOrder` to check reserve → charge → release when required by contract.
- [ ] Verifies releasing the exact reservation, not just overly broad `any()`.
- [ ] Knows how `never()` differs from `verifyNoInteractions`.
- [ ] Does not call payment when validation or reservation fails.
- [ ] Does not release after payment succeeds.
- [ ] Does not immediately release if payment outcome is unknown.
- [ ] Does not treat null receipt / blank ID as a definitive decline.
- [ ] Knows how to use `ArgumentCaptor` for order ID, amount, and reservation.
- [ ] Does not mix raw arguments with Mockito matchers in the same invocation.
- [ ] Declares only stubs needed by each test; preserves strict stubbing.
- [ ] Does not use `Mockito.reset` to mask shared fixtures.
- [ ] Uses a stateful fake when proving available stock changes in the test model.
- [ ] Does not treat Mockito `verify(release)` as proof that production stock updated.
- [ ] Knows idempotency keys, durable workflows, and reconciliation are essential in real systems.
- [ ] Does not use `Thread.sleep` to guess callback completion.
- [ ] Does not put card numbers, access tokens, or raw payment bodies into test logs.
- [ ] Tests stay green under valid internal refactoring.
- [ ] Can identify at least one mutation that each key test catches.

## 27. Summary: Compensation Must Be Observed as Behavior, Not Just an Exception

**The core lesson** is: when payment is declined after reserving stock, tests must prove **compensation was requested with the right reservation and in the right sequence**, rather than merely seeing `assertThrows(PaymentDeclinedException.class)` succeed.

With Mockito:

- `thenThrow` produces a **definitive decline** from the payment gateway.
- `verify` and `InOrder` protect reserve → charge → release.
- `never`/`verifyNoInteractions` protect actions **forbidden from happening**.
- `doThrow` injects failures into `void` compensation methods.
- `assertSame`, `getCause`, and `getSuppressed` guard against losing error details in dual failures.
- `ArgumentCaptor` lets you inspect exact data at boundaries.
- An inventory fake adds verification of **model state** after compensation.

More important than syntax is **classifying payment outcomes properly**: *definitive decline* differs from *unknown outcome*. Unknown cases require tracking/reconciliation, not treating them as declines. A production system also needs durability, idempotency, and integration tests; Mockito verifies only orchestration logic inside simulated boundaries.

**Takeaway:** Good integrated testing does not mock everything to "always succeed," nor does it treat every exception as the same error. It creates accurate failure modes, calls the **real SUT**, verifies both compensatory effects and forbidden actions, and honestly states what test doubles cannot prove.
