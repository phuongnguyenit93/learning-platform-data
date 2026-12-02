# Thiết kế các bất biến nghiệp vụ có thể kiểm chứng tại ranh giới API

## 1. “Request hợp lệ” chưa chắc tạo ra kết quả nghiệp vụ hợp lệ

Một ứng dụng gọi API để giữ chỗ ba sản phẩm:

```http
POST /v1/stock-reservations HTTP/1.1
Host: inventory.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: reserve-order-1042

{
  "orderId": "ORD-1042",
  "sku": "SKU-07",
  "quantity": 3
}
```

Một request khác, từ đơn hàng khác, cũng xin giữ ba sản phẩm đó cùng lúc. Kho chỉ còn năm sản phẩm khả dụng. Cả hai payload đều đúng JSON Schema, `quantity=3` là số nguyên dương, token còn hiệu lực và đơn hàng đều có thật. Nhưng **không thể cho phép cả hai giữ chỗ** vì tổng số lượng được giữ sẽ vượt quá lượng có thể cung ứng.

Một lỗi phổ biến:

```text
Request A: đọc available = 5
Request B: đọc available = 5
Request A: kiểm tra 5 >= 3 → cho phép
Request B: kiểm tra 5 >= 3 → cho phép
Request A: ghi reservation quantity = 3
Request B: ghi reservation quantity = 3
Kết quả: 6 sản phẩm được giữ trong khi chỉ có 5
```

Ở đây, **kiểm tra input đã thành công nhưng bất biến nghiệp vụ bị phá vỡ**. Vấn đề không nằm ở JSON, HTTP method hay một dòng `if` đơn lẻ; nó nằm ở việc hệ thống không bảo đảm điều kiện phải luôn đúng dưới các lịch thực thi đồng thời.

Trong chương **Tính lũy đẳng, đồng thời và tính nhất quán** của module `INTEGRATION_API_FUNDAMENTALS`, bài này tập trung vào cách **thiết kế bất biến nghiệp vụ (*business invariants*) có thể phát biểu, thực thi và kiểm chứng tại ranh giới API**. Chúng ta sẽ liên hệ chúng với hợp đồng request-response, HTTP preconditions, idempotency, transaction, consistency, bảo mật, hiệu năng và các trường hợp lỗi tích hợp.

**Thông điệp chính:** Bất biến không chỉ là một điều kiện được ghi trong tài liệu. Nó là **cam kết về trạng thái và hiệu ứng nghiệp vụ** mà hệ thống phải duy trì, kể cả khi hai caller gửi request cùng lúc, response bị mất, service khởi động lại hoặc sự kiện được giao lặp.

## 2. Bất biến là gì? Phân biệt với validation và yêu cầu nghiệp vụ

**Bất biến nghiệp vụ** là một mệnh đề phải đúng đối với những trạng thái hoặc thời điểm được quy định trong mô hình nghiệp vụ. Ví dụ:

- Không có hai đơn được chấp nhận cùng một mã đơn đối tác trong cùng phạm vi tenant.
- Tổng số sản phẩm đã giữ không vượt quá mức có thể cấp phát theo mô hình tồn kho.
- Một yêu cầu hoàn tiền không hoàn quá số tiền còn được phép hoàn.
- Chuyển trạng thái chỉ được diễn ra theo cạnh được định nghĩa trong vòng đời đơn hàng.
- Một business operation được retry không tạo thêm một khoản ghi nợ hay event nghiệp vụ tương đương ngoài ý định.

**Bất biến không giống một validation rule trên từng field.**

| Khái niệm | Câu hỏi trả lời | Ví dụ | Điểm thực thi điển hình |
| --- | --- | --- | --- |
| **Syntactic validation** | Payload có parse được không? | JSON hợp lệ, `quantity` là integer. | HTTP parsing, schema validation. |
| **Semantic input validation** | Giá trị có hợp lệ theo contract không? | `quantity` nằm trong khoảng 1–100. | Boundary/service validation. |
| **Precondition** | Điều kiện để chấp nhận transition ở trạng thái hiện tại? | Đơn ở `confirmed`, version vẫn là 7. | Transaction hoặc conditional write. |
| **Business invariant** | Điều gì **không được bị phá vỡ** bởi kết quả của những transitions được phép? | `reserved <= onHand`; tổng hoàn tiền không vượt tổng đã thu. | Mô hình dữ liệu, transaction và workflow. |
| **Postcondition** | Nếu operation đã thành công, điều gì phải đúng sau đó? | Đã có chính xác một reservation active mang operation ID tương ứng. | Khi commit và khi phản hồi/đối soát. |
| **Authorization policy** | Ai được phép thực hiện operation trên đối tượng nào? | Caller có quyền thao tác trong tenant và order cụ thể. | Resource server/transaction. |
| **SLO/operational constraint** | Chất lượng vận hành nào được kỳ vọng? | P99 latency dưới ngưỡng đặt ra. | Giám sát, capacity/limit controls. |

Một validation rule như `quantity > 0` có thể được kiểm tra độc lập trên request; bất biến `reserved <= available` cần **trạng thái được bảo vệ và kiểm tra nguyên tử**. Một authorization check đôi khi được xem là bất biến bảo mật (“không caller nào tạo giao dịch ngoài tenant được phép”), nhưng cần đặt đúng trong mô hình quyền và trust boundary.

### 2.1. Bất biến có phạm vi

Mệnh đề “mỗi mã đơn phải duy nhất” chưa đủ rõ. Có thể là:

```text
UNIQUE(externalOrderId)                            // Toàn hệ thống?
UNIQUE(tenantId, externalOrderId)                  // Theo tenant?
UNIQUE(partnerId, externalOrderId, orderType)      // Theo đối tác và loại?
```

Những bất biến này **khác nhau về nghiệp vụ**. Trước khi viết code hoặc unique constraint, phải xác định chính xác **phạm vi định danh và nguồn có thẩm quyền của tenant/partner**.

### 2.2. Bất biến phải có thời điểm kiểm chứng

“Giữ chỗ không vượt hàng tồn” có thể đúng tại **commit** trong transaction nhưng biến động ở thời điểm đọc replica sau đó. “Một giao dịch sổ cái cân bằng” thường phải đúng **ngay sau khi transaction ghi sổ hoàn tất**, không chỉ cuối tháng. Với workflow đa dịch vụ, một số điều kiện chỉ có thể hứa đúng tại **trạng thái hoàn tất** hoặc sau một thời hạn hòa giải đã công bố.

Vì vậy, mỗi bất biến cần nói rõ **đúng với trạng thái nào, ở boundary nào và sau bao lâu**.

## 3. Cách phát biểu một bất biến đủ rõ để kiểm thử

Một mẫu mô tả có thể dùng cho tài liệu thiết kế:

| Thành phần | Nội dung cần nêu |
| --- | --- |
| **ID và tên** | `INV-STOCK-001 — Không giữ quá tồn có thể cấp phát`. |
| **Phạm vi** | Theo `(tenantId, warehouseId, sku)`. |
| **Đại lượng/nguồn dữ liệu** | `onHand`, `reservedActive`, `safetyStock` lấy từ dữ liệu có thẩm quyền. |
| **Mệnh đề** | `reservedActive + safetyStock <= onHand` trong các trạng thái đã cam kết. |
| **Operation làm thay đổi** | Tạo/hủy reservation, nhập/xuất/điều chỉnh kho, hết hạn giữ chỗ. |
| **Precondition** | Caller có quyền, order hợp lệ, số lượng dương, nguồn hàng đủ và version phù hợp. |
| **Điểm bảo đảm** | Transaction và conditional update tại storage bảo vệ cùng tập dữ liệu. |
| **Kết quả khi vi phạm** | Không ghi reservation; trả lỗi conflict với code ổn định. |
| **Postcondition khi thành công** | Reservation ID và lượng được giữ có thể tra cứu; invariant còn đúng. |
| **Kiểm thử/quan sát** | Concurrent stress, property test, audit sum và alert. |
| **Ngoại lệ hợp lệ** | Nếu cho phép oversell có kiểm soát, phải mô hình hóa thành chính sách riêng, không âm thầm phá invariant. |

Không nhất thiết mọi dự án phải có bảng dài như vậy; nhưng nếu không thể giải thích **scope, predicate và chỗ bảo đảm**, thường vẫn chưa có một bất biến có thể kiểm chứng.

### 3.1. Công thức khái niệm

Gọi `S` là trạng thái có thẩm quyền, `R` là request, `C` là ngữ cảnh caller đã xác thực và `T(S,R,C)` là transition.

```text
Invariant: I(S) = true

Nếu operation được chấp nhận và commit:
  P(S, R, C) = true
  S' = T(S, R, C)
  I(S') = true
  Q(S, S', R, C) = true

Nếu P không thỏa:
  không commit tác động nghiệp vụ bị cấm
  trả lỗi theo contract
```

`P` là precondition, `I` là invariant, `Q` là postcondition. Đây là **ký hiệu mô hình hóa**, không phải ngữ nghĩa được HTTP tự động thực thi. Với asynchronous workflows, phải nêu rõ “được chấp nhận để xử lý” khác “transition nghiệp vụ đã commit”.

### 3.2. Viết mệnh đề có thể kiểm chứng, không dùng lời hứa mơ hồ

| Mơ hồ | Có thể kiểm chứng hơn |
| --- | --- |
| “Không tạo đơn trùng.” | “Tối đa một order active theo `(tenantId, externalOrderId)`; request replay cùng idempotency key không tạo order thứ hai.” |
| “Kho không âm.” | “Tại commit của reservation, `available >= 0` theo công thức và scope kho được định nghĩa.” |
| “Không hoàn tiền quá.” | “Tổng refund đã thành công và đang được giữ quyền xử lý không vượt `capturedAmount` của payment, theo cùng currency/precision.” |
| “Chỉ chủ đơn được hủy.” | “Operation cancel chỉ được commit nếu identity đã xác thực có quyền trên order trong tenant của mình và state thuộc tập được hủy.” |
| “API retry an toàn.” | “Cùng idempotency key, payload fingerprint và scope trong TTL không tạo thêm một business effect; replay trả kết quả đã định.” |
| “Event không bị xử lý lặp.” | “Mỗi `eventId` trong scope của consumer chỉ có tối đa một lần ghi business effect vào storage.” |

