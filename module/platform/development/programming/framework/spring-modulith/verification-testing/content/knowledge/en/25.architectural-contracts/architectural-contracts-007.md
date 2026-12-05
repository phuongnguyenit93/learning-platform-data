# Error and Retryability Contracts

## 1. A Timeout Does Not Prove a Transaction Failed

Suppose the `orders` module calls the `billing` module's API to authorize a payment. The payment gateway receives the request and processes it successfully, yet the response is lost in transit. `orders` hits a timeout and resends the command with a new payment ID. The result can be **two payment charges**, even though the goal was merely recovering from a network glitch.

The problem is not just the timeout. It is the lack of an **error and retryability contract** between the two application modules:

- **What results/errors does the provider return**, and what specific meaning does each carry?
- **When may the caller retry**, with the same identifier or a new one?
- **When it is unknown whether the side effect happened**, how does the system look up/reconcile it?
- **If an operation is invoked again**, does it create two side effects?
- Where can transactions and event publications cause retries or duplicates?
- Which tests prove this contract holds across refactors?

In the **Architectural contracts** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, we protect architectural boundaries with `ApplicationModules` and dependency rules, module behavior with `@ApplicationModuleTest`, and data/events/integration with dedicated tests, assembling them into a CI quality gate.

**Principle:** a **recoverable error** does not mean **retrying immediately is safe**. Retries must be governed by error semantics, evidence of side effects, idempotency, and attempt limits.

## 2. Classifying Errors Along Three Axes

Do not settle for a naive `success/error` split. A good contract needs three independent dimensions:

1. **Business vs. technical:** did the provider deliberately decline for business reasons, or did infrastructure fail?
2. **Permanent vs. transient:** will the same input keep failing, or can the environment recover?
3. **Known vs. unknown outcome:** are we certain no operation occurred, certain of an outcome, or unsure whether the remote system executed it?

| Scenario | Category | Side Effect | Appropriate Retry |
| --- | --- | --- | --- |
| Quantity equals `0` | Invalid input | Provider never called | Do not retry same input |
| Card declined with reason | Business decline | Known outcome | Do not retry endlessly |
| Connection refused **before sending request**, with proof | Transient failure | Guaranteed unsent per contract | Bounded retry allowed |
| Timeout **after request was sent** | Indeterminate result | May have executed | Reconcile before retrying |
| Old key reused with different amount | Idempotency conflict | Must not execute a different command under same key | Stop, fix workflow |
| DB deadlock, transaction rolled back | Transient concurrency | Unit of work rolled back | Can retry **whole transaction** if all side effects are safe |
| Consumer does not support event version | Permanent contract error | Not properly processed | DLQ/alert/migration, no hot retry |
| Kafka producer loses acknowledgement | Outcome may be unknown | Broker may have received it | Delivery/recovery by event identity |

**Do not guess from exception names.** An `IOException` can happen before bytes are written or after the server finishes processing. An HTTP `504` does not prove payment failed. Providers/adapters must expose only the **semantics** they actually know.

## 3. Essential Concepts in a Retry Contract

| Concept | Meaning |
| --- | --- |
| **Retryable** | Permitted to retry within defined conditions, duration, and attempt budget |
| **Non-retryable** | Resending the exact request is pointless or dangerous |
| **Outcome unknown** | Indeterminate whether the remote side created a side effect |
| **Idempotency key** | Stable key tied to one logical operation across attempts |
| **Request fingerprint** | Mechanism to detect same key with differing amount/currency/payload |
| **Business idempotency** | Never duplicating business effects even when the same request arrives multiple times |
| **Reconciliation** | Querying actual operation state via `paymentId`/idempotency key |
| **Retry budget** | Number of attempts, total duration, and load allowed for recovery |
| **Backoff/jitter** | Spacing out attempts and preventing synchronized client retry storms |
| **Deadline** | Overall cutoff for the entire operation, not just one request's timeout |
| **Dead-letter** | Routing unprocessable messages into an investigation/remediation stream |
| **At-least-once** | Redelivery is possible, so consumers must deduplicate |

Do not give every exception a blanket `retry=true` directive. Clearly separate **retryable**, **must reconcile**, and **must stop**.

## 4. Example Architecture: orders – billing – notifications

Example structure:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── package-info.java
│   ├── CheckoutService.java
│   ├── CheckoutState.java
│   └── OrderAuthorized.java
├── billing/
│   ├── api/
│   │   ├── package-info.java
│   │   ├── PaymentAuthorizer.java
│   │   ├── PaymentRequest.java
│   │   ├── PaymentDecision.java
│   │   ├── PaymentUnavailableException.java
│   │   └── PaymentOutcomeUnknownException.java
│   └── internal/
│       ├── DefaultPaymentAuthorizer.java
│       └── GatewayPort.java
└── notifications/
    └── internal/
        └── OrderAuthorizedListener.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── billing/PaymentProviderContractTest.java
└── orders/CheckoutConsumerContractTest.java
```

Under common Spring Modulith default detection, direct subpackages are application modules; `billing.api` is exposed as a named interface, while `billing.internal` holds implementations.

```mermaid
flowchart LR
    O["orders · caller"] -->|"PaymentAuthorizer"| B["billing::authorization"]
    B --> P["billing.internal.GatewayPort"]
    P --> G["Remote payment gateway"]
    O --> E["orders.OrderAuthorized"]
    N["notifications listener"] --> E
    O -.->|"forbidden import"| P
```

Architectural contract: `orders` calls only `billing`'s public API; it never imports HTTP clients, repositories, gateway-specific exceptions, or implementations inside `billing.internal`.

## 5. Exposing APIs and Declaring Allowed Dependencies

Expose the authorization subpackage:

```java
// src/main/java/com/example/shop/billing/api/package-info.java
@org.springframework.modulith.NamedInterface("authorization")
package com.example.shop.billing.api;
```

Constrain the caller module:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "billing::authorization"
)
package com.example.shop.orders;
```

This contract **does not auto-register Spring beans** and **does not control retries**. It only defines valid code dependencies. If module/named interface names are customized in your project, use the IDs actually recognized by the Spring Modulith model.

Architecture verification:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in `com.example.shop`. `verify()` blocks relationships violating `allowedDependencies`, internal API access, and modeled dependency cycles; it **does not prove the payment gateway handles idempotency or timeouts properly**.

## 6. APIs Must Separate Business Outcomes from Technical Errors

### 6.1. Requests Carry the Identity of One Logical Operation

