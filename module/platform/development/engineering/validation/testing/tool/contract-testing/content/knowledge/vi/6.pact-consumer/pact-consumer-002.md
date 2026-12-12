# Cấu hình Pact JVM consumer với JUnit Jupiter

Trong một hệ thống microservice Java/Spring, consumer thường phát triển nhanh hơn hoặc được triển khai độc lập với provider. Khi Order Service gọi Inventory Service, một lỗi nhỏ như đổi tên trường `reservationId`, trả sai HTTP status hoặc đổi cấu trúc lỗi có thể làm hỏng đơn hàng dù từng service vẫn vượt qua unit test của riêng mình.

**Pact JVM consumer test** giải quyết một phần vấn đề đó: consumer mô tả request cần gửi và response thực sự phụ thuộc, sau đó chạy mã HTTP client của chính mình trước một **Pact mock server**. Nếu client tạo request không khớp hoặc không xử lý được response mô phỏng, test thất bại. Một contract file (Pact) được sinh ra để provider có thể xác minh trên ứng dụng thật ở bước tiếp theo.

Với **JUnit Jupiter (JUnit 5)**, Pact JVM cung cấp extension `PactConsumerTestExt` và annotation `@PactTestFor` để quản lý mock server và vòng đời test. Bài học này hướng dẫn cấu hình từ dependencies, định nghĩa interaction, khởi chạy client, kiểm tra Pact sinh ra cho đến tích hợp Pact Broker và CI/CD trong dự án Spring. Các đoạn mã là ví dụ theo Pact JVM API dòng 4.x; cần chọn phiên bản thư viện tương thích với Java, Spring và các plugin của dự án.

## 1. Phạm vi của consumer contract test

Một chu trình cơ bản:

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant P as PactConsumerTestExt
    participant C as Order Service HTTP client
    participant M as Pact Mock Server
    participant B as Pact file
    J->>P: Khởi động test method
    P->>M: Tạo mock server từ interaction
    J->>C: Gọi phương thức client thật
    C->>M: HTTP request
    M-->>C: HTTP response từ Pact
    C-->>J: Kết quả hoặc lỗi đã map
    P->>P: Kiểm tra interaction có khớp
    P->>B: Ghi Pact nếu test thành công
```

Điều consumer test có thể chứng minh:

- HTTP client của consumer gửi đúng method, path, header và body mà interaction yêu cầu.
- Client có thể giải mã response đã thỏa thuận và đưa dữ liệu vào nhánh nghiệp vụ dự kiến.
- Các lỗi được consumer sử dụng, chẳng hạn `409/INSUFFICIENT_STOCK`, được xử lý theo kỳ vọng nếu có interaction tương ứng.
- Một Pact artifact mô tả kỳ vọng có thể gửi tới provider để xác minh.

Điều nó **chưa chứng minh**:

- Provider thật hiện đang trả response này.
- Hệ thống có cập nhật database, giữ hàng hay xử lý transaction đúng hay không.
- Các request không được mô tả trong Pact cũng sẽ tương thích.
- Tính idempotent, ordering, concurrency hoặc tính đúng của nghiệp vụ qua nhiều lời gọi.

Những cam kết chưa quan sát được từ một interaction cần provider verification, provider-state fixture và integration test bổ sung.

## 2. Chuẩn bị dự án Java/Spring và JUnit Jupiter

Giả sử ta có:

- **Consumer:** `OrderService`, ứng dụng Spring Boot gọi HTTP sang service khác.
- **Provider:** `InventoryService`, cung cấp `POST /api/reservations`.
- **Framework test:** JUnit Jupiter, dùng `@Test` và Jupiter extension.
- **Giao thức:** HTTP request/response với JSON.
- **Mục tiêu:** test client mà **không cần khởi động InventoryService thật**.

Lựa chọn công nghệ cần tương thích với nhau:

| Thành phần | Mục đích | Lưu ý |
|---|---|---|
| JDK | Chạy Spring, JUnit và Pact JVM | Chọn JDK đáp ứng yêu cầu của phiên bản Pact JVM và Spring đã chốt |
| JUnit Jupiter | Khai báo test và extension lifecycle | Dùng `org.junit.jupiter.api.Test`, không trộn với JUnit 4 |
| Pact JVM consumer JUnit 5 | Mock server, Pact DSL, sinh Pact file | Dependency `au.com.dius.pact.consumer:junit5` cho Pact JVM 4.x |
| Spring HTTP client | Mã consumer thật được kiểm tra | Ví dụ dùng `RestClient` (Spring Framework 6.1+) |
| Jackson | Serialize request và deserialize response JSON | Thường có khi dự án dùng Spring Boot web starter |
| Build tool | Chạy test và quản lý artifact | Maven Surefire hoặc Gradle với JUnit Platform |
| Pact Broker (tùy chọn ở bước sau) | Chia sẻ Pact và kết quả provider verification | Không cần Broker để chạy consumer test cục bộ |

Để tập trung vào Pact, ví dụ giả định ứng dụng đã có cấu hình Spring Boot, Java và JSON phù hợp. Không cần `@SpringBootTest` chỉ để chạy consumer Pact test: khởi động cả Spring application context sẽ tăng thời gian và có thể kích hoạt database, Kafka hoặc các bean không liên quan. Chỉ khởi động context nếu mã client thật cần wiring của Spring mà không thể cấu hình gọn bằng cách khác.

### 2.1. Gradle Groovy DSL

Trong dự án Gradle đã cấu hình Java/Spring Boot và dependency management, có thể bổ sung:

```groovy
// build.gradle - phần cấu hình test liên quan
def pactVersion = providers.gradleProperty("pactVersion").get()

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation "au.com.dius.pact.consumer:junit5:" + pactVersion
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
    systemProperty 'pact.rootDir',
        layout.buildDirectory.dir('pacts').get().asFile.absolutePath
}
```

`pactVersion` phải được cung cấp bằng cấu hình phiên bản dự án hoặc tham số Gradle và **được cố định vào một phiên bản đã kiểm tra tương thích**, ví dụ một release cụ thể của dòng Pact JVM 4.x. Không đặt giá trị “latest” trôi nổi trong pipeline vì có thể khiến contract được sinh theo hành vi hoặc định dạng khác mà chưa qua review.

Nếu dự án đã có `spring-boot-starter-test`, thường không cần khai báo thêm `junit-jupiter` riêng. Nếu không dùng starter này, cần thêm JUnit Jupiter API/engine phù hợp thông qua dependency `org.junit.jupiter:junit-jupiter` và cấu hình version tương ứng.

`useJUnitPlatform()` là bước quan trọng: không bật JUnit Platform có thể khiến Gradle không phát hiện Jupiter tests. `pact.rootDir` đặt đường dẫn Pact artifact để CI biết phải lấy ở đâu thay vì phụ thuộc vào working directory mặc định.

### 2.2. Maven

Với dự án Maven dùng Spring Boot parent/BOM và JUnit Jupiter, bổ sung dependency Pact:

```xml
<dependency>
    <groupId>au.com.dius.pact.consumer</groupId>
    <artifactId>junit5</artifactId>
    <version>4.6.17</version>
    <scope>test</scope>
