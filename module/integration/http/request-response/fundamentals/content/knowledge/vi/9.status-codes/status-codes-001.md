# Ý nghĩa các nhóm mã trạng thái HTTP: 1xx, 2xx, 3xx, 4xx và 5xx

Khi client gửi một HTTP request, server trả về một HTTP response kèm **mã trạng thái** (*status code*) gồm ba chữ số. Mã này cho biết kết quả xử lý request ở **tầng HTTP**: server đang thông báo tiến trình, đã xử lý thành công, yêu cầu client thực hiện thêm bước, request gặp vấn đề, hay server không hoàn tất được việc xử lý. Hiểu năm nhóm mã trạng thái là nền tảng để đọc đúng toàn bộ hành trình request–response, từ URL, method, header và body đến cache, redirect và sự cố kết nối.

> **Nguyên tắc cốt lõi:** Chữ số đầu tiên xác định **nhóm** trạng thái; **mã cụ thể** mới cho biết ý nghĩa chính xác và cách client nên phản ứng. Chẳng hạn, `401` và `403` đều thuộc `4xx` nhưng cách xử lý khác nhau; `301` và `304` đều thuộc `3xx` nhưng `304` không yêu cầu truy cập một URL khác.

## 1. Đọc mã trạng thái trong HTTP response

Với HTTP/1.1, mã trạng thái xuất hiện trên dòng đầu tiên của response (*status line*):

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"id":42,"name":"HTTP fundamentals"}
```

- `HTTP/1.1`: phiên bản giao thức trong dòng trạng thái.
- `200`: mã trạng thái, mang ngữ nghĩa chuẩn.
- `OK`: *reason phrase*, một cụm từ để con người đọc; không nên lập trình dựa vào nội dung cụm từ này.
- Các dòng `Content-Type`, `Cache-Control`: response headers; phần sau dòng trống là response body.

Trong **HTTP/2 và HTTP/3**, trạng thái được biểu diễn bằng pseudo-header `:status` (ví dụ, `:status` có giá trị `200`), không dùng nguyên văn status line `HTTP/1.1 200 OK`. Ngữ nghĩa các mã `1xx`–`5xx` về cơ bản vẫn thống nhất giữa các phiên bản HTTP.

| Nhóm | Khoảng mã | Ý nghĩa chung | Câu hỏi client cần trả lời |
|---|---|---|---|
| **1xx — Informational** | `100`–`199` | Thông báo trung gian trong quá trình trao đổi | Có cần tiếp tục gửi request hoặc chờ response cuối không? |
| **2xx — Successful** | `200`–`299` | Request được tiếp nhận và xử lý thành công theo ngữ nghĩa mã cụ thể | Kết quả nằm trong body, header hay đã được xử lý mà không có body? |
| **3xx — Redirection** | `300`–`399` | Cần hành động bổ sung để hoàn tất việc truy xuất, hoặc có thể dùng bản cache hợp lệ | Có cần theo `Location` hoặc tái sử dụng dữ liệu đã cache không? |
| **4xx — Client Error** | `400`–`499` | Request không thể được đáp ứng do cú pháp, xác thực, quyền, trạng thái tài nguyên hoặc quy tắc khác | Cần sửa request, đăng nhập, đợi hay dừng thử lại? |
| **5xx — Server Error** | `500`–`599` | Server hoặc một thành phần phía server không thể hoàn thành request | Có nên thử lại an toàn, hoặc cần kiểm tra hệ thống phía server? |

Tên nhóm là cách phân loại ở mức giao thức; không phải lời kết luận tuyệt đối về bên “có lỗi”. Ví dụ, `404` có thể là phản hồi hợp lệ khi người dùng truy cập một tài nguyên không tồn tại; `503` thường là tình trạng tạm thời, không nhất thiết có lỗi lập trình.

## 2. Nhóm 1xx — Thông tin trung gian

`1xx` thông báo điều gì đó **trước khi request có kết quả cuối cùng**. Trong trao đổi thông thường, client sẽ còn nhận một response cuối như `200`, `4xx` hoặc `5xx`. Vì thế **không xem `100` hoặc `103` là request đã thành công**.

| Mã | Tên thường gặp | Khi nào gặp và cần hiểu gì? |
|---|---|---|
| `100 Continue` | Tiếp tục | Server cho phép client tiếp tục gửi request body, thường sau header `Expect: 100-continue`. |
| `101 Switching Protocols` | Chuyển giao thức | Trong cơ chế nâng cấp giao thức của HTTP/1.1, server chấp thuận chuyển sang giao thức đã thương lượng, ví dụ WebSocket. |
| `102 Processing` | Đang xử lý | Mã mở rộng từ WebDAV, báo xử lý còn tiếp diễn; không phải kết quả cuối. |
| `103 Early Hints` | Gợi ý sớm | Server gửi gợi ý như preload tài nguyên trước khi có response cuối, nhằm giảm thời gian tải. |

Ví dụ, với một request upload lớn, client có thể gửi header trước:

```http
POST /uploads HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 10485760
Expect: 100-continue

