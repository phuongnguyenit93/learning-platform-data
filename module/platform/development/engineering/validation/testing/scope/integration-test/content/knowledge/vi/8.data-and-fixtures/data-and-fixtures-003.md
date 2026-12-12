# Dữ liệu có quan hệ, khóa ngoại và thứ tự khởi tạo

> **Chương:** Dữ liệu và fixture  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Ví dụ sử dụng Java, JUnit Jupiter, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xây dựng bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Đọc sơ đồ quan hệ để xác định **bảng cha**, **bảng con**, khóa chính (PK), khóa ngoại (FK), ràng buộc duy nhất và ràng buộc dữ liệu.
2. Suy ra thứ tự dựng fixture từ **đồ thị phụ thuộc**, thay vì dựa vào thói quen hoặc thứ tự chạy test.
3. Thiết kế fixture có quan hệ nhiều bảng, tạo ID riêng từng test, tránh bản ghi mồ côi và dữ liệu gây va chạm khi chạy song song.
4. Viết kiểm thử JUnit/Spring Boot sử dụng PostgreSQL thật qua Testcontainers, tạo tiền điều kiện bằng JDBC, gọi API và assert kết quả sau transaction.
5. Lựa chọn chiến lược cleanup theo thứ tự ngược, rollback hoặc schema/container riêng; nhận biết giới hạn của `@Transactional` khi request hoặc consumer chạy ngoài transaction của test.
6. Thiết kế tình huống lỗi FK, unique constraint, race condition và messaging để phát hiện lỗi tích hợp có ý nghĩa, đồng thời hạn chế flaky test trên CI.

## 2. Vì sao dữ liệu có quan hệ khó hơn fixture đơn bảng?

Với unit test, có thể dựng một `Order` trong bộ nhớ mà không cần customer hoặc product thực. Trong integration test dùng PostgreSQL thật, nếu bảng `orders.customer_id` tham chiếu tới `customers.id`, một order mới phải tuân thủ FK tại thời điểm database kiểm tra ràng buộc. Tương tự, `order_items.order_id` phải chỉ tới order tồn tại và `order_items.product_id` phải chỉ tới sản phẩm hợp lệ.

Một fixture chỉ tạo `orders` với UUID bất kỳ sẽ thất bại do FK, ngay cả khi service tạo đơn hoạt động đúng. Ngược lại, nếu test bật chế độ bỏ qua FK hoặc dùng cơ sở dữ liệu giả khác production, nó có thể PASS nhưng bỏ sót lỗi schema, transaction hay thứ tự ghi.

Đối với module kiểm thử tích hợp, fixture cần phục vụ hai mục tiêu cùng lúc:

- **Đúng nghĩa nghiệp vụ:** có một khách hàng thực, sản phẩm thực và tồn kho đúng trạng thái để request xử lý tình huống mong muốn.
- **Đúng ràng buộc dữ liệu:** mọi PK/FK, unique constraint, check constraint và thứ tự thao tác đều hợp lệ trong database thật.

Một bộ fixture tốt cũng không được vô tình thay đổi dữ liệu của test khác hoặc làm test phụ thuộc kết quả từ lần chạy trước.

## 3. Hiểu đồ thị phụ thuộc trước khi viết SQL

Giả sử hệ thống bán hàng có các quan hệ sau:

```mermaid
flowchart TD
    C["customers (id PK)"] -->|"orders.customer_id FK"| O["orders (id PK)"]
    P["products (id PK)"] -->|"inventory.product_id FK"| I["inventory (product_id PK)"]
    O -->|"order_items.order_id FK"| L["order_items (id PK)"]
    P -->|"order_items.product_id FK"| L
    O -->|"outbox_events.order_id FK"| E["outbox_events (id PK)"]
```

**Quy ước:** mũi tên đi từ bản ghi **cha được tham chiếu** đến bản ghi **con chứa FK**. Với một đồ thị không có chu trình, ta có thể tìm **thứ tự topo (topological order)** để insert dữ liệu cha trước dữ liệu con.

| Bảng | PK | FK | Phải có sẵn trước khi insert |
|---|---|---|---|
| `customers` | `id` | Không | Không có bảng cha |
| `products` | `id` | Không | Không có bảng cha |
| `inventory` | `product_id` | `product_id → products.id` | Product |
| `orders` | `id` | `customer_id → customers.id` | Customer |
| `order_items` | `id` | `order_id → orders.id`; `product_id → products.id` | Order và Product |
| `outbox_events` | `id` | `order_id → orders.id` | Order |

Các đường phụ thuộc độc lập cho phép có **nhiều thứ tự hợp lệ**. Ví dụ `customers` có thể tạo trước hoặc sau `products`. Nhưng `orders` không thể tham chiếu customer chưa được insert nếu FK kiểm tra tức thì; `order_items` không thể insert trước cả order lẫn product.

