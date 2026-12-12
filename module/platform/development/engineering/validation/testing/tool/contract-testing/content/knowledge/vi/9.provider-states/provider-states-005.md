# Chuẩn bị trường hợp dữ liệu tồn tại, không tồn tại và không hợp lệ

Một bài kiểm thử hợp đồng có thể mô tả chính xác request và response nhưng vẫn cho kết quả thất thường nếu dữ liệu phía provider không được chuẩn bị đúng. Hôm nay `GET /v1/items/SKU-42` trả `200`, ngày mai lại trả `404` vì bản ghi bị xóa; một kịch bản `POST /v1/reservations` dự kiến trả lỗi nghiệp vụ `422` lại nhận `500` vì kho dữ liệu test không có sản phẩm cần kiểm tra.

Trong Pact, **provider state** là tên của điều kiện phải có *trước khi* công cụ provider verification gửi request vào provider thật. Một state handler trong provider test chịu trách nhiệm thiết lập điều kiện đó. Bài này tập trung vào ba nhóm kịch bản thường gặp:

1. **Dữ liệu tồn tại và hợp lệ:** tạo đúng bản ghi, quan hệ và quyền truy cập để request thành công.
2. **Dữ liệu không tồn tại:** chủ động bảo đảm đối tượng không có trong phạm vi truy vấn, để xác minh lỗi `404` hoặc hành vi đã thỏa thuận.
3. **Dữ liệu không hợp lệ:** tạo dữ liệu tồn tại nhưng vi phạm quy tắc nghiệp vụ; đồng thời phân biệt loại này với **request không hợp lệ** do consumer gửi.

Đây là chủ đề thuộc chương **Trạng thái provider**, trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Mục tiêu thực hành là xây dựng provider verification có thể lặp lại trong Java/Spring, sử dụng Pact JVM, đưa kết quả lên Pact Broker và áp dụng tư duy cô lập dữ liệu tương tự khi dùng Spring Cloud Contract Verifier.

## 1. Provider state không phải response mock

Một interaction HTTP trong Pact có thể nói:

```text
Given: "SKU-42 exists and is available in tenant-a"
When:  GET /v1/items/SKU-42
Then:  HTTP 200 with the item information
```

Phần **Given** không tự làm cơ sở dữ liệu xuất hiện sản phẩm. Pact provider verifier đọc pact, tìm provider state handler có tên tương ứng và cho handler chạy trước interaction. Sau đó công cụ gửi HTTP request đến provider đang được kiểm thử và so khớp response thực.

```mermaid
flowchart TD
    A[Consumer test tạo Pact] --> B[Pact file / Pact Broker]
    B --> C[Provider verification]
    C --> D[Chọn interaction và provider state]
    D --> E[State handler chuẩn bị dữ liệu test]
    E --> F[HTTP request tới provider Spring thật]
    F --> G[Controller -> service -> dữ liệu/gateway test]
    G --> H[HTTP response thực]
    H --> I[So khớp Pact và báo kết quả]
```

Điều quan trọng là **controller, request mapping, validation, serialization và logic nghiệp vụ cần xác minh vẫn chạy thật**. State handler chỉ tạo *điều kiện kiểm thử*, không được dựng sẵn một response giả rồi thay thế toàn bộ controller để mọi contract luôn xanh.

### 1.1. Phân biệt ba loại trạng thái

| Loại tình huống | Điều cần chuẩn bị trước request | Kỳ vọng HTTP minh họa |
|---|---|---|
| Có dữ liệu hợp lệ | SKU-42 thuộc `tenant-a`, active, đủ tồn kho | `200` hoặc `201` |
| Không có dữ liệu | SKU-MISSING chắc chắn không có trong `tenant-a` | `404` |
| Có dữ liệu nhưng nghiệp vụ không cho phép | SKU-BLOCKED tồn tại và có trạng thái `DISCONTINUED` | `422` theo hợp đồng ví dụ |
| Request không hợp lệ | Không nhất thiết cần dữ liệu “hỏng”; request mang `quantity=0` | `400` theo hợp đồng ví dụ |

**Các mã `400`, `404`, `409` và `422` là lựa chọn thiết kế API**, không phải Pact tự áp đặt. Bài dùng `400` cho request vi phạm validation, `404` cho SKU không tồn tại và `422` cho sản phẩm đã ngừng bán, nhưng hệ thống thực phải dựa trên quy ước đã được consumer/provider thống nhất.

## 2. Ví dụ xuyên suốt: checkout và inventory-service

Giả sử `checkout-service` (consumer) gọi `inventory-service` (provider). Provider có hai endpoint:

```http
GET /v1/items/{sku}
X-Tenant-Id: tenant-a
Accept: application/json
```

và:

```http
POST /v1/reservations
X-Tenant-Id: tenant-a
Content-Type: application/json
Accept: application/json

{"sku":"SKU-42","quantity":2}
```

Bản ghi test tiêu biểu:

```text
tenantId       = tenant-a
sku            = SKU-42
status         = ACTIVE
availableUnits = 10
unitPrice      = 125000
currency       = VND
```

Tạo các interaction riêng thay vì biến một interaction thành “có lúc `200`, có lúc `404`”:

| Interaction | Given | When | Then |
|---|---|---|---|
| Lấy SKU có thật | SKU-42 tồn tại, ACTIVE trong tenant-a | `GET /v1/items/SKU-42` | `200`, JSON sản phẩm |
| Lấy SKU không tồn tại | SKU-MISSING vắng mặt trong tenant-a | `GET /v1/items/SKU-MISSING` | `404`, JSON lỗi |
| Đặt giữ hàng thành công | SKU-42 tồn tại, ACTIVE, còn đủ hàng | `POST` quantity 2 | `201`, JSON reservation |
| Đặt giữ SKU đã ngừng bán | SKU-BLOCKED tồn tại, DISCONTINUED | `POST` quantity 1 | `422`, mã lỗi `ITEM_DISCONTINUED` |
| Gửi quantity không hợp lệ | SKU-42 tồn tại, ACTIVE | `POST` quantity 0 | `400`, mã lỗi `INVALID_QUANTITY` |

