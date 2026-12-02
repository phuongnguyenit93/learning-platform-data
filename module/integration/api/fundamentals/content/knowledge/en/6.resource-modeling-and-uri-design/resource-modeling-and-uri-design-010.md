# Thiết kế vòng đời tài nguyên và các chuyển trạng thái hợp lệ

Trong API, một tài nguyên không chỉ là tập trường JSON được truy cập qua URI. Nhiều tài nguyên có **vòng đời**: được tạo, chỉnh sửa, gửi xét duyệt, xác nhận, hoàn tất hoặc bị hủy. Mỗi trạng thái quyết định **thao tác nào được phép**, ai được thực hiện, dữ liệu nào phải có, và điều gì phải xảy ra khi thao tác thành công hoặc thất bại.

Nếu API cho phép client tùy ý gán `status`, một đơn hàng đang giao có thể đột ngột quay về bản nháp, một khoản thanh toán hoàn tất có thể được “xác nhận” lần hai, hoặc hai request đồng thời có thể ghi đè quyết định của nhau. Bởi vậy, thiết kế vòng đời là một phần của **hợp đồng giao tiếp**, không chỉ là chi tiết code nội bộ.

Bài học thuộc chương **Mô hình tài nguyên và thiết kế URI** trong module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu là biết thiết kế mô hình trạng thái và chuyển trạng thái cho API tích hợp, gắn với URI, HTTP method, request–response, lỗi, tính tương thích, bảo mật, độ tin cậy và hiệu năng. Các quy tắc nghiệp vụ minh họa dưới đây là **giả định để học thiết kế**, không phải chuẩn bắt buộc cho mọi hệ thống đơn hàng.

## 1. Tài nguyên, trạng thái và vòng đời khác nhau thế nào?

**Tài nguyên (resource)** là một đối tượng/khái niệm mà API công bố cho consumer, có định danh và các thao tác được hỗ trợ. Ví dụ tài nguyên đơn hàng được nhận diện bằng:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

Phản hồi có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-rev-7"

{
  "id": "ord_2048",
  "status": "draft",
  "items": [{"sku":"SKU-51","quantity":2}],
  "currency": "VND",
  "totalAmount": 250000,
  "updatedAt": "2026-11-20T08:30:00Z"
}
```

Trong ví dụ:

- **Định danh** `ord_2048` giữ ổn định khi đơn thay đổi trạng thái.
- **Trạng thái** `draft` biểu thị đơn hiện có thể chỉnh sửa và chưa được gửi đi.
- **Vòng đời** là tập các trạng thái, **chuyển trạng thái được phép**, điều kiện thực hiện, tác động và quy tắc lỗi.
- **Biểu diễn** là JSON trả về tại một thời điểm; không phải toàn bộ mô hình nghiệp vụ bên trong.

Một tài nguyên có thể giữ nguyên URI khi trạng thái thay đổi. **Không cần chuyển URI** từ `/draft-orders/{id}` sang `/confirmed-orders/{id}` chỉ để phản ánh trạng thái, nếu bản sắc nghiệp vụ của nó vẫn là cùng một đơn hàng. Tuy nhiên, nếu “bản nháp” và “đơn hàng đã phát hành” thật sự là hai loại tài nguyên có vòng đời/định danh khác nhau, mô hình tách riêng vẫn có thể phù hợp; phải dựa vào ngữ nghĩa.

### Ba khái niệm cần phân biệt

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **State (trạng thái)** | Tài nguyên đang ở giai đoạn nào? | `draft`, `submitted`, `shipped` |
| **Transition (chuyển trạng thái)** | Sự kiện/hành động hợp lệ nào biến state A thành state B? | `draft → submitted` qua hành động gửi đơn |
| **Guard / invariant (điều kiện/bất biến)** | Khi nào được thực hiện, điều gì luôn phải đúng? | Đơn có ít nhất một mặt hàng mới được gửi |

**Trạng thái không nhất thiết là một chuỗi duy nhất.** Có hệ thống tách trạng thái thanh toán, vận chuyển và kiểm tra gian lận thành các chiều độc lập hoặc các tài nguyên con. Ép mọi thông tin thành một enum `orderStatus` lớn có thể gây bùng nổ tổ hợp; phần sau sẽ bàn cách tách.

## 2. Bắt đầu từ câu chuyện nghiệp vụ, không bắt đầu từ enum

Trước khi vẽ sơ đồ, cần biết các tác nhân và tình huống thực tế:

1. Khách tạo bản nháp và có thể sửa mặt hàng.
2. Khách gửi đơn khi địa chỉ, số lượng và thông tin cần thiết hợp lệ.
3. Hệ thống xác nhận khi quy tắc thanh toán và khả dụng tồn kho đã được kiểm chứng.
4. Nếu điều kiện xác nhận thất bại theo chính sách, đơn được từ chối.
5. Kho bàn giao hàng cho đơn đã xác nhận.
6. Đơn hoàn tất giao khi hệ thống nhận được bằng chứng giao phù hợp.
7. Đơn có thể hủy ở một số giai đoạn, nhưng không thể “hủy” giao dịch đã hoàn tất theo cùng ý nghĩa.

Bảng này dẫn đến việc chọn một tập trạng thái **đủ để ra quyết định nghiệp vụ**, thay vì sao chép từng bước của UI hoặc từng cột trong database.

| Trạng thái | Ý nghĩa nghiệp vụ | Có phải trạng thái kết thúc? |
|---|---|---|
| `draft` | Bản nháp chưa gửi; có thể chỉnh sửa | Không |
| `submitted` | Đã gửi; đang chờ quyết định xác nhận | Không |
| `confirmed` | Đã chấp nhận và đủ điều kiện xử lý giao hàng | Không |
| `shipped` | Đã bàn giao cho đơn vị vận chuyển | Không |
| `delivered` | Đã giao thành công theo quy tắc đối soát | Có, trong mô hình đơn giản này |
| `cancelled` | Đã chấm dứt đơn trước khi giao | Có |
| `rejected` | Bị từ chối trong giai đoạn xác nhận | Có |

“Trạng thái kết thúc” ở đây có nghĩa **không còn chuyển trạng thái đơn hàng trong phạm vi mô hình này**. Sau giao hàng vẫn có thể tạo tài nguyên đổi trả hoặc hoàn tiền riêng; không cần làm biến mất lịch sử đơn đã giao.

Không nên định nghĩa `completed`, `success` hoặc `active` nếu chưa nói rõ **hoàn thành điều gì**. Những tên mơ hồ khó kiểm thử và dễ khiến các consumer suy luận sai.

## 3. Vẽ máy trạng thái hữu hạn (finite-state machine)

Mô hình tối giản của ví dụ:

```mermaid
stateDiagram-v2
    [*] --> draft: tạo đơn
    draft --> submitted: gửi đơn
    draft --> cancelled: hủy nháp
    submitted --> confirmed: chấp nhận
    submitted --> rejected: từ chối
    submitted --> cancelled: rút yêu cầu
    confirmed --> shipped: bàn giao vận chuyển
    confirmed --> cancelled: hủy trước khi bàn giao
    shipped --> delivered: xác nhận giao thành công
    delivered --> [*]
    rejected --> [*]
    cancelled --> [*]
