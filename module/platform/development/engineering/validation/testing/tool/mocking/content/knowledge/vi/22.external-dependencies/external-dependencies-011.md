# Bổ sung integration test hoặc contract test tại ranh giới cần xác thực

Mockito giúp unit test Java cô lập phụ thuộc rất hiệu quả: ta stub kết quả của HTTP client, repository hoặc message publisher, rồi kiểm tra logic nghiệp vụ của service thật. Tuy nhiên, **mock chỉ phản hồi theo hợp đồng mà người viết test đã giả định**. Nó không tự chứng minh adapter thực sự gửi request đúng, serializer tạo body phù hợp, database commit chính xác hay hệ thống bên ngoài vẫn chấp nhận những dữ liệu đó.

Vì vậy, khi một ranh giới chứa rủi ro **tích hợp thực tế**, cần bổ sung bằng chứng phù hợp:

- **Integration test (kiểm thử tích hợp):** chạy nhiều thành phần thật cùng nhau, thay một số phụ thuộc bên ngoài bằng môi trường thử nghiệm nếu cần, để kiểm tra rằng chúng giao tiếp đúng.
- **Contract test (kiểm thử hợp đồng):** kiểm tra các quy tắc trao đổi mà *consumer* và *provider* đã thống nhất, ví dụ URI, HTTP method, query/header, mã trạng thái, kiểu dữ liệu và ý nghĩa của các trường.
- **End-to-end test (E2E):** kiểm tra một luồng lớn xuyên qua nhiều hệ thống thực hoặc môi trường gần production; phạm vi rộng hơn nhưng thường chậm, khó cô lập lỗi hơn.

Các mức kiểm thử bổ sung cho nhau, **không thay thế** một cách máy móc. Mục tiêu của bài thuộc chương **Phụ thuộc bên ngoài** là nhận diện **ranh giới nào còn thiếu bằng chứng sau khi mock**, chọn integration test hoặc contract test đúng chỗ, thực hành với Java 17 + JUnit Jupiter + Mockito và tránh tạo suite vừa chậm vừa dễ vỡ khi refactor.

## 1. Vì sao unit test có mock vẫn có thể bỏ lọt lỗi tích hợp?

Giả sử ứng dụng tính phí vận chuyển:

~~~mermaid
flowchart LR
    T["JUnit test nghiệp vụ"] --> S["ShippingQuoteService<br/>SUT thật"]
    S --> P["RateClient<br/>Java interface"]
    P --> A["HttpRateClient<br/>HTTP adapter"]
    A --> H["HTTP client / mạng"]
    H --> R["Rate Provider API"]
~~~

Unit test có thể viết:

~~~java
when(rateClient.rateMinorUnits("HCM", 750))
    .thenReturn(25_000L);

ShippingQuote result = service.quote("HCM", 750);

assertEquals(30_000L, result.totalMinorUnits());
~~~

Nếu phí đóng gói là `5_000` đơn vị tiền nhỏ nhất, test này xác nhận phép cộng `25_000 + 5_000 = 30_000`. Nhưng nó **không chạy** `HttpRateClient`. Những lỗi sau vẫn có thể tồn tại:

- Adapter gửi `/v1/shipping` thay cho `/v1/rates`.
- Client dùng query `weight=750`, trong khi provider yêu cầu `grams=750`.
- Client quên header xác thực hoặc dùng HTTP `POST` thay vì `GET`.
- Provider trả `404`, `429` hoặc `503` nhưng adapter ánh xạ lỗi sai.
- Response body đổi từ số nguyên sang JSON, hoặc đơn vị đổi từ xu sang đồng.
- Consumer và provider đã triển khai **hai cách hiểu khác nhau** về trường bắt buộc.

Mockito không “bị lỗi” trong các trường hợp này. Test mock đã kiểm tra đúng **hợp đồng giữa service và Java interface**; điều chưa được kiểm tra là **ranh giới adapter – provider**.

**Nguyên tắc:** Khi lỗi có thể phát sinh do cách hai thành phần giao tiếp, hãy kiểm tra chính cách giao tiếp đó bằng loại test thích hợp. Đừng thêm hàng chục `verify(...)` vào service test để bù cho việc chưa chạy adapter.

## 2. Ba ranh giới và ba câu hỏi kiểm thử

~~~mermaid
flowchart TD
    Q["Điều bạn cần chứng minh là gì?"] --> A{"Logic nghiệp vụ<br/>khi phụ thuộc trả dữ liệu?"}
    A -->|Có| U["Unit test<br/>Mockito mock Java port"]
    A -->|Không| B{"Adapter thật dựng / xử lý<br/>request-response đúng?"}
    B -->|Có| I["Integration test adapter<br/>HTTP server giả, DB test, broker test"]
    B -->|Không| C{"Hai phía có tuân thủ<br/>hợp đồng trao đổi?"}
    C -->|Có| P["Contract test<br/>consumer + provider verification"]
    C -->|Không| E["Xem xét E2E / performance / security<br/>theo rủi ro cụ thể"]
~~~

Bảng lựa chọn:

| Câu hỏi | Test phù hợp | Vì sao |
| --- | --- | --- |
| Service tính tổng phí đúng với giá do cổng trả? | Unit test service + mock `RateClient`. | Không cần HTTP/DB để kiểm chứng phép tính. |
| Adapter gửi đúng `GET /v1/rates?zone=HCM&grams=750`? | Integration test adapter + HTTP server thử nghiệm. | Cần chạy request builder và HTTP client thật. |
| Adapter xử lý `404` và body sai định dạng đúng? | Integration test adapter. | Cần đưa response HTTP qua code xử lý thật. |
| Provider hiện còn trả `200` với body là số nguyên như consumer kỳ vọng? | Contract test với **provider verification** hoặc kiểm thử tích hợp với provider. | Mock server phía consumer không thể tự chứng minh provider thật. |
| Repository ánh xạ entity và chạy transaction đúng? | Integration test database thử nghiệm. | Mockito repository không thực thi SQL/JPA/transaction. |
| Sự kiện publish có đúng schema mà consumer khác đọc được? | Schema/contract test giữa producer–consumer, kèm broker integration nếu cần. | Chỉ verify `publisher.send(event)` chưa kiểm chứng serializer/broker. |
| TLS, proxy, authentication và hạ tầng triển khai hoạt động? | Integration/E2E trong môi trường phù hợp. | Mock server HTTP đơn giản chưa đại diện đầy đủ production. |

