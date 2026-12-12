# Chọn môi trường cục bộ, container, dùng chung hoặc tạm thời

Một bài kiểm thử tích hợp có thể chạy ổn định trên máy lập trình viên nhưng thất bại trong CI vì database khác phiên bản, broker không có topic tương ứng, dữ liệu bị test khác sửa hoặc một API ngoài không phản hồi. Những tình huống này cho thấy môi trường kiểm thử không chỉ là nơi “chạy được ứng dụng”: **môi trường quyết định những tương tác nào được xác minh, mức độ tái lập và tốc độ nhận phản hồi**.

Trong chương **Môi trường và dependency** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là biết chọn cách cung cấp API, service, database, messaging và phụ thuộc ngoài khi viết integration test bằng JUnit, Spring TestContext và Testcontainers. Một môi trường phù hợp phải giúp bài test phát hiện đúng lỗi tương tác, xử lý fixture và transaction rõ ràng, cô lập dữ liệu giữa các lần chạy và duy trì tính ổn định trong CI.

Bốn thuật ngữ thường gặp là **cục bộ**, **container**, **dùng chung** và **tạm thời** (*ephemeral*). Chúng không hoàn toàn loại trừ lẫn nhau:

- **Cục bộ** mô tả nơi môi trường chạy, thường trên máy của một lập trình viên.
- **Container** mô tả cách đóng gói và vận hành thành phần phụ thuộc.
- **Dùng chung** mô tả quyền sở hữu và việc nhiều người hoặc nhiều job cùng dùng tài nguyên.
- **Tạm thời** mô tả vòng đời: môi trường được tạo cho một mục đích, rồi bị hủy khi không còn cần.

Ví dụ, có thể chạy **PostgreSQL container cục bộ**, sử dụng **cluster Kubernetes dùng chung** để dựng **namespace tạm thời theo pull request**, hoặc cấp phát **database container tạm thời riêng cho mỗi CI job**. Vì vậy, câu hỏi kỹ thuật cần trả lời là: *môi trường nào đủ trung thực, cô lập, nhanh và dễ bảo trì cho loại lỗi mà test muốn phát hiện?*

## 1. Xác định ranh giới kiểm thử trước khi chọn môi trường

Integration test kiểm chứng sự phối hợp giữa ít nhất hai thành phần có hành vi thực, chẳng hạn:

- Controller Spring MVC → service → repository → PostgreSQL.
- Service → HTTP client → dịch vụ thanh toán (hoặc HTTP stub chạy qua giao thức mạng).
- Producer → serializer → message broker → consumer.
- Ứng dụng → migration → database schema và transaction.
- Các service đã triển khai → network, cấu hình và quyền truy cập.

Một unit test gọi `OrderService.create()` với mock repository có thể chứng minh quy tắc tính tổng, nhưng không phát hiện được lỗi constraint PostgreSQL. Ngược lại, một bài test kiểm tra SQL với PostgreSQL thật không cần khởi động thêm Kafka nếu không có tương tác messaging trong phạm vi test.

### 1.1. Bản đồ phụ thuộc của một luồng đặt hàng

Giả sử API tạo đơn hàng, lưu PostgreSQL, gọi cổng thanh toán rồi gửi sự kiện cho kho:

```mermaid
flowchart LR
    U["Client"] --> API["Order API"]
    API --> S["Order Service"]
    S --> DB[("PostgreSQL")]
    S --> PAY["Payment HTTP API"]
    S --> OUT[("Transactional outbox")]
    OUT --> PUB["Outbox publisher"]
    PUB --> MQ[("Message broker")]
    MQ --> C["Inventory consumer"]
    C --> IDB[("Inventory DB")]
```

Outbox trong sơ đồ là một phương án thiết kế để tránh mất event giữa database commit và thao tác publish; nó không bắt buộc đối với mọi hệ thống. Khi hệ thống dùng cách publish khác, môi trường phải được chọn để kiểm tra đúng cơ chế thực tế.

| Điều cần phát hiện | Phụ thuộc nên chạy thật | Phụ thuộc có thể thay thế | Mức môi trường cần thiết |
|---|---|---|---|
| Lỗi JSON binding, routing, validation | Spring MVC/controller/filter liên quan | DB và broker nếu không nằm trong phạm vi | Cục bộ trong process, Spring TestContext |
| Lỗi migration, SQL dialect, transaction, constraint | Engine PostgreSQL tương thích production | Payment/broker không liên quan | PostgreSQL container hoặc database test chuyên dụng |
| Lỗi request/response payment, timeout, status code | HTTP client thật, giao tiếp HTTP thật | Payment provider bằng WireMock/MockWebServer | Stub cục bộ/container có kiểm soát |
| Lỗi serializer, topic, publish/consume, retry | Producer, broker tương thích, consumer | Các service khác không liên quan | Broker container hoặc namespace broker riêng |
| Lỗi service discovery, network policy, cấu hình khi triển khai | Các service triển khai và hạ tầng cần kiểm | Hệ thống ngoài có thể dùng sandbox | Stack tạm thời hoặc môi trường dùng chung đã cô lập |

**Điểm mấu chốt:** dùng đúng thành phần thật tại **ranh giới gây rủi ro**, rồi cân nhắc vị trí và vòng đời của thành phần đó. Việc dựng toàn bộ stack giống production cho mỗi bài test thường không làm tăng giá trị tương ứng với chi phí.

## 2. Bốn lựa chọn và những điểm cần phân biệt

### 2.1. Môi trường cục bộ (*local environment*)

Môi trường cục bộ nằm dưới quyền điều khiển của người viết test. Ứng dụng có thể chạy trong JVM của JUnit/Spring TestContext, còn PostgreSQL có thể là một dịch vụ đã cài trên máy, container Docker hoặc database in-memory.

**Lợi ích:**

- Sửa code, chạy lại và debug ngay trong IDE.
- Tạo fixture nhỏ theo từng case, không phải xin quyền trên staging.
- Ít chịu ảnh hưởng bởi lịch triển khai hoặc tải của nhóm khác.
- Có thể chạy offline nếu các image/dependency đã được chuẩn bị và bài test không gọi hệ thống ngoài.

