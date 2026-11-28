# Thiết kế lỗi cho tài nguyên không tồn tại, trùng lặp và sai trạng thái

## 1. Lỗi là một phần của hợp đồng giao tiếp, không phải tình huống phụ

Giả sử ứng dụng bán hàng gọi API quản lý đơn:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

Nếu đơn có tồn tại và người gọi được phép xem, server trả `200 OK` cùng representation. Nhưng nếu đơn không tồn tại, đã bị xóa, thuộc tenant khác, hoặc mã đơn bị sai, client phải được hướng dẫn xử lý **theo đúng ngữ nghĩa từng trường hợp**, chứ không chỉ nhận chuỗi `"Something went wrong"`.

Tương tự, khi người gọi tạo một đơn có mã đã được sử dụng, hoặc yêu cầu hủy một đơn đã giao, API cần phân biệt:

- **Không tồn tại (*not found*)**: tài nguyên mà request hướng đến không có representation hiện tại hoặc server không muốn tiết lộ sự tồn tại của nó.
- **Trùng lặp (*duplicate*)**: một định danh, business key hoặc một operation đã được sử dụng trong phạm vi có quy tắc duy nhất.
- **Sai trạng thái (*invalid state / state conflict*)**: tài nguyên có tồn tại nhưng hành động yêu cầu không được phép theo trạng thái nghiệp vụ hiện tại.

Trong chương **Thiết kế lỗi như một phần của hợp đồng** thuộc module `INTEGRATION_API_FUNDAMENTALS`, mục tiêu là xây dựng một mô hình lỗi giúp các hệ thống tích hợp dự đoán được **status code**, **header**, **body**, **mã lỗi ổn định**, **khả năng retry**, **cách phục hồi** và **tác động nghiệp vụ**. Cách thiết kế này gắn trực tiếp với độ tin cậy, bảo mật, hiệu năng và khả năng tương thích của API.

**Nguyên tắc nền tảng:** HTTP status thể hiện kết quả request ở tầng giao thức; error code và chi tiết lỗi làm rõ loại vấn đề theo hợp đồng ứng dụng. Không nên chỉ trả `200` rồi giấu mọi lỗi trong `{"success":false}`, cũng không nên gom tất cả trường hợp vào `400` hoặc `500`.

## 2. Bản đồ lựa chọn mã trạng thái

Một số mã HTTP rất dễ bị dùng nhầm khi API gặp tài nguyên không tồn tại, dữ liệu trùng hoặc trạng thái không phù hợp.

| HTTP status | Ý nghĩa chính | Tình huống điển hình | Client nên làm gì? |
| --- | --- | --- | --- |
| `400 Bad Request` | Server không thể hoặc không muốn xử lý request vì vấn đề được nhìn nhận là lỗi của request. | URI/query sai cú pháp, JSON hỏng, một điều kiện request không hợp lệ theo contract. | Sửa request; không tự retry y hệt. |
| `401 Unauthorized` | Thiếu credential hợp lệ cho tài nguyên yêu cầu. | Access token không có/hết hiệu lực. | Xử lý cơ chế xác thực theo `WWW-Authenticate`; không coi là not-found. |
| `403 Forbidden` | Server hiểu request nhưng từ chối thực hiện. | Người dùng không được hủy đơn dù đơn tồn tại. | Kiểm tra quyền; không tự thay ID hoặc retry mù quáng. |
| `404 Not Found` | Không có representation hiện tại của target resource hoặc server không muốn tiết lộ nó có tồn tại. | `GET /orders/O-KHONG-CO`; resource ẩn theo chính sách. | Kiểm tra ID, scope, quyền và quy tắc eventual consistency nếu được công bố. |
| `409 Conflict` | Request xung đột với trạng thái hiện tại của target resource. | Trùng business key; hủy đơn đã giao; xung đột nghiệp vụ. | Đọc chi tiết conflict, đối soát/lấy trạng thái mới. |
| `410 Gone` | Tài nguyên không còn tại origin và tình trạng này có khả năng là vĩnh viễn. | Resource đã bị gỡ, server biết và muốn công bố. | Cập nhật tham chiếu; không mặc định sử dụng thay mọi `404`. |
| `412 Precondition Failed` | Một HTTP precondition do client gửi được đánh giá là không thỏa. | `If-Match` lỗi version; `If-None-Match: *` nhưng resource đã có. | Lấy validator/trạng thái mới và quyết định lại. |
| `422 Unprocessable Content` | Media type và cú pháp hiểu được nhưng nội dung chỉ dẫn không thể xử lý theo ngữ nghĩa. | Field có kiểu đúng nhưng giá trị không thỏa business validation. | Sửa dữ liệu theo field errors; không coi là server exception. |
| `428 Precondition Required` | Origin yêu cầu request phải có điều kiện trước khi thực hiện. | API bắt buộc `If-Match` để cập nhật. | Lấy validator rồi gửi request có điều kiện. |
| `429 Too Many Requests` | Vượt chính sách giới hạn số request. | Caller bị rate limit. | Giảm tốc độ; cân nhắc `Retry-After`, backoff và deadline. |
| `500/502/503/504` | Lỗi từ server hoặc thành phần trung gian. | Exception chưa được phân loại, upstream/gateway có vấn đề. | Xử lý lỗi hạ tầng; thận trọng với thao tác có side effect. |

**Không có công thức “mỗi business exception = đúng một HTTP status” áp dụng cho mọi API.** Tuy nhiên, một API cụ thể phải định nghĩa lựa chọn nhất quán, công bố được và có kiểm thử, thay vì để từng endpoint suy diễn tùy ý.

### 2.1. Ưu tiên nguyên nhân thực tế thay vì hình dạng body

Body JSON hợp cú pháp không có nghĩa request hợp lệ về nghiệp vụ. Một mã đơn đúng định dạng nhưng không tồn tại thường dẫn tới `404` khi GET tài nguyên cụ thể; một đơn tồn tại nhưng đã giao nên không thể hủy thường dẫn tới `409`; phiên bản đã cũ khi dùng `If-Match` thường dẫn tới `412`. Những trường hợp này cần phân biệt dù tất cả đều có thể gửi JSON Problem Details.

## 3. Tài nguyên không tồn tại: thiết kế 404 dựa trên target resource

`404 Not Found` nói rằng origin server không tìm thấy representation hiện tại cho **target resource**, hoặc không muốn tiết lộ rằng nó tồn tại. Đây là trạng thái về **tài nguyên request hướng tới**, không phải một nhãn áp dụng cho mọi kết quả “danh sách không có bản ghi”.

### 3.1. GET một tài nguyên cụ thể không tồn tại

```http
GET /v1/orders/ORD-KHONG-CO HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/problem+json
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-72ae

{
  "type": "https://api.shop.example/problems/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404,
  "detail": "Không tìm thấy đơn hàng phù hợp với yêu cầu.",
  "code": "ORDER_NOT_FOUND"
}
```

Trong ví dụ, `code` là **extension riêng của API**. `X-Request-ID` là một quy ước correlation/tracing, **không phải header bắt buộc của HTTP**. `Cache-Control: no-store` là quyết định chính sách minh họa để không lưu response này; RFC HTTP có những quy tắc cho phép cache một số `404` nếu không có chỉ thị ngăn cản.

Không phải mọi `404` phải kèm Problem Details. Với request `HEAD`, response không có content. Gateway hoặc proxy cũng có thể phát `404` với representation khác; client cần kiểm tra status và `Content-Type` trước khi parse.

### 3.2. Collection rỗng không phải resource không tồn tại

```http
GET /v1/orders?status=cancelled HTTP/1.1
Host: api.shop.example
```

