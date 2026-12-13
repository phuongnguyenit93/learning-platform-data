# Mock cổng gọi HTTP ở ranh giới adapter

## 1. Đặt mock ở ranh giới nào khi ứng dụng gọi dịch vụ bên ngoài?

Một ứng dụng Java có thể gọi dịch vụ HTTP bên ngoài để lấy giá vận chuyển, xác thực thanh toán, tra cứu hồ sơ hoặc gửi thông báo. Nếu lớp nghiệp vụ trực tiếp tạo HTTP client và tự ghép URL, header, JSON, test sẽ khó cô lập và dễ phải phụ thuộc mạng thật.

Một cách thiết kế rõ ràng là đặt **cổng (port)** giữa nghiệp vụ và hạ tầng:

- **Service nghiệp vụ** chỉ biết interface diễn tả khả năng cần dùng, ví dụ `ShippingQuotePort`.
- **HTTP adapter** triển khai interface đó bằng `RestClient`, `WebClient` hoặc HTTP client khác.
- **Unit test service** dùng Mockito mock cổng để điều khiển phản hồi mà không gửi request.
- **Test adapter** kiểm tra request/response HTTP qua một server giả lập cục bộ, chẳng hạn `MockRestServiceServer`.

Đây là nội dung của bài **“Mock cổng gọi HTTP ở ranh giới adapter”** trong chương **Phụ thuộc bên ngoài**. Ta sẽ dùng một API báo phí vận chuyển để thấy rõ hai loại test có trách nhiệm khác nhau.

**Nguyên tắc:** Unit test dùng Mockito mock **port** để kiểm tra logic service. Adapter test kiểm tra **HTTP contract** bằng client thật và HTTP server giả lập. Cả hai đều tránh gọi dịch vụ bên ngoài thật, nhưng chỉ adapter test mới chạy code dựng URI, header, chuyển JSON và xử lý HTTP status.

## 2. Kiến trúc: service không phụ thuộc trực tiếp vào HTTP client

```mermaid
flowchart LR
    S["CheckoutTotalService"] --> P["ShippingQuotePort"]
    A["HTTP adapter"] -.->|implements| P
    A --> C["Spring RestClient"]
    C --> H["HTTP provider"]
    U["Unit test"] -->|Mockito mock| P
    T["Adapter test"] -->|MockRestServiceServer| C
```

Trong production, Spring wiring cung cấp HTTP adapter làm implementation của port. Trong unit test, ta truyền Mockito mock vào service. Trong adapter test, ta tạo **adapter thật** với `RestClient` thật nhưng gắn một HTTP server giả lập để xác minh request và trả response có kiểm soát.

| Thành phần | Trách nhiệm | Test double phù hợp |
| --- | --- | --- |
| `CheckoutTotalService` | Áp dụng quy tắc miễn phí vận chuyển và cộng phí | Chạy code thật |
| `ShippingQuotePort` | Hợp đồng nghiệp vụ để lấy báo giá | Mockito mock trong unit test |
| `HttpShippingQuoteAdapter` | Chuyển lời gọi port thành HTTP request và chuyển response thành object miền | Chạy code thật trong adapter test |
| `RestClient` | Gửi HTTP request, đọc status và body | Client thật, được bind với `MockRestServiceServer` |
| Dịch vụ vận chuyển bên ngoài | Hệ thống độc lập ngoài ứng dụng | Không gọi trong unit test; dùng server giả lập |

Đừng để service phụ thuộc vào `RestClient`, `HttpHeaders`, JSON DTO hay URL của nhà cung cấp. Những chi tiết đó thuộc adapter. Nhờ vậy, thay `RestClient` bằng `WebClient` hoặc đổi nhà cung cấp không buộc ta viết lại toàn bộ unit test nghiệp vụ.

## 3. Hợp đồng nghiệp vụ và port

Ví dụ giả định:

- Nếu tiền hàng từ **500.000 VND** trở lên, miễn phí vận chuyển và không gọi port.
- Nếu thấp hơn ngưỡng, gọi port với đúng vùng nhận hàng và số kg.
- Phí nhận về không được âm.
- Nếu provider không khả dụng, service để lỗi hạ tầng được biểu diễn bằng `ShippingProviderUnavailableException` truyền tới caller.

