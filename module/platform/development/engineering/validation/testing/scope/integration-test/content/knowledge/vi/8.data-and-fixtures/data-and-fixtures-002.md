# Tạo fixture thể hiện trạng thái nghiệp vụ cần tích hợp

> **Chương:** Dữ liệu và fixture  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi học:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu đầu vào**, **fixture**, **trạng thái nghiệp vụ** và **kết quả hậu kiểm** trong một integration test.
2. Chuyển yêu cầu nghiệp vụ thành các fixture có ý nghĩa như *đủ hàng*, *hết hàng*, *đơn đã xử lý*, *không có dữ liệu* hoặc *message đã được xử lý*.
3. Tách lớp tạo dữ liệu, lớp ghi dữ liệu ban đầu và hành động kiểm thử để test thể hiện rõ **Given–When–Then**.
4. Thiết lập fixture qua Spring TestContext/JdbcTemplate với PostgreSQL thật từ Testcontainers và kiểm tra trạng thái sau khi gọi API.
5. Quản lý fixture khi có transaction, Kafka, retry, nhiều hệ thống và test chạy song song trong CI.

## 1. Fixture là trạng thái ban đầu có chủ đích, không chỉ vài dòng seed

Một integration test cần mô tả **thế giới mà hành động được kiểm thử diễn ra**. Thế giới đó có dữ liệu, cấu hình, các phụ thuộc đã sẵn sàng và có thể có sự kiện đang chờ xử lý. **Test fixture** là phần thiết lập có kiểm soát để tạo những điều kiện ấy, cùng quy tắc dọn hoặc cô lập chúng.

Ví dụ, yêu cầu nghiệp vụ: *Khi kho chỉ còn ba sản phẩm, yêu cầu giữ đúng ba sản phẩm phải thành công; yêu cầu giữ bốn sản phẩm phải bị từ chối mà không làm thay đổi tồn kho.* Một fixture phù hợp cần bảo đảm:

- Đúng **SKU** đang được hỏi tồn tại trong database thật.
- Trước hành động, **available = 3** và không có reservation của mã đơn đang dùng.
- Các bảng liên quan có dữ liệu hợp lệ, không có sự kiện từ test trước có thể thay đổi stock.
- Mỗi case bắt đầu từ cùng một trạng thái xác định, không thừa hưởng kết quả của case trước.

Đây là **ngữ nghĩa nghiệp vụ của trạng thái**, chứ không chỉ là lệnh SQL:

~~~sql
INSERT INTO stock(sku, available) VALUES ('SKU-42', 3);
~~~

Dòng SQL là một thao tác seed. Nó chưa nói liệu test dùng SKU-42 có **đơn đã xử lý**, **reservation**, **giao dịch outbox**, **event tồn đọng** hoặc **khóa của một test khác** hay không. Một fixture có chất lượng làm rõ những tiền điều kiện mà test thực sự dựa vào.

> **Nguyên tắc:** Test phải chứng minh **trạng thái trước** và **trạng thái sau** một hành động có ý nghĩa. Fixture được dựng để tạo trạng thái trước; hệ thống được kiểm thử phải tự tạo trạng thái sau.

## 2. Phân biệt bốn khái niệm dễ lẫn

| Khái niệm | Vai trò | Ví dụ | Lỗi thiết kế hay gặp |
|---|---|---|---|
| **Input/test data** | Nội dung đưa vào hệ thống khi thực thi | JSON có orderId, sku, quantity | Đưa cùng ID vào nhiều test độc lập, tạo xung đột |
| **Fixture / Given state** | Trạng thái thật phải tồn tại trước hành động | Stock available = 3; chưa có reservation | Chỉ dựng request mà quên seed DB hoặc consumer |
| **Action / When** | Điểm kích hoạt của chức năng đang cần kiểm tra | POST qua MockMvc/HTTP, publish message vào Kafka | Chèn trực tiếp kết quả vào DB rồi tưởng đã kiểm tra service |
| **Assertion / Then** | Bằng chứng hệ thống đáp ứng quy tắc | HTTP 201; available = 0; đúng 1 reservation | Chỉ assert status mà không đọc database hoặc state đích |

**Test data builder** thường tạo những object đầu vào có mặc định hợp lệ và các trường dễ thay đổi. **Fixture setup** đưa dữ liệu đó vào trạng thái thật của hệ thống: database, cache, broker, tài khoản sandbox hoặc dữ liệu của một service phụ thuộc. **Test harness** tổ chức vòng đời môi trường và thực thi test. Các trách nhiệm này liên quan nhưng không nên giấu trong một phương thức kiểu **prepareEverythingAndCallApi()**.

~~~mermaid
flowchart LR
    B[Builder: dữ liệu nghiệp vụ] --> F[Fixture setup: Given]
    F --> D[(PostgreSQL thật)]
    T[Test JUnit] --> A[Action: API/Service]
    A --> R[Repository + transaction]
    R --> D
    T --> V[Assertions: Then]
    D --> V
    A --> E[Event publisher]
    E --> K[(Kafka thật nếu thuộc phạm vi test)]
~~~

Trong sơ đồ, Testcontainers có thể khởi động PostgreSQL/Kafka thật. Điều đó **không tự xác nhận fixture đã đúng** hoặc consumer đã xử lý sự kiện. Test vẫn cần chuẩn bị trạng thái và quan sát đúng điểm.

## 3. Thiết kế fixture từ quy tắc nghiệp vụ

### 3.1. Dùng một hợp đồng minh họa xuyên suốt

Giả sử Inventory Service có endpoint **POST /v1/reservations**:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-101",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

