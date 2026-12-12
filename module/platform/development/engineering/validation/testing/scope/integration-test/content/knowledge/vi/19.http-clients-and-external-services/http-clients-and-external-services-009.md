# Phân biệt test adapter với gọi môi trường sandbox của nhà cung cấp

## 1. Vấn đề thực tế: test xanh nhưng tích hợp với đối tác vẫn lỗi

Một ứng dụng Spring Boot nhận yêu cầu tạo đơn hàng, tính giá vận chuyển thông qua một HTTP API của đơn vị logistics, lưu `orders` trong PostgreSQL rồi ghi `outbox_events` để phát sự kiện lên Kafka. Trong unit test, developer dùng Mockito:

~~~java
when(shippingQuotes.quote(any(), any()))
    .thenReturn(new ShippingQuote(25000L, "VND"));
~~~

Test nghiệp vụ có thể xanh, nhưng **chưa hề gửi một HTTP request**: không kiểm tra URL, HTTP method, JSON serialization, header xác thực, timeout, HTTP status hay cách parse response thật. Mặt khác, nếu mọi bài test đều gọi thẳng **sandbox của nhà cung cấp**, suite có thể đỏ vì sandbox bảo trì, hạn mức API, dữ liệu dùng chung hoặc phản hồi bất đồng bộ, dù code ứng dụng không đổi.

Hai kiểu kiểm thử trả lời **hai câu hỏi khác nhau**:

- **Adapter test:** code HTTP adapter của chúng ta có tạo request và xử lý response **đúng hợp đồng mà chúng ta đã định nghĩa** không? Có thể dùng HTTP stub chạy cục bộ, request/response kiểm soát hoàn toàn, có thể mô phỏng lỗi.
- **Provider sandbox test:** với endpoint sandbox thật do nhà cung cấp vận hành, **hợp đồng đang được cung cấp tại thời điểm thử** có còn tương thích với adapter của chúng ta không? Đây là bài kiểm tra live integration phụ thuộc hệ thống ngoài, credentials, quota và sandbox data.

Bài **“Phân biệt test adapter với gọi môi trường sandbox của nhà cung cấp”** thuộc chương **HTTP client và dịch vụ ngoài**, mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi mô-đun là thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, nhằm tạo bộ test ổn định trong CI.

### Sau bài học, bạn có thể

1. Xác định ranh giới đang được test: business service, HTTP adapter, transport HTTP hay provider sandbox.
2. Phân biệt Mockito, `MockRestServiceServer`, HTTP stub như WireMock và sandbox thật; không gọi tất cả bằng một tên “integration test”.
3. Thiết kế adapter HTTP có hợp đồng rõ cho endpoint, method, body, header, status, timeout, retry, idempotency và lỗi.
4. Viết JUnit kiểm tra **adapter thật qua HTTP stub**, bao gồm request thực, response mapping và negative cases.
5. Dùng sandbox provider có điều kiện, credentials riêng, dữ liệu sandbox được phê duyệt và cleanup có chủ sở hữu.
6. Kiểm tra khác biệt giữa hợp đồng sandbox và production: version, feature, quota, webhook, trạng thái bất đồng bộ.
7. Kết hợp Spring Boot + PostgreSQL Testcontainers + HTTP stub để kiểm tra đường tích hợp ứng dụng mà vẫn không phụ thuộc mạng ngoài.
8. Tổ chức CI theo tầng và đưa ra kết luận chính xác về **những gì bài test chứng minh và chưa chứng minh**.

## 2. Bản đồ các ranh giới và mức độ tin cậy

Hãy tưởng tượng một request đi qua luồng:

~~~mermaid
flowchart LR
    U["HTTP client của ứng dụng"] --> A["OrderController"]
    A --> S["OrderApplicationService"]
    S --> D[("PostgreSQL orders + outbox")]
    S --> G["ShippingQuotes interface"]
    G --> AD["ShippingProviderAdapter"]
    AD --> WC["RestClient / WebClient"]
    WC --> E["Provider HTTP endpoint"]
    D --> K["Outbox publisher → Kafka"]
    E -. "sandbox hoặc production" .-> P["Hệ thống nhà cung cấp"]
~~~

Trong thực tế, `ShippingQuotes` là **port** do domain/application sở hữu; `ShippingProviderAdapter` là adapter thực hiện port đó bằng HTTP. Ranh giới kiểm thử thường được chọn như sau:

| Tầng | Đối tượng giữ thật | Đối tượng thay thế/kiểm soát | Chứng minh |
| --- | --- | --- | --- |
| Unit service | Quy tắc nghiệp vụ của service | `ShippingQuotes` mock/fake | Service phản ứng đúng với báo giá hay lỗi đã định nghĩa |
| Client request test | JSON converter, RestClient/adapter | `MockRestServiceServer` bắt HTTP request trong tiến trình | URL/method/header/body và mapping ở mức client request |
| HTTP adapter integration | Adapter + HTTP transport cục bộ | WireMock/MockWebServer thay provider | Socket HTTP, request/response, status/error mapping, timeout theo setup |
| App integration | Controller, service, adapter, transaction, PostgreSQL thật | HTTP stub tại provider boundary | Đường HTTP ứng dụng → DB → HTTP adapter và các side effects |
| Provider sandbox smoke | Adapter thật và endpoint sandbox thật | Dữ liệu test có kiểm soát, không giả response provider | Một tập hành vi được sandbox thực sự hỗ trợ tại thời điểm chạy |
| Production canary/observability | Đường production với traffic có kiểm soát | Không phải JUnit gọi ngẫu nhiên production | Hành vi thực theo policy vận hành, ngoài phạm vi CI thông thường |

**Không có tầng nào thay thế hoàn toàn tầng khác.** Adapter test với WireMock có thể xác minh code của ta rất kỹ nhưng vẫn bỏ sót thay đổi bất ngờ từ nhà cung cấp. Sandbox smoke có thể phát hiện contract drift nhưng thường không tạo được các lỗi `429`, socket reset hay body JSON sai một cách xác định để kiểm tra mọi nhánh.

### Phân biệt "HTTP thật" với "provider thật"

WireMock lắng nghe trên một HTTP port thật; `RestClient` mở kết nối thực tới loopback/container. Vì vậy đó là **HTTP integration test thật**, dù phần hệ thống ở đầu bên kia chỉ là stub do ta kiểm soát. Không nên gọi nó là live provider integration. Ngược lại, một sandbox thật không nhất thiết chạy code/config/feature flag/validation của production nhà cung cấp; vì vậy một test sandbox xanh **không phải chứng cứ production luôn giống hệt**.

## 3. Chọn ranh giới kiểm thử theo câu hỏi

Một cách chọn thực tế là đi từ **claim** mà test cần hỗ trợ.

| Câu hỏi của test | Phương pháp phù hợp | Assertion cốt lõi |
| --- | --- | --- |
| Nếu phí ship là 25.000 thì tổng tiền đơn đúng không? | Mock `ShippingQuotes` trong service test | Giá và transaction domain đúng |
| Adapter có gửi POST `/v1/quotes` không? | `MockRestServiceServer` hoặc HTTP stub | Method, URI, header, JSON |
| Adapter có parse `amountMinor` thành long đúng không? | Adapter + stub | DTO và đơn vị tiền |
| HTTP 429 có được phân loại tạm thời không? | Stub trả 429 chủ động | Lỗi domain và retry policy |
| Timeout trong 1–2 giây có bị giới hạn không? | HTTP stub có delay hoặc fault proxy | Deadline, không chờ vô hạn |
| Một đơn hàng và outbox có được rollback nếu provider từ chối? | App + PostgreSQL + stub | Không có order/outbox ngoài chủ đích |
| Nhà cung cấp có còn chấp nhận payload hợp đồng không? | Sandbox smoke được phép | Request thật đến sandbox và response hợp lệ |
| Sandbox có cung cấp webhook khi trạng thái thay đổi? | Sandbox E2E riêng, callback receiver thật | Correlation, chữ ký, deadline và event |
| Production có giống sandbox hoàn toàn không? | Không một sandbox test đơn lẻ nào chứng minh | Cần tài liệu contract, quan sát/canary hợp lệ |

**Quy tắc chọn:** đa số tình huống chức năng, lỗi và concurrency phải test **cục bộ có kiểm soát**. Sandbox chỉ chạy những kịch bản có giá trị cao mà local stub không thể chứng minh: authentication thật, certificate/TLS tương thích, provider-side validation, phiên bản contract và một vài luồng thật đặc thù.

## 4. Hợp đồng provider giả định dùng xuyên suốt bài

Để không phụ thuộc một nhà cung cấp có thật, bài dùng một dịch vụ báo giá vận chuyển giả định tên **ParcelQuote**. Mọi endpoint, response và status dưới đây là **hợp đồng minh họa**, không phải API sẵn có của Spring Boot hoặc của đối tác ngoài đời.

HTTP request:

~~~http
POST /v1/quotes HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <sandbox-or-stub-token>
X-Request-ID: it-quote-001

{
  "destinationPostalCode": "700000",
  "weightGrams": 1500
}
~~~

