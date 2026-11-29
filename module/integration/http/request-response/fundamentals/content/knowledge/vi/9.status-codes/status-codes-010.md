# 404 Not Found, 405 Method Not Allowed và 410 Gone

Trong HTTP request–response, ba mã lỗi **`404 Not Found`**, **`405 Method Not Allowed`** và **`410 Gone`** dễ bị nhầm vì đều có thể xuất hiện khi client “không sử dụng được URL đang gọi”. Tuy nhiên, chúng giải thích **ba vấn đề khác nhau**:

- **`404 Not Found`:** Server không tìm thấy biểu diễn hiện tại của tài nguyên đích, **hoặc không muốn tiết lộ tài nguyên có tồn tại hay không**.
- **`405 Method Not Allowed`:** Server nhận ra HTTP method, nhưng **method đó không được hỗ trợ đối với tài nguyên đích**; response **bắt buộc có header `Allow`**.
- **`410 Gone`:** Tài nguyên đích **không còn khả dụng**, và server **biết tình trạng này có khả năng là lâu dài**.

Đây là bài chuyên sâu thuộc chương **Mã trạng thái** của mô-đun nền tảng HTTP request–response. Để xác định đúng mã, phải xem đầy đủ **URL, method, request headers, response headers, body, phiên bản HTTP và trạng thái kết nối**. Đặc biệt, các mã này ảnh hưởng tới hành vi client, cách triển khai REST API, bảo mật quyền truy cập và chính sách cache.

> **Câu hỏi phân biệt nhanh:** “Không tìm thấy/không tiết lộ tài nguyên?” → cân nhắc **`404`**. “URL phù hợp nhưng **method không được hỗ trợ**?” → cân nhắc **`405`**. “Biết tài nguyên **đã bị loại bỏ lâu dài**?” → cân nhắc **`410`**.

## 1. Đọc đúng ba mã trong nhóm `4xx`

| Mã | Tên | Server đang nói điều gì? | Điều **không** được tự suy ra |
|---|---|---|---|
| **`404`** | Not Found | Không có biểu diễn hiện tại được tìm thấy hoặc server không muốn tiết lộ nó | Không kết luận tài nguyên **chưa từng tồn tại** hay **sẽ không bao giờ trở lại** |
| **`405`** | Method Not Allowed | Method trong request không được hỗ trợ cho tài nguyên đích | Không kết luận caller đã có quyền hay tài nguyên có thể đọc được |
| **`410`** | Gone | Tài nguyên đã không còn khả dụng và tình trạng **có khả năng lâu dài** | Không xem đây là một cam kết tài nguyên **không thể được khôi phục** trong mọi hoàn cảnh |

Ba mã này là **HTTP response statuses**, không phải tên của lỗi JavaScript/Java. Ví dụ HTTP/1.1:

```http
GET /api/articles/999 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Article not found","status":404}
```

Trong HTTP/1.1, `HTTP/1.1 404 Not Found` là **status line**; phần sau dòng trống là response body nếu server gửi. Trong HTTP/2 và HTTP/3, mã được truyền bằng pseudo-header **`:status`** có giá trị `404`, `405` hoặc `410` thay vì status line văn bản. **Ngữ nghĩa không thay đổi** theo phiên bản giao thức.

Đừng chỉ xét số status. Một request đến `/api/articles/42` bằng `GET` có thể trả `200`, trong khi cùng URL đó với `PATCH` có thể trả `405`. Một URI cũ từng trả `200` hôm qua có thể trả `410` hôm nay sau khi được thu hồi.

## 2. `404 Not Found`: không tìm thấy biểu diễn hiện tại

Theo RFC 9110, `404` biểu thị origin server **không tìm thấy biểu diễn hiện tại của tài nguyên đích** **hoặc** **không sẵn sàng tiết lộ một biểu diễn hiện có**. `404` **không nói tình trạng này là tạm thời hay vĩnh viễn**; khi biết rõ tài nguyên đã biến mất và tình trạng có khả năng là lâu dài, `410` thường rõ nghĩa hơn.

### Ví dụ 1 — ID tài nguyên không tồn tại

Client:

```http
GET /api/articles/999 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server không tìm thấy bài viết mang ID `999`:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/article-not-found",
  "title": "Article not found",
  "status": 404,
  "detail": "Không tìm thấy bài viết được yêu cầu."
}
```

Client cần kiểm tra **URI, ID, phiên bản API, môi trường và quyền**; không nên gửi lại cùng request vô hạn chỉ vì nhận `404`. Endpoint `/api/articles` có thể tồn tại bình thường dù bài viết `999` không có.

### Ví dụ 2 — Sai path hoặc phiên bản API

```http
GET /api/v9/customers HTTP/1.1
Host: api.example.test

```

Nếu API không có route `/api/v9/customers`, server có thể trả `404`. Nhưng nếu route **có tồn tại và chỉ không hỗ trợ method `GET`**, `405` có thể chính xác hơn. Việc path trông “gần đúng” không tự xác định mã; cần biết server nhận diện tài nguyên đích ra sao.

### Ví dụ 3 — Server cố ý che giấu tài nguyên

Giả sử `GET /api/tenants/alpha/documents/42` là tài liệu riêng tư của tổ chức Alpha. Client thuộc tổ chức Beta gửi request với credential hợp lệ nhưng không có quyền xem. Theo chính sách, server có thể trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Not Found","status":404}
```

Đây **không nhất thiết là lời khẳng định tài liệu không tồn tại**. RFC 9110 cho phép origin server muốn che giấu sự tồn tại hiện tại của tài nguyên bị cấm trả `404` thay vì `403 Forbidden`. Điều này hữu ích để tránh người ngoài dùng khác biệt status để dò ID tài liệu.

Tuy nhiên, **`404` không phải biện pháp phân quyền**: server vẫn phải kiểm tra quyền phía server; không được trả nội dung nhạy cảm cho người không được phép. Các thông tin khác như thời gian phản hồi, body lỗi, kích thước và endpoint phụ cũng có thể làm lộ sự tồn tại nếu thiết kế thiếu nhất quán.

### `404` không đồng nghĩa dữ liệu trong danh sách rỗng

Hai request:

```http
GET /api/articles?tag=unknown HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
GET /api/articles/999 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Request thứ nhất hỏi **danh sách các bài viết phù hợp điều kiện**, vì vậy một response thông dụng là **`200 OK` với body `[]`**: truy vấn thành công, có 0 kết quả. Request thứ hai hỏi **một tài nguyên cụ thể** không được tìm thấy, vì vậy `404` thường thích hợp. Không nên dùng `404` cho mọi truy vấn danh sách có số phần tử bằng 0 trừ khi hợp đồng API quy định rõ ngữ nghĩa khác.

