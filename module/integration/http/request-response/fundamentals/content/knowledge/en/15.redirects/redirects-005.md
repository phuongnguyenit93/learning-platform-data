# 303 See Other và mô hình gửi biểu mẫu rồi đọc kết quả

Bạn điền một biểu mẫu mua hàng, nhấn **Đặt hàng** và nhận được trang biên nhận. Sau đó bạn nhấn **Refresh**. Tại sao trang biên nhận có thể tải lại mà trình duyệt không cần gửi lại biểu mẫu tạo đơn hàng?

Một cách thiết kế phổ biến là **Post/Redirect/Get (PRG)**, trong đó server dùng phản hồi **303 See Other** để đưa client từ thao tác ghi dữ liệu sang một request đọc kết quả:

~~~text
1. POST https://shop.example.com/checkout
   Body: item=BOOK-42&qty=1
                  |
                  v
2. HTTP/1.1 303 See Other
   Location: /orders/123/receipt
                  |
        (Client quyết định theo redirect)
                  |
                  v
3. GET https://shop.example.com/orders/123/receipt
                  |
                  v
4. HTTP/1.1 200 OK
   Trang hoặc dữ liệu biên nhận
~~~

**Điểm quan trọng:** 303 không yêu cầu client gửi lại POST đến một đường dẫn khác. Nó chỉ đến **một tài nguyên khác để truy xuất representation của kết quả**. Khi client theo redirect bằng HTTP, request truy xuất mới có thể dùng **GET hoặc HEAD** tùy tình huống, thay vì phát lại body của thao tác ghi trước đó.

Bài học thuộc chương **Chuyển hướng** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Nội dung gắn với hành trình HTTP request-response qua **URL, method, status code, header, body, phiên bản giao thức và kết nối**, đồng thời thực hành phân tích redirect, cache và các lỗi truyền tải để giao tiếp client-server đúng ngữ nghĩa.

**Sau bài này, bạn có thể:**

- Đọc đúng status **303 See Other**, hiểu vai trò của trường **Location** và xác định request tiếp theo.
- Mô tả đầy đủ quy trình **GET biểu mẫu → POST xử lý → 303 → GET kết quả**.
- Hiểu vì sao PRG hạn chế tình huống **Refresh gửi lại POST**, nhưng **không tự chống mọi lần gửi biểu mẫu trùng**.
- Chọn 303 thay vì **200, 201, 202, 301, 302, 307 hoặc 308** khi ngữ nghĩa yêu cầu khác nhau.
- Phân biệt **thành công nghiệp vụ**, **redirect response**, **GET kết quả**, **persistence** và **idempotency**.
- Thiết kế hợp lý URL, Location, session, cookie, thông báo một lần, xác thực và cache.
- Kiểm thử bằng **HTTP messages, curl, Java HttpClient, Spring MVC và browser fetch()**.
- Chẩn đoán redirect loop, 404 sau PRG, sai method, mất session, lỗi CORS và các rủi ro bảo mật.

## 1. Điều 303 thực sự nói với client

**303 See Other** là một mã trạng thái HTTP thuộc nhóm **3xx Redirection**. Nó cho biết server đang hướng user agent đến **một tài nguyên khác** để có thể nhận được **một phản hồi gián tiếp** cho request ban đầu.

Ví dụ một request tạo đơn:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

item=BOOK-42&qty=1
~~~

Sau khi xử lý thao tác, server trả:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Cache-Control: no-store
Content-Length: 0
~~~

Khi theo redirect, một browser thông thường sẽ yêu cầu:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

Và server có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, no-store

<h1>Đơn hàng #123</h1>
<p>Đã tiếp nhận yêu cầu đặt hàng.</p>
~~~

**Đây là hai lượt trao đổi HTTP khác nhau**, không phải một response 303 có body chính là trang biên nhận cuối. 303 có thể có phần nội dung ngắn giải thích/đặt link, nhưng kết quả được client đọc bằng request mới tới URI đích.

### Tách bạch các trách nhiệm

| Bước | Thành phần chịu trách nhiệm | Vai trò |
|---|---|---|
| Gửi biểu mẫu | Browser hoặc HTTP client | Gửi **POST** với dữ liệu cần xử lý |
| Xử lý POST | Backend | Validate, authorize và thực thi hoặc ghi nhận thao tác |
| Trả 303 | Backend | Chỉ URI có thể truy xuất bằng **Location** |
| Resolve Location | Client | Tính target URI của request tiếp theo |
| Theo redirect | Client, nếu policy cho phép | Tạo request retrieval mới, thường là **GET** |
| Trả kết quả | Server ở URI đích | Cung cấp representation của biên nhận/trạng thái |
| Refresh trang kết quả | Browser | Thường lặp lại **GET**, không phải POST ban đầu |

**Không phải mọi client buộc tự động theo redirect.** Một backend client đặt chế độ không theo redirect có thể dừng và hiển thị response 303 cùng Location cho code ứng dụng xử lý.

## 2. Mô hình Post/Redirect/Get (PRG)

Mục đích chính của PRG là **tách thao tác thay đổi trạng thái** (thường là POST) khỏi **trang kết quả người dùng đọc hoặc tải lại** (GET).

~~~text
Browser                  Application              Storage
   |                           |                     |
   | GET /checkout             |                     |
   |-------------------------->|                     |
   | 200 OK (biểu mẫu HTML)    |                     |
   |<--------------------------|                     |
   |                           |                     |
   | POST /checkout            |                     |
   | Form body                 |                     |
   |-------------------------->| Validate/authorize  |
   |                           |---- ghi nhận đơn --->|
   |                           |<--- ID=123 ----------|
   | 303 Location:             |                     |
   | /orders/123/receipt       |                     |
   |<--------------------------|                     |
   |                           |                     |
   | GET /orders/123/receipt   |                     |
   |-------------------------->|---- đọc đơn -------->|
   |                           |<--- dữ liệu ---------|
   | 200 OK (biên nhận)        |                     |
   |<--------------------------|                     |
   |                           |                     |
   | Refresh: GET receipt      |                     |
   |-------------------------->|                     |
~~~

### 2.1. Bước A — GET biểu mẫu

~~~http
GET /checkout HTTP/1.1
Host: shop.example.com
~~~

Server gửi HTML:

~~~html
<form method="post" action="/checkout">
  <label for="item">Mã sản phẩm</label>
  <input id="item" name="item" value="BOOK-42" required>

  <label for="qty">Số lượng</label>
  <input id="qty" name="qty" type="number" min="1" value="1" required>

  <button type="submit">Đặt hàng</button>
</form>
~~~

Khi trình duyệt gửi biểu mẫu HTML này, body thông thường được encode dưới dạng **application/x-www-form-urlencoded** (nếu không chỉ định enctype khác).

### 2.2. Bước B — POST và xử lý nghiệp vụ

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

item=BOOK-42&qty=1
~~~

Backend cần kiểm tra dữ liệu và quyền truy cập. Nếu thao tác thành công, nó phải tạo/ghi nhận **một định danh kết quả** hoặc URI cho phép truy xuất kết quả bằng GET.

Không được dựa vào giả định rằng việc nhận được POST tự bảo đảm giao dịch đã commit. Thứ tự xử lý, transaction, persistence và các lỗi phải được thiết kế rõ ràng.

### 2.3. Bước C — Trả 303 thay vì trả thẳng trang từ POST

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Content-Length: 0
~~~

**Location** nói “hãy xem tài nguyên này”, chứ không nói “hãy gửi nguyên POST lần nữa”. Với browser điều hướng trang bình thường, response này thường dẫn đến request GET mới.

### 2.4. Bước D — GET representation của kết quả

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
~~~

Server đọc đơn có ID 123 rồi trả **200 OK**, hoặc trả status thích hợp khác nếu yêu cầu không hợp lệ, chưa được cấp quyền, resource chưa sẵn sàng hoặc có lỗi.

**303 không bảo đảm đích trả 200**. Nó chỉ định một URI khác, không thay thế việc triển khai route đích và phân quyền truy cập.

### 2.5. Bước E — Refresh trang kết quả

Khi user đang đứng ở URL **/orders/123/receipt**, thao tác Refresh thường lặp lại **GET /orders/123/receipt**.

GET được thiết kế là **safe method**: đọc tài nguyên không được mang ý nghĩa yêu cầu thực hiện một hành động gây thay đổi trạng thái do client chủ ý. Vì vậy tải lại trang biên nhận không nên tạo một đơn hàng mới.

**Quan trọng:** Nếu handler GET lại tạo đơn, gửi thanh toán hoặc gây side effect có ý nghĩa nghiệp vụ, thì PRG không còn đạt mục tiêu. Lỗi nằm ở thiết kế endpoint GET, không phải bản thân status 303.

## 3. PRG giải quyết điều gì và không giải quyết điều gì?

### 3.1. Giảm tình huống “Confirm Form Resubmission”

Nếu server xử lý POST rồi trả **200 OK** với trang kết quả ngay trong response POST:

~~~text
POST /checkout
  |
  | 200 OK (HTML biên nhận)
  v
Trang hiển thị gắn với response POST
  |
  | User nhấn Refresh
  v
Browser có thể cảnh báo cần gửi lại biểu mẫu
~~~

Nhiều browser cảnh báo khi cần phát lại POST, vì POST có thể gây side effect. PRG thay bằng:

~~~text
POST /checkout
  |
  | 303 Location: /orders/123/receipt
  v
GET /orders/123/receipt
  |
  | 200 OK
  v
Refresh -> GET receipt
~~~

Đây là cải thiện rõ ràng đối với trải nghiệm người dùng và luồng navigation.

### 3.2. PRG không tự chống double-click gửi POST

User có thể nhấp nút **Đặt hàng** hai lần rất nhanh, tạo hai request POST trước khi browser nhận 303 đầu tiên.

~~~text
POST /checkout (request A) -> tạo đơn #123
POST /checkout (request B) -> có thể tạo đơn #124
~~~

