# Replacing a Provider with Another Adapter and Assessing Behavioral Equivalence Limits

A system can swap payment, email, or file storage providers without rewriting business policies if the Application depends on an **inward-owned port** and each provider is wrapped by its own adapter. However, swapping the injected class is not enough to prove two providers are interchangeable. They may differ in idempotency, payment statuses, timeouts, refunds, webhook verification, rate limits, or monetary rounding.

In Clean Architecture, Domain and Application define the behaviors the system needs; adapters translate that contract to each provider's API; the Composition Root selects the concrete adapter. This lesson belongs to the **External Integrations** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, whose goal is separating business policies from UI, databases, and frameworks under the Dependency Rule. The focus is **"Replacing a Provider with Another Adapter and Assessing Behavioral Equivalence Limits"**.

Examples use Java 17 and payment gateway integration. The same approach applies to email, storage, search, maps, or identity verification services.

## 1. Swapping a provider means swapping the adapter while keeping the inner contract intact

~~~mermaid
flowchart TB
    UC["AuthorizeOrderPaymentInteractor"] --> PORT["PaymentAuthorizationPort"]
    PORT --> A["ProviderAlphaPaymentAdapter"]
    PORT --> B["ProviderBetaPaymentAdapter"]
    ROOT["Composition Root"] --> A
    ROOT --> B
    A --> SDK1["Provider Alpha SDK / API"]
    B --> SDK2["Provider Beta SDK / API"]
~~~

Arrows show source code dependencies: the Use Case knows only `PaymentAuthorizationPort`; adapters depend on external APIs/SDKs. At runtime, the Composition Root binds only the configured adapter for that flow.

~~~java
// ANTI-PATTERN: Application coupled to a concrete SDK.
public final class CheckoutService {
    private final AlphaPaymentsClient client;

    public CheckoutService(AlphaPaymentsClient client) {
        this.client = client;
    }
}
~~~

When switching providers, the Application would have to learn a new API, new exceptions, new status enums, and possibly a new data model. An adapter creates an **anti-corruption boundary**: the outside is allowed its own language, while the core sees only the contract it requires.

## 2. Define required behavior before choosing a provider

Do not start from a provider's endpoint list. Write the contract around business needs:

- Authorize an amount for an order.
- The result can be approved, declined, or require further customer authentication.
- Retrying the same command must not create an additional authorization.
- A timeout with an unknown outcome must be identified as an unknown state, never assumed to be a decline.
- Amounts and currencies must be preserved according to system rules.
- Authorizations must be traceable for subsequent capture, void, or reconciliation.

The contract must also define boundary conditions: currency in minor units, idempotency key scope, which timeouts are retryable, which decline codes are exposed to the Use Case, and what data may be persisted.

**Behavioral equivalence** means adapters satisfy the same guarantees the Application relies upon. It does not mean two providers share identical endpoints, JSON responses, SLAs, features, or error codes.

## 3. Provider-neutral ports and models

Example money model using the currency's smallest unit to avoid floating-point errors:

~~~java
// domain/payment/Money.java
package com.acme.learning.domain.payment;

import java.util.Currency;
import java.util.Objects;

public record Money(long minorUnits, Currency currency) {
    public Money {
        if (minorUnits <= 0) {
            throw new IllegalArgumentException("AMOUNT_MUST_BE_POSITIVE");
        }
        Objects.requireNonNull(currency);
    }
}
~~~

The Application defines the command and idempotency key:

~~~java
// application/model/AuthorizePaymentCommand.java
package com.acme.learning.application.model;

import com.acme.learning.domain.payment.Money;

public record AuthorizePaymentCommand(
        String orderId,
        Money amount,
        PaymentMethodReference paymentMethodReference,
        String idempotencyKey) {}
~~~

~~~java
// application/model/PaymentMethodReference.java
package com.acme.learning.application.model;

// Internal handle; never a raw token issued by one specific provider.
public record PaymentMethodReference(String value) {}
~~~

Results represent business branches that every adapter must translate:

~~~java
// application/port/out/PaymentAuthorizationResult.java
package com.acme.learning.application.port.out;

