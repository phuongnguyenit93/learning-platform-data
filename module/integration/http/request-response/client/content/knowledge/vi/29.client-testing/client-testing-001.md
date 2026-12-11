# Phân biệt kiểm thử ánh xạ dữ liệu với kiểm thử qua HTTP thật

Một integration service gọi API đối tác để lấy đơn hàng. Bài unit test cho mapper chuyển JSON thành `Order` chạy xanh, nhưng khi deploy, client lại gửi sai đường dẫn, thiếu header `Authorization`, đọc nhầm `Content-Type` hoặc xử lý `404` thành một đơn hàng rỗng. Vấn đề không nằm ở logic mapping mà ở **ranh giới HTTP** — phần mà unit test mapper chưa hề chạm tới.

Ngược lại, một bài test khởi động HTTP server giả, gọi qua socket thật rồi chỉ assert `status == 200` có thể chứng minh request đến được server, nhưng **không chứng minh** phép chuyển từ DTO sang domain đúng về tiền tệ, trạng thái, trường thiếu hay dữ liệu không hợp lệ. Hai loại test giải quyết hai câu hỏi khác nhau và cần bổ sung cho nhau.

Đây là bài thuộc chương **Kiểm thử client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới thiết kế HTTP client tin cậy: URI, header, phương thức, response, xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường bằng JDK `HttpClient`, Spring `RestClient`/`WebClient` cùng những HTTP clients liên quan. `SPECIAL_NOTE` không có yêu cầu bổ sung.

> **Nguyên tắc:** Kiểm thử ánh xạ dữ liệu xác minh **“với input đã được đưa cho mapper, output có đúng không?”**. Kiểm thử qua HTTP thật xác minh **“ứng dụng có gửi/nhận đúng HTTP request/response qua một network stack thực không?”**. Chạy HTTP tới **stub trên loopback** đã là một test qua HTTP thật; không cần gọi Internet hoặc đối tác production.

## 1. Bốn lớp kiểm thử cần phân biệt

| Lớp | System under test | Có mở socket? | Chứng minh chính | Không tự chứng minh |
| --- | --- | --- | --- | --- |
| **Mapping unit test** | Hàm DTO → domain, domain → DTO | Không | Quy tắc mapping, validation, enum, null, number | URI, method, headers, status, timeout |
| **Serialization test** | Jackson `ObjectMapper`/JSON codec | Không | JSON ↔ DTO, tên trường, kiểu dữ liệu, unknown/missing fields | `Content-Type` trên wire, HTTP error handling |
| **Mock HTTP-exchange test** | `RestClient`/`RestTemplate` với `MockRestServiceServer`; mocked `ExchangeFunction` | Thường không | HTTP request được tạo ở mức framework: method, URI, headers, body; response handling | TCP/TLS, actual HTTP parser, network events |
| **Real HTTP socket test** | Client + request factory/connector + local HTTP stub | **Có** | Serialization trên wire, URL encoding, headers, status, body, transport interaction | Hợp đồng đối tác production, route Internet, DNS/TLS thật nếu chỉ test HTTP |

Một lớp thứ năm — **contract test hoặc end-to-end test với đối tác** — cần xác minh rằng chính upstream thật vẫn tuân thủ API contract; nó không phải yêu cầu để mọi PR chạy hàng nghìn calls ra Internet.

### 1.1. Sơ đồ tuyến thực thi

```mermaid
flowchart TB
    S["OrderService"] --> M["OrderMapper"]
    S --> G["PartnerOrderGateway"]
    G --> C["RestClient / WebClient / JDK HttpClient"]
    C --> T["HTTP transport: URI, headers, body, TCP"]
    T --> R["Real partner"]
    U["Mapper unit test"] -. "Chỉ gọi hàm" .-> M
    V["JSON codec test"] -. "JSON <-> DTO" .-> M
    W["Mock exchange test"] -. "Mock framework boundary" .-> C
    X["Local HTTP test"] -. "Socket tới stub" .-> T
    Y["Contract/E2E test"] -. "Approved test environment" .-> R
```

Một bài test có tên `integrationTest` chưa chắc dùng network thật. **Phân loại theo thực tế I/O**: có TCP connection tới listening test server không, hay HTTP exchange được chặn trước transport?

### 1.2. Ma trận lỗi cần phân biệt

| Lỗi quan sát | Mapping unit test | Serialization test | Mock exchange test | Real socket test |
| --- | --- | --- | --- | --- |
| `"PAID"` ánh xạ nhầm thành `CANCELLED` | Có | Không nhất thiết | Có nếu assert domain sâu | Có nếu assert domain sâu |
| `total` dùng `double` gây mất độ chính xác | Có thể | Có | Có thể | Có thể |
| JSON field `order_id` không khớp `orderId` | Không nếu đưa DTO sẵn | **Có** | Có nếu dùng converter thật | **Có** |
| GET gửi nhầm POST | Không | Không | **Có** | **Có** |
| Query parameter bị double-encode | Không | Không | Có thể | **Có ở actual transport** |
| Thiếu Bearer header | Không | Không | **Có** | **Có** |
| JSON parse thất bại vì Content-Type không hợp lệ | Không | Không | Tùy mock/framework converter | **Có** |
| `404` bị map sai | Không | Không | **Có** | **Có** |
| Socket reset, connect refused, read timeout | Không | Không | Không mô phỏng I/O thật | **Có thể mô phỏng** |
| TLS hostname verification, proxy CONNECT | Không | Không | Không | Cần HTTPS/proxy test stub đúng |
| Hợp đồng upstream đã thay đổi | Không chắc | Chỉ nếu fixture được cập nhật | Chỉ nếu fixture được cập nhật | Chỉ nếu stub phản ánh contract mới |

## 2. Thiết kế ví dụ xuyên suốt: API đơn hàng

Giả định đối tác trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord-42",
  "state": "PAID",
  "amount": "125.50",
  "currency": "VND",
  "buyer_id": "buyer-7"
}
```

Contract minh họa:

- `GET /v1/orders/{id}` trả `200` và JSON khi tìm thấy.
- `404` nghĩa là không tìm thấy hoặc không nhìn thấy tài nguyên theo contract của partner.
- `429` có thể kèm `Retry-After`.
- `503` nghĩa là upstream tạm không sẵn sàng.
- `Authorization: Bearer <token>` phải được gắn đúng origin.
- `Accept: application/json` và `Content-Type` phải được xử lý phù hợp.
- Dữ liệu tiền tệ không đi qua `float`/`double` nếu cần chính xác.

Từ ví dụ này sẽ viết **mapping test trước**, rồi tạo request qua Spring client và local HTTP server để chứng minh toàn bộ đường truyền tới socket.

### 2.1. DTO theo wire contract và domain model

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;
import java.util.Objects;

@JsonIgnoreProperties(ignoreUnknown = true)
public record PartnerOrderDto(
    String id,
    String state,
    BigDecimal amount,
    String currency,
    @JsonProperty("buyer_id") String buyerId
) {}

public enum OrderStatus {
    CREATED, PAID, CANCELLED
}

public record Money(BigDecimal amount, String currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (currency.isBlank()) {
            throw new IllegalArgumentException("Empty currency");
        }
    }
}

public record Order(
    String id, OrderStatus status, Money total, String buyerId
) {}
```

Các type trên được trình bày như các tệp Java riêng khi đưa vào dự án (mỗi `public` top-level type nằm trong file cùng tên). `@JsonIgnoreProperties` cho phép phía đối tác thêm field không ảnh hưởng consumer nếu contract cho phép. `@JsonProperty("buyer_id")` làm rõ tên wire field; không giả định Jackson `snake_case` được bật toàn cục.

### 2.2. Mapping rule tách khỏi HTTP client

```java
import java.util.Locale;
import java.util.Objects;

public final class PartnerOrderMapper {
    public Order toDomain(PartnerOrderDto dto) {
        Objects.requireNonNull(dto, "dto");
        String id = requireText(dto.id(), "id");
        String buyer = requireText(dto.buyerId(), "buyer_id");
        String currency = requireText(dto.currency(), "currency")
            .toUpperCase(Locale.ROOT);
        if (!currency.equals("VND") && !currency.equals("USD")) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        if (dto.amount() == null) {
            throw new IllegalArgumentException("Missing amount");
        }

        OrderStatus status = switch (requireText(dto.state(), "state")) {
            case "CREATED" -> OrderStatus.CREATED;
            case "PAID" -> OrderStatus.PAID;
            case "CANCELLED" -> OrderStatus.CANCELLED;
            default -> throw new IllegalArgumentException(
                "Unknown partner order state");
        };
        return new Order(
            id, status, new Money(dto.amount(), currency), buyer);
    }

    private static String requireText(String raw, String field) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return raw.trim();
    }
}
```

Mapping rule minh họa đặt ở class thuần Java: không biết URL, `RestClient`, `HttpHeaders` hay HTTP status. Quyết định reject unknown `state` giúp phát hiện contract drift thay vì âm thầm gán default status sai; nếu nghiệp vụ có `UNKNOWN` sentinel, hãy định nghĩa contract rõ.

## 3. Mapping unit test: chạy nhanh, chính xác, không cần Spring context

