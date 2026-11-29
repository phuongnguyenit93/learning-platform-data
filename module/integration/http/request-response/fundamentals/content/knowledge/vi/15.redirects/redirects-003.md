# Chuyển hướng tạm thời và lâu dài

Giả sử một cửa hàng trực tuyến đổi địa chỉ trang sản phẩm:

~~~text
URL cũ: https://shop.example.com/products/42
URL mới: https://shop.example.com/catalog/42
~~~

Nếu cửa hàng muốn client sử dụng địa chỉ mới **về lâu dài**, server có thể trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /catalog/42
Content-Length: 0
~~~

Ngược lại, nếu hệ thống chỉ **tạm thời** chuyển request sang một endpoint trong thời gian bảo trì, nó có thể trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /maintenance/products/42
Cache-Control: no-store
Content-Length: 0
~~~

Cả hai response đều có trường **Location**, đều có thể khiến client gửi một request tiếp theo, nhưng **không cùng lời hứa về địa chỉ tài nguyên**. Hơn nữa, nếu request đầu là POST, sự khác biệt giữa **301/302** và **307/308** còn ảnh hưởng đến **HTTP method và request body**.

Bài học **“Chuyển hướng tạm thời và lâu dài”** thuộc chương **Chuyển hướng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Chủ đề này nằm trong hành trình HTTP request-response qua URL, method, status code, header, body, kết nối và các phiên bản giao thức; đặc biệt quan trọng khi thiết kế API, vận hành redirect, cache, content negotiation và xử lý sự cố client-server.

**Kết quả học tập:**

- Phân biệt ý nghĩa **permanent** và **temporary redirect** ở lớp HTTP, tránh suy diễn chúng thành cam kết tuyệt đối về thời gian tồn tại.
- Chọn đúng giữa **301 Moved Permanently**, **308 Permanent Redirect**, **302 Found**, **307 Temporary Redirect** và nhận biết vai trò riêng của **303 See Other**.
- Hiểu tại sao **POST có thể đổi thành GET** với một số mã, trong khi **307/308 giữ method** nếu client theo redirect.
- Phân tích **Location**, URI tương đối/tuyệt đối, query/fragment, chuỗi redirect và vòng lặp.
- Dự đoán ảnh hưởng tới **HTTP cache, browser, crawler, bookmark, SEO, API client, CDN và reverse proxy**.
- Thử nghiệm lựa chọn redirect bằng **curl, Java HttpClient, Spring MVC và cấu hình proxy minh họa**.
- Đánh giá rủi ro **credentials, cross-origin, downgrade HTTPS, redirect loop, open redirect và SSRF**.

## 1. Redirect là gì trong một chu kỳ HTTP?

Một HTTP redirect diễn ra qua hai bước độc lập:

~~~text
Client                                  Server
  |                                      |
  | GET /old HTTP/1.1                    |
  |------------------------------------->|
  |                                      |
  | HTTP/1.1 301 Moved Permanently       |
  | Location: /new                       |
  |<-------------------------------------|
  |                                      |
  | Quyết định theo redirect?            |
  |                                      |
  | GET /new HTTP/1.1                    |
  |------------------------------------->|
  |                                      |
  | HTTP/1.1 200 OK + response body      |
  |<-------------------------------------|
~~~

Một redirect **không tự thực thi request tiếp theo ở phía server**. Server trả response 3xx; client cân nhắc status, Location, method, chính sách bảo mật và khả năng gửi tiếp rồi mới tạo request khác.

| Thành phần | Ví dụ | Công dụng |
|---|---|---|
| **Status** | **301**, **302**, **307**, **308** | Xác định loại chuyển hướng |
| **Location** | **/new** | URI reference chỉ đích chuyển hướng |
| **Cache-Control** | **max-age=3600**, **no-store** | Điều khiển lưu/tái sử dụng response trong giới hạn HTTP cache |
| **Method** của request cũ | **GET**, **POST**, **PUT** | Có thể được giữ hoặc thay tùy status |
| **Request body** | JSON/file upload | Cần xem có phải gửi lại và có replay được không |
| **Response body** của 3xx | HTML mô tả link mới | Có thể có, nhưng không phải thứ quyết định URL đích |

Một client có thể trả nguyên status **301/302/307/308** cho ứng dụng nếu chế độ auto-follow bị tắt. Vì vậy, khi “API trả 307”, đó chưa chắc là lỗi của server; có thể client được thiết kế tự điều khiển quá trình redirect.

## 2. “Tạm thời” và “lâu dài” thực sự có nghĩa gì?

Ở lớp HTTP, sự khác nhau nằm ở **cách server mô tả quan hệ giữa target URI cũ và URI mới**:

- **Chuyển hướng lâu dài (permanent):** server thông báo target resource đã được gán URI lâu dài hơn, và client có thể cân nhắc cập nhật liên kết cũ.
- **Chuyển hướng tạm thời (temporary):** server báo resource tạm thời ở URI khác; client nên tiếp tục dùng URI cũ cho các lần yêu cầu về sau, trừ khi có chỉ dẫn hoặc chính sách khác.

### 2.1. Permanent không có nghĩa “không thể đổi lại”

~~~text
/v1/guide --308--> /docs/guide
~~~

Địa chỉ **/docs/guide** có thể được tổ chức ưu tiên trong thời gian dài, nhưng quản trị viên vẫn có thể đổi routing trong tương lai. HTTP **308** không khóa máy chủ vĩnh viễn.

Tuy nhiên, một số client, browser, crawler và cache có thể **ghi nhớ** chuyển hướng lâu dài. Vì vậy việc quay đầu hoặc sửa nhầm permanent redirect thường khó hơn so với redirect tạm thời.

### 2.2. Temporary không có nghĩa “chỉ vài giây”

~~~text
/checkout --307--> /checkout-blue
~~~

Server có thể giữ redirect trong nhiều ngày của giai đoạn rollout. Ý nghĩa vẫn là client không nên coi địa chỉ **/checkout-blue** là URI lâu dài thay thế cho **/checkout**.

**Khoảng thời gian tồn tại thực tế** và **cách client/cache được phép ghi nhớ response** còn phụ thuộc các header cache và hành vi vận hành, không chỉ chữ *temporary* trong tên status.

### 2.3. Một ví dụ quyết định đúng

| Tình huống | Tính chất | Loại redirect nên cân nhắc |
|---|---|---|
| Đổi đường dẫn tài liệu chính thức từ **/help** sang **/docs** | Lâu dài | **301** hoặc **308** |
| Đổi hostname API từ **old-api.example.com** sang **api.example.com** với yêu cầu giữ method | Lâu dài, giữ method | **308** |
| Tạm chuyển GET tới một trang trạng thái khi bảo trì | Tạm thời | **302** hoặc **307** tùy method policy |
| Chuyển một PUT tạm thời sang upstream khác, cần giữ PUT | Tạm thời, giữ method | **307** |
| Sau POST thành công, client cần GET trang biên nhận | “Xem kết quả khác”, không phải bài toán permanent/temporary đơn thuần | **303 See Other** |
| Client gửi conditional GET, representation không thay đổi | Không phải redirect | **304 Not Modified** |

**Không có status duy nhất tốt nhất cho mọi trường hợp**. Cần xét cả mức độ lâu dài, phương thức HTTP, trạng thái thao tác, khả năng phát lại body và hệ thống client mục tiêu.

## 3. Bốn mã cốt lõi: 301, 308, 302, 307

| Mã | Tên | Độ bền URI | Bảo toàn method khi theo? |
|---|---|---|---|
| **301** | Moved Permanently | Lâu dài | Với POST, user agent có thể đổi sang GET vì tương thích lịch sử |
| **308** | Permanent Redirect | Lâu dài | Có |
| **302** | Found | Tạm thời | Với POST, user agent có thể đổi sang GET vì tương thích lịch sử |
| **307** | Temporary Redirect | Tạm thời | Có |

Trong các bản HTTP Semantics hiện hành:

- **301/302:** user agent được phép thay **POST bằng GET** cho request tiếp theo trong những trường hợp được xác định, nhằm tương thích với hành vi client lịch sử.
- **307/308:** được thiết kế để **không đổi request method** khi tự động chuyển hướng.
- Với các phương thức không phải POST, đừng suy diễn một quyền tùy ý đổi method; phải theo chính xác quy định status/client đang dùng.

### 3.1. 301 Moved Permanently

~~~http
GET /old-pricing HTTP/1.1
Host: shop.example.com
~~~

Response:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /pricing
Content-Length: 0
~~~

Khi client theo redirect, một GET mới tới **/pricing** thường phù hợp. Client có thể xem URI mới là liên kết lâu dài. **301 thường rất thích hợp cho canonical GET URL**, nhưng với POST cần hiểu rủi ro method conversion.

### 3.2. 308 Permanent Redirect

~~~http
PUT /api/v1/orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"status":"paid"}
~~~

Response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders/42
Content-Length: 0
~~~

Nếu client theo redirect, nó phải **giữ PUT** theo ngữ nghĩa 308, không tự đổi thành GET. **308** là lựa chọn đáng cân nhắc khi một API endpoint đổi URI lâu dài và **không được làm biến dạng method**.

**Cảnh báo:** 308 không bảo đảm thao tác đã an toàn để phát lại. Cần cân nhắc body stream, kết quả request trước khi redirect, idempotency và chính sách client.

### 3.3. 302 Found

~~~http
GET /today-special HTTP/1.1
Host: shop.example.com
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: /campaigns/weekend
Cache-Control: no-store
Content-Length: 0
~~~

