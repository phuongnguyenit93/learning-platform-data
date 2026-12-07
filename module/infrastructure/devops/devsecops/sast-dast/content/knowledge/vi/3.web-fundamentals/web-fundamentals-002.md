# URL, tham số đường dẫn, query string, request body và kiểu nội dung

## 1. Vì sao cần nắm rõ các thành phần của HTTP request?

Trong ứng dụng web, dữ liệu người dùng có thể đi vào qua **đường dẫn URL**, **query string**, **request body**, **HTTP header**, cookie và nhiều nguồn khác. Hiểu chính xác từng thành phần là nền tảng để thiết kế API, xử lý đầu vào và kiểm thử bảo mật:

- Với **SAST (Static Application Security Testing)**, người đọc cần xác định nơi dữ liệu đi vào chương trình (source), cách dữ liệu được kiểm tra hoặc biến đổi và thao tác nhạy cảm cuối cùng (sink). Các công cụ như Semgrep, CodeQL có thể hỗ trợ việc này.
- Với **DAST (Dynamic Application Security Testing)**, người kiểm thử cần hiểu request thực tế gửi dữ liệu ở đâu để quan sát phản hồi, kiểm tra phạm vi quét và giải thích cảnh báo từ các công cụ như OWASP ZAP.
- Trong **CI/CD**, cùng một API có thể được gọi với nhiều đường dẫn, tham số, body và kiểu nội dung; cấu hình kiểm thử phải phản ánh hành vi thật của ứng dụng.

Mục tiêu của bài: đọc được một URL và HTTP request, phân biệt tham số đường dẫn với query string và body, hiểu vai trò **Content-Type** và **Accept**, rồi nhận ra các lỗi xử lý đầu vào thường dẫn đến phát hiện SAST/DAST. Kiến thức dưới đây dùng cho cả ứng dụng frontend, backend và API.

## 2. Bức tranh tổng thể: một URL và một request hoàn chỉnh

Xét URL ví dụ:

~~~text
https://api.example.test:8443/v1/users/u42/orders?status=paid&limit=20#summary
\____/   \______________/\___/\_________________/\___________________/\_____/
 scheme         host      port       path               query          fragment
~~~

Đây là các bộ phận có ý nghĩa khác nhau:

| Thành phần | Giá trị ví dụ | Vai trò |
| --- | --- | --- |
| **Scheme** | https | Chỉ giao thức dùng để truy cập; HTTPS truyền HTTP qua TLS. |
| **Host** | api.example.test | Định danh máy chủ/tên miền đích; việc định tuyến còn phụ thuộc DNS, reverse proxy và cấu hình hệ thống. |
| **Port** | 8443 | Cổng kết nối được chỉ định; nếu bỏ qua, HTTPS thường dùng 443 và HTTP thường dùng 80. |
| **Path** | /v1/users/u42/orders | Xác định tài nguyên hoặc route trên máy chủ. |
| **Query** | status=paid&limit=20 | Truyền các cặp tên–giá trị, thường dùng cho bộ lọc, phân trang, tìm kiếm hoặc tùy chọn xử lý. |
| **Fragment** | summary | Dùng ở phía client để tham chiếu vị trí/trạng thái trong tài liệu; **không được gửi trong HTTP request-target thông thường**. |

Khi trình duyệt gửi một yêu cầu HTTP/1.1 đến URL trên, dòng request có dạng:

~~~http
GET /v1/users/u42/orders?status=paid&limit=20 HTTP/1.1
Host: api.example.test:8443
Accept: application/json
~~~

Lưu ý **#summary** không xuất hiện trong request gửi đến server. Server không thể dựa vào fragment trong URL để xác thực quyền truy cập hoặc đưa ra quyết định nghiệp vụ. Trong HTTP/2 và HTTP/3, request được biểu diễn bằng cơ chế khác với dòng văn bản HTTP/1.1, nhưng sự phân biệt **path + query** và **fragment phía client** vẫn giữ nguyên.

Một request khác có thể đồng thời sử dụng tham số đường dẫn, query string **và** body:

~~~http
POST /v1/users/u42/orders?dry_run=true HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Authorization: Bearer <example-token>

{
  "items": [
    {"sku": "BK-101", "quantity": 2}
  ],
  "note": "Giao trong giờ hành chính"
}
~~~

Trong ví dụ này:

- **u42** là một đoạn đường dẫn mà bộ định tuyến có thể diễn giải là mã người dùng.
- **dry_run=true** nằm trong query string và có thể được ứng dụng hiểu là yêu cầu mô phỏng, chưa lưu đơn hàng.
- **items** và **note** là dữ liệu trong request body có định dạng JSON.
- **Content-Type: application/json** mô tả kiểu nội dung của body được gửi; **Accept: application/json** thể hiện kiểu phản hồi mà client mong muốn.
- **Authorization** là một header riêng dùng để mang thông tin xác thực trong ví dụ; header này không thay thế việc kiểm tra quyền của u42.

Tên route, tên tham số và ý nghĩa **dry_run** đều do ứng dụng quy định, không phải tính năng tự có của HTTP. Dữ liệu nhập từ mọi nguồn này đều cần được coi là **không đáng tin cậy** cho đến khi được kiểm tra theo ngữ cảnh sử dụng.

## 3. URL, đường dẫn và tham số đường dẫn (path parameters)

### 3.1. Path và path parameter không phải cùng một khái niệm

HTTP truyền một **đường dẫn**. Khái niệm **tham số đường dẫn** là cách framework định nghĩa những đoạn biến đổi được trong route:

~~~text
Route khai báo:  /v1/users/:userId/orders/:orderId
Request path:   /v1/users/u42/orders/o798
Framework đọc:  userId = "u42", orderId = "o798"
~~~

Trong một backend dùng Express (Node.js), có thể hình dung:

~~~javascript
app.get("/v1/users/:userId/orders/:orderId", (req, res) => {
  const userId = req.params.userId;
  const orderId = req.params.orderId;
  // Tra cứu đơn hàng và xác minh người gọi có quyền truy cập.
});
~~~

**req.params** là cách Express biểu diễn dữ liệu đã tách từ path; không có header HTTP độc lập tên “path parameters”. Tương tự, framework khác có thể dùng tham số hàm, annotation hoặc object riêng.

Nên dùng path để biểu diễn **tài nguyên hoặc quan hệ phân cấp** có ý nghĩa ổn định, chẳng hạn **/users/u42/orders/o798**. Tuy nhiên, không có quy tắc HTTP bắt buộc mọi ID đều phải nằm trong path; thiết kế API cần nhất quán và rõ ràng với consumer.

### 3.2. Encoding và giải mã đường dẫn

Một số ký tự có ý nghĩa cấu trúc trong URL. **Percent-encoding** dùng dạng **%HH** (giá trị byte ở hệ thập lục phân) để biểu diễn dữ liệu trong thành phần URI, ví dụ:

| Dữ liệu | Biểu diễn thường gặp | Ý nghĩa |
| --- | --- | --- |
| Dấu cách | %20 | Mã hóa một byte space trong URL |
| Dấu / bên trong dữ liệu | %2F | Một số tầng proxy/router có thể giải mã hoặc chặn; cần kiểm tra hành vi thực tế |
| Dấu ? bên trong dữ liệu | %3F | Tránh bị hiểu là dấu mở đầu query |
| Dấu # bên trong dữ liệu | %23 | Tránh bị hiểu là dấu mở đầu fragment |
| Dấu + trong dữ liệu | %2B | Tránh nhầm với dấu cách trong một số quy ước giải mã form |

Nếu một giá trị Unicode được percent-encode, nó thường được chuyển thành các byte UTF-8 trước khi mã hóa. Không nên tự nối chuỗi tùy tiện cho URL phức tạp; hãy dùng API tạo URL của ngôn ngữ/framework, mã hóa đúng **thành phần** và tránh mã hóa/giải mã lặp.

**Góc nhìn bảo mật:** đường dẫn như **/files/../../private** hoặc các biến thể percent-encoded có thể liên quan đến **path traversal** khi backend dùng dữ liệu người dùng để dựng đường dẫn tệp. Phải kiểm tra ở tầng ứng dụng đích: chuẩn hóa đường dẫn, giới hạn trong thư mục được phép và kiểm tra quyền. Reverse proxy và backend không thống nhất về cách giải mã hoặc chuẩn hóa path có thể tạo ra lỗ hổng bỏ qua định tuyến/phân quyền. Đây là lý do quét DAST cần dựa trên cấu hình triển khai thực tế.

## 4. Query string và query parameters

