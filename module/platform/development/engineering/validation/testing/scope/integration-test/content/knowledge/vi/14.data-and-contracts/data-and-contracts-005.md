# Phân biệt kiểm tra schema với kiểm tra ý nghĩa nghiệp vụ

> **Chương:** Dữ liệu và hợp đồng  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế integration test để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học kết hợp JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm xây dựng bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tính hợp lệ về cấu trúc/schema** với **tính đúng đắn về ý nghĩa/nghiệp vụ** của cùng một dữ liệu.
2. Nhận diện các dạng schema trong integration testing: **OpenAPI/JSON Schema**, **database DDL/migration**, **message schema** như Avro/JSON Schema/Protobuf, và phân biệt chúng với hợp đồng hành vi.
3. Giải thích vì sao một response JSON đúng field/type, một row SQL hợp lệ constraint hoặc một event giải mã được **vẫn có thể sai nghiệp vụ**.
4. Biến yêu cầu nghiệp vụ thành **bất biến (invariant)**, quan hệ giữa các trường, thay đổi trạng thái, idempotency, transaction và kỳ vọng ở nhiều thành phần.
5. Viết test JUnit/Spring Boot với PostgreSQL Testcontainers để kiểm tra **cả cấu trúc HTTP response lẫn dữ liệu sau commit**, bao gồm nhánh thành công và bị từ chối.
6. Chọn phương án kiểm tra thích hợp cho schema evolution, API contract, Kafka event và dữ liệu qua nhiều service.
7. Tổ chức fixture, correlation ID, cleanup, retry và báo cáo lỗi để kết quả CI đáng tin cậy.

## 1. Hai câu hỏi khác nhau về một dữ liệu

Giả sử hệ thống nhận yêu cầu đặt hai cuốn sách, mỗi cuốn giá **1.500 đơn vị tiền nhỏ nhất (minor units)**, đơn vị tiền tệ `USD`. Tổng giá trị đúng phải là `3.000` minor units. Tồn kho ban đầu có ba cuốn.

API trả về:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/08ff5bfa-6b58-4b37-90c1-202a66d461bd

{
  "orderId": "08ff5bfa-6b58-4b37-90c1-202a66d461bd",
  "requestId": "2ee9d9e6-02ef-45b5-aebc-bf094d708c91",
  "sku": "BOOK-1",
  "quantity": 2,
  "totalMinor": 1500,
  "currency": "USD",
  "status": "CREATED"
}
```

Response này có thể **hợp lệ với JSON Schema**:

- `orderId`, `requestId` là chuỗi UUID đúng định dạng.
- `sku` là chuỗi, `quantity` là số nguyên dương.
- `totalMinor` là số nguyên không âm, `currency` là chuỗi.
- `status` nằm trong tập trạng thái được phép.

Nhưng `totalMinor=1500` **sai nghiệp vụ** vì `2 × 1500 = 3000`. Nếu PostgreSQL ghi nguyên giá trị sai vào cột `total_minor BIGINT NOT NULL`, row vẫn có thể hợp lệ theo DDL. Nếu outbox cũng phát JSON có tổng tiền 1500, message vẫn có thể giải mã đúng dù consumer nhận **nội dung sai**.

**Kiểm tra schema hỏi:** “Dữ liệu có hình dạng, kiểu, ràng buộc cục bộ và tính tương thích đã mô tả không?”

**Kiểm tra ý nghĩa nghiệp vụ hỏi:** “Dữ liệu có biểu diễn **sự thật nghiệp vụ** và các mối quan hệ/nhân quả mà hệ thống phải bảo đảm không?”

Hai lớp kiểm tra bổ sung cho nhau; **cả hai đều cần thiết**, nhưng không thể thay thế nhau.

## 2. “Schema” có thể chỉ nhiều loại hợp đồng

| Nơi phát sinh dữ liệu | Schema/hợp đồng cấu trúc | Điều nó kiểm tra tốt | Điều chưa đủ để khẳng định |
| --- | --- | --- | --- |
| **HTTP JSON request/response** | OpenAPI, JSON Schema, DTO serialization, Bean Validation | Field bắt buộc, type, enum, format, min/max, HTTP media type | Tổng tiền tính đúng, order thuộc đúng user, state transition hợp lệ |
| **PostgreSQL** | DDL, migration, `NOT NULL`, `UNIQUE`, `CHECK`, foreign key | Bảng/cột/kiểu, khóa, dữ liệu vi phạm ràng buộc DB | Hai bảng được ghi trong cùng transaction; total dựa trên giá catalog thực |
| **Kafka/event** | Avro, Protobuf, JSON Schema, schema registry | Decode/encode, kiểu field, version/compatibility theo policy | Event nói về đúng order, đúng số tiền, đúng thời điểm commit |
| **External HTTP provider** | OpenAPI/provider contract hoặc stub contract | Request/response phù hợp định dạng/giao thức | Provider thật đã charge đúng người/số tiền hoặc đã hoàn tiền |
| **Read model/cache** | Cấu trúc Redis/document/index | Dữ liệu có field/type dự kiến | Projection phản ánh đúng dữ liệu nguồn và đã hội tụ |
| **Domain/application state** | Invariant, state machine, decision table | Các quy tắc nghiệp vụ và tác dụng phụ | Cần test chạy qua dependency thật để chứng minh mọi ranh giới |

Lưu ý: **Schema không đồng nghĩa chỉ kiểm tra tên và kiểu field**. JSON Schema có thể ràng buộc `minimum`, `enum`, `pattern`, `oneOf`; PostgreSQL có `CHECK`, `UNIQUE`, foreign key hoặc trigger; một số quy tắc nghiệp vụ *có thể* được mã hóa ở mức schema. Tuy nhiên các ràng buộc đó thường chỉ kiểm soát được **một phần** hành vi, nhất là khi cần so với dữ liệu ở bảng khác, một message khác hoặc trạng thái lịch sử.

### 2.1. Mối quan hệ giữa cấu trúc và ngữ nghĩa

```mermaid
flowchart TD
    Input["Request / Message"] --> Schema{"Đúng schema,<br/>type, format?"}
    Schema -->|"Không"| Invalid["Từ chối tại ranh giới<br/>theo contract"]
    Schema -->|"Có"| Domain{"Thỏa invariant,<br/>quyền và trạng thái?"}
    Domain -->|"Không"| Rejected["Lỗi nghiệp vụ<br/>không tạo effect sai"]
    Domain -->|"Có"| Persist["Transaction DB / Outbox"]
    Persist --> Verify{"State sau commit,<br/>event correlation đúng?"}
    Verify -->|"Có"| Success["PASS theo phạm vi test"]
    Verify -->|"Không"| Fail["FAIL: sai ngữ nghĩa<br/>hoặc side effect"]
