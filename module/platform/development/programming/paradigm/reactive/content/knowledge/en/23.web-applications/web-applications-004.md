# WebClient: Sending Requests, Reading Responses, and Handling Errors

In a Spring WebFlux application, calling external HTTP services is often part of a reactive pipeline. A single request may need to read data from multiple services, combine results, apply timeouts, retry on transient failures, and return data to the client. If an HTTP call blocks the thread handling the request, the scalability of the reactive application decreases.

WebClient is Spring WebFlux's reactive HTTP client. It is built on an asynchronous connector and returns Mono or Flux, so it composes directly with Reactor operators. You can express how to send requests, decode responses, map error statuses, bound execution time, and cancel work within the same pipeline.

This lesson focuses on the lifecycle of an HTTP exchange: configuring the client, building requests, sending bodies, reading responses, handling status codes and transport errors, and testing behavior with StepVerifier. The examples use Spring Framework 6 / Spring Boot 3 and modern Java.

## 1. Where Does WebClient Fit in a Reactive Pipeline?

A WebClient call does not return data immediately when the expression is constructed. It returns a publisher describing the result that will be received upon subscription. For example:

    Mono<Product> product =
        webClient.get()
            .uri("/products/{id}", productId)
            .retrieve()
            .bodyToMono(Product.class);

The expression above describes a GET request and how to decode the body into a Product. Only when the pipeline is subscribed to does WebClient perform the HTTP exchange using the configured connector.

WebClient is suitable when:

- The application needs to make HTTP calls from a reactive pipeline.
- Multiple network calls need to be composed using zip, flatMap, or other operators.
- Timeouts, retries, cancellation, and errors should be managed in the same chain.
- Streaming data needs to be read without buffering the entire response in memory.
- Configuration, filters, and connection resources should be shared across multiple requests.

WebClient does not turn a blocking API into a non-blocking one by itself. Non-blocking behavior depends on the connector and how the library is used. Avoid calling block() on an event loop or inside reactive controllers; doing so negates the benefits of an asynchronous pipeline.

## 2. Dependencies and Creating a WebClient

In a Spring Boot WebFlux application, the starter typically brings WebClient and Reactor onto the classpath:

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>

If the application only needs the HTTP client without Spring Boot auto-configuration, you can declare spring-webflux along with the appropriate connector dependencies. Let Spring Boot dependency management or a BOM manage compatible versions between Spring Framework and Reactor.

Creating a simple client:

    WebClient client = WebClient.create("https://catalog.example");

Or using a builder:

    WebClient client = WebClient.builder()
        .baseUrl("https://catalog.example")
        .defaultHeader(
            HttpHeaders.ACCEPT,
            MediaType.APPLICATION_JSON_VALUE
        )
        .build();

The builder is suitable when configuring default headers, filters, codecs, or a connector. In a Spring application, it is common to declare a shared bean:

    @Configuration
    class HttpClientConfiguration {

        @Bean
        WebClient catalogWebClient(WebClient.Builder builder) {
            return builder
                .baseUrl("https://catalog.example")
                .defaultHeader(
                    HttpHeaders.ACCEPT,
                    MediaType.APPLICATION_JSON_VALUE
                )
                .build();
        }
    }

Spring Boot can provide a pre-configured WebClient.Builder. Creating the client bean from the builder preserves the application's customizers and shared settings. There is no need to create a new WebClient per request; WebClient is immutable once built and can be reused.

## 3. Configuring Base URL, Headers, and URI

baseUrl sets the root for relative URIs. Each request can add paths and variables:

    Mono<Product> findProduct(String productId) {
        return catalogWebClient.get()
            .uri("/products/{id}", productId)
            .retrieve()
            .bodyToMono(Product.class);
    }

For query parameters, use uriBuilder to encode values properly:

    Flux<Product> search(String keyword, int page) {
        return catalogWebClient.get()
            .uri(builder -> builder
                .path("/products")
                .queryParam("q", keyword)
                .queryParam("page", page)
                .build())
            .retrieve()
            .bodyToFlux(Product.class);
    }

Avoid manually concatenating URI strings from user input. URI builder encodes special characters and cleanly separates paths from query parameters.

