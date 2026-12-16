# Adding a CLI or Swapping a Payment Provider and Verifying Change Scope

## 1. Scenario

A course registration application currently collects payments through AcmePay. The team has two independent requirements:

- Add a CLI so operations can run charge commands or inspect results without calling an HTTP endpoint.
- Replace AcmePay with NorthPay due to contract and cost changes.

The question of this case study: **which parts of the codebase does each requirement change?** With Clean Architecture, adding a new way into the system changes an inbound adapter; replacing an external service changes an outbound adapter. Both should reuse the same application contract as long as the business policy does not change.

This lesson belongs to the **Practical Case Study** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module applies Clean Architecture to separate business policy from UI, database, and frameworks according to the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests.

## 2. Start from the Application Contract

Application needs a payment capability expressed in the system's language, not the provider's API. The domain represents money in minor units to avoid floating-point errors:

```java
// domain/Money.java
package com.acme.learning.payment.domain;

import java.util.Objects;

public record Money(long minorUnits, String currency) {
    public Money {
        if (minorUnits <= 0) {
            throw new IllegalArgumentException("AMOUNT_MUST_BE_POSITIVE");
        }
        Objects.requireNonNull(currency);
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("INVALID_CURRENCY");
        }
    }
}
```

`minorUnits` must match each currency's exponent rather than assuming every currency has two decimal places. For example, 1250 minor units is 12.50 USD, whereas 1250 JPY is 1250 yen. In a real system, currency metadata/domain policy determines scale; the adapter simply passes that representation accurately to the provider.

Application owns internal statuses and the output port:

```java
// application/model/PaymentStatus.java
package com.acme.learning.payment.application.model;

public enum PaymentStatus {
    APPROVED, DECLINED, UNKNOWN
}
```

```java
// application/port/out/PaymentRequest.java
package com.acme.learning.payment.application.port.out;

import com.acme.learning.payment.domain.Money;

public record PaymentRequest(
    String orderId,
    Money amount,
    String idempotencyKey
) {}
```

```java
// application/port/out/PaymentOutcome.java
package com.acme.learning.payment.application.port.out;

import com.acme.learning.payment.application.model.PaymentStatus;

public record PaymentOutcome(
    PaymentStatus status,
    String providerReference
) {}
```

```java
// application/port/out/PaymentGateway.java
package com.acme.learning.payment.application.port.out;

public interface PaymentGateway {
    PaymentOutcome capture(PaymentRequest request);
}
```

`UNKNOWN` means the outcome from the provider could not be determined, such as a request timeout after the provider may have processed it. Never treat `UNKNOWN` as `DECLINED` and never generate a new idempotency key to retry. Keep the business key and reconcile the status before deciding the next action.

Use case input port:

```java
// application/port/in/CapturePaymentCommand.java
package com.acme.learning.payment.application.port.in;

import com.acme.learning.payment.domain.Money;

public record CapturePaymentCommand(
    String orderId,
    Money amount,
    String idempotencyKey
) {}
```

```java
// application/port/in/CapturePaymentResult.java
package com.acme.learning.payment.application.port.in;

import com.acme.learning.payment.application.model.PaymentStatus;

public record CapturePaymentResult(
    PaymentStatus status,
    String providerReference
) {}
```

```java
// application/port/in/CapturePaymentUseCase.java
package com.acme.learning.payment.application.port.in;

public interface CapturePaymentUseCase {
    CapturePaymentResult execute(CapturePaymentCommand command);
}
```

The use case coordinates the two contracts:

```java
// application/CapturePaymentService.java
package com.acme.learning.payment.application;

import com.acme.learning.payment.application.port.in.*;
import com.acme.learning.payment.application.port.out.*;
import java.util.Objects;

public final class CapturePaymentService implements CapturePaymentUseCase {
    private final PaymentGateway gateway;

    public CapturePaymentService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    @Override
    public CapturePaymentResult execute(CapturePaymentCommand command) {
        var request = new PaymentRequest(
            command.orderId(),
            command.amount(),
            command.idempotencyKey()
        );
        var outcome = gateway.capture(request);
        return new CapturePaymentResult(
            outcome.status(),
            outcome.providerReference()
        );
    }
}
```

The use case does not import the AcmePay SDK, NorthPay SDK, HTTP controller, or CLI framework. It only knows the application's input/output contracts.

## 3. Swap the Provider via an Outbound Adapter

The current adapter translates the internal contract to the AcmePay API:

```java
// adapter/out/acme/AcmePayAdapter.java
package com.acme.learning.payment.adapter.out.acme;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.out.*;
import com.acme.pay.acme.AcmeClient;
import com.acme.pay.acme.AcmeCaptureRequest;

public final class AcmePayAdapter implements PaymentGateway {
    private final AcmeClient client;

    public AcmePayAdapter(AcmeClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome capture(PaymentRequest request) {
        var response = client.capture(new AcmeCaptureRequest(
            request.orderId(),
            request.amount().minorUnits(),
            request.amount().currency(),
            request.idempotencyKey()
        ));

        var status = switch (response.status()) {
            case "succeeded" -> PaymentStatus.APPROVED;
            case "card_declined" -> PaymentStatus.DECLINED;
            case "processing" -> PaymentStatus.UNKNOWN;
            default -> throw new IllegalStateException(
                "Unsupported AcmePay status: " + response.status()
            );
        };
        return new PaymentOutcome(status, response.chargeId());
    }
}
```

When switching to NorthPay, add a new adapter to translate the internal contract to the new API:

```java
// adapter/out/northpay/NorthPayAdapter.java
package com.acme.learning.payment.adapter.out.northpay;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.out.*;
import com.acme.pay.north.NorthPayClient;
import com.acme.pay.north.DebitRequest;

public final class NorthPayAdapter implements PaymentGateway {
    private final NorthPayClient client;

    public NorthPayAdapter(NorthPayClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome capture(PaymentRequest request) {
        var response = client.debit(new DebitRequest(
            request.orderId(),
            request.amount().minorUnits(),
            request.amount().currency(),
            request.idempotencyKey()
        ));

        var status = switch (response.statusCode()) {
            case "ACCEPTED" -> PaymentStatus.APPROVED;
            case "REJECTED" -> PaymentStatus.DECLINED;
            case "PENDING" -> PaymentStatus.UNKNOWN;
            default -> throw new IllegalStateException(
                "Unsupported NorthPay status: " + response.statusCode()
            );
        };
        return new PaymentOutcome(status, response.transactionReference());
    }
}
```

The two SDKs may differ in field names, statuses, errors, and retry semantics. The adapter translates those differences. Do not rename `PaymentStatus` to match NorthPay's enum; if the provider introduces a new state, determine its business meaning before mapping.

When swapping providers, check:

- **Amount:** currency units and exponents must match. For example, 1250 minor units is 12.50 USD; never convert through `double`.
- **Idempotency:** the same business operation preserves the same key across retries and cutover.
- **Status mapping:** distinguish approved, declined, and unknown outcomes.
- **Timeout:** a timeout does not prove the provider did not charge; query/reconcile by key or provider reference.
- **Error mapping:** SDK exceptions and error codes must not leak into application.
- **Webhook:** if callbacks exist, verify signatures and guard against duplicate processing in the inbound adapter.
- **Configuration/secrets:** endpoints, credentials, and provider switches do not belong in the domain.

## 4. Add a CLI via an Inbound Adapter

A CLI is another way to invoke the same input port. No separate use case is needed if the business behavior is still capturing payment just like the HTTP flow.

Example command:

```text
capture-payment order-42 1250 USD order-42-capture-v1
```

The adapter parses arguments and calls the input port:

```java
// adapter/in/cli/CapturePaymentCli.java
package com.acme.learning.payment.adapter.in.cli;

import com.acme.learning.payment.application.port.in.*;
import com.acme.learning.payment.domain.Money;
import java.util.Objects;

public final class CapturePaymentCli {
    private final CapturePaymentUseCase useCase;

    public CapturePaymentCli(CapturePaymentUseCase useCase) {
        this.useCase = Objects.requireNonNull(useCase);
    }

    public CapturePaymentResult run(String[] args) {
        if (args.length != 5 || !"capture-payment".equals(args[0])) {
            throw new IllegalArgumentException(
                "Usage: capture-payment <order-id> <minor-units> <currency> <idempotency-key>"
            );
        }

        var command = new CapturePaymentCommand(
            args[1],
            new Money(Long.parseLong(args[2]), args[3]),
            args[4]
        );
        return useCase.execute(command);
    }
}
```

The CLI only performs parsing and output presentation. It does not call `NorthPayClient`, calculate amounts itself, or contain payment rules. The HTTP controller, if present, continues calling the same `CapturePaymentUseCase`.

## 5. Wire Everything at the Composition Root

The Composition Root is where both the use case and concrete implementations are known. When swapping providers, change the binding here:

```java
// bootstrap/PaymentConfiguration.java — selecting NorthPay
PaymentGateway gateway = new NorthPayAdapter(northPayClient);
CapturePaymentUseCase useCase = new CapturePaymentService(gateway);
CapturePaymentCli cli = new CapturePaymentCli(useCase);
```

Before switching, the binding may have been:

```java
PaymentGateway gateway = new AcmePayAdapter(acmeClient);
```