## 4. Nhóm bất biến quan trọng trong tích hợp API

| Nhóm | Mệnh đề điển hình | Rủi ro khi bỏ sót |
| --- | --- | --- |
| **Uniqueness** | Một external reference ánh xạ tối đa một resource trong scope. | Tạo đơn/khách/thanh toán trùng. |
| **Bounds** | Số lượng tồn, hạn mức tín dụng, số ghế không vượt biên. | Oversell, chi quá hạn mức. |
| **Conservation** | Tổng tiền ghi Nợ và ghi Có cân bằng theo currency/ledger rules. | Sổ cái lệch, mất đối soát. |
| **State transition** | Chỉ đi qua những trạng thái được phép. | Hủy sau khi giao, thanh toán hai lần. |
| **Temporal** | Không chấp nhận giao dịch quá hạn hoặc lùi thời điểm trái chính sách. | Token/hạn giữ chỗ hết hạn vẫn được dùng. |
| **Referential** | Resource liên quan tồn tại/hợp lệ tại thời điểm commit. | Order tham chiếu SKU sai hoặc đã bị khóa. |
| **Authorization/isolation** | Không sửa/đọc tài nguyên ngoài tenant/quyền. | BOLA, lộ dữ liệu, thay đổi trái phép. |
| **Idempotent business effect** | Một operation logic không tác động hai lần khi retry. | Gửi hai lần, hoàn hai lần, phát hai event khác nghĩa. |
| **Ordering/monotonicity** | Version hay sequence không lùi, event cũ không ghi đè state mới. | Trạng thái cuối bị rollback bởi thông điệp trễ. |
| **Cross-system settlement** | Những bước tạm thời được đối soát về trạng thái hoàn tất/có thể phục hồi. | Các hệ thống thấy kết quả mâu thuẫn lâu dài. |

Một API có thể có **nhiều bất biến cùng lúc**. Ví dụ tạo refund phải đảm bảo đủ quyền, amount đúng currency/precision, captured balance còn, payment state được phép, idempotency key không lặp sai và tổng ghi sổ cân bằng.

## 5. Thiết kế từ command nghiệp vụ thay vì chỉ CRUD

Một resource API có thể dùng REST-style URIs, nhưng không nên buộc mọi transition vào một `PATCH /orders/{id}` cho phép caller tùy ý đặt `status`.

### 5.1. API mơ hồ

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Content-Type: application/merge-patch+json

{"status":"cancelled"}
```

Nếu server chỉ kiểm tra `status` là enum hợp lệ, caller có thể sửa đơn đã giao, bỏ qua điều kiện hoàn tiền hoặc side effects cần thiết.

### 5.2. API biểu diễn hành động và bất biến

```http
POST /v1/orders/ORD-1042/cancellations HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: cancel-ORD-1042
Content-Type: application/json

{"reason":"customer_requested"}
```

Hợp đồng operation `cancel` có thể cam kết:

1. Caller được phép hủy đơn này.
2. State hiện tại thuộc `{created, confirmed}`.
3. Chưa có một cancellation operation tương đương đã thành công.
4. Bước release stock/refund được thực hiện theo workflow được công bố.
5. Nếu được chấp nhận, có cancellation ID/operation ID để theo dõi.

Command endpoint **không bắt buộc** về mặt REST; hệ thống có thể mô hình hóa việc tạo một cancellation resource, dùng PATCH với conditional transition hoặc một dạng operation khác. Điều quan trọng là **hợp đồng thể hiện điều kiện và hiệu ứng nghiệp vụ**, không cho người gọi sửa state trực tiếp vô kiểm soát.

## 6. Chọn ranh giới bảo đảm: aggregate, transaction, service và workflow

Không phải bất biến nào cũng nên kiểm trên toàn bộ hệ thống phân tán ở mỗi request. Cần chọn một **nguồn quyết định có thẩm quyền** (*single writer* hoặc cơ chế đồng thuận/transaction tương đương) cho từng bất biến quan trọng.

```mermaid
flowchart TD
    C["HTTP request"] --> A["Xác thực và validate"]
    A --> B["Authorize resource và operation"]
    B --> D["Business command handler"]
    D --> E["Atomic transition tại storage"]
    E --> F["Commit + outbox event"]
    F --> G["HTTP response"]
    F --> H["Async workers/consumers"]
    H --> I["Reconciliation và invariants liên dịch vụ"]
```

Các lớp có nhiệm vụ khác nhau:

- **Boundary:** parse, validate, authenticate, authorize và xác định request intent.
- **Domain/transaction:** bảo đảm invariants trước/sau transition bằng storage phù hợp, không chỉ bằng controller.
- **Integration:** phát hiện và xử lý retries, duplicate messages, timeout và thất bại từng bước.
- **Observation/reconciliation:** phát hiện tình huống bất thường ngoài dự kiến, drift giữa systems và bù/khôi phục.

### 6.1. Một aggregate giúp giới hạn phạm vi bất biến

Trong thiết kế miền, *aggregate boundary* thường được chọn sao cho những bất biến mạnh có thể được thực thi trong một transaction. Ví dụ một bản ghi stock balance theo `(warehouse, sku)` giữ `onHand` và `reserved`, giúp kiểm tra available atomically.

Nếu invariant cần ghi vào **nhiều databases độc lập**, phải quyết định có dùng transaction coordination, reservation/escrow, saga hoặc một workflow mang trạng thái trung gian. Không được tuyên bố rằng hai lệnh HTTP thành công riêng lẻ tạo ra một atomic transaction toàn cục.

## 7. Bất biến tồn kho: từ biểu thức đến conditional update

Giả sử kho có:

```text
onHand = 10
reserved = 6
safetyStock = 1
available = onHand - reserved - safetyStock = 3
```

Muốn giữ thêm `quantity=3`, invariant là:

```text
onHand >= 0
reserved >= 0
safetyStock >= 0
onHand - reserved - safetyStock >= 0
```

Nếu mô hình cho phép oversell có kiểm soát, **đó là một bất biến khác** với ngưỡng được định nghĩa rõ (ví dụ `available >= -oversellLimit`), chứ không phải bỏ qua điều kiện khi không đủ hàng.

### 7.1. Sai lầm kiểm trước rồi ghi sau

```typescript
// Anti-pattern: hai request có thể cùng đọc available cũ.
const stock = await repository.findStock(warehouseId, sku);
if (stock.onHand - stock.reserved - stock.safetyStock < quantity) {
  throw conflict("INSUFFICIENT_STOCK");
}
await repository.incrementReserved(warehouseId, sku, quantity);
```

Ngay cả khi `findStock` chạy rất nhanh, request khác vẫn có thể thay state giữa hai bước. Đây là race *check-then-act*.

### 7.2. Update có điều kiện nguyên tử

Một mẫu SQL minh họa cho storage hỗ trợ atomic conditional update:

```sql
UPDATE stock_balances
SET reserved = reserved + :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND warehouse_id = :warehouse_id
  AND sku = :sku
  AND :quantity > 0
  AND on_hand - reserved - safety_stock >= :quantity;
```

Nếu đúng **một row** bị cập nhật, phép giữ chỗ đã vượt qua điều kiện **tại thời điểm update nguyên tử** của row đó, với giả định cơ chế lưu trữ/isolation phù hợp. Nếu **0 rows**, không được vội suy chỉ có “hết hàng”: cũng có thể không tồn tại stock row, sai tenant, SKU bị khóa hoặc quantity không hợp lệ. Sau khi phân quyền, service cần map nguyên nhân thành lỗi an toàn.

Muốn tạo reservation record cùng lúc với tăng `reserved`, cần một **transaction bao trùm cả hai thay đổi**; nếu chỉ tăng counter rồi insert thất bại, dữ liệu sẽ không nhất quán.

```sql
BEGIN;

-- Kiểm tra/update balance như trên.
-- Chỉ tiếp tục khi update được đúng một row.

INSERT INTO stock_reservations (
  id, tenant_id, order_id, warehouse_id, sku, quantity, status
) VALUES (
  :reservation_id, :tenant_id, :order_id, :warehouse_id,
  :sku, :quantity, 'active'
);

COMMIT;
```

Đây là **skeleton**, không phải một script đầy đủ chạy nguyên trạng. Ứng dụng phải kiểm tra số rows cập nhật, rollback khi không đạt, ràng buộc FK/uniqueness, isolation, lock order và xử lý transaction retries khi có deadlock/serialization failure.

### 7.3. Những tác động khác cũng phải duy trì invariant

Bảo vệ `reserve` nhưng để một API `adjustStock` giảm `onHand` không kiểm `reserved` vẫn có thể tạo `available < 0`. Cần liệt kê **mọi command ghi** ảnh hưởng `onHand`, `reserved`, `safetyStock` (nhập kho, xuất kho, trả hàng, hủy reservation, hết hạn, điều chỉnh kiểm kê) và buộc chúng tuân thủ cùng bất biến.

## 8. Bất biến tiền tệ: giới hạn hoàn tiền và bảo toàn sổ cái

Giả sử thanh toán `PAY-9` đã capture 500.000 VND. Một số yêu cầu hoàn tiền được gửi đồng thời. Nếu cả hai nhìn thấy số dư hoàn lại 300.000 VND và mỗi yêu cầu hoàn 200.000 VND, việc kiểm trước rồi ghi sau có thể dẫn đến vượt mức cho phép.

### 8.1. Không chỉ tổng refund thành công

Một mô hình thận trọng có thể dùng:

```text
capturedMinor = 500000
refundedSucceededMinor = 200000
refundReservedOrProcessingMinor = 100000

refundableMinor =
  capturedMinor
  - refundedSucceededMinor
  - refundReservedOrProcessingMinor
  = 200000
