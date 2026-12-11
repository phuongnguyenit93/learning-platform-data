# Gọi API đồng bộ bằng RestClient với cấu hình theo nhà cung cấp

## 1. Bối cảnh và kết quả cần đạt

Đây là bài tập tổng hợp thuộc chương **Bài tập tổng hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Nhiệm vụ là xây dựng một lớp tích hợp HTTP client **đồng bộ** bằng Spring `RestClient`, có cấu hình tách biệt cho từng nhà cung cấp dịch vụ. Ngoài việc gửi GET/POST và đọc JSON, bài thực hành yêu cầu làm đúng URI, header, xác thực, timeout, xử lý response lỗi, quản lý tài nguyên, quan sát và kiểm thử các tình huống mạng bất thường.

**Bài toán:** một hệ thống bán hàng cần lấy giá sản phẩm từ **Catalog Provider** và cước giao hàng từ **Shipping Provider**. Hai nhà cung cấp có API contract, credential, URL và timeout khác nhau. Hệ thống phải trả một báo giá hợp nhất, không trộn lẫn thông tin xác thực, không hardcode môi trường và không giả định HTTP 200 luôn có dữ liệu hợp lệ.

### 1.1. Đầu ra của bài thực hành

Sau khi hoàn thành, người học có:

1. Hai `@ConfigurationProperties` riêng cho Catalog và Shipping, được validate lúc startup.
2. Hai `RestClient` beans với base URL, credential, connect/read timeout và redirect policy riêng.
3. Hai adapter đồng bộ: Catalog GET sản phẩm và Shipping POST báo giá.
4. Một application service kết hợp kết quả hai nguồn, kiểm tra currency và tính tổng bằng số nguyên.
5. Typed exception phân biệt HTTP status, network/timeout và response contract lỗi.
6. Bộ integration tests dùng hai local fake servers, bắt đúng method/path/query/headers/body và chứng minh tách biệt credentials.
7. Negative tests cho 404, 429, 5xx, timeout, wrong currency, malformed/empty body và redirect.
8. Checklist bảo mật, vận hành, phân loại retries và tiêu chí nghiệm thu rõ ràng.

### 1.2. Những gì bài này không tự động làm

- Không gọi API production hoặc dùng secrets thật.
- Không cấu hình generic retry cho mọi method; đặc biệt không replay POST một cách mù quáng.
- Không xây dựng một OAuth token-refresh manager hoàn chỉnh; bài này dùng một interface để sau đó thay bằng credential provider thích hợp.
- Không so benchmark hiệu năng của blocking và reactive APIs.
- Không thay thế nhà cung cấp thật bằng stub trong production.
- Chưa chạy Content QA hoặc build theo quy trình soạn tài liệu; mọi đoạn code cần được triển khai/kiểm thử trong project thực hành.

## 2. Sơ đồ kiến trúc và ranh giới phụ thuộc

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

Mỗi adapter quản lý một API contract; application service biết nghiệp vụ báo giá nhưng không biết API key hay Bearer token.

- **Catalog:** API key trong `X-Api-Key`, GET, read timeout ngắn.
- **Shipping:** Bearer token, POST JSON để tính cước, read timeout dài hơn.
- **Application:** lấy giá, chỉ tiếp tục khi sản phẩm có sẵn, gọi shipping và tính tổng.
- **Test:** dùng fake servers với dynamic ports để quan sát request thật được phát từ RestClient.

**Quy tắc quan trọng:** không tạo một `RestClient` global chứa credential rồi tùy request thay `baseUrl`. Một sai sót ở redirect, filter hoặc URI có thể làm lộ credential sang nhà cung cấp khác.

## 3. API contract của hai nhà cung cấp

Giả định hai API do bên thứ ba công bố như bảng sau. Trong dự án thực, hãy thay bằng contract chính thức của đối tác.

### 3.1. Catalog Provider

| Thuộc tính | Giá trị trong bài |
| --- | --- |
| Base URL | `https://catalog.example.test` |
| Authentication | `X-Api-Key: <catalog-key>` |
| Endpoint | `GET /v1/products/{sku}?currency=VND` |
| Accept | `application/json` |
| Kết quả thành công | HTTP 200 + JSON sản phẩm |
| Lỗi có thể gặp | 400, 401, 403, 404, 429, 500, 503 |
| Khả năng retry | Chỉ GET đã được xác nhận an toàn; có budget |

Response mẫu:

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

`price_minor` biểu thị số đơn vị tiền nhỏ nhất theo quy ước nghiệp vụ của nhà cung cấp. Với VND trong bài này, dùng số nguyên VND. Không dùng `double` để tính tiền.

### 3.2. Shipping Provider