public sealed interface PaymentAuthorizationResult
        permits PaymentAuthorizationResult.Authorized,
                PaymentAuthorizationResult.Declined,
                PaymentAuthorizationResult.RequiresAction,
                PaymentAuthorizationResult.IdempotencyConflict {

    record Authorized(String authorizationId)
            implements PaymentAuthorizationResult {}

    record Declined(DeclineReason reason)
            implements PaymentAuthorizationResult {}

    record RequiresAction(String actionUrl)
            implements PaymentAuthorizationResult {}

    record IdempotencyConflict()
            implements PaymentAuthorizationResult {}
}
~~~

~~~java
// application/port/out/DeclineReason.java
package com.acme.learning.application.port.out;

public enum DeclineReason {
    INSUFFICIENT_FUNDS,
    PAYMENT_METHOD_INVALID,
    DO_NOT_HONOR,
    OTHER
}
~~~

~~~java
// application/port/out/PaymentAuthorizationPort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.AuthorizePaymentCommand;

public interface PaymentAuthorizationPort {
    PaymentAuthorizationResult authorize(AuthorizePaymentCommand command);
}
~~~

Port names express business capabilities and never include Alpha, Beta, REST, SDK, or database names. The contract must clarify:

1. `authorizationId` is a stable identifier returned by the adapter; the Application does not assume identical formats across providers.
2. `DeclineReason` is the set of reason categories policies need to distinguish; provider-specific codes stay in the adapter/safe logs.
3. `RequiresAction` returns neutral data sufficient for an inbound adapter to continue authentication; it does not return an SDK response object.
4. `IdempotencyConflict` means the key was already used with a different payload and must be treated as a request error rather than creating a new transaction.

## 4. Distinguishing business outcomes from technical failures

A decline is a business outcome from the provider. A timeout, DNS failure, or provider unavailability is an integration error. A timeout occurring after the provider receives the request may mean the authorization was created while the response was lost.

~~~java
// application/error/PaymentOutcomeUnknownException.java
package com.acme.learning.application.error;

