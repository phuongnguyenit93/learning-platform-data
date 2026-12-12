# Tích hợp trong cùng tiến trình và tích hợp qua mạng

## 1. Vì sao cần phân biệt hai kiểu tích hợp?

Trong kiểm thử tích hợp (*integration testing*), điều cần xác minh không chỉ là một hàm trả về đúng giá trị mà còn là **các thành phần thực sự phối hợp đúng với nhau**: API chuyển yêu cầu cho service, service thực thi nghiệp vụ và lưu dữ liệu, ứng dụng gọi dịch vụ ngoài hoặc phát/nhận thông điệp. Hai cách tổ chức phổ biến là:

- **Tích hợp trong cùng tiến trình (*in-process integration*)**: các thành phần đang kiểm thử chạy trong cùng một tiến trình ứng dụng; test gọi phương thức Java hoặc dùng một cơ chế mô phỏng request ở tầng framework.
- **Tích hợp qua mạng (*over-the-network integration*)**: ít nhất một ranh giới giữa các thành phần được đi qua bằng kết nối mạng thực, chẳng hạn HTTP qua TCP, gRPC, kết nối PostgreSQL hoặc giao tiếp với broker.

Phân biệt này quan trọng đối với module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: ta cần chọn đúng mức kiểm thử để đánh giá tương tác giữa **API, service, database, messaging và phụ thuộc bên ngoài**, đồng thời vẫn tạo được bộ test JUnit/Spring TestContext/Testcontainers ổn định trên CI.

Sau bài này, người học có thể:

1. Nhận diện ranh giới tiến trình, ranh giới mạng và những lỗi mà mỗi mức kiểm thử có thể phát hiện.
2. Phân biệt gọi trực tiếp Spring bean, `MockMvc` và HTTP đến server đang chạy trên một cổng thật.
3. Viết test tích hợp với database thật bằng Testcontainers, sử dụng fixture và transaction đúng ngữ cảnh.
4. Chọn cách kiểm thử API, service ngoài và messaging dựa vào rủi ro; xử lý cô lập dữ liệu và tính bất đồng bộ.
5. Thiết kế bộ test có thể chạy lặp lại trên máy cá nhân và CI.

## 2. Ranh giới tích hợp nằm ở đâu?

Một hệ thống thường có nhiều ranh giới đồng thời:

```mermaid
flowchart LR
    T["JUnit test"] -->|"Gọi Java trực tiếp"| S["OrderService"]
    S -->|"Gọi bean trực tiếp"| R["OrderRepository"]
    R -->|"JDBC qua TCP"| DB[("PostgreSQL Testcontainer")]
    H["HTTP client trong test"] -->|"HTTP tới cổng ngẫu nhiên"| A["Spring Boot HTTP server"]
    A -->|"Spring MVC / DI"| S
    S -->|"HTTP hoặc messaging qua mạng"| E["Dịch vụ ngoài / broker"]
```

Ở sơ đồ trên, `OrderService` và `OrderRepository` có thể cùng chạy trong một JVM, nhưng truy cập PostgreSQL bằng JDBC vẫn đi qua mạng. Tương tự, một HTTP client và server chạy trên cùng máy, cùng JVM hoặc cùng host vẫn đi qua **giao thức mạng** nếu client kết nối tới cổng TCP thực. Vì thế, “test trong cùng tiến trình” không đồng nghĩa “không có kết nối mạng nào”; cách gọi này mô tả **ranh giới chính của thành phần đang được kiểm thử**.

Hãy phân biệt thêm ba khái niệm dễ nhầm:

| Cách chạy | Đường đi của lời gọi | Có kiểm thử TCP/HTTP thực không? | Điểm mạnh và giới hạn |
|---|---|---|---|
| Gọi trực tiếp Spring bean | Test → service → repository | Không ở lời gọi test → service; repository vẫn có thể kết nối DB qua TCP | Nhanh, dễ định vị lỗi nghiệp vụ và persistence; không kiểm thử định tuyến hay HTTP serialization. |
| `MockMvc` với Spring MVC | Test → `DispatcherServlet` giả lập request → controller → service | Không mở socket HTTP thật | Kiểm tra routing, filter, validation, JSON và HTTP status trong MVC; không phát hiện lỗi socket, proxy hoặc server network config. |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | HTTP client → socket → embedded server → controller → service | Có, thường là HTTP trên `localhost` | Kiểm thử toàn bộ đường HTTP ở mức ứng dụng; chậm hơn và cần quản lý cổng, tài nguyên, trạng thái. |
| Hai service hoặc service và broker chạy độc lập | Client → mạng → service/broker → thành phần nhận | Có | Bộc lộ lỗi giao thức, cấu hình mạng, timeout và tính bất đồng bộ; chi phí vận hành cao hơn. |

Độ rộng tích hợp và việc sử dụng mạng là **hai trục khác nhau**. Một test chỉ dùng service với repository nhưng kết nối PostgreSQL thật có phạm vi nghiệp vụ hẹp, song vẫn phụ thuộc mạng tới DB. Một test `MockMvc` có thể đi qua nhiều lớp ứng dụng nhưng không kiểm tra socket HTTP. Không nên dùng “integration test” làm nhãn thay thế cho mô tả ranh giới thực tế.

## 3. Kiểm thử tích hợp trong cùng tiến trình

### 3.1. Mục đích và điểm quan sát

Tình huống điển hình là `OrderService` dùng `OrderRepository` để lưu đơn hàng. Test khởi tạo Spring `ApplicationContext`, tiêm các bean thật và gọi service trực tiếp. Các phần có thể được xác minh gồm:

- Spring Dependency Injection và cấu hình bean có hoạt động đúng không.
- Service có phối hợp repository và áp dụng transaction theo đúng quy tắc không.
- Entity mapping, truy vấn, constraint và migration có tương thích với database thật không.
- Khi dữ liệu không hợp lệ, transaction có rollback và không để lại trạng thái dở dang không.

Đây là mức phù hợp khi rủi ro chính nằm ở phối hợp giữa các lớp hoặc cấu trúc dữ liệu, còn HTTP transport không phải mục tiêu của bài kiểm thử. Nếu chỉ mock repository rồi kiểm tra service có gọi `save()`, test mới chứng minh tương tác với mock; nó không chứng minh câu lệnh SQL, mapping hoặc constraint thực chạy được.

### 3.2. Ví dụ JUnit 5 + Spring TestContext + PostgreSQL Testcontainers

Giả sử ứng dụng Spring Boot có `OrderService.createOrder(requestId, sku, quantity)`, entity `Order` và `OrderRepository`. Ta muốn chứng minh service tạo một bản ghi PostgreSQL thực. Ví dụ dưới đây minh họa **một test tích hợp với schema/migration của ứng dụng**; cần thay tên lớp và field theo dự án.

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
class OrderServiceIntegrationTest {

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

    @Autowired OrderService orderService;
    @Autowired OrderRepository orderRepository;
    @Autowired EntityManager entityManager;