Query bắt đầu sau dấu **?** trong URL và kết thúc trước fragment **#**, nếu fragment tồn tại:

~~~text
/v1/products?q=security%20book&page=2&sort=price&tag=devops&tag=appsec
             |_______________query string___________________________|
~~~

Ứng dụng thường phân tích query thành các tham số:

| Tên | Giá trị | Ý nghĩa do ứng dụng quy định |
| --- | --- | --- |
| q | security book | Tìm kiếm |
| page | 2 | Số trang |
| sort | price | Tiêu chí sắp xếp |
| tag | devops, appsec | Hai giá trị cùng tên, nếu backend hỗ trợ đa giá trị |

Query string là một **chuỗi**, không tự động mang kiểu số, boolean hay mảng. Backend phải định nghĩa rõ cách diễn giải **page=2**, **page=abc**, **page=0**, **page=-1** và các giới hạn tối đa. Một số framework xử lý các khóa lặp khác nhau: lấy giá trị đầu, giá trị cuối hoặc trả về mảng. Trường hợp **?role=user&role=admin** minh họa rủi ro **HTTP parameter pollution** khi proxy, bộ lọc và backend hiểu khác nhau.

**Dấu + và dấu cách:** trong dữ liệu kiểu **application/x-www-form-urlencoded**, **+** có nghĩa là dấu cách và **%2B** biểu diễn dấu cộng thật. Trong cú pháp URI tổng quát, dấu cộng không mặc nhiên là dấu cách; hành vi cụ thể phụ thuộc bộ phân tích query. Do đó, kết quả sau khi decode phải được kiểm tra thay vì dựa trên một giả định chung cho mọi ứng dụng.

Phân biệt các trạng thái:

~~~text
/search                  # không có tham số q
/search?q=               # có q, giá trị rỗng
/search?q                # có q, không có ký tự '='
/search?q=one&q=two      # q xuất hiện hai lần
/search?q=%252e%252e     # chuỗi sau một và hai lần decode khác nhau
~~~

Các trạng thái này **không nhất thiết tương đương**. Thiết kế API cần quy định rõ cái nào được chấp nhận, giá trị mặc định là gì và lỗi trả về ra sao.

**Không đưa mật khẩu, access token, mã khôi phục tài khoản hay dữ liệu nhạy cảm vào query string.** URL có thể xuất hiện trong lịch sử trình duyệt, log máy chủ/proxy, hệ thống phân tích và đôi khi thông tin chuyển hướng/referrer tùy chính sách. HTTPS bảo vệ nội dung đường truyền với bên thứ ba trên mạng nhưng không loại bỏ rủi ro từ nơi lưu URL và log của các hệ thống liên quan.

## 5. Request body: dữ liệu trong phần nội dung của request

Body là phần payload sau các header của HTTP request. Body **không phải** query string và cũng không phải một phần của URL. Body có thể là JSON, dữ liệu biểu mẫu, tệp nhị phân, văn bản hoặc một định dạng khác.

Trong API, **POST**, **PUT** và **PATCH** thường được dùng với body. Ngữ nghĩa chính xác phụ thuộc phương thức:

| Phương thức | Ý nghĩa HTTP khái quát | Ghi chú về body |
| --- | --- | --- |
| **GET** | Lấy biểu diễn của tài nguyên; được định nghĩa là phương thức safe | Không nên thiết kế API yêu cầu body của GET để xác định hành vi; body GET không có ngữ nghĩa chung được xác định và có thể bị một số tầng trung gian từ chối. |
| **POST** | Đề nghị máy chủ xử lý dữ liệu theo quy tắc của tài nguyên đích | Thường dùng JSON, form hoặc multipart. |
| **PUT** | Tạo/thay thế trạng thái biểu diễn của tài nguyên theo ngữ nghĩa PUT | Thường gửi biểu diễn tài nguyên đầy đủ theo hợp đồng API. |
| **PATCH** | Áp dụng một tập thay đổi lên tài nguyên | Định dạng thay đổi do API quyết định, ví dụ JSON Patch hay JSON Merge Patch. |
| **DELETE** | Yêu cầu xóa liên kết giữa URI đích và tài nguyên | Body DELETE không có ngữ nghĩa chung; không nên phụ thuộc vào body nếu hợp đồng và hạ tầng không hỗ trợ rõ ràng. |

