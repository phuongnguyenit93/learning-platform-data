# Integration DTOs and Separation from Entities or Internal Domain Models

When building an HTTP client that calls an external service, one seemingly time-saving choice is to decode JSON directly into a JPA entity or a domain object used across the entire system. This approach causes a small change from a partner API — renaming a field, adding a status, or changing how money or time is represented — to propagate into the database, business rules, controllers, and internal tests.

An **Integration DTO (Data Transfer Object)** is a model representing data at the **integration boundary**, following the contract of the called service. A **Domain model** represents the application's business concepts, rules, and invariants. A **Persistence entity** represents how the application stores data. These three models may contain some similar fields, but they have *different reasons to change*; they should not be treated as one.

This lesson belongs to the **Contracts and Data** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The focus is on designing a reliable HTTP client: URI/HTTP status, response decoding, validation, mapping, model separation, error handling, timeouts, retries, security, observability, and contract testing when upstream changes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an integration DTO, a domain model, a persistence entity, and the application's own response DTO.
2. Explain why you should not pass raw JPA entities or external DTOs across multiple layers.
3. Design an adapter/anti-corruption layer that converts external data into internal data types.
4. Write DTOs that accurately reflect a partner's field names, nullability, and JSON structure.
5. Validate untrusted data at the boundary: identifiers, enums, quantities, money, time, and consistency.
6. Separate HTTP/transport/schema errors from business errors and fallback policies.
7. Evolve contracts when upstream adds, removes, or renames fields without breaking the domain.
8. Use Spring RestClient, WebClient, or JDK HttpClient without coupling the domain to an HTTP library.
9. Build a test suite covering mapping, contracts, HTTP integration, and abnormal scenarios.

## 2. Four Models Commonly Confused

| Type | What does it represent? | Who owns it? | Typical dependencies |
| --- | --- | --- | --- |
| **Integration DTO** | JSON/XML/protobuf per partner API | Integration adapter | Jackson, field-name annotations, external version |
| **Domain model** | Application concepts and invariants | Domain layer | Value types, rules, business behavior |
| **Persistence entity** | Data storage and query structure | Persistence adapter | JPA/Hibernate, database schema |
| **Inbound/API response DTO** | HTTP contract the application exposes to callers | Inbound adapter | JSON fields, API version, serialization |

Example of an inventory management system calling a Partner Inventory API:

~~~text
               Outbound HTTP client
                       |
                       v
            PartnerInventoryDto
           field: available_units
                       |
                DTO mapper/validator
                       |
                       v
                InventorySnapshot
           type: Sku, Money, StockStatus
                       |
             +---------+---------+
             |                   |
             v                   v
       Application service   Persistence mapper
             |                   |
             v                   v
       StockSummaryResponse  InventoryEntity
             |                   |
             v                   v
         HTTP caller           Database
~~~

The dependency direction should be clear: **adapters know the domain**, while **the domain does not need to know Jackson, Spring WebClient, or JPA**. A change in partner JSON is absorbed in the DTO and mapper; a change in database tables is absorbed in the persistence adapter.

### Having the same field name does not mean the same model

- A DTO might store price as an integer in minor units, such as 129900 VND.
- The domain might use a Money type containing amount and currency.
- An entity might store amount and currency in two columns suited to the database.
- The API returned to callers might use a decimal string with a currency label and a stale-data warning.

Repeating some information across models is intentional to protect **change boundaries**, not redundant design by default.

## 3. Risks of Sharing DTOs, Entities, and Domain Models

### 3.1. Partner API field renames break business logic

Old version:

~~~json
{
  "sku": "SKU-817",
  "quantity": 12
}
~~~

New version:

~~~json
{
  "item_code": "SKU-817",
  "available_units": 12
}
~~~

If the domain or JPA entity is directly bound to JSON field names, this change can require edits across many classes. With a separate integration DTO, only the DTO and mapper change; the domain still understands "SKU has 12 available units".

### 3.2. Entities contain internal metadata that should not leak

An entity may contain:

- Database IDs, version locks, created/updated timestamps.
- Moderation flags, audit details, lazy-loaded associations.
- Internal prices, partner info, reconciliation state.
- Columns serving only persistence mechanics.

Directly serializing an entity can unintentionally expose fields or trigger extra queries due to lazy loading. Even if annotations currently hide some fields, refactoring an entity can inadvertently alter the HTTP contract.

### 3.3. External DTOs have different semantics from the domain

A partner may return status "B" (backorder), whereas the domain calls it "AVAILABLE_LATER". The partner sends prices in minor units while the domain calculates with Currency; or upstream allows null on a field the domain requires. Passing the raw DTO into the business layer causes conversion rules to be duplicated throughout the system.

### 3.4. ORM lifecycle leaks into the HTTP client

A JPA entity has managed/detached state, lazy associations, proxies, and dirty checking. If an HTTP client populates an entity directly, an operation intended solely as "reading a response" can cause persistence side effects or corrupt transactional state. A boundary DTO should not be an entity actively managed by Hibernate.

## 4. Data Boundary Design Principles

A pragmatic design applies these principles:

1. **One owner per contract:** the partner owns the external API, while the application owns its domain, database, and public API.
2. **Deserialize at the adapter:** the HTTP response becomes a DTO at the layer communicating with upstream.
3. **Validate before entering the domain:** never assume upstream data is valid just because HTTP returned 200.
4. **Map intentionally:** translate names, units, time types, enums, identifiers, and semantics in a single place.
5. **Keep infrastructure annotations out of the domain:** avoid Jackson/JPA/Spring dependencies unless there is a clear architectural reason.
6. **Distinguish schema-valid from business-valid:** JSON that parses cleanly can still be logically invalid.
7. **Do not lose meaningful information:** unknown statuses or nulls need explicit policies rather than silently becoming zero.
8. **Error paths are also part of the contract:** timeouts, 404, 429, 5xx, decode errors, and contract errors must have distinct semantics.
9. **Test mappers independently of the network:** mapping is logic that can be tested completely offline.
10. **Optimize after measuring:** mapping has a cost, but it is rarely the primary bottleneck compared to network, JSON parsing, and database I/O.

## 5. Running Example: Partner Inventory API Contract

Suppose the application calls:

~~~http
GET /v1/inventory/SKU-817 HTTP/1.1
Host: inventory.partner.example
Accept: application/json
~~~

The partner returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "inventory-sku817-v14"
~~~

