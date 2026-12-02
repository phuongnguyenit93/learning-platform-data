# Định danh do máy chủ cấp và định danh do phía gọi cung cấp

## 1. Ai được quyền đặt tên cho một tài nguyên?

Trong hệ thống tích hợp, hai ứng dụng cần nói về **cùng một tài nguyên** dù chúng có cách lưu trữ, khóa dữ liệu và quy trình nghiệp vụ khác nhau. Ví dụ, đơn hàng mà đối tác gọi là `WEB-2026-1042` có thể được hệ thống xử lý đơn định danh bằng `ord_01JX... `. Khi thiết kế URI, cần quyết định **ai cấp định danh**, **định danh có hiệu lực trong phạm vi nào**, **có được thay đổi hay tái sử dụng không**, và **client tìm lại tài nguyên bằng cách nào**.

Hai chiến lược phổ biến:

1. **Server-assigned identifier**: máy chủ cấp ID và trả cho client sau khi tạo tài nguyên.
2. **Client-supplied identifier**: phía gọi cung cấp ID cho tài nguyên theo quy ước đã được API chấp nhận.

Ngoài ra, một thiết kế có thể kết hợp **ID chính do server cấp** với **mã tham chiếu do đối tác gửi**. Đây là lựa chọn rất thực tế khi nhiều bên có hệ thống định danh riêng.

Trong chủ đề *Mô hình tài nguyên và thiết kế URI* của `INTEGRATION_API_FUNDAMENTALS`, mục tiêu là chọn cách định danh giúp API giữ được **hợp đồng ổn định, bảo mật, đáng tin cậy, dễ mở rộng và tương thích** khi các hệ thống thay đổi.

| Câu hỏi | Server-assigned ID | Client-supplied ID |
| --- | --- | --- |
| Ai chọn định danh? | Provider tạo ID theo chính sách của mình. | Consumer cung cấp ID đáp ứng ràng buộc của provider. |
| Khi nào client biết URI cuối? | Thường sau khi server tạo và trả ID/`Location`. | Có thể biết URI trước khi gửi thao tác tạo. |
| Ai kiểm soát độ duy nhất? | Provider kiểm soát thuật toán ID và lưu trữ. | Consumer chọn giá trị; provider **vẫn phải xác thực và bảo đảm không trùng trong phạm vi quy định**. |
| Tình huống phù hợp | Đơn hàng, thanh toán, tài nguyên nội bộ có nhiều consumer. | Đồng bộ theo key chung, tạo tài nguyên offline, bản ghi mang ID thuộc miền của đối tác. |
| Rủi ro nổi bật | Client phải lưu mapping và xử lý timeout sau tạo. | Đụng độ định danh, trùng giữa tenant, định dạng không hợp lệ, lộ thông tin qua URI. |

**Nhớ:** “ID do ai cấp” khác với “ai có quyền truy cập tài nguyên”. Bất kể ID dễ đoán hay khó đoán, provider vẫn phải kiểm tra xác thực và phân quyền.

## 2. Định danh trong URI là phần của hợp đồng API

Với tài nguyên đơn hàng:

```text
GET https://orders.example.org/v1/orders/ord_81ac3
    └────────────── base URL ──────────┘└─── path ────┘
                                           └ order ID
```

Trong mẫu endpoint `GET /v1/orders/{orderId}`, `{orderId}` là **path parameter**. Client thay tham số bằng một giá trị hợp lệ; dấu ngoặc nhọn không được gửi nguyên văn.

Hợp đồng cần công bố ít nhất:

- **Phạm vi duy nhất**: ID duy nhất toàn hệ thống, trong một tenant, trong một collection, hay chỉ dưới một tài nguyên cha?
- **Kiểu và định dạng**: UUID, chuỗi opaque, mã đối tác, slug; độ dài, ký tự cho phép, phân biệt chữ hoa/chữ thường, cách encode.
- **Tính ổn định**: ID có tồn tại vĩnh viễn không, có bị đổi khi chuyển trạng thái hoặc đổi tên không?
- **Khả năng tra cứu**: URI chuẩn để GET, liên kết trong response, query theo mã tham chiếu nếu cần.
- **Quy tắc trùng và đồng thời**: khi hai bên chọn cùng ID, server trả status nào?
- **Vòng đời**: ID sau khi xóa có được cấp lại không; cách xử lý tài nguyên lưu trữ lâu dài hoặc bị ẩn.

Không có quy tắc URI nào bắt buộc mọi API phải dùng UUID hoặc phải có `/orders/{id}`. Đó là **quyết định mô hình hóa tài nguyên** và cam kết API. Dù URI nhìn giống một đường dẫn, `/orders/ord_81ac3` là định danh theo tài nguyên, không nhất thiết biểu thị vị trí lưu một row trong database.

### 2.1. Phân biệt identifier, business key và idempotency key

Ba giá trị có thể trông giống nhau nhưng phục vụ mục đích khác nhau:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Resource identifier** | `ord_81ac3` | Định danh đơn hàng để đọc/cập nhật/xóa theo URI được công bố. |
| **External/business reference** | `WEB-2026-1042` | Mã đơn trong hệ thống của đối tác hoặc mã nghiệp vụ cần đối soát. |
| **Idempotency key** | `create-order-attempt-73` | Nhận diện một yêu cầu có thể được gửi lại để tránh thực hiện side effect trùng theo hợp đồng. |