**303 không loại bỏ request B**. Server cần một giải pháp chống thao tác trùng phù hợp như idempotency key, unique constraint, trạng thái giao dịch, deduplication hoặc thiết kế khóa nghiệp vụ.

### 3.3. PRG không tự chống retry sau timeout

Client có thể không nhận được response từ POST dù server đã xử lý và commit. Một retry POST sau timeout có thể tạo thêm đơn nếu backend không có idempotency.

Vì vậy, **PRG và idempotency bổ sung cho nhau**, không thay thế nhau:

| Vấn đề | PRG có giúp không? | Biện pháp bổ sung |
|---|---|---|
| Refresh trang kết quả gửi lại POST | Có, trong luồng điều hướng thông thường | Thiết kế GET đọc an toàn |
| User double-click trước response | Không bảo đảm | Khóa tương tác phía client và dedup ở server |
| Client retry POST sau timeout | Không bảo đảm | Idempotency key/giao dịch |
| Người dùng quay lại trang form và Submit lại | Không bảo đảm | Quy tắc nghiệp vụ, token chống submit trùng |
| POST đã tạo dữ liệu nhưng GET chưa đọc được | Không | Đồng bộ persistence/read model hoặc trạng thái chờ |
| Tấn công CSRF vào POST | Không | CSRF protection và các kiểm soát xác thực |

### 3.4. Lịch sử browser và nút Back

PRG giúp URL hiện tại sau submit là URL của request GET. Nhưng không bảo đảm mọi thao tác **Back**, browser history, cache form hoặc khôi phục tab đều có cùng hành vi trên mọi browser. Nếu user quay lại biểu mẫu và gửi lần nữa, vẫn có thể là một POST mới.

### 3.5. Không hứa hẹn “exactly once” chỉ nhờ HTTP status

HTTP redirect là cơ chế điều hướng, **không phải giao thức giao dịch phân tán**. Để bảo đảm một hành động chỉ được xử lý một lần về mặt nghiệp vụ, backend phải thực thi các invariant của dữ liệu và xử lý concurrency/retry rõ ràng.

## 4. Ngữ nghĩa HTTP của 303 với các method

303 được định nghĩa để client có thể nhận một phản hồi gián tiếp bằng cách truy xuất tài nguyên khác. Đối với request HTTP, user agent theo redirect có thể thực hiện **GET hoặc HEAD** tới URI đích tùy ngữ cảnh.

### 4.1. POST → 303 → GET

Đây là use case thường thấy nhất:

~~~text
POST /payments
  -> 303 Location: /payments/abc/status
GET /payments/abc/status
  -> 200 OK / 202 Accepted / status khác tùy thiết kế
~~~

Ví dụ thứ hai có thể là một tài nguyên trạng thái, không nhất thiết là biên nhận đã hoàn thành. **Điều 303 chỉ bảo đảm ngữ nghĩa redirect**, không bảo đảm trạng thái thanh toán đã thành công.

### 4.2. HEAD → 303 → HEAD

Với client dùng HEAD để yêu cầu metadata, retrieval request được dùng sau 303 có thể là **HEAD**. Đừng mô tả 303 bằng quy tắc tuyệt đối “mọi trường hợp luôn GET”.

~~~http
HEAD /documents/latest HTTP/1.1
Host: docs.example.com
~~~

Response:

~~~http
HTTP/1.1 303 See Other
Location: /documents/v5
~~~

Client có thể truy xuất metadata của resource được chỉ bằng Location mà không phải tải body như một GET thông thường.

### 4.3. PUT, PATCH, DELETE cũng có thể nhận 303

Không chỉ POST mới có thể nhận 303. Chẳng hạn client DELETE một tài nguyên rồi được hướng đến trang danh sách hoặc trạng thái thao tác:

~~~http
DELETE /tasks/42 HTTP/1.1
Host: api.example.com
~~~

Server có thể trả:

~~~http
HTTP/1.1 303 See Other
Location: /tasks
~~~

Client có thể thực hiện một retrieval request để xem danh sách mới. Tuy nhiên, nếu server muốn **giữ nguyên DELETE** và gửi nó đến URI đích khác, **303 không phù hợp**.

### 4.4. Body gốc không được phát lại như POST khi đã theo 303 bằng GET

~~~text
Request 1: POST /checkout
           Content-Type: application/x-www-form-urlencoded
           Body: item=BOOK-42&qty=1

Response 1: 303 Location: /orders/123/receipt

Request 2: GET /orders/123/receipt
           Không phát lại form body của Request 1
~~~

Nếu client đang xử lý redirect theo mô hình retrieval, các field **Content-Length**, **Content-Type** hay headers khác mô tả body gốc không thể được copy nguyên sang một GET không có body. Những request headers như Authorization/Cookie cũng cần được chọn lại theo origin và chính sách.

## 5. So sánh 303 với 200, 201, 202, 301, 302, 307 và 308

Chọn **303** khi server muốn đưa client tới **resource khác để đọc kết quả**. Đừng dùng 303 chỉ vì quen cách trình duyệt tự điều hướng sau POST.

| Status | Thông điệp chính | Khi dùng sau POST | Có mặc định là PRG không? |
|---|---|---|---|
| **200 OK** | Response trực tiếp cho request | Trả dữ liệu kết quả ngay trong response POST | Không |
| **201 Created** | Tạo tài nguyên thành công | Có thể gửi Location chỉ resource chính vừa tạo | Không; 201 không phải redirect |
| **202 Accepted** | Đã chấp nhận xử lý, chưa chắc hoàn tất | Trả trạng thái/địa chỉ giám sát theo contract | Không |
| **301 Moved Permanently** | URI nguồn chuyển lâu dài | User agent có thể đổi POST → GET | Không nên dựa vào đó cho PRG |
| **302 Found** | Vị trí tạm thời | User agent có thể đổi POST → GET | Có thể tạo flow tương tự ở một số client, nhưng kém rõ ý định |
| **303 See Other** | Xem resource khác để nhận phản hồi gián tiếp | Retrieval tại Location, thường GET | **Phù hợp nhất để diễn đạt PRG** |
| **307 Temporary Redirect** | Chuyển hướng tạm thời, giữ method | Giữ POST khi theo | Không phải PRG |
| **308 Permanent Redirect** | Chuyển hướng lâu dài, giữ method | Giữ POST khi theo | Không phải PRG |

### 5.1. 200 OK ngay sau POST

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

item=BOOK-42&qty=1
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<h1>Đơn hàng 123</h1>
~~~

Đây là một phản hồi hợp lệ nếu hợp đồng nghiệp vụ cho phép. Nhưng browser đang ở response của POST, nên Refresh có thể dẫn đến cảnh báo gửi lại biểu mẫu. Nếu cần một URL biên nhận có thể bookmark/Refresh bằng GET, cân nhắc PRG.

### 5.2. 201 Created: tạo resource, không tự điều hướng

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"created"}
~~~

201 báo rằng request tạo tài nguyên đã thành công và Location có thể nhận diện **tài nguyên chính vừa tạo**. HTTP client **không tự động GET** Location chỉ vì header có mặt.

Trong một REST API, trả **201 + Location + representation** thường rất hợp lý: client có thể đọc kết quả ngay mà không phải gửi request thứ hai.

**303 + Location** lại là một chỉ dẫn xem resource khác để lấy phản hồi gián tiếp. Hai loại response này không thể thay thế chỉ bằng cách đổi status mà không xem contract.

### 5.3. 202 Accepted: tác vụ bất đồng bộ

Một thao tác tạo báo cáo cần chạy lâu:

~~~http
POST /reports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"period":"2026-10"}
~~~

Server có thể trả:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-42","statusUrl":"/jobs/job-42"}
~~~

**202** nói rằng request đã được chấp nhận xử lý, nhưng chưa được hoàn tất tại thời điểm response. Không được diễn giải thành công tác vụ cuối chỉ từ 202.

Server cũng có thể thiết kế flow hiển thị trạng thái với 303 trỏ đến **/jobs/job-42**, nhưng 303 **không tự có nghĩa tác vụ đã chạy xong**. Hợp đồng API phải chỉ rõ representation/status của URI đích.

### 5.4. 301/302: ngoại lệ lịch sử POST → GET

~~~http
HTTP/1.1 302 Found
Location: /orders/123/receipt
~~~

Nhiều browser sẽ GET URI đích sau một POST, giống bề ngoài của PRG. Tuy nhiên, HTTP cho phép user agent **chọn** chuyển POST sang GET với 301/302 để tương thích lịch sử, **không phải bảo đảm áp dụng cho mọi client**.

Khi server thực sự muốn **xem kết quả** sau POST, **303 diễn đạt ý định rõ ràng hơn 302**. Nếu server muốn chuyển endpoint POST tới URI mới và tiếp tục POST, cần xem **307/308**.

### 5.5. 307/308: giữ nguyên method thay vì đọc kết quả

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /uploads/next-node
~~~

Nếu request trước là POST, client theo 307 phải giữ POST. Với **308 Permanent Redirect**, cũng giữ POST nhưng thông báo quan hệ URI lâu dài.

Nếu đích là trang biên nhận chỉ hỗ trợ GET, dùng 307/308 sau POST có thể tạo **POST đến trang biên nhận**, dẫn đến 404/405 hoặc xử lý ngoài ý định.

Ngược lại, nếu cần di chuyển endpoint upload POST sang URI khác, dùng 303 sẽ **không** chuyển tiếp upload body.

### 5.6. 304 Not Modified không phải chuyển hướng

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
If-None-Match: "receipt-v1"
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "receipt-v1"
~~~

304 phục vụ **conditional requests/cache validation**. Nó không yêu cầu client đi tới Location như 303. Đừng xử lý mọi status thuộc nhóm 3xx bằng cùng một hàm “GET Location”.

### 5.7. 303 có phải permanent hay temporary?

**303 không mang ý nghĩa rằng URI nguồn được thay thế vĩnh viễn hoặc tạm thời** theo cách 301/308 và 302/307 mô tả. Nó nói rằng **câu trả lời gián tiếp có thể lấy tại một resource khác**. Đừng gọi 303 là “mã thay URL canonical”.

