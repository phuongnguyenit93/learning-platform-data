# Xử lý fixture theo phiên bản schema và yêu cầu

> **Chương:** Dữ liệu và fixture  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Phạm vi:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **phiên bản database schema**, **phiên bản hợp đồng API/event**, **phiên bản yêu cầu nghiệp vụ** và **phiên bản fixture**; hiểu vì sao chúng không nhất thiết tăng cùng nhau.
2. Thiết kế fixture có **nguồn gốc yêu cầu, trạng thái hợp lệ, ranh giới sử dụng và chủ sở hữu** thay vì sao chép dữ liệu ngẫu nhiên.
3. Tạo và quản lý fixture thích ứng với Flyway/Liquibase migrations, khóa ngoại, unique constraint và dữ liệu tham chiếu.
4. Kiểm tra nâng cấp schema và tương thích hợp đồng mà **không âm thầm chỉnh fixture cũ để che giấu lỗi**.
5. Xây dựng fixture thông qua builder/factory, SQL seed có kiểm soát, JSON/event payload và Testcontainers theo đúng lớp cần kiểm chứng.
6. Cô lập request ID, event ID, transaction và cleanup để nhiều test có thể chạy lại hoặc chạy song song trong CI.
7. Thiết lập ma trận truy vết yêu cầu → fixture → scenario → bằng chứng để biết bộ test hiện tại có đang kiểm chứng đúng hợp đồng hay không.

## 1. Fixture không chỉ là “dữ liệu mẫu”

**Fixture** là tập tiền điều kiện có kiểm soát giúp một test đi qua đường thực thi cần kiểm chứng. Fixture có thể là:

- Một row sản phẩm tồn kho, một đơn hàng ở trạng thái cụ thể, hoặc một tập bản ghi có quan hệ khóa ngoại trong PostgreSQL.
- Một HTTP response giả lập của Inventory API, bao gồm status, header, body và độ trễ.
- Một sự kiện `OrderCreated` có `eventId`, `schemaVersion` và các field bắt buộc.
- Một tập file JSON/CSV, chứng chỉ thử nghiệm, dữ liệu clock/timezone hoặc cấu hình feature flag.

Fixture khác với **kết quả cần assert**: test có thể tạo sản phẩm trong bước *Given*, nhưng phải gọi `POST /orders` ở bước *When* để chứng minh API tạo được đơn. Nếu tự insert bản ghi đơn hàng trong bước *Given*, rồi tuyên bố “API tạo đơn thành công”, test đã bỏ qua hành vi cần kiểm chứng.

### Fixture “đúng” phải trả lời được sáu câu hỏi

| Thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| **Nguồn yêu cầu** | Dữ liệu phục vụ quy tắc nghiệp vụ nào? | `REQ-ORDER-02`: chỉ cho phép đặt SKU đang bán |
| **Hợp đồng** | API/event consumer hiểu dữ liệu dưới schema nào? | Request API v2, event `OrderCreated` v1 |
| **Trạng thái DB** | Migration/schema đã áp dụng đến phiên bản nào? | Flyway V12 đã thêm cột `currency` |
| **Tính hợp lệ** | Giá trị có thỏa constraint và domain invariant không? | `quantity = 2`, `currency = VND` |
| **Định danh và vòng đời** | Ai sở hữu, có thể chạy song song không, cleanup ra sao? | `requestId` riêng theo test, dữ liệu xóa theo correlation |
| **Oracle** | Sau khi chạy, bằng chứng nào phải xuất hiện? | HTTP `201`; order + outbox event được commit |

Một fixture có thể hợp lệ ở database schema cũ nhưng sai ở schema mới. Nó cũng có thể ghi được xuống database mới nhưng **không còn đáp ứng yêu cầu nghiệp vụ mới**. Vì vậy cần quản lý đồng thời schema kỹ thuật và yêu cầu chức năng.

## 2. Bốn trục phiên bản cần phân biệt

| Trục phiên bản | Ai định nghĩa? | Thay đổi khi nào? | Fixture chịu ảnh hưởng thế nào? |
|---|---|---|---|
| **DB schema/migration** | Đội sở hữu storage, Flyway/Liquibase | Thêm cột, constraint, index, bảng, quan hệ | SQL seed, entity factory, dữ liệu tham chiếu phải khớp |
| **API contract** | API specification và service provider | Đổi field, enum, validation, HTTP status | JSON request/response của fixture phải tuân đúng phiên bản |
| **Event schema** | Producer/consumer contract, schema registry nếu có | Thêm/đổi field, type, schema version | Event fixture phải deserialize/serialize đúng ở phiên bản đang thử |
| **Yêu cầu nghiệp vụ** | Product/domain owner + acceptance criteria | Đổi giới hạn, trạng thái, luồng duyệt, idempotency | Giá trị, precondition và expected outcome phải được cập nhật |

**Phiên bản fixture** là cách chúng ta **ghi lại tập dữ liệu đại diện** cho một hoặc nhiều trục trên, chứ không phải phiên bản chính thức thay thế các trục đó. Ví dụ cùng schema database V12 có thể cần hai fixture API v1 và API v2 để kiểm chứng tương thích; hoặc cùng API v2 cần hai fixture cho quy tắc đặt hàng trước/sau thay đổi có hiệu lực theo thời điểm.

```mermaid
flowchart TD
    R["Requirement REQ-ORDER-02 / revision B"] --> F["Fixture scenario: available SKU"]
    D["DB migrations đến V12"] --> F
    A["POST /orders contract v2"] --> F
    E["OrderCreated event v1"] --> F
    F --> T["Integration test"]
    T --> O["HTTP + PostgreSQL + outbox/event assertions"]
```

### Đừng đồng nhất version của migration và version của DTO

