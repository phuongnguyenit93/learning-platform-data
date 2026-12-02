# HTTP, yêu cầu, phản hồi và tính không lưu phiên của giao thức

Khi mở một trang web, người dùng có thể chỉ thấy nút **Đăng nhập**, danh sách khóa học hoặc kết quả tìm kiếm. Đằng sau giao diện, trình duyệt và máy chủ thường trao đổi nhiều **yêu cầu HTTP (HTTP requests)** và **phản hồi HTTP (HTTP responses)**. Mỗi yêu cầu mô tả phương thức, tài nguyên, những thông tin kèm theo và đôi khi có cả dữ liệu gửi lên; mỗi phản hồi cung cấp mã trạng thái, siêu dữ liệu và có thể có nội dung trả về.

Một đặc điểm quan trọng là HTTP được thiết kế theo mô hình **không lưu phiên ở cấp giao thức (stateless)**: về mặt ngữ nghĩa, máy chủ không bắt buộc phải nhớ nội dung của các yêu cầu trước để hiểu từng yêu cầu mới. Tuy vậy, trang web vẫn có thể đăng nhập, lưu giỏ hàng, theo dõi phiên học hoặc cá nhân hóa nội dung bằng **cookie, token, session store, cơ sở dữ liệu và các cơ chế tầng ứng dụng**. Do đó, **stateless HTTP không có nghĩa ứng dụng web không thể lưu trạng thái**.

Bài nằm trong chương **Mạng và Internet**, thuộc **COMPUTER_SCIENCE_FUNDAMENTALS**. Mục tiêu là xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời nối các khái niệm với cách chương trình tương tác qua mạng, hệ điều hành, cơ sở dữ liệu và những hệ thống thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả vai trò của **HTTP** trong kiến trúc web và phân biệt nó với **TCP, QUIC, TLS, DNS và IP**.
2. Phân tích các thành phần chính của **HTTP request** và **HTTP response**.
3. Đọc một thông điệp HTTP/1.1 dạng văn bản và nhận biết sự khác nhau ở HTTP/2, HTTP/3.
4. Giải thích **URL, origin, host, path, query, fragment** và cách chúng liên quan tới request target.
5. Chọn **GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS** theo đúng ý nghĩa.
6. Phân biệt **safe**, **idempotent**, **cacheable** và tác động tới retry.
7. Diễn giải những nhóm mã trạng thái **1xx–5xx** và mã phổ biến trong API.
8. Nhận biết vai trò của những header như **Content-Type, Accept, Authorization, Host, Cache-Control, ETag, Cookie và Set-Cookie**.
9. Phân biệt **message body**, representation, media type và mã hóa nội dung.
10. Giải thích **statelessness** của HTTP mà không nhầm với kết nối TCP được tái sử dụng.
11. Phân biệt **session cookie**, session server-side, bearer token và các giới hạn bảo mật.
12. Phân tích cache, conditional request, ETag và phản hồi **304 Not Modified**.
13. Hiểu những khác biệt thực hành giữa HTTP/1.1, HTTP/2 và HTTP/3.
14. Giải thích HTTPS, TLS, proxy/CDN và những ranh giới tin cậy.
15. Xây dựng và gọi một HTTP API mẫu bằng Python tiêu chuẩn.
16. Xử lý JSON, độ dài dữ liệu, lỗi đầu vào và mã trạng thái phù hợp.
17. Nhận diện các rủi ro **CSRF, CORS, token leak, log nhạy cảm, retry trùng lặp**.
18. Lập luận về timeout, latency, idempotency key và backpressure.
19. Chọn chiến lược thiết kế API giúp hệ thống dễ kiểm thử, mở rộng và giám sát.
20. Hoàn thành các bài tập đọc thông điệp, thiết kế endpoint và phân tích tình huống thực tế.

## 2. HTTP là gì?

**Hypertext Transfer Protocol (HTTP)** là giao thức ở tầng ứng dụng cho việc trao đổi những thông điệp có ngữ nghĩa **yêu cầu – phản hồi**. HTTP được sử dụng rộng rãi cho trang web, API, tải tệp và nhiều dịch vụ trên Internet.

Ở mô hình thông dụng:

1. **Client** tạo yêu cầu.
2. Yêu cầu được gửi tới hệ thống có khả năng xử lý tài nguyên đích.
3. **Server** trả phản hồi, gồm trạng thái và các thông tin phù hợp.
4. Client xử lý phản hồi, có thể hiển thị giao diện hoặc phát sinh yêu cầu tiếp theo.

~~~mermaid
sequenceDiagram
    participant C as Trình duyệt / API client
    participant S as HTTP server
    C->>S: GET /courses HTTP/1.1
    S-->>C: 200 OK + dữ liệu khóa học
    C->>S: GET /courses/42 HTTP/1.1
    S-->>C: 200 OK + dữ liệu chi tiết
~~~

Đây là **mô hình trao đổi ở cấp ứng dụng**, không phải cam kết mọi yêu cầu đi trực tiếp tới duy nhất một máy chủ. CDN, reverse proxy, load balancer và cache có thể tham gia trên đường đi.

### 2.1. HTTP trao đổi cái gì?

HTTP chủ yếu trao đổi **thông điệp có cấu trúc**, gồm metadata và phần nội dung tùy chọn. Nội dung có thể là HTML, JSON, ảnh, PDF, byte nhị phân hoặc dữ liệu được biểu diễn bằng các định dạng khác.

### 2.2. HTTP không phải ngôn ngữ lập trình

HTTP chỉ xác định cách trao đổi thông điệp và ngữ nghĩa của phương thức/trạng thái. Server có thể được triển khai bằng Python, Java, Go, Rust, JavaScript hoặc ngôn ngữ khác.

### 2.3. HTTP không phải định nghĩa của REST

HTTP có thể được dùng cho RESTful API, RPC, GraphQL, truyền tệp và các mô hình khác. **REST là phong cách kiến trúc**, không phải tên khác của HTTP.

## 3. HTTP nằm ở đâu trong hệ thống mạng?

Một cách nhìn đơn giản:

~~~text
Ứng dụng:        HTTP / API / HTML / JSON
Bảo vệ kết nối:  TLS (thường với HTTPS)
Vận chuyển:      TCP (HTTP/1.1, HTTP/2 thường dùng)
                  QUIC trên UDP (HTTP/3)
Mạng:            IP và những cơ chế định tuyến
Liên kết:        Ethernet, Wi-Fi và công nghệ khác
~~~

### 3.1. TCP không phải HTTP

TCP cung cấp một **luồng byte đáng tin cậy, có thứ tự** theo hợp đồng truyền tải. Nó không tự biết “GET /courses” là yêu cầu lấy danh sách khóa học; ý nghĩa ấy thuộc HTTP.

### 3.2. HTTPS là gì?

**HTTPS** thường biểu thị HTTP được bảo vệ bằng **TLS** trên đường truyền phù hợp. TLS giúp xác thực đầu cuối theo mô hình chứng chỉ/niềm tin và bảo vệ bí mật, toàn vẹn của dữ liệu trên kết nối mà nó bao phủ.

HTTPS **không tự xác nhận rằng nội dung JSON là đúng về nghiệp vụ**, cũng không bảo đảm một proxy hoặc server hợp lệ không được phép đọc dữ liệu sau khi giải mã.

### 3.3. HTTP/3 sử dụng QUIC

HTTP/3 thường chạy trên **QUIC**, một giao thức truyền tải xây trên UDP với các cơ chế như bảo mật TLS 1.3 tích hợp, quản lý luồng và phục hồi mất gói. Không nên khẳng định **mọi phiên bản HTTP đều chạy trên TCP**.

### 3.4. DNS có vai trò gì?

DNS có thể giúp tìm địa chỉ mạng tương ứng với tên miền. Nhưng HTTP tự nó không phải DNS, và không phải mọi request HTTP đều cần một truy vấn DNS mới: có thể có DNS cache, địa chỉ IP trực tiếp, proxy hoặc những cơ chế phát hiện dịch vụ khác.

## 4. Mô hình request–response

Một yêu cầu điển hình gồm:

- **Phương thức** (method): client muốn làm gì theo ngữ nghĩa HTTP?
- **Đích yêu cầu**: tài nguyên hoặc đường dẫn nào?
- **Phiên bản/giao thức**: HTTP/1.1, HTTP/2, HTTP/3...
- **Header fields**: siêu dữ liệu về yêu cầu, nội dung, xác thực, cache...
- **Content/body**: nội dung tùy chọn, chẳng hạn JSON của yêu cầu tạo mới.

Một phản hồi điển hình gồm:

- **Status code**: kết quả xử lý theo ngữ nghĩa HTTP.
- **Header fields**: kiểu nội dung, cache, cookie, định dạng...
- **Content/body**: dữ liệu phản hồi nếu phản hồi có nội dung theo quy tắc liên quan.

~~~mermaid
flowchart LR
    C["Client"] -->|"Method + target + fields + content"| S["Server"]
    S -->|"Status + fields + content"| C
~~~

### 4.1. Request có luôn chứa body không?

Không. GET thường không có request content trong cách dùng phổ biến. POST/PUT/PATCH thường gửi dữ liệu, nhưng ý nghĩa của content phụ thuộc phương thức và tài nguyên.

### 4.2. Response có luôn chứa body không?

Không. Ví dụ **204 No Content**, **304 Not Modified**, phản hồi cho phương thức HEAD và những trường hợp khác có quy tắc về việc không truyền nội dung. Không được giả định cứ có status 2xx là server luôn trả JSON.

### 4.3. Header không phải payload

Header truyền metadata theo giao thức; body/content có thể chứa dữ liệu ứng dụng. Việc nhét dữ liệu nhạy cảm vào một header tùy ý không tự làm nó an toàn hoặc tránh bị log.

## 5. Một request HTTP/1.1 dạng văn bản

Ví dụ client yêu cầu danh sách khóa học:

~~~http
GET /api/courses?page=2&limit=10 HTTP/1.1
Host: learning.example
Accept: application/json
User-Agent: StudyClient/1.0

~~~

Các dòng có ý nghĩa:

| Phần | Giá trị trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| Method | GET | Yêu cầu lấy representation của tài nguyên |
| Request target | /api/courses?page=2&limit=10 | Đường dẫn và tham số truy vấn |
| Version | HTTP/1.1 | Cú pháp thông điệp HTTP/1.1 |
| Host | learning.example | Thông tin authority/host cho đích |
| Accept | application/json | Client ưu tiên/cho phép JSON |
| User-Agent | StudyClient/1.0 | Thông tin mô tả client |
| Dòng trống | Ngăn header và nội dung | Phần request content ở đây rỗng |

**Lưu ý:** Bản trình bày này dùng xuống dòng dễ đọc. Trên wire, HTTP/1.1 sử dụng quy tắc kết thúc dòng **CRLF**, không nên hiểu code fence là bản dump từng byte chính xác.

### 5.1. Host quan trọng ra sao?

Một IP có thể phục vụ nhiều tên miền. Trường Host của HTTP/1.1 cho biết host/authority được yêu cầu theo quy tắc của giao thức; nó cũng ảnh hưởng định tuyến virtual host.

Trong HTTP/2 và HTTP/3, thông tin authority thường được biểu diễn bằng pseudo-header **:authority**, không phải gửi nguyên xi dòng **Host:** như text trong ví dụ HTTP/1.1.

### 5.2. Query string có phải form body?

Không. Query là một phần URI/request target. Server có thể diễn giải **page=2&limit=10** theo hợp đồng API. Dữ liệu POST cũng có thể nằm ở query, body hoặc cả hai, tùy thiết kế.

## 6. Một response HTTP/1.1 dạng văn bản

Phản hồi đơn giản:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5
Cache-Control: no-store

Hello
~~~

Giải thích:

- **HTTP/1.1 200 OK**: status line trong HTTP/1.1, mã 200.
- **Content-Type**: cách diễn giải nội dung.
- **Content-Length: 5**: nội dung ví dụ gồm 5 byte ASCII.
- **Cache-Control: no-store**: chỉ thị cho cache không lưu thông điệp này theo ngữ nghĩa cache.
- **Hello**: phần nội dung phản hồi.

### 6.1. Reason phrase không quyết định ý nghĩa trạng thái

Trong HTTP/1.1, text **OK** theo sau 200 là reason phrase. Máy khách nên dựa vào **mã 200**, không phải dò một câu tiếng Anh cố định. HTTP/2/3 không gửi status line kiểu HTTP/1.1 như ví dụ.

### 6.2. Content-Length không luôn hiện diện

Cách xác định ranh giới thông điệp khác nhau theo phiên bản và kiểu truyền. HTTP/1.1 có quy tắc về **Content-Length**, **Transfer-Encoding** và những trường hợp không có content; HTTP/2/3 sử dụng framing riêng.

### 6.3. Header có phân biệt chữ hoa/chữ thường không?

**Tên trường header không phân biệt hoa/thường** theo HTTP. Tuy vậy, **giá trị** có thể có quy tắc riêng, nên không tùy tiện so sánh mọi header value không phân biệt hoa/thường.

## 7. URL, URI, origin và authority

Xem URL:

~~~text
https://learning.example:8443/api/courses/42?lang=vi&view=compact#reviews
~~~

