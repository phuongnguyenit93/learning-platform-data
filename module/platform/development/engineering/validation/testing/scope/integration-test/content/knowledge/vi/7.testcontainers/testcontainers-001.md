# Vai trò của Testcontainers trong kiểm thử với dependency thật

> **Chương:** Testcontainers  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Bối cảnh:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao chạy **dependency thật** giúp integration test tìm được lỗi mà mock hoặc database nhúng có thể bỏ sót.
2. Mô tả **Testcontainers** hoạt động ra sao, quản lý vòng đời container như thế nào và ranh giới của bằng chứng kiểm thử.
3. Kết hợp **JUnit Jupiter**, **Spring TestContext**, **Testcontainers PostgreSQL** và cấu hình datasource động trong một bài kiểm thử HTTP → service → database.
4. Phân biệt việc kiểm tra **publish Kafka** với kiểm chứng **consumer đã thực sự xử lý sự kiện**; thiết kế phép xác nhận trạng thái cuối cùng.
5. Lựa chọn chiến lược fixture, cleanup, transaction, image version và cô lập tài nguyên để bộ test chạy ổn định trên máy phát triển và CI.

## 1. Vì sao integration test cần dependency thật?

Giả sử hệ thống nhận một yêu cầu tạo đơn hàng và lưu vào PostgreSQL. Một unit test có thể cấu hình repository giả trả về entity thành công:

~~~java
when(orderRepository.save(any(Order.class)))
    .thenAnswer(invocation -> invocation.getArgument(0));
~~~

Unit test này phù hợp để kiểm tra nhánh nghiệp vụ trong service. Tuy nhiên, nó **không chạy SQL thật**, không kiểm tra mapping JPA, ràng buộc unique, khóa ngoại, kiểu dữ liệu, isolation hoặc kết nối database. Có thể test xanh dù ứng dụng khi chạy thật gặp lỗi vì:

- Tên cột ở entity không khớp migration.
- Một chuỗi quá dài bị từ chối bởi kiểu dữ liệu thật.
- Hai request đồng thời tranh cùng một khóa và làm phát sinh race condition.
- Lệnh SQL chỉ được database production hỗ trợ nhưng database nhúng xử lý khác.
- Transaction rollback không bao trùm các thao tác cần thiết.

Tương tự, khi producer gửi event tới một mock publisher, test có thể chứng minh **phương thức publish đã được gọi** nhưng chưa chứng minh serializer, cấu hình broker, topic, key, consumer group hoặc consumer thực hoạt động.

**Dependency thật** trong bài này nghĩa là sử dụng phần mềm triển khai thực sự cho dependency đang muốn xác minh, ví dụ **PostgreSQL server**, **Kafka broker**, **Redis server**, chứ không chỉ một mock với cùng interface. Dependency đó chạy trong môi trường test có cấu hình, dữ liệu và vòng đời do bộ test kiểm soát.

### So sánh các mức độ thay thế dependency

| Cách dựng dependency | Kiểm chứng tốt | Giới hạn chính | Phù hợp khi |
|---|---|---|---|
| **Mock/stub** | Logic nhánh gọi, xử lý response/error đã mô phỏng | Không chứng minh protocol, engine, transaction hoặc dữ liệu thật | Unit test, kiểm tra lỗi hiếm, consumer contract với stub đã được provider xác minh |
| **In-memory/embedded database** | Mapping hoặc persistence cơ bản trong engine đang dùng | SQL dialect, constraint, transaction và optimizer có thể khác DB production | Test nhanh mà khác biệt dialect không nằm trong mục tiêu |
| **Dependency thật được chia sẻ thủ công** | Hành vi engine thật | State tồn dư, phiên bản khó kiểm soát, xung đột khi chạy song song, khác nhau giữa máy và CI | Môi trường tích hợp dùng chung có cơ chế quản trị dữ liệu tốt |
| **Testcontainers** | Hành vi của engine/broker thật với phiên bản, startup và lifecycle trong phạm vi test | Tốn tài nguyên khởi động, cần container runtime; không tự tái tạo mọi cấu hình production | Component integration test, test persistence/messaging trong CI |
| **Nhiều hệ thống thật trong môi trường tích hợp** | Hợp đồng, mạng và nghiệp vụ xuyên hệ thống | Phối hợp vận hành phức tạp, khó cô lập hơn | Kiểm thử tương tác giữa các hệ thống, smoke test trước/sau deploy |

Như vậy, **Testcontainers là công cụ dựng dependency thật** cho test. Nó giúp đưa bằng chứng tiến gần môi trường production, nhưng không tự động biến mọi bài kiểm thử dùng container thành end-to-end test hoặc system integration test.

## 2. Testcontainers là gì và làm gì trong vòng đời kiểm thử?

**Testcontainers** là bộ thư viện hỗ trợ khởi động, cấu hình và dọn các container phục vụ bài kiểm thử. Với Java, JUnit/Spring có thể điều khiển các container này bằng code: khai báo image, thiết lập cổng/biến môi trường, chờ service sẵn sàng, lấy địa chỉ kết nối động và dừng container khi kết thúc phạm vi đã chọn.

Một vòng đời phổ biến:

~~~mermaid
flowchart TD
    A[JUnit khởi động test] --> B[Testcontainers yêu cầu container runtime]
    B --> C[Tạo container PostgreSQL/Kafka]
    C --> D[Chờ readiness]
    D --> E[Đọc host và mapped port]
    E --> F[Spring TestContext nhận properties động]
    F --> G[Spring khởi tạo datasource/producer/consumer]
    G --> H[Fixture thiết lập trạng thái đầu]
    H --> I[Chạy API/service test]
    I --> J[Assertion trên response và state thật]
    J --> K[Cleanup theo phạm vi test]
    K --> L[Dừng và giải phóng container theo lifecycle]
