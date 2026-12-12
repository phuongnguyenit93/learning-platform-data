# Kiểm thử client dùng RestClient, WebClient hoặc OpenFeign

## 1. Mục tiêu và vấn đề cần giải quyết

Trong kiến trúc microservice Java/Spring, **checkout-service** gọi **inventory-service** để đọc tồn kho trước khi xác nhận đơn hàng. Đội phát triển có thể xây dựng HTTP client bằng **Spring RestClient**, **Spring WebClient** hoặc **Spring Cloud OpenFeign**. Cùng một endpoint và cùng một JSON response, nhưng ba client khác nhau ở cách cấu hình URL, thực thi HTTP, chuyển đổi JSON, truyền header, xử lý lỗi và kiểm tra kết quả trong JUnit.

Chỉ dùng Mockito để giả lập phương thức **InventoryClient.getStock(...)** sẽ không chứng minh client phát ra đúng **GET**, đúng URI, đúng header hoặc parse được response thật. Ngược lại, nếu mọi bài kiểm thử đều gọi inventory-service triển khai trên một môi trường dùng chung, test có thể chập chờn vì mạng, dữ liệu thay đổi và thời điểm deploy.

**Pact consumer testing** tạo một ranh giới kiểm thử hữu ích: khai báo interaction HTTP bằng Pact DSL, cho HTTP client **thật** gửi request đến **Pact mock server**, kiểm tra request và response mẫu, sau đó sinh **pact file**. Phía inventory-service dùng pact file để **provider verification** trên implementation thật; Pact Broker quản lý hợp đồng và kết quả xác minh theo phiên bản.

Bài thuộc chương **Pact với Spring** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Phạm vi module là thực hành tự động hóa contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ viết interaction consumer đến provider verification, sinh stub, cô lập dữ liệu, quản lý phiên bản và kết nối CI/CD. Trọng tâm riêng của bài này là **cách đưa RestClient, WebClient và OpenFeign vào cùng quy trình Pact consumer test**.

Sau bài học, bạn sẽ có khả năng:

1. Giải thích vì sao phải kiểm thử adapter HTTP thật thay vì chỉ mock interface nghiệp vụ.
2. Dùng một Pact interaction cho ba kiểu client, đồng thời hiểu cách chạy từng test.
3. Cấu hình base URL của RestClient và WebClient trỏ tới mockServer.getUrl().
4. Tạo một Feign proxy thật cho kiểm thử và phân biệt proxy kiểm thử với bean OpenFeign do Spring quản lý.
5. Viết assertion cho blocking response, reactive Mono và hành vi ném exception.
6. Bảo vệ nhánh 404/503, JSON rỗng/204, header, query và DTO mapping phù hợp.
7. Tránh lỗi test xanh giả và hiểu đường đi tiếp theo của pact file tới provider verification/CI.

## 2. Cùng một hợp đồng HTTP, ba cách hiện thực client

Tình huống xuyên suốt:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Inventory-service cam kết có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false
}
~~~

DTO mà checkout-service sử dụng:

~~~java
public record StockView(
    String sku,
    int available,
    boolean backorder
) {}
~~~

**Điểm chung:** Dù client được viết bằng thư viện nào, request phải có method, path và header phù hợp; JSON phải được chuyển thành StockView; consumer phải có hành vi rõ ràng khi provider trả status lỗi hoặc không có body.

**Điểm khác:** Cách thực thi test và đưa URL mock server vào adapter.

| Tiêu chí | RestClient | WebClient | Spring Cloud OpenFeign |
| --- | --- | --- | --- |
| Mô hình gọi | Đồng bộ, fluent API. | Reactive, thường trả Mono/Flux. | Declarative interface; proxy thông thường có lời gọi blocking. |
| Cấu hình URL | RestClient.builder().baseUrl(...). | WebClient.builder().baseUrl(...). | Bean/proxy cần URL qua Spring Cloud config hoặc Feign builder. |
| Kích hoạt HTTP | Khi gọi retrieve/execute. | Khi có subscriber vào Mono/Flux. | Khi gọi phương thức trên Feign proxy. |
| Kết quả thành công | StockView hoặc ResponseEntity. | Mono<StockView>, Mono<ResponseEntity<...>>. | StockView hoặc response type khai báo ở interface. |
| Lỗi 4xx/5xx mặc định | retrieve() thường ném RestClientResponseException. | retrieve() phát tín hiệu onError với WebClientResponseException. | Feign thường ném FeignException cho status lỗi. |
| Test trong JUnit | Assert trực tiếp giá trị/exception. | StepVerifier để subscribe và assert. | Gọi proxy thật, assert giá trị/exception. |
| Rủi ro thường gặp | Test mock nhầm RestClient thay vì HTTP thật. | Quên subscribe làm request không chạy. | Mock interface Feign hoặc không nạp đúng Contract/Encoder/Decoder. |

Mỗi công cụ đều có thể tham gia contract testing. **Pact không yêu cầu một HTTP client cụ thể**; nó kiểm tra HTTP request thực tế và trả response mẫu cho code consumer đang chạy.

## 3. Luồng consumer Pact test trong Spring

~~~mermaid
sequenceDiagram
    participant T as JUnit 5 + Pact
    participant C as Client thật (Rest/Web/Feign)
    participant M as Pact mock server
    participant F as Pact file
    T->>T: @Pact khai báo interaction
    T->>M: Khởi tạo mock server
    T->>C: Truyền URL mock và gọi nghiệp vụ
    C->>M: HTTP GET /api/stocks/SKU-123
    M->>M: Đối chiếu request theo pact
    M-->>C: 200 + JSON mẫu
    C-->>T: DTO / Mono / Feign result
    T->>T: Assert hành vi consumer
    T->>F: Ghi pact artifact sau test hợp lệ
~~~

Sự khác biệt về HTTP client xảy ra ở đoạn **gọi nghiệp vụ, kích hoạt request và assertion**. **Pact interaction không cần được viết lại thành ba hợp đồng khác nhau** nếu cả ba adapter đều gửi cùng một HTTP contract.

Trong một hệ thống thật, checkout-service thường chọn **một adapter** cho một điểm tích hợp. Các test của ba adapter dưới đây là **ba lựa chọn minh họa**. Không cần duy trì cả ba chỉ vì đang học ba thư viện; hãy kiểm thử đúng adapter mà ứng dụng triển khai. Nếu cùng dự án cố ý hỗ trợ nhiều adapter, có thể dùng cùng interaction để kiểm tra từng adapter, nhưng cần quản lý artifact/ghép interaction theo cấu hình Pact của build.

## 4. Cấu hình thư viện và phiên bản

Ví dụ giả định:

- Java 17 hoặc cao hơn, JUnit Jupiter 5.
- Pact JVM consumer JUnit 5 với các package minh họa trong bài.
- Spring Framework 6.1+ cho **RestClient**; thường được dùng với Spring Boot 3.2+.
- Spring WebFlux cho **WebClient** và Reactor Test cho **StepVerifier**.
- Spring Cloud OpenFeign tương thích với phiên bản Spring Boot của dự án.

Ví dụ Gradle Kotlin DSL **minh họa tọa độ phụ thuộc**, không cố định phiên bản:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")

    // Chỉ thêm khi ứng dụng cần WebClient.
    implementation("org.springframework.boot:spring-boot-starter-webflux")

    // Chỉ thêm khi ứng dụng dùng Spring Cloud OpenFeign.
    implementation("org.springframework.cloud:spring-cloud-starter-openfeign")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("au.com.dius.pact.consumer:junit5:<pact-version>")
    testImplementation("io.projectreactor:reactor-test")

    // Dùng cho ví dụ Feign.builder + Jackson Decoder.
    testImplementation("io.github.openfeign:feign-jackson")
}
~~~

Với Spring Cloud, phiên bản thường được quản lý bằng **BOM tương ứng** và phải phù hợp với Spring Boot. Không lấy một version ngẫu nhiên của Spring Cloud OpenFeign chỉ vì ví dụ Java compile được. Tọa độ, API và DSL Pact cũng có thể thay đổi giữa các thế hệ; hãy chọn một bộ thư viện nhất quán cho toàn dự án.

**Ghi chú về phạm vi:** Nếu ứng dụng chỉ dùng RestClient, không cần thêm WebFlux hoặc OpenFeign để làm Pact test. Thư viện nào được test thì chỉ cài phần phụ thuộc liên quan, giảm xung đột classpath và chi phí duy trì.

## 5. Viết Pact interaction chung

Ta định nghĩa một interaction được consumer cần:

**Given:** SKU-123 tồn tại trong inventory-service.

**When:** checkout-service gọi GET /api/stocks/SKU-123 và yêu cầu JSON.

**Then:** provider trả 200 JSON có sku, available, backorder với các matcher thích hợp.

Ví dụ Pact JVM DSL:

~~~java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import java.util.Map;

@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockAvailablePact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 tồn tại trong kho")
        .uponReceiving("GET tồn kho của SKU-123")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7)
            .booleanType("backorder", false))
        .toPact();
}
~~~

**Phân biệt ví dụ và matcher:**

| Field | Giá trị mẫu | Cam kết theo DSL |
| --- | --- | --- |
| sku | SKU-123 | Giá trị cố định trong interaction này. |
| available | 7 | Phải là integer, không nhất thiết bằng 7 trên provider thật. |
| backorder | false | Phải là boolean; provider verification có thể chấp nhận true nếu chỉ dùng matcher kiểu. |
| status | 200 | Trạng thái HTTP 200 trong provider state này. |
| Content-Type | application/json | Header response theo điều kiện pact. |

Trên mock server, response mẫu có available=7 nên assertion consumer có thể kiểm tra bằng 7. Khi provider verification diễn ra trên inventory-service thật, integer matcher cho phép giá trị tồn kho biến thiên hợp lệ.

**Provider state** không tự tạo dữ liệu trong consumer test. Khi verifier chạy ở phía inventory-service, handler tương ứng phải chuẩn bị dữ liệu cho SKU-123. Nếu không có state handler hoặc fixture tương ứng, verification có thể thất bại dù client đã test xanh.

## 6. Kiểm thử RestClient: adapter đồng bộ