Một mã nghiệp vụ có thể được dùng làm resource ID nếu phạm vi và vòng đời phù hợp. Tuy nhiên, **không nên mặc định mọi external reference là định danh chính**, hoặc mọi identifier đều có thể dùng thay idempotency key.

## 3. Mô hình A: server cấp ID khi tạo tài nguyên

Đối với API tạo đơn, server có thể sở hữu cách cấp ID và công bố mẫu `POST /v1/orders`.

**Request tạo tài nguyên:**

```http
POST /v1/orders HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_27",
  "items": [
    { "sku": "SKU-1042", "quantity": 2 }
  ]
}
```

**Response minh họa khi đã tạo thành công:**

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_81ac3
Content-Type: application/json

{
  "id": "ord_81ac3",
  "customerId": "cus_27",
  "status": "created",
  "links": {
    "self": "/v1/orders/ord_81ac3"
  }
}
```

Các điểm cần nhận ra:

- Client gọi **collection** `/v1/orders`, không biết ID đích trước khi tạo.
- Provider tạo ID `ord_81ac3`, gắn nó với tài nguyên và công bố trong `Location` hoặc representation.
- `201 Created` thể hiện thao tác đã thành công và tạo tài nguyên. Header `Location` trong trường hợp này giúp xác định tài nguyên được tạo; `Location` có thể là URI tương đối.
- Client có thể lấy `id` hoặc `links.self` để gọi `GET /v1/orders/ord_81ac3`.

Việc response có body hay không, cấu trúc link, quy tắc `Location` và khả năng truy cập ngay sau tạo đều cần được **hợp đồng API** quy định. `201` không có nghĩa mọi API phải trả đúng JSON ví dụ.

### 3.1. Vì sao server nên cấp ID?

Provider có thể:

- Chủ động tránh trùng trong miền tài nguyên mình sở hữu.
- Không buộc mọi consumer biết thuật toán định danh hoặc quy tắc khóa nội bộ.
- Thay đổi database và chiến lược phân vùng mà vẫn giữ resource URI ổn định.
- Phân tách khóa nghiệp vụ có thể đổi (mã đơn của đối tác, email, số điện thoại) khỏi **định danh kỹ thuật lâu dài**.
- Hỗ trợ nhiều đối tác có thể tình cờ dùng chung external order number.

Ví dụ: hai đối tác `partner-a` và `partner-b` đều có `externalOrderId = "1001"`. Server vẫn cấp hai ID khác nhau:

```json
[
  {
    "id": "ord_a91",
    "partnerId": "partner-a",
    "externalOrderId": "1001"
  },
  {
    "id": "ord_b52",
    "partnerId": "partner-b",
    "externalOrderId": "1001"
  }
]
```

### 3.2. Hạn chế: client cần lưu mapping và xử lý phản hồi bị mất

Một lỗi tích hợp điển hình:

```text
1. Client POST /orders.
2. Server tạo đơn ord_81ac3 và commit thành công.
3. Kết nối đứt trước khi client nhận 201 + Location.
4. Client không biết ID mới.
5. Client POST lần nữa -> có thể tạo thêm đơn khác.
```

**Server-generated ID không tự mang tính idempotent**. Một cách giải quyết là API hỗ trợ `Idempotency-Key` hoặc một business reference có ràng buộc duy nhất theo phía gọi. Cần định nghĩa rõ cách xử lý retry, thời hạn lưu, phạm vi key và cách đối soát.

## 4. Mô hình B: client cung cấp ID tài nguyên

Khi client có định danh ổn định trước khi gọi, API có thể cho phép đặt ID vào target URI và dùng `PUT` để tạo hoặc thay thế representation. Đây là một mẫu thường gặp:

```http
PUT /v1/partners/partner-a/orders/WEB-2026-1042 HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerReference": "CUS-19",
  "items": [
    { "sku": "SKU-1042", "quantity": 2 }
  ]
}
```

Trong hợp đồng **giả định** này, `partner-a` là phạm vi chứa các đơn do đối tác A quản lý; ID `WEB-2026-1042` do client chọn. Server xác thực caller thực sự có quyền trên `partner-a`, kiểm tra ID và payload, rồi tạo hoặc thay thế trạng thái của **cùng URI** theo quy tắc đã công bố.

**Nếu tài nguyên mới được tạo thành công:**

```http
HTTP/1.1 201 Created
Location: /v1/partners/partner-a/orders/WEB-2026-1042
```

**Nếu tài nguyên đã tồn tại và đã được thay thế/cập nhật thành công theo ngữ nghĩa PUT:**

```http
HTTP/1.1 204 No Content
```

Một response `200 OK` kèm representation cập nhật cũng có thể phù hợp. Theo ngữ nghĩa HTTP, PUT áp dụng cho **trạng thái tài nguyên tại target URI**, và một PUT thành công thay đổi tài nguyên hiện có cần dùng `200` hoặc `204`; nếu thành công tạo tài nguyên mới, server dùng `201`. Thao tác PUT không mặc nhiên cho phép tạo mới: provider có thể từ chối nếu tài nguyên chỉ được tạo qua quy trình riêng.

### 4.1. Client biết URL trước nhưng không “sở hữu tuyệt đối” ID

Server vẫn kiểm soát hợp đồng:

- **Định dạng**: độ dài tối đa, allowed characters, Unicode normalization, cách mã hóa.
- **Phạm vi**: ID chỉ duy nhất trong `partner-a`, trong tenant, hay toàn API?
- **Quyền truy cập**: caller có quyền tạo/sửa tài nguyên ở path đã chỉ định không?
- **Xung đột**: ID trùng của hai yêu cầu khác payload phải được xử lý thế nào?
- **Tạo mới và cập nhật**: chỉ tạo lần đầu, cho phép thay thế hoàn toàn, hay không hỗ trợ upsert?
- **Độ bền**: API duy trì định danh này sau sửa/xóa và trong thời gian bao lâu?

Không dùng `PUT /orders/{id}` chỉ vì client biết ID khi hợp đồng yêu cầu **các thay đổi trạng thái theo quy trình**, ví dụ xác nhận thanh toán hoặc chuyển hàng. Có thể cần endpoint hành động hoặc tài nguyên nghiệp vụ riêng, với HTTP method thích hợp.

### 4.2. Tại sao PUT thường thuận tiện khi gửi lại?

Theo HTTP, `PUT` là **idempotent về hiệu ứng dự định lên tài nguyên đích**: gửi một request giống hệt nhiều lần có cùng hiệu ứng dự định như gửi một lần. Điều đó hữu ích khi client không rõ lần gửi trước đã thành công hay chưa.

Tuy nhiên:

- Idempotent **không có nghĩa response mọi lần phải giống nhau**: lần đầu có thể `201`, lần sau `200` hoặc `204`.
- Server vẫn có thể ghi log, tạo phiên bản hoặc audit cho mỗi request theo cách phù hợp với ngữ nghĩa HTTP.
- Nếu `PUT` làm phát sinh **tác động bên ngoài không có bảo vệ chống trùng** (gửi hóa đơn, trừ tiền), caller không được coi toàn bộ quy trình nghiệp vụ là an toàn để gửi lại chỉ vì method là PUT.
- Nếu API dùng `PUT` như một lệnh “tăng tồn kho thêm 10” thì hành vi đó **không còn idempotent đúng ý nghĩa**; cần thiết kế lại theo cập nhật trạng thái đích hoặc dùng hợp đồng lệnh có deduplication.

## 5. So sánh các mẫu tạo tài nguyên phổ biến

| Mẫu | Ai chọn ID tài nguyên? | Request | Ưu điểm | Điều phải công bố |
| --- | --- | --- | --- | --- |
| **POST collection** | Server | `POST /orders` | Đơn giản, server quản lý ID và vòng đời. | `201`, `Location`, cách tra cứu và chống tạo trùng. |
| **PUT vào URI cụ thể** | Client | `PUT /partners/{partnerId}/orders/{externalId}` | Client biết URI trước; thuận tiện đồng bộ từ nguồn có ID ổn định. | Phạm vi duy nhất, quyền, tạo mới/cập nhật, xử lý xung đột, điều kiện ghi. |
| **POST + external reference** | Server chọn ID chính; client gửi mã đối tác | `POST /orders` body có `externalOrderId` | Tách ID hệ thống khỏi mã nghiệp vụ; dễ đối soát đa đối tác. | Uniqueness theo tenant, query tra cứu, mapping, retry/idempotency. |
| **POST + Idempotency-Key** | Server | `POST /orders` với key do client tạo | Có thể chống tạo lặp trong thời gian/key scope được hỗ trợ. | TTL, trùng key, payload khác nhau, xử lý đồng thời và response khi retry. |

Một thiết kế thực tế thường dùng **POST + server ID + external reference + idempotency key** khi doanh nghiệp cần cả URI chuẩn do provider sở hữu, mã đơn phía đối tác và khả năng retry an toàn.

**Quy tắc quan trọng:** `POST` không mặc định là “không thể idempotent”. HTTP không định nghĩa POST là method idempotent, nhưng một API **có thể cung cấp idempotency ở lớp ứng dụng** với điều kiện rõ ràng. Ngược lại, dùng PUT chưa đủ để bảo đảm tác động nghiệp vụ ngoài HTTP không bị lặp.

## 6. Hợp đồng kết hợp: server ID và mã tham chiếu đối tác

Giả sử một nền tảng tích hợp nhận đơn từ nhiều sàn bán hàng. Server giữ một ID ổn định dùng trong API:

```text
Canonical resource URI:
  /v1/orders/ord_81ac3

