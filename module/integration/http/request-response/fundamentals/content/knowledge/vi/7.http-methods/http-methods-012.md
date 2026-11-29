# Phân biệt ngữ nghĩa chuẩn của phương thức với cách ứng dụng triển khai

**Phương thức HTTP (HTTP method) truyền đạt ý định của client theo ngữ nghĩa giao thức, còn ứng dụng quyết định cách thực hiện ý định đó đối với tài nguyên và nghiệp vụ của mình.** Hai tầng này liên quan chặt chẽ nhưng không đồng nhất. Ví dụ, `DELETE /documents/guide` yêu cầu loại bỏ liên hệ của URI với chức năng hiện tại; server có thể xóa bản ghi, đánh dấu soft delete, lưu tombstone hoặc chuyển tác vụ vào hàng đợi. Ngược lại, nếu ứng dụng cho phép `GET /orders/42/cancel` thực sự hủy đơn, nó đang đặt một hành động ghi phía sau phương thức được chuẩn định nghĩa là **safe**, chứ không “định nghĩa lại GET” theo cách tương thích với HTTP.

Trong REST API, một lỗi tư duy phổ biến là dịch method thành tên thao tác database: GET = SELECT, POST = INSERT, PUT = UPDATE, PATCH = UPDATE một số cột, DELETE = SQL DELETE. Bản đồ này có thể giúp hình dung ban đầu nhưng **không phải định nghĩa của HTTP**. Một POST có thể tạo tài nguyên, gửi dữ liệu đến một quy trình xử lý, thực hiện một phép tính hoặc nộp một lệnh nghiệp vụ. Một PUT có thể **tạo mới tại URI đích** hoặc thay thế trạng thái hiện tại. Một DELETE không cam kết xóa vật lý dữ liệu. Và status code, header cùng request target phải được đọc song song với method để hiểu chuyện gì đã xảy ra.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo mục tiêu module, ta sẽ lần theo hành trình request-response qua URL, method, status code, request/response headers, body, HTTP/1.1–HTTP/3 và kết nối; đồng thời phân tích cache, redirect, content negotiation và lỗi truyền tải. Mục tiêu không phải thuộc lòng tên method, mà là **đánh giá được một triển khai API có tôn trọng hợp đồng của HTTP hay chỉ tình cờ chạy được trong một framework**.

Sau bài học, bạn có thể:

- Phân biệt **ngữ nghĩa chuẩn**, **quyền lựa chọn triển khai của origin server**, **hợp đồng API cụ thể** và **hành vi sai lệch**.
- Giải thích từng phương thức phổ biến mà không đồng nhất nó với CRUD hoặc câu lệnh database.
- Đọc **method + URI + headers + body + status** như một hợp đồng hoàn chỉnh, không suy nghĩa từ path hoặc JSON body đơn lẻ.
- Nhận diện lỗi như **GET có tác dụng ghi**, **PUT dùng để cộng dồn**, **PATCH bỏ qua atomicity**, **DELETE giả định cascade**, hay **OPTIONS bị nhầm với xác thực CORS**.
- Phân tích safe, idempotent, cacheable, preconditions, redirect và retry dựa trên chuẩn, đồng thời biết phần nào cần tài liệu nghiệp vụ.
- Viết và kiểm tra client/server Java, sử dụng cURL để quan sát giao thức trên đường truyền.

## 1. Bốn lớp ý nghĩa cần tách khi đọc một API

Khi gọi `PUT /profiles/u42`, có ít nhất bốn lớp cần phân biệt:

| Lớp | Câu hỏi | Ai quy định? | Ví dụ |
|---|---|---|---|
| **HTTP semantics** | Method này yêu cầu loại tác động gì lên tài nguyên đích? | RFC HTTP và extension tiêu chuẩn | PUT tạo/thay thế trạng thái tại URI đích |
| **Resource semantics** | URI `/profiles/u42` đại diện cho tài nguyên gì? | Origin server và tài liệu API | Hồ sơ người dùng `u42` |
| **Application contract** | Body, validation, permission, lỗi và tác dụng phụ cụ thể ra sao? | Thiết kế API/nghiệp vụ | Yêu cầu `displayName`, không cho sửa `role` |
| **Implementation** | Server thực hiện bằng DB, transaction, queue, cache hay service nào? | Đội phát triển, hạ tầng | SQL UPDATE, outbox event, Redis invalidation |

**Chuẩn HTTP không bắt buộc server dùng Spring, JAX-RS, SQL hay một cơ sở dữ liệu cụ thể.** Ngược lại, việc một framework có annotation `@GetMapping` hoặc `@PostMapping` không cho phép ứng dụng thay đổi những kỳ vọng giao thức mà client, proxy, cache, browser và crawler dựa vào.

### Ví dụ: cùng một DELETE, nhiều cách lưu trữ

```http
DELETE /documents/guide HTTP/1.1
Host: api.example.com
If-Match: "doc-v7"

```

Đây có thể là những cách triển khai nội bộ phù hợp, nếu hợp đồng tài nguyên cho phép:

```text
Cách A: DELETE bản ghi trong database và trả 204.
Cách B: UPDATE documents SET deleted_at = ... rồi trả 204.
Cách C: Gỡ mapping URI, giữ file ở kho lưu trữ, trả 204.
Cách D: Nhận yêu cầu xóa vào queue, trả 202 và job URI.
Cách E: Từ chối xóa do có phụ thuộc nghiệp vụ, trả 409.
```

Các cách này khác cơ chế và có thể khác kết quả, nhưng không có cách nào được suy trực tiếp từ từ khóa DELETE. **Ứng dụng có trách nhiệm công bố và thực thi hệ quả cụ thể**: người dùng còn xem được qua URI khác không, dữ liệu được giữ bao lâu, có khôi phục được không, có xóa liên đới không.

### Ví dụ ngược: code chạy được chưa chắc đúng method

Một controller có thể viết:

```java
// Phản ví dụ: request đọc lại làm thay đổi đơn hàng.
@GetMapping("/orders/{id}/cancel")
public String cancel(@PathVariable String id) {
    orderService.cancel(id);
    return "cancelled";
}
```

Framework vẫn có thể chạy handler này và trả `200 OK`. Nhưng **client gửi GET được chuẩn định nghĩa là yêu cầu đọc (safe)**. Cách triển khai đã đặt thao tác ghi sau GET, khiến link preview, crawler hoặc browser prefetch có thể vô tình hủy đơn. **Khả năng chạy được không đồng nghĩa tuân thủ HTTP semantics.**

## 2. HTTP chuẩn hóa điều gì — và không chuẩn hóa điều gì?

HTTP Semantics (RFC 9110) xác định các phương thức chuẩn như **GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS và TRACE**, các thuộc tính safe/idempotent, quy tắc status/header, request target và những hệ quả giao thức cần được client/server tôn trọng. **PATCH** được định nghĩa trong RFC 5789, với ngữ nghĩa áp dụng patch document và yêu cầu atomicity.

Ngược lại, chuẩn không quy định:

- URI nào trong một ứng dụng là `/orders`, `/customers` hay `/approve`.
- Quy tắc nghiệp vụ đặt hàng, hủy vé, xóa tài khoản, tính thuế hoặc quản lý kho.
- Client có quyền sửa những field nào và validation chính xác cho từng resource.
- Mọi POST phải tạo một row, mọi PUT phải sửa một row, mọi DELETE phải xóa vật lý.
- Cấu trúc JSON response lỗi chung cho tất cả API; application/problem+json là một định dạng có chuẩn riêng nhưng việc lựa chọn dùng hay không tùy hợp đồng.
- Cơ sở dữ liệu, message broker, kiểu transaction hoặc cơ chế quản lý phiên bản nội bộ.
- Mọi response `200` có body JSON hoặc mỗi `201` đều có cùng cấu trúc.

Nói cách khác, **HTTP chuẩn hóa ý định giao tiếp và một số ràng buộc trên đường truyền**, chứ không thay thế tài liệu hợp đồng nghiệp vụ.

