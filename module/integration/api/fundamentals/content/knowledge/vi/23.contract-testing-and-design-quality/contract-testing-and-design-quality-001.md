# Phân biệt kiểm thử đơn vị, tích hợp, hợp đồng và xuyên suốt

Một API có thể vượt qua hàng nghìn bài kiểm thử mà vẫn làm hệ thống đối tác thất bại. Hàm tính tiền được kiểm thử đúng, repository ghi database chính xác và toàn bộ service có thể khởi động — nhưng client vẫn nhận `422` thay vì `201`, một field mới làm SDK cũ không đọc được JSON, hoặc gateway trả `504` sau khi đơn hàng đã được tạo khiến đối tác gửi trùng. Lý do không nhất thiết là “thiếu test”, mà có thể là **các bài test kiểm tra sai ranh giới so với rủi ro cần bảo vệ**.

Trong thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, cần phân biệt bốn nhóm kiểm thử thường gặp:

- **Unit test (kiểm thử đơn vị)** xác nhận logic của một đơn vị nhỏ trong phạm vi cô lập.
- **Integration test (kiểm thử tích hợp)** xác nhận những thành phần hoặc dependency thực tương tác đúng qua một ranh giới cụ thể.
- **Contract test (kiểm thử hợp đồng)** xác nhận bên cung cấp và bên sử dụng tuân thủ những thỏa thuận có thể kiểm chứng ở một interface.
- **End-to-end test — E2E (kiểm thử xuyên suốt)** xác nhận một hành trình hoàn chỉnh qua những thành phần quan trọng thực sự dẫn tới kết quả mong muốn.

Chúng **không phải bốn tên gọi cho cùng một test có độ dài khác nhau**. Mỗi loại có câu hỏi, phạm vi, điểm mạnh và giới hạn riêng. Một contract test có thể dùng backend thật hoặc stub theo phương pháp đã công bố; một integration test có thể nhỏ hơn E2E nhưng dùng database và message broker thực; một E2E rất rộng vẫn có thể **bỏ sót** ràng buộc schema của một field hiếm gặp.

Bài học **“Phân biệt kiểm thử đơn vị, tích hợp, hợp đồng và xuyên suốt”** thuộc chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu của module là xây nền tảng thiết kế API từ request–response, HTTP, dữ liệu trao đổi và tương thích phiên bản đến bảo mật, độ tin cậy và hiệu năng. Do vậy, trọng tâm không chỉ là có một bộ test “xanh”, mà là **chứng minh các bên hiểu đúng hợp đồng và hệ thống có hành vi đúng khi gặp điều kiện thực tế**.

Tình huống xuyên suốt: một đối tác gọi `Orders API` để tạo đơn, hệ thống kiểm tra quyền, tồn kho, ghi database và phát webhook `order.created`. Chúng ta sẽ thiết kế các lớp test trên cùng workflow để thấy chỗ nào cần fake, chỗ nào cần dùng dependency thực, và chỗ nào phải đi qua public API/gateway.

Sau bài học, bạn có thể:

1. Chọn loại kiểm thử phù hợp với loại rủi ro và ranh giới.
2. Phân biệt unit/integration/contract/E2E bằng những tiêu chí quan sát được, không chỉ bằng tên thư mục test.
3. Viết ví dụ test cho validation, database, HTTP provider contract và workflow tạo đơn.
4. Nhận diện các khoảng trống của mocks, consumer-driven contracts và E2E.
5. Xây ma trận kiểm thử cho HTTP status, schema, auth, idempotency, retry, async jobs và webhooks.
6. Đặt test vào CI/CD theo tốc độ, độ tin cậy và mức ảnh hưởng.
7. Đánh giá chất lượng API qua hành vi và khả năng tương thích thay vì đếm số test.

## 1. Một hệ thống — bốn góc nhìn kiểm thử

Hãy hình dung lời gọi tạo đơn:

~~~mermaid
flowchart LR
    C["Partner Client"] --> G["API Gateway"]
    G --> O["Orders Service"]
    O --> D[("Orders Database")]
    O --> I["Inventory Service"]
    O --> Q["Outbox / Event Queue"]
    Q --> W["Webhook Dispatcher"]
    W --> P["Partner Webhook Receiver"]
~~~

Với cùng luồng trên, các nhóm test hỏi những câu khác nhau:

| Loại test | Câu hỏi cốt lõi | Ví dụ |
| --- | --- | --- |
| **Unit** | Một quy tắc hoặc hàm có đúng trong các input đã định không? | Tính tổng tiền và từ chối `quantity <= 0` |
| **Integration** | Những phần thực có phối hợp đúng tại ranh giới chọn kiểm tra không? | Repository ghi/đọc PostgreSQL, transaction + outbox |
| **Contract** | Provider và consumer có giao tiếp đúng hợp đồng không? | `POST /orders` trả `201`, body/headers/schema đúng, SDK cũ chấp nhận |
| **E2E** | Một hành trình quan trọng có đi tới kết quả nghiệp vụ đúng không? | Partner tạo đơn, tồn kho được xử lý, GET thấy đơn, webhook nhận được |

Các nhóm không loại trừ nhau. Một test **API integration** có thể đồng thời kiểm tra một phần contract; nhưng khi phân loại theo mục đích, ta nên nêu rõ **rủi ro chính mà bài test bảo vệ**.

## 2. Đừng phân loại chỉ theo số lượng dòng code hoặc thời gian chạy

Định nghĩa “unit test chạy dưới 100 ms” không hoàn toàn chính xác. Một unit test có thể chậm do thuật toán; một contract test giữa hai process mock có thể chạy rất nhanh. Tương tự, dùng HTTP chưa chắc là E2E.

Hãy hỏi:

1. **System under test (SUT)** là gì?
2. Dependency nào là **thật**, dependency nào là fake/stub/mock?
3. Quan sát và assertion tại ranh giới nào?
4. Test cần chứng minh quy tắc cục bộ, tương tác, hợp đồng hay outcome xuyên hệ thống?
5. Nếu test fail, nhóm nào có thể xác định nguyên nhân?
6. Có thể chạy độc lập, lặp lại và đáng tin không?

Ví dụ, gọi HTTP vào server chạy trong memory với Inventory giả có thể là **component/contract test**, không phải E2E production. Ngược lại, một test tích hợp DB có thể chỉ kiểm tra việc ghi hai bảng cùng transaction mà không tạo request HTTP nào.

**Tên test là công cụ tổ chức; phạm vi và ý định mới quyết định giá trị của nó.**

## 3. Bảng so sánh theo phạm vi, chi phí và loại lỗi

| Tiêu chí | Unit | Integration | Contract | End-to-end |
| --- | --- | --- | --- | --- |
| Đối tượng | Hàm/module/rule nhỏ | Hai hay nhiều thành phần thực | Interface giữa provider/consumer | Hành trình toàn tuyến |
| Trọng tâm | Logic cục bộ | Wiring, persistence, protocol | Shape và semantics đã cam kết | Kết quả nghiệp vụ thực |
| Dependency | Thường fake hoặc pure | Một/vài dependency thật | Provider thật hoặc xác minh với stub/contract | Nhiều thành phần thật của hệ thống thử nghiệm |
| Môi trường | In-process | Local/test container hoặc service test | Contract verification pipeline/test environment | Staging/E2E environment |
| Tốc độ tương đối | Thường nhanh | Trung bình | Thay đổi theo phương pháp | Thường chậm và tốn chi phí hơn |
| Độ ổn định | Cao nếu deterministic | Có thể có setup/cleanup | Cao nếu contract/test data ổn định | Dễ chịu ảnh hưởng môi trường |
| Khả năng chẩn đoán | Thường rất rõ | Rõ theo dependency | Rõ field/operation/consumer | Có thể khó do nhiều hop |
| Bắt tốt | Edge logic, tính toán | Mapping DB, transaction, serialization | Breaking change, status/schema mismatch | Lỗi wiring, config và workflow |
| Thường bỏ sót | Network/DB thật | Hành trình hoặc consumer khác | Business effect sâu ngoài contract | Tổ hợp edge cases rộng |

Không nên kết luận “E2E tốt nhất vì kiểm tra nhiều nhất”. E2E có thể rất ít scenario, chậm, flaky và cho thông báo lỗi khó điều tra. **Chiến lược tốt dùng nhiều cấp kiểm thử cùng phủ những rủi ro khác nhau.**

## 4. Unit test: cô lập một quy tắc nghiệp vụ

Giả sử đơn có số lượng và giá theo đơn vị tiền nhỏ, không cho số lượng âm hoặc bằng không.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Item:
    quantity: int
    unit_price_minor: int

def order_total_minor(items: list[Item]) -> int:
    if not items:
        raise ValueError("order must contain an item")

    total = 0
    for item in items:
        if item.quantity <= 0:
            raise ValueError("quantity must be positive")
        if item.unit_price_minor < 0:
            raise ValueError("price must be non-negative")
        total += item.quantity * item.unit_price_minor
    return total
~~~

Unit tests:

~~~python
import pytest

def test_total_for_two_items():
    items = [Item(2, 12000), Item(3, 5000)]
    assert order_total_minor(items) == 39000

