# Độ trung thực của môi trường, tốc độ phản hồi và chi phí bảo trì

Trong kiểm thử tích hợp (integration testing), **càng dựng nhiều thành phần giống production thì kết quả càng có cơ hội phát hiện lỗi tương tác thực tế**, nhưng việc chuẩn bị môi trường thường lâu hơn, khó cô lập trạng thái hơn và tốn công bảo trì hơn. Ở chiều ngược lại, một bài test dùng toàn bộ mock có thể chạy rất nhanh nhưng bỏ sót lỗi SQL, mapping, transaction, cấu hình kết nối hoặc giao thức messaging.

Vấn đề thiết kế không phải là chọn *môi trường thật nhất bằng mọi giá*. Mục tiêu là **đạt đủ độ trung thực để phát hiện loại lỗi đang quan tâm, với thời gian phản hồi và chi phí bảo trì chấp nhận được**. Đây là một quyết định kỹ thuật lặp lại ở từng ranh giới giữa API, service, database, message broker và hệ thống bên ngoài.

Bài này thuộc phần **Tổng quan tích hợp** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: học cách xác minh tương tác thật bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cách cô lập dữ liệu để bộ test ổn định trong CI.

## 1. Ba tiêu chí cần tối ưu đồng thời

| Tiêu chí | Câu hỏi cốt lõi | Dấu hiệu đánh giá |
|---|---|---|
| **Độ trung thực của môi trường** (*environment fidelity*) | Bài test có tái hiện những đặc tính production có thể gây lỗi không? | Cùng engine database, schema/migration, transaction, serializer, broker, HTTP contract, cấu hình liên quan. |
| **Tốc độ phản hồi** (*feedback speed*) | Bao lâu sau khi sửa code thì người phát triển biết thay đổi có gây lỗi? | Thời gian khởi động, thời gian thực thi, thời gian chờ tài nguyên, p95 thời gian hoàn tất suite, thời gian chẩn đoán thất bại. |
| **Chi phí bảo trì** (*maintenance cost*) | Mất bao nhiêu công để giữ bài test đáng tin qua các lần thay đổi hệ thống? | Độ phức tạp fixture, tính ổn định, thao tác dọn dữ liệu, nâng cấp image, sửa test khi contract thay đổi, xử lý flaky test. |

Ba tiêu chí có quan hệ phụ thuộc, nhưng không tạo thành quy luật tuyệt đối. Một container PostgreSQL được tái sử dụng hợp lý có thể vừa trung thực hơn H2 vừa ít tốn công bảo trì hơn một bộ mock SQL phức tạp. Mặt khác, một môi trường staging dùng chung nhiều hệ thống có thể rất giống production về thành phần nhưng kém tin cậy vì dữ liệu và tải bị người khác thay đổi.

### 1.1. Độ trung thực có nhiều chiều

Không nên dùng một nhãn “real” hoặc “fake” để mô tả cả môi trường. Một bài test có thể rất trung thực ở database nhưng chỉ mô phỏng cổng thanh toán.

| Chiều trung thực | Ví dụ sai khác với production | Lỗi có nguy cơ bị bỏ sót |
|---|---|---|
| **Thực thi ứng dụng** | Chỉ gọi method trực tiếp thay vì đi qua HTTP controller | JSON serialization, validation, routing, security filter, mapping lỗi thành HTTP status. |
| **Database** | Dùng H2 thay PostgreSQL | SQL dialect, kiểu `jsonb`, constraint, locking, transaction isolation, migration. |
| **Transaction** | Mọi thao tác nằm trong một transaction do test mở | Commit hook, visibility giữa transaction, hành vi rollback, sự kiện phát sau commit. |
| **Messaging** | Gọi consumer như một method thường | Serialization, topic/queue, partition, offset/ack, retry, duplicate delivery. |
| **Phụ thuộc HTTP** | Mock object trả về một DTO cố định | HTTP status/header, timeout, lỗi mạng, schema, authentication và cách xử lý retry. |
| **Triển khai/cấu hình** | Chạy một profile tùy ý khác cấu hình dùng khi triển khai | Sai environment variable, cấu hình pool, TLS, secret binding, network policy. |

