# Kiểm tra lỗi chuyển đổi kiểu, mất trường và sai giá trị mặc định

Trong kiểm thử tích hợp, một API có thể nhận JSON thành công nhưng lưu dữ liệu sai vì một chuỗi được tự động ép thành số; một message có thể được consumer xử lý nhưng mất một trường quan trọng; hoặc service có thể gán giá trị mặc định khác với quy định nghiệp vụ. Những lỗi này thường không xuất hiện khi chỉ gọi phương thức Java với các object đã được dựng đúng kiểu trong unit test. Chúng phát sinh ở **ranh giới chuyển đổi dữ liệu**: HTTP → DTO → service → database, hoặc producer → serializer → broker → deserializer → consumer.

Bài học thuộc chương **Thiết kế tình huống** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Trong phạm vi kiểm thử tích hợp giữa API, service, database, messaging và các phụ thuộc bên ngoài, ta sẽ xây dựng ma trận tình huống, viết ví dụ JUnit/Spring TestContext với PostgreSQL Testcontainers, dùng fixture có kiểm soát và xác minh transaction, dữ liệu được cô lập và kết quả ổn định trong CI.

**Mục tiêu học tập:** phân biệt lỗi kiểu dữ liệu, lỗi thiếu trường và lỗi mặc định; xác định chính sách xử lý ở từng ranh giới; tạo test làm lỗi xuất hiện một cách có thể tái lập; chứng minh request/message lỗi không tạo tác dụng phụ và dữ liệu hợp lệ vẫn được giữ nguyên.

## 1. Ba nhóm lỗi và những biến thể thường bị bỏ sót

### 1.1. Lỗi chuyển đổi kiểu (*type conversion / coercion*)

Lỗi xảy ra khi dữ liệu ở một ranh giới có kiểu hoặc cách biểu diễn khác kiểu được kỳ vọng:

- JSON gửi `"quantity": "2"` (chuỗi) trong khi contract yêu cầu số nguyên.
- `"quantity": 2.7` bị cắt còn `2` hoặc gây lỗi tùy cấu hình deserializer.
- `"active": "false"` được hiểu nhầm là boolean hoặc trở thành giá trị mặc định.
- `"amount": 0.1` được biểu diễn bằng số thực nhị phân và làm sai phép tính tiền.
- ID lớn bị mất độ chính xác khi đi qua client JavaScript dùng `Number`.
- Chuỗi thời gian thiếu offset được chuyển sang timestamp sai múi giờ.
- Giá trị enum viết sai chính tả hoặc khác chữ hoa/chữ thường bị ép về một trạng thái mặc định.

Một số framework hỗ trợ ép kiểu tiện dụng để tương thích với dữ liệu cũ. **Không phải mọi sự ép kiểu đều là lỗi**: điều đáng kiểm tra là việc ép kiểu ấy có nằm trong hợp đồng dữ liệu và có giữ nguyên ý nghĩa nghiệp vụ hay không.

### 1.2. Trường bị thiếu (*missing field*)

Các trường hợp sau **không tương đương**:

| Input | Ý nghĩa ở JSON | Hành vi cần quyết định |
|---|---|---|
| Không có khóa `quantity` | Trường **vắng mặt** | Từ chối nếu bắt buộc; chỉ default nếu contract cho phép |
| `"quantity": null` | Trường có mặt, giá trị **null** | Có thể từ chối hoặc cho phép; không tự đồng nhất với vắng mặt nếu đặc tả phân biệt |
| `"quantity": 0` | Có giá trị số nguyên 0 | Kiểm tra rule nghiệp vụ, ví dụ số lượng phải dương |
| `"quantity": ""` | Có chuỗi rỗng | Kiểm tra kiểu trước, rồi quy tắc giá trị |
| `"quantity": " "` | Có chuỗi chứa khoảng trắng | Không mặc nhiên coi là thiếu; phải có chính sách normalize |
| `"quantity": []` | Có mảng | Sai kiểu nếu contract yêu cầu scalar |

Trong Java, field khai báo bằng kiểu nguyên thủy `int` mặc định bằng `0` khi object được tạo. Vì vậy việc thiếu `quantity` có thể vô tình trở thành `0` và mất dấu vết lỗi đầu vào. Khi cần phân biệt “chưa cung cấp” với “cung cấp 0”, dùng `Integer` và validation ở biên là lựa chọn dễ hiểu hơn.

### 1.3. Sai giá trị mặc định (*incorrect default*)

“Có default” không đồng nghĩa “có default đúng”. Lỗi có thể xảy ra khi:

1. API áp dụng default dù client đã gửi giá trị hợp lệ.
2. Service chọn một default cũ sau khi business rule thay đổi.
3. Database có `DEFAULT` nhưng ORM lại chèn `NULL`, nên default của DB không chạy.
4. Consumer phiên bản mới coi trường cũ còn thiếu là một giá trị không còn tương thích.
5. Một giá trị nhạy cảm như `currency`, `tenantId` hoặc `paymentStatus` bị mặc định âm thầm, dẫn tới gán sai tiền hoặc dữ liệu.

**Quy tắc an toàn:** trường bắt buộc để xác định đối tượng, quyền truy cập hoặc giá trị tiền thường nên được kiểm tra tường minh. Chỉ dùng default cho trường được contract định nghĩa là tùy chọn và có giá trị mặc định rõ ràng.

