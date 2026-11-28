# Phân biệt URL, URI, endpoint và base URL

## 1. Bốn khái niệm thường xuất hiện trong cùng một lời gọi API

Khi tích hợp hệ thống, chúng ta thường nghe những câu như “lấy URL của API”, “gọi endpoint tạo đơn”, “đổi base URL sang môi trường thử nghiệm” hoặc “ghi URI trong tài liệu”. Các cách nói này có liên quan nhưng **không chỉ cùng một khái niệm**. Phân biệt đúng giúp hai nhóm phát triển thống nhất đích truy cập, tài nguyên, thao tác, đường dẫn tương đối và cách triển khai nhiều môi trường.

Xét một hệ thống quản lý đơn hàng:

```text
Base URL:       https://api.shop.example/v1
Đường dẫn:      /orders/ORD-1042
URL đầy đủ:     https://api.shop.example/v1/orders/ORD-1042
Endpoint đọc:   GET    /orders/{orderId}
Endpoint sửa:   PATCH  /orders/{orderId}
```

Hai endpoint đọc và sửa có thể cùng dùng **một URL tài nguyên**, nhưng khác **HTTP method** và hợp đồng xử lý. `https://api.shop.example/v1` là tiền tố dùng để xây dựng các URL endpoint trong ví dụ này. URL đầy đủ cũng là một URI theo cách phân loại thông dụng của RFC 3986.

| Thuật ngữ | Vai trò chính | Ví dụ | Câu hỏi giúp nhận diện |
| --- | --- | --- | --- |
| **URI** (*Uniform Resource Identifier*) | Định danh một tài nguyên theo cú pháp chuẩn. | `https://api.shop.example/v1/orders/ORD-1042`, `urn:isbn:9780131103627` | “Định danh tài nguyên này được biểu diễn như thế nào?” |
| **URL** (*Uniform Resource Locator*) | URI biểu diễn vị trí/cách truy cập tài nguyên, thường qua một scheme như HTTPS. | `https://api.shop.example/v1/orders/ORD-1042` | “Dùng địa chỉ nào để truy cập?” |
| **Endpoint** | Điểm giao tiếp/chức năng mà một dịch vụ công bố; trong tài liệu API HTTP thường xác định bằng **method + path** trong phạm vi một server. | `GET /orders/{orderId}` trên server `/v1` | “Client gọi thao tác nào theo hợp đồng API?” |
| **Base URL** | Địa chỉ cơ sở/tiền tố chung để tạo URL cụ thể hoặc giải quyết URL tương đối. | `https://api.shop.example/v1` | “Các lời gọi API bắt đầu từ đâu?” |

**Lưu ý về cách dùng từ:** endpoint đôi khi được dùng để chỉ cả URL đầy đủ, ví dụ “payment webhook endpoint URL”. Trong tài liệu thiết kế API, nên ghi rõ **method, path, base URL và mô tả hành vi** để tránh tranh luận về một từ đơn lẻ.

## 2. URI: khái niệm rộng nhất

Theo [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986), URI là chuỗi ký tự dùng để định danh một tài nguyên. Cú pháp tổng quát là:

```text
scheme ":" hier-part [ "?" query ] [ "#" fragment ]
```

Một URI HTTP(S) điển hình có dạng:

```text
https://api.shop.example:8443/v1/orders/ORD-1042?expand=items#details
└─┬─┘   └──────────┬─────────┘└──────────┬─────────┘└──────┬──────┘└──┬──┘
scheme           authority             path             query       fragment
```

Các thành phần có vai trò khác nhau:

- **Scheme** (`https`): quy định cơ chế truy cập/diễn giải URI.
- **Authority** (`api.shop.example:8443`): chứa host và cổng (nếu được chỉ định), giúp xác định đích mạng.
- **Path** (`/v1/orders/ORD-1042`): đường dẫn theo quy ước của máy chủ, thường định danh tài nguyên hoặc nhóm tài nguyên.
- **Query** (`expand=items`): truyền tham số bổ sung theo quy tắc mà dịch vụ công bố.
- **Fragment** (`details`): tham chiếu một phần biểu diễn ở phía client; fragment **không được gửi trong HTTP request target**.

Không phải URI nào cũng là URL truy cập web:

```text
urn:isbn:9780131103627
mailto:support@example.org
https://api.shop.example/v1/orders
```