### 2.1. Tên method là token giao thức, không phải tên hàm Java

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"customerId":"u42","sku":"KB-01"}
```

Tại đây:

- `POST` là method ở HTTP request line.
- `/orders` là request target, do origin server định nghĩa.
- `Content-Type` mô tả kiểu request content.
- JSON body là dữ liệu mà tài nguyên đích được yêu cầu xử lý.

Không có quy tắc RFC nào bảo đảm đoạn code phía server phải gọi `orderRepository.save(...)`; ứng dụng có thể kiểm tra điều kiện, đưa vào queue, từ chối với `409` hoặc thực hiện quy trình khác.

### 2.2. Tên đường dẫn không thay đổi method semantics

```text
GET /orders/42?operation=cancel
POST /orders/42/cancellations
DELETE /orders/42
PATCH /orders/42
```

Dù cả bốn URI có thể gắn với “đơn hàng 42”, chúng **không có cùng ý nghĩa**. `GET ...operation=cancel` nếu thực hiện hủy là sai ngữ nghĩa safe; `POST .../cancellations` có thể biểu đạt nộp một yêu cầu hủy; `PATCH ...` có thể biểu đạt chuyển trạng thái theo patch document; `DELETE /orders/42` yêu cầu gỡ quan hệ của resource đích với chức năng hiện tại, không mặc định đồng nghĩa hủy đơn.

Ngược lại, **path có chứa động từ chưa đủ chứng minh vi phạm**: `GET /documentation/how-to-delete` chỉ đọc tài liệu hướng dẫn xóa là hoàn toàn có thể safe. Tiêu chí phải là **tác động được yêu cầu và thực thi**, không phải tên path.

## 3. Bảng phân biệt ngữ nghĩa chuẩn và cách ứng dụng thường triển khai

| Method | Ngữ nghĩa chuẩn | Triển khai hợp lệ có thể khác nhau | Cách hiểu/triển khai dễ sai |
|---|---|---|---|
| **GET** | Lấy representation của resource | Đọc DB, tổng hợp dữ liệu, ghi access log, đọc cache | Thực hiện thanh toán/xóa/hủy khi gọi GET |
| **HEAD** | Metadata phản hồi tương ứng GET, không có response content | Xử lý tối ưu để tránh dựng body lớn | Dùng HEAD như lệnh “mark-read”, gửi body |
| **POST** | Yêu cầu resource đích xử lý request content theo ngữ nghĩa riêng | Tạo resource, nộp form, khởi chạy job, xử lý lệnh | Khẳng định POST **luôn** là INSERT/tạo mới, mặc định retry không trùng |
| **PUT** | Tạo/thay thế trạng thái target theo representation gửi | Tạo ở URI client biết, replace resource, cập nhật index | Dùng PUT thành lệnh tăng counter mỗi lượt hoặc partial merge không rõ ràng |
| **PATCH** | Áp dụng tập thay đổi từ patch document | JSON Patch, Merge Patch, định dạng khác | Coi mọi JSON là merge mặc định; để áp dụng dở khi lỗi |
| **DELETE** | Gỡ liên kết giữa target resource và chức năng hiện tại | Hard delete, soft delete, archival, queued deletion | Cam kết xóa backup/cascade/vĩnh viễn chỉ từ tên method |
| **OPTIONS** | Hỏi lựa chọn giao tiếp với resource/server | Trả Allow, Accept-Patch, metadata, phản hồi CORS preflight | Cho rằng OPTIONS cấp quyền thực hiện method trong Allow |
| **TRACE** | Phản chiếu thông điệp request đã nhận để chẩn đoán | Hỗ trợ trong lab hoặc bị tắt vì bảo mật | Dùng như traceroute, gửi token để thử echo |
| **CONNECT** | Yêu cầu proxy thiết lập tunnel tới host:port | Forward proxy mở tunnel đến HTTPS origin | Coi CONNECT là GET trang hoặc tự động bảo đảm TLS |

**“Có thể triển khai khác nhau” không phải quyền vi phạm phương thức.** Ứng dụng có quyền quy định resource/validation/tác dụng phụ hợp lý, nhưng phải giữ các bảo đảm mà các client, intermediary và user agent dựa vào.

## 4. GET: đọc representation khác với yêu cầu server không bao giờ ghi gì

`GET` là **safe và idempotent**. Client yêu cầu lấy representation, không yêu cầu thay đổi trạng thái nghiệp vụ. Nhưng origin có thể ghi log, metrics, làm nóng cache hay tính toán dữ liệu để dựng response.

Ví dụ hợp lệ:

```http
GET /catalog/products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-v8"
Cache-Control: public, max-age=60

{"id":42,"name":"Keyboard","stock":8}
```

Ứng dụng có thể thực hiện:

```text
Đọc bản ghi sản phẩm
Tính biểu diễn JSON
Ghi access log (tác dụng phụ vận hành)
Đưa representation vào cache theo chính sách
Trả 200 + body
```

Ngữ nghĩa chuẩn **không** bị phá chỉ vì access log được ghi. Nhưng nếu server dùng GET để **trừ tồn kho**, **đánh dấu thanh toán đã nhận** hoặc **xác nhận đơn**, hành động ghi là tác động client không hề được kỳ vọng khi yêu cầu đọc.

### 4.1. Đừng “chữa” GET có side effect bằng cách đổi status

Một GET thực hiện hủy đơn rồi trả `204` hoặc `302` vẫn là GET vi phạm safety. Response không có body hoặc redirect không xóa tác dụng nghiệp vụ vừa diễn ra.

Ví dụ antipattern:

```http
GET /orders/42/cancel HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content

```

Nếu server đã hủy đơn, đây là thiết kế sai ngữ nghĩa GET dù response không có body. **Thao tác ghi phải dùng một method unsafe phù hợp, cùng xác thực, phân quyền, CSRF protection khi cần.**

### 4.2. Query parameter có thể định nghĩa lựa chọn đọc hoặc một lệnh nghiệp vụ

`GET /products?sort=price` có thể safe vì chỉ thay cách chọn representation. `GET /accounts/42?do=delete` **không safe nếu server thực hiện xóa**. RFC 9110 yêu cầu resource owner ngăn hành động unsafe khi URI tham số mang action được truy cập bằng method safe.

**Tên field trong query không có quyền làm lại định nghĩa method**; server phải chịu trách nhiệm thực thi đúng.

## 5. HEAD: tương ứng GET nhưng không gửi response content

`HEAD` yêu cầu metadata phản hồi tương ứng với GET nhưng **không có response content**. Server có thể tối ưu triển khai bằng cách chỉ tính metadata, thậm chí không tạo body, miễn giữ ngữ nghĩa và thông tin phù hợp.

```http
HEAD /manual.pdf HTTP/1.1
Host: files.example.com

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 5242880
ETag: "manual-v9"

```

`Content-Length: 5242880` mô tả kích thước body GET tương ứng, không có nghĩa response HEAD đã gửi 5 MiB PDF. Server có thể bỏ một số field chỉ xác định khi sinh body động, trong phạm vi quy tắc HEAD; điều này **không có nghĩa mọi header tùy ý đều được bỏ qua**.

Sai lầm thường gặp: handler HEAD thực hiện một hành động như “xác nhận đã đọc” hoặc trả body JSON. HEAD được chuẩn định nghĩa là safe, không phải API ghi ẩn; client hoặc proxy có thể gửi HEAD tự động để kiểm tra metadata.

## 6. POST: xử lý nội dung theo resource, không phải từ đồng nghĩa của CREATE

`POST` yêu cầu tài nguyên đích **xử lý request content theo ngữ nghĩa riêng của resource**. Tạo resource là một mẫu thông dụng, **không phải tất cả trường hợp**.

### 6.1. Những cách dùng POST phù hợp theo hợp đồng

| Endpoint minh họa | Client yêu cầu | Kết quả có thể có |
|---|---|---|
| `POST /orders` | Nộp dữ liệu tạo đơn | `201 Created` + `Location` của đơn mới |
| `POST /reports` | Yêu cầu tạo báo cáo bất đồng bộ | `202 Accepted` + URI theo dõi job |
| `POST /payments/42/captures` | Yêu cầu thực hiện nghiệp vụ capture tiền | Thành công, xung đột hoặc lỗi |
| `POST /search` | Gửi bộ lọc phức tạp để xử lý truy vấn | `200 OK` và kết quả tìm kiếm |
| `POST /documents/42/annotations` | Thêm annotation thuộc document | `201` hoặc kết quả khác tùy API |

`POST /search` có thể **chỉ đọc database**, nhưng method POST **không được chuẩn coi là safe hoặc idempotent mặc định**. Đặc tính được định nghĩa ở tầng giao thức và một API cụ thể có thể thực hiện tác vụ chỉ đọc. Đừng để client/proxy tự suy từ implementation mà áp dụng prefetch/retry như với GET.

### 6.2. POST tạo mới không được xác định bởi response body

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 29

{"reason":"customer-request"}
```

Trong ví dụ này, body là dữ liệu ứng dụng. **Không có quy tắc chuẩn nói “cứ JSON object thì tạo row”**. Một response `201 Created` có thể chỉ URI resource được tạo qua `Location`, nhưng ý nghĩa body và các field do API định nghĩa.