</dependency>
```

Phiên bản `4.6.17` chỉ là **mốc minh họa**, không phải khẳng định đây là bản mới nhất. Khi áp dụng thực tế, chốt version phù hợp JDK của dự án và quy trình quản lý dependency. Với dự án có nhiều module, nên quản lý phiên bản Pact tập trung để tránh consumer tests sinh artifact với các cơ chế không thống nhất.

Đảm bảo Maven Surefire hỗ trợ JUnit Platform; với Surefire 3.x có thể khai báo đường dẫn Pact như sau:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.2.5</version>
    <configuration>
        <systemPropertyVariables>
            <pact.rootDir>target/pacts</pact.rootDir>
        </systemPropertyVariables>
    </configuration>
</plugin>
```

Các version Maven/plugin trong ví dụ cần được đối chiếu với tiêu chuẩn build của nhóm. Nếu dùng JUnit platform qua starter Spring Boot, hãy kiểm tra dependency tree khi test không được phát hiện, vì có thể một engine khác hoặc cấu hình plugin đang can thiệp.

### 2.3. Phân biệt JUnit 4 và JUnit Jupiter

| JUnit 4 / cách cũ | JUnit Jupiter / cách bài này dùng |
|---|---|
| `org.junit.Test` | `org.junit.jupiter.api.Test` |
| `@RunWith(...)` / `@Rule` | `@ExtendWith(PactConsumerTestExt.class)` |
| JUnit 4 lifecycle annotations | `@BeforeEach`, `@AfterEach`, Jupiter extensions |
| Pact JUnit 4 runner/rule | Pact JUnit 5 extension và `@PactTestFor` |

Không thay annotation Jupiter bằng `org.junit.Test` do IDE tự import nhầm; khi đó extension Pact có thể không được gọi. Trong source nên kiểm tra import và đảm bảo test engine thực thi là Jupiter.

## 3. Xác định một interaction cụ thể trước khi viết mã

Với bài toán Order Service giữ hàng, consumer cần gọi:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-501-reserve

{"sku":"SKU-501","quantity":2}
```

Provider được kỳ vọng trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-501",
  "status": "RESERVED"
}
```

Những thành phần cần hợp đồng hóa:

| Phần tương tác | Giá trị kỳ vọng | Lý do consumer quan tâm |
|---|---|---|
| HTTP method | `POST` | Gọi thao tác tạo reservation |
| Path | `/api/reservations` | Đúng endpoint provider cung cấp |
| Request `Content-Type` | `application/json` | Provider diễn giải body là JSON |
| Request `Accept` | `application/json` | Consumer đọc JSON response |
| `Idempotency-Key` | Có theo quy ước API; ví dụ cố định trong test | Tránh tạo tác động phụ nhiều lần theo chính sách |
| Request body | SKU và quantity chính xác trong tình huống | Gửi đúng hàng và số lượng |
| HTTP status | `201` | Nhánh thành công |
| Response `status` | `RESERVED` | Trạng thái nghiệp vụ mà consumer dựa vào |
| Response `reservationId` | Chuỗi ID, không nhất thiết bằng một ID cố định | Consumer cần đọc và lưu ID để gọi tiếp |

Không cần bắt buộc `Date`, `Server`, `Content-Length` hay trace ID nếu client không đọc những giá trị đó. Việc đóng băng header runtime khiến test dễ thất bại vì thay đổi hạ tầng mà không có breaking change thật.

## 4. Đặt mã HTTP client sau một adapter rõ ràng

Contract test chỉ có ý nghĩa khi test đi qua **HTTP client thực tế** của consumer, không phải một chuỗi request do test tự viết khác với production.

Ví dụ adapter dùng Spring `RestClient` (Spring Framework 6.1+):

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record ReserveRequest(String sku, int quantity) {}

record ReservationResponse(String reservationId, String status) {}

final class InventoryClient {

    private final RestClient http;

    InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    ReservationResponse reserve(
            String sku,
            int quantity,
            String idempotencyKey) {

        return http.post()
            .uri("/api/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", idempotencyKey)
            .body(new ReserveRequest(sku, quantity))
            .retrieve()
            .body(ReservationResponse.class);
    }
}
```

Đây là **adapter minh họa tối giản**. Trong hệ thống thật, `InventoryClient` có thể nhận một `RestClient.Builder` được cấu hình sẵn interceptor, observability, timeout, HTTP client pool và authentication từ Spring. Cần bảo đảm contract test dùng cùng logic serialization, headers và error handling như mã production.

Trong unit test, constructor nhận `baseUrl` giúp trỏ client sang mock server Pact mà không đổi các đường code còn lại. Không hardcode `http://localhost:8080` trong adapter vì Pact mock server có thể chạy ở cổng khác mỗi lần test.

Nếu dùng `WebClient` hoặc `Feign`, nguyên tắc vẫn như vậy: inject base URL của mock server, giữ serializer và cách map lỗi của client thật. Ví dụ bên dưới dùng `RestClient` để giảm số phụ thuộc.

## 5. Cấu hình JUnit Jupiter extension và Pact DSL

