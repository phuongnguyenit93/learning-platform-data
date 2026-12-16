# Designing Gateways for Application Payment, Email, or Lookup Needs

Applications frequently need to call payment systems, send emails, or look up data from external providers. In Clean Architecture, a **gateway is a port that the application uses to request an external capability in the application's own language**. An adapter in an outer layer implements that port using an SDK, HTTP API, message broker, or specific protocol.

Good design starts with the question: *what does the use case need to decide or accomplish?* For example:

- Checkout needs to know whether a payment is authorized, declined, or pending.
- An enrollment confirmation use case needs to request sending an email using a selected template.
- An invoice creation use case needs to look up a tax code or a standardized address.

The application does not need to know which endpoint the provider uses, what classes the SDK has, what fields the JSON contains, or what exceptions are thrown. It needs a small, stable contract capable of expressing the business outcome. The adapter translates that contract to the external protocol and translates the result back.

This lesson belongs to the **External Integrations** chapter of the Clean Architecture module. The goal is to design gateways according to the application's payment, email, or lookup needs; identify interfaces owned by the application; keep the dependency direction pointing inward; handle outcomes, timeouts, retries, and idempotency; and test adapters without leaking the provider's model into the use case.

## 1. What problem does a gateway solve?

Suppose the checkout use case directly calls a payment gateway SDK:

```java
// Should not be placed inside an application use case
var request = ProviderChargeRequest.builder()
        .amount(125_00)
        .currency("USD")
        .source(cardToken)
        .build();

var response = ProviderClient.charges().create(request);
```

At that point, the use case has to know how to build the request and initialize the client, the currency unit required by the provider, the field names and decline codes, how the SDK represents timeouts/rate limits, as well as the retry policy. When changing providers or SDKs, the application may have to be modified accordingly. Use case tests are also dragged into network dependencies or forced to mock many provider classes.

Instead, the application defines a gateway in the language of the use case:

```java
public interface PaymentGateway {
    AuthorizationOutcome authorize(AuthorizationRequest request);
}
```

The outer adapter implements `PaymentGateway`, calls the SDK, and translates the data. The use case only works with `AuthorizationRequest` and `AuthorizationOutcome`.

```mermaid
flowchart LR
    UC["Application use case"]
    PORT["PaymentGateway port"]
    ADAPTER["Payment provider adapter"]
    SDK["Provider SDK / HTTP API"]
    PROVIDER["Payment provider"]
    UC --> PORT
    ADAPTER -. "implements" .-> PORT
    ADAPTER --> SDK
    SDK --> PROVIDER
```

The source code dependency arrow points from the adapter to the port. The runtime call goes from the use case through the interface to the implementation injected by the composition root. These two perspectives differ, but they do not conflict with the Dependency Rule.

### 1.1. A gateway is an application contract, not a mirror of the provider API

Do not define an interface using the SDK's request/response types as-is:

```java
// Too close to the provider's API
interface PaymentGateway {
    ProviderChargeResponse createCharge(ProviderChargeRequest request);
}
```

If both the request and response are SDK types, the abstraction does not protect the application. It merely moves the coupling elsewhere. The contract should reflect the meaning the application needs: authorize payment, submit notification, lookup tax identity, get shipping quote. Include in the request/response only the data the use case needs to make decisions.

### 1.2. Not every outbound call needs a generic gateway

Do not create a giant interface like `ExternalServiceGateway` with dozens of methods for payments, email, lookups, storage, and analytics. These capabilities have different semantics, reliability characteristics, and error policies.

Create a gateway when there is a boundary that needs protection: the use case depends on an external capability, needs replaceable implementations, needs independent testing, or needs contract standardization. A static, stable API with no translation logic may only need a thin adapter. **An abstraction is useful when it expresses a real need of the application**, not simply because a class lives outside the system.

## 2. Where do gateways live in Clean Architecture?

Gateways are used by the application, so **the port/interface typically belongs to the application**. The adapter depends on the port and resides in an outer ring.