Một Pact interaction không kiểm tra toàn bộ phương án xử lý lỗi của provider. Chỉ đưa vào pact những luồng mà **consumer thực sự dùng hoặc phải xử lý đúng**; phần validate mọi giá trị biên ngoài phạm vi tiêu thụ có thể nằm trong provider test riêng.

## 3. Thiết kế state theo điều kiện nghiệp vụ, không theo response

Một tên state tốt mô tả **điều kiện đầu vào**:

- `SKU-42 exists and is active in tenant-a`.
- `SKU-MISSING is absent from tenant-a`.
- `SKU-BLOCKED is discontinued in tenant-a`.
- `SKU-42 is available with at least two units in tenant-a`.

Tên kém:

- `Return HTTP 200`.
- `Mock GET item response`.
- `Make Pact green`.
- `Throw validation exception`.

Tên kém thường mô tả **kết quả phải xuất hiện** thay vì tiền điều kiện. Nó khuyến khích state handler can thiệp vào response hoặc bypass logic provider thật.

### 3.1. State không phải bước trong một kịch bản tuần tự

Đừng thiết kế:

```text
Interaction A: create item SKU-42
Interaction B: retrieve item SKU-42 created by A
Interaction C: delete item SKU-42 after B
```

Pact provider verification không bảo đảm các interaction luôn chạy theo một thứ tự cố định, và test có thể được thực thi song song. Thay vào đó, **mỗi interaction tự khai báo state và tự nhận đủ dữ liệu để chạy độc lập**.

Đối với `GET` một item đã có, state handler chủ động upsert item; đối với `404`, handler chủ động xóa hoặc bảo đảm vắng mặt item. Không đặt niềm tin vào dữ liệu còn sót từ test khác.

### 3.2. State mang ý nghĩa consumer hiểu được

Consumer không cần biết bảng provider là `inventory_items_v2` hay `item_snapshot`. Nó cần biết điều kiện nghiệp vụ như “sản phẩm đang bán và đủ hàng”. State handler là nơi **dịch điều kiện đó thành fixture cụ thể** trong kiến trúc provider.

Khi provider thay đổi cách lưu dữ liệu, pact vẫn có thể giữ nguyên tên state. Nhóm provider chỉ sửa cách setup fixture mà không buộc consumer hiểu chi tiết database nội bộ.

## 4. Chuẩn bị dữ liệu tồn tại và hợp lệ

Với interaction lấy SKU-42 thành công, fixture phải tạo đủ dữ liệu cho toàn bộ đường đi được kiểm tra.

Ví dụ database test có bản ghi:

```sql
INSERT INTO inventory_item (
    tenant_id, sku, status, available_units, unit_price, currency
) VALUES (
    'tenant-a', 'SKU-42', 'ACTIVE', 10, 125000, 'VND'
);
```

Đây chỉ là ví dụ SQL; schema, khóa chính, constraint, cách seed dữ liệu phải phù hợp với provider thật. **Không chạy trực tiếp ví dụ SQL trên cơ sở dữ liệu chia sẻ hoặc production.**

Trong Java/Spring, một fixture service có thể cung cấp API nghiệp vụ rõ ràng:

```java
@Component
class InventoryContractFixtures {
    private final InventoryTestRepository repository;

    InventoryContractFixtures(InventoryTestRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void upsertActiveItem(
            String tenantId,
            String sku,
            int availableUnits) {

        repository.deleteByTenantAndSku(tenantId, sku);

        repository.save(new InventoryItem(
            tenantId,
            sku,
            ItemStatus.ACTIVE,
            availableUnits,
            new BigDecimal("125000"),
            "VND"
        ));
    }

    @Transactional
    public void removeItem(String tenantId, String sku) {
        repository.deleteByTenantAndSku(tenantId, sku);
    }

    @Transactional
    public void upsertDiscontinuedItem(
            String tenantId,
            String sku) {

        repository.deleteByTenantAndSku(tenantId, sku);

        repository.save(new InventoryItem(
            tenantId,
            sku,
            ItemStatus.DISCONTINUED,
            5,
            new BigDecimal("125000"),
            "VND"
        ));
    }
}
```

`InventoryTestRepository`, `InventoryItem` và `ItemStatus` là các loại minh họa của ứng dụng, **không phải API của Pact**. Nếu triển khai với Spring Data/JPA, cần cung cấp định nghĩa entity, repository, transaction và cách xử lý khóa/cascade phù hợp với schema thật.

Điểm quan trọng là mỗi phương thức:

1. **Thiết lập giá trị xác định**, không phụ thuộc dữ liệu có sẵn.
2. Dùng tenant và SKU cụ thể của interaction.
3. Có thể gọi lại mà không tạo trùng/vi phạm unique key.
4. Commit đủ sớm để HTTP request của verifier nhìn thấy.
5. Không sửa dữ liệu thuộc môi trường hoặc test khác.

### 4.1. “Có dữ liệu” không đồng nghĩa với “đủ điều kiện”

Một SKU có thể tồn tại trong bảng nhưng:

- thuộc tenant khác;
- bị `DISCONTINUED`;
- có `availableUnits=0`;
- giá/currency chưa được cấu hình;
- kho đang khóa hoặc chưa đồng bộ.

Nếu pact mong `201` khi giữ hàng, fixture cần bảo đảm **các điều kiện để kết quả đó xảy ra** chứ không chỉ tạo một row. Nếu state nói “available with at least two units”, trạng thái sau setup phải thực sự có ít nhất hai đơn vị theo đúng nguồn dữ liệu service sử dụng.

## 5. Chuẩn bị dữ liệu không tồn tại: vắng mặt phải là sự thật

