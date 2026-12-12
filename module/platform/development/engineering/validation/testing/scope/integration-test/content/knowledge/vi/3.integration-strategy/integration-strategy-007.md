# Kết hợp integration test với kiểm thử hợp đồng giữa các nhóm

> **Chương:** Chiến lược tích hợp  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Bối cảnh:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Giải thích **kiểm thử hợp đồng (contract testing)** chứng minh điều gì và khác **integration test** ở điểm nào.
2. Phân chia trách nhiệm giữa nhóm **consumer** và **provider** khi giao tiếp qua HTTP hoặc messaging.
3. Thiết kế bộ test nhiều lớp: consumer contract, provider verification, integration test nội bộ và một số luồng tích hợp liên hệ thống thật.
4. Tổ chức hợp đồng, fixture, dữ liệu thử nghiệm và kiểm tra tương thích trong CI để các nhóm triển khai tương đối độc lập.
5. Phân tích các trường hợp **hợp đồng đều đạt nhưng hệ thống vẫn tích hợp lỗi**, từ đó bổ sung đúng bài kiểm thử.

## 1. Vì sao cần kết hợp hai loại kiểm thử?

Trong hệ thống có nhiều nhóm phát triển, một nhóm thường gọi API hoặc nhận sự kiện do nhóm khác sở hữu. Lỗi tích hợp có thể đến từ hai lớp khác nhau:

- **Lỗi không tương thích ở ranh giới:** provider đổi tên `reservationId` thành `id`, đổi mã HTTP, bỏ trường message mà consumer đang cần, thay cách xác thực hoặc đổi topic/schema mà không thông báo.
- **Lỗi hành vi khi các thành phần chạy thật:** request đúng schema nhưng không ghi database, transaction rollback sai, Kafka consumer xử lý trùng, message bị gửi trước khi commit hoặc các service không kết nối được trong môi trường triển khai.

**Contract testing** giúp phát hiện sớm sự không tương thích mà hai nhóm đã thỏa thuận ở một ranh giới giao tiếp. **Integration testing** xác minh những thành phần và phụ thuộc được đưa vào phạm vi test thực sự phối hợp để tạo ra kết quả cần thiết.

Không thể thay một loại bằng loại kia. Một API có thể trả về cấu trúc JSON đúng hợp đồng nhưng không thực sự giữ hàng trong database; ngược lại, một endpoint có thể ghi database đúng nhưng đổi HTTP status từ `201` sang `200`, làm consumer xử lý sai.

> **Quy tắc:** Hợp đồng trả lời *“Hai phía có hiểu và đáp ứng đúng giao diện đã thỏa thuận không?”*; integration test trả lời *“Khi những thành phần/phụ thuộc này cùng chạy, hành vi nghiệp vụ có thực sự xảy ra không?”* Hai phép kiểm tra giao nhau nhưng có **ranh giới và bằng chứng khác nhau**.

## 2. Một ví dụ xuyên suốt: Order Team và Inventory Team

Giả sử **Order Team** sở hữu ứng dụng Order Service, còn **Inventory Team** sở hữu Inventory Service. Khi khách đặt hàng:

1. `Order Service` nhận `POST /api/orders`, lưu đơn ở trạng thái `PENDING` trong **Order DB**.
2. Order gọi `POST /v1/reservations` của Inventory với `orderId`, `sku`, `quantity`.
3. Inventory kiểm tra tồn kho, ghi reservation trong **Inventory DB** và trả về `201` kèm `reservationId`, `status=RESERVED`.
4. Inventory có thể phát sự kiện `inventory.reservation.created.v1` lên Kafka; Order nhận sự kiện để cập nhật trạng thái đơn, tùy kiến trúc.

```mermaid
flowchart LR
    subgraph O[Order Team - Order Service]
        OA[Order API] --> OB[Order Application Service]
        OB --> OD[(Order DB)]
        OB --> OC[Inventory HTTP Client]
        OE[Reservation Event Consumer] --> OB
    end
    subgraph I[Inventory Team - Inventory Service]
        IA[Reservation API] --> IB[Reservation Service]
        IB --> ID[(Inventory DB)]
        IB --> IP[Event Publisher]
    end
    OC -->|POST /v1/reservations| IA
    IP --> K[(Kafka)]
    K -->|reservation.created| OE
```

