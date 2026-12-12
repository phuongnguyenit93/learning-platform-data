# Phân biệt mã hỗ trợ thao tác với assertion về kết quả

## 1. Vì sao phải tách hai loại mã trong kiểm thử tích hợp?

Một bài kiểm thử tích hợp thường phải làm nhiều việc trước khi đánh giá kết quả: khởi tạo Spring TestContext, cấp phát database bằng Testcontainers, tạo fixture, gửi HTTP request, chờ consumer xử lý message, đọc lại bản ghi, rồi dọn dẹp dữ liệu. Những việc này dễ khiến phần quan trọng nhất của bài test bị lẫn trong nhiều dòng mã: **hệ thống thực sự cần chứng minh điều gì?**

Trong chương **Kiến trúc mã kiểm thử** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là thiết kế kiểm thử cho tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**, sử dụng **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để bộ test ổn định trên CI. Muốn đạt mục tiêu đó, cần phân biệt hai nhóm trách nhiệm:

- **Mã hỗ trợ thao tác (*test support / orchestration code*)**: chuẩn bị điều kiện đầu vào, kích hoạt hệ thống, giao tiếp với dependency, quan sát trạng thái, đợi xử lý và dọn tài nguyên.
- **Assertion về kết quả (*outcome assertions*)**: phát biểu điều kiện đúng/sai mà test dùng để phán định hành vi của hệ thống dưới những đầu vào đã cho.

Điểm cốt lõi: **helper thực hiện công việc và trả lại dữ liệu quan sát được; assertion diễn đạt kỳ vọng và quyết định test pass/fail**. Khi hai phần tách rõ, người đọc có thể nhìn vào bài test và biết ngay *Given* là gì, *When* đã làm gì, *Then* cần đúng ra sao.

Ví dụ:

```java
// Hỗ trợ: tạo đầu vào và thực hiện thao tác.
String requestId = fixtures.newRequestId();
ResponseEntity<OrderResponse> response =
    ordersApi.createOrder(new CreateOrderRequest(requestId, "SKU-42", 2));
List<OrderRow> rows = orderDb.findByRequestId(requestId);

// Assertion: phát biểu hợp đồng nghiệp vụ.
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
assertThat(rows).hasSize(1);
assertThat(rows.get(0).quantity()).isEqualTo(2);
```

Nếu đổi kỳ vọng từ `201` sang `202`, nơi chỉnh sửa phù hợp thường là **assertion của scenario** (và hợp đồng được yêu cầu), không phải một HTTP helper âm thầm kiểm tra status bên trong.

### Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện đúng phần **Arrange / Act / Assert / Cleanup** trong bài JUnit tích hợp.
2. Thiết kế fixture, API driver, database probe, message probe và cleanup helper mà không làm mất ý nghĩa assertion.
3. Phân biệt assertion trên kết quả quan sát được, assertion trên tương tác mock và lỗi do hạ tầng/fixture.
4. Viết test Spring Boot với PostgreSQL Testcontainers, HTTP thực và đối chiếu dữ liệu ở lớp persistence.
5. Sử dụng Awaitility khi có async messaging mà vẫn giữ điều kiện thành công rõ ràng.
6. Review một bài test để nhận ra **assertion bị giấu**, kỳ vọng được dựng từ output thật, retry che lỗi và vấn đề cô lập dữ liệu.

## 2. Ranh giới trách nhiệm trong một bài test

Có thể xem bài test như một đặc tả hành vi ngắn, còn các helper là công cụ thực thi đặc tả ấy.

| Câu hỏi | Mã hỗ trợ trả lời | Assertion trả lời |
|---|---|---|
| Điều kiện ban đầu từ đâu? | Fixture tạo customer, dữ liệu tồn kho, request ID duy nhất. | Không nên khẳng định nghiệp vụ thành công chỉ vì fixture đã chạy. |
| Làm thế nào gửi request? | HTTP client/driver gọi `POST /api/orders`. | Response phải có status/header/body nào? |
| Làm thế nào đọc DB? | `JdbcTemplate` hoặc repository probe trả về row/DTO. | Có đúng một row, đúng `requestId` và `quantity` không? |
| Làm thế nào chờ async? | Poll theo thời hạn, truy vấn trạng thái hiện tại. | Projection/event đã đạt kết quả cụ thể chưa? |
| Dữ liệu nào được dọn? | Cleanup xóa record và tài nguyên do test tạo. | Việc cleanup thành công không đồng nghĩa luồng nghiệp vụ pass. |
| Vì sao test thất bại? | Helper có thể ném lỗi khi không kết nối hoặc fixture không tạo được. | Assertion cho biết kỳ vọng nào không khớp dữ liệu quan sát. |

**Không có ranh giới tuyệt đối theo tên lớp.** Một helper có thể thực hiện kiểm tra tiền điều kiện kỹ thuật để tránh gửi request khi Docker chưa sẵn sàng. Nhưng những kiểm tra đó là **điều kiện để chạy test**, không thay thế cho assertion về kết quả hệ thống. Ngược lại, một hàm tên `assertOrderPersisted(...)` là một **assertion helper có chủ đích**, cần đặt đúng phần Then và có tên diễn đạt rõ kỳ vọng; không nên được gọi ngầm trong phương thức `createOrder(...)`.

### Quy tắc thực hành