Ta có:

| Thành phần | Giá trị | Vai trò |
| --- | --- | --- |
| Scheme | https | Giao thức/sơ đồ truy cập |
| Host | learning.example | Tên miền đích |
| Port | 8443 | Cổng dịch vụ được chỉ định |
| Path | /api/courses/42 | Đường dẫn tài nguyên |
| Query | lang=vi&view=compact | Tham số để server diễn giải |
| Fragment | reviews | Định danh vị trí phía client/tài liệu |

### 7.1. Fragment có được gửi trong HTTP request target không?

**Fragment sau dấu # không được gửi như một phần request target HTTP thông thường.** Nó được client/browser xử lý theo ngữ nghĩa URI và ứng dụng.

### 7.2. Origin là gì?

Trong ngữ cảnh web, **origin** thường được xác định bởi bộ ba **scheme, host và port**. Ví dụ:

- https://learning.example
- https://learning.example:8443

Là hai origin khác nhau vì cổng khác nhau.

### 7.3. Path không tự xác định quyền

URL **/api/users/42** không làm client tự được phép xem thông tin người dùng 42. Server phải kiểm tra quyền dựa trên danh tính và chính sách nghiệp vụ; việc client biết URL không phải bằng chứng được ủy quyền.

### 7.4. URL là dữ liệu đầu vào

Client có thể gửi path hoặc query không mong đợi: quá dài, sai mã hóa, trùng key, giá trị âm, ký tự đặc biệt. Server cần parse và validate thay vì tin rằng URL luôn đúng vì nó được tạo từ giao diện chính thức.

## 8. Phương thức HTTP: ý nghĩa hơn là tên

Các method thường gặp:

| Method | Ngữ nghĩa chính | Ví dụ API |
| --- | --- | --- |
| **GET** | Lấy representation hiện tại của tài nguyên | GET /courses/42 |
| **HEAD** | Lấy metadata tương tự GET nhưng không truyền response content | HEAD /courses/42 |
| **POST** | Yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa riêng | POST /enrollments |
| **PUT** | Tạo/thay thế trạng thái tài nguyên đích theo representation được gửi, tùy điều kiện | PUT /preferences/42 |
| **PATCH** | Yêu cầu sửa một phần tài nguyên theo định dạng patch | PATCH /profiles/42 |
| **DELETE** | Yêu cầu xóa liên kết/trạng thái tài nguyên đích theo ngữ nghĩa server | DELETE /sessions/current |
| **OPTIONS** | Tìm hiểu khả năng/giao tiếp của tài nguyên/đích | OPTIONS /api/courses |

### 8.1. GET không nên dùng cho tác dụng phụ nghiệp vụ có chủ đích

GET được xác định là **safe**: client không yêu cầu và không phải chịu trách nhiệm cho việc thay đổi trạng thái có ý nghĩa. Server vẫn có thể ghi log, thống kê hoặc cache, nhưng không nên thiết kế GET /charge-card khiến truy cập link tự thu tiền.

### 8.2. POST không mặc nhiên là “tạo mới”

POST có thể tạo tài nguyên, kích hoạt xử lý, tìm kiếm phức tạp hoặc gửi dữ liệu tới một hành động. Ngữ nghĩa chi tiết do tài nguyên API định nghĩa.

### 8.3. PUT không phải PATCH

PUT dùng representation của tài nguyên đích theo ngữ nghĩa thay thế/tạo trạng thái. PATCH biểu thị một **tập thay đổi** cần áp dụng. Định dạng patch như JSON Patch có quy tắc riêng; không phải mọi PATCH request đều gửi “JSON object chứa những field thay đổi”.

### 8.4. DELETE không bắt buộc xóa vật lý khỏi database

Server có thể hủy liên kết tài nguyên, đánh dấu trạng thái hoặc áp dụng chính sách lưu giữ, miễn API mô tả rõ. Không thể suy từ DELETE rằng mọi bản sao dữ liệu lập tức biến mất khỏi mọi backup.

## 9. Safe, idempotent và cacheable là ba thuộc tính khác nhau

| Thuộc tính | Ý nghĩa | Câu hỏi |
| --- | --- | --- |
| **Safe** | Phương thức có ngữ nghĩa chỉ đọc/không yêu cầu thay đổi trạng thái có ý nghĩa? | Gọi để xem có gây thao tác nghiệp vụ không? |
| **Idempotent** | Lặp nhiều yêu cầu giống nhau có cùng hiệu ứng dự kiến trên server như một lần, ở phạm vi ngữ nghĩa đó? | Retry có làm thay đổi trạng thái thêm không? |
| **Cacheable** | Phản hồi có thể được cache trong điều kiện giao thức/chính sách? | Có được tái sử dụng mà không gọi lại server không? |

### 9.1. Các method thường gặp

| Method | Safe | Idempotent theo ngữ nghĩa phương thức | Ghi chú |
| --- | --- | --- | --- |
| GET | Có | Có | Response có thể cache khi điều kiện cho phép |
| HEAD | Có | Có | Có tương tác với metadata/cache |
| OPTIONS | Có | Có | Dùng thăm dò khả năng |
| PUT | Không | Có | Gửi lại trạng thái mong muốn giống nhau |
| DELETE | Không | Có | Kết quả status có thể khác giữa các lần |
| POST | Không | Không được bảo đảm chung | Có thể xây idempotency theo API |
| PATCH | Không | Không được bảo đảm chung | Một patch cụ thể có thể idempotent |

**Idempotent không có nghĩa phản hồi của mỗi lần giống hệt nhau.** Ví dụ DELETE lần đầu có thể trả 204, lần sau 404, nhưng trạng thái tài nguyên sau các lần vẫn đáp ứng tính idempotent của hiệu ứng.

### 9.2. Logging và metric có làm mất idempotency không?

Những tác dụng phụ như log mỗi request vẫn có thể xảy ra khi GET/PUT được lặp lại. Phân loại safe/idempotent dựa vào **hiệu ứng được yêu cầu theo ngữ nghĩa của method**, không đòi mọi bit trong log toàn hệ thống bất biến.

### 9.3. Cacheability không chỉ nhìn method

GET thường có thể cache nếu đáp ứng quy tắc; POST cũng có những điều kiện cache nhất định theo giao thức nhưng **không nên mặc định cache POST trong API chung**. Header, mã status, dữ liệu người dùng và chính sách cache đều quan trọng.

## 10. GET và HEAD trong tình huống thực tế

Giả sử người học xem tài liệu:

~~~http
GET /lessons/42 HTTP/1.1
Host: learning.example
Accept: text/html

~~~

Server có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=60

<html><body>Lesson 42</body></html>
~~~

### 10.1. HEAD để hỏi metadata

~~~http
HEAD /lessons/42 HTTP/1.1
Host: learning.example

~~~

Phản hồi HEAD **không truyền content**, nhưng header mô tả kết quả có thể giống những header của GET trong điều kiện tương ứng, tùy các quy tắc áp dụng.

### 10.2. HEAD có ích khi nào?

- Kiểm tra tình trạng và metadata của tài nguyên.
- Xem Content-Type, ETag hoặc thời điểm sửa đổi.
- Giảm việc chuyển nội dung khi chưa cần tải.

### 10.3. Không giả định server luôn có đủ metadata

Một server có thể mất chi phí xử lý đáng kể để tạo metadata hoặc có cách triển khai HEAD khác nhau. HEAD giúp giảm **response body** truyền đi, nhưng không bảo đảm chi phí server bằng 0.

## 11. POST, PUT và PATCH: chọn theo hợp đồng

### 11.1. POST tạo ghi danh

~~~http
POST /api/enrollments HTTP/1.1
Host: learning.example
Content-Type: application/json
Accept: application/json

{"courseId":42}
~~~

Đây chỉ là **ví dụ cấu trúc**. Trên HTTP/1.1 thật, phần nội dung phải được framing hợp lệ bằng Content-Length hoặc cơ chế tương ứng khi cần; ví dụ rút gọn bỏ trường này để tập trung vào method và dữ liệu.

Server có thể trả:

~~~http
HTTP/1.1 201 Created
Location: /api/enrollments/981
Content-Type: application/json

{"id":981,"courseId":42,"status":"active"}
~~~

### 11.2. PUT đặt trạng thái mong muốn

~~~http
PUT /api/users/42/preferences HTTP/1.1
Host: learning.example
Content-Type: application/json

{"language":"vi","theme":"dark"}
~~~

Nếu API định nghĩa đây là representation đầy đủ của preferences, lặp lại cùng yêu cầu không có ý nghĩa cộng dồn thêm bản preferences.

### 11.3. PATCH áp dụng sửa đổi

~~~http
PATCH /api/users/42/preferences HTTP/1.1
Host: learning.example
Content-Type: application/merge-patch+json

{"theme":"light"}
~~~

Ví dụ dùng **JSON Merge Patch**, không phải “mọi PATCH đều xử lý JSON theo cách này”.

### 11.4. Chú ý tính idempotent

Một patch “đặt theme = light” có thể idempotent; một patch “tăng điểm thêm 10” có thể không. Phải đọc **ngữ nghĩa payload và API**, không chỉ tên PATCH.

## 12. Các nhóm mã trạng thái HTTP

Status code có ba chữ số, được nhóm theo chữ số hàng trăm:

| Nhóm | Ý nghĩa chung | Ví dụ |
| --- | --- | --- |
| **1xx** | Thông tin tạm thời | 100 Continue |
| **2xx** | Xử lý thành công theo ngữ nghĩa request | 200 OK, 201 Created, 204 No Content |
| **3xx** | Chuyển hướng hoặc cần dùng tài nguyên/cache theo quy tắc | 301, 302, 304, 307, 308 |
| **4xx** | Yêu cầu có vấn đề ở phía client theo phân loại HTTP | 400, 401, 403, 404, 409, 429 |
| **5xx** | Server hoặc đường xử lý phía server không đáp ứng được | 500, 502, 503, 504 |

### 12.1. Status không phải toàn bộ kết quả nghiệp vụ

Một endpoint trả HTTP 200 với nội dung **{"success":false}** có thể gây mơ hồ. Khi lỗi thể hiện qua HTTP semantics, nên chọn status phù hợp và body mô tả chi tiết ở mức không rò rỉ thông tin nhạy cảm.

### 12.2. Cùng một lỗi có thể có nhiều cách biểu diễn

API có thể khác nhau về dùng 400 hay 422 tùy hợp đồng, validation và framework. Điều quan trọng là **nhất quán, có tài liệu và giữ đúng ý nghĩa cơ bản của mã**.

## 13. Các mã 2xx và những trường hợp không có content

| Mã | Ý nghĩa thực hành |
| --- | --- |
| **200 OK** | Yêu cầu thành công, thông thường có representation hoặc kết quả |
| **201 Created** | Một hoặc nhiều tài nguyên đã được tạo |
| **202 Accepted** | Được chấp nhận để xử lý, **chưa có nghĩa đã hoàn tất** |
| **204 No Content** | Thành công và không truyền response content |
| **206 Partial Content** | Trả một phần representation theo yêu cầu range phù hợp |

### 13.1. 201 và Location

Khi tạo một enrollment, server có thể trả **201 Created** với **Location** trỏ đến tài nguyên mới. Đây là cách làm thông dụng giúp client tìm tài nguyên.

### 13.2. 202 cho công việc bất đồng bộ

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/jobs/job-123

{"jobId":"job-123","state":"queued"}
~~~

202 nói **đã nhận để xử lý**, không bảo đảm chấm bài xong hoặc email đã gửi. Client cần đường theo dõi trạng thái công việc, webhook hoặc cơ chế khác theo API.

### 13.3. 204 không nên đi với JSON body

Nếu xóa thành công và không có dữ liệu trả, 204 phù hợp. Client không nên cố parse JSON response content của 204.

### 13.4. 206 thường dùng cho tải từng phần

Client có thể dùng Range request với tài nguyên hỗ trợ; server có thể trả **206** và metadata như **Content-Range**. Việc hỗ trợ range và xử lý nhiều range cần theo hợp đồng cụ thể.

## 14. Các mã 3xx, redirect và cache validation

| Mã | Điểm cần nhớ |
| --- | --- |
| **301 Moved Permanently** | Chuyển hướng thường mang tính lâu dài |
| **302 Found** | Chuyển hướng tạm theo ngữ nghĩa lịch sử |
| **303 See Other** | Cho client truy cập URI khác, thường bằng GET |
| **304 Not Modified** | Representation được xác nhận chưa thay đổi cho cache; **không phải body mới** |
| **307 Temporary Redirect** | Chuyển hướng tạm và giữ nguyên method theo quy tắc |
| **308 Permanent Redirect** | Chuyển hướng lâu dài và giữ nguyên method theo quy tắc |

### 14.1. Vì sao 307/308 hữu ích?

Khi client POST dữ liệu, đổi phương thức thành GET một cách ngoài dự định có thể làm hỏng giao dịch. 307/308 được định nghĩa để giữ method khi chuyển hướng.

### 14.2. Không coi redirect là không có rủi ro

Nếu request chứa **Authorization**, cookie hoặc nội dung nhạy cảm, client phải xử lý redirect theo chính sách an toàn; không tùy tiện chuyển credentials sang origin khác.