Hợp đồng **giả định cho bài học**:

1. SKU có stock và **available >= quantity > 0** thì tạo reservation trạng thái **RESERVED**, trả **201** và giảm available đúng số lượng.
2. SKU không tồn tại trả **404 SKU_NOT_FOUND**, không ghi reservation.
3. Không đủ hàng trả **409 OUT_OF_STOCK**, không ghi reservation và không giảm available.
4. Request trùng **orderId**, cùng sku và quantity trả kết quả đã tạo (ví dụ **200** với reservationId cũ); không giảm stock lần nữa.
5. Request trùng orderId nhưng payload khác trả **409 IDEMPOTENCY_CONFLICT** và không thay đổi dữ liệu đã có.

Đó là các quyết định cụ thể của hợp đồng ví dụ. Ứng dụng thật có thể dùng status hoặc cách idempotency khác; test phải theo **hợp đồng và bất biến nghiệp vụ của ứng dụng đang kiểm tra**.

### 3.2. Mô tả trạng thái bằng ngôn ngữ nghiệp vụ

Thay vì các helper khó hiểu như **insert20Rows()**, hãy xây các trạng thái:

| Fixture có ý nghĩa | Tiền điều kiện cần thật sự đúng | Scenario có thể kiểm tra |
|---|---|---|
| **Kho còn đúng N hàng** | SKU tồn tại, available = N, không có reservation của order mới | Giữ đúng N thành công, N+1 thất bại |
| **Kho đã hết hàng** | SKU tồn tại, available = 0 | Trả lỗi hết hàng mà không ghi dở |
| **SKU chưa tồn tại** | Không có row stock cho SKU đó | Phân biệt SKU không tồn tại với kho hết hàng |
| **Đơn đã giữ hàng** | Có reservation theo orderId, trạng thái RESERVED, stock đã phản ánh lượng giữ | Retry idempotent; same key/different payload |
| **Đơn không có lịch sử giữ hàng** | Không có reservation của orderId | GET trả danh sách rỗng theo hợp đồng |
| **Event đã xử lý** | Có dedup/inbox marker cho eventId, trạng thái nghiệp vụ đã cập nhật | Consumer nhận lại event không làm side effect lần hai |
| **Consumer chưa xử lý event** | Không có dedup marker; target state ban đầu được bảo toàn | Publish qua Kafka, chờ eventual state |

Lưu ý hai fixture **SKU không tồn tại** và **SKU có tồn kho bằng 0** khác nhau dù cả hai đều không thể giữ thêm hàng. Nhầm lẫn sẽ dẫn tới status/logic không đúng. Tương tự, một reservation có sẵn phải đồng nhất với tồn kho đã trừ; nếu seed reservation nhưng không cập nhật stock, fixture tạo trạng thái mà production không thể sinh ra.

### 3.3. Viết kịch bản Given–When–Then trước khi code

~~~gherkin
Scenario: Giữ toàn bộ lượng hàng đang có
  Given SKU "SKU-IT-1" có available = 3
  And chưa có reservation theo orderId "ORD-IT-1"
  When gửi POST /v1/reservations với quantity = 3
  Then HTTP status là 201
  And có đúng một reservation RESERVED cho orderId đó
  And số lượng available của SKU bằng 0

Scenario: Thử giữ hàng vượt số lượng hiện có
  Given SKU "SKU-IT-2" có available = 3
  And chưa có reservation theo orderId "ORD-IT-2"
  When gửi POST /v1/reservations với quantity = 4
  Then HTTP status là 409 với code OUT_OF_STOCK
  And available vẫn bằng 3
  And không có reservation mới
~~~

Hai scenario phải có **fixture tách biệt**, ví dụ khác SKU/orderId hoặc database/schema được reset giữa các lần chạy. Không dùng cùng hàng stock đã bị giảm bởi scenario đầu để chạy scenario thứ hai.

## 4. Từ Given đến thiết kế các lớp fixture

Một cách tổ chức dễ bảo trì gồm:

- **Value builder/factory**: tạo dữ liệu thể hiện yêu cầu hoặc trạng thái mong muốn, không chạm DB/network.
- **Fixture store/setup**: ghi tiền điều kiện vào dependency thật, được gọi tường minh ở phần Given.
- **Action helper**: gọi API hoặc publish message thật trong phạm vi test.
- **Read/assertion helper**: truy vấn state để kiểm chứng kết quả, không thay đổi state.

Ví dụ hai record để mô tả dữ liệu:

~~~java
record ReservationRequest(
        String orderId,
        String sku,
        int quantity
) {}

record StockFixture(
        String sku,
        int available
) {
    static StockFixture withAvailable(String sku, int available) {
        return new StockFixture(sku, available);
    }
}
~~~

Khi đọc test:

~~~java
String testId = UUID.randomUUID().toString();
String sku = "SKU-IT-" + testId;
String orderId = "ORD-IT-" + testId;

StockFixture givenStock = StockFixture.withAvailable(sku, 3);
ReservationRequest whenRequest =
        new ReservationRequest(orderId, sku, 4);

fixtures.insertStock(givenStock); // Given: thao tác setup
// When: gọi HTTP từ whenRequest qua ứng dụng thật.
// Then: HTTP 409; database vẫn có available=3 và 0 reservation.
~~~

**Tên helper biểu đạt mục đích**, nhưng không được che thông số quyết định case. Ví dụ **stockWithAvailable(3)** dễ kiểm chứng hơn **prepareValidStock()** nếu mục tiêu của test là phân tích giá trị biên 3/4.