~~~json
{
  "item_code": "SKU-817",
  "inventory_state": "IN_STOCK",
  "available_units": 12,
  "unit_price_minor": 129900,
  "currency_code": "VND",
  "observed_at": "2026-12-11T08:00:00Z"
}
~~~

In this illustrative contract:

- item_code is the partner-side SKU.
- inventory_state has three known values: IN_STOCK, OUT_OF_STOCK, BACKORDER.
- available_units is a non-negative integer, not a committed order quantity.
- unit_price_minor is an integer in the smallest currency unit per ISO 4217; for VND, default fraction digits are 0.
- currency_code is a three-letter currency code.
- observed_at is when the inventory data was recorded by the source system, in UTC in an Instant-compatible RFC 3339 format.

This is an **assumed contract for the lesson**, not a real API from a verified provider. In a real project, you must use the OpenAPI/JSON Schema/partner documentation and clarify every field before mapping.

### DTOs only describe data crossing the wire

With Java 17+, Spring Framework 6 and Jackson support records:

~~~java
package example.integration.partner;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
public record PartnerInventoryDto(
        @JsonProperty("item_code") String itemCode,
        @JsonProperty("inventory_state") String inventoryState,
        @JsonProperty("available_units") Integer availableUnits,
        @JsonProperty("unit_price_minor") Long unitPriceMinor,
        @JsonProperty("currency_code") String currencyCode,
        @JsonProperty("observed_at") String observedAt
) {}
~~~

**Why use Integer/Long wrappers instead of int/long?** When a JSON field is absent or null, wrappers allow detecting missing data before mapping. With primitives, a missing field can become the default value 0 under certain configurations, masking a contract error.

**Why is inventoryState a String?** External enums can introduce new values the client does not yet know. Accepting a string and mapping with validation lets you handle unknown values deliberately, rather than accidentally equating a new value with a valid domain status.

**Why ignoreUnknown = true?** Ignoring *unrelated new fields* supports additive evolution. However, required domain fields must still be explicitly validated; ignoreUnknown must not be treated as a license to accept invalid data.

### Request DTOs also need their own boundary

If upstream accepts a JSON request, create a separate outbound DTO matching the partner's contract. Do not serialize raw command/domain objects because they may contain fields the partner does not need or expose internal data. For example:

~~~java
package example.integration.partner;

import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerReservationRequest(
        @JsonProperty("item_code") String itemCode,
        @JsonProperty("requested_units") int requestedUnits,
        @JsonProperty("client_reference") String clientReference
) {}
~~~

The mapper from a business command to a request DTO must control values, formats, idempotency/reference fields, and emit only permitted fields. Request DTOs and response DTOs do not have to be symmetric.

## 6. Domain Models Express Business Concepts, Not JSON

The domain layer should use data types that make meaning explicit, limiting "arbitrary strings" flowing across the system:

~~~java
package example.domain.inventory;

public record Sku(String value) {
    public Sku {
        if (value == null || !value.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
    }
}
~~~

~~~java
package example.domain.inventory;

public enum StockStatus {
    AVAILABLE,
    OUT_OF_STOCK,
    BACKORDER
}
~~~

~~~java
package example.domain.inventory;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount cannot be negative");
        }
    }
}
~~~

~~~java
package example.domain.inventory;

import java.time.Instant;
import java.util.Objects;

public record InventorySnapshot(
        Sku sku,
        StockStatus status,
        int availableUnits,
        Money unitPrice,
        Instant observedAt) {

    public InventorySnapshot {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(unitPrice, "unitPrice");
        Objects.requireNonNull(observedAt, "observedAt");
        if (availableUnits < 0) {
            throw new IllegalArgumentException("availableUnits cannot be negative");
        }
        if (status == StockStatus.OUT_OF_STOCK && availableUnits != 0) {
            throw new IllegalArgumentException(
                    "OUT_OF_STOCK must have availableUnits = 0");
        }
        if (status == StockStatus.AVAILABLE && availableUnits == 0) {
            throw new IllegalArgumentException(
                    "AVAILABLE must have availableUnits > 0");
        }
    }
}
~~~

These classes use no Jackson, JPA, or Spring annotations. This keeps the domain stable when the partner changes JSON, when the system switches databases, or when migrating from RestClient to WebClient.

**Note:** the illustrative invariants of InventorySnapshot are *assumed* policies for this use case. Some systems allow BACKORDER items with available quantity > 0 or AVAILABLE temporarily equal to 0 due to reservations; the business owner must confirm semantics before enforcing validation.

## 7. Mappers Turn External Data into Business Types

A mapper is where meaning is translated from the external contract into the domain. A good mapper should:

- Check that the body exists and the identifier matches the request.
- Check that required fields are not null/blank.
- Classify external enums; do not arbitrarily assign unknown to a valid state.
- Validate quantities, currency units, timestamps, and cross-field relationships.
- Throw a meaningful contract exception instead of letting arbitrary NullPointerExceptions leak out.
- Avoid calling HTTP, databases, clocks, or secret managers if the mapping can be a pure function.

~~~java
package example.integration.partner;

public final class PartnerContractException extends RuntimeException {
    public PartnerContractException(String message) {
        super(message);
    }

    public PartnerContractException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

~~~java
package example.integration.partner;

import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Money;
import example.domain.inventory.Sku;
import example.domain.inventory.StockStatus;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Currency;

public final class PartnerInventoryMapper {

    public InventorySnapshot toDomain(
            PartnerInventoryDto dto, Sku requestedSku) {

        if (dto == null) {
            throw new PartnerContractException("Response body is empty");
        }
        if (!requestedSku.value().equals(dto.itemCode())) {
            throw new PartnerContractException(
                    "item_code does not match requested SKU");
        }
        if (dto.availableUnits() == null || dto.availableUnits() < 0) {
            throw new PartnerContractException(
                    "available_units is missing or negative");
        }
        if (dto.unitPriceMinor() == null || dto.unitPriceMinor() < 0) {
            throw new PartnerContractException(
                    "unit_price_minor is missing or negative");
        }

        StockStatus status = mapStatus(dto.inventoryState());

        if (dto.currencyCode() == null) {
            throw new PartnerContractException("currency_code is missing");
        }

        Currency currency;
        try {
            currency = Currency.getInstance(dto.currencyCode());
        } catch (IllegalArgumentException error) {
            throw new PartnerContractException(
                    "Invalid currency_code", error);
        }
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new PartnerContractException(
                    "Currency has no defined minor unit");
        }
        // Partner contract confirms unit_price_minor follows ISO 4217.
        Money unitPrice = new Money(
                BigDecimal.valueOf(dto.unitPriceMinor(), scale),
                currency);

