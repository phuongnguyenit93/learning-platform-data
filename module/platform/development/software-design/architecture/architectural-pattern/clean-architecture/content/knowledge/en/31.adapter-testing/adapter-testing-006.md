# Testing Adapter Integration Against Timeouts, Error Responses, and Invalid Data

## Objectives

After this lesson, learners can:

- Test an adapter with a real HTTP client and a protocol-level mock server.
- Verify that requests, status codes, headers, and payloads are mapped accurately.
- Distinguish timeouts, transient provider errors, and malformed response payloads.
- Normalize library/provider errors into stable errors understood by the application.
- Identify what integration tests prove and what must be verified against a provider sandbox.

## 1. Why do we need integration tests for adapters?

Unit testing a use case with a fake output port proves that application policies call the port correctly. It does not prove that the adapter:

- constructs URLs, query parameters, and headers accurately;
- applies configured timeouts;
- decodes JSON according to schema;
- handles `429`/`5xx` statuses or invalid bodies;
- translates HTTP client errors into errors meaningful to the application.

An adapter integration test verifies **real adapter code running across the technology boundary**. For an HTTP adapter, you can use `MockWebServer`: the adapter uses a real `java.net.http.HttpClient`, while a local server returns predetermined responses. This tests wire-level request/response behavior without depending on external networks or provider accounts.

## 2. Establish a stable contract on the application side

Suppose the system needs to read exchange rates. The application only knows the port and business data:

~~~java
// application/ExchangeRatePort.java
package example.application;

import java.math.BigDecimal;

public interface ExchangeRatePort {
    RateQuote getRate(String baseCurrency, String quoteCurrency);
}

// application/RateQuote.java
package example.application;

import java.math.BigDecimal;

public record RateQuote(
    String baseCurrency, String quoteCurrency, BigDecimal rate
) {
    public RateQuote {
        if (rate == null || rate.signum() <= 0) {
            throw new IllegalArgumentException("INVALID_RATE");
        }
    }
}
~~~

The application needs to distinguish failures so it can decide whether to retry, notify users, or halt processing. These errors belong to the application contract, not to `HttpClient` or SDK exceptions:

~~~java
// application/RateProviderErrors.java
package example.application;

public final class RateProviderErrors {
    private RateProviderErrors() {}

    public static class Timeout extends RuntimeException {
        public Timeout(Throwable cause) { super("RATE_PROVIDER_TIMEOUT", cause); }
    }
    public static class Unavailable extends RuntimeException {
        public Unavailable(Throwable cause) {
            super("RATE_PROVIDER_UNAVAILABLE", cause);
        }
    }
    public static class RateLimited extends RuntimeException {
        private final String retryAfter;
        public RateLimited(String retryAfter) {
            super("RATE_PROVIDER_RATE_LIMITED");
            this.retryAfter = retryAfter;
        }
        public String retryAfter() { return retryAfter; }
    }
    public static class Interrupted extends RuntimeException {
        public Interrupted(Throwable cause) {
            super("RATE_PROVIDER_CALL_INTERRUPTED", cause);
        }
    }
    public static class QuoteNotFound extends RuntimeException {
        public QuoteNotFound() { super("RATE_QUOTE_NOT_FOUND"); }
    }
    public static class InvalidResponse extends RuntimeException {
        public InvalidResponse(Throwable cause) {
            super("INVALID_RATE_PROVIDER_RESPONSE", cause);
        }
        public InvalidResponse() { super("INVALID_RATE_PROVIDER_RESPONSE"); }
    }
}
~~~

Failures have different causes: a timeout may have an unknown outcome; `429` requires respecting quota/`Retry-After`; `5xx` is usually transient; malformed payloads should not be retried infinitely. Do not collapse all of them into a single generic `RuntimeException`. The adapter preserves the raw `Retry-After` value (which may be seconds or an HTTP-date); the retry policy in the application/decorator is responsible for parsing and applying deadlines, while the adapter itself does not retry.

## 3. HTTP adapter translates protocols and validates data

Assume the provider exposes `GET /v1/rates?base=USD&quote=VND`, returning JSON with `base`, `quote`, and `rate`. The adapter needs to:

1. Bound connection wait time and response wait time.
2. Classify the status code before parsing the body.
3. Verify the payload matches the requested currency pair.
4. Reject null, zero, or negative exchange rates.
5. Never include provider error bodies or secrets in messages returned to callers.

~~~java
// adapter/http/HttpExchangeRateAdapter.java
package example.adapter.http;

import example.application.ExchangeRatePort;
import example.application.RateQuote;
import example.application.RateProviderErrors.*;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.Locale;

public final class HttpExchangeRateAdapter implements ExchangeRatePort {
    private final HttpClient client;
    private final ObjectMapper json;
    private final URI baseUri;
    private final Duration requestTimeout;