Nếu collection `/v1/orders` tồn tại, caller có quyền và không có đơn nào thỏa bộ lọc, response thường dễ dùng là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items": [], "total": 0}
```

Không nên tự đổi sang `404` chỉ vì kết quả lọc rỗng. Một endpoint trả array trực tiếp cũng có thể dùng `200` + `[]`; điều quan trọng là **giữ nguyên schema collection**. Ngược lại, nếu parent resource không tồn tại, chẳng hạn `GET /v1/customers/C-KHONG-CO/orders`, việc trả `404` có thể hợp lý theo mô hình tài nguyên.

### 3.3. Không tìm thấy, bị xóa và 410 Gone

Một tài nguyên có thể chưa từng được tạo, đã xóa mềm, bị gỡ vĩnh viễn hoặc bị ẩn theo chính sách. API có thể lựa chọn:

| Tình huống | Lựa chọn cần cân nhắc | Điều kiện |
| --- | --- | --- |
| ID chưa từng tồn tại hoặc không có representation hiện tại | `404` | Phổ biến cho một resource không tìm thấy. |
| Resource đã bị gỡ, server biết điều đó có khả năng vĩnh viễn và muốn công bố | `410 Gone` | Không bắt buộc áp dụng sau mọi DELETE. |
| Resource vẫn tồn tại nhưng caller không đủ quyền | `403` hoặc `404` | Theo chính sách giảm lộ thông tin. |
| Resource mới tạo nhưng replica đọc chưa thấy | Có thể xuất hiện `404` tạm thời trong một số kiến trúc | Cần tài liệu hóa consistency, read-your-writes hoặc cách tra cứu, không biến mọi `404` thành retry vô hạn. |

Nếu API công bố `410` cho tài nguyên bị xóa vĩnh viễn, cần xác định retention/tombstone và **tránh tiết lộ thông tin** về tài nguyên mà caller không có quyền biết. Không suy rằng `410` luôn bảo đảm dữ liệu đã được xóa khỏi mọi backup hay hệ thống downstream; đó là quyết định lifecycle/retention riêng.

## 4. Không tồn tại theo ngữ cảnh của từng HTTP method

Cùng một resource ID không tồn tại nhưng kết quả hợp lý có thể khác theo **method và hợp đồng**.

| Request | Câu hỏi hợp đồng | Status cần cân nhắc |
| --- | --- | --- |
| `GET /orders/O-X` | Có resource để đọc và quyền truy cập hay không? | `404` nếu không có/không tiết lộ. |
| `PATCH /orders/O-X` | Chỉ cập nhật tài nguyên đã tồn tại? | `404` nếu không tồn tại; `412` nếu precondition không thỏa theo quy tắc. |
| `PUT /orders/O-X` | Cho tạo ở URI client chọn hay chỉ thay thế? | `201` nếu được phép tạo, hoặc từ chối theo contract nếu không được tạo. |
| `DELETE /drafts/D-X` | Khi đã xóa rồi thì API trả gì? | `204` hoặc `404` theo quy tắc rõ ràng; DELETE vẫn idempotent về hiệu ứng dự định. |
| `POST /orders/O-X/cancellations` | Resource cha có tồn tại và có thể hủy không? | `404` nếu cha không tồn tại; `409` nếu cha đã giao/không thể hủy. |

### 4.1. PUT không mặc nhiên là “sửa hoặc tạo bất kỳ thứ gì”

`PUT` có thể tạo tài nguyên tại target URI nếu server cho phép; khi tạo mới thành công, `201 Created` phù hợp. Nhưng API có quyền hạn chế việc tạo mới theo vòng đời nghiệp vụ. Với cập nhật *chỉ khi tồn tại*, có thể yêu cầu client dùng precondition `If-Match: *` khi phù hợp; nếu target resource không có representation hiện tại, điều kiện không thỏa thường dẫn tới `412 Precondition Failed` theo HTTP. Cần phân biệt xử lý precondition với trường hợp API không hỗ trợ operation hoặc caller không có quyền.

### 4.2. DELETE idempotent không có nghĩa response lặp phải giống nhau

`DELETE /v1/drafts/D-19` lần đầu trả `204 No Content`, lần sau có thể trả `404 Not Found` vì bản nháp đã bị xóa. Hiệu ứng dự định “không còn bản nháp ở URI đó” vẫn tương đương. Không tạo một logic ngầm gửi email hoàn tiền mới mỗi lần DELETE được lặp lại; các side effect nghiệp vụ liên quan vẫn phải được bảo vệ.

## 5. Trùng lặp: cùng một từ nhưng có nhiều nguyên nhân

“Duplicate” không phải một loại lỗi duy nhất. Hãy phân biệt:

1. **Trùng resource ID**: client muốn tạo tài nguyên tại URI đã có representation.
2. **Trùng business key**: cùng mã đơn đối tác, số chứng từ, username hoặc external reference trong phạm vi duy nhất.
3. **Trùng request do retry**: cùng một business operation được gửi lại vì response trước bị mất.
4. **Trùng sự kiện**: event broker/webhook gửi cùng `eventId` nhiều lần, có thể ngoài giao thức HTTP ban đầu.
5. **Trùng dữ liệu theo quy tắc nghiệp vụ**: tên trùng, email trùng hay sản phẩm trùng; không phải lúc nào cũng là duplicate cần từ chối.

| Nguyên nhân | Có nên trả 409? | Hướng xử lý quan trọng |
| --- | --- | --- |
| Business key bị resource khác chiếm | Thường `409 Conflict` | Công bố scope/uniqueness và cách giải quyết. |
| Create-only PUT với `If-None-Match: *`, target đã tồn tại | `412 Precondition Failed` | Đây là **HTTP precondition thất bại**, không cần ép thành `409`. |
| POST retry cùng idempotency key và cùng payload, operation đã hoàn tất | Không mặc định là lỗi | Có thể trả lại kết quả đã lưu theo contract, không tạo resource thứ hai. |
| POST cùng idempotency key nhưng payload khác | Thường một lỗi conflict theo contract | Không âm thầm coi hai request là giống nhau. |
| Hai event có cùng ID được giao lại | Không nhất thiết có HTTP response mới | Consumer event deduplicate theo scope và cơ chế lưu trữ. |
| Hai người cùng tên nhưng khác ID | Không nhất thiết trùng | Không nên unique hóa trường không phải khóa duy nhất. |

**Quan trọng:** `409` gắn với **xung đột trạng thái hiện tại**, không phải một quy tắc kỹ thuật “database báo unique violation thì chắc chắn là `409`”. Tầng API phải hiểu unique constraint nào bị vi phạm, đó có phải lỗi dữ liệu nghiệp vụ có thể công bố hay là lỗi vận hành cần xử lý khác.

## 6. Ví dụ tạo tài nguyên bị trùng business key

Giả sử đối tác A tạo đơn có `externalOrderId` duy nhất **trong phạm vi đối tác**.

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "WEB-1042",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
```

Nếu đối tác A đã có một đơn dùng `WEB-1042` và request này không phải replay được nhận diện bởi cơ chế idempotency, server có thể trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-9b18