### 6.1. Client production nhận baseUrl từ bên ngoài

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class RestInventoryClient {
    private final RestClient http;

    public RestInventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public StockView getStock(String sku) {
        return http.get()
            .uri("/api/stocks/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(StockView.class);
    }
}
~~~

Trong ứng dụng, baseUrl có thể được inject từ configuration, service discovery hoặc bean RestClient.Builder. Trong Pact test, truyền **mockServer.getUrl()**. Cách viết này giữ nguyên logic tạo request và deserialize của adapter; thay đổi duy nhất là endpoint mà request được gửi tới.

### 6.2. JUnit 5 consumer Pact test

Giả định phương thức **stockAvailablePact(...)** ở mục 5 nằm trong cùng lớp:

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class RestInventoryPactTest {

    // Đặt stockAvailablePact(...) của mục 5 ở đây.

    @Test
    @PactTestFor(pactMethod = "stockAvailablePact")
    void getStockDungHttpContract(MockServer mockServer) {
        RestInventoryClient client =
            new RestInventoryClient(mockServer.getUrl());

        StockView stock = client.getStock("SKU-123");

        assertNotNull(stock);
        assertEquals("SKU-123", stock.sku());
        assertEquals(7, stock.available());
        assertFalse(stock.backorder());
    }
}
~~~

**Điều test xác minh:**

1. Pact dựng mock HTTP server và nạp interaction.
2. RestInventoryClient gửi GET với URI và Accept header do code thật tạo.
3. Pact mock server kiểm tra request có khớp mô tả interaction không.
4. Server trả status/header/body ví dụ.
5. RestClient dùng cơ chế chuyển JSON của project để tạo StockView.
6. Assertion kiểm tra kết quả mà checkout-service nhận được.

Không được thay RestInventoryClient bằng một Mockito mock kiểu **when(client.getStock(...)).thenReturn(...)**. Khi đó **không có HTTP request** đến Pact mock server và test không còn kiểm tra ranh giới tích hợp.

### 6.3. Ưu điểm và giới hạn

RestClient phù hợp với ứng dụng Spring MVC đồng bộ. Test đơn giản vì lời gọi trả StockView trực tiếp. Nhưng nếu ứng dụng production cấu hình custom **ObjectMapper**, message converters, interceptors, authentication hoặc retry trên bean RestClient, đoạn ví dụ tự tạo builder có thể **không bao gồm cấu hình ấy**.

Trong dự án thật, có thể inject RestClient.Builder đã được Boot cấu hình hoặc tạo adapter từ cùng một factory với production, chỉ thay base URL. Khi phải kiểm tra nhiều thuộc tính wiring của Spring, nên dùng một **Spring context test** để inject client bean thật vào JUnit. Pact không tự kiểm tra cấu hình mà test đã chủ động bỏ qua.

## 7. Kiểm thử WebClient: không quên subscribe

### 7.1. Adapter trả Mono thay vì StockView

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryClient {
    private final WebClient http;

    public ReactiveInventoryClient(String baseUrl) {
        this.http = WebClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public Mono<StockView> getStock(String sku) {
        return http.get()
            .uri("/api/stocks/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(StockView.class);
    }
}
~~~

**Điểm cốt lõi:** Mono thông thường chỉ mô tả một pipeline bất đồng bộ/reactive. Việc gọi **client.getStock("SKU-123")** và cất Mono vào biến chưa chắc đã phát HTTP request. Cần **subscribe** để request được thực thi.

Một lỗi test rất phổ biến:

~~~java
Mono<StockView> result = client.getStock("SKU-123");
assertNotNull(result); // Chỉ xác nhận Mono object tồn tại!
~~~

Lời assert này không chứng minh request đã đến mock server, không kiểm tra JSON parse và không kiểm tra giá trị StockView.

### 7.2. Dùng Reactor StepVerifier

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import reactor.test.StepVerifier;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class ReactiveInventoryPactTest {

    // Đặt stockAvailablePact(...) của mục 5 ở đây.

    @Test
    @PactTestFor(pactMethod = "stockAvailablePact")
    void webClientGuiGetVaDocJson(MockServer mockServer) {
        ReactiveInventoryClient client =
            new ReactiveInventoryClient(mockServer.getUrl());

        StepVerifier.create(client.getStock("SKU-123"))
            .assertNext(stock -> {
                assertEquals("SKU-123", stock.sku());
                assertEquals(7, stock.available());
                assertFalse(stock.backorder());
            })
            .expectComplete()
            .verify(Duration.ofSeconds(5));
    }
}
~~~

**StepVerifier** subscribe vào Mono, chờ response, kiểm tra phần tử được phát ra, và xác minh luồng kết thúc thành công. Timeout trong ví dụ ngăn một test treo vô hạn; nó không tự định nghĩa SLA latency của API.

Không gọi **block()** tùy tiện bên trong reactive event loop của ứng dụng. Trong một unit/contract test đồng bộ, block với timeout có thể dùng nếu thiết kế cho phép, nhưng **StepVerifier** thường thể hiện rõ hơn thành công, lỗi và completion của Reactor.

### 7.3. Hiểu lỗi reactive

Với **retrieve()**, WebClient thường biến HTTP 4xx/5xx thành tín hiệu **onError** chứa WebClientResponseException nếu chưa có status handler riêng. Test phải kiểm tra **tín hiệu lỗi**; không mong catch exception ngay khi gọi phương thức trả Mono.

~~~java
StepVerifier.create(client.getStock("SKU-MISSING"))
    .expectErrorMatches(error ->
        error instanceof
            org.springframework.web.reactive.function.client
                .WebClientResponseException.NotFound)
    .verify(Duration.ofSeconds(5));
~~~

Đoạn này là phần **assertion cho một interaction 404 riêng**: Pact mock server phải được khai báo trả 404 cho request SKU-MISSING. Nếu production client đã chuyển 404 thành Mono.empty() hoặc exception nghiệp vụ khác, cần assert **hành vi thật của adapter**, không sao chép mặc định của thư viện.

### 7.4. Flux và stream có nhiều phần tử

Nếu endpoint trả JSON array và adapter khai báo **Flux<StockView>**, cần test số phần tử, kiểu dữ liệu và completion theo nhu cầu consumer. Nếu adapter trả **Mono<List<StockView>>**, lại cần assert list được deserialize như một giá trị duy nhất. Hai dạng reactive này không hoán đổi về ngữ nghĩa chỉ vì đều lấy từ JSON array.

Trong hợp đồng Pact, phân biệt:

- **200 + []:** thành công, JSON array rỗng.
- **200 + JSON null:** có body JSON là null.
- **204 No Content:** không có response content.
- **404:** lỗi tài nguyên không tồn tại theo contract.

Mono.empty() từ client có thể là cách biểu diễn một trong các trường hợp trên, nhưng Pact interaction phải diễn đạt **status/body HTTP gốc**, không suy ngược từ việc Mono không phát phần tử.

## 8. Kiểm thử Spring Cloud OpenFeign: proxy thật thay vì mock interface

### 8.1. Feign client khai báo bằng annotation

Spring Cloud OpenFeign tạo proxy HTTP cho interface được chú thích **@FeignClient**, dùng Spring MVC annotations để mô tả method và URI:

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(name = "inventory-service")
public interface InventoryFeignClient {

    @GetMapping("/api/stocks/{sku}")
    StockView getStock(
        @PathVariable("sku") String sku,
        @RequestHeader("Accept") String accept
    );
}
~~~

Lời gọi consumer:

~~~java
StockView stock =
    inventoryFeignClient.getStock("SKU-123", "application/json");
~~~

Tên **inventory-service** là định danh client trong Spring Cloud. URL thực có thể được cấu hình qua Spring Cloud OpenFeign hoặc service discovery tùy môi trường. Việc có **@FeignClient** ở interface không tự tạo HTTP request khi test chỉ gọi Mockito mock của interface ấy.

### 8.2. Tạo Feign proxy được hướng thẳng đến Pact mock server

Một cách kiểm thử gọn, không phụ thuộc cổng cố định hoặc khởi tạo toàn bộ Spring context, là dùng **Feign.builder()** tạo **proxy thật** cho interface:

~~~java
import feign.Feign;
import feign.jackson.JacksonDecoder;
import org.springframework.cloud.openfeign.support.SpringMvcContract;

static InventoryFeignClient feignClientFor(String baseUrl) {
    return Feign.builder()
        .contract(new SpringMvcContract())
        .decoder(new JacksonDecoder())
        .target(InventoryFeignClient.class, baseUrl);
}
~~~

Các thành phần quan trọng:

- **Feign.builder():** tạo proxy thực thi HTTP, không phải Mockito mock.
- **SpringMvcContract:** hiểu **@GetMapping**, **@PathVariable**, **@RequestHeader** của interface.
- **JacksonDecoder:** giải mã JSON thành StockView.
- **target(..., baseUrl):** chuyển traffic sang URL Pact mock server do extension cung cấp.

Ví dụ khai báo **feign-jackson** trong dependencies chỉ để sử dụng decoder minh họa. Trong production, Spring Cloud OpenFeign có thể cung cấp encoder/decoder/error decoder, HTTP transport, request interceptor và cấu hình riêng. Nếu mục tiêu là kiểm tra chính những cấu hình đó, phải bổ sung một test dùng **bean Feign do Spring context tạo** với URL test được override đúng thời điểm.

### 8.3. JUnit 5 Pact test cho Feign

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class FeignInventoryPactTest {

    // Đặt stockAvailablePact(...) của mục 5 ở đây.
    // Và hàm feignClientFor(...) của mục 8.2.

    @Test
    @PactTestFor(pactMethod = "stockAvailablePact")
    void feignGuiDungRequestVaParseResponse(MockServer mockServer) {
        InventoryFeignClient client =
            feignClientFor(mockServer.getUrl());

        StockView stock = client.getStock(
            "SKU-123", "application/json");

        assertEquals("SKU-123", stock.sku());
        assertEquals(7, stock.available());
        assertFalse(stock.backorder());
    }
}
~~~

Test kiểm tra interface annotations được **SpringMvcContract** chuyển thành GET/path/header và JSON được **JacksonDecoder** giải mã. Cách này phù hợp kiểm tra hợp đồng ở mức **Feign HTTP proxy**.

**Giới hạn được công bố rõ:** Vì proxy trong ví dụ được tạo bằng Feign.builder(), nó **không kiểm tra toàn bộ Spring Cloud OpenFeign auto-configuration** mà hệ thống production có thể sử dụng, chẳng hạn load balancer, cấu hình URL qua property, request interceptors, OAuth, retryer, custom decoder hoặc circuit breaker. Chúng cần một tầng test cấu hình ứng dụng riêng.

### 8.4. Khi cần kiểm thử bean OpenFeign thật trong Spring

Với dự án có nhiều interceptor hoặc policy HTTP, nên tạo test Spring context và điều khiển **URL của Feign bean** trỏ vào Pact mock server bằng configuration chính thức của Spring Cloud OpenFeign. Có thể dùng property thuộc namespace tương ứng với phiên bản Spring Cloud mà dự án đang sử dụng.

Ví dụ cấu trúc cấu hình:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            url: http://inventory-service:8080
~~~

Trong production, URL được lấy từ cấu hình môi trường; trong test phải được **override thành URL của Pact mock server**. Vì Spring tạo Feign bean khi khởi tạo context, trong khi Pact mock server có thể chỉ có địa chỉ khi bắt đầu test, cần phối hợp vòng đời cẩn thận: dùng một cách cấp URL ổn định trong test, khởi động server trước khi context nhận property hoặc dùng test-specific configuration phù hợp. **Không tự đoán rằng sửa property sau khi Feign bean đã được tạo sẽ khiến bean tự đổi URL.**

Nếu dùng cổng mock cố định để đơn giản hóa wiring, phải tránh xung đột khi chạy song song trong CI. Nếu dùng cổng động, phải bảo đảm property/base URL được cập nhật **trước khi proxy HTTP được tạo**.

## 9. Đặt ba cách kiểm thử cạnh nhau

Cùng một interaction như mục 5:

| Bước | RestClient | WebClient | OpenFeign |
| --- | --- | --- | --- |
| Tạo client trỏ mock | new RestInventoryClient(mockServer.getUrl()) | new ReactiveInventoryClient(mockServer.getUrl()) | Feign.builder().target(..., mockServer.getUrl()) |
| Thực hiện request | Gọi getStock(...) | Subscribe Mono từ getStock(...) | Gọi getStock(...) trên proxy |
| Nhận JSON | .body(StockView.class) | .bodyToMono(StockView.class) | JacksonDecoder hoặc decoder cấu hình |
| Kiểm tra thành công | assertEquals trên StockView | StepVerifier.assertNext và expectComplete | assertEquals trên StockView |
| Kiểm tra 404 mặc định | Assert exception từ retrieve() | StepVerifier.expectError... | Assert FeignException hoặc ErrorDecoder output |
| Nguy cơ xanh giả | Mockito mock adapter | Mono được tạo nhưng không subscribe | Mockito mock interface hoặc proxy test khác config production |

**Quy tắc chọn chiến lược:** chọn tầng thấp nhất vẫn thực thi **HTTP client production cần bảo vệ**. Nếu mục tiêu chỉ là contract của adapter, mock URL trực tiếp là đủ. Nếu hành vi phụ thuộc vào Spring wiring, bean interceptors và decoder tự cấu hình, cần kiểm thử thêm ở mức context/configuration.

Ba phép kiểm tra không thay thế **provider verification**. Dù RestClient, WebClient và Feign đều gửi request đúng tới Pact mock server, inventory-service thật vẫn phải được xác minh riêng theo pact file sinh ra.

## 10. Tách lỗi HTTP 404/409/503 thành Pact interaction riêng

Thành công 200 chỉ kiểm chứng một nhánh. Checkout có thể cần:

- **404 Not Found:** SKU không tồn tại; hiển thị thông báo đúng nghĩa.
- **409 Conflict:** Không thể giữ hàng do điều kiện nghiệp vụ, ví dụ số lượng không đủ.
- **503 Service Unavailable:** Provider tạm không sẵn sàng; không được ngầm biến thành “SKU không tồn tại”.

Ví dụ interaction 404:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockMissingPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-MISSING không tồn tại")
        .uponReceiving("GET trả 404 khi không có SKU")
        .path("/api/stocks/SKU-MISSING")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "STOCK_NOT_FOUND")
            .stringType("message", "Không tìm thấy SKU"))
        .toPact();
}
~~~