Kịch bản `GET /v1/items/SKU-MISSING` trả `404` thường bị viết qua loa: “chọn một SKU lạ chắc không có”. Việc chọn tên lạ **không bảo đảm** nó không xuất hiện trong DB test, cache hoặc dữ liệu seed từ lần chạy khác.

State handler cần chủ động làm cho điều kiện vắng mặt đúng:

```java
@State("SKU-MISSING is absent from tenant-a")
void missingItem() {
    fixtures.removeItem("tenant-a", "SKU-MISSING");
}
```

**Lưu ý:** Phương thức trên mới xử lý repository/bảng mà fixture biết. Nếu provider dùng read-through cache hoặc search index, phải bảo đảm các lớp đó cũng không còn bản ghi. Không được bỏ qua một nguồn dữ liệu quan trọng khiến endpoint vẫn trả `200`.

### 5.1. Những biến thể “không tồn tại” khác nhau

| Tình huống | Ý nghĩa | Có nhất thiết cùng HTTP status? |
|---|---|---|
| SKU không có trong bất cứ tenant nào | Không tồn tại toàn hệ thống | Tùy API, thường `404` |
| SKU có nhưng chỉ thuộc tenant-b | Không tồn tại **đối với tenant-a** | Có thể `404` để tránh lộ dữ liệu |
| SKU đã xóa mềm | Còn row nhưng ẩn với caller | Tùy chính sách, có thể `404` |
| SKU đã hết hàng | SKU tồn tại nhưng `availableUnits=0` | Không nên tự gọi là “không tồn tại” |
| SKU có thật nhưng người gọi không có quyền | Vấn đề quyền truy cập | `403` hoặc `404` theo chính sách tránh lộ thông tin |
| Path SKU sai định dạng | Request invalid | Có thể `400`, không tự đồng nhất với `404` |

Một state tên `SKU-MISSING is absent from tenant-a` **chỉ khẳng định sự vắng mặt trong phạm vi truy vấn**. Không suy ra endpoint đang phải dùng `404` cho cả “không có quyền” và “đã xóa mềm” nếu hai trường hợp chưa được consumer/provider thỏa thuận.

### 5.2. Đừng mock method “find” luôn trả empty

Thay `InventoryService.findItem(...)` bằng mock trả `Optional.empty()` có thể khiến response `404` xuất hiện nhưng bỏ qua:

- lọc tenant;
- điều kiện xóa mềm;
- mapping entity → domain;
- quyền truy cập/ủy quyền;
- truy vấn thật.

Nếu mục tiêu của contract là xác minh toàn bộ inbound HTTP và quy tắc chọn dữ liệu của provider, nên dùng test DB/fixture thật. Mock repository/service chỉ có ý nghĩa khi nhóm **cố ý thu hẹp ranh giới verification**, và cần test khác bảo vệ phần bị thay thế.

## 6. Dữ liệu không hợp lệ: phân biệt trạng thái nghiệp vụ với request sai

Cụm từ “invalid data” thường trộn ba loại khác nhau:

1. **Request không hợp lệ:** input trên wire sai schema, kiểu hoặc ràng buộc đầu vào.
2. **Entity có thật nhưng trạng thái nghiệp vụ không cho phép thao tác:** SKU đã ngừng bán, hết hàng, bị khóa.
3. **Dữ liệu nội bộ hỏng/bất nhất:** thiếu foreign key, trạng thái sai enum, timestamp lỗi, giá âm dù schema cấm.

Chúng không nên được đưa vào cùng một provider state.

### 6.1. Request invalid: Pact mô tả input, state chuẩn bị nền nếu cần

Interaction `POST /v1/reservations` với body:

```json
{
  "sku": "SKU-42",
  "quantity": 0
}
```

Giả sử API yêu cầu `quantity >= 1` và trả `400` với:

```json
{
  "code": "INVALID_QUANTITY",
  "message": "Quantity must be positive"
}
```

Lỗi ở **body request**, do consumer test mô tả, không phải một sản phẩm “không hợp lệ” cần seed. Provider state vẫn có thể là `SKU-42 exists and is active in tenant-a` để tránh một lỗi `404` không liên quan che mất bước validation.

Nếu validation chạy trước khi truy cập DB, kịch bản có thể không cần provider state nào. Tùy kiến trúc provider, quyết định được thể hiện bằng pact interaction và test setup phù hợp, không tạo state dư thừa chỉ cho có.

### 6.2. Entity tồn tại nhưng không đáp ứng điều kiện nghiệp vụ

Với body hợp lệ:

```json
{
  "sku": "SKU-BLOCKED",
  "quantity": 1
}
```

State:

```text
SKU-BLOCKED is discontinued in tenant-a
```

Dữ liệu:

```text
tenantId       = tenant-a
sku            = SKU-BLOCKED
status         = DISCONTINUED
availableUnits = 5
```

Theo hợp đồng ví dụ, provider trả `422`:

```json
{
  "code": "ITEM_DISCONTINUED",
  "message": "This item is no longer available"
}
```

State handler:

```java
@State("SKU-BLOCKED is discontinued in tenant-a")
void discontinuedItem() {
    fixtures.upsertDiscontinuedItem(
        "tenant-a",
        "SKU-BLOCKED"
    );
}
```

Ở đây **SKU phải thực sự tồn tại**; nếu handler xóa SKU thì endpoint có thể trả `404`, không kiểm tra được nhánh lỗi `ITEM_DISCONTINUED`.

### 6.3. Dữ liệu nội bộ thực sự không hợp lệ

Giả sử database có constraint `available_units >= 0`, nhưng bạn muốn kiểm tra hệ thống chịu được một bản ghi có `-1`. Không nên **vô hiệu hóa constraint production trong test DB chỉ để cho fixture chèn dữ liệu bất thường**, vì điều đó biến môi trường verification thành một provider khác.