@pytest.mark.parametrize("quantity", [0, -1])
def test_reject_non_positive_quantity(quantity):
    with pytest.raises(ValueError):
        order_total_minor([Item(quantity, 12000)])

def test_reject_empty_order():
    with pytest.raises(ValueError):
        order_total_minor([])
~~~

Mã Python minh họa giả định thư viện `pytest` sẵn có. Nó kiểm tra **tính toán và validation cục bộ** trong phạm vi số nguyên Python; nó chưa mô tả trần số lượng, overflow của kiểu số DB, currency và business pricing ngoài ví dụ.

### Unit test trả lời được

- Giá trị biên 0, âm, rỗng được xử lý đúng?
- Tổng tiền có nhân số lượng đúng?
- Một hàm thuần có cùng output cho cùng input?
- Một state machine có từ chối chuyển trạng thái không hợp lệ?

### Unit test chưa trả lời được

- JSON request có được deserialize đúng thành `Item`?
- Request lỗi được map sang HTTP `422` hay `400` theo hợp đồng?
- DB có lưu đúng giá trị, kiểu cột và transaction không?
- Token có quyền thao tác trên đúng tenant không?
- Gateway có chuyển request tới handler không?
- Partner SDK có parse response được không?

**Unit test giúp xây nền logic tin cậy nhưng không tự chứng minh API contract.**

## 5. Unit test với dependency được thay thế

Một service tạo đơn phụ thuộc inventory và repository:

~~~python
class OrderService:
    def __init__(self, inventory, repository):
        self.inventory = inventory
        self.repository = repository

    def create(self, customer_id, items):
        if not items:
            raise ValueError("empty items")
        if not self.inventory.has_stock(items):
            raise OutOfStockError()
        return self.repository.save(customer_id, items)
~~~

Để unit test nhánh hết hàng, có thể dùng fake:

~~~python
class InventoryWithoutStock:
    def has_stock(self, items):
        return False

class RepositoryThatMustNotBeCalled:
    def save(self, customer_id, items):
        raise AssertionError("must not save")

def test_not_save_when_out_of_stock():
    service = OrderService(
        InventoryWithoutStock(),
        RepositoryThatMustNotBeCalled(),
    )
    with pytest.raises(OutOfStockError):
        service.create("cus_104", [Item(1, 1000)])
~~~

Ví dụ này cần `OutOfStockError` và imports được định nghĩa khi chạy thực; tập trung vào **unit behavior khi inventory từ chối**.

Một fake có thể đáp ứng đúng interface nhưng không có latency, timeout, eventual consistency hay race condition của Inventory thật. Nếu mọi test đều stub `has_stock=True`, ta không biết integration thực có trao đổi đúng sku/quantity và xử lý lỗi `503` hay không.

### Unit test không đồng nghĩa mock mọi thứ

Với một hàm thuần, không cần mock gì cả. Mock/fake dùng khi **điều khiển dependency cần thiết để tập trung vào quy tắc**. Mock quá nhiều có thể khóa test vào chi tiết gọi hàm và làm refactor khó khăn.

## 6. Integration test: kiểm tra ranh giới tương tác thật

Thử nghiệm tích hợp thường tập trung vào một ranh giới:

- Service ↔ database.
- API layer ↔ serialization/validation middleware.
- Worker ↔ queue/broker.
- Adapter ↔ một dependency thông qua giao thức thật.
- Repository ↔ transaction và ràng buộc unique.
- Gateway ↔ routing/auth policy trong một môi trường kiểm soát.

Ví dụ quan trọng của Orders API là **ghi order và outbox event trong cùng transaction**. Nếu tách hai thao tác không nguyên tử, process có thể crash sau khi tạo order nhưng trước khi lưu event.

Mục tiêu integration test:

~~~text
BEGIN TRANSACTION
  INSERT orders
  INSERT outbox_events
COMMIT

→ Cả hai tồn tại, hoặc cả hai không tồn tại khi rollback
~~~

### Tại sao cần database thật trong loại test này?

Một fake dictionary không tái hiện đầy đủ:

- Isolation level và lock contention.
- Unique constraints/index.
- Foreign key violations.
- Transaction rollback.
- NULL/encoding/precision behavior.
- Query syntax của database thật.
- Connection pooling và migration.

Khi muốn kiểm tra **database semantics**, dùng engine và phiên bản đủ gần production sẽ có ý nghĩa hơn mock repository. Nhưng không nhất thiết dùng production DB; nên dùng database thử nghiệm riêng với dữ liệu cô lập.

## 7. Ví dụ integration test cho transaction và outbox

Một repository tạo đơn và event trong transaction:

~~~sql
BEGIN;

INSERT INTO orders (
    id, tenant_id, customer_id, status
)
VALUES (:id, :tenant_id, :customer_id, 'pending');

INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_id, event_type
)
VALUES (
    :event_id, :tenant_id, :id, 'order.created'
);

COMMIT;
~~~

Integration tests nên có:

| Tình huống | Kiểm chứng |
| --- | --- |
| Ghi hợp lệ | Có một order và một outbox event tương ứng |
| Insert outbox thất bại | Transaction rollback, không có order orphan |
| Duplicate order ID | Unique constraint và lỗi được map đúng |
| Tenant khác cùng external reference | Ràng buộc uniqueness đúng phạm vi |
| Migration đang chạy | Query tương thích schema được triển khai |
| Concurrent insert cùng idempotency key | Không tạo nhiều logical order |

Pseudocode:

~~~python
def test_order_and_outbox_commit_together(test_database, repository):
    order = repository.create_with_outbox(
        tenant_id="org_a",
        customer_id="cus_104",
        items=[{"sku": "SKU-A", "quantity": 2}],
        event_id="evt_test_001",
    )

    assert test_database.count("orders", id=order.id) == 1
    assert test_database.count(
        "outbox_events", aggregate_id=order.id
    ) == 1
~~~

`test_database`, `repository` và các phương thức trên là **fixtures giả định**, không phải module có thể chạy ngay. Để test failure atomicity, phải có cách ép lỗi đúng điểm và xác minh DB state sau rollback.

### Một test query không phải E2E

Dù dùng PostgreSQL thật, bài test vẫn chỉ kiểm chứng **service–database boundary**, không chứng minh token/gateway/partner workflow đúng.

## 8. Contract test: tập trung vào lời hứa ở một interface

**API contract** mô tả những điều provider cam kết với consumer: path/method, headers, media types, schema, status/errors và các semantics có thể kiểm chứng.

Ví dụ:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted-token>
Content-Type: application/json
Idempotency-Key: order-intent-017

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-A","quantity":2}]
}
~~~

Response đã công bố:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517

{
  "id": "ord_517",
  "status": "pending"
}
~~~

Một contract test xác minh provider thực sự đáp ứng những phần đã cam kết của tương tác trên, chẳng hạn:

- `POST /v1/orders` được hỗ trợ.
- Request body/headers hợp lệ được nhận.
- Response status, `Content-Type`, `Location` phù hợp.
- Body có các field và kiểu cần thiết.
- Error representation ổn định khi request sai.
- Auth/authorization requirements không bị bỏ qua.
- Nếu hợp đồng có idempotency, cùng ý định không tạo trùng.

**Một body khớp schema chưa đủ chứng minh toàn bộ contract**. Một số hành vi như side effects, temporal ordering, rate limit và idempotency cần các tình huống kiểm thử riêng.

## 9. Các hướng tiếp cận contract testing khác nhau

Có ít nhất ba cách thường được dùng, không nên gộp làm một:

| Cách tiếp cận | Nguồn hợp đồng | Cách kiểm chứng |
| --- | --- | --- |
| **Specification-based** | OpenAPI/JSON Schema/AsyncAPI hoặc contract được duyệt | Gọi provider và validate response, constraints và các tình huống |
| **Consumer-driven** | Kỳ vọng tương tác của một consumer, thường được lưu dạng pact/contract | Provider xác minh có đáp ứng những consumer expectations đã công bố |
| **Provider-driven examples** | Những example/fixtures mà provider công bố | Kiểm tra examples và runtime khớp hợp đồng |

### Specification-based

Phù hợp để phát hiện:

- Field required bị bỏ.
- Type thay đổi từ integer sang string.
- HTTP status khác với spec.
- Media type/header sai.
- Path parameter không được xử lý đúng.
- Một số violation về format, min/max, enum.

**Giới hạn:** Spec có thể thiếu semantics; validator không tự biết việc tạo đơn hai lần là sai nếu không có scenario.

### Consumer-driven

Consumer ghi nhận “tôi gửi request này, tôi cần các field này và error behavior này”. Provider verification test kiểm tra bản triển khai mới có đáp ứng được.

**Giới hạn:** Không phải consumer nào cũng tham gia; contract của consumer không thay mọi policy của provider; nếu mock/stub cấu hình khác runtime thật thì có thể xuất hiện false confidence.

## 10. Provider và consumer phải phân biệt đúng trách nhiệm

Provider là bên **cung cấp operation/message**; consumer là bên **gọi/đọc** operation/message đó.

Ví dụ:

~~~mermaid
sequenceDiagram
    participant C as Partner Consumer
    participant P as Orders Provider
    C->>P: POST /v1/orders
    P-->>C: 201 + Order body
    Note over C,P: Hợp đồng định nghĩa request/response
~~~

Với consumer-driven testing:

~~~text
Consumer test:
  - Thiết lập stub từ một contract interaction
  - Chạy client code và ghi kỳ vọng
  - Xuất contract artifact

Provider verification:
  - Lấy contract của consumer đang được hỗ trợ
  - Thiết lập provider state tương ứng
  - Gửi request thật đến provider
  - So response với kỳ vọng
~~~

### Không nhầm consumer test trên stub với bằng chứng provider tương thích

Nếu client test chỉ chạy với stub do chính client tạo ra, nó chứng minh client xử lý **stub đó**; không chứng minh server production đáp ứng. Cần provider verification trên implementation phù hợp.

Ngược lại, provider chỉ validate OpenAPI của chính mình chưa chắc biết SDK cũ dùng strict enum decoder hay chỉ chấp nhận một subset fields cụ thể.

**Hai chiều cần gặp nhau qua contract được version control và có quy trình xác minh.**
## 11. Contract test kiểm tra *điều quan sát được*, không khóa mọi chi tiết nội bộ

Một consumer nhận:

~~~json
{
  "id": "ord_517",
  "status": "pending",
  "totalAmountMinor": 350000
}
~~~

Nếu hợp đồng nói response object có thể mở rộng, contract của consumer không nên đòi **JSON chỉ có đúng ba field** trừ khi consumer có lý do và provider đã cam kết điều đó. Một test quá chặt:

~~~python
assert response.json() == {
    "id": "ord_517",
    "status": "pending",
    "totalAmountMinor": 350000,
}
~~~

có thể fail ngay khi provider thêm `fulfillmentChannel` dù client **không sử dụng** field này.

Thay vào đó, với contract cho phép unknown response fields, có thể assert:

~~~python
body = response.json()
assert isinstance(body["id"], str)
assert body["status"] in {"pending", "confirmed", "cancelled"}
assert isinstance(body["totalAmountMinor"], int)
~~~

Nhưng cũng không nên **quá lỏng**: nếu `status` nhận giá trị mới mà client cũ thực sự crash, cần contract/compatibility test phát hiện. Độ chặt phải phản ánh **hợp đồng đã hứa và nhu cầu consumer**, không phải sở thích của người viết test.

### Field vắng mặt và null

Nếu `deliveryNote` optional, test cần xét:

~~~json
{}
~~~

và:

~~~json
{"deliveryNote": null}
~~~

đó có thể là hai trường hợp khác nhau về semantics. Một schema test có thể phát hiện một phần khác biệt; business test xác minh hành vi tương ứng.

## 12. API contract test và integration test có thể cùng dùng HTTP nhưng mục tiêu khác

Cùng một test gửi request tới server in-process:

~~~text
POST /v1/orders → 201 + Location
~~~

Nếu mục tiêu là xác minh HTTP status, headers, response schema và khả năng SDK đọc được, đó là **contract-focused test**.

Nếu mục tiêu là xác minh request đi qua controller, ORM và database thật và transaction ghi đúng record, đó là **integration-focused test**.

Có thể kết hợp trong một bài test nhưng cần biết **những lỗi nào vẫn chưa được bao phủ**:

| Bài test | Có thể dùng HTTP? | Có DB thật? | Rủi ro chính |
| --- | --- | --- | --- |
| Controller unit test | Có thể dùng mock request | Không | Mapping cục bộ và branch |
| API contract test | Thường có | Tùy cấu hình | Shape/status/semantics công bố |
| API + DB integration | Có thể có | Có | Persistence/transaction/wiring |
| E2E partner flow | Có | Thường nhiều dịch vụ thật | Outcome của hành trình |

**Không nên chỉ đổi tên `api_test` thành `e2e_test` rồi tuyên bố đã kiểm tra toàn tuyến.**

## 13. E2E: kiểm tra một hành trình, không phải mọi chi tiết riêng lẻ

Một E2E test quan trọng của Orders API:

~~~mermaid
sequenceDiagram
    participant C as Partner Test Client
    participant G as Public API Gateway
    participant O as Orders Service
    participant D as Orders DB
    participant I as Inventory
    participant E as Event Dispatcher
    participant R as Partner Test Receiver
    C->>G: POST /orders với credential + key
    G->>O: Auth, route, forward
    O->>I: Kiểm tra giữ hàng
    I-->>O: Reservation OK
    O->>D: Commit order + outbox
    D-->>O: Thành công
    O-->>C: 201 + Location
    C->>G: GET /orders/{id}
    G-->>C: 200 + resource
    E->>R: POST webhook order.created
    R-->>E: 204 ack
    C->>C: Assert trạng thái và side effects
~~~

**E2E thành công** có thể chứng minh đường đi quan trọng hoạt động trong môi trường test: credential đúng, gateway định tuyến, backend tạo đơn, DB lưu được, sự kiện ra khỏi hệ thống và receiver nhận.

Nhưng E2E trên **happy path** chưa chứng minh:

- Mọi giá trị biên như số lượng 0 hoặc overflow.
- Mỗi error code được map đúng.
- Tất cả consumer cũ đều tương thích.
- Retry an toàn khi callback mất response.
- Tải cao vẫn đáp ứng latency SLO.
- Mọi tenant đều được cô lập.
- Hệ thống hồi phục sau mất region hoặc dependency chậm.
- Toàn bộ trạng thái job/webhook đều đúng.

E2E nên là **một số hành trình quan trọng được chọn kỹ**, còn chi tiết và edge cases được kiểm chứng ở các lớp test gần nguồn lỗi hơn.

## 14. E2E “realistic” khác hoàn toàn “đụng production”

E2E không nhất thiết chạy trên production. Thường nên dùng **môi trường test/staging được cấu hình gần hành vi production**, với dữ liệu và credential thử nghiệm.

Một E2E nguy hiểm nếu:

- Gửi thanh toán thật không có kế hoạch đảo ngược.
- Dùng dữ liệu khách hàng thật trong fixture.
- Gửi webhook tới đối tác production khi chạy pipeline.
- Xóa resource đang được người khác sử dụng.
- Dùng token với scope quyền tối đa không cần thiết.

### Cách dựng E2E an toàn

- Test tenant/resource riêng, có lifecycle cleanup.
- Credential least privilege và thời hạn ngắn.
- Payment/inventory provider sandbox được chỉ định rõ.
- Event receiver test với signature verification và inbox.
- Request ID/correlation ID để chẩn đoán.
- Isolation theo test run để tránh dữ liệu chồng lấn.
- Thực hiện test có side effect theo chính sách, không tùy tiện trên production.

**E2E phải đại diện cho đường đi quan trọng mà không gây hậu quả ngoài phạm vi test.**

## 15. Mô hình “test pyramid”: hiểu ý tưởng, không xem là tỷ lệ cứng

Một cách hình dung:

~~~mermaid
flowchart TD
    A["Ít E2E: hành trình then chốt"] --> B["Một số contract + integration theo ranh giới"]
    B --> C["Nhiều unit tests: logic và edge cases"]
~~~

Số unit tests thường lớn vì:

- Chạy nhanh, deterministic, cho phản hồi sớm.
- Dễ bao phủ nhiều tổ hợp input và ranh giới.
- Khi fail thường xác định được rule bị lỗi.

Integration và contract tests cần đủ để bảo vệ **điểm tiếp xúc có rủi ro**, không nhất thiết có cùng số lượng. E2E đắt hơn, nên chọn những journey xuyên tuyến thật sự quan trọng.

### Tránh hiểu sai pyramid

- Không có tỷ lệ bắt buộc như “70% unit, 20% integration, 10% E2E”.
- Một service chủ yếu mapping/DB có thể cần nhiều integration tests hơn một thư viện thuật toán.
- Một gateway/API platform cần nhiều contract/security tests.
- Một workflow thanh toán nhiều service cần E2E/saga tests đáng kể.
- Không phải cứ tăng số unit tests là bù được việc thiếu provider verification.

**Tổ hợp kiểm thử nên dựa trên rủi ro, kiến trúc và chi phí bảo trì**, không chạy theo biểu đồ phần trăm.

## 16. Test doubles: stub, fake, mock và spy

Trong unit/contract tests, ta thường thay dependency bằng một **test double**. Tên gọi có nhiều biến thể giữa framework, nhưng ý nghĩa thường:

| Double | Đặc điểm | Dùng khi |
| --- | --- | --- |
| **Stub** | Trả response được định trước | Cần điều khiển nhánh xử lý |
| **Fake** | Triển khai đơn giản nhưng hoạt động được, ví dụ in-memory repository | Cần trạng thái mô phỏng |
| **Mock** | Có kỳ vọng về tương tác/calls | Kiểm chứng dependency được gọi đúng |
| **Spy** | Ghi lại tương tác để assert sau | Muốn quan sát calls mà ít cấu hình |
| **Dummy** | Chỉ lấp tham số, không được dùng | Không quan tâm dependency đó |

Ví dụ stub Inventory trả “còn hàng” giúp test nhánh tạo đơn thành công. Nhưng nếu stub trả response mà **Inventory thật chưa bao giờ trả**, test có thể đưa ra niềm tin giả.

### Vấn đề “mock đúng theo suy nghĩ của mình”

Giả sử consumer kỳ vọng:

~~~json
{"available": true, "reservedQuantity": 2}
~~~

