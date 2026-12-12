# Parameterized test để kiểm tra biến thể của cùng một tích hợp

> **Chương:** JUnit và build  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc ngoài, sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **nhiều biến thể của cùng một luồng tích hợp** và phân biệt chúng với những hành vi nên viết thành test riêng.
2. Sử dụng `@ParameterizedTest` của JUnit Jupiter với `@ValueSource`, `@CsvSource`, `@MethodSource` và những nguồn dữ liệu thích hợp.
3. Xây dựng ma trận gồm đầu vào, điều kiện tiền đề và kết quả dự kiến trên **HTTP, service, PostgreSQL và messaging**.
4. Dùng Spring TestContext và Testcontainers để giữ dependency thật, đồng thời tạo fixture/cleanup **riêng cho mỗi lần chạy tham số**.
5. Thiết kế tên từng invocation, giới hạn số tổ hợp, báo cáo lỗi và cấu hình Gradle/CI sao cho từng biến thể dễ truy vết.

## 1. Vấn đề: một tích hợp, nhiều dữ liệu đầu vào

Xét API tạo đơn hàng:

```text
POST /orders
  -> Spring MVC validation
  -> OrderService
  -> InventoryService
  -> JPA/JDBC
  -> PostgreSQL
```

Nghiệp vụ quy định: khách hàng đặt hàng với `quantity > 0`; nếu có đủ tồn kho, hệ thống giữ hàng và trả `201 Created`. Nếu `quantity <= 0`, request bị từ chối vì dữ liệu không hợp lệ. Nếu yêu cầu vượt quá tồn, hệ thống từ chối vì không đủ hàng. Với một fixture có 3 sản phẩm, chúng ta muốn kiểm tra ít nhất các biến thể: số lượng `1`, `3`, `4`, `0` và `-1`.

Có thể viết năm method `@Test` gần như giống nhau, nhưng cách đó lặp bước chuẩn bị database, gọi API và truy vấn trạng thái. **Parameterized test** cho phép JUnit chạy **cùng một test method nhiều lần**, mỗi lần nhận một tập tham số khác, rồi báo kết quả của từng lần chạy như một invocation riêng.

Mục tiêu không đơn thuần là giảm số dòng Java. Mục tiêu quan trọng hơn là buộc tất cả biến thể của **cùng một hợp đồng tích hợp** phải trải qua cùng luồng thực và cùng tập assertion nhất quán.

### Thế nào là “cùng một tích hợp”?

Các kịch bản thích hợp để parameterize thường có:

- **Cùng điểm vào:** ví dụ đều gọi `POST /orders`.
- **Cùng ranh giới thật:** controller → service → repository → PostgreSQL.
- **Cùng cấu trúc fixture:** chỉ các giá trị như số lượng, số dư, trạng thái hoặc loại input khác nhau.
- **Cùng loại bằng chứng:** HTTP status, số dòng được tạo, thay đổi inventory, nội dung event.
- **Cùng quy tắc cleanup:** mỗi lần chạy có thể chuẩn bị và dọn dữ liệu độc lập.

Ngược lại, “đặt hàng thành công”, “Kafka consumer xử lý sự kiện lặp” và “payment provider timeout” có thể nằm trong một hành trình nghiệp vụ nhưng khác **điểm vào, dependency và cách quan sát**. Nên chia thành các test độc lập thay vì tạo một ma trận khổng lồ trong một method.

## 2. Từ yêu cầu nghiệp vụ đến bảng biến thể

Trước khi chọn annotation, viết bảng kết quả cần chứng minh. Giả định nghiệp vụ được kiểm thử như sau:

- Mỗi lần chạy có một SKU riêng với `available = 3` và `reserved = 0`.
- Thành công trả `HTTP 201`, tạo đúng một order và một reservation, giảm tồn khả dụng theo số lượng đặt.
- `quantity <= 0` trả `HTTP 400`; `quantity > available` trả `HTTP 409`.
- Từ chối không tạo đơn hoặc reservation và không làm thay đổi inventory.
- HTTP request được xử lý đồng bộ tới khi transaction database commit. Messaging không nằm trong phạm vi ví dụ đầu tiên.

| Tên biến thể | `quantity` | HTTP dự kiến | Order mới | `available` cuối | `reserved` cuối |
| --- | ---: | --- | ---: | ---: | ---: |
| Đặt 1, còn hàng | 1 | `201 Created` | 1 | 2 | 1 |
| Đặt toàn bộ tồn | 3 | `201 Created` | 1 | 0 | 3 |
| Vượt tồn một đơn vị | 4 | `409 Conflict` | 0 | 3 | 0 |
| Số lượng bằng không | 0 | `400 Bad Request` | 0 | 3 | 0 |
| Số lượng âm | -1 | `400 Bad Request` | 0 | 3 | 0 |

Bảng là **hợp đồng giả định của ví dụ**, không phải quy ước bắt buộc của mọi API. Dự án có thể dùng `422 Unprocessable Entity` hoặc một cấu trúc lỗi khác. Khi triển khai phải lấy giá trị mong đợi từ hợp đồng thực tế, không sửa production code chỉ để khớp ví dụ.