### 3.1. Thứ tự dựng fixture mẫu

Khi muốn chuẩn bị sẵn một đơn đầy đủ để kiểm tra luồng consumer hoặc truy vấn báo cáo:

1. Tạo `customers` và `products`.
2. Tạo `inventory` cho product.
3. Tạo `orders` tham chiếu customer.
4. Tạo `order_items` tham chiếu order và product.
5. Tạo `outbox_events` tham chiếu order **nếu mục tiêu Given cần một event đã lưu**.

Khi muốn **kiểm tra chính API tạo đơn**, chỉ seed `customers`, `products` và `inventory`. Để endpoint/service sản xuất `orders`, `order_items` và outbox; sau đó test mới quan sát các bản ghi được tạo. Nếu seed sẵn chính order mà test muốn kiểm chứng, assertion “order tồn tại” có thể PASS ngay cả khi API không làm gì.

### 3.2. Thứ tự xóa thông thường

Trong schema trên, nếu không có `ON DELETE CASCADE`, cleanup nên thực hiện theo thứ tự **con trước, cha sau**:

1. Xóa `outbox_events` và `order_items` thuộc order của test.
2. Xóa `orders` thuộc test.
3. Xóa `inventory` thuộc product của test.
4. Xóa `products` và `customers` thuộc test.

```mermaid
flowchart LR
    E[Outbox event] --> O[Order]
    L[Order item] --> O
    O --> C[Customer]
    L --> P[Product]
    I[Inventory] --> P
```

Sơ đồ thứ hai diễn tả **phụ thuộc khi xóa**, không phải một chuỗi tuần tự duy nhất. Ví dụ xóa `inventory` và `outbox_events` có thể thực hiện theo nhiều thứ tự, miễn không xóa parent trong khi vẫn còn child tham chiếu.

## 4. Schema PostgreSQL minh họa

Để lý giải đầy đủ các tình huống, giả sử ứng dụng Spring Boot có migration tạo schema sau:

```sql
create table customers (
    id uuid primary key,
    email varchar(255) not null unique
);

create table products (
    id uuid primary key,
    sku varchar(100) not null unique
);

create table inventory (
    product_id uuid primary key references products(id),
    available integer not null check (available >= 0)
);

create table orders (
    id uuid primary key,
    customer_id uuid not null references customers(id),
    request_key varchar(120) not null unique,
    status varchar(40) not null
);

create table order_items (
    id uuid primary key,
    order_id uuid not null references orders(id),
    product_id uuid not null references products(id),
    quantity integer not null check (quantity > 0)
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);
```

Các câu lệnh trên minh họa **một hợp đồng dữ liệu** để thực hành, không phải schema của repository hiện có. Ở dự án thực tế phải đọc migration và hợp đồng service đang áp dụng khi xây dựng fixture.

Ví dụ ràng buộc quan trọng:

- `orders.customer_id` bắt buộc trỏ đến một customer tồn tại.
- `inventory.product_id` vừa là PK vừa là FK: mỗi sản phẩm tối đa một row tồn kho.
- `order_items.order_id` và `order_items.product_id` bảo vệ tính hợp lệ của quan hệ.
- `orders.request_key` duy nhất giúp chống tạo đơn trùng ở mức database, bổ sung cho logic idempotency.
- `quantity > 0` và `available >= 0` là các bất biến có thể kiểm tra bằng database thật.

**Lưu ý:** với ví dụ này, không có FK `outbox_events` trực tiếp tới Payment Service. Một outbox row chỉ chứng minh sự kiện được lưu trong PostgreSQL, chưa chứng minh producer đã gửi lên Kafka hay consumer đã xử lý.

## 5. Một fixture tốt cần chứa gì?

Một fixture có quan hệ không chỉ là danh sách `INSERT`. Nó nên có:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Định danh thuộc test | Không va chạm khi CI chạy lại/song song | UUID và email/SKU có hậu tố ngẫu nhiên |
| Dữ liệu parent | Đáp ứng FK, mô tả Given | Customer tồn tại, product có SKU |
| Dữ liệu child | Tạo trạng thái có quan hệ cần kiểm chứng | Inventory của product, order item của order |
| Kết quả trả về | Cho phép test sử dụng ID chính xác | `customerId`, `productId`, `requestKey` |
| Ranh giới transaction | Seed nguyên tử khi cần | TransactionTemplate bao thao tác seed nhiều bảng |
| Cleanup theo ownership | Chỉ xóa dữ liệu do test tạo | Xóa theo request key, product ID, customer ID |
| Không che assertion | Test tự quyết định PASS/FAIL | Fixture không tự assert `201` hoặc đổi expected value |

