# Các lỗi thiết kế khi dùng GET để thay đổi dữ liệu hoặc POST cho mọi thao tác

Một API có thể “chạy được” khi mọi endpoint đều nhận HTTP request và trả JSON, nhưng vẫn là một **hợp đồng giao tiếp nguy hiểm hoặc khó tích hợp** nếu dùng phương thức HTTP sai ý nghĩa. Hai lỗi thường gặp nhất là:

1. Dùng `GET` để **thực hiện thay đổi nghiệp vụ**, chẳng hạn xóa đơn, trừ tiền, xác nhận giao hàng hoặc gửi email.
2. Dùng `POST` cho **mọi thao tác**, kể cả tra cứu một đối tượng hay liệt kê dữ liệu, khiến các hệ thống tích hợp không tận dụng được ngữ nghĩa chuẩn của HTTP.

Vấn đề không nằm ở “đẹp hay xấu” của URL. HTTP method là tín hiệu cho client, thư viện HTTP, trình duyệt, proxy, cache, hệ thống giám sát và những bên trung gian biết **request có được phép chỉ đọc, có thể gọi lại an toàn, có cần chống trùng và có thể cache hay không**.

Bài học này thuộc phần **Ngữ nghĩa phương thức HTTP và thao tác tài nguyên**. Mục tiêu là nhận diện thiết kế sai, giải thích hậu quả ở tầng mạng và nghiệp vụ, rồi lựa chọn phương thức phù hợp với tài nguyên và nhu cầu tích hợp. Các ví dụ dựa trên API bán hàng, đặt chỗ và đơn hàng, nhưng nguyên tắc áp dụng rộng cho hệ thống nội bộ lẫn API đối tác.

## 1. HTTP method là một phần của hợp đồng, không chỉ là cú pháp

Xét hai yêu cầu trông giống nhau về URL:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

~~~http
DELETE /v1/orders/ord_517 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

Cùng chỉ tới một đơn hàng, nhưng **ý định tương tác khác hẳn**: `GET` đề nghị đọc biểu diễn; `DELETE` đề nghị gỡ liên kết của tài nguyên tại URI đích theo hợp đồng. Việc `DELETE` có được phép thực thi trên đơn hàng hay không còn phụ thuộc vòng đời và quy tắc nghiệp vụ.

Nếu thay bằng:

~~~http
GET /v1/orders/ord_517?delete=true HTTP/1.1
~~~

API đã đánh tráo ngữ nghĩa: thành phần bên ngoài có quyền hiểu đây là một thao tác **an toàn để đọc**, trong khi server lại định xóa dữ liệu.

Tương tự, nếu một API chỉ công bố:

~~~text
POST /v1/api
body: {"action":"getOrder","orderId":"ord_517"}

POST /v1/api
body: {"action":"deleteOrder","orderId":"ord_517"}

POST /v1/api
body: {"action":"listOrders","status":"confirmed"}
~~~

thì **method và URI không còn giúp client nhận ra tác vụ**. Có thể vẫn triển khai được như một RPC endpoint có chủ đích, nhưng phải tự mô tả nhiều đặc tính mà một API tài nguyên có thể biểu đạt bằng HTTP sẵn có.

### Bảng ngữ nghĩa cơ bản

| Phương thức | Mục đích thường gặp | Safe? | Idempotent theo ngữ nghĩa HTTP? |
| --- | --- | --- | --- |
| `GET` | Đọc tài nguyên hoặc danh sách | Có | Có |
| `HEAD` | Đọc metadata như GET nhưng không nhận response body | Có | Có |
| `OPTIONS` | Hỏi các lựa chọn giao tiếp được hỗ trợ | Có | Có |
| `POST` | Gửi biểu diễn để tài nguyên đích xử lý; thường dùng để tạo | Không được bảo đảm | Không mặc định |
| `PUT` | Tạo/thay thế trạng thái tài nguyên tại URI xác định | Không | Có |
| `PATCH` | Áp dụng thay đổi một phần theo định dạng patch | Không | Không mặc định |
| `DELETE` | Yêu cầu gỡ liên kết tài nguyên tại URI đích | Không | Có |

`TRACE` cũng được HTTP phân loại là safe/idempotent, nhưng thường bị vô hiệu hóa vì cân nhắc bảo mật và không phải phương thức tiêu biểu để thiết kế API tích hợp.

**Safe** và **idempotent** là hai đặc tính khác nhau; không được dùng thay thế cho nhau. Phần tiếp theo làm rõ sự khác biệt, vì đây là gốc của cả hai lỗi thiết kế.

## 2. Safe không có nghĩa server tuyệt đối không ghi bất cứ thứ gì

Một phương thức **safe** biểu thị rằng client **không yêu cầu và không chịu trách nhiệm cho thay đổi trạng thái nghiệp vụ** như tác dụng dự kiến của request.

Ví dụ một `GET` hợp lệ:

~~~http
GET /v1/products/sku_17 HTTP/1.1
Accept: application/json
~~~

Server có thể vẫn thực hiện việc nội bộ như:

- Ghi access log, metric hoặc trace.
- Cập nhật bộ đếm phục vụ vận hành.
- Làm ấm cache hoặc làm mới một bản cache.
- Tự động xử lý công việc duy trì hệ thống độc lập với ý định của client.

Những tác động phụ không phải thay đổi nghiệp vụ mà client yêu cầu. Điều cốt lõi là **gửi lại GET không được cố tình tạo đơn hàng, chuyển tiền, xóa tài nguyên, cấp quyền hoặc gửi lệnh tác động ra thế giới bên ngoài**.

### Ví dụ sai: GET xóa tài nguyên

~~~http
GET /v1/orders/ord_517/delete HTTP/1.1
~~~

Mặc dù URL chứa động từ `delete`, **HTTP method vẫn là GET**. Với client và nhiều thành phần trung gian, request này mang ngữ nghĩa đọc an toàn. Nếu handler thực sự xóa đơn, thiết kế đã vi phạm cam kết đó.

### Ví dụ sai: GET khởi tạo giao dịch thanh toán

~~~http
GET /v1/payments/pay_88/capture HTTP/1.1
~~~

Giao dịch capture tiền là hiệu ứng nghiệp vụ quan trọng. Không nên đặt ở GET vì một lần truy cập hoặc quét liên kết có thể gây hiệu ứng không mong muốn.

### Trường hợp dễ nhầm: GET tạo một bản ghi thống kê

Nếu khi đọc sản phẩm, server tăng `viewCount` để thống kê, đây có thể là hệ quả vận hành của hoạt động đọc. Nhưng nếu `viewCount` trực tiếp làm thay đổi **hạn mức người dùng, phí phải trả, quyền truy cập hoặc trạng thái hoàn thành bài học**, thì thay đổi đã trở thành nghiệp vụ đáng kể. Cần đánh giá lại hợp đồng hoặc tách thao tác ghi nhận ra một request không safe.