## 6. Location trong 303: URI reference, không nhất thiết là URL tuyệt đối

Khi xử lý một phản hồi 303, client đọc trường **Location**. Giá trị này là một **URI reference**, có thể tuyệt đối hoặc tương đối. Nó được resolve dựa trên **target URI của request đã tạo ra response**.

Giả sử POST được gửi tới:

~~~text
https://shop.example.com/orders/new?channel=web
~~~

| Location | Đích URI sau resolution | Ghi chú |
|---|---|---|
| **/orders/123/receipt** | https://shop.example.com/orders/123/receipt | Path từ gốc origin |
| **123/receipt** | https://shop.example.com/orders/123/receipt | Path tương đối theo thư mục base |
| **../123** | https://shop.example.com/123 | Đi lên một cấp path logic |
| **?view=receipt** | https://shop.example.com/orders/new?view=receipt | Giữ path, thay query |
| **//receipts.example.net/123** | https://receipts.example.net/123 | Kế thừa scheme, đổi authority |
| **https://example.net/result/123** | https://example.net/result/123 | URI tuyệt đối |

**Bẫy quan trọng:** Với base **/orders/new**, relative **../123** đi đến **/123**, không phải **/orders/123**. Không nối chuỗi URI bằng tay; hãy dùng thư viện URI/URL và tính theo quy tắc URI resolution.

### 6.1. Dấu slash cuối base thay đổi kết quả

~~~text
Base A: https://example.com/checkout
Location: result
Resolved: https://example.com/result

Base B: https://example.com/checkout/
Location: result
Resolved: https://example.com/checkout/result
~~~

Vì vậy, relative Location như **result** chỉ đúng nếu URI base và quy ước slash cuối đã được xác định. Nếu muốn route kết quả không phụ thuộc thư mục hiện tại, reference **/orders/123/receipt** thường dễ dự đoán hơn.

### 6.2. Query-only Location thay query cũ

~~~text
Base:     https://example.com/checkout?coupon=ABC
Location: ?step=receipt
Resolved: https://example.com/checkout?step=receipt
~~~

Query **coupon=ABC** không tự được giữ lại. URI resolution hoạt động trên query component, không merge các tham số form hoặc key/value theo business logic.

### 6.3. Fragment inheritance của redirect 3xx

Người dùng mở URL có fragment:

~~~text
https://example.com/checkout#payment
~~~

Server nhận HTTP request **không có fragment**. Nếu response redirect:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
~~~

thì theo HTTP Semantics, khi Location **không chứa fragment**, user agent xử lý redirect như thể đã **kế thừa fragment từ URI reference ban đầu**, nếu có:

~~~text
https://example.com/orders/123/receipt#payment
~~~

Nếu muốn chỉ rõ fragment đích:

~~~http
Location: /orders/123/receipt#summary
~~~

thì **#summary** thay fragment cũ. **Location: /orders/123/receipt#** có fragment rỗng tường minh nên không kế thừa fragment trước đó.

Fragment không tự được gửi trong HTTP request target, nhưng script ở trang kết quả có thể đọc fragment. Tránh đưa dữ liệu bí mật vào fragment với giả định nó không thể được tiếp xúc qua redirect.

### 6.4. Không đọc Location theo địa chỉ upstream của reverse proxy

~~~text
Client POST:   https://shop.example.com/v1/checkout
Gateway POST:  http://checkout-service:8080/checkout
Backend 303:   Location: /orders/123/receipt
Client GET:    https://shop.example.com/orders/123/receipt
~~~

Client resolve Location theo **URL public của request POST**, không theo **http://checkout-service:8080/checkout**.

Nếu gateway chỉ công bố API dưới **/v1/**, Location này có thể sai vì thiếu prefix. Backend hoặc proxy phải tạo URI hợp lệ theo public contract, ví dụ **/v1/orders/123/receipt** hoặc URL public đầy đủ.

### 6.5. Status 303 không tự sửa URL sai

Khi Location trỏ đến resource không tồn tại, GET tiếp theo có thể trả **404 Not Found**. Khi Location trỏ tới origin khác, client có thể gặp DNS/TLS/CORS hoặc auth errors. Vì vậy phải kiểm thử **toàn bộ chuỗi request-response**, không chỉ xác nhận server đã trả 303.

## 7. Xử lý validation và lỗi trong quy trình PRG

Không phải POST nào cũng cần chuyển hướng. **303 phù hợp khi server có một tài nguyên khác thực sự đáng để client đọc sau thao tác**.

### 7.1. Dữ liệu không hợp lệ

Form gửi quantity âm:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

item=BOOK-42&qty=-3
~~~

Server có thể trả trực tiếp một response lỗi như **400 Bad Request** hoặc **422 Unprocessable Content** theo contract, cùng thông báo và biểu mẫu cần sửa:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: text/html; charset=utf-8

<p>Số lượng phải lớn hơn 0.</p>
~~~

Hoặc server có thể dùng mô hình redirect về form theo một contract riêng, lưu lỗi/giá trị nhập trong session và hiển thị ở GET. Nhưng **không nên dùng 303 để che giấu lỗi**: người dùng và các API clients cần biết thao tác có thực sự thành công hay không.

### 7.2. Chỉ trỏ tới biên nhận khi trạng thái dữ liệu phù hợp

Một quy trình thường hợp lý:

~~~text
POST /checkout
   |
   +-- Lỗi input -> 400/422 với thông báo hữu ích
   |
   +-- Chưa xác thực -> 401/403 hoặc luồng login phù hợp
   |
   +-- Lỗi hệ thống -> 5xx theo ngữ nghĩa tương ứng
   |
   +-- Đã ghi nhận thành công -> 303 tới URI kết quả
~~~

Mã trạng thái lỗi cụ thể phụ thuộc web/API contract. **Không mặc nhiên trả 303 cho mọi POST**.

### 7.3. Transaction và tính nhất quán dữ liệu

Giả sử backend tạo đơn **#123** nhưng ghi dữ liệu chưa commit, trong khi client đã nhận 303 và GET ngay:

~~~text
POST /checkout
  -> 303 /orders/123/receipt
GET /orders/123/receipt
  -> 404 (read model chưa có dữ liệu)
~~~

Đây là vấn đề **thời điểm công bố kết quả**, không phải lỗi cú pháp 303. Có thể khắc phục bằng cách:

- Chỉ phát 303 sau khi thao tác ghi đã được xác nhận ở mức contract.
- Đảm bảo GET đọc được dữ liệu đã commit, nếu hệ thống yêu cầu tính nhất quán ngay.
- Với tác vụ bất đồng bộ, trả một **status resource** có trạng thái pending thay vì giả định kết quả cuối đã sẵn sàng.
- Định nghĩa rõ khi nào trả 200/202/404/503 hoặc hướng dẫn polling cho trạng thái chưa hoàn tất.

### 7.4. Cần một URI kết quả ổn định

Nếu backend vừa trả 303 đến một URI dùng được một lần rồi xóa ngay, user Refresh/Bookmark có thể thất bại. Hãy thiết kế URI kết quả có vòng đời phù hợp: cho phép truy cập có quyền trong khoảng thời gian cần thiết, hoặc có response/status rõ ràng khi hết hạn.

**Không bắt buộc biên nhận phải public**: URI ổn định vẫn có thể yêu cầu authentication/authorization cho đúng tài khoản.

## 8. Session, cookie và thông báo một lần sau PRG

Trong ứng dụng web truyền thống, sau POST thành công ta thường muốn hiển thị một thông báo như **“Đơn hàng đã được tạo”** trên trang GET. Thông báo đó không nhất thiết được lưu lâu dài trong dữ liệu đơn hàng.

### 8.1. Flash attributes và vòng đời một lần

Một kỹ thuật thường dùng là **flash message/flash attribute**:

~~~text
POST /checkout
   |
   | Lưu thông báo "Đặt hàng thành công" trong trạng thái tạm
   | (thường gắn với session hoặc cơ chế flash)
   |
   | 303 Location: /orders/123/receipt
   v
GET /orders/123/receipt
   |
   | Đọc thông báo flash rồi hiển thị một lần
   v
Trang biên nhận
~~~

Flash attribute thường chỉ dành cho **một lượt điều hướng kế tiếp**, khác với dữ liệu nguồn sự thật như bản ghi đơn hàng. Nếu user Refresh lần nữa và flash message đã bị tiêu thụ, thông báo có thể biến mất trong khi biên nhận vẫn hiển thị bình thường.

### 8.2. Không chỉ dựa vào flash để lưu kết quả nghiệp vụ

Sai tư duy:

~~~text
POST /checkout
  -> không lưu đơn hàng
  -> đặt toàn bộ order vào flash
  -> 303 /receipt
~~~

Nếu flash hết hạn, session mất, request GET bị retry hoặc người dùng mở URL trong tab khác, biên nhận có thể không còn dữ liệu.

**Dữ liệu nghiệp vụ cần có nguồn lưu phù hợp**; flash chỉ giữ một thông báo hoặc trạng thái UI tạm thời. Với dữ liệu nhạy cảm, cần áp chính sách session và không đưa object/token quan trọng vào nơi không được bảo vệ.

### 8.3. Cookie qua response 303

Một response 303 cũng có thể gửi **Set-Cookie**:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0
~~~

Browser xử lý cookie theo các quy tắc Domain, Path, Secure, HttpOnly, SameSite và chính sách riêng. Nếu cookie được chấp nhận, request GET tiếp theo có thể gửi nó lại khi URI đích phù hợp phạm vi cookie.

**Không có bảo đảm mọi cookie sẽ được gửi**: redirect khác host, path, site hoặc scheme có thể làm thay đổi phạm vi cookie.

### 8.4. 303 sau login và xác thực

Một luồng login bằng form có thể:

~~~text
POST /login
  -> kiểm tra thông tin đăng nhập
  -> tạo session an toàn
  -> 303 Location: /dashboard
