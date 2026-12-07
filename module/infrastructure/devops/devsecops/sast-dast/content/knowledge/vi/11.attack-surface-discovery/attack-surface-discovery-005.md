# Khám phá tham số đường dẫn, query, header, cookie và body

## 1. Mục tiêu và vị trí của bài học

Trước khi kiểm thử bảo mật động (**DAST**), nhóm DevSecOps cần biết ứng dụng **nhận dữ liệu từ những đâu**. Một URL đơn lẻ có thể nhận định danh từ **path**, bộ lọc từ **query**, dữ liệu xác thực từ **header/cookie**, nội dung nghiệp vụ từ **body**, hoặc kết hợp tất cả. Nếu chỉ quét những form hiển thị trên trang, nhiều nguồn đầu vào của API, tác vụ nền và các vai trò khác nhau sẽ bị bỏ sót.

Trong module **DEVSECOPS_SAST_DAST**, **SAST** như **Semgrep** và **CodeQL** giúp tìm điểm đọc dữ liệu trong mã nguồn và luồng đến thao tác nhạy cảm; **DAST** như **OWASP ZAP** quan sát request/response thực tế. Bài thuộc chương **Khám phá bề mặt**, tập trung vào lập danh mục **tham số và nguồn dữ liệu có thể kiểm thử**, chứ chưa đồng nghĩa đã phát hiện hay chứng minh lỗ hổng.

Sau bài học, người đọc có thể:

1. Phân biệt tham số **path, query, header, cookie và body**, kể cả các trường lồng nhau và tham số trùng tên.
2. Khám phá endpoint và đầu vào từ **OpenAPI, router/controller, browser, proxy, ZAP, test case và log đã làm sạch**.
3. Ghi nhận tên, vị trí, kiểu dữ liệu, bắt buộc/tùy chọn, nguồn kiểm soát, vai trò, ràng buộc, hệ quả và mức độ nhạy cảm của từng tham số.
4. Nhận diện trường hợp dữ liệu do **reverse proxy, middleware, SDK hoặc hệ thống phía server** thêm vào, tránh giả định mọi header đều do người dùng quyết định.
5. Tổ chức khám phá trong **lab/staging được cấp phép**, tránh xóa dữ liệu, thanh toán, gửi email, webhook và tác vụ gây tác động ngoài ý muốn.
6. Thiết lập ma trận bao phủ theo **operation × vai trò × loại input**, đối chiếu SAST/DAST và đưa bước kiểm kê vào CI/CD.

**Nguyên tắc:** *khám phá bề mặt* trả lời “ứng dụng chấp nhận và diễn giải những đầu vào nào?”. *Kiểm thử lỗ hổng* mới trả lời “đầu vào đó có dẫn đến hành vi mất an toàn không?”. Một tham số có tên nhạy cảm không tự động là lỗ hổng, và không thấy tham số trong một phiên quét không chứng minh nó không tồn tại.

## 2. Bản đồ một HTTP request

Xét request giả định trong môi trường lab:

~~~http
PATCH /api/v1/orders/o-101?notify=false&view=compact HTTP/1.1
Host: lab.example.test
Authorization: Bearer <test-token>
Content-Type: application/json
If-Match: "revision-4"
Cookie: session=<test-session>; locale=vi

{
  "delivery": {
    "addressId": "addr-7",
    "note": "Leave at reception"
  },
  "items": [
    {"sku": "sku-9", "quantity": 2}
  ]
}
~~~

| Vị trí | Ví dụ | Điều cần làm rõ |
| --- | --- | --- |
| **Path** | **o-101** trong /orders/o-101 | ID đơn hàng; quyền truy cập; route có chấp nhận dạng khác không? |
| **Query** | **notify=false**, **view=compact** | Có thay đổi tác dụng phụ hoặc dữ liệu trả về không? |
| **Header** | **If-Match**, **Authorization**, **Content-Type** | Header nào do client kiểm soát, header nào là xác thực/tiền điều kiện? |
| **Cookie** | **session**, **locale** | Cookie dùng để xác thực, tùy chọn giao diện hay điều khiển server? |
| **Body JSON** | **delivery.addressId**, **items[0].quantity** | Schema, kiểu, ràng buộc và logic nghiệp vụ? |

Một operation là tổ hợp **phương thức HTTP + mẫu đường dẫn + giao thức + điều kiện xác thực**, không chỉ là một URL string. Cùng **/api/v1/orders/{id}**, GET và PATCH có thể nhận tham số khác, chính sách phân quyền khác và mức độ tác động khác.

~~~mermaid
flowchart LR
    A["Client / browser / SDK"] --> B["Gateway & reverse proxy"]
    B --> C["Router / controller"]
    C --> D["Validation, binding, authz"]
    D --> E["Service / domain logic"]
    E --> F["Database / file / external API"]
    G["Path, query, headers, cookies, body"] -.-> C
    H["Proxy-added metadata"] -.-> B
    I["Events, jobs, logs"] -.-> E
~~~

**Điểm đáng chú ý:** input có thể được giải mã, chuẩn hóa hoặc ghi đè ở gateway trước khi code ứng dụng nhìn thấy. Khi cần kết luận khả năng kiểm soát của người gọi, phải biết **giá trị nào đến được handler** chứ không chỉ giá trị client đã gửi.

## 3. Ranh giới an toàn trước khi khám phá

Hoạt động discovery có thể tự gửi request, theo link hoặc thực thi script trong browser. Vì vậy phải có phạm vi và quyền kiểm thử rõ ràng:

1. Chọn **lab hoặc staging cô lập**, hostname/port cụ thể, tài khoản thử và dữ liệu tổng hợp. Không tự chuyển hướng sang production hay endpoint bên thứ ba.
2. Lập danh sách operation **được phép đọc**, operation **chỉ được kiểm thử với fixture**, và operation **cấm khám phá tự động**. Việc một endpoint dùng GET không bảo đảm nó không gây tác động nếu ứng dụng thiết kế sai.
3. Không cho crawler tự kích hoạt thao tác **xóa, đăng ký/gửi thư, thu tiền, hoàn tiền, replay webhook, thay đổi quyền hoặc khởi tạo batch**.
4. Dùng **mock payment, mail sink, queue riêng, webhook receiver giả**, giới hạn network egress của cả scanner và backend.
5. Cấp quyền tối thiểu; tách tài khoản các vai trò và tenant. Token/cookie thật không đưa vào tài liệu, terminal history hay artifact công khai.
6. Giới hạn thời gian, tốc độ, độ đồng thời, dung lượng request và bật log theo scan ID. Có khả năng dừng khi xuất hiện request ngoài phạm vi.
7. Trước khi thêm một URL vào danh sách crawl, kiểm tra redirect, hostname và destination cuối cùng nằm trong **allowlist**.

**Passive scan không đồng nghĩa không có request:** ZAP có thể phân tích thụ động traffic đã thu thập, nhưng browser/spider tạo traffic ấy vẫn có thể thực hiện hành động thật. Tương tự, chỉ chặn route trong cấu hình ZAP không bảo đảm một tác vụ backend đang chạy không kết nối dịch vụ production.

