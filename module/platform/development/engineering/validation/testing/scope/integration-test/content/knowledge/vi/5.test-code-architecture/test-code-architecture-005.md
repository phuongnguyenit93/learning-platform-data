# Thiết kế test data builder thể hiện dữ liệu nghiệp vụ

> **Chương:** Kiến trúc mã kiểm thử  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Bối cảnh:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

1. Giải thích vì sao **test data builder** là một thành phần của kiến trúc mã kiểm thử chứ không chỉ là cách rút ngắn lệnh khởi tạo đối tượng.
2. Thiết kế builder có **mặc định hợp lệ**, phương thức đặt tên theo nghiệp vụ, khả năng tùy chỉnh dữ liệu biên và kết quả xây dựng có trạng thái độc lập.
3. Phân biệt builder tạo **dữ liệu**, fixture tạo **trạng thái hệ thống**, và helper kích hoạt **hành động kiểm thử**.
4. Sử dụng builder trong integration test JUnit/Spring với PostgreSQL từ Testcontainers để xác minh HTTP response, transaction và dữ liệu thật.
5. Thiết kế dữ liệu cho các tình huống không tồn tại, trùng lặp, bất đồng bộ và chạy song song mà không gây ảnh hưởng giữa các test trong CI.

## 1. Vấn đề: test có dữ liệu nhưng không nói rõ nghiệp vụ

Giả sử một bài test kiểm tra hệ thống giữ hàng trước khi tạo đơn. Đoạn mã sau khó hiểu dù có thể chạy:

~~~java
var request = new ReservationRequest(
    "x1", "y2", 3, "V2", null, true
);
var stock = new StockRow("y2", 3, 0, "ACTIVE", false);
~~~

Người đọc phải mở định nghĩa từng constructor để biết:

- Giá trị nào là mã đơn, mã sản phẩm hay số lượng?
- Vì sao chọn số lượng 3?
- Trạng thái nào là dữ liệu hợp lệ mặc định và trường nào đang được cố ý thay đổi?
- Một bài test khác có thể tái sử dụng đối tượng này mà không mang theo trạng thái cũ không?
- Dữ liệu chỉ tồn tại trong bộ nhớ hay đã được ghi vào database?

Nếu mỗi test tự dựng request, entity, JSON, SQL và message với các giá trị tùy ý, bộ test rất dễ xuất hiện **magic values**, fixture trùng khóa, thiếu trường bắt buộc và lỗi do dữ liệu chung khi chạy song song.

**Test data builder** giải quyết phần kiến trúc này bằng cách cung cấp một cách tạo dữ liệu có **ý nghĩa nghiệp vụ rõ ràng**:

~~~java
var request = ReservationRequestBuilder.forCase(testId)
    .withQuantity(3)
    .build();

var stock = StockRowBuilder.forSku(request.sku())
    .withAvailable(3)
    .build();
~~~

Chỉ cần đọc đoạn mã, ta thấy tình huống: **đặt số lượng đúng bằng tồn kho đang có**. Builder che đi chi tiết khởi tạo không liên quan, trong khi các giá trị quyết định scenario được viết rõ ngay tại nơi test.

> Nguyên tắc trung tâm: **Ẩn phần dữ liệu không quan trọng đối với câu chuyện kiểm thử, nhưng làm nổi bật những dữ liệu làm nên quy tắc nghiệp vụ đang được chứng minh.**

## 2. Phạm vi trách nhiệm: builder, fixture và hành động

Ba loại helper dễ bị trộn lẫn dù có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm | Ví dụ | Không nên tự làm |
|---|---|---|---|
| **Test data builder** | Tạo đối tượng dữ liệu có thể thay đổi từng thuộc tính | Tạo một yêu cầu giữ hàng với số lượng 3 | Tự insert DB, gửi HTTP, publish Kafka |
| **Fixture store/setup** | Thiết lập trạng thái ban đầu thật trong phạm vi SUT | Insert stock có lượng tồn 3 vào PostgreSQL | Quyết định quy tắc trả HTTP hoặc che assertion |
| **Action/helper** | Kích hoạt đường đi cần kiểm thử | Gửi POST bằng MockMvc, publish event vào broker | Tạo trạng thái ngầm khó theo dõi |
| **Assertion helper** | Đọc và diễn đạt kết quả cần chứng minh | Đếm reservation, đọc số tồn kho | Tự thay đổi DB để làm test xanh |

Một cấu trúc dễ đọc:

~~~text
Given  ReservationRequestBuilder tạo yêu cầu nghiệp vụ
       StockRowBuilder tạo mô tả dữ liệu kho
       InventoryFixtureStore ghi kho vào database thật

When   MockMvc gửi yêu cầu qua controller → service → repository

Then   Assert response và đọc lại database để xác nhận trạng thái
~~~

Builder chủ yếu trả về **giá trị**, không có side effect. Nếu phương thức có tên như **aCustomer()** lại tự gọi API hoặc tạo 6 bản ghi liên quan, người đọc không thể dự đoán trạng thái test. Hãy đặt thao tác ghi trong fixture store với tên rõ ràng như **insertStock**, **createCustomerThroughApi**, hoặc **seedEventInbox**.

### Phân biệt với các mẫu tạo dữ liệu khác