{
  "type": "https://api.shop.example/problems/external-order-id-conflict",
  "title": "Mã đơn hàng đối tác đã được sử dụng",
  "status": 409,
  "detail": "Mã đơn không thể được sử dụng để tạo thêm tài nguyên.",
  "code": "EXTERNAL_ORDER_ID_CONFLICT",
  "field": "externalOrderId"
}
```

`field` là extension ví dụ, không thuộc nhóm trường chuẩn của RFC 9457. Không tự đưa ID thật, tên khách hàng hoặc thông tin nhạy cảm của tài nguyên gây xung đột vào response nếu caller chưa có quyền.

### 6.1. Scope duy nhất có thể là composite key

Hai đối tác có thể cùng sử dụng mã `WEB-1042` nhưng **không cùng đơn**:

```text
(partner-a, WEB-1042) -> ORD-A-91
(partner-b, WEB-1042) -> ORD-B-12
```

Ràng buộc có thể là:

```sql
CREATE TABLE orders (
  id                 VARCHAR(80) PRIMARY KEY,
  partner_id         VARCHAR(80) NOT NULL,
  external_order_id  VARCHAR(120) NOT NULL,
  status             VARCHAR(32) NOT NULL,
  version            BIGINT NOT NULL,
  UNIQUE (partner_id, external_order_id)
);
```

`partner_id` phải được xác định từ danh tính/ủy quyền đáng tin cậy hoặc ràng buộc với path đã được kiểm tra quyền, không chỉ tin một field `partnerId` do caller tự gửi. Quy tắc uniqueness cần áp dụng **trong storage/transaction** để tránh hai request đồng thời cùng vượt qua bước kiểm tra ứng dụng.

### 6.2. Trùng trong phạm vi tenant khác không phải lỗi của caller hiện tại

Nếu một global unique constraint sai vô tình chặn đối tác B tạo mã mà đối tác A đã dùng, đó là **lỗi mô hình dữ liệu hoặc hợp đồng**, không thể chữa bằng việc lộ cho B biết mã của A. Khi thay scope uniqueness, cần xem xét migration, dữ liệu cũ, cache key và quyền truy cập.

## 7. Trùng resource ID và create-only bằng HTTP precondition

Nếu client được quyền chọn ID, API có thể công bố:

```http
PUT /v1/partners/partner-a/orders/WEB-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
If-None-Match: *
Content-Type: application/json

{"items":[{"sku":"SKU-01","quantity":2}]}
```

`If-None-Match: *` diễn đạt ý định **chỉ ghi khi target resource chưa có representation hiện tại**, theo các quy tắc đánh giá precondition của HTTP. Nếu tài nguyên đã tồn tại:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/resource-already-exists",
  "title": "Tài nguyên đã tồn tại tại URI được chọn",
  "status": 412,
  "code": "CREATE_PRECONDITION_FAILED"
}
```

Nếu resource chưa tồn tại, request hợp lệ, đủ quyền và server cho phép tạo bằng PUT, kết quả tạo mới thành công thường là `201 Created`. Đây là cách phân biệt **đụng ID theo điều kiện HTTP** với trùng business key được server phát hiện khi POST.

**Không thay `412` thành `409` chỉ vì đều “trông như trùng”**, nếu API đã cam kết xử lý `If-None-Match` theo ngữ nghĩa chuẩn. Đồng thời không coi precondition là cơ chế bảo mật: client vẫn cần quyền đối với namespace và tài nguyên.

### 7.1. Không dùng If-None-Match: * tùy tiện trên POST collection

Một lỗi thiết kế là gắn `If-None-Match: *` vào `POST /v1/orders` với suy nghĩ “chỉ tạo đơn khi externalOrderId chưa trùng”. Precondition này được đánh giá đối với **target resource của request** — ở đây là collection `/v1/orders` — chứ không tự động kiểm tra từng `externalOrderId` trong JSON. Muốn chống trùng business key trong POST, cần **quy tắc application-level cùng unique constraint/idempotency**.

## 8. Trùng do retry không nhất thiết là lỗi

Client gửi `POST /orders`, server commit thành công và phát `201`, nhưng response bị mất. Client chỉ nhìn thấy **network timeout**, không biết order đã được tạo.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Orders API
    participant D as Database
    C->>A: POST /orders + Idempotency-Key K
    A->>D: Ghi operation K và tạo ORD-1042
    D-->>A: Commit thành công
    A--xC: 201 + Location bị mất
    Note over C: Chỉ thấy timeout
    C->>A: POST /orders + cùng K, cùng payload
    A->>D: Tìm operation K đã lưu
    D-->>A: K -> ORD-1042
    A-->>C: Kết quả retry theo contract, không tạo đơn mới
```

Nếu provider hỗ trợ idempotency ở lớp ứng dụng:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Idempotency-Key: tenant-a-create-order-1042
Content-Type: application/json

{"externalOrderId":"WEB-1042","items":[{"sku":"SKU-01","quantity":2}]}
```

Provider có thể trả lại status/body của kết quả tạo đã được lưu hoặc một response tương đương được công bố; không được coi mọi request gửi lại là “một duplicate order phải báo `409`” nếu cùng một business operation có cơ chế replay hợp lệ.

### 8.1. Những quy tắc idempotency phải viết rõ

| Quy tắc | Câu hỏi cần quyết định |
| --- | --- |
| Phạm vi key | Duy nhất theo tenant, endpoint, loại operation, toàn tài khoản hay toàn hệ thống? |
| Tính nhất quán payload | Cùng key nhưng khác body, headers nghiệp vụ hoặc resource target có bị từ chối? |
| Thời hạn lưu | Sau bao lâu key hết hiệu lực? Request retry sau TTL được hiểu thế nào? |
| Trạng thái đang xử lý | Hai request đồng thời cùng key có thể nhận kết quả in-progress hoặc conflict riêng không? |
| Kết quả replay | Trả lại cùng status, `Location`, body/operation ID hay một response được quy định khác? |
| Side effect downstream | Có cơ chế chống nhân đôi giữ hàng, gửi email, capture thanh toán hoặc event không? |

`Idempotency-Key` **không phải phép màu**: server phải lưu liên hệ giữa key, payload fingerprint, operation và kết quả đủ bền vững, có xử lý cạnh tranh đồng thời. Key hợp lệ nhưng payload khác không nên nhận lại kết quả của payload cũ như thể caller đã thực hiện yêu cầu mới.

### 8.2. Trùng business key không tự chứng minh request đầu đã thành công

Sau một POST timeout, nếu client thử lại và nhận `409 EXTERNAL_ORDER_ID_CONFLICT`, vẫn có hai khả năng:

- Chính request trước của client đã tạo order nhưng response bị mất.
- Một operation khác, actor khác hoặc dữ liệu cũ đã chiếm business key.

**Không tự chuyển `409` thành “thành công”** khi chưa kiểm tra operation ID, idempotency key hoặc tra cứu resource theo quyền thích hợp và so sánh các thuộc tính quan trọng. Đây là khác biệt giữa **collision** và **recognized replay**.

## 9. Sai trạng thái: tài nguyên tồn tại nhưng hành động không hợp lệ

Một đơn hàng có vòng đời được định nghĩa:

```mermaid
stateDiagram-v2
    [*] --> created
    created --> confirmed: Xác nhận
    confirmed --> shipped: Bàn giao vận chuyển
    shipped --> delivered: Giao thành công
    created --> cancelled: Hủy trước xác nhận
    confirmed --> cancelled: Hủy trước giao
    delivered --> [*]
    cancelled --> [*]
```

Theo **quy tắc minh họa**, đơn có thể hủy ở `created` hoặc `confirmed` nhưng không được hủy sau `shipped` hay `delivered`. Khi caller yêu cầu hủy đơn đã giao:

```http
POST /v1/orders/ORD-1042/cancellations HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cancel-ORD-1042-1

{"reason":"customer_request"}
```