Quy tắc thực hành: hãy hỏi **“Một hệ thống tự động có thể gọi đường dẫn này để xem trước, lập chỉ mục hoặc kiểm tra cache mà không gây quyết định nghiệp vụ mới không?”**. Nếu câu trả lời là không, endpoint đó không nên triển khai hành động bằng `GET`.

## 3. Idempotency là gì và khác safe ở đâu?

Một thao tác **idempotent** khi nhiều lần gửi **cùng một yêu cầu** có hiệu ứng dự kiến đối với trạng thái server tương đương với gửi một lần. Điều này **không có nghĩa mọi response phải giống nhau**, hoặc server không ghi log các request.

Ví dụ:

~~~http
PUT /v1/users/usr_17/preferences HTTP/1.1
Content-Type: application/json

{
  "language": "vi",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

Nếu API định nghĩa `PUT` thay thế biểu diễn tùy chọn này, gửi lại cùng nội dung sẽ hướng tài nguyên về cùng trạng thái mục tiêu. Vì vậy `PUT` là idempotent theo ý nghĩa HTTP.

~~~http
DELETE /v1/saved-searches/ss_91 HTTP/1.1
~~~

`DELETE` cũng idempotent về hiệu ứng: gửi lại không nên tạo ra tác dụng xóa thêm các tài nguyên khác. Lần đầu có thể trả `204 No Content`; lần sau có thể trả `404 Not Found`. **Khác response code không làm mất đặc tính idempotent**.

Ngược lại, request:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 2}
  ]
}
~~~

có thể tạo một đơn hàng mới **mỗi lần gọi** nếu backend không có cơ chế chống trùng. Do đó `POST` **không mặc định** idempotent, mặc dù một API cụ thể hoàn toàn có thể làm nó idempotent theo cơ chế ứng dụng.

### Safe so với idempotent

| Yêu cầu | Safe | Idempotent | Giải thích |
| --- | --- | --- | --- |
| `GET /orders/ord_517` | Có | Có | Chỉ đọc |
| `DELETE /saved-searches/ss_91` | Không | Có | Xóa có tác động, nhưng gửi lặp không xóa thêm đối tượng khác |
| `PUT /preferences` với cùng body | Không | Có | Ghi một trạng thái đích nhất định |
| `PATCH /counter` “tăng thêm 1” | Không | Không mặc định | Gửi hai lần có thể tăng 2 |
| `PATCH /preferences` “đặt language=vi” | Không | Có thể được thiết kế idempotent | Phụ thuộc cú pháp và cách server áp dụng |
| `POST /orders` tạo mới | Không | Không mặc định | Gửi lặp có thể tạo nhiều đơn |

**Cẩn trọng:** tính idempotent ở tầng HTTP không tự giải quyết mọi lỗi cạnh tranh. Một `PUT` với điều kiện `If-Match` có thể trả `412 Precondition Failed` ở lần lặp sau khi phiên bản đã đổi. Đặc tính ngữ nghĩa về hiệu ứng vẫn cần được phân biệt với việc mỗi response có thành công hay không.

## 4. Vì sao GET thay đổi dữ liệu đặc biệt nguy hiểm?

Một request `GET` có thể được tạo hoặc gửi lại bởi nhiều thành phần mà **người dùng không chủ ý ra lệnh thực thi nghiệp vụ**.

~~~mermaid
flowchart TD
    U["Người dùng mở trang chứa liên kết"] --> B["Trình duyệt / ứng dụng"]
    B --> P["Link preview / prefetch / crawler"]
    B --> C["Cache / proxy / monitoring"]
    P --> G["GET /orders/ord_517/cancel"]
    C --> G
    G --> X["Handler sai: đổi trạng thái đơn"]
    X --> Y["Hủy đơn ngoài ý muốn"]
~~~

Tùy môi trường, các bên có thể gửi GET cho mục đích:

- **Link preview:** ứng dụng chat lấy metadata của URL trước khi người nhận mở.
- **Prefetch hoặc prerender:** trình duyệt/framework tải trước một trang hoặc tài nguyên có thể được truy cập.
- **Crawler và indexer:** hệ thống lập chỉ mục theo các liên kết đã tìm thấy.
- **Health check hoặc monitoring:** hệ thống vận hành thử gọi URL để xem tính sẵn sàng.
- **Cache validation hoặc reload:** thư viện/proxy kiểm tra tài nguyên nhiều lần.
- **Retry:** client hoặc tầng mạng có thể gửi lại yêu cầu đọc idempotent sau lỗi tạm thời.

Không phải mọi thành phần đều luôn tự động gọi mọi GET; rủi ro ở đây là **giao thức cho phép và hệ sinh thái thường giả định GET là an toàn**. Thiết kế một GET gây tác động sẽ khiến hành vi ngoài ý muốn trở nên khả thi.

### Kịch bản: đường dẫn “hủy đơn” trong email

Giả sử email gửi đến nhân viên chứa liên kết:

~~~text
https://api.example.com/v1/orders/ord_517/cancel
~~~

Nếu mở URL bằng GET trực tiếp hủy đơn, một hệ thống quét liên kết để kiểm tra bảo mật hoặc hiển thị preview có thể vô tình kích hoạt thao tác. Dùng thêm query `?confirm=true` **không sửa được vấn đề**: method vẫn là GET và query chỉ là dữ liệu.

Cách thiết kế an toàn hơn:

1. `GET /orders/ord_517` hoặc trang xem trước chỉ **đọc trạng thái và điều kiện hủy**.
2. Người dùng thực hiện một hành động rõ ràng trên giao diện.
3. Client gửi một request không safe, ví dụ `POST` tạo **cancellation request** hoặc một thao tác `PATCH` hợp lệ.
4. Backend kiểm tra token, quyền, trạng thái, idempotency và trả kết quả có ý nghĩa.

Một trang HTML có thể dùng GET để **hiển thị biểu mẫu xác nhận**, nhưng request thay đổi nghiệp vụ phải là phương thức phù hợp riêng.

## 5. GET có hiệu ứng ghi còn làm phức tạp bảo mật

Vấn đề không chỉ là crawler. Nếu dùng cookie tự động gắn khi duyệt, một liên kết hoặc tài nguyên được nhúng ở trang khác có thể tạo request tới một endpoint GET gây thay đổi trạng thái, tùy chính sách cookie, browser và bảo vệ CSRF được áp dụng.

Ví dụ endpoint sai:

~~~http
GET /v1/accounts/me/change-email?to=other@example.com HTTP/1.1
Cookie: session=<session-cookie>
~~~

Cập nhật email là hành vi ghi và cần **xác thực, phân quyền, kiểm tra lại danh tính khi thích hợp và chống CSRF ở ngữ cảnh dùng cookie**. Chuyển sang `POST` không tự động ngăn CSRF; API dùng cookie vẫn cần cơ chế bảo vệ phù hợp (ví dụ CSRF token, kiểm tra Origin/Referer khi phù hợp và chính sách SameSite). Nhưng dùng GET cho thay đổi nghiệp vụ **mâu thuẫn với nguyên tắc safe**, làm một lớp phòng vệ quan trọng không còn phù hợp.

Những điểm cần nhớ:

- **Không coi việc biết URL hoặc ID là quyền thao tác**: luôn kiểm tra quyền đối với tài nguyên cụ thể.
- **GET không phải nơi truyền token bí mật qua query**: URL dễ xuất hiện trong log, lịch sử và những lớp trung gian.
- **Không dùng GET để “chạy lệnh nhưng giấu trong path”**: tên endpoint không thay đổi ý nghĩa của method.
- **Bảo vệ chống CSRF cần xét cơ chế xác thực**: cookie khác bearer token gửi trong header; không suy ra một endpoint đã an toàn chỉ vì đổi phương thức.
- **Kiểm soát tác dụng sau retry**: thao tác thanh toán, email, giữ chỗ và xuất hàng cần nhận diện yêu cầu ghi trùng.

## 6. Dùng POST cho mọi thao tác làm mất những khả năng gì?

Hãy xem một API kiểu “tất cả dùng POST”:

~~~http
POST /v1/execute HTTP/1.1
Content-Type: application/json

{
  "action": "getOrder",
  "orderId": "ord_517"
}
~~~

Nó **có thể hoạt động đúng về mặt kỹ thuật**. Nhưng vì URL và method không phản ánh rõ tài nguyên và ý định, client và các thành phần trung gian mất nhiều thông tin hữu ích.

| Vấn đề | Khi dùng đúng method và URI tài nguyên | Khi dồn mọi thứ vào POST |
| --- | --- | --- |
| Đọc tài nguyên | `GET /orders/{id}` rõ ràng | Phải parse body `action=getOrder` |
| Cache HTTP | GET/HEAD có mô hình cache được hỗ trợ rộng rãi theo quy tắc cache | POST cũng có khả năng cache trong những điều kiện HTTP cụ thể, nhưng hỗ trợ và cấu hình phổ biến hạn chế hơn |
| Retry | GET/HEAD/PUT/DELETE có ngữ nghĩa idempotent | POST không mặc định idempotent, cần quy tắc bổ sung cho từng action |
| Monitoring | Dễ phân nhóm theo method và route | Một route chung che khuất loại nghiệp vụ |
| Phân quyền | Có thể gắn policy theo route, method và tài nguyên | Gateway thường phải hiểu body hoặc đẩy toàn bộ logic về backend |
| API documentation | Phân biệt tài nguyên và thao tác dễ hơn | Phải tự mô tả dispatcher và biến thể body |
| Công cụ HTTP | Browser, proxy và SDK có sẵn các quy tắc GET, cache, conditional request | Muốn dùng các khả năng tương đương thường cần thiết kế thêm |
| Tính tương thích | Thêm trường tùy chọn hoặc endpoint mới dễ phân lập ảnh hưởng | Thay đổi dispatcher có thể ảnh hưởng nhiều action trên cùng endpoint |
| Lỗi | Status và route biểu thị tình huống rõ hơn | Dễ hình thành mẫu `200` với `success=false` cho mọi trường hợp |

**Không nên khẳng định POST “không bao giờ cache được”.** HTTP có cơ chế cho phép cache một số response POST khi có metadata phù hợp và điều kiện cụ thể; song trong API thông thường, `GET` vẫn là lựa chọn dễ sử dụng và có khả năng tương tác tốt nhất cho việc **truy xuất tài nguyên**.

### Cùng một thao tác đọc có thể viết rõ ràng hơn

Thay vì:

~~~http
POST /v1/execute HTTP/1.1
Content-Type: application/json

{"action":"getOrder","orderId":"ord_517"}
~~~

nên có thể dùng:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Accept: application/json
~~~

Với tập hợp:

~~~http
GET /v1/orders?status=confirmed&limit=20 HTTP/1.1
Accept: application/json
~~~

Tên tài nguyên, bộ lọc và method đã đủ để người đọc hiểu ý định mà không cần xem body JSON của một dispatcher.

### Dùng POST cho mọi thao tác tạo lỗ hổng quan sát vận hành

Nếu tất cả request đều là `POST /v1/execute`, dashboard “latency theo endpoint” có thể trộn một truy vấn nhanh với một thao tác tạo hóa đơn chậm. Đội vận hành phải dựa vào trường `action` trong body hoặc metadata tùy biến, việc này có thể tăng rủi ro log thông tin nhạy cảm và làm chính sách API gateway phức tạp hơn.

Thay vào đó, đặt route theo tài nguyên và method giúp phân tách:

~~~text
GET    /v1/orders/{orderId}
GET    /v1/orders
POST   /v1/orders
PATCH  /v1/orders/{orderId}
DELETE /v1/saved-searches/{searchId}
~~~

Hệ thống vẫn cần trace, metric và error code; method/URI **không thay thế observability**, nhưng cung cấp cấu trúc có ích để tổ chức nó.

## 7. Khi nào POST là lựa chọn đúng?

Tránh “POST cho mọi việc” không có nghĩa tránh POST. Phương thức này phù hợp khi yêu cầu tài nguyên đích **xử lý biểu diễn theo ngữ nghĩa do chính tài nguyên đó định nghĩa**, đặc biệt với tạo mới và thao tác nghiệp vụ.

