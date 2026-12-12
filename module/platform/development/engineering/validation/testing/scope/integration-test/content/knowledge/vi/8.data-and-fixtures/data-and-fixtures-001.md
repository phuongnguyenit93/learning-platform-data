# Phân biệt dữ liệu tham chiếu, dữ liệu cho test và dữ liệu đầu ra

## 1. Vì sao phải phân biệt ba loại dữ liệu?

Một bài integration test thường kiểm tra nhiều thành phần cùng lúc: HTTP API nhận request, service xử lý nghiệp vụ, PostgreSQL lưu dữ liệu, transaction commit, Kafka truyền sự kiện và HTTP client gọi hệ thống ngoài. Nếu dữ liệu trong test không được phân loại rõ, người viết dễ nhầm **dữ liệu cần tồn tại trước test**, **dữ liệu do test tạo để kích hoạt kịch bản** và **dữ liệu mà hệ thống phải tạo ra sau khi chạy**.

Ví dụ, khi kiểm tra API tạo đơn hàng, hệ thống cần biết mã vùng tính phí từ một bảng cấu hình ổn định, test cần tạo khách hàng và sản phẩm riêng, còn ứng dụng phải sinh đơn hàng, trừ tồn kho và ghi sự kiện outbox. Ba nhóm dữ liệu này có vòng đời, quyền sở hữu và quy tắc assertion khác nhau. Nếu test tự chèn trước một bản ghi `orders` rồi dùng việc nó tồn tại để khẳng định API tạo đơn thành công, kết luận sẽ sai.

Bài thuộc chương **Dữ liệu và fixture** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Trong phạm vi học kiểm thử tích hợp API, service, database, messaging và phụ thuộc bên ngoài, chúng ta sử dụng JUnit, Spring TestContext, Testcontainers, transaction và cô lập dữ liệu để các test chạy ổn định trong CI.

Sau bài học, người học có thể:

1. Nhận diện ba nhóm dữ liệu theo **vai trò trong một kịch bản**, không chỉ theo tên bảng.
2. Quyết định nhóm nào được nạp một lần cùng môi trường, nhóm nào được tạo riêng cho từng test và nhóm nào phải xuất hiện như kết quả thực thi.
3. Viết fixture không làm giả kết quả cần kiểm chứng; tổ chức expected values độc lập với actual values.
4. Kiểm chứng dữ liệu đầu ra trên response, database, Kafka và HTTP stub, bao gồm các tác dụng phụ bị cấm.
5. Thiết kế cleanup, transaction và vòng đời dữ liệu phù hợp với Testcontainers, Spring TestContext và CI chạy lặp hoặc song song.

## 2. Khái niệm và tiêu chí phân loại

### 2.1. Dữ liệu tham chiếu (reference data)

**Dữ liệu tham chiếu** là dữ liệu nền được hệ thống dùng để diễn giải hoặc áp dụng quy tắc, có vòng đời thường dài hơn một bài test: danh mục trạng thái được cấu hình, mã tiền tệ, loại sản phẩm, bảng quy tắc hoặc giá trị cấu hình mang tính chuẩn. Nó thường do migration, seed theo phiên bản hoặc cơ chế cấu hình quản lý.

Ví dụ: bảng `tax_profiles` chứa một hồ sơ tính phí **giả định** `ZONE-A` với tỷ lệ `0.10`, được nạp khi tạo môi trường test. Đây chỉ là dữ liệu tổng hợp phục vụ học tập, không mô tả thuế suất thực tế ở bất kỳ quốc gia nào.

Trong một test tính tổng tiền, hồ sơ `ZONE-A` là **điều kiện nền có thể đọc được**, không phải row mà bản thân test có nhiệm vụ tạo hay xóa.

### 2.2. Dữ liệu cho test (test data / fixture)

**Dữ liệu cho test** là đầu vào được tạo có chủ đích để đưa hệ thống vào trạng thái cần kiểm chứng: khách hàng tổng hợp, sản phẩm riêng, số lượng mua, tồn kho ban đầu, request JSON, header idempotency, Kafka event đầu vào hay phản hồi lập trình của HTTP stub.

Fixture phải do test hoặc test harness **khai báo và kiểm soát**; nó có thể được tạo bằng SQL, builder, factory, `@Sql` hoặc API setup. Fixture không nhất thiết chỉ nằm trong database: một HTTP stub trả `503` hoặc Kafka record đầu vào cũng là một phần của test setup.

### 2.3. Dữ liệu đầu ra (actual output / observed state)

**Dữ liệu đầu ra** là thông tin hoặc tác dụng phụ do **hệ thống dưới kiểm thử (SUT)** tạo, sửa, phát hoặc trả về sau hành động được kiểm tra: `orderId` trong HTTP response, `orders` mới, `products.stock` giảm, `outbox_events` mới, Kafka `OrderCreated`, HTTP request gửi tới Email API.