public final class PaymentOutcomeUnknownException extends RuntimeException {
    public PaymentOutcomeUnknownException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

~~~java
// application/error/PaymentProviderUnavailableException.java
package com.acme.learning.application.error;

public final class PaymentProviderUnavailableException extends RuntimeException {
    public PaymentProviderUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

| Situation | Inner result |
| --- | --- |
| Provider confirms authorization succeeded | Authorized |
| Provider rejects payment | Declined |
| 3-D Secure or customer action required | RequiresAction |
| Same idempotency key with different payload | IdempotencyConflict |
| Known that request was not sent due to connection error | PaymentProviderUnavailableException |
| Request may have been processed but response was lost | PaymentOutcomeUnknownException |

Do not turn all exceptions into `Declined`. Do not retry a payment command with an unknown outcome using a new key: that can create duplicate authorizations. Reuse the stable key to query/retry per the provider contract or route the command to a reconciliation workflow.

## 5. Alpha adapter translates provider API to the port

Suppose Alpha's SDK returns statuses `APPROVED`, `REFUSED`, `ACTION_REQUIRED`; SDK exceptions remain strictly inside the adapter.

~~~java
// adapter/out/payment/alpha/ProviderAlphaPaymentAdapter.java
package com.acme.learning.adapter.out.payment.alpha;

import com.acme.learning.application.model.AuthorizePaymentCommand;
import com.acme.learning.application.model.PaymentMethodReference;
import com.acme.learning.application.port.out.*;
import com.acme.learning.application.error.*;

public final class ProviderAlphaPaymentAdapter
        implements PaymentAuthorizationPort {
    private final AlphaPaymentsClient client;
    private final AlphaPaymentMethodResolver paymentMethods;

    public ProviderAlphaPaymentAdapter(
            AlphaPaymentsClient client,
            AlphaPaymentMethodResolver paymentMethods) {
        this.client = client;
        this.paymentMethods = paymentMethods;
    }

    @Override
    public PaymentAuthorizationResult authorize(
            AuthorizePaymentCommand command) {
        try {
            var response = client.authorize(
                    command.amount().minorUnits(),
                    command.amount().currency().getCurrencyCode(),
                    paymentMethods.resolve(command.paymentMethodReference()),
                    command.idempotencyKey(),
                    command.orderId());

            return switch (response.status()) {
                case APPROVED ->
                        new PaymentAuthorizationResult.Authorized(
                                response.authorizationReference());
                case REFUSED ->
                        new PaymentAuthorizationResult.Declined(
                                mapDecline(response.declineCode()));
                case ACTION_REQUIRED ->
                        new PaymentAuthorizationResult.RequiresAction(
                                response.actionUrl());
            };
        } catch (AlphaTimeoutException ex) {
            throw new PaymentOutcomeUnknownException(
                    "Alpha authorization outcome is unknown", ex);
        } catch (AlphaConnectionException ex) {
            throw new PaymentProviderUnavailableException(
                    "Alpha payment service is unavailable", ex);
        }
    }

    private DeclineReason mapDecline(String providerCode) {
        return switch (providerCode) {
            case "FUNDS_LOW" -> DeclineReason.INSUFFICIENT_FUNDS;
            case "CARD_INVALID" -> DeclineReason.PAYMENT_METHOD_INVALID;
            case "DO_NOT_HONOR" -> DeclineReason.DO_NOT_HONOR;
            default -> DeclineReason.OTHER;
        };
    }
}
~~~

Adapter-specific resolver example:

~~~java
package com.acme.learning.adapter.out.payment.alpha;

import com.acme.learning.application.model.PaymentMethodReference;

interface AlphaPaymentMethodResolver {
    String resolve(PaymentMethodReference reference);
}
~~~

The adapter may map `AlphaConnectionException` to `PaymentProviderUnavailableException` only when certain the error occurred before the request was sent. If the request might have reached the provider, it must be classified as an unknown outcome.

`AlphaPaymentsClient`, `AlphaTimeoutException`, and response types are illustrative SDK/provider types. They must never be imported into Application or Domain. The adapter translates enums, amounts, idempotency, and exceptions according to the agreed contract.

Never return the raw response to the Use Case. The provider may add fields, rename fields, or include sensitive data; the adapter extracts only the core values required.

## 6. Beta adapter may differ in API but must preserve semantics

Provider Beta might use `CAPTURE_READY`, `REJECTED`, and `CHALLENGE`, different field names, and decimal amounts. The adapter must convert representations while preserving exact units and meaning:

~~~java
// adapter/out/payment/beta/ProviderBetaPaymentAdapter.java
package com.acme.learning.adapter.out.payment.beta;

import com.acme.learning.application.model.AuthorizePaymentCommand;
import com.acme.learning.application.model.PaymentMethodReference;
import com.acme.learning.application.port.out.*;
import java.math.BigDecimal;
import java.util.Currency;

public final class ProviderBetaPaymentAdapter
        implements PaymentAuthorizationPort {
    private final BetaPaymentsClient client;
    private final BetaPaymentMethodResolver paymentMethods;

    public ProviderBetaPaymentAdapter(
            BetaPaymentsClient client,
            BetaPaymentMethodResolver paymentMethods) {
        this.client = client;
        this.paymentMethods = paymentMethods;
    }

    @Override
    public PaymentAuthorizationResult authorize(
            AuthorizePaymentCommand command) {
        Currency currency = command.amount().currency();
        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits < 0) {
            throw new IllegalArgumentException("UNSUPPORTED_CURRENCY");
        }
        BigDecimal providerAmount = BigDecimal.valueOf(
                command.amount().minorUnits(), fractionDigits);

        var response = client.reserve(
                providerAmount,
                currency.getCurrencyCode(),
                paymentMethods.resolve(command.paymentMethodReference()),
                command.idempotencyKey());

        return switch (response.outcome()) {
            case CAPTURE_READY ->
                    new PaymentAuthorizationResult.Authorized(
                            response.reserveId());
            case REJECTED ->
                    new PaymentAuthorizationResult.Declined(
                            mapReason(response.reason()));
            case CHALLENGE ->
                    new PaymentAuthorizationResult.RequiresAction(
                            response.redirectUri());
        };
    }

