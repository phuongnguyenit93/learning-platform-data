# Phân biệt trường của yêu cầu, phản hồi, biểu diễn và điều khiển truyền

Một cuộc trao đổi HTTP không chỉ có URL, method, status code và body. **Các trường HTTP (HTTP header fields)** cung cấp thông tin để client, server và các thành phần trung gian hiểu *đang yêu cầu gì*, *kết quả ra sao*, *nội dung được biểu diễn thế nào* và *thông điệp được truyền hoặc xử lý ra sao*. Khi đọc traffic, một lỗi phổ biến là cố gán mỗi trường vào đúng một nhóm “request”, “response”, “representation” hoặc “transport”. Thực tế, các nhãn này mô tả **những khía cạnh khác nhau và có thể giao nhau**.

Bài thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, nơi người học tìm hiểu toàn bộ hành trình request–response qua URL, method, status code, header, body, phiên bản HTTP và kết nối. Mục tiêu của bài là phân loại các trường **theo chiều thông điệp và theo chức năng**, để giải thích đúng content negotiation, cache, redirect, xác thực và những lỗi truyền tải xảy ra giữa client–server.

Sau bài học, bạn có thể:

- Nhận diện field chủ yếu của request, field chủ yếu của response và field có thể xuất hiện ở cả hai.
- Phân biệt **metadata của biểu diễn** với **chỉ thị xử lý**, **thông tin định tuyến** và **cơ chế đóng khung/truyền tải**.
- Giải thích cùng một field có thể mang vai trò khác nhau theo method, status và chiều truyền.
- Đọc được các ví dụ `Accept`/`Content-Type`, `ETag`/`If-None-Match`, `Location`, `Cache-Control`, `Content-Length`/`Transfer-Encoding` và `Connection`.
- Hiểu điểm khác nhau giữa HTTP/1.1 và HTTP/2–HTTP/3 khi xử lý các trường có liên quan tới kết nối.

## 1. Hai trục phân loại: chiều thông điệp và mục đích của trường

Hãy đặt hai câu hỏi độc lập cho mỗi field:

1. **Nằm ở đâu, do bên nào gửi?** Trong *request* client → server, trong *response* server → client, hay có thể trong cả hai?
2. **Mang ý nghĩa gì?** Mô tả biểu diễn được gửi/được chọn; diễn đạt mong muốn, điều kiện, quyền truy cập, cache và redirect; hay điều khiển việc đóng khung hoặc kết nối hiện tại?

Một bảng tổng quan:

| Chức năng chính | Field thường thấy trong request | Field thường thấy trong response | Điểm cần nhớ |
|---|---|---|---|
| **Đích và ngữ cảnh** | `Host` (HTTP/1.1), `Origin`, `Referer` | `Location` (điều hướng/chỉ tài nguyên), `Server` | Đích của request khác đích mà response đề xuất |
| **Thương lượng nội dung** | `Accept`, `Accept-Language`, `Accept-Encoding` | `Vary` | Một bên nêu khả năng/ưu tiên; bên kia chọn biến thể |
| **Mô tả biểu diễn** | `Content-Type`, `Content-Encoding`, `Content-Language` | Các trường `Content-*` tương ứng, `Content-Location` | Cùng tên có thể mô tả content ở cả hai chiều |
| **Điều kiện và validator** | `If-None-Match`, `If-Modified-Since`, `If-Match` | `ETag`, `Last-Modified` | Yêu cầu có điều kiện đi cùng metadata của biểu diễn |
| **Xác thực/phiên** | `Authorization`, `Cookie` | `WWW-Authenticate`, `Set-Cookie` | Một chiều gửi thông tin hiện có, chiều kia thử thách/cập nhật |
| **Cache và chính sách tái sử dụng** | `Cache-Control` | `Cache-Control`, `Vary`, `Age` | Cùng field name có thể có tác dụng khác tùy phía gửi |
| **Độ dài và điều khiển truyền** | `Content-Length`, `Expect`, `TE` | `Content-Length`, `Transfer-Encoding` (HTTP/1.1), `Retry-After` | Không phải mọi “điều khiển” đều là hop-by-hop |
| **Quản lý một kết nối HTTP/1.1** | `Connection`, `Upgrade` | `Connection`, `Upgrade` | Có ý nghĩa với từng chặng kết nối; quy tắc khác ở HTTP/2/3 |

Các ví dụ trên là **trường thường gặp**, không phải danh sách đầy đủ hay lời khẳng định trường nào cũng bắt buộc. Một số trường (như `Content-Type` và `Cache-Control`) đồng thời nằm ở cột request **và** response. Một số nhóm được đặt theo chức năng, chẳng hạn `ETag` là **validator của biểu diễn đã chọn**, không phải một “field transport”.

### 1.1. Nhìn một thông điệp hoàn chỉnh

Một request HTTP/1.1:

~~~http
POST /orders HTTP/1.1
Host: shop.example
Accept: application/json
Content-Type: application/json
Content-Length: 8
Authorization: Bearer REDACTED_TOKEN

{"id":7}
~~~

Response giả định:

~~~http
HTTP/1.1 201 Created
Location: /orders/7
Content-Type: application/json
Content-Length: 8
Cache-Control: no-store

{"id":7}
~~~