**Giới hạn:**

- Cấu hình máy cá nhân khác CI có thể gây lỗi “works on my machine”.
- Dịch vụ cài thủ công dễ khác phiên bản, credential, locale, timezone hoặc extension.
- Nếu dùng H2 để thay PostgreSQL, SQL dialect, locking, type mapping và migration có thể khác.
- Chạy broker/container đồng thời trên máy yếu sẽ tốn RAM, CPU và thời gian.

Môi trường cục bộ phù hợp nhất cho vòng phản hồi ngắn, nhất là khi dependency có cách khởi tạo **tái lập được** và không cần can thiệp thủ công.

### 2.2. Môi trường dựa trên container

Container đóng gói một tiến trình dịch vụ cùng image và cấu hình khởi chạy. Với integration test Java, **Testcontainers** cho phép JUnit tạo PostgreSQL, Kafka hoặc các dịch vụ khác theo vòng đời bài test; Docker Compose cũng có thể cung cấp stack phát triển.

**Lợi ích:**

- Dùng database/broker cùng họ và phiên bản tương thích production.
- Giảm phụ thuộc vào dịch vụ cài thủ công trên máy lập trình viên.
- Cho phép khởi tạo và hủy phụ thuộc theo test class hoặc CI job.
- Kiểm soát JDBC URL, port động, network và thông số khởi chạy.

**Giới hạn:**

- Cần container runtime tương thích trên máy chạy test/CI.
- Pull image, khởi động dịch vụ và chạy migration tốn thời gian.
- Container không tự bảo đảm cấu hình giống production về TLS, topology, storage, CPU hay network policy.
- Nếu chia sẻ container giữa nhiều bài test, cần chiến lược cô lập dữ liệu; container thật không ngăn test đè nhau.

**Container là cơ chế triển khai, không phải mức độ cô lập tuyệt đối.** Một PostgreSQL container được dùng chung bởi toàn bộ suite vẫn có thể gây va chạm nếu các test chia sẻ schema và dữ liệu.

### 2.3. Môi trường dùng chung (*shared environment*)

Môi trường dùng chung là môi trường nhiều người, nhánh hoặc pipeline cùng truy cập: staging, integration cluster, database test tập trung, broker chung hay provider sandbox do nhóm quản lý.

**Lợi ích:**

- Dùng lại hạ tầng đã vận hành; không phải tạo toàn bộ service cho mỗi lần test.
- Phù hợp để kiểm tra cấu hình triển khai, network, identity, service discovery và tích hợp xuyên nhiều nhóm.
- Có thể gần production hơn về topology hoặc thành phần vận hành so với bài test chạy trong một JVM.
- Hữu ích cho kiểm tra hợp đồng giữa service thuộc các team khác nhau.

**Giới hạn:**

- Team khác deploy hoặc thay dữ liệu có thể làm kết quả thay đổi.
- Khó chạy song song, rollback và tái hiện một lỗi riêng lẻ.
- Staging không chắc đang chứa đúng phiên bản của pull request.
- Phụ thuộc quyền truy cập, mạng, thời gian bảo trì và quota chung.

Khi dùng shared environment, cần có **quy tắc sở hữu dữ liệu và phiên bản triển khai**. Một bài test chạy trên staging mà không biết phiên bản code nào đã được deploy sẽ cho tín hiệu không đáng tin khi đánh giá chính pull request đó.

### 2.4. Môi trường tạm thời (*ephemeral environment*)

Môi trường tạm thời được tạo theo một vòng đời xác định: mỗi test suite, CI job, pull request hoặc một lần chạy pre-release. Nó có thể là nhóm Testcontainers, database/schema mới, namespace Kubernetes, hoặc cả stack service.

**Lợi ích:**

- Dễ gắn phiên bản ứng dụng với đúng commit/PR cần kiểm thử.
- Cô lập tốt hơn giữa các lượt chạy khi cả state và tài nguyên phụ trợ đều được tách biệt.
- Có thể tạo từ cấu hình hạ tầng dưới dạng mã, hủy khi xong để giảm dữ liệu tồn đọng.
- Giảm rủi ro một pipeline vô tình sửa dữ liệu của pipeline khác.

**Giới hạn:**

- Chi phí startup, provisioning, image pull và migration.
- Có thể cần quota hạ tầng, automation cleanup và quản lý secret động.
- Môi trường tạo nhiều nhưng thiếu giới hạn có thể gây chi phí cloud cao.
- Môi trường tạm thời vẫn có thể phụ thuộc broker hoặc sandbox **dùng chung**, nên không tự động cô lập end-to-end.

Ví dụ, một namespace mới cho mỗi PR nhưng vẫn dùng một topic Kafka chung và consumer group chung chưa thật sự cô lập. Độ cô lập phải được kiểm tra ở **từng tài nguyên có trạng thái**, không chỉ ở tên namespace.

## 3. Ma trận so sánh để chọn cấu hình

Các đánh giá dưới đây mang tính **tương đối**, giả sử cấu hình được quản lý phù hợp. Không có cấu hình nào tốt nhất cho mọi bài integration test.

| Tiêu chí | Cục bộ có dịch vụ cài sẵn | Container riêng cho test | Shared staging/integration | Stack tạm thời theo PR |
|---|---|---|---|---|
| Tốc độ bắt đầu khi đã chuẩn bị | Thường nhanh | Vừa; phụ thuộc image/startup | Nhanh nếu đang hoạt động | Có thể chậm do provisioning |
| Tái lập ở máy khác | Thấp nếu cài thủ công | Tốt khi cố định version/cấu hình | Phụ thuộc trạng thái dùng chung | Tốt khi cấu hình triển khai có version |
| Cô lập dữ liệu | Phải tự thiết kế | Tốt nếu scope tài nguyên riêng | Khó; cần namespace/key riêng | Tốt nếu mọi tài nguyên stateful được tách |
| Độ giống production | Phụ thuộc cách cài | Đúng engine, nhưng topology có thể khác | Có thể cao về topology | Có thể cao nếu dựng sát cấu hình triển khai |
| Chi phí tài nguyên trực tiếp | Máy cá nhân | Máy cá nhân hoặc CI runner | Hạ tầng vận hành thường trực | Provisioning + thời gian tồn tại |
| Khả năng kiểm deployment/network | Hạn chế | Hạn chế với ứng dụng chạy trong JVM | Tốt | Tốt nếu dựng full stack |
| Rủi ro tác động người khác | Thấp | Thấp nếu không dùng tài nguyên chung | Cao hơn | Thấp hơn nếu cô lập đầy đủ |
| Thích hợp làm PR gate | Có, khi tái lập được | Rất phù hợp cho test có dependency thật | Chỉ với dữ liệu/phiên bản kiểm soát tốt | Tốt cho một số luồng quan trọng, nhưng tốn thời gian |

