# 301 và 302: lưu ý về phương thức sau khi chuyển hướng

Một ứng dụng gửi yêu cầu tạo đơn hàng:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 25

{"sku":"BOOK-42","qty":1}
~~~

Server trả:

~~~http
HTTP/1.1 302 Found
Location: /orders/new
Content-Length: 0
~~~

Theo bạn, request tiếp theo sẽ là **POST /orders/new** với JSON cũ hay **GET /orders/new** không có body?

**Không thể trả lời chỉ bằng việc thấy 302.** HTTP cho phép user agent thay **POST thành GET** khi tự động theo **301 Moved Permanently** hoặc **302 Found**, để tương thích với hành vi lịch sử của nhiều trình duyệt. Nhưng đây là một **quyền được phép**, không phải yêu cầu “mọi client luôn phải đổi POST thành GET”. Một client khác có thể giữ POST, dừng ở response 302, hoặc từ chối theo redirect theo chính sách. Chính sự không đồng nhất đó khiến 301/302 cần được sử dụng cẩn trọng với các API có body và side effect.

Trong chương **Chuyển hướng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, bài học này đi sâu vào **301 và 302: lưu ý về phương thức sau khi chuyển hướng**. Chủ đề gắn với toàn bộ hành trình HTTP request-response: URL đích, HTTP method, status, field Location, headers, body, phiên bản giao thức, kết nối, redirect, cache và cách các client-server thực hiện đúng ngữ nghĩa.

**Sau bài học, bạn có thể:**

- Đọc chính xác ý nghĩa **301** so với **302** mà không nhầm “lâu dài/tạm thời” với “giữ/chuyển method”.
- Giải thích vì sao **POST → GET có thể xảy ra** khi theo 301/302, và vì sao không được giả định nó luôn xảy ra.
- Nêu rõ khi chuyển POST → GET thì **request body và các field mô tả content** không thể được sao chép như cũ.
- Lựa chọn **303** khi cần xem kết quả sau POST, **307/308** khi cần giữ method, thay vì lạm dụng 301/302.
- Phân biệt request redirect với **retry**, replay body, idempotency và xử lý tạo trùng.
- Kiểm tra behavior bằng **curl**, Java **HttpClient**, browser **fetch()** và ví dụ server **Spring MVC**.
- Dự đoán tác động tới **Location, cache, reverse proxy, Authorization, cookies, CORS và TLS**.
- Gỡ lỗi bằng cách theo dõi **method của từng hop**, không chỉ status và URL cuối.

## 1. Redirect gồm nhiều request-response, không phải một request được sửa tại chỗ

Ví dụ điều hướng tài liệu:

~~~text
Client                              Server
  |                                    |
  | GET /old                           |
  |----------------------------------->|
  |                                    |
  | 301 Location: /new                 |
  |<-----------------------------------|
  |                                    |
  | (Client quyết định theo redirect)  |
  |                                    |
  | GET /new                           |
  |----------------------------------->|
  |                                    |
  | 200 OK + response body             |
  |<-----------------------------------|
~~~

Có **hai request** và **hai response**. Response 301 là kết quả hoàn chỉnh cho request đầu. Nó có thể được cache hoặc chuyển về cho ứng dụng để tự xử lý. Chỉ khi client quyết định theo Location thì một request khác mới được tạo.

Điều cần ghi lại khi phân tích:

| Phần tử | Request/response đầu | Request/response tiếp theo |
|---|---|---|
| Target URI | **/old** | Được xác định bằng **Location** và base URI |
| Method | GET/POST/PUT/... do client chọn | Theo **redirect status và chính sách user agent** |
| Body | Có thể rỗng hoặc có nội dung | Có thể bị bỏ, giữ hoặc không thể phát lại |
| Headers | Host, Content-Type, Authorization, Cookie,... | Phải được chọn lại đúng theo URI và method mới |
| Connection | Kết nối đến origin ban đầu | Có thể cùng hoặc khác origin, TLS, HTTP version |
| Response status | 301 hoặc 302 | Có thể 2xx, 3xx, 4xx, 5xx; **không bảo đảm 200** |

### Không phải client nào cũng tự theo redirect

HTTP client có thể có chế độ **NEVER**, **NORMAL**, **ALWAYS**, tùy thư viện; browser có thể dùng redirect mode khác nhau cho fetch. Một response 302 **không buộc mọi API client** lập tức tạo request mới. Nếu client dừng, ứng dụng sẽ đọc status 302 và Location thay vì tự nhận body từ URL đích.

## 2. 301 và 302 khác nhau ở đâu?

| Thuộc tính | **301 Moved Permanently** | **302 Found** |
|---|---|---|
| Quan hệ URI | Tài nguyên được chuyển tới URI mới theo ý nghĩa **lâu dài** | Tài nguyên có vị trí **tạm thời** ở URI khác |
| URI mà client nên xem là chính về sau | Có thể cập nhật liên kết sang URI mới | Tiếp tục dùng URI cũ cho những lần request sau |
| Location | URI reference trỏ đích lâu dài | URI reference trỏ đích tạm thời |
| POST qua redirect | User agent **có thể** đổi POST thành GET | User agent **có thể** đổi POST thành GET |
| Bảo đảm giữ method | **Không** | **Không** |
| Khả năng cache | Có thể cache theo HTTP, gồm trường hợp heuristic freshness phù hợp | Có thể cache nếu đáp ứng điều kiện, thường cần freshness tường minh |
| Trường hợp thường gặp | Đổi URL tài liệu hoặc canonical endpoint | Tạm chuyển đích cho chiến dịch, rollout, phiên bản thử nghiệm |

### 2.1. “Permanent” không tự quyết định method

Ví dụ:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /v2/orders
~~~

**301** cho biết sự thay đổi URI là lâu dài; nó **không** có nghĩa “POST cũ phải được gửi lại nguyên vẹn”. Cách tạo request tiếp theo còn theo ngữ nghĩa method conversion và hành vi client.

### 2.2. “Temporary” không tự đảm bảo POST được giữ

~~~http
HTTP/1.1 302 Found
Location: /temporary/orders
~~~

**302** cho biết URI đích tạm thời; nó **không** có nghĩa “request đang là POST thì sau redirect vẫn là POST”. Đây chính là nguồn gây bất ngờ khi developer dùng 302 để chuyển một thao tác ghi dữ liệu.

### 2.3. Lâu dài không đồng nghĩa không thể thay đổi

Một hệ thống có thể đổi quyết định sau khi đã trả 301, nhưng browser, client hoặc cache có thể ghi nhớ URI mới. Vì vậy, **đổi lại server config không bảo đảm mọi client sẽ tự quay về URI cũ**.

### 2.4. Tạm thời không đồng nghĩa chỉ tồn tại vài giây

302 có thể được dùng trong nhiều ngày của giai đoạn thử nghiệm nếu URI nguồn vẫn được coi là địa chỉ ổn định. Thời gian cache cụ thể còn phụ thuộc header như **Cache-Control** và quy tắc HTTP caching.

## 3. Vì sao có ngoại lệ POST → GET? Bối cảnh tương thích lịch sử

Trong lịch sử web, nhiều browser khi tự động theo **301/302** từ một POST đã chuyển sang **GET** ở URI mới. Behavior này phổ biến đến mức HTTP Semantics hiện nay **cho phép** một user agent thay POST thành GET cho các redirect 301/302 theo trường hợp tương thích.

Hãy xét luồng:

~~~http
POST /legacy-checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"cartId":"C-42"}
~~~

Server trả:

~~~http
HTTP/1.1 302 Found
Location: /checkout-result
Content-Length: 0
~~~

Một user agent theo redirect theo hướng **POST → GET** sẽ tạo:

~~~http
GET /checkout-result HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

Trong ví dụ trên:

- Request đầu **POST /legacy-checkout** có body JSON.
- Response **302** trả Location, không mang một lệnh bắt buộc phải giữ POST.
- User agent chọn **GET /checkout-result** theo hành vi được phép.
- **Body JSON không được gắn lại vào GET mới như thể đó vẫn là POST**.

Một client khác có thể dừng ở 302 hoặc chọn hành vi khác theo chính sách. Do đó, nếu server *đòi hỏi chắc chắn* method mới, 301/302 là lựa chọn thiếu rõ ràng.

### 3.1. 301 có cùng bẫy về method

~~~http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"item":"BK-42"}
~~~

Response:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /api/v2/orders
~~~

Ứng dụng mong đợi POST ở **/api/v2/orders**, nhưng user agent có thể gửi **GET /api/v2/orders**. Endpoint mới có thể trả **405 Method Not Allowed**, **404 Not Found**, hoặc GET collection thay vì tạo đơn hàng. Ngay cả khi redirect target đúng, **method sau redirect vẫn có thể sai so với hợp đồng nghiệp vụ**.

### 3.2. Không diễn giải “may” thành “must”

Ba câu sau khác nhau:

1. “Client **có thể** chuyển POST sang GET khi theo 301/302.” — đúng theo ngữ nghĩa HTTP.
2. “Client **phải** chuyển POST sang GET khi theo 301/302.” — sai; không có bảo đảm chung như vậy.
3. “Client **phải giữ** POST khi theo 301/302.” — cũng sai; 301/302 không bảo đảm giữ.

Nếu hệ thống cần hành vi có thể dự đoán, hãy thiết kế response bằng mã thể hiện rõ ý định: **303**, **307** hoặc **308**.

## 4. Khi method thay đổi, body và headers phải được xét lại

Một request mới là một HTTP message khác. Không thể tạo request kế tiếp bằng cách lấy nguyên request cũ, thay URL rồi sửa mỗi chữ **POST** thành **GET**.

### 4.1. Body có đi theo khi POST trở thành GET không?

