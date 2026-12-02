# Phản hồi chuyển hướng và cách diễn giải trường Location

Một trình duyệt gửi:

~~~http
GET /old-guide HTTP/1.1
Host: docs.example.com
Accept: text/html
~~~

Server trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
Content-Length: 0
~~~

Sau đó trình duyệt có thể tạo một request mới:

~~~http
GET /guides/http HTTP/1.1
Host: docs.example.com
Accept: text/html
~~~

Người dùng thấy trang tài liệu cuối cùng, nhưng ở lớp HTTP đã có **ít nhất hai request-response riêng biệt**. Phản hồi đầu tiên không phải nội dung cuối của trang; nó thông báo rằng client nên xem xét một **địa chỉ khác**, được chỉ bằng trường **Location**.

Trong chương **Chuyển hướng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, bài này tập trung vào **phản hồi chuyển hướng và cách diễn giải trường Location**. Kiến thức liên quan trực tiếp đến hành trình HTTP request-response qua URL, method, status code, header, body, giao thức, kết nối; đồng thời giúp đọc đúng redirect, cache, content negotiation và lỗi truyền tải trong quá trình client-server giao tiếp.

**Sau bài học, bạn có thể:**

- Nhận diện response **3xx** và phân biệt các loại redirect quan trọng với **304 Not Modified**.
- Hiểu **Location** là một **URI reference**, có thể là URL tuyệt đối hoặc tham chiếu tương đối.
- Resolve **Location** theo **target URI của request gốc**, tránh nhầm dấu slash, path, query và fragment.
- Giải thích vì sao **301/302/303/307/308** có quy tắc khác nhau về method và request body.
- Phân tích fragment được **kế thừa** trong một số chuyển hướng mà không cần server biết fragment.
- Phân biệt **Location trong 201 Created**, **Content-Location** và Location trong 3xx.
- Nhận biết ảnh hưởng của redirect tới HTTPS, origin, Authorization, cookies, cache, reverse proxy và chữ ký request.
- Quan sát chuỗi redirect bằng curl, Java HttpClient và các ví dụ Spring, từ đó xử lý lỗi thực tế.

## 1. Redirect là một response, không phải thay thế URL ngay trong cùng request

HTTP trao đổi theo mô hình:

~~~text
Client
  |
  | Request A tới /old-guide
  v
Server
  |
  | Response A: 301 + Location: /guides/http
  v
Client quyết định có theo redirect không
  |
  | Nếu theo: tạo Request B tới /guides/http
  v
Server
  |
  | Response B: 200 OK + representation
  v
Client sử dụng response B
~~~

**Response A** và **Response B** có thể đến từ hai server khác nhau, dùng hai kết nối khác nhau hoặc được phục vụ qua cache khác nhau. Client có thể không tự theo redirect nếu cấu hình không cho phép, vượt giới hạn số lần chuyển hướng, không hỗ trợ scheme đích hoặc áp chính sách bảo mật.

### Phân biệt status, header và body

Trong một response chuyển hướng:

| Thành phần HTTP | Ví dụ | Ý nghĩa |
|---|---|---|
| **Status** | **301 Moved Permanently** | Loại chuyển hướng và ngữ nghĩa liên quan |
| **Location** | **/guides/http** | URI reference được server chỉ định làm đích |
| **Cache-Control** | **max-age=300** | Quy tắc cache cho response nếu áp dụng |
| **Content-Type** | **text/html** | Kiểu media của body response, nếu có |
| **Body** | Trang HTML giải thích/link đến URL mới | Nội dung phụ trợ cho client/người dùng |

**Location không phải body**. Response 3xx có thể có body giải thích lý do chuyển hướng hoặc chứa link thủ công; client tự động theo redirect chủ yếu dựa vào **status** và **Location** cùng với chính sách của mình.

### Cách đọc một redirect chain

~~~text
https://shop.example.com/products/42
         |
         | 301 Location: /catalog/42
         v
https://shop.example.com/catalog/42
         |
         | 307 Location: https://catalog.example.net/items/42
         v
https://catalog.example.net/items/42
         |
         | 200 OK
         v
      Representation cuối
~~~

Chuỗi trên gồm **ba request** nếu client theo cả hai redirect. 301 đầu chuyển sang path khác cùng origin; 307 tiếp theo chuyển sang hostname khác. Chuyển origin khiến chính sách cookies, Authorization, CORS và kiểm tra TLS của kết nối mới trở nên quan trọng.

## 2. Những mã 3xx cần biết và vai trò của Location

Không phải mọi **3xx** đều có cùng ý nghĩa, và không phải mọi response 3xx đều yêu cầu client tạo request mới tới Location.

| Status | Tên | Cách hiểu thực tế | Liên hệ Location |
|---|---|---|---|
| **300** | Multiple Choices | Tài nguyên có nhiều representation/đích lựa chọn | Location có thể chỉ lựa chọn ưu tiên nếu server cung cấp |
| **301** | Moved Permanently | Địa chỉ mục tiêu lâu dài đã đổi | Location thường chứa URI đích mới |
| **302** | Found | Chỉ địa chỉ tạm thời để client truy cập | Location thường chứa URI tạm |
| **303** | See Other | Xem một tài nguyên khác, thường để lấy kết quả qua GET/HEAD | Location chỉ tài nguyên cần xem |
| **304** | Not Modified | Xử lý conditional request và cache validation | **Không phải** redirect để tải URI khác |
| **305** | Use Proxy | Mã cũ đã bị deprecated | Không dùng để thiết kế redirect hiện đại |
| **306** | (Unused) | Được dành riêng, không sử dụng | Không dùng |
| **307** | Temporary Redirect | Redirect tạm thời, **giữ method** khi theo | Location chỉ target mới |
| **308** | Permanent Redirect | Redirect lâu dài, **giữ method** khi theo | Location chỉ target mới |

### 2.1. 301 và 308: cùng lâu dài nhưng khác bảo đảm về method

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new-api
~~~

và:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /new-api
~~~

đều gợi ý tài nguyên đã được chuyển tới URI lâu dài hơn. Tuy nhiên, với **301**, user agent trong một số tình huống được phép chuyển **POST thành GET** theo hành vi tương thích lịch sử; với **308**, khi theo redirect, nó **không được đổi method** chỉ vì redirect.

**Permanent** không có nghĩa URL cũ chắc chắn bị xóa ngay, cũng không bảo đảm mọi client sẽ tự cập nhật bookmark. Đó là ngữ nghĩa server thông báo và là tín hiệu để client/cache xử lý theo chuẩn.

### 2.2. 302 và 307: cùng tạm thời nhưng khác bảo đảm về method

~~~http
HTTP/1.1 302 Found
Location: /temporary-target
~~~

Với **302**, lịch sử tương thích cho phép một số user agent xử lý POST bằng GET ở đích mới; với **307**, chuyển hướng giữ nguyên method theo ngữ nghĩa. Vì vậy, không thay **307** bằng **302** nếu ứng dụng cần chắc chắn request POST/PUT được gửi tiếp với cùng method.

**Temporary** không có nghĩa response 302/307 tuyệt đối không thể cache: cacheability phụ thuộc quy tắc HTTP và metadata hiện hành, mặc dù nhiều tình huống thực tế không cache 302/307 khi thiếu chỉ thị phù hợp.

### 2.3. 303: xem kết quả khác sau một thao tác

Ví dụ client tạo đơn hàng:

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BK-42","quantity":1}
~~~

Server có thể trả:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123
Content-Length: 0
~~~

Khi theo redirect, client thường thực hiện **GET /orders/123** để xem representation của đơn hàng vừa tạo:

~~~http
GET /orders/123 HTTP/1.1
Host: shop.example.com
Accept: application/json
~~~

**303 không có nghĩa POST đã thất bại**. Nó có thể chỉ ra một tài nguyên khác để xem kết quả của thao tác. Pattern **POST → 303 → GET** thường được gọi là *Post/Redirect/Get*, hữu ích cho ứng dụng web tránh việc người dùng refresh rồi vô tình gửi lại form.

### 2.4. 304 Not Modified không phải redirect tới URL khác

Ví dụ client đã cache representation và muốn xác thực:

~~~http
GET /guide HTTP/1.1
Host: docs.example.com
If-None-Match: "guide-v7"
~~~

Server có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v7"
Cache-Control: max-age=60
~~~

**304** cho biết điều kiện của request được thỏa theo ngữ nghĩa cache validation: cache có thể dùng representation đã lưu và cập nhật metadata thích hợp. Nó **không** chỉ một URL đích mới và không phải trường hợp tự động theo **Location** như 301/302/303/307/308.