### 3.1. Trường hợp dữ liệu hợp lệ

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PartnerOrderMapperTest {
    private final PartnerOrderMapper mapper = new PartnerOrderMapper();

    @Test
    void convertsPaidOrderAndPreservesDecimalAmount() {
        PartnerOrderDto wire = new PartnerOrderDto(
            "ord-42", "PAID", new BigDecimal("125.50"),
            "vnd", "buyer-7");

        Order result = mapper.toDomain(wire);

        assertEquals("ord-42", result.id());
        assertEquals(OrderStatus.PAID, result.status());
        assertEquals(new BigDecimal("125.50"), result.total().amount());
        assertEquals("VND", result.total().currency());
        assertEquals("buyer-7", result.buyerId());
    }

    @Test
    void rejectsUnknownStateInsteadOfMisclassifyingOrder() {
        PartnerOrderDto wire = new PartnerOrderDto(
            "ord-42", "PARTIALLY_REFUNDED",
            new BigDecimal("125.50"), "VND", "buyer-7");

        assertThrows(IllegalArgumentException.class,
            () -> mapper.toDomain(wire));
    }

    @Test
    void rejectsMissingAmountAndNegativeMoney() {
        assertThrows(IllegalArgumentException.class,
            () -> mapper.toDomain(new PartnerOrderDto(
                "ord-42", "PAID", null, "VND", "buyer-7")));
        assertThrows(IllegalArgumentException.class,
            () -> mapper.toDomain(new PartnerOrderDto(
                "ord-42", "PAID", new BigDecimal("-1.00"),
                "VND", "buyer-7")));
    }
}
```

Ba test này không có `@SpringBootTest`, không có server, network hoặc external dependencies. Khi mapper là class thuần Java, việc dùng mocking framework để tạo `PartnerOrderDto` thường làm test khó hiểu hơn; tạo đối tượng thật trực tiếp.

### 3.2. Chọn assertion đúng

Kiểm tra các giá trị domain thật sự quan trọng: trạng thái, số tiền, đơn vị tiền, ID, null handling, các invariant. Không chỉ dùng `assertNotNull(result)`; nó cho phép sai mapping đi qua. Khi kiểm tra `BigDecimal`, hiểu rằng `equals` xét cả scale (`125.50` khác `125.5` về equals); nếu nghiệp vụ chỉ cần numeric equality, dùng `compareTo` hoặc matcher phù hợp. Trong ví dụ, giữ đúng scale từ input là một phần contract nên `equals` có chủ ý.

### 3.3. Mapping test *không* chứng minh gì?

`PartnerOrderMapperTest` không phát hiện được:

- Jackson không deserialize được `buyer_id`.
- Server trả `text/plain` nhưng application mong JSON.
- Client gửi nhầm `/v1/order/42` thay vì `/v1/orders/42`.
- Query `include=items` bị thiếu hoặc encode sai.
- Authorization token không được attach.
- `404`/`429`/`503` bị nuốt hoặc map sai exception.
- Connect/read timeout, connection reset, TLS errors, redirect behavior.

Đó là những lỗi của **HTTP contract, serialization codec và client transport**. Viết thêm các test ở lớp phù hợp, không ép mapper phải phụ trách network.

## 4. JSON codec test: cấp độ trung gian thường bị bỏ quên

Kiểm thử JSON serialization/deserialization kiểm tra JSON thật nhưng **vẫn không mở HTTP connection**. Nó khác mapping test vì Jackson có thể dùng naming strategy, annotations, custom modules, number coercion hoặc date/time formats.

### 4.1. JSON ↔ DTO với Jackson

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PartnerOrderJsonTest {
    private final ObjectMapper json = new ObjectMapper();

    @Test
    void readsWireNameBuyerIdAndUnknownField() throws Exception {
        String payload = """
            {
              "id": "ord-42",
              "state": "PAID",
              "amount": "125.50",
              "currency": "VND",
              "buyer_id": "buyer-7",
              "future_field": "ignored"
            }
            """;

        PartnerOrderDto dto =
            json.readValue(payload, PartnerOrderDto.class);

        assertEquals("buyer-7", dto.buyerId());
        assertEquals("PAID", dto.state());
        assertEquals(new BigDecimal("125.50"), dto.amount());
    }

    @Test
    void missingRequiredDomainFieldFailsAtMappingBoundary()
            throws Exception {
        String payload = """
            {"id":"ord-42","state":"PAID","currency":"VND",
             "buyer_id":"buyer-7"}
            """;

        PartnerOrderDto dto =
            json.readValue(payload, PartnerOrderDto.class);

        assertThrows(IllegalArgumentException.class,
            () -> new PartnerOrderMapper().toDomain(dto));
    }
}
```

**Hai lớp phải được phân biệt:** Jackson có thể deserialize được payload thiếu `amount` thành DTO với field `null`; mapper mới thực thi validation nghiệp vụ. Ngược lại, JSON malformed có thể thất bại ở Jackson trước khi mapper được gọi. Không gọi cả hai tình huống là “mapping error” rồi chỉ kiểm tra một loại exception.

Trong Spring Boot, ObjectMapper/codec có thể được customize (module Java Time, naming strategy, deserialization features). Unit test dùng `new ObjectMapper()` không chứng minh configuration của Boot; nếu mapping phụ thuộc các settings đó, viết thêm test dùng `ObjectMapper` từ Spring context hoặc dùng HTTP exchange test với converter thực.

### 4.2. Chọn fixture nào?

Fixture JSON nên đại diện **hợp đồng wire** mà đối tác đã tài liệu hóa, bao gồm:

| Trường hợp | Mục tiêu |
| --- | --- |
| Body đầy đủ, đúng kiểu | Golden path |
| Unknown field mới | Forward compatibility, nếu client cho phép |
| Thiếu field bắt buộc | Phân biệt parse thành DTO và domain validation |
| `null`, chuỗi rỗng, whitespace | Validation policy |
| Decimal rất lớn, thập phân chính xác | Không mất precision |
| State/enum chưa biết | Phát hiện contract drift |
| UTF-8/Unicode | Không hỏng tên/địa chỉ |
| Date/time và timezone | ISO-8601, offset, UTC, DST (nếu model có timestamp) |
| Array rỗng/lớn | Giới hạn body, allocation, parsing |
| Invalid JSON | Decode error riêng với HTTP error |

Nếu fixture được tạo bằng `ObjectMapper.writeValueAsString(dto)` của chính code production rồi dùng lại để test `readValue`, hai bên có thể cùng sai naming convention mà test vẫn xanh. Ít nhất một fixture nên là **payload độc lập** được lấy từ API contract đã kiểm duyệt, không tự sinh từ code đang được test.

## 5. Đưa mapping vào HTTP adapter: tách trách nhiệm rõ ràng

Trong một thiết kế dễ kiểm thử, HTTP adapter chịu trách nhiệm:

1. Chọn origin/URI/method/query.
2. Gắn headers đúng scope (ví dụ `Accept`, Bearer token).
3. Gửi request bằng transport đã cấu hình timeout/redirect/proxy.
4. Phân loại HTTP status và network errors.
5. Deserialize JSON thành partner DTO.
6. Gọi mapper để chuyển DTO sang domain.

Mapper **không gọi network** và HTTP adapter **không tự triển khai logic nghiệp vụ phức tạp bằng chuỗi if/else rải rác**. Hai thành phần có thể kiểm thử riêng, sau đó kiểm thử đường tích hợp.

### 5.1. Ví dụ RestClient gateway hoàn chỉnh

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import java.util.Objects;

@FunctionalInterface
public interface OrdersTokenProvider {
    String accessToken();
}

public final class PartnerOrdersHttpGateway {
    private final RestClient http;
    private final PartnerOrderMapper mapper;
    private final OrdersTokenProvider tokens;

    public PartnerOrdersHttpGateway(
            RestClient http,
            PartnerOrderMapper mapper,
            OrdersTokenProvider tokens) {
        this.http = Objects.requireNonNull(http);
        this.mapper = Objects.requireNonNull(mapper);
        this.tokens = Objects.requireNonNull(tokens);
    }

