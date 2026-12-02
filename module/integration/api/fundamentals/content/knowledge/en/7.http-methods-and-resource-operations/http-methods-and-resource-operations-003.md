# POST để tạo tài nguyên và khởi tạo thao tác xử lý

## 1. POST không chỉ có nghĩa là “tạo bản ghi”

Trong tích hợp hệ thống, có hai yêu cầu rất phổ biến:

- Hệ thống bán hàng gửi dữ liệu để **tạo một đơn hàng** mới.
- Hệ thống báo cáo gửi tham số để **bắt đầu một công việc xuất dữ liệu** có thể kéo dài nhiều phút.

Cả hai đều có thể sử dụng **HTTP POST**, nhưng thời điểm được coi là thành công, tài nguyên được tạo, body phản hồi và cách client xử lý lỗi rất khác nhau.

Ví dụ thứ nhất:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: sale-20261127-001

{
  "externalOrderId": "partner-a-001",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

Ví dụ thứ hai:

~~~http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-20261127-001

{
  "createdFrom": "2026-11-01T00:00:00Z",
  "createdTo": "2026-11-27T00:00:00Z"
}
~~~

Cả hai request đều là POST. Nhưng request đầu muốn có **tài nguyên đơn hàng**, còn request sau muốn có **một thao tác xử lý** với vòng đời riêng. Nếu API chỉ nói “dùng POST và trả 200 khi thành công”, bên gọi không thể biết nên lưu ID nào, kiểm tra tiến độ ở đâu hoặc thử lại thế nào sau timeout.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**. Để dùng POST đúng, hợp đồng phải nêu rõ ngữ nghĩa tác động lên tài nguyên, request/response, HTTP status, lỗi, bảo mật, độ tin cậy, giới hạn tải và khả năng tương thích.

**Kết quả học tập:** Sau bài này, người học có thể thiết kế và đọc hợp đồng POST để tạo tài nguyên hoặc khởi tạo công việc, phân biệt 201/202/200/204/303, lựa chọn giữa POST và PUT/PATCH, xử lý retry chống trùng, và kiểm thử các ranh giới lỗi trong tích hợp.

## 2. Ngữ nghĩa HTTP của POST

Theo ngữ nghĩa HTTP, **POST yêu cầu tài nguyên đích xử lý biểu diễn được gửi kèm theo quy tắc riêng của tài nguyên đó**. Điều quan trọng là chữ **“xử lý”**: HTTP không buộc POST chỉ được dùng để chèn một dòng vào cơ sở dữ liệu.

Các cách dùng POST thường gặp:

1. **Tạo tài nguyên mới** trong một collection: POST vào **/orders** để tạo một đơn.
2. **Gửi nội dung để xử lý**: POST vào **/calculations** để tính một kết quả theo yêu cầu nghiệp vụ.
3. **Khởi tạo một công việc dài hạn**: POST vào **/exports** để tạo job xuất dữ liệu.
4. **Gửi sự kiện, lệnh hoặc dữ liệu nhập lô**: POST vào **/ingestions** hoặc **/imports**.
5. **Thực hiện một thao tác không ánh xạ tự nhiên thành thay thế một tài nguyên**: ví dụ **POST /orders/{id}/confirm**, khi API đã chọn mô hình thao tác.

HTTP method POST cho biết một **ý định xử lý**; hợp đồng API mới quyết định cụ thể xử lý gì.

### 2.1. POST có an toàn và idempotent không?

**Safe method** nghĩa là client không yêu cầu thay đổi trạng thái do hành động của mình; **idempotent method** nghĩa là việc lặp lại cùng một yêu cầu nhiều lần có **hiệu ứng dự kiến** giống như một lần, xét theo semantics phương thức.

Theo mặc định của HTTP:

| Phương thức | Safe? | Idempotent theo semantics HTTP? | Trực giác sử dụng |
| --- | --- | --- | --- |
| **GET** | Có | Có | Đọc biểu diễn tài nguyên |
| **HEAD** | Có | Có | Đọc metadata tương tự GET mà không có body |
| **POST** | Không | **Không mặc định** | Yêu cầu tài nguyên đích xử lý nội dung |
| **PUT** | Không | Có | Tạo/thay thế trạng thái tài nguyên tại URI đã biết |
| **PATCH** | Không | Không mặc định | Áp dụng thay đổi một phần |
| **DELETE** | Không | Có | Yêu cầu xóa liên kết tài nguyên đích |

**Idempotent không đồng nghĩa với không có bất kỳ tác dụng phụ nào.** Ví dụ, server có thể ghi access log hoặc thống kê cho mỗi GET/PUT; những tác dụng phụ phụ trợ đó không làm thay đổi semantics idempotent của yêu cầu lên tài nguyên theo cách HTTP mô tả.

Một endpoint POST **có thể được thiết kế idempotent ở mức ứng dụng** bằng khóa nghiệp vụ và cơ chế chống trùng, nhưng không được kết luận mọi POST đều có tính chất này. Đặc biệt, **không tự động retry POST chỉ vì client không nhìn thấy response thành công**.

### 2.2. Địa chỉ trong POST là tài nguyên đích nhận yêu cầu

Với:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"externalOrderId":"partner-a-001"}
~~~

URI đích là **/v1/orders**, tức collection nhận yêu cầu. Một tài nguyên mới, nếu được tạo, có thể ở **/v1/orders/ord_42**.

Không nên mặc định **đường dẫn POST sẽ chính là đường dẫn tài nguyên mới**. Tài nguyên đích xử lý POST và tài nguyên kết quả có thể là hai địa chỉ khác nhau.

## 3. Tư duy theo tài nguyên: collection, item và operation

Một mô hình rõ ràng cho hệ thống đặt hàng:

~~~text
/v1/orders                       Collection đơn hàng
/v1/orders/ord_42                Một đơn hàng cụ thể
/v1/order-exports                Collection yêu cầu xuất dữ liệu
/v1/order-exports/job_42         Một job xuất dữ liệu
/v1/order-exports/job_42/result  Kết quả xuất khi job hoàn tất (ví dụ)
~~~

| URL | Ý nghĩa tài nguyên | Request điển hình |
| --- | --- | --- |
| **POST /v1/orders** | Collection nhận dữ liệu để tạo đơn | Tạo một đơn, server cấp ID |
| **GET /v1/orders/ord_42** | Biểu diễn trạng thái một đơn | Tra cứu đơn đã tạo |
| **PUT /v1/orders/ord_42** | Một tài nguyên có URI đã biết | Tạo/thay thế theo hợp đồng PUT |
| **PATCH /v1/orders/ord_42** | Một tài nguyên có URI đã biết | Sửa một phần |
| **POST /v1/order-exports** | Collection nhận lệnh tạo job xuất | Tạo job và đưa vào xử lý |
| **GET /v1/order-exports/job_42** | Biểu diễn job | Theo dõi tiến độ và kết quả |
| **GET /v1/order-exports/job_42/result** | Tài nguyên kết quả (nếu dùng) | Tải hoặc lấy vị trí tệp kết quả |

**Operation cũng có thể được mô hình hóa như một tài nguyên.** Ví dụ **job_42** là đối tượng có ID, trạng thái, thời điểm tạo và kết quả. Điều này giúp client có một địa chỉ ổn định để tra cứu sau timeout hoặc mất kết nối, thay vì trông chờ một HTTP response đồng bộ kéo dài.

Không cần tạo “job resource” cho mọi POST. Một thao tác nhanh, được hoàn tất trước khi trả lời, có thể trả kết quả trực tiếp. Hãy chọn mô hình theo nhu cầu tích hợp và ranh giới hoàn tất được cam kết.

## 4. Tạo tài nguyên đồng bộ bằng POST và 201 Created

### 4.1. Request tạo đơn

Giả sử client gửi:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: partner-a-001