Nếu server trả:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123","status":"PENDING"}
```

`Location` chỉ URI tài nguyên mới theo phản hồi này. `Content-Location` (nếu có) có ngữ nghĩa representation khác, không hoán đổi hai header chỉ vì đều chứa URI.

### 6.3. Retry POST cần hợp đồng chống trùng

Client gửi `POST /orders`, server tạo đơn nhưng response mất. Client gửi lại cùng POST có thể tạo đơn thứ hai. **Timeout không đồng nghĩa server chưa xử lý**; việc ứng dụng tạo duplicate không vi phạm ngữ nghĩa mặc định của POST.

Một API có thể hỗ trợ `Idempotency-Key` để nhận ra cùng ý định nghiệp vụ, nhưng **đó là cơ chế cần server triển khai và công bố quy tắc**, không phải thuộc tính tự có của POST hoặc một header có thể thêm tùy ý rồi “tự hoạt động”.

## 7. PUT: target URI và trạng thái đầy đủ, không phải mọi kiểu UPDATE

`PUT` yêu cầu tạo hoặc thay thế trạng thái của **target resource** bằng trạng thái xác định từ representation gửi đến. Trong mô hình CRUD, đây thường là update, nhưng **PUT cũng có thể tạo resource tại URI đã chọn** nếu server cho phép.

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

Server có thể:

- Trả **`201 Created`** nếu resource tại URI chưa tồn tại và PUT đã tạo mới.
- Trả **`200 OK`** kèm representation/kết quả hoặc **`204 No Content`** khi đã thay thế trạng thái tài nguyên hiện có.
- Từ chối bằng `409 Conflict` nếu nội dung không phù hợp ràng buộc ở URI.
- Yêu cầu `If-Match`/`If-None-Match` để kiểm soát phiên bản hoặc create-only, theo policy.
- Xác thực, kiểm tra quyền, cập nhật database và index, phát tác dụng phụ cần thiết.

Không nên hiểu PUT như “đổi đúng những JSON key được gửi; key còn lại giữ nguyên” **nếu API không định nghĩa representation tương ứng như vậy**. Đó thường là tư duy **partial update**, thích hợp hơn với PATCH. Một triển khai PUT tự merge thiếu field mà không có semantics rõ ràng có thể khiến client hiểu sai trạng thái cuối và tính lũy đẳng.

### 7.1. Vì sao “PUT cộng thêm 1” là sai?

```http
PUT /counters/42/increment HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"by":1}
```

Nếu mỗi request tăng counter từ 5 → 6 → 7, cùng PUT lặp lại gây hiệu ứng cộng dồn. **PUT được HTTP định nghĩa là idempotent**; endpoint dùng PUT như lệnh “increment” không phù hợp ngữ nghĩa ấy.

Hai lựa chọn có thể đúng hơn:

1. **PUT trạng thái đích**, ví dụ `PUT /counters/42` với `{"value":6}` và precondition phiên bản.
2. **POST một lệnh nghiệp vụ**, ví dụ `POST /counters/42/increments`, cùng cơ chế chống duplicate khi cần.

### 7.2. Server có thể biến đổi representation không?

Có thể có bước xử lý/validation và thay đổi representation theo quy tắc ứng dụng, nhưng phải giữ ý nghĩa của PUT là đặt trạng thái đích theo representation được gửi. RFC 9110 còn ràng buộc **validator như `ETag`/`Last-Modified` trong response thành công của PUT**: origin **không được gửi validator** trừ khi representation đã được lưu **không qua biến đổi nội dung** và validator đó phản ánh representation mới.

Vì vậy, server **không nên** âm thầm chuẩn hóa body rồi trả một ETag như thể đó là validator của chính bytes client vừa gửi. Trong hệ thống thật, kiểm tra chính xác điều kiện chuẩn và dùng GET sau PUT nếu cần lấy trạng thái đã chuẩn hóa.

### 7.3. Content-Range trong PUT không phải cơ chế patch chuẩn

Client không được tự giả định `PUT` có `Content-Range` sẽ cập nhật một phần resource. RFC 9110 yêu cầu server từ chối PUT với `Content-Range` như một phần thay thế không đầy đủ (với `400 Bad Request`). Muốn cập nhật từng phần, dùng PATCH theo định dạng được thỏa thuận hoặc cơ chế nghiệp vụ khác.

## 8. PATCH: patch document là một hợp đồng, không phải “JSON nào cũng merge”

`PATCH` (RFC 5789) yêu cầu origin áp dụng **tập thay đổi được mô tả trong request content**. Định dạng patch document quyết định cách diễn giải từng thay đổi.

Hai định dạng phổ biến:

| Media type | Body | Quy tắc chủ đạo |
|---|---|---|
| `application/json-patch+json` | Mảng thao tác `op/path/value` | RFC 6902: `add`, `remove`, `replace`, `move`, `copy`, `test` |
| `application/merge-patch+json` | Tài liệu JSON theo cấu trúc | RFC 7396: field vắng giữ nguyên, `null` xóa key, mảng bị thay cả mảng |

JSON Patch:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
Content-Length: 55

[{"op":"replace","path":"/displayName","value":"Linh"}]
```

JSON Merge Patch:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"displayName":"Linh"}
```

**Chỉ đổi header `Content-Type` không biến hai body thành tương đương**. Một server có thể chỉ hỗ trợ một định dạng, hoặc một bộ quy tắc patch riêng được công bố. Response `415 Unsupported Media Type` thường chỉ ra body có media type không được chấp nhận; `422 Unprocessable Content` có thể chỉ ra patch hợp lệ về cú pháp nhưng không áp dụng được theo nghĩa của API.

### 8.1. Atomicity là nghĩa vụ của PATCH, không phải tính năng tùy chọn của framework

RFC 5789 yêu cầu server **áp dụng toàn bộ patch một cách nguyên tử**. Nếu một thao tác ở giữa thất bại, request không được để lại trạng thái nửa chừng; một GET đồng thời không được nhìn thấy representation cập nhật dở.

```json
[
  {"op":"replace","path":"/name","value":"Linh"},
  {"op":"remove","path":"/fieldNotFound"}
]
```

Nếu `remove` không thể thực hiện vì path không tồn tại, server không được để lại mỗi thay đổi `name` đã áp dụng. ORM/database transaction hoặc cơ chế rollback phải được thiết kế để giữ nguyên tính nguyên tử, kể cả khi patch liên quan nhiều bản ghi.

### 8.2. PATCH không mặc định idempotent

`replace` một giá trị cố định có thể không tích lũy thay đổi nếu lặp lại; nhưng `add /items/-` có thể thêm hai phần tử khi gửi hai request giống nhau. **Atomicity của một request khác idempotency của nhiều request**. Client không được tự retry PATCH có tác dụng cộng dồn khi response mất.

## 9. DELETE: gỡ quan hệ ở URI, không mặc định xóa mọi bản sao vật lý

Theo RFC 9110, `DELETE` yêu cầu **gỡ quan hệ giữa tài nguyên đích và chức năng hiện tại**. Server có thể làm hard delete, soft delete, archival, tombstone hoặc xử lý xóa bất đồng bộ, tùy hợp đồng và chính sách dữ liệu.

```http
DELETE /documents/guide-v2 HTTP/1.1
Host: api.example.com
If-Match: "document-v7"

```

Một số response có thể hợp lý:

| Status | Khả năng phản ánh | Điều không thể suy ra |
|---|---|---|
| `200 OK` | Xóa đã được thực hiện và có nội dung mô tả kết quả | Đã xóa backup/replica vật lý |
| `202 Accepted` | Yêu cầu được nhận để xử lý sau | Công việc đã hoàn tất |
| `204 No Content` | Xóa đã được thực hiện, không cần thêm content | Tất cả URI liên quan đều biến mất |
| `404 Not Found` | Resource đích không được tìm thấy/không công bố | Một DELETE trước đó chắc chắn thành công |
| `409 Conflict` | Xung đột với trạng thái hoặc phụ thuộc | HTTP tự quy định cascade ra sao |
| `410 Gone` | Resource được biết không còn, trạng thái có khả năng lâu dài | Dữ liệu vật lý đã bị tiêu hủy |
| `412 Precondition Failed` | `If-Match` không còn đạt | Lần request đầu trước timeout chắc chắn thất bại |

**DELETE idempotent về tác động được yêu cầu**, nhưng lần đầu có thể trả `204`, lần sau `404`. Nếu tài nguyên được tạo lại cùng URI giữa hai lượt, retry DELETE vô điều kiện có thể xóa tài nguyên mới: idempotency không thay thế precondition, version và cơ chế đối soát.

Không mặc định DELETE một folder sẽ xóa tất cả file con. Cơ chế cascade và retention phải được API công bố rõ.

## 10. OPTIONS, TRACE và CONNECT: method giao thức không phải CRUD

### 10.1. OPTIONS và Allow

`OPTIONS /profiles/u42` hỏi về các lựa chọn giao tiếp đối với resource:

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json

```