## 2. Theo dõi dữ liệu trên toàn đường tích hợp

Giả sử hệ thống nhận lệnh tạo đơn hàng. Request có customer ID, số lượng, kênh đặt hàng và đơn vị tiền; service lưu order vào PostgreSQL rồi phát sự kiện `OrderCreated` để consumer kho dự trữ hàng.

```mermaid
flowchart LR
    A["HTTP JSON request"] --> B["JSON deserializer + validation"]
    B --> C["CreateOrderRequest DTO"]
    C --> D["Order service + business rules"]
    D --> E[("PostgreSQL schema")]
    D --> F["Outbox / event serializer"]
    F --> G[("Message broker")]
    G --> H["Event deserializer + consumer"]
    H --> I[("Inventory database")]
```

Mỗi mũi tên là một nơi kiểu dữ liệu, tính bắt buộc hoặc default có thể thay đổi. Thiết kế test cần xác định **điểm phát sinh lỗi**, **phản hồi mong đợi** và **trạng thái cuối** của những thành phần đã bị tác động.

| Ranh giới | Thứ cần xác minh | Nếu dữ liệu không hợp lệ |
|---|---|---|
| HTTP → DTO | JSON syntax, kiểu, missing/null, validation | Trả 4xx theo API contract, thông báo không lộ dữ liệu nhạy cảm |
| DTO → service | Invariant nghiệp vụ, enum, default đã được phê duyệt | Không gọi bước ghi/side effect khi chưa hợp lệ |
| Service → PostgreSQL | Kiểu SQL, constraint, nullability, default, commit | Rollback phù hợp; không để lại state dở dang |
| Service → event | Tập trường bắt buộc, enum, version và serializer | Không phát event sai contract |
| Broker → consumer | Schema, thiếu trường, event cũ, giá trị ngoài miền | Xử lý theo chính sách retry/quarantine/DLQ, không ghi state sai |
| External HTTP → service | Response JSON thiếu field, sai kiểu, sai đơn vị | Từ chối hoặc xử lý trạng thái lỗi, không đoán kết quả thanh toán |

Nếu test chỉ khẳng định HTTP status là `400` mà không kiểm database và side effect, nó chưa chứng minh được lỗi đầu vào đã được chặn đủ sớm. Nếu consumer log lỗi nhưng vẫn acknowledge không có cơ chế ghi nhận, hệ thống có thể mất một message quan trọng mà test không phát hiện.

## 3. Định nghĩa hợp đồng trước khi viết test

Một ví dụ contract minh họa cho `POST /api/orders`:

```json
{
  "customerId": "customer-001",
  "quantity": 2,
  "channel": "WEB",
  "currency": "VND"
}
```

Hợp đồng của ví dụ này:

| Trường | Kiểu | Bắt buộc? | Chính sách |
|---|---|---|---|
| `customerId` | Chuỗi không rỗng | Có | Thiếu, `null` hoặc toàn khoảng trắng → từ chối |
| `quantity` | Số nguyên dương trong miền ứng dụng | Có | Thiếu, `null`, `0`, âm, phân số, số vượt miền → từ chối |
| `channel` | Enum `WEB` hoặc `MOBILE` | Không | Vắng mặt hoặc `null` → default `WEB` trong **hợp đồng ví dụ**; giá trị khác → từ chối |
| `currency` | Enum được hệ thống hỗ trợ | Có | Không đoán mặc định; thiếu hoặc ngoài miền → từ chối |

Default `WEB` chỉ là **quy tắc giả định cho bài tập**. Ở một hệ thống khác, đặc tả có thể cho phép default khi vắng mặt nhưng từ chối `null`. Khi đó không thể chỉ map cả hai về cùng `null` trong DTO rồi quyết định; cần giữ thông tin trường có xuất hiện trong JSON hay không.

Ví dụ DTO Java dùng kiểu nullable và Jakarta Validation:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

enum Channel { WEB, MOBILE }
enum Currency { VND, USD }

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotNull @Positive Integer quantity,
    Channel channel,
    @NotNull Currency currency
) {}
```

Để những annotation này được áp dụng ở HTTP boundary, controller phải nhận request với `@Valid @RequestBody` và ứng dụng có Bean Validation provider phù hợp (trong Spring Boot thường là validation starter). Ví dụ:

```java
@PostMapping("/api/orders")
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest input) {
    OrderResponse result = orderService.create(input);
    return ResponseEntity.status(HttpStatus.CREATED).body(result);
}
```

Trong service, chỉ default trường được contract cho phép:

```java
Channel effectiveChannel =
        input.channel() == null ? Channel.WEB : input.channel();