External identity tuple:
  (partnerId=partner-a, externalOrderId=WEB-2026-1042)
```

Đối tác gửi request:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token>
Idempotency-Key: create-partner-a-web-2026-1042
Content-Type: application/json

{
  "externalOrderId": "WEB-2026-1042",
  "items": [
    { "sku": "SKU-1042", "quantity": 2 }
  ]
}
```

Phía server **lấy partner/tenant từ thông tin xác thực đáng tin cậy** hoặc ràng buộc nó với path đã được phân quyền, không chỉ tin một trường `partnerId` tùy ý trong body. Response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_81ac3
Content-Type: application/json

{
  "id": "ord_81ac3",
  "externalOrderId": "WEB-2026-1042",
  "status": "created",
  "links": {
    "self": "/v1/orders/ord_81ac3"
  }
}
```

Nếu consumer cần đối soát theo mã cũ, provider có thể công bố endpoint tìm kiếm đã được phân quyền:

```http
GET /v1/orders?externalOrderId=WEB-2026-1042 HTTP/1.1
Host: orders.example.org
Authorization: Bearer <access-token>
```

Đây là **mẫu hợp đồng**, không bảo đảm mọi API tự hỗ trợ query này. Phải xác định `externalOrderId` có duy nhất trong phạm vi partner hay không, query trả một đối tượng hay collection, và có bắt buộc thêm `partnerId`/phạm vi tenant không.

### 6.1. Quy tắc database giúp ngăn trùng

Một ràng buộc mô hình dữ liệu minh họa:

```sql
CREATE TABLE orders (
  id                VARCHAR(80) PRIMARY KEY,
  partner_id        VARCHAR(80) NOT NULL,
  external_order_id VARCHAR(120) NOT NULL,
  status            VARCHAR(40) NOT NULL,
  UNIQUE (partner_id, external_order_id)
);
```

`PRIMARY KEY(id)` bảo đảm ID nội bộ duy nhất; `UNIQUE(partner_id, external_order_id)` ngăn một đối tác tạo hai đơn với cùng mã ngoài (nếu đó là quy tắc nghiệp vụ). Phải thực thi kiểm tra và insert **an toàn dưới cạnh tranh đồng thời** thông qua constraint/transaction, không chỉ chạy `SELECT` rồi `INSERT` rời rạc.

Không phải mọi tích hợp đều muốn unique external order number mãi mãi: nếu đối tác tái sử dụng số thứ tự theo ngày hoặc cửa hàng, cần mở rộng khóa theo **đúng phạm vi** (`partnerId`, `storeId`, `businessDate`...) thay vì áp quy tắc unique sai.

### 6.2. URI chính và alias phải được mô tả

Một tài nguyên có thể được tìm qua nhiều URI, ví dụ:

```text
/v1/orders/ord_81ac3
/v1/partners/partner-a/orders/WEB-2026-1042
```

Nếu API hỗ trợ cả hai, cần nói rõ URI nào là **canonical**, URI nào là alias/tra cứu, và cách trả `Location`, `Content-Location` hoặc redirect khi phù hợp. Hai URI cùng trả một representation không mặc nhiên có cùng chính sách cache, quyền, method hoặc version.

Không để client phải suy ID chính từ thứ tự database, timestamp, hoặc tự cắt/chuyển chuỗi external reference theo một quy tắc không công bố.

## 7. Tạo đúng một tài nguyên trong trường hợp gửi lặp

### 7.1. Idempotency key cho POST do server cấp ID

Thử lại vì timeout là điều thường gặp ở hệ thống phân tán:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Orders API
    participant DB as Database
    C->>A: POST /orders + Idempotency-Key K
    A->>DB: Transaction tạo ord_81ac3 + lưu K
    DB-->>A: Commit thành công
    A--xC: Response 201 bị mất
    C->>A: POST /orders + cùng K + cùng payload
    A->>DB: Tra K và kết quả đã lưu
    DB-->>A: ord_81ac3
    A-->>C: Response đã định nghĩa cho retry, cùng tài nguyên
```