- **Object Mother** thường là tập phương thức tĩnh trả về các biến thể dựng sẵn, ví dụ **validReservation()** hoặc **outOfStockReservation()**. Cách này tiện khi số tổ hợp ít nhưng dễ bùng nổ khi mỗi field có nhiều biến thể.
- **Fixture factory** có thể tạo dữ liệu hoặc ghi vào hệ thống tùy hợp đồng của chính factory. Cần đặt tên và tài liệu rõ nó trả object hay tạo side effect.
- **Test data builder** hỗ trợ tùy biến từng thuộc tính từ một điểm khởi đầu dễ hiểu; đặc biệt hữu ích khi test nhiều biến thể của request/event/entity.
- **Scenario factory** có thể kết hợp nhiều builder thành một bộ precondition nhất quán. Nên dùng khi các quan hệ nghiệp vụ lặp lại nhiều nơi, thay vì tạo một “god builder” tự làm tất cả.

Không cần ép mọi object phải có builder: với một record chỉ có hai trường và ý nghĩa rất rõ, constructor hoặc factory method đơn giản thường dễ đọc hơn.

## 3. Hợp đồng nghiệp vụ minh họa: giữ hàng

Ta dùng cùng một câu chuyện trong toàn bài. **Inventory Service** tiếp nhận yêu cầu giữ hàng:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-IT-123",
  "sku": "SKU-IT-123",
  "quantity": 2
}
~~~

Giả định quy tắc:

1. **Stock** có **sku** duy nhất và **available** không âm.
2. **Quantity** phải là số nguyên dương; yêu cầu bằng đúng tồn kho vẫn hợp lệ.
3. SKU không tồn tại trả **404 SKU_NOT_FOUND** và không ghi reservation.
4. Số lượng vượt tồn kho trả **409 OUT_OF_STOCK**, không trừ kho hay ghi reservation.
5. Tạo lần đầu trả **201**, ghi đúng một reservation trạng thái **RESERVED**, trừ kho tương ứng.
6. Gửi lại cùng **orderId** và cùng payload trả kết quả theo quy tắc idempotency; trong ví dụ là **200** với **reservationId** cũ, không trừ kho lần hai.
7. Cùng **orderId** nhưng payload thay đổi trả **409 IDEMPOTENCY_CONFLICT** và không tạo hiệu ứng mới.

Các mã phản hồi này là **hợp đồng giả định của ví dụ**, không phải quy tắc cố định của mọi API. Khi áp dụng trong dự án, cần sửa builder, fixture và assertion theo hợp đồng thật.

Đường đi của integration test:

~~~mermaid
flowchart LR
    B[Request Builder] --> T[Test JUnit]
    S[Stock Builder] --> F[Fixture Store]
    F --> DB[(PostgreSQL thật)]
    T --> M[MockMvc]
    M --> C[Controller]
    C --> A[Application Service]
    A --> R[Repository]
    R --> DB
    T --> Q[Assertion DB/HTTP]
    DB --> Q
~~~

Đối tượng builder dựng **không phải database giả**: stock fixture phải được ghi vào PostgreSQL thật; POST phải đi qua stack Spring được chọn; assertion đọc trạng thái sau hành động. Nếu dùng Kafka hoặc một service khác, bài test chỉ được kết luận về những phụ thuộc thật đang được chạy trong phạm vi test.

## 4. Các đặc tính nên có của một test data builder

### 4.1. Mặc định hợp lệ và có ý nghĩa

Khi gọi **build()** mà không tùy chỉnh, đối tượng nên là một ví dụ **hợp lệ theo nghiệp vụ phổ biến**: quantity dương, SKU có định dạng hợp lệ, orderId được cấp riêng cho scenario. Không đặt quantity bằng 0 chỉ vì đó là mặc định của Java **int**, vì mọi test không liên quan đến validation sẽ vô tình phải sửa nó.

Đừng lạm dụng mặc định: nếu **role=ADMIN** hay **paymentStatus=PAID** làm thay đổi quyền hoặc dòng xử lý, test nên diễn đạt quyết định đó tường minh. Mặc định nên đại diện một đường đi bình thường, không che các quyền hoặc trạng thái nghiệp vụ quan trọng.

### 4.2. Thay đổi trường nào, nhìn thấy trường đó

Các phương thức nên diễn đạt trực tiếp dữ liệu nghiệp vụ:

~~~java
ReservationRequestBuilder.forCase(testId)
    .withQuantity(4)
    .build();
~~~

Khi test giá trị biên, **withQuantity(4)** minh bạch hơn phương thức mơ hồ **makeInvalid()**. Các phương thức ngữ nghĩa như **forSoldOutSku()** vẫn có ích nếu điều kiện nghiệp vụ thực sự ổn định và được đặt tên rõ; nhưng cần tránh giấu các số lượng/cấu hình khiến người đọc không biết chính xác test đang chứng minh biên nào.

### 4.3. Builder tái sử dụng nhưng kết quả không dùng chung trạng thái

Không lưu một builder mutable vào trường **static** để nhiều test cùng sửa. Mỗi test nên tạo một builder mới, và mỗi lần **build()** tạo một object riêng. Một đối tượng request bất biến như Java **record** giúp ngăn việc test hoặc helper khác thay đổi dữ liệu sau khi đã ghi assertion.