**Nguyên tắc:** tăng độ trung thực ở đúng chiều chứa rủi ro. Để kiểm tra query PostgreSQL, hãy dùng PostgreSQL thật; không cần dựng thêm Kafka nếu bài test không chạm tới messaging. Để kiểm tra xử lý timeout của API ngoài, một HTTP stub có thể điều khiển timeout chính xác và lặp lại tốt hơn gọi dịch vụ thực.

### 1.2. Tốc độ phản hồi không chỉ là thời gian chạy một method

Có thể xem gần đúng:

```text
Thời gian nhận phản hồi hữu ích
  = thời gian chuẩn bị môi trường
  + thời gian chạy bài test
  + thời gian chờ/chạy lại do thất bại không ổn định
  + thời gian xác định nguyên nhân khi test đỏ
```

Một suite mất 90 giây nhưng báo lỗi rõ ràng có thể hiệu quả hơn suite mất 45 giây nhưng thất bại ngẫu nhiên, buộc lập trình viên chạy lại nhiều lần. Vì vậy cần đo **thời gian hoàn tất và độ tin cậy**, không chỉ đo thời gian của lần chạy thành công nhanh nhất.

Trong CI, nên theo dõi thêm thời gian chờ Docker image, số container khởi động, cache dependency, khả năng chạy song song và thời gian bị nghẽn vì tài nguyên dùng chung. Tối ưu thời gian bằng cách bỏ đi các tương tác cần kiểm tra sẽ làm giảm ý nghĩa của bài test.

### 1.3. Chi phí bảo trì là cả công sức và mức độ mất niềm tin

Chi phí không chỉ nằm ở việc sửa test khi đổi tên field. Nó còn gồm những khoản “ẩn”:

- Fixture quá lớn khiến người sửa khó biết dữ liệu nào liên quan đến tình huống.
- Test phụ thuộc thứ tự chạy, đồng hồ, mạng hoặc trạng thái còn sót lại.
- Mỗi lần CI đỏ phải mở log của nhiều service để tìm nguyên nhân.
- Stub được cập nhật chậm hơn contract của nhà cung cấp.
- Môi trường staging dùng chung khiến team không thể tái hiện lỗi cục bộ.

Tín hiệu đáng cảnh giác là **nhóm phát triển bắt đầu coi test đỏ là chuyện bình thường**. Một bộ test thường xuyên báo động sai sẽ giảm giá trị ngăn lỗi thật, dù độ phủ code cao.

## 2. Các mức môi trường kiểm thử tích hợp

Bảng sau mô tả những cấu hình thường gặp. “Nhanh/chậm” và “thấp/cao” là tương đối, tùy ứng dụng và hạ tầng.

| Cấu hình | Độ trung thực nổi bật | Tốc độ phản hồi | Gánh nặng bảo trì | Dùng khi |
|---|---|---|---|---|
| Unit test với mock collaborator | Logic của một đơn vị; rất ít tương tác thật | Rất nhanh | Thấp lúc đầu, có thể cao nếu mock bám sát implementation | Quy tắc nghiệp vụ, nhánh điều kiện, tính toán. |
| Controller/slice test với collaborator giả lập | HTTP mapping, binding, validation hoặc một lớp hẹp | Nhanh | Thấp đến vừa | Kiểm tra API surface; không đủ để khẳng định database hoạt động. |
| Spring context + database in-memory | Mapping/JPA trong một số tình huống | Nhanh đến vừa | Vừa; tăng nếu phải né khác biệt SQL | Ứng dụng thực sự dùng in-memory DB, hoặc kiểm tra không phụ thuộc dialect. |
| Spring context + PostgreSQL Testcontainers | JDBC/JPA, constraint, schema, migration và transaction với đúng engine | Vừa | Vừa; quản lý image, Docker, seed/cleanup | Repository, service và API cần xác minh persistence thực tế. |
| Spring context + database + broker container | Persistence, serialization, publish/consume, retry/ack | Chậm hơn | Vừa đến cao | Luồng sự kiện và lỗi tương tác giữa producer/consumer. |
| End-to-end trên môi trường gần production, gọi dịch vụ ngoài thật | Nhiều thành phần và cấu hình triển khai | Thường chậm, biến động | Cao; dễ bị ảnh hưởng bởi tài nguyên dùng chung | Luồng xuyên hệ thống quan trọng, smoke trước phát hành, kiểm thử tương thích có kiểm soát. |

