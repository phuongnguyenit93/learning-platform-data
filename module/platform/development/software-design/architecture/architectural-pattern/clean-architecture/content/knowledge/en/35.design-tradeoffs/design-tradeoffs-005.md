# Choosing Stable Abstractions Without Designing Upfront for Every Possible Provider Swap

## 1. Abstract Volatility, Do Not Predict Every Future

When an application calls a payment gateway, email service, file storage, or shipping service, the provider may change. If a use case calls the provider's SDK directly, business policy becomes coupled to external APIs, data types, and exceptions. When switching providers, changes can ripple across multiple use cases.

A good abstraction draws a boundary around **the business capability the application needs**. For instance, a use case needs to "authorize payment", without needing to know whether the provider names that operation `createCharge`, `authorizeTransaction`, or `reserveFunds`.

The goal is not to build a universal interface for every provider that could ever exist. The goal is to keep inner policies stable while outer adapters handle translating specific protocols.

```mermaid
flowchart LR
    UC["AuthorizePayment use case"]
    PORT["PaymentAuthorizer<br/>business capability"]
    ADAPTER["ProviderPaymentAdapter"]
    SDK["Provider SDK / HTTP API"]
    UC --> PORT
    ADAPTER -. implements .-> PORT
    ADAPTER --> SDK
```

This lesson belongs to the **Design Trade-offs** chapter of the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE module. The module focuses on separating business policies from the UI, database, and frameworks according to the Dependency Rule; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems are easy to change.

After this lesson, you will be able to identify abstractions from current use case needs, design provider-neutral ports, map differences inside adapters, and judge when to expand an interface or defer design.

## 2. Choose Boundaries Based on What Is Stable

Before creating an interface, answer three questions:

1. **What capability does the application currently need?** Express it in business terms: authorize payment, send notification, store document.
2. **What is likely to change externally?** SDKs, endpoints, authentication, schemas, error codes, timeouts, and provider limits.
3. **Which rules must remain invariant when the provider changes?** For example, when a payment counts as `AUTHORIZED` or `DECLINED`; who owns retry and idempotency policies.

Place the port at the application boundary if the use case needs that capability. Place translation details in the adapter. The interface should reflect the application's language and contain only operations the use case genuinely needs.

| Decision | Appropriate signs |
| --- | --- |
| Create a port now | The use case depends on an external system with a volatile protocol/SDK; need to isolate errors, testing, or retry policies |
| Use a direct implementation temporarily | Small, stable internal operation with no significant change boundary where an abstraction would just forward a single method pointlessly |
| Expand an existing port | A new business requirement belongs to the same capability and has a clear contract |
| Create a separate port | A new capability has a different lifecycle, error model, permissions, or semantics; forcing them together makes the interface hard to understand |
| Defer a general interface | There are no concrete requirements yet for hypothetical operations or providers |

You do not need to wait for a second provider before creating a port. A clear boundary with an external system can already be worthwhile. Equally, you should not create an interface for every class just to increase abstraction count.

## 3. Example: Payment Authorization Port

The use case only needs to submit a payment request and receive a business outcome. The contract contains no SDK request/response types, HTTP statuses, provider class names, or library exceptions.

### 3.1. Application Contract

```java
// example/application/AuthorizationRequest.java
package example.application;

public record AuthorizationRequest(
        String orderId,
        long amountMinor,
        String currency,
        String paymentMethodReference) {

    public AuthorizationRequest {
        if (orderId == null || orderId.isBlank()
                || amountMinor <= 0
                || currency == null || !currency.matches("[A-Z]{3}")
                || paymentMethodReference == null
                || paymentMethodReference.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid payment authorization request");
        }
    }
}
```

```java
// example/application/AuthorizationOutcome.java
package example.application;

public enum AuthorizationOutcome {
    AUTHORIZED,
    DECLINED
}
```

```java
// example/application/AuthorizationResult.java
package example.application;

public record AuthorizationResult(
        AuthorizationOutcome outcome,
        String authorizationReference) {}
```