Nếu resource có tồn tại và caller có quyền nhưng trạng thái hiện tại là `delivered`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Trạng thái đơn hàng không cho phép hủy",
  "status": 409,
  "detail": "Không thể hủy đơn hàng đã được giao.",
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "delivered",
  "allowedStates": ["created", "confirmed"]
}
```

`currentState` và `allowedStates` là **extensions do API định nghĩa**. Chỉ trả các trường này nếu caller được quyền biết; API có thể bỏ hoặc giảm chi tiết để tránh lộ thông tin. Client nên dùng `code` hoặc problem `type` làm căn cứ xử lý máy, **không parse chuỗi** `detail` để suy trạng thái.

### 9.1. Không nhầm 409 với 404 hoặc 422

- `404`: không có/không tiết lộ đơn hàng để thao tác.
- `409`: đơn có tồn tại, nhưng **trạng thái hiện tại** xung đột với yêu cầu hủy.
- `422`: nội dung request hiểu được nhưng chỉ dẫn không thể xử lý theo semantic validation; ví dụ `reason` chỉ nhận một tập giá trị hợp lệ mà client gửi giá trị không được hỗ trợ.

Trong một API cụ thể, một số lỗi quy tắc nghiệp vụ có thể được mô hình hóa theo `422` thay vì `409`; quan trọng là **phân biệt “payload tự nó không hợp lệ” với “payload hợp lệ nhưng không áp dụng được ở trạng thái hiện tại”**, đồng thời giữ chính sách nhất quán và được tài liệu hóa.

### 9.2. State machine là một phần của contract

Nếu API quy định có thể hủy ở `created` và `confirmed`, cần giải thích:

- Trạng thái nào là cuối và không thể quay lại?
- Ai được phép thực hiện mỗi transition?
- Operation có đồng bộ hay tạo job bất đồng bộ?
- Khi hai transition đến cùng lúc, transition nào có quyền thắng?
- Caller nhận `200`/`201`/`202`/`204` khi thành công, và mã gì khi operation bị từ chối?
- Nếu cancellation đã thực hiện, cùng yêu cầu hủy gửi lại là **recognized retry** hay operation mới sai trạng thái?

Không nên chỉ công bố một danh sách enum `status` mà bỏ qua các cạnh chuyển trạng thái và điều kiện đi kèm.

## 10. Sai trạng thái với thao tác cập nhật: 409 và 412 khác nhau

Một nguyên nhân conflict khác là **cập nhật đồng thời**, không nhất thiết vì state machine.

Client A đọc đơn và nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{"id":"ORD-1042","status":"confirmed","shippingNote":"Giao sáng"}
```

Client A muốn sửa ghi chú, gửi precondition:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"shippingNote":"Giao sau 18:00"}
```

Trong lúc đó client B đã cập nhật representation, nên ETag hiện tại là `"order-v8"`. Khi `If-Match` không thỏa, `412 Precondition Failed` phù hợp:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/stale-resource-version",
  "title": "Tài nguyên đã thay đổi sau lần đọc trước",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION"
}
```

Ở đây request bị chặn do **HTTP precondition**, không phải do ghi chú giao hàng tự nó bị cấm.

### 10.1. Nếu không có If-Match?

Nếu request không mang precondition nhưng nghiệp vụ phát hiện xung đột phiên bản hoặc trạng thái, API có thể chọn `409 Conflict` theo contract. Một API bắt buộc cập nhật có điều kiện có thể trả `428 Precondition Required` khi client bỏ `If-Match`, rồi `412` khi client gửi một validator đã cũ.

Không được tự động retry bằng cách đọc ETag mới rồi gửi lại **cùng thay đổi** mà bỏ qua ý định người dùng. Khi trạng thái đã đổi, phép ghi có thể không còn hợp lệ; client cần hiển thị xung đột, so sánh dữ liệu hoặc yêu cầu người dùng quyết định.

### 10.2. ETag là validator, không phải số phiên bản tùy ý

Đừng dựa vào việc tách `order-v8` thành số 8 nếu API không công bố thuật toán ETag. Client nên dùng validator như **opaque value** và gửi lại nguyên vẹn trong `If-Match`. Với update dựa trên so sánh mạnh, cần strong ETag phù hợp; weak validator không thỏa strong comparison của `If-Match` theo quy tắc HTTP.

## 11. Tránh race condition: kiểm tra và cập nhật phải nguyên tử

Một handler thường viết sai:

```text
1. SELECT order WHERE id = ORD-1042
2. Nếu state = confirmed thì cho phép hủy
3. UPDATE state = cancelled
4. Gửi event OrderCancelled
```

Giữa bước 2 và 3, một request khác có thể chuyển đơn từ `confirmed` sang `shipped`. Nếu bước 3 không kiểm tra điều kiện đồng thời, API có thể hủy một đơn đã giao cho bên vận chuyển dù đã trả lời “trạng thái hợp lệ” trước đó.

### 11.1. Conditional update theo trạng thái/phiên bản

Một mẫu SQL minh họa:

```sql
UPDATE orders
SET status = 'cancelled',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status IN ('created', 'confirmed')
  AND version = :expected_version;
```

Khi có **0 row** bị cập nhật, API cần kiểm tra một cách an toàn:

- Không có resource nào thuộc phạm vi đã được cấp quyền?
- Resource tồn tại nhưng đã đổi version?
- Resource tồn tại nhưng state không còn cho phép hủy?

Kết quả sẽ ảnh hưởng chọn `404`/`412`/`409` theo hợp đồng. Đừng khẳng định một nguyên nhân chỉ từ `0 rows` nếu query có nhiều điều kiện.

Để điều phối side effect như phát event, có thể dùng **transactional outbox** với việc lưu thay đổi resource trong cùng transaction. Worker xuất event có thể giao lặp; consumer vẫn cần xử lý idempotent. Việc gửi email/hoàn tiền hai lần khi retry là lỗi nghiệp vụ đáng quan tâm hơn cả việc API trả hai JSON giống nhau.

### 11.2. Trùng ID dưới concurrent create

Hai request `POST /orders` cùng `(tenant, externalOrderId)` có thể **đều vượt qua** kiểm tra `SELECT` trước khi insert. Phải có `UNIQUE(tenant_id, external_order_id)` hoặc bảo đảm tương đương ở storage. Sau đó ánh xạ **ràng buộc đúng đã vi phạm** sang problem code đã công bố; không in nguyên message SQL hoặc tên constraint trong body.

### 11.3. Không thay nguyên tử bằng cách tăng số lần retry

Retry chỉ làm tăng xác suất gặp race nếu xử lý không nguyên tử. Cần transaction, isolation/locking/compare-and-swap hoặc unique constraint phù hợp; xử lý retry là **lớp bổ sung** phục vụ lỗi mạng và tính sẵn sàng, không phải giải pháp thay integrity constraint.

## 12. Problem Details: một dạng lỗi có cấu trúc để thống nhất contract

[RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) định nghĩa một biểu diễn vấn đề có thể dùng với media type `application/problem+json`.

### 12.1. Các member chuẩn

| Member | Ý nghĩa | Có phải bắt buộc theo RFC? |
| --- | --- | --- |
| `type` | URI định danh loại vấn đề; nếu vắng, default là `about:blank`. | Không bắt buộc về mặt hiện diện. |
| `title` | Tóm tắt ngắn dễ đọc của loại vấn đề. | Không bắt buộc về mặt hiện diện. |
| `status` | HTTP status code nhằm mục đích tham chiếu trong body. | Không bắt buộc về mặt hiện diện; nên khớp HTTP status thực. |
| `detail` | Giải thích riêng cho lần phát sinh vấn đề. | Không bắt buộc về mặt hiện diện. |
| `instance` | URI reference nhận diện trường hợp xảy ra vấn đề. | Không bắt buộc về mặt hiện diện. |

`type` có thể là một URI tài liệu ổn định, không bắt buộc endpoint đó hoạt động như API. `instance` không tự động là link có thể gọi GET. Với `about:blank`, `title` thường tương ứng với mô tả chuẩn của HTTP status. Trường `code`, `field`, `currentState`, `retryable` trong các ví dụ **là extension do API định nghĩa**.

### 12.2. Một envelope lỗi nhất quán, không ép status giống nhau

```json
{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Trạng thái đơn hàng không cho phép thao tác",
  "status": 409,
  "detail": "Đơn hàng đã chuyển sang trạng thái delivered.",
  "instance": "/v1/operations/OP-718",
  "code": "ORDER_NOT_CANCELLABLE"
}
```

Body có cùng *format* Problem Details với `404`, `412` hoặc `422`, nhưng **không có nghĩa** mọi lỗi phải trả chung một HTTP status. Chính status và `type`/`code` giúp client xác định nhánh xử lý.

Không viết code phía client:

```javascript
if (problem.detail.includes("đã giao")) {
  // Dễ vỡ vì câu chữ có thể thay đổi hoặc được dịch.
}
```

Thay vào đó, dùng problem `type` hoặc mã mở rộng đã được cam kết:

```javascript
if (problem.code === "ORDER_NOT_CANCELLABLE") {
  // Hiển thị UI phù hợp, không retry vô hạn.
}
```

### 12.3. Mã lỗi ổn định có vòng đời riêng

Một error catalog nên ghi:

| Error code | HTTP | Nhóm | Có nên tự retry? | Cách phục hồi |
| --- | --- | --- | --- | --- |
| `ORDER_NOT_FOUND` | `404` | Not found | Thường không | Kiểm tra ID, quyền, resource lifecycle. |
| `EXTERNAL_ORDER_ID_CONFLICT` | `409` | Duplicate | Không nguyên request | Tra cứu/đối soát, chọn ID hợp lệ khác. |
| `ORDER_NOT_CANCELLABLE` | `409` | Wrong state | Không | Lấy trạng thái mới, đưa ra hành động khác. |
| `STALE_RESOURCE_VERSION` | `412` | Precondition | Không nguyên request | Re-fetch, so sánh và quyết định cập nhật. |
| `PRECONDITION_REQUIRED` | `428` | Precondition missing | Không nguyên request | Đọc validator và thêm header cần thiết. |
| `INVALID_ORDER_DATA` | `422` | Validation | Không nguyên request | Sửa field theo schema. |

Quy tắc “retryable” chỉ là **gợi ý nghiệp vụ** và phải xét method, idempotency, deadline, lỗi mạng, phiên bản tài nguyên và trạng thái hiện tại. Không nên bổ sung `"retryable": true` vào mọi `409` với kỳ vọng client cứ thử lại.

## 13. Quy tắc chọn lỗi khi có nhiều nguyên nhân cùng lúc

Một request có thể đồng thời chứa sai dữ liệu, thiếu quyền và trùng business key. Server không nên tiết lộ dữ liệu nhạy cảm trước khi giải quyết quyền, và cũng không nên có thứ tự kiểm tra ngẫu nhiên khiến consumer không dự đoán được response.

Quy trình đánh giá ở mức khái niệm:

```mermaid
flowchart TD
    A["Request đến API"] --> B["Parse/giao thức có hợp lệ?"]
    B -->|Không| E400["400 / 415 / lỗi thích hợp"]
    B -->|Có| C["Xác thực caller"]
    C -->|Không| E401["401 + challenge phù hợp"]
    C -->|Có| D["Kiểm tra quyền truy cập namespace/resource"]
    D -->|Không| EAUTH["403 hoặc 404 theo chính sách"]
    D -->|Có| E["Xác định target và operation"]
    E -->|Không có resource cần tồn tại| E404["404 / 410 nếu phù hợp"]
    E -->|Có| F["Đánh giá HTTP preconditions"]
    F -->|Không thỏa| E412["412 / 428 nếu thiếu điều kiện bắt buộc"]
    F -->|Thỏa| G["Validate dữ liệu và nghiệp vụ"]
    G -->|Invalid input| E422["400 / 422 theo contract"]
    G -->|Trùng hoặc sai trạng thái| E409["409 với code cụ thể"]
    G -->|Hợp lệ| H["Thực hiện transaction atomically"]
    H --> I["2xx hoặc lỗi được phân loại"]
```

**Đây là sơ đồ giáo dục, không phải thứ tự HTTP bắt buộc trong mọi request.** Theo quy tắc HTTP, việc đánh giá preconditions xảy ra ở những điều kiện nhất định sau các kiểm tra thông thường; request có thể bị từ chối vì quyền, dữ liệu không hợp lệ hoặc lỗi khác trước khi đánh giá `If-Match`. Thứ tự thực tế phải đảm bảo **không lộ thông tin, không ghi side effect trước khi các điều kiện được kiểm tra, và xử lý các race một cách nguyên tử**.

### 13.1. Khi tài nguyên vừa không tồn tại vừa không có quyền

Để tránh **ID enumeration**, API có thể trả `404` cả khi resource tồn tại nhưng caller không được phép xem. Trường hợp này không nên trả một body kiểu:

```json
{
  "code": "ORDER_EXISTS_BUT_BELONGS_TO_ANOTHER_TENANT"
}
```

Vì nó tiết lộ thông tin mà policy cố bảo vệ. Có thể dùng cùng error code/mô tả không tiết lộ cho nhiều nguyên nhân. Backend log vẫn có thể phân biệt nội bộ, với quyền truy cập log được kiểm soát.

### 13.2. 404 và 409 có thể bị ảnh hưởng bởi eventual consistency

Nếu API tạo resource thành công qua write service nhưng GET từ read replica chưa thấy ngay, caller có thể tạm nhận `404`. Cần công bố **read-your-writes consistency**, operation-status lookup hoặc hướng dẫn retry giới hạn nếu hệ thống không bảo đảm đọc ngay.

Không trả một `409` mơ hồ chỉ vì dữ liệu chưa đồng bộ; cũng không yêu cầu consumer retry mọi `404`. Chính sách consistency phải theo từng endpoint và use case.

## 14. Bảo mật lỗi: không lộ dữ liệu qua response

Thiết kế body lỗi là một phần của threat model.

| Rủi ro | Ví dụ sai | Hướng xử lý |
| --- | --- | --- |
| **Lộ sự tồn tại tài nguyên** | `404`/`403` có nội dung khác nhau để lộ tenant khác sở hữu ID. | Chính sách che giấu nhất quán khi cần. |
| **Lộ dữ liệu trùng** | `409` trả email/số tài khoản của owner hiện tại. | Chỉ nói conflict mà caller được phép biết. |
| **Lộ trạng thái nghiệp vụ** | Người lạ biết đơn có `delivered`/`paid` qua lỗi `409`. | Authorize trước khi trả chi tiết trạng thái. |
| **Lộ nội bộ triển khai** | Trả SQL exception, tên bảng hoặc stack trace trong `detail`. | Mapping lỗi thành loại công khai; chi tiết nội bộ vào log bảo mật. |
| **Phản chiếu input nguy hiểm** | `detail` nhúng raw payload vào HTML hoặc log không escape. | Giới hạn/encode theo ngữ cảnh và tránh lặp dữ liệu nhạy cảm. |
| **Cache chéo người dùng** | Shared cache giữ Problem Details có dữ liệu theo tenant. | Định nghĩa `Cache-Control`, `Vary` và cache policy phù hợp. |
| **Timing leak** | Kiểm tra “resource có tồn tại” nhanh/chậm khác hẳn với “không có quyền”. | Đánh giá rủi ro đo đạc/timing; không hứa xóa mọi side channel nếu không có cơ chế thực tế. |

`401 Unauthorized` và `403 Forbidden` cũng không thể thay thế nhau: `401` liên quan credential/challenge (thường phải có `WWW-Authenticate` theo ngữ nghĩa HTTP), còn `403` diễn đạt từ chối dù server hiểu request. Một API có thể dùng `404` để giấu existence khi cần. Không dùng `409` để tiết lộ chi tiết tài nguyên chưa được phân quyền.

## 15. Retry, backoff và khi nào “lỗi” có thể được phục hồi

Một số error code là lời nhắc **sửa request**, không phải dấu hiệu thử lại ngay.