### Khi nào không nên trả `404`?

- Server **đang bảo trì hoặc quá tải tạm thời** và biết nguyên nhân là dịch vụ chưa sẵn sàng: `503 Service Unavailable` thường mô tả rõ hơn.
- Client đang thiếu thông tin **xác thực hợp lệ**: `401 Unauthorized` cùng challenge `WWW-Authenticate` có thể phù hợp, trừ khi chính sách đặc biệt về che giấu tài nguyên áp dụng.
- URL/tài nguyên được nhận diện, nhưng HTTP **method không được hỗ trợ**: cân nhắc `405 Method Not Allowed`.
- Server biết tài nguyên **đã bị loại bỏ lâu dài**: cân nhắc `410 Gone`.
- Server muốn **dẫn client đến địa chỉ mới**: xem các redirect `301`, `302`, `303`, `307` và `308` thay vì chỉ thông báo `404`.

## 3. `405 Method Not Allowed`: sai method đối với tài nguyên đích

`405` cho biết origin server **biết HTTP method được gửi**, nhưng tài nguyên đích **không hỗ trợ method đó**. Trọng tâm là **method + target resource**, không phải lỗi cú pháp body hay quyền truy cập đơn thuần.

### Ví dụ: Tài nguyên chỉ hỗ trợ đọc và thay thế, không hỗ trợ `PATCH`

Giả sử `/api/articles/42` cho phép `GET`, `HEAD` và `PUT`, nhưng không triển khai cập nhật từng phần bằng `PATCH`.

Client gửi:

```http
PATCH /api/articles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{"title":"Đổi tiêu đề"}
```

Server có thể trả:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PUT
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "Tài nguyên này không hỗ trợ PATCH."
}
```

**`Allow` là yêu cầu bắt buộc:** khi phát `405`, origin server **MUST** tạo header `Allow` liệt kê các method **hiện đang được tài nguyên đích hỗ trợ**. Trong ví dụ, `GET, HEAD, PUT` chỉ là danh sách do endpoint giả định hỗ trợ; không được tự thêm `DELETE` hay `OPTIONS` nếu hệ thống không hỗ trợ chúng trên tài nguyên ấy.

### Phân biệt `Allow` với `Access-Control-Allow-Methods`

| Header | Xuất hiện trong ngữ cảnh nào? | Ý nghĩa |
|---|---|---|
| **`Allow`** | Đặc biệt bắt buộc trong `405`; cũng có thể xuất hiện ở các response khác | Danh sách HTTP methods **hiện được tài nguyên đích hỗ trợ** |
| **`Access-Control-Allow-Methods`** | Response của **CORS preflight** khi có cơ chế CORS | Các methods browser được phép dùng **trong ngữ cảnh CORS được khai báo** |
| **`Access-Control-Allow-Headers`** | Response của CORS preflight | Những request headers được phép trong ngữ cảnh CORS |

`Allow` không tự cấp quyền cho người gọi; `Access-Control-Allow-Methods` cũng **không thay thế phân quyền phía server**. Với một API quản trị, việc `DELETE` có mặt trong `Allow` không có nghĩa tài khoản chỉ có quyền đọc được thực hiện `DELETE`. Nếu method có hỗ trợ nhưng người gọi không được phép, `403` (hoặc `404` để che giấu) có thể thích hợp hơn `405`.

### `405` khác `501 Not Implemented`

```text
Tài nguyên /api/articles/42:
  GET        -> được hỗ trợ
  PUT        -> được hỗ trợ
  PATCH      -> server hiểu method, nhưng tài nguyên này không hỗ trợ -> 405

Một HTTP method mà server không nhận diện/không hỗ trợ chức năng cần thiết:
  METHOD_LA  -> server không hỗ trợ phương thức này ở mức triển khai -> 501
```

**`405`:** Method được origin server nhận diện nhưng **không hỗ trợ với tài nguyên đích**.  
**`501 Not Implemented`:** Server không hỗ trợ chức năng cần thiết để thực hiện request, chẳng hạn khi **không nhận diện** HTTP method và không thể hỗ trợ nó trên bất kỳ tài nguyên nào.

Không dùng `501` để trả lời mỗi lần `PATCH` không được phép tại một route cụ thể nếu server đã biết method ấy và đang hỗ trợ ở những route khác.

### Một tài nguyên có thể đổi tập method được hỗ trợ

Header `Allow` mô tả **tập method hiện tại**, có thể thay đổi theo cấu hình và trạng thái tài nguyên. Ví dụ một bản ghi đã khóa có thể không cho thay thế, trong khi lúc mở thì cho phép `PUT`. Nếu vấn đề thực chất là **xung đột trạng thái hiện tại** thay vì method không hề được hỗ trợ, `409 Conflict` có thể mô tả rõ hơn, tùy ngữ nghĩa API.

Không được dùng `405` như cách thay thế mơ hồ cho **mọi lỗi quyền** hay **mọi trạng thái nghiệp vụ**. Chọn status dựa trên nguyên nhân từ chối mà server xác định.

## 4. `410 Gone`: tài nguyên không còn khả dụng và có khả năng lâu dài

`410` biểu thị rằng tài nguyên đích **không còn được cung cấp tại origin server** và tình trạng ấy **có khả năng là vĩnh viễn**. Nếu server không biết hoặc không có cơ chế xác định tình trạng là lâu dài, `404` thường thích hợp hơn.

### Ví dụ: Tài liệu cũ đã được rút vĩnh viễn

Giả sử `/docs/api-v0` từng chứa tài liệu của phiên bản API đã bị ngừng hỗ trợ, và quản trị viên **cố ý thu hồi tài liệu**, không có URL thay thế tương đương.

Client:

```http
GET /docs/api-v0 HTTP/1.1
Host: docs.example.test
Accept: text/html

```

Server:

```http
HTTP/1.1 410 Gone
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=3600

<!doctype html>
<html lang="vi">
  <body>
    <h1>Tài liệu này không còn được cung cấp</h1>
    <p>Phiên bản API v0 đã ngừng hỗ trợ.</p>
    <a href="/docs">Xem danh mục tài liệu hiện hành</a>
  </body>