- **Support action:** có tên động từ thao tác như `createActiveCustomer`, `postOrder`, `findByRequestId`, `readKafkaRecord`, `deleteFixture`.
- **Assertion:** dùng `assertThat(...)`, `assertEquals(...)`, `assertThrows(...)`, `verify(...)` hoặc helper tên `assert...` / `should...` thể hiện điều phải đúng.
- **Đầu vào kỳ vọng:** do scenario định nghĩa độc lập từ kết quả thực tế; không tính `expected` bằng cùng logic đang kiểm tra.
- **Mã shared:** ưu tiên tái sử dụng *cách thao tác* và *cách quan sát*; chỉ gom các assertion chung khi chúng thực sự là cùng một hợp đồng được kiểm tra ở nhiều test.

## 3. Đặt vào mô hình Arrange–Act–Assert

Một thiết kế dễ đọc tuân theo trật tự:

```mermaid
flowchart LR
    A["Arrange\nTạo fixture, cấu hình dependency"] --> B["Act\nGửi HTTP / gọi service / publish message"]
    B --> C["Observe\nĐọc response, DB, broker, projection"]
    C --> D["Assert\nSo sánh với kỳ vọng của scenario"]
    D --> E["Cleanup\nDọn trạng thái kể cả khi fail"]
```

**Arrange:** xác định dữ liệu hợp lệ, tạo prerequisite bằng fixture, cấu hình stub hoặc Testcontainers. Nếu bài test nhằm kiểm tra API tạo khách hàng, không nên gọi chính API tạo khách hàng để âm thầm tạo fixture cho một case mà API đó phải là hành vi được quan sát.

**Act:** kích hoạt một hành vi chính. Ví dụ gọi HTTP `POST /api/orders` qua `TestRestTemplate` để thực sự đi qua HTTP server, controller và service.

**Observe:** đọc response, row database, HTTP stub request journal hoặc kết quả consumer. Đây vẫn là thao tác kỹ thuật: đọc dữ liệu chưa nói dữ liệu ấy **đúng**.

**Assert:** so sánh với các kỳ vọng đã định trước: HTTP `201`, row count bằng 1, `requestId` khớp, consumer tạo đúng projection, không có dữ liệu ngoài ý muốn.

**Cleanup:** xóa hoặc reset dữ liệu test ngay cả khi assertion thất bại; dùng `@AfterEach`, `try/finally`, transaction rollback thích hợp hoặc hủy database/container cô lập.

Trong thực tế, có thể xen kẽ **Observe → Assert** để phát hiện lỗi sớm, rồi quan sát tiếp một ranh giới khác. Không cần biến mỗi bài test thành năm hàm cứng nhắc. Quan trọng là cách đọc **hành vi → bằng chứng → kỳ vọng** luôn hiển lộ.

## 4. Các loại mã hỗ trợ nên có trong test tích hợp

### 4.1. Fixture / builder: tạo trạng thái xuất phát

Fixture chuẩn bị dữ liệu để test bắt đầu với tiền điều kiện đã biết:

```java
final class CustomerFixture {
    private final JdbcTemplate jdbc;

    CustomerFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertActiveCustomer(String customerCode) {
        jdbc.update(
            "INSERT INTO customers(customer_code, active) VALUES (?, true)",
            customerCode
        );
    }
}
```

Fixture ở trên **chỉ tạo dữ liệu**; không khẳng định tạo đơn hàng thành công. Với bảng có constraint, việc insert thất bại là lỗi **setup** cần được báo rõ. Test có thể kiểm tra fixture khi cần chẩn đoán, nhưng không nên nhầm kết quả fixture với kết quả SUT.

**Dữ liệu fixture tốt:** ID riêng cho mỗi lần chạy, giá trị đầu vào cụ thể, chỉ đủ để thỏa điều kiện nghiệp vụ. Nếu dữ liệu được tạo bằng một đường không thuộc mục tiêu (ví dụ SQL seed trực tiếp), cần ghi rõ rằng thao tác seed không chứng minh API tạo customer hoạt động.

### 4.2. Driver / test client: kích hoạt hành vi

Driver đóng gói giao thức kỹ thuật, giữ nguyên quyền quyết định kỳ vọng cho test:

```java
final class OrdersHttpClient {
    private final TestRestTemplate http;

    OrdersHttpClient(TestRestTemplate http) {
        this.http = http;
    }

    ResponseEntity<OrderResponse> create(CreateOrderRequest request) {
        return http.postForEntity(
            "/api/orders", request, OrderResponse.class
        );
    }
}
```

Phương thức `create` **trả lại ResponseEntity** để test tự assert `201`, `400` hoặc `409` theo kịch bản. Nếu helper mặc định ném `AssertionError` khi status khác `201` thì test kiểm tra lỗi validation/duplicate không thể tái sử dụng driver, và kỳ vọng bị giấu khỏi người đọc.

### 4.3. Probe / reader: quan sát trạng thái thực

Một database probe đọc dữ liệu tại ranh giới persistence, tránh mang câu lệnh SQL dài vào mọi test:

```java
record OrderRow(Long id, String requestId, String sku, int quantity) {}

final class OrderDbProbe {
    private final JdbcTemplate jdbc;

    OrderDbProbe(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<OrderRow> byRequestId(String requestId) {
        return jdbc.query(
            """
            SELECT id, request_id, sku, quantity
            FROM orders WHERE request_id = ?
            """,
            (rs, rowNum) -> new OrderRow(
                rs.getLong("id"),
                rs.getString("request_id"),
                rs.getString("sku"),
                rs.getInt("quantity")
            ),
            requestId
        );
    }
}
```

Probe **trả về danh sách**, kể cả danh sách rỗng hoặc nhiều row, để scenario có thể assert `hasSize(1)`. Một helper dùng `LIMIT 1` rồi trả một row có thể vô tình che lỗi tạo hai bản ghi; một helper tự chuyển “không thấy row” thành kết luận “service không lưu” cũng làm giảm khả năng định vị lỗi. Tên và dữ liệu trả về nên đủ rõ để người viết assertion chọn điều kiện đúng.