Server có thể tạm điều hướng khách hàng đến trang chiến dịch mà vẫn giữ **/today-special** là liên kết mà client nên sử dụng cho tương lai. **302** không bắt buộc server phải trả lại URI cũ ngay sau vài phút; nó chỉ biểu thị trạng thái chuyển hướng tạm thời.

### 3.4. 307 Temporary Redirect

~~~http
POST /api/uploads HTTP/1.1
Host: uploads.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /api/uploads-node-b
Content-Length: 0
~~~

Client theo redirect phải dùng **POST** tới đích mới. Nếu body chỉ có thể đọc một lần hoặc không thể phát lại an toàn, client có thể dừng, từ chối hoặc báo lỗi theo chính sách. **307 không tự biến stream một lần thành stream có thể replay**.

### 3.5. Hai trục quyết định độc lập

~~~text
                          Giữ method
                     Không đảm bảo    Bảo đảm
                 +----------------+----------------+
    Lâu dài      |  301           |  308           |
                 +----------------+----------------+
    Tạm thời     |  302           |  307           |
                 +----------------+----------------+
~~~

Nếu cần một quy tắc ghi nhớ:

**Độ bền URL chọn hàng (permanent/temporary). Yêu cầu giữ method chọn cột (301/302 hay 308/307).**

Sơ đồ chỉ mô tả bốn mã cơ bản, không thay thế vai trò riêng của **303 See Other**, **300 Multiple Choices** và **304 Not Modified**.

## 4. 303 See Other và các mã 3xx không thuộc cặp trên

### 4.1. Khi cần xem kết quả của POST: 303

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
~~~

Server xử lý thành công và trả:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Content-Length: 0
~~~

Client có thể tạo request retrieval mới:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

**303** không đơn thuần nói “địa chỉ cũ đã được chuyển tạm thời”; nó chỉ một resource khác để **xem kết quả** của request. Mẫu **POST → 303 → GET** (*Post/Redirect/Get*) giúp tách thao tác ghi và thao tác hiển thị kết quả. Nó không tự đảm bảo tránh mọi lần tạo trùng nếu client có thể gửi POST gốc thêm lần nữa.

### 4.2. 304 Not Modified không phải redirect

~~~http
GET /docs/guide HTTP/1.1
Host: docs.example.com
If-None-Match: "guide-v5"
~~~

Response:

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v5"
Cache-Control: max-age=60
~~~

**304** cho phép cache dùng representation đã lưu khi đáp ứng điều kiện, **không chỉ một URL đích mới**. Đừng viết code “mọi 3xx đều đọc Location để gửi request mới”.

### 4.3. 201 Created + Location cũng không phải redirect

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123}
~~~

**201 Created** báo đã tạo tài nguyên; Location chỉ URI của tài nguyên chính vừa tạo. Client **không bắt buộc tự GET** Location vì đây không phải redirect 3xx.

### 4.4. Content-Location không giống Location

**Content-Location** cung cấp metadata về URI liên quan đến representation của response theo ngữ nghĩa HTTP. Nó không phải lệnh điều hướng. Không sử dụng Content-Location thay cho Location trong redirect engine.

### 4.5. 300 Multiple Choices

**300** có thể xuất hiện khi tài nguyên có nhiều lựa chọn representation/đích, và server có thể cung cấp Location cho một lựa chọn ưu tiên. Nó không phải là cặp đối ứng riêng với 301/302, và client không nên tự động gộp mọi 3xx vào chính sách giống nhau.

## 5. Method và body: vì sao lựa chọn status rất quan trọng với API?

Với GET, sự khác biệt giữa 301 và 308 hoặc giữa 302 và 307 thường ít được nhận thấy vì client tiếp tục GET nếu nó theo redirect. Với **POST, PUT, PATCH, DELETE**, một lựa chọn sai có thể khiến client gửi sai loại request.

### 5.1. Bảng dự đoán request kế tiếp

| Request gốc | Redirect response | Hành vi cần cân nhắc khi client theo |
|---|---|---|
| **GET /old** | **301 Location: /new** | GET /new |
| **GET /old** | **308 Location: /new** | GET /new |
| **POST /old** | **301 Location: /new** | Một số client được phép đổi thành GET |
| **POST /old** | **308 Location: /new** | Giữ POST |
| **POST /old** | **302 Location: /new** | Một số client được phép đổi thành GET |
| **POST /old** | **307 Location: /new** | Giữ POST |
| **POST /checkout** | **303 Location: /receipt** | Thường GET /receipt |
| **PUT /old** | **307 Location: /new** | Giữ PUT |
| **PUT /old** | **308 Location: /new** | Giữ PUT |

Đây là bảng **ngữ nghĩa cần thiết để lựa chọn status**, không phải lời hứa rằng mọi HTTP client đều tự follow mọi redirect. Khả năng replay body, chính sách xác thực, target scheme và giới hạn số hops có thể ngăn quá trình.

### 5.2. Giữ method không bảo đảm mọi byte đều phát lại được

Client gửi một tệp lớn bằng stream chỉ đọc một lần:

~~~text
POST /uploads
body = InputStream chỉ đọc một lượt
~~~

Server trả **307** tới một node khác. HTTP status yêu cầu không đổi method khi theo, nhưng client có thể:

- không có lại body vì stream đã tiêu thụ;
- không tự động replay vì nguy cơ dữ liệu/độ dài khác;
- cần một body publisher mới có thể tái tạo nội dung;
- từ chối tự động redirect vì chính sách an toàn của thư viện.

Do đó, nếu một API upload sẽ sử dụng 307/308, cần **thiết kế giao thức upload** và hợp đồng client phù hợp, không chỉ thay một số status trong response.

### 5.3. Các request có side effect và idempotency

Một POST tạo đơn hàng hoặc thu tiền **có thể không idempotent**. Nếu một request đã được backend xử lý một phần rồi client gửi lại vì sự cố kết nối/redirect, có nguy cơ tạo trùng.

Để xử lý:

1. Tránh phát lại yêu cầu gây side effect nếu chưa rõ kết quả của yêu cầu cũ.
2. Nếu API hỗ trợ **Idempotency-Key**, dùng key nhất quán và đảm bảo server thực thi đúng hợp đồng.
3. Với PUT thường được thiết kế idempotent, vẫn cần hiểu trạng thái hệ thống và response.
4. Tránh dùng redirect như một cơ chế điều phối nội bộ khi nó buộc client Internet phải gửi lại dữ liệu lớn không cần thiết.

**307/308 bảo toàn method, không tự đảm bảo tính idempotent, tính nguyên tử hoặc tính an toàn khi retry.**

### 5.4. 301/302 có phải luôn đổi POST thành GET không?

**Không.** Ngữ nghĩa cho phép user agent chuyển POST thành GET trong những trường hợp tương thích lịch sử, nhưng việc có đổi hay không còn phụ thuộc client. Nếu bạn cần **bảo đảm giữ method**, hãy chọn **307/308** thay vì dựa vào một cấu hình ngầm của client.

### 5.5. Tại sao không dùng 303 để giữ POST?

**303** được thiết kế để client xem một resource khác, thường thông qua GET sau thao tác. Nếu mục đích là gửi tiếp cùng request ghi dữ liệu tới URI khác, **303 không phải lựa chọn phù hợp**.

## 6. Location: URL đích phải được giải đúng trước khi theo redirect

Status chỉ nói **loại chuyển hướng**; field **Location** nói **địa chỉ nào**. Giá trị Location có thể là một **URI reference**, không nhất thiết là URL tuyệt đối.

Giả sử request:

~~~text
https://api.example.com/v1/items/42?view=detail
~~~

| Location | URI sau resolution |
|---|---|
| **/v2/items/42** | https://api.example.com/v2/items/42 |
| **43** | https://api.example.com/v1/items/43 |
| **../43** | https://api.example.com/v1/43 |
| **?view=summary** | https://api.example.com/v1/items/42?view=summary |
| **//cdn.example.net/items/42** | https://cdn.example.net/items/42 |
| **https://other.example.net/a** | https://other.example.net/a |
| **#details** | https://api.example.com/v1/items/42?view=detail#details |

Client resolve theo **target URI của request tạo ra response**. Không resolve theo hostname upstream mà reverse proxy dùng hoặc theo URL của request đầu tiên nếu đã có nhiều redirect hops.

### 6.1. Dấu slash cuối ảnh hưởng Location tương đối

~~~text
Base:     https://example.com/docs
Location: next
Resolved: https://example.com/next

Base:     https://example.com/docs/
Location: next
Resolved: https://example.com/docs/next
~~~

Tự thêm/xóa slash cuối ở base có thể chuyển request đến endpoint khác.

### 6.2. Query-only reference thay query cũ

~~~text
Base:     https://example.com/books?tag=java&page=1
Location: ?page=2
Resolved: https://example.com/books?page=2
~~~

**tag=java** không tự được giữ trong URI đích. Nếu muốn giữ bộ lọc, server phải tạo Location chứa đủ tham số mong muốn.

### 6.3. Fragment inheritance trong redirect 3xx

Người dùng mở **https://docs.example.com/old#install**; request HTTP không mang **#install**:

~~~http
GET /old HTTP/1.1
Host: docs.example.com
~~~

Server trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
~~~

Vì Location **không chỉ định fragment**, user agent xử lý redirect như thể fragment gốc được kế thừa: **https://docs.example.com/new#install**.

Nếu Location là **/new#overview**, fragment mới thay **#install**. Nếu Location là **/new#**, fragment rỗng tường minh **không** kế thừa fragment cũ.