    public Order fetch(String orderId) {
        PartnerOrderDto dto = http.get()
            .uri(builder -> builder
                .path("/v1/orders/{id}")
                .queryParam("expand", "items")
                .build(orderId))
            .accept(MediaType.APPLICATION_JSON)
            .headers(headers ->
                headers.setBearerAuth(tokens.accessToken()))
            .retrieve()
            .body(PartnerOrderDto.class);

        if (dto == null) {
            throw new IllegalStateException(
                "Partner returned no order representation");
        }
        return mapper.toDomain(dto);
    }
}
```

`OrdersTokenProvider` và `PartnerOrdersHttpGateway` nên đặt ở các tệp Java riêng theo quy tắc top-level `public` class. Ví dụ dùng token provider đã được scope cho partner và **không** lấy Bearer token từ raw user input. Trong production, gắn token theo principal/audience, sử dụng HTTPS, redirect policy an toàn, deadline hữu hạn và xử lý lỗi theo contract.

`RestClient.retrieve()` mặc định ném `RestClientResponseException` cho các HTTP error status theo cấu hình mặc định của Spring, không gọi mapper để tạo domain DTO. Lỗi transport có thể được wrap thành `ResourceAccessException` hoặc exception liên quan. Tùy cách `onStatus`/interceptors được cấu hình, behavior khác đi; test phải dựa trên config thực.

### 5.2. Ranh giới dễ nhầm

| Chặng | Loại lỗi | Test phù hợp |
| --- | --- | --- |
| DTO hợp lệ → domain sai | Mapper logic | Unit mapper |
| JSON field sai tên, date format sai | Codec | JSON test và HTTP integration |
| HTTP `Content-Type` sai | Converter/content negotiation | HTTP mock exchange hoặc socket |
| `Authorization` không gắn vào GET | Request construction | Mock exchange + socket |
| `404` bị convert thành domain rỗng | Status/error handling | Mock exchange + socket |
| DNS/TCP/TLS lỗi | Transport/network | Real socket/TLS/network fault test |
| Đối tác thật đổi contract | Upstream contract | Contract tests và approved external test |

## 6. MockRestServiceServer: test HTTP contract trong Spring, không mở socket

`MockRestServiceServer` (Spring Test) bind với `RestClient.Builder` hoặc `RestTemplate`, chặn request ở tầng request factory. Nó cho phép assert method, URL, headers và body, tạo response giả với status/content type tương ứng — **không cần TCP listener**. Đây là một test rất hữu ích cho client behavior, nhưng không nên gọi là network integration test.

### 6.1. JUnit test với RestClient.Builder và mock exchange

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class OrdersGatewayMockExchangeTest {
    @Test
    void constructsGetRequestAndMapsResponseWithoutNetwork() {
        RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.partner.example");

        MockRestServiceServer mockHttp =
            MockRestServiceServer.bindTo(builder).build();

        mockHttp.expect(requestTo(
                "https://orders.partner.example"
                    + "/v1/orders/ord-42?expand=items"))
            .andExpect(method(HttpMethod.GET))
            .andExpect(header(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE))
            .andExpect(header(
                HttpHeaders.AUTHORIZATION, "Bearer test-token"))
            .andRespond(withSuccess(
                """
                {"id":"ord-42","state":"PAID","amount":"125.50",
                 "currency":"VND","buyer_id":"buyer-7"}
                """,
                MediaType.APPLICATION_JSON));

        PartnerOrdersHttpGateway gateway =
            new PartnerOrdersHttpGateway(
                builder.build(),
                new PartnerOrderMapper(),
                () -> "test-token");

        Order result = gateway.fetch("ord-42");

        assertEquals("ord-42", result.id());
        assertEquals(OrderStatus.PAID, result.status());
        assertEquals("buyer-7", result.buyerId());
        mockHttp.verify();
    }
}
```

Test này có thể phát hiện lỗi URI, method, `Accept`, `Authorization`, body JSON và mapping khi chạy qua converter Spring. Nhưng `MockRestServiceServer` **không chứng minh** DNS resolution, TCP connection, TLS handshake, proxy, connection pool, actual HTTP/1.1 serialization hay response streaming.

Nếu REST client được tạo bằng builder rồi mock binding xảy ra **sau** khi `build()`, mock server có thể không gắn vào instance bạn muốn test. Hãy bind vào builder trước khi build, hoặc dùng configuration pattern được Spring Test hỗ trợ.

### 6.2. Mock HTTP response status, khác mapper exception

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

class OrdersGatewayHttpErrorTest {
    @Test
    void maps404AsHttpErrorBeforeDomainMapping() {
        RestClient.Builder builder =
            RestClient.builder().baseUrl(
                "https://orders.partner.example");
        MockRestServiceServer mockHttp =
            MockRestServiceServer.bindTo(builder).build();

        mockHttp.expect(requestTo(
                "https://orders.partner.example"
                    + "/v1/orders/missing?expand=items"))
            .andRespond(withStatus(HttpStatus.NOT_FOUND));

        PartnerOrdersHttpGateway gateway =
            new PartnerOrdersHttpGateway(
                builder.build(),
                new PartnerOrderMapper(),
                () -> "test-token");

        RestClientResponseException ex = assertThrows(
            RestClientResponseException.class,
            () -> gateway.fetch("missing"));

        assertEquals(404, ex.getStatusCode().value());
        mockHttp.verify();
    }
}
```

`404` ở đây được test bằng HTTP response status, không bằng cách tự tạo `new PartnerOrderDto(...)` rỗng rồi cho mapper ném lỗi. Hai failure modes khác nhau; nếu adapter ánh xạ `404` thành domain `OrderNotFoundException`, test exception type đó nhưng vẫn dựng **HTTP 404 response** ở boundary.

### 6.3. @RestClientTest và Spring Boot test slice

Trong ứng dụng Spring Boot 3.2+, `@RestClientTest` có thể cấu hình test slice cho REST client adapter và hỗ trợ `MockRestServiceServer` thông qua Spring test auto-configuration. Hữu ích khi muốn dùng **ObjectMapper, converters, interceptors và builder customizers của Spring Boot context**, thay vì tự tạo `RestClient.builder()` hoàn toàn độc lập.

Tuy nhiên, dù test có `@RestClientTest` hay `@SpringBootTest`, nếu `MockRestServiceServer` đã chặn request ở request factory thì **vẫn không có HTTP wire exchange thực**. Tên annotation hoặc số beans khởi động không quyết định test có mở socket hay không.

Trong một Spring Boot test slice, hãy đảm bảo URL của partner được override sang một endpoint fake, credentials là test credentials, và không có client bean nào lặng lẽ gọi Internet do khác builder/qualifier.

## 7. MockWebServer: local HTTP server thật, request đi qua socket thật

`MockWebServer` của OkHttp cung cấp listening HTTP server trong process test. Nó trả response đã enqueue và ghi lại request thực tế dưới dạng `RecordedRequest`. Khi `RestClient` gọi `http://127.0.0.1:<ephemeral-port>`, nó thực hiện I/O qua **network transport thật**, dù toàn bộ đều nằm trên loopback.

Điểm cần phân biệt:

- **Thật:** socket, HTTP request line, headers, body encoding, status, response parsing, connector/request factory, một phần timeout behavior.
- **Giả lập:** nội dung response và hành vi remote server do test quyết định, không phải partner production.
- **Chưa chắc được test:** TLS, proxy, DNS thật, HTTP/2, connection pool saturation hoặc cloud network path nếu chỉ dùng một HTTP/1.1 loopback server.

### 7.1. Maven dependencies minh họa

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Đây là ví dụ sử dụng API `MockWebServer` kiểu OkHttp 4.x; hãy dùng version tương thích với BOM/build và codebase. Không thêm HTTP testing libraries vào production classpath chỉ vì cần test local server. Với WebClient, cần reactive dependencies tương ứng và `reactor-test` (thường từ starter-test/được thêm rõ theo project); xem phần 9.