Headers can be set at the client level or per request:

    Mono<Product> findPrivateProduct(
        String productId,
        String accessToken
    ) {
        return catalogWebClient.get()
            .uri("/products/{id}", productId)
            .headers(headers ->
                headers.setBearerAuth(accessToken)
            )
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(Product.class);
    }

Do not put user tokens or sensitive data into the default headers of a shared WebClient if each request carries a different identity. Pass authentication credentials per request or through an explicitly configured security context mechanism.

## 4. Sending Requests with a Body

For POST or PUT, bodyValue accepts an object for the codec to serialize into a body, typically JSON when Jackson is present:

    record CreateProductRequest(
        String name,
        long priceCents
    ) {}

    record Product(
        String id,
        String name,
        long priceCents
    ) {}

    Mono<Product> createProduct(CreateProductRequest command) {
        return catalogWebClient.post()
            .uri("/products")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(command)
            .retrieve()
            .bodyToMono(Product.class);
    }

If the body is a publisher, use body to send data as a stream:

    Flux<UploadReceipt> uploadEvents(
        Flux<UploadChunk> chunks
    ) {
        return catalogWebClient.post()
            .uri("/uploads/stream")
            .contentType(MediaType.APPLICATION_NDJSON)
            .body(chunks, UploadChunk.class)
            .retrieve()
            .bodyToFlux(UploadReceipt.class);
    }

The body format must match the server's contract. application/json usually represents a single document; application/x-ndjson represents newline-delimited JSON documents. Do not pick a media type merely because the input source is a Flux.

When sending a large publisher, the connector and codec can transmit data as a stream. Confirm that the server supports streaming and the corresponding format; if the server expects a complete JSON array, sending NDJSON will be incompatible.

## 5. Reading Responses with retrieve

retrieve() is a concise way to obtain the body when default status handling suffices. Use bodyToMono for responses with at most one body object:

    Mono<Product> product =
        catalogWebClient.get()
            .uri("/products/{id}", productId)
            .retrieve()
            .bodyToMono(Product.class);

Use bodyToFlux when the response is a sequence of elements:

    Flux<Product> products =
        catalogWebClient.get()
            .uri("/products")
            .retrieve()
            .bodyToFlux(Product.class);

If the endpoint returns no body, you can receive a Mono<Void>:

    Mono<Void> deleteProduct(String id) {
        return catalogWebClient.delete()
            .uri("/products/{id}", id)
            .retrieve()
            .bodyToMono(Void.class);
    }

Or use toBodilessEntity() when you need to verify status and headers without decoding a body:

    Mono<ResponseEntity<Void>> deleteProduct(String id) {
        return catalogWebClient.delete()
            .uri("/products/{id}", id)
            .retrieve()
            .toBodilessEntity();
    }

If you need status, headers, and the decoded body, use toEntity:

    Mono<ResponseEntity<Product>> createProduct(
        CreateProductRequest command
    ) {
        return catalogWebClient.post()
            .uri("/products")
            .bodyValue(command)
            .retrieve()
            .toEntity(Product.class);
    }

By default, retrieve() converts responses with 4xx or 5xx statuses into WebClientResponseException. Success statuses proceed to body decoding. You can customize status behavior using onStatus.

## 6. Mapping Error Statuses with onStatus

An API often returns a structured error body. You can read that body and translate it into a domain exception:

    record ApiError(
        String code,
        String message
    ) {}

    final class CatalogApiException extends RuntimeException {
        private final HttpStatusCode status;
        private final String errorCode;

        CatalogApiException(
            HttpStatusCode status,
            String errorCode,
            String message
        ) {
            super(message);
            this.status = status;
            this.errorCode = errorCode;
        }

        HttpStatusCode status() {
            return status;
        }

        String errorCode() {
            return errorCode;
        }
    }

    Mono<Product> findProduct(String id) {
        return catalogWebClient.get()
            .uri("/products/{id}", id)
            .retrieve()
            .onStatus(
                HttpStatusCode::is4xxClientError,
                response -> response.bodyToMono(ApiError.class)
                    .defaultIfEmpty(
                        new ApiError(
                            "UNKNOWN_CLIENT_ERROR",
                            "Invalid request"
                        )
                    )
                    .map(error -> new CatalogApiException(
                        response.statusCode(),
                        error.code(),
                        error.message()
                    ))
            )
            .onStatus(
                HttpStatusCode::is5xxServerError,
                response -> response.bodyToMono(ApiError.class)
                    .defaultIfEmpty(
                        new ApiError(
                            "CATALOG_UNAVAILABLE",
                            "Catalog service is encountering an error"
                        )
                    )
                    .map(error -> new CatalogApiException(
                        response.statusCode(),
                        error.code(),
                        error.message()
                    ))
            )
            .bodyToMono(Product.class);
    }