## 4. Các nguồn để phát hiện tham số

| Nguồn khám phá | Tìm được gì? | Hạn chế thường gặp |
| --- | --- | --- |
| **OpenAPI/Swagger** | Paths, methods, path/query/header/cookie params, schemas, requestBody, auth | Có thể lỗi thời, thiếu endpoint nội bộ hoặc mô tả sai implementation |
| **Router/controller trong source** | Mapping, binder, DTO, validation annotation, filter/interceptor | Có mã không deploy; middleware hoặc gateway còn có logic khác |
| **Browser DevTools/Network** | Request từ UI, fetch/XHR, form submit, cookie, header thực tế | Chỉ thấy những luồng đã thao tác và role đang đăng nhập |
| **ZAP HTTP history/proxy** | Request/response quan sát được và các tham số đã xuất hiện | Không tự chứng minh đã khám phá mọi route/role hoặc mọi body variant |
| **API collection/test** | Các request có chủ đích cho trạng thái khác nhau | Collection có thể thiếu coverage và chứa secret cần che |
| **Server/access log** | Đường dẫn/method thực tế, parameter names nếu được log có chọn lọc | Log có thể chứa dữ liệu nhạy cảm và không thể xem như schema |
| **Client SDK / frontend code** | Header đặc thù, tên query/body và endpoint được gọi | Có thể tạo nhiều route nhưng không biết backend có chấp nhận hay không |
| **Gateway / ingress config** | Prefix, rewrite, yêu cầu header, điều kiện routing | Giá trị sau rewrite có thể khác request ban đầu |
| **GraphQL schema / proto** | Field, args, types, RPC method và message fields | Một schema không cho biết mọi resolver thực thi/permission |
| **Người sở hữu nghiệp vụ** | Hành động ẩn, cờ tùy chọn, trạng thái/role cần dùng | Cần xác thực lại bằng bằng chứng kỹ thuật |

Không nên chọn một nguồn làm “sự thật duy nhất”. Hãy lập **inventory hợp nhất**, đánh dấu từng mục đến từ schema, mã nguồn, traffic hay giả thuyết. Khi có mâu thuẫn, đo hành vi ở môi trường được kiểm soát và hỏi owner thay vì tự suy đoán.

### 4.1. Quy trình discovery ưu tiên an toàn

~~~mermaid
flowchart TD
    A["Xác định scope và chủ sở hữu"] --> B["Đọc API contract / source / client"]
    B --> C["Lập danh mục operation và loại input"]
    C --> D["Thu traffic lab bằng browser/proxy"]
    D --> E["Hợp nhất, đánh dấu nguồn và role"]
    E --> F["Kiểm tra thiếu/vênh contract bằng test an toàn"]
    F --> G["Đánh giá coverage & tài liệu hóa giới hạn"]
    G --> H["Lập kế hoạch DAST theo rủi ro"]
~~~

**Discovery chủ động** nên bắt đầu bằng yêu cầu đọc ít tác động đã biết, rồi mở rộng dần. Mọi điểm chưa xác định được hệ quả nên mặc định ở trạng thái **chưa được phép fuzz/crawl tự động**.

## 5. Khám phá tham số đường dẫn (*path parameters*)

### 5.1. Nhận diện mẫu route và phần thay đổi

~~~http
GET /api/customers/c-17/orders/o-101 HTTP/1.1
Host: lab.example.test
Authorization: Bearer <test-token>
~~~

Mẫu API:

~~~text
GET /api/customers/{customerId}/orders/{orderId}
~~~

**customerId** và **orderId** là hai tham số khác nhau, dù cùng nằm trong path. Điều cần ghi:

- Kiểu và định dạng: UUID, số nguyên, slug hay mã tùy chỉnh.
- Quan hệ giữa các ID: **orderId** phải thuộc **customerId** nào, có cần khớp tenant không?
- Route nào dùng cùng định danh: GET, PATCH, DELETE, export, resend?
- Kiểu lỗi và chính sách phân quyền: 400, 403, 404 hay thông báo domain riêng?
- Tầng nào quyết định route: load balancer, gateway hay framework?

**Một ID hợp lệ chưa chắc được phép truy cập.** Nếu user B thay **orderId** của A rồi nhận thông tin riêng của A trong môi trường test, đó có thể là **BOLA/IDOR**; vấn đề không nằm ở việc ID có đúng định dạng hay không, mà ở kiểm tra quyền trên **đối tượng thực tế**.

### 5.2. Không chỉ nhìn dấu gạch chéo

Path có thể được xử lý khác nhau sau:

- URL encoding/decoding của ký tự và ký tự phân tách.
- Trailing slash hoặc route alias.
- Prefix rewrite tại reverse proxy.
- Path variable có dấu chấm, ký tự Unicode hoặc wildcard.
- Matrix/path parameters dạng dấu chấm phẩy trong một số framework, khi thực sự được cấu hình hỗ trợ.
- Case sensitivity khác nhau theo hệ thống.

Không tự động gửi hàng nghìn biến thể route lên môi trường thật; trong lab có thể dùng một tập **giá trị biên được duyệt** để xác định cách route matching và canonicalization. Trước khi gọi vấn đề bảo mật, phải phân biệt **lỗi router**, **khác biệt chuẩn hóa hợp lệ** và **bypass của chính sách kiểm soát truy cập**.

### 5.3. Mẫu inventory cho path

| Operation | Tham số | Kiểu | Ai kiểm soát? | Điều kiện quyền | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| GET /customers/{customerId} | customerId | String ID | Caller | User có quyền xem customer | Đã quan sát |
| GET /customers/{customerId}/orders/{orderId} | orderId | String ID | Caller | Order thuộc phạm vi được phép | Có trong OpenAPI, cần xác minh |
| DELETE /orders/{id} | id | String ID | Caller | Quyền xóa + dữ liệu giả | **Không đưa vào crawl** |

## 6. Khám phá tham số truy vấn (*query parameters*)

### 6.1. Query là tập dữ liệu có ngữ nghĩa ứng dụng

~~~http
GET /api/products?category=tools&page=2&size=20&sort=price HTTP/1.1
Host: lab.example.test
~~~

Những mục cần ghi cho từng tên tham số:

| Parameter | Ý nghĩa | Kiểu/giới hạn dự kiến | Rủi ro cần xem xét |
| --- | --- | --- | --- |
| **category** | Lọc danh mục | ID/enum hợp lệ | Ghép SQL/filter không an toàn, quyền xem danh mục |
| **page** | Chỉ số trang | Số nguyên không âm hoặc từ 1 theo API | Giá trị lớn gây chi phí truy vấn, overflow |
| **size** | Kích thước trang | Số nguyên có max | Lạm dụng tài nguyên nếu không giới hạn |
| **sort** | Cột sắp xếp | Allowlist giá trị | SQL identifier injection nếu nối trực tiếp tên cột |
| **include** | Tùy chọn mở rộng dữ liệu | Danh sách field được cho phép | Dữ liệu nhạy cảm bị đưa vào response nếu thiếu kiểm soát |