{
  "externalOrderId": "partner-a-001",
  "customerId": "cus_42",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

**Các quyết định hợp đồng cần xác nhận:**

- **externalOrderId** là khóa nghiệp vụ phía đối tác, có phải duy nhất trong phạm vi tenant không?
- **customerId** có được phép tham chiếu khách hàng thuộc tenant hiện tại không?
- **quantity** tối thiểu là 1, có giới hạn tối đa không?
- **Idempotency-Key** có bắt buộc, lưu bao lâu, ràng buộc với payload như thế nào?
- Đơn đã được xem là “tạo thành công” tại thời điểm nào: DB commit, giữ hàng thành công hay cả phát sự kiện?
- Khi điều kiện tạo đơn không đáp ứng, trả HTTP status và mã lỗi nghiệp vụ nào?

Trong ví dụ, **orderId** do server cấp. Client không cần dự đoán ID tiếp theo.

### 4.2. Response khi tạo thành công

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json
ETag: "order-v1"

{
  "id": "ord_42",
  "externalOrderId": "partner-a-001",
  "status": "CREATED",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

**201 Created** thông báo request đã được thực hiện và dẫn tới việc tạo một hoặc nhiều tài nguyên mới. **Location** xác định tài nguyên được tạo chính theo hợp đồng nếu header hiện diện. Trong ví dụ này, **/v1/orders/ord_42** là URL tương đối, được diễn giải tương ứng với URI yêu cầu.

Một số điểm cần nhớ:

- **Location** giúp client biết URI của tài nguyên mới. Nó **khác** với **Content-Location**, vốn mô tả URI liên quan đến biểu diễn trong payload theo semantics HTTP; không dùng thay thế tùy tiện.
- Body có thể cung cấp **biểu diễn đơn hàng vừa tạo**, giúp client tránh GET bổ sung. Không phải mọi response 201 đều bắt buộc mang cùng loại body; phải ghi trong hợp đồng.
- **ETag** trong ví dụ là validator tài nguyên, có thể dùng cho **If-Match** khi cập nhật sau này. Không được suy ra ETag chính là số phiên bản có thể tự tăng.
- Response **201** không tự đảm bảo một hệ thống thứ ba đã đồng bộ nếu hợp đồng chỉ cam kết lưu đơn ở API. Cần công bố ranh giới thành công.

### 4.3. Có thể trả 201 mà không có body?

Có thể. Ví dụ:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Length: 0

~~~

Khi đó client có thể dùng **Location** để thực hiện GET, nếu API cho phép. Tuy nhiên, lựa chọn “có body hay không” phải nhất quán và mô tả rõ, vì SDK đã sinh từ OpenAPI có thể kỳ vọng một schema response cụ thể.

Nếu client cần nhận ID ngay sau POST, chỉ trả một header Location mà SDK không đọc hoặc proxy không chuyển tiếp có thể làm tích hợp bất tiện. Cần cân nhắc khả năng tương tác của các bên.

## 5. Không phải mọi POST thành công đều trả 201

Status phản hồi phải phản ánh **điều thực sự đã diễn ra** và semantics endpoint.

| HTTP status | Cách sử dụng POST thường phù hợp | Ví dụ |
| --- | --- | --- |
| **201 Created** | Request đã thực hiện và tạo tài nguyên | Tạo đơn mới, Location trỏ đến đơn |
| **200 OK** | POST được xử lý thành công, trả kết quả hoặc biểu diễn | Gửi đầu vào để tính báo giá, trả kết quả ngay |
| **204 No Content** | POST xử lý thành công, không cần body trong response | Thao tác xử lý xong và không trả biểu diễn; phải phù hợp hợp đồng |
| **202 Accepted** | Request đã được chấp nhận để xử lý; chưa hoàn tất | Khởi tạo job xuất báo cáo |
| **303 See Other** | Chỉ dẫn client đọc kết quả ở tài nguyên khác bằng GET | Sau POST, chuyển tới trang/tài nguyên kết quả |

### 5.1. 200 OK: xử lý đồng bộ và trả kết quả

Ví dụ endpoint nghiệp vụ tính báo giá không tạo một tài nguyên lâu dài:

~~~http
POST /v1/quotes:calculate HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "currency": "VND",
  "amountMinorUnits": "250000",
  "validForSeconds": 300
}
~~~

Đây là một mẫu **thao tác xử lý**. Nó không nhất thiết tạo tài nguyên **/v1/quotes/{id}**. Không nên trả 201 nếu không có tài nguyên mới theo semantics được công bố.

### 5.2. 204 No Content: thành công mà không trả biểu diễn

~~~http
HTTP/1.1 204 No Content

~~~

Không gửi body cho status **204**. Nếu một endpoint POST cần trả orderId/jobId để client tra cứu, dùng 204 sẽ khiến client thiếu thông tin trừ khi hợp đồng đã có cách nhận diện kết quả khác.

### 5.3. 303 See Other: chuyển tới tài nguyên kết quả

~~~http
HTTP/1.1 303 See Other
Location: /v1/orders/ord_42

~~~

Sau khi nhận **303**, client có thể thực hiện **GET** đến URI được cung cấp để xem kết quả. Đây là cách triển khai hữu ích trong một số luồng tránh gửi lại biểu mẫu (Post/Redirect/Get) hoặc chỉ tới representation ở tài nguyên khác.

**303 không đồng nghĩa 201**: 201 trực tiếp nói request đã tạo tài nguyên; 303 điều hướng việc lấy representation. Khi sử dụng tự động theo redirect, cần biết hành vi HTTP client, token và chính sách bảo mật đối với Location.

## 6. Khởi tạo công việc bất đồng bộ bằng POST và 202 Accepted

Một thao tác có thể mất hàng chục giây hoặc nhiều phút: xuất báo cáo, nhập tệp lớn, tạo bản tổng hợp, gửi một lô thanh toán, đồng bộ hàng trăm nghìn bản ghi. Giữ kết nối HTTP mở đến khi hoàn tất có thể gây timeout ở proxy, giữ tài nguyên và tăng rủi ro mất response.

**Mẫu bất đồng bộ** tách bước **tiếp nhận công việc** khỏi **xử lý hoàn tất**.

### 6.1. Yêu cầu khởi tạo

~~~http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-partner-a-001

{
  "createdFrom": "2026-11-01T00:00:00Z",
  "createdTo": "2026-11-27T00:00:00Z",
  "format": "csv"
}
~~~

Trong ví dụ này, server cần xác thực người gọi có quyền xuất các đơn tương ứng, kiểm tra phạm vi ngày, định dạng, quota và số job đang chạy.

### 6.2. Phản hồi tiếp nhận

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-exports/job_42
Content-Type: application/json
Retry-After: 3

{
  "jobId": "job_42",
  "state": "queued",
  "statusUrl": "/v1/order-exports/job_42"
}
~~~

**202 Accepted có nghĩa request đã được chấp nhận để xử lý, nhưng việc xử lý có thể chưa hoàn tất và có thể cuối cùng không thành công.** HTTP không đưa ra một cơ chế mặc định để “gửi lại status cuối cùng” cho response 202 đã kết thúc.

Đây là **hợp đồng ví dụ**: hệ thống chọn **Location** và **statusUrl** làm địa chỉ tra cứu tiến độ, còn **Retry-After: 3** là gợi ý về khoảng chờ trước khi thực hiện truy vấn tiếp theo theo chính sách ứng dụng. Không nên coi các trường này là yêu cầu bắt buộc của mọi response 202; chúng cần được tài liệu hóa để client hiểu.

Để 202 đáng tin cậy, một **quyết định triển khai khuyến nghị** là **ghi nhận job/operation bền vững trước khi trả 202**. Nếu server chỉ để job trong bộ nhớ rồi chết ngay sau response, client có thể không tìm lại được yêu cầu dù đã được báo “accepted”. HTTP 202 tự nó không bảo đảm job được lưu bền vững; đó phải là cam kết ứng dụng.

### 6.3. Theo dõi trạng thái bằng GET

Client chờ theo chính sách polling rồi gửi:

~~~http
GET /v1/order-exports/job_42 HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

Response đang xử lý:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "running",
  "processedItems": 8400,
  "estimatedItems": 12000
}
~~~

Response hoàn tất:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "succeeded",
  "result": {
    "downloadUrl": "/v1/order-exports/job_42/result",
    "itemCount": 12000
  }
}
~~~

Response thất bại:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job_42",
  "state": "failed",
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "Nguồn dữ liệu tạm thời không sẵn sàng."
  }
}
~~~