**Điểm mấu chốt:** một biến thể hợp lệ cần chứng minh **cả phản hồi HTTP và trạng thái PostgreSQL**. Nếu chỉ assert mã HTTP, test có thể bỏ sót bug giảm tồn hai lần hoặc ghi order dù đã từ chối.

## 3. JUnit Jupiter chạy parameterized test như thế nào?

JUnit Jupiter cung cấp `@ParameterizedTest` trong module `junit-jupiter-params`. Mỗi tập arguments do một nguồn cung cấp sẽ tạo thành **một lần invocation** của cùng method.

```mermaid
flowchart LR
    Sources["Argument source<br/>ValueSource / CsvSource<br/>MethodSource"] --> Runner["JUnit Jupiter"]
    Runner --> A["Invocation #1<br/>fixture riêng"]
    Runner --> B["Invocation #2<br/>fixture riêng"]
    Runner --> C["Invocation #3<br/>fixture riêng"]
    A --> Boundary["Cùng luồng HTTP → service → DB"]
    B --> Boundary
    C --> Boundary
    Boundary --> Evidence["Assert kết quả theo<br/>expected của từng case"]
```

Với cấu hình lifecycle mặc định `PER_METHOD` của JUnit Jupiter:

1. JUnit tạo test instance cho mỗi invocation.
2. `@BeforeEach` chạy trước **mỗi** invocation.
3. Test method nhận arguments tương ứng.
4. `@AfterEach` chạy sau **mỗi** invocation, kể cả khi assertion thất bại theo cơ chế teardown thông thường.
5. `@BeforeAll`/`@AfterAll` chạy theo phạm vi class, không chạy lại theo từng case.

Spring TestContext thường **tái sử dụng Spring application context** trong cùng lớp test. Cần phân biệt hai vòng đời: **test invocation và fixture dữ liệu** có thể được tạo mới từng lần, còn **Spring context và container** thường sống qua nhiều invocation. Parameterized test không tự reset database, Kafka topic, HTTP stub hoặc cache.

### Điều được chia sẻ và điều phải làm mới

| Thành phần | Vòng đời thường thấy | Cách xử lý |
| --- | --- | --- |
| Test instance JUnit | Mới theo invocation ở `PER_METHOD` mặc định | Chứa request key/SKU của case; tránh static state phụ thuộc case |
| `@BeforeEach`/`@AfterEach` | Chạy cho từng invocation | Seed/cleanup fixture theo khóa riêng |
| Spring application context | Cache cho class/các class có cấu hình tương thích | Không giả định property/bean được tạo lại sau mỗi tham số |
| Testcontainers container `static @Container` | Thường sống theo class với JUnit extension | Dùng chung DB engine; fixture từng case vẫn phải cô lập |
| HTTP stub server | Có thể sống cả class | Reset stub mapping và request journal theo case |
| Kafka consumer/topic | Có thể sống lâu hơn một invocation | Dùng `eventId`/correlation ID hoặc topic/group riêng khi cần |

Khi bật chế độ parallel execution, test instance/fixture riêng vẫn chưa đủ nếu dùng chung bảng/trạng thái toàn cục. Những test thay đổi cùng resource cần partition, khóa thích hợp hoặc cấu hình chạy tuần tự có chủ đích.

## 4. Chọn nguồn tham số phù hợp

| Nguồn | Khi nào hợp lý | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| `@ValueSource` | Một tham số kiểu đơn giản, tập cố định ngắn | Số lượng không hợp lệ: `0`, `-1` | Không biểu diễn trực tiếp nhiều cột expected |
| `@CsvSource` | Vài tham số scalar, mỗi dòng là một case | `quantity,expectedStatus` | Dễ khó đọc khi nhiều cột hoặc dữ liệu có dấu phẩy/quote |
| `@CsvFileSource` | Ma trận dữ liệu tương đối lớn được duy trì trong test resources | Nhiều mã lỗi/giá trị biên | Cần file thực trong classpath, quản lý encoding và phiên bản fixture |
| `@MethodSource` | Case có đối tượng, enum, cấu trúc expected phức tạp | `OrderCase` gồm quantity, status và trạng thái DB | Cần tự quản lý cấu trúc dữ liệu và tên case |
| `@EnumSource` | Tất cả hoặc một tập hằng enum | Trạng thái order/loại payment event | Tránh assert một luật giả định chung cho các trạng thái khác semantics |
| `@NullSource`, `@EmptySource`, `@NullAndEmptySource` | Tên, header, chuỗi/collection thiếu hoặc rỗng | `customerId = null`/`""` | Không dùng `@NullSource` trực tiếp với tham số primitive như `int` |
| `@ArgumentsSource`/`ArgumentsProvider` | Nguồn case phức tạp, cần tái sử dụng giữa nhiều class | Bộ case đọc từ fixture generator | Dễ tăng độ trừu tượng quá mức cho vài case |