| Tình huống quan sát | Có HTTP response? | Hướng phục hồi |
| --- | --- | --- |
| `404 ORDER_NOT_FOUND` cho ID ổn định không tồn tại | Có | Kiểm tra URI, scope; không retry vô hạn. |
| `409 EXTERNAL_ORDER_ID_CONFLICT` | Có | Đối soát resource đã tồn tại hoặc chọn business key khác. |
| `409 ORDER_NOT_CANCELLABLE` | Có | Lấy trạng thái mới và chọn workflow thích hợp. |
| `412 STALE_RESOURCE_VERSION` | Có | GET mới, so sánh và quyết định lại, không tự overwrite. |
| `428 PRECONDITION_REQUIRED` | Có | Lấy validator và gửi request đủ điều kiện. |
| `422 INVALID_ORDER_DATA` | Có | Sửa dữ liệu theo contract. |
| `429 Too Many Requests` | Có | Giảm tốc độ, backoff và xét `Retry-After`. |
| `503 Service Unavailable` | Có | Có thể retry **theo method/idempotency**, dùng deadline/jitter. |
| `504 Gateway Timeout` | Có, từ gateway | Upstream có thể đã thực hiện request; tra cứu/đối soát. |
| Network timeout, DNS/TCP/TLS lỗi | Có thể **không có HTTP response** | Không suy server chưa xử lý; đặc biệt cảnh giác với POST/payment. |

**Không nên coi HTTP `409` là “temporary server error” trong mọi trường hợp.** Nếu đã có resource với ID cần tạo, cứ retry giống hệt chỉ tạo thêm tải. Nếu đơn đã giao, hủy lại 100 lần không biến đơn thành chưa giao.

### 15.1. Retry POST sau timeout phải kiểm tra idempotency

Khi POST có side effect (tạo đơn, thanh toán, hoàn tiền), client không nên gửi lại chỉ vì không nhận được response. Nếu contract hỗ trợ `Idempotency-Key`, dùng lại **cùng key cho cùng business operation và payload đã định nghĩa**, tra cứu operation ID và bảo đảm key còn trong thời hạn. Nếu không có idempotency, cần tham chiếu nghiệp vụ/đối soát trước khi gửi một thao tác mới.

### 15.2. Dùng Retry-After đúng nghĩa

`Retry-After` có thể là số giây hoặc HTTP-date theo ngữ nghĩa HTTP và thường hữu ích với `429` hoặc `503`. Header không tự chứng minh thao tác kế tiếp chắc chắn thành công, cũng không biến một `409` do sai trạng thái thành lỗi có thể retry. Client cần **giới hạn số lần**, **deadline**, **backoff**, **jitter**, và quy tắc idempotency nếu operation không safe.

## 16. Hợp đồng lỗi theo từng operation

Một API nên xây bảng tình huống cho từng endpoint, thay vì chỉ liệt kê chung `400/500`.

| Operation | Case | HTTP | Body/code minh họa |
| --- | --- | --- | --- |
| `GET /orders/{id}` | Tìm thấy và có quyền | `200` | JSON Order. |
| `GET /orders/{id}` | Không tìm thấy/không tiết lộ | `404` | `ORDER_NOT_FOUND`. |
| `GET /orders?status=x` | Không có item, query hợp lệ | `200` | `{"items":[]}`. |
| `POST /orders` | Tạo mới thành công | `201` | ID/`Location`. |
| `POST /orders` | Business key trùng với tài nguyên khác | `409` | `EXTERNAL_ORDER_ID_CONFLICT`. |
| `POST /orders` | Retry được nhận diện, cùng idempotency key | Theo contract replay | Không tạo đơn thứ hai. |
| `PUT /orders/{id}` + `If-None-Match: *` | Resource đã tồn tại | `412` | `CREATE_PRECONDITION_FAILED`. |
| `PATCH /orders/{id}` + `If-Match` | Version đã cũ | `412` | `STALE_RESOURCE_VERSION`. |
| `PATCH /orders/{id}` (bắt buộc precondition) | Thiếu `If-Match` | `428` khi contract áp dụng | `PRECONDITION_REQUIRED`. |
| `POST /orders/{id}/cancellations` | Đơn có thể hủy và đã hủy thành công | `200/201/204` tùy mô hình resource | Response theo contract cụ thể. |
| `POST /orders/{id}/cancellations` | Đơn đã giao, không hủy được | `409` | `ORDER_NOT_CANCELLABLE`. |
| `DELETE /drafts/{id}` | Đã xóa trước đó | `204` hoặc `404` theo contract | Không làm side effect xóa lặp. |

Đừng “trang trí” tài liệu bằng mọi status có thể tồn tại mà không chỉ ra **điều kiện phát sinh, code và hành vi phục hồi**. Với lỗi từ gateway, mô tả phương án client fallback khi HTML/plain text thay vì Problem Details được trả về.

## 17. Tài liệu hóa trong OpenAPI 3.1

Ví dụ rút gọn dưới đây mô tả ba loại lỗi trong một API đơn hàng. Đây là **đặc tả minh họa**; bản production cần thêm request schema đầy đủ, auth policy, quota và những trường hợp khác.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    post:
      summary: Tạo đơn hàng
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, items]
              properties:
                externalOrderId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Tạo thành công
          headers:
            Location:
              schema:
                type: string
        "409":
          description: Business key xung đột
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
  /orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Đọc chi tiết đơn hàng
      responses:
        "200":
          description: Đơn tồn tại
        "404":
          description: Không tìm thấy hoặc không được tiết lộ
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
    patch:
      summary: Cập nhật đơn có kiểm soát phiên bản
      parameters:
        - name: If-Match
          in: header
          required: true
          schema:
            type: string
          description: Strong validator của representation đã đọc
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
      responses:
        "204":
          description: Cập nhật thành công, không trả body
        "404":
          description: Đơn không tồn tại
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "409":
          description: Trạng thái đơn không cho phép thay đổi
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "412":
          description: If-Match không thỏa
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "428":
          description: API yêu cầu precondition nhưng request thiếu
components:
  schemas:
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
        instance:
          type: string
          format: uri-reference
        code:
          type: string