HTTP response thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "amountMinor": 25000,
  "currency": "VND"
}
~~~

Một tập status được chọn làm contract của **adapter ứng dụng**:

| Provider trả về | Ý nghĩa theo contract minh họa | Adapter nên làm |
| --- | --- | --- |
| `200` JSON hợp lệ | Có báo giá | Trả `ShippingQuote` với amount/currency đã kiểm tra |
| `200` thiếu body hoặc amount âm | Protocol/semantic contract không hợp lệ | Ném `ProviderContractException`; không coi là giá 0 |
| `400`/`422` | Request bị từ chối hợp lệ bởi provider | `ProviderRejectedRequestException`, không retry mù quáng |
| `401`/`403` | Credential/quyền sai | Phân biệt lỗi cấu hình/quyền, cảnh báo vận hành; không log token |
| `429` | Rate limit | Lỗi tạm thời, cân nhắc `Retry-After` và chính sách retry |
| `5xx` | Provider gặp lỗi | Lỗi phụ thuộc ngoài, retry có giới hạn nếu an toàn |
| Connect/read timeout | Không rõ request đã được xử lý đến đâu | Không tự retry thao tác có side effect nếu không có idempotency |
| JSON parse/field value bất thường | Contract drift hoặc response lỗi | Fail rõ, log metadata an toàn, không tạo order với giá giả |

Bảng là chính sách ứng dụng **cần được xác nhận với provider thật**. Có nhà cung cấp trả business error ở HTTP `200`, có nơi dùng `201/202`, hoặc rate limit trong JSON/header riêng. Adapter phải xây theo tài liệu/hợp đồng của provider cụ thể, không áp bảng ví dụ cho mọi API.

### Contract có hai phần

- **Cấu trúc HTTP:** endpoint, method, JSON field names/types, headers, status và media type.
- **Ngữ nghĩa:** `amountMinor` là đơn vị tiền nhỏ nhất, `weightGrams` là gram, những mã bưu chính hợp lệ, cách round giá, khi nào báo giá hết hạn.

Test chỉ deserialize được JSON nhưng chuyển nhầm đồng sang xu vẫn có thể phá nghiệp vụ. Hãy assert cả **đơn vị**, **giới hạn** và **tác dụng phụ**.

## 5. Thiết kế port và DTO trước khi viết adapter

Không để business service phụ thuộc trực tiếp `RestClient.ResponseSpec` hoặc JSON của provider. Định nghĩa port domain:

~~~java
public record QuoteRequest(
    String destinationPostalCode,
    int weightGrams
) {}

public record ShippingQuote(
    long amountMinor,
    String currency
) {}

public interface ShippingQuotes {
    ShippingQuote quote(String requestId, QuoteRequest request);
}
~~~

DTO dành cho response từ provider:

~~~java
public record ParcelQuoteResponse(
    Long amountMinor,
    String currency
) {}
~~~

Tại sao `Long` chứ không phải `long` trong DTO provider? Vì field thiếu/null phải được phát hiện như một **vi phạm hợp đồng**, không bị biến thành `0`. Adapter chỉ tạo `ShippingQuote` khi amount != null, amount >=0 và currency thuộc tập hợp được hỗ trợ. Với tiền, thiết kế thật phải xác định currency, số chữ số thập phân và giới hạn integer overflow; nếu provider trả decimal string, phải parse bằng `BigDecimal` rồi áp chính sách rounding tường minh.

### Phân loại exception ổn định ở phía ứng dụng

~~~java
public class ProviderTemporarilyUnavailableException
        extends RuntimeException {
    public ProviderTemporarilyUnavailableException(String message) {
        super(message);
    }
}

public class ProviderRejectedRequestException
        extends RuntimeException {
    public ProviderRejectedRequestException(String message) {
        super(message);
    }
}

public class ProviderContractException
        extends RuntimeException {
    public ProviderContractException(String message) {
        super(message);
    }
}
~~~

Bên ngoài adapter, service nhận **domain-level outcome** thay vì biết chi tiết `HttpClientErrorException`, provider HTML error page hoặc Java network exception. Việc adapter bắt và dịch các lỗi transport cần policy rõ, không che mọi lỗi bằng `IllegalArgumentException` chung.

## 6. Viết adapter Spring RestClient có ranh giới rõ

Ví dụ dùng **Spring Framework 6.1+ / Spring Boot 3.2+** với `org.springframework.web.client.RestClient`. Ứng dụng dùng WebClient cũng có thể áp ý tưởng tương tự, nhưng HTTP API và cách xử lý lỗi khác.

~~~java
import java.util.Set;

import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public class ShippingProviderAdapter implements ShippingQuotes {

    private static final Set<String> CURRENCIES =
        Set.of("VND", "USD");

    private final RestClient client;

    public ShippingProviderAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public ShippingQuote quote(
            String requestId,
            QuoteRequest request) {

        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException(
                "requestId is required"
            );
        }

        ParcelQuoteResponse body = client.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .header("X-Request-ID", requestId)
            .body(request)
            .retrieve()
            .onStatus(
                status -> status.value() == 429
                    || status.is5xxServerError(),
                (httpRequest, httpResponse) -> {
                    throw new ProviderTemporarilyUnavailableException(
                        "Shipping provider temporarily unavailable"
                    );
                }
            )
            .onStatus(
                HttpStatusCode::is4xxClientError,
                (httpRequest, httpResponse) -> {
                    throw new ProviderRejectedRequestException(
                        "Shipping quote request rejected"
                    );
                }
            )
            .body(ParcelQuoteResponse.class);

        if (body == null || body.amountMinor() == null
                || body.amountMinor() < 0
                || !CURRENCIES.contains(body.currency())) {
            throw new ProviderContractException(
                "Invalid shipping quote response"
            );
        }

        return new ShippingQuote(
            body.amountMinor(),
            body.currency()
        );
    }
}
~~~

**Điều quan trọng về ví dụ:**

- Adapter thật gọi `RestClient`; không trả giá hard-code.
- Phân loại HTTP `429`/`5xx` thành lỗi tạm thời, và các `4xx` còn lại thành lỗi request bị từ chối. Trong ứng dụng thật, `401/403` nên có nhánh vận hành riêng và `Retry-After` cần được xem xét khi retry.
- Không log raw authorization headers hoặc toàn bộ response có dữ liệu nhạy cảm.
- Request ID được đưa ra header để tìm dấu vết. Đây không phải idempotency key; provider có thể yêu cầu một header khác.
- `RestClient` không tự thêm retry do chúng ta tự định nghĩa ở đây. Những phép thử xác minh **đúng một request** là có ý nghĩa.
- Những lỗi socket/TLS/timeouts thông thường không đi qua `onStatus` vì chúng xảy ra **trước khi có HTTP response**. Adapter hoặc tầng policy cao hơn cần quyết định cách bọc `ResourceAccessException`/client transport errors thành lỗi nghiệp vụ phù hợp.
- Nếu provider có thành công `201`, `202` hoặc body async, adapter phải được thay theo contract thật. Đừng coi `200` là universal.

### Vì sao adapter không tự xử lý transaction PostgreSQL?

Một adapter HTTP không có quyền quyết định rollback của application service. Domain service quyết định gọi provider trước/sau DB write và cách mapping response. Nếu adapter vừa gọi provider vừa âm thầm mở transaction database, ranh giới trở nên khó kiểm tra và rủi ro side effect không rõ.

## 7. Cấu hình endpoint và credentials từ môi trường

URL provider là **cấu hình triển khai**, không phải hằng số trong class. Sandbox và production phải dùng endpoint/key khác nhau, lấy từ secret manager hoặc môi trường của CI khi được cấp quyền.

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

@Configuration
class ShippingClientConfiguration {

    @Bean
    RestClient shippingRestClient(
            RestClient.Builder builder,
            @Value("${shipping.provider.base-url}") String baseUrl,
            @Value("${shipping.provider.api-key}") String token) {

        return builder
            .baseUrl(baseUrl)
            .defaultHeader(
                HttpHeaders.AUTHORIZATION,
                "Bearer " + token
            )
            .build();
    }

    @Bean
    ShippingQuotes shippingQuotes(RestClient shippingRestClient) {
        return new ShippingProviderAdapter(shippingRestClient);
    }
}
~~~

Ví dụ config:

~~~properties
shipping.provider.base-url=${SHIPPING_PROVIDER_BASE_URL}
shipping.provider.api-key=${SHIPPING_PROVIDER_API_KEY}
~~~

Trong integration test dùng HTTP stub, đặt `shipping.provider.base-url` bằng **port động của stub** và token giả chỉ có ý nghĩa tại stub. Trong sandbox smoke, dùng URL/token sandbox riêng. Trong production, dùng endpoint/key production dưới quyền quản lý của đội vận hành. **Không** commit credential thật vào `application.yml`, fixture, log hoặc bài test.

### Cẩn thận SSRF và routing