```

Sơ đồ trả lời **chuyển nào tồn tại**. Nó chưa đủ trả lời **ai có quyền** và **điều kiện nào phải đúng**. Hai nội dung đó cần được công bố trong hợp đồng và được kiểm tra ở server.

### Bảng chuyển trạng thái làm nguồn quy tắc

| Từ | Hành động | Sang | Ai có thể khởi phát? | Điều kiện chính |
|---|---|---|---|---|
| Chưa tồn tại | `create` | `draft` | Khách hoặc ứng dụng được cấp quyền | Payload tạo đơn hợp lệ |
| `draft` | `submit` | `submitted` | Chủ đơn | Có ít nhất một mặt hàng, địa chỉ hợp lệ, không vượt giới hạn |
| `draft` | `cancel` | `cancelled` | Chủ đơn | Không có công việc bên ngoài cần bù trừ |
| `submitted` | `confirm` | `confirmed` | Dịch vụ xử lý đơn được ủy quyền | Thanh toán/tồn kho thỏa chính sách; chưa xử lý trùng |
| `submitted` | `reject` | `rejected` | Dịch vụ xử lý đơn được ủy quyền | Có lý do từ chối hợp lệ |
| `submitted` | `cancel` | `cancelled` | Chủ đơn hoặc bộ phận hỗ trợ | Chưa có xác nhận cuối; xử lý cạnh tranh với `confirm` |
| `confirmed` | `ship` | `shipped` | Bộ phận kho/fulfillment | Đơn sẵn sàng bàn giao; thông tin vận đơn hợp lệ |
| `confirmed` | `cancel` | `cancelled` | Vai trò được ủy quyền | Chưa bàn giao; các khoản đã giữ được giải phóng/bù trừ đúng |
| `shipped` | `deliver` | `delivered` | Tích hợp vận chuyển đáng tin cậy | Có xác nhận giao nhận hợp lệ |

**Chuyển trạng thái không được liệt kê là bị từ chối.** Ví dụ `draft → delivered`, `shipped → draft` và `delivered → cancelled` không thuộc hợp đồng. Không cho client gửi bất kỳ giá trị `status` nào rồi hy vọng server tự hiểu.

Điều kiện `confirmed → cancelled` là quy tắc có chủ ý của ví dụ: nếu doanh nghiệp không hỗ trợ hủy sau khi xác nhận, hãy **bỏ cạnh đó** khỏi sơ đồ/bảng; nếu hỗ trợ hủy khi đã vận chuyển, cần mô hình nghiệp vụ bù trừ khác, không chỉ thêm một cạnh.

## 4. Guard, bất biến và tác động phụ của chuyển trạng thái

Một chuyển trạng thái không phải phép gán `order.status = "confirmed"`. Nó có ít nhất bốn lớp:

1. **Precondition về trạng thái:** đơn thực sự đang ở trạng thái nguồn cho phép.
2. **Guard về nghiệp vụ:** các điều kiện bổ sung thỏa mãn.
3. **Authorization:** tác nhân được phép thực hiện hành động trên **đúng đơn hàng đó**.
4. **Side effect / postcondition:** ghi trạng thái mới và các thay đổi liên quan theo quy tắc tin cậy.

Ví dụ `submit` từ `draft`:

```text
Preconditions:
  order.status == draft
  caller owns order (or has delegated permission)

Guards:
  items.length >= 1
  all quantities > 0
  shippingAddress is valid for chosen fulfillment mode

Effects:
  status := submitted
  statusChangedAt := now()
  revision := revision + 1
  record OrderSubmitted for downstream processing

Postconditions:
  order.status == submitted
  same order ID; old draft is not silently recreated
```

Lưu ý:

- **Guard không thay thế schema validation.** JSON có cấu trúc đúng vẫn có thể vi phạm quy tắc nghiệp vụ (ví dụ `quantity = 0` hoặc thiếu hàng).
- **Quyền cần được kiểm tra ở cấp tài nguyên.** Đăng nhập thành công không có nghĩa người dùng được gửi/hủy đơn của người khác.
- **Invariant** là điều luôn phải duy trì, chẳng hạn số lượng không âm, đơn đã giao có chứng cứ giao, và một đơn không thể bị giao lần hai do sự kiện lặp.
- **Tác động bên ngoài** như gửi email, gọi hãng vận chuyển, giải phóng tiền giữ phải có chiến lược lỗi và retry; chúng không tự được bảo đảm nguyên tử với transaction database cục bộ.

### Lỗi chuyển trạng thái không phải lỗi cú pháp

Khi đơn đã `shipped` mà client yêu cầu `cancelled`, payload có thể hoàn toàn hợp lệ về JSON. Lỗi nằm ở **xung đột với trạng thái hiện tại**, không phải “không parse được JSON”. Điều này ảnh hưởng cách chọn HTTP status và thiết kế phản hồi lỗi.

## 5. Thiết kế URI: định danh tài nguyên ổn định, hành động rõ ràng

### 5.1. URI chính theo tài nguyên

Ví dụ tổ chức URI:

```text
POST  /v1/orders                       tạo đơn nháp
GET   /v1/orders/{orderId}             xem trạng thái và biểu diễn
PATCH /v1/orders/{orderId}             sửa trường cho phép / chuyển trạng thái đơn giản
GET   /v1/orders/{orderId}/shipments   xem các lần giao vận
POST  /v1/orders/{orderId}/shipments   tạo yêu cầu vận chuyển nếu nghiệp vụ hỗ trợ
```

**Phương thức HTTP và path không đủ để quyết định tính hợp lệ.** PATCH của đơn ở `draft` có thể cho sửa `shippingAddress`, còn sau `submitted` các trường đó bị khóa hoặc chỉ sửa bằng quy trình có kiểm soát. Server phải áp dụng quy tắc theo state.

URI `/v1/orders/{orderId}` tiếp tục đại diện cho **cùng đơn** qua các giai đoạn. `/v1/orders/{orderId}/shipments` biểu diễn tài nguyên liên quan, không phải một cách viết mới của trạng thái đơn.

### 5.2. Hai cách biểu diễn thao tác chuyển trạng thái

**Cách A — cập nhật biểu diễn với PATCH**

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"status":"submitted"}
```