**Ưu tiên fixture nhỏ nhất phục vụ tình huống.** Nếu test API tạo đơn chỉ cần customer và product có tồn kho, không seed thêm payment, shipment hoặc notification. Dữ liệu thừa làm quá trình chuẩn bị và cleanup phức tạp, đồng thời tăng khả năng va chạm với background worker.

### 5.1. Khóa duy nhất và ID sinh ở đâu?

Nếu schema cho phép client tạo UUID, fixture có thể sinh bằng `UUID.randomUUID()` rồi insert. Nếu database sinh ID (`identity`, `serial`, default `gen_random_uuid()`), lấy ID thực qua `INSERT ... RETURNING id` hoặc `GeneratedKeyHolder`, không tự giả định `id = 1` hay `max(id)+1`. Cách `max(id)+1` đặc biệt nguy hiểm khi nhiều test insert song song.

Hãy phân biệt:

- **ID kỹ thuật:** khóa chính trong database, phục vụ FK.
- **Khóa nghiệp vụ:** email/SKU/request key có quy tắc duy nhất, phục vụ tra cứu và idempotency.
- **Correlation ID:** giúp truy vết request và event qua các thành phần.

Không dùng một khóa cố định như `test@example.com` hay `BOOK-1` trên mọi test chạy song song, trừ khi dataset dùng chung được quản lý bất biến và các test chỉ đọc nó.

## 6. Viết fixture JDBC theo quan hệ cha–con

Ví dụ dưới đây là helper thuộc `src/test/java`. Nó dùng `JdbcTemplate` và schema vừa mô tả. Kiểu `Given` trả về những khóa do test sở hữu, giúp test không phải truy vấn dữ liệu tùy tiện:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderFixture {
    private final JdbcTemplate jdbc;

    public OrderFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Given(
            UUID customerId,
            UUID productId,
            String requestKey) {}

    public Given givenCustomerAndProductWithStock(int stock) {
        UUID customerId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();
        String requestKey = "it-" + UUID.randomUUID();

        // Parent: không có FK tới bảng khác.
        jdbc.update(
            "insert into customers(id, email) values (?, ?)",
            customerId, "customer-" + customerId + "@example.test");
        jdbc.update(
            "insert into products(id, sku) values (?, ?)",
            productId, "sku-" + productId);

        // Child: inventory tham chiếu product đã tồn tại.
        jdbc.update(
            "insert into inventory(product_id, available) values (?, ?)",
            productId, stock);

        return new Given(customerId, productId, requestKey);
    }

    // Cleanup dành cho schema minh họa, khi publisher/consumer đã cô lập.
    public void cleanup(Given given) {
        // Xóa các child của order trước, dùng đúng request key của test.
        jdbc.update(
            "delete from outbox_events where order_id in " +
            "(select id from orders where request_key = ?)",
            given.requestKey());
        jdbc.update(
            "delete from order_items where order_id in " +
            "(select id from orders where request_key = ?)",
            given.requestKey());
        jdbc.update(
            "delete from orders where request_key = ?",
            given.requestKey());

        // Sau khi không còn order_items tham chiếu product.
        jdbc.update(
            "delete from inventory where product_id = ?",
            given.productId());
        jdbc.update(
            "delete from products where id = ?",
            given.productId());
        jdbc.update(
            "delete from customers where id = ?",
            given.customerId());
    }
}
```

Fixture có hai phương thức tách biệt: `givenCustomerAndProductWithStock` chỉ dựng **Given**, còn `cleanup` chỉ dọn dữ liệu sở hữu. Endpoint tạo order và các assertion vẫn thuộc test case.

### 6.1. Vì sao cần transaction cho fixture nhiều bảng?

Nếu lệnh insert customer thành công nhưng insert product hoặc inventory thất bại, một fixture không bọc transaction có thể để lại bản ghi nền một phần. Spring cung cấp `TransactionTemplate` để đặt cả nhóm thao tác trong một transaction:

```java
// txManager là PlatformTransactionManager do Spring cung cấp.
TransactionTemplate tx = new TransactionTemplate(txManager);

OrderFixture.Given given = tx.execute(
    status -> fixture.givenCustomerAndProductWithStock(5));
