# Giả lập HTTP với WireMock hoặc công cụ tương đương

Ứng dụng thường phụ thuộc vào các dịch vụ HTTP bên ngoài như cổng thanh toán, dịch vụ vận chuyển, hệ thống định danh, API đối tác hoặc microservice khác. Khi kiểm thử, gọi trực tiếp các dịch vụ này có thể làm kết quả phụ thuộc mạng, trạng thái sandbox, dữ liệu bên thứ ba, giới hạn tốc độ và thời điểm dịch vụ hoạt động. Một lần chạy có thể thành công hôm nay nhưng thất bại ngày mai dù mã ứng dụng không thay đổi.

Giả lập HTTP giúp kiểm soát phản hồi của phụ thuộc để kiểm tra cách ứng dụng xử lý kết quả thành công, lỗi, timeout và dữ liệu bất thường. WireMock là một lựa chọn phổ biến trong hệ sinh thái Java; các công cụ khác như MockWebServer, MockServer hoặc Mock Service Worker có thể phù hợp với ngôn ngữ và kiến trúc khác. Điều quan trọng là mô hình giả lập phải có phạm vi rõ ràng, phản ánh đúng hợp đồng cần kiểm tra và được cô lập theo test run.

## 1. Vì sao cần giả lập phụ thuộc HTTP?

Một test tích hợp có thể cần xác minh ứng dụng gửi request đúng và xử lý response theo hợp đồng. Nếu test luôn gọi dịch vụ thật, kết quả còn chịu ảnh hưởng bởi những yếu tố ngoài phạm vi của ứng dụng đang kiểm tra:

- Dịch vụ đối tác không sẵn sàng hoặc đang bảo trì.
- Mạng, DNS, proxy, TLS hoặc firewall có sự cố.
- Sandbox thay đổi dữ liệu hoặc cấu hình giữa các lần chạy.
- Hạn mức request, rate limit hoặc quota bị dùng hết.
- Dữ liệu bên ngoài không thể tái tạo đúng trạng thái mong muốn.
- Dịch vụ trả lỗi chậm, không ổn định hoặc không có cách kích hoạt theo kịch bản.

Mock HTTP server cho phép test định nghĩa trước request nào được nhận diện và response nào sẽ được trả về. Nhờ đó, nhóm có thể kiểm tra nhiều nhánh xử lý một cách lặp lại, bao gồm cả tình huống hiếm như `429`, `503`, response sai định dạng hoặc timeout.

Giả lập không thay thế mọi kiểm thử với dịch vụ thật. Nó kiểm tra cách ứng dụng tương tác với một hợp đồng đã mô tả. Cần có các kiểm thử bổ sung với sandbox, môi trường tích hợp hoặc provider contract để xác nhận hợp đồng giả lập vẫn khớp dịch vụ thực tế.

## 2. Phân biệt mock, stub, fake và sandbox

Các thuật ngữ thường được dùng thay thế nhau trong giao tiếp, nhưng mục tiêu có khác biệt:

| Cách tiếp cận | Mục đích | Ví dụ |
|---|---|---|
| Stub | Trả phản hồi được định nghĩa trước cho request phù hợp. | Request `POST /payments` nhận response `201`. |
| Mock | Ngoài việc trả phản hồi, còn cho phép xác minh tương tác đã xảy ra. | Xác nhận ứng dụng gửi đúng header idempotency và chỉ gửi một request. |
| Fake | Một triển khai đơn giản thay thế dịch vụ thật nhưng vẫn thực hiện một phần hành vi. | In-memory repository hoặc server giả lập có lưu trạng thái đơn giản. |
| Sandbox | Môi trường thật hoặc gần thật do nhà cung cấp vận hành, dùng dữ liệu và credential thử nghiệm. | Payment provider sandbox chấp nhận giao dịch thử nghiệm. |
| Service virtualization | Mô phỏng một hoặc nhiều dịch vụ và hành vi phụ thuộc phức tạp. | Mô phỏng nhiều API, độ trễ và lỗi mạng trong một môi trường tích hợp. |

WireMock thường được dùng như HTTP stub/mock server. Nó có thể trả response theo điều kiện, ghi nhận request và cho phép xác minh số lần gọi. Một sandbox vẫn là hệ thống do nhà cung cấp quản lý; không nên gọi một mock cục bộ là sandbox.

## 3. Chọn công cụ giả lập phù hợp