```java
// src/main/java/com/example/shop/billing/api/PaymentRequest.java
package com.example.shop.billing.api;

public record PaymentRequest(
    String paymentId,
    String orderId,
    long amountMinor,
    String currency,
    String idempotencyKey
) {
}
```

In the example, `amountMinor` is an integer in the defined currency unit and `currency = "VND"`. Production must explicitly define currency, precision/rounding, value bounds, and key TTL. `idempotencyKey` must **stay unchanged across attempts of the same operation**.

### 6.2. Known Business Outcomes Are Typed Results

```java
// src/main/java/com/example/shop/billing/api/PaymentDecision.java
package com.example.shop.billing.api;

public sealed interface PaymentDecision
        permits PaymentDecision.Approved,
                PaymentDecision.Declined {

    record Approved(String authorizationId)
            implements PaymentDecision {
    }

    record Declined(String reasonCode)
            implements PaymentDecision {
    }
}
```

Both `Approved` and `Declined` mean the provider knows the outcome. `Declined` is not a technical timeout to retry endlessly. If the user changes payment methods or inputs, that is a separate operation under the business contract.

### 6.3. Error Types Live in the Provider's Public API

```java
// src/main/java/com/example/shop/billing/api/PaymentUnavailableException.java
package com.example.shop.billing.api;

public class PaymentUnavailableException
        extends RuntimeException {

    public PaymentUnavailableException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// src/main/java/com/example/shop/billing/api/PaymentOutcomeUnknownException.java
package com.example.shop.billing.api;

public class PaymentOutcomeUnknownException
        extends RuntimeException {

    public PaymentOutcomeUnknownException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

Example rules:

- `PaymentUnavailableException`: adapter has proof the request **was not sent / could not be processed**. Caller may perform bounded retries with the **same key**.
- `PaymentOutcomeUnknownException`: remote **may have processed it**, yet the response is unreliable. Caller must **reconcile** instead of issuing a second command.

Exception names do not provide proof by themselves. The real HTTP adapter must enforce this exact rule and have integration tests.

### 6.4. Public API of the `billing` Module

```java
// src/main/java/com/example/shop/billing/api/PaymentAuthorizer.java
package com.example.shop.billing.api;

public interface PaymentAuthorizer {

    /**
     * Approved/Declined: known outcome.
     * PaymentUnavailableException: per contract, not yet sent.
     * PaymentOutcomeUnknownException: requires status lookup.
     * IllegalArgumentException: invalid input.
     */
    PaymentDecision authorize(PaymentRequest request);
}
```

Callers should never have to catch `billing.internal.GatewayTimeoutException` or inspect gateway-specific JSON fields; error translation is the provider's responsibility.

## 7. Internal Adapters Classify Errors by What Is Known

Example port in `billing.internal`:

```java
// src/main/java/com/example/shop/billing/internal/GatewayPort.java
package com.example.shop.billing.internal;

import com.example.shop.billing.api.PaymentRequest;

public interface GatewayPort {

    GatewayReply authorize(PaymentRequest request);

    record GatewayReply(
        boolean approved,
        String authorizationId,
        String declineCode) {
    }

    // Adapter confirmed request was not sent.
    final class NotConnected extends RuntimeException {
        public NotConnected() {
            super("Connection not established");
        }
    }

    // Request may have been processed by remote.
    final class AmbiguousTimeout extends RuntimeException {
        public AmbiguousTimeout() {
            super("Remote outcome cannot be determined");
        }
    }
}
```

These two internal exceptions are **error types defined by this example**, not built-in exception names from WebClient/RestClient or HTTP libraries. Whenever you cannot prove a request was not sent, choose the **ambiguous** category.

Provider implementation:

```java
// src/main/java/com/example/shop/billing/internal/DefaultPaymentAuthorizer.java
package com.example.shop.billing.internal;

import com.example.shop.billing.api.PaymentAuthorizer;
import com.example.shop.billing.api.PaymentDecision;
import com.example.shop.billing.api.PaymentOutcomeUnknownException;
import com.example.shop.billing.api.PaymentRequest;
import com.example.shop.billing.api.PaymentUnavailableException;
import org.springframework.stereotype.Service;

@Service
class DefaultPaymentAuthorizer implements PaymentAuthorizer {

    private final GatewayPort gateway;

    DefaultPaymentAuthorizer(GatewayPort gateway) {
        this.gateway = gateway;
    }

    @Override
    public PaymentDecision authorize(PaymentRequest request) {
        if (request == null
                || request.paymentId() == null
                || request.paymentId().isBlank()
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.amountMinor() <= 0
                || !"VND".equals(request.currency())
                || request.idempotencyKey() == null
                || request.idempotencyKey().isBlank()) {
            throw new IllegalArgumentException(
                "Invalid authorization request");
        }

        try {
            GatewayPort.GatewayReply reply =
                gateway.authorize(request);

            if (reply.approved()) {
                return new PaymentDecision.Approved(
                    reply.authorizationId());
            }

            return new PaymentDecision.Declined(
                reply.declineCode());

        } catch (GatewayPort.NotConnected ex) {
            throw new PaymentUnavailableException(
                "Provider was not reached", ex);

        } catch (GatewayPort.AmbiguousTimeout ex) {
            throw new PaymentOutcomeUnknownException(
                "Reconciliation required", ex);
        }
    }
}
```

**Limitations to state plainly:**

1. There is no production `GatewayPort` implementation yet; provider tests will mock it. This lesson does not claim an HTTP client can reliably distinguish every network exception.
2. There is no idempotency table, status lookup, or lock/concurrency protection yet. Passing a key alone is insufficient to guarantee a remote side effect happens only once.
3. Replies are not exhaustively validated yet (e.g., blank `authorizationId` or contradictory fields); production must handle invalid responses explicitly.
4. The `VND` rule is only a sample app constraint.
5. No automatic retries exist inside the provider implementation; retry ownership lives at a distinct layer.

## 8. Callers Decide Outcomes Rather Than Blindly Retrying

Event owned by `orders`:

```java
// src/main/java/com/example/shop/orders/OrderAuthorized.java
package com.example.shop.orders;

public record OrderAuthorized(
    String orderId, String authorizationId) {
}
```

Use case state:

```java
// src/main/java/com/example/shop/orders/CheckoutState.java
package com.example.shop.orders;

public enum CheckoutState {
    AUTHORIZED,
    DECLINED,
    RETRY_LATER,
    OUTCOME_UNKNOWN
}
```

Caller module implementation:

```java
// src/main/java/com/example/shop/orders/CheckoutService.java
package com.example.shop.orders;

