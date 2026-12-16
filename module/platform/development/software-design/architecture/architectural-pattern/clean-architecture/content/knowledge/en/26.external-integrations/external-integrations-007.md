# Contract Testing and Responding to Provider API Changes

## Learning Objectives

After this lesson, you will be able to:

- Explain API contracts between consumer and provider, as well as the role of contract tests.
- Place integration contracts in outer adapters and keep application/domain models independent of provider schemas.
- Detect compatible changes and breaking changes using schema diffs, consumer-driven contracts, and integration tests.
- Design error, timeout, retry, and idempotency handling when external APIs change or become unstable.
- Establish a controlled API upgrade process with observability and rollback capability.

In Clean Architecture, external systems are details at the edge. The application defines capabilities required by use cases via output ports; adapters implement those ports using HTTP, SDKs, message brokers, or other protocols. Contract tests help detect when an edge implementation no longer meets the application's expectations.

## 1. What is an integration contract?

An API contract describes how a consumer and provider exchange data and the meaning of that exchange. A contract typically includes:

- Endpoints, HTTP methods, headers, query parameters, and request structure.
- Data types, required fields, optional fields, date/time formats, and units of measure.
- Response structure, status codes, and error codes.
- Authentication mechanisms, rate limits, pagination, and idempotency rules.
- Business semantics: what a status means, what unit monetary values use, and which timezone timestamps follow.

For example, a shipping provider offers a quoting API. The consumer sends a postal code and weight, and the provider returns an amount, currency, and estimated transit time. If the provider changes the amount field from VND to minor units, the JSON may remain valid while the business result changes. Contract tests must protect both structure and critical data semantics.

Two contract perspectives are commonly used:

| Contract type | Who specifies expectations? | How it is verified |
|---|---|---|
| Provider-owned contract | The provider publishes a schema/API specification, such as OpenAPI | Verify that adapter requests/responses match the published schema and examples |
| Consumer-driven contract | The consumer publishes the specific interactions it actually needs | The provider verifies its implementation satisfies the consumer's interactions |

OpenAPI describes the API surface and is a strong baseline for detecting schema changes. Consumer-driven contracts such as Pact describe the concrete interactions a consumer depends on. The two approaches complement each other: schemas show how the API is published; consumer contracts show which behaviors the application truly relies on.

## 2. Placing external contracts in the adapter

The application must not depend on provider-specific DTOs, enums, or exceptions. It defines ports in the language of its use cases:

Place each public type in its own file under package `application.port.out`:

~~~java
package com.acme.shop.shipping.application.port.out;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.Currency;

public interface ShippingQuotePort {
    ShippingQuote quote(ShippingQuoteRequest request);
}

public record ShippingQuoteRequest(
    String postalCode,
    BigDecimal weightKg
) {}

public record ShippingQuote(
    BigDecimal amount,
    Currency currency,
    Duration estimatedTransit
) {}
~~~

The adapter translates the internal contract into the provider's schema and converts responses back. Provider-specific DTOs live in the adapter package:

~~~java
package com.acme.shop.shipping.adapter.out.provider;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;

record ProviderQuoteResponse(
    @JsonProperty("quote_id") String quoteId,
    BigDecimal amount,
    String currency,
    @JsonProperty("eta_days") int etaDays
) {}
~~~

The mapper translates the response into an application type:

~~~java
package com.acme.shop.shipping.adapter.out.provider;

import com.acme.shop.shipping.application.port.out.ShippingQuote;
import java.time.Duration;
import java.util.Currency;

final class ProviderQuoteMapper {
    ShippingQuote toApplication(ProviderQuoteResponse response) {
        if (response == null || response.amount() == null
                || response.amount().signum() < 0) {
            throw new ProviderContractException("Invalid quote amount");
        }
        if (response.currency() == null || response.currency().isBlank()) {
            throw new ProviderContractException("Missing quote currency");
        }
        if (response.etaDays() < 0) {
            throw new ProviderContractException("Invalid delivery estimate");
        }

        Currency currency;
        try {
            currency = Currency.getInstance(response.currency());
        } catch (IllegalArgumentException exception) {
            throw new ProviderContractException("Unsupported quote currency", exception);
        }

        return new ShippingQuote(
            response.amount(),
            currency,
            Duration.ofDays(response.etaDays())
        );
    }
}
~~~

`ProviderContractException` is an internal adapter error that can preserve the underlying cause for logging and diagnostics:

~~~java
package com.acme.shop.shipping.adapter.out.provider;

final class ProviderContractException extends RuntimeException {
    ProviderContractException(String message) {
        super(message);
    }

    ProviderContractException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

`ProviderQuoteResponse` and `ProviderQuoteMapper` belong to the adapter. The domain and application do not need to know whether the provider uses field names like `quote_id`, `eta_days`, or a specific SDK. When the provider changes its schema, update the adapter and contract tests; change the port or use cases only when the business meaning the application needs actually changes.

This is also the role of an anti-corruption layer: translating terminology, data types, and errors from an external model into the model owned by the system. Do not let provider enums, proprietary error codes, or SDK objects leak into entities and use cases.

## 3. Which API changes can break consumers?

Not every schema change carries the same risk. Evaluate changes according to how consumers actually use the API and the format's compatibility rules.

| Provider-side change | Risk to consumer | Handling approach |
|---|---|---|
| Adding an optional response field | Usually compatible if the consumer ignores unknown fields | Check serializer/deserializer and schema |
| Removing or renaming a used response field | Breaking change | Maintain aliases/transition period or release a new version |
| Changing a field's data type or unit | Structural or semantic breaking change | Do not coerce blindly; verify mapping and contract |
| Adding an enum value | Can break consumers using closed enums | Define how unknown values are handled |
| Adding a required request field | Can break older consumers | Add as optional first, provide a clear default, or release a new version |
| Changing error codes or status meanings | Can break error-handling flows | Update contract and error mapping |
| Changing auth scopes, audience, or required headers | Can cause all requests to be rejected | Check credential config and deploy in phases |
| Changing rate limits, pagination, or result ordering | Can break operational/business handling | Test limits, pagination, and real behavior |

A change is compatible only when existing consumers can still send requests and interpret responses with the exact intended meaning. Adding optional fields is usually compatible for tolerant-reader consumers, though not always: a strictly configured deserializer or generated client may reject unknown fields.

For enums, never assume the provider will never add new values. If a new status affects business decisions, the adapter must reject explicitly or map to an `UNKNOWN` state with defined safe behavior. Never silently treat an unknown status as success.

## 4. Designing contract tests for adapters

Contract tests should verify what the consumer depends on at the HTTP or protocol boundary. An adapter test can start an HTTP mock server, serve fixtures matching the contract, and verify the adapter produces the right application types.

The example below uses JUnit 5 and WireMock. Suppose the adapter is configured with the provider's base URI and uses `HttpClient` and Jackson `ObjectMapper`:

~~~java
package com.acme.shop.shipping.adapter.out.provider;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.shop.shipping.application.port.out.ShippingQuotePort;
import com.acme.shop.shipping.application.port.out.ShippingQuoteRequest;
import com.github.tomakehurst.wiremock.WireMockServer;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Currency;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

final class HttpShippingQuoteAdapterContractTest {
    private WireMockServer provider;
    private ShippingQuotePort quotes;

    @BeforeEach
    void setUp() {
        provider = new WireMockServer(options().dynamicPort());
        provider.start();

        quotes = new HttpShippingQuoteAdapter(
            HttpClient.newHttpClient(),
            new ObjectMapper(),
            URI.create(provider.baseUrl())
        );
    }

    @AfterEach
    void tearDown() {
        provider.stop();
    }