Trong redirect POST → GET, body của request POST trước đó **không tiếp tục được gửi** như body của GET mới theo hành vi redirect đó.

~~~text
Request A
  POST /orders
  Content-Type: application/json
  Content-Length: 25
  Body: {"sku":"BOOK-42","qty":1}

Response A
  302 Location: /orders/42

Request B (nếu user agent đổi POST -> GET)
  GET /orders/42
  Body: không có body POST gốc
~~~

Do vậy, đích GET **không** nên đòi nội dung JSON POST cũ để thực hiện công việc của endpoint tạo đơn. Nếu server muốn client xem một resource đã tạo, cần resource đó có thể truy cập riêng; nếu muốn chuyển tiếp thao tác tạo đơn, dùng status giữ method và cân nhắc khả năng replay.

### 4.2. Các content-specific fields phải được sửa phù hợp

Khi redirect chuyển POST thành GET, những field mô tả content của POST trước đó **không nên bị copy nguyên** sang GET mới:

~~~http
Content-Type: application/json
Content-Length: 25
Content-Encoding: gzip
~~~

Ví dụ, gửi **GET** không body nhưng giữ **Content-Length: 25** sẽ tạo một thông điệp không nhất quán, có thể khiến server xử lý lỗi hoặc sinh vấn đề framing. Trường **Content-Type: application/json** của body cũ cũng không còn mô tả nội dung nào ở request mới.

**Phải để HTTP client xây lại thông điệp đúng với method/body mới**, thay vì tự sao chép headers mô tả content của POST.

### 4.3. Authorization, Cookie, Host không thể copy vô điều kiện

Nếu Location chuyển origin:

~~~text
POST https://api.example.com/orders
302 Location: https://other.example.net/orders/42
~~~

thì method có thể đổi, **và** hostname khác. Không được tùy tiện gửi tiếp:

~~~http
Authorization: Bearer <token>
Cookie: session=<value>
Host: api.example.com
~~~

đến URI **other.example.net**. Client phải chọn Host/authority của đích mới, quản lý credentials theo chính sách origin và cookie scope. Không gắn header bí mật của origin cũ vào mọi request sau redirect.

### 4.4. Những field khác cũng phải được xây đúng theo request đích

**Origin**, **Referer**, **Content-Length**, **Transfer-Encoding**, **Expect** hoặc **Content-Digest** (nếu có) không nên được copy một cách máy móc. Một số được client tính lại, một số phải bỏ hoặc chỉ tiếp tục khi phù hợp với method, body và origin mới.

Điểm cốt lõi không phải ghi nhớ từng header có hay không, mà là **một redirect tạo request mới với ngữ nghĩa độc lập**. Hãy dựa vào HTTP client đáng tin cậy và policy rõ ràng.

## 5. Dùng 303, 307 hoặc 308 khi cần ngữ nghĩa rõ hơn

Khi phát hiện 301/302 không mô tả đủ ý định về method, không phải lúc nào cũng cần “sửa client cho giữ POST”. HTTP có các mã chuyển hướng khác nhau để **server nói rõ điều nó muốn**.

| Mã | Độ bền URI | Cách dùng nổi bật | POST khi client theo |
|---|---|---|---|
| **301 Moved Permanently** | Lâu dài | Chuyển URL canonical lâu dài | **Có thể** đổi GET |
| **302 Found** | Tạm thời | Chuyển URL tạm thời | **Có thể** đổi GET |
| **303 See Other** | Chỉ một resource khác để xem | Xem kết quả thao tác (Post/Redirect/Get) | Thường chuyển sang GET |
| **307 Temporary Redirect** | Tạm thời | Cần giữ method ở đích mới | **Giữ POST** |
| **308 Permanent Redirect** | Lâu dài | Cần giữ method ở URI thay thế lâu dài | **Giữ POST** |

### 5.1. 303: khi ý định là “xem kết quả”

Ví dụ client tạo đơn hàng:

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BOOK-42"}
~~~

Server đã xử lý thao tác và chỉ đến resource biểu diễn kết quả:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Content-Length: 0
~~~

Client theo 303 có thể gửi:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

Ở đây **GET là hành vi được server chủ ý hướng tới**, khác với việc dùng **302** rồi *hy vọng* trình duyệt sẽ đổi POST thành GET. Pattern **Post/Redirect/Get** giúp tách request gây side effect khỏi request hiển thị dữ liệu.

**303 không đồng nghĩa thao tác POST luôn thành công**: cần xét response và xử lý nghiệp vụ của server. Nó cũng không tự chống việc client gửi lại POST gốc ngoài quy trình redirect.

### 5.2. 307: redirect tạm thời nhưng giữ method

Một gateway muốn tạm chuyển POST sang endpoint mới:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /uploads-node-b
Content-Length: 0
~~~

Nếu client theo redirect, method của request tiếp theo **vẫn là POST**. Trong trường hợp request có body, client phải có khả năng gửi lại nội dung phù hợp; nếu không, nó có thể dừng hoặc báo lỗi.

**Không lẫn lộn:** 302 cũng là temporary nhưng **không bảo đảm giữ POST**; 307 temporary và **bảo đảm không đổi method**.

### 5.3. 308: chuyển URI lâu dài và giữ method

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders
Content-Length: 0
~~~

Nếu một API thay thế endpoint POST/PUT lâu dài mà yêu cầu client không đổi method, **308** mô tả ý định tốt hơn **301**. Tuy nhiên, URI mới phải thực sự hỗ trợ cùng method, body schema, cơ chế auth và hợp đồng nghiệp vụ hoặc có lớp tương thích.

### 5.4. Chọn theo hai câu hỏi độc lập

~~~text
                          URI đích
                             |
                   Có phải tài nguyên khác
                   để GET/xem kết quả?
                     /             \
                   Có              Không
                   |                 |
                  303         URI mới lâu dài?
                                /          \
                              Có           Không
                              |              |
                     Cần giữ method?    Cần giữ method?
                       /        \         /        \
                     Có         Không    Có       Không
                     |            |      |           |
                    308          301    307         302
~~~

Sơ đồ giúp chọn mã trong những trường hợp phổ biến. **Nó không thay thế điều kiện nghiệp vụ, hỗ trợ của client, khả năng replay body và chính sách cache**.

### 5.5. Tại sao không chỉ luôn dùng 307/308?

Nếu mục đích của server là **POST xong thì GET kết quả**, 307/308 sẽ giữ POST và có thể khiến endpoint kết quả nhận một POST ngoài dự kiến. Khi đó **303** phù hợp hơn.

Nếu một tài nguyên GET đơn thuần đã chuyển đường dẫn lâu dài, **301** vẫn là lựa chọn hợp lý; không nhất thiết phải đổi mọi redirect GET thành 308.

## 6. Bảng method: GET, HEAD, POST, PUT, PATCH, DELETE

Để tránh “chỉ nhớ POST → GET”, cần nhìn lại ngữ nghĩa của một số method.

### 6.1. Ma trận thực hành

| Method gốc | Với 301/302 | Với 303 | Với 307/308 |
|---|---|---|---|
| **GET** | Thường GET nếu theo | Retrieval tới URI khác | Giữ GET |
| **HEAD** | Không được tùy tiện đổi thành GET chỉ vì tương thích POST | Có thể dùng HEAD để lấy metadata | Giữ HEAD |
| **POST** | User agent **có thể** đổi thành GET | Thường dùng GET để xem kết quả | Giữ POST |
| **PUT** | Không dùng ngoại lệ POST để tùy tiện đổi method | Cần xét ý nghĩa chuyển sang retrieval | Giữ PUT |
| **PATCH** | Không dùng ngoại lệ POST để tùy tiện đổi method | Cần xét ý nghĩa chuyển sang retrieval | Giữ PATCH |
| **DELETE** | Không dùng ngoại lệ POST để tùy tiện đổi method | Cần xét ý nghĩa chuyển sang retrieval | Giữ DELETE |

**Chú ý:** Bảng tổng hợp thông điệp chuẩn và nguyên tắc lựa chọn status; hành vi tự theo hoặc không theo redirect của một thư viện cụ thể phải được kiểm chứng riêng. Không phải mọi client đều hỗ trợ mọi method và mọi trường hợp redirect.

### 6.2. GET khi theo 301/302

~~~text
GET /articles/old
  |
  | 301 Location: /articles/new
  v
GET /articles/new
~~~

Đây là tình huống thường thấy và ít rủi ro về mất body. Nhưng vẫn cần kiểm tra target URI mới có cùng origin hay không, có redirect loop, status cuối và cache policy.

### 6.3. HEAD là một method riêng

Một request **HEAD** được dùng để lấy metadata liên quan representation mà không lấy body như GET. Đừng suy rằng 302 cho HEAD cũng tùy ý biến thành GET và tải representation đầy đủ; ngoại lệ lịch sử thường được bàn đến là **POST → GET**.

Ví dụ:

~~~http
HEAD /documents/current HTTP/1.1
Host: docs.example.com
~~~

Nếu response redirect, cần kiểm tra user agent có theo HEAD đúng cách không, đặc biệt khi một công cụ dòng lệnh dùng **-I** và một browser dùng GET cho cùng URL.

### 6.4. PUT/PATCH có thể có body lớn hoặc điều kiện

~~~http
PATCH /orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "v7"

{"status":"paid"}
~~~

Khi chuyển URI của endpoint cập nhật, cần giữ **method, body và các điều kiện như If-Match** đúng hợp đồng. Nếu URI mới chỉ cho phép GET hoặc không hiểu ETag cũ, redirect có thể dẫn đến lỗi dù Location hợp lệ.

### 6.5. DELETE có thể tạo side effect