```

Nếu chỉ tính refund **đã hoàn tất** mà bỏ qua các refund **đang xử lý đã được cấp quyền giữ tiền**, hai requests có thể cùng được chấp nhận và sau đó đều thành công, vượt mức capture. Mô hình phải quy định rõ status nào chiếm ngân sách hoàn tiền và khi nào được release.

### 8.2. Một transition phải kiểm soát lượng được giữ

```text
I_PAYMENT:
  capturedMinor >= 0
  refundedSucceededMinor >= 0
  refundReservedOrProcessingMinor >= 0
  refundedSucceededMinor + refundReservedOrProcessingMinor
      <= capturedMinor
```

Khi accept `refundAmountMinor`, service cần atomically reserve amount theo payment scope, dùng transaction/conditional update hoặc storage bảo đảm tương đương. Ngoài ra, transaction/refund identity và idempotency operation phải được bảo vệ khỏi replay.

### 8.3. Chính xác về đơn vị và tiền tệ

Không dùng floating-point nhị phân tùy tiện để kiểm soát ngưỡng tài chính. Dùng amount integer theo đơn vị nhỏ nhất hoặc decimal chính xác **theo currency/scale contract**. Không cộng USD và VND vào cùng một invariant balance mà không có quy tắc FX và hệ đơn vị rõ.

### 8.4. Sổ cái cân bằng là một bất biến khác

Với double-entry ledger, một invariant điển hình:

```text
Với mỗi journal entry đã commit, theo cùng currency:
sum(debits) = sum(credits)
```

Từng journal entry phải được ghi nguyên tử với các legs tương ứng; không gửi debit sang một service, credit sang service khác rồi khẳng định tổng thể đã cân bằng khi chỉ một bên thành công. Với chuyển tiền nhiều currency, phải mô hình hóa các legs FX và số dư theo nguyên tắc kế toán áp dụng; phép cộng số tiền khác currency là sai đơn vị.

**Hợp đồng API nên nêu business effect** (“refund được chấp nhận”, “refund thành công”, “refund không thể xử lý”), nhưng cách sổ cái duy trì tính cân bằng cần được bảo vệ tại hệ thống có thẩm quyền.

## 9. Bất biến trạng thái: không cho cập nhật enum tùy tiện

Một vòng đời đơn hàng minh họa:

```mermaid
stateDiagram-v2
    [*] --> created
    created --> confirmed: confirm
    created --> cancelled: cancel
    confirmed --> shipped: ship
    confirmed --> cancelled: cancel
    shipped --> delivered: deliver
    cancelled --> [*]
    delivered --> [*]
```

Bất biến không phải “`status` nằm trong tập enum”; nó là:

```text
Tại mọi transition đã commit:
  (oldStatus, command, newStatus) thuộc tập cạnh hợp lệ.
```

Ví dụ:

- `confirmed + ship -> shipped` có thể hợp lệ nếu đủ hàng, đủ quyền và chưa hủy.
- `delivered + cancel -> cancelled` **không hợp lệ** theo state machine này.
- `cancelled + ship -> shipped` **không hợp lệ**.
- Một request `confirm` lặp có thể được xem là **recognized retry** hoặc bị từ chối theo contract; không suy từ HTTP method.

### 9.1. State transition phải kiểm đúng trạng thái ở commit

```sql
UPDATE orders
SET status = 'shipped',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'confirmed'
  AND version = :expected_version;
```

Với **0 rows**, không được tạo event `OrderShipped`. Server cần phân biệt không tồn tại/không có quyền, version cũ và state không hợp lệ **không làm lộ dữ liệu trái quyền**.

### 9.2. Transition có nhiều điều kiện

`confirm` có thể đòi hỏi payment authorized, reservation còn hiệu lực và địa chỉ giao hàng hợp lệ. Nếu chúng nằm ở các service khác nhau, state machine cần trạng thái trung gian như `confirmation_pending` hoặc một cơ chế coordination. Không được khẳng định transition “confirmed” đã hoàn tất khi chỉ một phần điều kiện được bảo đảm.

## 10. Tính duy nhất: áp vào storage, không chỉ query trước khi tạo

Một cặp request tạo đơn cùng mã:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: request-A

{"externalOrderId":"WEB-1001","items":[{"sku":"SKU-07","quantity":1}]}
```

và một request khác có `Idempotency-Key: request-B` nhưng **cùng** `externalOrderId` trong cùng tenant.

Hai operation khác nhau có thể cùng chạy:

```text
T1: SELECT... WHERE externalOrderId = WEB-1001 → none
T2: SELECT... WHERE externalOrderId = WEB-1001 → none
T1: INSERT order
T2: INSERT order
```

Chỉ dùng `SELECT` trước `INSERT` có race. Một schema có thể bảo vệ bằng:

```sql
CREATE TABLE orders (
  id VARCHAR(80) PRIMARY KEY,
  tenant_id VARCHAR(80) NOT NULL,
  external_order_id VARCHAR(120) NOT NULL,
  status VARCHAR(32) NOT NULL,
  version BIGINT NOT NULL,
  UNIQUE (tenant_id, external_order_id)
);
```

Nếu business key chỉ được unique trong **các đơn active**, cần thiết kế partial uniqueness hoặc cơ chế khác phù hợp storage và lifecycle. Không đặt `UNIQUE(tenant, key)` rồi âm thầm cấm tái sử dụng khi hợp đồng lại cho phép reuse sau khi hủy.

**Một unique violation không tự chứng minh đó là replay hợp lệ.** Server cần kiểm operation identity và request fingerprint để phân biệt hai caller/nghiệp vụ trùng khóa với cùng operation được gửi lại.

## 11. Đồng thời và lost update: HTTP preconditions

Client A và B cùng đọc representation version 7:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{"id":"ORD-1042","status":"confirmed","shippingNote":"Giao buổi sáng"}
```

Client A gửi:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"shippingNote":"Giao sau 18:00"}
```

Client B cũng sửa order trên cơ sở version cũ. Nếu A commit trước và representation mới có strong ETag `"order-v8"`, request B với `If-Match: "order-v7"` sẽ không thỏa HTTP precondition; khi đánh giá precondition theo RFC 9110, **`412 Precondition Failed`** là phản hồi thông thường.

### 11.1. Version check và invariant nghiệp vụ phục vụ hai mục tiêu

- **Version/ETag precondition:** tránh client ghi đè trạng thái thay đổi sau lần đọc trước.
- **Business invariant:** đảm bảo dù client có version mới nhất, transition vẫn hợp lệ, ví dụ không chuyển `delivered` thành `cancelled`.

Một client có ETag mới **không được bỏ qua** quy tắc số lượng hay trạng thái. Ngược lại, business rule “status còn confirmed” không luôn đủ để ngăn lost update cho hai field độc lập nếu ứng dụng cần phối hợp version.

### 11.2. Khi thiếu `If-Match`

Một API yêu cầu cập nhật có điều kiện có thể trả **`428 Precondition Required`** theo contract nếu request thiếu precondition. Với `If-Match` đã gửi nhưng không thỏa, **`412`** khác với **`409 Conflict`** do trạng thái nghiệp vụ. Đừng trả mọi trường hợp concurrency thành cùng một mã, vì client sẽ không biết cần re-fetch version hay thay đổi workflow.

### 11.3. ETag không phải một số phiên bản mà client được tự ý tăng

ETag là validator **opaque** do server quản lý. Client không nên tự đổi `"order-v7"` thành `"order-v8"`. Với `If-Match`, HTTP dùng **strong comparison**; weak ETag như `W/"order-v7"` không đạt strong comparison. Server phải liên kết ETag với representation và phiên bản mà nó đang bảo vệ theo ngữ nghĩa HTTP, không dùng một chuỗi tùy tiện tạo false match.

## 12. Tính lũy đẳng tại ranh giới API: bảo vệ business effect

Một request tạo refund có thể được gửi lại vì response mất:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant R as Refund API
    participant D as Storage
    C->>R: POST /refunds + Idempotency-Key K
    R->>D: Atomic: reserve amount, lưu operation K
    D-->>R: Commit
    R--xC: 201 hoặc 202 bị mất trên mạng
    Note over C: Không rõ operation đã được nhận?
    C->>R: POST /refunds + cùng key K và payload
    R->>D: Tra operation K
    D-->>R: K đã được chấp nhận/hoàn thành
    R-->>C: Kết quả theo replay contract
```

**Idempotency ở tầng API** là cam kết mà một logical operation được gửi lặp theo quy tắc không tạo business effect thêm ngoài ý định. Nó khác với **idempotent HTTP method**: `PUT`/`DELETE` được định nghĩa idempotent theo hiệu ứng dự định trong HTTP semantics, nhưng không có nghĩa response mọi lần giống nhau hoặc side effects tùy ý được phép nhân đôi.

### 12.1. Một idempotency contract đủ rõ

| Thuộc tính | Quyết định phải ghi |
| --- | --- |
| **Key** | Client tạo một key cho một logical operation; format và độ dài được công bố. |
| **Scope** | Gắn với tenant/merchant, endpoint hoặc loại operation và identity đáng tin. |
| **Fingerprint** | Những phần nào của method/URI/body/semantic parameters phải giống nhau khi retry? |
| **TTL** | Server nhớ kết quả bao lâu; hết TTL có thể xảy ra gì? |
| **Trạng thái** | `in_progress`, `accepted`, `succeeded`, `failed` có semantics ra sao? |
| **Replay** | Trả lại status/body/Location cũ hay kết quả tương đương theo contract? |
| **Key reuse khác payload** | Trả lỗi conflict, không âm thầm nhận như request cũ. |
| **Race** | Hai requests cùng key đến đồng thời được xử lý atomically thế nào? |
| **Downstream** | Side effects được dedup qua payment provider, outbox, ledger và consumers ra sao? |

**Không có một lựa chọn mặc định áp cho mọi API.** Provider có thể trả kết quả đã lưu cho operation hoàn tất, trả `409` riêng khi cùng key đang xử lý, hoặc cung cấp operation-status resource. Hãy công bố rõ để client không phải đoán.

### 12.2. Đừng dùng fingerprint làm bản sao raw JSON thiếu hợp đồng

Hai payload có thứ tự JSON keys khác nhau có thể mang cùng ý nghĩa, nhưng `"000123"` và `"123"` có thể là hai IDs **khác nhau**. Canonicalization để tính fingerprint phải theo **quy tắc do contract định nghĩa**, không tự ép kiểu, bỏ số 0 đầu hoặc lowercase business IDs. Với JSON duplicate keys, parser có thể giải nghĩa khác nhau; nên từ chối input nhập nhằng nếu không có semantics an toàn.

### 12.3. Lưu operation record cùng transition

Một mẫu:

```text
BEGIN TRANSACTION
  INSERT operation(scope, key, fingerprint, status='processing')
      with UNIQUE(scope, key)
  CHECK payment refundable amount / reserve amount atomically
  INSERT refund reservation / business resource
  INSERT outbox event for committed transition
  UPDATE operation status='accepted', result reference