Thay vào đó, xem invalid state phát sinh ở đâu:

- Nếu nằm ở **response của một hệ thống upstream** mà provider phải chống chịu, có thể fake upstream adapter để trả dữ liệu hỏng.
- Nếu chỉ là lỗi nội bộ không thể xảy ra theo schema, có thể ưu tiên unit/integration test cho phòng vệ thay vì cố tạo provider state.
- Nếu dữ liệu legacy thực tế có thể chứa bất nhất, chuẩn bị fixture bằng con đường hợp lệ hoặc môi trường kiểm thử có schema/khả năng tái tạo điều kiện thật, rồi kiểm tra hành vi được thỏa thuận.

Không nên phát biểu “provider luôn trả `422` cho mọi dữ liệu không hợp lệ”; response phụ thuộc vào **nguồn lỗi, tầng phát hiện, chính sách API và trạng thái nghiệp vụ**.

## 7. Định nghĩa pact cho ba nhánh chính

Pact JVM consumer test mô tả các interaction mà `checkout-service` thực sự cần. Những snippet dưới đây minh họa API DSL phổ biến; cần đối chiếu với **Pact JVM version đang ghim**, đặc biệt với overload matcher/`@Pact` và định dạng pact specification.

### 7.1. Item tồn tại: HTTP 200

```java
@Pact(consumer = "checkout-service")
RequestResponsePact itemExists(PactDslWithProvider p) {
    return p
        .given("SKU-42 exists and is active in tenant-a")
        .uponReceiving("checkout reads an available item")
        .path("/v1/items/SKU-42")
        .method("GET")
        .headers(Map.of(
            "X-Tenant-Id", "tenant-a",
            "Accept", "application/json"
        ))
        .willRespondWith()
        .status(200)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerType("availableUnits", 10)
            .stringValue("currency", "VND"))
        .toPact();
}
```

`integerType("availableUnits", 10)` chủ yếu bảo vệ kiểu số nguyên, **không nhất thiết đòi đúng số lượng 10**. Nếu consumer dựa vào tồn kho tối thiểu hoặc đúng con số, cần matcher/quy tắc bổ sung phù hợp, hoặc kiểm tra nghiệp vụ chuyên biệt.

### 7.2. Item không tồn tại: HTTP 404

```java
@Pact(consumer = "checkout-service")
RequestResponsePact itemMissing(PactDslWithProvider p) {
    return p
        .given("SKU-MISSING is absent from tenant-a")
        .uponReceiving("checkout reads a missing item")
        .path("/v1/items/SKU-MISSING")
        .method("GET")
        .headers(Map.of(
            "X-Tenant-Id", "tenant-a",
            "Accept", "application/json"
        ))
        .willRespondWith()
        .status(404)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body("""
            {
              "code": "ITEM_NOT_FOUND"
            }
            """)
        .toPact();
}
```

Không cần khóa một `message` tùy biến, stack trace hoặc timestamp nếu consumer chỉ đọc `code`. Nếu API response có nhiều thông tin hơn, hợp đồng có thể tập trung vào những trường mà consumer thực sự sử dụng.

### 7.3. Item tồn tại nhưng discontinued: HTTP 422

```java
@Pact(consumer = "checkout-service")
RequestResponsePact itemDiscontinued(PactDslWithProvider p) {
    return p
        .given("SKU-BLOCKED is discontinued in tenant-a")
        .uponReceiving("checkout tries to reserve discontinued item")
        .path("/v1/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "X-Tenant-Id", "tenant-a"
        ))
        .body("""
            {
              "sku": "SKU-BLOCKED",
              "quantity": 1
            }
            """)
        .willRespondWith()
        .status(422)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body("""
            {
              "code": "ITEM_DISCONTINUED"
            }
            """)
        .toPact();
}
```

Nếu API quy ước `409 Conflict` thay cho `422`, định nghĩa pact và provider phải dùng `409` theo thỏa thuận. Không đổi `422` thành `409` chỉ để né một mismatch mà chưa xác định điều consumer cần xử lý.

### 7.4. Request quantity sai: HTTP 400

```java
@Pact(consumer = "checkout-service")
RequestResponsePact invalidQuantity(PactDslWithProvider p) {
    return p
        .given("SKU-42 exists and is active in tenant-a")
        .uponReceiving("checkout sends invalid quantity")
        .path("/v1/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "X-Tenant-Id", "tenant-a"
        ))
        .body("""
            {
              "sku": "SKU-42",
              "quantity": 0
            }
            """)
        .willRespondWith()
        .status(400)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body("""
            {
              "code": "INVALID_QUANTITY"
            }
            """)
        .toPact();
}
```

Pact interaction này chỉ phù hợp khi consumer thực sự có nhu cầu bảo vệ nhánh lỗi quantity=0 — ví dụ consumer có thể nhận input chưa được kiểm tra và xử lý `400`. Nếu consumer luôn chặn lỗi này từ đầu, provider validation test có thể phù hợp hơn; tránh tạo hàng loạt pact cho input consumer không bao giờ gửi.

## 8. Provider verification với JUnit 5 và Spring Boot

Một bộ provider verification dùng Pact JVM/JUnit 5 có thể khởi động ứng dụng Spring thật trên random port và gửi HTTP request do Pact verifier tạo.

Ví dụ **khung tích hợp**:

```java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryContractFixtures fixtures;

    @BeforeEach
    void beforeEach(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @State("SKU-42 exists and is active in tenant-a")
    void activeItem() {
        fixtures.upsertActiveItem(
            "tenant-a", "SKU-42", 10
        );
    }

    @State("SKU-MISSING is absent from tenant-a")
    void missingItem() {
        fixtures.removeItem(
            "tenant-a", "SKU-MISSING"
        );
    }

    @State("SKU-BLOCKED is discontinued in tenant-a")
    void discontinuedItem() {
        fixtures.upsertDiscontinuedItem(
            "tenant-a", "SKU-BLOCKED"
        );
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class
    )
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Các imports, dependency Maven/Gradle, cấu hình data source, fixture và pact file được lược bỏ. `@PactFolder("pacts")` dùng pact cục bộ để minh họa; pipeline thực tế có thể dùng `@PactBroker` và selectors phù hợp. **Không dùng đồng thời nhiều nguồn pact một cách mập mờ**. Phiên bản và package của extension, annotation và target cần kiểm tra với dòng Pact JVM đang dùng.

### 8.1. Vì sao dùng HTTP target thật?

`HttpTestTarget` khiến verifier gửi request HTTP tới ứng dụng Spring đang chạy. Nhờ đó, bài verification có thể bao phủ:

- URL routing và HTTP method;
- request header/body parsing;
- bean validation và exception handling;
- controller/service logic;
- serialization response.

Các outbound dependency phía sau provider có thể được thay thế có kiểm soát, nhưng **không được mock chính response của controller đang cần verify**.

### 8.2. Handler được gọi trước interaction, không phải trước toàn bộ suite

Không nên gộp tất cả trạng thái vào một `@BeforeAll` và trông chờ thứ tự interaction. `@State` phải tái lập đúng điều kiện từng kịch bản. Một interaction có nhiều provider states (nếu công cụ/specification hỗ trợ) cần được thiết kế tránh xung đột và có quy tắc setup rõ ràng.

Trong ví dụ, `activeItem()` có thể dùng cho cả case `200` và case `400` vì cả hai cần một SKU hợp lệ, nhưng **request khác nhau** quyết định nhánh response. Điều này minh họa đúng ranh giới giữa state và input.

## 9. Gắn provider state với tên, tham số và dữ liệu động

Một đội có nhiều SKU hoặc tenant không nên viết 200 handler gần giống nhau chỉ vì ID khác nhau. Tùy Pact JVM và specification, state có thể mang **parameters**; provider state handler có thể đọc map tham số để tạo fixture tương ứng.

Ví dụ khái niệm:

```text
Given: "an active item exists"
Parameters:
  tenantId: "tenant-a"
  sku: "SKU-42"
  stock: 10
```

Provider handler theo ý tưởng:

```java
@State("an active item exists")
void activeItemWithParameters(Map<String, Object> params) {
    String tenantId = (String) params.get("tenantId");
    String sku = (String) params.get("sku");
    int stock = ((Number) params.get("stock")).intValue();

    fixtures.upsertActiveItem(
        tenantId,
        sku,
        stock
    );
}
```

Đây là mẫu định hướng; chữ ký handler, cách truyền state parameters và cơ chế coerce type phụ thuộc phiên bản Pact JVM/test framework. Cần xác minh cách annotation nhận tham số trong bản đang ghim. Kiểm tra null/type ở code thật để báo lỗi fixture rõ ràng, không che lỗi thành `500` từ provider.

### 9.1. Khi ID được tạo động

Đối với API có ID tự sinh, một số workflow Pact cho phép **provider state generators** hoặc injection giá trị động qua state setup. Nếu dùng, cần biết version pact specification, khả năng matcher/generator ở consumer và provider, và đường dẫn field nào được thay.

Không thay một mã ID runtime bằng cách ghi cố định ID production vào pact. Trong bài này, ví dụ dùng `SKU-42`/`SKU-MISSING` xác định để không phải phụ thuộc ID generator.

## 10. Cô lập dữ liệu: trạng thái phải đáng tin trong CI

Dữ liệu test là nguồn gây flaky test phổ biến. Với provider verification, **isolation** phải bao gồm cả database, cache, broker và upstream state liên quan.

### 10.1. Mỗi test có môi trường riêng hoặc fixture độc lập

Chiến lược tham khảo:

| Cách cô lập | Ưu điểm | Điểm cần lưu ý |
|---|---|---|
| Database test riêng/Testcontainers | Gần môi trường thật, kiểm tra persistence | Tốn thời gian hơn; quản lý migration |
| H2/in-memory DB với schema tương thích | Nhanh, đơn giản | Khác dialect/constraint của production |
| Fixture có tenant/SKU namespace riêng | Giảm va chạm khi chạy song song | Cần unique key và dọn dẹp |
| Truncate/reset bảng liên quan | Trạng thái xác định | Không an toàn nếu các test song song dùng chung DB |
| Transaction rollback | Dọn sau test trong cùng transaction | HTTP request qua thread khác có thể không nhìn thấy dữ liệu chưa commit |
| Fake repository adapter test-only | Test nhanh, điều kiện dễ kiểm soát | Giảm phạm vi kiểm chứng persistence/query |
| Seed bằng API nội bộ kiểm thử | Mô phỏng một số rule tạo dữ liệu | Chậm hơn; phụ thuộc setup endpoint |

Chọn chiến lược theo **đường đi mà provider contract cần xác minh**. Nếu API có logic query tenant quan trọng, fake repository luôn trả một object có thể khiến test xanh nhưng bỏ lọt lỗi tại repository.

### 10.2. Transaction và port thật: lỗi rất dễ mắc

Giả sử `@State` được chạy trong một transaction chưa commit, rồi Pact verifier gửi HTTP request tới Spring Boot trên một thread/server khác:

```text
State handler transaction (uncommitted)
           |
           +---- HTTP request in different transaction
                     |
                     +---- cannot see uncommitted row