### 7.2. Test gửi GET qua RestClient tới socket thật

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class OrdersGatewayRealHttpTest {
    @Test
    void sendsGetAndReadsJsonThroughRealHttpSocket()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"id":"ord-42","state":"PAID","amount":"125.50",
                 "currency":"VND","buyer_id":"buyer-7"}
                """));
        upstream.start();

        try {
            RestClient client = RestClient.builder()
                .baseUrl(upstream.url("/").toString())
                .build();
            PartnerOrdersHttpGateway gateway =
                new PartnerOrdersHttpGateway(
                    client,
                    new PartnerOrderMapper(),
                    () -> "wire-test-token");

            Order result = gateway.fetch("ord-42");

            assertEquals("ord-42", result.id());
            assertEquals(OrderStatus.PAID, result.status());
            assertEquals(0,
                result.total().amount()
                    .compareTo(new java.math.BigDecimal("125.50")));

            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent, "Expected HTTP request at test server");
            assertEquals("GET", sent.getMethod());
            assertEquals(
                "/v1/orders/ord-42?expand=items", sent.getPath());
            assertEquals("Bearer wire-test-token",
                sent.getHeader("Authorization"));
            assertEquals("application/json",
                sent.getHeader("Accept"));
            assertEquals(1, upstream.getRequestCount());
        } finally {
            upstream.shutdown();
        }
    }
}
```

Khác với `MockRestServiceServer`, bài test này sẽ fail nếu client không mở được TCP connection đến local stub hoặc transport gửi request-target sai. Nó cũng kiểm chứng JSON body đi qua converter thật. Song `RestClient.builder()` ở đây là Framework builder; nếu muốn kiểm tra customizations của Spring Boot, hãy inject builder từ context rồi thay `baseUrl` sang MockWebServer, không thay luôn builder bằng static builder.

**Không assert full raw request headers theo thứ tự byte**: HTTP headers không có thứ tự nghiệp vụ, transport có thể tự thêm `Host`, `User-Agent`, `Content-Length` và encoding headers. Chỉ assert các fields trong contract.

### 7.3. Test POST serialization trên wire, không so sánh JSON bằng chuỗi

```java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CreateOrderRequest(BigDecimal amount, String currency) {}

class OrderPostWireTest {
    @Test
    void serializesPostBodyAndContentTypeOverHttp()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse().setResponseCode(201));
        upstream.start();

        try {
            RestClient client = RestClient.builder()
                .baseUrl(upstream.url("/").toString())
                .build();

            var response = client.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .body(new CreateOrderRequest(
                    new BigDecimal("12.50"), "VND"))
                .retrieve()
                .toBodilessEntity();

            assertEquals(HttpStatus.CREATED, response.getStatusCode());
            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("POST", sent.getMethod());
            assertEquals("/v1/orders", sent.getPath());
            assertTrue(sent.getHeader("Content-Type")
                .startsWith("application/json"));

            JsonNode body = new ObjectMapper().readTree(
                sent.getBody().readUtf8());
            assertEquals("VND", body.get("currency").asText());
            assertEquals(0, body.get("amount")
                .decimalValue().compareTo(
                    new BigDecimal("12.50")));
        } finally {
            upstream.shutdown();
        }
    }
}
```

JSON object member order không có ý nghĩa; so sánh chuỗi `{"amount":12.50,"currency":"VND"}` có thể tạo false negative khi serializer đổi thứ tự properties, whitespace hoặc cách biểu diễn số. Parse JSON thành tree hoặc DTO rồi assert các trường quan trọng.

Với body có stream lớn, multipart, gzip hoặc chunked transfer, cần thêm test tương ứng; test POST JSON đơn giản chưa đại diện mọi body publisher.

## 8. Khi nào cần WireMock, khi nào MockWebServer là đủ?

`MockWebServer` phù hợp cho test với request/response tuần tự, assert `RecordedRequest` và fault injection ở mức TCP. `WireMock` phù hợp khi cần matching rules theo URL, header, body, scenarios/stateful stubs, response templating và HTTP proxy/recording theo phiên bản/tính năng được cấu hình.

| Tiêu chí | MockRestServiceServer | MockWebServer | WireMock |
| --- | --- | --- | --- |
| Mở HTTP socket thật | Không | Có | Có khi chạy server |
| Tích hợp Spring RestClient/RestTemplate | Trực tiếp qua request factory | Qua URL localhost | Qua URL localhost |
| Assert request URI/method/headers | Có | Có qua RecordedRequest | Có qua request verification |
| Assert body JSON cấu trúc | Có matcher | Có thể parse RecordedRequest | Có JSON matchers |
| Complex stubs/scenarios | Hạn chế | Queue/Dispatcher tự viết | Hỗ trợ matching, scenarios |
| Fault injection mạng thấp | Không tái hiện socket thực | SocketPolicy/response delays | Tùy khả năng/version |
| Test TLS, port, transport | Không | Có với HTTPS config | Có với HTTPS config |
| Kiểm tra contract upstream production | Không tự | Không tự | Không tự |

**Lựa chọn theo mục đích**, không phải theo công cụ “xịn” hơn. Một mapper unit test nên không cần cả ba; một bài test DNS/TLS phải đi qua network stack tương ứng; một bài contract test còn cần hợp đồng độc lập.

### 8.1. Tránh phụ thuộc vào thứ tự request nếu concurrency không cố định

`MockWebServer.enqueue(...)` hoạt động tốt với luồng request tuần tự được dự đoán trước. Nếu HTTP client chạy nhiều calls song song, thứ tự arrival có thể khác nhau do scheduling. Khi đó:

- Dùng `Dispatcher` phân tuyến response theo path/method đã kiểm soát.
- Assert tập requests, số attempts và request IDs thay vì thứ tự thread.
- Không dựa vào `Thread.sleep` để mong request A tới trước request B.
- Giới hạn số requests; đặt timeout cho `takeRequest` để test không treo vô hạn.

Đối với WireMock, matching ưu tiên và scenario state cũng cần deterministic; đừng tạo stubs có nhiều matchers trùng nhau mà thứ tự chọn bất định.

## 9. WebClient: HTTP thật qua Reactor Netty, không chỉ StepVerifier trên Mono giả

`WebClient` là reactive facade; có thể dùng `MockWebServer` để xác minh request thực sự được gửi khi subscription xảy ra. `StepVerifier` kiểm thử tín hiệu của `Mono`/`Flux`, nhưng **StepVerifier một mình không chứng minh network**: nếu `Mono.just(dto)` được tạo bởi mock, đó vẫn là test không có HTTP.

### 9.1. Test WebClient với server socket local

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveOrdersRealHttpTest {
    @Test
    void subscribesAndFetchesThroughActualHttpTransport()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"id":"ord-42","state":"PAID","amount":"125.50",
                 "currency":"VND","buyer_id":"buyer-7"}
                """));
        upstream.start();

        try {
            WebClient web = WebClient.builder()
                .baseUrl(upstream.url("/").toString())
                .build();
            PartnerOrderMapper mapper = new PartnerOrderMapper();

            Mono<Order> operation = web.get()
                .uri("/v1/orders/{id}", "ord-42")
                .accept(MediaType.APPLICATION_JSON)
                .header("Authorization", "Bearer test-token")
                .retrieve()
                .bodyToMono(PartnerOrderDto.class)
                .map(mapper::toDomain);

            // Chưa subscribe => operation chỉ là publisher description.
            assertEquals(0, upstream.getRequestCount());

            StepVerifier.create(operation)
                .assertNext(order -> {
                    assertEquals("ord-42", order.id());
                    assertEquals(OrderStatus.PAID, order.status());
                })
                .expectComplete()
                .verify(Duration.ofSeconds(5));

            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("GET", sent.getMethod());
            assertEquals("/v1/orders/ord-42", sent.getPath());
            assertEquals("Bearer test-token",
                sent.getHeader("Authorization"));
            assertEquals(1, upstream.getRequestCount());
        } finally {
            upstream.shutdown();
        }
    }
}
```

Test này kiểm tra reactive subscription, codec và HTTP transport qua local socket. Cần `spring-boot-starter-webflux` (hoặc Spring WebFlux + Reactor Netty) và `reactor-test` trong test scope. Nếu dùng `WebClient.builder()` thuần Framework, bài test chưa chứng minh customizers/`ObservationRegistry` do Boot quản lý; với integration test Boot, inject `WebClient.Builder` từ context và cấu hình local base URL.

### 9.2. Test lỗi HTTP `503` khác lỗi decode

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.test.StepVerifier;

// Giả sử upstream đã enqueue HTTP 503 trước đó.
StepVerifier.create(web.get()
        .uri("/v1/orders/{id}", "ord-42")
        .retrieve()
        .bodyToMono(PartnerOrderDto.class))
    .expectErrorSatisfies(error -> {
        assertInstanceOf(WebClientResponseException.class, error);
        WebClientResponseException http =
            (WebClientResponseException) error;
        assertEquals(503, http.getStatusCode().value());
    })
    .verify(Duration.ofSeconds(5));
```

Đoạn trên là **mảnh ghép test** dùng `web` đã được dựng và upstream đã được enqueue `503` ở setup; nó không phải một JUnit test class độc lập. Với body `200` nhưng JSON sai, lỗi thường phát sinh ở codec, không phải `WebClientResponseException` 503; hãy tạo hai test tách biệt và assert exception category phù hợp.

### 9.3. Cancellation và backpressure

`WebClient` supports cancellation, nhưng `cancel()` có dừng một network operation đang chạy hay đã nhận response không còn phụ thuộc connector, lifecycle và subscriber. Khi test:

1. Stub giữ response body chưa hoàn tất hoặc gửi stream nhiều chunks.
2. Subscribe, nhận một phần dữ liệu.
3. Cancel subscription.
4. Xác minh không phát thêm signals và resource được giải phóng theo transport.

Đừng khẳng định `dispose()` hay `cancel()` luôn tương đương TCP socket close lập tức; HTTP/2 multiplexing có thể hủy stream mà vẫn giữ connection. Test bằng metrics của pool/stream và hành vi ứng dụng thay vì chỉ assert một loại exception.

## 10. JDK HttpClient: network test vẫn dùng chung một server stub

Không bắt buộc dùng Spring để test HTTP thật. Java 17 `java.net.http.HttpClient` có thể gửi request tới `MockWebServer` trên loopback rồi assert `RecordedRequest`.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class JdkHttpClientRealHttpTest {
    @Test
    void sendsGetWithExpectedHeaderAndStatus()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"ord-42\"}"));
        upstream.start();

        try {
            HttpClient http = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

            HttpRequest request = HttpRequest.newBuilder(
                    upstream.url("/v1/orders/ord-42").uri())
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer wire-test-token")
                .GET()
                .build();

            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertTrue(response.body().contains("ord-42"));

            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("/v1/orders/ord-42", sent.getPath());
            assertEquals("Bearer wire-test-token",
                sent.getHeader("Authorization"));
        } finally {
            upstream.shutdown();
        }
    }
}
```

JDK `HttpClient` không tự deserialize JSON thành domain DTO; `BodyHandlers.ofString()` chỉ trả chuỗi. Nếu adapter dùng Jackson để parse, hãy kiểm tra bước đó riêng hoặc qua test của adapter; không coi `contains("ord-42")` là kiểm chứng JSON mapping.

### 10.1. Vì sao không dùng real partner cho tất cả unit tests?

Khi test gọi Internet/partner staging trực tiếp:

- DNS, network ACL, proxy, certificate và rate limit có thể làm test không ổn định.
- Dữ liệu thay đổi, trạng thái tài khoản/token hết hạn.
- Side-effect của POST/PUT/DELETE có thể làm bẩn môi trường.
- Test khó tái tạo lỗi hiếm như reset ngay sau khi request body gửi xong.
- Chạy song song CI có thể tăng chi phí hoặc vượt quota.

Local server stub cho phép test **transport behavior mà không phụ thuộc tính sẵn sàng của đối tác**. Các bài contract/E2E nên tách thành suite riêng, dùng tài khoản thử nghiệm và có owner/rate budget rõ.

## 11. Trạng thái HTTP và JSON phải được test qua đúng ranh giới

Một anti-pattern thường gặp:

```java
// Không phải test xử lý HTTP 404:
PartnerOrderDto dto = new PartnerOrderDto(
    null, null, null, null, null);