Chọn công cụ dựa trên giao thức, ngôn ngữ, cách test khởi chạy, khả năng kiểm soát trạng thái và mức độ tích hợp với CI.

| Công cụ | Phù hợp khi | Đặc điểm cần cân nhắc |
|---|---|---|
| WireMock | Dịch vụ Java hoặc bất kỳ client HTTP nào cần stub server độc lập. | Mapping theo method, URL, header, query và body; response template/delay/scenario; request journal và verification. |
| OkHttp MockWebServer | Dự án Java/Kotlin sử dụng OkHttp hoặc cần HTTP server nhẹ trong test. | Queue response theo thứ tự, lấy request đã nhận để kiểm tra; phù hợp với test client và giao thức HTTP. |
| MockServer | Cần expectation phức tạp, xác minh request hoặc chạy server độc lập/container. | Có API expectation và verification; cần quản lý cấu hình và phiên bản server/client đồng bộ. |
| Mock Service Worker (MSW) | Ứng dụng web JavaScript/TypeScript cần giả lập request ở browser hoặc Node. | Có thể mô phỏng tại tầng network của ứng dụng mà không sửa code gọi API; phù hợp với test frontend. |
| Mountebank | Cần mô phỏng nhiều giao thức hoặc nhiều phụ thuộc trong môi trường service virtualization. | Có thể mô phỏng HTTP và các giao thức khác; cần vận hành server và quản lý imposters. |

Không chọn công cụ chỉ theo số lượng tính năng. Hãy xem xét ai sở hữu mapping, cách reset trạng thái, cách phân cổng giữa worker, khả năng chạy trong container và cách debug request không khớp.

## 4. Mô hình hoạt động của WireMock

WireMock chạy như một HTTP server. Test hoặc ứng dụng cần kiểm thử gửi request tới server này thay vì endpoint của dịch vụ thật. Các stub mapping mô tả điều kiện nhận diện request và response tương ứng.

```text
Test / ứng dụng cần kiểm thử
          |
          | HTTP request
          v
     WireMock server
          |
          +--> Tìm mapping khớp method, URL, header, query, body
          |
          +--> Có mapping phù hợp?
                 |                 |
                Có                Không
                 |                 |
                 v                 v
          Trả response         Trả response mặc định
          đã cấu hình          (thường là 404)
                 |
                 v
        Ghi nhận request
        vào request journal
                 |
                 v
       Test kiểm tra kết quả
       và xác minh tương tác
```

Khi không có mapping khớp, WireMock thường trả `404` và ghi nhận request không khớp. Đây là tín hiệu hữu ích: có thể ứng dụng gọi sai path, method, query, header hoặc body. Không nên cấu hình fallback tự động chuyển request không khớp tới dịch vụ thật vì điều đó làm test mất tính xác định và có thể gửi dữ liệu thử nghiệm ra ngoài.

### 4.1. Thành phần chính

- **Stub mapping:** điều kiện nhận diện request và response được trả về.
- **Request matcher:** quy tắc so khớp method, URL/path, query parameter, header, cookie, body hoặc multipart.
- **Response definition:** status code, header, body, delay và các thuộc tính phản hồi khác.
- **Scenario:** trạng thái dùng để mô phỏng một chuỗi phản hồi theo trình tự.
- **Request journal:** lịch sử request nhận được, phục vụ debug và verification.
- **Admin API:** giao diện quản trị để thêm, xóa mapping, reset và truy vấn request journal.

Admin API cũng là một bề mặt điều khiển. Trong CI hoặc môi trường chia sẻ, chỉ cho phép runner/test process cần thiết truy cập; không mở cổng quản trị ra mạng công cộng.

## 5. Thêm WireMock vào dự án Java

Với WireMock 3, dependency thường dùng là `org.wiremock:wiremock`. Hãy chọn version 3.x cụ thể được dự án phê duyệt và quản lý trong BOM hoặc version catalog. Các package API Java có thể vẫn mang namespace `com.github.tomakehurst.wiremock`.

### 5.1. Maven

```xml
<dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <version>3.x.y</version>
    <scope>test</scope>
</dependency>
```

`3.x.y` là placeholder; thay bằng version cụ thể. Dependency chỉ cần trong test scope để không đưa mock server vào runtime package của ứng dụng.

### 5.2. Gradle Kotlin DSL

```kotlin
dependencies {
    testImplementation("org.wiremock:wiremock:3.x.y")
}
```