### 4.4. Waiter: điều phối bất đồng bộ, không ngầm tạo kết quả

Khi chờ message consumer, có thể đưa thời hạn và nhịp poll vào helper dùng chung. Tuy nhiên điều kiện cần đúng nên vẫn là **assertion nhìn thấy được** tại test:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        List<ProjectionRow> rows = projectionDb.byRequestId(requestId);
        assertThat(rows).singleElement()
            .satisfies(row ->
                assertThat(row.status()).isEqualTo("CREATED")
            );
    });
```

Ở đây Awaitility điều phối **lặp thao tác quan sát**; `assertThat` là phán định. Việc assertion nằm trong callback là **có chủ đích**: Awaitility thử lại cho đến khi thành công hoặc hết deadline. Nếu gom hoàn toàn vào `waitUntilReady()` rồi không thấy điều kiện `status == "CREATED"` ở test, rất khó review ý nghĩa thành công của scenario.

### 4.5. Cleanup / resource lifecycle

Hàm `deleteOrderFixture(requestId)` có nhiệm vụ dọn những bản ghi, event và nguồn lực do test tạo. Với test HTTP chạy server ở một luồng riêng, `@Transactional` trên test **không rollback** transaction do server đã commit; cần cleanup thật hoặc database riêng. Khi dùng messaging, không xóa row sớm nếu consumer còn có thể ghi lại trạng thái sau cleanup.

Cleanup nên chạy cả khi test fail, không nuốt lỗi âm thầm. Nếu có ngoại lệ cleanup, giữ nguyên lỗi gốc và báo thêm nguyên nhân dọn dẹp; tránh để retry làm test xanh khi dữ liệu vẫn bẩn.

## 5. Các loại assertion về kết quả

Không phải mọi assertion đều có cùng sức nặng. Hãy chọn loại phù hợp với **mục tiêu kiểm thử**:

| Assertion | Ví dụ | Chứng minh được | Chưa chứng minh |
|---|---|---|---|
| HTTP response | Status `201`; header `Location`; JSON có `requestId` | API trả đúng response trong cấu hình test | Database đã commit nếu chưa quan sát DB |
| Persistence | `orders` có đúng một row, field khớp request | Dữ liệu thật được lưu tại DB đã kết nối | HTTP routing nếu test chỉ gọi service trực tiếp |
| Message transport | Consumer test đọc đúng topic/key/payload | Record đã đi qua broker trong môi trường test | Consumer nghiệp vụ đã cập nhật state |
| Async outcome | Projection cuối có `orderId` và status đúng | Consumer hoặc đường xử lý quan sát được đã tạo kết quả | Mọi lỗi retry/rebalance đều xử lý đúng |
| Mock interaction | `verify(gateway).reserve(...)` | SUT gọi Java interface mock với tham số đã assert | Network, contract HTTP, hành vi provider thật |
| Negative invariant | Không có đơn nhân đôi khi gọi lại cùng `requestId` | Với trường hợp test, dữ liệu không bị nhân đôi | An toàn đồng thời dưới mọi mức tải |

**Assertion về tương tác mock vẫn là assertion**, nhưng đối tượng được khẳng định là **lời gọi vào mock**, không phải kết quả của dependency thật. Trong test tích hợp API–DB, một assertion `verify(repository).save()` là bằng chứng yếu hơn quan sát row PostgreSQL khi mục tiêu là persistence.

### 5.1. Kiểm tra kết quả công khai trước chi tiết cài đặt

Ưu tiên thuộc tính người dùng/hệ thống có thể quan sát:

```java
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
assertThat(stored).hasSize(1);
assertThat(stored.get(0).requestId()).isEqualTo(requestId);
```

Cẩn trọng khi khẳng định thứ tự các private method, số lần gọi repository không có ý nghĩa nghiệp vụ, hay cấu trúc nội bộ có thể đổi qua refactor. Những assert đó có thể làm test thất bại dù hợp đồng ngoài vẫn đúng.

### 5.2. Kỳ vọng phải độc lập với dữ liệu thực nhận

Phản ví dụ:

```java
OrderRow actual = orderDb.byRequestId(requestId).get(0);
assertThat(actual.quantity()).isEqualTo(actual.quantity()); // Luôn đúng.
```

Ví dụ đúng:

```java
int requestedQuantity = 2;
var request = new CreateOrderRequest(requestId, customerCode,
                                     "SKU-42", requestedQuantity);
// ... gọi API và đọc DB ...
assertThat(actual.quantity()).isEqualTo(requestedQuantity);
```

Đối với tính toán tổng tiền, hãy tạo dữ liệu có đầu vào cố định và expected được tính từ **quy tắc nghiệp vụ được đặc tả**; tránh gọi lại chính production calculator để tính expected. Nếu có rounding/BigDecimal, nêu rõ chính sách so sánh (giá trị, scale hay sai số cho phép).

## 6. Ví dụ đầy đủ: helper thao tác HTTP/DB và assertion ngay trong scenario

Giả sử ứng dụng Spring Boot có:

- `POST /api/orders` nhận `requestId`, `customerCode`, `sku` và `quantity`.
- Service kiểm tra customer active rồi lưu bảng `orders` của PostgreSQL.
- Server trả HTTP `201` cùng `id`, `requestId`, `sku` và `quantity`.
- Test sử dụng PostgreSQL thật trong Testcontainers và migration đã tạo bảng `customers(customer_code, active)` cùng `orders(id, request_id, sku, quantity, customer_code)`.

Ví dụ dưới đây cho thấy *cách tổ chức mã*, không phụ thuộc vào một repository ứng dụng cụ thể. Các controller/service và migration nêu trên cần tồn tại trong ứng dụng thì mã mới chạy. Mẫu sử dụng Java 17+, Spring Boot 3.x, JUnit Jupiter, AssertJ, Testcontainers và JdbcTemplate.

```java
import java.util.List;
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
class OrderCreationIT {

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

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;
    private String customerCode;