Ví dụ thêm cột `orders.currency NOT NULL` vào PostgreSQL không buộc API đổi `POST /orders` ngay nếu backend có thể lấy currency từ dữ liệu sản phẩm hoặc default nghiệp vụ hợp lệ. Ngược lại, việc thêm optional field vào API không nhất thiết đòi migration mới.

Một số cơ chế version hóa được dùng trong thực tế: tên migration `V12__add_currency.sql`, prefix endpoint `/v2/orders`, header hợp đồng, trường `schemaVersion` của event hoặc cấu hình schema registry. Chọn cách nào phải theo hợp đồng dự án; **không suy ra compatibility chỉ từ số version**.

## 3. Tình huống xuyên suốt: yêu cầu và schema cùng tiến hóa

Giả sử hệ thống Orders chạy Spring Boot, PostgreSQL và Kafka:

```mermaid
flowchart LR
    C["Client"] -->|"POST /orders"| API["Orders API"]
    API --> S["OrderService"]
    S -->|"kiểm tra SKU"| INV["Inventory HTTP API"]
    S --> DB[("PostgreSQL: orders")]
    S --> OUT[("PostgreSQL: outbox_events")]
    OUT --> PUB["Outbox publisher"]
    PUB --> K[("Kafka")]
    K --> CONS["Notification consumer"]
```

**Hợp đồng minh họa — không phải thông tin về codebase cụ thể:**

- **Revision A:** `POST /orders` nhận `requestId`, `customerId`, `sku`, `quantity`. Yêu cầu hợp lệ tạo order cùng event outbox trong một transaction.
- **Revision B:** bổ sung quy tắc `currency = VND` cho một nhóm sản phẩm nội địa; DB thêm cột `currency` không được null sau quá trình chuyển đổi. API v2 có thể cho phép truyền currency, với quy tắc validation được tài liệu hóa.
- **Event v1:** `OrderCreated` gồm `eventId`, `orderId` và `occurredAt`.
- **Event v2:** thêm `currency` và giữ lại hoặc đổi compatibility tùy quyết định thiết kế. Producer/consumer có thể được triển khai ở các thời điểm khác nhau.

### Ba loại fixture tương ứng

| Fixture | Mục đích | Tình trạng mong đợi |
|---|---|---|
| `ORDER_A_VALID` | Kiểm tra hệ thống/migration xử lý dữ liệu thuộc revision A | Có thể không có currency trong snapshot dữ liệu cũ |
| `ORDER_B_VALID_VND` | Kiểm tra luồng đặt hàng mới theo revision B | Có currency VND sau khi áp dụng migration |
| `ORDER_EVENT_V1` và `ORDER_EVENT_V2` | Kiểm tra tương thích producer/consumer qua messaging | Mỗi payload tuân đúng event schema riêng |

Khi schema chuyển từ A sang B, **không nên lặng lẽ sửa `ORDER_A_VALID` thành dữ liệu B rồi xóa mất trường hợp legacy** nếu hệ thống còn yêu cầu nâng cấp từ dữ liệu cũ. Hãy giữ một fixture/snapshot ở đúng điểm trước migration cho bài kiểm thử upgrade, đồng thời cập nhật fixture dùng trong test thường ngày để phù hợp schema mới.

## 4. Lập catalog fixture theo yêu cầu

Một catalog nhỏ có thể lưu bằng tên trong code và tài liệu scenario; không nhất thiết cần tạo file metadata riêng. Mục tiêu là nhận diện nhanh fixture nào cần cập nhật khi hợp đồng thay đổi.

| Fixture ID | Requirement | Ranh giới cần kiểm tra | Tiền điều kiện | Bằng chứng sau test |
|---|---|---|---|---|
| `FX-ORD-01` | `REQ-ORDER-01` tạo đơn hợp lệ | HTTP → service → PostgreSQL | SKU đang bán; requestId mới | `201`, 1 order, 1 outbox |
| `FX-ORD-02` | `REQ-ORDER-02` từ chối hết hàng | HTTP → Inventory stub | Stub trả hết hàng | `409`, không tạo order |
| `FX-ORD-03` | `REQ-ORDER-03` idempotency | API + unique constraint DB | Gửi lại cùng key và payload | Không tăng số order/outbox |
| `FX-ORD-04` | `REQ-ORDER-04` rollback | Service → PostgreSQL | Gây lỗi insert outbox trước commit | Không còn order/outbox của request |
| `FX-ORD-05` | `REQ-EVENT-02` schema cũ | Kafka → consumer | Event v1 hợp lệ | Consumer xử lý hoặc từ chối theo contract |
| `FX-ORD-06` | `REQ-ORDER-05` currency | API v2 + DB schema B | Currency hợp lệ/không hợp lệ | Validation và row lưu đúng |

**Quan trọng:** fixture không chỉ có “happy path”. Nó phải hỗ trợ **các phân lớp tương đương và điểm biên**. Ví dụ `quantity = 1`, `20`, `0` và `21` chỉ mang ý nghĩa khi quy tắc được thống nhất là khoảng `[1,20]`; không tự đoán khoảng giới hạn từ kiểu dữ liệu.

### Một mô tả scenario đủ tái lập

```text
Scenario: SC-ORDER-VALID-V2
Requirement: REQ-ORDER-01 (revision B)
Database: PostgreSQL đã áp dụng migrations đến V12
API: POST /orders phiên bản v2
Event: OrderCreated v2
Given: SKU-BOOK-001 đang bán; currency=VND; requestId mới
When: Gửi HTTP POST /orders
Then: 201; 1 order currency=VND; 1 outbox event có orderId đúng
Không chứng minh: Kafka đã publish hoặc consumer hoàn tất
```

Việc nói rõ **điều chưa chứng minh** ngăn test bị diễn giải quá mức. Một row outbox đã commit không đồng nghĩa broker đã nhận event.

## 5. Tổ chức fixture theo mục đích thay vì theo tên bảng

