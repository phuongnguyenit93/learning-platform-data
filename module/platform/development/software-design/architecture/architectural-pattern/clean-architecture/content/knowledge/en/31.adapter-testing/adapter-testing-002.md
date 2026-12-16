# Testing Mapping Between External Data and Application Models

## 1. Why does mapping need dedicated testing?

In Clean Architecture, adapters translate data from an external protocol or provider into models owned by the application. In the reverse direction, adapters translate internal commands into requests understood by external systems. Incorrect mapping can cause a use case to receive the wrong status, amount, timestamp, or identifier even when the HTTP call succeeds.

For example, a payment gateway returns:

```json
{
  "charge_id": "ch-42",
  "state": "captured",
  "amount_minor": 1234,
  "currency_code": "USD",
  "updated_at": "2026-11-20T17:30:00+07:00"
}
```

The application needs to interpret this as a captured charge, an amount of 12.34 USD, and the corresponding UTC instant. Capture does not necessarily mean settlement (final clearing); if both milestones matter to the product, the internal model must distinguish them. If the adapter mistakenly maps `captured` to `PENDING`, drops the timezone, or treats `1234` as `1,234 USD`, the use case will make the wrong decision.

Mapping tests focus on these questions:

- Are external fields assigned to the right internal fields?
- Are external enums/status strings translated with the right semantics?
- Are units, precision, timezones, and nulls handled properly?
- Are unknown external values explicitly rejected or silently defaulted?
- Are internal requests converted accurately into the vendor's schema and units?

A mapper should be a pure component that is easy to test with in-memory objects. Testing a mapper does not require a Spring context, an HTTP server, or a database.

## 2. Mapping belongs to the adapter; internal models belong to application/domain

The application defines contracts in the product's language. Adapters are allowed to know the provider's schema, SDK, and enums.

```mermaid
flowchart LR
    EXT["Payment provider response"] --> DTO["External DTO"]
    DTO --> MAP["Adapter mapper"]
    MAP --> APP["Application result model"]
    APP --> UC["Use case"]
    UC --> PORT["Application output port"]
    PORT --> AD["Payment adapter"]
    AD --> REQMAP["Request mapper"]
    REQMAP --> REQ["Provider request"]
    REQ --> EXT2["Payment provider"]
```

The Dependency Rule still points inward:

- The application owns the output port and result models.
- The adapter implements the port and converts the data.
- Vendor DTOs, enums, and exceptions do not enter the application or domain.
- The presenter/API adapter converts the use case result into an internal HTTP response.

Never use a vendor response directly as an application result, even when the two structures currently look identical. Current similarity does not mean the two models share the same owner or the same lifecycle.

## 3. Define the mapping contract before writing the mapper

Suppose the application supports three payment statuses:

| Provider state | Application status | Meaning |
| --- | --- | --- |
| `captured` | `CAPTURED` | Provider confirms the funds have been captured |
| `declined` | `DECLINED` | Transaction was declined |
| `processing` | `PENDING` | Transaction is currently being processed |
| Any other value | Mapping error | No approved semantics yet |

Do not map every unfamiliar state to `PENDING`. A new state could be `refunded`, `reversed`, or `partially_captured`; assigning a default hides contract changes and can corrupt balances.

Monetary units must also be explicitly specified. The provider uses minor units (cents, etc.) as integers; the application uses a decimal amount paired with a currency. The number of decimal places depends on the currency—for instance, USD has two decimal places whereas JPY has no fractional digits under standard currency rules.

Timestamps with an offset must be converted into an absolute point in time (`Instant`). Never drop the offset or interpret the timestamp in the server's local timezone.

## 4. Internal models owned by the application

The types below form the internal contract and carry neither provider names nor provider fields.

```java
// application/payment/PaymentStatus.java
package vn.edu.learning.application.payment;

public enum PaymentStatus {
    PENDING,
    CAPTURED,
    DECLINED
}
```

```java
// application/payment/PaymentReference.java
package vn.edu.learning.application.payment;

public record PaymentReference(String value) {
    public PaymentReference {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Payment reference is required");
        }
    }
}
```

```java
// application/payment/Money.java
package vn.edu.learning.application.payment;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0 || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid monetary amount");
        }
        try {
            amount = amount.setScale(scale, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                    "Amount has more precision than currency allows", ex);
        }
    }

}
```