### 4.4. Có thể chủ động tạo dữ liệu không hợp lệ

Đối với test validation ở API, có thể cần **withQuantity(0)** hoặc **withQuantity(null)** để chứng minh controller/server từ chối. Nếu builder tự ném **IllegalArgumentException** ở thời điểm **build()**, request không bao giờ tới ứng dụng và test không còn chứng minh validation tích hợp.

Phân biệt rõ:

- **Builder cho request/transport DTO** có thể tạo input không hợp lệ để gửi tới API.
- **Builder cho domain object** chỉ nên tạo trạng thái mà domain cho phép, nếu constructor/factory của domain giữ invariant.
- **Fixture cho database** nên tôn trọng constraint; muốn kiểm tra DB từ chối vi phạm constraint thì viết bài test riêng, không bỏ qua invariant một cách âm thầm.

### 4.5. Kiểm soát định danh, thời gian và tính ngẫu nhiên

Một test integration phải có dữ liệu **không va chạm** khi chạy song song nhưng cũng cần dễ truy vết. Nên tạo **testId** một lần ở đầu mỗi test, sau đó suy ra **orderId**, **sku**, correlation ID hoặc namespace từ cùng định danh đó.

Với nghiệp vụ phụ thuộc thời gian, ưu tiên **Clock** có thể kiểm soát; ví dụ cố định thời gian hết hạn rồi kiểm tra trước/đúng/sau biên. Không gọi **Instant.now()** rải rác trong builder vì thời điểm chạy CI có thể thay đổi kết quả. Với UUID được tạo để tránh va chạm, hãy log định danh khi test thất bại để tái hiện trạng thái.

## 5. Viết builder cho yêu cầu nghiệp vụ

Ví dụ dùng Java 17 trở lên, kiểu **record** là transport DTO. Trong dự án thật, các lớp đặt trong package test fixtures và dùng cùng kiểu DTO/JSON contract mà ứng dụng hỗ trợ. Đoạn dưới minh họa độc lập phần dựng dữ liệu:

~~~java
record ReservationRequest(
        String orderId,
        String sku,
        Integer quantity
) {}

final class ReservationRequestBuilder {
    private String orderId;
    private String sku;
    private Integer quantity = 2; // đường đi bình thường, hợp lệ

    private ReservationRequestBuilder(String testId) {
        this.orderId = "ORD-IT-" + testId;
        this.sku = "SKU-IT-" + testId;
    }

    static ReservationRequestBuilder forCase(String testId) {
        return new ReservationRequestBuilder(testId);
    }

    ReservationRequestBuilder withOrderId(String value) {
        this.orderId = value;
        return this;
    }

    ReservationRequestBuilder withSku(String value) {
        this.sku = value;
        return this;
    }

    ReservationRequestBuilder withQuantity(Integer value) {
        this.quantity = value;
        return this;
    }

    ReservationRequest build() {
        // Tạo record mới; builder không tự ghi DB hoặc gọi API.
        return new ReservationRequest(orderId, sku, quantity);
    }
}
~~~

**Vì sao dùng Integer thay cho int?** Trong request DTO, **null** có thể đại diện trường được gửi bằng JSON **null**, còn **0** là một giá trị có nghĩa khác. Nếu cần phân biệt **trường vắng mặt** với **trường có giá trị null**, cần kiểm tra trực tiếp JSON đầu vào hoặc dùng kiểu/logic binding cho phép phân biệt; chỉ sử dụng **Integer** chưa đủ vì nhiều mapper cho cả hai trường hợp thành **null**.

Builder mutable ở ví dụ này chỉ được giữ **trong test hiện tại**. Mỗi lần gọi **build()** tạo record mới; không dùng **static final ReservationRequestBuilder** làm fixture chung. Nếu phải chia sẻ builder qua nhiều thread, có thể thiết kế builder theo phong cách bất biến, mỗi **with...()** trả một bản sao. Đổi lại chi phí code cao hơn; chỉ làm khi thực sự cần.

### Gắn ý nghĩa nghiệp vụ ở nơi sử dụng

~~~java
String testId = "case-" + UUID.randomUUID();

// Trường hợp hợp lệ thông thường.
var normal = ReservationRequestBuilder.forCase(testId).build();

// Giá trị biên: số lượng đúng 3.
var exactStock = ReservationRequestBuilder.forCase(testId)
    .withQuantity(3)
    .build();

// Giá trị không hợp lệ: API phải từ chối.
var zeroQuantity = ReservationRequestBuilder.forCase(testId)
    .withQuantity(0)
    .build();

// Giữ cùng orderId, nhưng đổi payload để kiểm tra conflict.
var changedRetry = ReservationRequestBuilder.forCase(testId)
    .withQuantity(1)
    .build();
~~~

Các biến thể dùng **cùng testId** chỉ nên nằm trong một scenario có chủ ý so sánh/retry. **Không** dùng cùng ID ở những test độc lập đang chạy song song. Khi hai biến thể khác nhau cần được lưu như hai đơn tách biệt, hãy tạo hai **testId** khác nhau.

## 6. Builder cho dữ liệu đã tồn tại và lớp fixture store