`Allow` cho biết các method hiện được resource hỗ trợ, **không cấp quyền** cho caller. `Accept-Patch` công bố những media type patch được chấp nhận nếu server cung cấp. Trong `405 Method Not Allowed`, origin server phải gửi Allow; trong một response OPTIONS thành công, Allow là một header hữu ích nhưng không phải lúc nào cũng bắt buộc.

`OPTIONS * HTTP/1.1` hỏi về server nói chung, khác `OPTIONS /profiles/u42` và không có nghĩa liệt kê tất cả URI.

### 10.2. CORS preflight là một ứng dụng đặc biệt của OPTIONS

Browser có thể gửi:

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com
Origin: https://app.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

```

Response preflight có thể chứa `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers`. Header **`Allow` không thay thế `Access-Control-Allow-Methods`**: hai cơ chế giải quyết hai câu hỏi khác nhau. Preflight thành công không chứng minh PATCH thật sẽ qua được phân quyền, validation hoặc `If-Match`.

### 10.3. TRACE: phản chiếu message, không phải traceroute

`TRACE` yêu cầu một application-level loop-back của request đã nhận, có thể trả content kiểu `message/http` khi được hỗ trợ. Client không được tạo request content hoặc cố ý đưa credentials/headers nhạy cảm vào TRACE; nhiều server vô hiệu hóa nó vì lý do bảo mật. `Max-Forwards` có thể giới hạn số lần intermediary chuyển tiếp TRACE/OPTIONS, nhưng không phải số hop IP.

### 10.4. CONNECT: proxy tunnel, không phải GET qua URI

`CONNECT docs.example.org:443 HTTP/1.1` gửi đến forward proxy yêu cầu tunnel tới host:port. Khi proxy trả `2xx` thành công, phần bytes tiếp theo trên kết nối HTTP/1.1 thuộc tunnel, không phải response content thông thường. Sau đó client có thể bắt tay TLS và gửi GET/POST tới origin **bên trong tunnel**. Việc triển khai proxy theo HTTP/2/HTTP/3 dùng stream và framing khác, nhưng không biến CONNECT thành một endpoint CRUD.

## 11. Body và headers: method không được định nghĩa lại bằng JSON tùy ý

Một request HTTP có method, target, header fields và content (nếu có). **Sự tồn tại của body không tự nói request là POST**, và `Content-Type: application/json` không xác định tài nguyên sẽ làm gì với JSON đó.

| Method | Request content có ngữ nghĩa chung theo HTTP? | Lưu ý |
|---|---|---|
| GET | **Không** | GET body không có nghĩa chung, không được dùng để đổi target/ý nghĩa request |
| HEAD | **Không** | HEAD body không có nghĩa chung; response không có content |
| POST | **Có, theo ngữ nghĩa xử lý của tài nguyên đích** | Body có thể là JSON, form, multipart, hoặc loại khác |
| PUT | **Có** | Representation của trạng thái đích theo hợp đồng |
| PATCH | **Có** | Patch document theo media type đã thỏa thuận |
| DELETE | **Không có ngữ nghĩa chung cho request content** | Không gửi body trừ khi có thỏa thuận trực tiếp và tương thích |
| OPTIONS | Không có ngữ nghĩa body chung | Nếu gửi content theo extension, cần Content-Type phù hợp |
| TRACE | **Client không được tạo content** | Tránh header nhạy cảm |
| CONNECT | Request thông thường hướng tới thiết lập tunnel | Tunnel bytes sau successful CONNECT khác request body |

Đặc biệt, GET/HEAD/DELETE request content có thể làm một số implementation từ chối vì **không có ngữ nghĩa chung và rủi ro request smuggling**. Nếu ứng dụng có thỏa thuận riêng cho DELETE body, cần công bố, kiểm tra proxy/gateway và không suy nó sẽ tương thích mọi HTTP client.

### 11.1. Content-Type khác Accept

```http
POST /documents HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/problem+json

{"title":"Guide"}
```

Ở đây:

- `Content-Type`: body **client gửi** là JSON.
- `Accept`: client mong response có thể ở dạng **application/problem+json** (nếu server hỗ trợ và tình huống phù hợp); đây không phải lệnh yêu cầu server trả lỗi.
- `Content-Language`, `Accept-Language`, `Content-Encoding`, `Accept-Encoding` và `Vary` có thể ảnh hưởng representation/negotiation.
- `415 Unsupported Media Type`: server từ chối media type request content.
- `406 Not Acceptable`: server không thể cung cấp representation response đáp ứng negotiation trong trường hợp thích hợp.

**HTTP không bắt buộc mọi resource có cùng schema JSON**. Contract phải mô tả body, media types, validation, status và phản hồi lỗi cho từng endpoint.

## 12. Status code cho biết kết quả được báo, không tự chứng minh cách triển khai

| Status | Ý nghĩa giao thức cần đọc | Không thể tự suy ra |
|---|---|---|
| `200 OK` | Request đã thành công theo ngữ nghĩa method, response có thể có content | GET không gây side effect, POST đã tạo resource mới |
| `201 Created` | Tạo một hoặc nhiều resource mới | Chắc chắn đã chạy SQL INSERT hoặc resource nằm ở `/collection` |
| `202 Accepted` | Yêu cầu được chấp nhận xử lý nhưng chưa hoàn tất | Job cuối cùng chắc chắn thành công |
| `204 No Content` | Thành công, không có response content | Không có thay đổi server hoặc đã xóa vật lý |
| `301/302/303/307/308` | Redirect theo quy tắc từng status | Mọi redirect giữ nguyên method/body |
| `304 Not Modified` | Conditional GET/HEAD cho phép tái sử dụng representation đã lưu | Server đã gửi body mới |
| `400 Bad Request` | Request lỗi cú pháp/điều kiện hợp lệ | Mọi lỗi nghiệp vụ đều phải 400 |
| `401 Unauthorized` | Thiếu hoặc sai thông tin xác thực | Caller được phép gọi method khi có Allow |
| `403 Forbidden` | Server hiểu nhưng từ chối request | Resource không tồn tại |
| `404 Not Found` | Resource không được tìm thấy/không công bố | Request trước đã xóa thành công |
| `405 Method Not Allowed` | Method được biết nhưng target resource không hỗ trợ | Server không hiểu method |
| `409 Conflict` | Request xung đột trạng thái hiện tại | Lỗi `If-Match` (trường hợp đó thường `412`) |
| `412 Precondition Failed` | Điều kiện HTTP như `If-Match` không đạt | Một request đầu tiên trước timeout chưa bao giờ thành công |
| `415 Unsupported Media Type` | Request media type không được chấp nhận | JSON bắt buộc phải dùng |
| `422 Unprocessable Content` | Cú pháp hiểu được nhưng không xử lý được chỉ dẫn nội dung | Method không tồn tại |
| `428 Precondition Required` | Server yêu cầu dùng precondition | Mọi server đều bắt buộc yêu cầu If-Match |
| `429 Too Many Requests` | Rate limit | Retry POST là vô hại sau một khoảng chờ |
| `501 Not Implemented` | Server không hỗ trợ chức năng cần để xử lý method | Chỉ riêng resource này không cho method (đó thường là `405`) |

**Status là thông báo về kết quả**, không phải bản mô tả database transaction. Một server có thể đã ghi vào DB rồi gặp lỗi khi gửi response; việc client nhận `500`/`502`/`504` hoặc timeout không chứng minh đã rollback.

### 12.1. Location và Content-Location có vai trò khác nhau

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123","status":"PENDING"}
```

`Location` ở `201` thường xác định resource được tạo. Với `303`, Location chỉ URI mà client nên truy xuất bằng GET để xem kết quả. `Content-Location` mô tả URI của representation được truyền, có vai trò quan trọng trong một số quy tắc caching POST/PATCH. **Không hoán đổi hai header** chỉ vì đều có thể chứa URI.

### 12.2. Allow không phải authorization

`HTTP/1.1 405 Method Not Allowed` cần có `Allow` liệt kê method được tài nguyên hỗ trợ. Một response `OPTIONS` có thể cũng có Allow. Nhưng nếu Allow liệt kê DELETE, request DELETE của người không đủ quyền vẫn có thể nhận `403`. HTTP method capability khác phân quyền.

## 13. Safe, idempotent và cacheable: thuộc tính chuẩn khác kết quả implementation

Ba thuộc tính hay bị đánh đồng:

- **Safe**: client không chủ ý yêu cầu thay đổi trạng thái nghiệp vụ.
- **Idempotent**: lặp nhiều request giống nhau có tác động được yêu cầu như một request.
- **Cacheable**: có ngữ nghĩa cho phép lưu và tái sử dụng response theo điều kiện caching.