    @Test
    void mapsProviderResponseToApplicationContract() {
        provider.stubFor(get(urlPathEqualTo("/v1/quotes"))
            .withQueryParam("postal_code", equalTo("700000"))
            .withQueryParam("weight_kg", equalTo("1.5"))
            .willReturn(okJson("""
                {
                  "quote_id": "Q-17",
                  "amount": "125000",
                  "currency": "VND",
                  "eta_days": 2
                }
                """)));

        var quote = quotes.quote(
            new ShippingQuoteRequest(
                "700000",
                new BigDecimal("1.5")
            )
        );

        assertEquals(new BigDecimal("125000"), quote.amount());
        assertEquals(Currency.getInstance("VND"), quote.currency());
        assertEquals(Duration.ofDays(2), quote.estimatedTransit());

        provider.verify(getRequestedFor(urlPathEqualTo("/v1/quotes"))
            .withQueryParam("postal_code", equalTo("700000"))
            .withQueryParam("weight_kg", equalTo("1.5")));
    }
}
~~~

This test verifies the adapter calls the right endpoint, passes the right query parameters, and maps the provider fixture into the application result. Fixtures should be managed as part of the agreed contract. If the provider renames `eta_days` to `delivery_window` and the adapter can no longer read it, the test must fail before the change is released.

A mock server proves only that the adapter matches fixtures written by your team; it does not prove the real provider still honors the contract. Combine it with:

- OpenAPI/schema checks in the pipeline to catch structural changes.
- Consumer-driven contracts: the consumer publishes contracts for required interactions; the provider runs verification against its implementation before release.
- Selective integration or sandbox tests to verify auth, TLS, headers, and actual provider behavior.
- Mapper tests to check units, currencies, timezones, enums, and error codes.

Do not rely solely on a sandbox: environments can be unstable, data changes, and tests may incur fees. Mock contract tests should run continuously; sandbox checks should run selectively on a schedule or before major upgrades.

## 5. Consumer-driven contracts with Pact

Basic consumer-driven contract workflow:

1. The consumer writes a test for a specific interaction, such as requesting a quote with a valid postal code.
2. The test verifies the consumer handles the expected response and generates a contract artifact.
3. The contract is published to a Pact Broker or shared repository used by both parties.
4. The provider runs contract verification against its implementation.
5. The pipeline records which consumer/provider versions are compatible; deploy only combinations verified under release policies.

Contracts should describe required interactions rather than duplicating the entire provider API documentation. If the consumer only needs `amount`, `currency`, and `eta_days`, the contract should focus on those fields along with relevant statuses, headers, and conditions.

Provider verification tells the provider whether their changes break registered consumers. Conversely, consumer verification helps the team detect when the adapter no longer meets the contract. Both sides must participate; generating contract files without running verification provides no guarantee.

## 6. Handling errors and provider behavior changes

The adapter must distinguish protocol errors, transient errors, and business rejections:

| Situation | Example | Handling |
|---|---|---|
| Timeout or connection drop | Provider does not respond | Apply timeout, optionally retry per policy |
| HTTP 429 | Rate limit exceeded | Respect `Retry-After`, bound retries |
| HTTP 5xx | Provider outage | Bounded retry if operation is safe |
| HTTP 4xx due to request | Missing field or invalid data | Do not retry unconditionally; fix mapping/request |
| Business rejection code | Area not serviced | Map to appropriate business result/error |
| Malformed response schema | Missing currency or invalid amount | Reject response, log safely, alert |
| Unknown enum value | Provider adds a new status | Map to `UNKNOWN` with safe rules or reject explicitly |

Never turn provider errors into fake success results. If a quote cannot be fetched, the application should receive an error such as `ShippingProviderUnavailable` or an explicitly unknown interim result, depending on the use case contract. The UI can suggest retrying; the system should never default the price to 0 or use stale data without an explicit policy.

### Timeouts and retries

Every outbound request requires finite timeouts. Never leave threads or user requests waiting indefinitely. Retries are appropriate only for likely transient errors and operations safe to repeat:

- Use maximum attempt counts, exponential backoff, and jitter.
- Respect `Retry-After` on HTTP 429 or 503 if provided.
- Keep total retry time within the use case deadline.
- Do not retry 4xx errors caused by invalid data or permissions.
- Do not retry transaction-creating POST calls without an idempotency mechanism.

For example, GET quote queries can usually be retried with limits. A POST shipment-creation command could create duplicate shipments if resent after a timeout where the provider actually processed the first call. For state-mutating operations, use a stable idempotency key for the same business intent and require provider guarantees on key handling. If the provider does not support idempotency, use reconciliation or a status-check workflow before resending; never assume a timeout means the provider did not execute the request.

### Circuit breakers and fallbacks

A circuit breaker temporarily pauses calls to the provider when consecutive failures exceed a threshold, giving the system time to recover and preventing cascading load. After a wait period, a few probe requests test whether the provider is healthy again.

Fallbacks may be used only if the business permits them. For example, you might display the latest cached quote labeled as stale data, but never use an expired quote to confirm a shipment if live pricing is required. Specify data timestamps, age limits, and which actions are allowed under fallback.

## 7. Responding safely to a breaking change

When a provider announces an API change, follow this sequence:

1. **Gather changes:** obtain the new OpenAPI/schema, release notes, deprecation date, and sandbox environment.
2. **Diff contracts:** identify removed/renamed fields, data types, enums, statuses, auth, rate limits, and semantics.
3. **Identify affected consumers:** locate adapters, mappers, and use cases relying on those fields or behaviors.
4. **Update the adapter first:** add new DTOs/mappings or a new adapter version; keep the port stable if business meaning is unchanged.
5. **Run contract tests:** verify schemas, fixtures, consumer contracts, and provider verification if accessible.
6. **Test failures and operations:** timeouts, 429, 5xx, malformed responses, idempotency, and telemetry.
7. **Roll out in phases:** use sandbox, staging, canary, or feature flags appropriately; monitor errors and latency.
8. **Cut over and remove legacy code:** only after the new version is stable and the provider confirms the deprecation schedule.

If the provider supports two versions concurrently, the adapter can host two internal clients implementing the same output port. Never let two provider versions leak into the application. When semantics genuinely change—for example, the new provider charges by volumetric weight instead of actual weight—reevaluate domain policies and use case outcomes; in that case, changes may extend beyond the adapter.

## 8. Observing integrations to detect drift early

Contract tests catch many changes before release, yet live environments can still drift due to configuration, data, or provider incidents. Monitor at a minimum:

- Error rates by endpoint, HTTP status, and mapped error code.
- Timeouts, retry counts, circuit breaker states, and latency percentiles.
- Rate of unparseable responses or out-of-range values.
- Running API/provider version and adapter version.
- Correlation IDs linking internal requests with provider logs where permitted.

Do not log tokens, API keys, payment details, or full sensitive payloads. You may log operation names, error codes, provider request IDs, correlation IDs, and sanitized attributes.

Configure alerts for contract errors such as missing required response fields, unsupported currencies, or unmapped new enums. These are often signs that the provider changed behavior even while the endpoint still returns HTTP 200.

## 9. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using provider DTOs in application/domain | External schemas leak into internal policies | Map via adapter and output port |
| Checking only HTTP 200 | Responses may violate schemas or semantics | Validate schemas and mapped data invariants |
| Using only hand-written mocks | Fixtures can drift from real provider | Combine OpenAPI diff, provider verification, and sandbox |
| Retrying every failure | Amplifies load or duplicates transactions | Classify errors, bound retries, use idempotency |
| Blindly ignoring unknown fields/enums | May misinterpret business states | Define tolerant-reader rules and `UNKNOWN` handling |
| Modifying use cases per provider version | Application becomes vendor-coupled | Keep provider versions inside the adapter |
| Unlabeled stale-data fallbacks | Business decisions made on expired data | Define data age limits and permitted actions |
| No plan to retire old versions | Integration unexpectedly breaks | Track deprecation dates and controlled rollouts |

## 10. Review checklist

- [ ] Application defines output ports in business language.
- [ ] Provider DTOs, SDKs, enums, and proprietary errors stay inside the adapter.
- [ ] Contracts document requests, responses, auth, errors, and data semantics.
- [ ] OpenAPI/schema diffs are checked in the pipeline when schemas exist.
- [ ] Consumer-driven contracts undergo provider verification when supported by both sides.
- [ ] Adapter tests verify endpoints, mappings, and error responses.
- [ ] Monetary values, units, timezones, and enums are explicitly tested.
- [ ] Timeouts and retries are bounded; write operations have proper idempotency.
- [ ] Fallbacks do not unintentionally alter business policies.
- [ ] Rollout, telemetry, alerts, and rollback/version-retirement plans exist.

## 11. Practice exercise

A shipping provider announces a new quoting API version. The old response contained `quote_id`, `amount`, `currency`, and `eta_days`. The new version renames `eta_days` to `delivery_window`, adds a `PENDING_REVIEW` status value, and requires an `X-Client-Version` header. The provider will retire the old version in six weeks.

Propose an upgrade plan following Clean Architecture.

In your solution:

1. Classify compatible changes vs. breaking changes.
2. Identify which components belong to the output port, provider DTO, mapper, and HTTP adapter.
3. Propose contract tests for the request header, new response, and `PENDING_REVIEW` status.
4. Explain when `PENDING_REVIEW` can be mapped to the application model and when it must be rejected explicitly.
5. Design timeouts, retries, and idempotency for quote lookups and shipment creation.
6. Plan the rollout before the old version's retirement date, including staging, telemetry, and rollback.

A strong solution keeps the internal contract stable when semantics do not change, detects breaking changes before deployment, and fails safely when a new response cannot yet be interpreted accurately.