Lựa chọn thực tế thường là **kết hợp**: phần lớn integration test chạy bằng Spring TestContext + Testcontainers trong CI, một nhóm nhỏ chạy trên stack tạm thời theo PR, và một số smoke/compatibility test chạy trên shared staging hoặc provider sandbox.

## 4. Quy trình chọn môi trường theo rủi ro

Thay vì bắt đầu bằng câu hỏi “có nên dùng Docker không?”, hãy đi theo trình tự:

1. **Nêu lỗi cần phát hiện.** Ví dụ: PostgreSQL không chấp nhận migration; consumer bỏ sót message; cấu hình triển khai sai.
2. **Đánh dấu ranh giới thật bắt buộc.** Cần cùng database engine? Cần socket HTTP? Cần broker hỗ trợ ack/retry? Cần nhiều service đã deploy?
3. **Xác định mức dữ liệu cần cô lập.** Một bảng, schema, database, topic, namespace, tenant hay toàn stack?
4. **Chọn vòng đời nhỏ nhất đủ dùng.** Mỗi test, mỗi test class, mỗi CI job hay mỗi PR?
5. **Ước lượng startup, chi phí và độ khó chẩn đoán.** Có bị lãng phí vì nhiều context/container khởi động lặp?
6. **Đặt tiêu chí hoàn tất.** Test có chạy độc lập, chạy lại và trong CI mà cho cùng kết quả không?

```mermaid
flowchart TD
    A["Loại lỗi tích hợp cần bắt"] --> B{"Phải xác minh cấu hình triển khai và network giữa nhiều service?"}
    B -- "Có" --> E["Stack tạm thời hoặc staging có kiểm soát"]
    B -- "Không" --> C{"Cần engine DB/broker hoặc giao thức mạng thật?"}
    C -- "Có" --> D["Testcontainers hoặc dịch vụ cục bộ tái lập được"]
    C -- "Không" --> F["Spring TestContext / slice test phù hợp"]
    D --> G["Cô lập dữ liệu, version, port và fixture"]
    E --> G
    F --> G
    G --> H["Đo tốc độ và độ ổn định trong CI"]
    H --> I{"Đạt mục tiêu với chi phí chấp nhận được?"}
    I -- "Chưa" --> A
    I -- "Rồi" --> J["Đưa vào nhịp chạy tương ứng"]
```

Bài kiểm thử có thể cần **nhiều môi trường qua các tầng**, không nhất thiết chọn đúng một. Unit test logic tính tiền chạy trong process, integration test DB chạy PostgreSQL container, còn test phối hợp đa service chạy trong môi trường PR tạm thời.

### 4.1. Ví dụ các quyết định cụ thể

| Mục tiêu | Quyết định thường hợp lý | Không cần thêm gì vào bài test này? |
|---|---|---|
| Xác minh repository, migration và unique constraint | PostgreSQL Testcontainers + Spring TestContext | Kafka, payment provider |
| Xác minh REST mapping và validation | Spring MVC slice/MockMvc, các collaborator được kiểm soát | Full stack Kubernetes |
| Xác minh HTTP client xử lý 429, 503, timeout | Client thật + HTTP stub chạy qua socket | Payment production |
| Xác minh publish, deserialize và retry | Broker thật trong container + producer/consumer thật | Inventory service triển khai nếu chỉ kiểm một consumer |
| Xác minh ingress, service discovery, ACL, TLS giữa nhiều service | Môi trường tạm thời có deployment/network gần đích | Hàng trăm input validation edge case |
| Xác minh provider sandbox còn tương thích contract | Shared sandbox có dữ liệu/quota/credential giới hạn | Mọi regression của business logic |

Không sử dụng provider production để test các kịch bản cố ý gây lỗi thanh toán hoặc tạo dữ liệu; dùng stub hoặc sandbox do nhà cung cấp công bố.

## 5. Ví dụ JUnit + Spring TestContext + PostgreSQL Testcontainers

Giả sử hệ thống Spring Boot có endpoint `POST /api/orders` nhận `customerId` và danh sách item, trả `201 Created` với `id`, sau đó ghi đơn vào PostgreSQL. Ta cần xác minh chuỗi **HTTP mapping → service → repository → database thật**.

Ứng dụng có thể chạy trong Spring TestContext, còn database được tạo tạm thời bằng Testcontainers. Đây là ví dụ cấu trúc test, giả định dự án đã có `OrderRepository`, migration, DTO/controller tương ứng và driver PostgreSQL.