| Method | Safe | Idempotent | Response cacheable theo HTTP |
|---|---|---|---|
| GET | Có | Có | Có, khi đủ điều kiện |
| HEAD | Có | Có | Có, khi đủ điều kiện |
| POST | Không | Không mặc định | Có điều kiện cụ thể |
| PUT | Không | Có | Không |
| PATCH | Không | Không mặc định | Có ngoại lệ cụ thể theo RFC 5789 |
| DELETE | Không | Có | Không |
| OPTIONS | Có | Có | Không, riêng CORS preflight cache là cơ chế khác |
| TRACE | Có | Có | Không |
| CONNECT | Không | Không mặc định | Không |

**Triển khai khác nhau không sửa định nghĩa method**. Một POST chỉ đọc vẫn không được HTTP mặc định phân loại safe. Một PUT cập nhật dữ liệu là idempotent về ý định dù response có `201` rồi `204`. Một GET âm thầm trừ tồn kho là GET **vi phạm safety**, không phải “GET trở thành unsafe method chuẩn”.

### 13.1. Idempotent không đồng nghĩa response giống nhau

```text
PUT /documents/guide với cùng representation:
  Lần 1: 201 Created
  Lần 2: 204 No Content

DELETE /documents/guide:
  Lần 1: 204 No Content
  Lần 2: 404 Not Found
```

Các response có thể khác nhau mà tác động được yêu cầu vẫn đúng idempotency. Cũng có thể server ghi audit mỗi lần; chuẩn không hứa mọi side effect ngoài ý định bị loại bỏ.

### 13.2. Cache không tự tin mọi response của GET đều dùng lại được

GET/HEAD có ngữ nghĩa cache, nhưng `Cache-Control: no-store` có thể cấm lưu, `private` hạn chế shared cache, `Vary` phân biệt representation, và cache phải xét status/freshness/authorization. POST/PATCH có các điều kiện cache đặc biệt với freshness rõ ràng và `Content-Location` bằng target URI, cho phép dùng representation đã lưu cho GET/HEAD tương ứng về sau; **không tự trả lời một POST/PATCH lặp lại**.

## 14. Cache và unsafe method: implementation có thể tạo dữ liệu cũ dù method đúng

Một trường hợp phổ biến: GET trả bản cache, PUT thay đổi resource rồi GET vẫn thấy dữ liệu cũ.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as CDN Cache
    participant O as Origin
    C->>K: GET /products/42
    K->>O: GET /products/42
    O-->>K: 200 + Cache-Control + ETag "v7"
    K-->>C: 200 + body v7
    C->>O: PUT /products/42 (bỏ qua CDN)
    O-->>C: 204 No Content
    C->>K: GET /products/42
    K-->>C: 200 + body v7 có thể vẫn fresh
    Note over K: Không thấy PUT, không tự biết cần purge
```

Theo RFC 9111, cache quan sát response non-error cho **unsafe request method** phải vô hiệu hóa stored response liên quan target URI theo quy tắc. **Nhưng cache không thể tự invalidated một thao tác ghi mà nó không quan sát hoặc chưa được thông báo.**

Điểm phân biệt:

- **Method PUT đúng ngữ nghĩa**: origin đã thay resource theo yêu cầu.
- **Implementation cache nhiều tầng**: CDN chưa nhận purge và còn bản GET cũ.
- **Giải pháp**: cho request ghi đi qua tầng cache phù hợp, có hệ thống invalidation, purge theo tag/key, versioned URL hoặc TTL được chọn rõ ràng.
- **Không đúng**: nói “PUT không còn idempotent vì CDN trả dữ liệu cũ” — đây là vấn đề nhất quán/cache, không phải định nghĩa PUT.

## 15. Content negotiation: cùng URI có thể có nhiều representation hợp lệ

Một GET resource có thể trả JSON hoặc HTML, tiếng Việt hoặc tiếng Anh, nội dung nén hoặc không nén tùy request headers. Điều đó do **server chọn representation** dựa trên khả năng và chính sách; method GET vẫn là GET.

```http
GET /catalog/products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Cache-Control: public, max-age=60

{"id":42,"name":"Bàn phím"}
```

Ý nghĩa:

- `Accept` mô tả response media type client ưu tiên.
- `Accept-Language` mô tả ưu tiên ngôn ngữ.
- `Content-Type` và `Content-Language` mô tả representation thực tế.
- `Vary` cho cache biết header request nào đã ảnh hưởng lựa chọn representation.
- `Cache-Control` chỉ dẫn caching, **không thay đổi ngữ nghĩa GET**.

Ứng dụng có thể dùng một DB record để dựng nhiều representation. Đó là cách triển khai hợp lệ. Nhưng **nếu body chứa dữ liệu cá nhân**, chỉ dùng `Vary` theo ngôn ngữ không đủ bảo vệ: cần authorization, cache policy và cache key phù hợp.

## 16. Redirect: 3xx là quy tắc HTTP, không phải quyền tự đổi hành vi nghiệp vụ

Mỗi status redirect có quy tắc liên quan method:

| Status | Điều cần nhớ về request tiếp theo |
|---|---|
| `301 Moved Permanently` | URI chuyển lâu dài; có ngoại lệ tương thích lịch sử cho POST theo quy tắc HTTP |
| `302 Found` | Redirect tạm; một số client đổi POST thành GET theo lịch sử |
| `303 See Other` | Client truy xuất URI khác, thường bằng GET, để xem kết quả |
| `307 Temporary Redirect` | **Không được đổi method** khi follow |
| `308 Permanent Redirect` | **Không được đổi method** khi follow |

### 16.1. POST/Redirect/GET tách lệnh ghi khỏi việc xem kết quả

```mermaid
sequenceDiagram
    participant C as Browser
    participant S as Server
    C->>S: POST /orders
    S-->>C: 303 See Other + Location: /orders/123
    C->>S: GET /orders/123
    S-->>C: 200 OK + representation đơn hàng
    Note over C: Refresh trang GET không tạo đơn mới
```

**PRG** là một mẫu triển khai phù hợp với method semantics: POST tạo đơn, GET đọc đơn. Nó **không tự đảm bảo** chống double-submit POST trước khi nhận `303`; cần idempotency key hoặc đối soát giao dịch theo hợp đồng khi thao tác quan trọng.

### 16.2. Không suy “redirect làm request an toàn”

Nếu client theo `307/308` sau POST/PATCH/DELETE, method được giữ nguyên, nhưng **URI đích có thể thay đổi**. Client phải kiểm tra origin mới, credentials và khả năng phát lại body. Redirect không biến một method ghi thành safe và không bảo đảm request gốc chưa được xử lý.

## 17. Điều kiện phiên bản: If-Match, ETag và lỗ hổng lost update

Ngay cả PUT/DELETE đúng ngữ nghĩa và idempotent vẫn có thể **ghi đè hoặc xóa trạng thái mới** của người khác nếu client dùng dữ liệu cũ. HTTP hỗ trợ preconditions để giảm rủi ro.

### 17.1. If-Match trên PUT

```http
GET /profiles/u42 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
ETag: "profile-v7"
Content-Type: application/json

{"displayName":"Lan","timezone":"UTC"}
```

Client chỉ muốn thay thế **đúng phiên bản đã đọc**:

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
If-Match: "profile-v7"
Content-Type: application/json
Content-Length: 52

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

Nếu tài nguyên được người khác sửa lên v8, server có thể trả `412 Precondition Failed`, không thực hiện PUT theo điều kiện không đạt. **If-Match dùng so sánh mạnh**, vì thế weak ETag như `W/"profile-v7"` không phù hợp với điều kiện này.

### 17.2. If-None-Match: * tạo mới khi chưa tồn tại

```http
PUT /documents/my-guide HTTP/1.1
Host: api.example.com
If-None-Match: *
Content-Type: application/json

{"title":"My guide"}
```

Nếu tài nguyên chưa có representation hiện tại và API cho phép PUT tạo mới, server có thể trả `201 Created`. Nếu đã tồn tại, `412` là kết quả thông thường. **Đây là điều kiện HTTP, không phải lệnh “mỗi lần tạo một ID mới”**.

### 17.3. Preconditions và concurrency là phần giao thức, nhưng policy là của API

HTTP định nghĩa cách xử lý `If-Match`, `If-None-Match`, `ETag` và status precondition. Nhưng API quyết định:

- Có bắt buộc client gửi `If-Match` khi sửa/xóa không?
- Có trả `428 Precondition Required` nếu thiếu điều kiện không?
- Resource nào được tạo bằng PUT?
- Có cần đối soát trạng thái nghiệp vụ khi nhận `412` không?
- Có lưu operation ID hoặc idempotency key để giảm cập nhật trùng không?

Dùng precondition không thay thế transaction, kiểm tra quyền và xử lý race condition nhất quán ở server.

## 18. Lỗi truyền tải không thay đổi ngữ nghĩa method

Client có thể gửi request, server đã commit rồi kết nối bị đứt trước khi response đến. Đây là nguồn gốc của các quyết định retry sai.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Origin
    C->>G: POST /orders
    G->>S: Chuyển tiếp POST
    Note over S: Tạo đơn và commit xong
    S--xG: Response bị mất
    G-->>C: 504 Gateway Timeout hoặc đứt kết nối
    Note over C: Chưa thể biết đơn đã được tạo hay chưa
```

