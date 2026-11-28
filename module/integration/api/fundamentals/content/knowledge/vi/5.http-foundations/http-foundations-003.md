# Phân biệt method, request target, header và message body

Trong module **INTEGRATION_API_FUNDAMENTALS**, HTTP là một trong những nền tảng để các hệ thống thực thi **hợp đồng API**. Để thiết kế và đọc chính xác một lời gọi, cần phân biệt bốn phần mang trách nhiệm khác nhau: **method** nói client muốn thực hiện thao tác nào; **request target** nói request hướng đến tài nguyên/đích nào; **headers** truyền thông tin điều khiển và siêu dữ liệu; **message body** mang nội dung dữ liệu nếu có.

Bài thuộc chương **Nền tảng HTTP và cấu trúc thông điệp**. Ta sử dụng một ví dụ tích hợp: ứng dụng bán hàng gửi yêu cầu **giữ hàng** tới dịch vụ kho. Việc phân biệt bốn phần giúp giải thích vì sao cùng một URL có thể hỗ trợ đọc và tạo tài nguyên, vì sao `Content-Type` không tương đương `Accept`, và tại sao lỗi trong path khác lỗi trong JSON body.

## 1. Một request HTTP gồm những gì?

Đây là request minh họa ở **cách biểu diễn HTTP/1.1**:

```http
POST /v1/reservations?channel=web HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-2026-1042
X-Request-Id: req-37ac

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Phân tích:

| Phần | Giá trị từ ví dụ | Vai trò |
| --- | --- | --- |
| **Method** | `POST` | Yêu cầu thực hiện thao tác tạo/tiếp nhận giữ hàng theo hợp đồng |
| **Request target** | `/v1/reservations?channel=web` | Tài nguyên/bộ xử lý được nhắm tới, kèm tham số query |
| **Phiên bản HTTP** | `HTTP/1.1` | Xác định dạng request line trong ví dụ |
| **Headers** | `Host`, `Authorization`, `Content-Type`, ... | Thông tin về đích, xác thực, representation và quy tắc xử lý |
| **Dòng trống** | Sau `X-Request-Id` | Ngăn cách phần headers và body trong cách viết HTTP/1.1 |
| **Message body** | Khối JSON | Dữ liệu nghiệp vụ cần gửi để server xử lý |

Ví dụ không hiển thị các byte điều khiển và header framing mà thư viện HTTP có thể tự thêm. Với HTTP/1.1 thực tế, các dòng trong phần đầu được kết thúc bằng CRLF (`\r\n`). Chọn **method**, **request target**, **headers** và **body** đúng là việc của hợp đồng API; còn chi tiết đóng gói trên kết nối thường do HTTP client/server xử lý.

```mermaid
flowchart TB
    R["HTTP Request"]
    M["Method<br/>POST"]
    T["Request target<br/>/v1/reservations?channel=web"]
    H["Headers<br/>Authorization, Content-Type, Accept..."]
    B["Message body<br/>JSON gồm mã đơn và danh sách hàng"]
    R --> M
    R --> T
    R --> H
    R --> B