Ranh giới hợp đồng HTTP nằm giữa **Inventory HTTP Client** (consumer) và **Reservation API** (provider). Nếu dùng event, vai trò đảo theo từng giao diện: Inventory là **producer/provider của event**, Order là **consumer của event**. Trách nhiệm phụ thuộc vào **luồng giao tiếp đang xét**, không phụ thuộc một nhóm luôn là “provider” trong toàn hệ thống.

### Phân loại phép kiểm tra trong ví dụ

| Phép kiểm tra | Bên sở hữu chính | Kết luận có thể rút ra |
|---|---|---|
| Order chạy client với HTTP stub tạo theo hợp đồng; kiểm tra đọc được `reservationId` | Order Team, **consumer contract test** | Client Order làm việc với phản hồi đúng hợp đồng mà nó yêu cầu. |
| Inventory kiểm tra endpoint thật thỏa hợp đồng đã được consumer công bố | Inventory Team, **provider contract verification** | Phiên bản provider được kiểm tra có thể đáp ứng các tương tác đã khai báo. |
| Inventory chạy controller → service → repository → PostgreSQL bằng Testcontainers | Inventory Team, **component integration test** | Endpoint và database của Inventory xử lý dữ liệu đúng trong SUT đang chạy. |
| Order chạy controller → service → database, HTTP phía Inventory được stub | Order Team, **component integration test** | Luồng nội bộ Order đúng với phản hồi giả lập của Inventory; chưa chứng minh Inventory thật hoạt động. |
| Chạy hai service và database riêng, gửi đơn từ Order rồi đọc reservation thật từ Inventory | Nhóm tích hợp hoặc hai nhóm phối hợp, **system integration test** | Đường gọi liên hệ thống và trạng thái nghiệp vụ phía nhận hoạt động trong môi trường thử. |
| Chạy cả hai service cùng Kafka; xác nhận event từ Inventory được Order tiêu thụ đúng | Hai nhóm, **system integration test** | Đường giao tiếp messaging và xử lý bất đồng bộ hoạt động xuyên hai hệ thống. |

**Không đồng nhất contract test với việc gọi một stub tùy ý.** Stub có giá trị khi được **sinh hoặc đối chiếu với hợp đồng đã được provider xác minh**. Một stub viết tay rồi không đối chiếu với provider có thể luôn cho bài test xanh ngay cả khi API thực đã thay đổi.

## 3. Một hợp đồng phải mô tả những gì?

Hợp đồng tốt thể hiện những điều consumer thực sự phụ thuộc và provider cam kết duy trì. Với HTTP, thường gồm:

- **Request:** method, path, query, header, loại nội dung, authentication cần thiết và trường dữ liệu bắt buộc.
- **Response:** status, content type, cấu trúc trường, kiểu dữ liệu, giá trị/định dạng mà consumer cần.
- **Tình huống lỗi:** mã lỗi, mã nghiệp vụ, trường hợp hết hàng, dữ liệu không hợp lệ hoặc không có quyền.
- **Ràng buộc tương thích:** trường bắt buộc/tùy chọn, giá trị enum, ý nghĩa của ID, version và các trường cho phép mở rộng.
- **Kỳ vọng quan trọng:** ví dụ cùng `orderId` gửi lại sẽ không tạo hai reservation; lưu ý thuộc tính này thường đòi hỏi **behavior/integration test** bổ sung, vì chỉ kiểm tra shape của một HTTP response chưa đủ.

### Ví dụ hợp đồng HTTP dùng OpenAPI

Đây là **đoạn OpenAPI 3.0.3 minh họa** cho tương tác `Order → Inventory`. Đoạn này mô tả giao diện; cần được đặt vào tài liệu API đầy đủ của dự án và dùng công cụ contract/schema validation phù hợp để kiểm tra tự động.

```yaml
openapi: 3.0.3
info:
  title: Inventory Reservation API
  version: 1.0.0
paths:
  /v1/reservations:
    post:
      operationId: createReservation
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orderId, sku, quantity]
              properties:
                orderId:
                  type: string
                  minLength: 1
                sku:
                  type: string
                  minLength: 1
                quantity:
                  type: integer
                  minimum: 1
      responses:
        '201':
          description: Reserved successfully
          content:
            application/json:
              schema:
                type: object
                required: [reservationId, status]
                properties:
                  reservationId:
                    type: string
                    minLength: 1
                  status:
                    type: string
                    enum: [RESERVED]
        '409':
          description: Insufficient stock
          content:
            application/json:
              schema:
                type: object
                required: [code]
                properties:
                  code:
                    type: string
                    enum: [OUT_OF_STOCK]
```