Một lớp kiểm thử không thay thế hoàn toàn lớp khác. Hệ thống cần **nhiều mức trung thực**, bố trí theo rủi ro và tần suất chạy. Những hành vi có thể chứng minh bằng unit test không nhất thiết phải được xác minh lại qua cả database lẫn broker ở hàng trăm bài integration test.

> **Phân biệt quan trọng:** Testcontainers cung cấp dịch vụ phụ thuộc thật trong container, nhưng không tự làm cho toàn bộ bài test giống production. Code ứng dụng, configuration, topology mạng, quyền truy cập và quy trình triển khai vẫn có thể khác.

## 3. Ví dụ xuyên suốt: dịch vụ đặt hàng

Xét một dịch vụ Spring Boot nhận yêu cầu tạo đơn hàng. API gọi `OrderService`; service lưu đơn trong PostgreSQL, có thể gọi cổng thanh toán qua HTTP, rồi phát sự kiện `OrderCreated` sang broker để service kho xử lý.

```mermaid
flowchart LR
    A["HTTP client"] --> B["OrderController"]
    B --> C["OrderService"]
    C --> D[("PostgreSQL")]
    C --> E["Payment HTTP API"]
    C --> F[("Message broker")]
    F --> G["Inventory consumer"]
```

Giả sử có các rủi ro khác nhau:

1. API trả `201 Created` nhưng transaction không commit vì vi phạm constraint.
2. Ở môi trường thực, câu SQL không tương thích PostgreSQL.
3. Sự kiện được publish trước khi transaction commit; consumer đọc thấy đơn hàng chưa tồn tại.
4. Broker giao sự kiện hai lần khiến tồn kho bị trừ hai lần.
5. Cổng thanh toán timeout và service retry quá nhiều lần, tạo giao dịch trùng.

Một bài test gọi `OrderService.createOrder()` với mock repository không chứng minh được các mục 1–3. Nhưng một test boot toàn hệ thống, bao gồm broker và cổng thanh toán thật, cũng không phải cách rẻ nhất để xác minh từng mục.

### 3.1. Chọn cấu hình theo điều muốn chứng minh

| Hành vi cần chứng minh | Thành phần nên dùng thật | Thành phần có thể thay thế | Lý do |
|---|---|---|---|
| API nhận JSON, validate dữ liệu và trả mã HTTP đúng | Spring MVC + JSON conversion, filter liên quan | Database/service có thể giả lập nếu chỉ kiểm contract controller | Cô lập giao thức HTTP khỏi persistence. |
| Tạo đơn có transaction, constraint và migration đúng | Spring context + PostgreSQL cùng engine production | Payment API và broker nếu không nằm trong phạm vi | Bắt lỗi SQL/JPA/transaction thực. |
| Service gọi payment đúng URL, header, body và xử lý `429`/`503`/timeout | HTTP client thật, HTTP stub qua socket | Payment provider production | Kiểm tra request/response ở ranh giới mạng, điều khiển được lỗi. |
| Producer và consumer trao đổi được sự kiện | Serializer, producer, broker container, consumer | Hệ thống ngoài không liên quan | Bắt lỗi topic, serializer, ack, retry và timing. |
| Toàn bộ quy trình đặt hàng sau triển khai | Các service đã triển khai cùng hạ tầng mục tiêu | Có thể dùng sandbox chính thức cho payment | Phát hiện sai cấu hình và tích hợp xuyên hệ thống. |

Đây là cách tạo “độ trung thực có mục tiêu”: giữ **thật** các thành phần quyết định khả năng phát hiện lỗi, đồng thời thay thế có chủ đích những phụ thuộc không liên quan.

## 4. Ví dụ JUnit + Spring TestContext + PostgreSQL Testcontainers

Ví dụ dưới đây kiểm chứng **HTTP API → Spring service → PostgreSQL**. Nó giả định ứng dụng có endpoint `POST /api/orders`, entity sử dụng khóa `UUID`, repository `OrderRepository` của Spring Data và migration tạo schema. Tên field của JSON cần điều chỉnh theo ứng dụng cụ thể.