Cách này phù hợp nếu API chủ động cho phép cập nhật trường `status` bằng PATCH và định nghĩa rõ **transition graph, quyền và guard**. Header `If-Match` giúp tránh ghi dựa trên một phiên bản tài nguyên đã cũ.

**Cách B — công bố một hành động nghiệp vụ**

```http
POST /v1/orders/ord_2048/submit HTTP/1.1
Content-Type: application/json
Idempotency-Key: submit-ord_2048-req_001

{"expectedRevision":7}
```

Cách B thường dễ biểu đạt hành động có điều kiện phức tạp và tác động ngoài tài nguyên. `submit` ở đây là **action-oriented endpoint** được công bố có chủ đích; nó không phải một resource mới bắt buộc phải có trong mọi REST API. Nếu hành động tạo một đối tượng có vòng đời riêng (như yêu cầu hủy hoặc vận đơn), mô hình subresource `/cancellation-requests` hoặc `/shipments` có thể tự nhiên hơn.

**Chú ý về concurrency:** `If-Match` là điều kiện HTTP áp dụng cho **tài nguyên đích của request**. Với `PATCH /orders/{id}`, đích chính là đơn hàng và ETag của đơn hàng là lựa chọn rõ ràng. Với custom action URI `POST /orders/{id}/submit`, không nên **mặc định** `If-Match` trên action URI sẽ so khớp ETag của `/orders/{id}`. Ví dụ B dùng `expectedRevision` theo **hợp đồng ứng dụng riêng**; server phải xác minh phiên bản này một cách nguyên tử.

### 5.3. Đừng dùng DELETE để “hủy” một nghiệp vụ phức tạp

`DELETE /v1/orders/ord_2048` có thể được hiểu là yêu cầu xóa liên kết/tài nguyên theo ngữ nghĩa HTTP, nhưng **hủy đơn hàng** có thể đòi giải phóng giữ hàng, hoàn tiền và phát sự kiện. Nếu consumer cần phân biệt “xóa bản nháp” với “hủy đơn đã xác nhận”, nên công bố thao tác hoặc tài nguyên hủy có tên rõ, thay vì đồng nhất hủy với xóa dữ liệu.

Với tài nguyên chịu yêu cầu lưu trữ pháp lý/audit, “xóa” có thể là soft deletion hoặc chuyển vào trạng thái lưu trữ; cần mô tả rõ khả năng GET sau xóa và chính sách bảo quản, không hứa xóa vật lý nếu hệ thống không thực hiện.

## 6. Ví dụ HTTP đầu cuối: tạo, gửi và xác nhận đơn

### Bước 1 — Tạo bản nháp

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-customer-17-req-001

{
  "items": [{"sku":"SKU-51","quantity":2}],
  "shippingAddressId": "addr_19"
}
```

Giả sử server tạo tài nguyên:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_2048
ETag: "order-rev-1"

{
  "id": "ord_2048",
  "status": "draft",
  "items": [{"sku":"SKU-51","quantity":2}],
  "shippingAddressId": "addr_19"
}
```

`201 Created` xác nhận đã tạo đơn nháp. `Location` đưa URI của tài nguyên mới; `ETag` là định danh phiên bản biểu diễn do server cung cấp. Tên ETag minh họa ở đây là **opaque token**: client không được tự phân tích số `1` rồi cộng lên để đoán ETag kế tiếp.

### Bước 2 — Khách kiểm tra lại rồi gửi đơn

Client đọc resource để lấy trạng thái và ETag hiện hành:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
ETag: "order-rev-7"
Content-Type: application/json

{
  "id": "ord_2048",
  "status": "draft",
  "items": [{"sku":"SKU-51","quantity":2}],
  "shippingAddressId": "addr_19"
}
```

Client gửi cập nhật có điều kiện:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"status":"submitted"}
```

Nếu guard và quyền đều hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-rev-8"