| Thuộc tính | Giá trị trong bài |
| --- | --- |
| Base URL | `https://shipping.example.test` |
| Authentication | `Authorization: Bearer <shipping-token>` |
| Endpoint | `POST /v2/quotes` |
| Content-Type | `application/json` |
| Accept | `application/json` |
| Kết quả thành công | HTTP 200 + JSON phí vận chuyển |
| Lỗi có thể gặp | 400, 401, 403, 422, 429, 500, 503 |
| Khả năng retry | **Không retry POST mặc định** nếu provider chưa có idempotency contract |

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

### 3.3. Kết quả hợp nhất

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

Nghiệp vụ từ chối tính tổng khi Catalog và Shipping trả currency khác nhau. Không cộng VND với USD rồi chỉ chọn currency theo một trong hai providers.

## 4. Môi trường thực hành và thư viện

Chọn Java 21, Spring Boot 3.x sử dụng Spring Framework 6.1+ (có `RestClient`), Jackson, Jakarta Validation và JUnit 5. Ví dụ dependency dưới đây giả định project đã có Spring Boot plugin/BOM quản lý versions.

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

**Lưu ý phiên bản:** MockWebServer 4.x dùng package `okhttp3.mockwebserver`; bản 5.x có package/API khác. Spring `RestClient` xuất hiện từ Framework 6.1. Khi đưa vào repository thật, dùng version catalog/BOM của project; không trộn ví dụ các major versions.

### 4.1. Cấu trúc mã đề xuất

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

Các code snippets tiếp theo dùng package `com.example.integration`. Mỗi public class/record/interface đặt vào file cùng tên. Imports đầy đủ được chỉ ra ở các snippet quan trọng; không copy nhiều public types vào một file Java.

## 5. Cấu hình theo nhà cung cấp bằng application.yml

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

Các biến môi trường được truyền từ secret manager/runtime configuration. Không commit API key, access token hoặc private certificates thật vào YAML. Không dùng fallback chứa credential giả nhưng có thể vô tình được deploy production.

### 5.1. Ví dụ biến cho bài test

~~~text
CATALOG_BASE_URL=http://127.0.0.1:<dynamic-port-a>
CATALOG_API_KEY=catalog-test-key

SHIPPING_BASE_URL=http://127.0.0.1:<dynamic-port-b>
SHIPPING_BEARER_TOKEN=shipping-test-token
~~~

Hai base URLs chỉ là ví dụ cho fake servers, không cần hardcode dynamic ports vào file. Trong integration tests, truyền `baseUrl` qua constructor/properties từ server ports thực.

### 5.2. Tại sao timeout phải khác nhau?

Catalog GET JSON nhỏ thường có latency budget ngắn hơn Shipping quote phải tính phí qua nhiều tuyến/đối tác. Giá trị trên chỉ là **tham số bài tập**, không phải khuyến nghị cho mọi hệ thống.

Phân biệt:

- `connect-timeout`: giới hạn thời gian thiết lập kết nối TCP tới peer khi tạo connection mới (không bao trùm mọi bước DNS/TLS/request).
- `read-timeout`: giới hạn hoạt động đọc response theo semantics của Spring request factory/transport đang dùng; không mặc nhiên là end-to-end logical deadline.
- `overall deadline`: tổng ngân sách application operation, gồm cả các calls tuần tự, parsing và retry/backoff nếu có.

Không cộng hai connect/read timeouts rồi coi đó là upper bound chắc chắn của toàn service.

## 6. Bind và validate cấu hình sớm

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

`@NotNull` chỉ đảm bảo có URI/Duration, không đảm bảo scheme hợp lệ hay timeout dương. Bài mở rộng yêu cầu kiểm `http/https`, host và timeout `> 0` bằng custom validator hoặc phương thức factory bên dưới. Chỉ cho phép HTTP cho loopback fake-server tests, **không dùng cleartext HTTP để truyền credentials ngoài môi trường test tin cậy**.

### 6.3. Startup validation

Nếu `CATALOG_API_KEY` thiếu, bean binding phải fail lúc startup thay vì đợi request đầu gặp 401. Nếu connect timeout âm/zero hoặc URL sai, từ chối config rõ ràng. Không để `https://catalog.example.test` trở thành fallback trỏ nhầm môi trường.

## 7. Tách credential provider khỏi HTTP client

Trong bài thực hành, token Shipping được cấu hình từ biến môi trường. Tuy nhiên production OAuth access token có thể được refresh. Đặt một seam để sau này thay token manager mà không sửa HTTP adapter:

~~~java
package com.example.integration;

@FunctionalInterface
public interface ShippingTokenProvider {
    String currentToken();
}
~~~

Test có thể truyền `() -> "shipping-test-token"`. Trong runtime lab, một bean trả giá trị `ShippingProperties.bearerToken()`. Khi dùng production token refresh, implementation cần token cache, refresh coordination theo issuer/audience/subject và không log token.

## 8. Tạo hai RestClient beans riêng biệt

