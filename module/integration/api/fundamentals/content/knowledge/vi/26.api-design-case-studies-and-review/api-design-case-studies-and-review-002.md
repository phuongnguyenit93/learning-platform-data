# Thiết kế thao tác tạo đơn có chống trùng và xung đột trạng thái

Một khách hàng nhấn **“Đặt hàng”**, nhưng ứng dụng không nhận được phản hồi vì kết nối di động gián đoạn. Ứng dụng tự thử lại. Cùng lúc, khách hàng nhấn nút một lần nữa trên thiết bị khác; kho chỉ còn một sản phẩm; giá trong giỏ hàng vừa được thay đổi. Một API tạo đơn thiếu hợp đồng rõ ràng có thể tạo **hai đơn**, trừ kho hai lần, áp sai giá hoặc trả một mã lỗi khiến client tưởng rằng thanh toán chưa diễn ra.

Tình huống này kết nối nhiều kiến thức API: HTTP và request-response, schema, status code, nhận diện ý định, tính lũy đẳng, cập nhật đồng thời, phân quyền, giao tiếp nhiều hệ thống, độ tin cậy và quan sát vận hành. Thiết kế tốt không chỉ cần một header `Idempotency-Key`. Nó phải định nghĩa **đơn hàng được tạo khi nào, ai có quyền tạo, giỏ hàng nào được phép chốt, giá/tồn kho được xác nhận tại thời điểm nào, request nào là retry, request nào là cạnh tranh, và lỗi nào cho phép thử lại**.

Bài thuộc chương **Tình huống tổng hợp và rà soát hợp đồng API** trong module **INTEGRATION_API_FUNDAMENTALS**. Theo mục tiêu xây nền tảng thiết kế API như một hợp đồng giao tiếp giữa các hệ thống, chúng ta sẽ thiết kế hoàn chỉnh thao tác tạo đơn, kiểm tra các giả định quan trọng và lập danh sách câu hỏi review trước khi triển khai.

## 1. Bối cảnh và các giả định nghiệp vụ

Giả sử một nền tảng thương mại điện tử có:

- **Order Service**: sở hữu vòng đời đơn hàng.
- **Cart Service**: sở hữu giỏ hàng, revision và khả năng checkout.
- **Inventory Service**: cung cấp thao tác giữ tồn kho.
- **Pricing/Promotion Service**: xác nhận giá và quyền dùng mã giảm giá.
- **Payment Service**: xử lý thanh toán sau khi đơn được chấp nhận.
- **Client**: web/mobile/SDK của đối tác, có thể mất kết nối hoặc gửi request đồng thời.

Một khách hàng thuộc tenant `shop_01` đang checkout giỏ `cart_718` ở revision 12, gồm một sản phẩm `SKU-RED`. Một yêu cầu tạo đơn cần giữ đúng một đơn vị hàng, sử dụng giá đã được hệ thống xác nhận và tạo một đơn có định danh công khai ổn định.

**Giả định thiết kế trong bài:**

1. Caller đã được xác thực bằng Bearer token; tenant/role phải lấy từ context đáng tin.
2. Mỗi giỏ hàng chỉ có thể được checkout thành công một lần, trừ khi nghiệp vụ thiết kế rõ khác.
3. Một request tạo đơn đại diện cho **một ý định mua**; retry của cùng ý định không tạo thêm đơn.
4. Đơn chỉ được coi là **đã tạo và giữ hàng** khi transaction/đặt reservation tương ứng đã được xác nhận.
5. Nếu giữ kho diễn ra qua một dịch vụ độc lập, API có thể trả `202 Accepted` khi một tiến trình bền vững đã được tiếp nhận, thay vì hứa `201` quá sớm.
6. Giá tổng do server chốt, không lấy số tiền do client tự khai làm nguồn sự thật.
7. Client có thể tiếp tục dùng API sau nhiều giờ hoặc vài ngày; tài liệu phải nêu thời hạn lưu thông tin chống trùng.
8. Lỗi bảo mật và quyền không được che giấu bằng cache kết quả idempotency của người gọi khác.

Các quy tắc dưới đây là **lựa chọn hợp đồng minh họa**. HTTP không bắt buộc mọi API tạo đơn đều hỗ trợ cùng header hoặc trả cùng status cho mọi tình huống. Điều quan trọng là một API cụ thể phải nhất quán với hợp đồng đã công bố.

## 2. Phát biểu các bất biến trước khi chọn endpoint

Một bất biến (*invariant*) là điều phải đúng bất kể request đến theo thứ tự nào, máy chủ nào xử lý hay mạng có gặp sự cố hay không.

| ID | Bất biến | Hậu quả nếu vi phạm |
|---|---|---|
| `INV-01` | Một cặp `tenant + clientOrderRef` đại diện tối đa một đơn trong phạm vi đã cam kết | Khách có hai đơn cùng ý định |
| `INV-02` | Cùng idempotency key, cùng phạm vi và cùng fingerprint không khởi tạo thêm tác dụng phụ | Retry làm tạo hai đơn/giữ kho hai lần |
| `INV-03` | Cùng key nhưng payload nghiệp vụ khác không được lặng lẽ coi là cùng yêu cầu | Client nhận kết quả của ý định khác |
| `INV-04` | Một cart không thể đồng thời được checkout thành công theo hai ý định khác nhau | Hai đơn cùng sử dụng một giỏ |
| `INV-05` | Tổng reservation được xác nhận không vượt tồn hợp lệ | Bán vượt kho |
| `INV-06` | Total/discount/currency được chốt theo quy tắc nguồn đáng tin | Thu sai tiền hoặc sai khuyến mãi |
| `INV-07` | Không trả trạng thái `awaiting_payment` nếu reservation chưa được xác nhận theo policy | Client nhận lời hứa tồn kho sai |
| `INV-08` | Không tạo charge lần hai vì mất response hoặc webhook được giao lại | Thu tiền trùng |
| `INV-09` | Không lộ đơn/giỏ/metadata của tenant khác qua lỗi, tra cứu hoặc replay | Vi phạm phân quyền |
| `INV-10` | Trạng thái đơn chỉ chuyển theo state machine và concurrency guard | Hủy, trả tiền, giao hàng sai thứ tự |

**Hai lớp bảo vệ khác nhau:**

- **Idempotency** ngăn **một ý định bị thực hiện lặp do retry**.
- **Concurrency control và business uniqueness** phân xử **các ý định khác nhau cùng tranh một nguồn lực/trạng thái**.

Không thể chỉ thêm idempotency key rồi kết luận cả hai lớp đều được bảo vệ.

## 3. Thiết kế operation tạo đơn

Chọn một endpoint:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: "checkout-6ba541d0-92ce-4d0b"
Content-Type: application/json
Accept: application/json

{
  "clientOrderRef": "web-2026-000718",
  "cartId": "cart_718",
  "expectedCartRevision": 12,
  "shippingAddressId": "addr_918",
  "couponCode": "WELCOME"
}
```

### 3.1. Vai trò của các trường

| Thành phần | Ý nghĩa | Quy tắc |
|---|---|---|
| `POST /v1/orders` | Yêu cầu khởi tạo một đơn | Có side effect, không tự idempotent theo HTTP |
| `Authorization` | Identity/tenant/role | Server xác minh tại mỗi request |
| `Idempotency-Key` | Nhận diện retry của cùng một ý định | Ổn định qua retry, có scope và TTL rõ |
| `clientOrderRef` | Tham chiếu nghiệp vụ do client đặt cho một đơn | Unique theo tenant trong phạm vi cam kết |
| `cartId` | Giỏ hàng cần chốt | Phải thuộc tenant/caller được phép |
| `expectedCartRevision` | Revision mà khách đã duyệt | Nếu cart đã thay đổi, không tự dùng bản mới |
| `shippingAddressId` | Địa chỉ được phép sử dụng | ID phải được kiểm tra theo caller |
| `couponCode` | Yêu cầu áp mã giảm giá | Không bảo đảm mã hợp lệ lúc chốt |
| `Accept` | Representation mong muốn | Ví dụ chỉ hỗ trợ JSON |
| `Content-Type` | Format body client gửi | JSON theo contract |

Điểm quan trọng: request **không** nhận `totalMinor`, `status: paid`, `internalTenantId` hoặc `inventoryReserved: true` do client tự cung cấp. Đây là các giá trị server phải kiểm soát.

### 3.2. Vì sao vừa có idempotency key vừa có clientOrderRef?

Chúng giải quyết hai vấn đề gần nhau nhưng không giống nhau:

- **Idempotency-Key**: hỗ trợ client retry một request trong cửa sổ lưu kết quả đã công bố.
- **clientOrderRef**: ràng buộc nghiệp vụ có thể tồn tại lâu hơn TTL idempotency; giúp đối soát và phát hiện hai request khác key cố tạo cùng một đơn.

Một client có thể vô tình gửi cùng `clientOrderRef` với **hai idempotency keys khác nhau**. Nếu API chỉ kiểm tra key, hệ thống vẫn có thể tạo trùng. Ngược lại, nếu chỉ kiểm tra `clientOrderRef`, server có thể khó trả lại **đúng response gốc** khi request cũ đang xử lý.

Contract phải định nghĩa phạm vi unique. Trong ví dụ này:

```text
Business uniqueness: (tenantId, clientOrderRef)
Idempotency scope:    (tenantId, clientApplicationId, operation, key)
```

`clientApplicationId` lấy từ credential/registration có thẩm quyền, không từ header tự khai để bỏ qua phân quyền.

## 4. Hợp đồng phản hồi thành công

Khi giỏ, giá và tồn kho đã được xác nhận và đơn được ghi bền vững, endpoint trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_810
Content-Type: application/json
Cache-Control: no-store
ETag: "order-810-rev-1"

{
  "orderId": "ord_810",
  "clientOrderRef": "web-2026-000718",
  "status": "awaiting_payment",
  "cartId": "cart_718",
  "total": {
    "amountMinor": 490000,
    "currency": "VND"
  },
  "inventoryReservationId": "rsv_810",
  "reservationExpiresAt": "2026-11-27T12:15:00Z",
  "createdAt": "2026-11-27T12:00:00Z"
}
```

Ý nghĩa cần nói rõ:

- **`201 Created`**: order tồn tại bền vững theo hợp đồng; không phải chỉ gửi message vào queue.
- **`Location`**: client có thể tra cứu đơn bằng public ID; không chứa URL nội bộ.
- **`status: awaiting_payment`**: đơn đã được giữ hàng theo policy nhưng **chưa thanh toán**.
- **`total`**: số tiền do server tính và chốt ở revision/quote được áp dụng.
- **`reservationExpiresAt`**: thời điểm giữ hàng hết hiệu lực theo policy; cần mô tả xử lý callback payment đến muộn.
- **`ETag`**: validator cho biểu diễn đơn nếu endpoint hỗ trợ conditional read/update.
- **`Cache-Control: no-store`**: lựa chọn thận trọng cho dữ liệu checkout có tính riêng tư.
- **`inventoryReservationId`**: reference công khai nếu nghiệp vụ cho client dùng; không bắt buộc phải lộ internal inventory key.

Một đơn ở trạng thái `awaiting_payment` không đồng nghĩa đã bị charge. Không được nhầm kết quả giữ hàng với kết quả thanh toán.

### 4.1. Nếu chưa thể xác nhận tồn kho ngay

Khi reservation chạy qua workflow bất đồng bộ, API có thể trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_810
Retry-After: 2
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_810",
  "status": "processing",
  "statusUrl": "/v1/operations/op_810"
}
```

**`202` chỉ có nghĩa request đã được tiếp nhận theo workflow đã định nghĩa, không bảo đảm đơn được tạo.** Ở ví dụ này, server chỉ trả 202 sau khi operation/job được **lưu bền vững**, có thể tra cứu và tiếp tục xử lý khi worker restart.

Client theo dõi:

```http
GET /v1/operations/op_810 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

Khi hoàn tất:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_810",
  "status": "succeeded",
  "statusUrl": "/v1/operations/op_810",
  "orderId": "ord_810",
  "orderUrl": "/v1/orders/ord_810"
}
```

Hoặc terminal failure:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_810",
  "status": "failed",
  "statusUrl": "/v1/operations/op_810",
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Không thể giữ đủ hàng cho đơn này."
  }
}
```

Status `200` ở **GET operation** nghĩa là đọc tài nguyên trạng thái thành công; `status: failed` bên trong nghĩa là workflow đã thất bại. Có thể chọn mô hình lỗi khác, nhưng phải công bố và giữ nhất quán.

## 5. Mô hình trạng thái: giỏ, operation, đơn và thanh toán

Một hệ thống thường có **nhiều state machines**, không thể thay tất cả bằng một enum `status`.

### 5.1. Trạng thái giỏ hàng

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CHECKOUT_LOCKED: Bắt đầu xử lý có kiểm soát
    CHECKOUT_LOCKED --> CHECKED_OUT: Tạo đơn thành công
    CHECKOUT_LOCKED --> OPEN: Giải phóng sau lỗi dứt điểm
    OPEN --> EXPIRED: Hết hạn giỏ
    CHECKOUT_LOCKED --> EXPIRED: Workflow giải quyết theo policy
```

`CHECKOUT_LOCKED` chỉ là ví dụ tên trạng thái. Hệ thống có thể dùng optimistic compare-and-set, reservation/lease hoặc transaction khác. Điều cần bảo đảm là không có hai ý định khác nhau cùng chuyển một cart sang `CHECKED_OUT` thành công.

### 5.2. Trạng thái tác vụ tạo đơn

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PROCESSING: Ghi operation bền vững
    PROCESSING --> SUCCEEDED: Đơn được xác nhận
    PROCESSING --> FAILED: Vi phạm rule/không giữ hàng
    PROCESSING --> RECONCILING: Kết quả downstream chưa rõ
    RECONCILING --> SUCCEEDED: Đối soát xác nhận thành công
    RECONCILING --> FAILED: Đối soát xác nhận thất bại
```

**`RECONCILING` không phải một phỏng đoán “đã thất bại”.** Khi gọi upstream timeout, có thể upstream đã commit side effect. Client cần operation ID để chờ trạng thái có căn cứ.

### 5.3. Trạng thái đơn hàng

```mermaid
stateDiagram-v2
    [*] --> AWAITING_PAYMENT: Inventory reservation confirmed
    AWAITING_PAYMENT --> PAID: Payment confirmed by authoritative source
    AWAITING_PAYMENT --> CANCELLED: Reservation expires or cancellation succeeds
    PAID --> FULFILLING: Fulfillment accepted
    FULFILLING --> SHIPPED: Carrier handoff confirmed
    PAID --> REFUND_PENDING: Cancellation/refund workflow
    REFUND_PENDING --> CANCELLED: Refund and compensation confirmed
```

Sơ đồ là mô hình rút gọn. Trong hệ thống thật có thể cần pending verification, partial fulfillment và phân nhánh refund; **không cho phép** server tự chuyển `AWAITING_PAYMENT → SHIPPED` chỉ vì client gửi field `status`.

### 5.4. Bảng chuyển trạng thái cần kiểm thử

| Từ → đến | Guard | Side effect có thể xảy ra | Khi guard không thỏa |
|---|---|---|---|
| `OPEN → CHECKED_OUT` | Cart revision được duyệt, unique checkout | Gắn cart với order ID | `409 CART_STATE_CONFLICT` |
| `AWAITING_PAYMENT → PAID` | Kết quả payment có thẩm quyền, đúng amount/currency | Ghi trạng thái thanh toán | Không suy đoán từ client |
| `AWAITING_PAYMENT → CANCELLED` | Chưa bị capture hoặc đã thực hiện compensation theo policy | Giải phóng reservation | Conflict/async workflow |
| `PAID → FULFILLING` | Đủ quyền, hàng được giữ, kiểm tra fulfillment | Tạo lệnh giao hàng có ID bền vững | `409 ORDER_NOT_READY` |
| `PAID → REFUND_PENDING` | Hủy được phép sau thanh toán | Tạo refund operation | Không coi refund done khi mới accepted |

Không chỉ test mã HTTP; phải test **trạng thái sau cùng và số side effects**.

## 6. Bốn tình huống dễ nhầm nhất

### Tình huống A — Client retry cùng ý định và cùng key

Request thứ nhất đã tạo `ord_810`; response bị mất. Client gửi lại:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: "checkout-6ba541d0-92ce-4d0b"
Content-Type: application/json

{
  "clientOrderRef": "web-2026-000718",
  "cartId": "cart_718",
  "expectedCartRevision": 12,
  "shippingAddressId": "addr_918",
  "couponCode": "WELCOME"
}
```

Server tìm record cùng scope và key, xác nhận fingerprint khớp, sau đó **phát lại kết quả đã lưu** theo hợp đồng. Ví dụ:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_810
Content-Type: application/json
Cache-Control: no-store
Idempotency-Replayed: true

{
  "orderId": "ord_810",
  "clientOrderRef": "web-2026-000718",
  "status": "awaiting_payment",
  "cartId": "cart_718",
  "total": {
    "amountMinor": 490000,
    "currency": "VND"
  },
  "inventoryReservationId": "rsv_810",
  "reservationExpiresAt": "2026-11-27T12:15:00Z",
  "createdAt": "2026-11-27T12:00:00Z"
}
```

`Idempotency-Replayed` ở đây là **header extension của API minh họa**, không phải header HTTP bắt buộc. API có thể không gửi nó, hoặc dùng metadata khác. Cần nói rõ chính sách **replay status/body/Location và những header ổn định**; không nhất thiết phát lại nguyên byte tất cả header động như `Date`.

**Bảo đảm:** Retry không tạo order/reservation/charge lần hai. Quyền của caller vẫn được xác minh trước khi truy cập bản kết quả đã lưu.

### Tình huống B — Hai request cùng key đến đúng lúc

```mermaid
sequenceDiagram
    participant C1 as Client attempt 1
    participant C2 as Client attempt 2
    participant API as API instance(s)
    participant ID as Idempotency store
    participant DB as Order transaction
    C1->>API: POST same key / same body
    C2->>API: POST same key / same body
    API->>ID: Atomic claim
    ID-->>API: Một chủ sở hữu, một duplicate
    API->>DB: Chỉ chủ sở hữu thực thi nghiệp vụ
    API-->>C2: 409 in-progress hoặc 202 operation
    DB-->>API: Commit order + outcome
    API-->>C1: 201 Created
    Note over C2,API: Client retry/lookup -> cùng order
```

Khi chưa có kết quả dứt điểm, API chọn:

```http
HTTP/1.1 409 Conflict
Retry-After: 2
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-in-progress",
  "title": "Yêu cầu cùng khóa đang được xử lý",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS"
}
```

Hoặc nếu có operation resource bền vững, server có thể trả `202` với cùng `operationId`. **Chọn và công bố một hành vi rõ**; đừng có instance trả 201 giả, instance khác lại thực hiện thêm side effect.

`Retry-After` trên 409 là một lựa chọn API; HTTP không yêu cầu mọi 409 có header đó.

### Tình huống C — Cùng key nhưng payload khác

Lần đầu:

```json
{"clientOrderRef":"web-2026-000718","cartId":"cart_718","expectedCartRevision":12,"shippingAddressId":"addr_918"}
```

Lần hai cùng key nhưng đổi địa chỉ:

```json
{"clientOrderRef":"web-2026-000718","cartId":"cart_718","expectedCartRevision":12,"shippingAddressId":"addr_919"}
```