Một endpoint **DELETE** không phải truy vấn đọc. Không được viết redirect engine chuyển mọi method sang GET vì “302 thường đổi POST”. Nếu một API muốn thay URI của DELETE mà vẫn bảo toàn method, 307/308 rõ ràng hơn.

**Nguyên tắc:** Method là một phần ngữ nghĩa request HTTP, không phải dữ liệu tùy ý có thể sửa để “đi qua redirect cho xong”.

## 7. Body replay, retry, idempotency và request trùng lặp

Việc redirect đúng method vẫn chưa đủ để đảm bảo tính đúng đắn khi thao tác ghi dữ liệu.

### 7.1. Body có thể đọc lại hay không?

Ví dụ client upload một tệp lớn:

~~~text
POST /uploads
Body: stream 500 MB đọc một lần

Response: 307 Location: /uploads-backup
~~~

**307** muốn method giữ nguyên POST, nhưng client có thể đã tiêu thụ stream ban đầu. Một số HTTP clients có cơ chế body publisher cho phép phát lại, số khác thì không. Client có thể ngừng theo redirect thay vì cố gửi lại dữ liệu không đúng.

Đây là khác biệt giữa:

- **Bảo toàn phương thức về ngữ nghĩa** của status redirect.
- **Khả năng tái tạo payload** của client tại thời điểm request mới.
- **Tính an toàn khi thực hiện thao tác thêm một lần** của nghiệp vụ.

Ba khái niệm đó không đồng nhất.

### 7.2. Redirect không phải retry, nhưng có thể đi kèm request được gửi lại

- **Redirect:** server trả 3xx kèm Location, hướng client đến URI khác.
- **Retry:** client lặp lại một request vì timeout, lỗi kết nối hoặc một chiến lược retry.
- **Replay:** client gửi lại method/body theo redirect hoặc retry.

Nếu request đầu đã tạo một giao dịch nhưng response đến client bị mất, một retry có thể tạo trùng. Một 307/308 đơn thuần không làm thay đổi bài toán đó.

### 7.3. POST không idempotent và Idempotency-Key

Giả sử:

~~~http
POST /payments HTTP/1.1
Host: pay.example.com
Idempotency-Key: payment-C-42
Content-Type: application/json

{"amount":1000,"currency":"VND"}
~~~

Nếu API hỗ trợ key idempotency, server có thể dùng nó để nhận diện một thao tác nghiệp vụ thay vì tạo giao dịch mới mỗi lần lặp. **Idempotency-Key không phải tính năng tự động của HTTP redirect**; đây là một contract mà API phải triển khai/giải thích rõ.

Nếu request chuyển sang origin khác, phải kiểm tra header này có được phép/chủ ý chuyển và hai backend có chia sẻ cơ chế idempotency tương thích không.

### 7.4. PUT idempotent không đồng nghĩa không có chi phí gửi lại

PUT được định nghĩa là idempotent trong ngữ nghĩa HTTP ở mức *tác động dự định của nhiều request giống nhau*, nhưng không có nghĩa việc upload lại hàng trăm MB là miễn phí hoặc không gây hiệu ứng phụ về log, versioning, billing. Client vẫn cần timeout, replay và chính sách retry phù hợp.

### 7.5. Response 3xx có thể xuất hiện trước hoặc sau khi body được gửi

Tùy thời điểm server/gateway trả response, client có thể **chưa gửi hết request content** hoặc đã gửi toàn bộ. Cơ chế như **Expect: 100-continue** có thể ảnh hưởng cách client gửi body, nhưng không có bảo đảm mọi client/backend sẽ tránh hoàn toàn việc truyền dữ liệu trước khi redirect.

Đừng thiết kế một redirect lớn như phương án load balancing duy nhất nếu chi phí truyền lại body là đáng kể; reverse proxy hoặc điều phối upstream có thể phù hợp hơn.

## 8. Cache: tại sao 301 và 302 khác nhau cả sau request đầu?

Ngoài khác biệt URI lâu dài/tạm thời, **301 và 302 có hệ quả khác nhau về caching**, có thể làm việc debug method trở nên phức tạp.

### 8.1. 301 có thể được cache

~~~http
HTTP/1.1 301 Moved Permanently
Location: /docs/new
Cache-Control: public, max-age=86400
Content-Length: 0
~~~

Trong ví dụ, **max-age=86400** cho biết freshness 86.400 giây (24 giờ) theo quy tắc HTTP cache nếu response đáp ứng các điều kiện liên quan.

Một cache có thể lưu **response 301 của URI cũ** và tái sử dụng khi được phép. Lần sau client có thể không phải hỏi origin để biết Location nữa.

### 8.2. 301 thuộc nhóm có thể sử dụng heuristic freshness

Trong RFC 9111, **301** là một trong những status cho phép cache sử dụng heuristic freshness trong các điều kiện thích hợp. Vì vậy, việc server không gửi **Cache-Control: max-age=...** **không đồng nghĩa** 301 chắc chắn sẽ được hỏi lại ngay mỗi lần.

**Permanent** vẫn không có nghĩa “được cache mãi mãi”. Thời gian và điều kiện tái sử dụng phụ thuộc các quy tắc caching và cấu hình thực tế.

### 8.3. 302 có thể cache nếu freshness rõ ràng

~~~http
HTTP/1.1 302 Found
Location: /campaigns/november
Cache-Control: public, max-age=60
Content-Length: 0
~~~

Đây là redirect tạm thời, nhưng response có explicit freshness **60 giây**. Không đúng khi nói “302 không bao giờ được cache”.

Mặt khác, nếu redirect được chọn theo user, cookie hoặc trạng thái upstream thay đổi nhanh, nên chọn cache policy thận trọng, ví dụ:

~~~http
HTTP/1.1 302 Found
Location: /campaigns/variant-b
Cache-Control: private, no-store
Content-Length: 0
~~~

**no-store** ngăn cache lưu response theo HTTP semantics; chỉ dùng khi phù hợp chính sách dữ liệu/vận hành.

### 8.4. Cache của redirect khác cache của response cuối

~~~text
GET /legacy
   |
   | 301 Location: /current
   | Cache entry A (nếu được phép)
   v
GET /current
   |
   | 200 OK + HTML
   | Cache entry B (nếu được phép)
   v
Hiển thị nội dung
~~~

Một cache lưu 301 **không tự có** HTML của URI **/current**; các response có target URI và policy cache riêng. Nếu response cuối là 404 hoặc 500, việc redirect 301 thành công không khiến thao tác nghiệp vụ thành công.

### 8.5. Vary và query có thể thay Location

Server có thể chuyển:

~~~text
/docs?lang=vi -> /vi/docs
/docs?lang=en -> /en/docs
~~~

Hoặc dùng **Accept-Language** để chọn đích:

~~~http
HTTP/1.1 302 Found
Location: /vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=120
~~~

Cache key và response selection phải xét các biến thể phù hợp. Một CDN tự bỏ query hoặc bỏ Vary có thể phục vụ redirect của người khác/ngôn ngữ khác.

### 8.6. Vì sao cache ảnh hưởng đến kiểm thử method?

Khi một permanent redirect đã được cache, test client có thể **không còn gọi URI cũ tới server**. Nếu chỉ nhìn access log mới của backend, bạn có thể tưởng request không xảy ra.

Hãy kiểm tra chuỗi redirect từ **client và các cache/proxy**, đặc biệt khi vừa sửa 301 thành 302 hoặc ngược lại. Đồng thời thử riêng GET/POST bằng công cụ HTTP phù hợp; browser đã ghi nhớ redirect lâu dài có thể khiến bạn không nhìn thấy response gốc.

### 8.7. Đừng suy rằng POST và GET luôn dùng chung cache entry

HTTP cache dùng **method và target URI** làm những yếu tố cốt lõi của cache key cùng các yếu tố lựa chọn khác. Cơ chế cache các response cho method khác GET có quy tắc riêng.

Nếu client đổi **POST → GET** khi theo 301/302, request tiếp theo khác method và target URI so với POST gốc. Không thể suy từ một redirect được cache cho GET rằng mọi POST tới URI cũ sẽ được xử lý giống hệt, nhất là khi server có trạng thái hoặc policy khác.

## 9. Location và URL mới: method đúng nhưng target sai vẫn thất bại

Sau khi chọn status, server phải cung cấp một **Location URI reference** có nghĩa. Client resolve reference theo **target URI của request vừa nhận response**.

Giả sử:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

| Location | URL đích sau resolution |
|---|---|
| **/v2/orders/42** | https://api.example.com/v2/orders/42 |
| **43** | https://api.example.com/v1/orders/43 |
| **../43** | https://api.example.com/v1/43 |
| **?view=summary** | https://api.example.com/v1/orders/42?view=summary |
| **//orders.example.net/items/42** | https://orders.example.net/items/42 |
| **https://other.example.net/a** | https://other.example.net/a |

### 9.1. Dấu slash cuối base là điều quan trọng

~~~text
Base A:     https://example.com/docs
Location:   next
Resolved A: https://example.com/next

Base B:     https://example.com/docs/
Location:   next
Resolved B: https://example.com/docs/next
~~~

Không tự thêm hoặc bỏ dấu slash cuối ở base mà không hiểu contract URI. Một **302** có thể hợp lệ nhưng đưa tới path sai nếu server tạo relative Location theo giả định sai.

### 9.2. Query-only Location thay query cũ

~~~text
Base:     https://example.com/search?q=java&page=1
Location: ?page=2
Resolved: https://example.com/search?page=2
~~~

**q=java không tự được giữ lại.** Nếu redirect của một POST hoặc GET cần giữ bộ lọc thì server phải tạo Location chứa đúng query mong muốn.

### 9.3. Fragment inheritance của HTTP redirect

Người dùng mở:

~~~text
https://docs.example.com/old#install
~~~

Server trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
Content-Length: 0
~~~

Khi Location không chứa fragment, user agent phải xử lý redirect như thể fragment cũ **#install** được kế thừa, nếu có:

~~~text
https://docs.example.com/new#install
~~~

Nếu Location là **/new#overview**, fragment mới được sử dụng. Nếu Location là **/new#** thì fragment rỗng tường minh sẽ **không kế thừa** fragment cũ.

Fragment không được tự động gửi trong HTTP request target; quy tắc kế thừa diễn ra phía client.

### 9.4. Network-path reference có thể đổi host

~~~http
Location: //auth.example.net/login
~~~

Với base HTTPS, URI đích là **https://auth.example.net/login**. Đây không phải đường dẫn trên hostname cũ. Chuyển origin có thể yêu cầu DNS/TLS khác và thay chính sách Authorization, Cookie và CORS.

### 9.5. Mỗi redirect hop có base URI riêng

~~~text
Request A: https://example.com/old
301 Location: /docs/

Request B: https://example.com/docs/
302 Location: next

Request C: https://example.com/docs/next
~~~

Không resolve **next** theo **Request A** nữa. Một redirect client thủ công phải dùng URI của **request nhận response mới nhất** làm base cho Location của response đó.

### 9.6. 301/302 có thể thiếu Location hoặc Location không hợp lệ

Khi response không chứa URI reference đích hợp lệ, client không có đủ dữ liệu để tự biết URL mới. Không suy đoán đích từ status 301/302. Client có thể trả nguyên response, báo lỗi hoặc dừng follow.

## 10. Phân biệt 301/302 và 201/304 để tránh sai logic

### 10.1. 201 Created + Location không phải redirect

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"created"}
~~~

Response **201** nói rằng resource đã được tạo. **Location** chỉ tài nguyên chính vừa tạo, không mặc định yêu cầu client gửi **GET mới**. Nếu client muốn lấy representation, nó có thể tự GET sau đó.

### 10.2. 304 Not Modified thuộc nhóm 3xx nhưng không chuyển target

~~~http
GET /guide HTTP/1.1
Host: docs.example.com
If-None-Match: "guide-v4"
~~~

Response:

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v4"
Cache-Control: max-age=120
~~~

304 là thông tin cho conditional request và cache validation. **Không** tạo GET tới một URI mới chỉ vì status chia 100 được 3.

### 10.3. Content-Location có ngữ nghĩa riêng

~~~http
HTTP/1.1 200 OK
Content-Location: /orders/123?view=summary
Content-Type: application/json

{"id":123}
~~~

**Content-Location** mô tả URI liên quan representation trong response theo HTTP Semantics, **không** phải lệnh chuyển hướng như Location trong 301/302.

### 10.4. 405 Method Not Allowed sau redirect là tín hiệu cần điều tra

Client gửi POST tới **/legacy/orders**, server trả 301 Location **/v2/orders**, client đổi POST thành GET; endpoint mới chỉ hỗ trợ POST, nên có thể trả:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: POST
~~~

405 ở đích mới không tự chứng minh URI sai. **Method đã đổi** có thể là nguyên nhân. Hãy ghi method từng hop và dùng 308 nếu mục đích là giữ POST khi chuyển URI lâu dài.

## 11. Redirect cross-origin: method conversion và bảo mật cùng xảy ra

Một server có thể trả:

~~~http
HTTP/1.1 302 Found
Location: https://payments.example.net/receipt/42
Content-Length: 0
~~~

cho request:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Authorization: Bearer <token>
Content-Type: application/json

{"cartId":"C-42"}
~~~

Tại đây có **hai thay đổi độc lập**:

1. **Method** có thể đổi **POST → GET** theo chính sách user agent khi theo 302.
2. **Origin** đổi từ **shop.example.com** sang **payments.example.net**, nên credentials, cookies, kết nối và TLS phải được xét lại.

Ngay cả khi URI đích hợp lệ và method mới là GET, không được copy mọi field của POST gốc sang host mới.

### 11.1. Kiểm tra origin theo scheme, host và effective port

| URL A | URL B | Cùng origin? |
|---|---|---|
| https://api.example.com/a | https://api.example.com/b | Có |
| https://api.example.com/a | https://api.example.com:443/b | Có |
| https://api.example.com/a | https://api.example.com:8443/b | Không |
| https://api.example.com/a | http://api.example.com/b | Không |
| https://api.example.com/a | https://auth.example.com/b | Không |

**Cùng IP không có nghĩa cùng origin.** DNS của hai host có thể trỏ cùng load balancer nhưng ranh giới bảo mật vẫn được quyết định theo URL và các chính sách HTTP/browser liên quan.

### 11.2. Authorization phải được xử lý theo origin mới

Một cách cài đặt nguy hiểm:

~~~text
POST URL-A với Authorization
  -> nhận 302 Location: URL-B
  -> tạo GET URL-B
  -> copy lại Authorization của URL-A
~~~

Nếu URL-B thuộc domain khác, token có thể bị lộ. Hãy dùng HTTP client quản lý authentication theo chính sách, hoặc kiểm tra rõ origin/host mới trước khi gửi bất kỳ header bí mật nào.

### 11.3. Cookies có phạm vi riêng

Browser chọn cookies của request mới theo **Domain, Path, Secure, SameSite** và các quy tắc liên quan. Việc request POST biến thành GET **không có nghĩa** mọi cookie cũ sẽ tiếp tục được gửi.

Nếu redirect chuyển từ HTTPS sang HTTP, cookie **Secure** không được gửi qua kết nối không được coi là an toàn theo cookie policy. Một login flow có thể thất bại do cookie scope hoặc SameSite mặc dù Location đúng.

### 11.4. CORS và redirect trong browser

Browser **fetch()** áp dụng cả redirect policy lẫn CORS. Một response 302 hợp lệ không bảo đảm JavaScript được phép đọc response cuối từ origin mới. Một request cross-origin có thể cần preflight; việc redirect còn chịu những hạn chế riêng của Fetch.

Không chẩn đoán lỗi CORS chỉ bằng việc nhìn 302. Cần xem **Origin**, response CORS headers, method thực tế, preflight nếu có và origin đích.

### 11.5. HTTPS → HTTP là downgrade

~~~http
HTTP/1.1 301 Moved Permanently
Location: http://api.example.com/new
~~~

Nếu client theo, hop mới dùng HTTP và có thể không được TLS bảo vệ. Browser, Java HttpClient và các client khác có thể từ chối hoặc nâng cấp theo chính sách riêng. **Không suy rằng permanent redirect luôn an toàn**.

### 11.6. Open redirect

Một server sử dụng query **next** làm Location:

~~~text
GET /login?next=//other.example.net/welcome
~~~

Nếu Location là **//other.example.net/welcome**, khi resolve từ base HTTPS, client đi đến hostname **other.example.net**. Đây là network-path reference, không phải path thông thường.

Phòng tránh bằng cách parse/resolve trước, kiểm tra scheme/host/port và cho phép only các đích được chấp nhận. Không kiểm tra hostname bằng cách tìm chuỗi tùy ý.

### 11.7. SSRF qua nhiều redirect hops

Một backend tự tải URL từ bên ngoài có thể gặp:

~~~text
https://public.example.net/feed
    |
    | 302 Location: http://internal-service.local/admin
    v
http://internal-service.local/admin
~~~

Nếu client tự follow mà không kiểm tra địa chỉ của hop mới, nó có thể truy cập mạng nội bộ trái chính sách (**SSRF**). Cần kiểm tra **mọi URL sau redirect, scheme, hostname, port và địa chỉ kết nối**, cùng giới hạn số hops, DNS/timeouts.

Không có khác biệt an toàn căn bản rằng 301 thì SSRF còn 302 thì không; **cả hai có thể đổi đích**.

## 12. Reverse proxy: URL public và upstream URI có thể khác

Client public gọi:

~~~text
https://api.example.com/v1/orders
~~~

Reverse proxy chuyển:

~~~text
http://orders-service:8080/orders
~~~

Backend trả 301:

~~~http
HTTP/1.1 301 Moved Permanently
Location: http://orders-service:8080/orders-new
~~~

Đây có thể là **Location không hợp lệ đối với client Internet**: tên **orders-service** là service DNS nội bộ, không nhất thiết phân giải được bên ngoài và port 8080 có thể bị chặn.

### 12.1. Chọn URL đích theo public contract