Nhưng Inventory provider thật đổi `reservedQuantity` thành `reservedUnits`. Unit test dùng mock cũ vẫn xanh, trong khi production consumer đọc field sai. Một **contract test giữa consumer và provider**, hoặc integration test với provider thật, cần phát hiện mismatch này.

### Không lạm dụng interaction assertions

Một unit test yêu cầu method nội bộ được gọi đúng ba lần có thể fail khi refactor dù business outcome không đổi. Ưu tiên assert **behavior quan sát được**, trừ khi số lần gọi là invariant thực như chống double charge hoặc giới hạn outbound requests.

## 17. Môi trường test khác nhau quyết định loại lỗi quan sát được

| Môi trường | Phù hợp | Hạn chế chính |
| --- | --- | --- |
| Pure in-memory | Unit, property-based | Không phản ánh network/DB |
| Local database container | DB integration | Không chứng minh gateway/region thật |
| Mock HTTP server | Consumer contract/unit | Provider thật có thể khác |
| Provider verification instance | Contract | Có thể thiếu config edge |
| Ephemeral integration stack | Integration, component E2E | Setup/cost, chưa giống prod hoàn toàn |
| Staging nhiều service | Critical E2E | Shared state, flakiness, tốc độ |
| Production synthetic checks có kiểm soát | Availability/health, smoke hạn chế | Không nên tạo side effect nhạy cảm |

Đừng coi production là nơi tốt nhất cho mọi test. Những lỗi liên quan token/credential, quota, data leakage và giao dịch tài chính cần môi trường và quyền được kiểm soát.

### Tiêu chí môi trường tốt

- Test độc lập, seed/cleanup dữ liệu rõ.
- Version các dependency được biết và ghi lại.
- Có observability và request correlation.
- Không chia sẻ data nhạy cảm sai phạm vi.
- Có thể tái hiện lỗi.
- Độ nhất quán theo yêu cầu, không giả định mọi thành phần tức thời.

## 18. Mỗi cấp kiểm thử nên có một kiểu dữ liệu thử phù hợp

**Unit:** input nhỏ, đầy đủ boundary values và deterministic.

**Integration:** dữ liệu có foreign keys, unique constraints, transaction scenarios và migration states.

**Contract:** những request/response đại diện cho schema, field presence, status, header, content type, error type và consumer expectations.

**E2E:** một hoặc vài user journeys với resource IDs cô lập và side effects có thể truy vết.

Ví dụ cùng trường `quantity`:

| Test | Dữ liệu | Điều muốn chứng minh |
| --- | --- | --- |
| Unit | `-1`, `0`, `1`, số rất lớn | Quy tắc validation/overflow |
| Integration | Quantity hợp lệ, DB column constraint | DB lưu đúng/rollback đúng |
| Contract | Request `quantity=0` | HTTP status và error body theo spec |
| E2E | Quantity 2, SKU thử nghiệm còn hàng | Hoàn tất đơn và state cuối |

Không cần chạy lại **toàn bộ dải boundary** qua gateway và webhook nếu các lớp thấp đã bảo vệ logic, nhưng cần một số cross-layer tests để phát hiện wiring sai.

## 19. Dữ liệu giả phải có ý nghĩa nghiệp vụ

Một JSON như:

~~~json
{"customerId":"x","sku":"y","quantity":1}
~~~

có thể hợp lệ về schema nhưng vô nghĩa với hệ thống test nếu không có customer `x` và SKU `y`. Khi test E2E, fixture phải có liên kết đúng với tenant, quyền và tồn kho.

Các tình huống cần bao phủ:

- Customer thuộc tenant A, token thuộc tenant B.
- SKU không tồn tại hoặc hết hàng.
- Quantity vượt giới hạn business dù schema cho phép integer.
- Currency khác và rounding.
- Resource ở trạng thái không cho confirm/cancel.
- Duplicate key/payload và key conflict.
- Job trạng thái `queued/running/succeeded/failed`.
- Webhook event lặp, out-of-order, có chữ ký sai.

**Một fixture có thực trong sandbox không phải bằng chứng request đúng**, nếu bạn chưa biết quyền, trạng thái và các rule nghiệp vụ áp dụng lên nó.

## 20. Assertion phải gắn với rủi ro chính

Ví dụ test tạo đơn chỉ assert:

~~~python
assert response.status_code == 201
~~~

là yếu nếu mục tiêu là chống duplicate sau timeout. Cần thêm:

~~~text
Một idempotency key + cùng payload
→ một logical order duy nhất
→ không giữ hàng hai lần
→ không phát hai business event khác nhau cho cùng ý định
→ endpoint đối soát trả cùng kết quả hợp lệ
~~~

Tương tự, test webhook chỉ assert receiver trả `204` là chưa đủ nếu muốn xác minh đã ghi inbox bền vững, worker xử lý một lần và dữ liệu local hội tụ.

### Mức assert theo mục tiêu

| Mục tiêu | Assertion có ích |
| --- | --- |
| Unit | Giá trị trả, exception, invariant |
| Integration | DB records, transaction, message persistence |
| Contract | Method/path/status/headers/schema/error semantics |
| E2E | Kết quả cuối được quan sát qua API và side effects |
| Security | Resource/field ngoài quyền **không bị tiết lộ hoặc thay đổi** |
| Reliability | Sau fault injection vẫn đúng idempotency/consistency |

**Số lượng assertion không phải chất lượng.** Assertion có giá trị khi nó chứng minh một rủi ro đáng quan tâm đã được kiểm soát.
## 21. Kiểm thử HTTP contract: không chỉ kiểm tra body JSON

Một hợp đồng API thường có nhiều thành phần độc lập:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517
Cache-Control: no-store
X-Request-Id: req_82a

{"id":"ord_517","status":"pending"}
~~~

Một response contract test nên kiểm tra theo mức đã cam kết:

1. **Status code:** `201` khi đã tạo resource, `202` khi mới nhận xử lý.
2. **Content-Type:** `application/json` hoặc `application/problem+json` theo từng response.
3. **Headers:** `Location`, `ETag`, `Retry-After`, `WWW-Authenticate`, `Allow` khi thích hợp.
4. **Body schema:** required fields, type, enum, array shape, nullable.
5. **Semantics:** `status=pending` có nghĩa gì, resource ID gắn với kết quả nào.
6. **Versioning:** client cũ có được bỏ qua optional response fields không.
7. **Security:** header không chứa secret và body không lộ tài nguyên khác tenant.

### Đừng bắt mọi status có cùng body

`204 No Content` không có response body theo HTTP semantics. `304 Not Modified` cũng không mang representation body như `200`. Gateway có thể trả HTML hoặc không có body khi lỗi, nên SDK cần fallback phù hợp.

Ví dụ test yêu cầu JSON body cho mọi `2xx` sẽ sai với `204`. Test yêu cầu mọi timeout có `504` cũng sai vì một client-side network timeout có thể **không nhận được HTTP response**.

### Thiết kế assertions với độ chặt phù hợp

`Content-Type: application/json; charset=utf-8` có thể được biểu diễn/chuẩn hóa khác nhau theo thư viện; nên kiểm tra theo media type và parameters phù hợp, thay vì so khớp chuỗi tùy tiện nếu contract không yêu cầu exact value.

## 22. Negative contract tests: request lỗi phải thất bại *đúng cách*

Một hợp đồng tốt không chỉ mô tả happy path.

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <test-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-A","quantity":0}]
}
~~~

Giả sử contract định nghĩa lỗi validation là `422 Unprocessable Content`:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "errors": [
    {"pointer":"/items/0/quantity","code":"MUST_BE_POSITIVE"}
  ]
}
~~~

`errors` là trường extension theo **hợp đồng ứng dụng**, không phải thành viên chuẩn bắt buộc của Problem Details.

Các kịch bản cần kiểm chứng:

| Lỗi | Điều cần xác minh |
| --- | --- |
| JSON sai cú pháp | HTTP status và error body theo contract, không crash |
| Thiếu required field | Field error chỉ đúng vị trí |
| Field có kiểu sai | Không âm thầm ép kiểu nguy hiểm |
| Giá trị vượt range | Validation phát hiện |
| Media type không hỗ trợ | `415` khi phù hợp |
| Accept không được đáp ứng | `406` khi phù hợp |
| Method không hỗ trợ | `405` và `Allow` theo HTTP semantics |
| Credential thiếu/hết hạn | `401` và thách thức xác thực phù hợp |
| Caller không có quyền | `403` hoặc che giấu `404` theo policy |
| Trạng thái xung đột | `409`/`412` theo nguyên nhân |
| Vượt giới hạn | `413`/`429` theo tình huống |

Không phải mỗi API phải dùng đúng một mã cho mọi lỗi dữ liệu. **Đặc tả và runtime phải thống nhất**, người học phải phân biệt lỗi cú pháp, validation, trạng thái và quyền.

## 23. Kiểm thử authentication và authorization ở nhiều lớp

Authentication và authorization thường xuyên bị nhầm khi chỉ có unit tests cho hàm `hasPermission`.

### Unit

~~~python
def test_order_owner_can_read(permission_policy):
    assert permission_policy.can_read(
        principal={"tenantId": "org_a", "role": "reader"},
        order={"tenantId": "org_a"},
    ) is True