Nếu dự án đã quản lý version bằng version catalog hoặc dependency platform, khai báo version ở nơi quản lý chung thay vì lặp lại trong từng module.

### 5.3. Khởi chạy server với cổng động

Trong test, nên yêu cầu hệ điều hành cấp cổng trống thay vì cố định `8080` hoặc `9090`. Điều này giảm xung đột khi nhiều test hoặc worker chạy song song.

```java
import com.github.tomakehurst.wiremock.WireMockServer;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

WireMockServer wireMock = new WireMockServer(options().dynamicPort());
wireMock.start();

String baseUrl = wireMock.baseUrl();
```

Ứng dụng cần kiểm thử phải nhận `baseUrl` này qua cấu hình test, dependency injection hoặc constructor. Không hard-code endpoint WireMock trong mã production.

## 6. Định nghĩa stub theo request

Một mapping tốt chỉ khớp những request mà test đang muốn kiểm tra. Nếu matcher quá rộng, một request sai vẫn nhận response thành công và che giấu defect.

Các đoạn mã ngắn trong phần này giả định đã import static những matcher và response builder tương ứng từ `com.github.tomakehurst.wiremock.client.WireMock`.

### 6.1. Khớp HTTP method và URL

Ví dụ một API lấy trạng thái đơn hàng:

```java
wireMock.stubFor(
    get(urlEqualTo("/v1/orders/order-1842"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"orderId":"order-1842","status":"PENDING"}
                    """)
        )
);
```

Đoạn body dùng Java text block, yêu cầu Java 15 trở lên. Nếu dự án dùng Java thấp hơn, thay bằng chuỗi JSON thông thường. `urlEqualTo` so khớp URL chính xác, bao gồm query string nếu có.

Khi query parameter có thể xuất hiện theo thứ tự khác nhau, dùng `urlPathEqualTo` và matcher riêng cho từng query parameter:

```java
wireMock.stubFor(
    get(urlPathEqualTo("/v1/orders"))
        .withQueryParam("status", equalTo("PENDING"))
        .withQueryParam("page", equalTo("1"))
        .willReturn(okJson("""
            {"items":[],"page":1}
            """))
);
```

### 6.2. Khớp header và content type

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withHeader("Content-Type", containing("application/json"))
        .withHeader("Idempotency-Key", matching("run-[a-z0-9-]+"))
        .willReturn(
            aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"paymentId\":\"pay-1842\",\"status\":\"ACCEPTED\"}")
        )
);
```

Header matcher nên kiểm tra đúng điều kiện có ý nghĩa với hợp đồng. Không bắt buộc khớp mọi header vì client có thể thêm header kỹ thuật như `User-Agent` hoặc trace metadata.

### 6.3. Khớp JSON body

Có thể so khớp JSON chính xác khi thứ tự và cấu trúc body là một phần của hợp đồng:

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withRequestBody(equalToJson("""
            {
              "orderId": "order-1842",
              "amount": 125000,
              "currency": "VND"
            }
            """))
        .willReturn(okJson("""
            {"paymentId":"pay-1842","status":"ACCEPTED"}
            """))
);
```

Nếu chỉ một vài trường quan trọng, dùng JSONPath matcher để test bớt phụ thuộc vào trường không liên quan:

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withRequestBody(matchingJsonPath("$.currency", equalTo("VND")))
        .withRequestBody(matchingJsonPath("$.amount", equalTo("125000")))
        .willReturn(okJson("{\"status\":\"ACCEPTED\"}"))
);
```

Chọn giữa exact JSON và JSONPath theo mục tiêu test. Exact matching hữu ích khi kiểm tra serialization contract; JSONPath hữu ích khi thứ tự field hoặc trường bổ sung không thuộc phạm vi. Không làm matcher quá rộng đến mức request sai vẫn khớp.

### 6.4. Khớp nhiều điều kiện cùng lúc

Một mapping cho API đối tác có thể kết hợp method, path, query, header và body:

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v2/refunds"))
        .withQueryParam("source", equalTo("checkout"))
        .withHeader("X-Partner-Version", equalTo("2026-01"))
        .withHeader("Content-Type", containing("application/json"))
        .withRequestBody(matchingJsonPath("$.orderId", equalTo("order-1842")))
        .willReturn(
            aResponse()
                .withStatus(202)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"refundId\":\"refund-1842\",\"status\":\"PENDING\"}")
        )
);
```