Các dependency test tiêu biểu trong Gradle cho Spring Boot sử dụng JUnit Jupiter:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    // PostgreSQL JDBC driver cần có trên test runtime classpath.
}
```

Code:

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
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @BeforeEach
    void cleanDatabase() {
        // Phù hợp khi bảng orders không có khóa ngoại cần dọn trước.
        // Schema thật cần cleanup theo thứ tự phụ thuộc.
        orders.deleteAll();
    }

    @Test
    void createOrder_persistsThroughRealPostgres() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String request = """
            {
              "customerId": "%s",
              "items": [{"sku": "book-01", "quantity": 2}]
            }
            """.formatted(customerId);

        var result = mvc.perform(
                    post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        var persisted = orders.findById(UUID.fromString(id));
        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

**Điều đã được kiểm chứng:**

- `@SpringBootTest` khởi tạo Spring context và các bean thật tương ứng với cấu hình ứng dụng.
- `@AutoConfigureMockMvc` đi qua stack MVC trong cùng process; nó không mở port TCP của ứng dụng, nên chưa kiểm reverse proxy/TLS.
- `@Container` trên trường `static` tạo PostgreSQL cho vòng đời class theo JUnit integration của Testcontainers.
- `@DynamicPropertySource` cấp JDBC URL/username/password thực tế của container cho Spring.
- Bài test gửi JSON, nhận HTTP response và đọc dữ liệu đã ghi từ database, giúp phát hiện sai khác mapping hoặc persistence.

Trong Spring Boot 3.1+ có thể dùng `@ServiceConnection` cho các container được hỗ trợ để cấp connection details tự động, nhưng phải chọn cách cấu hình phù hợp với version và không trộn nhiều cơ chế dư thừa.

**Giới hạn:** test này chưa chứng minh cổng thanh toán hoặc broker hoạt động. Nếu ứng dụng cần các phụ thuộc ấy để khởi động, cấu hình test phải cung cấp adapter/stub phù hợp và giữ nguyên logic cần kiểm tra. Đừng vì test xanh mà kết luận toàn bộ luồng order đã được xác minh.

### 5.1. Một vấn đề tinh tế: vòng đời container và Spring context cache

Spring TestContext có thể cache application context giữa các lớp test có cấu hình tương thích. Trong khi đó, `@Container` trên field static thường gắn vòng đời container với **mỗi lớp test**. Nếu nhiều lớp vô tình chia sẻ context nhưng container của lớp trước đã dừng, datasource cached có thể vẫn trỏ tới host/port cũ và gây lỗi khó hiểu.

Những cách tổ chức an toàn:

- Dùng cùng một chiến lược vòng đời cho context và container, tránh cache context gắn với container đã bị stop.
- Có thể để một test class chứa các bài sử dụng một cấu hình PostgreSQL, với fixture riêng và cleanup rõ ràng.
- Nếu dùng container cấp suite hoặc singleton pattern, quản lý shutdown và dữ liệu cho toàn suite một cách có chủ đích; không đánh đồng nó với `@Container` theo class.
- Chỉ dùng `@DirtiesContext` khi thật sự cần bỏ context; lạm dụng nó làm tăng startup time.
- Không dùng Testcontainers reuse mode tùy tiện trên CI khi cần test có trạng thái sạch và khả năng tái lập.

Đo p95 thời gian chạy và lỗi phát sinh khi nhiều lớp chạy cùng nhau; test chạy riêng thành công chưa đủ để kết luận cache/lifecycle đúng.

## 6. Kết hợp PostgreSQL, broker và HTTP stub theo phạm vi test

Không nên mặc định khởi động tất cả dependency cho mọi bài test. Một bộ kiểm thử tích hợp có thể chia thành các nhóm sau:

```mermaid
flowchart TB
    A["Integration suite"] --> B["API + PostgreSQL"]
    A --> C["Messaging + broker"]
    A --> D["External HTTP contract"]
    A --> E["Deployment / E2E"]
    B --> B1["Spring context + Postgres container"]
    C --> C1["Producer/consumer + broker container"]
    D --> D1["HTTP client + WireMock/MockWebServer"]
    E --> E1["Ephemeral stack / controlled staging"]
```

### 6.1. Database thật ở test persistence

Dùng PostgreSQL (hoặc đúng engine hệ thống đang chạy) cho test migration, constraint, SQL query, locking, transaction, unique index và type mapping. Việc thay bằng H2 có thể tăng tốc, nhưng nếu rủi ro liên quan SQL dialect/transaction thì mức trung thực không đủ.

Cần thống nhất:

- Version image tương thích với version production, không dùng tag động khó kiểm soát.
- Migration thực sự được chạy trước assertion.
- Test không dùng chung dữ liệu ngoài phạm vi được cho phép.
- Container chạy trong network isolation hợp lý, credential chỉ dành cho test.
- Không khẳng định database “production-like” chỉ vì cùng tên engine nếu extension, collation hoặc isolation khác.

### 6.2. Broker thật ở test messaging

Khi cần xác minh publish/subscribe, serializer, consumer group, retry/ack hoặc xử lý duplicate, broker thật trong container có giá trị hơn gọi trực tiếp handler Java.

Một test messaging có thể:

1. Tạo order/test event với `eventId` và `correlationId` riêng.
2. Publish qua producer thật tới broker.
3. Chờ kết quả cuối ở database hoặc observable của consumer.
4. Xác nhận consumer không tạo side effect hai lần khi nhận duplicate.
5. Dọn dữ liệu và tài nguyên của test theo chính sách.

Với xử lý async, dùng polling có timeout hữu hạn thay vì sleep cố định:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(reservationRepository.existsByOrderId(orderId))
            .isTrue()
    );
```

`await()` là API của Awaitility, cần dependency tương ứng. Thời gian 15 giây chỉ minh họa, phải điều chỉnh dựa trên CI. Test async cũng nên log event ID, topic, consumer group và kết quả cuối để khoanh vùng khi timeout.

Nếu kiểm tra cơ chế outbox, cần assert rằng event không xuất hiện với transaction rollback và eventual delivery xảy ra sau commit. Broker trong container không tự giải quyết đồng bộ transaction giữa DB và messaging.

### 6.3. HTTP stub để kiểm soát hệ thống bên ngoài

Khi kiểm thử payment gateway, dùng HTTP client thật và stub chạy qua socket HTTP để kiểm:

- Request path, method, header, JSON body và idempotency key.
- Các response `200`, `400`, `429`, `503`, timeout, connection reset.
- Retry có giới hạn, không gây trạng thái thanh toán trùng.
- Body thiếu field/sai kiểu không được âm thầm coi là thanh toán thành công.

Mock ở tầng method của HTTP client có thể hữu ích cho unit test, nhưng không kiểm serializer, status mapping hay network timeout. Khi provider thật thay đổi contract, stub tự thân có thể vẫn xanh; bổ sung contract test hoặc sandbox test theo lịch và có giới hạn.