        Instant observedAt;
        try {
            observedAt = Instant.parse(dto.observedAt());
        } catch (DateTimeParseException | NullPointerException error) {
            throw new PartnerContractException(
                    "observed_at is missing or malformed", error);
        }

        try {
            return new InventorySnapshot(
                    requestedSku,
                    status,
                    dto.availableUnits(),
                    unitPrice,
                    observedAt);
        } catch (IllegalArgumentException error) {
            throw new PartnerContractException(
                    "Response violates inventory invariants", error);
        }
    }

    private StockStatus mapStatus(String raw) {
        if (raw == null) {
            throw new PartnerContractException(
                    "inventory_state is missing");
        }
        return switch (raw) {
            case "IN_STOCK" -> StockStatus.AVAILABLE;
            case "OUT_OF_STOCK" -> StockStatus.OUT_OF_STOCK;
            case "BACKORDER" -> StockStatus.BACKORDER;
            default -> throw new PartnerContractException(
                    "Unsupported inventory_state");
        };
    }
}
~~~

### Intentional details in the mapper

- **Requested identifier:** do not trust body item_code if it differs from the request SKU, preventing mismatched data from upstream or caches.
- **Enum mapping:** new statuses are detected as contract changes instead of being converted to AVAILABLE.
- **Money:** converts long minor units to BigDecimal using the Currency scale; never uses float/double for money.
- **Timestamp:** uses Instant for an absolute point in time, not timezone-ambiguous LocalDateTime.
- **Invariants:** the domain record enforces relationships between status and quantity, and the mapper translates violations into contract violations.
- **Error body:** do not include the entire DTO or sensitive fields in exceptions or logs.

If the partner's contract specifies a different number of decimal places than ISO 4217 or uses a proprietary reward-points unit, map according to **that exact contract**, rather than guessing from the currency code. Successfully parsing a Currency also does not prove that currency is permitted for the use case; for example, a policy allowing only VND may require a separate check.

## 8. Validation Consists of Multiple Layers, Not Just One Annotation

| Layer | Question | Example |
| --- | --- | --- |
| **Transport** | Was a complete response received with the expected HTTP status, media type, and size? | HTTP 200 but Content-Type is not JSON |
| **Deserialization** | Can the JSON be decoded into the integration DTO? | Quantity field is an object instead of a number |
| **Contract validation** | Do required fields, types, enums, timestamps, and IDs match the contract? | available_units = -5 |
| **Domain validation** | Does the data satisfy business invariants? | AVAILABLE with availableUnits = 0 |
| **Use-case policy** | May the data be used for this specific action? | Price/inventory is too stale for placing an order |

Bean Validation is helpful for local field checks, but it does not replace cross-field and semantic checks. For instance, `@NotNull` does not prove `observed_at` has the right timezone, `item_code` matches the request, or `unit_price_minor` uses the right minor units.

### Do not equate "parsed successfully" with "safe to use"

A response:

~~~json
{
  "item_code": "SKU-817",
  "inventory_state": "IN_STOCK",
  "available_units": 0,
  "unit_price_minor": 129900,
  "currency_code": "VND",
  "observed_at": "2026-12-11T08:00:00Z"
}
~~~

is valid JSON and deserializes completely, yet it violates the illustrative domain invariant. The mapper layer must reject it instead of silently rewriting it to AVAILABLE with quantity 1 or OUT_OF_STOCK with quantity 0. If the business defines a normalization rule, implement it inside a tested, instrumented policy rather than silently "cleaning up" data.

## 9. Anti-Corruption Layer and Port/Adapter

In hexagonal/clean architecture, the HTTP integration adapter implements a **port** used by the application/domain. The port speaks internal language and makes no mention of DTOs or RestClient.

~~~text
Application use case
        |
        v
  InventoryGateway (port)
        |
        v
PartnerInventoryHttpAdapter
        |
        +--> RestClient HTTP status/timeout
        |
        +--> Jackson -> PartnerInventoryDto
        |
        +--> PartnerInventoryMapper
                     |
                     v
              InventorySnapshot
~~~

~~~java
package example.application.port;

import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;

public interface InventoryGateway {
    InventorySnapshot fetch(Sku sku);
}
~~~

The application service depends only on the port:

~~~java
package example.application;

import example.application.port.InventoryGateway;
import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;

public final class GetInventoryUseCase {
    private final InventoryGateway inventoryGateway;

    public GetInventoryUseCase(InventoryGateway inventoryGateway) {
        this.inventoryGateway = inventoryGateway;
    }

    public InventorySnapshot execute(String rawSku) {
        return inventoryGateway.fetch(new Sku(rawSku));
    }
}
~~~

This makes it easy to replace the Partner API with a mock in tests, a different provider during a migration, or a replica/cache-reading adapter without modifying domain rules. This is how an anti-corruption layer is used: **absorbing semantic differences right at the boundary**.

## 10. Spring RestClient: Decode the DTO First, Then Map

With Java 17+, Spring Framework 6.1+, and an appropriately configured RestClient:

~~~java
package example.integration.partner;

import example.application.port.InventoryGateway;
import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class PartnerInventoryHttpAdapter
        implements InventoryGateway {

    private final RestClient client;
    private final PartnerInventoryMapper mapper;

    public PartnerInventoryHttpAdapter(
            RestClient client,
            PartnerInventoryMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public InventorySnapshot fetch(Sku sku) {
        try {
            PartnerInventoryDto dto = client.get()
                    .uri("/v1/inventory/{sku}", sku.value())
                    .retrieve()
                    .body(PartnerInventoryDto.class);

            return mapper.toDomain(dto, sku);
        } catch (RestClientResponseException error) {
            // Preserve HTTP status as a dedicated integration error.
            throw new PartnerHttpException(
                    error.getStatusCode().value(), error);
        } catch (ResourceAccessException error) {
            // I/O/transport error: connect, read, timeout...
            throw new PartnerTransportException(error);
        }
    }
}
~~~

~~~java
package example.integration.partner;

public final class PartnerHttpException extends RuntimeException {
    private final int statusCode;

    public PartnerHttpException(int statusCode, Throwable cause) {
        super("Partner API HTTP " + statusCode, cause);
        this.statusCode = statusCode;
    }

    public int statusCode() {
        return statusCode;
    }
}

public final class PartnerTransportException extends RuntimeException {
    public PartnerTransportException(Throwable cause) {
        super("Failed to call Partner API", cause);
    }
}
~~~

**Note on presented code:** The two public classes in the last snippet must be placed in two separate Java files if copied into a real project. These are snippets organized by type; packages/imports must match your project structure.

The RestClient Bean can be configured as:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class PartnerInventoryConfiguration {

    @Bean
    RestClient partnerInventoryRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .build();
    }
}
~~~