Khi có nhiều stub cùng khớp một request, thứ tự ưu tiên và độ cụ thể của mapping có thể ảnh hưởng kết quả. Hãy làm matcher đủ rõ, dùng priority khi thực sự cần và tránh hai mapping chồng lấp mà người đọc không thể đoán mapping nào được chọn.

## 7. Mô phỏng các loại response

Ứng dụng cần được kiểm tra với cả phản hồi thành công và thất bại. WireMock cho phép kiểm soát status, header, body và thời gian phản hồi.

### 7.1. Thành công và dữ liệu rỗng

```java
wireMock.stubFor(
    get(urlPathEqualTo("/v1/inventory/SKU-01"))
        .willReturn(okJson("""
            {"sku":"SKU-01","available":true,"quantity":8}
            """))
);

wireMock.stubFor(
    get(urlPathEqualTo("/v1/inventory/SKU-EMPTY"))
        .willReturn(okJson("""
            {"sku":"SKU-EMPTY","available":false,"quantity":0}
            """))
);
```

Hai response giúp kiểm tra nhánh có hàng và hết hàng mà không cần thay đổi tồn kho ở dịch vụ thật.

### 7.2. Lỗi nghiệp vụ và lỗi máy chủ

```java
wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withRequestBody(matchingJsonPath("$.orderId", equalTo("order-declined")))
        .willReturn(aResponse()
            .withStatus(422)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"code\":\"PAYMENT_DECLINED\"}"))
);

wireMock.stubFor(
    post(urlPathEqualTo("/v1/payments"))
        .withRequestBody(matchingJsonPath("$.orderId", equalTo("order-retry")))
        .willReturn(aResponse()
            .withStatus(503)
            .withHeader("Retry-After", "2")
            .withBody("{\"code\":\"SERVICE_UNAVAILABLE\"}"))
);
```

`422` có thể đại diện cho lỗi nghiệp vụ theo hợp đồng của API; `503` mô phỏng dịch vụ tạm thời không sẵn sàng. Status và error body cần bám theo hợp đồng thực tế, không tự chọn mã lỗi chỉ vì thuận tiện cho test.

### 7.3. Timeout và phản hồi chậm

```java
wireMock.stubFor(
    get(urlPathEqualTo("/v1/rates"))
        .willReturn(aResponse()
            .withFixedDelay(2500)
            .withStatus(200)
            .withBody("{\"rate\":25000}"))
);
```

Nếu HTTP client có timeout ngắn hơn độ trễ trên, test có thể xác minh nhánh timeout. Cần đặt timeout rõ ràng trong client và giới hạn thời gian test để suite không bị treo. Một response chậm không hoàn toàn giống lỗi mạng thực; nếu cần kiểm tra DNS, TCP reset, TLS handshake hoặc packet loss, dùng công cụ mô phỏng mạng chuyên biệt.

### 7.4. Response sai định dạng hoặc thiếu trường

Có thể trả JSON thiếu field bắt buộc, kiểu dữ liệu sai, body rỗng hoặc content type không phù hợp để kiểm tra validation và error handling. Chỉ tạo những response bất thường có liên quan tới khả năng chịu lỗi của client.

Ví dụ:

```java
wireMock.stubFor(
    get(urlPathEqualTo("/v1/rates"))
        .willReturn(aResponse()
            .withStatus(200)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"rate\":\"not-a-number\"}"))
);
```

### 7.5. Mô phỏng nhiều lần thử lại

Nếu muốn kiểm tra retry, không nên viết test chỉ dựa vào việc chờ một khoảng thời gian rồi hy vọng request thứ hai xuất hiện. Dùng scenario hoặc một mock server có thể kiểm soát số lần response.

```java
import com.github.tomakehurst.wiremock.stubbing.Scenario;

wireMock.stubFor(
    get(urlPathEqualTo("/v1/health"))
        .inScenario("service-recovers")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("available")
);

wireMock.stubFor(
    get(urlPathEqualTo("/v1/health"))
        .inScenario("service-recovers")
        .whenScenarioStateIs("available")
        .willReturn(aResponse().withStatus(200))
);
```

Scenario mô phỏng trạng thái chuyển từ lỗi sang thành công. Khi test chạy lại, phải reset scenario hoặc dùng server riêng để trạng thái không bị giữ từ test trước.

## 8. Xác minh request mà ứng dụng đã gửi