The onStatus handler must return a Mono emitting a Throwable. When the handler emits an exception, the pipeline terminates with onError. In the example, the error body is read and converted into CatalogApiException so the business layer does not depend directly on the external service's raw error schema.

If you want to keep the default exception, omit onStatus. If the handler returns Mono.empty(), that status is treated as not triggering custom error handling and the response proceeds to body decoding. This does not automatically turn the response into empty; only do so when that is genuinely the intended semantics.

A response body is a one-shot stream. Once the body has been read inside onStatus, the same body cannot be decoded a second time as though it had not been consumed.

## 7. Using exchangeToMono for Detailed Response Control

retrieve() fits common status-handling flows. When handling depends heavily on status, headers, or body, use exchangeToMono:

    Mono<Product> findProductOrEmpty(String id) {
        return catalogWebClient.get()
            .uri("/products/{id}", id)
            .exchangeToMono(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(Product.class);
                }

                if (response.statusCode().value() == 404) {
                    return response.releaseBody()
                        .then(Mono.empty());
                }

                return response.createException()
                    .flatMap(error -> Mono.error(error));
            });
    }

In this example:

- 2xx decodes the body into Product.
- 404 releases the body and returns an empty Mono.
- Other statuses are converted into WebClientResponseException.

exchangeToMono hands the callback control over how ClientResponse is processed. Always consume the body or explicitly release it in the corresponding branch. After the publisher returned by the callback completes, WebClient releases any unconsumed body according to the exchange lifecycle; do not retain ClientResponse to read the body at an arbitrary later time.

If the result consists of multiple elements, use exchangeToFlux. Choose the API according to body cardinality and ensure every branch handles response resources properly.

## 8. Distinguishing HTTP Errors from Transport Errors

A WebClient call can fail at several layers:

| Error Category | Example | Common Observation |
|---|---|---|
| HTTP status | Server returns 404, 429, or 503 | WebClientResponseException or exception created by onStatus |
| Connection | DNS failure, connection refused, TLS handshake failure | Exception from connector |
| Timeout | No response received within deadline | TimeoutException from operator or connector timeout |
| Decoding | JSON does not match DTO or malformed body | Codec/decoding exception |
| Cancellation | Downstream cancels or disposes | Cancellation, not a typical business error |
| Application error | Mapper or callback throws an exception | onError from the pipeline |

Do not lump everything together as "the service returned an error." For instance, 404 may be a valid business outcome, 503 may be retryable, while decoding failures usually indicate a data contract or schema mismatch to fix. Proper classification helps select safe retry and fallback policies.

## 9. Error Handling at the Business Layer

Once WebClient turns a failure into onError, Reactor operators can handle it:

onErrorMap translates the exception type while still ending with an error:

    Mono<Product> product =
        findProduct(id)
            .onErrorMap(
                WebClientResponseException.class,
                error -> new CatalogUnavailableException(
                    "Unable to reach catalog",
                    error
                )
            );

onErrorResume switches to a fallback publisher:

    Mono<Product> product =
        findProduct(id)
            .onErrorResume(
                CatalogUnavailableException.class,
                error -> productCache.find(id)
            );

doOnError observes the error for logging or metrics without recovering:

    Mono<Product> product =
        findProduct(id)
            .doOnError(error ->
                metrics.incrementCatalogFailures()
            );

Do not convert every error to Mono.empty() just to avoid an error response. Doing so can cause callers to confuse "does not exist" with "service unavailable." If an endpoint specifies 404 as no data, map 404 specifically via exchangeToMono or a specific domain exception.

## 10. Timeouts and Retries

Timeout sets a deadline on a publisher:

    Mono<Product> product =
        findProduct(id)
            .timeout(Duration.ofSeconds(2));

When no expected signal arrives before the deadline, timeout emits a timeout error and cancels the upstream subscription. Whether the connector closes the underlying request or connection depends on the implementation. A Reactor-level timeout does not guarantee the remote server has stopped processing the request.

