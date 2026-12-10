# Kiểm thử hợp đồng và phản ứng trước thay đổi API của nhà cung cấp

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích hợp đồng API giữa consumer và provider, cũng như vai trò của contract test.
- Đặt hợp đồng tích hợp tại adapter ngoài và giữ mô hình application/domain độc lập với schema nhà cung cấp.
- Phát hiện thay đổi tương thích và breaking change bằng schema diff, consumer-driven contract và integration test.
- Thiết kế cách xử lý lỗi, timeout, retry và idempotency khi API bên ngoài thay đổi hoặc không ổn định.
- Lập quy trình nâng cấp API có kiểm soát, có quan sát và có khả năng rollback.

Trong Clean Architecture, hệ thống bên ngoài là một chi tiết ở rìa. Application định nghĩa khả năng mà use case cần qua output port; adapter triển khai port bằng HTTP, SDK, message broker hoặc giao thức khác. Hợp đồng kiểm thử giúp phát hiện khi cách triển khai ở rìa không còn đáp ứng kỳ vọng của application.

## 1. Hợp đồng tích hợp là gì?

Một API contract mô tả cách consumer và provider trao đổi dữ liệu và ý nghĩa của cuộc trao đổi đó. Hợp đồng thường bao gồm:

- Endpoint, HTTP method, header, query parameter và cấu trúc request.
- Kiểu dữ liệu, trường bắt buộc, trường tùy chọn, định dạng ngày giờ và đơn vị đo.
- Cấu trúc response, mã trạng thái và mã lỗi.
- Cơ chế xác thực, giới hạn tốc độ, phân trang và quy tắc idempotency.
- Ngữ nghĩa nghiệp vụ: một trạng thái có ý nghĩa gì, giá trị tiền tệ dùng đơn vị nào, thời điểm được tính theo múi giờ nào.

Ví dụ, provider vận chuyển cung cấp API báo giá. Consumer gửi mã bưu chính và khối lượng, provider trả về số tiền, loại tiền và thời gian dự kiến. Nếu provider đổi trường amount từ số tiền VND sang số tiền theo đơn vị nhỏ nhất, JSON vẫn có thể hợp lệ nhưng kết quả nghiệp vụ đã thay đổi. Contract test cần bảo vệ cả cấu trúc lẫn ý nghĩa quan trọng của dữ liệu.

Hai góc nhìn hợp đồng thường được dùng:

| Loại hợp đồng | Ai mô tả kỳ vọng? | Cách kiểm tra |
|---|---|---|
| Provider-owned contract | Nhà cung cấp công bố schema/API specification, ví dụ OpenAPI | Kiểm tra request/response của adapter tương thích schema và ví dụ được công bố |
| Consumer-driven contract | Consumer công bố những tương tác mà nó thực sự cần | Provider xác minh implementation đáp ứng các tương tác của consumer |

OpenAPI mô tả bề mặt API và là cơ sở tốt để phát hiện thay đổi schema. Consumer-driven contract như Pact mô tả những tương tác cụ thể mà consumer phụ thuộc. Hai cách bổ sung cho nhau: schema cho biết API được công bố ra sao; consumer contract cho biết ứng dụng thực sự cần hành vi nào.

## 2. Đặt hợp đồng bên ngoài ở adapter

Application không nên phụ thuộc DTO, enum hoặc exception riêng của nhà cung cấp. Nó định nghĩa port theo ngôn ngữ của use case:

Đặt mỗi kiểu public trong một file riêng thuộc package application.port.out:

~~~java
package com.acme.shop.shipping.application.port.out;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.Currency;

public interface ShippingQuotePort {
    ShippingQuote quote(ShippingQuoteRequest request);
}

public record ShippingQuoteRequest(
    String postalCode,
    BigDecimal weightKg
) {}

public record ShippingQuote(
    BigDecimal amount,
    Currency currency,
    Duration estimatedTransit
) {}
~~~