`Money` normalizes scale according to the currency and rejects implicit rounding. For example, `12.340 USD` is normalized to `12.34`; `12.345 USD` is rejected instead of being rounded automatically. Rounding rules, if required by the business, must be decided explicitly in an appropriate policy.

This example assumes the provider uses the same number of minor-unit digits as Java's ISO currency metadata. Some providers have exceptions or custom rules for specific currencies; in those cases, the adapter must use an exponent table matching the confirmed provider contract and test that mapping table. Never assume every API follows the same convention.

```java
// application/payment/PaymentResult.java
package vn.edu.learning.application.payment;

import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public record PaymentResult(
        PaymentReference reference,
        PaymentStatus status,
        Money amount,
        Optional<Instant> updatedAt) {
    public PaymentResult {
        Objects.requireNonNull(reference);
        Objects.requireNonNull(status);
        Objects.requireNonNull(amount);
        updatedAt = updatedAt == null ? Optional.empty() : updatedAt;
    }
}
```

```java
// application/payment/PaymentCommand.java
package vn.edu.learning.application.payment;

import java.util.Objects;

public record PaymentCommand(String orderReference, Money amount) {
    public PaymentCommand {
        if (orderReference == null || orderReference.isBlank()) {
            throw new IllegalArgumentException("Order reference is required");
        }
        Objects.requireNonNull(amount);
    }
}
```

```java
// application/payment/PaymentGateway.java
package vn.edu.learning.application.payment;

public interface PaymentGateway {
    PaymentResult charge(PaymentCommand command);
}
```

The output port uses `Money`, `PaymentStatus`, and `PaymentResult`. There are no HTTP statuses, JSON nodes, SDK responses, or provider enums in the contract.

## 5. External DTOs and adapter mapping errors

Example DTO holding the structure the adapter deserializes from the provider:

```java
// adapters/payment/acme/AcmeChargeResponse.java
package vn.edu.learning.adapters.payment.acme;

public record AcmeChargeResponse(
        String chargeId,
        String state,
        long amountMinor,
        String currencyCode,
        String updatedAt) {}
```

Java field names may differ from wire JSON field names (`charge_id`, `amount_minor`); Jackson annotations or naming strategies, if used, live solely inside the adapter. The DTO must not be reused as an application model.

```java
// adapters/payment/acme/ProviderMappingException.java
package vn.edu.learning.adapters.payment.acme;

public final class ProviderMappingException extends RuntimeException {
    public ProviderMappingException(String message) {
        super(message);
    }

    public ProviderMappingException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

A mapping exception indicates that an external response cannot be converted into the internal contract. The adapter or integration orchestration decides whether to quarantine, retry, alert, or return an integration error. Never let vendor exceptions flow into the domain.

## 6. Bidirectional mapper

A mapper should expose clear functions for each direction:

- `toApplicationResult`: provider response → application result.
- `toProviderRequest`: application command → provider request.

```java
// adapters/payment/acme/AcmeChargeRequest.java
package vn.edu.learning.adapters.payment.acme;

public record AcmeChargeRequest(
        String merchantOrderReference,
        long amountMinor,
        String currencyCode) {}
```

```java
// adapters/payment/acme/AcmePaymentMapper.java
package vn.edu.learning.adapters.payment.acme;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.Currency;
import java.util.Optional;
import vn.edu.learning.application.payment.*;

public final class AcmePaymentMapper {
    public AcmeChargeRequest toProviderRequest(PaymentCommand command) {
        Currency currency = command.amount().currency();
        int scale = providerFractionDigits(currency);
        long amountMinor;
        try {
            amountMinor = command.amount().amount()
                    .movePointRight(scale).longValueExact();
        } catch (ArithmeticException ex) {
            throw new ProviderMappingException(
                    "Amount cannot be represented in provider minor units", ex);
        }
        return new AcmeChargeRequest(
                command.orderReference(),
                amountMinor,
                currency.getCurrencyCode());
    }