Một cách tổ chức logic (chỉ là ví dụ, **không phải chỉ dẫn tạo thêm file ở nhiệm vụ này**):

```text
src/test/
  java/.../
    fixtures/
      ProductFixtureFactory.java
      OrderRequestFactory.java
      KafkaEventFixtureFactory.java
    integration/
      OrderHttpIT.java
      OutboxTransactionIT.java
      OrderEventCompatibilityIT.java
  resources/
    fixtures/
      api/orders/v1/valid-request.json
      api/orders/v2/valid-vnd-request.json
      events/order-created/v1.json
      events/order-created/v2.json
      migrations/legacy/orders-before-v12.sql
```

Ba nguyên tắc:

1. **Dữ liệu cùng hành vi cần đi cùng nhau về mặt ngữ nghĩa.** Tên `valid-vnd-request` truyền đạt mục đích tốt hơn `data1.json`.
2. **Tách dữ liệu kiểm tra tương thích khỏi fixture hiện tại.** Snapshot v1 cần tồn tại độc lập khi contract v2 được bổ sung; không overwrite giá trị cũ bằng v2.
3. **Chọn hình thức theo mục tiêu:** JSON file giúp so sánh payload theo phiên bản; factory/builder giúp tạo object có biến thể rõ ràng; SQL giúp dựng quan hệ DB hoặc dữ liệu legacy trước migration.

Đừng sao chép toàn bộ production dump vào source repository làm fixture mặc định: dữ liệu thật có rủi ro thông tin nhạy cảm, không ổn định, khó review và khó biết record nào quyết định kết quả. Hãy dùng dữ liệu tổng hợp, tối thiểu đủ khởi tạo trạng thái cần kiểm tra.

## 6. Fixture factory: giá trị mặc định hợp lệ và override có mục tiêu

Một factory có **baseline hợp lệ theo revision** sẽ giảm lặp dữ liệu trong test. Mỗi test chỉ thay field liên quan đến tình huống đang chứng minh.

Ví dụ sử dụng Java record trong một ứng dụng giả định:

```java
import java.util.UUID;

record CreateOrderRequest(
    String requestId,
    String customerId,
    String sku,
    int quantity,
    String currency
) {}

final class OrderRequestFixtures {
    private OrderRequestFixtures() {}

    static CreateOrderRequest validV2() {
        return new CreateOrderRequest(
            "it-" + UUID.randomUUID(),
            "customer-001",
            "BOOK-001",
            2,
            "VND"
        );
    }

    static CreateOrderRequest withQuantity(
            CreateOrderRequest original, int quantity) {
        return new CreateOrderRequest(
            original.requestId(), original.customerId(),
            original.sku(), quantity, original.currency()
        );
    }

    static CreateOrderRequest withCurrency(
            CreateOrderRequest original, String currency) {
        return new CreateOrderRequest(
            original.requestId(), original.customerId(),
            original.sku(), original.quantity(), currency
        );
    }
}
```

Sử dụng:

```java
CreateOrderRequest valid = OrderRequestFixtures.validV2();
CreateOrderRequest invalid =
    OrderRequestFixtures.withQuantity(valid, 0);
```

**Ưu điểm:** khi revision B quy định currency bắt buộc, chỉ một nơi định nghĩa baseline hợp lệ. Test invalid quantity vẫn giữ SKU và currency hợp lệ, tránh phản hồi lỗi từ một điều kiện khác che mất điều đang kiểm tra.

**Giới hạn:** đây là mã Java minh họa cho hợp đồng giả định, không phải API có sẵn trong dự án. Fixture gửi qua HTTP phải khớp JSON contract thật. Một factory tự gán currency mặc định **không chứng minh** API chấp nhận request legacy thiếu currency.

### Không biến factory thành nơi che giấu yêu cầu

Nếu tất cả fixtures đều tự động điền những field mới, các test cũ có thể vẫn xanh nhưng không còn kiểm tra **khả năng tương thích request v1**. Hãy giữ các case có chủ đích:

- Request v2 với đầy đủ currency.
- Request legacy không có trường currency, nếu API vẫn phải hỗ trợ.
- Request có currency `null` (khác với **không có field**) khi hợp đồng phân biệt hai trường hợp.
- Currency không hợp lệ và giá trị biên theo quy tắc hiện hành.

Để kiểm tra field **vắng mặt**, sử dụng JSON fixture không có key hoặc một DTO/serializer thực sự bỏ field. Một Java record với field `null` đôi khi được serialize thành JSON `"currency": null`, không tương đương với key vắng mặt.

## 7. Database fixture phải đi sau migration, không thay migration

Trong Spring Boot + PostgreSQL, schema thực tế nên được tạo bằng cùng cơ chế migration của ứng dụng (ví dụ Flyway hoặc Liquibase). Nếu test tự dựng bảng giản lược bằng SQL hoặc dựa trên Hibernate `create-drop` trong khi production dùng migration, test có thể che mất:

- Migration không chạy được trên PostgreSQL thật.
- Unique/foreign key constraint bị thiếu hoặc thay đổi.
- Default, check constraint, column type, index hoặc trigger khác production.
- Dữ liệu legacy không tương thích với constraint mới.

### Thứ tự chuẩn của một test thông thường

```mermaid
flowchart TD
    A["Start PostgreSQL Testcontainers"] --> B["Cấu hình datasource Spring"]
    B --> C["Chạy Flyway/Liquibase migrations"]
    C --> D["Dựng fixture phù hợp schema hiện tại"]
    D --> E["Gọi public entry point: API/service/message"]
    E --> F["Assert dữ liệu đã commit và tác dụng phụ"]
    F --> G["Cleanup theo owner/lifecycle"]
```