// Không tự gán currency = VND nếu currency bị thiếu.
```

Chọn nơi default có một chủ sở hữu rõ ràng. Nếu service là chủ hợp đồng nghiệp vụ, test nên xác minh default được áp dụng trước khi lưu DB/phát event. Nếu database là chủ default cho một cột thuần kỹ thuật, test phải xác minh ORM thực sự cho phép database áp dụng default.

### 3.1. Chuyển đổi kiểu phải có chính sách minh bạch

Jackson có các tùy chọn điều khiển coercion, và hành vi mặc định có thể khác theo phiên bản, kiểu đích hoặc cấu hình. Ví dụ, `"quantity": "2"` **có thể** được chuyển thành số nguyên trong một số cấu hình. Vì vậy một test mong đợi HTTP `400` chỉ đúng khi hợp đồng quy định “không cho phép chuỗi thay số” **và** deserializer được cấu hình thực thi điều đó.

Với Spring Boot sử dụng Jackson 2, có thể thiết lập chính sách chống ép kiểu scalar như sau (ví dụ cấu hình, cần đối chiếu phiên bản framework thực tế):

```java
import com.fasterxml.jackson.databind.MapperFeature;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StrictJsonConfiguration {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer rejectScalarCoercion() {
        return builder -> builder.featuresToDisable(
                MapperFeature.ALLOW_COERCION_OF_SCALARS);
    }
}
```

Cấu hình toàn cục có thể ảnh hưởng client cũ và các endpoint khác; chỉ bật sau khi đã xác định contract và kiểm tra tương thích. Một số kiểu coercion đặc biệt cần cấu hình chi tiết hơn bằng API coercion của Jackson. Test là công cụ bảo vệ chính sách đã chọn, không phải cách mặc định khẳng định mọi phiên bản Jackson hoạt động giống nhau.

### 3.2. Vắng mặt và `null` khác nhau khi cập nhật từng phần

Với `PATCH`, “trường không có” thường có nghĩa **giữ nguyên**, còn `null` có thể mang ý nghĩa **xóa giá trị** theo contract (chẳng hạn JSON Merge Patch), hoặc bị từ chối. Nếu map thẳng cả hai thành một Java DTO nullable, bạn có thể mất thông tin này.

```json
{}
```

```json
{"deliveryNote": null}
```

Hai payload trên có thể yêu cầu hành vi khác. Khi thiết kế PATCH, sử dụng mô hình lưu dấu **present / absent / explicit null** (ví dụ `JsonNode`, wrapper ba trạng thái hoặc thư viện hỗ trợ JSON Patch) và viết test cho từng trường hợp. Không áp dụng ngầm semantics của PATCH cho POST/PUT nếu hợp đồng không quy định.

## 4. Xây dựng ma trận kiểm thử theo lớp tương đương

Để bao phủ lỗi mà vẫn giữ suite gọn, nhóm các dữ liệu đầu vào theo **lớp tương đương** (*equivalence partitions*) và chọn điểm biên có rủi ro:

1. **Sự hiện diện:** có trường, thiếu trường, `null`.
2. **Kiểu JSON:** integer, decimal, string, boolean, array, object.
3. **Miền giá trị:** hợp lệ, 0, âm, quá lớn, enum không biết, ký tự đặc biệt.
4. **Default:** vắng mặt, `null`, giá trị được cung cấp tường minh, giá trị mặc định cũ.
5. **Phiên bản hợp đồng:** message cũ chưa có trường mới, message có field lạ, version không hỗ trợ.
6. **Trạng thái phụ thuộc:** DB constraint, external API không nhất quán, consumer retry/duplicate.

Một ma trận cụ thể cho endpoint tạo đơn:

| ID | Thay đổi đầu vào | Kết quả hợp đồng | Kiểm tra state/side effect |
|---|---|---|---|
| A01 | Dữ liệu đầy đủ, đúng kiểu | `201`, order tạo thành công | Lưu đúng quantity, channel, currency |
| A02 | Thiếu `customerId` | `400` | Không có order/event mới |
| A03 | `customerId: null` hoặc chuỗi trắng | `400` | Không có order/event mới |
| A04 | Thiếu `quantity` | `400` | Không tạo bản ghi |
| A05 | `quantity: null` | `400` | Không tạo bản ghi |
| A06 | `quantity: "2"` | `400` theo chính sách strict của ví dụ | Không tạo bản ghi |
| A07 | `quantity: 2.5` | `400`, không âm thầm làm tròn/cắt | Không tạo bản ghi |
| A08 | `quantity: 0` hoặc âm | `400` | Không tạo bản ghi |
| A09 | `quantity` vượt phạm vi `Integer` | `400`; không overflow | Không tạo bản ghi |
| A10 | Thiếu `channel` | `201` | Channel lưu `WEB` |
| A11 | `channel: null` | `201` theo chính sách đã chọn | Channel lưu `WEB` |
| A12 | `channel: "MOBILE"` | `201` | Giữ `MOBILE`, không ghi đè `WEB` |
| A13 | `channel: "UNKNOWN"` | `400` | Không âm thầm chọn channel mặc định |
| A14 | Thiếu `currency` | `400` | Không tự suy ra `VND` |
| A15 | `currency: "EUR"` không được hỗ trợ | `400` | Không tạo bản ghi |
| A16 | JSON sai cú pháp hoặc `quantity` là array | `400` | Không chạy quy trình nghiệp vụ |

Mã `400` ở đây là contract minh họa. API có thể chọn `422` cho lỗi ngữ nghĩa đã parse thành công, nhưng cần nhất quán và kiểm thử theo quy ước đã công bố. Với một request lỗi, ngoài response còn cần kiểm tra **không có side effect** như ghi DB, gửi message hoặc gọi payment.

### 4.1. Không cần nhân mọi trường thành toàn bộ tổ hợp

Nếu có 15 trường và mỗi trường có 6 biến thể, kiểm thử mọi tổ hợp trở nên rất lớn. Hãy dành test riêng cho các invariant quan trọng và ghép cặp tình huống tương tác có rủi ro. Ví dụ:

- `quantity` sai kiểu kết hợp `channel` không có: ưu tiên từ chối request, không được tạo đơn chỉ vì đã áp default cho channel.
- `currency` bị thiếu khi payment adapter hoạt động: không được đoán giá trị để gửi giao dịch.
- Event cũ thiếu field **tùy chọn** nhưng consumer mới có fallback đã được phê duyệt: nên thành công.
- Event mới thiếu trường **định danh** và có retry: phải phát hiện là lỗi dữ liệu không thể sửa bằng retry.

Điều quan trọng là chứng minh **hành vi quan sát được**, thay vì chỉ tăng số lượng JSON fixture.

## 5. Integration test cho API, service và PostgreSQL bằng JUnit

Ví dụ này giả định có ứng dụng Spring Boot với `POST /api/orders` trả mã `201` và JSON `{"id":"..."}`, entity `OrderEntity` có `UUID id` và `Channel channel`, `OrderRepository` là Spring Data repository. App sử dụng migration tạo schema PostgreSQL. Ví dụ chỉ mang tính mẫu; cần ghép với domain, authentication và cấu hình project thực tế.

Một tập dependency Gradle thường dùng với Spring Boot 3.x:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    // App cần PostgreSQL JDBC driver trên test runtime classpath.
    // App cần Bean Validation provider để @Valid thực thi.
}
```