</html>
```

Response `410` có thể có **body giải thích** và dẫn đến tài liệu hướng dẫn, nhưng **nó không tự thực hiện redirect**. Liên kết HTML trong body chỉ là gợi ý cho người đọc; client tự theo redirect HTTP khi nhận status `3xx` phù hợp với `Location`, không phải vì `410`.

### `410` có nghĩa “không bao giờ phục hồi” không?

Không phải cam kết tuyệt đối. HTTP mô tả đây là tình trạng **likely to be permanent** (có khả năng lâu dài), không bảo đảm URI sẽ không bao giờ được tái sử dụng. Tuy nhiên, vì client và cache có thể coi đó là thông báo rút bỏ lâu dài, nên **chỉ dùng `410` khi server có thông tin đáng tin cậy** rằng tài nguyên đã bị thu hồi theo chính sách.

Một ứng dụng có thể lưu **tombstone** — bản ghi rằng một tài nguyên từng tồn tại nhưng đã bị xóa hoặc rút khỏi hệ thống. Tombstone là khái niệm triển khai ứng dụng, **không phải yêu cầu bắt buộc của HTTP**.

### Ví dụ tombstone trong API

```http
GET /api/reports/old-77 HTTP/1.1
Host: api.example.test
Accept: application/problem+json

```

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/report-retired",
  "title": "Report no longer available",
  "status": 410,
  "detail": "Báo cáo này đã bị thu hồi và không còn khả dụng."
}
```

Phần `type` và `detail` là hợp đồng API minh họa, không phải các trường bắt buộc của `410`. Nếu thông tin “từng có báo cáo” là nhạy cảm, hãy **kiểm tra quyền trước khi công bố `410`**; nếu không, kẻ tấn công có thể dùng khác biệt `404`/`410` để dò lịch sử tài nguyên.

### `410` khác `404` và `503`

- **`404`:** Không tìm thấy biểu diễn hiện tại hoặc không muốn tiết lộ; **không nói chắc tình trạng kéo dài bao lâu**.
- **`410`:** Server biết tài nguyên **không còn khả dụng và nhiều khả năng đã rút bỏ lâu dài**.
- **`503 Service Unavailable`:** Dịch vụ chưa thể xử lý vì quá tải, bảo trì hoặc tình trạng tạm thời khác; **không phải thông báo tài nguyên đã được rút bỏ**.

Đừng dùng `410` khi hệ thống chỉ gặp lỗi kết nối database vài phút hoặc đang triển khai phiên bản mới.

## 5. Bảng quyết định: `404`, `405`, `410` và những mã gần nghĩa

| Tình huống | Mã cần cân nhắc | Lý do |
|---|---|---|
| `GET /articles/999`, không có bài nào với ID ấy | **`404 Not Found`** | Không tìm thấy biểu diễn hiện tại |
| `PATCH /articles/42`, route có tài nguyên nhưng không hỗ trợ `PATCH` | **`405 Method Not Allowed`** | Method không được tài nguyên đích hỗ trợ; **gửi `Allow`** |
| `GET /articles/old-77`, biết bài đã được rút bỏ lâu dài | **`410 Gone`** | Tài nguyên không còn khả dụng và tình trạng có khả năng lâu dài |
| `GET /articles/42`, user không được phép nhưng server muốn che giấu tài nguyên | **`404`** có thể dùng | Tránh tiết lộ sự tồn tại của tài nguyên |
| `DELETE /articles/42`, method có hỗ trợ nhưng user không có quyền | **`403 Forbidden`** hoặc `404` theo chính sách | Đây là **phân quyền**, không đơn thuần là method không hỗ trợ |
| `GET /old-guide`, tài liệu đã chuyển đến URL mới | **`301` hoặc `308`** nếu chuyển lâu dài | Có địa chỉ mới để hướng client đến |
| Request sử dụng method mà server không nhận diện/hỗ trợ ở mức triển khai | **`501 Not Implemented`** | Khác method đã biết nhưng route không hỗ trợ |
| Endpoint đã tồn tại nhưng body JSON hỏng cú pháp | **`400 Bad Request`** | Request không hợp lệ, không phải không tìm thấy tài nguyên |
| Endpoint có tài nguyên nhưng không đáp ứng được `Accept` theo chính sách | **`406 Not Acceptable`** có thể dùng | Lỗi đàm phán biểu diễn response |
| Endpoint hỗ trợ method nhưng body có media type không hỗ trợ | **`415 Unsupported Media Type`** | Lỗi định dạng nội dung request |
| Endpoint biết tài nguyên nhưng xung đột trạng thái hiện tại | **`409 Conflict`** có thể dùng | Phản ánh xung đột dữ liệu/trạng thái |

### Sơ đồ chọn mã ở mức khái niệm

```mermaid
flowchart TD
    A[Nhận HTTP request] --> B{Server có thể/được phép tiết lộ tài nguyên?}
    B -->|Không muốn tiết lộ| C[404 Not Found theo chính sách]
    B -->|Có| D{Tìm thấy biểu diễn hiện tại?}
    D -->|Không| E{Biết đã rút bỏ lâu dài?}
    E -->|Có| F[410 Gone]
    E -->|Không| C
    D -->|Có| G{Method có được hỗ trợ cho tài nguyên?}
    G -->|Không| H[405 + Allow]
    G -->|Có| I[Xét tiếp xác thực, quyền, điều kiện và nội dung]
```

Sơ đồ chỉ giúp **phân biệt ngữ nghĩa**, không quy định server bắt buộc phải xác thực, xác định tồn tại rồi kiểm tra method theo đúng thứ tự này. Một gateway có thể từ chối sớm, hoặc API có thể kiểm tra quyền trước khi xác nhận tài nguyên tồn tại để giảm nguy cơ rò rỉ thông tin.

## 6. Phân tích theo HTTP method: một URI, nhiều kết quả

Giả sử ứng dụng quản lý bài viết có URI `/api/articles/42`:

| Request | Tình trạng hệ thống | Kết quả minh họa |
|---|---|---|
| `GET /api/articles/42` | Bài viết tồn tại và client được xem | **`200 OK`** cùng JSON |
| `HEAD /api/articles/42` | Hỗ trợ lấy metadata; không gửi body | **`200 OK`** với headers, **không có body** |
| `PATCH /api/articles/42` | Tài nguyên không hỗ trợ `PATCH` | **`405 Method Not Allowed`** cùng `Allow` |
| `PUT /api/articles/42` | Method có hỗ trợ, client có quyền, cập nhật thành công | **`200`** hoặc **`204`** tùy body |
| `DELETE /api/articles/42` | Xóa thành công, không cần response body | **`204 No Content`** |
| `GET /api/articles/42` sau khi xóa | Tài nguyên không còn và server không biết/không muốn xác nhận tình trạng lâu dài | **`404 Not Found`** |
| `GET /api/articles/42` sau khi xóa | Server biết tài nguyên đã bị xóa lâu dài và cho phép tiết lộ | **`410 Gone`** có thể phù hợp |