```java
// example/application/PaymentAuthorizer.java
package example.application;

/** Output port expressing the capability the use case needs. */
public interface PaymentAuthorizer {
    AuthorizationResult authorize(AuthorizationRequest request);
}
```

```java
// example/application/AuthorizePaymentInputPort.java
package example.application;

public interface AuthorizePaymentInputPort {
    AuthorizationResult execute(AuthorizationRequest request);
}
```

```java
// example/application/PaymentProviderUnavailable.java
package example.application;

public final class PaymentProviderUnavailable extends RuntimeException {
    public PaymentProviderUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The authorization reference is an opaque value stored/looked up when needed; the application does not parse its internal structure. If a use case needs capture, refund, or void, define business contracts for each capability when the real requirement arrives.

### 3.2. Use Case Depends Only on the Port

```java
// example/application/AuthorizePaymentInteractor.java
package example.application;

import java.util.Objects;

public final class AuthorizePaymentInteractor
        implements AuthorizePaymentInputPort {
    private final PaymentAuthorizer authorizer;

    public AuthorizePaymentInteractor(PaymentAuthorizer authorizer) {
        this.authorizer = Objects.requireNonNull(authorizer);
    }

    @Override
    public AuthorizationResult execute(AuthorizationRequest request) {
        Objects.requireNonNull(request, "request");
        return authorizer.authorize(request);
    }
}
```

In a real application, the interactor might also check order status, payment limits, persist results, or emit events through other ports. This example keeps the focus on a single boundary: the use case requests a payment capability and receives results according to the application's contract.

### 3.3. Adapter Maps the Provider Protocol

The adapter can use an internal client to wrap the SDK/HTTP layer. The types `ProviderAuthorizationResponse` and `ProviderCommunicationException` exist only in the adapter package:

```java
// example/adapter/payment/ProviderAuthorizationResponse.java
package example.adapter.payment;

public record ProviderAuthorizationResponse(
        String transactionReference,
        String resultCode) {}
```

```java
// example/adapter/payment/ProviderClient.java
package example.adapter.payment;

public interface ProviderClient {
    ProviderAuthorizationResponse authorize(
            String paymentMethodReference,
            long amountMinor,
            String currency,
            String merchantReference);
}
```

```java
// example/adapter/payment/ProviderCommunicationException.java
package example.adapter.payment;

public final class ProviderCommunicationException extends RuntimeException {
    public ProviderCommunicationException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// example/adapter/payment/ProviderPaymentAdapter.java
package example.adapter.payment;

import example.application.AuthorizationOutcome;
import example.application.AuthorizationRequest;
import example.application.AuthorizationResult;
import example.application.PaymentAuthorizer;
import example.application.PaymentProviderUnavailable;
import java.util.Objects;

public final class ProviderPaymentAdapter implements PaymentAuthorizer {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = Objects.requireNonNull(client);
    }