```

Một test chỉ dừng ở nhánh **Schema → Có** sẽ bỏ lỡ rất nhiều bug. Một test chỉ kiểm tra tổng tiền mà không xác minh serialization có thể bỏ qua client không giải mã được response.

## 3. Cùng một JSON Schema nhưng hai kết quả khác nhau

Giả sử hợp đồng response Order được mô tả bằng JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedResponse",
  "type": "object",
  "required": [
    "orderId",
    "requestId",
    "sku",
    "quantity",
    "totalMinor",
    "currency",
    "status"
  ],
  "properties": {
    "orderId": {
      "type": "string",
      "format": "uuid"
    },
    "requestId": {
      "type": "string",
      "format": "uuid"
    },
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "totalMinor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["USD"]
    },
    "status": {
      "type": "string",
      "enum": ["CREATED", "REJECTED"]
    }
  },
  "additionalProperties": false
}
```

Schema này có thể bác bỏ `quantity=-1`, thiếu `orderId` hoặc `currency="EUR"`. Nhưng nó **không biết** đơn giá authoritative của SKU trong catalog là bao nhiêu, tồn kho trước request là bao nhiêu, hay `requestId` đã được dùng trước đó.

Hai response sau có thể **cùng hợp lệ về cấu trúc**:

| Field | Response A | Response B |
| --- | --- | --- |
| `quantity` | 2 | 2 |
| `totalMinor` | **3000** | **1500** |
| `currency` | USD | USD |
| `status` | CREATED | CREATED |
| Đúng schema? | Có | Có |
| Đúng quy tắc `total = 2 × 1500`? | **Có** | **Không** |

Đây là bản chất của khác biệt: schema có thể giữ dữ liệu ở một **không gian hợp lệ rộng**, còn quy tắc nghiệp vụ xác định **tập trạng thái đúng** hẹp hơn và phụ thuộc bối cảnh.

### 3.1. Cảnh báo với `format` và `additionalProperties`

Trong JSON Schema, cách kiểm tra `format: "uuid"` phụ thuộc phiên bản và cấu hình **validator**; ở một số môi trường `format` chỉ là annotation trừ khi bật kiểm tra tương ứng. Test yêu cầu UUID thực phải xác nhận validator đang thực thi format hoặc tự parse bằng `UUID.fromString(...)`.

`additionalProperties: false` sẽ từ chối field mở rộng. Đây có thể là hợp đồng cố ý, nhưng cũng có thể làm consumer cũ không chấp nhận response có field mới. Khi thiết kế schema evolution, chọn strictness dựa trên thỏa thuận producer/consumer chứ không mặc định đóng mọi object.

### 3.2. Đối tượng Java giải mã được chưa chắc đúng contract

Jackson có thể tạo DTO hợp lệ về mặt kiểu Java nhưng một field bị thiếu trở thành `null` hoặc giá trị mặc định của primitive. Việc gọi:

```java
OrderResponse response = objectMapper.readValue(
        responseJson, OrderResponse.class);
```

**chưa tự chứng minh** JSON đã thỏa mọi `required`/`additionalProperties`/`pattern` của JSON Schema. Muốn kiểm tra đầy đủ schema, cần chạy **validator tương thích với bản schema thật** hoặc có một bộ assertions đủ bao phủ cấu trúc đã công bố.

Đừng đánh đồng “parse thành công” với “contract pass”.

## 4. Chuyển ngôn ngữ nghiệp vụ thành invariant kiểm chứng được

Chọn một kịch bản rõ ràng: một đơn hàng chỉ có một dòng sản phẩm. Catalog lưu `unit_price_minor=1500`, `currency=USD`, inventory có `available=3` và `reserved=0`. API chấp nhận `quantity=2`.

### 4.1. Bất biến của kết quả thành công

| Invariant | Quy tắc cụ thể | Nơi nên assert |
| --- | --- | --- |
| **Đúng tổng tiền** | `totalMinor = quantity × catalog.unitPriceMinor` | HTTP body, row `orders`, outbox payload |
| **Đúng tiền tệ** | `currency` lấy từ catalog/price policy, không từ input không đáng tin | Body, DB, event |
| **Đúng số lượng** | `quantity > 0` và `quantity <= availableBefore` | Request rule, DB |
| **Không âm tồn kho** | `availableAfter >= 0` và `reservedAfter >= 0` | DB constraint và query |
| **Bảo toàn tồn kho** | `availableAfter + reservedAfter = availableBefore + reservedBefore` | DB trước/sau |
| **Đúng reserve** | `reservedAfter - reservedBefore = quantity` | DB |
| **Một order cho một key** | `COUNT(orders WHERE request_id = key) = 1` | DB unique + query |
| **Outbox gắn đúng order** | Outbox `OrderCreated` tham chiếu order và mang cùng key/amount | Join và JSON payload |
| **HTTP nhất quán DB** | `orderId`/`status`/`totalMinor` trong response khớp row đã commit | Response + DB |
| **Atomicity** | Khi một bước ghi transaction lỗi, không commit trạng thái nửa vời | Test lỗi có fault injection/constraint |

Một số invariant có thể biểu diễn một phần qua `CHECK(total_minor >= 0)`, `UNIQUE(request_id)` hoặc `FOREIGN KEY`. Nhưng các ràng buộc đó không thể tự kết luận `total_minor` đúng với giá mà catalog công bố tại **thời điểm chốt đơn**, hay việc outbox đã được **commit cùng** order.

### 4.2. Bất biến của kết quả bị từ chối

Nếu khách muốn đặt **4** sản phẩm trong khi `available=3`:

- Status là `409 Conflict` theo **hợp đồng ví dụ**.
- Body lỗi có mã ổn định, ví dụ `INSUFFICIENT_STOCK`.
- Không có order hoặc outbox event mới cho `requestId`.
- `inventory.available=3` và `inventory.reserved=0` vẫn nguyên.
- Không có charge thực hoặc một message `OrderCreated` được publish sai.

Chỉ kiểm tra body lỗi đã có field `code` và `message` là **schema-level**. Kiểm tra **không có tác dụng phụ** mới bảo vệ được invariant nghiệp vụ.

### 4.3. Phân biệt validation cục bộ và validation dựa trên trạng thái