Ví dụ nhỏ chỉ kiểm tra input không hợp lệ, với HTTP/fixture được chuẩn bị trong cùng lớp test:

```java
@ParameterizedTest(name = "quantity={0} phải bị từ chối")
@ValueSource(ints = {0, -1})
void rejectsNonPositiveQuantity(int quantity) {
    // Gọi HTTP thật với fixture riêng.
    // Assert HTTP 400 và database không thay đổi.
}
```

Ví dụ hai cột:

```java
@ParameterizedTest(name = "quantity={0} → HTTP {1}")
@CsvSource({
    "0, 400",
    "-1, 400",
    "4, 409"
})
void rejectsInvalidOrUnavailableQuantity(
        int quantity, int expectedStatus) {
    // Fixture có 3 sản phẩm khả dụng.
    // Assert status.value() == expectedStatus và DB không đổi.
}
```

Chỉ dùng `@CsvSource` khi biểu thức vẫn dễ hiểu. Một dòng CSV có mười cột `true,false,0,1,null,...` rất khó review và dễ hoán đổi tham số. Với scenario nhiều assertion, hãy dùng một kiểu dữ liệu đặt tên.

### Cẩn thận với `null` và chuỗi rỗng

Trong JUnit Jupiter, `@CsvSource` có quy tắc riêng để diễn giải phần không có giá trị, chuỗi rỗng được trích dẫn và ký hiệu null; cần khai báo `nullValues`/`emptyValue` khi thích hợp và kiểm tra kết quả parsing thực. Với số nguyên primitive, null không hợp lệ. Nếu test request body thiếu trường, phương án rõ hơn là tạo `Map`/DTO trong `@MethodSource` để phân biệt **không có field**, **field null**, **chuỗi rỗng** và **giá trị số bằng 0**.

## 5. Ví dụ hoàn chỉnh theo phạm vi: HTTP → service → PostgreSQL

### 5.1. Phạm vi và điều kiện của ví dụ

Giả sử ứng dụng Spring Boot có các thành phần:

- Endpoint `POST /orders` nhận JSON với `requestKey`, `sku`, `quantity`.
- `orders(id, request_key, sku, quantity, ...)` lưu đơn hàng khi thành công.
- `inventory(sku, available, reserved)` lưu lượng còn và đang giữ.
- `reservations(order_id, sku, quantity)` lưu reservation theo đơn.
- Application service cập nhật các bảng cùng một transaction PostgreSQL và commit trước khi trả `201`.
- Các background worker không thuộc phạm vi được cấu hình riêng trong profile test; schema/migration được chuẩn bị trước khi chạy case.

Với các giả định này, một lớp test sử dụng `@MethodSource` để mô tả cases có tên và expected state rõ ràng:

```java
import java.util.Map;
import java.util.UUID;
import java.util.stream.Stream;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderQuantityVariantsIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    private String sku;
    private String requestKey;

    // Java 17 record: mỗi case mang cả input lẫn kết quả dự kiến.
    record OrderCase(
            int quantity,
            HttpStatus expectedStatus,
            int expectedOrders,
            int expectedAvailable,
            int expectedReserved) {}

    static Stream<Arguments> orderCases() {
        return Stream.of(
                Arguments.of("đặt 1 sản phẩm",
                        new OrderCase(1, HttpStatus.CREATED, 1, 2, 1)),
                Arguments.of("đặt hết 3 sản phẩm",
                        new OrderCase(3, HttpStatus.CREATED, 1, 0, 3)),
                Arguments.of("đặt vượt tồn",
                        new OrderCase(4, HttpStatus.CONFLICT, 0, 3, 0)),
                Arguments.of("quantity bằng 0",
                        new OrderCase(0, HttpStatus.BAD_REQUEST, 0, 3, 0)),
                Arguments.of("quantity âm",
                        new OrderCase(-1, HttpStatus.BAD_REQUEST, 0, 3, 0))
        );
    }

    @BeforeEach
    void prepareFreshFixture() {
        sku = "IT-" + UUID.randomUUID();
        requestKey = UUID.randomUUID().toString();

        jdbc.update("""
                insert into inventory (sku, available, reserved)
                values (?, 3, 0)
                """, sku);
    }

    @ParameterizedTest(name = "[{index}] {0}")
    @MethodSource("orderCases")
    void handlesOrderQuantityVariants(
            String displayName, OrderCase scenario) {

        var response = http.postForEntity(
                "/orders",
                Map.of("requestKey", requestKey,
                       "sku", sku,
                       "quantity", scenario.quantity()),
                Map.class);

        // Bằng chứng ở ranh giới HTTP.
        assertThat(response.getStatusCode())
                .isEqualTo(scenario.expectedStatus());

        // Bằng chứng sau commit ở PostgreSQL thật.
        Integer orderCount = jdbc.queryForObject("""
                select count(*) from orders where request_key = ?
                """, Integer.class, requestKey);
        assertThat(orderCount).isEqualTo(scenario.expectedOrders());

        Map<String, Object> stock = jdbc.queryForMap("""
                select available, reserved from inventory where sku = ?
                """, sku);
        int available = ((Number) stock.get("available")).intValue();
        int reserved = ((Number) stock.get("reserved")).intValue();

        assertThat(available).isEqualTo(scenario.expectedAvailable());
        assertThat(reserved).isEqualTo(scenario.expectedReserved());
        assertThat(available).isGreaterThanOrEqualTo(0);
        assertThat(reserved).isGreaterThanOrEqualTo(0);
        assertThat(available + reserved).isEqualTo(3);

        Number quantityHeld = jdbc.queryForObject("""
                select coalesce(sum(quantity), 0)
                from reservations where sku = ?
                """, Number.class, sku);
        assertThat(quantityHeld).isNotNull();
        assertThat(quantityHeld.intValue())
                .isEqualTo(scenario.expectedReserved());
    }

    @AfterEach
    void cleanupFixture() {
        // Xóa đúng dữ liệu của invocation này, theo thứ tự FK.
        if (requestKey != null) {
            jdbc.update("""
                    delete from reservations where order_id in
                    (select id from orders where request_key = ?)
                    """, requestKey);
            jdbc.update(
                    "delete from orders where request_key = ?", requestKey);
        }
        if (sku != null) {
            jdbc.update("delete from inventory where sku = ?", sku);
        }
    }
}
```

