# Ví dụ xuyên suốt: tra cứu sản phẩm và gửi yêu cầu đặt hàng

## 1. Bức tranh tổng thể: một lượt mua hàng đi qua những hệ thống nào?

Một khách hàng mở ứng dụng bán hàng, tìm một cuốn sổ tay mã `NOTE-42`, xem giá và số lượng còn lại, sau đó đặt mua hai cuốn. Ở phía sau giao diện có thể là nhiều dịch vụ:

- **Ứng dụng khách (client):** nhận thao tác người dùng, gửi HTTP request, hiển thị HTTP response.
- **Dịch vụ sản phẩm:** quản lý thông tin, giá hiển thị và dữ liệu tồn kho phục vụ tra cứu.
- **Dịch vụ đơn hàng:** kiểm tra điều kiện đặt hàng, xác nhận giá và khả năng đáp ứng, rồi tạo đơn hàng.
- **API gateway/reverse proxy (nếu có):** nhận request từ bên ngoài và định tuyến tới dịch vụ liên quan.

Không nhất thiết mọi hệ thống đều có chung cơ sở dữ liệu hoặc cùng công nghệ triển khai. HTTP cho chúng một giao diện giao tiếp thống nhất: **URL xác định đích, method diễn đạt ý định, header và body mang dữ liệu, status code cùng response mô tả kết quả**.

Trong bài này, ta đi qua **một kịch bản duy nhất từ lúc tra cứu đến khi nhận kết quả đặt hàng**, đồng thời quan sát các tình huống dữ liệu đã cache, chuyển hướng, sai định dạng, lỗi server và mất kết nối. Những endpoint, ID, dữ liệu và token sau đây hoàn toàn **giả định**, dùng để hiểu hành vi HTTP; chúng không đại diện cho một API đang hoạt động.

### Hợp đồng API giả định

| Nhu cầu | Method và endpoint | Thành công thường gặp |
|---|---|---|
| Tra cứu sổ tay | `GET /v1/products/NOTE-42?currency=VND` | `200 OK` kèm dữ liệu sản phẩm |
| Tạo đơn mua hai cuốn | `POST /v1/orders` | `201 Created` kèm ID và trạng thái đơn |
| Tra cứu đơn sau khi tạo | `GET /v1/orders/ord_1842` | `200 OK` kèm trạng thái mới nhất |
| Kiểm tra lại dữ liệu đã lưu | `GET /v1/products/NOTE-42` kèm `If-None-Match` | `200 OK` với bản mới hoặc `304 Not Modified` |

Giả định tên máy chủ API là `api.shop.example` và scheme là `https`. Miền `.example` được dành cho tài liệu; **không thử gọi các lệnh mẫu rồi kỳ vọng có server thật**.

## 2. Bản đồ hành trình request–response

```mermaid
sequenceDiagram
    autonumber
    actor U as Khách hàng
    participant C as Ứng dụng (client)
    participant G as API Gateway
    participant P as Dịch vụ sản phẩm
    participant O as Dịch vụ đơn hàng
    U->>C: Mở trang sổ tay NOTE-42
    C->>G: GET /v1/products/NOTE-42
    G->>P: Chuyển tiếp request đọc
    P-->>G: 200 OK + giá và tồn khả dụng
    G-->>C: 200 OK + JSON sản phẩm
    C-->>U: Hiển thị sản phẩm
    U->>C: Đặt mua 2 cuốn
    C->>G: POST /v1/orders + JSON + Idempotency-Key
    G->>O: Chuyển tiếp request tạo đơn
    Note over O: Xác thực, kiểm tra giá và số lượng hiện tại
    alt Đáp ứng điều kiện đặt hàng
        O-->>G: 201 Created + ID đơn hàng
        G-->>C: 201 Created + JSON đơn
        C-->>U: Hiển thị đơn đã tạo
    else Không đủ hàng
        O-->>G: 409 Conflict + chi tiết
        G-->>C: 409 Conflict
        C-->>U: Đề nghị điều chỉnh số lượng
    end
```

Điểm quan trọng nằm ở **ranh giới giữa hai lượt gọi**:

1. Lượt `GET` cung cấp **dữ liệu để hiển thị**. Giá và số lượng nhìn thấy là thông tin tại thời điểm server hoặc cache cung cấp representation đó.
2. Lượt `POST` yêu cầu **thay đổi trạng thái nghiệp vụ**. Dịch vụ đơn hàng phải kiểm tra lại điều kiện đặt hàng; không được tin tuyệt đối vào số lượng mà giao diện đã đọc từ trước.

