# Calling Synchronous APIs with RestClient and Per-Provider Configuration

## 1. Context and Expected Outcomes

This is a capstone exercise in the **Hands-on Exercises** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The task is to build a **synchronous** HTTP client integration layer using Spring `RestClient` with isolated configuration per service provider. Beyond sending GET/POST and reading JSON, the exercise requires getting URIs, headers, authentication, timeouts, error response handling, resource management, observability, and abnormal network testing right.

**Problem statement:** an order system needs to fetch product prices from a **Catalog Provider** and shipping fees from a **Shipping Provider**. The two providers have different API contracts, credentials, URLs, and timeouts. The system must return a unified quote without mixing credentials, hardcoding environments, or assuming HTTP 200 always carries valid data.

### 1.1. Exercise Deliverables

Upon completion, the learner will have:

1. Two separate `@ConfigurationProperties` records for Catalog and Shipping, validated at startup.
2. Two `RestClient` beans with distinct base URLs, credentials, connect/read timeouts, and redirect policies.
3. Two synchronous adapters: Catalog product GET and Shipping quote POST.
4. An application service combining results from both sources, checking currency, and summing with integer arithmetic.
5. Typed exceptions distinguishing HTTP statuses, network/timeout failures, and response contract violations.
6. An integration test suite using two local fake servers, capturing exact method/path/query/headers/body and proving credential isolation.
7. Negative tests for 404, 429, 5xx, timeout, wrong currency, malformed/empty body, and redirect.
8. Clear security, operational, retry classification checklists, and acceptance criteria.

### 1.2. What This Exercise Does Not Do Automatically

- Does not call production APIs or use real secrets.
- Does not configure generic retries for all methods; specifically never blindly replays POST.
- Does not build a complete OAuth token-refresh manager; this exercise introduces an interface to be swapped for a proper credential provider later.
- Does not benchmark blocking vs. reactive APIs.
- Does not replace real providers with stubs in production.
- Does not run Content QA or a repository build during documentation authoring; all snippets must be implemented and tested in a practice project.

## 2. Architecture Diagram and Dependency Boundaries

~~~mermaid
flowchart LR
    A[Quote application service] --> C[CatalogApiClient]
    A --> S[ShippingApiClient]
    C --> CR[Catalog RestClient]
    S --> SR[Shipping RestClient]
    CR --> CP[Catalog provider]
    SR --> SP[Shipping provider]
    CC[CatalogProperties] --> CR
    SC[ShippingProperties] --> SR
    TC[ShippingTokenProvider] --> SR
~~~

Each adapter owns one API contract; the application service knows the quoting business logic but knows nothing about API keys or Bearer tokens.

- **Catalog:** API key in `X-Api-Key`, GET, short read timeout.
- **Shipping:** Bearer token, POST JSON to calculate shipping fee, longer read timeout.
- **Application:** fetches price, proceeds only if the product is available, calls shipping, and computes the total.
- **Test:** uses fake servers with dynamic ports to observe actual requests emitted by `RestClient`.

**Critical rule:** never create a single global `RestClient` holding credentials and override `baseUrl` per request. A mistake in redirects, filters, or URI construction can leak credentials to the other provider.

## 3. API Contracts of the Two Providers

Assume the two third-party APIs below. In a real project, replace them with the partner's official contract.

### 3.1. Catalog Provider

| Property | Value in exercise |
| --- | --- |
| Base URL | `https://catalog.example.test` |
| Authentication | `X-Api-Key: <catalog-key>` |
| Endpoint | `GET /v1/products/{sku}?currency=VND` |
| Accept | `application/json` |
| Success response | HTTP 200 + product JSON |
| Possible errors | 400, 401, 403, 404, 429, 500, 503 |
| Retryability | Only confirmed-safe GETs; with budget |

Sample response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-17",
  "price_minor": 125000,
  "currency_code": "VND",
  "available": true
}
~~~

`price_minor` represents the smallest currency unit per the provider's business convention. For VND in this exercise, use integer VND. Never use `double` for money calculations.

### 3.2. Shipping Provider

| Property | Value in exercise |
| --- | --- |
| Base URL | `https://shipping.example.test` |
| Authentication | `Authorization: Bearer <shipping-token>` |
| Endpoint | `POST /v2/quotes` |
| Content-Type | `application/json` |
| Accept | `application/json` |
| Success response | HTTP 200 + shipping fee JSON |
| Possible errors | 400, 401, 403, 422, 429, 500, 503 |
| Retryability | **Do not retry POST by default** unless the provider has an idempotency contract |

Request:

~~~http
POST /v2/quotes HTTP/1.1
Authorization: Bearer shipping-test-token
Content-Type: application/json
Accept: application/json

{
  "productSku": "SKU-17",
  "destinationPostalCode": "700000",
  "weightGrams": 1200,
  "declaredValueMinor": 125000,
  "currencyCode": "VND"
}
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "quoteId": "SHIP-Q-17",
  "shippingFeeMinor": 22000,
  "currencyCode": "VND",
  "etaDays": 3
}
~~~

### 3.3. Unified Result

~~~json
{
  "sku": "SKU-17",
  "productPriceMinor": 125000,
  "shippingFeeMinor": 22000,
  "totalMinor": 147000,
  "currencyCode": "VND",
  "etaDays": 3
}
~~~

The business logic rejects summing when Catalog and Shipping return different currencies. Never add VND to USD and pick one provider's currency.

## 4. Practice Environment and Libraries

Use Java 21, Spring Boot 3.x with Spring Framework 6.1+ (providing `RestClient`), Jackson, Jakarta Validation, and JUnit 5. The dependency example below assumes the project has the Spring Boot plugin/BOM managing versions.

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

**Version note:** MockWebServer 4.x uses package `okhttp3.mockwebserver`; version 5.x has different packages/APIs. Spring `RestClient` was introduced in Framework 6.1. In a real repository, use your project's version catalog/BOM; do not mix examples across major versions.

### 4.1. Suggested Code Structure

~~~text
src/main/java/com/example/integration/
  CatalogProperties.java
  ShippingProperties.java
  ShippingTokenProvider.java
  ProviderClientsConfig.java
  ProductResponse.java
  ShippingQuoteRequest.java
  ShippingQuoteResponse.java
  QuoteSummary.java
  ProviderHttpStatusException.java
  ProviderTransportException.java
  ProviderContractException.java
  CatalogApiClient.java
  ShippingApiClient.java
  QuoteService.java

src/main/resources/
  application.yml