Yêu cầu ở API là một loại dữ liệu; trạng thái tồn kho đang có trong database là loại dữ liệu khác. Tách hai builder để test thể hiện rõ **đầu vào** và **tiền điều kiện**.

~~~java
record StockRow(String sku, int available) {}

final class StockRowBuilder {
    private final String sku;
    private int available = 3;

    private StockRowBuilder(String sku) {
        this.sku = sku;
    }

    static StockRowBuilder forSku(String sku) {
        return new StockRowBuilder(sku);
    }

    StockRowBuilder withAvailable(int value) {
        this.available = value;
        return this;
    }

    StockRow build() {
        return new StockRow(sku, available);
    }
}
~~~

Ở đây, mặc định **available=3** có nghĩa chỉ cho ví dụ giữ hàng. Nếu ứng dụng có nhiều kho hoặc nhiều trạng thái hàng hóa, hãy mở rộng builder để các field nghiệp vụ liên quan được thể hiện rõ, chẳng hạn warehouse, reserved, available hoặc stock version.

Giữ thao tác database tại **fixture store**:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;

final class InventoryFixtureStore {
    private final JdbcTemplate jdbc;

    InventoryFixtureStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertStock(StockRow row) {
        jdbc.update(
            "insert into stock(sku, available) values (?, ?)",
            row.sku(), row.available()
        );
    }

    int available(String sku) {
        return jdbc.queryForObject(
            "select available from stock where sku = ?",
            Integer.class,
            sku
        );
    }

    int countReservations(String orderId) {
        return jdbc.queryForObject(
            "select count(*) from reservations where order_id = ?",
            Integer.class,
            orderId
        );
    }

    void cleanup(String orderId, String sku) {
        jdbc.update(
            "delete from reservations where order_id = ?", orderId
        );
        jdbc.update("delete from stock where sku = ?", sku);
    }
}
~~~

**Fixture store** chỉ thực hiện thao tác đọc/ghi rõ ràng và không tự “chữa” dữ liệu để assertion đạt. Nó có thể dùng SQL trực tiếp vì mục tiêu của fixture là dựng trạng thái, nhưng **hành động cần kiểm thử** vẫn phải đi qua controller/service/repository thật; không gọi thẳng SQL để giả lập hành vi nghiệp vụ rồi kết luận đường API đã chạy đúng.

Schema rút gọn của ví dụ:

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

Trong ứng dụng thật, schema phải được **migration** tạo và quản lý; không tạo bảng lại trong từng test. Nếu có foreign key, trigger, outbox hoặc audit table khác, fixture/cleanup phải xét đầy đủ các quan hệ đó. Không lấy schema ví dụ làm chuẩn nếu dự án dùng mô hình dữ liệu khác.

### Dựng Given đọc như ngôn ngữ nghiệp vụ

~~~java
var request = ReservationRequestBuilder.forCase(testId)
    .withQuantity(3)
    .build();

var stock = StockRowBuilder.forSku(request.sku())
    .withAvailable(3)
    .build();

fixtureStore.insertStock(stock);

// When: gửi request thật qua API.
// Then: kiểm tra HTTP response, available=0 và đúng một reservation.
~~~

Trong trường hợp trên, builder không cần phương thức bí ẩn như **withExactStock()** để tự sửa cả request và DB. Test thể hiện quan hệ **quantity bằng available** một cách trực quan ở hai dòng riêng.

## 7. Integration test hoàn chỉnh với Spring, JUnit và Testcontainers

Giả định ứng dụng Spring Boot đã có endpoint **POST /v1/reservations**, các entity, repository, migration/schema nêu trên và trả status theo hợp đồng ở mục 3. Ví dụ dùng **JUnit Jupiter**, **Spring TestContext**, **MockMvc**, **JdbcTemplate**, **Jackson** và **Testcontainers PostgreSQL**; các builder và fixture store của mục 5–6 được đặt cùng package test. Đây là **mẫu cho một ứng dụng có sẵn**, không phải dự án tự chạy độc lập khi thiếu application code/dependencies.