### Quy tắc về mức trừu tượng

Không có một số lượng helper cố định cho mọi dự án. Nếu chỉ có ba cột, dùng record cùng một fixture store là đủ. Khi cần dựng account, balance, ledger, event và outbox cho một nghiệp vụ nhiều bước, có thể thêm **scenario fixture** phối hợp nhiều bản ghi. Phương thức scenario nên đặt tên theo nghiệp vụ, mô tả rõ những state được seed, và trả về các ID có thể dùng trong assertion; tránh một “god fixture” tự tạo mọi dữ liệu rồi ngầm chạy cả action.

## 5. Dữ liệu thật với PostgreSQL: schema và fixture store

Để minh họa, giả định ứng dụng Spring Boot sử dụng PostgreSQL và migration đã tạo schema:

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

Việc seed fixture qua **JdbcTemplate** là hợp lý vì muốn thiết lập **Given** nhanh và chính xác. Phần **When** vẫn phải đi qua controller/service/repository thật để có bằng chứng tích hợp.

~~~java
import org.springframework.jdbc.core.JdbcTemplate;

final class InventoryFixtureStore {
    private final JdbcTemplate jdbc;

    InventoryFixtureStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertStock(StockFixture stock) {
        jdbc.update(
            "insert into stock(sku, available) values (?, ?)",
            stock.sku(), stock.available()
        );
    }

    void insertExistingReservation(
            String reservationId,
            String orderId,
            String sku,
            int quantity
    ) {
        // Fixture này giả định stock đã được seed với số tồn sau khi giữ hàng.
        // Không tự trừ stock tại đây để tránh side effect ngầm.
        jdbc.update("""
            insert into reservations(
                reservation_id, order_id, sku, quantity, status
            ) values (?, ?, ?, ?, 'RESERVED')
            """, reservationId, orderId, sku, quantity);
    }

    int available(String sku) {
        return jdbc.queryForObject(
            "select available from stock where sku = ?",
            Integer.class, sku
        );
    }

    int countReservations(String orderId) {
        return jdbc.queryForObject(
            "select count(*) from reservations where order_id = ?",
            Integer.class, orderId
        );
    }

    void clean(String orderId, String sku) {
        // Có thể gọi lại: DELETE 0 row không phải lỗi.
        jdbc.update("delete from reservations where order_id = ?", orderId);
        jdbc.update("delete from stock where sku = ?", sku);
    }
}
~~~

**Tại sao không viết helper tự giảm stock khi chèn reservation?** Có thể tạo **scenario helper** như **givenExistingReservation(...)** đảm bảo cả hai bảng được nhất quán, nhưng nên đặt tên thể hiện rõ toàn bộ trạng thái mà nó thay đổi. Trong ví dụ trên, fixture store cố ý giữ các thao tác thấp tầng rõ ràng để người học thấy sự khác biệt giữa **tồn kho trước/sau giữ hàng**.

Khi áp dụng cho schema thật, cần xét khóa ngoại từ bảng khác, tenant, audit, outbox, trigger và dữ liệu liên kết. Không tạo lại bảng tùy ý trong test nếu production sử dụng Flyway/Liquibase; để migration của ứng dụng chạy trên PostgreSQL thật nhằm phát hiện lỗi schema hoặc SQL dialect.

### Seed thành công chưa chứng minh chức năng thành công

Các thao tác fixture **insertStock()** hoặc **insertExistingReservation()** chỉ tạo **điều kiện ban đầu**. Nếu một bài test chèn trực tiếp reservation trong **When** rồi assert row tồn tại, bài đó **chưa kiểm tra API giữ hàng**. Kiểm chứng tích hợp cần cho ứng dụng thực hiện hành vi đang nghiên cứu.

## 6. JUnit + Spring TestContext + Testcontainers: ví dụ hoàn chỉnh

Giả định project có Spring Boot, JUnit Jupiter, Testcontainers PostgreSQL, Spring JDBC/Jackson, endpoint **POST /v1/reservations**, các migration tương ứng và hợp đồng tại mục 3. Ví dụ dưới là **mẫu ứng dụng có sẵn**, không phải một dự án tự chạy độc lập khi thiếu implementation của Inventory Service. Các import Testcontainers/JUnit minh họa giao diện quen thuộc trong hệ sinh thái Java; cần chọn dependency và phiên bản tương thích với Spring Boot của dự án.