Cấu hình dưới đây dùng JDK HttpClient làm transport qua `JdkClientHttpRequestFactory`; không tạo client mới cho từng request. Boot cung cấp `RestClient.Builder` đã được tùy biến theo application context (converters, observations nếu được cấu hình). Ta clone builder cho từng nhà cung cấp để ngăn customizations chảy từ Catalog sang Shipping.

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
        // LAB: token được cấp qua biến môi trường.
        // Production: thay bằng provider có cache/refresh an toàn.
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

`normalizedBaseUrl` loại trailing slash đơn giản cho bài tập. Nếu nhà cung cấp dùng một base path dài như `/gateway/catalog`, cần kiểm kỹ behavior nối URI; đừng giả định mọi path được ghép giống nhau trong mọi `UriBuilderFactory`. Trong hệ thống production, URL còn phải qua allowlist origin/scheme và kiểm tra security policy cho redirects/proxies.

### 8.2. Vì sao dùng @Qualifier?

Hai beans cùng kiểu `RestClient`. Nếu inject không qualifier, Spring có thể không xác định được phải dùng bean nào hoặc chọn nhầm theo cấu hình. Adapter Catalog phải nhận:

~~~java
public CatalogApiClient(
        @Qualifier("catalogRestClient") RestClient client) {
    this.client = client;
}
~~~

Adapter Shipping nhận `@Qualifier("shippingRestClient")`. Có thể dùng custom qualifier annotations nếu nhiều providers hơn, nhưng không cần tạo framework config phức tạp cho hai clients.

### 8.3. Connection/client lifecycle

- RestClient được dùng lại; không khởi tạo trên từng request.
- JDK transport bên dưới có thể tái sử dụng kết nối; mỗi provider có transport riêng theo configuration trên.
- Khi sử dụng JDK 21, HttpClient có lifecycle API để đóng lúc shutdown nếu ứng dụng sở hữu transport; cấu hình trên giữ transport cục bộ, nên bài mở rộng có thể quản lý `HttpClient` bằng bean riêng và đóng theo lifecycle.
- Không kỳ vọng `RestClient` có API `close()` như response stream. Connection/resource ownership tùy transport/request factory.
- Với body streaming, response body phải được consume/close theo API. Trong bài này `retrieve().body(Dto.class)` sử dụng message converter để đọc body nhỏ.

### 8.4. Header riêng cho từng provider

Cách dùng interceptor cho token Shipping cho phép `ShippingTokenProvider.currentToken()` được gọi trước mỗi HTTP attempt, thay vì snapshot Bearer token tại lúc tạo RestClient. Tuy nhiên interceptor này **không tự refresh token**. Nếu sau này thêm OAuth refresh, cần xử lý 401 và replay safety ở lớp riêng, không loop trong interceptor.

Catalog API key vẫn là credential riêng; không đặt nó vào `defaultHeader` của Shipping. Không in headers nguyên văn bằng debug logging, nhất là `Authorization` và `X-Api-Key`.

## 9. DTOs: giữ API contract tách khỏi domain model

Dùng records để biểu diễn payload. Với JSON từ nhà cung cấp, các fields kiểu wrapper (`Long`, `Boolean`, `Integer`) giúp phát hiện trường bị thiếu thay vì âm thầm nhận 0 hoặc false.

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

**Tại sao không dùng chung một DTO?** Hai providers có version/schema riêng. Một thay đổi field của Shipping không được làm hỏng parser Catalog. Application service ánh xạ dữ liệu đã validate sang domain result ổn định.

## 10. Các lỗi có cấu trúc thay vì ném exception mơ hồ

Bài thực hành dùng ba nhóm lỗi rõ ràng: HTTP status error, transport error và response contract error. Không đưa raw response body hoặc secret vào exception message.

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

Lưu ý exception cause có thể chứa URI/path hoặc thông tin client khác. Nếu hệ thống tự log stack trace, cần kiểm redaction và không đưa cause nguyên văn lên response trả người dùng.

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

Chỉ đưa reason dạng constant do application sở hữu, không nhúng JSON/body nguyên văn. HTTP status 429 không tự đồng nghĩa transport failure, còn DNS/TLS exception không phải HTTP 500 từ provider.

## 11. CatalogApiClient: GET đồng bộ với URI variable an toàn

### 11.1. Adapter hoàn chỉnh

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

### 11.2. Giải thích các điểm quan trọng

- `.uri(builder -> ...)` truyền SKU qua URI variable thay vì nối thủ công string. Input được allowlist để không có slash/query fragments tùy tiện.
- `queryParam("currency","VND")` biểu thị query rõ ràng, không phụ thuộc cách nối dấu hỏi.
- `.retrieve()` chuyển request sang response extraction.
- `.onStatus(status -> status.value() >= 300, ...)` xử lý cả 3xx do redirect đã bị tắt, 4xx và 5xx, tránh parse một 302 rỗng như sản phẩm.
- `.body(ProductResponse.class)` có thể trả `null` nếu body rỗng; phải validate.
- Một HTTP 200 có JSON thiếu `price_minor` không được âm thầm biến thành giá 0.
- `ResourceAccessException` phù hợp cho một số lỗi I/O/request factory; exception taxonomy thay đổi theo transport. `RestClientException` dùng để map các lỗi chuyển đổi response trong ví dụ. Kiểm cause chain bằng tests thực tế.