```

### 17.1. Schema lỗi cần giữ sự khác biệt trong semantics

`Problem` được tái sử dụng cho `404`, `409`, `412`, nhưng:

- HTTP status thực tế **khác nhau** theo trường hợp.
- `type`/`code` khác nhau để consumer chọn hành vi.
- `detail` có thể bản địa hóa, không phải khóa logic.
- `currentState`, `invalidParams` là extension có điều kiện, phải được tài liệu hóa nếu dùng.
- `Location` và resource IDs ở success response phải được công bố nếu client cần tra cứu sau retry.

Trong một API thực, `If-Match` được mô tả là bắt buộc cho PATCH trong OpenAPI ví dụ; một số server vẫn có thể nhận request không header và trả `428`, nhưng **không có nghĩa việc khai báo `required: true` tự thực thi được server policy**. Cần kiểm thử server và gateway.

## 18. Xử lý lỗi phía client: phân nhánh theo status và code

Một client HTTP không nên parse body lỗi mù quáng. Response `204` không có body; `404` từ gateway có thể là HTML; một lỗi mạng có thể **không có Response object**.

Ví dụ JavaScript minh họa:

```javascript
async function updateOrderNote(url, note, etag, token) {
  let response;
  try {
    response = await fetch(url, {
      method: "PATCH",
      headers: {
        "Authorization": "Bearer " + token,
        "If-Match": etag,
        "Content-Type": "application/merge-patch+json",
        "Accept": "application/json, application/problem+json"
      },
      body: JSON.stringify({ shippingNote: note })
    });
  } catch (cause) {
    // DNS/TLS/timeout/network: có thể không có HTTP response.
    throw new Error("Không nhận được HTTP response", { cause });
  }

  if (response.ok) {
    // 204: thành công, không cố parse JSON.
    if (response.status === 204) return { kind: "updated" };
    return { kind: "updated", status: response.status };
  }

  const type = (response.headers.get("Content-Type") || "").toLowerCase();
  let problem = null;
  if (type.includes("application/problem+json")) {
    try {
      problem = await response.json();
    } catch {
      // Response hỏng hoặc không đúng schema: vẫn giữ HTTP status.
    }
  }

  const code = problem && typeof problem.code === "string"
    ? problem.code
    : null;

  if (response.status === 404) {
    return { kind: "not-found" };
  }
  if (response.status === 412 && code === "STALE_RESOURCE_VERSION") {
    return { kind: "reload-and-review" };
  }
  if (response.status === 409 && code === "ORDER_NOT_CANCELLABLE") {
    return { kind: "wrong-state" };
  }
  return { kind: "http-error", status: response.status, code };
}
```

Đoạn này chỉ minh họa cách **phân nhánh status + code**; chưa phải client production. Cần thêm AbortSignal/timeout, giới hạn dung lượng body, xác minh schema, tracing, không ghi token vào log, retry có kiểm soát và xử lý thêm `401`/`403`/`429`/`503` khi thích hợp. Mẫu `ORDER_NOT_CANCELLABLE` không thực sự là lỗi thường gặp của việc đổi ghi chú; nó được đưa vào để minh họa cách client xử lý một loại conflict từ cùng hệ thống. Với operation thực tế, hãy chỉ xử lý những code được endpoint đó công bố.

**Một nguyên tắc quan trọng:** JavaScript `fetch` vẫn trả đối tượng Response khi HTTP server phản hồi `404` hoặc `409`; nó không tự throw cho status `4xx/5xx`. Ngược lại, timeout hoặc lỗi TLS có thể làm promise reject mà không mang HTTP status.

## 19. Kiểm thử hợp đồng lỗi và các trường hợp cạnh tranh

| Test case | Đầu vào/điều kiện | Kỳ vọng |
| --- | --- | --- |
| GET ID không tồn tại | Resource không có, caller hợp lệ | `404` và error code đúng, không lộ nội bộ. |
| GET collection rỗng | Collection hợp lệ nhưng không có kết quả | `200` + collection rỗng, không đổi thành `404`. |
| GET resource tenant khác | Caller không có quyền | Không rò dữ liệu/sự tồn tại theo policy `403`/`404`. |
| Create duplicate business key | Cùng `(tenant, externalOrderId)` cho hai operation | Một tài nguyên; operation còn lại có conflict theo contract. |
| Concurrent create | Hai POST đua vào cùng unique key | Unique constraint/transaction bảo đảm không tạo hai bản ghi. |
| Replay idempotency hợp lệ | Cùng key + cùng payload | Không tạo resource thứ hai; phản hồi replay theo contract. |
| Key trùng nhưng payload khác | Cùng key, nội dung khác | Không áp dụng nhầm kết quả cũ vào payload mới. |
| Create-only PUT trùng URI | `If-None-Match: *` nhưng resource đã tồn tại | `412`, không ghi đè. |
| PATCH thiếu If-Match khi contract bắt buộc | Không có precondition | `428` theo hợp đồng. |
| PATCH ETag cũ | `If-Match` không khớp | `412`, tài nguyên giữ nguyên. |
| Hủy đơn đã giao | State `delivered` | `409 ORDER_NOT_CANCELLABLE`, không ghi tác động hủy. |
| Hủy cạnh tranh với gửi hàng | Một request ship, một request cancel đồng thời | Chỉ transition hợp lệ thắng theo quy tắc atomic. |
| Mất response sau commit | POST thành công nhưng client timeout | Có thể tra cứu/đối soát mà không nhân đôi đơn. |
| Lỗi do gateway | `502/504` có HTML hoặc body rỗng | Client không phụ thuộc mọi error body đều là JSON chuẩn. |
| Localization | `title`/`detail` đổi ngôn ngữ | Consumer vẫn hoạt động nhờ `type`/`code` ổn định. |
| Thay đổi schema lỗi | Bổ sung extension không bắt buộc | Client cũ bỏ qua field lạ mà không vỡ nếu contract cho phép. |

### 19.1. Đừng chỉ mock response để chứng minh tính đúng

Một mock trả `409` không chứng minh unique constraint chạy đúng khi hai request song song. Một unit test trả `412` không chứng minh handler **không ghi database trước khi phát hiện version cũ**. Cần kết hợp integration tests qua storage, gateway, cache, event broker và mô phỏng timeout/race khi môi trường cho phép.

### 19.2. Quan sát hệ thống sau khi deploy

Theo dõi:

- Tỷ lệ `404` theo endpoint và tenant đã được ẩn danh phù hợp; tăng đột biến có thể do client sai URI, dữ liệu replica trễ hoặc quét ID.
- Tỷ lệ `409` theo **mã lỗi**: duplicate key khác wrong state; không gom tất cả.
- `412`/`428` theo phiên bản consumer; tăng sau đổi contract có thể là breaking change.
- Số lần idempotency replay, collisions và số tác động nghiệp vụ thực được tạo.
- `502/503/504`, network timeout, p95/p99 latency và trace IDs.
- Số email, hoàn tiền, event hoặc đơn hàng **đã phát sinh thực** so với số operation ID duy nhất.

Metrics cần tránh gắn ID cá nhân, số tài khoản hoặc dữ liệu riêng tư vào label cardinality cao; log chỉ giữ thông tin cần thiết và có kiểm soát truy cập.

## 20. Case study: vừa báo trùng đơn, vừa không thể hủy

### 20.1. Bối cảnh

Đối tác A gửi `POST /v1/orders` với `externalOrderId="WEB-1042"`. Server tạo `ORD-1042`, nhưng response `201` mất trên mạng. Đối tác gửi lại request với **idempotency key mới**. API chỉ thấy business key trùng nên trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "title": "Mã đơn hàng đã tồn tại",
  "status": 409,
  "code": "EXTERNAL_ORDER_ID_CONFLICT"
}
```

Do consumer không có endpoint tra cứu theo external reference và không lưu operation ID, đội hỗ trợ phải điều tra thủ công. Sau đó consumer thử gọi hủy `ORD-1042`, nhưng đơn đã chuyển sang `shipped` và API trả cùng một `409` chung chung:

```json
{"message":"Conflict"}
```

Client không thể biết cần làm gì tiếp vì hai lỗi có cùng status nhưng **nguyên nhân và cách phục hồi khác nhau**.

### 20.2. Phân tích lỗi hợp đồng

1. Consumer không tái sử dụng **cùng idempotency key cho cùng business operation**.
2. Provider không công bố cơ chế tra cứu resource/operation khi response mất.
3. Lỗi trùng external ID không chỉ rõ code ổn định hoặc khả năng đối soát an toàn.
4. Lỗi hủy sai trạng thái không cho biết **nguyên nhân được phép tiết lộ** để client chọn workflow.
5. Test chỉ kiểm status `409` mà không kiểm business side effects và khả năng phục hồi.

### 20.3. Hướng thiết kế lại

- `POST /orders` hỗ trợ idempotency key được lưu bền vững theo scope/TTL; replay cùng payload không tạo order thứ hai.
- Duy trì uniqueness theo `(tenantId, externalOrderId)` ở storage.
- Công bố endpoint tra cứu phù hợp quyền, ví dụ `GET /v1/orders?externalOrderId=WEB-1042` nếu nghiệp vụ cho phép.
- Phân biệt `409 EXTERNAL_ORDER_ID_CONFLICT` với `409 ORDER_NOT_CANCELLABLE` ở `type`/`code`, không dựa vào text.
- Với transition, kiểm tra trạng thái/version trong transaction; xác định event hủy được phát **chỉ một lần** cho một operation thật.
- Client sau timeout tra cứu/đối soát trước khi thử operation mới; sau wrong state lấy trạng thái mới, không tự retry 409 vô hạn.

**Bài học:** status code đúng nhưng **không có contract lỗi chi tiết và phương án phục hồi** vẫn có thể khiến hai hệ thống tích hợp thực hiện sai nghiệp vụ.

## 21. Bài tập vận dụng

**Bài 1 — Không tìm thấy hay tập rỗng?** Client gọi `GET /v1/orders?status=cancelled`, truy vấn thành công nhưng không có đơn. Có nên trả `404` không? Nếu gọi `GET /v1/orders/O-KHONG-CO` thì sao?