**Không chèn row thuộc schema mới trước khi migration cần thiết đã hoàn tất.** Ngược lại, nếu mục tiêu là **kiểm tra migration từ dữ liệu cũ**, phải chuẩn bị một database ở phiên bản cũ trước rồi mới áp dụng migration mới; đây là bài test khác với test nghiệp vụ chạy trên schema hiện tại.

### SQL fixture: đặt tên cột và giữ quan hệ

```sql
-- Ví dụ schema giả định đã có products(sku, status, currency).
INSERT INTO products (sku, status, currency)
VALUES ('BOOK-001', 'ACTIVE', 'VND');
```

Ghi **danh sách tên cột rõ ràng** thay cho `INSERT INTO products VALUES (...)` phụ thuộc thứ tự cột. Với bảng có khóa ngoại, dựng parent trước child; cleanup đúng quan hệ. Nếu nhiều tests cùng chia sẻ database, tránh tạo cùng khóa cố định mà không kiểm soát trạng thái: có thể cấp SKU theo scenario hoặc có reference fixture chỉ đọc đã seed một lần.

Không dùng `ON CONFLICT DO NOTHING` để âm thầm bỏ qua tất cả lỗi dữ liệu mà chưa xem loại xung đột: nó có thể khiến test chạy với row cũ không đúng giá trị mong đợi. Chỉ dùng upsert/idempotent seed khi khóa, giá trị và nguồn sở hữu đã được định nghĩa rõ và có assertion kiểm tra trạng thái thực.

## 8. Schema migration: dữ liệu hiện tại và dữ liệu lịch sử là hai test khác nhau

Giả sử trạng thái trước migration:

```sql
-- Schema A: orders(id, request_id, quantity)
INSERT INTO orders (id, request_id, quantity)
VALUES ('11111111-1111-1111-1111-111111111111', 'legacy-order', 2);
```

Revision B cần cột `currency` không được null. Thay đổi an toàn có thể triển khai theo giai đoạn:

1. **Expand:** thêm cột `currency` cho phép null hoặc có default phù hợp với domain.
2. **Backfill:** điền currency cho dữ liệu legacy theo quy tắc nghiệp vụ đã thống nhất; không tùy tiện gán một giá trị cho mọi record nếu dữ liệu gốc không thể suy ra.
3. **Update writers/readers:** code mới đọc/ghi field theo contract, hỗ trợ giai đoạn cùng tồn tại nếu có rolling deployment.
4. **Validate:** đối chiếu row cũ và row mới, kiểm tra null/invalid state và uniqueness.
5. **Contract:** khi các phiên bản cần hỗ trợ đã tương thích, áp dụng ràng buộc `NOT NULL` hoặc bỏ cơ chế cũ.

**Đừng đưa câu lệnh `ALTER TABLE ... SET NOT NULL` lên trước khi backfill đủ dữ liệu**, trừ khi một thiết kế migration khác bảo đảm constraint có thể áp dụng đúng.

### Hai nhóm test không thể thay nhau

| Test | Database trước hành động chính | Hành động | Oracle |
|---|---|---|---|
| **Nghiệp vụ trên schema hiện tại** | PostgreSQL mới, đã chạy tất cả migration hiện hành | Dựng fixture B; gọi API v2 | Request và persistence đúng |
| **Nâng cấp schema từ dữ liệu lịch sử** | PostgreSQL ở schema A, có fixture A hợp lệ | Chạy migration A → B | Row cũ bảo toàn ý nghĩa, field mới đúng, constraint hợp lệ |

Với bài migration test, đừng bắt đầu bằng DB trống đã áp dụng tất cả migration rồi import SQL A không còn hợp schema: nó không tái hiện quá trình nâng cấp thật. Nên khởi tạo DB ở **điểm version trước migration** có dữ liệu cũ, sau đó thực thi migration theo thứ tự và kiểm tra tính toàn vẹn.

### Ma trận tương thích cần được nói rõ

| Writer | Reader | Điều kiện có thể cần kiểm chứng |
|---|---|---|
| Code A | Schema A | Hành vi baseline trước nâng cấp |
| Code A | Schema mở rộng B | Khi rolling deployment, writer cũ vẫn có thể ghi theo contract cũ |
| Code B | Schema B | Hành vi hiện tại và constraint mới |
| Code B/event v2 | Consumer v1 | Tương thích tiến/lùi **chỉ nếu hợp đồng yêu cầu** |

Không mặc định mọi kết hợp đều phải chạy hoặc được hỗ trợ. Ma trận phải dựa trên kế hoạch triển khai: blue/green, rolling upgrade, backward compatibility window và version policy của tổ chức.

## 9. API fixture: giữ payload cũ để kiểm tra tương thích

Khi API chuyển từ v1 sang v2, cần trả lời trước: **v2 có bắt buộc chấp nhận request v1 không?** Nếu hợp đồng nói “có”, phải giữ fixture v1 ở trạng thái nguyên bản để test thật sự gửi được dữ liệu cũ qua HTTP.

Hai JSON payload ví dụ:

**API v1 — chưa có currency:**

```json
{
  "requestId": "req-legacy-001",
  "customerId": "customer-001",
  "sku": "BOOK-001",
  "quantity": 2
}
```

**API v2 — có currency:**

```json
{
  "requestId": "req-v2-001",
  "customerId": "customer-001",
  "sku": "BOOK-001",
  "quantity": 2,
  "currency": "VND"
}
```

Hai ID chỉ dùng minh họa. Khi test chạy song song, hãy thay bằng request ID riêng nhưng **giữ nguyên sự khác biệt cấu trúc JSON**.