Bài test khởi động Spring TestContext, sử dụng `MockMvc` để chạy qua controller/serializer/validation/service thật và PostgreSQL trong container:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderInputContractIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_contract_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @BeforeEach
    void clean() {
        // Chỉ dùng cách này khi schema đơn giản và lớp test cô lập.
        // Bảng có khóa ngoại cần cleanup theo phụ thuộc.
        orders.deleteAll();
    }

    @Test
    void missingRequiredQuantity_isRejectedWithoutPersisting() throws Exception {
        String json = """
            {"customerId":"it-missing","currency":"VND"}
            """;

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isBadRequest());

        assertThat(orders.count()).isZero();
    }

    @Test
    void wrongQuantityType_isRejectedUnderStrictJsonPolicy() throws Exception {
        // Test này yêu cầu cấu hình Jackson strict như mục 3.1.
        String json = """
            {"customerId":"it-wrong-type","quantity":"2","currency":"VND"}
            """;

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isBadRequest());

        assertThat(orders.count()).isZero();
    }

    @Test
    void missingOptionalChannel_usesDocumentedDefault() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String json = """
            {"customerId":"%s","quantity":2,"currency":"VND"}
            """.formatted(customerId);

        var result = mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").isNotEmpty())
            .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        OrderEntity saved =
                orders.findById(UUID.fromString(id)).orElseThrow();

        assertThat(saved.getChannel()).isEqualTo(Channel.WEB);
        assertThat(saved.getQuantity()).isEqualTo(2);
    }

    @Test
    void explicitlyChosenChannel_isNotOverwrittenByDefault() throws Exception {
        String json = """
            {"customerId":"it-mobile","quantity":1,
             "channel":"MOBILE","currency":"VND"}
            """;

        var result = mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isCreated())
            .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        OrderEntity saved =
                orders.findById(UUID.fromString(id)).orElseThrow();

        assertThat(saved.getChannel()).isEqualTo(Channel.MOBILE);
    }
}
```

**Những điều bài test thực sự kiểm tra:**

- Request đi qua JSON deserialization, validation, controller, service và repository thật, phù hợp với mục tiêu integration test.
- PostgreSQL Testcontainers giúp phát hiện sai khác kiểu dữ liệu SQL, constraint và migration mà H2 có thể không mô phỏng đúng.
- Với request lỗi, test xác minh trạng thái database không thay đổi trong phạm vi fixture đã cô lập.
- Với request đúng, test đọc bản ghi đã lưu để xác nhận default và giá trị tường minh được giữ nguyên.

**Giới hạn:** `MockMvc` không mở cổng TCP của ứng dụng, nên chưa kiểm tra TLS, reverse proxy hoặc behavior của HTTP server ở mức network. Các lớp trên cũng chưa chứng minh broker không nhận event; nếu service có publish thật, cần thêm probe/assertion hoặc kiểm tra outbox của transaction tương ứng.

Với dự án có security, test phải gửi credentials theo thiết kế; không vô hiệu hóa security chỉ để test qua được. Nếu Spring Boot/Jackson được nâng phiên bản, phải kiểm tra lại cấu hình strict và các kỳ vọng coercion.

### 5.1. Tách test của parser và test nghiệp vụ

Với trường thiếu hoặc sai kiểu, có thể chia trách nhiệm:

- **Controller/HTTP contract test:** xác minh request bị từ chối sớm, trả mã lỗi và response body đúng.
- **Service/DB integration test:** xác minh default và invariant được áp dụng trước commit, record lưu đúng.
- **Messaging integration test:** xác minh serializer/consumer xử lý message đúng version và loại lỗi không phục hồi.
- **End-to-end test quan trọng:** chứng minh một tuyến nghiệp vụ xuyên các thành phần không bị sai giá trị sau nhiều chuyển đổi.

Không cần khởi động broker trong mọi test kiểm tra JSON `quantity`. Nếu rủi ro là mất trường khi producer phát event, test ở ranh giới message có ý nghĩa hơn hàng chục test controller.

## 6. Mặc định ở PostgreSQL và bẫy của ORM

Default của database thường dùng cho metadata thuần kỹ thuật như số lần thử lại. Ví dụ migration:

```sql
CREATE TABLE event_checkpoint (
    event_id UUID PRIMARY KEY,
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NULL
);
```

Hai lệnh INSERT dưới đây **không giống nhau**:

```sql
-- Bỏ qua cột retry_count: PostgreSQL dùng DEFAULT 0.
INSERT INTO event_checkpoint (event_id)
VALUES ('00000000-0000-0000-0000-000000000001');