### DELETE thành công trước, GET 404/410 sau

Trong một API, chuỗi sau có thể hoàn toàn hợp lý:

```http
DELETE /api/articles/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

```

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Sau đó:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

```

```http
HTTP/1.1 410 Gone
Cache-Control: no-store
Content-Length: 0

```

Response `204` nói **thao tác xóa đã hoàn tất và không gửi body**; `410` của request `GET` sau đó nói **tài nguyên không còn khả dụng lâu dài**. Nếu server không duy trì tombstone, nó có thể trả `404`. Cả hai lựa chọn cần được diễn đạt rõ trong hợp đồng API.

### DELETE lặp lại và tính idempotent

HTTP `DELETE` có ngữ nghĩa **idempotent** đối với hiệu ứng mong muốn khi áp dụng cùng request nhiều lần. Điều này **không** có nghĩa các response cho những lần `DELETE` liên tiếp phải có **cùng status code**:

```text
Lần 1: DELETE /api/articles/42  → 204 No Content
Lần 2: DELETE /api/articles/42  → 404 Not Found hoặc 410 Gone
```

Nếu cuối cùng tài nguyên vẫn không còn, hiệu ứng trạng thái mong muốn có thể giống nhau dù response khác nhau. API cũng có thể chọn trả `204` khi lặp thao tác xóa theo hợp đồng, nếu cách diễn đạt đó phù hợp. Không dùng `404` sau một `DELETE` lặp lại để tự khẳng định lần đầu chưa hề thành công.

### `HEAD` với mã lỗi

Method `HEAD` yêu cầu response **không có body**, dù status là `200`, `404`, `405` hoặc `410`. Ví dụ:

```http
HEAD /api/articles/999 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 404 Not Found
Cache-Control: no-store

```

Client kiểm tra status/headers chứ không parse JSON body ở `HEAD`. Đây là quy tắc của method, không phải vì `404` luôn không có body: **`GET` nhận `404` có thể có body giải thích**.

## 7. `405`, `OPTIONS` và CORS preflight: tránh nhầm hai tầng chính sách

Ứng dụng web thường gặp lỗi khi trình duyệt gửi **CORS preflight**:

```http
OPTIONS /api/articles/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, authorization

```

Preflight hỏi server **trình duyệt có thể gửi một request cross-origin với method/headers đó không**. Nếu server trả `405` cho `OPTIONS` hoặc thiếu CORS headers thích hợp, browser có thể **chặn request chính**. JavaScript thường chỉ thấy lỗi CORS thay vì một `Response` chứa status của request `PATCH` chưa được gửi.

Đừng nhầm:

- **`405 Method Not Allowed`**: HTTP method thực tế không được tài nguyên đích hỗ trợ. `Allow` liệt kê method hỗ trợ.
- **CORS preflight thất bại**: Browser không được phép tiếp tục request cross-origin theo chính sách CORS; có thể vì server thiếu `Access-Control-Allow-Origin` hoặc `Access-Control-Allow-Methods`, chứ không nhất thiết vì ứng dụng không triển khai `PATCH`.
- **`403 Forbidden`**: Server hiểu request nhưng từ chối do quyền/chính sách, có thể xảy ra ngay cả khi method có trong `Allow`.

**CORS không cấp quyền nghiệp vụ.** Một server có thể cho phép browser gửi `DELETE` từ một origin trong `Access-Control-Allow-Methods` mà vẫn phải xác thực và phân quyền người dùng cho request `DELETE` thực tế.

### `Allow` có thay thế mô tả API không?

Không. `Allow` đưa ra thông tin về tập methods mà tài nguyên đích hỗ trợ; client còn phải biết **request body/media type, quyền cần có, điều kiện nghiệp vụ và schema response**. Nếu `Allow: GET, HEAD, PUT` xuất hiện trong `405`, điều đó không nói `PUT` luôn thành công cho mọi user và mọi nội dung.

## 8. `404` và `410` với redirect: xóa hay di chuyển?

Một tài nguyên không còn ở URI cũ có thể là **đã bị rút bỏ** hoặc **đã di chuyển tới URI mới**. Hai tình huống cần truyền thông điệp khác nhau cho client:

| Server biết điều gì? | Cách phản hồi nên cân nhắc |
|---|---|
| Không tìm thấy ở URL này, không biết tình trạng kéo dài bao lâu | **`404 Not Found`** |
| Đã bị rút bỏ và không còn khả dụng trong thời gian dài | **`410 Gone`** |
| Có địa chỉ mới cố định cho cùng tài nguyên | **`301 Moved Permanently`** hoặc **`308 Permanent Redirect`**, tùy yêu cầu giữ method |
| Có địa chỉ mới tạm thời | **`302 Found`** hoặc **`307 Temporary Redirect`**, tùy yêu cầu giữ method |
| Server muốn dẫn client đến một tài nguyên kết quả khác để xem | **`303 See Other`** trong ngữ cảnh phù hợp |

Ví dụ một hướng dẫn cũ `/guides/http-v1` đã chuyển sang `/guides/http`:

```http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
Content-Length: 0

```

Server **không cần trả `410`** nếu vẫn có một tài nguyên thay thế hợp lý và muốn client chuyển đến đó. Ngược lại, không nên đưa redirect đến trang chủ chung nếu không thật sự có bản thay thế tương đương chỉ để tránh `404`/`410`; hành vi này khiến client khó hiểu tài nguyên ban đầu thực sự có tồn tại hay không.

### `Location` không phải dấu hiệu duy nhất để quyết định

Header `Location` thường đi với nhóm chuyển hướng `3xx`, nhưng cũng có thể xuất hiện ở `201 Created` để chỉ tài nguyên mới. **`404` và `410` có thể chứa liên kết hướng dẫn trong body**, nhưng client không tự đi theo chỉ vì body chứa URL.

Nếu server gửi **`410` cùng `Location`**, đừng giả định mọi HTTP client sẽ tự redirect: `410` không có ngữ nghĩa tự chuyển hướng. Nếu cần client di chuyển đến URI khác, hãy chọn một mã `3xx` thích hợp.

## 9. Cache: vì sao `404`, `405`, `410` có thể được ghi nhớ?

Một điểm thực hành quan trọng: **cả `404`, `405` và `410` đều thuộc nhóm các mã có thể được cache theo cơ chế *heuristic freshness* của HTTP**, nếu method, quy tắc cache và các chỉ dẫn áp dụng cho phép. Điều này có nghĩa một response “không tìm thấy” hoặc “không được hỗ trợ” **có thể tồn tại trong cache**, ngay cả khi bạn không chủ ý cung cấp `max-age`.

Không được suy ra rằng **mọi `4xx` không bao giờ được cache**. Nhưng cũng không được suy ra **mọi response `404`/`405`/`410` chắc chắn được lưu**: việc lưu và dùng lại còn phụ thuộc request method, headers, xác thực, cache trung gian và chính sách triển khai.

### Ví dụ: Tài nguyên mới tạo nhưng client vẫn thấy `404` cũ

Giả sử lúc 10:00 có request:

```http
GET /api/articles/999 HTTP/1.1
Host: api.example.test