COMMIT
```

Nếu insert operation và business effect ở hai commits riêng không được phối hợp, crash có thể gây “đã hoàn tiền nhưng không nhớ idempotency key” hoặc “đã nhớ key nhưng không tạo refund”. Cần thiết kế transaction/operation recovery để bảo vệ hậu quả đó.

## 13. Đặt business invariant và idempotency trên cùng đường ghi

Giả sử một client gửi hai request khác idempotency key nhưng cùng refund source và amount. **Idempotency theo key không tự ngăn** hai logical operations khác nhau làm vượt captured amount. Ngược lại, invariant `totalRefund <= captured` không tự giải thích đây là replay cùng operation hay refund thứ hai hợp lệ.

Ba lớp bảo vệ có thể cùng tồn tại:

1. **Operation identity:** một key trong scope không tạo hai operation records.
2. **Business uniqueness:** một reference nguồn không được tạo trùng khi hợp đồng quy định.
3. **Resource invariant:** dù có bao nhiêu logical operations hợp lệ, tổng amount không vượt ngưỡng.

Không thể thay cả ba bằng một câu “POST có Idempotency-Key nên an toàn”. Cần test riêng từng lớp dưới race.

## 14. Outbox, sự kiện lặp và bất biến khi tích hợp bất đồng bộ

Một order commit trạng thái `shipped` rồi phải phát event cho delivery service. Nếu database commit trước nhưng publish event thất bại, downstream có thể không biết shipment. Nếu publish trước commit rồi transaction rollback, downstream có thể xử lý một event cho transition chưa xảy ra.

### 14.1. Transactional outbox

Một cách triển khai trong một database transaction:

```text
BEGIN
  UPDATE order status/version với điều kiện nguyên tử
  INSERT outbox(eventId, aggregateId, version, type, payload)
COMMIT

Background publisher:
  Đọc outbox chưa được phát
  Publish event
  Đánh dấu đã gửi theo chính sách
```

Outbox giúp **gắn thay đổi state với ý định phát event** ở cùng transaction. Nhưng publisher có thể phát **lặp** khi mất ACK, vì vậy consumer cần idempotent handling theo `eventId`, business key hoặc aggregate version.

### 14.2. Inbox/dedup ở consumer

```sql
BEGIN;

INSERT INTO processed_events(consumer_name, event_id)
VALUES (:consumer_name, :event_id)
ON CONFLICT DO NOTHING;

-- Chỉ nếu INSERT thực sự tạo row mới:
--   áp dụng business transition của event trong cùng transaction.

COMMIT;
```

Đây là **pseudocode SQL theo phong cách PostgreSQL**, trong đó code ứng dụng phải kiểm tra số rows insert trước khi ghi business effects. Nếu mark “đã xử lý” và update tài nguyên nằm ở hai transactions, crash giữa hai bước có thể làm mất event logic.

### 14.3. “Exactly once” phải nói rõ scope

Trong môi trường phân tán, không nên hứa “event sẽ chỉ được giao đúng một lần” chỉ nhờ message broker. Có thể bảo đảm **một business effect không bị ghi hai lần trong storage cụ thể** nhờ unique constraint, transaction và dedup; vẫn có thể có nhiều deliveries/attempts. Với emails, HTTP calls ra nhà cung cấp hoặc thanh toán bên ngoài, cần cơ chế idempotency/đối soát của downstream để kiểm soát side effects.

## 15. Invariant xuyên dịch vụ: cần trạng thái trung gian và phục hồi

Một checkout đi qua Payments, Inventory và Orders:

```mermaid
flowchart LR
    A["Create checkout"] --> B["Reserve stock"]
    B --> C["Authorize payment"]
    C --> D["Confirm order"]
    B -->|Không đủ stock| X["Reject checkout"]
    C -->|Payment failed| Y["Release reservation"]
    D -->|Commit failed| Z["Reconcile / retry / compensate"]
```

Nếu không có distributed transaction bảo đảm nguyên tử giữa ba dịch vụ, không thể khẳng định chúng **luôn đồng bộ cùng khoảnh khắc**. Hợp đồng nên biểu diễn:

```text
checkout.status:
  pending
  reserving_stock
  authorizing_payment
  confirmed
  rejected
  compensation_pending
  failed_needs_reconciliation
```

### 15.1. Invariant mạnh và invariant hội tụ

- **Invariant mạnh:** không tạo hai refund approvals vượt mức captured **tại payment ledger**; cần enforce atomically ở nơi có thẩm quyền.
- **Consistency goal có thể hội tụ:** Orders projection ở analytics cuối cùng nhận đủ events và khớp trạng thái sau một khoảng được định nghĩa.
- **Workflow guarantee:** nếu payment authorized nhưng order không confirm, hệ thống **sẽ retry hoặc giải phóng authorization** theo rule/timeout, nhưng phải nêu rõ ngữ nghĩa hoàn tất, cách báo lỗi và trường hợp cần xử lý thủ công.

Không mô tả một consistency goal “eventually” như một invariant luôn đúng ở mọi thời điểm. Cần định nghĩa **trạng thái trung gian hợp lệ, thời điểm kiểm chứng, deadline và đường phục hồi**.

### 15.2. Compensation không nhất thiết hoàn tác hoàn hảo

Một saga có thể gọi compensation để release stock hoặc void payment authorization, nhưng một email đã gửi không thể “thu hồi” khỏi hộp thư nhận. Tiền đã capture có thể cần **một giao dịch refund mới**, không phải xóa dòng tiền quá khứ. Vì vậy, compensation là **hành động nghiệp vụ bổ sung** với invariants và audit riêng, không phải phép đảo ngược toán học mọi side effect.

## 16. Các bất biến theo thời gian và thứ tự sự kiện

Một số invariant phụ thuộc thời điểm:

- Không dùng reservation sau `expiresAt`.
- Không accept discount sau khi chương trình khuyến mãi kết thúc.
- Một event có sequence thấp hơn state đã áp dụng không được rollback state mới.
- Một settlement không được ghi trước khi những điều kiện nghiệp vụ bắt buộc hoàn tất.

### 16.1. Dùng nguồn thời gian có thẩm quyền

Giả sử client gửi:

```json
{
  "reservationId": "RES-17",
  "clientOccurredAt": "2026-11-27T08:10:00Z"
}
```

Nếu bảo đảm “reservation chưa hết hạn **khi server chấp nhận**”, server không được tin `clientOccurredAt` là đồng hồ có thẩm quyền. Client có thể offline, lệch giờ hoặc cố tình gửi quá khứ. Cần kiểm tra bằng thời gian của thành phần có thẩm quyền hoặc policy đã thống nhất tại transaction boundary.

### 16.2. Race khi job hết hạn và confirm cùng lúc

Worker expiry và command confirm có thể cùng nhìn reservation `active`. Nếu cả hai transition dựa vào read-then-write, chúng có thể cùng tạo side effects. Một thiết kế có thể dùng conditional updates:

```sql
UPDATE reservations
SET status = 'confirmed',
    version = version + 1
WHERE id = :id
  AND status = 'active'
  AND expires_at > CURRENT_TIMESTAMP;
```

Expiry worker tương tự chỉ chuyển `active -> expired` khi đã quá hạn. Chỉ một transition được commit hợp lệ theo cơ chế atomic của storage; cần xét đồng hồ/transaction timestamp semantics cụ thể của DB và chính sách xử lý tại đúng ranh giới thời hạn.

### 16.3. Event ordering và version

Nếu consumer nhận `OrderDelivered(version=12)` rồi sau đó `OrderShipped(version=11)`, không được thay trạng thái cuối từ `delivered` về `shipped`. Có thể dùng aggregate version, expected version, causal ordering hoặc state-machine guard tùy hệ thống. Dùng timestamp client đơn thuần để quyết định “event nào mới hơn” có thể sai vì clock skew.

## 17. Authorization là bất biến an toàn xuyên suốt toàn operation

Một caller có token `orders:write` nhưng muốn sửa đơn của tenant khác. **Không đủ** chỉ kiểm scope trước khi ghi:

```http
POST /v1/orders/ORD-OTHER-TENANT/cancellations HTTP/1.1
Authorization: Bearer <caller-token>
Content-Type: application/json