**Lưu ý khi áp dụng:** Đây là **mẫu minh họa phụ thuộc hợp đồng/schema giả định**, không phải test có thể dán vào bất kỳ repository rồi chạy ngay. Cần điều chỉnh request DTO, mapping mã lỗi, migration, bảo mật, tên bảng/cột, tính năng bật/tắt background worker và cleanup cho project thực. Lớp test giữ lifecycle mặc định `PER_METHOD`, không bật `@TestInstance(PER_CLASS)`, để tránh chia sẻ field của từng invocation.

### 5.2. Giải thích các quyết định kỹ thuật

1. **Dùng `@MethodSource` vì expected nhiều chiều.** `OrderCase` đặt tên cho từng thuộc tính, giúp reviewer hiểu trường nào là input, trường nào là expected. Method source `static` tương thích với lifecycle mặc định.
2. **Mỗi invocation có fixture riêng.** `@BeforeEach` tạo `sku` và `requestKey` duy nhất; dù Spring context/PostgreSQL container dùng chung, dữ liệu không mặc nhiên dùng chung.
3. **Giữ ranh giới tích hợp thật.** `@SpringBootTest(RANDOM_PORT)` khởi động HTTP server; `TestRestTemplate` đi qua HTTP; `@ServiceConnection` kết nối PostgreSQL container thật.
4. **Kiểm tra tác dụng phụ ngoài response.** Test đối chiếu số order, tồn khả dụng, reserved và tổng reservation. Các assertion này có thể bắt được bug “trả 201 nhưng không giữ hàng” hoặc “trả 409 nhưng vẫn trừ tồn”.
5. **Cleanup có phạm vi.** `@AfterEach` xóa theo khóa đã tạo, thứ tự dựa trên quan hệ khóa ngoại của schema giả định. Cần mở rộng cleanup nếu ứng dụng còn outbox, audit hoặc bảng liên quan.
6. **Phân biệt lifecycle.** `@DirtiesContext(AFTER_CLASS)` loại Spring context khỏi cache sau class để tránh tái sử dụng một datasource đã trỏ tới container được dừng cùng class; nó có thể làm suite chậm hơn. Một suite lớn có thể tổ chức vòng đời container chung phù hợp.

### 5.3. Vì sao không gắn `@Transactional` lên method HTTP test?

Với `RANDOM_PORT`, HTTP request được xử lý trong server thread/transaction riêng. Transaction gắn trên method JUnit, nếu có, **không tự rollback dữ liệu server đã commit**. Hơn nữa, transaction của test có thể giữ lock khiến request thật bị kẹt nếu test seed fixture rồi chưa commit.

Ví dụ dùng `JdbcTemplate` để seed trước HTTP request trong chế độ auto-commit thông thường, sau đó đọc trạng thái đã commit và cleanup riêng. Với nhiều bảng/fixture phức tạp, nên dùng một setup transaction rõ ràng **commit trước khi phát HTTP request**. Khi cần kiểm tra ranh giới transaction/rollback, thiết kế kịch bản riêng thay vì ẩn mọi thứ sau `@Transactional`.

## 6. Dữ liệu test là biến thể của *hành vi*, không phải chỉ input

Một ma trận tốt nên bao phủ ít nhất những nhóm giá trị sau, khi nghiệp vụ có yêu cầu:

| Nhóm | Ví dụ | Rủi ro tích hợp |
| --- | --- | --- |
| **Giá trị danh nghĩa** | `quantity=1` | Mapping JSON → service → DB |
| **Biên dưới hợp lệ** | `quantity=1` khi min=1 | Sai điều kiện `>`/`>=` |
| **Biên trên hợp lệ** | `quantity=available` | Logic kiểm tra tồn và transaction |
| **Vượt biên** | `quantity=available+1` | Không rollback đúng hoặc oversell |
| **Input không hợp lệ** | `0`, `-1` | Validation layer và không phát sinh tác dụng phụ |
| **Định dạng thiếu/khác kiểu** | Không có field, field null, chuỗi thay cho số | JSON binding/validation và thông báo lỗi |
| **Trạng thái dependency** | DB unique constraint, HTTP 503, broker unavailable | Error mapping, retry, compensation |
| **Replay/idempotency** | Gửi lại cùng key/cùng payload | Không tạo tác dụng phụ trùng |

Không nhất thiết đưa tất cả vào một method. Chẳng hạn, kịch bản replay cần **hai request** trong cùng invocation; nó nên có test parameterized riêng theo biến thể replay, hoặc một test độc lập khi chỉ có một trường hợp. Kịch bản lỗi DB cần fault injection/migration tương ứng nên có thể sở hữu setup khác.

### Ví dụ: parameterize replay nhưng giữ đúng hợp đồng

Giả sử API phân biệt replay theo `idempotencyKey`:

| Lần gọi thứ hai | Expected | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Cùng key, cùng payload | Trả lại kết quả cũ theo hợp đồng | Cùng order ID, một order/reservation |
| Cùng key, payload khác | Bị từ chối theo hợp đồng | Không có tác dụng phụ mới |
| Key khác, cùng payload | Một yêu cầu nghiệp vụ mới (nếu còn tồn) | Số order và reservation tương ứng |

Ba trường hợp này có **chuỗi hành động hai bước** khác test chỉ gọi một request. Chúng có thể dùng `@MethodSource` riêng với loại `ReplayCase` và assertion riêng; không nên nhét vào cột `boolean shouldReplay` của test `quantity` ban đầu.

## 7. Parameterized test với HTTP client, messaging và dependency ngoài

### 7.1. HTTP client thật + WireMock response theo tham số

Nếu muốn kiểm tra `PaymentHttpClient` xử lý các loại response từ provider, dùng HTTP stub server với mapping reset **mỗi invocation** và để client của ứng dụng chạy thật:

| Stub trả về | Kỳ vọng của client/service | Evidence |
| --- | --- | --- |
| `200` với `AUTHORIZED` | Lưu trạng thái chấp thuận | Verify request + trạng thái DB sau commit |
| `402`/`422` với lỗi nghiệp vụ theo hợp đồng | Trạng thái bị từ chối | Không lưu trạng thái thanh toán thành công |
| `429` kèm retry policy | Retry có giới hạn | Verify số HTTP requests thực tới stub |
| `503` | Error mapping/compensation đúng | Không sinh duplicate charge attempt hoặc order sai |
| Response chậm hơn timeout | Timeout/fallback đúng | Test kết thúc trước deadline phù hợp, không treo |

```java
// Ví dụ một đoạn trong test class đã có WireMockServer paymentStub:
@ParameterizedTest(name = "payment HTTP {0}")
@ValueSource(ints = {429, 500, 503})
void handlesRetryableResponses(int providerStatus) {
    paymentStub.resetAll(); // Quan trọng cho từng invocation.
    paymentStub.stubFor(post(urlEqualTo("/charges"))
            .willReturn(aResponse().withStatus(providerStatus)));

    // Gọi HTTP/client thật đến stub; kiểm tra outcome và retry policy
    // theo hợp đồng cụ thể của ứng dụng, không mặc định 429/500/503
    // đều được retry với cùng số lần.
}
```

Nếu mỗi mã HTTP cần cách xử lý khác, `@MethodSource` nên cung cấp cả `providerStatus`, `expectedRetryCount` và `expectedDomainState`. Việc cùng nằm trong nhóm HTTP lỗi không đồng nghĩa cùng luật retry.

### 7.2. Kafka/consumer: thay biến thể message, không thay bằng mock broker

Với kiểm thử message consumer, nguồn tham số có thể chứa:

- Event hợp lệ ở version hiện tại.
- Event thiếu field bắt buộc.
- Event cũ/không đúng schema version.
- Event lặp `eventId`.
- Event hợp lệ nhưng đến trễ hoặc đảo thứ tự version.

Mỗi invocation cần chuẩn bị `eventId` và `correlationId` riêng, gửi record qua Kafka broker thật (ví dụ Testcontainers) và đợi tác dụng phụ downstream bằng polling với deadline. Đừng dùng `Thread.sleep` cố định hay assert “handler chỉ được gọi một lần” khi hệ thống hỗ trợ at-least-once delivery.

Ví dụ về điều kiện chờ:

```java
// orderId và expectedVersion được cấp riêng cho invocation.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() ->
        assertThat(
                readModelRepository.findVersionByOrderId(orderId))
                .isGreaterThanOrEqualTo(expectedVersion));
```