Một contract tốt xác định:

| Thuộc tính | Quy tắc ví dụ cần công bố |
| --- | --- |
| Key scope | Trong tenant + endpoint + nghiệp vụ được định nghĩa. |
| Thời hạn lưu | Ví dụ tối thiểu 24 giờ, **nếu** sản phẩm cam kết như vậy. |
| Cùng key, cùng payload | Không tạo tài nguyên mới; trả lại kết quả thích hợp đã lưu/đã xác định. |
| Cùng key, payload khác | Trả lỗi xung đột/validation có mã ổn định theo hợp đồng. |
| Hai request cùng key chạy đồng thời | Dùng transaction/unique constraint/khóa để bảo đảm chỉ một tác động tạo. |
| Retry sau thời hạn lưu | Có thể được xử lý như request mới; client cần có cơ chế đối soát lâu dài. |

`Idempotency-Key` **không tự có hiệu lực chỉ vì header được gửi**. Provider phải hỗ trợ, định nghĩa quy tắc và lưu trạng thái chống trùng an toàn. Khi request đang xử lý bất đồng bộ, cùng key nên ánh xạ đến **cùng job hoặc operation ID** chứ không tự tạo hai tác vụ.

### 7.2. PUT tạo lần đầu với điều kiện If-None-Match

Một hệ thống cho phép client đặt ID nhưng **không muốn ghi đè** tài nguyên đã tồn tại có thể dùng HTTP precondition:

```http
PUT /v1/partners/partner-a/orders/WEB-2026-1042 HTTP/1.1
Host: orders.example.org
Content-Type: application/json
If-None-Match: *

{"items":[{"sku":"SKU-1042","quantity":2}]}
```

Với `If-None-Match: *`, request có điều kiện theo trạng thái representation hiện tại của **target resource**. Nếu tài nguyên đã có representation hiện tại, precondition không thỏa và server thường phản hồi:

```http
HTTP/1.1 412 Precondition Failed
```