| Quy tắc | Có thể kiểm tra ở lớp nào? | Lưu ý |
| --- | --- | --- |
| `quantity` là số nguyên | JSON Schema / Bean Validation / DTO binding | Chưa biết còn hàng |
| `quantity > 0` | JSON Schema `minimum: 1`, `@Positive`, DB `CHECK` | Quy tắc cục bộ diễn đạt được bằng schema |
| SKU tồn tại | Repository/service với catalog thực | Không thể suy từ chuỗi không rỗng |
| Người đặt được phép mua SKU | Authorization/domain policy | Cần identity và trạng thái hiện tại |
| Có đủ tồn kho | Transaction + inventory thực | Cần dữ liệu, isolation/concurrency |
| Tổng tiền đúng | Service + dữ liệu giá authoritative | Có thể cần snapshot/promotion/tax rules |
| Không double-charge khi retry | Idempotency + provider contract | Cần quan sát qua nhiều request |
| Không duplicate event | DB/outbox/consumer semantics | At-least-once thường yêu cầu idempotency |

**Thông điệp:** Schema validation có thể chặn một số input sai trước khi vào service. Semantic validation quyết định một lệnh có thể **thay đổi thế giới nghiệp vụ** hay không.

## 5. Đọc đúng ranh giới qua các thành phần

```mermaid
flowchart LR
    HTTP["HTTP request<br/>JSON schema"] --> MVC["Spring MVC<br/>binding / validation"]
    MVC --> SERVICE["OrderService<br/>business invariants"]
    SERVICE --> DB[("PostgreSQL<br/>DDL + transactions")]
    SERVICE --> OUTBOX["Outbox payload<br/>event schema"]
    OUTBOX --> DB
    DB --> RELAY["Outbox relay"]
    RELAY --> KAFKA["Kafka broker"]
    KAFKA --> CONSUMER["Consumer<br/>version / semantics"]
    CONSUMER --> READ[("Projection / read model")]
    MVC --> RESPONSE["HTTP response<br/>contract"]
```

Một bộ test có thể quan sát nhiều tầng:

1. **Tầng HTTP:** status, `Content-Type`, required fields, ID, tổng tiền và lỗi nghiệp vụ.
2. **Tầng database:** migration, DDL constraint, row thực, thay đổi tồn kho, transaction và tính duy nhất.
3. **Tầng outbox:** đúng event type, aggregate ID, correlation/business key và payload.
4. **Tầng Kafka:** record thực được broker nhận, schema deserialize được, key/value đúng.
5. **Tầng consumer/read model:** side effect phía nhận hội tụ về trạng thái đúng.

Không nhất thiết mọi test bao trùm tất cả tầng. Cần ghi rõ **ranh giới được xác minh**: ví dụ HTTP→DB→outbox không tự chứng minh Kafka broker hay consumer đã xử lý.

## 6. Ví dụ SQL schema có ràng buộc nhưng chưa đủ bảo đảm nghiệp vụ

Giả sử migration PostgreSQL của ứng dụng tạo:

```sql
CREATE TABLE catalog_items (
    sku              VARCHAR(100) PRIMARY KEY,
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor > 0),
    currency         CHAR(3) NOT NULL
);

CREATE TABLE inventory (
    sku       VARCHAR(100) PRIMARY KEY
              REFERENCES catalog_items(sku),
    available INTEGER NOT NULL CHECK (available >= 0),
    reserved  INTEGER NOT NULL CHECK (reserved >= 0)
);

CREATE TABLE orders (
    id          UUID PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    sku         VARCHAR(100) NOT NULL
                REFERENCES catalog_items(sku),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    currency    CHAR(3) NOT NULL,
    status      VARCHAR(30) NOT NULL
);

CREATE TABLE outbox_events (
    event_id   UUID PRIMARY KEY,
    order_id   UUID NOT NULL REFERENCES orders(id),
    event_type VARCHAR(120) NOT NULL,
    payload    JSONB NOT NULL
);
```

**Giả định:** Đây là schema tối giản cho bài học, chưa đủ cho một hệ thống thương mại production; migration thật có thể cần index, FK/partition, timestamp, audit, multi-item, tax/discount và các quy tắc khác.

PostgreSQL có thể chặn:

- Order `quantity=0`.
- Inventory `available=-1`.
- Order có `sku` không tồn tại.
- Hai order có cùng `request_id`.
- Outbox trỏ đến `order_id` không có trong bảng orders.

Nhưng nó **không tự chặn** một order `quantity=2, total_minor=1500` khi giá catalog là 1500 **mỗi sản phẩm**. Cả `quantity > 0` và `total_minor >= 0` vẫn thỏa. Database cũng không tự bảo đảm service đã giảm `available` và tăng `reserved` đúng, hoặc event JSON đã có `totalMinor` khớp order.

Như vậy, **database schema pass không đồng nghĩa business invariant pass**.

### 6.1. Schema migration và fixture là hai trách nhiệm

- **Migration:** tạo bảng/cột/constraint đúng phiên bản ứng dụng. Với Spring Boot, có thể dùng Flyway/Liquibase và PostgreSQL Testcontainers sạch.
- **Fixture:** tạo SKU với giá `1500`, tồn `3` và một request ID riêng cho mỗi test.
- **Hành động:** gửi HTTP `POST /orders` hoặc gọi service thật.
- **Assertion:** kiểm tra response, row, tồn kho và outbox sau commit.
- **Cleanup:** chỉ xóa dữ liệu do test sở hữu, theo thứ tự FK.

Nếu test tự chạy một script `CREATE TABLE` khác migration production, nó có thể kiểm tra **sai schema** mà vẫn pass. Nếu Hibernate tự tạo bảng và che migration thiếu, test cũng không chứng minh contract database production.

### 6.2. Unique constraint không thay cho idempotency contract

`UNIQUE(request_id)` chặn duplicate row, nhưng khi client gửi lại cùng request key, service còn phải biết nên:

- Trả lại kết quả cũ cho replay **cùng payload**.
- Từ chối replay key cũ với **payload khác**, ví dụ 409.
- Không tạo charge/outbox event trùng.
- Xử lý đúng race giữa hai request đồng thời.

Constraint là một **phòng tuyến dữ liệu**; semantics của retry/replay thuộc application contract và cần test nhiều hành động liên tiếp.

## 7. Một bộ integration test minh họa: JSON đúng, nghiệp vụ cũng phải đúng

### 7.1. Giả định ứng dụng và kết quả mong đợi

Dùng Spring Boot 3.1+, Spring MVC, JUnit Jupiter, `TestRestTemplate`, `JdbcTemplate` và PostgreSQL Testcontainers. Ứng dụng có:

- `POST /orders` nhận `requestId` UUID dạng chuỗi, `sku`, `quantity`.
- Catalog/inventory lấy từ PostgreSQL, không tin đơn giá do client gửi.
- Với `quantity=2` và `available=3`, API trả `201 Created`, `Location: /orders/{orderId}`, JSON `orderId`, `requestId`, `sku`, `quantity`, `totalMinor`, `currency`, `status=CREATED`.
- Service lưu order, giảm available xuống 1, tăng reserved lên 2 và ghi một outbox `OrderCreated` có payload gồm `requestId` và `totalMinor`, tất cả trong **một transaction database**.
- Với `quantity=4`, API trả `409 Conflict` và body lỗi JSON với `code=INSUFFICIENT_STOCK`, không ghi order/outbox và không sửa inventory.
- Schema đã tồn tại nhờ migration. Background relay Kafka (nếu có) không được phép phá isolation của test này; nên cấu hình test riêng hoặc kiểm soát lifecycle.

**Đây là hợp đồng giả định để minh họa, không phải quy tắc HTTP chung.** Khi áp dụng, hãy sửa code theo schema, DTO, security, migration, money policy và quy tắc nghiệp vụ của dự án.

### 7.2. JUnit test: một lớp, hai nhóm bằng chứng

```java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderSchemaAndBusinessIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    private String sku;
    private final long unitPriceMinor = 1500L;

    @BeforeEach
    void prepareCatalogAndInventory() {
        sku = "SKU-IT-" + UUID.randomUUID();

        // JdbcTemplate thông thường auto-commit ở test này.
        jdbc.update("""
                INSERT INTO catalog_items
                    (sku, unit_price_minor, currency)
                VALUES (?, ?, 'USD')
                """, sku, unitPriceMinor);

        jdbc.update("""
                INSERT INTO inventory (sku, available, reserved)
                VALUES (?, 3, 0)
                """, sku);
    }

    @AfterEach
    void cleanupOnlyThisSku() {
        // Ví dụ giả định outbox_events có FK tới orders.
        jdbc.update("""
                DELETE FROM outbox_events
                WHERE order_id IN (
                    SELECT id FROM orders WHERE sku = ?
                )
                """, sku);
        jdbc.update("DELETE FROM orders WHERE sku = ?", sku);
        jdbc.update("DELETE FROM inventory WHERE sku = ?", sku);
        jdbc.update("DELETE FROM catalog_items WHERE sku = ?", sku);
    }

    @Test
    void validStructureAndCorrectSemanticEffects()
            throws Exception {
        UUID requestId = UUID.randomUUID();
        var response = http.postForEntity(
                "/orders",
                Map.of(
                        "requestId", requestId.toString(),
                        "sku", sku,
                        "quantity", 2),
                String.class);

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getHeaders().getContentType())
                .isNotNull();
        assertThat(response.getHeaders().getContentType()
                .isCompatibleWith(MediaType.APPLICATION_JSON)).isTrue();

        JsonNode json = mapper.readTree(response.getBody());

        // A. Kiểm tra một phần cấu trúc/schema của response.
        assertThat(json.isObject()).isTrue();
        assertThat(json.hasNonNull("orderId")).isTrue();
        assertThat(json.path("requestId").isTextual()).isTrue();
        assertThat(json.path("sku").isTextual()).isTrue();
        assertThat(json.path("quantity").isIntegralNumber()).isTrue();
        assertThat(json.path("totalMinor").isIntegralNumber()).isTrue();
        assertThat(json.path("currency").isTextual()).isTrue();
        assertThat(json.path("status").isTextual()).isTrue();

        UUID orderId = UUID.fromString(
                json.path("orderId").asText());

        // B. Ý nghĩa nghiệp vụ, không suy ra từ schema JSON.
        assertThat(json.path("requestId").asText())
                .isEqualTo(requestId.toString());
        assertThat(json.path("sku").asText()).isEqualTo(sku);
        assertThat(json.path("quantity").asInt()).isEqualTo(2);
        assertThat(json.path("totalMinor").asLong())
                .isEqualTo(2 * unitPriceMinor);
        assertThat(json.path("currency").asText())
                .isEqualTo("USD");
        assertThat(json.path("status").asText())
                .isEqualTo("CREATED");

        assertThat(response.getHeaders().getLocation())
                .isNotNull();
        assertThat(response.getHeaders().getLocation().getPath())
                .isEqualTo("/orders/" + orderId);

        // C. Dữ liệu đã commit trên PostgreSQL thật.
        Map<String, Object> row = jdbc.queryForMap("""
                SELECT quantity, total_minor, currency, status
                FROM orders
                WHERE id = ? AND request_id = ? AND sku = ?
                """, orderId, requestId, sku);

        assertThat(((Number) row.get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(((Number) row.get("total_minor")).longValue())
                .isEqualTo(2 * unitPriceMinor);
        assertThat(row.get("currency")).isEqualTo("USD");
        assertThat(row.get("status")).isEqualTo("CREATED");

        Map<String, Object> inventory = jdbc.queryForMap("""
                SELECT available, reserved
                FROM inventory WHERE sku = ?
                """, sku);

        int available = ((Number) inventory.get("available"))
                .intValue();
        int reserved = ((Number) inventory.get("reserved"))
                .intValue();
        assertThat(available).isEqualTo(1);
        assertThat(reserved).isEqualTo(2);
        assertThat(available + reserved).isEqualTo(3);

        // D. Ý nghĩa của outbox event khớp order thực.
        Long events = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM outbox_events e
                JOIN orders o ON o.id = e.order_id
                WHERE o.request_id = ?
                  AND e.event_type = 'OrderCreated'
                  AND (e.payload ->> 'requestId') = ?
                  AND (e.payload ->> 'totalMinor')::bigint = ?
                """, Long.class,
                requestId, requestId.toString(),
                2 * unitPriceMinor);

        assertThat(events).isEqualTo(1L);
    }

    @Test
    void validJsonInputButInsufficientStockHasNoEffects()
            throws Exception {
        UUID requestId = UUID.randomUUID();

        var response = http.postForEntity(
                "/orders",
                Map.of(
                        "requestId", requestId.toString(),
                        "sku", sku,
                        "quantity", 4),
                String.class);

        // Input có thể hoàn toàn đúng JSON schema, nhưng sai
        // quy tắc có đủ tồn kho.
        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CONFLICT);

        JsonNode error = mapper.readTree(response.getBody());
        assertThat(error.path("code").asText())
                .isEqualTo("INSUFFICIENT_STOCK");

        Long orders = jdbc.queryForObject("""
                SELECT COUNT(*) FROM orders WHERE request_id = ?
                """, Long.class, requestId);
        assertThat(orders).isZero();

        Long outbox = jdbc.queryForObject("""
                SELECT COUNT(*) FROM outbox_events
                WHERE (payload ->> 'requestId') = ?
                """, Long.class, requestId.toString());
        assertThat(outbox).isZero();

        Map<String, Object> inventory = jdbc.queryForMap("""
                SELECT available, reserved
                FROM inventory WHERE sku = ?
                """, sku);
        assertThat(((Number) inventory.get("available")).intValue())
                .isEqualTo(3);
        assertThat(((Number) inventory.get("reserved")).intValue())
                .isEqualTo(0);
    }
}
```