**Query string không nhất thiết chỉ để đọc.** Những ứng dụng có **?sendEmail=true**, **?approve=true**, **?unsubscribe=...** hoặc GET mang tác dụng phụ phải được phân loại theo **hành vi nghiệp vụ**, không theo phương thức GET đơn lẻ.

### 6.2. Tham số lặp và cú pháp mảng

~~~http
GET /api/products?tag=blue&tag=sale HTTP/1.1
Host: lab.example.test
~~~

Một số framework biểu diễn query lặp như list; một số cấu hình lấy giá trị đầu, giá trị cuối hoặc báo lỗi. Không có một ngữ nghĩa duy nhất áp dụng cho mọi stack. Những cú pháp sau cũng có thể có ý nghĩa khác nhau:

~~~text
tag=blue&tag=sale
tag[]=blue&tag[]=sale
filter[status]=active
filter.status=active
tag=blue,sale
~~~

Hãy đối chiếu **API contract với bộ parser thực tế**. Với tham số dùng để xác thực, phân quyền hay chọn tenant, khác biệt giữa gateway và backend khi xử lý input trùng có thể tạo ra hành vi không nhất quán. Đây là lý do nên đánh dấu duplicate-key handling trong inventory; không mặc định nó là lỗ hổng nếu chưa chứng minh được một thuộc tính bảo mật bị vi phạm.

### 6.3. Không quên giá trị mặc định và tham số ẩn

Một API có thể có **includeArchived**, **preview**, **locale**, **tenant**, **cursor**, **expand** hoặc **debug** nhưng UI bình thường không truyền. Tham số chỉ xuất hiện trong mã backend hoặc API test cần được đánh dấu **chưa xác minh qua traffic**, thay vì suy ra chắc chắn có thể bị client sử dụng.

Quy trình an toàn:

1. So sánh query xuất hiện trong network traffic với định nghĩa OpenAPI và controller.
2. Đánh dấu tham số không được UI truyền nhưng có trong hợp đồng/schema.
3. Xem giá trị mặc định, trường hợp thiếu, rỗng, lặp, sai kiểu **trong lab**.
4. Đối chiếu đầu ra, không thử biến thể có ý nghĩa xóa/sửa/gửi ngoài phạm vi.

## 7. Khám phá tham số HTTP header

Header có thể điều khiển **xác thực, nội dung, caching, routing, client identity hoặc điều kiện cập nhật**. Chúng vừa là dữ liệu do client gửi, vừa có thể được proxy chèn hoặc chuẩn hóa.

| Header / nhóm | Vai trò thường gặp | Kiểm tra cần lưu ý |
| --- | --- | --- |
| **Authorization** | Token, Basic hoặc cơ chế xác thực khác | Ai cấp token, role/scope nào, có bị log hay gửi sai host không? |
| **Host / :authority** | Tên host đích và routing | Có phụ thuộc để tạo URL tuyệt đối, callback hoặc link không? |
| **Content-Type** | Kiểu body gửi lên | Controller parse JSON, form, multipart theo hợp đồng nào? |
| **Accept** | Nội dung phản hồi mong muốn | Có nhiều representation khiến schema và output encoding khác nhau? |
| **Origin** | Nguồn của yêu cầu theo ngữ cảnh trình duyệt | CORS/CSRF/WS Origin được kiểm tra tại đâu? |
| **Referer** | Thông tin điều hướng do client cung cấp | Không coi là cơ chế phân quyền đáng tin |
| **X-Forwarded-For**, **Forwarded** | Dữ liệu forwarding qua proxy | Chỉ tin từ trusted proxy; header do client tự gửi có thể bị giả |
| **X-Tenant-Id** hoặc header nội bộ | Chọn tenant/namespace | Backend có xác minh quan hệ với principal không? |
| **If-Match** | Điều kiện cập nhật theo ETag | Tránh ghi đè cập nhật; không thay thế authorization |
| **Idempotency-Key** | Nhận diện yêu cầu lặp trong một số API | Có scope theo chủ thể và ràng buộc request hợp lý không? |
| **User-Agent / X-Request-Id** | Thông tin client, tracing | Không được dùng làm danh tính xác thực; tránh log injection |

### 7.1. Ranh giới tin cậy của proxy

Giả sử reverse proxy nhận HTTP từ Internet và đặt header **X-Forwarded-For** cho backend. Nếu backend tin ngay header tương ứng do người gọi tự đưa vào mà không có cơ chế bảo đảm nguồn gốc từ **trusted proxy**, một quyết định dựa trên IP có thể sai.

Điều cần khám phá không chỉ là **header có tên gì**, mà còn:

1. Ai thêm, sửa hoặc loại header trước khi tới service?
2. Backend có được truy cập trực tiếp, bỏ qua gateway không?
3. Có nhiều proxy trong chain, và quy tắc lấy địa chỉ nào?
4. Ứng dụng có dùng header đó để phân quyền, giới hạn tốc độ, audit hoặc dựng redirect?

Đừng kết luận host-header injection, spoofing hay bypass chỉ vì gửi được một header tùy ý. Cần có **bằng chứng giá trị đó ảnh hưởng hành vi nhạy cảm theo cách không được phép** trong môi trường thử.

### 7.2. Header không phải lúc nào cũng nằm trong OpenAPI

Nhiều auth scheme trong OpenAPI được mô tả ở **securitySchemes**, không phải như một parameter thông thường. Các header do middleware hoặc gateway cần có trong inventory **riêng** với header business API. Khi log, che **Authorization**, key, cookie và mọi credential.

### 7.3. Nhiều bản ghi header và chuẩn hóa tên

Tên header HTTP không phân biệt hoa/thường theo ngữ nghĩa giao thức; tuy nhiên cách xử lý **nhiều header cùng tên, danh sách giá trị, proxy normalization hoặc hop-by-hop header** có thể khác giữa các thành phần. Các thử nghiệm liên quan parsing và request ambiguity phải được giới hạn trong lab với scope rõ; không biến bước khám phá thành phép thử gây gián đoạn hoặc request smuggling lên hệ thống thật.

## 8. Khám phá cookie và trạng thái phiên

Cookie thường xuất hiện ở header **Cookie** của request, còn server thiết lập cookie bằng **Set-Cookie** ở response. Cookie có thể quản lý:

- **Session ID:** nhận dạng phiên, cần bảo vệ chống chiếm dụng.
- **CSRF token hoặc token phụ trợ:** có thể gắn với phiên và phương thức gửi khác.
- **Preference:** locale, theme, tùy chọn UI.
- **Feature flag/experiment:** nếu server dựa vào cookie để bật logic, cần kiểm tra quyền truy cập tính năng.
- **Tracking/analytics:** có thể do third-party script/SDK quản lý.

~~~http
Cookie: session=<redacted>; locale=vi; ui_mode=compact
~~~

~~~http
Set-Cookie: session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