```

Nếu server cho phép gửi nội dung, nó có thể phản hồi:

```http
HTTP/1.1 100 Continue

```

Client gửi tiếp 10 MiB dữ liệu, rồi nhận response **cuối** như `201 Created` hoặc mã lỗi phù hợp. Server cũng có thể trả về mã lỗi cuối ngay, chẳng hạn `413 Content Too Large`, thay vì gửi `100`.

Một response `103 Early Hints` có thể chứa `Link: </app.css>; rel=preload; as=style`, sau đó mới đến response cuối `200 OK`. Không phải client hoặc proxy nào cũng hiển thị riêng các response trung gian. `101` là trường hợp đặc biệt: sau khi nâng cấp giao thức thành công, kết nối chuyển sang quy tắc của giao thức mới.

## 3. Nhóm 2xx — Request thành công

`2xx` cho biết server đã tiếp nhận và thực hiện request **thành công theo ý nghĩa của mã cụ thể**. Điều đó không có nghĩa mọi response `2xx` đều chứa dữ liệu, hoặc một công việc bất đồng bộ đã hoàn tất.

| Mã | Ý nghĩa | Tình huống điển hình |
|---|---|---|
| `200 OK` | Request thành công | `GET` lấy dữ liệu; `PUT`/`POST` trả về kết quả xử lý. Với `HEAD`, response không có body dù trạng thái là `200`. |
| `201 Created` | Một hoặc nhiều tài nguyên mới đã được tạo | `POST /orders` tạo đơn hàng; có thể kèm `Location` trỏ đến tài nguyên chính mới tạo. |
| `202 Accepted` | Request đã được chấp nhận để xử lý, nhưng **chưa bảo đảm hoàn tất** | Gửi tác vụ xuất báo cáo vào hàng đợi; client theo dõi tiến độ qua endpoint riêng. |
| `204 No Content` | Xử lý thành công và **không có response body** | `DELETE` hoàn tất hoặc `PUT` cập nhật mà không cần trả dữ liệu. |
| `205 Reset Content` | Thành công; đề nghị client đặt lại giao diện nhập liệu | Gửi biểu mẫu rồi xóa nội dung trường nhập ở phía client; response không mang body. |
| `206 Partial Content` | Trả về một phần nội dung theo yêu cầu phạm vi | Tải hoặc phát từng phần tệp bằng request header `Range`; response thường có `Content-Range`. |

### Ví dụ: Tạo tài nguyên (`201`) và xóa thành công (`204`)

```http
POST /articles HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"title":"HTTP status codes"}
```

```http
HTTP/1.1 201 Created
Location: /articles/42
Content-Type: application/json