Một test class hoàn chỉnh cho interaction thành công:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(
        consumer = "OrderService",
        provider = "InventoryService"
    )
    RequestResponsePact reserveTwoUnits(PactDslWithProvider builder) {
        return builder
            .given("SKU-501 has at least two units available")
            .uponReceiving("a request to reserve two units")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json",
                "Idempotency-Key", "order-501-reserve"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-501")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-501")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveTwoUnits")
    void reserveProductUsingRealClient(MockServer mockServer) {
        InventoryClient client =
            new InventoryClient(mockServer.getUrl());

        ReservationResponse response =
            client.reserve("SKU-501", 2, "order-501-reserve");

        assertNotNull(response);
        assertEquals("RESERVED", response.status());
        assertNotNull(response.reservationId());
        assertFalse(response.reservationId().isBlank());
    }
}
```

Các tên trong ví dụ có ý nghĩa khác nhau:

- `@ExtendWith(PactConsumerTestExt.class)`: đăng ký extension Pact cho vòng đời Jupiter.
- `@Pact(consumer = ..., provider = ...)`: khai báo danh tính cặp ứng dụng giao tiếp. Những tên này nên ổn định giữa consumer test, Pact Broker và provider verification.
- `RequestResponsePact`: mô hình hợp đồng HTTP request/response trong Pact JVM.
- `PactDslWithProvider`: builder mô tả request và response của một interaction.
- `given(...)`: tên **provider state** cần được provider chuẩn bị khi chạy verification; **không** làm Pact mock server tạo tồn kho thật.
- `uponReceiving(...)`: mô tả tương tác để người đọc và provider nhận diện mục đích.
- `@PactTestFor(pactMethod = "reserveTwoUnits")`: chọn phương thức định nghĩa Pact tương ứng với test method.
- `MockServer mockServer`: được extension cấp cho test; `getUrl()` trả URL đang lắng nghe.
- `toPact()`: kết thúc builder, tạo một `RequestResponsePact`.

**Điểm quyết định:** test gọi `InventoryClient.reserve(...)`, tức cùng mã HTTP client mà consumer dùng. Nếu test tự tạo một request bằng cách gọi thư viện HTTP khác, nó có thể xanh ngay cả khi `InventoryClient` production đang gửi sai header hoặc deserialize sai.

### 5.1. Vì sao vừa dùng Pact matcher vừa dùng JUnit assertions?

Pact test kiểm tra **tương tác ở ranh giới HTTP**. Trong ví dụ:

- Mock server chỉ chấp nhận request khớp method, path, headers và body kỳ vọng.
- Response mô phỏng có `201`, JSON với `status=RESERVED` và `reservationId` là chuỗi.
- Extension kiểm tra tương tác đã được thực hiện theo hợp đồng.

JUnit assertions kiểm tra **cách mã consumer sử dụng kết quả**: có deserialize thành `ReservationResponse` không, có lấy đúng status và ID không. Không nên chỉ gọi mock server rồi bỏ qua kết quả trả về, bởi khi đó việc client map sai dữ liệu có thể bị bỏ sót.

### 5.2. Đâu là giá trị chính xác và đâu là giá trị động?

`stringValue("status", "RESERVED")` thể hiện **giá trị cụ thể** có ý nghĩa nghiệp vụ. `stringType("reservationId", "res-501")` dùng một giá trị ví dụ cho mock response nhưng yêu cầu provider trả trường thuộc kiểu string theo matcher, không cố định ID vào `res-501`.

Điều này ngăn hai kiểu lỗi:

- Match quá lỏng: dùng matcher “bất kỳ chuỗi nào” cho `status` có thể chấp nhận `REJECTED` khi consumer cần `RESERVED`.
- Match quá chặt: bắt provider trả `reservationId=res-501` ở mọi lần xác minh, trong khi ID được sinh động theo database.

Với các trường có cú pháp đặc biệt (UUID, ISO timestamp, mã SKU), có thể dùng matcher thích hợp. Tuy nhiên, regex/kiểu dữ liệu không chứng minh mọi cam kết ngữ nghĩa như “thời điểm hết hạn sau thời điểm tạo” hoặc “ID có thể truy xuất được”; cần test bổ sung.

## 6. Vòng đời PactConsumerTestExt trong Jupiter

Hiểu rõ lifecycle giúp tránh nhiều lỗi khi chạy CI:

1. Jupiter chọn test method và khởi tạo test instance theo cấu hình JUnit.
2. Pact extension tìm Pact definition được test tham chiếu thông qua `@PactTestFor`.
3. Extension khởi chạy Pact mock server trên địa chỉ và cổng phù hợp; cổng thường có thể được chọn động.
4. Test nhận `MockServer`, tạo client với `mockServer.getUrl()` và thực hiện lời gọi HTTP.
5. Mock server so sánh request thực tế với expectation của interaction; response được trả từ Pact.
6. Sau test, extension kiểm tra các tương tác mong đợi có được sử dụng, ghi Pact artifact khi hoàn tất thành công và dọn tài nguyên.

Vì vậy:

- Không cần tự start/stop mock server trong `@BeforeEach` và `@AfterEach` cho đường dùng extension thông thường.
- Không truy cập URL mock server trước khi lifecycle đã khởi chạy.
- Không tự chọn một cổng cố định nếu không có yêu cầu đặc biệt; cổng động giảm xung đột giữa các job CI.
- Một test method nên gắn rõ Pact definition cần sử dụng. Với nhiều interaction, tổ chức từng tình huống và cách khởi chạy cho dễ hiểu.
- Không phụ thuộc thứ tự test method của Jupiter để thiết lập trạng thái giữa các tương tác.

Pact mock server là một stub HTTP **được ràng buộc bằng expectation**, không phải database giả và không phải provider thật. Nó không thực thi `given(...)`; provider state chỉ phát huy ở bước provider verification.

## 7. Đường dẫn Pact artifact và cách đọc kết quả

Khi consumer test thành công, Pact JVM ghi contract JSON. Vị trí phụ thuộc cấu hình; trong Gradle snippet ở trên đã chỉ định thư mục `build/pacts`, trong Maven snippet là `target/pacts`.

Một tên file minh họa:

```text
build/
  pacts/
    OrderService-InventoryService.json