Đặc tính **safe** không đồng nghĩa “không có log hay tác dụng phụ ở bất cứ đâu”, mà là client không yêu cầu thay đổi trạng thái theo ngữ nghĩa phương thức. **Idempotent** nghĩa là thực hiện cùng một yêu cầu nhiều lần có tác động dự định lên trạng thái máy chủ tương đương một lần; GET, PUT và DELETE là các phương thức được định nghĩa idempotent, còn POST nhìn chung không được bảo đảm.

### 5.1. Body JSON

~~~http
POST /v1/products HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "name": "Sách bảo mật web",
  "price": 150000,
  "tags": ["web", "security"],
  "active": true,
  "discount": null
}
~~~

JSON có các kiểu **string, number, boolean, null, array, object**. Backend cần kiểm tra kiểu, ràng buộc giá trị, giới hạn kích thước và quyền được phép cập nhật từng field. Ví dụ **price** phải là số hợp lệ và không âm; **active** phải được kiểm soát theo quyền nghiệp vụ nếu người dùng có thể sửa trạng thái sản phẩm.

Một lỗi phổ biến là **mass assignment**: backend nhận mọi field trong JSON và ghi trực tiếp vào model, vô tình cho phép client đặt **isAdmin**, **role** hay **ownerId**. Cách xử lý là **allowlist field** theo từng thao tác, kiểm tra dữ liệu theo schema và phân quyền độc lập với nội dung body.

### 5.2. Body biểu mẫu URL encoded

~~~http
POST /login HTTP/1.1
Host: app.example.test
Content-Type: application/x-www-form-urlencoded

username=alice&remember=true&redirect=%2Fdashboard
~~~

Trong ví dụ này, body có cú pháp gần giống query string nhưng **nằm sau phần header**, không nằm trong URL. Dấu **&**, **=**, **+** và percent-encoding được diễn giải theo quy tắc biểu mẫu. Ứng dụng có thể nhận cả query và form body cùng lúc; không nên âm thầm gộp nguồn khi cùng tên tham số mà chưa xác định ưu tiên.

### 5.3. Body multipart/form-data để gửi tệp

~~~http
POST /v1/avatar HTTP/1.1
Host: app.example.test
Content-Type: multipart/form-data; boundary=----DemoBoundary

------DemoBoundary
Content-Disposition: form-data; name="description"

Ảnh đại diện
------DemoBoundary
Content-Disposition: form-data; name="avatar"; filename="photo.png"
Content-Type: image/png

<bytes-of-example-file>
------DemoBoundary--
~~~

**boundary** tách các phần của multipart và phải khớp với delimiter trong body. Ví dụ trên mô tả cấu trúc để đọc; với file thực, dùng client HTTP tạo multipart đúng byte và header thay vì tự dựng chuỗi thủ công.

Trường **filename** và **Content-Type** của từng phần đều do phía client cung cấp, nên **không đáng tin**. Kiểm tra tải tệp lên cần xét kích thước, tên tệp, phần mở rộng, định dạng thực tế, vị trí lưu, quyền truy cập và việc tệp có thể bị thực thi hay không.

## 6. Content-Type, Accept và các header dễ nhầm

### 6.1. Content-Type mô tả dữ liệu đang gửi

**Content-Type** là header mô tả media type của nội dung trong HTTP message. Ở **request**, nó giúp server chọn parser và kiểm tra dữ liệu. Ở **response**, nó giúp client biết cách diễn giải nội dung server trả về.

| Media type | Dùng trong tình huống | Điều cần nhớ |
| --- | --- | --- |
| **application/json** | API gửi/nhận JSON | Body vẫn phải được parse và validate; header không bảo đảm nội dung là JSON hợp lệ. |
| **application/x-www-form-urlencoded** | Biểu mẫu tên–giá trị | Dùng quy tắc form encoding; dấu + thường biểu diễn dấu cách. |
| **multipart/form-data** | Biểu mẫu gồm nhiều phần, thường có upload | Bắt buộc có boundary đúng khi trao đổi các phần. |
| **text/plain; charset=utf-8** | Văn bản thuần | Charset là tham số mô tả bảng mã; dữ liệu vẫn cần kiểm tra giới hạn. |
| **text/html; charset=utf-8** | Tài liệu HTML | Khi phản hồi HTML, phải chú ý ngữ cảnh escape để tránh XSS. |
| **application/octet-stream** | Dữ liệu nhị phân tổng quát | Không đủ để khẳng định một file thực sự có định dạng an toàn. |
| **application/xml** | Payload XML ở API hỗ trợ XML | Nếu cho phép XML, parser phải cấu hình an toàn, đặc biệt đối với external entities. |
| **application/json-patch+json** | Tài liệu JSON Patch trong PATCH | Media type mô tả ngữ nghĩa của bản vá, không giống JSON tùy ý. |