**HTTP 200 trong GET job** chỉ nói việc đọc **biểu diễn tài nguyên job** thành công; trường **state: failed** mới diễn đạt job đã thất bại. Không nên đổi mọi job thất bại thành HTTP 500 khi client chỉ đang **đọc trạng thái** của một job tồn tại.

Tài nguyên kết quả **/result** có thể trả tệp, redirect tới kho lưu trữ hoặc cung cấp URL tải có thời hạn. Hợp đồng phải quy định quyền truy cập, thời hạn lưu, định dạng, checksum nếu cần, và hành vi khi tệp hết hạn.

### 6.4. Vòng đời job

~~~mermaid
stateDiagram-v2
    [*] --> queued: POST đã được tiếp nhận
    queued --> running: Worker nhận việc
    running --> succeeded: Xử lý xong
    running --> failed: Lỗi cuối cùng
    queued --> cancelled: Hủy trước xử lý
    running --> cancelling: Yêu cầu hủy
    cancelling --> cancelled: Hủy thành công
    cancelling --> succeeded: Đã qua điểm không thể hủy
    cancelling --> failed: Hủy/xử lý thất bại
~~~

**Tên trạng thái chỉ là ví dụ.** Một hệ thống nhập lô có thể cần **partial_success**, **awaiting_external_system**, **reconciling** hoặc **expired**. Mỗi trạng thái phải có ngữ nghĩa và các chuyển tiếp được phép.

Điểm quan trọng là phân biệt:

- **Đã nhận request** với **đã bắt đầu công việc**.
- **Đã chấp nhận (202)** với **đã hoàn tất (succeeded)**.
- **Đang yêu cầu hủy** với **đã thực sự hủy**.
- **Job đã thất bại** với **không có tác dụng phụ nào xảy ra**.

Nếu worker đã gửi dữ liệu sang downstream rồi nhận timeout, trạng thái job có thể cần **reconciling** thay vì vội gán **failed/no side effects**.

## 7. Hai hành trình POST đặt cạnh nhau

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Order API
    participant D as Database
    C->>A: POST /v1/orders
    A->>D: Ghi đơn
    D-->>A: Commit OK
    A-->>C: 201 Created + Location
    C->>A: GET /v1/orders/ord_42
    A-->>C: 200 + tài nguyên
~~~

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Export API
    participant Q as Job store / Queue
    participant W as Worker
    C->>A: POST /v1/order-exports
    A->>Q: Ghi job bền vững
    Q-->>A: Commit OK
    A-->>C: 202 Accepted + jobId
    W->>Q: Nhận job
    W->>W: Xử lý
    W->>Q: Ghi trạng thái succeeded
    C->>A: GET /v1/order-exports/job_42
    A-->>C: 200 + state=succeeded
~~~

| Câu hỏi | Tạo đồng bộ | Xử lý bất đồng bộ |
| --- | --- | --- |
| Mốc thành công của POST | Tài nguyên đã được tạo theo hợp đồng | Yêu cầu đã được tiếp nhận theo hợp đồng |
| Status thường dùng | 201 | 202 |
| ID quan trọng | **resourceId** | **jobId/operationId** |
| Client nên làm gì tiếp? | Dùng hoặc GET tài nguyên | Poll/subscription để biết kết quả cuối |
| Nếu response bị mất | Tra cứu bằng khóa nghiệp vụ hoặc retry idempotent | Tra cứu theo operation key hoặc retry cùng idempotency key |
| Lỗi cuối cùng nằm ở đâu? | Có thể ngay trong response POST hoặc trạng thái tài nguyên | Thường có thể đọc ở tài nguyên job và cơ chế thông báo |
| Rủi ro lớn | Tạo tài nguyên trùng sau timeout | Tạo nhiều job, job mất, chạy trùng hoặc kết quả không được theo dõi |

Có thể thiết kế **POST /exports** để trả **201 Created** cho tài nguyên job mới ngay khi nó được tạo và xử lý về sau; đây cũng là một lựa chọn hợp lý nếu contract nói rõ **đối tượng vừa được tạo là job**, không phải báo cáo đã hoàn thành. **202** thường nhấn mạnh yêu cầu chưa hoàn tất. Hai lựa chọn này không phải chỉ khác cú pháp; điều quan trọng là **client hiểu chính xác điều gì đã hoàn thành và bước kế tiếp là gì**.

## 8. POST, PUT và PATCH: chọn theo ai quyết định URI và loại thay đổi

### 8.1. POST tạo tài nguyên khi server cấp URI

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"externalOrderId":"partner-a-001"}
~~~

Server có thể trả:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42

~~~

Đây là mẫu tự nhiên khi server quản lý cách tạo ID và URI của tài nguyên mới.

### 8.2. PUT khi client đã biết URI đích

~~~http
PUT /v1/customer-settings/cus_42 HTTP/1.1
Content-Type: application/json

{
  "notificationsEnabled": true,
  "locale": "vi-VN"
}
~~~

PUT yêu cầu tạo/thay thế trạng thái của tài nguyên **/v1/customer-settings/cus_42** bằng biểu diễn được cung cấp, theo semantics và các giới hạn của endpoint. Một PUT được xử lý thành công có thể trả **201** khi tạo tài nguyên chưa tồn tại hoặc **200/204** khi thay thế thành công, tùy lựa chọn hợp đồng.

PUT **idempotent theo semantics HTTP**: hai yêu cầu PUT giống hệt nhau có hiệu ứng dự kiến lên tài nguyên giống một yêu cầu. Nhưng nếu server có tác dụng phụ nghiệp vụ ngoài ý định của PUT, cần thiết kế để tránh phát hành trùng những thao tác không mong muốn.

### 8.3. PATCH để sửa một phần

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v1"

{"note":"Giao buổi sáng"}
~~~

PATCH áp dụng một tài liệu thay đổi lên tài nguyên đích. **Ngữ nghĩa cụ thể phụ thuộc media type**, như **application/merge-patch+json** hay **application/json-patch+json**. PATCH **không mặc định idempotent**, dù một loại thay đổi đặt giá trị cố định có thể cho hiệu ứng lặp lại tương tự.

### 8.4. Bảng quyết định

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Server cấp ID khi tạo đơn | **POST /orders** | Client không biết URI mới trước khi gọi |
| Client đặt trước URI và muốn tạo/thay thế trạng thái ở URI đó | **PUT /resources/{id}** | Target URI xác định tài nguyên được tạo/thay thế |
| Chỉ thay một số trường | **PATCH /resources/{id}** | Hợp đồng mô tả thay đổi một phần |
| Khởi tạo export/report job | **POST /exports** | Tạo thao tác/job để server thực hiện |
| Gửi dữ liệu tra cứu/tính toán phức tạp, không tạo resource bền vững | **POST /calculations** hoặc endpoint xử lý đã định nghĩa | Request yêu cầu xử lý payload |
| Đọc kết quả/trạng thái | **GET /resources/{id}** | Đọc không gây tác dụng phụ theo semantics |

Tránh sử dụng POST cho mọi việc chỉ vì “dễ gửi JSON”: một API có resource và method rõ ràng dễ dùng HTTP caching, điều kiện cập nhật, công cụ chẩn đoán và kiểm thử hợp đồng hơn.

## 9. POST không idempotent mặc định: bài toán retry khi response thất lạc

Giả sử caller gửi POST tạo đơn. Server đã commit **ord_42**, nhưng response **201** bị mất.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Order API
    participant DB as Database
    C->>A: POST /orders (lần 1)
    A->>DB: Insert ord_42
    DB-->>A: Commit OK
    A--xC: 201 Created (response thất lạc)
    Note over C: Timeout, outcome chưa biết
    C->>A: POST /orders (lần 2)
    Note over A: Nếu không chống trùng: tạo ord_43
~~~

Từ góc nhìn client, timeout có nghĩa **chưa biết kết quả**, không phải **chưa tạo tài nguyên**. Nếu gửi lại cùng nội dung mà server coi đó là một yêu cầu tạo mới, hệ thống có thể sinh hai đơn.

