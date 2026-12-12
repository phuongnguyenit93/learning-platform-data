# Phân biệt lỗi khởi tạo hạ tầng với lỗi tích hợp sản phẩm

## 1. Tại sao phải xác định đúng loại lỗi?

Khi một bài kiểm thử tích hợp thất bại, thông báo “integration test failed” chưa chỉ ra nguyên nhân. Có thể **PostgreSQL container không khởi động** vì Docker daemon ngừng hoạt động; cũng có thể PostgreSQL đã sẵn sàng nhưng **ứng dụng ghi sai dữ liệu** do một thay đổi trong JPA mapping. Cả hai cùng khiến pipeline đỏ, song hướng khắc phục, người chịu trách nhiệm và ý nghĩa chất lượng sản phẩm khác nhau.

Trong chương **Môi trường và dependency** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, người học cần vận hành bộ test xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc bên ngoài** bằng **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu**, đồng thời giữ kết quả ổn định trên CI. Phân loại đúng lỗi là điều kiện để bộ test trở thành tín hiệu kỹ thuật hữu ích thay vì một nguồn cảnh báo mơ hồ.

**Phân biệt đầu tiên cần nhớ:**

- **Lỗi khởi tạo/cấp phát hạ tầng test** (*test infrastructure provisioning/startup failure*): những tài nguyên cần để thực thi scenario chưa được cung cấp hoặc chưa sẵn sàng. Ví dụ Docker không truy cập được, image container không tải được, cổng mạng không được cấp phát, broker không khởi động.
- **Lỗi tích hợp sản phẩm** (*product integration failure*): ứng dụng hoặc thành phần sản phẩm đã đi qua một ranh giới cần kiểm chứng nhưng phối hợp sai, chẳng hạn mapping JSON sai, SQL không tương thích schema, transaction không commit, HTTP client gửi sai header hoặc consumer không xử lý được sự kiện hợp lệ.
- **Lỗi của bộ kiểm thử** (*test harness / fixture failure*): test tự chuẩn bị sai dữ liệu, giả định không đúng, sử dụng API của helper sai, làm rò rỉ trạng thái hoặc dọn dẹp nhầm khiến kết quả không phản ánh lỗi sản phẩm. Loại thứ ba cần tách ra để tránh quy lỗi cho hạ tầng hoặc product khi chính bài test sai.

Ba nhóm này là **phân loại nguyên nhân gốc phục vụ chẩn đoán**, không phải ba loại exception có ranh giới tuyệt đối. Lỗi `ApplicationContext` khi khởi động có thể do thiếu secret của môi trường test, nhưng cũng có thể do một lỗi wiring bean trong code sản phẩm. Cần quan sát **giai đoạn xảy ra, dấu vết đầu tiên và thành phần sở hữu lỗi** trước khi kết luận.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định test đã thất bại ở **giai đoạn provision, startup, wiring, migration, execution hay assertion**.
2. Nhận diện dấu hiệu Docker/Testcontainers, PostgreSQL, broker, HTTP server, Spring TestContext và fixture.
3. Tách **môi trường chưa sẵn sàng** khỏi **sản phẩm không tương thích dependency đã sẵn sàng**.
4. Sử dụng bằng chứng từ JUnit failure, container logs, startup logs, datasource/JDBC, HTTP trace, Kafka consumer và correlation ID.
5. Thiết kế preflight, readiness, fixture, timeout và cleanup để giảm lỗi ngẫu nhiên trong CI.
6. Viết báo cáo thất bại có kết luận vừa đủ bằng chứng, tránh tự động gắn nhãn mọi lỗi startup là hạ tầng.

## 2. Đường đời một bài integration test

Một bài Spring Boot + Testcontainers có nhiều giai đoạn trước khi assertion đầu tiên được thực thi:

```mermaid
flowchart TD
    A["CI runner và Docker"] --> B["Kéo image / tạo container"]
    B --> C["Container started / service ready"]
    C --> D["Spring TestContext tạo bean và kết nối"]
    D --> E["Migration, schema, fixture"]
    E --> F["Kích hoạt scenario: HTTP / service / message"]
    F --> G["Tương tác DB, broker, external API"]
    G --> H["Quan sát kết quả và assertions"]
    H --> I["Cleanup và đóng tài nguyên"]
```

Mỗi giai đoạn có một câu hỏi chẩn đoán riêng:

| Giai đoạn | Câu hỏi cần trả lời | Thất bại thường gặp |
|---|---|---|
| 1. CI runner | Máy chạy có Docker, mạng, quyền và tài nguyên đủ không? | Không kết nối Docker daemon, hết dung lượng, runner không cho chạy container. |
| 2. Provision container | Image có được tải, container có được tạo không? | Pull image timeout, registry rate limit, image không tồn tại, mount lỗi. |
| 3. Readiness | Process trong container đã phục vụ kết nối chưa? | PostgreSQL chưa nhận TCP; Kafka broker chưa sẵn sàng; wait strategy sai. |
| 4. Spring context | Bean và cấu hình sản phẩm có khởi tạo hợp lệ không? | Thiếu property bắt buộc, bean cycle, URL trỏ nhầm, datasource không kết nối. |
| 5. Migration/fixture | Schema và tiền điều kiện có được thiết lập đúng không? | Migration SQL lỗi; fixture vi phạm unique key; thứ tự seed không hợp lệ. |
| 6. Act | Lời gọi thực sự có đến API/service/broker không? | HTTP 404, 401, timeout, route sai hoặc topic không đúng. |
| 7. Tích hợp | Các thành phần có trao đổi và lưu dữ liệu đúng không? | JSON không tương thích, transaction rollback, message sai schema, consumer exception. |
| 8. Assert | Kết quả quan sát có khớp hợp đồng không? | HTTP 200 thay 201; DB thiếu row; projection không đúng trạng thái. |
| 9. Cleanup | Tài nguyên test có được dọn đúng không? | SQL cleanup lỗi, consumer còn chạy, test tiếp theo bị nhiễm dữ liệu. |