Đây **không** phải retry nguyên ý định. API từ chối theo contract, ví dụ:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-key-mismatch",
  "title": "Khóa chống trùng đã được dùng cho nội dung khác",
  "status": 422,
  "code": "IDEMPOTENCY_KEY_MISMATCH"
}
```

Một số API chọn `409` cho mismatch; đó là lựa chọn hợp đồng. Ví dụ này chọn `422` để phân biệt rõ với `409` “đang xử lý”/“trạng thái nguồn lực xung đột”. Không được cho phép thay payload rồi phát lại đơn hàng cũ như thể không có gì thay đổi.

### Tình huống D — Hai ý định khác nhau tranh một giỏ hoặc hàng tồn cuối

Hai request có **hai idempotency keys khác nhau**, hai `clientOrderRef` khác nhau, nhưng:

- Cùng giỏ `cart_718`; hoặc
- Hai giỏ khác nhau nhưng đều muốn mua một sản phẩm mà kho chỉ còn 1.

Đây không phải lỗi duplicate retry. Cần xử lý **xung đột trạng thái thật** bằng transaction, unique constraint, optimistic concurrency, hoặc inventory reservation nguyên tử.

Kết quả đúng theo policy: một bên được chấp nhận; bên còn lại nhận lỗi business conflict hoặc operation terminal FAILED. **Không cho hai bên cùng thành công chỉ vì mỗi bên có một key hợp lệ.**

## 7. Vòng đời idempotency key: scope, fingerprint, TTL

Một idempotency contract hữu ích phải đủ rõ để SDK triển khai mà không đoán.

| Thuộc tính | Lựa chọn minh họa | Điều cần lưu ý |
|---|---|---|
| Header | `Idempotency-Key` | Chuỗi opaque, cú pháp/độ dài theo contract |
| Độ dài | 16–128 ký tự | Validate tại boundary, tránh header abuse |
| Nguồn khóa | Client sinh ngẫu nhiên đủ khó trùng | Không dùng timestamp đơn thuần |
| Scope | `tenantId + clientAppId + operation` | Chống collision/cross-tenant |
| Fingerprint | Canonical business request | Bao gồm field ảnh hưởng tác dụng |
| Khi xử lý | 409 in-progress hoặc 202 cùng operation | Không tạo side effect mới |
| Khi hoàn tất | Replay kết quả đã chốt | Giữ orderId và outcome |
| Key khác nội dung | 422 mismatch theo ví dụ | Không dùng kết quả cũ cho ý định mới |
| Retention | Ví dụ **72 giờ kể từ lần claim đầu** | Phải công bố; không là TTL chung của business uniqueness |
| Sau TTL | Không còn cam kết replay theo key | Business reference vẫn bảo vệ trùng lâu hơn |
| Kho lưu | Durable, dùng chung các instance | Không chỉ memory của một pod |
| Quyền | Kiểm tra mỗi lần truy cập | Không cross-principal/tenant replay |

**72 giờ chỉ là giá trị minh họa**, không phải TTL chuẩn cho mọi API. Thời hạn cần dựa trên retry window, offline clients, nghiệp vụ, chi phí storage và chính sách dữ liệu.

### 7.1. Fingerprint phải nhận diện ý định, không phụ thuộc thứ tự key JSON

Hai JSON này có thể mang cùng ý định:

```json
{"cartId":"cart_718","expectedCartRevision":12}
```

```json
{"expectedCartRevision":12,"cartId":"cart_718"}
```

Nếu fingerprint hash raw bytes, server có thể coi chúng khác vì thứ tự thuộc tính. Có thể canonicalize các field nghiệp vụ đã validate với quy ước rõ.

Ví dụ thành phần fingerprint:

```text
API operation: createOrder
tenantId: shop_01
clientApplicationId: mobile_checkout
clientOrderRef: web-2026-000718
cartId: cart_718
expectedCartRevision: 12
shippingAddressId: addr_918
couponCode: WELCOME
```

Khi tạo fingerprint cần:

- Chỉ dùng body đã qua kiểm tra kiểu và chuẩn hóa được cho phép.
- Có policy cho field optional, missing/null và default.
- Cân nhắc thứ tự phần tử **nếu thứ tự có ý nghĩa nghiệp vụ**.
- Không normalize khác biệt có ý nghĩa như địa chỉ hoặc đơn vị tiền.
- Không đưa token/secret vào log hay response; hash không thay authorization.
- Pin version của canonicalization hoặc bảo đảm kết quả cũ vẫn so sánh được qua deploy.
- Không giả định hash là collision-free tuyệt đối; chọn thuật toán và bảo vệ phù hợp.

### 7.2. Fingerprint không cần phụ thuộc giá/tồn kho hiện tại

Giá và tồn kho là **điều kiện được server đánh giá trong lần xử lý đầu**. Khi client retry cùng request, giá/tồn kho hiện tại có thể đã đổi. Nếu fingerprint chứa giá hiện hành từ database thay vì ý định đã gửi, server có thể từ chối retry cũ dù payload không thay đổi.

Trình tự đúng là:

1. Xác thực, xác định scope/key.
2. So fingerprint của ý định gửi với record đã lưu.
3. Nếu đã có kết quả, trả kết quả cũ theo contract mà **không thực thi lại thao tác**.
4. Chỉ request mới được đánh giá lại các điều kiện trạng thái/giá/tồn kho.

Nếu đơn đã được tạo và sau đó hết reservation, việc replay body nguyên bản không đồng nghĩa đơn vẫn ở trạng thái cũ **ngay lúc client nhận replay**. Client dùng `GET /v1/orders/{orderId}` để đọc trạng thái hiện tại.

## 8. Business uniqueness: vì sao cần thêm ràng buộc bền vững?

Một idempotency key có TTL, client có thể mất key, đổi thiết bị hoặc gửi lệnh sau khi record TTL hết. Nếu cùng `clientOrderRef` vẫn được phép tạo đơn mới, hai đơn có thể tồn tại.

Một ràng buộc dữ liệu thích hợp:

```sql
CREATE UNIQUE INDEX uq_orders_tenant_client_ref
ON orders (tenant_id, client_order_ref);
```

Ý nghĩa: hai đơn khác nhau không thể có cùng `(tenant_id, client_order_ref)` trong phạm vi dữ liệu mà unique constraint bao phủ.

**Cần cân nhắc xóa/archiving**: nếu hard-delete đơn làm mất unique reference, về sau có thể tái sử dụng tham chiếu và tạo trùng. Nếu nghiệp vụ cần bảo đảm trong thời hạn dài, phải giữ tombstone hoặc bảng khóa business reference tương ứng.

### 8.1. Khi hai key khác nhau nhưng business reference trùng

Ví dụ request A dùng key `K-A` và reference `R-01`; request B dùng key `K-B` nhưng cũng gửi `R-01`.

Lựa chọn hợp đồng trong bài: request thứ hai trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-reference-conflict",
  "title": "Tham chiếu đơn hàng đã được sử dụng",
  "status": 409,
  "code": "ORDER_REFERENCE_CONFLICT"
}
```

Không tự trả lại đơn của tham chiếu trùng nếu không xác minh ownership và ý nghĩa cùng ý định. Có thể cung cấp endpoint lookup theo reference dành cho caller có quyền để đối soát, nhưng không được làm kênh dò đoán đơn hàng của tenant khác.

### 8.2. Khác reference nhưng cùng cart

Ngay cả khi `clientOrderRef` khác nhau, cart vẫn chỉ được checkout một lần theo `INV-04`. Cần unique cart-to-order relation hoặc atomic compare-and-set của cart. Đây là ràng buộc **khác** với unique business reference.

## 9. Xung đột trạng thái khi giỏ đã thay đổi

Client đã xem cart revision 12. Trong khi họ chọn địa chỉ giao hàng, một thiết bị khác thay đổi số lượng, khiến revision thành 13. Request checkout vẫn gửi `expectedCartRevision: 12`.

Nếu server tự checkout revision mới, khách có thể bị tính tiền cho giỏ mà họ **chưa xác nhận**. Theo contract minh họa, server phải từ chối:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/cart-state-conflict",
  "title": "Giỏ hàng đã thay đổi trước khi tạo đơn",
  "status": 409,
  "code": "CART_STATE_CONFLICT",
  "detail": "Hãy tải lại giỏ hàng và xác nhận nội dung trước khi thử lại."
}
```

### 9.1. Atomic check-and-update

Một mẫu SQL đơn giản trong cùng database:

```sql
UPDATE carts
SET state = 'CHECKED_OUT',
    revision = revision + 1,
    checked_out_order_id = :order_id
WHERE id = :cart_id
  AND tenant_id = :tenant_id
  AND state = 'OPEN'
  AND revision = :expected_revision;
```

Kiểm tra **số hàng được update**:

- **1 row**: request giành được quyền chuyển state ở revision đã duyệt.
- **0 rows**: cart không còn ở trạng thái/revision phù hợp, hoặc không tồn tại trong scope. Cần xử lý visibility/authorization và trả error theo policy.

Điều kiện/update phải nằm trong transaction phù hợp, không chỉ làm `SELECT revision` rồi `UPDATE` không điều kiện. Nếu `UPDATE` đã giữ cart nhưng transaction tạo order thất bại, transaction local cần rollback cùng nhau.

### 9.2. Phân biệt 409 và 412

Trong ví dụ POST /v1/orders, `expectedCartRevision` là **precondition nghiệp vụ trong body**; khi sai, API chọn **409 Conflict**.

Nếu client thực hiện một operation trực tiếp **trên target resource có HTTP validator**, ví dụ:

```http
PATCH /v1/carts/cart_718 HTTP/1.1
If-Match: "cart-718-rev-12"
Content-Type: application/merge-patch+json