```

Server trả `404`. Sau đó lúc 10:01, một tiến trình khác **tạo bài viết ID 999**. Nếu response `404` đã được cache và vẫn còn fresh theo chính sách, client có thể tiếp tục nhận “Not Found” **từ cache** mà không liên hệ origin.

Giải pháp tùy hệ thống: dùng caching headers phù hợp, bảo đảm thao tác thay đổi tài nguyên làm vô hiệu các cache có liên quan khi quy tắc áp dụng, chủ động revalidate hoặc tránh cache các response có trạng thái thay đổi liên tục. Không dùng một `404` cũ để kết luận database hiện tại chắc chắn không có tài nguyên.

### Gợi ý cấu hình theo mục đích

| Loại response | Chỉ dẫn cache có thể cân nhắc | Lý do |
|---|---|---|
| `404` của tài nguyên cá nhân hoặc ID có thể được tạo ngay sau đó | `Cache-Control: no-store` hoặc chính sách freshness ngắn thích hợp | Giảm rủi ro lưu trạng thái cũ hoặc rò rỉ thông tin |
| `405` của API thay đổi method hỗ trợ thường xuyên | `Cache-Control: no-store` hoặc freshness có kiểm soát | Tránh giữ danh sách `Allow` đã lỗi thời |
| `410` cho tài liệu công khai được rút bỏ dài hạn | Có thể dùng `Cache-Control: public, max-age=...` khi thích hợp | Giảm request lặp lại cho URI đã thu hồi |
| Response phụ thuộc quyền/token | Cần xét `private`, `no-store` và các quy tắc shared-cache cho `Authorization` | Không để cache dùng response của người này cho người khác |

`Cache-Control: no-cache` **không giống** `no-store`: `no-cache` có thể cho phép lưu nhưng phải xác thực trước khi dùng lại, trong khi `no-store` hạn chế lưu theo quy tắc HTTP. `private` ngăn cache dùng chung lưu response nhưng có thể cho phép cache cá nhân. Luôn xem yêu cầu dữ liệu nhạy cảm và chính sách ứng dụng.

### Vai trò của `Vary` và content negotiation

Nếu body lỗi `404` hoặc `410` có nhiều ngôn ngữ, server có thể gửi:

```http
HTTP/1.1 404 Not Found
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language
Cache-Control: public, max-age=60

<h1>Không tìm thấy nội dung</h1>
```

Header `Vary` giúp cache phân biệt biểu diễn theo request headers như `Accept-Language`. Nó **không thay thế** phân quyền, và cũng không đảm bảo một error response chứa dữ liệu nhạy cảm có thể dùng ở shared cache.

## 10. Body và Problem Details: trả lỗi rõ ràng mà không lộ dữ liệu

`404`, `405` và `410` **có thể có response body** giải thích. Một API có thể dùng **RFC 9457 Problem Details**, media type **`application/problem+json`**, để định nghĩa cấu trúc lỗi ổn định cho client.

### Ví dụ `404` với Problem Details

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "detail": "Không tìm thấy tài nguyên tại URI yêu cầu."
}
```

### Ví dụ `405` với `Allow` và Problem Details

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/method-not-allowed",
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "Tài nguyên này chỉ hỗ trợ GET và HEAD."
}
```

### Ví dụ `410` với Problem Details

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-retired",
  "title": "Resource retired",
  "status": 410,
  "detail": "Tài nguyên đã bị thu hồi lâu dài."
}
```

Các trường `type`, `title`, `status` và `detail` thể hiện cấu trúc Problem Details. URI `type` trong ví dụ có tính minh họa, không phải endpoint thật. **Không bắt buộc mọi API dùng định dạng này**; quan trọng là client và server có hợp đồng nhất quán.

### Body lỗi nên nói bao nhiêu?

- Với `404` không nhạy cảm: có thể mô tả loại tài nguyên và cách kiểm tra path/ID.
- Với `405`: nêu method không hỗ trợ; **`Allow` vẫn bắt buộc** ngay cả khi đã liệt kê method trong body.
- Với `410`: có thể nêu lý do rút bỏ, ngày ngừng hỗ trợ hoặc đường dẫn tài liệu thay thế **nếu các thông tin này được phép công bố**.
- Với tài nguyên riêng tư: tránh để body, headers hoặc timing tiết lộ ID chủ sở hữu, tình trạng tài nguyên hay đường dẫn nội bộ.

Đừng trả **`200 OK`** với body `{"error":"not found"}` khi request thực sự thất bại: HTTP clients, cache và monitoring có thể coi đó là thành công. Mã trạng thái đúng phải nằm trên **HTTP response**, không chỉ trong JSON.

## 11. Quan sát `404`/`405`/`410` qua nhiều tầng hệ thống

Một request thực tế có thể đi qua **trình duyệt → CDN → reverse proxy → API gateway → ứng dụng → database**. Mỗi tầng có thể ảnh hưởng đến response:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / CDN
    participant A as API
    C->>G: PATCH /api/articles/42
    G->>A: Chuyển tiếp request
    A-->>G: 405 Method Not Allowed + Allow
    G-->>C: 405 Method Not Allowed + Allow
    Note over C,G: Nếu proxy tự phát lỗi, request có thể không đến API