Hai response không phải một giao dịch nguyên tử. Nếu một khách hàng khác mua hết hàng giữa hai lượt gọi, `POST` có thể thất bại dù `GET` trước đó trả `200`.

## 3. Bước 1 — client định vị tài nguyên qua URL

Địa chỉ tra cứu đầy đủ:

```text
https://api.shop.example:443/v1/products/NOTE-42?currency=VND
```

Phân tích từng thành phần:

| Thành phần | Giá trị | Vai trò |
|---|---|---|
| Scheme | `https` | Dùng HTTP trên kết nối được bảo vệ bằng TLS. |
| Host | `api.shop.example` | Tên máy chủ của dịch vụ/gateway. |
| Port | `443` | Cổng HTTPS thông dụng; có thể bỏ khỏi URL vì là mặc định. |
| Path | `/v1/products/NOTE-42` | Xác định sản phẩm cần tra cứu theo hợp đồng API. |
| Query | `currency=VND` | Yêu cầu định dạng hoặc đơn vị giá mong muốn. |

URL có thể có thêm fragment như `#details` khi xuất hiện trong ứng dụng web, nhưng **fragment không được gửi trong HTTP request**. Query có thể đi vào log, trình duyệt và cache key; không đặt mật khẩu hoặc access token trong query.

Khi client gọi URL trên, môi trường mạng có thể cần tra DNS, thiết lập hoặc tái dùng kết nối, thương lượng TLS, rồi gửi thông điệp HTTP. DNS không phải bản thân HTTP; HTTPS là HTTP được bảo vệ qua TLS/QUIC, không phải một method mới.

## 4. Bước 2 — đọc request tra cứu sản phẩm

Thông điệp HTTP/1.1 sau là ví dụ ở dạng văn bản, với body không tồn tại:

```http
GET /v1/products/NOTE-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>
```

Khi truyền thật trên HTTP/1.1, từng dòng header kết thúc bằng CRLF và phần header được phân cách với body bằng một dòng trống. Ở ví dụ này, `GET` **không có body**. Thư viện HTTP còn có thể thêm `User-Agent`, `Accept-Encoding` hoặc các header khác.

**Vì sao dùng `GET`?** Client muốn **đọc representation** của một tài nguyên. Về ngữ nghĩa HTTP, `GET` là *safe* (không chủ ý yêu cầu thay đổi trạng thái nghiệp vụ) và *idempotent* (lặp lại cùng ý định không phát sinh thêm tác động nghiệp vụ). Điều này không cấm server ghi log hoặc thống kê lượt xem.

**Các header đang nói gì?**

- `Host` xác định máy chủ đích trong HTTP/1.1.
- `Accept: application/json` cho biết client muốn nhận JSON. Đây **không phải** kiểu dữ liệu mà client đang gửi.
- `Authorization: Bearer ...` truyền credential theo hợp đồng bảo mật. Ví dụ có token giả; một API sản phẩm công khai có thể không cần header này.

Nếu bỏ `Authorization` với API yêu cầu đăng nhập, server có thể trả `401 Unauthorized`. Có xác thực nhưng không có quyền xem tài nguyên có thể dẫn đến `403 Forbidden`. Hai trường hợp này khác nhau, dù cả hai đều nằm trong nhóm `4xx`.

## 5. Bước 3 — server trả dữ liệu sản phẩm

Giả sử sản phẩm vẫn được bán, server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=20
ETag: "note42-v7"
Content-Length: 94