    @Override
    public AuthorizationResult authorize(AuthorizationRequest request) {
        final ProviderAuthorizationResponse response;
        try {
            response = client.authorize(
                    request.paymentMethodReference(),
                    request.amountMinor(),
                    request.currency(),
                    request.orderId());
        } catch (ProviderCommunicationException ex) {
            throw new PaymentProviderUnavailable(
                    "Unable to contact payment service", ex);
        }

        if (response == null || response.resultCode() == null) {
            throw new PaymentProviderUnavailable(
                    "Payment service returned an invalid response", null);
        }

        return switch (response.resultCode()) {
            case "APPROVED" -> {
                if (response.transactionReference() == null
                        || response.transactionReference().isBlank()) {
                    throw new PaymentProviderUnavailable(
                            "Approved response missing transaction reference", null);
                }
                yield new AuthorizationResult(
                        AuthorizationOutcome.AUTHORIZED,
                        response.transactionReference());
            }
            case "DECLINED" -> new AuthorizationResult(
                    AuthorizationOutcome.DECLINED, null);
            default -> throw new PaymentProviderUnavailable(
                    "Payment service returned unsupported result code", null);
        };
    }
}
```

The `APPROVED`/`DECLINED` codes are illustrative protocol values only. A production adapter must map according to the provider's real documentation, including timeouts, authentication, idempotency keys, and distinguishing declines from technical errors. Never turn every unknown response into `DECLINED`: a protocol error does not mean the customer's payment was declined.

`ProviderClient` is an internal adapter contract in the example to isolate SDK/HTTP calls and simplify mapping tests. Its real implementation must translate SDK-specific exceptions into `ProviderCommunicationException`. If this layer adds no value (e.g., merely wrapping a single method with no logic), you can use the concrete client directly inside `ProviderPaymentAdapter`; there is no need to add another abstraction just to have another interface.

The key point is that the use case sees only `AUTHORIZED`, `DECLINED`, or a stable application exception. When the provider changes response codes or its SDK, the translation stays inside the adapter.

## 4. Test Contracts Instead of Provider Names

An abstraction has value when its contract is protected by tests. There are two distinct test layers:

- **Use case tests:** verify the application sends the right request and handles results per the business contract.
- **Adapter tests:** verify the adapter translates requests, responses, and provider errors accurately to that contract.

### 4.1. Testing the Use Case with a Fake Port

```java
// test/example/application/AuthorizePaymentInteractorTest.java
package example.application;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AuthorizePaymentInteractorTest {
    private static final AuthorizationRequest REQUEST =
            new AuthorizationRequest("ORDER-42", 125_000,
                    "VND", "pm-ref-7");

    @Test
    void passesBusinessRequestToAuthorizerAndReturnsOutcome() {
        class FakeAuthorizer implements PaymentAuthorizer {
            AuthorizationRequest received;

            @Override
            public AuthorizationResult authorize(AuthorizationRequest request) {
                received = request;
                return new AuthorizationResult(
                        AuthorizationOutcome.AUTHORIZED, "auth-123");
            }
        }
        var fake = new FakeAuthorizer();
        var useCase = new AuthorizePaymentInteractor(fake);

        AuthorizationResult result = useCase.execute(REQUEST);

        assertEquals(REQUEST, fake.received);
        assertEquals(AuthorizationOutcome.AUTHORIZED, result.outcome());
        assertEquals("auth-123", result.authorizationReference());
    }

    @Test
    void preservesDeclinedBusinessOutcome() {
        PaymentAuthorizer fake = request ->
                new AuthorizationResult(AuthorizationOutcome.DECLINED, null);
        var useCase = new AuthorizePaymentInteractor(fake);

        AuthorizationResult result = useCase.execute(REQUEST);

        assertEquals(AuthorizationOutcome.DECLINED, result.outcome());
        assertNull(result.authorizationReference());
    }
}
```

The test has no knowledge of which provider is used. Consequently, you can swap the fake for another adapter without rewriting application policy tests.

### 4.2. Testing Adapter Mapping

```java
// test/example/adapter/payment/ProviderPaymentAdapterTest.java
package example.adapter.payment;