```

Các trường hợp cần phân biệt:

1. **Reverse proxy không có route** cho URL: có thể trả `404` ngay, dù ứng dụng backend có endpoint khi gọi trực tiếp.
2. **API gateway nhận route nhưng chặn method**: có thể trả `405`, và phải tuân thủ quy tắc `Allow` nếu là `405`.
3. **Ứng dụng biết tài nguyên đã bị rút bỏ**: có thể trả `410`, nhưng cache/CDN phía trước vẫn có thể giữ status khác.
4. **Tài nguyên hiện có nhưng người dùng không có quyền**: middleware bảo mật có thể cố tình trả `404` trước khi phần định tuyến/handler công bố thêm thông tin.

Nếu các tầng khác nhau có cùng mã nhưng body khác nhau, hãy kiểm tra **correlation ID/request ID**, response headers, access log và routing. `404` không nhất thiết là lỗi database; `405` cũng không nhất thiết đến từ controller ứng dụng.

### URL, method và kết nối phải được đọc đúng

Trong HTTP/1.1:

```http
PATCH /api/articles/42 HTTP/1.1
Host: api.example.test

```

`PATCH` là method, `/api/articles/42` là request target, `Host` góp phần xác định origin. Trong HTTP/2/3, các thông tin này nằm ở pseudo-headers `:method`, `:scheme`, `:authority` và `:path`; status ở `:status`. Các dạng framing khác nhau, nhưng phân biệt `404`, `405` và `410` vẫn dựa trên HTTP Semantics.

Nếu request bị lỗi DNS, TLS, timeout hoặc stream/connection reset **trước khi nhận response**, có thể **không có mã trạng thái HTTP nào**. Đừng tự gán lỗi đó thành `404`, `405` hoặc `410`. Nếu client theo redirect tự động, status cuối có thể là một trong ba mã này dù URL ban đầu từng trả `301`/`302`; cần xem toàn bộ request chain.

## 12. Client JavaScript: phân biệt ba trường hợp trước khi xử lý body

Trên trình duyệt, `fetch()` thường **không reject Promise chỉ vì server trả HTTP `4xx` hoặc `5xx`**. Client phải kiểm tra `response.status` hoặc `response.ok`.

```js
async function getArticle(articleId) {
  const path = '/api/articles/' + encodeURIComponent(articleId);

  let response;
  try {
    response = await fetch(path, {
      method: 'GET',
      headers: { Accept: 'application/problem+json, application/json' },
      cache: 'no-store'
    });
  } catch (error) {
    // Có thể là lỗi mạng, TLS, CORS hoặc request bị hủy.
    throw new Error('Không nhận được HTTP response: ' + error.message);
  }

  if (response.status === 404) {
    return { kind: 'not_found_or_hidden' };
  }

  if (response.status === 405) {
    // Với GET thông thường ít gặp nếu endpoint hỗ trợ đọc.
    // Đọc Allow nếu browser được phép truy cập header đó.
    const allowedMethods = response.headers.get('Allow');
    return { kind: 'method_not_allowed', allowedMethods };
  }

  if (response.status === 410) {
    return { kind: 'gone' };
  }

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  const type = response.headers.get('Content-Type') || '';
  if (!type.includes('application/json')) {
    throw new Error('Response thành công không có JSON như hợp đồng');
  }

  return { kind: 'success', article: await response.json() };
}
```

Các lưu ý khi dùng đoạn mã:

- `404` có thể nghĩa là tài nguyên **không tìm thấy hoặc bị che giấu**, vì vậy tên `not_found_or_hidden` tránh suy đoán quá mức.
- `405` chỉ ra method hiện tại không được hỗ trợ. **Không tự chuyển `POST` sang `GET`** chỉ vì `Allow` liệt kê `GET`: hai thao tác có ngữ nghĩa hoàn toàn khác.
- `410` nói tài nguyên không còn khả dụng theo thông tin của server; ứng dụng có thể ẩn liên kết cũ, hiển thị thông báo ngừng hỗ trợ hoặc tra cứu tài nguyên thay thế qua hợp đồng riêng.
- Với **cross-origin response**, JavaScript có thể cần server khai báo **`Access-Control-Expose-Headers: Allow`** để đọc được `Allow`; trình duyệt chỉ tự cho phép truy cập một tập headers nhất định.
- Ví dụ cố ý không gọi `response.json()` vô điều kiện trên mọi lỗi vì body của `404`, `405` hay `410` **có thể rỗng hoặc không phải JSON**.

### Không thể suy ra từ một `fetch()` bị reject

Một Promise bị reject có thể là lỗi mạng/CORS, không chứng minh server đã trả `404`. Nếu HTTP response hợp lệ nhưng CORS ngăn JavaScript đọc, Network tab có thể hiển thị status ở tầng mạng trong khi code chỉ nhận lỗi truy cập. Phải tách **HTTP status thực tế**, **response hiệu dụng** và **lỗi truyền tải/chính sách browser**.

## 13. Ví dụ Java `HttpClient`: status và `Allow`

Với Java 11+ `java.net.http.HttpClient`, có thể quan sát chính xác response `405` và lấy danh sách method được hỗ trợ:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class MethodStatusExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/articles/42"))
            .header("Content-Type", "application/merge-patch+json")
            .method("PATCH", HttpRequest.BodyPublishers.ofString(
                "{\"title\":\"Đổi tiêu đề\"}"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        switch (response.statusCode()) {
            case 404:
                System.out.println("Không tìm thấy hoặc bị che giấu");
                break;
            case 405:
                System.out.println("Method không được hỗ trợ");
                System.out.println("Allow: "
                    + response.headers().firstValue("Allow").orElse(""));
                break;
            case 410:
                System.out.println("Tài nguyên đã bị rút bỏ lâu dài");
                break;
            default:
                System.out.println("HTTP " + response.statusCode());
        }
    }
}
```

Đây là ví dụ **đọc trạng thái**, không tự đổi method rồi gửi lại. Khi dùng `HttpClient` trong ứng dụng thật, cần thêm **timeout, credential, chính sách redirect và kiểm soát dữ liệu nhạy cảm**. Nếu request gặp `IOException`/timeout trước khi nhận `HttpResponse`, đó không phải một response `404`/`405`/`410` có thể đọc như ở ví dụ.

## 14. Thực hành với `curl` và Developer Tools

Các URL `example.test` chỉ là **địa chỉ minh họa**. Cần dùng endpoint thử nghiệm được phép truy cập; response cụ thể phụ thuộc route, quyền và cấu hình server.

```bash
# Kiểm tra một bài viết không tồn tại.
curl -i -H 'Accept: application/problem+json' \
  https://api.example.test/api/articles/999

# Thử một method mà tài nguyên chưa chắc hỗ trợ.
# Kiểm tra cả status 405 và header Allow, nếu có.
curl -i -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  --data '{"title":"Đổi tiêu đề"}' \
  https://api.example.test/api/articles/42

# Xem tài liệu cũ có bị rút bỏ hay đã redirect.
curl -i https://docs.example.test/docs/api-v0

# Xem chi tiết request/response và đường đi kết nối.
curl -v https://api.example.test/api/articles/999

# Chỉ xem response headers bằng HEAD: không có body.
curl -I https://api.example.test/api/articles/999
```