Quy tắc kế thừa fragment áp dụng cho redirect 3xx theo HTTP Semantics, không phải server đã nhìn thấy fragment. Một fragment còn có thể được kế thừa khi chuyển **khác origin**, điều cần lưu ý nếu fragment mang dữ liệu nhạy cảm.

### 6.4. Relative Location có thể đổi hostname

~~~http
HTTP/1.1 302 Found
Location: //auth.example.net/login
~~~

Hai dấu slash đầu là **network-path reference**: với base HTTPS, URI đích là **https://auth.example.net/login**, không phải path **//auth.example.net/login** trên host cũ.

**Đừng dùng phép kiểm tra “Location không có https:// thì luôn cùng origin”.** Phải parse và resolve rồi kiểm tra scheme, host, port thực.

### 6.5. Percent-encoding trong path/query

~~~text
Location: /files/a%2Fb
Location: /files/a/b
~~~

Các chuỗi có thể được router diễn giải khác nhau vì **%2F** là percent-encoded slash, còn slash thô là ký tự ngăn path segments. Không decode Location toàn bộ trước khi phân loại cấu trúc URI hoặc kiểm tra quyền truy cập.

## 7. “Lâu dài” không đồng nghĩa “cache mãi”: hiểu HTTP caching

Một thay đổi quan trọng giữa permanent và temporary redirects là **khả năng cache response**.

### 7.1. 301 và 308 có thể cache theo quy tắc HTTP

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /docs/new
Cache-Control: public, max-age=86400
Content-Length: 0
~~~

Cache được phép sử dụng response theo **các điều kiện HTTP caching** trong thời gian freshness nếu đáp ứng. Trong ví dụ, **max-age=86400** là 86.400 giây, tức 24 giờ. Sau khoảng này, cache có thể phải xác thực lại hoặc xin response mới theo các quy tắc áp dụng; **permanent không tự đồng nghĩa vô hạn thời gian cache**.

Các status **301** và **308** thuộc những mã mà cache có thể áp dụng heuristic freshness theo quy tắc RFC 9111 trong những điều kiện thích hợp. Vì vậy, ngay cả khi server không đặt Cache-Control tường minh, không nên giả định client sẽ hỏi lại ngay ở mỗi lần truy cập.

### 7.2. 302 và 307 có thể cache nếu metadata cho phép

~~~http
HTTP/1.1 302 Found
Location: /campaign
Cache-Control: public, max-age=60
Content-Length: 0
~~~

Đây là redirect **tạm thời**, nhưng response có thông tin freshness rõ ràng. Nó có thể được cache khi đáp ứng các điều kiện khác.

Ngược lại:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /temporary-node
Cache-Control: no-store
Content-Length: 0
~~~

**no-store** yêu cầu cache không lưu response theo quy tắc HTTP. Đối với một tuyến chuyển hướng phụ thuộc trạng thái vận hành nhanh hoặc dữ liệu nhạy cảm, chính sách này có thể phù hợp hơn lưu lâu.

**Không suy rằng 302/307 lúc nào cũng no-cache, hoặc 301/308 lúc nào cũng có max-age vô hạn.**

### 7.3. Response 3xx và response cuối có cache key riêng

~~~text
GET /old
   |
   | Response: 301 Location: /new
   | Cache entry A nếu được phép
   v
GET /new
   |
   | Response: 200 + JSON/HTML
   | Cache entry B nếu được phép
   v
Nội dung
~~~

**Cache redirect** không phải cache response 200 cuối. Một cache có thể nhớ 301 nhưng vẫn phải truy cập URI mới để lấy representation.

### 7.4. Cache key không được bỏ query tùy tiện

~~~text
/docs?lang=vi
/docs?lang=en
~~~

Server có thể redirect mỗi URL tới một thư mục ngôn ngữ khác. Nếu CDN chỉ dùng path **/docs** làm cache key, response 3xx của tiếng Việt có thể bị phục vụ cho tiếng Anh. HTTP cache và mọi cấu hình cache key cần phân biệt các target URI và biến thể theo contract.

### 7.5. Vary khi redirect phụ thuộc request headers

~~~http
GET /docs HTTP/1.1
Host: docs.example.com
Accept-Language: vi
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: /vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=60
~~~

Nếu Location được chọn dựa trên **Accept-Language**, cần xem xét **Vary** và cache policy phù hợp. Ngữ nghĩa cache không mất đi chỉ vì response là 3xx.

### 7.6. Permanent redirect sai có thể gây sự cố lâu

Ví dụ server vô tình phát hành:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://wrong.example.net/
~~~

Ngay cả khi sửa server, một số client/cache có thể dùng response cũ. Kế hoạch phục hồi phải tính đến browser/CDN/proxy cache, freshness, invalidation và việc client có tự ghi nhớ liên kết mới hay không.

**Lời khuyên triển khai:** Trước khi phát hành permanent redirect cho URL có lượng truy cập lớn, kiểm tra kỹ target, method semantics, TLS, phản hồi cuối, cache và khả năng rollback.

## 8. Chuyển đổi URL lâu dài: kế hoạch migration

Giả sử một API đổi tên miền:

~~~text
Trước: https://old-api.example.com/v1/orders/42
Sau:   https://api.example.com/v2/orders/42
~~~

Một kế hoạch migration không chỉ là thêm một response 301.

### 8.1. Phân loại endpoint trước khi chọn mã

| Endpoint cũ | Method phổ biến | Mục đích | Lựa chọn cần cân nhắc |
|---|---|---|---|
| **GET /docs/old** | GET/HEAD | Đọc tài liệu | 301 hoặc 308 lâu dài |
| **GET /products/42** | GET/HEAD | Đọc sản phẩm | 301 hoặc 308 |
| **POST /orders** | POST | Tạo đơn | 308 nếu phải giữ POST khi chuyển URI |
| **PUT /orders/42** | PUT | Cập nhật tài nguyên | 308 nếu chuyển endpoint lâu dài mà giữ PUT |
| **POST /checkout** | POST | Tạo thao tác rồi xem biên nhận | 303 nếu đích là representation kết quả |
| **GET /promotion** | GET | Chuyển chiến dịch trong một giai đoạn | 302/307 nếu chưa muốn thay URI lâu dài |

Nếu URI mới có contract khác (khác request body schema, auth hoặc method), **redirect không tự chuyển đổi API contract**. Khi đó cần versioning, adapter hoặc hướng dẫn migration rõ ràng thay vì để client gửi nguyên request sang endpoint không tương thích.

### 8.2. Giữ query parameters đúng ngữ nghĩa

Server nhận:

~~~text
https://old-api.example.com/v1/orders?status=paid&page=2
~~~

Response migration nên cân nhắc đích:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.com/v2/orders?status=paid&page=2
~~~

Không tự bỏ **status=paid** và **page=2** nếu URI mới vẫn hỗ trợ các bộ lọc đó. Ngược lại, cũng không giữ mọi tham số cũ vô điều kiện nếu chúng chứa secrets hoặc không tương thích với API mới.

### 8.3. Duy trì URI cũ và kiểm thử client

Trước khi công bố:

1. Xác định **new canonical URI** và thời gian hỗ trợ URL cũ.
2. Kiểm tra mọi method được sử dụng: GET, HEAD, POST, PUT, DELETE, PATCH.
3. Kiểm tra scheme, hostname, certificate, port và khả năng DNS resolve của URL mới.
4. Xác định có thay path/query, quyền truy cập, token audience hoặc cookie scope không.
5. Xem các client hiện tại có tự theo 308/307 hay chỉ hiểu 301/302; không giả định thư viện nào cũng tự theo.
6. Kiểm tra request body có thể replay và backend có bảo vệ thao tác không idempotent không.
7. Thiết lập cache policy, quan sát log và giới hạn redirect chain.
8. Thông báo công khai cho API consumers nếu contract thay đổi.

### 8.4. Không tạo chuỗi permanent redirects dài

~~~text
/v1/orders -> /legacy/orders -> /v2/orders -> /orders
~~~

Client phải gửi nhiều request hơn để đến đích cuối; mỗi hop có thêm latency, lỗi kết nối, auth và cache. Khi có thể, hãy redirect các URL cũ **trực tiếp đến URI canonical hiện tại**.

Việc rút ngắn chain chỉ nên làm khi không làm đổi ngữ nghĩa method, body, query hoặc quyền truy cập. Một chuỗi có status khác nhau không thể thay vô điều kiện bằng một 301 chỉ để “nhanh hơn”.

### 8.5. Rollback phải được thiết kế trước

Nếu rollout bị lỗi:

- Có thể tắt redirect tại server, nhưng cache/client vẫn có thể nhớ 301/308.
- Có thể cần giữ URI mới hoạt động cho các client đã chuyển qua.
- Có thể cần điều chỉnh chính sách cache/CDN, xử lý liên kết cũ/new trong quá trình phục hồi.
- Không thể bảo đảm “đổi lại config là mọi client tự trở về URL cũ”.

**Permanent redirect là một thay đổi tương thích client đáng kể**, không chỉ là một quy tắc rewrite ở proxy.

## 9. Redirect tạm thời: bảo trì, thử nghiệm và rollout

Temporary redirect thường phù hợp khi **URI công khai cũ vẫn là địa chỉ mà client nên tiếp tục sử dụng**.

### 9.1. Bảo trì một endpoint đọc

~~~text
GET /catalog/42
  |
  | 302 Location: /maintenance/catalog/42
  v
GET /maintenance/catalog/42
~~~