```

Đây là **các thành phần logic**, không phải bốn cuộc gọi mạng riêng. Một request là một thông điệp hoàn chỉnh và client không được chuyển dữ liệu giữa các phần tùy ý nếu hợp đồng không cho phép.

## 2. Method: client yêu cầu hành động gì?

HTTP method là **token mô tả ngữ nghĩa thao tác**; nó không phải tên hàm của server và cũng không phải một phần của URL. Method được gửi cùng request target để server hoặc trung gian xác định xử lý.

### 2.1. Các method thường dùng trong API

| Method | Ý định thường gặp | Safe? | Idempotent? | Lưu ý |
| --- | --- | --- | --- | --- |
| `GET` | Lấy representation của tài nguyên | Có | Có | Không nên dùng cho thao tác thay đổi trạng thái nghiệp vụ theo ý định |
| `HEAD` | Nhận metadata tương tự `GET`, không nhận response body | Có | Có | Hữu ích để kiểm tra metadata hoặc sự tồn tại theo chính sách API |
| `POST` | Gửi dữ liệu để xử lý, thường tạo tài nguyên hoặc khởi tạo tác vụ | Không | Không mặc định | Có thể tạo tác dụng phụ khi được gửi lặp |
| `PUT` | Tạo hoặc thay thế trạng thái của tài nguyên tại URI được chọn theo hợp đồng | Không | Có | Cùng yêu cầu lặp lại có tác động mong muốn như một lần |
| `PATCH` | Yêu cầu sửa một phần trạng thái tài nguyên | Không | Không mặc định | Có thể thiết kế idempotent nếu phép cập nhật cho phép |
| `DELETE` | Yêu cầu xóa/liên kết bị hủy theo định nghĩa API | Không | Có | Lần xóa thứ hai có thể nhận status khác lần đầu |
| `OPTIONS` | Hỏi các tùy chọn giao tiếp được phép/hỗ trợ | Có | Có | Cũng xuất hiện trong CORS preflight ở trình duyệt |

Các tính chất **safe** và **idempotent** là ngữ nghĩa của phương thức HTTP theo đặc tả, không phải mô tả việc code server có thể thực hiện log hay metric:

- **Safe:** client không yêu cầu thay đổi trạng thái nghiệp vụ. `GET` có thể khiến server ghi access log, nhưng không nên âm thầm tạo đơn hàng.
- **Idempotent:** gửi cùng request nhiều lần có **tác động dự kiến đối với server** giống một lần. Response không buộc phải giống nhau; ví dụ `DELETE` lần đầu trả `204`, lần sau trả `404`.
- **Không mặc định idempotent:** `POST` có thể được thiết kế an toàn khi gửi lại qua `Idempotency-Key` hoặc mã nghiệp vụ duy nhất, nhưng **method `POST` tự nó không cung cấp đảm bảo ấy**.

Method phân biệt chữ hoa/chữ thường ở mức giao thức; dùng `GET`, `POST` như tên chuẩn. Đừng chuyển `post` thành biến thể tùy ý rồi giả định mọi server hiểu giống `POST`.

### 2.2. Cùng request target nhưng khác method

Xét cùng path `/v1/reservations`:

```http
GET /v1/reservations HTTP/1.1
Host: api.warehouse.example
Accept: application/json
```

Ý định: **đọc danh sách** giữ hàng, nếu API hỗ trợ.

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json

{"externalOrderId":"order-1042","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":2}]}
```

Ý định: **tạo yêu cầu giữ hàng mới**, nếu hợp đồng quy định như vậy. Cùng path không có nghĩa hai request làm cùng việc. Với `PUT /v1/reservations/res_8472`, đích lại là tài nguyên được định danh sẵn và ngữ nghĩa thay thế/phát sinh tài nguyên tùy hợp đồng.

**Không dùng status thành công để đoán method.** `200` có thể đến từ `GET` hoặc `POST`, trong khi `201 Created` thường phù hợp với tạo tài nguyên. Method nói hành động yêu cầu; status nói kết quả xử lý của lần gọi.

### 2.3. Method không quyết định toàn bộ nghiệp vụ

HTTP chỉ cung cấp ngữ nghĩa chung. Ví dụ, `POST /v1/reservations` cần tài liệu quy định các quy tắc cụ thể: có thể giữ một phần hay phải đủ tất cả SKU? Có thời hạn giữ hàng? Mã đơn có duy nhất không? Nếu kho hết hàng trả gì? Có hỗ trợ gửi lại không?

Vì vậy, một API tuân HTTP về method vẫn có thể không tương thích về **ngữ nghĩa hợp đồng** nếu hai hệ thống hiểu khác các quy tắc nghiệp vụ.

## 3. Request target: request nhắm tới đâu?

Trong request line HTTP/1.1, **request target** là phần nằm giữa method và phiên bản, ví dụ:

```text
POST /v1/reservations?channel=web HTTP/1.1
^^^^ ^^^^^^^^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^
method        request target       version
```

Request target không đồng nhất với toàn bộ URL. URL cấu thành có thể là:

```text
https://api.warehouse.example/v1/reservations?channel=web
  |                 |                   |          |
scheme             host                path       query
```

Trong trường hợp thông thường client gửi trực tiếp tới origin server bằng HTTP/1.1, request line dùng **origin-form** (`/path?query`), còn host nằm trong header `Host`. Sự khác biệt này giải thích vì sao request line ở ví dụ không chứa `https://api.warehouse.example`.

### 3.1. Path và query có vai trò khác nhau

| Thành phần | Ví dụ | Ý nghĩa theo hợp đồng |
| --- | --- | --- |
| **Path** | `/v1/reservations/res_8472` | Chọn một tài nguyên giữ hàng cụ thể |
| **Path parameter** | `res_8472` | Mã định danh tài nguyên đặt trong path |
| **Query string** | `?status=reserved&limit=20` | Chọn cách truy vấn: lọc, giới hạn, phân trang... nếu API quy định |
| **Fragment** | `#details` ở cuối URL | Phía client diễn giải; **không được gửi trong HTTP request target** |

`/v1/reservations?status=reserved` có thể dùng để lấy danh sách đã lọc; `/v1/reservations/res_8472` nhắm một bản ghi cụ thể. Tuy nhiên, không có quy tắc tuyệt đối rằng “query không bao giờ tham gia định danh”: URI bao gồm query và API có quyền định nghĩa ý nghĩa của nó.

Khi xây URI, **mã hóa ký tự** quan trọng. Một SKU có dấu `/` không thể được nối thẳng như segment path tùy tiện; dấu phân tách này có thể làm thay đổi route. Nên dùng URI builder và percent-encoding theo quy định của API, đồng thời thống nhất cách server/gateway giải mã. Path thường có ý nghĩa phân biệt hoa/thường; không tự đổi `SKU-A` thành `sku-a`.

**Không đặt credential hoặc dữ liệu bí mật vào query.** URL thường xuất hiện trong log, lịch sử, công cụ giám sát và hệ thống trung gian.

### 3.2. Bốn dạng request target trong HTTP/1.1

Ngoài origin-form thường dùng, HTTP/1.1 còn có các dạng dành cho tình huống đặc biệt:

| Dạng | Ví dụ request line | Khi gặp |
| --- | --- | --- |
| **origin-form** | `GET /v1/items/123?include=stock HTTP/1.1` | Phần lớn lời gọi trực tiếp tới origin server |
| **absolute-form** | `GET http://api.example.test/v1/items HTTP/1.1` | Một số request gửi tới HTTP proxy theo quy tắc của giao thức |
| **authority-form** | `CONNECT api.example.test:443 HTTP/1.1` | Thiết lập tunnel qua proxy bằng `CONNECT` |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | `OPTIONS` hỏi về khả năng của server như một tổng thể |

**Không nên chọn absolute-form hoặc authority-form chỉ vì chúng trông “đầy đủ hơn”.** Các dạng này có ngữ nghĩa giao thức riêng, liên quan tới proxy và tunnel. Ứng dụng gọi JSON API thông thường để đọc/ghi tài nguyên sẽ sử dụng origin-form khi chạy HTTP/1.1 trực tiếp tới origin. Proxy, gateway và HTTP client thường tự xử lý cách biểu diễn tương ứng.

**HTTP/2 và HTTP/3 không truyền request line văn bản giống HTTP/1.1.** Thay vào đó, các giá trị tương ứng được thể hiện bằng những pseudo-header như `:method`, `:scheme`, `:authority`, `:path` theo giao thức. Dù biểu diễn trên đường truyền khác, các khái niệm **method** và **đích request** vẫn còn nguyên.

### 3.3. Target không tự xác thực người gọi