Nếu endpoint được lắp từ dữ liệu request của client, kẻ tấn công có thể điều hướng adapter tới địa chỉ nội bộ. Base URL phải lấy từ cấu hình đáng tin, có allowlist/egress policy phù hợp. Trường hợp provider có regional endpoints, cần kiểm tra vùng được phép, TLS certificate, proxy và DNS policy.

### Timeout là một phần của contract

Một production client phải có connect timeout, read/response timeout hoặc deadline tổng, tùy HTTP client implementation. Chỉ dùng `RestClient.builder().build()` và suy luận timeout mặc định luôn thích hợp là sai. Có thể cấu hình `ClientHttpRequestFactory`, ví dụ:

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;

SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(1000);
factory.setReadTimeout(1500);

RestClient client = RestClient.builder()
    .baseUrl(baseUrl)
    .requestFactory(factory)
    .build();
~~~

Các số trên đơn vị millisecond trong ví dụ API tương ứng; chúng **không phải SLO phù hợp cho mọi provider**. Nếu service có deadline 2 giây cho toàn request, connect + read + retries phải nằm trong budget thực; không cấu hình ba lần retry 3 giây rồi hứa HTTP API trả trong 2 giây.

## 8. Test bằng Mockito: giữ đúng phạm vi nghiệp vụ

Trong một service test, giả lập `ShippingQuotes` có ích khi chỉ muốn biết logic đơn hàng sử dụng kết quả báo giá đúng:

~~~java
@Mock ShippingQuotes shippingQuotes;

@Test
void addsShippingFeeToOrderTotal() {
    when(shippingQuotes.quote(
        eq("req-test"), any(QuoteRequest.class)
    )).thenReturn(new ShippingQuote(25000L, "VND"));

    // Gọi service thật (các phụ thuộc khác thiết lập theo scope),
    // assert tổng tiền và transaction side effects phù hợp.
}
~~~

Test này **không chứng minh adapter HTTP**:

- Không serialize `QuoteRequest` thành JSON.
- Không gửi Authorization, Content-Type, `X-Request-ID`.
- Không parse response, status code hoặc lỗi transport.
- Không biết URL sandbox hay production.
- Không cho bằng chứng TLS, DNS hoặc credential hợp lệ.

Khi user story chỉ yêu cầu tính tổng tiền, test service với mock là nhanh, rõ và có giá trị. Nhưng khi user story yêu cầu tích hợp báo giá thật, cần ít nhất một test **giữ adapter thật** và dùng HTTP stub.

### Mock ở ranh giới nào?

Nếu test service domain, mock **port `ShippingQuotes`**. Nếu test adapter, mock **provider HTTP endpoint** bằng stub, **không mock chính `ShippingProviderAdapter`**. Nếu test app integration rộng hơn, giữ service, adapter, DB thật và thay đúng network boundary bằng HTTP stub. Tránh vô tình dùng `@MockitoBean ShippingQuotes` trong bài test vốn tuyên bố đang kiểm tra outbound HTTP: toàn bộ adapter sẽ bị bypass.

## 9. MockRestServiceServer: test request ở trong tiến trình

Spring Test hỗ trợ `MockRestServiceServer` để bắt/verify request phát từ `RestClient`/`RestTemplate` theo cấu hình phù hợp. Nó không cần mở một TCP port thật.

Ví dụ minh họa (thêm các static imports tương ứng của Spring Test):

~~~java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://placeholder.invalid");

MockRestServiceServer server =
    MockRestServiceServer.bindTo(builder).build();

RestClient client = builder.build();
ShippingQuotes adapter = new ShippingProviderAdapter(client);

server.expect(requestTo(
        "https://placeholder.invalid/v1/quotes"
    ))
    .andExpect(method(HttpMethod.POST))
    .andExpect(header("X-Request-ID", "req-42"))
    .andRespond(withSuccess(
        """
        {"amountMinor":25000,"currency":"VND"}
        """,
        MediaType.APPLICATION_JSON
    ));

ShippingQuote quote = adapter.quote(
    "req-42",
    new QuoteRequest("700000", 1500)
);

assertThat(quote.amountMinor()).isEqualTo(25000L);
server.verify();
~~~

**Phép test này chứng minh:** adapter tạo method/URL/header phù hợp và parse được body bằng HTTP message converters. Có thể thêm `content().json(...)`/request-body matchers để kiểm tra JSON đầu ra theo phiên bản Spring Test.

**Nó không chứng minh:** TCP connection, DNS/TLS handshake, proxy configuration, connection pool, socket timeout thực tế hoặc behavior của provider. Đừng gán cho `MockRestServiceServer` phạm vi rộng hơn điều nó kiểm chứng.

Nếu adapter cần xử lý status/errors chủ yếu, một HTTP stub chạy cổng thật có giá trị bổ sung. Với WebClient, sử dụng HTTP stub/MockWebServer hoặc cơ chế tương ứng; không cố dùng RestClient test tool một cách sai framework.

## 10. HTTP stub (WireMock): giữ adapter và network stack thật

WireMock chạy một HTTP server ở port động, nhận request thực từ `RestClient` và cho phép assert request journal. Nó không phải provider thật, nhưng cho phép kiểm tra network I/O, serializer và error mapping với dữ liệu độc lập, lặp lại được.

### 10.1. JUnit Jupiter adapter test

Ví dụ dùng WireMock API kiểu `WireMockServer`, JUnit Jupiter và AssertJ; cấu trúc test được tách khỏi Spring Boot context để chạy nhanh. Khi sử dụng cần dependency WireMock phù hợp JUnit/Java version.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

class ShippingProviderAdapterHttpTest {

    private WireMockServer provider;
    private ShippingProviderAdapter adapter;

    @BeforeEach
    void startStub() {
        provider = new WireMockServer(options().dynamicPort());
        provider.start();

        SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(1000);
        factory.setReadTimeout(1000);

        RestClient client = RestClient.builder()
            .baseUrl(provider.baseUrl())
            .requestFactory(factory)
            .defaultHeader(
                HttpHeaders.AUTHORIZATION,
                "Bearer stub-only-token"
            )
            .build();

        adapter = new ShippingProviderAdapter(client);
    }

    @AfterEach
    void stopStub() {
        provider.stop();
    }

    @Test
    void sendsRealHttpRequestAndParsesQuote() {
        provider.stubFor(post(urlEqualTo("/v1/quotes"))
            .willReturn(okJson("""
                {
                  "amountMinor": 25000,
                  "currency": "VND"
                }
                """)));

        ShippingQuote quote = adapter.quote(
            "it-request-123",
            new QuoteRequest("700000", 1500)
        );

        assertThat(quote.amountMinor()).isEqualTo(25000L);
        assertThat(quote.currency()).isEqualTo("VND");

        provider.verify(1, postRequestedFor(
                urlEqualTo("/v1/quotes"))
            .withHeader(
                "Authorization",
                equalTo("Bearer stub-only-token")
            )
            .withHeader(
                "X-Request-ID",
                equalTo("it-request-123")
            )
            .withHeader(
                "Content-Type",
                containing("application/json")
            )
            .withRequestBody(equalToJson("""
                {
                  "destinationPostalCode": "700000",
                  "weightGrams": 1500
                }
                """))
        );
    }

    @Test
    void mapsRateLimitToTemporaryFailureWithoutBlindRetry() {
        provider.stubFor(post(urlEqualTo("/v1/quotes"))
            .willReturn(aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "3")
            ));

        assertThatThrownBy(() ->
            adapter.quote(
                "it-429",
                new QuoteRequest("700000", 1500)
            )
        ).isInstanceOf(
            ProviderTemporarilyUnavailableException.class
        );

        provider.verify(1, postRequestedFor(
            urlEqualTo("/v1/quotes")
        ));
    }

    @Test
    void rejectsInvalidSuccessfulBody() {
        provider.stubFor(post(urlEqualTo("/v1/quotes"))
            .willReturn(okJson("""
                {
                  "amountMinor": -10,
                  "currency": "VND"
                }
                """)));

        assertThatThrownBy(() ->
            adapter.quote(
                "it-invalid-body",
                new QuoteRequest("700000", 1500)
            )
        ).isInstanceOf(ProviderContractException.class);
    }
}
~~~

### 10.2. Đọc đúng bằng chứng test

- `provider.baseUrl()` trỏ về **port động**, không phải endpoint sandbox.
- `RestClient` thật gửi POST qua socket tới HTTP server test.
- WireMock verify cả method, path, Authorization giả, correlation header và JSON request.
- Adapter thật parse response và tự kiểm tra giá trị.
- `429` được tạo chắc chắn, không phải đợi provider tình cờ rate-limit.
- `verify(1, ...)` bảo vệ không retry vô hạn theo tình huống hiện tại.
- Test vẫn **không chứng minh** provider thật sẽ trả JSON như stub: đó là nhiệm vụ contract evidence/sandbox smoke.

Không cần khởi động PostgreSQL/Kafka chỉ để test riêng adapter. Sự cô lập này giúp tìm lỗi nhanh: nếu WireMock test fail, nghi HTTP adapter; nếu full app test fail, xem cả transaction/side effects.

## 11. Bao phủ lỗi khó tại HTTP stub

