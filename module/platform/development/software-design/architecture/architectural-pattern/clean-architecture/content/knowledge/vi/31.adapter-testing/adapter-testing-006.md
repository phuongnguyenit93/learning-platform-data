# Kiểm thử integration adapter trước timeout, phản hồi lỗi và dữ liệu không hợp lệ

## Mục tiêu

Sau bài học, người học có thể:

- Kiểm tra adapter với HTTP client thật và server giả lập ở mức giao thức.
- Xác minh request, status code, header và payload được ánh xạ đúng.
- Phân biệt timeout, lỗi tạm thời từ provider và dữ liệu phản hồi sai định dạng.
- Chuẩn hóa lỗi thư viện/provider thành lỗi ổn định mà application hiểu.
- Xác định điều integration test chứng minh được và điều cần kiểm tra với sandbox của nhà cung cấp.

## 1. Vì sao cần integration test cho adapter?

Unit test use case với fake output port chứng minh chính sách ứng dụng gọi port đúng. Nó không chứng minh adapter:

- tạo URL, query parameter và header đúng;
- gửi timeout theo cấu hình;
- giải mã JSON đúng schema;
- xử lý status 429/5xx hoặc body sai;
- chuyển lỗi HTTP client thành lỗi có nghĩa đối với application.

Integration test adapter kiểm tra **mã adapter chạy thật qua ranh giới công nghệ**. Với HTTP adapter, có thể dùng MockWebServer: adapter dùng `java.net.http.HttpClient` thật, còn server local trả response đã định trước. Cách này kiểm tra request/response trên wire mà không phụ thuộc mạng hoặc tài khoản provider.

## 2. Đặt contract ổn định ở phía application

Ví dụ hệ thống cần đọc tỷ giá. Application chỉ biết port và dữ liệu nghiệp vụ:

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

Application cần phân biệt lỗi để quyết định retry, báo người dùng hoặc dừng xử lý. Các lỗi này thuộc contract application, không phải exception của `HttpClient` hay SDK:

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

Các lỗi có nguyên nhân khác nhau: timeout có thể có kết quả chưa rõ; 429 yêu cầu tuân thủ quota/Retry-After; 5xx thường là lỗi tạm thời; payload sai không nên retry vô hạn. Không gộp tất cả thành một `RuntimeException` chung. Adapter giữ nguyên giá trị Retry-After (có thể là số giây hoặc HTTP-date); retry policy ở application/decorator chịu trách nhiệm parse và áp dụng deadline, adapter không tự retry.

## 3. HTTP adapter chuyển đổi giao thức và xác thực dữ liệu

Giả định provider có endpoint `GET /v1/rates?base=USD&quote=VND`, trả JSON gồm `base`, `quote`, `rate`. Adapter cần:

1. Giới hạn thời gian chờ kết nối và thời gian chờ response.
2. Phân loại status code trước khi parse body.
3. Kiểm tra payload khớp cặp tiền đã yêu cầu.
4. Từ chối tỷ giá null, bằng 0 hoặc âm.
5. Không đưa body lỗi hoặc secret của provider vào message trả cho caller.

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

Đây là ví dụ đồng bộ dùng JDK `HttpClient` và Jackson, tương thích Java 17. `baseUri` phải là URI đã cấu hình từ composition root; không nhận URL tùy ý từ request người dùng. Ví dụ dùng `BodyHandlers.ofString()` để dễ đọc nên chưa giới hạn số byte response; production adapter cần `BodySubscriber` có giới hạn kích thước trước khi buffer toàn bộ body. Cũng cần cấu hình TLS/proxy/credential và che dữ liệu nhạy cảm khỏi log.

## 4. Integration test bằng MockWebServer

MockWebServer chạy HTTP server local thật. Test gửi request qua `HttpClient`, nhận response qua socket và kiểm tra request đã đến server. Ví dụ dùng JUnit 5, Jackson và OkHttp MockWebServer 4.x.

Ví dụ dependency Gradle cho test (chọn phiên bản tương thích với OkHttp của dự án):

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

Các test này kiểm tra HTTP mapping, status, timeout và payload parsing với client thật. Test timeout có thể cần điều chỉnh request timeout/delay theo độ ổn định của CI; mục tiêu là delay dài hơn deadline một khoảng đủ rõ, không đặt hai giá trị quá sát nhau.

## 5. Test dữ liệu không hợp lệ và lỗi provider có chủ đích

Ngoài JSON sai cú pháp, cần kiểm tra dữ liệu hợp lệ về cú pháp nhưng sai về ý nghĩa:

| Response | Kỳ vọng |
| --- | --- |
| `rate` bằng 0 hoặc âm | `InvalidResponse` |
| `base` hoặc `quote` không khớp request | `InvalidResponse` |
| Thiếu trường bắt buộc | `InvalidResponse` |
| 404 quote không tồn tại | `QuoteNotFound` |
| 429 vượt quota | `RateLimited` |
| 5xx | `Unavailable` |
| Body lớn hơn giới hạn | Production adapter dùng BodySubscriber có giới hạn; ví dụ ofString ở trên chưa triển khai ca này |

Không retry dữ liệu sai định dạng vô hạn: có thể provider đang deploy schema mới hoặc lỗi contract. Ghi log có correlation ID và metadata an toàn; không log API key, toàn bộ payload nhạy cảm hoặc response body tùy tiện.

## 6. Ranh giới của integration test

MockWebServer chứng minh adapter gửi/nhận đúng theo contract mà test mô phỏng. Nó không chứng minh:

- provider thật đang hoạt động;
- API key/quyền truy cập production hợp lệ;
- quota, rate limit hoặc schema trên môi trường provider không đổi;
- TLS, DNS, proxy và firewall production được cấu hình đúng.

Vì vậy, giữ hai lớp bằng chứng:

1. **Adapter integration test trong CI:** nhanh, xác định, chạy với server giả lập và các response biên.
2. **Contract/sandbox smoke test:** chạy có kiểm soát với môi trường sandbox của provider để xác minh credential, endpoint, schema và semantics thật. Không chạy thao tác tính phí thật trong test tự động.

## 7. Checklist review

- [ ] Adapter dùng HTTP client thật trong integration test.
- [ ] URL, method, query, headers và body được xác minh.
- [ ] Connect timeout và request/response timeout được cấu hình riêng, có test.
- [ ] Status 4xx, 429 và 5xx được phân loại theo semantics.
- [ ] JSON sai, thiếu field, sai currency và giá trị ngoài miền đều bị từ chối.
- [ ] Exception thư viện được chuyển thành lỗi application ổn định.
- [ ] Không retry tự động trong adapter nếu retry policy thuộc use case/decorator khác.
- [ ] Response body, credential và dữ liệu nhạy cảm không bị lộ trong log/lỗi.
- [ ] Có sandbox test cho những semantics chỉ provider thật xác nhận được.

## Ghi nhớ

**Integration test adapter phải đi qua ranh giới công nghệ thật và xác minh cả đường thành công lẫn đường lỗi.** Với HTTP adapter, dùng client thật cùng server giả lập để kiểm tra request, timeout, status và dữ liệu phản hồi; chuẩn hóa lỗi provider thành contract mà application hiểu.

Mock server làm test ổn định nhưng không thay thế sandbox/contract test. Tách rõ hai lớp giúp bắt lỗi mapping trong CI và phát hiện thay đổi từ provider trước khi ảnh hưởng người dùng.
