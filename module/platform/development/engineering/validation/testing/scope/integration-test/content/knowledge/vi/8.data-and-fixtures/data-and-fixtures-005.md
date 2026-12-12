# Tách dữ liệu riêng của test khỏi dữ liệu dùng chung

## 1. Vì sao cần phân biệt hai loại dữ liệu?

Trong kiểm thử tích hợp, dữ liệu không chỉ nằm trong biến Java. Nó còn được ghi vào PostgreSQL, tồn tại trong Kafka topic, Redis cache, object storage hoặc được lưu trong bộ nhớ của HTTP stub. Một bài test có thể kết thúc, trong khi dữ liệu mà nó tạo vẫn tồn tại trong dependency đang chạy.

Giả sử hai ca integration test cùng sử dụng PostgreSQL trong Testcontainers:

- **Test A** gửi yêu cầu tạo đơn, mong đợi có đúng một đơn `CREATED`.
- **Test B** gửi yêu cầu tương tự, cũng mong đợi có đúng một đơn `CREATED`.
- Cả hai dùng chung `clientOrderId = "ORDER-001"` và cùng truy vấn `SELECT COUNT(*) FROM orders WHERE status = 'CREATED'`.

Nếu A chạy trước, B có thể bị lỗi unique constraint. Nếu B truy vấn trước khi tạo đơn, nó vẫn có thể thấy record của A và *pass giả*. Nếu A xóa toàn bộ bảng ở bước cleanup trong lúc B đang chạy, B có thể *fail ngẫu nhiên*. Những lỗi này xuất phát từ **quyền sở hữu và vòng đời dữ liệu test**, không nhất thiết từ sản phẩm.

Bài học thuộc chương **Dữ liệu và fixture** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu của module là thiết kế integration test xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu để chạy ổn định trên CI.

Bài này tập trung vào câu hỏi:

> Dữ liệu nào có thể dùng chung giữa nhiều bài kiểm thử, dữ liệu nào phải thuộc riêng từng bài, và làm sao để một test không vô tình ảnh hưởng kết quả của test khác?

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại dữ liệu **tham chiếu dùng chung**, **fixture riêng cho test** và **trạng thái tạm của môi trường**.
2. Thiết kế test độc lập với thứ tự chạy, dữ liệu tồn dư và số lượng worker CI.
3. Sử dụng ID, correlation key, namespace, schema và cleanup để cô lập trạng thái.
4. Phân biệt việc **chia sẻ container/process** với việc **chia sẻ dữ liệu nghiệp vụ có thể thay đổi**.
5. Viết integration test Spring Boot + PostgreSQL Testcontainers dùng fixture và assertion theo định danh riêng.
6. Xử lý state ngoài database như Kafka topic/offset, Redis key và HTTP stub mapping.
7. Lựa chọn transaction rollback, cleanup theo ID hoặc môi trường riêng tùy ranh giới và tính chất bài test.

## 2. Ba nhóm dữ liệu cần nhận diện

### 2.1. Dữ liệu tham chiếu dùng chung (*shared reference data*)

Đây là dữ liệu nhiều bài kiểm thử có thể **đọc với cùng ý nghĩa** mà không chỉnh sửa. Ví dụ:

- Danh mục mã quốc gia ISO đã được version trong schema.
- Danh sách trạng thái nghiệp vụ được coi là bất biến.
- Bảng loại thuế hoặc mã phân loại cố định dùng để lookup, nếu hợp đồng thật sự không cho phép test thay đổi.
- Sản phẩm mẫu chỉ được đọc để ánh xạ SKU → tên/loại, với điều kiện nghiệp vụ được kiểm tra **không trừ tồn kho hoặc thay đổi bản ghi đó**.
- JSON schema hoặc payload tham chiếu có version, đặt trong `src/test/resources`.

Dữ liệu chung tốt phải có **chủ sở hữu và cách khởi tạo rõ ràng**, thường được tạo qua migration, seed script đã version hoặc test configuration dùng chung. Nếu bài test có thể sửa nó, nó không còn an toàn để coi là tham chiếu bất biến.

### 2.2. Dữ liệu riêng của từng test (*test-owned data*)

Đây là dữ liệu phát sinh từ một kịch bản và chỉ kịch bản ấy có quyền tạo, thay đổi, quan sát hoặc dọn dẹp:

- `clientOrderId` và các bản ghi `orders` của một test tạo đơn.
- `paymentId` và `eventId` khi thử xử lý thanh toán.
- Tenant/user/account đặc thù của scenario.
- Redis key của một test cache invalidation.
- Message key, consumer group hoặc topic namespace dành cho một test messaging.
- File/object được tải lên trong một test cụ thể.
- WireMock mappings và request journal nếu stub server được chia sẻ.

Một quy tắc hữu ích là **“test tạo dữ liệu nào thì test đó chịu trách nhiệm chứng minh và dọn dữ liệu ấy”**; không xóa dữ liệu mà test khác vẫn đang sử dụng.

### 2.3. Trạng thái dùng chung của hạ tầng (*shared infrastructure state*)

Container PostgreSQL/Kafka, schema sau migration, application context hoặc connection pool có thể sống nhiều test. Đây là **tài nguyên được chia sẻ**, không có nghĩa mọi dòng dữ liệu, offset hoặc session trong chúng được phép dùng chung.

Ví dụ, 20 lớp JUnit có thể cùng dùng một container PostgreSQL theo vòng đời cả JVM, nhưng mỗi bài vẫn có `clientOrderId` riêng, và query luôn lọc theo ID đó.