**Mẹo:** Khi thấy 3xx, phải **đọc mã cụ thể** trước. Không viết code kiểu “status / 100 == 3 thì luôn lấy Location và gửi GET”.

### 2.5. Nếu thiếu Location thì sao?

Một response thuộc loại redirect như 301/302/307/308 thông thường cần Location để client biết đích. Nếu Location thiếu hoặc không hợp lệ, client có thể không tự động chuyển hướng; nó không có nghĩa client tự đoán URL mới từ status code.

Một response 300 có thể cung cấp nhiều lựa chọn qua representation; không được khẳng định tất cả 3xx luôn chứa duy nhất một Location. Đồng thời, **Location cũng có thể xuất hiện ngoài nhóm 3xx**, ví dụ response **201 Created**.

## 3. Location là URI reference, không nhất thiết là URL tuyệt đối

Theo HTTP Semantics, trường **Location** trong một response có giá trị là một **URI reference**. Điều này cho phép server dùng:

- **Absolute URI**, ví dụ **https://docs.example.com/guide**.
- **Absolute-path reference**, ví dụ **/guide**.
- **Relative-path reference**, ví dụ **guide** hoặc **../guide**.
- **Query-only reference**, ví dụ **?page=2**.
- **Fragment-only reference**, ví dụ **#summary**, khi có mục đích cụ thể.
- **Network-path reference**, ví dụ **//cdn.example.net/files**.

Những dạng này **không tương đương** và phải được giải theo quy tắc URI reference resolution.

### 3.1. URL tuyệt đối

~~~http
HTTP/1.1 302 Found
Location: https://accounts.example.com/login
~~~

URI này có scheme, hostname và path. Client có thể cần kết nối tới **origin khác**; TLS, DNS, cookies và Authorization ở chặng tiếp theo phải được xử lý theo chính sách.

### 3.2. Path bắt đầu bằng dấu /

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
~~~

Đây là reference theo **gốc của origin**. Với request public ban đầu **https://docs.example.com/old-guide**, đích sẽ là **https://docs.example.com/guides/http**. Nó **không** phải path tương đối của thư mục **/old-guide**.

### 3.3. Path tương đối không bắt đầu bằng dấu /

~~~http
HTTP/1.1 302 Found
Location: next
~~~

Với URI gốc **https://docs.example.com/chapters/one**, đích là **https://docs.example.com/chapters/next**.

Nhưng nếu URI gốc là **https://docs.example.com/chapters/one/**, đích là **https://docs.example.com/chapters/one/next**. **Dấu slash cuối base URI thay đổi kết quả resolution**.

### 3.4. Query-only reference

~~~http
HTTP/1.1 302 Found
Location: ?page=2
~~~

Với request tới **https://api.example.com/search?q=http&page=1**, đích thường là:

~~~text
https://api.example.com/search?page=2
~~~

**Query mới thay query cũ** khi resolve reference dạng **?page=2**; nó không tự merge **q=http** vào request mới.

### 3.5. Network-path reference

~~~http
HTTP/1.1 302 Found
Location: //cdn.example.net/files
~~~

Đây là tham chiếu **không ghi scheme nhưng có authority**. Nếu request ban đầu dùng **https**, URI đích là:

~~~text
https://cdn.example.net/files
~~~

Đừng coi **//cdn.example.net/files** là “path có hai slash trong cùng origin”. Nó chuyển hostname sang **cdn.example.net** khi resolve theo RFC 3986.

### 3.6. Header Location có phân biệt chữ hoa không?

Tên HTTP field **Location** không phân biệt chữ hoa/chữ thường:

~~~http
Location: /new
location: /new
LOCATION: /new
~~~

Nhưng **giá trị URI** có những thành phần phân biệt chữ hoa, chẳng hạn path **/New** có thể khác **/new**. Không lowercase toàn giá trị Location vì tên header là case-insensitive.

### 3.7. Location không phải một danh sách URI tùy ý

Trường **Location** định nghĩa một URI reference, **không phải danh sách phân cách bởi dấu phẩy** để chứa nhiều đích. Một server/proxy không nên gửi nhiều field Location khác nhau rồi mong client tự chọn. Khi gặp giá trị mâu thuẫn, nhiều header cùng tên hoặc cú pháp sai, hành vi client có thể khác nhau; đó là lỗi tương thích/bảo mật cần được sửa ở nguồn.

## 4. Cách resolve Location: lấy request target URI làm base

**Base URI** dùng để resolve Location là **target URI gắn với request đã dẫn tới response**. Đó không phải URL upstream nội bộ mà reverse proxy dùng, cũng không phải URL bất kỳ trong trang HTML.

Giả sử client gọi:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

Các giá trị Location sau tạo kết quả:

| Location từ response | URL đích sau resolve | Giải thích |
|---|---|---|
| **https://other.example.net/items/42** | https://other.example.net/items/42 | Absolute URI, thay scheme/authority/path |
| **/orders/42** | https://api.example.com/orders/42 | Path từ gốc origin |
| **/v2/orders/42** | https://api.example.com/v2/orders/42 | Path từ gốc origin |
| **43** | https://api.example.com/v1/orders/43 | Thay path segment cuối |
| **../43** | https://api.example.com/v1/43 | Đi lên một cấp sau khi ghép reference |
| **./42** | https://api.example.com/v1/orders/42 | Cùng thư mục của base |
| **?view=compact** | https://api.example.com/v1/orders/42?view=compact | Giữ path, thay query |
| **#summary** | https://api.example.com/v1/orders/42?view=full#summary | Giữ path/query, thêm fragment |
| **//cdn.example.net/file** | https://cdn.example.net/file | Giữ scheme, thay authority |

**Chú ý bẫy ../43:** từ path **/v1/orders/42**, relative reference **../43** không đưa đến **/v1/orders/43**; nó đưa đến **/v1/43**. Nếu ý định là lấy đơn kế tiếp trong cùng thư mục, **43** là reference phù hợp hơn theo ví dụ này.

### 4.1. Không tự nối chuỗi URI

Sai:

~~~text
base = "https://api.example.com/v1/orders/42?view=full"
location = "../43"
result = base + location
~~~

Cách nối này tạo chuỗi vô nghĩa. Phải parse URI và dùng thuật toán resolve tương thích RFC 3986 hoặc thư viện URL phù hợp.

### 4.2. Dấu slash cuối base vẫn quan trọng

~~~text
Base A: https://example.com/docs
Location: next
Result A: https://example.com/next

Base B: https://example.com/docs/
Location: next
Result B: https://example.com/docs/next
~~~

Redirect do server trả có thể bị thay đổi đích chỉ bởi một dấu slash cuối. Vì vậy, đừng tự thêm/xóa slash trong path khi chưa biết quy ước route và URI resolution.

### 4.3. Resolve Location theo URL public khi có reverse proxy

Giả sử:

~~~text
Client gọi:   https://api.example.com/v1/orders/42
Gateway gọi:  http://orders-service:8080/orders/42
Backend trả:  Location: /orders/43
~~~

Client sẽ resolve Location thành:

~~~text
https://api.example.com/orders/43
~~~

**Không phải** thành **http://orders-service:8080/orders/43**. Tuy nhiên, URL vừa resolve có thể **thiếu prefix /v1**, khiến request tiếp theo trả 404. Backend/proxy cần xây Location đúng public path hoặc sử dụng cấu hình forwarded prefix/base URL phù hợp.

## 5. Fragment trong Location và quy tắc kế thừa khi redirect

Fragment bắt đầu sau ký tự **#**:

~~~text
https://docs.example.com/old#install
                            ^^^^^^^ fragment
~~~

Khi client tạo HTTP request, fragment **không nằm trong request target**:

~~~http
GET /old HTTP/1.1
Host: docs.example.com
~~~

Vì vậy, server **không cần biết** client mở **#install** hay **#examples** để trả response chuyển hướng.

### 5.1. Location không có fragment: có thể kế thừa fragment cũ

Giả sử:

~~~text
URL người dùng mở:
https://docs.example.com/old#install
~~~

Server trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
Content-Length: 0
~~~

Theo ngữ nghĩa HTTP redirect, nếu **Location trong response 3xx không có thành phần fragment**, user agent phải xử lý redirect như thể Location **kế thừa fragment** của URI reference đã được dùng để tạo request target, nếu có.

~~~text
URL đích ở client:     https://docs.example.com/new#install
HTTP request mới:     GET /new
~~~