```

Kết quả là expected `200` nhưng nhận `404` dù handler vừa gọi `save(...)`.

Cách thiết kế an toàn thường là fixture service chạy một transaction riêng, **commit xong trước khi verifier gọi request**. Không phụ thuộc việc cả verification class được annotate `@Transactional` rồi mong server thread nhìn thấy state chưa commit. Với JPA, cần hiểu flush **không đồng nghĩa commit**; với Testcontainers/DB thật cũng vậy.

### 10.3. Idempotent setup và cleanup có mục tiêu

`upsertActiveItem` nên cho cùng kết quả khi gọi nhiều lần. `removeItem` nên không lỗi nếu row đã vắng mặt.

Không nên xóa toàn bộ bảng trong một state handler nếu có nhiều test job cùng dùng DB test. Ưu tiên namespace riêng, isolation ở container, hoặc thao tác có mục tiêu dựa trên tenant/SKU. Cleanup có thể được cấu hình sau interaction hoặc ở vòng đời môi trường test, nhưng phải tránh xóa dữ liệu khi một invocation khác đang chạy.

## 11. Tương tác giữa dữ liệu test, cache và dependency phía sau provider

Một provider thường không chỉ đọc một bảng DB. Ví dụ:

```text
GET /v1/items/{sku}
  -> InventoryController
  -> InventoryService
  -> Redis cache
  -> PostgreSQL
  -> PriceCatalogClient (HTTP)
```

Nếu state handler cập nhật DB nhưng Redis còn cache cũ, response có thể không phản ánh fixture. Nếu PriceCatalogClient đang gọi sandbox không ổn định, test có thể lỗi mạng thay vì kiểm tra contract inventory.

Có thể áp dụng:

- **DB test thật** cho dữ liệu cốt lõi và query/transaction/tenant.
- **Cache reset/namespace riêng** để state phản ánh lần gọi hiện tại.
- **WireMock/fake gateway outbound** cho upstream không thuộc phạm vi inbound HTTP contract.
- **Clock cố định** nếu việc hết hạn/thời gian bán hàng quyết định kết quả.
- **Feature flags test** được pin để không phụ thuộc cấu hình của môi trường chia sẻ.

### 11.1. Không nên mock những thứ chính hợp đồng đang kiểm tra

Nếu interaction nói `SKU-BLOCKED is discontinued` và controller gọi `InventoryService.reserve(...)`, mock `InventoryService.reserve` luôn ném lỗi `ITEM_DISCONTINUED` sẽ bỏ qua logic phát hiện discontinued mà provider thực phải xử lý.

Ranh giới tốt hơn: chạy controller và service thật, dùng test repository/DB và fake **outbound** price gateway nếu price gateway không thuộc phần inbound cần xác minh. Nếu nghiệp vụ cần kiểm tra HTTP downstream thật, bổ sung integration test riêng phù hợp.

### 11.2. Failure của fixture khác failure của contract

Khi provider verification trả `500`, xem cả:

1. State setup có hoàn tất không?
2. Bản ghi có đúng tenant, status và quan hệ không?
3. Cache có bị invalidated không?
4. Có upstream call bất ngờ không?
5. Response body thực là lỗi nghiệp vụ hay stack trace hạ tầng?

Không sửa Pact expectation từ `201` sang `500` khi nguyên nhân là test DB bị lỗi kết nối.

## 12. So khớp lỗi theo đường dẫn: phân tích khi ba state cho kết quả sai

### 12.1. State tồn tại nhưng provider trả 404

Kỳ vọng: `GET /v1/items/SKU-42` trả `200`. Actual: `404`.

Các nguyên nhân cần kiểm tra:

- Fixture tạo `SKU-42` trong `tenant-b`, request gửi `tenant-a`.
- Transaction setup chưa commit.
- Service query lọc thêm status/soft delete.
- Cache chưa được làm mới.
- Provider instance không trỏ đúng test DB.
- Contract path không đúng mapping của controller.

Chỉ khi xác định **hành vi API đã được đổi có chủ đích** và consumer có khả năng thích ứng mới xem xét sửa pact. Nếu fixture sai, sửa fixture.

### 12.2. State không tồn tại nhưng provider trả 200

Kỳ vọng: `SKU-MISSING` trả `404`. Actual: `200`.

Có thể:

- DB seed còn SKU-MISSING.
- Cache chứa snapshot cũ.
- Tenant filter bị bỏ qua hoặc global fallback trả SKU ở tenant khác.
- Test đang gọi nhầm provider port.
- `removeItem` xóa nhầm khóa/tenant.

**Đặc biệt cảnh giác** với lỗi trả dữ liệu của tenant khác: không nên “sửa” pact bằng cách chấp nhận `200` nếu API quy định dữ liệu phải cô lập theo tenant.

### 12.3. State discontinued nhưng provider trả 404

Kỳ vọng `422 ITEM_DISCONTINUED`. Actual `404`.

Nếu handler đã xóa item hoặc chỉ ghi bản ghi trong một repository mà controller không đọc, nhánh discontinued không thể kích hoạt. Cần chứng minh row **tồn tại** và có trạng thái `DISCONTINUED` khi HTTP request bắt đầu.

### 12.4. Request invalid nhưng provider trả 422

Kỳ vọng `400 INVALID_QUANTITY` cho quantity=0. Actual `422 ITEM_DISCONTINUED`.

Điều tra thứ tự validation: có thể test state đã seed `SKU-42` thành `DISCONTINUED`. Cách xử lý là đưa trạng thái nền về active và xem contract đã cam kết ưu tiên lỗi nào. Đừng vội sửa status code theo giá trị nhận được.

### 12.5. Sai response body nhưng status đúng

Status `404` đã đúng nhưng response JSON trả:

```json
{
  "code": "PRODUCT_NOT_FOUND",
  "details": {
    "sku": "SKU-MISSING"
  }
}
```

Trong khi consumer đang xử lý `code="ITEM_NOT_FOUND"`. Đây có thể là **breaking change về error contract** dù HTTP status vẫn đúng. Provider state chỉ quyết định điều kiện, không tự giải quyết đổi mã lỗi. Cần kiểm tra yêu cầu consumer và quy ước API rồi sửa provider hoặc phối hợp versioning.

## 13. Thiết kế fixture tránh làm sai ý nghĩa của lỗi

Một lỗi dễ gặp là “seed dữ liệu sai” khiến test không kiểm tra đúng nhánh:

| Muốn test | Fixture đúng | Fixture sai thường gặp |
|---|---|---|
| Item thành công | Active, thuộc đúng tenant, đủ hàng | Row tồn tại nhưng hết hàng |
| Item không tồn tại | Xóa đúng SKU/tenant/cache | Chọn ID ngẫu nhiên và hy vọng vắng mặt |
| Item discontinued | Row tồn tại, status discontinued | Xóa row làm trả 404 |
| Item hết hàng | Active, `availableUnits=0` | Status discontinued |
| Quantity không hợp lệ | Request `quantity=0`; item nền hợp lệ nếu cần | Tạo item invalid thay vì request |
| Tenant không được truy cập | Dữ liệu tồn tại ở tenant-b, request tenant-a | Dữ liệu bị xóa toàn hệ thống nên không test tenant isolation |
| Conflict khi reservation đã tồn tại | Tạo reservation theo idempotency key | Tạo SKU lỗi không liên quan |

Mỗi fixture phải đủ **đúng điều kiện của nhánh được yêu cầu**, đồng thời loại bớt những điều kiện lỗi cạnh tranh dễ khiến provider đi vào nhánh khác.

### 13.1. Dữ liệu có thật không có nghĩa schema phải giống production toàn bộ

Trong contract verification, cần tối thiểu dữ liệu giúp **endpoint thật** chạy đến đúng response. Không phải seed hàng nghìn row hay mọi bảng liên quan. Nhưng cũng không được dùng fixture thiếu các quan hệ thiết yếu khiến ORM/lazy loading hoặc constraint hoạt động sai so với production.

### 13.2. Trường dữ liệu động và thời gian

Nếu response có `createdAt` hoặc `expiresAt`, dùng test clock/fixture với timestamp có timezone rõ ràng hoặc matcher thích hợp. Đừng so sánh một thời điểm `now()` cố định khi nó thay đổi tự nhiên giữa các lần chạy. Nếu kịch bản là “item đã hết hạn”, state phải chủ động tạo `expiresAt` nằm trước thời điểm của **test clock**; không dùng ngày hôm qua hardcode rồi kỳ vọng test chạy đúng mãi.

## 14. Provider state setup/teardown và chạy song song

Một số phiên bản/cấu hình Pact hỗ trợ state teardown hoặc cleanup callback. Không nên cho rằng mọi test runner gọi cleanup giống nhau; hãy kiểm tra docs đúng phiên bản. Dù vậy, **tái lập trạng thái trước interaction** vẫn là yêu cầu quan trọng.

### 14.1. Tránh shared mutable fixture

Khi hai verification chạy song song:

```text
Test A: ensure SKU-42 ACTIVE
Test B: ensure SKU-42 DISCONTINUED
Test A: GET SKU-42 -> unexpectedly discontinued
```

Cả A và B có state handler hợp lệ, nhưng **đụng nhau ở cùng ID/DB**. Các giải pháp:

- Mỗi worker/test suite có database hoặc schema riêng.
- Dùng namespace và ID khác nhau cho từng case.
- Hạn chế parallelism khi không thể cô lập.
- Không dùng một fake repository singleton có dữ liệu mutable dùng chung cho mọi invocation.
- Nếu dùng provider state parameters, tạo khóa độc lập và cho pact tham chiếu đúng dữ liệu.

Giải pháp “thêm sleep 500 ms” không xử lý race condition; nó chỉ làm test dài hơn và tiếp tục flaky.

### 14.2. Có nên reset DB trước mọi interaction?

Reset toàn bộ DB có thể ổn nếu một container dành riêng cho **một** test invocation, nhưng quá đắt hoặc nguy hiểm trong shared DB. Với nhiều interaction, tốt hơn là fixture idempotent có trách nhiệm rõ ràng hoặc database isolation theo test class/process.

### 14.3. Lỗi không phát sinh từ dữ liệu

Nếu provider state handler ném exception trước HTTP request, provider verification thường fail ở bước setup chứ không phải status/body mismatch. Cần đọc stack trace của handler, log DB và lifecycle hook trước khi đổ lỗi cho provider endpoint.

## 15. Kết nối với Pact Broker và quản lý phiên bản

Consumer publish pact với version ứng dụng (thường là build ID hoặc commit SHA). Provider lấy pact tương ứng, chạy verification cho đúng phiên bản provider, rồi có thể publish kết quả lên Pact Broker.

```mermaid
flowchart LR
    A[Consumer build] -->|Publish Pact + version| B[Pact Broker]
    B --> C[Provider verification]
    C --> D[State handlers trong môi trường test]
    D --> E[Provider HTTP thực]
    E -->|Verification result + provider version| B
    B --> F[Compatibility gate / can-i-deploy]