Các dependency kiểm thử tiêu biểu trong dự án Spring Boot dùng Gradle:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    // JDBC driver PostgreSQL cần nằm trên test runtime classpath.
}
```

Test sử dụng Spring TestContext để khởi tạo ứng dụng, MockMvc để gửi yêu cầu HTTP qua stack MVC trong cùng tiến trình, và Testcontainers để cung cấp PostgreSQL thật:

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
class OrderApiIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mockMvc;

    @Autowired
    OrderRepository orderRepository;

    @BeforeEach
    void prepareDatabase() {
        // Ví dụ đơn giản: chỉ một bảng và không có khóa ngoại tham chiếu.
        // Với schema thực tế, cần chiến lược cleanup theo thứ tự phụ thuộc.
        orderRepository.deleteAll();
    }

    @Test
    void createOrder_returns201_andPersistsInPostgres() throws Exception {
        String request = """
            {
              "customerId": "customer-it-01",
              "items": [{"sku": "book-01", "quantity": 2}]
            }
            """;

        var result = mockMvc.perform(
                    post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andExpect(jsonPath("$.status").value("CREATED"))
                .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        assertThat(orderRepository.findById(UUID.fromString(id)))
                .isPresent();
    }
}
```

**Ý nghĩa các thành phần:**

- `@SpringBootTest` khởi tạo application context và kết nối các Spring bean thật; Spring TestContext có thể cache context giữa các test có cấu hình tương thích.
- `@AutoConfigureMockMvc` kiểm tra routing, JSON conversion, validation và các filter tương ứng trong Spring MVC mà không mở cổng TCP của ứng dụng.
- `@Container` trên trường `static` khởi động PostgreSQL một lần cho vòng đời lớp test với JUnit Jupiter integration của Testcontainers.
- `@DynamicPropertySource` truyền JDBC URL, username, password của container vào cấu hình Spring trước khi khởi tạo các bean sử dụng datasource.
- Lệnh truy vấn repository sau lời gọi API kiểm tra dữ liệu thực sự đọc được từ database, thay vì chỉ tin vào HTTP response.

Khi chạy bài test này, ứng dụng cần có **PostgreSQL JDBC driver**, Docker/container runtime khả dụng, các migration/schema phù hợp và cấu hình test độc lập với production. Ví dụ không chứng minh Kafka đã nhận sự kiện hoặc cổng thanh toán hoạt động; những tương tác đó cần bài test riêng ở ranh giới tương ứng.

**Lưu ý về phiên bản:** Ví dụ dùng các annotation phổ biến của Spring Boot, JUnit Jupiter và Testcontainers. Với Spring Boot từ 3.1, `@ServiceConnection` có thể giúp cấu hình container connection trong những trường hợp được hỗ trợ; chọn một cơ chế nhất quán thay vì vừa tự ghi JDBC URL vừa tự áp connection details không cần thiết.

### 4.1. Cách làm cho test chạy nhanh hơn mà vẫn kiểm tra PostgreSQL thật

- Chỉ khởi động những container cần cho trường hợp đang test; bài test persistence không phải trả chi phí khởi động broker.
- Gom những test có cùng cấu hình context hợp lý để tận dụng cơ chế cache của Spring TestContext.
- Dùng một container cho nhiều test trong cùng lớp hoặc suite khi có chiến lược cô lập dữ liệu rõ ràng; tránh startup database cho từng method.
- Giữ migration và seed test gọn; dùng fixture nhỏ thể hiện đúng trường hợp cần kiểm.
- Pin tag/version image có kiểm soát và cập nhật định kỳ, tránh image động thay đổi không dự đoán được.
- Chỉ chạy song song nếu mỗi test có dữ liệu riêng hoặc database/schema được tách biệt.

Không nên “tối ưu” bằng cách thay PostgreSQL bằng H2 nếu chính SQL dialect, migration hoặc concurrency là rủi ro đang kiểm tra.

## 5. Fixture, transaction và cô lập dữ liệu quyết định độ tin cậy

Một container có thể giống production về database engine nhưng test vẫn kém chất lượng nếu dữ liệu không độc lập. Ba test cùng sửa một order `id=1` dễ tạo thất bại theo thứ tự chạy; CI song song làm vấn đề xuất hiện thường xuyên hơn.