Server không hề nhận chuỗi **install** trong request đầu hoặc request mới. Việc kế thừa diễn ra ở **user agent**, không đòi hỏi backend giữ fragment trong cơ sở dữ liệu.

### 5.2. Location có fragment tường minh: dùng fragment mới

~~~http
HTTP/1.1 302 Found
Location: /new#overview
~~~

Với URL gốc **/old#install**, client có URL đích **/new#overview**. Fragment của Location **ghi đè** fragment cũ.

### 5.3. Fragment rỗng tường minh khác thiếu fragment

~~~text
Location: /new           -> không có fragment; kế thừa #install nếu có
Location: /new#          -> có fragment rỗng; không kế thừa #install
Location: /new#overview  -> fragment là overview
~~~

Điểm khác biệt chỉ là ký tự **#** cuối, nhưng ý nghĩa điều hướng có thể khác.

### 5.4. Fragment không làm thay đổi HTTP status của representation

Nếu browser mở **/new#missing-section** nhưng HTML không có phần tử id tương ứng, server vẫn có thể trả **200 OK** cho **/new**. Việc tìm/hiển thị đích fragment do client xử lý. Không có quy tắc server phải trả HTTP 404 cho một fragment HTML không tồn tại.

### 5.5. Fragment và cache

Hai URL chỉ khác fragment:

~~~text
https://docs.example.com/old#intro
https://docs.example.com/old#advanced
~~~

có cùng HTTP target URI **https://docs.example.com/old**. HTTP cache có thể tái sử dụng response redirect phù hợp cho target URI đó; user agent sau đó áp dụng fragment inheritance riêng cho từng điều hướng theo quy tắc Location.

**Không lưu fragment của một lần điều hướng vào HTTP cache key của request target**, vì fragment không thuộc target URI. Tuy nhiên JavaScript có thể chủ động gọi API khác khi fragment thay đổi.

## 6. Chọn status redirect theo method và request body

**Location chỉ định đích**, còn **status code và chính sách client** quyết định cách request mới được tạo. Một redirect không mặc định có nghĩa “luôn gửi GET đến Location”.

### Bảng hành vi quan trọng

| Status | Tính lâu dài | Nếu request gốc là GET | Nếu request gốc là POST |
|---|---|---|---|
| **301** | Lâu dài | Thường GET tới URI mới | User agent **có thể** đổi POST thành GET vì tương thích lịch sử |
| **302** | Tạm thời | Thường GET tới URI mới | User agent **có thể** đổi POST thành GET vì tương thích lịch sử |
| **303** | Chỉ tài nguyên khác để xem kết quả | Truy xuất representation ở URI mới | Thường GET tới URI mới để xem kết quả |
| **307** | Tạm thời | Giữ GET | **Giữ POST**, và body cần được gửi theo ngữ nghĩa request mới |
| **308** | Lâu dài | Giữ GET | **Giữ POST**, và body cần được gửi theo ngữ nghĩa request mới |

Các mô tả trên giả định user agent **chấp nhận theo redirect**. Nó vẫn có thể từ chối vì chính sách scheme, origin, xác thực, giới hạn redirect hoặc vì request body không thể phát lại.

### 6.1. Vì sao 307/308 quan trọng với PUT và POST?

Ví dụ:

~~~http
PUT /files/42 HTTP/1.1
Host: upload.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Server có thể trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /storage/files/42
Content-Length: 0
~~~

Nếu client theo 307, request mới về mặt ngữ nghĩa vẫn là **PUT** với content tương ứng, không tự chuyển thành GET. Tuy nhiên, **việc client có thể phát lại body hay không** phụ thuộc cách body được cung cấp: stream chỉ đọc một lần, kết nối hỏng hoặc chính sách client có thể khiến redirect không được theo tự động.

### 6.2. Không gửi lại POST một cách vô thức

Nếu một POST dùng để thanh toán hoặc tạo tác vụ không idempotent, tự động chuyển hướng và phát lại request có thể dẫn đến hành vi ngoài ý muốn nếu hệ thống xử lý không nhất quán.

**307/308 giữ method không đồng nghĩa bảo đảm an toàn phát lại request**. Với thao tác quan trọng:

- Thiết kế endpoint và redirect theo đúng ngữ nghĩa method.
- Cân nhắc idempotency key hoặc cơ chế chống tạo trùng khi cần.
- Xem client có tự động follow redirect cho POST/PUT không.
- Xác minh body thực sự có thể được gửi lại.
- Không tự động chuyển dữ liệu nhạy cảm sang origin mới chỉ vì Location xuất hiện.

### 6.3. 303 và pattern POST/Redirect/GET

~~~text
POST /checkout
   |
   | 303 Location: /orders/123/receipt
   v
GET /orders/123/receipt
   |
   | 200 OK
   v
Hiển thị biên nhận
~~~

Đây là một cách rõ ràng để client **xem kết quả** bằng một request retrieval. Nếu muốn giữ nguyên POST ở đích mới, **303 không phải lựa chọn thích hợp**.

### 6.4. HEAD và các method khác

Với HEAD, request mới để lấy thông tin representation cần tuân theo ngữ nghĩa HEAD và status được trả; không tự chuyển mọi HEAD thành GET và tải body chỉ vì gặp Location. Các method khác như DELETE, PATCH cũng cần được xem xét theo quy tắc redirect cụ thể và khả năng phát lại dữ liệu.

**Điểm học chính:** Đọc cả **method của request ban đầu**, **status redirect** và **Location**; chỉ một trong ba yếu tố là chưa đủ để dự đoán request kế tiếp.

## 7. Location trong 201 Created và Content-Location không phải redirect

Trường **Location** không chỉ xuất hiện trong các phản hồi 3xx.

### 7.1. 201 Created: Location thường nhận diện tài nguyên vừa tạo

Ví dụ:

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BK-42"}
~~~

Server có thể trả:

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"new"}
~~~

Ở đây **201 Created** nói rằng request đã tạo một hoặc nhiều tài nguyên. Location chỉ định **tài nguyên chính vừa tạo** theo ngữ nghĩa của response. Nó **không yêu cầu client tự động phát một GET mới** chỉ vì header Location xuất hiện.

Client có thể chọn gửi GET **/orders/123** nếu cần thêm representation, nhưng đó là một quyết định riêng.

### 7.2. 201 và 303 khác nhau

| Phản hồi | Thông điệp chính | Client có phải tự động follow không? |
|---|---|---|
| **201 Created + Location: /orders/123** | Tạo thành công; chỉ tài nguyên chính vừa tạo | Không phải redirect |
| **303 See Other + Location: /orders/123** | Xem tài nguyên khác để nhận kết quả | Có thể tạo retrieval request theo redirect policy |
| **302 Found + Location: /orders/123** | Chỉ đích tạm thời | Có thể follow; hành vi method cần chú ý |

Không nên viết code xử lý response theo kiểu **“có Location thì luôn redirect”**. Phải đọc status.

### 7.3. Content-Location có mục đích khác

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /orders/123?view=summary

{"id":123,"status":"new"}
~~~

Trường **Content-Location** cung cấp thông tin liên quan đến **representation được chứa trong response**, theo ngữ nghĩa HTTP. Nó **không phải lệnh client điều hướng** và không đồng nghĩa Location của redirect.

Trong một response có cả Location và Content-Location, phải xét định nghĩa của từng field và status. Không thay Content-Location bằng Location hoặc ngược lại chỉ vì cả hai chứa URL.

## 8. Redirect, HTTPS, origin và các kết nối

Một response Location có thể chuyển request sang **scheme**, **hostname** hoặc **port** khác. Hệ quả không chỉ là thay một chuỗi trong thanh địa chỉ.

### 8.1. Cùng origin

~~~text
Từ:  https://api.example.com/v1/old
Đến: https://api.example.com/v2/new
~~~

Scheme, hostname và effective port không đổi; path đổi. Đây là redirect **cùng origin**.

### 8.2. Khác origin

~~~text
Từ:  https://api.example.com/v1/old
Đến: https://accounts.example.com/login
~~~

Hostname khác; origin khác. Client cần xử lý DNS/TLS, cookies, authentication và các quy tắc trình duyệt áp dụng cho request mới.

### 8.3. HTTP sang HTTPS

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://example.com/account
~~~

Chuyển từ HTTP sang HTTPS có thể là chính sách của site, nhưng **một request ban đầu bằng HTTP vẫn là HTTP** trước khi nhận redirect. Với dữ liệu nhạy cảm, đừng xem redirect như biện pháp thay thế việc truy cập HTTPS ngay từ đầu. HSTS và chính sách nâng cấp kết nối là những cơ chế liên quan nhưng khác với việc đọc trường Location.