import com.example.shop.billing.api.PaymentAuthorizer;
import com.example.shop.billing.api.PaymentDecision;
import com.example.shop.billing.api.PaymentOutcomeUnknownException;
import com.example.shop.billing.api.PaymentRequest;
import com.example.shop.billing.api.PaymentUnavailableException;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final PaymentAuthorizer payments;
    private final ApplicationEventPublisher events;

    public CheckoutService(
            PaymentAuthorizer payments,
            ApplicationEventPublisher events) {
        this.payments = payments;
        this.events = events;
    }

    public CheckoutState authorize(
            String orderId, long amountMinor) {

        if (orderId == null || orderId.isBlank()
                || amountMinor <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout input");
        }

        var request = new PaymentRequest(
            "pay:" + orderId,
            orderId,
            amountMinor,
            "VND",
            "authorize:" + orderId);

        try {
            PaymentDecision decision =
                payments.authorize(request);

            if (decision instanceof PaymentDecision.Declined) {
                return CheckoutState.DECLINED;
            }

            if (decision instanceof PaymentDecision.Approved ok) {
                events.publishEvent(new OrderAuthorized(
                    orderId, ok.authorizationId()));
                return CheckoutState.AUTHORIZED;
            }

            throw new IllegalStateException(
                "Invalid provider response");

        } catch (PaymentUnavailableException ex) {
            return CheckoutState.RETRY_LATER;

        } catch (PaymentOutcomeUnknownException ex) {
            return CheckoutState.OUTCOME_UNKNOWN;
        }
    }
}
```

Explanation:

- Only `Approved` publishes `OrderAuthorized`.
- `Declined` and technical failures **never** publish an authorized event.
- `PaymentUnavailableException` maps to a state eligible for scheduled retry.
- `PaymentOutcomeUnknownException` maps to a state **requiring reconciliation**.
- Retries must not generate a new payment ID for the same logical operation.
- Off-contract response errors are never silently treated as declines.

**Not yet a complete production payment workflow:** the code does not persist `CheckoutState`, lacks a transaction/idempotency registry, and does not guard against two concurrent `authorize(...)` calls. In a real use case with side effects, states must be persisted and transitioned using proper transactions/concurrency control.

## 9. Contract Card Between Provider and Caller

| Case | Provider Promises | Caller Must Do | Caller Must Not Do |
| --- | --- | --- | --- |
| Approved | Valid `Approved(authorizationId)` | Transition to authorized, publish right event | Submit a new payment operation |
| Declined | `Declined(reasonCode)` | Return known result; let user choose | Hot-retry identical input |
| Invalid input | Defined exception/typed error | Fix input, stop calling | Loop requests indefinitely |
| Unreachable pre-send (with proof) | `PaymentUnavailableException` | Bounded retry, same key | Create a new `paymentId` |
| Post-send timeout | `PaymentOutcomeUnknownException` | Save pending, status lookup/reconcile | Conclude failed |
| Old key reused with different amount | Idempotency conflict | Stop and investigate | Force a second charge |
| Same key, same payload already processed | Previous outcome or pending per policy | Resume from known outcome | Create another side effect |
| Invalid gateway response | Technical contract error | Investigate; reconcile if possibly executed | Silently convert into business decline |

**Note:** durable conflict/idempotency handling is a contract **that must be implemented** in the gateway/backend and tested via integration tests. `DefaultPaymentAuthorizer` above only illustrates known/unknown classification and **does not yet execute** key persistence or status lookup.

## 10. Provider Contract Test with Real Service

The `billing` module test injects the real `PaymentAuthorizer` and mocks only the internal `GatewayPort`:

```java
// src/test/java/com/example/shop/billing/PaymentProviderContractTest.java
package com.example.shop.billing;

import com.example.shop.billing.api.PaymentAuthorizer;
import com.example.shop.billing.api.PaymentDecision;
import com.example.shop.billing.api.PaymentOutcomeUnknownException;
import com.example.shop.billing.api.PaymentRequest;
import com.example.shop.billing.api.PaymentUnavailableException;
import com.example.shop.billing.internal.GatewayPort;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
class PaymentProviderContractTest {

    @Autowired
    PaymentAuthorizer payments;

    @MockitoBean
    GatewayPort gateway;

    private static PaymentRequest request() {
        return new PaymentRequest(
            "pay:ORD-1", "ORD-1",
            120000L, "VND", "authorize:ORD-1");
    }

    @Test
    void returnsKnownApproval() {
        given(gateway.authorize(request()))
            .willReturn(new GatewayPort.GatewayReply(
                true, "AUTH-1", null));

        assertThat(payments.authorize(request()))
            .isEqualTo(
                new PaymentDecision.Approved("AUTH-1"));
    }

    @Test
    void treatsBusinessDeclineAsKnown() {
        given(gateway.authorize(request()))
            .willReturn(new GatewayPort.GatewayReply(
                false, null, "CARD_DECLINED"));

        assertThat(payments.authorize(request()))
            .isEqualTo(
                new PaymentDecision.Declined(
                    "CARD_DECLINED"));
    }

    @Test
    void mapsFailureBeforeSendToUnavailable() {
        given(gateway.authorize(request()))
            .willThrow(new GatewayPort.NotConnected());

        assertThatThrownBy(() ->
            payments.authorize(request()))
            .isInstanceOf(
                PaymentUnavailableException.class);
    }

    @Test
    void mapsAmbiguousTimeoutToUnknownOutcome() {
        given(gateway.authorize(request()))
            .willThrow(new GatewayPort.AmbiguousTimeout());

        assertThatThrownBy(() ->
            payments.authorize(request()))
            .isInstanceOf(
                PaymentOutcomeUnknownException.class);
    }