### 6.4. Khi nào cần dựng cả stack?

Một môi trường tạm thời gồm nhiều service thường đáng giá khi muốn kiểm tra:

- Ingress, TLS, service discovery và network policy.
- Cấu hình environment variable, secret/credential binding và health check.
- Tương thích version giữa producer và consumer đã triển khai.
- Luồng nghiệp vụ xuyên nhiều service mà chỉ test trong một JVM không tái hiện được.

Không dùng full-stack E2E để thay toàn bộ integration test lớp thấp. Một bài E2E lỗi có nhiều nguyên nhân hơn, tốn thời gian hơn và thường khó xác định field/method gây lỗi.

## 7. Fixture và cô lập dữ liệu: điều kiện để môi trường thật sự đáng tin

**Môi trường mới không đồng nghĩa dữ liệu sạch; môi trường dùng chung không đồng nghĩa chắc chắn flaky.** Kết quả phụ thuộc quy tắc tạo, dùng và dọn state.

Các kiểu state phải xem xét:

| Tài nguyên | Ví dụ va chạm | Cách cô lập |
|---|---|---|
| Database | Hai test cùng update `orderId=1` | Khóa riêng, schema/DB riêng, cleanup có thứ tự |
| Broker | Test B đọc message của test A | Topic/group riêng khi phù hợp, lọc correlation ID, quản lý offset |
| Cache | Key còn sót từ test trước | Prefix namespace theo test run hoặc cache riêng |
| Object storage | File trùng tên bị ghi đè | Bucket/prefix riêng, cleanup sau test |
| Search index | Dữ liệu index chậm/không đồng bộ | Index/alias riêng, polling trạng thái |
| External sandbox | Quota, account hoặc dữ liệu dùng chung | Tenant/test account riêng, dữ liệu định danh duy nhất |
| Đồng hồ hệ thống | Test so sánh timestamp phụ thuộc timezone | Inject `Clock` và cố định policy timezone khi thích hợp |

### 7.1. Chọn chiến lược reset đúng với transaction

**Rollback test transaction** thường nhanh và thuận tiện cho repository test chạy trong cùng transaction. Nhưng nó không luôn dọn được dữ liệu khi:

- HTTP request chạy qua server thật ở thread/transaction khác.
- Consumer Kafka hoặc tác vụ `@Async` commit độc lập.
- Service sử dụng transaction `REQUIRES_NEW`.
- Broker hoặc API ngoài đã nhận side effect.

Với các trường hợp trên, cần cleanup chủ động, schema/database riêng hoặc container riêng. Nếu mục tiêu là kiểm chứng hiệu ứng ở thời điểm **commit**, đừng để `@Transactional` trên test che khuất hành vi thực.

Ví dụ fixture có chủ đích:

```text
Given:
  customerId = unique UUID cho test hiện tại
  sku = "book-01"
  không có order mang correlationId X

When:
  POST /api/orders với quantity = 2

Then:
  HTTP 201; đúng một order thuộc correlationId X
  dữ liệu đã commit có quantity = 2
  event tương ứng (nếu thuộc mục tiêu) mang đúng correlationId X

Cleanup:
  xóa state do X sở hữu hoặc hủy database/schema riêng
```

Trong môi trường dùng chung, tránh `TRUNCATE` toàn bảng của service nếu có thể ảnh hưởng test hoặc người khác. Trong container riêng với schema kiểm thử đã kiểm soát, reset toàn bảng có thể phù hợp và nhanh hơn cleanup từng record.

### 7.2. Cô lập cấp nào là đủ?

Có ít nhất năm cấp phổ biến:

- **Khóa bản ghi:** mỗi test có ID riêng; nhanh nhưng không xử lý toàn bộ unique/shared resource.
- **Schema:** mỗi nhóm test có schema, migration và search path riêng; cần lưu ý extension và connection pool.
- **Database:** mỗi job dùng database riêng; cách ly data và quyền rõ ràng hơn.
- **Container/service:** mỗi job hoặc class dùng process riêng; tốn startup/RAM.
- **Full stack/namespace:** mỗi PR có ứng dụng và các resource tương ứng; đắt hơn nhưng kiểm deployment tốt.

Chọn cấp **nhỏ nhất đủ ngăn tương tác ngoài ý muốn**. Không nhất thiết cấp một broker/container riêng cho từng test nếu consumer group, topic hoặc event correlation đã tạo isolation đáng tin. Ngược lại, chỉ gắn UUID vào payload không đủ khi test cần thay đổi cấu hình topic chung.

## 8. Thiết kế môi trường dùng chung để giảm nhiễu

Shared staging vẫn có giá trị, đặc biệt cho các bài test liên quan hạ tầng/triển khai. Để kết quả đủ tin cậy, cần đặt quy ước rõ:

1. **Version:** xác định commit/tag của từng service đang được kiểm thử; tránh staging thay đổi giữa test run.
2. **Ownership:** có người/nhóm chịu trách nhiệm hạ tầng và lịch sử deploy; test biết nơi lấy log/metric.
3. **Dữ liệu:** tài khoản, tenant, namespace hoặc prefix riêng; cấm test xóa dữ liệu không thuộc phạm vi.
4. **Concurrency:** quyết định test nào có thể chạy song song, test nào cần khóa tài nguyên.
5. **External dependencies:** phân biệt lỗi do code và outage/quota của provider.
6. **Cleanup:** có thời hạn và cơ chế dọn dữ liệu orphan, subscription/topic/namespace phát sinh.
7. **Access:** test chỉ có quyền cần thiết; credential không hardcode, không nằm trong log.

Một chiến lược khả thi là giữ shared cluster cho network và các service hạ tầng, nhưng cấp database/schema và namespace riêng cho mỗi PR/test run. Nếu broker vẫn dùng chung, phải tạo cách ly ở topic/consumer group và quyền truy cập phù hợp. Nếu shared staging chỉ có một phiên bản deploy, tránh dùng kết quả của nó để kết luận một pull request chưa được deploy có hoạt động đúng hay không.