Nếu server muốn hiển thị trang tạm thời trong thời gian bảo trì, **302** có thể diễn đạt đúng ý định. Tuy nhiên, nếu đích bảo trì chỉ là trang thông báo chứ không chứa dữ liệu tài nguyên cần truy cập, **503 Service Unavailable** kèm **Retry-After** đôi khi diễn đạt tình trạng dịch vụ chính xác hơn redirect.

**Không phải cứ bảo trì là phải trả 302.** Hãy quyết định dựa trên việc client cần **xem một tài nguyên khác** hay cần biết **dịch vụ tạm thời không sẵn sàng**.

### 9.2. Chuyển tạm POST/PUT sang một vùng xử lý khác

Giả sử gateway muốn client gửi một request có body đến URI khác trong giai đoạn chuyển server:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://uploads.example.com/region-b/files
Cache-Control: no-store
Content-Length: 0
~~~

**307** phù hợp hơn 302 khi cần giữ nguyên POST/PUT. Nhưng Location chuyển origin, vì vậy client phải xét:

- Endpoint đích có được ủy quyền tiếp nhận body/credentials không?
- HTTP client có chính sách theo redirect cross-origin không?
- Body có thể replay không?
- URL đích có đúng TLS hostname/certificate không?
- Tác vụ ghi dữ liệu có cơ chế chống duplicate không?

Nếu các câu trả lời chưa rõ, **đừng chỉ dùng 307 để dịch chuyển upload lớn qua Internet**.

### 9.3. A/B testing và phân phối traffic

Một website có thể phân phối một phần người dùng từ **/home** sang **/home-b** trong thời gian thử nghiệm:

~~~http
HTTP/1.1 302 Found
Location: /home-b
Cache-Control: private, no-store
~~~

**302** biểu thị URL ban đầu vẫn là URI cần truy cập về sau; cấu hình có thể trả **/home-a** hoặc **/home-b** ở những lần khác.

Khi redirect phụ thuộc user/cookie/experiment assignment, phải chú ý:

- Quy tắc sticky assignment để người dùng không nhảy liên tục giữa nhóm.
- Cache/proxy không làm lộ response cá nhân cho người khác.
- HTTP headers như Cookie/Authorization và Cache-Control được xử lý đúng.
- Tránh tạo redirect chain hoặc loop giữa hai phiên bản.
- Không giả định crawler/browser sẽ xem URL thử nghiệm là địa chỉ canonical.

### 9.4. Không dùng temporary redirect để thay một migration lâu dài mãi mãi mà không chủ đích

Một hệ thống có thể giữ 302 trong nhiều tháng vì chưa chắc chắn URL mới có phải URI canonical hay không. Điều này hợp lệ về mặt ý nghĩa nếu địa chỉ cũ vẫn được công nhận là chính. Tuy nhiên, nếu quyết định thay URI đã ổn định, việc dùng permanent redirect cùng kế hoạch cache/client migration có thể phù hợp hơn.

**Tính tạm thời là tính chất của quan hệ URI ở hiện tại**, không phải bộ đếm thời gian trong status.

## 10. Browser, crawler và SEO: hiểu đúng phạm vi khẳng định

Redirect là một tín hiệu HTTP, còn trình duyệt, crawler và hệ thống tìm kiếm có **chính sách xử lý riêng**. Không nên biến kiến thức status code thành những lời hứa tuyệt đối về thứ hạng hoặc index.

### 10.1. Khi người dùng truy cập bằng browser

Một browser thường theo những redirect HTTP(S) hợp lệ trong điều hướng trang, nhưng có thể dừng vì:

- Quá nhiều redirects.
- Scheme/URL đích không được hỗ trợ.
- Vấn đề TLS, DNS hoặc kết nối tới đích mới.
- Policy về mixed content, HSTS, cookies và tài nguyên cross-origin.
- Xác thực người dùng, quyền truy cập hoặc cách xử lý method/body.

Browser có thể **ghi nhớ** permanent redirect, cập nhật lịch sử hoặc sử dụng cache tùy phiên bản/chính sách. Không có bảo đảm mọi browser sẽ hiển thị một hành vi giống nhau cho tất cả 301/308.

### 10.2. Khi crawler theo liên kết

Nhiều hệ thống tìm kiếm xem permanent redirects là **tín hiệu** rằng URI đích nên được ưu tiên lâu dài; temporary redirects thường biểu thị URI nguồn vẫn được duy trì.

Tuy nhiên:

- Không bảo đảm crawler phải index URL đích ngay lập tức.
- Không bảo đảm 301/308 cho cùng kết quả SEO trong mọi công cụ tìm kiếm hay mọi thời kỳ.
- Không bảo đảm 302/307 không thể dẫn tới lựa chọn URL đích trong một số tình huống thực tế.
- Redirect chain, nội dung đích, lỗi 404/5xx, robots policy và khả năng crawl đều ảnh hưởng kết quả.

Do đó, bài toán SEO cần kiểm tra hướng dẫn **chính thức và mới nhất của từng công cụ tìm kiếm** khi triển khai, thay vì xem status HTTP là thuật toán xếp hạng.

### 10.3. Khi dùng URL canonical trong HTML

~~~html
<link rel="canonical" href="https://docs.example.com/new-guide">
~~~

Một link **rel=canonical** là metadata nêu URL ưu tiên trong những hệ thống dùng metadata đó. Nó **không phải HTTP redirect** và không buộc browser tự tạo request mới. Trái lại, 301/308 là **response HTTP** có Location; browser có thể chuyển hướng thật.

### 10.4. Khi thay đường dẫn tài liệu

Ví dụ:

~~~text
https://docs.example.com/guides/old
  -> 301 Location: /guides/current
~~~

Ngoài status, nên:

1. Đảm bảo URI đích trả nội dung tương đương hoặc thực sự thay thế về ngữ nghĩa.
2. Tránh redirect đến trang chủ chung không liên quan.
3. Kiểm tra link nội bộ, sitemap và tài liệu API được cập nhật theo URI mới.
4. Giữ route cũ khả dụng đủ lâu theo kế hoạch chuyển đổi và cache.
5. Theo dõi 404, 5xx, redirect chain và phản hồi của client.

## 11. Redirect giữa các origin: kết nối, TLS và HTTP versions

Client đang gọi:

~~~text
https://api.example.com/v1/orders/42
~~~

Server trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://orders.example.net/v2/orders/42
~~~

Nếu client theo redirect, nó có thể cần:

1. Parse URI đích để lấy scheme, host, port, path/query.
2. Phân giải hostname **orders.example.net** qua DNS.
3. Thiết lập hoặc tái sử dụng kết nối được phép với host/port phù hợp.
4. Xác thực TLS/certificate của origin đích.
5. Xây request mới với **method** theo status redirect.
6. Chọn cookies/credentials/headers theo origin và chính sách client.
7. Nhận response mới, có thể lại là 3xx hoặc một status khác.

### 11.1. Same-origin và cross-origin

Origin của URL HTTP(S) dựa trên **(scheme, hostname, effective port)**.

| URI cũ | URI mới | Cùng origin? |
|---|---|---|
| https://api.example.com/a | https://api.example.com/b | Có |
| https://api.example.com/a | https://api.example.com:443/b | Có (effective port 443) |
| https://api.example.com/a | https://api.example.com:8443/b | Không |
| https://api.example.com/a | http://api.example.com/b | Không |
| https://api.example.com/a | https://orders.example.com/b | Không |

Redirect sang path khác không nhất thiết làm đổi origin; redirect sang cổng 8443, scheme HTTP hoặc hostname khác thì có thể làm đổi origin.

### 11.2. HTTPS sang HTTP là vấn đề bảo mật, không chỉ URI

~~~http
HTTP/1.1 302 Found
Location: http://api.example.com/new
~~~

Đây là chuyển từ scheme HTTPS sang HTTP; nếu client theo thì hop mới có thể không có TLS. Browser hoặc HTTP client có thể hạn chế hoặc từ chối downgrade theo chính sách.

Đặc biệt, một **permanent redirect HTTP → HTTPS** không đồng nghĩa mọi request về sau đều được tự nâng cấp ở tất cả client. Với bảo mật web, có thể dùng **HSTS** và thiết lập URL HTTPS ngay từ đầu; đây là những cơ chế khác với status 301/308.

### 11.3. HTTP/1.1, HTTP/2 và HTTP/3 dùng cùng ý nghĩa status

Trong HTTP/1.1, request có request line:

~~~http
GET /old HTTP/1.1
Host: api.example.com
~~~

Trong HTTP/2, thông tin target thường được thể hiện qua pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /old
~~~

HTTP/3 sử dụng ngữ nghĩa request tương ứng qua QUIC. **Mã 301/302/307/308 vẫn giữ ngữ nghĩa redirect HTTP**, bất kể bên trong network stack chuyển giữa HTTP/1.1, HTTP/2 và HTTP/3 ở các hop khác nhau.

**Không được giả định một response 308 bắt buộc client phải giữ nguyên connection hoặc HTTP version**. Đích mới có thể là origin khác và dùng giao thức truyền khác.

## 12. Reverse proxy, load balancer và địa chỉ URL công khai

Một client truy cập:

~~~text
https://api.example.com/v1/orders/42
~~~

Gateway chuyển request tới:

~~~text
http://orders-service:8080/orders/42
~~~

Backend trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: http://orders-service:8080/orders/43
~~~

**Đây thường là Location sai đối với client Internet.** Client không nhất thiết phân giải được tên service nội bộ hoặc truy cập cổng 8080.

### 12.1. Public URI khác upstream URI

Trong ví dụ, một Location đúng public contract có thể là:

~~~http
Location: https://api.example.com/v1/orders/43
~~~

Hoặc tham chiếu từ gốc public origin:

~~~http
Location: /v1/orders/43
~~~

Nếu backend trả **Location: /orders/43**, client resolve thành **https://api.example.com/orders/43**, có thể thiếu public prefix **/v1/**. **Relative Location không tự hiểu đường rewrite của gateway**.

### 12.2. Forwarded headers cần ranh giới tin cậy

Proxy có thể cung cấp:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

Nhưng backend chỉ nên tin metadata này khi nó được **proxy đáng tin cậy thiết lập** và các header do client giả mạo đã bị loại bỏ hoặc ghi đè tại biên. Nếu không, app có thể tạo Location đến host do người ngoài kiểm soát.

### 12.3. Permanent HTTPS redirect loop

Một backend có rule:

~~~text
Nếu request scheme là http -> 308 Location: https://api.example.com/path
~~~

Nhưng gateway nhận HTTPS từ browser, terminate TLS, rồi chuyển HTTP nội bộ. Backend luôn thấy HTTP nên liên tục phát 308:

~~~text
Browser HTTPS -> Gateway -> Backend HTTP
                              |
                              v
                          308 to HTTPS
                              |
Browser HTTPS -> Gateway -> Backend HTTP
                              |
                              v
                             ...
~~~

Vòng lặp này **không phải vì HTTP 308 sai**, mà vì hệ thống xác định nhầm scheme public. Phải thống nhất tầng chịu trách nhiệm redirect, sử dụng thông tin scheme đáng tin cậy và kiểm tra deployment end-to-end.

### 12.4. Thay đổi path ở proxy và controller

Nếu public path **/v1/orders/42** bị rewrite thành upstream path **/orders/42**, backend không nên tự tạo Location từ request URI nội bộ mà không xét prefix public. Điều này đúng với cả **temporary** lẫn **permanent** redirects; chỉ khác ý nghĩa về độ bền và method.

### 12.5. Permanent redirect tại proxy hay trong ứng dụng?

- **Proxy** có thể xử lý các quy tắc canonical hostname, scheme hoặc path ổn định trên nhiều service.
- **Ứng dụng** thường hiểu logic nghiệp vụ: tài nguyên nào đã chuyển, URI mới của đơn hàng/sản phẩm, có nên 303 sau POST không.
- **Client** quyết định có theo redirect và gửi request mới thế nào.

Một thay đổi nhỏ ở proxy có thể ảnh hưởng tất cả endpoints, kể cả POST và PUT. Do đó, cần kiểm thử **phương thức HTTP**, không chỉ thử trình duyệt mở GET rồi kết luận rule 301/308 đã đúng.

## 13. An toàn bảo mật khi một redirect đổi URL đích

Một redirect hợp lệ về cú pháp vẫn có thể nguy hiểm nếu client hoặc server theo một URI ngoài phạm vi được phép.

### 13.1. Open redirect

Một endpoint:

~~~text
https://shop.example.com/login?next=<destination>
~~~

có thể chuyển người dùng sang URL nằm trong tham số **next** sau đăng nhập. Nếu ứng dụng lấy nguyên giá trị **next** làm Location mà không kiểm tra, có thể bị lạm dụng để redirect đến host lạ.

Ví dụ bẫy:

~~~text
next=//untrusted.example.net/landing
~~~

Sau URI resolution trong ngữ cảnh HTTPS, đây là **https://untrusted.example.net/landing**, **không phải** một path bên trong shop.example.com.

**Cách phòng tránh:** Xác định chính sách về URI đích, parse/resolve URI, kiểm tra scheme/hostname/effective port và path; chỉ cho phép path nội bộ hoặc allowlist hostname cần thiết. Không kiểm tra đơn thuần bằng **contains("shop.example.com")**.

### 13.2. Userinfo dễ làm nhầm host

~~~text
https://trusted.example@other.example/path
~~~

Trong URI này, host thực là **other.example**, còn **trusted.example** ở trước **@** là userinfo. Code chỉ kiểm tra chuỗi bắt đầu **https://trusted.example** có thể cho phép nhầm.

### 13.3. SSRF qua redirect tự động

Backend muốn lấy tài nguyên từ URL bên ngoài:

~~~text
GET https://public.example.net/feed
  |
  | 302 Location: http://internal-service.local/admin
  v
GET http://internal-service.local/admin
~~~

Nếu backend chỉ kiểm tra URL đầu tiên, rồi dùng HTTP client tự follow mọi Location, nó có thể truy cập tài nguyên trong mạng riêng trái chính sách (**Server-Side Request Forgery**).

Biện pháp:

- Giới hạn scheme/port/host theo nhu cầu.
- Kiểm tra **mỗi hop sau redirect**, không chỉ URL đầu.
- Khi cần, kiểm tra địa chỉ IP đích thực sự được kết nối và khả năng DNS thay đổi.
- Ngăn truy cập địa chỉ private, loopback, link-local hoặc metadata endpoints nếu không thuộc allowlist.
- Giới hạn số redirect và tổng thời gian.
- Không cho phép URL từ nguồn không tin cậy tác động tới request nội bộ có credentials.

Không chỉ riêng 301/308 mới gây SSRF; **302/307/303** cũng có thể chuyển đích nếu client theo.

### 13.4. Authorization và Cookie qua cross-origin redirect

Client gọi:

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/private
~~~

Không sao chép nguyên **Authorization**, API keys, Cookie hoặc headers bí mật từ request đầu sang một hostname khác chỉ vì nhận được Location. Browser và các HTTP client có chính sách credentials và cookie scope riêng, cần được hiểu trước khi dùng.

Một số HTTP client sẽ loại bỏ certain credentials khi cross-origin; nhưng không nên dựa vào giả định mơ hồ nếu ứng dụng tự tạo request hoặc tự copy headers.

### 13.5. HSTS và downgrade

**HTTP Strict Transport Security (HSTS)** có thể giúp browser tránh tạo kết nối HTTP tới những host được áp chính sách. Tuy nhiên, HSTS không thay thế việc thiết kế redirect và hostname đúng.

Một Location từ HTTPS sang HTTP có thể bị client chặn/nâng cấp theo chính sách; không được kết luận **“đây chỉ là redirect tạm thời nên an toàn”**.

### 13.6. Tham số URL chứa dữ liệu nhạy cảm

~~~text
Location: /callback?token=secret
~~~

Token trong URL có thể bị ghi vào history, log, telemetry hoặc các hệ thống liên quan. **Percent-encoding không biến token thành bí mật**. Nên dùng cơ chế phù hợp để chuyển dữ liệu xác thực và có chính sách logging bảo vệ.

### 13.7. Kế thừa fragment khi đổi origin

Nếu browser mở **https://a.example/old#state** và nhận **301 Location: https://b.example/new**, fragment **#state** có thể được user agent kế thừa sang URL mới.

Fragment không được tự gửi trong HTTP request target, nhưng script ở trang đích có thể đọc nó. Đừng để bí mật trong fragment rồi tự tin rằng redirect qua host khác không thể làm lộ.

## 14. Spring MVC: phát hành đúng redirect status

Spring có thể tạo response rõ ràng qua **ResponseEntity**. Chọn mã bằng ý nghĩa nghiệp vụ, không bằng thói quen trả mọi redirect thành **302**.

### 14.1. Permanent GET redirect bằng 301

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DocumentationController {
    @GetMapping("/old-guide")
    public ResponseEntity<Void> oldGuide() {
        return ResponseEntity
            .status(HttpStatus.MOVED_PERMANENTLY)
            .location(URI.create("/guides/current"))
            .build();
    }
}
~~~

Response minh họa:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/current
~~~

Ở đây route cũ chủ yếu phục vụ GET tài liệu, nên 301 có thể thích hợp.

### 14.2. Permanent redirect giữ method bằng 308

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class VersionedOrderController {
    @PutMapping("/api/v1/orders/{id}")
    public ResponseEntity<Void> migrateUpdate(
        @org.springframework.web.bind.annotation.PathVariable("id")
        long id
    ) {
        URI target = URI.create("/api/v2/orders/" + id);
        return ResponseEntity
            .status(HttpStatus.PERMANENT_REDIRECT)
            .location(target)
            .build();
    }
}
~~~

Đoạn code minh họa lựa chọn status **308** cho PUT khi chuyển URI lâu dài, không bao gồm xử lý authorization, kiểm tra tồn tại của đơn hàng hoặc business rules. Với sản phẩm thực tế, phải đảm bảo endpoint mới hiểu cùng request contract.