The provider can be selected via deployment configuration or a feature flag read in the Composition Root. Never let the use case inspect `providerName` and instantiate an SDK itself. Never call both providers for the same capture to "compare results"; that executes two charge side effects.

If switching providers while transactions are still in flight, define how to look up old transactions, preserve idempotency keys, reconcile `UNKNOWN` outcomes, and schedule traffic cutover. Never automatically route an indeterminate transaction to the new provider, as that risks a double charge.

## 6. Inspect the Scope of Code Changes

| Requirement | Must Add or Modify | Remains Unchanged If Contract Holds |
| --- | --- | --- |
| Add CLI | Inbound CLI adapter, CLI entry point/Composition Root, parser, and CLI tests | Domain, input/output ports, use case, AcmePay adapter, HTTP adapter |
| Replace AcmePay with NorthPay | NorthPay adapter, client/configuration, Composition Root binding, adapter tests, secrets/deployment config | `Money`, input port, `PaymentGateway`, use case, CLI, HTTP contract |
| Change payment policy | Domain/application policy and business tests; may need to update ports if capabilities truly differ | Adapters unaffected by the new contract |

This is the expected scope when the requirement is strictly adding a transport or swapping a provider. If the new provider forces changes to business rules—such as supporting partial capture or separate authorization—that is an intentional contract/policy change requiring an ADR and dedicated tests.

```mermaid
flowchart TB
    subgraph Inbound["Inbound adapters"]
      HTTP["HTTP controller"]
      CLI["CLI adapter (new)"]
    end
    subgraph Core["Application and domain"]
      INPUT["CapturePaymentUseCase"]
      SERVICE["CapturePaymentService"]
      PORT["PaymentGateway port"]
    end
    subgraph Outbound["Outbound adapters"]
      ACME["AcmePayAdapter"]
      NORTH["NorthPayAdapter (new)"]
    end
    ROOT["Composition Root"]
    HTTP --> INPUT
    CLI --> INPUT
    INPUT --> SERVICE
    SERVICE --> PORT
    PORT -. implemented by .-> ACME
    PORT -. implemented by .-> NORTH
    ROOT -. selects one .-> ACME
    ROOT -. selects one .-> NORTH
```

Adding a CLI extends inbound adapters; swapping a provider extends/replaces an outbound adapter. Both meet at the application's contracts.

## 7. Tests Proving the Change Scope

### 7.1. Provider-Independent Use Case Test

Use a fake gateway to verify the request sent through the port and the returned result:

```java
package com.acme.learning.payment.application;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.in.*;
import com.acme.learning.payment.application.port.out.*;
import com.acme.learning.payment.domain.Money;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CapturePaymentServiceTest {
    @Test
    void forwardsApplicationRequestAndReturnsOutcome() {
        var captured = new AtomicReference<PaymentRequest>();
        PaymentGateway gateway = request -> {
            captured.set(request);
            return new PaymentOutcome(PaymentStatus.APPROVED, "provider-ref-9");
        };
        var service = new CapturePaymentService(gateway);

        var result = service.execute(new CapturePaymentCommand(
            "order-42",
            new Money(1250, "USD"),
            "order-42-capture-v1"
        ));

        assertEquals(PaymentStatus.APPROVED, result.status());
        assertEquals("provider-ref-9", result.providerReference());
        assertEquals("order-42", captured.get().orderId());
        assertEquals(1250, captured.get().amount().minorUnits());
        assertEquals("USD", captured.get().amount().currency());
        assertEquals("order-42-capture-v1", captured.get().idempotencyKey());
    }
}
```

This test does not change when migrating from AcmePay to NorthPay. That is proof that the use case depends on internal contracts rather than an SDK.

### 7.2. CLI Test Verifies Only Parsing and Input Port

```java
package com.acme.learning.payment.adapter.in.cli;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.in.*;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CapturePaymentCliTest {
    @Test
    void parsesArgumentsAndCallsUseCase() {
        var captured = new AtomicReference<CapturePaymentCommand>();
        CapturePaymentUseCase useCase = command -> {
            captured.set(command);
            return new CapturePaymentResult(PaymentStatus.APPROVED, "ref-1");
        };
        var cli = new CapturePaymentCli(useCase);

        var result = cli.run(new String[] {
            "capture-payment", "order-42", "1250", "USD", "key-42"
        });

        assertEquals(PaymentStatus.APPROVED, result.status());
        assertEquals("order-42", captured.get().orderId());
        assertEquals(1250, captured.get().amount().minorUnits());
        assertEquals("key-42", captured.get().idempotencyKey());
    }

    @Test
    void rejectsInvalidCommandShape() {
        var cli = new CapturePaymentCli(command ->
            new CapturePaymentResult(PaymentStatus.APPROVED, "ref-1")
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> cli.run(new String[] {"capture-payment", "order-42"})
        );
    }
}
```