Đây là ranh giới độ tin cậy quan trọng trong tích hợp: **HTTP response đã nhận hay chưa** khác với **giao dịch nghiệp vụ đã commit hay chưa**.

### 9.1. Hai lớp chống trùng hữu ích

**Idempotency-Key:** client gửi một khóa ổn định cho cùng ý định nghiệp vụ:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: partner-a-20261127-001

{"externalOrderId":"partner-a-001"}
~~~

**Business key/unique constraint:** server coi cặp **(tenantId, externalOrderId)** là duy nhất, nếu hợp đồng tuyên bố một mã đơn ngoài chỉ được dùng một lần cho một đơn logic.

Hai cách có thể hỗ trợ nhau:

- Idempotency-Key giúp liên kết **nhiều HTTP attempts** với **một intent** và trả lại kết quả.
- Business key bảo vệ **tính duy nhất nghiệp vụ** ngay cả khi client cấu hình idempotency sai, hết TTL của key hoặc đi qua tuyến xử lý khác.
- Unique constraint trong DB chỉ có ích nếu cấu hình đúng phạm vi và nếu các hệ thống phụ thuộc cũng được xử lý an toàn.

### 9.2. Hợp đồng Idempotency-Key cần ghi những gì?

| Thành phần | Quy tắc ví dụ |
| --- | --- |
| **Phạm vi** | Một tenant + endpoint/loại thao tác |
| **Sinh khóa** | Client tạo một giá trị khó va chạm cho một intent |
| **Lặp lại cùng payload** | Gắn với cùng operation; trả kết quả đã ghi hoặc trạng thái hiện tại theo contract |
| **Lặp lại khác payload** | Từ chối, ví dụ 409 Conflict cùng mã lỗi ổn định |
| **Lặp lại khi request đầu đang chạy** | Không tạo intent thứ hai; trả trạng thái in-progress hoặc lỗi được tài liệu hóa |
| **Thời hạn giữ khóa** | Ví dụ 24 giờ, nhưng phải do hợp đồng quy định |
| **Sau thời hạn** | Client cần tra cứu theo business key/operationId hoặc cơ chế đối soát khác |
| **Độ bền** | Lưu key và trạng thái theo thiết kế chống crash/concurrency |
| **Phạm vi downstream** | Sử dụng operation ID ổn định khi gọi hệ thống có tác dụng phụ |

Con số **24 giờ** chỉ là ví dụ; không có TTL chung bắt buộc cho mọi API.

### 9.3. Xử lý đồng thời hai POST cùng khóa

Không đủ nếu server làm như sau:

~~~text
Request A: SELECT key K -> chưa thấy
Request B: SELECT key K -> chưa thấy
Request A: INSERT order ord_42
Request B: INSERT order ord_43
~~~

Cả hai request có thể đọc “chưa tồn tại” trước khi một request kịp ghi, dẫn đến trùng.

Cần dùng **ràng buộc duy nhất có tính nguyên tử, transaction, locking hoặc cơ chế tương đương**, lưu liên hệ giữa key và kết quả theo cách các request cạnh tranh không thể cùng thực hiện một intent. Với một thao tác liên quan nhiều hệ thống, còn phải bảo đảm các lệnh downstream có cơ chế nhận diện trùng và đối soát.

### 9.4. Retry có giới hạn

Khi server trả **429** hoặc **503** có **Retry-After**, client nên tôn trọng thông tin đó theo hợp đồng, kết hợp exponential backoff, jitter, giới hạn số lần thử và deadline tổng. Với POST có tác dụng phụ, chỉ retry khi **có quy tắc an toàn rõ ràng** như Idempotency-Key hoạt động đúng và đường tra cứu trạng thái.

Không đặt retry giống nhau ở SDK, gateway và worker mà không tính tổng số attempts: những tầng retry chồng lên nhau có thể khuếch đại tải khi backend đang chậm.

## 10. Ranh giới dữ liệu: đã nhận, đã chấp nhận, đã commit, đã hoàn tất

Đối với POST, các mốc có thể khác nhau:

~~~text
1. Gateway nhận bytes
2. API parse JSON
3. API xác thực và validate
4. API lưu operation/job hoặc dữ liệu nghiệp vụ
5. Hệ thống phụ thuộc đã xử lý
6. API xác định kết quả cuối
7. API gửi response
8. Client nhận và xử lý response
~~~

Bước 4, 5 và 6 có thể khác nhau tùy kiến trúc. Một API tạo đơn có thể ghi **pending** tại bước 4, gọi tồn kho ở bước 5 và chỉ cho trạng thái **confirmed** sau khi tất cả điều kiện cần được đáp ứng.

### 10.1. Không dùng 202 để che dấu lỗi đã biết

Nếu server đã xác định request không hợp lệ, không được phép hoặc không thể đáp ứng điều kiện nhận công việc, nên trả lỗi thích hợp thay vì ghi “202 Accepted” rồi âm thầm bỏ qua.

**202 không bảo đảm công việc sẽ thành công**, nhưng nó vẫn là một tuyên bố rằng yêu cầu **đã được chấp nhận để xử lý**. Hợp đồng cần xác định điều kiện tiếp nhận và trách nhiệm theo dõi kết quả.

### 10.2. Không dùng 201 khi chỉ mới xếp hàng để làm việc sau

Nếu POST /orders chỉ tạo một **job tạo đơn**, chưa tạo đơn hàng, response **201 Created** với **Location trỏ tới chính đơn hàng chưa tồn tại** sẽ gây hiểu nhầm. Có thể trả **202** với job status URL, hoặc trả **201** cho một tài nguyên job thật sự đã tạo nếu nói rõ đối tượng được tạo là job. Điều quan trọng là hợp đồng **không dùng cùng một từ “đã tạo” cho hai đối tượng khác nhau**.

### 10.3. Commit cục bộ và downstream không nhất thiết nguyên tử

Ví dụ API tạo đơn đồng thời gọi dịch vụ tồn kho:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant I as Inventory
    participant DB as Order DB
    C->>O: POST /orders
    O->>I: Reserve(stock)
    I->>I: Commit reservation
    I--xO: Response mất
    Note over O: Kết quả reserve chưa xác định
    O->>DB: Lưu trạng thái reconciling
    O-->>C: Kết quả tạm thời theo hợp đồng
~~~

Bị timeout khi gọi Inventory không chứng minh Inventory chưa giữ hàng. Nếu Order API vội gọi lại một reservation mới với ID khác, có thể giữ hàng hai lần. Cần dùng operationId ổn định, trạng thái trung gian, tra cứu downstream và **compensation** nếu phải hoàn tác ở mức nghiệp vụ.

**Compensation không phải rollback ACID xuyên dịch vụ.** Lệnh hủy đặt hàng hoặc giải phóng tồn kho cũng có thể timeout và cần được theo dõi.

## 11. Thiết kế trạng thái job như một phần hợp đồng

Một job có thể có schema:

~~~json
{
  "jobId": "job_42",
  "kind": "order_export",
  "state": "running",
  "createdAt": "2026-11-27T09:00:00Z",
  "updatedAt": "2026-11-27T09:01:15Z",
  "processedItems": 8400,
  "estimatedItems": 12000,
  "result": null,
  "error": null
}
~~~

**Các trường cần quyết định:**

- **jobId:** có duy nhất trong phạm vi nào? Có được đoán ngẫu nhiên từ ID khác không?
- **kind:** có cần phân biệt nhiều loại job trong cùng collection không?
- **state:** các giá trị hợp lệ, terminal states, chuyển tiếp và thời gian tối đa ở mỗi trạng thái.
- **progress:** số đếm có phải chính xác hay ước lượng? Có thể giảm/tăng lại khi retry không?
- **result:** xuất hiện từ lúc nào, URI/TTL và cách tải kết quả ra sao?
- **error:** máy đọc được mã lỗi nào, có thể retry job hoặc phải sửa input?
- **createdAt/updatedAt:** định dạng, timezone và độ chính xác.

**Không suy ra “90% đã xử lý” từ tỷ lệ processedItems/estimatedItems nếu estimatedItems có thể thay đổi**, trừ khi hợp đồng tuyên bố đây là tiến độ ổn định. Đối với công việc nhiều bước, phần trăm tiến độ có thể chỉ là ước lượng.