Nếu chưa tồn tại và server cho phép tạo, `201 Created` phù hợp. Cơ chế này giúp thực hiện ý định **create-only**; nó **khác với** PUT upsert vô điều kiện. Khi thấy `412` sau một retry bị timeout, client cần truy vấn tài nguyên hoặc dùng cơ chế nhận diện request gốc để xác minh tài nguyên hiện có có đúng là kết quả lần gửi đầu không. `412` **không tự chứng minh** tài nguyên đó do chính request này tạo.

### 7.3. Bảng lỗi và quyết định retry

| Tình huống | Response/API outcome minh họa | Hành động của consumer |
| --- | --- | --- |
| POST tạo xong, có response | `201 Created` + `Location` | Lưu ID và dùng URI được trả. |
| POST timeout, không có response | Lỗi mạng, **không có status** | Retry **chỉ theo cơ chế chống trùng đã cam kết** hoặc tra cứu/đối soát. |
| PUT tạo mới thành công | `201 Created` | Lưu URI và trạng thái nghiệp vụ. |
| PUT thay thế thành công | `200 OK` hoặc `204 No Content` | Dùng response hoặc GET nếu cần representation mới. |
| PUT có `If-None-Match: *` nhưng tài nguyên đã tồn tại | `412 Precondition Failed` | Kiểm tra tài nguyên hiện có; không ghi đè. |
| ID trùng nhưng payload bất đồng hoặc xung đột nghiệp vụ | Thường `409 Conflict` theo contract | Làm rõ quyền sở hữu, mã tham chiếu và quy tắc conflict. |
| ID sai định dạng hoặc payload không hợp lệ | `400`/`422` tùy ngữ nghĩa API | Sửa dữ liệu; không retry nguyên request vô hạn. |
| Thiếu quyền với resource ID | `403` hoặc `404` theo chính sách không tiết lộ | Kiểm tra quyền, tenant và credential. |

Không lấy bảng làm tiêu chuẩn status bất biến cho mọi API. **HTTP status thể hiện kết quả ở tầng giao thức**, còn lỗi trùng mã nghiệp vụ, trạng thái chờ và cách phục hồi phải được hợp đồng API mô tả đầy đủ.

## 8. Tính duy nhất, phạm vi định danh và tính nhất quán

Một ID chỉ có ý nghĩa khi biết **nó duy nhất trong tập nào**.

| Phạm vi | Ví dụ | Điều dễ xảy ra |
| --- | --- | --- |
| Toàn hệ thống | `ord_81ac3` | Có thể dùng một URI chính không cần thêm mã tenant, nhưng vẫn phải phân quyền. |
| Theo tenant | `(tenant-a, order-1001)` | `order-1001` có thể tồn tại ở tenant khác; cần composite key. |
| Theo parent resource | `/projects/P-1/tasks/42` | `42` chỉ duy nhất trong project `P-1`. |
| Theo đối tác và ngày | `(partner-a, 2026-11-27, 1001)` | Nếu bỏ ngày, các đơn tạo ở ngày khác có thể bị coi nhầm là trùng. |

**Định danh trùng** có thể không chỉ gây lỗi create; nó còn gây truy cập dữ liệu sai bên, mất liên kết và tạo nhầm bản ghi. Vì vậy uniqueness cần được enforced tại storage/transaction hoặc một dịch vụ cấp ID có bảo đảm thích hợp, kể cả khi nhiều request đến cùng lúc.

### 8.1. ID không phải một chỉ số thứ tự mặc định

Các dạng ID phổ biến:

| Kiểu | Điểm mạnh | Đánh đổi |
| --- | --- | --- |
| Số tăng dần `1042` | Ngắn, dễ index và đọc. | Dễ đoán, có thể tiết lộ quy mô/thứ tự tương đối; khó phối hợp khi nhiều node tự cấp. |
| UUID ngẫu nhiên | Có thể cấp phân tán, xác suất trùng rất thấp khi dùng chuẩn và nguồn ngẫu nhiên phù hợp. | Dài; không gợi ý thứ tự nghiệp vụ; vẫn cần xử lý collision theo ràng buộc dữ liệu. |
| UUID có yếu tố thời gian (ví dụ UUIDv7) | Có thể thuận tiện cho tính sắp xếp và locality khi triển khai đúng. | Có thể tiết lộ thông tin thời gian; không được dùng thay phân quyền hoặc đảm bảo thứ tự tuyệt đối giữa mọi node. |
| ULID | Chuỗi có thành phần thời gian và randomness, tiện sắp xếp từ điển theo quy ước. | Không tự đảm bảo thứ tự toàn cục hoặc độc nhất tuyệt đối nếu cách cấp ID kém. |
| Natural/business key | Dễ đối soát theo nghiệp vụ như mã chuyến bay hoặc SKU. | Quy tắc nghiệp vụ có thể thay đổi, có thể trùng theo scope hoặc chứa dữ liệu nhạy cảm. |

**“Khó đoán” không phải mô hình bảo mật.** Một ID kiểu UUID có thể giảm khả năng quét tuần tự, nhưng vẫn phải kiểm soát **object-level authorization** với từng tài nguyên. Không sử dụng ID trong URI như mật khẩu hay bearer token. ID chứa email, số điện thoại, mã định danh cá nhân hoặc thông tin mật cũng có thể lộ trong browser history, access log, monitoring và liên kết được chia sẻ.