Đây là đoạn **minh họa**: cần cấu hình Awaitility, repository, message publisher và readiness của consumer trong test thật. Nếu event bị từ chối theo hợp đồng, assertion nên kiểm tra dead-letter queue hoặc trạng thái lỗi tương ứng, không áp dụng cùng điều kiện hội tụ cho mọi variant.

### 7.3. Tách biến thể lỗi có rủi ro làm hỏng môi trường

Không nên parameterize tình huống **dừng PostgreSQL container** rồi thử khởi động lại giữa các invocation trong cùng Spring context nếu test sau còn dùng connection pool cũ. Những biến thể thay đổi topology/lifecycle dependency nên chạy **test class/context riêng**, hoặc có setup/teardown cô lập đủ mạnh. Parameterized test thích hợp nhất khi cấu hình ranh giới giữ ổn định và biến thể có thể được reset sạch trong cùng môi trường.

## 8. Build và cấu hình JUnit Jupiter

### 8.1. Gradle Kotlin DSL (ví dụ)

Một dự án Spring Boot dùng Gradle có thể khai báo các dependency test như sau, với version được quản lý bởi Spring Boot dependency management/BOM phù hợp:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

`spring-boot-starter-test` thường đã mang JUnit Jupiter, gồm hỗ trợ `@ParameterizedTest`; nếu không dùng starter, cần khai báo `org.junit.jupiter:junit-jupiter-params` cùng phiên bản tương thích với JUnit Jupiter engine. Không trộn phiên bản JUnit API/engine/params tùy tiện.

Ví dụ chạy:

```powershell
./gradlew test --tests "*OrderQuantityVariantsIT"
```

Lệnh trên chỉ minh họa cách filter class **khi class đã được Gradle test task khám phá**. Nhiều dự án đặt integration test vào source set/task riêng, ví dụ `integrationTest`; khi đó phải chạy task thực tế của dự án và đặt dependency/lifecycle đúng source set. Không giả định mọi lớp kết thúc bằng `IT` đều được tự động đưa vào suite nếu cấu hình build đã lọc pattern.

### 8.2. Maven

Trong dự án Spring Boot Maven, `spring-boot-starter-test` (scope `test`), `spring-boot-testcontainers` và Testcontainers test dependencies cung cấp bộ thư viện tương tự. Maven Surefire hoặc Failsafe phải chạy trên JUnit Platform và có pattern nhận diện lớp test. Nếu tên lớp kết thúc bằng `IT`, nhiều cấu hình dùng Failsafe cho integration-test phase; cần bảo đảm test nằm ở đúng phase, không chỉ được compile.

**Kiểm chứng thực tế:** khi chạy build, CI phải ghi nhận **năm invocation** của ví dụ (không phải chỉ một method có tên), và báo chính xác biến thể nào thất bại. Nếu báo cáo không xuất hiện các invocation dự kiến, hãy kiểm tra annotation, arguments source, naming rule, source set và test filter trước khi kết luận test “đã chạy”.

### 8.3. Tên invocation giúp đọc kết quả CI

`@ParameterizedTest(name = "[{index}] {0}")` khi tham số đầu là tên case sẽ tạo tên như:

```text
OrderQuantityVariantsIT
  [1] đặt 1 sản phẩm              PASSED
  [2] đặt hết 3 sản phẩm          PASSED
  [3] đặt vượt tồn                PASSED
  [4] quantity bằng 0            PASSED
  [5] quantity âm                FAILED
```

Khi biến thể cuối lỗi, người đọc có thể tìm ngay input, kỳ vọng và truy vấn DB liên quan. Nếu dùng mã case ổn định như `QTY_NEGATIVE` trong tên, báo cáo qua nhiều lần chạy và build sẽ dễ so sánh hơn.

## 9. Những lỗi thường gặp

| Sai lầm | Vì sao gây lỗi hoặc tín hiệu sai | Cách làm tốt hơn |
| --- | --- | --- |
| Nhồi mọi thứ vào một `@CsvSource` 12 cột | Dữ liệu khó hiểu, dễ lệch thứ tự expected | Dùng `record`/`@MethodSource` với field có tên |
| Dùng cùng `requestKey`/SKU cho mọi invocation | Case sau phụ thuộc dữ liệu case trước | Sinh fixture/key riêng trong `@BeforeEach` |
| Coi `@ParameterizedTest` tự reset Spring context/DB | JUnit có invocation mới nhưng dependency thường dùng chung | Cleanup có phạm vi, reset HTTP stub/broker state |
| Chỉ assert HTTP status | DB có thể thay đổi sai dù HTTP trả đúng | Assert business state sau commit |
| Dùng `@Transactional` trên test HTTP để cleanup | Transaction request ở server thread có thể đã commit | Cleanup explicit hoặc database/schema riêng |
| Tái sử dụng static `Map` làm request rồi sửa mỗi case | Chạy parallel hoặc test khác có thể thấy dữ liệu cũ | Tạo DTO/Map mới cho mỗi invocation |
| Dùng một expected chung cho mọi `4xx/5xx` | Các lỗi có semantics và retry policy khác nhau | Đưa expected status/retry/state vào từng case |
| Dừng/chạy lại container trong một method parameterized | Spring context giữ connection/client đã tạo | Tách class/context hoặc quản lý vòng đời độc lập |
| Dùng sleep cố định để đợi Kafka | Flaky khi CI tải cao, chậm khi máy nhanh | Polling có deadline theo event/correlation ID |
| Chạy quá nhiều tổ hợp không có căn cứ | Suite chậm, khó chẩn đoán, nhiều case tương đương | Dùng equivalence class, boundary analysis, pairwise khi phù hợp |
| Xem “method test xanh” là “mọi case xanh” | Có thể case source không được phát hiện hoặc test bị lọc | Xác nhận số invocation trong JUnit/CI report |
| Dùng `@TestInstance(PER_CLASS)` và field mutable không kiểm soát | Dữ liệu có thể rò giữa invocation, nhất là khi song song | Giữ `PER_METHOD` hoặc cô lập state cẩn thận |