```

Tên cụ thể có thể được thư viện chuẩn hóa từ tên consumer/provider; hãy dùng output thực tế của tool thay vì tự dựng tên để publish. Một Pact artifact thông thường chứa:

- `consumer.name` và `provider.name`.
- Danh sách `interactions` với description, provider state, request và response.
- Các matching rules/matcher phù hợp cho các field động.
- Metadata về Pact specification và thư viện sinh contract.

Ví dụ rút gọn về mặt cấu trúc (không phải artifact hoàn chỉnh có tất cả metadata/matching rules):

```json
{
  "consumer": {"name": "OrderService"},
  "provider": {"name": "InventoryService"},
  "interactions": [
    {
      "description": "a request to reserve two units",
      "providerStates": [
        {"name": "SKU-501 has at least two units available"}
      ],
      "request": {
        "method": "POST",
        "path": "/api/reservations",
        "headers": {"Content-Type": "application/json"}
      },
      "response": {
        "status": 201,
        "headers": {"Content-Type": "application/json"}
      }
    }
  ]
}
```

File Pact không phải “ảnh chụp mọi hành vi” của provider. Nó là một danh sách những tương tác mà consumer đã chủ đích mô tả và chạy thử. Trước khi publish, nên đảm bảo không ghi token, cookie, mật khẩu, thông tin cá nhân hay payload chứa dữ liệu nhạy cảm trong headers/body.

### Có cần commit Pact JSON vào Git?

Điều này tùy workflow của nhóm:

- Nếu dùng Pact Broker, thường **publish artifact do CI sinh** kèm phiên bản ứng dụng để provider truy xuất; file sinh trong build có thể không cần commit.
- Một số nhóm kiểm soát artifact qua repository hoặc lưu trong build artifacts nếu không có Broker. Khi đó phải xác định rõ cơ chế versioning, reviewer và nguồn sự thật.
- Tránh commit một Pact JSON đã lỗi thời rồi publish lại mà không chạy test client tương ứng: nó không còn chứng minh hành vi của commit hiện tại.

## 8. Thêm tình huống lỗi nghiệp vụ cho consumer

Một Pact chỉ có `201` không kiểm tra cách consumer xử lý thiếu hàng. Nếu Order Service dựa vào `409/INSUFFICIENT_STOCK`, hãy khai báo interaction khác với provider state thích hợp:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact stockIsInsufficient(PactDslWithProvider builder) {
    return builder
        .given("SKU-501 has zero units available")
        .uponReceiving("a reservation request without available stock")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "Accept", "application/json",
            "Idempotency-Key", "order-501-no-stock"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-501")
            .integerValue("quantity", 2))
        .willRespondWith()
        .status(409)
        .headers(Map.of(
            "Content-Type", "application/problem+json"
        ))
        .body(new PactDslJsonBody()
            .stringValue("code", "INSUFFICIENT_STOCK")
            .stringValue(
                "type",
                "https://api.example.test/problems/insufficient-stock"))
        .toPact();
}
```

Đặt phương thức này trong cùng test class hoặc test class riêng tương ứng với nhánh lỗi. Test consumer của interaction đó phải gọi **adapter thật** và kiểm tra việc chuyển HTTP `409` cùng mã lỗi thành kết quả/exception nội bộ mà Order Service có thể hiểu.

Ví dụ với adapter chưa map lỗi nghiệp vụ, có thể kiểm tra phản hồi HTTP bằng exception mặc định của Spring `RestClient`:

```java
@Test
@PactTestFor(pactMethod = "stockIsInsufficient")
void readsErrorCodeFromProvider(MockServer mockServer)
        throws Exception {

    InventoryClient client = new InventoryClient(mockServer.getUrl());

    var error = assertThrows(
        org.springframework.web.client.RestClientResponseException.class,
        () -> client.reserve("SKU-501", 2, "order-501-no-stock")
    );

    assertEquals(409, error.getStatusCode().value());

    var json = new com.fasterxml.jackson.databind.ObjectMapper()
        .readTree(error.getResponseBodyAsString());

    assertEquals("INSUFFICIENT_STOCK",
        json.path("code").asText());
}
```

Đây là bước trung gian để quan sát raw error; trong ứng dụng thật nên map response lỗi tại `InventoryClient` thành một domain exception hoặc result type ổn định. Khi đã có mapping, test nên assert domain result/exception đó thay vì để mọi lớp nghiệp vụ phụ thuộc vào `RestClientResponseException`.

**Lưu ý về `Accept`:** interaction đang mô tả request có `Accept: application/json` nhưng response lỗi dùng `application/problem+json` theo quy ước API ví dụ. Trong dự án thật cần thống nhất chính sách content negotiation: nếu consumer/endpoint yêu cầu rõ Problem Details, cập nhật adapter gửi `Accept` tương ứng (ví dụ thêm `application/problem+json`) và điều chỉnh Pact interaction đồng bộ. Đừng để mock che khuất một bất đồng thực tế về media type.

## 9. Provider state: tiền điều kiện không được chạy trên mock server

Hai trạng thái:

- `SKU-501 has at least two units available`;
- `SKU-501 has zero units available`;

được khai báo trong Pact bằng `given(...)`. Ở giai đoạn consumer test, chúng là **nhãn tiền điều kiện**; mock server có thể trả response định sẵn mà không đọc database.