### 8.1. Nhận diện lỗi do môi trường và lỗi do ứng dụng

Khi integration test thất bại:

| Dấu hiệu | Giả thuyết cần kiểm tra |
|---|---|
| Chỉ fail ở staging sau lần deploy của team khác | Version drift hoặc dữ liệu dùng chung thay đổi |
| Chỉ fail trong CI song song | Va chạm fixture, port, topic, schema hoặc tài nguyên |
| Local xanh nhưng CI không kết nối được container | Docker/runtime, DNS, port mapping, network/runner |
| Thỉnh thoảng chờ consumer quá thời hạn | Broker tải cao, polling/timeout, offset/consumer group |
| Fail cùng lúc nhiều test không liên quan | Outage chung: DB, broker, network, image registry |
| Chỉ fail sau thay đổi migration | Schema/extension/version hoặc thứ tự migration khác nhau |

**Đừng tự động chạy lại đến khi test xanh.** Retry có thể che lỗi race condition thật. Nếu có cơ chế rerun để chẩn đoán, hãy lưu kết quả lần đầu, số lượt retry và nguyên nhân môi trường thay vì coi rerun xanh là test đã đáng tin.

## 9. Môi trường tạm thời trong CI: vòng đời và cách bảo đảm cleanup

Một môi trường PR thường đi qua các giai đoạn:

```mermaid
flowchart LR
    PR["PR/CI job bắt đầu"] --> A["Cấp namespace, network, secrets test"]
    A --> B["Deploy service + DB/broker phụ thuộc"]
    B --> C["Chạy migration + readiness"]
    C --> D["Seed fixture và integration tests"]
    D --> E["Thu log, trace, test report"]
    E --> F["Hủy tài nguyên trong finally/cleanup"]
```

Để tránh quá trình “tạm thời” thành tồn đọng lâu dài, cần:

- Gắn resource với ID của run/PR và **thời điểm hết hạn** khi hạ tầng hỗ trợ.
- Tạo/quản lý credential chỉ dành cho test; thu hồi và xóa cùng môi trường.
- Thực hiện cleanup cả khi test thất bại hoặc bị cancel.
- Có cơ chế dọn môi trường mồ côi khi pipeline bị ngắt trước khi cleanup.
- Giới hạn số stack chạy đồng thời, quota CPU/RAM/storage và log retention phù hợp.
- Thu log và artifact chẩn đoán **trước** khi hủy, tránh mất bằng chứng.
- Bảo đảm readiness thay vì `sleep(30)` cố định; có timeout có kiểm soát.
- Định nghĩa ai chịu trách nhiệm nếu provisioning/hủy thất bại.

Môi trường được hủy khi xong không nhất thiết rẻ hơn shared environment. Chi phí thực tế phụ thuộc số PR, thời gian dựng, tài nguyên cấp và thời gian tồn tại. Đo số phút job, tài nguyên và số lần thất bại do provisioning thay vì chọn theo cảm giác.

### 9.1. Hệ thống ngoài và secret trong môi trường tạm thời

Payment sandbox hoặc dịch vụ email thường vẫn là tài nguyên dùng chung ngay cả khi các service nội bộ có namespace riêng. Tránh để test gửi giao dịch thật hoặc email tới người dùng thật. Thay vào đó:

- Dùng HTTP stub cho test hồi quy nhiều case và lỗi có chủ đích.
- Dùng account sandbox theo nhóm/job với quota và dữ liệu test rõ.
- Không in token, password, dữ liệu cá nhân hoặc toàn bộ payment response vào log công khai.
- Không cấp credential production cho pipeline kiểm thử.
- Xác minh quyền DB/broker chỉ truy cập đúng tài nguyên test.

Khả năng tạo môi trường tạm thời **không** đồng nghĩa pipeline được phép thao tác tự do với phụ thuộc ngoài; phải kiểm tra mục tiêu và quyền thực tế của mỗi adapter.

## 10. Tối ưu tốc độ mà không đánh đổi khả năng phát hiện lỗi

Thời gian phản hồi là tổng của setup, khởi động ứng dụng, chạy assertion, chờ async và xử lý lỗi. Giảm một phần không cần thiết thường tốt hơn bỏ ranh giới đang cần kiểm tra.

```text
Tổng thời gian phản hồi hữu ích
  = cấp môi trường + khởi động dependency
  + migration/fixture + chạy test
  + thời gian chờ xử lý bất đồng bộ
  + thời gian phải rerun hoặc tìm nguyên nhân lỗi nhiễu
```

Các đòn bẩy thường dùng:

| Nút nghẽn | Cách điều chỉnh | Lưu ý |
|---|---|---|
| Image pull nhiều lần | Dùng cache image/registry phù hợp trong CI | Vẫn pin version, cập nhật bảo mật theo lịch |
| Nhiều Spring context | Thống nhất test configuration để tận dụng context cache | Không chia sẻ context đang trỏ vào container đã dừng |
| Nhiều database startup | Gom nhóm bài cùng nhu cầu DB hoặc quản lý container cấp suite | Phải có isolation cho dữ liệu |
| Seed quá lớn | Fixture tối thiểu theo từng case | Không bỏ qua constraint/hành vi cần kiểm |
| Polling/sleep dài | Chờ điều kiện cuối với timeout hữu hạn | Timeout đo theo CI, tránh flaky |
| Full-stack suite trùng lặp | Đưa edge case xuống test ở ranh giới gần nhất | Giữ một số end-to-end path quan trọng |
| CI runner thiếu tài nguyên | Điều chỉnh concurrency và CPU/RAM | Không chạy song song khi state còn dùng chung |
| Shared staging biến động | Cấp namespace/data riêng hoặc chuyển nhóm test sang ephemeral | Vẫn cần test deployment thực tế có chọn lọc |

Không nên bật reuse mode của Testcontainers như một tối ưu mặc định cho CI; cơ chế reuse có đặc tính vòng đời khác và có thể khiến trạng thái tồn đọng giữa test runs. Nếu chủ động tái sử dụng dependency, cần mô hình ownership, reset và version nhất quán.

## 11. Phân tầng chạy test theo mức môi trường