    private DeclineReason mapReason(String reason) {
        return switch (reason) {
            case "BALANCE_TOO_LOW" -> DeclineReason.INSUFFICIENT_FUNDS;
            case "INVALID_INSTRUMENT" -> DeclineReason.PAYMENT_METHOD_INVALID;
            default -> DeclineReason.OTHER;
        };
    }
}
~~~

~~~java
package com.acme.learning.adapter.out.payment.beta;

import com.acme.learning.application.model.PaymentMethodReference;

interface BetaPaymentMethodResolver {
    String resolve(PaymentMethodReference reference);
}
~~~

This snippet omits exception handling and decimal conversion edge cases for brevity; a real adapter must apply the same timeout/unknown outcome rules as Alpha. Do not treat `CAPTURE_READY` as captured when the port promises only authorization. **Status names on the provider side do not dictate system semantics.**

Alpha illustrates an API taking minor units; Beta illustrates an API taking decimals. Unit conversion must rely on the supported currency's exponent, never hardcoding division by 100. For currencies without minor units or unsupported by the provider, the adapter must reject explicitly.

## 7. Assessing behavioral equivalence limits

Build a comparison table across every guarantee the Use Case needs:

| Behavior | Alpha | Beta | How to evaluate |
| --- | --- | --- | --- |
| Authorize amount and currency | Yes | Yes | Identical minor-unit semantics |
| Decline | Yes | Yes | Map to stable reason categories |
| Customer action/3DS | Yes | Yes | Verify URL, expiry, and callbacks |
| Idempotency | By key | By key | Verify scope, retention, and payload conflicts |
| Unknown outcome after timeout | Possible | Possible | Supports query/reconciliation by key |
| Partial capture | Yes | Limited | Expose only what the contract can guarantee |
| Partial refund | Yes | No | Capability gap; do not fake success |
| Webhook | Event A | Event B | Verify signature, deduplicate, and map events |

There are three levels:

- **Equivalent:** the adapter fulfills the exact behavior and guarantees the Application depends on.
- **Conditionally equivalent:** behavior holds only under specific configurations, currencies, card types, or workflows; conditions must be verified and declared.
- **Non-equivalent:** the provider does not support or cannot guarantee the required semantics. Never silently fake another result.

Do not compare solely by HTTP status codes or endpoint names. Compare **side effects, retry safety, completion timing, reconcilability, returned data, and failure modes**.

## 8. Handling missing capabilities in an alternative provider

If the Use Case needs only authorization, keep the port within that scope. If the business needs partial capture or refunds, define explicit capabilities:

~~~java
public interface PartialRefundPort {
    RefundResult refundPartially(
            String internalPaymentId, long amountMinorUnits, String currency);
}
~~~

The Composition Root must confirm the selected provider supports every capability enabled by active Use Cases. It can fail startup if a required capability is missing, disable workflows relying on that capability, or use an alternative workflow approved by the business and tested separately.

Do not return `Refunded` if the adapter only submits a refund request without provider confirmation; use `RefundPending` when the contract is truly asynchronous. Never turn "unsupported" into a default value that looks like success.

## 9. Composition Root selects the adapter

Provider selection configuration belongs in the outer ring:

~~~java
@Configuration
public class PaymentConfiguration {
    @Bean
    @ConditionalOnProperty(name = "payments.provider", havingValue = "alpha")
    PaymentAuthorizationPort alphaPaymentPort(
            AlphaPaymentsClient client, AlphaPaymentMethodResolver resolver) {
        return new ProviderAlphaPaymentAdapter(client, resolver);
    }

    @Bean
    @ConditionalOnProperty(name = "payments.provider", havingValue = "beta")
    PaymentAuthorizationPort betaPaymentPort(
            BetaPaymentsClient client, BetaPaymentMethodResolver resolver) {
        return new ProviderBetaPaymentAdapter(client, resolver);
    }
}
~~~

The Application injects only `PaymentAuthorizationPort`; it does not read properties, environment variables, or `ApplicationContext` to pick a provider itself. Configuration should fail fast if the provider is invalid or missing required credentials/capabilities. Instantiate only the selected provider's beans to avoid requiring credentials for inactive providers.

When multiple providers must coexist, the Composition Root can build a registry/router by tenant or payment method. Selection rules must sit outside the Domain and be tested as security/operational configuration rather than letting callers arbitrarily pass provider names in commands.

## 10. Shared contract tests for every adapter

A contract suite verifies the behavior every implementation must satisfy. Each adapter runs the same test suite with its own fixture.

~~~java
abstract class PaymentAuthorizationContractTest {
    protected abstract PaymentAuthorizationPort gateway();
    protected abstract PaymentContractFixture fixture();