Trong request, `Accept` mô tả **response mong muốn**, còn `Content-Type` mô tả **request body đang gửi**. Trong response, `Content-Type` mô tả **response body thực tế**; `Location` nêu URI tài nguyên được tạo và `Cache-Control` nói về cách lưu trữ/tái sử dụng. Hai thông điệp có body JSON `{"id":7}` dài **8 byte ASCII**, nên `Content-Length: 8` phù hợp ở cả hai phía trong ví dụ.

## 2. Trường gắn với request: client yêu cầu, đề xuất, cung cấp điều kiện

**Request fields** diễn đạt thông tin mà server cần hoặc có thể dùng để xử lý request. Không phải request field nào cũng mô tả request body; nhiều field nói về đích, mong muốn đối với response hoặc điều kiện xử lý.

### 2.1. Xác định đích và nguồn ngữ cảnh

~~~http
GET /products?limit=10 HTTP/1.1
Host: api.example
Origin: https://app.example
Referer: https://app.example/catalog

~~~

- **`Host`** (HTTP/1.1) nêu authority được nhắm tới, giúp server lựa chọn virtual host. Request HTTP/1.1 hợp lệ phải có đúng một dòng `Host`; nhiều dòng `Host` hoặc giá trị không hợp lệ khiến server phải từ chối bằng `400 Bad Request`.
- **`Origin`** mô tả origin phát sinh request trong những ngữ cảnh như CORS. Nó **không** quyết định URI đích thay cho `Host` hoặc request target.
- **`Referer`** có thể mang URI của trang giới thiệu request, phụ thuộc chính sách referrer và ngữ cảnh client. Nó không phải chứng cứ đáng tin về danh tính người dùng.

URL/target và method vẫn là thành phần độc lập của request. Đừng coi `Host` là bản thay thế toàn bộ URL, hoặc coi `Origin` là nơi server phải định tuyến request.

### 2.2. Khả năng và ưu tiên nhận response

~~~http
GET /guides/42 HTTP/1.1
Host: docs.example
Accept: application/json, text/html;q=0.5
Accept-Language: vi, en;q=0.7
Accept-Encoding: gzip, br

~~~

| Field | Client nói gì? | Server có thể phản hồi ra sao? |
|---|---|---|
| `Accept` | Các media type client chấp nhận hoặc ưu tiên | Chọn `Content-Type` phù hợp, hoặc có thể trả `406 Not Acceptable` |
| `Accept-Language` | Ngôn ngữ/ưu tiên ngôn ngữ | Chọn `Content-Language` và cân nhắc `Vary` |
| `Accept-Encoding` | Các content coding client chấp nhận | Gửi `Content-Encoding: gzip` chẳng hạn, hoặc content không mã hóa theo quy tắc |

Các field `Accept*` nói về **điều client mong nhận ở response**. Chúng không mô tả kiểu dữ liệu mà client đang gửi. Field `Content-Type` của *request* mới thể hiện media type của request content.

### 2.3. Xác thực, cookie và điều kiện request

~~~http
GET /private/report HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: session=REDACTED
If-None-Match: "report-v6"

~~~

**`Authorization`** mang credentials cho server đích; **`Cookie`** mang cookie thuộc phạm vi request. **`If-None-Match`** đặt điều kiện theo entity tag: ví dụ client có sẵn biểu diễn `"report-v6"` và muốn kiểm tra có cần tải lại không. Các field này không được coi là “representation body”, dù có thể quyết định server có trả representation hay không.

Với request `GET` và điều kiện `If-None-Match` phù hợp, server có thể trả `304 Not Modified` thay vì gửi lại body. Với các method khác, điều kiện không thỏa có thể dẫn đến `412 Precondition Failed` theo quy tắc HTTP. Giá trị của `Authorization` và `Cookie` có thể nhạy cảm; hãy che chúng trong log.

### 2.4. Điều khiển xử lý request

- **`Range`**: client đề nghị lấy một phần biểu diễn. Khi server chấp nhận range request, response thường mang `206 Partial Content` và metadata như `Content-Range`.
- **`Expect: 100-continue`**: client có thể yêu cầu server cho biết tín hiệu tiếp tục trước khi gửi content của request; phản hồi tạm `100 Continue` không phải kết quả cuối cùng.
- **`Cache-Control` trong request**: client nêu các ràng buộc liên quan đến cache, ví dụ `no-cache` đề nghị không sử dụng response đã lưu mà chưa xác thực lại.

Đây là những **chỉ dẫn xử lý**, không phải tất cả đều “điều khiển kết nối” theo nghĩa hop-by-hop.

## 3. Trường gắn với response: kết quả, hướng dẫn bước tiếp theo

Response có **status code** cho biết kết quả ở cấp giao thức, còn các trường bổ sung chi tiết: body là gì, request có cần xác thực lại không, tài nguyên chuyển đi đâu, khi nào nên thử lại.

### 3.1. Redirect và tài nguyên vừa tạo

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/orders
Content-Length: 0

~~~

`Location` đi cùng status redirect cho biết URI tham chiếu của đích mới. `307` và `308` giữ method khi tự động chuyển tiếp theo ngữ nghĩa redirect; một số status redirect khác có lịch sử hành vi đổi method của client, vì vậy phải đọc **status code**, không chỉ nhìn `Location`.

Response dưới đây cũng có `Location` nhưng **không phải redirect**:

~~~http
HTTP/1.1 201 Created
Location: /orders/7
Content-Length: 0

~~~