{"id":42,"title":"HTTP status codes"}
```

`201` mô tả hành động **tạo mới**, còn `Location` chỉ địa chỉ tài nguyên mới trong ví dụ này. Ngược lại, nếu thực hiện `DELETE /articles/42` và không cần trả nội dung, server có thể dùng:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Không chèn JSON hoặc thông báo văn bản vào body của `204`. Nếu client cần nhận dữ liệu kết quả, hãy chọn trạng thái thích hợp (thường là `200`) và trả body.

### `202` khác `200` ở đâu?

Khi client gửi `POST /exports`, server có thể trả `202 Accepted` kèm URL kiểm tra công việc. Nếu công việc sau đó thất bại, `202` trước đó vẫn đúng: server **đã nhận yêu cầu xử lý**, chứ chưa cam kết xuất báo cáo thành công. Client nên theo dõi trạng thái công việc qua một request sau thay vì hiểu `202` là “đã có file”.

## 4. Nhóm 3xx — Điều hướng và kiểm tra cache

`3xx` thường chỉ ra rằng client cần thực hiện thêm một bước để có kết quả mong muốn. Hai nhánh cần phân biệt rõ là **đi đến địa chỉ khác** và **dùng lại bản lưu trong cache**.

| Mã | Ý nghĩa | Tác động đến URL và method |
|---|---|---|
| `300 Multiple Choices` | Có nhiều biểu diễn/đích để lựa chọn | Client hoặc người dùng chọn một phương án phù hợp. |
| `301 Moved Permanently` | Tài nguyên đã chuyển địa chỉ lâu dài | Dùng `Location`; với một số user agent, `POST` có thể được đổi thành `GET` khi tự chuyển hướng. |
| `302 Found` | Tài nguyên tạm thời ở địa chỉ khác | Dùng `Location`; một số user agent cũng có thể đổi `POST` thành `GET`. |
| `303 See Other` | Xem kết quả ở URL khác | Phổ biến sau `POST`; client truy cập URL đích bằng `GET` (hoặc `HEAD` nếu request ban đầu là `HEAD`). |
| `304 Not Modified` | Bản đã cache vẫn có thể tái sử dụng sau request có điều kiện | **Không phải chuyển hướng URL**; response `304` không chứa body của tài nguyên. |
| `307 Temporary Redirect` | Chuyển hướng tạm thời | Client phải giữ nguyên HTTP method và request body khi tự đi theo redirect. |
| `308 Permanent Redirect` | Chuyển hướng lâu dài | Client phải giữ nguyên HTTP method và request body khi tự đi theo redirect. |

### Ví dụ: `302` và `307` khác nhau khi gửi `POST`

Giả sử client gửi `POST /checkout` kèm JSON, server trả `Location: /checkout-v2`.

- Với `302`, user agent **có thể** tự chuyển `POST` thành `GET` theo hành vi tương thích lịch sử. Nếu ứng dụng cần tiếp tục gửi `POST` cùng body, `302` có thể gây sai ngữ nghĩa.
- Với `307`, client tự theo redirect **phải giữ nguyên** `POST` và body. `308` cũng có bảo đảm này nhưng biểu thị chuyển hướng **lâu dài**.
- Với `303`, server chủ ý bảo client lấy một tài nguyên khác, thường bằng `GET`. Đây là mô hình **Post/Redirect/Get** để tránh trình duyệt gửi lại form khi tải lại trang kết quả.

Ví dụ redirect HTTP/1.1:

```http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders

```

`Location` có thể là URI tương đối hoặc tuyệt đối. Client cần giới hạn số lần tự theo redirect để tránh vòng lặp; khi redirect sang origin khác, phải xem xét lại việc gửi thông tin nhạy cảm như header xác thực. Không suy ra được cách xử lý request chỉ từ số `3` đầu tiên: **`304` là bài toán cache, không phải URL mới**.

### Ví dụ: Cache với `304 Not Modified`

Lần đầu client lấy tài nguyên:

```http
HTTP/1.1 200 OK
Content-Type: text/css
ETag: "style-v7"
Cache-Control: max-age=60

body { margin: 0; }
```

Khi bản cache cần được xác thực lại, client có thể gửi request điều kiện:

```http
GET /app.css HTTP/1.1
Host: static.example.test
If-None-Match: "style-v7"

```

Nếu biểu diễn chưa thay đổi, server trả:

```http
HTTP/1.1 304 Not Modified
ETag: "style-v7"
Cache-Control: max-age=60