{"reason":"requested"}
```

Kiểm tra tối thiểu:

1. Credential hợp lệ cho API, audience và issuer đúng.
2. Identity/tenant từ nguồn đã xác thực, không tin `tenantId` tự khai.
3. Caller có quyền command `cancel` trên **order cụ thể**.
4. Resource ở state cho phép hủy.
5. Các side effects và outbox chỉ áp vào đúng tenant đã phân quyền.

### 17.1. Conditional write phải bao gồm scope quyền khi thích hợp

```sql
UPDATE orders
SET status = 'cancelled',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND status IN ('created', 'confirmed');
```

Đây không phải authorization policy đầy đủ: user có thể chỉ được hủy **đơn của chính mình**, còn tenant predicate mới chỉ cách ly giữa tenants. Nhưng predicate giúp giảm rủi ro update ngoài phạm vi khi race xảy ra.

### 17.2. Đừng làm lộ thông tin qua phân loại lỗi

Nếu order thuộc tenant khác, server có thể trả `404` để không tiết lộ sự tồn tại theo policy. Không trả `409 ORDER_ALREADY_DELIVERED` cho order mà caller **không có quyền biết**. Error code, `currentState` và response timing đều có thể là kênh tiết lộ dữ liệu.

## 18. Tách bạch validation lỗi, precondition lỗi và invariant conflict

Một operation có thể bị từ chối vì những nguyên nhân khác nhau. Mã HTTP thích hợp giúp client chọn hành vi phục hồi.

| Tình huống | HTTP thường cân nhắc | Lý do | Client nên làm gì? |
| --- | --- | --- | --- |
| JSON sai cú pháp | `400 Bad Request` | Request không parse được. | Sửa payload. |
| `amountMinor` âm hoặc kiểu sai | `400`/`422` theo contract | Nội dung request không hợp lệ. | Sửa giá trị. |
| Resource không tồn tại/không được tiết lộ | `404 Not Found` | Không có target khả dụng. | Kiểm tra ID/quyền. |
| Resource tồn tại nhưng trạng thái cấm thao tác | `409 Conflict` | Conflict với trạng thái hiện tại. | Lấy state mới, đổi workflow. |
| Business key đã dùng bởi operation khác | `409 Conflict` | Vi phạm uniqueness quy định. | Đối soát/chọn reference khác. |
| `If-Match` không khớp | `412 Precondition Failed` | HTTP precondition không thỏa. | Re-fetch version rồi quyết định lại. |
| Thiếu `If-Match` khi bắt buộc | `428 Precondition Required` | API yêu cầu conditional request. | Lấy validator và gửi điều kiện. |
| Hết rate quota | `429 Too Many Requests` | Lưu lượng của caller vượt limit. | Backoff/defer theo hợp đồng. |
| Service overload/unavailable | `503 Service Unavailable` | Năng lực dịch vụ tạm thời không đáp ứng. | Retry có kiểm soát, kiểm idempotency. |
| Lỗi chương trình/transaction không phân loại | `500`/`503` hoặc lỗi phù hợp | Không mặc nhiên là input sai. | Điều tra và phục hồi theo policy. |

### 18.1. 409 không có nghĩa client được retry liên tục

Nếu `REFUND_LIMIT_EXCEEDED` xảy ra vì không còn balance hoàn được, thử lại cùng request mỗi giây chỉ tăng tải. Ngược lại, một `409` do cùng idempotency key đang xử lý **có thể** được phục hồi bằng polling/status lookup theo contract; cần **code riêng**.

### 18.2. 412 không đồng nghĩa invariant bị phá

`412` là **request không vượt qua HTTP precondition**; server chưa cần kết luận transition sẽ vi phạm invariant nếu bỏ precondition. Client không được tự sửa ETag hoặc tự override update chỉ vì muốn vượt qua conflict.

### 18.3. Đừng biến mọi lỗi thành 500

Một yêu cầu giữ chỗ khi đã hết hàng thường là **kết quả nghiệp vụ dự đoán được**, không phải hạ tầng hỏng. Nếu API trả `500`, retry middleware có thể lặp vô ích và làm hệ thống quá tải. Phải phân biệt **business rejection** với **system failure** trong error catalog và metrics.

## 19. Problem Details: làm rõ invariant nào khiến request bị từ chối

RFC 9457 cung cấp `application/problem+json` cho lỗi HTTP có cấu trúc:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-92c1

{
  "type": "https://inventory.example.org/problems/insufficient-stock",
  "title": "Không thể giữ chỗ vì không đủ tồn khả dụng",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "detail": "Số lượng yêu cầu vượt mức có thể cấp phát.",
  "operation": "reserve_stock"
}
```

`code`, `operation` và `X-Request-ID` là extensions/quy ước của API, **không phải members bắt buộc của RFC 9457**. `type` định danh problem type có thể được consumer dùng ổn định; `title`/`detail` là text dành cho người đọc, có thể được bản địa hóa.

### 19.1. Có nên trả số tồn còn lại?

Một `409 INSUFFICIENT_STOCK` có thể trả `availableQuantity` nếu caller **được quyền biết** và nếu số đó là snapshot có ý nghĩa. Nhưng con số có thể thay đổi ngay sau response do concurrency; nó không phải reservation. Với tenant khác hoặc catalog nhạy cảm, việc lộ số tồn có thể vi phạm quyền riêng tư hoặc bí mật kinh doanh. **Không phải càng nhiều metadata lỗi càng tốt.**

### 19.2. Một catalog theo bất biến

| Invariant/code | HTTP minh họa | Điều kiện | Hướng phục hồi |
| --- | --- | --- | --- |
| `INSUFFICIENT_STOCK` | `409` | Không còn lượng tồn được phép reserve. | Giảm quantity/chọn kho khác; không retry mù. |
| `EXTERNAL_REFERENCE_CONFLICT` | `409` | Business key đã được dùng bởi resource khác. | Đối soát hoặc chọn key hợp lệ khác. |
| `INVALID_ORDER_TRANSITION` | `409` | State hiện tại không cho command. | Lấy state mới/chọn workflow khác. |
| `REFUND_LIMIT_EXCEEDED` | `409` | Tổng refund + holds vượt captured. | Giảm amount/đối soát. |
| `STALE_RESOURCE_VERSION` | `412` | `If-Match` không thỏa. | Re-fetch, review và quyết định lại. |
| `PRECONDITION_REQUIRED` | `428` | Thiếu conditional header bắt buộc. | Lấy validator rồi gửi header. |
| `IDEMPOTENCY_KEY_REUSED` | `409` theo contract | Cùng key nhưng request khác fingerprint. | Tạo operation mới với key mới nếu đó là ý định thật. |
| `INVALID_AMOUNT` | `422` theo contract | Amount sai kiểu/range/currency/precision. | Sửa input. |

**Không dựa vào `detail` string để viết business logic client.** Hãy dùng status và `type`/`code` đã cam kết, đồng thời xử lý body không phải JSON khi lỗi xuất phát từ gateway.

## 20. HTTP response phải phản ánh giai đoạn đã đạt được

Trong workflow có bước bất đồng bộ, các trạng thái **received**, **accepted**, **committed**, **settled** khác nhau.

| Giai đoạn | Có thể công bố bằng | Điều provider thực sự cam kết |
| --- | --- | --- |
| Đã nhận HTTP bytes | Không nhất thiết có response thành công. | Chỉ có traffic đến gateway, chưa có operation. |
| Đã validate và nhận job bền vững | `202 Accepted` + operation ID/status URL. | Công việc được chấp nhận để xử lý, chưa chắc thành công. |
| Đã tạo resource giao dịch bền vững | `201 Created` + `Location`. | Resource tồn tại theo contract, business postconditions đến mức đã cam kết. |
| Đã cập nhật thành công không cần body | `204 No Content`. | Update đã hoàn tất theo API contract; response không có body. |
| Business invariant bị chặn | `409`, `412`, `422`... | Không commit effect bị cấm theo policy; error mapping đúng. |
| Không có HTTP response do timeout | Network failure. | Client **không biết** transaction đã commit hay chưa. |

### 20.1. 202 không tự khẳng định nghiệp vụ thành công

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-1042
Content-Type: application/json

{
  "operationId": "OP-1042",
  "status": "pending",
  "links": {"self":"/v1/operations/OP-1042"}
}
```

Client có thể hỏi `GET /v1/operations/OP-1042` hoặc nhận webhook theo contract. Sau đó operation có thể thành `succeeded`, `rejected`, `failed` hoặc `compensation_pending`. **Không gửi lại một business command mới chỉ vì job chưa xong**, nếu API đã chấp nhận operation cũ.

### 20.2. Không che điều kiện thất bại bằng response 200

Một pattern như `HTTP 200 {"success":false,"error":"insufficient_stock"}` khiến HTTP intermediaries và retry logic khó phân biệt kết quả. Nếu nghiệp vụ đã từ chối request theo điều kiện, dùng status phù hợp và body lỗi có cấu trúc. Có ngoại lệ khi API mô hình hóa một **operation resource** có trạng thái `rejected` và GET nó trả `200`; khi đó `200` nghĩa GET operation thành công, **không phải business operation đã thành công**.

## 21. Thiết kế hợp đồng hoàn tiền mẫu: request, effect và errors

Giả sử Refund API cho phép tạo refund cho một captured payment:

```http
POST /v1/payments/PAY-9/refunds HTTP/1.1
Host: payments.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: refund-order-1042-partial-1

{
  "amountMinor": 200000,
  "currency": "VND",
  "reason": "returned_items"
}
```

**Hợp đồng minh họa** của operation:

1. `PAY-9` là payment thuộc merchant/tenant đã xác thực và caller có quyền hoàn tiền.
2. `amountMinor` là integer dương, cùng currency hợp lệ, không được tự đổi precision.
3. Payment ở trạng thái có thể hoàn, đã capture theo domain.
4. `refunded + reservedRefunds + requestedAmount <= capturedAmount` tại commit reservation.
5. Cùng `Idempotency-Key` trong scope và cùng request fingerprint không tạo refund lần hai.
6. Nếu tạo refund record thành công, trả refund/operation ID, trạng thái có ý nghĩa và nơi tra cứu.
7. Nếu downstream xử lý sau, refund có thể ở `pending`; **không gọi là hoàn tiền thành công** trước settlement.

### 21.1. Response khi operation được tạo

```http
HTTP/1.1 201 Created
Location: /v1/refunds/RF-19
Content-Type: application/json