### 8.1. Lập danh mục cả tên và thuộc tính

| Trường | Cần ghi | Lý do |
| --- | --- | --- |
| Cookie name | session, locale… | Biết ứng dụng đọc tham số nào |
| Nguồn phát hành | Backend, identity provider, bên thứ ba | Xác định người quản lý |
| Path/Domain | Phạm vi gửi cookie | Tránh kết luận một cookie áp dụng cho mọi subdomain |
| Secure/HttpOnly/SameSite | Cờ bảo vệ khi thiết lập | Đánh giá theo ngữ cảnh HTTPS, XSS, CSRF và trình duyệt |
| Max-Age/Expires | Vòng đời | Kiểm tra session timeout và logout |
| Liên hệ user/role/tenant | Tài khoản thử A/B hoặc role | Nguy cơ lẫn phiên, lẫn tenant |
| Giá trị cần bảo mật? | Token/secret/session | Không lưu raw value trong inventory |

**HttpOnly** hạn chế truy cập cookie bằng JavaScript trong trình duyệt hỗ trợ, nhưng không tự ngăn mọi kiểu XSS. **SameSite** giảm một số tình huống gửi cookie cross-site, không thay thế đầy đủ các biện pháp chống CSRF khi ứng dụng cần chúng. **Secure** kiểm soát việc gửi qua kênh bảo mật theo chính sách user agent, không chứng minh toàn bộ hệ thống đã được cấu hình HTTPS đúng.

### 8.2. Đừng nhầm cookie với quyền

Nếu một client thay **role=admin** trong cookie và API trả quyền quản trị, đó có thể là lỗi phân quyền hoặc thiết kế phiên; tuy nhiên **cookie có tên role** không tự chứng minh điều gì. Backend có thể chỉ dùng nó để hiển thị UI, hoặc xác minh chữ ký/claims. Phải so quyền từ **server-side principal** và hành vi thực tế bằng tài khoản test.

**Cookie có cùng tên** cũng có thể tồn tại với Path/Domain khác nhau. Khi tái hiện request, cần biết cookie nào được trình duyệt gửi theo URL và phạm vi; không chỉ copy một dòng Cookie rồi cho rằng đó là phiên tương đương.

## 9. Khám phá tham số request body

Không thể giả định mọi body đều là JSON. **Content-Type**, framework binder, schema validation, kích thước và nesting quyết định cách dữ liệu đến handler.

### 9.1. JSON: field, nested object, array

~~~http
POST /api/orders/draft HTTP/1.1
Host: lab.example.test
Content-Type: application/json
Authorization: Bearer <test-token>

{
  "customer": {"addressId": "addr-lab-1"},
  "items": [
    {"sku": "book-lab", "quantity": 1}
  ],
  "comment": "For training",
  "clientMetadata": {"channel": "web"}
}
~~~

Inventory nên dùng **đường đi trường rõ ràng**:

~~~text
customer.addressId
items[].sku
items[].quantity
comment
clientMetadata.channel
~~~

Ghi rõ **required/optional**, nullable, enum, giới hạn độ dài, min/max, mảng rỗng, object lồng nhau và sự phân biệt **field bị thiếu** với **field có giá trị null**. Tính hợp lệ ở cấp schema chưa đồng nghĩa có quyền dùng một **addressId** thuộc người khác.

### 9.2. JSON không nên biến thành object domain không kiểm soát

Một DTO có nhiều field như **price, ownerId, isAdmin, approved** có thể được bind tự động từ request nếu cấu hình cho phép. Đây là bề mặt cần xem xét **mass assignment/overposting**. Không kết luận có lỗi chỉ vì field tồn tại trong entity: phải xem DTO/mapper, validation, field whitelist và service logic quyết định trường nào client thật sự được phép ghi.

Ví dụ thiết kế rõ hợp đồng:

~~~java
public record UpdateProfileRequest(
    String displayName,
    String locale
) {}
~~~

DTO này không nhận **role** hoặc **ownerId**. Một service vẫn phải kiểm tra user được sửa profile nào, không chỉ dựa vào danh sách field.

### 9.3. Form URL-encoded và multipart

~~~http
POST /api/preferences HTTP/1.1
Host: lab.example.test
Content-Type: application/x-www-form-urlencoded

theme=dark&locale=vi
~~~

**multipart/form-data** có thể chứa cả text field lẫn file part. Với file upload, inventory phải ghi:

- Tên part, kiểu file, kích thước và số lượng.
- **filename** do client gửi có được sử dụng để tạo đường dẫn không?
- MIME type do client khai báo có được xác minh bằng nội dung và chính sách không?
- Có dùng file như dữ liệu hay chuyển cho parser/antivirus/previewer bên ngoài?
- File được lưu tại đâu, có quyền truy cập và giới hạn dung lượng không?

Không tải file có khả năng gây hại lên hệ thống ngoài lab. Khi thực hành, dùng **tệp văn bản canary vô hại** và backend giả lập, không thử kỹ thuật làm tràn đĩa hoặc phá hủy tệp.

### 9.4. Những kiểu body khác

| Content-Type / dạng body | Đầu vào có thể có | Điểm cần quan tâm |
| --- | --- | --- |
| application/json | Object, array, scalar, nested fields | Schema, null, duplicate key semantics, mass assignment |
| application/x-www-form-urlencoded | Key/value | Encoding và tham số lặp |
| multipart/form-data | Form fields + file parts | Filename, type, size, storage, parser |
| text/plain | Văn bản tự do | Độ dài, parser nội bộ, encoding |
| application/xml | XML element/attribute | Parser, entity policy, schema, namespace |
| application/octet-stream | Binary payload | Parser, định dạng mong đợi, giới hạn tài nguyên |
| application/graphql hoặc JSON chứa GraphQL query | Operation, variables, extensions | Operation và field thật sự được thực thi |

Đừng tự gán một endpoint là “chỉ JSON” vì UI gửi JSON một lần. Kiểm tra **Content-Type được hỗ trợ và cơ chế route parser** qua hợp đồng API, mã và phép thử an toàn; request sai kiểu có thể bị từ chối bằng 415, 400 hoặc cơ chế lỗi khác.

## 10. Phương thức HTTP, routing và content negotiation

Một tên route có thể nhận nhiều method:

| Method | Mục đích phổ biến | Lưu ý discovery |
| --- | --- | --- |
| GET / HEAD | Đọc metadata/tài nguyên | HEAD thường không có response body; GET vẫn có thể gây tác động nếu ứng dụng sai semantics |
| POST | Tạo dữ liệu hoặc thực hiện hành động | Có thể dùng cho tìm kiếm, GraphQL query hoặc thao tác nguy hiểm |
| PUT | Thay thế trạng thái tài nguyên | Có thể ghi đè; tránh thử trên dữ liệu thật |
| PATCH | Cập nhật một phần | Cần inventory field được phép sửa |
| DELETE | Xóa tài nguyên | Loại khỏi quét chỉ đọc, chỉ dùng fixture trong lab |
| OPTIONS | Thông tin phương thức/CORS trong một số luồng | Header Allow không bảo đảm mỗi method thực sự được triển khai hoặc truy cập được |