def test_other_tenant_cannot_read(permission_policy):
    assert permission_policy.can_read(
        principal={"tenantId": "org_a", "role": "reader"},
        order={"tenantId": "org_b"},
    ) is False
~~~

`permission_policy` là fixture giả định; đây là test policy cục bộ.

### Integration

- Token claims được middleware đọc và truyền tới handler đúng.
- Repository query tự ràng buộc tenant và không bỏ filter.
- Scope/role mapping đúng với policy thực.
- Một thay đổi DB không làm permission query trả hàng sai.

### Contract

- `401` khi không có credential hợp lệ.
- `403`/`404` khi principal không có quyền.
- Error body/headers không tiết lộ object/tenant.
- Trường nhạy cảm chỉ xuất hiện khi field-level permission cho phép.

### E2E

Một client thuộc `org_a` không thể đọc, ghi hoặc tải artifact của `org_b` ngay cả khi biết ID. Test đi qua public gateway, API và storage/result path, không chỉ một handler mock.

**Một unit test policy xanh không chứng minh toàn bộ hệ thống luôn gọi policy đó**. E2E/security integration giúp phát hiện route mới quên middleware hoặc download URL được cấp sai quyền.

## 24. Kiểm thử idempotency: rủi ro nằm sau response timeout

Một request tạo đơn có side effect:

~~~http
POST /v1/orders HTTP/1.1
Idempotency-Key: order-intent-017
Content-Type: application/json

{"customerId":"cus_104","items":[{"sku":"SKU-A","quantity":2}]}
~~~

Hành trình lỗi:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders API
    participant D as DB
    C->>G: POST với Idempotency-Key K
    G->>O: Forward
    O->>D: COMMIT order + key mapping
    D-->>O: Thành công
    Note over G: Mất response hoặc upstream timeout
    G-->>C: 504 hoặc client không nhận response
    C->>G: Retry cùng K và payload
    G->>O: Forward retry
    O-->>C: Cùng logical order theo hợp đồng
~~~

**Test chỉ có `201` happy path sẽ không phát hiện** duplicate khi lần đầu đã commit nhưng client không nhận response.

| Lớp | Điều cần kiểm tra |
| --- | --- |
| Unit | Hàm so khớp key/payload, chính sách TTL và conflict |
| Integration | Unique constraint + transaction key/order dưới concurrency |
| Contract | Same key/same payload và same key/different payload có response semantics đúng |
| E2E/fault injection | Commit rồi làm mất response, retry và đối soát không tạo hai đơn |

Nếu Inventory hoặc Payment cũng có side effects, test cần kiểm tra chúng không bị nhân đôi, không chỉ số order rows.

### Dùng fault injection đúng điểm

Muốn test “commit before timeout”, phải chủ động gây mất response **sau commit**; nếu chỉ giả `504` trước khi request tới service, không kiểm chứng được tình huống nhập nhằng quan trọng.

## 25. Retry, timeout và deadline cần nhiều loại test khác nhau

Một SDK hoặc service có thể retry theo `503`, `429`, lỗi mạng và timeout nhưng phải tôn trọng **total deadline**.

### Unit tests cho retry policy

- `429 Retry-After` được hiểu đúng.
- Backoff có cap và jitter trong range quy định.
- Không retry `403` nếu policy nói lỗi quyền là vĩnh viễn.
- Không reset total deadline qua mỗi attempt.
- Không retry POST không idempotent một cách mù quáng.
- Kết thúc khi attempt budget đã hết.

### Integration tests

- HTTP client library thực báo DNS/connect/read timeout ra sao.
- Connection pool wait có nằm trong timeout phù hợp không.
- Cancellation signal có được truyền tới downstream không.
- Service dependency lỗi chậm có làm cạn thread/pool không.

### Contract tests

- Provider trả `503`/`429` với error schema và `Retry-After` theo chính sách.
- SDK phân biệt HTTP error response với **network error không có response**.
- Nếu provider công bố retry policy theo endpoint, SDK xử lý đúng.

### E2E/fault tests

- Thêm latency qua gateway và DB để kiểm tra end-to-end deadline.
- Cho downstream chậm khiến circuit breaker/fail-fast hoạt động.
- Ngắt response sau commit để xác minh reconciliation.
- Bảo đảm nhiều tầng không nhân retry thành storm.

**Tăng timeout là chỉnh cấu hình, không phải bằng chứng hệ thống đáng tin.** Cần kiểm tra thời gian thực từ client và side effects khi request bị ngắt.

## 26. Kiểm thử API bất đồng bộ: `202` chưa phải outcome

Một luồng export:

~~~text
POST /v1/export-jobs              → 202 + jobId
GET  /v1/export-jobs/{jobId}      → 200 + status
GET  /v1/export-jobs/{jobId}/result → file
~~~

### Unit

State machine có cho phép:

~~~text
queued → running → succeeded
queued → running → failed
running → cancellation_requested → cancelled
~~~

Không cho phép một update stale làm `succeeded` quay về `running` khi contract yêu cầu terminal monotonicity.

### Integration

- Job queue lưu bền vững trước `202` nếu contract hứa acceptance.
- Worker claim/lease/retry và cập nhật status store đúng.
- Result artifact được ghi xong trước khi trạng thái `succeeded` được công bố.
- Cancel job không nhầm với client ngừng polling.

### Contract

- `202` có URI theo dõi.
- `GET status 200` có thể có body `status=failed` mà vẫn đúng HTTP.
- Tập terminal states/schema và polling hints đúng.
- `404`/`410` cho result/job không tồn tại hoặc hết hạn theo policy.

### E2E

Một export từ input thử nghiệm tới file result hợp lệ và có quyền tải. Thêm một hành trình job thất bại có chủ đích để xác nhận client dừng polling và thông báo đúng.

**E2E chỉ kiểm tra job succeeded không bảo vệ đủ hành vi khi failed/cancelled/timed_out.**

## 27. Kiểm thử webhook: gửi HTTP 204 chưa chứng minh xử lý đúng

Webhook thường có at-least-once delivery, có thể lặp hoặc sai thứ tự. Kiến trúc:

~~~mermaid
flowchart LR
    O["Orders DB"] --> X["Outbox"]
    X --> W["Webhook Sender"]
    W --> R["Receiver Endpoint"]
    R --> I[("Durable Inbox")]
    I --> P["Partner Business Logic"]
~~~

### Phân vai kiểm thử

| Lớp | Bài test có giá trị |
| --- | --- |
| Unit | Chữ ký, event parser, version guard, dedup key |
| Integration | Outbox transaction, inbox unique constraint, worker retry |
| Contract | Event envelope, signature headers, ack policy, error responses, version |
| E2E | Tạo đơn thực → event phát → receiver lưu → partner state hội tụ |
| Reliability/fault | Receiver commit inbox nhưng `204` mất; sender redeliver, không nhân effect |

### Những trường hợp không được quên

- Event `order.cancelled v13` đến trước `order.paid v12`.
- Event trùng có `deliveryId` khác nhưng `eventId` giống.
- Signature timestamp của replay attempt mới khác `occurredAt`.
- Receiver ack trước khi durable inbox commit (thiết kế nguy hiểm).
- DLQ sau khi hết retry window.
- Event quá retention, cần reconciliation thay vì replay.

**Contract test payload không thay thế test outbox/inbox transaction và business convergence.**

## 28. Schema evolution: version mới có thể phá client cũ dù provider tự test xanh

Provider bổ sung field:

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "totalAmountMinor": 350000,
  "fulfillmentChannel": "partner-warehouse"
}
~~~

Spec diff có thể nói **thêm optional response property**. Nhưng SDK cũ có thể strict-deserialize và từ chối field lạ.

Bộ test nên có:

1. **Contract diff** tìm breaking changes cấu trúc.
2. **Provider contract test** với schema mới.
3. **Consumer compatibility test** dùng SDK/adapter cũ thật với response mới.
4. **Unit test** cho unknown enum/optional field fallback.
5. **E2E canary** cho journey quan trọng, đo lỗi parse/client-side.
6. **Security review** nếu field mới chứa dữ liệu nhạy cảm.
7. **Performance regression** nếu field lớn làm response vượt SLO.

Không phải mọi optional field đều an toàn; kết luận cần dựa trên **consumer được hỗ trợ và cách parser xử lý**.

### Ma trận compatibility cơ bản

| | Server v1 | Server v2 |
| --- | --- | --- |
| Client v1 | Baseline | Backward compatibility |
| Client v2 | Rolling-deploy compatibility | New feature behavior |

Nếu client mới gọi endpoint chưa có ở server cũ trong một region, unit/contract chỉ chạy với v2 không phát hiện. Có thể cần rollout **server hỗ trợ trước, client dùng sau** hoặc capability detection.

## 29. Kiểm thử bảo mật không chỉ là một test bổ sung ở cuối

Một API có thể đúng tất cả field/type nhưng mắc BOLA (Broken Object Level Authorization). Ví dụ:

~~~http
GET /v1/orders/ord_b_of_org_b HTTP/1.1
Authorization: Bearer <valid-token-of-org_a>
~~~

Nếu response `200` tiết lộ đơn của `org_b`, API vẫn sai dù schema khớp OpenAPI hoàn hảo.

Một chiến lược:

- **Unit:** policy decisions với nhiều role/tenant.
- **Integration:** repository query scope theo tenant; auth middleware thực.
- **Contract:** status/error privacy khi denied, không làm lộ object.
- **E2E:** gọi qua public API với hai tenant và token thật của test environment.
- **Negative/abuse:** rate, payload size, enumeration, logging/signed URL boundaries.

### Không dùng test data production thật

Tạo hai tenant thử nghiệm và resource tương ứng. Kiểm tra cả status endpoint, export file, webhook subscription, replay và list/count/cursor nếu API có. Không chỉ check body, vì headers/cache/totalCount cũng có thể rò dữ liệu.

## 30. Kiểm thử hiệu năng và tải không “nằm gọn” trong bốn nhãn

Một câu hỏi “GET /orders có p99 dưới 800 ms khi tải tăng không?” cần **performance/load testing**, có thể kết hợp integration hoặc E2E environment.

| Kiểu kiểm thử bổ sung | Mục tiêu |
| --- | --- |
| Load test | Ứng xử ở lưu lượng mục tiêu |
| Stress test | Điểm bão hòa và cơ chế giảm tải |
| Soak test | Rò tài nguyên, memory, queue growth theo thời gian |
| Chaos/fault injection | Phục hồi khi dependency/network lỗi |
| Security testing | Phân quyền, input abuse, secret handling |
| Property-based/fuzz | Khám phá input/edge cases ngoài ví dụ thủ công |
| Migration/upgrade test | Giữ dữ liệu và API behavior khi nâng cấp |
| Accessibility/UI tests | Trải nghiệm người dùng khi có frontend |

Các loại này có thể chạy ở một hay nhiều phạm vi unit/integration/E2E. Chúng không phải “cấp thứ năm” bắt buộc thay thế contract.

### Performance assertion cần có điểm đo rõ

- Latency đo từ **client** hay **handler**?
- Tính DNS/connect/pool wait/gateway/response download không?
- Test data có đại diện phân phối kích thước thật?
- Số client/concurrency và request mix là gì?
- p99 tính trên bao nhiêu mẫu?
- Retry có được tính vào request amplification không?

Một service handler nhanh 50 ms không chứng minh client nhận kết quả trong 50 ms. Cũng không nên làm test throughput lớn chạy trong mỗi commit nếu gây CI chậm/flaky; có thể chạy theo lịch hoặc trước release.
## 31. Sắp xếp test trong CI/CD theo vòng phản hồi

Một pipeline hợp lý nên phát hiện lỗi **sớm, gần nguồn và với chi phí phù hợp**.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Unit tests + static checks"]
    B --> C["Schema/OpenAPI diff + linter"]
    C --> D["Integration tests DB/broker"]
    D --> E["Provider + consumer contract verification"]
    E --> F["Build artifact + deploy isolated environment"]
    F --> G["Critical E2E smoke"]
    G --> H["Release gate + canary"]
    H --> I["Post-deploy synthetic/observability"]
~~~

Không có quy định cứng mọi đội đều phải chạy các bước đúng thứ tự trên. Một dự án có thể chạy unit, integration và contract **song song** để tiết kiệm thời gian. Điều quan trọng là **không đưa một release có breaking interface rõ ràng ra production chỉ vì E2E happy path pass**.

### Phân bổ gợi ý theo nhịp

| Thời điểm | Nên ưu tiên |
| --- | --- |
| Trong lúc code | Unit tests, test nhỏ có thể chạy nhanh |
| Pull request | Unit + lint/spec diff + integration/contract quan trọng |
| Trước merge/release | Provider verification, consumer contracts, negative tests |
| Sau deploy staging | E2E workflows, gateway/security, async/webhook |
| Trước thay đổi hạ tầng lớn | Load/stress/migration/fault scenarios |
| Sau canary/prod rollout | Safe synthetic checks và metrics thật |

**CI xanh chỉ chứng minh các giả định được test trong phiên bản/môi trường đó**, không phải bằng chứng tuyệt đối rằng mọi client đều an toàn.

## 32. Chất lượng test: deterministic, độc lập và có thể chẩn đoán

Một E2E test fail 1/20 lần rồi xanh khi rerun có thể báo **race condition thật**, hoặc test data không được cô lập. Không nên chỉ cho phép rerun vô hạn tới khi xanh.

Nguyên nhân flakiness thường gặp:

- Dùng `sleep(2)` cố định thay vì chờ điều kiện.
- Nhiều test dùng cùng account, order ID hoặc idempotency key.
- Phụ thuộc đồng hồ hệ thống thực và timezone không cố định.
- Queue/eventual consistency nhưng assert ngay kết quả.
- Không cleanup tài nguyên được tạo.
- Mạng/shared staging và quota biến động.
- Test tự tạo event làm test khác nhận webhook.
- Dựa vào thứ tự chạy test hoặc state của suite trước.

### Chờ điều kiện có deadline, không chờ vô hạn

Mã giả:

~~~python
from time import monotonic, sleep

def await_job_terminal(get_status, *, timeout_seconds=30):
    deadline = monotonic() + timeout_seconds
    terminal = {"succeeded", "failed", "cancelled", "timed_out"}

    while monotonic() < deadline:
        status = get_status()
        if status["status"] in terminal:
            return status
        sleep(0.5)

    raise TimeoutError("Job did not become terminal in test budget")
~~~

Ví dụ dùng polling để **kiểm tra** job có trạng thái cuối trong budget, không phải một SDK polling hoàn chỉnh. Test production phải xử lý HTTP errors, cancellation và reset dữ liệu; không dùng `sleep` cố định trước một assertion duy nhất.

### Khi test fail, bằng chứng cần thiết

- Test/run ID và môi trường.
- Request/response đã redacted, HTTP status và error code.
- Trace ID của luồng qua gateway/backend.
- DB/job/event IDs thử nghiệm.
- Version của provider/consumer/SDK.
- Deadline và retry attempts.
- Thời điểm/điểm chờ và trạng thái thực.

Không log token, secret hoặc PII chỉ để chẩn đoán một bài test.

## 33. False confidence: khi một test xanh nhưng không bảo vệ điều ta tưởng

Một số mẫu:

| Test xanh vì... | Rủi ro còn lại |
| --- | --- |
| Unit chỉ stub Inventory luôn thành công | Inventory thật có timeout/schema khác |
| Repository fake dùng dict | DB thật có unique/lock/transaction lỗi |
| Contract test dùng mock provider do consumer tự tạo | Provider runtime không giống mock |
| Spec linter/validator pass | Backend không thực thi như spec |
| Provider test chỉ happy path | Error/status/migration chưa được bảo vệ |
| E2E chạy một tenant | Không phát hiện truy cập chéo tenant |
| E2E chỉ assert HTTP `201` | Side effects có thể tạo trùng |
| Test webhook chỉ assert `204` | Inbox/ERP có thể chưa commit |
| Chạy local và staging cùng version | Client v1/server v2 compatibility chưa test |
| Đo handler p50 | Gateway/client p99 có thể vượt deadline |
| Retry test gọi cùng một stub | Không chứng minh effect sau commit không lặp |
| Queue rỗng sau replay | Dữ liệu consumer có thể chưa hội tụ |

Cách chống false confidence không phải cứ viết thêm E2E, mà là **ghi rõ mỗi bài test bảo vệ invariant nào và còn giả định dependency nào**.

### Gắn traceability giữa rủi ro và test

Một artifact kiểm soát có thể ghi:

~~~text
Risk: duplicated order after gateway timeout
Invariant: one logical order per idempotency key+payload
Unit: key/payload matching
Integration: unique mapping transaction + concurrency
Contract: same key/different payload response
E2E/fault: commit then drop response, retry and reconcile
Monitoring: duplicate prevention/error rate
~~~

Việc này giúp đội xác định khoảng trống dễ hơn chỉ nhìn “coverage 85%”.

## 34. Coverage hữu ích nhưng không thay chất lượng thiết kế test

Code coverage cho biết **đoạn mã nào được thực thi bởi test**, không chứng minh assert phù hợp hoặc business outcome đúng.

Ví dụ `100% line coverage` vẫn có thể:

- Không test boundary 0/1/max.
- Không test request JSON thật qua validator.
- Không test concurrency trong DB.
- Không test HTTP status/error mapping.
- Không test SDK cũ với response mới.
- Không test gateway auth/tenant policy.
- Không test commit trước timeout.
- Không test late webhook hoặc event duplicate.

### Đánh giá test portfolio tốt hơn qua câu hỏi

1. Những business invariants nào được bảo vệ?
2. Những interface có nhiều consumer nào có contract verification?
3. Những ranh giới kỹ thuật nào có integration tests thật?
4. Những happy/negative E2E journeys nào được thử?
5. Security và reliability failure modes nào đã mô phỏng?
6. Những thay đổi schema/version nào được cảnh báo sớm?
7. Có bao nhiêu test flaky, bị bỏ qua hoặc không có owner?
8. Khi có incident thật, test nào lẽ ra phải ngăn được nó?
9. Mất bao lâu để xác định nguyên nhân khi pipeline fail?

**Coverage là một tín hiệu**, không phải thước đo duy nhất của chất lượng.

## 35. Ma trận kiểm thử theo rủi ro API