{
  "id": "RF-19",
  "paymentId": "PAY-9",
  "amountMinor": 200000,
  "currency": "VND",
  "status": "pending"
}
```

`201` ở đây cam kết **refund resource đã được tạo**, **không** đồng nghĩa tiền đã hoàn thành công. Nếu API chọn xử lý dưới dạng job không tạo ngay refund resource, `202` có thể phù hợp hơn. Sự khác biệt phải rõ trong contract.

### 21.2. Response khi invariant bị từ chối

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://payments.example.org/problems/refund-limit-exceeded",
  "title": "Không thể hoàn quá số tiền còn cho phép",
  "status": 409,
  "code": "REFUND_LIMIT_EXCEEDED"
}
```

Không gửi một side effect “thử hoàn tiền với nhà cung cấp” **trước khi** giữ ngân sách hoàn tiền atomically. Nếu downstream có thể từ chối sau khi reservation thành công, cần release hoặc điều chỉnh hold đúng transition, không để balance bị kẹt mãi.

## 22. OpenAPI 3.1: mô tả invariant bằng điều kiện và response

OpenAPI mô tả request/response schemas, nhưng không tự thực thi một invariant liên quan đến dữ liệu runtime. Ví dụ rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Refunds API
  version: 1.0.0
servers:
  - url: https://payments.example.org/v1
paths:
  /payments/{paymentId}/refunds:
    post:
      summary: Tạo yêu cầu hoàn tiền
      description: >
        Chỉ chấp nhận khi caller được phép thao tác trên payment,
        amountMinor là số nguyên dương cùng currency và tổng số tiền
        đã hoàn + đang được giữ + yêu cầu mới không vượt capturedAmount.
        Điều kiện được kiểm tra atomically tại commit của reservation.
        Idempotency-Key đại diện cho một logical operation trong
        phạm vi merchant và endpoint theo chính sách TTL được công bố.
      parameters:
        - name: paymentId
          in: path
          required: true
          schema:
            type: string
        - name: Idempotency-Key
          in: header
          required: true
          description: >
            Dùng lại cùng key và cùng request để retry; tái sử dụng key
            cho request khác bị từ chối theo hợp đồng.
          schema:
            type: string
            minLength: 1
            maxLength: 255
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [amountMinor, currency, reason]
              properties:
                amountMinor:
                  type: integer
                  minimum: 1
                currency:
                  type: string
                  enum: [VND]
                reason:
                  type: string
                  enum: [returned_items, duplicate_charge, other]
      responses:
        "201":
          description: Refund resource đã được tạo; có thể đang pending
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Refund"
        "404":
          description: Payment không tồn tại hoặc không được tiết lộ
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "409":
          description: Business invariant, state hoặc idempotency conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "422":
          description: Dữ liệu input không hợp lệ về ngữ nghĩa
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    Refund:
      type: object
      required: [id, paymentId, amountMinor, currency, status]
      properties:
        id:
          type: string
        paymentId:
          type: string
        amountMinor:
          type: integer
        currency:
          type: string
        status:
          type: string
          enum: [pending, succeeded, failed]
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Extension ổn định do API định nghĩa.
```

Đây là **tài liệu API minh họa**, không phải sản phẩm có thể triển khai chỉ bằng việc paste YAML. `description` diễn giải invariant, còn transaction, uniqueness, auth và idempotency phải được thực thi trong runtime. Với currency khác VND hoặc scale khác, schema và business rules phải thay theo sản phẩm, không dùng `enum: [VND]` như một quy tắc chung.

### 22.1. Schema làm được gì, không làm được gì?

- `type: integer` và `minimum: 1` giúp kiểm tra từng field.
- `required` làm rõ missing field trong JSON object.
- `enum` giới hạn giá trị được hỗ trợ.
- `responses` giúp client nhận diện các lỗi dự kiến.
- **Không thể chỉ nhờ JSON Schema** xác minh `refunded+reserved+amount <= captured`, không thể chặn race và không thể kiểm tra user có quyền hoàn tiền đối với resource này.

## 23. Thiết kế handler: ghi đúng một lần ở ranh giới transaction

Pseudo-code TypeScript sau minh họa **ý tưởng** triển khai, không phải code production:

```typescript
type RefundCommand = {
  paymentId: string;
  amountMinor: number;
  currency: string;
  reason: string;
  idempotencyKey: string;
};

async function createRefund(cmd: RefundCommand, auth: AuthContext) {
  validateRequestShape(cmd); // type/range/currency
  requirePermission(auth, "refunds:create");

  const fingerprint = canonicalFingerprint({
    operation: "create-refund",
    paymentId: cmd.paymentId,
    amountMinor: cmd.amountMinor,
    currency: cmd.currency,
    reason: cmd.reason
  }); // Thuật toán phải do contract định nghĩa.

  return database.transaction(async (tx) => {
    // Lock hoặc compare-and-swap theo scope thật sự của payment.
    const payment = await tx.lockPayment({
      id: cmd.paymentId,
      merchantId: auth.merchantId
    });
    if (!payment) throw notFound();
    authorizeRefundPayment(auth, payment);

    const prior = await tx.findOperationByKey({
      merchantId: auth.merchantId,
      operationType: "create-refund",
      key: cmd.idempotencyKey,
      forUpdate: true
    });
    if (prior) {
      if (prior.fingerprint !== fingerprint) {
        throw conflict("IDEMPOTENCY_KEY_REUSED");
      }
      return prior.storedResult; // Hoặc state/response replay theo contract.
    }

    if (payment.status !== "captured") {
      throw conflict("PAYMENT_STATE_CONFLICT");
    }
    const available = payment.capturedMinor
      - payment.refundedSucceededMinor
      - payment.refundHeldMinor;
    if (available < cmd.amountMinor) {
      throw conflict("REFUND_LIMIT_EXCEEDED");
    }

    const refund = await tx.insertRefund({
      paymentId: payment.id,
      merchantId: auth.merchantId,
      amountMinor: cmd.amountMinor,
      currency: cmd.currency,
      status: "pending"
    });

    await tx.increaseRefundHeld(payment.id, cmd.amountMinor);
    await tx.insertIdempotencyOperation({
      merchantId: auth.merchantId,
      operationType: "create-refund",
      key: cmd.idempotencyKey,
      fingerprint,
      storedResult: refund
    });
    await tx.insertOutbox("RefundRequested", refund.id);
    return refund;
  });
}
```

**Cảnh báo về ví dụ:** Thứ tự `findOperationByKey` và `insertIdempotencyOperation` **chưa đủ bảo vệ concurrent inserts** nếu hai requests cùng key chạy song song. Storage phải có **UNIQUE(merchantId, operationType, key)**, transaction isolation/locking phù hợp và cơ chế bắt unique conflict rồi đọc lại operation. Tương tự, `lockPayment` phải thực sự serialization hóa update các counters của payment trong database; không chỉ là tên hàm. Nếu không, pseudo-code vẫn có race.

### 23.1. Điểm cần bổ sung trong production

1. **Authentication và merchant scope:** dùng credential đáng tin, không lấy merchant ID từ request body.
2. **Amount precision:** xác minh currency/unit và dùng kiểu chính xác phù hợp hệ thống.
3. **Unique constraints:** trên idempotency key, refund IDs, provider reference và business keys.
4. **Atomic writes:** mọi cập nhật balance/hold, refund record, operation record và outbox phải có transaction semantics rõ.
5. **Isolation:** transaction không được cho phép hai requests cùng tiêu hết balance qua snapshot cũ.
6. **Error mapping:** trừ lỗi dự đoán được khỏi lỗi hạ tầng, che dữ liệu payment ngoài quyền.
7. **Downstream processing:** idempotent provider call, settlement/reconciliation và release hold khi thất bại.
8. **Crash recovery:** worker có thể nhận lại outbox event, operation có thể đang pending lâu hơn bình thường.
9. **Tracing/Audit:** log operation ID và state transition không chứa raw token/PII.
10. **Response replay:** nếu response trước bị mất, nhận lại operation trước đó thay vì tạo refund mới.

## 24. Kiểm thử bất biến: không chỉ thử một request thành công

Bất biến nói về **mọi transition hợp lệ** và tình huống tranh chấp. Test cần nhiều hơn schema validation hoặc snapshot JSON.

### 24.1. Danh mục kiểm thử

| Loại | Ví dụ | Điều muốn xác minh |
| --- | --- | --- |
| Input boundary | `quantity=0`, `amountMinor=-1`, null, kiểu sai | Request sai bị từ chối trước business write. |
| Precondition | ETag cũ | `412`, không update dù payload hợp lệ. |
| State machine | Hủy `delivered` | `409` và không tạo cancellation side effects. |
| Unique key | Hai create cùng `(tenant, externalId)` | Tối đa một resource trong scope. |
| Concurrent stock | N requests giữ hàng khi tổng yêu cầu lớn hơn available | Tổng reservation committed không vượt ngưỡng. |
| Concurrent refund | Hai refunds tổng vượt captured | Không thể cùng commit full amounts. |
| Retry same key | Cùng POST/key/payload lặp nhiều lần | Tối đa một logical operation/business effect. |
| Key reuse khác payload | Cùng key nhưng amount khác | Lỗi conflict, không trả kết quả của operation cũ như request mới. |
| Crash after commit | Mất response sau khi transaction commit | Replay/lookup tìm được operation, không tạo bản sao. |
| Crash before commit | Handler crash giữa transaction | Không để lại half-written business state. |
| Outbox duplicate | Event được publish hai lần | Consumer business effect không lặp ngoài contract. |
| Event reorder | Version 12 trước version 11 | Không ghi đè state mới bằng state cũ. |
| Expiry race | Confirm và expire reservation đồng thời | Không vừa confirm vừa release cùng reservation. |
| Tenant crossover | User tenant A thao tác order tenant B | Không commit hoặc lộ state ngoài quyền. |
| Downstream outage | Refund provider trả timeout | Pending/reconcile hợp lệ, không đánh dấu thành công giả. |
| Data migration | Thêm unique constraint trên dữ liệu cũ | Có kế hoạch giải quyết collisions trước khi bật constraint. |

### 24.2. Property-based testing

Thay vì chỉ kiểm vài case cụ thể, sinh chuỗi operations có điều kiện:

```text
State ban đầu:
  onHand = 20
  reserved = 0
  safetyStock = 2