In production, the builder also needs authentication, connect/read timeouts, TLS trust/proxy, connection pooling, tracing, and approved retry/circuit breaker mechanisms. Keep those concerns in HTTP transport/adapters rather than forcing the domain to understand sockets or HTTP headers.

**Key point:** By default, RestClient turns many 4xx/5xx responses into exceptions when using retrieve(); verify the behavior against your running Spring version and configure custom status handlers. If a 200 body is empty, the mapper rejects it; do not treat null as "out of stock".

## 11. Spring WebClient: Keeping the Reactive Boundary Clean

WebClient returns Mono/Flux. The adapter can deserialize the DTO and map it directly in the reactive pipeline:

~~~java
package example.integration.partner;

import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

public final class ReactivePartnerInventoryAdapter {
    private final WebClient client;
    private final PartnerInventoryMapper mapper;

    public ReactivePartnerInventoryAdapter(
            WebClient client, PartnerInventoryMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    public Mono<InventorySnapshot> fetch(Sku sku) {
        return client.get()
                .uri("/v1/inventory/{sku}", sku.value())
                .retrieve()
                .bodyToMono(PartnerInventoryDto.class)
                .switchIfEmpty(Mono.error(
                        new PartnerContractException("Response body is empty")))
                .map(dto -> mapper.toDomain(dto, sku))
                .onErrorMap(
                        WebClientResponseException.class,
                        error -> new PartnerHttpException(
                                error.getStatusCode().value(), error));
    }
}
~~~

- Mapping here is CPU-bound, fast, and non-blocking; never call a database or network from the mapper.
- Never call block() on an event loop to turn a reactive call into a synchronous one.
- When using timeout()/retryWhen()/circuit breakers, classify **transport**, **HTTP**, **contract**, and **cancellation** errors separately; do not retry schema errors infinitely.
- For large responses or streaming, avoid collecting everything into an unbounded List/byte[]; process incrementally according to contract semantics and backpressure.

A reactive port can declare Mono<InventorySnapshot> if the application chooses a reactive architecture. Do not force pure domain models to return Mono; that is an application/adapter contract return type, not inherently part of the domain.

## 12. JDK HttpClient: Swapping Libraries Without Changing the Domain Contract

If an application does not use Spring RestClient/WebClient, JDK HttpClient can fetch the response and feed JSON through Jackson into the **same DTO**. The mapper and domain need no modifications.

~~~java
package example.integration.partner;

import com.fasterxml.jackson.databind.ObjectMapper;
import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class PartnerJdkInventoryAdapter {
    private final HttpClient client;
    private final ObjectMapper json;
    private final PartnerInventoryMapper mapper;

    public PartnerJdkInventoryAdapter(
            HttpClient client,
            ObjectMapper json,
            PartnerInventoryMapper mapper) {
        this.client = client;
        this.json = json;
        this.mapper = mapper;
    }

    public InventorySnapshot fetch(Sku sku)
            throws IOException, InterruptedException {

        // Sku has already been validated to contain only path-safe characters.
        URI uri = URI.create(
                "https://inventory.partner.example/v1/inventory/"
                        + sku.value());
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (response.statusCode() != 200) {
            throw new PartnerHttpException(
                    response.statusCode(),
                    new IOException("Partner returned non-200 HTTP status"));
        }

        PartnerInventoryDto dto = json.readValue(
                response.body(), PartnerInventoryDto.class);
        return mapper.toDomain(dto, sku);
    }
}
~~~

The example above is only suitable for small, size-bounded JSON. BodyHandlers.ofString() buffers the entire body in memory; if responses can be very large or the endpoint is untrusted, use body streaming with byte limits and an appropriate parser. Remember to configure SSL/TLS, proxy, connect/request timeouts, and connection reuse on the shared HttpClient.

In particular, an **IOException when JSON fails to decode** must not be misclassified as a "network timeout": in real operations, the adapter should wrap deserialization errors as PartnerContractException or a dedicated decode error. An IOException from client.send belongs to transport. The two failures have different retry, alerting, and handling paths.

## 13. Persistence Entities Have Their Own Lifecycle and Concerns

A JPA entity should express only the storage structure controlled by the application, for example:

~~~java
package example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "inventory_snapshot")
public class InventorySnapshotEntity {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private String stockStatus;

    @Column(nullable = false)
    private int availableUnits;

    @Column(nullable = false)
    private Instant observedAt;

    protected InventorySnapshotEntity() {
        // Constructor for JPA.
    }

    // State management methods are confined to the persistence adapter.
}
~~~

This illustrative entity has a database id, column names, and a JPA constructor; the domain InventorySnapshot does not. A dedicated persistence mapper converts from entity to domain and vice versa. You should not turn PartnerInventoryDto into an @Entity just to "avoid mapping".

### Why not use an entity as a response DTO?

- **Over-posting/mass assignment:** if request JSON is deserialized into an entity, clients may send fields only the system is allowed to change.
- **Sensitive data:** serializers may accidentally return internal IDs, secrets, or audit flags.
- **Lazy loading:** serializing an entity after the session closes can fail; while the session is open, it can trigger N+1 queries.
- **ORM lifecycle:** modifying a managed entity can cause unintended flushes.
- **Schema coupling:** renaming a database column accidentally becomes an API breaking change.
- **Object graph:** bidirectional relationships can cause serialization cycles or massive payloads.

### Not every system needs a JPA entity

If an application has no database or acts purely as a proxy, it may have no persistence entity. What still needs separation is the **external DTO** and the **domain/application contract** whenever the two sides have different semantics. Do not create extra models merely because an architectural pattern demands four layers.

## 14. The API Returned to Callers Also Needs Its Own DTO

The application may choose to expose only part of the domain. For example, a response for an inventory summary page:

~~~java
package example.api;

import example.domain.inventory.InventorySnapshot;