| Trường hợp | Fixture phải biểu diễn | Cần xác nhận |
|---|---|---|
| v1 hợp lệ | **Không có** key `currency` | API v2 vẫn hỗ trợ hoặc từ chối theo compatibility policy |
| v2 hợp lệ | `"currency": "VND"` | Validation, chuyển đổi và ghi DB đúng |
| v2 thiếu field bắt buộc | Không có key `currency` | Trả lỗi đúng nếu v2 yêu cầu trường này |
| v2 gửi explicit null | `"currency": null` | Có khác trường hợp thiếu key hay không? |
| v2 gửi enum lạ | `"currency": "XYZ"` | Không âm thầm đổi thành currency hợp lệ |
| v2 sai kiểu | `"quantity": "two"` | Binding/validation trả lỗi hợp đồng |

**Không đánh đồng “thiếu field” với “field có giá trị null”.** Tùy cấu hình Jackson và bean validation, hai payload có thể đi qua các nhánh khác nhau. Test nên gửi JSON thực qua API khi cần kiểm tra wire contract, thay vì chỉ khởi tạo DTO rồi gọi service trực tiếp.

### Chỉ dữ liệu hợp lệ trong factory là chưa đủ

Factory hiện tại nên cung cấp trạng thái **hợp lệ** để các test lỗi tập trung thay một điều kiện. Nhưng khi có thay đổi breaking API, cần giữ các payload **không còn hợp lệ** có giá trị kiểm thử:

- Một client cũ đã được cam kết hỗ trợ trong giai đoạn nâng cấp.
- Một enum bị loại bỏ để kiểm chứng response lỗi rõ ràng.
- Một field đã đổi kiểu để kiểm chứng parser không im lặng làm mất dữ liệu.

Những fixture này không thuộc “happy path v2”; hãy đặt tên và chú thích như **legacy/negative/compatibility** để reviewer không nhầm là dữ liệu sai chưa được sửa.

## 10. Event fixture: phiên bản thông điệp và consumer contract

Trong kiểm thử tích hợp messaging, event fixture là **payload trên wire** mà consumer thực sự nhận, không chỉ một Java object được truyền trực tiếp vào phương thức listener.

Ví dụ hai revision của `OrderCreated`:

**Event v1:**

```json
{
  "schemaVersion": 1,
  "eventId": "event-001",
  "orderId": "order-001",
  "occurredAt": "2026-01-01T00:00:00Z"
}
```

**Event v2:**

```json
{
  "schemaVersion": 2,
  "eventId": "event-002",
  "orderId": "order-002",
  "currency": "VND",
  "occurredAt": "2026-01-01T00:00:00Z"
}
```

Đây là payload JSON minh họa, không phải một schema registry definition có sẵn. Với Avro, Protobuf hoặc JSON Schema, fixture phải tuân đúng cách encode, subject/version và cơ chế compatibility của hệ thống đó.

### Các câu hỏi phải được trả lời trước khi tạo test

1. Consumer v1 có được yêu cầu chấp nhận v2 không, và field lạ có bị bỏ qua hay từ chối?
2. Consumer v2 phải xử lý event v1 thế nào khi field `currency` vắng mặt?
3. Producer có phát đồng thời v1 và v2 trong một giai đoạn chuyển đổi không?
4. Khi event không parse được hoặc dùng schema version không hỗ trợ, hệ thống retry, dead-letter hay báo lỗi thế nào?
5. Có ràng buộc thứ tự theo `orderId`/Kafka key không? Điều gì xảy ra khi nhận trùng `eventId`?

Không được mặc định “thêm optional field chắc chắn backward-compatible”. Tính tương thích phụ thuộc định dạng và chính sách consumer, ví dụ một deserializer cấu hình từ chối unknown fields sẽ có hành vi khác một deserializer bỏ qua field lạ.

### Kiểm tra qua broker thật

Một bài test có thể:

1. Khởi chạy Kafka Testcontainers, cấu hình bootstrap servers cho Spring listener.
2. Gửi **JSON fixture v1 nguyên gốc** lên topic mà consumer thật subscribe, dùng `eventId` riêng cho scenario.
3. Chờ bằng polling có timeout để quan sát side effect trong database của consumer.
4. Lặp lại với v2; kiểm tra đúng quy tắc compatibility hoặc lỗi có chủ đích.
5. Gửi lại cùng `eventId` để kiểm tra idempotency, **đợi đủ bằng chứng lần giao lại đã được xử lý**, sau đó xác minh không có tác dụng phụ trùng.

```java
// Đoạn assertion minh họa sau khi fixture event đã được publish.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1L);
});
```

`await()` là Awaitility; `notificationRepository` và `eventId` là fixture của ứng dụng giả định. Ngưỡng 15 giây chỉ để minh họa giới hạn chờ trong CI, không phải SLA cố định. Một lời gọi trực tiếp tới `listener.handle(event)` không chứng minh deserialization, topic, consumer group hoặc offset/ack.

## 11. JUnit + Spring TestContext + Testcontainers: fixture theo schema hiện tại

Ví dụ sau kiểm chứng revision B với:

- HTTP endpoint thật ở Spring Boot `RANDOM_PORT`;
- PostgreSQL thật trong Testcontainers;
- Migrations tự chạy bằng cơ chế ứng dụng đã cấu hình;
- Một SKU fixture với currency VND;
- Request ID/SKU riêng để giảm ảnh hưởng chéo khi chạy CI.

**Giả định code của hệ thống:** `POST /orders` nhận `requestId`, `customerId`, `sku`, `quantity`, `currency` và trả `orderId`; database có `products(sku, status, currency)`, `orders(id, request_id, sku, quantity, currency)` và `outbox_events(aggregate_id, event_type)`. Các bảng do migration của dự án tạo. Inventory dependency, nếu được gọi từ nghiệp vụ, cần được stub/cấu hình để không gây lỗi ngoài mục tiêu của test.