~~~java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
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
class ReservationFixtureIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    private final String testId = UUID.randomUUID().toString();
    private final String orderId = "ORD-IT-" + testId;
    private final String sku = "SKU-IT-" + testId;

    private InventoryFixtureStore fixtures;

    @BeforeEach
    void setup() {
        // Chỉ khởi tạo fixture store; mỗi test quyết định Given cụ thể.
        fixtures = new InventoryFixtureStore(jdbc);
    }

    @AfterEach
    void cleanup() {
        // Xóa đúng dữ liệu của test, kể cả khi request bị từ chối.
        fixtures.clean(orderId, sku);
    }

    private MvcResult sendReservation(int quantity, int expectedHttp)
            throws Exception {
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", quantity
        ));
        return mvc.perform(
                    post("/v1/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().is(expectedHttp))
                .andReturn();
    }

    @Test
    void exactlyAvailableStockCanBeReserved() throws Exception {
        // Given
        fixtures.insertStock(StockFixture.withAvailable(sku, 3));

        // When
        MvcResult response = sendReservation(3, 201);

        // Then: giao diện và dữ liệu thật
        JsonNode result = json.readTree(
                response.getResponse().getContentAsString());
        assertEquals("RESERVED", result.path("status").asText());
        assertFalse(result.path("reservationId").asText().isBlank());
        assertEquals(0, fixtures.available(sku));
        assertEquals(1, fixtures.countReservations(orderId));
    }

    @Test
    void insufficientStockDoesNotChangeDatabase() throws Exception {
        // Given: stock có 3, chưa có reservation cho orderId này
        fixtures.insertStock(StockFixture.withAvailable(sku, 3));

        // When/Then: lỗi nghiệp vụ trả ra từ API thật
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 4
        ));
        mvc.perform(post("/v1/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));

        // Then: không có hiệu ứng ngoài ý muốn
        assertEquals(3, fixtures.available(sku));
        assertEquals(0, fixtures.countReservations(orderId));
    }

    @Test
    void missingSkuDoesNotCreateReservation() throws Exception {
        // Given: cố ý không seed stock theo sku của case.
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 1
        ));

        mvc.perform(post("/v1/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("SKU_NOT_FOUND"));

        assertEquals(0, fixtures.countReservations(orderId));
    }

    @Test
    void sameRequestRetriedKeepsOneReservation() throws Exception {
        // Given
        fixtures.insertStock(StockFixture.withAvailable(sku, 3));

        // When: gửi hai lần cùng business key và cùng nội dung
        MvcResult first = sendReservation(2, 201);
        String firstId = json.readTree(
                first.getResponse().getContentAsString())
                .path("reservationId").asText();
        assertFalse(firstId.isBlank());

        MvcResult retry = sendReservation(2, 200);
        String retryId = json.readTree(
                retry.getResponse().getContentAsString())
                .path("reservationId").asText();

        // Then: không tạo mới hay giảm tồn kho lần thứ hai
        assertEquals(firstId, retryId);
        assertEquals(1, fixtures.countReservations(orderId));
        assertEquals(1, fixtures.available(sku));
    }
}
~~~

### Phép kiểm tra trên có ý nghĩa gì?

- **Testcontainers PostgreSQL** chạy engine thật, giúp kiểm chứng SQL, mapping persistence, constraint và transaction theo phạm vi bài test.
- **@DynamicPropertySource** nối datasource của Spring vào container được cấp URL/cổng động. Không hardcode **localhost:5432**.
- **Spring TestContext** nạp ứng dụng và các dependency injection; **MockMvc** đi qua Spring MVC mà không mở một HTTP listener ngoài mạng.
- **@BeforeEach** khởi tạo fixture store, còn từng test tự chọn trạng thái **Given**. Điều này giúp không tạo dữ liệu thừa ở các case “không tồn tại”.
- **@AfterEach** cleanup theo ID riêng; việc xóa 0 bản ghi hợp lệ khi request thất bại là bình thường.
- Assertion đọc lại **DB thật**. Với lỗi, cần kiểm tra **không có side effect**; với retry, cần kiểm tra **chỉ một hiệu ứng**.

**Giới hạn:** Ví dụ không tự kiểm tra đường mạng, Kafka hoặc hệ thống Inventory khác. Nếu ứng dụng có outbox/event, cleanup còn phải bao quát các bảng/event liên quan. Các mã **200/201/404/409** chỉ đúng trong hợp đồng giả định đã nêu.

## 7. Thiết kế fixture cho dữ liệu trùng và dữ liệu biên

### 7.1. Dữ liệu trùng: seed trạng thái hợp lệ đã có

Một test idempotency có thể dùng **hành động thật** tạo reservation lần đầu rồi gửi request lần hai, như ví dụ ở mục 6. Cách này có bằng chứng mạnh về **đường xử lý đầy đủ** của lần đầu.

Nếu mục tiêu chỉ là xử lý request đến **khi reservation đã tồn tại**, có thể seed trạng thái trước:

~~~java
// Given: SKU trước đây có 3 sản phẩm; 2 đã được giữ cho orderId.
fixtures.insertStock(StockFixture.withAvailable(sku, 1));
fixtures.insertExistingReservation(
    "RSV-IT-" + testId, orderId, sku, 2
);

// When: gửi lại orderId + sku + quantity 2.
// Then: trả cùng reservation; stock vẫn 1; chỉ một reservation.
~~~

Fixture này mô tả **một trạng thái có thể xảy ra sau giao dịch hợp lệ**: tồn kho còn 1 và đã có reservation giữ 2. Nếu seed available = 3 **và** insert reservation đã giữ 2 nhưng không giải thích tồn kho trước đó, có nguy cơ tạo trạng thái không nhất quán và che lỗi.

Để kiểm tra xung đột theo khóa nghiệp vụ, giữ nguyên **orderId** nhưng đổi **quantity**. Nếu vô tình dùng **orderId** mới, test sẽ đi qua nhánh tạo reservation mới và không còn kiểm chứng điều kiện duplicate.

### 7.2. Giá trị biên: mỗi case bắt đầu từ trạng thái riêng

Với SKU có **available = 3**, hãy xây bảng các tình huống:

| Fixture Given | Input quantity | Kết quả mong đợi | Bất biến dữ liệu |
|---|---:|---|---|
| available = 3 | 0 | 400 INVALID_QUANTITY | available = 3; 0 reservation |
| available = 3 | 1 | 201 RESERVED | available = 2; 1 reservation |
| available = 3 | 3 | 201 RESERVED | available = 0; 1 reservation |
| available = 3 | 4 | 409 OUT_OF_STOCK | available = 3; 0 reservation |
| **SKU vắng mặt** | 1 | 404 SKU_NOT_FOUND | không có reservation |
| **available = 0** | 1 | 409 OUT_OF_STOCK | available = 0; 0 reservation |