    @Test
    void returnsAuthorizedForApprovedPayment() {
        var result = gateway().authorize(fixture().approvedCommand());

        assertInstanceOf(
                PaymentAuthorizationResult.Authorized.class, result);
    }

    @Test
    void repeatedCommandWithSameKeyDoesNotCreateSecondAuthorization() {
        var command = fixture().approvedCommand();

        var first = gateway().authorize(command);
        var second = gateway().authorize(command);

        assertEquals(first, second);
        assertEquals(1, fixture().authorizationCount(command.idempotencyKey()));
    }

    @Test
    void sameKeyWithDifferentPayloadIsRejected() {
        var original = fixture().approvedCommand();
        gateway().authorize(original);

        var changed = fixture().sameKeyWithDifferentAmount(original);
        var result = gateway().authorize(changed);

        assertInstanceOf(
                PaymentAuthorizationResult.IdempotencyConflict.class, result);
    }

    @Test
    void declinedPaymentIsNotReportedAsAuthorized() {
        var result = gateway().authorize(fixture().declinedCommand());

        assertInstanceOf(
                PaymentAuthorizationResult.Declined.class, result);
    }
}
~~~

Providers Alpha and Beta have test subclasses extending the contract suite, supplying their own adapter and fixtures. Run the suite at two levels:

1. **Adapter unit/contract tests:** use a fake SDK client to verify mapping, idempotency forwarding, exception translation, and amount conversion.
2. **Provider sandbox contract tests:** call the real sandbox to verify provider behavior, webhooks, retries, action flows, and actual limits.

Fakes do not prove a real provider obeys the contract. Sandboxes also do not prove every production scenario; document assumptions and re-verify periodically.

## 11. Testing provider-specific differences and failure modes

Beyond the shared contract suite, each adapter must test its specific details:

~~~java
@Test
void alphaTimeoutAfterSubmissionIsOutcomeUnknown() {
    when(client.authorize(anyLong(), anyString(), anyString(),
            anyString(), anyString()))
            .thenThrow(new AlphaTimeoutException("response timed out"));

    var adapter = new ProviderAlphaPaymentAdapter(
            client, reference -> "provider-token");

    assertThrows(
            PaymentOutcomeUnknownException.class,
            () -> adapter.authorize(command));
}
~~~

~~~java
@Test
void betaMapsProviderDeclineToStableReason() {
    when(client.reserve(any(BigDecimal.class), anyString(), anyString(), anyString()))
            .thenReturn(BetaResponse.rejected("BALANCE_TOO_LOW"));

    var result = new ProviderBetaPaymentAdapter(
            client, reference -> "provider-token").authorize(command);

    var declined = assertInstanceOf(
            PaymentAuthorizationResult.Declined.class, result);
    assertEquals(DeclineReason.INSUFFICIENT_FUNDS, declined.reason());
}
~~~

Also add tests for unsupported currencies; rounding/precision and amount limits; expired or differently scoped idempotency keys; duplicate webhooks and invalid-signature webhooks; non-terminal provider statuses; rate limits, pre-send timeouts, and post-send timeouts; and unsupported capabilities failing clearly.

## 12. Webhooks and external identifiers must not leak into Domain

A webhook is another inbound adapter. It must verify signatures, enforce timestamp/replay policies, parse provider events, and translate them into neutral commands/events. Never let the Domain receive `AlphaPaymentSucceededEvent`.

Use internal payment IDs in business logic; store mappings to provider accounts/references in integration persistence. When switching providers, old references are still needed to reconcile historical transactions. Never assume the new provider's IDs can replace old ones.

Webhooks can arrive duplicated or out of order. Deduplicate by event ID/provider scope, validate valid transitions before applying changes, and protect transitions with versions/transactions. Never accept a webhook merely because the body says `payment_succeeded`; verify the source and cross-check payment/order/amount/currency.

## 13. Controlled provider replacement workflow

1. **Inventory contracts:** list the behaviors the Application actually uses, failure modes, idempotency, and capabilities.
2. **Capability assessment:** build a table comparing old/new providers; mark equivalent, conditional, or unsupported.
3. **Implement the adapter:** translate APIs, statuses, money, exceptions, and webhooks to existing ports.
4. **Run shared contract tests:** run the same suite against both old and new adapters.
5. **Run sandbox tests:** verify external behavior, callbacks, timeouts, and reconciliation.
6. **Prepare data mappings:** preserve internal IDs, map external references, handle pending and historical payments.
7. **Configure the Composition Root:** select the adapter via configuration with capability validation.
8. **Controlled canary:** route an eligible subset of transactions; monitor declines, timeouts, duplicates, latency, and reconciliation.
9. **Cut over and reconcile:** never submit the same charge command to both providers just to compare; reconcile in-flight transactions before switching over.
10. **Conditional rollback:** define which transactions continue being managed by the old provider; never swap adapters mid-flight for a pending authorization without an explicit procedure.

Swapping a provider is an integration change that affects live data and in-flight transactions. Choosing an adapter at startup is simple; **migrating external references, webhooks, and in-progress states is what requires an explicit plan**.

## 14. Anti-patterns to avoid

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Application calls SDK directly | Provider lock-in | Output port + adapter |
| Port mirrors provider API | Inner contract dictated by vendor | Define capabilities by business need |
| Mapping all errors to `Declined` | Masks timeouts/outages | Distinguish business outcomes and technical failures |
| Timeout generates a new idempotency key | Double charging | Keep key stable, query/reconcile |
| Adapter returns raw provider response | Leaks schema and sensitive data | Map to neutral models |
| Faking unsupported capabilities | False success reporting | Fail fast or expose separate capability |
| Testing only with mocks | Misses real provider differences | Sandbox contract/integration tests |
| Judging equivalence by status codes | Semantics differ | Test side effects and invariants |
| Sending one charge to two providers | Double charge | Canary by cohort, never dual-submit |
| Deleting old external IDs on migration | Loses reconciliation capability | Preserve mappings and history |

## 15. Review checklist

- [ ] Ports are owned by the Application and describe business capabilities.
- [ ] Domain/Application never import provider SDKs, DTOs, or exceptions.
- [ ] Each adapter maps amounts, currencies, statuses, declines, and actions to the same contract.
- [ ] Declines, unavailability, and unknown outcomes are distinguished.
- [ ] Idempotency keys are stable; different payloads with the same key are rejected.
- [ ] Capability gaps are declared and handled fail-fast.
- [ ] Provider-specific references are persisted at the integration boundary.
- [ ] Webhooks verify signatures, prevent replays/duplicates, and map to neutral events.
- [ ] Shared contract tests run against every adapter.
- [ ] Sandbox/integration tests cover timeouts, retries, webhooks, and reconciliation.
- [ ] Composition Root selects the adapter; Use Cases do not read config themselves.
- [ ] Plans exist for pending transactions, external IDs, canarying, rollback, and reconciliation.

## 16. Summary

Replacing a provider succeeds when the new adapter satisfies the **same behavioral contract that the Application relies upon**, not merely when it implements the same interface.

- Ports describe capabilities and business guarantees.
- Adapters translate provider-specific models, statuses, exceptions, and APIs.
- Contract tests verify shared behavior; sandbox tests verify real integration.
- Capability gaps must be declared, never faked as success.
- Idempotency, webhooks, timeouts, and unknown outcomes require clear semantics.
- The Composition Root selects the adapter; a migration plan protects in-flight transactions and historical references.

Final review question: **"If we swap the adapter today, will the Use Case receive identical outcomes and guarantees in success, decline, retry, timeout, and duplicate-webhook scenarios; and if the new provider lacks a capability, will the system detect it before enabling workflows that depend on it?"** Contract tests and a capability assessment must answer both parts.