```java
import com.fasterxml.jackson.databind.JsonNode;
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

import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CurrentSchemaFixtureIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void v2FixtureCreatesOrderAndOutbox() {
        String suffix = UUID.randomUUID().toString();
        String sku = "BOOK-" + suffix;
        String requestId = "it-" + suffix;

        // Given: dữ liệu parent/reference, KHÔNG insert order đang test.
        jdbc.update(
            "INSERT INTO products (sku, status, currency) VALUES (?, ?, ?)",
            sku, "ACTIVE", "VND"
        );

        var request = Map.of(
            "requestId", requestId,
            "customerId", "customer-001",
            "sku", sku,
            "quantity", 2,
            "currency", "VND"
        );

        // When: đi qua điểm vào HTTP công khai của dịch vụ.
        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        // Then: quan sát contract và dữ liệu đã commit.
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText()
        );

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND request_id = ? AND sku = ? " +
            "AND quantity = ? AND currency = ?",
            Long.class, orderId, requestId, sku, 2, "VND"
        );
        Long eventCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Long.class, orderId, "OrderCreated"
        );
        assertThat(orderCount).isEqualTo(1L);
        assertThat(eventCount).isEqualTo(1L);
    }
}
```

### Test này thực sự chứng minh điều gì?

- `@DynamicPropertySource` đưa URL/credential của PostgreSQL container vào Spring TestContext; **không** dựa vào cổng `localhost:5432` cố định.
- `RANDOM_PORT` và `TestRestTemplate` cho phép test đi qua HTTP binding, validation, controller, service và persistence của ứng dụng.
- Fixture chuẩn bị **sản phẩm đã có**, còn hành vi tạo `orders`/`outbox_events` được thực hiện qua public API.
- Assertion đọc SQL để kiểm chứng order lưu đúng `currency = VND` và có sự kiện outbox sau request; không chỉ kiểm tra service trả DTO.
- Suffix UUID giúp các lượt test khác nhau không vô tình dùng chung SKU/request ID.

### Những gì test chưa chứng minh

- Không chứng minh migration từ dữ liệu A lên B, vì class này chạy trên **schema hiện tại đã được migration**.
- Một happy path commit cả order và outbox **không chứng minh rollback** khi insert outbox thất bại; cần test tiêm lỗi đúng điểm trước commit.
- Outbox row tồn tại **không chứng minh Kafka đã nhận event** hoặc consumer đã xử lý.
- Không chứng minh API v1 vẫn được chấp nhận, consumer đọc được event v1, hoặc hệ thống an toàn khi nhiều request trùng key đồng thời.

**Độ tin cậy của ví dụ:** mã cần điều chỉnh theo schema, migrations, các DTO và dependency thực tế của dự án. Không coi ví dụ này là test đã được chạy hay được xác nhận compile trong một repository cụ thể.

## 12. Test migration từ fixture legacy: không tái tạo bằng schema mới

Một migration test nên có thiết kế **độc lập** với bài test nghiệp vụ trên schema hiện tại. Trình tự khuyến nghị:

```mermaid
flowchart LR
    C["PostgreSQL container trống"] --> M1["Apply migrations đến version A"]
    M1 --> F["Insert legacy fixture A"]
    F --> M2["Apply migrations A → B"]
    M2 --> Q["Query/assert dữ liệu được chuyển đổi"]
    Q --> N["Validate constraint và hành vi code B"]
```

Các assertion mẫu sau migration (giả định quy tắc được thống nhất là currency của legacy row này phải trở thành VND):

```sql
SELECT request_id, quantity, currency
FROM orders
WHERE request_id = 'legacy-order';

-- Kỳ vọng: một row, quantity vẫn 2, currency = 'VND'.
```

Ngoài giá trị row, nên kiểm tra **schema constraints** như `NOT NULL`, khóa ngoại và unique index thông qua các test sử dụng SQL/JDBC thật hoặc metadata phù hợp. Một migration có thể chạy không báo lỗi nhưng **chuyển đổi sai ý nghĩa dữ liệu**; cần assertion vào dữ liệu trước/sau chứ không chỉ gọi `migrate()` rồi assert “không ném exception”.

### Cẩn trọng với thứ tự migration

- Với Flyway, các versioned migrations có thứ tự rõ ràng và được ghi nhận trong schema history. Không sửa tùy tiện migration đã phát hành để “khiến test xanh”; bổ sung migration mới phù hợp chính sách.
- Với Liquibase, changeSets có ID/author và checksum; dữ liệu fixture cần được chạy ở điểm kiểm thử có chủ đích, không làm thay đổi lịch sử migration đã được triển khai.
- Với test upgrade, phải kiểm soát **điểm dừng version A**, sau đó mới chạy các bước tiếp theo; không để Spring auto-migrate toàn bộ trước khi insert legacy fixture.
- Nếu migration yêu cầu dữ liệu từ hệ thống ngoài để backfill, cần quy tắc và dependency test cụ thể; không tự gán giá trị tùy ý để làm qua constraint.

## 13. Fixture, transaction và dữ liệu chạy song song

Fixture được “phiên bản hóa” vẫn có thể gây flaky nếu nhiều test cùng ghi vào một database/schema hoặc dùng cùng event ID. Giải quyết cả **tính tương thích** lẫn **tính độc lập**.

| Tình huống | Rủi ro | Chiến lược |
|---|---|---|
| Hai test dùng cùng `requestId` cố định | Unique constraint conflict, test nhận nhầm order | ID riêng theo test; cùng ID chỉ bên trong scenario idempotency |
| Hai test seed cùng SKU mutable | Test A đổi trạng thái làm test B fail | SKU riêng hoặc reference data bất biến |
| `@AfterEach TRUNCATE orders` trên DB chung | Xóa row test khác | Cleanup theo owner/key hoặc container/schema riêng |
| Test HTTP được đánh dấu `@Transactional` | Nhầm rollback test thread với server transaction | Dùng cleanup độc lập, đọc row sau commit |
| Consumer Kafka nhận event cũ | Assertion pass/false fail không thuộc scenario | Topic/group hoặc offset quản lý rõ, lọc `eventId` |
| Test bị ảnh hưởng clock/timezone hiện tại | Fixture không deterministic | Inject `Clock` hoặc dùng instant cố định khi hợp đồng cho phép |
| Fixture snapshot phụ thuộc thứ tự DB | Test pass ngẫu nhiên hoặc false fail | Query theo key, assert row content; không dựa vào implicit order |
| Container bị dừng nhưng Spring context cache | DataSource trỏ tới endpoint cũ | Đồng bộ lifecycle container và context |