{"sku":"NOTE-42","name":"So tay A5","price":120000,"currency":"VND","available":3,"version":7}
```

Trong ví dụ này, body chỉ dùng ký tự ASCII, dài đúng **94 byte UTF-8**, phù hợp với `Content-Length: 94`. Ở HTTP/1.1, `Content-Length` diễn tả số byte nội dung truyền trong thông điệp khi không dùng kiểu đóng khung khác. Trên HTTP/2 và HTTP/3, cấu trúc truyền tải dùng frame nhị phân nên không có status line văn bản trên dây như ví dụ.

Đọc response theo từng lớp:

| Dữ liệu | Giải thích | Client nên làm gì? |
|---|---|---|
| `200 OK` | Request đọc được xử lý thành công theo HTTP. | Tiếp tục kiểm tra headers và body. |
| `Content-Type: application/json` | Representation đang gửi là JSON. | Parse JSON bằng thư viện phù hợp. |
| `Cache-Control: private, max-age=20` | Cho phép cache riêng tư sử dụng bản này tối đa 20 giây khi còn fresh. | Không đưa vào shared cache; tôn trọng hạn dùng. |
| `ETag: "note42-v7"` | Mã nhận diện phiên bản representation. | Lưu để có thể xác thực lại cache. |
| `price: 120000`, `currency: VND` | Giá hiển thị theo dữ liệu server vừa trả. | Hiển thị 120.000 VND mỗi cuốn. |
| `available: 3` | Số lượng khả dụng tại thời điểm representation được tạo. | Hiển thị số lượng, nhưng không xem là giữ hàng. |
| `version: 7` | Phiên bản dữ liệu giả định trong API. | Chỉ dùng theo ý nghĩa mà hợp đồng API định nghĩa. |

Với hai cuốn, client có thể **ước tính** `2 × 120000 = 240000 VND`. Tuy nhiên, giá cuối cùng, thuế, phí vận chuyển, khuyến mãi và điều kiện mua phải do phía xử lý đơn hàng xác nhận. Không cho phép client tự tuyên bố một mức tổng tiền có thẩm quyền.

### Vì sao đọc thành công không đồng nghĩa đặt hàng sẽ thành công?

Giả sử khách A vừa xem `available: 3` nhưng khách B đã đặt mua hai cuốn. Khi A gửi yêu cầu đặt hai cuốn, số lượng thực tế có thể chỉ còn một. Đây là khoảng cách thời gian giữa **đọc dữ liệu** và **thay đổi trạng thái**. Mô hình request–response giúp hai hệ thống trao đổi kết quả rõ ràng nhưng không khóa dữ liệu chỉ vì một `GET` đã diễn ra.

## 6. Bước 4 — client gửi yêu cầu tạo đơn hàng

Khách chọn số lượng `2`. Client phát sinh một yêu cầu mới:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-a8f1
Content-Length: 58

{"sku":"NOTE-42","quantity":2,"shippingMethod":"standard"}
```

Body JSON trong ví dụ dài **58 byte UTF-8**. Các thuộc tính địa chỉ, người nhận hoặc phương thức thanh toán thực tế có thể được bổ sung theo hợp đồng API, nhưng bài học cố ý dùng dữ liệu không nhạy cảm.

Phân biệt rõ các phần:

- `POST` yêu cầu tài nguyên `/v1/orders` xử lý dữ liệu gửi lên, ở đây là **tạo đơn**.
- `Content-Type: application/json` thông báo **request body gửi đi** là JSON.
- `Accept: application/json` nêu **response client mong muốn** là JSON.
- `Idempotency-Key` là header theo **quy ước riêng của API giả định**, nhằm nhận diện cùng một ý định tạo đơn nếu client phải gửi lại. Header này **không tự có tác dụng** nếu server không triển khai cơ chế lưu và khử trùng lặp.
- `Content-Length` tính bằng **byte**, không phải số ký tự hiển thị. Với Unicode tiếng Việt có dấu, byte UTF-8 có thể nhiều hơn số ký tự.

**Tại sao không gửi cả `price: 120000` như giá cuối?** Client có thể gửi một giá ước tính để so sánh nếu hợp đồng cần, nhưng **server phải tự xác định giá được chấp nhận và kiểm tra tồn kho tại thời điểm tạo đơn**. Tin hoàn toàn vào giá hoặc tồn kho do client cung cấp là sai về nghiệp vụ và bảo mật.

### Server có thể phải thực hiện nhiều bước nội bộ

```mermaid
flowchart TD
    A[Nhận POST tạo đơn] --> B{Token và quyền hợp lệ?}
    B -- Không --> C[401 hoặc 403]
    B -- Có --> D{JSON hợp lệ theo schema?}
    D -- Không --> E[400 hoặc 422]
    D -- Có --> F{Cùng Idempotency-Key đã được xử lý?}
    F -- Có --> G[Trả kết quả đã ghi nhận theo hợp đồng]
    F -- Chưa --> H[Đọc giá và kiểm tra khả năng đáp ứng]
    H --> I{Đủ hàng và quy tắc nghiệp vụ hợp lệ?}
    I -- Không --> J[409 Conflict với lỗi nghiệp vụ]
    I -- Có --> K[Tạo đơn, ghi nhận khóa chống lặp]
    K --> L[201 Created và ID đơn]
```

Sơ đồ thể hiện **một lựa chọn thiết kế API**. Cách phân loại `400`, `409` và `422`, chính sách khóa chống lặp và thời điểm giữ tồn kho phải được mô tả chính xác trong hợp đồng thực tế. Những thao tác ghi cần đảm bảo tính nhất quán bằng thiết kế dữ liệu và giao dịch phù hợp; HTTP không tự cung cấp transaction xuyên các dịch vụ.

## 7. Bước 5 — đọc response khi tạo đơn thành công