    @Test
    @Transactional
    void taoDonHang_phaiLuuXuốngDatabase() {
        String requestId = "it-" + UUID.randomUUID();

        Order created = orderService.createOrder(requestId, "SKU-42", 2);
        entityManager.flush();
        entityManager.clear(); // Đọc lại từ DB, tránh lấy entity đang cache.

        Order stored = orderRepository.findById(created.getId())
            .orElseThrow();
        assertThat(stored.getRequestId()).isEqualTo(requestId);
        assertThat(stored.getQuantity()).isEqualTo(2);
    }
}
```

**Điểm cần hiểu trong đoạn code:**

1. `@SpringBootTest` nạp context Spring với các bean thật. `@Autowired` sử dụng `OrderService`, `OrderRepository` và `EntityManager` của ứng dụng.
2. `@Testcontainers` cùng `@Container` khởi động PostgreSQL trong container; `@DynamicPropertySource` kết nối datasource đến cổng thực do Testcontainers cấp phát.
3. `flush()` đẩy SQL xuống DB và `clear()` xóa persistence context cấp một, giúp việc `findById()` thực hiện đọc lại dữ liệu thay vì chỉ lấy entity đã quản lý.
4. Với cách gọi đồng bộ cùng luồng và propagation mặc định `REQUIRED`, `@Transactional` trên test thường khiến thay đổi DB rollback khi test kết thúc. Quy tắc này **không áp dụng** cho giao dịch được mở ở một luồng, tiến trình hoặc kết nối khác; `REQUIRES_NEW` cũng có thể commit độc lập.
5. Test trên giả định cấu hình migration (ví dụ Flyway hoặc Liquibase) và schema ứng dụng đã chạy trong môi trường test. Nếu dùng `@DataJpaTest`, cần kiểm tra cấu hình auto-replace database để tránh vô tình kiểm thử H2 thay PostgreSQL.

Có thể giảm phạm vi context bằng `@DataJpaTest` khi chỉ cần JPA, hoặc dùng `@SpringBootTest` khi logic nằm ở nhiều bean. Quy tắc lựa chọn là **nạp đủ các thành phần thật để kiểm tra tương tác đang được quan tâm**, không nhất thiết luôn nạp toàn bộ hệ thống.

### 3.3. Dùng MockMvc khi muốn kiểm tra hợp đồng API mà chưa cần socket

Với ứng dụng Spring MVC, `MockMvc` thực thi chuỗi request qua `DispatcherServlet` trong tiến trình test, hữu ích để kiểm tra:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerIntegrationTest {
    @Autowired MockMvc mvc;

    @Test
    void taoDonHang_traVe201VaJsonHopLe() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-order-001","sku":"SKU-42","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.requestId").value("it-order-001"));
    }
}
```

Đoạn code giả định controller trả về HTTP 201 và response có `requestId`. Trong dự án thật phải bố trí dữ liệu riêng cho mỗi test (chẳng hạn dùng UUID) và cấu hình cleanup phù hợp. `@WebMvcTest` là lựa chọn hẹp hơn cho lớp web, thường thay service bằng mock; nó không chứng minh rằng service và database phối hợp đúng. `MockMvc` có thể kiểm thử mapping, validation, filter và JSON của Spring MVC, nhưng không chứng minh khả năng bind port, mở TCP socket hay xử lý proxy/TLS.

## 4. Kiểm thử tích hợp qua mạng

### 4.1. Những điều có thể hỏng ở ranh giới mạng

Khi lời gọi đi qua network, chương trình phải chuyển đổi dữ liệu qua giao thức và đối mặt với các lỗi mà test gọi Java trực tiếp khó phát hiện:

- **Kết nối:** DNS, địa chỉ host/port, server chưa ready, đóng kết nối và timeout.
- **Giao thức:** HTTP method, path, status, header, content type, JSON serialization, version schema hoặc gRPC contract.
- **Bảo mật:** token, cookie, TLS, phân quyền và header truyền qua proxy.
- **Tính phân tán:** retry, duplicate request, idempotency, thứ tự sự kiện, độ trễ và xử lý bất đồng bộ.
- **Vận hành:** cấu hình môi trường, resource limit, health check, lifecycle của container/broker và vấn đề chạy song song trên CI.

Không phải test qua mạng nào cũng cần gọi Internet công cộng. Đối với CI, nên ưu tiên hệ thống phụ thuộc có thể kiểm soát: ứng dụng chạy trên cổng ngẫu nhiên, PostgreSQL/Kafka/RabbitMQ trong Testcontainers, hoặc HTTP stub server chạy cục bộ. Test gọi dịch vụ đối tác thật thường phù hợp hơn với môi trường sandbox/kiểm tra smoke riêng vì dữ liệu và độ sẵn sàng nằm ngoài quyền kiểm soát của bộ test.

### 4.2. Ví dụ gọi API qua cổng HTTP thực