### 8.4. HTTPS xuống HTTP

~~~http
HTTP/1.1 302 Found
Location: http://example.com/account
~~~

Đây là redirect có nguy cơ **downgrade**. Nhiều client/browser có thể từ chối hoặc hạn chế tùy chính sách; nếu theo redirect thì dữ liệu ở kết nối mới có thể không còn được TLS bảo vệ. Với API yêu cầu HTTPS, nên kiểm tra và ngăn downgrade thay vì tin mọi Location.

### 8.5. Port mới là một phần của authority

~~~text
https://api.example.com/a        -> port hiệu dụng 443
https://api.example.com:8443/b   -> port 8443
~~~

Hai URL khác effective port nên khác origin, mặc dù cùng hostname và scheme. Client phải thực hiện kết nối phù hợp với port đích; không tiếp tục sử dụng port cũ chỉ vì Location có cùng host.

### 8.6. HTTP/1.1, HTTP/2, HTTP/3 đều dùng cùng ngữ nghĩa Location

Một response redirect có thể đến qua HTTP/1.1, HTTP/2 hoặc HTTP/3. Cú pháp khung truyền khác nhau nhưng trường HTTP **Location** vẫn mang một URI reference theo ngữ nghĩa HTTP.

Đối với HTTP/2 request ở đích mới:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /v2/new
accept: application/json
~~~

Client tạo một request mới với target phù hợp, không chép nguyên **Location** vào **:path** nếu Location là URL tuyệt đối có authority khác. Việc chọn kết nối HTTP/2/HTTP/3, pooling và TLS được xử lý theo quy tắc giao thức/client.

## 9. Redirect và HTTP cache: có thể nhớ cả bước chuyển hướng

Khi cache hoặc browser gặp:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
Cache-Control: max-age=3600
~~~

cache có thể lưu **response 301** theo chính sách HTTP caching. Lần sau truy cập **/old-guide**, client/cache có thể sử dụng redirect đã lưu thay vì hỏi origin để nhận 301 mới.

### 9.1. Cache redirect không phải cache nội dung cuối

~~~text
GET /old
   |
   | 301 + Location: /new
   |    (có thể cache riêng)
   v
GET /new
   |
   | 200 OK + body
   |    (có thể cache theo điều kiện riêng)
   v
Representation
~~~

Response **301 của /old** và response **200 của /new** là **hai đối tượng HTTP khác nhau** với target URI và metadata riêng. Tính freshness hoặc khả năng tái sử dụng của một response không tự quyết định cái còn lại.

### 9.2. 301/308 và redirect được ghi nhớ lâu

Các mã **301** và **308** thuộc nhóm status có thể được cache theo quy tắc HTTP, kể cả một số trường hợp cho phép tính freshness heuristic. Đây là lý do thay đổi canonical URL sai bằng redirect lâu dài có thể gây khó khi triển khai: browser/proxy/cache có thể tiếp tục nhớ đường chuyển hướng cũ.

Với **302/307**, đừng mặc định “không bao giờ cache”; response vẫn có thể cache nếu có thông tin freshness phù hợp và các điều kiện khác được thỏa mãn. Khi debug, cần nhìn cả **status, Cache-Control, Expires, Vary** và hành vi của cache.

### 9.3. Cache key có path và query, không có fragment

~~~text
https://example.com/old?lang=vi#intro
https://example.com/old?lang=vi#advanced
~~~

Hai URL trên cùng HTTP target URI **https://example.com/old?lang=vi** vì fragment không đi vào request target. Một response redirect cache được có thể dùng cho cả hai, rồi client áp dụng fragment inheritance riêng.

Ngược lại:

~~~text
/old?lang=vi
/old?lang=en
~~~

khác target URI; server có thể trả hai Location khác nhau, ví dụ chuyển sang hai trang ngôn ngữ khác nhau. Một cache **không được tùy tiện bỏ query** trong cache key nếu query có thể ảnh hưởng response.

### 9.4. Vary và content negotiation

Server có thể dùng **Accept-Language** để chọn URI chuyển hướng:

~~~http
GET /docs HTTP/1.1
Host: docs.example.com
Accept-Language: vi
~~~

Response minh họa:

~~~http
HTTP/1.1 302 Found
Location: /vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=60
~~~

Khi quyết định cache response phụ thuộc header request, cần tuân thủ **Vary** và điều kiện cache. **Location không tự giải quyết content negotiation**: server đã dùng header trong request để chọn địa chỉ phù hợp.

## 10. Redirect qua reverse proxy và URL công khai

Trong deployment thực tế, một backend có thể nhận request từ gateway:

~~~text
Client:  https://api.example.com/v1/orders/42
Proxy:   http://orders-service:8080/orders/42
~~~

Nếu backend xây Location từ scheme/host nội bộ, nó có thể trả:

~~~http
HTTP/1.1 302 Found
Location: http://orders-service:8080/login
~~~

Đây thường là **Location không phù hợp với public client**. Browser Internet có thể không phân giải được **orders-service**, hoặc không thể kết nối tới port 8080.

### 10.1. Không nhầm base URI dùng để resolve

Khi **client public** nhận:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

nó resolve dựa trên **public request target**, thành:

~~~text
https://api.example.com/login
~~~

Nó không dùng URL mà proxy đã gọi upstream làm base. Nhưng nếu public API chỉ công bố **/v1/login**, Location **/login** vẫn có thể sai path.

### 10.2. Forwarded metadata khi backend tạo Location

Proxy có thể truyền các header:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

Backend hoặc framework được cấu hình đúng có thể dùng metadata **đến từ proxy tin cậy** để tạo absolute URL hay redirect phù hợp với bên ngoài.

**Không được tin những giá trị Forwarded/X-Forwarded-* do client tự gửi** nếu proxy không lọc hoặc ghi đè. Một header host giả mạo có thể khiến ứng dụng tạo link đăng nhập hoặc reset password sang hostname do kẻ khác kiểm soát.

### 10.3. Redirect loop do TLS termination

~~~text
Browser (HTTPS)
    -> Gateway terminate TLS
    -> Backend nhận HTTP
    -> Backend thấy "http" nên trả 301 sang HTTPS
    -> Browser tiếp tục gọi HTTPS
    -> Gateway lại chuyển HTTP tới backend
    -> ...
~~~

Đây là một nguyên nhân vòng lặp chuyển hướng. Cần xác định nơi chịu trách nhiệm **HTTP → HTTPS**, cách backend nhận biết scheme public và ranh giới tin cậy của proxy.

**Không sửa bằng cách tắt HTTPS trên client** hoặc cho backend tin mọi X-Forwarded-Proto. Phải sửa ở cấu hình gateway/framework.

### 10.4. Public base URL cố định khi không có request

Một background job gửi email xác minh tài khoản không có request public để lấy Host. Nó cần public base URL được cấu hình và kiểm tra:

~~~text
https://accounts.example.com/
~~~

Không nên tạo link bằng địa chỉ upstream nội bộ. Một ứng dụng còn có thể phục vụ nhiều public host; khi đó phải có chính sách chọn hostname theo tenant/context hoặc allowlist, không tự suy từ tên container.

## 11. Tác động tới xác thực, cookies và chính sách cross-origin

### 11.1. Authorization khi chuyển sang origin khác

Giả sử API client gửi:

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

nhưng nhận:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/private
~~~

Không nên tự động sao chép **Authorization**, API key, cookie thủ công hoặc những header bí mật sang mọi URL đích. Các HTTP client hiện đại có chính sách riêng về redirect và việc giữ/bỏ credentials; **cần xác minh hành vi của thư viện**.

Một redirect từ origin tin cậy đến origin không tin cậy có thể làm lộ credentials nếu code tự phát lại toàn bộ headers. Đặc biệt nguy hiểm với HTTP clients tự viết kiểu:

~~~text
Gửi request mới tới Location
  + copy nguyên tất cả headers
  + copy nguyên body
~~~

Việc chuyển tiếp headers và body phải xét **origin, method, loại credential, chính sách client và quyền của dữ liệu**.

### 11.2. Cookies được chọn theo URL đích

Browser xử lý cookies cho request tiếp theo dựa trên URL đích và các quy tắc cookie: Domain, Path, Secure, SameSite, v.v. Redirect không có nghĩa mọi cookie từ origin cũ tự được gửi đến origin mới.