### 14.3. Temporary GET redirect bằng 302

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CampaignController {
    @GetMapping("/today-special")
    public ResponseEntity<Void> campaign() {
        return ResponseEntity
            .status(HttpStatus.FOUND)
            .location(URI.create("/campaigns/current"))
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

**302** nói rằng URI nguồn vẫn là địa chỉ khách hàng nên giữ cho các lần dùng sau. **CacheControl.noStore()** minh họa một chính sách không muốn cache response redirect; không phải mọi 302 đều phải no-store.

### 14.4. Temporary redirect giữ method bằng 307

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class UploadRedirectController {
    @PostMapping("/uploads")
    public ResponseEntity<Void> redirectUpload() {
        return ResponseEntity
            .status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create("/uploads-node-b"))
            .build();
    }
}
~~~

**307** bảo toàn method khi client theo. Đây không phải bằng chứng rằng stream upload sẽ tự động phát lại hoặc upload endpoint mới không yêu cầu xác thực riêng.

### 14.5. POST/Redirect/GET bằng 303

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutController {
    @PostMapping("/checkout")
    public ResponseEntity<Void> checkout() {
        // Giả sử nghiệp vụ đã tạo đơn hàng thành công.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/orders/123/receipt"))
            .build();
    }
}
~~~

Response **303** cho phép client xem kết quả, thường thông qua GET. Đoạn code chỉ minh họa cách trả response, không phải logic giao dịch đầy đủ.

### 14.6. Redirect controller không nên hard-code upstream URL

Sai khi app chỉ được truy cập qua public gateway:

~~~java
URI.create("http://orders-service:8080/orders/43");
~~~

Phù hợp hơn theo hợp đồng public:

~~~java
URI.create("/v1/orders/43");
~~~

Nếu phải tạo absolute URI cho callback/link email, sử dụng public base URL được cấu hình và xác thực hostname, không tin Host/X-Forwarded-Host từ client ngoài.

### 14.7. ResponseEntity.created không phải redirect

~~~java
ResponseEntity.created(URI.create("/orders/123")).build();
~~~

Phương thức này tạo **201 Created**, không phải 303 hay 308. **Location giống nhau không có nghĩa status có cùng ngữ nghĩa**.

## 15. Java HttpClient: thử nghiệm chính sách follow redirect

**java.net.http.HttpClient** cho phép kiểm soát redirect và theo dõi status/URI của response.

### 15.1. Không tự theo redirect: quan sát response đầu tiên

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectFirstRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old-guide")
            )
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("URL: " + response.uri());
        response.headers()
            .firstValue("Location")
            .ifPresent(value -> {
                URI resolved = response.uri().resolve(value);
                System.out.println("Location: " + value);
                System.out.println("Resolved: " + resolved);
            });
    }
}
~~~

**Redirect.NEVER** làm client trả response 3xx cho ứng dụng, thay vì tự gửi request mới. **URI.resolve()** chỉ tính URI đích theo cú pháp, **không** kiểm tra URI đích có an toàn hoặc có được phép theo không.

Ví dụ trên **có gọi mạng nếu chạy**, nhưng địa chỉ docs.example.com chỉ minh họa; không khẳng định endpoint tồn tại hay trả một mã nhất định.

### 15.2. Bật tự động theo redirect

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class FollowRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old-guide")
            )
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Response status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());

        response.previousResponse().ifPresent(previous -> {
            System.out.println(
                "Previous response status: " + previous.statusCode()
            );
            System.out.println(
                "Previous response URI: " + previous.uri()
            );
        });
    }
}
~~~

Các chính sách:

| HttpClient.Redirect | Ý nghĩa |
|---|---|
| **NEVER** | Không theo redirect tự động |
| **NORMAL** | Theo redirect theo chính sách Java HttpClient, không theo redirect từ HTTPS xuống HTTP |
| **ALWAYS** | Chính sách rộng hơn; vẫn chịu quy định của client/giao thức và các giới hạn |

**response.uri()** có thể là URI cuối nếu client theo redirect; **previousResponse()** giúp lần theo các response trước. Đối với request POST hoặc streaming body, cần kiểm tra hành vi phiên bản Java đang chạy; không suy rằng nó replay được mọi nội dung.

### 15.3. URI.resolve không biết temporary hay permanent

~~~java
import java.net.URI;

public class LocationResolution {
    public static void main(String[] args) {
        URI base = URI.create(
            "https://api.example.com/v1/orders/42?view=full"
        );

        System.out.println(base.resolve("/v2/orders/42"));
        // https://api.example.com/v2/orders/42

        System.out.println(base.resolve("../43"));
        // https://api.example.com/v1/43

        System.out.println(
            base.resolve("//orders.example.net/orders/42")
        );
        // https://orders.example.net/orders/42
    }
}
~~~

Kết quả **URI resolution** không phụ thuộc response là 301 hay 307. **Status** quyết định tính chất redirect và method, còn **Location** quyết định URI đích. Phải xử lý hai chiều này riêng.

### 15.4. Xử lý Location nhiều hops: mỗi hop có base riêng

~~~text
URI A: https://example.com/a/old
   301 Location: /b/

URI B: https://example.com/b/
   302 Location: item/42

URI C: https://example.com/b/item/42
~~~

Client không được dùng URI A để resolve Location của response từ URI B.

### 15.5. Một client tự cài redirect phải kiểm tra gì?

Thay vì mô phỏng lại toàn bộ HttpClient, nguyên tắc kiểm soát thủ công là:

1. Xác định response **có phải loại redirect cần theo** hay không.
2. Parse Location hợp lệ và resolve trên URI của **request ngay trước đó**.
3. Xác nhận scheme/host/port và **địa chỉ kết nối** phù hợp chính sách.
4. Xác định method mới theo status, đặc biệt POST và 303/307/308.
5. Không copy credentials sang origin khác tùy tiện.
6. Xác nhận request body có thể replay, nếu cần.
7. Giới hạn số hops, thời gian, kích thước response và kiểm tra vòng lặp.
8. Đối với fetch URL bên ngoài, chống SSRF ở từng hop.

**Không dùng auto-follow rộng cho ứng dụng tải URL người dùng cung cấp** nếu chưa có lớp kiểm soát SSRF phù hợp.

## 16. Reverse proxy: ví dụ Nginx phân biệt permanent và temporary

Nginx có thể tạo redirect ở tầng gateway. Ví dụ minh họa:

~~~nginx
server {
    listen 443 ssl;
    server_name docs.example.com;

    # Cần cấu hình chứng chỉ TLS thực tế.
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location = /old-guide {
        return 301 /guides/current;
    }

    location = /beta-guide {
        return 302 /experiments/guide;
    }
}
~~~

Trong ví dụ:

- **/old-guide** được thông báo chuyển lâu dài sang **/guides/current**.
- **/beta-guide** được thông báo chuyển tạm thời tới **/experiments/guide**.
- Hai Location dùng đường dẫn public bắt đầu bằng **/**; khi server/proxy tạo Location trên wire, cần kiểm tra giá trị header thực tế.

**Đây không phải cấu hình production hoàn chỉnh.** Nginx còn cần routing tài nguyên đích, TLS, headers, policy cache và các biện pháp bảo mật tương ứng.

### 16.1. Chỉ thay status không đủ khi proxy đổi method

Nếu một rule cũ:

~~~text
POST /api/v1/orders -> 301 /api/v2/orders
~~~

được thay bằng:

~~~text
POST /api/v1/orders -> 308 /api/v2/orders
~~~

thì server đã đổi ngữ nghĩa redirect theo hướng giữ POST. Nhưng client cũ có thể không hỗ trợ 308, body có thể không replay, endpoint mới có thể yêu cầu auth hoặc schema khác. **Phải kiểm tra end-to-end**, không chỉ kiểm tra config compile.

### 16.2. Cấu hình cache tạm thời

Nếu redirect dựa vào thí nghiệm hoặc health của upstream, có thể cần **Cache-Control** hạn chế lưu response. Cách gắn header phải đúng ngữ cảnh cấu hình proxy; không giả định mọi module/gateway sẽ tự động thêm no-store cho 302/307.

### 16.3. Tránh redirect HTTPS loop tại gateway

Nếu Nginx nhận HTTP từ một load balancer đã terminate TLS, rule dựa trên **$scheme** nội bộ có thể hiểu sai scheme ngoài. Quyết định redirect sang HTTPS cần dựa trên topology và metadata đáng tin, không theo giá trị X-Forwarded-Proto do client bất kỳ tự gửi.

## 17. Chẩn đoán redirect bằng curl

### 17.1. Xem response đầu tiên

~~~bash
curl -v 'https://example.com/old'
~~~

Nếu server trả redirect, chế độ verbose thường giúp quan sát **status và Location**. Không mặc định curl theo mọi redirect; khi chưa bật tự động theo, bạn có thể thấy nguyên response 301/302/307/308.

Ví dụ dùng hostname tài liệu **example.com**; không khẳng định path **/old** tồn tại hay trả redirect. Hãy chạy trên hệ thống bạn có quyền kiểm tra.

### 17.2. Theo redirect và ghi từng hop

~~~bash
curl -L -v --max-redirs 5 'https://example.com/old'
~~~

Các tùy chọn:

| Tùy chọn | Ý nghĩa |
|---|---|
| **-L** / **--location** | Theo redirect theo chính sách curl |
| **-v** / **--verbose** | Hiển thị thông tin kết nối và HTTP messages |
| **--max-redirs 5** | Giới hạn số redirects |
| **-I** | Thường tạo HEAD request, không phải GET rồi bỏ body |
| **-i** | Kèm response headers vào output |

**Không dùng curl -I để chứng minh chắc chắn hành vi POST/GET**, vì HEAD là method khác. Hãy kiểm tra request line thực tế ở mỗi hop.

### 17.3. POST và curl -L: phải xem method thật

~~~bash
curl -v \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42"}' \
  'https://example.com/orders'
~~~

Khi thêm **-L**, hành vi curl với 301/302/303/307/308 có thể phụ thuộc status và flags. Đừng dùng **-X POST** chỉ để “ép” method rồi suy rằng curl tuân theo các redirect như dự định; cờ ép method có thể tạo trace khó hiểu khi redirect có thể cần chuyển thành GET.

**Hãy quan sát từng request:** method, path, Host/authority, headers/body có được gửi lại hay không. Đây là bằng chứng tốt hơn tên phương thức trong câu lệnh ban đầu.

### 17.4. Không chia sẻ dữ liệu nhạy cảm trong verbose logs

Output **-v** và log proxy có thể chứa cookie, Authorization, token hoặc query nhạy cảm. Chỉ lưu/chia sẻ trace đã được lọc và bảo vệ theo chính sách của hệ thống.