{"shippingAddressId":"addr_918"}
```

và `If-Match` không khớp **selected representation của target**, status **412 Precondition Failed** phù hợp. Không dùng 412 một cách máy móc cho mọi request có trường `version` trong JSON.

### 9.3. Phiên bản giỏ cần tăng khi nội dung đã duyệt đổi

Nếu revision chỉ tăng khi thêm item nhưng không tăng khi đổi giá áp dụng/địa chỉ/khuyến mãi thuộc nội dung checkout, guard có thể bỏ sót thay đổi có ý nghĩa. Nên xác định **checkout approval snapshot** gồm những yếu tố nào, revision/quote version phản ánh ra sao, và ai chịu trách nhiệm duy trì.

## 10. Tranh tồn kho: check-then-act không đủ

Giả sử tồn của `SKU-RED` là 1. Hai request đến cùng lúc:

```text
T0: Stock available = 1
T1: Request A đọc available = 1 → hợp lệ
T2: Request B đọc available = 1 → hợp lệ
T3: A tạo reservation quantity = 1
T4: B tạo reservation quantity = 1
T5: Stock reserved = 2 từ 1 đơn vị
```

Đây là race kiểu **check-then-act**. Cần một điểm phân xử nguyên tử.

### 10.1. Nếu tồn kho và đơn cùng transactional store

Một kỹ thuật ở database quan hệ:

```sql
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
```

Nếu update ảnh hưởng **1 row**, giữ thành công theo điều kiện atomic. Nếu **0 rows**, không đủ số lượng hoặc target không tồn tại/không thuộc scope; phải phân loại lỗi phù hợp.

Khi nhiều SKU, phải thực hiện toàn bộ các reservation updates **trong cùng transaction** hoặc dùng cơ chế rollback/compensation bảo đảm all-or-nothing theo contract. Cần thứ tự lock nhất quán để giảm deadlock, xử lý retry transaction có giới hạn và kiểm tra các kho/sub-inventory đúng nguồn sự thật.

### 10.2. Nếu Inventory Service là hệ thống khác

Order Service không thể tự giả định transaction DB local bao phủ REST call tới Inventory. Có thể dùng:

1. Order operation được ghi bền vững.
2. Phát lệnh giữ kho với **reservation request ID ổn định**.
3. Inventory Service bảo đảm idempotent reservation cho ID đó.
4. Nhận kết quả xác nhận hoặc trạng thái chưa rõ.
5. Chỉ chuyển sang `awaiting_payment` khi reservation thật sự được xác nhận.
6. Nếu giữ kho thất bại, operation thành FAILED và giải phóng cart lock theo policy.
7. Nếu timeout, tra cứu/đối soát bằng reservation ID, **không tạo reservation mới vô điều kiện**.

Một hệ thống có thể chọn orchestration/saga với compensation, nhưng tài liệu phải nói rõ điểm nào được commit và khả năng hồi phục sau lỗi.

## 11. Giá, coupon và địa chỉ cũng là trạng thái có thể xung đột

Giả sử cart revision đúng nhưng bảng giá vừa đổi. Client đã nhìn thấy quote `quote_18` với tổng 490.000 VND, còn Pricing Service hiện tính 520.000 VND.

Không nên âm thầm tạo đơn theo giá mới nếu người dùng chưa xác nhận. Các lựa chọn:

- Request chứa `quoteId` hoặc `expectedPriceRevision` có thời hạn.
- Server xác minh quote còn hiệu lực và currency/tổng tương ứng.
- Nếu quote stale, trả `409 PRICE_QUOTE_STALE` cùng hướng dẫn lấy quote mới.
- Client hiển thị giá mới, người dùng xác nhận một **ý định mới** và dùng key mới nếu payload thay đổi.

### 11.1. Địa chỉ phải được kiểm tra theo quyền hiện tại

`shippingAddressId: addr_918` đúng kiểu string nhưng chưa chứng minh địa chỉ thuộc khách hàng. Server cần object-level authorization và policy khu vực giao hàng.

Nếu caller bị thu hồi quyền trong lúc request xử lý, hệ thống cần xác định điểm chốt quyền và invariant bảo mật phù hợp. **Không** nhận tenant ID hoặc privilege từ body làm nguồn sự thật.

### 11.2. Coupon có quota hoặc hết hạn

Coupon được kiểm tra khi client mở checkout không bảo đảm vẫn áp được lúc commit. Nếu chỉ còn một lượt, hai request tranh quota cần atomic claim tương tự tồn kho. Tài liệu phải nêu:

- Khoảng hiệu lực và timezone.
- SKU/category áp dụng.
- Có cộng dồn khuyến mãi không.
- Điểm chốt và cách giữ lượt.
- Lỗi khi quote/coupon thay đổi.
- Khi compensation, quota được hoàn vào thời điểm nào.

Idempotency ngăn một ý định tiêu quota hai lần; **concurrency control** ngăn hai ý định khác nhau vượt tổng quota.

## 12. Thiết kế bảng dữ liệu tối thiểu hỗ trợ các bất biến

Ví dụ PostgreSQL rút gọn:

```sql
CREATE TABLE order_intents (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    client_app_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    idem_key TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    state TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    result_order_id TEXT,
    response_status INTEGER,
    response_snapshot JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, client_app_id, operation, idem_key),
    UNIQUE (operation_id)
);

CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    client_order_ref TEXT NOT NULL,
    cart_id TEXT NOT NULL,
    state TEXT NOT NULL,
    total_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    UNIQUE (tenant_id, client_order_ref),
    UNIQUE (tenant_id, cart_id)
);
```

Đây là **mô hình minh họa**, không phải DDL production đầy đủ: thiếu FK, check constraints, indexes, partition/retention, access control và quy định trạng thái. Nó giúp nhìn thấy ba lớp uniqueness:

1. **Idempotency key** theo scope.
2. **Client order reference** theo tenant.
3. **Cart được checkout** tối đa một đơn.

Nếu mỗi cart có thể tạo nhiều order theo nghiệp vụ khác, ràng buộc thứ ba phải thay đổi tương ứng; không nên sao chép unique index mà không kiểm tra domain rule.

### 12.1. Atomic claim bằng unique constraint

Một cách cho **chỉ một chủ sở hữu** xử lý cùng key:

```sql
INSERT INTO order_intents (
    tenant_id, client_app_id, operation,
    idem_key, request_fingerprint, state, operation_id
)
VALUES (
    :tenant_id, :client_app_id, 'create_order',
    :idem_key, :fingerprint, 'PROCESSING', :operation_id
)
ON CONFLICT (tenant_id, client_app_id, operation, idem_key)
DO NOTHING
RETURNING id, operation_id;
```

- Nếu `RETURNING` có row, request vừa giành claim theo unique constraint.
- Nếu không có row, có record cùng scope/key; handler đọc record và so fingerprint/state theo transaction/isolation phù hợp.
- Trong race với insert **chưa commit**, việc chờ và đọc record phải xét transaction isolation. Không giả định chỉ một truy vấn read thông thường lập tức thấy row của transaction khác.
- Multi-instance cùng dùng một database unique constraint thì không thể tự tạo hai record cùng scope/key chỉ vì hai máy xử lý đồng thời.

Không dùng mẫu:

```text
if not exists(key):
    insert key
    create order
```

nếu check và insert không có atomic guarantee; hai instance có thể cùng qua bước `not exists`.

## 13. Giao dịch local: commit kết quả với đơn hàng

Với dữ liệu giỏ, tồn kho và order nằm trong **cùng transactional database**, có thể xây quy trình:

1. Đã có claim `PROCESSING` bền vững.
2. Kiểm tra context quyền và fingerprint đúng với scope.
3. Bắt đầu transaction nghiệp vụ.
4. Kiểm tra cart version bằng guarded update.
5. Chốt snapshot giá và điều kiện nghiệp vụ.
6. Giữ tồn kho bằng atomic conditional update.
7. Insert order với unique reference/cart constraints.
8. Ghi dữ liệu kết quả idempotency thành `COMPLETED` **trong cùng transaction** với order.
9. Commit.
10. Trả `201` theo response snapshot đã commit.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant I as Idempotency DB
    participant B as Transactional DB
    C->>A: POST order + key
    A->>I: Atomic claim PROCESSING
    I-->>A: Claimed
    A->>B: BEGIN
    A->>B: Guard cart revision/state
    A->>B: Reserve inventory atomically
    A->>B: INSERT order
    A->>B: UPDATE idempotency COMPLETED + response snapshot
    A->>B: COMMIT
    A-->>C: 201 + Location + order
```

Nếu idempotency record và order **nằm ở hai database không chia sẻ transaction**, không thể thực hiện bước “atomic commit cả hai” như mô hình này; cần workflow bền vững, outbox và reconciliation.

### 13.1. Vì sao ghi response snapshot?

Nếu client retry sau 2 giờ, đơn có thể đã chuyển từ `awaiting_payment` sang `paid`. Contract replay `201` cũ cần biết **response được chốt ở thời điểm tạo**, không tự dựng một body mới từ trạng thái hiện tại rồi giả là kết quả gốc.

Có thể lưu:

- HTTP status được cam kết replay.
- Order/resource ID.
- Body snapshot hoặc dữ liệu đủ tái tạo **đúng hợp đồng**.
- Các header ổn định (ví dụ `Location`).
- Thời điểm/phiên bản contract khi tạo.

Nếu vì privacy không lưu body đầy đủ, cần một phương án tái tạo snapshot đáng tin hoặc công bố rõ replay semantics khác. **Không trộn kết quả retry với GET trạng thái hiện tại**.

### 13.2. Khi transaction thất bại

Nếu một bước trong transaction local lỗi và rollback, order/reservation/idempotency-completed phải không được commit một phần. Nhưng claim `PROCESSING` đã tồn tại trước transaction có thể cần được chuyển sang trạng thái retryable/final failure bằng thao tác riêng.

Không để record `PROCESSING` vô hạn. Cần timeout/lease, quy tắc phục hồi và công cụ reconciliation.

## 14. Crash recovery, lease và owner fencing

Một hệ thống có thể crash tại nhiều thời điểm:

| Điểm crash | Tình trạng có thể còn lại | Cách khôi phục |
|---|---|---|
| Trước khi claim commit | Chưa có record | Retry có thể claim mới |
| Sau claim, trước business transaction | PROCESSING không có order | Reclaim an toàn sau kiểm tra/lease |
| Trong transaction local | Transaction rollback theo DB semantics | Điều tra và thử lại dưới cùng ý định |
| Sau transaction commit, trước HTTP response | Order và COMPLETED đã lưu | Replay order/result cũ |
| Khi đang chờ Inventory Service | Reservation có thể đã tồn tại | Tra cứu bằng reservation ID ổn định |
| Sau khi worker lease hết nhưng worker cũ chưa chết | Hai worker có thể cố xử lý | Fencing token/DB guard, idempotent downstream |

Không được tự động “xóa key PROCESSING” sau 10 giây và chạy lại nếu worker cũ **vẫn có thể đang tạo side effect**. Nếu dùng lease, cần version/fencing và conditional writes để owner cũ không thể commit sau khi owner mới đã tiếp quản.

### 14.1. Unknown phải được giải quyết bằng chứng cứ

Nếu Inventory Service timeout, **không đủ căn cứ** kết luận reservation không xảy ra. Hướng xử lý:

1. Ghi `operationId` và `reservationRequestId` bền vững.
2. Chuyển trạng thái operation sang `RECONCILING` hoặc tiếp tục `PROCESSING` theo mô hình.
3. Gọi API tra cứu trạng thái reservation hoặc đọc durable event.
4. Nếu xác nhận đã giữ, tiếp tục commit order hoặc compensation.
5. Nếu xác nhận chưa giữ, thử lại với **cùng reservationRequestId** nếu upstream hỗ trợ idempotency.
6. Nếu vẫn không rõ, giữ trạng thái chưa xác định và cảnh báo; không tạo đơn thành công giả.

**Timeout không phải rollback**, kể cả khi client nhận `504 Gateway Timeout`.

## 15. Khi tách dịch vụ: outbox và saga

Một Order Service không thể dựa vào transaction local để commit đồng thời Orders DB, Inventory Service, Billing Service và message broker. Một kiến trúc bền vững có thể dùng **transactional outbox**:

```mermaid
flowchart LR
    API["POST /orders"] --> DB["Orders DB: operation + outbox"]
    DB --> PUB["Outbox publisher"]
    PUB --> INV["Inventory reserve (idempotent)"]
    INV --> EV["Inventory reservation result"]
    EV --> WF["Order workflow"]
    WF --> DB
    WF --> PAY["Payment workflow sau khi reserve"]
```

Các bước:

1. API xác thực, kiểm tra request, claim key và ghi **operation bền vững**.
2. Cùng transaction ghi một outbox command/event có ID ổn định.
3. Publisher phát lệnh giữ kho; broker có thể giao lại message.
4. Inventory xử lý idempotently theo `reservationRequestId`.
5. Workflow đối chiếu kết quả, cập nhật operation/order.
6. Client GET operation status hoặc nhận webhook có xác minh.
7. Các side effect có thể phải được bù trừ nếu một bước sau thất bại.

Điều cần kiểm tra:

- Không phát message “đã tạo đơn” trước khi business transaction commit.
- At-least-once delivery là chuyện thường; consumer phải chịu duplicate.
- Không giả định “exactly once” xuyên nhiều hệ thống chỉ vì queue hỗ trợ một chế độ delivery cụ thể.
- Command ID, order ref và idempotency reference phải giữ ổn định qua retry.
- Có đường xử lý DLQ, poison message, timeout và re-drive.
- Compensation có thể thất bại; trạng thái phải thể hiện pending reconciliation.
- Không tự chuyển operation thành success khi chỉ nhận **ack từ broker**, chưa có xác nhận reservation.

### 15.1. Vì sao 202 thường hợp lý trong mô hình này?

Khi API mới ghi operation/outbox, nó có thể cam kết **đã tiếp nhận công việc bền vững**, nhưng chưa thể cam kết đơn được tạo/giữ hàng. `202` phản ánh đúng ranh giới.

Một thiết kế khác có thể đợi Inventory xác nhận trong deadline ngắn rồi trả 201, nếu bảo đảm kết quả rõ và có chiến lược xử lý timeout. **Lựa chọn cần dựa trên guarantee**, không dựa vào mong muốn “mọi request đều trả nhanh”.

## 16. HTTP status và error contract tổng hợp

| Tình huống | Status minh họa | Error code / body | Client nên làm |
|---|---|---|---|
| Order được chốt cùng reservation | `201 Created` | `OrderResponse` | Dùng `Location`, chuyển tới thanh toán |
| Workflow tạo đơn đã tiếp nhận | `202 Accepted` | `OperationResponse` | Theo dõi operation; không coi đã tạo |
| Retry key cũ đã hoàn tất | Replay `201` | Cùng order ID/snapshot | Không tạo ý định mới |
| Retry key đang xử lý | `409 Conflict` hoặc `202` theo contract | `IDEMPOTENCY_IN_PROGRESS` / op | Chờ, retry cùng key hoặc poll |
| Cùng key, payload khác | `422 Unprocessable Content` | `IDEMPOTENCY_KEY_MISMATCH` | Dừng retry; sửa ý định với key mới |
| Khác key, trùng clientOrderRef | `409 Conflict` | `ORDER_REFERENCE_CONFLICT` | Tra cứu/đối soát |
| Cart revision/state khác | `409 Conflict` | `CART_STATE_CONFLICT` | Đọc lại cart, xác nhận lại |
| Stock không đủ | `409 Conflict` | `INSUFFICIENT_STOCK` | Giảm quantity hoặc chọn hàng khác |
| Quote hết hiệu lực | `409 Conflict` | `PRICE_QUOTE_STALE` | Lấy quote, xin xác nhận |
| Coupon không hợp lệ | `422` theo contract | `COUPON_NOT_APPLICABLE` | Sửa coupon, không retry mù quáng |
| JSON sai cú pháp/schema | `400 Bad Request` | `INVALID_REQUEST` | Sửa request |
| Thiếu/không hợp lệ credentials | `401 Unauthorized` | `AUTH_REQUIRED` | Lấy credential hợp lệ; challenge |
| Caller không có quyền | `403` hoặc `404` theo visibility | `ACCESS_DENIED` | Không retry như lỗi mạng |
| Throttle | `429 Too Many Requests` | `RATE_LIMITED` | Backoff theo contract |
| Dependency tạm không sẵn sàng | `503` khi chưa nhận bền vững | `SERVICE_UNAVAILABLE` | Retry có giới hạn cùng ý định |
| Client mất response sau commit | Không có HTTP response | Operation ID/key để tra cứu | Không tự sinh key mới |
| If-Match trên target khác không khớp | `412 Precondition Failed` | `PRECONDITION_FAILED` | GET lại state rồi sửa |

**Lưu ý:** `409`, `422` và `202` cho một số tình huống là lựa chọn API được minh họa, không phải mọi hệ thống bắt buộc giống nhau. Các quy tắc HTTP đặc thù như `401` với `WWW-Authenticate`, `412` khi precondition HTTP thất bại và `201/202` theo kết quả có ngữ nghĩa riêng cần được tuân thủ.

### 16.1. Problem Details dùng mã lỗi ổn định

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Không thể tạo đơn vì tồn kho đã thay đổi",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "ruleId": "INV-05",
  "correlationId": "req_b12"
}
```

`code`, `ruleId` và `correlationId` là **extension members do API định nghĩa**, không phải trường bắt buộc của RFC 9457. Client nên dựa vào mã/mẫu hình có hợp đồng rõ, không parse `title` tiếng Việt để đưa ra quyết định.

Không công bố tồn kho nội bộ của mọi kho, fraud flag, customer/tenant khác, SQL statement hoặc access token trong lỗi.

## 17. OpenAPI 3.1 rút gọn: phương thức, schema, status và headers

Một đoạn OpenAPI mô tả hợp đồng **minh họa**:

```yaml
openapi: 3.1.0
info:
  title: Order Checkout API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo đơn từ giỏ có chống trùng
      description: |
        Idempotency-Key là bắt buộc. Scope gồm tenant, client app
        và operation. Retry cùng key/cùng payload không tạo đơn mới.
        Có thể trả 201 khi order + reservation đã chốt,
        hoặc 202 khi operation bền vững đang được xử lý.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 16
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Đơn đã được tạo và giữ hàng
          headers:
            Location:
              description: URI của order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '202':
          description: Operation được nhận để xử lý bất đồng bộ
          headers:
            Location:
              description: URI tra cứu operation
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OperationResponse'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          description: Thiếu hoặc không hợp lệ credentials
          headers:
            WWW-Authenticate:
              schema:
                type: string
        '403':
          $ref: '#/components/responses/Problem'
        '404':
          $ref: '#/components/responses/Problem'
        '409':
          $ref: '#/components/responses/Problem'
        '422':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/Problem'
        '503':
          $ref: '#/components/responses/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required:
        - clientOrderRef
        - cartId
        - expectedCartRevision
        - shippingAddressId
      properties:
        clientOrderRef:
          type: string
          minLength: 1
          maxLength: 64
        cartId:
          type: string
          minLength: 1
        expectedCartRevision:
          type: integer
          minimum: 1
        shippingAddressId:
          type: string
          minLength: 1
        couponCode:
          type: string
          minLength: 1
    Money:
      type: object
      required: [amountMinor, currency]
      properties:
        amountMinor:
          type: integer
          format: int64
          minimum: 0
        currency:
          type: string
          enum: [VND]
    OrderResponse:
      type: object
      required:
        - orderId
        - clientOrderRef
        - status
        - cartId
        - total
        - inventoryReservationId
        - reservationExpiresAt
        - createdAt
      properties:
        orderId:
          type: string
        clientOrderRef:
          type: string
        status:
          type: string
          enum: [awaiting_payment, paid, fulfilling, shipped, cancelled]
        cartId:
          type: string
        total:
          $ref: '#/components/schemas/Money'
        inventoryReservationId:
          type: string
        reservationExpiresAt:
          type: string
          format: date-time
        createdAt:
          type: string
          format: date-time
    OperationResponse:
      type: object
      required: [operationId, status, statusUrl]
      properties:
        operationId:
          type: string
        status:
          type: string
          enum: [processing, reconciling, succeeded, failed]
        statusUrl:
          type: string
        orderId:
          type: string
        orderUrl:
          type: string
  responses:
    Problem:
      description: Lỗi API theo Problem Details
      content:
        application/problem+json:
          schema:
            type: object
            required: [type, title, status]
            properties:
              type:
                type: string
              title:
                type: string
              status:
                type: integer
              code:
                type: string
              correlationId:
                type: string