### 11.1. Polling có kiểm soát

Một client có thể:

1. POST khởi tạo và nhận **jobId**.
2. Chờ khoảng thời gian hợp lý theo hợp đồng, có thể tôn trọng Retry-After.
3. GET trạng thái job; nếu **queued/running/reconciling**, tiếp tục chờ.
4. Khi **succeeded**, đọc trường result và lấy dữ liệu từ tài nguyên kết quả.
5. Khi **failed/cancelled**, áp dụng cơ chế báo lỗi, sửa yêu cầu hoặc khởi tạo lại theo chính sách.
6. Dừng polling khi vượt **deadline tổng**, nhưng **không mặc định job đã hủy**; phải có API hủy riêng nếu nghiệp vụ yêu cầu.

Polling quá nhanh có thể làm tăng tải của endpoint status. Nên quy định hạn mức polling, rate limit và cách tránh nhiều client đồng loạt hỏi cùng thời điểm.

### 11.2. Webhook/callback: phản hồi bất đồng bộ qua kênh khác

Nếu hệ thống cung cấp webhook thông báo job hoàn tất, bên nhận cần xác minh chữ ký hoặc chứng thực theo hợp đồng, chống replay, xử lý sự kiện đến trễ/trùng và đối chiếu job ID. Webhook có thể đến trước/sau một lần poll; client nên xem trạng thái job bền vững là nguồn sự thật theo kiến trúc được công bố.

**Webhook không tự loại bỏ nhu cầu tra cứu trạng thái**. Nếu sự kiện bị mất hoặc endpoint callback không sẵn sàng, client vẫn cần đường phục hồi.

### 11.3. Hủy job là một thao tác riêng

Một thiết kế có thể hỗ trợ **POST /v1/order-exports/job_42/cancel** khi lệnh hủy có ngữ nghĩa nghiệp vụ (hoặc một cách biểu diễn thao tác khác đã được công bố). Nhưng yêu cầu hủy không đồng nghĩa job lập tức bị hủy: worker có thể đã tạo tệp hoặc vượt điểm không thể quay lại.

Hợp đồng phải mô tả:

- Ai có quyền yêu cầu hủy?
- Trạng thái nào cho phép hủy?
- Response xác nhận **đã nhận yêu cầu hủy** hay **đã hủy thực tế**?
- Nếu đã hoàn tất trước lúc hủy, trả kết quả gì?
- Phải dọn tài nguyên tạm, xóa tệp hoặc bù tác dụng phụ như thế nào?

## 12. Phân loại lỗi cho POST

Khi POST thất bại, trả lỗi nên giúp client biết **sửa đầu vào**, **đối soát**, **chờ**, hay **retry an toàn**.

| Trường hợp | HTTP status thường phù hợp | Hành động client |
| --- | --- | --- |
| JSON lỗi cú pháp hoặc request không hợp lệ | **400 Bad Request** | Sửa cấu trúc; không retry nguyên dạng |
| Thiếu hoặc sai chứng thực | **401 Unauthorized** | Cung cấp chứng thực hợp lệ |
| Không có quyền trên tenant/tài nguyên | **403 Forbidden** | Không thử né quyền bằng ID khác |
| Media type không được hỗ trợ | **415 Unsupported Media Type** | Sửa Content-Type/content encoding |
| Dữ liệu hợp lệ về cú pháp nhưng sai quy tắc nghiệp vụ | **422 Unprocessable Content** hoặc 400 theo contract | Sửa trường không hợp lệ |
| Khóa nghiệp vụ đã dùng cho một tài nguyên khác | **409 Conflict** | Tra cứu tài nguyên hiện có; xử lý xung đột |
| Cùng idempotency key nhưng payload khác | **409 Conflict** hoặc lỗi được tài liệu hóa | Không tạo key mới để né xung đột |
| Header điều kiện không thỏa | **412 Precondition Failed** | Đọc lại trạng thái/validator |
| Body vượt giới hạn | **413 Content Too Large** | Giảm body hoặc dùng batch/upload theo contract |
| Quá nhiều request hoặc job | **429 Too Many Requests** | Backoff và tôn trọng Retry-After nếu có |
| Tạm thời quá tải/không sẵn sàng | **503 Service Unavailable** | Retry có kiểm soát, có thể tra cứu trạng thái trước |
| Gateway không nhận upstream kịp thời | **504 Gateway Timeout** | Outcome có thể chưa rõ; tra cứu trước retry |
| Lỗi máy chủ không mong đợi | **500 Internal Server Error** | Không suy ra chắc chắn chưa commit |

Các mã trên là cách lựa chọn phổ biến, **không phải một bảng ánh xạ bắt buộc cho mọi nghiệp vụ**. Những lỗi tương ứng phải được công bố trong OpenAPI và có body ổn định khi thích hợp.

### 12.1. Lỗi có cấu trúc giúp client xử lý an toàn

Ví dụ xung đột khóa:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Đơn hàng đã tồn tại",
  "status": 409,
  "code": "EXTERNAL_ORDER_ID_ALREADY_EXISTS",
  "detail": "externalOrderId đã được dùng cho một đơn khác."
}
~~~

Trường **code** là phần mở rộng trong hợp đồng ví dụ theo kiểu **Problem Details**, không phải trường bắt buộc. Client nên xử lý theo **HTTP status + mã lỗi ổn định**, không parse nội dung tiếng Việt trong **detail** để quyết định logic retry.

### 12.2. Retry-After và hạn mức

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429
}
~~~

Client có thể chờ tối thiểu khoảng 5 giây theo hướng dẫn rồi thử lại **nếu retry an toàn**, nhưng Retry-After **không bảo đảm** lần gọi sau thành công. Hạn mức có thể được áp dụng theo tenant, API key hoặc loại endpoint; hợp đồng phải nói rõ.

## 13. JSON body: có trường, thiếu trường, null, rỗng và dữ liệu lớn

POST thường mang JSON, nhưng JSON không tự mang toàn bộ ngữ nghĩa nghiệp vụ.

