# POST: xử lý nội dung gửi đến theo ngữ nghĩa của tài nguyên đích

Trong HTTP, **`POST` yêu cầu tài nguyên đích xử lý nội dung được gửi kèm request theo ngữ nghĩa riêng của chính tài nguyên đó**. Đây là cách client giao dữ liệu hoặc một yêu cầu xử lý cho server: gửi biểu mẫu, đăng bình luận, tạo đơn hàng, nộp tệp, khởi tạo công việc hoặc gọi một thao tác nghiệp vụ. Server quyết định việc “xử lý” có nghĩa là gì theo hợp đồng của endpoint.

Điểm quan trọng nhất: **POST không đồng nghĩa với “tạo tài nguyên mới”**. Tạo mới chỉ là một trường hợp phổ biến. POST cũng có thể yêu cầu xử lý dữ liệu để trả kết quả, ghi thêm thông tin vào một tài nguyên hiện có hoặc khởi tạo quy trình. HTTP không tự quy định cấu trúc JSON, bảng dữ liệu, hay nghiệp vụ ở bên trong POST; những chi tiết đó thuộc hợp đồng API.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Để tích hợp client–server đúng ngữ nghĩa, ta sẽ đọc toàn bộ hành trình POST: xác định URL, method và đích request; chọn request header và body; hiểu status code và response; sau đó phân tích phiên bản giao thức, kết nối, cache, redirect, content negotiation và lỗi truyền tải.

Sau bài học, bạn có thể:

- Giải thích đúng định nghĩa POST: **tài nguyên đích xử lý nội dung request**, và phân biệt POST với GET, PUT, PATCH.
- Đọc, tạo và chẩn đoán request/response POST với JSON, biểu mẫu và multipart.
- Diễn giải `200`, `201`, `202`, `204`, `303` và các status lỗi trong ngữ cảnh xử lý dữ liệu.
- Giải thích tại sao POST **không safe, không mặc định idempotent**, và cách xử lý retry khi kết quả có thể đã được commit.
- Phân tích chính sách cache của POST, chuyển hướng sau POST, kiểm soát truy cập và những khác biệt giữa lỗi HTTP với lỗi kết nối.
- Thực hành gửi POST bằng `curl` và Java `HttpClient`.

## 1. Ngữ nghĩa POST nằm ở tài nguyên đích

Theo RFC 9110, POST yêu cầu **target resource** xử lý representation nằm trong request theo ngữ nghĩa riêng của tài nguyên đó. Trong API, URI thường trỏ đến một bộ xử lý hoặc một tập tài nguyên.

Ví dụ:

| Request | Tài nguyên đích hiểu yêu cầu ra sao? | Kết quả có thể xảy ra |
|---|---|---|
| `POST /orders` với chi tiết giỏ hàng | Bộ sưu tập đơn hàng xử lý yêu cầu đặt hàng | Tạo `/orders/123` và trả `201` |
| `POST /articles/42/comments` với nội dung bình luận | Bộ sưu tập bình luận của bài viết nhận nội dung mới | Tạo bình luận và trả `201` |
| `POST /reports/render` với tiêu chí báo cáo | Bộ xử lý báo cáo chạy logic nghiệp vụ | Trả kết quả với `200` |
| `POST /exports` với tùy chọn xuất dữ liệu | Bộ quản lý export tiếp nhận công việc | Trả `202` và URI theo dõi |
| `POST /sessions` với thông tin đăng nhập | Bộ xử lý phiên làm việc xác thực và tạo phiên | Trả token/cookie hoặc status thích hợp |
| `POST /forms/contact` với các trường biểu mẫu | Bộ xử lý biểu mẫu nhận dữ liệu, kiểm tra và thực hiện chính sách ứng dụng | Trả xác nhận hoặc redirect |

**POST đích `/orders` khác với PUT đích `/orders/123`.** Trong ví dụ tạo đơn hàng, client gửi yêu cầu đến tập đơn hàng; server chọn định danh `123`, tạo tài nguyên và có thể công bố URI mới qua `Location`. Request body chứa các thông tin phục vụ xử lý, chưa chắc là biểu diễn hoàn chỉnh của đơn hàng được tạo: trường ID, trạng thái, tổng tiền và thời gian có thể do server sinh ra.

Dữ liệu POST cũng không bắt buộc tạo ra tài nguyên tồn tại lâu dài. Ví dụ `POST /reports/render` có thể chỉ nhận tham số, tính toán kết quả và trả lại ngay mà không tạo một mục báo cáo riêng trong cơ sở dữ liệu.

### Minh họa hành trình POST tạo đơn hàng

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API /orders
    participant D as Data Store
    C->>A: POST /orders + JSON đơn hàng
    Note over A: Xác thực, kiểm tra Content-Type, validate dữ liệu
    A->>D: Tạo đơn hàng theo quy tắc nghiệp vụ
    D-->>A: ID mới: 123
    A-->>C: 201 Created + Location: /orders/123 + JSON kết quả
    C->>A: GET /orders/123
    A-->>C: 200 OK + biểu diễn hiện tại
```

Từ góc nhìn giao thức, POST mang **ý định xử lý**; yêu cầu GET sau đó mang **ý định đọc** tài nguyên đã tạo. Client không nên giả định rằng gửi JSON gì thì response phải là đúng JSON đó.

## 2. Đọc một request POST HTTP/1.1 từng trường

Ví dụ gửi đơn hàng với body JSON ASCII:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 56

{"customerId":17,"items":[{"sku":"KB-01","quantity":2}]}
```

Giả sử server tạo thành công tài nguyên mới:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json
Content-Length: 29
Cache-Control: no-store