Ở hợp đồng này, Order Team cần đọc `reservationId` và phân nhánh theo `201`/`409`. Provider có thể thêm trường tùy chọn vào response nếu hợp đồng và parser consumer cho phép; nhưng xóa `reservationId` hoặc đổi `quantity` từ số thành chuỗi là thay đổi có nguy cơ phá vỡ consumer.

OpenAPI chủ yếu mô tả giao diện theo góc nhìn API. Với **consumer-driven contract testing** (CDC), consumer còn khai báo những **tương tác cụ thể nó sử dụng**: ví dụ `POST /v1/reservations` khi hàng đủ tồn và khi hết hàng. Các công cụ như **Pact** hỗ trợ consumer công bố hợp đồng tương tác, cho provider chạy verification với các trạng thái dữ liệu tương ứng. **Spring Cloud Contract** cũng hỗ trợ định nghĩa hợp đồng, sinh test phía provider và stub cho phía consumer trong hệ sinh thái Spring. Chọn một quy trình nhất quán theo công cụ và phiên bản của dự án; không cần duy trì hai nguồn định nghĩa mâu thuẫn cho cùng một tương tác.

### Hợp đồng thông điệp bất đồng bộ

Nếu Inventory publish `inventory.reservation.created.v1`, consumer cần hợp đồng cho event: tên topic/routing, key, định dạng mã hóa, các field bắt buộc, schema version và ý nghĩa trạng thái.

```json
{
  "eventId": "f6a4f071-10c5-4959-a3cc-1c8774dc876a",
  "eventType": "inventory.reservation.created.v1",
  "orderId": "ORD-2026-101",
  "reservationId": "RSV-2026-818",
  "status": "RESERVED",
  "occurredAt": "2026-12-01T10:00:00Z"
}
```

JSON trên là **một sự kiện mẫu**, chưa tự tạo thành schema kiểm chứng. Có thể biểu diễn hợp đồng bằng JSON Schema, Avro/Protobuf và Schema Registry phù hợp kiến trúc; test cần xác thực payload/header với schema hoặc điều kiện mà consumer dùng. Ngoài cấu trúc, cần kiểm tra **hành vi**: gửi lại event có tạo bản ghi trùng không, consumer xử lý thế nào khi sai version, thứ tự event đảo ngược hoặc producer publish trước khi dữ liệu được commit. Contract test của message có thể chứng minh producer tạo message đúng định dạng và consumer đọc được mẫu hợp lệ; nó **không tự chứng minh** Kafka delivery, offset commit, retry hay tính nhất quán cuối cùng.

## 4. Phân công trách nhiệm giữa hai nhóm

Hai nhóm cần thống nhất ai viết, ai chạy và ai xử lý khi test đỏ.

| Công việc | Order Team: consumer HTTP | Inventory Team: provider HTTP | Nhóm/pipeline tích hợp |
|---|---|---|---|
| Xác định trường thực sự cần dùng và tình huống phản hồi | Đề xuất, viết consumer contract | Phản biện tính khả thi, làm rõ semantics | — |
| Công bố hợp đồng có phiên bản và thông tin consumer | Publish contract lên broker/repository đã chọn | Lấy đúng tập hợp contract cần verify | Quản lý bằng chứng deploy phù hợp |
| Test client với stub theo hợp đồng | Chạy trên PR của Order | — | — |
| Provider verification với dữ liệu trạng thái cụ thể | Giữ contract ổn định, có thể cung cấp ví dụ | Chạy trên PR của Inventory, báo kết quả | Thu thập ma trận tương thích |
| Integration test controller/service/DB | Chạy với Order DB và stub/adapter | Chạy với Inventory DB thật | — |
| Test liên hệ thống với hai ứng dụng thật | Hỗ trợ endpoint, test ID, trace | Hỗ trợ endpoint, dữ liệu tồn kho, trace | Dàn dựng, chạy kịch bản trọng yếu và thu thập log |