Nếu Location chuyển sang một host khác, cookie host-only của host cũ thường không được gửi cho host mới. Nếu redirect từ HTTPS xuống HTTP, cookie **Secure** không được gửi qua kết nối không an toàn theo quy tắc cookie/browser.

### 11.3. CORS và redirect trên browser

Khi JavaScript dùng **fetch()** với request cross-origin, browser vẫn áp dụng cơ chế CORS và Fetch redirect policy. Việc response chứa Location không có nghĩa code JavaScript có thể tự do đọc nội dung từ bất kỳ origin đích nào.

Một redirect có thể dẫn đến request mới, preflight trong các tình huống tương ứng hoặc bị chặn theo chính sách. Phải kiểm tra **Origin**, các CORS response headers, redirect mode và URL đích; không chỉ xem status 302 ở server.

### 11.4. Referrer và dữ liệu trong URL

URL thường xuất hiện trong lịch sử, log và có thể ảnh hưởng header **Referer** theo **Referrer-Policy**. Dữ liệu nhạy cảm đặt trong query có thể bị lộ theo các đường khác nhau, kể cả khi request dùng HTTPS.

Không đưa access token, password hay dữ liệu bí mật vào query hoặc Location nếu có phương án xác thực phù hợp hơn. **Percent-encoding không bảo mật dữ liệu**; nó chỉ biểu diễn byte trong URI.

## 12. Những rủi ro bảo mật liên quan Location

### 12.1. Open redirect

Một endpoint thiết kế:

~~~text
GET /login?next=<url>
~~~

có thể dùng tham số **next** để quyết định Location sau khi đăng nhập. Nếu backend chấp nhận mọi URL ngoài, nó có thể chuyển người dùng tới một website không mong muốn mà vẫn mang domain tin cậy trong URL ban đầu.

Chính sách phòng tránh:

- Ưu tiên redirect tới **đường dẫn nội bộ** được kiểm tra.
- Nếu phải cho phép absolute URL, kiểm tra **scheme, host, port và URL đích** theo allowlist.
- Parse/resolve URI trước khi kiểm tra; không chỉ xét chuỗi có chứa tên miền tin cậy.
- Không cho phép redirect sang scheme nguy hiểm hoặc không được hỗ trợ.
- Xác thực lại các bước trung gian khi client/server tự theo một redirect chain.

Ví dụ về bẫy parser:

~~~text
https://trusted.example@other.example/path
~~~

**Host thực là other.example**, còn phần trước dấu **@** là userinfo. Kiểm tra kiểu **startsWith("https://trusted.example")** không đủ.

### 12.2. SSRF nếu backend tự theo Location

Một backend nhận URL từ người dùng rồi dùng HTTP client fetch tài nguyên có thể gặp redirect tới địa chỉ nội bộ:

~~~text
URL ban đầu: https://public.example.net/feed
Location:    http://internal-service.local/admin
~~~

Nếu backend tự động follow mà không tái kiểm tra đích, request có thể truy cập vùng mạng ngoài chính sách (**SSRF**).

Để phòng tránh, cần xác thực **mỗi URL sau redirect**, scheme/host/port và địa chỉ kết nối theo chính sách, đồng thời giới hạn thời gian/số hops. Không chỉ kiểm tra URL đầu rồi cho phép mọi Location về sau.

### 12.3. Header injection và Location không hợp lệ

Không ghép giá trị user input chưa kiểm tra vào header Location bằng phép nối thô. Ký tự xuống dòng hoặc những chuỗi không phải URI reference hợp lệ có thể gây lỗi header hoặc hành vi ngoài dự kiến nếu các tầng xử lý không an toàn.

Hãy dùng API tạo HTTP headers/URI của framework, kiểm tra target và encode theo đúng thành phần. Việc framework chống chèn ký tự xuống dòng không thay thế **kiểm tra open redirect**.

### 12.4. Chuyển hướng đến scheme lạ

~~~text
Location: javascript:...
Location: file:...
Location: data:...
~~~

Các scheme này không phải HTTP(S) bình thường. Browser và HTTP clients có thể từ chối hoặc xử lý khác nhau; client/server không nên chấp nhận chúng nếu ứng dụng chỉ cho phép HTTP(S). Không có giả định “mọi Location đều là HTTPS”.

### 12.5. Fragment inheritance có thể có ý nghĩa bảo mật

Vì fragment có thể được user agent kế thừa khi Location của 3xx không có fragment, client có thể giữ một fragment đang chứa trạng thái điều hướng hoặc dữ liệu của ứng dụng khi chuyển đến trang khác. Fragment không tự được gửi trong HTTP request target, nhưng JavaScript ở trang đích có thể đọc fragment.

**Không lưu bí mật trong fragment với giả định rằng nó không bao giờ rời khỏi client**. Cần thiết kế redirect, ứng dụng đích và lưu trữ token theo mô hình bảo mật phù hợp.

## 13. Java: giải Location và kiểm soát tự động theo redirect

**java.net.URI** giúp parse/resolve URI reference; **java.net.http.HttpClient** có chính sách follow redirect. Cần phân biệt hai việc:

1. **URI.resolve()** giải một reference về mặt cú pháp.
2. **HttpClient** có thể tạo request mới nếu chính sách redirect cho phép, kèm các quy tắc về method, credentials, connection và body.

### 13.1. Resolve relative Location bằng URI

~~~java
import java.net.URI;

public class LocationResolutionDemo {
    public static void main(String[] args) {
        URI requestUri = URI.create(
            "https://api.example.com/v1/orders/42?view=full"
        );

        URI absolutePath = requestUri.resolve("/v2/orders/42");
        URI sibling = requestUri.resolve("43");
        URI parentRelative = requestUri.resolve("../43");
        URI newHost = requestUri.resolve("//cdn.example.net/items/42");

        System.out.println(absolutePath);
        // https://api.example.com/v2/orders/42

        System.out.println(sibling);
        // https://api.example.com/v1/orders/43

        System.out.println(parentRelative);
        // https://api.example.com/v1/43

        System.out.println(newHost);
        // https://cdn.example.net/items/42
    }
}
~~~

Đây chỉ là các phép xử lý **URI trong bộ nhớ**, không kết nối mạng. Với các trường hợp biên của relative resolution như **reference chỉ chứa query**, cần kiểm tra hành vi thư viện cụ thể so với RFC 3986/WHATWG URL nếu đòi hỏi khả năng tương thích tuyệt đối giữa nhiều client.

### 13.2. Không tự động follow: quan sát status và Location

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectRedirectDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old")
            )
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI next = request.uri().resolve(location);
                System.out.println("Next URI: " + next);
            });
    }
}
~~~

Đoạn code **sẽ gọi mạng nếu được chạy**. **docs.example.com** là hostname minh họa; không nên giả định URL này tồn tại hay trả 3xx. Chế độ **Redirect.NEVER** cho phép quan sát response trực tiếp thay vì để client tự theo chuỗi redirect.

**Lưu ý:** Bất kỳ URI vừa được resolve từ Location đều phải được **kiểm tra theo chính sách** trước khi tự tạo request khác, nhất là nếu nó xuất phát từ một server không được kiểm soát.

### 13.3. Tự động follow redirect

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class AutomaticRedirectDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://docs.example.com/old")
            )
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URI: " + response.uri());

        response.previousResponse().ifPresent(previous -> {
            System.out.println("Previous status: "
                + previous.statusCode());
            System.out.println("Previous URI: " + previous.uri());
        });
    }
}
~~~

Trong Java HttpClient:

- **Redirect.NEVER** không tự động theo redirect.
- **Redirect.NORMAL** cho phép theo redirect theo chính sách thư viện, **không** tự theo chuyển hướng từ HTTPS xuống HTTP.
- **Redirect.ALWAYS** cho phép chính sách rộng hơn, nhưng không có nghĩa bỏ qua mọi ràng buộc giao thức hoặc bảo mật.
- **response.uri()** là URI của response nhận được; khi client đã theo redirect, có thể là URI cuối.
- **previousResponse()** giúp quan sát các response trước đó trong chuỗi nếu thư viện thực sự đã theo redirect.

Không tự suy rằng Java HttpClient sẽ chuyển mọi POST thành GET hoặc sẽ phát lại mọi body stream. Nếu sử dụng POST/PUT/PATCH, hãy tham chiếu hành vi cụ thể của Java version/client và thử nghiệm với API thật.

### 13.4. Tự follow redirect thủ công cần những kiểm tra gì?

Một implementation thủ công **không nên chỉ** làm:

~~~java
URI next = currentUri.resolve(locationHeader);
// Rồi gọi tiếp next và copy tất cả headers/body!
~~~

Trước khi gửi request mới:

1. Xác nhận status có ngữ nghĩa redirect cần theo.
2. Kiểm tra Location hợp lệ và resolve theo URI gốc đúng.
3. Kiểm tra scheme được phép (thường chỉ **http/https**) và giới hạn origin/host/port.
4. Với backend fetch URL bên ngoài, kiểm tra cả đích kết nối và mọi hop để phòng SSRF.
5. Chọn method/body theo đúng status và khả năng replay.
6. Không copy credentials sang origin mới khi không được phép.
7. Giới hạn số redirect, tổng thời gian, kích thước response và phát hiện vòng lặp.

**Không tự xây một HTTP redirect engine trong production chỉ để thay một setting của thư viện**, trừ khi thực sự cần chính sách đặc thù và đã kiểm thử đầy đủ.

## 14. Spring MVC: tạo Location đúng status và đúng URI

Trong Spring MVC, **ResponseEntity** giúp tạo status và header Location rõ ràng.

### 14.1. 301 Moved Permanently cho tài liệu cũ

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DocumentRedirectController {
    @GetMapping("/old-guide")
    public ResponseEntity<Void> oldGuide() {
        return ResponseEntity
            .status(HttpStatus.MOVED_PERMANENTLY)
            .location(URI.create("/guides/http"))
            .build();
    }
}
~~~

Client nhận response tương tự:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /guides/http
~~~

Đây là **relative Location bắt đầu bằng /**, được client resolve trên origin của request public. Tránh hard-code hostname nội bộ nếu ứng dụng được đặt sau gateway.

### 14.2. POST → 303 See Other

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutRedirectController {
    @PostMapping("/checkout")
    public ResponseEntity<Void> checkout() {
        // Giả sử đơn hàng đã được xử lý thành công trong ứng dụng.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/orders/123/receipt"))
            .build();
    }
}
~~~

**Đây là ví dụ tạo response**, không phải hệ thống thanh toán thật. Request POST thực tế phải có validation, authorization, logic giao dịch và xử lý lỗi.

### 14.3. 201 Created thay vì redirect

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderCreationController {
    @PostMapping("/orders")
    public ResponseEntity<Map<String, Object>> createOrder() {
        // Giả sử ứng dụng đã tạo đơn hàng có ID 123.
        return ResponseEntity
            .created(URI.create("/orders/123"))
            .body(Map.of("id", 123, "status", "new"));
    }
}
~~~

**ResponseEntity.created(...)** tạo response **201 Created** với Location. Không nên thay nó bằng một 303 chỉ vì cả hai đều có trường Location: ngữ nghĩa tạo tài nguyên và ngữ nghĩa redirect là khác nhau.

### 14.4. Khi Location cần chứa public hostname

Nếu ứng dụng sinh callback, link trong email hoặc link đến host khác, có thể cần absolute URI. Cần xây từ **public base URL đã được cấu hình/cho phép**, không lấy Host/X-Forwarded-Host không tin cậy hoặc scheme nội bộ.

~~~java
import java.net.URI;

URI publicBase = URI.create("https://api.example.com/v1/");
URI result = publicBase.resolve("orders/123");

System.out.println(result);
// https://api.example.com/v1/orders/123
~~~

**Dấu slash cuối của base** quan trọng. Nếu base là **https://api.example.com/v1** (không có slash cuối), resolve một relative path có thể thay phân đoạn **v1** thay vì thêm vào bên dưới nó.

## 15. Quan sát redirect bằng curl và HTTP logs

Để kiểm tra một redirect, cần phân biệt:

- **Response đầu tiên** server trả.
- **Có hay không việc client theo redirect**.
- **Request mới** có method, URL, query và headers nào.
- **Response cuối cùng** sau chuỗi redirect.

### 15.1. Xem response đầu tiên

~~~bash
curl -v 'https://example.com/old'
~~~

Theo mặc định, curl không tự động theo mọi redirect chỉ vì nhận một Location. **-v** giúp quan sát request/response và các chi tiết kết nối; output có thể cho thấy status 3xx và Location nếu server trả.

Không giả định **example.com/old** thực sự trả redirect; địa chỉ là minh họa. Hãy thử trên API/domain bạn quản lý hoặc môi trường test.

### 15.2. Cho curl theo redirect

~~~bash
curl -L -v --max-redirs 5 'https://example.com/old'
~~~

Các tham số chính:

| Tùy chọn | Công dụng |
|---|---|
| **-L** / **--location** | Theo chuyển hướng theo chính sách curl |
| **-v** / **--verbose** | Hiển thị thông tin kết nối và HTTP request/response |
| **--max-redirs 5** | Giới hạn số chuyển hướng được theo |
| **-I** | Chỉ yêu cầu headers, thường bằng HTTP HEAD |
| **-i** | Hiển thị response headers cùng output |

**-I không đồng nghĩa GET rồi bỏ body.** Nó có thể tạo HEAD request và server có thể xử lý HEAD khác với GET. Khi debug redirect của GET hoặc POST, đừng dùng kết quả HEAD như bằng chứng duy nhất.

### 15.3. Cẩn thận với POST và curl -L

~~~bash
curl -v -H 'Content-Type: application/json' \
  --data '{"sku":"BK-42"}' \
  'https://example.com/checkout'
~~~

Câu lệnh ở trên là ví dụ cú pháp curl trong shell hỗ trợ dấu **\** để xuống dòng. Khi thêm **-L**, hành vi redirect của curl với POST phụ thuộc status và các tùy chọn đặc thù của curl, không nên suy từ việc câu lệnh có **--data** rằng mọi request sau redirect đều là POST.

Đặc biệt, đừng dùng **-X POST** chỉ để “ép POST” khi đang khám phá hành vi redirect: ép method bằng **-X** có thể dẫn tới kết quả khó hiểu nếu các tùy chọn khác mong chờ chuyển thành GET ở một chặng. Hãy đọc request line tại từng hop.

Trên Windows PowerShell, có thể gọi **curl.exe** để tránh nhầm với alias của shell.

### 15.4. Ví dụ trace minh họa

~~~text
Request 1:
  GET https://docs.example.com/old
Response 1:
  301 Moved Permanently
  Location: /guides/http

Request 2:
  GET https://docs.example.com/guides/http
Response 2:
  302 Found
  Location: https://cdn.example.net/http-guide

Request 3:
  GET https://cdn.example.net/http-guide
Response 3:
  200 OK
  Content-Type: text/html
~~~

Từ trace này có thể kết luận:

1. Có **hai response redirect** và **một response cuối 200**.
2. Request thứ hai giữ nguyên origin, request thứ ba chuyển origin.
3. Location đầu là **path-absolute reference**; Location thứ hai là **absolute URI**.
4. Browser/API client chỉ hoàn thành chuỗi trên nếu chính sách cho phép theo cả hai redirect.
5. Không thể kết luận response 200 có body cụ thể, cacheable hay chứa dữ liệu nào nếu chưa quan sát headers/body của nó.

### 15.5. Log nên ghi gì?

Một trace kỹ thuật hữu ích:

~~~text
requestId     = 8d71...
hop           = 1
requestMethod = GET
requestUrl    = https://docs.example.com/old
status        = 301
location      = /guides/http
resolvedUrl   = https://docs.example.com/guides/http
~~~

Với chuỗi nhiều hops, ghi thêm status, duration và URL sau resolution ở từng hop. **Không ghi nguyên Authorization, Cookie, token hoặc query bí mật** vào log không được kiểm soát.

## 16. Những lỗi thường gặp khi diễn giải Location

| Triệu chứng | Cách hiểu sai | Cách kiểm tra đúng |
|---|---|---|
| Nhận 301 nhưng vẫn ở URL cũ | “Server không redirect” | Client có bật follow redirect không? Có Location hợp lệ không? |
| Location là **/new** | “Đây là URL nội bộ của backend” | Resolve theo **request target URI của client**, không theo upstream URL |
| Location là **new** | “Giống /new” | Kiểm tra thư mục base và slash cuối |
| Location **?page=2** | “Giữ nguyên mọi query parameter cũ” | Query mới thường **thay** query cũ trong resolution |
| Location **//cdn.example.net/a** | “Path có hai slash” | Đây là network-path reference, thay authority |
| POST nhận 302 rồi GET ở đích | “Client sai giao thức” | 301/302 có tương thích lịch sử cho phép chuyển POST→GET |
| POST nhận 307 rồi không theo được | “307 buộc mọi client phải replay body” | Client có thể từ chối hoặc không thể phát lại body stream |
| 304 Not Modified | “Phải lấy Location để đến URL mới” | 304 là cache validation, không phải chuyển target |
| 201 có Location | “Trình duyệt phải tự chuyển trang” | 201 báo tạo tài nguyên, không phải redirect |
| Redirect loop | “URL không tồn tại” | Kiểm tra chuỗi Location, scheme/host, proxy TLS và canonical route |
| HTTPS chuyển sang HTTP | “Chỉ thay chuỗi URL” | Đây có thể là downgrade; xét chính sách bảo mật |
| Response Location trỏ **orders-service:8080** | “Client phải dùng hostname Docker” | URL nội bộ bị lộ; cần public base URL hoặc prefix đúng |
| Fragment cũ còn sau redirect | “Server đã nhìn thấy fragment” | User agent có thể kế thừa fragment khi Location không chứa fragment |
| Browser báo CORS sau redirect | “CORS là một loại status 3xx” | CORS là chính sách Fetch/browser đối với origin/request/response |
| Redirect cached dù đã sửa server | “Server vẫn trả Location cũ” | Kiểm tra cache 301/308 ở browser/proxy/CDN |

