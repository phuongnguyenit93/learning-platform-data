# Mocking External Gateways by Contract

## 1. How Does Mocking a Gateway by Contract Differ from Stubbing for a Green Test?

Suppose `orders` must ask an external payment provider to **authorize an amount** before writing the outcome to the database and publishing a business event. A test like:

~~~java
when(paymentGateway.authorize(any()))
        .thenReturn(new Authorized("auth-123"));

checkoutService.authorize(orderId, customerId, amount, currency);

verify(paymentGateway).authorize(any());
~~~

only proves a call hit a mock returning a test-chosen answer. It **does not check** whether the gateway received the right amount, currency, or idempotency key; it does not distinguish a customer decline from a network error; and it certainly does not prove the real HTTP request honors the provider's contract.

**Mocking a gateway by contract** means defining the invariants across the integration boundary *upfront*, then testing each one purposefully:

1. **Input contract:** The gateway receives the right `orderId`, amount, currency, and stable idempotency key; unnecessary/sensitive data is never sent outward.
2. **Outcome contract:** Approval and decline are **two distinct business outcomes**; timeouts, HTTP 429/5xx, or malformed responses are **integration failures**, not "payment declined."
3. **Side-effect contract:** Invalid inputs are blocked before calling the provider; authorization persists state and emits the right event; decline emits no "authorized" event.
4. **Retry contract:** One logical attempt reuses the same idempotency key across retries; Mockito invocation counts do not prove the provider executed only one side effect.
5. **Transport contract:** HTTP method, path, headers, JSON body, status/error mapping, and schema must be tested on the **real adapter** against a fake HTTP server, not just a mocked Java interface.

This lesson belongs to the **Mocks and Spies** chapter in `SPRING_MODULITH_VERIFICATION_TESTING`: verifying Spring Modulith architectural boundaries with `ApplicationModules`, `@ApplicationModuleTest`, data, events, integration testing, and CI quality gates. The scope here **focuses on the external gateway's contract**; basic Mockito mechanics are mentioned only when they directly clarify a contract clause.

### After This Lesson, You Should Be Able To

- Define a concrete contract for an outbound payment authorization gateway.
- Use `ArgumentCaptor`, typed matchers, negative verification, and failure stubs to verify **exact data, exact outcomes, and exact branches**.
- Keep `OrderCheckoutService`, persistence, and event publication real in `@ApplicationModuleTest`, while mocking the **outbound port**.
- Run the real HTTP adapter against `MockRestServiceServer` to verify URLs, headers, payloads, and 4xx/429/5xx mappings.
- Distinguish evidence from port mocks, adapter tests, provider contract tests, and end-to-end retry/idempotency tests.

## 2. Concrete Contract Before Writing Any when(...)

Assume the provider publishes a `v1` HTTP contract with rules **agreed upon for this example**, not a universal standard for every payment API.

| Detail | Selected contract |
| --- | --- |
| Method/route | `POST /v1/authorizations`. |
| Idempotency | `Idempotency-Key` header stable for the same `orderId` and same logical authorization attempt. |
| JSON request | `orderReference` (UUID as string), `amountMinor` (integer minor units), `currency` (ISO 4217). |
| 200, `status=AUTHORIZED` | Non-blank `authorizationId`; transaction approved by provider. |
| 200, `status=DECLINED` | Contains `declineCode`; this is a **business outcome**, not a transport error. |
| HTTP 429 or 5xx | Transient error, retryable under a **bounded policy** using the same idempotency key. |
| HTTP 400/401/403/409 | Never auto-retry endlessly; classify config, auth, input, or idempotency conflicts per provider contract. |
| Timeout/network reset | Outcome may be **unknown**: the provider might have authorized before the response was lost. |
| Missing JSON fields, unknown `status` | **Contract violation**, never silently treated as `AUTHORIZED` or `DECLINED`. |

Two critical points:

**First, never equate `DECLINED` with an HTTP error.** One provider may return `200` containing `DECLINED`; another may use HTTP 402/422. The adapter must map according to the **actual contract**, not generic naming assumptions.

**Second, timeout means *unknown outcome*, not guaranteed "unauthorized."** If a client times out after the provider processed the request, resending with a new key can cause duplicate charges. That is why `Idempotency-Key` and reconciliation are part of the contract, not decorative mock details.

### 2.1. An Illustrative Exchange

Request:

~~~http
POST /v1/authorizations HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Idempotency-Key: auth:v1:4fde88de-9eb1-4677-a682-7e23ae949a21

{"orderReference":"4fde88de-9eb1-4677-a682-7e23ae949a21","amountMinor":125000,"currency":"VND"}
~~~

Authorized response:

~~~json
{"status":"AUTHORIZED","authorizationId":"pay_auth_77"}
~~~

Declined response:

~~~json
{"status":"DECLINED","declineCode":"INSUFFICIENT_FUNDS"}
~~~

In this example, VND has `0` decimal fraction digits in minor units under ISO 4217: `125000 VND` is sent as `125000` minor units. For USD, `12.50 USD` becomes `1250` minor units. **Do not mechanically multiply all currencies by 100.** If a provider defines units differing from ISO 4217, the adapter must obey that provider's contract and test the conversion.

### 2.2. Separating Types of Evidence

| Test | What it proves | What it does NOT prove |
| --- | --- | --- |
| Unit test mocking `PaymentGateway` | SUT calls the port with the right request and reacts to stubbed outcomes/exceptions. | HTTP URL/headers/serialization, real provider behavior. |
| `@ApplicationModuleTest` mocking gateway | Module's internal logic, DB state, and event publication under the simulated contract. | That the provider received the request. |
| Adapter test + fake HTTP server | Actual adapter requests/responses within fixtures; status, header, money mappings. | That production provider matches fixtures. |
| Provider sandbox/consumer-driven contract | Compatibility with the provider or specification verified at test time. | Every outage/timeout or exactly-once business effect. |
| Retry/recovery integration | Idempotency/reconciliation across multiple attempts and simulated failure windows. | Any failure mode outside test scope. |

## 3. Where Should the Outbound Port Live in Spring Modulith?

In a system where the `orders` module calls a payment provider **outside the application**:

~~~text
com.example.shop
├── ShopApplication.java
└── orders                         ← Spring Modulith application module
    ├── OrderCheckoutService.java
    ├── events
    │   ├── PaymentAuthorized.java
    │   └── package-info.java
    └── internal
        ├── AuthorizationRecorder.java
        ├── PaymentAttemptEntity.java
        ├── PaymentAttemptRepository.java
        ├── PaymentStatus.java
        └── payment
            ├── PaymentGateway.java
            ├── AuthorizationRequest.java
            ├── AuthorizationDecision.java
            ├── GatewayUnavailableException.java
            ├── GatewayContractException.java
            └── http
                └── HttpPaymentGateway.java
~~~

In this design, **the `PaymentGateway` port belongs to the `orders` module itself**. The HTTP adapter is an implementation detail under `orders.internal.payment.http`. There is no need to create a new application module just to mock the provider:

~~~mermaid
flowchart LR
    S["OrderCheckoutService"] --> P["PaymentGateway port"]
    P --> A["HttpPaymentGateway adapter"]
    A --> V["External provider HTTPS"]
    S --> R["AuthorizationRecorder"]
    R --> DB[("PaymentAttemptRepository / DB")]
    R --> E["ApplicationEventPublisher"]
    T["@ApplicationModuleTest orders"] -. "MockitoBean" .-> P
    T --> R
    T --> DB
    T --> E
~~~

In **module tests**, mock the port to isolate networking while keeping the application service, recorder, JPA, and publisher real. In **adapter tests**, keep `HttpPaymentGateway` real while replacing the **external HTTP server** with `MockRestServiceServer`. These two tests verify two different contracts.

**If the payment adapter lives in a separate Spring Modulith integration module**, `orders` must depend on that module's **public/named interface**; `@ApplicationModuleTest(STANDALONE)` can then create `@MockitoBean` at the cross-module public interface. The rule stays constant: *mock at the boundary you need to isolate, never import another module's internal repositories or implementations*.

## 4. Java Port: Requests and Outcomes Are Meaningful Types

File `orders/internal/payment/AuthorizationRequest.java`:

~~~java
package com.example.shop.orders.internal.payment;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

public record AuthorizationRequest(
        UUID orderId,
        BigDecimal amount,
        String currency,
        String idempotencyKey
) {
    public AuthorizationRequest {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(idempotencyKey, "idempotencyKey");
        if (amount.signum() <= 0 || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid authorization request");
        }
    }
}
~~~

File `orders/internal/payment/AuthorizationDecision.java`:

~~~java
package com.example.shop.orders.internal.payment;

import java.util.Objects;