Giả sử phía đơn hàng chấp nhận hai cuốn với đơn giá `120000 VND` và tạo mã đơn `ord_1842`:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_1842
Cache-Control: no-store
Content-Length: 124

{"id":"ord_1842","status":"pending_payment","sku":"NOTE-42","quantity":2,"unitPrice":120000,"total":240000,"currency":"VND"}
```

Trong ví dụ, response JSON có độ dài **124 byte UTF-8**. Client nên đọc ít nhất ba nhóm thông tin:

1. **Status `201 Created`:** server thông báo đã tạo tài nguyên đơn hàng.
2. **Header `Location`:** cung cấp URI của tài nguyên mới (ở đây là đường dẫn tương đối theo cùng origin).
3. **Body:** có ID đơn, số lượng, đơn giá và trạng thái `pending_payment`.

**`201 Created` không có nghĩa đơn đã thanh toán hoặc đã giao thành công.** Tài nguyên đơn đã được tạo, còn `status: pending_payment` diễn đạt trạng thái **nghiệp vụ**. Client cần hiển thị đúng: “Đã tạo đơn, đang chờ thanh toán”, không biến nó thành “Thanh toán thành công”.

Client có thể dùng `GET /v1/orders/ord_1842` để hỏi trạng thái về sau. Việc đọc được đơn hàng phụ thuộc vào quyền của người gọi; ID đoán được không được trở thành cách vượt qua phân quyền.

### Nếu xử lý đơn mất nhiều thời gian

Một thiết kế khác có thể nhận yêu cầu tạo đơn và trả `202 Accepted` kèm `jobId` hoặc `statusUrl`. Khi đó server **chỉ xác nhận đã tiếp nhận để xử lý**, chưa bảo đảm đơn hàng cuối cùng đã được tạo. Client cần thăm dò endpoint trạng thái hoặc nhận callback/webhook theo hợp đồng. Đây vẫn là mô hình nhiều lượt HTTP request–response, với công việc dài được tách khỏi thời gian chờ của lời gọi đầu tiên.

## 8. Lỗi nghiệp vụ: còn một sản phẩm nhưng khách đặt hai

Giả sử tồn kho đã giảm xuống còn một ngay trước khi server nhận `POST`. Thay vì tạo đơn, hợp đồng API ví dụ trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store
Content-Length: 74

{"type":"out_of_stock","message":"Only 1 item is available","available":1}
```

Đây là JSON dài **74 byte UTF-8**. `409 Conflict` thể hiện yêu cầu xung đột với trạng thái hiện tại của tài nguyên theo thiết kế API. Server không tạo đơn trong tình huống giả định này; client nên cập nhật số lượng và hỏi người dùng có muốn chọn lại hay không.

Không phải mọi lỗi đều nên trả `409`. Dưới đây là các tình huống khác nhau trong chính luồng tra cứu/đặt hàng:

| Tình huống | Status có thể dùng | Client nên hiểu thế nào? |
|---|---|---|
| Path sản phẩm không tồn tại | `404 Not Found` | Không tìm thấy sản phẩm theo API. |
| Method không được hỗ trợ ở endpoint | `405 Method Not Allowed` | Method không hợp lệ cho tài nguyên, kiểm tra `Allow`. |
| Thiếu/sai token | `401 Unauthorized` | Cần xác thực hợp lệ theo cơ chế API. |
| Có token nhưng không có quyền | `403 Forbidden` | Người dùng không được phép thực hiện thao tác. |
| JSON sai cú pháp | `400 Bad Request` | Sửa định dạng request. |
| JSON đúng cú pháp nhưng `quantity: -2` vi phạm quy tắc | `422 Unprocessable Content`, nếu hợp đồng chọn mã này | Sửa dữ liệu nghiệp vụ, không gửi lặp y nguyên. |
| Kiểu dữ liệu request `text/plain` nhưng API chỉ nhận JSON | `415 Unsupported Media Type` | Sửa `Content-Type` và body. |
| Client yêu cầu kiểu response server không thể cung cấp | `406 Not Acceptable` | Điều chỉnh `Accept` hoặc dùng endpoint thích hợp. |
| Đặt hàng xung đột với số lượng hiện có | `409 Conflict` theo API ví dụ | Tải lại số lượng/đổi giỏ hàng. |
| Quá giới hạn tần suất | `429 Too Many Requests` | Chờ theo `Retry-After` nếu có và điều tiết request. |
| Lỗi nội bộ | `500 Internal Server Error` | Thông báo tạm lỗi, kiểm tra cách retry an toàn. |
| Dịch vụ tạm ngừng hoặc quá tải | `503 Service Unavailable` | Áp dụng retry có kiểm soát theo hợp đồng. |
| Gateway chờ upstream quá lâu | `504 Gateway Timeout` | Gateway đã gửi response lỗi; kết quả nghiệp vụ upstream vẫn có thể chưa rõ. |