public record StockSummaryResponse(
        String sku,
        String availability,
        int availableUnits,
        String unitPrice,
        String currency,
        String updatedAt) {

    public static StockSummaryResponse from(
            InventorySnapshot snapshot) {
        return new StockSummaryResponse(
                snapshot.sku().value(),
                snapshot.status().name(),
                snapshot.availableUnits(),
                snapshot.unitPrice().amount().toPlainString(),
                snapshot.unitPrice().currency().getCurrencyCode(),
                snapshot.observedAt().toString());
    }
}
~~~

The inbound response can look like:

~~~json
{
  "sku": "SKU-817",
  "availability": "AVAILABLE",
  "availableUnits": 12,
  "unitPrice": "129900",
  "currency": "VND",
  "updatedAt": "2026-12-11T08:00:00Z"
}
~~~

The DTO returned to the caller has no item_code, inventory_state, or unit_price_minor. As a result, when the partner renames fields or changes URLs, callers are not forced to change their contracts.

**Freshness note:** updatedAt indicates when the source recorded the data, not proof that the data is still fresh. If the application uses a stale cache/fallback, the response should include degraded/source/age status per the contract and business policy; an old snapshot should not be presented as freshly confirmed.

## 15. HTTP Errors and Contract Errors Must Be Classified Differently

A reliable HTTP client distinguishes these error classes:

| Type | Example | Impact on application |
| --- | --- | --- |
| **Transport error** | Connect timeout, DNS, TLS handshake, connection reset | Could not obtain a complete response; cause may be transient or configuration |
| **HTTP 400/422** | Malformed request or partner-side validation error | Usually requires fixing mapping/request, not blind retries |
| **HTTP 401/403** | Invalid integration credentials/scopes | Security/partner configuration error; do not directly return an end-user 401 |
| **HTTP 404** | Partner does not have the item | Can map to internal not found if the contract confirms semantics |
| **HTTP 409** | Conflicting state | Requires understanding contract and reconciliation; do not blindly retry |
| **HTTP 429** | Rate limit | Consider Retry-After, jitter, and budget; do not spam |
| **HTTP 502/503/504** | Upstream/gateway unavailable | May retry safely or fall back per policy |
| **Decode error** | Malformed JSON structure, cannot decode | Invalid contract/response, requires monitoring |
| **Contract violation** | Negative quantity, unknown enum, item_code differs from request | Do not pass into domain; do not turn into "out of stock" |
| **Domain policy failure** | Data too stale for order placement | Reject action per business rules |

Never do this:

~~~java
try {
    // Call partner and map response.
} catch (Exception ignored) {
    return new InventorySnapshot(
            sku, StockStatus.OUT_OF_STOCK, 0,
            new Money(BigDecimal.ZERO, Currency.getInstance("VND")),
            Instant.now());
}
~~~

This is an anti-pattern. It turns a network, credential, or schema error into realistic-looking business data: "out of stock, price 0, just updated". Callers may make wrong decisions and dashboards will miss that upstream is broken.

### Separating errors for circuit breakers and fallbacks

A circuit breaker should generally observe **upstream call** errors before the application decides on a fallback. Do not configure every PartnerContractException as a transient network error. If a 200 response carries invalid data, decide whether the breaker records that failure per policy; avoid infinitely retrying the same contract-violating payload.

Fallback caches should only be used when policy permits, within the right tenant/user scope, and with a maximum staleness bound. **Never use stale data to bypass authorization checks or confirm irreversible transactions.**

## 16. Missing Field, Null, Empty, and Unknown Are Not the Same

In JSON:

~~~json
{}
~~~

differs semantically from:

~~~json
{"available_units": null}
~~~

and:

~~~json
{"available_units": 0}
~~~

A GET contract may declare a field required and non-nullable; in that case both missing and null are errors, whereas 0 is a valid value if compatible with business state.

| Data state | Example | Reference behavior |
| --- | --- | --- |
| Missing | No available_units | Contract violation if required |
| Explicit null | available_units: null | Contract violation if non-nullable |
| Zero | available_units: 0 | Meaningful value, still validate inventory_state |
| Empty string | currency_code: "" | Invalid per contract |
| Empty array | items: [] | May be a valid empty list |
| Unknown enum | inventory_state: "ON_HOLD" | Do not silently pick AVAILABLE |
| Unknown extra field | Partner adds warehouse_region | May ignore if additive and does not affect semantics |

### For PATCH and partial updates, preserve field presence

A PATCH request may mean:

- **Absent field:** keep existing value.
- **Field with null:** clear value (if permitted).
- **Field with value:** set new value.

A DTO using ordinary nullable String/Integer fields **cannot always distinguish missing from explicit null** after deserialization. If the contract needs three-state semantics, use JsonNode, a wrapper tracking presence, or a mechanism supporting JSON Merge Patch/JSON Patch per the relevant RFC. Never infer null as "keep unchanged" if the contract specifies null means "remove".

## 17. Contract Changes and Backward Compatibility

Partner APIs evolve over time. Not all changes have the same impact:

| Upstream change | Usually affects | Handling |
| --- | --- | --- |
| Add optional field | DTO parser | May ignore if it does not alter semantics |
| Add enum value | Mapper/domain | Needs unknown policy and tests |
| Rename field | DTO, mapper | Needs alias/version adapter or migration |
| Change number to string | Deserializer, mapper | Do not silently coerce if semantics differ |
| Change money unit from minor to major | Domain pricing | Breaking semantic change, requires versioning |
| Change timezone/timestamp format | Time mapping | Can corrupt ordering and freshness |
| Remove required field | Validation | Contract violation or switch to v2 contract |
| Change meaning of HTTP 404 | Error mapping | May alter business behavior |
| Change pagination cursor | Collection adapter | Needs mapping and traversal tests |
| Add optional nested object | DTO schema | May be additive if unused by client |

### Tolerant reader has limits

Accepting unknown fields helps compatibility when an API adds attributes. However, you should **not** accept unknown status codes, currency units, or a new data type and turn them into a wrong business default.

For example, suppose the partner introduces `inventory_state = ON_HOLD`. If the app does not know whether ON_HOLD means sellable or not, it must:

1. Record the contract change with a low-cardinality metric.
2. Refuse to map it to AVAILABLE/OUT_OF_STOCK without a safe rule.
3. Clarify semantics with the partner and business owner.
4. Add mapping/tests and deploy a new version.