Trong trường hợp proxy chỉ công bố API dưới **/v1/**, Location có thể nên là:

~~~http
Location: /v1/orders-new
~~~

hoặc URI public đầy đủ đã được cấu hình:

~~~http
Location: https://api.example.com/v1/orders-new
~~~

Đừng tạo Location từ hostname/port của backend socket mà không xét URL công khai.

### 12.2. Header Forwarded và X-Forwarded-*

Proxy có thể cung cấp:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

Ứng dụng có thể tái dựng scheme/host/prefix public từ metadata của **proxy đáng tin cậy**. Nhưng các header đó có thể bị client giả mạo nếu gateway không lọc/ghi đè tại biên.

**Không lấy X-Forwarded-Host tùy ý làm URL khôi phục mật khẩu, callback hoặc 301/302 permanent mà không kiểm tra**; open redirect hoặc host header injection có thể xảy ra.

### 12.3. Redirect loop khi gateway kết thúc TLS

~~~text
Browser: HTTPS /account
    -> Gateway nhận HTTPS, chuyển HTTP nội bộ
    -> Backend thấy HTTP, trả 301 sang HTTPS /account
    -> Browser lại gọi HTTPS /account
    -> Gateway tiếp tục chuyển HTTP nội bộ
    -> ...
~~~

Lỗi do backend **hiểu sai scheme public**, không phải do HTTP 301 tự tạo loop. Thay 301 bằng 302 có thể chỉ làm loop bớt bền về cache, **không sửa nguyên nhân**. Cần thống nhất tầng chịu trách nhiệm redirect HTTPS và cách nhận biết scheme tin cậy.

### 12.4. Rewrite path có thể gây 404 sau redirect

~~~text
Public:    /v1/orders
Upstream:  /orders
Backend:   Location: /orders-new
Resolved:  https://api.example.com/orders-new
~~~

Nếu gateway chỉ route dưới **/v1/**, URL sau redirect thiếu prefix. Kết quả có thể là **404** ngay cả khi status 301/302 và method đúng.

### 12.5. Proxy có thể thay đổi method không?

Proxy chuyển request từ chặng HTTP/2 sang HTTP/1.1 **không tự được phép tùy tiện biến POST thành GET** chỉ vì đổi HTTP version. Method conversion chúng ta đang phân tích là hành vi **user agent theo redirect 301/302**, không phải một quy tắc của framing HTTP/2/3.

Một proxy có thể tự trả response 301/302; client sau đó tạo request mới theo policy. Cần ghi log cả request ở **gateway** và **backend**, vì backend có thể không bao giờ thấy request đầu nếu proxy đã redirect tại biên.

## 13. Browser: form POST, navigation và fetch()

### 13.1. Form POST qua 302

Ví dụ HTML:

~~~html
<form action="/checkout" method="post">
  <input type="text" name="orderId" value="C-42">
  <button type="submit">Submit</button>
</form>
~~~

Server trả:

~~~http
HTTP/1.1 302 Found
Location: /receipt/42
~~~

Browser có thể chuyển sang GET để lấy **/receipt/42** theo behavior lịch sử của 302. Đó là lý do nhiều form web “có vẻ hoạt động” với 302. Nhưng nếu mục đích rõ ràng là *sau POST, xem resource kết quả*, **303 See Other** diễn đạt intent rõ hơn và tránh dựa vào ngoại lệ tương thích.

### 13.2. Fetch tự follow, manual hoặc error

Trong browser JavaScript:

~~~javascript
const response = await fetch("/checkout", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ cartId: "C-42" }),
  redirect: "follow"
});

console.log(response.status);
console.log(response.url);
console.log(response.redirected);
~~~

**redirect: "follow"** cho phép browser xử lý redirect theo Fetch. Nếu server trả 301/302 và request ban đầu là POST, thuật toán Fetch có quy tắc chuyển method và body phù hợp. Response mà code nhận có thể là **response cuối**, không phải response 302 ban đầu.

**Không lấy response.redirected làm cơ chế bảo vệ trước khi gửi dữ liệu bí mật**: đến lúc nhận response cuối, request qua hop khác có thể đã xảy ra.

### 13.3. Manual redirect trong browser không đảm bảo đọc Location

~~~javascript
const response = await fetch("/checkout", {
  method: "POST",
  body: new URLSearchParams({ cartId: "C-42" }),
  redirect: "manual"
});
~~~

Trong browser, response redirect ở manual mode có thể được biểu diễn dưới dạng **opaqueredirect**. JavaScript **không được mặc định truy cập được Location**, dù server đã gửi header đó. Đây là khác biệt quan trọng giữa **browser fetch** và **HTTP client backend** dùng chế độ không auto-follow.

### 13.4. “error” mode

~~~javascript
await fetch("/checkout", {
  method: "POST",
  body: JSON.stringify({ cartId: "C-42" }),
  redirect: "error"
});
~~~

Khi redirect xảy ra, Fetch với redirect mode **error** không tự trả một response cuối được follow như bình thường; ứng dụng cần xử lý lỗi theo API. Đây là lựa chọn khi giao dịch **không cho phép tự động chuyển hướng**.

### 13.5. CORS preflight và method

Một POST cross-origin với **Content-Type: application/json** có thể kích hoạt preflight trước request thực. Nếu sau đó 302 đổi method thành GET ở hop mới, việc debug cần phân biệt **OPTIONS preflight**, **POST ban đầu** và **GET tiếp theo**; không nhầm OPTIONS là “method sau redirect” của POST.

## 14. HTTP/1.1, HTTP/2 và HTTP/3 không đổi ngữ nghĩa 301/302

HTTP/1.1 gửi request line:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"sku":"BOOK-42"}
~~~

HTTP/2 có thể biểu diễn tương đương qua pseudo-headers:

~~~http
:method: POST
:scheme: https
:authority: api.example.com
:path: /orders
content-type: application/json

{"sku":"BOOK-42"}
~~~

Response 301/302 trong HTTP/2 hoặc HTTP/3 vẫn có **ngữ nghĩa HTTP status và Location giống nhau**. Cách truyền frame hoặc dùng QUIC không làm biến mất ngoại lệ POST→GET.

Nếu client theo Location và đổi POST thành GET, request mới sẽ có **:method: GET** trong HTTP/2/3 hoặc **GET /path HTTP/1.1** trong HTTP/1.1, tùy kết nối/giao thức được chọn.

Chuyển hướng tới origin khác có thể dẫn đến **kết nối DNS/TLS mới** hoặc sử dụng kết nối được phép theo các quy tắc pooling. **Method conversion không phụ thuộc việc dùng lại TCP connection**.

## 15. Quan sát method thực tế bằng curl

**curl** hữu ích vì bạn có thể quan sát **status, Location và method của từng hop**, đặc biệt khi so 301/302 với 307/308.

### 15.1. Thử POST và chưa theo redirect

~~~bash
curl -v \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","qty":1}' \
  'http://localhost:8080/demo/redirect-302'
~~~

Khi dùng **--data**, curl gửi POST theo mặc định phù hợp với tùy chọn đó. Nếu test server trả 302, với chế độ mặc định không bật follow, bạn có thể quan sát response 302 và Location, chưa có request thứ hai.

**localhost:8080** là endpoint **minh họa cần được bạn tạo** (ví dụ bằng Spring ở phần sau); lệnh không được khẳng định sẽ chạy được nếu chưa khởi động server tương ứng.

### 15.2. Thêm -L để theo redirect

~~~bash
curl -L -v --max-redirs 5 \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","qty":1}' \
  'http://localhost:8080/demo/redirect-302'
~~~

Với curl và status 301/302/303, khi dùng POST bình thường, curl có thể chuyển POST thành GET theo hành vi redirect mặc định. Với 307/308, method và body được giữ theo chính sách và khả năng thực hiện của công cụ.

**Cần kiểm tra output verbose thực tế**: tìm request line hoặc thông tin tương đương như:

~~~text
> POST /demo/redirect-302 HTTP/1.1
< HTTP/1.1 302 Found
< Location: /demo/target
> GET /demo/target HTTP/1.1
~~~

Trace trên chỉ là **kết quả dự kiến trong một trường hợp kiểm thử**, không phải output từ một server đã chạy. Response đầu có thể không có body; response cuối sẽ phụ thuộc handler của đích.

### 15.3. Tùy chọn --post301 và --post302

curl cung cấp các tùy chọn như:

~~~bash
curl -L --post301 -v \
  --data 'name=alice' \
  'http://localhost:8080/demo/redirect-301'

curl -L --post302 -v \
  --data 'name=alice' \
  'http://localhost:8080/demo/redirect-302'
~~~

Các tùy chọn **--post301** và **--post302** hướng curl giữ POST qua các status tương ứng thay vì chuyển thành GET theo hành vi mặc định. Đây là **điều khiển behavior của client curl**, **không thay đổi bản chất HTTP 301/302 thành 307/308**.

Với hệ thống production, nếu server cần giữ method bất kể client, vẫn nên thiết kế đúng **307/308** thay vì yêu cầu mọi API consumer phải biết bật một option curl đặc thù.

### 15.4. Không lạm dụng -X POST

~~~bash
curl -L -v -X POST \
  --data 'name=alice' \
  'http://localhost:8080/demo/redirect-302'
~~~

**-X POST** ép một custom method token cho request được curl xây. Khi kết hợp với **-L**, cách ép method này có thể khiến trace trông như “vẫn gửi POST” mặc dù logic xử lý body hoặc redirect khác với việc dùng **--data** không có -X.

Do đó:

- Dùng **--data** để tạo POST ở phép thử thông thường.
- Dùng **-v** để xác định method thật ở từng hop.
- Chỉ dùng **--post301/--post302** khi muốn thử explicit behavior tương ứng.
- Tránh kết luận về HTTP standard chỉ từ một câu lệnh ép method.

### 15.5. -I gửi HEAD, không phải GET

~~~bash
curl -I 'http://localhost:8080/demo/redirect-302'
~~~

**-I** thường gửi HEAD request. Handler/server có thể trả status khác so với POST, và ngoại lệ POST→GET không áp dụng như một phép thử POST. Vì vậy, **curl -I không thay thế việc thử POST thực tế**.

### 15.6. Kiểm tra chain và số hop

~~~bash
curl -L -v --max-redirs 4 \
  'http://localhost:8080/demo/old'
~~~

**--max-redirs** giới hạn số lần theo redirect. Nếu gặp loop, nên ghi lại từng status, raw Location, URI sau resolution và method mới.

### 15.7. Không dùng --location-trusted tùy tiện

curl có các tùy chọn nâng mức tin cậy cho redirect có thể cho phép gửi credentials qua các host khác nhau trong những hoàn cảnh nhất định. **Đừng bật các tùy chọn như --location-trusted chỉ để “cho redirect chạy được”**, nhất là khi Location đến từ nguồn không được kiểm soát.

Nếu output **-v** có Authorization, Cookie hoặc dữ liệu cá nhân, cần lọc trước khi chia sẻ log.