Một path có `/v1/warehouses/WH-HCM` không có nghĩa caller được phép xem kho `WH-HCM`. Server cần xác thực caller và kiểm tra quyền **đối với tài nguyên thực tế**. Dựa vào việc client biết URI để cho phép truy cập có thể dẫn đến lỗi đọc/sửa dữ liệu của người khác.

## 4. Headers: các trường điều khiển và metadata

Headers là những trường `tên: giá trị` trong HTTP/1.1 (và có dạng mã hóa thích hợp trong HTTP/2/3). Chúng diễn đạt **thông tin phụ trợ cho việc xử lý thông điệp**: nơi gửi đến, loại nội dung, cơ chế xác thực, điều kiện cache, tracing và nhiều đặc điểm khác.

### 4.1. Những header thường gặp trong API

| Header | Từ phía nào? | Vai trò thực tế |
| --- | --- | --- |
| `Host: api.warehouse.example` | Request HTTP/1.1 | Xác định host/authority mà client hướng đến |
| `Authorization: Bearer ...` | Request | Chuyển thông tin xác thực theo cơ chế API công bố |
| `Content-Type: application/json` | Request hoặc response có content | Cho biết media type của nội dung/representation kèm theo |
| `Accept: application/json` | Request | Client mô tả media type có thể chấp nhận trong response |
| `Accept-Language: vi` | Request | Gợi ý ngôn ngữ response nếu API hỗ trợ thương lượng ngôn ngữ |
| `Idempotency-Key: ...` | Request theo hợp đồng | Hỗ trợ chống trùng khi provider triển khai tính năng tương ứng |
| `If-Match: "v3"` | Request | Chỉ cho phép thao tác khi validator ETag phù hợp điều kiện |
| `X-Request-Id: ...` / `traceparent` | Request/response tùy quy ước | Liên kết log hoặc distributed tracing |
| `Cache-Control: no-store` | Có thể xuất hiện cả hai chiều | Điều khiển cache theo ngữ nghĩa cụ thể của trường |
| `Location: /v1/reservations/res_8472` | Response phù hợp | Tham chiếu tới tài nguyên được tạo hoặc nơi chuyển hướng |
| `Retry-After: 5` | Response trong trường hợp phù hợp | Gợi ý client trì hoãn gửi lại, ví dụ với `429` hoặc `503` |

Header name không phân biệt chữ hoa/chữ thường: `Content-Type` và `content-type` cùng tên trường. **Giá trị** có quy tắc riêng từng header, không nên tự đổi chữ hoa/thường, tách/gộp hoặc diễn giải tùy ý. Một số header có thể lặp, có thể mang nhiều giá trị theo đặc tả; không được mặc định mọi header lặp đều gộp bằng dấu phẩy mà không thay ý nghĩa.

### 4.2. Content-Type khác Accept

Đây là một nhầm lẫn rất phổ biến:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Accept: application/problem+json, application/json