**HTTP idempotency không đồng nghĩa vô hại.** Một DELETE idempotent vẫn có thể xóa dữ liệu ở lần đầu. **POST /graphql** có thể chỉ đọc dữ liệu, nhưng cũng có thể mang mutation gây tác động; vì vậy phải phân loại **nghiệp vụ và operation**.

Khi API trả nhiều dạng theo **Accept** hoặc **Content-Type**, cùng một tham số có thể đi vào parser hoặc output encoder khác nhau. Inventory cần gắn **media type** với operation, không chỉ lưu tên trường.

## 11. OpenAPI: đọc thông số tham số đúng vị trí

Ví dụ hợp đồng giả định:

~~~yaml
openapi: 3.0.3
info:
  title: Lab Catalog API
  version: 1.0.0
paths:
  /api/products/{productId}:
    get:
      parameters:
        - name: productId
          in: path
          required: true
          schema: { type: string }
        - name: include
          in: query
          required: false
          schema: { type: string, enum: [summary, details] }
        - name: X-Lab-Trace
          in: header
          required: false
          schema: { type: string }
      responses:
        '200':
          description: Product found
        '404':
          description: Not found
~~~

Trong OpenAPI, **parameters** có thể khai báo ở mức path item hoặc operation, với vị trí **in: path/query/header/cookie** theo khả năng phiên bản đặc tả. **requestBody** là cấu trúc riêng; một JSON body có thể chứa hàng chục field không được liệt kê như các mục parameter top-level.

Khi đọc contract, cần:

1. Ghi rõ **method + path template** và các loại media type.
2. Đọc parameter name, **in**, required, schema, style/explode nếu được dùng.
3. Mở **requestBody.content[media-type].schema** để lập đường đi các field lồng nhau.
4. Xem **securitySchemes** và yêu cầu bảo mật operation; bearer token thường là auth mechanism, không phải param business.
5. Đánh dấu những định nghĩa dùng **$ref**, schema kế thừa hoặc union cần giải quyết theo đúng resolver của spec.
6. So contract với **code và traffic thực**; một field có trong spec chưa chứng minh runtime hỗ trợ hoặc được cấp quyền.

Không bao giờ đăng tải hợp đồng API nội bộ hay dữ liệu xác thực ra nơi công khai chỉ để nhờ công cụ phân tích.

## 12. GraphQL, WebSocket và gRPC: mở rộng bản đồ input

Với giao thức khác REST, phân loại path/query/header/cookie/body vẫn hữu ích ở transport layer, nhưng **tham số nghiệp vụ** thường nằm trong operation/message.

### 12.1. GraphQL

~~~http
POST /graphql HTTP/1.1
Host: lab.example.test
Content-Type: application/json
Authorization: Bearer <test-token>

{
  "operationName": "FindOrder",
  "query": "query FindOrder($id: ID!) { order(id: $id) { id status } }",
  "variables": {"id": "o-lab-1"}
}
~~~

Nếu chỉ lưu endpoint **POST /graphql**, bạn đã bỏ sót:

- **operationName**, query document và **variables.id**.
- Field/argument: **order(id: ...)**; trường lồng nhau có resolver riêng.
- **Query** hay **mutation**, và hành vi của từng resolver.
- Batching, aliases, persisted queries hoặc extensions nếu runtime hỗ trợ.
- Quyền của field và object, không chỉ quyền truy cập URL /graphql.

Một trường **variables.id** được định kiểu **ID!** có thể là giá trị hợp lệ nhưng user không có quyền xem đối tượng. BOLA vẫn phải được kiểm tra ở resolver/service.

### 12.2. WebSocket

~~~text
Handshake: GET /ws/events
Header: Origin, Cookie/Authorization (theo client và cấu hình)

Message:
{"type":"orders.subscribe","orderId":"o-lab-1"}
~~~

Sau handshake, **đầu vào tiếp tục đi qua message type, payload, channel và state machine**. ZAP HTTP history có thể nhìn thấy handshake nhưng không bảo đảm đã khám phá đầy đủ mọi loại message hoặc authorization khi subscribe/reconnect. Inventory phải ghi:

- Kiểu message, field, vai trò được gửi.
- Kênh/subscription và quyền trên từng đối tượng.
- Thời điểm xác thực: handshake, mỗi message hay lúc subscribe.
- Giới hạn kích thước và tần suất.
- Có message làm thay đổi trạng thái hay phát sự kiện ngoài ý muốn không?

### 12.3. gRPC

~~~proto
syntax = "proto3";

service OrderService {
  rpc GetOrder(GetOrderRequest) returns (GetOrderResponse);
}

message GetOrderRequest {
  string order_id = 1;
  bool include_details = 2;
}

message GetOrderResponse {
  string order_id = 1;
  string status = 2;
}
~~~

Đầu vào quan trọng là **service/method**, **protobuf field** và **metadata**; với streaming RPC còn có nhiều message theo thời gian. HTTP-centric scanner không mặc nhiên phân tích được toàn bộ body Protobuf và grpc-status. Khi thực hành, dùng **proto/schema được cấp quyền** và công cụ kiểm thử thích hợp trên lab, ghi rõ phương thức, loại stream, metadata và điều kiện bảo mật.

## 13. OWASP ZAP: thu thập tham số theo phạm vi đã duyệt

### 13.1. Chuẩn bị

1. Xác nhận địa chỉ lab/staging, scope và chứng cứ cấp quyền.
2. Thiết lập **Context/Scope** với host/path phù hợp; loại khỏi hoạt động tự động những operation có tác động.
3. Tạo tài khoản thử cho các vai trò, cấu hình session/auth nếu cần, bảo đảm scanner nhận biết khi đã bị đăng xuất.
4. Dùng browser hoặc API client đã kết nối qua ZAP proxy để tạo **một số request đã biết an toàn**.
5. Trong **HTTP history**, xác nhận method, URL, query, header, cookie, body và response đúng như dự kiến.

### 13.2. Khi nào dùng từng cơ chế?

| Tính năng/cách thu thập | Tác dụng | Giới hạn |
| --- | --- | --- |
| **Manual explore qua proxy** | Quan sát chính xác luồng người dùng thực hiện | Chỉ bao phủ màn hình/role đã tương tác |
| **HTTP history và Sites tree** | Xem URL, method, request/response đã thấy | Một node trong tree không phản ánh mọi biến thể payload |
| **Import OpenAPI** (nếu add-on/phiên bản hỗ trợ) | Tạo danh sách operation từ hợp đồng | Schema có thể thiếu/khác runtime |
| **Traditional Spider** | Tìm link/đường dẫn từ HTML | Tạo request; không biết mọi endpoint API |
| **AJAX Spider** | Khám phá UI động qua trình duyệt tự động | Có thể kích hoạt tương tác/trạng thái; không dành cho scan không kiểm soát |
| **Passive scan** | Đánh giá traffic đã ghi nhận | Không tự chứng minh một tham số có lỗ hổng |
| **Active scan** | Gửi request biến thể để tìm lỗi | Cần quyền, scope và môi trường cô lập; có nguy cơ thay đổi trạng thái |