### Quy trình chẩn đoán ngắn

1. **Đọc status gốc:** xác nhận 301, 302, 303, 307, 308 hay 304/201.
2. **Đọc chính xác Location:** absolute URI, /path, path, ?query, #fragment hay //authority?
3. **Resolve theo request target URI công khai** của request tạo response, không theo upstream backend.
4. **Dự đoán method/body** của request tiếp theo từ status và client policy.
5. **Kiểm tra origin/scheme/port** có thay đổi; từ đó xét credentials, cookies, TLS, CORS và SSRF.
6. **Theo từng hop** đến khi gặp response không tiếp tục redirect, lỗi, vòng lặp hoặc đạt giới hạn.
7. **Kiểm tra cache và proxy** nếu behavior không giống server hiện tại.
8. **Đọc response cuối cùng** gồm status, headers và body, không xem response 3xx là kết quả nghiệp vụ cuối.

## 17. Bài tập thực hành có đáp án

### Bài 1 — Đọc response redirect đơn giản

Client gọi **GET https://docs.example.com/old** và nhận:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
~~~

Nếu client theo redirect, URI đích là gì?

**Đáp án:** **https://docs.example.com/new**. Location là path bắt đầu bằng **/**, được resolve theo origin của target URI gốc. Client có thể tạo request GET mới tới **/new**.

### Bài 2 — 3xx không luôn đồng nghĩa redirect

Client gửi conditional GET và nhận **304 Not Modified**. Có nên xem 304 là lệnh điều hướng tới URI khác không?

**Đáp án:** **Không.** 304 phục vụ cache validation; nó không phải redirect tới một URI mới. Không viết logic “mọi 3xx đều phải follow Location”.

### Bài 3 — Location tuyệt đối và tương đối

Cho request URI **https://example.com/a/b**. Phân biệt:

~~~text
Location: /c
Location: c
~~~

**Đáp án:** **/c** là path từ root, tạo **https://example.com/c**; **c** là relative path, thay segment cuối **b**, tạo **https://example.com/a/c**.

### Bài 4 — Dấu slash cuối base

Với **Location: next**, hãy resolve theo:

~~~text
A. https://example.com/docs
B. https://example.com/docs/
~~~

**Đáp án:** A → **https://example.com/next**; B → **https://example.com/docs/next**. Relative reference phụ thuộc dấu slash cuối.

### Bài 5 — ../43 không phải 43

Base URI là **https://api.example.com/v1/orders/42**. Location **../43** dẫn đến đâu?

**Đáp án:** **https://api.example.com/v1/43**, không phải **/v1/orders/43**. Để đến một sibling trong thư mục **/v1/orders/**, dùng relative reference **43** trong ví dụ này.

### Bài 6 — Query-only Location

Client gọi **https://api.example.com/search?q=http&page=1**. Server trả **Location: ?page=2**. URL đích là gì?

**Đáp án:** **https://api.example.com/search?page=2**. Query của reference thay query gốc; **q=http** không tự được giữ lại.

### Bài 7 — Scheme-relative Location

Client gọi URL **https://shop.example.com/a** rồi nhận **Location: //cdn.example.net/b**. URI đích có scheme và host nào?

**Đáp án:** **https://cdn.example.net/b**. Scheme **https** được kế thừa từ base; authority/host đổi thành **cdn.example.net**.

### Bài 8 — Fragment kế thừa

Browser mở **https://docs.example.com/old#setup**. Server trả **301 Location: /new**. URL sau redirect phía browser là gì?

**Đáp án:** **https://docs.example.com/new#setup**, theo quy tắc kế thừa fragment khi Location của 3xx không có fragment. HTTP request target mới vẫn là **/new**.

### Bài 9 — Fragment mới ghi đè fragment cũ

Giữ URL ban đầu ở Bài 8, nhưng response trả **Location: /new#overview**. Browser dùng fragment nào?

**Đáp án:** **overview**, vì Location có fragment tường minh. URL đích là **https://docs.example.com/new#overview**.

### Bài 10 — Fragment rỗng có khác thiếu fragment không?

So sánh **Location: /new** và **Location: /new#** khi URL ban đầu kết thúc bằng **#setup**.

**Đáp án:** **/new** không có fragment, nên quy tắc redirect có thể kế thừa **#setup**; **/new#** có fragment rỗng, vì vậy **không kế thừa** fragment trước đó.

### Bài 11 — Server có nhìn thấy fragment không?

Browser mở **https://example.com/old#install**, nhận 302, rồi cuối cùng hiển thị **https://example.com/new#install**. Có bằng chứng rằng server đã đọc được **install** không?

**Đáp án:** **Không.** Fragment không được tự động gửi trong HTTP request target; browser có thể kế thừa fragment theo ngữ nghĩa 3xx.

### Bài 12 — 301 và 308 cho POST

Một client gửi POST có body, server muốn chuyển endpoint lâu dài và cần client **không đổi method** khi theo redirect. 301 hay 308 phù hợp hơn?

**Đáp án:** **308 Permanent Redirect**, vì status này bảo toàn method khi redirect. Với 301, một số user agent có thể chuyển POST thành GET vì tương thích lịch sử. Còn phải kiểm tra khả năng phát lại body và tính an toàn của thao tác.

### Bài 13 — 302 và 307 cho PUT

Một API nhận PUT và muốn redirect tạm thời trong khi giữ method. 302 hay 307 phù hợp hơn?

**Đáp án:** **307 Temporary Redirect**. Nó chỉ đích tạm thời mà không cho phép tự đổi method do redirect. Việc client có thể gửi lại body vẫn cần được xem xét.

### Bài 14 — POST/Redirect/GET

Sau khi nhận POST tạo đơn hàng thành công, server muốn browser gửi GET để xem biên nhận. Loại response chuyển hướng nào diễn đạt rõ ý định?

**Đáp án:** **303 See Other** kèm Location trỏ đến URI của biên nhận. Client theo redirect thường thực hiện retrieval request, giúp tách thao tác ghi và thao tác xem.

### Bài 15 — 201 Created khác 303

~~~http
HTTP/1.1 201 Created
Location: /orders/123
~~~

Client có phải coi đây là redirect và tự gửi GET tới **/orders/123** không?

**Đáp án:** **Không.** 201 thông báo tạo tài nguyên; Location nhận diện tài nguyên chính vừa tạo, không tự biến response thành 3xx. Client có thể lựa chọn GET riêng.

### Bài 16 — Content-Location

Một response 200 có **Content-Location: /orders/123?view=summary**. Nó có giống **302 Location: ...** không?

**Đáp án:** **Không.** Content-Location liên quan URI của representation trong response theo HTTP semantics; không phải một yêu cầu chuyển hướng.

### Bài 17 — Redirect nhiều bước

Chuỗi nhận được: **301** từ **/old** tới **/new**, sau đó **302** từ **/new** tới **https://cdn.example.net/page**, sau đó **200 OK**. Nếu theo đủ chuỗi, có bao nhiêu request?

**Đáp án:** **Ba request HTTP** (nếu không xét các request phụ khác): một tới **/old**, một tới **/new**, một tới URI trên CDN. Hai response đầu là redirect, response cuối là 200.

### Bài 18 — Redirect sang origin khác và Authorization

Client có header **Authorization: Bearer ...** khi gọi **api.example.com**, sau đó nhận Location sang **other.example.net**. Có nên tự sao chép nguyên header Authorization sang đích mới không?