import example.application.AuthorizationOutcome;
import example.application.AuthorizationRequest;
import example.application.PaymentProviderUnavailable;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ProviderPaymentAdapterTest {
    private final AuthorizationRequest request =
            new AuthorizationRequest("ORDER-42", 125_000,
                    "VND", "pm-ref-7");

    @Test
    void mapsProviderApprovalToApplicationOutcome() {
        ProviderClient client = (method, amount, currency, reference) -> {
            assertEquals("pm-ref-7", method);
            assertEquals(125_000L, amount);
            assertEquals("VND", currency);
            assertEquals("ORDER-42", reference);
            return new ProviderAuthorizationResponse("provider-tx-9", "APPROVED");
        };
        var adapter = new ProviderPaymentAdapter(client);

        var result = adapter.authorize(request);

        assertEquals(AuthorizationOutcome.AUTHORIZED, result.outcome());
        assertEquals("provider-tx-9", result.authorizationReference());
    }

    @Test
    void mapsProviderDeclineWithoutLeakingProviderCode() {
        ProviderClient client = (method, amount, currency, reference) ->
                new ProviderAuthorizationResponse(null, "DECLINED");
        var adapter = new ProviderPaymentAdapter(client);

        var result = adapter.authorize(request);

        assertEquals(AuthorizationOutcome.DECLINED, result.outcome());
        assertNull(result.authorizationReference());
    }

    @Test
    void translatesTransportFailureToStableApplicationException() {
        ProviderClient client = (method, amount, currency, reference) -> {
            throw new ProviderCommunicationException("timeout", null);
        };
        var adapter = new ProviderPaymentAdapter(client);

        assertThrows(
                PaymentProviderUnavailable.class,
                () -> adapter.authorize(request));
    }

    @Test
    void rejectsUnknownProviderResultAsIntegrationFailure() {
        ProviderClient client = (method, amount, currency, reference) ->
                new ProviderAuthorizationResponse(null, "WAITING_FOR_REVIEW");
        var adapter = new ProviderPaymentAdapter(client);

        assertThrows(
                PaymentProviderUnavailable.class,
                () -> adapter.authorize(request));
    }

    @Test
    void rejectsApprovedResponseWithoutTransactionReference() {
        ProviderClient client = (method, amount, currency, reference) ->
                new ProviderAuthorizationResponse(" ", "APPROVED");
        var adapter = new ProviderPaymentAdapter(client);

        assertThrows(
                PaymentProviderUnavailable.class,
                () -> adapter.authorize(request));
    }
}
```

These tests verify mapping inside the adapter. When connecting to a real provider, add contract/integration tests against a sandbox or mock HTTP server to verify serialization, authentication, timeouts, status codes, retries, and idempotency. Unit tests do not prove that the external API still upholds its contract.

## 5. When Does an Abstraction Become Too Broad?

An interface like `UniversalPaymentProvider` can quickly accumulate `authorize`, `capture`, `void`, `refund`, `partialRefund`, `dispute`, `settlement`, `payout`, `tokenization`, `webhookVerification`, and `reconciliation`—along with dozens of optional parameters or a `Map` to hold every difference.

If the current use case only needs `authorize`, that interface forces every implementation to make assumptions about unused capabilities. Adapters may end up throwing `UnsupportedOperationException`, returning empty data, or simulating semantics that do not exist in the provider. At that point, the abstraction hides differences instead of isolating them.

Prefer small capability-focused interfaces:

| Actual need | Possible port |
| --- | --- |
| Authorize funds on a payment method | `PaymentAuthorizer` |
| Capture authorized funds | `PaymentCapturer` |
| Refund a transaction | `PaymentRefunder` |
| Verify incoming webhooks | `PaymentWebhookVerifier` |

Only add a port when a use case needs that capability. If a provider does not support a capability, represent that with an explicit contract or pick an appropriate adapter; do not force every provider to pretend it has identical behavior.

## 6. Evaluating Costs and Benefits

Abstraction has costs: extra interfaces, adapters, mappings, configuration, tests, and sometimes losing the ability to leverage provider-specific features. It pays off when it isolates a volatile point with significant impact.

| Criterion | Abstraction is helpful when… | Can be deferred when… |
| --- | --- | --- |
| Volatility | SDK/API changes often or the provider might be swapped | Details are stable, changes are rare with low impact |
| Business semantics | Clear business capability, protocol-independent | Interface only forwards an SDK method |
| Testability | Need to replace external dependencies with fakes to test use cases | Dependency is a pure helper with no real boundary |
| Provider differences | Adapters can map differences onto the same contract | Differences change business policy and no domain decision exists yet |
| Cost | Current provider-switching/error-testing cost is significant | Cost of maintaining the abstraction exceeds the risk of change |

A practical litmus test: if you swap providers, do only the adapter and composition root need to change while use case/domain remain untouched? If the answer is yes and the contract accurately reflects the business, the abstraction is in the right place.

If two providers have semantics so different that the use case must run two distinct business flows, do not mask them under one interface pretending they are identical. Bring business-meaningful differences into policies/use cases, or define separate capabilities for each flow.

## 7. Use the Composition Root to Select Implementations

Selecting a provider is outer-ring configuration. For example, the application uses an adapter chosen via deployment configuration:

```java
// example/bootstrap/PaymentConfiguration.java
package example.bootstrap;