Adapter chuyển hợp đồng nội bộ sang schema của provider và chuyển response ngược lại. DTO riêng của provider nằm trong package adapter:

~~~java
package com.acme.shop.shipping.adapter.out.provider;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;

record ProviderQuoteResponse(
    @JsonProperty("quote_id") String quoteId,
    BigDecimal amount,
    String currency,
    @JsonProperty("eta_days") int etaDays
) {}
~~~

Mapper chuyển response thành kiểu application:

~~~java
package com.acme.shop.shipping.adapter.out.provider;

import com.acme.shop.shipping.application.port.out.ShippingQuote;
import java.time.Duration;
import java.util.Currency;

final class ProviderQuoteMapper {
    ShippingQuote toApplication(ProviderQuoteResponse response) {
        if (response == null || response.amount() == null
                || response.amount().signum() < 0) {
            throw new ProviderContractException("Invalid quote amount");
        }
        if (response.currency() == null || response.currency().isBlank()) {
            throw new ProviderContractException("Missing quote currency");
        }
        if (response.etaDays() < 0) {
            throw new ProviderContractException("Invalid delivery estimate");
        }

        Currency currency;
        try {
            currency = Currency.getInstance(response.currency());
        } catch (IllegalArgumentException exception) {
            throw new ProviderContractException("Unsupported quote currency", exception);
        }

        return new ShippingQuote(
            response.amount(),
            currency,
            Duration.ofDays(response.etaDays())
        );
    }
}
~~~

ProviderContractException là lỗi nội bộ của adapter, có thể giữ nguyên nguyên nhân để log và chẩn đoán:

~~~java
package com.acme.shop.shipping.adapter.out.provider;

final class ProviderContractException extends RuntimeException {
    ProviderContractException(String message) {
        super(message);
    }

    ProviderContractException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

ProviderQuoteResponse và ProviderQuoteMapper thuộc adapter. Domain và application không cần biết provider dùng tên trường quote_id, eta_days hay một SDK cụ thể. Nếu provider đổi schema, sửa adapter và contract test; chỉ thay đổi port hoặc use case khi ý nghĩa nghiệp vụ mà ứng dụng cần thực sự thay đổi.

Đây cũng là vai trò của anti-corruption layer: chuyển thuật ngữ, kiểu dữ liệu và lỗi từ mô hình bên ngoài sang mô hình mà hệ thống sở hữu. Không để enum của provider, mã lỗi riêng hoặc object SDK lan vào entity và use case.

## 3. Những thay đổi API nào có thể phá vỡ consumer?

Không phải mọi thay đổi schema đều có cùng mức độ rủi ro. Cần đánh giá theo cách consumer thực sự sử dụng API và theo quy tắc tương thích của định dạng.

| Thay đổi phía provider | Rủi ro với consumer | Hướng xử lý |
|---|---|---|
| Thêm trường response tùy chọn | Thường tương thích nếu consumer bỏ qua trường chưa biết | Kiểm tra serializer/deserializer và schema |
| Xóa hoặc đổi tên trường response đang dùng | Breaking change | Giữ alias/giai đoạn chuyển tiếp hoặc phát hành version mới |
| Đổi kiểu dữ liệu hoặc đơn vị của trường | Breaking change về cấu trúc hoặc ngữ nghĩa | Không tự ép kiểu; xác minh mapping và hợp đồng |
| Thêm giá trị enum | Có thể phá consumer dùng enum đóng | Xác định cách xử lý giá trị chưa biết |
| Thêm trường request bắt buộc | Có thể phá consumer cũ | Thêm tùy chọn trước, có default rõ ràng hoặc version mới |
| Đổi mã lỗi hoặc ý nghĩa status | Có thể làm sai luồng xử lý lỗi | Cập nhật contract và mapping lỗi |
| Đổi auth scope, audience hoặc header bắt buộc | Có thể khiến mọi request bị từ chối | Kiểm tra cấu hình credential và triển khai theo giai đoạn |
| Đổi giới hạn tốc độ, phân trang hoặc thứ tự kết quả | Có thể làm sai xử lý vận hành/nghiệp vụ | Kiểm thử giới hạn, pagination và hành vi thực tế |

Một thay đổi chỉ được xem là tương thích khi consumer hiện tại vẫn có thể gửi request và hiểu response theo đúng ý nghĩa. Thêm trường tùy chọn thường tương thích với consumer tolerant reader, nhưng không phải luôn luôn: một deserializer cấu hình nghiêm ngặt hoặc một client sinh code có thể từ chối trường lạ.

Với enum, đừng mặc định rằng provider sẽ không bao giờ thêm giá trị. Nếu một trạng thái mới ảnh hưởng quyết định nghiệp vụ, adapter phải từ chối rõ ràng hoặc ánh xạ sang trạng thái UNKNOWN có hành vi an toàn đã được định nghĩa. Không âm thầm coi trạng thái lạ là thành công.

## 4. Thiết kế contract test cho adapter

Contract test nên xác minh điều consumer phụ thuộc vào, ở ranh giới HTTP hoặc giao thức. Một test adapter có thể khởi động HTTP mock server, trả fixture theo hợp đồng và kiểm tra adapter tạo ra kiểu application đúng.

Ví dụ dưới đây dùng JUnit 5 và WireMock. Giả sử adapter được cấu hình với base URI của provider, dùng HttpClient và Jackson ObjectMapper:

~~~java
package com.acme.shop.shipping.adapter.out.provider;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.shop.shipping.application.port.out.ShippingQuotePort;
import com.acme.shop.shipping.application.port.out.ShippingQuoteRequest;
import com.github.tomakehurst.wiremock.WireMockServer;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Currency;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

final class HttpShippingQuoteAdapterContractTest {
    private WireMockServer provider;
    private ShippingQuotePort quotes;