-- Gửi NULL tường minh: vi phạm NOT NULL.
INSERT INTO event_checkpoint (event_id, retry_count)
VALUES ('00000000-0000-0000-0000-000000000002', NULL);
```

Một ORM có thể phát SQL với mọi cột bao gồm `retry_count = NULL`, khiến default không hoạt động. Cần kiểm SQL thật hoặc đọc dữ liệu sau insert trên PostgreSQL để biết liệu default tại DB có được dùng. Default ở Java, ở ORM mapping và ở DB nên có chủ sở hữu/ý nghĩa nhất quán.

Có thể viết một test `JdbcTemplate` trong Spring TestContext dùng cùng PostgreSQL Testcontainers để kiểm DDL sau migration:

```java
@Test
void omittedRetryCount_getsDatabaseDefault() {
    UUID eventId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO event_checkpoint (event_id) VALUES (?)",
        eventId
    );

    Integer actual = jdbc.queryForObject(
        "SELECT retry_count FROM event_checkpoint WHERE event_id = ?",
        Integer.class,
        eventId
    );

    assertThat(actual).isZero();
}
```

Test này giả định bean `jdbc` là `JdbcTemplate` đã inject và migration có bảng tương ứng. Thêm test cho đường ghi qua ORM nếu code production dùng ORM; test SQL thuần không chứng minh ORM có bỏ qua cột hay không.

### 6.1. Constraint và transaction là hàng phòng vệ cuối

Validation ở HTTP giúp báo lỗi sớm, nhưng database vẫn phải bảo vệ các invariant quan trọng vì dữ liệu còn có thể đến từ batch job, consumer hoặc migration. Ví dụ:

```sql
ALTER TABLE orders
    ADD CONSTRAINT quantity_positive CHECK (quantity > 0);
```

Nếu một operation ghi order rồi ghi order_item mà bước thứ hai vi phạm constraint, service phải định nghĩa phạm vi transaction và test không được để lại order “mồ côi” khi yêu cầu nghiệp vụ là atomic.

**Không lạm dụng `@Transactional` trên test** để chứng minh transaction thực tế đã commit. Test rollback tự động có thể che lỗi xuất hiện tại commit; với HTTP chạy qua server ở thread khác hoặc consumer async, transaction của test cũng không bao trùm side effect đó. Khi cần chứng minh atomicity, hãy để transaction ứng dụng thực sự commit/rollback rồi đọc dữ liệu ở transaction khác và kiểm tra không có state dở dang.

## 7. Mất trường và default khi producer/consumer trao đổi sự kiện

Giả sử producer phát sự kiện:

```json
{
  "schemaVersion": 2,
  "eventId": "4ebd8f80-4db7-4f77-a059-8c1cd4f51bc7",
  "orderId": "9c4e6bf1-99da-4e0d-8ba0-8f1cde82cc5f",
  "quantity": 2,
  "channel": "WEB"
}
```

Consumer dùng `orderId` làm idempotency key nghiệp vụ và `quantity` để dự trữ hàng. Nếu `orderId` bị thiếu, không thể an toàn áp dụng một mã đơn mặc định. Ngược lại, nếu trong event phiên bản 1 trường `channel` chưa tồn tại và contract có quy tắc tương thích “không có channel nghĩa là WEB”, consumer phiên bản 2 có thể áp fallback đó một cách có chủ đích.

| Event thử nghiệm | Mong đợi |
|---|---|
| Đủ trường, đúng schema version | Được xử lý, tạo đúng reservation |
| Thiếu `orderId` | Không ghi reservation; đưa vào kênh xử lý sự kiện không hợp lệ theo chính sách |
| `quantity: "2"` nhưng schema yêu cầu integer | Không ép kiểu im lặng; có lỗi deserialize/validation có thể quan sát |
| `quantity: 0` | Từ chối do business invariant; không dự trữ 0 hoặc giá trị âm |
| Thiếu `channel` ở event v1 | Chỉ fallback `WEB` nếu quy tắc tương thích v1 → v2 được công bố |
| `channel: "UNKNOWN"` | Không tự gán `WEB` nếu sẽ làm sai nghiệp vụ |
| Thiếu `schemaVersion` | Từ chối hoặc xử lý theo quy ước tương thích được định nghĩa rõ |
| Cùng `eventId` nhận hai lần | Không sinh hai side effect; kiểm idempotency |
| Field mới mà consumer cũ chưa biết | Kết quả theo compatibility policy, có test contract chống gãy version |

Đối với message sai cấu trúc không thể tự sửa bằng retry, **không nên retry vô hạn**. Tùy kiến trúc, consumer có thể gửi tới dead-letter queue (DLQ), quarantine topic hoặc hệ thống quản lý lỗi với nguyên nhân, event ID và schema version. Trường hợp lỗi tạm thời như database unavailable lại thường cần retry theo chính sách. Test phải phân biệt hai loại lỗi này.

### 7.1. Chờ điều kiện cuối, không ngủ cứng

Khi kiểm thử messaging qua broker thực bằng Testcontainers, producer và consumer xử lý không đồng bộ. Có thể dùng Awaitility để đợi kết quả:

```java
// Ví dụ ý tưởng: event fixture có eventId riêng cho test.
publishMalformedEvent(eventId, payloadMissingOrderId);