**Cần tách lỗi HTTP khỏi lỗi nghiệp vụ:** status cho biết nhóm kết quả của giao tiếp, body cung cấp lý do cụ thể theo schema. Một số API trả `200` nhưng bên trong có `success: false`; khi đọc API thực tế phải tuân theo hợp đồng, nhưng việc dùng status code đúng ngữ nghĩa giúp hệ thống dễ tích hợp hơn.

## 9. Cache: vì sao sản phẩm có thể hiển thị thông tin cũ?

Tra cứu sản phẩm thường được gọi nhiều lần. Cache giúp giảm độ trễ nhưng tạo câu hỏi quan trọng: **dữ liệu được trả có còn mới không?**

Ở bước 3, response dùng:

```http
Cache-Control: private, max-age=20
ETag: "note42-v7"
```

Điều này cho phép một cache **riêng tư** tái sử dụng response khi nó còn fresh trong 20 giây theo chính sách cache áp dụng. Khi muốn xác thực bản đã lưu, client/cache có thể gửi conditional request:

```http
GET /v1/products/NOTE-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "note42-v7"
```

Nếu representation hiện tại vẫn khớp ETag, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "note42-v7"
Cache-Control: private, max-age=20
```

`304 Not Modified` **không chứa response body**; client/cache dùng lại body đã lưu. Nếu sản phẩm thay đổi, server có thể trả `200 OK` với JSON và ETag mới. Lưu ý:

- `Cache-Control: no-store` là chỉ thị không lưu response; `no-cache` **không cấm lưu**, mà yêu cầu xác thực lại trước khi tái sử dụng.
- Dữ liệu có thông tin người dùng hoặc token cần được đánh giá chính sách cache cẩn thận; `private` ngăn shared cache lưu response.
- Cache mô tả độ tươi của **representation**, không cấp quyền giữ hàng. Hệ thống phải kiểm tra lại giá và tồn kho trong `POST /orders`.
- `304` thuộc nhóm `3xx` nhưng **không phải chỉ thị chuyển người dùng sang URL khác**.

Nếu cùng một URL có nhiều ngôn ngữ hoặc media type, response có thể dùng `Vary: Accept-Language` hoặc `Vary: Accept` để cache phân biệt các biến thể tương ứng. Không nên gửi `Vary` cho một header nếu server không thực sự dùng nó để lựa chọn representation.

## 10. Content negotiation: gửi một kiểu, muốn nhận một kiểu

Trong request đặt hàng:

```http
Content-Type: application/json
Accept: application/json
```

Hai header dễ nhầm nhưng làm hai việc khác nhau:

- **`Content-Type`** mô tả media type của **body đang gửi**: client tạo đơn gửi JSON; server tạo đơn trả JSON cũng khai báo `Content-Type` của **response**.
- **`Accept`** biểu thị những media type **client muốn nhận** trong response. Nếu API hỗ trợ cả JSON và XML, `Accept` có thể giúp chọn representation.

Giả sử client gửi `Content-Type: text/plain` nhưng body là JSON và server chỉ hỗ trợ JSON. Server có thể từ chối bằng `415`. Nếu client gửi `Accept: application/xml` nhưng server không thể trả XML, phản hồi `406` có thể phù hợp. Đối với ngôn ngữ, `Accept-Language: vi` là ngôn ngữ ưu tiên; `Content-Language: vi` mô tả ngôn ngữ đã được chọn. Đối với nén dữ liệu, `Accept-Encoding`/`Content-Encoding` cho biết cách mã hóa nội dung như `gzip` hoặc `br`.

Các header này giúp hai hệ thống thỏa thuận representation mà không phải luôn tạo một endpoint riêng cho từng định dạng.

## 11. Redirect: nếu endpoint chuyển địa chỉ thì chuyện gì xảy ra?

Giả sử API di chuyển một endpoint đọc sang phiên bản mới:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.shop.example/v2/products/NOTE-42?currency=VND
```

Client có thể theo `Location` theo cấu hình thư viện. Các mã cần phân biệt:

| Status | Ý nghĩa | Với yêu cầu tạo đơn `POST` |
|---|---|---|
| `301 Moved Permanently` | Đích đã chuyển lâu dài. | Một số client theo hành vi lịch sử có thể đổi `POST` thành `GET`. |
| `302 Found` | Đích chuyển tạm thời. | Một số client theo hành vi lịch sử có thể đổi `POST` thành `GET`. |
| `303 See Other` | Xem một tài nguyên kết quả khác. | Thông thường chuyển sang `GET` (hoặc `HEAD` nếu phù hợp). |
| `307 Temporary Redirect` | Chuyển tạm, giữ method và body. | Vẫn `POST` với body ban đầu. |
| `308 Permanent Redirect` | Chuyển lâu dài, giữ method và body. | Vẫn `POST` với body ban đầu. |
| `304 Not Modified` | Bản cache vẫn hợp lệ. | Không phải chuyển URL. |

Đối với `POST /orders`, không nên dựa vào một redirect mơ hồ để đoán server có nhận/lưu đơn trước khi đổi đường hay chưa. Cần biết client tự theo redirect hay không, method/body có được giữ không, và có được phép chuyển header xác thực tới host mới không. **Không chuyển token hoặc cookie nhạy cảm sang host không đáng tin cậy.**

## 12. Lỗi truyền tải và timeout: lúc nào chưa biết đơn đã được tạo?

Một cú `POST` có thể tạo đơn thành công nhưng response bị mất. Đây là rủi ro lớn nhất nếu client cứ bấm “thử lại” mà không kiểm tra:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Dịch vụ đơn hàng
    C->>O: POST /v1/orders, Idempotency-Key: checkout-a8f1
    Note over O: Tạo ord_1842 và ghi nhận khóa
    O--xC: 201 Created bị mất trên đường truyền
    Note over C: Timeout: chưa biết tạo đơn thành công hay chưa
    C->>O: GET /v1/orders hoặc tra cứu theo mã yêu cầu
    O-->>C: Thấy đơn đã tạo (theo hợp đồng API)
    Note over C: Không tạo một đơn khác