{"externalOrderId":"order-1042","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":2}]}
```

- `Content-Type` nói: **“Tôi đang gửi nội dung JSON.”**
- `Accept` nói: **“Tôi có thể nhận các media type này từ server.”**

Nếu client gửi XML trong khi API chỉ hỗ trợ JSON, server có thể trả `415 Unsupported Media Type`. Nếu client chỉ yêu cầu một dạng response server không thể cung cấp theo cơ chế thương lượng, `406 Not Acceptable` có thể phù hợp. Không phải mọi server đều triển khai negotiation theo cùng cách; hợp đồng phải mô tả hành vi cụ thể.

Response có thể là JSON thường khi thành công và **Problem Details** (`application/problem+json`) khi lỗi, nếu API chọn chuẩn lỗi đó. Client nên đọc **status và Content-Type của response thực tế**, thay vì mặc định body của mọi status đều có schema thành công.

### 4.3. Headers không thể tùy tiện thay thế body

Header phù hợp với thông tin điều khiển **nhỏ, có cấu trúc theo quy tắc HTTP**. Danh sách dài SKU và số lượng nên nằm trong JSON body, không nhồi vào một header riêng. Các proxy, gateway và HTTP server có thể giới hạn kích thước header; header quá lớn có thể bị từ chối.

Ngược lại, có những thông tin nên ở header thay vì trộn vào JSON: `Authorization` mang thông tin xác thực HTTP theo cơ chế được chọn; `If-Match` truyền điều kiện cập nhật; `Content-Type` mô tả representation. **Không chuyển token vào query hoặc body chỉ để “tất cả đều là JSON”** nếu giao thức xác thực được chọn yêu cầu header.

### 4.4. Headers và ranh giới tin cậy

- Token trong `Authorization` là dữ liệu nhạy cảm. Không ghi nguyên văn vào access log, trace hoặc thông điệp lỗi.
- Các header `Forwarded`, `X-Forwarded-For` có thể chứa thông tin từ proxy nhưng **có thể bị giả mạo nếu nhận trực tiếp từ client**. Chỉ tin giá trị được các proxy đáng tin cậy xác lập.
- Không dựng URL tuyệt đối hoặc cấp quyền dựa trên `Host`, `X-Forwarded-Host` chưa được xác nhận hợp lệ.
- Header có dữ liệu đầu vào không an toàn phải được HTTP stack và ứng dụng kiểm tra để tránh response splitting, header injection hoặc sự khác biệt phân tích HTTP giữa các proxy.

## 5. Message body: phần nội dung trao đổi (nếu có)

**Message body** là dãy byte theo cấu trúc thông điệp của giao thức. Trong API, body thường mang **representation** như JSON, văn bản, form, multipart hoặc dữ liệu nhị phân. JSON trong ví dụ giữ hàng chỉ là một lựa chọn mã hóa; HTTP không mặc định body là JSON.

### 5.1. Body có thể có, rỗng, hoặc không tồn tại

| Trường hợp | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Request có body JSON | `POST` kèm `{"quantity":2}` | Dữ liệu thực sự được gửi để xử lý |
| Request không có body | `GET /v1/inventory/SKU-101` | Client chỉ định tài nguyên và các trường điều khiển khác |
| Body có độ dài 0 byte | Thông điệp hợp lệ với body rỗng | Không có byte nội dung; tùy API có thể là request hợp lệ hoặc sai |
| Body chứa JSON `null` | Chuỗi byte `null` | **Có body** và giá trị JSON là null; không đồng nghĩa body rỗng |
| Body chứa JSON `{}` | Chuỗi byte `{}` | Có một JSON object rỗng; schema có thể cho phép hoặc từ chối |

Ba giá trị **“không gửi body”**, **body 0 byte** và **JSON `null`/`{}`** có thể dẫn tới kết quả xử lý khác nhau. Hợp đồng API phải quy định trường bắt buộc, giá trị null, mảng rỗng, giá trị mặc định và kiểu dữ liệu thay vì để client đoán.

Không phải tất cả method đều cần body: `GET` thường không có request body; nội dung trong body của `GET` không có ngữ nghĩa được chấp nhận chung trong HTTP và một số trung gian có thể từ chối. `POST`/`PUT` thường mang representation nhưng không có quy định “luôn bắt buộc” cho mọi endpoint. Với `DELETE`, không nên dựa vào body mang ngữ nghĩa chưa được cả hai bên và các trung gian hỗ trợ.

### 5.2. Schema body quyết định tính đúng đắn nghiệp vụ

Ví dụ body giữ hàng:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {
      "sku": "SKU-101",
      "quantity": 2
    }
  ]
}
```

Hợp đồng cần giải thích:

- `externalOrderId` là mã của hệ thống bán hàng, có duy nhất theo tenant/cửa hàng hay toàn hệ thống?
- `warehouseId` phải là kho mà caller được phép sử dụng?
- `items` có thể rỗng không, số lượng dòng tối đa là bao nhiêu?
- `quantity` là số nguyên dương hay số thập phân, đơn vị được hiểu là gì?
- Nếu body thêm trường không được biết, provider bỏ qua hay báo lỗi?
- Một request giữ hàng có xử lý **all-or-nothing** hay cho phép thành công một phần?