Các lỗi sau rất quan trọng nhưng thường **không thể chủ động tạo** ở sandbox provider:

| Tình huống stub | Điều cần kiểm tra trong adapter | Điều cần tránh |
| --- | --- | --- |
| `200` JSON thiếu `amountMinor` | Báo contract error, không mặc định 0 | Tạo order với shipping giá 0 |
| `200` currency không hỗ trợ | Phân loại lỗi response | Convert currency theo phỏng đoán |
| `200` body sai JSON | Jackson parse error được xử lý an toàn | Log toàn payload nhạy cảm |
| `400`/`422` | Phân loại request bị từ chối | Retry mãi một payload không hợp lệ |
| `401`/`403` | Nhận diện lỗi credential/quyền | Công bố API key trong log |
| `429` + Retry-After | Backoff đúng policy, giới hạn thử lại | Retry đồng loạt gây bão |
| `500`/`502`/`503` | Thông báo lỗi dependency tạm thời | Biến thành HTTP 400 do khách hàng |
| TCP connect refused | Timeout/error transport rõ | Chờ vô hạn |
| Read timeout sau khi provider nhận request | Không giả định provider chưa xử lý | Retry thao tác không idempotent |
| Trả 202 + job ID | Async state machine khi contract quy định | Coi 202 là quote 200 có body |
| Response header sai media type | Client xử lý theo contract | Vô thức parse HTML error thành JSON |
| Redirect bất thường | Redirect policy/allowlist | Để token đi tới host ngoài ý muốn |
| Body quá lớn | Giới hạn payload và tài nguyên | OOM hoặc log nguyên body |

### Ví dụ kiểm tra timeout

Với `SimpleClientHttpRequestFactory.setReadTimeout(100)` trong một test riêng, HTTP stub có thể trả `200` nhưng trì hoãn response trên mức deadline đã định. Khi đó có thể assert một lỗi transport (thường Spring `ResourceAccessException` hoặc exception đã được adapter map) và số request nhận được. Đặt timeout đủ chênh lệch với delay và tránh `Thread.sleep(...)` phụ thuộc máy CI.

Timeout chưa cho biết provider có tạo side effect hay chưa. Một HTTP request có thể đã được server tiếp nhận và ghi dữ liệu **trước khi client hết thời gian chờ response**. Hãy coi đó là trạng thái *unknown outcome* và liên hệ với idempotency ở phần tiếp theo.

### Tránh stub quá lý tưởng

Nếu test stub luôn trả `200` với JSON do chính DTO hiện tại serialize ra, adapter có thể pass dù provider đã đổi field name. Sử dụng **fixture contract được kiểm chứng độc lập** (tài liệu provider, mẫu sandbox được phê duyệt và ẩn thông tin nhạy cảm) làm dữ liệu stub. Mọi thay đổi fixture nên được review như thay đổi giao diện tích hợp.

## 12. Timeout, retry, rate limit và idempotency: test được mà không làm phiền sandbox

Không nên dùng sandbox thật để tạo ra hàng nghìn request nhằm “kiểm tra rate limit”, cố làm provider quá tải hoặc chờ một lỗi `502` hiếm gặp. Những điều kiện đó thuộc test adapter bằng HTTP stub hoặc fault proxy có kiểm soát. Sandbox có thể giới hạn quota, chặn tài khoản hoặc tác động đến các team khác dùng chung sandbox.

### 12.1. Timeout không chứng minh giao dịch thất bại

Một điểm đặc biệt nguy hiểm với HTTP `POST`:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Provider as Provider API
    participant DB as Provider storage
    App->>Provider: POST /payments, idempotency-key=K
    Provider->>DB: Tạo giao dịch
    DB-->>Provider: Đã commit
    Note over App,Provider: Response bị rớt hoặc timeout
    App--xProvider: Không nhận HTTP response
    Note over App: Không biết provider đã xử lý hay chưa
~~~

Nếu client timeout, có ít nhất ba khả năng:

1. Request chưa đến được provider.
2. Provider đã nhận nhưng từ chối/rollback.
3. Provider đã hoàn tất side effect nhưng response bị mất.

Vì vậy, **timeout không đồng nghĩa giao dịch không xảy ra**. Với thao tác tạo payment, label, shipment hoặc gửi SMS, retry tự động có thể tạo duplicate side effect nếu provider không có idempotency contract.

### 12.2. Chính sách retry phải được xác minh độc lập

| Loại thao tác/lỗi | Có thể retry? | Điều kiện cần |
| --- | --- | --- |
| GET read-only bị `503` | Thường có, với giới hạn | Deadline, backoff, jitter, retry budget |
| POST tạo báo giá không tạo side effect | Tùy hợp đồng provider | Provider xác nhận idempotent hoặc không có side effect |
| POST tạo shipment/charge | Không được mặc định | Idempotency key ổn định, API truy vấn trạng thái hoặc reconciliation |
| `400`/`422` invalid payload | Không nên retry nguyên payload | Phải sửa input/contract |
| `401` token hết hạn | Có thể refresh token đúng policy | Không lặp vô hạn; không lộ credential |
| `429` | Chỉ theo quota/rate policy | Tôn trọng `Retry-After` nếu có, backoff/jitter |
| `500` | Có thể là trạng thái không rõ | Kiểm tra tài liệu provider, idempotency/reconciliation |
| Read timeout sau gửi request | Unknown outcome | Retry cùng key nếu provider bảo đảm; không tạo key mới |

Một vòng retry phải có:

- **Max attempts**, không chạy vô hạn.
- Deadline tổng và giới hạn concurrent requests.
- Exponential backoff + jitter nếu phù hợp; không làm mọi CI worker bắn cùng thời điểm.
- Phân loại `retryable`/`non-retryable` theo hợp đồng provider.
- Cơ chế chặn retry không an toàn, nhất là thao tác tạo side effect.
- Correlation ID và idempotency key ổn định giữa các lần retry cùng một nghiệp vụ.

### 12.3. Test bằng stub, assert số request thực

Ví dụ muốn kiểm tra ba lần thử trên HTTP `503` rồi thành công. WireMock có thể được cấu hình trả tuần tự theo scenario; JUnit đợi pipeline/policy hoàn tất, rồi assert `provider.verify(3, postRequestedFor(...))` và key vẫn không đổi ở cả ba request.

Nếu application **không** có retry policy, `verify(1, ...)` là assertion đúng. Không tự thêm retry vào test để làm nó xanh.

Với request có side effect, hãy assert cùng một `Idempotency-Key` ở mọi attempt. Nếu provider trả `202 Accepted` với operation ID, adapter/service phải lưu hoặc tra cứu trạng thái thay vì biến `202` thành “đã commit hoàn tất” khi chưa có bằng chứng.

### 12.4. Chính sách idempotency phải có bằng chứng riêng

Một thiết kế có thể là:

~~~text
Application requestKey=ORDER-123
    -> Provider POST /shipments (Idempotency-Key=ORDER-123)
    -> Timeout sau khi provider nhận request
    -> Application GET /shipments/by-key/ORDER-123
    -> Nếu đã có shipment: dùng lại ID cũ
    -> Nếu chưa có và provider cho retry: POST cùng key
~~~

Đường `GET /shipments/by-key/...` chỉ là ví dụ, **không phải endpoint chuẩn** của mọi nhà cung cấp. Có provider hỗ trợ idempotency header, có nơi chỉ hỗ trợ client reference, có nơi hoàn toàn không có tra cứu. Khi chưa xác minh hợp đồng thật, không tự suy đoán rằng retry an toàn.

## 13. Sandbox nhà cung cấp: kiểm chứng điều gì và không kiểm chứng điều gì?

Sandbox là môi trường do provider vận hành, thường cung cấp API thật hoặc gần thật để đối tác kiểm tra tích hợp trước khi production. Mức tương đồng **khác nhau tùy nhà cung cấp**.

| Khía cạnh | HTTP stub do ta kiểm soát | Provider sandbox | Provider production |
| --- | --- | --- | --- |
| JSON/status test tự định nghĩa | Toàn quyền | Theo tài liệu và behavior sandbox | Theo hệ thống production |
| Authentication provider | Stub chỉ xác minh format/header | Có thể dùng auth server/key sandbox thật | Key, quota và security production |
| TLS/DNS/routing thực | Thường là local HTTP | TLS/DNS ngoài máy thật | TLS/DNS production |
| Latency và uptime | Kiểm soát được | Phụ thuộc hệ ngoài | Phụ thuộc production |
| Forced `429`/`502`/network reset | Chủ động dựng được | Thường không được phép tạo ép | Không nên cố tạo trên production |
| Dữ liệu/tiền hàng | Fixture hoàn toàn giả | Có thể là giao dịch giả hoặc mô phỏng | Giao dịch thật và hậu quả thật |
| Webhook | Có thể phát callback giả | Tùy chức năng sandbox | Callback production |
| Quota/rate limit | Do test cấu hình | Quota sandbox riêng | Quota production khác |
| Version/feature flags | Theo fixture | Có thể khác production | Chính sách production thực |
| Cleanup/reset | Toàn quyền | Theo công cụ/API được provider hỗ trợ | Có thể không thể hoàn tác |