### 11.3. Không bỏ qua available=false

Adapter chỉ kiểm schema và contract, không tự quyết định “sản phẩm hết hàng thì retry”. Application service sẽ từ chối báo giá hoặc trả business outcome phù hợp khi `available=false`.

### 11.4. Xử lý 404, 429 và 503

- 404: sản phẩm không tồn tại; có thể map sang domain `ProductNotFound` ở application boundary.
- 429: rate limit; xem `Retry-After` nếu tích hợp retry policy được phép.
- 503: dependency không sẵn sàng; có thể retry GET bounded, nếu còn deadline.
- 401/403: kiểm API key/permission; không retry bằng cùng credential vô hạn.

Ví dụ trên giữ mã status; bài nâng cao có thể thêm error category và request/correlation ID đã sanitize nhưng không được giữ body lỗi không giới hạn.

## 12. ShippingApiClient: POST đồng bộ với Bearer token

### 12.1. Adapter hoàn chỉnh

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

### 12.2. Vì sao không retry POST tự động?

Một POST báo giá có thể chỉ là truy vấn tính toán, nhưng method POST **không đảm bảo idempotent theo HTTP semantics**. Một số vendors lưu quote, tính phí hoặc ghi nhận một giao dịch khi nhận request. Nếu timeout xảy ra sau khi server đã xử lý, client không thể biết outcome chỉ từ exception.

Chỉ áp dụng retry nếu provider công bố operation retry-safe/idempotency key contract và client có thể gửi lại body đúng như trước. Không thêm `retry(3)` toàn cục vào request interceptor.

### 12.3. Xác thực được gắn ở thời điểm gửi

`ShippingApiClient` không nhận Bearer token trực tiếp; đó là việc của `shippingRestClient` và `ShippingTokenProvider`. Thay token theo client context không làm thay code POST; không đặt token vào query/path hoặc JSON body.

## 13. QuoteService: phối hợp hai nguồn và tính tổng an toàn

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

### 13.1. Kết quả mong đợi

Với giá 125.000 và phí giao hàng 22.000 VND, kết quả `totalMinor=147000`. `Math.addExact` phát hiện overflow thay vì lặng lẽ trả tổng âm/sai khi số nguyên vượt giới hạn.

### 13.2. Khi Catalog lỗi, có gọi Shipping không?

**Không.** Service gọi Catalog trước; nếu Catalog ném lỗi HTTP/transport/contract hoặc sản phẩm không có sẵn, luồng kết thúc trước khi gọi Shipping. Bộ test cần assert `shippingServer.getRequestCount() == 0` trong các trường hợp đó.

### 13.3. Đồng bộ có phù hợp mọi nghiệp vụ?

Có nếu application thread được cấp đủ capacity và latency budget đáp ứng SLA. Với nhiều outbound calls song song hoặc streaming quy mô lớn, cân nhắc async/reactive APIs hoặc virtual threads theo kiến trúc dự án. Tuy nhiên, **đừng chuyển sang WebClient chỉ vì muốn xử lý một GET/POST đồng bộ**: rõ ràng và khả năng vận hành mới là ưu tiên của bài tập.




## 14. Integration test với hai nhà cung cấp giả

Dùng **MockWebServer 4.x** dựng hai HTTP servers cục bộ, mỗi server có dynamic port. Hai RestClient thật gửi HTTP tới chúng; ta đọc `RecordedRequest` để xác minh request thực sự đã được phát ra.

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

        // Credential phải đúng provider, không chéo nhau.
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

Trong test này, dùng `RestClient.builder()` trực tiếp nên chưa khởi chạy Spring context. Nó kiểm giao thức HTTP và adapter/orchestration. Bổ sung một Spring context test nhỏ để kiểm bean names/qualifiers, property binding và Boot customizers.

### 14.2. Vì sao phải kiểm JSON body?

Một test chỉ assert HTTP 200 hoặc `totalMinor` có thể bỏ sót việc client gửi nhầm `weightGrams` hoặc currency. `RecordedRequest.getBody()` cho phép kiểm dữ liệu đã serialize, còn `JsonNode` tránh phụ thuộc thứ tự các JSON keys.

### 14.3. Không dùng credentials thật

Tất cả token/API key trong test là chuỗi giả. Không in toàn bộ `RecordedRequest`/headers ra CI logs khi fixtures của hệ thống khác có thể chứa PII hoặc secrets.

## 15. Bảng test cases phải hoàn thành

Tạo thêm tests với mỗi server/response queue được reset giữa các methods; không cho tests song song share queue.