    public PaymentResult toApplicationResult(AcmeChargeResponse response) {
        if (response == null) {
            throw new ProviderMappingException("Provider response is missing");
        }

        PaymentReference reference = new PaymentReference(
                required(response.chargeId(), "chargeId"));
        PaymentStatus status = mapStatus(response.state());
        Currency currency = mapCurrency(response.currencyCode());
        int scale = providerFractionDigits(currency);
        if (response.amountMinor() <= 0 || scale < 0) {
            throw new ProviderMappingException("Invalid provider amount");
        }

        Money amount;
        try {
            amount = new Money(
                    BigDecimal.valueOf(response.amountMinor(), scale),
                    currency);
        } catch (IllegalArgumentException ex) {
            throw new ProviderMappingException(
                    "Provider amount cannot be represented", ex);
        }

        Optional<Instant> updatedAt = parseTimestamp(response.updatedAt());
        return new PaymentResult(reference, status, amount, updatedAt);
    }

    private static PaymentStatus mapStatus(String state) {
        if (state == null) {
            throw new ProviderMappingException("Provider state is missing");
        }
        return switch (state) {
            case "captured" -> PaymentStatus.CAPTURED;
            case "declined" -> PaymentStatus.DECLINED;
            case "processing" -> PaymentStatus.PENDING;
            default -> throw new ProviderMappingException(
                    "Unsupported provider state");
        };
    }

    private static Currency mapCurrency(String code) {
        try {
            if (code == null || code.isBlank()) {
                throw new IllegalArgumentException("Missing currency");
            }
            return Currency.getInstance(code);
        } catch (IllegalArgumentException ex) {
            throw new ProviderMappingException(
                    "Unsupported provider currency", ex);
        }
    }

    private static int providerFractionDigits(Currency currency) {
        // Replace with the provider's documented currency-exponent table
        // when its minor-unit rules differ from ISO currency metadata.
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new ProviderMappingException(
                    "Provider currency exponent is not defined");
        }
        return scale;
    }

    private static Optional<Instant> parseTimestamp(String value) {
        if (value == null || value.isBlank()) {
            return Optional.empty();
        }
        try {
            return Optional.of(OffsetDateTime.parse(value).toInstant());
        } catch (DateTimeParseException ex) {
            throw new ProviderMappingException(
                    "Invalid provider timestamp", ex);
        }
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new ProviderMappingException(
                    "Required provider field is missing: " + field);
        }
        return value;
    }
}
```

The mapper only translates data and validates representability. It does not decide whether to issue a refund, recognize revenue, or allow further ordering; those are application/domain policies. For a new state, the mapper fails explicitly rather than guessing.

## 7. Adapter implementing the output port

The adapter calls the external client and then translates the response before returning it to the application:

```java
// adapters/payment/acme/AcmeClient.java
package vn.edu.learning.adapters.payment.acme;

public interface AcmeClient {
    AcmeChargeResponse charge(AcmeChargeRequest request);
}
```

```java
// adapters/payment/acme/AcmePaymentAdapter.java
package vn.edu.learning.adapters.payment.acme;

import java.util.Objects;
import vn.edu.learning.application.payment.*;

public final class AcmePaymentAdapter implements PaymentGateway {
    private final AcmeClient client;
    private final AcmePaymentMapper mapper;

    public AcmePaymentAdapter(AcmeClient client, AcmePaymentMapper mapper) {
        this.client = Objects.requireNonNull(client);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public PaymentResult charge(PaymentCommand command) {
        AcmeChargeRequest request = mapper.toProviderRequest(command);
        AcmeChargeResponse response = client.charge(request);
        return mapper.toApplicationResult(response);
    }
}
```

`AcmeClient` is an adapter wrapper/client that may wrap an SDK or HTTP client. The composition root wires `AcmePaymentAdapter` to `PaymentGateway`. The use case only knows about `PaymentGateway` and `PaymentResult`.

## 8. Testing the mapper with JUnit

Because the mapper is pure transformation logic, it can be tested directly without mocking an HTTP client or booting a framework.

### 8.1. Testing status, amount, and timezone

```java
// test/adapters/payment/acme/AcmePaymentMapperTest.java
package vn.edu.learning.adapters.payment.acme;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import org.junit.jupiter.api.Test;
import vn.edu.learning.application.payment.*;

class AcmePaymentMapperTest {
    private final AcmePaymentMapper mapper = new AcmePaymentMapper();