### 14.3. 304 không phải “máy chủ lỗi”

304 biểu thị client/cache có thể sử dụng representation đã lưu khi điều kiện cache phù hợp. Nó thường xuất hiện sau request có **If-None-Match** hoặc **If-Modified-Since**.

## 15. Các mã 4xx cho API

| Mã | Tình huống điển hình |
| --- | --- |
| **400 Bad Request** | Cú pháp hoặc đầu vào yêu cầu không hợp lệ |
| **401 Unauthorized** | Cần xác thực hợp lệ; về mặt thực hành thường là chưa được xác thực |
| **403 Forbidden** | Server từ chối cho phép thao tác |
| **404 Not Found** | Không tìm thấy tài nguyên hoặc server không muốn công bố sự tồn tại |
| **405 Method Not Allowed** | Tài nguyên có thể tồn tại nhưng method không được hỗ trợ ở đó |
| **409 Conflict** | Yêu cầu xung đột với trạng thái hiện tại |
| **412 Precondition Failed** | Điều kiện HTTP do client cung cấp không thỏa |
| **413 Content Too Large** | Nội dung yêu cầu vượt giới hạn server chấp nhận |
| **415 Unsupported Media Type** | Kiểu nội dung gửi không được hỗ trợ |
| **422 Unprocessable Content** | Hiểu cú pháp/kiểu nội dung nhưng không xử lý được chỉ dẫn |
| **429 Too Many Requests** | Client đã gửi quá nhiều yêu cầu theo chính sách giới hạn |

### 15.1. 401 và 403 không tương đương

Một yêu cầu chưa có hoặc có credentials không hợp lệ có thể nhận 401; yêu cầu đã xác định danh tính nhưng không đủ quyền thường nhận 403. Chọn mã theo chính sách bảo mật, tài nguyên và chuẩn API.

### 15.2. 405 nên có Allow

Với phản hồi 405, server cần thể hiện những method được phép theo quy tắc liên quan qua trường **Allow**.

### 15.3. 409 khác 412

- **409:** xung đột với trạng thái tài nguyên theo cách server diễn giải, ví dụ tài khoản đã ghi danh.
- **412:** một **HTTP precondition** như **If-Match** không thỏa khi server đánh giá điều kiện.

### 15.4. 429 và backpressure

429 có thể là một phần của **rate limiting/admission control**, nhưng không tự làm client giảm tốc nếu client không tuân theo giao thức retry.

## 16. Các mã 5xx và đường đi qua proxy

| Mã | Ý nghĩa thường gặp |
| --- | --- |
| **500 Internal Server Error** | Server gặp điều kiện ngoài dự kiến không thể hoàn tất request |
| **501 Not Implemented** | Server không hỗ trợ chức năng cần để xử lý request |
| **502 Bad Gateway** | Gateway/proxy nhận phản hồi không hợp lệ từ upstream |
| **503 Service Unavailable** | Tạm thời không sẵn sàng hoặc quá tải |
| **504 Gateway Timeout** | Gateway/proxy chờ upstream quá thời hạn phù hợp |

### 16.1. 502 và 504 thường liên quan reverse proxy

Một request có thể đi qua:

~~~text
Client -> CDN -> Load balancer -> API server -> Database
~~~

Nếu API server không trả kịp, proxy có thể tạo 504. Không nên kết luận browser bị lỗi chỉ từ status 504.

### 16.2. Phản hồi 500 không nên lộ stack trace nhạy cảm

Trong môi trường production, mã lỗi có thể kèm **request ID** và thông báo phù hợp; stack trace chi tiết nên nằm ở log nội bộ có kiểm soát.

### 16.3. Retry 5xx phải có điều kiện

Một số lỗi 5xx có thể tạm thời; nhưng **gửi lại một POST ghi dữ liệu** mà không có idempotency có thể tạo tác dụng phụ trùng lặp nếu lần đầu đã được xử lý trước khi phản hồi lỗi.

## 17. Header fields: metadata và hợp đồng

Header giúp client/server trao đổi thông tin về representation, xác thực, cache, định tuyến và điều kiện.

| Header | Dùng trong tình huống nào? |
| --- | --- |
| **Host** | Authority của request HTTP/1.1 |
| **Accept** | Client báo các media type phản hồi có thể tiếp nhận |
| **Content-Type** | Media type của nội dung gửi kèm |
| **Content-Length** | Độ dài nội dung/framing theo quy tắc phiên bản |
| **Accept-Encoding** | Client báo cách mã hóa nội dung có thể giải mã |
| **Content-Encoding** | Cho biết mã hóa đã áp dụng lên representation |
| **Authorization** | Credentials theo scheme xác thực |
| **WWW-Authenticate** | Server đưa challenge xác thực |
| **Cookie** | Client gửi các cookie phù hợp |
| **Set-Cookie** | Server chỉ thị lưu/cập nhật cookie |
| **Cache-Control** | Chỉ thị cache |
| **ETag** | Validator phiên bản của representation |
| **If-None-Match** | Điều kiện lấy lại nội dung nếu validator khác |
| **If-Match** | Điều kiện cập nhật khi validator phù hợp |
| **Location** | URI liên quan redirect hoặc tài nguyên mới |
| **Origin** | Nguồn gốc web request trong những tình huống browser |
| **Access-Control-Allow-Origin** | Một phần chính sách CORS trong phản hồi |

### 17.1. Header có thể lặp lại hoặc có nhiều giá trị

Không phải mọi header được phép gộp các dòng bằng dấu phẩy theo cùng cách. **Set-Cookie** là ví dụ quan trọng cần xử lý theo quy tắc riêng. Hãy dùng thư viện HTTP chuẩn thay vì tự viết parser header đơn giản.

### 17.2. Đừng nhầm tên header và giá trị

Tên header không phân biệt chữ hoa/thường, nhưng một giá trị như **Bearer abc...** hoặc parameter của media type phải được diễn giải theo quy tắc của chính trường ấy.

## 18. Content-Type, Accept và content negotiation

**Content-Type** mô tả kiểu nội dung của thông điệp hiện tại. **Accept** mô tả kiểu representation mà bên gửi request muốn/cho phép nhận.

Ví dụ:

~~~http
POST /api/reviews HTTP/1.1
Host: learning.example
Content-Type: application/json
Accept: application/json

{"lessonId":42,"rating":5}
~~~

### 18.1. JSON là chuỗi byte, không tự là đối tượng Python

Client serialize dữ liệu thành bytes JSON, server parse bytes thành cấu trúc dữ liệu theo thư viện/ngôn ngữ. Cần validate **kiểu, miền, kích thước, số lượng phần tử và quyền** sau khi parse.

### 18.2. Những media type thường gặp

- **text/html**: HTML.
- **text/plain; charset=utf-8**: văn bản thuần.
- **application/json**: JSON.
- **application/octet-stream**: dữ liệu nhị phân chung.
- **application/pdf**: tài liệu PDF.
- **multipart/form-data**: body nhiều phần trong các tình huống như upload form.

### 18.3. 415 và 406

- **415 Unsupported Media Type**: server không hỗ trợ kiểu nội dung request gửi.
- **406 Not Acceptable**: không có representation phù hợp với tiêu chí chấp nhận của request trong ngữ nghĩa tương ứng.

API không bắt buộc áp dụng 406 trong mọi trường hợp có Accept, nhưng cần **hợp đồng rõ** về nội dung trả.

### 18.4. Charset

Một số media type có charset parameter hoặc quy tắc mã hóa riêng. Với JSON thông thường trên web, UTF-8 là lựa chọn phổ biến và cần xử lý chính xác ở tầng byte.

## 19. Body, Content-Length và framing

Dữ liệu HTTP truyền trên mạng là **bytes**, nên server cần biết ranh giới thông điệp.

### 19.1. HTTP/1.1 và Content-Length

Ví dụ:

~~~http
POST /api/numbers HTTP/1.1
Host: learning.example
Content-Type: application/json
Content-Length: 13

{"a":1,"b":2}
~~~

Nội dung **{"a":1,"b":2}** có 13 byte ASCII theo ví dụ, vì thế Content-Length=13 là phù hợp. Nếu nội dung UTF-8 chứa ký tự nhiều byte, **không được lấy số ký tự Unicode làm số byte**.

### 19.2. Chunked transfer coding

HTTP/1.1 có cơ chế **Transfer-Encoding: chunked** để đóng khung content khi không dùng Content-Length tương ứng. Parser phải tuân thủ quy tắc framing và tránh các trường mâu thuẫn.

HTTP/2 và HTTP/3 có **framing riêng**, không sử dụng chunked transfer coding của HTTP/1.1.

### 19.3. Vì sao framing là vấn đề bảo mật?

Nếu proxy và server diễn giải ranh giới request không giống nhau, những lỗi như **HTTP request smuggling** có thể xuất hiện. Không nên tự viết parser HTTP/1.1 thiếu kiểm tra Content-Length/Transfer-Encoding và những trường hợp mơ hồ.

### 19.4. Không tin Content-Length vô điều kiện

Content-Length là metadata do peer gửi, cần được kiểm tra hợp lệ và giới hạn. Server phải đối phó với body thiếu byte, vượt kích thước, timeout và các hình thức gửi chậm nhằm chiếm tài nguyên.

## 20. Content-Encoding khác Transfer-Encoding

Hai header này nói về các tầng khác nhau:

| Header | Nội dung |
| --- | --- |
| **Content-Encoding: gzip** | Representation đã được mã hóa bằng gzip |
| **Accept-Encoding: gzip, br** | Client báo có thể hiểu một số mã hóa |
| **Transfer-Encoding: chunked** | Cách đóng khung truyền HTTP/1.1 |
| **Content-Type: application/json** | Kiểu nội dung sau khi giải mã mã hóa phù hợp |

### 20.1. Nén giúp gì?

Nén JSON/HTML có thể giảm lượng byte truyền, đổi lại chi phí CPU và bộ nhớ để nén/giải nén.

### 20.2. Rủi ro của payload nén

Một compressed body nhỏ có thể giải nén thành dữ liệu rất lớn (**decompression bomb**). Server cần giới hạn cả kích thước bytes truyền và **kích thước nội dung sau giải nén**, tùy API.

### 20.3. Nén không phải mã hóa bảo mật

Gzip/Brotli giảm kích thước; chúng không cung cấp bí mật hoặc xác thực. TLS phục vụ mục tiêu bảo mật đường truyền, còn compression là một biến đổi representation.

## 21. Tính không lưu phiên (stateless) của HTTP

**Stateless** ở cấp giao thức có nghĩa mỗi request có thể được diễn giải dựa trên thông tin của chính request và ngữ cảnh chung của tài nguyên/dịch vụ, mà không đòi một chuỗi trạng thái phiên HTTP bắt buộc được lưu giữa các request.

Ví dụ:

~~~text
Request 1: GET /api/courses/42
Response 1: 200 + dữ liệu

Request 2: GET /api/courses/42
Response 2: 200 + dữ liệu
~~~

Việc hiểu Request 2 không yêu cầu server bắt buộc ghi nhớ rằng client đã gửi Request 1.

### 21.1. Stateless không phải “server không lưu gì”

Server có thể có:

- Cơ sở dữ liệu khóa học.
- Session store.
- Cache.
- User accounts.
- Log và metrics.
- Rate-limit state.
- Trạng thái công việc nền.

Điểm then chốt là **HTTP không tự bắt buộc lưu trạng thái hội thoại của từng client để xử lý request mới**.

### 21.2. Stateless không có nghĩa mọi request đều độc lập về nghiệp vụ

Hai request có thể cùng thay đổi một tài nguyên database. Nếu nhiều client đồng thời ghi danh, vẫn cần transaction và quy tắc chống race. Không lưu trạng thái phiên HTTP **không làm biến mất state của tài nguyên**.

### 21.3. Stateless không bằng connectionless

HTTP/1.1 có thể giữ kết nối TCP để gửi nhiều request; HTTP/2 có thể multiplex nhiều stream trên một kết nối; HTTP/3 dùng QUIC. **Tái sử dụng kết nối truyền tải không phủ nhận tính stateless về ngữ nghĩa request**.

## 22. Cookie: cách gắn trạng thái vào các request

Một server có thể trả header **Set-Cookie**:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=opaque_value; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"authenticated":true}
~~~

Sau khi trình duyệt chấp nhận cookie theo chính sách, những request phù hợp có thể mang:

~~~http
GET /api/me HTTP/1.1
Host: learning.example
Cookie: session_id=opaque_value

~~~

### 22.1. Cookie lưu ở đâu?

Cookie được lưu và quản lý phía user agent/browser theo các quy tắc cookie. **Server không cần nhớ request trước chỉ để nhận Cookie header**, nhưng có thể dùng giá trị cookie để tra session server-side.

### 22.2. Cookie không nhất thiết là session ID

Cookie có thể giữ preference hoặc dữ liệu ứng dụng nhỏ khác; tuy nhiên dữ liệu nhạy cảm cần được xử lý theo chính sách bảo mật. **Cookie có thể bị client xem hoặc thay đổi** tùy thuộc thuộc tính và bối cảnh, nên không được coi một giá trị cookie do client gửi là đáng tin nếu thiếu xác thực/toàn vẹn.

### 22.3. Thuộc tính quan trọng