{
  "id": "ord_2048",
  "status": "submitted",
  "items": [{"sku":"SKU-51","quantity":2}],
  "shippingAddressId": "addr_19"
}
```

Đây là **thiết kế minh họa**: server chủ động cho phép `draft → submitted` qua merge PATCH. Việc gửi trường `status` không trao cho client quyền tùy ý tạo các giá trị khác; server phải giới hạn transition và không chấp nhận thay đổi bị cấm, kể cả khi body còn chứa trường khác.

### Bước 3 — Xử lý xác nhận

Dịch vụ có thẩm quyền kiểm tra điều kiện thanh toán và tồn kho; nếu hợp lệ, chuyển `submitted → confirmed`. Việc xác nhận có thể xảy ra nội bộ, hoặc được công bố thành action endpoint chỉ dành cho service được ủy quyền. **Không để client tự gửi `paymentApproved: true` và coi đó là bằng chứng thanh toán**.

Khi chuyển sang `confirmed`, hệ thống phải ghi nhận trạng thái đủ bền vững trước khi trả kết quả cuối cùng. Nếu việc giữ tiền hoặc giữ hàng diễn ra qua dịch vụ ngoài, cần thiết kế nhất quán và hành vi bù trừ khi một bước thất bại; một transaction database cục bộ không tự bao phủ hệ thống khác.

## 7. Chọn HTTP status cho từng kiểu thất bại

Một API tốt giúp client phân biệt **chỉnh request, lấy dữ liệu mới, chờ rồi thử lại, hay dừng vì không có quyền**.

| Tình huống | HTTP status thường phù hợp | Phản ứng client |
|---|---|---|
| Tạo đơn thành công | `201 Created` | Theo `Location` hoặc dùng representation trả về |
| Chuyển trạng thái hoàn tất ngay | `200 OK` có body, hoặc `204 No Content` khi không trả body | Cập nhật giao diện theo hợp đồng |
| Đã nhận yêu cầu nhưng xử lý chưa xong | `202 Accepted` | Theo dõi operation/resource, không giả định thành công |
| JSON sai cú pháp / request sai dạng | `400 Bad Request` | Sửa payload |
| Chưa xác thực hợp lệ | `401 Unauthorized` | Thực hiện luồng xác thực phù hợp |
| Đã xác thực nhưng không đủ quyền | `403 Forbidden` | Không retry vô hạn |
| Tài nguyên không tồn tại hoặc không được công bố theo chính sách | `404 Not Found` | Kiểm tra định danh/quyền theo hướng dẫn API |
| Chuyển trạng thái trái với state hiện hành | `409 Conflict` | Lấy state mới, điều chỉnh quy trình |
| `If-Match` không khớp ETag hiện hành | `412 Precondition Failed` | GET lại, tránh ghi đè |
| API yêu cầu điều kiện ghi nhưng client không gửi | `428 Precondition Required` nếu dùng chính sách đó | Bổ sung `If-Match` hợp lệ |
| Payload đúng cú pháp nhưng vi phạm ngữ nghĩa/validation | `422 Unprocessable Content` nếu contract phân biệt loại lỗi này | Sửa dữ liệu/điều kiện nghiệp vụ |
| Quá nhiều request | `429 Too Many Requests` | Tuân thủ rate limit, retry có backoff |
| Dịch vụ phụ thuộc tạm không sẵn sàng | `503 Service Unavailable` | Retry có kiểm soát nếu an toàn |

Đây là **quy ước thiết kế thường dùng**, không phải luật máy móc. Ví dụ một số API trả `409` cho vi phạm invariant ngay cả khi payload đúng cấu trúc, thay vì `422`. Điều quan trọng là **tính nhất quán của hợp đồng**, mã lỗi ổn định và mô tả cách xử lý.

### Ví dụ lỗi chuyển trạng thái không hợp lệ

Đơn đã bàn giao nhưng client gửi yêu cầu hủy:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order-transition",
  "title": "Invalid order transition",
  "status": 409,
  "detail": "Cannot cancel an order that has already shipped.",
  "instance": "/v1/orders/ord_2048",
  "code": "ORDER_TRANSITION_NOT_ALLOWED",
  "currentState": "shipped",
  "requestedState": "cancelled"
}
```

`application/problem+json` là media type của **Problem Details for HTTP APIs**. Các trường `code`, `currentState` và `requestedState` ở đây là **extension fields do API này tự định nghĩa**. URI `type` minh họa tài liệu lỗi của hệ thống giả định, không phải chuẩn chung có sẵn. Không nên trả thông tin nội bộ hoặc dữ liệu nhạy cảm cho một caller chưa có quyền.

## 8. Hai request cùng lúc: optimistic concurrency với ETag

Giả sử hai người cùng thấy đơn `draft` phiên bản `"order-rev-7"`:

- Người A cập nhật địa chỉ giao hàng.
- Người B gửi đơn ở trạng thái cũ.

Nếu server không kiểm soát cạnh tranh, request thứ hai có thể gửi đơn với địa chỉ chưa được người B nhìn thấy, hoặc ghi đè nội dung người A vừa sửa.

Sử dụng **optimistic concurrency**:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Order API
    A->>S: GET order
    S-->>A: 200 ETag "order-rev-7"
    B->>S: GET order
    S-->>B: 200 ETag "order-rev-7"
    A->>S: PATCH shippingAddress + If-Match rev-7
    S-->>A: 200 ETag "order-rev-8"
    B->>S: PATCH status=submitted + If-Match rev-7
    S-->>B: 412 Precondition Failed
    B->>S: GET order (đọc lại)
    S-->>B: 200 ETag "order-rev-8"