### Sandbox xanh là bằng chứng có phạm vi

Nếu sandbox test gửi một request hợp lệ và nhận response `200`, nó chứng minh **tại thời điểm chạy**, đối với test account/dữ liệu/region/scenario đó:

- Endpoint sandbox nhận được request.
- Authentication/network/serializer ở đường đi ấy hoạt động.
- Payload hiện tại được provider sandbox xử lý.
- Response thỏa một số điều kiện mà test assert.

Nó **không chứng minh** toàn bộ region, payment method, warehouse, feature hoặc quota trên production đều có hành vi giống sandbox. Có provider dùng simulator trong sandbox, bỏ qua kiểm tra fraud, không phát webhook thật, hoặc dữ liệu giá được cố định. Một số sandbox phản hồi ngẫu nhiên nhằm mô phỏng tiến trình; một số khác có “test card”, “test address”, “magic values” làm thay đổi kịch bản. Chỉ dùng các khả năng **được provider công bố**.

### Đừng đồng nhất sự tồn tại sandbox với cam kết SLA

Sandbox thường không có uptime/SLA như production, có thể bị reset dữ liệu, thay đổi fixture hoặc bảo trì. Nếu PR bắt buộc sandbox xanh mọi lần, pipeline sẽ phụ thuộc vào hạ tầng ngoài không do team kiểm soát. Cần chọn cadence và gating hợp lý, đồng thời có cách phân biệt **provider outage** với **contract regression**.

## 14. Thiết kế sandbox smoke test an toàn, có opt-in

Mục đích của sandbox smoke là xác nhận **một tập nhỏ hợp đồng live**, không tạo tải và không cố “kiểm thử mọi lỗi” trên provider. Hãy dùng account và secrets sandbox riêng, yêu cầu cho phép egress tới host sandbox, bảo đảm không trỏ nhầm production.

### 14.1. Preflight bắt buộc

Trước khi gọi provider:

1. Xác nhận rõ **sandbox base URL** thuộc danh sách endpoint cho phép, dùng HTTPS và region đúng.
2. Xác nhận key là **sandbox credential**, không được lấy chung biến với production.
3. Chuẩn bị test account và địa chỉ/test SKU được provider tài liệu hóa; dữ liệu giả có quyền sử dụng.
4. Biết request có tạo shipment, charge, email, webhook hay không; với destructive/side-effect API, có cleanup hoặc idempotency.
5. Giới hạn số request, concurrency, tần suất và thời điểm chạy theo hạn mức provider.
6. Chặn logging request body/header chứa secret, PII hoặc account identifier.
7. Tạo correlation ID riêng, nhưng không dùng lại toàn bộ ID cố định nhiều ngày nếu provider lưu trạng thái theo key.
8. Đảm bảo pipeline **không gọi production host** dù người dùng nhập nhầm environment variable.

### 14.2. Ví dụ JUnit sandbox test được bật có chủ đích

Sử dụng JUnit 5 `@Tag` và `@EnabledIfEnvironmentVariable`. Test chỉ chạy khi biến `RUN_PROVIDER_SANDBOX_TESTS` bằng đúng chuỗi `true`; nếu đã bật mà thiếu cấu hình thì **fail rõ**, không âm thầm skip.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.util.UUID;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

@Tag("provider-sandbox")
@EnabledIfEnvironmentVariable(
    named = "RUN_PROVIDER_SANDBOX_TESTS",
    matches = "true"
)
class ParcelQuoteSandboxIT {

    private static String requiredEnv(String name) {
        String value = System.getenv(name);

        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing sandbox configuration: " + name
            );
        }

        return value;
    }

    @Test
    void sandboxStillAcceptsDocumentedQuoteRequest() {
        String baseUrl = requiredEnv(
            "PARCELQUOTE_SANDBOX_BASE_URL"
        );
        String token = requiredEnv(
            "PARCELQUOTE_SANDBOX_TOKEN"
        );
        String postalCode = requiredEnv(
            "PARCELQUOTE_SANDBOX_TEST_POSTAL_CODE"
        );

        URI endpoint = URI.create(baseUrl);

        // Trong production test harness:
        // kiểm tra host bằng allowlist sandbox cụ thể
        // do tổ chức phê duyệt, không chỉ scheme.
        if (!"https".equalsIgnoreCase(endpoint.getScheme())) {
            throw new IllegalStateException(
                "Sandbox endpoint must use HTTPS"
            );
        }

        RestClient client = RestClient.builder()
            .baseUrl(baseUrl)
            .defaultHeader(
                HttpHeaders.AUTHORIZATION,
                "Bearer " + token
            )
            .build();

        ShippingQuotes adapter =
            new ShippingProviderAdapter(client);

        ShippingQuote quote = adapter.quote(
            "sandbox-it-" + UUID.randomUUID(),
            new QuoteRequest(postalCode, 1500)
        );

        assertThat(quote.amountMinor())
            .isGreaterThanOrEqualTo(0L);
        assertThat(quote.currency())
            .isIn("VND", "USD");
    }
}
~~~

**Chú ý:** đây là ví dụ về **một provider giả định**. Postal code từ môi trường cần là giá trị sandbox mà nhà cung cấp thực sự cho phép. Test này cũng cần deadline/timeout cho HTTP client, egress allowlist được triển khai thật, quota và loại request không có tác dụng phụ ngoài mong đợi. Kiểm tra `https` trong code chỉ là bước tối thiểu **chưa đủ** ngăn gửi nhầm production host: triển khai thật phải dùng **allowlist host sandbox và separation secrets**.

### 14.3. Assertion không nên viết trong live sandbox smoke

Không nên assert “phí phải luôn chính xác 25.000 VND” nếu provider có quyền thay đổi tariff, thời gian, tax hoặc mô phỏng giá. Hãy assert contract ổn định: response parse được, field required có, đơn vị tiền được hỗ trợ, amount trong miền giá trị hợp lệ và case business status được tài liệu hóa. Một phép thử contract **có thể** assert số tiền cố định nếu provider có dedicated deterministic fixture được cam kết.

Đừng chạy các case “thử mọi postal code”, “cố phát sinh 429” hay “tạo 10.000 shipments rồi xóa” trên sandbox không được phép. Những ca đó thuộc HTTP stub và performance lab được cấp quyền.

### 14.4. Khi sandbox cần tạo tài nguyên

Với API tạo shipment, payment, user hoặc file:

- Dùng account/namespace riêng; đặt external reference/idempotency key duy nhất theo CI run.
- Assert create response và lưu resource ID để cleanup qua API sandbox được hỗ trợ.
- Dọn cả khi test fail qua `finally`/teardown khi thực hiện được, và có TTL/sweeper dự phòng khi CI runner chết.
- Nếu có bước “cancel” không hoàn tác một số side effect (ví dụ email, webhook), vẫn phải tính đó là tác động thật trong sandbox.
- Không chạy nhiều test song song cùng sửa một sandbox resource hoặc webhook endpoint nếu provider không hỗ trợ isolation.

## 15. Full application integration với PostgreSQL và HTTP stub

Adapter test phần 10 xác minh ranh giới outbound, nhưng chưa chứng minh tương tác giữa **OrderController → OrderApplicationService → PostgreSQL → ShippingProviderAdapter**. Để kiểm tra cả đường đó, ta có thể khởi động Spring Boot application và PostgreSQL Testcontainers, **giữ ShippingProviderAdapter thật**, thay chỉ endpoint provider bằng WireMock.

~~~mermaid
flowchart LR
    T["JUnit HTTP client"] --> APP["Spring Boot RANDOM_PORT"]
    APP --> S["OrderApplicationService thật"]
    S --> DB[("PostgreSQL Testcontainers")]
    S --> AD["ShippingProviderAdapter thật"]
    AD --> WM["WireMock HTTP server cổng động"]
    DB --> O["orders + outbox_events"]
    WM -. "Không kết nối ra Internet" .-> STOP["Provider sandbox"]
~~~

### 15.1. Khung setup JUnit/Spring TestContext

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

import com.github.tomakehurst.wiremock.WireMockServer;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderShippingProviderIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private static final WireMockServer provider =
        new WireMockServer(options().dynamicPort());

    static {
        provider.start();
    }

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "shipping.provider.base-url", provider::baseUrl
        );
        registry.add(
            "shipping.provider.api-key", () -> "stub-only-token"
        );
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void resetProviderJournal() {
        provider.resetAll();
    }

    @Test
    void providerUnavailableDoesNotCommitOrderOrOutbox() {
        provider.stubFor(post(urlEqualTo("/v1/quotes"))
            .willReturn(aResponse().withStatus(503)));

        String requestKey = "IT-" + UUID.randomUUID();

        HttpHeaders headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        // API request này là DTO minh họa của ứng dụng.
        var payload = Map.of(
            "customerId", "C-IT",
            "destinationPostalCode", "700000",
            "weightGrams", 1500
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(payload, headers),
            String.class
        );

        // Giả định @RestControllerAdvice ánh xạ lỗi provider
        // tạm thời thành 503 theo contract của ứng dụng.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );

        assertThat(orders).isZero();
        assertThat(outbox).isZero();

        provider.verify(1, postRequestedFor(
            urlEqualTo("/v1/quotes")
        ));
    }

    @AfterAll
    static void stopProviderStub() {
        provider.stop();
    }
}
~~~