- **Secure:** cookie chỉ được gửi qua kênh phù hợp theo quy tắc secure transport (thường HTTPS).
- **HttpOnly:** không cho JavaScript truy cập cookie qua những API tài liệu thông thường, giảm rủi ro đánh cắp bằng một số kiểu XSS, nhưng không sửa được XSS nói chung.
- **SameSite:** tác động khi cookie được gửi trong các ngữ cảnh cross-site; không thay thế hoàn toàn bảo vệ CSRF.
- **Path/Domain:** phạm vi gửi cookie; **không phải cơ chế phân quyền nghiệp vụ**.
- **Max-Age/Expires:** kiểm soát hạn lưu cookie theo quy tắc browser.

### 22.4. Cảnh báo

**HttpOnly không ngăn trình duyệt tự gửi cookie** tới website tương ứng; vì thế nó không tự chống CSRF khi một request từ nguồn khác có thể khiến browser gửi cookie.

## 23. Server-side session: HTTP vẫn có thể stateless

Một kiến trúc session phổ biến:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as API server
    participant D as Session store / DB
    B->>A: POST /login + credentials
    A->>D: Tạo bản ghi phiên
    D-->>A: session_id
    A-->>B: Set-Cookie: session_id=...
    B->>A: GET /me + Cookie
    A->>D: Tra session và kiểm tra hạn/quyền
    D-->>A: user_id, session state
    A-->>B: 200 + hồ sơ được phép xem
~~~

### 23.1. Tính stateless nằm ở đâu?

Mỗi request mang **session identifier** qua cookie; server dùng nó để tra trạng thái phiên nếu cần. HTTP không duy trì một “phiên HTTP” bắt buộc trong giao thức, dù **ứng dụng chủ động duy trì session**.

### 23.2. Lợi thế

- Server có thể thu hồi/revoke session tập trung.
- Có thể lưu trạng thái phiên có chính sách và TTL.
- Cookie chỉ cần giữ opaque identifier, tránh chứa toàn bộ hồ sơ.

### 23.3. Đánh đổi

- Session store cần khả dụng và có thể trở thành nút thắt.
- Cần quản lý vòng đời và expiry.
- Có thể có vấn đề session fixation/hijacking nếu session ID và thiết lập cookie không đủ an toàn.
- Nhiều server cần có đường truy cập session store phù hợp hoặc một kiến trúc session nhất quán.

### 23.4. Đừng lưu session ID trong URL

Session ID ở query string dễ bị rò qua log, lịch sử, liên kết và các cơ chế quan sát khác. Cookie an toàn hoặc các cơ chế phù hợp hơn thường được ưu tiên.

## 24. Bearer token và API authentication

Một client có thể gửi:

~~~http
GET /api/me HTTP/1.1
Host: learning.example
Authorization: Bearer opaque_or_signed_token

~~~

Server kiểm tra token theo hợp đồng: chữ ký hoặc tra cứu, hạn dùng, audience, issuer, scope, trạng thái thu hồi và những điều kiện khác tùy loại token.

### 24.1. Token không tự biến mọi API thành an toàn

Một **bearer token** có đặc điểm: bên nào sở hữu token hợp lệ có thể sử dụng nó trong phạm vi quyền của token. Vì vậy cần tránh rò qua URL, log, analytics, lỗi console hoặc lưu trữ không an toàn.

### 24.2. JWT không phải tất cả token

**JWT** là một định dạng token có cấu trúc; nhiều hệ thống dùng token opaque. JWT có thể chứa claims được ký nhưng **chữ ký không tự mã hóa bí mật nội dung**, và server vẫn phải xác minh đúng thuật toán, khóa và claims.

### 24.3. Token không nhất thiết stateless tuyệt đối

Nếu hệ thống kiểm tra revocation, quyền thay đổi hoặc session state trong DB, token vẫn có thể dẫn tới một truy vấn trạng thái ở server. “Stateless token” là **lựa chọn thiết kế xác thực**, không phải quy định bắt buộc của HTTP.

### 24.4. Authentication và authorization khác nhau

- **Authentication:** ai đang gửi yêu cầu?
- **Authorization:** người ấy có được phép làm thao tác trên tài nguyên này không?

Một token xác thực hợp lệ **không có nghĩa người dùng được phép xem tài khoản của người khác**.

## 25. Cookie session so với bearer token

| Khía cạnh | Cookie session ID | Bearer token qua Authorization |
| --- | --- | --- |
| Bên gửi | Browser tự gửi cookie khi khớp chính sách | Client gửi header theo logic ứng dụng |
| Trạng thái server | Thường tra session store | Có thể kiểm tra cục bộ hoặc tra server |
| Rủi ro chính | Session hijack, CSRF trong mô hình liên quan | Token theft, rò log, dùng sai phạm vi |
| Hạn dùng | Cookie expiry + session TTL | Token expiry và chính sách issuer/server |
| Thu hồi | Xóa session server-side tương đối trực tiếp | Phụ thuộc loại token và cơ chế revocation |
| Lưu ở client | Browser cookie jar | Nơi lưu theo kiến trúc client |
| Bảo vệ | Secure, HttpOnly, SameSite, CSRF controls | TLS, scope/audience, bảo vệ token, vòng đời |

### 25.1. Không có lựa chọn luôn tối ưu

Browser web với session cookie có nhiều ưu điểm khi được cấu hình an toàn; API cho mobile/service-to-service có thể dùng bearer token hoặc cơ chế khác. Cần xét mô hình đe dọa, vòng đời và quyền hạn.

### 25.2. API cần kiểm tra quyền trên từng request

Dù dùng cookie hay token, **backend phải xác thực/ủy quyền từng request cần bảo vệ**. Không thể dựa vào việc một màn hình frontend đã ẩn nút.

### 25.3. Không tin giá trị user_id do client tự chọn

Nếu client gửi **/users/123**, server phải kiểm tra token/session có quyền thao tác trên 123. Chỉ việc gắn token hợp lệ không tự chứng minh quan hệ quyền giữa requester và object.

## 26. HTTP cache: giảm độ trễ và tải server

Một HTTP response có thể được lưu tạm ở trình duyệt, proxy hoặc CDN để giảm số lần phải truy cập server gốc.

~~~mermaid
flowchart LR
    B["Browser"] --> BC["Browser cache"]
    BC --> C["CDN / shared cache"]
    C --> O["Origin server"]
    O --> DB["Database"]
~~~

Khi representation phù hợp đã có và còn được phép sử dụng, một cache có thể đáp ứng request mà không cần origin tạo lại dữ liệu.

### 26.1. Vì sao cache có ích?

- Giảm latency trên đường mạng.
- Giảm băng thông tới origin.
- Giảm số query và CPU của server.
- Giúp phục vụ nhiều request hơn trong giới hạn tài nguyên.

### 26.2. Cache không phải database gốc

Dữ liệu cache có thể cũ và có vòng đời riêng. Không nên dùng cache như nơi duy nhất giữ dữ liệu nghiệp vụ quan trọng nếu không có cơ chế bền vững thích hợp.

### 26.3. Stateless request vẫn có cache state

Mỗi HTTP request có thể độc lập về giao thức, trong khi proxy/cache chủ động lưu các representation trước đó. **Tính stateless không cấm cache lưu dữ liệu**.

### 26.4. Không phải response nào cũng được cache

Quy tắc phụ thuộc method, status, header, credentials, shared/private cache và cách chọn cache key. Dữ liệu cá nhân cần chính sách đặc biệt để tránh lộ sang người dùng khác.

## 27. Cache-Control và phạm vi lưu trữ

Một số chỉ thị HTTP cache thường gặp:

| Chỉ thị | Ý nghĩa thực hành |
| --- | --- |
| **no-store** | Cache không được lưu request/response theo quy tắc tương ứng |
| **no-cache** | Có thể lưu nhưng **phải xác thực lại** trước khi tái sử dụng |
| **private** | Response dành cho cache riêng của client, không phù hợp shared cache |
| **public** | Có thể được lưu bởi shared cache khi những điều kiện liên quan cho phép |
| **max-age=N** | Freshness lifetime tính bằng giây |
| **s-maxage=N** | Quy tắc freshness cho shared cache trong những điều kiện tương ứng |
| **must-revalidate** | Khi stale, phải xác thực lại theo quy tắc thay vì dùng tùy tiện |
| **immutable** | Hướng dẫn client về representation được coi là không thay đổi trong thời hạn tươi |

### 27.1. no-cache không phải no-store

- **no-cache** không có nghĩa “cấm lưu mọi bản sao”; nó yêu cầu xác thực lại khi tái sử dụng theo điều kiện áp dụng.
- **no-store** hướng tới không lưu dữ liệu của giao dịch trong cache.

Đây là sự khác biệt rất quan trọng khi làm API có dữ liệu nhạy cảm.

### 27.2. Một tệp JS có hash trong tên

Ví dụ:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=31536000, immutable
Content-Type: application/javascript

/* Nội dung tài nguyên giả định */
~~~

Nếu URL gồm hash nội dung và mỗi lần đổi nội dung dùng URL mới, có thể đặt chính sách cache dài cho tài nguyên tĩnh.

### 27.3. Phản hồi người dùng

Với dữ liệu cá nhân, lựa chọn **Cache-Control: private** hoặc **no-store** tùy độ nhạy cảm và yêu cầu nghiệp vụ. **private** không tự ngăn browser lưu trên thiết bị dùng chung; **no-store** cũng không phải cơ chế bảo mật thay cho kiểm soát quyền và an toàn endpoint.

### 27.4. Thời hạn của cache phải phù hợp nghiệp vụ

Giá khóa học công khai có thể cache vài phút; trạng thái thanh toán hoặc quyền tài khoản có thể yêu cầu kiểm tra mới. Không nên áp một header cache giống nhau cho mọi endpoint.

## 28. ETag và conditional GET

**ETag** là một validator do server cung cấp để client/cache có thể kiểm tra representation đã lưu còn phù hợp không.

Lần đầu:

~~~http
GET /api/courses/42 HTTP/1.1
Host: learning.example

~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "course42-v7"
Cache-Control: private, max-age=0

{"id":42,"title":"Computer Science"}
~~~

Lần sau client đã có bản copy gửi:

~~~http
GET /api/courses/42 HTTP/1.1
Host: learning.example
If-None-Match: "course42-v7"

~~~

Nếu điều kiện tương ứng cho thấy representation chưa thay đổi, server có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "course42-v7"
Cache-Control: private, max-age=0

~~~

### 28.1. Vì sao 304 không có body representation mới?

Client/cache dùng representation đã lưu, kết hợp metadata cập nhật theo quy tắc HTTP. Điều này có thể tiết kiệm băng thông.

### 28.2. ETag không nhất thiết là hash nội dung

ETag là một opaque validator do server định nghĩa. Nó có thể dựa trên version, hash hoặc cơ chế khác; client không nên suy giải cấu trúc của nó.

### 28.3. Strong và weak ETag