Ở đây `201` báo tạo tài nguyên thành công, `Location` nhận diện tài nguyên mới. Một trường có thể có ý nghĩa khác khi **status** thay đổi.

### 3.2. Thử thách xác thực và cookie

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports"
Content-Length: 0

~~~

**`WWW-Authenticate`** mô tả cơ chế/thử thách xác thực dành cho client. Nó đóng vai trò bổ sung cho `Authorization` trong request, nhưng hai tên field **không đồng nhất** và không thể thay thế nhau.

Server có thể thiết lập phiên bằng:

~~~http
Set-Cookie: session=REDACTED; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

`Set-Cookie` là response field; client sau đó có thể gửi `Cookie` ở các request phù hợp với phạm vi cookie. Hai field có ngữ nghĩa và cú pháp khác nhau; không gộp các dòng `Set-Cookie` bằng dấu phẩy như một danh sách thông thường.

### 3.3. Chính sách và thông tin phục vụ các request sau

| Field response | Ý nghĩa thường gặp |
|---|---|
| `Date` | Thời điểm thông điệp được tạo theo cú pháp ngày HTTP |
| `Server` | Thông tin về phần mềm origin server (nếu server chọn cung cấp) |
| `Retry-After` | Gợi ý thời gian nên gửi lại sau `503`, `429` hoặc một số redirect |
| `Vary` | Những request field đã ảnh hưởng tới lựa chọn response, rất quan trọng đối với cache |
| `ETag`, `Last-Modified` | Validator/metadata giúp client tạo request có điều kiện |
| `Age` | Độ tuổi ước tính của response trong hệ thống cache, thường do cache trung gian cung cấp |
| `Cache-Control` | Chính sách lưu trữ, độ tươi và điều kiện tái sử dụng response |

`Retry-After` điều khiển *hành vi thử lại của client*; nó không mô tả cách kết nối TCP được đóng. `Date` là metadata của thông điệp, không phải nội dung JSON hay HTML trong body.

## 4. Trường mô tả biểu diễn: xuất hiện ở cả hai chiều

Một **representation (biểu diễn)** là thông tin về trạng thái tài nguyên tại một thời điểm, thể hiện qua content cùng metadata liên quan. Khi client gửi JSON để tạo tài nguyên, nó gửi một biểu diễn trong request. Khi server trả HTML hoặc JSON, nó gửi một biểu diễn trong response. Vì vậy, những field mô tả biểu diễn **không chỉ thuộc response**.

### 4.1. Những trường metadata thường dùng

| Field | Diễn giải | Ví dụ |
|---|---|---|
| `Content-Type` | Media type của biểu diễn, có thể có tham số như charset | `application/json`, `text/html; charset=utf-8` |
| `Content-Encoding` | Các content coding áp dụng lên biểu diễn | `gzip`, `br` |
| `Content-Language` | Ngôn ngữ dự kiến của biểu diễn | `vi`, `en-US` |
| `Content-Location` | URI tham chiếu liên quan đến biểu diễn đang gửi | `/articles/7?lang=vi` |
| `ETag` | Validator của biểu diễn được chọn, thường dùng trong response | `"article-v7"` |
| `Last-Modified` | Thời điểm biểu diễn được sửa lần cuối theo hiểu biết của origin | `Sun, 29 Nov 2026 09:00:00 GMT` |
| `Content-Range` | Phạm vi byte được mô tả trong partial response theo ngữ cảnh | `bytes 0-99/1000` |

Các field `Content-Type`, `Content-Encoding`, `Content-Language` và `Content-Location` là những ví dụ **representation metadata** theo HTTP Semantics. `ETag` và `Last-Modified` là **validator fields** liên quan đến biểu diễn; `Content-Range` mô tả phạm vi nội dung trong một số response, điển hình `206`. Không đánh đồng tất cả với một loại field duy nhất.

### 4.2. `Content-Type` ở request và response

Ví dụ client gửi CSV để server nhập dữ liệu:

~~~http
POST /imports HTTP/1.1
Host: api.example
Content-Type: text/csv; charset=utf-8
Accept: application/json
Content-Length: 7

id,name
~~~

Đoạn trên minh họa body là đúng 7 byte ASCII `id,name`, **không tính ký tự xuống dòng hiển thị khi trình bày Markdown**. Nếu thực sự gửi dấu kết thúc dòng trong tệp CSV, `Content-Length` phải cộng đủ số byte đó. Không lấy `7` làm độ dài cố định của mọi tệp CSV; phải đo byte của body thực gửi.

Nếu server trả thông tin kết quả dạng JSON:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
~~~

`Content-Type: text/csv` ở request nói về **content được upload**. `Content-Type: application/json` ở response nói về **content server trả về**. Trong cả hai trường hợp, cùng một field name mang **cùng chức năng mô tả media type**, nhưng nó áp dụng cho **thông điệp hiện tại**.

### 4.3. `Content-Encoding` không thay `Content-Type`

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

Ví dụ chỉ thể hiện **các field response**, chưa bao gồm content và cơ chế xác định ranh giới thông điệp. Nó có nghĩa: biểu diễn thuộc loại JSON, nhưng các byte content được mã hóa bằng gzip. Client cần giải mã gzip trước khi diễn giải JSON.

`Content-Encoding` mô tả **content coding của biểu diễn**; `Content-Type` mô tả **media type**. Chúng không mâu thuẫn nhau. `Vary: Accept-Encoding` báo cho cache rằng lựa chọn biến thể nén có thể phụ thuộc request field `Accept-Encoding`.