    @Test
    void mapsCapturedPaymentAndConvertsOffsetToInstant() {
        var response = new AcmeChargeResponse(
                "ch-42",
                "captured",
                1234,
                "USD",
                "2026-11-20T17:30:00+07:00");

        PaymentResult result = mapper.toApplicationResult(response);

        assertEquals(new PaymentReference("ch-42"), result.reference());
        assertEquals(PaymentStatus.CAPTURED, result.status());
        assertEquals(
                new Money(new BigDecimal("12.34"), Currency.getInstance("USD")),
                result.amount());
        assertEquals(
                Instant.parse("2026-11-20T10:30:00Z"),
                result.updatedAt().orElseThrow());
    }

    @Test
    void mapsDeclinedWithoutAssumingItIsPending() {
        var response = new AcmeChargeResponse(
                "ch-43", "declined", 500, "USD", null);

        PaymentResult result = mapper.toApplicationResult(response);

        assertEquals(PaymentStatus.DECLINED, result.status());
        assertTrue(result.updatedAt().isEmpty());
    }

    @Test
    void mapsCurrencyWithoutFractionDigits() {
        var response = new AcmeChargeResponse(
                "ch-jpy", "captured", 500, "JPY", null);

        PaymentResult result = mapper.toApplicationResult(response);

        assertEquals(
                new Money(new BigDecimal("500"), Currency.getInstance("JPY")),
                result.amount());
    }
}
```

### 8.2. Testing unknown values and invalid data

```java
// test/adapters/payment/acme/AcmePaymentMapperRejectsInvalidDataTest.java
package vn.edu.learning.adapters.payment.acme;

import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AcmePaymentMapperRejectsInvalidDataTest {
    private final AcmePaymentMapper mapper = new AcmePaymentMapper();

    @Test
    void rejectsUnknownProviderState() {
        var response = new AcmeChargeResponse(
                "ch-44", "reversed", 500, "USD", null);

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }

    @Test
    void rejectsUnsupportedCurrency() {
        var response = new AcmeChargeResponse(
                "ch-45", "captured", 500, "ZZZ", null);

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }

    @Test
    void rejectsMalformedTimestamp() {
        var response = new AcmeChargeResponse(
                "ch-46", "captured", 500, "USD", "yesterday");

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }

    @Test
    void rejectsMissingProviderReference() {
        var response = new AcmeChargeResponse(
                " ", "captured", 500, "USD", null);

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }

    @Test
    void rejectsNonPositiveProviderAmount() {
        var response = new AcmeChargeResponse(
                "ch-47", "captured", 0, "USD", null);

        assertThrows(
                ProviderMappingException.class,
                () -> mapper.toApplicationResult(response));
    }
}
```

An unknown state, currency, timestamp, or reference must cause mapping to fail; never silently assign a default status or timestamp.

### 8.3. Testing the request direction and precision

```java
// test/adapters/payment/acme/AcmePaymentRequestMapperTest.java
package vn.edu.learning.adapters.payment.acme;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;
import vn.edu.learning.application.payment.*;

class AcmePaymentRequestMapperTest {
    private final AcmePaymentMapper mapper = new AcmePaymentMapper();

    @Test
    void mapsApplicationAmountToProviderMinorUnits() {
        var command = new PaymentCommand(
                "order-100",
                new Money(new BigDecimal("12.34"), Currency.getInstance("USD")));

        AcmeChargeRequest request = mapper.toProviderRequest(command);

        assertEquals("order-100", request.merchantOrderReference());
        assertEquals(1234L, request.amountMinor());
        assertEquals("USD", request.currencyCode());
    }

    @Test
    void supportsCurrencyWithoutFractionDigits() {
        var command = new PaymentCommand(
                "order-jpy",
                new Money(new BigDecimal("500"), Currency.getInstance("JPY")));

        assertEquals(500L, mapper.toProviderRequest(command).amountMinor());
    }