### 7.3. Adapter Test Verifies NorthPay Mapping

A fake client verifies the request and status mapping of the new provider:

```java
package com.acme.learning.payment.adapter.out.northpay;

import com.acme.learning.payment.application.model.PaymentStatus;
import com.acme.learning.payment.application.port.out.PaymentRequest;
import com.acme.learning.payment.domain.Money;
import com.acme.pay.north.DebitRequest;
import com.acme.pay.north.DebitResponse;
import com.acme.pay.north.NorthPayClient;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class NorthPayAdapterTest {
    @Test
    void mapsInternalRequestAndPendingResponse() {
        var sent = new AtomicReference<DebitRequest>();
        NorthPayClient client = request -> {
            sent.set(request);
            return new DebitResponse("PENDING", "north-77");
        };
        var adapter = new NorthPayAdapter(client);

        var outcome = adapter.capture(new PaymentRequest(
            "order-42",
            new Money(1250, "USD"),
            "order-42-capture-v1"
        ));

        assertEquals(PaymentStatus.UNKNOWN, outcome.status());
        assertEquals("north-77", outcome.providerReference());
        assertEquals(1250, sent.get().amountMinor());
        assertEquals("USD", sent.get().currencyCode());
        assertEquals("order-42-capture-v1", sent.get().requestToken());
    }
}
```

`NorthPayClient`, `DebitRequest`, and `DebitResponse` are the corresponding SDK types inside the adapter. Add tests for `ACCEPTED` and `REJECTED`, as well as timeouts/unknown outcomes according to the SDK's actual semantics.

### 7.4. Architecture Test Prevents SDK Leaks into Core

```java
package com.acme.learning.payment.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.learning.payment",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class PaymentDependencyRulesTest {
    @ArchTest
    static final ArchRule core_does_not_depend_on_provider_adapters_or_sdks =
        noClasses()
            .that().resideInAnyPackage("..domain..", "..application..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..adapter..",
                "com.acme.pay.acme..",
                "com.acme.pay.north.."
            );
}
```

If adding a CLI breaks this test, the CLI may have been placed in `application` by mistake or core imported a framework. If swapping providers breaks this test, the new SDK may have leaked across the port.

## 8. Evaluate Results After Both Changes

After adding the CLI and switching to NorthPay, inspect the diff scope:

- Added an inbound CLI adapter and CLI tests.
- Added an outbound NorthPay adapter and mapping tests.
- Composition Root changed binding from `AcmePayAdapter` to `NorthPayAdapter`.
- Endpoint/secret configuration and transaction cutover plan updated.
- Domain, input port, `PaymentGateway`, and `CapturePaymentService` remained unchanged since payment semantics stayed the same.

Beyond automated tests, run sandbox/provider contract tests and verify reconciliation before switching live traffic. For transactions with unknown outcomes, reconcile by idempotency key/reference before retrying. Unit tests do not prove an external provider works properly in production.

## 9. Design Mistakes to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| CLI calls SDK directly | Two transports maintain separate payment logic | CLI calls the input port |
| Use case imports provider SDK | Swapping providers forces core edits | Translate SDK inside the outbound adapter |
| Renaming internal statuses to match provider | Application contract driven by vendor | Map to internal statuses |
| Using `double` for money | Rounding errors and precision drift | Use minor units or exact decimal |
| Retrying `UNKNOWN` with a new key | Risks double charging | Preserve idempotency key and reconcile |
| Calling old and new providers concurrently | Duplicate charge | Pick one authoritative provider per transaction |
| Testing only the use case | SDK mapping and webhooks may be broken | Test adapters and contracts/integration |
| Unclear Composition Root | Provider selection scattered in core | Centralize wiring and configuration |

## 10. Practical Workflow

1. Draw current dependencies and find where use cases call the CLI framework or payment SDK directly.
2. Define input ports and output ports using stable internal types.
3. Keep or write the AcmePay adapter to prove the current contract.
4. Add the NorthPay adapter and mapping tests without editing the use case.
5. Add the CLI inbound adapter calling the same input port; test argument parsing and input errors.
6. Switch binding at the Composition Root, configure secrets, and plan cutover.
7. Run unit, adapter, architecture, and provider contract tests.
8. Inspect the diff: core changes should appear only if business policy/contract genuinely changed.

**Conclusion:** Adding a CLI is an inbound adapter change; swapping a payment provider is an outbound adapter and Composition Root change. When ports accurately model application needs, these two changes have independent scopes and the use case can remain untouched. Test each boundary and review the actual diff to confirm the Dependency Rule limits change impact as designed.