src/test/java/com/example/integration/
  QuoteServiceHttpTest.java
  ProviderNegativeCasesTest.java
~~~

The following code snippets use package `com.example.integration`. Place each public class/record/interface in a file with the matching name. Full imports are shown in key snippets; do not copy multiple public types into a single Java file.

## 5. Per-Provider Configuration with application.yml

~~~yaml
integration:
  catalog:
    base-url: "${CATALOG_BASE_URL}"
    api-key: "${CATALOG_API_KEY}"
    connect-timeout: 500ms
    read-timeout: 2s

  shipping:
    base-url: "${SHIPPING_BASE_URL}"
    bearer-token: "${SHIPPING_BEARER_TOKEN}"
    connect-timeout: 1s
    read-timeout: 4s
~~~

Environment variables are supplied by a secret manager or runtime configuration. Never commit real API keys, access tokens, or private certificates into YAML. Avoid fallback defaults holding dummy credentials that could accidentally be deployed to production.

### 5.1. Sample Variables for Testing

~~~text
CATALOG_BASE_URL=http://127.0.0.1:<dynamic-port-a>
CATALOG_API_KEY=catalog-test-key

SHIPPING_BASE_URL=http://127.0.0.1:<dynamic-port-b>
SHIPPING_BEARER_TOKEN=shipping-test-token
~~~

These two base URLs are only examples for fake servers; do not hardcode dynamic ports into files. In integration tests, pass `baseUrl` via constructor/properties from the actual server ports.

### 5.2. Why Should Timeouts Differ?

A small Catalog JSON GET typically has a tighter latency budget than a Shipping quote that must calculate fees across routes/carriers. The values above are **exercise parameters**, not universal recommendations for every system.

Distinguish:

- `connect-timeout`: bounds establishing the TCP connection to the peer when opening a new connection (does not cover all DNS/TLS/request steps).
- `read-timeout`: bounds response read operations per the semantics of the Spring request factory/transport in use; not inherently an end-to-end logical deadline.
- `overall deadline`: the total budget for the application operation, including sequential calls, parsing, and any retry/backoff.

Never sum connect and read timeouts and assume that sum is a strict upper bound for the entire service.

## 6. Binding and Validating Configuration Early

### 6.1. CatalogProperties.java

~~~java
package com.example.integration;

import java.net.URI;
import java.time.Duration;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "integration.catalog")
public record CatalogProperties(
        @NotNull URI baseUrl,
        @NotBlank String apiKey,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout) {}
~~~

### 6.2. ShippingProperties.java

~~~java
package com.example.integration;

import java.net.URI;
import java.time.Duration;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "integration.shipping")
public record ShippingProperties(
        @NotNull URI baseUrl,
        @NotBlank String bearerToken,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout) {}
~~~

`@NotNull` only guarantees a non-null URI/Duration, not a valid scheme or positive timeout. The extension exercise asks you to enforce `http/https`, a host, and timeouts `> 0` using a custom validator or the factory validation method below. Allow HTTP only for loopback fake-server tests; **never use cleartext HTTP to transmit credentials outside a trusted test environment**.

### 6.3. Startup Validation

If `CATALOG_API_KEY` is missing, bean binding must fail at startup instead of waiting for the first request to hit 401. If connect timeout is zero/negative or the URL is invalid, reject the configuration explicitly. Never let `https://catalog.example.test` become a fallback that points at the wrong environment.

## 7. Decoupling the Credential Provider from the HTTP Client

In this exercise, the Shipping token comes from an environment variable. However, production OAuth access tokens can be refreshed. Introduce a seam so you can later swap in a token manager without modifying the HTTP adapter:

~~~java
package com.example.integration;

@FunctionalInterface
public interface ShippingTokenProvider {
    String currentToken();
}
~~~

Tests can pass `() -> "shipping-test-token"`. In the lab runtime, a bean returns `ShippingProperties.bearerToken()`. When using production token refresh, the implementation needs token caching, refresh coordination scoped by issuer/audience/subject, and no token logging.

## 8. Creating Two Separate RestClient Beans

The configuration below uses JDK HttpClient as the transport via `JdkClientHttpRequestFactory`; it does not create a new client per request. Boot supplies a `RestClient.Builder` customized for the application context (converters, observations if configured). Clone the builder per provider so customizations never leak from Catalog to Shipping.

### 8.1. ProviderClientsConfig.java

~~~java
package com.example.integration;

import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties({
        CatalogProperties.class,
        ShippingProperties.class
})
public class ProviderClientsConfig {

    @Bean
    ShippingTokenProvider shippingTokenProvider(
            ShippingProperties properties) {
        // LAB: token is supplied via environment variable.
        // Production: replace with a provider supporting safe caching/refresh.
        return properties::bearerToken;
    }

    @Bean("catalogRestClient")
    RestClient catalogRestClient(
            RestClient.Builder bootBuilder,
            CatalogProperties props) {

        validateConfig(
                props.baseUrl(),
                props.connectTimeout(),
                props.readTimeout());

        return bootBuilder.clone()
                .baseUrl(normalizedBaseUrl(props.baseUrl()))
                .requestFactory(requestFactory(
                        props.connectTimeout(), props.readTimeout()))
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .requestInterceptor((request, body, execution) -> {
                    request.getHeaders().set(
                            "X-Api-Key", props.apiKey());
                    return execution.execute(request, body);
                })
                .build();
    }

    @Bean("shippingRestClient")
    RestClient shippingRestClient(
            RestClient.Builder bootBuilder,
            ShippingProperties props,
            ShippingTokenProvider tokens) {

        validateConfig(
                props.baseUrl(),
                props.connectTimeout(),
                props.readTimeout());

        return bootBuilder.clone()
                .baseUrl(normalizedBaseUrl(props.baseUrl()))
                .requestFactory(requestFactory(
                        props.connectTimeout(), props.readTimeout()))
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .requestInterceptor((request, body, execution) -> {
                    String token = tokens.currentToken();
                    if (token == null || token.isBlank()) {
                        throw new IllegalStateException(
                                "Shipping credential unavailable");
                    }

                    request.getHeaders().setBearerAuth(token);
                    return execution.execute(request, body);
                })
                .build();
    }

    private static JdkClientHttpRequestFactory requestFactory(
            Duration connectTimeout, Duration readTimeout) {

        HttpClient transport = HttpClient.newBuilder()
                .connectTimeout(connectTimeout)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(transport);

        factory.setReadTimeout(readTimeout);
        return factory;
    }

    private static String normalizedBaseUrl(URI uri) {
        return uri.toString().replaceFirst("/+$", "");
    }