~~~json
{
  "externalOrderId": "partner-a-001",
  "customerId": "cus_42",
  "note": "",
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
~~~

Điều cần định nghĩa:

- **Không có note** khác gì **"note": null** hoặc **"note": ""**?
- **items: []** có hợp lệ hay đơn phải có ít nhất một dòng?
- **quantity: 0** nghĩa là dữ liệu sai hay một trường hợp nghiệp vụ cho phép?
- **externalOrderId** có thể có số 0 đầu hoặc chữ không? Nếu là ID, không tự ép sang Number.
- **customerId** có quyền truy cập và thuộc tenant nào?
- Có giới hạn số item, số ký tự note và số byte body không?

**Không dùng giá trị falsy của ngôn ngữ lập trình để đoán “trường không tồn tại”.** Số 0, false, chuỗi rỗng và không có trường là các trạng thái khác nhau. JSON Schema/OpenAPI có thể mô tả kiểu và một phần ràng buộc; ngữ nghĩa nghiệp vụ vẫn phải được ghi rõ.

### 13.1. Kích thước request và giới hạn batch

Một request có 1.000 đơn nhỏ có thể vẫn ít byte hơn request 10 đơn chứa mô tả và mảng lớn. Vì vậy, nếu API hỗ trợ batch, nên có đồng thời:

- Số phần tử tối đa.
- Kích thước body tối đa tính bằng **byte** (cần công bố đo trước hay sau giải nén).
- Giới hạn độ dài trường và độ sâu cấu trúc nếu cần.
- Quy tắc **atomic all-or-nothing** hay **partial success**.
- Cách trả kết quả từng item và cách retry an toàn chỉ các item lỗi.

Nếu trả **207 Multi-Status** hoặc kết quả per-item, đây là lựa chọn thiết kế cần giải thích rõ; không mặc định mọi batch POST đều dùng cùng một status. Đối với job import bất đồng bộ, trạng thái từng item thường cần được tra cứu sau xử lý.

## 14. Bảo mật trong POST có tác dụng phụ

POST có thể tạo dữ liệu, trừ tiền, đổi trạng thái hoặc khởi tạo tác vụ tài nguyên lớn. Vì vậy cần nhìn từ nhiều lớp bảo vệ.

### 14.1. Xác thực không thay thế phân quyền

**Authorization** hoặc token hợp lệ không đồng nghĩa được tạo đơn cho **mọi customerId/tenantId**. Server phải kiểm tra quyền với từng tài nguyên liên quan và không tin hoàn toàn các trường **createdBy**, **tenantId**, **isAdmin**, **price** do client tự gửi.

Ví dụ:

~~~json
{
  "customerId": "cus_42",
  "tenantId": "tenant_other",
  "status": "PAID",
  "createdBy": "system"
}
~~~

Nếu client không có quyền đặt trạng thái **PAID** hoặc chỉ được tạo đơn trong tenant hiện tại, API phải từ chối hoặc chỉ lấy các trường server quản lý từ nguồn tin cậy theo hợp đồng. Đây là vấn đề **mass assignment / over-posting** rất dễ bị che giấu trong các framework ánh xạ JSON trực tiếp vào entity DB.

### 14.2. CSRF, replay và khóa idempotency

Với ứng dụng trình duyệt dùng cookie làm chứng thực, endpoint POST có thể cần bảo vệ **CSRF** phù hợp với mô hình phiên, SameSite và token chống CSRF. Việc dùng POST thay GET không tự tạo bảo vệ CSRF.

Với tích hợp server-to-server, cần TLS, xác thực token/mTLS/chữ ký khi phù hợp, giới hạn thời gian sống thông tin chứng thực và chống replay nếu protocol yêu cầu. **Idempotency-Key không phải credential hay chữ ký chống replay**: nó giúp nhận diện trùng intent, không thay kiểm tra quyền hoặc xác thực.

### 14.3. Quota, chống lạm dụng và dữ liệu nhạy cảm

- Giới hạn RPS, concurrency, số job hoạt động, dung lượng body và chi phí truy vấn.
- Không để endpoint xuất dữ liệu lớn tiết lộ thông tin tenant khác; bảo vệ statusUrl và downloadUrl.
- Không ghi token, thông tin thẻ, dữ liệu cá nhân hoặc full request body vào log mặc định.
- Nếu lưu payload để so sánh idempotency, xem xét hash hoặc cách lưu an toàn; không để raw body nhạy cảm tồn tại quá mức cần thiết.
- Với callback/webhook, xác minh nguồn và chống xử lý trùng.
- Với dữ liệu đầu vào phức tạp, dùng validation, giới hạn độ sâu và parser an toàn; không tin metadata do client tự khai báo.

## 15. Hiệu năng, độ tin cậy và lựa chọn đồng bộ/bất đồng bộ

Không phải mọi POST đều nên giữ kết nối mở cho đến khi downstream hoàn tất.

### 15.1. Khi nào đồng bộ phù hợp?

POST đồng bộ thường hợp lý khi:

- Công việc ngắn và có thể hoàn tất trong deadline của client/gateway.
- Client cần biết kết quả ngay để tiếp tục.
- Backend và downstream có đủ năng lực đáp ứng tải dự kiến.
- Ranh giới commit đủ rõ để trả **201/200** với ý nghĩa xác định.
- Kết quả có thể đọc lại bằng resource ID hoặc khóa nghiệp vụ nếu response thất lạc.

Ngay cả khi đồng bộ, phải dự phòng việc server commit thành công trước khi client nhận response; vì thế idempotency vẫn quan trọng với thao tác ghi.

### 15.2. Khi nào bất đồng bộ phù hợp?

POST khởi tạo job thường hợp lý khi:

- Xử lý kéo dài, biến thiên lớn hoặc cần hàng đợi.
- Có thể có nhiều lượt gọi downstream hoặc nhập/xuất lượng dữ liệu lớn.
- Có khả năng phản hồi sau khi **tiếp nhận bền vững** rồi xử lý theo năng lực worker.
- Client chấp nhận theo dõi trạng thái, nhận webhook hoặc tải kết quả sau.
- Hợp đồng có thể mô tả rõ **queued/running/succeeded/failed**, thời hạn và cách phục hồi.

### 15.3. Queue không tự giải quyết quá tải

Giả sử incoming 400 job/giây nhưng worker xử lý tối đa 250 job/giây. Nếu lưu lượng duy trì 10 phút, backlog tăng xấp xỉ:

~~~text
(400 - 250) job/giây × 600 giây = 90.000 job
~~~

Hàng đợi có thể hấp thụ đỉnh ngắn, nhưng **không tự tăng năng lực xử lý lâu dài**. Cần giới hạn queue, backpressure, thời gian chờ tối đa, số worker, chính sách từ chối và cảnh báo độ tuổi job.

Một API trả **202 trong 20 ms** có thể vẫn có chất lượng kém nếu các job mất nhiều giờ và không đạt deadline nghiệp vụ. Vì vậy cần đo **cả độ trễ HTTP tiếp nhận và thời gian hoàn tất job**.

### 15.4. Độ dài response và số lần gọi

Một response **201** có đầy đủ biểu diễn có thể tiết kiệm một request GET, nhưng payload lớn hơn. Ngược lại, chỉ trả Location giảm response nhưng client cần gọi lại. Với 202, polling quá nhanh có thể tạo lượng GET rất lớn. Tối ưu phải cân bằng số request, kích thước JSON, tải backend và mục tiêu nghiệp vụ.

## 16. OpenAPI 3.1 cho hai loại POST

Ví dụ dưới đây mô tả **một phần hợp đồng** với hai đường POST: tạo đơn đồng bộ và tạo job xuất bất đồng bộ. Nội dung schema minh họa đủ để thấy sự khác biệt về response; API thực tế cần bổ sung xác thực, giới hạn tải, các mã lỗi và ràng buộc nghiệp vụ cụ thể.

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      description: >
        Tạo một đơn theo externalOrderId trong phạm vi tenant.
        Hỗ trợ Idempotency-Key theo chính sách công bố riêng.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [externalOrderId, customerId, items]
              properties:
                externalOrderId:
                  type: string
                  minLength: 1
                customerId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    additionalProperties: false
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        '201':
          description: Đã tạo đơn hàng.
          headers:
            Location:
              description: URI của đơn vừa tạo.
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, externalOrderId, status]
                properties:
                  id:
                    type: string
                  externalOrderId:
                    type: string
                  status:
                    type: string
        '400':
          description: Request không hợp lệ.
        '401':
          description: Thiếu hoặc sai chứng thực.
        '403':
          description: Không được phép.
        '409':
          description: Xung đột khóa hoặc dữ liệu.
        '422':
          description: Sai quy tắc nghiệp vụ.
        '429':
          description: Vượt hạn mức.
  /v1/order-exports:
    post:
      summary: Khởi tạo job xuất đơn hàng
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [createdFrom, createdTo, format]
              properties:
                createdFrom:
                  type: string
                  format: date-time
                createdTo:
                  type: string
                  format: date-time
                format:
                  type: string
                  enum: [csv, jsonl]
      responses:
        '202':
          description: Job đã được tiếp nhận.
          headers:
            Location:
              description: URI tra cứu trạng thái job.
              schema:
                type: string
            Retry-After:
              description: Gợi ý thời gian chờ trước khi poll (giây).
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [jobId, state, statusUrl]
                properties:
                  jobId:
                    type: string
                  state:
                    type: string
                    enum: [queued, running, succeeded, failed, cancelled]
                  statusUrl:
                    type: string
        '400':
          description: Request không hợp lệ.
        '403':
          description: Không được phép xuất dữ liệu.
        '413':
          description: Request body quá lớn.
        '429':
          description: Vượt hạn mức.
~~~

**Điều OpenAPI biểu diễn được:** URI/method, header, kiểu request, trường bắt buộc, giới hạn cơ bản, status, schema phản hồi. **Điều cần tài liệu và logic bổ sung:** idempotency atomic trong tình huống concurrent, TTL key, policy retriable errors, mốc commit, tính bền vững job, quota, SLA/SLO, quyền theo tenant và khả năng bù/đối soát.