Contract này kiểm tra **status 404** và mã **STOCK_NOT_FOUND**. Message có thể thay đổi câu chữ nếu consumer chỉ cần hiển thị; matcher string type tránh khóa cứng thông báo mà consumer không phụ thuộc. Tại provider verification, inventory-service phải chuẩn bị state “SKU-MISSING không tồn tại” và trả đúng schema lỗi.

### 10.1. RestClient với lỗi 404

Nếu RestInventoryClient dùng **retrieve()** và không có status handler:

~~~java
@Test
@PactTestFor(pactMethod = "stockMissingPact")
void restClientNang404ThanhException(MockServer mockServer) {
    RestInventoryClient client =
        new RestInventoryClient(mockServer.getUrl());

    var error = assertThrows(
        org.springframework.web.client.HttpClientErrorException.NotFound.class,
        () -> client.getStock("SKU-MISSING"));

    assertEquals(404, error.getStatusCode().value());
}
~~~

Đoạn test minh họa hành vi mặc định khi dùng retrieve(). Ứng dụng có thể dùng **onStatus(...)** hoặc **exchange(...)** để chuyển error body thành exception nghiệp vụ, Optional.empty() hoặc result type. Khi đó assertion phải thay theo hành vi adapter **đã thiết kế**.

### 10.2. WebClient với lỗi 404

~~~java
@Test
@PactTestFor(pactMethod = "stockMissingPact")
void webClientPhatErrorKhi404(MockServer mockServer) {
    ReactiveInventoryClient client =
        new ReactiveInventoryClient(mockServer.getUrl());

    StepVerifier.create(client.getStock("SKU-MISSING"))
        .expectError(
            org.springframework.web.reactive.function.client
                .WebClientResponseException.NotFound.class)
        .verify(Duration.ofSeconds(5));
}
~~~

Nếu client đã chủ động dùng **onStatus(...)**, **onErrorResume(...)** hay map sang domain exception, test phải kiểm tra tín hiệu lỗi/kết quả đã được thiết kế. Không biến mọi 5xx thành Mono.empty() vì như vậy có thể che outage thành danh sách rỗng.

### 10.3. Feign với lỗi 404

~~~java
@Test
@PactTestFor(pactMethod = "stockMissingPact")
void feignBao404(MockServer mockServer) {
    InventoryFeignClient client =
        feignClientFor(mockServer.getUrl());

    var error = assertThrows(
        feign.FeignException.NotFound.class,
        () -> client.getStock(
            "SKU-MISSING", "application/json"));

    assertEquals(404, error.status());
}
~~~