### Tạo một phần tử trong tập hợp

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [
    {"sku":"SKU-RED-01","quantity":2}
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517
Content-Type: application/json

{
  "id": "ord_517",
  "status": "draft"
}
~~~

`201 Created` và `Location` giúp client xác định tài nguyên mới. Nếu request xử lý bất đồng bộ và chưa tạo ra kết quả cuối, `202 Accepted` cùng URI theo dõi tác vụ có thể phù hợp hơn.

### Một lệnh nghiệp vụ có ngữ nghĩa rõ

Ví dụ một API đã chọn mô hình **lệnh xác nhận** thay vì cập nhật trực tiếp trường `status`:

~~~http
POST /v1/orders/ord_517/confirmation-requests HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{"requestedBy":"usr_17"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/orders/ord_517/confirmation-requests/cr_31
Content-Type: application/json

{
  "id":"cr_31",
  "status":"pending"
}
~~~

Ở đây một **yêu cầu xác nhận** có ID và vòng đời riêng; POST tạo tài nguyên yêu cầu là tự nhiên. Nếu việc xác nhận chỉ là thao tác tức thời không cần đối tượng yêu cầu riêng, API có thể chọn một endpoint lệnh rõ ràng như `POST /orders/{id}:confirm` theo quy ước công bố, hoặc cập nhật trạng thái qua `PATCH` có kiểm tra điều kiện. Điều quan trọng là **mô hình nghiệp vụ phải rõ**, không phải tránh từ “confirm” bằng mọi giá.

### Truy vấn phức tạp không gói được vào query string

Đôi khi client cần gửi một bộ lọc rất lớn hoặc dữ liệu tìm kiếm phức tạp:

~~~http
POST /v1/orders/search HTTP/1.1
Content-Type: application/json

{
  "filters": {
    "statuses": ["confirmed","fulfilled"],
    "period": {
      "from": "2026-11-01",
      "to": "2026-11-30"
    }
  },
  "sort": [
    {"field":"createdAt","direction":"desc"}
  ]
}
~~~

Đây là trường hợp POST **có thể hợp lý** với một operation đọc phức tạp nếu hợp đồng công bố rõ **không có hiệu ứng nghiệp vụ ghi**. Tuy nhiên, nó vẫn không biến POST thành phương thức safe theo ngữ nghĩa HTTP cho các thành phần trung gian. Những công cụ ngoài ứng dụng không thể tự suy ra từ method rằng đây là truy vấn chỉ đọc, và HTTP caching tiêu chuẩn có thể khó tận dụng.

Các hướng thay thế tùy nhu cầu:

- Dùng `GET /orders` với các query parameter đủ ngắn và rõ, nếu bộ lọc thông thường.
- Dùng `POST /order-search-jobs` để tạo **tài nguyên tác vụ tìm kiếm** khi xử lý lâu và có thể tra cứu kết quả.
- Dùng POST có schema truy vấn rõ khi bộ lọc thực sự phức tạp, đồng thời tài liệu hóa timeout, tính an toàn nghiệp vụ, idempotency và cách phân trang.

**Đừng đưa JSON body vào GET rồi kỳ vọng mọi client/proxy/server hiểu như nhau.** Content trong GET không có ngữ nghĩa chung được xác định để thay đổi đối tượng truy xuất; phụ thuộc vào GET body có thể làm giảm tính tương tác và gây rủi ro ở một số thành phần trung gian.

### API RPC thực sự

Một giao thức RPC qua HTTP có thể dùng POST nhất quán cho các lệnh/gọi hàm. Đây là **lựa chọn kiến trúc có chủ đích**, không tự động là “sai” nếu hệ thống hiểu và chấp nhận đánh đổi. Vấn đề là công bố API giống API tài nguyên thông thường nhưng lại dùng `POST /execute` cho mọi thứ mà không định nghĩa rõ ngữ nghĩa, retry, error handling và các ràng buộc vận hành. Với RPC, những điều đó phải được thiết kế trong hợp đồng RPC.

## 8. Chọn PUT, PATCH và DELETE theo ý nghĩa thay đổi

Không phải thao tác ghi nào cũng nên chuyển từ GET sang POST. Khi tài nguyên được nhận diện rõ, có thể dùng các method khác để diễn đạt ý định chính xác hơn.

### PUT: thiết lập trạng thái tại URI đã biết

~~~http
PUT /v1/users/usr_17/preferences HTTP/1.1
Content-Type: application/json

{
  "language": "vi",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

Ví dụ API định nghĩa `PUT` để thay thế toàn bộ biểu diễn có thể ghi của preferences. `PUT` có tính idempotent theo ngữ nghĩa: gửi lại cùng dữ liệu hướng tài nguyên về cùng trạng thái. Hợp đồng cần định nghĩa rõ trường nào có thể ghi, xử lý trường thiếu và việc tạo tài nguyên mới tại URI đích có được cho phép hay không.

### PATCH: cập nhật một phần

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-8"

{
  "deliveryNote":"Giao sau 17 giờ"
}
~~~

JSON Merge Patch có quy tắc riêng đối với `null`, mảng và giá trị không có mặt; không nên coi nó giống mọi dạng PATCH. `If-Match` có thể giúp tránh ghi đè thay đổi đồng thời khi API hỗ trợ ETag; nếu phiên bản đã đổi, server có thể trả `412 Precondition Failed`.

**PATCH không mặc định idempotent.** Ví dụ một patch theo kiểu “tăng số lượng thêm 1” gửi hai lần sẽ có hiệu ứng khác gửi một lần. Cần xét **định dạng patch và ngữ nghĩa nghiệp vụ thực tế**.

### DELETE: xóa/gỡ một tài nguyên khi được phép

~~~http
DELETE /v1/saved-searches/ss_91 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 204 No Content
~~~

`DELETE` là yêu cầu gỡ liên kết của tài nguyên tại URI đích theo ngữ nghĩa HTTP; nó **không bắt buộc backend phải xóa cứng một bản ghi vật lý**. API có thể dùng xóa mềm, lưu lịch sử hoặc áp dụng quy tắc lưu trữ. Nếu một đơn hàng không được xóa vì nghĩa vụ kế toán, không nên mở `DELETE /orders/{id}` chỉ để “đủ CRUD”. Chọn thao tác nghiệp vụ như hủy đơn, đồng thời bảo toàn lịch sử theo yêu cầu.

### So sánh nhanh việc ghi

| Ý định | Phương thức thường phù hợp | Cần công bố thêm |
| --- | --- | --- |
| Tạo đơn mới, ID do server cấp | `POST /orders` | Idempotency, `Location`, kiểm tra trùng |
| Thiết lập preference tại một URI cố định | `PUT /users/{id}/preferences` | Quy tắc thay thế, trường chỉ đọc, phiên bản |
| Đổi ghi chú giao hàng | `PATCH /orders/{id}` | Patch format, quyền sửa, ETag, xung đột |
| Xóa bộ lọc đã lưu | `DELETE /saved-searches/{id}` | Xóa mềm/cứng, quyền, lỗi khi không tồn tại |
| Gửi yêu cầu hủy có vòng đời | `POST /orders/{id}/cancellations` | Trạng thái yêu cầu, retry, theo dõi |
| Đọc trạng thái đơn | `GET /orders/{id}` | Quyền đọc, cache, ETag |

Không phải REST API nào cũng bắt buộc hỗ trợ đủ cả bốn phương thức ghi. Quyền và vòng đời nghiệp vụ quyết định thao tác nào thực sự tồn tại.

## 9. GET thay đổi dữ liệu gây ra lỗi cache và prefetch như thế nào?

Các cache và nhiều thư viện dùng các quy tắc HTTP để quyết định khi nào có thể lưu, làm mới và sử dụng lại response. GET/HEAD thường là nền tảng cho các luồng đọc dữ liệu.

Nếu thiết kế:

~~~http
GET /v1/inventory/reserve?sku=SKU-RED-01&quantity=1 HTTP/1.1
~~~

và server thực sự **giữ một đơn vị tồn kho**, có thể xuất hiện các hành vi sai:

- Một lượt prefetch làm phát sinh giữ hàng không do người dùng quyết định.
- Một lần GET lặp làm giữ thêm hàng.
- Một cache phục vụ phản hồi GET cũ, trong khi client tưởng lần này đã giữ hàng mới.
- Một hệ thống giám sát gọi endpoint để “kiểm tra hoạt động”, vô tình làm cạn tồn kho.
- Một request được retry như tác vụ đọc nhưng lại tạo hiệu ứng ghi mới.

Vấn đề không được giải quyết chỉ bằng `Cache-Control: no-store`. Header cache có thể hạn chế lưu response nhưng **không làm GET trở thành phương thức ghi phù hợp**, và không ngăn crawler, prefetch hoặc retry tự gọi endpoint.

### Thiết kế lại dưới dạng tài nguyên giữ chỗ

~~~http
POST /v1/inventory-reservations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cart-441-reserve-1

{
  "sku":"SKU-RED-01",
  "quantity":1,
  "cartId":"cart_441"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/inventory-reservations/res_88
Content-Type: application/json

{
  "id":"res_88",
  "status":"active",
  "expiresAt":"2026-11-27T10:30:00Z"
}
~~~

Hợp đồng nêu rõ đây là **tài nguyên reservation có vòng đời**: tạo, hết hạn, giải phóng và đối soát. Client có URI để đọc trạng thái khi không biết request tạo có thành công không. `Idempotency-Key` chỉ có hiệu lực nếu server thực sự triển khai quy tắc lưu khóa và chống trùng.

Một điểm đáng chú ý là **GET đọc reservation** lại hoàn toàn hợp lý:

~~~http
GET /v1/inventory-reservations/res_88 HTTP/1.1
~~~

Điểm phân biệt không phải từ “reservation”, mà là **method và hiệu ứng yêu cầu**: đọc trạng thái hiện có khác với việc tạo một lần giữ hàng mới.

## 10. POST cho mọi thao tác làm phức tạp retry và chống trùng

Giả sử một hệ thống có endpoint:

~~~http
POST /v1/execute HTTP/1.1
Content-Type: application/json

{"action":"getOrder","orderId":"ord_517"}
~~~

và một request khác:

~~~http
POST /v1/execute HTTP/1.1
Content-Type: application/json

{"action":"capturePayment","paymentId":"pay_93"}
~~~

Từ bên ngoài, **cả hai đều là POST**. Một proxy hoặc HTTP client tổng quát không thể dựa vào method để biết request đầu chỉ đọc còn request sau có thể trừ tiền. Nếu thiết lập “retry tất cả POST khi timeout”, request thanh toán có thể bị thực thi lặp. Nếu cấm retry mọi POST, thao tác truy vấn lại mất khả năng phục hồi thông dụng.

Với API tài nguyên, method không giải quyết toàn bộ nhưng tạo ra tín hiệu đúng:

~~~text
GET  /v1/orders/ord_517             → thao tác đọc
POST /v1/payment-captures             → tạo lệnh/đối tượng capture
GET  /v1/payment-captures/{captureId} → tra cứu kết quả
~~~

Khi thanh toán bị timeout, client vẫn cần **ID giao dịch hoặc idempotency key** để đối soát. Dùng POST ở đây là đúng, nhưng **POST không có cơ chế chống trùng tự động**.

### Kịch bản mất response sau commit

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Payment API
    participant D as Data store
    C->>G: POST /payment-captures + Idempotency-Key
    G->>P: Chuyển tiếp request
    P->>D: Ghi nhận capture cap_81
    D-->>P: Commit thành công
    Note over G: Upstream timeout
    G-->>C: 504 Gateway Timeout
    P--xG: 201 Created đến quá muộn
    C->>G: Retry cùng key, cùng payload
    G->>P: Chuyển tiếp
    P-->>G: Trả kết quả capture cap_81 đã ghi
    G-->>C: Kết quả tương ứng
~~~

`504` **không chứng minh capture chưa được thực hiện**. Vì vậy, hợp đồng cần quy định thời hạn lưu idempotency key, phạm vi duy nhất, kết quả khi cùng key/cùng payload, lỗi khi cùng key/khác payload, và cách tra cứu giao dịch. Đây là bảo đảm ở **ứng dụng**, không phải thuộc tính mặc định của HTTP POST.

## 11. Chọn method đúng hỗ trợ mã lỗi rõ ràng hơn

Một kiểu API “POST cho mọi việc” thường trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "message":"Order not found"
}
~~~

Cách này khiến client HTTP, hệ thống giám sát và cơ chế retry dễ coi request thành công dù thao tác thực tế thất bại. Nếu truy vấn đơn `ord_unknown`, hợp đồng thường rõ hơn khi dùng:

~~~http
GET /v1/orders/ord_unknown HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/order-not-found",
  "title":"Order not found",
  "status":404,
  "code":"ORDER_NOT_FOUND"
}
~~~

`application/problem+json` là một mô hình biểu diễn lỗi HTTP có cấu trúc; `code` là trường mở rộng của ứng dụng minh họa.

Các mã lỗi cần được phân biệt theo hợp đồng:

| Tình huống | Mã HTTP thường phù hợp | Lưu ý |
| --- | --- | --- |
| Phương thức không được hỗ trợ tại tài nguyên | `405 Method Not Allowed` | Phản hồi `405` **phải** có `Allow` liệt kê các method được hỗ trợ theo giao thức |
| Không có token hợp lệ | `401 Unauthorized` | Không nhầm với `403` |
| Có token nhưng không đủ quyền trên đối tượng | `403 Forbidden` hoặc `404` theo chính sách | Không để lộ dữ liệu tenant khác |
| URI tài nguyên không tồn tại | `404 Not Found` | Phân biệt với tập hợp rỗng |
| Body hoặc query sai cú pháp | `400 Bad Request` | Cung cấp lỗi có cấu trúc |
| Nội dung hợp cú pháp nhưng vi phạm quy tắc đã công bố | `422 Unprocessable Content` hoặc `400` theo quy ước | Nhất quán giữa các endpoint |
| Xung đột trạng thái khi ghi | `409 Conflict` | Ví dụ hủy đơn đã hoàn tất |
| `If-Match` không thỏa | `412 Precondition Failed` | Hỗ trợ optimistic concurrency khi áp dụng |
| Vượt giới hạn | `429 Too Many Requests` | Có thể kèm `Retry-After` |
| Hệ thống hoặc upstream tạm lỗi | `503` hoặc `502`/`504` theo nguồn lỗi | Retry an toàn, có giới hạn |

### Ví dụ `405` minh bạch

~~~http
GET /v1/orders/ord_517/cancellations HTTP/1.1
~~~

Nếu API chỉ cho phép tạo và không cho liệt kê qua URI đó, có thể trả:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: POST
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/method-not-allowed",
  "title":"Method not allowed",
  "status":405
}
~~~

Danh sách `Allow` phải phản ánh các phương thức thực sự được hỗ trợ. Nếu URI hỗ trợ GET, HEAD thường có ý nghĩa liên quan theo HTTP, nhưng chi tiết cần theo implementation và hợp đồng. Không nên gửi `405` khi thực ra path không tồn tại hoặc không được công bố theo chính sách API; xác thực, che giấu tài nguyên và việc công bố method cần nhất quán.

## 12. Không nhầm GET với HEAD, OPTIONS và các cơ chế tự động

HTTP có những phương thức thường được tạo ra bởi công cụ hoặc thành phần trung gian:

- **`HEAD`:** giống mục đích đọc của GET nhưng phản hồi không có body; hữu ích để lấy metadata.
- **`OPTIONS`:** hỏi khả năng giao tiếp với tài nguyên, cũng được browser dùng trong nhiều tình huống CORS preflight.
- **`GET`:** được hệ sinh thái xem là thao tác safe và có tính idempotent.

Nếu ứng dụng đặt thay đổi nghiệp vụ trong một GET handler, việc framework “dùng chung logic” cho HEAD hoặc cache revalidation có thể tạo ra hành vi không mong muốn nếu triển khai không cẩn thận. Thông thường **HEAD không được tạo hiệu ứng ghi mà GET không được phép tạo**. Một preflight OPTIONS của browser cũng không nên kích hoạt nghiệp vụ chỉ vì nó đến cùng path.

### Không dùng “GET để logout” như tác vụ có hiệu ứng nghiệp vụ

Một link `GET /logout` thường xuất hiện ở web app cũ. Nhưng việc kết thúc phiên có tác động đến trạng thái xác thực, và truy cập liên kết qua prefetch/link preview có thể tạo hiệu ứng bất ngờ. Trong thiết kế API, có thể mô hình hóa việc thu hồi phiên qua một thao tác không safe, ví dụ `DELETE /sessions/current` khi phù hợp contract, hoặc `POST /logout` theo thiết kế web được bảo vệ CSRF đầy đủ. Đồng thời nên đảm bảo phiên bị thu hồi theo chính sách an toàn.

## 13. Bảng sửa các mẫu API thiết kế sai thường gặp

| Thiết kế ban đầu | Lỗi chính | Thiết kế lại thường hợp lý |
| --- | --- | --- |
| `GET /deleteOrder?id=ord_517` | GET tạo hiệu ứng xóa | `DELETE /orders/ord_517` **chỉ khi nghiệp vụ cho phép xóa**; hoặc `POST /orders/ord_517/cancellations` để yêu cầu hủy |
| `GET /sendInvoice?orderId=ord_517` | GET gửi email/chứng từ | `POST /invoice-deliveries` hoặc thao tác phát hành có trạng thái |
| `GET /pay?amount=100000` | GET phát sinh thanh toán | `POST /payments` với nhận diện chống trùng và đối soát |
| `GET /users/usr_17/enable` | GET đổi quyền/trạng thái | `PATCH /users/usr_17` theo quy tắc quyền, hoặc yêu cầu kích hoạt riêng |
| `POST /getOrder` | POST dùng cho truy vấn đơn giản | `GET /orders/{orderId}` |
| `POST /listProducts` | POST dùng cho liệt kê không phức tạp | `GET /products?limit=...&cursor=...` |
| `POST /updatePreferences` | Không rõ thay thế hay sửa một phần | `PUT /users/{id}/preferences` hoặc `PATCH` theo schema |
| `POST /deleteFavorite` | Thao tác xóa không biểu đạt tài nguyên | `DELETE /favorites/{favoriteId}` nếu có ID ổn định |
| `POST /execute` + `action=createOrder` | Dispatcher che dấu tài nguyên | `POST /orders` |
| `POST /execute` + `action=searchComplex` | Có thể hợp lý nhưng thiếu hợp đồng rõ | `POST /orders/search` có schema/giới hạn, hoặc tài nguyên `search-jobs` nếu dài |

Các đường dẫn ở cột cuối là **phương án thiết kế**, không phải quy tắc áp dụng máy móc. Một API có thể có chính sách khác về hủy, xóa mềm, tác vụ bất đồng bộ, quyền và định danh tài nguyên.

### Quy tắc nhất quán khi đặt tên

Nên đặt **danh từ cho tài nguyên** và dùng method để mô tả thao tác:

~~~text
GET    /v1/orders/{orderId}
GET    /v1/orders
POST   /v1/orders
PATCH  /v1/orders/{orderId}
GET    /v1/cancellation-requests/{requestId}
POST   /v1/cancellation-requests
~~~

Dùng động từ trong URI không tự làm API sai, nhưng endpoint kiểu `GET /doSomething` có rủi ro đặc biệt nếu tác vụ không safe. Điều cần kiểm chứng là **ngữ nghĩa thực tế mà HTTP method truyền tải**.

## 14. Lựa chọn method còn liên quan đến cache và phiên bản

Một API dùng GET đúng ngữ nghĩa có thể dùng những cơ chế HTTP để tối ưu đọc:

~~~http
GET /v1/products/sku_17 HTTP/1.1
Accept: application/json
If-None-Match: "product-7"
~~~

Nếu biểu diễn chưa đổi và các điều kiện thích hợp:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-7"
Cache-Control: private, max-age=60
~~~

`304` không có body; client dùng bản biểu diễn đã lưu phù hợp. `ETag` và conditional request có thể giảm băng thông, nhưng chính sách cache phải được thiết kế theo dữ liệu và quyền truy cập. Không tùy tiện áp dụng cache chia sẻ cho thông tin đơn hàng/thanh toán theo tenant.

Dùng `POST /execute` cho thao tác đọc khiến cơ chế conditional GET thông thường khó áp dụng một cách tự nhiên. Nếu hệ thống thực sự cần tốc độ và khả năng cache cho truy vấn thường xuyên, nên đánh giá lại mô hình tài nguyên và cách truy cập.

### Phương thức và tương thích client cũ

Khi chuyển API cũ từ `POST /getOrder` sang `GET /orders/{id}`, **không được giả định client đối tác sẽ tự đổi method**. Đây là một thay đổi hợp đồng có thể phá tương thích. Cần kế hoạch:

1. Công bố endpoint mới cùng định nghĩa schema, lỗi, bảo mật và cache.
2. Đảm bảo endpoint mới trả cùng đối tượng nghiệp vụ/ID chuẩn.
3. Cho phép một giai đoạn chạy song song nếu cần và được phép.
4. Đo lượng client còn dùng endpoint cũ, thông báo deprecation và thời hạn ngừng.
5. Kiểm thử redirect/alias cẩn thận vì không phải mọi chuyển đổi từ POST sang GET đều có thể thực hiện bằng redirect tùy ý.
6. Chỉ ngừng endpoint cũ khi các hợp đồng và bên tích hợp đã có kế hoạch chuyển đổi.

Mục tiêu là cải thiện HTTP semantics **mà không tạo sự cố diện rộng cho client đang hoạt động**.

## 15. Cách đánh giá một endpoint có đang dùng đúng method hay không

Có thể dùng quy trình quyết định:

~~~mermaid
flowchart TD
    A["Một nhu cầu tích hợp"] --> B{"Client chỉ cần đọc dữ liệu<br/>và không yêu cầu tác động nghiệp vụ?"}
    B -->|"Có"| C["GET; HEAD nếu chỉ cần metadata"]
    B -->|"Không"| D{"Client muốn tạo yêu cầu/tài nguyên<br/>trong tập hợp?"}
    D -->|"Có"| E["POST lên tập hợp"]
    D -->|"Không"| F{"Client đặt/thay thế<br/>toàn bộ trạng thái tại URI biết trước?"}
    F -->|"Có"| G["PUT theo hợp đồng"]
    F -->|"Không"| H{"Client cập nhật<br/>một phần tài nguyên?"}
    H -->|"Có"| I["PATCH với patch format rõ"]
    H -->|"Không"| J{"Client yêu cầu gỡ tài nguyên?"}
    J -->|"Có"| K["DELETE nếu nghiệp vụ cho phép"]
    J -->|"Không"| L["Xem lại mô hình lệnh, tác vụ<br/>hoặc tài nguyên nghiệp vụ; có thể dùng POST"]
~~~

Đây là **quy trình gợi ý**, không phải bộ quy tắc quyết định tự động. Ví dụ server cho phép tạo tại URI do client chọn thì `PUT` có thể phù hợp; tác vụ chỉ đọc với bộ lọc rất phức tạp đôi khi vẫn dùng `POST`; hành động hủy có quy trình phê duyệt nên mô hình hóa thành tài nguyên yêu cầu thay vì xóa trực tiếp.

Trước khi công bố method, hãy trả lời lần lượt:

1. **Ý định nghiệp vụ có thay đổi dữ liệu không?** Nếu có, loại trừ GET/HEAD.
2. **Có một tài nguyên được nhận diện hay một yêu cầu có vòng đời riêng không?** Nếu có, mô hình hóa ID và URI ổn định.
3. **Nếu gửi lặp, hiệu ứng có bị nhân lên không?** Phân tích idempotency và nhu cầu idempotency key.
4. **Nếu mất response sau khi server commit thì sao?** Cần endpoint tra cứu hoặc đối soát.
5. **Cache/prefetch có thể tạo side effect không?** Endpoint đọc phải thực sự safe.
6. **Khách hàng có thể dùng thư viện HTTP chuẩn và SDK phổ biến không?** Cân nhắc khả năng tương tác qua proxy/gateway.
7. **Mã lỗi có phân biệt sai yêu cầu, thiếu quyền, xung đột và lỗi tạm thời không?**
8. **Những client cũ có bị phá hợp đồng nếu đổi method/URI không?**

## 16. Kiểm thử phương thức HTTP và chống hiệu ứng ngoài ý muốn

Một bài test chỉ xác nhận “endpoint trả `200`” là chưa đủ. Đặc biệt với thao tác ghi nhạy cảm, phải kiểm tra **trạng thái trước/sau request** và **số lần thực thi hiệu ứng nghiệp vụ**.

| Kịch bản kiểm thử | Hành động | Kỳ vọng |
| --- | --- | --- |
| GET tài nguyên nhiều lần | Gửi cùng GET 5 lần | Không tạo thay đổi nghiệp vụ do client yêu cầu |
| Prefetch/link preview | Một hệ thống thứ ba truy cập URL đọc | Không hủy, gửi email, trừ tiền hoặc tạo giao dịch |
| HEAD tài nguyên | Gửi HEAD phù hợp | Không có response body, không thay đổi nghiệp vụ |
| GET với `?delete=true` | Gọi vào endpoint đọc | Không được dùng query để kích hoạt hành động ghi |
| POST tạo mới sau timeout | Server commit rồi client mất response | Retry cùng idempotency key không tạo tài nguyên trùng theo hợp đồng |
| PUT cùng biểu diễn | Gửi cùng PUT nhiều lần | Trạng thái mục tiêu ổn định |
| PATCH dạng tăng số lượng | Gửi lặp request | Đánh giá rõ tính không idempotent và cơ chế bảo vệ |
| DELETE gửi lặp | Gửi DELETE hai lần | Không tạo tác động xóa thêm; response có thể khác |
| Unsupported method | Gửi method không hỗ trợ | `405` và `Allow` phù hợp khi tài nguyên tồn tại theo chính sách |
| Gateway retry | Cho upstream timeout ở attempt đầu | Không nhân đôi thanh toán/đơn hàng |
| Auth và tenant | Dùng token không đủ quyền | Không tác động lên tài nguyên người khác |
| Cache validation | Gửi `If-None-Match` vào GET | `304`/`200` nhất quán, không side effect |
| Browser CORS | Browser gửi OPTIONS preflight | Không kích hoạt nghiệp vụ, cấu hình CORS chính xác |

Nên triển khai kiểm thử end-to-end qua gateway/proxy thực tế, vì chỉ kiểm tra handler không phát hiện được cấu hình retry, cache hoặc request rewrite ở tầng trung gian.

### Phân biệt retry “đúng request” và retry “ý định mới”

Hai request có body giống nhau **không nhất thiết là một ý định nghiệp vụ**. Ví dụ khách thật sự muốn đặt hai đơn hàng cùng sản phẩm, chúng có thể có body giống hệt nhưng cần hai đơn. Idempotency key giúp phân biệt **retry của cùng một ý định** với **một ý định tạo mới**, nếu được cấp và quản lý đúng.

Ngược lại, cùng idempotency key nhưng body khác nên được xử lý như **lỗi không nhất quán** theo hợp đồng, không im lặng lấy dữ liệu của lần cũ hoặc tạo giao dịch khác.

## 17. Những câu hỏi tự luyện

**Tình huống A — liên kết kích hoạt hành động**

Một email thông báo có liên kết `GET /v1/orders/ord_517/approve`. Hệ thống xem trước link truy cập URL và đơn hàng được duyệt trước khi nhân viên đọc email. Sai ở đâu?

**Gợi ý:** Endpoint đã dùng GET cho hành động không safe. Hãy tách bước đọc/xem trước với request xác nhận có chủ đích bằng phương thức ghi, kiểm tra quyền, chống CSRF nếu dùng cookie và ghi nhận idempotency theo nghiệp vụ.

**Tình huống B — không phải cứ thay GET bằng POST là xong**

Hệ thống sửa endpoint xóa đơn từ `GET /deleteOrder?id=...` thành `POST /deleteOrder`. Vậy thiết kế đã hoàn hảo chưa?

**Gợi ý:** Ít nhất đã tránh một vi phạm GET safety. Nhưng còn phải làm rõ **xóa hay hủy**, trạng thái đơn nào cho phép, quyền, kết quả khi gửi lặp, URL/ID để đối soát và có nên dùng `DELETE /orders/{id}` hoặc tài nguyên yêu cầu hủy không.

**Tình huống C — POST để đọc thông tin**

Một API cho tra cứu đơn bằng `POST /execute` với `{"action":"getOrder","id":"ord_517"}`. Tác hại đáng cân nhắc là gì?

**Gợi ý:** Khó dùng conditional GET và cache tự nhiên, proxy không thể phân loại thao tác đọc dựa vào method, telemetry theo route bị gộp và chính sách retry trở nên tùy biến. Một `GET /orders/{id}` thường đơn giản hơn.

**Tình huống D — POST có nhất thiết không được retry?**

Client gửi `POST /payments`, server đã trừ tiền nhưng response bị mất. API có idempotency key ổn định, lưu kết quả cùng key và có endpoint đối soát. Có thể gửi lại không?

**Gợi ý:** Có thể retry **cùng key, cùng payload** theo quy tắc đã công bố, trong giới hạn thời gian và chính sách lỗi. POST không mặc định idempotent, nhưng API có thể thiết kế cơ chế làm retry an toàn.

**Tình huống E — DELETE idempotent nhưng lần hai trả 404**

Client xóa `/saved-searches/ss_91`, lần đầu nhận `204`, lần hai nhận `404`. Có phải server vi phạm idempotency không?

**Gợi ý:** Không nhất thiết. Tính idempotent xét hiệu ứng dự kiến trên trạng thái tài nguyên, không yêu cầu response code giống nhau.

**Tình huống F — tìm kiếm rất phức tạp**

Một client cần tìm hàng triệu giao dịch theo cây điều kiện dài hàng chục KB. GET với query dài không thực tế. Có bắt buộc ép sang GET để “đúng REST” không?

**Gợi ý:** Không. POST cho một operation tìm kiếm được định nghĩa rõ hoặc tạo tài nguyên tác vụ tìm kiếm có thể phù hợp. Hợp đồng cần nêu ngữ nghĩa chỉ đọc ở mức nghiệp vụ, giới hạn, phân trang, timeout, retry và sự đánh đổi về cache HTTP.

## 18. Checklist đánh giá API trước khi triển khai

- [ ] Không có `GET`/`HEAD` nào cố tình tạo, sửa, xóa, thanh toán, cấp quyền hoặc gửi lệnh nghiệp vụ.
- [ ] Endpoint đọc có đường dẫn/tài nguyên rõ và dùng `GET` khi phù hợp; không dồn mọi truy vấn đơn giản vào `POST /execute`.
- [ ] Phân biệt **safe** và **idempotent**; không đồng nhất “response giống nhau” với tính idempotent.
- [ ] `POST` được dùng có chủ đích cho tạo tài nguyên, tác vụ/lệnh hoặc truy vấn phức tạp khi có lý do.
- [ ] `PUT`/`PATCH`/`DELETE` được lựa chọn theo ngữ nghĩa cập nhật và vòng đời nghiệp vụ, không chỉ theo tên endpoint.
- [ ] Có phân quyền theo tài nguyên, tenant và thao tác; không dựa vào việc người gọi biết URL.
- [ ] Có chống CSRF phù hợp nếu dùng cookie cho thao tác ghi; không coi đổi method là biện pháp duy nhất.
- [ ] POST tạo dữ liệu hoặc thao tác nhạy cảm có cơ chế chống trùng/đối soát khi timeout.
- [ ] Retry ở client/gateway/mesh có giới hạn và không tự nhân đôi hiệu ứng nghiệp vụ.
- [ ] Response có status code, `Location`, ETag và schema lỗi đúng theo hành vi đã công bố.
- [ ] Method không hỗ trợ được xử lý đúng, bao gồm `405`/`Allow` khi phù hợp.
- [ ] Cache/prefetch/conditional request không kích hoạt thay đổi dữ liệu ngoài ý muốn.
- [ ] Có kế hoạch phiên bản và chuyển đổi khi sửa các endpoint method sai đã được client sử dụng.
- [ ] Đã kiểm thử lặp request, mất response sau commit, cache/proxy retry và quyền truy cập khác tenant.

## Ghi nhớ

**`GET` là lời hứa đọc an toàn, không phải một cách tiện lợi để chạy lệnh.** Một GET cố tình thay đổi nghiệp vụ có thể bị gọi bởi crawler, prefetch, cache validation, monitoring hoặc retry mà không có ý định hành động của người dùng. **`POST` cho mọi thao tác cũng làm mất thông tin ngữ nghĩa quan trọng**: client, proxy và công cụ HTTP khó biết đâu là đọc, đâu là ghi, có thể retry thế nào và cache ở đâu.

Thiết kế API tích hợp bền vững bắt đầu bằng **tài nguyên và ý định nghiệp vụ**, sau đó chọn **GET/HEAD cho đọc**, **POST cho tạo/yêu cầu xử lý khi phù hợp**, **PUT/PATCH cho cập nhật** và **DELETE cho gỡ tài nguyên được phép**. Khi bổ sung idempotency, phân quyền, mã lỗi, cache và cơ chế đối soát sau timeout, HTTP method thực sự trở thành một phần hữu ích của hợp đồng giao tiếp giữa các hệ thống.