Ví dụ này chưa trình bày endpoint GET status; một hợp đồng hoàn chỉnh cho 202 cần mô tả nó hoặc cơ chế thông báo tương đương. Chỉ đưa **statusUrl** dạng string vào response mà không định nghĩa semantics GET status thì chưa đủ.

### 16.1. Giới hạn schema và tính đúng đắn nghiệp vụ

**externalOrderId** là string và **quantity >= 1** mới giải quyết phần cú pháp/kiểu. Server còn phải kiểm tra tồn kho, quyền truy cập customerId, giá và chính sách tạo đơn. **createdFrom** trước **createdTo** là ràng buộc giữa hai trường; OpenAPI schema cơ bản minh họa chưa tự đảm bảo quan hệ này.

**Đừng xem SDK sinh từ OpenAPI là bằng chứng hợp đồng đã hoàn chỉnh.** Client vẫn cần hiểu timing, retry và trạng thái cuối.

## 17. Thực hành curl với POST

Các địa chỉ **api.example.test** sau là **môi trường minh họa**, không phải endpoint công khai có thể dùng ngay. Thay bằng môi trường thử nghiệm được phép của dự án trước khi chạy.

### 17.1. Gửi POST tạo tài nguyên

~~~bash
curl --http1.1 -i -v \
  -X POST 'https://api.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: partner-a-001' \
  --data-binary '{
    "externalOrderId":"partner-a-001",
    "customerId":"cus_42",
    "items":[{"sku":"SKU-42","quantity":2}]
  }'
~~~

- **-i** in status và response headers.
- **-v** cho biết request/header và chẩn đoán kết nối; có thể chứa thông tin nhạy cảm.
- **-H** gửi các header của hợp đồng.
- **--data-binary** giúp giữ dữ liệu body được cung cấp.
- **-X POST** nêu rõ phương thức; có thể bỏ trong trường hợp dùng **--data-binary**, vì curl thường tự chọn POST.

Những điều cần kiểm tra sau khi gọi:

1. Request thực sự là POST đến đúng URI?
2. Content-Type có đúng không?
3. Response là 201 hay status khác? Có Location không?
4. Body có ID và trạng thái đúng schema?
5. Sau timeout có thể kiểm tra theo externalOrderId hoặc Idempotency-Key không?

Đừng dùng **-v/--trace** với credential thật rồi chia sẻ nguyên output; cần che token/cookie/body nhạy cảm.

### 17.2. Gửi POST khởi tạo job

~~~bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: export-partner-a-001' \
  --data-binary '{
    "createdFrom":"2026-11-01T00:00:00Z",
    "createdTo":"2026-11-27T00:00:00Z",
    "format":"csv"
  }' \
  'https://api.example.test/v1/order-exports'
~~~

Khi nhận **202** cùng **jobId**, bước tiếp theo là **GET statusUrl** sau khoảng chờ phù hợp. Không giữ một vòng lặp polling vô hạn; đặt giới hạn thời gian và xử lý các trạng thái cuối.

### 17.3. Kiểm tra kết quả khi HTTP status là lỗi

Không nhầm **exit code 0 của curl** với **HTTP 2xx**. Curl có thể hoàn tất transfer HTTP 409/422 và trả exit code 0 nếu không bật chế độ fail. Muốn chương trình trả exit code lỗi cho một số HTTP status nhưng vẫn giữ body lỗi, có thể dùng **--fail-with-body** trên phiên bản curl hỗ trợ. Dù vậy, client vẫn phải đọc status và mã lỗi để quyết định hành động đúng.

## 18. Khả năng tương thích khi hợp đồng POST thay đổi

POST thường được SDK và các hệ thống đối tác tích hợp chặt vào dữ liệu đầu vào, status và cách xử lý retry. Những thay đổi dưới đây có thể phá vỡ client cũ:

| Thay đổi | Nguy cơ |
| --- | --- |
| Đổi từ **201 + resource** sang **202 + job** | Client cũ tưởng tài nguyên đã tồn tại ngay và không poll |
| Đổi **Location** sang URI khác mà không nói rõ | Client GET nhầm tài nguyên |
| Thêm trường request bắt buộc | Client cũ bị từ chối validation |
| Đổi kiểu **externalOrderId** từ string sang number | Mất số 0 đầu hoặc chính xác số lớn |
| Đổi cách xử lý trùng externalOrderId | Client có thể tạo trùng, nhận 409 mới hoặc sai mapping |
| Thay TTL Idempotency-Key | Retry muộn có thể tạo intent mới ngoài dự kiến |
| Thêm trạng thái job **partial_success** | Client cũ không biết xử lý state mới |
| Bỏ quyền tra cứu job sau thời gian ngắn | Client không thể đối soát sau timeout |
| Giảm batch/page/body limit | Tăng 413/422/429 với client cũ |
| Thêm yêu cầu chứng thực/phân quyền | Client cũ không gửi thông tin cần thiết |

### 18.1. Chuyển từ đồng bộ sang bất đồng bộ

Nếu POST tạo tài nguyên hiện đang trả **201** nhưng nghiệp vụ phát triển khiến xử lý lâu, không nên âm thầm đổi sang **202** mà vẫn dùng cùng schema và giả định client sẽ thích nghi. Một cách tiếp cận là:

- Giữ phiên bản cũ với semantics đã công bố trong thời gian chuyển tiếp.
- Giới thiệu endpoint hoặc phiên bản hợp đồng mới hỗ trợ job/status.
- Cập nhật SDK/client và trường trạng thái; cung cấp ví dụ 202 + polling.
- Công bố cách migration, deadline và cơ chế đối soát dữ liệu phát sinh trong thời gian chuyển.
- Kiểm thử rằng client cũ không hiểu nhầm “accepted” thành “completed”.

### 18.2. Thay đổi lỗi cũng là thay đổi hợp đồng

Nếu trước đây trùng **externalOrderId** trả 201 cùng đơn cũ, sau đó chuyển thành **409 Conflict**, client có thể thay đổi hành vi đáng kể. Đừng chỉ quản lý version của JSON schema mà bỏ qua **status, error code, retry semantics và mức hoàn tất**.

## 19. Ma trận kiểm thử hợp đồng POST

Bộ kiểm thử cần xác minh **nội dung HTTP**, **dữ liệu sau commit**, **trạng thái downstream** và **hành vi khi lỗi**. Các con số dưới đây là gợi ý để xây dựng test theo contract ví dụ.

| # | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| 1 | POST tạo đơn với JSON hợp lệ | **201 Created**, Location và body đúng schema |
| 2 | Dùng GET đến Location vừa nhận | Nhận đúng đơn, ID khớp |
| 3 | POST tạo đơn thiếu externalOrderId | 400/422 theo hợp đồng, không tạo tài nguyên |
| 4 | **items: []** khi schema yêu cầu tối thiểu một dòng | Bị từ chối validation |
| 5 | **quantity: 0** khi min = 1 | Bị từ chối validation |
| 6 | Content-Type sai | **415** theo chính sách media type |
| 7 | Token thiếu/hết hạn | 401 phù hợp, không tạo đơn |
| 8 | Tạo đơn cho customerId tenant khác | 403/404 theo chính sách bảo mật, không lộ dữ liệu |
| 9 | Hai POST cùng externalOrderId nhưng intent khác | Xử lý unique conflict; không tạo hai đơn logic |
| 10 | Gửi lại cùng Idempotency-Key, cùng body sau khi hoàn tất | Không tạo tài nguyên mới; kết quả theo contract |
| 11 | Gửi cùng key nhưng body khác | Conflict rõ ràng, không ghi đè intent đầu |
| 12 | Hai request cùng key đến đồng thời | Chỉ một intent được thực thi, không race condition |
| 13 | Server commit xong nhưng response 201 thất lạc | Retry cùng key/đối soát không tạo đơn thứ hai |
| 14 | Server crash trước khi commit | Không để trạng thái idempotency dở dang gây mất dữ liệu hoặc tạo trùng |
| 15 | Inventory commit, Order API nhận timeout | Có trạng thái reconciling/đối soát, không giữ tồn kho hai lần |
| 16 | POST tạo job hợp lệ | **202 Accepted**, có jobId và statusUrl |
| 17 | GET job ngay sau 202 | Nhận trạng thái hợp lệ và có thể tiếp tục theo dõi |
| 18 | Worker hoàn thành job | Trạng thái **succeeded**, kết quả tải được đúng quyền |
| 19 | Worker thất bại | Job chuyển **failed**, có mã lỗi ổn định và không nhầm với lỗi GET |
| 20 | Yêu cầu hủy job đang chạy | Hành vi cancel theo contract, không tuyên bố “đã hủy” khi chưa chắc |
| 21 | Worker xử lý xong nhưng mất ack hàng đợi | Redelivery không gây xuất/trừ tiền/ghi dữ liệu trùng ngoài contract |
| 22 | Job hết hạn lưu kết quả | Status và link tải trả lỗi hợp đồng, không lộ dữ liệu tenant khác |
| 23 | 429 kèm Retry-After | Client backoff, không tạo retry storm |
| 24 | 413 body vượt giới hạn | Chặn sớm theo chính sách và không parse vô hạn |
| 25 | POST trong tải đỉnh, downstream chậm | Đo p95/p99, số job pending và backlog; không làm sập dịch vụ |
| 26 | Client nhận 202 nhưng worker chết | Job bền vững vẫn có thể phục hồi hoặc có lỗi cuối để tra cứu |
| 27 | Client chỉ thấy 504 sau POST có side effect | Hành động tiếp theo là đối soát/retry an toàn, không phát intent mới |
| 28 | Đổi hợp đồng 201 sang 202 trong phiên bản mới | Client tương ứng poll đúng, client cũ không bị thay đổi âm thầm |