Đối với `curl`:

- `-i` hiển thị status line, response headers và body.
- `-v` hiển thị nhiều thông tin gửi/nhận hơn; **tránh công bố credential và cookie trong log**.
- `-I` gửi `HEAD`, không phải `GET`: một status `404` lúc `HEAD` vẫn hợp lệ nhưng không có body.
- Nếu dùng `-L`/`--location` để tự theo redirect, status cuối bạn thấy có thể là `404` hoặc `410` của **URL đích**, không phải URL ban đầu. Muốn hiểu lịch sử, hãy xem **toàn bộ chuỗi redirect**.

Trong **Developer Tools → Network**, kiểm tra:

| Phần quan sát | Cần xác minh |
|---|---|
| **Request URL** | Có sai base path, prefix API, version, ID, slash hoặc encoding không? |
| **Request Method** | URL có hỗ trợ method hiện tại không? |
| **Status** | `404`, `405` hay `410`? Có redirect trước đó không? |
| **Response Headers** | `405` có `Allow` không? Có `Cache-Control` và `Vary` không? |
| **Response Body** | Lỗi có cấu trúc không? Có tiết lộ dữ liệu nhạy cảm không? |
| **Cache/Service Worker** | Status có được lấy từ cache, CDN hoặc service worker thay vì origin không? |
| **CORS/Connection** | Có bị chặn ở preflight, TLS hoặc proxy trước khi ứng dụng xử lý không? |

### Trường hợp đặc biệt: SPA fallback trả `200` cho URL API sai