~~~java
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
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
import org.springframework.test.web.servlet.ResultActions;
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
class ReservationBuilderIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired JdbcTemplate jdbc;

    // Mỗi test có định danh riêng; các thành phần trong cùng scenario
    // dùng chung testId một cách có chủ đích.
    private final String testId =
            UUID.randomUUID().toString().replace("-", "");
    private final ReservationRequest baseline =
            ReservationRequestBuilder.forCase(testId).build();

    private InventoryFixtureStore fixtures;

    @BeforeEach
    void setup() {
        fixtures = new InventoryFixtureStore(jdbc);
        fixtures.insertStock(
            StockRowBuilder.forSku(baseline.sku())
                .withAvailable(3)
                .build()
        );
    }

    @AfterEach
    void cleanup() {
        fixtures.cleanup(baseline.orderId(), baseline.sku());
    }

    private ResultActions send(ReservationRequest request) throws Exception {
        return mvc.perform(
            post("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .content(mapper.writeValueAsString(request))
        );
    }

    @Test
    void exactAvailableStockCanBeReserved() throws Exception {
        var request = ReservationRequestBuilder.forCase(testId)
                .withQuantity(3)
                .build();

        send(request)
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("RESERVED"))
            .andExpect(jsonPath("$.reservationId").isNotEmpty());

        assertEquals(0, fixtures.available(request.sku()));
        assertEquals(1, fixtures.countReservations(request.orderId()));
    }

    @Test
    void overStockBoundaryHasNoSideEffects() throws Exception {
        var request = ReservationRequestBuilder.forCase(testId)
                .withQuantity(4)
                .build();

        send(request)
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));

        assertEquals(3, fixtures.available(request.sku()));
        assertEquals(0, fixtures.countReservations(request.orderId()));
    }

    @Test
    void unknownSkuDoesNotCreateReservation() throws Exception {
        var request = ReservationRequestBuilder.forCase(testId)
                .withSku("MISSING-" + testId)
                .build();

        send(request)
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.code").value("SKU_NOT_FOUND"));

        assertEquals(3, fixtures.available(baseline.sku()));
        assertEquals(0, fixtures.countReservations(request.orderId()));
    }

    @Test
    void identicalRetryKeepsSameReservationAndStock() throws Exception {
        var request = ReservationRequestBuilder.forCase(testId)
                .withQuantity(2)
                .build();

        MvcResult first = send(request)
                .andExpect(status().isCreated())
                .andReturn();

        String originalId = mapper.readTree(
            first.getResponse().getContentAsString()
        ).path("reservationId").asText();
        assertFalse(originalId.isBlank());

        send(request)
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.reservationId").value(originalId));

        assertEquals(1, fixtures.available(request.sku()));
        assertEquals(1, fixtures.countReservations(request.orderId()));
    }
}
~~~

### Vì sao đây là integration test?

- **MockMvc** thực thi luồng qua Spring MVC, service, repository và kết nối PostgreSQL từ Testcontainers. Nó không khởi động một HTTP server nhận request mạng qua port; muốn kiểm tra đường mạng cần test web server thực, ví dụ **RANDOM_PORT**.
- Dữ liệu từ builder được chuyển thành JSON bằng Jackson; request phải qua serialization, binding, validation và xử lý nghiệp vụ thật, thay vì gọi service với mock repository.
- Fixture được insert vào PostgreSQL, không stub repository. Assertion đọc lại chính DB sau khi API trả response.
- Negative test xác nhận **không có hiệu ứng ngoài ý muốn**: stock giữ nguyên và không có reservation, chứ không dừng ở HTTP error.
- Retry test dùng **cùng payload và cùng orderId**, xác nhận reservationId được tái sử dụng, số bản ghi vẫn bằng một và stock chỉ giảm một lần.

Vì mỗi test tạo **testId** riêng, các test chạy song song không đụng mã đơn hoặc mã SKU trong ví dụ. Tuy nhiên, mã riêng chỉ là **một** lớp cô lập: nếu ứng dụng có bảng tổng hợp toàn cục, cache chung, Kafka consumer hoặc dữ liệu liên kết khác, cần cách ly và cleanup tương ứng.

Đừng tự thêm **@Transactional** vào lớp test như một giải pháp cleanup mặc định. Rollback do Spring TestContext quản lý chỉ có ý nghĩa với phạm vi transaction cụ thể; request chạy qua server riêng hoặc consumer Kafka xử lý trong transaction khác sẽ không được rollback theo test. Ngay cả với MockMvc đồng bộ, cần hiểu rõ đường gọi và nơi commit để không che lỗi transaction.

## 8. Builder làm nổi bật các tình huống khó

### 8.1. Dữ liệu biên: nhìn thấy cả hai vế điều kiện

Với business rule **available >= quantity**, test nên bộc lộ con số quyết định:

| Scenario | Request builder | Stock builder | Kỳ vọng |
|---|---|---|---|
| Đơn vị cuối cùng vẫn được giữ | withQuantity(1) | withAvailable(1) | Thành công, available còn 0 |
| Bằng tồn kho | withQuantity(3) | withAvailable(3) | Thành công, available còn 0 |
| Thiếu đúng một đơn vị | withQuantity(4) | withAvailable(3) | OUT_OF_STOCK, không đổi DB |
| Số lượng bằng 0 | withQuantity(0) | withAvailable(3) | INVALID_QUANTITY, không đổi DB |
| Số lượng âm | withQuantity(-1) | withAvailable(3) | INVALID_QUANTITY, không đổi DB |

**Mỗi dòng là một scenario độc lập**, cần fixture ban đầu mới. Không chạy tuần tự tất cả dòng trên cùng một stock row đã bị thay đổi. Với parameterized test, cần tạo state riêng trong **@BeforeEach** hoặc reset theo từng test invocation.

### 8.2. Retry: thay một trường mà vẫn giữ business key

~~~java
var original = ReservationRequestBuilder.forCase(testId)
    .withQuantity(2)
    .build();

var changedPayload = ReservationRequestBuilder.forCase(testId)
    .withQuantity(1)
    .build();

// Cả hai dùng cùng orderId; changedPayload là một yêu cầu
// khác nội dung để kiểm tra IDEMPOTENCY_CONFLICT.
~~~

Không dùng hai UUID độc lập khi test “cùng business key nhưng payload khác” vì như vậy bài test đang tạo **hai đơn hợp lệ**, không thực sự đi qua nhánh idempotency conflict.

### 8.3. Không có dữ liệu: trạng thái vắng mặt là Given