Đọc đúng:

1. **Timeout/TLS/DNS trước response**: client có thể chưa nhận HTTP status code nào.
2. **`502/504` từ gateway**: đó là HTTP status từ gateway; không chứng minh origin đã rollback.
3. **POST/PATCH không idempotent mặc định**: không tự retry mù nếu có nguy cơ tạo lệnh trùng.
4. **PUT/DELETE idempotent theo method**: retry có thể hữu ích sau lỗi giao tiếp, nhưng cần xét concurrency, URI tái sử dụng và preconditions.
5. **Server xử lý đúng method** không tự đảm bảo exactly-once ở DB, queue, email, payment.
6. **Response `201/202/204` có nội dung khác nhau**: 202 là chấp nhận xử lý chứ không chứng nhận tác vụ đã hoàn tất.

**Chính sách retry là trách nhiệm của client và hợp đồng API**, không phải một vòng lặp catch IOException bất chấp method/status.

### 18.1. Idempotency key là cơ chế ứng dụng, không thay đổi POST thành PUT

Một số API hỗ trợ:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-42-abc

{"customerId":"u42","sku":"KB-01"}
```

Server có thể dùng key để nhận diện cùng ý định và tránh tạo đơn trùng, nếu hợp đồng quy định phạm vi, TTL, payload matching, xử lý đồng thời và kết quả trả lại. **Client thêm header tùy ý không tạo bảo đảm nếu server không triển khai cơ chế đó.** Method trên wire vẫn là POST và không được HTTP mặc định coi là idempotent.

## 19. Framework routing và method override: tầng ứng dụng không đổi wire-level HTTP

Trong Java/Spring, annotation quyết định handler nhận request, nhưng **không biến tên annotation thành định nghĩa giao thức mới**.

### 19.1. Phản ví dụ và phương án phù hợp

Ví dụ không nên thiết kế:

```java
// Minh họa: handler đọc lại tạo side effect nghiệp vụ.
@GetMapping("/orders/{id}/approve")
public String approve(@PathVariable String id) {
    orderService.approve(id);
    return "approved";
}
```

Một phương án rõ nghĩa hơn:

```java
// Ví dụ Spring-style: request ghi được biểu đạt bằng POST.
@PostMapping("/orders/{id}/approvals")
public ResponseEntity<Void> approve(@PathVariable String id) {
    approvalService.requestApproval(id);
    return ResponseEntity.accepted().build();
}
```

Response `202 Accepted` chỉ phù hợp nếu ứng dụng **đã nhận yêu cầu nhưng chưa hoàn tất xử lý**; nếu thực sự phê duyệt xong ngay, chọn `200`/`204` hoặc status khác phù hợp. Ví dụ trên chỉ nhằm minh họa định tuyến method; không trình bày đầy đủ authentication, permission hay transaction.

### 19.2. Framework có thể dùng method override

Trong một số hệ thống legacy, browser HTML form chỉ gửi GET/POST. Framework có thể hỗ trợ hidden field `_method=DELETE` hoặc header `X-HTTP-Method-Override: DELETE` như một **quy ước ứng dụng**.

```http
POST /documents/42 HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

_method=DELETE
```

**Method trên đường truyền là POST**, còn middleware **diễn giải nội bộ** như DELETE theo cấu hình. Proxy/cache/gateway không được tự mặc định xử lý như một DELETE chuẩn nếu chúng không biết quy tắc override. Vấn đề này ảnh hưởng CSRF, kiểm tra quyền, cache invalidation và logging.

Nếu cần override, phải kiểm soát chính xác nơi được phép, quyền, body, origin và tác động cache; với API native client nên ưu tiên gửi method HTTP thực nếu có thể.

### 19.3. RESTful URL không bắt buộc framework hoặc cấu trúc database

`GET /orders/42` và `POST /orders/42/cancellations` là thiết kế minh họa hợp lý; không có RFC bắt buộc phải dùng số nhiều trong path hay đặt tên collection chính xác. **Chuẩn ràng buộc method semantics và các header/status**, còn cấu trúc URI/resource model phải được thiết kế và công bố rõ cho client.

## 20. HTTP/1.1, HTTP/2, HTTP/3: phiên bản truyền tải không đổi nghĩa method

| Phiên bản | Dạng truyền request | Điểm giữ nguyên |
|---|---|---|
| **HTTP/1.1** | Request line như `GET /orders/42 HTTP/1.1`, headers và framing content | GET vẫn safe, PUT vẫn idempotent, POST vẫn theo resource semantics |
| **HTTP/2** | Pseudo-headers `:method`/`:path` và HEADERS/DATA frames trên nhiều stream TCP | Method và status vẫn cùng ngữ nghĩa HTTP |
| **HTTP/3** | HTTP over QUIC streams/frames | TLS/QUIC không thay định nghĩa method |

Ví dụ pseudo-headers:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /orders/42
accept = application/json
```

Dù HTTP/2 hoặc HTTP/3 truyền headers/bodies bằng frame, server vẫn phải tôn trọng ý định method. **TCP retransmission hoặc QUIC retransmission** không tương đương client tạo **một HTTP request mới**. Ngược lại, HTTP client tự retry tạo request thứ hai nên cần xét idempotency và trạng thái có thể đã commit.

### 20.1. Proxy và gateway có thể thay đổi đường đi, không phải tùy ý thay nghĩa

Reverse proxy có thể định tuyến request, kiểm tra TLS, ghi log, lọc headers hoặc trả `405`/`403` trước khi origin xử lý. Nếu proxy tự chuyển GET thành POST mà client không biết hoặc drop `If-Match`, nó có thể phá vỡ ngữ nghĩa/hợp đồng mà client kỳ vọng. Khi debug, kiểm tra:

- Method và URI client thực sự gửi.
- Method và URI mà proxy/gateway chuyển đến origin.
- Header điều kiện, content negotiation và `Authorization` được giữ/bỏ thế nào.
- Response status là từ proxy hay origin.
- Caches có thấy request ghi và invalidation hay không.

## 21. Thực hành với cURL: quan sát hợp đồng thay vì đoán từ method

Các host `api.example.com` chỉ minh họa; không khẳng định có endpoint thật. **Không thử POST/PUT/PATCH/DELETE trên production** khi chưa có tài nguyên test và quyền thao tác.

### 21.1. GET representation và ETag

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/orders/o42'
```

Response có thể chứa `ETag`, `Cache-Control`, `Content-Type`. Đừng suy từ JSON response rằng phía server dùng đúng một câu SQL SELECT hoặc không có log.

### 21.2. OPTIONS để hỏi capability, không suy quyền

```bash
curl -i -X OPTIONS \
  'https://api.example.com/orders/o42'
```

Nếu server công bố `Allow`, đó là danh sách method hỗ trợ, không phải bảo đảm caller có quyền. Trong `405`, Allow phải xuất hiện theo chuẩn; trong OPTIONS thành công, không phải server nào cũng công bố đầy đủ method.

### 21.3. POST một yêu cầu nghiệp vụ rõ ràng

```bash
curl -i -X POST \
  'https://api.example.com/orders/o42/cancellations' \
  -H 'Content-Type: application/json' \
  --data-binary '{"reason":"customer-request"}'
```

Ví dụ này **không bảo đảm việc hủy hoàn tất**: nếu response `202`, client cần theo dõi job theo hợp đồng; nếu `409`, yêu cầu có thể xung đột với trạng thái đơn. Không tự retry POST sau timeout nếu chưa biết kết quả.

### 21.4. PUT có điều kiện

```bash
curl -i -X PUT \
  'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "profile-v7"' \
  --data-binary '{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}'
```

Chỉ dùng `If-Match` với ETag hợp lệ đã đọc trước đó, không hardcode từ ví dụ. `412` yêu cầu đối soát; bỏ điều kiện để “ép ghi” có thể gây lost update.

### 21.5. PATCH với định dạng cụ thể

```bash
curl -i -X PATCH \
  'https://api.example.com/profiles/u42' \
  -H 'Content-Type: application/json-patch+json' \
  --data-binary '[{"op":"replace","path":"/displayName","value":"Linh"}]'
```

Không đổi `Content-Type` sang `application/merge-patch+json` nếu vẫn gửi mảng JSON Patch. Media type và ngữ nghĩa nội dung phải đi cùng nhau.

### 21.6. Debug status, headers và redirect

```bash
curl -v -i --max-time 10 \
  'https://api.example.com/orders/o42'