### 15.8. curl trên Windows

Trong PowerShell, **curl** có thể là alias/lệnh khác tùy phiên bản và môi trường. Gọi **curl.exe** khi muốn dùng đúng curl CLI. Dấu **\** xuống dòng trong các ví dụ trên là cú pháp shell kiểu Bash; với PowerShell có thể dùng lệnh một dòng:

~~~powershell
curl.exe -L -v --data 'name=alice' 'http://localhost:8080/demo/redirect-302'
~~~

## 16. Java HttpClient: tách việc nhận 302 khỏi việc quyết định follow

Java **java.net.http.HttpClient** có cấu hình redirect và trả metadata của response, giúp test những lựa chọn theo client policy.

### 16.1. Tắt auto-follow để quan sát 301/302

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectPostRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        URI uri = URI.create(
            "http://localhost:8080/demo/redirect-302"
        );

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"BOOK-42\",\"qty\":1}"
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Initial method: " + request.method());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());
        System.out.println(
            "Location: " +
            response.headers().firstValue("Location").orElse("(none)")
        );
    }
}
~~~

Với một test server trả **302**, code nhận **status 302** mà không tự tạo request theo Location. Đoạn code **có gọi HTTP đến localhost khi chạy**, nên cần server test đang hoạt động.

### 16.2. Bật redirect theo policy của Java HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class FollowPostRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/redirect-302")
            )
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"BOOK-42\",\"qty\":1}"
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URL: " + response.uri());
        response.previousResponse().ifPresent(previous ->
            System.out.println(
                "Previous status: " + previous.statusCode()
            )
        );
    }
}
~~~

**Redirect.NORMAL** cho phép theo các redirect theo chính sách Java, trừ một số hướng chuyển không được phép, chẳng hạn **HTTPS → HTTP**. **Response URI** có thể là URI cuối; **previousResponse()** giúp lần theo response trước nếu đã follow.

**Không suy ra method của request kế tiếp chỉ bằng response.uri() hay status cuối.** Hãy ghi method ở test server hoặc kiểm tra behavior trong phiên bản Java/HTTP client bạn thực sự dùng.

### 16.3. Các chế độ Redirect

| Cấu hình | Mục đích |
|---|---|
| **HttpClient.Redirect.NEVER** | Không tự theo redirect |
| **HttpClient.Redirect.NORMAL** | Theo redirect theo policy bình thường, không theo HTTPS → HTTP |
| **HttpClient.Redirect.ALWAYS** | Chính sách cho phép nhiều trường hợp hơn, không có nghĩa miễn các quy tắc an toàn |

**ALWAYS không có nghĩa “phải gửi lại mọi body stream”, “bỏ qua chứng chỉ” hay “copy mọi credential đến mọi origin”.** Những vấn đề này có chính sách riêng và phải được thử nghiệm.

### 16.4. Manual follow cần đọc cả status, không chỉ Location

Ví dụ tính URI đích:

~~~java
URI current = URI.create(
    "https://api.example.com/v1/orders"
);
URI next = current.resolve("/v2/orders");
~~~

Lúc này **next** là URI **https://api.example.com/v2/orders**. Nhưng phép **URI.resolve() không quyết định method POST hay GET**. Muốn tự follow:

1. Đọc status **301, 302, 303, 307, 308**.
2. Chọn method mới theo status và chính sách ứng dụng.
3. Xử lý body và content headers tương ứng.
4. Kiểm tra scheme/host/port, credentials, vòng lặp, giới hạn số hops.
5. Không tự gửi request đến URI không được phép.

**Không nên tự viết redirect engine production hoàn chỉnh** chỉ để đạt kết quả của một bài test. Khi cần bảo đảm method, cách đáng tin hơn thường là sửa server dùng status phù hợp và kiểm tra HTTP client đã được hỗ trợ.

## 17. Spring MVC: tạo test server để thấy POST thành GET hay được giữ

Để kiểm tra chính xác method sau redirect, hãy dùng một server có endpoint:

1. Nhận **POST** và trả status 301, 302, 303, 307 hoặc 308.
2. Tất cả status đều dùng **Location: /demo/target**.
3. Endpoint đích trả JSON cho biết **method thực tế server nhận được**.

Khi đó người học không cần suy đoán dựa vào URL cuối.

### 17.1. Controller minh họa

~~~java
import java.net.URI;
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RedirectMethodDemoController {

    private ResponseEntity<Void> redirect(HttpStatus status) {
        return ResponseEntity.status(status)
            .location(URI.create("/demo/target"))
            .build();
    }

    @PostMapping("/demo/redirect-301")
    public ResponseEntity<Void> permanentLegacy() {
        return redirect(HttpStatus.MOVED_PERMANENTLY);
    }

    @PostMapping("/demo/redirect-302")
    public ResponseEntity<Void> temporaryLegacy() {
        return redirect(HttpStatus.FOUND);
    }

    @PostMapping("/demo/redirect-303")
    public ResponseEntity<Void> seeOther() {
        return redirect(HttpStatus.SEE_OTHER);
    }

    @PostMapping("/demo/redirect-307")
    public ResponseEntity<Void> temporaryPreserving() {
        return redirect(HttpStatus.TEMPORARY_REDIRECT);
    }

    @PostMapping("/demo/redirect-308")
    public ResponseEntity<Void> permanentPreserving() {
        return redirect(HttpStatus.PERMANENT_REDIRECT);
    }

    @RequestMapping(
        path = "/demo/target",
        method = {
            RequestMethod.GET,
            RequestMethod.POST,
            RequestMethod.PUT
        }
    )
    public Map<String, String> target(
        HttpServletRequest request
    ) {
        return Map.of(
            "methodReceived", request.getMethod(),
            "pathReceived", request.getRequestURI()
        );
    }
}
~~~

Đây là **controller minh họa** đặt trong một ứng dụng Spring Boot/Spring MVC đã có dependencies và cấu hình web phù hợp. Nó **không phải hệ thống production**, không xử lý xác thực, rate limits, tạo đơn hàng hoặc kiểm soát thông tin nhạy cảm.

### 17.2. Kỳ vọng khi thử curl -L

Sau khi chạy test server tại **localhost:8080**, thử:

~~~bash
curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-301'

curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-302'

curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-303'

curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-307'

curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-308'
~~~

Trong behavior thông thường của curl, các trường hợp **301/302/303** trên POST có thể dẫn đến GET ở endpoint đích, còn **307/308** giữ POST. Kiểm tra JSON **methodReceived** và output verbose để xác nhận.

Không dùng kết quả một client để suy ra mọi client. Nếu cần test chính sách khác, so sánh với **--post301** hoặc **--post302** và với Java HttpClient đã cấu hình.

### 17.3. Kết quả giả định khi dùng curl mặc định và body replay được

| POST tới endpoint | Response đầu | Method có thể được server đích nhận với curl -L mặc định |
|---|---|---|
| **/demo/redirect-301** | 301 | GET |
| **/demo/redirect-302** | 302 | GET |
| **/demo/redirect-303** | 303 | GET |
| **/demo/redirect-307** | 307 | POST |
| **/demo/redirect-308** | 308 | POST |

Đây là **kỳ vọng hướng dẫn thực hành**, không phải báo cáo rằng các lệnh đã thực sự chạy. Nếu runtime hoặc curl version khác, cần ghi lại quan sát và đối chiếu tài liệu client.

### 17.4. Ví dụ Spring production: chọn 303 sau POST thành công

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
        // Giả sử nghiệp vụ đã tạo biên nhận có ID 123.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/receipts/123"))
            .build();
    }
}
~~~

Sử dụng **303** trong ví dụ này để code có ý nghĩa rõ: client nên **xem biên nhận**, không gửi lại POST để tạo biên nhận lần nữa.

### 17.5. Ví dụ Spring production: giữ POST khi chuyển phiên bản API lâu dài

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ApiMigrationController {
    @PostMapping("/api/v1/orders")
    public ResponseEntity<Void> migratedOrders() {
        return ResponseEntity
            .status(HttpStatus.PERMANENT_REDIRECT)
            .location(URI.create("/api/v2/orders"))
            .build();
    }
}
~~~

Với một API mà endpoint mới **thật sự hỗ trợ POST và payload tương ứng**, 308 rõ ràng hơn 301. Nhưng điều này vẫn phụ thuộc hỗ trợ redirect của API client, tính replayable của body và hợp đồng xác thực.

### 17.6. Cấu hình gateway cũng phải kiểm tra từng method

Nginx hoặc API gateway có thể trả 301/302 trước khi request đến Spring. Nếu test controller không thấy POST ban đầu nhưng client lại nhận 301, có thể gateway đã redirect ở biên. Cần kiểm tra cả **route public**, **upstream rewrite** và **raw response**.

Ví dụ minh họa một rule proxy:

~~~nginx
location = /api/v1/orders {
    return 308 /api/v2/orders;
}
~~~

Nếu muốn chuyển **POST**, mã **308** phù hợp với yêu cầu giữ method hơn **301**. Tuy nhiên, một gateway thật cần cấu hình routing, TLS, auth, timeout, cache và policies; đoạn này không phải tệp Nginx hoàn chỉnh.

## 18. Chẩn đoán sự cố khi POST “biến mất” sau redirect

### 18.1. Case study: server đích chỉ thấy GET

Giả sử team backend báo: “Chúng tôi đã trả 301 tới endpoint mới nhưng API client luôn báo 405”.

Trace:

~~~text
Hop 1:
  POST https://api.example.com/v1/orders
  -> 301 Location: /v2/orders

Hop 2:
  GET https://api.example.com/v2/orders
  -> 405 Method Not Allowed
     Allow: POST
~~~