### Transaction: hiểu rõ lúc nào dữ liệu được commit

Trong test Spring gọi repository ở **cùng thread**, `@Transactional` của test có thể rollback ở cuối test. Nhưng với `@SpringBootTest(RANDOM_PORT)`, HTTP request chạy ở **server thread** với transaction nghiệp vụ riêng. Rollback ở test thread **không xóa row server đã commit**.

Test transaction failure phải dựng fixture hợp lệ, tiêm lỗi vào đúng phần tử transaction, xác nhận request thất bại rồi query bằng kết nối/transaction độc lập. Nếu request bị từ chối ngay ở validation trước khi insert, test **không chứng minh rollback** của database.

### Chọn phạm vi cô lập

1. **Container/schema riêng** cho bài kiểm thử migration hoặc destructive operations.
2. **Test class/suite dùng chung container** khi có key dữ liệu riêng và cleanup đúng scope.
3. **Thư mục tạm JUnit `@TempDir`** khi fixture là file JSON/CSV; không hard-code đường dẫn `/tmp/fixture.json`.
4. **Kafka topic/group riêng** cho bài consumer độc lập, nếu môi trường broker được chia sẻ. Trong scenario redelivery phải giữ nguyên event ID để kiểm tra đúng hành vi chống trùng.

Không cần tạo một PostgreSQL container cho mỗi assertion nhỏ nếu chi phí CI không hợp lý; nhưng **bài test migration** có trạng thái schema đang thay đổi thường phù hợp với database/container riêng.

## 14. Quy trình cập nhật fixture khi yêu cầu hoặc schema thay đổi

Khi nhận thay đổi, đừng bắt đầu bằng việc sửa tất cả JSON/SQL cho build xanh. Hãy đi theo trình tự:

1. **Xác định thay đổi gốc:** requirement ID/revision, migration, API/event schema, code version và giai đoạn triển khai.
2. **Tìm các fixture phụ thuộc:** catalog ánh xạ request, SQL seed, event payload, snapshot legacy, fixture factory.
3. **Phân loại fixture:** baseline hiện tại cần nâng cấp, fixture legacy phải giữ, hoặc fixture lỗi cần cập nhật expected outcome.
4. **Viết lại expected behavior theo hợp đồng:** status HTTP, giá trị persisted, event schema, fallback khi thiếu field, migration backfill.
5. **Chạy test ở ranh giới thật:** DB migration trên PostgreSQL, API qua HTTP, messaging qua Kafka nếu chính hợp đồng liên quan.
6. **Kiểm tra cả case dương và âm:** schema mới hợp lệ; schema cũ còn được hỗ trợ hay bị từ chối đúng hợp đồng.
7. **Đối chiếu CI và cleanup:** key riêng, readiness, timeouts, container lifecycle; quan sát kết quả của chính scenario.
8. **Review và lưu dấu vết:** ghi lý do đổi fixture và requirement/migration tương ứng trong thay đổi code hoặc pull request.

### Khi nào được xóa fixture legacy?

Chỉ khi đã xác định rõ **hợp đồng hoặc kế hoạch chuyển đổi không còn yêu cầu** kiểm tra dữ liệu/phiên bản đó và đã có người sở hữu xác nhận. Ví dụ API v1 chính thức ngừng hỗ trợ, không có client cũ nào còn được cam kết và migration từ phiên bản lưu trữ cũ không còn là đường nâng cấp được hỗ trợ.

Việc “fixture cũ làm test fail” **không phải** lý do đủ để xóa nó. Fail có thể là tín hiệu phá vỡ backward compatibility hoặc hỏng migration.

## 15. Các phản ví dụ thường khiến test xanh giả

| Cách làm | Vấn đề | Cách sửa |
|---|---|---|
| Sửa JSON v1 thành v2 mỗi khi DTO đổi | Mất bằng chứng tương thích với client cũ | Giữ fixture v1; tạo fixture v2 độc lập |
| Dùng `ddl-auto=create-drop` để bỏ qua migration lỗi | Schema test khác production | Chạy Flyway/Liquibase trên PostgreSQL thật |
| Dùng H2 để xác nhận SQL PostgreSQL production | Dialect, constraint và transaction khác | PostgreSQL Testcontainers |
| Seed quá nhiều dữ liệu không có tên/nguồn | Khó biết record nào ảnh hưởng assertion | Fixture tối thiểu, có ID/requirement |
| Dùng production dump làm fixture mặc định | Rủi ro dữ liệu nhạy cảm, khó tái lập | Dữ liệu tổng hợp và reference seed rõ ràng |
| Tự insert order rồi test “API tạo order” | Bỏ qua đường hành vi cần kiểm chứng | Chỉ seed sản phẩm, gọi HTTP API để tạo order |
| Tự động điền field mới vào mọi payload | Không test request thiếu field/legacy | Giữ raw JSON fixture tương thích |
| `INSERT ... ON CONFLICT DO NOTHING` cho mọi record | Che lỗi hoặc tái dùng row sai | Ràng buộc seed và verify trạng thái |
| Dùng `Thread.sleep` chờ consumer | Test flaky và kết luận quá sớm | Poll side effect theo event ID với timeout |
| Đếm `SELECT COUNT(*) FROM orders` | Có thể đếm row test khác | Lọc theo request ID và thuộc tính cần kiểm chứng |