### 15.2. Những giả định phải đáp ứng khi áp dụng

Đoạn code là **khung integration test**, chưa phải một module chạy độc lập. Nó cần:

- `OrderController`, service tạo đơn, bảng `orders`/`outbox_events` và migration thật.
- Bean `ShippingProviderAdapter` được cấu hình bằng `shipping.provider.base-url` động, và application `@RestControllerAdvice` map provider failure sang `503`.
- Business path có thể nhận request trên, hoặc DTO/fixture phải được điều chỉnh đúng contract thật.
- Publisher nền bị dừng **theo feature flag do ứng dụng định nghĩa** để tránh nó xử lý outbox trước assertion (property ở đây không phải cờ Spring Boot mặc định). Với test Kafka end-to-end thì để publisher hoạt động và assert broker.
- Fixture đầu vào (customer, SKU, account...) phải được setup/commit nếu business logic cần; không tự nhét fixture vào migration sản phẩm.
- Nếu test sinh order trước lúc provider fail, transaction phải rollback đúng; nếu service đã commit trước khi gọi provider, test cần kỳ vọng khác theo state machine được công bố, **không ép một assertion sai kiến trúc**.

Điều đã chứng minh khi test được cấu hình/hoàn thiện: HTTP inbound thật, service thật, outbound HTTP adapter thật gửi tới stub, PostgreSQL transaction không commit dữ liệu ngoài mong đợi khi phụ thuộc ngoài lỗi.

Điều **chưa** chứng minh: TLS/credentials sandbox thật, response provider thật, live webhook và Kafka (nếu publisher bị tắt). Những mục tiêu đó cần test đúng ranh giới riêng.

### 15.3. Vì sao không dùng @Transactional để dọn HTTP test?

Với `RANDOM_PORT`, HTTP request thường được xử lý bởi server thread và transaction riêng. `@Transactional` trên JUnit method **không rollback** thay đổi do server đã commit. Dùng requestKey/owner riêng, cleanup theo khóa ngoại hoặc database container disposable. Nếu có tài nguyên ngoài như Kafka message hoặc sandbox shipment, PostgreSQL rollback cũng không dọn được chúng.

## 16. WebClient/reactive adapter cũng cần boundary đúng

Nếu project dùng Spring WebFlux, adapter có thể trả `Mono<ShippingQuote>` và dùng `WebClient`. Vẫn có hai mô hình:

- **Test WebClient adapter + HTTP stub thật:** kiểm tra request, header, JSON body, error mapping, timeout và cancellation trong reactive publisher.
- **Sandbox smoke:** subscribe vào publisher để thật sự gửi request tới provider sandbox, có deadline và test isolation.

Ví dụ về **một phép assert cho reactive adapter giả định**:

~~~java
Mono<ShippingQuote> result = reactiveShippingAdapter.quote(
    "req-123",
    new QuoteRequest("700000", 1500)
);

StepVerifier.create(result)
    .expectNextMatches(quote ->
        quote.amountMinor() >= 0
        && quote.currency().equals("VND")
    )
    .verifyComplete();

// Sau khi publisher hoàn tất, HTTP stub verify request.
~~~

`reactiveShippingAdapter` là một adapter do ứng dụng định nghĩa, không phải bean mặc định của Spring; ví dụ cần WireMock/MockWebServer và implementation tương ứng. Không gọi `subscribe()` fire-and-forget trong service chỉ để kích hoạt outbound HTTP rồi trả một Mono khác: lỗi, cancellation và context có thể bị tách khỏi request. Với WebFlux, đừng gọi `block()` trên event-loop thread. `StepVerifier` ở test là cách phù hợp để subscribe/đợi tín hiệu.

### Context và trace header

Reactor Context và trace context không tự đi qua HTTP network. Nếu adapter phải truyền `traceparent`, `X-Request-ID` hoặc correlation header, hãy kiểm tra **outbound request thật tại HTTP stub**. Một unit test chỉ đặt Reactor Context nhưng không verify header không chứng minh provider nhận metadata đó.

## 17. Webhook và quy trình bất đồng bộ: sandbox cần chuẩn bị khác

Nhiều provider không hoàn tất nghiệp vụ bằng response đầu tiên:

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant SAN as Sandbox provider
    participant WH as Webhook receiver
    APP->>SAN: POST /shipments
    SAN-->>APP: 202 Accepted + operationId
    Note over SAN: Provider xử lý bất đồng bộ
    SAN->>WH: Webhook shipment.ready
    WH->>WH: Verify signature, deduplicate, persist
    WH-->>SAN: 2xx acknowledge
    APP->>APP: Đọc trạng thái đã xử lý
~~~

Ở đây có ít nhất **hai hợp đồng độc lập**:

1. **Outbound:** ứng dụng gửi create request và nhận `202`/operation ID.
2. **Inbound:** provider gửi webhook với chữ ký, headers, payload, retry và event ID.

Một HTTP stub có thể mô phỏng webhook, phát duplicate, sai chữ ký, out-of-order events và timeout callback. Một sandbox test mới chứng minh provider sandbox thật phát webhook theo đường được cấu hình.

### Không trông đợi sandbox gọi localhost

Provider chạy trên Internet thường không thể gọi `http://localhost:8080/webhook` của máy developer hoặc CI container. Cần một callback endpoint **được cấp phép**, có HTTPS và routing/egress phù hợp, hoặc dịch vụ nhận webhook tạm có kiểm soát được tổ chức cho phép. Không tự mở tunnel public rồi đưa secret/endpoint nội bộ ra Internet nếu chưa được phê duyệt.

### Những assertion đúng cho webhook

- Event có type và ID phù hợp, payload parse được.
- Chữ ký được xác minh bằng **sandbox signing secret** riêng, không bỏ kiểm tra signature cho dễ test.
- Duplicate cùng event ID không tạo payment/shipment thứ hai.
- Các event out-of-order không ghi lùi trạng thái.
- Webhook handler trả acknowledge đúng và lưu dấu xử lý bền theo policy.
- Test chờ event bằng polling có timeout/deadline; không dùng `Thread.sleep` cứng để đoán callback đã đến.
- Cleanup resource provider sandbox sau test nếu API hỗ trợ; không để sandbox tích lũy dữ liệu vô hạn.

Nếu sandbox không cung cấp webhook thật hoặc có latency không được cam kết, dùng HTTP stub kiểm tra inbound handler chi tiết; sandbox chỉ test những chức năng được provider tài liệu hóa, không tuyên bố nó đã bao phủ toàn bộ workflow.

## 18. Contract fixtures và phát hiện provider contract drift

HTTP stub là mô hình do ta vận hành. **Nếu mô hình không được đối chiếu với nhà cung cấp**, nó có thể trở thành “một API do team tự tưởng tượng ra”: test luôn xanh nhưng production vẫn lỗi khi provider thay field, status hoặc semantics.

Cần nối hai hoạt động:

- **Local adapter contract tests** chạy với dữ liệu chuẩn cố định, độc lập, lặp lại được.
- **Sandbox contract verification** định kỳ kiểm tra những giả định quan trọng, có bằng chứng mới từ endpoint sandbox thật.

### 18.1. Một golden fixture tốt bao gồm gì?

Ví dụ cây tài nguyên *mang tính minh họa*:

~~~text
src/test/resources/provider-contract/
  parcelquote/
    v1/
      quote-request-valid.json
      quote-response-200.json
      quote-rejection-422.json
      quote-rate-limit-429.json
      webhook-shipment-ready.json
      expected-headers.txt
~~~

Mỗi fixture cần có provenance: phiên bản provider API, ngày/tài liệu xác minh, endpoint, scenario, các trường đã redacted và giới hạn semantics. Nếu lấy từ sandbox, phải loại token, cookie, địa chỉ/email thật và thông tin nhạy cảm. **Không commit raw HTTP cassette có bearer token** vào repository.

Test adapter dùng golden response làm input rồi assert domain output theo oracle đã được review. Không tạo fixture bằng cách serialize chính DTO production hiện tại rồi coi đó là nguồn độc lập: nếu DTO sai field name, fixture và code sẽ cùng sai.

### 18.2. Contract drift có nhiều hình thức