| ID | Catalog | Shipping | Kết quả |
| --- | --- | --- | --- |
| T01 | 200 hợp lệ | 200 hợp lệ | Tổng 147000; đúng 1 GET + 1 POST |
| T02 | 404 | Không gọi | Status error catalog, 404 |
| T03 | 401 | Không gọi | Auth failure; không retry API key cũ |
| T04 | 429 + Retry-After | Không gọi | Giữ 429, no blind retry |
| T05 | 503 | Không gọi | Giữ 503, no retry trong baseline |
| T06 | 200 empty body | Không gọi | ProviderContractException |
| T07 | 200 malformed JSON | Không gọi | Parse/contract failure |
| T08 | 200 available=false | Không gọi | Business unavailable |
| T09 | 200 thiếu price_minor | Không gọi | Contract failure, không mặc định 0 |
| T10 | 200 hợp lệ | 401 | Shipping auth failure |
| T11 | 200 hợp lệ | 422 | Shipping validation error |
| T12 | 200 hợp lệ | 503 | POST chỉ một lần |
| T13 | 200 hợp lệ | Wrong currency | Contract failure |
| T14 | 200 hợp lệ | Empty/invalid JSON | Contract failure |
| T15 | 302 Location khác origin | Không gọi | Không follow redirect |
| T16 | Delay headers quá timeout | Không gọi | Transport timeout |
| T17 | SKU không hợp lệ | Không gọi | Validate trước HTTP |
| T18 | 200 hợp lệ | Token blank | Fail credential, không gửi request |

### 15.1. 404 phải dừng trước Shipping

Thêm vào class test đã dựng:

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

Nếu Shipping nhận request sau Catalog 404, service không short-circuit đúng.

### 15.2. Response thiếu giá không được coi như giá bằng 0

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

Một trường JSON không tồn tại khác với giá `0` hợp lệ trong nghiệp vụ. Wrapper Long/Boolean giúp phát hiện dữ liệu thiếu.

### 15.3. POST Shipping 503 không được auto-retry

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

Nếu bài nâng cao được phép retry POST theo contract idempotency, thay assertion số lần và thêm idempotency key cố định theo logical operation.

## 16. Kiểm timeout theo từng provider

### 16.1. Server cố ý giữ response headers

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

Trong fixture, Catalog có read timeout 2 s, còn server giữ headers 2,5 s. Test chủ yếu assert loại failure và không gọi Shipping, **không** assert elapsed chính xác 2.000 ms. Scheduling/CI có jitter. Một timeout của JDK request factory có semantics cụ thể theo JDK/Framework version; hãy xác nhận qua test phiên bản thực tế.

### 16.2. Header delay khác body delay

`setHeadersDelay(...)` trì hoãn response headers, trong khi `setBodyDelay(...)` trả headers trước rồi trì hoãn body. Với `RestClient.retrieve().body(Dto.class)`, deserialization chờ body hoàn chỉnh. Không đo timeout của body bằng test chỉ sleep trước headers.

### 16.3. Test pool wait và DNS/TLS là bài riêng

HTTP handler sleep **không tạo TCP connect delay**. Để test connect timeout, dùng network fixture drop packets; để test TLS trust, dùng HTTPS test server và test CA; để test pool wait, dùng pool capacity nhỏ và giữ connection/response body đúng cách.

### 16.4. Tổng deadline

Hai calls tuần tự có thể mỗi call chưa chạm individual timeout nhưng tổng vượt SLA. Ví dụ Catalog mất 1,8 s và Shipping 3,5 s: service vượt 5 s cộng processing. Một bài nâng cao là truyền remaining deadline cho từng request; individual connect/read timeout không thay logical operation deadline.

## 17. Quyết định retry theo nhà cung cấp

Baseline không cài automatic retry. Nếu thêm, chỉ chọn retry owner duy nhất và kiểm bằng fake server.

| Operation/status | Retry? | Điều kiện |
| --- | --- | --- |
| Catalog GET 503 | Có thể | GET an toàn, bounded attempts và deadline |
| Catalog GET 429 | Có thể | Tuân Retry-After/quota |
| Catalog GET DNS/connect reset | Có thể | Vẫn còn deadline, không tạo storm |
| Catalog GET 400/401/403 | Không retry HTTP mù | Sửa request/credential/permission |
| Shipping POST 503 | Không mặc định | Remote operation có thể đã xử lý |
| Shipping POST read timeout | Không mặc định | Outcome không chắc chắn |
| Shipping POST 422 | Không | Request validation/business failure |
| Request dùng one-shot InputStream | Không nếu body không replayable | Retry mất/trùng bytes |

### 17.1. Retry-After và deadline

Nếu `429 Retry-After: 3` mà application deadline còn 1 s, không đợi 3 s rồi gọi lại. Chuyển sang rate-limited/deadline outcome. Retry-After cũng có thể là HTTP-date, không chỉ số giây.

### 17.2. Idempotency key