Một số web server cấu hình **Single Page Application (SPA) fallback**, trả `index.html` cho mọi path không khớp. Nếu cấu hình này vô tình áp dụng cả `/api/...`, request `GET /api/articles/999` có thể nhận:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html><html><body><div id="app"></div></body></html>
```

Client API chờ JSON sẽ báo lỗi parse, dù HTTP status là `200`. Đây là vấn đề **routing/content-type**, không phải chứng cứ bài viết `999` tồn tại. Khi xây dựng hệ thống, nên **tách đường dẫn API khỏi SPA fallback** và để API trả mã lỗi có ngữ nghĩa đúng.

## 15. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`404` luôn có nghĩa tài nguyên chưa từng tồn tại.” | `404` không chỉ tình trạng tạm/thường; server có thể **che giấu** tài nguyên. |
| “`404` nghĩa là mọi lần thử sau này đều thất bại.” | Tài nguyên có thể được tạo hoặc khôi phục; `404` không cam kết vĩnh viễn. |
| “Danh sách `GET /items?tag=x` rỗng phải trả `404`.” | Thường hợp lý hơn là **`200 OK` cùng `[]`** nếu endpoint/truy vấn hoạt động. |
| “`405` là bất kỳ request bị cấm nào.” | `405` nói **method không được tài nguyên hỗ trợ**; thiếu quyền thường là `403`. |
| “`405` không cần `Allow` nếu body đã nêu method.” | `405` từ origin server **bắt buộc có header `Allow`**. |
| “Có `Allow: DELETE` nghĩa là user này có quyền xóa.” | `Allow` nói method được **tài nguyên hỗ trợ**, không cấp quyền. |
| “`405` và `501` giống nhau.” | `405` là method nhận diện được nhưng không áp dụng cho tài nguyên; `501` là server không hỗ trợ chức năng cần thiết. |
| “`410` là lỗi server tạm thời.” | `410` nói tài nguyên không còn khả dụng và tình trạng **có khả năng lâu dài**. |
| “`410` đảm bảo tuyệt đối tài nguyên không bao giờ quay lại.” | Chuẩn chỉ diễn đạt **likely permanent**, không phải lời hứa vĩnh viễn tuyệt đối. |
| “`410` sẽ tự chuyển hướng qua URL mới.” | `410` **không phải redirect**; muốn chuyển URI dùng mã `3xx` phù hợp. |
| “`DELETE` lần hai trả `404` nghĩa là DELETE không idempotent.” | Idempotency xét **hiệu ứng mong muốn**, không yêu cầu mọi response có cùng status. |
| “`404`, `405` và `410` chắc chắn không được cache vì thuộc `4xx`.” | Ba mã này **có thể cache heuristically** khi điều kiện caching cho phép. |
| “`fetch()` reject thì server chắc đã trả `404`.” | Lỗi DNS/TLS/CORS có thể khiến **không có HTTP response đọc được**. |
| “Chỉ cần ẩn nút trên UI là không ai gọi được URL bị cấm.” | Phân quyền phải được **kiểm tra ở server cho từng request**. |

## 16. Tình huống thực hành

**Tình huống 1 — Không có bản ghi.** `GET /api/products/123456` được xử lý hợp lệ, nhưng database không có sản phẩm đó. Chọn `404`, `405` hay `410`?

**Giải thích:** Thường là **`404 Not Found`**. Không đủ dữ liệu để khẳng định sản phẩm đã bị thu hồi lâu dài; method `GET` không phải vấn đề.

**Tình huống 2 — Sai method.** Một endpoint `/api/products/42` hỗ trợ `GET` và `HEAD` nhưng không hỗ trợ `PUT`. Client gửi `PUT`. Chọn mã gì và thiếu header nào sẽ là lỗi tuân thủ?

**Giải thích:** **`405 Method Not Allowed`** cùng **`Allow: GET, HEAD`**. Thiếu `Allow` trong response `405` do origin phát là không tuân thủ quy tắc bắt buộc.

**Tình huống 3 — Tài liệu bị thu hồi.** Một URL tài liệu từng hoạt động, nay quản trị viên biết nó đã rút bỏ lâu dài và không có bản thay thế. Chọn `404` hay `410`?

**Giải thích:** **`410 Gone`** truyền đạt rõ tình trạng nhiều khả năng lâu dài. `404` vẫn không khẳng định tài nguyên có bao giờ tồn tại.

**Tình huống 4 — Di chuyển URL.** `GET /docs/old` đã chuyển lâu dài đến `/docs/new`. Server muốn client truy cập địa chỉ mới. Nên chọn `410` hay `301`/`308`?

**Giải thích:** Một **redirect lâu dài `301` hoặc `308`** phù hợp hơn khi có URI thay thế. Với request cần giữ method/body, `308` có ràng buộc rõ ràng hơn.

**Tình huống 5 — User khác tổ chức.** Người dùng Beta gọi tài liệu riêng của Alpha. Server muốn không để lộ tài liệu có tồn tại hay không. `404` có được dùng dù tài liệu tồn tại?

**Giải thích:** **Có.** HTTP cho phép che giấu tài nguyên bị cấm bằng `404`. Nhưng server vẫn cần kiểm tra quyền và không để rò rỉ qua body, headers hoặc các endpoint khác.

**Tình huống 6 — DELETE lần hai.** Request đầu `DELETE /items/42` nhận `204`. Lần hai gửi cùng request nhận `404`. Có tự động vi phạm idempotency không?

**Giải thích:** **Không.** Trạng thái cuối cùng vẫn là tài nguyên không còn. Idempotency không đòi các lần gửi lặp trả cùng status.

**Tình huống 7 — Cache trả lỗi cũ.** Client từng nhận `404` cho ID `700`, sau đó tài nguyên `700` đã được tạo. Vì sao client vẫn thấy `404`?

**Giải thích:** Response `404` có thể đã được **cache** và vẫn còn trong thời hạn sử dụng. Cần kiểm tra `Cache-Control`, cache/CDN và cơ chế invalidation/revalidation.

**Tình huống 8 — CORS preflight.** Trình duyệt gửi `OPTIONS` trước `PATCH` và nhận `405`. JavaScript có chắc nhận được `response.status === 405` của request `PATCH`?

**Giải thích:** **Không.** Preflight có thể khiến browser **không gửi `PATCH`**. JavaScript có thể chỉ thấy lỗi CORS. Cần xác định request nào thực sự nhận `405`.

**Tình huống 9 — Server không biết method.** Client gửi một HTTP method không được server nhận diện và server không hỗ trợ chức năng cần thiết. Chọn `405` hay `501`?

**Giải thích:** **`501 Not Implemented`** thường phù hợp với method server không nhận diện/không hỗ trợ ở mức chức năng; `405` dành cho method đã biết nhưng không được hỗ trợ ở tài nguyên đích.

**Tình huống 10 — GET có điều kiện trên tài nguyên bị thu hồi.** Client từng cache một trang và gửi `If-None-Match`. Server biết trang đã bị rút bỏ lâu dài. Có nên luôn trả `304 Not Modified`?

**Giải thích:** **Không.** `304` là kết quả xác thực một biểu diễn còn phù hợp theo điều kiện; nếu tài nguyên đã bị thu hồi và không có biểu diễn hiện tại để tái sử dụng theo điều kiện, `410` có thể là phản hồi đúng. Đừng dùng `304` để che việc tài nguyên đã bị rút bỏ.

**Tình huống 11 — `405` với JSON sai.** Client gửi `PATCH` đến tài nguyên không hỗ trợ `PATCH`, đồng thời body JSON sai cú pháp. Server trả `405`. Điều này chứng minh JSON hợp lệ không?

**Giải thích:** **Không.** Server có thể từ chối theo method trước khi parse body. Status phản ánh lý do request bị từ chối theo quy trình đang áp dụng.

**Tình huống 12 — HTTP/2 stream reset.** Client gửi `GET`, kết nối bị reset trước khi có response headers. Có thể kết luận `404` không?

**Giải thích:** **Không.** Có thể không nhận được status HTTP nào; cần điều tra lỗi stream/connection, proxy và khả năng request đã được xử lý.

## 17. Checklist gỡ lỗi `404`, `405`, `410`

Khi thấy một trong ba mã, hãy đi từ **request → tài nguyên → response → cache/đường truyền**:

1. **Đúng URL chưa?** Kiểm tra scheme/host, base path, API version, ID, path parameter, query và redirect chain.
2. **Đúng method chưa?** Đọc `GET`/`POST`/`PUT`/`PATCH`/`DELETE`/`HEAD`/`OPTIONS`, không tự suy ra từ URL.
3. **Nếu là `405`, có `Allow` không?** Danh sách hiện tại có phù hợp với tài nguyên và cấu hình server không?
4. **Nếu là `404`, có thể đang che giấu tài nguyên không?** Xem chính sách authentication/authorization, tenant và ownership; không khẳng định tài nguyên không tồn tại chỉ từ body lỗi.
5. **Nếu là `410`, server có thật sự biết trạng thái lâu dài không?** Nếu chỉ tạm lỗi, cần mã phù hợp khác; nếu đã chuyển địa chỉ, cân nhắc redirect.
6. **Cache có can thiệp không?** Kiểm tra `Cache-Control`, `Vary`, browser/CDN cache và bản response cũ.
7. **Response từ tầng nào?** Ứng dụng, reverse proxy, CDN, service worker hay gateway?
8. **Có body/metadata hữu ích không?** Đọc Problem Details và headers, tránh tiết lộ dữ liệu nhạy cảm.
9. **Có thực sự nhận HTTP response không?** Phân biệt HTTP status với lỗi DNS, TLS, TCP hoặc CORS.
10. **Client nên làm gì tiếp?** Với `404` sửa URI/quyền hoặc chờ tài nguyên xuất hiện theo hợp đồng; `405` dùng đúng method; `410` ngừng dùng URL cũ hoặc tìm tài nguyên thay thế có chính sách rõ ràng.

**Kết luận:** `404` nói **không tìm thấy/không tiết lộ biểu diễn hiện tại**; `405` nói **HTTP method không được hỗ trợ tại tài nguyên đích** và **bắt buộc có `Allow`**; `410` nói **tài nguyên không còn khả dụng, có khả năng lâu dài**. Hiểu đúng ba trạng thái này giúp giao tiếp client–server nhất quán, tránh đoán sai quyền truy cập, tránh retry vô ích và thiết kế cache/redirect phù hợp.

### Tài liệu tham khảo

- [RFC 9110 — `404 Not Found](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.5): không tìm thấy biểu diễn hiện tại hoặc không muốn tiết lộ sự tồn tại; không chỉ rõ tình trạng tạm/vĩnh viễn.
- [RFC 9110 — `405 Method Not Allowed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6) và [`Allow](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.1): method không hỗ trợ tại tài nguyên đích và header `Allow` bắt buộc.
- [RFC 9110 — `410 Gone](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.11): tài nguyên không còn khả dụng và tình trạng có khả năng lâu dài.
- [RFC 9110 — `403 Forbidden](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4), [`501 Not Implemented](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.2) và [HTTP Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9): các ngữ nghĩa cần phân biệt.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): lưu, tái sử dụng, độ mới và xác thực cache đối với response, bao gồm lỗi HTTP.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): định dạng lỗi có cấu trúc `application/problem+json`.