Để xác minh rằng API được phục vụ bởi HTTP server thật, Spring Boot có thể mở cổng ngẫu nhiên trong test. Ví dụ sau giả định endpoint `POST /api/orders` trả `201 Created` và `GET /api/orders/{id}` trả đơn hàng đã tạo.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHttpIntegrationTest {

    @Autowired TestRestTemplate http;

    @Test
    void taoVaDocDonHang_quaHttpThuc() {
        String requestId = "it-" + UUID.randomUUID();
        var request = new CreateOrderRequest(requestId, "SKU-42", 2);

        ResponseEntity<OrderResponse> created =
            http.postForEntity("/api/orders", request, OrderResponse.class);

        assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(created.getBody()).isNotNull();

        ResponseEntity<OrderResponse> loaded = http.getForEntity(
            "/api/orders/{id}",
            OrderResponse.class,
            created.getBody().id()
        );

        assertThat(loaded.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(loaded.getBody()).isNotNull();
        assertThat(loaded.getBody().requestId()).isEqualTo(requestId);
    }

    record CreateOrderRequest(String requestId, String sku, int quantity) {}
    record OrderResponse(Long id, String requestId, String sku, int quantity) {}
}
```

`TestRestTemplate` được Spring Boot cấp cho test `RANDOM_PORT` và tự dùng base URL của server. HTTP client chuyển request thành JSON, gửi qua TCP, server giải mã request, gọi controller/service, rồi trả response qua socket. Đó là phần đường đi mà gọi trực tiếp service hoặc `MockMvc` không kiểm thử được.

**Lưu ý về tính tái lập:** nếu ứng dụng cần DB, hãy kết nối PostgreSQL Testcontainers bằng `@DynamicPropertySource` như ví dụ ở mục 3.2 (hoặc fixture cấu hình chung). Không dùng dữ liệu cố định giữa các lần chạy; sau test phải dọn bản ghi đã tạo bằng lệnh xóa/fixture phù hợp. `@Transactional` đặt trên test HTTP **không rollback** transaction của request: test client và HTTP server xử lý ở các luồng khác nhau. Nếu endpoint cần xác thực, test phải gửi token/header thực theo cấu hình test và kiểm tra cả trường hợp bị từ chối.

### 4.3. Khi ứng dụng gọi HTTP service bên ngoài

Giả sử `OrderService` gọi dịch vụ vận chuyển để lấy phí ship. Cần kiểm tra hai phía của HTTP client: request mà ứng dụng thực sự gửi đi và cách nó phản ứng với response. Một HTTP stub server như WireMock hoặc MockWebServer chạy trên cổng cục bộ giúp tạo các tình huống có kiểm soát:

1. Khởi động stub server trên cổng ngẫu nhiên; truyền base URL vào cấu hình Spring client **trước khi context tạo client**.
2. Cấu hình `POST /shipping/quote` trả HTTP 200 và JSON hợp lệ; thực hiện hành động tạo đơn trong ứng dụng.
3. Xác minh stub đã nhận đúng method, path, header và nội dung (mã hàng, địa chỉ, correlation ID); xác minh phí ship được ghi vào đơn.
4. Lặp lại với HTTP 400/500, response thiếu field, kết nối bị ngắt hoặc phản hồi chậm hơn timeout; xác minh lỗi được chuyển thành kết quả nghiệp vụ và retry đúng chính sách.
5. Nếu có retry, xác minh số lần gọi và idempotency, tránh tạo nhiều tác dụng phụ ngoài ý muốn.

Stub HTTP kiểm tra **giao thức và cách ứng dụng sử dụng client qua mạng**, nhưng không chứng minh hệ thống đối tác thật hoạt động đúng. Có thể bổ sung contract test để kiểm tra schema tương thích giữa provider/consumer, cùng một số smoke test với sandbox nếu cần.

### 4.4. Khi tích hợp messaging hoặc event-driven

Tích hợp Kafka/RabbitMQ khác HTTP đồng bộ: producer gửi thông điệp rồi consumer xử lý sau. Test nên dùng broker thật bằng Testcontainers khi rủi ro nằm ở serialization, topic/routing key, acknowledgement, consumer group hoặc retry. Quy trình khuyến nghị:

- Tạo topic/queue và consumer group được cô lập; nạp fixture vào DB trước khi phát thông điệp.
- Gửi một message với `eventId` riêng; xác minh các trường payload, header, routing và kết quả cuối tại DB hoặc output topic.
- Chờ **điều kiện quan sát được** thay vì `Thread.sleep(...)`. Ví dụ dùng Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(orderRepository.findByEventId(eventId)).isPresent()
    );
```

- Kiểm tra message trùng lặp (xử lý idempotent), lỗi tạm thời và retry/backoff, message không xử lý được chuyển sang dead-letter queue (nếu kiến trúc có DLQ).
- Giới hạn thời gian chờ có lý do và cung cấp log đủ truy vết khi timeout; không giả định thứ tự tuyệt đối nếu broker/consumer cho phép xử lý song song.

Ví dụ Awaitility cần các import tương ứng và giả định repository có `findByEventId`; đây là đoạn minh họa cho chiến lược chờ kết quả sau xử lý bất đồng bộ.

## 5. Chọn kiểu test theo rủi ro cần bắt

| Câu hỏi cần trả lời | Cách kiểm thử ưu tiên | Lý do |
|---|---|---|
| Service có ghi dữ liệu đúng loại cột, constraint và transaction không? | Service + repository thật + PostgreSQL Testcontainers | Có SQL/schema thực mà không cần vòng HTTP. |
| Request JSON sai có bị validation từ chối với HTTP 400 không? | `MockMvc` hoặc HTTP `RANDOM_PORT` | Kiểm tra mapping, validation và response contract. |
| Server có nhận được request qua HTTP socket với header/token thực không? | `RANDOM_PORT` + HTTP client | Kiểm tra transport và server configuration. |
| Client có gửi request đúng và xử lý timeout/5xx ra sao? | Ứng dụng + local HTTP stub server | Kiểm soát các kịch bản lỗi ở ranh giới HTTP ngoài. |
| Producer/consumer có tương tác đúng với broker không? | Testcontainers broker + test publish/consume | Có giao thức, serializer, subscription, acknowledgement thật. |
| Nhiều service triển khai có phối hợp đúng trong môi trường gần production không? | Test môi trường tích hợp/staging, container hóa các service | Kiểm tra thêm config liên dịch vụ; chi phí và độ biến thiên lớn hơn. |

**Nguyên tắc:** bắt đầu bằng test nhỏ nhất có thể chứng minh rủi ro cần bảo vệ; bổ sung một số test đi qua network cho những ranh giới có giá trị thực. Chạy mọi kịch bản thông qua toàn bộ hệ thống thường khiến test chậm, khó tìm nguyên nhân và nhạy với lỗi hạ tầng.

## 6. Fixture, transaction và cô lập dữ liệu

Test tích hợp dễ phát sinh lỗi ngẫu nhiên khi phụ thuộc dữ liệu chung. Một bộ test tốt cần quy định rõ **đầu vào, trạng thái mong đợi, dọn dẹp và quyền sở hữu tài nguyên**.

| Vấn đề | Cách xử lý | Điều cần tránh |
|---|---|---|
| Tạo dữ liệu đầu vào | Fixture/builder tạo order, user và inventory tối thiểu; giá trị nhận diện riêng bằng UUID | Phụ thuộc bản ghi thủ công có sẵn hoặc thứ tự test. |
| Transaction cùng luồng | Dùng `@Transactional` rollback nếu service tham gia cùng transaction test | Cho rằng rollback bao phủ `REQUIRES_NEW`, thread async hay HTTP server. |
| Transaction qua mạng | Xóa bản ghi bằng API quản trị test/SQL cleanup có kiểm soát, hoặc dùng schema/database riêng | Gắn `@Transactional` lên test HTTP và tưởng DB đã sạch. |
| Chạy song song | Schema/container/topic/consumer group riêng theo suite hoặc khóa tài nguyên tranh chấp | Dùng chung khóa chính, topic và consumer group dẫn đến lấy nhầm dữ liệu. |
| Context và container | Tái sử dụng Spring context và container trong phạm vi hợp lý; reset trạng thái theo bài | Dùng `@DirtiesContext` cho mọi test làm tăng thời gian khởi động. |
| Thời gian và bất đồng bộ | Đồng hồ giả lập ở logic thuần khi phù hợp, Awaitility với deadline cho consumer | `sleep` cố định hoặc assert kết quả trước khi consumer hoàn thành. |
| Ngoại lệ và lỗi network | Fixture tạo được 4xx/5xx/timeout có kiểm soát, retry tối đa hữu hạn | Gọi trực tiếp dịch vụ công cộng trong toàn bộ pipeline. |

**Ba tình huống transaction quan trọng:**

1. **Test gọi service đồng bộ trong cùng luồng:** Spring TestContext mở transaction test, service dùng propagation `REQUIRED`; rollback cuối test thường dọn dữ liệu thành công.
2. **Test gọi HTTP server chạy ở cổng thật:** controller xử lý request trên luồng server và transaction của server độc lập với client; cần cleanup được thiết kế rõ ràng.
3. **Test phát sự kiện rồi consumer xử lý ở luồng khác:** transaction của consumer độc lập với transaction test; chỉ kiểm tra khi dữ liệu đã commit và consumer đã quan sát được, sau đó dọn cả DB lẫn trạng thái broker nếu cần.

Khi test kiểm tra hành vi commit thật, rollback mặc định có thể làm che lỗi xảy ra lúc commit, ví dụ constraint deferred hoặc trigger. Khi đó nên cho giao dịch hoàn tất thực sự và làm cleanup bằng cơ chế riêng; đồng thời tránh test nhận pass chỉ vì đối tượng còn nằm trong first-level cache.

## 7. Chạy ổn định trên CI

Một test đáng tin cậy phải cho kết quả như nhau khi chạy đơn lẻ, chạy cả suite và chạy lặp lại. Checklist thực hành:

1. **Phụ thuộc sẵn sàng:** CI runner có Docker/Testcontainers hoặc dịch vụ test được cấp phát; container khởi động và ready theo health/wait strategy trước khi test gửi request.
2. **Cấu hình động:** dùng cổng ngẫu nhiên và địa chỉ do container cung cấp; không hard-code `localhost:5432`, trừ khi môi trường thật sự bảo đảm cổng ấy.
3. **Schema đúng production:** chạy migration thật, nạp seed nhỏ nhất; hạn chế thay DB production bằng H2 nếu đang kiểm tra SQL, transaction hoặc kiểu dữ liệu đặc thù PostgreSQL.
4. **Thời gian có giới hạn:** đặt connection timeout, read timeout, test timeout và Awaitility deadline; log nguyên nhân để phân biệt kết nối không thành công với assertion lỗi.
5. **Dữ liệu độc lập:** test không phụ thuộc thứ tự chạy; cleanup sau cả trường hợp lỗi, cô lập dữ liệu nếu chạy parallel.
6. **Tài nguyên hợp lý:** giới hạn số container/context, xác định test nhanh chạy trong pull request và test đa dịch vụ nặng hơn chạy ở stage phù hợp.
7. **Khả năng chẩn đoán:** lưu assertion message, request/response đã che thông tin nhạy cảm, container log và event ID/correlation ID khi test thất bại.

Một lỗi thường gặp là test chạy qua mạng thất bại lặp lại ở CI nhưng thành công local vì ứng dụng, DB hoặc broker chưa kịp sẵn sàng. Giải pháp là dùng readiness thực tế và chờ điều kiện có giới hạn, không kéo dài `sleep` tùy ý. Một lỗi khác là hai test chia sẻ cùng dữ liệu/consumer group; tăng timeout không sửa được nguyên nhân tranh chấp đó.

## 8. Bài thực hành: kiểm thử luồng đặt hàng

**Bối cảnh:** API `POST /api/orders` nhận `requestId`, `sku`, `quantity`; `OrderService` kiểm tra tồn kho, lưu đơn hàng PostgreSQL, gọi HTTP shipping provider để tính phí và phát sự kiện `OrderCreated` lên broker. Consumer cập nhật bảng `order_projection`.

Thiết kế bộ test theo ba lớp:

**A. Trong cùng tiến trình**

- Gọi `OrderService` với `OrderRepository` thật và PostgreSQL Testcontainers. Khẳng định đơn được lưu đầy đủ, constraint `requestId` duy nhất hoạt động, rollback không để lại đơn nếu nghiệp vụ thất bại.
- Dùng `MockMvc` gửi JSON thiếu `sku`; khẳng định HTTP 400 và body lỗi có cấu trúc nhất quán. Với đường thành công, kiểm tra serialization và HTTP 201.

**B. Qua HTTP**

- Dùng `RANDOM_PORT` gửi `POST` rồi `GET` cùng mã đơn; kiểm tra HTTP status, response JSON và thông tin lưu thực trong DB.
- Dùng HTTP stub server cho shipping provider, xác minh request outbound; mô phỏng timeout và HTTP 503, kiểm tra retry và kết quả khi provider không sẵn sàng.

**C. Qua messaging**

- Dùng broker Testcontainers, tạo order với `eventId` riêng; chờ `order_projection` xuất hiện bằng Awaitility.
- Phát hai lần cùng `eventId`; khẳng định consumer xử lý idempotent và không tạo hai projection. Sau test dọn database và tài nguyên broker.

Với mỗi kịch bản, viết rõ **Given** (fixture và trạng thái ban đầu), **When** (hành động qua ranh giới đang kiểm tra), **Then** (kết quả có thể quan sát ở DB/API/broker) và **Cleanup** (làm sạch chính xác tài nguyên đã tạo). Nếu một test thất bại, hãy xác định ranh giới: bean nghiệp vụ, mapping DB, HTTP transport, client ngoài hay messaging.

## 9. Tự kiểm tra kiến thức

1. Test gọi `OrderService` trực tiếp nhưng dùng PostgreSQL Testcontainers có được coi là không sử dụng mạng không? **Không:** lời gọi tới service ở cùng tiến trình, nhưng JDBC kết nối database qua mạng.
2. `MockMvc` có thay thế hoàn toàn `RANDOM_PORT` không? **Không:** `MockMvc` không mở socket HTTP thật; cần `RANDOM_PORT` khi muốn xác minh transport và server đang lắng nghe.
3. Vì sao `@Transactional` không bảo đảm dọn dữ liệu sau test gọi API HTTP? **Vì** luồng xử lý HTTP có transaction độc lập với transaction của luồng test.
4. Vì sao test consumer nên dùng Awaitility thay vì `Thread.sleep(2000)`? **Vì** xử lý bất đồng bộ có thời gian biến thiên; chờ theo điều kiện giúp test kết thúc ngay khi đạt trạng thái và báo lỗi đúng lúc hết deadline.
5. Khi nào nên dùng HTTP stub thay cho gọi API của đối tác thật? **Khi** cần kiểm soát response, lỗi mạng và tính tái lập trong CI; dành kiểm tra môi trường đối tác thật cho một tập smoke test phù hợp.

**Kết luận:** Một chiến lược kiểm thử tích hợp hiệu quả cần diễn đạt rõ **thành phần thật nào được kết nối, ranh giới nào được đi qua và kết quả nào được quan sát**. Kết hợp test cùng tiến trình cho logic/persistence với test qua mạng cho HTTP, database, broker và phụ thuộc ngoài sẽ tạo độ tin cậy cao hơn, miễn là fixture, transaction, cô lập dữ liệu và CI được thiết kế nhất quán.