    @Test
    void rejectsInvalidInput() {
        assertThatThrownBy(() ->
            payments.authorize(new PaymentRequest(
                "pay:ORD-1", "ORD-1",
                0, "VND", "authorize:ORD-1")))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

This test protects the **provider's mapping contract**. It does not prove the real network client accurately separates connection refused from timeouts, nor does it prove the remote side is idempotent.

`@MockitoBean` exists from Spring Framework 6.2 with compatible Spring Boot/Spring Modulith versions. On older stacks, `@MockBean` may be appropriate; Boot's annotation was deprecated as of 3.4.

## 11. Caller Module Test: Every Outcome Leads to One Decision

`@ApplicationModuleTest` of `orders` in `STANDALONE` runs the real `CheckoutService` and mocks `billing`'s API:

```java
// src/test/java/com/example/shop/orders/CheckoutConsumerContractTest.java
package com.example.shop.orders;

import com.example.shop.billing.api.PaymentAuthorizer;
import com.example.shop.billing.api.PaymentDecision;
import com.example.shop.billing.api.PaymentOutcomeUnknownException;
import com.example.shop.billing.api.PaymentRequest;
import com.example.shop.billing.api.PaymentUnavailableException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class CheckoutConsumerContractTest {

    @Autowired
    CheckoutService checkout;

    @MockitoBean
    PaymentAuthorizer payments;

    @Test
    void approvalPublishesCorrectEvent(PublishedEvents events) {
        given(payments.authorize(any(PaymentRequest.class)))
            .willReturn(
                new PaymentDecision.Approved("AUTH-1"));

        assertThat(checkout.authorize("ORD-1", 120000))
            .isEqualTo(CheckoutState.AUTHORIZED);

        verify(payments).authorize(argThat(req ->
            req.orderId().equals("ORD-1")
                && req.paymentId().equals("pay:ORD-1")
                && req.idempotencyKey()
                      .equals("authorize:ORD-1")
                && req.amountMinor() == 120000L));

        assertThat(events.ofType(OrderAuthorized.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId())
                    .isEqualTo("ORD-1");
                assertThat(event.authorizationId())
                    .isEqualTo("AUTH-1");
            });
    }

    @Test
    void declinedDoesNotPublishSuccess(PublishedEvents events) {
        given(payments.authorize(any(PaymentRequest.class)))
            .willReturn(
                new PaymentDecision.Declined("DECLINED"));

        assertThat(checkout.authorize("ORD-2", 120000))
            .isEqualTo(CheckoutState.DECLINED);

        assertThat(events.ofType(OrderAuthorized.class))
            .isEmpty();
    }

    @Test
    void knownPreSendFailureCanBeScheduledForRetry(
            PublishedEvents events) {

        given(payments.authorize(any(PaymentRequest.class)))
            .willThrow(new PaymentUnavailableException(
                "not sent", new IllegalStateException()));

        assertThat(checkout.authorize("ORD-3", 120000))
            .isEqualTo(CheckoutState.RETRY_LATER);

        assertThat(events.ofType(OrderAuthorized.class))
            .isEmpty();
    }

    @Test
    void unknownOutcomeRequiresReconciliation(
            PublishedEvents events) {

        given(payments.authorize(any(PaymentRequest.class)))
            .willThrow(new PaymentOutcomeUnknownException(
                "unknown", new IllegalStateException()));

        assertThat(checkout.authorize("ORD-4", 120000))
            .isEqualTo(CheckoutState.OUTCOME_UNKNOWN);

        assertThat(events.ofType(OrderAuthorized.class))
            .isEmpty();
    }

    @Test
    void badInputNeverCallsProvider() {
        assertThatThrownBy(() ->
            checkout.authorize("ORD-5", 0))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(payments);
    }
}
```

**What the test proves:** the caller understands the error contract and does not publish success events on declined/unknown outcomes. **What the test does not prove:** whether the real provider returns the right errors, whether the payment gateway has idempotency protection, whether the database committed, or whether Kafka consumers received the event.

Never mock `CheckoutService` when caller behavior itself is what needs to run for real.

## 12. Retry Contracts Should Have at Least Three Decisions

Instead of a boolean `retryable` flag for every exception, you can use:

| Directive | Meaning | Example |
| --- | --- | --- |
| `STOP` | Do not retry same input; needs business action or contract fix | Declined, invalid input |
| `RETRY_WITH_BACKOFF` | May retry **same operation identity** within limits | Proven not-sent, safe idempotent work |
| `RECONCILE_FIRST` | Look up status before sending any further command | Post-send timeout |
| `DEAD_LETTER` | Never auto-retry permanently failing messages | Unknown schema version |
| `RETRY_WHOLE_TRANSACTION` | Re-run a DB unit confirmed rolled back | Deadlock with no external side effects |

Example pure classifier:

```java
// src/main/java/com/example/shop/orders/internal/PaymentRetryPolicy.java
package com.example.shop.orders.internal;

import com.example.shop.billing.api.PaymentOutcomeUnknownException;
import com.example.shop.billing.api.PaymentUnavailableException;

public final class PaymentRetryPolicy {

    private PaymentRetryPolicy() {
    }

    public enum Directive {
        STOP, RETRY_WITH_BACKOFF, RECONCILE_FIRST
    }

    public static Directive classify(Throwable error) {
        if (error instanceof PaymentOutcomeUnknownException) {
            return Directive.RECONCILE_FIRST;
        }
        if (error instanceof PaymentUnavailableException) {
            return Directive.RETRY_WITH_BACKOFF;
        }
        return Directive.STOP;
    }
}
```

This is purely a **decision rule**, not a production retry loop. It assumes `PaymentUnavailableException` genuinely means "not sent" per contract—an assumption that must be proved by the provider.

A short JUnit test:

```java
// Inside a test importing AssertJ and the APIs above.
assertThat(PaymentRetryPolicy.classify(
    new PaymentOutcomeUnknownException(
        "unknown", new RuntimeException())))
    .isEqualTo(
        PaymentRetryPolicy.Directive.RECONCILE_FIRST);

assertThat(PaymentRetryPolicy.classify(
    new PaymentUnavailableException(
        "not sent", new RuntimeException())))
    .isEqualTo(
        PaymentRetryPolicy.Directive.RETRY_WITH_BACKOFF);
```

Never write `catch (Exception) { retry(); }` because that retries business declines, invalid inputs, and schema errors that cannot fix themselves.

## 13. Retry Budget, Backoff, and Deadlines Are Part of the Contract

A clear policy should specify:

1. **Who is the retry owner?** Caller module, adapter, or worker?
2. **Max attempts:** does total attempts include the initial attempt or only retries?
3. **Per-attempt timeout:** how long does each request wait?
4. **Total deadline:** what happens when the overall command runs out of time?
5. **Backoff:** how do intervals grow?
6. **Jitter:** prevents synchronized client retries.
7. **Retry-After:** if the provider returns this header, is it honored?
8. **Circuit breaker/bulkhead:** is load shed against failing providers?
9. **Cancellation:** if the caller cancels, does the workflow abort or move to background?
10. **Identity:** do all attempts preserve `paymentId`, key, and request fingerprint?
11. **Observability:** do we record attempt count, trace ID, reason, and task age?
12. **Escalation:** when budget is exhausted, do we transition to `RETRY_LATER`, manual review, or reconciliation?

Illustrative parameters **for illustration only** on an operation confirmed retry-safe:

| Setting | Example |
| --- | --- |
| Max attempts | 3 **including the first attempt** |
| Per-attempt timeout | 1 s |
| Total deadline | 5 s |
| Backoff | 200 ms → 400 ms, with jitter |
| Key | Keep `authorize:ORD-1` unchanged |
| Budget exhausted | Record retry-later state and emit appropriate alert |

This is **not a fixed recommendation** for a production payment provider. For unknown outcomes, increasing attempts or backoff does **not** replace reconciliation.

### Retry Amplification

If `orders` retries 3 times, `billing`'s adapter retries 3 times internally, and the HTTP client retries another 3 times, one logical operation can turn into **27 requests**. That can overwhelm a gateway while it is already degraded.

Designate a single retry owner per boundary or coordinate layers via a shared deadline/budget. Never enable retries at every layer and test only the happy path.

## 14. Tooling Like Spring Retry/Resilience4j Does Not Define Semantics

Spring Retry, Resilience4j, or retry logic in HTTP/message clients are merely mechanisms executing attempts, backoff, and circuit breaking. **The contract itself** decides which cases may be repeated.

Anti-pattern:

```java
// ANTI-PATTERN: the annotation does not prove payment is idempotent.
@Retryable
public void chargePayment(...) {
    gateway.charge(...);
}
```

The snippet above is illustrative, omits imports/configuration, and is not automatically enabled by Spring Modulith. When using it in a project, verify interceptors/proxies, retry policies, timeouts, recovery callbacks, and library versions. Calling `this.method()` can bypass proxy-based advice.

Tests must verify: exact exception allowlist; attempts never exceed limits; backoff controllable via fake scheduler/clock; identical key across every attempt; and unknown outcomes **not** immediately retried by generic retry advice.

## 15. Idempotency: The Prerequisite So Retries Never Duplicate Effects

An `idempotencyKey` inside a DTO guarantees nothing by itself. The provider needs algorithms/storage and semantics:

- When key does not exist yet: record operation, fingerprint, and state.
- When key already exists with matching fingerprint: return prior result or in-progress status.
- When key already exists with different amount/currency: **conflict**, never execute a new command.
- Under concurrent threads/processes with the same key: no two workers charge simultaneously due to a race.
- Across restarts: state is durable enough to recognize earlier commands.
- On timeout after remote call: query status or rely on keys supported by the remote provider.
- When keys expire: document behavior and retention to avoid accidental replays.

An illustrative schema:

```text
payment_attempts
  idempotency_key    VARCHAR PRIMARY KEY
  request_hash       VARCHAR NOT NULL
  payment_id         VARCHAR NOT NULL
  state              VARCHAR NOT NULL
  authorization_id   VARCHAR NULL
  updated_at         TIMESTAMP NOT NULL
```

A flow:

```mermaid
sequenceDiagram
    participant O as orders
    participant B as billing
    participant D as Billing DB
    participant G as Remote gateway
    O->>B: authorize(key=K, amount=100)
    B->>D: reserve/lookup K + fingerprint
    alt New K
        B->>G: authorize same payment identity
        G-->>B: approved / declined / unknown
        B->>D: store outcome or pending
        B-->>O: contract result
    else K exists, matching payload
        D-->>B: previous outcome / pending
        B-->>O: stable result
    else K exists, different payload
        B-->>O: idempotency conflict
    end
```

This diagram is a **design pattern**, not production code yet. Writing a local row and calling a remote gateway do not sit in a distributed transaction by default. Crash windows between the two steps must be handled via remote idempotency/status lookups or reconciliation workflows.

**Never use an in-memory `HashMap` as a multi-instance/crash-safe guarantee**, and never simply check `containsKey` and then charge: two threads can pass the check concurrently.

## 16. Unknown Outcomes Need Their Own Reconciliation State

`PaymentOutcomeUnknownException` cannot be collapsed into `DECLINED`. It may have succeeded while the response got lost.

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> AUTHORIZED: Approved known
    REQUESTED --> DECLINED: Decline known
    REQUESTED --> RETRY_PENDING: Proven not sent
    REQUESTED --> RECONCILIATION_REQUIRED: Outcome unknown
    RETRY_PENDING --> REQUESTED: Same key, bounded retry
    RECONCILIATION_REQUIRED --> AUTHORIZED: Status query approved
    RECONCILIATION_REQUIRED --> DECLINED: Status query declined
    RECONCILIATION_REQUIRED --> RETRY_PENDING: Confirmed no effect
    RECONCILIATION_REQUIRED --> MANUAL_REVIEW: Cannot establish status
    AUTHORIZED --> [*]
    DECLINED --> [*]
```

An API like `findAuthorizationStatus(paymentId, idempotencyKey)` can support reconciliation. If the payment provider lacks such an API, document manual handling and operational limits rather than promising retries will fix it automatically.

### HTTP Status Codes Are Not Enough to Know Side Effects

| Signal | Cautious Interpretation |
| --- | --- |
| `400` / `422` | Invalid input per contract; fix before resending |
| `409` | Possible idempotency/version/business conflict; inspect error code |
| `429` | Rate limited; honor `Retry-After` and deadline, still require idempotency |
| `500` | Technical failure; side effect may have occurred |
| `503` | Potentially transient; know outcome before retrying side-effecting commands |
| `504` | Gateway timeout; **does not prove backend never processed it** |
| Connection reset post-send | Unknown outcome |
| Connect refused pre-send (with proof) | Bounded retry allowed |
| Malformed response | Technical error; if request was processed, outcome can still be unknown |

Never blindly map every `5xx` to `PaymentUnavailableException` and retry immediately.

## 17. Out-of-JVM Error Contracts: Semantic Error Codes

Inside the same modulith, callers can catch a public exception type. If `billing` exposes an HTTP API, you need an explicit wire error contract and must never expose Java stack traces to clients.

An illustrative Problem Details envelope:

```json
{
  "type": "https://errors.example.com/payment-outcome-unknown",
  "title": "Payment outcome unknown",
  "status": 202,
  "detail": "Authorization status requires reconciliation",
  "errorCode": "PAYMENT_OUTCOME_UNKNOWN",
  "paymentId": "pay:ORD-1",
  "retryDirective": "RECONCILE_FIRST"
}
```

This is an **assumed application convention**. `202 Accepted` only fits if the API genuinely accepts asynchronous workflows; a transport timeout may prevent returning any HTTP response at all. Design a status endpoint or dedicated reconciliation mechanism.

Never expose SQL, tokens, card details, internal packages/classes, or sensitive data in `detail`. `errorCode` and `retryDirective` are contracts requiring version/compatibility tests when consumers deploy independently.

## 18. Transactions Do Not Automatically Roll Back Remote Side Effects

A service might do:

```java
@Transactional
public void process(...) {
    paymentGateway.authorize(...);
    orderRepository.save(...);
}
```

This condensed snippet illustrates the hazard: the gateway already processed the request, yet the JPA transaction later rolls back. Local rollback does **not** undo an authorization in an external system.

When retrying **the whole method** after a DB deadlock, the payment command might be issued again. At least one appropriate design is needed:

- Separate remote calls from retryable transactions.
- Use idempotency keys and persist valid states.
- Reconcile before resending if outcomes might be unknown.
- Provide compensation/void authorization mechanisms when business requires.
- Use a state machine such as `PAYMENT_PENDING`, `AUTHORIZED`, `RECONCILIATION_REQUIRED`.
- Publish `OrderAuthorized` only after state is confirmed/committed per contract.

### Transaction Errors Can Surface at Commit Time

`repository.save(...)` does not necessarily flush/commit SQL immediately. Unique violations, optimistic locks, timeouts, or deadlocks can manifest at flush or commit. Thus tests must verify transaction outcomes, not just repository method returns.

A `@Transactional` test usually rolls back at method end, so never claim "commit was proven" without controlling transactions via `TransactionTemplate`, `TestTransaction`, or reading data after a genuine commit.

## 19. Which Database Errors Are Retryable?

| Error Category | Retryable? | Conditions |
| --- | --- | --- |
| Unique constraint/duplicate key | Usually do not resend verbatim | May be a duplicate business command; query status |
| Optimistic lock conflict | Can re-read state and recompute | Never reuse stale data |
| Deadlock rolled back | Can retry whole unit of work | No non-idempotent external side effects |
| Cannot acquire lock | Potentially transient | Retry budget, backoff, and new transaction |
| Data integrity violation | Usually permanent for current input/schema | Fix data or migration |
| Connection failure before transaction starts | Potentially transient | Prove no partial side effect occurred |
| Query/commit timeout | Potentially unknown | Verify DB/transaction state before retrying |
| Serialization failure | Can retry transaction | Depends on DB isolation and operation properties |

Specific exception names in Spring Data/Spring DAO vary by driver, dialect, and version. Never write a broad allowlist treating every `DataAccessException` as retryable.

**Never mock a repository and claim you tested transactions, locks, or unique constraints.** Those guarantees require database integration.

## 20. JPA + Testcontainers: Testing Real Idempotency

PostgreSQL test skeleton for the `billing` module:

```java
// src/test/java/com/example/shop/billing/BillingIdempotencyTest.java
package com.example.shop.billing;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class BillingIdempotencyTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void sameKeyMustNotCauseTwoCharges() {
        // TODO: configure real entity/repository/migrations.
        // TODO: concurrently invoke two authorizations with the same key.
        // TODO: fake remote tracks number of side effects.
        // TODO: assert one logical attempt and stable outcome.
    }
}
```

This is an **infrastructure skeleton, not a complete test**: it requires entities, repositories, schemas/migrations, drivers, Testcontainers, Docker, fixtures, and assertions. `@ApplicationModuleTest` does not auto-create SQL tables. When using a gateway stub, the test must run through production idempotency logic rather than mocking away the very service/repository under verification.

Mandatory scenarios:

1. Same key, same payload called repeatedly → never creates two payment side effects.
2. Same key, different payload → conflict.
3. Two threads/processes with same key → proper concurrency protection.
4. Crash after remote success yet before marking completed → reconciliation.
5. Transaction rollback leaves no bogus "already processed" state.
6. Key retention/expiry follows explicit rules.

## 21. HTTP Adapter Integration: Distinguishing Pre-Send vs. Post-Send Failures

A controlled HTTP server/proxy or test gateway should reproduce:

| Scenario | What Must Be Proven |
| --- | --- |
| Gateway returns approved | Maps `Approved` and ID properly |
| Gateway returns business decline | Maps to `Declined`, not an exception |
| Connect refused proven pre-send | Maps `PaymentUnavailableException` only with sufficient evidence |
| Server receives request then intentionally delays response | Maps to unknown outcome |
| Server processes request then closes connection | Never treated as "not charged" |
| HTTP 429 with `Retry-After` | Proper retry budget/backoff if operation is safe |
| HTTP 500/503/504 | No blanket retry on side-effecting commands |
| JSON missing required field | Technical contract error |
| Same key, same payload | Gateway idempotency contract verified |
| Same key, different payload | Conflict per policy |

**Mocking an HTTP exception does not prove whether a remote side effect occurred.** To test ambiguity, the test server must record that the request was processed before intentionally dropping the response.

If the provider offers a status lookup, test the reconciliation branch as well; do not assert only `authorize` call counts.

## 22. Errors and Retries in Event Consumption

`notifications` can react to `OrderAuthorized`:

```java
// src/main/java/com/example/shop/notifications/internal/OrderAuthorizedListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderAuthorized;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuthorizedListener {

    private final NotificationPort notifications;

    OrderAuthorizedListener(NotificationPort notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderAuthorized event) {
        notifications.sendConfirmation(
            event.orderId(), event.authorizationId());
    }
}
```

`NotificationPort` is an assumed interface in `notifications`, requiring an appropriate implementation/fake. In standard Spring Modulith versions, `@ApplicationModuleListener` supports post-commit, async, and dedicated-transaction semantics; check your application's version/configuration.

When a listener fails **after the source transaction committed**, the failure does not roll back the committed authorization transaction. You need tracking for failed publications, controlled retries, and consumer idempotency.

### Distinguishing Call Retries from Event Retries

| Caller → billing | Event → notifications |
| --- | --- |
| Can duplicate payment side effects | Can duplicate notification side effects |
| Keys `paymentId`/`idempotencyKey` | Keys `eventId` and consumer identity |
| Distinguish unknown outcome before retry | Distinguish processed vs. unacknowledged |
| Status lookup/reconciliation | Outstanding publication/replay/DLQ |
| Provider & HTTP adapter tests | Registry & listener integration tests |

Do not apply a blanket `@Retryable` to every listener, because poison events or bad versions will loop infinitely and clog the queue.

## 23. Event Publication Registry Is Not a Distributed Transaction

Spring Modulith includes an **Event Publication Registry** for transactional event publications when installed with a compatible persistence backend.

```mermaid
flowchart TD
    A["Domain event published"] --> B["Registry records publication"]
    B --> C{"Source transaction"}
    C -->|Rollback| D["No committed publication created"]
    C -->|Commit| E["Listener processes"]
    E --> F{"Success?"}
    F -->|Yes| G["Mark completed"]
    F -->|Error/crash| H["Outstanding publication"]
    H --> I["Resubmission per config/policy"]
    I --> E