await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        assertThat(deadLetterProbe.contains(eventId)).isTrue();
        assertThat(reservationRepository.findByEventId(eventId))
                .isEmpty();
    });
```

Ở đây `publishMalformedEvent` và `deadLetterProbe` là **test helper giả định** cần được hiện thực theo broker/consumer của hệ thống; đoạn code minh họa cách viết assertion, không phải chương trình chạy độc lập. Timeout cần đo và hiệu chỉnh cho CI. Điều quan trọng là xác minh cả **sự kiện được ghi nhận lỗi** và **không có thay đổi dữ liệu sai**, chứ không chỉ thấy exception trong log.

Nếu event được lưu vào outbox trong cùng transaction tạo đơn, thêm bài test chứng minh payload outbox có đầy đủ trường bắt buộc sau commit. Producer và consumer nên được kiểm theo contract/version chung; unit test serializer riêng vẫn hữu ích nhưng không thay thế kiểm broker tương tác thật.

## 8. Phản hồi sai kiểu từ dịch vụ ngoài cũng là lỗi đầu vào

Một dependency HTTP có thể trả status `200` nhưng body sai:

```json
{
  "paymentId": "pay-1001",
  "amount": "125000",
  "currency": null,
  "approved": "true"
}
```

Nếu contract yêu cầu `amount` là số nguyên đơn vị nhỏ nhất, `currency` là mã tiền tệ bắt buộc và `approved` là boolean, thì response này không hợp lệ dù HTTP status thành công. Đặc biệt, **không tự thay `currency: null` bằng `VND`** nếu hệ thống có khả năng xử lý nhiều loại tiền.

Thiết kế integration test với HTTP stub (WireMock hoặc MockWebServer) nên kiểm:

1. Ứng dụng gọi đúng URL, method, header và request body theo contract.
2. Stub trả body thiếu `currency`, `approved` sai kiểu hoặc `amount` vượt giới hạn.
3. HTTP client/deserializer/service phát hiện lỗi dữ liệu như đã quy định.
4. Order không bị đánh dấu `PAID`, không phát sự kiện xác nhận thanh toán sai.
5. Có log/metric để xử lý lỗi hợp đồng và chính sách retry phù hợp (payload sai schema thường không tự sửa bằng retry lặp cùng response).

Một test chỉ mock `PaymentClient.pay()` để ném exception bỏ qua việc parse HTTP response, do đó không chứng minh được lỗi chuyển đổi kiểu ở ranh giới mạng. Stub chạy qua HTTP thật trong test process hoặc container có giá trị hơn ở trường hợp này. Kèm thêm contract test hoặc sandbox test theo lịch để phát hiện stub bị lệch so với nhà cung cấp.

### 8.1. Không dùng số thực nhị phân cho tiền khi cần chính xác

Để biểu diễn tiền, cân nhắc lưu số nguyên ở đơn vị nhỏ nhất hoặc `BigDecimal` có scale/rounding policy rõ ràng; tránh coi `double` là lựa chọn an toàn cho phép tính tiền chính xác. Khi kiểm schema:

- `amount: 125000` dưới dạng JSON number và `amount: "125000"` dưới dạng string có tương thích hay không?
- Số âm hoặc quá lớn có được chặn trước khi gọi cổng thanh toán không?
- Currency và đơn vị của amount có được thỏa thuận đồng nhất ở cả API, DB, event và provider không?
- ID chứa nhiều chữ số có bị client JavaScript làm tròn nếu truyền dưới dạng JSON number không?

Những sai khác này thường vượt qua unit test nếu fixture chỉ dùng giá trị nhỏ và đúng kiểu.

## 9. Thiết kế fixture, isolation và kiểm tác dụng phụ

Một bài test phản ví dụ hiệu quả cần fixture tối thiểu, trạng thái bắt đầu rõ ràng và một assertion có thể phân biệt hành vi đúng/sai.

```text
Given
  database của test không có order mang correlationId = X
  kênh message đang được theo dõi theo correlationId = X

When
  POST /api/orders với quantity là chuỗi "2"
  (hợp đồng yêu cầu integer và bật strict coercion)

Then
  HTTP 400
  không có order mang correlationId = X
  không có OrderCreated hợp lệ mang correlationId = X
  không gọi payment gateway cho request X