```

`If-Match` yêu cầu điều kiện đối với **representation của URI đích**. Trong thực tế nên dùng **strong ETag** phù hợp với việc bảo vệ cập nhật, và server phải đánh giá điều kiện tại thời điểm xử lý ghi một cách nguyên tử. Một ETag của representation có thể phụ thuộc cách server tạo representation; client nên xem nó như chuỗi opaque thay vì giả định chính là số revision nghiệp vụ.

### `412` và `409` khác nhau

- **`412 Precondition Failed`:** client gửi điều kiện `If-Match` dựa trên representation cũ, và điều kiện không còn đúng. Đây là tranh chấp **phiên bản**.
- **`409 Conflict`:** request có thể dựa trên phiên bản mới nhất nhưng **state transition bị cấm** (ví dụ từ `shipped` sang `cancelled`).
- Có thể gặp cả hai mâu thuẫn ở cùng một request; server áp dụng thứ tự đánh giá điều kiện và lỗi theo HTTP và contract. **Đừng coi status nào cũng đồng nghĩa “thử lại ngay”.**

Đọc lại state sau `412` không có nghĩa client phải tự động áp dụng lại thao tác; nếu dữ liệu hoặc quyết định người dùng đã thay đổi, cần xác nhận lại.

## 9. Thực thi nguyên tử các bước xác nhận và đổi trạng thái

Đoạn pseudocode sau diễn đạt **ý định** của server khi chuyển `draft → submitted`:

```typescript
async function submitOrder(
  actor: Actor,
  orderId: string,
  expectedRevision: number
) {
  return database.transaction(async (tx) => {
    const order = await tx.orders.loadForUpdate(orderId);
    if (!order) throw new NotFoundError();

    authorize(actor, "submit", order);          // Đúng tài nguyên
    if (order.revision !== expectedRevision) {
      throw new StaleRevisionError();           // Map sang lỗi phù hợp
    }
    if (order.status !== "draft") {
      throw new InvalidTransitionError();
    }

    validateItems(order.items);
    validateShippingAddress(order.shippingAddressId);

    order.status = "submitted";
    order.revision += 1;
    order.statusChangedAt = clock.now();

    await tx.orders.save(order);
    await tx.outbox.insert({
      eventId: newEventId(),
      type: "OrderSubmitted",
      orderId: order.id,
      revision: order.revision
    });
    return order;
  });
}
```

Đây là **pseudocode**, chưa bao gồm xử lý mọi lỗi, map ETag, xác minh quyền chi tiết hay cách các thư viện cụ thể hoạt động. Nó thể hiện các nguyên tắc:

1. **Đọc state/phiên bản và kiểm tra guard trong cùng cơ chế kiểm soát cạnh tranh với việc ghi.** Có thể dùng row lock hoặc compare-and-swap/conditional update theo database.
2. **Chỉ commit khi mọi invariant cục bộ vẫn đúng.** Không “check trạng thái rồi chờ vài giây” trước khi ghi nếu có request khác chen vào.
3. **Ghi bản ghi outbox cùng transaction** nếu cần phát sự kiện sau khi commit. Không thực hiện callback/email bên ngoài trước khi transaction chắc chắn thành công.
4. **Phân biệt lỗi phiên bản và lỗi chuyển trạng thái**, để client biết cần đọc lại hay đổi hành động.
5. **Server là nguồn xác quyết.** UI có thể ẩn nút “Gửi đơn” nhưng server vẫn phải kiểm tra trước mỗi request.

Trong triển khai dùng revision thay ETag, cần ánh xạ giữa **precondition HTTP** và phiên bản lưu trữ đúng cách; không dùng code trên để ngụ ý có thể trích revision bằng cách cắt chuỗi ETag.

### Dùng conditional update khi không khóa hàng

Một số hệ thống dùng câu lệnh nguyên tử tương đương:

```sql
UPDATE orders
SET status = 'submitted',
    revision = revision + 1
WHERE id = :order_id
  AND status = 'draft'
  AND revision = :expected_revision;
```

Nếu số hàng ảnh hưởng bằng 0, server cần xác định do **không có đơn, không đủ quyền, phiên bản cũ hay trạng thái không hợp lệ**, thay vì luôn trả chung `500` hoặc mù quáng lặp. Những guard cần dữ liệu từ bảng khác phải được bảo vệ bằng transaction, ràng buộc hoặc cơ chế nhất quán thích hợp.

## 10. Idempotency: tránh một hành động nghiệp vụ diễn ra nhiều lần

HTTP và mạng không bảo đảm client sẽ nhận được response dù server đã hoàn tất. Ví dụ:

1. Client gửi `submit`.
2. Server chuyển `draft → submitted` và commit.
3. Response bị mất vì mất mạng.
4. Client không biết thao tác đã thành công nên gửi lại.

Nếu lặp thao tác mà server tiếp tục gửi email, giữ tiền hoặc tạo bản ghi vận chuyển, dữ liệu có thể bị trùng. Hợp đồng nên làm rõ **cách retry an toàn**:

- **Idempotent behavior theo nghiệp vụ:** cùng hành động với cùng định danh yêu cầu chỉ có một hiệu ứng cuối, hoặc request lặp nhận kết quả đã ghi.
- **Idempotency-Key:** client cấp khóa cho thao tác tạo/chuyển trạng thái quan trọng; server lưu khóa với caller, payload, kết quả và thời hạn; cùng khóa + cùng nội dung trả kết quả nhất quán theo chính sách, còn cùng khóa + payload khác được từ chối.
- **Ràng buộc dữ liệu:** unique constraint, dedup event ID hoặc khóa nghiệp vụ giúp chống trùng ở tầng lưu trữ.
- **Phân biệt retry với hành động mới:** `cancel` lần hai có thể được trả kết quả cũ, hoặc `409` nếu policy quy định; client cần biết contract chứ không tự đoán.

`POST` **không idempotent theo mặc định ở ngữ nghĩa phương thức HTTP**. API vẫn có thể thiết kế một operation POST có idempotency key. Ngược lại, dù `PUT` được định nghĩa là phương thức idempotent theo ngữ nghĩa HTTP, các side effect sai cách trong ứng dụng vẫn có thể dẫn đến hành vi không an toàn khi gửi lại.

Cần kết hợp idempotency với concurrency: **chống trùng request** không thay thế kiểm tra **đúng state và revision**, và ngược lại.

## 11. Chuyển trạng thái cần xử lý bất đồng bộ

Không phải mọi bước có thể hoàn tất trong một request ngắn. Ví dụ hủy một đơn đã `confirmed` có thể cần:

- Kiểm tra đơn chưa bàn giao cho hãng vận chuyển.
- Yêu cầu giải phóng phần tồn đã giữ.
- Hoàn/giải phóng thanh toán theo chính sách.
- Ghi audit và thông báo các bên.

Nếu các hệ thống ngoài có thể phản hồi chậm, **đừng trả `200` kèm `status: "cancelled"` khi mới chỉ xếp hàng yêu cầu hủy**. Một cách mô hình hóa là tạo một tài nguyên *yêu cầu hủy* riêng:

```http
POST /v1/orders/ord_2048/cancellation-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: cancel-ord_2048-request-19

{"reason":"customer_changed_mind"}
```

Phản hồi:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/orders/ord_2048/cancellation-requests/can_19

{
  "id": "can_19",
  "orderId": "ord_2048",
  "status": "queued",
  "statusUrl": "/v1/orders/ord_2048/cancellation-requests/can_19"
}
```

Tại thời điểm này **đơn có thể vẫn ở `confirmed`**. Tài nguyên `cancellation-request` có vòng đời riêng `queued → running → completed | failed`; khi bù trừ hoàn tất, hệ thống mới chuyển `confirmed → cancelled`. Nếu doanh nghiệp cần ngăn vận chuyển ngay khi có yêu cầu hủy, cần thêm chính sách khóa/xếp ưu tiên hoặc trạng thái tạm (ví dụ `cancellation_pending`) **và mở rộng sơ đồ trạng thái chính cho nhất quán**.