### 4.4. Không có body vẫn có thể có metadata biểu diễn

Không phải cứ có `Content-Type`, `ETag` hoặc `Content-Length` là response có content:

~~~http
HTTP/1.1 304 Not Modified
ETag: "article-v7"
Cache-Control: max-age=60
Vary: Accept-Language

~~~

Response `304` **không chứa message content**. Những field trên giúp cập nhật thông tin cho biểu diễn đã được lưu. Response của request `HEAD` cũng không mang response body dù có thể có metadata tương ứng với `GET`.

`204 No Content` không mang content; `Content-Length` bị cấm trong response `204`. Phải đọc **method và status** trước khi quyết định xử lý body, thay vì suy luận từ sự hiện diện của một field.

### 4.5. `Content-Location` khác `Location`

Hai trường đều có liên quan URI nhưng ngữ nghĩa khác:

- `Location` chủ yếu hướng dẫn **đích redirect** hoặc nhận diện **tài nguyên vừa tạo** theo status.
- `Content-Location` nêu tham chiếu URI có liên quan đến **biểu diễn được bao trong thông điệp**, theo điều kiện ngữ nghĩa của HTTP.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Location: /guides/7?lang=vi
~~~

Đây là những field mô tả một biểu diễn tiếng Việt; không vì thấy `Content-Location` mà tự chuyển hướng client như khi nhận một response redirect có `Location`.

## 5. Điều khiển truyền tải: đóng khung thông điệp và quản lý kết nối

**Điều khiển truyền** có thể nói đến hai lớp dễ nhầm:

- **Đóng khung thông điệp HTTP (message framing):** bên nhận biết content bắt đầu/kết thúc ở đâu và bao nhiêu byte thuộc thông điệp hiện tại.
- **Quản lý một chặng kết nối (connection management):** hai đầu của một kết nối HTTP/1.1 xử lý, duy trì hoặc nâng cấp kết nối như thế nào.

Những chỉ thị ở tầng ứng dụng như `Cache-Control` và `Retry-After` cũng *điều khiển hành vi*, nhưng không phải vì thế chúng trở thành các **hop-by-hop connection fields**.

### 5.1. `Content-Length`: số byte, không phải “loại nội dung”

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
~~~

Trong HTTP/1.1 response trên, `Content-Length: 5` phù hợp với 5 byte ASCII của `hello`. Khi content được mã hóa bằng gzip, `Content-Length` (nếu được gửi hợp lệ để xác định độ dài content) tính theo **số byte đã mã hóa**, không phải độ dài chuỗi sau khi giải nén.

Đây là trường về kích thước content/message framing; **không** phải representation metadata cho biết data là JSON hay XML. Sự xuất hiện và cách hiểu `Content-Length` phụ thuộc method/status; ví dụ response `HEAD` không mang content nhưng có thể báo độ dài của content mà `GET` tương ứng sẽ gửi.

### 5.2. `Transfer-Encoding`: cơ chế truyền HTTP/1.1

HTTP/1.1 có thể dùng transfer coding `chunked` để xác định ranh giới content khi chưa biết trước tổng số byte:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

Về ý tưởng, sau vùng header là một chunk dài 5 byte, dữ liệu `hello`, rồi chunk độ dài 0 đánh dấu kết thúc các chunk; các dòng trên được phân cách theo quy tắc CRLF của HTTP/1.1. Đây là **minh họa dạng văn bản** của chunked encoding. Content logic là `hello`, không bao gồm các dòng kích thước chunk.

**`Transfer-Encoding` khác `Content-Encoding`:**

| Field | Nó nói về điều gì? | Ví dụ |
|---|---|---|
| `Content-Encoding` | Cách **mã hóa biểu diễn**; ảnh hưởng đến cách giải mã content | `gzip` |
| `Transfer-Encoding` | Các **transfer coding** áp dụng khi truyền một thông điệp HTTP/1.1, ví dụ đóng khung chunked | `chunked` |
| `Content-Length` | Độ dài content theo byte trong các ngữ cảnh hợp lệ | `5` |

HTTP/2 và HTTP/3 dùng frame/stream để phân định content; **không dùng `Transfer-Encoding: chunked`**. Hai giao thức này vẫn có thể mang `Content-Length` trong những tình huống phù hợp, nhưng ranh giới stream không được xác định bằng dòng chunked HTTP/1.1.

### 5.3. Những trường quản lý kết nối HTTP/1.1

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: keep-alive, X-Debug-Hop
X-Debug-Hop: proxy-local
Accept: application/json

~~~

`Connection` xác định các tùy chọn hoặc tên field chỉ có ý nghĩa trên **kết nối hiện tại**. Trong ví dụ, `X-Debug-Hop` được nêu rõ là field của chặng kết nối đó; proxy **không được chuyển tiếp** `Connection` hoặc `X-Debug-Hop` như các field end-to-end.

Một số tên hay gặp trong ngữ cảnh điều khiển kết nối/truyền của HTTP/1.1:

| Field | Vai trò và phạm vi |
|---|---|
| `Connection` | Khai báo tùy chọn kết nối và tên field connection-specific |
| `Keep-Alive` | Tham số liên quan duy trì kết nối trong các triển khai HTTP/1.x; không phải metadata của biểu diễn |
| `Upgrade` | Đề xuất đổi sang giao thức khác trên kết nối hiện tại khi thỏa điều kiện |
| `TE` | Cho biết transfer coding/trailer mà client có thể chấp nhận theo ngữ cảnh; khác `Transfer-Encoding` |
| `Transfer-Encoding` | Mô tả các transfer coding của HTTP/1.1 khi truyền content |
| `Trailer` | Nêu tên field dự kiến xuất hiện ở trailer trong các ngữ cảnh thích hợp; không tự nó mang content |

Không phải mọi field trong bảng là một chỉ thị đồng nhất; cần áp dụng quy tắc riêng cho từng field. `Trailer` nói về **trailer section**, còn `Connection` nói về **một chặng**. Không tự gắn nhãn “hop-by-hop” cho mọi field chỉ vì tên field liên quan đến hoạt động truyền.

Trong HTTP/2/HTTP/3, các trường connection-specific kiểu HTTP/1.1 như `Connection`, `Keep-Alive`, `Transfer-Encoding`, `Upgrade` bị cấm trong field block. Một ngoại lệ giới hạn là `TE` trong **request** chỉ có thể mang giá trị `trailers`. Gateway chuyển đổi phiên bản phải xử lý lại các trường và cách đóng khung theo giao thức đích.

## 6. End-to-end và hop-by-hop: trục phạm vi không trùng với trục request/response

Một hệ thống có thể gồm:

~~~mermaid
flowchart LR
    A[Client] --> B[Reverse proxy]
    B --> C[Origin server]
    C --> B
    B --> A
~~~

Trong đường đi này:

- **Field có ngữ nghĩa end-to-end** hướng tới đích xử lý thông điệp hoặc cần giữ ngữ nghĩa qua trung gian, ví dụ `Accept`, `Content-Type`, `Authorization`, `Cache-Control` và `ETag`. Trung gian có thể xử lý/thay đổi trong giới hạn của giao thức và vai trò của mình, nhưng không mặc định bỏ đi chỉ vì đã qua proxy.
- **Field chỉ dành cho một chặng (hop-by-hop)** phục vụ kết nối hoặc hop hiện tại. HTTP/1.1 sử dụng `Connection` để chỉ định các tên field cần loại trước khi chuyển tiếp.

Tình huống:

~~~http
GET /inventory HTTP/1.1
Host: internal.example
Connection: X-Proxy-Trace
X-Proxy-Trace: edge-17
Accept: application/json
Authorization: Bearer REDACTED_TOKEN

~~~

Trước khi forward, proxy phải loại `Connection` và `X-Proxy-Trace` được nó nêu. `Accept` tiếp tục thể hiện ưu tiên media type của client. `Authorization` cần được xử lý theo chính sách xác thực và ranh giới tin cậy; nó là dữ liệu nhạy cảm, không phải một field hop-by-hop mặc định.

**Một field có thể ở request mà vẫn end-to-end** (`Accept`), hoặc ở response mà vẫn end-to-end (`ETag`). Cùng một tên `Connection` có thể xuất hiện ở hai chiều HTTP/1.1, nhưng tác dụng chỉ giới hạn trên kết nối riêng của từng chiều. Vì vậy, không thể suy ra phạm vi chỉ bằng “request hay response”.

## 7. Các cặp field cần đọc cùng nhau

Những cặp sau thường khiến người mới học nhầm **field đầu vào** và **field phản hồi**, hoặc nhầm dữ liệu với lệnh điều khiển.

| Field phía request | Field phía response | Quan hệ thực tế |
|---|---|---|
| `Accept` | `Content-Type` | Client nêu loại muốn nhận; server mô tả loại đã gửi |
| `Accept-Encoding` | `Content-Encoding` | Client nêu content coding chấp nhận; server mô tả coding thực dùng |
| `Accept-Language` | `Content-Language` | Client ưu tiên ngôn ngữ; server mô tả ngôn ngữ biểu diễn |
| `If-None-Match` | `ETag` | Client gửi điều kiện theo validator; server có thể xác nhận hoặc gửi biểu diễn mới |
| `If-Modified-Since` | `Last-Modified` | Client hỏi về thay đổi theo thời điểm; server cung cấp/đối chiếu metadata |
| `Authorization` | `WWW-Authenticate` | Client cung cấp credentials; server có thể yêu cầu/thử thách xác thực |
| `Cookie` | `Set-Cookie` | Client gửi cookie sẵn có; server yêu cầu lưu/cập nhật cookie |
| `Range` | `Content-Range` | Client đề nghị phạm vi; server mô tả phần content được trả nếu đáp ứng theo ngữ nghĩa |
| `Cache-Control` | `Cache-Control` | Client và server cùng có thể đặt ràng buộc cache, nhưng hiệu lực chỉ thị phụ thuộc chiều và ngữ cảnh |

Đây là **quan hệ thường gặp**, không phải lời đảm bảo một field trong request luôn sinh đúng một field trong response. Ví dụ, client gửi `Accept-Encoding: gzip` không ép server phải gzip. Client gửi `If-None-Match` không bảo đảm `304` nếu điều kiện không phù hợp hoặc method/status thay đổi.

## 8. Tình huống thực tế: content negotiation và cache

### 8.1. Client yêu cầu bản tiếng Việt

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept: text/html
Accept-Language: vi, en;q=0.5
Accept-Encoding: gzip