Chỉ kiểm tra response trả về chưa đủ để biết ứng dụng đã gọi phụ thuộc đúng cách. Một stub có matcher quá rộng có thể trả response thành công dù request thiếu header hoặc gửi sai dữ liệu.

### 8.1. Kiểm tra số lần gọi

```java
wireMock.verify(
    1,
    postRequestedFor(urlPathEqualTo("/v1/payments"))
        .withHeader("Idempotency-Key", equalTo("run-1842-payment-01"))
);
```

Ví dụ xác minh đúng một request được gửi và có idempotency key mong đợi. Với retry test, số lần gọi phải khớp chính sách retry đã thiết kế.

### 8.2. Kiểm tra body và query

```java
wireMock.verify(
    postRequestedFor(urlPathEqualTo("/v1/payments"))
        .withQueryParam("source", equalTo("checkout"))
        .withRequestBody(matchingJsonPath("$.currency", equalTo("VND")))
);
```

Không xác minh những chi tiết ngẫu nhiên như thứ tự header, boundary multipart hoặc User-Agent trừ khi chúng là một phần của hợp đồng. Assertion nên tập trung vào điều kiện có ý nghĩa đối với hành vi ứng dụng.

### 8.3. Kiểm tra request không khớp

Khi test thất bại vì WireMock trả `404`, xem request journal và unmatched request để biết request thực tế khác mapping ở đâu. So sánh method, URL, query, header và body. Không nới matcher cho đến khi test pass mà chưa xác định request đúng theo hợp đồng là gì.

Request journal có thể lưu body và header chứa dữ liệu nhạy cảm. Chỉ dùng dữ liệu giả, giới hạn quyền đọc log và tránh in Authorization/Cookie vào báo cáo.

## 9. Ví dụ JUnit 5 hoàn chỉnh

Ví dụ dưới đây khởi chạy một WireMock server với cổng động cho mỗi test, gửi request bằng Java HTTP Client và xác minh cả response lẫn request đã nhận.

```java
import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.containing;
import static com.github.tomakehurst.wiremock.client.WireMock.equalTo;
import static com.github.tomakehurst.wiremock.client.WireMock.matchingJsonPath;
import static com.github.tomakehurst.wiremock.client.WireMock.post;
import static com.github.tomakehurst.wiremock.client.WireMock.postRequestedFor;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathEqualTo;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import com.github.tomakehurst.wiremock.WireMockServer;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

class PaymentGatewayClientTest {
    private WireMockServer wireMock;
    private HttpClient httpClient;

    @BeforeEach
    void startServer() {
        wireMock = new WireMockServer(options().dynamicPort());
        wireMock.start();
        httpClient = HttpClient.newHttpClient();
    }

    @AfterEach
    void stopServer() {
        if (wireMock != null && wireMock.isRunning()) {
            wireMock.stop();
        }
    }

    @Test
    void sendsPaymentAndReadsAcceptedResponse() throws Exception {
        wireMock.stubFor(
            post(urlPathEqualTo("/v1/payments"))
                .withHeader("Content-Type", containing("application/json"))
                .withRequestBody(matchingJsonPath("$.amount", equalTo("125000")))
                .willReturn(aResponse()
                    .withStatus(201)
                    .withHeader("Content-Type", "application/json")
                    .withBody("{\"paymentId\":\"pay-1842\",\"status\":\"ACCEPTED\"}"))
        );

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(wireMock.baseUrl() + "/v1/payments"))
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", "run-1842-payment-01")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"orderId\":\"order-1842\",\"amount\":125000}"))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        assertEquals(201, response.statusCode());
        assertTrue(response.body().contains("pay-1842"));

        wireMock.verify(
            1,
            postRequestedFor(urlPathEqualTo("/v1/payments"))
                .withHeader("Idempotency-Key", equalTo("run-1842-payment-01"))
        );
    }
}
```

Có thể thay assertion chuỗi bằng JSON parser và assertion theo field để kiểm tra response có cấu trúc tốt hơn. Test này minh họa vòng đời thủ công; dự án có thể dùng JUnit 5 extension nếu đã quản lý extension dependency và lifecycle theo chuẩn riêng.

Mỗi test có server riêng nên request journal và mapping không bị lẫn giữa các test. Với suite lớn, có thể dùng server cấp class nếu mapping bất biến, nhưng cần kiểm soát reset journal, scenario và concurrency. Không chia sẻ một server mutable giữa các test chạy song song nếu chưa có cơ chế cô lập.