## 18. Quy trình quyết định status theo yêu cầu nghiệp vụ

Một quy trình ra quyết định:

~~~text
Mục tiêu có phải chuyển request sang URI khác không?
   |
   +-- Không: trả status phù hợp khác (2xx/4xx/5xx/304...)
   |
   +-- Có: URI mới có phải "see other" để xem kết quả?
       |
       +-- Có: cân nhắc 303
       |
       +-- Không: URI mới thay thế URI cũ lâu dài?
           |
           +-- Có: cần bảo đảm giữ method?
           |        |
           |        +-- Có: 308
           |        +-- Không: 301 có thể phù hợp
           |
           +-- Không: cần bảo đảm giữ method?
                    |
                    +-- Có: 307
                    +-- Không: 302 có thể phù hợp
~~~

Đây là sơ đồ hướng dẫn tư duy, không thay thế các ràng buộc của API contract, khả năng hỗ trợ client hoặc nguy cơ replay body.

### Bốn câu hỏi cần ghi trong thiết kế API

1. **Đích mới có phải canonical URI dài hạn?** Nếu chưa, chọn temporary.
2. **Request có method và body gì?** Nếu cần giữ method, ưu tiên 307/308.
3. **Client có theo redirect và gửi lại body được không?** Nếu không, cần hướng giải quyết khác.
4. **Cache và cross-origin redirect có an toàn không?** Kiểm tra Location, credentials, TTL và các tầng proxy.

## 19. Đọc lỗi qua status, Location, cache và kết nối

Một lỗi chuyển hướng thường được phát hiện khi client báo “vòng lặp”, “không tìm thấy trang”, “sai method” hoặc “không xác thực được”. Không nên chỉ nhìn một response cuối và đoán nguyên nhân.

### 19.1. Bảng triệu chứng

| Triệu chứng | Giả thuyết cần kiểm tra |
|---|---|
| POST bị đổi thành GET | Server dùng 301/302/303; client theo hành vi cho phép của status |
| PUT không đến URI mới | Client không tự follow 307/308 hoặc request body không phát lại được |
| 301 vẫn hoạt động sau khi server đã đổi config | Redirect cũ còn được cache, hoặc client ghi nhớ URI mới |
| Tạm chuyển hướng nhưng bị giữ lâu | Cache-Control quá dài, proxy/CDN cache sai hoặc khách hàng lưu URL đích như link |
| Browser báo too many redirects | Hai route redirect qua lại, xung đột slash/scheme, gateway TLS termination |
| Redirect đến tên **orders-service:8080** | Backend tạo absolute Location theo URI upstream nội bộ |
| Redirect 404 vì thiếu **/v1/** | Proxy bỏ prefix nhưng Location là path nội bộ |
| Lỗi DNS ở hop mới | Host của Location khác hoặc không tồn tại ở mạng của client |
| Lỗi TLS ở hop mới | Chứng chỉ hostname đích sai, HTTP/HTTPS hoặc port đích không phù hợp |
| Lỗi CORS sau redirect | Browser Fetch policy và CORS của origin mới |
| Cookie đăng nhập “biến mất” | Domain/Path/Secure/SameSite theo URL đích hoặc đổi origin |
| Cache trả redirect cho sai người dùng | Cache key/policy không xét query, Vary, Authorization hoặc dữ liệu cá nhân |
| 304 bị coi là URL mới | Logic gộp mọi status 3xx thành redirect mà không xét status |
| API client trả 308 thay vì 200 | Client tắt auto-follow, không hỗ trợ hoặc từ chối theo redirect |
| Tạo đơn hai lần sau retry | Logic POST/replay và idempotency chưa được thiết kế đúng |

### 19.2. Ghi lại từng hop, không chỉ URL cuối

Ví dụ trace:

~~~text
Hop 1
  GET https://docs.example.com/old
  301 Moved Permanently
  Location: /guide/

Hop 2
  GET https://docs.example.com/guide/
  302 Found
  Location: /preview/guide

Hop 3
  GET https://docs.example.com/preview/guide
  200 OK
~~~

Với trace này:

- Có **hai response redirect** và một response 200 cuối.
- Hai status **301 và 302 không tương đương**: hop 1 diễn đạt canonical URI lâu dài, hop 2 diễn đạt vị trí tạm thời.
- Nếu URI **/preview/guide** trở thành permanent, chỉ thay 302 thành 301 mà không kiểm tra cache/links có thể tạo tác động lâu dài ngoài dự kiến.
- Client có thể dừng ở hop 1 hoặc 2 theo policy; response 200 cuối không được đảm bảo nếu client không follow.

### 19.3. Chuẩn hóa log an toàn

Một request trace nên có:

~~~text
request_id
timestamp
hop_index
request_method
request_target_uri
response_status
location_raw
location_resolved
cache_status / cache_control
upstream_status
duration
~~~

Không ghi thông tin bí mật như Authorization, cookie, access token, URL có token hoặc request body chứa dữ liệu cá nhân vào nơi log không phù hợp.

### 19.4. Khi nào kiểm tra HTTP response, khi nào kiểm tra mạng?

Nếu client **nhận được 301/308**, nghĩa là đã có HTTP response; có thể kiểm tra status, Location và headers.

Nếu client **không resolve được hostname mới**, lỗi nằm ở DNS/khả năng kết nối của hop tiếp theo. Nếu **TLS handshake thất bại**, request HTTP mới có thể chưa được gửi thành công. Nếu nhận **404** ở URI mới, lỗi có thể do route/resource, không nhất thiết do redirect status sai.

**Các lỗi ở các tầng khác nhau tạo triệu chứng khác nhau**; đừng đổi permanent thành temporary chỉ vì thấy một 404 tại đích.

### 19.5. Checklist trước khi phát hành redirect

1. Chọn status theo **permanent/temporary** và **method semantics**.
2. Xác minh **Location** có URI reference hợp lệ và target mong muốn.
3. Xác minh query, path case, trailing slash, percent-encoding và fragment.
4. Đảm bảo URI mới tồn tại hoặc xử lý request đúng.
5. Test GET, HEAD và tất cả method ghi dữ liệu được sử dụng.
6. Với body stream, test khả năng phát lại/không theo của client.
7. Test browser, mobile app, curl và Java HTTP client trong phạm vi tích hợp.
8. Kiểm tra HTTPS, hostname, port, TLS certificate và cookies của đích.
9. Kiểm tra Authorization, CORS, origin và dữ liệu nhạy cảm khi đổi host.
10. Thiết lập cache policy phù hợp cho response 3xx.
11. Kiểm tra proxy forwarding/rewrite, public URL và tránh redirect loop.
12. Có kế hoạch quan sát, rollback và duy trì URI cũ cho từng lớp client.

## 20. Bài tập có đáp án

### Bài 1 — Đổi URI tài liệu lâu dài

Website chuyển hẳn từ **/help** sang **/docs** và các request chủ yếu là GET. Chọn 301 hay 302 phù hợp hơn?

**Đáp án:** **301 Moved Permanently** thường phù hợp hơn nếu URI mới là đích lâu dài. 308 cũng có thể được xem xét; chọn 302 chỉ khi URI cũ vẫn cần được xem là chính và đích mới tạm thời.

### Bài 2 — Dời endpoint POST lâu dài

API chuyển **POST /v1/orders** sang **POST /v2/orders**; cần client giữ POST nếu theo redirect. Mã phù hợp?

**Đáp án:** **308 Permanent Redirect**. 301 có thể khiến một số client đổi POST thành GET theo tương thích lịch sử.

### Bài 3 — Chuyển upload tạm thời

Trong vài giờ, client cần gửi **PUT /upload** đến **/upload-node-b** mà không đổi method. Chọn 302 hay 307?

**Đáp án:** **307 Temporary Redirect**. Nó giữ method khi client theo redirect; đồng thời cần kiểm tra body có replay được không.

### Bài 4 — Trang sự kiện trong một tuần

Route **/event** trỏ tạm sang **/event-weekend** trong một tuần, sau đó quay lại. Permanent hay temporary?

**Đáp án:** **Temporary** hợp lý hơn vì URI **/event** vẫn là địa chỉ lâu dài client nên dùng về sau; có thể cân nhắc 302 cho GET.

### Bài 5 — POST/Redirect/GET

Server đã nhận POST tạo đơn hàng và muốn browser GET trang biên nhận. Nên dùng 307 hay 303?

**Đáp án:** **303 See Other**, vì mục đích là xem representation kết quả qua retrieval request, không phát lại POST.

### Bài 6 — Cache lâu dài không đồng nghĩa vĩnh viễn

Response **308** có **Cache-Control: max-age=3600**. Có thể chắc chắn browser phải lưu 308 vô thời hạn không?

**Đáp án:** **Không.** max-age=3600 thể hiện freshness 3.600 giây theo quy tắc caching, không phải vĩnh viễn. Việc cache còn phụ thuộc điều kiện áp dụng và chính sách của client/cache.

### Bài 7 — 302 có được cache?

Server trả **302 Found** kèm **Cache-Control: public, max-age=120**. Có thể nói “302 không bao giờ được cache” không?

**Đáp án:** **Không.** Response 302 có thể cache khi metadata freshness và các điều kiện HTTP cho phép.

### Bài 8 — 307 với no-store

Tại sao một redirect theo health của upstream có thể cần **Cache-Control: no-store**?

**Đáp án:** Vì target có thể đổi nhanh; không muốn cache tiếp tục dùng vị trí cũ khi tình trạng upstream thay đổi. no-store là một chỉ thị về lưu trữ response, không phải một loại status.

### Bài 9 — Temporary kéo dài nhiều ngày