~~~

Giả sử server chọn bản HTML tiếng Việt được mã hóa bằng gzip:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
ETag: "manual-vi-v4-gz"
Cache-Control: public, max-age=120
~~~

Đây là **phần status line và header fields** của response. Để thực sự truyền nội dung, server cần cơ chế đóng khung phù hợp và các byte gzip; đoạn ví dụ chưa bao gồm chúng.

Phân tích theo nhóm:

1. **Request:** `Accept`, `Accept-Language` và `Accept-Encoding` mô tả mong muốn của client.
2. **Response:** `200 OK` cho biết kết quả; các field cho biết biểu diễn nào đã được chọn.
3. **Biểu diễn:** `Content-Type`, `Content-Language` và `Content-Encoding` mô tả nội dung thực tế.
4. **Cache:** `Vary` yêu cầu cache xét các request field ảnh hưởng lựa chọn biến thể; `ETag` là validator; `Cache-Control` đặt giới hạn độ tươi và điều kiện lưu.
5. **Truyền:** Các byte gzip phải được đóng khung theo phiên bản HTTP; `Content-Encoding: gzip` tự nó **không** quy định message framing.

Nếu proxy cache bỏ qua `Vary: Accept-Language`, nó có thể trả biểu diễn tiếng Việt cho request vốn cần biến thể khác. Đây là lỗi **lựa chọn response trong cache**, không phải lỗi phân định byte của kết nối.

### 8.2. Client gửi request có điều kiện

Sau khi có validator, client gửi:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip
If-None-Match: "manual-vi-v4-gz"

~~~

Nếu điều kiện cho `GET` được đánh giá phù hợp, origin có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "manual-vi-v4-gz"
Cache-Control: public, max-age=120
Vary: Accept-Language, Accept-Encoding

~~~

`304` **không mang response body**. Các field response có vai trò xác nhận/cập nhật metadata của bản đã lưu. Sự có mặt của `ETag` không đồng nghĩa server gửi lại biểu diễn. Khi cache tái sử dụng content, nó phải tuân thủ các quy tắc caching và lựa chọn biến thể đã lưu.

### 8.3. Cache-Control trên request khác trên response thế nào?

~~~http
GET /manual HTTP/1.1
Host: docs.example
Cache-Control: no-cache

~~~

Đây là yêu cầu của client đối với cách cache được phép đáp ứng request, thường yêu cầu revalidation trước khi dùng bản lưu. Một response có `Cache-Control: max-age=120` lại mô tả thời gian tươi tối đa mà cache được phép áp dụng theo quy tắc chung.

**`no-cache` không có nghĩa là “cấm lưu”**; `no-store` mới mang chỉ thị không lưu theo ngữ nghĩa và phạm vi của nó. Không thể hiểu các chỉ thị chỉ bằng tên trường `Cache-Control` mà bỏ qua **chiều thông điệp** và các điều kiện caching.

## 9. Tình huống thực tế: redirect và điều khiển hành vi client

Giả sử client gửi:

~~~http
GET /old-path HTTP/1.1
Host: api.example
Accept: application/json

~~~

Server có thể trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /new-path
Content-Length: 0

~~~

- `308` là **status** cho biết redirect vĩnh viễn với ngữ nghĩa giữ method.
- `Location` là **response field** cung cấp URI mới.
- `Content-Length: 0` xác định độ dài content là 0 theo cách đóng khung hợp lệ của response HTTP/1.1 này.
- `Accept` ở request cũ không tự động biến thành `Content-Type` của response redirect.

Nếu server quá tải, trường `Retry-After` có thể được gửi cùng `503 Service Unavailable`:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Length: 0

~~~

`Retry-After: 120` gợi ý client chờ khoảng 120 giây trước khi thử lại; nó **không điều khiển thời gian sống của kết nối TCP** và không làm cho việc gửi lại các method không idempotent trở nên an toàn một cách tự động.

## 10. HTTP/1.1, HTTP/2 và HTTP/3: phân loại vẫn đúng, cách truyền khác

| Khía cạnh | HTTP/1.1 | HTTP/2 và HTTP/3 |
|---|---|---|
| Dòng bắt đầu | Request line hoặc status line dạng văn bản | Pseudo-header như `:method`, `:scheme`, `:authority`, `:path`, `:status` |
| Header fields | Các dòng `Name: value` kết thúc bằng dòng trống | Field block trong frame, nén theo giao thức |
| Tên field | So sánh không phân biệt hoa–thường; có thể hiển thị chữ hoa | Phải truyền chữ thường trong field block |
| Đóng khung content | `Content-Length`, transfer coding `chunked` hoặc quy tắc khác | Frame và stream; không dùng chunked transfer coding |
| Connection-specific fields | `Connection` và các trường liên quan có ngữ nghĩa theo hop | Các trường connection-specific của HTTP/1.1 bị cấm |
| Thông tin biểu diễn | `Content-Type`, `Content-Encoding`, `ETag`... | Giữ ngữ nghĩa HTTP tương ứng qua các phiên bản |

Ví dụ request HTTP/2 ở dạng **field block logic**, không phải byte gói tin thực tế:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /guides/42
accept: application/json
if-none-match: "guide-v3"
~~~