import example.adapter.payment.ProviderClient;
import example.adapter.payment.ProviderPaymentAdapter;
import example.application.PaymentAuthorizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PaymentConfiguration {
    @Bean
    PaymentAuthorizer paymentAuthorizer(ProviderClient providerClient) {
        return new ProviderPaymentAdapter(providerClient);
    }
}
```

When changing adapters, keep the same port and register the new implementation in the composition root. Do not let the use case read environment variables like `PAYMENT_PROVIDER` and instantiate SDKs itself. Secrets, endpoints, and credentials are supplied via secure configuration to the adapter; never hard-code them in source code or logs.

The `ProviderClient` bean in the example is supplied by a separate adapter configuration that builds the SDK/HTTP client and loads credentials from a secret/configuration manager. `PaymentConfiguration` only illustrates binding the application port to the adapter, not the full provider connection configuration.

If you need to route between multiple providers by currency, tenant, or payment method, that is a separate requirement. Design an explicit policy/router with selection criteria and controlled fallbacks; do not sprinkle `if/else` branches checking provider names across every use case.

## 8. Signs of Good vs. Harmful Abstractions

| Good abstraction | Harmful abstraction |
| --- | --- |
| Name expresses a business capability | Name mirrors an SDK or endpoint name |
| Small contract, meaningful parameters | One giant interface with many optional parameters |
| Adapter owns mapping and provider errors | Provider-specific DTOs/exceptions leak into application |
| Use case tests need no SDK | Tests must initialize the SDK to check policies |
| Capabilities added only when required | Designing upfront for every imaginable operation |
| Business differences represented explicitly | Differences crammed into a `Map`, boolean flags, or nulls |

## 9. Decision Checklist

1. Does the port describe a capability the use case actually needs?
2. Do names and data types belong to the application/domain language?
3. Are provider-specific data types, exceptions, and terminology kept out of application?
4. Is the adapter responsible for mapping requests, responses, and errors?
5. Can the use case be tested with a fake port without loading the SDK?
6. Does the adapter have tests for key provider outcomes and communication failures?
7. Does the interface contain only requested capabilities rather than guessing every operation?
8. Are business-meaningful differences represented explicitly instead of hidden?
9. Does the composition root choose the implementation rather than the use case instantiating provider clients?
10. Do change-isolation and testability benefits outweigh mapping and maintenance costs?

## 10. Self-Assessment Exercises

**Exercise A — Naming a port.** A use case needs to send an SMS containing a verification code. Should it depend on `TwilioClient` or a port named `VerificationCodeSender`? Why?

*Hint:* A port should express the capability the application needs; the adapter maps it to the vendor's API.

**Exercise B — Universal interface.** The current use case only needs `authorize`, but a planned interface also includes `refund`, `dispute`, `payout`, and `settlement`. Which methods should appear right now?

*Hint:* Only the capability with an actual contract and requirement. Other operations can become separate ports when use cases need them.

**Exercise C — Semantic differences.** Provider A returns `DECLINED`, while Provider B returns `PENDING_REVIEW`. Should both be mapped to `DECLINED`?

*Hint:* No, if `PENDING_REVIEW` carries a different business meaning. An appropriate domain contract must be defined or a distinct outcome represented.

**Exercise D — Swapping providers.** A new implementation is registered in the composition root, but the use case must be edited because it imports the old SDK. Where is the boundary broken?

*Hint:* Provider-specific dependencies leaked into application; move mapping/SDK interaction into the adapter and keep the use case depending on the port.

## 11. Key Takeaways

**Choose abstractions based on stable business capabilities the application needs, not on a vendor's feature list.** Application defines its ports and data types; adapters translate protocols, responses, and provider errors; the composition root decides the implementation.

A small port lets you swap providers, isolate errors, and test use cases without building a universal integration framework upfront. Expand only when real requirements arise, keep business differences transparent, and weigh mapping/maintenance costs against change-isolation benefits. That is how to apply the Dependency Rule without falling into premature abstraction.