Test cần **quan sát** dữ liệu đầu ra để so với **kỳ vọng (expected result / test oracle)**. Kỳ vọng do người viết test xác định từ yêu cầu nghiệp vụ và fixture; nó **không phải** dữ liệu đầu ra thực tế.

| Tiêu chí | Dữ liệu tham chiếu | Dữ liệu cho test | Dữ liệu đầu ra |
| --- | --- | --- | --- |
| Vai trò | Bối cảnh/quy tắc được hệ thống tra cứu | Tạo điều kiện và kích hoạt kịch bản | Chứng minh ứng dụng xử lý ra sao |
| Ai tạo? | Migration, seed có version, test environment setup | Test method, fixture builder, test harness | SUT sau khi API/service/consumer chạy |
| Thời điểm tồn tại | Thường trước toàn bộ nhóm test | Trước `Act` của từng kịch bản | Sau `Act`, có thể đồng bộ hoặc bất đồng bộ |
| Vòng đời | Theo schema, profile, suite hoặc môi trường | Theo test/case/namespace | Theo transaction, sự kiện hoặc hệ thống đích |
| Được sửa trong test? | Thường chỉ đọc; nếu cần sửa phải cô lập | Có, theo quyền sở hữu fixture | **Không dựng sẵn để thay cho hành vi cần test** |
| Ví dụ | `tax_profiles['ZONE-A']` | `customerId`, `sku`, tồn kho đầu kỳ, request | `orderId`, order row, tồn kho sau, outbox |
| Assertion | Có phiên bản, giá trị phù hợp để test chạy | Được chuẩn bị đúng precondition | Khớp bất biến nghiệp vụ và không có thay đổi thừa |
| Cleanup | Không xóa trong từng test trừ khi test sở hữu riêng | Dọn theo ID hoặc bỏ cả môi trường | Dọn **sau khi** đã quan sát và hoàn tất tác vụ nền |

**Phân loại theo vai trò, không theo tên bảng.** Một sản phẩm có thể là dữ liệu tham chiếu trong hệ thống tra cứu catalog chỉ đọc, nhưng là fixture khi test chủ động chèn SKU và tồn kho. Cũng trên row sản phẩm ấy, **giá trị tồn kho sau khi đặt hàng** là một phần dữ liệu đầu ra cần xác minh. Nếu test chuyên kiểm tra API cập nhật cấu hình, bản ghi cấu hình bị sửa lại trở thành output của kịch bản đó.

## 3. Sơ đồ vòng đời và dòng dữ liệu

~~~mermaid
flowchart LR
    R["Reference data: tax_profiles / danh mục"] --> S["OrderService"]
    F["Fixture: customers / products / stock ban đầu"] --> S
    I["Input: POST /orders + Idempotency-Key"] --> S
    S --> C{"Transaction"}
    C -->|"Commit"| O[("Output: orders + stock mới + outbox")]
    C -->|"Rollback"| N["Không có output nghiệp vụ mới"]
    O --> P["OutboxPublisher"]
    P --> K[("Kafka: OrderCreated")]
    K --> E["Consumer → Email API stub"]
    O --> A["Assertions"]
    K --> A
    E --> A
    X["Expected values: tính từ fixture + hợp đồng"] --> A
~~~

Sơ đồ cho thấy:

- **Reference data** và **fixture** là *điều kiện đầu vào* của hành vi.
- **Hành động (Act)** là một request hoặc sự kiện đi vào hệ thống.
- **Actual output** được tạo trong transaction, message broker hoặc HTTP outbound.
- **Expected values** là lời khẳng định độc lập mà test dùng để so sánh với actual output.

Đừng đọc total thực từ bảng `orders` rồi gán ngay nó làm expected total trong assertion. Hãy tính expected từ giá đã chuẩn bị, số lượng và quy tắc đã biết. Nếu dùng cùng phép tính sai của SUT để dựng expected, test có thể xanh dù logic nghiệp vụ sai.

## 4. Ví dụ xuyên suốt: API tạo đơn hàng

Giả sử hệ thống có:

- `tax_profiles(zone, rate)`: hồ sơ tính phí được nạp cùng test environment. `ZONE-A` có `rate=0.10`.
- `customers(id, tax_zone)`: khách hàng tổng hợp do mỗi test tạo.
- `products(sku, unit_price, stock)`: sản phẩm riêng và tồn kho ban đầu do test tạo.
- `orders(id, request_key, customer_id, total_amount, ...)`, `order_items(...)` và `outbox_events(...)`: dữ liệu hệ thống sinh khi API thành công.
- `POST /orders`: nhận `customerId`, `items=[{sku,quantity}]` và `Idempotency-Key`.
- Outbox publisher đọc sự kiện đã commit, sau đó phát `OrderCreated` lên Kafka; consumer có thể gọi Email API qua HTTP.