Khi provider chạy Pact verification, provider cần triển khai state handler để bảo đảm dữ liệu đầu vào đúng theo tên state. Ví dụ ở dự án provider Spring Boot:

```java
@State("SKU-501 has zero units available")
void sku501HasNoStock() {
    inventoryTestFixture.replaceAvailable("SKU-501", 0);
}
```

`inventoryTestFixture` là tiện ích test do dự án tự xây dựng, không phải API có sẵn của Pact. Việc setup state phải:

- Có thể chạy lại nhiều lần với kết quả như nhau.
- Không phụ thuộc vào order của tests khác.
- Dùng database/tenant/schema test riêng, không chạm production.
- Không tạo race condition giữa các job chạy song song.
- Có dọn dẹp hoặc reset dữ liệu thích hợp sau verification.

Consumer test không nên trực tiếp kết nối database provider chỉ để chuẩn bị state. Điều đó xóa bỏ lợi ích tách biệt giữa hai service và khiến CI consumer phụ thuộc hạ tầng provider.

## 10. Những lỗi thường gặp khi cấu hình JUnit Jupiter

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Test không được phát hiện | Import nhầm JUnit 4 `@Test` hoặc chưa bật Jupiter engine | Dùng `org.junit.jupiter.api.Test` và `useJUnitPlatform()`/Surefire phù hợp |
| `MockServer` không được inject | Thiếu `@ExtendWith(PactConsumerTestExt.class)` hoặc annotation chưa gắn đúng test method | Kiểm tra extension, `@PactTestFor` và imports |
| Pact method không tìm thấy | `pactMethod` khác tên Java method mang `@Pact` | Khớp chính xác tên method |
| Mock server trả lỗi unmatched request | Sai method/path/query/header/body | Đọc khác biệt request thực tế với expectation; sửa code client hoặc Pact đúng nguồn sự thật |
| Client gọi nhầm provider thật | Base URL hardcode hoặc cấu hình test không override | Inject `mockServer.getUrl()` vào HTTP adapter thật |
| Parse JSON thất bại | Body hoặc `Content-Type` không phù hợp với converter của client | Kiểm tra Jackson, record DTO, header và response đã cam kết |
| Pact file không thấy | Test không thực sự chạy, test fail hoặc `pact.rootDir` khác đường dự kiến | Đối chiếu test report, cấu hình thư mục và output file |
| Test flaky trên CI | Cổng cố định, state dùng chung, thời gian/ID động bị so khớp cứng | Dùng port động, test độc lập, matcher phù hợp |
| Provider verification không chạy được state | Tên `given(...)` không trùng handler hoặc fixture sai | Thống nhất state name và setup data ở provider |
| Test xanh nhưng production vẫn hỏng | Mới chạy consumer mock test; provider chưa xác minh | Publish Pact, chạy provider verification, kết nối cổng triển khai |

Đặc biệt, đừng giải quyết mismatch bằng cách thay mọi field thành matcher “bất kỳ chuỗi nào” hoặc “bất kỳ số nào”. Điều đó có thể làm mất chính cam kết mà consumer cần, ví dụ `status=RESERVED` hoặc `code=INSUFFICIENT_STOCK`.

### 10.1. Header và serialization dễ làm test lệch

Một số HTTP client tự thêm header, chuẩn hóa URI hoặc thay đổi cách mã hóa JSON. Khi test:

- Header names trong HTTP không phân biệt chữ hoa/thường, nhưng giá trị header có quy tắc riêng.
- `Content-Type` có thể có tham số như `charset`; chỉ so khớp chính xác những phần API đã cam kết.
- Thứ tự field JSON thường không phải cam kết; DSL body matching theo cấu trúc thường thích hợp hơn so sánh raw JSON string.
- Không đóng băng timestamp, UUID hay trace ID runtime vào expectation nếu consumer không cần giá trị cụ thể.
- Không ghi Bearer token thật vào Pact file; dùng token giả hoặc header matching an toàn và kiểm thử auth thực ở lớp khác.

Nếu mock không chấp nhận request, hãy xem lỗi mismatch như dữ liệu chẩn đoán để xác định **client gửi sai** hay **contract mô tả quá chặt**. Không chỉnh đồng thời cả hai một cách máy móc chỉ để test xanh.

## 11. Consumer test không cần Spring Boot context trong mọi trường hợp

Một cấu hình gọn:

```text
src/
  main/java/.../InventoryClient.java
  test/java/.../InventoryClientPactTest.java
build/
  pacts/
```

Ví dụ có thể chạy như Jupiter unit-style test với adapter được khởi tạo bằng base URL. Điều này nhanh hơn khởi động toàn bộ ứng dụng Order Service.