Nếu Shipping cung cấp idempotency contract, tạo key ổn định cho logical operation và giữ nguyên qua attempts. Nếu không, POST chỉ gửi một lần. Không tự suy operation idempotent vì tên `/quotes`.

### 17.3. Transport error không có HTTP status

DNS/connect/TLS timeout khác HTTP 500. Ghi `outcome=transport_failure` với status vắng mặt; không dựng status 500 giả. Retry policy riêng cho TransportException và HttpStatusException.

## 18. Kiểm tra cấu hình và Spring bean wiring

Bộ test ở mục 14 instantiate `RestClient.builder()` trực tiếp nên không chạy Spring context. Hãy bổ sung một `@SpringBootTest` hoặc configuration-context test để xác minh `@EnableConfigurationProperties`, hai bean names/qualifiers và những customizations của Spring Boot.

### 18.1. Đưa dynamic URL vào Spring context

Dùng `@DynamicPropertySource` trong JUnit 5 để inject các values từ hai fake servers:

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

Đoạn này là **method bổ sung**, không phải test class hoàn chỉnh. Trong class thực tế, khởi động hai static fake-server fixtures trước lúc Spring khởi tạo context và đóng chúng sau suite; không mặc định cho rằng `@BeforeAll` luôn chạy trước việc Spring resolve dynamic properties.

### 18.2. Negative configuration tests

Kiểm ứng dụng từ chối các cấu hình:

- Catalog thiếu `api-key` hoặc Shipping thiếu `bearer-token`.
- Timeout bằng 0, âm hoặc không parse được.
- Base URL không có host/scheme, chứa userinfo/query/fragment.
- Base URL trỏ ngoài allowlist môi trường.
- Cùng token bị gắn cho cả Catalog và Shipping.
- Boot context không xác định được đúng bean nếu bỏ `@Qualifier`.

`@NotBlank` và `@NotNull` không đủ để chứng minh URL an toàn; trong production cần kiểm allowlist origin và HTTPS theo security policy. Chỉ chấp nhận HTTP cleartext cho local loopback fake servers của bài tập.

## 19. Cách ngăn rò credentials và SSRF

Không nhận một absolute URL tùy ý từ user rồi gọi `RestClient.uri(URI)` với client đã chứa API key hoặc token. Một URI tuyệt đối có thể vượt base URL dự kiến; nguy hiểm hơn khi provider credential nằm trong interceptor.

### 19.1. Guardrails

1. Base URL chỉ từ trusted deployment configuration và được validate.
2. Adapter tạo URI bằng các relative paths cố định thuộc API contract.
3. SKU/path variables và query được validate hoặc encode đúng schema.
4. Không follow redirect sang origin lạ; mặc định JDK transport trong ví dụ dùng `Redirect.NEVER`.
5. Không đưa API key, Bearer token hoặc personal data vào query/path.
6. Dùng TLS certificate/hostname verification đúng chuẩn; không trust-all.
7. Không dùng shared RestClient với credential của nhiều tenants hoặc providers.
8. Redact Authorization, X-Api-Key, Cookie và raw JSON bodies trong logs.
9. Credential rotation phải có owner và test riêng; một 401 không tự có nghĩa token hết hạn.
10. Nếu provider yêu cầu proxy, phân biệt proxy credentials với origin credentials.

### 19.2. Token Shipping trong bài chỉ là lab fixture

`ShippingProperties.bearerToken` nhận từ biến môi trường giúp bài tập dễ tái hiện. Trong production nếu token ngắn hạn, thay `ShippingTokenProvider` bằng token manager có issuer/audience/scope/subject isolation, single-flight refresh và version checks. **Không** refresh đồng thời vô hạn khi nhiều calls cùng nhận 401.

## 20. Quan sát theo nhà cung cấp

Một dashboard vận hành cần thấy Catalog và Shipping riêng, thay vì gom mọi lỗi vào `ExternalApiException`.

| Signal | Ý nghĩa |
| --- | --- |
| `http.client.requests` khi Spring observation bật | HTTP exchange timing/status |
| `provider=catalog/shipping` | Dependency alias cardinality thấp |
| `route=/v1/products/{sku}` | Route template, không phải raw SKU |
| `outcome=success/http_error/transport_failure/contract_error` | Phân loại kết quả |
| `logical_quote_duration` | Tổng duration hai calls tuần tự |
| `provider_timeout_total` | Timeouts theo provider |
| `provider_response_contract_failure_total` | JSON/schema lỗi |
| `provider_retry_attempts_total` | Attempts nếu bật retry có kiểm soát |

Đây là **đề xuất metrics ứng dụng**, không phải tên mà Spring tự động xuất ra hết. Cần Micrometer Observation/registry/exporter hoặc instrumentation tương ứng thì mới có dữ liệu.

### 20.1. Trace mô hình

~~~text
QuoteService.quote
  ├─ CatalogApiClient.getProduct
  │    └─ HTTP GET /v1/products/{sku}
  └─ ShippingApiClient.quote
       └─ HTTP POST /v2/quotes