Một API dùng 307 trong giai đoạn migration thử nghiệm kéo dài hai tuần. Có sai chỉ vì “temporary” kéo dài 14 ngày?

**Đáp án:** **Không.** Temporary mô tả URI nguồn vẫn nên được sử dụng cho các request về sau, không phải giới hạn thời gian vài giây.

### Bài 10 — Permanent vẫn có thể thay đổi sau này

Server đã trả 301 sang URL mới. Có thể khẳng định quản trị viên không bao giờ được đổi routing nữa không?

**Đáp án:** **Không.** Không có ràng buộc bất biến vật lý, nhưng client/cache/crawler có thể ghi nhớ redirect, khiến việc rollback phức tạp.

### Bài 11 — GET và method conversion

Vì sao trên GET, người học đôi khi không nhận ra khác biệt giữa 301 và 308?

**Đáp án:** Vì nếu client theo redirect, GET thường vẫn là GET; khác biệt bảo toàn method quan trọng hơn với POST và các method có body. Độ bền URI và cache policy vẫn cần phân biệt.

### Bài 12 — POST qua 302

POST ban đầu nhận **302 Found** và một client gửi GET tới URI đích. Có thể kết luận client chắc chắn vi phạm HTTP không?

**Đáp án:** **Không.** Tương thích lịch sử cho phép user agent đổi POST thành GET trong trường hợp 302; nếu server muốn giữ POST phải dùng 307.

### Bài 13 — POST qua 307

POST có request body nhận **307**. Có phải client buộc phải phát lại body nếu stream chỉ đọc được một lần?

**Đáp án:** **Không.** 307 giữ method nếu theo, nhưng client có thể từ chối hoặc không thể theo redirect khi body không replay được.

### Bài 14 — Retry và double charge

Ứng dụng tạo thanh toán qua POST rồi tự replay sau 307, không có idempotency. Rủi ro gì?

**Đáp án:** Có nguy cơ thao tác được xử lý trùng nếu kết quả request cũ không rõ ràng. 307 không đảm bảo chống trùng; cần hợp đồng retry/idempotency và logic giao dịch thích hợp.

### Bài 15 — Location tương đối

Client gọi **https://example.com/docs/old**, nhận **301 Location: /docs/new**. URI đích?

**Đáp án:** **https://example.com/docs/new**. Root-relative Location sử dụng scheme/authority của URI request gốc.

### Bài 16 — Slash cuối

Với **Location: next**, base **https://example.com/docs** và base **https://example.com/docs/** tạo kết quả gì?

**Đáp án:** Lần lượt là **https://example.com/next** và **https://example.com/docs/next**. Dấu slash cuối thay đổi thư mục base của relative reference.

### Bài 17 — Query-only reference

Client gọi **https://example.com/search?q=java&page=1**, nhận **302 Location: ?page=2**. URL đích?

**Đáp án:** **https://example.com/search?page=2**. Query mới thay query cũ, không tự giữ **q=java**.

### Bài 18 — Network-path và origin

Base **https://api.example.com/a**, Location **//other.example.net/b**. URI đích có giữ origin không?

**Đáp án:** URI là **https://other.example.net/b**. Không giữ origin vì hostname khác, dù scheme HTTPS được kế thừa.

### Bài 19 — Fragment kế thừa

Browser mở **https://docs.example.com/old#setup**, nhận **308 Location: /new**. Fragment sau redirect?

**Đáp án:** User agent xử lý đích như **https://docs.example.com/new#setup** vì Location của 3xx không chứa fragment. Fragment không được gửi trong HTTP request target.

### Bài 20 — Fragment rỗng

Location **/new#** có kế thừa fragment **#setup** từ URL ban đầu không?

**Đáp án:** **Không.** Nó chứa fragment rỗng tường minh, khác **Location: /new** thiếu fragment.

### Bài 21 — Proxy và path public

Client gọi **https://api.example.com/v1/orders/42**, backend nội bộ trả **Location: /orders/43**. Client sẽ yêu cầu URL nào?

**Đáp án:** **https://api.example.com/orders/43**. URL này có thể thiếu prefix **/v1**; cần sửa Location theo contract public, không dùng URI upstream làm base.

### Bài 22 — Redirect loop do TLS termination

Browser truy cập HTTPS, proxy gửi HTTP nội bộ tới backend; backend cứ trả 308 sang cùng HTTPS URL. Nguyên nhân có thể là gì?

**Đáp án:** Backend hiểu nhầm scheme của chặng upstream HTTP là scheme public, nên redirect vô hạn. Cần cấu hình nguồn thông tin scheme đáng tin và nơi thực thi HTTPS redirect.

### Bài 23 — 304

Client nhận **304 Not Modified**. Có nên coi đây là redirect tới Location mới không?

**Đáp án:** **Không.** Đây là kết quả conditional request/cache validation, không phải redirect đến tài nguyên khác.

### Bài 24 — 201 Created

Server trả **201 Created** và **Location: /orders/123**. Client có phải tự theo redirect không?

**Đáp án:** **Không.** 201 chỉ tài nguyên mới, không phải status redirect 3xx.

### Bài 25 — Cross-origin credential

Client gọi API với Bearer token, server trả **302** sang hostname khác. Có nên copy nguyên Authorization header không?

**Đáp án:** **Không.** Redirect cross-origin cần tuân chính sách credentials của client; copy tùy tiện có thể làm lộ token.

### Bài 26 — SSRF qua Location

Backend fetch một URL public, nhận 302 sang địa chỉ private. Kiểm tra URL đầu đã đủ an toàn chưa?

**Đáp án:** **Chưa.** Phải kiểm tra mỗi URL/hop mới và địa chỉ kết nối thực tế theo chính sách chống SSRF.

### Bài 27 — Open redirect với //

Tham số next bằng **//other.example.net/** được đưa thẳng vào Location. Đây có luôn là đường dẫn nội bộ không?

**Đáp án:** **Không.** Đây là network-path reference, có thể dẫn đến hostname ngoài sau URI resolution.

### Bài 28 — SEO và permanent

Một website trả 301 từ URL cũ sang URL mới. Có thể đảm bảo mọi công cụ tìm kiếm lập tức xóa URL cũ và chuyển toàn bộ ranking không?

**Đáp án:** **Không.** 301 là tín hiệu về chuyển URI lâu dài; crawling/indexing/ranking còn tùy công cụ tìm kiếm và nhiều yếu tố. Cần theo dõi dữ liệu thực tế và hướng dẫn chính thức.

### Bài 29 — Caching của redirect và nội dung cuối

Một cache lưu được response **301 /old → /new**. Điều đó có tự đồng nghĩa nó đã cache response **200 của /new** không?

**Đáp án:** **Không.** Chúng là hai response và hai target URI khác nhau, mỗi response có metadata/điều kiện caching riêng.

### Bài 30 — Chọn status cho bốn tình huống

Hãy chọn status thích hợp nhất theo mục tiêu:

~~~text
A. Di chuyển GET tài liệu lâu dài, không cần ràng buộc đặc biệt về POST.
B. Di chuyển API POST lâu dài và phải giữ POST.
C. Chuyển API PUT tạm thời và phải giữ PUT.
D. Sau POST thành công, cần GET trang kết quả.
~~~

**Đáp án:** A → **301** (308 cũng có thể phù hợp); B → **308**; C → **307**; D → **303**. Luôn xét thêm body replay, cache, origin và khả năng hỗ trợ của client.

## 21. Tổng kết

~~~text
                         URI đích
                           |
             +-------------+-------------+
             |                           |
      Thay thế lâu dài             Vị trí tạm thời
             |                           |
        Có cần giữ                 Có cần giữ
          method?                    method?
          /   \                      /   \
        Có    Không                Có    Không
        |       |                   |       |
       308     301                 307     302

Riêng nếu cần "xem tài nguyên khác" sau thao tác: cân nhắc 303
~~~

**301/308** cho biết một quan hệ chuyển URI **lâu dài**; **302/307** cho biết URI đích **tạm thời** và client nên tiếp tục nhận diện URI nguồn là địa chỉ dùng về sau. **307/308** yêu cầu bảo toàn method nếu client theo; **301/302** có tương thích lịch sử cho phép POST đổi thành GET. **303** phục vụ trường hợp xem tài nguyên khác, không thay thế hai trục phân loại trên.

Khi thiết kế redirect, luôn kiểm tra **Location, target URI, method/body, cache, origin, credentials, TLS và reverse proxy**. Permanent không có nghĩa cache vô hạn; temporary không có nghĩa chỉ tồn tại vài giây. Một redirect đúng status vẫn có thể gây lỗi nếu URI đích không được truy cập, client không theo được hoặc các tầng hệ thống khác nhau về URL public và upstream.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): nhóm 3xx, 301/302/303/307/308, Location, method conversion và fragment inheritance.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): heuristic freshness, Cache-Control, cache key, Vary và khả năng cache response 3xx.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI reference, path/query, relative resolution và dot-segment removal.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cú pháp request/response HTTP/1.1 và target.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers và ngữ nghĩa HTTP/2.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): thông tin origin/scheme qua proxy.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing và serialization của web platform.
- [Fetch Standard](https://fetch.spec.whatwg.org/): redirect handling và credentials/CORS trong browser.
- [Java SE API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): các chiến lược redirect của HTTP client Java.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): giải URI references.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): tạo HTTP status/Location bằng Spring MVC.
- [NGINX — Rewrite Module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): cấu hình return/redirect ở reverse proxy.
- [curl manual](https://curl.se/docs/manpage.html): kiểm tra status, Location và chuỗi redirects.