```

Khi lỗi trong `givenCustomerAndProductWithStock` ném exception và transaction dùng cấu hình rollback phù hợp, các insert thuộc transaction này được rollback cùng nhau. Tương tự, có thể chạy `cleanup` trong một `TransactionTemplate` để tránh xóa dở nhiều bảng.

**Điểm phân biệt:** transaction dùng để **seed fixture** có thể commit trước khi gửi request, còn test API→database cần quan sát commit thật của service. Không nên gắn `@Transactional` lên cả test rồi dựa vào rollback cuối test khi mục tiêu là chứng minh dữ liệu sản xuất đã commit.

## 7. Integration test API → service → PostgreSQL bằng Testcontainers

### 7.1. Ranh giới của ví dụ

Giả định ứng dụng Spring Boot có:

1. `POST /orders` nhận JSON `customerId`, `productId`, `quantity`, `requestKey`.
2. Với tồn kho đủ và customer/product hợp lệ, service tạo một order `PENDING_PAYMENT`, một order item, giảm tồn kho và ghi `OrderCreated` vào outbox **cùng transaction**.
3. HTTP trả `201` với `orderId` là UUID và `status = PENDING_PAYMENT`.
4. Outbox publisher được tạm tắt trong test API–database bằng **một cơ chế cấu hình có thật của ứng dụng**. Test producer/broker/consumer chạy riêng với Kafka Testcontainers.

Các thành phần production, endpoint, response và migration trong ví dụ là **giả định để giảng giải**; cần điều chỉnh theo dự án thực tế. Bài test không thể chạy độc lập nếu chưa có Spring Boot application và schema tương ứng.

### 7.2. Cấu hình Testcontainers trong Spring TestContext

Với Spring Boot 3.1+ (dòng 3.x) và dependency `spring-boot-testcontainers`, sử dụng container bean thuộc vòng đời context:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class IntegrationDatabaseConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
```

`@ServiceConnection` cho phép Spring Boot lấy thông tin datasource từ container thay vì hard-code host port. Container bean được quản lý theo context; việc sử dụng context cache vẫn đòi hỏi **cô lập dữ liệu** giữa các bài test.

### 7.3. Test case giữ Given–When–Then hiển thị rõ

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@AutoConfigureMockMvc
@Import(IntegrationDatabaseConfig.class)
class CreateOrderRelationsIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired PlatformTransactionManager transactionManager;

    private OrderFixture.Given given;

    @AfterEach
    void cleanOwnedData() {
        if (given != null) {
            new TransactionTemplate(transactionManager).executeWithoutResult(
                status -> new OrderFixture(jdbc).cleanup(given));
        }
    }

    @Test
    void createsOrderWithValidForeignKeysAndOneItem() throws Exception {
        OrderFixture fixture = new OrderFixture(jdbc);
        TransactionTemplate tx = new TransactionTemplate(transactionManager);

        // Given: cha trước con, fixture được commit trước request.
        given = tx.execute(
            status -> fixture.givenCustomerAndProductWithStock(5));

        // When: đi qua Spring MVC và service, không gọi repository tạo order.
        String body = """
            {"customerId":"%s","productId":"%s",
             "quantity":2,"requestKey":"%s"}
            """.formatted(
                given.customerId(), given.productId(), given.requestKey());

        var result = mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        String orderIdText = json.readTree(
            result.getResponse().getContentAsString()
        ).path("orderId").asText();
        UUID orderId = UUID.fromString(orderIdText);

        // Then: quan sát kết quả đã lưu từ JDBC sau request.
        Integer orderRows = jdbc.queryForObject(
            "select count(*) from orders " +
            "where id = ? and customer_id = ? and request_key = ? " +
            "and status = 'PENDING_PAYMENT'",
            Integer.class, orderId, given.customerId(), given.requestKey());
        assertThat(orderRows).isEqualTo(1);

        Integer itemRows = jdbc.queryForObject(
            "select count(*) from order_items " +
            "where order_id = ? and product_id = ? and quantity = 2",
            Integer.class, orderId, given.productId());
        assertThat(itemRows).isEqualTo(1);

        Integer stock = jdbc.queryForObject(
            "select available from inventory where product_id = ?",
            Integer.class, given.productId());
        assertThat(stock).isEqualTo(3);

        Integer outboxRows = jdbc.queryForObject(
            "select count(*) from outbox_events " +
            "where order_id = ? and event_type = 'OrderCreated'",
            Integer.class, orderId);
        assertThat(outboxRows).isEqualTo(1);
    }
}
```

Test này xác minh **ràng buộc FK thật, persistence, tồn kho và outbox** trong ranh giới API→service→PostgreSQL. `MockMvc` chạy Spring MVC không cần mở HTTP socket; test chưa xác minh giao event qua Kafka hay xử lý payment ở downstream.

**Lưu ý về cấu hình:** nếu ứng dụng có scheduler/publisher làm thay đổi outbox, cần cô lập nó bằng cấu hình thực hoặc điều chỉnh oracle để không assert trên row có thể bị worker xóa. Nếu hệ thống dùng `ON DELETE CASCADE`, strategy cleanup có thể khác nhưng vẫn phải tránh xóa dữ liệu ngoài test.

## 8. Tránh dữ liệu mồ côi, thứ tự sai và trạng thái dở dang

### 8.1. Sai thứ tự insert

```sql
-- Sai nếu FK kiểm tra ngay và customer chưa tồn tại.
insert into orders(id, customer_id, request_key, status)
values (
    '11111111-1111-1111-1111-111111111111',
    '22222222-2222-2222-2222-222222222222',
    'example-key',
    'PENDING_PAYMENT'
);
```

PostgreSQL thông thường sẽ từ chối với SQLSTATE `23503` (foreign key violation), vì `customer_id` không tham chiếu một customer có thật. Khi test muốn kiểm chứng database bảo vệ FK, **đây chính là hành vi mong đợi**; khi seed happy path, đây là lỗi fixture.

### 8.2. Sai thứ tự cleanup

```sql
-- Sai với FK không có ON DELETE CASCADE nếu order_items còn tham chiếu.
delete from orders where id = :orderId;
```

Hãy xóa `order_items` và `outbox_events` thuộc order trước, rồi mới xóa order. Xóa parent quá sớm sẽ gặp FK violation. Không giải quyết bằng việc vô hiệu FK trên toàn database để cleanup, vì điều đó làm mất chính ràng buộc mà integration test cần xác minh.

### 8.3. Dữ liệu đã tạo được dùng làm bằng chứng sai

Một lỗi phổ biến khác là fixture **tự insert order** cho bài test tạo order, sau đó test chỉ kiểm tra `count(orders) = 1`. Test có thể PASS dù API không tạo gì. Chỉ chuẩn bị **dữ liệu tiền điều kiện**; những row mà chức năng phải tạo cần đến từ When.

### 8.4. Dữ liệu từ test khác gây nhiễu

```sql
-- Dễ sai khi database được chia sẻ giữa test.
select count(*) from orders;