Một **strong ETag** có ngữ nghĩa phù hợp với so sánh biểu diễn ở mức byte theo quy tắc; **weak ETag** có tiền tố **W/** và dùng cho những mục đích xác thực có ngữ nghĩa yếu hơn. Không nên dùng weak validator như strong precondition nếu chuẩn yêu cầu strong comparison.

### 28.4. Cache freshness và validation khác nhau

- **Freshness:** representation hiện có còn trong thời hạn được phép tái sử dụng không cần hỏi server.
- **Validation:** hỏi server liệu representation cũ có còn phù hợp không.

ETag hỗ trợ validation; max-age thể hiện chính sách freshness.

## 29. If-Match và optimistic concurrency control

ETag không chỉ giúp tiết kiệm băng thông. **If-Match** có thể bảo vệ cập nhật khi nhiều client chỉnh sửa cùng tài nguyên.

Tình huống:

1. Client A đọc hồ sơ version v7.
2. Client B đọc cùng version v7.
3. B sửa và lưu thành v8.
4. A định ghi lại dữ liệu đã chỉnh dựa trên v7.

Nếu A ghi đè không kiểm tra version, thay đổi của B có thể bị mất.

### 29.1. Cập nhật có điều kiện

~~~http
PUT /api/profiles/42 HTTP/1.1
Host: learning.example
Content-Type: application/json
If-Match: "profile-v7"

{"displayName":"Lan"}
~~~

Nếu representation hiện hành không còn khớp ETag v7 theo điều kiện If-Match, server có thể trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{"error":"resource_changed"}
~~~

### 29.2. Vì sao tốt hơn chỉ kiểm tra trên frontend?

Frontend có thể dựa trên dữ liệu đã cũ. **Điều kiện phải được kiểm tra và áp dụng nguyên tử ở nguồn dữ liệu có thẩm quyền**, ví dụ transaction hoặc conditional update trong database.

### 29.3. Không đồng nhất ETag HTTP với mọi cột version DB

ETag có thể được tạo từ version DB, nhưng cần bảo đảm phản hồi và thao tác cập nhật có cùng quan hệ nhất quán. Nếu representation thay đổi ngoài DB hoặc từ nhiều nguồn, thiết kế validator cần rõ ràng.

### 29.4. 412 khác 409

**412** phù hợp khi một HTTP precondition không đạt. **409** có thể dùng cho xung đột nghiệp vụ không gắn một precondition cụ thể, ví dụ ghi danh vượt số chỗ.

## 30. Content negotiation và Vary

Một URL có thể trả representation khác nhau tùy header:

~~~http
GET /api/courses/42 HTTP/1.1
Host: learning.example
Accept-Language: vi

~~~

Hoặc client khác:

~~~http
GET /api/courses/42 HTTP/1.1
Host: learning.example
Accept-Language: en

~~~

### 30.1. Rủi ro khi cache chỉ dựa vào URL

Nếu cache lưu bản tiếng Việt rồi trả cho request cần tiếng Anh mà không xét header liên quan, client nhận sai representation.

### 30.2. Header Vary

Server có thể trả:

~~~http
Vary: Accept-Language
~~~

Khi ấy cache biết việc chọn representation phụ thuộc vào giá trị request header ấy theo quy tắc cache.

### 30.3. Content negotiation không có nghĩa phải dùng nhiều biến thể

API có thể cố định chỉ trả JSON và ngôn ngữ theo tham số query. Điều quan trọng là **cache key và hợp đồng representation phải phản ánh những yếu tố thực sự làm đổi nội dung**.

### 30.4. Cẩn thận với Vary: Origin

Một server có chính sách CORS động theo Origin có thể cần **Vary: Origin** để shared cache không tái sử dụng sai bộ header CORS giữa các origin.

## 31. Same-Origin Policy và CORS

Trình duyệt áp dụng **Same-Origin Policy (SOP)** để hạn chế JavaScript từ một origin truy cập dữ liệu từ origin khác trong những tình huống bảo vệ web.

**Cross-Origin Resource Sharing (CORS)** là cơ chế dùng HTTP headers để server cho phép browser chia sẻ một số phản hồi cross-origin trong điều kiện phù hợp.

Ví dụ JavaScript ở **https://app.example** gọi API ở **https://api.example**: đây là hai origin khác nhau.

### 31.1. Phản hồi CORS

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example
Vary: Origin
Content-Type: application/json

{"items":[]}
~~~

Trình duyệt dùng header CORS để quyết định có cho script truy cập kết quả hay không theo quy tắc.

### 31.2. Preflight

Với những cross-origin requests không thuộc nhóm có thể gửi trực tiếp theo quy tắc CORS, browser có thể gửi **OPTIONS preflight** để hỏi trước về method/header được phép.

~~~http
OPTIONS /api/courses/42 HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type

~~~

Một phản hồi có thể chứa **Access-Control-Allow-Methods**, **Access-Control-Allow-Headers** và những trường khác theo hợp đồng CORS.

### 31.3. CORS không phải hệ thống authorization

Một client ngoài browser (ví dụ curl/server khác) có thể gửi request không bị chính sách CORS của browser cản theo cùng cách. **Backend vẫn phải xác thực và kiểm tra quyền**.

### 31.4. Credentials và wildcard

Khi browser sử dụng credentials trong cross-origin request, không thể tùy ý dùng **Access-Control-Allow-Origin: *** kết hợp với chính sách credentials cho phép truy cập theo quy tắc CORS. Phải thiết lập origin cụ thể/phù hợp và header liên quan.

### 31.5. CORS không thay thế CSRF

CORS điều khiển **JavaScript được đọc response hay không** trong những bối cảnh web; nó không tự bảo đảm mọi cross-site request gây tác dụng phụ đều bị chặn.

## 32. CSRF: vì sao cookie có thể tạo rủi ro?

**Cross-Site Request Forgery (CSRF)** xảy ra khi kẻ tấn công lợi dụng việc browser tự gửi credentials phù hợp tới một website, khiến website thực hiện hành động không được người dùng chủ đích.

Ví dụ ứng dụng dùng cookie session và endpoint:

~~~http
POST /api/change-email HTTP/1.1
Host: learning.example
Cookie: session_id=...

{"newEmail":"..."}
~~~

### 32.1. Kịch bản rủi ro

Người dùng đang đăng nhập. Họ mở một trang độc hại có thể kích hoạt một request tới ứng dụng, và browser có thể gắn cookie theo những quy tắc áp dụng.

Nếu server chỉ dựa vào sự có mặt của session cookie mà không có bảo vệ phù hợp, một thao tác thay đổi trạng thái có thể bị thực hiện ngoài ý muốn.

### 32.2. Các lớp phòng vệ

- **CSRF token** gắn với phiên/yêu cầu theo thiết kế.
- Thuộc tính cookie **SameSite** phù hợp.
- Kiểm tra **Origin/Referer** trong các tình huống phù hợp.
- Yêu cầu xác thực lại cho hành động nhạy cảm.
- Không dùng phương thức safe như GET để gây hành động thay đổi dữ liệu có chủ đích.

### 32.3. CORS không phải “bật lên là hết CSRF”

Một cross-origin request có thể được gửi trong nhiều ngữ cảnh mà browser không cho script đọc phản hồi. **Không đọc được response** không đồng nghĩa **không tạo được side effect**.

### 32.4. Vì sao không đưa CSRF token vào URL?

URL có thể xuất hiện trong log, lịch sử và các hệ thống quan sát. Nếu dùng token chống CSRF, cần truyền và lưu theo hợp đồng bảo mật phù hợp thay vì tùy tiện gắn vào query string.

## 33. XSS, cookie attributes và dữ liệu nhạy cảm

**Cross-Site Scripting (XSS)** là lỗi ứng dụng cho phép mã không đáng tin được thực thi trong ngữ cảnh trang web. XSS có thể làm attacker thao tác thay mặt người dùng trong phạm vi của trang, đọc dữ liệu JavaScript truy cập được và khai thác những quyền đã cấp.

### 33.1. HttpOnly có ích nhưng chưa đủ

HttpOnly hạn chế JavaScript đọc cookie qua những API thông thường. Nhưng JavaScript độc hại chạy trong origin có thể **gửi request đã được browser gắn cookie**, nên HttpOnly không tự sửa XSS hoặc bảo vệ mọi hành động.

### 33.2. Các lớp bảo vệ

- Escape output theo đúng ngữ cảnh HTML/attribute/JavaScript.
- Sanitization nghiêm ngặt khi chấp nhận HTML người dùng.
- Không ghép input chưa tin cậy thành HTML/script trực tiếp.
- Sử dụng **Content Security Policy (CSP)** phù hợp như một lớp bổ sung.
- Không lưu bearer token nhạy cảm ở nơi có thể dễ bị mã script không tin cậy đọc.
- Kiểm tra quyền ở server trên mọi thao tác quan trọng.

### 33.3. Log cũng có thể là nơi rò rỉ

Không ghi nguyên văn **Authorization**, session cookie, mật khẩu, mã OTP, reset token hoặc payload nhạy cảm vào log request thông thường.

### 33.4. Dùng HTTPS không sửa XSS

TLS bảo vệ đường truyền trong phạm vi kết nối, không ngăn một script độc hại đã chạy bên trong origin thao tác với ứng dụng.

## 34. HTTPS, TLS và ranh giới tin cậy

Khi truy cập **https://learning.example**, một kết nối bảo vệ TLS thường được thiết lập hoặc tái sử dụng theo cơ chế của client và transport trước khi thông điệp HTTP được trao đổi.

### 34.1. TLS bảo vệ những gì?

- **Bí mật** dữ liệu trên đoạn kết nối được bảo vệ.
- **Toàn vẹn** của những byte trao đổi trên đoạn đó.
- **Xác thực máy chủ** theo chain chứng chỉ, hostname và chính sách trust khi được triển khai đúng.

### 34.2. TLS termination ở reverse proxy

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS"| LB["Reverse proxy / LB"]
    LB -->|"HTTP hoặc TLS nội bộ"| S["Application server"]
    S --> DB["Database"]
~~~

Nếu TLS kết thúc tại reverse proxy, dữ liệu HTTP có thể được giải mã ở proxy và chuyển tới server qua một kết nối nội bộ theo cấu hình. Vì vậy câu **“đã dùng HTTPS nên dữ liệu được mã hóa xuyên suốt mọi service”** không tự đúng.

### 34.3. Trust proxy headers

Header như **X-Forwarded-For** hoặc **Forwarded** có thể mang thông tin client/proxy; nhưng nếu server tin một header do client ngoài tùy ý gửi, kẻ tấn công có thể giả thông tin nguồn.

Cần cấu hình **trusted proxies** và quy tắc lấy IP/host/scheme rõ ràng.

### 34.4. Chứng chỉ không thay authorization

TLS xác nhận một danh tính theo mô hình chứng chỉ, nhưng không tự bảo đảm người dùng A được phép đọc bản ghi của B. Phân quyền tài nguyên vẫn ở ứng dụng.

## 35. HTTP/1.1 và kết nối được tái sử dụng

HTTP/1.1 thường hỗ trợ **persistent connections** để gửi nhiều request/response trên một kết nối TCP khi điều kiện cho phép.

~~~text
TCP/TLS connection mở
  -> GET /courses
  <- 200
  -> GET /courses/42
  <- 200
Connection tiếp tục hoặc đóng theo quy tắc
~~~

### 35.1. Vì sao giữ kết nối có ích?

Thiết lập một kết nối mới có chi phí DNS/transport/TLS tùy bối cảnh. Tái sử dụng kết nối có thể giảm round-trip và overhead.

### 35.2. Connection persistence không làm HTTP có session bắt buộc

Hai request trên cùng TCP connection vẫn là **hai HTTP requests riêng** theo ngữ nghĩa. Ứng dụng không nên giả định “cùng socket = cùng người dùng đã đăng nhập” nếu không có giao thức bảo đảm riêng.

### 35.3. HTTP/1.1 pipelining và giới hạn thực tế

HTTP/1.1 có cơ chế gửi nhiều request trên một connection theo thứ tự nhưng response phải tuân theo yêu cầu thứ tự liên quan; **head-of-line blocking** và vấn đề tương thích khiến pipelining ít được dùng trong browser hiện đại so với HTTP/2 multiplexing.

### 35.4. Không nhầm Keep-Alive với session cookie

Keep-Alive liên quan **vòng đời kết nối truyền tải**. Cookie session liên quan **danh tính/trạng thái ứng dụng**. Hai thứ độc lập về mục đích.

## 36. HTTP/2: binary framing và multiplexing

HTTP/2 giữ phần lớn **ngữ nghĩa phương thức, status và header** của HTTP nhưng thay đổi cách biểu diễn thông điệp trên đường truyền.

Một số đặc điểm:

- **Binary framing** thay vì chỉ gửi toàn bộ request/response như những dòng text HTTP/1.1.
- **Streams** độc lập về mặt giao thức trên một kết nối.
- **Multiplexing:** nhiều request/response có thể được tiến triển xen kẽ.
- **Header compression (HPACK)** để giảm overhead header.
- Cơ chế flow control ở stream/connection theo quy tắc.

### 36.1. Pseudo-headers

Trong HTTP/2, các thông tin như method, scheme, authority, path và status được biểu diễn qua các trường như:

~~~text
:method: GET
:scheme: https
:authority: learning.example
:path: /api/courses
~~~

Phản hồi có thể có **:status: 200**. Đây là **ký pháp minh họa** của pseudo-header fields, không phải một bản dump text hợp lệ của wire format HTTP/2.

### 36.2. Multiplexing không loại bỏ mọi chờ đợi

HTTP/2 thường dùng TCP. Mất gói trên kết nối TCP có thể làm các byte thuộc nhiều HTTP/2 streams bị chờ khôi phục ở tầng transport, tạo một dạng **head-of-line blocking** ở TCP.

### 36.3. HTTP/2 không làm server có CPU vô hạn

Multiplexing giúp sử dụng kết nối hiệu quả, nhưng vẫn cần limit số stream, memory, request size và database concurrency.

### 36.4. Không dùng parser HTTP/1.1 để đọc raw HTTP/2

HTTP/2 có framing và header compression riêng; server/client phải dùng thư viện triển khai đúng phiên bản.

## 37. HTTP/3: QUIC và nhiều luồng độc lập

HTTP/3 mang ngữ nghĩa HTTP qua **QUIC**, thường trên UDP, với cơ chế transport và bảo mật riêng.

### 37.1. Một số đặc điểm chính

- QUIC tích hợp cơ chế bảo mật dựa trên TLS 1.3.
- Có các stream trong kết nối QUIC.
- Có cơ chế phục hồi mất gói và flow control.
- HTTP/3 dùng **QPACK** cho nén header.
- Có thể giảm ảnh hưởng **TCP-level head-of-line blocking giữa các stream** so với HTTP/2 trên TCP trong nhiều tình huống.

### 37.2. HTTP/3 không miễn nhiễm với tắc nghẽn

Mất gói vẫn cần phục hồi, băng thông vẫn hữu hạn, CPU và server vẫn có giới hạn. Một stream bị thiếu dữ liệu vẫn có thể phải chờ chính dữ liệu của nó.

### 37.3. Không đồng nhất “UDP = không đáng tin cậy” với QUIC

UDP nguyên thủy không cung cấp cơ chế tin cậy như TCP; QUIC xây những chức năng truyền tải đáng tin cậy và quản lý luồng ở tầng trên UDP.

### 37.4. Không hứa HTTP/3 luôn nhanh hơn

Kết quả phụ thuộc đường mạng, RTT, packet loss, phần cứng, proxy, kết nối cũ được tái sử dụng và implementation. Phải đo theo môi trường thực.

## 38. Range requests và tải từng phần

Một client có thể muốn tải một vùng byte của tài nguyên:

~~~http
GET /files/video.mp4 HTTP/1.1
Host: learning.example
Range: bytes=0-1023

~~~

Nếu server hỗ trợ và range hợp lệ, phản hồi có thể là:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1023/5000000
Content-Type: video/mp4
Content-Length: 1024

...1024 byte của tệp...
~~~

Dòng **...1024 byte của tệp...** chỉ là ký hiệu mô tả, không phải nội dung thực 1024 byte hay một thông điệp hoàn chỉnh khi sao chép nguyên văn.

### 38.1. Có ích khi nào?

- Tải tiếp tệp bị gián đoạn.
- Xem/seek video.
- Đọc một phần dữ liệu lớn.
- Truy xuất từng khối theo thiết kế ứng dụng.

### 38.2. 416 Range Not Satisfiable

Nếu range không hợp lệ hoặc nằm ngoài representation theo quy tắc, server có thể trả **416** cùng metadata phù hợp.

### 38.3. Phiên bản tệp thay đổi

Resume download từ offset cũ khi tệp đã đổi có thể làm dữ liệu ghép sai. Header **If-Range**, ETag hoặc một validator phù hợp có thể giúp ứng dụng kiểm tra điều kiện tải tiếp.

### 38.4. Range không phải quyền đọc tệp

Một client được phép tải 1024 byte đầu **không nhất thiết được phép tải toàn bộ tệp** nếu nghiệp vụ có chính sách giới hạn. Backend phải xác thực và xác định phạm vi tài nguyên cho từng request.

## 39. Thiết kế phản hồi lỗi dễ sử dụng

Một API nên có **mã trạng thái HTTP phù hợp** và nội dung lỗi có cấu trúc nhất quán.

Ví dụ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Invalid input","status":400,"detail":"limit must be between 1 and 100"}
~~~

### 39.1. Problem Details

**application/problem+json** là media type dùng cho một dạng mô tả vấn đề có cấu trúc. Ứng dụng có thể thêm các thuộc tính phù hợp để client xử lý.

### 39.2. Vì sao cần error code ổn định?

Client không nên phải phân tích một thông báo tiếng Việt/tiếng Anh tự do để biết loại lỗi. Có thể dùng **type URI**, error code hoặc những thuộc tính theo contract.

### 39.3. Không trả dữ liệu quá nhạy cảm

Không đưa stack trace, chuỗi kết nối database, password, bearer token hoặc chi tiết nội bộ không cần thiết ra response.

### 39.4. Request ID

Có thể gắn một request ID vào response/log để hỗ trợ điều tra. ID là **khóa tương quan**, không phải thông tin xác thực hay quyền truy cập.

### 39.5. Cần định nghĩa cả lỗi ở gateway

Một gateway có thể trả HTML hoặc lỗi riêng khi upstream không phản hồi, dù API nội bộ thường trả JSON. Client nên kiểm tra **status và Content-Type** trước khi parse JSON, kể cả khi kỳ vọng JSON.

## 40. Python HTTP server mẫu: request, response và JSON

Ví dụ dưới đây dùng thư viện chuẩn **http.server** để minh họa HTTP request handling. Nó cung cấp:

- **GET /health** trả JSON.
- **POST /sum** nhận hai số nguyên JSON và trả tổng.
- Giới hạn request body tối đa 4096 byte.
- Trả Content-Type/Content-Length nhất quán.
- Trả lỗi có status phù hợp.
- Không lưu session hoặc biến trạng thái nghiệp vụ giữa các request.

Môi trường: **Python 3.10+** trên máy cá nhân. Server chỉ bind vào **127.0.0.1** và cố ý đóng kết nối sau phản hồi để giảm độ phức tạp ví dụ.

~~~python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 4096

class DemoHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def respond(self, status, payload):
        raw = json.dumps(
            payload, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(raw)
        self.close_connection = True

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {"status": "ok"})
        else:
            self.respond(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/sum":
            self.respond(404, {"error": "not_found"})
            return

        media_type = self.headers.get("Content-Type", "")
        if media_type.split(";", 1)[0].strip().lower() != "application/json":
            self.respond(415, {"error": "unsupported_media_type"})
            return

        length_text = self.headers.get("Content-Length")
        if length_text is None:
            self.respond(411, {"error": "length_required"})
            return

        try:
            length = int(length_text)
        except ValueError:
            self.respond(400, {"error": "invalid_content_length"})
            return

        if length < 0:
            self.respond(400, {"error": "invalid_content_length"})
            return
        if length > MAX_BODY:
            self.respond(413, {"error": "body_too_large"})
            return

        raw = self.rfile.read(length)
        if len(raw) != length:
            self.respond(400, {"error": "incomplete_body"})
            return

        try:
            def reject_constant(value):
                raise ValueError("Non-standard JSON constant")

            data = json.loads(raw.decode("utf-8"), parse_constant=reject_constant)
        except (UnicodeDecodeError, ValueError):
            self.respond(400, {"error": "invalid_json"})
            return

        if not isinstance(data, dict):
            self.respond(422, {"error": "expected_object"})
            return

        a = data.get("a")
        b = data.get("b")
        if (
            type(a) is not int
            or type(b) is not int
            or abs(a) > 1_000_000
            or abs(b) > 1_000_000
        ):
            self.respond(422, {"error": "a_and_b_must_be_small_integers"})
            return

        self.respond(200, {"sum": a + b})

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), DemoHandler)
    print("Listening on http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
~~~

### 40.1. Vì sao tính stateless được minh họa?

Hàm POST /sum chỉ dựa vào **a, b của request hiện tại** để tính kết quả. Không có login session, biến counter dùng chung hoặc trạng thái hội thoại bắt buộc.

### 40.2. Vì sao dùng len(raw) thay cho len(text)?

**Content-Length** là số byte. JSON có thể có ký tự UTF-8 nhiều byte, vì vậy phải tính độ dài chuỗi bytes thực sẽ gửi.

### 40.3. Vì sao có giới hạn body?

Nếu không giới hạn, client có thể gửi payload rất lớn, làm tốn RAM/CPU và thời gian đọc. Giới hạn 4096 byte chỉ là một bảo vệ cơ bản của demo.

### 40.4. Vì sao kiểm tra type(a) is int?

Trong Python, **bool là một subclass của int**; dùng isinstance(True, int) trả True. Đối với hợp đồng yêu cầu số nguyên thực sự, kiểm tra type giúp loại trường hợp JSON true/false.

### 40.5. Đặc biệt lưu ý về ThreadingHTTPServer

Mỗi request có thể được phục vụ bởi thread khác nhau; nếu bổ sung state mutable dùng chung, cần đồng bộ phù hợp. Demo tránh state dùng chung để giữ bài học tập trung vào HTTP.

### 40.6. Giới hạn về an toàn và chuẩn giao thức

**Không dùng server minh họa này như HTTP server production.** Nó chưa có TLS, authentication, quota, request timeout toàn diện, giới hạn số connection/thread, logging bảo mật, reverse proxy phù hợp, chống request smuggling và bảo vệ trước client cố ý gửi body quá chậm. Parser framing phức tạp nên được giao cho server/library được duy trì và cấu hình đúng.

## 41. Gọi API mẫu bằng Python client

Khi server ở Mục 40 đang chạy, tạo một chương trình client riêng:

~~~python
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8000"

def call(request):
    try:
        with urlopen(request, timeout=3) as response:
            content_type = response.headers.get("Content-Type", "")
            raw = response.read()
            print("HTTP status:", response.status)
            print("Content-Type:", content_type)
            print("Body:", raw.decode("utf-8"))
    except HTTPError as error:
        print("HTTP error status:", error.code)
        print("Body:", error.read().decode("utf-8", errors="replace"))
    except URLError as error:
        print("Network error:", error.reason)

call(Request(BASE + "/health", method="GET"))

payload = json.dumps({"a": 3, "b": 5}).encode("utf-8")
call(Request(
    BASE + "/sum",
    data=payload,
    headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
    },
    method="POST",
))
~~~

### 41.1. Kết quả kỳ vọng

~~~text
HTTP status: 200
Content-Type: application/json; charset=utf-8
Body: {"status":"ok"}

HTTP status: 200
Content-Type: application/json; charset=utf-8
Body: {"sum":8}
~~~

### 41.2. HTTPError khác URLError

- **HTTPError** trong urllib thường biểu diễn phản hồi HTTP status lỗi như 4xx/5xx và vẫn có thể cung cấp response body.
- **URLError** liên quan các lỗi như không kết nối được server theo ngữ cảnh thư viện.

Không được đồng nhất **HTTP 404** với **TCP connection refused**.

### 41.3. Kiểm tra Content-Type trong client thật

Ví dụ trên in raw JSON để dễ xem. Client production nên kiểm tra status và media type rồi mới parse, đồng thời giới hạn response size và xử lý timeout, redirect, TLS phù hợp.

### 41.4. Không tự retry POST bừa bãi

Với POST /sum stateless chỉ tính toán, retry có thể ít rủi ro nghiệp vụ; nhưng với POST /payments, cần idempotency và chính sách phục hồi rõ vì lần đầu có thể đã có side effect.

## 42. Dùng curl để xem HTTP

Ví dụ gọi server cục bộ:

~~~bash
curl -i http://127.0.0.1:8000/health
~~~

Trong đó **-i** yêu cầu hiển thị header phản hồi cùng nội dung.

Gửi JSON:

~~~bash
curl -i -X POST http://127.0.0.1:8000/sum \
  -H 'Content-Type: application/json' \
  -d '{"a":10,"b":20}'
~~~

Ví dụ lỗi kiểu dữ liệu:

~~~bash
curl -i -X POST http://127.0.0.1:8000/sum \
  -H 'Content-Type: application/json' \
  -d '{"a":true,"b":20}'
~~~

Trường hợp cuối nên trả **422** theo quy tắc validation trong demo.

### 42.1. Quan sát response

Kiểm tra:

- Status code.
- Content-Type.
- Content-Length.
- Cache-Control.
- Response body có đúng hợp đồng không?

### 42.2. Đường truyền HTTP cục bộ

Server dùng **http://127.0.0.1**, không có TLS. Điều này chỉ phù hợp với demo cục bộ trong môi trường đáng tin. Khi triển khai qua mạng, cần HTTPS và kiểm soát quyền.

### 42.3. Không sao chép lệnh trực tiếp vào production

Địa chỉ cổng, dữ liệu, xác thực, TLS và chính sách log cần được thiết kế riêng. Token không nên được hardcode trong command lịch sử shell của máy dùng chung.

## 43. Đường đi một HTTP request thực tế

Một người dùng truy cập dashboard học tập:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant D as DNS / resolver
    participant P as CDN / reverse proxy
    participant A as API server
    participant DB as Database
    B->>D: Tìm thông tin địa chỉ tên miền (nếu cần)
    D-->>B: Kết quả phân giải
    B->>P: HTTPS GET /dashboard
    P->>A: Chuyển yêu cầu nếu không phục vụ từ cache
    A->>A: Xác thực / kiểm tra quyền
    A->>DB: Đọc dữ liệu học tập
    DB-->>A: Kết quả có thẩm quyền
    A-->>P: 200 + JSON/HTML
    P-->>B: Phản hồi HTTP
~~~

### 43.1. Những điểm có thể phát sinh độ trễ

- DNS lookup nếu cache miss.
- Thiết lập transport và TLS nếu chưa có connection phù hợp.
- Hàng đợi tại proxy/server.
- Xác thực token/session.
- Truy vấn database.
- Serialize nội dung JSON/HTML.
- Truyền byte về client.

### 43.2. Response status có thể được tạo ở nhiều tầng

Một 503 có thể do reverse proxy tạo khi upstream quá tải, không nhất thiết do handler API chủ động trả.

### 43.3. Stateless giúp mở rộng nhưng không miễn phí

Nếu mọi API worker đều có thể xác thực request và truy cập state dùng chung ở nơi phù hợp, load balancer có thể phân phối request qua nhiều worker mà không bắt buộc giữ nguyên một worker theo session.

Tuy nhiên **session store, database, rate limiter, cache invalidation và concurrency** vẫn cần quản lý đúng.

## 44. Timeout, retry và tính idempotent trong API

Một client gửi POST tạo đơn hàng rồi mất kết nối trước khi nhận phản hồi. Có ít nhất ba khả năng:

1. Server chưa nhận request.
2. Server nhận nhưng chưa xử lý xong.
3. Server đã commit thành công nhưng phản hồi thất lạc.

### 44.1. Timeout không xác nhận thao tác thất bại

**Timeout là thông tin về việc client không nhận kết quả đúng hạn**, không phải bằng chứng server chưa làm gì.

### 44.2. Với GET

GET có ngữ nghĩa safe/idempotent, nên trong nhiều tình huống client có thể retry phù hợp. Tuy nhiên retry hàng loạt vẫn tạo tải cho server và có thể gây quá tải.

### 44.3. Với POST có side effect

Cần idempotency key hoặc một cơ chế tương đương để server nhận biết các lần gửi lại đại diện cho **cùng một yêu cầu nghiệp vụ**.

Ví dụ:

~~~http
POST /api/orders HTTP/1.1
Host: learning.example
Idempotency-Key: order-req-7c2
Content-Type: application/json

{"courseId":42}
~~~

**Idempotency-Key** ở đây là header theo hợp đồng API/hạ tầng được sử dụng; không phải cứ thêm chuỗi bất kỳ là server tự có idempotency. Cần server lưu và kiểm tra key, payload, phạm vi, thời hạn và kết quả.

### 44.4. Backoff và jitter

Nếu nhiều client retry ngay cùng một lúc, tải có thể tăng đột biến. Một chính sách retry hợp lý thường cần:

- Số lần retry tối đa.
- Deadline tổng.
- Exponential backoff với jitter.
- Phân loại lỗi tạm thời/vĩnh viễn.
- Tôn trọng Retry-After khi phù hợp.
- Idempotency cho thao tác có tác dụng phụ.

### 44.5. Retry không thay thế transaction

Một transaction database bảo vệ tính nhất quán của dữ liệu ở nơi có thẩm quyền. Idempotency bảo vệ trước việc **thực hiện lặp lại yêu cầu nghiệp vụ**. Hai cơ chế giải quyết những vấn đề khác nhau.

## 45. Pagination, filtering và giới hạn tài nguyên

Một API danh sách có thể hỗ trợ:

~~~http
GET /api/courses?page=2&limit=20 HTTP/1.1
Host: learning.example
Accept: application/json

~~~

### 45.1. Vì sao cần giới hạn?

Nếu client được yêu cầu trả **toàn bộ 10 triệu khóa học**, server có thể cấp phát nhiều RAM, thực hiện query tốn kém và tạo response rất lớn.

### 45.2. Server nên validate

- **page** phải có miền giá trị phù hợp.
- **limit** có giá trị mặc định và mức tối đa.
- **sort** chỉ dùng những trường được phép.
- **filter** được parse và dùng trong truy vấn có tham số.
- Query cần có chỉ mục/phương án thực thi phù hợp nếu dữ liệu lớn.

### 45.3. Cursor pagination

Đối với tập dữ liệu thay đổi thường xuyên hoặc rất lớn, **cursor-based pagination** có thể tránh một số vấn đề về hiệu năng và trùng/bỏ item của offset pagination, nhưng cần thiết kế thứ tự ổn định và bảo vệ cursor khỏi sửa đổi tùy tiện.

### 45.4. Query không thay server-side validation

Client sửa URL hoàn toàn dễ dàng. Server không được tin giới hạn chỉ vì UI chọn limit tối đa 20.

## 46. Quan sát và gỡ lỗi HTTP

Một yêu cầu chậm có thể do mạng, proxy, ứng dụng hoặc database. Nên phân chia thời gian theo giai đoạn.

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| **Request rate** | Có bao nhiêu yêu cầu mỗi giây? |
| **Status distribution** | Tỷ lệ 2xx, 4xx, 5xx thế nào? |
| **p50/p95/p99 latency** | Phần đuôi độ trễ có tăng không? |
| **Ingress queue time** | Request chờ worker bao lâu? |
| **DB query time** | Database có là nút thắt? |
| **Connection pool wait** | Có phải chờ kết nối? |
| **Response size** | Dữ liệu trả quá lớn? |
| **Cache hit ratio** | Bao nhiêu yêu cầu được phục vụ từ cache? |
| **Timeout/retry rate** | Có retry storm hay downstream lỗi? |
| **In-flight requests** | Có vượt giới hạn concurrency? |
| **TLS/transport errors** | Kết nối bị lỗi ở tầng nào? |

### 46.1. Request ID và trace

Một request ID giúp liên kết log ở proxy và API. Trong hệ thống phân tán, tracing còn có thể dùng **trace context** để ghép các span qua nhiều service.

### 46.2. Không ghi dữ liệu nhạy cảm để debug

Nên che hoặc loại bỏ token, cookie, thông tin cá nhân và mật khẩu trong log. Việc dễ gỡ lỗi không phải lý do cho phép rò credentials.

### 46.3. Đừng lấy số liệu client làm toàn bộ sự thật

Client thấy 504, nhưng server phía sau có thể vẫn xử lý xong sau deadline. Phải đối chiếu log/trace theo request ID, timestamp và trạng thái nghiệp vụ có thẩm quyền.

### 46.4. Không đo một lần rồi kết luận

Cache nóng/lạnh, kết nối tái sử dụng, HTTP version, TLS và tải đồng thời ảnh hưởng latency. So sánh hiệu năng cần cùng workload và cùng điều kiện.

## 47. Checklist bảo mật HTTP API

Các tầng bảo vệ quan trọng:

1. **HTTPS/TLS** cho kết nối qua mạng phù hợp.
2. **Authentication** rõ ràng cho endpoint cần danh tính.
3. **Authorization** kiểm tra người dùng đối với từng tài nguyên/hành động.
4. **Input validation** cho path, query, headers và JSON body.
5. **Body size/time limits** để tránh cấp phát hoặc chờ vô hạn.
6. **Rate limiting và backpressure** phù hợp với tài nguyên.
7. **Cookie attributes** Secure, HttpOnly, SameSite theo mô hình đăng nhập.
8. **CSRF protection** cho các hành động dùng ambient credentials khi cần.
9. **CORS** đúng origin/method/header, không thay server-side authorization.
10. **Output encoding và CSP** để giảm rủi ro XSS.
11. **Không log credentials**, reset token hay dữ liệu nhạy cảm.
12. **Safe redirect** tránh chuyển secrets sang đích không đáng tin.
13. **Cache-Control** phù hợp, không để shared cache lộ dữ liệu cá nhân.
14. **Idempotency và transaction** cho yêu cầu ghi có thể được retry.
15. **Cập nhật HTTP parser/proxy/framework** nhằm tránh lỗi framing và request smuggling.

### 47.1. Một mã 200 không chứng minh an toàn

Có thể trả 200 cho dữ liệu mà requester không được quyền xem. Phân quyền và tính đúng nghiệp vụ mới quyết định an toàn.

### 47.2. Authentication không thay kiểm tra object

Trong ứng dụng khóa học, user A có token hợp lệ không được tự đọc **/api/users/B/results** nếu không có quan hệ quyền thích hợp.