Mức ngưỡng và số tiền trong bài chỉ là dữ liệu học tập, không phải chính sách vận chuyển thực tế.

### 3.1. Kiểu dữ liệu miền

Đặt các file trong package `com.example.checkout` ở `src/main/java/com/example/checkout/`.

`ShippingQuote.java`:

```java
package com.example.checkout;

public record ShippingQuote(long feeVnd) {
    public ShippingQuote {
        if (feeVnd < 0) {
            throw new IllegalArgumentException("feeVnd cannot be negative");
        }
    }
}
```

`ShippingQuotePort.java`:

```java
package com.example.checkout;

public interface ShippingQuotePort {
    ShippingQuote quoteFor(String region, int kilograms);
}
```

Port chỉ diễn tả **ý nghĩa nghiệp vụ**: lấy báo giá theo vùng và trọng lượng. Nó không tiết lộ HTTP GET, path, query parameter hay JSON field.

### 3.2. Lỗi hạ tầng được biểu diễn qua kiểu riêng

`ShippingProviderUnavailableException.java`:

```java
package com.example.checkout;

public class ShippingProviderUnavailableException extends RuntimeException {
    public ShippingProviderUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

## 4. Service nghiệp vụ không biết HTTP tồn tại

`CheckoutTotalService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutTotalService {
    private static final long FREE_SHIPPING_FROM_VND = 500_000L;

    private final ShippingQuotePort shippingQuotePort;

    public CheckoutTotalService(ShippingQuotePort shippingQuotePort) {
        this.shippingQuotePort =
                Objects.requireNonNull(shippingQuotePort, "shippingQuotePort");
    }

    public long totalToPay(long subtotalVnd, String region, int kilograms) {
        if (subtotalVnd <= 0 || region == null || region.isBlank()
                || kilograms <= 0) {
            throw new IllegalArgumentException("Invalid checkout input");
        }

        if (subtotalVnd >= FREE_SHIPPING_FROM_VND) {
            return subtotalVnd;
        }

        ShippingQuote quote = shippingQuotePort.quoteFor(region, kilograms);
        if (quote == null) {
            throw new IllegalStateException("Shipping quote is missing");
        }

        return Math.addExact(subtotalVnd, quote.feeVnd());
    }
}
```

Service thực thi logic nghiệp vụ. Nó không tự tạo HTTP client, không biết base URL và không giải mã JSON. Việc tiêm `ShippingQuotePort` qua constructor giúp test thay thế dependency dễ dàng và làm ranh giới thay đổi rõ ràng.

## 5. Unit test service: mock port bằng Mockito

Đây là test nhanh, không cần Spring context hoặc network. Đặt `CheckoutTotalServiceTest.java` trong `src/test/java/com/example/checkout/`:

```java
package com.example.checkout;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutTotalServiceTest {
    @Mock ShippingQuotePort shippingQuotePort;

    private CheckoutTotalService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutTotalService(shippingQuotePort);
    }

    @Test
    void addsFeeReturnedByPortWhenBelowFreeShippingThreshold() {
        when(shippingQuotePort.quoteFor("HCM", 2))
                .thenReturn(new ShippingQuote(18_000L));

        long actual = service.totalToPay(200_000L, "HCM", 2);

        assertEquals(218_000L, actual);
        verify(shippingQuotePort).quoteFor("HCM", 2);
    }

    @Test
    void skipsPortAtFreeShippingThreshold() {
        long actual = service.totalToPay(500_000L, "HCM", 2);

        assertEquals(500_000L, actual);
        verifyNoInteractions(shippingQuotePort);
    }

    @Test
    void propagatesProviderUnavailableFailure() {
        when(shippingQuotePort.quoteFor("HCM", 2))
                .thenThrow(new ShippingProviderUnavailableException(
                        "Provider unavailable", new RuntimeException("503")));

        assertThrows(ShippingProviderUnavailableException.class,
                () -> service.totalToPay(200_000L, "HCM", 2));
    }

    @Test
    void rejectsInvalidInputBeforeCallingPort() {
        assertThrows(IllegalArgumentException.class,
                () -> service.totalToPay(200_000L, " ", 2));

        verifyNoInteractions(shippingQuotePort);
    }
}
```

Test đầu chứng minh service cộng đúng **giá trị mà port trả về**. Dòng `when(...).thenReturn(...)` chỉ điều khiển đầu vào gián tiếp; `verify(...)` xác minh service đã hỏi đúng vùng/trọng lượng. Test không chứng minh URL, header hay JSON HTTP đúng.

Test ngưỡng miễn phí không stub port vì service không được gọi nó. `verifyNoInteractions(...)` có ý nghĩa do hợp đồng nói rõ không cần lấy báo giá ở nhánh đó. Không cần xác minh mọi lời gọi nội bộ trong mọi test.

## 6. HTTP adapter: nơi chuyển port thành request thật

Ta dùng Spring `RestClient` (Spring Framework 6.1+) để triển khai port. Adapter sở hữu chi tiết HTTP.

### 6.1. DTO response của provider

File `ShippingQuoteResponse.java`:

```java
package com.example.checkout;

