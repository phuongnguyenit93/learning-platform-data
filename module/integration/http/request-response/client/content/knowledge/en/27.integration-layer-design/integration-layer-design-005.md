# Avoiding Turning the Integration Client into an Overly Broad Shared Utility

A Java 21 e-commerce application needs to call three systems: **Inventory** to check stock, **Pricing** to fetch quotes, and **Payment** to request charges. The development team starts with a single helper function:

```java
<T> T call(
        String url,
        String method,
        Object body,
        Map<String, String> headers,
        Class<T> responseType);
```

A few months later, this function has gained `retryCount`, `fallbackValue`, `tenantId`, `cookies`, `disableTlsVerification`, `ignore404`, `timeoutMs`, `parseEnvelope`, `useCache`, and a series of other flags. The exact same function handles Inventory GETs, user login cookies, Payment POSTs, and parsing multiple different JSON shapes. When Payment times out after the server already collected funds, the helper automatically retries because `retryCount=3`; meanwhile, Inventory GET returns an empty list after a 503 due to `fallbackValue`. The HTTP client is heavily "reused," yet all business boundaries are blurred.

This lesson belongs to the **Integration Layer Design** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module. The module targets reliable HTTP clients for service-integration applications: designing URIs, headers, HTTP methods, responses, authentication, timeouts, retries, connection reuse, observability, and abnormal-network testing. Examples use **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient/WebClient**, and select Apache HttpClient 5 scenarios.

**Goal:** Build an integration layer with **high cohesion within each adapter and low coupling to the domain**, avoiding turning the integration client into a "God utility" that knows too many protocols, identities, errors, and business rules. **Share mechanisms that can be shared; keep decisions separate per downstream contract.**

## 1. Why Is an Overly Broad HTTP Utility an Architectural Problem?

A small HTTP wrapper often starts sensibly: avoiding duplicate client creation, timeout setup, and correlation IDs. Yet once one utility knows about every upstream, it becomes a central failure magnet:

- Adding a retry for one API accidentally alters the semantics of another API.
- A default `Authorization`/`Cookie` header gets sent to an unrelated host.
- Inventory `404` means "SKU missing," whereas Payment `404` may mean transaction not found; the utility forces both into `Optional.empty()`.
- An arbitrary `String url` passing through retry/proxy/auth interceptors creates SSRF and credential-leakage risks.
- Changing Pricing's JSON envelope `data` field breaks the shared parser for Orders.
- A fallback returning `null` or an empty list hides timeouts, leading business logic to treat it as real data.
- Unit tests must mock HTTP structures instead of verifying a dependency's business contract.
- Generic logging dumps full requests/responses containing PII, API keys, or session cookies.
- Each upstream has different quotas/timeouts/circuit breakers, yet the utility has only one global parameter set.

**The design flaw is not sharing an HTTP library.** The problem is that the shared layer took on **business decisions and connection policies for different downstreams**.

### 1.1. Symptoms of a "God HTTP Client"

```java
// ANTI-PATTERN: Flexible-looking API with no clear contract.
Object result = UniversalHttpHelper.execute(
        "PAYMENT",
        "POST",
        "/transactions",
        payload,
        true,     // shouldRetry
        true,     // ignore4xx
        null,     // fallback
        true,     // parseEnvelope
        3000);    // timeoutMs
```

Readers must look up documentation or read the utility's implementation just to understand 9 arguments. `Object` and boolean flags destroy type safety; the string identifier `"PAYMENT"` lets callers mix up methods/URLs/policies. Any feature change ripples across multiple services.

### 1.2. Measure Breadth by Responsibilities, Not Line Count

A 400-line adapter holding DTOs/validation/mapping for **a single upstream** can be easier to maintain than a 120-line utility handling 12 upstreams with flags. Low line count does not prove low coupling.

Warning sign: every time you add an upstream, you have to edit `switch (serviceName)`, `if (path.contains(...))`, a shared error table, or global shared variables for auth, retries, caching, and response shapes.

## 2. What Should Be Shared vs. Kept Separate?

| Concern | Shareable in Infrastructure? | Where Should Decisions Live? |
|---|---|---|
| TCP/TLS/HTTP framing | Yes; JDK/Apache/Reactor transport | HTTP client library |
| Connection pooling | Shareable when trust/config align | Client/connector configuration |
| Safely configured JSON `ObjectMapper` | Yes if contracts are compatible | Shared codec infrastructure, per-API DTOs |
| Structured logging, tracing | Yes via shared instrumentation | Shared infrastructure, per-operation redaction |
| Correlation ID propagation | Yes with clear allowlist | Common request filter/interceptor |
| Retry engine, backoff mechanics | Reusable **mechanism** | Each adapter chooses predicates and budgets |
| Connect/read timeout defaults | Default baseline values | Per-upstream overrides, overall deadline |
| Domain endpoint paths | Never embed in shared utility | Upstream adapter |
| Auth credential scope | Never share one global credential | Per-upstream/per-request auth provider |
| Cookie/session state | Never share user sessions | Partitioned session vault, per-request |
| HTTP status → domain failure | Differs per API | Adapter |
| Business envelope schema | Differs per API/version | Adapter DTO/mapper |
| Idempotency/POST retries | Decided per operation | Adapter and application workflow |
| Cache key/TTL/fallback | Can use shared cache engine | Per-domain policy/authorization |
| Circuit breaker/bulkhead names | Can use shared library | Per-downstream/per-operation |
| Pagination cursors/EOF | Follows API contract | API adapter/paginator |
| Streaming vs. buffering | Transport provides shared support | Per-operation response handling |
| Basic metric tags | Yes | Shared convention, per-operation classification |
| Domain fallbacks | Never apply one generic fallback | Application/domain rules |

**Design formula:** *Share mechanisms; separate policies.* You can reuse Resilience4j, the same HTTP engine, and the same metrics conventions. However, retry policies for Inventory GET and Payment POST must be chosen independently because their side effects and outcome certainty differ.

## 3. Drawing Boundaries Around Business Capabilities and Upstream Contracts

The integration layer is typically divided into three logical tiers:

1. **Application/domain port** — an interface expressing what the application needs, mentioning no HTTP statuses, URIs, or headers.
2. **Outbound adapter** — implements the port against an external API; owns URI templates, DTOs, authentication, status mapping, and contract validation.
3. **Shared HTTP infrastructure** — builds transports, connection factories, common metrics/tracing interceptors, codecs, and safe configuration utilities.

```mermaid
flowchart TB
    O["OrderApplicationService"] --> I["InventoryPort: availability(sku, qty)"]
    O --> P["PricingPort: quote(cart)"]
    O --> C["PaymentPort: charge(paymentCommand)"]
    I --> IA["InventoryRestAdapter"]
    P --> PA["PricingRestAdapter"]
    C --> CA["PaymentRestAdapter"]
    IA --> H["HTTP infrastructure / transport factories"]
    PA --> H
    CA --> H
    IA --> ID["Inventory REST API"]
    PA --> PD["Pricing REST API"]
    CA --> CD["Payment REST API"]
    H -.-> M["Metrics, TLS, pool, codec, tracing"]
```

**Dependency rule:** Business code depends on **capability interfaces** and knows nothing about URLs, Spring `RestClient`, Reactor `Mono`, or `HttpResponse` unless the application intentionally chooses a reactive contract. Adapters depend outward on HTTP libraries and DTOs.

### 3.1. Define Ports by What Needs to Be Done, Not by HTTP Verbs

Domain-oriented pattern:

```java
public interface InventoryPort {
    Availability checkAvailability(
            StockQuery query, RequestContext context);
}

public interface PricingPort {
    Quote quote(
            QuoteRequest request, RequestContext context);
}

public interface PaymentPort {
    PaymentOutcome charge(
            ChargeCommand command, RequestContext context);
}
```

Types:

```java
import java.math.BigDecimal;
import java.util.List;

public record RequestContext(
        String tenantId,
        String principalId,
        String correlationId) {}

public record StockQuery(
        String sku, int requiredQuantity) {}

public record Availability(
        String sku,
        int availableQuantity,
        boolean sufficient) {}

public record QuoteLine(
        String sku, int quantity) {}

public record QuoteRequest(
        List<QuoteLine> lines,
        String currency) {}

public record Quote(
        BigDecimal total,
        String currency) {}

public record ChargeCommand(
        String orderId,
        BigDecimal amount,
        String currency,
        String idempotencyKey) {}

public enum PaymentOutcome {
    SUCCEEDED,
    DECLINED,
    PENDING_RECONCILIATION
}
```

These types are **illustrative models**; a real domain may require Bean Validation, currency/amount invariants, tenant authorization, and richer payment states.

### 3.2. What Ports Should Not Expose by Default

Avoid:

```java
public interface UniversalGateway {
    ResponseEntity<Object> call(
            String service,
            HttpMethod method,
            String path,
            HttpHeaders headers,
            Object body);
}
```

This interface does not hide HTTP from the domain; it merely moves HTTP structures to another location and forces business code to decide things that belong to adapters.

Likewise, never expose raw `HttpResponse<String>`/`ClientResponse` to business code just to inspect `statusCode()` and manually classify "missing SKU." Expose HTTP metadata only when it is genuinely **an explicit part of the contract**, such as an ETag or proxy operation built specifically for an HTTP client service.

### 3.3. Boundaries Do Not Require One Class Per URL