### 5.1. Thiết kế fixture tối thiểu

Fixture nên diễn đạt rõ **Given – When – Then**:

```text
Given: customer A tồn tại; SKU X còn hàng; chưa có order của request R
When:  POST /api/orders với request R, số lượng 2
Then:  HTTP 201; order được lưu trạng thái CREATED;
       có đúng các order item mong đợi
```

Hãy cấp phát khóa duy nhất cho mỗi bài test (ví dụ `UUID.randomUUID()` cho request/correlation ID), tạo chỉ các record cần thiết và kiểm tra theo khóa do test sở hữu. Không phụ thuộc vào “bản ghi đầu tiên” hoặc số lượng toàn bảng nếu có khả năng còn dữ liệu từ test khác.

**Các lựa chọn cô lập thông dụng:**

| Kỹ thuật | Lợi ích | Điều kiện và giới hạn |
|---|---|---|
| Rollback transaction của test | Nhanh, tiện khi mọi thao tác ở cùng transaction | Không bao phủ chắc chắn request chạy thread/transaction khác hoặc message xử lý bất đồng bộ. |
| Cleanup có thứ tự trước/sau test | Dùng được với request đã commit | Phải xử lý khóa ngoại, dữ liệu chung và xung đột khi chạy song song. |
| Schema/database riêng cho mỗi test hoặc mỗi nhóm | Cô lập mạnh, dễ chạy song song | Tốn tài nguyên và thời gian migration/setup. |
| Container riêng theo lớp/suite | Cô lập process và version DB | Startup đắt hơn; vẫn cần dọn dữ liệu giữa test cùng container. |
| Khóa dữ liệu duy nhất và truy vấn đúng scope | Ít va chạm, dễ truy vết | Không thay thế cleanup với dữ liệu có side effect hoặc quota. |

### 5.2. Hiểu giới hạn của `@Transactional` trong test

Trong Spring TestContext, `@Transactional` trên test có thể tạo transaction được rollback khi test kết thúc. Điều này hữu ích với một số repository integration test, nhưng dễ tạo cảm giác an toàn giả khi:

- Request gửi đến server thật với `webEnvironment = RANDOM_PORT` chạy trong luồng xử lý khác.
- Consumer Kafka hoặc method `@Async` xử lý ở luồng khác.
- Logic ứng dụng tạo transaction độc lập, ví dụ `REQUIRES_NEW`.
- Hệ thống ngoài đã nhận message hoặc request HTTP; rollback database không thu hồi side effect đó.

Ngoài ra, rollback tự động có thể che lỗi chỉ xuất hiện tại lúc **commit**. Khi cần kiểm chứng persistence qua ranh giới transaction, hãy để ứng dụng commit thật rồi đọc bằng transaction phù hợp và thực hiện cleanup rõ ràng. Có thể dùng `@Sql`, repository helper hoặc cơ chế truncate/reset được thiết kế cho test, nhưng phải tính khóa ngoại và parallel execution.

### 5.3. Không biến thứ tự chạy thành điều kiện ngầm

Mỗi bài test phải có thể chạy độc lập, chạy lại riêng và chạy cùng các bài khác mà vẫn cho kết quả như nhau. Tránh biến static có trạng thái mutable dùng chung, topic dùng chung không lọc theo correlation ID, thời điểm hệ thống cố định và phụ thuộc vào dữ liệu của bài test trước.

Với test cần “bây giờ”, sử dụng `Clock` được inject để kiểm soát thời gian ở logic nghiệp vụ; với test kiểm latency thực của hạ tầng, sử dụng timeout có giới hạn và môi trường đo rõ ràng.

## 6. Khi có messaging: trung thực về bất đồng bộ nhưng không làm test ngẫu nhiên

Bài test gọi thẳng `consumer.handle(event)` chỉ kiểm được logic handler. Nó **không** kiểm serializer, publish, routing, consumer group, retry, acknowledgment hoặc duplicate delivery. Với rủi ro này, nên chạy broker tương thích production qua Testcontainers và phát sự kiện qua producer thật.

Thay vì sleep một khoảng cố định:

```java
// Sai: dễ trượt trên CI chậm và lãng phí khi consumer xử lý nhanh.
Thread.sleep(5000);

// Tốt hơn: chờ điều kiện nghiệp vụ, có giới hạn và báo lỗi rõ ràng.
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(inventoryRepository.reservationExists(orderId))
            .isTrue()
    );
```