Các media type có thể mang tham số sau dấu **;**, ví dụ **charset=utf-8** hoặc **boundary=...**. Không nên dùng tên file để thay thế kiểm tra **Content-Type**, cũng không nên tin tuyệt đối header do client gửi.

### 6.2. Accept yêu cầu kiểu phản hồi mong muốn

~~~http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

**Accept** thể hiện những định dạng phản hồi mà client chấp nhận, có thể kèm mức ưu tiên. **Content-Type** của response cho biết định dạng thực tế được trả về:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"name":"Sách bảo mật web"}
~~~

Hai header này xử lý **hai chiều khác nhau**:

| Header | Chiều thông tin | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Request Content-Type** | Client → Server | “Tôi gửi body ở định dạng nào?” |
| **Request Accept** | Client → Server | “Tôi muốn nhận response ở những định dạng nào?” |
| **Response Content-Type** | Server → Client | “Body trả về thực tế thuộc định dạng nào?” |

Một server có thể trả **415 Unsupported Media Type** khi không hỗ trợ định dạng body mà client gửi; có thể trả **406 Not Acceptable** khi không thể tạo biểu diễn phù hợp với **Accept**. Việc trả status cụ thể tùy hợp đồng API và chiến lược xử lý lỗi. **400 Bad Request** hoặc **422 Unprocessable Content** có thể được sử dụng cho những loại lỗi dữ liệu khác nhau; cần xác định ý nghĩa trong API thay vì mặc định mọi lỗi parse hay validate đều giống nhau.

**Content-Encoding** (ví dụ gzip) mô tả cách nén/mã hóa nội dung để truyền, **khác** với media type của Content-Type. **Transfer-Encoding** liên quan đến cách truyền message ở những phiên bản HTTP hỗ trợ cơ chế này; cũng không phải cách phân loại JSON hay multipart.

### 6.3. Content-Type sai và khác biệt giữa các tầng

Hai request có cùng dữ liệu dạng ký tự nhưng Content-Type khác nhau có thể được parser xử lý hoàn toàn khác:

~~~http
POST /v1/items HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"count":2}
~~~

~~~http
POST /v1/items HTTP/1.1
Host: api.example.test
Content-Type: text/plain

{"count":2}
~~~

API chỉ chấp nhận JSON nên từ chối request thứ hai theo chính sách, thay vì tự đoán nội dung và bỏ qua hợp đồng. Lỗi cấu hình có thể làm gateway, WAF và backend chọn các parser khác nhau. Trong DAST, người kiểm thử quan sát **request/response thực tế**, status code, header và cách hệ thống từ chối dữ liệu sai định dạng; trong SAST, người phân tích đọc middleware/parser và đường đi xử lý sau parse.

## 7. Cùng một tên trường ở nhiều vị trí: cần phân biệt nguồn

Ví dụ request sau chứa giá trị **id** ở nhiều nơi:

~~~http
PATCH /v1/users/u42?id=u43 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"id":"u44","displayName":"Alice"}
~~~

Đối với route **/v1/users/:id** của Express:

~~~javascript
app.use(express.json());

app.patch("/v1/users/:id", (req, res) => {
  const pathId = req.params.id;   // "u42"
  const queryId = req.query.id;   // "u43"
  const bodyId = req.body.id;     // "u44"
  // Chỉ dùng nguồn được hợp đồng API quy định; kiểm tra quyền trên tài nguyên đích.
});
~~~

Các giá trị này **không tự động giống nhau**, cũng không có quy tắc HTTP chung yêu cầu hệ thống ưu tiên giá trị nào. Lựa chọn phải được xác định trong thiết kế API. Trong ví dụ, server có thể quyết định ID tài nguyên cần cập nhật chỉ đến từ **path**, loại bỏ các trường **id** không mong muốn trong body và kiểm tra quyền truy cập của người gọi đối với **u42**.