public record ShippingQuoteResponse(Long feeVnd) {}
```

`Long` cho phép nhận diện trường `feeVnd` bị thiếu/null trong JSON; nếu dùng `long`, giá trị thiếu có thể bị biến thành `0` tùy cách deserialize, khiến response sai khó phát hiện.

### 6.2. Adapter dùng `RestClient`

File `HttpShippingQuoteAdapter.java`:

```java
package com.example.checkout;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

public final class HttpShippingQuoteAdapter implements ShippingQuotePort {
    private final RestClient restClient;

    public HttpShippingQuoteAdapter(RestClient.Builder builder, String baseUrl) {
        this.restClient = builder
                .baseUrl(baseUrl)
                .build();
    }

    @Override
    public ShippingQuote quoteFor(String region, int kilograms) {
        final ShippingQuoteResponse response;
        try {
            response = restClient.get()
                    .uri(uriBuilder -> uriBuilder
                            .path("/v1/quotes")
                            .queryParam("region", region)
                            .queryParam("kilograms", kilograms)
                            .build())
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .body(ShippingQuoteResponse.class);
        } catch (RestClientException exception) {
            throw new ShippingProviderUnavailableException(
                    "Shipping provider request failed", exception);
        }

        if (response == null || response.feeVnd() == null
                || response.feeVnd() < 0) {
            throw new IllegalStateException("Invalid shipping quote response");
        }

        return new ShippingQuote(response.feeVnd());
    }
}
```

Các quyết định trong adapter:

- Dùng HTTP GET tới `/v1/quotes`.
- Truyền `region` và `kilograms` dưới dạng query parameter.
- Yêu cầu JSON bằng header `Accept`.
- Đọc body thành `ShippingQuoteResponse`.
- Chuyển lỗi do `RestClient` ném thành lỗi hạ tầng của ứng dụng.
- Từ chối response thiếu phí hoặc phí âm trước khi tạo `ShippingQuote`.

Ví dụ này giả định provider dùng contract trên. Với API thật, cần căn cứ OpenAPI/spec hoặc tài liệu của nhà cung cấp để xác định method, path, auth, header, request/response và semantics lỗi.

### 6.3. Wiring adapter trong Spring

Spring có thể đăng ký `HttpShippingQuoteAdapter` làm bean `ShippingQuotePort` và truyền base URL từ cấu hình môi trường. Giữ URL, credentials, timeout, TLS và proxy ở cấu hình ứng dụng hoặc secret manager; không hard-code endpoint production hay token vào unit test. Ví dụ adapter nhận `RestClient.Builder` và `baseUrl` qua constructor, nên wiring có thể được kiểm tra độc lập.

## 7. Adapter test: kiểm tra HTTP contract mà không gọi mạng thật

Mock port trong mục 5 không chạy adapter. Để kiểm tra adapter, ta dùng `MockRestServiceServer`, một tiện ích Spring Test gắn vào `RestClient.Builder` và chặn request tại tầng client.

Nó cho phép kiểm tra:

- HTTP method và URL/query parameter.
- Header cần gửi.
- JSON body nếu endpoint là POST/PUT.
- Response body được deserialize như thế nào.
- Status lỗi được chuyển thành exception nào.

Request được xử lý bởi `RestClient` và message converter thật trong test; server giả lập trả response theo kịch bản. **Không có request nào đi ra dịch vụ vận chuyển thật.**

### 7.1. Dependencies cần có

Ví dụ dùng Spring Boot 3.5.x/Spring Framework 6.2 và JUnit Jupiter. Test classpath cần các thành phần tương ứng:

```text
org.springframework.boot:spring-boot-starter-web
org.springframework.boot:spring-boot-starter-test
```

Nếu dự án không dùng Spring Boot starter, cần `spring-web`, `spring-test`, Jackson JSON converter và JUnit Jupiter tương thích. Quản lý version qua Spring Boot BOM hoặc dependency management của dự án.

### 7.2. Test thành công: method, URL, header và response mapping

File `HttpShippingQuoteAdapterTest.java`:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class HttpShippingQuoteAdapterTest {
    private static final String BASE_URL =
            "https://shipping.example.test";

    @Test
    void sendsExpectedGetRequestAndMapsJsonResponse() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        HttpShippingQuoteAdapter adapter =
                new HttpShippingQuoteAdapter(builder, BASE_URL);

        server.expect(requestTo(
                        BASE_URL + "/v1/quotes?region=HCM&kilograms=2"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Accept", "application/json"))
                .andRespond(withSuccess(
                        "{\"feeVnd\":18000}",
                        MediaType.APPLICATION_JSON));

        ShippingQuote actual = adapter.quoteFor("HCM", 2);

        assertEquals(new ShippingQuote(18_000L), actual);
        server.verify();
    }
}
```