**ZAP không thay thế API inventory hoặc source review.** Đặc biệt, những field chỉ xuất hiện trong JSON body theo vai trò khác, tham số bị UI ẩn hoặc WebSocket/gRPC message có thể không hiện trong một lượt crawl.

### 13.3. Quy trình đọc một request trong proxy

Giả sử history ghi:

~~~http
GET /api/products?sort=name&size=10 HTTP/1.1
Host: lab.example.test
Accept: application/json
Cookie: session=<redacted>
~~~

Hãy ghi:

- **Operation:** GET /api/products, HTTP/JSON.
- **Query observed:** sort, size.
- **Headers observed:** Accept; cookie session (chỉ ghi tên, không giá trị).
- **Role:** tài khoản thử đang đăng nhập.
- **Not yet observed:** các query tùy chọn khác trong spec, body (không có), header auth do SDK khác gửi.
- **Next safe action:** so OpenAPI và handler, thử đọc dữ liệu giả với giá trị hợp lệ khác nếu được cấp quyền.

Không dùng kết quả này để viết “đã kiểm thử mọi tham số của catalog”. Nó chứng minh **chỉ một request variant đã được quan sát**.

## 14. Đối chiếu SAST và DAST để tìm khoảng trống

Ở phía code, các framework thường cung cấp nhiều điểm nhận input:

~~~java
@GetMapping("/api/products/{id}")
public ProductView getProduct(
        @PathVariable String id,
        @RequestParam(defaultValue = "summary") String view,
        @RequestHeader(value = "X-Lab-Trace", required = false) String trace) {
    return productService.find(id, view, trace);
}
~~~

~~~python
from flask import request

product_id = request.view_args.get("id")
sort = request.args.get("sort", "name")
token = request.headers.get("Authorization")
locale = request.cookies.get("locale")
body = request.get_json(silent=True) or {}
~~~

Các ví dụ cho thấy nhiều **input API** không xuất hiện cùng lúc trong ZAP history. Một phân tích source-code có thể bổ sung **mapping annotations, DTO fields, handler, middleware và custom wrappers** cho inventory.

| Câu hỏi | DAST/ZAP giúp gì? | SAST/Semgrep/CodeQL giúp gì? |
| --- | --- | --- |
| Route có xuất hiện khi ứng dụng chạy? | Quan sát request/response | Thấy mapping trong code, nhưng chưa chắc deploy |
| Tham số nào đã được client gửi? | Có bằng chứng traffic thực | Có thể liệt kê binder/DTO được code chấp nhận |
| Dữ liệu đi đến đâu? | Suy từ hành vi; không thấy đầy đủ logic nội bộ | Lần theo input tới SQL/HTML/file/HTTP sink tùy model |
| Có auth/permission check? | Kiểm thử bằng vai trò/fixture | Tìm annotation, middleware, policy, guard hoặc absence |
| Có tham số chưa được kiểm thử? | Khoảng trống traffic/role | So lại handler/DTO/source và hợp đồng |
| Có chắc tham số gây lỗ hổng? | Cần test có đối chứng và impact | Cần xem trace, runtime reachability và sanitizer |

**Semgrep và CodeQL không tự thay thế bước discovery:** các rule có thể bỏ qua framework tùy chỉnh, reflection, deserialization hoặc lớp wrapper. Ngược lại, việc ZAP thấy field trong response không chứng minh một đường xử lý nguy hiểm. Hai nguồn bổ sung nhau và đều cần ghi giới hạn.

### 14.1. Mẫu đối chiếu một trường nhạy cảm

~~~text
Source contract: PATCH /api/users/{id} accepts displayName, locale
Observed traffic: displayName only
Source review: controller DTO also maps locale
Unknown: hidden field adminFlag in internal entity is externally bindable?
Action: review DTO/mapper and create a safe negative test in lab
Conclusion: locale is in scope; adminFlag is unverified, not confirmed vulnerable
~~~

Đặc biệt với **mass assignment**, không thử cập nhật quyền trên tài khoản production chỉ vì thấy tên field trong code. Trong lab, có thể dùng đối tượng giả và tài khoản không có quyền để xác minh server từ chối field nhạy cảm.

## 15. Ma trận kiểm thử tham số và điều kiện thực thi

Một tham số không tồn tại độc lập với **role, tenant, content type và trạng thái phiên**.

### 15.1. Ma trận inventory cơ bản

| Operation | Vị trí | Tham số | Vai trò | Nguồn bằng chứng | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| GET /products/{id} | Path | id | Guest | OpenAPI + traffic | Observed |
| GET /products/{id} | Query | include | Guest | OpenAPI | Documented, unobserved |
| GET /products/{id} | Header | X-Lab-Trace | Guest | Controller | Source-only, unobserved |
| GET /me | Cookie | session | User | Proxy history | Observed, secret redacted |
| PATCH /me | JSON body | displayName | User | Traffic + DTO | Observed |
| PATCH /me | JSON body | locale | User | DTO | Not yet exercised |
| POST /payments/capture | JSON body | amount | Sandbox operator | API contract | **Excluded from read-only scan** |

Thêm **owner, environment, thời điểm, commit, test case, risk và lý do loại trừ** khi triển khai thực tế.

### 15.2. Trạng thái inventory không nên gộp

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Documented** | Tên tham số có trong contract |
| **Source-observed** | Thấy trong handler/binder hoặc code dùng input |
| **Traffic-observed** | Thấy trong request đã ghi nhận |
| **Verified supported** | Đã xác minh runtime nhận/diễn giải trong điều kiện thử |
| **Rejected by design** | Input không được chấp nhận theo hợp đồng |
| **Excluded intentionally** | Không được thử vì có tác dụng phụ hoặc ngoài scope |
| **Untested** | Chưa đủ quyền, dữ liệu hoặc điều kiện kiểm thử |
| **Scan failure** | Scanner/test không hoàn thành vì lỗi kỹ thuật |

**Excluded** không giống **passed**; **documented** không giống **implemented**; **traffic-observed** không giống **tested for vulnerabilities**.

## 16. Cách đo coverage có ý nghĩa

Không nên dùng một tỷ lệ “bao phủ 100%” thiếu định nghĩa. Với bề mặt tham số, có nhiều mẫu số:

1. **Endpoint coverage:** số operation có bằng chứng traffic hoặc test / tổng operation đã biết.
2. **Parameter inventory coverage:** số tham số có tên/vị trí/schema/owner rõ / tổng tham số đã biết từ các nguồn.
3. **Parameter exercise coverage:** số tham số đã được thực hiện test phù hợp / số tham số trong phạm vi được phép test.
4. **Role coverage:** số tổ hợp **operation × role/tenant** có test / tổ hợp ưu tiên theo mô hình đe dọa.
5. **Media type coverage:** JSON/form/multipart và các representation được hỗ trợ có được quan sát/test không?
6. **Security behavior coverage:** kiểm tra validation, authorization, xử lý input và side effect cho các trường có rủi ro cao.