## 10. Quản lý mapping bằng file

Với nhiều endpoint hoặc response phức tạp, lưu stub mapping thành file giúp review và tái sử dụng. WireMock thường tìm mapping trong thư mục `mappings` và body file trong `__files` khi dùng file-based configuration.

Ví dụ cấu trúc:

```text
src/test/resources/wiremock/
  mappings/
    payment-accepted.json
    payment-declined.json
    inventory-available.json
  __files/
    payment-accepted.json
    payment-declined.json
    inventory-available.json
```

Mapping `payment-accepted.json` minh họa:

```json
{
  "request": {
    "method": "POST",
    "urlPath": "/v1/payments",
    "headers": {
      "Content-Type": {
        "contains": "application/json"
      }
    },
    "bodyPatterns": [
      {
        "matchesJsonPath": "$.orderId"
      }
    ]
  },
  "response": {
    "status": 201,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "paymentId": "pay-example",
      "status": "ACCEPTED"
    }
  }
}
```

Mapping file cần được review như code: matcher đủ chặt, response tuân theo schema, không chứa credential hoặc dữ liệu production và có tên mô tả tình huống. Tránh một mapping tổng quát trả `200` cho mọi path vì nó có thể làm test pass dù ứng dụng gọi sai endpoint.

## 11. Quản lý trạng thái và reset giữa các test

WireMock có thể giữ mapping, scenario state và request journal trong suốt thời gian server hoạt động. Nếu dùng lại server, dữ liệu của test trước có thể ảnh hưởng test sau.

### 11.1. Chọn vòng đời server

Các lựa chọn phổ biến:

- **Server theo test method:** mức cô lập cao; khởi động/tắt nhiều lần hơn.
- **Server theo test class:** giảm chi phí khởi động; cần reset request journal và scenario giữa các method.
- **Server theo worker:** phù hợp khi worker chạy nhiều test tuần tự và có cơ chế namespace/reset rõ.
- **Server dùng chung toàn suite:** chỉ phù hợp khi mapping bất biến và mỗi test có request scope riêng; khó kiểm soát khi chạy song song.

Ưu tiên server theo test khi test thay đổi mapping hoặc scenario. Nếu tối ưu thời gian bằng server dùng chung, cần đo hiệu quả và kiểm tra không có trạng thái chéo.

### 11.2. Reset mapping và request journal

WireMock hỗ trợ thao tác reset mapping và request journal. Phân biệt:

- Xóa/reset mapping để loại stub của test trước.
- Xóa request journal để verification chỉ nhìn thấy request trong phạm vi test hiện tại.
- Reset scenario state để chuỗi response bắt đầu lại từ trạng thái ban đầu.

Một thao tác reset toàn bộ có thể xóa cả mapping mặc định và mapping đã nạp. Hãy dùng đúng API theo phiên bản và chỉ reset server mà test đang sở hữu. Không gọi reset toàn cục trên server được chia sẻ với test khác.

### 11.3. Cleanup khi test thất bại

Đăng ký stop server trong `@AfterEach`, JUnit extension hoặc resource manager ngay sau khi server khởi động. Nếu setup tạo thêm container/network/volume, đăng ký cleanup từng tài nguyên sau khi cấp phát thành công. Teardown phải chạy khi assertion thất bại; cleanup cấp run hoặc TTL là lớp dự phòng khi process bị kill.

## 12. Chạy WireMock an toàn trong CI/CD

CI nên khởi động mock server như một dependency của test job, truyền endpoint thực tế cho ứng dụng và thu hồi server sau khi test kết thúc.

### 12.1. Cấp cổng động và tránh xung đột

Không dùng cổng cố định giống nhau cho mọi worker. Dùng dynamic port hoặc cơ chế port allocation của container runtime. Truyền base URL tới test qua cấu hình run; không ghi endpoint mock vào file production config.

### 12.2. Cô lập mapping và request journal

Mỗi worker cần server hoặc namespace mapping riêng. Nếu dùng file mapping bất biến chung, vẫn cần request journal và scenario state riêng. Không để một worker reset server trong khi worker khác đang gửi request.

### 12.3. Chặn gọi nhầm dịch vụ thật

Khi test được thiết kế để gọi WireMock, cấu hình endpoint mock qua dependency injection hoặc test profile và kiểm tra URL hiệu lực trước khi chạy. Với test có rủi ro, giới hạn egress từ runner để request không thể đi tới host production hoặc đối tác ngoài dự kiến.