    @Test
    void createOrder_returns201AndPersistsExactlyOneOrder() {
        // GIVEN: fixture chỉ chuẩn bị trạng thái đầu vào.
        requestId = "it-order-" + UUID.randomUUID();
        customerCode = "it-customer-" + UUID.randomUUID();
        new CustomerFixture(jdbc).insertActiveCustomer(customerCode);

        var request = new CreateOrderRequest(
            requestId, customerCode, "SKU-42", 2
        );
        var ordersApi = new OrdersHttpClient(http);
        var ordersDb = new OrderDbProbe(jdbc);

        // WHEN: thao tác thật qua HTTP server.
        ResponseEntity<OrderResponse> response =
            ordersApi.create(request);

        // THEN (API): expected nằm trực tiếp ở scenario.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        OrderResponse body = response.getBody();
        assertThat(body).isNotNull();
        assertThat(body.id()).isPositive();
        assertThat(body.requestId()).isEqualTo(requestId);
        assertThat(body.sku()).isEqualTo("SKU-42");
        assertThat(body.quantity()).isEqualTo(2);

        // THEN (DB): probe đọc dữ liệu thực, test so sánh.
        List<OrderRow> stored = ordersDb.byRequestId(requestId);
        assertThat(stored).hasSize(1);
        OrderRow row = stored.get(0);
        assertThat(row.id()).isEqualTo(body.id());
        assertThat(row.requestId()).isEqualTo(requestId);
        assertThat(row.sku()).isEqualTo("SKU-42");
        assertThat(row.quantity()).isEqualTo(2);
    }

    @AfterEach
    void cleanup() {
        // Giả định ví dụ không có bảng con/trạng thái async.
        // Nếu có order_items/outbox, phải dọn chúng trước khi xóa orders.
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?", requestId
            );
        }
        if (customerCode != null) {
            jdbc.update(
                "DELETE FROM customers WHERE customer_code = ?",
                customerCode
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String customerCode,
        String sku, int quantity
    ) {}

    record OrderResponse(
        Long id, String requestId, String sku, int quantity
    ) {}

    record OrderRow(
        Long id, String requestId, String sku, int quantity
    ) {}

    // Support: không tự kiểm tra HTTP status hoặc JSON contract.
    static final class OrdersHttpClient {
        private final TestRestTemplate http;

        OrdersHttpClient(TestRestTemplate http) {
            this.http = http;
        }

        ResponseEntity<OrderResponse> create(CreateOrderRequest request) {
            return http.postForEntity(
                "/api/orders", request, OrderResponse.class
            );
        }
    }

    // Support: không assert có/không có row.
    static final class OrderDbProbe {
        private final JdbcTemplate jdbc;

        OrderDbProbe(JdbcTemplate jdbc) {
            this.jdbc = jdbc;
        }

        List<OrderRow> byRequestId(String requestId) {
            return jdbc.query(
                """
                SELECT id, request_id, sku, quantity
                FROM orders
                WHERE request_id = ?
                """,
                (rs, i) -> new OrderRow(
                    rs.getLong("id"),
                    rs.getString("request_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity")
                ),
                requestId
            );
        }
    }

    // Support: seed fixture; không khẳng định nghiệp vụ tạo order.
    static final class CustomerFixture {
        private final JdbcTemplate jdbc;

        CustomerFixture(JdbcTemplate jdbc) {
            this.jdbc = jdbc;
        }

        void insertActiveCustomer(String code) {
            jdbc.update(
                """
                INSERT INTO customers(customer_code, active)
                VALUES (?, true)
                """,
                code
            );
        }
    }
}
```

### 6.1. Đọc cấu trúc bài test theo mục đích

- **Given:** test tạo `requestId`, `customerCode` duy nhất; `CustomerFixture` chỉ chèn customer hợp lệ.
- **When:** `OrdersHttpClient.create(...)` gọi API qua socket HTTP đến embedded server chạy ở cổng ngẫu nhiên.
- **Then API:** assertion trên `ResponseEntity` xác nhận status, ID và các field mà client nhìn thấy.
- **Then database:** `OrderDbProbe` truy vấn PostgreSQL thật; assertion khẳng định đúng một row và đối chiếu cùng đầu vào/response.
- **Cleanup:** `@AfterEach` xóa dữ liệu đã commit theo ID của test. Không dựa vào rollback của transaction JUnit vì HTTP server xử lý ở luồng khác.

**Lợi ích kiến trúc:** nếu URL đổi từ `/api/orders` sang `/v2/orders`, sửa cách thao tác trong `OrdersHttpClient`; nếu nghiệp vụ chuyển sang trả `202 Accepted`, đổi kỳ vọng của scenario; nếu schema cột đổi, sửa `OrderDbProbe`. Mỗi thay đổi có vị trí rõ ràng và ít tác động ngoài ý muốn.

### 6.2. Những giới hạn cần ghi rõ

Bài test chứng minh **API và database** trong môi trường Testcontainers, với dữ liệu đầu vào và schema đã giả định. Nó chưa kiểm tra messaging, payment provider hay hiệu năng. Nếu flow thật phát event, phải bật và kiểm tra broker/consumer hoặc định nghĩa rõ event publisher bị thay và những dữ liệu phụ cần dọn. Không dùng bản minh họa này làm bằng chứng rằng mọi dependency của production đã được chạy.

## 7. Phản ví dụ: helper vừa thao tác vừa khẳng định kết quả

Một thiết kế khó bảo trì thường trông như sau:

```java
// KHÔNG NÊN: tên helper che mất các kỳ vọng ở Then.
OrderResponse createSuccessfulOrder(CreateOrderRequest request) {
    var response =
        http.postForEntity("/api/orders", request, OrderResponse.class);
    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(orderRepository.count()).isGreaterThan(0);
    return response.getBody();
}