Retries should apply only to errors that are likely transient:

    Mono<Product> product =
        findProduct(id)
            .retryWhen(
                Retry.backoff(3, Duration.ofMillis(200))
                    .filter(error ->
                        error instanceof WebClientResponseException response
                            && response.getStatusCode()
                                .is5xxServerError()
                    )
            );

The example retries only HTTP 5xx errors, up to three times with backoff. In production, also consider:

- 429 and Retry-After if the API enforces rate limits.
- An overall request deadline so retries do not extend indefinitely.
- Jitter so multiple clients do not retry at the exact same moment.
- A circuit breaker or bulkhead if the system needs protection against prolonged downstream failures.
- Idempotency of the operation before retrying POSTs, payments, or other side effects.

Retry creates a new subscription to the source. If a request was already processed by the server but the response was lost, resending may duplicate side effects. Only retry operations that are safe to repeat or have server-supported idempotency keys.

## 11. Reading Streaming Responses and Controlling Memory

bodyToFlux allows processing element by element when the response is a stream:

    Flux<ServerSentEvent<PriceUpdate>> prices =
        webClient.get()
            .uri("/prices/stream")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .retrieve()
            .bodyToFlux(
                new ParameterizedTypeReference<
                    ServerSentEvent<PriceUpdate>
                >() {}
            );

Do not call collectList() on an unbounded stream. That operation waits for the source to complete and keeps every element in memory. For continuous streams, process element by element, bound buffers, and define a strategy for slow downstream consumers.

Reactive Streams provides backpressure at the publisher/subscriber boundary. However, an external HTTP server may not support pausing emission according to the application's demand. Connectors, codecs, and protocols may buffer some amount of data; configure and test under realistic load.

If only the latest state is needed, onBackpressureLatest can be applied at an appropriate boundary. If every element matters, do not drop arbitrarily; use bounded buffers, durable storage, or a broker capable of retaining data.

## 12. Codec Configuration and Body Limits

WebClient uses codecs to convert bodies. When an application processes large payloads, consider the codec's in-memory limit:

    WebClient client = WebClient.builder()
        .baseUrl("https://catalog.example")
        .codecs(configurer ->
            configurer.defaultCodecs()
                .maxInMemorySize(2 * 1024 * 1024)
        )
        .build();

The setting above puts a 2 MiB limit on data buffered in memory by codecs where applicable. Increasing the limit is not a substitute for streaming; very large payloads should be read as a stream or processed in chunks.

When encountering DataBufferLimitException, check whether the response is being buffered entirely in memory, which codec is reading the body, and whether the server can offer pagination or streaming. Do not raise the limit unboundedly to mask an uncontrolled response.

## 13. Filters for Logging, Authentication, and Correlation

ExchangeFilterFunction lets you intercept requests/responses at the client level. Filters can attach common headers, record metrics, or propagate correlation IDs:

    ExchangeFilterFunction correlationFilter =
        (request, next) ->
            Mono.deferContextual(context -> {
                ClientRequest outgoing =
                    ClientRequest.from(request)
                        .headers(headers -> {
                            if (context.hasKey("correlationId")) {
                                headers.set(
                                    "X-Correlation-ID",
                                    context.get("correlationId")
                                );
                            }
                        })
                        .build();

                return next.exchange(outgoing);
            });

    WebClient client = WebClient.builder()
        .baseUrl("https://catalog.example")
        .filter(correlationFilter)
        .build();

Attaching Context to a request:

    Mono<Product> product =
        client.get()
            .uri("/products/{id}", id)
            .retrieve()
            .bodyToMono(Product.class)
            .contextWrite(context ->
                context.put("correlationId", "req-42")
            );

Filters run inside the request's reactive chain and can read the Reactor Context. Do not assume ThreadLocal or MDC is automatically present on every connector thread. If context propagation is needed, configure it according to the guidelines for your Spring/Reactor version.

Request/response logging should avoid recording tokens, cookies, personal data, or full sensitive bodies. In production, prefer logging method, URI with sensitive query params stripped, status, duration, trace ID, and payload size.

## 14. Testing WebClient with MockWebServer and StepVerifier

Testing an HTTP adapter should verify both the returned data and the actual request sent. OkHttp MockWebServer can serve as a mock server. Example test dependency:

    <dependency>
        <groupId>com.squareup.okhttp3</groupId>
        <artifactId>mockwebserver</artifactId>
        <version>4.12.0</version>
        <scope>test</scope>
    </dependency>