Quy tắc giả định: giá sản phẩm là `100.00` đơn vị tiền thử nghiệm, quantity `2`, hồ sơ tính phí `0.10`; tổng tiền được tính theo `subtotal * (1 + rate)`, vậy expected amount là `220.00`. Đây là phép tính phục vụ ví dụ, không áp đặt quy tắc rounding, loại phí hoặc thuế thực tế.

| Thời điểm | Nhóm | Bản ghi/giá trị | Owner |
| --- | --- | --- | --- |
| Trước suite | Tham chiếu | `tax_profiles('ZONE-A', 0.10)` | Migration/test environment |
| Arrange | Fixture | `customers('C-<unique>', 'ZONE-A')` | Test hiện tại |
| Arrange | Fixture | `products('SKU-<unique>', 100.00, stock=7)` | Test hiện tại |
| Act | Input fixture | Request mua SKU riêng, số lượng 2, khóa `K` | Test hiện tại |
| Sau HTTP commit | Output | Một order với total `220.00`, order item và outbox cùng `orderId` | SUT |
| Sau HTTP commit | Output trên row fixture | Stock từ `7` xuống `5` | SUT |
| Sau publisher | Output bất đồng bộ | Kafka record `OrderCreated` có `eventId` và `orderId` đúng | SUT |
| Sau consumer | Output ngoài hệ thống | HTTP request đến Email API stub | SUT |

Hai lưu ý quan trọng:

1. Khi test đang xác minh API tạo đơn, **không tự chèn row `orders` hoặc `outbox_events`** trong Arrange; đó chính là hành vi SUT phải thực hiện.
2. Trong test riêng chỉ kiểm tra publisher, bạn có thể **tự tạo một outbox đã commit làm fixture** vì điều đang kiểm chứng lúc ấy là hành vi *publish*, không phải hành vi *ghi outbox*. Vai trò dữ liệu thay đổi theo ranh giới của bài test.

## 5. Quản lý dữ liệu tham chiếu

### 5.1. Dùng nguồn có version và thời điểm nạp rõ ràng

Reference data nên gắn với schema/migration hoặc seed test theo phiên bản. Với Spring Boot và PostgreSQL Testcontainers, một môi trường mới có thể chạy migration bằng Flyway hoặc Liquibase để tạo bảng và dữ liệu cần thiết. Ví dụ SQL dưới đây chỉ dùng cho môi trường học tập có bảng `tax_profiles` đã được tạo:

~~~sql
-- Ví dụ seed dữ liệu tham chiếu tổng hợp, chạy một lần khi
-- dựng database/schema test, không chạy trong mỗi @BeforeEach.
INSERT INTO tax_profiles (zone, rate)
VALUES ('ZONE-A', 0.10);
~~~

Nếu nhiều test hoặc nhiều lần khởi tạo có thể gặp cùng row, cần chọn một chiến lược idempotent/seed theo version phù hợp hệ thống (ví dụ migration versioned chỉ chạy một lần trên database mới). Không nên dùng `INSERT ... ON CONFLICT DO NOTHING` để che đi việc giá trị reference đã sai version: seed giữ bản ghi `ZONE-A` có `rate=0.08` sẽ khiến môi trường có vẻ sẵn sàng nhưng các phép tính không còn đúng.

**Reference seed cũng cần kiểm tra tiền điều kiện.** Trước khi chạy hành vi nghiệp vụ, hãy khẳng định `ZONE-A` tồn tại và tỷ lệ đúng theo bộ dữ liệu test. Nếu reference sai, test nên fail rõ vì môi trường, thay vì khó hiểu do response tổng tiền lệch.

### 5.2. Không sửa reference data trong @BeforeEach dùng chung

Một test thay đổi tỷ lệ của `ZONE-A` rồi không hoàn tác sẽ khiến các test chạy sau sai kỳ vọng. Khi cần kiểm tra cơ chế thay đổi reference data, chọn một trong các cách:

- Dùng bản ghi reference riêng theo test nếu ứng dụng cho phép tạo.
- Dùng schema/database riêng và chủ động hoàn tác, với bảo đảm không có consumer/test song song dùng nó.
- Tách test vào context và database/container có vòng đời riêng.

Không xóa toàn bộ bảng danh mục ở `@AfterEach` của một test chỉ tạo đơn. Cleanup của một test phải dừng ở dữ liệu mà nó **sở hữu**.

### 5.3. Tránh copy dữ liệu sản xuất vào CI

Không cần và thường không nên sao chép dữ liệu khách hàng thực, địa chỉ, token, email hoặc bản ghi thanh toán từ production để “giống thật”. Hãy tạo reference data tổng hợp, nhỏ, đủ cho quy tắc cần kiểm chứng và tránh lộ thông tin nhạy cảm. Nếu cần đánh giá khả năng tương thích dữ liệu thực tế, chuẩn bị bộ dữ liệu đã loại bỏ yếu tố nhận dạng, có quản lý nguồn gốc và phạm vi sử dụng rõ ràng.