Ví dụ dùng `await()` của Awaitility; cần thêm `org.awaitility:awaitility` vào test dependencies nếu dự án chưa có. Timeout 10 giây chỉ là ví dụ, phải hiệu chỉnh bằng dữ liệu thực đo từ CI.

Khi kiểm thử messaging, cần xác định rõ:

- **Điều kiện thành công:** consumer đã ghi kết quả cuối, không chỉ thấy producer gọi `send()`.
- **Cô lập:** mỗi test gắn correlation ID riêng; topic/consumer group và offset được quản lý phù hợp.
- **Lặp sự kiện:** hệ thống xử lý idempotent khi broker giao lại message theo ngữ nghĩa *at-least-once*.
- **Lỗi có chủ đích:** payload không hợp lệ, broker tạm gián đoạn, consumer retry, dead-letter route nếu có.
- **Transaction và publish:** nếu yêu cầu không mất sự kiện sau commit, kiểm tra cơ chế transactional outbox hoặc giải pháp tương đương ở đúng ranh giới.

Không nên đưa toàn bộ broker vào mỗi bài repository test. Một số bài tích hợp messaging chuyên biệt, được cô lập tốt, có thể chứng minh nhiều hơn hàng chục bài test gián tiếp khó chẩn đoán.

## 7. Phụ thuộc bên ngoài: stub, sandbox và contract test

Cổng thanh toán hoặc API bên thứ ba có thể bị giới hạn quota, chậm, cần token thật, thay đổi dữ liệu hoặc đôi lúc lỗi mạng. Gọi trực tiếp từ mọi PR khiến kết quả phụ thuộc sự sẵn sàng của hệ thống ngoài. Nhưng mock tại method của HTTP client lại không phát hiện lỗi URL, header và JSON.

Một lựa chọn cân bằng là dùng **HTTP stub server** (ví dụ WireMock) chạy qua cổng mạng thật để trả các phản hồi được định nghĩa trước. Bài test vẫn kiểm tra request HTTP mà ứng dụng tạo ra và xử lý:

```text
Case A: HTTP 200 + body hợp lệ -> lưu trạng thái thanh toán thành công
Case B: HTTP 429 + Retry-After -> retry theo giới hạn đã cấu hình
Case C: HTTP 503             -> chuyển trạng thái tạm lỗi, không ghi nhận đã thanh toán
Case D: connection timeout   -> xử lý timeout, không tạo yêu cầu trùng vô hạn
```

Stub có giới hạn: nó chỉ mô tả contract mà nhóm phát triển **tin rằng** provider cung cấp. Khi provider thay đổi contract, stub cũ vẫn có thể xanh. Bổ sung contract test có phiên bản và một lượng nhỏ test với **sandbox chính thức**, chạy theo lịch hoặc trước release, để kiểm tra giả định tại điểm tiếp giáp thực.

Hãy giữ dữ liệu sandbox riêng, tránh tạo giao dịch thật và không coi lỗi do quota/provider outage là lỗi code ứng dụng khi chưa phân tích.

## 8. Tổ chức suite theo vòng phản hồi

Cùng một ứng dụng nên có nhiều lớp kiểm tra với phạm vi tăng dần. Dưới đây là **ví dụ tổ chức**, không phải ngưỡng bắt buộc cho mọi dự án:

| Thời điểm | Tập test | Mục tiêu |
|---|---|---|
| Khi sửa code và chạy local | Unit + slice test + một số integration test sát vùng thay đổi | Phản hồi sớm cho logic, API mapping và repository quan trọng. |
| Mỗi pull request | Unit/slice + integration test với PostgreSQL, broker cho các tuyến quan trọng | Chặn regression trong tương tác thật và migration. |
| Theo lịch hoặc trước phát hành | Suite tích hợp rộng, sandbox provider, kiểm tra retry/failure và end-to-end thiết yếu | Bắt vấn đề hợp đồng, cấu hình và phối hợp xuyên hệ thống. |
| Sau triển khai | Smoke test nhỏ, có quan sát và rollback plan phù hợp | Xác minh cấu hình và đường đi quan trọng trên môi trường đích. |