-- Tốt hơn: giới hạn về dữ liệu do test sở hữu.
select count(*) from orders where request_key = :requestKey;
```

Ngay cả khi mỗi test dùng một container riêng, truy vấn theo khóa vẫn rõ ý nghĩa hơn và ít phụ thuộc giả định về môi trường. Với test song song dùng chung database, unique key và cleanup theo owner gần như bắt buộc.

## 9. Nhiều parent, quan hệ nhiều–nhiều và fixture builder

Một order item có **hai FK**: `order_id` và `product_id`. Tạo order trước nhưng chưa tạo product vẫn sai. Trong quan hệ nhiều–nhiều, bảng liên kết (`enrollments(student_id, course_id)`) phải insert sau cả `students` lẫn `courses`.

Một fixture builder hữu ích khi test cần nhiều biến thể:

```java
// Phác thảo API helper, không phải lớp đã triển khai sẵn.
var productA = products.givenProductWithStock(5);
var productB = products.givenProductWithStock(8);
var customer = customers.givenCustomer();

var order = orders.givenExistingOrder(customer.id());
items.givenItem(order.id(), productA.id(), 2);
items.givenItem(order.id(), productB.id(), 1);
```

Viết helper theo **đối tượng và quan hệ thật**, trả lại ID để test kiểm soát. Đừng thiết kế `givenEverything()` âm thầm tạo thêm payment/shipment hoặc ghi message không được nêu trong tình huống.

| Kiểu fixture | Phù hợp khi | Rủi ro cần tránh |
|---|---|---|
| SQL tường minh tại test | Một kịch bản ngắn, ít bảng | Lặp SQL và thiếu cleanup khi số case tăng |
| Helper `givenX(...)` | Quan hệ lặp lại giữa nhiều test | Tự động seed quá nhiều dữ liệu ẩn |
| Builder với default rõ | Nhiều biến thể dữ liệu | Default nghiệp vụ quan trọng bị che khuất |
| `@Sql` script | Reference dataset cố định, dễ đọc | ID/email cố định gây xung đột ở test song song |
| Test fixtures module chia sẻ | Nhiều module dùng cùng schema | Phụ thuộc rộng, versioning khó và thay đổi đột ngột |

Nếu một bản ghi cha dùng chung và **bất biến** (ví dụ bảng `currencies` chỉ đọc), có thể seed qua migration/reference data. Không nên để các test cùng cập nhật cùng customer hoặc product rồi kỳ vọng chạy song song độc lập.

## 10. Chu trình FK, khóa ngoại trì hoãn và quan hệ tự tham chiếu

Không phải schema nào cũng là đồ thị không chu trình.

### 10.1. Quan hệ tự tham chiếu

`employees(manager_id references employees.id)` có thể tạo bằng cách insert manager trước, nhân viên sau. Nếu `manager_id` cho phép NULL, có thể insert root trước rồi mới insert node phụ thuộc.

### 10.2. Hai bảng tham chiếu lẫn nhau

Giả sử A tham chiếu B và B lại tham chiếu A bằng FK `NOT NULL`. Khi cả hai FK kiểm tra ngay, không có thứ tự insert đơn giản nào thỏa mãn. Các hướng giải quyết cần được quyết định ở **thiết kế schema**, chẳng hạn:

1. Thay đổi mô hình để bỏ phụ thuộc vòng không cần thiết.
2. Dùng FK nullable ở một phía, insert theo hai bước rồi update quan hệ; chỉ khi ngữ nghĩa nghiệp vụ cho phép.
3. Dùng ràng buộc PostgreSQL `DEFERRABLE` cho FK phù hợp và thao tác trong cùng transaction; việc kiểm tra FK có thể trì hoãn đến commit.

Ví dụ khái niệm:

```sql
-- Constraint phải được tạo DEFERRABLE trong migration.
begin;
set constraints all deferred;