{"id":123,"status":"PENDING"}
```

Các thành phần cần phân biệt:

1. **`POST`** là method; **`/orders`** là request target. `Host: api.example.com` hoàn thiện thông tin định tuyến HTTP/1.1.
2. **`Content-Type: application/json`** mô tả **kiểu nội dung request** mà client gửi đến server. Nếu server không hỗ trợ kiểu này, `415 Unsupported Media Type` là một kết quả phù hợp.
3. **`Accept: application/json`** mô tả **kiểu response** mà client muốn nhận. `Accept` không thay thế `Content-Type`.
4. **`Content-Length: 56`** mô tả 56 byte request body của ví dụ ASCII. Với HTTP/1.1, framing của thông điệp cần được xác định đúng bằng cơ chế của phiên bản giao thức; không thể dựa vào việc “đọc đến khi socket đóng” trong mọi request.
5. **Request body** chứa dữ liệu cần xử lý. JSON chưa tự quy định server sẽ tạo đơn hàng, tính phí hay lưu vào đâu; hành vi do hợp đồng `POST /orders` định nghĩa.
6. **`201 Created`** nghĩa là request đã dẫn đến việc tạo tài nguyên mới. **`Location: /orders/123`** xác định URI tương đối của tài nguyên chính vừa tạo.
7. **Response body** chứa kết quả xử lý, ví dụ ID và trạng thái `PENDING`. Nội dung này khác request body là bình thường.
8. **`Cache-Control: no-store`** được dùng ở ví dụ giao dịch để yêu cầu cache không lưu response theo chính sách cache HTTP.

Giá trị `Content-Length` bên trên đã được tính theo **byte** của đúng body ASCII minh họa; với ký tự Unicode tiếng Việt, số byte UTF-8 có thể lớn hơn số ký tự. Trong ứng dụng thực, HTTP client hoặc server framework nên tự thiết lập framing và `Content-Length` thay vì lập trình viên đếm thủ công.

### POST có bắt buộc phải mang body?

Không. Có thể có POST với body rỗng nếu ngữ nghĩa tài nguyên đích không cần đầu vào. Ví dụ một ứng dụng có thể định nghĩa `POST /jobs/42/retry` để yêu cầu thử lại công việc số 42 mà không cần body; bản chất vẫn là **một yêu cầu xử lý có thể thay đổi trạng thái**, không phải GET.

Tuy vậy, với endpoint yêu cầu JSON hoặc form, body rỗng có thể không hợp lệ. Server phải kiểm tra đầu vào theo hợp đồng, không dựa vào giả định rằng POST lúc nào cũng có dữ liệu.

## 3. Chọn vị trí và định dạng dữ liệu request

### 3.1. URL, path và query: xác định đích, điều kiện gọi

Ví dụ:

```http
POST /orders?notify=true HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 56

{"customerId":17,"items":[{"sku":"KB-01","quantity":2}]}
```

Path `/orders` xác định tài nguyên đích; query `notify=true` có thể là một tùy chọn xử lý nếu hợp đồng API định nghĩa như vậy. Server không tự suy ra ý nghĩa từ tên tham số. Dữ liệu nghiệp vụ phức tạp thường được gửi trong body để cấu trúc rõ ràng, nhưng việc đặt dữ liệu ở query, body hay header phải theo hợp đồng endpoint.

Không đặt password, API key, access token hoặc dữ liệu nhạy cảm vào URL nếu có thể tránh, vì URL thường bị ghi trong lịch sử trình duyệt, log, hệ thống giám sát hoặc dữ liệu chia sẻ. **Đưa dữ liệu vào POST body không tự động mã hóa hoặc bảo vệ dữ liệu**; cần HTTPS và chính sách ghi log phù hợp.

### 3.2. JSON: định dạng phổ biến của API

```http
POST /reports/render HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/pdf
Content-Length: 41

{"query":"find duplicates","dryRun":true}
```

Lưu ý: response có thể là PDF dù request là JSON. Server đọc JSON để biết **cần xử lý gì**, sau đó chọn response phù hợp với `Accept` và khả năng server. Nếu muốn JSON đầu ra, client thay bằng `Accept: application/json` khi API hỗ trợ.

**Không nhầm:** `Content-Type` trên request mô tả body gửi vào; `Content-Type` trên response mô tả body trả ra. Hai trường cùng tên nhưng nằm ở **hai chiều truyền dữ liệu khác nhau**.

### 3.3. Biểu mẫu HTML: application/x-www-form-urlencoded

Một trình duyệt có thể gửi biểu mẫu dưới dạng:

```http
POST /newsletter/subscribe HTTP/1.1
Host: example.com
Content-Type: application/x-www-form-urlencoded

email=a%40example.com&frequency=weekly
```

Body là các cặp khóa–giá trị đã mã hóa theo quy tắc form, không phải JSON. Ví dụ lược bỏ header dùng để framing HTTP/1.1 để tập trung vào định dạng biểu mẫu; hệ thống thực cần framing hợp lệ. Khi xử lý, server phải dùng bộ giải mã phù hợp với media type thay vì cố parse JSON.

HTML form thường dùng POST để gửi dữ liệu có thể dẫn tới thay đổi trạng thái, nhưng việc hỗ trợ method, kiểm tra CSRF và redirect sau submit là trách nhiệm của ứng dụng.

### 3.4. Tệp và biểu mẫu nhiều phần: multipart/form-data

Với một biểu mẫu có văn bản và tệp, client có thể gửi `multipart/form-data`. Cấu trúc nội dung minh họa:

```text
Content-Type: multipart/form-data; boundary=demo-boundary

--demo-boundary
Content-Disposition: form-data; name="title"

User guide
--demo-boundary
Content-Disposition: form-data; name="file"; filename="guide.txt"
Content-Type: text/plain