`urn:` chủ yếu định danh theo không gian tên; `mailto:` có cách sử dụng khác HTTPS. Chúng vẫn nằm trong họ cú pháp URI. Một URI có thể định danh tài nguyên mà không chỉ trực tiếp một máy chủ HTTP có thể gửi request đến.

Một điểm dễ lẫn: `/v1/orders/ORD-1042` là một **URI reference tương đối**, chưa phải URI tuyệt đối có scheme. Nó cần một URI cơ sở để giải quyết thành địa chỉ tuyệt đối. Những tài liệu chỉ ghi path thường ngầm dựa vào server hoặc base URL đã công bố.

## 3. URL: địa chỉ để xác định nơi và cách truy cập

URL là thuật ngữ thường dùng cho địa chỉ tài nguyên có thể được truy cập bằng một cơ chế cụ thể, chẳng hạn HTTPS:

```text
https://api.shop.example/v1/orders/ORD-1042?expand=items
```

Ở đây, scheme và authority cho biết client dùng HTTPS đến host nào, còn path và query chỉ ra tài nguyên cùng tham số yêu cầu. Trong cách mô tả thường dùng của RFC 3986, URL là một trường hợp của URI; **không phải mọi URI đều là URL HTTP**.

Trong ứng dụng web, các API `URL` và `URLSearchParams` tuân theo [WHATWG URL Standard](https://url.spec.whatwg.org/), có một số quy tắc phân tích và chuẩn hóa cụ thể cho trình duyệt. Vì thế, khi triển khai thực tế, nên giao việc phân tích URL cho **thư viện URL chuẩn** của môi trường chạy, thay vì tự tách chuỗi bằng dấu `:` hoặc `/`.

Ví dụ, các URL sau không nên coi là có cùng tác dụng khi chưa hiểu hợp đồng máy chủ:

```text
https://api.shop.example/v1/orders
https://api.shop.example/v1/orders/
https://api.shop.example/v1/Orders
https://api.shop.example/v1/orders?status=paid
```

Path có dấu gạch chéo cuối hoặc khác chữ hoa có thể được định tuyến khác nhau; query có thể thay đổi nội dung biểu diễn, kết quả lọc hoặc cache key. Ngược lại, URL có thể chứa fragment như `#overview` nhưng fragment không trở thành tham số xử lý ở backend.

**URL chưa đủ để mô tả một lời gọi API hoàn chỉnh.** Client còn cần biết method, headers, request body, cơ chế xác thực, loại response và cách xử lý lỗi.

## 4. Endpoint: thao tác hoặc điểm giao tiếp theo hợp đồng API

Trong API HTTP, một cách mô tả endpoint hữu ích và chính xác trong tài liệu là **HTTP method + mẫu path**, được hiểu trong phạm vi một server hoặc base URL. Ví dụ:

| Endpoint trong tài liệu | URL ví dụ | Ý nghĩa theo hợp đồng giả định |
| --- | --- | --- |
| `GET /orders` | `https://api.shop.example/v1/orders` | Liệt kê đơn hàng, có thể hỗ trợ lọc/phân trang. |
| `POST /orders` | `https://api.shop.example/v1/orders` | Tạo đơn hàng. |
| `GET /orders/{orderId}` | `https://api.shop.example/v1/orders/ORD-1042` | Đọc một đơn hàng. |
| `PATCH /orders/{orderId}` | `https://api.shop.example/v1/orders/ORD-1042` | Cập nhật một phần đơn hàng. |
| `DELETE /orders/{orderId}` | `https://api.shop.example/v1/orders/ORD-1042` | Yêu cầu xóa đơn hàng, nếu nghiệp vụ cho phép. |

Cụm `{orderId}` là **path parameter trong mẫu tài liệu**, không phải chuỗi gửi nguyên văn khi gọi thật. Client thay nó bằng một giá trị đã được mã hóa phù hợp, ví dụ `ORD-1042`.

Một ví dụ request và response của endpoint đọc:

```http
GET /v1/orders/ORD-1042?expand=items HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-1042",
  "status": "paid",
  "total": 125000,
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
```

Cùng path đó, nếu API hỗ trợ `PATCH`, request sẽ có method và có thể có body, header khác. Cùng URL không có nghĩa là cùng **hành vi**.

Một endpoint có thể được mô tả đầy đủ hơn bằng:

1. Method, mẫu path và mục đích nghiệp vụ.
2. Các path/query parameters, headers và yêu cầu xác thực.
3. Schema request body, các trạng thái HTTP và schema response.
4. Quy tắc lỗi, tính idempotent, giới hạn tốc độ, phân trang hoặc timeout khi liên quan.

**Endpoint và tài nguyên** cũng không đồng nghĩa tuyệt đối: `/orders/ORD-1042` có thể định danh tài nguyên đơn hàng; `GET` và `PATCH` là những thao tác được phép thực hiện trên tài nguyên ấy. Một ứng dụng RPC dùng HTTP có thể có endpoint như `POST /payments/authorize`; cách thiết kế này cần mô tả rõ semantics của thao tác, không chỉ tên path.

## 5. Base URL: địa chỉ cơ sở để ghép hoặc giải quyết đường dẫn

Base URL thường gom các phần lặp lại ở nhiều endpoint: **scheme + authority**, và đôi khi thêm một **path prefix** cho API, ví dụ `/v1`.

```text
Production base URL:  https://api.shop.example/v1
Sandbox base URL:     https://sandbox-api.shop.example/v1

Endpoint:            GET /orders/{orderId}
URL thực tế:         https://api.shop.example/v1/orders/ORD-1042
```

Trong tài liệu API, cách ghi này có nghĩa **ghép base URL và mẫu path endpoint theo quy ước đã công bố**. Base URL giúp chuyển môi trường mà không phải định nghĩa lại mọi endpoint. Base URL cũng có thể khác theo khu vực (`https://eu-api...`), phiên bản (`/v2`) hoặc gateway.

Base URL không nhất thiết là một endpoint riêng có nghiệp vụ: gửi `GET https://api.shop.example/v1` có thể trả thông tin dịch vụ, chuyển hướng hoặc `404`, tùy server. Không nên suy luận rằng có base URL thì sẽ có một thao tác `GET /v1`.

### 5.1. Ghép path theo hợp đồng khác với giải quyết URL tương đối

Đây là lỗi quan trọng khi lập trình. Xét base URL:

```text
https://api.shop.example/v1
```

Các biểu thức JavaScript sau **không** cho kết quả giống nhau:

```javascript
new URL("orders", "https://api.shop.example/v1").href;
// https://api.shop.example/orders

new URL("orders", "https://api.shop.example/v1/").href;
// https://api.shop.example/v1/orders

new URL("/orders", "https://api.shop.example/v1/").href;
// https://api.shop.example/orders

new URL("../orders", "https://api.shop.example/v1/").href;
// https://api.shop.example/orders
```

Giải thích:

- Base URL **không có `/` ở cuối** được xem là có segment cuối giống tên tài nguyên/tệp. URI tương đối `orders` **thay thế** `v1`.
- Base URL **có `/` ở cuối** được xem là thư mục cơ sở. URI tương đối `orders` được nối sau `/v1/`.
- URI reference bắt đầu bằng `/` trỏ đến **gốc path của host**, nên bỏ qua tiền tố `/v1/`.
- `..` đưa đường dẫn lên một cấp, cũng khiến `/v1/` bị bỏ qua trong ví dụ này.

Các tài liệu như OpenAPI thường diễn đạt đường dẫn endpoint theo **quy tắc ghép riêng của OpenAPI**, trong khi `new URL(relative, base)` làm việc theo thuật toán giải quyết URI/URL tương đối. Cần biết mình đang dùng cơ chế nào; đừng lẫn hai cơ chế rồi tự tin rằng `/v1` sẽ luôn được giữ.

### 5.2. Cách xây URL trong client đáng tin cậy hơn

Khi ứng dụng chọn base URL có dấu `/` cuối và dùng các path tương đối không có `/` đầu, có thể tạo URL an toàn bằng đối tượng URL:

```javascript
const baseUrl = "https://api.shop.example/v1/";
const orderId = "ORD-1042";

const url = new URL(`orders/${encodeURIComponent(orderId)}`, baseUrl);
url.searchParams.set("expand", "items");

console.log(url.href);
// https://api.shop.example/v1/orders/ORD-1042?expand=items
```

Nếu ID đến từ nguồn bên ngoài, phải biết hợp đồng path chấp nhận ký tự nào. `encodeURIComponent` giúp mã hóa dữ liệu một segment, nhưng một số proxy/backend có chính sách riêng cho dấu `/` được mã hóa (`%2F`). Với ID có thể chứa ký tự phân cách, đôi khi nên chọn một mã định danh an toàn cho path hoặc thiết kế API sao cho không xảy ra nhập nhằng.

Tránh ghép query bằng nối chuỗi vì `&`, `#`, `+`, khoảng trắng và ký tự Unicode có thể làm thay đổi cách phân tích. `URLSearchParams` sẽ mã hóa theo quy tắc form URL-encoded; ví dụ khoảng trắng có thể thành `+` và dấu `+` trong giá trị thành `%2B`.

## 6. Đặt bốn khái niệm lên một bản đồ yêu cầu

```mermaid
flowchart TB
    B[Base URL: https://api.shop.example/v1] --> U[URL đầy đủ: https://api.shop.example/v1/orders/ORD-1042]
    P[Path: /orders/ORD-1042] --> U
    U --> I[URI: định danh tài nguyên theo cú pháp URI]
    E1[Endpoint: GET /orders/{orderId}] --> U
    E2[Endpoint: PATCH /orders/{orderId}] --> U
    E1 --> R1[Đọc đơn hàng]
    E2 --> R2[Cập nhật đơn hàng]
```

Sơ đồ minh họa **một URL tài nguyên được sử dụng bởi nhiều thao tác endpoint**. Các thao tác được định nghĩa trong hợp đồng API của cùng dịch vụ; không phải cứ biết URL là có thể tùy ý gọi mọi HTTP method.

Một điểm nữa: query được thêm vào URL khi gọi cụ thể, chẳng hạn:

```text
GET https://api.shop.example/v1/orders?status=paid&page=2
```

Đây vẫn là lời gọi endpoint `GET /orders` với query parameters. Việc các giá trị `status`, `page` có hợp lệ, mặc định ra sao, tác động đến kết quả và cache thế nào phải do **hợp đồng endpoint** định nghĩa. Fragment như `#page=2` không thay thế query vì fragment không được truyền đến server trong HTTP request target.

## 7. Cách tài liệu OpenAPI thể hiện server và endpoint

Ví dụ OpenAPI 3.1 tối giản (dữ liệu giả định):

```yaml
openapi: 3.1.0
info:
  title: Shop Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
    description: Production
  - url: https://sandbox-api.shop.example/v1
    description: Sandbox
paths:
  /orders:
    get:
      summary: Liệt kê đơn hàng
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [paid, pending]
      responses:
        '200':
          description: Danh sách đơn hàng
    post:
      summary: Tạo đơn hàng
      responses:
        '201':
          description: Đã tạo đơn hàng
  /orders/{orderId}:
    get:
      summary: Đọc đơn hàng
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Chi tiết đơn hàng
        '404':
          description: Không tìm thấy đơn hàng
```

Trong ví dụ trên:

- `servers[].url` mô tả **server URL**, thường được nhóm dùng như base URL.
- `paths` định nghĩa mẫu path sau tiền tố server; `get`, `post` định nghĩa các **operation** HTTP riêng.
- `parameters` quy định tham số nằm ở `path` hay `query`; tên và kiểu tham số là một phần của hợp đồng.
- `responses` quy định những kết quả kỳ vọng, giúp client hiểu cách xử lý.

Đối với `servers[].url = https://api.shop.example/v1`, path `/orders/{orderId}` có thể được hiểu qua quy tắc của OpenAPI là URL endpoint `https://api.shop.example/v1/orders/{orderId}` trước khi thay `orderId`. Hãy phân biệt việc diễn giải một tài liệu OpenAPI với chạy `new URL('/orders/...', base)` trong JavaScript; cách sau sẽ tạo URL từ gốc host và bỏ `/v1`.

Nếu công ty dùng API gateway để ánh xạ `/v1/orders` đến một dịch vụ nội bộ `/orders`, sự ánh xạ ấy thuộc **cấu hình định tuyến**. Đối tác bên ngoài vẫn cần nhìn thấy một base URL và các endpoint nhất quán theo hợp đồng đã công bố.

## 8. Các tình huống tích hợp điển hình

### 8.1. Đổi từ sandbox sang production

```text
Sandbox:     https://sandbox-api.shop.example/v1/orders
Production:  https://api.shop.example/v1/orders
```

Hai URL có cùng path nhưng **khác authority** và có thể đi đến những tập dữ liệu, tài khoản, khóa xác thực hoặc chính sách mạng khác nhau. Nên cấu hình base URL theo môi trường, đồng thời dùng credential tương ứng. Đừng suy rằng chỉ đổi host là toàn bộ hành vi và dữ liệu hai môi trường giống nhau.

### 8.2. Chuyển phiên bản API

```text
https://api.shop.example/v1/orders
https://api.shop.example/v2/orders
```

Ở đây version nằm trong **path prefix** của base URL, không phải là một scheme mới. Đây là một cách phiên bản hóa, không phải yêu cầu bắt buộc của URI hoặc HTTP. Có API chọn header hoặc cách khác; điều quan trọng là tài liệu nêu rõ điều kiện tương thích và thời hạn hỗ trợ.

### 8.3. Webhook callback URL

```text
Callback URL: https://partner.example.org/webhooks/order-status
```

Đối tác cung cấp URL nơi họ nhận sự kiện. Để mô tả **webhook endpoint** đầy đủ, hợp đồng cần thêm method thường dùng (ví dụ `POST`), schema payload, chữ ký xác minh, cách phản hồi, retry và yêu cầu idempotency. Bản thân callback URL chưa nói server sẽ xác thực sự kiện như thế nào.

### 8.4. Cùng host, nhiều API

```text
https://api.example.org/catalog/v1/products
https://api.example.org/billing/v1/invoices
```

Hai API dùng chung host nhưng có thể có **base URL khác nhau**: `/catalog/v1` và `/billing/v1`. Chỉ biết domain `api.example.org` chưa đủ để sinh URL đúng. Nếu SDK tự điền sai prefix, yêu cầu có thể rơi vào tuyến khác hoặc trả `404`.

## 9. Lỗi nhầm lẫn phổ biến và cách phòng tránh

| Tình huống | Nguyên nhân | Cách phòng tránh |
| --- | --- | --- |
| Gọi `new URL('/orders', 'https://api.example.org/v1/')` và bị mất `/v1` | Path bắt đầu `/` luôn tính từ gốc host khi giải quyết URL tương đối. | Dùng `'orders'` với base URL kết thúc `/`, hoặc tuân theo cơ chế ghép của SDK. |
| Coi `GET /orders` và `POST /orders` là cùng một thao tác | Chỉ đối chiếu URL, bỏ qua HTTP method. | Mô tả mỗi operation rõ method, tham số, body, response. |
| Đưa `#page=2` vào URL rồi mong backend phân trang | Fragment không đi vào HTTP request target. | Dùng `?page=2` hoặc cursor theo hợp đồng. |
| Tự gắn access token vào `?token=...` | URL dễ đi vào history, access log, proxy log hoặc telemetry. | Dùng header xác thực thích hợp qua HTTPS; không để bí mật trong URL. |
| Tự nối `base + path` tạo `//` hoặc thiếu `/` | Không quy định rõ tiền tố, dấu `/` đầu/cuối và quy tắc ghép. | Dùng URI resolver hoặc SDK thống nhất; có kiểm tra URL đầu ra. |
| Cho phép server tải một URL bất kỳ do client nhập | URL ngoài có thể dẫn đến IP nội bộ, metadata service hoặc redirect không an toàn (SSRF). | Parse URL, giới hạn scheme/host/port và địa chỉ đích; kiểm tra redirect và DNS theo chính sách. |
| Đổi `/v1` thành `/v2` mà không kiểm tra client | Version trong base URL có thể thay đổi endpoint và schema. | Quản lý tương thích, tài liệu di trú, test hợp đồng giữa các bên. |

Những quy tắc này liên quan trực tiếp đến **bảo mật, độ tin cậy, hiệu năng và tương thích** của hệ thống tích hợp. Sai base URL có thể làm lộ yêu cầu sang môi trường khác; sai cách ghép path dẫn đến lỗi định tuyến; sai query ảnh hưởng kết quả lọc và cache; sai cách gọi endpoint có thể tạo hoặc thay đổi dữ liệu ngoài ý định.

### 9.1. Phân tích URL an toàn thay vì đối chiếu chuỗi

Giả sử một server chỉ được phép gọi tài nguyên đối tác tại `partner.example.org`. Đoạn mã sau **không đủ an toàn**:

```javascript
const allowed = rawUrl.startsWith("https://partner.example.org");
// Có thể chấp nhận https://partner.example.org.evil.example/path
```

Cách tiếp cận đúng là parse URL và so sánh thành phần:

```javascript
const target = new URL(rawUrl);
const validOrigin = target.protocol === "https:" &&
  target.hostname === "partner.example.org" &&
  (target.port === "" || target.port === "443");

if (!validOrigin) {
  throw new Error("Không chấp nhận đích URL này");
}
```

Đây chỉ là **ví dụ kiểm tra origin**, chưa phải cơ chế phòng chống SSRF hoàn chỉnh. Khi máy chủ thực sự đi lấy URL do bên ngoài cung cấp, còn phải xử lý DNS, IP nội bộ, chuyển hướng và các chính sách mạng. URL cho biết địa chỉ; hệ thống vẫn phải kiểm tra đích đó có **được phép truy cập** hay không.

## 10. Quy ước tài liệu API nên thống nhất ngay từ đầu

Khi viết hợp đồng cho đối tác tích hợp, nên có đủ thông tin như sau:

| Mục tài liệu | Ví dụ công bố |
| --- | --- |
| Base URL production | `https://api.shop.example/v1` |
| Base URL sandbox | `https://sandbox-api.shop.example/v1` |
| Endpoint | `GET /orders/{orderId}` |
| Path parameter | `orderId`: chuỗi, bắt buộc, ví dụ `ORD-1042` |
| Query parameter | `expand`: tùy chọn, giá trị `items` |
| Authentication | `Authorization: Bearer <token>` qua HTTPS |
| Request/response | HTTP method, headers, schema JSON, HTTP status và mã lỗi nghiệp vụ |
| Compatibility | Quy ước phiên bản, thay đổi có thể phá vỡ client, thời hạn hỗ trợ |

Ngoài thông tin kể trên, cần xác định **quy tắc tạo URL** trong SDK hoặc đoạn mã mẫu: base URL có dấu `/` cuối hay không, endpoint path có dấu `/` đầu hay không, việc encode path/query thực hiện ở lớp nào. Những chi tiết tưởng nhỏ này dễ gây lỗi khi có reverse proxy, load balancer, API gateway hoặc thư viện HTTP khác nhau.

## 11. Bài tập vận dụng

**Bài 1.** Hệ thống cung cấp `https://api.shop.example/v1`, `GET /customers/{customerId}` và `POST /customers`. Hãy xác định base URL, hai endpoint, URL thực tế để đọc khách hàng `C-07`. Hai endpoint có nhất thiết dùng hai host khác nhau không?

**Bài 2.** Một lập trình viên chạy đoạn mã sau và nhận URL thiếu `/v1`. Hãy giải thích và sửa:

```javascript
new URL("/orders/ORD-1042", "https://api.shop.example/v1/").href;
```

**Bài 3.** Nhận định nào đúng? “Khi gửi `GET https://api.shop.example/v1/orders?status=paid#section`, server nhận được fragment `section` và dùng nó để lọc dữ liệu.”

**Bài 4.** Vì sao chỉ công bố `https://api.shop.example/v1/orders` mà không ghi HTTP method, query, header xác thực và schema response thì chưa đủ làm hợp đồng API?

<details>
<summary>Đáp án tham khảo</summary>

1. Base URL là `https://api.shop.example/v1`. Hai endpoint là `GET /customers/{customerId}` và `POST /customers`. URL đọc `C-07` là `https://api.shop.example/v1/customers/C-07`. Chúng có thể dùng cùng host và cùng base URL.
2. `'/orders/ORD-1042'` là đường dẫn từ gốc host, vì thế bỏ `/v1/`. Với base URL kết thúc `/`, dùng `new URL('orders/ORD-1042', 'https://api.shop.example/v1/')` để giữ tiền tố `/v1/`.
3. Sai. Fragment `section` không được gửi trong HTTP request target. Server nhận path `/v1/orders` và query `status=paid`.
4. Một URL có thể phục vụ nhiều operation; thiếu method không biết thao tác nào được hỗ trợ; thiếu schema và quy tắc lỗi/xác thực thì client không thể gọi và xử lý response an toàn, ổn định.

</details>

## 12. Tham khảo và điểm cần nhớ

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): định nghĩa URI, thành phần và cơ chế giải quyết reference tương đối.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa resource, phương thức HTTP, target URI và HTTPS.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, request target và cú pháp thông điệp HTTP/1.1.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): thuật toán phân tích và chuẩn hóa URL, `URL` và `URLSearchParams`.
- [OpenAPI Specification 3.1 — Server Object và Paths Object](https://spec.openapis.org/oas/v3.1.0.html): cách mô tả server, path và operation trong hợp đồng API.

Khi đọc tài liệu hoặc debug một tích hợp, hãy xác định rõ: **URI/URL nào định danh và truy cập tài nguyên, base URL nào đang áp dụng, và endpoint nào được gọi theo method cùng hợp đồng cụ thể**. Trả lời đúng ba điều này là nền tảng để thiết kế và triển khai API giao tiếp giữa các hệ thống nhất quán.