If the domain genuinely has an UNKNOWN status and the contract allows displaying "unconfirmed", the mapper can map unknown to UNKNOWN, but never use UNKNOWN to confirm order placement.

### Versioned integration DTOs

When a partner serves two different schemas during a transition period:

~~~text
Partner API v1 JSON -> PartnerInventoryV1Dto -> V1Mapper --+
                                                           |
                                                           v
                                                    InventorySnapshot
                                                           ^
                                                           |
Partner API v2 JSON -> PartnerInventoryV2Dto -> V2Mapper --+
~~~

The domain does not necessarily need v1/v2 versions because those are versions of the *partner contract*, not business versions. Retain each version's DTO and mapper until v1 traffic is completely drained and observability confirms zero remaining usage.

## 18. Money, Time, Identifiers, and State Types

These are fields particularly prone to bugs during mapping:

### Money

- Do not use float/double for monetary amounts requiring precision.
- Distinguish prices in **major units** from prices in **minor units**.
- Validate currency code and scale; never default to USD/VND when the field is missing.
- If the partner uses decimal strings, construct BigDecimal from the string and avoid intermediate doubles.
- Check for overflow during multiplication/unit conversion and specify rounding modes when rounding is required.

### Time

- An absolute point in time should be normalized to Instant.
- OffsetDateTime/ZonedDateTime fit when the contract requires retaining the offset/zone.
- LocalDateTime carries no timezone; do not guess UTC unless the contract specifies it.
- Upstream's observed_at is not when the HTTP client received the response.
- Cached data requires source metadata, fetchedAt, and age per requirements.
- Future or overly stale timestamps must be handled by a freshness policy, not assumed "valid".

### Identifiers

- External partner IDs may differ from internal UUIDs/database IDs.
- Do not use an external ID as an internal primary key without a namespace policy.
- You may need a mapping table or composite key scoped by partner/tenant.
- If the response returns a different ID from the request, do not ignore it—it could indicate a cache or routing bug.
- Validate and encode path/query parameters using a URI builder; avoid concatenating unvalidated input.

### Booleans, enums, and units

- Some APIs return yes/no or 0/1; do not cast blindly to boolean unless the contract defines it.
- Status values not matching internal enums require tested mapping.
- Kilograms, grams, meters, centimeters, milliseconds, seconds, etc. must be converted explicitly.
- Avoid using the same name "quantity" for "physical stock", "available-to-sell", and "reserved"; these are three distinct business quantities.

## 19. Large Data, Pagination, and Streaming

Not every endpoint returns a small object. For large lists, DTOs and mappers must respect memory bounds and HTTP lifecycle.

An illustrative paginated response:

~~~json
{
  "items": [
    {
      "item_code": "SKU-817",
      "inventory_state": "IN_STOCK",
      "available_units": 12,
      "unit_price_minor": 129900,
      "currency_code": "VND",
      "observed_at": "2026-12-11T08:00:00Z"
    }
  ],
  "next_cursor": "page-2-token"
}
~~~

DTO design:

~~~java
package example.integration.partner;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record PartnerInventoryPageDto(
        @JsonProperty("items") List<PartnerInventoryDto> items,
        @JsonProperty("next_cursor") String nextCursor
) {}
~~~

Conditions to control:

1. Maximum pageSize accepted by the server; never request 1 million records in a single call.
2. Maximum total pages/records bounded by deadline, memory, and use case.
3. Prevent infinite cursor loops if upstream returns the same next_cursor repeatedly.
4. Every item must be validated/mapped or rejected by explicit policy; do not silently skip malformed records.
5. If pages mutate over time, check a snapshot/consistency token if the contract provides one.
6. For NDJSON or event streams, parse/map record-by-record with backpressure; do not call unbounded collectList.
7. Close the response body and release DataBuffers on error, cancellation, or timeout.

**Batch atomicity:** receiving 9 valid pages followed by page 10 failing does not mean the batch is complete. Consumers must know whether the result is PARTIAL or the entire batch is rejected, per the contract. Do not persist "sync completed" without data from all pages.

## 20. Security and Privacy at the DTO Boundary

Integration DTOs are built from data that is *untrusted by default*. Security must apply before, during, and after mapping:

### Accept and emit only necessary fields

- Use allowlist mapping from request commands to external request DTOs.
- Do not send internal IDs, tenant data, or audit metadata if the partner does not need them.
- Never let callers determine tenant/permission scope from an unverified JSON field.
- Never bind a JSON request directly into a JPA entity containing sensitive fields.
- Never log raw requests/responses containing PII, access tokens, addresses, or payment details.

### Validate data before using it as URLs, headers, or queries

If a DTO contains a callback URL, redirect URL, or file download link, **do not automatically call that URL** without checking a host/scheme/IP allowlist and blocking SSRF. If upstream returns a filename, do not use it directly as a local path; sanitize the filename, forbid path traversal, and enforce the target directory.

### Avoid leaking stack traces and upstream details

Partner error responses may contain internal details. Errors returned to callers should use stable codes from your own application's API; logs can include correlation IDs, partner names, and statuses, but should not copy sensitive bodies verbatim.

### Do not equate partner authorization with end-user authorization

An HTTP 403 from a partner may stem from your integration application's credentials or scopes. It does not mean the end user is forbidden. A separate error layer prevents returning misleading status/error messages and keeps partner configuration details out of the public API.

## 21. Testing Mappers and Contracts

There should be at least four layers of testing:

| Test layer | Scope | Goal |
| --- | --- | --- |
| **Mapper unit test** | DTO -> domain, no network | Verify mapping and business invariants |
| **JSON codec test** | JSON fixture -> DTO | Correct field names, nullability, numbers, and timestamps |
| **HTTP adapter test** | Mock HTTP server/ExchangeFunction | URI, headers, status, decode, timeout, error classification |
| **Provider contract test** | Partner test env/schema or contract artifact | Detect contract drift before production |

### Mapping unit test example