You do not need a separate adapter class for every single endpoint. One `InventoryRestAdapter` can own endpoints sharing the same API and policies: `availability`, `reserve`, `release`, `batchLookup`. Conversely, the same vendor may offer a Payment API and a Reporting API with very different SLOs/credentials/side effects; split those into separate adapters/policies.

Think in terms of **cohesion by contract and failure domain**, not mechanically 1 class/endpoint or 1 giant class/vendor.

## 4. Never Mix Upstream DTOs into the Domain Model

An HTTP response might look like:

```json
{
  "status": "OK",
  "payload": {
    "sku": "SKU-1",
    "freeToSell": 12,
    "warehouse": "W1"
  },
  "requestId": "inv-712"
}
```

Yet the domain needs `Availability(sku, availableQuantity, sufficient)`. The adapter performs the translation:

```text
HTTP response bytes
    ↓
Inventory API DTO (status, payload, freeToSell)
    ↓ Validate envelope, fields, identity/scope
Inventory domain mapping
    ↓
Availability(sku, availableQuantity, sufficient)
```

If business code directly holds `InventoryApiResponse`, renaming `freeToSell` to `availableQuantity` breaks unrelated classes. By contrast, an adapter isolates the change within itself.

### 4.1. When Does an Anti-Corruption Layer Make Sense?

In Domain-Driven Design, an anti-corruption layer (ACL) prevents a partner's model from invading your own domain. Not every microservice needs heavyweight DDD ceremonies; often an adapter + DTO mapper + typed errors suffice. The goal is to **translate external language into meanings the application understands**, not add extra layers just to make diagrams look fancy.

### 4.2. Do Not Create an Organization-Wide "GenericResponse<T>" Contract Unconditionally

Downstreams may use varied envelopes:

```json
{"code":"SUCCESS","data":{"items":[{"sku":"SKU-1"}]}}
```

```json
{"result":{"ok":true,"amount":250000},"error":null}
```

```json
{"paymentStatus":"ACCEPTED","chargeId":"ch_123"}
```

Do not force all three into one `UniversalResponse<T>` with `if (node.has("data")) ... else if...` logic when their rules differ. You can share **a generic envelope DTO** among endpoints that truly follow the same schema, while versioning, nullable fields, business codes, and validation still stay in the appropriate adapter.

## 5. An Overly Broad HTTP Utility Usually Bloats Through Small Changes

```mermaid
flowchart LR
    A["HTTP GET helper"] --> B["Add POST + body"]
    B --> C["Add global retry"]
    C --> D["Add per-service headers"]
    D --> E["Add cookies and token refresh"]
    E --> F["Add parse all envelopes"]
    F --> G["Add generic fallback/cache"]
    G --> H["God client: all dependencies coupled"]
```

What matters is not the number of methods, but **how often the shared utility must be edited when one partner's contract changes**.

### 5.1. Four Quick Boundary Tests

- **Upstream swap test:** If Inventory changes its domain and JSON schema, must Payment or `OrderService` change? If yes, the integration boundary is leaky.
- **Retry swap test:** If Payment forbids retrying charge POSTs, does Inventory GET's policy have to change? If yes, policies are tangled.
- **Identity swap test:** If Pricing needs a different OAuth token from Inventory, is there any risk of sending a token to the wrong host? If yes, credentials are not isolated.
- **Testability test:** Can `OrderService` be tested with `FakeInventoryPort` knowing zero HTTP details? If not, ports may be too technical.

### 5.2. Do Not Hide Everything Behind Reflection and Strings

A metadata-driven framework can work when many endpoints genuinely share **identical schemas, auth, and error semantics**. But when an interface lets callers pass arbitrary `Class<T>`, URLs, HTTP verbs, status mappings, and bodies, integration-specific rules are pushed onto callers.

Avoid "abstract first"; identify **proven duplication** across multiple adapters and extract only the stable parts. Premature generalization multiplies branches and flags to maintain.

## 6. Separating Policy and Mechanism in a Spring Boot 3.3 Project

An illustrative logical structure (not required to match physical directories):

```text
application/
  order/OrderApplicationService
  port/InventoryPort
  port/PricingPort
  port/PaymentPort

integration/
  inventory/
    InventoryRestAdapter
    InventoryWireResponse
    InventoryHttpMapper
    InventoryClientConfiguration
  pricing/
    PricingRestAdapter
    PricingWireResponse
    PricingClientConfiguration
  payment/
    PaymentRestAdapter
    PaymentWireResponse
    PaymentClientConfiguration

infrastructure/
  http/
    HttpClientMetricsConfiguration
    TrustedOriginValidator
    TraceHeaderPropagator
    CommonTransportFactory
```

This directory tree is only a **design diagram**, not an instruction to create files in the current workspace. What matters is dependency direction:

- `application` calls ports.
- `integration.<upstream>` implements ports.
- `infrastructure.http` provides shared mechanisms.
- Never introduce circular imports from `infrastructure.http` back into `application.order` just to "guess" order states.

### 6.1. Shared Infrastructure Should Keep a Small API

Example purely technical shared interfaces:

```java
public interface TrustedOriginPolicy {
    void requireAllowed(java.net.URI uri);
}

public interface TraceMetadataProvider {
    java.util.Map<String, String> approvedHeaders(
            String correlationId);
}
```

Do not add `getCartForUser`, `interpretPaymentDecline`, or `refreshPartnerSession` to shared infrastructure; those belong to specific adapters or identity providers.

### 6.2. Instead of One Giant Config, Manage Configuration Per Dependency

```yaml
partners:
  inventory:
    base-url: https://inventory.partner.example
    connect-timeout: 500ms
    response-timeout: 1500ms
    max-attempts: 3
  pricing:
    base-url: https://pricing.partner.example
    connect-timeout: 500ms
    response-timeout: 2s
    max-attempts: 2
  payment:
    base-url: https://payment.partner.example
    connect-timeout: 800ms
    response-timeout: 3s
    charge-retry-enabled: false
```

This configuration is **illustrative** and does not magically establish TLS/pool/retry behavior without code binding and enforcing it. Keys must also be bound/validated with defaults and sensible upper bounds. Never infer from a property named `response-timeout` that every connector treats it as a total deadline.

## 7. Spring Configuration: Dedicated Client Per Upstream, Controlled Transport Reuse

A shared Spring `RestClient` carrying default headers for all downstreams invites credential leaks. Instead, register **one configured client per dependency**. Base metrics/interceptors can be shared, while each client keeps its own base URL, connector/request factory, and policies.

Short configuration example:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.http.MediaType;

@Configuration
public class PartnerClientsConfiguration {