    private static void validateConfig(
            URI uri, Duration connectTimeout, Duration readTimeout) {

        if (uri == null
                || uri.getHost() == null
                || uri.getRawUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null
                || !("http".equalsIgnoreCase(uri.getScheme())
                    || "https".equalsIgnoreCase(uri.getScheme()))) {
            throw new IllegalArgumentException(
                    "Invalid provider base URL");
        }

        if (connectTimeout == null || connectTimeout.isZero()
                || connectTimeout.isNegative()
                || readTimeout == null || readTimeout.isZero()
                || readTimeout.isNegative()) {
            throw new IllegalArgumentException(
                    "Provider timeouts must be positive");
        }
    }
}
~~~

`normalizedBaseUrl` strips trailing slashes simply for the exercise. If a provider uses a longer base path like `/gateway/catalog`, check URI joining behavior carefully; do not assume all paths are joined identically across every `UriBuilderFactory`. In production, URLs must also pass an origin/scheme allowlist and security policies for redirects/proxies.

### 8.2. Why Use @Qualifier?

Both beans have type `RestClient`. If injected without a qualifier, Spring may fail to resolve which bean to use or pick the wrong one depending on configuration. The Catalog adapter must receive:

~~~java
public CatalogApiClient(
        @Qualifier("catalogRestClient") RestClient client) {
    this.client = client;
}
~~~

The Shipping adapter receives `@Qualifier("shippingRestClient")`. Custom qualifier annotations can be used if there are more providers, but there is no need to build complex config frameworks for two clients.

### 8.3. Connection/Client Lifecycle

- `RestClient` is reused; do not instantiate per request.
- The underlying JDK transport can reuse connections; each provider has its own transport per the configuration above.
- When running on JDK 21, `HttpClient` has lifecycle APIs to close on shutdown if the application owns the transport; the configuration above keeps the transport local, so the extension exercise can manage `HttpClient` as separate beans and close them by lifecycle.
- Do not expect `RestClient` to have a `close()` method like a response stream. Connection/resource ownership depends on the transport/request factory.
- For streaming bodies, the response body must be consumed/closed per the API. In this exercise, `retrieve().body(Dto.class)` uses a message converter to read a small body.

### 8.4. Per-Provider Headers

Using an interceptor for the Shipping token allows `ShippingTokenProvider.currentToken()` to be called before each HTTP attempt, rather than snapshotting the Bearer token when creating `RestClient`. However, this interceptor **does not refresh tokens automatically**. If you add OAuth refresh later, handle 401 and replay safety in a dedicated layer rather than looping inside the interceptor.

The Catalog API key remains a separate credential; do not put it in Shipping's `defaultHeader`. Never print raw headers in debug logging, especially `Authorization` and `X-Api-Key`.

## 9. DTOs: Keeping API Contracts Separate from the Domain Model

Use records to represent payloads. For provider JSON, wrapper field types (`Long`, `Boolean`, `Integer`) detect missing fields instead of silently receiving `0` or `false`.

### 9.1. ProductResponse.java

~~~java
package com.example.integration;

import com.fasterxml.jackson.annotation.JsonProperty;

public record ProductResponse(
        String sku,
        @JsonProperty("price_minor") Long priceMinor,
        @JsonProperty("currency_code") String currencyCode,
        Boolean available) {}
~~~

### 9.2. ShippingQuoteRequest.java

~~~java
package com.example.integration;

public record ShippingQuoteRequest(
        String productSku,
        String destinationPostalCode,
        int weightGrams,
        long declaredValueMinor,
        String currencyCode) {}
~~~

### 9.3. ShippingQuoteResponse.java

~~~java
package com.example.integration;

public record ShippingQuoteResponse(
        String quoteId,
        Long shippingFeeMinor,
        String currencyCode,
        Integer etaDays) {}
~~~

### 9.4. QuoteSummary.java

~~~java
package com.example.integration;

public record QuoteSummary(
        String sku,
        long productPriceMinor,
        long shippingFeeMinor,
        long totalMinor,
        String currencyCode,
        int etaDays) {}
~~~

**Why not share one DTO?** The two providers have independent versions and schemas. A field change in Shipping must not break the Catalog parser. The application service maps validated data to a stable domain result.

## 10. Structured Errors Instead of Ambiguous Exceptions

This exercise uses three explicit error categories: HTTP status error, transport error, and response contract error. Never include raw response bodies or secrets in exception messages.

### 10.1. ProviderHttpStatusException.java

~~~java
package com.example.integration;

public final class ProviderHttpStatusException
        extends RuntimeException {

    private final String provider;
    private final int statusCode;

    public ProviderHttpStatusException(
            String provider, int statusCode) {
        super("Provider " + provider
                + " returned HTTP " + statusCode);
        this.provider = provider;
        this.statusCode = statusCode;
    }

    public String provider() {
        return provider;
    }

    public int statusCode() {
        return statusCode;
    }
}
~~~

### 10.2. ProviderTransportException.java

~~~java
package com.example.integration;

public final class ProviderTransportException
        extends RuntimeException {

    public ProviderTransportException(
            String provider, Throwable cause) {
        super("Transport failure calling " + provider, cause);
    }
}
~~~

Note that the exception cause may contain URIs/paths or other client details. If the system logs stack traces, verify redaction and never expose raw causes in user-facing responses.

### 10.3. ProviderContractException.java

~~~java
package com.example.integration;

public final class ProviderContractException
        extends RuntimeException {

    public ProviderContractException(String provider, String reason) {
        super("Invalid response contract from "
                + provider + ": " + reason);
    }

    public ProviderContractException(
            String provider, Throwable cause) {
        super("Cannot decode response from " + provider, cause);
    }
}
~~~

Only include application-owned constant reasons, never raw JSON/body text. HTTP status 429 does not inherently mean a transport failure, and a DNS/TLS exception is not an HTTP 500 from the provider.

## 11. CatalogApiClient: Synchronous GET with Safe URI Variables

### 11.1. Complete Adapter