Đối với messaging, trách nhiệm đổi theo luồng: Order là **event consumer**, nên cần diễn đạt kỳ vọng mà Order xử lý; Inventory là **event producer**, nên phải chứng minh message được phát theo hợp đồng đã thỏa thuận. Nếu có nhiều consumer của cùng một event, provider cần xem xét **tất cả hợp đồng đang được các consumer triển khai sử dụng**, không chỉ consumer mới nhất trong nhánh phát triển.

### Quy trình thay đổi hợp đồng đề xuất

1. **Consumer mô tả nhu cầu:** yêu cầu thêm trường tùy chọn hoặc một case mới và viết test mô tả tương tác.
2. **Đưa hợp đồng vào nơi chia sẻ có version:** broker/repository ghi nhận consumer, branch/version, provider và các lần verification. OpenAPI cần được quản lý tương tự nếu chọn hướng specification-first.
3. **Provider verify contract trên implementation:** dựng trạng thái cần thiết, chạy test với API thật trong tiến trình của provider, kiểm tra method/path/status/header/body. Sự kiện được kiểm tra tại điểm publish/serialize thực.
4. **Mỗi nhóm chạy integration test của mình:** kiểm tra logic, transaction, database, adapter, messaging tương ứng.
5. **Trước deploy, kiểm tra tương thích phiên bản đang triển khai:** so với những consumer/provider thực sự đang chạy ở môi trường đích. Với Pact có thể dùng quy trình **can-i-deploy** khi broker và dữ liệu deployment được cấu hình đầy đủ.
6. **Sau deploy, chạy ít test xuyên hệ thống ở môi trường phù hợp:** xác minh mạng, cấu hình bảo mật, URL, broker, schema registry, DB và đường đi nghiệp vụ.

Quy trình này giúp consumer phát hiện sai kiểu dữ liệu ngay trên PR, provider phát hiện thay đổi phá hợp đồng trước khi release, còn hệ thống tích hợp thật phát hiện lỗi mà test có stub không thể thấy.

## 5. Triển khai với JUnit, Spring TestContext và Testcontainers

### 5.1. Consumer test: kiểm tra client trên phản hồi từ hợp đồng

Consumer test chạy **Order HTTP client thật** với một HTTP stub server lấy dữ liệu từ hợp đồng được quản lý. Ví dụ luồng cần xác nhận:

```text
Given Inventory has enough stock for SKU-42
When  Order calls POST /v1/reservations
      with {orderId: "ORD-42", sku: "SKU-42", quantity: 2}
Then  Inventory responds HTTP 201
      with {reservationId: <non-empty string>, status: "RESERVED"}
And   Order maps it to ReservationResult(reservationId, RESERVED)
```

Về mặt triển khai, có thể dùng **Pact JUnit 5 consumer tests** để khởi động mock server từ các interaction do consumer khai báo; hoặc dùng **Spring Cloud Contract Stub Runner** để lấy stub được sinh từ hợp đồng do provider phát hành. Sau khi test chạy, hợp đồng tương tác được publish hoặc stub được kiểm soát phiên bản để phía provider chạy verification tương ứng. Không nên dùng response cố định trong một mock riêng rồi gọi đó là “consumer contract test” nếu nó không được đối chiếu với provider.

Nên thêm cả trường hợp `409` với `code=OUT_OF_STOCK`: client Order phải hiểu tình huống hết hàng và không coi đó là lỗi parse hay timeout. Các test này nhanh vì không phải dựng toàn bộ Inventory Service.

### 5.2. Provider verification: kiểm chứng API thật với trạng thái thật

**Provider contract verification** chạy implementation của Inventory, dùng fixture để tạo trạng thái “đủ hàng” và “hết hàng” rồi so khớp phản hồi với các interaction/schema đã đăng ký. Nếu dùng Pact, provider test thường được kết nối với broker và state setup; nếu dùng Spring Cloud Contract, các test sinh từ hợp đồng được chạy với base class/context của provider. Cần điều chỉnh cách cấu hình theo phiên bản thư viện đang dùng.