    @Bean("inventoryRestClient")
    RestClient inventoryRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .defaultHeader(
                        "Accept", MediaType.APPLICATION_JSON_VALUE)
                .build();
    }

    @Bean("pricingRestClient")
    RestClient pricingRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://pricing.partner.example")
                .defaultHeader(
                        "Accept", MediaType.APPLICATION_JSON_VALUE)
                .build();
    }

    @Bean("paymentRestClient")
    RestClient paymentRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://payment.partner.example")
                .defaultHeader(
                        "Accept", MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
```

In Spring Boot 3.3, `RestClient.Builder` is auto-configured when dependencies are present, typically injected as a customizable builder; **verify the actual scope and customizers**, and never mutate **a singleton builder** concurrently to build different clients. Use `builder.clone()` when starting from a shared base builder to keep configurations independent. Production URLs and secrets must flow through validated configuration, never hardcoded.

**Note:** This sample separates only base URLs/headers; it **does not yet configure** connection pooling, TLS, response timeouts, retries, credential providers, rate limits, or logging. An architectural lesson must never imply bean names alone guarantee policy isolation.

### 7.1. Never Attach a User Token to a Singleton defaultHeader

```java
// WRONG when multiple users/tenants share a client:
RestClient shared = RestClient.builder()
        .defaultHeader(
                "Authorization", "Bearer " + aliceAccessToken)
        .build();
```

For delegated user identity, each request retrieves credentials for the **verified principal/tenant** and attaches them via request-local headers inside the adapter, never storing `lastToken` or `currentCookie` in singleton fields.

### 7.2. Base URL Is Not an Automatic SSRF Validator

If an adapter lets callers pass a `String url` or an absolute `URI` from a response, that URI can override `baseUrl`. Validate scheme/host/port/path/redirects against an allowlist. Never let business code pass arbitrary URLs merely because `RestClient` has a configured `baseUrl`.

### 7.3. Bean Scope and Lifecycle

HTTP clients/connection pools are normally configured once and reused; never create a new `HttpClient`, `CloseableHttpClient`, or `WebClient` per request. Separating clients **does not mean** instantiating them per call. When defining multiple beans, still cap total sockets/threads/leased connections and close application-owned transports on shutdown.

## 8. InventoryRestAdapter: Owning One Upstream's HTTP Contract

Suppose the Inventory API returns:

```http
GET /v1/stock/SKU-1 HTTP/1.1
Host: inventory.partner.example
Accept: application/json
```

```json
{
  "status": "OK",
  "payload": {
    "sku": "SKU-1",
    "freeToSell": 12
  }
}
```

The adapter isolates external DTOs from the domain and maps errors specifically:

```java
public record InventoryWireResponse(
        String status, StockPayload payload) {}

public record StockPayload(
        String sku, Integer freeToSell) {}
```

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

@Component
public final class InventoryRestAdapter implements InventoryPort {
    private final RestClient client;
    private final InventoryCredentialProvider credentials;

    public InventoryRestAdapter(
            @Qualifier("inventoryRestClient") RestClient client,
            InventoryCredentialProvider credentials) {
        this.client = client;
        this.credentials = credentials;
    }

    @Override
    public Availability checkAvailability(
            StockQuery query, RequestContext context) {
        if (query == null || query.sku() == null
                || query.sku().isBlank()
                || query.requiredQuantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid stock query");
        }
        try {
            InventoryWireResponse wire = client.get()
                    .uri(builder -> builder
                            .path("/v1/stock/{sku}")
                            .build(query.sku()))
                    .headers(h -> h.setBearerAuth(
                            credentials.tokenFor(context)))
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .body(InventoryWireResponse.class);

            if (wire == null
                    || !"OK".equals(wire.status())
                    || wire.payload() == null
                    || wire.payload().freeToSell() == null
                    || wire.payload().freeToSell() < 0
                    || !query.sku().equals(wire.payload().sku())) {
                throw new InventoryContractViolation();
            }

            int quantity = wire.payload().freeToSell();
            return new Availability(
                    wire.payload().sku(),
                    quantity,
                    quantity >= query.requiredQuantity());

        } catch (HttpClientErrorException.NotFound ex) {
            throw new InventorySkuNotFound(query.sku(), ex);

        } catch (RestClientResponseException ex) {
            throw new InventoryHttpFailure(
                    ex.getStatusCode().value(), ex);

        } catch (ResourceAccessException ex) {
            throw new InventoryTransportFailure(ex);
        }
    }
}
```

`InventoryCredentialProvider` and the `Inventory...` exceptions are application-defined components. This is an architectural example requiring matching packages/imports and implementations, not a standalone buildable file.

**Responsibilities kept in the right place:**

- URI paths and JSON schema belong to `InventoryRestAdapter`.
- `InventoryPort` speaks only of availability, never exposing `HttpHeaders`/`ResponseEntity`.
- `Integer freeToSell` distinguishes a missing field from quantity `0`.
- The URI builder encodes the SKU instead of concatenating raw user paths.
- Bearer credentials are fetched for the exact **verified tenant/principal** and attached per request; no global default user token is used.
- `404` can mean SKU not found **if specified by contract**; `503` must never be mapped to "out of stock."
- `ResourceAccessException` represents Spring-layer access/transport failure; never fabricate HTTP 504.
- Timeouts, size caps, retries, trace redaction, and pooling must be configured in the dedicated HTTP layer.

If the partner renames `freeToSell` to `availableQuantity`, update Inventory's DTO/mapper and tests; `CheckoutService` and the Payment adapter should not need edits.

## 9. Pricing Adapter: Generic Envelopes and Currency Business Rules

Pricing may return a different schema:

```json
{
  "code": "SUCCESS",
  "data": {
    "total": 249900.50,
    "currency": "VND",
    "validUntil": "2026-12-11T12:00:00Z"
  }
}
```

DTO sample:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record PricingEnvelope<T>(String code, T data) {}

public record PricingWireQuote(
        BigDecimal total,
        String currency,
        Instant validUntil) {}
```

Reading generic types with Spring's `ParameterizedTypeReference`:

```java
private static final ParameterizedTypeReference<
        PricingEnvelope<PricingWireQuote>> QUOTE_TYPE =
        new ParameterizedTypeReference<>() {};

PricingEnvelope<PricingWireQuote> wire =
        pricingRestClient.post()
                .uri("/v1/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .body(pricingWireRequest)
                .retrieve()
                .body(QUOTE_TYPE);
```

`pricingRestClient` and `pricingWireRequest` are adapter variables; the code requires corresponding imports.

The adapter must verify business codes, currencies, `BigDecimal` precision, quote expiry, and tenant permissions. Caching pricing may require keys containing tenant, quantity, promotion, tax region, currency, user tier, and timestamp; a URL-only cache will return wrong prices or leak data. Never put cache-key logic or promotional pricing rules into `UniversalHttpHelper`.

**`POST /quotes` is not automatically safe to retry**: an upstream might generate a quote ID or record a billable action on every call. Classify idempotency by the real contract, not a hunch that it's "just reading a price."

## 10. Payment Adapter: Same HTTP, Different Retry Semantics

Payment has side effects. Example:

```http
POST /v1/charges HTTP/1.1
Host: payment.partner.example
Idempotency-Key: checkout-intent-92
Content-Type: application/json

{"orderId":"O-100","amount":249900.50,"currency":"VND"}
```

If a socket times out **after sending the body**, there is no basis to conclude the server did not collect payment. A global `maxAttempts=3` retry can cause a double charge if the upstream lacks contract-backed idempotency.

```java
PaymentWireResponse wire =
        paymentRestClient.post()
                .uri("/v1/charges")
                .header(
                        "Idempotency-Key",
                        command.idempotencyKey())
                .contentType(MediaType.APPLICATION_JSON)
                .body(new ChargeWireRequest(
                        command.orderId(),
                        command.amount(),
                        command.currency()))
                .retrieve()
                .body(PaymentWireResponse.class);
```

`PaymentWireResponse` and `ChargeWireRequest` are wire DTOs inside the Payment adapter. The key must stay stable for **the same payment intent**, generated/persisted by the application and verified per upstream contract—never a fresh UUID per HTTP attempt.

### 10.1. Payment Outcome Classification Table

| Response/Failure | What Can Be Known for Sure? | Handling Direction |
|---|---|---|
| HTTP 200/201 + valid paid confirmation | Server confirmed status per contract | Persist `SUCCEEDED` |
| HTTP 402/422 + valid decline code | Can confirm `DECLINED` | Do not blindly retry charge |
| HTTP 409 | May be conflict or duplicate intent | Check contract/idempotency |
| HTTP 503 after POST | Remote outcome may be unclear | Query status/reconcile |
| Timeout after sending body | Remote outcome unknown | `PENDING_RECONCILIATION` |
| Decode error after upstream processed | Remote may have committed | Reconcile, do not create new charge |
| TLS trust failure | Peer untrusted | Fail closed, never disable TLS |

Even with an idempotency key, verify how long the upstream retains keys/responses, how keys are scoped per account, and how duplicate requests behave. Without an idempotency guarantee, automatic POST retries are unsafe.

### 10.2. Checkout Orchestration Belongs to the Application

```java
public final class CheckoutService {
    private final InventoryPort inventory;
    private final PricingPort pricing;
    private final PaymentPort payment;

    public CheckoutService(
            InventoryPort inventory,
            PricingPort pricing,
            PaymentPort payment) {
        this.inventory = inventory;
        this.pricing = pricing;
        this.payment = payment;
    }

    public PaymentOutcome checkout(
            StockQuery stockQuery,
            QuoteRequest quoteRequest,
            ChargeCommand charge,
            RequestContext context) {

        Availability stock =
                inventory.checkAvailability(stockQuery, context);
        if (!stock.sufficient()) {
            throw new InsufficientStock();
        }

        Quote quote = pricing.quote(quoteRequest, context);
        if (!quote.currency().equals(charge.currency())
                || quote.total().compareTo(charge.amount()) != 0) {
            throw new QuoteMismatch();
        }

        return payment.charge(charge, context);
    }
}
```

`InsufficientStock` and `QuoteMismatch` are domain exceptions. This shows only **ports and orchestration**; it **does not yet guarantee atomic checkout**, stock reservation, pricing freshness, concurrency safety, saga compensation, or payment reconciliation. Those belong in explicit business workflows, never pushed down into an HTTP helper.

## 11. Share Small Infrastructure, Never Share All Contracts

Components that can be shared:

- Transport factories and lifecycles.
- Safe HTTP tracing and structured metrics.
- Correlation ID propagation with a header allowlist.
- Trusted origin/redirect validator for SSRF defense.
- Codec/`ObjectMapper` modules plus appropriate parser limits.
- Timeout configuration validation/deadline helpers.
- Resilience4j backoff/circuit-breaker **engines**, not one policy applied across everything.
- Body-size guards, error-preview limiters, mock test servers/fault injection.
- TLS defaults and secret management per trust boundary.

Never place these responsibilities into shared infrastructure:

- `interpretPaymentDecline`.
- `priceAfterMembershipDiscount`.
- `isInventoryNotFound`.
- `mapPartnerEnvelopeToQuote`.
- `shouldRetryChargeWithNewKey`.
- `filterOrdersByTenant`.
- `refreshEndUserSession` via a global cookie jar.

An ideal shared utility solves only **stable transport concerns across downstreams**. It should never contain a `switch(serviceType)` with 20 business error-mapping branches.

### 11.1. Shared Technical Error Frame, Per-Adapter Error Meaning

```java
public enum TransportFailureKind {
    DNS,
    CONNECT_TIMEOUT,
    TLS_HANDSHAKE,
    POOL_ACQUIRE_TIMEOUT,
    RESPONSE_TIMEOUT,
    CONNECTION_RESET,
    CANCELLED,
    UNKNOWN_NETWORK
}

public record UpstreamHttpError(
        int status,
        String logicalService,
        String operation,
        String safeErrorCode) {}
```

These error types can stay **internal** to the integration layer. Business code receives `InventoryUnavailable`, `QuoteExpired`, or `PaymentOutcomeUnknown` where appropriate, without needing to know `ResourceAccessException` or 503 unless warranted.

### 11.2. Never Disguise Errors as Data

```java
// WRONG: server 503 or timeout becomes "out of stock."
try {
    return checkStock();
} catch (Exception ex) {
    return new Availability("SKU-1", 0, false);
}
```

If the business allows stale stock for **informational display**, use a provenance-carrying result such as `AvailabilitySnapshot(available, observedAt, stale)` and let business rules decide whether checkout may proceed. Never return a fallback as authoritative data merely because a utility has an `ignoreErrors=true` flag.

## 12. Per-Upstream Timeouts and Overall Business Deadlines

One global 3-second request timeout does not fit every workflow:

| Layer | Meaning | Who Should Own It |
|---|---|---|
| Pool acquire timeout | Waiting for a connection lease | Transport/pool |
| TCP connect timeout | Opening socket | Per-upstream client config |
| TLS handshake timeout | Establishing TLS channel | Connector config |
| Response/read timeout | Waiting for headers/body per transport semantics | Client/operation |
| Retry elapsed budget | Max attempts and backoff wait | Adapter policy |
| Overall checkout deadline | Total Inventory→Pricing→Payment | Application |
| Streaming transfer deadline | Full file download/upload duration | Operation + job |
| Upstream quota/rate limit | Load per partner/account | Adapter/resource policy |

If the checkout deadline is 4 seconds, Inventory took 1.5 seconds, and Pricing took 1 second, Payment does not automatically get 3 full seconds of its own. Propagate meaningful deadlines or remaining budgets.

### 12.1. Worst-Case Retries Can Breach SLOs

If a request has a 2-second timeout and runs 3 attempts, network time alone can approach 6 seconds before counting backoff, pool acquire, TLS, JSON decoding, and sinks. The deadline can expire during backoff; abort before starting the next attempt.

### 12.2. Streaming Has a Different Lifecycle from Small JSON

JDK `BodyHandlers.ofInputStream()` returns an `InputStream` that must be read/closed; RestClient `exchange(...)` handles the body inside the callback and closes the response; WebClient has `DataBuffer` and cancellation semantics. Never hide a 3 GB file download behind `byte[] download(String url)` and call it a "general-purpose HTTP helper."

## 13. Retries, Idempotency, and Cascading Retry Amplification

If transport retries 3 attempts, adapter decorator retries 3, and application retries 3:

\[
3\times3\times3=27\text{ HTTP attempts}
\]

Partner outages get amplified by clients trying to "recover." Decide explicitly which layer owns retries and budgets.

| Operation | Typical HTTP Method | Reasonable Policy |
|---|---|---|
| Inventory availability | GET | Bounded transient retry while deadline remains |
| Pricing quote | POST | Inspect quote contract's idempotency/side effects |
| Payment charge | POST | Never retry blindly; idempotency and reconciliation |
| Payment status | GET | Bounded transient retry, rate-limit aware |
| Report download | GET | Retry/resume per snapshot/range policy |
| Session login | POST | Limit login retries and handle rotation |
| Inventory reserve | POST | Idempotency key/operation ID if contract permits |

### 13.1. Invariants Across Attempts

A retry must preserve the exact same:

- Valid tenant/principal/service credentials.
- URI/query/filter/snapshot/cursor for pagination.
- Payment idempotency key for the same business intent.
- Request body or replayable body source, never an already-exhausted `InputStream`.
- Overall deadline, never resetting the time budget.
- Accurate trace context/attempt number without leaking secrets.
- Closed/cancelled previous response before retrying.

### 13.2. Avoid Globalizing Retries and Fallbacks

A global `retryOnException(Exception.class)` can retry JSON schema bugs, 401s, TLS trust failures, or already-committed POSTs. A global `null`/empty-list fallback destroys the ability to tell dependency unavailability apart from an empty dataset.

Share backoff/jitter mechanisms, but **choose predicates, `maxAttempts`, `Retry-After` handling, budgets, idempotency, and fallbacks per operation**.

## 14. Circuit Breakers, Bulkheads, and Pool Isolation by Failure Domain

A single shared circuit breaker can trip on Pricing 503s and accidentally block Inventory and Payment. A pool without concurrency budgets can let 50 report downloads starve charge capacity.

```text
inventory-read:
  breaker + bounded GET retries, short deadline

pricing-quote:
  breaker + quote-specific timeout/contract

payment-charge:
  breaker + outcome reconciliation policy
  no blanket POST retry

report-download:
  separate concurrency quota + disk budget
```

Not every endpoint needs a separate physical pool; isolate **resilience policies and concurrency resource budgets** per critical dependency/capability. You can share a connector engine when SLOs and trust boundaries align.

HTTP/2 multiplexes many concurrent streams on one physical connection, so socket count is not the full concurrency metric. Bound active operations, queue depth, direct buffers, disk sinks, and downstream rate quotas.

### 14.1. Breakers Cannot Fix Schema Changes

If Pricing changes its JSON contract, a circuit breaker sheds load but cannot teach the decoder the new schema. Use contract tests, versioned adapters, and fail-closed validation rather than masking mapping errors with zero-price fallbacks.

### 14.2. Bulkheads Differ from Rate Limiters

Bulkheads cap concurrent in-flight operations; rate limiters cap request rates over time. A service with 5 connections can still fire more requests/second than its quota allows; conversely, a multi-minute stream consumes concurrency capacity even at a low request rate. Design both whenever upstreams enforce corresponding limits.

## 15. Per-Operation Error Rules, Not "Every 404"

| HTTP/Transport | Inventory | Pricing | Payment |
|---|---|---|---|
| 404 | SKU not found if contract says so | Quote ID not found | Charge ID unknown, may query/reconcile |
| 409 | Reservation conflict | Pricing state conflict | Duplicate key/idempotency conflict |
| 422 | Invalid stock query | Invalid cart/promo | Validation or decline per error body |
| 429 | Rate-limited read | Rate-limited quote | Rate-limited payment; outcome context |
| 503 | Inventory unavailable | Pricing unavailable | Charge outcome may be unknown |
| Timeout | Stock unconfirmed | No trustworthy fresh quote | Funds may already have been collected |
| JSON decode failure | No valid availability | No valid quote | Charge success response may be lost |
| 200 with business code ERROR | Depends on Inventory schema | Quote business rejection | Payment status per contract |

A universal helper doing `status==404 ? Optional.empty() : throw ...` lacks the context to get all three right.

**Status codes are infrastructure signals; business meaning depends on the operation and API contract.** Keep safe statuses in diagnostics/metrics, but business ports should not return `ResponseEntity<Object>` simply because Spring ships that class.

## 16. Java 21 JDK HttpClient: Reuse the Engine While Keeping Adapters Typed

Spring `RestClient` is not mandatory. JDK `java.net.http.HttpClient` suffices for many integrations when the application controls JSON decoding, error mapping, deadlines, and lifecycle.

### 16.1. Building a JDK HTTP Engine Per Trust/Route Policy

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(500))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();
```

This client can be reused to send many immutable `HttpRequest`s. `HTTP_2` is a preference that can negotiate down per protocol; never assume every endpoint speaks HTTP/2. `Redirect.NEVER` prevents automatically carrying credentials to unintended URLs; if custom code follows redirects, validate every `Location`.

**Never attach a shared user-session `CookieManager`** if the transport serves multiple users. Each request needs its own identity context and headers. When upstreams need distinct TLS credentials or proxy policies, create separate clients/connection resources per trust boundary.

### 16.2. Typed JDK Adapter for Small GETs

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryJdkAdapter implements InventoryPort {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final InventoryCredentialProvider credentials;

    public InventoryJdkAdapter(
            HttpClient http,
            ObjectMapper mapper,
            InventoryCredentialProvider credentials) {
        this.http = http;
        this.mapper = mapper;
        this.credentials = credentials;
    }

    @Override
    public Availability checkAvailability(
            StockQuery query, RequestContext context) {
        URI trustedUri = URI.create(
                "https://inventory.partner.example/v1/stock/")
                .resolve(encodePathSegment(query.sku()));

        HttpRequest request = HttpRequest.newBuilder(trustedUri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .header("Authorization",
                        "Bearer " + credentials.tokenFor(context))
                .GET()
                .build();

        try {
            HttpResponse<String> response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() == 404) {
                throw new InventorySkuNotFound(query.sku());
            }
            if (response.statusCode() != 200) {
                throw new InventoryHttpFailure(
                        response.statusCode());
            }

            InventoryWireResponse wire =
                    mapper.readValue(
                            response.body(),
                            InventoryWireResponse.class);

            return validatedAvailability(query, wire);

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new InventoryInterrupted(ex);

        } catch (IOException ex) {
            throw new InventoryTransportOrDecodeFailure(ex);
        }
    }
}
```

**Notes for production correctness:** `encodePathSegment` and `validatedAvailability` are application helpers that must encode **a single URI path segment** properly rather than naively using `URLEncoder` on paths; verify the trusted origin after resolution. Illustrative exceptions must be defined; network `IOException` and Jackson decoding errors may deserve distinct exceptions in real code. `ofString()` buffers the full response—fine for bounded small JSON, while large files need `ofInputStream()/ofFile()`.

You do not need to inject `HttpClient` into every business service. Only this adapter knows about transport and Jackson.

### 16.3. JDK Async Does Not Automatically Imply a Reactive Business Contract

`sendAsync(...)` returns `CompletableFuture<HttpResponse<T>>`. It works well for fan-out HTTP calls when cancellation, executors, timeouts, and error propagation are properly designed. If the domain is genuinely async, ports can return `CompletionStage<Availability>`; never force business code into reactive programming just because the HTTP engine supports async.

With Java 21 virtual threads, blocking `HttpClient.send()` can also suit certain workloads; connection/bulkhead/deadline budgets remain mandatory. **Virtual threads do not make HTTP requests free**, fix errors, or isolate cookie jars.

## 17. WebClient: Reactive Adapters, Not a "UniversalMonoClient"

Spring `WebClient` is convenient for reactive flows, SSE, and streaming. Still, a generic helper like `Mono<Object> request(String method, URI uri, Object body)` commits the exact same architectural mistake as a synchronous "God utility."

### 17.1. Use-Case-Typed Reactive Ports

When the application is genuinely reactive:

```java
public interface ReactivePricingPort {
    Mono<Quote> quote(
            QuoteRequest request, RequestContext context);
}
```

Adapter:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class PricingWebClientAdapter
        implements ReactivePricingPort {

    private final WebClient webClient;
    private final PricingCredentialProvider credentials;

    public PricingWebClientAdapter(
            WebClient webClient,
            PricingCredentialProvider credentials) {
        this.webClient = webClient;
        this.credentials = credentials;
    }

    @Override
    public Mono<Quote> quote(
            QuoteRequest request,
            RequestContext context) {

        return Mono.defer(() -> webClient.post()
                .uri("/v1/quotes")
                .headers(h -> h.setBearerAuth(
                        credentials.tokenFor(context)))
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(toWireRequest(request))
                .retrieve()
                .bodyToMono(QUOTE_TYPE)
                .switchIfEmpty(Mono.error(
                        new PricingContractViolation()))
                .map(this::validatedQuote));
    }
}
```

`QUOTE_TYPE` is `ParameterizedTypeReference<PricingEnvelope<PricingWireQuote>>` defined in the adapter, and `toWireRequest`/`validatedQuote` are methods to implement. `PricingCredentialProvider` supplies scoped tokens. `Mono.defer` defers request construction and credential lookup to subscription time; **it does not itself verify identity**.

### 17.2. Never Block on the Reactor Netty Event Loop

Calling `Mono.block()` inside a reactive pipeline can block an inappropriate thread, stalling the event loop or throwing exceptions depending on context. Choose clear sync/async contracts at the application boundary; never mix `RestClient` and `WebClient` via a shared wrapper with an `async=true` flag.

If a reactive app must call a blocking dependency, isolate it on a suitable bounded scheduler/executor and re-evaluate concurrency/cancellation semantics. Never run blocking database or file I/O on Netty event loops.

### 17.3. Timeouts and Connectors Must Be Configured Separately

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
        .responseTimeout(Duration.ofSeconds(2));

WebClient pricingClient = WebClient.builder()
        .baseUrl("https://pricing.partner.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

This snippet illustrates connector policy only; it omits pool acquire timeouts, TLS/proxy, data buffer limits, request-level deadlines, and credential policies. Never reuse one Reactor Netty connector carrying different TLS identities across all upstreams just to "have fewer beans."

### 17.4. Generic bodyToMono Cannot Navigate Arbitrary JSON Envelopes

If a downstream returns `{"data":{"items":[...]}}`, `bodyToMono(List<OrderDto>)` will not automatically unwrap `data.items`. Use concrete DTO/envelope classes and `ParameterizedTypeReference<ApiEnvelope<PageData<OrderDto>>>`. Avoid `bodyToMono(Object.class)` or `Map<String, Object>` casts scattered across business methods.

### 17.5. Reactive Cancellation and Resource Release

A `WebClient` publisher can be cancelled whenever the caller loses interest. Adapters/sinks must release response bodies/`DataBuffer`s, temp files, and connection slots per lifecycle. Never turn `onErrorResume(ex -> Mono.empty())` into "succeeded with empty data" for every failure. Preserve enough detail for the application to distinguish *cancellation*, *HTTP failure*, *decode failure*, and *empty business result*.

## 18. Identity, TLS, Proxy, and SSRF: Never Delegate Routing to a Generic Helper

A "shared utility" accepting any `url` and attaching a bearer token is high risk:

```java
// ANTI-PATTERN:
// Caller chooses the URL while the token carries internal scopes.
helper.get(arbitraryUrl, globalServiceToken);
```

If the URL targets an unallowlisted host or an internal metadata service, the request can trigger SSRF and leak credentials.

### 18.1. Anti-SSRF Principles

- Endpoint origins come from trusted configuration per logical service, never raw user input.
- URI templates encode path/query values according to context.
- Validate HTTPS scheme, host/port, paths, and redirects; disallow userinfo in target URIs.
- When an API returns `Link rel=next` or redirect `Location`, revalidate origin and credential forwarding.
- Never disable certificate/hostname verification on PKIX errors.
- TLS client identities/mTLS keys belong to specific upstream accounts/trust boundaries.
- Proxy credentials differ from origin credentials; never forward `Proxy-Authorization` upstream.
- Never log `Authorization`/`Cookie`, refresh tokens, API keys, private keys, or session cookies.
- Never forward raw inbound browser `Cookie` headers to partners.
- Validate user-entered request headers to prevent header injection.

### 18.2. Multi-Tenant Request Context Must Be Immutable

```java
public record RequestContext(
        String tenantId,
        String principalId,
        String correlationId) {}
```

Context must come from an authenticated/authorized principal, **never** an unverified `tenantId` query parameter. Adapters take context explicitly instead of reading `static currentTenant` or singleton mutable cookie fields. With Reactor, `ThreadLocal` does not reliably cross `publishOn/flatMap`; pass context explicitly or via tested Reactor Context mechanisms.

### 18.3. Cookie Jars Are Not Equivalent to HTTP Client Instances

A shared JDK `CookieManager` or Apache HC5 `CookieStore` serving multiple users can mix sessions. **Reuse transport, never share user authentication state.** If an upstream requires cookie-authenticated user sessions, use a session vault partitioned by tenant/principal/session/upstream with per-request `Cookie` headers and proper parsing/scoping, or bounded per-session client lifecycles.

## 19. Pagination, Streaming, and Caching: Policies Cannot Be "Generic-All"

The integration layer handles varied traffic shapes:

| Operation | Data Shape | Adapter Responsibility |
|---|---|---|
| Inventory GET | Small JSON object | DTO + validation |
| Pricing POST | Generic envelope holding quote | Type token + business status |
| Orders list | Cursor/`hasMore`, many pages | EOF, `maxPages`, cycle guard |
| Report download | GB file | Stream to temp, checksum, deadline |
| Notifications | NDJSON/SSE | `Flux` stream, cancellation, reconnect |
| User profile | Personalized JSON | Auth context/cache isolation |
| Payment charge | Side effect | Idempotency/reconciliation |

Never provide a `getAll(url, pageSize, Class<T>)` assuming "stop on empty page" fits every API; some endpoints return empty non-terminal pages. Nor is a generic `download(url) -> byte[]` safe for large files.

### 19.1. Pagination Must Preserve Contracts and Guards

The adapter handles 0-based vs. 1-based `page`, opaque `nextCursor`, `hasMore`, HTTP `Link rel=next`, and metadata consistency; the paginator enforces `maxPages`, `maxItems`, deadlines, and cursor-cycle detection. If `maxPages` is hit while `next` remains, return an incomplete/typed error rather than silently completing. This sits **close to the downstream contract**, not in a generic retry utility.

### 19.2. Streaming Requires Bounded Memory End-to-End

`Flux<DataBuffer>` followed by `collectList()` is no longer bounded-memory streaming. `BodyHandlers.ofByteArray()` on a 2 GB PDF risks OOM. File/report adapters must use streaming sinks, temp files/atomic publishing, size/disk quotas, and response close/cancellation handling. Business code can receive `ReportFileReference` or `Mono<ReportFileReference>` instead of full `byte[]`.

### 19.3. Cache Keys Must Reflect Business Identity

Pricing responses can depend on promotions, tenants, and currencies; Inventory depends on warehouses and freshness; User Profiles depend on principals. A shared cache engine must never blindly use `URL.toString()` as the cache key for all responses. Personalized responses require identity-aware keys or `no-store` policies. HTTP `Cache-Control` does not automatically govern custom Redis/Spring Cache entries.

## 20. Observability: Share Conventions, Never Share Error Meanings

Every outbound operation needs enough observability to answer: which upstream failed, which operation, what real status, how many retries, how long it took, and whether it stopped for business or transport reasons?

| Suggested Field | Example | Rule |
|---|---|---|
| `downstream.service` | `partner-inventory` | Stable logical name |
| `operation` | `check-availability` | Never raw URL |
| `http.request.method` | `GET` | Actual HTTP method |
| `http.response.status_code` | `503` | Actual HTTP status, never faked business code |
| `dependency.failure_kind` | `TRANSPORT`/`HTTP`/`CONTRACT` | Clear classification |
| `business.outcome` | `STOCK_UNKNOWN` | Only where domain semantics exist |
| `retry.attempts` | `2` | Count initial attempt explicitly |
| `circuit_breaker.state` | `CLOSED`/`OPEN` | Per dedicated breaker |
| `pool.pending` | `3` | Saturation pressure |
| `operation.duration_ms` | `1250` | Overall operation |
| `fallback.used` | `true` | Never hide stale fallbacks |
| `tenant.scope.ref` | opaque non-sensitive | Only when cardinality is bounded |
| `request.correlation_id` | approved opaque ID | Never log session secrets |

These metric names are suggested conventions, not claims that Micrometer/OpenTelemetry emit these exact fields automatically. Never use request IDs, user IDs, tokens, URI queries, or raw exception messages as high-cardinality metric labels.

### 20.1. Shared Interceptors Should Know Infrastructure Only

An interceptor can open spans, attach approved `traceparent`/correlation headers, measure durations, and redact credentials. It **must not** decide `409=payment already charged` or `404=SKU not found`. Those meanings belong in adapters.

### 20.2. Tracing Does Not Replace Deadlines

A long trace shows that a request was slow, but does not stop an HTTP client from retrying past its SLO. Metrics/logging provide observability; timeouts, cancellation, and bulkheads are separate enforcement controls. Use both.

## 21. Three-Level Testing: Application, Adapter, Transport

Separating test tiers reveals where a failure lives and avoids locking business code to a specific HTTP implementation.

### 21.1. Application Unit Tests Using Fake Ports

```java
final class FakeInventoryPort implements InventoryPort {
    @Override
    public Availability checkAvailability(
            StockQuery query, RequestContext context) {
        return new Availability(
                query.sku(), 10, true);
    }
}
```

Create fakes for `PricingPort`/`PaymentPort` as well; `CheckoutService` tests can prove:

- Never charges when stock is insufficient.
- Never charges when quote total/currency mismatches.
- `Payment.charge` is called at most once for the same intent/key.
- Pending-reconciliation payments are never treated as declined/succeeded.
- `OrderApplicationService` needs no `MockRestServiceServer` to test business rules.

That is the payoff of ports: **test the domain without simulating URIs, JSON, or HTTP statuses**.

### 21.2. Adapter Contract Tests Using Spring MockRestServiceServer

In Spring Framework 6.1, `MockRestServiceServer` can bind to `RestClient.Builder` in test configs to verify URI calls, methods, decoding, and mapping. Illustrative example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

@Test
void inventoryAdapterMapsWireToAvailability() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.partner.example");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    server.expect(requestTo(
            "https://inventory.partner.example/v1/stock/SKU-1"))
            .andRespond(withSuccess(
                    """
                    {
                      "status":"OK",
                      "payload":{
                        "sku":"SKU-1",
                        "freeToSell":12
                      }
                    }
                    """,
                    MediaType.APPLICATION_JSON));

    RestClient client = builder.build();
    // Create InventoryRestAdapter with a fake credential provider
    // and this RestClient, then invoke the port:
    InventoryPort adapter =
            testInventoryAdapter(client, fakeCredentials());

    Availability result = adapter.checkAvailability(
            new StockQuery("SKU-1", 5),
            testRequestContext());

    assertEquals(12, result.availableQuantity());
    server.verify();
}
```

`testInventoryAdapter`, `fakeCredentials`, and `testRequestContext` are application test fixtures to implement. The snippet illustrates verifying mapping and request boundaries, not a standalone copy-pasteable test. Add assertions for redacted `Authorization`, request method, `Content-Type`, and 404/503 mapping.

### 21.3. HTTP Integration Tests Using a Real Mock Server

`MockRestServiceServer` does not prove TLS handshakes, connection pool leases, proxies, real timeouts, or stream cancellation. Use an appropriate mock HTTP server to test:

- 429/503 statuses, `Retry-After`, empty bodies/wrong `Content-Type`.
- Slow headers, slow bodies, socket resets mid-response.
- Redirects to off-allowlist hosts, SSRF attempts.
- TLS certificate mismatches, mTLS identities.
- Multipart uploads/file streaming, memory limits.
- 50 concurrent user requests, cookie/session isolation.
- Connection pool exhaustion, cancellation, and graceful shutdown.
- Retry layering and `Idempotency-Key` stability.
- HTTP/2 multiplexing when actually used.

Tests should assert **proper adapter behavior** and network attempt counts, not merely `HTTP 200`. For Payment timeouts, assert no second charge request is issued if forbidden by contract.

### 21.4. Architecture Tests Enforcing Dependency Direction

Use ArchUnit, static checks, or code-review rules:

- Application/domain does not import `org.springframework.web.client.RestClient`, `WebClient`, or `java.net.http.HttpResponse` when port contracts do not require them.
- Upstream DTOs stay inside their respective integration packages.
- Shared HTTP infrastructure never imports business adapters to classify domain-specific errors.
- No application code calls arbitrary URIs via a generic helper.
- Never expose `Object`/raw `Map`/`ResponseEntity` in business ports when typed domain models belong.
- No global `CookieManager` for delegated sessions.
- No unsafe SSL trust-all helpers.

Rules should match the chosen architecture rather than banning technologies mechanically; for instance, a reactive app may intentionally return `Mono<Quote>` from a port, which is an interface choice rather than an automatic defect.

## 22. When Is a Shared HTTP Helper Actually a Good Choice?

Avoid extremes: **not every shared abstraction is wrong**. A helper is valuable when its responsibility is small, its contract is clear, and it contains no business decisions.

### 22.1. Justified Shared Utilities

| Shareable Utility | Condition |
|---|---|
| Building `RestClient.Builder`/`HttpClient` with TLS/metrics defaults | Validated configuration and secret isolation |
| Applying `requestId` or trace headers | Allowlisted headers only, never log credentials |
| Bounded error previews | Never decides business error codes |
| Executing retry primitives | Caller supplies per-operation policy and explicit budget |
| URI origin validation | Checks scheme/host/port/redirects, rejects arbitrary URLs |
| Jackson `ObjectMapper` setup | Modules/limits aligned across adapters |
| Connection pool factories | Explicit lifecycle and resource budgets |
| Mock HTTP test fixtures | Free of business logic |

### 22.2. Ask the "Reason to Change" Question

If changing one Inventory rule forces editing a shared utility and breaks Pricing tests even though Pricing's contract never changed, the abstraction is likely wrong. If upgrading tracing headers benefits all three adapters without touching any mapping, the shared infrastructure boundary is healthy.

**The "reason to change" test:** A class should have a cohesive reason to change. `InventoryRestAdapter` changes when the Inventory API changes; `CommonHttpTracing` changes when the tracing spec changes. `UniversalHttpClient` changing whenever *any* API changes signals high coupling.

### 22.3. When a Generic Gateway Is the Product Itself

A reverse proxy, API gateway, observability proxy, or HTTP debugging tool **may** legitimately need an API accepting arbitrary methods/URIs/headers; that is **its product contract**, not an automatic anti-pattern. Even then, it requires strict origin policies, auth scopes, header filtering, size limits, quotas, streaming, and routing.

Conversely, an `OrderService` that already knows Inventory/Pricing/Payment has no reason to pretend to be a transparent HTTP proxy. Never cite gateway requirements to excuse `Object execute(String url, ...)` inside a domain service.

## 23. Refactoring an Existing "God HTTP Client" Without Disrupting Production

You do not need to replace everything at once. Use a **strangler / migrate-by-operation** strategy, starting with the riskiest and easiest-to-verify use cases.

### Step 1. Map Outbound Dependencies

Build an inventory of all operations calling the shared utility:

| Operation | Upstream | HTTP Method | Auth Mode | Response Shape | Retry? | Sensitive Data? |
|---|---|---|---|---|---|---|
| stock lookup | Inventory | GET | Service token | Inventory JSON | Bounded | Tenant |
| quote | Pricing | POST | Scoped OAuth | Envelope | Per contract | Cart/price |
| charge | Payment | POST | mTLS + key | Payment status | No blanket retry | Payment |
| report download | Reporting | GET | Service OAuth | Binary file | Range/GET safe | PII |
| feed subscribe | Events | GET | Delegated token | NDJSON/SSE | Reconnect | User |

Never apply a single global `maxAttempts`/timeout/fallback across distinct rows.

### Step 2. Write Characterization Tests Before Changing Code

Capture current behavior with a mock HTTP server:

- Paths, query encoding, and headers/`Authorization`.
- 2xx/4xx/5xx statuses and business codes.
- Missing fields, error envelopes, size limits.
- Current timeout/retry behavior, including **bugs that need fixing**.
- Multi-tenant cookie/cache isolation.
- Payment attempt counts and idempotency.
- File streaming/cancellation.

Characterization tests document legacy behavior to assess blast radius, while new acceptance tests must specify **desired behavior**; do not freeze vulnerabilities just because old tests pass.

### Step 3. Place Small Ports at the Application Boundary

For example, replace:

```java
Object data = commonHttp.call(
        service, "GET", url, null, headers, Object.class);