```

**Provider state chỉ phục vụ việc chuẩn bị điều kiện verification.** Nó không thay thế thông tin consumer/provider version, không chứng minh các API ngoài pact và không trực tiếp quyết định `can-i-deploy`. Để compatibility matrix đáng tin, cần:

- Pact được publish đúng consumer version;
- provider verification dùng đúng pact selectors và build version;
- state setup tái lập được, không phụ thuộc shared dev;
- kết quả verification được publish gắn với provider version;
- metadata deployment/environment trên Broker được cập nhật nếu pipeline sử dụng các chức năng này.

Nếu pact provider verification fail do fixture thiếu SKU, **không nên publish một verification pass giả** hoặc làm lỏng matcher. Sửa fixture và chạy lại chính interaction đó.

### 15.1. Trường hợp consumer cũ vẫn đang chạy

Provider mới có thể thay đổi mã lỗi từ `ITEM_NOT_FOUND` sang `PRODUCT_NOT_FOUND`. Nếu consumer cũ còn xử lý mã cũ, test với pact cũ phải tiếp tục được quan tâm. Không chỉ verify pact mới nhất của nhánh phát triển rồi giả định mọi phiên bản đang triển khai đều tương thích.

## 16. Liên hệ Spring Cloud Contract Verifier và Stub Runner

Pact có khái niệm `@State` rõ ràng trong provider verification. Spring Cloud Contract Verifier thường sinh provider tests từ contract Groovy/YAML và sử dụng **test base class, fixtures, test profile hoặc setup hook** để chuẩn bị dữ liệu.

Ví dụ Spring Cloud Contract DSL cho item tồn tại:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Existing item can be read"

    request {
        method GET()
        url "/v1/items/SKU-42"
        headers {
            header 'X-Tenant-Id': 'tenant-a'
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            currency: "VND"
        )
    }
}
```