~~~java
package com.example.integration;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public final class CatalogApiClient {
    private final RestClient client;

    public CatalogApiClient(
            @Qualifier("catalogRestClient") RestClient client) {
        this.client = client;
    }

    public ProductResponse getProduct(String sku) {
        validateSku(sku);

        try {
            ProductResponse value = client.get()
                    .uri(builder -> builder
                            .path("/v1/products/{sku}")
                            .queryParam("currency", "VND")
                            .build(sku))
                    .retrieve()
                    .onStatus(
                            status -> status.value() >= 300,
                            (request, response) -> {
                                throw new ProviderHttpStatusException(
                                        "catalog",
                                        response.getStatusCode().value());
                            })
                    .body(ProductResponse.class);

            validateProduct(sku, value);
            return value;

        } catch (ResourceAccessException error) {
            throw new ProviderTransportException(
                    "catalog", error);
        } catch (RestClientException error) {
            throw new ProviderContractException(
                    "catalog", error);
        }
    }

    private static void validateSku(String sku) {
        if (sku == null ||
                !sku.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid product SKU");
        }
    }

    private static void validateProduct(
            String requestedSku, ProductResponse value) {

        if (value == null) {
            throw new ProviderContractException(
                    "catalog", "empty body");
        }

        if (!requestedSku.equals(value.sku())
                || value.priceMinor() == null
                || value.priceMinor() < 0
                || !"VND".equals(value.currencyCode())
                || value.available() == null) {

            throw new ProviderContractException(
                    "catalog", "missing or inconsistent fields");
        }
    }
}
~~~

### 11.2. Explanation of Key Points

- `.uri(builder -> ...)` passes the SKU as a URI variable instead of manual string concatenation. Input is allowlisted so arbitrary slashes/query fragments are blocked.
- `queryParam("currency","VND")` makes the query explicit rather than relying on manual `?` concatenation.
- `.retrieve()` transitions the request to response extraction.
- `.onStatus(status -> status.value() >= 300, ...)` handles 3xx (since redirects are disabled), 4xx, and 5xx, preventing an empty 302 from being parsed as a product.
- `.body(ProductResponse.class)` can return `null` if the body is empty; it must be validated.
- An HTTP 200 with JSON missing `price_minor` must not silently become a price of 0.
- `ResourceAccessException` fits certain I/O/request-factory errors; exception taxonomy varies by transport. `RestClientException` maps response conversion errors in this example. Verify the cause chain with real tests.

### 11.3. Do Not Ignore available=false

The adapter only checks schema and contract; it does not decide "product out of stock, so retry". The application service will decline the quote or return the appropriate business outcome when `available=false`.

### 11.4. Handling 404, 429, and 503

- 404: product does not exist; can be mapped to domain `ProductNotFound` at the application boundary.
- 429: rate limit; inspect `Retry-After` if an authorized retry policy is integrated.
- 503: dependency unavailable; bounded GET retries are possible if deadline remains.
- 401/403: check API key/permissions; never retry indefinitely with the same credential.

The example above preserves the status code; an extension can add an error category and sanitized request/correlation ID, without retaining unbounded error bodies.

## 12. ShippingApiClient: Synchronous POST with Bearer Token

### 12.1. Complete Adapter

~~~java
package com.example.integration;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public final class ShippingApiClient {
    private final RestClient client;

    public ShippingApiClient(
            @Qualifier("shippingRestClient") RestClient client) {
        this.client = client;
    }

    public ShippingQuoteResponse quote(
            ShippingQuoteRequest command) {

        if (command == null
                || command.productSku() == null
                || command.weightGrams() <= 0
                || command.weightGrams() > 100000
                || command.declaredValueMinor() < 0
                || !"VND".equals(command.currencyCode())
                || command.destinationPostalCode() == null
                || !command.destinationPostalCode()
                        .matches("[0-9]{6}")) {
            throw new IllegalArgumentException(
                    "Invalid shipping quote request");
        }

        try {
            ShippingQuoteResponse value = client.post()
                    .uri("/v2/quotes")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .body(command)
                    .retrieve()
                    .onStatus(
                            status -> status.value() >= 300,
                            (request, response) -> {
                                throw new ProviderHttpStatusException(
                                        "shipping",
                                        response.getStatusCode().value());
                            })
                    .body(ShippingQuoteResponse.class);

            if (value == null
                    || value.quoteId() == null
                    || value.quoteId().isBlank()
                    || value.shippingFeeMinor() == null
                    || value.shippingFeeMinor() < 0
                    || !"VND".equals(value.currencyCode())
                    || value.etaDays() == null
                    || value.etaDays() < 0) {

                throw new ProviderContractException(
                        "shipping",
                        "missing or inconsistent fields");
            }

            return value;

        } catch (ResourceAccessException error) {
            throw new ProviderTransportException(
                    "shipping", error);
        } catch (RestClientException error) {
            throw new ProviderContractException(
                    "shipping", error);
        }
    }
}
~~~

### 12.2. Why Not Auto-Retry POST?

A quote POST might just be a computational query, yet HTTP POST **is not guaranteed idempotent by HTTP semantics**. Some vendors persist quotes, charge fees, or record transactions upon receiving the request. If a timeout occurs after the server already processed it, the client cannot tell the outcome from the exception alone.

Only retry if the provider publishes a retry-safe/idempotency key contract and the client can replay the exact same body. Never add a global `retry(3)` in a request interceptor.

### 12.3. Authentication Is Attached at Send Time

`ShippingApiClient` does not take the Bearer token directly; that is handled by `shippingRestClient` and `ShippingTokenProvider`. Changing how tokens are fetched per client context does not alter the POST code; never put tokens in query/path or JSON bodies.

## 13. QuoteService: Coordinating Two Sources and Summing Safely

~~~java
package com.example.integration;

import org.springframework.stereotype.Service;

@Service
public final class QuoteService {
    private final CatalogApiClient catalog;
    private final ShippingApiClient shipping;

    public QuoteService(
            CatalogApiClient catalog,
            ShippingApiClient shipping) {
        this.catalog = catalog;
        this.shipping = shipping;
    }

    public QuoteSummary quote(
            String sku, String postalCode, int weightGrams) {

        ProductResponse product = catalog.getProduct(sku);

        if (!product.available()) {
            throw new IllegalStateException(
                    "Product is not available");
        }

        ShippingQuoteRequest command =
                new ShippingQuoteRequest(
                        product.sku(),
                        postalCode,
                        weightGrams,
                        product.priceMinor(),
                        product.currencyCode());

        ShippingQuoteResponse delivery = shipping.quote(command);

        if (!product.currencyCode()
                .equals(delivery.currencyCode())) {
            throw new ProviderContractException(
                    "shipping", "currency mismatch");
        }

        long total = Math.addExact(
                product.priceMinor(),
                delivery.shippingFeeMinor());

        return new QuoteSummary(
                product.sku(),
                product.priceMinor(),
                delivery.shippingFeeMinor(),
                total,
                product.currencyCode(),
                delivery.etaDays());
    }
}
~~~