```

This diagram is **conceptual**; exact APIs/backends, how events are stored, automatic vs. manual resubmission, and when completion is marked depend on the Spring Modulith version and live configuration.

Things that must be verified:

- Durable backend and real schema exist.
- Publications are stored within the proper source transaction.
- Listener failure → outstanding status is not erroneously marked completed.
- Recovery/resubmission is enabled and actually works.
- Duplicate delivery does not duplicate business side effects.
- Permanent errors route to investigation rather than infinite retries.
- Messages sent to Kafka/email have their own acknowledgement contracts.

**The registry does not merge the source database and email/Kafka into one atomic transaction.** If a listener sends an email yet fails while marking completed, retries can resend; consumers must be idempotent.

## 24. Poison Messages and DLQs

A message with an invalid schema will not fix itself over time. Cases that typically should not be hot-retried:

- Unknown event name or schema version.
- Missing required fields.
- Currency or enum values outside the contract.
- JSON failing schema deserialization.
- Broken domain invariants with no migration.
- Messages containing data the consumer is unauthorized to process.

Handling contract:

1. Classify as a permanent processing error.
2. Log error code and correlation/event ID sufficient for investigation without leaking PII.
3. Route to DLQ/quarantine if infrastructure supports it.
4. Alert the event/schema owner.
5. Maintain a workflow to patch consumers or migrate data and then replay.
6. Ensure replays never cause duplicate side effects.

With Kafka/RabbitMQ, broker acknowledgement and **business completion** differ; never treat an acknowledged message as business-completed accurately.

## 25. Event Tests Must Not Equate Published, Committed, and Handled

`@ApplicationModuleTest` with `PublishedEvents` verifies **events published** by the source module:

```java
// Snippet in an orders test that injected checkout and mocked payments.
given(payments.authorize(any(PaymentRequest.class)))
    .willReturn(new PaymentDecision.Approved("AUTH-1"));