### 47.3. “Chỉ nội bộ” vẫn cần giới hạn

API nội bộ có thể bị gọi lỗi bởi worker hoặc service khác, và mạng nội bộ không mặc định an toàn tuyệt đối. Cần xác thực liên service, kiểm tra input và giới hạn tài nguyên.

## 48. Case study: nền tảng học tập dùng HTTP

Giả sử một nền tảng có những nhu cầu:

- Người học đăng nhập.
- Xem danh sách khóa học.
- Xem nội dung bài học.
- Ghi danh khóa học.
- Nộp bài và chờ chấm.
- Tải PDF chứng nhận.

Một cách tổ chức API:

| Tác vụ | Method và path ví dụ | Điểm cần chú ý |
| --- | --- | --- |
| Đăng nhập | POST /api/login | Xác thực, session/token, cookie an toàn |
| Xem danh sách | GET /api/courses?page=1&limit=20 | Pagination, cache, giới hạn |
| Xem bài học | GET /api/lessons/42 | Authorization theo quyền truy cập, ETag |
| Ghi danh | POST /api/enrollments | Transaction, chống trùng, idempotency |
| Xem ghi danh | GET /api/me/enrollments | Session/token và dữ liệu cá nhân |
| Nộp bài | POST /api/submissions | Validate size/type, lưu bền vững |
| Xem trạng thái chấm | GET /api/jobs/123 | 202/job state, polling có giới hạn |
| Cập nhật cài đặt | PUT /api/me/preferences | If-Match/version khi cần chống ghi đè |
| Xóa phiên | DELETE /api/sessions/current | Revoke session, response phù hợp |
| Tải chứng nhận | GET /api/certificates/55.pdf | Authorization, Content-Type, Range nếu hỗ trợ |