### 13.1. Expected Result

With a price of 125,000 and shipping fee of 22,000 VND, `totalMinor=147000`. `Math.addExact` detects integer overflow instead of silently returning a negative/corrupted sum.

### 13.2. When Catalog Fails, Is Shipping Called?

**No.** The service calls Catalog first; if Catalog throws an HTTP/transport/contract error or the product is unavailable, the flow terminates before calling Shipping. The test suite must assert `shippingServer.getRequestCount() == 0` in those cases.

### 13.3. Is Synchronous Appropriate for Every Business Case?

Yes, if application threads have sufficient capacity and latency budgets meet the SLA. For many parallel outbound calls or large-scale streaming, consider async/reactive APIs or virtual threads per project architecture. However, **do not switch to WebClient just to perform one synchronous GET/POST**: clarity and operability take priority in this exercise.

## 14. Integration Tests with Two Fake Providers

Use **MockWebServer 4.x** to spin up two local HTTP servers, each on a dynamic port. Two real `RestClient` instances send HTTP requests to them; inspect `RecordedRequest` to verify the actual emitted requests.

### 14.1. QuoteServiceHttpTest.java

~~~java
package com.example.integration;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class QuoteServiceHttpTest {
    private MockWebServer catalogServer;
    private MockWebServer shippingServer;
    private QuoteService service;

    @BeforeEach
    void setUp() throws Exception {
        catalogServer = new MockWebServer();
        shippingServer = new MockWebServer();
        catalogServer.start();
        shippingServer.start();

        CatalogProperties catalogProps = new CatalogProperties(
                catalogServer.url("/").uri(),
                "catalog-test-key",
                Duration.ofMillis(300),
                Duration.ofSeconds(2));

        ShippingProperties shippingProps = new ShippingProperties(
                shippingServer.url("/").uri(),
                "shipping-test-token",
                Duration.ofMillis(500),
                Duration.ofSeconds(3));

        ProviderClientsConfig config = new ProviderClientsConfig();

        RestClient catalogHttp = config.catalogRestClient(
                RestClient.builder(), catalogProps);

        RestClient shippingHttp = config.shippingRestClient(
                RestClient.builder(), shippingProps,
                () -> "shipping-test-token");

        service = new QuoteService(
                new CatalogApiClient(catalogHttp),
                new ShippingApiClient(shippingHttp));
    }

    @AfterEach
    void tearDown() throws Exception {
        try {
            if (catalogServer != null) {
                catalogServer.shutdown();
            }
        } finally {
            if (shippingServer != null) {
                shippingServer.shutdown();
            }
        }
    }

    @Test
    void computesQuoteAndIsolatesCredentials() throws Exception {
        catalogServer.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"sku":"SKU-17",
                         "price_minor":125000,
                         "currency_code":"VND",
                         "available":true}
                        """));

        shippingServer.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"quoteId":"SHIP-Q-17",
                         "shippingFeeMinor":22000,
                         "currencyCode":"VND",
                         "etaDays":3}
                        """));

        QuoteSummary result =
                service.quote("SKU-17", "700000", 1200);

        assertEquals("SKU-17", result.sku());
        assertEquals(125000L, result.productPriceMinor());
        assertEquals(22000L, result.shippingFeeMinor());
        assertEquals(147000L, result.totalMinor());
        assertEquals("VND", result.currencyCode());
        assertEquals(3, result.etaDays());

        RecordedRequest catalogRequest =
                catalogServer.takeRequest(1, TimeUnit.SECONDS);
        RecordedRequest shippingRequest =
                shippingServer.takeRequest(1, TimeUnit.SECONDS);

        assertNotNull(catalogRequest);
        assertNotNull(shippingRequest);

        // Credentials must match the right provider, with no cross-leak.
        assertEquals("GET", catalogRequest.getMethod());
        assertEquals(
                "/v1/products/SKU-17?currency=VND",
                catalogRequest.getPath());
        assertEquals("catalog-test-key",
                catalogRequest.getHeader("X-Api-Key"));
        assertNull(catalogRequest.getHeader("Authorization"));

        assertEquals("POST", shippingRequest.getMethod());
        assertEquals("/v2/quotes", shippingRequest.getPath());
        assertEquals("Bearer shipping-test-token",
                shippingRequest.getHeader("Authorization"));
        assertNull(shippingRequest.getHeader("X-Api-Key"));

        String contentType =
                shippingRequest.getHeader("Content-Type");
        assertNotNull(contentType);
        assertTrue(contentType.startsWith("application/json"));

        JsonNode sent = new ObjectMapper().readTree(
                shippingRequest.getBody().readUtf8());

        assertEquals("SKU-17",
                sent.get("productSku").asText());
        assertEquals("700000",
                sent.get("destinationPostalCode").asText());
        assertEquals(1200,
                sent.get("weightGrams").asInt());
        assertEquals(125000L,
                sent.get("declaredValueMinor").asLong());
        assertEquals("VND",
                sent.get("currencyCode").asText());

        assertEquals(1, catalogServer.getRequestCount());
        assertEquals(1, shippingServer.getRequestCount());
    }
}
~~~

This test instantiates `RestClient.builder()` directly, so it does not boot a Spring context. It tests the HTTP protocol, adapters, and orchestration. Add a small Spring context test to verify bean names/qualifiers, property binding, and Boot customizers.

### 14.2. Why Assert the JSON Body?

A test asserting only HTTP 200 or `totalMinor` can miss the client sending the wrong `weightGrams` or currency. `RecordedRequest.getBody()` inspects the serialized payload, and `JsonNode` avoids sensitivity to JSON key ordering.

### 14.3. Never Use Real Credentials

All tokens and API keys in tests are synthetic strings. Never print entire `RecordedRequest` objects or headers to CI logs when fixtures in other systems might hold PII or secrets.

## 15. Required Test Cases Table

Create additional tests with each server/response queue reset between methods; never share queues across parallel tests.