### 7.3. Đọc kết quả của ví dụ theo từng lớp

**Nhóm A — cấu trúc:** test kiểm tra status, media type và các field bắt buộc/type của response. Đó chỉ là **một phần của schema assertions**; nếu muốn validate chính xác `additionalProperties`, `enum`, `format` hoặc một JSON Schema phức tạp, cần dùng validator riêng phù hợp với định nghĩa thật.

**Nhóm B — ngữ nghĩa của response:** `totalMinor = 2 × 1500`, currency đúng, request ID và Location nhất quán. Một response có đủ mọi field nhưng total 1500 sẽ fail tại nhóm này.

**Nhóm C — ngữ nghĩa persistence:** row PostgreSQL có total đúng và inventory thay đổi đúng theo bất biến bảo toàn, thay vì chỉ có một row với các kiểu SQL hợp lệ.

**Nhóm D — ngữ nghĩa event:** outbox tham chiếu order vừa tạo và chứa cùng `requestId`/`totalMinor`. Nó chưa chứng minh Kafka broker đã nhận hoặc consumer đã xử lý; đó là các bài test khác.

**Nhánh từ chối:** `quantity=4` vẫn là số nguyên dương, nên một JSON Schema chỉ kiểm tra `minimum:1` sẽ không từ chối. Business rule dựa trên tồn kho hiện tại phải từ chối **và không có side effect**.

### 7.4. Điều kiện để mẫu chạy đúng trong dự án

- Cần Spring Boot, JUnit, Jackson, `spring-boot-starter-test`, JDBC, PostgreSQL driver, `spring-boot-testcontainers` và Testcontainers PostgreSQL. `@ServiceConnection` là tiện ích Spring Boot 3.1+; với bản không hỗ trợ, dùng `@DynamicPropertySource` để cấp JDBC URL/credentials.
- Schema phải được tạo bởi migration (Flyway/Liquibase hoặc cơ chế được kiểm soát), không dựa vào bảng tồn tại từ máy developer.
- Tên bảng, cột, endpoint, status code, response field, payload JSON và thứ tự transaction trong mẫu là **hợp đồng ví dụ**; cần điều chỉnh theo ứng dụng thực.
- Test không khai báo `@Transactional`, vì HTTP server thực xử lý transaction riêng. Fixture được ghi/commit trước request, cleanup explicit theo `sku` duy nhất.
- Nếu background relay đang đọc outbox, có thể xuất hiện race khi cleanup; nên tắt relay ngoài phạm vi bằng profile test hoặc thiết kế bảo đảm relay đã quiescent và resource được cô lập.
- `@DirtiesContext(AFTER_CLASS)` giúp tránh Spring context cache trỏ tới static Testcontainers container đã dừng theo class; nó có chi phí startup, nên suite lớn có thể tổ chức shared lifecycle phù hợp.
- Nếu business flow bất đồng bộ và API trả 202, không assert dữ liệu ngay như một hợp đồng 201 đồng bộ; dùng trạng thái operation và polling có deadline.

## 8. Assert schema riêng: thế nào là đủ và thế nào là thiếu?

Có ba cách phổ biến để bảo vệ response contract:

| Cách | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **JsonPath/Jackson assertions** | Nhẹ, dễ kiểm tra vài field quan trọng | Dễ bỏ sót field mới/missing, enum, nested schema |
| **JSON Schema/OpenAPI validator** | Có định nghĩa cấu trúc tập trung, bắt lỗi type/required/format khi cấu hình đúng | Không tự biết giá catalog, tồn kho hoặc trạng thái DB |
| **Consumer-driven contract tests** | Kiểm tra producer đáp ứng kỳ vọng consumer ở các ví dụ/tương tác đã khai báo | Thường không thay thế các invariant xuyên transaction và concurrency |

Một thiết kế hợp lý có thể dùng **schema validator** cho tính tương thích và **semantic assertions** cho luật nghiệp vụ. Hai lớp này nên được nối bằng một **bộ case chung** khi có thể, để tránh tình trạng contract test yêu cầu field A còn integration test không bao giờ quan sát field A.

### 8.1. Đừng viết một assertion quá yếu

Ví dụ kém:

```java
assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
assertThat(json.has("totalMinor")).isTrue();
```

Những assertion này không kiểm tra:

- 201 hay 202?
- `totalMinor` là số, chuỗi hay null?
- Số tiền có đúng số lượng nhân đơn giá?
- Row có commit hay chỉ response nói thành công?
- Request replay có tạo order thứ hai?

Ví dụ tốt hơn: assert **201**, field là số nguyên, tổng tiền đúng theo fixture authoritative, row DB và inventory/outbox nhất quán.

### 8.2. Đừng viết một assertion quá giòn

Ví dụ kém khác:

```java
assertThat(response.getBody()).isEqualTo("""
        {"orderId":"00000000-0000-0000-0000-000000000001",
         "sku":"BOOK-1","quantity":2,
         "totalMinor":3000,"status":"CREATED"}
        """);
```

Raw JSON string có thể đổi thứ tự field, whitespace hoặc generated ID mà không làm thay đổi ý nghĩa contract. Dùng Jackson/JsonPath và assert những quan hệ quan trọng. Nếu schema có `additionalProperties: false`, hãy validate schema thật thay vì tự so snapshot dài khó bảo trì.

## 9. Kiểm tra hợp đồng sự kiện: đúng Avro/JSON chưa đủ đúng sự thật

Giả sử outbox relay gửi event `OrderCreated` tới Kafka:

```json
{
  "eventId": "3405144e-8b6a-4c52-b119-1d7ff9b53e2f",
  "eventType": "OrderCreated",
  "orderId": "08ff5bfa-6b58-4b37-90c1-202a66d461bd",
  "requestId": "2ee9d9e6-02ef-45b5-aebc-bf094d708c91",
  "totalMinor": 1500,
  "currency": "USD",
  "schemaVersion": 1
}
```

Nếu `totalMinor` vẫn là số nguyên, event có thể thỏa JSON Schema/Avro schema của version 1. **Nội dung sai 1500** sẽ được consumer sử dụng như sự thật và làm sai ledger/report.

### 9.1. Các tầng bằng chứng với Kafka

1. **Serialization/schema:** producer encode và consumer decode được version phù hợp; các trường bắt buộc có mặt.
2. **Transport:** record đi qua broker Kafka thật, đúng topic/key và có acknowledgement theo chính sách.
3. **Correlation:** `eventId`, `orderId`, `requestId` tham chiếu đúng đối tượng/truy vết.
4. **Semantic:** total, currency, status, version theo nghiệp vụ; event chỉ được phát cho order đã commit.
5. **Consumer effect:** read model hoặc downstream state thay đổi đúng và không tạo duplicate effect khi event được giao lại.