```text
domain/
  Money.java
  Order.java
  PaymentStatus.java

application/
  checkout/
    AuthorizeOrderPayment.java
    PaymentGateway.java
    AuthorizationRequest.java
    AuthorizationOutcome.java
  notification/
    EmailGateway.java
    ConfirmationEmail.java
  lookup/
    TaxIdentityLookup.java
    TaxIdentity.java

adapters/
  payment-provider/
    ProviderPaymentAdapter.java
    ProviderPaymentMapper.java
  email-provider/
    ProviderEmailAdapter.java
  tax-registry/
    RegistryTaxLookupAdapter.java

bootstrap/
  ExternalGatewayConfiguration.java
```

The domain holds business concepts and rules. The application owns the input/output ports needed by use cases. Adapters know the SDK, HTTP client, authentication, serialization, and provider error codes. Bootstrap selects implementations and configures dependencies.

Interfaces can be organized under an `application.port.out` package if the project follows that convention; what matters is **ownership and dependency direction**, not package names.

### 2.1. Dependency flow

```mermaid
flowchart BT
    D["Domain model"]
    A["Application use cases + gateway ports"]
    P["Payment / email / lookup adapters"]
    B["Composition root"]
    A --> D
    P --> A
    P --> D
    B --> A
    B --> P
```

The application does not import adapters. Adapters import ports owned by the application. Bootstrap knows both in order to wire them together.

### 2.2. When does an interface belong to the domain?

An interface should belong to the domain only if it is an abstraction that **domain rules genuinely own**, not merely because it calls an external system. For example, a domain policy might need to query a domain-meaningful concept such as `DeliveryEligibilityPolicy`; the application can orchestrate the call to an adapter implementing that policy.

Tasks such as calling a payment gateway, sending an email, or querying a registry are usually application output ports because they serve a specific use case. Do not put interfaces into the domain just to create the feeling that everything is "inside the core".

## 3. Designing a gateway around use case needs

Before writing an interface, determine:

1. **Purpose:** what action or information does the use case want to perform or retrieve?
2. **Minimum input:** what data does the provider need to perform the action?
3. **Outcomes:** which results are expected business outcomes, and which are technical failures?
4. **Latency:** is the result needed immediately within the request, or can it be processed asynchronously?
5. **Repeatability:** does calling the same request again create duplicate side effects?
6. **Ownership:** which use case owns policies for timeout, retry, fallback, and stale data?
7. **Security:** what data is allowed to leave the system, and where are secrets managed?

A good interface does not need to mirror every capability of the provider. It only needs enough for the current use case and well-justified variations.

| Need | What the gateway can provide | Key outcomes |
| --- | --- | --- |
| Payment | Authorize, capture, refund | Authorized, declined, pending; technical failure |
| Email | Submit message using template | Accepted by provider; rejected/failed to submit |
| Lookup | Lookup identity or address | Found, not found; stale/unavailable |
| Shipping quote | Get shipping quote | Quote, unsupported route; unavailable |

## 4. Payment gateway: modeling business decisions

Payments have financial impact and asynchronous states. A simple `charge()` call easily obscures the difference between **authorization**, **capture**, **decline**, **pending**, and **unknown outcome**.

First, use money and request types owned by the application/domain:

```java
// Domain
import java.util.Currency;
import java.util.Objects;

public record Money(long minorUnits, Currency currency) {
    public Money {
        if (minorUnits < 0) {
            throw new IllegalArgumentException("NEGATIVE_AMOUNT");
        }
        Objects.requireNonNull(currency);
    }
}
```

`minorUnits` is the smallest unit of the currency; conversion depends on the currency and must be normalized in the domain. This example does not assume every currency has two decimal places.

The application defines the request and outcomes:

```java
import java.util.UUID;

public record AuthorizationRequest(
        UUID orderId,
        Money amount,
        String paymentMethodReference,
        String idempotencyKey) {}

public sealed interface AuthorizationOutcome {
    record Authorized(String authorizationId)
            implements AuthorizationOutcome {}

    record Declined(String reasonCode)
            implements AuthorizationOutcome {}

    record Pending(String providerOperationId)
            implements AuthorizationOutcome {}
}

public interface PaymentGateway {
    AuthorizationOutcome authorize(AuthorizationRequest request);
}
```

`paymentMethodReference` should be a safe token/reference produced by the payment collection flow, not a raw card number. `idempotencyKey` is tied to a stable payment intent; do not generate a new key on each retry of the same operation.

The key should remain stable for the same payment attempt and be bound to the order/attempt along with a request fingerprint. Do not reuse a key for a different amount or payment method; if the user actively retries payment after a decline, that is a new attempt with a new key.