## 6. Thiết kế fixture cho từng kịch bản

### 6.1. Một fixture tốt gồm dữ liệu tối thiểu và chủ đích

Fixture nên biểu diễn một **tiền điều kiện nghiệp vụ** và không trộn lẫn output:

~~~text
Given:
  tax_profile ZONE-A đã được migration nạp: rate = 0.10
  customer C-test-... thuộc ZONE-A
  product SKU-test-... giá 100.00, stock = 7
  Idempotency-Key = order-test-...

When:
  POST /orders, quantity = 2

Then:
  HTTP 201
  order total = 220.00
  stock còn 5
  một outbox OrderCreated liên quan đúng order
~~~

Dữ liệu “thực tế” không nhất thiết là hàng triệu row. Bộ nhỏ giúp chỉ ra quan hệ nhân quả rõ ràng, và có thể bổ sung case riêng cho những điều kiện biên như không đủ tồn kho, quantity bằng 0, giá bằng 0 nếu hợp đồng cho phép, ký tự Unicode hoặc request trùng.

### 6.2. Fixture factory hay @Sql?

| Cách tạo | Dùng khi | Hạn chế phải kiểm soát |
| --- | --- | --- |
| `@Sql` với script ổn định | Nạp bộ dữ liệu có cấu trúc cố định cho lớp test hoặc một method | Cần quản lý khóa, transaction, thời điểm chạy và sự trùng giữa test |
| `@BeforeEach` + `JdbcTemplate` | Mỗi method cần SKU/ID riêng, fixture thay đổi theo case | Dễ chồng lặp SQL; nên trích helper nhỏ |
| Fixture builder/factory | Nhiều case có biến thể giá, stock, trạng thái | Không giấu side effect hoặc lưu state static |
| API setup | Cần kiểm tra luồng tích hợp tương tự người dùng thật | Tốn thời gian; phải phân biệt output của setup với output của hành vi chính |
| Snapshot/database image đã chuẩn hóa | Reference data lớn, ít thay đổi | Version rõ; tránh fixture ẩn hoặc dữ liệu không kiểm soát |

Nếu dùng `@Sql` với Spring TestContext, hiểu rằng script có thể chạy trong transaction do Spring test quản lý tùy cấu hình; một HTTP request ở `RANDOM_PORT` chạy trong thread/transaction khác có thể **không nhìn thấy** dữ liệu fixture chưa commit. Để kiểm tra HTTP thật, tạo fixture đã commit hoặc dùng môi trường/test harness đảm bảo dữ liệu khả kiến đúng thời điểm.

### 6.3. Khóa định danh riêng giúp chạy song song

Tạo `requestKey` và SKU riêng:

~~~java
String requestKey = "it-order-" + UUID.randomUUID();
String sku = "SKU-" + UUID.randomUUID();
String customerId = "C-" + UUID.randomUUID();
~~~

Không assert ID tự tăng là `1` hay query `SELECT COUNT(*) FROM orders` toàn bảng nếu suite có thể có row từ test khác. Cần dùng `WHERE request_key = ?`, `WHERE sku = ?` hoặc correlation ID thích hợp. Sinh ID riêng không tự dọn tài nguyên; phải có cleanup theo quyền sở hữu hoặc môi trường ephemeral.

## 7. Dữ liệu đầu ra, expected result và cách tránh assertion vòng tròn

### 7.1. Phân biệt actual và expected

**Actual** là giá trị được đọc từ HTTP response, database, Kafka hoặc HTTP stub sau khi hệ thống đã xử lý. **Expected** phải dựa trên hợp đồng và fixture đã biết, không dựa vào chính actual đang kiểm chứng.

Ví dụ:

~~~java
BigDecimal expectedTotal =
    new BigDecimal("100.00")
        .multiply(new BigDecimal("2"))
        .multiply(new BigDecimal("1.10"));

assertThat(actualTotal).isEqualByComparingTo(expectedTotal);
~~~

Đây là phép tính độc lập đơn giản từ dữ liệu seed; nếu quy tắc làm tròn phức tạp, expected result nên được xác định bằng các ví dụ nghiệp vụ đã duyệt, tránh sao chép nguyên thuật toán SUT thành một “expected calculator” dễ lặp lại bug.

**Sai:** `assertThat(totalFromResponse).isEqualTo(totalFromDatabase)` rồi kết luận tính tiền đúng. Điều đó chỉ kiểm tra tính nhất quán giữa hai bề mặt của cùng một kết quả; cả hai vẫn có thể sai bằng nhau. Hãy thêm assertion expected total `220.00`.

### 7.2. Đầu ra có thể là sửa đổi trên một row vốn là fixture

Với sản phẩm stock ban đầu 7, sau `POST /orders` ta chờ stock bằng 5. Không tạo riêng một row “expected product” trong database để so; dùng giá trị baseline đã biết:

~~~text
stock_before = 7        (fixture)
quantity    = 2        (input)
stock_after  = 5        (actual output)
expected_delta = -2     (oracle từ hợp đồng)

assert stock_after == stock_before - quantity
~~~

Nếu transaction rollback, `stock_after` phải bằng `stock_before`; không được có order/outbox mới. Đây là cách dùng cùng fixture để kiểm tra cả đường thành công và đường lỗi.

### 7.3. Đầu ra bất đồng bộ không nhất thiết xuất hiện ngay

Sau HTTP 201, outbox có thể đã commit nhưng Kafka record và HTTP email request chưa xuất hiện. Tách assertion:

- **Đồng bộ:** response, order, order items, stock, outbox sau commit.
- **Bất đồng bộ:** publish/consume, Kafka record, status xử lý và HTTP request bên ngoài sau khi chờ điều kiện hoàn thành có timeout.
- **Âm tính:** nếu request lỗi, không có output bị cấm sau khi chắc chắn nhánh xử lý đã kết thúc; không chỉ quan sát “chưa thấy event trong 100 ms”.

Dùng Testcontainers Kafka khi muốn kiểm tra serialize/deserialize, topic, key và consumer group thật. Dùng WireMock hoặc HTTP stub để quan sát lời gọi ngoài thay vì gửi email thật.

## 8. Ví dụ integration test dùng PostgreSQL Testcontainers

Ví dụ dưới đây minh họa cách dùng đủ ba nhóm dữ liệu trong một lớp JUnit. Đây là **mã mẫu cần thích nghi với ứng dụng**: giả định Spring Boot API `POST /orders`, các bảng như phần 4, Flyway/Liquibase đã tạo schema và seed `tax_profiles('ZONE-A', 0.10)`. Trong môi trường test, publisher được tắt bằng property **giả định** `app.outbox.publisher.enabled=false` để quan sát outbox sau commit mà không bị background job can thiệp.