Một base class của provider test có thể chuẩn bị `SKU-42` trước mỗi generated test, tùy cách cấu hình SCC plugin và test framework. Với case `404`, fixture phải bảo đảm SKU-MISSING vắng mặt; với case discontinued, phải tạo entity có status tương ứng. **Không giả định SCC tự có provider-state handler giống hệt Pact.**

Stub Runner giúp consumer gọi WireMock mappings được sinh từ contract; nó không xác minh database thật của provider. Muốn chứng minh provider trả `404` hay `422` theo dữ liệu trạng thái, phải chạy generated provider tests với fixture thích hợp, không chỉ test consumer với stub.

## 17. Bài tập thực hành: ba state, bốn kết quả

Một provider `delivery-service` cung cấp:

```text
GET /v1/deliveries/DEL-42
POST /v1/deliveries/{id}/confirm
```

API được thỏa thuận:

- Delivery `DEL-42` tồn tại và status `READY`: `GET` trả `200`.
- Delivery `DEL-MISSING` vắng mặt: `GET` trả `404`.
- Delivery `DEL-CANCELLED` tồn tại nhưng `CANCELLED`: `POST confirm` trả `409`.
- Request confirm với body chứa `proofCode=""` là invalid: trả `400` khi delivery tồn tại, `READY`.

Hãy xác định:

1. Mỗi interaction cần tên provider state nào?
2. Với case `DEL-MISSING`, phải xóa ở những nơi nào nếu service có cache?
3. Với case cancelled, vì sao không được xóa delivery để “mô phỏng lỗi”?
4. Với body `proofCode=""`, phần nào thuộc **request pact** và phần nào thuộc **provider state**?
5. Nếu `@State` chạy trong transaction chưa commit và HTTP request là thread khác, lỗi nào có thể xảy ra?
6. Nếu test chạy song song và cùng dùng ID `DEL-42`, cần cô lập thế nào?
7. Nếu case `404` bất ngờ nhận `403`, bằng chứng nào giúp phân biệt auth sai với missing data?
8. Nếu provider trả đúng status `409` nhưng lỗi code `ALREADY_CANCELLED` thay vì `CANNOT_CONFIRM`, cần kiểm tra gì?
9. Provider test pass với fixture fake nhưng production hỏng ở SQL query thực: có thể bổ sung lớp test nào?
10. Sau khi verify, cần gắn kết quả với những phiên bản nào trên Pact Broker?

**Gợi ý:** Định nghĩa state theo tiền điều kiện (READY, absent, CANCELLED); quantity/proofCode invalid được mô tả trong **HTTP request**, không phải state tạo dữ liệu hỏng. Dùng fixture idempotent và dữ liệu xác định; chạy controller/service thật; chỉ thay outbound dependency ngoài ranh giới hợp đồng khi cần. Tránh transaction chưa commit, cache bẩn và môi trường chia sẻ.

## 18. Checklist cho provider state đáng tin cậy

- [ ] Mỗi interaction có một mô tả nghiệp vụ rõ ràng về dữ liệu trước request.
- [ ] Tên provider state diễn tả điều kiện, không mô tả response được mock.
- [ ] Fixture bảo đảm **dữ liệu tồn tại** với đúng tenant, status, quan hệ và số lượng cần thiết.
- [ ] Fixture bảo đảm **dữ liệu không tồn tại** trong đúng phạm vi truy vấn và cache.
- [ ] Phân biệt entity ở trạng thái không hợp lệ với request có payload không hợp lệ.
- [ ] Không seed dữ liệu nội bộ bất khả thi chỉ để ép provider trả lỗi.
- [ ] Handler không thay thế controller hoặc logic nghiệp vụ cần verification.
- [ ] Dữ liệu test cô lập với production, shared dev và các test job khác.
- [ ] Fixture idempotent và được commit trước khi HTTP request bắt đầu.
- [ ] Không dựa vào thứ tự interaction hoặc dữ liệu còn sót từ test khác.
- [ ] Đã xử lý cache, clock, outbound dependency và feature flags liên quan.
- [ ] Có chính sách chạy song song, namespace dữ liệu và cleanup phù hợp.
- [ ] Mismatch `400`/`404`/`409`/`422` được truy ngược về đúng nguyên nhân.
- [ ] Pact provider verification chạy qua HTTP layer thật và matcher phù hợp.
- [ ] Pact/publish result mang đúng consumer và provider application version.
- [ ] Với Spring Cloud Contract, base class/fixture hỗ trợ đúng các nhánh được sinh test.
- [ ] Có integration/E2E test bổ sung cho phần mà provider verification đã thay thế.

**Dữ liệu tồn tại, không tồn tại và không hợp lệ là ba điều kiện có ý nghĩa khác nhau, không phải ba cách giả lập một response.** Provider state chuẩn bị thế giới mà HTTP request sẽ gặp, còn chính provider phải quyết định status và body theo hợp đồng. Khi fixture xác định, cô lập và gắn đúng phiên bản, kết quả provider verification mới đủ tin cậy để sử dụng trong quy trình Pact Broker và CI/CD.