~~~

Nếu DNS/connect/TLS lỗi trước response, có thể không có HTTP status; ghi transport outcome riêng, đừng giả 500. Đo application logical duration riêng; `p95(Catalog) + p95(Shipping)` **không bằng** `p95(QuoteService)` về mặt toán học.

### 20.2. Vận hành

Theo dõi provider request/error rates, p95/p99 với histogram đủ samples, 401/403 sau credential rotation, 429 rate-limit, 503 availability, network timeout, pool saturation và số retries nếu bật. Alerts nên có cả tỷ lệ lẫn volume để tránh báo động giả khi traffic thấp.

## 21. Triển khai qua các môi trường

| Môi trường | Base URL | Credentials | Kiểm soát |
| --- | --- | --- | --- |
| Lab | Hai MockWebServer dynamic ports | Synthetic API key/Bearer | No external network |
| Dev | Fake hoặc sandbox APIs | Dev-only secrets | Config isolation |
| Staging | Vendor sandbox endpoints | Secret manager, sandbox keys | Quota và test data riêng |
| Production | Approved provider origins | Production secret manager | HTTPS, audit, monitoring |

Một artifact có thể đổi URL/credential/timeout qua configuration, nhưng **không** thể tự xử lý mọi thay đổi API contract. Nếu vendor đổi method/path/header/schema hoặc authentication flow, adapter và tests cần được cập nhật có chủ đích.

### 21.1. Không fallback im lặng sang môi trường khác

Nếu `CATALOG_BASE_URL` thiếu, không dùng một URL localhost mặc định rồi vô tình đẩy request production vào nơi khác. Nếu credential rỗng, fail startup. Không commit secret thật vào `application.yml` hoặc test fixtures.

## 22. Trình tự làm bài và chạy thử

1. Tạo Spring Boot project Java 21, thêm Web, Validation, Actuator và MockWebServer test dependency.
2. Tạo hai records cấu hình; kiểm startup validation.
3. Tạo hai RestClient named beans với builder clone, base URL, timeout và header riêng.
4. Tạo ShippingTokenProvider và bảo đảm Shipping token không tới Catalog.
5. Tạo DTOs và ba typed exceptions.
6. Implement Catalog GET với URI template/query và response validation.
7. Implement Shipping POST với JSON và status/contract handling.
8. Implement QuoteService kiểm availability, currency và Math.addExact.
9. Start hai local servers, enqueue happy-path responses, assert request count và headers.
10. Thêm test 404/429/503, malformed/empty body, missing fields và wrong currency.
11. Thêm timeout và no-redirect tests.
12. Bổ sung Spring context test, operational metrics và security checks.

### 22.1. Lệnh chạy tests

Trong project đã có Gradle wrapper:

~~~bash
./gradlew test
~~~

Trên Windows PowerShell:

~~~powershell
.\gradlew.bat test
~~~

Đây là lệnh **người học tự chạy** khi tạo project thực hành; tài liệu không khẳng định đã thực hiện build/test trên repository thật. Nếu project dùng Maven, thay bằng lệnh test Maven tương ứng.

### 22.2. Khi test thất bại

- Fake server trả 404 ngoài dự kiến: kiểm method, base URL/path/query bằng RecordedRequest.
- Spring bean ambiguous: kiểm `@Qualifier` và bean names.
- Jackson parse lỗi: kiểm `@JsonProperty` và Content-Type.
- Status 302 trả body rỗng: kiểm redirect policy và onStatus cho mã từ 300.
- Timeout không phát sinh: kiểm request factory/timeout và vị trí delay trên fake server.
- Shipping có X-Api-Key: kiểm builder clone/interceptor scoping.
- Test treo: mọi `takeRequest` phải có timeout; server phải được shutdown.
- Response price thiếu nhưng thành 0: dùng boxed Long và contract validation.

## 23. Bài nâng cao

### 23.1. Thêm nhà cung cấp thứ ba

Tạo `TaxProvider` dùng credential và timeout khác, trả thuế theo currency. Thêm `TaxApiClient` mà không sửa credential của Catalog/Shipping. Trong QuoteService, tính tổng bằng `Math.addExact`; test một provider lỗi không làm client khác tự retry.

### 23.2. Giá theo nhiều currency

Cho phép Catalog trả VND/USD/EUR. Dùng `Money` với amount/scale/currency rõ thay vì cộng trực tiếp long từ các đơn vị khác nhau. Nếu cần FX, lấy tỷ giá từ service có snapshot/version, không dùng `double` hoặc tự đổi theo tỷ giá đoán.

### 23.3. OAuth refresh an toàn

Thay static ShippingTokenProvider bằng token manager có token cache theo issuer/audience/scope/subject. Viết test 10 callers đồng thời nhận 401 nhưng chỉ có một refresh leader, version check 401 cũ, không retry refresh token cũ mù sau timeout.