Một chỉ số minh họa (không phải số liệu repository thật):

~~~text
Inventory: 40 operations / 95 parameters
Allowed for non-destructive DAST: 25 operations / 60 parameters
Traffic-observed: 22 operations / 41 parameters
Verified through safe tests: 18 operations / 32 parameters
Excluded with reason: 15 operations / 35 parameters
Untested allowed parameters: 28
~~~

**Số “untested allowed parameters” cần được theo dõi**, không thể bị xóa khỏi dashboard chỉ vì scanner không tạo alert. Nếu một operation có body chứa 20 field nhưng chỉ gửi 2 field trong một request, lưu lượng đó không chứng minh đủ bao phủ schema.

## 17. Ưu tiên tham số theo rủi ro

| Tín hiệu ưu tiên | Ví dụ | Vì sao cần xem xét |
| --- | --- | --- |
| **Định danh tài nguyên** | userId, orderId, tenantId | BOLA/IDOR hoặc truy cập sai tenant |
| **URL/host/path** | callbackUrl, imageUrl, filePath | SSRF, path traversal và truy cập tài nguyên ngoài phạm vi |
| **Điều kiện truy vấn** | sort, filter, search, fields | SQL injection, lộ dữ liệu, chi phí truy vấn |
| **Trường quyền/trạng thái** | role, approved, ownerId, isAdmin | Mass assignment, bỏ qua logic nghiệp vụ |
| **Tiền tệ và giao dịch** | amount, currency, refundReason | Thay đổi tài sản, cần sandbox và policy nghiêm |
| **Header định danh/cổng mạng** | Host, Forwarded, X-Tenant-Id | Ranh giới tin cậy giữa client/proxy/backend |
| **Session/cookie** | session, csrfToken | Authentication/session handling |
| **File upload** | filename, MIME, content | Parser, storage, kích thước, quyền file |
| **Paging và batch** | limit, pageSize, count | Lạm dụng tài nguyên, tải bất thường |
| **Cờ hành vi** | notify, sendEmail, dryRun | Có thể gây side effect khi scanner thăm dò |

**Ưu tiên cao không có nghĩa được phép gửi request thử.** Với endpoint thanh toán hoặc xóa, SAST/source review và test integration dùng fake dependency thường an toàn hơn một DAST crawler tự động.

## 18. Quy trình làm việc có thể lặp lại trong CI/CD

~~~mermaid
flowchart TD
    A["Thay đổi API hoặc controller"] --> B["Đối chiếu contract, DTO, routes"]
    B --> C["Cập nhật inventory và risk classification"]
    C --> D{"Scope và test fixture đã an toàn?"}
    D -->|Không| E["Block test có tác động, chuyển owner review"]
    D -->|Có| F["Thu traffic/test từ staging cô lập"]
    F --> G["So coverage với inventory"]
    G --> H["Semgrep/CodeQL + DAST theo mục tiêu"]
    H --> I["Triage finding và lỗ hổng coverage"]
    I --> J["Báo cáo, regression và release gate"]
~~~

Trong pipeline:

- **API contract check:** khi thêm operation/field mới, xác nhận owner, quyền, dữ liệu và tác động đã được mô tả.
- **Static analysis:** Semgrep/CodeQL kiểm tra mã nguồn tương ứng; không dùng số finding làm thước đo coverage duy nhất.
- **DAST discovery được phép:** import API contract nếu được hỗ trợ, chạy các smoke test chỉ đọc với fixture và proxy history.
- **Security test riêng:** với phân quyền, dùng user/tenant A/B và đối tượng giả; với input có tác dụng phụ, fake/sandbox.
- **Coverage gate:** không pass khi module/operation quan trọng mới chưa được phân loại hoặc test bắt buộc không chạy.
- **Failure gate:** phân biệt **scanner error, auth failure, timeout, out-of-scope và zero findings**.
- **Artifact:** lưu report đã che secret và phiên bản build/scanner/rule set; kiểm soát quyền truy cập, retention.

Ví dụ chính sách logic (để đọc, **không phải cấu hình ZAP hoặc một CI engine có thể dùng trực tiếp**):

~~~yaml
target_environment: isolated-lab
authorized_scope:
  hosts: [lab.example.test]
  operations:
    - GET /api/products
    - GET /api/products/{id}
    - GET /api/users/me
disallowed_for_crawler:
  - DELETE /api/orders/{id}
  - POST /api/payments/capture
  - POST /api/mail/send
authentication:
  accounts: [lab-user-a, lab-user-b]
  secrets_in_artifacts: false
checks:
  - compare_contract_to_observed_inputs
  - record_untested_and_excluded
  - fail_if_required_scan_incomplete
network:
  external_egress: deny_by_default
~~~

Chính sách mô tả chỉ hữu ích khi thực sự có bước **thực thi** ở scanner, gateway/test harness và hạ tầng. Nếu code thay đổi nhưng bản đồ endpoint không được cập nhật, hệ thống có thể có “coverage cao” trên inventory đã lỗi thời.

## 19. Bài thực hành trên API lab

Giả sử một ứng dụng lab có các operation sau:

~~~text
GET   /api/products/{productId}
GET   /api/products?category=&sort=&size=
GET   /api/orders/{orderId}
PATCH /api/profile
POST  /api/attachments
POST  /api/receipts/send
~~~

Trong lab, nhóm có hai tài khoản **user A** và **user B**, fixture sản phẩm/đơn hàng giả và một mail sink. Đầu tiên chỉ cho phép khám phá các request **GET đã xác minh không gây tác động**; các request PATCH, POST phải được đánh giá tác động và test riêng.

### Bước 1 — Lập giả thuyết inventory

Ghi ít nhất:

- **productId**, **orderId** ở path, gắn quan hệ quyền.
- **category**, **sort**, **size** ở query, gắn type/range và default.
- **Authorization/Cookie** theo cơ chế xác thực lab, ghi tên và vai trò, không ghi giá trị.
- **Profile body** từ DTO OpenAPI/code, gồm nested fields nếu có.
- **Attachment body** với filename, Content-Type, kích thước và phần text nếu có.
- **Receipt/send** thuộc nhóm có side effect, **không dùng crawler tự động**.

### Bước 2 — Quan sát bằng client/proxy an toàn

Trong local lab đã dựng và cấp quyền, gửi một request đọc:

~~~bash
curl --request GET \
  --url "http://127.0.0.1:8000/api/products?category=books&sort=name&size=10" \
  --header "Accept: application/json"
~~~

Đây là ví dụ **curl cho server do nhóm kiểm soát trên localhost**. Chỉ chạy khi endpoint là service lab thật, không tự thay URL thành site ngoài quyền. Nếu backend yêu cầu xác thực, dùng cơ chế lưu test token an toàn và không đưa token vào command/report công khai.