| Thay đổi ở provider | Parser có thể vẫn chạy? | Rủi ro nghiệp vụ |
| --- | --- | --- |
| Thêm field optional | Có, nếu reader tolerant | Thường thấp, nhưng có thể đổi logic mặc định |
| Bỏ field `amountMinor` | Có thể deserialize null | Adapter phải reject, không coi là 0 |
| Đổi `amountMinor` từ integer sang decimal string | Không bảo đảm | Sai đơn vị và rounding |
| Giữ field nhưng đổi đơn vị tiền | Có thể | **Semantic breaking change** |
| Thêm enum `PENDING_REVIEW` | Parser hoặc switch có thể fail | Lệch state machine |
| Đổi lỗi rate limit từ 429 sang 200 + body | HTTP client có thể hiểu nhầm thành công | Retry/alerting sai |
| Đổi URL hoặc yêu cầu API version header | Có thể bị 404/406 | Không gọi được provider |
| Chỉ sandbox nhận một feature, production không | Sandbox xanh | Production không hỗ trợ |
| Đổi webhook signing algorithm | Outbound vẫn xanh | Inbound handler reject hoặc thiếu bảo mật |
| Đổi quota/Retry-After semantics | Parser vẫn xanh | Bão request hoặc giảm reliability |

**Structural compatibility không thay semantic compatibility.** Cần test cả unit/currency, idempotency, trạng thái chuyển tiếp, thời điểm event và tác dụng phụ, không chỉ JSON fields.

### 18.3. Không snapshot-diff nguyên body một cách ngây thơ

Sandbox response có thể có ID ngẫu nhiên, timestamp hiện hành, biểu phí biến động, link tạm, chữ ký/nonce, danh sách dynamic hoặc field riêng cho account/region. Do đó nên kiểm tra **JSON Schema, type, required fields, enum và semantic invariants**; chỉ so exact body khi provider có deterministic fixture được cam kết.

Exact snapshot phù hợp với **stub response đã chốt hợp đồng**. Với live sandbox, cách so exact JSON thường tạo test flaky không tương ứng với breaking change thực.

### 18.4. Contract verification vòng hai chiều

~~~mermaid
flowchart TD
    D["Tài liệu/contract provider đã xác minh"] --> F["Golden fixtures có version"]
    F --> L["Local adapter tests + HTTP stub"]
    S["Sandbox smoke theo lịch/opt-in"] --> E["Bằng chứng schema hiện tại"]
    E --> R{"Khớp contract?"}
    R -->|"Có"| K["Giữ fixture và ngày xác minh"]
    R -->|"Không"| I["Triage: sandbox drift hay adapter bug"]
    I --> U["Review cập nhật fixture và adapter"]
    U --> L
    U --> D
~~~

Nếu sandbox phát hiện khác biệt, **không tự động ghi đè golden fixtures** theo response mới rồi làm toàn suite xanh. Cần xem tài liệu provider, release notes, môi trường/feature flags và các consumer/version đang hoạt động để quyết định đó là lỗi contract hay biến động sandbox có chủ đích.

## 19. Phân tầng CI để vừa ổn định vừa có bằng chứng live

Một CI pipeline hợp lý không biến mọi pull request thành phép kiểm tra uptime của provider sandbox; đồng thời cũng không nên chỉ dựa mãi vào HTTP stub mà không có bằng chứng live.

| Tầng CI | Thời điểm đề xuất | Dependency | Vai trò |
| --- | --- | --- | --- |
| Unit service | Mỗi PR | Mockito/fake port | Quy tắc nghiệp vụ nhanh và ổn định |
| Adapter request test | Mỗi PR | `MockRestServiceServer` phù hợp | URL, method, body, header, converters |
| Adapter HTTP integration | Mỗi PR | WireMock/MockWebServer | HTTP transport, error mapping, timeout |
| Application integration | Mỗi PR hoặc chọn lọc | PostgreSQL/Kafka Testcontainers + HTTP stub | Transaction, DB/outbox và adapter thật |
| Provider sandbox smoke | Lịch, pre-release hoặc opt-in | Endpoint/key sandbox thật | Contract live tại thời điểm chạy |
| Sandbox async workflow | Lịch/chạy thủ công được cấp quyền | Sandbox + webhook receiver | Provider callbacks và cleanup |
| Production canary | Theo quy trình vận hành riêng | Production | Quan sát có policy, không phải JUnit PR tùy tiện |

Những nhịp này là **gợi ý thiết kế CI**, tùy mức độ rủi ro nghiệp vụ, quota sandbox và chính sách vận hành. Không cố chạy nightly khi provider không hỗ trợ hoặc chi phí lớn.

### 19.1. Tách tag và cấu hình

- Local tests là mặc định, không cần sandbox token.
- Test `@Tag("provider-sandbox")` chỉ chạy trong workflow được cấp quyền với `RUN_PROVIDER_SANDBOX_TESTS=true`.
- CI có thể exclude tag đó cho pull request từ fork hoặc môi trường không có trusted secrets.
- Workflow sandbox giới hạn requests/concurrency và ghi rõ sandbox host được phép.
- Secret được inject lúc chạy và bị masking; không in environment dumps hay Authorization.
- Nếu workflow **bắt buộc sandbox** đã bật mà thiếu token, fail rõ là lỗi cấu hình; đừng dùng assumption để âm thầm skip.
- Khi provider sandbox lỗi ngoài ý muốn, triage thành **dependency blocker**; không sửa assertion một cách tùy tiện để ép xanh.

### 19.2. Các loại lỗi cần phân biệt

| Dấu hiệu | Khả năng cao | Bước kiểm chứng |
| --- | --- | --- |
| Unit/WireMock đều đỏ | Code/contract ứng dụng regress | So JUnit assertion với code và fixture |
| Local xanh, sandbox 401 | Credential/scope/expiry | Kiểm tra sandbox key và quyền, không log key |
| Local xanh, sandbox 404 | Endpoint/version/region sai | So URL allowlist và provider docs |
| Sandbox 429 | Quota/burst tài khoản test | Kiểm tra rate policy, tần suất run |
| Sandbox 5xx/timeout nhiều client | Provider sandbox outage/network | Đối chiếu provider status khi có, không đoán |
| Sandbox 200 nhưng parse fail | Contract drift/data shape | Lưu bằng chứng đã redacted, so schema |
| Sandbox thiếu webhook | Callback routing/signature/timing hoặc không hỗ trợ | Test inbound bằng stub, kiểm tra provider config |
| Full app test fail, WireMock adapter pass | Transaction, fixture, wiring, service policy | Kiểm tra inbound HTTP, DB và outbox |
| Pass riêng, fail khi song song | Shared stub journal, quota hoặc fixture | Isolate resource/account/key |
| Retry test flaky | Timing phụ thuộc sleep/network | Stub scenario deterministic, deadline rõ |

### 19.3. Sandbox có nên là release gate?

Với API ít rủi ro, sandbox outage có thể không nên block mọi PR nếu unit/adapter/full-app integration đã xanh và không có thay đổi contract. Với tích hợp thanh toán hoặc giao dịch quan trọng, pre-release sandbox smoke có thể là gate bắt buộc. Hãy quy định **trước khi xảy ra lỗi**, bao gồm owner xử lý, tần suất, tiêu chí fail-vs-blocked và kế hoạch fallback. Không gắn nhãn “flaky” cho mọi lần provider bất thường rồi bỏ qua evidence.

## 20. Các sai lầm phổ biến và phương pháp chẩn đoán

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Mock `ShippingProviderAdapter` rồi gọi là HTTP adapter test | Bỏ qua toàn bộ HTTP path | Giữ adapter, thay endpoint bằng stub |
| Chỉ verify `RestClient.post()` mock method | Không biết URL/body/headers thật | MockRestServiceServer hoặc HTTP stub |
| Chỉ test `200` | Bỏ qua 4xx/5xx, timeout, parser | Ma trận deterministic errors |
| Gọi sandbox trong mọi unit test | Chậm, flaky, quota/side effects | Tách opt-in live suite |
| Token sandbox viết trong source | Lộ secret, khó rotate | Secret manager/CI environment |
| Sandbox gọi nhầm production URL | Có thể gây tác động thật | Host allowlist, credential/egress separation |
| Assert live amount/timestamp cố định | Provider data có thể thay đổi | Assert invariants/committed fixtures |
| Cố kích hoạt 429 bằng flood traffic | Rủi ro bị khóa hoặc vi phạm chính sách | Stub trả 429 |
| Retry POST sau timeout không idempotency | Tạo giao dịch trùng | Stable key, tra cứu/reconciliation |
| Biến mọi lỗi provider thành 400 | Đổ lỗi sai cho client | Domain mapping đúng hợp đồng |
| Thiếu amount được mặc định 0 | Tính tiền sai | DTO nullable + validation |
| In Authorization vào CI log | Lộ secret | Masking và safe metadata |
| Stub response tạo từ chính DTO ứng dụng | Contract test vòng tròn | Golden fixture độc lập |
| Sandbox xanh là “production certified” | Sandbox khác production | Giới hạn claim, release policy |
| Shared WireMock resetAll khi parallel | Xóa mapping của test khác | Stub riêng/namespace/concurrency control |
| HTTP test dựa rollback JUnit | Server đã commit độc lập | Cleanup theo owner/DB disposable |
| Webhook async kiểm bằng sleep | Flaky | Polling có deadline, đúng event ID |
| Dùng provider API để seed tùy tiện | Sandbox có side effect thật | Documented fixtures/cleanup |
| Bỏ qua teardown lỗi sandbox | Resource tích lũy qua runs | Cleanup có owner và fallback |