Khi consumer code phụ thuộc bean Spring nhiều tầng, bạn có thể dùng Spring test context, nhưng cần:

1. Override cấu hình base URL sang Pact mock server **trước** khi client được tạo.
2. Không để bean HTTP client tự động gọi service thật.
3. Tắt hoặc mock những dependency không liên quan như database, Kafka và scheduler nếu test không cần.
4. Tránh cache Spring context mang theo cổng mock server cũ giữa các test class.

Một giải pháp bền vững là inject `RestClient.Builder`/base URL qua cấu hình hoặc constructor, để production sử dụng URL thật và Pact test dùng URL giả mà vẫn đi qua cùng adapter.

## 12. Đưa Pact consumer test vào CI và Broker

Consumer Pact test có thể chạy local mà không cần Pact Broker. Khi nhiều nhóm phát triển độc lập, Broker trở thành nơi trao đổi kỳ vọng và kết quả xác minh theo phiên bản.

Luồng đề xuất:

```mermaid
flowchart TD
    A[Consumer PR / commit] --> B[JUnit Jupiter + Pact mock tests]
    B --> C[Pact JSON artifact]
    C --> D[Publish Pact lên Broker theo version/branch]
    D --> E[Provider CI lấy Pact và verify]
    E --> F[Publish provider verification result]
    F --> G[CI kiểm tra can-i-deploy với môi trường đích]
    G --> H[Triển khai nếu đủ bằng chứng tương thích]
```

Một lệnh minh họa khi CLI Pact Broker đã được cài và credential được cấp từ secret store (đây là ví dụ tài liệu, không phải lệnh đã thực thi trong bài):

```bash
pact-broker publish build/pacts \
  --consumer-app-version "<consumer-commit-sha>" \
  --branch "<consumer-branch>" \
  --broker-base-url "<broker-url>" \
  --broker-token "<secret-token>"
```

Đối với Maven, thay `build/pacts` bằng thư mục artifact thực tế, ví dụ `target/pacts`. Khi dùng pipeline thực tế, token nên được lấy từ biến môi trường/secret của CI; không commit vào mã nguồn hay in nguyên giá trị trong logs.

**Version consumer** nên truy vết được tới commit hoặc build bất biến. **Branch** giúp Broker biết nhánh nào công bố hợp đồng; khi dùng deployment environments, pipeline cần ghi nhận phiên bản đã triển khai để `can-i-deploy` đánh giá đúng phiên bản liên quan. Provider cũng phải publish kết quả verification với **phiên bản provider** tương ứng.

Một Pact đã publish **không đồng nghĩa** provider đã đáp ứng. Chỉ khi provider verification chạy và công bố kết quả, Broker mới có bằng chứng về tổ hợp phiên bản đó. CI cần dùng kết quả tương thích làm cổng phát hành theo chính sách dự án, không chỉ nhìn vào trạng thái consumer tests.

### 12.1. Đừng thay thế provider verification bằng stub test

Consumer test kiểm tra client trước Pact mock server. Provider verification gọi ứng dụng provider thật theo tương tác trong Pact, sử dụng provider state. Spring Cloud Contract ở một workflow khác có thể sinh test provider và stub để consumer dùng. Không nên dùng một stub chạy thành công để tuyên bố rằng provider mới đã tương thích nếu chưa có kết quả test trên provider thực tế.

### 12.2. Điều gì xảy ra khi thay đổi contract?

Giả sử InventoryService đổi response từ:

```json
{"reservationId":"res-501","status":"RESERVED"}
```

thành:

```json
{"id":"res-501","status":"RESERVED"}
```

Nếu consumer vẫn đọc `reservationId`, đó là một thay đổi có thể phá vỡ tích hợp. Pact sẽ lưu expectation cho field cũ và provider verification với phiên bản mới phải phát hiện mismatch. Đội provider cần giữ field cũ trong giai đoạn chuyển tiếp hoặc phối hợp nâng cấp consumer và xác minh tổ hợp phiên bản mới trước khi triển khai.

Ngược lại, nếu provider thêm một trường response không được consumer sử dụng, không nên mặc định mọi Pact interaction đều phải thất bại: matching rule và mức độ strict của consumer cần phản ánh những gì họ thật sự phụ thuộc.

## 13. Những giới hạn cần biết khi xây dựng consumer contract

**Một Pact không phải bản sao toàn bộ OpenAPI.** Pact mô tả những tương tác quan trọng với consumer, thường chỉ là một phần nhỏ số endpoint của provider. OpenAPI/JSON Schema vẫn có vai trò công bố interface và kiểm tra schema diện rộng.

**Một HTTP interaction không chứng minh side effect.** Response `201` và `status=RESERVED` không tự chứng minh database đã trừ đúng 2 đơn vị tồn kho. Provider phải có integration test riêng cho invariant đó.