```

Client tái sử dụng **body của bản `200` đã lưu**, đồng thời cập nhật metadata cache theo response `304`. Nếu tài nguyên đã thay đổi, server có thể trả `200 OK` cùng body và validator mới. Với `Last-Modified`, client cũng có thể dùng `If-Modified-Since`; `ETag`/`If-None-Match` thường là cách xác thực chính xác hơn khi cả hai được hỗ trợ.

Hai điểm dễ nhầm:

1. Nếu bản cache còn **fresh** theo chính sách lưu trữ, client có thể dùng ngay mà **không gửi request** xác thực; lúc này không có response `304` mới.
2. `304` phục vụ request `GET` hoặc `HEAD` có điều kiện; không có response body. Header `Vary` (ví dụ `Vary: Accept-Language`) giúp cache phân biệt các biến thể của cùng một URL.

Khả năng lưu cache **không được quyết định chỉ bằng nhóm trạng thái**. Chẳng hạn, `301`, `308` và cả `404` trong một số điều kiện có thể được cache; `302`/`307` cần chính sách cache phù hợp để lưu lại. Hãy xét thêm `Cache-Control`, `Expires`, validator và các quy tắc cache HTTP.

## 5. Nhóm 4xx — Request không được đáp ứng

`4xx` cho biết server không thể hoặc không muốn đáp ứng request **như đã gửi**. Tên “Client Error” là tên phân loại, không có nghĩa luôn do người dùng thao tác sai; server vẫn phải chọn mã đúng theo nguyên nhân.

| Mã | Diễn giải ngắn | Cách xử lý thích hợp |
|---|---|---|
| `400 Bad Request` | Request sai cú pháp, cấu trúc hoặc không thể phân tích hợp lệ | Sửa request/header/body; ví dụ JSON lỗi cú pháp. |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ thông tin xác thực | Xác thực lại; response `401` chứa `WWW-Authenticate` để nêu cơ chế xác thực áp dụng. |
| `403 Forbidden` | Server hiểu request nhưng từ chối cho thực hiện | Kiểm tra quyền/chính sách; đăng nhập lại không mặc nhiên giải quyết được. |
| `404 Not Found` | Không tìm thấy biểu diễn hiện tại của tài nguyên, hoặc server không muốn tiết lộ sự tồn tại | Kiểm tra URL/ID; đừng mặc định tài nguyên bị xóa vĩnh viễn. |
| `405 Method Not Allowed` | URL có thể tồn tại nhưng không hỗ trợ method được dùng | Chọn method được cho phép; response phải có header `Allow`. |
| `406 Not Acceptable` | Không có biểu diễn đáp ứng ràng buộc `Accept`/đàm phán nội dung của request | Điều chỉnh header nhận nội dung hoặc cấu hình biểu diễn. |
| `408 Request Timeout` | Server không nhận đủ request trong thời gian chờ | Kiểm tra đường truyền, cân nhắc gửi lại nếu an toàn. |
| `409 Conflict` | Request xung đột với trạng thái hiện tại của tài nguyên | Đọc lại trạng thái và xử lý xung đột trước khi gửi lại. |
| `410 Gone` | Tài nguyên đã không còn và server biết tình trạng đó có khả năng lâu dài | Ngừng phụ thuộc URL cũ; xem có đích thay thế không. |
| `412 Precondition Failed` | Điều kiện như `If-Match` không được thỏa mãn | Lấy phiên bản mới và thử lại theo quy tắc cập nhật có điều kiện. |
| `413 Content Too Large` | Kích thước nội dung request vượt khả năng/giới hạn | Giảm kích thước hoặc áp dụng cơ chế upload thích hợp. |
| `415 Unsupported Media Type` | Định dạng nội dung gửi không được hỗ trợ | Điều chỉnh `Content-Type` hoặc encoding của request. |
| `422 Unprocessable Content` | Cú pháp và media type hợp lệ nhưng nội dung không xử lý được theo chỉ dẫn | Sửa dữ liệu nghiệp vụ, ví dụ giá trị trường vi phạm ràng buộc. |
| `429 Too Many Requests` | Client đã gửi quá nhiều request theo chính sách giới hạn | Giảm tần suất; nếu có `Retry-After`, tôn trọng thời điểm/thời lượng yêu cầu. |
| `431 Request Header Fields Too Large` | Header quá lớn | Giảm độ dài cookies, token hoặc header liên quan. |
| `451 Unavailable For Legal Reasons` | Tài nguyên bị hạn chế vì lý do pháp lý | Xem thông tin giải thích/phạm vi hạn chế nếu server cung cấp. |

### Phân biệt các cặp mã dễ nhầm

**`400` và `422`:** `400` thường dành cho request không hợp lệ ở mức cú pháp/giao thức; `422` mô tả trường hợp nội dung đã được hiểu nhưng chỉ dẫn bên trong không thể xử lý. API phải quy định rõ cách ánh xạ lỗi validation, vì các API thực tế có thể dùng `400` cho nhiều lỗi dữ liệu.

**`401` và `403`:** `401` liên quan đến xác thực (*authentication*) và cơ chế challenge `WWW-Authenticate`; `403` là từ chối quyền hay chính sách (*authorization/forbidden*). `403` không đòi hỏi client đã đăng nhập trước đó. Trong một số trường hợp server cố ý trả `404` thay vì `403` để tránh tiết lộ tài nguyên.

**`404` và `410`:** `404` chỉ cho biết hiện không có tài nguyên được tìm thấy; `410` thể hiện server biết tài nguyên đã không còn và tình trạng này có khả năng lâu dài.

**`409` và `412`:** Cùng có thể gặp khi hai người sửa một bản ghi. Nếu client dùng `If-Match: "revision-7"` và bản ghi đã đổi phiên bản, `412` diễn đạt đúng việc **điều kiện request không đạt**. Nếu ứng dụng phát hiện xung đột trạng thái mà không dựa trên điều kiện HTTP, `409` thường phù hợp.

**`406` và `415`:** `406` liên quan đến **định dạng response client muốn nhận**, thường qua `Accept`; `415` liên quan đến **định dạng request body client gửi lên**, thường qua `Content-Type`.

### Ví dụ: Lỗi nghiệp vụ với body có cấu trúc

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/version-conflict",
  "title": "Version conflict",
  "status": 409,
  "detail": "Bản ghi đã thay đổi. Hãy tải lại trước khi lưu."
}
```