Ví dụ dưới đây là **component integration test hỗ trợ việc kiểm chứng hành vi provider**, không phải một contract verifier tự động. Nó chứng minh endpoint thực ghi PostgreSQL đúng. Giả định ứng dụng Inventory có schema do migration tạo sẵn: `stock(sku, available)` và `reservations(order_id, sku, quantity, status)`, có endpoint `POST /v1/reservations` đáp ứng hợp đồng trên, cùng ràng buộc unique phù hợp với mô hình dữ liệu của dự án.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class InventoryReservationIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private final String suffix = UUID.randomUUID().toString();
    private final String sku = "SKU-IT-" + suffix;
    private final String orderId = "ORD-IT-" + suffix;

    @BeforeEach
    void prepareStock() {
        jdbc.update("insert into stock(sku, available) values (?, ?)", sku, 3);
    }

    @Test
    void successfulContractResponseAlsoPersistsReservation() throws Exception {
        mvc.perform(post("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"orderId":"%s","sku":"%s","quantity":2}
                    """.formatted(orderId, sku)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.reservationId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("RESERVED"));

        Integer saved = jdbc.queryForObject("""
                select count(*) from reservations
                where order_id = ? and sku = ? and status = 'RESERVED'
                """, Integer.class, orderId, sku);
        assertEquals(1, saved);
    }

    @AfterEach
    void cleanup() {
        jdbc.update("delete from reservations where order_id = ?", orderId);
        jdbc.update("delete from stock where sku = ?", sku);
    }
}
```

Những gì test này chứng minh: Spring MVC → service → repository → PostgreSQL thật hoạt động và trả response mong đợi với trạng thái fixture. Những gì **chưa** chứng minh: implementation thỏa **tất cả** interaction mà các consumer đã công bố, đường mạng giữa hai service hoặc hành vi gửi/nhận Kafka. Để có provider contract verification, cần chạy **công cụ xác minh hợp đồng thật** trên API/provider tương ứng, có dữ liệu state được dựng đúng. `MockMvc` cũng không mở cổng TCP của server; muốn kiểm tra triển khai mạng phải khởi động web server thực (`RANDOM_PORT` hoặc container service) và gọi qua HTTP.

Đây là ví dụ minh họa gắn với schema giả định; thứ tự cleanup, cột, migration và fixture cần thích ứng với ứng dụng thật. Với hệ thống có foreign key, transaction hoặc consumer bất đồng bộ, `@AfterEach` đơn giản có thể không đủ; dùng schema/database cô lập hoặc quy trình cleanup đã kiểm chứng.

### 5.3. System integration test: giữ lại một đường đi thật

Sau khi hai phía đã vượt qua contract verification và integration test nội bộ, cần ít nhất một kịch bản qua hai service thật cho luồng có rủi ro cao:

```text
GIVEN   Inventory DB có 3 đơn vị SKU-42 và chưa có reservation cho ORD-42
AND     Order Service và Inventory Service đang chạy với cấu hình test
WHEN    Gửi POST /api/orders với ORD-42, SKU-42, quantity=2
THEN    Order Service tạo đơn thành công theo quy tắc nghiệp vụ
AND     Inventory DB/API có đúng một reservation cho ORD-42
AND     Inventory DB còn lượng tồn kho theo quy tắc đã định
AND     Nếu dùng sự kiện bất đồng bộ: Order cuối cùng ở trạng thái CONFIRMED
```

Trong CI có thể khởi động hai service, hai PostgreSQL và Kafka bằng Testcontainers hoặc một môi trường tích hợp được kiểm soát. Dùng ID duy nhất cho mỗi lần chạy; đọc kết quả tại **API hoặc DB của provider thật**. Với bước bất đồng bộ, polling có timeout hữu hạn (ví dụ Awaitility) tốt hơn `Thread.sleep(...)` vì chỉ chờ đến khi kết quả hội tụ. Nếu cần xác nhận chính xác một reservation, phải truy vấn hoặc đếm đủ bản ghi; nhìn thấy một bản ghi không chứng minh không có bản ghi trùng.

Điểm quan trọng là **môi trường kết nối thật**: đúng host/port, TLS, credential, policy, topic, consumer group và phiên bản schema. Khi chỉ dùng stub ở phía Inventory, test chưa phát hiện được sai DNS, token, cấu hình mạng hay behavior của Inventory khi lưu dữ liệu.

## 6. Ma trận kiểm thử và thứ tự chạy trong CI

Để tối ưu tốc độ phản hồi và mức độ tin cậy, dùng các lớp test bổ trợ nhau:

| Lớp | Trigger tham khảo | Thành phần thật | Lỗi chính được phát hiện |
|---|---|---|---|
| Consumer contract | PR của consumer | Client/adapter consumer; server giả theo contract | Consumer parse/serialize sai, thiếu interaction đã yêu cầu |
| Provider contract verification | PR của provider, sau khi cập nhật hợp đồng | API/handler provider với provider state | Provider phá request/response/event mà consumer dùng |
| Component integration | PR của mỗi service | Spring context, DB/broker thật nếu thuộc phạm vi | Wiring, persistence, SQL, transaction, xử lý message |
| Compatibility gate | Trước deploy mỗi service | Metadata hợp đồng và verification theo phiên bản | Provider/consumer phiên bản định deploy không tương thích |
| System integration smoke | Pipeline tích hợp/deploy, hoặc PR nếu đủ nhanh | Hai service thật, hạ tầng và network test | Sai cấu hình, auth, routing, tương tác xuyên hệ thống |
| Resilience/workflow tests | Pipeline định kỳ hoặc môi trường chuyên dụng | Nhiều service, failure injection | Timeout, duplicate, retry, khôi phục, eventual consistency |

```mermaid
flowchart TD
    A[Consumer PR: client + contract tests] --> B[Publish contract/version]
    C[Provider PR: implementation + component integration] --> D[Provider verifies contracts]
    B --> D
    D --> E{Provider verification đạt?}
    E -->|Không| F[Sửa provider hoặc thống nhất hợp đồng]
    F --> D
    E -->|Có| G[Compatibility gate cho phiên bản triển khai]
    G --> H{Các cặp phiên bản tương thích?}
    H -->|Không| F
    H -->|Có| I[Deploy vào môi trường tích hợp]
    I --> J[System integration smoke]
    J --> K{Luồng thật đạt?}
    K -->|Không| L[Kiểm tra config, network, DB, broker, log và trace]
    K -->|Có| M[Cho phép bước triển khai tiếp theo]
```

**Lưu ý:** Green contract của provider tại `main` không tự chứng minh mọi consumer đã triển khai tương thích với provider version sắp deploy. Bằng chứng verification phải được gắn **phiên bản đúng**; nên quản lý thông tin phiên bản đang triển khai ở từng môi trường, tránh chỉ so với `latest` mà bỏ qua consumer cũ còn đang hoạt động. Có thể xem đây là một **deployment gate** dựa trên khả năng tương thích, nhưng gate đó cũng không thay thế hoàn toàn system integration smoke.

## 7. Quản lý phiên bản và thay đổi mà không phá consumer

### Thay đổi thường tương thích, nếu hợp đồng cho phép

- **Thêm field tùy chọn** vào response/event trong khi giữ tất cả field đang được sử dụng.
- **Thêm endpoint** mà không thay đổi endpoint hiện có.
- **Chấp nhận thêm giá trị input** nhưng vẫn xử lý giá trị cũ và giữ semantics cũ.

Những thay đổi này không tự động an toàn: consumer dùng JSON parser kiểu strict với `additionalProperties: false`, mapping enum đóng hoặc deserializer được cấu hình từ chối field lạ vẫn có thể lỗi. Hãy xác minh bằng contract test thực tế, không mặc định quy tắc “thêm trường luôn an toàn”.

### Thay đổi có thể phá hợp đồng

- Đổi `reservationId` sang `id`, đổi kiểu `quantity` sang chuỗi hoặc xóa giá trị enum consumer đang xử lý.
- Đổi `201` thành `202` khi client đang xử lý kết quả thành công đồng bộ.
- Bắt buộc field mới trong request cũ mà chưa có bước tương thích ngược.
- Đổi topic, message key, schema hoặc ngữ nghĩa trạng thái mà các consumer cũ còn sử dụng.

Đối với thay đổi phá vỡ, lên kế hoạch **expand → migrate → contract**: trước tiên provider chấp nhận giao diện cũ và mới, sau đó các consumer chuyển sang giao diện mới, cuối cùng chỉ xóa hỗ trợ cũ khi không còn phiên bản phụ thuộc. Với HTTP có thể dùng path version hoặc capability/versioning rõ ràng; với event có thể duy trì schema/subject version tương thích theo quy tắc serialization. Đừng chỉ tăng version để coi là đã giải quyết tương thích.

## 8. Fixture, transaction và cô lập dữ liệu khi nhiều nhóm cùng test

### Provider state là một phần của giao ước test

Contract có thể mô tả interaction *“SKU còn hàng trả `201`”* và *“SKU hết hàng trả `409`”*. Để verify, phía Inventory phải có cơ chế tạo trạng thái dữ liệu tương ứng:

| Provider state | Fixture tối thiểu | Assertion |
|---|---|---|
| `stock available` | SKU tồn tại, số lượng khả dụng ≥ 2, chưa có reservation cho order ID đang thử | `201`, có `reservationId`, `status=RESERVED` |
| `stock exhausted` | SKU khả dụng = 0 | `409`, `code=OUT_OF_STOCK` |
| `reservation exists` | Order ID đã được xử lý trước đó | Response theo chính sách idempotency đã thống nhất; không tạo thêm reservation |

Provider state là **cấu hình tiền điều kiện của test**, không phải API nghiệp vụ mà consumer production phải gọi. Nếu công cụ dùng provider state endpoint, endpoint đó phải chỉ tồn tại/được bảo vệ trong môi trường test thích hợp. Fixture cần determinism: ID duy nhất, thời gian cố định khi cần, không phụ thuộc dữ liệu có sẵn ở staging.

### Transaction và thông điệp không cùng một ranh giới

`@Transactional` trên test Spring có thể rollback các thao tác trong transaction do Spring TestContext quản lý. Nó **không tự rollback** tác động được thực hiện bởi service khác, request chạy trên server/transaction khác hoặc Kafka consumer đã xử lý. Ví dụ provider verification có thể làm thay đổi Inventory DB thật trong tiến trình đang chạy; nếu việc setup dữ liệu hoặc xử lý request nằm ngoài transaction của test, cần cleanup hoặc database/schema cô lập.

Testcontainers giúp có PostgreSQL/Kafka phiên bản cụ thể và dữ liệu có thể dựng lại. Tuy nhiên, dùng chung container khi chạy test song song vẫn có thể làm lẫn state nếu dùng trùng order ID, topic, consumer group hoặc bảng fixture. Cách ly bằng database/schema/test namespace hoặc ID theo từng lần chạy; dọn dữ liệu của **cả hai hệ thống** khi test liên hệ thống kết thúc. Với event bất đồng bộ, đảm bảo consumer đã xử lý xong trước khi xóa dữ liệu liên quan.

### Kiểm tra retry/idempotency

Contract có thể nói rằng cùng `orderId` dẫn đến một reservation, nhưng cần **test hành vi** để chứng minh. Chẳng hạn, gửi cùng request hai lần khi mạng timeout giữa việc provider ghi DB và consumer nhận response; sau đó kiểm tra Inventory chỉ có một reservation theo chính sách idempotency. Nếu dùng Kafka với at-least-once delivery, bơm cùng `eventId` hai lần rồi xác nhận consumer chỉ ghi nhận một lần. Contract schema không tự bảo đảm tính idempotent hoặc exactly-once end-to-end.

## 9. Chẩn đoán lỗi khi test đỏ

| Triệu chứng | Khả năng nguyên nhân | Tầng đầu tiên cần kiểm tra |
|---|---|---|
| Consumer contract đỏ nhưng provider integration xanh | Client kỳ vọng field/status khác response provider hoặc stub/hợp đồng không khớp | So contract tương tác, parser và version stub |
| Provider contract đỏ nhưng API integration xanh | API xử lý dữ liệu đúng nhưng phá field/status/header consumer cần, hoặc thiếu provider state | So contract, mapping response, fixture/state |
| Contract đều xanh nhưng system smoke đỏ ở HTTP | Sai URL, DNS, TLS, token, policy, config routing hoặc phiên bản deploy | Log request/response, trace ID, service discovery, deployed version |
| HTTP đã thành công nhưng reservation không có | Transaction rollback, dữ liệu ghi sang schema khác, xử lý async chưa xong | Integration test DB, log transaction và state provider |
| Message đúng schema nhưng order không cập nhật | Consumer group/offset, retry, lỗi DB, duplicate hoặc thiếu handler | Consumer integration test với broker thật, log và dead-letter topic |
| Chỉ CI chạy song song mới lỗi | ID/fixture trùng nhau, chia sẻ topic/group/database, cleanup race | Cô lập namespace và kiểm tra thứ tự cleanup |

Khi đối soát lỗi giữa hai nhóm, log nên gắn cùng `correlationId`/`orderId` xuyên HTTP request và message; record phải cho biết **phiên bản đang chạy**, schema/event version và kết quả transaction. Việc lưu được bằng chứng giúp xác định lỗi nằm ở **giao diện**, **logic nội bộ** hay **môi trường kết nối**, thay vì kết luận mơ hồ rằng “integration test chập chờn”.

## 10. Bài tập thực hành

**Bối cảnh:** Order Team và Inventory Team triển khai độc lập. Inventory vừa thay response `POST /v1/reservations` từ:

```json
{"reservationId":"RSV-1","status":"RESERVED"}
```

sang:

```json
{"id":"RSV-1","status":"RESERVED","warehouse":"HCM"}
```

Trong khi đó, provider integration test vẫn xanh vì DB có reservation hợp lệ, nhưng Order đang đọc `reservationId`.

**Yêu cầu:**

1. Chỉ ra loại test nào cần báo đỏ **trước khi deploy** và ai chịu trách nhiệm chạy.
2. Đề xuất cách đổi API để Order phiên bản cũ còn hoạt động.
3. Viết thêm **một** kịch bản system integration smoke để kiểm tra sau khi phiên bản mới được deploy.
4. Nếu Inventory thêm sự kiện Kafka thông báo giữ hàng thành công, cần loại contract test nào và phải kiểm tra thêm điều gì ngoài schema?

**Gợi ý lời giải:**

1. Consumer contract của Order phải thể hiện nhu cầu `reservationId`. Khi provider thay đổi, **provider contract verification** của Inventory phải đỏ nếu verify đúng phiên bản/tương tác đó. Consumer test với stub cũ có thể vẫn xanh; đó là lý do phải verify provider.
2. Tạm giữ `reservationId` ở response cũ, có thể bổ sung `id` và `warehouse` theo chính sách mở rộng, sau đó chuyển consumer và chỉ bỏ field cũ khi các phiên bản phụ thuộc đã ngừng dùng.
3. Gửi `POST /api/orders` qua Order thật, xác nhận Inventory thật lưu một reservation đúng order ID, Order xử lý được kết quả/đạt trạng thái mong đợi. Phân biệt rõ nếu cần test thêm messaging bất đồng bộ.
4. Kiểm chứng hợp đồng message giữa Inventory (producer) và Order (consumer): topic/event type, schema, field/key/header cần thiết. Bổ sung integration test với Kafka thật để xác minh delivery, consumer xử lý, retry/idempotency và trạng thái sau xử lý.

## 11. Checklist áp dụng trong dự án

- [ ] Mỗi ranh giới giữa các nhóm có consumer/provider và người sở hữu hợp đồng được xác định rõ.
- [ ] Hợp đồng phản ánh đúng **những tương tác và trường consumer sử dụng**, gồm cả trường hợp lỗi.
- [ ] Contract/stub có version, nguồn duy nhất đáng tin cậy và bước provider verification trên implementation thật.
- [ ] CI kiểm tra tương thích với **phiên bản đang/sắp triển khai**, không chỉ latest trên nhánh main.
- [ ] Mỗi service có component integration test kiểm chứng database/transaction và messaging thực ở phạm vi phù hợp.
- [ ] Có một số system integration smoke qua service thật cho luồng nghiệp vụ quan trọng.
- [ ] Provider state/fixture rõ ràng; không phụ thuộc dữ liệu môi trường dùng chung và không dựa vào rollback vượt ranh giới process.
- [ ] Event contract có schema/version; test hành vi bao gồm retry, duplicate và eventual consistency khi liên quan.
- [ ] Khi test thất bại có thể truy vết correlation ID, deployed version và trạng thái dữ liệu ở cả hai phía.

**Ghi nhớ:** Kiểm thử hợp đồng tạo **bằng chứng tương thích giữa những gì consumer cần và những gì provider cung cấp**; integration test tạo **bằng chứng hệ thống thật thực hiện đúng hành vi cần thiết**. Kết hợp cả hai theo trách nhiệm nhóm và theo pipeline CI giúp phát hiện lỗi sớm mà vẫn giữ được phép kiểm tra thực tế tại ranh giới liên hệ thống.