| Loại | Có nên dùng chung? | Điều kiện cần | Ví dụ |
| --- | --- | --- | --- |
| Schema/migration đã version | Có | Các test không làm thay đổi cấu trúc chung tùy tiện | `orders`, `outbox_events` |
| Hằng số/JSON contract bất biến | Có | Không mutable state toàn cục, dữ liệu có version | JSON schema v1 |
| Lookup reference row | Có điều kiện | Chỉ đọc, không bị trigger hoặc service thay đổi | `country_code = "VN"` |
| Order/payment tạo theo scenario | Không | ID riêng, setup và cleanup riêng | `client_order_id = UUID` |
| Test-specific authentication principal | Thường không | Không dùng chung session/token có thể mutate | Account/tenant theo test |
| PostgreSQL/Kafka container | Có thể | Vòng đời và isolation phù hợp với Spring/CI | Singleton container theo JVM |
| Kafka consumer offset | Không mặc định | Group/topic/offset được quản lý theo mục tiêu test | Consumer group riêng |
| Redis cache key | Không mặc định | Prefix riêng hoặc key gắn với ID riêng | `it:order:<id>` |
| WireMock request history | Không mặc định | Server/mapping/journal được cô lập | Request matching bằng correlation ID |

**Nguyên tắc:** chia sẻ những thứ *ổn định và đọc được*, cô lập những thứ *có thể thay đổi và quyết định assertion*.

## 3. Những lỗi do chia sẻ dữ liệu sai cách

### 3.1. Pass giả từ dữ liệu của test khác

Sai:

~~~java
Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE status = 'CREATED'",
        Integer.class);
assertThat(count).isGreaterThan(0);
~~~

Nếu bảng đã có một order từ lần chạy trước, test có thể pass dù API vừa gọi không lưu được gì.

Tốt hơn:

~~~java
String clientOrderId = UUID.randomUUID().toString();

// Gửi request tạo order có clientOrderId này.