Đây là ví dụ dùng cấu trúc **Problem Details** (`application/problem+json`, theo RFC 9457) để client và người phát triển hiểu lỗi. Body giúp giải thích, nhưng **mã HTTP vẫn phải đúng**: không nên trả `200 OK` rồi đặt `"success": false` trong JSON cho mọi lỗi. Tránh đưa stack trace, token hoặc thông tin nhạy cảm vào response lỗi.

## 6. Nhóm 5xx — Server chưa hoàn thành request

`5xx` thể hiện server (hoặc gateway/proxy hoạt động thay server) đã gặp vấn đề khi xử lý một request mà nó không thể hoàn tất. Đối với client, cần phân biệt **lỗi nội bộ**, **dịch vụ tạm không sẵn sàng** và **lỗi khi liên hệ upstream**.

| Mã | Ý nghĩa | Ví dụ |
|---|---|---|
| `500 Internal Server Error` | Lỗi nội bộ chung khi không có mô tả phù hợp hơn | Ứng dụng gặp lỗi ngoài dự kiến trong lúc xử lý. |
| `501 Not Implemented` | Server không hỗ trợ chức năng cần để thực hiện request | Server không nhận diện hoặc không hỗ trợ method được yêu cầu. |
| `502 Bad Gateway` | Gateway/proxy nhận response không hợp lệ từ upstream | Reverse proxy kết nối được đến backend nhưng nhận phản hồi không hợp lệ. |
| `503 Service Unavailable` | Dịch vụ tạm thời không thể đáp ứng, thường do quá tải hoặc bảo trì | Server bận; có thể kèm `Retry-After` để hướng dẫn thời gian thử lại. |
| `504 Gateway Timeout` | Gateway/proxy không nhận kịp response từ upstream | Proxy hết thời gian chờ backend hoặc dịch vụ phụ thuộc. |
| `505 HTTP Version Not Supported` | Server không hỗ trợ phiên bản HTTP dùng trong request | Phiên bản giao thức request không được server hỗ trợ. |

Một số mã `5xx` khác thuộc phần mở rộng, ví dụ `507 Insufficient Storage` và `508 Loop Detected` trong WebDAV, `511 Network Authentication Required` cho mạng yêu cầu xác thực truy cập. Không cần ghi nhớ tất cả ngay; trước tiên hãy phân biệt đúng các mã thường gặp.

### Ví dụ: Gateway timeout và dịch vụ tạm không sẵn sàng

```mermaid
flowchart LR
    A[Client] -->|HTTP request| B[Reverse proxy]
    B -->|Forward request| C[Backend]
    C -.->|Không trả lời kịp| B
    B -->|504 Gateway Timeout| A
```