**Đừng phân loại test chỉ dựa trên tên framework.** Một test có `@SpringBootTest` nhưng thay tất cả dependency bằng mock có thể chủ yếu kiểm tra wiring, chưa chạm database hoặc HTTP ngoài. Ngược lại, một test JUnit thuần chạy `HttpClient` thật với HTTP test server đã là một kiểm thử tích hợp ở ranh giới HTTP, dù không khởi động Spring.

## 3. Phân biệt chính xác integration test và contract test

### Integration test

Integration test kiểm tra **hành vi khi các thành phần thật phối hợp**. Ví dụ `HttpRateClient` thật tạo request, `HttpClient` thật gửi qua loopback, server thử nghiệm nhận request và trả response để adapter thật parse.

Những gì test chứng minh:

- Request được dựng và gửi như kỳ vọng qua HTTP stack đang dùng.
- Response `200`, `404`, `503` hoặc body không hợp lệ được adapter xử lý theo chính sách.
- Một số cấu hình networking, serialization và lifecycle được thực thi thật.

**Giới hạn:** nếu server thử nghiệm trả chính những gì consumer **tự nghĩ** là đúng, test không xác nhận provider production cũng làm như vậy.

### Contract test

Contract test kiểm tra một tập **kỳ vọng trao đổi được chia sẻ hoặc xác minh từ cả hai phía**. Với *consumer-driven contract testing* (ví dụ luồng Pact), consumer mô tả request nó sẽ gửi và response nó cần; test consumer tạo hoặc xác nhận một contract artifact; sau đó **provider verification** chạy với implementation provider thật để xác nhận provider đáp ứng các tương tác đó.

~~~mermaid
sequenceDiagram
    participant C as Consumer team
    participant M as Contract mock server
    participant A as Contract artifact
    participant P as Provider CI
    C->>M: Chạy consumer client với request thật
    M-->>C: Response theo kỳ vọng
    C->>A: Xuất hợp đồng đã kiểm tra
    A->>P: Chia sẻ/publish hợp đồng
    P->>P: Khởi động provider thực trong test
    P->>P: Verify các tương tác từ hợp đồng
    Note over P: Kết quả provider verification<br/>mới bổ sung bằng chứng hai phía tương thích
~~~

**Một consumer test chạy với mock server chưa đủ để kết luận provider tuân thủ hợp đồng.** Nếu không có bước provider verification, nó chủ yếu chứng minh consumer có thể xử lý **response do chính test mô phỏng**.

### Hai cách quản lý hợp đồng thường gặp

| Kiểu | Nguồn kỳ vọng | Cần kiểm tra |
| --- | --- | --- |
| Specification-based (OpenAPI, JSON Schema, AsyncAPI…) | Spec chung được quản lý có phiên bản. | Cả consumer và provider phù hợp schema, status, trường bắt buộc, ví dụ và ngữ nghĩa. |
| Consumer-driven (Pact hoặc công cụ tương đương) | Các tương tác consumer thực sự cần. | Consumer test sinh/xác nhận contract; provider verification trên implementation thật; quản lý phiên bản contract. |

Không có cách nào bảo đảm toàn bộ chất lượng API: một contract có thể thiếu tình huống, body đúng schema nhưng sai nghiệp vụ, hoặc hai bên sai giống nhau. Cần kết hợp test nghiệp vụ, integration, security, performance và test môi trường phù hợp.

## 4. Mô hình xuyên suốt: service và cổng tính giá

Ta dùng Java 17, tiền biểu diễn bằng `long` là **đơn vị nhỏ nhất của loại tiền đang dùng**; ví dụ không dùng số thực để tránh sai số khi cộng phí.

~~~java
import java.util.Objects;

interface RateClient {
    long rateMinorUnits(String zone, int grams);
}

record ShippingQuote(
    String zone,
    int grams,
    long shippingMinorUnits,
    long packagingMinorUnits,
    long totalMinorUnits
) {}

final class ShippingQuoteService {
    private final RateClient rates;
    private final long packagingMinorUnits;

    ShippingQuoteService(RateClient rates, long packagingMinorUnits) {
        this.rates = Objects.requireNonNull(rates);
        if (packagingMinorUnits < 0) {
            throw new IllegalArgumentException("Packaging fee âm");
        }
        this.packagingMinorUnits = packagingMinorUnits;
    }

    ShippingQuote quote(String zone, int grams) {
        if (zone == null || !zone.matches("[A-Z]{2,5}")
                || grams <= 0) {
            throw new IllegalArgumentException("Zone/weight sai");
        }

        long shipping = rates.rateMinorUnits(zone, grams);
        if (shipping < 0) {
            throw new IllegalStateException("Phí ship âm");
        }

        return new ShippingQuote(
            zone, grams, shipping, packagingMinorUnits,
            Math.addExact(shipping, packagingMinorUnits)
        );
    }
}
~~~

**Ranh giới nghiệp vụ:** `ShippingQuoteService` chỉ biết `RateClient`, không biết URL, header, JSON hay cơ chế retry. Điều này cho phép unit test chạy nhanh và tạo các tình huống nghiệp vụ bằng stub.

**Ranh giới tích hợp:** một adapter `HttpRateClient` sẽ implement `RateClient` và chịu trách nhiệm gửi request, đọc status/body và chuyển lỗi transport/protocol thành exception Java rõ nghĩa.

Đừng mock `ShippingQuoteService` khi mục tiêu là kiểm thử công thức; tương tự, đừng mock `HttpRateClient` khi mục tiêu là kiểm thử đường HTTP thật do nó tạo ra.