**Nguyên tắc:** vị trí phát hiện lỗi giúp khoanh vùng điều tra nhưng **không tự quyết định loại lỗi**. Chẳng hạn lỗi migration xuất hiện trước khi test chạy, song nếu migration do code sản phẩm mới gây ra và fail nhất quán trên PostgreSQL đúng phiên bản thì đó thường là một lỗi tương thích sản phẩm, không phải lỗi “CI yếu”.

## 3. Tiêu chí phân loại dựa trên nguyên nhân và bằng chứng

### 3.1. Lỗi hạ tầng test

Đây là lỗi khiến tài nguyên cần thiết **không được cung cấp đúng như hợp đồng môi trường test**. Ví dụ:

- Docker socket không truy cập được; daemon bị dừng hoặc CI runner không cho sử dụng Docker.
- Registry không thể cấp image do outage, giới hạn mạng hoặc thiếu xác thực pull.
- Container được tạo nhưng bị hủy vì giới hạn bộ nhớ/CPU/disk của runner.
- Không có mạng/container DNS phù hợp để các tài nguyên test giao tiếp.
- Port binding bị chặn, hoặc cấu hình startup/wait strategy không phù hợp với topology của runner.

Với các lỗi này, scenario thường **chưa nhận được cơ hội chạy trên dependency sẵn sàng**. Sự thất bại chưa chứng minh nghiệp vụ sản phẩm sai. Tuy nhiên, nếu chính ứng dụng phải hoạt động trong topology ấy ở production, lỗi network/config có thể trở thành vấn đề sản phẩm hoặc triển khai cần kiểm tra ở cấp hệ thống.

### 3.2. Lỗi tích hợp sản phẩm

Lỗi xuất hiện khi các thành phần được cung cấp đúng điều kiện nhưng đường tích hợp sản phẩm có khiếm khuyết. Ví dụ:

- Repository gửi SQL sai với schema PostgreSQL đã migrate hợp lệ.
- Service ghi được order nhưng không phát outbox event như hợp đồng.
- Controller chuyển sai một trường JSON thành entity.
- HTTP client dùng path, header hoặc media type không đúng với contract của provider.
- Consumer nhận được message đúng topic/schema nhưng deserialize hoặc cập nhật database sai.
- Transaction phân ranh giới không đúng, dẫn đến commit một phần khi nghiệp vụ yêu cầu tính nguyên tử.

Một điều kiện hữu ích là **tính tái hiện**: khi môi trường đúng cấu hình và dependency ready, chạy lại cùng input lỗi ở cùng ranh giới sản phẩm. Dù vậy, lỗi race condition sản phẩm có thể chỉ xuất hiện thỉnh thoảng; tính ngẫu nhiên **không đủ** để kết luận là lỗi CI.

### 3.3. Lỗi test harness, fixture và assertion

- Test dùng `localhost:5432` cố định trong khi Testcontainers ánh xạ cổng ngẫu nhiên.
- Fixture chèn hai bản ghi cùng unique key rồi báo “database có lỗi”.
- Test HTTP dùng `@Transactional` và kỳ vọng rollback dữ liệu server đã commit, làm test sau thấy row cũ.
- Test assertion đọc entity còn nằm trong JPA first-level cache rồi kết luận đã ghi DB.
- Test gửi message trước khi consumer test được assign partition, khiến probe không bắt được record.
- Test tính expected từ actual, hoặc assertion sai contract, khiến fail/pass không có ý nghĩa.
- Timeout quá thấp so với thời gian khởi động được đo của CI; test đọc projection trước khi consumer hoàn tất.

Những trường hợp trên cần sửa thiết kế test hoặc cơ chế fixture, thay vì tăng retry một cách tùy tiện hay thay đổi nghiệp vụ để “làm test xanh”.

### 3.4. Trường hợp giao thoa

Một exception như `Connection refused` có thể thuộc nhiều nhóm:

| Hoàn cảnh quan sát | Khả năng cao | Việc xác minh tiếp |
|---|---|---|
| PostgreSQL process chưa bind cổng, container vừa khởi động | Readiness/setup | Xem wait strategy, log PostgreSQL và startup timeout. |
| PostgreSQL healthy, ứng dụng kết nối tới hostname cũ hoặc hard-code cổng | Cấu hình app/test harness | Đối chiếu `spring.datasource.url` và `getJdbcUrl()`, nơi property được override. |
| PostgreSQL healthy, pod ứng dụng production sai network policy | Tích hợp triển khai | Kiểm tra routing, policy, secret và topology tương đương production. |
| PostgreSQL bị dừng giữa scenario vì hết RAM của CI | Hạ tầng/tài nguyên | Container exit code, OOM event, runner memory và log. |
| Consumer test chạy khi Kafka topic chưa tạo vì setup thiếu | Fixture/readiness | Xác minh bước tạo topic và consumer assignment. |
| Topic phải được ứng dụng tạo nhưng không tạo do cấu hình/logic sai | Tích hợp sản phẩm | Kiểm tra hợp đồng khởi tạo topic và bean cấu hình. |

Một kết quả chẩn đoán tốt có thể tạm thời là **“chưa đủ bằng chứng; cần log X và trạng thái Y”**. Tránh ép một lỗi đang mơ hồ vào hai nhãn hạ tầng/sản phẩm quá sớm.