**`202 Accepted` không bảo đảm công việc sẽ thành công.** Phải cung cấp cách theo dõi trạng thái cuối và lỗi, thời hạn giữ thông tin, quyền xem/hủy yêu cầu và quy tắc retry.

### Cạnh tranh giữa hủy và vận chuyển

Giả sử hủy đơn và bàn giao hàng được kích hoạt gần như đồng thời. Cả hai đều đọc `confirmed` rồi bắt đầu xử lý. Nếu không thiết kế ranh giới giao dịch:

- Bên hủy có thể hoàn tiền.
- Bên giao vẫn bàn giao hàng.
- API có thể báo trạng thái không phản ánh thực tế.

Cần có **một quyết định nghiệp vụ có thể xác định thứ tự** (reservation/lock/conditional transition/saga với bù trừ), đồng thời ghi trạng thái trung gian minh bạch. Không chỉ dựa vào việc client bấm nút trước.

## 12. Tách vòng đời của các tài nguyên liên quan

Một đơn hàng không nhất thiết nên có duy nhất một enum trạng thái cho **đơn, thanh toán, giữ hàng, vận chuyển và hoàn trả**. Những quy trình này có thể tiến hóa độc lập.

```mermaid
flowchart LR
    O["Order<br/>draft/submitted/confirmed/..."] --> P["Payment<br/>authorized/captured/refunded"]
    O --> R["Reservation<br/>held/released/consumed"]
    O --> S["Shipment<br/>created/in_transit/delivered"]
    O --> RT["Return request<br/>requested/approved/completed"]
```

Các mũi tên là **liên kết giữa tài nguyên/nghiệp vụ**, không có nghĩa trạng thái của một tài nguyên có thể tự sửa trực tiếp state của tài nguyên khác.

### Khi nào nên dùng tài nguyên riêng?

| Nhu cầu | Thiết kế phù hợp để đánh giá | Lý do |
|---|---|---|
| Đơn có nhiều lần giao, mỗi lần có tracking riêng | `/orders/{id}/shipments` | Shipment có định danh và vòng đời riêng |
| Một đơn có hoàn tiền từng phần | Refund resource gắn payment/order | Không thể mô tả đầy đủ chỉ bằng `order.status = "refunded"` |
| Hủy cần phê duyệt và nhiều bước ngoài hệ thống | Cancellation request resource | Theo dõi job, lỗi và quyền riêng |
| Người dùng chỉ cần biết giai đoạn của đơn | Trường `status` tóm tắt trên order | Đơn giản cho client, miễn ngữ nghĩa rõ |
| Thời gian/giao nhận cần audit riêng | Shipment status history/event | Tránh làm phình order với mọi bước vận hành |

Một trạng thái tổng hợp như `order.status` có thể được suy ra từ các tài nguyên con, nhưng phải định nghĩa rõ **khi nào được cập nhật, nguồn dữ liệu nào có thẩm quyền và hành vi khi hai nguồn mâu thuẫn**.

### Hủy và hoàn trả là hai nghiệp vụ khác nhau

Một đơn `shipped` hoặc `delivered` không nên bị đổi thẳng sang `cancelled` nếu hành động cần thực tế là **yêu cầu trả hàng**. Hợp đồng có thể cung cấp `POST /v1/orders/{id}/returns` để tạo yêu cầu trả hàng. Điều này giữ nguyên lịch sử rằng đơn đã giao và cho phép quản lý hoàn tiền một cách độc lập.

## 13. Tính nhất quán, sự kiện và lịch sử chuyển trạng thái

API tích hợp thường phải thông báo cho các hệ thống khác khi đơn đổi trạng thái, ví dụ:

```json
{
  "eventId": "evt_7341",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateId": "ord_2048",
  "aggregateRevision": 9,
  "occurredAt": "2026-11-20T09:10:00Z",
  "data": {
    "orderId": "ord_2048",
    "status": "confirmed"
  }
}
```

Một event phát ra sau transition thành công phải mô tả **điều đã xảy ra thật**, không phải mong muốn của caller. `OrderConfirmed` không nên được phát khi mới nhận request xác nhận mà còn chờ thanh toán hoặc tồn kho.

Các quy tắc cần thỏa thuận:

- **Commit trước khi công bố kết quả cuối.** Nếu lưu order và outbox cùng transaction, publisher có thể gửi event sau khi commit; một consumer khác có thể xử lý trễ.
- **At-least-once có thể trùng.** Consumer cần dedup theo `eventId` hoặc bảo đảm idempotent bằng khóa nghiệp vụ.
- **Thứ tự không tự bảo đảm toàn cục.** `aggregateRevision` giúp consumer phát hiện bản cũ/mới hoặc khoảng trống; việc sắp xếp và phát lại còn tùy broker/partition.
- **Event schema cũng là hợp đồng.** Đổi tên trường, giá trị enum hoặc ý nghĩa `confirmed` có thể phá consumer, ngay cả khi JSON còn hợp lệ.
- **Event khác audit log.** Event dùng cho tích hợp; audit cần biết ai/điều gì/khi nào/vì sao, có thể chứa dữ liệu nhạy cảm nên phải có phân quyền và retention phù hợp.

Ví dụ nhật ký audit tối thiểu cho một lần gửi đơn:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `resourceId` | `ord_2048` | Đối tượng thay đổi |
| `fromStatus` / `toStatus` | `draft` / `submitted` | Trạng thái trước/sau |
| `actorId` / `actorType` | `user_17` / `customer` | Ai thực hiện |
| `requestId` | `req_19` | Liên hệ với request/trace |
| `occurredAt` | Timestamp chuẩn UTC | Thời điểm xử lý |
| `reason` | `customer_submit` | Lý do nghiệp vụ |
| `revision` | `8` | Phiên bản sau chuyển |

**Không lưu token, thông tin thẻ thanh toán hoặc dữ liệu nhạy cảm không cần thiết** vào audit/event chỉ để hỗ trợ debug. Những thông tin cần xác minh tính toàn vẹn phải có chính sách ký/truy vết và phân quyền riêng.