@Test
void orderIsCreated() {
    createSuccessfulOrder(validRequest());
}
```

Vấn đề:

1. **Không thấy hợp đồng ngay trong test:** người đọc không biết đã assert HTTP status và database hay chỉ gửi request.
2. **Tái sử dụng sai:** test trường hợp `400 Bad Request` không thể dùng helper, hoặc phải tạo thêm phiên bản tên mơ hồ.
3. **Assertion yếu:** `count() > 0` có thể pass nhờ dữ liệu cũ, không gắn request đang kiểm tra.
4. **Gỡ lỗi khó:** khi helper fail, stack trace dẫn vào helper chung; tên test không nói rõ ranh giới sai.
5. **Không phân biệt lỗi setup và nghiệp vụ:** helper có thể chèn dữ liệu, gọi API, assert rồi cleanup trong một hàm, khiến nguyên nhân thất bại bị trộn lẫn.

Refactor:

```java
@Test
void createOrder_returns201AndStoresRequestedQuantity() {
    CreateOrderRequest request = fixtures.validOrderRequest();

    ResponseEntity<OrderResponse> response = ordersApi.create(request);
    List<OrderRow> rows = orderDb.byRequestId(request.requestId());

    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(rows).hasSize(1);
    assertThat(rows.get(0).quantity()).isEqualTo(request.quantity());
}
```

Ở đây `fixtures.validOrderRequest()` vẫn phải trả request có dữ liệu rõ ràng và duy nhất; reviewer có thể mở fixture nếu cần, nhưng **các kỳ vọng về kết quả** được đặt ngay trong test.

### Có bao giờ được tạo assertion helper không?

Có, khi một hợp đồng thực sự lặp lại nhiều lần và vẫn **hiện rõ trong Then**. Ví dụ:

```java
static void assertOrderMatchesRequest(
        OrderRow actual, CreateOrderRequest expected) {
    assertThat(actual.requestId()).isEqualTo(expected.requestId());
    assertThat(actual.sku()).isEqualTo(expected.sku());
    assertThat(actual.quantity()).isEqualTo(expected.quantity());
}

@Test
void createsOrder() {
    var request = fixtures.validOrderRequest();
    var response = ordersApi.create(request);
    var rows = orderDb.byRequestId(request.requestId());

    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(rows).hasSize(1);
    assertOrderMatchesRequest(rows.get(0), request);
}
```

Helper này là **assertion DSL**: tên mở đầu bằng `assert`, các kỳ vọng được truyền vào và được gọi chủ động trong Then. Đừng đặt nó bên trong `OrdersHttpClient.create()` hoặc `OrderDbProbe.byRequestId()`. Nếu bộ assertion có nhiều nhánh phụ thuộc scenario, có thể giữ assertion trực tiếp để dễ xem hơn.

## 8. Chờ messaging bất đồng bộ: giữ assertion ở nơi người đọc thấy

Trong luồng `POST /orders` → service → PostgreSQL → Kafka → consumer → `order_projection`, một helper có thể giúp tạo Kafka consumer, query projection hoặc poll broker. Nhưng **event đã được gửi** và **projection cuối đã đúng** là hai kỳ vọng khác nhau.

```mermaid
flowchart LR
    T["JUnit test"] -->|"Driver: gửi HTTP"| A["API + Service"]
    A -->|"JDBC thật"| D[("PostgreSQL")]
    A -->|"Producer thật"| K[("Kafka")]
    K --> C["Consumer thật"]
    C -->|"Lưu projection"| D
    T -->|"Probe: truy vấn"| D
    T -->|"Assertions: status + dữ liệu"| R["Kết quả kỳ vọng"]
```

### 8.1. Assert trạng thái cuối với Awaitility

```java
String requestId = "it-" + UUID.randomUUID();
ResponseEntity<OrderResponse> created =
    ordersApi.create(new CreateOrderRequest(
        requestId, customerCode, "SKU-42", 2
    ));

assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        List<OrderProjectionRow> projections =
            projectionDb.byRequestId(requestId);

        assertThat(projections).hasSize(1);
        assertThat(projections.get(0).status())
            .isEqualTo("CREATED");
    });
```

Đây là mẫu minh họa, giả định `OrderProjectionRow` và `projectionDb` đã tồn tại trong test. Awaitility lặp lại **probe** và **assertion** cho đến khi thành công hoặc hết hạn. Thời gian chờ phải hữu hạn và có log chẩn đoán khi lỗi, không dùng `Thread.sleep` tùy tiện.

### 8.2. Đừng để polling helper làm thay ý nghĩa bài test

Ví dụ cần tránh:

```java
// Dễ che sai: trả true khi có bất kỳ row nào, không kiểm tra status.
boolean waitUntilReady(String requestId) {
    // ... poll cho đến khi số row > 0, bỏ qua field status ...
    return true;
}