### 4.1. The use case decides the next step

```java
public final class AuthorizeOrderPayment {
    private final PaymentGateway payments;
    private final OrderRepository orders;

    public AuthorizeOrderPayment(
            PaymentGateway payments,
            OrderRepository orders) {
        this.payments = payments;
        this.orders = orders;
    }

    public PaymentAuthorizationResult execute(
            AuthorizeOrderPaymentCommand command) {

        Order order = orders.findById(command.orderId())
                .orElse(null);

        if (order == null) {
            return new PaymentAuthorizationResult.OrderNotFound();
        }
        if (!order.canAuthorizePayment()) {
            return new PaymentAuthorizationResult.InvalidOrderState();
        }

        var request = new AuthorizationRequest(
                order.id(),
                order.total(),
                command.paymentMethodReference(),
                command.idempotencyKey());

        var outcome = payments.authorize(request);

        if (outcome instanceof AuthorizationOutcome.Authorized a) {
            order.recordAuthorization(a.authorizationId());
            orders.save(order);
            return new PaymentAuthorizationResult.Authorized(
                    a.authorizationId());
        }
        if (outcome instanceof AuthorizationOutcome.Declined d) {
            return new PaymentAuthorizationResult.Declined(d.reasonCode());
        }
        var pending = (AuthorizationOutcome.Pending) outcome;
        return new PaymentAuthorizationResult.Pending(
                pending.providerOperationId());
    }
}
```

This is a Java 17 illustration using `instanceof` pattern matching. The results `OrderNotFound`, `InvalidOrderState`, `Authorized`, `Declined`, and `Pending` belong to the application contract, not HTTP statuses.

The use case checks the order state before calling the gateway. It only records authorization when the provider confirms it is authorized. If the provider returns `Pending`, the use case stores the pending state and completes it later via callback/webhook or status query by operation ID.

**Transaction boundary:** do not hold a database transaction open while waiting on a long network call without a strong reason. Typically, you persist a `PAYMENT_PENDING`/operation intent state, call the provider using the idempotency key, and then update the result in a separate transaction. The exact design depends on consistency requirements and payment workflow.

The snippet above condenses orchestration to clarify the contract. In production, persist the payment attempt and idempotency key before calling the provider; after receiving the outcome, update the state in a separate transaction. If the provider has authorized the payment but internal persistence fails, a webhook or reconciliation job must be able to look up the operation and finish synchronization. A database rollback does not automatically cancel an authorization at the provider.

### 4.2. Distinguishing a decline from a technical failure

- `Declined`: the provider processed the request and returned a refusal for a business/payment reason. This is an expected outcome.
- `Pending`: the provider accepted the request, but there is no final result yet.
- `PaymentGatewayUnavailable`: unable to execute or verify the request due to a dependency failure.
- `PaymentOutcomeUnknown`: timeout/connection loss at a point where the provider may have processed the request, but the application has not received the result.

Do not map a timeout to `Declined`. If a client sees a timeout and retries with a new key, the system may create two authorizations. For `PaymentOutcomeUnknown`, query by idempotency key/provider operation ID or wait for a webhook before deciding.

Exceptions such as `PaymentGatewayUnavailable` and `PaymentOutcomeUnknown` belong to the application contract, preserve the original cause, and do not carry SDK types:

```java
public final class PaymentGatewayUnavailable extends RuntimeException {
    public PaymentGatewayUnavailable(Throwable cause) {
        super("PAYMENT_GATEWAY_UNAVAILABLE", cause);
    }
}

public final class PaymentOutcomeUnknown extends RuntimeException {
    private final String idempotencyKey;

    public PaymentOutcomeUnknown(String idempotencyKey, Throwable cause) {
        super("PAYMENT_OUTCOME_UNKNOWN", cause);
        this.idempotencyKey = idempotencyKey;
    }

    public String idempotencyKey() {
        return idempotencyKey;
    }
}
```

### 4.3. The adapter translates the provider API

The example below uses fictional SDK names to show the mapping boundary:

```java
public final class ProviderPaymentAdapter implements PaymentGateway {
    private final ProviderClient client;
    private final ProviderPaymentMapper mapper;

    public ProviderPaymentAdapter(
            ProviderClient client,
            ProviderPaymentMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public AuthorizationOutcome authorize(AuthorizationRequest request) {
        try {
            var providerRequest = mapper.toProviderRequest(request);
            var response = client.authorize(
                    providerRequest,
                    request.idempotencyKey());

            return mapper.toApplicationOutcome(response);
        } catch (ProviderTimeoutException ex) {
            throw new PaymentOutcomeUnknown(
                    request.idempotencyKey(), ex);
        } catch (ProviderUnavailableException ex) {
            throw new PaymentGatewayUnavailable(ex);
        }
    }
}
```

`ProviderClient`, `ProviderTimeoutException`, and the provider response appear only inside the adapter. The adapter does not blindly turn every exception into a decline. The mapper must explicitly handle known provider states; a new or unrecognized state should be treated as an observable integration/compatibility error, never mapped to `Authorized`.

### 4.4. Authorization, capture, and refund are distinct actions

Some workflows authorize first and capture upon shipment; others capture immediately. A refund is yet another distinct action, which may be full or partial. Do not merge everything into a single `pay()` method if the use case needs control over each step.

```text
Order created
    |
    v
Payment authorization requested
    |
    +---- declined ------> Payment rejected
    |
    +---- pending -------> Await provider result
    |
    +---- authorized ---> Order ready for fulfillment
                              |
                              v
                         Capture payment
                              |
                              +---- captured
                              |
                              +---- capture pending/failed
```

The state machine and concrete states depend on the provider's payment model and business domain. Store enough external references, operation IDs, and internal states for reconciliation. Do not use the provider status directly as the domain status.

### 4.5. Webhooks are a separate inbound adapter

The provider may send a webhook when a pending payment transitions to authorized, declined, captured, or refunded. Webhooks enter the system as an inbound adapter:

1. Verify the signature and sender before trusting the payload.
2. Check whether the event ID has already been processed to prevent duplicate delivery.
3. Map the provider payload into a neutral application command/event.
4. Update state according to valid transitions.
5. Persist the event ID together with the state change in a transaction if needed to guarantee idempotency.
6. Return an acknowledgement quickly; heavy processing can be offloaded to a queue.

Do not let a webhook controller directly update domain entities using provider DTOs. Webhooks can arrive late, repeatedly, or out of order; the application must check transitions and the current version/state.

## 5. Email gateway: separating send requests from the provider

An enrollment confirmation use case needs to request sending an email. It usually does not need to know the SMTP host, API key, template engine, or response object of the email service.

A port can look like this:

```java
import java.util.Map;

public record ConfirmationEmail(
        String recipient,
        String templateId,
        Map<String, String> variables,
        String messageId) {}

public interface EmailGateway {
    EmailSubmission submit(ConfirmationEmail email);
}

public sealed interface EmailSubmission {
    record Accepted(String providerMessageId)
            implements EmailSubmission {}

    record Rejected(String reasonCode)
            implements EmailSubmission {}
}
```

The contract should contain only the necessary information. If email content is rendered by a provider template, `templateId` and variables are sufficient. If the application renders the content, the gateway can accept subject/body. Do not pass `MimeMessage` objects or provider SDK requests into the application.

### 5.1. Accepted does not mean delivered

When an email API returns success, it usually only means the provider has **accepted the request**. It does not prove the email reached the inbox; the message may bounce, be filtered as spam, or be rejected later.

Therefore, the outcome should use terms like `Accepted`/`Submitted` rather than `Delivered` if the provider has not confirmed delivery. Delivery/bounce statuses may arrive via a separate webhook or event handled by an inbound adapter.

### 5.2. Do not send emails inside a long database transaction

A common pattern to avoid:

```java
@Transactional
public void confirmEnrollment(UUID id) {
    var enrollment = repository.get(id);
    enrollment.confirm();
    repository.save(enrollment);
    emailGateway.submit(buildEmail(enrollment)); // network call inside TX
}
```

If the email provider is slow, the database transaction is held open. If the email is sent but the database rolls back, the recipient may receive a confirmation email for an uncommitted enrollment. If the database commits but the email call times out, the application does not know whether the email was accepted.

For notification emails sent after business state commits, a **transactional outbox** is commonly used:

```mermaid
flowchart TD
    UC["Confirm enrollment use case"]
    TX["One database transaction"]
    EN["Save enrollment as confirmed"]
    OB["Insert EmailRequested into outbox"]
    W["Outbox worker"]
    G["EmailGateway adapter"]
    E["Email provider"]
    UC --> TX
    TX --> EN
    TX --> OB
    OB --> W
    W --> G
    G --> E
```

The enrollment and outbox record are written in the same transaction. A worker reads the outbox, sends via `EmailGateway`, and marks the outcome. The worker needs bounded retries and appropriate idempotency/deduplication. If the provider does not support idempotency, store a message ID/dispatch key and accept that exactly-once delivery across two systems generally cannot be guaranteed by a single API call alone.

### 5.3. Email adapter example

```java
public final class ProviderEmailAdapter implements EmailGateway {
    private final EmailProviderClient client;

    public ProviderEmailAdapter(EmailProviderClient client) {
        this.client = client;
    }

    @Override
    public EmailSubmission submit(ConfirmationEmail email) {
        try {
            var response = client.send(
                    email.recipient(),
                    email.templateId(),
                    email.variables(),
                    email.messageId());

            if (response.accepted()) {
                return new EmailSubmission.Accepted(
                        response.messageId());
            }

            return new EmailSubmission.Rejected(
                    mapRejectionCode(response.code()));
        } catch (EmailProviderUnavailableException ex) {
            throw new EmailGatewayUnavailable(ex);
        } catch (EmailProviderTimeoutException ex) {
            // Cannot assert that the provider did not receive the message.
            throw new EmailSubmissionOutcomeUnknown(
                    email.messageId(), ex);
        }
    }
}
```

On timeout, you cannot infer that the provider did not receive the email. Use a stable message ID/deduplication key to reconcile or safely retry according to provider capabilities. `Rejected` is used only when the provider returned a deterministic rejection; network errors are not business rejections.

`EmailGatewayUnavailable` and `EmailSubmissionOutcomeUnknown` should also be exceptions belonging to the application contract, preserving `cause` and `messageId` so the worker can retry or reconcile the exact operation.

## 6. Lookup gateway: returning needed data, not the provider model

A use case may need to look up a tax code, standardized address, shipping status, or company information. The application needs an answer tailored to its workflow, not the entire API payload.

For example:

```java
public record TaxIdentity(
        String taxCode,
        String legalName,
        boolean active) {}

public sealed interface TaxLookupResult {
    record Found(TaxIdentity identity) implements TaxLookupResult {}
    record NotFound() implements TaxLookupResult {}
}

public interface TaxIdentityLookup {
    TaxLookupResult findByTaxCode(String taxCode);
}
```

`Found` and `NotFound` are expected outcomes. Timeouts or provider unavailability are technical failures. Do not return `ProviderTaxpayerDto` into the application; the adapter translates the payload to `TaxIdentity`.

```java
public final class RegistryTaxLookupAdapter implements TaxIdentityLookup {
    private final TaxRegistryClient client;
    private final TaxRegistryMapper mapper;

    public RegistryTaxLookupAdapter(
            TaxRegistryClient client,
            TaxRegistryMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public TaxLookupResult findByTaxCode(String taxCode) {
        try {
            var response = client.lookup(taxCode);
            if (!response.found()) {
                return new TaxLookupResult.NotFound();
            }
            return new TaxLookupResult.Found(
                    mapper.toTaxIdentity(response));
        } catch (RegistryUnavailableException ex) {
            throw new TaxLookupUnavailable(ex);
        }
    }
}
```

Not every HTTP 404 from a provider means `NotFound`: a 404 could be a wrong endpoint/version. The mapper must examine the provider contract. Convert to `NotFound` only when the response explicitly indicates "no matching record".

### 6.1. Lookup data needs a freshness policy

Some data can be cached: company name, address, or region codes. However, data can change and has different freshness requirements. The application should determine:

- What is the maximum age allowed for cached data?
- When the provider is unavailable, is stale data permitted?
- Does the caller need to know if the data is stale?
- Should `retrievedAt` or `sourceVersion` be stored?
- Which data must be looked up live because it affects critical decisions?

If caching is used, `retrievedAt` or `freshness` can be added to the application type. Do not let a use case accidentally treat old cached data as freshly verified data.

## 7. Designing right-sized contracts and avoiding false abstractions

A gateway should represent a capability with clear semantics and sufficient input/output for the use case. Avoid two extremes:

- **Too close to the provider:** an interface using the SDK's exact requests, responses, and exceptions.
- **Too generic:** an interface like `call(String operation, Map<String,Object> payload)` or `ExternalGateway.execute(...)`, forcing the caller to know the protocol and parse responses itself.

Example of a well-sized contract:

```java
public interface ShippingQuoteGateway {
    ShippingQuote quote(ShippingRequest request);
}
```

An overly generic contract pushes API interpretation and error handling into the use case, turning the application into a hand-rolled SDK client.

### 7.1. Do not expose provider data types

The application should not receive types like `ProviderPaymentIntent`, `SmtpSendResponse`, `RegistryTaxpayerDto`, `HttpResponse<JsonNode>`, `SdkException`, or `WebClientResponseException`.

The adapter maps those types into application-owned commands/results/exceptions. This also acts as an anti-corruption layer: changes to field names, statuses, or provider schemas do not leak into the internal model.

### 7.2. Do not pass unnecessary data into requests

Include only the data actually needed for that capability. A payment gateway does not need the entire `Order` aggregate; an email gateway does not need the full `Enrollment`; a lookup gateway does not need the entire `Customer` entity. Passing large objects couples the adapter to internal structures and may expose unnecessary data.

Prefer small, immutable request records with meaningful names. Use IDs/references whenever possible instead of copying sensitive data.

## 8. Timeout, retry, rate limit, and circuit breaker

Each gateway needs operational policies matching its semantics. Do not share a single retry policy across payments, email, and lookups.

| Integration | Timeout/retry considerations | Specific risks |
| --- | --- | --- |
| Payment authorize/capture | Finite timeout; retry with same idempotency key; query status when unknown | Creating duplicate transactions or misinterpreting a decline |
| Email submit | Finite timeout; stable message ID; retry/deduplicate | Sending duplicate emails; accepted is not delivered |
| Lookup | Short SLA-aligned timeout; bounded retries; cache when policy permits | Stale data treated as fresh; rate limits |
| Shipping quote | Checkout-aligned timeout; cache by route/time window if appropriate | Expired quotes or incorrect fees |

### 8.1. Set timeouts at the client and at the use case boundary

The HTTP client needs a connect timeout and a response/read timeout. The use case or orchestration layer also needs an overall deadline so workflows do not hang indefinitely. The overall deadline must exceed the necessary internal steps without exceeding what the caller can tolerate.

Never use infinite timeouts. One slow dependency can occupy threads and connection pools, exhausting resources across the entire system.

### 8.2. Retry only retryable failures

- Retrying a connection failure before the request is sent is safer than retrying after the server may have processed it.
- Retrying payments requires a stable idempotency key and status lookup if the outcome is unknown.
- Retrying email can send duplicates if the provider does not support deduplication.
- Lookups usually have fewer side effects, but still must respect rate limits and provider costs.
- Validation errors, invalid credentials, or malformed requests should not be retried repeatedly.

Use backoff with jitter and a finite retry count. A circuit breaker temporarily halts calls to a failing dependency; a bulkhead isolates resources allocated per dependency. These mechanisms protect the system, but they do not replace outcome classification.

### 8.3. Who owns the policy?

The adapter owns protocol details such as default client timeouts, parsing `Retry-After`, and mapping provider statuses. The application/use case owns business decisions such as whether the flow can wait for a result, whether a fallback is acceptable, and whether an operation can be retried or needs reconciliation. Infrastructure may provide decorators to enforce timeouts/circuit breakers, but policies must not violate the use case contract.

## 9. Security in provider integrations

A gateway is a boundary where data leaves the application. Clear controls are required:

- **Secrets:** retrieve API keys, client secrets, and credentials from a protected secret manager/environment; never hardcode in source or logs.
- **Payment data:** prefer tokens/references generated by the provider or a secure payment flow; never put card numbers/CVVs into the domain, logs, or message queues.
- **Personal data:** send only necessary fields; define retention and access controls.
- **TLS and webhooks:** verify certificates/HTTPS; webhooks must verify signatures and timestamp/replay protection per the provider.
- **Logging:** do not log authorization headers, tokens, full payloads, or account details.
- **Provider responses:** treat returned data as untrusted input; validate schema, lengths, enums, and encoding before bringing it into the domain.