assertThrows(IllegalArgumentException.class,
    () -> mapper.toDomain(dto));
```

Code trên chỉ kiểm tra DTO không hợp lệ. Để kiểm tra HTTP `404`, cần:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"about:blank","title":"Not Found","status":404}
```

rồi cho **client thực sự đọc response này** qua `MockRestServiceServer` hoặc `MockWebServer`. Chỉ khi status handling đã thực thi mới có thể assert domain `NotFound` hoặc `RestClientResponseException` phù hợp contract.

### 11.1. Bốn loại lỗi thường bị trộn

| Loại | Input gây lỗi | Exception/tín hiệu có thể có | Test đúng |
| --- | --- | --- | --- |
| HTTP status error | Response `404/429/503` | `RestClientResponseException` / `WebClientResponseException` hoặc domain mapped error | Server stub trả status |
| JSON decoder error | Response `200`, body invalid JSON | Jackson/codec exception, có thể được wrap | Server stub trả invalid body + `application/json` |
| Domain validation error | JSON hợp lệ nhưng state unknown/amount null | `IllegalArgumentException` hoặc custom mapper error | Pure mapper test, hoặc HTTP integration end-to-end |
| Transport error | No response, TCP refused/timeout/TLS fail | `IOException`, `ResourceAccessException`, `WebClientRequestException` tùy transport | Real-socket fault setup |

Đừng ép mọi lỗi thành `500` hoặc chỉ assert `Exception.class`: test dễ xanh mà phân loại sai, ảnh hưởng retry và monitoring.

### 11.2. Content-Type và body semantics

Một response `200` có `Content-Type: text/plain` nhưng body nhìn giống JSON không đồng nghĩa Spring converter bắt buộc deserialize thành DTO. Khi dựng stub, hãy kiểm tra các trường hợp:

- `application/json` chính xác.
- `application/problem+json` cho error response theo contract.
- Thiếu `Content-Type`.
- `text/plain` dù body có vẻ JSON.
- `204 No Content` hoặc `HEAD` không có body.
- Empty body `200` so với JSON literal `null`.
- Truncated/malformed UTF-8 hoặc body length sai.

**Không tùy tiện ép JSON parse** nếu server báo Content-Type khác mà contract không cho phép; điều đó có thể che dấu drift/hành vi không mong đợi của upstream.

### 11.3. Header case, repeated headers và redirect

HTTP header names không phân biệt hoa thường. `Set-Cookie` có thể xuất hiện nhiều lần và không được ghép bừa bằng dấu phẩy; `Retry-After` có thể là delta-seconds hoặc HTTP-date; `Location` có thể tương đối hoặc đổi origin.

HTTP socket test giúp kiểm tra adapter nhìn thấy đúng headers, nhưng security rules vẫn phải được thiết kế rõ: không copy Bearer token/Cookie sang origin lạ khi redirect. Với client mang credential, nên tắt automatic redirect rồi test target validation từng hop.

## 12. Test timeout, retry và network faults: không thể thay bằng mapper test

Một mapper unit test chạy trong vài microseconds không thể tái hiện connect timeout hay socket reset. Để kiểm thử network behavior, cần kiểm soát **server behavior và client timeout policy** qua transport thật hoặc network fault proxy phù hợp.

### 12.1. Các tình huống nên kiểm thử

| Kịch bản | Cách dựng bằng stub | Assertion |
| --- | --- | --- |
| Connection refused | Kết nối tới port local không có listener theo setup kiểm soát | Có transport error, không tự gán HTTP status |
| Delay trước response headers | `MockResponse.setHeadersDelay(...)` | Overall/request deadline và exception phù hợp |
| Delay body sau headers | `setBodyDelay(...)`, streaming/throttle | Read/body deadline, không giữ resource mãi |
| Socket disconnect trước request | `SocketPolicy.DISCONNECT_AT_START` | Transport error, không biến thành `404` |
| Disconnect sau khi request gửi body | SocketPolicy/dispatcher phù hợp | Outcome của mutation có thể không xác định; không retry bừa |
| HTTP `429` + `Retry-After` | Enqueue 429 rồi 200 | Retry được quyết định bởi policy, không tự động mọi method |
| HTTP `503` rồi `200` | Enqueue status theo thứ tự | Bounded attempts, backoff và final outcome |
| HTTP `404` | Enqueue 404 | Không retry 404 theo policy nếu không có lý do |
| Oversized response | Large body/stream | Body-size cap và cleanup |
| Slow chunked stream | Throttle body | Streaming resource/cancellation |
| Redirect HTTPS → HTTP | HTTPS stub + HTTP target | Chặn downgrade/credential leak |

`SocketPolicy` và các delay APIs phụ thuộc phiên bản MockWebServer; test chỉ nên dùng behavior mà transport/MockWebServer version thực sự hỗ trợ. Không khẳng định một test với `setHeadersDelay` đã kiểm tra **connect timeout**: TCP connection có thể được thiết lập thành công từ trước, rồi client chỉ chờ response headers.

### 12.2. JDK HttpClient request timeout so với connect timeout

```java
HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(1))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest req = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();
```

`connectTimeout` giới hạn giai đoạn thiết lập kết nối (khi áp dụng); `HttpRequest.timeout` giới hạn request theo JDK semantics. Một local MockWebServer chậm trả headers thường thích hợp kiểm tra request timeout, **không phải chứng minh connect timeout**. Muốn test connect timeout đáng tin cậy cần controlled network path/proxy hoặc fault injection ở tầng connect; không dựa vào địa chỉ Internet “không phản hồi” vì CI environment có thể trả lỗi khác.

### 12.3. Retry: kiểm tra số request thực sự đã gửi

Một retry test đúng không chỉ assert kết quả `200` cuối cùng. Cần assert:

- Upstream stub nhận đúng số attempts (`getRequestCount()` hoặc recorded requests).
- Các headers quan trọng và idempotency key giữ đúng qua retries.
- Không retry lỗi vĩnh viễn hoặc lỗi policy.
- Backoff có bound và total deadline không bị vượt vô hạn.
- No duplicate side effects cho POST/PUT/PATCH khi outcome không chắc chắn.
- Không retry ở hai tầng khác nhau gây amplification (client, SDK, Spring Retry, Resilience4j).

Ví dụ `GET` được phép retry `503` một lần: enqueue `503` rồi `200`, gọi operation một lần, expect kết quả thành công và **hai** requests tại stub. Nếu implementation không hứa retry trong adapter, test phải assert chỉ một request và để tầng retry riêng được kiểm thử độc lập.

**Không dùng `Thread.sleep` với thời gian chính xác vài ms để chứng minh backoff.** Ưu tiên injected scheduler/clock/fake sleeper cho retry policy unit test; dùng một số ít integration tests trên real HTTP để xác minh plumbing.

## 13. Ví dụ fault injection thật: server chậm trả headers