**Nguyên nhân trực tiếp:** client đã dùng GET sau 301, trong khi endpoint mới chỉ chấp nhận POST. Điều đó **có thể là behavior được phép của client**, không nhất thiết client đã vi phạm chuẩn.

**Cách xử lý:** Nếu migration thực sự yêu cầu giữ POST, cân nhắc **308**; xác nhận payload, auth và khả năng replay, rồi kiểm thử client hiện có.

### 18.2. Case study: browser hoạt động nhưng Java client không

Browser gửi form POST, nhận 302 và điều hướng đến trang biên nhận bằng GET. Một Java client được cấu hình **Redirect.NEVER** lại trả thẳng 302 cho ứng dụng.

**Nguyên nhân:** Browser và Java client có **redirect policy khác nhau**. Server đã dựa vào behavior trình duyệt mà không công bố rõ hợp đồng API.

**Cách xử lý:** Chọn **303** khi cần chuyển sang GET xem kết quả, hoặc trả **201 Created** cho API tạo resource và để client quyết định khi nào GET tài nguyên mới.

### 18.3. Case study: stream upload qua 307 thất bại

Client upload POST tới **/uploads**, server trả **307 Location: /uploads-node-b**. Client dừng với lỗi “cannot retry request body”.

**Nguyên nhân:** 307 đòi giữ POST khi theo, nhưng body stream không sẵn sàng để gửi lại.

**Cách xử lý:** Hợp đồng upload nên cho phép client chuẩn bị đích trước khi bắt đầu tải dữ liệu, có replayable content nếu cần hoặc sử dụng upstream routing tránh buộc client upload hai lần. Không thay 307 thành 302 chỉ để lỗi “biến mất”, vì 302 có thể làm mất body và method.

### 18.4. Case study: redirect loop do slash

~~~text
POST /orders/
  -> 301 Location: /orders
GET /orders
  -> 302 Location: /orders/
GET /orders/
  -> ...
~~~

Một route slash-canonicalizer và một middleware khác có thể xung đột. Nếu POST bị đổi thành GET ở hop đầu, vòng lặp sẽ càng khó phân tích nếu chỉ nhìn method cuối.

**Cách xử lý:** Trace từng hop, thống nhất route policy cho slash cuối, tránh hai quy tắc ngược nhau và cân nhắc method semantics của việc canonicalize POST.

### 18.5. Case study: đổi HTTP thành HTTPS phía sau proxy

Browser POST tới URL HTTPS, gateway terminate TLS rồi chuyển HTTP nội bộ. Backend nhìn HTTP, trả **301 Location: HTTPS cùng URL**. Browser theo, có thể đổi POST thành GET, rồi lặp lại hoặc gặp method mismatch.

**Có hai lỗi có thể đồng thời tồn tại:** nhầm scheme public tạo redirect loop, và dùng 301 cho POST khiến method có thể đổi. Cần sửa cả cấu hình nhận biết scheme public và status/logic redirect, không chỉ một trong hai.

### 18.6. Bảng gỡ lỗi nhanh

| Triệu chứng | Kiểm tra trước |
|---|---|
| POST thành GET | Status 301/302/303, client redirect policy |
| POST vẫn POST sau 302 | Client có chính sách giữ POST hoặc tùy chọn tương đương |
| GET đến URL mới rồi 405 | Endpoint chỉ hỗ trợ POST, method đã đổi |
| PUT/POST không theo được 307/308 | Body stream không replay, redirect bị tắt hoặc bị policy chặn |
| Location trỏ sai host | Public URL vs upstream host, Forwarded headers |
| URL mới mất query | URI reference resolution, Location query-only |
| Redirect loop | Mỗi status/Location, slash, scheme và proxy |
| Client không thấy 301 mới | Cache cũ hoặc redirect đã được nhớ |
| CORS lỗi sau redirect | Origin đích, Fetch redirect/CORS policy |
| Cookie biến mất | Domain, Path, Secure, SameSite của URL đích |
| Token bị lộ | Copy Authorization khi cross-origin |
| Tạo đơn trùng | Retry/replay/idempotency, không chỉ status redirect |

### 18.7. Quy trình 8 bước

1. **Xác định method/body của request ban đầu** (POST, PUT, GET, có payload không).
2. **Ghi status và raw Location của response đầu**.
3. **Kiểm tra URI đích sau resolution**, bao gồm scheme/host/port/path/query.
4. **Ghi method/body thực của request kế tiếp**, không suy đoán.
5. **Xem các field được bỏ/giữ** theo body và origin mới.
6. **Lặp lại cho từng hop** để tìm loop, 405, 404, 5xx hoặc policy failure.
7. **Kiểm tra gateway/cache** nếu client và backend có trace không nhất quán.
8. **Sửa server status theo hợp đồng**, thử lại bằng các client cần hỗ trợ; không chỉ thay option của một công cụ.

## 19. Bài tập thực hành có đáp án

Các bài dưới đây yêu cầu suy luận từ **request method ban đầu + redirect status + Location + chính sách client**, không chỉ từ tên status code. Khi đề nói “nếu client theo”, hãy hiểu client có quyền dừng nếu policy hoặc điều kiện gửi request không phù hợp.

### Bài 1 — Tính lâu dài của 301

Một trang tài liệu chuyển vĩnh viễn từ **/help** sang **/docs**. Với GET thông thường, 301 hay 302 phù hợp hơn?

**Đáp án:** **301 Moved Permanently** thường phù hợp vì URI mới được công bố là đích lâu dài. **308** cũng có thể dùng nếu cần bảo đảm giữ method trong trường hợp tương ứng. Chỉ chọn 302 khi đích mới là vị trí tạm thời.

### Bài 2 — Tính tạm thời của 302

Website đưa người dùng từ **/offers** sang **/weekend-sale** trong thời gian chiến dịch, sau đó muốn tiếp tục dùng **/offers** làm URI chính. Nên cân nhắc mã nào?

**Đáp án:** **302 Found** cho GET thường phù hợp; nó mô tả vị trí hiện tại là tạm thời. Nếu cần giữ method của các request ngoài GET, cân nhắc **307**.

### Bài 3 — POST qua 301

Client POST tới **/v1/orders**, server trả **301 Location: /v2/orders**. Có bảo đảm client POST tới URI mới không?

**Đáp án:** **Không.** User agent **có thể** chuyển POST thành GET khi theo 301 theo quy tắc tương thích lịch sử. Nếu cần giữ POST, cân nhắc **308**.

### Bài 4 — POST qua 302

Client POST tới **/orders**, server trả **302 Location: /orders/123**. Một browser chuyển sang GET. Có nhất thiết browser đã vi phạm chuẩn không?

**Đáp án:** **Không.** POST → GET khi theo 302 là hành vi được phép. Tuy nhiên, đừng dựa vào đó làm bảo đảm cho mọi client.

### Bài 5 — 302 có bắt buộc GET?

Một HTTP client theo 302 nhưng không đổi POST thành GET. Có thể tuyên bố mọi client bắt buộc làm giống browser phổ biến không?

**Đáp án:** **Không.** 301/302 **cho phép** chuyển POST → GET, không buộc mọi user agent phải làm vậy. Phải kiểm tra chính sách của client đang sử dụng.

### Bài 6 — Khi cần GET để xem kết quả

POST checkout thành công; server muốn client truy xuất URI biên nhận bằng GET. 302 hay 303 diễn đạt rõ hơn?

**Đáp án:** **303 See Other** diễn đạt rõ ý định “xem tài nguyên khác”, thường bằng GET, thay vì dựa vào ngoại lệ POST→GET của 302.

### Bài 7 — Giữ POST tạm thời

Trong một giờ, backend muốn client chuyển POST **/uploads** sang **/uploads-b** và giữ method. 302 hay 307?

**Đáp án:** **307 Temporary Redirect** vì vừa có tính tạm thời, vừa bảo đảm không đổi method khi client theo.

### Bài 8 — Giữ POST lâu dài

API chuyển POST **/api/v1/orders** sang POST **/api/v2/orders** lâu dài. 301 hay 308?

**Đáp án:** **308 Permanent Redirect** nếu yêu cầu giữ method. Cần xác minh endpoint mới tương thích body/auth và các client hỗ trợ theo redirect.

### Bài 9 — GET trên 301 và 308

Một GET tài liệu nhận 301 hoặc 308 đến URI mới. Vì sao nhiều người không thấy khác biệt về method?

**Đáp án:** Khi client theo, GET thường vẫn là GET. Khác biệt bảo toàn method nổi bật hơn ở POST; cả hai mã vẫn phải được xét theo cache policy và tính lâu dài.

### Bài 10 — HEAD không phải POST

Client gửi HEAD rồi nhận 302. Có được mặc định rằng ngoại lệ lịch sử “POST → GET” cũng áp dụng để chuyển HEAD thành GET không?

**Đáp án:** **Không.** Ngoại lệ được nêu cho POST. HEAD có ngữ nghĩa riêng, và cách theo redirect phải phù hợp với method/status.

### Bài 11 — PUT qua 301

API PUT cập nhật resource nhận 301. Server dựa vào điều này để “bảo đảm PUT được gửi lại”. Có chắc chắn không?

**Đáp án:** **Không nên dựa vào 301** cho yêu cầu giữ method của API. Khi cần bảo đảm không đổi method khi client theo, dùng **308** nếu URI mới lâu dài.

### Bài 12 — PATCH tạm thời

Client gửi PATCH kèm JSON Merge Patch, server muốn chuyển request tạm thời mà vẫn giữ PATCH và payload. Nên dùng 302 hay 307?

**Đáp án:** **307**, kèm kiểm tra body có thể gửi lại và endpoint đích hiểu đúng patch media type/conditional headers.

### Bài 13 — DELETE và method conversion