Một chiến lược CI minh họa:

| Tầng | Môi trường | Tần suất | Loại test phù hợp |
|---|---|---|---|
| **Phản hồi nhanh** | JVM cục bộ/CI runner, Spring slice test | Mỗi commit/PR | Validation, API mapping, logic, contract adapter |
| **Integration gate** | Spring TestContext + PostgreSQL/broker container khi cần | Mỗi PR | Migration, transaction, producer-consumer, lỗi dependency |
| **Integration mở rộng** | Stack tạm thời theo PR hoặc job | Với PR rủi ro cao / trước release | Cross-service flow, rollout config, network, compatibility |
| **Sandbox compatibility** | Provider sandbox dùng chung có kiểm soát | Theo lịch hoặc lúc contract thay đổi | API ngoài và thay đổi hợp đồng |
| **Deployment smoke** | Môi trường triển khai đích | Sau deploy | Sẵn sàng, kết nối, một vài luồng nghiệp vụ thiết yếu |

Đây là ví dụ phân tầng, không phải quy định mỗi dự án phải dùng đúng năm tầng. Một monolith có DB và vài API ngoài có thể chỉ cần Spring TestContext + Testcontainers cùng một nhóm contract test.

### 11.1. Phân nhóm bằng JUnit tags

JUnit Jupiter có thể gắn tag để cấu hình pipeline chọn đúng nhóm test:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class OrderRepositoryIntegrationTest {
    @Test
    void persistsOrderWithRealDatabase() {
        // Test với PostgreSQL Testcontainers.
    }
}