## 5. Tầng 1 — unit test với Mockito cho business logic

JUnit Jupiter và `MockitoExtension` quản lý mock theo từng test, còn service được tạo thật qua constructor:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RateClient rates;

    private ShippingQuoteService service;

    @BeforeEach
    void setUp() {
        service = new ShippingQuoteService(rates, 5_000L);
    }

    @Test
    void tinhTongPhiKhiClientTraGia() {
        when(rates.rateMinorUnits("HCM", 750))
            .thenReturn(25_000L);

        ShippingQuote actual = service.quote("HCM", 750);

        assertEquals(
            new ShippingQuote(
                "HCM", 750, 25_000L, 5_000L, 30_000L
            ),
            actual
        );
        verify(rates).rateMinorUnits("HCM", 750);
    }

    @Test
    void khoiLuongSaiThiKhongGoiClient() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote("HCM", 0)
        );

        verifyNoInteractions(rates);
    }

    @Test
    void clientTraGiaAmThiBiTuChoi() {
        when(rates.rateMinorUnits("HCM", 750))
            .thenReturn(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.quote("HCM", 750)
        );
    }
}
~~~

Các test trên bảo vệ **thuật toán tổng phí**, **validation** và **tương tác Java cần thiết**. Chúng sẽ không phát hiện bug:

~~~java
// Trong HTTP adapter thật, giả sử code bị viết nhầm:
// URI.create(base + "/v1/rates?zone=" + zone + "&kg=" + grams);
~~~

Ở đây provider mong chờ `grams` chứ không phải `kg`. Mockito chỉ thấy `RateClient.rateMinorUnits("HCM", 750)`, không biết adapter dùng tham số query nào. **Đó là dấu hiệu cần thêm integration test ở ranh giới HTTP.**

### Không thay verification bằng test contract

`verify(rates).rateMinorUnits("HCM", 750)` kiểm tra SUT dùng đúng cộng tác viên và dữ liệu. Một provider contract test lại kiểm tra **các quy tắc HTTP giữa ứng dụng và server ngoài**. Hai phép kiểm tra không trùng nhiệm vụ. Cũng không cần verify nhiều lần, thứ tự hoặc mọi lời gọi nội bộ nếu điều đó không thuộc hợp đồng nghiệp vụ.

## 6. Tầng 2 — adapter HTTP thật và lỗi cần ánh xạ

Giả sử API tính phí có hợp đồng đơn giản (được định nghĩa cho ví dụ):

~~~text
GET /v1/rates?zone=HCM&grams=750
Accept: text/plain

200 OK
Content-Type: text/plain; charset=UTF-8

25000
~~~

Các phản hồi quan trọng:

| Tình huống | HTTP response | Chính sách adapter |
| --- | --- | --- |
| Tìm thấy mức phí | `200`, body là số nguyên không âm | Trả về `long`. |
| Tuyến vận chuyển không tồn tại | `404` | Ném `RateNotFoundException`. |
| Provider tạm không khả dụng | `503` | Ném `RateUnavailableException`. |
| Body `200` chứa chữ hoặc giá âm | `200` nhưng sai contract dữ liệu | Ném `RateProtocolException`. |
| Transport lỗi hoặc bị interrupt | Không nhận HTTP response hợp lệ | Phân loại lỗi transport, giữ interrupt flag nếu cần. |

Ví dụ **cố ý dùng `text/plain`** để tự chứa, không đòi hỏi JSON library. API production thực tế có thể dùng JSON/XML/Protobuf. Khi đó integration test phải dùng **serializer/deserializer thật** của adapter, không mock chúng đi khi chính dữ liệu wire-format là thứ cần chứng minh.

Các exception riêng:

~~~java
final class RateNotFoundException extends RuntimeException {
    RateNotFoundException(String zone) {
        super("Không có rate cho zone " + zone);
    }
}

final class RateUnavailableException extends RuntimeException {
    RateUnavailableException(String message) {
        super(message);
    }

    RateUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class RateProtocolException extends RuntimeException {
    RateProtocolException(String message) {
        super(message);
    }

    RateProtocolException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Adapter dùng `java.net.http.HttpClient` thật:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

final class HttpRateClient implements RateClient {
    private final HttpClient http;
    private final URI baseUri;

    HttpRateClient(HttpClient http, URI baseUri) {
        this.http = Objects.requireNonNull(http);
        this.baseUri = Objects.requireNonNull(baseUri);
    }

    @Override
    public long rateMinorUnits(String zone, int grams) {
        if (zone == null || !zone.matches("[A-Z]{2,5}")
                || grams <= 0) {
            throw new IllegalArgumentException("Zone/weight sai");
        }

        // encode đúng giá trị của query parameter.
        String query = "zone="
            + URLEncoder.encode(zone, StandardCharsets.UTF_8)
            + "&grams=" + grams;

        // baseUri là root URL của server, ví dụ http://127.0.0.1:12345/
        URI target = baseUri.resolve("/v1/rates?" + query);

        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(2))
            .header("Accept", "text/plain")
            .GET()
            .build();

        try {
            HttpResponse<String> response = http.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            if (response.statusCode() == 404) {
                throw new RateNotFoundException(zone);
            }
            if (response.statusCode() != 200) {
                throw new RateUnavailableException(
                    "HTTP status " + response.statusCode()
                );
            }

            final long rate;
            try {
                rate = Long.parseLong(response.body().trim());
            } catch (NumberFormatException parseFailure) {
                throw new RateProtocolException(
                    "Rate body không phải số nguyên", parseFailure
                );
            }

            if (rate < 0) {
                throw new RateProtocolException("Rate không được âm");
            }
            return rate;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new RateUnavailableException(
                "HTTP request bị interrupt", interrupted
            );
        } catch (IOException ioFailure) {
            throw new RateUnavailableException(
                "Lỗi kết nối Rate API", ioFailure
            );
        }
    }
}
~~~

Lưu ý kỹ thuật:

- `baseUri.resolve("/v1/rates?...")` lấy đường dẫn tuyệt đối ở **root của host**. Nếu môi trường đặt API dưới một prefix như `/partner/api/`, cần thiết kế URI builder theo contract thật; đừng dùng ví dụ nguyên xi.
- `URLEncoder` dùng quy tắc encode của **query component**; ở đây zone chỉ gồm chữ hoa nên an toàn và đơn giản. Với path segment hoặc tập ký tự rộng hơn, dùng URI builder phù hợp.
- `HttpRequest.timeout(...)` giới hạn request, không thay thế hoàn toàn **connect timeout**, retry policy hoặc deadline của cả workflow.
- `RateProtocolException` được ném khi `200` không cung cấp dữ liệu hợp lệ; không gom mọi lỗi về `404` vì sẽ che lỗi provider.
- Không có logic retry tự động trong adapter mẫu. Nếu production yêu cầu retry `429`/`503`, cần thiết kế và kiểm thử riêng cả **idempotency**, giới hạn số lần và backoff.

## 7. Integration test adapter với HTTP server giả trên loopback

Để kiểm chứng adapter, ta giữ `HttpRateClient` và `HttpClient` **thật**, nhưng cho chúng gọi HTTP test server chạy trong JVM trên `127.0.0.1` với **port động**. Ví dụ dùng `com.sun.net.httpserver.HttpServer` của JDK thay vì thư viện bên ngoài, vì chỉ cần một endpoint và vài response.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class HttpRateClientIntegrationTest {
    private HttpServer server;
    private URI rootUri;

    private final AtomicReference<String> seenMethod =
        new AtomicReference<>();
    private final AtomicReference<String> seenPath =
        new AtomicReference<>();
    private final AtomicReference<String> seenQuery =
        new AtomicReference<>();
    private final AtomicReference<String> seenAccept =
        new AtomicReference<>();

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0
        );