Lời assert phù hợp Feign proxy **mặc định** trong ví dụ. Spring Cloud OpenFeign production có thể cấu hình custom **ErrorDecoder** hoặc một cơ chế khác, làm exception type thay đổi. Muốn kiểm thử cách ứng dụng map **code STOCK_NOT_FOUND** từ body thành domain exception, cần chạy đúng ErrorDecoder đó và assert kết quả tương ứng; kiểm tra riêng **FeignException.NotFound** chưa chứng minh business mapping đã đúng.

## 11. Định nghĩa hợp đồng để không bị khóa quá chặt

Một client HTTP có thể tự thêm nhiều header như User-Agent, Content-Length, connection metadata hoặc trace ID. Chỉ nên đưa vào pact những header/path/query/body mà consumer và provider thực sự xem là contract.

| Thành phần | Hướng matching | Lưu ý |
| --- | --- | --- |
| Method, URI path | Mô tả chính xác endpoint consumer sử dụng | Thay GET thành POST hoặc đổi path có thể là breaking change. |
| Query string | Match tham số provider cần nhận | Đừng khóa ngẫu nhiên thứ tự query parameter nếu không có ý nghĩa. |
| Accept | application/json khi được API yêu cầu | Tùy client có tự gửi hoặc cần cấu hình explicit. |
| Content-Type request | Chỉ có ý nghĩa với request có body tương ứng | GET thường không cần Content-Type nếu không gửi body. |
| Authorization | Kiểm tra cơ chế/header khi đây là cam kết | Không ghi token production vào pact artifact. |
| Correlation-ID | Kiểu/định dạng nếu consumer truyền | Không buộc ID ngẫu nhiên bằng một ví dụ cố định. |
| StockView.sku | Giá trị cụ thể cho SKU-123 | Trong interaction này consumer yêu cầu đúng SKU đã hỏi. |
| available | Matcher integer | Không khóa số tồn động thành 7 nếu không cần. |
| backorder | Matcher boolean | Không suy boolean false luôn đúng với mọi provider state. |

Một khác biệt nhỏ giữa RestClient, WebClient và Feign có thể đến từ **cấu hình Accept header**. Khi Pact báo request header mismatch, xem request thực tế và xác minh header nào là cam kết hợp lệ; không sửa pact chỉ để che việc adapter đang gửi sai format.

## 12. Request body, serialization và POST interaction

GET không có request body là ví dụ cơ bản. Với **POST /api/reservations**, contract còn cần kiểm tra JSON serialization phía client.

Ví dụ request:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "sku": "SKU-123",
  "quantity": 2
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "RSV-a814",
  "status": "CREATED"
}
~~~

Trong Pact DSL, mô tả request body theo các matcher phù hợp; nếu consumer buộc gửi SKU-123 và quantity 2 trong interaction này, có thể cố định hai giá trị đó ở state tương ứng. Với response **reservationId được sinh động**, dùng matcher type/regex thay vì buộc provider luôn trả RSV-a814.

Ba client chuyển đổi request body khác nhau:

~~~java
// RestClient
rest.post()
    .uri("/api/reservations")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .body(new CreateReservationRequest("SKU-123", 2))
    .retrieve()
    .body(ReservationView.class);
~~~

~~~java
// WebClient
web.post()
    .uri("/api/reservations")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .bodyValue(new CreateReservationRequest("SKU-123", 2))
    .retrieve()
    .bodyToMono(ReservationView.class);
~~~

~~~java
// Spring Cloud OpenFeign interface
@PostMapping("/api/reservations")
ReservationView create(
    @RequestBody CreateReservationRequest request);
~~~

Các DTO **CreateReservationRequest** và **ReservationView** được lược bỏ trong phần này để tập trung vào sự khác biệt cách gửi request. Trong dự án dùng OpenFeign, test proxy cần cấu hình **Encoder** thích hợp (ví dụ JacksonEncoder hoặc SpringEncoder của Spring Cloud) để serialize body. Nếu không, lỗi có thể xảy ra trước khi request tới mock server.

**Bài học từ POST:** Pact test có thể phát hiện tên field JSON bị đổi, kiểu quantity bị chuyển thành string, header Content-Type thiếu hoặc decoder không xử lý response 201. Đây là những lỗi không xuất hiện nếu chỉ mock một interface Java trả DTO.

## 13. Response rỗng: 200 với [] khác 204 No Content

Trong cùng hệ thống:

~~~http
GET /api/stocks?warehouse=HCM-EMPTY
~~~

có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

Trong khi:

~~~http
DELETE /api/reservations/RSV-123
~~~

có thể trả:

~~~http
HTTP/1.1 204 No Content
~~~

Hai trường hợp có nghĩa khác nhau:

- **200 + []** là phản hồi JSON hợp lệ, list rỗng.
- **204** là thành công **không có response content**.
- **200 + null** là một JSON literal null.
- **200 không có body** cũng không tự tương đương với một JSON array rỗng.

Một adapter nên biểu diễn rõ sự khác biệt này. Ví dụ RestClient có thể dùng **toBodilessEntity()** cho endpoint trả 204. WebClient có thể dùng **toBodilessEntity()** trả **Mono<ResponseEntity<Void>>**. Feign có thể khai báo method **void** hoặc **Response**, tùy nhu cầu consumer và quy tắc status.

Khi viết Pact interaction 204, chỉ mô tả status và những header có ý nghĩa; **không thêm body {} hoặc null**. Khi viết interaction 200 + [], cần mô tả **array rỗng** ở root hoặc field theo đúng schema, không thay bằng 204 cho tiện.

## 14. Đưa URL Pact mock vào ứng dụng đúng cách

### 14.1. Injection qua constructor/factory

Thiết kế dễ test nhất là adapter nhận **baseUrl** hoặc nhận **HTTP client builder**:

~~~java
public RestInventoryClient(String baseUrl) { ... }
public ReactiveInventoryClient(String baseUrl) { ... }
~~~

Với Feign, có thể tạo proxy test bằng Feign.builder() và **target(interface, mockServer.getUrl())**. Các ví dụ tránh phụ thuộc vào một cổng hardcoded.

### 14.2. Spring Boot bean configuration

Nếu production tạo bean RestClient/WebClient bằng Spring configuration, hãy cho URL là property của ứng dụng:

~~~yaml
clients:
  inventory:
    base-url: http://inventory-service:8080
~~~

Trong Pact test, adapter cần được tạo với baseUrl mock. Với một bài test không cần toàn bộ Spring context, có thể trực tiếp truyền URL như các ví dụ. Với **@SpringBootTest** hoặc test slice mà adapter là bean, phải override property hoặc factory một cách tương thích với **vòng đời server và context**.

Không dùng:

~~~java
new RestInventoryClient("https://inventory.prod.example.test");
~~~