Không dùng fallback từ mock sang live endpoint khi WireMock không sẵn sàng. Nếu mock server không khởi động, test phải fail setup hoặc blocked rõ ràng.

### 12.4. Thu thập log và request journal

Khi test thất bại, lưu log server và thông tin request không khớp để điều tra. Trước khi upload, redact header xác thực, cookie, token và dữ liệu cá nhân. Gắn log với run ID, worker ID và test case ID; đặt retention theo chính sách.

### 12.5. Kiểm tra readiness

Không bắt đầu test ngay sau khi gửi lệnh start server nếu startup bất đồng bộ. Chờ server báo sẵn sàng hoặc kiểm tra health/admin endpoint với timeout có giới hạn. Nếu không sẵn sàng, dừng test và báo lỗi khởi tạo; không dùng sleep cố định dài để che lỗi startup.

## 13. Giữ stub gần với hợp đồng dịch vụ thật

Một mock có thể khiến test pass trong khi tích hợp thật vẫn lỗi nếu mapping không còn phản ánh API thực tế. Đây là một trong những rủi ro lớn nhất khi giả lập phụ thuộc.

### 13.1. Dùng hợp đồng API làm nguồn chuẩn

Stub nên dựa trên OpenAPI, schema, tài liệu API hoặc consumer/provider contract đã được thống nhất. Kiểm tra:

- HTTP method và path.
- Query parameter và header bắt buộc.
- Kiểu dữ liệu, trường bắt buộc và enum trong request/response.
- Status code và error schema.
- Quy tắc idempotency, retry và rate limit.
- Timeout, pagination và hành vi bất đồng bộ nếu có.

Không tự sáng tác response body đơn giản hơn hợp đồng đến mức bỏ qua trường mà ứng dụng thật cần xử lý.

### 13.2. Kết hợp consumer-driven contract testing

Consumer contract ghi lại cách ứng dụng mong muốn sử dụng provider. Provider verification xác nhận dịch vụ thực đáp ứng hợp đồng đó. WireMock có thể hỗ trợ test consumer bằng stub, nhưng stub pass tự nó không chứng minh provider thật đáp ứng hợp đồng.

Với phụ thuộc quan trọng, nên có pipeline kiểm tra contract hoặc test tích hợp sandbox định kỳ. Khi provider đổi schema hoặc status code, cập nhật stub và test cùng thay đổi hợp đồng đã review.

### 13.3. Tránh over-mocking

Không giả lập chính lớp đang cần kiểm tra. Nếu mục tiêu là xác minh serialization HTTP client, mock server phù hợp. Nếu mục tiêu là xác minh routing, TLS, authentication hoặc hành vi provider thật, cần test ở lớp tích hợp phù hợp.

Mock mọi dependency có thể khiến test chỉ kiểm tra các giả định do chính test tạo ra. Hãy chọn ranh giới giả lập rõ ràng: kiểm tra logic ứng dụng với phản hồi kiểm soát được, sau đó bổ sung một số test với hệ thống thật hoặc sandbox để kiểm tra kết nối và tương thích.

## 14. Mô phỏng xác thực, TLS và dữ liệu nhạy cảm

Nếu test cần kiểm tra header `Authorization`, cookie hoặc token, hãy dùng credential giả và chỉ xác minh rằng client gửi đúng loại header hoặc token đã tạo cho test. Không dùng token production trong mapping hoặc request journal.

Nếu TLS là một phần của yêu cầu, cấu hình WireMock HTTPS với chứng chỉ test được quản lý. Client cần truststore phù hợp; không tắt kiểm tra chứng chỉ trong code production chỉ để test dễ chạy. Với mTLS, cần mô phỏng cả client certificate và server trust theo đúng mục tiêu test; nếu công cụ mock không thể tái hiện chính xác, dùng test environment chuyên biệt.

Không đưa secret vào JSON mapping, `__files`, command line hoặc log. Với URL có query token, chỉ ghi endpoint đã redact. Admin API của WireMock phải nằm trong phạm vi mạng kiểm thử và không được cấp quyền truy cập rộng.

## 15. Chẩn đoán lỗi giả lập HTTP