@Tag("external-contract")
class PaymentSandboxContractTest {
    @Test
    void acceptsDocumentedPaymentResponse() {
        // Chỉ chạy khi có sandbox credentials và quota hợp lệ.
    }
}
```

Tên tag không tự quyết định thời điểm chạy. Gradle/Maven và pipeline cần được cấu hình chọn/exclude tags theo từng job. Một số dự án còn tách source set cho integration tests, nhưng cách đó cũng cần cấu hình build rõ ràng.

### 11.2. Đo đúng chỉ số

Các chỉ số hữu ích:

- Thời gian khởi động dependency, migration, toàn suite theo p50/p95.
- Thời gian chờ cấp môi trường, số run thiếu tài nguyên.
- Số lần rerun và tỷ lệ thất bại không tái lập được.
- Tỷ lệ lỗi do fixture collision hoặc do shared dependency.
- Thời gian người phát triển tìm nguyên nhân khi integration test đỏ.
- Số lỗi tương tác phát hiện ở PR so với lỗi chỉ tìm thấy sau deploy.
- Chi phí môi trường tạm thời theo run nếu có hạ tầng tính phí.

Không đặt các con số như “toàn suite phải dưới 2 phút” làm chuẩn tuyệt đối. Ngưỡng phù hợp phụ thuộc hệ thống, mức rủi ro và thời gian phát triển kỳ vọng.

## 12. Tình huống ra quyết định: mở rộng dịch vụ đặt hàng

Giả sử nhóm phát triển ba tính năng mới:

**Tình huống A — Kiểm tra giới hạn số lượng đơn**

Luật: `quantity` phải là số dương, API không được ghi order nếu sai. Một số test thuần validation có thể chạy rất nhanh qua MVC slice. Với case cần chứng minh constraint của PostgreSQL chặn dữ liệu không hợp lệ từ cả API và batch, dùng PostgreSQL Testcontainers. Không cần staging hay broker cho từng test input.

**Tình huống B — Đơn đã commit phải được publish lên broker**

Luật: không được phát event cho transaction rollback, và event đã commit phải cuối cùng đến consumer. Cần PostgreSQL cùng cơ chế outbox thực, broker tương thích và consumer/producer thật trong bài tích hợp chuyên biệt. Có thể dùng container chạy trên CI runner, cô lập event ID và chờ trạng thái cuối. Shared staging chỉ nên bổ sung kiểm topology nếu đường triển khai là rủi ro riêng.

**Tình huống C — Sau deploy, Inventory service không kết nối được Order service**

Rủi ro nằm ở service discovery, network policy, environment variables hoặc TLS. Test chỉ chạy hai service trong một Spring context không đủ. Dùng ephemeral stack có cấu hình triển khai và network gần môi trường đích hoặc shared integration cluster kiểm soát version; thu log networking và xác minh một luồng đã deploy.

| Tình huống | Chọn môi trường chính | Vì sao |
|---|---|---|
| A — Validation + DB constraint | Spring TestContext; PostgreSQL Testcontainers cho constraint | Giữ feedback nhanh, vẫn kiểm engine thật ở ranh giới DB |
| B — Transaction + broker | PostgreSQL/broker container riêng theo job hoặc class | Kiểm tương tác publish/consume và cô lập state |
| C — Sai kết nối sau deploy | Ephemeral multi-service stack hoặc staging kiểm soát | Cần xác minh network/deployment configuration |

## 13. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi môi trường container luôn giống production | Bỏ sót TLS, network policy, resource limits | Liệt kê các chiều fidelity cần kiểm và test triển khai riêng |
| Chạy mọi integration test trên staging chung | Flaky, khó tái lập và sai version | Testcontainers cho ranh giới cục bộ; tách dữ liệu/namespace khi dùng staging |
| Dùng H2 thay PostgreSQL ở test migration/constraint | Bỏ sót SQL dialect hoặc transaction behavior | Dùng PostgreSQL thật qua container |
| Tạo database mới nhưng chia sẻ broker topic/group | Event của test khác gây nhiễu | Cô lập tất cả stateful dependencies liên quan |
| Đặt `@Transactional` trên mọi test và tin rollback dọn hết | Side effect ở thread khác, broker, HTTP vẫn tồn tại | Kiểm commit thực, cleanup hoặc tách resource |
| Dùng một context cached trỏ vào container đã stop | CI fail không ổn định theo thứ tự lớp | Đồng bộ vòng đời context/container và chiến lược cache |
| Reuse container không reset state | Test có thể phụ thuộc lần chạy trước | Cô lập fixture, reset hoặc dùng môi trường mới |
| Đợi service bằng `Thread.sleep` cố định | Startup thay đổi, test flaky | Health/readiness + bounded polling |
| Không dọn ephemeral env khi pipeline fail | Tốn tài nguyên, lộ secret test tồn đọng | Cleanup trong mọi nhánh kết thúc + TTL/janitor |
| Dùng chung sandbox provider cho mọi negative test | Quota và side effect ngoài ý muốn | Stub HTTP cho regression; sandbox test được giới hạn |
| Khi test đỏ chỉ rerun cho xanh | Che giấu race và data collision | Ghi nhận lần fail đầu, xác minh nguyên nhân |

## 14. Bài thực hành: thiết kế ma trận môi trường

**Bối cảnh:** dịch vụ `Checkout` xử lý ba khả năng: tạo đơn trong PostgreSQL, gọi Payment HTTP, gửi `OrderCreated` cho Inventory qua broker. Hiện tại các unit test đều xanh; CI bị chậm và đôi khi thất bại khi hai nhánh cùng chạy.

### Yêu cầu

Thiết kế môi trường và test cho năm trường hợp:

1. API từ chối `quantity = -1` và không ghi DB.
2. Câu SQL tạo đơn chạy đúng trên PostgreSQL thật.
3. Payment API trả `503` khiến service retry trong giới hạn.
4. Consumer nhận cùng event hai lần nhưng chỉ ghi một reservation.
5. Sau khi deploy, Inventory service có thể kết nối broker và xử lý một đơn thành công.

Một phương án tham khảo:

| Case | Môi trường | Dependency thật | Cô lập/quan sát |
|---|---|---|---|
| 1 | Local/CI Spring MVC test; thêm DB integration nếu cần assert persistence | MVC; DB tùy mục tiêu | Assert HTTP 4xx; không có order của request ID |
| 2 | PostgreSQL Testcontainers | Engine DB, migration, repository | Database riêng theo suite hoặc fixture được reset |
| 3 | Spring HTTP client + WireMock | Giao thức HTTP client/stub | Stub theo test, verify call/retry count |
| 4 | Broker container + consumer và DB phù hợp | Broker, serializer, consumer | `eventId` duy nhất, assert chỉ một side effect cuối |
| 5 | Ephemeral deployed stack hoặc staging có version cố định | Các service, broker, network/config | Test account/namespace, correlation ID, readiness/logs |

**Mở rộng:** giả sử case 4 chỉ thất bại khi hai CI job chạy song song. Hãy kiểm tra broker group/topic, event ID và database key trước khi tăng timeout. Nếu nguyên nhân là consumer group chung, tăng timeout có thể chỉ làm test đỏ muộn hơn; cần giải quyết đúng tài nguyên bị chia sẻ.

### Mẫu quyết định môi trường để đưa vào mô tả test

```text
Tên: OrderCreated được consumer xử lý đúng một lần
Lỗi cần bắt: duplicate delivery gây hai reservation
Ranh giới thật: producer -> broker -> consumer -> inventory DB
Môi trường: broker + DB container trên CI runner
Vòng đời: theo test suite/job
Isolation: eventId/orderId duy nhất, state reset có kiểm soát
Fixture: order hợp lệ; duplicate event cùng eventId
Assertion: một reservation; consumer không ghi trùng
Timeout: hữu hạn, theo kết quả đo CI
Cleanup: xóa tài nguyên/state do test sở hữu
Chẩn đoán: eventId, correlationId, consumer group, DB state
```

Tài liệu quyết định ngắn như vậy giúp người bảo trì hiểu **tại sao phải khởi động một dependency thật** và điều kiện nào sẽ làm test mất giá trị.

## 15. Checklist trước khi chốt môi trường integration test

- [ ] Đã xác định ranh giới tích hợp và loại lỗi cần phát hiện.
- [ ] Đã phân biệt nơi chạy (cục bộ), cơ chế đóng gói (container), quyền sở hữu (dùng chung) và vòng đời (tạm thời).
- [ ] Chỉ chạy phụ thuộc thật cần thiết cho assertion; những ranh giới quan trọng vẫn được kiểm thật.
- [ ] Engine/version/schema migration và cấu hình có độ tương thích phù hợp với môi trường đích.
- [ ] Biết chính xác những tài nguyên stateful nào dùng riêng, những tài nguyên nào còn dùng chung.
- [ ] Fixture, transaction, commit/rollback và cleanup bảo đảm test chạy độc lập.
- [ ] Spring TestContext cache không dùng lại kết nối tới container đã dừng.
- [ ] Bài test bất đồng bộ có bounded waiting và dữ liệu nhận diện riêng.
- [ ] Môi trường dùng chung có version, owner và chính sách dữ liệu rõ ràng.
- [ ] Ephemeral environment có readiness, artifact collection và cleanup kể cả khi CI lỗi.
- [ ] External API được kiểm bằng stub hoặc sandbox đúng mục tiêu, không dùng dữ liệu/credential production.
- [ ] Đã đo tốc độ CI, flaky rate, thời gian chẩn đoán và chi phí hạ tầng để quyết định nhịp chạy phù hợp.

## Kết luận

Chọn môi trường integration test không phải chọn duy nhất giữa **cục bộ, container, dùng chung hoặc tạm thời**. Đây là bốn đặc tính có thể kết hợp: vị trí chạy, cơ chế đóng gói, quyền chia sẻ và vòng đời. Cách chọn hiệu quả bắt đầu từ **lỗi cần phát hiện**, dùng dependency thật tại đúng ranh giới, cô lập mọi state quan trọng và xác minh hành vi có thể quan sát được. Spring TestContext, JUnit và Testcontainers thường tạo nền tảng kiểm thử API–service–database–messaging tái lập được; môi trường shared/ephemeral bổ sung khả năng kiểm tra deployment, network và phối hợp nhiều service. Khi thiết kế fixture, transaction, cleanup và CI ngay từ đầu, bộ test sẽ vừa đủ trung thực, vừa nhanh, vừa đáng tin để bảo trì lâu dài.