~~~java
package example.integration.partner;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import example.domain.inventory.Sku;
import example.domain.inventory.StockStatus;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PartnerInventoryMapperTest {
    private final PartnerInventoryMapper mapper =
            new PartnerInventoryMapper();

    @Test
    void mapsValidPartnerInventoryToDomain() {
        PartnerInventoryDto dto = new PartnerInventoryDto(
                "SKU-817", "IN_STOCK", 12, 129900L, "VND",
                "2026-12-11T08:00:00Z");

        var snapshot = mapper.toDomain(dto, new Sku("SKU-817"));

        assertEquals(StockStatus.AVAILABLE, snapshot.status());
        assertEquals(12, snapshot.availableUnits());
        assertEquals(
                new BigDecimal("129900"),
                snapshot.unitPrice().amount());
    }

    @Test
    void rejectsUnknownExternalStatus() {
        PartnerInventoryDto dto = new PartnerInventoryDto(
                "SKU-817", "ON_HOLD", 12, 129900L, "VND",
                "2026-12-11T08:00:00Z");

        assertThrows(PartnerContractException.class,
                () -> mapper.toDomain(dto, new Sku("SKU-817")));
    }

    @Test
    void rejectsMismatchedSku() {
        PartnerInventoryDto dto = new PartnerInventoryDto(
                "SKU-999", "IN_STOCK", 12, 129900L, "VND",
                "2026-12-11T08:00:00Z");

        assertThrows(PartnerContractException.class,
                () -> mapper.toDomain(dto, new Sku("SKU-817")));
    }
}
~~~

### Test matrix to cover

| Case | Expectation |
| --- | --- |
| Contract-compliant JSON | DTO decodes and mapper produces InventorySnapshot |
| Extra optional field present | Does not break parser, does not change semantics |
| Missing item_code | Contract error |
| item_code mismatches request | Contract error |
| available_units = null or negative | Contract error |
| Unknown inventory_state | Contract error or UNKNOWN per explicit policy |
| IN_STOCK with available_units = 0 | Rejected per domain example |
| Invalid currency_code | Contract error |
| Missing/negative unit_price_minor | Contract error |
| Malformed timezone/format in observed_at | Contract error |
| Wrong JSON type | Decode error, does not become inventory = 0 |
| HTTP 401/403 | Partner access/config error |
| HTTP 404 | Not found per agreed semantics |
| HTTP 429 with Retry-After | Do not retry early, respect budget |
| HTTP 502/503/504 | Transient failure per policy, do not turn into domain success |
| Timeout/cancellation | Stop work on time, do not return fake DTO |
| Response exceeding size limit | Abort decode, release resources |
| V1 and V2 fixtures | Same domain mapping when semantics are compatible |
| Stale cache | Attach age/degraded and accept only within max staleness |

Fixtures should be version-controlled alongside the adapter. When the partner changes OpenAPI/JSON Schema, run contract tests and inspect semantic changes such as currency units, enums, timestamps, and 404 status behavior.

## 22. Observability: Separating Decode, Mapping, and Domain Errors

Monitor the HTTP client and mapper separately so a healthy network is not mistaken for a broken contract:

- **partner_http_requests_total** by dependency, endpoint template, and status class.
- **partner_transport_errors_total** by timeout/connect/reset/TLS category (low cardinality).
- **partner_decode_errors_total** by contract version and error category.
- **partner_contract_violations_total** by field/reason code (without sensitive values).
- **partner_unknown_enum_total** when a new enum arrives from upstream.
- **partner_latency_seconds** separating transport and total mapping latency if needed.
- **partner_fallback_total** by reason/source, separate from upstream HTTP success.
- **schema_version_used** or connector version to correlate contract drift.

Logs may contain:

~~~json
{
  "event": "partner_contract_violation",
  "dependency": "inventory-partner",
  "operation": "GET /v1/inventory/{sku}",
  "reason": "UNKNOWN_INVENTORY_STATE",
  "schemaVersion": "v1",
  "correlationId": "req-42"
}
~~~

**Never attach raw SKU, userId, email, tokens, or external error messages as metric tags.** To debug a specific item, use a correlation ID and controlled logging. Internal exceptions can keep their cause for diagnostics without returning full stack traces to callers.

### SLO boundaries

An HTTP 200 upstream response with malformed JSON is an **integration failure**, not an end-to-end success. A fallback returning stale data might also produce an HTTP 200 from your application, but that does not mean upstream has recovered. Measure dependency health, contract health, and degraded results separately.

## 23. Choosing a Mapping Approach

| Approach | Advantages | Limitations |
| --- | --- | --- |
| **Hand-written mapper** | Transparent, easy to review and test semantic conversions | Involves boilerplate |
| **MapStruct** | Generates compile-time mapping code, suits wide DTOs and structural mapping | Money, enum, null, and validation rules still need explicit writing |
| **ObjectMapper.convertValue** | Convenient for simple structural conversions | Easily hides coupling and mismatched semantics between two types |
| **Dynamic reflection mapper** | Reduces code in a few use cases | Error handling and performance can be hard to control |

Do not use an automated tool just to save writing 20 lines of mapping if it obscures business clarity. For money, status, versioning, tenants, and identifiers, hand-written mappers or custom MapStruct methods are usually easier to verify than same-name field copying.

### When can one class serve multiple layers?

A small, read-only application with zero domain rules or persistence that owns both ends of the contract can use similar DTOs across layers. That is a reasonable trade-off when the contract is simple and fully under your control.

However, when dealing with independent partner APIs, domain invariants, separate database schemas, or public APIs requiring stability, separating layers lowers long-term change costs. **Do not create pointless mappings; separate along genuine boundaries of change.**

## 24. Package Organization and Dependency Control

A reference layout:

~~~text
example/
  domain/
    inventory/
      Sku.java
      StockStatus.java
      Money.java
      InventorySnapshot.java
  application/
    port/
      InventoryGateway.java
    GetInventoryUseCase.java
  integration/
    partner/
      PartnerInventoryDto.java
      PartnerReservationRequest.java
      PartnerInventoryMapper.java
      PartnerInventoryHttpAdapter.java
      PartnerContractException.java
      PartnerHttpException.java
  persistence/
    InventorySnapshotEntity.java
    InventoryPersistenceMapper.java
  api/
    StockSummaryResponse.java
    InventoryController.java
~~~

What matters is not the package names, but the **dependency direction**:

- Domain does not import integration, persistence, Spring WebClient, or Jackson packages.
- Application calls ports or domain services and never accesses partner DTOs directly.
- Integration adapters import domain/ports and translate HTTP errors to dedicated contracts.
- Persistence adapters translate entities to domain objects and never serialize entities to clients.
- API adapters map domain/use-case results to public response DTOs.

In multi-module builds, dependencies can be enforced via Gradle/Maven, ArchUnit, or code review rules. In smaller codebases, package conventions and architectural tests may suffice.

## 25. Migration Workflow from Shared Entities to Separate DTOs

If an application currently deserializes JSON directly into JPA entities:

1. **Audit fields and usage sites:** identify which fields come from upstream, which belong to the database, and which carry business semantics.
2. **Freeze the current contract with fixtures:** capture observed success JSON, missing fields, unknown enums, and error statuses.
3. **Create integration DTOs:** mirror upstream field names and nullability.
4. **Build mappers and validation:** check units, timestamps, enums, IDs, and invariants before constructing domain objects.
5. **Introduce domain models/ports:** reduce direct coupling to persistence entities.
6. **Swap one endpoint at the adapter:** do not refactor the entire system in one pass.
7. **Keep the existing API response intact:** use response DTOs so callers do not experience unintended breaking changes.
8. **Run contract tests and compare outputs:** focus on discrepancies in prices, quantities, timezones, and 404/429/5xx handling.
9. **Monitor production:** measure contract violations and decode errors while controlling the rollout.
10. **Remove old mappings:** only after no caller treats the entity as a transport DTO.

### Pre-production review checklist

- [ ] Integration DTOs stay in adapters; never returned in public APIs as domain objects.
- [ ] Domain has no dependencies on Jackson/JPA/HTTP client libraries.
- [ ] Mappers verify required fields/nulls/enums/identifiers and invariants.
- [ ] Money, units, and timestamps are converted per contract, never guessed.
- [ ] HTTP 4xx/5xx, transport, decode, contract, and domain errors are classified.
- [ ] Retries/circuit breakers do not mask schema or auth configuration errors.
- [ ] Fallbacks have clear policies and never turn stale data into new business confirmations.
- [ ] Request DTOs contain only permitted fields, preventing mass assignment.
- [ ] No PII/secrets/sensitive raw responses are logged.
- [ ] Versioned JSON fixtures and mapper unit tests exist for each contract version.
- [ ] Contract tests cover upstream adding enums, changing types, or changing units.
- [ ] Large responses have body size limits, time budgets, pagination bounds, and cleanup.
- [ ] JPA lazy relations and internal database fields are not exposed.
- [ ] Clear ownership exists across the partner contract, domain, and public API.

## 26. Hands-On Exercise

**Scenario:** Partner Inventory API introduces v2. New response:

~~~json
{
  "item": {
    "code": "SKU-817"
  },
  "availability": {
    "state": "READY",
    "sellable": 12
  },
  "price": {
    "amount": "129900",
    "currency": "VND"
  },
  "as_of": "2026-12-11T08:00:00Z"
}
~~~

Partner specifications:

- READY corresponds to AVAILABLE; SOLD_OUT corresponds to OUT_OF_STOCK.
- price.amount is a decimal string in **major units**, not minor units.
- as_of is a UTC timestamp.
- item.code must match the path parameter.

**Task:** Design PartnerInventoryV2Dto and a new V2 mapper to build InventorySnapshot without modifying the domain; write tests for invalid amounts, unknown statuses, missing item.code, invalid timestamps, and HTTP 503.

**Solution guide:** Use nested records matching item/availability/price, parse amount with `new BigDecimal(String)` rather than `BigDecimal.valueOf(minor, scale)`, validate non-negative unitPrice and currency, translate READY/SOLD_OUT to StockStatus per v2 mapping, and keep BACKORDER only if v2 defines it. The mapper accepts only the DTO and requested Sku; HTTP 503 is classified at the adapter before the mapper. Include tests verifying equivalent data produces identical domain semantics across v1 and v2.

## 27. Self-Check Questions

1. Why should an integration DTO not be equated with a JPA entity?
2. How does a domain model differ from a DTO in its reason to change?
3. What should a mapper validate beyond renaming fields?
4. Why can wrapper Integer be safer than primitive int for a required JSON field?
5. What is dangerous about mapping an unknown external enum to AVAILABLE?
6. When a partner sends money in minor units while the domain uses BigDecimal, what information is required?
7. Why is Instant better suited for UTC timestamps than LocalDateTime?
8. How should an HTTP 200 response with a negative quantity be handled?
9. Why is a partner HTTP 403 not equivalent to an end-user 403?
10. When a partner adds an optional field, should it always be rejected?
11. When a partner changes an enum or currency unit, is enabling ignoreUnknown enough?
12. Why must nullable PATCH JSON not be deserialized in a way that loses absent/null distinction?
13. Why should mapper errors not be retried infinitely?
14. If a batch has 10 pages and page 10 fails, is the result complete?
15. Why should the domain not contain a partner's JsonProperty annotations?
16. When is sharing a model across layers an acceptable trade-off?

**Suggested answers:** (1) Entities carry persistence lifecycle, DB IDs/columns, and internal data, risking leaks, lazy loading, and dirty checking. (2) The domain owns internal semantics and invariants, whereas DTOs own the external schema. (3) Nulls, enums, IDs, units, timestamps, ranges, cross-field constraints, and business invariants. (4) Distinguishes missing/null from zero. (5) It can authorize unsafe actions. (6) Currency and the contract's scale/unit convention. (7) Instant represents an absolute point in time. (8) Contract violation; do not admit into the domain. (9) It may stem from integration credentials lacking scope rather than end-user permissions. (10) It may be accepted if additive and semantics-preserving. (11) No; mappings and tests must be updated. (12) PATCH must distinguish keep, clear, and set. (13) Invalid payloads typically will not become valid upon retry. (14) No; mark PARTIAL or fail per contract. (15) So partner schema changes do not leak into the domain. (16) When the application controls both ends of the contract, has no separate domain rules, and accepts the coupling.

## References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, WebClient, and HTTP message conversion.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive response handling, errors, codecs, and resource lifecycle.
- [JDK HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): Java HTTP client and BodyHandlers.
- [Jackson — Databind](https://github.com/FasterXML/jackson-databind): ObjectMapper, deserialization, and JSON handling.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): entity state and persistence model.
- [Jakarta Bean Validation](https://jakarta.ee/specifications/bean-validation/): constraint validation and cross-field validation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP statuses, representations, and semantics.
- [RFC 7386 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7386): distinguishing absent, null, and partial updates via merge patch.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): representing JSON modification operations.

**Takeaway:** An integration DTO is the **language of the external system**, the domain is the **application's business language**, an entity is the **storage language**, and a response DTO is the **contract with callers**. Map and validate right at each boundary so schema changes, HTTP library choices, or database shifts never leak into business logic. An HTTP 200 only means upstream transport/application returned a response; data correctness must be verified before use.