Trong tình huống này, proxy có thể phản hồi `504` dù client chưa bao giờ kết nối trực tiếp đến backend. Nếu backend phản hồi **không hợp lệ**, proxy có thể dùng `502`. Nếu chính dịch vụ đang quá tải hoặc bảo trì, `503` thích hợp hơn:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Type: application/problem+json

{"title":"Service temporarily unavailable","status":503}
```

`Retry-After: 120` đề nghị chờ **120 giây** trước khi thử lại; header này cũng có thể chứa một ngày giờ HTTP hợp lệ. Header mang tính hướng dẫn và không có trên mọi response `503` hoặc `429`.

## 7. Đọc status code cùng method, header và body

Chỉ nhìn status code đôi khi chưa đủ để hiểu điều gì vừa xảy ra:

| Tình huống | Request/response cần đọc thêm | Cách diễn giải |
|---|---|---|
| `GET /articles/42` → `200` | `Content-Type`, body | Server trả biểu diễn của tài nguyên, ví dụ JSON. |
| `POST /articles` → `201` | `Location`, body (nếu có) | Tài nguyên mới đã được tạo; URL có thể nằm trong `Location`. |
| `POST /exports` → `202` | Body mô tả tiến trình hoặc URL theo dõi | Công việc đã được nhận nhưng còn có thể thất bại về sau. |
| `DELETE /articles/42` → `204` | Không có body | Thao tác thành công và không có nội dung trả về. |
| `GET /old-url` → `301` | `Location`, `Cache-Control` | Có đích mới mang tính lâu dài; lưu ý cache và redirect. |
| `GET /app.css` có `If-None-Match` → `304` | `ETag`, metadata cache đã lưu | Dùng lại body trong cache; không tìm body trong response `304`. |
| `GET /files/video.mp4` có `Range` → `206` | `Content-Range`, body | Nhận một phần các byte được yêu cầu. |
| `GET /private` → `401` | `WWW-Authenticate` | Cần cơ chế xác thực phù hợp. |
| `PUT /profile` → `415` | `Content-Type` của request | Server không chấp nhận định dạng dữ liệu đã gửi. |
| `POST /jobs` → `429` | `Retry-After` (nếu có) | Giảm tần suất yêu cầu, chờ và retry có kiểm soát. |
| `GET /reports` → `504` | Thời gian chờ và các hop proxy/backend | Gateway không chờ được upstream; không đồng nghĩa client mất kết nối. |

### Phân biệt lỗi HTTP với lỗi truyền tải

Một HTTP status code chỉ xuất hiện khi client **nhận được HTTP response hợp lệ**. Những tình huống như lỗi DNS, thất bại bắt tay TLS, kết nối TCP bị reset trước khi nhận response, hoặc HTTP/2 stream bị hủy có thể dẫn đến **lỗi mạng/giao thức mà không có mã trạng thái HTTP**.

Trong trình duyệt, JavaScript có thể không đọc được response vì chính sách CORS và thấy lỗi tương tự lỗi mạng; đừng suy ra server chắc chắn trả `500`. Một số thư viện hiển thị `status = 0` khi không có HTTP response khả dụng: **`0` không thuộc dải mã trạng thái HTTP chuẩn**.

Với API `fetch` của trình duyệt, response `404` hay `500` thường **không làm Promise bị reject** nếu HTTP response đã được nhận; cần xem `response.status` hoặc `response.ok` (`true` với `200`–`299`). Promise thường reject với lỗi mạng hoặc các vấn đề khiến response không thể sử dụng:

```js
try {
  const response = await fetch('/api/articles/42');

  if (response.status === 404) {
    console.log('Không tìm thấy bài viết');
  } else if (response.status === 401) {
    console.log('Cần xác thực');
  } else if (!response.ok) {
    console.log('HTTP error:', response.status);
  } else {
    const data = await response.json();
    console.log(data);
  }
} catch (error) {
  console.error('Không nhận được response có thể sử dụng:', error);
}
```

Ngoài ra, khi dùng `HEAD`, không có response body dù trả `200`. Với các response `1xx`, `204`, `304`, không được mong đợi body của tài nguyên. Vì thế code client cần dựa trên **method + status + headers**, rồi mới quyết định cách đọc body.

### Có nên tự động retry?

Retry phụ thuộc cả **nguyên nhân lỗi** và **tính an toàn của method/tác vụ**. `GET` thường có thể thử lại, nhưng `POST` tạo đơn hàng có thể gây tạo trùng nếu request trước đã được thực hiện mà response bị mất. Các method *idempotent* như `PUT` và `DELETE` có ngữ nghĩa cho phép lặp lại request với cùng hiệu ứng dự kiến, song ứng dụng vẫn cần xem tác động phụ và chính sách retry thực tế.

- `400`, `401`, `403`, `404`, `409`, `412`, `415`, `422`: thường cần **sửa request, quyền hoặc trạng thái dữ liệu** trước khi thử lại.
- `429`, `503`: có thể thử lại sau khi giảm tải; ưu tiên `Retry-After` nếu có, kết hợp giới hạn số lần retry, *exponential backoff* và *jitter*.
- `408`, `502`, `504` và một số lỗi mạng: có thể mang tính tạm thời nhưng **không retry mù quáng** các thao tác có thể tạo tác dụng phụ. Nếu API hỗ trợ, cơ chế như `Idempotency-Key` giúp tránh xử lý trùng.
- `500`: cần kiểm tra nguyên nhân và mức độ an toàn của thao tác; không có quy tắc “cứ `5xx` là thử lại vô hạn”.

## 8. Cách kiểm tra trên thực tế

Có thể dùng `curl` để xem status line và headers (thay URL minh họa bằng endpoint có thật của bạn):

```bash
# Hiển thị response headers cùng body
curl -i https://api.example.test/articles/42