**False green:** stub trả đúng JSON do ta tự dựng sai, hoặc test dùng Mockito tại ranh giới đáng ra cần HTTP thật.

**False red:** sandbox downtime, quota, shared test account hoặc async callback chậm khiến CI thất bại dù code không đổi.

Cách xử lý là **phân tầng test**, giữ local adapter tests deterministic và bổ sung sandbox verification nhỏ, có điều kiện và được quản lý như external dependency check.

## 21. Bài tập thực hành: tích hợp nhà cung cấp vận chuyển mới

Bạn phát triển ứng dụng Java/Spring Boot với hai endpoint:

~~~text
POST /orders
GET  /orders/{id}
~~~

Để tạo order, hệ thống dùng API nhà cung cấp giả định:

~~~text
POST /v1/quotes
POST /v1/shipments
GET  /v1/shipments/{providerShipmentId}
~~~

Ứng dụng lưu `orders`/`outbox_events` trong PostgreSQL rồi gửi `OrderCreated` lên Kafka. Provider sandbox hỗ trợ tạo shipment giả và webhook trạng thái sau một khoảng trễ không cố định. Đôi lúc tài khoản sandbox bị `429` vì các team cùng sử dụng quota.

### Yêu cầu thiết kế

1. Tách các port `ShippingQuotes` và `ShipmentCreator` cùng HTTP adapter tương ứng. Xác định nơi map HTTP status và transport exception thành domain-level errors.
2. Với quote API, chọn các trường hợp test bằng Mockito, `MockRestServiceServer`, WireMock và sandbox.
3. Xác định fixture nào thuộc PostgreSQL của ứng dụng, fixture nào thuộc test account sandbox.
4. Viết WireMock stub cho `200` hợp lệ, `422` không hợp lệ, `503` tạm thời và response thiếu amount.
5. Assert request thật có Authorization, `X-Request-ID`, JSON body và đúng số lần gửi.
6. Nếu `POST /shipments` timeout **sau khi provider đã tạo shipment**, mô tả bước cần làm trước khi retry.
7. Viết full application integration test giữ controller/service/PostgreSQL/adapter thật và chỉ thay provider bằng HTTP stub, rồi assert orders/outbox/stock.
8. Thiết kế sandbox smoke có opt-in, tạo đúng một shipment giả bằng documented test input, kiểm tra ID và dọn tài nguyên.
9. Thiết kế inbound webhook test có callback HTTPS được cấp phép, chữ ký, idempotency, retry và deadline.
10. Chọn CI matrix cho PR, chạy theo lịch, và trước release; phân biệt dependency outage với regression.

### Gợi ý đáp án

| Vấn đề | Hướng xử lý |
| --- | --- |
| Ports/adapters | Domain ports ổn định; adapter chuyển JSON/status/transport sang domain outcomes |
| Service test | Mockito tại port để kiểm tra nghiệp vụ, không tuyên bố đã test HTTP |
| Adapter contract | HTTP stub cổng động, assert endpoint/header/body/response thật |
| HTTP lỗi | Stub chủ động trả 422, 429, 5xx, malformed body, timeout |
| PostgreSQL fixture | Request key, SKU và order ID riêng theo test; commit trước HTTP request |
| Sandbox fixture | Account riêng, documented test data, idempotency key/cleanup |
| Shipment timeout | Unknown outcome; stable key và lookup/reconciliation theo provider docs |
| Application integration | PostgreSQL Testcontainers + adapter thật + WireMock; assert DB/outbox |
| Sandbox live | Opt-in, secrets sandbox, HTTPS host allowlist, ít request |
| Webhook | Signature verification, event ID, duplicate handling, polling deadline |
| CI | PR local deterministic; sandbox lịch/opt-in; pre-release gate theo business risk |

### Một ví dụ test case đầu-cuối phải được review

**Given:** khách hàng `C-IT` và sản phẩm `SKU-IT-X` đã được tạo trong PostgreSQL test với stock đủ dùng; request key `it-order-123` chưa tồn tại.

**When:** gọi `POST /orders`, WireMock báo giá `25000 VND` nhưng trả `503` khi adapter tạo shipment.

**Then:** theo giả định nghiệp vụ “không được commit order nếu chưa tạo shipment”, application phải trả lỗi dependency phù hợp, PostgreSQL không có committed order/outbox cho `it-order-123`, stock không giảm và WireMock chỉ nhận số request phù hợp retry policy. Nếu kiến trúc sử dụng saga chấp nhận order trước rồi tạo shipment bất đồng bộ, **expected state phải khác**: có order `PENDING_SHIPMENT`, event công bố đúng và cơ chế compensation/retry. Không ép một kiểu transaction vào mọi domain.

### Hai câu hỏi suy luận

**A.** WireMock nhận đúng một `POST /v1/shipments` và adapter trả ID giống fixture, đã đủ bảo đảm provider sandbox tạo shipment được chưa?

**Chưa.** Đó là bằng chứng adapter gửi/nhận đúng với HTTP stub. Muốn chứng minh provider sandbox hiện còn hỗ trợ luồng tương ứng, cần một live smoke test được cấp phép.

**B.** Sandbox smoke tạo shipment thành công, có thể bỏ hết WireMock negative tests không?

**Không.** Sandbox không cung cấp mọi điều kiện lỗi theo ý mình, đặc biệt socket reset, body hỏng, quota/rate limit, timeout và race idempotency. Local stub cho phép dựng những kịch bản này an toàn và lặp lại được.

## 22. Checklist review trước khi đưa test vào CI

- [ ] Mục tiêu test ghi rõ: domain service, HTTP adapter, app integration hay provider sandbox.
- [ ] Test adapter giữ HTTP adapter thật; không mock thành phần đang cần chứng minh.
- [ ] HTTP stub ở cổng động; không hard-code endpoint và không chia sẻ mutable stub khi chạy song song.
- [ ] Request assertion kiểm tra method, URL, query, body, Content-Type, auth header và correlation ID.
- [ ] Response assertion kiểm tra required fields, types, unit/currency và domain invariants.
- [ ] Có negative tests cho 4xx, 429, 5xx, malformed JSON, thiếu body và transport timeout.
- [ ] Phân biệt HTTP status failure với transport/socket/DNS/TLS failure.
- [ ] Retry có max attempts, backoff/deadline và không retry side-effecting POST mù quáng.
- [ ] Idempotency key ổn định qua attempts; unknown outcome có reconciliation policy.
- [ ] Golden fixtures có nguồn, phiên bản và được phê duyệt độc lập với serializer của adapter.
- [ ] Sandbox smoke được cấp phép, opt-in và chạy với số request/quota hợp lý.
- [ ] Sandbox URL/host dùng HTTPS và allowlist, không thể vô tình là production host.
- [ ] Sandbox key khác production, lấy từ secrets và không ghi vào log/fixture.
- [ ] Test data được provider cho phép, có owner và cleanup khi có side effect.
- [ ] Không assert live price/timestamp/random ID cố định nếu provider không cam kết.
- [ ] Lỗi 401/403/429/5xx có mapping đúng và không làm lộ secret cho client.
- [ ] Sandbox test không được dùng để ép provider trả 429 bằng flood traffic.
- [ ] Webhook nếu có được verify signature, event ID, duplicate, async deadline và callback scope.
- [ ] Full app test giữ Spring Boot controller/service, adapter và PostgreSQL thật.
- [ ] PostgreSQL Testcontainers dùng migration và fixture đã commit trước HTTP request.
- [ ] Transaction commit/rollback và order/outbox/stock được assert theo request key.
- [ ] Kafka/outbox được kiểm thử với dependency thật khi delivery thuộc mục tiêu.
- [ ] Không coi `@Transactional` của JUnit HTTP test là rollback cho server thread.
- [ ] Test không reset shared WireMock journal hoặc xóa fixture của test khác.
- [ ] Sandbox outage, quota và credential misconfiguration được triage khác code regression.
- [ ] CI PR chạy local deterministic suite; sandbox opt-in/scheduled có release policy rõ.
- [ ] Mọi async test có deadline, không dựa vào `Thread.sleep` cứng.
- [ ] Không lưu token, thông tin khách hàng hoặc raw provider payload nhạy cảm trong log/fixture CI.

**Nguyên tắc cốt lõi:** **test adapter** và **gọi môi trường sandbox của nhà cung cấp** là hai lớp bằng chứng khác nhau. Với adapter, dùng HTTP stub để kiểm tra request/response thật, lỗi, timeout và idempotency một cách xác định. Với sandbox, kiểm tra có chọn lọc rằng provider hiện còn phục vụ hợp đồng được tài liệu hóa, trong giới hạn credentials, quota và vòng đời dữ liệu được phép. Kết hợp JUnit, Spring TestContext và PostgreSQL/Kafka Testcontainers giúp chứng minh đường tích hợp từ API tới transaction và outbound HTTP **mà không khiến mọi pull request phụ thuộc vào độ ổn định của hệ thống ngoài**.