Cần JUnit Jupiter, Spring Boot Test, Spring JDBC, PostgreSQL driver, Testcontainers PostgreSQL và Testcontainers JUnit Jupiter; Docker/container runtime phải sẵn sàng.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderDataCategoriesIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    private String customerId;
    private String sku;
    private String requestKey;

    @BeforeEach
    void createInputFixture() {
        // Reference data đã được seed theo phiên bản môi trường.
        BigDecimal rate = jdbc.queryForObject(
            "SELECT rate FROM tax_profiles WHERE zone = ?",
            BigDecimal.class, "ZONE-A"
        );
        assertThat(rate).isEqualByComparingTo("0.10");

        customerId = "C-" + UUID.randomUUID();
        sku = "SKU-" + UUID.randomUUID();
        requestKey = "order-" + UUID.randomUUID();

        // Fixture chỉ tồn tại cho kịch bản này.
        jdbc.update(
            "INSERT INTO customers (id, tax_zone) VALUES (?, ?)",
            customerId, "ZONE-A"
        );
        jdbc.update(
            "INSERT INTO products (sku, unit_price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("100.00"), 7
        );
        // Không INSERT vào orders hoặc outbox_events tại Arrange.
    }

    @Test
    void createsExpectedOutputFromReferenceAndFixture() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", customerId,
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        // Actual output sau transaction của HTTP request.
        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );
        Long outbox = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM outbox_events e
            JOIN orders o ON o.id = e.order_id
            WHERE o.request_key = ?
              AND e.event_type = 'OrderCreated'
            """,
            Long.class, requestKey
        );

        // Expected values từ fixture + reference contract đã biết.
        assertThat(orders).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("220.00");
        assertThat(stock).isEqualTo(5);
        assertThat(outbox).isEqualTo(1L);
    }

    @Test
    void invalidQuantityDoesNotProduceBusinessOutput() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", customerId,
            "items", List.of(Map.of("sku", sku, "quantity", 0))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(request, headers), String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events e " +
            "JOIN orders o ON o.id = e.order_id " +
            "WHERE o.request_key = ?",
            Long.class, requestKey
        );
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );

        assertThat(orders).isZero();
        assertThat(outbox).isZero();
        assertThat(stock).isEqualTo(7);
    }

    @AfterEach
    void removeOnlyThisTestsData() {
        // Cleanup theo FK, chỉ đụng dữ liệu của test hiện tại.
        if (requestKey != null) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE order_id IN " +
                "(SELECT id FROM orders WHERE request_key = ?)",
                requestKey
            );
            jdbc.update(
                "DELETE FROM order_items WHERE order_id IN " +
                "(SELECT id FROM orders WHERE request_key = ?)",
                requestKey
            );
            jdbc.update(
                "DELETE FROM orders WHERE request_key = ?",
                requestKey
            );
        }
        if (sku != null) {
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
        if (customerId != null) {
            jdbc.update("DELETE FROM customers WHERE id = ?", customerId);
        }
        // Không dọn tax_profiles: đó là reference data do migration sở hữu.
    }
}
~~~

### Đọc ví dụ theo từng nhóm dữ liệu

| Nhóm | Nằm ở đâu trong mã? | Điều được chứng minh |
| --- | --- | --- |
| Reference | `SELECT rate FROM tax_profiles` trong `@BeforeEach` | Test environment có giá trị tham chiếu đúng và không bị sửa từ test khác |
| Fixture | `INSERT customers`, `INSERT products` và HTTP request | Mỗi test chuẩn bị đầu vào riêng, xác định và đủ để tái hiện |
| Output | `SELECT orders`, `products.stock` và `outbox_events` sau HTTP | Ứng dụng tạo đúng output và tác dụng phụ sau transaction |
| Expected oracle | `220.00`, stock `5`, count `1` | So sánh với giá trị suy từ quy tắc và input, không sao chép actual |
| Cleanup | `@AfterEach` xóa theo định danh riêng | Không dọn reference và không xóa row của test khác |

Một số điểm phải điều chỉnh khi đưa mã vào dự án thực tế:

1. `ZONE-A` và tỷ lệ `0.10` là dữ liệu giả định, chỉ phù hợp nếu migration test đã tạo đúng. Khác tên bảng, khóa ngoại, cách tính phí hoặc rounding thì phải đổi fixture/expected theo hợp đồng ứng dụng.
2. `@DirtiesContext(AFTER_CLASS)` giúp tránh tái sử dụng context đã cache với container class-scoped bị dừng; nếu suite dùng container sống theo JVM hoặc context tách riêng, chọn chiến lược vòng đời khác nhất quán.
3. Với `RANDOM_PORT`, request HTTP chạy trong server thread/transaction riêng. `@Transactional` gắn trên test method **không rollback** giao dịch đã commit của HTTP request. Do đó cleanup theo ID hoặc database riêng là cần thiết.
4. `app.outbox.publisher.enabled=false` chỉ là cấu hình minh họa nếu ứng dụng hỗ trợ. Test đang kiểm chứng transaction tạo đơn, chưa kiểm chứng Kafka/email.
5. Ví dụ chưa kiểm tra chính xác payload outbox, order items và ID trong response; bài test production nên bổ sung assertion liên kết dữ liệu ở những ranh giới nằm trong phạm vi.
6. Nếu `@BeforeEach` dừng giữa chừng, `@AfterEach` vẫn có thể dọn những row đã tạo khi JUnit còn kiểm soát lifecycle; cleanup không thay thế cơ chế thu hồi nếu JVM/CI job bị kill.
7. Trong test đầu vào không hợp lệ, query outbox qua join `orders` chỉ đủ chứng minh không có outbox **liên kết với order hiện có**. Nếu schema có `request_key` trên outbox, nên query trực tiếp theo key để loại trừ sự kiện mồ côi; nếu không có, bổ sung correlation ID kiểm chứng tại broker/outbox theo hợp đồng.

## 9. Dữ liệu trong transaction: baseline, commit và rollback

### 9.1. Cần quan sát sau commit

Một `repository.save()` thành công chưa bảo đảm transaction đã commit. Với integration test xác minh persistence và outbox, đừng chỉ assert hàm lưu được gọi: hãy đọc dữ liệu sau khi request hoàn tất và giao dịch được commit.

| Giai đoạn | Reference | Fixture | Output |
| --- | --- | --- | --- |
| Trước request | `tax_profiles` tồn tại | Customer + product, stock 7 | Chưa có order/outbox theo request key |
| Service đang xử lý | Được đọc để tính phí | Product được truy vấn/cập nhật trong transaction | Order/outbox tạm thời có thể chưa commit |
| Commit thành công | Giữ nguyên | Customer/product vẫn là dữ liệu đầu vào ban đầu theo ID, stock đã đổi | Order, items, outbox bền vững |
| Rollback | Giữ nguyên | Stock trở lại 7 | Không có order/outbox mới |

Muốn kiểm tra atomicity, gây lỗi ở một thao tác ghi **sau** khi order và stock đã được thay đổi trong transaction, rồi xác minh từ kết nối khác rằng tất cả thay đổi rollback. Input invalid bị chặn ở controller không thể một mình chứng minh rollback của transaction ghi outbox.

### 9.2. Tránh cleanup “dọn mất bằng chứng”

Đôi khi test dùng `@Sql(..., executionPhase = AFTER_TEST_METHOD)` hoặc `@AfterEach` xóa order trước khi một consumer bất đồng bộ hoàn tất. Khi đó test có thể fail ngẫu nhiên, hoặc không còn dữ liệu để giải thích lỗi. Đặt mốc kết thúc rõ ràng:

1. Thực hiện `Act`.
2. Đọc response, DB sau commit và các output cần kiểm tra.
3. Nếu có Kafka/consumer, đợi event hoặc trạng thái xử lý theo điều kiện có timeout.
4. Chặn/đóng các worker do test sở hữu nếu cần.
5. Dọn output và fixture theo quan hệ phụ thuộc.
6. Dừng container theo scope test, hoặc để harness Testcontainers quản lý.

Nếu không thể kiểm soát background tasks an toàn trên DB dùng chung, tách toàn bộ test vào container/schema riêng và bỏ môi trường đó sau khi ứng dụng đã dừng.

## 10. Khi fixture nằm trên Kafka hoặc HTTP stub

Ba nhóm dữ liệu không chỉ tồn tại ở PostgreSQL:

| Ranh giới | Reference/context | Fixture đầu vào | Actual output |
| --- | --- | --- | --- |
| Kafka producer test | Topic/schema cấu hình trong môi trường | Một outbox `PENDING` đã commit do test seed | Kafka record có topic, key, payload đúng |
| Kafka consumer test | Topic, consumer configuration | Kafka `OrderCreated` có `eventId` riêng | Trạng thái processed, DLQ hoặc HTTP email request |
| HTTP client test | Endpoint/path và contract của Email API | WireMock stub `202`, `429` hoặc `503` | HTTP request thật do SUT gửi đến stub |
| Database repository test | Migration/schema + code danh mục | Entity input tạo bằng factory | Row persist/constraint/transaction |
| Event replay test | Hợp đồng idempotency và serializer | Hai record cùng `eventId` | Không tạo side effect trùng trái hợp đồng |

**Ví dụ thay đổi vai trò:** trong test controller, outbox là **output**; trong test outbox publisher, chính một outbox đã commit là **fixture**. Trong consumer test, một Kafka record được tạo trước bằng producer của test là **fixture**, còn HTTP request tới Email stub là **output**.

Khi dùng Kafka thật qua Testcontainers, định danh message bằng `eventId`/`correlationId`, kiểm soát topic/group/offset và dùng polling với deadline hữu hạn. Đừng đọc record đầu tiên rồi coi nó là output của test hiện tại nếu topic dùng chung. Khi dùng HTTP stub, số request được assert phải lọc theo sự kiện của test hoặc reset journal an toàn khi stub không dùng đồng thời.

## 11. Chọn dữ liệu có ý nghĩa cho test biên và test lỗi

Một fixture chỉ có “happy path” chưa đủ. Thiết kế dữ liệu theo quy tắc cần chứng minh:

| Kịch bản | Reference | Fixture khác biệt | Output kỳ vọng |
| --- | --- | --- | --- |
| Tạo đơn hợp lệ | `ZONE-A rate=0.10` | Product 100.00, stock 7, qty 2 | Total 220.00, stock 5, order/outbox 1 |
| Quantity bằng 0 | Giữ nguyên | Product hợp lệ, qty 0 | HTTP 400; không order/outbox; stock 7 |
| SKU không tồn tại | Giữ nguyên | Request SKU chưa seed | Lỗi nghiệp vụ; không tạo order/outbox |
| Không đủ tồn kho | Giữ nguyên | Stock 1, qty 2 | Không bán quá tồn kho; không side effect bị cấm |
| Ghi outbox lỗi | Giữ nguyên | Fixture cho phép order lưu nhưng DB gây lỗi outbox có kiểm soát | Toàn transaction rollback |
| Gửi lại request key | Giữ nguyên | Cùng key/payload theo contract | Không tạo thêm order, không trừ stock lần hai |
| Hai request cạnh tranh | Giữ nguyên | Stock ít, request key riêng | Không oversell; số order hợp lệ khớp stock |
| Event nhận trùng | Contract Kafka/consumer cố định | Hai message có cùng eventId | Không tạo output trùng không mong muốn |

Bảng này phân biệt rõ **chỉ thay đổi fixture ở Arrange** với **thay đổi output mong đợi ở Assert**. Khi một test gặp lỗi, có thể nhìn lại input và biết nguyên nhân nghiệp vụ thay vì phải đoán dữ liệu còn lại từ các test khác.

## 12. Những lỗi phân loại dữ liệu thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Seed sẵn output (`orders`) trong test tạo order | Test có thể pass dù API không ghi gì | Chỉ seed customer/product; output phải do SUT tạo |
| Xóa reference trong `@AfterEach` | Test khác mất cấu hình cần thiết | Phân quyền sở hữu và scope cleanup |
| Thay đổi reference chung trong một test | Test khác phụ thuộc thứ tự và race | Dùng reference riêng/schema riêng cho case đặc biệt |
| Dùng dữ liệu production để fixture | Rủi ro quyền riêng tư, khó tái tạo | Dữ liệu tổng hợp/đã quản lý phù hợp |
| Expected lấy từ actual | Assertion vòng tròn, không phát hiện tính sai | Tính expected từ hợp đồng và input đã biết |
| Assume orderId luôn bằng 1 | Sequence tùy môi trường, test khác đã ghi | Lấy ID từ response/DB theo request key |
| Assert `COUNT(*)` toàn bảng | Flaky khi suite có test khác | Filter theo correlation ID riêng |
| Dùng `@Transactional` trên test HTTP rồi chờ rollback tự động | Request server có transaction độc lập | Cleanup rõ ràng hoặc môi trường riêng |
| Đọc Kafka/output ngay sau HTTP 201 | Async chưa hoàn tất | Chờ điều kiện nghiệp vụ bằng timeout |
| Xem mọi record trên cùng bảng là cùng một nhóm | Nhầm baseline và output cập nhật | Phân loại theo vai trò tại thời điểm test |
| Dùng sleep cố định để khẳng định “không có output” | Có thể kết luận quá sớm | Chờ nhánh xử lý kết thúc, kiểm tra nguồn và đích |
| Không dọn fixture có ID riêng | Suite tích lũy row, dữ liệu và chi phí | Cleanup theo ID hoặc dừng môi trường ephemeral |

## 13. Bài tập thực hành: phân loại dữ liệu trong thanh toán

Một ứng dụng xử lý `POST /payments`. Nó dùng `payment_methods` và `currencies` để xác minh yêu cầu; khách hàng có invoice chưa thanh toán; khi thành công, service ghi `payments`, cập nhật `invoices.status=PAID`, ghi `PaymentCaptured` vào outbox và phát Kafka event. Consumer gọi Ledger API qua HTTP.

Yêu cầu:

1. Lập bảng liệt kê ít nhất **hai dữ liệu tham chiếu**, **ba dữ liệu fixture** và **ba dữ liệu output**.
2. Đặt fixture cho hai case: thanh toán thành công và invoice đã trả trước đó.
3. Chỉ ra ít nhất ba assertion đầu ra trên database và một assertion trên Kafka/HTTP stub.
4. Mô tả cleanup mà không xóa danh mục tiền tệ hoặc phương thức thanh toán chung.
5. Giải thích vì sao cùng một record `PaymentCaptured` là output trong payment API test nhưng có thể là fixture trong publisher test.

### Đáp án gợi ý

| Loại | Dữ liệu | Vì sao? |
| --- | --- | --- |
| Reference | `currencies`, `payment_methods` | Quy tắc/danh mục nền được môi trường seed |
| Fixture | Customer tổng hợp, invoice `OPEN`, payment request với idempotency key | Tạo điều kiện và hành động kiểm tra |
| Output | `payments` mới, invoice chuyển `PAID`, outbox `PaymentCaptured` | Hành vi phải xảy ra khi payment thành công |
| Output bất đồng bộ | Kafka record, HTTP Ledger request | Hành vi publisher và consumer sau commit |
| Forbidden output | Payment thứ hai hoặc Ledger call trùng trái hợp đồng | Khẳng định idempotency và không tác dụng phụ thừa |

Ở case invoice đã `PAID`, trạng thái ban đầu `PAID` là **fixture của tình huống lỗi**; expected là không có payment/outbox mới. Điều này tiếp tục chứng minh dữ liệu được phân loại theo **vai trò trong kịch bản cụ thể**, không phải theo bảng.

## 14. Checklist khi thiết kế dữ liệu integration test

- [ ] Đã xác định rõ reference data, fixture đầu vào và actual output cho mỗi case.
- [ ] Reference data có nguồn version/seed rõ, được kiểm tra tiền điều kiện và không bị dọn nhầm.
- [ ] Fixture đủ nhỏ, dễ hiểu và có thể tạo lại từ test độc lập.
- [ ] Mỗi case dùng request key/SKU/eventId riêng hoặc môi trường cô lập tương đương.
- [ ] Không chèn trước row mà bài test cần chứng minh SUT đã sinh.
- [ ] Expected values được xác định từ hợp đồng và fixture, không sao chép actual output.
- [ ] Assertion output kiểm tra số lượng, giá trị, khóa liên kết và trạng thái sau commit.
- [ ] Với rollback/lỗi, assert không có output bị cấm và fixture nền giữ trạng thái đúng.
- [ ] Kafka/HTTP stub được phân loại theo vai trò trong **chính test đó**.
- [ ] Có cleanup theo quyền sở hữu, đủ an toàn cho CI chạy lặp và song song.
- [ ] Test HTTP thật không phụ thuộc giả định rollback của transaction test ở thread khác.
- [ ] Test bất đồng bộ có correlation ID và điểm hoàn tất/timeout rõ.

**Nguyên tắc cốt lõi:** **reference data** định nghĩa nền tảng và quy tắc, **fixture** tạo điều kiện cần thiết cho tình huống, còn **dữ liệu đầu ra** là hệ quả thực tế phải được chứng minh sau khi hệ thống chạy. Phân biệt đúng ba nhóm này giúp assertion không tự chứng minh chính nó, giúp cleanup không phá dữ liệu chung và giúp integration test ổn định khi chạy riêng lẻ lẫn trong toàn bộ CI suite.