Test dưới đây dùng JDK `HttpClient`, local socket và `MockWebServer` để kiểm tra **request timeout**, không phải mapper. Server nhận connection rồi chờ trước khi trả response headers:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class JdkRequestTimeoutRealHttpTest {
    @Test
    void timesOutWhenLocalServerDelaysResponseHeaders()
            throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setHeadersDelay(3, TimeUnit.SECONDS)
            .setResponseCode(200)
            .setBody("too slow"));
        upstream.start();

        try {
            HttpClient http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build();
            HttpRequest request = HttpRequest.newBuilder(
                    upstream.url("/slow").uri())
                .timeout(Duration.ofMillis(400))
                .GET()
                .build();

            assertThrows(HttpTimeoutException.class,
                () -> http.send(
                    request, HttpResponse.BodyHandlers.ofString()));
        } finally {
            upstream.shutdown();
        }
    }
}
```

Test cố tình đặt delay lớn hơn deadline để giảm flakiness. Dù vậy, môi trường CI quá tải có thể gây timing bất thường; nếu cần xác minh chính xác backoff/deadline budget, hãy dùng fake clock/scheduler unit tests thay vì cố chứng minh milisecond tuyệt đối trên network. Một số HTTP transports bọc timeout thành exception khác; assert loại exception theo **transport bạn đang dùng**, không copy `HttpTimeoutException` sang Spring `WebClient`.

### 13.1. Timeout không được che khuất lỗi mapping

Đừng catch mọi `Exception` từ gateway rồi trả `new Order("", CREATED, ...)` để “giữ hệ thống chạy”. Điều đó làm caller tưởng request thành công và có thể cache kết quả giả. Thay vào đó:

- Mapping error → phát hiện contract drift/data quality.
- HTTP status error → status-aware error mapping.
- Transport timeout → transient/unknown outcome theo operation.
- Authentication error → kiểm tra token/scope, không retry mù.
- Validation error → reject dữ liệu không hợp lệ.

Tách test theo error taxonomy giúp retry policy và circuit breaker đưa ra quyết định đúng.

## 14. Test HTTPS, proxy và bảo mật: local HTTP chưa đủ

Một request đi qua HTTP loopback thành công chưa chứng minh production dùng HTTPS/proxy an toàn. Với HTTPS phải có TLS handshake, certificate chain, hostname verification và có thể là client authentication; với proxy cần test HTTP forward proxy hoặc `CONNECT` tunneling thật.

### 14.1. Ma trận bảo mật ngoài mapper

| Yêu cầu | Test phù hợp | Điều phải tránh |
| --- | --- | --- |
| TLS trust chain | HTTPS test server có certificate ký bởi test CA | Trust-all `X509TrustManager` |
| Hostname verification | Server certificate có SAN đúng/sai theo hostname | Tắt hostname verifier để test xanh |
| mTLS client auth | HTTPS origin yêu cầu client cert, test SSLContext scoped | Dùng production private key trong CI |
| HTTP proxy | Proxy stub ghi absolute-form request-target | Coi mock exchange là proxy test |
| HTTPS qua HTTP proxy | Proxy stub ghi `CONNECT host:port`; full tunnel nếu cần | Coi `CONNECT 200` là response API |
| Cross-origin redirect | Hai servers/ports, assert host lạ không nhận `Authorization` | Copy headers cũ sang URL mới |
| Signed URL | Host allowlist, redact URL query/logs | Ghi raw signed URL vào test reports |
| SSRF prevention | User-controlled URL, redirect tới loopback/private/metadata address bị policy reject | Chỉ kiểm tra `startsWith("https://trusted")` |
| Cookie sharing | Two principals/hosts/ports, cookie jar isolation | Dùng một global cookie store cho mọi tenant |

Nên dùng **test CA và chứng chỉ riêng cho suite**, không tắt TLS verification trong test rồi coi đó là kiểm chứng trust policy. Một local HTTP test không mở TLS không thể xác minh handshake hoặc certificate rejection; tiêu đề `"httpsClientTest"` không thay được handshake thật.

### 14.2. Kiểm tra header secret tới đúng nơi

Khi test redirect hoặc proxy, hãy kiểm tra `RecordedRequest` trên **cả hai servers**: source nhận Authorization đúng; destination ngoài allowlist không nhận request hoặc không nhận credential (tùy chính sách). Không chỉ assert exception được ném, vì secret có thể đã được gửi **trước** khi app ném exception.

Đối với request có nhiều headers nhạy cảm, dùng danh sách kiểm tra:

- `Authorization`, `Proxy-Authorization`, `Cookie`.
- `X-Api-Key` hoặc custom token headers.
- Chữ ký HMAC, idempotency key và tenant metadata.
- `traceparent`/`baggage` nếu ứng dụng có propagation policy.

Không bao giờ dump `RecordedRequest.getHeaders()` toàn bộ vào log CI khi chứa test credentials được tái sử dụng hoặc secret thật; assertions nên đọc từng header và báo lỗi được redact.

## 15. Giữ test độc lập, lặp lại được và không gây rò tài nguyên

### 15.1. Cấp port động, không hardcode port cố định

`MockWebServer.start()` không tham số chọn port khả dụng trên loopback. Đưa `server.url("/")` vào client. Không hardcode `http://localhost:8080` trong nhiều tests chạy song song; nếu port đã bị service khác chiếm, test có thể fail hoặc tệ hơn là gọi nhầm tiến trình thật.

### 15.2. Startup, enqueue, execute, assert, shutdown

Một test socket cơ bản nên theo chu kỳ:

```text
Create local stub
  -> Configure responses/dispatcher
  -> Start on ephemeral port
  -> Build actual HTTP client with stub base URL
  -> Invoke operation
  -> Assert domain result and recorded wire request
  -> Close response body / cancel stream if applicable
  -> Shutdown server in finally
```

Đối với `MockRestServiceServer` không cần shutdown socket vì không có socket server; vẫn phải gọi `verify()` để kiểm tra expected requests đã được thực hiện.

### 15.3. Không dùng `Thread.sleep` để đợi request

Với `MockWebServer`, dùng `takeRequest(timeout, TimeUnit)` rồi `assertNotNull`. Với reactive streams, dùng `StepVerifier.verify(Duration)`; với asynchronous JDK call, dùng `CompletableFuture.orTimeout(...)` hoặc deadline test phù hợp. Những cơ chế này có giới hạn chờ và có thể fail rõ, thay vì treo CI vô hạn.

### 15.4. Không dùng mutable state chung giữa tests

- Không dùng chung một `MockWebServer` không reset dispatcher/queue giữa tests trừ khi có lifecycle isolation rõ.
- Không tái sử dụng cookie jar hoặc auth token state của tenant A cho tenant B.
- Không đổi global `System.setProperty("http.proxyHost", ...)` trong tests song song.
- Không phụ thuộc test execution order (`@Order`) để truyền dữ liệu.
- Không giữ `RestClient.Builder` mutable dùng chung rồi thay base URL giữa tests đồng thời.
- Không hardcode ngày/giờ hiện tại hoặc token hết hạn; dùng fake clock/credentials.

### 15.5. Quản lý response body và connection reuse

Với streaming `WebClient`, JDK `BodyHandlers.ofInputStream()` hoặc OkHttp `ResponseBody`, caller phải consume hoặc close/cancel theo API. Nếu quên đóng stream, connection pool có thể bị cạn trong tests load. Thêm assertions về resource cleanup khi use case có streaming/cancellation; test GET `String` đơn giản không phát hiện đầy đủ memory/connection leaks.

### 15.6. Chỉ dùng dữ liệu giả

Fixture không chứa access token production, API key, cookie session, PII thật, thông tin thanh toán hoặc signed URL có hiệu lực. Dùng test secrets giả, test CA/keypair riêng và synthetic IDs. Cấm ghi secret vào failure output khi test fail; build logs và CI artifacts có thể được chia sẻ rộng.

## 16. Contract test, schema và kiểm thử với upstream thật

Ngay cả khi `MockWebServer` test rất tốt, nó chỉ trả **fixture do chính team định nghĩa**. Nếu partner đổi contract mà fixture không được cập nhật, tests vẫn xanh. Đó là khoảng trống cần **contract verification**.

### 16.1. Ba mức độ kiểm tra hợp đồng

| Mức | Cách thực hiện | Xác minh được gì |
| --- | --- | --- |
| Consumer fixture/schema test | Validated JSON samples, JSON Schema/OpenAPI examples | Client parse/mapping theo contract đã thống nhất |
| Consumer-driven contract test | Pact hoặc công cụ tương tự, provider verification | Provider còn đáp ứng interactions mà consumer yêu cầu |
| Provider sandbox/E2E test | Gọi sandbox/staging được ủy quyền với test account | Route, auth, deployment và behavior thực của upstream |

Không có công cụ nào tự thay được việc đồng bộ contract. Cũng không nên phát hành “contract test pass” chỉ vì team tự viết mock response khớp code của chính mình mà chưa có xác minh provider.

### 16.2. Không biến PR CI thành một cuộc thử nghiệm Internet

Các tests thường chạy mỗi PR nên:

- Không cần DNS/Internet.
- Không cần secret của partner thật.
- Không tạo side effects bên ngoài.
- Chạy song song, có deadline và cleanup.

Provider sandbox/E2E được chạy theo lịch, sau thay đổi contract hoặc ở release gate có owner rõ. Nếu upstream sandbox không ổn định, không nên khiến mọi mapper unit test và PR bị block không cần thiết; quan trọng là **không che giấu thất bại của suite external** khi nó là release requirement.

### 16.3. Schema validation không thay thế nghiệp vụ

Một JSON Schema có thể kiểm tra `id` là string và `amount` là number, nhưng không biết `PAID` có tương thích business state hiện tại, currency đã được chấp nhận, total không âm hay dữ liệu thuộc tenant nào. Vẫn cần pure mapper/domain tests và authorization checks ở adapter/service.

## 17. Phân tầng test suite trong CI/CD

Gợi ý:

| Suite | Khi chạy | Điểm chính | Tốc độ/khu vực lỗi |
| --- | --- | --- | --- |
| Mapper + domain unit tests | Mỗi commit/PR | Chuyển đổi DTO/domain, invariants | Rất nhanh, không I/O |
| JSON serialization tests | Mỗi commit/PR | Jackson annotations, codec config | Nhanh, không I/O |
| Spring mocked exchange tests | Mỗi PR | Headers, URI, status handling | Nhanh, không socket |
| Local real HTTP socket tests | Mỗi PR; chọn số lượng hợp lý | Actual request/response, codec, errors | Nhanh đến trung bình |
| Fault-injection/network tests | PR hoặc nightly tùy chi phí | Timeout, reset, retry, cancellation, TLS | Trung bình, cần chú ý flakiness |
| Consumer/provider contract tests | CI contract stage, release gate | Consumer/provider consistency | Phụ thuộc provider verifier |
| Upstream staging E2E | Release gate hoặc theo lịch | Auth, routing, real integration behavior | Chậm, môi trường bên ngoài |
| Load/soak tests | Chuyên biệt/định kỳ | Pool, concurrency, resource leaks | Chi phí lớn |

Đây là cách phân tầng để tìm lỗi ở tầng gần nhất, không phải quota số test cố định. Một hệ thống có tích hợp tài chính/mTLS có thể cần nhiều real-socket fault tests hơn API chỉ đọc public catalog.

### 17.1. Dùng tag/naming để không hiểu nhầm test

Ví dụ quy ước:

```text
PartnerOrderMapperTest          # pure mapping unit
PartnerOrderJsonTest            # codec unit
OrdersGatewayMockExchangeTest   # Spring request-factory mock
OrdersGatewayRealHttpTest       # real local HTTP socket
ReactiveOrdersRealHttpTest      # reactive + real HTTP
OrdersProviderContractTest      # provider contract verification
OrdersSandboxE2ETest            # approved partner sandbox
```