# Hiển thị chi tiết trao đổi HTTP, có thể thấy response 1xx trung gian
curl -v https://api.example.test/articles/42

# Tự theo các redirect có Location
curl -L -i https://api.example.test/old-url

# Gửi request có điều kiện bằng ETag
curl -i -H 'If-None-Match: "style-v7"' https://static.example.test/app.css
```

Lưu ý `curl -I` gửi request `HEAD`, nên body không xuất hiện; `curl -L` tự theo redirect và có thể hiển thị nhiều chuỗi response. Trong tab **Network** của trình duyệt, hãy quan sát *Status*, *Request Method*, *Request Headers*, *Response Headers*, *Response* và *Timing* để phân biệt redirect, cache và timeout. Nếu thấy lỗi mạng mà không có status HTTP, kiểm tra DNS, TLS, proxy hoặc CORS thay vì tự gán mã `4xx`/`5xx`.

## 9. Ghi nhớ nhanh theo tình huống

| Khi bạn nhìn thấy… | Hãy hiểu trước tiên… |
|---|---|
| `100` / `103` | Một thông báo sớm; còn cần theo dõi kết quả cuối. |
| `200` / `201` / `204` | Thành công, nhưng lần lượt là trả kết quả / đã tạo mới / không trả body. |
| `202` | Đã nhận xử lý, chưa chắc xong. |
| `301` / `302` / `307` / `308` | Xem `Location` và quy tắc giữ/đổi method. |
| `304` | Tái sử dụng bản cache đã xác thực, không phải lỗi hay URL chuyển hướng. |
| `400` / `401` / `403` / `404` | Lần lượt xem tính hợp lệ request, xác thực, quyền và tài nguyên. |
| `409` / `412` / `422` | Kiểm tra xung đột trạng thái, điều kiện HTTP hoặc nội dung dữ liệu. |
| `429` | Đang bị giới hạn tần suất; giảm tải và đọc `Retry-After` nếu có. |
| `500` / `502` / `503` / `504` | Phân biệt lỗi chung của server, phản hồi upstream sai, tạm không sẵn sàng và upstream timeout. |

Khi thiết kế hoặc debug API, hãy đi theo thứ tự **HTTP method → status code cụ thể → các header liên quan → body → trạng thái mạng**. Cách đọc này giúp xử lý đúng các điểm quan trọng của giao tiếp client–server: nội dung response, chuyển hướng, cache, xác thực, giới hạn tốc độ và lỗi truyền tải.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics, phần Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): định nghĩa chính thức ngữ nghĩa các nhóm và mã phổ biến.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): điều kiện lưu cache, đánh giá độ mới và xác thực lại.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): định dạng mô tả lỗi cho HTTP API.
- [IANA HTTP Status Code Registry](https://www.iana.org/assignments/http-status-codes/http-status-codes.xhtml): danh sách mã đã đăng ký và các mã dành riêng.