## 10. Thiết kế ma trận đủ sâu mà không bùng nổ tổ hợp

Giả sử `POST /checkout` phụ thuộc bốn yếu tố:

```text
paymentResult = {APPROVED, DECLINED, TIMEOUT}
quantity      = {1, 3, 4}
idempotency   = {NEW, REPLAY}
databaseState = {AVAILABLE, CONSTRAINT_CONFLICT}
```

Tích Descartes tạo `3 × 3 × 2 × 2 = 36` tổ hợp. Không phải mọi tổ hợp đều có ý nghĩa; ví dụ payment timeout có thể xảy ra trước/ sau commit, và replay cần **một request trước đó** để tồn tại state. Nếu tạo ma trận bằng nested loops mà không định nghĩa tiền đề, test dễ phức tạp nhưng bằng chứng yếu.

Một cách chọn hợp lý:

1. **Dùng phân vùng tương đương** cho input: hợp lệ danh nghĩa, hợp lệ ở biên, vượt biên, không hợp lệ.
2. **Ưu tiên đường rủi ro cao**: duplicate charge, transaction rollback, Kafka duplicate và concurrency.
3. **Tách scenario có trình tự khác biệt**: replay/retry hay compensation cần các bước/fixture riêng.
4. **Đưa case vào `@MethodSource`** với tên mô tả và expected state, không dựng mọi tổ hợp tự động nếu thiếu lý do.
5. **Kiểm tra coverage của ranh giới**: mỗi case có đi qua dependency thật cần xác minh và quan sát sau ranh giới không?

Tùy miền nghiệp vụ, kỹ thuật pairwise có thể giúp giảm số tổ hợp với nhiều biến độc lập. Tuy nhiên, pairwise **không thay thế** các trường hợp đặc biệt như race condition hay hai lỗi phối hợp gây vi phạm invariant.

## 11. Bài tập thực hành: cập nhật enrollment bằng nhiều trạng thái

**Bối cảnh:** API `POST /enrollments` ghi enrollment vào PostgreSQL; khi thành công, tạo một outbox row `EnrollmentCreated` để relay có thể phát tới Kafka. Một người học không được đăng ký trùng cùng khóa học; course đã đóng hoặc hết chỗ không tạo enrollment thành công.

**Yêu cầu:** thiết kế một `@MethodSource` cho các biến thể của **cùng luồng HTTP → service → PostgreSQL**, với một fixture mới mỗi invocation.

Giả sử quy tắc:

- Course còn 2 chỗ và mở: yêu cầu mới trả `201`, tạo enrollment và outbox.
- Course đã đóng: trả `409`, không tạo enrollment/outbox.
- Course hết chỗ: trả `409`, không tạo enrollment/outbox.
- Thiếu `learnerId`: trả `400`, không tạo enrollment/outbox.

### Một ma trận đáp án

| Case | Course mở? | Ghế còn | `learnerId` | HTTP | Enrollments mới | Outbox mới |
| --- | --- | ---: | --- | --- | ---: | ---: |
| `ENROLL_OK` | Có | 2 | Hợp lệ | `201` | 1 | 1 |
| `ENROLL_CLOSED` | Không | 2 | Hợp lệ | `409` | 0 | 0 |
| `ENROLL_FULL` | Có | 0 | Hợp lệ | `409` | 0 | 0 |
| `ENROLL_MISSING_LEARNER` | Có | 2 | Thiếu | `400` | 0 | 0 |

Ví dụ cấu trúc nguồn cases (chưa bao gồm các bean/test fixture của ứng dụng):

```java
record EnrollmentCase(
        boolean courseOpen,
        int availableSeats,
        boolean includeLearnerId,
        int expectedStatus,
        int expectedEnrollmentRows,
        int expectedOutboxRows) {}

static Stream<Arguments> enrollmentCases() {
    return Stream.of(
            Arguments.of("ENROLL_OK",
                    new EnrollmentCase(true, 2, true, 201, 1, 1)),
            Arguments.of("ENROLL_CLOSED",
                    new EnrollmentCase(false, 2, true, 409, 0, 0)),
            Arguments.of("ENROLL_FULL",
                    new EnrollmentCase(true, 0, true, 409, 0, 0)),
            Arguments.of("ENROLL_MISSING_LEARNER",
                    new EnrollmentCase(true, 2, false, 400, 0, 0))
    );
}
```