| Dấu hiệu | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| WireMock trả `404` | Không có mapping khớp hoặc URL/method khác dự kiến. | Xem unmatched request, query, header và body. |
| Test nhận response của stub khác | Mapping chồng lấp hoặc priority không rõ. | Kiểm tra độ cụ thể matcher và thứ tự/priority mapping. |
| Test chạy riêng pass nhưng suite fail | Server, scenario hoặc request journal bị chia sẻ. | Kiểm tra lifecycle server và reset giữa test. |
| CI báo port already in use | Cổng cố định hoặc server cũ chưa dừng. | Dùng dynamic port, kiểm tra cleanup và runner ownership. |
| Client timeout dù stub trả response | Delay vượt timeout, endpoint sai hoặc server chưa ready. | So sánh client timeout, stub delay, base URL và health status. |
| Request tới dịch vụ thật | Test profile chưa thay endpoint hoặc fallback còn bật. | Log base URL hiệu lực và giới hạn egress. |
| Retry test không ổn định | Scenario state không reset hoặc assertion dựa trên sleep. | Reset scenario, dùng condition-based wait và verify request count. |
| Stub pass nhưng sandbox fail | Mapping lệch hợp đồng hoặc provider thay đổi. | Đối chiếu schema/contract và chạy provider verification. |
| Log mock chứa dữ liệu nhạy cảm | Request journal ghi header/body nguyên bản. | Dùng dữ liệu giả, redact và giới hạn quyền artifact. |

Khi điều tra, giữ nguyên request thực tế và mapping đang được dùng để tái hiện. Không sửa matcher ngay để ép test pass trước khi xác định request sai hay stub sai.

## 16. Checklist review test dùng HTTP mock

### Thiết kế mock

- [ ] Ranh giới giả lập và dịch vụ được thay thế đã được xác định.
- [ ] Mapping dựa trên hợp đồng API hoặc yêu cầu đã được xác nhận.
- [ ] Matcher kiểm tra đủ method, path, query, header và body cần thiết.
- [ ] Response có status, header và body đúng với tình huống kiểm thử.
- [ ] Có trường hợp thành công, lỗi nghiệp vụ và lỗi hạ tầng liên quan.
- [ ] Timeout/retry chỉ được mô phỏng khi test cần xác minh hành vi đó.
- [ ] Mapping chồng lấp và priority được kiểm soát.

### Cô lập và vòng đời

- [ ] Server dùng cổng động hoặc port allocation an toàn.
- [ ] Mapping, scenario và request journal không bị lẫn giữa test/worker.
- [ ] Server được cleanup khi assertion hoặc setup thất bại.
- [ ] Reset chỉ tác động server thuộc test run hiện tại.
- [ ] CI chờ readiness và không fallback sang endpoint thật.
- [ ] Admin API không bị mở ra ngoài mạng kiểm thử.

### Verification và bảo mật

- [ ] Test xác minh request quan trọng đã được gửi đúng số lần.
- [ ] Request không khớp được điều tra thay vì nới matcher tùy tiện.
- [ ] Request journal và log đã loại bỏ credential/dữ liệu nhạy cảm.
- [ ] Không có secret hoặc dữ liệu production trong mapping/fixture.
- [ ] Có test contract hoặc sandbox phù hợp để phát hiện stub drift.
- [ ] Kết quả và log gắn với run ID, worker ID và test case ID.

## 17. Duy trì mock server trong CI/CD

Khi API provider thay đổi, cập nhật stub, schema và test cùng một thay đổi có review. Định kỳ so sánh response mapping với tài liệu API hoặc contract mới nhất. Xóa mapping không còn dùng và theo dõi những stub không được test nào gọi tới vì chúng có thể đã lỗi thời.

Theo dõi tỷ lệ unmatched request, số lần retry, thời gian startup mock server và lỗi cleanup. Nếu unmatched request tăng sau một thay đổi, xác định đó là thay đổi client có chủ ý, defect hay stub chưa được cập nhật. Nếu suite flaky, kiểm tra server dùng chung, scenario state, port và request journal trước khi tăng retry.

Giả lập HTTP hiệu quả khi nó làm cho hành vi phụ thuộc có thể kiểm soát và kết quả có thể lặp lại, đồng thời vẫn giữ được liên hệ với hợp đồng thật. WireMock hoặc công cụ tương đương cung cấp một ranh giới rõ để kiểm tra request, response và lỗi; quản lý đúng mapping, lifecycle, isolation và contract giúp nhóm phát hiện defect sớm mà không phụ thuộc vào trạng thái ngẫu nhiên của dịch vụ bên ngoài.