@Test
void consumerProcessesEvent() {
    assertThat(waitUntilReady(requestId)).isTrue();
}
```

Nếu mục tiêu là event có `status == CREATED` thì điều kiện đó cần xuất hiện trực tiếp trong callback hoặc trong một assertion DSL có tên biểu đạt hợp đồng.

### 8.3. Bằng chứng transport và kết quả consumer là hai tầng

- `verify(eventPublisher).publish(...)` chứng minh lời gọi vào mock publisher nếu publisher bị mock.
- Đọc record từ Kafka Testcontainers xác nhận record xuất hiện với topic, key, payload đã assert.
- Truy vấn `order_projection` qua database xác nhận consumer tạo kết quả đã assert.
- Muốn chứng minh cả đường producer–broker–consumer, phải chạy các thành phần thật tương ứng và liên kết dữ liệu bằng `requestId`/`eventId`.

Đừng đặt tên helper `assertEventDelivered` nếu nó chỉ `verify(mockPublisher)`. Cách đặt tên phải phản ánh **bằng chứng thực sự có**.

## 9. Thiết kế thư mục và tầng hỗ trợ theo ranh giới

Có thể tổ chức mã test theo các trách nhiệm, không phụ thuộc tên package cụ thể của dự án:

```text
src/test/java/com/example/orders/
  integration/
    OrderCreationIT.java         # Scenario + assertions
    OrderDuplicateRequestIT.java
  support/
    fixture/
      CustomerFixture.java       # Seed, builders, cleanup
    driver/
      OrdersHttpClient.java      # HTTP/gRPC/message entry points
    probe/
      OrderDbProbe.java          # Read-only observations
      ProjectionDbProbe.java
      KafkaRecordProbe.java
    assertion/
      OrderAssertions.java       # Optional named assertion DSL
    environment/
      IntegrationEnvironment.java # Testcontainers/test configuration