```

### 17.1. Những phần cần bổ sung khi làm production

Đoạn trên cố ý rút gọn. Một contract production cần:

- GET order/status operation và schemas cho các trạng thái terminal failure.
- Hợp đồng trường hợp `Idempotency-Key` thiếu hoặc sai cú pháp.
- Chi tiết fingerprint, key scope/TTL, replay và in-progress.
- Model riêng cho status error của operation.
- Authorization scopes/tenant/object-level visibility.
- Quota/size/timeouts, cache headers và retry guidance.
- Error codes đầy đủ và mã lỗi business rule.
- Chính sách tương thích khi enum trạng thái và field thay đổi.

**OpenAPI giúp máy đọc được cấu trúc nhưng không tự thực thi atomicity/uniqueness xuyên database hoặc external service.** Những bảo đảm nghiệp vụ phải được ghi thêm trong tài liệu, tests và implementation.

## 18. Hướng triển khai handler: định nghĩa thứ tự và giới hạn

Pseudocode cho endpoint:

```text
createOrder(request):
  1. Parse + enforce size limits + validate schema
  2. Authenticate caller and resolve trusted tenant/app identity
  3. Authorize checkout operation and access to cart/address
  4. Resolve idempotency scope + canonical request fingerprint
  5. Atomically claim key or inspect existing record

  if existing record:
      if fingerprint differs:
          reject IDEMPOTENCY_KEY_MISMATCH
      if result completed:
          authorize result visibility
          replay original outcome
      if operation already accepted:
          return existing operation reference
      otherwise:
          return documented in-progress response

  if claimed:
      persist operation/ownership
      guard cart state + expected revision
      check pricing/quote/address/coupon under defined policy
      reserve inventory atomically or through idempotent upstream call
      create order with durable business constraints
      record result snapshot and outcome atomically where possible
      return 201 or durable 202 according to actual guarantee

  on uncertain downstream outcome:
      mark RECONCILING and do not duplicate side effect

  on deterministic business rejection:
      record/report failure according to documented key policy
      release any held resources with safe compensation
```

**Thứ tự kiểm tra trong production cần được thiết kế kỹ.** Ví dụ trước khi **replay** một order cũ phải xác minh caller hiện còn quyền truy cập. Với private resources, thậm chí một response duplicate có thể làm lộ sự tồn tại của đơn nếu scope/key sai.

### 18.1. Điều kiện lỗi terminal có được cache theo key không?

Không phải mọi `4xx` hay `5xx` nên được lưu vĩnh viễn:

- Syntax error trước claim có thể được từ chối mà không tạo record.
- Mismatch cùng key phải được từ chối; không thay đổi fingerprint gốc.
- Business conflict sau claim có thể được ghi là `FAILED_FINAL` nếu contract định nghĩa **ý định đã được đánh giá và chốt thất bại**.
- Transient infrastructure failure có thể cần retryable state/reconciliation, không lưu 503 như một “kết quả cuối” mãi mãi.
- Timeout sau side effect phải được giải quyết bằng dữ liệu bền vững, không giả định là lỗi terminal.

Tài liệu nên chỉ rõ **những kết quả nào được replay** và khi nào client được tạo một ý định mới.

## 19. Client/SDK: retry mà không tạo trùng

Client cần sinh một idempotency key **cho một ý định checkout**, lưu đủ bền qua retry/khởi động lại theo nhu cầu ứng dụng.

Ví dụ TypeScript rút gọn:

```typescript
type CheckoutInput = {
  clientOrderRef: string;
  cartId: string;
  expectedCartRevision: number;
  shippingAddressId: string;
  couponCode?: string;
};