### Bước 3 — Đối chiếu giao diện khác

Tìm những tham số UI chưa gọi nhưng xuất hiện trong OpenAPI/controller, chẳng hạn **include=details**, **If-Match** hoặc **profile.locale**. Đánh dấu chúng là **documented/source-observed**, không vội xem là đã được thực thi. Kiểm tra quyền của user A/B với **orderId giả**, không duyệt ID khách hàng thật.

### Bước 4 — Đánh giá rủi ro

Sắp xếp ưu tiên:

- **orderId**: kiểm tra BOLA bằng user A/B và fixture.
- **sort**: xem danh sách cột được phép, code có dùng placeholder/allowlist hay ghép SQL.
- **attachment.filename**: xem lưu file và đường dẫn; test bằng text canary.
- **receipt/send**: chỉ kiểm thử bằng fake/mail sink và có sự cho phép riêng.

### Bước 5 — Kết luận coverage và bàn giao

Mẫu bảng kết quả:

| Mục | Bằng chứng | Kết luận đúng mức |
| --- | --- | --- |
| GET /products: category | OpenAPI + request GET lab | Đã quan sát input và response |
| GET /products: sort | Controller + traffic | Có trong scope; cần kiểm tra cách dùng ở repository |
| GET /orders/{orderId} | API contract, user A/B fixture | Đã lập kế hoạch kiểm tra quyền; chỉ confirmed nếu có kết quả thực |
| PATCH /profile body | DTO trong source | Đã nhận diện schema, chưa được tự động fuzz |
| POST /attachments | Spec multipart | Đã nhận diện bề mặt, cần test cô lập |
| POST /receipts/send | Flow gửi mail | Excluded khỏi crawler, có kịch bản fake riêng |

**Sản phẩm nộp:** inventory có **operation, phương thức, tên và vị trí tham số, schema, role, source evidence, status, tác động, owner và next test**. Báo rõ các tham số chưa được thực thi, thay vì chỉ cung cấp ảnh chụp ZAP Sites tree.

## 20. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “ZAP tìm được URL tức là mọi tham số của URL đã được kiểm tra.” | Một URL có thể có nhiều method, body variants, cookie, header và operation nội bộ chưa thấy. |
| “GET luôn an toàn để spider.” | Một ứng dụng có thể triển khai GET gây tác dụng phụ; phải phân loại hành vi trước. |
| “Có field trong OpenAPI nghĩa là backend hỗ trợ đúng như vậy.” | Contract có thể lỗi thời; cần so code và traffic runtime. |
| “Thấy header X-Forwarded-For thì giá trị luôn đáng tin.” | Header chỉ đáng tin khi được xử lý qua trusted proxy/config rõ ràng. |
| “UUID hợp lệ thì user có quyền với đối tượng.” | Validation định dạng không thay authorization đối tượng. |
| “Cookie flag Secure/HttpOnly/SameSite tự giải quyết mọi CSRF/XSS.” | Các cờ có phạm vi bảo vệ riêng, cần xem ngữ cảnh và cơ chế khác. |
| “Có tham số debug là chắc có lỗi.” | Đó là dấu hiệu cần xác minh xem có được xử lý, cấp quyền và triển khai không. |
| “Quét không có alert là đã bao phủ input.” | Có thể thiếu account, path, schema, file, rule hoặc scanner lỗi. |
| “SAST báo input tới sink thì đã chứng minh khai thác.” | Trace cần xác minh sanitizer, reachability và hành vi runtime. |

## 21. Câu hỏi tự đánh giá

**Câu 1.** Vì sao cùng path **/orders/{id}** nhưng **GET** và **PATCH** nên được ghi như hai operation khác nhau?

**Câu 2.** Khi thấy **tag=blue&tag=sale**, có thể khẳng định backend sử dụng một mảng gồm hai giá trị không?

**Câu 3.** Vì sao một header **X-Tenant-Id** do client gửi không thể mặc nhiên được xem là quyền truy cập tenant đó?

**Câu 4.** OpenAPI liệt kê body JSON gồm **user.name** và **user.role**, nhưng UI chỉ gửi **user.name**. Những trạng thái nào phù hợp để ghi nhận?

**Câu 5.** Tại sao một cookie **session** cần được đưa vào inventory dù không được ghi giá trị?

**Câu 6.** GraphQL có một URL /graphql, nhưng nhiều operation và arguments. Vì sao chỉ lập inventory theo URL không đủ?

**Câu 7.** Trong ZAP, passive scan không có finding trên trang /pay. Có thể kết luận đã kiểm thử an toàn thanh toán không?

**Câu 8.** Trình quét không thể đăng nhập nên không thấy endpoint dành cho quản trị. Báo cáo coverage nên ghi gì?

**Câu 9.** Một DTO có trường ownerId nhưng business API không cho sửa chủ sở hữu. Việc trường xuất hiện trong code có đủ chứng minh mass assignment không?

**Câu 10.** Sau khi thêm field mới vào requestBody, điều kiện nào phải được xác minh trước khi CI coi mức độ bao phủ đạt?

### Gợi ý trả lời

1. Method thay đổi hành vi, schema, quyền và tác động; GET đọc còn PATCH có thể sửa dữ liệu.
2. Không. Parser/framework có thể lấy first/last, list hoặc từ chối; cần đọc contract và xác minh trong lab.
3. Header client có thể giả mạo; server phải ràng buộc tenant với principal và chính sách quyền.
4. **user.name** có thể traffic-observed; **user.role** documented/source-observed nhưng chưa xác minh runtime hoặc quyền ghi.
5. Tên và thuộc tính cookie thuộc bề mặt session/auth; giá trị thường là credential nhạy cảm cần được che.
6. Query/mutation, variables, resolver và quyền field/object là bề mặt nghiệp vụ khác nhau nằm sau cùng một URL.
7. Không. Passive alert rỗng không kiểm tra đầy đủ hành vi nghiệp vụ; thanh toán phải dùng kịch bản sandbox/fake riêng.
8. Ghi **authentication failure/untested role/coverage gap** hoặc scan failure thích hợp; không gọi là an toàn.
9. Không. Cần kiểm tra DTO binding, mapper, guard và hành vi thực tế bằng tài khoản/dữ liệu giả.
10. Phải cập nhật inventory, phân loại tác động, xác định owner/scope, thêm test hoặc lý do exclusion, và kiểm tra job thực sự chạy.

**Ghi nhớ:** khám phá bề mặt tham số cần đi theo chuỗi **operation → vị trí input → schema → vai trò/trust boundary → bằng chứng từ contract/code/traffic → phép thử an toàn → coverage**. Hãy kết hợp **OpenAPI, mã nguồn, HTTP history trong ZAP và các kết quả Semgrep/CodeQL**, nhưng luôn phân biệt **đã phát hiện tham số**, **đã thực thi tham số** và **đã xác minh lỗi bảo mật**. Trong CI/CD, một bề mặt chưa kiểm thử phải được ghi rõ, không biến thành kết quả pass chỉ vì chưa có cảnh báo.