## 4. Bản đồ quyết định chẩn đoán nhanh

```mermaid
flowchart TD
    S["Integration test thất bại"] --> Q1{"Container/dependency được provision?"}
    Q1 -- "Không" --> P["Thu thập Docker, image, network, runner logs"]
    P --> P2["Phân loại infra nếu hợp đồng provision không đạt"]
    Q1 -- "Có" --> Q2{"Dependency đã ready và kết nối đúng?"}
    Q2 -- "Không" --> R["Kiểm tra readiness, URL/port/credentials và startup logs"]
    R --> R2{"Lỗi do môi trường hay cấu hình sản phẩm?"}
    R2 -->|"Runner/đợi service"| P2
    R2 -->|"App config/connection contract"| I["Điều tra tích hợp sản phẩm"]
    Q2 -- "Có" --> Q3{"Spring context/migration/fixture thành công?"}
    Q3 -- "Không" --> C["Đọc root cause, SQL, migration, bean config và seed"]
    C --> H["Phân loại theo component gây lỗi: product / fixture / infra"]
    Q3 -- "Có" --> Q4{"Scenario đã thực thi đến ranh giới cần test?"}
    Q4 -- "Không" --> T["Kiểm tra HTTP client, topic, test driver và preconditions"]
    T --> H
    Q4 -- "Có" --> Q5{"Assertion sai trên dữ liệu quan sát?"}
    Q5 -- "Có" --> I
    Q5 -- "Không nhưng test fail" --> X["Kiểm tra timeout, harness, cleanup, observer"]
    X --> H
```

Không dùng sơ đồ như một bộ phân loại tự động tuyệt đối. Nó chỉ hướng dẫn **thu thập bằng chứng theo thứ tự**, từ dependency bên ngoài vào ranh giới của sản phẩm. Một nguyên nhân ban đầu có thể làm phát sinh hàng loạt exception thứ cấp: chẳng hạn Kafka không ready dẫn tới Spring context fail, consumer timeout và assert thiếu projection. Cần tìm **sự kiện lỗi sớm nhất liên quan**, không chỉ dòng “expected 1 but was 0” cuối cùng.

## 5. Phân tích lỗi Docker và Testcontainers

### 5.1. Docker daemon không truy cập được

Biểu hiện thường là Testcontainers báo không tìm thấy môi trường Docker hợp lệ hoặc không thể kết nối Docker endpoint. Phần khởi tạo PostgreSQL/Kafka chưa diễn ra.

**Cần thu thập:** tên CI runner, hệ điều hành, quyền tài khoản chạy test, tình trạng Docker service/socket, cấu hình môi trường Docker và log Testcontainers. Nếu Docker chưa hoạt động, đừng sửa câu SQL hay assertion; chúng chưa có cơ hội chạy.

**Hành động:** sửa quyền truy cập Docker, runner configuration hoặc môi trường runner; dùng runner có container support. Không nên thay Testcontainers bằng mock database chỉ để làm pipeline xanh nếu mục tiêu là kiểm tra PostgreSQL thật.

### 5.2. Image không tải được

Dấu hiệu: lỗi truy vấn registry, image tag không tồn tại, DNS, TLS registry, giới hạn rate hoặc timeout khi pull. Container chưa có instance chạy.

**Hành động:** kiểm tra image/tag, registry, proxy và chính sách pull của CI; pin image version phù hợp để tái lập. Retry một lần đối với gián đoạn registry có bằng chứng chỉ là tạm thời có thể hợp lý, nhưng không làm mất dấu log pull gốc hoặc coi retry pass là chứng minh không có vấn đề.

### 5.3. Container started nhưng service chưa ready

Container `running` chỉ có nghĩa process/container đang tồn tại, **không bảo đảm** PostgreSQL nhận JDBC, Kafka chấp nhận producer hoặc Redis đã sẵn sàng.

**Phân biệt:**

- **Startup/liveness:** process tồn tại.
- **Readiness:** process có thể nhận yêu cầu phù hợp để test tiếp tục.
- **Functional correctness:** sau khi ready, process xử lý yêu cầu đúng hay không.

Testcontainers có wait strategy và cơ chế khởi động tích hợp của module. Dùng điều kiện readiness phù hợp với dependency, chẳng hạn PostgreSQL có thể nhận kết nối và Kafka broker truy cập được bootstrap server. Không thay bằng `Thread.sleep(10000)` vì chạy nhanh sẽ lãng phí, chạy chậm vẫn có thể fail.

### 5.4. Container dừng giữa chừng

Nếu container đã sẵn sàng và phục vụ một phần scenario rồi dừng, cần xác định tại sao:

- OOM kill, disk full, process crash của dependency.
- Một test/helper tự stop container quá sớm.
- Mismatch vòng đời giữa `@Container` per-class và Spring context cache.
- Lỗi configuration của dependency do test cung cấp.

Trạng thái container và exit code là bằng chứng quan trọng, nhưng nếu **code sản phẩm gây workload khiến dependency crash** thì chưa thể chỉ gọi đó là lỗi hạ tầng; cần phân tích tác nhân gây lỗi.

## 6. Phân tích Spring TestContext, datasource và migration

### 6.1. “Failed to load ApplicationContext” chưa phải kết luận

Spring TestContext khởi tạo context trước khi test method được gọi. Dòng đầu của stack trace thường chỉ cho biết **bước nào thất bại**, còn root cause có thể là:

- `BeanCreationException` từ thiếu cấu hình bean hoặc dependency cycle.
- Datasource URL sai, credentials sai, không kết nối được database.
- Migration lỗi SQL/schema.
- Port HTTP mà ứng dụng cần đã bị chiếm nếu không dùng random port.
- Bean HTTP client thiếu base URL; profile test chưa đặt property.
- Container đã dừng nhưng cached Spring context vẫn giữ endpoint cũ.