Hello from file
--demo-boundary--
```

`boundary` trong `Content-Type` phải khớp các dấu phân tách trong body. Khi upload thực, hãy để thư viện HTTP tạo boundary và header, tránh tự ghép tay (đặc biệt với dữ liệu nhị phân và tệp lớn). Server phải giới hạn kích thước, số lượng tệp, xác thực kiểu dữ liệu và tên tệp an toàn; **không tin tuyệt đối** tên hoặc `Content-Type` do client tự khai báo.

### 3.5. Content negotiation và kiểm tra nội dung

| Header/thuộc tính | Ví dụ | Vai trò |
|---|---|---|
| Request `Content-Type` | `application/json` | Client công bố kiểu body gửi lên |
| Request `Accept` | `application/json, text/plain;q=0.5` | Client ưu tiên kiểu response |
| Request `Accept-Language` | `vi, en;q=0.8` | Client muốn ngôn ngữ nào cho response |
| Request `Accept-Encoding` | `gzip, br` | Client chấp nhận kiểu mã hóa/nén response nào |
| Response `Content-Type` | `application/json` | Kiểu body mà server thực tế trả |
| Response `Content-Encoding` | `gzip` | Content coding áp dụng cho response |
| Response `Vary` | `Accept-Language` | Header nào của request ảnh hưởng đến chọn representation |

`415` liên quan đến **kiểu nội dung request** không được hỗ trợ; `406 Not Acceptable` liên quan đến **representation phản hồi** server không thể chọn theo yêu cầu negotiation. `400` thường dùng cho cú pháp/đầu vào sai ở mức request; `422 Unprocessable Content` có thể phù hợp khi kiểu dữ liệu và cú pháp hợp lệ nhưng các chỉ dẫn bên trong không thể xử lý.

## 4. POST khác gì GET, PUT và PATCH?

| Method | Ý định trong HTTP | Safe? | Idempotent theo ngữ nghĩa HTTP? | Ví dụ |
|---|---|---|---|---|
| **GET** | Lấy representation hiện tại của tài nguyên | Có | Có | `GET /orders/123` |
| **HEAD** | Lấy thông tin phản hồi tương ứng với GET nhưng không có content | Có | Có | `HEAD /reports/file.pdf` |
| **POST** | Yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa riêng | Không | **Không mặc định** | `POST /orders` |
| **PUT** | Tạo hoặc thay thế trạng thái tài nguyên đích bằng representation được gửi | Không | Có | `PUT /users/42/profile` |
| **PATCH** | Áp dụng các thay đổi một phần theo định dạng patch | Không | Không mặc định | `PATCH /users/42` |
| **DELETE** | Yêu cầu xóa liên kết tài nguyên đích với chức năng hiện tại | Không | Có | `DELETE /orders/123` |

**Safe** nghĩa là client không yêu cầu thay đổi trạng thái nghiệp vụ. POST được xếp loại **unsafe** vì server có thể thay đổi trạng thái khi xử lý. Dù một API `POST /search` chỉ tính toán dữ liệu mà không ghi cơ sở dữ liệu, method POST vẫn không được HTTP tuyên bố là safe cho mọi tài nguyên.

**Idempotent** nghĩa là thực hiện nhiều request giống nhau có tác động **được yêu cầu** lên server như một request. PUT và DELETE là idempotent theo ngữ nghĩa method; POST **không** được bảo đảm như vậy. Điều này không có nghĩa POST nào cũng tạo bản ghi trùng: ứng dụng có thể chủ động triển khai chống trùng.

Một quy tắc chọn method:

- Nếu chỉ muốn đọc tài nguyên có URI hợp lý, hãy cân nhắc GET.
- Nếu muốn yêu cầu một tập tài nguyên **tạo mục mới và server chọn URI**, POST thường phù hợp.
- Nếu muốn client chỉ định URI đích và **thay thế representation** của nó, PUT thường phù hợp.
- Nếu muốn cập nhật một phần theo quy tắc patch đã thỏa thuận, cân nhắc PATCH.
- Nếu thao tác là **xử lý lệnh, nộp dữ liệu, chạy một quy trình**, POST có thể là method phù hợp ngay cả khi không tạo resource.

Không quyết định method chỉ bằng nhãn “đọc/ghi database”. Hãy xét **ngữ nghĩa công khai của tài nguyên đích và tác động client yêu cầu**.

## 5. Status code của POST nói điều gì?

Status cho biết **kết quả xử lý yêu cầu**, không chỉ biểu thị rằng server đã nhận body.

| Status | Ý nghĩa thực tế với POST | Cách client nên hiểu |
|---|---|---|
| `200 OK` | Xử lý thành công, response có thể chứa kết quả | Đọc response body theo `Content-Type` |
| `201 Created` | Request đã tạo một hoặc nhiều tài nguyên | Kiểm tra `Location` nếu có để biết tài nguyên chính mới tạo |
| `202 Accepted` | Yêu cầu được chấp nhận nhưng **chưa hoàn thành xử lý** | Theo dõi trạng thái bằng cơ chế ứng dụng cung cấp |
| `204 No Content` | Xử lý thành công, không có response content | Không cố parse JSON từ body rỗng |
| `303 See Other` | Kết quả được tham chiếu bởi URI khác | Gửi GET tới `Location` để đọc kết quả |
| `400 Bad Request` | Request không hợp lệ hoặc sai cú pháp | Kiểm tra URL, header và body |
| `401 Unauthorized` | Cần xác thực hợp lệ | Xem `WWW-Authenticate` và cách cấp credentials |
| `403 Forbidden` | Có thể đã xác thực nhưng không được phép thực hiện | Kiểm tra phân quyền và chính sách |
| `404 Not Found` | Không tìm thấy hoặc không muốn tiết lộ tài nguyên đích | Kiểm tra URI, routing và quyền |
| `405 Method Not Allowed` | Tài nguyên đích không hỗ trợ POST | Xem header `Allow` |
| `409 Conflict` | Request xung đột với trạng thái hiện tại của tài nguyên | Xem chi tiết lỗi nghiệp vụ, làm mới dữ liệu |
| `412 Precondition Failed` | Điều kiện trong request, ví dụ `If-Match`, không đạt | Lấy lại trạng thái/validator rồi quyết định tiếp |
| `413 Content Too Large` | Nội dung request vượt giới hạn mà server cho phép | Giảm kích thước hoặc đổi quy trình upload |
| `415 Unsupported Media Type` | Kiểu body hoặc mã hóa nội dung request không được hỗ trợ | Kiểm tra `Content-Type`, `Content-Encoding` |
| `422 Unprocessable Content` | Content hợp lệ về cú pháp/kiểu nhưng không thể xử lý chỉ dẫn | Kiểm tra quy tắc nghiệp vụ, validation |
| `429 Too Many Requests` | Vượt giới hạn tần suất | Giảm nhịp gửi, xem `Retry-After` nếu có |
| `500` / `502` / `503` / `504` | Lỗi xử lý, gateway hoặc upstream | Chẩn đoán máy chủ và xác định an toàn retry trước khi gửi lại |

### 5.1. Phân biệt 200, 201, 202 và 204 bằng tình huống

**`201 Created`:** `POST /orders` đã tạo `/orders/123`. Server thường gửi `Location: /orders/123` cùng JSON đơn hàng đã tạo. Nếu kết quả chỉ là thực hiện hành động mà không tạo tài nguyên mới, không nên chọn `201` chỉ vì method là POST.

**`200 OK`:** `POST /reports/render` xử lý thông số và gửi bản báo cáo ngay trong response. Không cần có tài nguyên báo cáo mới.

**`202 Accepted`:** `POST /exports` được hệ thống nhận vào hàng đợi; tác vụ có thể hoàn thành, thất bại hoặc bị hủy sau đó. `202` **không chứng nhận xử lý đã thành công về sau**. Hợp đồng nên cho client biết cách xem trạng thái.

Ví dụ một luồng bất đồng bộ:

```http
POST /exports HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 32