Thứ tự rất quan trọng:

1. Tạo `RestClient.Builder`.
2. Bind `MockRestServiceServer` vào builder.
3. Truyền chính builder đó cho adapter để adapter build client.
4. Khai báo expectation.
5. Gọi phương thức adapter.
6. Assert kết quả và gọi `server.verify()`.

Nếu tạo một builder khác khi khởi tạo adapter, server sẽ không chặn client đó. Khi ấy test có thể tìm cách gọi network thật hoặc thất bại do không có expectation phù hợp.

`server.verify()` bảo đảm các expectation đã khai báo được sử dụng. Nó không thay assertion về object trả về.

### 7.3. Test HTTP 503 được chuyển thành lỗi của ứng dụng

Thêm test sau vào cùng `HttpShippingQuoteAdapterTest`:

```java
import org.springframework.http.HttpStatus;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;

@Test
void mapsServerErrorToProviderUnavailableException() {
    RestClient.Builder builder = RestClient.builder();
    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
    HttpShippingQuoteAdapter adapter =
            new HttpShippingQuoteAdapter(builder, BASE_URL);

    server.expect(requestTo(
                    BASE_URL + "/v1/quotes?region=HCM&kilograms=2"))
            .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE));

    assertThrows(ShippingProviderUnavailableException.class,
            () -> adapter.quoteFor("HCM", 2));

    server.verify();
}
```

Đây là phần mở rộng của test class ở mục 7.2; các import bổ sung đặt ở đầu file, còn method nằm bên trong class. `RestClient.retrieve()` phát sinh `RestClientException` cho HTTP response lỗi; adapter chuyển nó thành exception riêng của ứng dụng.

Có thể thêm test response JSON thiếu `feeVnd` hoặc giá trị âm để xác nhận adapter từ chối payload không hợp lệ. Không cần mock `RestClient` bằng Mockito để làm việc đó; chính `MockRestServiceServer` mới cho phép kiểm tra quá trình HTTP/JSON ở adapter.

## 8. Hai loại “mock HTTP” thường bị gọi lẫn tên