    @Test
    void moneyRejectsImplicitRounding() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Money(
                        new BigDecimal("12.345"),
                        Currency.getInstance("USD")));
    }
}
```

The request-direction tests verify that the application amount is converted to minor units accurately. The JPY test ensures we do not assume every currency has two decimal places.

## 9. Mapping test matrix

| Category | Cases to test | Expectation |
| --- | --- | --- |
| Field mapping | Provider ID → `PaymentReference` | Exact value, no confusion between external ID and order ID |
| Enum | `captured`/`declined`/`processing` | Correct internal status |
| Unknown enum | Unsupported `reversed`/`refunded` | Mapping error, no default |
| Money | USD minor units, JPY zero fraction | Accurate decimal and currency |
| Precision | Amount exceeding fraction digits | Rejected, no implicit rounding |
| Time | Timestamp with offset | Accurate `Instant` |
| Optional | Missing timestamp | `Optional.empty` per contract |
| Malformed | Invalid timestamp/currency/ID | Categorized mapping error |
| Outbound | Application command → provider request | Correct fields, currency code, and minor units |
| Versioning | Old/new payload schemas | Compatible mapping or explicit rejection |

Do not test only the happy path. The most dangerous mapping bugs usually appear at boundary values, new enums, nulls, precision, timezones, and renamed/repurposed fields.

## 10. Contract and integration tests at the adapter level

Unit testing the mapper does not prove the real provider is sending the expected schema. Supplement with:

- **Contract tests:** fixtures from documentation or the provider sandbox confirm the decoder reads the right fields, enums, and versions.
- **Adapter integration tests:** a fake HTTP server or sandbox verifies request paths, headers, serialization, response parsing, and status handling.
- **Port contract tests:** verify the adapter delivers consistent semantics for `PaymentGateway`.
- **Fault tests:** timeouts, 429, 5xx, malformed responses, and retry behavior.

If the provider replaces `captured` with a new status, contract tests must detect it before the data reaches the use case. Do not turn every HTTP error into a mapping error: timeouts/429/5xx are communication or operational errors, whereas a parseable response containing an unsupported status is a contract mapping error.

## 11. Common anti-patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Using vendor DTOs in the application | Core depends on external schema | Map to application models |
| Mapping unknown enums to a default | Hides semantic changes | Use an allowlist and fail explicitly |
| Dropping timezone when parsing | Wrong business timestamp | Convert offset timestamps to `Instant` |
| Assuming minor units always have two digits | Breaks currencies like JPY | Rely on currency fraction digits |
| Using `double` for money | Floating-point precision errors | Use `BigDecimal` and explicit scale rules |
| Implicit rounding inside the mapper | Unauthorized change to monetary amounts | Reject invalid precision or invoke an explicit rounding policy |
| Mixing mapping with business policy | Adapter makes business decisions | Mapper translates; use case/domain decides |
| Testing mapper only with mocks | Fails to verify actual conversion logic | Construct real DTOs and models |
| Testing only happy path | Misses unknown/null/boundary cases | Add negative and edge cases |
| Substituting mapper tests for contract tests | Fails to detect provider drift | Add fixture/contract/integration tests |

## 12. Implementation workflow

1. Read the external contract and identify semantics, units, timezones, nullability, and versioning.
2. Define vendor-independent application models.
3. Build a mapping table for fields, enums, and unsupported values.
4. Write pure mappers for inbound and outbound directions.
5. Handle unknown values, precision, timestamps, and data errors explicitly.
6. Write unit tests for happy paths, boundaries, and malformed inputs.
7. Write contract/integration tests for serialization and provider behavior.
8. Wire the adapter to the output port via the composition root.
9. Monitor mapping failures and schema drift in production.

## 13. Conclusion

Mapping tests ensure external data is translated accurately into application models and internal requests are converted properly into the provider's contract. The application owns neutral models; the adapter owns vendor DTOs, mappers, and vendor-specific errors. Mapper tests should verify fields, enums, currencies, precision, timezones, optional/null values, and unsupported values using real objects.

Unit tests verify conversion logic; contract/integration tests verify schemas and real communication. Never map unknown values to defaults, implicitly round monetary amounts, or drop timezones. Keep business decisions in the use case and domain so provider changes never alter internal language.

**Self-assessment question:** When a provider renames a field, adds a status, or changes how amounts or timestamps are represented, do your tests pinpoint the exact mapping that needs updating without forcing the application or domain to depend on the new schema? If yes, the adapter is protecting the boundary properly.