## 14. Trạng thái nào nên trả về cho client?

Không phải mọi trạng thái trong hệ thống nội bộ đều nên công bố. Ví dụ engine xử lý có thể có `payment_recheck_waiting` hoặc `inventory_lock_retrying` để phục vụ vận hành. Client có thể chỉ cần biết `submitted` và một thông tin tiến độ có ý nghĩa.

### Tránh công bố state nội bộ khó ổn định

Phân biệt:

- **Trạng thái nghiệp vụ công khai:** `draft`, `submitted`, `confirmed`, `shipped`, `delivered`, `cancelled`, `rejected`.
- **Trạng thái vận hành nội bộ:** queue retry, lock tài nguyên, replica lag, ID worker.
- **Thông tin bổ sung cần công bố có chọn lọc:** `estimatedCompletionAt`, `rejectionReasonCode`, `allowedActions` (nếu có).

Một response có thể trả:

```json
{
  "id": "ord_2048",
  "status": "submitted",
  "allowedActions": ["cancel"],
  "updatedAt": "2026-11-20T08:32:00Z"
}
```

`allowedActions` là **gợi ý theo quyền và trạng thái tại thời điểm đọc**, giúp UI quyết định hiển thị nút. Nó **không phải cam kết** rằng thao tác chắc chắn thành công về sau: trạng thái có thể thay đổi bởi tiến trình khác. Server vẫn phải xác thực, phân quyền và kiểm tra guard khi nhận request.

### Thiết kế enum mở rộng an toàn

Nếu client dùng `switch(status)` và không có nhánh xử lý giá trị chưa biết, thêm `awaiting_review` có thể làm hỏng client cũ. Nên:

1. Công bố tập giá trị và cách xử lý giá trị mới.
2. Có trạng thái/giao diện dự phòng thích hợp khi nhận enum chưa biết nếu hợp đồng cho phép.
3. Kiểm thử các consumer hiện hữu trước khi thêm state public.
4. Dùng phiên bản hợp đồng mới hoặc giai đoạn chuyển tiếp khi ngữ nghĩa thay đổi lớn.

Không nên thay `cancelled` thành `closed` chỉ vì đổi tên nội bộ nếu client đã dựa trên hợp đồng cũ.

## 15. Kiểm thử vòng đời như một đồ thị, không chỉ thử từng endpoint

Nếu chỉ kiểm thử `POST` trả 200, có thể bỏ sót chuyển không hợp lệ, cạnh tranh hoặc hành vi retry. Một tập kiểm thử đủ tốt nên bao phủ:

### 15.1. Mọi cạnh hợp lệ

Từ mỗi trạng thái nguồn, kiểm tra các hành động được phép và postcondition. Ví dụ:

| State ban đầu | Hành động | Điều kiện | Kết quả mong đợi |
|---|---|---|---|
| `draft` | `submit` | Có item hợp lệ, đúng chủ đơn | `submitted` |
| `submitted` | `confirm` | Thanh toán và tồn kho đạt | `confirmed` |
| `submitted` | `reject` | Lý do từ chối hợp lệ | `rejected` |
| `confirmed` | `ship` | Có vận đơn hợp lệ, chưa bàn giao | `shipped` |
| `shipped` | `deliver` | Xác nhận từ carrier đáng tin cậy | `delivered` |

### 15.2. Các cạnh bị cấm

Kiểm tra tất cả state nguồn với action không hợp lệ, đặc biệt:

- `draft → shipped` không có bước xác nhận.
- `rejected → confirmed` khi đã terminal.
- `delivered → draft`, `delivered → cancelled`.
- `shipped → cancelled` theo chính sách minh họa.
- Khách thông thường không được gọi `confirm` hoặc `ship` dù request có token hợp lệ.
- Gửi lại sự kiện `deliver` không tạo thêm chứng từ giao hàng hay lịch sử không đúng.

### 15.3. Cạnh tranh và lỗi phân tán

- Hai PATCH cùng `If-Match` chỉ một request có thể thay đổi bản revision đang đọc; request còn lại nhận phản hồi phù hợp.
- `confirm` và `cancel` đến gần nhau: kết quả phải tuân theo guard và quyết định giao dịch, không được đồng thời xác nhận và hủy không nhất quán.
- Server commit thành công nhưng response mất: retry có idempotency không tạo side effect trùng.
- Service thanh toán timeout: không coi đó là thanh toán thất bại chắc chắn nếu kết quả chưa xác định; cần đối soát.
- Publisher gửi outbox event hai lần: consumer vẫn chỉ áp dụng hiệu ứng cần thiết một lần.
- Event đến sai thứ tự: consumer nhận diện revision cũ hoặc có cơ chế đồng bộ lại.

### 15.4. Kiểm thử hợp đồng

- JSON Schema/OpenAPI cho request/response và kiểu enum.
- Status code `409`, `412`, `428` và Problem Details có cấu trúc ổn định.
- Quyền đọc/ghi theo actor và resource; không lộ state của đơn khác.
- Hành vi client cũ khi thêm trạng thái, trường hoặc action mới.
- Hiệu năng của kiểm tra guard/khóa DB dưới tải và tác động tới p95.

Có thể triển khai **model-based tests**: sinh đường đi ngẫu nhiên qua trạng thái, kiểm tra tất cả chuyển hợp lệ và từ chối mọi cạnh ngoài đồ thị. Cách này hữu ích khi workflow lớn hơn vài trạng thái.