async function createOrder(
  baseUrl: string,
  token: string,
  input: CheckoutInput,
  idempotencyKey: string
) {
  const response = await fetch(baseUrl + "/v1/orders", {
    method: "POST",
    headers: {
      "Authorization": "Bearer " + token,
      "Content-Type": "application/json",
      "Accept": "application/json",
      "Idempotency-Key": idempotencyKey
    },
    body: JSON.stringify(input)
  });

  if (response.status === 201) {
    return { kind: "created", body: await response.json() };
  }

  if (response.status === 202) {
    return {
      kind: "accepted",
      body: await response.json(),
      statusUrl: response.headers.get("location")
    };
  }

  if (response.status === 409 || response.status === 422) {
    const problem = await response.json();
    return {
      kind: "conflict",
      code: problem.code,
      detail: problem.detail
    };
  }

  if (response.status === 429 || response.status === 503) {
    return {
      kind: "retryableByPolicy",
      retryAfter: response.headers.get("retry-after")
    };
  }

  throw new Error("Unhandled checkout response: " + response.status);
}
```

Đây là **mã minh họa**, chưa gồm parser an toàn cho Problem Details, timeout/AbortSignal, persist key, deadline, backoff, operation polling và xử lý `401/403`. Không dùng trực tiếp như SDK production.

### 19.1. Quy tắc retry phía client

1. Sinh key ở thời điểm người dùng xác nhận ý định, **không sinh lại cho mỗi network attempt**.
2. Lưu key cùng payload/checkout operation ID trong state bền vững khi cần offline/restart.
3. Khi timeout/mất response, ưu tiên status lookup nếu biết operation, hoặc retry **cùng key và payload**.
4. Dùng exponential backoff + jitter, retry budget và deadline.
5. Với 409 `IDEMPOTENCY_IN_PROGRESS`, chờ/poll; với 409 `CART_STATE_CONFLICT`, yêu cầu người dùng xem lại.
6. Với 422 `IDEMPOTENCY_KEY_MISMATCH`, dừng: đây là lỗi sử dụng key cho một ý định khác.
7. Với 202, không coi đơn đã được tạo; theo dõi trạng thái.
8. Với 429/503, xem `Retry-After` và chính sách retry, không tạo key mới.
9. Nếu đổi giỏ/địa chỉ/coupon sau khi lỗi, tạo **một ý định mới** với key mới, sau khi xử lý/đối soát ý định cũ.
10. Không tự khởi tạo thanh toán lần hai nếu kết quả trước chưa rõ.

### 19.2. Client mất key nhưng còn business reference

Một mobile app có thể bị gỡ hoặc mất local state trước khi hoàn tất retry. Nếu còn `clientOrderRef`, cần API lookup/operation resolution theo quyền để đối soát. Một hướng là:

```http
GET /v1/orders?clientOrderRef=web-2026-000718 HTTP/1.1
Authorization: Bearer <access-token>
```

Đây là **endpoint tùy chọn minh họa**, không tự suy có trong mọi API. Nếu cung cấp, phải giới hạn scope theo tenant/caller, phân trang/phạm vi truy vấn và tránh enumeration.

## 20. Bảo mật của idempotency và trạng thái

Các rủi ro cần tính đến:

| Rủi ro | Kiểm soát |
|---|---|
| Client A đoán key của B | Scope theo principal/tenant/app, authorize trước replay |
| Gửi key cực dài | Header length limit, validation và rate limit |
| Tấn công hàng triệu key khác nhau | Quota, TTL, storage budgets, abuse monitoring |
| Replay chứa response PII cũ | Quyền hiện hành và chính sách dữ liệu |
| Public orderId có thể đoán | Object-level authorization, không dựa vào độ khó đoán |
| Client gửi tenantId khác | Không lấy tenant identity từ request body |
| Thay `totalMinor` trong body | Chỉ server chốt tiền |
| Dùng error để dò tồn tại cart/order | Chọn 403/404/visibility policy nhất quán |
| Log raw key, token, card data | Redaction, giới hạn retention |
| Hết hạn key trong khi side effect chưa rõ | Giữ operation/business reference cho reconciliation |
| Chuyển key giữa endpoints | Scope theo operation |
| Forged webhook thanh toán | Xác minh chữ ký/auth, replay protection và authoritative state |

Không xuất nội dung idempotency storage hoặc request fingerprint như một API tra cứu không bảo vệ. Hash payload giúp so khớp nhưng không thay được kiểm tra quyền.

### 20.1. Quyền có thể thay đổi giữa request gốc và retry

Lần đầu caller có quyền và đơn đã được tạo. Sau đó quyền bị thu hồi trước retry. Nếu API phát lại body 201 có dữ liệu riêng tư chỉ dựa trên key, đó là lỗ hổng. Cần xác minh entitlement hiện tại đối với resource khi replay; tùy policy, có thể trả `403/404` thay vì body gốc.

Đồng thời, đừng vì kiểm tra quyền khác đi mà tạo **side effect mới**. Quyền replay response và việc đã tạo order là hai vấn đề riêng.

## 21. Khả năng quan sát và đối soát vận hành

Nếu chỉ theo dõi tỷ lệ 201 mà không theo dõi duplicate/conflict, một lỗi idempotency có thể không được phát hiện cho đến khi khách báo bị tạo hai đơn.

### 21.1. Metrics hữu ích

| Metric minh họa | Ý nghĩa |
|---|---|
| `order_create_requests_total` | Số HTTP attempts theo route/status |
| `order_create_operations_total` | Số ý định duy nhất đã claim |
| `idempotency_claims_total` | Số lượt giành claim |
| `idempotency_replays_total` | Số lượt replay |
| `idempotency_mismatches_total` | Cùng key, fingerprint khác |
| `idempotency_in_progress_total` | Duplicate đang xử lý |
| `order_business_conflicts_total` | Cart, stock, quote, reference conflicts |
| `inventory_reservation_attempts_total` | Attempts tới Inventory |
| `inventory_reservation_duplicates_total` | Downstream dedup |
| `order_operations_reconciling` | Số operation chưa rõ outcome |
| `order_create_duration_seconds` | Latency HTTP/transaction |
| `order_completion_duration_seconds` | Từ accepted tới terminal outcome |
| `order_create_orphan_reservations` | Reservation tồn nhưng không có order hợp lệ |
| `outbox_oldest_age_seconds` | Độ trễ phát command/event |

Những tên trên **chỉ minh họa**. Labels nên dùng operation, error code hữu hạn, deployment version/region; **không** dùng order ID, raw idempotency key, email hay token vì gây high cardinality và rò rỉ.

### 21.2. Log và trace theo correlation ID

Một log nội bộ an toàn có thể gồm:

```json
{
  "event": "order_create_conflict",
  "operation": "createOrder",
  "errorCode": "CART_STATE_CONFLICT",
  "requestId": "req_f91a",
  "cartState": "CHECKED_OUT",
  "deploymentVersion": "2026.11.27"
}
```

Không cần ghi raw Authorization, số thẻ, địa chỉ người mua hoặc fingerprint payload ở log phân phối rộng. Có thể ghi ID tham chiếu đã được tokenization/redaction theo policy để hỗ trợ đối soát với quyền hạn thích hợp.

### 21.3. Kiểm tra số liệu theo business invariants

Một chương trình đối soát có thể cảnh báo khi:

- Có hơn một order cho cùng `tenant + clientOrderRef`.
- Có hơn một order thành công cho cùng cart (nếu nghiệp vụ cấm).
- Reservation confirmed không có order hoặc không được release sau deadline.
- Order ở `awaiting_payment` nhưng không có reservation còn hiệu lực.
- Operation `RECONCILING` quá ngưỡng.
- Một payment reference bị captured nhiều lần.
- Outbox message tuổi tăng hoặc DLQ chứa nhiều operation.

Những chỉ số này bổ sung cho HTTP error rate và latency. **Một API có thể trả 201 nhanh mà vẫn tạo dữ liệu sai**.

## 22. Kiểm thử hợp đồng theo ma trận

Cần kiểm thử cả **response** và **trạng thái backend** sau khi request kết thúc hoặc được đối soát. Những ca sau sử dụng contract minh họa của bài.

| ID | Tình huống | Kết quả và bất biến mong đợi |
|---|---|---|
| `OC-001` | Tạo đơn hợp lệ | 201 + Location; một order/reservation |
| `OC-002` | Workflow async | 202 + operation ID; chưa hứa order created |
| `OC-003` | Retry cùng key/body sau 201 | Replay cùng order, không tạo trùng |
| `OC-004` | Hai request đồng thời cùng key/body | Chỉ một owner thực thi side effect |
| `OC-005` | Cùng key nhưng địa chỉ khác | 422 mismatch, không đổi order cũ |
| `OC-006` | Cùng key, JSON khác thứ tự field | Fingerprint vẫn khớp nếu canonicalization quy định |
| `OC-007` | Cùng key, quantity/giỏ đã đổi | Mismatch hoặc request mới; không replay nhầm |
| `OC-008` | Khác key, cùng clientOrderRef | 409 reference conflict, tối đa một order |
| `OC-009` | Khác key/reference, cùng cart | Tối đa một checkout thành công |
| `OC-010` | Cart revision stale | 409 CART_STATE_CONFLICT |
| `OC-011` | Cart đã checkout | 409 theo business state |
| `OC-012` | Hai giỏ tranh một SKU cuối | Không over-reserve |
| `OC-013` | Mỗi item hợp schema, tổng quantity vượt giới hạn | Lỗi business/schema theo rule, không tạo order |
| `OC-014` | Coupon hết hạn đúng boundary | Không áp sai, timezone đúng |
| `OC-015` | Hai đơn tranh coupon quota cuối | Không vượt quota |
| `OC-016` | Quote stale | Không tự tăng giá; hướng dẫn confirm lại |
| `OC-017` | Shipping address thuộc tenant khác | Từ chối, không lộ data |
| `OC-018` | Client gửi `status: paid` | Field bị từ chối/không được dùng |
| `OC-019` | Thiếu Authorization | 401 + WWW-Authenticate |
| `OC-020` | Caller không quyền checkout cart | 403/404 theo visibility |
| `OC-021` | Request JSON malformed | 400, không side effect |
| `OC-022` | Content-Type không hỗ trợ | 415 nếu contract chỉ JSON |
| `OC-023` | Key không đạt length format | Lỗi validation đúng |
| `OC-024` | Key collision xuyên tenant | Không replay/cross-tenant leak |
| `OC-025` | Quyền caller bị thu hồi trước replay | Không trả lại response trái quyền |
| `OC-026` | Crash trước claim commit | Retry claim được; không tạo trùng |
| `OC-027` | Crash sau claim trước transaction | Có recovery, không stuck vĩnh viễn |
| `OC-028` | Crash sau commit trước response | Replay 201 cùng order |
| `OC-029` | Lease hết, worker cũ vẫn chạy | Fencing ngăn commit từ owner cũ |
| `OC-030` | Inventory timeout sau hold | RECONCILING, không reserve lần hai |
| `OC-031` | Event được giao hai lần | Consumer dedup, không charge/giao hai lần |
| `OC-032` | Payment webhook đến muộn sau cancel | Transition/compensation đúng |
| `OC-033` | Retry sau TTL idempotency | Business reference vẫn ngăn đơn trùng |
| `OC-034` | Client gửi retry backoff | Không vượt retry budget/quota |
| `OC-035` | Operation query từ user khác | Không lộ status/orderId |
| `OC-036` | GET order sau replay | Trạng thái hiện tại khác snapshot gốc được phân biệt |
| `OC-037` | PATCH order với If-Match cũ | 412, không lost update |
| `OC-038` | Quá tải, 429/503 | Retry-After nếu cam kết; không tạo ý định mới |
| `OC-039` | Multi-region/multi-instance | Atomic claim và invariants xuyên instance |
| `OC-040` | DB transaction rollback | Không commit nửa order/reservation |
| `OC-041` | Outbox worker restart | Command không mất, có thể giao lại an toàn |
| `OC-042` | DLQ/re-drive | Không tạo business side effect trùng |
| `OC-043` | Đổi canonicalization version | Key đang sống vẫn so fingerprint đúng |
| `OC-044` | Auth trước conditional/replay | Không bỏ quyền vì cache/idem |
| `OC-045` | Load test high concurrency | Không over-reserve, latency trong SLO |
| `OC-046` | Log/metrics sau lỗi | Có correlation, không lộ secret/key raw |
| `OC-047` | Cart bị xóa/hết hạn giữa request | Không tạo order sai hoặc dùng cart mới ngầm |
| `OC-048` | Client mất key nhưng còn reference | Có đường đối soát được bảo vệ |
| `OC-049` | Business conflict được lưu terminal | Retry không tự thay đổi kết quả đã chốt |
| `OC-050` | Kết quả upstream chưa rõ quá deadline | Alert/reconciliation, không giả thành công |

Không phải mọi hệ thống dùng đủ 50 ca y hệt; chọn theo thiết kế đã cam kết. Nhưng concurrency, crash after commit, timeout unknown, tenant isolation và replay semantics là những vùng cần kiểm thử có chủ đích.

### 22.1. Kiểm thử race phải assert hậu trạng thái

Chỉ thấy “một request trả 201, một request trả 409” **chưa đủ**. Cần query trạng thái kiểm soát và xác minh:

```text
COUNT(orders WHERE cart_id = cart_718) = 1
COUNT(orders WHERE tenant_id = shop_01 AND client_order_ref = R) <= 1
confirmed_reserved_units(SKU-RED) <= stock_capacity_under_policy
captured_charge_count(payment_intent) <= 1
```

Các truy vấn trên là mô tả bất biến, không phải SQL production đầy đủ. Với nhiều dịch vụ, cần dùng ledger/reconciliation hoặc test harness có quyền để kiểm tra invariant xuyên hệ thống.

## 23. Thiết kế kiểm thử tự động cho cùng key đồng thời

Pseudocode kiểm thử:

```javascript
async function testConcurrentSameKey(api, payload, key) {
  const [r1, r2] = await Promise.all([
    api.createOrder(payload, key),
    api.createOrder(payload, key)
  ]);

  // Theo policy: một response có thể là 201/202,
  // response còn lại có thể là 409 in-progress/202/replay.
  const responses = [r1, r2];
  assert(responses.every(r => [201, 202, 409].includes(r.status)));

  // Đợi các operation được giải quyết qua status endpoint.
  await waitForTerminalResolution(responses);

  const orders = await testDb.findOrdersByClientRef(
    payload.clientOrderRef
  );
  assert.equal(orders.length, 1);

  const reservations = await inventoryTestApi.findByOrder(
    orders[0].orderId
  );
  assert.equal(reservations.filter(x => x.confirmed).length, 1);
}
```

Đây là **mã giả dùng test harness**, không phải chạy được ngay: `assert` và các adapter/test helpers cần được cung cấp bởi môi trường kiểm thử. Test phải bảo đảm hai request thật sự chồng lắp thời gian, có nhiều lượt chạy và có biến thể multi-instance.

### 23.1. Kiểm thử concurrency khác key

```text
Setup:
  Cart A chứa SKU-RED x1
  Cart B chứa SKU-RED x1
  Inventory available = 1
  KeyA != KeyB, RefA != RefB

Run:
  Gửi POST A và POST B đồng thời

Assert:
  Có tối đa 1 reservation confirmed.
  Không có order thứ hai ở trạng thái đã giữ hàng.
  Bên thất bại nhận conflict hoặc operation FAILED đúng contract.
  Không có charge trùng và reservation mồ côi.