Example GET test:

    @Test
    void readsProductFromHttpResponse() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader(
                "Content-Type",
                "application/json"
            )
            .setBody("""
                {
                  "id": "p-7",
                  "name": "Keyboard",
                  "priceCents": 4500
                }
                """));
        server.start();

        try {
            WebClient client = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

            Mono<Product> result = client.get()
                .uri("/products/{id}", "p-7")
                .retrieve()
                .bodyToMono(Product.class);

            StepVerifier.create(result)
                .expectNextMatches(product ->
                    product.id().equals("p-7")
                        && product.name().equals("Keyboard")
                        && product.priceCents() == 4500
                )
                .verifyComplete();

            RecordedRequest request = server.takeRequest();
            assertEquals("GET", request.getMethod());
            assertEquals("/products/p-7", request.getPath());
        } finally {
            server.shutdown();
        }
    }

The snippet assumes Product is a record with the three JSON fields, along with JUnit, MockWebServer, and Reactor Test imports. MockWebServer verifies the request at the HTTP boundary; StepVerifier verifies the publisher's signals.

Testing error statuses should also verify the exception type or domain exception:

    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .addHeader("Content-Type", "text/plain")
        .setBody("maintenance"));

    Mono<Product> result = client.get()
        .uri("/products/p-7")
        .retrieve()
        .bodyToMono(Product.class);

    StepVerifier.create(result)
        .expectError(WebClientResponseException.class)
        .verify();

Additionally, write tests for 404, 429, 5xx, empty bodies, malformed JSON, timeouts, retries, and cancellation. Use controllable publishers or a delayed mock server to test timing; avoid relying on real network services in unit tests.

## 15. Common Pitfalls When Using WebClient

Calling block inside a WebFlux flow. block() waits synchronously and can block the event loop. Return Mono or Flux for the framework to coordinate.

Using bodyToMono for multi-element responses. If the endpoint returns a stream, use bodyToFlux; if collecting a list, confirm the source is finite and bounded in size.

Reading the response body twice. The body is a one-shot stream. If onStatus already read the error body, it cannot be decoded again later.

Handling only statuses while ignoring connection errors. DNS, TLS, connection reset, timeouts, and decoding failures are not HTTP statuses. Classify them separately.

Retrying every exception. Retrying validation errors, 404s, or programming bugs does not help and can amplify load. Only retry transient errors and operations safe to repeat.

Assuming timeout stops the server. Timeout cancels the subscription on the client; the remote server may still continue side effects.

Concatenating URIs from untrusted input. Use the URI builder to encode paths and query parameters properly.

Creating a new WebClient for every request. Use a configured, reusable client to share connection resources, filters, and codec configuration.

Logging entire bodies. That can expose tokens, personal data, and sensitive business information.

Raising maxInMemorySize unboundedly. Determine valid payload sizes, use streaming or pagination, and enforce finite limits.

## 16. Checklist for Designing a Reactive HTTP Client

Before taking a WebClient call into production, verify:

1. Are the base URL, method, path, and query parameters constructed using the URI builder?
2. Are headers and credentials scoped appropriately per request?
3. Does the request body use a media type and codec compatible with the server?
4. Is the response a single object, an empty body, or a multi-element stream?
5. Are 4xx/5xx statuses kept as-is or mapped to domain exceptions?
6. How are connection, timeout, and decoding errors classified?
7. Does the timeout fit the overall request deadline?
8. Are retries bounded, filtered by error type, and safe with respect to side effects?
9. Are response bodies and DataBuffers consumed/released properly?
10. Do large payloads use streaming or appropriate memory limits?
11. Do filters avoid logging sensitive data and propagate correlation IDs properly?
12. Do tests verify the actual requests, responses, errors, timeouts, and cancellation?

WebClient makes it possible to send HTTP requests and process responses within Reactor's publisher model. retrieve() handles common statuses cleanly, onStatus maps errors according to the service contract, and exchangeToMono fits cases needing fine-grained response decisions. Combined properly with timeouts, selective retries, backpressure, codec settings, and StepVerifier testing, HTTP calls can participate in reactive pipelines while keeping errors, lifecycles, and resource limits clear.