| ID | Catalog | Shipping | Outcome |
| --- | --- | --- | --- |
| T01 | 200 valid | 200 valid | Total 147000; exactly 1 GET + 1 POST |
| T02 | 404 | Not called | Catalog status error, 404 |
| T03 | 401 | Not called | Auth failure; do not retry stale API key |
| T04 | 429 + Retry-After | Not called | Preserve 429, no blind retry |
| T05 | 503 | Not called | Preserve 503, no retry in baseline |
| T06 | 200 empty body | Not called | `ProviderContractException` |
| T07 | 200 malformed JSON | Not called | Parse/contract failure |
| T08 | 200 available=false | Not called | Business unavailable |
| T09 | 200 missing price_minor | Not called | Contract failure, never default to 0 |
| T10 | 200 valid | 401 | Shipping auth failure |
| T11 | 200 valid | 422 | Shipping validation error |
| T12 | 200 valid | 503 | POST sent once only |
| T13 | 200 valid | Wrong currency | Contract failure |
| T14 | 200 valid | Empty/invalid JSON | Contract failure |
| T15 | 302 Location other origin | Not called | Do not follow redirect |
| T16 | Delay headers > timeout | Not called | Transport timeout |
| T17 | Invalid SKU | Not called | Validated before HTTP |
| T18 | 200 valid | Blank token | Credential failure, no request sent |

### 15.1. 404 Must Stop Before Shipping

Add to the test class already created:

~~~java
@Test
void catalog404StopsBeforeShipping() {
    catalogServer.enqueue(new MockResponse()
            .setResponseCode(404));

    ProviderHttpStatusException error =
            assertThrows(
                    ProviderHttpStatusException.class,
                    () -> service.quote(
                            "SKU-17", "700000", 1200));

    assertEquals("catalog", error.provider());
    assertEquals(404, error.statusCode());
    assertEquals(1, catalogServer.getRequestCount());
    assertEquals(0, shippingServer.getRequestCount());
}
~~~

If Shipping receives a request after Catalog 404, the service is not short-circuiting properly.

### 15.2. Missing Price Must Not Be Treated as 0

~~~java
@Test
void missingPriceIsContractFailure() {
    catalogServer.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"sku":"SKU-17",
                     "currency_code":"VND",
                     "available":true}
                    """));

    assertThrows(ProviderContractException.class,
            () -> service.quote("SKU-17", "700000", 1200));

    assertEquals(0, shippingServer.getRequestCount());
}
~~~

A missing JSON field differs from a valid business price of `0`. Boxed `Long`/`Boolean` types catch missing data.

### 15.3. Shipping POST 503 Must Not Auto-Retry

~~~java
@Test
void shipping503DoesNotRetryPostAutomatically() {
    catalogServer.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"sku":"SKU-17",
                     "price_minor":125000,
                     "currency_code":"VND",
                     "available":true}
                    """));

    shippingServer.enqueue(new MockResponse()
            .setResponseCode(503));

    ProviderHttpStatusException error =
            assertThrows(
                    ProviderHttpStatusException.class,
                    () -> service.quote(
                            "SKU-17", "700000", 1200));

    assertEquals("shipping", error.provider());
    assertEquals(503, error.statusCode());
    assertEquals(1, catalogServer.getRequestCount());
    assertEquals(1, shippingServer.getRequestCount());
}
~~~

If an advanced extension allows retrying POST under an idempotency contract, update the count assertion and add a fixed idempotency key per logical operation.

## 16. Testing Timeouts Per Provider

### 16.1. Server Intentionally Holds Response Headers

~~~java
catalogServer.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(2500, TimeUnit.MILLISECONDS)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"sku\":\"SKU-17\","
                + "\"price_minor\":1,"
                + "\"currency_code\":\"VND\","
                + "\"available\":true}"));

assertThrows(
        ProviderTransportException.class,
        () -> service.quote("SKU-17", "700000", 1200));

assertEquals(0, shippingServer.getRequestCount());
~~~

In the fixture, Catalog has a 2 s read timeout, while the server delays headers for 2.5 s. The test mainly asserts the failure type and that Shipping is not called; it does **not** assert an exact elapsed duration of 2,000 ms. Scheduling and CI introduce jitter. A JDK request factory timeout has version-specific semantics across JDK/Framework versions; verify against the actual target runtime.

### 16.2. Header Delay vs. Body Delay

`setHeadersDelay(...)` delays response headers, whereas `setBodyDelay(...)` sends headers first and delays the body. With `RestClient.retrieve().body(Dto.class)`, deserialization waits for the complete body. Do not claim body timeout coverage using a test that only sleeps before headers.

### 16.3. Pool Wait and DNS/TLS Tests Are Separate Exercises

Sleeping inside an HTTP handler **does not induce TCP connect delay**. To test connect timeout, use a network fixture that drops packets; to test TLS trust, use an HTTPS test server and test CA; to test pool wait, use a small pool capacity and hold connections/response bodies explicitly.

### 16.4. Overall Deadline

Two sequential calls can each stay under their individual timeouts while exceeding the total SLA together. For example, Catalog takes 1.8 s and Shipping takes 3.5 s: the service exceeds 5 s plus processing overhead. An advanced exercise is passing remaining deadline budgets to each request; individual connect/read timeouts do not replace a logical operation deadline.

## 17. Per-Provider Retry Decisions

The baseline does not install automatic retries. If you add them, choose a single retry owner and verify against a fake server.

| Operation/status | Retry? | Conditions |
| --- | --- | --- |
| Catalog GET 503 | Possibly | Safe GET, bounded attempts and deadline |
| Catalog GET 429 | Possibly | Honor Retry-After/quota |
| Catalog GET DNS/connect reset | Possibly | Deadline remains, no storm |
| Catalog GET 400/401/403 | No blind HTTP retry | Fix request/credential/permission |
| Shipping POST 503 | Not by default | Remote operation may have processed |
| Shipping POST read timeout | Not by default | Outcome uncertain |
| Shipping POST 422 | No | Request validation/business failure |
| Request using one-shot InputStream | No if body non-replayable | Retry loses/duplicates bytes |

### 17.1. Retry-After and Deadline

If `429 Retry-After: 3` arrives when the application deadline has 1 s left, do not wait 3 s and retry. Transition to a rate-limited/deadline outcome. `Retry-After` can also be an HTTP-date, not only delta seconds.

### 17.2. Idempotency Key

If Shipping provides an idempotency contract, generate a stable key per logical operation and keep it identical across attempts. Otherwise, send POST once. Never infer an operation is idempotent from its `/quotes` name.

### 17.3. Transport Errors Have No HTTP Status

DNS/connect/TLS timeouts differ from HTTP 500. Record `outcome=transport_failure` with status absent; never fabricate status 500. Keep separate retry policies for `TransportException` and `HttpStatusException`.

## 18. Verifying Configuration and Spring Bean Wiring

The test suite in section 14 instantiates `RestClient.builder()` directly, bypassing the Spring context. Add a `@SpringBootTest` or configuration-context test to verify `@EnableConfigurationProperties`, bean names/qualifiers, and Spring Boot customizations.