### 48.1. Người học đăng nhập: HTTP vẫn stateless

Browser nhận session cookie từ POST /api/login. Mỗi request tiếp theo tự gửi cookie theo chính sách; API xác thực và tra session khi cần. **State thuộc ứng dụng**, không phải một phiên giao thức HTTP bắt buộc.

### 48.2. Cache nội dung công khai

Danh sách khóa học công khai có thể được cache theo chính sách, giảm truy vấn DB. Nội dung bài học riêng cho người đăng ký phải xét **authorization và private/shared cache** để tránh lộ dữ liệu.

### 48.3. Ghi danh: POST và transaction

Client gửi POST /api/enrollments. Nếu mạng mất sau commit, client có thể retry. Backend cần unique constraint, transaction và cơ chế idempotency để không ghi danh/thu tiền trùng.

### 48.4. Chấm bài bất đồng bộ

POST /api/submissions có thể trả **202 Accepted** và đường GET /api/jobs/123. Server sử dụng queue/worker nền để chấm; API cần giới hạn payload, backlog và retry. **HTTP 202 không đồng nghĩa job đã xử lý xong**.

### 48.5. Tải chứng nhận

Nếu chứng nhận riêng tư, không được chỉ dựa vào URL khó đoán. Phải xác thực/ủy quyền, chọn Cache-Control phù hợp và cân nhắc Range nếu tải tệp lớn.

### 48.6. Mở rộng nhiều server

Request stateless ở cấp HTTP giúp load balancer phân phối qua nhiều API instances; session store/database và cache nhất quán vẫn cần thiết kế phục vụ nhiều instance.

## 49. Những hiểu nhầm phổ biến

| Hiểu nhầm | Vì sao không đúng? | Cách hiểu chính xác |
| --- | --- | --- |
| “HTTP = TCP” | HTTP là ngữ nghĩa ứng dụng | HTTP có thể đi qua những transport khác nhau |
| “HTTP luôn truyền text request line” | HTTP/2/3 có binary framing | Phân biệt phiên bản wire protocol |
| “HTTPS làm server không biết dữ liệu” | TLS bảo vệ đoạn kết nối | Endpoint giải mã và xử lý nội dung |
| “Stateless nghĩa server không có database” | Stateless mô tả giao thức, không cấm lưu tài nguyên | Ứng dụng có thể lưu state |
| “Cookie khiến HTTP có trạng thái bắt buộc” | Cookie là metadata của request | Ứng dụng tự xây session |
| “Cùng TCP connection = cùng người dùng” | Connection và session khác tầng | Xác thực từng request cần bảo vệ |
| “Một GET có thể xóa tài khoản vì dễ làm” | GET có ngữ nghĩa safe | Dùng method phù hợp với tác dụng phụ |
| “POST luôn tạo mới” | POST có ngữ nghĩa rộng | Hợp đồng tài nguyên xác định |
| “PUT và PATCH giống nhau” | Thay thế và sửa một phần khác | Xem representation/patch format |
| “Idempotent nghĩa status luôn như nhau” | Hiệu ứng và response khác | DELETE lần sau có thể trả 404 |
| “401 nghĩa có quyền nhưng server từ chối” | 401 thường gắn yêu cầu xác thực | Phân biệt với 403 |
| “204 có body JSON” | 204 không truyền content | Client không parse body |
| “304 là lỗi” | Xác thực cache chưa đổi | Sử dụng representation đã cache |
| “no-cache cấm lưu” | Chỉ yêu cầu validation khi dùng | Phân biệt no-store |
| “ETag luôn là hash nội dung” | Validator opaque do server xác định | Không giải đoán cấu trúc ETag |
| “CORS là authorization” | Browser enforcement và backend permission khác | Vẫn kiểm tra quyền ở server |
| “HttpOnly chống CSRF” | Cookie vẫn có thể được browser gửi | Cần CSRF defense |
| “Token hợp lệ = được đọc mọi bản ghi” | Xác thực khác phân quyền | Kiểm tra quyền trên từng object |
| “HTTP/2 multiplexing nghĩa không bao giờ chờ” | TCP packet loss vẫn có tác động | Đo theo transport/network |
| “HTTP/3 luôn nhanh hơn” | Tùy RTT, loss, implementation | Benchmark workload |
| “Timeout nghĩa chưa ghi DB” | Server có thể đã commit | Dùng idempotency và truy vấn trạng thái |
| “Thêm Content-Length làm request an toàn” | Cần giới hạn, parse, timeout | Dùng framework/parser chuẩn |
| “Response 200 luôn là dữ liệu đúng” | Status không thay nghiệp vụ | Validate schema và phân quyền |

## 50. Bài tập vận dụng

### Bài 1 — Phân biệt tầng giao thức

HTTP, TCP, TLS, DNS và IP thực hiện những vai trò gì? HTTP/3 khác HTTP/1.1 về transport ở điểm nào?

### Bài 2 — Đọc request

Cho:

~~~http
GET /api/courses?page=3&limit=5 HTTP/1.1
Host: learning.example
Accept: application/json

~~~

Hãy xác định method, target, Host, kiểu phản hồi client mong muốn và hai query parameters.

### Bài 3 — Đọc response

Cho phản hồi:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Hello
~~~