-- Insert các hàng tham chiếu nhau trong cùng transaction.
-- Tại COMMIT PostgreSQL kiểm tra toàn bộ FK đã trì hoãn.
commit;
```

`SET CONSTRAINTS` không làm một FK `NOT DEFERRABLE` tự nhiên trở thành deferrable, và không trì hoãn kiểm tra `NOT NULL` thông thường. Chỉ dùng kỹ thuật này khi schema và yêu cầu nghiệp vụ thực sự cần; tránh làm fixture phức tạp để bù cho thiết kế dữ liệu bất hợp lý.

## 11. Transaction và vòng đời fixture trong Spring TestContext

### 11.1. Rollback của test khác commit của ứng dụng

Spring hỗ trợ `@Transactional` trên một số test, giúp rollback thao tác tham gia transaction do test quản lý. Nhưng với integration test:

- Test gọi `MockMvc` trong cùng process có thể chia sẻ thread/transaction tùy cách Spring được cấu hình; kết quả cần được hiểu theo propagation.
- Test dùng `RANDOM_PORT` gọi HTTP server thật sẽ chạy request trong thread khác; transaction của test không tự rollback transaction của server.
- Consumer Kafka hoặc xử lý `@Async` cũng có thread/process và transaction riêng; rollback test không thu hồi message đã được gửi hay side effect đã commit.
- Nếu cần xác minh hành vi **sau commit** (`@TransactionalEventListener(AFTER_COMMIT)`, outbox publisher), không nên giữ toàn bộ request trong transaction rollback của test.

Đặt fixture trong transaction đã **commit trước When** khi mục tiêu là kiểm chứng service đọc dữ liệu thực, rồi dùng một query/transaction độc lập để quan sát trạng thái cuối. Với test cần kiểm chứng atomicity, thiết kế tình huống lỗi và assert cả điều tồn tại lẫn điều **không được tồn tại** sau transaction.

### 11.2. Seed phải atomic, nhưng cleanup cần theo ownership

`TransactionTemplate` giúp seed hoặc dọn nhiều bảng nguyên tử. Tuy nhiên rollback và cleanup không giải quyết được mọi rủi ro:

- Nếu publisher đã gửi event ra Kafka, xóa outbox row không xóa message trên broker.
- Nếu service khác đã tạo payment tham chiếu order, cleanup order ở database test có thể gặp FK khác hoặc tạo trạng thái sai.
- Nếu hai test dùng chung product/stock, xóa product của một test có thể gây hỏng test kia.
- Nếu process test bị kill trước `@AfterEach`, cleanup thủ công có thể không chạy.

Vì vậy, chọn chiến lược theo **mức độ cô lập và độ bền side effect**:

| Chiến lược | Ưu điểm | Giới hạn |
|---|---|---|
| Rollback test-managed transaction | Nhanh cho repository test trong cùng transaction | Không rollback giao dịch ở thread/process khác |
| Cleanup SQL có khóa sở hữu | Dùng lại container, minh bạch dữ liệu được xóa | Cần bảo trì khi FK/schema thay đổi; không tự chạy nếu process chết |
| Schema/database riêng cho test | Tách dữ liệu tốt, ít va chạm | Tốn chi phí tạo/migration; cần cấu hình kết nối riêng |
| Container riêng theo lớp/suite | Cô lập dependency mạnh hơn | Chậm hơn, tiêu thụ RAM/CPU, có thể khó scale CI |
| Reference data bất biến | Seed một lần, dễ dùng lại | Không được sửa/xóa từ các test chạy song song |

## 12. Kiểm thử lỗi khóa ngoại và ràng buộc bằng PostgreSQL thật

Một số rủi ro chỉ xuất hiện khi dùng database có cùng cơ chế FK/constraint như production. Ví dụ SQLSTATE PostgreSQL:

| Mã | Ý nghĩa thường gặp | Tình huống kiểm chứng |
|---|---|---|
| `23503` | Foreign key violation | Insert order với customer không tồn tại |
| `23505` | Unique violation | Hai request cùng `request_key` |
| `23514` | Check violation | Insert `quantity = 0` hoặc `available < 0` |
| `23502` | Not-null violation | Thiếu `customer_id` |

Ví dụ unit test dùng mock `OrderRepository` không thể chứng minh DB thật cưỡng chế các ràng buộc này. Một repository integration test có thể thực hiện lệnh insert sai một cách **có chủ đích** và assert exception/SQLSTATE tương ứng.

```java
// Ví dụ rút gọn trong một test tích hợp JDBC.
UUID missingCustomer = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
String requestKey = "invalid-fk-" + UUID.randomUUID();