Các case cần **fixture độc lập**. Nếu dùng parameterized test, mỗi invocation phải setup/reset dữ liệu tương ứng và không để kết quả invocation trước làm thay đổi case sau. Với JUnit Jupiter lifecycle mặc định, mỗi invocation có test instance mới; dù vậy, dữ liệu trong cùng một database/container vẫn có thể tồn tại giữa các invocation nếu không cleanup.

### 7.3. Fixture cho race và concurrency

Tình huống **hai đơn tranh đơn vị cuối cùng** cần:

- Cùng một SKU còn **available = 1**.
- **Hai orderId khác nhau** chưa có reservation.
- Hai request thực sự chạy gần đồng thời, không phải hai lệnh tuần tự.
- Assert cả hai response và trạng thái cuối: **một** reservation thành công, available = 0, không âm, không mất dữ liệu.

Fixture phải cố tình cho hai request dùng chung SKU (đây là điều kiện gây race), trong khi những test **khác** vẫn có SKU/test namespace riêng. Nếu tạo hai SKU khác nhau để “cô lập” ngay trong scenario concurrency, bài test không còn kiểm tra tranh chấp một tài nguyên.

Chỉ tạo fixture không đủ kích hoạt race. Cần harness gửi request đồng thời qua các luồng/connection phù hợp, ví dụ test HTTP với **@SpringBootTest(webEnvironment = RANDOM_PORT)**; sau đó đợi **cả hai** request hoàn tất và kiểm tra DB. Với service dùng optimistic locking, row-level lock hoặc conditional update, phép đo state cuối là bằng chứng hệ thống thực sự bảo vệ invariant.

## 8. Fixture cho transaction: trạng thái trước và sau lỗi

Giả sử tạo reservation phải thực hiện trong một transaction:

1. Trừ available của stock.
2. Insert reservation.
3. Commit.

Một lỗi xảy ra giữa bước 1 và 2 có thể để lại stock bị giảm dù không có reservation nếu transaction không được quản lý đúng.

**Given** cần SKU có available = 3, chưa có reservation. **When** kích hoạt một lỗi có kiểm soát sau khi service bắt đầu cập nhật; **Then** cần kiểm tra cả hai điều kiện:

~~~text
stock.available = 3
count(reservations where orderId = testOrderId) = 0
~~~

Đây là **trạng thái sau rollback**, không chỉ là một HTTP error. Nếu ứng dụng đã publish event ra Kafka trước khi database commit, rollback database không tự thu hồi event; hệ thống có thể cần **transactional outbox** hoặc cơ chế nhất quán khác. Fixture trong test cần xét cả outbox, hàng đợi và consumer nếu luồng này nằm trong mục tiêu.

### Khi nào @Transactional giúp ích, khi nào không?

Spring TestContext cho phép đánh dấu test **@Transactional** để quản lý transaction trong quá trình test; một số thao tác cùng transaction có thể được rollback tự động. Tuy nhiên:

- **MockMvc** trong cùng luồng test có thể tham gia transaction của test tùy cấu hình, nên rollback sau test có thể khiến test chưa xác nhận được **commit thực** của ứng dụng.
- Một request tới web server chạy cổng riêng hoặc ứng dụng/container khác có transaction riêng; rollback ở phương thức JUnit **không** đảo ngược commit của server.
- Kafka consumer chạy bất đồng bộ, dùng transaction và offset riêng; không thể “dọn” message chỉ bằng rollback của test.
- Trên hai database thuộc hai hệ thống, không mặc định có một transaction ACID chung.

Hãy chọn cleanup/schema reset hoặc kiểm soát transaction dựa trên **hành vi phải chứng minh**, thay vì mặc định gắn **@Transactional** lên toàn bộ integration test. Nếu test cần xác nhận lỗi rollback, nên kiểm tra trạng thái đã được ghi/không ghi sau khi hành động kết thúc.

## 9. Fixture cho Kafka và dữ liệu bất đồng bộ

Với luồng Order → Kafka → Inventory, chỉ có dữ liệu trong DB chưa đủ. **Fixture** có thể còn gồm:

- Order tồn tại ở trạng thái **PENDING** trong database của hệ thống gửi.
- Inventory có đủ stock và **chưa có reservation** cho orderId.
- **Event ID**, topic, key, schema version và correlation ID có giá trị xác định.
- Consumer thực đã subscribe đúng topic và sẵn sàng nhận message.
- Bảng **inbox/dedup** chưa có marker của eventId trong scenario xử lý mới; hoặc **đã có** marker trong scenario replay.

~~~mermaid
flowchart LR
    S[Fixture Order PENDING] --> OD[(Order DB)]
    I[Fixture available=3] --> ID[(Inventory DB)]
    T[Test action] --> K[(Kafka thật)]
    K --> C[Inventory consumer thật]
    C --> ID
    T -. Poll trạng thái .-> ID
~~~

### 9.1. Không tạo kết quả sẵn khi muốn kiểm tra consumer

Nếu mục tiêu là chứng minh consumer thực sự **tạo reservation sau khi nhận event**, fixture phải giữ trạng thái **chưa có reservation** trước khi publish. Nếu fixture chèn reservation trước, assertion “DB có một reservation” có thể xanh dù consumer không hoạt động.

Ví dụ:

~~~gherkin
Scenario: Event giữ hàng mới được xử lý
  Given Inventory có available = 3 cho SKU-A
  And không có reservation của ORD-A
  And chưa có inbox marker cho eventId EVT-A
  When publish reservation.requested(EVT-A, ORD-A, SKU-A, 2) vào Kafka thật
  Then cuối cùng Inventory có đúng một reservation RESERVED của ORD-A
  And available còn 1
  And inbox ghi nhận EVT-A đã được xử lý
~~~

Trong Java, có thể dùng Awaitility để đợi trạng thái hội tụ:

~~~java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertEquals(1, fixtures.countReservations(orderId));
        assertEquals(1, fixtures.available(sku));
    });
~~~

Thời hạn 15 giây chỉ mang tính minh họa, cần điều chỉnh theo yêu cầu hệ thống và môi trường. Không dùng **Thread.sleep** cố định để thay cho điều kiện kết thúc. Nếu timeout, nên thu thập log, eventId, consumer group/offset, trạng thái retry và dead-letter topic.

### 9.2. Fixture replay phải phân biệt “đã xử lý” với “chưa xử lý”

Để kiểm thử **idempotent consumer**, có ít nhất hai lựa chọn:

1. **Publish cùng một event hai lần** vào broker thật; chờ có bằng chứng consumer đã xử lý hoặc bỏ qua **cả hai**, rồi kiểm tra chỉ một side effect.
2. **Seed sẵn** inbox marker cùng dữ liệu nghiệp vụ đã xử lý, sau đó publish lại event; kiểm tra không có side effect mới. Cách này tập trung vào nhánh dedup nhưng không chứng minh lần xử lý đầu tiên.

Không được kết luận replay an toàn chỉ vì sau lần publish đầu thấy một row. Message thứ hai có thể chưa được consumer nhận. Nếu cần kiểm chứng xuyên hai service, chạy **cả hai service** cùng broker và database liên quan; dùng producer giả chỉ giới hạn bằng chứng vào phía consumer đang test.

### 9.3. Cô lập broker là một phần của fixture

Test Kafka cần xem xét topic, message key, consumer group, offset và eventId. Sử dụng test-run namespace hoặc tài nguyên riêng khi khả thi. Nếu nhiều test dùng chung topic và group, một consumer khác có thể nhận message của test hoặc message cũ đi vào ứng dụng sau khi fixture đã bị xóa.

Cleanup phải được thiết kế sao cho event chưa xử lý không tiếp tục tác động đến fixture của test khác. Với môi trường chia sẻ, tránh xóa toàn bộ topic hoặc reset consumer group mà không có quyền sở hữu độc quyền.

## 10. Fixture cho HTTP và phụ thuộc bên ngoài

Khi một service gọi API của hệ thống khác, có ba phạm vi thường gặp:

| Mục tiêu | Fixture/phụ thuộc | Kết luận có thể rút ra |
|---|---|---|
| Kiểm thử adapter/client xử lý API response | HTTP stub gắn hợp đồng, có response thành công/lỗi | Client xử lý đúng các response đã mô phỏng |
| Kiểm thử logic nội bộ + database của một service | PostgreSQL thật, HTTP đối tác stub | Service và DB của SUT đúng trong tình huống đối tác giả lập |
| Kiểm thử hai hệ thống cùng thực thi | Service A và B thật, dữ liệu riêng của mỗi bên | Tương tác API, mạng và trạng thái liên hệ thống được kiểm chứng theo phạm vi |

Ví dụ muốn kiểm tra cách Order Service xử lý khi Inventory trả **409 OUT_OF_STOCK**: có thể cấu hình stub trả lỗi đã thỏa hợp đồng, fixture Order có đơn **PENDING**, rồi xem Order chuyển **REJECTED** hay giữ nguyên theo quy tắc. Đó là component integration test của Order khi Inventory được mô phỏng.

Muốn kiểm tra **Inventory thật** từ chối giữ hàng khi hết stock: cần seed available = 0 tại Inventory thật, gọi endpoint thật và đọc DB phía Inventory. Không dùng response **409** cố định từ WireMock để kết luận logic tồn kho của Inventory hoạt động đúng.

Với sandbox của đối tác như thanh toán, email hoặc vận chuyển, fixture còn cần account/test tenant, cơ chế reset, giới hạn rate, trạng thái phiên bản và dữ liệu có thể tái tạo. Không dựa vào trạng thái staging do một nhóm khác tình cờ tạo.

## 11. Cô lập dữ liệu fixture trong CI

### 11.1. Ba cấp cô lập

| Cấp | Ví dụ | Phù hợp | Cẩn trọng |
|---|---|---|---|
| **Theo bản ghi** | SKU/orderId có UUID riêng, cleanup theo ID | Nhiều test chung database nhưng không tranh state | Không bảo vệ được tài nguyên toàn cục hoặc side effect async |
| **Theo namespace/schema** | Schema, tenant, topic hoặc test-run prefix riêng | Nhiều test/pipeline chạy song song | Cần đảm bảo mọi truy vấn, cache, consumer dùng đúng namespace |
| **Theo môi trường/container** | Database/container riêng cho test class/run | Isolation mạnh, dễ reset | Chi phí startup, CPU/RAM và thời gian migration |

**Testcontainers** giúp cấp dependency thật được kiểm soát, nhưng **một container chung** trong class vẫn có trạng thái của mọi test đã chạy. Container tách riêng cũng chưa cô lập được API hoặc Kafka ngoài container nếu test vẫn dùng chung tài nguyên đó.

### 11.2. Dữ liệu có thể dự đoán và truy vết

Nên ưu tiên:

- **Test ID duy nhất** cho business key cần cô lập; giữ cùng ID giữa những bản ghi thuộc cùng scenario.
- **Giá trị nghiệp vụ cố định** cho quantity, trạng thái, tiền và thời gian, để diễn giải kết quả dễ dàng.
- **Clock kiểm soát được** cho expiry/TTL; tránh assert dựa trên giờ hiện tại tùy môi trường.
- **Factory/builder có tên rõ**; tránh random tất cả trường khiến lỗi khó tái hiện.
- **Ghi correlationId/testId khi test thất bại** để truy lần theo log và database.

Một test retry phải dùng **cùng eventId/orderId** đúng theo hợp đồng; tạo UUID mới cho lần gửi lại sẽ vô tình chuyển thành hai lệnh độc lập. Trong test concurrency tranh stock, hai orderId cần khác nhau nhưng SKU phải giống nhau trong **chính scenario đó**.

### 11.3. Cleanup theo thứ tự và theo quyền sở hữu

Với schema có foreign key **reservations.sku → stock.sku**, cleanup cần xóa reservation trước stock. Nếu hệ thống có outbox, audit, inbox hoặc aggregate khác, phải xem các bản ghi liên quan. Chỉ xóa dữ liệu do test sở hữu và có thể nhận diện được.

Không **TRUNCATE** bảng dùng chung trong một môi trường có test khác chạy song song. Nếu sử dụng database/schema cấp riêng cho test, reset toàn bộ có thể phù hợp, nhưng phải đảm bảo đó đúng là tài nguyên mà test sở hữu. Cleanup nên chạy ngay cả khi assertion thất bại (ví dụ trong **@AfterEach** hoặc **finally**), nhưng với consumer bất đồng bộ cần đợi xử lý/kết thúc trước khi xóa nguồn dữ liệu mà consumer vẫn có thể tham chiếu.

### 11.4. Cẩn trọng với cache và lifecycle Spring TestContext

Spring có thể cache ApplicationContext giữa các test class. Nếu datasource của context trỏ tới Testcontainers PostgreSQL đã dừng do lifecycle của class trước, test tiếp theo có thể lỗi kết nối dù fixture đúng. Chọn lifecycle container tương thích với lifecycle context hoặc đảm bảo context thích hợp được khởi tạo lại. Không lạm dụng **@DirtiesContext** để chữa mọi lỗi; nó thường tăng chi phí khởi tạo context.

**Container reuse** ở môi trường phát triển cục bộ có thể tiết kiệm startup nhưng làm tăng nguy cơ state tồn dư. CI nên có chiến lược lifecycle/reset được xác định rõ, không dựa vào việc container vô tình còn sạch.

## 12. Những anti-pattern cần tránh

| Anti-pattern | Vì sao gây hại | Cách sửa |
|---|---|---|
| **Dùng chung SKU-001 cho mọi test** | Tranh stock, unique key hoặc cleanup xóa dữ liệu test khác | Cấp test ID hoặc namespace riêng; chỉ dùng chung trong một scenario có chủ đích |
| **Fixture chứa quá nhiều dữ liệu không liên quan** | Khó hiểu nguyên nhân test fail và tăng thời gian seed | Dựng tối thiểu trạng thái cần chứng minh |
| **Chèn kết quả vào DB trước khi test consumer** | Test xanh dù consumer không chạy | Trước action, xác nhận state đích vắng mặt |
| **Tự tạo dữ liệu thiếu quan hệ nghiệp vụ** | Test kiểm tra trạng thái không thể xuất hiện trong production | Dựng cả chuỗi quan hệ/fingerprint/stock hợp lệ theo invariant |
| **Giấu fixture trong API helper gọi When** | Không rõ Given/When; side effect khó kiểm soát | Tách seed, action và assertion |
| **Chỉ assert HTTP status** | Có thể bỏ sót dữ liệu ghi dở hoặc side effect trùng | Đọc DB/event state thật, kể cả ở nhánh lỗi |
| **Dựa vào rollback @Transactional cho cả Kafka** | Message và consumer khác transaction không bị rollback | Thiết kế cleanup/reset cho từng phụ thuộc |
| **Dùng sleep cố định cho eventual consistency** | Test chậm hoặc flaky khi CI quá tải | Poll điều kiện thật bằng timeout hữu hạn |
| **Seed trước mà không cleanup khi test fail** | Test chạy lại phụ thuộc dữ liệu cũ | Cleanup bằng finally/@AfterEach hoặc môi trường cấp riêng |
| **Tái sử dụng factory mutable static** | Thay đổi dữ liệu giữa test chạy song song | Tạo object riêng mỗi test, ưu tiên immutable value |
| **Thử race bằng hai request tuần tự** | Không có cạnh tranh thật | Dùng request đồng thời và assert DB cuối |
| **Xóa dữ liệu “chung” để chạy test** | Làm test khác thất bại hoặc mất dữ liệu staging | Giới hạn cleanup vào tài nguyên do test sở hữu |

## 13. Quy trình thiết kế fixture cho một scenario mới