The adapter is responsible for translating and validating data at the boundary. The domain must still protect its invariants; do not assume all data passing through an adapter is always valid if it can originate from other sources.

## 10. Composition root wires concrete gateways

The application depends only on interfaces. The composition root instantiates concrete implementations:

```java
@Configuration
public class ExternalGatewayConfiguration {
    @Bean
    PaymentGateway paymentGateway(
            ProviderClient client,
            ProviderPaymentMapper mapper) {
        return new ProviderPaymentAdapter(client, mapper);
    }

    @Bean
    EmailGateway emailGateway(EmailProviderClient client) {
        return new ProviderEmailAdapter(client);
    }

    @Bean
    TaxIdentityLookup taxIdentityLookup(
            TaxRegistryClient client,
            TaxRegistryMapper mapper) {
        return new RegistryTaxLookupAdapter(client, mapper);
    }
}
```

Configuration belongs in bootstrap/adapter configuration, not in the domain or use cases. If multiple providers exist, bootstrap chooses the implementation based on deployment/configuration. Do not let the application read a provider name from the environment and instantiate SDK clients itself.

If switching providers per tenant or region is needed, design a resolver/factory in an outer layer or a port with a clear contract. Do not scatter `if (providerName)` across every use case.

## 11. Testing gateways and adapters

Separate tests by responsibility:

| Test type | What to verify |
| --- | --- |
| Use case unit test | Application calls the gateway with the right input and handles each outcome correctly |
| Adapter mapping test | Provider requests/responses map accurately to the application contract |
| Adapter contract test | Adapter adheres to port semantics, including not found, timeout, and malformed responses |
| Integration test | Authentication, TLS, serialization, and real API behavior work against a sandbox/stub |
| Resilience test | Timeout, retry, circuit breaker, and idempotency operate according to policy |
| Webhook test | Signature validation, duplicate events, and out-of-order events |
| End-to-end test | Composition root wiring is correct and the complete workflow succeeds |

### 11.1. Unit testing a use case with a fake gateway

```java
@Test
void declinedPaymentDoesNotMarkOrderAsPaid() {
    PaymentGateway gateway = request ->
            new AuthorizationOutcome.Declined("INSUFFICIENT_FUNDS");

    var repository = new InMemoryOrderRepository(unpaidOrder());
    var useCase = new AuthorizeOrderPayment(gateway, repository);

    var result = useCase.execute(validCommand());

    assertInstanceOf(
            PaymentAuthorizationResult.Declined.class, result);
    assertFalse(repository.findById(ORDER_ID).orElseThrow().isPaid());
}
```

The test requires no SDK, network, or provider sandbox. It verifies the application decision against the contract.

### 11.2. Testing mappers and adapter failures

Verify at a minimum:

- Provider approved maps to `Authorized`;
- Provider declined maps to `Declined` with a normalized reason code;
- Provider pending maps to `Pending`;
- Timeout maps to `PaymentOutcomeUnknown`, not `Declined`;
- Provider unavailable maps to a neutral technical failure;
- Unsupported provider statuses are not mapped to success;
- Requests use the exact amount/currency/idempotency key.

Do not test only the happy path. The adapter is where schema/API changes are most likely to corrupt semantics.

### 11.3. Contract tests for multiple implementations

If a port has two implementations (for example, primary provider and sandbox/fake), a shared contract test suite can verify semantics such as not-found, declined, duplicate idempotency key, and timeout. This makes it possible to swap adapters without accidentally altering use case behavior.

## 12. Anti-patterns and fixes

| Anti-pattern | Why it is harmful | Fix |
| --- | --- | --- |
| Application imports provider SDK | Couples framework/vendor into policy | Define application-owned ports and types |
| Gateway returns raw provider DTOs | Contract fails to protect domain/application | Adapter maps to internal requests/results |
| One `ExternalGateway` for everything | Ambiguous API, mixed semantics | Gateways scoped per capability/use case |
| Port mirrors every provider endpoint | Application depends on external API structure | Design around application actions and language |
| Gateway takes entire aggregates | Adapter depends on internal model and receives excessive data | Small requests containing only needed data |
| Timeout treated as decline/not found | Caller makes wrong decisions | Use separate unknown/unavailable outcomes |
| Retrying with a new key | Creates duplicate side effects | Stable key per operation and reconciliation |
| Sending email inside a DB transaction | Holds transaction open, causes state drift | Outbox and worker |
| Provider accepted labeled as delivered | Overstates delivery status | Distinguish accepted, delivered, and bounced |
| Caching without freshness policy | Uses stale data as verified data | TTL/metadata and explicit stale policy |
| Un-deduplicated webhooks | Duplicate events trigger repeated business updates | Verify signature, store event ID, process idempotently |
| Gateway holds business policy | Unclear policy ownership, hard to test | Application decides; adapter translates protocol |