{"type":"export","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /jobs/job-71
Content-Type: application/json
Content-Length: 36

{"jobId":"job-71","status":"queued"}
```

Ứng dụng có thể định nghĩa client gửi `GET /jobs/job-71` để theo dõi tiến độ. `Location` ở `202` là quy ước hữu ích trong ví dụ, không phải cam kết mọi server `202` đều cung cấp một URI theo dõi.

**`204 No Content`:** `POST /notifications/42/ack` đã ghi nhận thao tác và server không gửi thêm response body. Client phải xử lý như thành công mà không ép parse JSON.

### 5.2. Phân biệt 409 và 422

- `409 Conflict`: ví dụ một yêu cầu xác nhận chỗ ngồi xung đột vì chỗ đã được đặt, hoặc phiên bản tài nguyên hiện tại không còn tương thích với thao tác.
- `422 Unprocessable Content`: JSON đúng cấu trúc, server hiểu kiểu nội dung nhưng trường `quantity` không đáp ứng điều kiện nghiệp vụ đã định nghĩa.

Đây là hướng diễn giải hợp lý; **hợp đồng API** mới quyết định cách trả lỗi nhất quán, mã lỗi ứng dụng và trường dữ liệu nào kèm theo.

## 6. POST không mặc định idempotent: vấn đề retry và kết quả không chắc chắn

Xét quy trình thanh toán:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /payments (thanh toán 500000)
    S->>D: Ghi giao dịch thành công
    D-->>S: Commit OK
    Note over S,C: Mất kết nối trước khi response về client
    C--xS: Không nhận được response
    Note over C: Không biết giao dịch đã ghi hay chưa
```

Client **không thể kết luận “server chưa xử lý” chỉ vì timeout**. Nếu lặp lại cùng POST mà server tạo khoản thanh toán mới mỗi lần, người dùng có thể bị tính tiền hai lần. Ngay cả khi lỗi trả về là `502` hoặc `504` từ proxy, upstream cũng có thể đã xử lý rồi nhưng kết quả bị mất trên đường về.

Điểm cần nhớ:

1. **POST không idempotent theo mặc định.** Hai request giống nhau có thể tạo hai bản ghi, hai giao dịch hoặc hai email.
2. **Timeout là kết quả chưa rõ**, không có status HTTP nếu client không nhận được response hợp lệ. Nó không chứng minh server rollback.
3. **Gửi lại chỉ khi có chiến lược an toàn:** hợp đồng cho phép, đã có khóa chống trùng, hoặc client có thể tra cứu trạng thái operation.
4. **Retry có giới hạn:** dùng backoff, giới hạn số lần thử, theo dõi deadline và tôn trọng `Retry-After` ở các status phù hợp.

### 6.1. Idempotency key ở tầng ứng dụng

Nhiều API thanh toán, đặt hàng và tạo tác vụ hỗ trợ khóa duy nhất cho **cùng một ý định nghiệp vụ**. Ví dụ một lần xác nhận đơn hàng có khóa:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-8c76f5
Content-Length: 56

{"customerId":17,"items":[{"sku":"KB-01","quantity":2}]}
```

Ý tưởng xử lý phía server:

```text
Nhận POST + idempotency key + danh tính người gọi
  ├─ Chưa từng thấy key trong phạm vi quy định:
  │    ghi nhận key, xử lý đúng một lần,
  │    lưu trạng thái/kết quả theo giao dịch an toàn
  ├─ Đã thấy key với cùng yêu cầu:
  │    trả trạng thái/kết quả đã ghi nhận theo hợp đồng
  └─ Đã thấy key nhưng nội dung khác:
       từ chối để tránh vô tình gộp hai yêu cầu khác nhau
```

**`Idempotency-Key` không tự biến POST thành idempotent theo chuẩn ngữ nghĩa method.** Khả năng hỗ trợ, phạm vi khóa, thời gian giữ khóa, trường hợp khóa bị trùng, cách xử lý request đang chạy và phương thức trả lại kết quả đều phải được API quy định. Header này không thay thế xác thực, quyền truy cập hay giao dịch nhất quán trong cơ sở dữ liệu.

Với request tạo giao dịch quan trọng, client nên giữ nguyên key khi retry **cùng thao tác**, không tạo key mới cho mỗi lần retry. Server phải ràng buộc khóa với caller/tenant và nội dung liên quan, đồng thời xử lý cạnh tranh (hai request đến cùng lúc) một cách an toàn. Tránh hứa hẹn “exactly once” chỉ dựa vào một header nếu toàn bộ quy trình downstream chưa bảo đảm được.

### 6.2. Khi nào nên đọc trạng thái trước khi retry?

Nếu server trả `202` và operation ID, client có thể theo dõi bằng GET. Nếu timeout sau khi POST tạo đơn hàng, có thể dùng transaction ID từ phía client hoặc idempotency key để truy vấn kết quả khi API hỗ trợ. Với các thao tác không có cơ chế chống trùng, ưu tiên đối soát trạng thái nghiệp vụ thay vì tự động gửi lại.

## 7. Redirect sau POST: 303, 307, 308 và chuỗi request thực tế

Redirect làm phát sinh **một request mới tới URI trong `Location`**. Với POST, phải quan sát cả method của request tiếp theo.

### POST/Redirect/GET với 303 See Other

Mẫu phổ biến khi gửi biểu mẫu HTML:

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: POST /checkout (dữ liệu đơn hàng)
    S-->>B: 303 See Other + Location: /orders/123
    B->>S: GET /orders/123
    S-->>B: 200 OK + trang xác nhận
```

`303 See Other` cho phép client chuyển sang **GET** tới URI được chỉ ra để đọc kết quả. Đây là mẫu **POST/Redirect/GET (PRG)**, giúp thao tác refresh trang xác nhận không đơn giản là phát lại POST trước đó. PRG cải thiện trải nghiệm trình duyệt nhưng **không tự giải quyết mọi lỗi gửi trùng**: client vẫn cần kiểm soát double submit và idempotency nếu nghiệp vụ yêu cầu.

### 307/308 giữ nguyên method và nội dung

`307 Temporary Redirect` và `308 Permanent Redirect` yêu cầu client giữ nguyên method khi chuyển hướng; với POST, request tiếp theo vẫn là POST, thường cần gửi lại body đến URI đích. Điều này có hệ quả khi body là stream lớn hoặc không thể phát lại, và có rủi ro nếu redirect sang domain không đáng tin cậy.

Với `301`/`302`, lịch sử tương thích cho phép một số client đổi POST thành GET. **Không phụ thuộc vào hành vi ngầm này** trong hợp đồng API; nếu muốn chuyển sang GET để đọc kết quả, dùng `303`; nếu muốn giữ nguyên POST, dùng `307` hoặc `308`.

Khi debug, cần kiểm tra:

- Request đầu có status gì, `Location` là gì và redirect có bị lặp hay không?
- Client có tự follow redirect, thay đổi method hoặc gửi lại body không?
- Đích mới có khác origin và có làm lộ `Authorization`, cookie hoặc dữ liệu riêng tư không?
- POST ban đầu đã tạo tác dụng phụ trước khi redirect chưa?

## 8. POST và caching: có thể cache nhưng bị giới hạn

POST **không tự động được cache như GET**, song HTTP cho phép cache response POST trong trường hợp nhất định.

Theo RFC 9110, response POST có thể được cache khi:

1. Có **thông tin freshness rõ ràng** theo quy tắc HTTP caching, ví dụ `Cache-Control: max-age=60`.
2. Có `Content-Location` bằng **URI đích POST**.
3. Các điều kiện cache khác về status, chính sách, xác thực và các header liên quan đều đáp ứng.

Response POST được lưu theo cơ chế này **có thể phục vụ một GET hoặc HEAD sau đó tới cùng URI**, chứ không mặc nhiên được dùng làm kết quả cho một POST mới. Trong thực tế, hỗ trợ cache POST của trình duyệt, CDN và proxy không phổ biến; **không thiết kế ứng dụng dựa trên giả định mọi cache đều hỗ trợ**.

Ví dụ minh họa tài nguyên có hành vi xử lý POST rồi công bố representation tại chính URI:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Content-Location: /reports/summary

{"status":"ready","version":4}
```

Nếu request POST ban đầu có target `/reports/summary`, response có thể thỏa điều kiện POST caching về freshness và `Content-Location`. Tuy nhiên tính phù hợp còn phụ thuộc hợp đồng GET tại URI đó và những điều kiện cache khác. Không áp dụng máy móc ví dụ này cho dữ liệu phụ thuộc request body hoặc dữ liệu riêng của từng người dùng.

**Dữ liệu giao dịch hoặc nhạy cảm** thường cần cân nhắc `Cache-Control: no-store` hoặc chính sách cache riêng thích hợp. `no-cache` không có nghĩa cấm lưu: nó yêu cầu xác thực trước khi tái sử dụng. `private` ngăn shared cache lưu response; `Vary` giúp phân biệt representation theo request header, nhưng không thay thế phân quyền hay khóa cache chính xác.

Một mã `201 Created` và `Location: /orders/123` **không tự làm response POST cacheable**. `Location` xác định tài nguyên mới, còn `Content-Location` liên quan đến representation của response; chúng không phải một trường và không thay thế nhau.

## 9. Truyền request body qua HTTP/1.1, HTTP/2, HTTP/3

**Ngữ nghĩa POST không thay đổi theo phiên bản HTTP.** Khác biệt nằm ở cách thông điệp được biểu diễn và truyền trên mạng.

| Phiên bản | Cách mang method/headers/body | Lưu ý tích hợp |
|---|---|---|
| HTTP/1.1 | Request line dạng văn bản, headers và body; framing qua `Content-Length` hoặc `Transfer-Encoding: chunked` theo trường hợp | Không tự suy ranh giới body theo một lần đọc socket |
| HTTP/2 | Pseudo-header như `:method = POST` và các frame, stream trên kết nối TCP | Nhiều request/response có thể cùng dùng một kết nối |
| HTTP/3 | Cùng ý nghĩa HTTP, stream/frame qua QUIC | Chi tiết vận chuyển khác TCP nhưng method/status/header vẫn mang ngữ nghĩa HTTP |

Ví dụ pseudo-header của một POST trong HTTP/2/HTTP/3:

```text
:method = POST
:scheme = https
:authority = api.example.com
:path = /orders
content-type = application/json
```

Body có thể được truyền thành nhiều frame hoặc nhiều đợt. Một lần đọc dữ liệu từ mạng **không đồng nghĩa nhận được một JSON hoàn chỉnh**. HTTP library/framework cần xử lý framing, giải mã và giới hạn body trước khi chuyển nó cho tầng ứng dụng.

Với HTTP/1.1, ví dụ `Content-Length: 56` là độ dài body theo octet. Khi gửi JSON chứa Unicode, việc tính sai số byte dẫn tới request bị cắt hoặc thành phần kế tiếp bị diễn giải sai. Không tự tạo cùng lúc các thông tin framing mâu thuẫn; nên dùng client chuẩn để sinh request hợp lệ.

Khi gửi tệp lớn, chọn cơ chế upload và streaming mà server hỗ trợ; cân nhắc giới hạn size, timeout và tài nguyên bộ nhớ. `Content-Encoding` cho request cũng có thể được dùng nếu ứng dụng hỗ trợ, nhưng không nhầm nó với `Content-Type`.

## 10. Bảo mật và quyền truy cập của POST

POST thường xử lý thao tác có tác dụng phụ nên cần kiểm soát đầu vào và quyền. Những vấn đề chính:

1. **HTTPS:** mã hóa trao đổi trên đường truyền. POST body không tự được mã hóa chỉ nhờ sử dụng POST; dữ liệu có thể lộ nếu gửi qua HTTP thuần hoặc bị ghi log không an toàn.
2. **Authentication và authorization:** server kiểm tra người gọi có quyền thực hiện thao tác với resource đích hay không. Biết URL hoặc gửi POST thành công về mặt giao thức không có nghĩa có quyền nghiệp vụ.
3. **Validation và giới hạn:** kiểm tra schema, kiểu dữ liệu, độ dài, số lượng phần tử, kích thước tệp, giá trị trường và các ràng buộc nghiệp vụ trước khi commit.
4. **CSRF:** ứng dụng sử dụng cookie tự động gửi trong trình duyệt cần chống giả mạo yêu cầu giữa các site, ví dụ token CSRF, kiểm tra origin và chính sách cookie phù hợp. POST không tự chống CSRF.
5. **CORS:** quyết định JavaScript ở origin khác có được gửi/đọc request-response theo cơ chế trình duyệt hay không. CORS **không thay thế** xác thực và chống CSRF. POST với `Content-Type: application/json` tới origin khác thường dẫn tới preflight theo quy tắc Fetch.
6. **Chống gửi trùng và cạnh tranh:** dùng idempotency key, unique constraint, trạng thái giao dịch và transaction khi phù hợp.
7. **Quan sát và log:** ghi request ID, trạng thái, thời gian xử lý và các trường cần thiết để chẩn đoán, nhưng tránh log password, token, số thẻ hoặc toàn bộ body nhạy cảm.

Với endpoint xử lý upload, kiểm tra nội dung tệp và giới hạn tài nguyên là bắt buộc theo yêu cầu sản phẩm. Server không nên tin mỗi tên tệp hay MIME type do client cung cấp.

## 11. Thực hành gửi POST bằng curl

Các URI thuộc `example.com`/`api.example.com` chỉ minh họa cú pháp; không khẳng định những endpoint này đang hoạt động.

### POST JSON và xem đầy đủ response

```bash
curl -i 'https://api.example.com/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-raw '{"customerId":17,"items":[{"sku":"KB-01","quantity":2}]}'
```

Với cURL, `--data-raw` khiến request dùng POST theo mặc định. `-i` hiển thị response header cùng body. `Content-Type` cần khai báo JSON vì nội dung gửi là JSON; không nên hiểu rằng cURL sẽ tự suy ra đúng kiểu media chỉ từ một chuỗi bắt đầu bằng `{`.

### POST biểu mẫu và upload tệp

```bash
# Biểu mẫu x-www-form-urlencoded
curl -i 'https://example.com/newsletter/subscribe' \
  --data-urlencode 'email=a@example.com' \
  --data-urlencode 'frequency=weekly'

# Tải tệp từ máy client, cURL tự tạo multipart boundary
curl -i 'https://api.example.com/uploads' \
  -F 'title=User guide' \
  -F 'file=@guide.txt;type=text/plain'
```

`--data-urlencode` thích hợp để mã hóa giá trị form; `-F` tạo multipart form data và cần tệp có thật ở máy chạy lệnh. Nếu endpoint cần bearer token, thêm header xác thực theo hướng dẫn dịch vụ, nhưng không dán token thật vào tài liệu hoặc command history dùng chung.

### Quan sát redirect và lỗi truyền tải

```bash
# Hiển thị chi tiết trao đổi, không tự theo redirect
curl -v -i --max-time 10 'https://api.example.com/orders' \
  -H 'Content-Type: application/json' \
  --data-raw '{"customerId":17,"items":[{"sku":"KB-01","quantity":2}]}'

# Theo redirect có thể phát sinh một request mới.
# Chỉ dùng khi đã xác định chính sách redirect phù hợp:
curl -v -L --max-redirs 5 'https://example.com/checkout' \
  --data-urlencode 'product=KB-01'
```

Khi dùng `-L`, kiểm tra từng status và method của các lượt redirect. **Không tự động retry POST** chỉ vì thấy timeout hoặc `5xx` nếu API không có chiến lược chống trùng. Trong PowerShell 5.1, gọi `curl.exe` để dùng cURL thật thay vì alias `curl`; cú pháp nối dòng cũng phụ thuộc shell, có thể viết lệnh trên một dòng.

## 12. POST bằng Java HttpClient (Java 11+)

Ví dụ minh họa cách gửi JSON và phân biệt một số status thường gặp:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PostExample {
    public static void main(String[] args) throws Exception {
        String json = "{\"customerId\":17,\"items\":[{\"sku\":\"KB-01\",\"quantity\":2}]}";

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/orders"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        int status = response.statusCode();
        System.out.println("HTTP status: " + status);

        if (status == 201) {
            System.out.println("Tài nguyên mới: " +
                    response.headers().firstValue("Location").orElse("(unknown)"));
            System.out.println("Kết quả: " + response.body());
        } else if (status == 202) {
            System.out.println("Đã tiếp nhận để xử lý: " + response.body());
        } else if (status == 200) {
            System.out.println("Kết quả xử lý: " + response.body());
        } else if (status == 204) {
            System.out.println("Thành công, không có response body.");
        } else {
            System.out.println("Yêu cầu chưa thành công như mong đợi: " +
                    response.body());
        }
    }
}
```

Giải thích:

- `POST(BodyPublishers.ofString(...))` đặt method POST và tạo request body UTF-8; `HttpClient` chịu trách nhiệm gửi dữ liệu theo giao thức phù hợp.
- `Content-Type` mô tả body gửi lên; `Accept` yêu cầu response JSON.
- `Redirect.NEVER` cho phép quan sát `303`/`307` cùng `Location` trước khi quyết định có tiếp tục request hay không.
- `statusCode()` là status HTTP khi đã nhận response; `headers()` cho metadata và `body()` cho nội dung response nếu có.
- Ứng dụng thực cần kiểm tra `Content-Type`, parse JSON với thư viện an toàn và xử lý validation/error schema theo hợp đồng API.

**Lưu ý về lỗi:** `send(...)` có thể ném `IOException` do timeout, DNS, kết nối hoặc TLS; `InterruptedException` khi luồng bị ngắt. Khi chưa nhận được HTTP response, chương trình không có `statusCode()` hợp lệ để đọc. Với POST có tác dụng phụ, không retry tự động chỉ từ ngoại lệ: phải xét khả năng server đã commit và cơ chế idempotency của dịch vụ.

Đoạn code minh họa cố ý không thêm một idempotency key bất kỳ; chỉ thêm khi server có hợp đồng hỗ trợ và client quản lý khóa ổn định cho từng thao tác nghiệp vụ.

## 13. Chẩn đoán POST trong một hệ thống thực

Khi một request POST thất bại, trả kết quả không mong muốn hoặc có dấu hiệu tạo dữ liệu trùng, kiểm tra có thứ tự:

1. **URL và method:** client đang gửi `POST` đến đúng resource target chưa? Có bị proxy hoặc redirect đổi method không? Path/query có đúng với hợp đồng không?
2. **Framing và transport:** DNS, TCP/QUIC, TLS có hoạt động không? Request body có được gửi trọn vẹn, thời hạn request có bị vượt, client đã thực sự nhận HTTP response chưa?
3. **Request headers:** `Content-Type` có đúng kiểu body gửi lên không? `Accept` có phù hợp với response mong muốn? Header xác thực có hợp lệ không?
4. **Body và validation:** JSON có parse được không, tên trường và kiểu dữ liệu có đúng không, tệp upload có vượt giới hạn không? `400`, `413`, `415`, `422` gợi ý những hướng kiểm tra khác nhau.
5. **Status và response:** `201` có `Location` mới không? `202` có URI/trạng thái để theo dõi không? `204` vốn không có body. Nếu `3xx`, xem toàn bộ chuỗi redirect.
6. **Tác động nghiệp vụ:** giao dịch có đã được ghi hay chưa, có trùng không, có lỗi cạnh tranh hoặc conflict không? Đừng đánh đồng “client timeout” với “server chưa xử lý”.
7. **Retry và cache:** yêu cầu có idempotency key theo hợp đồng không, có thể đối soát kết quả không? `429`/`503` có `Retry-After` không? Cache/proxy có làm sai ngữ nghĩa endpoint không?
8. **Bảo mật và quyền:** `401` khác `403`, CORS khác xác thực, CSRF khác content negotiation. Kiểm tra log có request ID mà không lộ dữ liệu nhạy cảm.

Một số sai lầm phổ biến:

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Gửi lại POST sau timeout tạo hai đơn hàng | POST có tác dụng phụ, retry không kiểm soát | Dùng khóa chống trùng hoặc đối soát trạng thái |
| `415 Unsupported Media Type` | Body JSON nhưng header nói form hoặc thiếu khai báo bắt buộc | Gửi `Content-Type` đúng và chọn parser tương ứng |
| `422 Unprocessable Content` | Cú pháp đúng, dữ liệu vi phạm quy tắc nghiệp vụ | Trả mã lỗi trường rõ ràng, sửa nội dung request |
| `201` nhưng client không biết URI tài nguyên mới | Không đọc `Location` hoặc server chưa công bố nhất quán | Thống nhất hợp đồng response và địa chỉ tra cứu |
| `202` nhưng client cho rằng tác vụ đã xong | Nhầm “accepted” với “completed” | Theo dõi job/trạng thái kết thúc |
| `204` nhưng parser JSON ném lỗi | Client cố parse body rỗng | Dừng parse khi `204` |
| Browser refresh làm gửi lại form | Không có PRG hoặc chống gửi trùng | `303` tới trang GET kết quả và áp dụng idempotency khi cần |
| `307` dẫn POST sang domain lạ | Redirect giữ method/body, client tự follow | Kiểm tra redirect và giới hạn host, credentials |
| Không có status, chỉ timeout | Lỗi ở tầng kết nối hoặc response chưa về | Chẩn đoán mạng và đối soát nghiệp vụ trước khi retry |
| Chỉ đổi GET thành POST để “bảo mật” dữ liệu | Nhầm method với mã hóa/quyền truy cập | Dùng HTTPS, xác thực, phân quyền và kiểm soát log |

### Tình huống: “Server báo 500 nhưng đơn đã tạo”

Giả sử server commit đơn hàng thành công, nhưng khi tạo response JSON thì gặp lỗi và trả `500`. Client không nên mặc định gửi lại POST với key mới. Phải kiểm tra có đơn hàng đã tạo chưa bằng transaction ID, idempotency key hoặc cơ chế đối soát do API cung cấp. Nếu server thực hiện commit và response không như ý, đó là vấn đề nhất quán cần được giải quyết ở thiết kế giao dịch và xử lý lỗi.

### Tình huống: “POST thành công nhưng trình duyệt báo lỗi CORS”

Browser có thể ngăn JavaScript đọc response vì header CORS không cho phép origin. Điều đó **không chứng minh server chưa xử lý POST**. Khi thử lại, trước tiên kiểm tra server log, trạng thái nghiệp vụ và idempotency; sau đó sửa cấu hình CORS đúng cách.

## 14. Tình huống tự kiểm tra

**Câu 1.** Endpoint `POST /reports/render` nhận JSON tiêu chí và trả PDF ngay, không lưu báo cáo. Có sai ngữ nghĩa POST vì không tạo resource mới không?

*Đáp án:* Không. POST yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa riêng; tạo resource mới chỉ là một trường hợp. Response `200` với PDF có thể phù hợp nếu hợp đồng định nghĩa như vậy.

**Câu 2.** Client gửi `POST /orders`, thấy `201 Created` và `Location: /orders/123`. Response body có bắt buộc trùng request body không?

*Đáp án:* Không. Request mô tả dữ liệu được gửi để xử lý; response có thể chứa ID mới và trạng thái do server sinh ra. `Location` xác định URI tài nguyên chính được tạo.

**Câu 3.** Một POST trả `202 Accepted`. Client có thể thông báo “export hoàn thành” ngay không?

*Đáp án:* Không. `202` nghĩa là yêu cầu đã được tiếp nhận để xử lý, nhưng chưa hoàn tất. Client cần theo dõi kết quả theo hợp đồng API.

**Câu 4.** Client thanh toán bằng POST bị timeout. Có thể kết luận giao dịch chưa được xử lý và gửi lại bằng một key mới không?

*Đáp án:* Không. Server có thể đã commit và response bị mất. Cần tra cứu kết quả, dùng idempotency key đúng quy ước hoặc nhờ API cung cấp cơ chế đối soát.

**Câu 5.** Cần gửi JSON đến `POST /orders` và muốn nhận JSON. Hai header `Content-Type` và `Accept` nên mang vai trò gì?

*Đáp án:* `Content-Type: application/json` mô tả JSON gửi lên; `Accept: application/json` cho biết client muốn JSON trả về. Chúng phục vụ hai hướng khác nhau của request-response.

**Câu 6.** Sau POST, server trả `303 See Other` với `Location: /orders/123`. Trình duyệt nên làm gì để đọc trang xác nhận?

*Đáp án:* Gửi GET đến `/orders/123` theo redirect. Đây là mẫu POST/Redirect/GET, giúp trang xác nhận có thể refresh như một GET.

**Câu 7.** Có thể kỳ vọng một CDN luôn cache POST chỉ vì response trả `200 OK` không?

*Đáp án:* Không. Caching POST có điều kiện chặt chẽ như thông tin freshness rõ ràng và `Content-Location` khớp URI đích theo RFC 9110, cộng các điều kiện cache khác; thực tế nhiều cache không hỗ trợ rộng rãi.

**Câu 8.** Một endpoint GET bị đổi thành POST nhưng không có HTTPS hoặc authentication. Có thể coi dữ liệu đã được bảo vệ tốt hơn chưa?

*Đáp án:* Không. POST không tự mã hóa body, không thay thế quyền truy cập, và body vẫn có thể bị ghi log. Phải có HTTPS, xác thực, phân quyền và chính sách bảo vệ dữ liệu phù hợp.

## 15. Ghi nhớ để áp dụng

**POST = đề nghị tài nguyên đích xử lý nội dung request theo ngữ nghĩa của tài nguyên đó.** Kết quả có thể là tài nguyên mới (`201`), một phép xử lý hoàn thành (`200`/`204`), một công việc được nhận để xử lý sau (`202`), hoặc redirect để client đọc kết quả (`303`). Việc server tạo gì, kiểm tra gì và trả loại nội dung nào đều cần một hợp đồng API rõ ràng.

Hãy đọc **toàn bộ** request-response: URL + method xác định tác vụ; request `Content-Type` và body mô tả dữ liệu gửi đến; `Accept` liên quan đến response mong muốn; status và response header/body giải thích kết quả. Với POST có tác dụng phụ, luôn tính đến timeout, retry, idempotency, quyền truy cập, cache và redirect. Đây là điểm cốt lõi giúp giao tiếp client–server đúng ngữ nghĩa và tránh thao tác nghiệp vụ bị thực hiện nhiều lần ngoài ý muốn.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, mục 9.3.3 POST](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3): ngữ nghĩa của POST, kết quả và caching.
- [RFC 9110 — mục 9.2 Safe và Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2): phân biệt thuộc tính method.
- [RFC 9110 — mục 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): cách diễn giải mã trạng thái và redirect.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): tính mới, xác thực và chính sách cache.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): cách truyền cùng ngữ nghĩa HTTP qua các phiên bản giao thức.