| Rủi ro / hành vi | Unit | Integration | Contract | E2E |
| --- | --- | --- | --- | --- |
| Tính tổng tiền đúng | **Chính** | Có thể bổ sung | Chỉ shape/semantics công bố | Journey mẫu |
| Validation quantity=0 | Rule cục bộ | Middleware/DB | **Status + error schema** | Một negative flow |
| Database transaction rollback | Fake chưa đủ | **Chính** | Quan sát kết quả khi lỗi | Fault journey chọn lọc |
| Thêm optional response field | Parser fallback | Serialization | **Provider/consumer compatibility** | Canary một số client |
| Thêm enum workflow status | **State machine** | Persist/serialize | **Schema + unknown state** | Job journey mẫu |
| Thêm endpoint mới | Handler rule | Router/gateway wiring | **Route/status/headers** | End-to-end accessibility |
| Tenant authz | Policy unit | DB/query/middleware | Denial response contract | **Cross-tenant negative E2E** |
| POST retry sau timeout | Key/payload rule | Unique/transaction | Retry semantics | **Commit-before-timeout fault** |
| HTTP 429/503 và backoff | Retry scheduler | Client/gateway behavior | Header/error schema | Load/fault scenarios |
| GET pagination/cursor | Cursor policy | Query ordering | Page representation | Multi-page workflow |
| Async `202`/job lifecycle | State transitions | Queue/status/artifact | Status/result contract | **Request-to-result** |
| Webhook duplicate/out-of-order | Dedup/version guard | Inbox/outbox | Event envelope/ack | **Delivery-to-convergence** |
| Webhook signature | Signing/verification | Raw body handler | Header/alg contract | Signed delivery smoke |
| Gateway `504` | Deadline policy | Proxy/app behavior | Observable error semantics | Fault recovery |
| Cache `ETag/304` | Validator builder | Cache/revalidation | Header/body rules | Client stale data smoke |
| New response PII | Field policy | Serializer/log/cache | Authorized fields | Cross-tenant/leak test |
| Performance p99 | Algorithm complexity | Query/DB benchmark | SLO doc, not schema alone | Load/E2E measure |

**“Chính” không có nghĩa loại khác không được kiểm tra.** Nó cho biết nơi nên đặt test mạnh nhất cho rủi ro đó để có phản hồi tốt và chi phí hợp lý.

## 36. Case study: unit xanh, contract đỏ, E2E không phát hiện

Một nhóm nâng Orders API từ v1 lên v2. Thay đổi:

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "totalAmountMinor": 350000,
  "fulfillmentChannel": "partner-warehouse"
}
~~~

Tất cả **unit tests** của Orders vẫn pass vì quy tắc tính tiền và state machine không thay đổi. **Integration tests** với DB cũng pass vì cột `fulfillment_channel` được lưu đúng.

Bộ **provider specification conformance** pass với OpenAPI mới, bởi field mới là optional hợp lệ. Một E2E test dùng client mới cũng pass.

Tuy nhiên, một **SDK cũ được hỗ trợ** bật chế độ reject unknown JSON properties. Nó không thể deserialize response khi thấy `fulfillmentChannel`. **Consumer contract/compatibility test chạy bằng SDK cũ** phát hiện lỗi.

### Phân tích

| Kết quả | Ý nghĩa thật |
| --- | --- |
| Unit pass | Logic nội bộ vẫn đúng |
| Integration pass | DB và mapping mới hoạt động |
| Spec-based contract pass | Provider khớp **spec mới** |
| E2E bằng client mới pass | Journey mới thành công |
| Consumer SDK v1 fail | Backward compatibility với client cũ bị phá |

### Hướng giải quyết

- Nếu contract cũ đã công bố response object mở rộng và SDK lỗi do strict config không phù hợp, cần hỗ trợ/sửa SDK theo chính sách.
- Nếu client cũ được provider hứa response closed-shape, phải có profile/capability/version phù hợp trước khi gửi field mới cho nó.
- Test CI cần đưa các SDK/consumer thuộc phạm vi hỗ trợ vào compatibility matrix.
- Rollout có thể dùng server capability trước, client opt-in sau và theo dõi parser errors.
- Không kết luận “API an toàn” chỉ vì schema diff không báo breaking.

**Bài học:** “Contract test” không phải một nút bấm duy nhất. Đặc tả của provider và kỳ vọng của consumer là hai nguồn bằng chứng cần được đối chiếu.

## 37. Case study: E2E tạo đơn xanh nhưng phát sinh duplicate khi gateway timeout

**Bối cảnh:** QA có E2E chạy:

~~~text
POST /orders → 201
GET /orders/{id} → 200
Webhook order.created → 204
~~~

Test pass mỗi release. Trong production, gateway timeout sau khi Orders đã commit. Client retry POST với key mới và tạo hai đơn.

### Test đã bỏ sót gì?

- Unit không kiểm tra chính sách idempotency theo **một ý định nghiệp vụ**.
- Integration không kiểm tra concurrent insert hoặc transaction key/order.
- Contract không mô tả và xác minh behavior cùng key/payload.
- E2E chỉ chạy mạng tốt, không có fault injection sau commit.

### Bộ test bổ sung đúng ranh giới

~~~mermaid
flowchart TD
    A["Unit: key/payload semantics"] --> B["Integration: DB unique + transaction"]
    B --> C["Contract: same key responses"]
    C --> D["Fault E2E: commit then drop response"]
    D --> E["Assert: one order + no double side effects"]
~~~

Điều kiện test:

1. Tạo một idempotency key mới cho mỗi logical intent của bài test.
2. Gửi POST, để backend commit rồi cố tình ngắt response.
3. Retry cùng key và payload.
4. Tra trạng thái theo API được công bố.
5. Kiểm tra **một** order, không có double reservation/payment.
6. Bảo đảm event outbox chỉ phản ánh một business event theo hợp đồng.

**Chỉ assert response HTTP của lần retry là 201/200 chưa đủ**; phải kiểm chứng side effect và kết quả cuối.

## 38. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Unit test nhiều thì không cần integration” | Fake không mô phỏng DB/network thật | Test ranh giới cần thiết |
| “Có HTTP request là E2E” | Có thể chỉ là controller in-process | Mô tả SUT và dependency thật |
| “Integration test luôn phải chạy mọi service” | Có thể chỉ DB/queue boundary | Giữ phạm vi theo rủi ro |
| “Contract test chỉ validate JSON” | Hợp đồng còn status, headers, semantics | Test toàn bộ phần được hứa |
| “OpenAPI valid nghĩa backend hợp đồng đúng” | Spec là tuyên bố, runtime có thể lệch | Provider conformance |
| “Mock contract xanh nghĩa provider xanh” | Stub có thể khác provider | Provider verification |
| “Provider schema mới pass nên client cũ chạy” | SDK cũ có strict parser | Consumer compatibility |
| “E2E là test tốt nhất cho mọi edge” | Chậm và khó phủ tổ hợp | Unit/property/contract cho edges |
| “E2E xanh chứng minh authz an toàn” | Có thể chưa test cross-tenant | Negative security tests |
| “Chỉ cần test HTTP 201” | Side effects có thể sai/trùng | Assert nghiệp vụ và DB/event |
| “Test `204` webhook là xử lý xong” | Receiver có thể chỉ lưu inbox | Test worker + reconciliation |
| “Timeout là transaction rollback” | Commit có thể đã xảy ra | Fault after commit + idempotency |
| “Mỗi retry là một request độc lập không cần budget” | Có thể tạo storm/duplicate | Retry policy + total deadline |
| “Test database fake đủ chứng minh atomicity” | Fake không có isolation/unique thật | Real DB integration |
| “100% line coverage nghĩa chất lượng cao” | Coverage không đo correctness | Risk/invariant mapping |
| “Một E2E dài bao hết mọi thứ” | Fail khó chẩn đoán, thiếu edge | Chia test theo cấp |
| “E2E production là chân thực nhất nên luôn chạy” | Side effect và privacy risk | Safe test environment |
| “Sleep 3s là đủ chờ job” | Timing biến động và flaky | Poll theo điều kiện có deadline |
| “Flaky test có thể rerun vô hạn” | Che race/defect thật | Diagnose root cause |
| “Một tenant test đủ cho authz” | Không phát hiện BOLA | Test nhiều scope/tenant |
| “Test 429 phải gửi tải thật trong mọi PR” | Tốn chi phí, gây nhiễu | Tách policy unit/contract và load tests |
| “Mock đúng interface thì provider chắc đúng” | Mock có thể sai giả định | Verified consumer/provider contract |
| “Schema diff không breaking nên rollout an toàn” | Behavioral/operational changes | Compatibility + E2E canary |
| “Không cần kiểm tra message ordering” | Queue có thể giao lặp/sai thứ tự | Version guard + fault tests |
| “Test đã pass hôm qua chứng minh version hôm nay đúng” | Dependencies/config có thể đổi | Versioned artifacts + CI |
| “Không có lỗi 5xx nghĩa client khỏe” | SDK có thể fail deserialize sau 200 | Client telemetry và compatibility tests |

## 39. Checklist thiết kế bộ kiểm thử API

### Phạm vi và mục tiêu