### 18.1. Injecting Dynamic URLs into the Spring Context

Use `@DynamicPropertySource` in JUnit 5 to inject values from the two fake servers:

~~~java
@DynamicPropertySource
static void providerUrls(DynamicPropertyRegistry registry) {
    registry.add("integration.catalog.base-url",
            () -> catalogServer.url("/").toString());
    registry.add("integration.catalog.api-key",
            () -> "catalog-test-key");
    registry.add("integration.catalog.connect-timeout",
            () -> "300ms");
    registry.add("integration.catalog.read-timeout",
            () -> "2s");

    registry.add("integration.shipping.base-url",
            () -> shippingServer.url("/").toString());
    registry.add("integration.shipping.bearer-token",
            () -> "shipping-test-token");
    registry.add("integration.shipping.connect-timeout",
            () -> "500ms");
    registry.add("integration.shipping.read-timeout",
            () -> "3s");
}
~~~

This snippet is a **supplementary method**, not a complete test class. In an actual class, start both static fake-server fixtures before Spring initializes the context and shut them down after the suite; never assume `@BeforeAll` always runs before Spring resolves dynamic properties.

### 18.2. Negative Configuration Tests

Verify the application rejects these configurations:

- Catalog missing `api-key` or Shipping missing `bearer-token`.
- Zero, negative, or unparseable timeouts.
- Base URL missing host/scheme, or containing userinfo/query/fragment.
- Base URL outside the environment allowlist.
- Same token attached to both Catalog and Shipping.
- Boot context failing to disambiguate beans if `@Qualifier` is removed.

`@NotBlank` and `@NotNull` are not enough to prove a URL is safe; in production, enforce an origin allowlist and HTTPS per security policy. Allow cleartext HTTP only for the exercise's local loopback fake servers.

## 19. Preventing Credential Leaks and SSRF

Never accept an arbitrary absolute URL from a user and pass it to `RestClient.uri(URI)` on a client carrying an API key or token. An absolute URI can bypass the intended base URL; this is especially dangerous when provider credentials live in an interceptor.

### 19.1. Guardrails

1. Base URLs come only from trusted deployment configuration and are validated.
2. Adapters build URIs using fixed relative paths defined in the API contract.
3. SKUs/path variables and queries are validated or schema-encoded properly.
4. Never follow redirects to untrusted origins; the JDK transport in the example uses `Redirect.NEVER`.
5. Never place API keys, Bearer tokens, or personal data in query strings or path segments.
6. Enforce standard TLS certificate/hostname verification; never trust-all.
7. Never use a shared `RestClient` with credentials spanning multiple tenants or providers.
8. Redact `Authorization`, `X-Api-Key`, `Cookie`, and raw JSON bodies in logs.
9. Credential rotation must have a clear owner and dedicated tests; a 401 does not automatically mean a token expired.
10. If a provider requires a proxy, separate proxy credentials from origin credentials.

### 19.2. The Exercise's Shipping Token Is Only a Lab Fixture

Taking `ShippingProperties.bearerToken` from an environment variable makes the lab reproducible. In production, if tokens are short-lived, replace `ShippingTokenProvider` with a token manager providing issuer/audience/scope/subject isolation, single-flight refresh, and version checks. **Never** refresh concurrently without bounds when multiple calls receive 401 simultaneously.

## 20. Per-Provider Observability

An operational dashboard needs to distinguish Catalog from Shipping instead of lumping all errors under `ExternalApiException`.

| Signal | Meaning |
| --- | --- |
| `http.client.requests` when Spring observation is enabled | HTTP exchange timing/status |
| `provider=catalog/shipping` | Low-cardinality dependency alias |
| `route=/v1/products/{sku}` | Route template, not raw SKU |
| `outcome=success/http_error/transport_failure/contract_error` | Outcome classification |
| `logical_quote_duration` | Total duration of two sequential calls |
| `provider_timeout_total` | Timeouts per provider |
| `provider_response_contract_failure_total` | JSON/schema errors |
| `provider_retry_attempts_total` | Attempts if controlled retry is enabled |

These are **suggested application metrics**, not names that Spring automatically emits out of the box. You need a Micrometer Observation/registry/exporter or matching instrumentation to collect them.

### 20.1. Trace Model

~~~text
QuoteService.quote
  ├─ CatalogApiClient.getProduct
  │    └─ HTTP GET /v1/products/{sku}
  └─ ShippingApiClient.quote
       └─ HTTP POST /v2/quotes
~~~

If DNS/connect/TLS fails before a response, there may be no HTTP status; record a distinct transport outcome rather than faking 500. Measure application logical duration separately; mathematically, `p95(Catalog) + p95(Shipping)` **does not equal** `p95(QuoteService)`.

### 20.2. Operations

Monitor per-provider request/error rates, p95/p99 with well-populated histograms, 401/403 spikes after credential rotation, 429 rate limits, 503 availability, network timeouts, pool saturation, and retry counts if enabled. Alerts should require both error ratio and minimum volume to avoid false alarms during low traffic.

## 21. Deploying Across Environments

| Environment | Base URL | Credentials | Controls |
| --- | --- | --- | --- |
| Lab | Two MockWebServer dynamic ports | Synthetic API key/Bearer | No external network |
| Dev | Fake or sandbox APIs | Dev-only secrets | Config isolation |
| Staging | Vendor sandbox endpoints | Secret manager, sandbox keys | Separate quota and test data |
| Production | Approved provider origins | Production secret manager | HTTPS, audit, monitoring |

A single artifact can switch URLs/credentials/timeouts via configuration, but it **cannot** automatically absorb arbitrary API contract changes. If a vendor changes method/path/header/schema or authentication flow, adapters and tests must be updated intentionally.

### 21.1. No Silent Fallbacks to Another Environment

If `CATALOG_BASE_URL` is missing, never fall back to a default localhost URL that silently routes production requests elsewhere. If a credential is blank, fail startup. Never commit real secrets to `application.yml` or test fixtures.

## 22. Recommended Implementation and Execution Order

1. Create a Java 21 Spring Boot project; add Web, Validation, Actuator, and MockWebServer test dependencies.
2. Create the two configuration records; verify startup validation.
3. Create the two named `RestClient` beans with cloned builders, separate base URLs, timeouts, and headers.
4. Create `ShippingTokenProvider` and ensure the Shipping token never reaches Catalog.
5. Create the DTOs and three typed exceptions.
6. Implement Catalog GET with URI template/query and response validation.
7. Implement Shipping POST with JSON and status/contract handling.
8. Implement `QuoteService` checking availability, currency, and `Math.addExact`.
9. Start both local servers, enqueue happy-path responses, and assert request counts and headers.
10. Add tests for 404/429/503, malformed/empty body, missing fields, and wrong currency.
11. Add timeout and no-redirect tests.
12. Add the Spring context test, operational metrics, and security checks.