| Kỹ thuật | Nó thay thế cái gì? | Có chạy code adapter và HTTP client không? | Phù hợp |
| --- | --- | --- | --- |
| Mockito `mock(ShippingQuotePort.class)` | Cổng nghiệp vụ mà service phụ thuộc | **Không** | Unit test service |
| Mockito `mock(RestClient.class)` | Object HTTP client ở mức API Java | Thường không chạy transport/message conversion thực; fluent chain còn phức tạp | Chỉ cho unit test wrapper rất hẹp khi có lý do |
| `MockRestServiceServer` | Server/transport ở ranh giới `RestClient` | **Có**: adapter, URI, header, converter và status handling | Adapter test |
| WireMock hoặc MockWebServer | Một HTTP server giả lập cục bộ qua socket | **Có**, qua HTTP stack thực của client | Contract/adapter test cần kiểm tra transport, timeout hoặc wire behavior |
| Gọi API provider thật | Dịch vụ bên ngoài | Có | Smoke/contract test có kiểm soát, không phải unit test thông thường |

Nếu mock `RestClient` trực tiếp, test thường phải stub chuỗi fluent API như `get()`, `uri(...)`, `retrieve()`, `body(...)`. Một test như vậy có thể pass dù URL builder hoặc JSON converter thật bị cấu hình sai, bởi chúng chưa được chạy.

**Đặt mock ở port giúp test service độc lập với HTTP. Dùng server giả lập giúp test adapter độc lập với provider thật.** Hai lớp test bổ trợ nhau.

## 9. Những điều adapter test vẫn chưa chứng minh

Ngay cả khi `MockRestServiceServer` test xanh, vẫn còn các giới hạn:

- **Không chứng minh provider thật chấp nhận request:** server giả lập chỉ phản hồi theo expectation do ta viết.
- **Không chứng minh credentials hợp lệ:** nếu test không cấu hình auth thật, không thể kết luận token production dùng được.
- **Không chứng minh DNS, TLS, firewall hoặc routing:** không có kết nối ra hệ thống bên ngoài.
- **Không chứng minh timeout/retry thực tế:** cần cấu hình client và test riêng với server giả lập phù hợp.
- **Không chứng minh API provider giữ nguyên contract:** response fixture có thể đã cũ; cần cập nhật theo spec/version provider.
- **Không kiểm tra mọi chi tiết socket:** `MockRestServiceServer` chặn ở tầng Spring client; khi cần kiểm tra hành vi transport thực, dùng WireMock/MockWebServer hoặc môi trường contract test.

Với HTTP client có retry, hãy cẩn trọng khi retry POST có side effect. Cần idempotency key hoặc cơ chế chống xử lý trùng ở hợp đồng provider; đừng chỉ verify rằng mock nhận hai lần gọi rồi kết luận retry an toàn.

## 10. Những lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Unit test service xanh nhưng API thực tế lỗi | Chỉ mock port; adapter chưa được kiểm tra | Thêm adapter test dùng HTTP server giả lập |
| Test adapter không nhận expectation | Adapter dùng builder khác với builder đã bind server | Bind và inject cùng một `RestClient.Builder` |
| Request URL sai query parameter | URI được ghép sai hoặc encode sai | Assert URL/query ở adapter test |
| JSON response thành `null` | Thiếu converter hoặc DTO/field không tương thích | Kiểm tra Jackson dependency, content type và DTO |
| HTTP 503 rò kiểu exception Spring vào service | Adapter chưa chuyển lỗi sang contract ứng dụng | Map `RestClientException` thành exception của port |
| Test vô tình gọi provider thật | Client không bind vào mock server hoặc test dùng base URL thật | Dùng base URL test và server giả lập; không fallback ra endpoint production |
| Mockito test phải stub cả fluent chain HTTP | Mock sai tầng | Mock port trong unit test; dùng server giả lập cho adapter |
| `verify(port).quoteFor(...)` được hiểu là đã gửi HTTP | Verification chỉ áp dụng trên mock port | Dùng adapter test để xác minh request |
| Test chỉ assert response mà không `server.verify()` | Có thể expectation request chưa được dùng theo cách mong đợi | Gọi `server.verify()` sau Act |
| Fixture response không còn đúng với API | Contract provider thay đổi | Theo dõi OpenAPI/version và cập nhật adapter contract test |

## 11. Quy trình thiết kế test cho phụ thuộc HTTP