assertThatThrownBy(() -> jdbc.update(
    "insert into orders(id, customer_id, request_key, status) " +
    "values (?, ?, ?, ?)",
    orderId, missingCustomer, requestKey, "PENDING_PAYMENT"))
    .isInstanceOf(DataIntegrityViolationException.class);
```

Các import `assertThatThrownBy` (AssertJ) và `DataIntegrityViolationException` (Spring) cần có trong lớp test tương ứng. Nếu dùng JDBC driver hoặc exception translator khác, kiểu exception có thể khác; muốn phân biệt FK với unique, kiểm tra nguyên nhân SQLSTATE `23503` thay vì chỉ assert “có lỗi”. Đặt tình huống vi phạm ràng buộc trong transaction/test riêng để lỗi không làm transaction của test khác bị đánh dấu rollback-only.

### 12.1. Cạnh tranh và isolation level

Khi hai request cùng giảm tồn kho, chỉ thứ tự seed đúng là chưa đủ. Nếu service đọc `available = 1` rồi cả hai cùng trừ 1 mà không có lock/atomic update phù hợp, có thể bán quá tồn. Thiết kế test cho hai client chạy đồng thời với **dữ liệu thuộc riêng tình huống**, sau đó assert:

- Tồn kho cuối cùng không âm.
- Tổng số lượng của các đơn đã commit không vượt số lượng ban đầu.
- Không có hai đơn cho cùng idempotency key nếu hợp đồng yêu cầu duy nhất.
- Mỗi order item tham chiếu tới order và product còn hợp lệ.

Đừng cố dự đoán request nào thắng nếu business rule chỉ quy định bất biến cuối cùng. `CountDownLatch` hoặc barrier có thể giúp tạo chồng lấn, nhưng không đảm bảo tái hiện mọi interleaving; cần phối hợp constraint, transaction/isolation phù hợp và test lặp có kiểm soát.

## 13. Messaging và fixture dữ liệu quan hệ

Với luồng `OrderCreated` → Kafka → `PaymentService`, cần phân biệt cách tạo Given theo mục tiêu:

| Mục tiêu test | Fixture chuẩn bị | Khi nào quan sát |
|---|---|---|
| API tạo order | Customer, product, inventory | Sau request, kiểm tra order/items/outbox đã commit |
| Outbox publisher | Order và outbox row hợp lệ theo FK | Sau publisher chạy, consumer test đọc event |
| Payment consumer | Order reference và event `OrderCreated` được publish có `eventId` riêng | Sau consumer xử lý, query payment database |
| Consumer nhận trùng | Event có cùng `eventId` gửi hai lần | Kiểm tra chỉ một hiệu ứng payment nghiệp vụ |

Với message bất đồng bộ, đừng chỉ `Thread.sleep(5000)`. Dùng điều kiện chờ có timeout (ví dụ Awaitility) và correlation ID:

```java
// Pseudocode: helper eventProbe thuộc dự án, không phải API Kafka mặc định.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var payment = paymentProbe.findByOrderId(orderId);
    assertThat(payment.status()).isEqualTo("PENDING");
});
```

Trong các test chỉ kiểm chứng PostgreSQL, cô lập broker/publisher bằng cấu hình có thật, không để kết nối mạng bên ngoài làm test phụ thuộc môi trường. Trong test messaging, dùng Testcontainers broker thật, subscription/group/offset có kiểm soát và cleanup phù hợp. Một payment được ghi từ consumer không tự bị rollback theo transaction của fixture tạo order.

## 14. Các lỗi fixture dễ gặp trong CI và cách phòng tránh

| Lỗi | Nguyên nhân gốc | Hướng xử lý |
|---|---|---|
| `foreign key violation` khi seed | Insert child trước parent hoặc ID sai | Vẽ đồ thị FK, insert theo thứ tự topo |
| Xóa order báo FK violation | Còn `order_items` hoặc outbox tham chiếu | Cleanup child trước parent, dựa vào schema thật |
| `unique violation` chỉ xảy ra khi chạy lại | Dùng email, SKU, request key cố định | Sinh ID/key mới hoặc reset schema riêng |
| Test PASS vì row có sẵn | Fixture seed chính kết quả cần quan sát | Chỉ seed Given, để When tạo kết quả |
| `@Transactional` test PASS dù chưa commit | Đọc trong cùng transaction, rollback cuối test | Quan sát sau commit từ transaction độc lập |
| Test song song tranh inventory | Cùng product/stock được nhiều test cập nhật | Data per test hoặc schema/container cô lập |
| Cleanup làm test khác fail | `TRUNCATE` hoặc `deleteAll()` trên database dùng chung | Cleanup theo owner và đúng FK |
| Kafka nhận event cũ | Topic/group/offset hoặc correlation ID dùng chung | Tách group, lọc theo event ID, quản lý offset |
| Test dùng H2 PASS nhưng PostgreSQL FAIL | Dialect, FK/DDL, isolation hoặc migration khác | Testcontainers với engine PostgreSQL thật |
| Fixture quá phức tạp và khó đọc | Một helper tạo nhiều bảng không thuộc phạm vi | Helper nhỏ, trả về ID, ghi Given rõ tại test |

### 14.1. Checklist trước khi merge

- [ ] Sơ đồ FK đã rõ: parent, child, nullable, unique, cascade/deferrable theo migration thật.
- [ ] Fixture insert parent trước child và không seed row mà hành vi đang được kiểm chứng phải tạo.
- [ ] Mọi test có ID, request key và correlation ID riêng; không phụ thuộc thứ tự test.
- [ ] Fixture seed trong transaction có commit rõ khi API cần đọc dữ liệu từ transaction khác.
- [ ] Assertion đọc từ database thật theo khóa sở hữu của test, kiểm tra cả row được tạo và trạng thái không được xuất hiện.
- [ ] Cleanup xóa child trước parent hoặc dùng cơ chế cô lập được xác định; không đụng dữ liệu của test khác.
- [ ] Test đồng thời không chia sẻ trạng thái có thể sửa; test failure cleanup không gây sai lệch các test khác.
- [ ] Broker/outbox được đưa vào đúng ranh giới; có event ID, polling có timeout và cách quan sát side effect cuối.
- [ ] CI dùng PostgreSQL Testcontainers và migration thực, cấu hình image/container có phiên bản ổn định.

## 15. Bài tập thực hành

**Bối cảnh:** Một ứng dụng quản lý khóa học có các bảng:

```text
users(id PK, email UNIQUE)
courses(id PK, code UNIQUE)
enrollments(id PK, user_id FK → users.id, course_id FK → courses.id,
            UNIQUE(user_id, course_id))