**Đáp án:** **Không.** Redirect cross-origin phải tuân theo chính sách credentials của client. Tự copy có thể làm lộ token sang host không tin cậy.

### Bài 19 — HTTPS xuống HTTP

Client đang ở **https://api.example.com/account** và nhận **Location: http://api.example.com/account**. Rủi ro là gì?

**Đáp án:** Đây là chuyển sang kết nối không được TLS bảo vệ nếu client theo, có thể bị chính sách client ngăn và có rủi ro downgrade. Với API yêu cầu HTTPS, nên từ chối hoặc xử lý đúng chính sách.

### Bài 20 — Cache redirect

Server từng trả **308** cho **/old → /new**. Đã sửa server nhưng browser vẫn đi thẳng sang **/new**. Nên kiểm tra điều gì?

**Đáp án:** Khả năng redirect đã được **cache** ở browser, proxy hoặc CDN theo chính sách HTTP. Cần quan sát cache headers, thời gian freshness và request thực tế; không chỉ kiểm tra code mới của server.

### Bài 21 — Location từ proxy nội bộ

Client gọi **https://api.example.com/v1/orders/42**, backend trả **Location: /orders/43**. URL client resolve thành gì và vấn đề có thể là gì?

**Đáp án:** **https://api.example.com/orders/43**. Nếu public gateway chỉ công bố API dưới **/v1**, redirect có thể thiếu prefix và trả 404. Client không dùng upstream URL làm base.

### Bài 22 — Multiple Location fields

Response gửi hai field:

~~~http
HTTP/1.1 302 Found
Location: /a
Location: /b
~~~

Client có một quy tắc chuẩn “chọn URL cuối” không?

**Đáp án:** **Không.** Location có giá trị một URI reference, không phải danh sách các đích tùy ý. Response nhiều giá trị mâu thuẫn là không đúng cách thiết kế; hành vi client có thể khác nhau và phải sửa ở server/proxy.

### Bài 23 — Open redirect và userinfo

Một backend muốn giới hạn Location vào host **trusted.example**, nhưng chỉ kiểm tra chuỗi URL bắt đầu bằng **https://trusted.example**. URI **https://trusted.example@other.example/a** có an toàn theo kiểm tra đó không?

**Đáp án:** **Không.** Host thực là **other.example**; phần **trusted.example** trước dấu @ là userinfo. Phải parse URI, kiểm tra host/scheme/port thực và allowlist đích.

### Bài 24 — SSRF qua redirect

Backend cho phép fetch URL public, nhưng response redirect sang URL trong mạng nội bộ. Kiểm tra URL đầu tiên đã đủ chưa?

**Đáp án:** **Chưa.** Cần kiểm tra **mỗi hop sau redirect** và địa chỉ kết nối theo chính sách; nếu không, cơ chế tự follow có thể dẫn đến SSRF.

### Bài 25 — Java HttpClient Redirect.NEVER

Với **HttpClient.Redirect.NEVER**, một GET nhận 302 có Location. Thư viện có tự gửi GET tới Location không?

**Đáp án:** **Không**, khi dùng chính sách NEVER. Ứng dụng nhận response 302 và có thể đọc Location; nếu muốn theo, phải áp dụng chính sách của mình và tạo request mới.

### Bài 26 — CORS và redirect

Browser fetch tới API cross-origin nhận 302 sang origin khác. Có thể kết luận chỉ cần status 302 và Location hợp lệ là JavaScript được đọc response cuối không?

**Đáp án:** **Không.** Browser còn áp dụng redirect mode, CORS và các chính sách liên quan. Một redirect hợp lệ theo HTTP vẫn có thể bị Fetch/browser từ chối hoặc không cho code đọc response.

### Bài 27 — curl -I

Vì sao **curl -I** không phải phép thử chắc chắn cho hành vi redirect của GET hoặc POST?

**Đáp án:** **-I** thường tạo HTTP HEAD; server có thể xử lý HEAD khác GET/POST, còn chính sách redirect theo method có thể khác. Cần kiểm tra method và request line thật của từng hop.

### Bài 28 — Vòng lặp HTTPS ở proxy

Browser đã gọi HTTPS, nhưng gateway chuyển HTTP tới backend. Backend liên tục redirect sang cùng URL HTTPS. Giải thích lỗi.

**Đáp án:** Backend không nhận biết đúng scheme public, luôn cho rằng client dùng HTTP rồi trả redirect dù browser đã gọi HTTPS. Cần cấu hình điểm thực thi HTTPS redirect và forwarded metadata từ proxy đáng tin cậy.

### Bài 29 — Status và Location cùng quan trọng

Một server trả **201 Created** có Location, một server khác trả **303 See Other** có cùng Location. Vì sao HTTP client không được xử lý giống hệt?

**Đáp án:** 201 là kết quả tạo tài nguyên và không yêu cầu follow; 303 yêu cầu xem xét retrieval request tới URI khác. **Status quyết định ngữ nghĩa**, Location chỉ định URI liên quan.

### Bài 30 — Lựa chọn nguyên tắc thiết kế

API cần chuyển một GET từ **/old-guide** sang **/new-guide** lâu dài và có URL path công khai cố định. Cần những điều kiện nào để một 308 phù hợp?

**Đáp án:** Server nên trả **308 Permanent Redirect** với Location URI reference hợp lệ, trỏ đến **/new-guide** hoặc public URL đã kiểm tra; bảo đảm route đích tồn tại, không tạo vòng lặp, xử lý query/fragment đúng, chọn cache policy thích hợp và cân nhắc client có theo redirect hay không. Nếu chỉ redirect GET đơn giản, 301 cũng có thể phù hợp; **308 đặc biệt bảo đảm không đổi method**.

## 18. Tổng kết

~~~text
HTTP request A
    |
    v
Response 3xx (loại redirect phù hợp)
    |
    +-- Status: 301 / 302 / 303 / 307 / 308
    |
    +-- Location: URI reference
    |       |
    |       +-- Absolute URI: https://other.example/new
    |       +-- Root path:    /new
    |       +-- Relative:     ../new
    |       +-- Query:        ?page=2
    |       +-- Fragment:     #intro
    |
    v
Client resolve Location dựa trên request target URI
    |
    v
Kiểm tra redirect policy, scheme, origin, credentials,
method/body, cache và giới hạn số lần chuyển hướng
    |
    v
HTTP request B (nếu client chấp nhận theo)
    |
    v
HTTP response B (có thể 3xx tiếp, hoặc 2xx/4xx/5xx)
~~~

**Location là một URI reference**, không nhất thiết là URL tuyệt đối. Với redirect, client phải resolve nó theo **target URI của request đã nhận response**, không đơn giản nối chuỗi với URL cũ hay upstream URL nội bộ. Một Location bắt đầu bằng **/** khác một relative path không có slash; **?query** có thể thay query cũ; fragment có thể được ghi đè hoặc kế thừa theo quy tắc 3xx.

**Status quyết định ý nghĩa của thao tác chuyển hướng.** 301/302 có tương thích lịch sử với POST→GET; 303 chỉ một tài nguyên khác để xem; 307/308 bảo đảm giữ method khi theo. **304** phục vụ cache validation, còn **201 Created + Location** không phải redirect.

Khi triển khai HTTP client-server, hãy luôn kiểm tra **redirect chain thực tế**, gồm từng status, Location, method, headers, body, scheme/host/port, cache và proxy. Không copy credentials sang origin lạ, không tin Host/Forwarded từ nguồn không xác thực và không tự theo URL ngoài chính sách. Những nguyên tắc đó giúp redirect chính xác, tránh vòng lặp, không lộ địa chỉ nội bộ và bảo vệ dữ liệu.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): nhóm 3xx, từng status 300–308, trường **Location**, **Content-Location**, redirect method và fragment inheritance.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI reference, resolution và cách giải path/query/fragment.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache redirect, freshness và Vary.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target và cấu trúc thông điệp HTTP/1.1.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-header và ngữ nghĩa HTTP/2.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): thông tin scheme/host qua reverse proxy.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): cách parse và resolve URL trong môi trường web.
- [Fetch Standard](https://fetch.spec.whatwg.org/): redirect handling và chính sách Fetch/browser.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parse và resolve URI references.
- [Java SE API — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): các chính sách theo redirect.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): tạo status, Location và response trong Spring MVC.
- [curl manual](https://curl.se/docs/manpage.html): các tùy chọn **--location**, **--max-redirs**, **--verbose**.