trong consumer Pact test. Đó là địa chỉ ngoài phạm vi test, có thể chạm production và khiến test phụ thuộc mạng/secret thật.

### 14.3. Tránh xung đột cổng

Pact mock server có thể được tạo với cổng ngẫu nhiên. Đó là lựa chọn thường phù hợp khi nhiều test chạy song song. Nếu cần cố định cổng để cấu hình một Feign bean trong Spring context, phải xử lý xung đột cổng và tránh tái sử dụng context với URL từ một test khác.

**Đừng đổi URL sau khi request đã phát đi** và đừng giả định việc thay đổi property runtime luôn cập nhật các bean client được khởi tạo trước đó.

## 15. Kiểm thử authentication, interceptor và header

Trong hệ thống thật, adapter có thể gắn Bearer token, correlation ID, tenant ID hoặc một header được tạo tự động từ interceptor.

| Client | Cơ chế cấu hình thường gặp | Điều cần bảo vệ trong contract |
| --- | --- | --- |
| RestClient | RestClient.Builder với request interceptor/default headers | Request phải gửi đúng header mà provider yêu cầu. |
| WebClient | WebClient.Builder với filter/default headers | Header phải thực sự được áp dụng khi Mono được subscribe. |
| OpenFeign | RequestInterceptor, Encoder/Decoder, ErrorDecoder | Proxy thực sự phải mang header và xử lý status/body đúng. |

Nếu test dựng RestClient/WebClient/Feign hoàn toàn mới, bỏ qua interceptor production, nó **không chứng minh interceptor đã hoạt động**. Khi header là phần quan trọng của tích hợp, nên kiểm tra cấu hình bean hoặc trích xuất factory được dùng chung giữa production và test.

Trong pact artifact, chỉ dùng token giả như **Bearer test-token** hoặc matcher phù hợp nếu token động. **Không publish token thật, API key hay dữ liệu khách hàng thật** lên Pact Broker. Nếu provider verification cần authentication, cung cấp secret qua cấu hình CI hoặc cơ chế test token riêng; tách nó khỏi example data của contract.

## 16. Retry, timeout và kết quả của một interaction

Một adapter có thể tự retry khi gặp 503 hoặc timeout. Điều này tạo ranh giới cần hiểu:

- Pact interaction HTTP mô tả một request/response kỳ vọng.
- **Retry** có thể khiến client gửi **nhiều request** đến mock server.
- Nếu mock server được cấu hình chỉ mong một interaction, test có thể báo interaction thừa, thiếu hoặc không khớp tùy cách hoạt động của thư viện và matching mode.
- Một Pact consumer test xanh không tự chứng minh retry/backoff/circuit breaker đúng chính sách production.

Với test tập trung vào contract của một lời gọi, nên cấu hình retry có chủ đích để tránh làm nhiễu số request. Với test resilience, dùng cơ chế cho phép diễn tả chuỗi lỗi/thành công, delay, connection reset hoặc timeout. **WireMock** thường phù hợp khi cần mô phỏng thời gian và lỗi vận chuyển mạng; những test đó bổ sung chứ không thay thế Pact provider verification.

Không nhầm:

~~~text
HTTP 503 do provider trả về
~~~

với:

~~~text
Kết nối bị từ chối, DNS lỗi, timeout không có HTTP response
~~~

Hai nhóm lỗi có thể dẫn đến exception khác nhau ở RestClient, WebClient và Feign. Các bài test phải phân loại đúng theo hành vi adapter và chính sách nghiệp vụ.

## 17. Kiểm thử codec và cấu hình JSON

DTO StockView dùng kiểu **int** và **boolean**. JSON:

~~~json
{"sku":"SKU-123","available":7,"backorder":false}
~~~

khác JSON:

~~~json
{"sku":"SKU-123","available":"7","backorder":"false"}
~~~

Nếu một Jackson ObjectMapper trong môi trường test vô tình cho phép ép chuỗi thành số, client có thể parse response sai contract mà không báo lỗi. **Pact matching rules** trên provider phải bảo vệ kiểu integer/boolean, còn consumer test nên sử dụng codec thực của ứng dụng để biết DTO xử lý response mẫu ra sao.

Cẩn thận với:

- Quy tắc đặt tên JSON field (camelCase, snake_case).
- Enum có giá trị mới hoặc không hỗ trợ.
- OffsetDateTime và module Java Time của Jackson.
- Cấu hình ignore unknown properties.
- Nullable field/Optional và field bị bỏ khỏi response.
- Feign Decoder khác với ObjectMapper mà ứng dụng sử dụng ở các REST adapter khác.

Một pact có body đúng kiểu không tự bảo đảm decoder trong production đã được cấu hình tương tự test. Với các adapter có custom codec, cần đưa cấu hình đó vào test thay vì thay bằng JacksonDecoder mặc định rồi coi mọi trường hợp đã được bảo vệ.

## 18. Pact artifact được sinh và dùng thế nào?

Khi consumer test chạy thành công, Pact JVM có thể ghi hoặc ghép các interaction theo cặp consumer–provider vào pact file, ví dụ:

~~~text
checkout-service-inventory-service.json
~~~

Thư mục output có thể là **target/pacts**, **build/pacts** hoặc nơi được chỉ định qua cấu hình **pact.rootDir**, tùy build tool và phiên bản Pact JVM. Không coi sự tồn tại của file JSON cũ là bằng chứng rằng bộ test của commit hiện tại đã chạy.

Pact file chứa những thông tin như:

~~~json
{
  "consumer": {"name": "checkout-service"},
  "provider": {"name": "inventory-service"},
  "interactions": [
    {
      "description": "GET tồn kho của SKU-123",
      "providerStates": [
        {"name": "SKU-123 tồn tại trong kho"}
      ],
      "request": {
        "method": "GET",
        "path": "/api/stocks/SKU-123"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "SKU-123",
          "available": 7,
          "backorder": false
        }
      }
    }
  ]
}
~~~

Đây là JSON **lược giản nhằm giải thích cấu trúc**, không phải một pact artifact đầy đủ hoặc chính xác của mọi Pact Specification. File thực tế còn có headers, matching rules và metadata; phải đọc rules để hiểu giá trị nào cố định, giá trị nào là ví dụ.

**Pact file không nói “được sinh từ RestClient” hay “được sinh từ Feign” như một yêu cầu contract.** Nó mô tả HTTP interaction của cặp consumer/provider. Nếu consumer đổi từ RestClient sang WebClient nhưng HTTP behavior vẫn tương thích, pact có thể về mặt ngữ nghĩa không đổi. Tuy vậy, test client adapter vẫn cần chạy để chứng minh implementation mới gửi request và đọc response đúng.

## 19. Từ consumer test đến Pact Broker và provider verification