1. **Xác định hành vi nghiệp vụ:** Service cần dữ liệu hoặc side effect gì từ hệ thống ngoài?
2. **Tạo port theo ngôn ngữ miền:** Không để interface nghiệp vụ lộ `RestClient`, HTTP status hoặc DTO của provider.
3. **Unit test service bằng Mockito:** Stub phản hồi theo từng kịch bản, assert kết quả và verify tương tác quan trọng.
4. **Test adapter riêng:** Tạo client thật, bind `MockRestServiceServer`, kiểm tra method, URI, header, request body nếu có, status và JSON mapping.
5. **Kiểm tra lỗi có chủ đích:** 4xx/5xx, response rỗng/sai cấu trúc, timeout hoặc network exception theo contract ứng dụng.
6. **Kiểm tra cấu hình production:** Base URL, auth, TLS, timeout, proxy và secret được cấu hình bên ngoài code.
7. **Chọn test tầng ngoài khi cần:** WireMock/MockWebServer cho transport; contract/smoke test có kiểm soát khi cần xác minh với provider.
8. **Giữ verification vừa đủ:** Đừng khóa test service vào cách adapter dựng URL; đừng dùng unit test mock port để tuyên bố HTTP contract đã được kiểm tra.

## 12. Bài tập thực hành

1. **Thay đổi phản hồi port:** Trong unit test, cho `quoteFor("HN", 3)` trả `ShippingQuote(34_000)` và kiểm tra tổng tiền của đơn dưới ngưỡng. Giải thích vì sao không cần Spring context.
2. **Ngưỡng miễn phí:** Viết test `subtotalVnd = 500_000`, không stub port và dùng `verifyNoInteractions(...)`. Điều kiện nào trong hợp đồng làm verification này hợp lý?
3. **Sai URL:** Trong adapter, cố ý đổi `/v1/quotes` thành `/v2/quotes`. Test `MockRestServiceServer` nào phát hiện lỗi? Vì sao unit test Mockito của service không phát hiện?
4. **Sai JSON field:** Thay `feeVnd` thành `shippingFee` trong fixture nhưng không đổi DTO. Xác định kết quả adapter và viết assertion từ chối response thiếu phí.
5. **HTTP 503:** Giữ response `SERVICE_UNAVAILABLE`, kiểm tra adapter chuyển thành `ShippingProviderUnavailableException` và giữ nguyên cause để chẩn đoán.
6. **So sánh mock client với mock server:** Viết một test stub fluent chain của `RestClient`, rồi so sánh phạm vi bảo đảm với test dùng `MockRestServiceServer`.
7. **Chọn WireMock/MockWebServer:** Nếu cần xác minh timeout hoặc retry qua socket, giải thích vì sao server giả lập ở tầng transport phù hợp hơn `MockRestServiceServer`.
8. **Refactor sang provider khác:** Giữ nguyên `ShippingQuotePort`, thay implementation HTTP adapter. Xác định unit test nào không cần thay đổi và adapter test nào cần cập nhật.

### Checklist tự đánh giá

- [ ] Service phụ thuộc vào port nghiệp vụ, không phụ thuộc trực tiếp `RestClient`.
- [ ] Unit test dùng Mockito mock port và không tuyên bố đã kiểm tra HTTP.
- [ ] Adapter test chạy adapter/client thật với HTTP server giả lập.
- [ ] Tôi kiểm tra method, URI/query, header và response mapping.
- [ ] Tôi kiểm tra status lỗi và cách adapter chuyển exception.
- [ ] `MockRestServiceServer` được bind vào đúng builder mà adapter sử dụng.
- [ ] Tôi hiểu adapter test không chứng minh provider thật, DNS, TLS hay credentials production.
- [ ] Tôi không dùng `verify(port)` làm bằng chứng HTTP request đã được gửi.
- [ ] Tôi giữ expected values độc lập và chỉ verify tương tác thuộc hợp đồng.

**Ghi nhớ:** Mock **cổng HTTP ở ranh giới adapter** bằng cách để service phụ thuộc vào một port nghiệp vụ. Trong unit test, Mockito mock port để cô lập service; trong adapter test, dùng `MockRestServiceServer` để chạy HTTP adapter và kiểm tra request/response mà không gọi mạng thật. Đặt đúng test double ở đúng tầng giúp kiểm tra được cả quy tắc nghiệp vụ lẫn HTTP contract mà không làm test phụ thuộc quá mức vào chi tiết triển khai.