```

`-v` giúp xem request/response và kết nối; `-i` in headers. Không mặc định dùng `-L` để theo redirect khi đang tìm nguyên nhân request đổi method hoặc đích. Với thao tác ghi, kiểm tra `307/308` giữ method và policy credentials trước khi follow.

Trong Windows PowerShell 5.1 có alias `curl`, nên dùng `curl.exe` nếu cần cURL thật. Dấu `\` nối dòng ở ví dụ phù hợp shell Unix; PowerShell có cú pháp nối dòng khác.

## 22. Java HttpClient: method thật trên wire và xử lý status theo hợp đồng

Java 11+ cung cấp `java.net.http.HttpClient`. Tên method được đặt rõ trong `HttpRequest`, không suy theo tên hàm nghiệp vụ của ứng dụng.

Ví dụ minh họa luồng **GET đơn hàng** và **POST yêu cầu hủy** như hai tác vụ khác nhau. Mẫu dùng host giả định, **không chạy trên hệ thống thật khi chưa có quyền**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class MethodSemanticsExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI orderUri = URI.create("https://api.example.com/orders/o42");

        HttpRequest readOrder = HttpRequest.newBuilder()
                .uri(orderUri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> current = client.send(
                readOrder,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("GET status: " + current.statusCode());
        System.out.println("GET body: " + current.body());
        System.out.println("ETag: " + current.headers()
                .firstValue("ETag").orElse("(absent)"));

        // Đây là ý định GHI riêng, không được đặt sau GET.
        String requestJson = "{\"reason\":\"customer-request\"}";
        HttpRequest cancelRequest = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.com/orders/o42/cancellations"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        requestJson, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> result = client.send(
                    cancelRequest,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            int status = result.statusCode();
            if (status == 201) {
                System.out.println("Đã tạo resource kết quả/yêu cầu hủy.");
            } else if (status == 202) {
                System.out.println("Yêu cầu được nhận, chưa hoàn tất.");
            } else if (status == 200 || status == 204) {
                System.out.println("Thành công theo hợp đồng API.");
            } else if (status == 409) {
                System.out.println("Xung đột trạng thái đơn hàng.");
            } else {
                System.out.println("Cần xử lý HTTP status: " + status);
            }
        } catch (IOException ex) {
            System.out.println(
                    "Không biết POST đã được thực hiện hay chưa; "
                    + "cần đối soát trước khi retry.");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.out.println("Luồng bị ngắt; kiểm tra operation.");
        }
    }
}
```

**Điểm cần phân tích:**

1. `.GET()` chọn GET để đọc representation; URL và response JSON không tự biến method này thành lệnh cập nhật.
2. `.POST(...)` chọn POST để nộp **ý định nghiệp vụ thay đổi trạng thái**. Server định nghĩa việc “hủy” là resource con hay một workflow, không phải HTTP tự biết.
3. `201`, `202`, `204` phân biệt tạo resource, tiếp nhận tác vụ, thành công không có body; client cần hợp đồng kết quả.
4. `Redirect.NEVER` giúp không âm thầm gửi request tới URI khác.
5. `IOException` sau POST có thể xảy ra khi server đã xử lý. Không retry mù.
6. `Thread.currentThread().interrupt()` phục hồi interrupt flag khi ứng dụng xử lý ngắt luồng.
7. Nếu cần PATCH bằng Java 11, dùng `method("PATCH", BodyPublishers.ofString(...))`; đó là method khác POST và body phải theo định dạng patch được hỗ trợ.

Đây là ví dụ đọc đường đi request-response; chương trình không giả định một API thật tồn tại ở `api.example.com`, cũng chưa trình bày toàn bộ authentication, schema validation hay transaction.

## 23. Checklist review thiết kế API: phần nào là chuẩn, phần nào là hợp đồng?

Khi đánh giá một endpoint, làm theo thứ tự:

1. **URI/resource:** URI đang xác định đối tượng nào? Có nhiều URI trỏ cùng dữ liệu hay không?
2. **Method trên wire:** client thực sự gửi GET/HEAD/POST/PUT/PATCH/DELETE/OPTIONS...? Gateway có method override hoặc rewrite không?
3. **Ngữ nghĩa chuẩn:** method này biểu đạt đọc, đặt trạng thái, áp dụng patch, gỡ association hay xử lý nội dung theo resource?
4. **Safe/idempotent/cacheable:** client/proxy được phép tự động retry/prefetch/cache gì theo HTTP semantics?
5. **Hợp đồng body:** `Content-Type` và schema nào hợp lệ? GET/DELETE body có bị ứng dụng diễn giải theo quy ước riêng không?
6. **Status và response:** `200`, `201`, `202`, `204`, `303`, `304`, `409`, `412`, `415`... có đúng tình huống không?
7. **Headers định danh/điều kiện:** `Location`, `Content-Location`, `ETag`, `If-Match`, `Allow`, `Accept-Patch` có dùng đúng nghĩa không?
8. **Concurrency:** hai client cập nhật cùng resource thì lost update hoặc duplicate có xảy ra không?
9. **Bảo mật:** authentication, authorization, CSRF/CORS, tenant isolation và caching dữ liệu cá nhân có được xử lý riêng không?
10. **Cache invalidation:** cache có quan sát unsafe request và biết vô hiệu hóa bản GET phù hợp không? Có thêm CDN hay URI phụ thuộc?
11. **Redirect:** client có thể follow `307/308` mà gửi lại method/body tới URI mới không? Chính sách cross-origin ra sao?
12. **Transport:** khi timeout hoặc `502/504`, client có bằng chứng operation chưa commit không, hay cần đối soát?
13. **Framework/database:** implementation có vô tình làm GET ghi dữ liệu hoặc PUT cộng dồn? Transaction PATCH có nguyên tử không?
14. **Tài liệu API:** những hành vi không được RFC quy định đã được mô tả minh bạch chưa?
15. **Kiểm thử:** có test âm tính cho GET có side effect, retry POST/PATCH, lost update, stale cache, quyền sửa/xóa và phương thức không cho phép?

### Một bảng phản biện nhanh

| Phát biểu | Đánh giá |
|---|---|
| “GET được server cài để hủy đơn, nên trong API của tôi GET là unsafe.” | **Sai với HTTP semantics**: đó là handler GET vi phạm safety |
| “POST lúc nào cũng tạo resource.” | **Sai**: POST yêu cầu xử lý nội dung theo resource |
| “PUT chỉ update; tạo mới phải dùng POST.” | **Sai**: PUT có thể tạo tại target URI nếu được phép |
| “PATCH chỉ cần JSON object với vài field.” | **Sai**: phải có patch document format và semantics rõ ràng |
| “DELETE 204 chứng minh mọi bản backup bị xóa.” | **Sai**: HTTP không quy định xóa vật lý |
| “Allow liệt kê PATCH nên ai cũng có quyền gọi PATCH.” | **Sai**: capability khác authorization |
| “Tôi trả 200 cho GET ghi dữ liệu nên HTTP vẫn hợp lệ.” | **Sai**: status không sửa sai ngữ nghĩa method |
| “POST bị timeout nghĩa là chưa có đơn nào được tạo.” | **Sai**: kết quả có thể đã commit |
| “PUT idempotent nên không cần If-Match.” | **Sai**: idempotency không bảo vệ khỏi lost update |
| “HEAD không có body nên handler có thể chạy lệnh duyệt hồ sơ.” | **Sai**: HEAD vẫn safe |
| “OPTIONS preflight được cache nên OPTIONS response HTTP bình thường cacheable.” | **Sai**: CORS preflight cache là cơ chế riêng |
| “API không dùng Spring thì không thể tuân thủ REST/HTTP semantics.” | **Sai**: framework là lựa chọn implementation |
| “Client có thể gửi PATCH với Content-Type tùy ý.” | **Sai**: media type xác định cách hiểu patch document |
| “HTTP/2 :method=PUT có nghĩa khác HTTP/1.1 PUT.” | **Sai**: phương thức giữ ngữ nghĩa xuyên phiên bản HTTP |

## 24. Tình huống tự kiểm tra

**Tình huống 1.** Ứng dụng ghi log và cập nhật metrics mỗi khi nhận `GET /products/42`. GET có mất tính safe không?

*Đáp án:* Không. Tác dụng phụ vận hành không phải thay đổi trạng thái nghiệp vụ mà client yêu cầu. GET vẫn mang ngữ nghĩa đọc.

**Tình huống 2.** `GET /payments/42/capture` thực sự trừ tiền, nhưng server trả `200`. Có đúng HTTP semantics không?