~~~

Các thành phần quan trọng:

| Khái niệm | Vai trò |
|---|---|
| **Container image** | Chỉ định phần mềm và phiên bản dependency, như PostgreSQL hoặc Kafka |
| **Container instance** | Tiến trình cách ly chạy dependency cùng cấu hình và dữ liệu |
| **Mapped port** | Container có cổng nội bộ; host được cấp cổng có thể thay đổi qua từng lần chạy |
| **Wait strategy/readiness** | Xác nhận dependency sẵn sàng trước khi ứng dụng/test kết nối |
| **JUnit extension** | Phối hợp khởi động/dừng container được đánh dấu bằng annotation tương ứng |
| **Spring dynamic properties** | Cấp JDBC URL, username/password, bootstrap servers vào ApplicationContext lúc test khởi tạo |
| **Resource cleanup** | Dừng/giải phóng container và các tài nguyên liên quan theo chính sách của công cụ/runtime |

Container tạo ra một **dịch vụ thật trong môi trường test**, không phải bản sao toàn bộ production. Ví dụ PostgreSQL container có thể khác production về extension, collation, cấu hình replication, kích thước dữ liệu, disk I/O hoặc network policy; Kafka một broker không tái tạo hành vi quorum nhiều broker và tình huống mất nút trong cluster lớn.

### Hai cách hiểu sai cần tránh

**Hiểu sai 1: “Có Testcontainers thì đã test end-to-end.”** Một test khởi động PostgreSQL thật nhưng chỉ chạy controller/service/repository của một ứng dụng vẫn là **kiểm thử tích hợp các thành phần của ứng dụng đó**. Muốn kiểm tra Order System tương tác Inventory System thật, phải đưa cả hai hệ thống vào phạm vi kiểm thử và quan sát kết quả phía nhận.

**Hiểu sai 2: “Container đã chạy thì test phản ánh chính xác production.”** Việc dùng đúng công nghệ và version tăng tính đại diện, nhưng các yếu tố như config, quyền truy cập, volume, TLS, topology, migration và network vẫn cần được dựng hoặc kiểm thử riêng.

## 3. Chọn dependency nào nên chạy bằng Testcontainers?

Không cần đưa toàn bộ hệ sinh thái vào mọi bài test. Bắt đầu bằng **rủi ro cụ thể** cần chứng minh:

| Mục tiêu kiểm thử | Dependency nên chạy thật | Assertion quan trọng |
|---|---|---|
| JPA/entity mapping, SQL query và migration | Database cùng engine với production | Dữ liệu và constraint thực tế trong DB |
| Transaction rollback khi một bước ghi thất bại | Database thật | Không có bản ghi/side effect dở dang trong phạm vi transaction |
| Tính duy nhất/idempotency ở mức lưu trữ | Database thật, request hoặc consumer thật | Một effect cho cùng business key, không giảm/tăng trạng thái hai lần |
| Producer gửi event đúng vào broker | Kafka thật | Message có topic/key/header/payload đúng |
| Kafka consumer deserialize và ghi DB | Kafka + database thật + consumer đang chạy | Trạng thái DB đích sau xử lý, có timeout hữu hạn |
| TTL/atomic command trên Redis | Redis thật | TTL, atomicity và key state theo yêu cầu |
| HTTP client xử lý error cụ thể từ đối tác | HTTP stub có contract, hoặc sandbox thật khi cần | Retry/error mapping, metadata, auth theo ranh giới test |
| Tương tác Order → Inventory trên môi trường thực | Hai service cùng hạ tầng liên quan | Order và reservation thực đạt trạng thái cuối |

**Nguyên tắc lựa chọn:** Hãy chạy thật dependency mà hành vi hoặc hợp đồng kỹ thuật của nó thuộc mục tiêu test. Với dependency ngoài phạm vi, stub/contract test có thể giảm chi phí và tăng khả năng điều khiển tình huống lỗi. Một bộ test chất lượng thường kết hợp nhiều lớp thay vì cố dùng một loại test giải quyết mọi rủi ro.

## 4. Ví dụ PostgreSQL: thiết kế integration test từ API đến DB

### 4.1. Hợp đồng nghiệp vụ giả định

Giả sử **Inventory Service** nhận request giữ hàng:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-IT-123",
  "sku": "SKU-IT-123",
  "quantity": 2
}
~~~

Trong ví dụ:

- SKU phải có trong bảng **stock** với **available** không âm.
- Yêu cầu hợp lệ khi **quantity > 0** và **available >= quantity**.
- Thành công lần đầu trả **201** với **reservationId**, **status=RESERVED**; DB tạo một reservation và giảm tồn kho.
- Yêu cầu vượt số lượng có sẵn trả **409 OUT_OF_STOCK**, không thay đổi DB.
- Gửi lại cùng **orderId, sku, quantity** trả **200** với reservation ID trước đó, không giảm tồn kho thêm lần nữa.

Đây là **hợp đồng giả định phục vụ bài học**. Với hệ thống thật, mã response, thiết kế idempotency và schema phải tuân theo đặc tả riêng đã thống nhất.

Giả định Flyway/Liquibase (hoặc migration tương đương) đã tạo schema:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL
);
~~~