**Bài 2 — Trùng khóa đối tác.** Hai đối tác cùng dùng `externalOrderId="1001"`. Nền tảng dùng unique toàn cục và từ chối một bên. Điểm sai nằm ở đâu? Đề xuất scope phù hợp.

**Bài 3 — Retry sau timeout.** POST tạo đơn đã commit nhưng client không nhận `201`. Client gửi lại cùng body và nhận `409`. Có được kết luận đây là thành công của request trước không? Cần kiểm tra gì?

**Bài 4 — Sai trạng thái.** Đơn `ORD-9` đã giao, client yêu cầu hủy. Nên ưu tiên `404`, `409` hay `500` khi caller có quyền và payload hợp lệ? Body cần chứa gì?

**Bài 5 — Precondition.** Client gửi `PATCH` với `If-Match: "v3"` nhưng server đang có `"v4"`. Chọn `409` hay `412`? Nếu server bắt buộc header mà client bỏ qua thì sao?

**Bài 6 — PUT create-only.** Client gửi `PUT /v1/items/I-1` cùng `If-None-Match: *`, resource đã tồn tại. Có được trả `409` thay `412` vì “cùng là trùng” không?

**Bài 7 — Security.** Người dùng A thử GET ID của tenant B. API muốn không tiết lộ tài nguyên có tồn tại hay không. Nên xử lý response/body như thế nào?

**Bài 8 — Race condition.** Hai request cùng thấy đơn `confirmed` rồi đồng thời ship và cancel. Tại sao `SELECT` trước `UPDATE` chưa đủ? Đề xuất điều kiện cập nhật.

**Bài 9 — Client parse lỗi.** Gateway trả `504` cùng body HTML trong khi API tài liệu hóa `application/problem+json` cho các lỗi controller. Client nên làm gì?

**Bài 10 — Compatibility.** API đang trả `409 ORDER_NOT_CANCELLABLE`. Một phiên bản mới đổi thành `422 INVALID_ORDER` mà không thông báo. Vì sao có thể là breaking change?

**Bài 11 — Đúng hay sai.** “DELETE idempotent nghĩa là lần thứ hai bắt buộc trả cùng status như lần đầu”. Giải thích.

**Bài 12 — Triệu chứng tăng đột biến.** Hệ thống quan sát `409` tăng gấp 10 sau release. Những dữ liệu vận hành nào giúp xác định do duplicate key, sai trạng thái, đổi normalization hay retry storm?

<details>
<summary>Gợi ý đáp án</summary>

1. Với collection hợp lệ, thường `200` + `[]` hoặc envelope rỗng; với một resource cụ thể không tồn tại/không tiết lộ, `404` phù hợp.
2. Nếu mã đối tác chỉ duy nhất trong phạm vi mỗi đối tác, unique key phải có `(partnerId, externalOrderId)`, lấy partner từ nguồn tin cậy và kiểm tra quyền.
3. Không. Có thể là request trước, cũng có thể là operation khác. Cần idempotency key/operation ID hoặc tra cứu resource theo quyền, đối chiếu các thuộc tính và business state.
4. `409 Conflict` phù hợp vì resource tồn tại nhưng không thể hủy ở `delivered`; trả `type`/`code` ổn định và chi tiết an toàn, không lộ dữ liệu trái quyền.
5. `412 Precondition Failed` khi `If-Match` không thỏa; `428 Precondition Required` khi hợp đồng yêu cầu precondition mà request không gửi.
6. Nếu server đánh giá `If-None-Match: *` và target đã tồn tại, `412` là kết quả precondition không thỏa theo ngữ nghĩa HTTP, không tự thay thành `409` tùy ý.
7. Có thể dùng `404` cùng body không tiết lộ ownership/existence, nhất quán theo policy; luôn kiểm tra object-level authorization.
8. Hai thao tác có thể cùng đọc state cũ. Dùng conditional update/compare-and-swap theo state, version hoặc lock/transaction; chỉ một transition hợp lệ được commit, side effect tương ứng chỉ xuất hiện theo operation được xác nhận.
9. Giữ `504`, kiểm tra `Content-Type` trước khi parse và có fallback không-JSON; không mặc định backend chưa thực hiện thao tác.
10. Client có thể phân nhánh dựa vào HTTP status và code; đổi cả hai thay đổi hành vi phục hồi, retry và UI. Cần migration/version/deprecation hoặc compatibility contract.
11. Sai. DELETE idempotent về **hiệu ứng dự định**, không yêu cầu status phản hồi các lần giống nhau. Lần đầu `204`, lần sau `404` có thể phù hợp.
12. Tách metrics theo `type`/`code`, endpoint, tenant đã ẩn danh, requestId, idempotency replay, payload fingerprint, deployment/version, unique constraint violations và trạng thái resource; kiểm tra gateway retries và thời gian timeout.

</details>

## 22. Checklist xây dựng một error contract đáng tin cậy

1. **Resource target:** xác định chính xác tài nguyên nào không tồn tại, không được tiết lộ hay đã bị gỡ; không nhầm collection rỗng với `404`.
2. **Business key:** xác định phạm vi uniqueness (tenant/partner/parent); phân biệt trùng ID, trùng dữ liệu và replay hợp lệ.
3. **State machine:** công bố trạng thái cho phép, transition bị cấm, kết quả của thao tác lặp và thời điểm side effect xảy ra.
4. **HTTP status:** chọn `404/410`, `409`, `412`, `422`, `428` đúng ngữ nghĩa; không đẩy lỗi dự đoán được thành `500`.
5. **Preconditions:** nếu dùng `ETag`, `If-Match` hoặc `If-None-Match`, đánh giá theo semantics HTTP trước thao tác ghi và trả lỗi thích hợp.
6. **Body lỗi:** định nghĩa Problem Details hoặc schema ổn định; có `type`/`code` đủ để consumer phân biệt, không bắt parse `detail`.
7. **Quyền và riêng tư:** không lộ resource/tenant khác qua status, body, cache hoặc chi tiết conflict.
8. **Retry:** lỗi nào cần sửa input, lỗi nào cần lấy trạng thái mới, lỗi nào có thể retry theo deadline/backoff; không nhân đôi side effect sau timeout.
9. **Concurrency:** unique constraints, atomic state transition, version checks, outbox/dedup phù hợp; không dựa chỉ vào `SELECT` rồi `INSERT/UPDATE`.
10. **Proxy/gateway:** client có thể gặp lỗi HTML, body rỗng, `502/504` và network exception; có fallback an toàn.
11. **Tài liệu và tests:** OpenAPI mô tả từng response code với content schema; integration tests bao phủ race, replay và missing response.
12. **Compatibility:** thay status, error code, kiểu body, quyền tiết lộ thông tin hoặc cách retry là thay đổi hợp đồng cần quản trị.

## 23. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ý nghĩa `404`, `409`, `410`, `412`, các phương thức, validator và preconditions.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` và `429 Too Many Requests`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json`, `type`, `title`, `status`, `detail`, `instance` và extensions.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching một số response lỗi, `Cache-Control` và tác động của shared caches.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): cập nhật từng phần và các vấn đề xung đột.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): khai báo response code, body schema, headers và tham số của hợp đồng API.

**Điểm ghi nhớ:** **`404`** trả lời việc không có/không tiết lộ tài nguyên; **`409`** mô tả xung đột với trạng thái hiện tại, gồm trùng business key hoặc transition nghiệp vụ bị cấm; **`412`** cho một HTTP precondition không thỏa; **`422`** cho nội dung request không xử lý được về ngữ nghĩa khi phù hợp. Một hợp đồng lỗi tốt cần thêm **mã lỗi ổn định, bảo mật, xử lý cạnh tranh và hướng phục hồi**, để client biết khi nào phải sửa input, lấy trạng thái mới, đối soát hoặc chỉ retry có kiểm soát.