        server.createContext("/v1/rates", exchange -> {
            try {
                seenMethod.set(exchange.getRequestMethod());
                seenPath.set(exchange.getRequestURI().getRawPath());
                seenQuery.set(exchange.getRequestURI().getRawQuery());
                seenAccept.set(
                    exchange.getRequestHeaders().getFirst("Accept")
                );

                String query = exchange.getRequestURI().getRawQuery();
                int status;
                String body;

                if (!"GET".equals(exchange.getRequestMethod())) {
                    status = 405;
                    body = "method not allowed";
                } else if ("zone=HCM&grams=750".equals(query)) {
                    status = 200;
                    body = "25000";
                } else if ("zone=NONE&grams=750".equals(query)) {
                    status = 404;
                    body = "rate not found";
                } else if ("zone=DOWN&grams=750".equals(query)) {
                    status = 503;
                    body = "rate service unavailable";
                } else if ("zone=BAD&grams=750".equals(query)) {
                    status = 200;
                    body = "invalid-number";
                } else {
                    status = 400;
                    body = "unexpected request";
                }

                byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=UTF-8");
                exchange.sendResponseHeaders(status, bytes.length);

                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(bytes);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        rootUri = URI.create(
            "http://127.0.0.1:" + server.getAddress().getPort() + "/"
        );
    }

    @AfterEach
    void stopServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    private HttpRateClient adapter() {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();
        return new HttpRateClient(client, rootUri);
    }

    @Test
    void guiDungRequestVaDocGiaThanhCong() {
        long rate = adapter().rateMinorUnits("HCM", 750);

        assertEquals(25_000L, rate);
        assertEquals("GET", seenMethod.get());
        assertEquals("/v1/rates", seenPath.get());
        assertEquals("zone=HCM&grams=750", seenQuery.get());
        assertEquals("text/plain", seenAccept.get());
    }

    @Test
    void response404DuocDoiThanhNotFound() {
        assertThrows(
            RateNotFoundException.class,
            () -> adapter().rateMinorUnits("NONE", 750)
        );
        assertEquals("zone=NONE&grams=750", seenQuery.get());
    }

    @Test
    void response503DuocDoiThanhUnavailable() {
        assertThrows(
            RateUnavailableException.class,
            () -> adapter().rateMinorUnits("DOWN", 750)
        );
    }

    @Test
    void response200SaiBodyDuocDoiThanhProtocolError() {
        assertThrows(
            RateProtocolException.class,
            () -> adapter().rateMinorUnits("BAD", 750)
        );
    }

    @Test
    void inputSaiKhongTaoHttpRequest() {
        assertThrows(
            IllegalArgumentException.class,
            () -> adapter().rateMinorUnits("HCM", 0)
        );
        assertNull(seenMethod.get());
    }
}
~~~

Trong ví dụ, các class, record và exception ở những mục trước có thể nằm cùng package với file test. Không cần `Mockito.mock(HttpClient.class)`: adapter phải sử dụng **HTTP client thật** thì bài test mới có ý nghĩa tích hợp ở tầng request/response.

### Test này chứng minh được gì?

- Adapter dựng **đúng method, path, query và Accept header** của API minh họa.
- JDK `HttpClient` thực sự gửi request qua **loopback socket**; handler nhận request và trả response HTTP.
- Adapter chuyển `200` thành giá tiền hợp lệ, `404` thành `RateNotFoundException`, `503` thành `RateUnavailableException` và `200`/body sai thành `RateProtocolException`.
- Mọi test có server riêng nhờ `@BeforeEach`/`@AfterEach`; port `0` tránh xung đột cổng cố định.

### Test này chưa chứng minh được gì?

- Provider production thực sự đang trả body hoặc error code như server trong test.
- DNS, TLS certificate, proxy, authentication production và network thực tế hoạt động chính xác.
- Business service xử lý mọi trường hợp ngoại lệ của adapter (đó là test ở tầng service).
- Retry/timeout/backoff chuẩn theo SLA nếu chưa có test riêng cho chúng.

**Vì vậy, integration test với server giả là lớp kiểm chứng adapter, không phải bằng chứng thay thế provider contract verification.**

## 8. Tầng 3 — bổ sung contract test khi hai phía có thể lệch nhau

Giả sử provider vừa thay response body từ:

~~~text
25000
~~~

sang:

~~~json
{"currency":"VND","amountMinorUnits":25000}
~~~

Adapter ở mục 6 mong một chuỗi số nguyên. Unit test Mockito vẫn xanh; integration test với server giả **vẫn có thể xanh**, vì stub server vẫn trả `"25000"`. Nhưng request đến **provider thật** sẽ nhận JSON và adapter có thể ném `RateProtocolException`.

Lúc này cần bảo đảm **cả hai phía cùng kiểm chứng hợp đồng**.

### Ví dụ specification-based contract

Một phần hợp đồng OpenAPI minh họa (rút gọn để tập trung vào kiểu phản hồi):

~~~yaml
openapi: 3.1.0
info:
  title: Shipping Rate API
  version: 1.0.0
paths:
  /v1/rates:
    get:
      parameters:
        - name: zone
          in: query
          required: true
          schema:
            type: string
            pattern: '^[A-Z]{2,5}$'
        - name: grams
          in: query
          required: true
          schema:
            type: integer
            minimum: 1
      responses:
        '200':
          description: Shipping rate in minor currency units
          content:
            text/plain:
              schema:
                type: string
                pattern: '^[0-9]+$'
        '404':
          description: Rate not found
        '503':
          description: Rate service unavailable
~~~

Đây là **một trích đoạn contract do ví dụ xác định**, không phải spec thật của nhà cung cấp nào. Trong hệ thống thực, còn cần quy tắc xác thực, header, giới hạn kiểu số, error body, version, ownership và ví dụ dữ liệu.

Một quy trình có giá trị:

1. Consumer test kiểm tra adapter tạo request/đọc response phù hợp spec.
2. Provider test chạy **implementation provider thật** (controller, handler/serializer phù hợp) và xác nhận response tuân thủ spec cho các tình huống quan trọng.
3. CI báo lỗi khi schema, field bắt buộc, kiểu dữ liệu hoặc status bị thay đổi không tương thích.
4. Hai phía quản lý **phiên bản spec** và quy tắc tương thích khi triển khai độc lập.

**Chỉ lưu file OpenAPI không tự làm hệ thống được kiểm tra.** Phải có test/validator thực sự áp spec lên hành vi của cả consumer và provider.

### Ví dụ consumer-driven contract

Một hợp đồng theo hướng consumer có thể mô tả:

~~~text
Given: Có rate cho vùng HCM và trọng lượng 750 g
When: GET /v1/rates?zone=HCM&grams=750
And:  Accept = text/plain
Then: status = 200
And:  response body = "25000"
~~~

Trong luồng Pact hoặc công cụ tương đương:

- Consumer test chạy Java adapter thật đối với mock server do framework contract tạo, rồi xuất một artifact chứa kỳ vọng.
- Contract artifact được chia sẻ (qua broker/repository theo quy trình dự án).
- Provider verification dựng server/provider application thật trong môi trường test và chạy các tương tác có trong artifact.
- Kết quả verification được liên kết với **phiên bản consumer/provider** để quyết định triển khai tương thích.

Đừng tự xem một file `.json` do người viết test tạo thủ công là bằng chứng provider đã được verify. Hợp đồng chỉ có giá trị khi hai phía có **quy trình kiểm chứng thật**.

## 9. Integration test và contract test có giao nhau nhưng không đồng nhất

| Bài test | Thành phần thật | Có chứng minh provider đáp ứng kỳ vọng consumer? |
| --- | --- | --- |
| Mockito unit test `ShippingQuoteService` | Service | Không. |
| `HttpRateClient` + JDK `HttpServer` fake | Adapter + HTTP client | Không; fake server trả dữ liệu do test quy định. |
| Consumer Pact test chạy adapter với Pact mock server | Consumer adapter | Không, nếu thiếu provider verification. |
| Provider verification của Pact với provider đang chạy | Provider implementation | Có, **đối với những interaction được mô tả và đã verify**. |
| OpenAPI response validation trên provider test | Provider implementation | Có, **đối với các route/case được test theo spec**. |
| Consumer gọi sandbox thực của provider | Consumer + provider sandbox + mạng | Có bằng chứng tích hợp cho môi trường, test data và trạng thái đó; không bảo đảm mọi production case. |
| E2E trong staging | Nhiều thành phần theo deployment | Bằng chứng rộng cho một số luồng, thường chậm và khó chẩn đoán. |

Một consumer contract test có thể mang tính chất **integration test của consumer adapter**. Nhưng tên gọi không làm mất yêu cầu căn bản: nếu muốn xác thực **sự tương thích hai phía**, phải có kiểm chứng **phía provider** hoặc một nguồn hợp đồng được cả hai kiểm tra.

## 10. Chọn ranh giới bổ sung test theo loại phụ thuộc

Không phải mọi phụ thuộc ngoài đều là HTTP. Phương pháp chọn test áp dụng tương tự:

| Phụ thuộc ngoài | Mock unit test giúp gì? | Integration/contract cần bổ sung gì? |
| --- | --- | --- |
| HTTP/REST client | Trả dữ liệu/exception để kiểm tra xử lý nghiệp vụ. | Request method/path/query/header/body, status mapping, schema, authentication contract. |
| Database repository | Cô lập service khỏi SQL. | JPA mapping, query, constraint, transaction, rollback, index/collation khi quan trọng. |
| Message broker | Verify SUT yêu cầu publish sự kiện. | Serializer thật, topic/routing key, header, consumer schema, ack/retry và broker semantics. |
| Object storage | Stub lưu/đọc file theo key. | Key naming, metadata, checksum, content type, permission và SDK/endpoint behavior. |
| Email/SMS provider | Verify yêu cầu gửi với thông tin đúng. | Template/rendering, provider API contract, kết quả delivery callback theo quy định. |
| Clock/scheduler | Fake time để kiểm tra nhánh logic. | Khi có concurrency/timing thật: worker, cron, deadline/retry và cơ chế đồng bộ cần test phù hợp. |

Ví dụ **database rollback**: `verify(repository, never()).save(...)` chỉ chứng minh service không yêu cầu lưu qua mock. Nó không chứng minh transaction thật đã rollback sau một ngoại lệ. Muốn chứng minh rollback, chạy một integration test có transaction manager và database thử nghiệm phù hợp, rồi kiểm tra **trạng thái dữ liệu sau thao tác**.

Ví dụ **message contract**: `verify(publisher).publish(event)` chỉ chứng minh object Java đã được chuyển cho mock. Nếu JSON serializer đổi tên trường `customerId` thành `customer_id`, consumer khác có thể lỗi. Cần test serializer/contract trên message **đã serialize thực sự**, và test consumer/provider sự kiện theo lược đồ có version.

### Chọn môi trường đủ giống mà vẫn ổn định

Với phụ thuộc database, test bằng H2 có thể nhanh nhưng có thể khác PostgreSQL/MySQL về SQL, transaction, index và kiểu dữ liệu. Khi chính các khác biệt đó là rủi ro, dùng database cùng loại với production thông qua Testcontainers hoặc hạ tầng test tương đương. Không cần container cho mọi bài test tính toán thuần.

Với broker hoặc object storage, emulator/mock server có thể mô phỏng nhiều điểm nhưng không bảo đảm đúng 100% dịch vụ cloud. Cần bổ sung test ở môi trường tích hợp thực cho những rủi ro mà emulator không đại diện.

## 11. Test contract nên kiểm tra những gì để tránh “đúng schema nhưng sai nghĩa”?

Một response có thể hợp lệ về JSON Schema nhưng **sai ngữ nghĩa**: phí tính bằng USD thay vì VND, thời gian dùng giây thay vì mili giây, hoặc trường `available` bị đảo nghĩa.

Lập danh sách câu hỏi trước khi xây contract:

- **Định danh:** endpoint, route, event name, topic, version có đúng và được công bố?
- **Yêu cầu:** method, header, media type, query/path parameter, body và field nào bắt buộc?
- **Kiểu dữ liệu:** string/number/integer, enum, nullability, giới hạn, định dạng ngày giờ.
- **Đơn vị và ý nghĩa:** `grams` hay `kilograms`, minor currency units hay major units, UTC hay local time?
- **Response:** success status, error status, error payload, retryable hay non-retryable?
- **Tương thích:** provider có thêm optional field, giữ field bắt buộc, không đổi kiểu/ý nghĩa một cách phá vỡ?
- **Idempotency:** request có được gửi lại an toàn khi timeout và không biết server đã xử lý chưa?
- **Bảo mật:** header auth bắt buộc, không đưa secrets thật vào artifact contract hoặc log.
- **Số lần và thứ tự:** chỉ kiểm tra khi giao thức cam kết; đừng bắt mọi method nội bộ hay thứ tự JSON key cố định nếu không có yêu cầu.

Một contract tốt thường chỉ mô tả **điều consumer thực sự cần** và những cam kết provider công bố. Contract quá rộng dễ làm deploy bị chặn vì thay đổi vô hại; contract quá hẹp không phát hiện lỗi quan trọng.

## 12. Thiết kế tình huống lỗi: status, body và transport

Tối thiểu, chọn các trường hợp theo **rủi ro của API**, không theo việc “phải test mọi mã HTTP”:

| Tình huống | Bằng chứng ở adapter | Bằng chứng ở provider |
| --- | --- | --- |
| `200` với body hợp lệ | Parse ra đúng dữ liệu, đúng đơn vị. | Provider xuất body đáp ứng schema/hợp đồng. |
| `404` | Phân loại `NotFound`; tránh retry vô hạn. | Provider trả `404` đúng tình huống không tồn tại. |
| `400`/`422` | Không coi là success; hiện lỗi input thích hợp. | Validation/error contract nhất quán. |
| `401`/`403` | Phân biệt thiếu quyền/xác thực khi cần. | Auth và policy thực sự được thực thi. |
| `429` | Xử lý rate limit/retry theo policy. | Header hoặc tài liệu retry policy có ý nghĩa. |
| `503` | Phân loại không khả dụng, retry nếu được phép. | Status và error envelope nhất quán. |
| `200` nhưng sai kiểu dữ liệu | Fail rõ ràng thay vì dùng giá trị mặc định sai. | Provider không xuất cấu trúc không hợp đồng. |
| Timeout/connection reset | Phân loại transport error và xử lý interruption. | Test client/transport ở môi trường tương ứng; contract schema đơn thuần không đủ. |

**Không dùng `Thread.sleep(...)` với ngưỡng quá sát** để “chứng minh” timeout. Với adapter HTTP, mock server có thể giữ response để kích hoạt timeout, nhưng test thời gian thật có thể bị ảnh hưởng bởi scheduler/CI. Với logic retry/backoff, ưu tiên kiến trúc inject scheduler/clock để test deterministic; dùng test HTTP có kiểm soát cho phần behavior thật mà clock giả không bao phủ.

Một rủi ro đặc biệt là **nhận timeout sau khi provider đã xử lý request**. Consumer không biết chắc request đã thành công hay chưa; tự retry một POST không idempotent có thể tạo bản ghi/thanh toán trùng. Test contract về idempotency key, kèm integration test các luồng retry nếu đó là hợp đồng nghiệp vụ.

## 13. Tổ chức fixture để integration test không trở thành nguồn flaky

Bài test HTTP ở mục 7 minh họa một số nguyên tắc:

1. **Loopback-only:** bind `127.0.0.1`, không mở `0.0.0.0` nếu không cần truy cập từ ngoài máy.
2. **Port động:** chọn `0` để hệ điều hành cấp phát cổng, tránh xung đột `8080`/`9090` trong CI.
3. **Cấu hình qua constructor:** truyền `baseUri` vào adapter; không hardcode URL production.
4. **Cleanup:** dừng server trong `@AfterEach` hoặc hook tương đương. Với Testcontainers, đóng container theo lifecycle được hỗ trợ.
5. **Không chia sẻ history vô ý:** request journal, fake repository hay queue cần tách cho mỗi test hoặc reset có chủ đích.
6. **Không phụ thuộc test order:** test `404` không được trông chờ test `200` đã chạy trước.
7. **Song song có kiểm soát:** nhiều test cùng dùng mock server và response queue chung có thể gây race; dùng fixture riêng hoặc phân phối request có định danh.
8. **Không dùng secrets thật:** token, header auth và PII chỉ dùng dữ liệu giả; mask log/request artifact.
9. **Giữ assertion theo contract:** kiểm tra request/response có ý nghĩa, không khóa test vào header mặc định của JDK/client mà provider không quan tâm.
10. **Phân biệt lỗi môi trường:** CI cấm bind loopback, thiếu Docker hoặc DNS sandbox hỏng là lỗi test infrastructure, không nhất thiết là bug nghiệp vụ.

Với Spring Boot, `@SpringBootTest` có context caching: một context có thể được tái sử dụng, kèm state của singleton/test bean. Với integration test database/broker, cần xem transaction, cleanup và trạng thái shared resource; không dựa vào việc Mockito mock đã reset để suy ra dữ liệu trong database cũng sạch.

## 14. Đưa contract verification vào CI và quá trình phát hành

Một contract test chỉ phát huy giá trị dài hạn khi **kết quả từ hai phía được liên kết với version** và có quy trình xử lý thay đổi.

Ví dụ pipeline:

~~~mermaid
flowchart TD
    A["Consumer thay đổi client"] --> B["Unit tests: service + mock port"]
    B --> C["Adapter integration tests<br/>HTTP mock server"]
    C --> D["Consumer contract test<br/>xuất contract artifact"]
    D --> E["Publish versioned contract"]
    E --> F["Provider CI verify trên implementation thật"]
    F --> G{"Provider có đáp ứng contract?"}
    G -->|Không| H["Fix / phối hợp version<br/>không triển khai breaking change"]
    G -->|Có| I["Kiểm tra compatibility matrix<br/>cho version sẽ deploy"]
    I --> J["Deploy + integration smoke tests<br/>trong môi trường mục tiêu"]
~~~

Các điểm cần quản lý:

- **Owner:** ai sở hữu contract, ai review breaking change, ai chịu trách nhiệm provider verification?
- **Version:** contract có gắn với phiên bản commit/build và môi trường sẽ deploy không?
- **Consumer hiện hữu:** thay đổi có tương thích với các consumer đang chạy, không chỉ branch mới nhất?
- **Provider states:** provider verification tạo dữ liệu test có chủ đích, ví dụ “có rate cho HCM”, “rate không tồn tại”, không phụ thuộc database production.
- **CI báo lỗi rõ:** thất bại vì provider không đáp ứng contract hay vì máy test không khởi động được?
- **Triển khai độc lập:** dùng cơ chế kiểm tra tương thích (ví dụ chức năng can-i-deploy của hệ sinh thái Pact nếu tổ chức áp dụng), thay vì cho rằng test trên hai main branch luôn đại diện cho các version production.
- **Vận hành:** vẫn theo dõi lỗi thật sau deploy; test chỉ chứng minh những tình huống đã kiểm tra.

**Không cần dựng contract broker phức tạp cho một API nội bộ nhỏ chưa có consumer độc lập.** Nếu consumer và provider nằm chung một repository, có thể bắt đầu bằng integration test thật và schema validation trong cùng CI. Chọn hạ tầng contract testing theo **rủi ro phối hợp phiên bản và số lượng consumer**.

## 15. Anti-patterns: bổ sung test sai tầng hoặc kiểm tra trùng lặp

| Anti-pattern | Vì sao không đủ hoặc gây hại | Cách cải thiện |
| --- | --- | --- |
| Chỉ mock Java client rồi tuyên bố đã test HTTP integration | Adapter/network/serializer không chạy. | Thêm adapter test với HTTP fake server hoặc provider test đúng tầng. |
| Consumer stub server theo code hiện tại rồi gọi đó là provider contract verification | Server trả dữ liệu do test tự chọn; provider thật chưa được kiểm tra. | Xác minh contract trên provider implementation thật. |
| Dùng `@SpringBootTest` cho mọi phép tính đơn giản | Tăng startup time, context caching và khả năng lỗi fixture. | Unit test thuần cho quy tắc đơn giản; Spring test khi cần wiring/config. |
| Mock serializer khi test hợp đồng HTTP JSON | Mất bằng chứng về wire-format thực tế. | Giữ serializer/deserializer thật khi kiểm tra adapter. |
| Verify mọi header và thứ tự request nội bộ | Khóa test vào chi tiết không phải cam kết của API. | Chỉ bảo vệ method/URL/header/body có ý nghĩa contract. |
| Chạy E2E lớn để tìm bug toán học nhỏ | Chậm, khó chẩn đoán, phụ thuộc môi trường. | Đưa bug về unit test gần logic; E2E cho luồng xuyên hệ thống. |
| Dùng server stub không được version hóa khi provider đổi API | Test luôn xanh với giả định cũ. | Quản lý contract và provider verification/compatibility. |
| Dùng cùng dữ liệu DB/broker cho mọi test | Rò state, phụ thuộc thứ tự, race khi parallel. | Fixture riêng và cleanup/transaction rõ ràng. |
| Test retry bằng sleep dài | Suite chậm, flakiness do đồng hồ thật. | Scheduler/clock điều khiển được; integration test riêng cho transport. |
| Xóa test cũ sau khi thêm contract tests | Contract không kiểm tra mọi nhánh nghiệp vụ. | Duy trì unit + integration + contract theo rủi ro và mục tiêu. |

Một dấu hiệu thiết kế test tốt là: **mỗi cấp test có một nhóm lỗi riêng mà cấp thấp hơn khó nhìn thấy**. Nếu nhiều test ở các cấp chỉ lặp lại `assertEquals(30_000L, result)` mà không kiểm tra thêm ranh giới nào, hãy rà lại mục tiêu trước khi mở rộng suite.

## 16. Bài tập tình huống: quyết định bổ sung test ở đâu

Một `PaymentService` gọi `PaymentClient.authorize(...)`. Trong production, `HttpPaymentClient` gửi:

~~~text
POST /v2/payments/authorizations
Content-Type: application/json
Idempotency-Key: ORD-17

{"orderId":"ORD-17","amountMinorUnits":100000,"currency":"VND"}
~~~

Provider công bố response:

~~~json
{
  "authorizationId": "AUTH-77",
  "status": "APPROVED"
}
~~~

Đội phát triển hiện chỉ có Mockito unit test: `when(paymentClient.authorize(...)).thenReturn(APPROVED)`. Một lần nâng cấp provider đổi `amountMinorUnits` thành `amount` (không thông báo), gây lỗi thanh toán thực.

**Yêu cầu thực hành:**

1. Chỉ ra **vì sao unit test vẫn pass**: nó đang thay `PaymentClient`, nên không thực thi JSON serialization hoặc request HTTP.
2. Đề xuất **adapter integration test** dùng WireMock/MockWebServer/JDK server: chạy `HttpPaymentClient` thật, kiểm tra POST path, content type, idempotency key và **cấu trúc JSON body**. Trả `200`/`201` theo hợp đồng thực và assert parse `authorizationId`/`status`.
3. Đề xuất **consumer contract** ghi rõ field `amountMinorUnits` bắt buộc, kiểu integer và currency, đồng thời ghi các response/error status consumer thực sự cần.
4. Mô tả cách **provider verification** sẽ phát hiện provider không còn nhận `amountMinorUnits` nếu đã đổi sang `amount` mà chưa có cơ chế tương thích.
5. Phân loại test retry sau timeout: phải kiểm tra idempotency để tránh authorize trùng; xác định phần nào là unit test chính sách, phần nào cần integration test và phần nào thuộc hợp đồng provider.
6. Chọn môi trường test để xác nhận TLS, secret rotation và transaction của payment provider — mock server loopback có đủ không?
7. Nêu cách tránh lưu token thật hoặc dữ liệu thanh toán nhạy cảm trong file contract/test journal.

**Gợi ý chia bài:**

| Bằng chứng | Bài test | Kỳ vọng |
| --- | --- | --- |
| Business decision | Mockito + `PaymentService` thật | APPROVED/DECLINED → trạng thái đơn đúng; input sai không gọi client. |
| HTTP adapter | `HttpPaymentClient` thật + HTTP mock server | Đúng method/path/header/JSON, mapping HTTP status. |
| Consumer–provider compatibility | Consumer contract + provider verification | Provider thực chấp nhận `amountMinorUnits`, trả đúng schema. |
| Network/hạ tầng | Integration/E2E phù hợp | Cấu hình auth/TLS/transaction/retry thực tế ở môi trường mục tiêu. |

**Điểm mấu chốt:** không phải cứ thêm một bài test dùng WireMock là tự động có consumer–provider contract testing. Contract phải được quản lý và **được xác minh phía provider** mới bảo vệ hiệu quả khỏi breaking change giữa hai bên.

## 17. Checklist quyết định thêm integration hoặc contract test

- **Rủi ro thực tế:** Có lỗi nào lọt qua unit test vì client/adapter đã bị mock?
- **Đúng ranh giới:** Test cần chạy Java adapter, serializer, database/broker hay provider thật?
- **Phân loại hợp lý:** Điều cần kiểm tra là integration, provider contract, hay E2E/performance/security?
- **SUT thật:** Có đang kiểm tra đối tượng cần bảo vệ, thay vì chỉ kiểm tra stub mình tự tạo?
- **Yêu cầu độc lập:** Expected method/path/header/schema đến từ hợp đồng, không copy mù từ implementation?
- **Negative paths:** Có bao phủ input sai, not-found, provider unavailable, malformed response và transport error khi liên quan?
- **Đơn vị dữ liệu:** Có kiểm tra minor units/major units, thời gian và enum đúng ý nghĩa?
- **Contract hai phía:** Nếu gọi là consumer-driven contract, artifact đã được provider verification trên implementation thật chưa?
- **Phiên bản:** Kết quả contract verification có gắn với đúng consumer/provider version sẽ triển khai?
- **Fixture sạch:** Mock server port động, cleanup, state độc lập và không phụ thuộc test order?
- **Bảo mật:** Không có token/PII/secrets thật trong source, request journal hoặc CI artifact?
- **Hiệu năng test:** Có tránh biến tất cả unit test thành Spring/container/E2E test chậm?
- **Phạm vi kết luận:** Test server giả không được trình bày như bằng chứng provider production hoạt động đúng.
- **Không oververify:** Chỉ kiểm tra tương tác Java hoặc chi tiết giao thức thuộc hợp đồng, tránh khóa vào implementation nội bộ.
- **Chiến lược CI:** Có người sở hữu contract, xử lý breaking change và theo dõi kết quả ở cả hai phía?

**Ghi nhớ:** Mockito bảo vệ tốt **logic ứng dụng khi phụ thuộc trả những giá trị đã giả định**. Khi rủi ro nằm ở **cách giao tiếp**, hãy bổ sung **integration test chạy adapter hoặc hạ tầng phù hợp**. Khi rủi ro nằm ở **sự tương thích giữa hai hệ thống được phát triển/triển khai độc lập**, bổ sung **contract test có provider verification**, không chỉ một fake server ở phía consumer. Chọn đúng ranh giới và quản lý version/fixture giúp kiểm thử Java có chiều sâu mà vẫn nhanh, đáng tin và ít vỡ khi refactor.