payments(id PK, enrollment_id FK → enrollments.id, amount)
receipts(id PK, payment_id FK → payments.id)
```

Yêu cầu: Viết một integration test cho API `POST /enrollments` thực hiện đăng ký khóa học, sau đó tạo payment. Người học tự:

1. Vẽ đồ thị parent–child.
2. Chỉ rõ dữ liệu cần seed **trước request** nếu API là nơi tạo enrollment/payment.
3. Chọn ID và email/code duy nhất cho test.
4. Viết thứ tự cleanup khi một payment có receipt.
5. Đề xuất assertion cho trường hợp user đăng ký lại cùng course.

**Đáp án định hướng:**

- Seed `users` và `courses` trước. Không seed `enrollments` hoặc `payments` nếu chính API phải tạo chúng.
- Với test mà API đã tạo enrollment/payment/receipt, cleanup theo thứ tự: `receipts` → `payments` → `enrollments` → `courses`/`users`.
- Unique `(user_id, course_id)` ngăn hai enrollment trùng; hợp đồng API cần xác định gửi lại là trả cùng enrollment hay báo conflict.
- Với trường hợp thiếu course, assert lỗi đúng hợp đồng và **không có enrollment/payment/receipt mới**.
- Query theo user/course do test sở hữu; nếu test chạy song song, không đếm toàn bảng.

**Câu hỏi mở:** Nếu `payments.enrollment_id` là FK nhưng payment được tạo qua một event bất đồng bộ, rollback của test gửi `POST /enrollments` có xóa payment đã commit hay không? Không: khi consumer chạy transaction riêng, rollback của test không tự hoàn tác side effect bên ngoài. Cần chiến lược fixture, correlation ID và cleanup phù hợp với ranh giới end-to-end/integration đã chọn.

## 16. Tổng kết

Đối với dữ liệu có quan hệ, fixture phải tuân theo **đồ thị khóa ngoại**: chuẩn bị parent trước child, rồi dọn child trước parent khi không có cascade; kiểm tra chính xác các ràng buộc trong database thật. Dùng ID và khóa nghiệp vụ riêng cho từng test, seed trong transaction đã commit khi cần, để API/service tạo ra những row mà test muốn chứng minh, và quan sát kết quả sau ranh giới giao dịch phù hợp. Kết hợp JUnit, Spring TestContext, PostgreSQL Testcontainers, fixture có ownership và điều kiện CI tái lập giúp bộ kiểm thử tích hợp phát hiện lỗi FK, thứ tự ghi, transaction, concurrency và messaging mà vẫn ổn định khi chạy song song.