Một redirect engine tự đổi mọi method (kể cả DELETE) thành GET khi nhận 301/302. Có hợp lý không?

**Đáp án:** **Không.** Không được áp ngoại lệ POST→GET cho tất cả method. Điều này có thể thay đổi nghiêm trọng ngữ nghĩa request.

### Bài 14 — Body khi POST → GET

POST có JSON body, theo 302 client quyết định chuyển thành GET. Có nên giữ nguyên JSON body trên request GET mới?

**Đáp án:** **Không.** Khi chọn hành vi POST→GET, client bỏ body của POST trước đó; HTTP request mới phải được xây phù hợp với GET.

### Bài 15 — Content-Length sai

Client đổi POST thành GET nhưng giữ **Content-Length: 25** dù request mới không có body. Đây có phải cách an toàn không?

**Đáp án:** **Không.** Header mô tả framing/content cũ không còn đúng. Phải xây request mới nhất quán với method và body hiện tại.

### Bài 16 — Content-Type của body cũ

POST có **Content-Type: application/json**, 302 được theo thành GET không có body. Có bắt buộc giữ Content-Type cũ không?

**Đáp án:** **Không.** Content-Type mô tả body content; khi body cũ bị bỏ, client phải điều chỉnh/bỏ các content-specific headers thích hợp.

### Bài 17 — 405 ở endpoint mới

Client POST **/v1/orders**, nhận 301 Location **/v2/orders**, rồi nhận **405 Allow: POST** ở endpoint mới. Nguyên nhân có thể là gì?

**Đáp án:** Client có thể đã đổi POST thành GET khi theo 301, còn endpoint mới chỉ hỗ trợ POST. Trace method từng hop; nếu muốn giữ POST, cân nhắc 308.

### Bài 18 — Redirect.NEVER trong Java

Java HttpClient dùng **Redirect.NEVER** nhận 302 với Location. Nó có tự gửi GET đến Location không?

**Đáp án:** **Không.** Ứng dụng nhận response đầu và có thể đọc Location; muốn theo phải có policy/cơ chế khác.

### Bài 19 — Java NORMAL và method

Java HttpClient dùng **Redirect.NORMAL**; response cuối có status 200. Có thể suy ra request đích chắc chắn là GET chỉ từ status 200 không?

**Đáp án:** **Không.** Cần kiểm tra status các hop và method server thực nhận, theo chính sách client và phiên bản Java. Response cuối không đủ chứng minh method.

### Bài 20 — curl -L và POST

curl dùng **--data** để POST, thêm **-L** theo redirect 302. Có thể kiểm tra method mới bằng cách nào?

**Đáp án:** Xem output **-v** của từng hop, đối chiếu request lines hoặc response body từ endpoint đích phản ánh method; không chỉ dựa vào cờ **--data** của request đầu.

### Bài 21 — --post302

Tùy chọn curl **--post302** dùng để làm gì?

**Đáp án:** Nó yêu cầu curl duy trì POST qua redirect **302** theo cách điều khiển behavior của curl, thay vì chuyển POST thành GET theo hành vi mặc định tương ứng. Nó không biến server status 302 thành 307.

### Bài 22 — Bẫy -X POST

Vì sao **-X POST -L --data ...** có thể gây nhầm khi kiểm tra method conversion?

**Đáp án:** **-X** ép custom method trong curl và có thể khiến request line trông vẫn là POST khi các quy tắc redirect/body khác đã can thiệp. Nên dùng **--data** bình thường, kiểm tra verbose và chỉ dùng tùy chọn đặc thù khi cần.

### Bài 23 — curl -I

Vì sao **curl -I** không đủ để kiểm tra POST sau 301/302?

**Đáp án:** Vì **-I** thường gửi **HEAD**, không phải POST. Trường hợp HEAD không phản ánh ngoại lệ POST→GET.

### Bài 24 — Cache của 301

Server đã sửa Location của 301, nhưng browser vẫn đến URL cũ trong cache. Có thể có nguyên nhân gì?

**Đáp án:** 301 có thể đã được browser/proxy/CDN cache hoặc ghi nhớ theo chính sách; kiểm tra freshness, cache directives và chain thực tế trước khi kết luận server đang sai.

### Bài 25 — Cache của 302

302 với **Cache-Control: public, max-age=60** có thể được cache không?

**Đáp án:** **Có thể**, khi các điều kiện HTTP caching được đáp ứng. Temporary không đồng nghĩa không cache.

### Bài 26 — Location tương đối

Client POST **https://example.com/docs/old**, nhận 302 **Location: next**. URL đích là gì?

**Đáp án:** **https://example.com/docs/next**. Method mới vẫn phải xét status/client policy; URI resolution và method conversion là hai vấn đề khác nhau.

### Bài 27 — Location đổi origin

Client POST có Authorization tới **api.example.com**, nhận 302 Location **//other.example.net/new**. Có được copy token sang request mới không?

**Đáp án:** **Không được copy tùy tiện**. URI này đổi host sau resolution, nên phải xét chính sách credentials/cross-origin; có thể làm lộ token nếu tự copy.

### Bài 28 — Reverse proxy TLS loop

Browser HTTPS, gateway chuyển HTTP nội bộ, backend liên tục trả 301 Location cùng HTTPS URL. Thay 301 bằng 302 đã sửa gốc lỗi chưa?

**Đáp án:** **Chưa.** Nguyên nhân là backend hiểu nhầm scheme public. Cần sửa cấu hình/proxy trust; đổi status có thể chỉ đổi behavior cache/method, không giải quyết loop.

### Bài 29 — Retry và idempotency

Client gửi POST tạo thanh toán, response bị mất, client retry hoặc replay sau redirect. 307/308 có tự ngăn thu tiền hai lần không?

**Đáp án:** **Không.** Redirect status không tự tạo tính idempotent cho nghiệp vụ. Cần cơ chế idempotency theo hợp đồng API và xử lý trạng thái giao dịch chính xác.

### Bài 30 — Chọn đúng mã theo yêu cầu

Lựa chọn status phù hợp nhất cho bốn tình huống:

~~~text
A. Chuyển URL đọc tài liệu lâu dài, chủ yếu GET.
B. Tạm chuyển một POST và bắt buộc giữ POST.
C. Chuyển endpoint PUT lâu dài và bắt buộc giữ PUT.
D. POST hoàn tất, muốn browser GET trang biên nhận.
~~~

**Đáp án:** A → **301** (308 cũng có thể phù hợp); B → **307**; C → **308**; D → **303**. Cả bốn vẫn cần Location hợp lệ và chính sách client/cache/bảo mật phù hợp.

## 20. Tổng kết

~~~text
              Server muốn redirect?
                       |
                       v
            Đích để xem kết quả sau POST?
                    /         \
                  Có          Không
                  |             |
                 303     URI mới lâu dài?
                           /       \
                         Có        Không
                         |           |
                  Cần giữ method?  Cần giữ method?
                     /    \          /    \
                   Có    Không      Có    Không
                   |       |         |       |
                  308     301       307     302
~~~

**Bốn kết luận cốt lõi:**

1. **301 là lâu dài, 302 là tạm thời** về quan hệ URI. Sự khác biệt này không tự quyết định method mới.
2. **Với 301 và 302, user agent có thể đổi POST thành GET.** Đây là hành vi được phép để tương thích lịch sử, **không phải nghĩa vụ của mọi client**. Nếu client đã chọn POST→GET thì body và content-specific fields của POST không được sao chép nguyên sang GET.
3. **Dùng 303 khi cần GET để xem kết quả; 307/308 khi cần giữ method.** “Giữ method” không bảo đảm body replay thành công hay thao tác được retry an toàn.
4. **Xem toàn bộ redirect chain**, gồm method, target URI, Location, headers, body, cache, TLS, origin, credentials và reverse proxy. URL đích đúng nhưng method sai vẫn có thể dẫn đến 405, dữ liệu mất hoặc hành vi nghiệp vụ không đúng.

### Bảng ghi nhớ một trang

| Bạn muốn gì? | Chọn gì? | Cẩn thận |
|---|---|---|
| Thay URI lâu dài, chủ yếu GET | **301** | Cache/ghi nhớ redirect, Location hợp lệ |
| Đổi vị trí tạm thời, chủ yếu GET | **302** | POST có thể đổi thành GET |
| Sau POST cần xem kết quả bằng GET | **303** | Phân biệt với 201 Created |
| Chuyển URI tạm thời và giữ method | **307** | Body replay, origin, credentials |
| Chuyển URI lâu dài và giữ method | **308** | Migration client, cache, body replay |

HTTP client-server đúng ngữ nghĩa đòi hỏi **status nói rõ ý định**, **Location xác định đúng URI đích**, và **client xây request tiếp theo đúng method, body cùng các ràng buộc bảo mật**. Khi hệ thống chuyển POST sai thành GET, bước kiểm tra hiệu quả nhất là **truy vết method ở từng hop**, không đổi status theo cảm giác.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): mục 15.4 về 301, 302, 303, 307, 308, method conversion và Location.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cacheability, freshness, cache key, Vary, 301/302 caching.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI reference, relative resolution, path/query và fragment.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, framing và HTTP/1.1 message.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers và ngữ nghĩa HTTP/2.
- [Fetch Standard](https://fetch.spec.whatwg.org/): redirect status, request method, body và browser fetch policies.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): các loại redirect và method behaviors.
- [Java SE API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect policy của Java client.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): resolve Location URI reference.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): tạo status và Location trong controller.
- [curl manual](https://curl.se/docs/manpage.html): **--location**, **--post301**, **--post302**, **--max-redirs**, **--verbose**.
- [NGINX — Rewrite Module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): return redirect status ở reverse proxy.