```

with:

```java
Availability stock =
        inventoryPort.checkAvailability(query, context);
```

You do not need to swap the HTTP engine yet. The new adapter can reuse **managed transport** to reduce migration risk, as long as it stops inheriting flawed state/policies.

### Step 4. Migrate One Operation at a Time to Dedicated Adapters

Suggested priority:

1. Payment charges, login/session flows, and operations with high security/side-effect risk.
2. Personalized APIs needing separate cookies/tenants/caches.
3. APIs with distinct error envelopes and fallback rules.
4. High-volume read APIs and pagination/streaming needing budgets.
5. Remaining endpoints.

Never refactor an entire app via global search-and-replace returning `Object` or a new generic interface carrying the same 15 flags.

### Step 5. Compare Behavior Against Mock Server/Staging

For each migrated operation, run unit tests, adapter contract tests, and necessary TLS/proxy integration tests. Verify:

- Request counts and retry layering.
- Auth scope/redirect leaks.
- Typed DTO elements instead of `LinkedHashMap`.
- Errors not masked as success fallbacks.
- Timeouts/deadlines, pool leases, and cancellation.
- Tenant/cache isolation.
- `Idempotency-Key` stability.

### Step 6. Remove Dead Utility Branches

Once all call sites for an operation use its port/adapter, delete the business logic in the shared utility (when no callers remain), leaving only stable technical infrastructure. Code owners decide actual deployment; this lesson explains the process rather than refactoring an external repo.

### 23.1. Can Feature Flags Be Used?

Yes—for safe, observable read-only operations, gradual rollouts or shadow reads can compare data **within permitted scope**. Never shadow-call a POST charge because it creates side effects. When traffic carries PII/financial data, shadowing adds privacy, idempotency, quota, and consistency risks; never enable it casually just for convenience.

### 23.2. Ports Do Not Force Microservices

Ports and adapters are **modular boundaries within the same application**. They do not require separate deployments, extra network hops, or adding an event bus. The goal is controlling change and testability, not multiplying service count.

## 24. Contract Ownership, Versioning, and Compatibility

A shared utility causes ripple effects when an upstream upgrades API versions. Per-upstream design isolates schema changes.

### 24.1. Wire DTOs Differ from Domain DTOs

Inventory API v1:

```json
{"status":"OK","payload":{"sku":"SKU-1","freeToSell":12}}
```

Inventory API v2:

```json
{"state":"AVAILABLE","stock":{"sku":"SKU-1","available":12}}
```

Both can map to `Availability` if business semantics match. Adapters v1/v2 or a version-aware mapper handle the difference. The domain never needs to know about keys like `payload` or `stock`.

### 24.2. Do Not "Solve" Every Schema with `Map<String, Object>`

```java
Map<String, Object> response = commonHttp.get(url);
Object value = response.get("data");
```

This looks easy to use but sacrifices type safety, delays mapping errors, and is hard to verify. For generic JSON envelopes, use Jackson `TypeReference<ApiEnvelope<PageData<OrderDto>>>` or Spring `ParameterizedTypeReference<...>`, validating null/missing fields, error codes, and field semantics inside the adapter.

### 24.3. One Vendor with Multiple API Versions

You can separate `InventoryV1Adapter` and `InventoryV2Adapter`, both implementing `InventoryPort`, and select via valid configuration/rollout toggles. If two adapters differ by only a few field mappings, mapper helpers can be shared, but never mask version mismatches with raw casts or silent defaults.

### 24.4. OpenAPI-Generated Clients Do Not Replace Domain Ports

Generated clients provide schema typing and API endpoint boilerplate. However, you still likely need:

- Mapping wire DTOs to the domain.
- Business code validation.
- Per-operation timeout/retry/circuit-breaker policies.
- Auth identity/tenant isolation.
- Cache/fallback semantics.
- Lifecycle and observability.
- Contract tests, especially when provider behavior diverges from the spec.

Wrap generated clients behind a domain port; never force business services to depend on the vendor's entire API spec.

## 25. End-to-End Use Case: A Pricing Outage Must Not Unbalance Payment

Suppose `CheckoutService` has a 4-second total deadline and three dependencies:

```text
Inventory: 120 ms → 200 OK, 12 units available
Pricing:   503 → retry per policy → 503 → breaker opens
Payment:   not called because no valid quote exists
```

**Proper design:**

- `InventoryRestAdapter` maps stock per contract.
- `PricingRestAdapter` reports `PricingUnavailable` with safe diagnostics; domain rejects checkout without a valid quote.
- `PaymentRestAdapter` is never called because preconditions failed.
- Pricing's open breaker does not trip Payment's or Inventory's breakers.
- Logs contain no payloads or tokens.
- Checkout returns a dependency-failure state with retry guidance if allowed by business rules.
- Never fall back to `quote=0` just because a generic utility registered a default.
- Remaining deadline is tracked across the whole workflow, never reset infinitely on retries.

Variant: Pricing succeeds, then Payment times out after sending POST charge:

```text
Inventory OK
Pricing OK
Payment POST body sent
Socket read timeout
Remote charge state UNKNOWN
```

**Proper design:** `PaymentPort` reports an unknown outcome; the application persists the payment intent/idempotency key and runs status inquiry/reconciliation per contract. Never call `UniversalHttpHelper.retry(POST)` with a fresh key. This is why integration clients must never share one universal retry/exception mapper for all APIs.

### 25.1. Failure Domains Differ from Transaction Boundaries

Isolating integration adapters/HTTP clients does not turn distributed checkout into an ACID transaction. You may need sagas, reservations, outboxes, idempotent operations, and reconciliation. Never confuse "HTTP layer returned success" with "business transaction safely committed."

### 25.2. One Service Observing a Consistent Source of Truth

If Inventory reads from a stale cache while Pricing fetches a fresh quote, the application must decide how much data skew is acceptable. Shared transport metrics cannot solve consistency; ports can carry timestamps/versions/provenance so business logic can validate freshness.

## 26. Architecture and Network-Fault Testing Matrix

| Scenario | Setup | What Must Be Proven |
|---|---|---|
| Inventory renames JSON field | Wire contract v2 fixture | Only Inventory mapper/adapter changes |
| Pricing changes HTTP 200 business code | New error envelope | Pricing fails cleanly, no zero fallback |
| Payment POST response lost | Server accepts body then resets | Never auto-recharges with a new key |
| Payment duplicate request | Same idempotency key | Reconciles per partner contract |
| Inventory GET 503 | HTTP mock | Bounded retry, never treats as stock=0 |
| Pricing POST 503 | HTTP mock | Retries only per contract, not blanket |
| HTTP 429 + Retry-After | Vendor throttles | Honors quota and deadline |
| HTTP 401 | Expired token | Refreshes exact scope, never uses another user |
| HTTP 403 | Unauthorized tenant | Never falls back to service-admin |
| HTTP 404 Inventory | Unknown SKU | Maps typed not-found, no HTTP class in domain |
| HTTP 404 Payment | Unknown charge | Does not use Inventory's not-found mapper |
| TLS invalid certificate | HTTPS mock | Fails closed, no trust-all |
| Proxy 407 | Corporate proxy | Proxy error, not mapped as generic 503 |
| Redirect to unknown host | 302 Location outside allowlist | Does not leak bearer/Cookie |
| Alice/Bob session cookies | Concurrent calls | Session states isolated despite shared pool |
| Cache key missing tenant | Same URI, different users | No cross-user data |
| JSON root mismatch | Array vs. envelope | Contract failure, no raw cast |
| Huge error body | 10 MB HTML | Bounded error capture |
| 1 GB file response | Slow streaming | No full-body heap buffering |
| Mid-response cancel | Client stops | Streams/buffers/leases released |
| Slow upstream | Server drips bytes | Overall deadline cuts off properly |
| Pool exhausted | Many parallel requests | Bounded wait/bulkhead/failure |
| Three-layer nested retries | Mock counts HTTP calls | No unintended amplification |
| Pricing circuit OPEN | 503 threshold | Inventory/Payment remain unblocked |
| Metrics/trace redaction | Requests with secrets | No `Authorization`/Cookie leakage |
| Inventory schema change | New DTO fixture | Domain port/API stays stable |
| Upgrade HTTP library | JDK→Apache/RestClient | Application behavior unchanged |
| Parallel tenants | 100 principals | Identities and cached responses isolated |
| Shutdown | Active network work | Client/pool lifecycle handled properly |
| Multiple reactive subscribers | WebClient flux | No shared mutable per-user state |

### 26.1. Count Network Attempts, Not Just Status 200

With `maxAttempts=3`, the mock server must assert at most 3 requests at the final policy layer, including any decorators. Asserting only "succeeded after retry" does not prove there is no HTTP attempt amplification.

### 26.2. Prove Domain Independence from HTTP

An architecture test should show `OrderApplicationService` still compiles and passes tests when `InventoryRestAdapter` is swapped for `FakeInventoryPort` without importing `RestClient`/`HttpHeaders`/`ResponseEntity` into the domain.

### 26.3. Never Use Live Production Credentials for Fault Injection

TLS, cookie leak, payment timeout, and POST idempotency tests must use local/mock vendor sandboxes with synthetic credentials and synthetic card/order data. Never reproduce double-charge scenarios against production accounts; observe production via redacted metrics/logs.

## 27. Review Checklist Before Adding an Integration Client

- [ ] Clear owner for the upstream contract and endpoint version.
- [ ] What business capability does the application need? Is the port named by intent?
- [ ] Port does not accept arbitrary URLs/methods/`Object` unless proxy semantics are required.
- [ ] Wire DTOs/envelopes and domain DTOs are cleanly separated.
- [ ] Adapter owns URI templates/query encoding.
- [ ] HTTP statuses, transport errors, decode errors, and business errors are classified distinctly.
- [ ] HTTP 200 + business failure is never counted as success.
- [ ] No generic null/empty/false fallback hiding dependency failures.
- [ ] Clients/connectors are reused; never created per request.
- [ ] TLS trust, hostname verification, and mTLS scope match the exact upstream.
- [ ] User tokens are never placed into global default headers.
- [ ] `CookieStore`/session state is never shared across delegated user sessions.
- [ ] Endpoints/redirects/next links enforce anti-SSRF allowlists.
- [ ] Raw browser `Cookie`/`Authorization` headers are never forwarded to other services.
- [ ] Connect/pool/read/operation timeouts are distinguished.
- [ ] Multi-step workflows enforce an overall deadline.
- [ ] Clear retry owner; no stacked retries exceeding budgets.
- [ ] Idempotency decided per operation, especially POST/Payment.
- [ ] POST unknown outcomes go to reconciliation rather than blind retry.
- [ ] Circuit breakers/bulkheads/rate limits scoped per failure domain and quota.
- [ ] Never use one shared breaker blocking all upstreams.
- [ ] Cache keys include tenant/scope/query/version or use explicit `no-store`.
- [ ] File streaming never buffers full bodies; uses temp/size/quota/cancel controls.
- [ ] Pagination enforces EOF contract, `maxPages`, `maxItems`, and cycle guards.
- [ ] Generic JSON types use `TypeReference`/`ParameterizedTypeReference` properly.
- [ ] Request/response/error logging is redacted.
- [ ] Tracing/metrics carry operation names/stop reasons, never raw URLs/tokens.
- [ ] DTO/API schema changes are tested with independent fixtures.
- [ ] Application tests mock ports rather than HTTP.
- [ ] Adapter tests verify URI/status/DTO/error mapping.
- [ ] Integration tests cover 429/503/TLS/timeout/cancel/redirect.
- [ ] No shared mutable headers/`currentUser`/`currentCookie`.
- [ ] Cleanup and close policies exist per adapter's client/pool.
- [ ] Upgrading SDK/libraries leaves domain APIs unaffected.
- [ ] Explicit justification and review required before expanding any shared HTTP utility.

## 28. Common Mistakes and Fixes

| Anti-Pattern | Consequence | Alternative Design |
|---|---|---|
| `UniversalHttpHelper` accepting any URL/method/body | Wrong policies, SSRF, lost type safety | Typed adapters and trusted origins |
| Interface `execute(String, Object, Class)` | Business knows HTTP details | Business-intent ports |
| Adding a `switch(service)` for every new upstream | Large blast radius | Dedicated adapters |
| Raw `Map<String, Object>` for all responses | Late casting bugs | Typed DTOs + validators |
| Global `retry=3` across all HTTP methods | Double charges or retry storms | Operation-specific retries |
| Treating POST timeout as failed transaction | Duplicate side effects | Unknown outcome + reconciliation |
| Always turning 404 into `Optional.empty` | Wrong semantics across APIs | Per-adapter status mapping |
| Turning 503 into `List.of()`/`false` | Silent incomplete data | Typed dependency failures |
| Global bearer token in `defaultHeader` | Cross-host/user leakage | Per-request credential scoping |
| Shared user `CookieManager` | Cross-user session leakage | Partitioned session store |
| Trust-all TLS helper | Credential interception | Secure TLS defaults |
| Calling any `Link next` URL blindly | SSRF | URI allowlist + redirect validation |
| One breaker for all upstreams | Cross-service failure cascade | Named breakers/failure domains |
| One unquota'd pool for all traffic | Starvation | Bounded concurrency/isolation |
| Uniform default timeout | Broken SLOs | Per-client budgets/deadlines |
| Returning `ResponseEntity<Object>` to business | Leaky abstraction | Domain results/exceptions |
| URL-only cache keys | Cross-tenant data leak | Identity-aware cache/`no-store` |
| Unbounded `Flux` + `collectList` | Memory blowup | Streaming bounded sinks |
| Reading cookies/tokens from mutable static fields | Races/context leaks | Immutable `RequestContext` |
| Creating `RestClient`/`HttpClient` per request | Pool overhead | Application-scoped clients |
| Forcing one envelope DTO across all vendors | Schema mismatches | Per-vendor wire DTOs |
| Mocking HTTP in every domain unit test | Tests coupled to transport | Fake ports |
| Testing only status 200 | Misses business/schema failures | Contract/fault tests |
| Shared utility logs full bodies to debug | Exposes PII and large buffers | Redacted structured logs |
| Library upgrade breaks domain APIs | Excessive coupling | Stable ports + replaceable adapters |

## 29. Self-Check Questions

1. From what reasonable need does an overly broad shared HTTP utility usually start?
2. What signs show a shared helper has become a "God HTTP client"?
3. What does "share mechanisms, separate policies" mean?
4. How do connection pools and cookie jars differ in sharing scope?
5. Why is `execute(String url, Object body)` a leaky abstraction for `OrderService`?
6. What characterizes a business-oriented outbound port?
7. Where should URI templates and HTTP status mappings live?
8. Should wire DTOs appear directly in the domain? Why or why not?
9. When can a single adapter cover multiple endpoints?
10. Must one vendor always use only one `RestClient` bean?
11. Is a generic `ApiEnvelope<T>` safe across every vendor?
12. Which layers should be affected by an Inventory schema change from v1 to v2?
13. Why should `freeToSell` be `Integer` in the wire DTO when missing fields must be detected?
14. Does HTTP 404 from Inventory mean the same as HTTP 404 from Payment?
15. If a Payment POST times out, can we conclude payment failed?
16. Should a new idempotency key be generated on every retry?
17. Why is global `retry=3` dangerous when 3 retry layers exist?
18. How can an application-wide circuit breaker block the wrong upstream?
19. How does a bulkhead differ from a rate limiter?
20. Does a per-page request timeout replace the overall checkout deadline?
21. Why shouldn't large file downloads return `byte[]` from a general utility?
22. Does an empty GET page always signify pagination EOF?
23. What risk comes from sharing Alice's bearer token `defaultHeader` with Bob?
24. Does a configured base URL automatically stop SSRF if absolute URIs are still accepted?
25. Why must Reactor `Context` vs. `ThreadLocal` be considered with `WebClient`?
26. When should `RestClient` and `WebClient` be used together?
27. Which concerns can a shared client factory handle?
28. Should a shared error mapper decide payment declines?
29. What is wrong with falling back to `stock=0` on HTTP 503?
30. How can a URL-only cache key cause cross-tenant leaks?
31. Does testing only status 200 prove contract compliance?
32. Which dependency directions should architecture tests forbid?
33. Does a generated OpenAPI client replace a domain port?
34. How do characterization tests help before refactoring?
35. Why shouldn't you shadow-call a POST charge?
36. What advantage does per-operation refactoring have over a big-bang rewrite?
37. When is a generic gateway accepting arbitrary HTTP methods actually justified?
38. How many concurrent operations can one physical HTTP/2 connection carry?
39. When should a token/session vault be used instead of a singleton `CookieManager`?
40. How do you measure the "blast radius" of changing a downstream contract?

## 30. References and APIs

- **Java SE 21 HttpClient:** [Oracle Javadoc — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html). Separating shared engines from request-specific identities and status/body contracts.
- **Spring Framework 6.1 RestClient:** [REST clients reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) and [RestClient Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestClient.html). Covers builders, `retrieve`, `exchange`, converters, and generic response types.
- **Spring WebClient:** [Reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html), [WebClient Javadoc 6.1](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/reactive/function/client/WebClient.html). Reactor publishers, connectors, codecs/cancellation.
- **Spring Boot 3.3:** [Spring Boot 3.3 reference](https://docs.spring.io/spring-boot/3.3/reference/index.html), configuring `RestClient.Builder`, `WebClient.Builder`, configuration properties, and observability.
- **Apache HttpClient 5:** [HttpComponents](https://hc.apache.org/httpcomponents-client-5.5.x/index.html), connection managers, request execution contexts, cookie stores, and timeout semantics; verify actual version in dependency tree.
- **Resilience4j:** [Guide](https://resilience4j.readme.io/), circuit breaker, retry, rate limiter, and bulkhead patterns; choose policies per operation.
- **HTTP standards:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) on HTTP methods/statuses/idempotency; [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111) on caching semantics; [RFC 8288](https://www.rfc-editor.org/rfc/rfc8288) on `Link next` and pagination.
- **RFC 9457:** [Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), structured HTTP error format; do not assume every vendor follows it.
- **Domain patterns:** Ports and Adapters / Hexagonal Architecture, Domain-Driven Design anti-corruption layer, Strangler Fig migration, Saga, and transactional outbox patterns. These are design guides; choose abstraction depth proportional to system scale.

**Scope limits:** Code in this lesson is instructional for Java 21, Spring Framework 6.1, and Spring Boot 3.3; add missing packages/imports/DTOs/exceptions and verify connectors, timeouts, TLS, retries, JSON contracts, and quotas in your project's runtime. This is STEP 4 knowledge content; STEP 6 academic QA/refactoring is performed separately.

**Key Takeaway:** Avoid turning the integration layer into one utility authorized to call every URL, apply every retry, parse every envelope, and choose every fallback. **Anchor boundaries at typed application/domain ports and per-upstream-capability adapters**, while reusing purely technical transport pieces: TLS defaults, pooling, tracing, metrics, codecs, and retry primitives. Inventory, Pricing, and Payment must retain **independent identities, HTTP contracts, error models, timeouts, idempotency, and circuit-breaker policies**. Good design lets you swap an HTTP engine or one partner's schema without forcing business code or other adapters to change, while preventing credential leakage, retry storms, silent fallbacks, and duplicate side effects.