Integer count = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM orders
        WHERE client_order_id = ? AND status = ?
        """,
        Integer.class, clientOrderId, "CREATED");
assertThat(count).isEqualTo(1);
~~~

Lúc này phép quan sát gắn trực tiếp với input của **chính kịch bản đang chạy**.

### 3.2. Đụng unique constraint vì hardcode ID

Sai:

~~~java
String clientOrderId = "it-order-001";
~~~

Nếu mọi test sử dụng ID này, khả năng đụng nhau sẽ tăng khi chạy song song hoặc giữ container qua nhiều lớp.

Tốt hơn:

~~~java
String clientOrderId = "it-order-" + UUID.randomUUID();
~~~

Riêng với **idempotency test**, cùng một test có thể cố ý gửi hai request có cùng `clientOrderId` để xác minh hành vi chống trùng. Khi đó nguyên tắc là **khác nhau giữa hai test**, nhưng **cố ý giống nhau giữa hai lần kích hoạt trong một test**.

### 3.3. Xóa toàn bộ dữ liệu của nhóm khác

Sai khi nhiều bài dùng chung schema:

~~~sql
TRUNCATE TABLE orders CASCADE;
~~~

Câu lệnh có thể xóa order của test khác hoặc các bảng liên quan. Với database dùng chung, hãy dọn theo khóa do test sở hữu, theo đúng thứ tự khóa ngoại hoặc dùng schema/database riêng nếu scenario phá cấu trúc.

### 3.4. Chạy riêng xanh nhưng suite đỏ

Một test có thể chạy xanh khi đứng một mình vì database trống; khi cả suite chạy, nó thất bại do:

- Test khác đã sửa trạng thái của một record dùng chung.
- Một fixture static bị thay đổi trong `@BeforeEach`.
- Một test reset Kafka topic hoặc Redis cache trong lúc test khác xử lý.
- Cleanup của test A xóa kết quả test B đang chờ.
- Spring context cache hoặc test container sống qua nhiều lớp, giữ dữ liệu cũ.

Đây là dấu hiệu cần rà soát **data ownership, lifecycle và parallelism**, thay vì chỉ thêm `Thread.sleep(...)` hoặc retry toàn bộ suite.

## 4. Xây một mô hình ownership rõ ràng

Một bộ test nên định nghĩa quyền sở hữu theo ba câu hỏi:

1. **Ai tạo dữ liệu?** Migration/reference seeder, fixture builder của từng test, setup theo lớp hay service đang được kiểm tra?
2. **Ai được sửa dữ liệu?** Chỉ test sở hữu, tất cả test chỉ đọc, hay ứng dụng/consumer có quyền cập nhật?
3. **Khi nào và ai dọn dẹp?** Sau từng test, sau lớp, sau cả suite hay container bị loại bỏ?

~~~mermaid
flowchart TB
    S[Shared infrastructure: PostgreSQL/Kafka/Redis]
    R[Reference data: read-only, versioned] --> S
    T1[Test A] --> F1[Fixture A: orderId A, eventId A]
    T2[Test B] --> F2[Fixture B: orderId B, eventId B]
    F1 --> S
    F2 --> S
    T1 --> O1[Assert + cleanup only A]
    T2 --> O2[Assert + cleanup only B]
    O1 --> S
    O2 --> S
~~~

Hãy tách mã và naming để người đọc biết điều gì là *global seed* và điều gì chỉ thuộc một scenario. Ví dụ `CatalogReferenceSeed` tạo danh mục chỉ đọc trong migration, còn `OrderFixture.newRequest()` tạo request với ID mới ở mỗi lần gọi.

### 4.1. Quy định “shared” phải bất biến

Một dòng `products(sku='BOOK-001')` có vẻ là dữ liệu chung. Nhưng nếu nghiệp vụ đặt hàng trừ tồn kho `stock_quantity` trên cùng dòng đó, hai test cùng tạo đơn sẽ cạnh tranh cập nhật stock. Khi ấy một trong hai giải pháp phù hợp hơn:

- Tạo **sản phẩm riêng cho mỗi test** và query/cập nhật theo ID riêng.
- Chỉ dùng chung phần lookup bất biến; phần tồn kho được mô hình hóa ở record/warehouse/tenant riêng của test.

Phải nhìn vào **tác động thực tế của ứng dụng, trigger và consumer**, không chỉ tên bảng, để quyết định dữ liệu có thật sự bất biến hay không.

### 4.2. Reference seed phải có phiên bản và nguồn tạo rõ

Dữ liệu tham chiếu có thể được tạo qua Flyway/Liquibase migration và được đọc bởi test. Khi schema thay đổi, seed cũng phải cập nhật có chủ đích. Không nên có nhiều lớp test khác nhau cùng “đảm bảo” một row bằng `INSERT ... ON CONFLICT DO UPDATE` nếu chúng sửa giá trị được nhiều bài khác dựa vào.

Một seed ổn định giúp phát hiện regression: nếu mã lookup thay đổi sai, test phải fail, chứ không âm thầm viết lại seed để hợp thức hóa sai khác.

## 5. Cấp độ isolation của dữ liệu

| Cấp độ | Ví dụ | Ưu điểm | Chi phí/giới hạn |
| --- | --- | --- | --- |
| Khóa/ID riêng cho test | `clientOrderId=UUID` | Nhẹ, dễ áp dụng | Cần mọi query/cleanup dùng khóa đúng |
| Namespace/prefix | Redis `it:<id>:*`, storage prefix | Phù hợp hệ thống key-value, object storage | TTL/cleanup và wildcard cần kiểm soát |
| Tenant hoặc user riêng | Tenant test theo UUID | Bảo vệ boundary đa tenant | Fixture/authorization phức tạp hơn |
| Schema riêng | PostgreSQL schema cho từng nhóm/test | Cô lập nhiều bảng | Migration/search_path/config phức tạp |
| Database riêng | Mỗi class/test có DB riêng trên cùng server | Cô lập dữ liệu mạnh hơn | Startup/DB provisioning và connection tăng |
| Container riêng | Mỗi test hoặc class có Testcontainers riêng | Cô lập cả process/config | Tốn thời gian và tài nguyên CI |
| Môi trường CI riêng | Mỗi job runner/deployment riêng | Tách namespace và mạng/hạ tầng | Chi phí cao, phù hợp test rất rộng |

Chọn mức **đủ để kiểm tra rủi ro và cho phép chạy lặp ổn định**. Không bắt buộc mỗi test có một container mới nếu ID và cleanup đã bảo đảm cô lập. Ngược lại, test thay đổi schema, role hoặc cấu hình toàn DB có thể cần container/schema riêng thay vì chỉ ID riêng.

## 6. Thiết kế fixture theo hướng test sở hữu dữ liệu

### 6.1. Fixture factory tạo giá trị, không tự ẩn tác động

Một fixture builder nhỏ có thể tạo request hợp lệ:

~~~java
package com.example.shop.testsupport;

import java.util.UUID;

public final class OrderFixture {
    private OrderFixture() {}

    public static NewOrderRequest validOrder() {
        return new NewOrderRequest(
                "it-order-" + UUID.randomUUID(),
                "BOOK-REF-001",
                2);
    }

    public record NewOrderRequest(
            String clientOrderId,
            String sku,
            int quantity) {}
}
~~~

Đây là Java record dùng để biểu diễn request thử nghiệm; API của ứng dụng phải có contract tương ứng. `validOrder()` tạo **giá trị mới** ở mỗi lần gọi; nó chưa insert database và chưa gọi API.

Ưu điểm:

- Không có shared mutable object.
- ID mới theo từng test giúp phân biệt dữ liệu.
- Tên factory mô tả trường hợp phổ biến.
- Test có thể thay trực tiếp một giá trị quan trọng nếu đang kiểm tra validation.

Tránh fixture static mutable:

~~~java
// Không an toàn khi nhiều test dùng chung object có thể thay đổi.
static final OrderRequest SHARED_REQUEST = new OrderRequest();
~~~

`final` chỉ giữ tham chiếu không đổi; **không làm các field của object tự động bất biến**.

### 6.2. Tách fixture input khỏi fixture persisted state

Hai thao tác khác nhau:

- **Input fixture**: xây request/event JSON/DTO để gọi điểm bắt đầu.
- **Persisted-state fixture**: chèn một order `PENDING` đã commit trước khi test consumer nhận payment event.

Nếu đang kiểm tra **API tạo đơn**, hãy để API tạo order; việc insert order sẵn rồi chỉ assert rằng nó tồn tại sẽ bỏ qua luồng cần kiểm tra.

Nếu đang kiểm tra **Kafka consumer cập nhật đơn**, có thể dùng JDBC/repository để chuẩn bị order `PENDING` mà không cần gọi lại API tạo đơn, miễn sao trạng thái đó là hợp lệ và đã được commit trước khi consumer đọc.

### 6.3. Hạn chế fixture quá lớn

Một test muốn kiểm tra duplicate payment không cần 200 sản phẩm, 50 khách hàng và 20 kho nếu chúng không liên quan. Fixture lớn:

- Làm startup/setup chậm.
- Gây nhiều chỗ có thể phát sinh va chạm unique key.
- Che mất điều kiện thực sự quyết định hành vi.
- Khi schema thay đổi, cần cập nhật nhiều dữ liệu thừa.

Chỉ tạo **dữ liệu tối thiểu nhưng hợp lệ** cho scenario; tên biến thể phải diễn đạt ý nghĩa như `pendingOrder()`, `alreadyCapturedPayment()` hoặc `duplicateEventId()`.

## 7. Ví dụ end-to-end ở mức integration: API tạo đơn và PostgreSQL Testcontainers

### 7.1. Hợp đồng giả định

Ứng dụng Spring Boot có:

- Endpoint `POST /api/orders` nhận JSON `clientOrderId`, `sku`, `quantity`.
- Danh mục `catalog_products` có SKU tham chiếu `BOOK-REF-001`, được seed bằng migration và chỉ **được đọc** trong scenario này.
- Service tạo đúng một `orders` trạng thái `CREATED` và một `outbox_events` loại `OrderCreated` trong cùng transaction.
- PostgreSQL thật do Testcontainers cung cấp; migration tạo schema khi Spring context khởi động.
- Publisher Kafka **không chạy** trong test minh họa này; record outbox chưa được downstream consumer xử lý. Nếu có worker/background process thực tế, cần dừng hoặc quản lý chúng để cleanup không xảy ra trong lúc xử lý.

Ta muốn chia sẻ **PostgreSQL container và seed danh mục bất biến** nhưng mọi test tạo **client order ID riêng**.

~~~mermaid
flowchart LR
    REF[Shared catalog seed: BOOK-REF-001] --> DB[(PostgreSQL)]
    A[Test A: orderId A] --> API[POST /api/orders]
    B[Test B: orderId B] --> API
    API --> DB
    A -. query+cleanup A .-> DB
    B -. query+cleanup B .-> DB
~~~

### 7.2. Mã test minh họa

Dưới đây là một lớp test tự chứa về **cách định danh và cleanup dữ liệu**; tên bảng, cột, endpoint và JSON phải được điều chỉnh cho dự án thực tế.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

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
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class CreateOrderDataIsolationIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private String clientOrderId;

    @BeforeEach
    void allocateTestOwnedId() {
        clientOrderId = "it-order-" + UUID.randomUUID();
    }

    @Test
    void persistsOnlyTheOrderCreatedByThisScenario() throws Exception {
        String json = """
                {
                  "clientOrderId": "%s",
                  "sku": "BOOK-REF-001",
                  "quantity": 2
                }
                """.formatted(clientOrderId);

        mvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.clientOrderId")
                        .value(clientOrderId));

        Integer orderCount = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM orders
                WHERE client_order_id = ? AND status = 'CREATED'
                """,
                Integer.class, clientOrderId);

        Integer outboxCount = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM outbox_events
                WHERE aggregate_key = ? AND event_type = 'OrderCreated'
                """,
                Integer.class, clientOrderId);

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }

    @AfterEach
    void deleteOnlyMyRecords() {
        if (clientOrderId == null) {
            return;
        }

        // Xóa bản ghi phụ thuộc trước để tuân thủ khóa ngoại.
        jdbc.update(
                "DELETE FROM outbox_events WHERE aggregate_key = ?",
                clientOrderId);

        jdbc.update(
                "DELETE FROM orders WHERE client_order_id = ?",
                clientOrderId);
    }
}
~~~

Trong ví dụ, mỗi test được JUnit tạo một instance theo mặc định, mỗi method có một `clientOrderId` mới; PostgreSQL container dạng `static @Container` được dùng chung **trong lớp**. Bài test không đặt `@Transactional` nên sau request hoàn tất có thể quan sát persistence đúng ranh giới hơn so với một test transaction bao quanh toàn bộ xử lý trong cùng thread.

**Các giả định quan trọng:**

- Dữ liệu tham chiếu `BOOK-REF-001` đã tồn tại và không bị nghiệp vụ trừ tồn kho; nếu bị thay đổi thì phải tạo catalog/product riêng.
- Schema ví dụ có thể có nhiều bảng con khác (`order_items`, `payments`...). Lệnh cleanup phải xóa **tất cả bản ghi thuộc test** theo thứ tự FK thích hợp; hai lệnh ví dụ chỉ đúng với schema tối giản đã mô tả.
- Với `MockMvc`, HTTP request thường được xử lý đồng bộ trong Spring MVC test infrastructure; nếu controller dùng async hoặc worker khác, phải chờ chúng hoàn tất trước khi query/cleanup.
- Không nên để background publisher cùng lúc đọc outbox và làm thay đổi dữ liệu khi test chưa quản lý vòng đời đó.
- Nếu Spring context được cache để dùng giữa các lớp, cần bảo đảm container sống đủ lâu so với context; container `static @Container` do JUnit stop sau lớp có thể khiến context dùng lại connection cũ.

### 7.3. Tách dữ liệu shared/reference và dữ liệu riêng trong schema

Tư duy về data có thể diễn đạt bằng bảng:

| Bảng | Phạm vi | Tại sao |
| --- | --- | --- |
| `catalog_products` | Shared reference, read-only | Cần SKU ổn định để lookup |
| `orders` | Per-test | Mỗi test có order ID, trạng thái và transaction riêng |
| `outbox_events` | Per-test | Event gắn với aggregate của test |
| `order_items` (nếu có) | Per-test | Các dòng là con của order thuộc test |
| `schema_version`/migration history | Shared infrastructure | Quản lý migration của database, không thuộc scenario |
| `test_audit` (nếu có) | Theo ID/correlation | Chỉ lấy bản ghi tương ứng với scenario |

### 7.4. Nếu cần bảo vệ rollback?

Tạo một test riêng với `clientOrderId` khác; kích hoạt lỗi insert outbox có kiểm soát trong PostgreSQL và assert sau khi transaction kết thúc rằng **cả `orders` lẫn `outbox_events` đều không có dòng của ID đó**. Không chỉ `verify(mockRepository).save(...)` vì việc này không chứng minh rollback của database thật.

## 8. Chọn cleanup phù hợp với ranh giới và vòng đời

Không có một cơ chế cleanup duy nhất đúng với mọi integration test.

| Cách dọn/cô lập | Khi phù hợp | Giới hạn/rủi ro |
| --- | --- | --- |
| Spring test `@Transactional` rollback | Repository/service test cùng transaction và không cần chứng minh commit thật | Không rollback được transaction ở thread HTTP server/Kafka consumer; có thể thấy dữ liệu chưa commit |
| `@AfterEach` xóa theo ID của test | Database dùng chung, record có ownership rõ | Cần xử lý FK, async consumer và lỗi cleanup |
| Schema riêng mỗi test/class | Test nhiều bảng, cần không gian tên tương đối sạch | Chi phí migrations/search_path và datasource config |
| Database riêng trong cùng server | Test thay đổi schema/constraints mà không muốn ảnh hưởng test khác | Provisioning/connection tăng |
| Container riêng mỗi test/class | Cần cô lập cả engine state hoặc version | Startup và CPU/RAM cao |
| Trạng thái ephemeral + TTL | Redis keys, object storage hoặc resource có expiry | TTL không thay thế assertion/cleanup khi resource tồn lâu hoặc test chạy lại |
| Test data reset/snapshot | Suite không chạy song song trên cùng storage | Reset chung có thể xóa fixture đang được dùng bởi bài khác |

### 8.1. `@Transactional` và rollback test

Trong Spring TestContext, test được đánh dấu `@Transactional` thường chạy trong một test-managed transaction và rollback cuối bài, nhưng cần chú ý:

- Nếu gọi service/repository trong cùng thread, code có thể tham gia test transaction.
- Nếu gọi HTTP server thực, event consumer hoặc job ở thread khác, transaction của test **không bao trùm** xử lý đó.
- Với một số bài `MockMvc`, assertion từ cùng transaction có thể thấy row **chưa commit**, nên không chứng minh durability.
- Khi test có các transaction lồng hoặc propagation `REQUIRES_NEW`, dữ liệu được commit trong transaction riêng có thể không rollback theo test.
- Khi dùng database dùng chung, dọn bằng rollback test không đảm bảo Redis/Kafka/object storage được reset.

Hãy chọn rollback nếu nó tương thích với **câu hỏi của test**. Khi mục tiêu là chứng minh commit, rollback failure path hay xử lý bất đồng bộ, cần quan sát dữ liệu sau transaction thực và cleanup theo sở hữu.

### 8.2. `@AfterEach` có thể thất bại giữa chừng

Nếu cleanup bị lỗi và dữ liệu còn lại, một bài test tốt vẫn phải dễ chạy lại:

- Query/assert theo ID riêng nên không pass nhầm record cũ.
- Lưu log/correlation ID để biết record còn lại thuộc scenario nào.
- Cleanup theo quan hệ FK và có chiến lược xử lý khi một bước lỗi.
- Không dùng bảng global `TRUNCATE CASCADE` để chữa một cleanup sai thiết kế.
- Có thể dùng transaction riêng cho cleanup nếu nhiều bảng cần xóa nguyên tử.
- Khi job/consumer còn xử lý, chờ trạng thái cuối trước khi xóa để tránh tái tạo record sau cleanup.

### 8.3. Rollback, unique ID và container mới giải quyết các vấn đề khác nhau

- **Unique ID:** giúp tránh va chạm/đọc nhầm khi các test tồn tại đồng thời.
- **Cleanup:** hạn chế tích tụ dữ liệu và giữ môi trường cho vòng chạy tiếp.
- **Rollback:** hoàn tác một số thao tác trong transaction được framework quản lý.
- **Container/schema riêng:** tạo ranh giới cô lập mạnh hơn khi test thay đổi môi trường hoặc cleanup không đáng tin.

Trong bộ test lớn, các cơ chế này thường **bổ sung cho nhau** thay vì thay thế hoàn toàn nhau.

## 9. Data fixture cho Kafka và xử lý bất đồng bộ

Database không phải nơi duy nhất giữ dữ liệu của test. Với Kafka, broker giữ message trong topic; consumer group giữ offset/assignment; ứng dụng có thể tạo dữ liệu sau thời điểm test gửi event.

Ví dụ kiểm tra `PaymentCaptured`:

~~~mermaid
sequenceDiagram
    participant A as Test A
    participant B as Test B
    participant K as Kafka shared broker
    participant L as Payment consumer
    participant DB as PostgreSQL shared
    A->>DB: Fixture orderId=A (committed)
    B->>DB: Fixture orderId=B (committed)
    A->>K: PaymentCaptured(eventId=EA, orderId=A)
    B->>K: PaymentCaptured(eventId=EB, orderId=B)
    K->>L: Deliver messages
    L->>DB: Update order A/B theo event ID
    A->>DB: Poll status of A only
    B->>DB: Poll status of B only
~~~

### 9.1. Cần sở hữu những gì?

- **Order fixture:** orderId và payment state của test.
- **Event:** eventId/correlationId unique.
- **Broker interaction:** topic/key phù hợp, tránh phụ thuộc order của message từ test khác.
- **Consumer group:** nếu test tự tạo consumer để quan sát broker, có thể dùng group ID riêng cho phép đọc độc lập; không vô tình chia sẻ group và offset với consumer của test khác.
- **Output:** query order/payment ledger theo orderId/eventId của scenario.

### 9.2. Dữ liệu phải commit trước khi publish

Sai về thời điểm:

~~~text
Test mở transaction chưa commit → INSERT pending order
Test publish event → Consumer ở thread khác nhận ngay
Consumer SELECT order → không thấy row
Test báo consumer lỗi
~~~

Đúng hơn:

~~~text
Create and COMMIT pending order fixture (X)
→ Publish event PaymentCaptured(E, X)
→ Await order X becomes PAID
→ Assert đúng payment E, không double effect
→ Cleanup resources owned by X/E
~~~

Producer ack từ Kafka không chứng minh consumer đã xử lý xong. Dùng polling theo **kết quả nghiệp vụ** với deadline.

~~~java
String eventId = UUID.randomUUID().toString();
String orderId = orderFixture.persistPendingAndCommit();

kafkaTemplate.send(
        "payments.captured",
        orderId,
        new PaymentCaptured(eventId, orderId)
).get(5, TimeUnit.SECONDS);

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderDbProbe.statusOf(orderId)).isEqualTo("PAID"));
~~~

Đoạn này là lõi scenario, giả định các helper, imports, serializer và Kafka/PostgreSQL Testcontainers đã được cấu hình. `eventId` trong cùng test có thể được gửi lại khi cần kiểm tra idempotency; **không dùng chung eventId giữa các test**.

### 9.3. Trường hợp message trùng cố ý

Một test idempotency cần **gửi lại cùng eventId**:

~~~java
String eventId = UUID.randomUUID().toString();

publish(new PaymentCaptured(eventId, orderId));
publish(new PaymentCaptured(eventId, orderId));

await().untilAsserted(() ->
        assertThat(paymentLedger.countByEventId(eventId)).isEqualTo(1));
~~~

Test phải có phương án chờ đủ để biết cả hai message đã có cơ hội được xử lý, tránh pass sớm sau message đầu tiên rồi consumer ghi tác động trùng ở thời điểm sau. Có thể bổ sung tín hiệu xử lý/offset hoặc cơ chế test quan sát việc hai delivery hoàn tất, tùy ứng dụng. Đây là một điểm quan trọng khi kiểm thử **idempotency bất đồng bộ**.

### 9.4. Broker dùng chung khác consumer group dùng chung

Một Kafka container per-JVM có thể được dùng chung an toàn nếu các test có chiến lược topic/group/key phù hợp. Nhưng chia sẻ cùng consumer group test để đọc record có thể khiến một consumer nhận message mà test khác mong đợi, tạo flaky test. Tách group của **test probe consumer** nếu mục tiêu là quan sát độc lập; còn group của **application listener** phải phù hợp contract đang kiểm tra, không tự ý đổi làm mất ý nghĩa bài test.

## 10. Redis, HTTP stub và object storage

### 10.1. Redis: prefix và key ownership

Với Redis dùng chung trong test, mỗi scenario nên có prefix:

~~~java
String keyPrefix = "it:" + UUID.randomUUID() + ":";
String cacheKey = keyPrefix + "order:" + orderId;
~~~

Tạo đúng key cần test và cleanup key của prefix đó. Nếu test liên quan TTL, dùng clock/timeout theo điều kiện cần quan sát; không cần xóa toàn bộ cache. Tránh `FLUSHALL` vì nó tác động đến test khác.

**Lưu ý:** nếu ứng dụng tự quyết định tên key cache dựa trên `orderId`, hãy tạo orderId riêng thay vì chỉ thêm prefix ở code test nhưng ứng dụng vẫn ghi key chung.

### 10.2. WireMock: mapping và request journal cũng là mutable state

Một WireMock server có thể dùng chung giữa các test, nhưng:

- `stubFor(...)` của test A có thể trùng hoặc ưu tiên so với mapping của test B.
- `resetAll()` ở test B có thể xóa mapping và request journal của A.
- Assertion “đã có một POST /shipments” có thể nhìn thấy request từ test khác.

Cách giảm rủi ro:

1. Dùng stub server theo test/class nếu mapping thay đổi mạnh.
2. Nếu dùng chung server, tách request qua path, header hoặc correlation ID riêng; đảm bảo mapping không chồng lấn.
3. Verify **đúng request của scenario**, ví dụ header `X-Test-Correlation-Id` theo ID test nếu client có cơ chế truyền header này.
4. Reset mapping/journal ở thời điểm không có test khác dùng server; nếu không bảo đảm được, chọn môi trường riêng hoặc serialize test.

### 10.3. Object storage và file system

Đối với S3/MinIO/local file storage:

~~~text
test-runs/<run-id>/orders/<test-id>/receipt.pdf
~~~

- Mỗi test có prefix/key riêng.
- Khi assert, đọc đúng key do test vừa ghi.
- Cleanup chỉ xóa prefix của test.
- Nếu test dùng bucket/shared root, không xóa toàn bộ bucket/root trong lúc test khác chạy.
- Có thể thêm TTL/lifecycle policy cho môi trường test, nhưng vẫn cần cleanup và quan sát đúng để tránh tích tụ chi phí.

## 11. Tách cấu hình hạ tầng khỏi fixture dữ liệu

Một kiến trúc test dễ bảo trì thường có:

~~~text
src/test/java/com/example/shop/
├── ordering/
│   ├── CreateOrderIntegrationTest.java
│   └── OrderIdempotencyIntegrationTest.java
├── payment/
│   └── PaymentCapturedConsumerIntegrationTest.java
└── support/
    ├── infrastructure/
    │   ├── PostgreSqlTestConfig.java
    │   └── KafkaTestConfig.java
    ├── fixture/
    │   ├── CatalogReferenceSeed.java
    │   ├── OrderFixture.java
    │   └── PaymentFixture.java
    └── probe/
        ├── OrderDbProbe.java
        └── PaymentLedgerProbe.java
~~~

Nên phân biệt trách nhiệm:

| Thành phần | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| Infrastructure config | Container lifecycle, datasource, topic, stub server | Tạo order/payment đặc thù của test |
| Shared reference seed | Dữ liệu ổn định, versioned, chỉ đọc | Thay đổi record theo test đang chạy |
| Scenario fixture | Request và trạng thái có ID riêng | Trả cùng mutable object cho tất cả test |
| Probe | Quan sát trạng thái theo ID/correlation | Đọc tổng dữ liệu toàn môi trường để assert |
| Test scenario | Given/When/Then, kỳ vọng nghiệp vụ | Ẩn tất cả assertion trong “magic helper” |
| Cleanup | Xóa tài nguyên thuộc test khi an toàn | Xóa toàn bảng/topic/cache của suite |

Không bắt buộc trích xuất mọi file/helper ngay từ đầu. Với test ít, viết Given/When/Then trực tiếp là đủ. Trích xuất những cơ chế thực sự lặp lại và giữ **định danh, precondition, kết quả cần assert** ở vị trí người đọc dễ thấy.

## 12. Spring TestContext, Testcontainers và shared database

### 12.1. Chia sẻ container có thể nhanh, nhưng state vẫn cần riêng

Với Testcontainers JUnit 5:

~~~java
@Testcontainers
class ExampleTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

Container `static @Container` thường được extension start trước các test của lớp và stop sau khi lớp kết thúc. Nhiều test method trong lớp dùng cùng instance, nhưng mỗi method vẫn cần fixture/ID riêng.

Với suite nhiều lớp, có thể dùng singleton per-JVM hoặc Spring-managed Testcontainers bean để giảm startup. Khi đó:

- Mỗi JVM/class loader có singleton riêng; nhiều Gradle test forks/CI jobs có thể tạo nhiều container.
- Context cache có thể giữ datasource trỏ tới container đã stop nếu lifecycle không đồng bộ.
- Chia sẻ một container dài hạn **không phải** lý do để dùng chung row mutable.
- Cần rõ ràng cách cleanup giữa các lớp, đặc biệt khi JUnit parallel execution bật.

### 12.2. Database share theo schema/tenant có thể phù hợp

Nếu chi phí container startup cao nhưng test cần trạng thái cách ly mạnh hơn ID, có thể tạo schema riêng theo nhóm hoặc test:

~~~text
it_run_A.order_test_1.orders
it_run_A.order_test_2.orders
~~~

Phải đảm bảo datasource, search_path, migrations và ORM mapping tương ứng với schema đang dùng. Đây là lựa chọn phức tạp hơn; chỉ dùng khi shared schema + ID không đáp ứng rủi ro.

### 12.3. Data cleanup không nên điều khiển context lifecycle

`@DirtiesContext` đánh dấu Spring context cần được loại khỏi cache, hữu ích khi test thực sự làm thay đổi context state. Nó không phải cách mặc định để xóa dữ liệu nghiệp vụ trong PostgreSQL. Sử dụng nó thay cho fixture cleanup sẽ làm nhiều test reload Spring context, tăng thời gian chạy mà chưa chắc xóa được state trong container được chia sẻ.

## 13. Chạy song song trong JUnit và CI

### 13.1. Môi trường có thể parallel ở nhiều cấp

- Hai method trong một lớp có thể chạy đồng thời nếu JUnit được cấu hình.
- Hai lớp có thể chạy song song trên cùng test JVM.
- Gradle có thể chạy nhiều test worker JVM với `maxParallelForks` lớn hơn một.
- Hai CI jobs có thể dùng chung một database test bên ngoài nếu cấu hình trỏ tới cùng endpoint.
- Consumer hoặc scheduler có thể chạy song song với cả luồng JUnit.

Một test “ổn trên máy mình” khi chạy tuần tự chưa đủ chứng minh độc lập.

### 13.2. Bảng kiểm xung đột

| Tài nguyên | Dấu hiệu xung đột | Giải pháp phù hợp |
| --- | --- | --- |
| Database row | Cùng primary/unique ID | ID riêng và cleanup theo ID |
| Global sequence/count | Assertion theo tổng count | Lọc theo key của scenario, tránh giả định DB trống |
| Shared product inventory | Các test cùng trừ stock | Product/warehouse/tenant fixture riêng |
| Kafka consumer group | Test này đọc message test kia | Tách group khi là test probe; correlation ID |
| Redis key | Test B xóa key của A | Prefix/ID riêng, cleanup scoped |
| WireMock mapping | `resetAll` ảnh hưởng test khác | Stub riêng hoặc serialize nhóm |
| Clock/feature flag mutable | Test thay global flag/clock | Inject config per context/test, tránh mutable singleton |
| Files/object storage | Trùng filename/key | Prefix riêng, cleanup theo owner |
| Migration/schema | Một test drop table đang có test khác dùng | Schema/container riêng, không chạy song song |

### 13.3. Khi bắt buộc dùng state toàn cục

Có những test chủ ý kiểm tra hành vi global, chẳng hạn thay đổi feature flag singleton hoặc migration schema. Khi đó lựa chọn thực tế gồm:

- Cấp môi trường/schema/container riêng.
- Chạy tuần tự những test dùng state toàn cục.
- Dùng cơ chế như JUnit Jupiter `@ResourceLock` cho các bài cùng JVM có resource lock chung, nếu phù hợp.

Resource lock chỉ đồng bộ trong phạm vi scheduler/JUnit sử dụng nó; **không tự khóa** consumer thread độc lập hoặc các worker JVM/CI jobs khác. Ưu tiên cô lập tài nguyên thực khi rủi ro vượt phạm vi JUnit.

### 13.4. Dữ liệu dùng chung giữa nhiều CI run

Không dùng dữ liệu production thật, credentials production hoặc dữ liệu cá nhân nhạy cảm làm fixture. Nếu CI nhiều job dùng cùng hệ thống test bên ngoài, namespace nên có cả run ID và test ID:

~~~text
it:<ci-run-id>:<test-id>:<resource-type>:<resource-id>
~~~

Có thể áp dụng ID run từ CI environment ở tầng fixture, nhưng phải có giá trị fallback khi chạy local. Đừng để logic assertion phụ thuộc vào một biến môi trường bí mật, hoặc log token/password khi debug.

## 14. Mẫu thiết kế fixture cho một kịch bản

Trước khi viết mã, điền các thông tin:

~~~text
Tên kịch bản:
Hành vi cần bảo vệ:
Điểm bắt đầu:
Dependency thật cần đi qua:

Dữ liệu tham chiếu dùng chung (read-only):
  - Nguồn seed/version:
  - Lý do có thể dùng chung:

Dữ liệu test tự sở hữu:
  - ID/correlation:
  - Bảng/topic/key/file:
  - Trạng thái trước khi kích hoạt:

When:
  - Hành động kích hoạt:

Then:
  - Trạng thái/contract theo ID nào:
  - Điều kiện đồng bộ hay async:
  - Timeout/polling nếu cần:

Dọn dẹp:
  - Ai sở hữu từng record:
  - Thứ tự xóa và FK:
  - Xử lý khi async chưa xong:
  - Phương án khi cleanup thất bại:

Chạy song song:
  - Những tài nguyên có thể chia sẻ:
  - Những tài nguyên phải tách riêng:
~~~

Mẫu này giúp reviewer phát hiện sớm các giả định không rõ ràng, nhất là “test sẽ chạy trên database trống”, “message đầu tiên trong topic là của tôi” hoặc “cleanup cả bảng sẽ an toàn”.

## 15. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng một user/order ID cố định cho toàn suite | Unique conflict, state leakage | ID mới cho từng test |
| Dùng `static final` với object mutable và coi là immutable | Test này đổi object test khác đọc | Immutable value object hoặc factory tạo mới |
| Query `COUNT(*)` toàn bảng để assert | Pass giả từ dữ liệu cũ | Query theo ID/correlation của test |
| Dùng chung product bị trừ stock | Các test ảnh hưởng inventory | Product/stock fixture riêng |
| Cleanup `TRUNCATE CASCADE` trong parallel suite | Xóa dữ liệu test khác | Cleanup theo owner, schema riêng |
| Coi container dùng chung đồng nghĩa fixture dùng chung | State leakage | Tách process lifecycle khỏi data lifecycle |
| Dùng `@Transactional` trên API test rồi kết luận DB đã commit | Có thể đọc dữ liệu chưa commit | Quan sát sau commit/transaction độc lập |
| Fixture chưa commit mà đã publish Kafka event | Consumer không đọc thấy record | Commit setup trước khi publish |
| Producer ack rồi assert ngay DB state | Flaky do consumer bất đồng bộ | Poll kết quả nghiệp vụ có deadline |
| Test idempotency gửi 2 message nhưng assert quá sớm | Pass trước khi bản sao thứ hai xử lý | Quan sát đủ hai delivery và kết quả cuối |
| WireMock `resetAll` khi đang có test khác | Mapping/journal bị xóa | Stub riêng hoặc serialize test |
| Redis `FLUSHALL` để dọn | Phá cache của test khác | Prefix/ID riêng và cleanup scoped |
| Không có teardown hoặc TTL | Data tích tụ qua nhiều lần chạy | Cleanup, TTL, monitor state |
| “Fix” flaky bằng retry toàn suite | Che race và data pollution | Chẩn đoán ownership, timing, isolation |

## 16. Bài tập thực hành

### Bài 1 — Nhận diện dữ liệu dùng chung

Hệ thống có các bảng:

~~~text
countries(code, name)
products(sku, name, stock_quantity)
orders(id, client_order_id, status)
order_items(order_id, sku, quantity)
outbox_events(id, aggregate_key, event_type)
~~~

**Câu hỏi:** bảng/record nào phù hợp làm reference seed dùng chung? Bảng nào phải có dữ liệu riêng từng test? Nếu test đặt đơn làm giảm `products.stock_quantity` thì điều gì thay đổi?

**Gợi ý:** `countries` có thể là shared read-only. `orders`, `order_items` và `outbox_events` phải thuộc scenario. `products` chỉ shared nếu thực tế không bị thay đổi; khi stock giảm, cần product/warehouse/tenant riêng hoặc cô lập state tồn kho.

### Bài 2 — Sửa một assertion có pass giả

Đoạn test:

~~~java
api.createOrder("ORDER-001");
assertThat(jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders",
        Integer.class)).isGreaterThan(0);
~~~

**Nhiệm vụ:** thay đổi để test chỉ pass khi API tạo đúng order của nó.

**Gợi ý:** sinh UUID cho `clientOrderId` trong chính test, truyền vào API, rồi query `WHERE client_order_id = ?` và assert bằng đúng một; kiểm tra thêm trạng thái mong đợi.

### Bài 3 — Cleanup khi chạy song song

Test A dùng `clientOrderId=A`; test B dùng `clientOrderId=B`. Hai test cùng PostgreSQL schema. `@AfterEach` của A chạy `TRUNCATE orders CASCADE`.

**Câu hỏi:** điều gì có thể xảy ra và sửa thế nào?

**Gợi ý:** A có thể xóa order B trước khi B quan sát. Xóa theo ID do mỗi test sở hữu và theo thứ tự FK, hoặc dùng schema/container riêng nếu có thay đổi toàn cục.

### Bài 4 — Message trùng có chủ đích

Một consumer cần xử lý idempotent hai message cùng `eventId=E`. Developer dùng `eventId="PAYMENT-001"` cho mọi test trong suite.

**Câu hỏi:** vừa kiểm tra được trùng message, vừa tránh test ảnh hưởng nhau bằng cách nào?

**Gợi ý:** tạo `E=UUID` **một lần trong mỗi test**, publish cùng E hai lần trong test đó; test khác tạo E khác. Query kết quả theo E, đảm bảo cả hai delivery có thể được xử lý trước assertion cuối.

### Bài 5 — Thiết kế test environment cho CI

Một suite có 120 PostgreSQL integration tests, 25 Kafka consumer tests và 15 Redis cache tests. Container startup rất tốn thời gian; nhóm muốn dùng shared Testcontainers per-JVM.

**Nhiệm vụ:** chọn những tài nguyên có thể share và những dữ liệu phải tách. Nêu ít nhất ba biện pháp tránh flaky khi chạy parallel.

**Gợi ý:** container/process và reference seed bất biến có thể dùng chung; order/payment/message/cache state theo test phải riêng. Dùng unique IDs, Kafka group/correlation, Redis prefix, cleanup theo owner và polling async; nhóm phá schema cần môi trường riêng.

## 17. Checklist trước khi chấp nhận một fixture/integration test

- [ ] Đã tách rõ dữ liệu tham chiếu bất biến, dữ liệu test sở hữu và tài nguyên hạ tầng chung.
- [ ] Có một ID hoặc correlation key riêng cho kịch bản.
- [ ] Nếu cố ý dùng lại ID trong test idempotency, ID đó vẫn khác với ID của test khác.
- [ ] Reference seed thực sự chỉ đọc, không bị trigger, inventory hoặc consumer sửa.
- [ ] Input fixture không che mất precondition quan trọng của scenario.
- [ ] Persisted fixture được commit trước khi consumer/job ở thread khác cần đọc.
- [ ] Assertion chỉ quan sát record/message/key/file thuộc kịch bản.
- [ ] Không dùng tổng count của bảng/topic chung làm bằng chứng chính.
- [ ] Cleanup chỉ tác động tài nguyên do test sở hữu.
- [ ] Thứ tự cleanup phù hợp FK và không chạy khi async writer chưa kết thúc.
- [ ] Nếu dùng transaction test, đã hiểu nó có thật sự rollback thao tác đang kiểm tra không.
- [ ] Spring context và Testcontainers sống đủ lâu, state vẫn cô lập ở mức test.
- [ ] Khi bật parallel execution, không có shared mutable fixture hoặc reset toàn cục.
- [ ] Kafka topic/offset/group, Redis keys và WireMock mappings được cô lập theo nhu cầu.
- [ ] Có log/correlation đủ để chẩn đoán khi cleanup hoặc assertion fail.
- [ ] CI có timeout và báo cáo phân biệt lỗi fixture, readiness, transaction và nghiệp vụ.

## 18. Tổng kết

**Dữ liệu dùng chung chỉ an toàn khi ý nghĩa và trạng thái của nó ổn định đối với mọi test.** Dữ liệu do một kịch bản tạo hoặc thay đổi phải có định danh, thời điểm commit, đường quan sát và cơ chế cleanup thuộc riêng kịch bản đó.

Bạn có thể chia sẻ một container PostgreSQL, Kafka hay Redis để tiết kiệm thời gian khởi động, nhưng không vì thế mà chia sẻ những row, event ID, consumer offset, cache key hoặc request journal có thể bị thay đổi bởi các test độc lập.

Khi tách rõ *shared reference seed*, *test-owned fixture* và *infrastructure lifecycle*, JUnit, Spring TestContext và Testcontainers có thể kiểm tra các tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài một cách lặp lại được, có khả năng chạy song song và đáng tin cậy trong CI.