```

Những loại lỗi cần tách biệt:

| Loại | Dấu hiệu phía client | Kết luận có thể đưa ra |
|---|---|---|
| DNS không phân giải, TLS certificate không hợp lệ, không mở được kết nối | Thông báo lỗi mạng, **không có HTTP status**. | Không có response HTTP để phân tích; kiểm tra kết nối và cấu hình. |
| Request đã gửi nhưng client hết thời gian chờ | Timeout, có thể **không có HTTP response**. | Không thể kết luận server đã hay chưa tạo đơn. |
| Gateway trả `504` | Có HTTP response với status `504`. | Gateway hết thời gian chờ upstream; kết quả xử lý phía upstream có thể chưa rõ. |
| Server trả `503` | Có HTTP response với status `503`. | Dịch vụ đang không sẵn sàng theo thông báo server/gateway. |
| Server trả `409` | Có response lỗi nghiệp vụ. | Request xung đột với trạng thái hiện tại theo API. |

**Cách retry có kiểm soát:**

1. Đặt timeout cho kết nối và thời gian chờ request hợp lý với trải nghiệm và nghiệp vụ; đo để biết giai đoạn nào chậm.
2. Phân loại lỗi có thể retry. `GET` thường có thể được gửi lại; `POST` tạo đơn cần cơ chế chống tạo trùng theo hợp đồng. Không retry vô hạn vì gây bão request.
3. Nếu API hỗ trợ, dùng **cùng `Idempotency-Key` và cùng nội dung yêu cầu** khi gửi lại cùng ý định. Không dùng lại khóa cho một đơn khác. Phạm vi và thời gian hiệu lực của khóa phụ thuộc API.
4. Nếu kết quả vẫn mơ hồ, tra cứu bằng mã tương quan hoặc ID nghiệp vụ. Exponential backoff kèm jitter hữu ích khi có nhiều client gặp sự cố cùng lúc.
5. Ghi mã request/trace, endpoint, method, status và thời gian thực hiện; không ghi nguyên access token, mật khẩu hoặc dữ liệu thanh toán vào log.

`Idempotency-Key` chỉ phát huy tác dụng khi server có cơ chế lưu kết quả và thực thi đúng quy tắc khử trùng lặp. HTTP **không tự bảo đảm** một yêu cầu thanh toán, đặt hàng hoặc giữ chỗ được thực hiện đúng một lần.

## 13. Phiên bản HTTP và kết nối trong cùng kịch bản

Các ví dụ trên dùng biểu diễn văn bản của **HTTP/1.1** để dễ đọc. Nếu cùng API được gọi bằng HTTP/2 hoặc HTTP/3, URL, method, header, body và status vẫn có cùng **ngữ nghĩa HTTP**, nhưng cách mã hóa và truyền tải khác:

| Phiên bản | Truyền tải | Ý nghĩa khi tra cứu/đặt hàng |
|---|---|---|
| HTTP/1.1 | Trên TCP; HTTPS thêm TLS. Kết nối có thể tái sử dụng. | Client không nhất thiết mở TCP/TLS mới cho mỗi `GET`/`POST`. |
| HTTP/2 | Frame nhị phân, nén header, nhiều stream trên một kết nối TCP. | Có thể thực hiện nhiều lời gọi đồng thời trên một kết nối; các stream được phân biệt rõ. |
| HTTP/3 | Chạy trên QUIC/UDP, tích hợp TLS 1.3, nhiều stream. | Giảm việc một stream làm các stream khác bị chặn do mất gói ở tầng truyền tải. |

Trong hầu hết ứng dụng, HTTP client tự thương lượng phiên bản được hỗ trợ. Không mã hóa cứng logic nghiệp vụ dựa vào việc response có “status line văn bản” vì HTTP/2 và HTTP/3 không truyền thông điệp theo định dạng đó. Vẫn phải thiết kế retry, timeout, xác thực, cache và xử lý status ở cấp ứng dụng.

Kết nối mạng cũng **không phải phiên nghiệp vụ**. Việc một TCP/QUIC connection tồn tại lâu không đồng nghĩa các request tạo thành một giao dịch đặt hàng duy nhất. HTTP có ngữ nghĩa *stateless*: trạng thái đơn được lưu trong hệ thống nghiệp vụ, còn request tiếp theo phải mang đủ ngữ cảnh, như token và ID đơn, để server định tuyến và xử lý.

## 14. Thực hành với curl: quan sát từng request và response

Các lệnh dưới đây minh họa cách thử một API tương tự. **`api.shop.example` là địa chỉ giả định**; muốn chạy thật phải thay bằng host API do hệ thống cung cấp. `<access-token>` cũng là placeholder, không phải credential hợp lệ.

### 14.1. Tra cứu sản phẩm và in cả status/header

```bash
curl -i 'https://api.shop.example/v1/products/NOTE-42?currency=VND' \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <access-token>'
```

`-i` yêu cầu `curl` in response header cùng body để bạn thấy `200`, `Content-Type`, `Cache-Control` và `ETag`. Nếu cần xem việc thiết lập kết nối, phiên bản giao thức và redirect, dùng `-v`; chú ý output verbose có thể chứa header nhạy cảm, phải che trước khi chia sẻ.

### 14.2. Xác thực lại bản cache bằng ETag

```bash
curl -i 'https://api.shop.example/v1/products/NOTE-42?currency=VND' \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "note42-v7"'
```

Nếu bản hiện tại không thay đổi, có thể nhận `304` **không có body**. Nếu đã đổi, có thể nhận `200` và bản JSON mới. Kết quả thật còn phụ thuộc chính sách cache của API.

### 14.3. Gửi JSON đặt hàng

```bash
curl -i 'https://api.shop.example/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: checkout-a8f1' \
  --data '{"sku":"NOTE-42","quantity":2,"shippingMethod":"standard"}'
```

`--data` mặc định khiến `curl` dùng `POST`, và `curl` tự đặt thông tin độ dài body khi cần. Hãy nhìn `201`, `Location` và body khi thành công; nếu thấy `409`, đọc chi tiết lỗi thay vì gửi lại y nguyên. Trên Windows PowerShell, có thể gọi `curl.exe` để tránh nhầm với alias của Windows PowerShell cũ.

### 14.4. Quan sát status và thời gian

```bash
curl -sS -o /dev/null \
  -w 'HTTP=%{http_code} total=%{time_total}s\n' \
  'https://api.shop.example/v1/products/NOTE-42?currency=VND'
```

Khi lỗi DNS/kết nối làm client **không nhận response**, `curl` có thể in `HTTP=000`; đó là ký hiệu công cụ đo, **không phải status code HTTP**. Lệnh dùng `/dev/null` trên môi trường Unix; trên PowerShell có thể thay cách bỏ output theo hệ điều hành.

### Khi cần kiểm tra redirect

Mặc định `curl` không tự theo mọi redirect. Tùy chọn `-L` cho phép theo `Location`, nhưng trước khi thêm vào request `POST` có token, phải hiểu tác động lên method/body và đích mới. Không tắt kiểm tra TLS bằng `-k` chỉ để “cho request chạy” trong môi trường thật.

## 15. Thực hành trong Java với HttpClient

Từ Java 11, `java.net.http.HttpClient` có thể gửi HTTP request và đọc status/header/body trực tiếp. Ví dụ sau cố ý tập trung vào **cách quan sát response**, không triển khai một ứng dụng thương mại hoàn chỉnh:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ProductLookup {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.shop.example/v1/products/NOTE-42?currency=VND"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Body: " + response.body());
    }
}
```