Builder cho request không thể tự chứng minh SKU không tồn tại. Cần đặt **Given** bằng fixture, ví dụ chỉ tạo stock cho **SKU-IT-123**, sau đó gửi request với **MISSING-123** và kiểm tra số reservation vẫn bằng 0. Nếu database dùng chung và MISSING-123 có thể tồn tại từ lần chạy cũ, hãy cấp ID riêng hoặc xóa chính xác dữ liệu liên quan khi chuẩn bị test.

Tương tự, **truy vấn trả danh sách rỗng** không giống **request chứa trường rỗng**. Builder hỗ trợ tạo request input, còn fixture phải tạo ra trạng thái dữ liệu ban đầu thích hợp để test đúng từng trường hợp.

### 8.4. Concurrent request: builder tạo hai lệnh, không giả lập race

Nếu stock chỉ còn **1**, hai đơn khác nhau cùng yêu cầu giữ **1** sản phẩm, builder giúp tạo hai request với **orderId khác nhau** và **sku giống nhau**:

~~~java
var a = ReservationRequestBuilder.forCase("A-" + testId)
    .withSku(sharedSku)
    .withQuantity(1)
    .build();

var b = ReservationRequestBuilder.forCase("B-" + testId)
    .withSku(sharedSku)
    .withQuantity(1)
    .build();
~~~

Nhưng điều kiện đua phải do **harness** tạo: khởi động web server thật hoặc dùng đường thực thi phù hợp, gửi request gần đồng thời bằng nhiều client/thread và đồng bộ thời điểm bắt đầu. Sau khi hai request kết thúc, kiểm tra **đúng một reservation**, stock bằng 0 và trạng thái/response theo hợp đồng. Builder một mình không chứng minh tính nguyên tử, tránh oversell hay transaction isolation.

## 9. Mở rộng sang message builder và phụ thuộc ngoài

Với luồng Order → Kafka → Inventory, test data builder có thể biểu đạt **event đúng nghiệp vụ** và kiểm soát event ID để kiểm tra replay:

~~~java
import java.time.Instant;

record ReservationRequestedEvent(
    String eventId,
    String orderId,
    String sku,
    int quantity,
    Instant occurredAt,
    int schemaVersion
) {}

final class ReservationRequestedEventBuilder {
    private final String testId;
    private String eventId;
    private String orderId;
    private String sku;
    private int quantity = 2;
    private Instant occurredAt = Instant.parse("2026-01-01T00:00:00Z");
    private int schemaVersion = 1;

    private ReservationRequestedEventBuilder(String testId) {
        this.testId = testId;
        eventId = "EVT-IT-" + testId;
        orderId = "ORD-IT-" + testId;
        sku = "SKU-IT-" + testId;
    }

    static ReservationRequestedEventBuilder forCase(String testId) {
        return new ReservationRequestedEventBuilder(testId);
    }

    ReservationRequestedEventBuilder withEventId(String value) {
        eventId = value;
        return this;
    }

    ReservationRequestedEventBuilder withQuantity(int value) {
        quantity = value;
        return this;
    }

    ReservationRequestedEventBuilder occurredAt(Instant value) {
        occurredAt = value;
        return this;
    }

    ReservationRequestedEvent build() {
        return new ReservationRequestedEvent(
            eventId, orderId, sku, quantity, occurredAt, schemaVersion
        );
    }
}
~~~

Từ một event bất biến:

~~~java
var message = ReservationRequestedEventBuilder.forCase(testId)
    .withQuantity(2)
    .build();

// Publish cùng message hai lần qua Kafka thật khi test redelivery.
// Sau khi consumer xử lý cả hai, kỳ vọng chỉ một hiệu ứng nghiệp vụ.
~~~

**Builder chỉ tạo event**; publisher gửi event lên broker thật, consumer chạy thật và assertion đọc state sau khi xử lý. Nếu test đòi hỏi tương tác giữa **hai hệ thống**, cần chạy hai hệ thống thật trong phạm vi test. Một producer stub hoặc consumer giả chỉ cho bằng chứng ở ranh giới đã mô phỏng.

### Chú ý về thời gian và schema

- **occurredAt** cố định giúp test lặp lại; trong production, event thực có thể dùng clock của ứng dụng. Cần kiểm tra kỳ vọng timestamp/timeout riêng nếu clock là một phần của business rule.
- **schemaVersion**, event key, header và kiểu serialization là phần của hợp đồng. Builder payload không thay thế kiểm chứng serializer hoặc Schema Registry.
- Với test gửi lại event, **giữ nguyên eventId** theo quy tắc dedup; chỉ đổi eventId khi muốn mô phỏng hai event nghiệp vụ độc lập.
- Với xử lý bất đồng bộ, dùng polling có timeout (chẳng hạn Awaitility) trên state đích. Nếu muốn chứng minh **không xử lý trùng**, phải có bằng chứng cả hai bản tin đã được nhận/xử lý hoặc bỏ qua trước khi kết luận.

## 10. Dữ liệu và transaction: giới hạn của builder trong integration test

### Không biến builder thành lối đi tắt tránh ứng dụng