GET /dashboard
  -> đọc trang cần xác thực
~~~

Đây cũng là một dạng PRG. Nhưng status 303 **không thực hiện xác thực**: backend vẫn phải validate credentials, tạo session đúng chuẩn, phòng session fixation và bảo vệ endpoint GET.

### 8.5. Authorization và kiểm tra quyền ở GET đích

Đừng cho rằng một URL **/orders/123/receipt** là an toàn chỉ vì nó chỉ xuất hiện trong Location sau POST. User có thể gõ URL trực tiếp hoặc đoán một ID khác.

GET phải xác thực và kiểm tra người gọi có quyền đọc đơn **#123**. Không coi sự tồn tại của Location là bằng chứng người dùng được phép đọc mọi order IDs.

## 9. Cache và PRG: 303, 200 GET và dữ liệu cá nhân

Trong PRG, có ít nhất hai response:

~~~text
Response A: 303 See Other cho POST /checkout
Response B: 200 OK cho GET /orders/123/receipt
~~~

**Mỗi response có ngữ nghĩa cache riêng**. Không được nhầm **303** với response chứa biên nhận hoặc giả định client chỉ cache một kết quả duy nhất.

### 9.1. 303 có thể được cache nếu có explicit freshness

Theo HTTP Semantics, một response **303** có thể cache khi có **thông tin freshness rõ ràng** và đáp ứng các điều kiện caching khác.

Ví dụ minh họa một redirect không gắn dữ liệu riêng tư:

~~~http
HTTP/1.1 303 See Other
Location: /public/info
Cache-Control: public, max-age=60
~~~

Không đúng khi nói **“303 thì chắc chắn không cache được”**. Tuy nhiên, với một POST tạo đơn cá nhân, thường nên áp chính sách hạn chế lưu response hoặc không cần chủ động cache response 303.

### 9.2. Vì sao có thể dùng no-store cho response POST?

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Cache-Control: no-store
Content-Length: 0
~~~

Chỉ thị **no-store** yêu cầu cache không lưu response theo ngữ nghĩa HTTP. Trong các tình huống chứa hoặc liên hệ tới dữ liệu cá nhân, đây có thể là chính sách phù hợp.

Nhưng **no-store không phải biện pháp chống double-submit**, và không thay thế authorization/transaction handling.

### 9.3. Response GET chứa biên nhận cần chính sách riêng

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orderId":123,"status":"created"}
~~~

Response GET có thể chứa thông tin nhạy cảm (địa chỉ giao hàng, giá trị đơn, thông tin cá nhân). Cần chọn **Cache-Control** theo contract và mức độ bảo mật, đồng thời kiểm tra authorization. Không tự đặt **public, max-age** cho mọi GET chỉ vì GET là retrieval method.

### 9.4. Vary và content negotiation

Trang biên nhận có thể trả HTML hoặc JSON tùy **Accept**:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: application/json
~~~

Server có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: private, no-store

{"orderId":123}
~~~

Nếu representation phụ thuộc header request và response được cache, cần thiết kế lựa chọn biến thể đúng, bao gồm **Vary** khi thích hợp. PRG không loại bỏ các nguyên tắc content negotiation của HTTP.

### 9.5. Không chuyển dữ liệu POST vào query chỉ để GET hiển thị được

Sai cách:

~~~http
HTTP/1.1 303 See Other
Location: /receipt?cardNumber=...&address=...
~~~

URL có thể xuất hiện trong history, log, telemetry, Referrer theo policy, hoặc được copy/chia sẻ. **Percent-encoding không mã hóa bảo mật dữ liệu**.

Nên lưu dữ liệu cần thiết trong hệ thống có kiểm soát và dùng một **resource identifier** hoặc một token được thiết kế phù hợp về thời hạn/phân quyền, thay vì nhét thông tin nhạy cảm vào Location.

### 9.6. Query và cache của status URL

Một GET status có query:

~~~text
/jobs/job-42?view=summary
/jobs/job-42?view=details
~~~

có thể có representation khác nhau. Cache key/proxy configuration không nên gộp các target URI không tương đương và không được làm lộ dữ liệu của tài khoản khác.

## 10. Bảo mật của POST → 303 → GET

### 10.1. CSRF phải được bảo vệ tại POST

Một form dùng session cookie có thể bị tấn công **Cross-Site Request Forgery** nếu endpoint POST tin rằng cookie chứng minh người dùng chủ ý thực hiện thao tác.

Các biện pháp tùy nền tảng:

- CSRF token trên form và xác thực server-side.
- Cookie SameSite thích hợp, nhưng không xem SameSite là giải pháp duy nhất.
- Kiểm tra quyền và nguồn request theo chính sách.
- Bảo vệ giao dịch quan trọng bằng xác nhận/idempotency theo contract.

**303 sau POST không ngăn CSRF**: khi server trả 303 thì request POST đã tới server.

### 10.2. Open redirect qua tham số next

Một endpoint:

~~~text
POST /login?next=//untrusted.example.net/welcome
~~~

có thể nhận giá trị **next** không tin cậy. Nếu sau login server trả:

~~~http
HTTP/1.1 303 See Other
Location: //untrusted.example.net/welcome
~~~

thì với base HTTPS, client resolve tới host **untrusted.example.net**. Đây là **network-path reference** có authority khác, không phải đường dẫn nội bộ.

Chống open redirect bằng cách parse/resolve URI, kiểm tra scheme/host/effective port, dùng allowlist hoặc chỉ cho phép relative path nội bộ đã xác minh. Đừng dùng phép kiểm tra chuỗi như **contains("shop.example.com")**.

### 10.3. 303 tới origin khác có thể đổi credential scope

~~~text
POST https://shop.example.com/checkout
303 Location: https://receipts.example.net/orders/123
~~~

Đích khác origin; client có thể phải mở DNS/TLS connection khác. Cookie của host cũ không tự được gửi đến host mới, và Authorization token không nên được copy vô điều kiện. GET mới phải tuân theo chính sách xác thực của đích.

Trong ứng dụng browser, **CORS** và Fetch redirect policy còn ảnh hưởng việc JavaScript đọc response; đó là chuyện khác với bản thân status 303.

### 10.4. Không chuyển từ HTTPS sang HTTP

~~~http
HTTP/1.1 303 See Other
Location: http://shop.example.com/orders/123/receipt
~~~

Nếu user bắt đầu bằng HTTPS, Location trên có thể tạo redirect **downgrade** sang HTTP. Browser/client có thể từ chối, nâng cấp theo chính sách hoặc đi tới kết nối ít an toàn hơn.

Khi xây PRG trên website dùng HTTPS, **Location nên sử dụng URI public bảo mật phù hợp**; một relative Location đúng path thường giúp giữ scheme/authority của request public.

### 10.5. SSRF nếu HTTP client backend tự theo redirect

Một server-to-server HTTP client tự truy cập URL từ người dùng có thể gặp:

~~~text
POST/GET https://public.example.net/action
  -> 303 Location: http://internal.example.local/admin
~~~

Nếu tự follow mà không kiểm tra mỗi hop, client có thể gửi **GET vào mạng nội bộ** ngoài quyền truy cập được thiết kế (**SSRF**). Phải validate URI đích và địa chỉ kết nối thực tế theo chính sách, giới hạn redirects/timeouts và không tự chuyển credentials.

### 10.6. Đừng thực hiện tác vụ có side effect ở GET kết quả

Một handler GET kiểu:

~~~text
GET /orders/123/receipt
  -> charge card
  -> create invoice
  -> send a second order
~~~

vi phạm kỳ vọng về safe retrieval và làm Refresh/bot/link preview gây tác động ngoài dự kiến. GET có thể ghi log hoặc cache, nhưng không nên được dùng để yêu cầu một thao tác gây thay đổi trạng thái nghiệp vụ như thanh toán.

### 10.7. Kiểm tra ownership, không dựa vào ID khó đoán

Một URL biên nhận có UUID dài không thay thế authorization. Hệ thống phải kiểm tra người dùng có quyền đọc tài nguyên trước khi trả representation, kể cả khi URL chỉ được cung cấp trong một response 303 sau thao tác hợp lệ.

## 11. Browser form navigation khác JavaScript fetch()

Một điểm dễ nhầm: **browser điều hướng tài liệu HTML bằng form** và **JavaScript gọi fetch()** đều có thể theo 303, nhưng không nhất thiết tạo cùng trải nghiệm người dùng.

### 11.1. Form HTML truyền thống

~~~html
<form action="/checkout" method="post">
  <input name="item" value="BOOK-42">
  <input name="qty" type="number" min="1" value="1">
  <button type="submit">Đặt hàng</button>
</form>
~~~

Nếu POST nhận 303 Location tới **/orders/123/receipt**, browser trong luồng điều hướng form thông thường sẽ chuyển sang trang GET ở URL đích. Thanh địa chỉ hiển thị URI kết quả và Refresh tiếp theo gắn với GET.

### 11.2. Fetch tự theo 303 nhưng không tự điều hướng thanh địa chỉ

~~~javascript
const response = await fetch("/checkout", {
  method: "POST",
  headers: { "Content-Type": "application/x-www-form-urlencoded" },
  body: new URLSearchParams({
    item: "BOOK-42",
    qty: "1"
  }),
  redirect: "follow"
});

console.log(response.status);
console.log(response.url);
console.log(response.redirected);
~~~

Với **redirect: "follow"**, Fetch có thể tự gửi GET tới Location sau 303 và trả cho code một response cuối cùng (nếu policy/CORS cho phép).

**Nhưng fetch không tự thay đổi trang đang hiển thị hoặc thanh địa chỉ browser** chỉ vì network request đã follow 303. Trong SPA, code cần tự quyết định cập nhật giao diện hoặc điều hướng. Đây là lý do **API trả 303** không tự tạo đầy đủ trải nghiệm PRG cho mọi frontend JavaScript.

### 11.3. Tự điều hướng sau khi fetch: cần một contract thích hợp