Nếu server trả `404` hoặc `503`, Java `HttpClient` thông thường vẫn trả một đối tượng `HttpResponse` để chương trình kiểm tra `statusCode()`. Nếu DNS, TLS hoặc kết nối lỗi, lời gọi có thể ném exception thay vì trả một HTTP status. Ứng dụng thật cần xử lý hai nhóm kết quả **riêng biệt**, quản lý token an toàn, parse/validate JSON và không in dữ liệu nhạy cảm ra log.

Để gửi `POST`, client có thể dùng `HttpRequest.BodyPublishers.ofString(json)` cùng các header `Content-Type`, `Authorization` và `Idempotency-Key` theo hợp đồng. Khi quyết định retry, hãy xét method và cơ chế chống tạo trùng, không chỉ bắt exception rồi gửi lại.

## 16. Tổng hợp tình huống: client biết chắc điều gì?

| Điều client nhìn thấy | Kết luận đúng | Quyết định tiếp theo |
|---|---|---|
| `GET` trả `200`, `available=3` | Có một representation báo còn 3 cuốn. | Hiển thị, nhưng kiểm tra lại ở bước tạo đơn. |
| `GET` trả `304` | Representation đã cache còn hợp lệ với điều kiện xác thực. | Dùng lại body cũ; không parse body của `304`. |
| `POST` trả `201`, ID `ord_1842` | Server thông báo đã tạo đơn. | Lưu ID, hiển thị trạng thái nghiệp vụ `pending_payment`. |
| `POST` trả `202` và mã tác vụ | Server đã tiếp nhận xử lý. | Theo dõi tác vụ, chưa báo đơn hoàn thành. |
| `POST` trả `409` | Xung đột với trạng thái hiện tại theo hợp đồng API. | Tải lại số lượng, cho khách điều chỉnh giỏ. |
| `POST` trả `415` | Định dạng dữ liệu gửi lên không được hỗ trợ. | Sửa `Content-Type` và body. |
| Request bị timeout trước khi có response | Chưa biết request đã đến hoặc đã được xử lý chưa. | Tra cứu kết quả; retry `POST` chỉ khi chống lặp đã được thiết kế. |
| Gateway trả `504` | Đã nhận HTTP response lỗi từ gateway. | Theo dõi kết quả upstream; retry theo chính sách an toàn. |

### Bài tập tự kiểm tra

1. Vì sao `GET /products/NOTE-42` thành công vẫn không đảm bảo `POST /orders` thành công?
2. Khách đặt hai cuốn, giá hiển thị là 120.000 VND/cuốn. Bên nào phải quyết định giá được chấp nhận khi tạo đơn?
3. `Content-Type` và `Accept` trong request tạo đơn khác nhau ở điểm nào?
4. Khi server trả `304 Not Modified`, client lấy dữ liệu sản phẩm từ đâu?
5. Một `POST` đã tạo đơn nhưng response `201` bị mất; hành động nào có thể khiến tạo đơn trùng?
6. Vì sao `HTTP=000` của `curl` không phải status HTTP?
7. `201 Created` đi với `status: pending_payment` có nghĩa đã thanh toán thành công chưa?

**Gợi ý đối chiếu:** (1) Tồn kho/giá có thể thay đổi giữa hai lượt gọi. (2) Server đơn hàng. (3) Kiểu body gửi đi và kiểu response mong muốn. (4) Từ bản đã cache. (5) Gửi lại `POST` mà không kiểm tra và không có cơ chế khử trùng lặp. (6) Đây là cách `curl` biểu thị chưa nhận mã HTTP. (7) Chưa; tài nguyên đơn đã tạo nhưng trạng thái nghiệp vụ còn chờ thanh toán.

**Điều cần ghi nhớ:** với hai thao tác rất quen thuộc là **tra cứu sản phẩm** và **gửi yêu cầu đặt hàng**, ta đã đi qua toàn bộ hành trình **URL → kết nối → request method/header/body → xử lý server → response status/header/body → diễn giải kết quả**. Cache, redirect, content negotiation, HTTP/1.1–3 và lỗi truyền tải có thể làm thay đổi những gì client nhìn thấy. Tích hợp đúng đòi hỏi hiểu từng thông điệp **và** biết giới hạn của nó: response HTTP xác nhận một sự kiện giao tiếp, còn tính nhất quán dữ liệu, chống tạo đơn trùng và trạng thái thanh toán là trách nhiệm của thiết kế nghiệp vụ.