**Không chỉ assert HTTP status.** Ví dụ test 13 phải kiểm tra số bản ghi đơn hàng và reservation thực tế. Test 21 phải kiểm tra dữ liệu downstream để bảo đảm xử lý trùng không xảy ra, thay vì chỉ xác nhận worker trả 200.

## 20. Bài tập tình huống: khi nào dùng 201, khi nào dùng 202?

Một nền tảng cần phục vụ ba nhu cầu:

- **A — Đăng ký khách hàng:** API kiểm tra dữ liệu, ghi DB và có thể trả ID khách hàng ngay.
- **B — Xuất báo cáo 20 triệu dòng:** cần nhiều phút, tạo tệp tải xuống.
- **C — Tạo chiến dịch:** API lưu bản nháp chiến dịch nhanh, nhưng quá trình phân phối chiến dịch tới hàng triệu người dùng diễn ra sau đó.

Hãy trả lời:

1. Với A, endpoint và status nào thường phù hợp? Client lấy ID từ đâu?
2. Với B, vì sao chỉ trả HTTP 200 sau khi chờ nhiều phút có rủi ro? Cần tài nguyên trạng thái nào?
3. Với C, cần phân biệt **đã tạo bản nháp** và **đã hoàn tất phân phối** ra sao? Có thể dùng hai thao tác khác nhau không?
4. Nếu client gửi POST A rồi timeout, phải làm gì trước khi tạo lại khách hàng?
5. Nếu B đã trả 202 nhưng job cuối cùng thất bại, đó có phải mâu thuẫn HTTP không?
6. Cần công bố gì để hệ thống khác có thể retry và giám sát an toàn?

**Gợi ý:**

- **A:** thường là POST /customers và **201 + Location**, trả representation/ID theo contract.
- **B:** **POST /exports** trả **202 + jobId/statusUrl**, sau đó GET job; có thể trả 201 nếu mô hình hóa tài nguyên được tạo là job và mô tả rõ semantics.
- **C:** tạo draft có thể **201 Created**, sau đó thao tác kích hoạt phân phối có thể dùng POST riêng với trạng thái job; đừng gọi “chiến dịch đã phân phối” chỉ vì draft đã tồn tại.
- **D:** timeout là outcome unknown; đối soát theo khóa nghiệp vụ/idempotency key.
- **E:** không; 202 chỉ chấp nhận xử lý, không hứa kết quả cuối thành công.
- **F:** cần mốc commit, state machine, idempotency TTL, lỗi retriable, quota, thời hạn job, bảo mật và SLO.

## 21. Checklist khi thiết kế POST cho tích hợp

Trước khi chốt hợp đồng, nhóm API nên trả lời:

1. **Tài nguyên đích là gì?** Collection, tài nguyên cụ thể hay endpoint xử lý lệnh?
2. **POST tạo tài nguyên nào?** Đơn hàng, job, sự kiện hay chỉ tạo kết quả tính toán tạm?
3. **Ai cấp URI/ID?** Server hay client; Location trỏ tới đâu; GET có dùng được không?
4. **Mốc thành công là gì?** 201 khi đã tạo, 202 khi đã tiếp nhận, 200/204 khi xử lý xong không tạo mới?
5. **Response gồm gì?** ID, URI, representation, ETag, job status URL, mã lỗi?
6. **Khi xử lý lâu thì sao?** Có job, polling, webhook, timeout, trạng thái cuối và thời hạn lưu?
7. **Có tác dụng phụ ở downstream không?** Commit ở đâu, có outbox/queue, bù hay đối soát khi lệch?
8. **Retry an toàn thế nào?** Idempotency-Key, business key, phạm vi, TTL, xử lý concurrent và payload khác?
9. **Input được kiểm tra ra sao?** Type, required, null/rỗng, giới hạn item/byte, quyền trên từng tài nguyên?
10. **Lỗi có hành động rõ không?** 400/401/403/409/412/415/422/429/5xx, mã lỗi ổn định và Retry-After?
11. **Chống lạm dụng thế nào?** AuthN/AuthZ, CSRF khi phù hợp, chống replay, quota, log an toàn và bảo vệ kết quả job?
12. **Tải lớn thì sao?** RPS, batch, queue backlog, backpressure, latency HTTP và SLO hoàn tất?
13. **Đổi phiên bản thế nào?** Không âm thầm thay 201 thành 202 hoặc làm thay đổi retry semantics?
14. **Kiểm thử lỗi sau commit chưa?** Timeout, response mất, crash, request song song và downstream xử lý trùng?
15. **Đã có ví dụ request-response và contract test?** Client JavaScript, mobile, backend và SDK hiểu cùng một semantics?

## 22. Ghi nhớ

- **POST yêu cầu tài nguyên đích xử lý biểu diễn được gửi**; nó có thể **tạo tài nguyên**, **tính toán**, **gửi lệnh** hoặc **khởi tạo job**, không chỉ “insert dữ liệu”.
- **201 Created** phù hợp khi request đã tạo tài nguyên. **Location** giúp xác định tài nguyên được tạo; ranh giới tạo thành công phải được hợp đồng định nghĩa.
- **202 Accepted** cho biết yêu cầu đã được chấp nhận để xử lý, **chưa bảo đảm thành công cuối cùng**. Client cần cách tra cứu trạng thái hoặc nhận thông báo kết quả.
- **200**, **204** và **303** cũng có thể phù hợp với POST tùy kết quả xử lý và mục đích của response; không dùng status thay thế tùy tiện.
- POST **không idempotent theo mặc định**. Khi response bị mất hoặc timeout, server có thể đã commit. Hãy dùng **khóa nghiệp vụ, Idempotency-Key, retry có giới hạn và đối soát** nếu nghiệp vụ cần chống tạo trùng.
- **POST, PUT và PATCH** giải quyết các ý định khác nhau: xử lý/tạo dưới tài nguyên đích, tạo/thay thế ở URI biết trước, hoặc sửa một phần.
- **HTTP success và business success** không phải lúc nào cũng trùng mốc. Với xử lý bất đồng bộ và nhiều downstream, cần công bố **state machine, điểm commit, ranh giới lỗi và cơ chế phục hồi**.
- Một hợp đồng POST tốt còn phải có **validation, phân quyền, quota, mã lỗi, khả năng quan sát, kiểm thử và chính sách tương thích**, chứ không chỉ một phương thức và URL.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (POST, status codes, Location và conditional requests), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (biểu diễn lỗi có cấu trúc). Việc chọn status và biểu diễn cuối cùng cần tuân theo hợp đồng cụ thể của hệ thống tích hợp.