### 22.1. Running the Tests

In a project with the Gradle wrapper:

~~~bash
./gradlew test
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat test
~~~

These commands are **for learners to run** when building the practice project; this document does not assert that builds/tests have been run on a live repository. If using Maven, run the equivalent Maven test command.

### 22.2. When Tests Fail

- Fake server returns unexpected 404: inspect method, base URL/path/query via `RecordedRequest`.
- Spring ambiguous bean error: check `@Qualifier` and bean names.
- Jackson parse error: check `@JsonProperty` and `Content-Type`.
- Status 302 returns empty body: check redirect policy and `onStatus` for codes `>= 300`.
- Timeout does not trigger: check request factory/timeout and where delay is placed on the fake server.
- Shipping receives `X-Api-Key`: check builder cloning/interceptor scoping.
- Test hangs: every `takeRequest` needs a timeout; servers must be shut down.
- Missing price becomes `0`: use boxed `Long` and contract validation.

## 23. Extension Exercises

### 23.1. Adding a Third Provider

Create a `TaxProvider` using a distinct credential and timeout that returns tax by currency. Add `TaxApiClient` without altering Catalog/Shipping credentials. In `QuoteService`, sum using `Math.addExact`; test that a failure in one provider does not cause another client to auto-retry.

### 23.2. Multi-Currency Pricing

Allow Catalog to return VND/USD/EUR. Use a `Money` representation with explicit amount/scale/currency instead of directly adding `long` values across different units. If FX conversion is required, fetch rates from a service with snapshot/versioning; never use `double` or guess exchange rates.

### 23.3. Safe OAuth Refresh

Replace the static `ShippingTokenProvider` with a token manager caching tokens per issuer/audience/scope/subject. Write a test with 10 concurrent callers receiving 401 where only one refresh leader runs, stale 401s are version-checked, and expired refresh tokens are not blindly retried after timeout.

### 23.4. GET Retry with Backoff

Retry Catalog GET only on 503/429 or allowlisted transport failures, with a small max-attempts cap, exponential backoff + jitter, `Retry-After`, overall deadline, and attempt-count metrics. Use a fake clock to test backoff policy; avoid long sleeps on test threads.

### 23.5. Multipart/Streaming

Extend Shipping to upload documents. Use streaming bodies with appropriate timeouts and byte caps; verify bodies are closed on success, error, or cancellation. Never replay a one-shot `InputStream` simply because of a network timeout.

## 24. Acceptance Criteria and Grading Rubric

| Criterion | Weight | Evidence |
| --- | ---: | --- |
| Two clients with separate URL/headers/timeout configs | 20% | Config properties + named beans |
| GET/POST exact method/URI/header/body | 20% | Fake server `RecordedRequest`s |
| Deserialize and validate contract/amount/currency | 15% | DTO validation and summary assertions |
| Status/transport/contract errors separated | 15% | Negative tests |
| Security: no credential leakage/redirect | 10% | Header isolation, no-follow test |
| Safe timeout/retry policy | 10% | Delay-header, no POST replay tests |
| Test isolation, lifecycle, CI repeatability | 10% | Dynamic ports, teardown, stable tests |

**Passing bar:** no hardcoded secrets/ports, HTTP clients are reused, tests T01–T18 (or equivalent cases) are implemented, and the application does not automatically retry Shipping POST. An extension submission passes only if retry safety/idempotency and bounded deadlines are proven with explicit tests.

## 25. Self-Review Checklist

1. Do Catalog and Shipping use two distinct `RestClient` beans with explicit qualifiers?
2. Are base URLs and secrets loaded from configuration/secret manager, never hardcoded?
3. Is Catalog's API key ever sent to Shipping?
4. Is Shipping's Bearer token ever sent to Catalog?
5. Does each provider have appropriate connect/read timeouts?
6. Does the JDK transport block unintended automatic redirects?
7. Are URI variables and query parameters properly encoded and validated?
8. Are required request/response JSON fields validated?
9. Are prices/fees integer amounts in matching currencies before summing?
10. Are empty bodies, invalid JSON, and unknown fields handled per contract?
11. Are HTTP 3xx/4xx/5xx classified rather than treated as successful bodies?
12. Are DNS/connect/TLS failures separated from HTTP statuses?
13. Does POST avoid blind retries when the remote outcome is unknown?
14. Do tests use two fake servers on dynamic ports?
15. Do tests assert method/path/query/headers/body/counts?
16. Do timeout tests have finite deadlines and resource cleanup?
17. Are raw credentials absent from logs, test reports, and exception messages?
18. Are Spring bean wiring and startup config validation tested?
19. Are metrics/traces tracked per provider and per logical operation?
20. Can environments be switched purely via configuration while keeping the API contract explicit?

## 26. Official References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, status handlers, request body, interceptors, and configuration.
- [Spring Framework — HTTP Client Request Factories](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-client-http-client): choosing a transport/factory.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): binding properties, environment variables, and config validation.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): Boot `RestClient.Builder` and customization.
- [JDK 21 HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connect timeout, redirects, and lifecycle.
- [JDK 21 HttpRequest API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): request timeout and URI.
- [MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver): fake server, response queue, and `RecordedRequest`.
- [Spring Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): HTTP client observations and metrics integration.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/POST, HTTP statuses, and idempotency.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): protecting `Authorization: Bearer`.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): credential management and rotation.
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): allowlisting URLs and origin restrictions.

API/builder factories and timeout semantics must be verified against the project's actual Spring/JDK versions. All URLs, credentials, and payloads in this lesson are synthetic data for hands-on practice.

## 27. Conclusion

A **reliable** synchronous HTTP client is not just calling `RestClient.get()` or `RestClient.post()` and parsing JSON. It must know which provider is being called, which credentials may be sent to that origin, whether the request has the exact method/path/body, what timeouts and response statuses mean, whether the body truly satisfies the contract, and whether the operation is safe to retry.

Completing this exercise equips you to build two independently configured `RestClient` adapters, coordinate them through an application service, detect API contract drift, and verify all outbound requests against fake servers—forming an extensible foundation for authentication, retries, pooling, observability, and production operations.