    @BeforeEach
    void setUp() {
        provider = new WireMockServer(options().dynamicPort());
        provider.start();

        quotes = new HttpShippingQuoteAdapter(
            HttpClient.newHttpClient(),
            new ObjectMapper(),
            URI.create(provider.baseUrl())
        );
    }

    @AfterEach
    void tearDown() {
        provider.stop();
    }

    @Test
    void mapsProviderResponseToApplicationContract() {
        provider.stubFor(get(urlPathEqualTo("/v1/quotes"))
            .withQueryParam("postal_code", equalTo("700000"))
            .withQueryParam("weight_kg", equalTo("1.5"))
            .willReturn(okJson("""
                {
                  "quote_id": "Q-17",
                  "amount": "125000",
                  "currency": "VND",
                  "eta_days": 2
                }
                """)));

        var quote = quotes.quote(
            new ShippingQuoteRequest(
                "700000",
                new BigDecimal("1.5")
            )
        );

        assertEquals(new BigDecimal("125000"), quote.amount());
        assertEquals(Currency.getInstance("VND"), quote.currency());
        assertEquals(Duration.ofDays(2), quote.estimatedTransit());

        provider.verify(getRequestedFor(urlPathEqualTo("/v1/quotes"))
            .withQueryParam("postal_code", equalTo("700000"))
            .withQueryParam("weight_kg", equalTo("1.5")));
    }
}
~~~

Test này xác minh adapter gọi đúng endpoint, truyền đúng query và ánh xạ fixture provider thành kết quả application. Fixture cần được quản lý như một phần của hợp đồng đã thống nhất. Nếu provider đổi eta_days thành delivery_window mà adapter không còn đọc được, test phải thất bại trước khi thay đổi được phát hành.

Một mock server chỉ chứng minh adapter phù hợp với fixture do nhóm tự viết; nó không chứng minh provider thật vẫn giữ hợp đồng. Vì vậy cần kết hợp:

- Kiểm tra OpenAPI/schema trong pipeline để phát hiện thay đổi cấu trúc.
- Consumer-driven contract: consumer tạo contract cho các tương tác cần thiết; provider chạy verification trên implementation trước khi phát hành.
- Integration hoặc sandbox test có chọn lọc để kiểm tra auth, TLS, header và hành vi thực tế của provider.
- Test mapper để kiểm tra đơn vị, tiền tệ, múi giờ, enum và mã lỗi.

Không dùng sandbox làm test duy nhất: môi trường có thể không ổn định, dữ liệu thay đổi và test có thể tốn phí. Mock contract test nên chạy thường xuyên; sandbox xác minh có chọn lọc theo lịch hoặc trước các lần nâng cấp quan trọng.

## 5. Consumer-driven contract với Pact

Luồng cơ bản của consumer-driven contract:

1. Consumer viết test cho một tương tác cụ thể, ví dụ gửi yêu cầu báo giá với postal code hợp lệ.
2. Test xác minh consumer xử lý response theo kỳ vọng và tạo ra contract artifact.
3. Contract được công bố lên Pact Broker hoặc kho chia sẻ mà hai bên sử dụng.
4. Provider chạy verification contract trên implementation của mình.
5. Pipeline ghi nhận phiên bản consumer/provider nào đã tương thích; chỉ triển khai tổ hợp đã được xác minh theo chính sách phát hành.

Contract nên mô tả tương tác cần thiết, không sao chép toàn bộ tài liệu API provider. Nếu consumer chỉ cần amount, currency và eta_days, contract nên tập trung vào các trường đó cùng status, header và điều kiện liên quan.

Provider verification giúp provider biết thay đổi của họ có làm hỏng consumer đã đăng ký hay không. Ngược lại, consumer verification giúp nhóm phát hiện adapter không còn đáp ứng contract. Cả hai phía đều cần tham gia; chỉ tạo file contract mà không chạy verification thì chưa tạo ra bảo đảm.

## 6. Xử lý lỗi và thay đổi hành vi của provider

Adapter phải phân biệt lỗi giao thức, lỗi tạm thời và lỗi nghiệp vụ:

| Tình huống | Ví dụ | Cách xử lý |
|---|---|---|
| Timeout hoặc mất kết nối | Provider không phản hồi | Áp dụng timeout, có thể retry theo chính sách |
| HTTP 429 | Vượt giới hạn tốc độ | Tôn trọng Retry-After, giới hạn retry |
| HTTP 5xx | Provider gặp sự cố | Retry có giới hạn nếu thao tác an toàn |
| HTTP 4xx do request | Thiếu trường hoặc dữ liệu sai | Không retry vô điều kiện; sửa mapping/request |
| Mã nghiệp vụ từ chối | Khu vực không phục vụ | Ánh xạ thành kết quả/lỗi nghiệp vụ phù hợp |
| Response sai schema | Thiếu currency hoặc amount không hợp lệ | Từ chối response, ghi log có kiểm soát, cảnh báo |
| Giá trị enum chưa biết | Provider thêm trạng thái mới | Ánh xạ UNKNOWN có quy tắc an toàn hoặc từ chối rõ |

Đừng biến lỗi provider thành kết quả thành công giả. Nếu không thể lấy báo giá, application cần nhận lỗi như ShippingProviderUnavailable hoặc một kết quả tạm thời chưa xác định, tùy hợp đồng use case. UI có thể đề nghị thử lại; hệ thống không nên tự đặt giá bằng 0 hoặc dùng dữ liệu cũ mà không có chính sách rõ.

### Timeout và retry

Mỗi request outbound cần timeout hữu hạn. Không để thread hoặc request người dùng chờ vô thời hạn. Retry chỉ phù hợp với lỗi có khả năng tạm thời và thao tác có thể lặp an toàn:

- Dùng số lần thử tối đa, exponential backoff và jitter.
- Tôn trọng Retry-After với HTTP 429 hoặc 503 nếu provider công bố.
- Đặt tổng thời gian retry trong deadline của use case.
- Không retry lỗi 4xx do dữ liệu hoặc quyền không hợp lệ.
- Không retry POST tạo giao dịch nếu chưa có cơ chế idempotency.

Ví dụ, truy vấn báo giá GET thường có thể retry có giới hạn. Lệnh tạo vận đơn POST có thể tạo nhiều vận đơn nếu gửi lại sau timeout mà provider đã xử lý lần đầu. Với thao tác tạo giao dịch, dùng idempotency key ổn định cho cùng một ý định nghiệp vụ và yêu cầu provider bảo đảm cách xử lý key đó. Nếu provider không hỗ trợ idempotency, cần reconciliation hoặc quy trình kiểm tra trạng thái trước khi gửi lại; không giả định timeout có nghĩa là provider chưa thực hiện.

### Circuit breaker và fallback

Circuit breaker tạm ngừng gọi provider khi lỗi liên tục vượt ngưỡng, cho hệ thống thời gian phục hồi và tránh dồn tải. Sau thời gian chờ, một số request thăm dò để xác định provider đã hoạt động lại hay chưa.

Fallback chỉ được dùng nếu nghiệp vụ cho phép. Ví dụ có thể hiển thị báo giá gần nhất với nhãn dữ liệu cũ, nhưng không được dùng báo giá cũ để xác nhận vận đơn nếu giá phải còn hiệu lực. Ghi rõ thời điểm dữ liệu, giới hạn tuổi và hành động nào được phép dựa trên fallback.

## 7. Phản ứng có kiểm soát trước một breaking change

Khi provider thông báo thay đổi API, hãy thực hiện theo trình tự:

1. **Thu thập thay đổi:** lấy OpenAPI/schema mới, release note, ngày ngừng hỗ trợ và môi trường sandbox.
2. **So sánh hợp đồng:** xác định trường bị xóa/đổi tên, kiểu dữ liệu, enum, status, auth, rate limit và ngữ nghĩa.
3. **Xác định consumer bị ảnh hưởng:** tìm các adapter, mapper và use case sử dụng trường hoặc hành vi đó.
4. **Cập nhật adapter trước:** thêm DTO/mapping hoặc adapter version mới; giữ port ổn định nếu ý nghĩa nghiệp vụ không đổi.
5. **Chạy contract test:** kiểm tra schema, fixture, consumer contract và provider verification nếu có quyền truy cập.
6. **Kiểm thử lỗi và vận hành:** timeout, 429, 5xx, response sai schema, idempotency và telemetry.
7. **Triển khai theo giai đoạn:** dùng sandbox, staging, canary hoặc feature flag phù hợp; theo dõi lỗi và độ trễ.
8. **Chuyển hoàn toàn và gỡ mã cũ:** chỉ sau khi phiên bản mới ổn định và provider xác nhận lịch ngừng hỗ trợ.

Nếu provider hỗ trợ hai version song song, adapter có thể triển khai hai client nội bộ cùng tuân thủ một output port. Không để hai version provider lan lên application. Khi semantics thật sự thay đổi, chẳng hạn provider mới tính giá theo trọng lượng thể tích thay vì trọng lượng thực, cần đánh giá lại domain policy và kết quả use case; khi đó thay đổi có thể vượt khỏi adapter.

## 8. Quan sát tích hợp để phát hiện drift sớm

Contract test phát hiện nhiều thay đổi trước khi phát hành, nhưng môi trường thật vẫn có thể thay đổi do cấu hình, dữ liệu hoặc sự cố provider. Theo dõi tối thiểu:

- Tỷ lệ lỗi theo endpoint, HTTP status và mã lỗi đã ánh xạ.
- Timeout, retry count, circuit breaker state và độ trễ percentile.
- Tỷ lệ response không parse được hoặc có giá trị ngoài miền mong đợi.
- Phiên bản API/provider và phiên bản adapter đang chạy.
- Correlation ID để liên kết request nội bộ với log provider khi được phép.

Không log token, API key, thông tin thanh toán hoặc toàn bộ payload nhạy cảm. Có thể log tên operation, mã lỗi, provider request ID, correlation ID và các thuộc tính đã được loại bỏ dữ liệu nhạy cảm.

Đặt cảnh báo cho lỗi contract như response thiếu trường bắt buộc, currency không được hỗ trợ hoặc enum mới chưa ánh xạ. Đây thường là tín hiệu provider đã thay đổi hành vi dù endpoint vẫn trả HTTP 200.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng DTO provider trong application/domain | Schema bên ngoài lan vào chính sách nội bộ | Map qua adapter và output port |
| Chỉ kiểm tra HTTP 200 | Response có thể sai schema hoặc sai ngữ nghĩa | Kiểm tra schema và invariant của dữ liệu đã map |
| Chỉ dùng mock tự viết | Fixture có thể lệch provider thật | Kết hợp OpenAPI diff, provider verification và sandbox |
| Retry mọi lỗi | Tạo tải lớn hoặc giao dịch trùng | Phân loại lỗi, giới hạn retry, dùng idempotency |
| Bỏ qua trường/enum lạ một cách mù quáng | Có thể hiểu sai trạng thái nghiệp vụ | Quy định rõ tolerant reader và xử lý UNKNOWN |
| Sửa use case theo từng phiên bản provider | Application phụ thuộc nhà cung cấp | Giữ provider version trong adapter |
| Fallback dữ liệu cũ không gắn nhãn | Quyết định nghiệp vụ dựa trên dữ liệu hết hạn | Quy định tuổi dữ liệu và hành động được phép |
| Không có kế hoạch ngừng version cũ | Tích hợp bất ngờ ngừng hoạt động | Theo dõi deprecation date và rollout có kiểm soát |

## 10. Checklist review

- [ ] Application định nghĩa output port theo ngôn ngữ nghiệp vụ.
- [ ] DTO, SDK, enum và lỗi riêng của provider nằm trong adapter.
- [ ] Contract ghi rõ request, response, auth, lỗi và ngữ nghĩa dữ liệu.
- [ ] OpenAPI/schema diff được kiểm tra trong pipeline khi có schema.
- [ ] Consumer-driven contract được provider verification khi hai bên hỗ trợ.
- [ ] Adapter test xác minh endpoint, mapping và response lỗi.
- [ ] Giá trị tiền tệ, đơn vị, timezone và enum được kiểm tra rõ.
- [ ] Timeout và retry có giới hạn; thao tác ghi có idempotency phù hợp.
- [ ] Fallback không làm thay đổi chính sách nghiệp vụ ngoài ý muốn.
- [ ] Có rollout, telemetry, cảnh báo và kế hoạch rollback/ngừng version.

## 11. Bài tập vận dụng

Một nhà cung cấp vận chuyển thông báo API báo giá phiên bản mới. Response cũ có các trường quote_id, amount, currency và eta_days. Phiên bản mới đổi eta_days thành delivery_window, thêm giá trị trạng thái PENDING_REVIEW và yêu cầu header X-Client-Version. Provider sẽ ngừng version cũ sau sáu tuần.

Hãy đề xuất kế hoạch nâng cấp theo Clean Architecture.

Trong bài làm:

1. Phân loại các thay đổi tương thích và breaking change.
2. Chỉ ra những thành phần thuộc output port, provider DTO, mapper và HTTP adapter.
3. Đề xuất contract test cho request header, response mới và trạng thái PENDING_REVIEW.
4. Giải thích khi nào có thể ánh xạ PENDING_REVIEW sang mô hình application, khi nào phải từ chối rõ.
5. Thiết kế timeout, retry và idempotency cho thao tác lấy báo giá và tạo vận đơn.
6. Lập kế hoạch triển khai trước ngày ngừng version cũ, gồm staging, telemetry và rollback.

Một phương án tốt phải giữ hợp đồng nội bộ ổn định khi semantics không đổi, phát hiện thay đổi trước khi triển khai và từ chối an toàn khi response mới chưa thể được hiểu đúng.