- [ ] Mỗi nhóm test nêu rõ **SUT, ranh giới và dependency thật/fake**.
- [ ] Có bản đồ business invariants và rủi ro quan trọng.
- [ ] Unit tests đủ cho validation, state transitions và giá trị biên.
- [ ] Integration tests dùng dependency thật ở ranh giới cần chứng minh.
- [ ] Contract tests xác minh paths, methods, media types, status, headers và schemas.
- [ ] Provider verification không chỉ dựa vào consumer-created stub.
- [ ] Consumer/SDK phiên bản được hỗ trợ có compatibility tests.
- [ ] E2E bao phủ một số hành trình nghiệp vụ quan trọng.
- [ ] Các loại test không lặp tràn lan cùng một happy path mà bỏ quên failure modes.

### HTTP, bảo mật và reliability

- [ ] Có negative request tests cho missing/invalid fields.
- [ ] Có test `401`, `403`/`404` theo permission/tenant policy.
- [ ] Đã kiểm tra object-level và field-level authorization xuyên tenant.
- [ ] Các error responses có schema/code ổn định và không lộ secret.
- [ ] Unit/integration/contract tests cho idempotency và conflict.
- [ ] Có fault test **commit trước khi mất response** cho POST quan trọng.
- [ ] Có retry/deadline budget và `429`/`503` handling test.
- [ ] Phân biệt transport timeout (không có HTTP status) với `504`.
- [ ] Có contract/e2e tests cho job `202`, failed/cancelled/result TTL nếu dùng.
- [ ] Có tests cho webhook signature, dedup, out-of-order và replay.
- [ ] ETag/cache, pagination và schema evolution được thử khi có trong API.
- [ ] Có performance/load/fault tests riêng cho các SLO quan trọng.

### Chất lượng vận hành bộ test

- [ ] Test data/tenant/credential được cô lập, không dùng secrets production.
- [ ] Test có setup/cleanup và không phụ thuộc thứ tự chạy.
- [ ] Chờ async theo điều kiện và deadline, không sleep mù.
- [ ] Có traces/logs đã redacted để điều tra failure.
- [ ] Contract artifacts/spec/SDK versions được gắn với release.
- [ ] Pipeline phân chia kiểm tra nhanh và kiểm tra tốn chi phí.
- [ ] Test flaky được điều tra, không rerun vô hạn để che lỗi.
- [ ] Thay đổi hợp đồng có compatibility matrix client/server.
- [ ] Có owner bảo trì fixtures, mocks và provider states.
- [ ] Khi production incident xảy ra, bổ sung regression test **đúng ranh giới lỗi**.

## 40. Tự luyện: chọn đúng loại test và xác định điều chưa được chứng minh

**Tình huống A — Hàm tính tiền.** Muốn kiểm tra 0, 1, số lượng âm và hai item cùng currency. Nên bắt đầu bằng loại test nào?

**Gợi ý:** Unit test cho logic thuần và giá trị biên; thêm integration nếu DB precision/rounding có rủi ro.

**Tình huống B — Transaction.** Orders DB ghi order nhưng outbox insert lỗi, hệ thống vẫn commit order. Cần loại test nào là trọng tâm?

**Gợi ý:** Integration test với transaction/DB thật, ép outbox failure và assert rollback.

**Tình huống C — Header.** Provider đổi `Location` thành header khác, JSON body vẫn đúng. Bài test nào phát hiện?

**Gợi ý:** API contract test kiểm tra cả headers và status, không chỉ body.

**Tình huống D — Stub không giống provider.** Client test pass vì stub trả `quantityAvailable`, provider thật trả `availableQuantity`. Cần bổ sung gì?

**Gợi ý:** Consumer contract cần được provider verification hoặc integration với provider thực.

**Tình huống E — Client cũ.** Server thêm response field và OpenAPI validator pass, nhưng SDK cũ crash khi parse. Bài test nào đang thiếu?

**Gợi ý:** Consumer compatibility test với SDK/parser cũ đang được hỗ trợ.

**Tình huống F — Hành trình tạo đơn.** Muốn xác minh gateway, auth, Orders, Inventory, DB và webhook cùng hoạt động. Dùng cấp test nào?

**Gợi ý:** E2E với một luồng đã chọn, dữ liệu và quyền thử nghiệm cô lập.

**Tình huống G — Giới hạn E2E.** E2E tạo một đơn với quantity 2 và pass. Có thể kết luận API từ chối quantity 0 không?

**Gợi ý:** Không. Cần unit validation và contract negative test.

**Tình huống H — Tenant khác.** Unit test policy từ chối cross-tenant, nhưng endpoint mới quên middleware. Bài nào có thể phát hiện?

**Gợi ý:** API integration/security và E2E negative với hai tenant.

**Tình huống I — Retry sau commit.** Gateway trả `504` sau khi đơn được tạo. Client retry; hệ thống sinh hai đơn. Cần test ở đâu?

**Gợi ý:** Unit key rules, integration unique/transaction, contract retry semantics và fault E2E commit-before-timeout.

**Tình huống J — Network timeout.** SDK không nhận response và gán `HTTP 504` vào exception. Có hợp đồng đúng không?

**Gợi ý:** Không nhất thiết; client-side timeout có thể không có HTTP response. Test SDK error classification.

**Tình huống K — Job `failed`.** GET status trả HTTP `200` cùng `status=failed`. Client hiểu là job thành công. Loại test nào phát hiện?

**Gợi ý:** Contract semantics/SDK tests và E2E failed-job flow.

**Tình huống L — Webhook lặp.** Provider gửi cùng event ba lần nhưng receiver ghi ba giao dịch. Cần sửa những ranh giới nào?

**Gợi ý:** Unit dedup, inbox unique integration, consumer contract, fault E2E và business receipt uniqueness.

**Tình huống M — Test flaky.** E2E chờ `sleep(3)` rồi assert webhook đã nhận; lúc pass lúc fail. Nên cải thiện?

**Gợi ý:** Chờ điều kiện với deadline, kiểm tra queue/trace và cô lập dữ liệu, không chỉ tăng sleep.

**Tình huống N — 100% coverage.** Bộ unit cover mọi dòng nhưng production bị lỗi do pool exhausted. Vì sao?

**Gợi ý:** Coverage không kiểm tra connection pooling/load; cần integration, performance và fault tests.

**Tình huống O — API list.** Cursor pagination bỏ mất item khi dữ liệu được chèn giữa hai trang. Loại test nào?

**Gợi ý:** Query integration và contract pagination semantics; có thể cần E2E multi-page dưới concurrent writes.

**Tình huống P — Thay đổi version.** Server v2 pass E2E bằng client v2; client v1 vẫn được hỗ trợ. Đã đủ release chưa?

**Gợi ý:** Chưa. Cần client v1 ↔ server v2 compatibility, và client v2 ↔ server v1 nếu triển khai cuốn chiếu.

**Tình huống Q — Error body.** API trả `422` nhưng body chứa HTML stack trace. Test nào cần bắt?

**Gợi ý:** Negative contract tests cho media type/error schema, security tests chống rò thông tin.

**Tình huống R — Latency.** Handler p50 là 20 ms nhưng client p99 vượt 3 giây. Nên kiểm chứng ở đâu?

**Gợi ý:** Phân rã DNS/connect/pool/gateway/DB/downstream/download; load/E2E performance chứ không chỉ unit.

**Tình huống S — Mock đạt mọi trường hợp.** Mock tự cấu hình giống ý tưởng của nhóm nhưng provider đổi schema. Làm sao giảm false confidence?

**Gợi ý:** Provider verification against published consumer contracts, có versioning và runtime conformance.

**Tình huống T — Release gate.** Pull request thêm field optional, linter báo không breaking; có thể merge/deploy ngay không?

**Gợi ý:** Kiểm tra consumer parsers cũ, semantics, auth/privacy, performance và rollout; không dùng schema diff làm bằng chứng duy nhất.

## Ghi nhớ

**Unit test** bảo vệ logic cục bộ và các giá trị biên; **integration test** bảo vệ hành vi khi các thành phần thực tương tác; **contract test** bảo vệ giao diện và kỳ vọng đã cam kết giữa provider–consumer; **E2E test** bảo vệ một số hành trình nghiệp vụ quan trọng qua hệ thống. Chúng hỗ trợ nhau, không phải bốn mức thay thế tuần tự.

Để kiểm thử API hiệu quả, hãy bắt đầu bằng **rủi ro và điều kiện đúng cần chứng minh**, rồi đặt assertion ở ranh giới phù hợp. Các lỗi như **strict SDK parser, database transaction, authz xuyên tenant, retry sau commit, webhook duplicate và timeout mạng** không thể được giải quyết bằng một kiểu test duy nhất. Schema conformance, business correctness, security và operational reliability cần bằng chứng khác nhau.

Hãy giữ phần lớn feedback nhanh và dễ chẩn đoán, tăng integration/contract coverage tại ranh giới quan trọng, chỉ dùng E2E cho những hành trình thực sự cần kiểm chứng toàn tuyến. Kết hợp CI, dữ liệu thử nghiệm cô lập, fault injection có kiểm soát và quan sát sau triển khai. Mục tiêu không phải **có nhiều test xanh**, mà là xây API **giao tiếp đúng hợp đồng, giữ đúng dữ liệu và an toàn khi hệ thống thay đổi hoặc gặp sự cố**.