Hãy đọc **root cause sâu nhất có liên quan** cùng log ngay trước nó, rồi đối chiếu owner của cấu hình. Không gán tất cả `ApplicationContext` failure cho CI chỉ vì test method chưa bắt đầu.

### 6.2. Migration lỗi: hạ tầng hay sản phẩm?

Giả sử PostgreSQL container ready nhưng Flyway/Liquibase fail khi chạy:

```text
ERROR: column "status" of relation "orders" does not exist
```

Nếu migration là một phần của code sản phẩm và lỗi tái hiện trên engine/version dự kiến thì có bằng chứng mạnh về **lỗi schema hoặc thứ tự migration của sản phẩm**. Ngược lại, nếu test dùng nhầm schema, database còn dữ liệu từ suite khác, hoặc chưa apply migration vì test profile sai, nguyên nhân có thể nằm ở **setup test**.

Cách điều tra:

1. Xác minh database đang kết nối thực sự là instance Testcontainers đã provision.
2. Kiểm tra migration nào chạy, thứ tự, kết quả và schema đích.
3. So sánh trạng thái schema dự kiến với trạng thái hiện tại sau từng bước.
4. Tách lỗi câu lệnh migration/compatibility khỏi lỗi seed fixture/cleanup.
5. Ghi bằng chứng và phân loại theo nguyên nhân đã xác nhận.

### 6.3. URL và credentials

Với Testcontainers, PostgreSQL thường được ánh xạ tới host/port động. Đừng giả định database luôn ở `localhost:5432`. Nên lấy động:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Đây là cách truyền dependency endpoint vào Spring TestContext. Nếu app vẫn kết nối DB khác, kiểm tra property precedence, profile, bean datasource tự cấu hình hoặc context cache. Sửa đúng đường cấu hình gây sai; không tăng timeout để che một URL không tồn tại.

## 7. Ví dụ kiểm thử tích hợp: quan sát đúng ranh giới

Giả sử một ứng dụng Spring Boot cung cấp:

- `POST /api/orders` nhận `requestId`, `sku` và `quantity` hợp lệ, trả `201 Created` với `id`.
- `OrderService` tạo đơn và dùng repository thật ghi bảng `orders`.
- Flyway/Liquibase đã khởi tạo schema tương ứng trên PostgreSQL.