checkout.authorize("ORD-1", 120000);

assertThat(events.ofType(OrderAuthorized.class))
    .singleElement()
    .satisfies(e ->
        assertThat(e.orderId()).isEqualTo("ORD-1"));
```

Never infer from this test that:

- A database transaction committed.
- The `notifications` listener ran.
- The Kafka producer received an ack.
- The consumer sent an email.
- The event publication registry saved/marked completed.
- Retries after a crash produce no duplicates.

To verify a post-commit listener, you need a real source transaction and the production listener in an appropriate context; when async, await a **business condition** with a bounded timeout, such as Spring Modulith Test's `Scenario` utility or Awaitility.

In Spring Test `@Transactional` tests, the transaction usually rolls back at method end; `@TransactionalEventListener(AFTER_COMMIT)` may **not execute**. Use `TransactionTemplate` without an outer transaction, or `TestTransaction.flagForCommit()` with `TestTransaction.end()`, to verify real commits alongside cleanup.

## 26. Diagnosing by Layer

| Symptom | Likely Layer | Investigation Path |
| --- | --- | --- |
| `ApplicationModules.verify()` reports `billing.internal` import | Architecture boundary | Switch to `billing.api` |
| `@ApplicationModuleTest(STANDALONE)` lacks `PaymentAuthorizer` | Bootstrap context | `@MockitoBean`/fake or real collaboration mode |
| Caller returns declined on timeout | Provider/consumer semantics | Error mapping and contract tests |
| Payment charged twice | Idempotency/concurrency | Keys, request hash, remote status |
| Retries exceed max attempts | Retry ownership/budget | Trace attempts per layer |
| HTTP 504 mapped to "not sent" | Adapter ambiguity | Controlled fault injection |
| DB rolled back yet remote charged | Transaction boundary | Reconciliation/compensation |
| Listener sends email twice | Event redelivery/idempotency | Event ID, consumer storage |
| `PublishedEvents` has event yet listener does not run | Scope/transaction phase | Commit, async, and listener registration |
| Poison event retries forever | Permanent error treated as transient | DLQ/schema policy |
| Context has DB yet test still uses mocked repository | Test hits wrong path | Keep real repository |
| CI green yet production drifts | Missing adapter/provider contract | Add provider and integration tests |

Never solve an architecture error by adding a Mockito mock, and never solve ambiguous network outcomes by raising `BootstrapMode`.

## 27. Preventing Regressions by Intentionally Breaking Contracts

Mutations worth verifying with tests:

| Bad Change | Test That Must Fail |
| --- | --- |
| Map ambiguous timeout to `PaymentUnavailableException` | Provider contract + HTTP fault test |
| Caller retries immediately on unknown | Caller policy test |
| Caller generates a new idempotency key per attempt | Retry workflow test |
| Remove amount validation | Provider negative test |
| Same key, different amount still charged | DB/provider idempotency integration |
| Drop unique constraint from schema | Persistence integration |
| Consumer removes duplicate guard | Event consumer integration |
| Listener emits/acts before commit or on rollback | Transaction phase test |
| Move event into `orders.internal` package | `ApplicationModules.verify()` |
| Add retries across three layers | Retry attempt/deadline test |
| Change wire `errorCode` without migrating consumers | Contract/schema compatibility test |

This separates **having tests** from **tests that genuinely guard promises**.

## 28. CI Quality Gates for Error and Retryability Contracts

| Gate | Example Tests | Evidence |
| --- | --- | --- |
| Compile/unit | `PaymentRetryPolicyTest` | Types, directive classification |
| Architecture | `ApplicationModules.verify()` | Allowed dependencies, public/internal, cycles |
| Provider module | `PaymentProviderContractTest` | Business/technical/unknown mapping |
| Consumer module | `CheckoutConsumerContractTest` | Caller decisions, no false events |
| HTTP integration | Controlled server/network faults | Pre-send vs. post-send timeouts, status codes |
| Persistence | PostgreSQL Testcontainers | Key uniqueness, concurrency, transactions |
| Event publication | Registry integration | Outstanding/completed/recovery |
| Consumer | Listener + idempotency tests | Duplicate/permanent/transient handling |
| Broker | Kafka/RabbitMQ integration | Delivery/serialization/ack/DLQ |
| Selected end-to-end | Checkout + reconciliation | High-risk workflow |

Not every test needs to run at the exact same cadence, yet **critical contracts must have mandatory gates before release**. Architecture/module behavior tests can usually run on every pull request; database/broker/fault tests run in CI stages matched to their cost.

### Metrics to Monitor in Operations

- Attempts per operation/idempotency key.
- Ratio of `APPROVED`, `DECLINED`, `UNAVAILABLE`, `UNKNOWN` outcomes.
- Mean/max age of states awaiting reconciliation.
- Retry budget exhaustion count.
- Outstanding event publications count and wait time.
- DLQ size/age, error reasons by stable error code.
- Duplicate suppressed count.
- HTTP/gateway latency and error rate by upstream.
- Correlation ID, trace ID, `paymentId`/`eventId` for investigation.

Never log full payment requests, tokens, or card data just to debug retries; comply with privacy and operational access controls.

## 29. Practice Exercise: Two Timeouts with Identical Symptoms, Two Different Decisions

**Case A:** client failed to establish a TCP connection; adapter has proof the request **was not sent**.

**Case B:** server received the request and completed the charge, yet closed the connection before sending the response.

Fill in the contract:

| Question | A | B |
| --- | --- | --- |
| Public error | `PaymentUnavailableException` | `PaymentOutcomeUnknownException` |
| Retry immediately? | Bounded retry allowed | No, must reconcile first |
| Keep `paymentId` and idempotency key? | Yes | Yes |
| Need status lookup? | Optional if proven unsent | Required if provider supports it |
| Budget/reconciliation exhausted | Retry later / escalation | Manual reconciliation |
| Guarding test | Provider mapping + bounded attempts | Controlled post-send server + status lookup |
| Dangerous mistake | Changing IDs, unbounded retries | Treating timeout as decline or issuing a new command |

Extension: if the same key is reused when amount changes from `120000` to `150000`, the provider must return a conflict or use an **intentionally new** operation/version. Never silently alter amounts under the same idempotency key.

## 30. Self-Check Questions

1. Why does a timeout not mean the provider never processed the request?
2. Which three axes help classify errors?
3. How do business declines and transient network failures differ?
4. When is `PaymentUnavailableException` considered retry-safe?
5. What does `PaymentOutcomeUnknownException` require the caller to do?
6. Why must an idempotency key stay stable across attempts?
7. Is merely adding a key to `PaymentRequest` enough to prevent double charges?
8. When the same key arrives with a different amount, what should the provider return?
9. Does a caller `@ApplicationModuleTest` using mocks prove the provider implementation is right?
10. Should provider tests mock `PaymentAuthorizer` or `GatewayPort`?
11. Does `allowedDependencies` determine which beans are created in `STANDALONE`?
12. Does `ApplicationModules.verify()` check gateway timeout semantics?
13. Does `PublishedEvents` prove the listener finished?
14. Should the system infinitely retry an unrecognized schema version?
15. When might `REQUIRES_NEW` be needed in a post-commit listener?
16. Why does a local transaction rollback not undo a remote charge?
17. Why can retrying a whole transaction after a deadlock be dangerous?
18. Three layers each retrying 3 times produce at most how many attempts?
19. Does HTTP `504` prove the remote side did not perform the side effect?
20. Can `Retry-After` replace idempotency?
21. When are real Testcontainers DBs needed instead of mocked repositories?
22. Why might an `@Transactional` test skip `AFTER_COMMIT` callbacks?
23. Does the event registry guarantee exactly-once delivery on email/Kafka?
24. Where should poison messages go per policy?
25. Which gates are needed to protect error and retryability contracts?

**Suggested answers:** (1) responses can be lost after side effects; (2) business/technical, transient/permanent, known/unknown outcome; (3) one is a valid outcome while the other is an infrastructure failure; (4) when proven unsent or properly protected by idempotency; (5) reconciliation; (6) to identify the same operation; (7) no; (8) conflict or an intentionally new operation; (9) no; (10) mock `GatewayPort`, run real provider; (11) no; (12) no; (13) no; (14) no; (15) when writing new DB data after commit via a Spring proxy; (16) the two systems share no default distributed transaction; (17) remote side effects may have already happened; (18) 27; (19) no; (20) no; (21) when testing SQL, constraints, isolation, and transactions; (22) Spring Test rolls back by default; (23) no; (24) DLQ/quarantine/manual review per policy; (25) architecture, provider/consumer module, HTTP, DB/idempotency, event registry, and broker integration.

## 31. Checklist Before Merging an Error/Retry Change

- [ ] Module owner, caller, and public API/named interfaces are identified.
- [ ] Business declines, invalid inputs, transient failures, and unknown outcomes are distinguished.
- [ ] Never infer side effects did not occur from a timeout or HTTP status alone.
- [ ] Public error types and error codes have stable semantics tested on both sides.
- [ ] Retry owner, max attempts, deadline, backoff, jitter, and escalation exist.
- [ ] Multiple layers do not accidentally multiply retry attempts.
- [ ] Idempotency keys are stable with explicit fingerprints and conflict policies.
- [ ] Reconciliation/status lookup exists for ambiguous outcomes.
- [ ] Concurrency/DB integration tests exist if the same key can run concurrently.
- [ ] Poison messages and business declines are never retried with unchanged inputs.
- [ ] Provider contract tests run real implementations and mock the right adapters.
- [ ] Caller `@ApplicationModuleTest` keeps real services and checks negative events.
- [ ] HTTP fault tests distinguish pre-send vs. post-send failures.
- [ ] Event listener tests verify transaction phases, duplicates, and eventual outcomes.
- [ ] Registry/outbox recovery is tested when contracts require durability.
- [ ] `ApplicationModules.verify()` runs in CI and blocks internal imports/cycles.
- [ ] Tracing/correlation/metrics exist for attempts, unknowns, and DLQs.
- [ ] Sensitive data is excluded from logs/error payloads.
- [ ] `allowedDependencies` or `BootstrapMode` are not widened just to mask an error at another layer.

## 32. Summary

A module API **cannot be considered to have a good error contract** merely because it declares a few exceptions. The contract must specify:

1. **What does the error mean?** — known business outcome, technical transient, permanent, or unknown.
2. **Who may do what next?** — stop, bounded retry, or reconciliation.
3. **How are duplicate side effects prevented?** — stable identity, idempotency storage, concurrency control.
4. **How is it verified across refactors?** — architecture, provider/caller module tests, HTTP/database/event integrations.

**Remember:** in Spring Modulith, `ApplicationModules.verify()` guards code boundaries; `@ApplicationModuleTest` guards caller/provider decisions; Testcontainers and integration tests guard transactions, idempotency, network ambiguity, and consumer retries. A sound **error and retryability contract** enables bounded recovery **without producing wrong business outcomes**, and must be enforced by the CI quality gate.