`:method` và `:authority` là **pseudo-header** thuộc giao thức HTTP/2/3, không phải trường tùy biến có tên bắt đầu bằng dấu hai chấm. `accept` vẫn thuộc nhóm thông tin **request negotiation**, `if-none-match` vẫn thuộc nhóm **điều kiện request**. Các nhóm ngữ nghĩa được giữ dù biểu diễn trên đường truyền thay đổi.

Khi proxy chuyển HTTP/1.1 ↔ HTTP/2/3, nó phải chuyển đúng thông tin đích/method/status, giữ ngữ nghĩa của representation fields và xử lý lại framing/connection fields theo phiên bản đích; không thể sao chép nguyên văn `Connection` hoặc `Transfer-Encoding` vào HTTP/2/3.

## 11. Thực hành đọc trường trong Java

Ứng dụng Java 11+ có thể dùng `java.net.http.HttpRequest` và `HttpHeaders` để tách **field gửi lên**, **field có trong response** và **ý nghĩa cần tự diễn giải**. Ví dụ dưới đây chỉ tạo dữ liệu trong bộ nhớ, không gọi server:

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Map;

public class HttpFieldRolesDemo {
    public static void main(String[] args) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example/guides/42"))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .header("If-None-Match", "\"guide-v3\"")
            .GET()
            .build();

        // Nhóm request: mong muốn và điều kiện client gửi.
        System.out.println(request.headers()
            .firstValue("accept").orElse("(absent)"));
        System.out.println(request.headers()
            .firstValue("if-none-match").orElse("(absent)"));

        // Các field mô phỏng của response; không có network I/O.
        HttpHeaders responseHeaders = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("application/json"),
                "ETag", List.of("\"guide-v4\""),
                "Cache-Control", List.of("max-age=60")),
            (name, value) -> true
        );

        // Nhóm representation/validator: nội dung chọn ra và phiên bản.
        String type = responseHeaders
            .firstValue("content-type").orElseThrow();
        String etag = responseHeaders
            .firstValue("etag").orElseThrow();

        // Nhóm chính sách cache: dữ liệu cần parse đúng ngữ pháp.
        String cache = responseHeaders
            .firstValue("cache-control").orElseThrow();

        System.out.println(type);  // application/json
        System.out.println(etag);  // "guide-v4"
        System.out.println(cache); // max-age=60
    }
}
~~~

`HttpHeaders` cho phép tra cứu tên trường không phân biệt hoa–thường, nhưng API trả chuỗi giá trị **không tự động giải thích mọi ngữ nghĩa**. Ứng dụng vẫn phải parse giá trị của `Cache-Control` theo quy tắc cache, không được hạ chữ của `ETag` hoặc ghép các dòng `Set-Cookie` như một danh sách tùy ý.

Khi code gửi request thực sự, `HttpClient` và server/proxy quản lý framing và phiên bản giao thức. Không tự tạo `Content-Length`, `Connection` hoặc các field bị giới hạn khi không có lý do và không hiểu hợp đồng của client library.

## 12. Cách phân tích header khi debug lỗi HTTP

Trước khi kết luận trường nào “sai”, hãy đọc thông điệp theo thứ tự:

1. **Xác định chiều và ngữ cảnh:** request hay response? URL/request target, method, status là gì?
2. **Nhóm field theo chức năng:** thông tin đích, ưu tiên client, authentication, metadata của biểu diễn, cache/redirect, framing/kết nối.
3. **So request với response:** `Accept` đối chiếu `Content-Type`; `Accept-Encoding` đối chiếu `Content-Encoding`; `If-None-Match` đối chiếu `ETag`/status; `Range` đối chiếu `Content-Range`/status.
4. **Kiểm tra body và điều kiện có body:** `HEAD`, `204` và `304` không mang content như response thông thường; `Content-Length` phải được hiểu theo đúng ngữ cảnh.
5. **Kiểm tra phiên bản:** `Transfer-Encoding: chunked` chỉ thuộc HTTP/1.1; HTTP/2/3 có pseudo-header và cách đóng khung riêng.
6. **Kiểm tra trung gian:** proxy có loại connection-specific fields không, có giữ `Vary` và cache metadata không, có thống nhất cách đọc `Content-Length` không?
7. **Bảo vệ dữ liệu nhạy cảm:** không ghi nguyên `Authorization`, `Cookie`, `Set-Cookie` hoặc credentials vào log/tracing không kiểm soát.

### 12.1. Những lỗi phân loại thường gặp

| Nhận định sai | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| “`Content-Type` là response header” | Request cũng có thể gửi content cần mô tả | Field mô tả media type của content trong thông điệp tương ứng |
| “`Accept` nói request body là JSON” | `Accept` mô tả khả năng/ưu tiên **nhận response** | `Content-Type` mô tả content đang gửi |
| “`Content-Encoding` và `Transfer-Encoding` đều là nén” | Transfer coding liên quan vận chuyển/đóng khung HTTP/1.1; content coding liên quan biểu diễn | Đọc riêng hai cơ chế và phiên bản HTTP |
| “Có `ETag` thì chắc chắn response có body” | `304` có thể mang `ETag` mà không có content | Kết hợp method/status với metadata |
| “`Location` luôn có nghĩa redirect” | `201 Created` có thể mang `Location` | Đọc status để hiểu trường |
| “`Cache-Control` chỉ xuất hiện ở response” | Client cũng có thể gửi chỉ thị cache trong request | Diễn giải các directive theo chiều request/response |
| “`Content-Length` luôn là kích thước file gốc” | Nó liên quan số byte content trong thông điệp và các ngoại lệ method/status | Đọc theo framing và content coding thực gửi |
| “`Connection` gửi tới origin qua mọi proxy” | `Connection` điều khiển từng hop HTTP/1.1 | Trung gian loại nó và các field được nêu trước khi forward |
| “HTTP/2 dùng `Transfer-Encoding: chunked` giống HTTP/1.1” | HTTP/2 có cơ chế frame/stream riêng | Chỉ dùng ngữ nghĩa truyền tải của phiên bản tương ứng |

