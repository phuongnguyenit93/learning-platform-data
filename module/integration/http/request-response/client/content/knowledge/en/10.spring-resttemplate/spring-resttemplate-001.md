# RestTemplate, RestTemplateBuilder, and Spring Boot Configuration

## 1. Objectives and Context

This lesson belongs to the **Spring RestTemplate** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In a service integration application, an HTTP client needs to do more than send a GET request: build correct URIs, pass headers and credentials, choose HTTP methods, read responses, control timeouts, handle retries, manage connections, log errors, and test under abnormal network conditions.

`RestTemplate` is a **synchronous (blocking)** HTTP API belonging to the Spring Framework; `RestTemplateBuilder` is a **Spring Boot** utility for building and customizing `RestTemplate` consistently. These two components often appear together, but they **do not serve the same role**.

After this lesson, you will be able to:

- Distinguish between `RestTemplate`, `RestOperations`, `RestTemplateBuilder`, and configuration components provided by Spring Boot.
- Create and inject `RestTemplate` as a Spring bean, instead of creating a new client per call.
- Externalize base URI, connect/read timeouts, headers, interceptors, and per-partner settings into configuration.
- Understand the limitations of timeouts on request factories and how to switch transport to Apache HttpClient 5 when connection pooling is needed.
- Distinguish HTTP 4xx/5xx errors from I/O errors, place retries at the right layer, observe, and test abnormal network scenarios.
- Determine when to continue using `RestTemplate` and when to consider `RestClient` or `WebClient`.

**Version scope:** Examples using `org.springframework.boot.web.client.RestTemplateBuilder` and `setConnectTimeout`/`setReadTimeout` methods are written for **Spring Boot 3.x + Spring Framework 6.x + Java 17+**. In other Spring Boot versions, packages or builder methods may change; cross-check the API of the exact version your project uses. Principles regarding pools, deadlines, errors, and lifecycle do not depend on these version-specific examples.

## 2. Distinguishing the Components

| Component | Belongs to | Purpose |
|---|---|---|
| `RestTemplate` | Spring Framework (`spring-web`) | Executes GET, POST, PUT, DELETE, exchange, etc. via a blocking API. |
| `RestOperations` | Spring Framework | Interface describing REST operations, useful when programming against an abstraction. |
| `RestTemplateBuilder` | Spring Boot | Configures and builds a `RestTemplate` with timeouts, request factory, converters, interceptors, customizers, etc. |
| `RestTemplateCustomizer` | Spring Boot | Customizes `RestTemplate` instances built from the Boot-configured builder, e.g., adding common interceptors/observations. |
| `ClientHttpRequestFactory` | Spring Framework | HTTP transport adapter: connects, writes requests, and receives responses via a concrete implementation. |
| `HttpMessageConverter` | Spring Framework | Converts Java objects ↔ request/response bodies (JSON, text, byte array, etc.). |
| `ResponseErrorHandler` | Spring Framework | Defines what constitutes an HTTP error and how to react to status codes. |
| `ClientHttpRequestInterceptor` | Spring Framework | Intercepts outgoing requests and incoming responses to add headers, traces, or operational logic. |

Typical call flow:

```mermaid
flowchart TD
    A[OrderService] --> B[PartnerGateway]
    B --> C[RestTemplate bean]
    C --> D[ClientHttpRequestFactory]
    D --> E[HTTP transport / pool]
    E --> F[Partner API]
    F --> E
    E --> D
    D --> G[HttpMessageConverter / ErrorHandler]
    G --> C
    C --> B
```

**Two things to distinguish:**

1. `RestTemplateBuilder` creates the configuration and `RestTemplate` instance; **it does not send requests on behalf of RestTemplate**.
2. `RestTemplate` is a Spring-level HTTP facade; whether connection pooling, proxy support, TLS, or granular timeouts are available depends on **`ClientHttpRequestFactory` and the actual underlying transport client**.

## 3. What Does Spring Boot Auto-Configure?

In Spring Boot 3.x, when an application has appropriate Spring HTTP client dependencies and auto-configuration is enabled, Boot typically provides a **`RestTemplateBuilder` with Boot's customizations already applied**. Boot **does not create a default `RestTemplate` bean for every application**: each service has its own upstreams, credentials, timeouts, and policies, so the application must explicitly define the beans it needs.

Minimal example:

```java
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class HttpClientConfiguration {

    @Bean
    public RestTemplate partnerRestTemplate(RestTemplateBuilder builder) {
        return builder.build();
    }
}
```

Using via dependency injection:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class PartnerHealthClient {
    private final RestTemplate restTemplate;

    public PartnerHealthClient(
            @Qualifier("partnerRestTemplate") RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public String ping() {
        return restTemplate.getForObject(
                "https://partner.example.com/health", String.class);
    }
}
```

Here, `RestTemplate` is a reused bean, while the builder is used **during configuration**. Creating a bean does not mean it already has production-ready connect/read timeouts; those must be designed and verified.

### 3.1. Why Inject the Builder from Spring Boot?

Note the difference:

```java
// Recommended inside a Spring Boot application:
RestTemplate restTemplate = injectedBuilder.build();

// Bypasses the builder customizations provided by Boot:
RestTemplate unconfigured = new RestTemplate();
RestTemplate another = new RestTemplateBuilder().build();
```

`new RestTemplate()` is still a valid Spring API. However, the last two manual approaches **do not go through the Boot-configured builder in the application context**, so they may bypass `RestTemplateCustomizer` beans, message converters, or observations configured via Boot.

Customizations depend on starters, actuator, Micrometer, and the Spring Boot version, so **do not assume simply adding a dependency automatically gives every template tracing/metrics**. Verify the injected bean and actual emitted metrics/spans.

### 3.2. How Should Builder and RestTemplate Be Used?

`RestTemplateBuilder` is designed in the builder pattern: each applied setting produces a corresponding builder to continue constructing the template. Multiple templates for different partners can be created from one base builder:

```java
@Bean
RestTemplate inventoryTemplate(RestTemplateBuilder builder) {
    return builder
            .rootUri("https://inventory.example.com")
            .build();
}

@Bean
RestTemplate billingTemplate(RestTemplateBuilder builder) {
    return builder
            .rootUri("https://billing.example.com")
            .build();
}
```

**Finish configuring `RestTemplate` before allowing multiple threads to use it.** HTTP call methods can be used concurrently on a shared template when the request factory and supporting components are properly configured; you should not add or remove message converters or interceptors on a bean while the application is actively serving requests.

If multiple beans of the same type exist, use `@Qualifier` or bean names to avoid injecting the wrong endpoint and accidentally sending partner A's token to partner B.

## 4. Configuring Root URI and Timeouts with RestTemplateBuilder

A service calling multiple endpoints on the same host can use `rootUri`, timeouts, and a JSON `Accept` header.

```java
import java.time.Duration;

import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class OrderClientConfiguration {

    @Bean
    public RestTemplate orderRestTemplate(RestTemplateBuilder builder) {
        return builder
                .rootUri("https://orders.example.com")
                .setConnectTimeout(Duration.ofSeconds(2))
                .setReadTimeout(Duration.ofSeconds(5))
                .defaultHeader("Accept", MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
```

**Exact scope explanation:**

- `rootUri("https://orders.example.com")` applies to **`String` URL templates starting with `/`**, such as `"/orders/{id}"`. Absolute URIs or overloads accepting `URI` do not automatically receive this root.
- `setConnectTimeout(2s)` limits the phase of establishing a new network connection on a supporting request factory. Existing keep-alive connections may not need the connect phase.
- `setReadTimeout(5s)` is the data read/wait limit according to the semantics of the specific transport; **it should not be interpreted as guaranteeing the entire business operation finishes within 5 seconds**.
- `defaultHeader("Accept", ...)` requests the response representation; the request body's `Content-Type` and `Authorization` header must be set according to actual request policy.

With a synchronous HTTP client, each request typically occupies a thread waiting on I/O. You cannot "fix" cascading stalls merely by increasing the thread pool; you need concurrency limits, proper timeouts, and per-upstream connection pooling.

### 4.1. Timeout Levels Must Be Verified

| Limit | Description | What It Does Not Guarantee |
|---|---|---|
| Connect timeout | Establishing a new network connection | DNS, TLS, waiting for a connection from the pool, response, retries. |
| Read/response timeout | Waiting for data on a connection per transport semantics | End-to-end deadline, especially with multi-chunk streaming or multiple attempts. |
| Connection lease timeout | Waiting to acquire a connection from the pool, if provided by the transport | Not the time waiting for the server to return a response. |
| Business deadline | Total time for calling, parsing body, and retries | Not automatically provided just by calling `setReadTimeout`. |

For example, suppose a business operation must return within **3 seconds**: if one attempt waits 1 second for the pool, 1 second to connect, 2 seconds to receive data, and then retries, total time can exceed 3 seconds even though no individual timeout was breached. Design an overall deadline at the gateway/application layer, reduce per-attempt budgets, and stop retrying when time runs out.

## 5. Moving Configuration to application.yml with @ConfigurationProperties

Hardcoding URLs/timeouts in Java makes tuning across dev/test/prod difficult. Spring Boot provides **externalized configuration** to read values from `application.yml`, environment variables, and other deployment configs.

```yaml
integration:
  partner-orders:
    base-url: https://orders.example.com
    connect-timeout: 2s
    read-timeout: 5s
```

Declare the configuration object:

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.partner-orders")
public record PartnerOrdersProperties(
        URI baseUrl,
        Duration connectTimeout,
        Duration readTimeout
) {}
```

Wire into a Spring bean:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(PartnerOrdersProperties.class)
public class PartnerOrdersConfiguration {

    @Bean
    RestTemplate partnerOrdersRestTemplate(
            RestTemplateBuilder builder,
            PartnerOrdersProperties config) {

        if (!"https".equalsIgnoreCase(config.baseUrl().getScheme())) {
            throw new IllegalArgumentException(
                    "partner-orders base-url must use HTTPS");
        }

        return builder
                .rootUri(config.baseUrl().toString())
                .setConnectTimeout(config.connectTimeout())
                .setReadTimeout(config.readTimeout())
                .build();
    }
}
```

In a real project, add **validation**: non-null base URL, host within an allowlist, positive `Duration`, timeout within allowed bounds, and required parameter names present. Values like `2s` and `5s` are instructional examples, not fixed recommendations for every upstream.

**Note:** Putting an arbitrary property in `application.yml` **does not automatically affect RestTemplate**. Only when the property is bound to config and used when building the bean (or supported via a specific auto-configuration mechanism of the running version) is that value applied.

### 5.1. Separating Shared Configuration from Per-Partner Configuration

Shared configuration should be reserved for genuinely uniform system policies, such as trace header standards or sanitizers. URLs, authentication, timeouts, bulkheads, and proxy policies should usually be separated per upstream.

If partner A is slow while partner B is a time-sensitive payment system, sharing an unisolated pool/timeout can cause starvation and violate partner B's SLO. Separate beans and pools when connection or security characteristics differ; avoid using one `RestTemplate` with a mutable base URL or token swapped back and forth between requests.

## 6. Sending Requests with RestTemplate and Handling Responses

`RestTemplate` provides several invocation methods. Choose based on how much response information you need to retain.

| Method | When to Use |
|---|---|
| `getForObject(...)` | Only need the body converted to a Java object. |
| `getForEntity(...)` | Need the body along with HTTP status and headers. |
| `postForObject(...)` / `postForEntity(...)` | POST with a body and corresponding result type. |
| `exchange(...)` | Need full control over method, headers, request entity, and `ResponseEntity<T>`. |
| `execute(...)` | Need `RequestCallback` and `ResponseExtractor` for low-level/streaming response handling. |
| `delete(...)`, `put(...)` | Quick calls for those methods when minimal customization is needed. |

### 6.1. GET with Per-Call Authorization Header

Example using a bean configured with `rootUri`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

import java.util.List;

@Component
public class PartnerOrderGateway {

    public record OrderDto(String id, String state) {}

    private final RestTemplate restTemplate;

    public PartnerOrderGateway(
            @Qualifier("partnerOrdersRestTemplate") RestTemplate template) {
        this.restTemplate = template;
    }

    public OrderDto findOrder(String id, String accessToken) {
        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(accessToken);

        HttpEntity<Void> entity = new HttpEntity<>(headers);

        ResponseEntity<OrderDto> response = restTemplate.exchange(
                "/orders/{id}",
                HttpMethod.GET,
                entity,
                OrderDto.class,
                id
        );

        return response.getBody();
    }
}
```

Here `"/orders/{id}"` is a relative URI template with a leading `/`, joined with `rootUri` via Spring's template mechanism. Do not concatenate `"/orders/" + id` manually from unencoded input; if `id` comes from user data, validate/encode URI templates and path segment rules appropriately.

Do not set a global Bearer token on a shared `RestTemplate` if the token varies per tenant/user, as credentials could leak across threads. Create headers per request or use an explicit per-partner provider.

### 6.2. POST with JSON Body

Spring-configured `HttpMessageConverter` instances can serialize records/objects to JSON when an appropriate converter is present (typically Jackson in Spring Boot web starter).

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

public record CreateOrder(String sku, int quantity) {}
public record CreatedOrder(String id, String status) {}

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setBearerAuth(accessToken);
headers.set("Idempotency-Key", idempotencyKey);

HttpEntity<CreateOrder> entity = new HttpEntity<>(
        new CreateOrder("SKU-123", 2), headers);

ResponseEntity<CreatedOrder> response = restTemplate.exchange(
        "/orders",
        HttpMethod.POST,
        entity,
        CreatedOrder.class
);

CreatedOrder created = response.getBody();
```

For a POST with side effects, if the network drops after the server has processed it, **you do not know for sure whether the request succeeded**. An `Idempotency-Key` only prevents duplicates when **the server has a contract supporting and enforcing that key**. Do not blindly retry POST simply because of `ResourceAccessException`.

## 7. HTTP Statuses, Transport Errors, and RestTemplate Exceptions

Under default configuration, `RestTemplate` uses an error handler to detect error HTTP statuses. This differs from calling `JDK HttpClient.send()` or Apache transport directly, where HTTP 404/503 is still a response for the caller to inspect.

| Situation | Typical Behavior with Default RestTemplate |
|---|---|
| HTTP 200/201 | Receives `ResponseEntity<T>` or body depending on the API called. |
| HTTP 204 No Content | Body may be `null`; do not force JSON parsing when no data is present. |
| HTTP 400–499 | `HttpClientErrorException` hierarchy; this is an HTTP response, not a socket error. |
| HTTP 500–599 | `HttpServerErrorException` hierarchy; includes error status/headers/body. |
| Connect refused, DNS failure, read timeout, TLS failure | Usually wrapped into `ResourceAccessException` with the I/O cause in the cause chain. |
| JSON body conversion error | May be `RestClientException` or a related converter exception, distinct from status/transport errors. |

How to catch and map the two error groups:

```java
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;

public final class SafePartnerClient {

    private final RestTemplate template;

    public SafePartnerClient(RestTemplate template) {
        this.template = template;
    }

    public String fetchStatus() {
        try {
            return template.getForObject("/status", String.class);
        } catch (RestClientResponseException e) {
            int httpStatus = e.getStatusCode().value();
            throw new PartnerHttpException(httpStatus, e);
        } catch (ResourceAccessException e) {
            throw new PartnerTransportException(e);
        }
    }

    public static final class PartnerHttpException
            extends RuntimeException {
        private final int status;
        PartnerHttpException(int status, Throwable cause) {
            super("Partner returned HTTP " + status, cause);
            this.status = status;
        }
        public int status() { return status; }
    }

    public static final class PartnerTransportException
            extends RuntimeException {
        PartnerTransportException(Throwable cause) {
            super("Cannot complete partner HTTP call", cause);
        }
    }
}
```

The two application exceptions in the example are illustrative only. In production code, you can attach `upstream`, endpoint template, timeout type, and request ID as safe metadata for metrics/traces.

**Do not log `getResponseBodyAsString()` verbatim** or Authorization headers. Error responses may contain personal data and secrets. Preserve `cause` to classify DNS, TLS, and timeout errors, but filter sensitive data before logging.

### 7.1. What If HTTP 404 Is a Valid Business Outcome?

You can catch `HttpClientErrorException.NotFound` in the gateway and return `Optional.empty()`. Or configure a custom `ResponseErrorHandler` if an API has special status semantics. Do not disable error handling across all templates just to handle one endpoint; doing so could cause other calls to silently treat HTTP 500 as success.

`RestTemplateBuilder.errorHandler(...)` lets you supply a handler when creating a template. Clearly define which statuses count as errors, and ensure the response body/stream is still properly consumed and closed.

## 8. Customizing RestTemplateBuilder and Interceptors

There are two customization levels: **per-bean** or **shared across templates built by Boot's builder**.

### 8.1. Per-Partner Customization Using the Builder

```java
import org.springframework.http.HttpHeaders;

@Bean
RestTemplate auditPartnerTemplate(RestTemplateBuilder builder) {
    return builder
            .rootUri("https://audit.example.com")
            .defaultHeader(HttpHeaders.ACCEPT, "application/json")
            .additionalInterceptors((request, body, execution) -> {
                request.getHeaders().set("X-Client-Service",
                        "integration-http-client");
                return execution.execute(request, body);
            })
            .build();
}
```

`additionalInterceptors` appends interceptors to the configuration. Interceptors can add trace/correlation IDs, enforce headers, or record metrics; avoid rewriting the URI to a different host without security controls.

**An interceptor is not a full-body logger.** If it reads `ClientHttpResponse.getBody()` to log, downstream converters may not be able to read the stream again, or resources may be held longer. `BufferingClientHttpRequestFactory` allows re-reading in some cases, but avoid buffering large or sensitive payloads.

### 8.2. Shared Customization Using `RestTemplateCustomizer`

```java
import org.springframework.boot.web.client.RestTemplateCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;

@Configuration(proxyBeanMethods = false)
public class ClientIdentityCustomizerConfiguration {

    @Bean
    RestTemplateCustomizer addClientIdentity() {
        return template -> template.getInterceptors().add(
                (request, body, execution) -> {
                    request.getHeaders().set(
                            HttpHeaders.USER_AGENT, "integration-client/1.0");
                    return execution.execute(request, body);
                }
        );
    }
}
```

When Boot auto-configures `RestTemplateBuilder`, it can apply `RestTemplateCustomizer` beans to templates built through that builder. In the example, `User-Agent` is a system value, not a secret. For access tokens, mTLS, or dedicated proxies, use per-upstream beans/configs rather than a global customizer blind to the destination.

**Customizer order matters.** A customizer that sets the request factory or replaces the interceptor list can alter earlier configuration. If multiple customizers exist, configure explicit ordering and write integration tests verifying the final bean.

### 8.3. Message Converters and Content Negotiation

Spring uses `HttpMessageConverter` to convert bodies to Java objects according to data type and media type. Common configurations:

- `StringHttpMessageConverter` for text.
- `ByteArrayHttpMessageConverter` for binary `byte[]`.
- `MappingJackson2HttpMessageConverter` for JSON when appropriate dependencies are present.
- Form/multipart converters as configured by the framework.

Do not replace the entire converters list just to add one converter and accidentally lose JSON/form support. On `RestTemplateBuilder`, find the appropriate API to **add** converters for your version, or configure intentionally before building. For very large responses, converters reading the body into `String`/`byte[]` can spike heap usage; stream via `execute(...)`/`ResponseExtractor` and enforce byte limits.

## 9. Choosing an HTTP Request Factory: Default or Apache HttpClient 5?

`RestTemplate` relies on `ClientHttpRequestFactory`. Common choices:

| Request Factory | When Needed |
|---|---|
| `SimpleClientHttpRequestFactory` | Basic transport based on traditional JDK networking; limited fine-grained pool management. |
| `JdkClientHttpRequestFactory` | Adapter to `java.net.http.HttpClient` on supported Spring Framework versions. |
| `HttpComponentsClientHttpRequestFactory` | Synchronous adapter to Apache HttpClient 5 Classic, convenient for tuning connection pools, lease timeouts, and proxy/TLS. |

**Do not guess the active factory solely from the classpath.** Spring Boot has detection/selection mechanisms depending on dependencies and versions, and application config can override it. For strict operational requirements, choose explicitly and verify via integration tests.

### 9.1. Example Using Apache HttpClient 5 with Spring Boot

The Maven dependency for Apache transport is `org.apache.httpcomponents.client5:httpclient5`; use the version managed by the Spring Boot BOM. Configuration example:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class ApachePartnerConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient() {
        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(ConnectionConfig.custom()
                        .setConnectTimeout(Timeout.ofSeconds(2))
                        .build())
                .build();

        var requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    RestTemplate pooledPartnerTemplate(
            RestTemplateBuilder builder,
            CloseableHttpClient partnerApacheClient) {
        return builder
                .rootUri("https://partner.example.com")
                .requestFactory(() ->
                        new HttpComponentsClientHttpRequestFactory(
                                partnerApacheClient))
                .build();
    }
}
```

**Lifecycle and limits:**

1. Apache `CloseableHttpClient` and its pool are created **once** and closed when the Spring application context shuts down, not created per request.
2. `setMaxConnTotal` and `setMaxConnPerRoute` prevent one upstream from consuming unbounded connections; measure real load to choose numbers.
3. `connectionRequestTimeout` limits **waiting to lease a connection from the pool**, distinct from connect and response timeouts.
4. `disableAutomaticRetries()` demonstrates dedicating retry policy to a single layer. If you want to use Apache's retry strategy, calculate actual total attempts and ensure no double retries from Spring/Resilience4j.
5. `disableRedirectHandling()` prevents forwarding tokens to unauthorized hosts.
6. The example keeps timeouts on **Apache `ConnectionConfig`/`RequestConfig`**. If you also set timeouts on `RestTemplateBuilder` or the factory, understand how Spring merges/overrides configuration and verify with tests.

If Spring Boot uses customizers that manage observations, **inject Boot's builder** as shown. Passing `new HttpComponentsClientHttpRequestFactory(...)` into a manual `new RestTemplate()` can bypass shared customizations.

### 9.2. When Is Apache Not Needed?

If load is low, only a few simple APIs are called, and a properly configured JDK/Spring factory already meets SLOs, adding another transport dependency isn't strictly necessary. Evaluation criteria should be pool/timeout/proxy control, debuggability, resource footprint, and network fault testing; **do not decide based solely on a single-host localhost GET benchmark**.

## 10. Timeouts, Retries, Cancellation, and Concurrency Limits

`RestTemplate` is blocking. If a partner takes 10 seconds and 100 concurrent requests arrive, the application can hold many threads waiting. Setting a read timeout solves only part of the problem; the system needs layered limits:

```mermaid
flowchart LR
    A[Business deadline] --> B[Concurrency limit]
    B --> C[Retry budget / backoff]
    C --> D[RestTemplate]
    D --> E[Connection pool / lease timeout]
    E --> F[Connect / response timeout]
    F --> G[Upstream]
```

A proper retry policy includes:

- Retry **GET/HEAD** or operations idempotent by actual contract; for POST, retry only when server-side deduplication exists and the body can be safely replayed.
- Retry only allowlisted transient errors: e.g., HTTP 429, 502, 503, 504, or certain connection errors; TLS certificate errors, 403 authorization errors, and malformed request payloads are usually non-retryable.
- Total `maxAttempts` **includes the initial attempt**; backoff with jitter and `Retry-After` if sent by the server; stop when remaining deadline is insufficient.
- Do not retry when work has been cancelled/interrupted. With blocking calls, I/O cancellation capability depends on transport; never promise that `Future.cancel(true)` always halts the socket immediately.
- Limit concurrent calls per upstream/bulkhead; enlarging the pool does not replace protecting server resources.

**Example:** Overall deadline is 3 seconds, and the server returns 503 with `Retry-After: 5`. Do not wait 5 seconds to retry because the deadline is already exceeded. HTTP 503 carries a status and headers; a connection reset falls under `ResourceAccessException` with an I/O cause, so they have different retry conditions and metrics.

`RestTemplate` does not provide automatic business retry policies across all responses under a unified contract. If using Spring Retry or Resilience4j, place it at the gateway boundary, check internal transport retries, and count actual total attempts.

## 11. Streaming Responses and Managing Large Bodies

`getForObject(..., byte[].class)` or `getForObject(..., String.class)` can hold the entire body on the heap. For large files, use `RestTemplate.execute` and `ResponseExtractor` to read in chunks within the response lifecycle.

Example saving to a temporary file:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.http.HttpMethod;

Path tmp = Files.createTempFile("partner-report-", ".part");
try {
    restTemplate.execute(
            "/reports/{id}",
            HttpMethod.GET,
            null,
            response -> {
                // DefaultResponseErrorHandler already handles 4xx/5xx
                // before invoking ResponseExtractor.
                long maxBytes = 20L * 1024 * 1024;
                long total = 0;
                byte[] buffer = new byte[8192];

                try (InputStream in = response.getBody();
                     OutputStream out = Files.newOutputStream(
                             tmp, StandardOpenOption.TRUNCATE_EXISTING)) {

                    int n;
                    while ((n = in.read(buffer)) != -1) {
                        if (n > maxBytes - total) {
                            throw new IOException("Report too large");
                        }
                        out.write(buffer, 0, n);
                        total += n;
                    }
                }
                return null;
            },
            reportId
    );

    Path published = Path.of("downloads", "report.bin");
    Files.createDirectories(published.getParent());
    Files.move(tmp, published); // Apply duplicate-filename handling policy.
} finally {
    Files.deleteIfExists(tmp);
}
```

The variables `restTemplate` and `reportId` are assumed to exist in the application. The example uses a temporary file to avoid publishing an errored download as a complete report; in real systems, enforce safe paths/filenames, disk quota, permissions, overwrite handling, and atomic move if required.

**Key takeaway:** Read the stream **inside `ResponseExtractor`**. Do not grab `response.getBody()` and return the stream outside to read after `RestTemplate.execute` completes, because the response may already be closed. If a timeout occurs while downloading a large body, clean up the temporary file and record the download as incomplete.

## 12. Security and Observability in Spring Boot

### 12.1. Authentication and TLS

- For tokens that vary by user/tenant, create headers **per request**; do not store a static mutable token on a shared `RestTemplate`.
- URLs/base URLs should be controlled by trusted configuration; validate scheme/host allowlists to mitigate SSRF and prevent leaking Authorization to unknown endpoints.
- Enable standard TLS certificate and hostname verification. If mTLS or a custom truststore is required, configure the transport accordingly; **never use trust-all certificates** in production.
- Be cautious with redirects, proxies, and cookies. Any redirect to a new host can alter credential-sending policies.
- When logging, redact Authorization, Cookie, query strings containing secrets, PII, and sensitive bodies.

### 12.2. Observability with Boot

Spring Boot integrates with Micrometer/Observation when appropriate dependencies and configuration are present. The Boot-provided builder is typically the integration point for RestTemplate customizers. However, actual emission of metrics/traces **must be verified** for your installed version and starters.

Minimal signals to track:

| Signal | Operational Value |
|---|---|
| `upstream`, method, route template, status | Break down errors per partner; do not use raw IDs as high-cardinality metric labels. |
| Latency p50/p95/p99 | Detect tail latency spikes, isolating metrics per upstream. |
| `http_error` vs `transport_error` vs `timeout` | Do not lump 503 and connection errors into a single category. |
| Pool leased/available/pending | With Apache client, detect connection waits and resource exhaustion. |
| Retry attempt / reason / deadline remaining | Detect retry storms and requests exceeding budget. |
| Trace ID / correlation ID | Correlate outbound calls with inbound requests, logs, and spans. |

Do not enable wire logging of full sensitive payloads/headers to debug production errors. Collect only necessary metadata and cap log sizes.

## 13. Testing at the Right Layer

Two complementary types of tests exist:

1. **Spring-layer mocking:** `MockRestServiceServer` verifies URI, headers, method, JSON converters, and error mapping of `RestTemplate`. It may replace the real request factory in tests, so it **does not prove that transport/connection pools/Apache timeouts work**.
2. **Real local HTTP:** Use WireMock, MockWebServer, or `com.sun.net.httpserver.HttpServer`, calling through the real request factory to verify TCP, timeouts, slow/broken responses, pool saturation, and TLS/proxy when needed.

Example using `MockRestServiceServer`:

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class PartnerClientTest {

    @Test
    void getOrder_shouldDeserializeJson() {
        RestTemplate template = new RestTemplate();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(template).build();

        server.expect(requestTo("https://partner.example.com/orders/42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"id\":\"42\",\"state\":\"PAID\"}",
                        MediaType.APPLICATION_JSON));

        String body = template.getForObject(
                "https://partner.example.com/orders/42", String.class);

        org.junit.jupiter.api.Assertions.assertTrue(body.contains("PAID"));
        server.verify();
    }
}
```

The test illustrates asserting URL/method and receiving the body. In real code, test the Boot-built bean directly with its converters, interceptors, and error handler—not just a bare `new RestTemplate()` whose config differs from production.

A useful network test matrix:

| Scenario | What to Verify |
|---|---|
| HTTP 200 JSON / 204 empty | Correct parsing, null body handling. |
| HTTP 400/404/429/503 with `Retry-After` | Accurate status mapping, bounded retries within deadline. |
| Slow response headers or very slow chunked reads | Actual connect/read/response timeouts and overall deadline. |
| Server drops connection mid-body | Transport error raised, partial result/file not published. |
| 50–200 concurrent requests to the same route | Pool pending/leased, queue, thread occupancy, p95/p99. |
| One slow upstream while another is healthy | Pool/bulkhead isolation and no starvation. |
| Invalid TLS certificate / proxy error | TLS verification not disabled, no infinite retries. |
| POST processed but response lost | No duplicate transaction sent if idempotency is absent. |
| Shutdown during active calls | Controlled client/pool closure and resource release. |

## 14. When to Use RestTemplate, RestClient, or WebClient?

| Option | Model | When to Consider |
|---|---|---|
| **`RestTemplate`** | Synchronous/blocking | Stable existing systems, simple synchronous adapters, leveraging existing config/tests. |
| **`RestClient`** (Spring Framework 6.1+) | Synchronous/blocking, fluent API | New projects or modules wanting a more readable API while still using request factories and a blocking model. |
| **`WebClient`** (Spring WebFlux) | Reactive/non-blocking depending on connector | Reactive pipelines, streaming, and end-to-end backpressure/cancellation needs. |

`RestTemplate` and `RestClient` can both use `ClientHttpRequestFactory` such as Apache HttpClient 5 Classic. `WebClient` uses **`ClientHttpConnector`**, and does not attach `HttpComponentsClientHttpRequestFactory` directly. Do not treat migrating from `RestTemplate` to `WebClient` as a mere syntax change: concurrency models, errors, backpressure, and testing also change.

For existing systems using `RestTemplate`, there is no need to migrate everything just because a newer API exists; first ensure timeouts, auth, retries, pools, observability, and errors are under control. For new code, `RestClient` is often worth evaluating when a synchronous API is still desired.

## 15. Hands-On Exercise: Configuring Two HTTP Clients from Spring Boot

**Problem statement:** A Spring Boot application calls two partners:

- **Inventory API:** GET JSON, 2-second business deadline, 50 concurrent requests.
- **Reporting API:** downloads files up to 100 MiB, a single request may take 30 seconds, maximum 5 concurrent downloads.

Implement the following:

1. Declare separate `@ConfigurationProperties` for each partner (base URL, timeouts, concurrency limit), bind from `application.yml`, and validate parameters.
2. Use Boot-injected `RestTemplateBuilder` to create two `RestTemplate` beans, name them clearly, and inject via `@Qualifier`.
3. Use `exchange(...)` for GET JSON with a per-request Bearer token, inspect `ResponseEntity`, and handle null bodies.
4. For Inventory, use Apache HttpClient 5 with an appropriate per-route pool; measure connection lease timeout against a local HTTP server.
5. For Reporting, read files via `execute(...)`/`ResponseExtractor`, count bytes, write to a temp file before publishing; clean up temp files on 503, timeout, or disconnect.
6. Add a shared customizer to propagate correlation IDs without logging tokens; observe HTTP statuses, I/O errors, deadlines, and pool saturation.
7. Run 100 GETs alongside 5 slow downloads; measure p95, queued requests, and propose suitable bulkheads/pools. Avoid retrying side-effecting POSTs in tests unless idempotency is implemented.

**Completion criteria:** Upstream-specific beans, timeouts verified via network tests, no leaked tokens/PII, status errors distinguished from network errors, bodies/streams managed safely, and slow downloads do not starve resources serving Inventory.

## 16. Common Pitfalls and Summary

- **Assuming Spring Boot creates a default RestTemplate bean:** Boot typically provides `RestTemplateBuilder`; the application still explicitly defines needed templates.
- **Calling `new RestTemplate()` manually and expecting Boot customizers/observations to apply:** Can bypass configuration in the application context.
- **Treating `setReadTimeout(5s)` as a 5-second business deadline:** Ignores pool wait, multiple reads, and retries.
- **Sharing a mutable token on one RestTemplate across tenants/partners:** Risks credential leakage; use per-request headers.
- **Assuming every HTTP error is an IOException:** 4xx/5xx are typically classified separately by Spring's error handler; transport errors should preserve their cause.
- **Retrying every POST after a timeout:** Can cause duplicate side effects if the server already processed the request.
- **Reading large files into unbounded `byte[]`:** Causes heap pressure; use `execute` streaming and byte limits.
- **Testing only with Spring's mock server:** Does not verify real pools, timeouts, or TLS.
- **Using a Classic request factory for WebClient:** Wrong connector type and processing model.

`RestTemplateBuilder` helps Spring Boot applications **create consistent, configured, and lifecycle-managed `RestTemplate` instances**. HTTP client reliability still depends on how you structure per-upstream beans, request factories, deadlines, retries, authentication, response handling, and real network testing.

**Self-check questions:** When adding a `RestTemplateCustomizer`, which templates actually receive the customization? Why does `rootUri` not apply to every `URI`-typed argument? Why does a request timing out not prove a POST wasn't processed by the server? How do you verify that the Apache pool and connection lease timeout are actually in use?