    public HttpExchangeRateAdapter(
        HttpClient client, ObjectMapper json,
        URI baseUri, Duration requestTimeout
    ) {
        this.client = java.util.Objects.requireNonNull(client);
        this.json = java.util.Objects.requireNonNull(json);
        this.baseUri = java.util.Objects.requireNonNull(baseUri);
        this.requestTimeout = java.util.Objects.requireNonNull(requestTimeout);
    }

    @Override
    public RateQuote getRate(String base, String quote) {
        String from = normalizeCurrency(base);
        String to = normalizeCurrency(quote);
        URI uri = baseUri.resolve(
            "/v1/rates?base=" + from + "&quote=" + to
        );
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(requestTimeout)
            .header("Accept", "application/json")
            .GET()
            .build();

        final HttpResponse<String> response;
        try {
            response = client.send(
                request, HttpResponse.BodyHandlers.ofString()
            );
        } catch (HttpTimeoutException ex) {
            throw new Timeout(ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new Interrupted(ex);
        } catch (IOException ex) {
            throw new Unavailable(ex);
        }

        int status = response.statusCode();
        if (status == 404) throw new QuoteNotFound();
        if (status == 429) {
            throw new RateLimited(
                response.headers().firstValue("Retry-After").orElse(null)
            );
        }
        if (status >= 500) {
            throw new Unavailable(
                new IllegalStateException("PROVIDER_HTTP_" + status)
            );
        }
        if (status != 200) {
            throw new InvalidResponse(
                new IllegalStateException("UNEXPECTED_HTTP_STATUS_" + status)
            );
        }

        String contentType = response.headers()
            .firstValue("Content-Type").orElse("");
        if (!contentType.toLowerCase(Locale.ROOT)
                .startsWith("application/json")) {
            throw new InvalidResponse();
        }

        try {
            ProviderRate body = json.readValue(
                response.body(), ProviderRate.class
            );
            if (body == null || body.base() == null || body.quote() == null
                || !from.equals(body.base().toUpperCase(Locale.ROOT))
                || !to.equals(body.quote().toUpperCase(Locale.ROOT))
                || body.rate() == null || body.rate().signum() <= 0) {
                throw new InvalidResponse();
            }
            return new RateQuote(from, to, body.rate());
        } catch (JsonProcessingException ex) {
            throw new InvalidResponse(ex);
        }
    }

    private static String normalizeCurrency(String value) {
        if (value == null || !value.matches("[A-Za-z]{3}")) {
            throw new IllegalArgumentException("INVALID_CURRENCY");
        }
        return value.toUpperCase(Locale.ROOT);
    }

    public record ProviderRate(
        String base, String quote, java.math.BigDecimal rate
    ) {}
}
~~~

This is a synchronous example using the JDK `HttpClient` and Jackson, compatible with Java 17. `baseUri` must be a URI configured from the composition root; never accept arbitrary URLs from user requests. The example uses `BodyHandlers.ofString()` for readability and does not cap response byte size; a production adapter needs a size-bounded `BodySubscriber` before buffering the full body. You also need to configure TLS/proxy/credentials and redact sensitive data from logs.

## 4. Integration tests with MockWebServer

`MockWebServer` runs a real local HTTP server. Tests send requests via `HttpClient`, receive responses over a socket, and verify the requests that reached the server. The example uses JUnit 5, Jackson, and OkHttp MockWebServer 4.x.

Example Gradle test dependencies (choose a version compatible with your project's OkHttp):

~~~groovy
testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
testImplementation("org.junit.jupiter:junit-jupiter")
~~~

~~~java
// adapter/http/HttpExchangeRateAdapterIT.java
// Test dependency: com.squareup.okhttp3:mockwebserver (same version as OkHttp).
package example.adapter.http;

import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.*;
import java.io.IOException;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.*;

class HttpExchangeRateAdapterIT {
    private MockWebServer server;
    private HttpExchangeRateAdapter adapter;

    @BeforeEach
    void setUp() throws IOException {
        server = new MockWebServer();
        server.start();
        var client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();
        adapter = new HttpExchangeRateAdapter(
            client, new ObjectMapper(), server.url("/").uri(),
            Duration.ofMillis(300)
        );
    }

    @AfterEach
    void tearDown() throws IOException {
        server.shutdown();
    }

    @Test
    void mapsSuccessfulResponseAndSendsExpectedRequest() throws Exception {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"base":"USD","quote":"VND","rate":25400.50}
                """));

        var result = adapter.getRate("usd", "vnd");

        assertEquals("USD", result.baseCurrency());
        assertEquals("VND", result.quoteCurrency());
        assertEquals(0, result.rate().compareTo(
            new java.math.BigDecimal("25400.50")));
        var request = server.takeRequest(1, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals(
            "/v1/rates?base=USD&quote=VND", request.getPath()
        );
        assertEquals("application/json", request.getHeader("Accept"));
    }

    @Test
    void mapsProviderServerErrorToUnavailable() {
        server.enqueue(new MockResponse().setResponseCode(503));

        assertThrows(
            example.application.RateProviderErrors.Unavailable.class,
            () -> adapter.getRate("USD", "VND")
        );
    }

    @Test
    void mapsRateLimitWithoutRetryingInsideAdapter() {
        server.enqueue(new MockResponse()
            .setResponseCode(429)
            .addHeader("Retry-After", "2"));

        var error = assertThrows(
            example.application.RateProviderErrors.RateLimited.class,
            () -> adapter.getRate("USD", "VND")
        );
        assertEquals("2", error.retryAfter());
        assertEquals(1, server.getRequestCount());
    }

    @Test
    void rejectsMalformedOrMismatchedPayload() {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{not-json"));

        assertThrows(
            example.application.RateProviderErrors.InvalidResponse.class,
            () -> adapter.getRate("USD", "VND")
        );

        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("null"));
        assertThrows(
            example.application.RateProviderErrors.InvalidResponse.class,
            () -> adapter.getRate("USD", "VND")
        );

        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "text/plain")
            .setBody("{\"base\":\"USD\",\"quote\":\"VND\",\"rate\":25400}"));
        assertThrows(
            example.application.RateProviderErrors.InvalidResponse.class,
            () -> adapter.getRate("USD", "VND")
        );

        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"base":"EUR","quote":"VND","rate":25400}
                """));
        assertThrows(
            example.application.RateProviderErrors.InvalidResponse.class,
            () -> adapter.getRate("USD", "VND")
        );

        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"base":"USD","quote":"VND","rate":0}
                """));
        assertThrows(
            example.application.RateProviderErrors.InvalidResponse.class,
            () -> adapter.getRate("USD", "VND")
        );
    }

    @Test
    void timesOutWhenProviderDelaysResponseBody() {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBodyDelay(1, TimeUnit.SECONDS)
            .setBody("""
                {"base":"USD","quote":"VND","rate":25400}
                """));

        assertThrows(
            example.application.RateProviderErrors.Timeout.class,
            () -> adapter.getRate("USD", "VND")
        );
    }
}
~~~

These tests verify HTTP mapping, statuses, timeouts, and payload parsing with a real client. Timeout tests may need tuning of request timeout and delay for CI stability; the goal is a delay clearly longer than the deadline, without setting the two values too close together.

## 5. Testing invalid data and intentional provider errors

Beyond syntactically invalid JSON, test data that is syntactically valid yet semantically invalid:

| Response | Expectation |
| --- | --- |
| `rate` is zero or negative | `InvalidResponse` |
| `base` or `quote` does not match request | `InvalidResponse` |
| Missing required field | `InvalidResponse` |
| `404` quote not found | `QuoteNotFound` |
| `429` quota exceeded | `RateLimited` |
| `5xx` | `Unavailable` |
| Body exceeds size limit | Production adapter uses a bounded `BodySubscriber`; the `ofString` example above does not implement this case |

Do not retry malformed data infinitely: the provider may have deployed a new schema or broken the contract. Log with correlation IDs and safe metadata; never log API keys, full sensitive payloads, or arbitrary response bodies.

## 6. Boundaries of integration tests

`MockWebServer` proves the adapter sends and receives properly according to the contract simulated by the test. It does not prove:

- that the real provider is currently operational;
- that production API keys/permissions are valid;
- that quotas, rate limits, or schemas in the provider environment have not changed;
- that production TLS, DNS, proxies, and firewalls are configured properly.

Therefore, maintain two layers of evidence:

1. **Adapter integration tests in CI:** fast, deterministic, running against a mock server and boundary responses.
2. **Contract/sandbox smoke tests:** run in a controlled way against the provider's sandbox environment to verify real credentials, endpoints, schemas, and semantics. Never trigger real financial charges in automated tests.

## 7. Review checklist

- [ ] Adapter uses a real HTTP client in integration tests.
- [ ] URL, method, query, headers, and body are verified.
- [ ] Connect timeout and request/response timeout are configured separately and tested.
- [ ] `4xx`, `429`, and `5xx` statuses are classified according to semantics.
- [ ] Malformed JSON, missing fields, mismatched currencies, and out-of-range values are all rejected.
- [ ] Library exceptions are translated into stable application errors.
- [ ] No automatic retries inside the adapter if retry policy belongs to another use case/decorator.
- [ ] Response bodies, credentials, and sensitive data are not exposed in logs or errors.
- [ ] Sandbox tests exist for semantics that only the real provider can confirm.

## Key takeaway

**Adapter integration tests must cross the real technology boundary and verify both success and failure paths.** For HTTP adapters, use a real client with a mock server to test requests, timeouts, statuses, and response payloads; normalize provider errors into a contract the application understands.

Mock servers keep tests deterministic, but they do not replace sandbox/contract tests. Separating the two layers catches mapping bugs in CI and detects provider changes before they impact users.