## 13. Bài tập tự kiểm tra có đáp án

### Tình huống A — Một field ở cả hai chiều

Client gửi `POST` với `Content-Type: application/json` và server trả `201` có `Content-Type: text/plain`.

**Hỏi:** Hai field có cùng chức năng không? Field nào “thuộc” request, field nào “thuộc” response?

**Đáp:** Chúng có cùng **chức năng mô tả media type của content** nhưng áp dụng lên **hai thông điệp khác nhau**. Field của request nói client gửi JSON; field của response nói server trả text/plain. Không có quy tắc yêu cầu hai phía phải dùng cùng media type.

### Tình huống B — Không có body nhưng có field mô tả biểu diễn

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v5"
Vary: Accept-Language

~~~

**Hỏi:** Có cần đọc JSON body mới sau vùng header không?

**Đáp:** Không. `304` không mang content. `ETag` và `Vary` phục vụ xác nhận và xử lý cache đối với biểu diễn đã lưu; không phải dấu hiệu chắc chắn có body mới.

### Tình huống C — Redirect và URI

~~~http
HTTP/1.1 201 Created
Location: /orders/9
Content-Length: 0

~~~

**Hỏi:** Client bắt buộc hiểu đây là redirect?

**Đáp:** Không. `201` cho biết tài nguyên được tạo thành công; `Location` thường nhận diện tài nguyên vừa tạo. Chỉ xem `Location` cùng status mới biết vai trò.

### Tình huống D — Mã hóa biểu diễn hay chuyển tải?

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

~~~

**Hỏi:** Hai field `Content-Encoding` và `Transfer-Encoding` mâu thuẫn nhau không?

**Đáp:** Không, vì chúng tác động lên **hai lớp khác nhau**: `gzip` là content coding của biểu diễn; `chunked` là transfer coding để truyền thông điệp HTTP/1.1. Đoạn ví dụ mới gồm status và header, muốn là response hoàn chỉnh phải có chuỗi chunk đúng cú pháp chứa các byte gzip.

### Tình huống E — Proxy bỏ sai field

~~~http
GET /x HTTP/1.1
Host: api.example
Connection: X-Hop-Only
X-Hop-Only: debug
Accept: application/json

~~~

**Hỏi:** Proxy bỏ những field nào trước khi chuyển tiếp?

**Đáp:** Proxy phải bỏ `Connection` và `X-Hop-Only` được nêu là connection-specific. `Accept` vẫn diễn đạt mong muốn response của client; không bỏ nó chỉ vì có proxy.

### Tình huống F — Trường nào cho client, trường nào mô tả dữ liệu?

~~~http
GET /books HTTP/1.1
Host: api.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Server phản hồi có `Content-Language: en` và `Content-Encoding: gzip`.

**Hỏi:** Có thể nói giao thức truyền thất bại chỉ vì response không dùng tiếng Việt không?

**Đáp:** Không. `Accept-Language` nêu ưu tiên client, còn `Content-Language` mô tả ngôn ngữ server đã chọn. Cần kiểm tra logic content negotiation và tính sẵn có của biến thể, thay vì kết luận lỗi **truyền tải**. Với `gzip`, client phải giải mã đúng content coding khi có content.

## 14. Ghi nhớ và tham chiếu

Có thể phân loại một field HTTP bằng **ba nhãn cùng lúc**:

1. **Chiều:** request, response, hoặc cả hai.
2. **Vai trò:** thông tin đích, ưu tiên/điều kiện, metadata của biểu diễn, validator, cache/redirect, hoặc framing/kết nối.
3. **Phạm vi:** end-to-end hay chỉ một chặng kết nối khi giao thức định nghĩa như vậy.

Đừng xếp các nhãn này thành bốn “ngăn kéo” loại trừ nhau. `Content-Type` vừa có thể nằm trong **request** vừa là **representation metadata**; `Cache-Control` có thể nằm ở **cả hai chiều** nhưng điều khiển chính sách cache; `Connection` có thể được gửi trong HTTP/1.1 nhưng chỉ có hiệu lực tại **một hop**. Và dù phân loại đúng, vẫn phải đọc field cùng **URL, method, status, body và phiên bản HTTP** để quyết định hành vi.

Nguồn quy phạm để tra cứu:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): ý nghĩa request/response, representation metadata, validator, conditional request và status code.
- [RFC 9110 — mục 5: Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): field names, field values và các field section.
- [RFC 9110 — mục 8.3: Content-Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3), [mục 8.4: Content-Encoding](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.4) và [mục 8.6: Content-Length](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6).
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): start-line, `Host`, `Connection` và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): pseudo-header, field block, luồng dữ liệu và giới hạn connection-specific fields.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, `Age` và cơ chế tái sử dụng response.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Cookie` và `Set-Cookie`; khi triển khai thực tế nên đối chiếu các bản cập nhật mới hơn.