**Cách kiểm chứng:**

1. Với từng case, tạo `courseId`, `requestKey` và `learnerId` (nếu áp dụng) khác nhau.
2. Seed course trong PostgreSQL thật với trạng thái và số chỗ đã nêu; commit fixture trước HTTP request.
3. Gọi API thật bằng `TestRestTemplate` hoặc HTTP client khác; không mock repository nếu mục tiêu là persistence.
4. Assert mã HTTP và truy vấn `enrollments` + `outbox_events` theo `requestKey`/`courseId`. Với case bị từ chối, số chỗ vẫn nguyên.
5. Cleanup theo đúng khóa dữ liệu của case, đừng xóa toàn bộ bảng dùng chung.

Bài tập này chỉ chứng minh **outbox được ghi cùng dữ liệu nghiệp vụ**. Nếu muốn kiểm chứng Kafka thật nhận được event, phải bổ sung một bài kiểm thử producer/relay/broker với cơ chế quan sát riêng; không suy diễn từ một row trong outbox.

### Câu hỏi tự đánh giá

- **Khi nào dùng `@CsvSource` thay vì `@MethodSource`?** Khi chỉ có một vài giá trị scalar và expected đơn giản; khi cần DTO/fixture/expected state nhiều chiều, `@MethodSource` dễ đọc hơn.
- **Vì sao `@BeforeEach` phải chạy cho từng invocation?** Vì các trạng thái dữ liệu trước đó có thể thay đổi kết quả; mỗi case cần một điểm khởi đầu xác định.
- **Vì sao không dùng một static SKU rồi tin `@AfterEach` sẽ đủ?** Test chạy parallel, crash hoặc cleanup lỗi có thể khiến case khác tranh chấp cùng hàng dữ liệu; định danh riêng giúp khoanh vùng.
- **Vì sao JUnit tên từng invocation quan trọng?** Nó cho biết chính xác biến thể nào thất bại trên CI và giúp lặp lại trường hợp lỗi.
- **Có nên parameterize cả việc bật/tắt Docker container cho từng case không?** Chỉ khi có thiết kế context/lifecycle phù hợp; thường nên tách kiểm thử hạ tầng ra khỏi ma trận dữ liệu cùng luồng.

## 12. Checklist trước khi đưa parameterized integration test vào CI

- [ ] Các case thật sự đi qua cùng điểm vào và ranh giới tích hợp cần kiểm chứng.
- [ ] Mỗi dòng có tên nhận diện, input, tiền đề và kết quả dự kiến rõ ràng.
- [ ] Có giá trị danh nghĩa, biên hợp lệ và lỗi quan trọng theo hợp đồng nghiệp vụ.
- [ ] Nguồn tham số được chọn phù hợp: `@ValueSource`/`@CsvSource` cho đơn giản, `@MethodSource` cho nhiều chiều.
- [ ] Spring context/container được quản lý đúng vòng đời; test không giả định context reset sau từng invocation.
- [ ] `@BeforeEach` cấp fixture riêng từng case; `@AfterEach` dọn dữ liệu trong phạm vi sở hữu.
- [ ] Test HTTP không dựa vào `@Transactional` của JUnit để rollback transaction phía server.
- [ ] Assertions kiểm tra cả HTTP response và trạng thái DB/broker/consumer thực theo phạm vi.
- [ ] Nếu dùng stub HTTP, request journal/mapping được reset giữa invocation; nếu dùng Kafka, correlation ID riêng và polling có deadline.
- [ ] Test không vô tình dùng mutable static shared state khi chạy song song.
- [ ] Số tổ hợp có cơ sở, không tạo ma trận khổng lồ chỉ vì có nhiều biến.
- [ ] Build/JUnit Platform thực sự khám phá lớp test; CI report thể hiện đầy đủ từng invocation.
- [ ] Failure message và tên case đủ dữ liệu để nhận diện đầu vào và ranh giới sai mà không lộ secret.

## Ghi nhớ

`@ParameterizedTest` phát huy giá trị khi các biến thể đều kiểm tra **cùng một hợp đồng qua cùng ranh giới tích hợp**. Chọn nguồn arguments dễ đọc, mô tả rõ expected của mỗi case, chuẩn bị và dọn fixture riêng trong `@BeforeEach`/`@AfterEach`, rồi kiểm chứng kết quả quan sát được sau HTTP, commit database hoặc xử lý messaging. Với JUnit Jupiter, Spring TestContext và Testcontainers, cách làm này giúp bao phủ các biên quan trọng của API/service/database mà vẫn giữ bộ test ổn định, dễ chẩn đoán và dễ vận hành trong CI.