Nếu frontend thực sự muốn đổi trang, có thể thiết kế:

- Gửi form theo navigation truyền thống để browser tự xử lý PRG.
- Hoặc API trả **201 Created + Location** hoặc JSON chứa một URI đáng tin cậy; frontend kiểm tra kết quả rồi chủ động điều hướng.
- Hoặc dùng **fetch + redirect: "follow"**, sau đó chọn điều hướng theo **response.url** khi phù hợp với contract và security policy.

Ví dụ minh họa sau khi fetch hoàn tất:

~~~javascript
if (response.ok) {
  // Chỉ điều hướng nếu URL đã được xác nhận là đích tin cậy.
  const target = new URL(response.url);
  if (target.origin === window.location.origin) {
    window.location.assign(target.href);
  }
}
~~~

Đoạn này minh họa **SPA tự điều hướng**, không phải một quy tắc bắt buộc của PRG. Trong một frontend thật cần xét CORS, URL allowlist, response status, tránh tải lại không cần thiết và chính sách authentication.

### 11.4. Fetch manual không bảo đảm đọc được Location

~~~javascript
const response = await fetch("/checkout", {
  method: "POST",
  body: new URLSearchParams({ item: "BOOK-42", qty: "1" }),
  redirect: "manual"
});
~~~

Trong browser, manual redirect thường có thể được trả về cho JavaScript dưới dạng **opaque redirect response** (**opaqueredirect**); code **không được giả định sẽ đọc được header Location**.

Điều này khác với nhiều backend HTTP clients, vốn cho phép tắt auto-follow và đọc raw 303/Location trực tiếp.

### 11.5. Redirect mode "error" dùng khi không muốn tự theo

~~~javascript
await fetch("/checkout", {
  method: "POST",
  body: new URLSearchParams({ item: "BOOK-42", qty: "1" }),
  redirect: "error"
});
~~~

Nếu có redirect, Fetch có thể từ chối request theo policy thay vì trả một response đã follow. Điều này hữu ích khi ứng dụng không cho phép gửi request tới đích ngoài dự kiến.

### 11.6. CORS và preflight là các request riêng

Trong SPA, POST với JSON tới một API khác origin có thể kích hoạt **OPTIONS preflight**. Nếu sau đó có 303 dẫn đến GET, log có thể xuất hiện:

~~~text
OPTIONS /checkout   (preflight, nếu cần)
POST    /checkout   (request nghiệp vụ)
303     Location: /receipt
GET     /receipt    (theo redirect, nếu policy cho phép)
~~~

**Không nhầm OPTIONS là method được chuyển từ POST bởi 303**. Preflight phục vụ kiểm tra quyền cross-origin của browser, không phải lượt GET đọc kết quả trong PRG.

## 12. Spring Boot / Spring MVC: dựng một ví dụ PRG hoàn chỉnh

Ví dụ sau dùng **Spring Boot 3 / Spring MVC** với Java 17 trở lên, xây một demo:

1. **POST /checkout** nhận dữ liệu form và lưu đơn hàng vào bộ nhớ.
2. Khi dữ liệu hợp lệ, trả **303 See Other** với Location trỏ tới URI biên nhận.
3. **GET /orders/{id}/receipt** đọc bản ghi và trả representation JSON.

Đây là ví dụ học tập về HTTP, **không phải hệ thống đặt hàng production**: dữ liệu mất khi restart, không có database transaction, CSRF, đăng nhập, kiểm tra quyền, xử lý thanh toán hay idempotency.

### 12.1. Controller Java tự chứa

~~~java
import java.net.URI;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutPrgDemoController {

    private final AtomicLong nextId = new AtomicLong(122);
    private final ConcurrentMap<Long, Order> orders =
        new ConcurrentHashMap<>();

    @PostMapping(
        path = "/checkout",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> checkout(
        @RequestParam String item,
        @RequestParam int qty
    ) {
        if (item.isBlank() || qty < 1) {
            return ResponseEntity.badRequest().build();
        }

        long id = nextId.incrementAndGet();
        orders.put(id, new Order(id, item, qty));

        URI receipt = URI.create("/orders/" + id + "/receipt");
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(receipt)
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @GetMapping(
        path = "/orders/{id}/receipt",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<Order> receipt(@PathVariable long id) {
        Order order = orders.get(id);
        if (order == null) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(order);
    }

    public record Order(long id, String item, int qty) {}
}
~~~

Trong ví dụ:

- **@RequestParam** lấy dữ liệu form **item**, **qty**.
- **AtomicLong** sinh ID mô phỏng.
- **ConcurrentHashMap** lưu bản ghi tạm cho GET đọc.
- **HttpStatus.SEE_OTHER** tạo status **303**.
- **ResponseEntity.location(...)** đặt trường Location.
- **GET** chỉ đọc bản ghi, không tạo đơn mới.
- **CacheControl.noStore()** minh họa chính sách không lưu response vào cache.

Nếu ứng dụng có đường dẫn public prefix ở gateway, **/orders/{id}/receipt** cần được xét lại theo public contract. Nếu lưu đơn hàng nhạy cảm, GET phải có authorization và server-side data protection thực sự.

### 12.2. Chọn 303 tường minh, không mặc định mọi "redirect:" trong MVC đều là 303

Spring MVC hỗ trợ trả view name dạng:

~~~java
return "redirect:/orders/123/receipt";
~~~

Nhưng **đừng mặc định cách trả view name này sẽ phát ra HTTP 303** trong mọi phiên bản/cấu hình. Nhiều cấu hình redirect view thông thường sử dụng **302 Found** theo mặc định.

Nếu contract yêu cầu rõ **303 See Other**, hãy đặt status tường minh bằng **ResponseEntity.status(HttpStatus.SEE_OTHER)** hoặc một redirect view có status được cấu hình đúng.

### 12.3. HTML template thay vì JSON

Trong một website phục vụ con người, GET biên nhận thường trả HTML thay vì JSON. Một controller dùng template engine có thể:

~~~java
@GetMapping("/orders/{id}/receipt")
public String receiptPage(
    @PathVariable long id,
    org.springframework.ui.Model model
) {
    // Giả sử service đã đọc và kiểm tra quyền của order.
    model.addAttribute("orderId", id);
    return "receipt";
}
~~~

Ví dụ này chỉ minh họa sự khác nhau giữa **GET tạo HTML view** và **GET trả JSON**. Không khai báo cả handler HTML và JSON cùng path/method mà thiếu cơ chế phân biệt representation phù hợp; một ứng dụng thực tế cần cấu hình route hoặc content negotiation rõ ràng.

### 12.4. Flash attributes trong Spring MVC

Spring MVC có **RedirectAttributes.addFlashAttribute(...)** cho các luồng redirect view nhằm truyền thông báo tạm sang request tiếp theo. Ví dụ ý tưởng:

~~~java
redirectAttributes.addFlashAttribute(
    "notice", "Đặt hàng thành công"
);
~~~

Nếu muốn dùng đồng thời **flash attributes** và **status 303 tường minh**, cần cấu hình redirect view/status theo cơ chế Spring MVC đang sử dụng và kiểm tra thực tế flash được lưu/tiêu thụ đúng lúc.

**Không giả định** việc chỉ thêm một RedirectAttributes vào phương thức trả ResponseEntity 303 sẽ tự hoạt động giống phương thức trả view name **redirect:**; chi tiết phụ thuộc cơ chế quản lý flash map trong controller/view pipeline.

### 12.5. PRG khi validation thất bại

Trong demo, input sai trả 400. Với website phục vụ form HTML, có thể trả lại view cùng thông báo validation ở chính response POST, hoặc lưu thông tin hiển thị tạm để redirect về GET form.

Điều cần đảm bảo:

- Không tạo đơn hàng khi input không hợp lệ.
- Không đổi POST lỗi thành thông báo thành công chỉ vì muốn thống nhất 303.
- Người dùng có thông tin để sửa form và gửi lại có chủ đích.
- HTTP status/HTML form behavior phù hợp với client và framework.

### 12.6. Cần kiểm tra transaction trước khi trả 303

Trong ứng dụng dùng database, việc sinh ID đơn hàng không nhất thiết đồng nghĩa dữ liệu đã được commit để GET kế tiếp đọc được. Kiểm tra transaction boundary, read replica consistency hoặc dùng một URI status/pending phù hợp trong các hệ thống bất đồng bộ.

## 13. Dùng curl để quan sát POST → 303 → GET

Giả sử controller Spring phía trên đang chạy trên **http://localhost:8080**.

### 13.1. Gửi POST và chỉ xem response đầu

~~~bash
curl -i \
  --data-urlencode 'item=BOOK-42' \
  --data-urlencode 'qty=1' \
  'http://localhost:8080/checkout'
~~~

**--data-urlencode** gửi dữ liệu form và có thể encode các ký tự cần thiết. Không cần thêm **-X POST** chỉ để tạo POST; tùy chọn dữ liệu đã yêu cầu hành vi POST tương ứng.

Nếu input hợp lệ và demo được khởi động, phản hồi có dạng:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Cache-Control: no-store
~~~

ID **123** là ID dự kiến của request hợp lệ đầu tiên khi demo còn nguyên trạng; kết quả thực tế phụ thuộc request đã chạy trước đó.

**Lưu ý:** Theo mặc định curl không bắt buộc tự theo mọi redirect; câu lệnh này phù hợp để quan sát **response 303 đầu tiên**.

### 13.2. Bật tự theo Location và xem method ở từng hop

~~~bash
curl -L -i -v --max-redirs 5 \
  --data-urlencode 'item=BOOK-42' \
  --data-urlencode 'qty=1' \
  'http://localhost:8080/checkout'
~~~

Một trace minh họa:

~~~text
> POST /checkout HTTP/1.1
> Content-Type: application/x-www-form-urlencoded
>
> item=BOOK-42&qty=1

< HTTP/1.1 303 See Other
< Location: /orders/123/receipt

> GET /orders/123/receipt HTTP/1.1

< HTTP/1.1 200 OK
< Content-Type: application/json

{"id":123,"item":"BOOK-42","qty":1}
~~~

Trace này là **kết quả hướng dẫn dự kiến**, không phải log của lệnh đã được chạy. Điều cần nhìn là **POST ở hop đầu** và **GET ở hop tiếp theo**, cùng Location tương đối được resolve đúng.

### 13.3. Thử GET biên nhận riêng

~~~bash
curl -i 'http://localhost:8080/orders/123/receipt'
~~~

GET này chỉ đọc bản ghi trong demo, không tạo một đơn hàng mới. Với hệ thống có xác thực, cần dùng credentials phù hợp; đừng công bố demo trả đơn hàng của mọi ID như một API production.

### 13.4. Thử gửi form lỗi

~~~bash
curl -i \
  --data-urlencode 'item=BOOK-42' \
  --data-urlencode 'qty=-3' \
  'http://localhost:8080/checkout'
~~~

Demo trả **400 Bad Request**, không tạo order và không trả 303. Điều này minh họa **PRG thường chỉ áp dụng khi có resource kết quả hợp lệ để đọc**, không nên luôn redirect bất kể kết quả validation.

### 13.5. Vì sao -I không phải phép thử tương đương?

~~~bash
curl -I 'http://localhost:8080/checkout'
~~~

**-I** thường gửi **HEAD**, trong khi endpoint demo chỉ nhận POST. Nó có thể trả 405 hoặc kết quả khác và **không kiểm thử POST/303/GET**.

### 13.6. Không lạm dụng -X POST khi dùng -L

~~~bash
curl -L -v -X POST \
  --data-urlencode 'item=BOOK-42' \
  'http://localhost:8080/checkout'
~~~

**-X** ép custom method trong curl và có thể tạo trace gây nhầm khi kết hợp chuyển hướng. Khi kiểm tra 303, hãy dùng tùy chọn form-data phù hợp **không cần -X**, quan sát request line thực tế ở từng hop.

### 13.7. Giới hạn số redirect

~~~bash
curl -L -v --max-redirs 3 \
  'http://localhost:8080/checkout'
~~~

Với GET tới endpoint chỉ nhận POST, kết quả có thể không phải redirect; lệnh chủ yếu minh họa cú pháp giới hạn số hop. Một redirect chain thực tế có thể vòng lặp, nên client cần giới hạn redirects/timeouts thay vì theo vô hạn.

### 13.8. PowerShell

Trong Windows PowerShell, có thể gọi **curl.exe** để đảm bảo sử dụng đúng curl CLI:

~~~powershell
curl.exe -L -v --data-urlencode 'item=BOOK-42' --data-urlencode 'qty=1' 'http://localhost:8080/checkout'
~~~

Các đoạn dùng dấu **\** xuống dòng ở trên dành cho shell kiểu Bash. Không dán nguyên cú pháp đó vào mọi loại terminal mà không điều chỉnh.

## 14. Java HttpClient: đọc response 303 và chính sách follow

**java.net.http.HttpClient** có thể được cấu hình không theo redirect hoặc theo redirect. Hai chế độ giúp thấy rõ **server trả 303** khác với **client gửi request GET tới Location**.

### 14.1. Tắt tự theo redirect

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class Inspect303Demo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/checkout")
            )
            .timeout(Duration.ofSeconds(10))
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString(
                "item=BOOK-42&qty=1"
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());
        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI target = response.uri().resolve(location);
                System.out.println("Raw Location: " + location);
                System.out.println("Target URI: " + target);
            });
    }
}
~~~