Nếu mã ứng dụng trộn lẫn **req.params**, **req.query** và **req.body**, một người dùng có thể tìm cách tác động đến lựa chọn tài nguyên, logic xác thực hoặc phân quyền. Trong báo cáo SAST, phải ghi nguồn chính xác (path/query/body/header), thay vì viết mơ hồ “user input”.

## 8. Liên hệ trực tiếp với SAST, DAST và kiểm thử bảo mật web

### 8.1. Xác định source, sink và quy tắc xử lý

| Nguồn HTTP | Source thường thấy trong backend | Sink/rủi ro nếu xử lý sai | Biện pháp điển hình |
| --- | --- | --- | --- |
| Path parameter | Route params | Path traversal, truy cập đối tượng không được phép (IDOR/BOLA), SQL injection | Validate định danh, kiểm tra quyền đối tượng, dùng API truy vấn có tham số |
| Query string | Query parser | SQL injection, XSS, SSRF, open redirect, parameter pollution | Kiểm tra kiểu/giới hạn/allowlist, encode đúng ngữ cảnh, kiểm soát URL đích |
| JSON body | JSON parser / model binding | Mass assignment, injection, lỗi logic nghiệp vụ | Schema validation, field allowlist, kiểm tra quyền và ràng buộc nghiệp vụ |
| Form body | Form parser | Injection, trùng key, ghi đè giá trị | Xác định parser và quy tắc xử lý khóa lặp, validate theo schema |
| Multipart body | Upload parser | Ghi file nguy hiểm, path traversal qua filename, vượt giới hạn tài nguyên | Kiểm tra loại nội dung thực tế, kích thước, tên file và nơi lưu |
| Header/Cookie | Request headers, cookie parser | Tin tưởng header do client tự đặt, lỗi session/auth | Kiểm tra nguồn header đáng tin, xác thực và kiểm soát phiên |

**Ví dụ SQL injection:** nếu backend ghép **req.query.name** vào câu SQL dưới dạng chuỗi, SAST có thể phát hiện đường đi từ source đến sink. Sửa bằng câu truy vấn tham số hóa:

~~~javascript
// Ví dụ với driver PostgreSQL.
const name = req.query.name;
const result = await pool.query(
  "SELECT id, name FROM products WHERE name = $1",
  [name]
);
~~~

Tham số hóa ngăn dữ liệu người dùng trở thành cú pháp SQL. Vẫn cần kiểm tra kiểu/độ dài **name**, hạn mức truy vấn và quyền truy cập tài nguyên. Với **ID trong path**, dù câu SQL đã tham số hóa, server vẫn phải kiểm tra người gọi có quyền xem/sửa tài nguyên đích; parameterization không tự giải quyết lỗi phân quyền.

### 8.2. DAST cần nhìn thấy request thật

Khi dùng **OWASP ZAP** với ứng dụng lab/staging được cấp quyền, hãy xác định:

1. Scanner đã đến đúng **path** và endpoint chưa? Có route nào chỉ mở sau đăng nhập?
2. Scanner đã gửi đủ **query parameter** bắt buộc và các trường hợp giá trị rỗng, không hợp lệ chưa?
3. Endpoint cần body **JSON, form hay multipart**? Tool đã gửi đúng Content-Type và body chưa?
4. Token/phiên kiểm thử có quyền phù hợp không? Nếu thiếu xác thực, kết quả có thể chỉ bao phủ màn hình đăng nhập.
5. Có bằng chứng ở **request/response** cho phát hiện hay chỉ là giả thuyết cần xác minh thêm?

Một quét DAST trả về ít cảnh báo khi tất cả POST bị gửi thiếu body hoặc sai Content-Type **không chứng minh ứng dụng an toàn**. Nó chỉ cho thấy phép quét chưa tương tác đúng với các nhánh cần kiểm tra. Ngược lại, một cảnh báo khi gửi request sai định dạng có thể phản ánh hành vi được thiết kế (ví dụ **415**), cần đối chiếu ngữ cảnh trước khi kết luận có lỗ hổng.

### 8.3. Những điểm dễ bỏ sót khi xác minh kết quả