Đo riêng từng nhóm test: thời gian setup, thời gian p50/p95, tỷ lệ thất bại không tái lập được, số lần rerun và thời gian điều tra. Khi suite chậm, xác định nút nghẽn cụ thể trước:

1. **Startup:** Có đang khởi tạo nhiều application context/container chỉ vì khác cấu hình vụn vặt không?
2. **Dữ liệu:** Migration và fixture có tạo khối dữ liệu lớn không cần thiết không?
3. **Đồng bộ:** Có dùng `Thread.sleep`, polling quá thưa hoặc timeout quá lớn không?
4. **Tài nguyên:** CI runner thiếu CPU/RAM, image chưa cache, broker dùng chung bị quá tải?
5. **Thiết kế:** Có nhiều bài test full stack lặp cùng một quy tắc đã được unit test chứng minh?

Chẳng hạn, 12 lớp test mỗi lớp tạo context 20 giây có thể tốn khoảng 240 giây chỉ để khởi động, trong khi các lớp chia sẻ cấu hình phù hợp có thể tận dụng cache. Đây chỉ là minh họa phép tính: thời gian thực tế phụ thuộc dự án, cách chia test, container và tài nguyên CI. **Không chia sẻ state bừa bãi để đổi lấy tốc độ.**

### 8.1. Tách bài test theo mục tiêu trong CI

Có thể dùng JUnit 5 tags để tách nhịp chạy:

```java
@Tag("integration")
@SpringBootTest
class OrderPersistenceIntegrationTest {
    // Các bài có database thật
}

@Tag("external-contract")
class PaymentSandboxContractTest {
    // Các bài phụ thuộc sandbox, chạy theo lịch
}
```

Cấu hình build cần được thiết lập để chọn tags tương ứng với pipeline. Tên tag tự thân không làm test tự chuyển sang một job riêng; việc phân nhóm thực tế phải được định nghĩa trong Gradle/Maven và CI.

## 9. Chẩn đoán sự đánh đổi qua tình huống thực tế

| Dấu hiệu | Nguyên nhân thường gặp | Hướng điều chỉnh |
|---|---|---|
| Test xanh trên H2, lỗi ở production PostgreSQL | Không cùng SQL dialect, schema hoặc transaction behavior | Dùng PostgreSQL Testcontainers cho tuyến persistence có rủi ro. |
| Test xanh khi mock service, API thực trả sai JSON | Mock bỏ qua serializer/controller mapping | Thêm slice hoặc API integration test ở biên HTTP. |
| Toàn bộ CI chậm vì broker startup | Broker được kéo vào cả test không dùng messaging | Thu hẹp context và phụ thuộc; gom test messaging cần thiết. |
| Test chỉ trượt khi chạy song song | Fixture dùng khóa/tài nguyên chung | UUID/correlation ID riêng, tách schema hoặc điều chỉnh parallelism. |
| Test trượt ngẫu nhiên với sự kiện async | Dùng sleep cố định, chưa chờ trạng thái cuối | Bounded polling, assertion theo kết quả cuối, log correlation ID. |
| Test rollback xanh nhưng lỗi xuất hiện sau commit | Phạm vi transaction khác production | Test commit thật và xác minh state/side effect sau commit. |
| Stub API luôn xanh, sandbox fail | Contract stub đã cũ | Version contract, chạy provider/sandbox compatibility check có kiểm soát. |
| CI đỏ do staging shared data thay đổi | Môi trường và dữ liệu không thuộc quyền test | Cấp môi trường ephemeral, namespace/schema riêng hoặc dataset độc lập. |
| Test phải sửa hàng loạt sau refactor nhỏ | Assertion dựa implementation và fixture quá rộng | Kiểm hành vi observable, giảm mock nội bộ, dùng fixture ngắn rõ nghĩa. |

### 9.1. Quy tắc chọn mức trung thực