Nếu demo server trả 303, code sẽ in **status 303** và URI sau resolution, **không tự gửi GET mới**. Lệnh chạy cần localhost server thực sự hoạt động; bài học không giả định đã chạy Java code này.

### 14.2. Cho HttpClient theo redirect

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class Follow303Demo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/checkout")
            )
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString(
                "item=BOOK-42&qty=1"
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URI: " + response.uri());
        System.out.println("Body: " + response.body());

        response.previousResponse().ifPresent(previous -> {
            System.out.println(
                "Previous status: " + previous.statusCode()
            );
            System.out.println(
                "Previous URI: " + previous.uri()
            );
        });
    }
}
~~~

Trong Java HttpClient:

| Redirect policy | Công dụng |
|---|---|
| **NEVER** | Không tự theo Location |
| **NORMAL** | Theo redirect theo chính sách Java; không tự theo **HTTPS → HTTP** |
| **ALWAYS** | Chính sách rộng hơn, không có nghĩa bỏ mọi kiểm tra bảo mật |

Với demo 303 được theo thành công, **response.uri()** có thể là URI GET kết quả và **previousResponse()** cho biết response 303 trước đó. Việc method được server đích nhận là gì nên được xác minh bằng log hoặc handler test, không suy từ chỉ một status cuối.

### 14.3. Tại sao URI.resolve() không quyết định GET?

~~~java
URI original = URI.create(
    "https://shop.example.com/checkout"
);

URI receipt = original.resolve(
    "/orders/123/receipt"
);
~~~

Kết quả là **https://shop.example.com/orders/123/receipt**, nhưng phép **resolve() chỉ tính URI**. **Status 303 và redirect policy** mới quyết định client có tạo request retrieval tiếp theo hay không.

### 14.4. Manual redirect trong backend cần kiểm tra mỗi hop

Nếu ứng dụng tự gửi request đến Location sau 303, cần:

1. Kiểm tra response là **303** và Location tồn tại/hợp lệ.
2. Resolve theo URI của request vừa nhận response.
3. Chọn retrieval method phù hợp; không phát lại POST body của request trước.
4. Kiểm tra scheme, hostname, port, origin và credentials theo chính sách.
5. Giới hạn số redirects, timeout và khả năng redirect loop.
6. Nếu fetch URL không tin cậy, phòng SSRF trên **từng đích kết nối**, không chỉ URL đầu.

### 14.5. Khác biệt với HTTP client backend trả 201

Nếu API trả **201 Created**, ngay cả khi có Location, một redirect engine đúng không tự coi đây là response 303 rồi GET. Client có thể đọc representation 201 hoặc chủ động gửi GET sau một quyết định riêng theo API contract.

## 15. Phân tích lỗi theo từng hop trong PRG

Một flow PRG thực tế có thể thất bại dù backend đã gửi status **303** đúng cú pháp.

### 15.1. Case study: POST thành công, nhưng GET biên nhận trả 404

~~~text
POST /checkout
  -> 303 Location: /orders/123/receipt
GET /orders/123/receipt
  -> 404 Not Found
~~~

Những nguyên nhân đáng kiểm tra:

- Order **#123** thực sự chưa được lưu/commit hoặc dữ liệu chưa sẵn sàng trên read replica.
- Path trong Location sai hoặc public prefix đã bị gateway bỏ.
- ID trong Location không khớp order được ghi nhận.
- Server trả 404 có chủ ý khi tài nguyên không tồn tại hoặc không được phép công bố.
- Request GET đến một host/instance có trạng thái không đồng bộ.

**303 không đảm bảo target GET trả 200**, nhưng nếu hệ thống đã hứa URI biên nhận sẽ đọc được ngay thì đây là lỗi contract cần xử lý.

### 15.2. Case study: Refresh vẫn tạo đơn trùng

Traces:

~~~text
POST /checkout -> tạo đơn #123 -> 303
GET /orders/123/receipt -> 200
Refresh -> GET /orders/123/receipt -> tạo đơn #124 (!)
~~~

Lỗi ở **GET endpoint có side effect**. GET kết quả phải là thao tác retrieval, không tự tạo một đơn mới. Nếu có hành động “xác nhận giao dịch” riêng, nên dùng method và giao thức phù hợp thay vì gắn vào GET.

### 15.3. Case study: user double-click và có hai đơn

~~~text
POST /checkout (A) -> tạo #123 -> 303 /orders/123/receipt
POST /checkout (B) -> tạo #124 -> 303 /orders/124/receipt
~~~

PRG không giúp vì cả A và B đều đã tới server trước khi user đọc trang kết quả. Giải pháp phải nằm ở cơ chế chống gửi trùng **server-side** và contract nghiệp vụ. Tắt nút submit trên browser chỉ là cải thiện UX, không phải bảo đảm chống concurrency hoặc retry.

### 15.4. Case study: người dùng mất trạng thái đăng nhập sau 303

~~~text
POST https://shop.example.com/login
  -> 303 Location: https://account.example.net/dashboard
GET https://account.example.net/dashboard
  -> 401 Unauthorized
~~~

Kiểm tra cookie Domain/Path/Secure/SameSite, authentication state và session trên origin đích. Một cookie host-only của **shop.example.com** không tự được gửi tới **account.example.net**.

### 15.5. Case study: fetch theo 303 thành công nhưng trang không đổi

JavaScript dùng **fetch()** nhận response 200 cuối sau redirect, nhưng URL trên thanh địa chỉ vẫn **/checkout**.

**Đây không nhất thiết là bug HTTP.** Fetch là một network API: nó không tự điều hướng tài liệu chỉ vì response 303. Nếu app muốn mở trang biên nhận, phải thực hiện điều hướng được kiểm soát hoặc dùng form navigation.

### 15.6. Case study: 303 Location từ backend nội bộ

~~~text
Browser: POST https://shop.example.com/v1/checkout
Proxy:   POST http://checkout-service:8080/checkout
Backend: 303 Location: http://checkout-service:8080/receipt/123
~~~

Browser ngoài Internet có thể không phân giải được **checkout-service**. Cần tạo Location theo **public URL contract**; nếu dùng forwarded metadata, chỉ tin proxy được quản lý và kiểm tra path rewrite/prefix.

### 15.7. Case study: loop giữa login và receipt

~~~text
POST /checkout
  -> 303 /orders/123/receipt
GET /orders/123/receipt
  -> 302 /login
GET /login
  -> 302 /orders/123/receipt
GET /orders/123/receipt
  -> ...
~~~