## 13. Workflow for designing a new gateway

1. **Start from the use case:** write down the external action or information the use case requires.
2. **Choose ownership:** place the port in the application that uses it; place it in the domain only when the domain truly owns the abstraction.
3. **Define the contract:** small requests, typed outcomes, neutral exceptions, and documented semantics.
4. **Identify side effects:** does it create a transaction, send a message, or mutate external data? Is there idempotency?
5. **Choose an execution model:** synchronous, asynchronous, callback/webhook, or outbox.
6. **Write the adapter:** translate requests, validate responses, map outcomes, and translate provider errors.
7. **Configure resilience policies:** timeout, retry, circuit breaker, rate limit, and caching per capability.
8. **Wire at the composition root:** inject the implementation; keep provider selection in the outer layer.
9. **Write tests:** use case with fakes, adapter mapping, contract, and integration/resilience tests.
10. **Observe production:** measure latency, error categories, retries, pending/unknown counts, and provider usage; do not log secrets/PII.

## 14. Practice exercises

**Exercise A — Payment gateway:** Design `PaymentGateway` for authorize, capture, and refund. State which outcomes are business results and which are technical exceptions. How should an authorize timeout be handled when the provider might have created the transaction?

**Exercise B — Email gateway:** Design `EmailGateway` to send an enrollment confirmation email. Explain why `Accepted` does not mean `Delivered`, and sketch a transactional outbox flow.

**Exercise C — Lookup gateway:** Design a tax code lookup gateway. Choose which data to return to the application, distinguish `NotFound` from a provider 404 caused by a wrong endpoint, and propose a cache freshness policy.

**Exercise D — Preventing vendor coupling:** A use case currently imports `ProviderPaymentIntent` and `ProviderException`. Refactor this into a port and internal types; identify which adapter performs the mapping.

**Exercise E — Retry/idempotency:** For a payment timeout after sending a request, design the idempotency key and operation status lookup. Explain why retrying with a new key can cause a double charge.

**Exercise F — Webhook:** Design an inbound adapter to receive payment webhooks. List the steps for verifying the signature, deduplicating events, checking state transitions, and updating the order.

**Exercise G — Testing:** Write a unit test proving a declined payment does not mark the order as paid; write an adapter test proving a timeout is not mapped to declined.

### Self-check questions

1. How does a gateway differ from an SDK wrapper?
2. Why does a port usually belong to the application rather than the adapter?
3. What data should be included in a gateway's request and response?
4. When should a dedicated gateway exist, and when is an abstraction unnecessary?
5. Why is a `Pending` payment different from `Declined`?
6. How does a timeout after sending an authorize request differ from a provider decline?
7. Why must an idempotency key stay stable across retries of the same operation?
8. Does email provider accepted prove the email reached the inbox?
9. Why is a transactional outbox useful when sending emails after commit?
10. When can lookup data be cached?
11. What must an adapter do with provider DTOs and provider exceptions?
12. Who owns retry/fallback policies, and who owns protocol details?
13. How must webhooks protect against spoofing and duplicates?
14. Why is the composition root the right place to select implementations?
15. Which tests help swap providers without changing use case semantics?

## 15. Conclusion

**Designing gateways for application needs** means starting from the actions and decisions a use case requires, then defining a small port in internal terminology. A payment gateway represents authorize/capture/refund and outcomes such as authorized, declined, pending, or unknown. An email gateway distinguishes provider accepted from actual delivery and often pairs well with a transactional outbox. A lookup gateway returns normalized data with an explicit freshness policy.

The application owns the contract and use case policies; the adapter owns the SDK, protocol, mapping, and provider error details; the composition root selects implementations. A timeout is not a decline, accepted is not delivered, and provider data is not automatically a domain model. When those boundaries are respected, the application can swap providers, test use cases independently, and control retries, side effects, security, and reliability for every integration.