public sealed interface AuthorizationDecision
        permits AuthorizationDecision.Authorized,
                AuthorizationDecision.Declined {

    record Authorized(String authorizationId)
            implements AuthorizationDecision {
        public Authorized {
            Objects.requireNonNull(authorizationId);
            if (authorizationId.isBlank()) {
                throw new IllegalArgumentException(
                        "authorizationId is blank");
            }
        }
    }

    record Declined(String reasonCode)
            implements AuthorizationDecision {
        public Declined {
            Objects.requireNonNull(reasonCode);
            if (reasonCode.isBlank()) {
                throw new IllegalArgumentException(
                        "reasonCode is blank");
            }
        }
    }
}
~~~

File `orders/internal/payment/PaymentGateway.java`:

~~~java
package com.example.shop.orders.internal.payment;

public interface PaymentGateway {
    AuthorizationDecision authorize(AuthorizationRequest request);
}
~~~

Two exceptions belonging to the port contract:

~~~java
package com.example.shop.orders.internal.payment;

public class GatewayUnavailableException
        extends RuntimeException {
    public GatewayUnavailableException(String message) {
        super(message);
    }
    public GatewayUnavailableException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

~~~java
package com.example.shop.orders.internal.payment;

public class GatewayContractException
        extends RuntimeException {
    public GatewayContractException(String message) {
        super(message);
    }
    public GatewayContractException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

These snippets are **two separate exception files**; never place two public classes in one Java file.

**Contract decision:** `Authorized` or `Declined` is a **return value**, whereas `GatewayUnavailableException` represents a transient/unknown-outcome failure and `GatewayContractException` indicates the adapter cannot interpret the response per contract. Never write:

~~~java
// Wrong: network failure disguised as a business decline.
catch (Exception ignored) {
    return new AuthorizationDecision.Declined("NETWORK_ERROR");
}
~~~

Doing so records "customer declined" when the provider may actually have approved. A clean contract separates **reconciliation** policies from genuine decline branches.

### 4.1. Never Send Data Not in the Contract

`AuthorizationRequest` **omits** email, phone number, address, or the full `CustomerEntity`. `customerId` is only used to store the relation in `orders`'s internal database. Before adding any field to an external request, verify the provider needs it and review privacy/compliance rules.

### 4.2. BigDecimal Is the Domain Amount; the Adapter Owns Money Serialization

The port accepts `BigDecimal` to avoid floating-point issues, while the HTTP adapter converts the amount into `amountMinor` per currency. Separating layers keeps business unit tests independent of provider money encoding; adapter tests must guard the **real conversion rules**, including scale and overflow.

## 5. Use Case and Transactions: Keep Network Calls Out of DB Write Transactions

File `orders/internal/PaymentStatus.java`:

~~~java
package com.example.shop.orders.internal;

public enum PaymentStatus {
    AUTHORIZED,
    DECLINED
}
~~~

File `orders/internal/PaymentAttemptEntity.java`:

~~~java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.math.BigDecimal;
import java.util.UUID;

@Entity
@Table(name = "payment_attempts")
public class PaymentAttemptEntity {

    @Id
    private UUID orderId;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(nullable = false, length = 3)
    private String currency;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private PaymentStatus status;

    @Column(name = "idempotency_key",
            nullable = false, unique = true, length = 128)
    private String idempotencyKey;

    @Column(name = "authorization_id")
    private String authorizationId;

    @Column(name = "decline_code")
    private String declineCode;

    protected PaymentAttemptEntity() {}

    private PaymentAttemptEntity(
            AuthorizationFields f,
            PaymentStatus status,
            String authorizationId,
            String declineCode) {
        this.orderId = f.orderId();
        this.customerId = f.customerId();
        this.amount = f.amount();
        this.currency = f.currency();
        this.idempotencyKey = f.idempotencyKey();
        this.status = status;
        this.authorizationId = authorizationId;
        this.declineCode = declineCode;
    }

    public static PaymentAttemptEntity authorized(
            AuthorizationFields fields, String authorizationId) {
        return new PaymentAttemptEntity(
                fields, PaymentStatus.AUTHORIZED,
                authorizationId, null);
    }

    public static PaymentAttemptEntity declined(
            AuthorizationFields fields, String reasonCode) {
        return new PaymentAttemptEntity(
                fields, PaymentStatus.DECLINED,
                null, reasonCode);
    }

    public UUID getOrderId() { return orderId; }
    public BigDecimal getAmount() { return amount; }
    public String getCurrency() { return currency; }
    public PaymentStatus getStatus() { return status; }
    public String getIdempotencyKey() { return idempotencyKey; }
    public String getAuthorizationId() { return authorizationId; }
    public String getDeclineCode() { return declineCode; }

    public record AuthorizationFields(
            UUID orderId, UUID customerId,
            BigDecimal amount, String currency,
            String idempotencyKey) {}
}
~~~

File `orders/internal/PaymentAttemptRepository.java`:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PaymentAttemptRepository
        extends JpaRepository<PaymentAttemptEntity, UUID> {}
~~~

File `orders/events/PaymentAuthorized.java`:

~~~java
package com.example.shop.orders.events;

import java.util.UUID;

public record PaymentAuthorized(
        UUID eventId,
        UUID orderId,
        String authorizationId,
        String idempotencyKey
) {}
~~~

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

To **avoid holding a database transaction open while waiting on HTTP**, the use case calls the gateway **first**, then calls another bean to persist the outcome in a transaction.

File `orders/OrderCheckoutService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.internal.AuthorizationRecorder;
import com.example.shop.orders.internal.PaymentStatus;
import com.example.shop.orders.internal.payment.AuthorizationRequest;
import com.example.shop.orders.internal.payment.PaymentGateway;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;
import java.util.UUID;

@Service
public class OrderCheckoutService {

    private final PaymentGateway gateway;
    private final AuthorizationRecorder recorder;

    public OrderCheckoutService(
            PaymentGateway gateway,
            AuthorizationRecorder recorder) {
        this.gateway = gateway;
        this.recorder = recorder;
    }

    public PaymentStatus authorize(
            UUID orderId, UUID customerId,
            BigDecimal amount, String currency) {
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Amount must be positive");
        }
        // Example provider contract requires uppercase ISO 4217.
        Currency.getInstance(currency);

        String key = "auth:v1:" + orderId;
        var request = new AuthorizationRequest(
                orderId, amount, currency, key);

        var decision = gateway.authorize(request);
        return recorder.record(request, customerId, decision);
    }
}
~~~

File `orders/internal/AuthorizationRecorder.java`:

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.PaymentAuthorized;
import com.example.shop.orders.internal.PaymentAttemptEntity.AuthorizationFields;
import com.example.shop.orders.internal.payment.AuthorizationDecision;
import com.example.shop.orders.internal.payment.AuthorizationRequest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class AuthorizationRecorder {

    private final PaymentAttemptRepository attempts;
    private final ApplicationEventPublisher events;

    public AuthorizationRecorder(
            PaymentAttemptRepository attempts,
            ApplicationEventPublisher events) {
        this.attempts = attempts;
        this.events = events;
    }

    @Transactional
    public PaymentStatus record(
            AuthorizationRequest request, UUID customerId,
            AuthorizationDecision decision) {
        var fields = new AuthorizationFields(
                request.orderId(), customerId,
                request.amount(), request.currency(),
                request.idempotencyKey());

        if (decision instanceof
                AuthorizationDecision.Authorized approved) {
            attempts.save(PaymentAttemptEntity.authorized(
                    fields, approved.authorizationId()));

            events.publishEvent(new PaymentAuthorized(
                    UUID.randomUUID(),
                    request.orderId(),
                    approved.authorizationId(),
                    request.idempotencyKey()));
            return PaymentStatus.AUTHORIZED;
        }

        if (decision instanceof
                AuthorizationDecision.Declined declined) {
            attempts.save(PaymentAttemptEntity.declined(
                    fields, declined.reasonCode()));
            return PaymentStatus.DECLINED;
        }

        throw new IllegalArgumentException(
                "Unsupported authorization decision");
    }
}
~~~

**Why a separate `AuthorizationRecorder` bean?** Calling an `@Transactional` method on another bean through its Spring proxy ensures the database write gets an explicit transaction; calling `this.record(...)` on the same bean can bypass the proxy. `OrderCheckoutService.authorize` has no `@Transactional`, so the network call sits outside the recorder's write transaction.

**Design limitation kept explicit:** A provider may authorize, yet `attempts.save` may fail afterward or the process may crash before commit. HTTP and the database are **not atomic** just because the recorder has `@Transactional`. A stable `orderId`/idempotency key enables reconciliation, yet this example does not implement **end-to-end safe retries**, pre-call existence checks, or idempotent event publication. Those require separate design and testing later.

## 6. Contract Matrix: Tabulate Before Stubbing

Each row below should have **its own distinct observation goal**, rather than using one happy-path mock as proof for everything.

| Case | What must the gateway receive / return? | Outcome inside module |
| --- | --- | --- |
| Valid + provider `AUTHORIZED` | Right amount/currency/orderId/key; returns `Authorized("auth-...")`. | `AUTHORIZED` row, exact `authorizationId`, one `PaymentAuthorized` for order. |
| Valid + `DECLINED` | Same request contract; returns `Declined("...")`. | `DECLINED` row, reason stored, **no** `PaymentAuthorized` emitted. |
| Non-positive amount | **Never call** gateway. | Validation exception; no row/event created. |
| HTTP timeout / 429 / 5xx classified by adapter | Port throws `GatewayUnavailableException`. | No fake `AUTHORIZED`/`DECLINED` stored; no authorized event; retry/reconciliation is a separate workflow. |
| Provider response missing field or unknown status | Port throws `GatewayContractException`. | Fail closed; do not persist false authorized/declined state. |
| Two retries for the same logical order | **Same idempotency key**. | Needs retry policy, DB dedup, and event checks; do not infer from `times(1)`. |
| Changing amount/currency for the same key | Must reject or open a new logical attempt per policy. | Never silently reuse the key for a different transaction. |

The **second and third columns** dictate the matchers and assertions you will write, rather than writing `when(any()).thenReturn(...)` first and inventing a business story afterward.

## 7. Unit Tests Focusing on the Outbound Request Contract

Unit tests can mock `AuthorizationRecorder` to isolate gateway-calling responsibility; `PaymentGateway` is also mocked. This tests the **request contract and orchestration**, not the database or HTTP.

~~~java
package com.example.shop.orders;

import com.example.shop.orders.internal.AuthorizationRecorder;
import com.example.shop.orders.internal.PaymentStatus;
import com.example.shop.orders.internal.payment.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderCheckoutGatewayContractTests {

    @Mock PaymentGateway gateway;
    @Mock AuthorizationRecorder recorder;

    @Test
    void sendsExactAuthorizationContractToGateway() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000");
        var approved =
                new AuthorizationDecision.Authorized("pay_auth_77");

        when(gateway.authorize(any(AuthorizationRequest.class)))
                .thenReturn(approved);
        when(recorder.record(
                any(AuthorizationRequest.class),
                eq(customerId), eq(approved)))
                .thenReturn(PaymentStatus.AUTHORIZED);

        var checkout = new OrderCheckoutService(
                gateway, recorder);
        var result = checkout.authorize(
                orderId, customerId, amount, "VND");

        assertThat(result).isEqualTo(PaymentStatus.AUTHORIZED);

        var captured = ArgumentCaptor.forClass(
                AuthorizationRequest.class);
        verify(gateway).authorize(captured.capture());

        AuthorizationRequest request = captured.getValue();
        assertThat(request.orderId()).isEqualTo(orderId);
        assertThat(request.amount())
                .isEqualByComparingTo(amount);
        assertThat(request.currency()).isEqualTo("VND");
        assertThat(request.idempotencyKey())
                .isEqualTo("auth:v1:" + orderId);

        verify(recorder).record(
                same(request), eq(customerId), eq(approved));
    }

    @Test
    void invalidAmountIsRejectedBeforeAnyGatewayCall() {
        var checkout = new OrderCheckoutService(
                gateway, recorder);

        assertThatThrownBy(() ->
                checkout.authorize(
                        UUID.randomUUID(),
                        UUID.randomUUID(),
                        BigDecimal.ZERO, "VND"))
                .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(gateway, recorder);
    }
}
~~~

### 7.1. Why Is any() Acceptable in Stubbing Here?

In the happy-path test, `when(gateway.authorize(any(AuthorizationRequest.class)))` simply allows the SUT to proceed. **The strength of the test lies in `ArgumentCaptor` and per-field assertions**, not the broad matcher. Without the captor, the test could pass even when sending the wrong `currency`, wrong `amount`, or a freshly generated key per attempt.

When checking an immutable expected record with normalized `BigDecimal` scale, you can stub/verify `eq(expectedRequest)`; remember `BigDecimal.equals()` distinguishes scale: `new BigDecimal("10.0")` is not `equals` to `10.00`. When the contract cares only about numeric value, captor + `isEqualByComparingTo` expresses it more accurately; when the wire format demands fixed scale, assert the string/`amountMinor` in **adapter tests**.

### 7.2. Do Not Over-Verify Implementation Order Absent from the Contract

Do not add `InOrder(gateway, recorder)` merely because code currently calls the gateway and then writes to the DB. **In this example**, the relationship "record the result only after receiving a decision" is necessary; it is already verified because `recorder.record(..., decision)` receives the exact decision returned by the gateway, while failure tests ensure no fake state is persisted. If a protocol requires stricter sequencing, add a clearly named contract test rather than verifying every helper call.

### 7.3. Contract Errors Must Not Be Swallowed into Defaults

Dedicated test when the port throws an exception:

~~~java
@Test
void unknownGatewayOutcomeDoesNotReachRecorder() {
    var checkout = new OrderCheckoutService(
            gateway, recorder);
    UUID orderId = UUID.randomUUID();

    when(gateway.authorize(any(AuthorizationRequest.class)))
            .thenThrow(new GatewayUnavailableException(
                    "Timed out"));

    assertThatThrownBy(() ->
            checkout.authorize(orderId, UUID.randomUUID(),
                    new BigDecimal("125000"), "VND"))
            .isInstanceOf(GatewayUnavailableException.class);

    verifyNoInteractions(recorder);
}
~~~

The gateway call **did happen**; this assertion only forbids the recorder from creating a fake business outcome. That differs fundamentally from `verifyNoInteractions(gateway)` on the validation failure branch.

## 8. @ApplicationModuleTest: Mock the Outbound Port, Keep Data and Events Real

A module test must prove **the internal reaction of `orders` when the gateway returns contract-defined outcomes**. In `@ApplicationModuleTest(STANDALONE)`, mock `PaymentGateway`, while letting `OrderCheckoutService`, `AuthorizationRecorder`, the JPA repository, transaction manager, and `ApplicationEventPublisher` run for real.

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.PaymentAuthorized;
import com.example.shop.orders.internal.PaymentAttemptRepository;
import com.example.shop.orders.internal.PaymentStatus;
import com.example.shop.orders.internal.payment.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ApplicationModuleTest
class CheckoutPaymentGatewayModuleTests {

    @Autowired OrderCheckoutService checkout;
    @Autowired PaymentAttemptRepository attempts;

    // Replace only the external gateway boundary; never mock JPA/publisher.
    @MockitoBean PaymentGateway gateway;

    @Test
    void approvedGatewayResponseIsRecordedAndEventPublished(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        var amount = new BigDecimal("125000");

        when(gateway.authorize(any(AuthorizationRequest.class)))
                .thenReturn(
                        new AuthorizationDecision.Authorized(
                                "pay_auth_77"));

        PaymentStatus status = checkout.authorize(
                orderId, customerId, amount, "VND");

        assertThat(status).isEqualTo(PaymentStatus.AUTHORIZED);

        var captor = org.mockito.ArgumentCaptor.forClass(
                AuthorizationRequest.class);
        verify(gateway).authorize(captor.capture());

        assertThat(captor.getValue().orderId())
                .isEqualTo(orderId);
        assertThat(captor.getValue().amount())
                .isEqualByComparingTo(amount);
        assertThat(captor.getValue().currency())
                .isEqualTo("VND");
        assertThat(captor.getValue().idempotencyKey())
                .isEqualTo("auth:v1:" + orderId);

        // Real JPA: provider outcome persisted in a transaction.
        assertThat(attempts.findById(orderId))
                .get()
                .satisfies(record -> {
                    assertThat(record.getStatus())
                            .isEqualTo(PaymentStatus.AUTHORIZED);
                    assertThat(record.getAuthorizationId())
                            .isEqualTo("pay_auth_77");
                    assertThat(record.getIdempotencyKey())
                            .isEqualTo("auth:v1:" + orderId);
                    assertThat(record.getAmount())
                            .isEqualByComparingTo(amount);
                });

        // Event emitted by the real Spring publisher.
        assertThat(events.ofType(PaymentAuthorized.class)
                .matching(PaymentAuthorized::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.authorizationId())
                            .isEqualTo("pay_auth_77");
                    assertThat(event.idempotencyKey())
                            .isEqualTo("auth:v1:" + orderId);
                    assertThat(event.eventId()).isNotNull();
                });
    }
}
~~~

Prerequisites: JPA datasource, transaction manager, `payment_attempts` schema, Spring Modulith test starter, and Spring Framework 6.2+ for `@MockitoBean`. Older Boot projects may need the legacy annotation. Omit `@Transactional` on the test class if you want `AuthorizationRecorder` to commit its own transaction and read back after the method returns.

**Exact evidence gained:**

- The request passed across the port carries the exact business fields.
- The real recorder saved `AUTHORIZED`/authorization ID via JPA.
- `PaymentAuthorized` was emitted in the Spring context.

**Not yet proven:** that the provider received the HTTP request, the real response matches the schema, post-commit listeners finished, or external side effects are exactly-once.

### 8.1. DECLINED Branch: Business Outcome, Not an Exception

~~~java
@Test
void declinedDecisionPersistsDeclinedWithoutAuthorizedEvent(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();

    when(gateway.authorize(any(AuthorizationRequest.class)))
            .thenReturn(
                    new AuthorizationDecision.Declined(
                            "INSUFFICIENT_FUNDS"));

    PaymentStatus status = checkout.authorize(
            orderId, UUID.randomUUID(),
            new BigDecimal("50000"), "VND");

    assertThat(status).isEqualTo(PaymentStatus.DECLINED);
    assertThat(attempts.findById(orderId))
            .get()
            .satisfies(row -> {
                assertThat(row.getStatus())
                        .isEqualTo(PaymentStatus.DECLINED);
                assertThat(row.getDeclineCode())
                        .isEqualTo("INSUFFICIENT_FUNDS");
                assertThat(row.getAuthorizationId()).isNull();
            });
    assertThat(events.ofType(PaymentAuthorized.class)
            .matching(PaymentAuthorized::orderId, orderId))
            .isEmpty();
}
~~~

Place this in `CheckoutPaymentGatewayModuleTests`. It catches a dangerous bug: a provider **declines**, yet the system still emits an event claiming authorization succeeded. No application-wide `verifyNoMoreInteractions` is needed; DB state and **absence of the specific event** are the contract.

### 8.2. Timeout / Unknown Outcome: Never Persist a Fake "Declined"

~~~java
@Test
void temporaryGatewayErrorDoesNotStoreFinalDecision(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();

    when(gateway.authorize(any(AuthorizationRequest.class)))
            .thenThrow(new GatewayUnavailableException(
                    "Network timeout"));

    assertThatThrownBy(() ->
            checkout.authorize(
                    orderId, UUID.randomUUID(),
                    new BigDecimal("50000"), "VND"))
            .isInstanceOf(GatewayUnavailableException.class);

    assertThat(attempts.existsById(orderId)).isFalse();
    assertThat(events.ofType(PaymentAuthorized.class)
            .matching(PaymentAuthorized::orderId, orderId))
            .isEmpty();
}
~~~

**This is a design choice of the example use case:** gateway errors propagate outward without writing a final decision. A production workflow might persist `PENDING`/unknown outcome before calling the provider for durable retry/reconciliation; under that model, assertions must match the new contract rather than treating this test as a universal rule.

### 8.3. Invalid Input: Forbid Outbound Calls Entirely

~~~java
@Test
void invalidAmountNeverCallsGateway(
        PublishedEvents events) {
    UUID orderId = UUID.randomUUID();

    assertThatThrownBy(() ->
            checkout.authorize(
                    orderId, UUID.randomUUID(),
                    BigDecimal.ZERO, "VND"))
            .isInstanceOf(IllegalArgumentException.class);

    verifyNoInteractions(gateway);
    assertThat(attempts.existsById(orderId)).isFalse();
    assertThat(events.ofType(PaymentAuthorized.class)
            .matching(PaymentAuthorized::orderId, orderId))
            .isEmpty();
}
~~~

Here `verifyNoInteractions(gateway)` enforces the clause **never call the provider before validation passes**, not over-verification of an implementation detail. `@MockitoBean` mocks reset between test methods under Spring Test's default mechanism; still use unique UUIDs and isolate database/async state properly.

## 9. HTTP Adapter: Map the Real Contract, Keep JSON Out of Services

In production, `HttpPaymentGateway` implements the port using Spring `RestClient` (Spring Framework 6.1+). Within the adapter, **money conversion and HTTP error mapping are the adapter's responsibility**, not `OrderCheckoutService`'s.

File `orders/internal/payment/http/HttpPaymentGateway.java`:

~~~java
package com.example.shop.orders.internal.payment.http;

import com.example.shop.orders.internal.payment.*;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

import java.math.BigDecimal;
import java.util.Currency;

public final class HttpPaymentGateway
        implements PaymentGateway {

    private final RestClient http;

    public HttpPaymentGateway(RestClient http) {
        this.http = http;
    }

    @Override
    public AuthorizationDecision authorize(
            AuthorizationRequest request) {
        long minorUnits = toMinorUnits(
                request.amount(), request.currency());

        try {
            ProviderReply reply = http.post()
                    .uri("/v1/authorizations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("Idempotency-Key",
                            request.idempotencyKey())
                    .body(new ProviderRequest(
                            request.orderId().toString(),
                            minorUnits, request.currency()))
                    .retrieve()
                    .onStatus(
                            status -> status.value() == 429
                                    || status.is5xxServerError(),
                            (req, response) -> {
                                throw new GatewayUnavailableException(
                                        "Temporary HTTP status "
                                        + response.getStatusCode());
                            })
                    .onStatus(
                            HttpStatusCode::is4xxClientError,
                            (req, response) -> {
                                throw new GatewayContractException(
                                        "Provider rejected HTTP request: "
                                        + response.getStatusCode());
                            })
                    .body(ProviderReply.class);

            if (reply == null || reply.status() == null) {
                throw new GatewayContractException(
                        "Empty/malformed provider response");
            }

            return switch (reply.status()) {
                case "AUTHORIZED" ->
                        new AuthorizationDecision.Authorized(
                                required(reply.authorizationId(),
                                        "authorizationId"));
                case "DECLINED" ->
                        new AuthorizationDecision.Declined(
                                required(reply.declineCode(),
                                        "declineCode"));
                default -> throw new GatewayContractException(
                        "Unexpected status: " + reply.status());
            };
        } catch (ResourceAccessException ex) {
            // Timeout/network reset: provider outcome is uncertain.
            throw new GatewayUnavailableException(
                    "Provider I/O failed; outcome unknown", ex);
        } catch (RestClientException ex) {
            // Covers Spring client/deserialization failures
            // not already handled by custom onStatus handlers.
            throw new GatewayContractException(
                    "Provider response could not be processed", ex);
        }
    }

    static long toMinorUnits(
            BigDecimal amount, String currencyCode) {
        Currency currency = Currency.getInstance(currencyCode);
        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits < 0) {
            throw new IllegalArgumentException(
                    "Currency has no defined minor unit");
        }
        try {
            return amount.movePointRight(fractionDigits)
                    .longValueExact();
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "Amount precision/size not supported", ex);
        }
    }

    private static String required(
            String value, String name) {
        if (value == null || value.isBlank()) {
            throw new GatewayContractException(
                    "Missing provider field: " + name);
        }
        return value;
    }

    public record ProviderRequest(
            String orderReference,
            long amountMinor,
            String currency) {}

    public record ProviderReply(
            String status,
            String authorizationId,
            String declineCode) {}
}
~~~

In this example, `HttpPaymentGateway` receives a `RestClient` configured with base URL, connect/read timeouts, auth headers, and connection settings. The production bean can be declared via a dedicated `@Configuration`:

~~~java
@Configuration(proxyBeanMethods = false)
class PaymentAdapterConfiguration {

    @Bean
    PaymentGateway paymentGateway(
            RestClient.Builder builder,
            @Value("${payments.provider.base-url}") String baseUrl) {
        return new HttpPaymentGateway(
                builder.baseUrl(baseUrl).build());
    }
}
~~~

Place this configuration in `orders`'s internal package; add imports for Spring `@Bean`, `@Configuration`, `@Value`, `RestClient`, `PaymentGateway`, and `HttpPaymentGateway`. **Never hardcode production credentials or URLs in tests.** Real implementations must configure connect/read timeouts, authentication, TLS, and resilience; the snippet focuses on the request/response contract, so do not treat its defaults as optimal production configuration.

### 9.1. Status Classification Must Follow the Real Provider Contract

`onStatus` above:

- 429 and 5xx → `GatewayUnavailableException` so callers can decide on retry/reconciliation.
- Remaining 4xx → `GatewayContractException`: never masquerade as `DECLINED`.
- 200 `AUTHORIZED`/`DECLINED` → domain decision from response body.
- Missing body/unknown status → fail closed.

If the real provider uses `422` for business declines or `409` for existing idempotency state, the adapter must have explicit, tested mappings; **never copy this example's status table blindly to every provider**.

A `202 Accepted` status might mean `PENDING`, not authorized; the current adapter treats it as a contract mismatch if the body lacks `AUTHORIZED`/`DECLINED`. That fits the **chosen contract**. If a provider supports pending workflows, extend `AuthorizationDecision` and handle business consequences explicitly.

### 9.2. Money Conversion Without Floats

`toMinorUnits` converts `BigDecimal` to an **exact** integer without silent rounding. Examples:

~~~java
assertThat(HttpPaymentGateway.toMinorUnits(
        new BigDecimal("125000"), "VND"))
        .isEqualTo(125000L);

assertThat(HttpPaymentGateway.toMinorUnits(
        new BigDecimal("12.50"), "USD"))
        .isEqualTo(1250L);

assertThatThrownBy(() ->
        HttpPaymentGateway.toMinorUnits(
                new BigDecimal("125000.50"), "VND"))
        .isInstanceOf(IllegalArgumentException.class);
~~~

Place these tests in the **same package** `com.example.shop.orders.internal.payment.http` since the helper is package-private; or extract a `MoneySerializer` if shared across adapters. Unrepresentable fractions must be resolved by an **explicit validation/rounding policy**, never silently truncated.

## 10. Fake HTTP Servers Verify Byte-Level Contracts Better Than Port Mocks

`MockRestServiceServer` can bind to `RestClient.Builder` to intercept test requests and return simulated responses. Then the **real adapter** runs, including URI, headers, serialization, error mapping, and minor-unit conversion.

~~~java
package com.example.shop.orders.internal.payment.http;

import com.example.shop.orders.internal.payment.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class HttpPaymentGatewayWireContractTests {

    private MockRestServiceServer server;
    private HttpPaymentGateway gateway;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://payments.test");
        server = MockRestServiceServer.bindTo(builder).build();
        gateway = new HttpPaymentGateway(builder.build());
    }

    @Test
    void sendsContractFieldsAndMapsAuthorizedResponse() {
        UUID orderId = UUID.randomUUID();
        String key = "auth:v1:" + orderId;

        server.expect(requestTo(
                        "https://payments.test/v1/authorizations"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header("Idempotency-Key", key))
                .andExpect(content().contentType(
                        MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.orderReference")
                        .value(orderId.toString()))
                .andExpect(jsonPath("$.amountMinor")
                        .value(125000))
                .andExpect(jsonPath("$.currency")
                        .value("VND"))
                .andRespond(withSuccess(
                        """
                        {"status":"AUTHORIZED",
                         "authorizationId":"pay_auth_77"}
                        """,
                        MediaType.APPLICATION_JSON));

        var result = gateway.authorize(
                new AuthorizationRequest(
                        orderId, new BigDecimal("125000"),
                        "VND", key));

        assertThat(result).isEqualTo(
                new AuthorizationDecision.Authorized(
                        "pay_auth_77"));
        server.verify();
    }

    @Test
    void mapsBusinessDeclineWithoutPretendingNetworkFailed() {
        UUID orderId = UUID.randomUUID();
        String key = "auth:v1:" + orderId;

        server.expect(requestTo(
                        "https://payments.test/v1/authorizations"))
                .andRespond(withSuccess(
                        """
                        {"status":"DECLINED",
                         "declineCode":"INSUFFICIENT_FUNDS"}
                        """,
                        MediaType.APPLICATION_JSON));

        var result = gateway.authorize(
                new AuthorizationRequest(
                        orderId, new BigDecimal("125000"),
                        "VND", key));

        assertThat(result).isEqualTo(
                new AuthorizationDecision.Declined(
                        "INSUFFICIENT_FUNDS"));
        server.verify();
    }
}
~~~

These two tests **make no network connection** to `payments.test`; requests are intercepted by `MockRestServiceServer`. `requestTo`/header/`jsonPath` assertions prove the adapter builds the right request under the fixture, yet **do not** prove the real provider accepts those fields. When JSON bodies must be checked *not to leak PII fields*, add assertions ensuring only permitted keys appear or run schema validation.

### 10.1. Testing 503 → Retryable, Never Converted to Decline

Add to the same class:

~~~java
@Test
void http503MapsToGatewayUnavailable() {
    UUID orderId = UUID.randomUUID();

    server.expect(requestTo(
                    "https://payments.test/v1/authorizations"))
            .andRespond(withStatus(
                    HttpStatus.SERVICE_UNAVAILABLE));

    assertThatThrownBy(() -> gateway.authorize(
            new AuthorizationRequest(
                    orderId, new BigDecimal("125000"),
                    "VND", "auth:v1:" + orderId)))
            .isInstanceOf(GatewayUnavailableException.class);
    server.verify();
}
~~~

### 10.2. Testing 401 → Contract/Config Error, Not Auto-Decline

~~~java
@Test
void http401DoesNotBecomeBusinessDecline() {
    UUID orderId = UUID.randomUUID();

    server.expect(requestTo(
                    "https://payments.test/v1/authorizations"))
            .andRespond(withStatus(HttpStatus.UNAUTHORIZED));

    assertThatThrownBy(() -> gateway.authorize(
            new AuthorizationRequest(
                    orderId, new BigDecimal("125000"),
                    "VND", "auth:v1:" + orderId)))
            .isInstanceOf(GatewayContractException.class);
    server.verify();
}
~~~

### 10.3. Testing Missing-Field Response → Fail Closed

~~~java
@Test
void missingAuthorizationIdIsContractViolation() {
    UUID orderId = UUID.randomUUID();

    server.expect(requestTo(
                    "https://payments.test/v1/authorizations"))
            .andRespond(withSuccess(
                    """
                    {"status":"AUTHORIZED"}
                    """,
                    MediaType.APPLICATION_JSON));

    assertThatThrownBy(() -> gateway.authorize(
            new AuthorizationRequest(
                    orderId, new BigDecimal("125000"),
                    "VND", "auth:v1:" + orderId)))
            .isInstanceOf(GatewayContractException.class)
            .hasMessageContaining("authorizationId");
    server.verify();
}
~~~

Depending on the provider, add tests for 429, 409/idempotency conflicts, `PENDING` responses, empty bodies, invalid JSON, and network timeouts per the real contract. **Do not stub 200 for every case:** outcome/error classification is the boundary most prone to regression.

## 11. Self-Authored HTTP Fixtures Do Not Prove Provider Conformance

Easy to conflate:

~~~text
Unit test:         CheckoutService ──> Mockito PaymentGateway
Adapter test:      HttpPaymentGateway ──> MockRestServiceServer
Provider contract: HttpPaymentGateway ──> API specification / sandbox
Reliability test:  Retry, crash, reconcile ──> durable outcomes
~~~

`MockRestServiceServer` only replays **responses configured by your team**. If the provider renames JSON field `authorizationId` to `authorization_id` and fixtures are not updated, adapter tests stay green while production deserialization fails.

Therefore, before claiming "contract verified with the provider," you need an **independent contract source**:

| Source | Objective | Maintenance |
| --- | --- | --- |
| Provider-published OpenAPI/schema | Field names, required/optional, statuses, and errors. | Pin versions, diff on upgrades; validate request/response fixtures. |
| Provider sandbox | Real provider receives adapter calls and responds. | Smoke test with test credentials, avoid real data; isolate quotas/rate limits. |
| Consumer-driven contract with provider verification | Provider verifies the expectations consumers rely on. | Run provider verification when deploying new versions. |
| Sanitized interaction samples | Catch real payloads diverging from fixtures. | Scrub secrets/PII; update samples with review. |
| Error catalog and rate-limit docs | Map 400/409/422/429/5xx accurately. | Track semantic changes, not just HTTP status numbers. |

**The Java port contract** and **the HTTP provider contract** are two distinct contracts. The adapter translates between them. `@MockitoBean PaymentGateway` protects consumer logic; the fake HTTP server protects the adapter; verification against an independent provider source catches drift.

### 11.1. When the Provider Adds a New Status

For example, a new response:

~~~json
{"status":"PENDING","reference":"async_922"}
~~~

The current adapter throws `GatewayContractException` — i.e., **fails closed**. That is safe for a contract supporting only `AUTHORIZED`/`DECLINED`; once the team agrees to support `PENDING`, update synchronously:

1. Java contract `AuthorizationDecision` adds `Pending` or an appropriate domain state.
2. Adapter accepts `PENDING` and validates `reference`.
3. Use case/recorder avoids marking `AUTHORIZED` prematurely.
4. Add polling/callback or dedicated reconciliation tests.
5. Extend DB/event contracts and migrations before deployment if required.

Never "quick-fix" the adapter with `default -> new Authorized(...)` just to turn tests green.

## 12. Retries: Mockito Must Check Key Stability, Not Only Call Counts

**Ideal contract:** One logical attempt has one immutable idempotency key. If a client/worker retries after a timeout, it must keep the same key and equivalent payload unless the protocol specifies otherwise.

### 12.1. Testing Two Calls When the Caller Explicitly Retries

In unit tests, consecutive stubbing **does not create a retry by itself**. To illustrate, the test explicitly invokes the use case twice with the same `orderId`:

~~~java
@Test
void explicitRetryReusesTheSameIdempotencyKey() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    BigDecimal amount = new BigDecimal("125000");

    when(gateway.authorize(any(AuthorizationRequest.class)))
            .thenThrow(new GatewayUnavailableException(
                    "First attempt timed out"))
            .thenReturn(
                    new AuthorizationDecision.Authorized(
                            "pay_auth_77"));

    when(recorder.record(
            any(AuthorizationRequest.class), eq(customerId),
            any(AuthorizationDecision.class)))
            .thenReturn(PaymentStatus.AUTHORIZED);

    var checkout = new OrderCheckoutService(
            gateway, recorder);

    assertThatThrownBy(() ->
            checkout.authorize(orderId, customerId, amount, "VND"))
            .isInstanceOf(GatewayUnavailableException.class);

    assertThat(checkout.authorize(
            orderId, customerId, amount, "VND"))
            .isEqualTo(PaymentStatus.AUTHORIZED);

    var captor = ArgumentCaptor.forClass(
            AuthorizationRequest.class);
    verify(gateway, times(2)).authorize(captor.capture());

    var calls = captor.getAllValues();
    assertThat(calls).hasSize(2);
    assertThat(calls.get(0).idempotencyKey())
            .isEqualTo("auth:v1:" + orderId);
    assertThat(calls.get(1).idempotencyKey())
            .isEqualTo(calls.get(0).idempotencyKey());
    assertThat(calls.get(1).amount())
            .isEqualByComparingTo(calls.get(0).amount());
    assertThat(calls.get(1).currency())
            .isEqualTo(calls.get(0).currency());
}
~~~

Place this test in `OrderCheckoutGatewayContractTests` from Section 7. **Exact claim:** when a caller **explicitly** retries the same logical order, the service produces the same key/payload. It **does not prove** the real provider deduplicates, that Spring Retry is configured, or that databases/events stay duplicate-free after recovery.

### 12.2. Intentional Bug to Catch: Generating Random Idempotency Keys

~~~java
// WRONG if each retry belongs to the same logical authorization attempt.
String key = UUID.randomUUID().toString();
~~~

A test checking only `verify(gateway, times(2))` misses this bug. Only a test **capturing both invocations** and comparing keys/payloads catches it.

### 12.3. Never Reuse the Same Key with Changed Payloads

Suppose the customer modifies the cart after a timeout:

~~~text
Attempt 1: key=auth:v1:ORDER-1, amountMinor=125000
Attempt 2: key=auth:v1:ORDER-1, amountMinor=130000
~~~

This can cause an **idempotency conflict**; if the provider cached the original request by key, the returned result may match **125000**, not **130000**. Section 5's `OrderCheckoutService` does not yet lock the invariant "same order ID must keep the same amount/currency" prior to calling the gateway, so it is **insufficient for production retries**.

A complete design needs:

- Persisting the logical attempt and request hash/amount/currency before calling the provider.
- Rejecting mutated payloads attempting to reuse the same key.
- Or generating a **durably managed new attempt ID** with a new key when business allows trying a distinct transaction.
- Verifying provider policy for HTTP 409, key TTLs, and replays.

Tests should verify **mismatched payloads do not issue new outbound requests under the same key**. Without a state store, standalone unit mocks cannot prove invariants across process restarts.

## 13. Partial Failure: Provider Succeeds Yet Local Transaction Fails

In this example, the network call happens **before** the recorder transaction:

~~~mermaid
sequenceDiagram
    participant Checkout as OrderCheckoutService
    participant Provider as External Payment
    participant Recorder as AuthorizationRecorder
    participant DB as PaymentAttempt DB
    Checkout->>Provider: authorize(key K)
    Provider-->>Checkout: AUTHORIZED auth_77
    Checkout->>Recorder: record(AUTHORIZED)
    Recorder->>DB: save row
    alt Commit succeeds
        DB-->>Checkout: Committed
    else DB failure / crash
        DB-->>Checkout: Rolled back / unknown
        Note over Provider,DB: Provider auth_77 may still exist
    end
~~~

**No database transaction can roll back an authorization that already succeeded at the provider.** Likewise, if the adapter throws `GatewayUnavailableException` on timeout, the provider may still have processed the request.

### 13.1. A Unit Test Recording the Failure Window Without Faking Outcomes

~~~java
@Test
void recorderFailureIsNotMistakenForGatewayDecline() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    var approved =
            new AuthorizationDecision.Authorized("pay_auth_77");

    when(gateway.authorize(any(AuthorizationRequest.class)))
            .thenReturn(approved);
    when(recorder.record(
            any(AuthorizationRequest.class),
            eq(customerId), eq(approved)))
            .thenThrow(new IllegalStateException(
                    "Simulated database failure"));

    var checkout = new OrderCheckoutService(
            gateway, recorder);

    assertThatThrownBy(() ->
            checkout.authorize(
                    orderId, customerId,
                    new BigDecimal("125000"), "VND"))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("database");

    verify(gateway).authorize(
            any(AuthorizationRequest.class));
}
~~~

The conclusion is solely that **the service does not swallow recorder errors to pretend `DECLINED`**. Because the recorder is mocked, the test does not prove JPA rollback. Conversely, the provider returned `Authorized` in the test, so you must not conclude "no authorization exists."

### 13.2. Production Direction Needs Stronger Durable Contracts

Depending on business needs, a more reliable workflow may:

1. Persist a `PENDING` attempt with `idempotencyKey` and **request fingerprint** in an initial transaction.
2. Commit the attempt, then call the gateway via a recoverable worker/command.
3. Persist the outcome with unique constraints and optimistic locking/compare-and-set.
4. On timeout: query provider status by key/reference or retry **the same key** if the provider guarantees idempotency.
5. When the provider authorized yet local DB failed: retry outcome persistence/reconcile rather than treating payment as declined.
6. When emitting events: maintain stable event identity/logical transitions, or use durable event publication/outbox and consumer idempotency as required.

In that architecture, unit/module tests must verify `PENDING → AUTHORIZED/DECLINED`, retry/recovery, and **never producing two final outcomes** for the same key. Section 8's tests illustrate the *simple synchronous path* and should not be reused as-is to claim crash-safe payment workflows.

### 13.3. Exactly-Once Has at Least Three Meanings

| Statement | Verification method |
| --- | --- |
| A command calls `PaymentGateway.authorize` once in a unit test. | `verify(gateway, times(1))`. |
| The provider receives multiple attempts with the same key yet creates one authorization. | Provider sandbox/contract and reconciliation/integration tests. |
| Internal DB/events/consumers reflect one logical payment transition despite retries. | Unique constraints, idempotency markers, state machines, and crash/replay tests. |

Never use the first statement to infer the second or third.

## 14. Timeout/Retry Policies: Do Not Let Mocks Decide Production Behavior

A mock:

~~~java
when(gateway.authorize(any()))
        .thenThrow(new GatewayUnavailableException("timeout"))
        .thenReturn(new AuthorizationDecision.Authorized("auth-77"));
~~~

does not mean Spring Retry or Resilience4j **actually retried**. It merely queues results for two invocations *if they occur*. If code never retries, the test never reaches the second stub; when `@Retryable` is added, calls through the Spring proxy or `RetryTemplate` must be tested directly.

### 14.1. Decisions That Must Be Written Into the Contract

| Condition | Policy question |
| --- | --- |
| HTTP 429 | Is `Retry-After` honored? How are rate limits respected? |
| HTTP 503 | Max attempts, exponential backoff, jitter, deadline, and circuit breaker? |
| Timeout | Can the provider look up outcomes by idempotency key/reference? |
| 401/403 | Never retry endlessly; credential/configuration failure? |
| 400/422 | Input validation or business decline per provider spec? |
| 409 | Key reused with different payload or authorization already exists? |
| Returns `PENDING` | Which callback/polling resolves the final outcome? |
| Process restart | Are attempt/key/status stored durably for resumption? |

**Never automatically retry every `RuntimeException`**: validation errors, contract violations, or authorization declines cannot be cured by retrying; conversely, timeouts may require reconciliation instead of blind resends.

### 14.2. Testing Backoff Without Real Sleeps

If your application implements a backoff retry policy, decouple `RetryPolicy`, clock/scheduler, or use the resilience library's test harness to control attempts. Unit tests verify **attempt classification and key reuse**; integration tests verify timeout/budget/cancellation and state recovery. Avoid long `Thread.sleep` calls in CI just to prove a few lines of retry logic.

## 15. Sync vs. Async Gateways and Post-Assertion Side Effects

The port in our example is synchronous:

~~~java
AuthorizationDecision authorize(AuthorizationRequest request);
~~~

If your real design uses `CompletableFuture<AuthorizationDecision>`, reactive `Mono`, or callbacks, **when a result arrives no longer equals when the method returns**. Mockito tests must simulate future completion/error/cancellation per contract:

~~~java
CompletableFuture<AuthorizationDecision> future =
        new CompletableFuture<>();
when(asyncGateway.authorize(any())).thenReturn(future);

// Trigger command, assert no final outcome exists yet.
future.complete(new AuthorizationDecision.Authorized("auth-77"));
// Await observable module state; avoid arbitrary sleeps.
~~~

This is a **design snippet for a different `AsyncPaymentGateway`**, not compilable verbatim against Section 4's synchronous interface. With async gateways, also verify duplicate completions, error channels, executor transaction propagation, and shutdown/cancellation.

### 15.1. Never Use verify(timeout) as Proof Against Late Duplicates

`verify(gateway, timeout(2_000).times(1)).authorize(...)` can pass as soon as the first invocation arrives, while a second call arrives afterward. When duplicate requests/side effects are forbidden, verify by business key/idempotency within a controlled time/lifecycle window rather than relying on a timeout matcher.

### 15.2. Event Publication and Transactions Are Another Boundary

`AuthorizationRecorder` publishes `PaymentAuthorized` **inside the transaction** saving the row. `PublishedEvents` can observe the published event, yet **does not guarantee `AFTER_COMMIT` listeners ran**. If the transaction ultimately rolls back on flush/commit failure, `publishEvent` may still have executed.

When Spring Modulith listeners are the target:

- Test the receiver with real `@ApplicationModuleListener`, datasource, and committing transactions.
- Await state/side effects via `Scenario` or Awaitility instead of mocking the publisher.
- Use Event Publication Registry integration tests when per-target incomplete/completed/recovery tracking is needed.
- Never treat a mocked gateway `Authorized` as proof the provider created a real external authorization.

## 16. Choose Test Doubles by Boundary, Not Convenience

| Component | `orders` module test | HTTP adapter test | Provider test |
| --- | --- | --- | --- |
| `OrderCheckoutService` | **Real** | No bootstrap needed | Depends on end-to-end scope |
| `AuthorizationRecorder` | **Real**, to test transactions | Not needed | May be real in integration scenarios |
| `PaymentAttemptRepository` | **Real**, JPA/database | Not needed | Real when verifying recovery |
| `ApplicationEventPublisher` | **Real**, `PublishedEvents` | Not needed | Real when event delivery is tested |
| `PaymentGateway` port | **`@MockitoBean`** | **Real** implementation | Real implementation |
| External HTTP server | Never called | **`MockRestServiceServer`** | Provider sandbox/test server |

**When is `@MockitoSpyBean PaymentGateway` dangerous?** If the real bean is `HttpPaymentGateway`, a spy normally runs real methods when unstubbed; `when(spy.authorize(request))` can even fire a real HTTP request **during setup**. Never spy directly on an outbound gateway capable of real authorizations/charges. Use port mocks in module tests and fake servers in adapter tests.

### 16.1. STANDALONE or DIRECT_DEPENDENCIES?

In our example, the gateway port and adapter both live inside **`orders`**, so `@MockitoBean PaymentGateway` replaces the bean at the I/O boundary even in `STANDALONE` mode. `DIRECT_DEPENDENCIES` is unnecessary to "verify real HTTP"; adapter tests running `RestClient` against a fake server cover that.

If payment integration lives in a separate application module, expose `payments :: api` and have `orders` depend on that interface. When testing `orders` in isolation, mock the public API; when testing real wiring between both modules, use `DIRECT_DEPENDENCIES`/integration tests **without overriding the interface under verification**.

### 16.2. When Is a Stateful Fake Gateway Appropriate?

An in-memory fake maintaining `idempotencyKey → decision` and returning the same response for duplicate keys is useful for multi-step workflow tests, yet **does not prove the HTTP provider is idempotent**. Use stateful fakes only to model provider behavior backed by **confirmed contract sources**, never treating team-invented behavior as truth about the provider.

## 17. Spring Modulith Boundaries and Architecture Quality Gates

With port/adapter inside `orders`, `orders.internal.payment.http.HttpPaymentGateway` may use its own module's internal port. However, a `shipping` module must not import `orders.internal.payment.PaymentAttemptRepository` or `HttpPaymentGateway`. To react when payment is authorized, it should consume only a **public event** such as `orders :: events`.

File `shipping/package-info.java` can define:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events")
package com.example.shop.shipping;
~~~

And the architecture test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` catches dependency graph cycles, access to non-public/non-named-interface packages, and `allowedDependencies` violations under Spring Modulith's model. It **cannot check** whether JSON sent to the provider carries the right `amountMinor` or `Idempotency-Key` header. That is the job of contract/wire tests.

### 17.1. If PaymentGateway Is Extracted Into an Integration Module

A variant:

~~~text
payments
└── api
    ├── PaymentAuthorizationGateway.java
    └── package-info.java  → @NamedInterface("api")

orders
└── package-info.java → allowedDependencies = "payments :: api"
~~~

Here **the port is owned by the `payments` module** (unlike our sample code where `orders` owns it); all `orders` code must import that exposed API. Do not copy both architectures into the same system and end up with two colliding `PaymentGateway` beans. Pick one ownership model and test its matching boundary.

## 18. CI Quality Gates Aligned with Contract Change Risk

| Gate | Core assertion | When to run |
| --- | --- | --- |
| **Port contract unit** | Amount/currency/orderId/idempotency key via captor; invalid inputs never call gateway. | Every pull request. |
| **Outcome matrix** | `AUTHORIZED`, `DECLINED`, and unknown failures produce right state/event or exception. | Every pull request. |
| **Modulith module test** | Gateway mocked, yet DB transactions and `PublishedEvents` real. | Every pull request if test infra is fast enough. |
| **HTTP adapter test** | Method, URL, headers, `amountMinor`, response schema, and 401/429/503 mappings. | Every adapter change; ideally every PR. |
| **Provider contract verification** | Versioned schema, provider sandbox/consumer contracts valid. | On API/provider version bumps, and scheduled to catch drift. |
| **Idempotency/recovery** | Same key across attempts, request fingerprint, no duplicate final transitions/events. | Integration stage for retry/persistence changes. |
| **Failure windows** | Provider authorized yet DB fails; unknown timeouts; process recovery. | Resilience/integration stage. |
| **Database constraints** | Unique `orderId`/key, rollback/commit, and accurate migrations. | Production-like JPA/DB integration. |
| **Event publication/receiver** | `AFTER_COMMIT`, registry incomplete/completed, consumer idempotency. | Event/integration stage. |
| **Architecture** | `ApplicationModules.verify()`. | Every PR. |
| **Security/privacy** | No out-of-contract PII sent; never log credentials, keys, or sensitive payloads. | Static checks, adapter/observability tests. |

Not every PR needs to hit rate-limited sandboxes, yet **wire tests with fake servers should run fast and often**. Sandbox/provider-contract stages must pin API versions, keep secrets in CI secret stores, and never use real data or real payments.

### 18.1. What Must Turn CI Red?

A PR should be blocked if it:

- Changes `Idempotency-Key` to a fresh UUID on every retry.
- Converts `125000 VND` to `12500000` minor units by multiplying by 100 incorrectly.
- Turns `DECLINED` or 401 into `AUTHORIZED`.
- Drops `authorizationId` from the success event or emits `PaymentAuthorized` on decline.
- Still calls the provider when `amount=0`.
- Renames JSON fields or routes without updating adapter tests against the provider contract.
- Drops unique constraints or lets retries produce two final outcomes.
- Lets another module import `orders.internal.payment` instead of public events/APIs.

Valid refactorings — renaming internal helpers, reordering validation without changing observable contracts, or swapping HTTP client libraries while preserving the wire contract — **must not** break unit/module tests. That is why we assert **contract clauses** rather than verifying every internal method.

## 19. Anti-Patterns to Recognize

### 19.1. Stubbing Success for Every Request Without Asserting Arguments

~~~java
when(gateway.authorize(any())).thenReturn(
        new AuthorizationDecision.Authorized("auth-1"));
checkout.authorize(orderId, customerId, amount, currency);
verify(gateway).authorize(any());
~~~

Fails to catch wrong amount, currency, or key. Use a typed captor and verify every business field.

### 19.2. Simulating Business Declines with Generic Exceptions

~~~java
when(gateway.authorize(any()))
        .thenThrow(new RuntimeException("DECLINED"));
~~~

Mismatches the contract when the provider returns `200 DECLINED`. Use `Declined`; reserve typed exceptions for network/contract errors.

### 19.3. Catching Every Exception and Treating It as Customer Declined

~~~java
try {
    return gateway.authorize(request);
} catch (RuntimeException ex) {
    return new AuthorizationDecision.Declined("FAILED");
}
~~~

A timeout with unknown outcome may already have authorized. Never persist a false decline; use a retry/reconciliation policy.

### 19.4. Omitting the Idempotency Header in HTTP Tests

Java port mock tests still pass because they never execute the adapter. Wire tests must assert the real `Idempotency-Key` header and its stability across attempts.

### 19.5. Converting Money via double or Multiplying Everything by 100

`BigDecimal.doubleValue()` or `amount * 100` corrupts precision/minor units. Test VND, USD, invalid fractional inputs, and overflow.

### 19.6. Mocking Repositories in Module Tests Claiming Persistence Evidence

`verify(repository.save(...))` yields zero transaction/DB evidence. Keep the recorder/repository real and mock only the gateway I/O boundary.

### 19.7. Spying on an Outbound Gateway with Real HTTP Side Effects

`when(spy.authorize(...))` can hit the provider before the SUT. Never use spies as a "more real mock" for payments.

### 19.8. Treating Self-Made Assumptions as the Provider Contract

Fake servers returning self-authored JSON stay green even after the provider changes schemas. Pin specifications and run sandbox/CDC verification as needed.

### 19.9. Retrying Every 4xx or Generating a New Key per Attempt

401 may be a credential bug; 409 may be an idempotency conflict; changing keys on timeouts risks double authorizations. Follow the error catalog and key policy.

### 19.10. Treating an Emitted Event as Proof the Provider Settled Funds

`PaymentAuthorized` is an **internal event recording the outcome reported by the adapter**, not proof of settlement or capture. Even less does `PublishedEvents` prove a real external charge happened.

## 20. Verification Exercise: Catching Contract Bugs Through Tests

A team newly integrates a `v2` provider with these requirements:

~~~text
POST /v2/authorizations
Header: Idempotency-Key = "auth:" + stable attemptId
Body: {orderReference, amountMinor, currency}

200 {status: AUTHORIZED, authorizationId}
200 {status: DECLINED, declineCode}
202 {status: PENDING, providerReference}
429/5xx: transient; 401/403: credential/config
409: idempotency-key conflict or replay, look up via providerReference
~~~

One existing test is simply:

~~~java
when(gateway.authorize(any()))
        .thenReturn(new AuthorizationDecision.Authorized("x"));
checkout.authorize(orderId, customerId, amount, currency);
verify(gateway).authorize(any());
~~~

### Questions

1. Which assertions is this test missing to protect the request contract?
2. Does `Idempotency-Key` belong in the request header or body? Which test layer proves it actually appears on HTTP?
3. For an amount of `12.50 USD`, what must `amountMinor` be under the assumed contract?
4. On `200 DECLINED`, should `GatewayUnavailableException` be thrown?
5. If `202 PENDING` appears for the first time, should the adapter treat it as `AUTHORIZED` to avoid crashing?
6. If the provider returns 503, what should be verified at the module level and what at the adapter level?
7. If a request times out yet the provider authorized it, why is retrying with a new key dangerous?
8. If `PaymentGateway` is mocked in `@ApplicationModuleTest`, does that test prove HTTP serialization is right?
9. The provider renames `authorizationId` to `authorization_id`; which test catches it if fixtures have not been updated?
10. If the recorder DB fails after the provider authorized, does `@Transactional` roll back the provider's authorization?
11. Should you count `times(1)` on the gateway mock and claim an exactly-once business effect?
12. If `shipping` directly uses `orders.internal.payment.PaymentAttemptRepository`, which gate must catch the error?

### Suggested Answers

1. Capture `AuthorizationRequest` and assert `orderId`, amount, currency, and key; invalid inputs must include `verifyNoInteractions(gateway)`.
2. HTTP header; use adapter tests with `MockRestServiceServer`/fake server, plus verification against an independent provider contract source.
3. `1250` minor units, computed exactly without `double`.
4. No. `DECLINED` is a business outcome; persist the decline status and emit no authorized event.
5. No. Either support `Pending` with a confirmation workflow or fail closed until support is approved.
6. Adapter: 503 → `GatewayUnavailableException`. Module: store no fake final outcome; let retry/reconciliation policies handle unknown state.
7. A new key can cause the provider to treat it as a brand-new transaction and create a duplicate authorization.
8. No. Mocking the port only proves the Java request and reaction; wire tests check serialization, URLs, and headers.
9. Provider sandbox/CDC or contract/schema validation against an independent specification; stale self-authored fake fixtures cannot detect drift.
10. No. DB transactions roll back only local state; the provider is an external system needing idempotency, reconciliation, or compensation.
11. No. Invocation counts in one JVM prove neither external deduplication nor durable exactly-once behavior.
12. `ApplicationModules.of(...).verify()` catches access to unexposed packages/module APIs or dependency violations.

## 21. Checklist Before Merging Gateway Contract Tests

- [ ] `PaymentGateway` port clearly defines requests, `Authorized`, `Declined`, and typed integration errors.
- [ ] Inputs include `orderId`, exact amount, currency, and stable idempotency key; no out-of-contract PII sent.
- [ ] Success tests use a typed `ArgumentCaptor` or exact expected request; never stop at `verify(any())`.
- [ ] Invalid-input tests **never call** the gateway and create no local final outcomes.
- [ ] `DECLINED` tests persist the exact reason and emit no `PaymentAuthorized`.
- [ ] Gateway timeout/unknown-outcome tests never turn failures into fake business declines or authorizations.
- [ ] Retry tests compare keys/payloads across **multiple invocations**, not merely counting `times(2)`.
- [ ] Prevent changing amount/currency under the same key, or explicitly note that gap as unimplemented.
- [ ] Module tests keep `AuthorizationRecorder`, JPA repository, transactions, and Spring publisher real.
- [ ] HTTP adapter tests keep `HttpPaymentGateway` real, mocking the **server** rather than the port.
- [ ] Assert URL, HTTP method, `Idempotency-Key`, content type, and exact JSON fields.
- [ ] Test minor-unit money conversions for supported currencies, invalid fractional inputs, and overflow.
- [ ] Test `AUTHORIZED`, `DECLINED`, missing fields/unknown statuses, 401/409, and 429/5xx per provider spec.
- [ ] Never treat self-authored fake-server fixtures as proof of production provider compatibility.
- [ ] Have schema/sandbox or consumer-driven provider verification when risk or change frequency demands it.
- [ ] Connect/read timeouts, auth, TLS, rate limits, and `Retry-After` are designed/tested at the adapter or resilience layer.
- [ ] Have a durable `PENDING`/reconciliation policy if side effects must survive crashes.
- [ ] DB unique keys, transaction rollbacks, and event idempotency have integration tests when retries matter.
- [ ] `PaymentAuthorized` events are never confused with external charges/settlements or listener completion.
- [ ] Never use `@MockitoSpyBean` in ways that accidentally invoke HTTP gateways.
- [ ] `ApplicationModules.verify()` and CI contract/migration/integration gates run within scope.

**Conclusion:** Mocking an external gateway "by contract" is not merely writing `when(...).thenReturn(...)` so a service runs. A test earns its keep when it constrains **outbound data, outcome semantics, error classification, and forbidden-side-effect behavior**. In Spring Modulith, `@MockitoBean PaymentGateway` isolates I/O while still letting you verify real services, transactions, repositories, and `PublishedEvents`; HTTP adapter tests verify requests/responses at the wire boundary; and provider contract plus retry/reconciliation integration tests guard what mocks cannot prove. Separating these evidence layers makes tests less brittle and avoids a false sense of safety, especially around idempotency and failure windows in payment workflows.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and `PublishedEvents`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): module APIs/named interfaces, `allowedDependencies`, and `verify()`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication, listener transactions, and the registry.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, requests/responses, and error handling.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html): fake HTTP server for synchronous REST clients.
- [Spring Framework — MockitoBean/MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean overrides in Spring Test.
- [Mockito — API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/Mockito.html): captors, typed matchers, `verify`, and interaction verification.
- [Java SE — Currency](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Currency.html): ISO 4217 and default fraction digits.

> Application note: examples illustrate Spring Framework 6.2+, Spring Modulith, Spring Data JPA, Mockito, JUnit 5, and Java 17+; `RestClient` was introduced in Spring Framework 6.1. Schemas, datasources, JSON converters, timeouts, authentication, and bean registrations must be completed per project. HTTP status semantics and minor units **must be checked against your real provider**, not treating the assumed contract table as a universal standard. The illustrative workflow does not yet implement full durable retry/idempotent finalization. Per STEP_4, this document was newly authored and has not yet undergone Gradle execution or specialist Content QA.