Lỗi không chỉ nằm ở 303 đầu. Có thể session hết hạn, login middleware không đồng bộ, cookie bị giới hạn hoặc state của trang đích sai. Phải ghi **từng status + Location + method + URL** đến khi tìm được vòng lặp.

### 15.8. Case study: 200 của POST bị hiểu là 303

Backend trả **200 OK** cùng body có URL biên nhận, nhưng frontend coi đó là redirect tự động và đợi browser tự chuyển. Không có cơ chế HTTP tự đi đến URL trong JSON chỉ vì nó xuất hiện. Nếu cần PRG, trả **303 + Location**, hoặc thiết kế frontend dùng API contract để chủ động điều hướng.

### 15.9. Bảng triệu chứng và cách kiểm tra

| Triệu chứng | Nguyên nhân có thể | Bằng chứng nên thu |
|---|---|---|
| Refresh cảnh báo submit form | POST trả HTML 200, chưa đi sang GET | Network/history sau submit |
| POST được gửi hai lần | Double-click, retry, network timeout | Request IDs, idempotency keys, transaction log |
| GET receipt trả 404 | URI sai, dữ liệu chưa commit, thiếu prefix | Location, route, log persistence |
| GET receipt trả 403 | User không có quyền đọc | Authenticated principal và quyền trên resource |
| Login thành công nhưng dashboard 401 | Cookie/session không đúng origin/Path | Set-Cookie, Cookie ở GET, host/scheme |
| SPA không tự đổi URL | fetch theo redirect trong nền | response.url, navigation code |
| Browser báo CORS | Preflight/redirect cross-origin bị policy chặn | Origin, OPTIONS, CORS headers |
| Loop liên tục | Login middleware, slash, HTTPS/proxy scheme | Tất cả hop và Location |
| Receipt bị cache nhầm tài khoản | Cache-Control/cache key/quyền chưa đúng | CDN/browser cache, Vary, auth |
| HTTP client dừng ở 303 | Tắt auto-follow hoặc không cho redirect | Client Redirect.NEVER/manual policy |
| Redirect sang HTTP | Location tạo scheme sai | URL public, forwarded proto, TLS termination |
| 405 sau redirect | Client/route dùng method không tương thích | Method thực tại target |
| Response 303 không có Location | Không có URI reference đích | Raw response headers |
| 202 bị hiểu là đã hoàn thành | Asynchronous job chưa xong | Job status contract |

### 15.10. Trình tự điều tra khuyến nghị

1. Ghi **method, target URI, Content-Type, body shape** của request POST đầu (không ghi dữ liệu nhạy cảm).
2. Kiểm tra server **đã xử lý thành công hay thất bại** trước khi trả 303.
3. Đọc **status 303 và raw Location** từ response đầu.
4. Resolve Location theo **target URI public của request POST**.
5. Xác định client có theo redirect không; nếu có, xem **method GET/HEAD và headers thực** của request kế tiếp.
6. Kiểm tra **status, representation, auth, cache** của response ở đích.
7. Nếu có nhiều 3xx, lặp lại với **base URI của mỗi hop**, không dùng URL đầu mãi.
8. Xác minh Refresh hoặc quay lại form có làm phát sinh POST mới, và kiểm tra idempotency nếu nghiệp vụ cần.

## 16. Checklist thiết kế 303/PRG trong ứng dụng thực tế

| Câu hỏi | Cần có câu trả lời |
|---|---|
| POST thực hiện thay đổi gì? | Tạo/cập nhật/đặt lệnh được định nghĩa rõ |
| Khi nào trả 303? | Sau thời điểm xử lý/ghi nhận phù hợp với contract |
| Có resource để GET không? | URI biên nhận, tài nguyên trạng thái hoặc kết quả |
| GET có safe không? | Không thực hiện lại thao tác ghi dữ liệu |
| Ai được GET kết quả? | Authentication + authorization đúng tài nguyên |
| Location có đúng public URL không? | Scheme/host/port/path/prefix/query đúng |
| GET kết quả có thể bị stale không? | Chiến lược consistency/pending state |
| Form invalid được xử lý thế nào? | 400/422 hoặc view/form flow thích hợp |
| POST trùng được phòng thế nào? | Idempotency, transaction, uniqueness phù hợp |
| Session/flash có cần không? | Chỉ dùng cho thông báo UI tạm, không phải nguồn dữ liệu chính |
| Cache của 303 và GET ra sao? | Cache-Control theo dữ liệu và mức độ riêng tư |
| Browser form hay SPA? | Điều hướng tài liệu vs fetch response được phân biệt |
| Có cross-origin redirect không? | CORS, cookies, TLS, credentials được kiểm tra |
| Có giới hạn redirect không? | Giới hạn hops, timeout, tránh loop |
| Các client cần hỗ trợ là gì? | Browser, Java HttpClient, curl, mobile SDK, bên tích hợp |

**Một lựa chọn thường phù hợp:** Với web form dùng điều hướng trình duyệt, POST thành công trả **303** đến một GET biên nhận có phân quyền; với API thuần có thể trả **201 Created + Location + body** để tiết kiệm một request, nếu contract mong muốn như vậy. Không có yêu cầu phải áp PRG cho mọi API.

## 17. Bài tập thực hành có đáp án

Các bài tập dựa trên ngữ nghĩa HTTP và luồng PRG. Những URL dưới **example.com/example.net** là dữ liệu minh họa; nếu đề không nói khác, giả sử client có thể theo redirect và không bị policy chặn.

### Bài 1 — Nhận diện 303

Server nhận POST **/checkout** rồi trả **303 Location: /orders/123/receipt**. Response 303 đã chứa trang biên nhận cuối cùng chưa?

**Đáp án:** **Chưa chắc.** 303 là response hướng client đến resource khác để lấy phản hồi gián tiếp. Client có thể tạo GET hoặc HEAD tới Location; response tiếp theo mới cung cấp representation của resource đích.

### Bài 2 — Vì sao gọi là Post/Redirect/Get?

Hãy nêu ba bước chính của PRG.

**Đáp án:** **POST** xử lý biểu mẫu → server trả **303 redirect** đến một URI khác → client gửi **GET** để đọc kết quả. Một bước GET ban đầu để tải form có thể diễn ra trước ba bước này.

### Bài 3 — Refresh sau PRG

Người dùng đã tới **/orders/123/receipt** qua 303 và GET. Khi Refresh, browser thường lặp lại method nào?

**Đáp án:** **GET**, vì trang hiện tại gắn với response của GET biên nhận. Đó là lợi ích của PRG so với việc trả trực tiếp HTML bằng response POST.

### Bài 4 — PRG có chống double-click?

Người dùng nhấn Submit hai lần trước khi nhận 303, backend nhận hai POST. PRG có bảo đảm chỉ tạo một đơn không?

**Đáp án:** **Không.** Cần cơ chế idempotency/deduplication ở backend, kiểm soát transaction và có thể thêm bảo vệ UX như disable nút Submit.

### Bài 5 — So sánh 303 và 201

API tạo order thành công. Một response **201 Created + Location** khác **303 See Other + Location** thế nào?

**Đáp án:** **201** thông báo đã tạo tài nguyên, có thể mang representation trực tiếp và **không tự yêu cầu follow**. **303** hướng client đến một resource khác để truy xuất phản hồi gián tiếp.

### Bài 6 — Khi nào dùng 202?

POST yêu cầu tạo một báo cáo chạy nền mất vài phút. Có thể khẳng định **303** luôn thay được **202 Accepted** không?

**Đáp án:** **Không.** 202 mô tả request đã được chấp nhận nhưng chưa hoàn tất; 303 chỉ hướng tới resource khác để xem. Một API có thể dùng 202 kèm job status trong body hoặc thiết kế luồng 303 tới trang trạng thái, nhưng phải công bố rõ contract.

### Bài 7 — 302 sau POST

Một browser nhận **302 Location: /receipt** sau POST rồi gửi GET. Có phải 302 bắt buộc mọi HTTP client thực hiện GET không?

**Đáp án:** **Không.** 301/302 cho phép user agent chuyển POST thành GET theo tương thích lịch sử, không phải bảo đảm chung. **303** nói rõ ý định xem resource khác.

### Bài 8 — 307 sau POST

POST **/checkout** được trả **307 Location: /receipt**; endpoint **/receipt** chỉ hỗ trợ GET. Vấn đề là gì?

**Đáp án:** Nếu theo 307, client **giữ POST**, có thể gây **405 Method Not Allowed** hoặc xử lý sai ở đích. Với mục đích xem biên nhận bằng GET, dùng **303** phù hợp hơn.

### Bài 9 — 308 không phải PRG

Server muốn di chuyển URI của một POST sang endpoint khác và tiếp tục gửi POST. Dùng 303 hay 308 nếu URI mới là thay thế lâu dài?

**Đáp án:** **308 Permanent Redirect** thể hiện chuyển URI lâu dài và giữ method khi theo. **303** dùng cho retrieval kết quả, không chuyển tiếp POST body.

### Bài 10 — 303 có luôn là GET?

Một client HEAD nhận **303 Location: /meta**. Có chính xác khi nói mọi 303 đều buộc một GET tiếp theo không?

**Đáp án:** **Không.** Với HTTP, retrieval request sau 303 có thể là **GET hoặc HEAD** phù hợp ngữ cảnh; client còn có thể không tự theo redirect.

### Bài 11 — Body khi POST → GET

POST có body **item=BOOK-42&qty=1** rồi client theo 303 bằng GET. Có nên gắn lại form body vào GET không?

**Đáp án:** **Không.** Request GET mới không phát lại body của POST trước đó theo mô hình PRG. Các content-specific headers cũng phải được xây theo request mới.

### Bài 12 — GET kết quả có được tạo order không?

GET **/orders/123/receipt** đọc biên nhận và đồng thời tạo thêm một order mới. Thiết kế đó có phù hợp PRG không?

**Đáp án:** **Không.** GET cần là retrieval method an toàn theo ngữ nghĩa HTTP. Nếu Refresh GET gây thao tác ghi nghiệp vụ mới, PRG không ngăn được duplicate side effect.