Việc dùng PostgreSQL thật giúp bài test quan sát **UNIQUE**, **CHECK**, foreign key, SQL dialect, transaction và kết quả ghi thực. Test không nên tự dựng bảng tại mỗi method nếu production dùng migration: hãy để Spring khởi động với cơ chế migration của ứng dụng, nhờ đó còn kiểm tra được migration chạy thành công trên engine đúng.

### 4.2. Cấu hình JUnit Jupiter + Spring TestContext

Ví dụ dưới dùng **API quen thuộc của Testcontainers Java 1.x** (chẳng hạn nhánh 1.20) và Spring Boot 3.x. Khi dùng Testcontainers **major version khác**, cần đối chiếu artifact và package tương ứng trước khi sao chép import; tên lớp module có thể thay đổi. Cần có các dependency phù hợp: JUnit Jupiter, Spring Boot Test, Spring JDBC, Testcontainers JUnit Jupiter và module PostgreSQL; môi trường chạy cần container runtime có thể truy cập.

~~~java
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
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationPostgresIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    // Mặc định JUnit Jupiter tạo một instance mới mỗi test method.
    private final String testId = UUID.randomUUID().toString();
    private final String orderId = "ORD-IT-" + testId;
    private final String sku = "SKU-IT-" + testId;

    @BeforeEach
    void insertFixture() {
        jdbc.update(
            "insert into stock(sku, available) values (?, ?)",
            sku, 3
        );
    }

    @AfterEach
    void cleanupFixture() {
        jdbc.update(
            "delete from reservations where order_id = ?", orderId
        );
        jdbc.update("delete from stock where sku = ?", sku);
    }

    private MvcResult request(int quantity, int expectedStatus)
            throws Exception {
        return mvc.perform(post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {"orderId":"%s","sku":"%s","quantity":%d}
                        """.formatted(orderId, sku, quantity)))
                .andExpect(status().is(expectedStatus))
                .andReturn();
    }

    private int available() {
        return jdbc.queryForObject(
            "select available from stock where sku = ?",
            Integer.class, sku
        );
    }

    private int reservationCount() {
        return jdbc.queryForObject("""
                select count(*) from reservations where order_id = ?
                """, Integer.class, orderId);
    }

    @Test
    void reserveExactAvailableStock() throws Exception {
        request(3, 201);
        assertEquals(0, available());
        assertEquals(1, reservationCount());
    }

    @Test
    void exceedingStockKeepsDatabaseUnchanged() throws Exception {
        mvc.perform(post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {"orderId":"%s","sku":"%s","quantity":4}
                        """.formatted(orderId, sku)))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }

    @Test
    void retryDoesNotReserveTwice() throws Exception {
        MvcResult first = request(2, 201);
        String reservationId = new com.fasterxml.jackson.databind.ObjectMapper()
                .readTree(first.getResponse().getContentAsString())
                .path("reservationId").asText();
        assertFalse(reservationId.isBlank());

        mvc.perform(post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {"orderId":"%s","sku":"%s","quantity":2}
                        """.formatted(orderId, sku)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.reservationId").value(reservationId));

        assertEquals(1, available());
        assertEquals(1, reservationCount());
    }
}
~~~

**Đọc kết quả đúng phạm vi:** Bài test chạy Spring MVC → application service → repository → PostgreSQL thật. **MockMvc** xử lý request trong tiến trình test ở tầng servlet; nó **không** xác minh một server đang lắng nghe trên cổng mạng thật. Nếu cần thử network, TLS, container-to-container DNS hay các proxy, hãy khởi động web server (ví dụ **RANDOM_PORT** hoặc một application container) và gọi qua HTTP.

**Vì sao không chỉ assertion status 201?** Status có thể đúng ngay cả khi code trả response trước một lỗi ghi dữ liệu hoặc khi mapping sai. Đếm reservation và đọc available từ PostgreSQL mới cung cấp bằng chứng rằng side effect đã được ghi với dữ liệu mong muốn.

Ví dụ này giả định schema đơn giản và endpoint có sẵn. Với ứng dụng thật, cần bổ sung migration, các FK liên quan, event/outbox nếu có, và điều chỉnh cleanup. **Không xem đoạn mã là một project chạy độc lập** khi chưa có mã ứng dụng.

### 4.3. Hiểu vòng đời container và Spring context

Trong ví dụ:

1. **@Testcontainers** bật tích hợp JUnit Jupiter.
2. **@Container static** yêu cầu quản lý container ở phạm vi **test class** (khởi động một lần cho lớp, dừng sau khi kết thúc lớp theo lifecycle extension).
3. **@DynamicPropertySource** cung cấp **supplier** cho JDBC URL, username và password. Thông tin host/cổng phụ thuộc vào container đã chạy, không hardcode **localhost:5432**.
4. Spring TestContext khởi tạo **ApplicationContext**, data source và migration bằng những property này.
5. **@BeforeEach** tạo fixture cho từng test; **@AfterEach** dọn dữ liệu do test tạo.

Không nên nhầm phạm vi container với phạm vi dữ liệu. **Một container PostgreSQL dùng chung trong một lớp test** vẫn có thể chứa dữ liệu của nhiều test; chỉ khởi động một lần không làm database tự reset sau mỗi method.

**Lưu ý khi cache Spring context:** Spring có thể cache ApplicationContext giữa nhiều test class. Nếu một context được tái sử dụng nhưng container của class trước đã dừng, datasource có thể giữ URL trỏ tới container không còn hoạt động. Thiết kế lifecycle phù hợp với cache, ví dụ:

- Dùng container được quản lý ở phạm vi sống ít nhất bằng các context chia sẻ nó, hoặc bảo đảm context phù hợp được làm mới.
- Không tái sử dụng bừa một ApplicationContext với dynamic properties trỏ đến container khác đã dừng.
- Chỉ dùng **@DirtiesContext** khi thực sự cần làm mới context; lạm dụng có thể khiến CI chậm đáng kể.

Trong Spring Boot hỗ trợ **@ServiceConnection** (từ Boot 3.1 với tích hợp Testcontainers thích hợp), có thể dùng connection details tự động cho những container được hỗ trợ thay vì tự đăng ký toàn bộ JDBC properties. Hai cách là **những lựa chọn cấu hình**, không cần ghép cả hai để trỏ cùng datasource.

~~~java
// Ví dụ tùy chọn khi project hỗ trợ Spring Boot ServiceConnection:
@Container
@org.springframework.boot.testcontainers.service.connection.ServiceConnection
static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

// Khi dùng cách này cho datasource được hỗ trợ,
// không cần đăng ký cùng JDBC properties bằng DynamicPropertySource.
~~~

Đoạn trên minh họa lựa chọn cấu hình, không bổ sung trực tiếp cạnh đoạn mã hoàn chỉnh trước đó. Cần có dependency Spring Boot Testcontainers thích hợp và phiên bản thư viện tương thích.

## 5. Fixture, transaction và tính cô lập dữ liệu

### 5.1. Container riêng không đồng nghĩa với fixture tốt

**Fixture** mô tả chính xác trạng thái trước khi test chạy: stock có bao nhiêu, đơn đã tồn tại chưa, event nào đã được xử lý. Test nên cấp **business key duy nhất** theo từng lần chạy để tránh trùng khóa giữa các test hoặc các pipeline CI.

Một cách tổ chức:

~~~text
Given:
  orderId = ORD-IT-<test-id>
  sku     = SKU-IT-<test-id>
  stock.available = 3
  reservations by orderId = 0

When:
  POST reservation quantity = 4

Then:
  HTTP 409 OUT_OF_STOCK
  stock.available = 3
  reservations by orderId = 0
~~~

Một ID ngẫu nhiên giúp giảm nguy cơ trùng khóa, nhưng **không đủ** nếu nhiều test còn dùng chung một warehouse, global balance, Kafka topic hoặc consumer group. Phải liệt kê mọi tài nguyên mà scenario thay đổi.

### 5.2. Transaction của bài test có ranh giới cụ thể

Spring TestContext hỗ trợ **@Transactional** ở test, thường rollback các thay đổi trong transaction do test quản lý sau khi method kết thúc. Đây là công cụ hữu ích cho một số bài kiểm thử persistence, nhưng không phải cơ chế cleanup cho mọi integration test.

- Với **MockMvc** xử lý đồng bộ trong cùng luồng, một phần đường xử lý có thể tham gia transaction do test quản lý tùy cấu hình; rollback có thể khiến bạn chưa kiểm tra được commit thật.
- Với **RANDOM_PORT**, request đi vào server trên luồng/transaction khác; rollback transaction của test **không** tự đảo ngược commit do server thực hiện.
- Với **Kafka consumer**, thao tác xử lý message ở luồng/tiến trình khác không nằm trong transaction của test.
- Với hai ứng dụng và hai database, không giả định có một transaction ACID bao trùm toàn bộ request và message.

Nếu mục tiêu là chứng minh **commit**, **rollback khi service gặp lỗi**, **idempotency xuyên message**, hãy đặt assertion trên trạng thái thực sau khi hành động hoàn tất. Có thể dùng cleanup tường minh, database/schema cô lập hoặc reset container theo chính sách thời gian chạy.

### 5.3. Các chiến lược cô lập

| Chiến lược | Ưu điểm | Rủi ro/cân nhắc |
|---|---|---|
| Mỗi test class có container riêng | Giảm chia sẻ state giữa class; lifecycle dễ hiểu | Khởi động nhiều container tốn thời gian |
| Dùng container chung trong một class; ID + cleanup mỗi method | Tận dụng thời gian khởi động, kiểm soát state | Cleanup không đầy đủ sẽ ảnh hưởng test sau |
| Database hoặc schema riêng theo test/run | Cách ly tốt khi chạy song song | Migration/setup nhiều lần, cần cấu hình datasource đúng |
| Transaction rollback | Đơn giản cho trường hợp DB cùng transaction được quản lý | Không rollback side effect ở luồng/process/broker khác |
| Reset/truncate trong môi trường được cấp độc quyền | Tạo state sạch nhanh | Không an toàn trên database dùng chung; cần kiểm soát FK và test song song |
| Testcontainers container reuse cho local | Có thể giảm startup trong lúc phát triển | State tồn dư; không thích hợp để mặc định dựa vào tính sạch cho CI |

Không cấu hình **container reuse** như một giả định về cách test được cô lập. Container sống lại sau lần chạy có thể còn dữ liệu cũ. CI nên ưu tiên vòng đời xác định, dữ liệu sạch và không phụ thuộc trạng thái từ run trước.

## 6. Kafka với Testcontainers: từ gửi bản tin tới kiểm tra state bên nhận

Testcontainers cũng có thể tạo **Kafka broker thật** cho integration test. Trong hệ thống Order → Kafka → Inventory, có hai mức cần phân biệt:

1. **Producer integration test:** Order publish event; test đọc event từ broker thật và kiểm tra topic, key, header, payload/schema.
2. **Consumer integration test:** Inventory consumer đọc event từ broker thật, deserialize, chạy nghiệp vụ và ghi DB; test kiểm tra kết quả đích sau khi consumer xử lý.

Chỉ gọi producer thành công không chứng minh consumer đã đọc hoặc commit. Chỉ nhìn thấy một message trong topic cũng không chứng minh hệ thống nhận xử lý đúng.

~~~mermaid
flowchart LR
    T[Test JUnit] --> P[Order Publisher]
    P --> K[(Kafka Testcontainer)]
    K --> C[Inventory Consumer]
    C --> D[(PostgreSQL Testcontainer)]
    T -. kiểm tra message .-> K
    T -. kiểm tra trạng thái cuối .-> D
~~~

### 6.1. Cấp bootstrap servers động

Đoạn mã sau minh họa **mẫu khởi tạo của Testcontainers Java 1.x có hỗ trợ ConfluentKafkaContainer**. Tên module/class và image tương thích phải được đối chiếu với **phiên bản Testcontainers** dự án sử dụng; không copy import từ ví dụ version cũ sang một major version mới mà không kiểm tra.

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.ConfluentKafkaContainer;
import org.testcontainers.utility.DockerImageName;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@Testcontainers
class KafkaIntegrationExample {
    @Container
    static final ConfluentKafkaContainer kafka =
            new ConfluentKafkaContainer(
                    DockerImageName.parse("confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
~~~

Đây là **mảnh cấu hình minh họa**, không phải một bài test hoàn chỉnh: ứng dụng Spring và consumer/producer phải được khởi tạo và đưa vào phạm vi kiểm tra phù hợp. Một bài test có cả database thật và broker thật sẽ cần cấp **cả hai** nhóm connection properties hoặc dùng cơ chế connection details tương ứng.

Với broker, test thường cần chờ topic/consumer subscription sẵn sàng trước khi publish, nhất là khi bắt đầu từ consumer group mới. Tránh phụ thuộc vào **Thread.sleep** cố định để hy vọng listener đã khởi động.

### 6.2. Chờ kết quả bất đồng bộ đúng cách

Giả sử Inventory consumer nhận event **reservation.requested** và ghi reservation vào DB. Một assertion có thể dùng Awaitility:

~~~java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertEquals(1, repository.countByOrderId(orderId))
    );
~~~

Ý nghĩa: Chờ **điều kiện nghiệp vụ quan sát được** hội tụ trong thời hạn nhất định. Thời hạn 15 giây chỉ là ví dụ; cần đặt dựa trên đặc tính môi trường và yêu cầu sản phẩm.

Với trường hợp **duplicate event**, assertion thấy một reservation ngay sau event thứ nhất **chưa đủ** để khẳng định idempotency. Cần bằng chứng cả hai message đã được consumer nhận/xử lý hoặc bỏ qua, rồi mới kiểm tra số side effect vẫn là một. Có thể theo dõi metric/inbox table, offset hoặc tín hiệu xử lý có tương quan; tránh chỉ ngủ vài giây rồi đoán không có thay đổi.

### 6.3. Những lỗi broker thật phát hiện được

- Producer cấu hình sai bootstrap server, topic hoặc serializer.
- Event key/header/payload không đúng hợp đồng.
- Consumer dùng deserializer hoặc schema version không tương thích.
- Listener xử lý lỗi, retry, commit/ack hoặc dead-letter không đúng chính sách.
- Ghi DB ở consumer thất bại sau khi nhận message và cơ chế gửi lại làm phát sinh side effect trùng.
- Thứ tự xử lý event và tính nhất quán cuối cùng khác kỳ vọng nghiệp vụ.

Testcontainers cho broker thật là nền tảng để kiểm chứng những tương tác đó. Việc tự khởi động một broker **không đảm bảo** các scenario đều được kiểm thử; cần action và assertion rõ ràng.

## 7. Testcontainers có thể dựng nhiều dịch vụ, nhưng phạm vi cần minh bạch

Với **GenericContainer**, bạn có thể chạy những image không có module chuyên dụng, ví dụ service HTTP nội bộ hoặc một dependency có endpoint kiểm tra sức khỏe. Thông thường cần khai báo cổng, biến môi trường, volume/network và **wait strategy** phù hợp.

~~~java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> service = new GenericContainer<>(
        DockerImageName.parse("example/inventory-service:1.2.3"))
    .withExposedPorts(8080)
    .waitingFor(Wait.forHttp("/actuator/health")
        .forStatusCode(200));

// Sau khi service.start(), client từ test host dùng:
// service.getHost() và service.getMappedPort(8080).
~~~

Đây là ví dụ **cấu hình API**, image **example/inventory-service:1.2.3** chỉ là tên minh họa, không được coi là image có sẵn. Một container lắng nghe **8080** nội bộ có thể được map sang cổng host khác; vì vậy không nên hardcode **localhost:8080**. Nếu nhiều container cần giao tiếp trong cùng mạng Docker, có thể dùng network alias phù hợp; đường địa chỉ từ **test host** và đường địa chỉ **giữa các container** không nhất thiết giống nhau.

Khi dựng cả Order và Inventory thật, có thể kiểm chứng interaction xuyên hai hệ thống. Khi chỉ dựng PostgreSQL và Order Service, ta mới kiểm tra các thành phần của Order với database thật. Mục tiêu kiểm thử quyết định **dịch vụ nào phải tham gia** và **quan sát ở đâu**.

## 8. Readiness, version và những giới hạn của “giống production”

### 8.1. Ready không chỉ là process đang tồn tại

Container có thể ở trạng thái **running** trước khi database chấp nhận kết nối, schema hoàn tất migration hoặc consumer subscription sẵn sàng. Wait strategy nên gắn với tín hiệu thực sự cho biết dependency dùng được:

- PostgreSQL: driver có thể tạo kết nối và query kiểm tra thích hợp.
- HTTP service: endpoint health/ready phản ánh các thành phần cần thiết đã khởi động.
- Kafka: broker bootstrap sẵn sàng; consumer riêng vẫn cần xác nhận assignment/subscription nếu thời điểm gửi message có ý nghĩa.
- Search index/cache: trạng thái dữ liệu cần có đã sẵn sàng trước khi bắt đầu assertion.

Không sử dụng **Thread.sleep(10000)** như một cơ chế readiness phổ quát. Nếu startup thất bại, cần đọc log container, output của migration và nguyên nhân kết nối để sửa lỗi gốc.

### 8.2. Version image là một phần của test

**postgres:16-alpine** tốt hơn **postgres:latest** về khả năng dự đoán major version, nhưng tag image vẫn có thể được cập nhật. Khi cần tái lập chính xác binary, có thể pin theo digest và quản lý cập nhật có chủ đích. Chọn version engine tương thích với production để kiểm tra đúng SQL dialect và tính năng đang dùng.

Đối với Kafka, các image distribution có yêu cầu khác nhau về listener, broker mode và version client. Không giả định mọi Kafka image tương thích với cùng một container wrapper; chọn module, image và version được tài liệu thư viện hỗ trợ.

### 8.3. Các khác biệt vẫn phải được xử lý

| Khía cạnh | Container trong test thường có | Production có thể khác |
|---|---|---|
| PostgreSQL | Một instance, ít dữ liệu, cấu hình mặc định | Replication, partitioning, extension, collation, lượng dữ liệu lớn |
| Kafka | Broker nhỏ, ít partition, không có failure injection | Cluster nhiều broker, replication, quota, ACL/TLS |
| Network | Docker bridge và mapped port | Service mesh, firewall, load balancer, DNS, proxy |
| Auth | Credential test đơn giản | IAM, mTLS, secret rotation |
| Storage | Volume tạm và I/O cục bộ | Network/storage class, throughput và backup khác |
| Observability | Log container hoặc test report | Tracing/metrics/log tập trung, cảnh báo |

Do đó nên dùng **Testcontainers để kiểm tra đúng dependency behavior**, rồi bổ sung các môi trường thử nghiệm khác khi cần chứng minh topology, security hoặc performance. Không xem container unit nhỏ là đại diện cho các rủi ro vận hành của một cluster production.

## 9. Chiến lược đưa Testcontainers vào CI

### 9.1. Điều kiện hạ tầng

Môi trường CI cần container runtime tương thích và cho test process quyền truy cập hợp lệ. Trên máy cá nhân có thể là Docker Desktop; trong CI là runner hoặc executor có cấu hình container thích hợp. Việc Testcontainers không nhìn thấy daemon/socket/container runtime là **lỗi môi trường**, không phải lỗi logic nghiệp vụ.

Pipeline thường gồm các bước về mặt ý tưởng:

~~~text
Checkout source
    ↓
Resolve test dependencies
    ↓
Start compatible container runtime
    ↓
Run component integration tests
    ↓
Collect JUnit reports + application/container logs
    ↓
Stop containers / cleanup resources
~~~

Không tự động tăng retry cho toàn bộ test nếu lỗi kết nối container xuất hiện. Trước tiên kiểm tra runner có đủ CPU/RAM/disk, image có pull được, network và runtime có sẵn, wait strategy hợp lệ, migration có lỗi hay không.

### 9.2. Tối ưu tốc độ mà vẫn giữ bằng chứng

- **Không khởi động container không cần thiết.** Test repository có thể chỉ cần PostgreSQL; không phải vì service còn dùng Kafka mà mọi test đều phải khởi Kafka.
- **Sử dụng lifecycle phù hợp.** Container theo class giảm startup trong class; context/container dùng chung có thể tối ưu hơn nếu được quản lý chặt và không gây xung đột dữ liệu.
- **Lưu cache image ở runner khi phù hợp.** Điều này giảm thời gian pull, nhưng image phải được chọn bằng version/digest kiểm soát, không phụ thuộc tag trôi.
- **Chạy song song có chủ đích.** Các test sửa cùng DB row, schema, topic hoặc consumer group sẽ đua nhau dù được gán orderId riêng.
- **Thu thập bằng chứng khi thất bại.** JUnit XML, SQL state liên quan, container log, correlation ID và event key giúp điều tra nhanh hơn so với chỉ nhận “test timed out”.
- **Giữ timeout hữu hạn và có ý nghĩa.** Startup timeout và eventual consistency timeout là hai vấn đề khác nhau; cần đo và cấu hình theo đúng điểm chờ.

### 9.3. Container lifecycle và cleanup

Testcontainers thường hỗ trợ dọn các tài nguyên đã tạo ở cuối lifecycle. Tuy vậy, vẫn cần **cleanup dữ liệu nghiệp vụ** nếu nhiều test dùng chung container trong cùng run. Không dựa vào việc container sẽ bị xóa sau khi test class kết thúc để che lỗi test phụ thuộc thứ tự hoặc không thể chạy song song.

Tính năng **reusable containers** phục vụ một số workflow phát triển cục bộ nhưng có rủi ro dữ liệu tồn dư và lifecycle khác mặc định. Không coi đây là giải pháp CI để tăng tốc khi chưa chủ động thiết kế reset dữ liệu, versioning và ranh giới sử dụng.

## 10. Các scenario nên thiết kế với dependency thật

Từ nghiệp vụ giữ hàng, có thể xây ma trận kiểm thử có ích:

| Scenario | Given | When | Then: response/message | Then: state thật |
|---|---|---|---|---|
| **Giữ đủ tồn kho** | available = 3, chưa có reservation | POST quantity = 3 | 201 | available = 0; 1 reservation |
| **Vượt tồn kho** | available = 3 | POST quantity = 4 | 409 OUT_OF_STOCK | available = 3; 0 reservation |
| **SKU không tồn tại** | Không có stock row | POST quantity = 1 | 404 SKU_NOT_FOUND | Không có reservation mới |
| **Lặp cùng request** | available = 3 | POST cùng payload hai lần | Theo hợp đồng idempotency | 1 reservation; stock chỉ giảm một lần |
| **Trùng request nhưng khác nội dung** | Reservation đã tồn tại | POST cùng orderId, quantity mới | 409 IDEMPOTENCY_CONFLICT (giả định) | Row cũ và stock không đổi |
| **Hai đơn tranh đơn vị cuối** | available = 1 | Gửi hai request đồng thời | Một thành công, một lỗi hết hàng | Không oversell; không tồn kho âm |
| **Lỗi ghi một bước** | Có dữ liệu quan hệ cần ghi cùng transaction | Gây lỗi có kiểm soát sau bước đầu | Error theo hợp đồng | Không có ghi dở dang nếu cùng transaction |
| **Event replay** | Consumer thật, DB sạch | Publish cùng eventId hai lần | Ack/retry theo quy tắc hệ thống | Một hiệu ứng nghiệp vụ sau hai lần xử lý |
| **Message lỗi schema** | Kafka và consumer thật | Gửi payload thiếu field bắt buộc | Reject/DLQ/handling theo chính sách | Không ghi dữ liệu không hợp lệ |

Testcontainers cho **hạ tầng thật**; test code vẫn phải tạo điều kiện đầu, kích hoạt tương tác và quan sát điều kiện cuối. Những scenario race và retry cần kích hoạt thực sự: gửi hai request tuần tự không chứng minh concurrency, và chỉ gọi một mock Kafka publisher không chứng minh replay qua broker.

## 11. Các lỗi thường gặp khi áp dụng Testcontainers

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| **Cannot connect to Docker daemon** | Runner không có runtime hoặc không cấp quyền | Kiểm tra hạ tầng container, quyền và kết nối runtime |
| **Connection refused / wrong port** | Hardcode port hoặc container chưa ready | Dùng JDBC URL / bootstrap servers do Testcontainers cung cấp, xác nhận readiness |
| **Table does not exist** | Migration chưa chạy, chạy sai schema hoặc datasource | Kiểm tra datasource thực của Spring, log Flyway/Liquibase, search path |
| **Test đầu xanh, test sau đỏ** | Container dùng chung nhưng dữ liệu không reset | Dùng test ID riêng, cleanup đúng FK hoặc DB/schema tách biệt |
| **Chạy riêng xanh, chạy song song đỏ** | Fixture tranh row, topic, group, bảng chung | Phân tích khóa dữ liệu được dùng chung và cách ly theo run |
| **Spring context khởi tạo rồi DB không còn** | Context cache còn giữ kết nối của container class đã dừng | Chỉnh lifecycle context/container, tránh reuse context sai |
| **Kafka test timeout ngẫu nhiên** | Consumer chưa subscribe, group chưa sẵn sàng, dữ liệu cũ | Chờ subscription/assignment, dùng topic/group riêng, quan sát offset/log |
| **MockMvc xanh nhưng deploy thật lỗi mạng** | Test không đi qua HTTP/TLS/network topology thật | Bổ sung RANDOM_PORT, GenericContainer hoặc smoke test liên hệ thống |
| **Test chậm do hàng loạt container** | Scope container quá nhỏ hoặc chạy dependency không cần | Nhóm bài test theo rủi ro, tái sử dụng có kiểm soát trong run |
| **Test vẫn xanh dù event không được tiêu thụ** | Chỉ assert publish hoặc chỉ xem broker có message | Assert trạng thái consumer/DB sau khi message thực sự được xử lý |

Không dùng “thêm sleep”, “tăng timeout” hoặc “retry test cho đến khi xanh” làm giải pháp mặc định. Những cách đó dễ che tình trạng sai lifecycle, fixture không độc lập hoặc consumer chưa sẵn sàng.

## 12. Khi nào nên kết hợp Testcontainers với stub và contract test?

Giả sử Order Service gọi Inventory Service qua HTTP rồi publish Kafka:

~~~mermaid
flowchart LR
    A[Order Controller] --> B[Order Service]
    B --> D[(Order PostgreSQL)]
    B --> C[Inventory HTTP Client]
    C --> E[Inventory Service]
    B --> K[(Kafka)]
~~~

Có thể phân lớp như sau:

1. **Unit tests:** kiểm tra tính toán và nhánh nghiệp vụ của Order với mock. Chạy rất nhanh.
2. **Consumer contract tests:** Order HTTP client với stub gắn hợp đồng đã được Inventory provider xác minh. Chứng minh client hiểu request/response của giao diện đã thỏa thuận.
3. **Component integration tests với Testcontainers:** Order chạy thật với PostgreSQL/Kafka, Inventory HTTP có thể là stub để tập trung xác minh persistence và messaging của Order.
4. **System integration tests:** Order và Inventory thật cùng hoạt động, với DB/broker thật; xác nhận kết quả tại Inventory hoặc trạng thái xuyên hệ thống.

Phạm vi test quyết định **bằng chứng có thể kết luận**. Một component integration test với Kafka thật và Inventory giả không thể kết luận Inventory thật đã xử lý event thành công. Một provider contract verification đạt cũng không tự chứng minh network/cấu hình giữa hai service sẽ hoạt động ở deployment.

Chọn lịch chạy theo chi phí/rủi ro: các component integration tests tương đối ổn định có thể chạy trên pull request; một số system integration smoke cho luồng quan trọng chạy trên pipeline tích hợp/deploy; failure injection hoặc multi-service recovery chạy ở môi trường chuyên dụng. Đây là chiến lược tham khảo, cần điều chỉnh theo tốc độ và rủi ro thực của dự án.

## 13. Bài tập thực hành

### Bài tập A: phân biệt lỗi mà Testcontainers phát hiện được

Xét repository có phương thức lưu đơn hàng và query kiểm tra trùng **externalRef**. Unit test sử dụng repository mock luôn trả về thành công. Khi chạy production, có lúc insert bị từ chối do unique constraint.

Hãy trả lời:

1. Tại sao mock không phát hiện được lỗi?
2. Nên chạy dependency nào qua Testcontainers?
3. Cần hai assertion nào ngoài HTTP status?
4. Nếu hai request đồng thời dùng cùng externalRef, vì sao gọi tuần tự không đủ?

**Gợi ý:** PostgreSQL thật có **UNIQUE(external_ref)** và transaction xử lý cạnh tranh; cần kiểm chứng số lượng row cuối và phản hồi của cả hai request trong tình huống concurrent.

### Bài tập B: thiết kế Kafka consumer integration test

Một consumer xử lý **payment.completed** và cập nhật trạng thái đơn trong PostgreSQL. Broker có thể giao lại cùng event. Hãy thiết kế:

- Fixture Order đang **PENDING**, chưa có dấu vết event ID.
- Event đầu vào có **eventId** duy nhất, orderId, status, version.
- Hai lần publish **cùng eventId** qua Kafka thật.
- Cách chờ consumer nhận/hoàn tất cả hai message.
- Assertion cuối: chỉ một hiệu ứng ghi nhận thanh toán, Order chuyển **PAID**, không bị xử lý hai lần.
- Cách cô lập topic/group/Order ID để chạy song song trong CI.

**Gợi ý:** Kiểm tra đúng một row ngay sau khi publish message đầu tiên không đủ chứng minh idempotency; cần đợi bằng chứng message thứ hai được xử lý hoặc bỏ qua.

### Bài tập C: thiết kế pipeline CI

Một nhóm có 200 unit tests, 60 component integration tests với PostgreSQL, 20 Kafka consumer tests và 8 system integration smoke tests. Hãy đề xuất thứ tự/giai đoạn chạy, ranh giới container, cách chia nhóm tài nguyên và bằng chứng cần thu khi test thất bại.

**Gợi ý:** Tách test theo hạ tầng cần thiết; không dựng Kafka cho test chỉ cần PostgreSQL. Ưu tiên test nhanh để trả feedback sớm, nhưng vẫn chạy các integration tests bảo vệ migration, transaction, serialization và luồng quan trọng trước các bước triển khai phù hợp.

## 14. Checklist trước khi đưa bài kiểm thử Testcontainers vào CI

- [ ] Xác định rõ **SUT**, dependency chạy thật và rủi ro kỹ thuật được kiểm chứng.
- [ ] Dùng engine và version image tương thích với những đặc tính đang dùng ở production.
- [ ] Khởi tạo container và cấu hình động **host/port/URL/credential**; không hardcode địa chỉ từ máy lập trình.
- [ ] Có tín hiệu **readiness** phù hợp trước khi chạy request hoặc phát event.
- [ ] Spring TestContext được cấu hình vào đúng container; migration/schema chạy theo cơ chế thật của ứng dụng.
- [ ] Test assert **response hoặc message** và **trạng thái thật** tại dependency/consumer nằm trong phạm vi kiểm thử.
- [ ] Fixture độc lập, có business key duy nhất; cleanup/reset phù hợp với FK, transaction và xử lý async.
- [ ] Không dựa vào **@Transactional** của JUnit để rollback hiệu ứng ở HTTP server, Kafka consumer hoặc service khác.
- [ ] Không gọi một mock/stub là bằng chứng hệ thống đối tác thật hoạt động.
- [ ] Các bài test concurrency, retry và redelivery thực sự kích hoạt tình huống đang tuyên bố kiểm chứng.
- [ ] Timeout hữu hạn, không dùng **sleep cố định** thay cho readiness hoặc eventual state.
- [ ] CI có container runtime, tài nguyên và quyền truy cập cần thiết; log/test report được thu khi thất bại.
- [ ] Vòng đời container tương thích với cache của Spring TestContext và việc chạy nhiều test class.
- [ ] Image/lifecycle và dữ liệu dùng chung không khiến test phụ thuộc thứ tự hoặc lần chạy trước.

**Ghi nhớ:** Testcontainers giúp integration test đi qua **database, broker hoặc dịch vụ thật trong môi trường kiểm thử được kiểm soát**. Giá trị của nó nằm ở việc phát hiện lỗi **mapping, SQL, constraint, transaction, serialization, messaging và cấu hình kết nối** mà test với mock có thể bỏ sót. Muốn kết luận chính xác, luôn đi từ **mục tiêu → dependency thật cần dựng → fixture → hành động → assertion trên trạng thái thật → cô lập dữ liệu và lifecycle**.