Ví dụ minh họa cách **để lỗi hạ tầng nổi rõ ở setup**, sau đó xác nhận nghiệp vụ ở HTTP và database. Tên entity, controller, schema và DTO cần điều chỉnh theo dự án; không có ứng dụng tương ứng thì đoạn code không thể chạy độc lập. Ví dụ dùng Java 17+, Spring Boot, JUnit Jupiter, Testcontainers và AssertJ.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpDatabaseIT {

    // Khởi tạo dependency thật ở môi trường test.
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createOrder_returns201_andPersistsRequestedData() {
        requestId = "it-" + UUID.randomUUID();
        var request = new CreateOrderRequest(requestId, "SKU-42", 2);

        // ACT: request đi qua HTTP server và service thật.
        ResponseEntity<OrderResponse> response =
            http.postForEntity(
                "/api/orders", request, OrderResponse.class
            );

        // ASSERT: kỳ vọng về hợp đồng API.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();

        Long orderId = response.getBody().id();
        assertThat(orderId).isNotNull();
        assertThat(response.getBody().requestId())
            .isEqualTo(requestId);

        // ASSERT: dữ liệu đã được lưu trong PostgreSQL.
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE id = ? AND request_id = ?
                  AND sku = ? AND quantity = ?
            """,
            Long.class, orderId, requestId, "SKU-42", 2
        );
        assertThat(count).isEqualTo(1L);
    }

    @AfterEach
    void cleanup() {
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderResponse(Long id, String requestId) {}
}
```

### 7.1. Đọc các điểm thất bại

| Vị trí thất bại | Bằng chứng trực tiếp | Cần điều tra |
|---|---|---|
| `postgres` không start được | Testcontainers báo lỗi provisioning/startup | Docker, image, disk, network, port, container logs. |
| Context không khởi tạo | Spring stack trace trước test method | Bean/config, datasource, migration, container lifecycle. |
| `postForEntity` không kết nối được | Lỗi HTTP/TCP | Embedded server ready chưa, cổng/base URL, context, client. |
| Response khác `201` | HTTP status/body thật | Routing, validation, security, service, lỗi server. |
| `jdbc.queryForObject` ném lỗi SQL | DB đã được gọi nhưng truy vấn không thành công | Schema, mapping, migration, datasource, query test probe. |
| `count == 0` | Row kỳ vọng không có trên DB đang đọc | Transaction commit, mapping, source DB, request ID, service. |
| Cleanup SQL thất bại | Teardown lỗi | FK, thứ tự xóa dữ liệu, mất kết nối, side effect async. |

**Điều quan trọng:** không chỉ dùng tên exception để phân loại. `Connection refused` ở `postForEntity` có thể do embedded server không khởi động, nhưng nếu ứng dụng được thiết kế chạy server trên cổng thật và cấu hình sai binding thì cần điều tra cả code/config của sản phẩm.

### 7.2. Giới hạn bằng chứng của ví dụ

Đây là bài test **HTTP → Spring application → PostgreSQL**. Nó không tự kiểm tra Kafka, payment API hay external provider. Nếu ứng dụng tạo outbox rows, order items hoặc phát event bất đồng bộ, cleanup ở ví dụ cần được mở rộng theo quan hệ dữ liệu và thời điểm consumer xử lý. Không dùng ví dụ tối giản để khẳng định toàn bộ hệ thống đã được test xuyên suốt.

`@Transactional` trên test HTTP **không rollback** transaction của request chạy ở luồng server. Vì vậy dùng cleanup rõ ràng, database/schema cô lập hoặc container theo suite; đừng nhầm dữ liệu cũ với lỗi sản phẩm. Nếu cleanup fail vì database mất kết nối, ghi nhận đây là một **lỗi thứ cấp** có thể phát sinh sau lỗi chính.

## 8. Phân tích lỗi tích hợp qua HTTP, database và messaging

### 8.1. HTTP response bất thường

Giả sử backend trả `404` khi test gọi `POST /api/orders`:

- Kiểm tra request thực đi đến đâu (base URL, path, HTTP method, routing).
- Đọc log controller và filter để biết request có vào ứng dụng chưa.
- Nếu `TestRestTemplate` trỏ đúng ứng dụng và endpoint đã bị xóa/đổi sai contract, đó là lỗi tích hợp hoặc regression API.
- Nếu test driver gõ nhầm path còn product contract chính xác, đó là lỗi test harness.
- Nếu request tới một service khác vì gateway/test DNS cấu hình sai, điều tra môi trường và đường route.

Nếu trả `401/403`, phân biệt token fixture thiếu/hết hạn với sản phẩm xử lý security sai. Nếu trả `500`, lấy trace cùng request ID và nguyên nhân phía server; HTTP 500 là **triệu chứng**, không phải nguyên nhân cuối cùng.

### 8.2. Database trả lỗi khi đang thực thi nghiệp vụ

Ví dụ database healthy, migration đã chạy, nhưng server log:

```text
org.postgresql.util.PSQLException:
ERROR: null value in column "customer_id" violates not-null constraint
```

Nếu request có `customerId` hợp lệ và controller/service làm mất trường khi mapping, đây là bằng chứng nghiêng về lỗi tích hợp sản phẩm. Nếu fixture tạo request thiếu `customerId` trái với tiền điều kiện scenario, đó có thể là lỗi test. Xác định **giá trị đầu vào, đường mapping, SQL thật và constraint** trước khi quyết định.

### 8.3. Kafka broker không ready so với consumer sai

Hai thất bại đều có thể kết thúc bằng “projection not found”:

| Tình huống | Dấu vết cần xem | Nhận định ban đầu |
|---|---|---|
| Kafka broker không thể start/ready | Container exit, broker log, bootstrap connection failure | Hạ tầng hoặc cấu hình broker test. |
| Producer dùng bootstrap server sai | Cấu hình `spring.kafka.bootstrap-servers`, client log | Test/app config sai; xác định owner. |
| Producer publish sai topic | Producer log, broker topic/record | Lỗi contract sản phẩm nếu topic mong đợi đã được đặc tả. |
| Consumer deserialize lỗi event hợp lệ | Consumer stack trace, schema version, record | Lỗi tích hợp message/consumer. |
| Consumer chưa subscribe khi test bắt đầu quan sát | Assignment, listener readiness, test consumer group | Lỗi setup/readiness hoặc race test. |
| Consumer xử lý đúng nhưng assertion đọc DB khác | JDBC URL/probe, schema/tenant | Lỗi test probe/cấu hình. |
| Consumer retry hợp lệ nhưng timeout test quá ngắn | Thời gian xử lý đo được, retry logs | Cần điều chỉnh deadline theo hợp đồng và mục tiêu test. |

**Không thay `Thread.sleep(5000)` bằng `Thread.sleep(30000)` để xử lý mọi lỗi.** Chờ một điều kiện quan sát được và đặt deadline hữu hạn:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        long count = projectionRepository
            .countByRequestId(requestId);
        assertThat(count).isEqualTo(1L);
    });
```

Đoạn code giả định repository/projection được triển khai trong ứng dụng test. Khi timeout, cần log topic, partition, consumer group, record key/eventId, exception của listener và transaction commit. Bản thân `ConditionTimeoutException` chỉ nói điều kiện không đạt trước deadline; nó **không chứng minh** rằng broker hỏng.

### 8.4. Dịch vụ ngoài và HTTP stub

Nếu `PaymentGateway` được thay bằng WireMock, hai trường hợp cần phân biệt:

- WireMock server không start/không bind được port: lỗi cung cấp dependency stub hoặc cấu hình môi trường test.
- WireMock đã nhận request nhưng app gửi sai path/header/JSON hoặc không xử lý HTTP 200 hợp lệ: lỗi tích hợp HTTP client theo hợp đồng stub.
- Stub đưa dữ liệu mâu thuẫn hợp đồng provider: test harness sai, dù client fail.

Một HTTP stub có thể giúp test tái lập lỗi timeout/5xx, nhưng **không chứng minh provider production hiện hoạt động đúng**. Phải ghi rõ đường nào dùng dependency thật và đường nào được mô phỏng.

## 9. Evidence pack: thông tin cần giữ khi CI thất bại

Để người không trực tiếp chạy test cũng phân loại được, lưu gói bằng chứng nhỏ, tập trung đúng ranh giới:

| Loại bằng chứng | Nội dung nên giữ | Lưu ý |
|---|---|---|
| JUnit report | Test class/method, timestamp, duration, exception chain, assertion expected/actual | Giữ nguyên root cause và suppressed exceptions. |
| CI runner | Runner ID/OS, CPU/RAM/disk, Docker availability, cấu hình cấp phát resource | Không đưa secret hoặc token. |
| Testcontainers | Image/tag, container IDs, lifecycle, exit code, startup logs, wait strategy outcome | ID có thể thay đổi giữa lần chạy; gắn với job ID. |
| Spring startup | Active profiles, bean/config error, selected datasource URL đã che credentials, migration status | Tránh log toàn bộ biến môi trường hoặc mật khẩu. |
| HTTP | Method, path, status, correlation ID, thời điểm request/response | Che Authorization, cookie, PII và payload nhạy cảm. |
| PostgreSQL | SQLState, lỗi constraint/query, schema/version, thông tin transaction khi hữu ích | Không dump toàn bộ dữ liệu thật. |
| Kafka/message | Topic, partition, offset, key/eventId, consumer group, lỗi serializer/listener | Chỉ log payload tối thiểu, đã xử lý dữ liệu nhạy cảm. |
| Fixture/cleanup | ID được tạo, bước seed, cleanup thực thi hay không | Giúp phát hiện dữ liệu cũ hoặc conflict giữa test. |

### 9.1. Kết nối dấu vết theo cùng một ID

Khi có request HTTP và Kafka, sinh một `requestId` duy nhất cho scenario và đưa vào log/correlation metadata phù hợp:

```text
CI job: build-1842
Test: OrderCreatedIT.validOrderReachesProjection
requestId: it-91a3...
POST /api/orders -> HTTP 201, orderId=9321
orders row -> found: orderId=9321
outbox -> created: eventId=evt-b7...
Kafka orders.created -> partition=2, offset=187
consumer -> failure: invalid field type in event payload
projection -> missing at 20s
```

Theo dấu trên, đã có bằng chứng DB và broker xử lý được một phần luồng, đồng thời có lỗi deserialize tại consumer. Không nên gắn nhãn “Kafka infra failed” chỉ vì assertion projection timeout.

### 9.2. Chú ý lỗi gốc và lỗi phát sinh sau

Ví dụ test gọi API bị lỗi SQL vì mapping sai; sau đó `@AfterEach` cố cleanup khi transaction đã abort và lại ném thêm lỗi. Hãy giữ stack trace của **lỗi đầu tiên**, lỗi teardown bổ sung và timeline. Nếu chỉ nhìn ngoại lệ cleanup cuối, có thể sửa nhầm helper mà bỏ qua lỗi nghiệp vụ.

## 10. Thiết kế CI để lỗi được định vị theo giai đoạn

Một pipeline rõ giai đoạn có thể mô tả như sau:

```text
Stage A — Runner preflight
  Kiểm tra Docker khả dụng, disk/memory budget và network policy.
  Nếu fail: đánh dấu provisioning failed với log runner.

Stage B — Dependency provisioning
  Testcontainers kéo image, start PostgreSQL/Kafka, đợi readiness.
  Nếu fail: lưu container logs và start exception.

Stage C — Application bootstrap
  Spring context, migration, HTTP server, listeners được khởi động.
  Nếu fail: giữ bean/migration root cause và property source.

Stage D — Integration scenarios
  Tạo fixture, kích hoạt HTTP/service/message, quan sát DB/broker,
  assert kết quả và cleanup.
  Nếu fail: lưu JUnit assertion, requestId, traces và artifacts.

Stage E — Report
  Gắn nhãn tạm thời dựa trên bằng chứng, owner điều tra,
  không tự đổi mọi test fail thành infra.
```

Đây là **phân đoạn trách nhiệm**, không yêu cầu phải tạo năm job CI độc lập. Nếu test framework không thực thi được phương thức test vì `ApplicationContext` fail, report phải thể hiện nó là lỗi bootstrap và giữ root cause, thay vì tạo một assertion giả.

### 10.1. Phân tách kết quả infrastructure và product

Có thể sử dụng các trạng thái triage:

- `INFRA_PROVISIONING`: tài nguyên không được cấp hoặc không start, có log hỗ trợ.
- `TEST_SETUP`: fixture, script, helper hoặc observer sai.
- `PRODUCT_INTEGRATION`: đường sản phẩm đi qua dependency sẵn sàng nhưng không đáp ứng hợp đồng.
- `UNDETERMINED`: chưa đủ dấu vết; cần thông tin bổ sung.
- `ENVIRONMENT_CONTRACT`: cấu hình giữa ứng dụng và môi trường test không khớp; cần xác định owner (app, CI, platform).

Đây là **nhãn điều tra**, không nên ghi đè trạng thái pass/fail gốc của JUnit. Một test fail do sản phẩm vẫn phải fail trên CI; một test không chạy được vì provisioning cần được trình bày rõ là **không có kết quả kiểm chứng sản phẩm**, chứ không phải “sản phẩm pass”.

### 10.2. Retry đúng đối tượng và đúng mục đích

Retry có thể phù hợp với **provisioning tạm thời có bằng chứng**, ví dụ pull image gặp lỗi network thoáng qua. Retry cũng có thể là hành vi **nghiệp vụ** cần kiểm thử, ví dụ HTTP client retry HTTP 503 đúng chính sách.

Không dùng retry nguyên cả integration test chỉ để coi lần thứ hai pass là thành công. Nếu vẫn cần retry để thu thập dữ liệu flakiness, hãy ghi cả lần đầu thất bại và kết quả chạy lại; phân tích root cause. Một test pass sau retry không xóa được bằng chứng race condition, fixture leak hoặc lỗi kết nối không ổn định.

### 10.3. Đặt timeout theo từng lớp

| Timeout | Áp dụng cho | Khi vượt hạn cần quan sát |
|---|---|---|
| Container startup | Docker/image/start service/wait strategy | Container exit/log, wait condition, runner resource. |
| Application bootstrap | Spring context, migrations, listener readiness | Root cause bean, SQL, config hoặc broker connection. |
| HTTP client connect/read | Socket và response | App server readiness, handler latency, network. |
| Async polling | Consumer/event/projection | Broker record, group assignment, consumer error, DB commit. |
| Toàn bài test | Giới hạn thời gian suite/CI | Timeline để biết bước nào treo; đừng chỉ tăng timeout tổng. |

Một deadline toàn cục quá ngắn có thể cắt ngang quá trình khởi tạo và tạo ra biểu hiện lỗi ở giai đoạn khác. Nên đo thời gian bình thường và đặt ngân sách hợp lý, có log từng giai đoạn.

## 11. Fixture, transaction và cô lập dữ liệu: lỗi dễ bị nhầm là hạ tầng

### 11.1. Fixture bị rò rỉ tạo “lỗi ngẫu nhiên”

Hai test cùng chèn `requestId="ORDER-1"` có thể bị unique constraint dù PostgreSQL và app đều đúng. Đây là lỗi thiết kế fixture/cô lập.

Giải pháp:

- Dùng ID/khóa duy nhất theo lượt test, gắn với request hoặc event.
- Đảm bảo test không phụ thuộc thứ tự thực thi.
- Dùng schema/database riêng khi chạy song song có nguy cơ tranh chấp.
- Dọn state khi fail, không chỉ ở happy path.
- Kiểm tra listener hoặc công việc async đã dừng/hoàn tất trước khi cleanup.

### 11.2. Transaction boundary làm teardown sai

Với Spring TestContext, `@Transactional` có thể rollback thay đổi do test gọi service đồng bộ cùng luồng và tham gia transaction ấy. Nhưng test gọi HTTP qua `RANDOM_PORT` dùng luồng server khác; transaction HTTP độc lập và có thể đã commit. Consumer Kafka xử lý ở luồng khác cũng có transaction riêng.

Do đó, nếu test HTTP tạo row và test tiếp theo vấp duplicate key, chưa thể quy “PostgreSQL giữ state lạ”. Cần xem cleanup, ID fixture, transaction commit/rollback và phạm vi DB sử dụng.

### 11.3. Database read path sai

Nếu server ghi vào PostgreSQL container A nhưng assertion probe đọc container B, test có thể thấy row rỗng dù logic sản phẩm đúng. Kiểm tra JDBC URL của application datasource và test `JdbcTemplate`, schema/tenant và transaction isolation. Đừng in nguyên credential vào log; chỉ ghi host/port/database/schema đã được che thông tin nhạy cảm.

### 11.4. Context cache và vòng đời container

Spring TestContext có thể cache `ApplicationContext` giữa nhiều test class; Testcontainers `@Container` static quản lý container theo class. Nếu class A dừng PostgreSQL nhưng context được cache và dùng lại ở class B, datasource có thể trỏ tới cổng không còn sống. Đây là lỗi phối hợp vòng đời **test harness**, thường chỉ xảy ra khi chạy cả suite.

Lựa chọn khắc phục gồm: thiết kế container/context cùng phạm vi sống, giảm chia sẻ context giữa cấu hình khác nhau hoặc cấp phát riêng cho suite. Không nên sửa query SQL để đối phó lỗi kết nối đến container đã dừng.

## 12. Bài thực hành: điều tra năm sự cố CI

Giả sử suite `OrderIntegrationIT` dùng Spring Boot, PostgreSQL Testcontainers và Kafka Testcontainers để xác minh API tạo order, outbox và consumer projection. Hãy phân loại sơ bộ và nêu bằng chứng cần thu.

### Sự cố A — Không tìm thấy Docker

```text
Could not find a valid Docker environment
org.testcontainers.dockerclient.DockerClientProviderStrategy
```

**Nhận định:** rất có thể lỗi runner/provisioning; scenario chưa chạy. Cần kiểm tra Docker endpoint/daemon/permissions và cấu hình CI. Không dùng lỗi này làm bằng chứng service tạo order sai.

### Sự cố B — PostgreSQL đã healthy nhưng migration fail

```text
Flyway migration V14 failed
ERROR: relation "order_items" does not exist
```

**Nhận định:** không đủ cơ sở gọi lỗi hạ tầng. PostgreSQL đã sẵn sàng; cần xem migration V14, thứ tự và schema đích. Nếu thay đổi migration sản phẩm bỏ sót bảng, đây là lỗi tích hợp/schema. Nếu test cấu hình chạy sai schema hoặc thiếu migration fixture, thuộc setup. Thu log SQL và version schema.

### Sự cố C — HTTP 201, DB có row, consumer không tạo projection

```text
POST /api/orders -> 201
SELECT COUNT(*) FROM orders ... -> 1
Awaitility ConditionTimeoutException after 20s
```

**Nhận định:** timeout là dấu hiệu thiếu outcome, chưa chỉ ra nguyên nhân. Cần xem outbox, Kafka broker/topic, producer record, consumer group, deserialize/handler log và transaction. Nếu record đến broker và consumer ném exception mapping, lỗi tích hợp sản phẩm. Nếu broker chưa ready hoặc test không bật consumer, có thể là setup.

### Sự cố D — Test chạy riêng pass, chạy song song fail unique key

```text
ERROR: duplicate key value violates unique constraint "orders_request_id_key"
Key (request_id)=(ORDER-1) already exists
```

**Nhận định:** kiểm tra fixture dùng khóa chung, cleanup và scope database. Đây thường là lỗi cô lập test, nhưng nếu hợp đồng sản phẩm phải idempotent khi nhận cùng request ID thì cần test riêng để xác định behavior mong đợi.

### Sự cố E — Inventory stub nhận request nhưng path sai

```text
Expected POST /inventory/reserve
Actual POST /inventory/reservations
HTTP 404 returned by WireMock
```

**Nhận định:** nếu stub khớp contract đã thống nhất, HTTP client sản phẩm đã gọi sai path. Nếu stub cũ và provider contract đã đổi hợp lệ, bộ test/contract cần cập nhật. Thu specification/schema version và cấu hình base URL trước khi kết luận.

### Phiếu báo cáo mẫu

```text
CASE: OrderIntegrationIT.validOrderReachesProjection
PHASE: Scenario execution / async assertion
OBSERVED: HTTP 201; orders row persisted;
          projection missing after 20 seconds
DEPENDENCY STATUS: PostgreSQL ready; Kafka container running
EVIDENCE: requestId, orderId, outbox row, topic, partition/offset,
          consumer group, handler exception, JUnit stack trace
PRELIMINARY_CLASS: UNDETERMINED
NEXT CHECK: Did Kafka receive the OrderCreated event?
OWNER: Assigned after tracing producer and consumer logs
OUTCOME: Test failed; product behavior not yet verified
```

Điểm mạnh của cách báo cáo này là **dựa trên chứng cứ và có bước kiểm tra tiếp theo**. Nó không biến một timeout thành phán đoán chắc chắn.

## 13. Checklist chẩn đoán khi integration test đỏ

Trước khi quyết định nguyên nhân, hãy kiểm tra:

- [ ] Đã xác định lần thất bại đầu tiên theo timeline, không chỉ exception cuối?
- [ ] Docker/runner có đủ quyền và tài nguyên để tạo dependency?
- [ ] Image/tag đúng, pull và create container có thành công?
- [ ] Container `running` và readiness của service có được phân biệt?
- [ ] Spring `ApplicationContext` khởi tạo được không; root cause là bean, config, datasource hay migration?
- [ ] Ứng dụng và probe test dùng đúng dependency endpoint/schema/credentials?
- [ ] Fixture có dữ liệu hợp lệ, ID riêng và không phụ thuộc test trước?
- [ ] Scenario thật sự đi qua HTTP/service/database/broker dự kiến?
- [ ] Assertion quan sát đúng contract, không dùng mock để suy ra kết quả dependency thật?
- [ ] Khi async timeout, đã xem record/topic/group, consumer log và transaction?
- [ ] Timeout, wait strategy, context cache và container lifecycle hợp lý?
- [ ] Cleanup có hoạt động sau fail, có dữ liệu chưa dọn từ test trước?
- [ ] Report lưu root cause, startup log, SQLState, HTTP trace, correlation ID cần thiết?
- [ ] Nhãn phân loại theo nguyên nhân đã xác minh; chấp nhận `UNDETERMINED` khi thiếu dữ liệu?
- [ ] Một lần retry thành công có được ghi lại như dữ liệu flakiness thay vì xóa lỗi trước?
- [ ] Đã xác định test sản phẩm **chưa chạy được** hay **đã chạy và sai outcome**?

## 14. Câu hỏi tự kiểm tra

**1. Nếu Testcontainers không tải được PostgreSQL image, có thể nói service ghi dữ liệu sai không?** Không. Không có database sẵn sàng để thực thi đường ghi; đây là dấu hiệu lỗi provisioning, cần log image/registry/runner.

**2. “Failed to load ApplicationContext” có luôn là lỗi hạ tầng không?** Không. Nó có thể do property môi trường, lỗi bean wiring của sản phẩm, migration sai, test profile hoặc dependency chưa ready. Phải đọc root cause.

**3. Nếu container healthy nhưng consumer Kafka không deserialize được event hợp lệ, lỗi thuộc nhóm nào?** Thường là lỗi tích hợp của sản phẩm ở message contract/consumer; cần xác minh schema version và record đầu vào thật.

**4. Nếu test pass đơn lẻ nhưng fail khi chạy suite do request ID cố định, nên sửa đâu?** Sửa fixture/cô lập/cleanup của test, không tăng timeout và không đổ lỗi cho PostgreSQL.

**5. Vì sao `ConditionTimeoutException` từ Awaitility không đủ để khẳng định broker hỏng?** Timeout chỉ nói kết quả cuối chưa đạt; có thể do producer, consumer, transaction, test observer, readiness hoặc business logic.

**6. Retry toàn test cho đến khi pass có khắc phục nguyên nhân không?** Không. Retry có thể che race condition hay leak; chỉ nên retry khi có chính sách và bằng chứng rõ, luôn lưu lần fail đầu.

**7. Nếu migration lỗi do SQL không tương thích PostgreSQL test đúng engine/version, đây có phải lỗi provisioning?** Thường không. Dependency đã ready; cần xem lỗi migration/sản phẩm hoặc cách fixture cấu hình schema để phân loại chính xác.

**8. Vì sao phải tách lỗi cleanup khỏi lỗi gốc?** Vì teardown có thể thất bại sau một assertion hoặc exception khác; nếu không bảo toàn thứ tự và lỗi đầu tiên, quá trình điều tra sẽ sai hướng.

**Kết luận:** Điều quyết định cách phân biệt lỗi hạ tầng và lỗi tích hợp sản phẩm là **bằng chứng về ranh giới đã sẵn sàng và hành vi nào thực sự được thực thi**. Hãy quan sát lần lượt Docker/Testcontainers, readiness, Spring TestContext, migration/fixture, HTTP–service–database–messaging và assertion; sau đó xác định nguyên nhân thực tế cùng giới hạn của kết luận. Một bộ test tích hợp chất lượng cao không chỉ phát hiện lỗi, mà còn giúp nhóm biết phải sửa ở hạ tầng, mã sản phẩm hay chính kiến trúc test, đồng thời giữ pipeline CI có tín hiệu đáng tin.