```

**Điểm cần thận trọng:** “không có event” là một assertion về sự vắng mặt trong hệ thống bất đồng bộ; một lần đọc ngay lập tức không chứng minh sự kiện sẽ không xuất hiện sau đó. Cần định nghĩa một khoảng quan sát hữu hạn, đồng bộ hóa consumer/probe phù hợp và gắn correlation ID để tránh nhầm với event từ bài test khác. Không dùng cách này cho mọi test parsing đơn giản nếu nó khiến suite chậm vô ích; đặt kiểm chứng side effect tại những tuyến quan trọng.

### 9.1. Cô lập dữ liệu tránh test xanh hoặc đỏ ngẫu nhiên

| Rủi ro | Kỹ thuật bảo vệ |
|---|---|
| Trùng key giữa các test | Sinh `UUID`/correlation ID riêng, không dùng `id=1` cố định |
| Dữ liệu còn lại từ lần trước | Cleanup có thứ tự hoặc schema/database riêng; seed fixture tối thiểu |
| Consumer nhận message cũ | Topic/consumer group riêng phù hợp, lọc event ID, quản lý offset |
| Test rollback không dọn được HTTP/broker | Cleanup side effect riêng, test ứng dụng commit/rollback đúng |
| Thời gian xử lý khác nhau trên CI | Chờ điều kiện với timeout hữu hạn, log trạng thái cuối |
| Time zone hoặc locale khác nhau | Cố định clock/time zone/locale cần thiết theo contract |
| Phiên bản database khác production | Pin image tương thích, chạy migration thật trong Testcontainers |
| Test chạy song song va chạm resource | Resource scope rõ ràng; chia schema/topic hoặc giới hạn parallelism |

Không nên assert `orders.count() == 0` trong môi trường dùng chung. Ví dụ ở mục 5 chỉ hợp lệ khi database/lớp test được cô lập và dọn sạch. Trong suite lớn, truy vấn theo khóa/correlation ID do test sở hữu thường an toàn hơn.

### 9.2. Thông báo lỗi và quan sát hệ thống

Khi test lỗi conversion, cần đủ thông tin để xác định **trường nào** và **ranh giới nào**:

- API error response có mã lỗi ổn định như `VALIDATION_ERROR`, field path và mô tả phù hợp.
- Log có request/correlation ID; không ghi dữ liệu nhạy cảm như token, số thẻ.
- Consumer log event ID, schema version, tên field sai và lý do đưa DLQ.
- Metric phân biệt JSON parse error, validation error, contract violation từ provider và database constraint violation.
- Test report hiển thị payload đã loại bỏ bí mật, mong đợi và giá trị thực tế.

Không nhất thiết phản hồi chi tiết exception của PostgreSQL hoặc stack trace cho người dùng API; thông tin chẩn đoán chi tiết thuộc log/trace nội bộ có kiểm soát.

## 10. Kiểm thử lỗi schema và default trong CI

Một bộ suite hữu ích cần đủ nhanh để chạy thường xuyên và đủ trung thực để phát hiện thay đổi ở ranh giới:

| Tầng | Chạy khi | Bài test phù hợp |
|---|---|---|
| Unit / validation | Mỗi commit | Quy tắc default thuần, range/enum validation, mapping nhỏ |
| HTTP contract | Mỗi PR | JSON sai kiểu, thiếu/null, response error schema, không gọi service |
| API + database | Mỗi PR cho module quan trọng | Constraint, mapping, default persisted, transaction rollback với PostgreSQL Testcontainers |
| Messaging integration | Mỗi PR hoặc nhóm pipeline quan trọng | Serializer, schema version, missing field, DLQ, idempotency với broker container |
| External contract / sandbox | Theo lịch, trước release hoặc khi contract thay đổi | Response thiếu trường, wrong type, provider compatibility |
| Smoke sau triển khai | Sau release | Một vài luồng hợp lệ thật và tín hiệu kết nối đúng cấu hình |

Khi schema thay đổi, cần chạy lại những ca kiểm thử liên quan cho **cả phiên bản cũ và phiên bản mới** nếu hệ thống phải hỗ trợ song song. Ví dụ consumer v2 nhận event v1 thiếu `channel` nhưng phải từ chối event thiếu `orderId`, bất kể version.

Theo dõi p95 thời gian CI, tỷ lệ test flaky và thời gian chẩn đoán. Tận dụng Spring TestContext caching, chỉ khởi động container cần thiết, dùng fixture nhỏ và hạn chế full-stack test trùng lặp. Không “tăng tốc” bằng cách thay PostgreSQL bằng H2 ở bài test đang nhắm vào SQL default/constraint của PostgreSQL.

## 11. Những lỗi thiết kế test thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ test input hợp lệ | Không phát hiện coercion/missing/default sai | Ma trận positive + negative + boundary |
| Dùng `int` cho trường bắt buộc nhưng có thể thiếu | Missing biến thành `0` | Kiểu nullable + `@NotNull`, xác minh HTTP validation |
| Coi missing, `null`, rỗng là một | Áp sai semantics, nhất là PATCH | Quy định hợp đồng và giữ thông tin presence khi cần |
| Giả định Jackson luôn từ chối `"2"` cho integer | Test không nhất quán với cấu hình thực | Chọn strict/permissive policy, cấu hình rõ, test cả đường HTTP |
| Test default chỉ bằng object Java | Không biết DB/event nhận giá trị gì | Assert dữ liệu persisted và message serialized |
| Mong SQL default chạy khi ORM insert `NULL` | Default không được áp dụng; có thể vi phạm NOT NULL | Test SQL ORM thực sau migration |
| Consumer dùng default cho `orderId`/`amount` thiếu | Dữ liệu sai nhưng pipeline vẫn xanh | Từ chối field quan trọng và theo dõi DLQ |
| Mock HTTP client trả DTO hợp lệ | Không bắt lỗi response JSON từ provider | Dùng HTTP stub trả body sai schema |
| Negative test chỉ assert mã `400` | Có thể đã ghi DB hoặc gửi event trước lỗi | Assert side effect và trạng thái cuối |
| Dùng dữ liệu chung trong CI | Test phụ thuộc thứ tự, dễ flaky | Fixture riêng, cleanup/tách schema/topic có kiểm soát |

## 12. Bài tập thực hành: phát hiện lỗi âm thầm

**Bối cảnh:** một request tạo đơn có thể đi qua ba thành phần: Spring API, PostgreSQL và Kafka. API có trường `quantity` bắt buộc, `channel` tùy chọn default `WEB`, `currency` bắt buộc. Consumer kho bắt buộc có `orderId` và `quantity`.

### Yêu cầu

Thiết kế tối thiểu sáu integration test:

1. Request không có `quantity` phải bị từ chối, DB và broker không thay đổi.
2. Request có `quantity` là chuỗi phải bị từ chối nếu hệ thống dùng contract strict.
3. Request không có `channel` phải tạo đơn với channel `WEB`.
4. Request có `channel: "MOBILE"` phải giữ nguyên `MOBILE` qua DB và event.
5. Event `OrderCreated` không có `orderId` phải đi đúng luồng xử lý message lỗi, không tạo reservation.
6. Payment API trả `200` nhưng thiếu `currency`: order không được ghi `PAID`.

**Mở rộng:** thêm ca `quantity = 2147483648` (vượt phạm vi `Integer`), event v1 thiếu trường mới, duplicate event ID, transaction rollback ngay trước khi outbox được commit, và migration thay đổi default ở DB.

### Mẫu đặc tả một test

```text
Tên: Missing quantity không tạo order
Fixture: DB độc lập, customer hợp lệ, correlationId = X
Input: {"customerId":"c-1","currency":"VND"}
Ranh giới: HTTP JSON -> DTO -> service -> PostgreSQL
Expected response: 400 + field error quantity
Expected persistence: không có order mang correlationId X
Expected messaging: không có OrderCreated mang correlationId X
Cleanup: xóa dữ liệu test nếu có, không đụng dữ liệu của test khác
```

Sau khi thiết kế, hãy thử chủ động tạo ba lỗi trong code: đổi `Integer quantity` thành `int` và bỏ validation, thay default channel từ `WEB` thành `MOBILE`, và cho consumer mặc định một `orderId` khi trường này thiếu. **Các test tương ứng phải đỏ vì lý do nghiệp vụ rõ ràng.** Nếu vẫn xanh, assertion hoặc ranh giới tích hợp chưa đủ.

## 13. Checklist trước khi hoàn tất test scenario

- [ ] Có hợp đồng cho từng field: kiểu, bắt buộc/tùy chọn, miền giá trị và default.
- [ ] Đã phân biệt vắng mặt, `null`, rỗng, sai kiểu và ngoài miền.
- [ ] Biết framework có ép kiểu mặc định hay không; cấu hình đang chạy được test bảo vệ.
- [ ] Có test **không áp default** khi giá trị hợp lệ đã được gửi.
- [ ] Có test default đúng sau khi ghi DB hoặc phát event, không chỉ trên DTO.
- [ ] Có test lỗi kiểu dữ liệu và schema ở message/HTTP response của phụ thuộc ngoài.
- [ ] Trường định danh, tiền và trạng thái quan trọng không bị default âm thầm.
- [ ] Negative test khẳng định không có state sai hoặc side effect ngoài ý muốn.
- [ ] Transaction commit/rollback được kiểm ở ranh giới thực tế, không suy ra từ rollback của test.
- [ ] Fixture độc lập, key riêng, timeout hữu hạn và log/correlation ID đủ để chẩn đoán trong CI.
- [ ] Có test tương thích phiên bản schema khi producer và consumer nâng cấp lệch nhau.

## Kết luận

Kiểm tra lỗi chuyển đổi kiểu, mất trường và sai giá trị mặc định là kiểm tra **sự toàn vẹn ý nghĩa dữ liệu khi đi qua các ranh giới tích hợp**. Test tốt phải xác định hợp đồng, thử các trường hợp sai và trường hợp default hợp lệ, rồi kiểm tra kết quả thực tế ở API, service, database, message broker hoặc phụ thuộc HTTP. Khi gắn các assertion đó với fixture độc lập, transaction rõ ràng và Testcontainers trong CI, nhóm phát triển có thể phát hiện sớm lỗi dữ liệu âm thầm trước khi chúng biến thành đơn hàng, thanh toán hoặc sự kiện sai.