## 16. Những lỗi thiết kế dễ gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Cho client PATCH `status` sang bất kỳ giá trị nào | Bỏ qua nghiệp vụ và quyền | Server dùng state graph và guard; giới hạn trường được sửa |
| Dùng `200` cho cả “đã nhận” và “đã hoàn tất” | Consumer tưởng công việc đã xong | Dùng `202` và operation resource khi xử lý nền |
| Trả `500` cho chuyển bị cấm | Client retry vô hạn một yêu cầu không thể hợp lệ | Chọn lỗi hợp đồng thích hợp như `409` |
| Không có concurrency control | Ghi đè dữ liệu hoặc hai bước tranh chấp | ETag/If-Match hoặc revision nguyên tử, lock khi cần |
| Gửi email/event trước khi commit state | Phát thông tin sai khi DB rollback | Outbox hoặc cơ chế phối hợp bền vững |
| Chỉ ẩn nút ở UI, không kiểm tra server | Caller có thể gọi trực tiếp hành động bị cấm | Authorization và guard tại server |
| Dùng `DELETE` để hoàn tiền/hủy đơn mà không nói rõ ngữ nghĩa | Mơ hồ và dễ xử lý sai side effect | Action hoặc tài nguyên hủy/hoàn tiền riêng |
| Thêm quá nhiều state vận hành vào enum public | Client phụ thuộc chi tiết nội bộ | Tách trạng thái nghiệp vụ và trạng thái xử lý |
| Phát lại event nhưng không dedup | Giao hàng/thu tiền/ghi nhận trùng | event ID, unique key, idempotent consumer |
| Coi `If-Match` trên action URI là ETag của order URI | Dùng sai precondition của HTTP | Dùng PATCH trực tiếp hoặc revision rõ trong contract action |

## 17. Bài tập tình huống

Giả sử API dùng các trạng thái đã mô tả ở mục 2. Hãy trả lời trạng thái tiếp theo, HTTP status hoặc cách thiết kế phù hợp.

**Câu 1.** Một đơn `draft` có một mặt hàng hợp lệ, người chủ đơn gửi request `submit` bằng `If-Match` hiện hành. Các guard thỏa và server commit thành công. Kết quả nên là gì?

**Câu 2.** Một đơn `shipped` được yêu cầu hủy. JSON và quyền người dùng đều hợp lệ, nhưng nghiệp vụ không cho hủy sau bàn giao. Nên phản hồi ra sao?

**Câu 3.** Hai client lấy ETag `"order-rev-7"`. Client A sửa địa chỉ và nhận ETag `"order-rev-8"`. Client B muốn gửi đơn với ETag `"order-rev-7"`. Nên xảy ra điều gì?

**Câu 4.** Server nhận yêu cầu hủy đơn `confirmed`, phải gọi hai hệ thống ngoài và có thể mất một phút. Có nên trả ngay `status: "cancelled"` không?

**Câu 5.** Dịch vụ giao hàng nhận lại event `OrderConfirmed` lần thứ hai vì retry của broker. Điều gì giúp ngăn tạo hai lệnh giao hàng?

**Câu 6.** Đơn đã `delivered` và khách muốn trả hàng. Có nên đổi trực tiếp `order.status` thành `cancelled` để đơn giản hóa không?

**Câu 7.** Đội phát triển muốn công bố trạng thái nội bộ `inventory_lock_retrying` cho ứng dụng mobile để tiện theo dõi. Rủi ro là gì?

### Đáp án gợi ý

1. **Chuyển `draft → submitted`** và phản hồi `200 OK` với representation/ETag mới hoặc `204 No Content` nếu contract không trả body. Cần ghi state và side effect liên quan đúng cơ chế nhất quán.
2. **`409 Conflict`** với mã lỗi ổn định giải thích chuyển bị cấm; không dùng `400` chỉ vì thấy request “không hợp lệ”.
3. **`412 Precondition Failed`** vì ETag đã cũ; client đọc lại resource, kiểm tra nội dung đã đổi rồi mới quyết định gửi lại.
4. **Không.** Cân nhắc tạo `cancellation-request` trả `202 Accepted` và URI theo dõi; order chỉ thành `cancelled` khi điều kiện nghiệp vụ đã hoàn tất.
5. **Dedup/idempotency**, ví dụ lưu `eventId` đã xử lý hoặc khóa duy nhất theo order và loại tác vụ trong cùng transaction tạo lệnh giao.
6. **Không theo mô hình đã chọn.** Tạo return/refund resource với lifecycle riêng để giữ lịch sử giao hàng và quy tắc nghiệp vụ đúng.
7. **Rò rỉ chi tiết vận hành thành hợp đồng public**, khiến client dễ bị phá khi thay engine xử lý hoặc thêm trạng thái. Ưu tiên công bố trạng thái nghiệp vụ ổn định và thông tin tiến độ cần thiết.

## 18. Checklist trước khi phát hành API có vòng đời

- [ ] Mỗi state có **ý nghĩa nghiệp vụ không nhập nhằng**.
- [ ] Sơ đồ và bảng transition liệt kê **đầy đủ cạnh hợp lệ**; những cạnh khác bị từ chối.
- [ ] Mỗi chuyển có actor, guard, side effect và postcondition rõ ràng.
- [ ] URI định danh tài nguyên ổn định; action/subresource chỉ dùng khi có ngữ nghĩa riêng.
- [ ] PATCH/POST, `201`/`200`/`202`/`204` và lỗi `409`/`412`/`428` được dùng nhất quán theo contract.
- [ ] Server kiểm tra phân quyền **theo hành động và tài nguyên**, không chỉ dựa vào UI.
- [ ] Kiểm soát optimistic concurrency hoặc transaction/lock phù hợp với invariant.
- [ ] Retry có idempotency, xử lý được mất response và event trùng.
- [ ] Transition và outbox/audit có ranh giới commit phù hợp; thao tác ngoài hệ thống có kế hoạch bù trừ.
- [ ] Có mô hình state cho công việc bất đồng bộ, không trả thành công nghiệp vụ quá sớm.
- [ ] Các tài nguyên Payment, Shipment, Return có vòng đời riêng khi thực sự cần.
- [ ] Event và public enum được versioning, kiểm thử với consumer cũ.
- [ ] Có test cho cạnh hợp lệ, cạnh cấm, quyền truy cập, cạnh tranh và lỗi mạng.

**Kết luận:** Vòng đời tài nguyên là một **hợp đồng hành vi**: xác định tài nguyên có thể ở trạng thái nào, ai được yêu cầu chuyển sang trạng thái nào, những điều kiện nào phải đúng và phản hồi khi điều kiện không thỏa. Kết hợp state machine với URI rõ nghĩa, HTTP status đúng, kiểm soát concurrency và xử lý side effect tin cậy giúp hệ thống tích hợp tiến hóa mà không đánh đổi tính đúng đắn của nghiệp vụ.