HTTP có thể chuyển đúng byte JSON nhưng **nghĩa của dữ liệu vẫn sai** nếu provider và consumer không thống nhất đơn vị hoặc quy tắc. Đó là lý do tài liệu hóa schema chỉ là một phần của hợp đồng API.

### 5.3. Byte, encoding và framing

Body là byte; để giải mã đúng cần hiểu media type và các quy tắc liên quan. Chẳng hạn:

```http
Content-Type: application/json
Content-Encoding: gzip
```

Trong ví dụ này, nội dung JSON đã được nén bằng gzip ở tầng representation và phía nhận cần giải nén đúng trước khi phân tích JSON. `Content-Encoding` khác `Content-Type`: một trường chỉ cách mã hóa bổ sung, trường còn lại chỉ media type.

Với HTTP/1.1, framing có thể sử dụng `Content-Length` hoặc `Transfer-Encoding: chunked` theo quy tắc HTTP. **Không được gửi kết hợp mâu thuẫn** các thông tin framing này; việc các tầng trung gian phân tích khác nhau có thể gây lỗi nghiêm trọng. Với HTTP/2 và HTTP/3, thông điệp được truyền qua các frame của giao thức tương ứng, **không dùng `Transfer-Encoding: chunked` như HTTP/1.1**.

Thư viện HTTP thường tự thiết lập framing và encoding cần thiết. Người phát triển API nên tập trung schema, dung lượng dữ liệu, giới hạn size, nén và kiểm tra body; tránh tự tính `Content-Length` sai khi body chứa ký tự Unicode hoặc khi đã nén.

### 5.4. Body request và body response là hai chiều khác nhau

Response của một lời gọi thành công có thể là:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472
Cache-Control: no-store

{
  "id": "res_8472",
  "externalOrderId": "order-1042",
  "status": "reserved"
}
```

Ở **request**, body mô tả dữ liệu client cung cấp. Ở **response**, body mô tả kết quả/representation server trả về; hai body **không buộc cùng schema**. Phần đầu response HTTP/1.1 có **status line** (`HTTP/1.1 201 Created`) thay vì method và request target. Response cũng có headers và có thể có body.

Ví dụ `204 No Content` là thành công nhưng **không có response body**. Response cho `HEAD` cũng không mang body; một client cố parse mọi response thành JSON sẽ lỗi dù giao thức được tuân thủ.

## 6. Các phần phối hợp để hình thành hợp đồng API

Ta xem đường đi logic của một request giữ hàng:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client bán hàng
    participant G as Gateway
    participant W as API kho
    participant D as Database
    C->>G: POST /v1/reservations?channel=web
    Note over C,G: Headers: Authorization, Content-Type, Idempotency-Key
    Note over C,G: Body: mã đơn, kho, SKU, quantity
    G->>W: Chuyển request theo method + target + chính sách
    W->>W: Kiểm tra quyền và schema body
    W->>D: Lưu yêu cầu giữ hàng
    D-->>W: Kết quả
    W-->>G: 201 Created + Location + JSON
    G-->>C: Response
```

Từ góc nhìn consumer, từng phần có một mục đích kiểm chứng riêng:

| Nếu thay đổi... | Hậu quả có thể xảy ra | Cách phân tích |
| --- | --- | --- |
| `POST` thành `GET` | Ý định đổi từ tạo/xử lý sang đọc; route có thể không hỗ trợ | Kiểm tra method đúng hợp đồng và `405 Method Not Allowed` khi phù hợp |
| `/v1/reservations` thành `/v1/reservation` | Request nhắm route khác; có thể trả `404` | Kiểm tra request target và route |
| `?channel=web` thành `?channel=partner` | Metadata của nghiệp vụ/phân loại nguồn có thể thay | Xem hợp đồng định nghĩa query và quyền liên quan |
| Bỏ `Authorization` | Caller chưa cung cấp credential theo cơ chế dùng | Có thể nhận `401 Unauthorized` |
| Gửi `Content-Type: text/plain` nhưng body JSON | Server có thể không chấp nhận media type được công bố | Có thể nhận `415 Unsupported Media Type` |
| Bỏ `warehouseId` trong body | Không còn đủ dữ liệu để kiểm tra/quyết định kho | Lỗi validation theo hợp đồng, chẳng hạn `422` |
| Dùng `quantity: -2` | Body có thể là JSON hợp cú pháp nhưng vi phạm nghiệp vụ | Lỗi validation/nghiệp vụ và không tạo giữ hàng |
| Gửi lại `POST` sau timeout | Có thể tạo bản ghi thứ hai nếu provider không chống trùng | Dùng idempotency theo cam kết hoặc tra cứu kết quả |

**Không thể chỉ nhìn một trường để khẳng định toàn bộ hành vi.** Ví dụ, `Content-Type: application/json` không chứng minh body hợp lệ; `Authorization` không chứng minh người gọi có quyền tại kho đích; method `POST` không chứng minh server đã tạo thành công.

## 7. Những nhầm lẫn cần tránh khi thiết kế tích hợp

### Nhầm 1 — “Method là tên endpoint”

Sai. Method biểu diễn hành động HTTP, còn endpoint mô tả điểm truy cập/route và hợp đồng tương ứng. `GET /v1/reservations` khác `POST /v1/reservations` dù cùng path.

### Nhầm 2 — “Request target là toàn bộ URL”

Không luôn đúng. Trong HTTP/1.1 origin-form, target thường chỉ có path và query; authority nằm ở `Host`. HTTP/2/3 truyền các giá trị qua pseudo-headers. Cần hiểu định dạng cụ thể khi đọc log hoặc proxy.

### Nhầm 3 — “Mọi thứ sau dấu ? đều là header”

Sai. `?status=reserved` là **query của URI**, không phải header. Header xuất hiện dưới dạng trường riêng. Chúng có vị trí, cách mã hóa và tác động lên cache/log khác nhau.

### Nhầm 4 — “Content-Type: application/json nghĩa là server phải trả JSON”

Sai. `Content-Type` của request nói media type của **body đang gửi**. `Accept` là cơ chế để client mô tả media type **mong nhận**. Response thực tế còn tùy server và mã status.

### Nhầm 5 — “Không có body thì request sai”

Sai. Nhiều lời gọi `GET`, `HEAD`, `DELETE` hợp lệ không có body. Ngược lại, `POST` với body rỗng có thể hợp lệ hoặc không theo hợp đồng endpoint.

### Nhầm 6 — “Đã có JSON đúng cú pháp nghĩa là đã đúng hợp đồng”

Sai. JSON đúng cú pháp vẫn có thể thiếu trường, sai loại dữ liệu, vượt giới hạn hoặc vi phạm quyền và quy tắc nghiệp vụ. Validator/schema và server phải kiểm tra các ràng buộc đó.

### Nhầm 7 — “Timeout nghĩa là POST chắc chắn chưa được thực thi”

Sai. Client có thể timeout **sau khi server đã ghi thành công nhưng response bị mất**. Không retry thao tác có side effect một cách mù quáng; cần chiến lược idempotency hoặc đối soát đã thống nhất.

## 8. Thực hành với thông điệp HTTP

Cho request:

```http
PATCH /v1/reservations/res_8472?notify=false HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "res-v3"

{"note":"Khách yêu cầu giao buổi chiều"}
```

Giả sử hợp đồng hỗ trợ `PATCH` với JSON Merge Patch (RFC 7396) và trường `note`. Hãy phân loại:

1. **Method là gì?** — `PATCH`; yêu cầu cập nhật một phần tài nguyên theo quy tắc của API.
2. **Request target là gì?** — `/v1/reservations/res_8472?notify=false`; path định danh bản giữ hàng, query là tham số `notify` theo hợp đồng.
3. **Header nào mô tả body đang gửi?** — `Content-Type: application/merge-patch+json`.
4. **Header nào mô tả kiểu response mong nhận?** — `Accept: application/json`.
5. **Body nằm ở đâu, chứa gì?** — Khối JSON sau dòng trống, cập nhật trường `note`.
6. **Header nào hỗ trợ tránh ghi đè thay đổi mới của người khác?** — `If-Match: "res-v3"`; nếu ETag không còn phù hợp, server có thể trả `412 Precondition Failed`.
7. **Nếu client chuyển `notify=false` vào body mà không sửa hợp đồng, kết quả có tương đương không?** — Không có bảo đảm; server đang đọc tham số từ query, còn schema body có thể từ chối trường lạ hoặc hiểu nội dung khác.

### Ví dụ thao tác với công cụ HTTP

Khi kiểm tra thực tế, có thể dùng `curl` để quan sát method, request target, headers và body theo cùng một cách có hệ thống. Lệnh sau **chỉ là minh họa cú pháp**, tên miền `.example` không phải API để gọi thật:

```bash
curl --include --request POST \
  'https://api.warehouse.example/v1/reservations?channel=web' \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --header 'Idempotency-Key: checkout-demo-1' \
  --data '{"externalOrderId":"order-demo-1","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":2}]}'
```

Lệnh không có `Authorization` nên nếu API thật yêu cầu đăng nhập, nó có thể trả lỗi xác thực. Khi thử với credential thật, không đưa token lên terminal history, log chia sẻ hoặc báo cáo học tập. Đối với request có tác dụng phụ, chỉ chạy trên môi trường và dữ liệu được phép thử.

## 9. Checklist khi đọc hoặc viết một endpoint mới

Trước khi công bố hợp đồng API, kiểm tra từng phần:

| Phần | Câu hỏi cần được trả lời |
| --- | --- |
| **Method** | Hành động là đọc, tạo, thay thế, cập nhật phần hay xóa? Có safe/idempotent không? |
| **Request target** | Path/ID/query định nghĩa gì? Mã hóa ký tự ra sao? Có version và phân trang không? |
| **Headers** | Cần xác thực gì, kiểm soát cache/idempotency/phiên bản ra sao, `Content-Type` và `Accept` hỗ trợ những giá trị nào? |
| **Message body** | Có bắt buộc không? Schema, giới hạn, null/empty, kiểu số, đơn vị, trường không nhận diện và quy tắc validation thế nào? |
| **Response tương ứng** | Status, headers, body thành công/lỗi ra sao; `204` hoặc `HEAD` có body không? |
| **Lỗi mạng và retry** | Timeout/không nhận response thì consumer tra cứu hoặc gửi lại theo cơ chế nào? |
| **Bảo mật, hiệu năng, tương thích** | Đúng quyền tài nguyên, giới hạn header/body, pagination và khả năng tiếp tục hỗ trợ client cũ thế nào? |

## Ghi nhớ

**Method = muốn làm gì. Request target = nhắm tới đâu. Headers = thông tin điều khiển và siêu dữ liệu. Message body = dữ liệu nội dung được truyền (nếu có).** Trong HTTP/1.1, method và request target nằm ở request line, headers đứng trước dòng trống, còn body đứng sau; HTTP/2 và HTTP/3 biểu diễn khác ở tầng truyền nhưng giữ nguyên ý nghĩa logic.

Khi thiết kế API giữa các hệ thống, cả bốn phần phải cùng tuân một hợp đồng: method đúng ngữ nghĩa, target định danh đúng tài nguyên, headers rõ điều kiện xử lý, body đúng schema nghiệp vụ. Nhờ đó, consumer và provider có thể phân biệt lỗi HTTP, lỗi dữ liệu, lỗi quyền và sự cố mạng, đồng thời thiết kế retry, khả năng tương thích và bảo mật phù hợp với nhu cầu tích hợp.