```

Đây là **một gợi ý cấu trúc**, không phải yêu cầu cố định. Với suite nhỏ, helper có thể nằm ngay trong class test; chỉ tách thành package khi tái sử dụng có ý nghĩa.

### Quy tắc dependency giữa các lớp

- **Scenario test** phụ thuộc fixture/driver/probe và gọi assertion cụ thể.
- **Fixture** có thể dùng DB/API để tạo đầu vào nhưng không assert kết quả nghiệp vụ của SUT, trừ kiểm tra setup bắt buộc được đặt tên rõ.
- **Driver** biết endpoint, format và kỹ thuật gửi request; không mặc định giả sử business result là thành công.
- **Probe** biết cách đọc dữ liệu ở DB/broker; trả dữ liệu thô hoặc DTO quan sát được, không loại bỏ trường hợp cần phát hiện.
- **Assertion DSL** (nếu có) phụ thuộc dữ liệu và expected; không tự kích hoạt hành vi nghiệp vụ hoặc seed dữ liệu.
- **Environment** khởi động và gắn kết dependencies như PostgreSQL/Kafka Testcontainers, Spring profile/port; không chứa expectation của scenario.

Tránh để hỗ trợ cùng lúc phụ thuộc vào nhiều service, fixture, assertion và cleanup rồi cung cấp một hàm `runHappyPath()`. Khi đó test không còn thể hiện **hành vi nào đang được chứng minh**.

## 10. Lỗi test và lỗi hạ tầng nên được phân biệt

Hai loại thất bại cần được báo chính xác:

**Setup/operation failure:** Docker chưa chạy, PostgreSQL không ready, migration lỗi, fixture bị unique constraint, HTTP socket không kết nối được. Các lỗi này xảy ra trước khi test có dữ liệu outcome đáng tin để assert, hoặc lúc đang lấy bằng chứng. Phải giữ exception/log cụ thể.

**Assertion failure:** HTTP trả `200` thay vì `201`, DB có hai row thay vì một, quantity sai, projection không đạt trạng thái yêu cầu trong deadline. Đây là sai lệch giữa **kết quả quan sát** và **kỳ vọng đã nêu**.

Không nên viết helper kiểu:

```java
try {
    return http.postForEntity("/api/orders", request, OrderResponse.class);
} catch (Exception ignored) {
    return ResponseEntity.ok(new OrderResponse(
        1L, request.requestId(), request.sku(), request.quantity()
    ));
}
```

Đoạn mã giả ở trên rất nguy hiểm: nó biến lỗi kết nối thành response thành công, khiến assertion pass sai. Nếu dùng retry kỹ thuật để đợi dependency sẵn sàng, chỉ retry lỗi có thể phục hồi, giới hạn số lần và deadline, ghi nhận lỗi cuối; **không thay outcome thật bằng expected response**.

Lỗi cleanup cũng cần quan sát; nếu cleanup fail sau assertion fail, bảo toàn dấu vết lỗi gốc và bổ sung thông tin cleanup, tránh chỉ thấy stack trace của teardown mà mất nguyên nhân chính.

## 11. Transaction, cô lập dữ liệu và Testcontainers ảnh hưởng thế nào đến tổ chức test?

### 11.1. Không giả định rollback bao trùm mọi dependency

Với Spring TestContext, `@Transactional` trên test gọi service **cùng luồng** thường rollback transaction của test, nếu service tham gia transaction đó. Nhưng khi test dùng `RANDOM_PORT`, request được xử lý trong **luồng server khác**, transaction phía server độc lập với transaction của JUnit.

Vì vậy:

- **Helper setup** phải biết dữ liệu của nó được commit và có sẵn cho luồng server hay chưa.
- **Probe** cần đọc trên kết nối/trạng thái phù hợp sau khi request xử lý.
- **Cleanup** phải thực sự dọn dữ liệu server đã commit, không chỉ dựa vào annotation trên test.
- Nếu consumer chạy async hoặc service dùng `REQUIRES_NEW`, cần xét từng transaction và side effect riêng.

### 11.2. Cô lập fixture để assertion có ý nghĩa

Dùng `requestId`, `eventId`, customer code riêng cho test. Khi assertion `hasSize(1)` đọc theo ID riêng, nó chống được kết quả xanh nhờ dữ liệu của case khác.

Nếu chạy test song song, cần cân nhắc schema/database container riêng, topic/consumer group riêng và transaction isolation phù hợp. Cùng một Kafka topic với consumer group trùng có thể khiến message của test A do consumer test B lấy, làm assertion không ổn định.

### 11.3. Quản lý lifecycle của môi trường test

`@Testcontainers` và `@Container` quản lý container theo vòng đời test class; Spring context có cơ chế cache riêng. Nếu chia sẻ Spring context giữa nhiều class nhưng container class trước đã dừng, bean datasource có thể giữ địa chỉ cũ. Thiết kế fixture/environment phải thống nhất vòng đời container, context và parallel execution thay vì mỗi helper tự start/stop container.

### 11.4. Đừng để helper tự khởi tạo hạ tầng vô hạn

Một helper `newOrderDbProbe()` không nên âm thầm tạo PostgreSQL container mới hoặc migration mới cho mỗi assertion. Môi trường được cấp phát rõ ràng trước test, driver/probe dùng lại datasource đã cấu hình và cleanup được xác định ở đúng scope.

## 12. Bảng quyết định: logic nào đặt ở đâu?

| Hành động hoặc điều kiện | Đặt ở | Giải thích |
|---|---|---|
| Tạo khách hàng hợp lệ với mã riêng | Fixture | Setup dữ liệu tiền điều kiện. |
| Tạo body JSON và gọi `POST` | API driver | Thao tác theo giao thức, trả response. |
| HTTP phải trả `201` | Scenario assertion | Kỳ vọng cụ thể của happy path. |
| HTTP phải trả `409` khi request trùng | Scenario assertion khác | Cùng driver nhưng kỳ vọng khác. |
| Query các đơn theo `requestId` | DB probe | Đọc bằng chứng, không quyết định đúng/sai. |
| Chỉ có một đơn, `quantity == 2` | Scenario assertion hoặc assertion DSL | Hợp đồng nghiệp vụ cần bảo vệ. |
| Mock inventory trả còn hàng | Arrange/stub setup | Đặt điều kiện đầu vào; ghi rõ dependency bị thay. |
| `verify(inventory).reserve(...)` | Scenario assertion về tương tác | Chỉ chứng minh gọi mock đúng tham số. |
| Poll DB sau khi consumer chạy | Awaitility + probe | Điều phối quan sát bất đồng bộ. |
| Projection phải có trạng thái `CREATED` | Assertion trong `untilAsserted` | Điều kiện thành công rõ ràng. |
| Xóa row theo test ID | Cleanup helper | Chăm sóc tài nguyên test. |
| Mô phỏng response 503 từ HTTP stub | Arrange/stub config | Xây dựng đầu vào kịch bản lỗi. |
| Hệ thống phải retry tối đa ba lần | Scenario assertions/HTTP probe | Kết quả và tương tác được kiểm tra theo chính sách. |

Một quy tắc đơn giản khi review: **nếu sửa helper làm một bài test chuyển từ pass sang fail chỉ vì kỳ vọng nghiệp vụ thay đổi, rất có thể assertion đang bị giấu sai chỗ**. Nếu helper đổi giao thức và tất cả scenario vẫn bảo toàn điều kiện Then, đó là dấu hiệu phân tách trách nhiệm tốt.

## 13. Thực hành: refactor một integration test khó đọc

Cho đoạn mã sau:

```java
@Test
void createOrderTest() {
    testSupport.prepareEverything();
    testSupport.sendSuccessfulOrder();
    testSupport.waitForEverything();
    testSupport.checkAndCleanup();
}
```

Đoạn test trông ngắn, nhưng không cho biết:

- Đã tạo fixture nào, chúng có bị trùng dữ liệu không?
- Đã gọi service trực tiếp, `MockMvc` hay HTTP socket thật?
- Repository có kết nối PostgreSQL thật hay đã bị mock?
- “Successful” nghĩa là HTTP `201`, DB commit, hay consumer đã cập nhật projection?
- Timeout polling là bao lâu, dữ liệu nào bị xóa?
- Test fail ở đâu, kỳ vọng nào sai?

### Yêu cầu

1. Tách helper thành `CustomerFixture`, `OrdersHttpClient`, `OrderDbProbe`, `ProjectionDbProbe` và `Cleanup`.
2. Sắp xếp test theo Given–When–Then; đặt trực tiếp các assertion: HTTP `201`, đúng một row trong `orders`, `requestId` và `quantity` đúng.
3. Thêm Awaitility nếu consumer Kafka chạy bất đồng bộ và cần chờ trạng thái cuối.
4. Ghi rõ dependency thật/thay thế: PostgreSQL Testcontainers, Kafka Testcontainers, HTTP stub nếu có; không tuyên bố đã kiểm tra provider thật nếu chỉ dùng WireMock/Mockito.
5. Chạy case với một input khác, sau đó kiểm tra kết quả không phụ thuộc dữ liệu từ case trước.
6. Mô tả cleanup khi assertion thất bại, nhất là row đã commit bởi HTTP server và record/consumer async.

### Khung lời giải

```java
@Test
void createOrder_persistsAndUpdatesProjection() {
    // GIVEN
    String requestId = "it-" + UUID.randomUUID();
    fixture.insertActiveCustomer(customerCode);
    var request = new CreateOrderRequest(
        requestId, customerCode, "SKU-42", 2
    );

    // WHEN
    ResponseEntity<OrderResponse> response = ordersApi.create(request);

    // THEN: synchronous result
    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    List<OrderRow> orders = orderDb.byRequestId(requestId);
    assertThat(orders).hasSize(1);
    assertThat(orders.get(0).quantity()).isEqualTo(2);

    // THEN: asynchronous result
    await().atMost(Duration.ofSeconds(20)).untilAsserted(() -> {
        List<ProjectionRow> results =
            projectionDb.byRequestId(requestId);
        assertThat(results).singleElement()
            .satisfies(r ->
                assertThat(r.status()).isEqualTo("CREATED")
            );
    });
}
```

Đây là khung minh họa: `fixture`, `customerCode`, các probe/DTO và cơ chế cleanup phải được thiết lập trong test suite; không được coi là đoạn code độc lập có thể chạy khi chưa có SUT. Ưu điểm chính là *mọi điều kiện thành công đều nhìn thấy trong Then*, còn thao tác gửi request và đọc DB được tái sử dụng qua helper.

### Tiêu chí đánh giá bài thực hành

- Người chưa đọc helper vẫn có thể hiểu test đang bảo vệ hợp đồng gì.
- Test lỗi `400` hoặc `409` có thể dùng lại `OrdersHttpClient` mà không phải tắt assertion ẩn.
- Probe trả đủ dữ liệu để phát hiện mất row, trùng row và sai field.
- Không có expected được lấy bằng cách tự so sánh output với output.
- Fixture và cleanup không để lại dữ liệu có thể làm test khác pass sai.
- Khi test fail, có thể phân biệt rõ lỗi chuẩn bị hạ tầng, lỗi HTTP, lỗi DB và lỗi consumer.

## 14. Checklist review và câu hỏi tự kiểm tra

Trước khi chấp nhận một integration test, hãy kiểm tra:

- [ ] Tên test và các assertion diễn đạt hành vi cần bảo vệ.
- [ ] Fixture chỉ tạo tiền điều kiện; ID dữ liệu được cô lập theo test.
- [ ] Driver trả dữ liệu quan sát thay vì mặc định assert mọi response phải thành công.
- [ ] Probe DB/broker trả dữ liệu đủ để phát hiện thiếu, trùng hoặc sai dữ liệu.
- [ ] Assertion về HTTP, DB, messaging thể hiện trực tiếp trong Then hoặc assertion DSL được gọi rõ ràng.
- [ ] Tương tác mock (nếu có) được phân biệt với bằng chứng qua dependency thật.
- [ ] Kỳ vọng được xây dựng độc lập từ yêu cầu, không từ kết quả vừa nhận.
- [ ] Chờ async có deadline và assertion cụ thể, không che lỗi bằng `sleep` cố định hoặc retry vô hạn.
- [ ] Test không dựa vào rollback JUnit để xóa transaction đã commit của HTTP server/consumer.
- [ ] Cleanup thực thi khi thất bại và không nuốt exception.
- [ ] Lifecycle Testcontainers/context và dữ liệu CI/parallel được kiểm soát.
- [ ] Giới hạn bằng chứng của test pass được ghi rõ.

**1. Tại sao `orderDb.findByRequestId()` nên trả dữ liệu thay vì tự assert row tồn tại?** Vì các scenario có thể cần assert không có row, một row hoặc phát hiện row trùng. Probe đọc; test quyết định điều kiện đúng.

**2. `verify(mockGateway).reserve()` có phải assertion không?** Có, đó là assertion về tương tác Java với mock, nhưng không phải bằng chứng dịch vụ ngoài hay HTTP thực được gọi.

**3. Có nên cấm mọi assertion helper?** Không. Một assertion helper có tên mô tả rõ, được gọi chủ động trong Then và nhận expected độc lập là hợp lý khi cùng một hợp đồng lặp lại. Vấn đề là giấu assertion trong helper thao tác.

**4. Vì sao `@Transactional` trên test HTTP không đảm bảo dọn DB?** Vì transaction của HTTP server thường ở luồng khác, độc lập với transaction mà Spring TestContext mở cho luồng JUnit.

**5. Tại sao dùng Awaitility với `untilAsserted` tốt hơn helper chỉ `waitUntilReady()`?** Vì điều kiện kỳ vọng được diễn đạt trực tiếp, có thể quan sát sai lệch cuối, và timeout hữu hạn giúp CI báo lỗi rõ ràng.

**6. Nếu HTTP status đúng nhưng database chưa có row, nên báo lỗi ở đâu?** Assertion DB sẽ fail; helper đọc DB không được tự bịa row hoặc che ngoại lệ kết nối. Sau đó dùng logs và correlation ID để xác định transaction, datasource hoặc đường persistence bị lỗi.

**Kết luận:** Kiến trúc mã kiểm thử tích hợp tốt tạo ranh giới dễ hiểu giữa **thao tác hỗ trợ** (fixture, driver, probe, waiter, cleanup) và **assertion về kết quả** (điều kiện nghiệp vụ kiểm chứng). Cách phân tách này giữ cho JUnit/Spring TestContext, Testcontainers, HTTP, database và messaging test dễ đọc, dễ chẩn đoán, tái sử dụng chính xác và ổn định hơn trong CI.