### 23.4. GET retry với backoff

Chỉ retry Catalog GET khi response 503/429 hoặc transport failure được whitelist, với max attempts nhỏ, exponential backoff+jitter, Retry-After, overall deadline và metrics attempt count. Dùng fake clock để test backoff policy; không giữ thread test sleep dài.

### 23.5. Multipart/streaming

Mở rộng Shipping thành upload chứng từ. Dùng streaming body và timeout/body cap phù hợp; xác minh body được đóng khi thành công, lỗi hoặc cancel. Không replay InputStream one-shot chỉ vì network timeout.

## 24. Tiêu chí nghiệm thu và gợi ý chấm điểm

| Tiêu chí | Trọng số | Bằng chứng |
| --- | ---: | --- |
| Hai clients có config URL/headers/timeout riêng | 20% | Config properties + named beans |
| GET/POST đúng method/URI/header/body | 20% | Fake server RecordedRequests |
| Deserialize và validate contract/amount/currency | 15% | DTO validation và summary assertions |
| Status/transport/contract errors phân biệt | 15% | Negative tests |
| Bảo mật: no credential leakage/redirect | 10% | Header isolation, no-follow test |
| Timeout/retry policy an toàn | 10% | Delay-header, no POST replay tests |
| Test isolation, lifecycle, CI repeatability | 10% | Dynamic ports, teardown, stable tests |

**Đạt yêu cầu** khi không có hardcoded secrets/ports, HTTP clients được tái sử dụng, các tests T01–T18 đã được thực hiện (hoặc các cases tương đương) và ứng dụng không tự động retry Shipping POST. Một bài nâng cao đạt yêu cầu nếu chứng minh retry-safe/idempotency và bounded deadline bằng tests rõ ràng.

## 25. Checklist tự rà soát

1. Catalog/Shipping dùng hai `RestClient` beans và qualifiers rõ ràng chưa?
2. Base URLs và secrets lấy từ configuration/secret manager, không hardcode chưa?
3. API key Catalog có bị gửi tới Shipping không?
4. Bearer token Shipping có bị gửi tới Catalog không?
5. Mỗi provider có connect/read timeout phù hợp không?
6. JDK transport có chặn automatic redirect ngoài ý muốn không?
7. URI variables và query có được encode/validate đúng chưa?
8. Request/response JSON có được validate fields bắt buộc không?
9. Giá/cước là số nguyên và cùng currency trước khi cộng chưa?
10. Empty body, invalid JSON và unknown fields được xử lý theo contract chưa?
11. HTTP 3xx/4xx/5xx có được phân loại, không coi là body thành công không?
12. DNS/connect/TLS failures có được tách khỏi HTTP status không?
13. POST có tránh retry mù khi remote outcome chưa biết không?
14. Tests có dùng hai fake servers dynamic ports không?
15. Tests có assert method/path/query/headers/body/count không?
16. Timeout tests có finite deadlines và cleanup resources không?
17. Không có raw credentials trong logs/test report/exception messages chứ?
18. Bài có test Spring bean wiring và startup config validation không?
19. Có theo dõi metrics/trace theo provider và logical operation không?
20. Có khả năng đổi environment chỉ bằng configuration, nhưng vẫn giữ API contract rõ không?

## 26. Tài liệu tham khảo chính thức

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, status handlers, request body, interceptors và configuration.
- [Spring Framework — HTTP Client Request Factories](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-client-http-client): chọn transport/factory.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): binding properties, environment variables và config validation.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): Boot RestClient.Builder và customization.
- [JDK 21 HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connect timeout, redirects và lifecycle.
- [JDK 21 HttpRequest API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): request timeout và URI.
- [MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver): fake server, response queue và RecordedRequest.
- [Spring Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): HTTP client observations và metrics integration.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/POST, HTTP status và idempotency.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bảo vệ Authorization Bearer.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý credentials và rotation.
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): allowlist URLs và origin restrictions.

Các API/builder factories và timeout semantics cần được xác minh với Spring/JDK versions thực tế của dự án. Các URL, credentials và payloads trong bài là dữ liệu giả định cho mục đích thực hành.

## 27. Kết luận

Một HTTP client đồng bộ **tin cậy** không chỉ là gọi `RestClient.get()` hay `RestClient.post()` và parse JSON. Nó phải biết nhà cung cấp nào được gọi, credential nào được phép gửi tới origin đó, request có đúng method/path/body không, timeout và response status nói lên điều gì, body có thực sự thỏa contract không, và operation có thể retry an toàn hay không.

Hoàn thành bài thực hành này giúp bạn xây dựng hai adapter RestClient cấu hình độc lập, phối hợp chúng bằng application service, phát hiện sai khác API contract và kiểm chứng toàn bộ outbound requests bằng fake servers — một nền tảng có thể mở rộng cho xác thực, retry, pooling, quan sát và vận hành production.