```mermaid
flowchart TD
    A["Xác định lỗi tích hợp cần phát hiện"] --> B{"Lỗi liên quan ranh giới nào?"}
    B --> C["API: MVC, serialization, security"]
    B --> D["DB: engine, migration, transaction"]
    B --> E["Messaging: broker, serializer, retry"]
    B --> F["External HTTP: request/response, timeout"]
    C --> G["Dùng thành phần thật tại ranh giới đó"]
    D --> G
    E --> G
    F --> G
    G --> H["Thay phụ thuộc khác bằng kiểm soát phù hợp"]
    H --> I["Cô lập dữ liệu, đo tốc độ và flaky rate"]
    I --> J{"Đã phát hiện được lỗi mục tiêu ổn định?"}
    J -- "Chưa" --> A
    J -- "Rồi" --> K["Đưa vào nhịp CI phù hợp"]
```

Bài test đạt mục tiêu khi một thay đổi làm hỏng tương tác cần bảo vệ **khiến test thất bại theo cách tái lập được**, còn những thay đổi không liên quan không buộc phải sửa test.

## 10. Thực hành: lựa chọn ba cấu hình test cho một yêu cầu

**Bối cảnh:** API tạo đơn hàng cần đáp ứng ba điều kiện:

- Không tạo hai đơn khi client retry với cùng idempotency key.
- Không phát sự kiện `OrderCreated` cho đơn chưa commit.
- Khi payment API trả `503`, trạng thái đơn phải phản ánh thất bại tạm thời và không ghi nhận thanh toán thành công.

Hãy thiết kế ba bài integration test độc lập:

| Bài test | Môi trường hợp lý | Quan sát cần khẳng định | Cách làm ổn định |
|---|---|---|---|
| **Idempotency** | Spring context + PostgreSQL container | Hai request cùng key chỉ tạo một order và response đúng theo contract | Dữ liệu/key riêng, kiểm unique constraint hoặc transaction concurrency thực. |
| **Publish sau commit** | PostgreSQL + broker container + producer/consumer thật | Event chỉ xuất hiện cho transaction thành công; rollback không rò event | Chủ động gây lỗi commit/constraint, quan sát event theo correlation ID, timeout có giới hạn. |
| **Payment 503** | Spring HTTP client + HTTP stub + DB nếu cần kiểm persistence | Retry có giới hạn, đơn ở trạng thái đúng, không ghi “paid” | Stub trả `503` xác định, verify số call, dùng timeout/clock được kiểm soát. |

Một cách kiểm tra tính đầy đủ là thử **thay đổi gây lỗi**: bỏ unique constraint, publish event trước commit, hoặc coi mọi HTTP `503` là thành công. Nếu test liên quan vẫn xanh, độ trung thực hoặc assertion chưa bảo vệ đúng rủi ro.

## 11. Checklist trước khi đưa integration test vào CI

- [ ] Đã nêu rõ tương tác cần bảo vệ và loại lỗi mà test phải phát hiện.
- [ ] Đã dùng thành phần thật ở đúng ranh giới rủi ro: API, DB, messaging hoặc HTTP dependency.
- [ ] Version database/broker, schema migration và cấu hình liên quan tương thích với môi trường đích.
- [ ] Fixture ngắn, mỗi test có dữ liệu riêng; chạy độc lập và chạy lại đều cho cùng kết quả.
- [ ] Không dựa vào rollback để giả định side effect ngoài transaction được dọn sạch.
- [ ] Test bất đồng bộ chờ **điều kiện nghiệp vụ** với timeout hữu hạn, không sleep cố định.
- [ ] Assertion kiểm kết quả có thể quan sát: HTTP response, committed state, message đã xử lý.
- [ ] Khi thất bại có log đủ để tra order ID, correlation ID, exception và kết nối lỗi.
- [ ] Đã đo thời gian CI và tỷ lệ flaky; phân tầng suite theo tốc độ phản hồi cần thiết.
- [ ] Stub/sandbox được quản lý theo contract và có bài kiểm tra tương thích định kỳ.

## Kết luận

Độ trung thực của môi trường, tốc độ phản hồi và chi phí bảo trì là **ba quyết định thiết kế gắn với từng bài integration test**. Chọn mức trung thực theo lỗi muốn phát hiện, giữ thành phần thật ở đúng ranh giới, cô lập dữ liệu và đo độ ổn định của CI. Kết quả tốt là một bộ test đủ giống thực tế để bắt lỗi tương tác quan trọng, đủ nhanh để lập trình viên sử dụng thường xuyên và đủ rõ ràng để bảo trì lâu dài.