- **Phân quyền trên path ID:** thay ID trong môi trường lab với hai tài khoản được cấp phép, kiểm tra server trả về dữ liệu đúng chủ sở hữu.
- **Query key lặp:** kiểm tra hành vi với hai giá trị cùng tên và bảo đảm proxy/backend diễn giải thống nhất.
- **Khác biệt decode:** kiểm tra cách router và ứng dụng xử lý ký tự percent-encoded, dấu **/** và việc giải mã nhiều lần.
- **Kiểu dữ liệu JSON:** thử giá trị đúng hợp đồng và trường hợp sai kiểu, **null**, mảng thay vì chuỗi hoặc trường ngoài allowlist.
- **Content-Type mismatch:** xác minh request body sai định dạng có bị từ chối rõ ràng hay không.
- **Upload:** kiểm tra giới hạn kích thước, filename, loại nội dung thực và nơi lưu trong môi trường cô lập.
- **Log và bằng chứng:** che token, cookie, thông tin cá nhân và nội dung nhạy cảm trước khi lưu kết quả hoặc đưa vào báo cáo CI/CD.

Chỉ thử các tình huống trên đối với ứng dụng và tài khoản được phép kiểm tra; phép thử tự động hoặc active scan cần phù hợp với phạm vi, giới hạn tốc độ và dữ liệu thử.

## 9. Thực hành đọc request và đối chiếu backend

### 9.1. Thực hành với DevTools hoặc proxy

Mở một ứng dụng thử nghiệm do bạn kiểm soát. Trong **Network** của trình duyệt hoặc HTTP History của ZAP, chọn một request API và ghi lại:

1. Method và URL đầy đủ, sau đó tách **scheme**, **host**, **port**, **path**, **query**.
2. Các tham số đã được parse, trường có thể lặp, trường tùy chọn và giá trị mặc định.
3. Request headers, đặc biệt là **Content-Type**, **Accept** và cơ chế xác thực.
4. Request body: nội dung có hợp lệ với kiểu dữ liệu được công bố không?
5. Response status, **Response Content-Type** và body trả về.
6. Đường đi dữ liệu trong backend và vị trí cần validate, authorize, encode hoặc parameterize.

Để tự đối chiếu, hãy đánh dấu ba nguồn khác nhau trong ví dụ:

~~~http
POST /v1/users/u42/orders?coupon=SALE10 HTTP/1.1
Host: localhost:3000
Content-Type: application/json
Accept: application/json

{"items":[{"sku":"BK-101","quantity":2}],"coupon":"SALE20"}
~~~

Ở đây ID người dùng **u42** nằm trong path; coupon trong query là **SALE10** còn coupon trong body là **SALE20**. Hợp đồng API phải quy định rõ coupon từ đâu, hoặc yêu cầu loại bỏ trường thừa/mâu thuẫn. Không nên giả định framework sẽ tự chọn nguồn “đúng” cho mục đích bảo mật.

### 9.2. Thực hành gửi HTTP request

Khi đã có ứng dụng demo chạy tại **http://localhost:3000**, có thể dùng cURL trong shell tương thích với cú pháp bên dưới:

~~~bash
# GET với query đã được URL-encode theo quy tắc form.
curl -i --get \
  --data-urlencode "q=web security" \
  --data-urlencode "page=2" \
  "http://localhost:3000/v1/products"

# POST với JSON body và định dạng phản hồi mong muốn.
curl -i "http://localhost:3000/v1/products" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  --data '{"name":"Demo","price":150000}'

# POST cùng body nhưng cố tình dùng media type khác để quan sát hợp đồng API.
curl -i "http://localhost:3000/v1/products" \
  -H "Content-Type: text/plain" \
  --data '{"name":"Demo","price":150000}'
~~~

Các lệnh là ví dụ cho **ứng dụng lab tự dựng** và có thể trả lỗi 404/405 nếu demo không định nghĩa endpoint tương ứng; cần đối chiếu với route thực. Trong PowerShell, cú pháp quoting khác shell POSIX và tên gọi **curl** có thể là alias ở môi trường cũ; dùng **curl.exe** và điều chỉnh cách trích dẫn nếu cần.

So sánh ba kết quả: URL/request-target, header, cách parse và status trả về. Một API được thiết kế tốt thường có thông báo lỗi rõ khi thiếu/sai dữ liệu và không ghi dữ liệu trái hợp đồng. Không suy ra có hay không có lỗ hổng chỉ từ một response code.

### 9.3. Bảng mẫu ghi nhận kết quả

| Phép thử | Input | Kỳ vọng theo hợp đồng API | Điều quan sát và bằng chứng |
| --- | --- | --- | --- |
| Query hợp lệ | page=2 | Phân trang 2 | URL, response, mã trạng thái |
| Query sai kiểu | page=abc | Từ chối hoặc xử lý lỗi có quy định | Thông báo lỗi, log kiểm thử nếu có |
| Query trùng key | role=user&role=admin | Có quy tắc xử lý nhất quán | Giá trị backend nhận, quyết định phân quyền |
| JSON hợp lệ | price=150000 | Parser nhận số và kiểm tra ràng buộc | Status, dữ liệu được ghi trong lab |
| JSON sai kiểu | price="abc" | Báo lỗi validate | Request/response đã che dữ liệu nhạy cảm |
| Sai Content-Type | text/plain với JSON text | Từ chối nếu API chỉ hỗ trợ JSON | Status 415 hoặc chính sách lỗi công bố |
| Path ID ngoài quyền | /users/u99 | Từ chối truy cập nếu người gọi không có quyền | Kết quả với test account được cấp phép |

## 10. Bài tập tự kiểm tra

**Bài 1.** Với URL:

~~~text
https://shop.example.test:9443/api/items/123?color=blue&color=red#reviews
~~~

Hãy trả lời: giá trị port là bao nhiêu? Path là gì? Có bao nhiêu tham số **color**? Server có nhận **reviews** trong HTTP request-target không?

**Bài 2.** Một endpoint **POST /register** nhận body JSON nhưng client gửi **application/x-www-form-urlencoded**. Việc body nhìn giống JSON có khiến server bắt buộc phải parse JSON không? HTTP status nào thường được dùng để phản ánh media type không được hỗ trợ?

**Bài 3.** API dùng route **/users/:id**, backend nhận thêm trường **id** trong JSON body. Nêu nguy cơ nếu code chọn ID từ body để xác định đối tượng được sửa và cách ngăn lỗi.