~~~mermaid
flowchart TD
    A["RestClient / WebClient / OpenFeign Pact test"] --> B["Sinh pact file có interactions + matchers"]
    B --> C["CI publish pact + checkout version/branch"]
    C --> D["Pact Broker"]
    D --> E["Inventory CI chọn pact liên quan"]
    E --> F["Dựng provider states trong Spring Boot test"]
    F --> G["Pact verifier gọi inventory-service thật"]
    G --> H["So khớp response và publish verification result"]
    H --> I["can-i-deploy theo tổ hợp phiên bản/môi trường"]
~~~

Các bước cần phân biệt:

1. **Consumer CI:** chạy Pact tests với adapter thật, xác nhận tất cả test xanh và publish file theo **consumer version** có thể truy vết commit/build.
2. **Provider CI:** lấy pact phù hợp từ Broker, dựng các **provider states**, gọi **inventory-service thật** và đối chiếu status, headers, body với matching rules.
3. **Publish verification:** kết quả được gắn với **provider version** thực tế đã kiểm tra.
4. **can-i-deploy:** kiểm tra dữ liệu tương thích giữa các phiên bản dự định triển khai và các phiên bản liên quan trong môi trường đích.

**Consumer test xanh không đủ chứng minh provider tương thích.** Pact mock server chỉ trả response do consumer định nghĩa; phải verify provider thật. Ngược lại, provider verification xanh một pact cũ không chứng minh consumer commit mới hoặc một adapter mới chưa được test đã tương thích.

## 20. Spring Cloud Contract và WireMock liên quan ra sao?

Module này có cả Pact và Spring Cloud Contract (SCC). Chúng không đồng nhất:

| Mục | Pact | Spring Cloud Contract và WireMock |
| --- | --- | --- |
| Định nghĩa hợp đồng | Consumer định nghĩa interaction bằng Pact DSL và chạy HTTP client. | Contract DSL thường được quản lý ở provider hoặc repository chia sẻ. |
| Mock cho consumer | Pact mock server. | Stub sinh từ SCC, thường được phục vụ bằng WireMock/Stub Runner. |
| Artifact | Pact file với interactions, provider states và matching rules. | Contract/test/stub artifact theo build. |
| Kiểm thử provider | Pact provider verifier đọc pact và gọi service thật. | Generated provider tests từ SCC. |
| Version/công bố kết quả | Pact Broker quản lý pact/version/verification. | Versioned stub/contract artifacts và pipeline của nhóm. |

Một RestClient/WebClient/Feign adapter cũng có thể được test bằng **WireMock** để mô phỏng server HTTP. Nhưng WireMock mapping được viết tay **không tự sinh pact file**. Nếu nhóm chọn Pact, hãy bảo đảm client test được kết nối đúng với **Pact mock server** và provider verification thực thi về sau.

Không cần ghép Pact mock server với WireMock chỉ để thực hiện cùng một interaction đơn giản. Có thể dùng WireMock riêng để mô phỏng dependency, lỗi mạng hoặc đặc tính thời gian mà Pact test không nhắm tới.

## 21. Những lỗi dễ dẫn đến test xanh giả

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| JUnit RestClient test xanh nhưng pact mock không nhận request | Client bị Mockito mock hoặc test assert DTO tự tạo | Gọi adapter thật qua mockServer.getUrl(). |
| WebClient test chỉ assert Mono khác null | Chưa subscribe; HTTP chưa chạy | Dùng StepVerifier và verify completion/error. |
| Feign test chỉ gọi Mockito mock interface | Proxy HTTP và MVC annotations chưa được thử | Tạo Feign proxy thật hoặc dùng bean do Spring cấu hình. |
| Feign gửi sai header | SpringMvcContract/RequestInterceptor không đúng hoặc bị bỏ qua | Đối chiếu headers trong pact và client configuration. |
| 404 ở Pact nhưng test mong StockView | Chưa xử lý status error | Assert exception/result type theo thiết kế adapter. |
| 204 gây lỗi parse JSON | Client cố deserialize body không tồn tại | Kiểm tra status; dùng response type không body. |
| Pact mock nhận request sai URL | Base URL vẫn trỏ production hoặc gateway | Truyền mockServer.getUrl() vào đúng adapter đang gọi. |
| Test chạy riêng xanh, suite song song đỏ | Dùng fixed mock port hoặc URL bị chia sẻ | Dùng cổng động và state/config độc lập. |
| Test xanh nhưng thiếu interaction nhánh lỗi | Chỉ viết pact cho 200 | Bổ sung interaction cho lỗi mà consumer thực sự xử lý. |
| Pact file không xuất hiện | Output ở thư mục khác, build không chạy test | Xem result test và cấu hình artifact của phiên bản Pact JVM. |
| File đã publish nhưng provider vẫn lỗi | Chưa verify provider version hiện tại | Chạy provider CI, publish verification result, kiểm tra can-i-deploy. |
| Feign adapter test xanh nhưng production khác | Test dùng decoder/interceptors khác production | Bổ sung Spring-context integration test của actual Feign bean. |

Khi Pact báo mismatch request, ưu tiên xem **method, URL path, query, headers, body** mà client thực sự gửi. Không thay pact thành một matcher bất kỳ chỉ để test xanh nếu consumer vẫn phụ thuộc một yêu cầu HTTP cụ thể.

## 22. Chiến lược test cho dự án có nhiều HTTP adapter

Một hệ thống có thể chuyển dần từ RestClient sang WebClient hoặc từ Feign sang RestClient. Để giảm trùng lặp test:

1. **Định nghĩa một API expectation rõ ràng** từ nhu cầu consumer: method, path, header, JSON schema, status/error.
2. **Tách adapter interface** ở tầng ứng dụng, ví dụ StockGateway, để logic checkout không phụ thuộc loại HTTP client.
3. **Kiểm thử contract ở adapter đang dùng thực tế** bằng Pact mock server.
4. **Kiểm thử logic checkout** với fake/in-memory gateway nếu chỉ cần unit test quyết định nghiệp vụ; không cố chạy Pact trong mọi unit test.
5. **Kiểm thử configuration/wiring** bổ sung nếu adapter dùng interceptors, credentials, retry hoặc Spring-specific decoder.
6. **Chỉ publish pact từ kết quả test hợp lệ**; không merge artifact stale khi đổi adapter.

Với một dự án có RestClient và Feign cùng gọi inventory-service, có thể lựa chọn một test cho mỗi adapter được triển khai. Nếu cả hai cùng định nghĩa interaction giống hệt và cùng ghi một file cặp consumer/provider, cần kiểm soát việc **merge/deduplicate interaction** theo phiên bản Pact JVM, đặc biệt khi CI chạy song song. Không tạo nhiều pacticipant khác nhau chỉ vì thay thư viện HTTP nếu consumer business service vẫn là cùng một ứng dụng.

### Bảo vệ thay đổi adapter

Khi migration từ RestClient sang WebClient, hãy giữ nguyên Pact interaction HTTP và thay phần test gọi adapter:

~~~text
Trước:
  assertEquals(..., restClient.getStock(...))

Sau:
  StepVerifier.create(webClient.getStock(...))
      .assertNext(...)
      .verifyComplete()
~~~

Nếu pact vẫn pass và provider verification liên quan vẫn xanh, có bằng chứng rằng HTTP contract quan sát được không bị phá vỡ. Tuy nhiên, kiểm thử reactive scheduling, thread-safety, retry và timeout vẫn cần những test phi chức năng/integration riêng.

## 23. Bài tập tình huống: cùng một API, ba client khác nhau

Checkout-service cần tạo reservation:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "sku": "SKU-123",
  "quantity": 2
}
~~~

Provider trả:

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/RSV-701
Content-Type: application/json

{
  "reservationId": "RSV-701",
  "sku": "SKU-123",
  "status": "CREATED"
}
~~~

Một trường hợp lỗi:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "OUT_OF_STOCK",
  "message": "Không đủ tồn kho"
}
~~~

### Yêu cầu A — định nghĩa Pact

Xây dựng hai interaction:

- **201:** state “SKU-123 đủ hàng để giữ 2 đơn vị”, request POST có body sku/quantity đúng; response 201 với status CREATED, reservationId theo định dạng thích hợp.
- **409:** state “SKU-123 không đủ hàng”, cùng request ở điều kiện phù hợp; response 409 với code OUT_OF_STOCK.

Quyết định rõ matcher nào dùng equality, matcher nào dùng type/regex. Nếu reservationId do POST sinh động, không khóa cứng vào RSV-701 nếu consumer chỉ cần một ID hợp lệ.

### Yêu cầu B — kiểm thử RestClient

Viết một adapter RestClient nhận base URL, gửi POST với Content-Type application/json, parse 201 thành ReservationView. Với 409, test assertion phải chứng minh client chuyển lỗi thành hành vi ứng dụng mong đợi (ví dụ domain exception).

### Yêu cầu C — kiểm thử WebClient

Viết một adapter trả Mono<ReservationView>. Trong JUnit, dùng StepVerifier:

~~~java
StepVerifier.create(client.createReservation("SKU-123", 2))
    .assertNext(reservation ->
        assertEquals("CREATED", reservation.status()))
    .verifyComplete();
~~~

Nếu không subscribe, có thể không có POST nào được gửi. Với 409, assert **error signal hoặc fallback đã thiết kế**, không chỉ so sánh Mono object.

### Yêu cầu D — kiểm thử OpenFeign

Viết interface @FeignClient với @PostMapping và @RequestBody, sử dụng proxy thật và encoder JSON. Assert rằng request được Pact mock server tiếp nhận và 201 được decoder chuyển thành ReservationView. Với 409, kiểm tra ErrorDecoder hoặc FeignException theo cấu hình ứng dụng.

### Yêu cầu E — đánh giá phạm vi bằng chứng

| Quan sát | Điều chứng minh được |
| --- | --- |
| RestClient Pact test xanh | Adapter RestClient gửi request/đọc response mẫu theo interaction. |
| WebClient Pact test xanh nhờ StepVerifier | Reactive adapter đã phát HTTP khi subscribe và xử lý response mẫu. |
| Feign Pact test xanh với Feign.builder() | Interface/proxy HTTP và decoder test được đáp ứng; chưa chắc mọi Spring auto-config production được kiểm tra. |
| Pact file đã tạo | Có artifact consumer contract của những interaction được test. |
| Provider verification xanh | Provider version được test đáp ứng những interaction/matcher đã verify. |
| can-i-deploy cho các version đích có đủ bằng chứng | Dữ liệu Broker hỗ trợ quyết định tương thích của tổ hợp phiên bản dự kiến. |

## 24. Checklist hoàn tất consumer contract test cho Spring HTTP client

- [ ] Đã chọn đúng adapter mà checkout-service thực sự sử dụng.
- [ ] Có Pact interaction nêu rõ method, path, headers, body và response.
- [ ] Client thật nhận base URL của Pact mock server, không gọi môi trường ngoài.
- [ ] RestClient không bị mock khi mục tiêu là kiểm tra HTTP request/response.
- [ ] WebClient Mono/Flux đã được subscribe và có assertion cho completion/error.
- [ ] Feign test gọi proxy thực, dùng đúng Contract và encoder/decoder cần bảo vệ.
- [ ] Nếu cần kiểm tra Spring auto-config/interceptor, có test Spring context bổ sung.
- [ ] DTO, Jackson codecs, JSON types và enum mapping phù hợp với production.
- [ ] Có interaction cho error path consumer thật sự dùng, không chỉ 200.
- [ ] 404, 409 và 503 được phân loại đúng, không che lỗi hệ thống thành “không có dữ liệu”.
- [ ] 200 với [] và 204 No Content không bị coi là tương đương.
- [ ] Authentication/trace headers được kiểm tra khi là phần của contract; không chứa secret thật.
- [ ] Retry/timeout được kiểm thử ở lớp phù hợp, tránh gây request ngoài dự kiến trong Pact test.
- [ ] Test dùng ví dụ dữ liệu ổn định, không truy cập production và không phụ thuộc thứ tự chạy.
- [ ] Pact artifact xuất phát từ test hiện tại và không bị ghi đè bởi job song song.
- [ ] Pact Broker nhận artifact gắn với consumer version, provider verification có kết quả theo provider version.
- [ ] Quyết định deploy căn cứ các version và môi trường liên quan, không chỉ một lần mock test xanh.

## 25. Tổng kết

**Pact kiểm tra hợp đồng HTTP, không kiểm tra danh tiếng của một thư viện HTTP client.** Cùng một API có thể được gọi bằng RestClient, WebClient hoặc OpenFeign; phần contract là method, path, header, body, status và matcher. Phần test phải kích hoạt **client thật**, không phải Mockito mock.

Ba nguyên tắc cần nhớ:

1. **RestClient** trả kết quả đồng bộ: inject mock base URL, gọi phương thức thật và assert DTO/exception.
2. **WebClient** dùng reactive publisher: phải subscribe (thường qua StepVerifier) để request thật sự xảy ra và kiểm tra đúng onNext/onError/onComplete.
3. **OpenFeign** cần proxy thực: test Feign.builder() có thể bảo vệ interface/HTTP contract, nhưng không tự chứng minh toàn bộ cấu hình Spring Cloud OpenFeign production nếu đã bỏ qua interceptors/decoders khác.

Cuối cùng, Pact consumer test thành công mới xác nhận **hành vi phía consumer với Pact mock server**. Muốn phát hiện thay đổi phá vỡ tích hợp trước triển khai, hãy chuyển pact file qua Pact Broker, chạy provider verification trên inventory-service thật, gắn kết quả đúng phiên bản và đưa việc kiểm tra tương thích vào CI/CD.