**Một nguyên tắc review:** mỗi fixture nên tồn tại vì một **điều kiện kiểm thử có thể phát biểu được**. Nếu một field thay đổi nhưng không ai giải thích được nó hỗ trợ requirement nào, hãy làm rõ trước khi sửa baseline.

## 16. Bài thực hành: nâng cấp Orders từ revision A lên B

**Bối cảnh:** một hệ thống đặt hàng có PostgreSQL schema A với `orders(id, request_id, sku, quantity)`. Yêu cầu mới là ghi `currency`, hiện cho phép VND. Event `OrderCreated` v2 thêm currency. Dịch vụ dùng Spring Boot, Testcontainers, Flyway và Kafka.

### Nhiệm vụ

1. Viết **hai fixture**: dữ liệu legacy ở schema A và dữ liệu hợp lệ theo revision B. Chỉ rõ vì sao chúng không nên được ghi trên cùng một schema tại cùng thời điểm test.
2. Xây dựng test **A → B migration**: DB ở schema A, seed legacy row, chạy migration nâng cấp, kiểm tra số lượng row, giá trị được bảo toàn và currency được suy ra đúng yêu cầu.
3. Viết **factory request v2** có baseline hợp lệ và các biến thể currency thiếu, null, sai enum; tách test API v1 tương thích theo policy được phê duyệt.
4. Viết một **integration test HTTP → PostgreSQL** dựa trên Testcontainers: seed SKU, gọi `POST /orders`, assert `201` và dữ liệu order/outbox sau commit.
5. Tạo **event v1/v2 fixtures**, publish qua Kafka; xác định consumer phải xử lý hoặc từ chối mỗi version thế nào. Gửi lại cùng event ID để kiểm tra tác dụng phụ không trùng.
6. Thiết kế fixture/cleanup cho **hai CI jobs chạy đồng thời**: request ID, SKU, event ID, topic/group, schema và container lifecycle.
7. Lập ma trận truy vết **requirement → fixture → test → oracle**, chỉ ra các trường hợp chưa được kiểm chứng.

### Gợi ý bảng nghiệm thu

| Scenario | Fixture | Đường thực thi | Oracle |
|---|---|---|---|
| `MIG-A-B` | Legacy rows ở schema A | Flyway/Liquibase upgrade trên PostgreSQL | Dữ liệu cũ đúng sau backfill; constraint mới hợp lệ |
| `API-B-OK` | Product B + request v2 hợp lệ | HTTP → Spring → PostgreSQL | `201`; order currency VND; 1 outbox |
| `API-B-NULL` | Request v2 currency null | HTTP → validation | Lỗi theo hợp đồng; không tạo order/event |
| `API-A-COMPAT` | Raw request v1 | HTTP v2 endpoint nếu có cam kết hỗ trợ | Phản hồi/fallback đúng compatibility policy |
| `EVENT-V1` | Raw `OrderCreated` v1 | Kafka → consumer | Tương thích hoặc từ chối có kiểm soát theo hợp đồng |
| `EVENT-V2-REPLAY` | v2 với event ID không đổi | Kafka → consumer → persistence | Một tác dụng phụ logic sau hai lần giao |

**Tiêu chí đạt:** mỗi fixture ghi rõ revision của schema/hợp đồng/yêu cầu, được tạo ở **đúng thời điểm** so với migration, dùng ID có phạm vi, và có assertion đọc kết quả thật. Khi có bất đồng về fallback currency hoặc xử lý event v1, người học phải nêu vấn đề cần xác nhận thay vì tự đoán để làm test xanh.

## 17. Checklist review fixture trước khi đưa vào CI

- [ ] Fixture có tên mang ý nghĩa nghiệp vụ, requirement ID/revision và phạm vi áp dụng.
- [ ] Đã phân biệt DB migration version, API/event schema version, requirement revision và fixture variant.
- [ ] Test nghiệp vụ chỉ seed dữ liệu **sau khi migration hiện hành** hoàn tất.
- [ ] Test upgrade dựng **schema cũ + legacy data trước**, rồi mới áp dụng migration mới.
- [ ] Không sửa mất fixture legacy nếu còn yêu cầu backward compatibility.
- [ ] JSON API phân biệt **vắng field**, **null**, **giá trị sai kiểu** và giá trị biên.
- [ ] Event fixtures có version, event ID, payload/key đúng hợp đồng; test messaging qua broker nếu đó là ranh giới mục tiêu.
- [ ] Fixture factory có baseline hợp lệ và thay đổi từng field có chủ đích; không tự động che case legacy.
- [ ] SQL seed ghi rõ danh sách cột, bảo đảm khóa ngoại/unique constraint và dữ liệu tham chiếu.
- [ ] Test dùng PostgreSQL thật và migrations khi mục tiêu là mapping, schema hoặc transaction.
- [ ] Dữ liệu/request/event ID riêng theo scenario; cleanup không xóa dữ liệu của test khác.
- [ ] Transaction rollback của test thread không bị nhầm với commit của HTTP server.
- [ ] Async assertions có timeout và chờ bằng chứng hoàn tất, không dùng sleep cố định.
- [ ] Mọi thay đổi fixture có lý do gắn với requirement, contract hoặc migration cụ thể.
- [ ] Có ma trận truy vết fixture → scenario → oracle và biết rõ các chỗ chưa được chứng minh.

**Ghi nhớ:** Fixture tốt không phải tập dữ liệu “luôn hợp lệ bất kể version nào”, mà là **tiền điều kiện có mục đích, gắn với schema/hợp đồng/yêu cầu cụ thể và có bằng chứng kiểm chứng rõ ràng**. Hãy bảo vệ dữ liệu legacy cần cho test nâng cấp, cập nhật baseline cho schema hiện tại, sử dụng Testcontainers để chạy phụ thuộc thật và cô lập fixture để CI có thể chạy lại mà không nhiễm trạng thái.