**Không nên kiểm thử điều khiển thời gian phức tạp bằng một response mẫu.** Cam kết hết hạn, retry, idempotency hoặc concurrency thường cần nhiều lần gọi và trạng thái. Pact có thể xác minh các interaction độc lập, trong khi scenario/stateful tests chứng minh quan hệ giữa các bước.

**Không thể bao phủ mọi consumer bằng một Pact.** Khi InventoryService phục vụ OrderService, ShippingService và BillingService, mỗi consumer có thể có Pact riêng cho những dữ liệu họ cần. Provider verification cần xét những hợp đồng đang được hỗ trợ, không chỉ contract của một nhóm.

**Pact mock không mô phỏng mọi hành vi HTTP hạ tầng.** Proxy, TLS, rate limit, connection pool, tracing hoặc OAuth thực có thể cần kiểm thử tại những lớp khác. Chỉ thêm expectation khi hành vi đó thuộc cam kết giữa hai service.

## 14. Bài thực hành gợi ý

Từ ví dụ `POST /api/reservations`, có thể tự mở rộng bài test theo các bước:

1. Tạo một `InventoryClient` nhận base URL từ constructor hoặc cấu hình.
2. Bật dependency Pact JVM JUnit 5 và JUnit Platform.
3. Viết `@Pact` cho tình huống giữ 2 đơn vị khi còn hàng, với response `201/RESERVED`.
4. Viết Jupiter test nhận `MockServer`, chạy chính adapter và assert result.
5. Kiểm tra Pact JSON được sinh trong thư mục artifact đã cấu hình.
6. Thêm interaction hết hàng `409/INSUFFICIENT_STOCK` và test nhánh xử lý lỗi của adapter.
7. Cố tình sửa path client thành `/api/reservation` (thiếu `s`) để quan sát mismatch request.
8. Cố tình đổi field response trong Pact từ `reservationId` sang `id` để kiểm tra khả năng client phát hiện dữ liệu không còn tương thích.
9. Khôi phục contract đúng, chạy lại các test và chuẩn bị publish versioned Pact trong CI.
10. Khi provider sẵn sàng, triển khai state handlers tương ứng, chạy verification và ghi nhận kết quả.

Các bước trên mô tả bài tập; chúng không yêu cầu consumer test kết nối InventoryService thật. Bài thực hành hoàn tất khi mock test chứng minh client gửi và đọc đúng theo Pact, Pact artifact được sinh ra và có kế hoạch xác minh trên provider.

## 15. Checklist cấu hình Pact JVM consumer với Jupiter

- [ ] Dự án dùng JUnit Jupiter và build tool bật JUnit Platform.
- [ ] Đã thêm đúng dependency `au.com.dius.pact.consumer:junit5` với phiên bản tương thích JDK/Spring.
- [ ] Test import `org.junit.jupiter.api.Test` và đăng ký `PactConsumerTestExt`.
- [ ] Tên consumer/provider nhất quán giữa `@Pact`, artifact, Broker và provider.
- [ ] `@PactTestFor` tham chiếu đúng method khai báo interaction.
- [ ] Test nhận `MockServer` qua extension, dùng URL động từ `getUrl()`.
- [ ] HTTP adapter thật của consumer được gọi, không dùng một request giả khác production.
- [ ] Method, path, headers, body, status và những field response quan trọng được mô tả.
- [ ] Matcher chỉ dùng cho giá trị động; mã trạng thái nghiệp vụ và mã lỗi cần thiết được so khớp đủ chặt.
- [ ] Có tương tác cho đường lỗi mà consumer thực sự phải xử lý.
- [ ] `given(...)` mô tả provider state rõ ràng để nhóm provider có thể chuẩn bị fixture.
- [ ] Test không cần chạy provider thật, database thật hoặc truy cập service bên ngoài.
- [ ] Pact artifact được ghi vào thư mục xác định và không chứa secret/PII.
- [ ] CI publish Pact với consumer version/branch chính xác nếu dùng Broker.
- [ ] Provider chạy verification riêng trên ứng dụng thật và xuất bản kết quả theo version.
- [ ] Chính sách trước deploy dựa vào bằng chứng tương thích, không chỉ test mock phía consumer.

**Tóm lại:** cấu hình Pact JVM với JUnit Jupiter không chỉ là thêm dependency và `@ExtendWith`. Cốt lõi là dùng Pact DSL mô tả đúng kỳ vọng consumer, chạy **chính HTTP adapter thật** qua Pact mock server và lưu contract có thể truy vết tới phiên bản ứng dụng. Khi kết nối với provider verification, Pact Broker và các cổng CI/CD, nhóm phát hiện sớm những thay đổi phá vỡ tích hợp mà không cần buộc consumer và provider triển khai cùng lúc.