Random operations:
  reserve(q)
  release(reservationId)
  expire(reservationId)
  adjustOnHand(delta)

Sau mỗi transition đã commit:
  reserved >= 0
  onHand - reserved - safetyStock >= 0
  mỗi reservation active được tính đúng một lần
```

**Lưu ý:** generator phải mô hình hóa các trạng thái cho phép, quyền, timeouts và consistency semantics. Nếu hệ thống thiết kế cho oversell, property phải theo chính sách oversell; không áp một invariant sai với domain.

### 24.3. Concurrent/stress testing

Chạy nhiều workers đồng thời cùng chạm resource nóng. Test cần:

- Các requests bắt đầu gần cùng lúc, không chỉ chạy tuần tự.
- Trễ ngẫu nhiên giữa các bước đọc/ghi để tăng khả năng lộ race.
- Trường hợp lock contention, deadlock, serialization errors và transaction retries.
- Kiểm tra **database state thực** sau test, không chỉ HTTP statuses.
- Kiểm tra outbox, events và downstream effects để phát hiện double-send.
- Test chạy trên database/isolation thật hoặc tương đương, vì SQLite/in-memory mocks có thể không phản ánh semantics production.

### 24.4. Fault injection

Mô phỏng crash sau từng mốc: sau insert operation, sau giữ balance, trước commit, sau commit nhưng trước gửi response, trước/sau publish outbox, trước/sau nhận ACK downstream. **Mỗi mốc phải có đường phục hồi được thiết kế**, và bất biến phải vẫn đúng tại điểm commit được cam kết.

## 25. Quan sát và kiểm chứng bất biến sau khi vận hành

Không đủ chỉ bảo đảm ở code; môi trường phân tán có bug, migration, manual repair và sự cố vận hành. Nên có **đo lường/reconciliation** cho những bất biến có giá trị cao.

| Dấu hiệu | Cần theo dõi | Cảnh báo |
| --- | --- | --- |
| Stock invariant | `onHand - reserved - safetyStock` theo phạm vi được phép | Giá trị âm ngoài policy. |
| Refund bound | `captured - refundedSucceeded - held` | Giá trị âm hoặc hold bị kẹt quá lâu. |
| Unique key | Violations theo scope/code | Tăng bất thường sau client rollout hoặc race. |
| Invalid transitions | `INVALID_ORDER_TRANSITION` theo endpoint | Client gửi command sai state, có thể do event lag. |
| Stale version | `412`, `428` theo client versions | Lost-update protection bị bỏ qua hoặc client quá cũ. |
| Idempotency | Replay count, key collisions, fingerprint conflicts | Retry storm hoặc misuse key. |
| Async workflows | Age of pending/compensation states | Workflow kẹt, downstream không phục hồi. |
| Outbox/inbox | Undelivered events, duplicate deliveries | Mất tiến độ hoặc consumer không dedup. |
| Security | Cross-tenant attempts, auth denials | BOLA probes, lỗi scope. |
| SLO/capacity | p95/p99 latency, lock wait, DB aborts | Tranh chấp tài nguyên nóng. |

### 25.1. Không biến invariant checker thành nguồn tải mới

Một truy vấn đối soát toàn kho/phần lớn sổ cái chạy mỗi giây có thể làm database quá tải. Có thể:

- Kiểm tra tức thời tại transaction cho invariants mạnh.
- Duy trì assertions/counters được giám sát theo commit.
- Chạy reconciliation batch theo lịch và shard.
- Dùng anomaly detection trên sample hoặc read model phù hợp.
- Có quy trình dừng tác động nguy hiểm và sửa dữ liệu khi phát hiện sai.

**Monitoring không thay enforcement.** Nếu kiểm tra `reserved <= onHand` vào cuối ngày, hàng đã có thể bán quá số lượng trong ngày hôm đó.

### 25.2. Không lộ thông tin bảo mật trong errors/metrics

Chỉ công bố các lỗi cần cho consumer; metric labels không nên chứa raw order IDs, email, access token hoặc payment details. Audit cần giữ operation ID, actor, state transition, source và timestamps theo quyền/retention phù hợp.

## 26. Thay đổi invariant là thay đổi hợp đồng API

Một invariant có thể được siết hoặc nới theo nhu cầu sản phẩm:

| Thay đổi | Rủi ro tương thích |
| --- | --- |
| Mã đơn từ unique toàn hệ thống sang unique theo tenant | Khác cách lookup/khóa cũ, migration và cache keys. |
| Thêm ngưỡng safety stock | Request reserve từng thành công giờ có thể bị `409`. |
| Cho phép hủy ở trạng thái `shipped` | Workflow bù/điều phối vận chuyển mới cần bảo đảm. |
| Cấm hủy sau `confirmed` | Client cũ phải đổi thao tác hoặc UI. |
| Bắt buộc `If-Match` cho PATCH | Client thiếu precondition có thể nhận `428`. |
| Thêm `Idempotency-Key` bắt buộc | SDK và retry logic phải nâng cấp. |
| Giảm TTL của idempotency record | Request retry sau nhiều giờ có nguy cơ tạo operation mới. |
| Thay cách tính refundable balance | Refund pending/holds và reconciliation khác trước. |
| Chuyển command đồng bộ sang `202` async | Client cần theo dõi operation ID và trạng thái cuối. |

### 26.1. Tài liệu hóa phiên bản bất biến

Không cần đưa tên tất cả database constraints ra API public, nhưng cần công bố **những điều kiện consumer có thể gặp**, status/error codes, retry semantics và postconditions. Khi siết constraint:

1. Đánh giá dữ liệu hiện tại có vi phạm không.
2. Xác định consumer nào đang dựa vào behavior cũ.
3. Tạo migration/repair trước khi bật enforcement mới.
4. Thử concurrency trên cả đường cũ/mới trong thời gian rollout.
5. Công bố thay đổi lỗi/trạng thái/điều kiện cho đối tác.
6. Đo drift và rollback plan **không được phá dữ liệu**.

### 26.2. Không bỏ invariant để giữ “backward compatibility”

Nếu API cũ có lỗ hổng hoàn tiền vượt hạn mức, không thể duy trì việc hoàn quá tiền vì client cũ từng thực hiện được. Phải sửa enforcement, hỗ trợ đối tác chuyển sang workflow hợp lệ và thông báo rõ thay đổi, không gọi bug là contract được bảo đảm.

## 27. Case study: hai yêu cầu hoàn tiền hợp lệ riêng lẻ nhưng sai khi chạy cùng nhau

### 27.1. Bối cảnh

Một payment đã capture 500.000 VND, trong đó 200.000 VND đã refund; 300.000 VND còn có thể hoàn. Hai hệ thống độc lập gửi:

- Request A: hoàn 200.000 VND cho mặt hàng trả lại.
- Request B: hoàn 200.000 VND cho vận đơn giao sai.

Mỗi request có idempotency key khác nhau vì chúng là **hai logical operations khác nhau**. Backend kiểm:

```text
refundable = captured - refundedSucceeded
if requested <= refundable:
    send refund to payment provider
    insert refund row
```

Cả A và B đọc `refundable=300000` trước khi bên nào commit, rồi đều gọi payment provider. Tổng refund cuối cùng 600.000 VND, vượt 500.000 VND đã capture.

### 27.2. Điều không cứu được hệ thống

- **Schema validation:** `amountMinor=200000` là số dương hợp lệ.
- **Authentication:** cả hai caller đều có token hợp lệ.
- **Idempotency-Key:** hai keys khác nhau nên cả hai requests là operations riêng.
- **Check-then-act:** cả hai đọc số dư đúng tại thời điểm đọc nhưng không có bảo đảm tại commit.
- **HTTP response 201:** chỉ nói API tạo resource; không chứng minh invariant tiền tệ được bảo vệ.

### 27.3. Thiết kế lại

1. Phát biểu invariant: `refundedSucceeded + reservedOrProcessing <= captured` theo payment/currency.
2. Xác định payment ledger hoặc balance record là **nguồn có thẩm quyền**.
3. Atomically reserve `amountMinor` trước khi gọi payment provider; nếu không đủ thì trả `409 REFUND_LIMIT_EXCEEDED`.
4. Lưu refund resource, idempotency record và outbox event trong một transaction phù hợp.
5. Publisher/worker gọi downstream với **provider idempotency key** và ghi nhận kết quả; timeout được đánh dấu pending/reconciling, không tự gửi một operation mới.
6. Khi refund thất bại chắc chắn, release amount hold theo transition kiểm soát version; khi thành công, chuyển hold sang refundedSucceeded mà tổng không tăng vượt captured.
7. Không cho expired/stale workers release hold của một operation đã được success hoặc xử lý lại khác state.
8. Theo dõi `refundable` âm, refund pending quá lâu, duplicate events và reconciliation status.

### 27.4. Đánh giá lại dưới hai requests đồng thời

```text
captured: 500000
refundedSucceeded: 200000
held: 0
available: 300000

A reserve 200000 (commit):
  held = 200000
  available = 100000

B reserve 200000 (điều kiện tại commit):
  100000 < 200000 → bị từ chối

Invariant luôn đúng tại điểm commit:
  refundedSucceeded + held <= captured