Test chỉ gọi `ObjectMapper.readTree` hoặc Avro deserializer kiểm tra **tầng 1**. Không tự kết luận đã kiểm tra tầng 2–5.

### 9.2. So sánh event với nguồn authoritative

Một integration test producer/relay có thể:

- Tạo order và đợi outbox được commit.
- Đợi consumer test nhận `OrderCreated` từ Kafka Testcontainers theo `requestId` riêng.
- Parse payload/schema, assert `totalMinor` bằng row PostgreSQL, `orderId` đúng, currency đúng.
- Kiểm tra số event theo contract nhưng nhớ Kafka có thể có **at-least-once delivery**, nên consumer cần idempotency.
- Dùng deadline/polling và cơ chế lọc theo correlation key; không dùng `Thread.sleep` rồi đọc một record bất kỳ.

**Thận trọng:** Đối chiếu event với **một row DB đã sai giống hệt** có thể khiến test vẫn xanh. Nên đối chiếu thêm với **oracle độc lập** (fixture giá 1500 × quantity 2 = 3000), thay vì chỉ kiểm tra hai bản sao của cùng giá trị sai.

## 10. Schema evolution và semantic compatibility không phải một

Thay đổi contract có ít nhất hai câu hỏi riêng:

- **Structural compatibility:** consumer cũ còn parse/deserialize được payload mới không?
- **Semantic compatibility:** consumer cũ còn **hiểu đúng ý nghĩa** của payload mới không?

### 10.1. Ví dụ thay đổi không phá schema nhưng phá nghiệp vụ

Trước đây `totalMinor` là tổng giá sau chiết khấu, đã bao gồm thuế. Một version mới giữ field cùng kiểu integer nhưng đổi nghĩa thành **tổng trước thuế** mà không thay tên/version. Schema registry vẫn có thể báo **compatible**, nhưng consumer kế toán sẽ ghi sai.

Đây là **semantic breaking change** dù structural compatibility vẫn xanh.

### 10.2. Ví dụ thay đổi cấu trúc nhưng giữ được ý nghĩa

Producer thêm field tùy chọn `promotionCode`, giữ các field cũ cùng semantics. Với chiến lược consumer bỏ qua field không biết và schema policy phù hợp, thay đổi có thể backward compatible. Nhưng nếu JSON Schema của consumer khai báo `additionalProperties:false`, chính field mới có thể bị từ chối.

### 10.3. Những câu hỏi cần đặt trước khi nâng version

| Câu hỏi | Kiểm thử phù hợp |
| --- | --- |
| Field bị đổi tên/xóa/thêm có default hợp lệ không? | Schema registry/OpenAPI compatibility test |
| Numeric type đổi từ integer sang string? | Serialization/consumer contract test |
| `status=CREATED` có còn chỉ order đã commit không? | Semantic integration test |
| `totalMinor` có đổi cách tính/tax/discount không? | Business invariant + golden case |
| Event ID/key có thay đổi cơ chế idempotency không? | Retry/duplicate consumer integration test |
| Producer mới và consumer cũ cùng chạy trong rollout có ổn không? | Compatibility test trên các version liên quan |
| Migration đã thêm cột nhưng query cũ còn chạy được không? | Database migration/upgrade test |

**Version hóa không chỉ là tăng một số.** Nếu thay đổi ý nghĩa quan trọng, cần hợp đồng mới hoặc cơ chế versioning/consumer migration rõ ràng.

## 11. Các bài test âm cần kiểm tra cả “không có tác dụng phụ”

Một request bị từ chối có thể trả JSON lỗi đúng schema, nhưng service vẫn:

- Ghi một order trước khi validation kết thúc.
- Giảm inventory rồi quên rollback.
- Ghi outbox event khiến Kafka consumer xử lý một giao dịch đã thất bại.
- Gọi provider trước khi kiểm tra quyền, tạo charge trái phép.

Do đó, một semantic negative test nên xác minh hai nhóm:

| Nhóm | Assertion |
| --- | --- |
| **HTTP error contract** | Status 400/403/409/... đúng, Content-Type/ProblemDetail hoặc error code đúng |
| **State isolation** | Không có row/charge/event mới; inventory, balance, permission state không đổi |

### 11.1. Xác định đúng thứ tự lỗi

Giả sử user không được phép mua một SKU đồng thời SKU cũng hết tồn. Hệ thống có thể ưu tiên **403** để tránh lộ dữ liệu tồn kho, hoặc dùng một mapping khác theo chính sách. Test cần biết **quy tắc ưu tiên** của các bước auth, validation và business logic.

Một schema validator có thể phát hiện thiếu `quantity` nhưng không quyết định cách security được thực thi. Nếu test mong 400 nhưng request bị 403 do thiếu CSRF/authentication, đó có thể là **test setup sai**, không phải bug của controller.

### 11.2. Cẩn thận với eventual consistency

Nếu API trả 202 và worker thực hiện sau, việc đếm row ngay sau response có thể chưa thấy side effect. Một bài test muốn chứng minh “không tạo order sai” cần chọn **thời điểm quan sát kết thúc workflow** và deadline hợp lý; không chỉ đếm bằng 0 quá sớm.

Đối với workflow bất đồng bộ, kết quả cuối phải có trạng thái rõ (REJECTED/FAILED/COMPLETED) và test quan sát theo correlation ID.

## 12. Transaction, isolation và concurrency: schema có thể chặn lỗi nhưng không chứng minh toàn bộ

### 12.1. Atomicity xuyên nhiều bảng

Khi tạo order thành công, giả sử cần ghi cả `orders` và `outbox_events`. Một transaction đúng phải tránh trạng thái:

```text
orders:        có Order #123
outbox_events: không có OrderCreated tương ứng
```

DB foreign key có thể chặn outbox trỏ order không tồn tại, nhưng **không buộc mọi order phải có outbox**. Semantic test nên tiêm lỗi ghi outbox và chứng minh order không còn sau rollback (nếu đó là hợp đồng).

### 12.2. Race oversell

Giả sử inventory chỉ còn 1. Hai request hợp lệ về schema cùng đặt `quantity=1`:

```text
request A: quantity=1, requestId=A
request B: quantity=1, requestId=B
inventory.available trước đó = 1
```

Một hệ thống đúng phải bảo đảm theo quy tắc ví dụ:

- Tối đa **một** đơn giữ được sản phẩm.
- Inventory không âm.
- Tổng lượng giữ/đã bán không vượt quá tồn đầu.
- Số order/outbox thành công nhất quán với lượng đã trừ.

Hai request có thể đều pass JSON Schema và Bean Validation; bug race chỉ lộ khi kiểm tra **concurrency và trạng thái DB sau cả hai request**.

Nếu cần test trường hợp này, dùng hai HTTP client calls đồng thời có barrier/latch kiểm soát, dữ liệu riêng và timeout, rồi assert **bất biến cuối** thay vì khăng khăng request A phải thắng. Không dùng `Thread.sleep` để “tạo race” và cho rằng kết quả sẽ tái lập được trên CI.

### 12.3. Transaction của JUnit không rollback HTTP server transaction

Với `@SpringBootTest(RANDOM_PORT)`, HTTP request được xử lý trong server thread và transaction riêng. `@Transactional` gắn trên JUnit test method **không rollback** những thay đổi đã commit ở server.

Để test semantic sau commit, nên:

1. Seed fixture và **commit trước** khi gọi HTTP.
2. Dùng business ID/namespace riêng mỗi lượt test.
3. Gọi API thật; chờ response theo contract.
4. Query DB thật sau commit hoặc đợi workflow hội tụ.
5. Cleanup theo khóa sở hữu và thứ tự foreign key; không `TRUNCATE` bảng chung.

## 13. Chọn test nào cho từng loại lỗi

| Loại rủi ro | Lớp test nên ưu tiên | Ví dụ assertion |
| --- | --- | --- |
| JSON field bị thiếu hoặc đổi type | OpenAPI/JSON Schema validation, web slice | `orderId` UUID, `totalMinor` integer |
| DTO mapping và HTTP status sai | `@WebMvcTest`/`MockMvc` | 400/201 + body đúng contract |
| SQL DDL/migration thiếu constraint | PostgreSQL Testcontainers + migration | DB chặn duplicate/negative |
| Total, inventory và transaction sai | `@SpringBootTest` + PostgreSQL thật | Giá × số lượng, bảo toàn tồn, outbox atomic |
| HTTP client gọi provider sai headers | HTTP stub/contract test | Auth header, payload, timeout/error mapping |
| Event đổi field/type | Avro/JSON Schema/Protobuf compatibility test | Consumer decode được |
| Event đúng schema nhưng sai amount/order ID | Kafka Testcontainers + DB/oracle | Event và business state khớp |
| Consumer đọc trùng event | Messaging integration test | Idempotent effect theo event ID |
| Query trên managed database/IAM/TLS | Staging/sandbox chuyên biệt | Quyền/schema/transport đúng |
| Race giữa các giao dịch | Concurrent integration test | Invariant cuối, không oversell |

**Đặt test đúng tầng** giúp CI không phải mở full application, database và broker cho mọi lỗi chỉ thuộc JSON mapping. Nhưng các invariant xuyên ranh giới quan trọng vẫn cần một số bài integration test với dependency thật.

## 14. Chẩn đoán khi “schema xanh, business đỏ”

| Triệu chứng | Vì sao schema test chưa bắt được? | Bước kiểm tra tiếp |
| --- | --- | --- |
| JSON trả totalMinor=1500 thay vì 3000 | 1500 vẫn là integer hợp lệ | So với giá fixture authoritative × quantity |
| Row `orders` tồn tại nhưng inventory không đổi | DDL không bắt service phải reserve | Query inventory trước/sau |
| Outbox có event type đúng nhưng orderId sai | Event field vẫn đúng UUID | Join với order mới và correlation ID |
| Hai lần replay tạo hai charge nhưng một order | DB unique chặn order, provider là hệ thống khác | Assert provider requests theo idempotency key |
| Lỗi thiếu tồn trả 409 nhưng trừ hàng | Status/error shape hợp lệ | Assert không có tác dụng phụ |
| Kafka message parse được nhưng consumer ghi sai tiền | Schema không kiểm tra cách dùng field | Assert read model/ledger từ oracle |
| Backward-compatible schema nhưng consumer tính tiền sai | Ý nghĩa field đã đổi | Semantic version/consumer contract test |
| Test pass chạy riêng nhưng fail chạy song song | Fixture/namespace bị trùng | Tách request ID, topic, group, schema |
| Test nhận 201 nhưng DB query chưa thấy | Async timing hoặc transaction contract không rõ | Xác định 201/202, commit và polling |
| Database chặn CHECK nhưng controller trả 500 | Schema bảo vệ dữ liệu, error mapping sai | Assert cả DB constraint và HTTP contract |

Báo cáo lỗi nên ghi rõ **schema nào đã được validate** và **invariant nghiệp vụ nào fail**, cùng correlation ID không nhạy cảm. Nếu chỉ ghi “expected 3000 but was 1500” mà không nêu nguồn giá, người sửa có thể nhầm dữ liệu fixture với bug application.

## 15. Bài tập: bảo đảm hợp đồng Enrollment xuyên API, database và event

**Bối cảnh:** Một nền tảng học tập có `POST /enrollments`, PostgreSQL, outbox và Kafka. Khi học viên đăng ký một khóa học:

- Request phải có `learnerId`, `courseId` hợp lệ.
- Khóa học phải đang mở và còn chỗ.
- Không được đăng ký cùng learner/course hai lần.
- Khi thành công, lưu enrollment, tăng `seats_reserved` đúng một, tạo `EnrollmentCreated` outbox event trong cùng transaction.
- Response `201` có `enrollmentId`, `courseId`, `learnerId`, `state=ENROLLED` và `Location` đúng.
- Consumer cuối cùng nhận event và cập nhật read model; đây là một bước bất đồng bộ riêng.

### 15.1. Thiết kế ma trận

| Case | Schema request | Business state | Response | Bằng chứng phải có |
| --- | --- | --- | --- | --- |
| A — hợp lệ | Pass | Course mở, còn chỗ, chưa enroll | 201 | Row enrollment, reserved tăng 1, outbox đúng |
| B — thiếu courseId | **Fail** | Chưa cần đọc domain state | 400 theo contract | Không ghi enrollment/outbox |
| C — course đã đóng | Pass | Không được enroll | 409 theo contract | Inventory/seat count không đổi |
| D — hết chỗ | Pass | Không còn capacity | 409 theo contract | Không ghi row/outbox |
| E — replay cùng key | Pass | Đã có kết quả cũ | Theo replay contract | Không ghi side effect trùng |
| F — hai learner cùng tranh ghế cuối | Pass | Chỉ một ghế | Một thành công, một thất bại theo contract | Reserved không vượt capacity |
| G — event sai learnerId | Event schema pass | Nội dung tham chiếu sai | Không đủ nếu chỉ validate schema | Consumer/read model và DB correlation fail |