```

Một bài test đơn luồng gọi A rồi B chỉ chứng minh validation tuần tự, không chứng minh atomic inventory reservation dưới race.

## 24. Đo hiệu năng và cân nhắc tài nguyên

Chống trùng và concurrency có chi phí:

- Query/insert idempotency record.
- Lock/unique index contention cho key hoặc cart chung.
- Transaction giữ lock trong lúc chốt điều kiện.
- Kết nối tới Inventory/Pricing/Payment.
- Ghi outbox, queue lag và storage kết quả replay.
- Recovery jobs quét các record stuck.

Các câu hỏi vận hành:

| Chỉ số | Vì sao cần |
|---|---|
| Checkout HTTP p50/p95/p99 | Trải nghiệm client và khả năng giữ deadline |
| Idempotency claim latency | Tìm contention/DB pressure |
| Conflict rate theo lý do | Phân biệt retry bình thường với lỗi UX |
| Cart revision conflict rate | Phát hiện người dùng đang chốt dữ liệu stale |
| Inventory reservation wait/timeout | Nút thắt ở hệ thống nguồn |
| 202→terminal completion latency | Độ trễ nghiệp vụ, không chỉ HTTP |
| PROCESSING/RECONCILING age | Phát hiện stuck operations |
| Retry amplification | Một ý định tạo bao nhiêu HTTP attempts |
| Outbox lag/DLQ | Lỗi phát command/event |
| Retention storage growth | TTL, garbage collection, capacity |

**Giảm TTL quá ngắn để tiết kiệm DB có thể làm tăng rủi ro tạo trùng**. Ngược lại, giữ mọi response snapshot vô hạn có thể vi phạm chính sách lưu trữ dữ liệu cá nhân. Cần cân bằng retention, durable business uniqueness và privacy.

## 25. Quy trình review thiết kế API trước khi triển khai

Một buổi design review nên có ít nhất product/domain, API design, backend, inventory/payment owner, security, QA, SDK/client và operations.

### 25.1. Review theo lớp hợp đồng

| Lớp | Câu hỏi cần chốt |
|---|---|
| **Nghiệp vụ** | “Tạo đơn” thành công nghĩa là đã giữ hàng, đã thanh toán hay chỉ đã nhận? |
| **Danh tính** | Caller/tenant nào được checkout, ai thấy lại kết quả replay? |
| **HTTP** | POST/201/202/409/422/503 dùng khi nào? Location/Retry-After ra sao? |
| **Schema** | Field nào do client gửi, field nào server suy ra? Null/missing/units? |
| **Idempotency** | Key scope, TTL, fingerprint, mismatch, replay, in-progress? |
| **Concurrency** | Cart version, inventory atomics, coupon quota, business uniqueness? |
| **Transaction** | Một transaction bao phủ những gì? Upstream nào ngoài boundary? |
| **Failure** | Crash, timeout after commit, unknown outcome, duplicate message? |
| **Consistency** | 201 có thể GET ngay? 202 có status endpoint bền vững không? |
| **Security** | BOLA, mass assignment, secret logging, cache PII? |
| **Compatibility** | SDK cũ có xử lý 202, status mới, error code mới không? |
| **Operations** | Metrics, DLQ, reconciliation, alert/runbook/rollback? |

Một review tốt phải ghi **quyết định, trade-off, rủi ro còn lại và cách kiểm thử**, không chỉ kết luận “đã dùng idempotency nên an toàn”.

### 25.2. Bảng phát hiện vấn đề và sửa thiết kế

| Thiết kế ban đầu | Vấn đề | Đề xuất sửa |
|---|---|---|
| POST không có key/reconciliation | Retry tạo trùng | Idempotency + business reference |
| Check `key exists` rồi insert | Race đa instance | Atomic claim/unique constraint |
| Chỉ unique key, không unique cart | Hai ý định khác key checkout cùng cart | Atomic cart transition/unique cart-order |
| Đọc stock rồi trừ ở bước khác | Oversell | Atomic reservation hoặc service idempotent |
| Client gửi total phải trả | Giá bị sửa/mất nhất quán | Server-side price snapshot |
| Trả 201 ngay sau enqueue | Hứa quá mức so với kết quả | 202 + durable operation status |
| Timeout coi như rollback | Double side effect | Reconciliation theo stable reference |
| 503 được cache làm lỗi cuối vĩnh viễn | Retry kẹt dù backend hồi phục | Retryable/unknown outcome policy |
| Replay không kiểm quyền | Data leak | Auth/authorization trước replay |
| Chỉ test tuần tự | Bỏ sót race | Parallel/multi-instance/failure injection tests |
| Log nguyên idempotency key/payload | Rò rỉ dữ liệu, cardinality | Redaction, bounded metric labels |
| Xóa record key ngay sau response | Không thể retry an toàn | TTL được công bố + durable business uniqueness |

## 26. Bài tập: một yêu cầu, ba đường đi

Hãy phân tích ba timeline. Giả sử cùng tenant, một cart chỉ checkout một lần, và kho chỉ còn một SKU.

### Bài tập A — Retry sau mất mạng

```text
10:00:00 Client gửi POST K1, Ref R1
10:00:01 Server commit order O1, reserve SKU
10:00:02 Mạng mất, client không nhận 201
10:00:05 Client gửi lại POST K1, Ref R1, cùng body
```

Câu hỏi: Có tạo O2 không? Có giữ hàng lần hai không? Response nên có gì?

**Hướng trả lời:** Không. Server replay kết quả của O1 theo policy; cần đồng nhất order ID/status snapshot/Location. Nếu quyền client đã đổi, phản hồi phải tuân authorization mà không tạo side effect mới.

### Bài tập B — Cạnh tranh cùng giỏ

```text
10:00:00 Client A gửi K1, Ref R1, cart rev 12
10:00:00 Client B gửi K2, Ref R2, cart rev 12
10:00:01 A và B cùng thấy cart OPEN trên một truy vấn ban đầu
```

Câu hỏi: Cùng đọc OPEN có đủ để cả hai được tạo đơn không? Cần ràng buộc gì?

**Hướng trả lời:** Không. Cần guarded update/transaction hoặc unique cart-to-order constraint; chỉ một ý định được checkout thành công. Request thua nhận `409 CART_STATE_CONFLICT` theo hợp đồng, không tự lấy revision mới để tạo đơn khác.

### Bài tập C — Inventory timeout

```text
10:00:00 API ghi operation OP1 và gửi reserve RSV1
10:00:01 Inventory giữ thành công RSV1
10:00:02 Response từ Inventory bị mất
10:00:03 Order Service quan sát timeout
10:00:04 Client nhận 202 hoặc trạng thái pending theo hợp đồng
```

Câu hỏi: Có thể gửi reserve mới RSV2 không? Có được trả 201 không? Cần theo dõi gì?

**Hướng trả lời:** Không tạo RSV2 vô điều kiện và không hứa 201 trước khi có bằng chứng. Tra cứu/đối soát RSV1 hoặc thử lại cùng request ID có idempotency; giữ operation pending/reconciling và theo dõi age, downstream dedup và orphan reservations.

## 27. Checklist hoàn chỉnh cho thao tác tạo đơn

- [ ] Định nghĩa chính xác “đã tạo đơn”, “đã giữ hàng”, “đã thanh toán” và “đã tiếp nhận”.
- [ ] Có source of truth cho cart, inventory, price, coupon và payment.
- [ ] Request schema chỉ nhận input client được phép điều khiển.
- [ ] Auth, tenant/object-level permission và field permission được thực thi.
- [ ] Header idempotency có scope, format, fingerprint, TTL và policy replay.
- [ ] Retry cùng key/cùng payload không tạo side effect mới.
- [ ] Cùng key/different payload bị từ chối theo error contract.
- [ ] Hai request cùng key đồng thời được phân xử bằng atomic claim.
- [ ] Business reference/cart uniqueness tồn tại độc lập với TTL idempotency.
- [ ] Cart revision/state được kiểm tra nguyên tử trước khi chốt đơn.
- [ ] Tồn kho/quota được phân xử nguyên tử, không check-then-act.
- [ ] Giá và coupon được xác minh tại điểm chốt đúng policy.
- [ ] Giữ kho bên ngoài transaction local có idempotent reservation ID và recovery.
- [ ] 201 chỉ trả khi bảo đảm đã tạo theo contract; 202 khi operation bền vững nhưng chưa xong.
- [ ] 202 có operation/status lookup được phân quyền và terminal states.
- [ ] 409/422/412/429/503 có semantics và client action rõ.
- [ ] 401 có challenge, 403/404 không để lộ cross-tenant resource.
- [ ] Problem Details có machine-readable code và không lộ secret/PII.
- [ ] HTTP timeout không tự bị diễn giải là transaction rollback.
- [ ] Có state PROCESSING/RECONCILING và cách xử lý stuck lease/worker.
- [ ] Có fencing/ownership guard nếu xử lý nhiều worker.
- [ ] Outbox và message consumers chịu được at-least-once delivery.
- [ ] Payment capture/refund/fulfillment không bị nhân side effect do retry.
- [ ] Client giữ key qua retry và không sinh key mới vì network timeout.
- [ ] Replay snapshot được phân biệt với GET state hiện tại.
- [ ] SDK hỗ trợ cả 201 và 202, biết phân biệt conflict business và in-progress.
- [ ] Test multi-instance race, crash before/after commit, upstream timeout và key expiry.
- [ ] Test postcondition ở DB/inventory/payment, không chỉ status code.
- [ ] Cache/ETag/response dữ liệu private không phục vụ sai principal.
- [ ] Metrics theo unique operation và HTTP attempts được tách riêng.
- [ ] Có đối soát orphan reservations, unresolved operations, DLQ và duplicate charges.
- [ ] Có kế hoạch migration/rollback cho dữ liệu đã tạo, không chỉ server code.
- [ ] Thời hạn hỗ trợ SDK/client offline được xem xét khi chọn retention.
- [ ] Tài liệu OpenAPI, code examples, error table và behavior runtime nhất quán.

**Kết luận:** Một API tạo đơn an toàn phải giải quyết **ba câu hỏi khác nhau**: “Đây có phải là **cùng ý định được gửi lại**?”, “Có **ý định khác đang tranh trạng thái hoặc nguồn lực**?” và “Sau lỗi mạng, **side effect thực sự đã xảy ra đến đâu**?”. Idempotency key, business uniqueness và concurrency control xử lý hai câu hỏi đầu; transaction, operation state, outbox và reconciliation xử lý câu hỏi thứ ba. Chỉ khi chúng được kết nối bằng một hợp đồng HTTP rõ ràng, kiểm thử được và quan sát được, thao tác tạo đơn mới đáng tin trong hệ thống nhiều dịch vụ và nhiều client.

### Tài liệu tham khảo

- **RFC 9110 — HTTP Semantics**: POST, status 201/202/409/412/422, preconditions và method semantics. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: body lỗi có cấu trúc và extension members. https://www.rfc-editor.org/rfc/rfc9457
- **OpenAPI Specification 3.1**: request/response schemas, headers, error contracts và security. https://spec.openapis.org/oas/v3.1.1.html
- **HTTPAPI Idempotency-Key Header Internet-Draft**: các khái niệm key, fingerprint và retry; kiểm tra trạng thái chuẩn hóa/tài liệu áp dụng trước khi coi là normative. https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
- **PostgreSQL — INSERT**: unique conflict handling với `ON CONFLICT`. https://www.postgresql.org/docs/current/sql-insert.html
- **PostgreSQL — Transaction Isolation**: hành vi concurrency/transactions. https://www.postgresql.org/docs/current/transaction-iso.html
- **Microsoft Azure Architecture Center — Saga distributed transactions pattern**: workflow nhiều dịch vụ và compensation. https://learn.microsoft.com/en-us/azure/architecture/patterns/saga
- **Microservices.io — Transactional Outbox**: ghi transaction và phát event bền vững. https://microservices.io/patterns/data/transactional-outbox.html
- **OWASP API Security Top 10 (2023)**: authorization, resource consumption và API business flow abuse. https://owasp.org/API-Security/editions/2023/en/0x00-header/