Mã trạng thái có ý nghĩa gì? Vì sao Content-Length bằng 5?

### Bài 4 — Fragment

Browser mở URL https://learning.example/lessons/42#quiz. Phần **#quiz** có được gửi trong HTTP request target thông thường không?

### Bài 5 — Safe và idempotent

Giải thích vì sao GET được xem là safe và PUT là idempotent theo ngữ nghĩa; tại sao hai thuộc tính không giống nhau?

### Bài 6 — DELETE hai lần

Client gửi DELETE /api/sessions/7 hai lần. Lần đầu trả 204, lần hai 404. Điều đó có nhất thiết vi phạm idempotency không?

### Bài 7 — 201 so với 202

Khi tạo enrollment đã thành công và có ID, nên cân nhắc mã nào? Khi một job chỉ được xếp hàng chấm chưa hoàn tất, nên cân nhắc mã nào?

### Bài 8 — 401, 403 và 404

Một request không có token; một request có token nhưng không đủ quyền; một request truy cập tài nguyên không tồn tại. Hãy chọn status phù hợp theo chính sách API điển hình.

### Bài 9 — Content-Type và Accept

Client gửi JSON nhưng chỉ chấp nhận phản hồi PDF. Content-Type và Accept diễn đạt những điều gì? Khi server không hỗ trợ media type của request, mã nào thường phù hợp?

### Bài 10 — UTF-8 và Content-Length

Một response có body gồm hai ký tự Unicode không phải ASCII, mỗi ký tự được mã UTF-8 thành ba byte. Content-Length theo mô hình bytes là bao nhiêu?

### Bài 11 — Stateless nhưng đăng nhập

Giải thích làm thế nào một website lưu phiên đăng nhập qua cookie mà vẫn sử dụng giao thức HTTP stateless.

### Bài 12 — Cookie security

Nêu công dụng của Secure, HttpOnly và SameSite. Vì sao HttpOnly không tự chống CSRF?

### Bài 13 — Cache-Control

Phân biệt **no-cache**, **no-store** và **private**. Với dữ liệu điểm thi cá nhân, cần cân nhắc chính sách nào và vì sao?

### Bài 14 — Conditional GET

Client có representation ETag "v5" và gửi If-None-Match: "v5". Nếu tài nguyên chưa đổi, server có thể trả mã nào và client lấy nội dung ở đâu?

### Bài 15 — Lost update và If-Match

Hai người cùng chỉnh hồ sơ version v1. B lưu thành v2 trước, A gửi PUT với If-Match: "v1". Server nên xử lý gì nếu muốn chống ghi đè?

### Bài 16 — CORS

Một script chạy từ https://app.example gọi https://api.example. Tại sao đây là cross-origin? Có thể chỉ cấu hình Access-Control-Allow-Origin mà bỏ kiểm tra quyền ở API không?

### Bài 17 — HTTP/2 và HTTP/3

Nêu hai đặc điểm của HTTP/2 và một điểm khác biệt cốt lõi của HTTP/3 về transport.

### Bài 18 — Retry POST

Client POST tạo đơn hàng, server đã commit nhưng response mất. Client tự gửi lại. Rủi ro gì và cần cơ chế gì?

### Bài 19 — Bảo vệ server mẫu

Trong Python server của bài, vì sao cần giới hạn body, đếm byte Content-Length và từ chối JSON có bool khi yêu cầu integer? Nêu ít nhất hai biện pháp còn thiếu để dùng production.

### Bài 20 — Thiết kế nền tảng học tập

Một nền tảng có danh sách khóa học công khai, kết quả học tập cá nhân, ghi danh có thanh toán và job chấm bài chạy nền. Đề xuất method/status, cache, authentication và cơ chế chống trùng cho từng trường hợp.

## 51. Gợi ý lời giải

**Bài 1.** HTTP định nghĩa trao đổi request/response ở tầng ứng dụng; TCP cung cấp luồng byte tin cậy; TLS bảo vệ kết nối; DNS hỗ trợ ánh xạ tên miền; IP định địa chỉ/định tuyến gói. HTTP/1.1 thường chạy trên TCP, HTTP/3 qua QUIC trên UDP.

**Bài 2.** Method **GET**; target **/api/courses?page=3&limit=5**; Host **learning.example**; Accept **application/json**; page=3 và limit=5 là những tham số query theo API.

**Bài 3.** **200 OK** nghĩa request thành công. Body **Hello** gồm 5 ký tự ASCII, mỗi ký tự một byte, nên độ dài là 5 byte.

**Bài 4.** Không. Fragment **#quiz** được xử lý ở phía client/ngữ nghĩa URI, không được gửi trong HTTP request target thông thường.

**Bài 5.** GET không yêu cầu tác dụng phụ thay đổi trạng thái có ý nghĩa; PUT gửi trạng thái mong muốn để lặp cùng request có cùng hiệu ứng dự kiến, nhưng PUT có thể thay đổi tài nguyên nên không safe. Safe và idempotent có hai định nghĩa khác nhau.

**Bài 6.** Không nhất thiết. Trạng thái tài nguyên sau khi DELETE một hay nhiều lần có thể giống nhau; status trả về khác không tự làm hiệu ứng của DELETE mất idempotency.

**Bài 7.** Enrollment đã tạo có thể trả **201 Created** và Location. Job mới được chấp nhận, chưa hoàn tất, có thể trả **202 Accepted** cùng ID/URI theo dõi.

**Bài 8.** Không có token hợp lệ: thường **401**; có danh tính nhưng không đủ quyền: **403**; không tìm thấy: **404**. API có thể dùng 404 để không tiết lộ sự tồn tại tài nguyên theo chính sách bảo mật.

**Bài 9.** Content-Type mô tả request body là JSON; Accept nói client mong muốn nhận PDF. Khi server không hỗ trợ request media type, thường là **415 Unsupported Media Type**.

**Bài 10.** Hai ký tự, mỗi ký tự ba byte UTF-8 → **6 byte**. Content-Length không phải số code points.

**Bài 11.** Server trả Set-Cookie session ID; browser gửi Cookie trong request sau. Server tra session state theo ID và xử lý. HTTP không bắt buộc lưu chuỗi phiên, ứng dụng chủ động quản lý state.

**Bài 12.** Secure hạn chế gửi qua kênh không bảo vệ theo quy tắc; HttpOnly hạn chế JavaScript đọc cookie; SameSite ảnh hưởng việc gửi cookie cross-site. Browser vẫn có thể tự gửi HttpOnly cookie, nên vẫn cần chính sách CSRF cho hành động phù hợp.

**Bài 13.** no-cache có thể cho lưu nhưng yêu cầu validation trước khi tái sử dụng; no-store chỉ thị không lưu; private giới hạn việc dùng bởi shared cache. Dữ liệu điểm cá nhân cần xác thực/ủy quyền, thường dùng private hoặc no-store theo yêu cầu bảo mật, tránh shared cache rò dữ liệu.

**Bài 14.** Có thể trả **304 Not Modified**. Client/cache sử dụng bản representation đã lưu và cập nhật metadata theo quy tắc.

**Bài 15.** Nếu strong precondition If-Match không khớp ETag mới, trả **412 Precondition Failed**; server không ghi đè. Cần đánh giá điều kiện và cập nhật nguyên tử ở nguồn dữ liệu có thẩm quyền.

**Bài 16.** Host khác, nên origin khác. CORS chỉ là cơ chế browser quyết định cho script truy cập cross-origin response; API vẫn phải xác thực và kiểm tra quyền trên từng tài nguyên.

**Bài 17.** HTTP/2 có binary framing, multiplexing và HPACK. HTTP/3 chạy trên QUIC thay vì TCP, có các QUIC streams và QPACK; nó có đặc điểm phục hồi mất gói khác.

**Bài 18.** Có thể tạo hai đơn hàng hoặc thu tiền trùng. Dùng **idempotency key** được server thực thi, transaction và đường truy vấn kết quả để xử lý retry an toàn.

**Bài 19.** Giới hạn body bảo vệ tài nguyên; Content-Length cần tính byte UTF-8; bool trong Python là subclass của int nên dùng type check để giữ schema integer. Production cần HTTPS/auth, timeout, connection/rate limits, framework/server được duy trì, chính sách log và kiểm soát lỗi.

**Bài 20.** Danh sách công khai: GET + 200, cache có hạn, pagination. Kết quả cá nhân: GET + 200 hoặc 403/404 theo quyền, dùng cookie/token và cache private/no-store. Ghi danh/thanh toán: POST, trả 201 hoặc mã lỗi phù hợp, transaction + unique constraints + idempotency key. Chấm bài: POST nhận job trả 202 + Location, GET trạng thái job và quản lý queue/retry; xác thực và kiểm soát backlog.

## 52. Checklist tự đánh giá

### Giao thức và thông điệp

- [ ] Phân biệt HTTP, TCP, QUIC, TLS, IP và DNS?
- [ ] Đọc được method, target, header và body HTTP/1.1?
- [ ] Hiểu HTTP/2/3 không truyền nguyên văn status line HTTP/1.1?
- [ ] Phân biệt URL path/query với fragment?
- [ ] Biết Content-Length đo bytes, không đo số ký tự?

### Ngữ nghĩa API

- [ ] Chọn đúng GET/HEAD/POST/PUT/PATCH/DELETE/OPTIONS?
- [ ] Phân biệt safe, idempotent, cacheable?
- [ ] Biết 200/201/202/204/206/304 khác nhau?
- [ ] Biết xử lý 400/401/403/404/405/409/412/415/422/429?
- [ ] Không xem timeout là bằng chứng server chưa commit?
- [ ] Có hợp đồng idempotency cho thao tác ghi cần retry?

### Stateless và xác thực

- [ ] Diễn giải được HTTP stateless mà không nói “server không lưu gì”?
- [ ] Phân biệt connection reuse với application session?
- [ ] Hiểu Set-Cookie/Cookie và session store?
- [ ] Phân biệt bearer token/JWT với session ID?
- [ ] Kiểm tra authorization trên từng object/resource?

### Cache và bảo mật

- [ ] Phân biệt no-store/no-cache/private/public/max-age?
- [ ] Biết ETag, If-None-Match, If-Match?
- [ ] Biết cách dùng Vary khi representation thay đổi theo header?
- [ ] Phân biệt CORS với server-side authorization và CSRF?
- [ ] Có Secure/HttpOnly/SameSite, output encoding và CSP phù hợp?
- [ ] Tránh lộ Authorization, cookie và token qua log/URL?
- [ ] Bảo vệ framing, body size, timeout và quota?

### Hệ thống thực

- [ ] Hiểu các tầng proxy/CDN/load balancer và TLS termination?
- [ ] Biết HTTP/2 multiplexing không tạo năng lực CPU vô hạn?
- [ ] Biết HTTP/3 dùng QUIC và vẫn có giới hạn mạng?
- [ ] Có giới hạn pagination, payload và in-flight requests?
- [ ] Có observability cho status, latency, queue, cache và retry?
- [ ] Có kiểm thử lỗi validation, lỗi mạng và tình huống retry?

## 53. Tổng kết

**HTTP** là giao thức trao đổi thông điệp có ngữ nghĩa request–response. Một request mô tả **method, target, header và nội dung tùy chọn**; một response mô tả **status, header và nội dung tùy chọn**. Biết đọc cấu trúc này là nền tảng để thiết kế API, phân tích lỗi và hiểu hành vi của browser, proxy và backend.

Các **HTTP methods** không chỉ là tên: GET có ngữ nghĩa safe; PUT/DELETE có ngữ nghĩa idempotent; POST/PATCH cần xem hợp đồng cụ thể khi retry. **Status codes** giúp phân biệt thành công, chuyển hướng, lỗi yêu cầu và lỗi server. **Content-Type, Accept, Content-Length, Cache-Control và ETag** quyết định cách dữ liệu được diễn giải, truyền và tái sử dụng.

**Stateless HTTP không có nghĩa ứng dụng không có trạng thái.** Cookie, session store, bearer token, database và cache giúp web lưu danh tính, tiến trình học, giỏ hàng và giao dịch. Tái sử dụng connection TCP/QUIC cũng không biến mỗi request thành một phần của phiên HTTP bắt buộc. Điều quan trọng là tách **ngữ nghĩa giao thức** với **trạng thái nghiệp vụ và cơ chế xác thực của ứng dụng**.

Khi hệ thống lớn lên, cần hiểu HTTP/1.1, HTTP/2, HTTP/3, HTTPS/TLS, reverse proxy, cache validation, CORS, CSRF, timeout, retry, transaction và giới hạn tài nguyên. Một ứng dụng trả 200 không tự đúng về phân quyền; một request 202 không tự hoàn tất công việc; một timeout không chứng minh việc ghi chưa xảy ra.

Câu hỏi thực hành nên luôn đặt là: **“Client đang yêu cầu thao tác gì, tài nguyên đích là gì, dữ liệu được truyền và kiểm tra thế nào, server trả trạng thái gì, ứng dụng đang lưu trạng thái ở tầng nào, và điều gì xảy ra nếu yêu cầu bị gửi lại hoặc đi qua cache/proxy?”** Trả lời đúng những câu hỏi ấy giúp thiết kế HTTP API rõ ràng, đáng tin cậy và có khả năng mở rộng.