### 15.2. Bài tập thực hiện

1. Mô tả schema request và response bằng JSON Schema hoặc OpenAPI: required/type/format, một vài ràng buộc cục bộ.
2. Chọn **ba invariant không thể suy ra** chỉ từ schema: ví dụ course mở, capacity, no-duplicate.
3. Tạo PostgreSQL Testcontainers; chạy migration tạo `courses`/`enrollments`/`outbox_events`.
4. Seed course/learner theo ID riêng, commit fixture trước HTTP request.
5. Gọi `POST /enrollments` bằng `WebTestClient` (WebFlux) hoặc `TestRestTemplate` (MVC); kiểm tra HTTP contract.
6. Query DB theo `requestId`/`courseId` và assert invariant sau commit.
7. Dùng Kafka test riêng để xác minh record `EnrollmentCreated` có đúng learner/course ID và consumer read model hội tụ.
8. Thử thay một trường event thành **giá trị đúng type nhưng sai learner ID**; giải thích vì sao schema validator vẫn có thể pass còn semantic assertion fail.

### 15.3. Một phác thảo lời giải

```text
STRUCTURAL CHECKS
  - request learnerId, courseId là string/UUID hợp lệ
  - response enrollmentId là UUID, state nằm trong enum
  - Kafka event có type/schemaVersion hợp lệ

SEMANTIC CHECKS
  - course.open = true và reservedBefore < capacity
  - enrollment thuộc đúng learner và course đã yêu cầu
  - reservedAfter = reservedBefore + 1 khi thành công
  - cùng learner/course không có enrollment trùng
  - outbox.order? KHÔNG: đây phải là enrollmentId tương ứng
  - event learnerId/courseId khớp row enrollment
  - khi bị từ chối, reserved và enrollment/outbox không đổi
```

Dòng “`outbox.order? KHÔNG`” cố ý minh họa một bẫy **copy/paste invariant từ domain Order sang Enrollment**. Trong bài Enrollment, trường correlation thực phải là `enrollmentId` (hoặc business key mà contract định nghĩa). Một schema validator khó phát hiện việc tham chiếu nhầm loại aggregate nếu cả hai đều là UUID.

### Câu hỏi tự đánh giá

1. **JSON Schema pass có nghĩa response đúng nghiệp vụ không?** Không. Nó có thể thiếu oracle cho total/stock/permission/state.
2. **`CHECK(quantity>0)` là schema hay nghiệp vụ?** Nó là một quy tắc nghiệp vụ cục bộ được **mã hóa vào database schema**; vẫn cần kiểm tra các invariant khác xuyên thành phần.
3. **Vì sao order row có tổng tiền đúng chưa đủ để chứng minh event đúng?** Event có thể dùng lại dữ liệu cũ, sai ID hoặc sai version.
4. **Vì sao schema registry báo compatible vẫn có thể gây bug?** Field giữ nguyên type nhưng thay đổi ý nghĩa; consumer cũ hiểu sai.
5. **Vì sao test từ chối phải kiểm tra DB không đổi?** Status 409 có thể đúng nhưng service đã ghi dữ liệu trước khi trả lỗi.
6. **Khi nào dùng Testcontainers thay vì chỉ test JSON serializer?** Khi cần bằng chứng SQL, constraint, transaction, outbox hoặc broker thực.
7. **Tại sao không coi hai response có cùng total là bằng chứng tổng tiền đúng?** Cần oracle độc lập từ giá/quantity được kiểm soát, không so hai bản sao của cùng giá trị sai.

## 16. Checklist trước khi đưa schema và semantic contract test vào CI

- [ ] Tôi xác định rõ **schema nào** đang kiểm tra: HTTP, database, event hay consumer.
- [ ] Tôi không nhầm parse/deserialize thành công với JSON Schema validation đầy đủ.
- [ ] Tôi biết JSON Schema có thể diễn đạt một số rule (`minimum`, enum), nhưng không tự kiểm soát toàn bộ state/transaction.
- [ ] Bài test dùng giá trị expected từ **oracle độc lập** (fixture/rule nghiệp vụ), không chỉ so hai bản sao của cùng dữ liệu sai.
- [ ] HTTP status, headers, media type và response body đúng contract.
- [ ] ID, quantity, total, currency, status và Location được kiểm tra **mối quan hệ**, không chỉ kiểu dữ liệu.
- [ ] PostgreSQL thực có migration/constraint phù hợp, không dựa trên schema chuẩn bị bằng tay.
- [ ] Bài thành công kiểm chứng row, inventory/balance và outbox sau commit theo business key.
- [ ] Bài bị từ chối kiểm chứng **không có tác dụng phụ** ngoài ý muốn.
- [ ] Idempotency/replay kiểm tra qua nhiều request, không chỉ unique constraint của một bảng.
- [ ] Nếu có concurrency, assert invariant cuối chứ không đoán request nào thắng.
- [ ] Event schema/version và ngữ nghĩa correlation/amount/aggregate cùng được xác minh.
- [ ] Bài Kafka/consumer có polling với deadline, topic/group/event ID cô lập; không suy từ outbox row.
- [ ] Test dùng fixture được commit và cleanup chỉ xóa tài nguyên nó sở hữu.
- [ ] Test server HTTP thật không dựa vào `@Transactional` JUnit để rollback transaction server.
- [ ] Spring context cache, Testcontainers lifecycle, background worker và readiness được quản lý rõ.
- [ ] Không assert field động/timestamp theo literal cứng khi contract không yêu cầu.
- [ ] CI report phân biệt lỗi structural compatibility, semantic invariant, transaction hay hạ tầng.
- [ ] Không in credential, token, PII hoặc toàn bộ payload nhạy cảm vào test log.
- [ ] Thay đổi ý nghĩa field được xem xét như một thay đổi contract, kể cả khi schema vẫn compatible.

## Ghi nhớ

**Schema đúng** nghĩa là dữ liệu tuân thủ cấu trúc và các ràng buộc mà schema mô tả; **nghiệp vụ đúng** nghĩa là dữ liệu cùng các tác dụng phụ phản ánh đúng quy tắc của miền nghiệp vụ qua thời gian và qua nhiều thành phần. Một JSON response đúng kiểu, một PostgreSQL row hợp lệ constraint hoặc một Kafka event giải mã được vẫn có thể chứa tổng tiền, trạng thái hoặc correlation ID sai. Hãy kết hợp **schema/contract validation** với **invariant assertions trên HTTP, database và messaging thật**; dùng JUnit, Spring TestContext, Testcontainers, transaction, fixture riêng và polling có deadline để bảo vệ cả cấu trúc lẫn ý nghĩa của tích hợp trong CI.