1. **Đọc yêu cầu và chọn bất biến** cần chứng minh: không oversell, idempotency, rollback, message chỉ xử lý một lần...
2. **Xác định phạm vi SUT**: controller/service/DB trong một ứng dụng hay xuyên broker và hai hệ thống thật.
3. **Liệt kê dữ liệu hiện diện và vắng mặt** trước action: bảng, status, counter, inbox, cache, topic.
4. **Đặt tên trạng thái nghiệp vụ** thay vì đặt tên theo SQL, ví dụ *warehouse with exactly N available*.
5. **Chọn dữ liệu tối thiểu nhưng hợp lệ**: business key, quan hệ FK, trạng thái stock/reservation nhất quán.
6. **Ghi fixture tường minh**, qua fixture store/API setup phù hợp; chờ readiness của dependency và consumer khi cần.
7. **Kích hoạt action trên đường tích hợp thật** mà mục tiêu test yêu cầu.
8. **Assert response và state cuối** tại đúng dependency; với async cần polling và bằng chứng xử lý đủ event.
9. **Dọn hoặc cô lập tài nguyên**, bao gồm transaction, message, schema và dữ liệu ở hệ thống khác nếu nằm trong phạm vi.
10. **Chạy lặp lại và chạy song song** để xác nhận fixture không phụ thuộc thứ tự hay trạng thái từ lần chạy trước.

Một fixture được xem là tốt khi đọc **Given** đã hiểu ngay trạng thái nào đang được giả định; đọc **Then** thấy các điều kiện cần được bảo toàn và toàn bộ bài test có thể chạy lại độc lập.

## 14. Bài tập thực hành

### Bài tập A: dữ liệu giữ hàng

Cho **SKU-A available = 5**, Inventory cho phép giữ hàng khi có đủ stock. Hãy viết Given–When–Then và thiết kế fixture riêng cho:

1. Giữ **5** sản phẩm.
2. Giữ **6** sản phẩm.
3. Gửi lại yêu cầu giữ **3** sản phẩm với cùng **orderId**.
4. Gửi cùng orderId nhưng đổi quantity từ **3** sang **2**.
5. Hai orderId khác nhau cùng tranh **một đơn vị cuối** của SKU-A.

Với mỗi case, ghi rõ **số reservation trước/sau**, available trước/sau, HTTP status và cách cô lập khi chạy song song. Trường hợp (3) phải kiểm tra stock chỉ giảm một lần; trường hợp (5) cần request đồng thời thực sự, không chỉ hai lệnh nối tiếp.

### Bài tập B: nghiệp vụ thanh toán và event trùng

Giả sử **Payment Service** publish **payment.completed** với **eventId**; **Order Service** consumer cập nhật đơn sang **PAID** và ghi một bản ghi payment ledger. Hãy đề xuất hai fixture:

- **Event chưa xử lý**: Order PENDING, chưa có ledger/inbox marker; publish event rồi kiểm tra chuyển PAID và đúng một ledger row.
- **Event đã xử lý**: Order PAID, đã có ledger/inbox marker; publish lại cùng eventId rồi kiểm tra trạng thái và số ledger không đổi.

Giải thích khi nào phải chạy **Kafka + consumer thật**, cách đợi consumer sẵn sàng và vì sao chỉ assert đã publish một message là chưa đủ.

### Bài tập C: điều tra CI flaky

Một bộ test dùng PostgreSQL container chung; tất cả test đều insert **SKU-TEST** với available = 10. Chạy riêng thì xanh, chạy song song đôi khi lỗi **duplicate key** hoặc available sai. Một test có **@Transactional** nhưng vẫn để lại event Kafka sau khi rollback.

Hãy phân tích hai vấn đề độc lập: **tranh fixture/database** và **khác ranh giới transaction**. Đề xuất chiến lược cô lập test ID hoặc schema, cleanup tài nguyên và kiểm tra việc consumer xử lý event muộn.

## 15. Checklist trước khi đưa fixture vào CI

- [ ] Fixture diễn đạt được một **trạng thái nghiệp vụ cụ thể**, không chỉ một danh sách lệnh SQL.
- [ ] Ghi rõ **dữ liệu tồn tại và dữ liệu phải vắng mặt** ở thời điểm Given.
- [ ] Dữ liệu liên quan giữ đúng invariant: stock, reservation, ledger, inbox hoặc trạng thái hệ thống khác.
- [ ] Builder tạo dữ liệu; fixture store ghi trạng thái; action và assertion được tách trách nhiệm rõ.
- [ ] Đường When đi qua các thành phần/dependency thật mà integration test cần chứng minh.
- [ ] Phép xác nhận gồm **response/message** và **trạng thái thật**; nhánh lỗi cũng kiểm tra không có side effect.
- [ ] Mỗi scenario có business key/namespace độc lập, ngoại trừ các khóa chia sẻ có chủ đích để tạo duplicate/race.
- [ ] Test lặp lại, đổi thứ tự và chạy song song vẫn độc lập, có cleanup hoặc reset an toàn.
- [ ] Không giả định transaction của JUnit rollback được side effect của HTTP server khác, broker hoặc consumer.
- [ ] Với Kafka, fixture kiểm soát eventId, trạng thái inbox, consumer readiness và eventual processing.
- [ ] Test replay chờ bằng chứng **cả hai message** được xử lý/bỏ qua rồi mới kết luận không có trùng lặp.
- [ ] Không phụ thuộc dữ liệu tình cờ có sẵn trong shared staging hoặc test chạy trước.
- [ ] Khi test thất bại có thể truy correlation ID, fixture ID, log và trạng thái DB/broker liên quan.

**Ghi nhớ:** Fixture tốt không làm hệ thống “có dữ liệu” một cách tùy ý. Nó dựng **đúng trạng thái nghiệp vụ trước khi hành động xảy ra**, giữ các quan hệ dữ liệu nhất quán, để integration test chứng minh API, service, database và messaging thực sự chuyển hệ thống sang **trạng thái cuối mong đợi**. Sự rõ ràng của Given, phép xác nhận state thật và khả năng cô lập dữ liệu quyết định độ tin cậy của bộ test trong CI.