*Đáp án:* Không. Handler thực hiện tác động ghi sau GET, vi phạm safety. Chọn method unsafe/hợp đồng nghiệp vụ phù hợp, bảo vệ quyền và chống CSRF.

**Tình huống 3.** `POST /search` chỉ tìm kiếm trong database. Có phải HTTP chính thức xếp POST thành safe vì implementation chỉ đọc?

*Đáp án:* Không. POST không safe/idempotent mặc định ở tầng method; một endpoint cụ thể có thể chỉ đọc nhưng không đổi nghĩa chuẩn.

**Tình huống 4.** `PUT /documents/my-guide` tạo resource mới và trả `201`. PUT có vi phạm vì không phải SQL UPDATE?

*Đáp án:* Không. PUT có thể tạo resource tại URI đích. HTTP không ánh xạ cứng vào SQL UPDATE.

**Tình huống 5.** Một PUT tăng counter 1 đơn vị mỗi lượt, request lặp tăng 2. Điều gì sai?

*Đáp án:* PUT được định nghĩa idempotent; triển khai dạng lệnh cộng dồn không phù hợp. Nên dùng PUT để đặt giá trị hoặc POST một lệnh increment với cơ chế chống trùng nếu cần.

**Tình huống 6.** JSON Patch có ba thao tác, thao tác cuối thất bại nhưng server vẫn giữ hai thay đổi đầu. Có hợp chuẩn không?

*Đáp án:* Không. PATCH phải được áp dụng nguyên tử theo RFC 5789; không để lại thay đổi từng phần.

**Tình huống 7.** `DELETE /documents/42` thành công và trả `204`. Có thể kết luận mọi backup đã được tiêu hủy không?

*Đáp án:* Không. DELETE gỡ quan hệ resource đích với chức năng hiện tại; retention/soft delete/hard delete do hợp đồng và hệ thống quy định.

**Tình huống 8.** Server trả `Allow: GET, HEAD, PATCH`, nhưng user không đủ quyền nhận `403` khi PATCH. Có mâu thuẫn không?

*Đáp án:* Không. Allow nói resource hỗ trợ method, không cấp quyền gọi method ấy.

**Tình huống 9.** Client gửi PATCH với `Content-Type: application/json-patch+json` nhưng body là object Merge Patch. Server có phải tự hiểu không?

*Đáp án:* Không. JSON Patch yêu cầu patch document theo RFC 6902; server có thể từ chối cú pháp/kiểu body không hợp lệ. Media type và nội dung phải khớp.

**Tình huống 10.** Một DELETE lần đầu trả `204`, lần sau `404`. Có mất idempotency?

*Đáp án:* Không. Idempotency nói về tác động được yêu cầu, không bắt buộc response status giống nhau.

**Tình huống 11.** Client timeout sau POST tạo đơn. Có nên retry cùng POST ngay để “đảm bảo đơn được tạo”?

*Đáp án:* Không nếu chưa có cơ chế idempotency/đối soát. POST có thể đã commit và retry tạo đơn trùng.

**Tình huống 12.** Client nhận `202 Accepted` khi gửi POST tạo báo cáo. Có thể báo báo cáo đã được tạo xong không?

*Đáp án:* Không. `202` chỉ cho biết request đã được nhận để xử lý; cần theo dõi job theo hợp đồng.

**Tình huống 13.** `GET /orders/42` qua HTTP/3 có khác ngữ nghĩa GET qua HTTP/1.1 không?

*Đáp án:* Không. Phiên bản thay đổi framing/vận chuyển, không thay ý nghĩa method.

**Tình huống 14.** Java framework có `@GetMapping("/orders/{id}/cancel")` và server thật sự hủy đơn. Chỉ sửa tên method Java thành `cancelSafe` có giải quyết được không?

*Đáp án:* Không. Cần thay **hợp đồng HTTP trên wire và logic server** để request safe không thực hiện lệnh ghi.

**Tình huống 15.** Một API dùng POST có header `X-HTTP-Method-Override: DELETE`. Proxy nhìn thấy method nào trên wire?

*Đáp án:* POST. Middleware ứng dụng có thể diễn giải thành DELETE theo thỏa thuận riêng, nhưng cache/proxy không tự mặc định đó là DELETE chuẩn.

**Tình huống 16.** `PUT` có `If-Match: "v7"` nhận `412` sau timeout ở lần đầu. Có thể chắc chắn lần đầu thất bại không?

*Đáp án:* Không. Lần đầu có thể đã commit và đổi ETag; client cần GET/đối soát, không bỏ điều kiện để ghi đè.

**Tình huống 17.** CDN trả bản GET cũ sau khi client PUT trực tiếp vào origin. PUT có trở thành non-idempotent?

*Đáp án:* Không. Đây có thể là vấn đề invalidation của cache không quan sát request ghi, khác thuộc tính method.

**Tình huống 18.** OPTIONS preflight thành công nhưng PATCH thật trả `401`. Có phải preflight đã phê duyệt quyền sửa?

*Đáp án:* Không. Preflight là kiểm tra chính sách cross-origin, còn request thật cần authentication/authorization và validation.

**Tình huống 19.** `POST /orders` trả `201 Created` với `Location: /orders/123`. Có thể kết luận `Content-Location: /orders/123` chắc chắn cũng hiện diện không?

*Đáp án:* Không. Location và Content-Location là hai header khác nhau; Content-Location không tự được suy ra từ Location.

**Tình huống 20.** Server triển khai soft delete khi nhận DELETE. Có phải phương thức đã bị “đổi nghĩa” so với RFC?

*Đáp án:* Không nhất thiết. Nếu tài nguyên tại URI không còn chức năng hiện tại theo yêu cầu, soft delete có thể là một implementation hợp lệ; cần công bố chính sách lưu trữ/khôi phục.

## 25. Ghi nhớ để áp dụng

**HTTP method định nghĩa ý định ở tầng giao thức; ứng dụng định nghĩa tài nguyên, ràng buộc nghiệp vụ và cách thực thi.** Một URI, JSON body hoặc annotation Java không tự sửa được method semantics. **GET/HEAD/OPTIONS/TRACE** là safe; **GET/HEAD/OPTIONS/TRACE/PUT/DELETE** là idempotent; POST/PATCH không mặc định idempotent. Cacheability là thuộc tính khác, phụ thuộc method, status, headers và điều kiện lưu/tái sử dụng.

Các ví dụ phải đọc đúng:

- **POST không chỉ để tạo mới**: nó yêu cầu resource đích xử lý content theo hợp đồng.
- **PUT không chỉ để update**: nó có thể tạo hoặc thay thế trạng thái tại URI đích và phải giữ tính lũy đẳng của ý định.
- **PATCH không có nghĩa mọi JSON tự merge**: phải xác định patch document và bảo đảm atomicity.
- **DELETE không hứa xóa vật lý**: nó yêu cầu gỡ quan hệ resource đích với chức năng hiện tại.
- **OPTIONS/TRACE/CONNECT không phải CRUD**: chúng phục vụ khả năng giao tiếp, chẩn đoán thông điệp hoặc tunnel.
- **Status code không chứng minh implementation**: `200` không chữa GET có tác dụng ghi, `202` không xác nhận job hoàn tất, `204` không chứng minh xóa backup.

Khi thiết kế và chẩn đoán API, hãy tách **điều chuẩn bảo đảm**, **điều hợp đồng ứng dụng cam kết** và **điều code/hạ tầng thật sự làm**. Đọc hành trình request-response đầy đủ qua URL, method, headers, body, status, redirect, cache, content negotiation và lỗi kết nối. Việc tuân thủ HTTP semantics cho phép browser, proxy, crawler, cache và client retry đưa ra quyết định đúng, trong khi implementation vẫn linh hoạt về database, framework, queue và nghiệp vụ.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics, mục 9 Method Definitions and Properties](https://www.rfc-editor.org/rfc/rfc9110.html#section-9): ý nghĩa các method và thuộc tính safe/idempotent/cacheable.
- [RFC 9110 — mục 9.2.1 Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): read-only intent và trách nhiệm không đặt hành động ghi sau method safe.
- [RFC 9110 — mục 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): hiệu ứng được yêu cầu khi lặp request.
- [RFC 9110 — mục 9.3.3 POST](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3), [9.3.4 PUT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4), [9.3.5 DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5): ngữ nghĩa POST/PUT/DELETE.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): tập thay đổi và định dạng.
- [RFC 9110 — mục 13 Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13): ETag, If-Match, If-None-Match và 412.
- [RFC 9110 — mục 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): kết quả HTTP không đồng nhất với chi tiết database/business.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache semantics và invalidation với unsafe method.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): giữ nguyên method semantics qua các phiên bản giao thức.
- [Fetch Standard — CORS and forbidden methods](https://fetch.spec.whatwg.org/): CORS preflight và hạn chế request method trong browser.