**Bài 4.** Một lần quét ZAP không phát hiện lỗi ở API sau đăng nhập, nhưng scanner không có test user và toàn bộ endpoint yêu cầu xác thực trả 401. Vì sao không thể kết luận API đã được kiểm tra đầy đủ?

**Đáp án gợi ý:**

1. Port **9443**; path **/api/items/123**; hai giá trị color; fragment **reviews** không được gửi trong HTTP request-target thông thường.
2. Không. Server có thể từ chối kiểu nội dung không được hỗ trợ bằng **415 Unsupported Media Type** theo hợp đồng API.
3. Có thể cập nhật nhầm tài nguyên hoặc bỏ qua kiểm tra quyền theo path ID. Cần chọn nguồn ID theo hợp đồng, không cho phép field ID trái phép trong body và kiểm tra quyền trên tài nguyên đích.
4. Scanner chưa đi qua luồng đã xác thực; chưa có bằng chứng bao phủ chức năng yêu cầu quyền. Cần cấu hình xác thực và tình huống kiểm thử được phép trước khi đánh giá.

## 11. Ghi nhớ khi học tiếp SAST/DAST

- **URL** mô tả vị trí và tham số trong **path/query**; **fragment** phục vụ client và không nằm trong request-target gửi đi thông thường.
- **Path parameter** được framework trích ra từ đường dẫn; **query parameter** được phân tích từ chuỗi sau **?**; **request body** là payload riêng của HTTP message.
- **Content-Type** khai báo media type của body đang gửi/nhận; **Accept** mô tả media type phản hồi mà client chấp nhận.
- Mọi nguồn đầu vào đều cần kiểm tra cú pháp, kiểu dữ liệu, giới hạn và quyền truy cập theo ngữ cảnh. Cần dùng API an toàn tại sink, ví dụ truy vấn SQL tham số hóa hay escape khi xuất HTML.
- **SAST** giúp tìm đường đi dữ liệu từ source đến sink trong mã; **DAST** giúp kiểm tra ứng dụng xử lý request thực tế như thế nào. Cả hai phụ thuộc vào phạm vi, cấu hình và xác minh kết quả.
- Khi thiết kế kiểm tra trong **CI/CD**, cần gửi request theo đúng path, query, định dạng body, Content-Type và trạng thái xác thực của API; ghi lại phần đã và chưa được kiểm thử.