### 8.2. Chữ hoa, encoding và tính ổn định

Trong URI, path không mặc định không phân biệt chữ hoa/thường. Vì thế `Order-A` và `order-a` có thể là hai ID khác nhau, trừ khi contract định nghĩa chuẩn hóa. Với ID chứa ký tự đặc biệt, client phải encode đúng cho **một path segment**:

```javascript
const rawId = "STORE A/ORDER #42";
const encoded = encodeURIComponent(rawId);
console.log(encoded);
// STORE%20A%2FORDER%20%2342
```

Không nối trực tiếp mã có dấu `/`, `?`, `#` vào path: chúng có thể đổi cấu trúc URI. Dù `%2F` biểu diễn slash đã mã hóa, gateway/server có thể có chính sách chặn hoặc decode slash theo cách riêng. Cần chọn bộ ký tự ID an toàn và kiểm thử gateway-to-backend, tránh double decode/encode.

**Không dùng URI ID dễ biến đổi theo tên hiển thị** nếu hệ thống phải giữ liên kết lâu dài. Chẳng hạn nếu tên sản phẩm đổi từ `coffee-250g` sang `coffee-premium-250g`, nên giữ một ID bất biến hoặc có redirect rõ ràng từ slug cũ.

## 9. Vòng đời định danh: cập nhật, xóa và tái sử dụng

Một tài nguyên có thể đổi trạng thái, bị xóa mềm hoặc bị xóa khỏi lưu trữ. Nhưng **ID vẫn có thể xuất hiện ở hóa đơn, log, event, webhook, cache, bookmark và hệ thống đối tác**.

Do đó cần chọn chính sách:

1. **Immutable resource ID:** không đổi ID chính khi sửa thuộc tính hoặc chuyển trạng thái.
2. **Không tái sử dụng tùy tiện:** cấp lại ID cũ cho tài nguyên khác có thể làm link cũ trỏ nhầm dữ liệu mới và gây lỗi đối soát.
3. **Delete semantics rõ ràng:** có thể trả `404 Not Found` hoặc `410 Gone` nếu biết tài nguyên từng tồn tại và muốn thông báo bị gỡ vĩnh viễn, theo chính sách API.
4. **Lưu liên hệ với mã ngoài:** khi migration, giữ mapping `(partnerId, externalOrderId) -> serverId` và quy tắc giải quyết xung đột.
5. **Idempotency retention tách riêng:** thời hạn lưu idempotency key có thể ngắn hơn vòng đời của ID tài nguyên; khi hết hạn key, cần cơ chế business uniqueness/đối soát dài hạn nếu nghiệp vụ yêu cầu.

Một client không nên suy rằng `404` luôn có nghĩa “ID chưa từng tồn tại”: có thể tài nguyên đã xóa, caller không có quyền xem, hoặc endpoint/version không còn hỗ trợ. Một số API cố tình trả `404` thay vì `403` để tránh tiết lộ sự tồn tại tài nguyên.

## 10. Mô hình hóa hợp đồng bằng OpenAPI

Hai operation mẫu trong OpenAPI 3.1, rút gọn để tập trung vào chiến lược ID:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://orders.example.org/v1
paths:
  /orders:
    post:
      summary: Tạo đơn với ID do server cấp
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [items]
              properties:
                externalOrderId:
                  type: string
                  maxLength: 120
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
          description: Đã tạo đơn mới
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id]
                properties:
                  id:
                    type: string
        "409":
          description: Mã đơn ngoài bị xung đột theo chính sách
  /partners/{partnerId}/orders/{externalOrderId}:
    put:
      summary: Tạo hoặc thay thế đơn tại ID phía gọi
      parameters:
        - name: partnerId
          in: path
          required: true
          schema:
            type: string
        - name: externalOrderId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [items]
              properties:
                items:
                  type: array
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
          description: Đã tạo resource mới tại target URI
        "200":
          description: Đã thay thế resource và trả representation
        "204":
          description: Đã thay thế resource, không trả content
        "412":
          description: Precondition của request không thỏa