```

Giả định này đúng khi storage thực thi transition **nguyên tử/serializable đối với những updates liên quan**. Nếu A và B chạy ở hai hệ dữ liệu độc lập không phối hợp, cần thiết kế một authority chung cho ngân sách hoàn tiền hoặc giao thức phân bổ hạn mức phù hợp.

**Kết luận case study:** bất biến nghiệp vụ cần được **enforce đúng boundary và thử dưới lịch chạy concurrent**, không chỉ kiểm tra rằng từng request riêng lẻ hợp lệ.

## 28. Bài tập vận dụng

**Bài 1 — Validation và invariant.** `quantity=3` là integer dương, kho có available=2. Điều nào là validation rule, điều nào là invariant/precondition? Vì sao chỉ dùng JSON Schema không đủ?

**Bài 2 — Scope.** Hai đối tác cùng gửi `externalOrderId="000123"`. Khi nào là duplicate? Nếu API dùng global unique thay vì `(partnerId, externalOrderId)`, những gì có thể sai?

**Bài 3 — Race.** Hai requests cùng đọc available=5 rồi reserve 3. Vì sao `SELECT` rồi `UPDATE` thường không bảo đảm invariant? Đề xuất atomic operation.

**Bài 4 — Bảo vệ mọi đường ghi.** Reservation endpoint đã có guard, nhưng admin API có thể giảm `onHand` tùy ý. Invariant vẫn an toàn không? Cần thay đổi gì?

**Bài 5 — Status.** Đơn đã `delivered`, caller hợp lệ yêu cầu `cancel`. Nên xử lý gì và status nào thường phù hợp? Nếu caller không được phép xem order thì sao?

**Bài 6 — ETag.** Client gửi PATCH với `If-Match: "order-v7"`, server hiện có `"order-v8"`. `412` khác `409` như thế nào? Có nên tự đổi header thành v8 rồi retry không?

**Bài 7 — Idempotency.** Client POST refund với key K và mất response. Retry với cùng key/payload có nên tạo refund mới? Nếu retry cùng key nhưng amount khác thì sao?

**Bài 8 — Duplicate logical operations.** Hai refund requests có key K1 và K2, mỗi yêu cầu 200.000 VND, nhưng chỉ còn 300.000 VND. Vì sao idempotency theo key không ngăn vượt amount?

**Bài 9 — Money.** Vì sao `0.1 + 0.2` trong binary float có thể làm lỗi business check? Nên biểu diễn tiền như thế nào?

**Bài 10 — Outbox.** DB commit trạng thái shipped nhưng publish event timeout; worker retry phát hai lần. Invariant nào consumer cần bảo đảm?

**Bài 11 — Saga.** Payment authorized nhưng confirm order thất bại. Có thể tuyên bố transaction ba dịch vụ đã atomic không? Nên mô hình hóa kết quả và compensation ra sao?

**Bài 12 — Thời gian.** Reservation hết hạn theo server lúc 10:00, client gửi `clientOccurredAt=09:59` vào 10:02. Có được chấp nhận dựa hoàn toàn vào thời gian client không?

**Bài 13 — 202.** API trả `202 Accepted` và operation ID nhưng công việc chưa hoàn tất. Consumer có thể coi business invariant cuối đã đạt và ghi “đơn xác nhận thành công” chưa?

**Bài 14 — Isolation.** SQL update theo `orderId` mà quên `tenantId`, token có scope write. Vì sao vẫn có thể vi phạm invariant bảo mật?

**Bài 15 — Kiểm thử.** Bạn viết unit test một request reserve thành công và một request thất bại. Vì sao chưa đủ? Nêu ít nhất ba cách test thêm.

**Bài 16 — Thay đổi policy.** API trước đây cho hủy khi `shipped`; giờ cấm. Điều gì cần cập nhật trong contract, tests và consumer migration?

<details>
<summary>Gợi ý đáp án</summary>

1. `quantity` đúng kiểu/độ lớn là input validation. Bất biến `available >= 0` cùng precondition đủ hàng cần state và atomic write; schema không bảo đảm concurrent updates.
2. Duplicate phụ thuộc scope được công bố. Nếu mỗi partner có namespace riêng, global unique từ chối sai hoặc lộ thông tin về partner khác; cần trusted partner ID và unique constraint đúng.
3. Hai request đọc cùng state cũ rồi đều ghi. Dùng conditional UPDATE nguyên tử, lock/transaction hoặc cơ chế đồng thuận phù hợp; transaction tạo reservation và update balance phải cùng commit.
4. Không. Mọi command tác động `onHand`/`reserved` phải giữ cùng invariant, không chỉ reservation endpoint. Cần shared authority/constraint và tests cho admin adjustments.
5. `409 INVALID_ORDER_TRANSITION` theo policy vì resource tồn tại nhưng state cấm command; nếu caller không có quyền, trả `403`/`404` phù hợp để tránh lộ state.
6. `412` là HTTP precondition không thỏa; `409` thường là business state conflict. Client phải re-fetch và xem xét dữ liệu mới, không tự ép version để ghi đè.
7. Không tạo refund mới nếu cùng key/scope/fingerprint còn hiệu lực; trả kết quả/operation state theo contract. Cùng key khác amount phải bị từ chối để tránh nhầm hai operations.
8. K1 và K2 là hai logical operations nên đều hợp lệ theo từng key. Cần invariant amount được kiểm atomically, không chỉ idempotency.
9. Binary floating-point không biểu diễn chính xác nhiều số thập phân; dùng integer minor units hoặc decimal type chính xác với currency/scale/rounding được công bố.
10. At-least-once delivery có thể gây duplicate. Consumer cần dedup/inbox với transaction để một event ID không tạo thêm business effect ngoài hợp đồng; cũng xét version/order.
11. Không, nếu không có coordination transaction. Dùng trạng thái pending/compensation/reconciling, release/void authorization theo policy, thông báo operation status và bảo vệ invariants tại từng authority.
12. Không khi rule dựa trên thời gian server chấp nhận. Client time không đáng tin do offline/skew; server/DB cần kiểm thời gian có thẩm quyền tại transition.
13. Chưa. `202` chỉ nói job được chấp nhận, chưa chắc thành công. Cần poll operation/webhook và chỉ đánh dấu hoàn tất khi result đạt postcondition.
14. Scope chung không thay object/tenant-level authorization. Query thiếu tenant constraint có thể cập nhật order thuộc tổ chức khác, gây thay đổi trái phép dù mọi business checks còn đúng.
15. Cần concurrent stress, property-based sequences, fault injection sau commit/trước response, duplicate events và kiểm tra DB/outbox state thật; unit tests tuần tự không bắt race.
16. Cập nhật state machine, error codes, docs/OpenAPI, negative tests và client handling; thông báo deprecation/migration cho workflow hợp lệ, không giữ transition bị cấm nếu rủi ro nghiệp vụ.

</details>

## 29. Checklist thiết kế bất biến có thể kiểm chứng tại API

1. **Định nghĩa:** mỗi invariant có ID, mệnh đề rõ, scope, đơn vị và nguồn trạng thái có thẩm quyền?
2. **Thời điểm:** invariant phải đúng tại commit, ở trạng thái cuối, hay sau reconciliation deadline?
3. **Mọi đường ghi:** có liệt kê các commands, jobs, migrations và admin tools có thể thay dữ liệu liên quan?
4. **Validation:** input format/type/range, missing/null và semantic constraints có được kiểm theo contract?
5. **Authorization:** operation, tenant, object, field/relationship và phạm vi tác động được kiểm bằng identity đáng tin?
6. **Precondition:** có dùng state guard, version, `If-Match` hoặc `If-None-Match` khi cần?
7. **Atomicity:** check và write có xảy ra như một transition nguyên tử, không có race check-then-act?
8. **Uniqueness:** business keys và operation IDs được enforce tại storage, đúng scope, có xử lý concurrent inserts?
9. **Idempotency:** same key/same intent, fingerprint, TTL, in-progress, replay và key reuse conflict đã được định nghĩa?
10. **Side effects:** outbox, downstream idempotency, event dedup, refund/email/shipment ngoài DB có được kiểm soát?
11. **Tiền/tồn kho:** units, precision, bounds và conservation được mô hình hóa đúng, kể cả pending/held?
12. **State machine:** permitted transitions, terminal states, expiry và stale events có được bảo vệ tại commit?
13. **Distributed consistency:** trạng thái trung gian, compensation, retry, reconciliation và deadline được công bố, không hứa atomicity không có?
14. **HTTP contract:** `201/202/204` thể hiện đúng giai đoạn; `409/412/422/428` và error code giúp client phục hồi?
15. **Lỗi mạng:** client có operation ID/idempotency key để đối soát khi timeout và response mất?
16. **Security/privacy:** lỗi conflict, resource state và metadata không tiết lộ dữ liệu tenant khác?
17. **Testing:** property tests, concurrency, fault injection, replay, cross-tenant và DB state assertions có đủ?
18. **Observability:** invariant violations, pending operations, deadlocks, duplicate deliveries và reconciliation drift được theo dõi?
19. **Compatibility:** thay invariant, scope, TTL, status/error codes hoặc transition có kế hoạch rollout/migration?
20. **Review:** bất biến có thể được giải thích và kiểm chứng độc lập bởi nhóm API, domain và vận hành?

## 30. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): tính idempotent của methods, `409`, `412`, preconditions, `ETag` và `If-Match`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` cho conditional update policy.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH và tác động của concurrency đến partial updates.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): semantics cập nhật với object members và `null`.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): operations `test`, `replace`, `remove` và thứ tự cập nhật.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): phản hồi lỗi có cấu trúc và các extension cho machine-readable codes.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả request, parameters, response statuses, schemas và các điều kiện bổ sung trong contract.
- [OWASP API Security Top 10 (2023) — API1 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): bảo vệ authorization trên từng resource.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): hệ phân tán, transaction, consistency, event ordering và dữ liệu có thẩm quyền (tài liệu đọc mở rộng).

**Điểm ghi nhớ:** **Một bất biến nghiệp vụ phải được phát biểu thành mệnh đề kiểm chứng được và được bảo vệ tại đúng ranh giới commit**, không chỉ được kiểm một lần trong controller. **Idempotency** ngăn business effect bị lặp theo operation identity; **concurrency control** ngăn hai operations hợp lệ riêng lẻ phá invariant khi chạy cùng lúc; **consistency design** làm rõ trạng thái trung gian và cách phục hồi xuyên dịch vụ. Một hợp đồng API đáng tin cậy nêu **preconditions, postconditions, status/error codes và hành vi khi retry/timeout**, rồi kiểm chứng chúng bằng transaction constraints, tests đồng thời và đối soát vận hành.