Một test có thể dùng SQL để dựng stock ban đầu, nhưng **When** phải dùng đường ứng dụng được kiểm tra. Nếu thử tính đúng của chức năng giữ hàng mà chỉ gọi **insertReservation** rồi so DB, ta mới kiểm tra fixture helper, chưa kiểm tra controller, business service hay transaction của yêu cầu giữ hàng.

Builder cũng không nên tự tạo event từ response giả rồi khẳng định service đã phát Kafka thành công. Khi cần chứng minh publisher thực, phải quan sát record tại broker hoặc kiểm tra tương tác với broker trong phạm vi test đã chọn.

### Transaction và cleanup cần theo phạm vi thật

| Tài nguyên | Cách tạo dữ liệu thử | Cách cô lập/cleanup phù hợp |
|---|---|---|
| PostgreSQL của một service | Fixture store insert seed data | Test ID + cleanup theo thứ tự foreign key, hoặc DB/schema riêng |
| Transaction chạy trong server khác | Seed qua API/fixture riêng | Cleanup qua DB/API hoặc reset container; không phụ thuộc rollback transaction của JUnit |
| Kafka topic | Event builder + producer test | Topic/namespace, consumer group hoặc event key theo run; đợi consumer xử lý và dọn state |
| Service bên ngoài có sandbox | Request builder + client thật | Tenant/test account riêng, cơ chế reset phù hợp và tránh trùng định danh |
| Cache hoặc search index | Builder tạo khóa/index document | Prefix/namespace theo run; xác minh eventual consistency trước assertion |

Nếu có nhiều bảng liên quan, một **Fixture Scenario** có thể mô tả thứ tự seed và cleanup rõ ràng, nhưng nên tiếp tục tách các thao tác write ra khỏi builder dữ liệu. Xóa đúng dữ liệu do test tạo, không **TRUNCATE** bảng dùng chung trong CI trừ khi môi trường hoàn toàn được cấp riêng cho test đó.

### Test fixture phải ổn định qua nhiều lần chạy

Hãy kiểm tra tình huống sau:

1. Chạy riêng test: thành công.
2. Chạy lại cùng test: thành công, không cần dữ liệu cũ.
3. Đổi thứ tự test: thành công.
4. Chạy nhiều test song song: không tranh SKU/orderId, consumer group hoặc table row ngoài chủ đích.
5. Khi test thất bại giữa chừng: cleanup hoặc reset vẫn đưa môi trường về trạng thái có thể chạy lại.

UUID riêng giúp tránh đụng business key, **không** đủ để ngăn va chạm trong tài nguyên chung nếu code dùng cùng **warehouseId**, account, topic hoặc số tồn kho toàn cục. Cần phân tích đầy đủ mọi khóa dữ liệu mà scenario sửa.

## 11. Những lỗi thiết kế builder thường gặp

| Anti-pattern | Vấn đề | Cách khắc phục |
|---|---|---|
| **Builder chứa 40 phương thức không liên quan** | Chồng ghép request, domain, DB và event; khó hiểu tình huống | Tách builder theo loại dữ liệu và bounded context |
| **Mặc định luôn sai hoặc vô nghĩa** | Test nào cũng phải sửa nhiều field mới chạy | Chọn một trạng thái nghiệp vụ hợp lệ phổ biến |
| **Dùng số/tên ngẫu nhiên cho mọi field** | Khó tái hiện lỗi; quan hệ FK hoặc business key không ổn định | Chỉ random định danh cần duy nhất, log ID, cố định giá trị quyết định behavior |
| **Dùng một object mutable static chung** | Test chạy song song làm thay đổi dữ liệu của nhau | Tạo builder mới mỗi test, build ra object bất biến |
| **Builder tự ghi DB hoặc gọi API** | Given/When bị trộn; tạo side effect ẩn | Builder trả dữ liệu, fixture store ghi state, action kích hoạt luồng cần test |
| **Tên helper che các ranh giới** | **makeEverythingValid()** có thể xóa đi lỗi nghiệp vụ đang thử | Dùng tên cụ thể như **withAvailable(3)**, **withQuantity(4)** |
| **Validation quá sớm trong request builder** | Test không gửi được input biên hoặc lỗi tới API | Cho phép xây DTO invalid có chủ đích; giữ invariant ở domain builder |
| **Cùng một testId cho các test độc lập** | Xung đột unique key và cleanup xóa dữ liệu của nhau | Cấp case/run ID riêng, định nghĩa rõ chỗ cần dùng chung key |
| **Assertion nằm trong builder** | Test khó biết điều kiện thực sự được chứng minh | Assertion ở test hoặc helper có tên rõ và chỉ đọc trạng thái |
| **Copy nguyên entity production làm DTO test** | Test bị buộc theo schema persistence và khó nâng cấp contract | Builder riêng cho API DTO/event, builder riêng cho fixture row khi cần |

### Khi nào nên tạo factory nghiệp vụ cấp cao?

Nếu nhiều test lặp lại cùng bộ data **request quantity=2 + stock available=3**, có thể tạo factory **aReservableScenario(testId)** trả một record:

~~~java
record ReservationScenario(
    ReservationRequest request,
    StockRow initialStock
) {}

static ReservationScenario aReservableScenario(String testId) {
    var request = ReservationRequestBuilder.forCase(testId).build();
    var stock = StockRowBuilder.forSku(request.sku())
        .withAvailable(3)
        .build();
    return new ReservationScenario(request, stock);
}
~~~