Tên test thể hiện **ranh giới** quan trọng hơn nhãn chung `"integration"`. Trong JUnit 5 có thể dùng `@Tag("unit")`, `@Tag("http-local")`, `@Tag("contract")`, `@Tag("external")`, `@Tag("slow")` để cấu hình Maven Surefire/Failsafe hoặc Gradle test suites theo pipeline.

### 17.2. Coverage theo yêu cầu chứ không chỉ code percentage

Một mapper có 100% line coverage nhưng không test unknown enum/null/precision vẫn có thể lỗi nghiệp vụ. Một HTTP adapter có 100% line coverage do mock gateway lại không chứng minh request-target, headers hay timeout. Đánh giá theo **behavioral coverage matrix**:

- Chỉ số liệu đúng cho domain.
- JSON codec đúng wire format.
- URI/method/query/header đúng contract.
- Status/error taxonomy rõ.
- Timeout/retry/budget/cancel đúng.
- TLS/proxy/security boundaries nếu áp dụng.
- Consumer/provider contract được kiểm chứng.

## 18. Playbook: mapper test xanh nhưng tích hợp production lỗi

Giả sử sau deploy, `PartnerOrdersHttpGateway.fetch("ord-42")` trả `RestClientException`, trong khi mapper unit tests đều pass.

### Bước 1. Xác định tầng phát sinh

Không thay mapper ngay. Từ exception và response metadata đã được redact, xác định lỗi xảy ra tại:

1. URI/HTTP request construction.
2. DNS/TCP/proxy/TLS connection.
3. HTTP response status/error handling.
4. Content-Type/JSON deserialization.
5. Domain mapping/validation.
6. Retry/backoff/deadline hoặc resource cleanup.

**Thứ tự quan sát rất quan trọng.** Nếu chưa có HTTP response, việc sửa `@JsonProperty` không giải quyết được connection refusal. Nếu response `200` và JSON parse lỗi, tăng connect timeout cũng không giải quyết sai wire schema.

### Bước 2. Tái hiện ở tầng gần lỗi nhất

| Triệu chứng | Test nên bổ sung |
| --- | --- |
| `buyerId` bị null dù JSON có `buyer_id` | JSON codec test độc lập |
| DTO đúng nhưng OrderStatus sai | Mapper unit test |
| Partner trả `404` thay vì `200` | Mock exchange + local HTTP request assertion |
| Missing Authorization | Mock exchange và RecordedRequest qua socket |
| `Content-Type` sai | HTTP response stub với header sai |
| DNS/TLS/proxy failure | Transport-specific fault test |
| Duplicate POST sau retry | Real socket test attempts + idempotency policy |
| Timeout chỉ khi tải body lớn | Streaming/body timeout + cleanup test |
| Works in local, fails behind corporate proxy | Proxy integration/egress environment test |

Đừng bắt đầu bằng E2E gọi production khi một local fixture hoặc socket stub đã đủ tái hiện; nhưng cũng đừng dùng unit mapper test để “xác nhận đã sửa” lỗi network.

### Bước 3. Kiểm tra client thực sự chạy

Một ứng dụng Spring Boot có thể inject một `RestClient` đã cấu hình timeout, auth, TLS, Micrometer và proxy; nhưng test lại tạo `RestClient.builder()` mới, bỏ qua cấu hình production. Khi đó test không phản ánh instance thực tế.

Với những thay đổi ở:

- `ClientHttpRequestFactory`/Apache HC5/JDK HttpClient.
- Reactor Netty connector/connection pool.
- HTTP proxy selector.
- SSLContext/truststore/mTLS.
- Interceptor/ExchangeFilterFunction/Auth token provider.
- ObservationRegistry/tracing.

hãy có ít nhất một **Spring context integration test** lấy đúng bean/builder cấu hình, override URL thành local stub và kiểm tra actual request/response. Test mapper thuần vẫn nên chạy độc lập, không cần khởi động cả context.

### Bước 4. Kiểm tra request thực tại stub

Lấy `RecordedRequest` và so sánh với contract:

- HTTP method và path.
- Query param names, repeated params, encoding và default values.
- Authorization đúng scope; không log token.
- Content negotiation (`Accept`, `Content-Type`).
- Correlation/idempotency headers nếu contract yêu cầu.
- Body JSON và charset.
- Số retries/requests và redirect target.

Không chỉ so exception message. Một test biết rằng “status 404” nhưng không xem request path có thể bỏ qua nguyên nhân: client đã encode `ord/42` thành segment khác.

### Bước 5. Kiểm tra đường HTTP thật

Nếu local HTTP stub pass còn production fail:

1. So sánh hostname/scheme/port, DNS và proxy route.
2. Kiểm tra TLS chain, SNI, mTLS, corporate interception.
3. Kiểm tra HTTP version/ALPN, max body, compression và transfer encoding.
4. Kiểm tra timeout budget, pool saturation và retries.
5. Kiểm tra partner contract/sandbox response thực (được cấp phép).
6. So sánh trace/metrics giữa adapter và transport, không log raw secret.

Chỉ khi đã xác định khoảng cách giữa test environment và production mới nên mở rộng fixture hoặc network test harness.

### Bước 6. Khóa regression ở đúng tầng

Nếu bug là `buyer_id` thiếu annotation, thêm **JSON codec test**. Nếu bug là mapper hiểu sai `PAID`, thêm **pure mapper test**. Nếu bug là missing `Authorization`, thêm **HTTP request assertion**. Nếu bug là retry sau `503` gây hai thanh toán, thêm **network attempts + idempotency test**. Một bug có thể cần nhiều tầng test, nhưng mỗi test nên có mục tiêu riêng để giúp chẩn đoán khi fail.

## 19. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Mock `PartnerOrderDto` rồi gọi mapper và gọi đó là “API test” | Không chạm HTTP contract | Ghi rõ mapper unit; thêm HTTP boundary test |
| Mock `RestClient` trả DTO thành công | Không kiểm tra converter/URI/headers | Dùng MockRestServiceServer hoặc local socket |
| Có `@SpringBootTest` và nghĩ mọi HTTP là thật | Request có thể được mock ở factory | Xác định có listening port/TCP exchange không |
| Test gọi partner production để “thật nhất” | Flaky, side effects, secret/rate-limit risks | Loopback stub cho CI; E2E sandbox tách suite |
| Tự tạo JSON fixture bằng serializer đang được test | Hai chiều có thể cùng sai schema | Contract fixture độc lập |
| Chỉ assert `200` | Mapper/response body có thể sai | Assert domain invariants và wire request |
| Chỉ assert `notNull` cho domain | Sai enum/money/ID vẫn pass | Assert các trường quan trọng |
| So sánh raw JSON string đúng từng ký tự | Fail khi property order/whitespace đổi | Parse JSON tree/DTO |
| Dùng `double` cho giá trị tiền | Mất precision | `BigDecimal` + test decimal |
| Tự đổi `404` thành DTO null rồi test mapper | Không kiểm tra HTTP status behavior | Stub trả HTTP 404 thật |
| Cho `MockRestServiceServer` kiểm tra TLS | Không có handshake/socket | HTTPS stub + test CA |
| Gọi `StepVerifier` trên `Mono.just(dto)` và gọi là HTTP integration | Không có network | WebClient tới local server và RecordedRequest |
| Coi socket loopback là partner E2E | Không chứng minh provider thật đúng contract | Contract verification/sandbox tests |
| Coi `setHeadersDelay` là connect timeout | TCP connect đã hoàn tất | Test request/read timeout riêng |
| Assert timeout đúng một số milliseconds | Flaky ở CI load cao | Bounded deadline và fake clock cho policy |
| `Thread.sleep` để đợi async request | Race, flakiness, tests chậm | `takeRequest(timeout)` / `StepVerifier.verify(Duration)` |
| Test chung fixed `localhost:8080` | Port collision/call nhầm service | Ephemeral port và per-test stub |
| Stub enqueue không đúng số requests | Test treo hoặc sai order khi retries | Assert request count, dispatcher phù hợp |
| Test tự bật trust-all TLS | Che lỗ hổng certificate validation | Test CA + cert validation đúng |
| Không shutdown server/cancel streams | Socket/thread/resource leaks | `finally` / lifecycle cleanup |
| Test dùng production API key hoặc PII | Lộ qua CI logs/fixtures | Synthetic credentials và dữ liệu giả |
| Chỉ test request đầu, không test retry | Retry có thể đổi headers/body/token | Assert từng attempt trên wire |
| Assert một lớp exception quá rộng | Phân loại sai vẫn xanh | Assert status/error category có chủ đích |
| Không test URI encoding/query arrays | Tài nguyên bị gọi sai | Assert `RecordedRequest.getPath()` |
| Thay builder trong test bằng static builder mới | Bỏ qua Boot configuration | Inject builder/bean thật trong integration test |
| Test chia sẻ mutable cookie/token/clock state | Race và cross-test contamination | Per-test isolated dependencies |
| Test HTTP/1.1 rồi kết luận HTTP/2 multiplexing ổn | Transport semantics khác | Thêm targeted HTTP/2/concurrency tests |

## 20. Bài tập thực hành có đáp án

**Tình huống 1.** Unit test `PartnerOrderMapper` với `new PartnerOrderDto("42","PAID",...)` pass. Có biết HTTP client gắn đúng `Authorization` không?

**Đáp án:** Không. Mapper không nhìn headers. Dùng `MockRestServiceServer` hoặc real HTTP stub để assert `RecordedRequest.getHeader("Authorization")`.