```

Đây là **hợp đồng minh họa**, chưa mô tả security scheme, business validation, behavior của `Idempotency-Key`, chính sách `If-Match`/`If-None-Match` và đầy đủ cấu trúc lỗi. API production cần bổ sung các chi tiết này trong tài liệu và kiểm thử.

### 10.1. Kiểm thử hợp đồng cần kiểm những gì?

| Trường hợp | Kỳ vọng |
| --- | --- |
| POST tạo đơn lần đầu | Trả `201`, ID server không rỗng, `Location` hợp lệ, GET lại theo ID được. |
| Hai POST cùng external ref từ **hai tenant khác nhau** | Không va chạm nếu scope là duy nhất theo tenant; phân quyền vẫn đúng. |
| Hai request đồng thời cùng external ref trong **một tenant** | Chỉ một bản ghi thỏa unique policy, request còn lại có kết quả rõ ràng. |
| Client gửi lại request cùng idempotency key | Không tạo resource thứ hai trong phạm vi/thời hạn đã cam kết. |
| PUT vào URI chưa tồn tại, được phép tạo | `201`, resource truy vấn lại đúng ID phía gọi. |
| PUT lặp lại cùng representation | Không nhân đôi side effect dự định; server xử lý idempotently. |
| PUT với `If-None-Match: *` trên resource đã có | `412`, không ghi đè. |
| Client đoán ID của tenant khác | Không thể truy cập/sửa dữ liệu không được cấp quyền, kể cả ID hợp lệ. |
| ID chứa ký tự đặc biệt | Được encode/decode theo contract hoặc bị từ chối có lý do rõ. |
| Resource bị xóa rồi tra cứu lại | Trả theo chính sách `404`/`410`, không gán ID cũ cho resource khác ngoài ý muốn. |

Không chỉ kiểm tra response JSON; cần xác minh constraint lưu trữ và hành vi **dưới cạnh tranh**, vì lỗi trùng thường không xuất hiện ở một request đơn lẻ.

## 11. Thiết kế theo bối cảnh: ba tình huống điển hình

### 11.1. Nền tảng nhiều đối tác nhận đơn hàng

**Nên cân nhắc:** server cấp ID chính cho mỗi order, giữ `externalOrderId` và `partnerId` như khóa đối soát, nhận `Idempotency-Key` cho POST nếu hỗ trợ retry. Lý do: nhiều đối tác có thể dùng mã trùng; provider cần một URI ổn định, phân quyền rõ và khả năng chuyển dữ liệu nội bộ.

**Điểm kiểm tra:** uniqueness theo `(partnerId, externalOrderId)`, các quyền xem/sửa, cách tìm đơn khi mất response tạo, cách đồng bộ trạng thái và vòng đời mã ngoài.

### 11.2. Ứng dụng offline đồng bộ bản ghi với server

Ứng dụng trên thiết bị tạo dữ liệu khi chưa có mạng. Nếu cả client và server cùng thống nhất định dạng ID như UUID và phạm vi cấp phát, client có thể tạo ID trước rồi sử dụng `PUT /v1/notes/{noteId}` để đồng bộ. Tuy nhiên, cần thiết kế **xử lý xung đột khi nhiều thiết bị chỉnh cùng tài nguyên**, ví dụ `ETag` + `If-Match`, và quyền sở hữu dữ liệu. Client-generated ID không tự giải quyết conflict nội dung.

### 11.3. Tài nguyên có mã nghiệp vụ dễ đổi

Một sản phẩm có SKU `P-OLD` rồi được đổi thành `P-NEW`. Nếu URI chính dùng SKU, liên kết cũ có thể hỏng và mọi consumer phải theo quy tắc đổi SKU. Provider có thể giữ ID bất biến `/v1/products/prod_a12`, lưu SKU như thuộc tính có thể thay đổi và cung cấp cách tra cứu theo SKU theo hợp đồng.

**Trade-off:** thêm bước mapping/lookup nhưng giảm phụ thuộc vào mã nghiệp vụ biến động. Nếu SKU thực sự được quy định bất biến trong toàn hệ thống và mọi consumer cùng sử dụng, dùng SKU làm định danh cũng có thể hợp lý.

## 12. Các sai lầm dễ làm hỏng tích hợp

| Sai lầm | Rủi ro | Hướng sửa |
| --- | --- | --- |
| Dùng `email` hoặc số điện thoại làm resource ID chính | Có thể đổi, nhạy cảm, bị ghi log URL. | Dùng ID opaque, lưu email/phone làm thuộc tính được bảo vệ. |
| Giả định số ID tăng dần là cơ chế phân quyền | ID dễ đoán và object-level authorization bị bỏ qua. | Kiểm tra quyền trên **từng resource** theo caller/tenant. |
| POST sau timeout rồi tự thử lại với payload giống hệt | Có thể tạo hai đơn nếu chưa hỗ trợ idempotency. | Idempotency key/unique business key/tra cứu kết quả như hợp đồng. |
| Coi trùng externalOrderId toàn cầu | Chặn nhầm hai đối tác khác nhau. | Xác định uniqueness scope và composite key. |
| Client gửi ID tùy ý rồi server tin luôn | Có thể tạo URI ngoài namespace, ID quá dài hoặc giả mạo tenant. | Validate ID, xác thực scope, giới hạn độ dài/ký tự, encode. |
| Đặt ID chứa dấu `/` trực tiếp vào URL | Path bị tách thành nhiều segment. | Encode đúng segment, hoặc quy định alphabet an toàn. |
| PUT “tăng số lượng thêm 5” | Gửi lại nhiều lần tạo side effect cộng dồn. | PUT biểu diễn trạng thái đích hoặc lệnh riêng có chống trùng. |
| Sửa resource ID khi đổi tên hiển thị | Link, webhook, cache, đối soát cũ bị mất. | Tách identity khỏi display name; giữ alias/migration khi cần. |
| Trả `409` trùng ID nhưng không cho tra cứu | Consumer không thể biết liệu đây là retry đã thành công hay va chạm thật. | Công bố thông tin xung đột an toàn và cơ chế tra cứu/đối soát. |

## 13. Checklist trước khi quyết định ai cấp ID

1. Tài nguyên này do **một provider** sở hữu hay nhiều bên cần cùng đặt tên?
2. Consumer có cần **biết URI trước khi online** hoặc trước khi tạo tài nguyên không?
3. ID có **duy nhất toàn hệ thống** hay chỉ dưới tenant/parent/ngày/khoảng thời gian?
4. Có **business reference** cần đối soát ngoài ID chính không?
5. Sau timeout hoặc mất response, client làm sao **tìm lại đúng tài nguyên** và không tạo trùng?
6. Với PUT, hành vi là **create-only**, **replace**, hay **upsert**? Có hỗ trợ precondition không?
7. ID có chứa **PII hoặc thông tin có thể suy đoán** không? Cơ chế phân quyền đã kiểm tra theo tài nguyên chưa?
8. Đã định nghĩa **case sensitivity, Unicode/percent-encoding, giới hạn độ dài** và xử lý ID lỗi chưa?
9. Định danh có **giữ ổn định** khi đổi tên, phân vùng, database, version và xóa mềm không?
10. Đã kiểm tra **uniqueness và concurrency** bằng constraints/transactions cùng hợp đồng lỗi chưa?

Không có một chiến lược áp dụng tối ưu cho mọi API. Quyết định cần dựa trên **quyền sở hữu dữ liệu, quy trình tích hợp, rủi ro giao dịch, cách phục hồi khi lỗi mạng và nhu cầu mở rộng**.

## 14. Bài tập thực hành

**Bài 1 — Chọn ID chính.** Ba đối tác gửi đơn với mã `1001`. Nếu API dùng `GET /v1/orders/1001` mà không có scope tenant, có những vấn đề gì? Đề xuất thiết kế URI và model dữ liệu.

**Bài 2 — Mất phản hồi tạo đơn.** Client gửi `POST /v1/orders`, server đã tạo `ord_501` nhưng mạng đứt trước response. Client muốn thử lại. Hợp đồng nên hỗ trợ gì để tránh tạo `ord_502` ngoài ý muốn?

**Bài 3 — PUT và create-only.** Client muốn tạo `/v1/partners/P-7/orders/E-91` chỉ khi chưa tồn tại, và tuyệt đối không được ghi đè đơn cũ. Cần HTTP precondition nào? Nếu đã có tài nguyên, status phù hợp là gì?

**Bài 4 — ID có đủ an toàn?** Một API dùng UUID khó đoán trong `/v1/customers/{id}` nhưng không kiểm tra tenant khi GET. API có bảo mật tốt chỉ vì ID khó đoán không?

**Bài 5 — Cập nhật theo version.** Client muốn thay thế đơn đang có ở `/v1/orders/ord_501` và không muốn ghi đè cập nhật của người khác. Cần phối hợp `ETag`, `If-Match` và response nào nếu version không khớp?

**Bài 6 — Business key và ID.** Một nhà bán lẻ đổi mã SKU sau khi đổi quy tắc phân loại. Nên giữ SKU làm ID chính cho mọi tài nguyên sản phẩm không? Khi nào tách ID sẽ có ích?

<details>
<summary>Gợi ý đáp án</summary>

1. Mã `1001` trùng giữa các đối tác, gây nhập nhằng, rò dữ liệu hoặc ghi nhầm. Có thể dùng server ID riêng `/v1/orders/ord_...` và `UNIQUE(partner_id, external_order_id)`, hoặc dùng URI có scope rõ `/v1/partners/{partnerId}/orders/{externalId}` với kiểm tra quyền.
2. Hỗ trợ `Idempotency-Key` được server thực thi, định nghĩa scope, TTL và xử lý trùng/khác payload; hoặc mã nghiệp vụ duy nhất và endpoint tra cứu/đối soát. Không coi timeout là bằng chứng server chưa tạo.
3. Dùng `If-None-Match: *` với PUT theo contract cho phép tạo. Nếu tài nguyên hiện đã có representation thì `412 Precondition Failed`; kiểm tra tài nguyên hiện có khi retry không chắc trạng thái.
4. Không. Cần xác thực và **phân quyền cấp đối tượng** theo caller/tenant, dù ID khó đoán.
5. Server trả `ETag` khi GET; client gửi `If-Match` với validator mạnh khi PUT/PATCH. Nếu không còn khớp, `412 Precondition Failed` phù hợp, client lấy dữ liệu mới và giải quyết xung đột.
6. Nếu SKU có thể đổi mà link cần bền vững, tách ID opaque bất biến khỏi thuộc tính SKU. Nếu SKU ổn định, duy nhất trong scope và là định danh đã được các bên cam kết lâu dài, dùng SKU làm path ID cũng có thể hợp lý.

</details>

## 15. Tài liệu tham khảo và ý chính

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `POST`, `PUT`, idempotency, `201`, `409`, `412`, conditional requests và `Location`.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI path, percent-encoding, URI references và chuẩn hóa.
- [RFC 9562 — Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562): các dạng UUID, bao gồm UUIDv7.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): cấu trúc response lỗi có thể mở rộng bằng mã lỗi nghiệp vụ.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả path parameters, request bodies, status codes và schema trong hợp đồng API.

**Điểm ghi nhớ:** server-assigned ID cho provider kiểm soát URI chính; client-supplied ID giúp phía gọi xác định tài nguyên trước khi gửi. **Cả hai đều phải giải quyết tính duy nhất, phạm vi quyền, ổn định ID và rủi ro gửi lặp.** Trong tích hợp nhiều hệ thống, kết hợp server ID, external reference và cơ chế idempotency được công bố rõ thường giúp các bên độc lập hơn mà vẫn đối soát chính xác.