Đây là **factory thuần dữ liệu**; nó chưa ghi DB. Test có thể dùng **fixtures.insertStock(scenario.initialStock())**. Không mở rộng factory thành một lớp vừa chạy HTTP, vừa điều khiển Kafka, vừa đọc assertion, vì khi đó test chỉ còn một câu gọi “doEverything” và không còn bộc lộ quy tắc cần xác minh.

## 12. Quy trình đưa test data builder vào một bộ integration test

1. **Tìm lặp lại có ý nghĩa:** xem các request/entity/event xuất hiện nhiều lần và các field nào quyết định hành vi. Không xây builder theo tất cả field production chỉ vì chúng tồn tại.
2. **Chọn loại dữ liệu rõ ràng:** request DTO, event hay DB fixture row; không trộn nhiều ranh giới trong cùng object.
3. **Đặt default hợp lệ:** build không tùy chỉnh phải tạo dữ liệu đại diện đường đi chính, giữ các phụ thuộc quan trọng ở trạng thái dễ hiểu.
4. **Thêm phương thức với tên nghiệp vụ:** ưu tiên **withQuantity**, **withOrderId**, **withAvailable**; các method cấp cao nên nêu được điều kiện chính xác.
5. **Tách thao tác có side effect:** fixture store insert/cleanup, HTTP client, event publisher và assertion rõ từng bước.
6. **Kiểm tra các nhánh biên:** thiếu dữ liệu, quantity 0/âm, bằng tồn kho, vượt tồn kho, request/event trùng.
7. **Kiểm tra khả năng chạy lại:** unique ID, transaction/cleanup, không dùng builder mutable chung và có quan sát state tại các phụ thuộc thật.

### Bài tập tự thực hành

Một dịch vụ **Wallet** nhận lệnh chuyển tiền gồm **transferId**, **fromAccount**, **toAccount**, **amount**. Số tiền hợp lệ từ 1 đến 10.000.000 đơn vị nhỏ nhất; mỗi lệnh hợp lệ phải ghi debit/credit vào ledger. Gửi lại cùng transferId và payload không được chuyển tiền lần hai.

Hãy thiết kế:

- **TransferRequestBuilder** có mặc định hợp lệ, phương thức thay đổi số tiền, tài khoản, transferId. Nêu rõ cách tạo request **amount=0** mà vẫn gửi được tới API để test validation.
- **AccountBalanceBuilder** tạo **dữ liệu** số dư ban đầu; **WalletFixtureStore** ghi và cleanup account/ledger bằng database thật.
- Ba test với nội dung **amount=1**, **amount=10.000.001** và **retry cùng transferId**. Mỗi test phải assert HTTP response và trạng thái **hai tài khoản + số ledger entries**.
- Một scenario hai transferId khác nhau tranh số dư cuối; nêu cách tạo concurrency thật, xác nhận số dư không âm và không xảy ra ghi ledger một phía.

**Gợi ý tự kiểm:** Trên bài test retry, builder phải giữ nguyên transferId khi gửi lại và cả hai lần chạy phải được đối chiếu với cùng trạng thái thực. Trên bài test vượt giới hạn, không được dừng ở HTTP 400 mà phải kiểm tra không có khoản tiền hoặc ledger nào bị thay đổi.

## 13. Checklist đánh giá một builder trong code review

- [ ] Tên builder và trường dữ liệu gắn với **ngôn ngữ nghiệp vụ**.
- [ ] Giá trị mặc định là **trường hợp hợp lệ**, dễ hiểu và không giấu quyền/trạng thái quan trọng.
- [ ] Trong test, các giá trị quyết định scenario hiển thị rõ gần bước **Given**.
- [ ] Builder trả một đối tượng mới, không sửa static/shared fixture hoặc tạo side effect ngầm.
- [ ] Input request bất hợp lệ có thể tạo có chủ đích để test API validation; domain invariant không bị phá tùy tiện.
- [ ] Request/event, persistent entity/row, fixture setup và action được phân trách nhiệm riêng.
- [ ] Mã nghiệp vụ và event ID nhất quán trong một scenario, riêng biệt giữa những test độc lập.
- [ ] Có cách tạo state trống, dữ liệu trùng và giá trị biên với fixture độc lập.
- [ ] Assertions kiểm tra phản hồi và trạng thái thật của database/broker trong phạm vi đã chọn.
- [ ] Đã thiết kế cleanup, transaction và nguồn dữ liệu để chạy lặp lại/song song trong CI.
- [ ] Test concurrency hoặc async thật sự kích hoạt race/consumer; không tự kết luận từ đối tượng builder.

**Ghi nhớ:** Builder tốt làm cho test đọc như một ví dụ nghiệp vụ: **“có 3 hàng, yêu cầu giữ 3 hàng, thì thành công và kho về 0”**. Test data builder tạo **dữ liệu dễ hiểu**, fixture chuẩn bị **trạng thái thật**, hành động chạy qua **đường tích hợp thật**, còn assertion chứng minh **bất biến nghiệp vụ**. Giữ bốn trách nhiệm này rõ ràng sẽ giúp bộ test ổn định, dễ mở rộng và dễ điều tra khi CI thất bại.