**Tình huống 2.** Test dùng `MockRestServiceServer.bindTo(builder)` và `mockHttp.verify()`. Có gọi TCP tới `orders.partner.example` không?

**Đáp án:** Không. MockRestServiceServer chặn request ở Spring request-factory boundary. Nó test request construction/status/codec, không test transport socket, DNS hoặc TLS.

**Tình huống 3.** Test tạo `MockWebServer` trên port tự chọn rồi `RestClient` gửi request tới `127.0.0.1`. Có phải HTTP thật không? Có phải upstream production thật không?

**Đáp án:** Có HTTP trao đổi qua socket thật; upstream vẫn là **local stub**, không phải partner production. Test transport boundary với dữ liệu đã kiểm soát, không chứng minh provider contract đang được triển khai đúng.

**Tình huống 4.** Bạn so sánh `ObjectMapper.writeValueAsString(dto)` với JSON do chính `ObjectMapper` đó đọc lại. Tại sao chưa đủ?

**Đáp án:** Serializer và deserializer có thể cùng dùng naming convention sai so với partner. Cần fixture JSON độc lập từ hợp đồng API và assert cụ thể field names/types.

**Tình huống 5.** Mapping unit test nhận `PAID` và trả đúng `OrderStatus.PAID`. Nhưng production nhận `text/plain` dù body giống JSON. Cần test loại nào?

**Đáp án:** HTTP exchange/socket test với Content-Type thực và converter config. Mapper unit test không thể phát hiện Content-Type mismatch.

**Tình huống 6.** Bạn cần test `RestClient` trả `OrderNotFoundException` khi partner trả 404. Đâu là input test đúng?

**Đáp án:** Stub HTTP 404 ở boundary. Đừng thay bằng DTO null. Assert exception mapping cùng request URL/header đúng.

**Tình huống 7.** Một `Mono<Order>` chưa subscribe. Upstream có nhận HTTP request không?

**Đáp án:** Với WebClient reactive chain điển hình, chưa. `StepVerifier`/subscriber mới kích hoạt exchange; xác minh `upstream.getRequestCount()` trước/sau subscription.

**Tình huống 8.** Test `setHeadersDelay(3s)` và client timeout 400ms. Có chứng minh connect timeout 400ms không?

**Đáp án:** Không. TCP connect có thể đã thành công; test đang kiểm tra request/response wait deadline, không riêng giai đoạn connect.

**Tình huống 9.** Team dùng `assertEquals("{\"amount\":12.50,\"currency\":\"VND\"}", rawBody)`. Vì sao không tốt?

**Đáp án:** JSON property order và whitespace không mang nghĩa. Dùng JSON tree/DTO, assert numeric amount, currency và các trường contract.

**Tình huống 10.** Request GET `503` một lần rồi `200`, adapter retry một lần. Chỉ assert domain result thành công đã đủ chưa?

**Đáp án:** Chưa. Assert stub nhận hai requests, đúng URI/headers/idempotency context và retry budget; nếu không, test có thể bỏ qua retry storm hoặc retry sai.

**Tình huống 11.** Local HTTP test chạy xanh nhưng production gặp `PKIX path building failed`. Mapper có lỗi không?

**Đáp án:** Không có bằng chứng mapper lỗi. Cần HTTPS test với test CA/chain/SNI và kiểm tra truststore, không bật trust-all.

**Tình huống 12.** `@SpringBootTest` tạo một `RestClient` tự xây bằng `RestClient.create()`, còn production bean dùng builder auto-configured. Test này có kiểm tra đúng transport config production không?

**Đáp án:** Không chắc. Cần test lấy đúng bean/builder từ context và override base URL, không thay toàn bộ client implementation bằng cách khác.

**Tình huống 13.** Partner thay response `state=PAID` thành `state=SETTLED`. Stubs cũ vẫn trả PAID và CI xanh. Thiếu loại test gì?

**Đáp án:** Contract verification với provider hoặc sandbox E2E/schema monitoring. Local fixture tự thân không phát hiện provider drift.

**Tình huống 14.** Hai test network dùng cùng server và queued responses. Khi chạy song song, request của test A nhận response của B. Sửa thế nào?

**Đáp án:** Mỗi test tạo stub độc lập/ephemeral port hoặc có Dispatcher phân tuyến deterministic, không dựa vào enqueue order giữa threads.

## 21. Checklist áp dụng cho một HTTP client production

### Mapping và JSON

- [ ] Mapper thuần Java được tách khỏi HTTP adapter và có test không cần Spring context.
- [ ] Mapping unit tests assert đầy đủ domain fields/invariants, không chỉ object khác null.
- [ ] Numeric/BigDecimal, null/missing, enum unknown, Unicode và validation failures đã được cover.
- [ ] JSON fixture độc lập với serializer production, phản ánh naming/type contract của partner.
- [ ] Jackson annotations/naming modules/custom time settings được test với ObjectMapper/codec thực tế.
- [ ] Phân biệt JSON decoding errors, domain mapping errors và HTTP status errors.

### HTTP request/response

- [ ] Có mock-exchange tests cho method, URI, query params, header scope, body serialization và status mapping.
- [ ] Test Spring `MockRestServiceServer` được mô tả trung thực là **không mở socket**.
- [ ] Có ít nhất một local real-socket test sử dụng client/request factory/connector thực.
- [ ] Local HTTP stub dùng ephemeral port, response fixture explicit và cleanup trong `finally`.
- [ ] `RecordedRequest` kiểm tra request-line/path/query/Authorization/Accept/Content-Type phù hợp.
- [ ] Test request body so sánh JSON cấu trúc thay vì raw string.
- [ ] Có tests cho `200/201/204/404/409/429/503` theo contract thực của partner.
- [ ] Có test missing/invalid Content-Type, malformed/empty JSON và oversized/streamed body nếu áp dụng.
- [ ] Redirect cross-origin không làm lộ secret, URI/host allowlist được áp dụng.

### Network, reliability, security

- [ ] Phân biệt connect timeout, request/read timeout và overall logical deadline trong test.
- [ ] Có controlled test cho delay, reset, cancellation, reconnect nếu use case cần.
- [ ] Retry tests assert **actual attempt count**, giữ idempotency key và có bounded budget.
- [ ] HTTPS test thật xác minh certificate/hostname/mTLS bằng test CA; không trust-all.
- [ ] Proxy `CONNECT` và route selection được test riêng nếu deployment dùng proxy.
- [ ] Streaming responses được consume/close/cancel để tránh leak connections.
- [ ] Mỗi test không chia sẻ mutable token/cookie/proxy/global system properties ngoài policy kiểm soát.
- [ ] Không gọi external Internet/production trong PR suite; không có real credentials hoặc PII.

### CI và contract

- [ ] Phân loại suite rõ: mapping unit, codec, mock exchange, local socket, contract, sandbox E2E, load.
- [ ] Bài test dùng Spring context lấy đúng Boot-managed HTTP client bean/builder.
- [ ] Test không dựa vào fixed port, thứ tự threads, `Thread.sleep` hoặc external network.
- [ ] Test async/reactive có timeout chờ và resource cleanup.
- [ ] Consumer/provider contract được xác minh ở stage thích hợp; không dựa một mình vào fixture do consumer tự viết.
- [ ] Test names/failure messages thể hiện đúng boundary để chẩn đoán nhanh.
- [ ] Logs/test reports redact Authorization, cookies, API key, signed URL và PII.
- [ ] Regression test được thêm vào tầng gần nguyên nhân gốc nhất khi sửa bug.

## 22. Tự kiểm tra trước khi kết luận test “đã bao phủ HTTP”

Khi đọc một bài test có tên `OrdersIntegrationTest`, hãy tự hỏi:

1. Input là **DTO object**, **JSON string**, **mocked framework response** hay **HTTP bytes qua socket**?
2. Có lệnh tạo listening server và client được trỏ tới cổng ấy không?
3. Request đã đi qua transport được chạy ở production hay bị mock ở request factory?
4. Có `RecordedRequest` hoặc cơ chế tương đương ghi nhận **request thực** không?
5. Test có assert method, path, query, headers, body, status và lỗi theo đúng contract không?
6. Test có chứng minh mapper/domain invariant độc lập, hay chỉ assert HTTP status?
7. Nếu test giả lập upstream, contract fixture đã được xác minh với provider bằng cách nào?
8. Network/TLS/proxy errors nào đã được mô phỏng, và lỗi nào còn nằm ngoài coverage?

Nếu trả lời rõ tám câu hỏi này, team sẽ tránh hai cực đoan: **“mapper test xanh nghĩa là API integration an toàn”** và **“cứ mở HTTP socket là mọi mapping/business rules đều đúng”**.

**Ghi nhớ:** **Mapping unit test** chứng minh quy tắc biến đổi DTO/domain; **JSON codec test** chứng minh wire representation có thể được parse/serialize; **mock HTTP-exchange test** chứng minh Spring client dựng request và xử lý response ở mức framework; **local HTTP test** chứng minh client thực sự đi qua socket tới stub, không phải đối tác production. Chọn đúng tầng cho từng failure mode, assert cả **domain result** lẫn **HTTP request thật** khi cần, và dùng contract/E2E tests độc lập để xác minh sự tương thích với upstream. Không thay tests qua HTTP thật bằng mapper mocks, nhưng cũng không bỏ unit mapping tests chỉ vì đã có MockWebServer.