### Bài 13 — Validation thất bại

Người dùng nhập **qty=-2**. Có nên tạo order và trả 303 tới biên nhận thành công chỉ để mọi POST đều redirect không?

**Đáp án:** **Không.** Server phải validate và trả lỗi/thông tin sửa biểu mẫu theo contract, ví dụ 400/422 hoặc luồng redirect form có trạng thái lỗi phù hợp. Không được báo thành công giả.

### Bài 14 — URI từ root

Client POST **https://shop.example.com/checkout**, nhận **Location: /orders/123/receipt**. URL đích là gì?

**Đáp án:** **https://shop.example.com/orders/123/receipt**. Reference bắt đầu bằng **/** nên dùng scheme và authority của request public rồi thay path từ gốc.

### Bài 15 — URI tương đối

Client POST **https://shop.example.com/orders/new**, nhận **Location: 123/receipt**. URL đích?

**Đáp án:** **https://shop.example.com/orders/123/receipt**. Relative path thay segment cuối **new** theo base directory **/orders/**.

### Bài 16 — Dấu slash cuối

Với **Location: result**, tính URI nếu base là **https://shop.example.com/checkout** và nếu base là **https://shop.example.com/checkout/**.

**Đáp án:** Lần lượt là **https://shop.example.com/result** và **https://shop.example.com/checkout/result**. Dấu slash cuối thay đổi base directory.

### Bài 17 — Query-only Location

Base là **https://shop.example.com/checkout?coupon=ABC**, Location là **?step=receipt**. URI sau resolution?

**Đáp án:** **https://shop.example.com/checkout?step=receipt**. Query mới thay query cũ, không tự giữ **coupon=ABC**.

### Bài 18 — Fragment inheritance

Người dùng mở **https://shop.example.com/checkout#pay**, server trả 303 **Location: /receipt/123**. URL sau redirect ở client có thể là gì?

**Đáp án:** **https://shop.example.com/receipt/123#pay**, theo quy tắc kế thừa fragment khi Location của 3xx không chứa fragment. Fragment không được tự gửi trong HTTP request target.

### Bài 19 — Fragment rỗng

303 trả **Location: /receipt/123#**. Client có kế thừa fragment **#pay** từ URL trước không?

**Đáp án:** **Không.** Location có fragment rỗng tường minh; quy tắc kế thừa áp dụng khi fragment không có mặt.

### Bài 20 — Chuyển origin bằng //

303 trả **Location: //receipts.example.net/123** cho một request HTTPS. URI đích và ranh giới nào thay đổi?

**Đáp án:** Đích là **https://receipts.example.net/123**. Host/origin có thể thay đổi, vì vậy phải xét TLS, cookies, credentials và redirect policy.

### Bài 21 — URI upstream không phải base

Client POST **https://shop.example.com/v1/checkout**, gateway POST tới **http://checkout-service:8080/checkout**, backend trả **Location: /receipt/123**. Client resolve thành URI nào?

**Đáp án:** **https://shop.example.com/receipt/123**, không phải hostname nội bộ. URI có thể thiếu public prefix **/v1** nếu gateway chỉ công bố route dưới prefix đó.

### Bài 22 — Flash attribute

Sau POST, ứng dụng muốn hiển thị thông báo “Đặt hàng thành công” ở GET tiếp theo. Có thể dùng flash attribute làm nơi lưu duy nhất toàn bộ order không?

**Đáp án:** **Không nên.** Flash chỉ phù hợp thông báo UI tạm; order phải có nguồn lưu dữ liệu phù hợp để GET/Refresh/Bookmark vẫn đọc được khi cần.

### Bài 23 — Cookie và origin

POST login ở **shop.example.com** trả 303 tới **account.example.net**, sau đó GET báo chưa đăng nhập. Có thể do đâu?

**Đáp án:** Cookie/session có thể được ràng buộc với host cũ, hoặc Path/Secure/SameSite không phù hợp. Cần kiểm tra **Set-Cookie** của response và **Cookie** của GET, cùng cách chia sẻ trạng thái đăng nhập giữa các origin.

### Bài 24 — Cache 303

Có đúng rằng response 303 **không bao giờ** có thể được cache?

**Đáp án:** **Không.** 303 có thể cache khi có explicit freshness information và đáp ứng điều kiện cache. Với PRG chứa dữ liệu riêng tư, cần cache policy thích hợp, thường thận trọng hơn.

### Bài 25 — GET biên nhận có dữ liệu cá nhân

GET **/orders/123/receipt** trả thông tin giao hàng. Có nên mặc định **Cache-Control: public, max-age=86400** không?

**Đáp án:** **Không.** Cần authorization và chính sách cache phù hợp mức độ riêng tư, chẳng hạn **private/no-store** khi contract yêu cầu. GET safe không đồng nghĩa dữ liệu được public cache.

### Bài 26 — CSRF

Website dùng session cookie và POST **/checkout**. Chỉ cần trả 303 sau POST là đã chống CSRF chưa?

**Đáp án:** **Chưa.** CSRF có thể xảy ra ngay tại POST trước response 303. Cần CSRF protection và các kiểm soát xác thực/ủy quyền phù hợp.

### Bài 27 — Fetch theo redirect nhưng URL trang không đổi

Một SPA dùng **fetch("/checkout", {method:"POST"})**, server trả 303 và fetch nhận JSON của GET biên nhận. Vì sao thanh địa chỉ vẫn là **/checkout**?

**Đáp án:** **fetch là network request**, không tự điều hướng document. Frontend phải chủ động cập nhật UI hoặc điều hướng, hoặc dùng form navigation truyền thống.

### Bài 28 — Fetch manual và Location

Trong browser, dùng **redirect: "manual"** rồi gọi **response.headers.get("Location")** có chắc chắn đọc được Location không?

**Đáp án:** **Không.** Manual redirect trong browser có thể tạo **opaqueredirect**, không cung cấp Location cho JavaScript như một backend HTTP client đọc raw response.

### Bài 29 — Java HttpClient Redirect.NEVER

Java HttpClient cấu hình **Redirect.NEVER** nhận 303 Location. Nó có tự tạo GET không?

**Đáp án:** **Không.** Nó trả response 303 cho ứng dụng; code có thể đọc Location, kiểm tra chính sách rồi quyết định có gửi request khác hay không.

### Bài 30 — Thiết kế luồng hoàn chỉnh

Bạn cần một form đặt hàng; người dùng Refresh trang biên nhận không được tạo thêm order, nhưng cũng phải chống double-click và retry POST. Đề xuất kiến trúc tối thiểu.

**Đáp án:** Backend validate/authorize POST, dùng **idempotency hoặc cơ chế chống trùng phù hợp**, ghi nhận order và trả **303 Location** tới URI GET biên nhận sau khi trạng thái dữ liệu phù hợp. GET chỉ đọc, kiểm tra quyền, trả representation và cache policy thích hợp. Browser theo 303 bằng GET, nên Refresh GET không tạo đơn; các POST gửi trùng vẫn được backend phát hiện/xử lý theo contract.

## 18. Tổng kết

~~~text
               GET /checkout
                    |
                    v
             200 HTML form
                    |
             User submits
                    |
                    v
              POST /checkout
             (form/body data)
                    |
           Validate + authorize
                    |
      +-------------+---------------+
      |                             |
   Input lỗi                    Xử lý hợp lệ
      |                             |
 400/422 hoặc view         Lưu/ghi nhận kết quả
 phù hợp                         |
                                  v
                        303 See Other
                        Location: /orders/123/receipt
                                  |
                         Client có theo không?
                            /          \
                          Có           Không
                          |              |
                 GET/HEAD kết quả    Ứng dụng xử lý 303
                          |
                          v
                    200/4xx/5xx...
                    theo trạng thái
                          |
                    Refresh thường
                     lặp lại GET
~~~

**Năm điểm cần ghi nhớ:**

1. **303 See Other là chỉ dẫn truy xuất tài nguyên khác**, thông thường bằng GET sau POST; nó không phải lệnh gửi lại POST body.
2. **PRG tách request ghi khỏi trang GET kết quả**, giúp Refresh trong luồng browser navigation thông thường không lặp lại POST ban đầu.
3. **PRG không tự chống double-click, retry hoặc side effect ở GET**. Cần validation, transaction, idempotency, safe GET và authorization rõ ràng.
4. **Location phải đúng URL public và được resolve theo request target URI**, đồng thời phải xét cookie, session, cache, HTTPS, origin, CORS và forwarded headers.
5. **Browser form navigation khác fetch trong SPA.** Fetch có thể theo 303 ở tầng mạng nhưng không tự đổi thanh địa chỉ/trang đang hiển thị.

Lựa chọn status nên theo ngữ nghĩa mục tiêu: **201** khi API muốn thông báo resource đã tạo, **202** khi xử lý chưa hoàn tất, **303** khi client nên xem resource khác để nhận phản hồi gián tiếp, **307/308** khi cần giữ method và chuyển request tới URI khác. Khi gỡ lỗi, hãy nhìn **POST → 303 → GET** thành một chuỗi HTTP messages và kiểm tra từng hop.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa **303 See Other** (mục 15.4.4), trường **Location**, GET/HEAD/POST và các status liên quan.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, freshness, Vary và điều kiện tái sử dụng response.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, relative resolution và fragment.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, status line và HTTP message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers và cùng ngữ nghĩa HTTP giữa các phiên bản.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser fetch, redirect policies, method/body và CORS.
- [MDN — Redirections in HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): redirect codes và các trường hợp sử dụng.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): khác biệt giữa network fetch và browser navigation.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect configuration.
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): URI.resolve và các thành phần URI.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): trả status và Location trong Spring MVC.
- [Spring Framework — RedirectAttributes](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/mvc/support/RedirectAttributes.html): flash attributes trong redirect view flow.
- [curl manual](https://curl.se/docs/manpage.html): **-L**, **-v**, **--max-redirs**, **--data-urlencode**.






