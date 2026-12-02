# Kết quả thành công một phần trong thao tác nhiều phần tử

## 1. Khi một request có nhiều kết quả khác nhau

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được thiết kế như **hợp đồng giao tiếp giữa các hệ thống**. Hợp đồng đó phải giúp consumer hiểu request đã được xử lý đến đâu, dữ liệu nào thực sự thay đổi, lỗi nào có thể sửa và khi nào được phép thử lại. Điều này đặc biệt quan trọng khi **một request chứa nhiều phần tử**.

Giả sử dịch vụ đặt hàng gửi một request để giữ tồn kho cho ba sản phẩm:

~~~http
POST /v1/inventory-reservation-batches HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: batch-checkout-9281

{
  "orderId": "ORD-9281",
  "items": [
    {"clientItemId":"line-1","sku":"BOOK-42","quantity":2},
    {"clientItemId":"line-2","sku":"PEN-09","quantity":5},
    {"clientItemId":"line-3","sku":"BAG-11","quantity":1}
  ]
}
~~~

Hệ thống kho có thể xử lý như sau:

- Dòng `line-1`: giữ được hai cuốn sách.
- Dòng `line-2`: không đủ số lượng bút để giữ.
- Dòng `line-3`: giữ được một chiếc túi.

Request không thể được diễn giải đơn giản bằng một nhãn **“toàn bộ thành công”** hoặc **“toàn bộ thất bại”**. Nếu chỉ trả HTTP 200 và `{"success":true}`, client có thể tưởng đã giữ đủ ba dòng. Nếu chỉ trả HTTP 500, client có thể tưởng không có dòng nào được giữ, rồi gửi lại và tạo yêu cầu trùng.

**Thành công một phần (partial success)** là trường hợp kết quả của một thao tác nhiều phần tử có **ít nhất một phần tử hoàn tất thành công**, trong khi **một hoặc nhiều phần tử khác thất bại, chưa hoàn tất hoặc có kết quả chưa chắc chắn** theo hợp đồng.

Đây là vấn đề **thiết kế kết quả và lỗi** chứ không chỉ là bài toán chọn mã HTTP.

### Mục tiêu bài học

Sau khi học, người thiết kế API cần biết:

1. Phân biệt **atomic batch** với **best-effort batch**.
2. Thiết kế response cho **kết quả từng phần tử**, gồm định danh, trạng thái và lỗi.
3. Phân biệt **HTTP status của request tổng** với **kết quả nghiệp vụ của từng item**.
4. Chọn chiến lược **retry, idempotency, đối soát và xử lý đồng thời** an toàn.
5. Quản lý **partial success bất đồng bộ**, phân trang kết quả, bảo mật, hiệu năng và tương thích.

## 2. Trước hết phải chốt ngữ nghĩa của batch

“Batch API” chỉ nói rằng một request gom nhiều item; nó **không tự quy định** các item được xử lý như một giao dịch hay có thể thành công riêng rẽ.

### 2.1. Hai mô hình phổ biến

| Đặc tính | **Atomic batch — tất cả hoặc không gì** | **Best-effort batch — xử lý độc lập** |
| --- | --- | --- |
| Đơn vị cam kết | Cả batch | Từng item hoặc nhóm item được định nghĩa |
| Nếu một item không hợp lệ | Thường từ chối toàn bộ, không commit phần thay đổi | Có thể ghi nhận lỗi của item đó và tiếp tục item khác |
| Khi một item lỗi giữa xử lý | Rollback toàn bộ thay đổi trong ranh giới transaction được cam kết | Giữ kết quả đã hoàn tất của những item khác |
| Response khi mixed outcome | Không nên xảy ra nếu atomicity thực sự được bảo đảm | Cần mô tả thành công/thất bại theo từng item |
| Ưu điểm | Consumer dễ hiểu bất biến xuyên các item | Tận dụng tiến độ, không để một item lỗi chặn tất cả |
| Chi phí/rủi ro | Khó bảo đảm qua nhiều database hoặc đối tác | Recovery, retry và đối soát phức tạp hơn |
| Ví dụ phù hợp | Chuyển khoản cân bằng giữa hai tài khoản trong cùng ranh giới transaction | Import dữ liệu, xử lý hồ sơ, giữ kho nhiều SKU độc lập |

**Không có mô hình nào mặc định tốt hơn.** Phải chọn theo bất biến nghiệp vụ.

### 2.2. Ví dụ atomic batch

Một request chuyển một nhóm bút toán nội bộ yêu cầu tổng ghi Nợ và Có luôn cân bằng. Nếu thiếu bất kỳ bút toán nào, cả tập không được commit.

~~~text
BEGIN TRANSACTION
  validate entry A
  validate entry B
  validate sum(debit) == sum(credit)
  insert entry A
  insert entry B
COMMIT
~~~

Nếu validation hoặc transaction thất bại **trước commit**, hệ thống rollback các ghi trong transaction. Khi đó response toàn batch có thể là lỗi `422` hoặc `409` tùy nguyên nhân và hợp đồng, không cần thông báo “A thành công, B thất bại” vì chính sách **không cho phép commit một phần**.

Tuy nhiên, atomicity của một database **không tự mở rộng** sang cổng thanh toán, message broker hoặc dịch vụ ngoài. Nếu API gọi nhiều hệ thống và vẫn cam kết atomic batch xuyên chúng, phải có cơ chế phối hợp và phục hồi phù hợp; không được tuyên bố “all-or-nothing” chỉ vì code có lệnh `BEGIN TRANSACTION` ở một nơi.

### 2.3. Ví dụ best-effort batch

Một API nhập danh bạ với 1.000 địa chỉ email có thể cho phép 997 địa chỉ hợp lệ được tạo, ba địa chỉ còn lại trả lỗi riêng.

Nếu chính sách đã công bố cho phép **độc lập từng item**, client có thể sửa ba lỗi thay vì gửi lại 1.000 item. Nhưng server phải cung cấp **bằng chứng đủ chi tiết** để xác định từng kết quả.

### 2.4. Đặt tên chính sách rõ ràng

Một hợp đồng có thể dùng cấu hình riêng:

~~~json
{
  "mode": "best_effort",
  "items": [
    {"clientItemId":"line-1","sku":"BOOK-42","quantity":2},
    {"clientItemId":"line-2","sku":"PEN-09","quantity":5}
  ]
}
~~~

`mode` là **trường do API tự định nghĩa**, không phải thành phần chuẩn của HTTP. Nếu API hỗ trợ cả `atomic` và `best_effort` thì phải mô tả điều kiện, quyền, giới hạn và cách phản hồi của từng chế độ. Nếu chỉ hỗ trợ một mô hình, thường đơn giản hơn khi **cố định chính sách theo endpoint** thay vì cho caller chọn tùy ý.

## 3. Ba cấp độ kết quả phải được phân biệt

Trong thao tác nhiều item, ít nhất có ba cấp:

| Cấp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **HTTP request** | Server đã tiếp nhận và xử lý request tổng ra sao? | HTTP 200, 201, 202, 422 hoặc 503 |
| **Batch operation** | Công việc tổng đang chạy, hoàn tất, thất bại hay thành công một phần? | `completed_with_errors` |
| **Item operation** | Mỗi phần tử đã thành công, thất bại, còn chờ hay chưa xác minh được? | `line-1=succeeded`, `line-2=failed` |

Ba cấp này không phải lúc nào cũng kết thúc cùng lúc.

~~~mermaid
flowchart TD
    A["HTTP request: POST batch"] --> B{"Batch đã xử lý xong?"}
    B -- "Chưa" --> C["HTTP 202 hoặc 201 tạo job<br/>batch state = queued/running"]
    B -- "Rồi" --> D["HTTP 200 và bảng kết quả<br/>nếu hợp đồng hỗ trợ"]
    D --> E["Item 1 = succeeded"]
    D --> F["Item 2 = failed"]
    D --> G["Item 3 = succeeded"]
    C --> H["GET /operations/{id}"]
    H --> I["Batch state cuối<br/>kết quả từng item"]
~~~

Với API đồng bộ, cả ba cấp có thể được diễn đạt trong một response. Với API bất đồng bộ, response đầu chỉ xác nhận **đã tiếp nhận hoặc tạo operation resource**, còn kết quả từng item được truy xuất sau.

**Quy tắc nền tảng:** Không dùng kết quả HTTP của lời gọi **tra cứu** để thay thế kết quả của **công việc đã được tra cứu**. Ví dụ:

~~~http
GET /v1/batch-operations/BAT-19 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"BAT-19",
  "state":"completed_with_errors"
}
~~~

HTTP **200** nói rằng **GET trạng thái thành công**, còn `completed_with_errors` là **kết quả của batch**.

## 4. Thiết kế response đồng bộ có thành công một phần

Giả sử endpoint `POST /v1/inventory-reservations:batchCreate` xử lý **đồng bộ** và trả một danh sách kết quả cho mọi item.

### 4.1. Request với clientItemId

~~~http
POST /v1/inventory-reservations:batchCreate HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Idempotency-Key: batch-ORD-9281-01

{
  "orderId":"ORD-9281",
  "items":[
    {"clientItemId":"line-1","sku":"BOOK-42","quantity":2},
    {"clientItemId":"line-2","sku":"PEN-09","quantity":5},
    {"clientItemId":"line-3","sku":"BAG-11","quantity":1}
  ]
}
~~~

`clientItemId` do caller tạo để liên kết **đầu vào và đầu ra**. Hợp đồng phải quy định ID này **duy nhất trong batch**, độ dài và tập ký tự được phép. Nếu hai item cố tình trùng `clientItemId`, server phải xử lý theo quy tắc validation rõ ràng, không ghép nhầm kết quả.

### 4.2. Response ví dụ

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "batchId": "BAT-9281",
  "state": "completed_with_errors",
  "summary": {
    "total": 3,
    "succeeded": 2,
    "failed": 1,
    "pending": 0
  },
  "results": [
    {
      "clientItemId": "line-1",
      "outcome": "succeeded",
      "status": 201,
      "resourceId": "RSV-101",
      "resourceUri": "/v1/inventory-reservations/RSV-101"
    },
    {
      "clientItemId": "line-2",
      "outcome": "failed",
      "status": 409,
      "error": {
        "code": "INSUFFICIENT_STOCK",
        "message": "Requested quantity exceeds available stock.",
        "field": "quantity",
        "retryable": false
      }
    },
    {
      "clientItemId": "line-3",
      "outcome": "succeeded",
      "status": 201,
      "resourceId": "RSV-102",
      "resourceUri": "/v1/inventory-reservations/RSV-102"
    }
  ]
}
~~~

**Cách diễn giải response:**

- HTTP **200** xác nhận server đã xử lý request batch thành công **theo hợp đồng best-effort** và đã tạo một **bảng kết quả đầy đủ**. Nó **không** khẳng định cả ba item thành công.
- `state` cho biết kết quả tổng. `completed_with_errors` là **mã nghiệp vụ riêng của API**, không phải HTTP status chuẩn.
- `results[]` có một phần tử ứng với từng `clientItemId`.
- `status` trong mỗi phần tử là **mã diễn giải theo quy ước API**, tương tự ý nghĩa HTTP của một thao tác đơn, **không phải ba HTTP response thực sự đã được gửi**.
- Item thành công có ID/URI để caller theo dõi hoặc dùng tiếp.
- Item thất bại có **mã lỗi ổn định** và thông tin đủ để quyết định bước xử lý.

Việc đưa `status` dạng 201/409 vào từng item **là lựa chọn thiết kế**, không phải quy tắc HTTP bắt buộc. Một API cũng có thể chỉ dùng `outcome` và `error.code`. Nếu kết hợp hai cách, phải định nghĩa tương quan chính xác, tránh mã 409 nhưng outcome lại `succeeded`.

### 4.3. Khi nào HTTP 200 hợp lý?

200 phù hợp khi **request tổng đã được server xử lý như một thao tác batch**, và body có **kết quả chi tiết** đúng hợp đồng, bao gồm các lỗi item.

Ví dụ: server đã đọc, validation và hoàn tất xử lý từng item, không còn item đang chạy và không có thất bại cấp hạ tầng khiến bảng kết quả thiếu độ tin cậy. Consumer phải đọc `state` và `results`, **không chỉ kiểm tra response.ok** rồi đánh dấu mọi item là thành công.

Nếu **toàn bộ request sai cấu trúc, không được ủy quyền hoặc không thể xử lý theo hợp đồng**, dùng mã lỗi của **toàn request** thay vì cố nhét lỗi toàn bộ vào một body 200.

## 5. Có nên dùng 207 Multi-Status, 206 Partial Content hoặc 202 Accepted?

Đây là khu vực dễ nhầm khi thấy chữ “partial”.

| Status HTTP | Ngữ nghĩa cơ bản | Có phù hợp với partial batch? |
| --- | --- | --- |
| **200 OK** | Request thành công theo ngữ nghĩa của method, có representation của kết quả | **Có thể**, nếu hợp đồng batch quy định response chứa kết quả riêng từng item |
| **201 Created** | Đã tạo một hay nhiều tài nguyên và có primary created resource | **Có thể** khi request tạo **batch/job resource**, không mặc nhiên chỉ ra các item đều đã thành công |
| **202 Accepted** | Request đã được chấp nhận để xử lý, nhưng xử lý chưa hoàn tất | **Có** khi batch bất đồng bộ; chưa phải kết quả cuối |
| **206 Partial Content** | Server đáp ứng một phần representation theo **Range request** | **Không dùng** để báo “một số item trong batch thành công”; đây là ngữ nghĩa range, không phải partial business success |
| **207 Multi-Status** | Mã từ **WebDAV**, cho biết có nhiều trạng thái cho nhiều tài nguyên/thao tác | Có thể thấy trong hệ sinh thái WebDAV; với JSON API thông thường **không mặc định dùng** |
| **4xx/5xx** | Lỗi cấp request/protocol/server | Dùng khi yêu cầu tổng không thể được xử lý như cam kết, hoặc không đủ kết quả đáng tin cậy |

### 5.1. Vì sao không dùng 206?

`206 Partial Content` thuộc cơ chế **range requests**, ví dụ client yêu cầu các byte 0–999 của một tệp. Nó **không** nói rằng 60% giao dịch nghiệp vụ thành công.

Sai:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: application/json

{"succeeded":2,"failed":1}
~~~

Nếu đây là kết quả batch, status này làm client, cache hoặc thư viện trung gian hiểu sai ngữ nghĩa HTTP. Hãy dùng một status phù hợp với **thao tác batch**, rồi diễn đạt kết quả hỗn hợp trong body theo schema rõ ràng.

### 5.2. 207 Multi-Status là gì?

`207 Multi-Status` được định nghĩa trong **WebDAV (RFC 4918)** để biểu diễn nhiều status cho nhiều tài nguyên hoặc hoạt động. WebDAV có cấu trúc response riêng thường dựa trên XML.

Với một JSON API thông thường:

- Không có quy tắc chung rằng **mọi mixed outcome phải trả 207**.
- Nếu sử dụng 207 ngoài WebDAV, phải **định nghĩa body, status từng item, hành vi client, SDK và gateway**; đừng giả định toolchain tự hiểu mọi item status.
- Một số consumer chỉ kiểm tra nhóm 2xx, nên **vẫn phải đọc body** dù nhận 207.
- Với nhiều API, **200 cùng `results[]` có hợp đồng rõ** đơn giản và tương thích hơn.

Không nên tạo “chuẩn” toàn hệ thống bằng một status lạ nếu phần quan trọng hơn là **ngữ nghĩa từng item** còn chưa thống nhất.

### 5.3. 201 và tài nguyên batch được tạo

Nếu request tạo một **tài nguyên batch operation** có URI bền vững:

~~~http
HTTP/1.1 201 Created
Location: /v1/reservation-batches/BAT-9281
Content-Type: application/json

{
  "batchId":"BAT-9281",
  "state":"queued"
}
~~~

201 xác nhận **batch resource đã được tạo**. Nó **không** cam kết rằng tất cả reservation bên trong đã được tạo xong. Bên cung cấp phải mô tả rõ **tài nguyên nào được tạo**, thế nào là trạng thái cuối và cách tra cứu.

### 5.4. 202 cho batch chạy nền

~~~http
HTTP/1.1 202 Accepted
Location: /v1/batch-operations/BAT-9281
Content-Type: application/json

{
  "operationId":"BAT-9281",
  "state":"queued",
  "statusUrl":"/v1/batch-operations/BAT-9281"
}
~~~

202 là **noncommittal** đối với kết quả xử lý cuối. Hợp đồng cần đưa ra cách theo dõi trạng thái, và hệ thống nên ghi nhận yêu cầu một cách bền vững trước khi cam kết đã tiếp nhận. Không được báo 202 rồi làm mất yêu cầu nếu process dừng mà không có cơ chế khôi phục.

## 6. Lỗi của cả batch khác với lỗi của một item

### 6.1. Lỗi cấp request/batch

Đây là các lỗi khiến server **không thể tin cậy xử lý yêu cầu tổng** theo hợp đồng:

- Body không phải JSON hợp lệ hoặc sai schema tổng.
- Không có `items`, `items` không phải array, vượt `maxItems`.
- Thiếu xác thực hoặc không có quyền gọi endpoint.
- Chế độ xử lý không được hỗ trợ hoặc tham số batch mâu thuẫn.
- Không thể lưu job/operation một cách bền vững khi API đang cam kết đã tiếp nhận.
- Hệ thống không thể xác minh kết quả tổng và không có cơ chế cung cấp trạng thái đáng tin.

Ví dụ:

~~~http
POST /v1/inventory-reservations:batchCreate HTTP/1.1
Content-Type: application/json

{"items":"not-an-array"}

HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-batch",
  "title":"Invalid batch request",
  "status":422,
  "detail":"items must be an array."
}
~~~

Trong trường hợp này, server **không xử lý từng item** bởi `items` không có kiểu phù hợp. Trả lỗi cấp request rõ ràng tốt hơn bịa một `results[]` cho nội dung không thể duyệt.

### 6.2. Lỗi cấp item

Đây là các lỗi khi batch hợp lệ về cấu trúc nhưng **một item cụ thể** không đáp ứng điều kiện:

| Lỗi | Ví dụ | Quyết định thường phù hợp |
| --- | --- | --- |
| Validation | `quantity=0` cho dòng 2 | Chỉ dòng 2 lỗi nếu hợp đồng cho phép xử lý độc lập |
| Không tìm thấy | SKU không tồn tại | Lỗi item có `clientItemId` và mã ổn định |
| Xung đột nghiệp vụ | Không đủ tồn kho | Mã `INSUFFICIENT_STOCK`, caller phải quyết định thay quantity/sản phẩm |
| Thiếu quyền trên item | Truy cập kho của tenant khác | Lỗi item hoặc từ chối toàn batch tùy chính sách an toàn |
| Rate limit theo item | Đối tác giới hạn từng yêu cầu | Thông tin retry phù hợp; không tự động retry mọi item |
| Downstream timeout | Chưa xác minh được kết quả giữ hàng | **Không tự nói “failed chưa thay đổi”** nếu trạng thái còn bất định |

**Điểm khó:** Một lỗi kỹ thuật không phải lúc nào cũng cho phép kết luận item **không có tác dụng phụ**. Nếu downstream đã commit nhưng response bị mất, item có thể ở trạng thái **unknown/pending reconciliation** thay vì thất bại chắc chắn.

### 6.3. Một lỗi có thể làm dừng cả batch không?

Có, nếu hợp đồng công bố **fail-fast**, **atomic batch**, hoặc một item gây vi phạm bất biến toàn cục. Ví dụ yêu cầu thanh toán hàng loạt phải giới hạn tổng số tiền hay tài khoản phải cùng chủ sở hữu.

Hợp đồng cần trả lời:

1. Khi gặp item lỗi, server **tiếp tục hay dừng**?
2. Các item đã commit trước khi dừng có giữ nguyên không?
3. Các item chưa được thử có trạng thái gì — `skipped`, `not_started` hay `pending`?
4. Consumer có được gửi lại item chưa chạy không?

Không dùng `failed` cho item **chưa từng được thực thi**, bởi hai trạng thái đó dẫn tới quyết định retry khác nhau.

## 7. Một schema kết quả từng item dễ sử dụng cần gì?

Một hợp đồng partial batch tốt thường có **định danh đối chiếu**, **trạng thái**, **kết quả** và **thông tin phục hồi**.

| Trường | Mục đích | Khuyến nghị |
| --- | --- | --- |
| `clientItemId` | Ghép input và output | Do client tạo, duy nhất trong batch, giữ nguyên khi retry cùng ý định |
| `outcome` | Trạng thái xử lý item | Enum được công bố: `succeeded`, `failed`, `pending`, `unknown`, `skipped`... |
| `resourceId` / `resourceUri` | Định danh tài nguyên đã tạo/thay đổi | Trả khi có kết quả thành công cần dùng tiếp |
| `error.code` | Mã lỗi ổn định để lập trình xử lý | Không phụ thuộc văn bản/ngôn ngữ `message` |
| `error.message` | Giải thích dễ hiểu | Không chứa stack trace hoặc bí mật |
| `error.field` / `path` | Vị trí sai trong input | Quy ước JSON Pointer hoặc tên field rõ |
| `error.retryable` | Gợi ý xử lý lỗi | Chỉ là **gợi ý** cùng chính sách idempotency, không thay thế kiểm tra an toàn |
| `status` | Mã tương tự HTTP cho item | Chỉ dùng nếu đã chuẩn hóa ý nghĩa và quan hệ với `outcome` |
| `updatedAt` / `completedAt` | Thời điểm kết quả được ghi nhận | Phải phân biệt timestamp server và timestamp từ downstream |
| `operationId` | Theo dõi item đang chạy/không chắc chắn | Đảm bảo API status có phân quyền |

### 7.1. Luôn có cách ghép đúng item

**Không chỉ dựa vào thứ tự phần tử** trong `results[]` để suy ra tương ứng với `items[]`. Server có thể xử lý song song và trả kết quả theo thứ tự hoàn thành. Một client an toàn nên dựa vào `clientItemId` hoặc ID ổn định tương đương.

Nếu API yêu cầu giữ đúng thứ tự input, điều đó cần được công bố và kiểm thử, nhưng định danh item vẫn giúp log, retry và đối soát chính xác hơn.

### 7.2. Phân biệt “failed” với “unknown”

Ví dụ:

~~~json
{
  "clientItemId":"line-4",
  "outcome":"unknown",
  "operationId":"OP-441",
  "error":{
    "code":"UPSTREAM_RESULT_NOT_CONFIRMED",
    "message":"The downstream result has not been confirmed.",
    "retryable":false
  }
}
~~~

`retryable:false` trong ví dụ có nghĩa client **không nên phát lại trực tiếp ngay**, bởi kết quả lần đầu chưa được xác minh. Nó **không** có nghĩa thao tác đã thất bại; contract có thể yêu cầu tra cứu hoặc đợi đối soát.

### 7.3. Kết quả thành công vẫn cần thông tin đủ dùng

Không nên chỉ trả:

~~~json
{"clientItemId":"line-1","success":true}
~~~

nếu caller cần resource ID, trạng thái mới, ETag hoặc URL. Với thao tác tạo hàng loạt, trả `resourceId`/`resourceUri` giúp caller tránh **tìm lại bằng nội dung không duy nhất**.

### 7.4. Giới hạn độ dài và độ chi tiết

Response chứa hàng nghìn lỗi có thể rất lớn. Cần quy định `maxItems`, giới hạn chiều dài `message`, cách trả nhiều lỗi validation cho cùng một item, và khi nào chuyển sang **job resource + phân trang kết quả**.

## 8. Định nghĩa tập trạng thái và phép kiểm tra nhất quán

Một mô hình kết quả có thể dùng:

| Item outcome | Ý nghĩa hợp đồng |
| --- | --- |
| `succeeded` | Thao tác item đã hoàn tất và tác dụng phụ chính đã được xác nhận theo phạm vi cam kết |
| `failed` | Thao tác có kết quả lỗi cuối và hệ thống biết đủ để hướng dẫn xử lý; cần mô tả có còn tác dụng phụ không |
| `pending` | Đã được chấp nhận/xếp hàng hoặc đang chạy, chưa có kết quả cuối |
| `skipped` | Item chưa được thực thi vì chính sách fail-fast, phụ thuộc hoặc lọc |
| `unknown` | Chưa xác minh được đã commit hay chưa; cần trạng thái/đối soát |

Đây là **một taxonomy đề xuất**, không phải enum của HTTP. API có thể dùng tên khác, nhưng phải có các trạng thái diễn đạt được **điều thực sự biết**.

### Không nên dùng `failed` quá rộng

Một item có thể:

1. Thất bại ở validation **trước khi có bất kỳ tác dụng phụ**.
2. Thất bại trong transaction và được rollback toàn bộ trong ranh giới đã cam kết.
3. Gặp timeout lúc commit, server **không biết chắc** đã commit hay chưa.
4. Hoàn tất bước A ở hệ thống này, nhưng bước B ở hệ thống khác thất bại.

Nếu tất cả đều là `failed`, client có thể retry trường hợp 3 và 4 rồi tạo giao dịch trùng. Khi cần, mở rộng response bằng `resolutionState` hoặc `effectState` rõ ràng; không cố nhét toàn bộ trạng thái vào một boolean.

Ví dụ một item có tác dụng phụ từng phần:

~~~json
{
  "clientItemId":"line-5",
  "outcome":"failed",
  "effectState":"compensation_pending",
  "error":{
    "code":"PAYMENT_CAPTURED_STOCK_RELEASE_FAILED",
    "message":"The operation requires reconciliation."
  }
}
~~~

Trường `effectState` trong ví dụ là quy ước tự thiết kế. Consumer cần xử lý đúng: **không tự coi tiền đã được hoàn hay hàng đã được giải phóng** chỉ vì `outcome` là failed.

## 9. Khi nào trả summary và cách đối chiếu số lượng?

Một summary giúp client hiểu nhanh batch, nhưng phải khớp với các item và quy tắc đếm.

Ví dụ:

~~~json
{
  "batchId":"BAT-9281",
  "state":"completed_with_errors",
  "summary":{
    "total":5,
    "succeeded":2,
    "failed":1,
    "pending":0,
    "skipped":1,
    "unknown":1
  }
}
~~~

Nếu mỗi item có **đúng một** outcome trong năm trạng thái trên, bất biến đếm phải là:

~~~text
total = succeeded + failed + pending + skipped + unknown
5     = 2         + 1      + 0       + 1       + 1
~~~

Nếu API cho phép một item vừa `failed` vừa `compensation_pending`, phải đặt trạng thái bù trừ ở **trường khác**, không đếm một item hai lần vào các nhóm outcome cùng cấp.

### 9.1. Summary trong response phân trang

Với batch lớn, `results[]` có thể chỉ chứa **một trang** trong khi `summary` thống kê **toàn bộ batch**. Cần ghi rõ:

- `summary.total` là toàn batch hay trang hiện tại?
- `results.length` là số item trong trang hay tổng số kết quả?
- `nextCursor` có được dùng để lấy trang tiếp theo không?
- Summary đang là số **tạm thời khi job đang chạy** hay số cuối?
- Khi trạng thái thay đổi trong lúc phân trang, client có được một **snapshot nhất quán** không?

Không cho client tự suy rằng `summary.total === results.length` nếu response đã được phân trang.

### 9.2. Các trạng thái của batch

Một mô hình có thể gồm:

~~~text
accepted -> running -> completed
                    -> completed_with_errors
                    -> failed
                    -> needs_reconciliation
~~~

`completed_with_errors` có thể bao gồm các item `succeeded` và `failed` đã có kết quả cuối. Nếu còn `unknown` hoặc các tác vụ bù trừ chưa hoàn tất, có thể dùng `needs_reconciliation` thay vì khẳng định kết thúc hoàn toàn. Hợp đồng phải nêu rõ tiêu chí **terminal state**.

## 10. Idempotency ở hai phạm vi: batch và từng item

Thành công một phần gây một vấn đề đặc biệt: **retry nguyên batch có thể xử lý lại những item đã thành công**.

### 10.1. Ví dụ mất response

~~~mermaid
sequenceDiagram
    participant C as Order Service
    participant B as Batch API
    participant D as Inventory
    C->>B: POST batch (K), items A B C
    B->>D: Reserve A
    D-->>B: A succeeded
    B->>D: Reserve B
    D-->>B: B failed
    B->>D: Reserve C
    D-->>B: C succeeded
    B--xC: Response bị mất
    Note over C: Client thấy timeout, không biết kết quả
    C->>B: Retry cùng K và payload
    B-->>C: Trả lại hoặc tra cứu kết quả cùng ý định
~~~

Nếu server không hỗ trợ chống trùng, request thứ hai có thể tạo thêm reservation cho A và C.

### 10.2. Idempotency key của batch

Client có thể gửi:

~~~http
Idempotency-Key: batch-ORD-9281-01
~~~

Một hợp đồng idempotency ở cấp batch cần quy định:

| Quy tắc | Yêu cầu |
| --- | --- |
| **Scope** | Khóa được phân vùng theo tenant, caller, endpoint/operation |
| **Payload fingerprint** | Cùng khóa với nội dung khác bị từ chối, không biến thành batch mới |
| **Thời hạn lưu** | Server lưu kết quả/operation bao lâu, client được retry trong cửa sổ nào |
| **Concurrent duplicate** | Hai request cùng khóa đến đồng thời không cùng thực hiện hai batch |
| **Kết quả phát lại** | Trả batch ID, location, trạng thái và kết quả như thế nào |
| **Batch chạy dở** | Request cùng khóa trả cùng operation, không tạo một job độc lập nữa |
| **Bảo mật** | Một tenant không dùng khóa để lấy kết quả của tenant khác |

**Header idempotency không tự tạo bảo đảm**. Server phải lưu bản ghi khóa, nhận diện request trùng và phối hợp việc ghi kết quả với thay đổi nghiệp vụ trong một ranh giới nhất quán phù hợp.

### 10.3. Chống trùng theo từng item

Giả sử caller muốn sửa ba item thất bại rồi gửi lại **chỉ ba item ấy** trong một batch mới. Idempotency key của batch cũ có thể **không áp dụng** cho batch mới với payload khác.

Vì vậy có thể cần **định danh ý định nghiệp vụ cho item**, chẳng hạn:

~~~json
{
  "orderId":"ORD-9281",
  "items":[
    {
      "clientItemId":"line-2",
      "itemRequestId":"reserve-ORD-9281-line-2",
      "sku":"PEN-09",
      "quantity":3
    }
  ]
}
~~~

`itemRequestId` trong ví dụ có thể được server dùng để nhận diện cùng một yêu cầu giữ hàng. Nhưng **sửa quantity từ 5 xuống 3 là một ý định khác** nếu hợp đồng coi lượng giữ hàng là một phần của payload fingerprint. Không được vô điều kiện tái sử dụng định danh của yêu cầu cũ với nội dung mới.

Một thiết kế rõ ràng có thể chọn:

- **Batch key** bảo vệ việc gửi lại cùng batch.
- **Item operation key** bảo vệ từng thao tác khi được tách ra hoặc retry độc lập.
- **Business uniqueness constraint** bảo vệ bất biến như một reservation hoạt động cho cùng order line.

Các lớp này bổ sung cho nhau; không cần tất cả nếu bài toán đơn giản hơn, nhưng phải chọn đủ để bảo đảm đúng với nghiệp vụ.

### 10.4. Retry chỉ các item phù hợp

Nếu item `line-2` thất bại do thiếu hàng, retry ngay cùng quantity có thể không có ích. Caller có thể cần chọn sản phẩm khác, giảm số lượng hoặc đợi tồn kho thay đổi. Nếu lỗi là 503 tạm thời và operation có idempotency, retry có thể phù hợp.

Không gộp mọi `failed` thành “retry ngay”, và đặc biệt **không retry tự động item `unknown`** trước khi xác minh xem tác dụng phụ đã commit chưa.

## 11. Chỉ dẫn retry cần là một hợp đồng, không phải phỏng đoán

Một response item có thể chứa:

~~~json
{
  "clientItemId":"line-2",
  "outcome":"failed",
  "error":{
    "code":"UPSTREAM_TEMPORARILY_UNAVAILABLE",
    "message":"Inventory provider is temporarily unavailable.",
    "retryable":true,
    "retryAfterSeconds":30
  }
}
~~~

`retryAfterSeconds` là **trường ứng dụng tự định nghĩa**, không phải header HTTP `Retry-After`. Trong trường hợp này, 30 giây chỉ là **gợi ý bắt đầu retry**, vẫn phải xét quota, deadline, idempotency và khả năng kết quả trước đã có tác dụng phụ.

### 11.1. Bảng quyết định theo loại item

| Kết quả | Hành động của consumer |
| --- | --- |
| `succeeded` với resource ID | Lưu ID/kết quả, **không gửi tạo lại** |
| `failed` do lỗi cấu trúc hoặc validation | Sửa dữ liệu và tạo **ý định mới** khi cần |
| `failed` do xung đột nghiệp vụ | Đọc trạng thái hiện tại rồi giải quyết xung đột |
| `failed` do lỗi tạm thời đã xác nhận **không commit** | Có thể retry giới hạn theo hợp đồng |
| `pending` | Đợi/poll đúng operation hiện tại, không tạo công việc độc lập |
| `skipped` | Kiểm tra lý do bị bỏ qua, phụ thuộc và điều kiện thực thi |
| `unknown` sau timeout downstream | **Đối soát/tra cứu kết quả** trước khi quyết định retry |

### 11.2. Backoff, jitter và retry budget

Khi nhiều item lỗi do downstream quá tải, retry đồng thời hàng nghìn phần tử sẽ làm tình hình xấu hơn.

Ví dụ ý tưởng:

~~~text
retry_delay = min(max_delay, base_delay * 2^attempt) + jitter
~~~

Đây là công thức minh họa. Production cần giới hạn số lần, tổng thời gian, lượng item đang retry đồng thời và tuân theo chỉ dẫn rate limit của API.

**Lưu ý:** Retry batch có thể tương tác với **deadline của request tổng**. Nếu caller chỉ có 5 giây để xử lý, không được làm mới deadline vô hạn ở mỗi item, mỗi redirect hoặc mỗi lần retry.

## 12. Trường hợp server chưa xác minh được một item

Một trường hợp khó:

1. Batch API gửi lệnh thu tiền cho item A.
2. Payment provider thu tiền thành công.
3. Kết nối mất trước khi Batch API nhận xác nhận.
4. Batch API không biết A đã thu tiền hay chưa.

Khi đó:

- Không được báo `failed` với ngụ ý “chưa thu tiền”.
- Không được tự gửi lệnh thu lần nữa bằng một ID giao dịch mới.
- Cần **payment request ID**, khả năng tra cứu provider, idempotency và đối soát.

Response có thể biểu diễn:

~~~json
{
  "clientItemId":"pay-A",
  "outcome":"unknown",
  "operationId":"PAY-OP-91",
  "error":{
    "code":"PAYMENT_RESULT_UNCONFIRMED",
    "message":"Payment outcome is pending verification."
  }
}
~~~

Sau khi đối soát, server cập nhật thành `succeeded` với `paymentId` hoặc `failed` với giải thích tương ứng.

**Một response “partial” đáng tin không nhất thiết là response có kết quả cuối cho tất cả item.** Nếu chưa biết, **phải biểu diễn sự chưa biết** và cho consumer cách tiếp tục thay vì bịa một kết luận chắc chắn.

## 13. Batch bất đồng bộ: nhận việc và theo dõi tiến trình

Với 100.000 phần tử, một HTTP request đồng bộ chờ mọi item thường không phù hợp về timeout, memory và khả năng phục hồi.

### 13.1. Khởi tạo operation

~~~http
POST /v1/import-jobs HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: import-tenant81-20261127

{
  "sourceFileId":"FILE-81",
  "mode":"best_effort"
}

HTTP/1.1 201 Created
Location: /v1/import-jobs/JOB-81
Content-Type: application/json

{
  "jobId":"JOB-81",
  "state":"queued"
}
~~~

201 ở đây xác nhận **job resource đã tạo**, không phải nhập dữ liệu hoàn tất. Một API khác có thể trả 202 để báo đã chấp nhận xử lý, miễn là status monitor và cách cam kết được công bố.

### 13.2. Theo dõi trạng thái

~~~http
GET /v1/import-jobs/JOB-81 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId":"JOB-81",
  "state":"running",
  "summary":{
    "total":100000,
    "succeeded":65000,
    "failed":120,
    "pending":34880
  },
  "resultsUrl":"/v1/import-jobs/JOB-81/results"
}
~~~

Số liệu minh họa và thỏa:

~~~text
100000 = 65000 + 120 + 34880
~~~

Khi job vẫn chạy, `summary` có thể thay đổi sau mỗi lần GET. API phải mô tả ý nghĩa `pending` là **chưa có kết quả cuối**, có thể gồm queued/running nếu không tách riêng.

### 13.3. Truy xuất kết quả theo trang

~~~http
GET /v1/import-jobs/JOB-81/results?limit=2 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {
      "clientItemId":"row-1",
      "outcome":"succeeded",
      "resourceId":"CUS-101"
    },
    {
      "clientItemId":"row-2",
      "outcome":"failed",
      "error":{"code":"INVALID_EMAIL","field":"email"}
    }
  ],
  "page":{
    "limit":2,
    "nextCursor":"opaque-token"
  }
}
~~~

Trong ví dụ, `items[]` là **một trang kết quả**, không phải mọi item. Cursor phải được xem như opaque token; client không tự xây dựng hoặc sửa token. Với job thay đổi trong lúc đang xử lý, cần quy tắc snapshot hoặc thứ tự ổn định để tránh bỏ sót/trùng kết quả.

### 13.4. Khi nào job hoàn tất?

Một job có thể kết thúc thành:

- `completed`: mọi item đã hoàn tất theo tiêu chí thành công.
- `completed_with_errors`: mọi item có kết quả cuối nhưng có item thất bại.
- `failed`: toàn bộ job không thể tiếp tục hoặc không đạt cam kết, tùy định nghĩa.
- `needs_reconciliation`: có item chưa xác minh tác dụng phụ.
- `cancelled`: người dùng đã hủy, nhưng phải mô tả những item đã commit trước đó.

**Cancel job không tự rollback các item đã thành công.** Nếu nghiệp vụ yêu cầu undo, cần cơ chế bù trừ hoặc reverse operation được mô tả riêng.

## 14. Kiểm tra đầu vào: chọn từ chối toàn batch hay trả lỗi từng item

Có thể tách validation thành **ba tầng**:

| Tầng | Ví dụ | Chính sách |
| --- | --- | --- |
| **Envelope** | `items` không phải array, vượt giới hạn, thiếu tenant scope | Từ chối request tổng trước khi xử lý item |
| **Item schema** | Một item thiếu SKU, quantity không phải integer | Có thể trả lỗi từng item trong best-effort; từ chối tất cả trong atomic mode |
| **Business validation** | Không đủ hàng, khách hàng bị khóa, khóa ngoại không tồn tại | Phụ thuộc hợp đồng độc lập/atomic và trạng thái hiện tại |

### 14.1. Vì sao validation toàn batch có ích?

Nếu endpoint giới hạn `maxItems: 100`, request chứa 10.000 item có thể bị từ chối **ngay ở envelope layer** để bảo vệ CPU/memory và tránh hệ thống phải tạo 10.000 kết quả lỗi không hữu ích.

Nếu `clientItemId` bị trùng, hợp đồng có thể từ chối cả batch vì không còn ánh xạ input–output duy nhất. Đó là **lỗi của cấu trúc batch**, không phải lỗi sản phẩm đơn lẻ.

### 14.2. Khi nào validation per-item có ích?

Với import 1.000 hồ sơ, 3 hồ sơ sai số điện thoại thì **997 hồ sơ đúng có thể được chấp nhận** nếu không có ràng buộc toàn cục.

Ví dụ lỗi item:

~~~json
{
  "clientItemId":"row-17",
  "outcome":"failed",
  "error":{
    "code":"INVALID_PHONE",
    "message":"Phone number does not match the required format.",
    "path":"/items/16/phone",
    "retryable":false
  }
}
~~~

`path` ở đây theo **JSON Pointer đối với request ban đầu**; index 16 là phần tử thứ 17 vì array index bắt đầu từ 0. Nếu input được tải lên dưới dạng file và xử lý sau, đường dẫn lỗi có thể tham chiếu **row number** hoặc `clientItemId` thay vì JSON Pointer. Phải ghi rõ quy tắc.

## 15. Có nên đặt Problem Details vào từng lỗi item?

**Problem Details for HTTP APIs (RFC 9457)** định nghĩa một định dạng mô tả vấn đề HTTP, thường dùng media type `application/problem+json`.

Ví dụ lỗi cấp request:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/batch-too-large",
  "title":"Batch request exceeds limit",
  "status":422,
  "detail":"The maximum number of items is 100."
}
~~~

Với **partial success**, cả response tổng có thể là JSON thành công bình thường (`application/json`) và mỗi item chứa **error object** riêng:

~~~json
{
  "clientItemId":"row-17",
  "outcome":"failed",
  "error":{
    "code":"INVALID_PHONE",
    "message":"Phone number is invalid.",
    "path":"/items/16/phone"
  }
}
~~~

Không nhất thiết mỗi error object phải là **một Problem Details hoàn chỉnh**. Nếu muốn tái sử dụng một cấu trúc tương tự, hãy định nghĩa rõ trường bắt buộc, `type`, `title`, `status` và cách diễn giải. Trường `status` bên trong nested problem **không phải status của HTTP response tổng**.

### 15.1. Ưu tiên mã máy ổn định

Không nên để consumer xử lý:

~~~text
if error.message contains "out of stock":
    askCustomerToChangeQuantity()
~~~

Thông điệp có thể được sửa câu chữ hoặc dịch. Nên dùng:

~~~text
if error.code == "INSUFFICIENT_STOCK":
    showStockCorrectionFlow()
~~~

Các mã như `INSUFFICIENT_STOCK`, `INVALID_SKU`, `UPSTREAM_UNAVAILABLE` cần được tài liệu hóa về ý nghĩa, khả năng retry, loại kết quả cuối và khả năng mở rộng tập giá trị.

### 15.2. Không công bố thông tin nhạy cảm

Lỗi từng item **không nên** tiết lộ số dư tài khoản, dữ liệu của tenant khác, stack trace, SQL query, token hoặc thông tin người dùng không có quyền xem. API có thể gom các trường hợp 403/404 thành thông báo không tiết lộ tồn tại tài nguyên theo chính sách bảo mật.

## 16. Giao dịch và tác dụng phụ khi kết quả hỗn hợp

Một batch có thể đi qua nhiều hệ thống:

~~~mermaid
flowchart LR
    A["Batch API"] --> B["Order DB"]
    A --> C["Inventory Service"]
    A --> D["Payment Service"]
    B --> E["Event / Outbox"]
    C --> F["Reservation DB"]
    D --> G["Payment Provider"]
~~~

### 16.1. Không có rollback xuyên hệ thống một cách mặc định

Nếu item A giữ tồn kho thành công, item B thu tiền thành công, item C lỗi validation, việc batch tổng có `completed_with_errors` không cho phép client suy rằng **A và B đã rollback**.

Nếu yêu cầu nghiệp vụ là “hoặc giữ đủ mọi mặt hàng, hoặc không giữ mặt hàng nào”, mô hình best-effort đơn giản không đủ. Có thể cần một **workflow với bước kiểm tra/giữ/nhả hàng**, thực hiện bù trừ khi không đủ tất cả.

### 16.2. Saga và compensation

Một workflow tham khảo:

~~~text
reserve A -> succeeded
reserve B -> succeeded
reserve C -> failed (out of stock)

business rule: all items must be reserved together

release A -> pending
release B -> succeeded
final result -> needs_reconciliation
~~~

Vì `release A` chưa xong, không được báo “toàn bộ đã rollback”. **Compensation không phải transaction rollback nguyên tử**; nó là hành động nghiệp vụ có thể lỗi, trễ hoặc phải retry riêng.

### 16.3. Transactional outbox và event trùng

Nếu server commit trạng thái item rồi chết trước khi phát sự kiện, downstream có thể không biết item đã thành công. Có thể dùng **transactional outbox**: ghi thay đổi và sự kiện cần phát trong cùng transaction lưu trữ, sau đó worker chuyển sự kiện đi.

Outbox có thể phát sự kiện trùng khi worker khởi động lại; consumer cần deduplication theo event ID. **Thành công một phần** càng đòi hỏi sự kiện gắn với **item ID, operation ID, version** thay vì chỉ có “BatchCompleted” chung chung thiếu chi tiết.

## 17. Phụ thuộc giữa các item: không phải batch nào cũng độc lập

Có những item phụ thuộc vào kết quả của item khác, chẳng hạn:

~~~text
Item A: tạo khách hàng
Item B: tạo đơn cho khách hàng A
Item C: tạo yêu cầu thanh toán cho đơn B
~~~

Nếu A lỗi, B và C không nên tự động thực hiện như các item độc lập.

### 17.1. Cách biểu diễn phụ thuộc

Một contract riêng có thể có:

~~~json
{
  "mode":"best_effort",
  "items":[
    {"clientItemId":"A","action":"create_customer","payload":{"name":"An"}},
    {"clientItemId":"B","action":"create_order","dependsOn":["A"],"payload":{"totalMinor":250000}},
    {"clientItemId":"C","action":"create_payment","dependsOn":["B"],"payload":{"amountMinor":250000}}
  ]
}
~~~

Đây là **mẫu minh họa về orchestration**, không phải đề xuất tạo một endpoint thực thi hành động bất kỳ. Nếu triển khai, API phải giới hạn type action, schema, quyền, độ sâu dependency và thứ tự thực thi. Trong nhiều hệ thống, tốt hơn là **thiết kế workflow chuyên biệt** thay vì một batch generic.

Nếu A thất bại:

~~~json
{
  "results":[
    {"clientItemId":"A","outcome":"failed","error":{"code":"INVALID_CUSTOMER"}},
    {"clientItemId":"B","outcome":"skipped","reason":"DEPENDENCY_FAILED","dependsOn":["A"]},
    {"clientItemId":"C","outcome":"skipped","reason":"DEPENDENCY_NOT_EXECUTED","dependsOn":["B"]}
  ]
}
~~~

Điểm chính: **skipped không có nghĩa đã thử và thất bại**. Caller cần sửa A hoặc thực hiện lại workflow theo quy tắc, không tự retry B/C độc lập.

### 17.2. Thứ tự và song song

Với các item **độc lập**, server có thể xử lý song song để tăng throughput. Với item phụ thuộc, phải có thứ tự hợp lý. Hợp đồng nên nói:

- Item có được xử lý **không theo thứ tự input** không?
- Có bảo đảm thứ tự commit hoặc chỉ bảo đảm kết quả cuối?
- Nếu cùng tài nguyên xuất hiện hai lần trong batch, có chấp nhận không?
- Có cơ chế khóa hoặc kiểm soát version để tránh thay đổi cạnh tranh không?

Tránh dựa vào vị trí trong array để coi hai thao tác cập nhật cùng một object tự động được tuần tự đúng.

## 18. Batch size, timeout và backpressure

Partial success không chỉ là lỗi dữ liệu; nó còn liên quan đến hiệu năng và độ tin cậy.

### 18.1. Chọn giới hạn phù hợp

| Yếu tố | Hệ quả nếu không giới hạn |
| --- | --- |
| `maxItems` | Một request chiếm CPU/DB connection rất lâu |
| Kích thước body | Parser/validator có thể tốn nhiều RAM |
| Đồng thời xử lý item | Quá tải database hoặc downstream API |
| Số lỗi trả trong response | Body lỗi khổng lồ và tốn băng thông |
| Số item retry | Gây retry storm khi downstream chậm |
| Thời gian giữ trạng thái kết quả | Storage tăng vô hạn, khó bảo mật dữ liệu lịch sử |

Ví dụ nếu một batch có **1.000 item**, mỗi item cần trung bình **0,2 giây** khi chạy tuần tự, tổng thời gian xử lý thuần có thể lên tới **200 giây**. Có xử lý song song thì thời gian giảm nếu hệ thống đủ năng lực, nhưng concurrency quá cao lại có thể làm DB, network hoặc provider chậm hơn.

Giới hạn batch và concurrency nên dựa trên **đo thực tế**, không tùy tiện nâng maxItems để giảm số HTTP request.

### 18.2. Chuyển sang async khi cần

Nên cân nhắc **job resource** khi:

- Xử lý kéo dài hơn request deadline thông thường.
- Có nhiều item và downstream latency biến động.
- Cần lưu vết tiến trình và kết quả từng phần.
- Caller có thể quay lại lấy kết quả hoặc nhận event/webhook.
- Thao tác cần đối soát sau lỗi mạng.

Không dùng 202 để “giấu” việc server không xử lý được tải. Cần có queue bền vững, giới hạn nhận việc, retry worker, TTL kết quả và cách báo quá tải.

## 19. Bảo mật riêng cho batch có kết quả từng item

Một batch có thể chứa item thuộc **nhiều tài nguyên hoặc nhiều người dùng**. Việc caller có quyền gọi endpoint batch **không đồng nghĩa** được thao tác tất cả các item bên trong.

### 19.1. Authorization cấp item

Ví dụ một request cập nhật 100 tài khoản, trong đó một tài khoản thuộc tenant khác. Có hai lựa chọn chính sách:

1. **Từ chối toàn batch** khi chứa item vượt phạm vi, tránh rủi ro xử lý không nhất quán hoặc tiết lộ thông tin.
2. **Xử lý item được phép**, còn item còn lại có lỗi 403/404 theo chính sách không tiết lộ.

Cả hai có thể hợp lý, nhưng phải nêu rõ, đặc biệt khi dữ liệu nhạy cảm. Không được trả các chi tiết như email, tài khoản hoặc tài nguyên thuộc tenant khác trong kết quả lỗi.

### 19.2. Bảo vệ endpoint kết quả

Nếu response có `resultsUrl` hoặc `operationId`:

- Mọi lần **GET status/results** phải xác thực và phân quyền.
- Operation ID không được coi là **bí mật đủ để cấp quyền**.
- Result pagination và cursor phải gắn với tenant, quyền và bộ lọc phù hợp.
- Không để user A đoán `batchId` của user B rồi xem kết quả.
- Logs cần ẩn token, dữ liệu thanh toán và payload nhạy cảm.

### 19.3. Kích thước và kiểm thử độc hại

Giới hạn số item, độ sâu JSON, độ dài string, duplicate IDs, số lượng lỗi, query cost và concurrency. Với API cho phép URL trong từng item, phải kiểm soát nguồn đích để tránh hành vi truy cập mạng ngoài ý muốn; không chỉ validate schema.

## 20. Quan sát và điều tra một batch có kết quả hỗn hợp

Chỉ ghi “Batch succeeded” hoặc “Batch failed” trong log là không đủ.

### 20.1. Các ID giúp truy vết

| ID | Phạm vi | Vai trò |
| --- | --- | --- |
| **HTTP request ID** | Một lần gọi mạng | Tìm trace/log của request cụ thể |
| **Batch ID / operation ID** | Một công việc nhiều item | Theo dõi trạng thái dài hạn |
| **Client item ID** | Một phần tử theo góc nhìn caller | Ghép input, output và sửa lỗi |
| **Business resource ID** | Tài nguyên thực sau commit | Xác minh kết quả cuối và giao tiếp downstream |
| **Idempotency key** | Một ý định gửi lại an toàn | Nhận diện duplicate và replay kết quả |
| **Event ID** | Một sự kiện tích hợp | Deduplicate khi phát/nhận sự kiện |

Không dùng các ID này thay thế nhau một cách tùy tiện. Một batch có thể được gọi nhiều lần do retry nhưng vẫn là **cùng một batch operation**; một business resource có thể sinh nhiều events.

### 20.2. Metrics nên có

- Số batch được nhận, hoàn tất, hoàn tất có lỗi, thất bại và cần đối soát.
- Số item `succeeded`, `failed`, `skipped`, `unknown` theo operation type.
- Tỷ lệ lỗi theo mã ổn định và service phụ trợ.
- Thời gian từ `accepted` đến kết quả cuối, phân vị p95/p99.
- Số retry, số lần nhận request trùng và tỉ lệ xử lý chống trùng thành công.
- Queue depth, worker saturation, số job vượt thời hạn.
- Số item cần xử lý thủ công hoặc compensation.

Tránh dùng `clientItemId` hoặc dữ liệu do người dùng cung cấp làm **metric label có cardinality vô hạn**. Chúng thích hợp hơn cho trace/log có kiểm soát quyền và thời hạn lưu.

### 20.3. Audit đủ cho đối soát

Với nghiệp vụ thanh toán, hoàn tiền hoặc cấp quyền, cần lưu dấu vết ai gửi batch, item nào đã tác động tới tài nguyên nào, thời điểm, kết quả downstream và quyết định retry/bù trừ. Audit phải tuân thủ chính sách bảo mật, không biến thành nơi lưu lộ toàn bộ dữ liệu nhạy cảm.

## 21. Hợp đồng OpenAPI: thể hiện response có kết quả riêng

OpenAPI cần mô tả **status của toàn request** và **schema của từng item**, không chỉ ghi “200 OK” rồi để consumer tự đoán body.

Ví dụ **rút gọn**:

~~~yaml
paths:
  /v1/inventory-reservations:batchCreate:
    post:
      summary: Create inventory reservations in best-effort mode
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateReservationBatchRequest'
      responses:
        '200':
          description: >
            Batch processed. Inspect each item outcome;
            200 does not mean all items succeeded.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ReservationBatchResult'
        '422':
          description: Invalid batch envelope or unsupported request
          content:
            application/problem+json:
              schema:
                type: object

components:
  schemas:
    ReservationBatchResult:
      type: object
      required: [batchId, state, summary, results]
      properties:
        batchId:
          type: string
        state:
          type: string
          description: Batch-level status, may include completed_with_errors
        summary:
          type: object
          required: [total, succeeded, failed, pending]
          properties:
            total: {type: integer, minimum: 0}
            succeeded: {type: integer, minimum: 0}
            failed: {type: integer, minimum: 0}
            pending: {type: integer, minimum: 0}
        results:
          type: array
          items:
            $ref: '#/components/schemas/ReservationItemResult'
    ReservationItemResult:
      type: object
      required: [clientItemId, outcome]
      properties:
        clientItemId: {type: string}
        outcome:
          type: string
          enum: [succeeded, failed, pending, skipped, unknown]
        resourceId: {type: string}
        error:
          type: object
          properties:
            code: {type: string}
            message: {type: string}
            retryable: {type: boolean}
~~~

Đây là **mẫu rút gọn để dạy mô hình**, chưa có `CreateReservationBatchRequest` và đầy đủ mọi ràng buộc, operationId, security, mô tả `status` từng item, lỗi và tính nhất quán. Khi triển khai, nên dùng `oneOf` hoặc điều kiện schema nếu cần quy định rõ:

- Item `succeeded` **phải có resourceId** và không có error.
- Item `failed` **phải có error.code** và không khẳng định resource mới đã tạo.
- Item `pending/unknown` **phải có cách truy xuất trạng thái**.

Nếu bổ sung mã outcome mới, phải có kế hoạch **client compatibility**. Một enum đóng trong codegen có thể khiến client cũ không parse được giá trị lạ; có thể cần quy tắc enum mở hoặc phiên bản API.

## 22. Tương thích: những thay đổi nào có thể phá client?

| Thay đổi | Nguy cơ |
| --- | --- |
| Từ “mọi item atomic” sang “best-effort” | Client cũ cho rằng lỗi nghĩa không có item nào commit |
| Từ 4xx cho mixed outcome sang 200 + results | Client cũ chỉ xử lý lỗi bằng exception, bỏ qua item failed |
| Từ 200 đồng bộ sang 202 async | Client cũ tưởng thao tác đã hoàn tất khi chỉ mới accepted |
| Bỏ `clientItemId` hoặc đổi ý nghĩa | Không ghép đúng đầu vào và kết quả |
| Đổi `results[]` từ array thành object map | Client parse sai cấu trúc |
| Đổi `failed` thành `unknown` mà không mô tả | Client retry hoặc bỏ qua sai |
| Thêm mã `error.code` hoặc `outcome` | Client switch exhaustive không có nhánh unknown bị hỏng |
| Thay đổi `retryable` mặc định | Consumer có thể tự retry gây tác dụng phụ trùng |
| Đổi thời hạn giữ batch results | Client cũ không đối soát được khi lấy kết quả muộn |
| Thay đổi giới hạn `maxItems` | Client đang gửi batch lớn có thể bị từ chối |

**Tương thích là cả ngữ nghĩa**, không chỉ schema JSON. Việc thêm `summary.failed` có thể là thay đổi bổ sung dễ tương thích, nhưng chuyển từ all-or-nothing sang commit từng item là thay đổi lớn dù request và response vẫn là JSON.

Khi cần chuyển đổi, có thể dùng version mới, feature negotiation rõ ràng, migration theo tenant hoặc giai đoạn song song; quan trọng là **không làm consumer cũ xử lý sai một trạng thái đã được cam kết**.

## 23. Case study: import 5.000 hồ sơ khách hàng

### 23.1. Yêu cầu

Một hệ thống CRM nhận file CSV chứa 5.000 hồ sơ. Một số dòng có email sai, một số khách đã tồn tại, nhiều dòng hợp lệ. Hệ thống muốn tận dụng các dòng đúng, hỗ trợ sửa và chạy lại các dòng sai, đồng thời tránh tạo khách hàng trùng.

### 23.2. Thiết kế đề xuất

1. Client tải file lên nguồn lưu trữ được cấp quyền, nhận `fileId`.
2. Client **POST /v1/customer-import-jobs** với `fileId` và `Idempotency-Key`.
3. Server tạo job resource, xác nhận có thể xử lý, trả `201` và `Location`.
4. Worker đọc từng dòng, kiểm tra schema và nghiệp vụ.
5. Worker lưu kết quả theo **row number và clientRowId**, cùng customer ID nếu tạo thành công.
6. Job cung cấp `GET /jobs/{id}` và `GET /jobs/{id}/results?cursor=...`.
7. Client tải danh sách lỗi, cho phép người dùng sửa và gửi một **import job mới chỉ cho các dòng sửa**, với định danh ý định đúng.

### 23.3. Response cuối

~~~json
{
  "jobId":"JOB-5000",
  "state":"completed_with_errors",
  "summary":{
    "total":5000,
    "succeeded":4940,
    "failed":60,
    "pending":0
  },
  "resultsUrl":"/v1/customer-import-jobs/JOB-5000/results",
  "failureReportUrl":"/v1/customer-import-jobs/JOB-5000/failures"
}
~~~

Không nhất thiết trả 5.000 result objects trong một response. Có thể cung cấp file kết quả hoặc endpoint phân trang; quyền truy cập và TTL cần công bố.

### 23.4. Quy tắc retry

- **Không tạo lại** 4.940 khách đã thành công.
- Các dòng sai validation được **sửa trước khi gửi lại**.
- Dòng trùng khách được xử lý theo quy tắc create/upsert được định nghĩa; không tự coi trùng là lỗi hoặc thành công nếu hợp đồng không quy định.
- Nếu một dòng có `unknown` do timeout database, ưu tiên **tra cứu theo external customer ID hoặc operation ID** trước khi retry.
- Tạo batch mới để xử lý các dòng đã sửa, không tái sử dụng idempotency key cũ cho payload khác.

### 23.5. Tiêu chí nghiệm thu

| Trường hợp | Điều cần xác minh |
| --- | --- |
| 5.000 dòng có 60 lỗi cố định | Summary và từng kết quả phản ánh đúng 4.940/60 |
| Cùng job request gửi hai lần do timeout | Chỉ có một job/ý định được thực thi theo idempotency |
| Hai dòng có cùng external ID | Có quy tắc nhận diện trùng và kết quả xác định |
| Một item commit nhưng worker crash trước ghi result | Có cơ chế khôi phục/đối soát, không tạo customer lần hai |
| Job hoàn tất nhưng consumer không fetch ngay | Results còn truy xuất được trong thời hạn đã cam kết |
| Một dòng thuộc tenant khác | Không tạo trái quyền và không lộ dữ liệu |
| Client tải failure report | Chỉ gồm lỗi được phép xem, có row ID và error code rõ |

## 24. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Trả `{"success":true}` khi có item thất bại | Caller hiểu nhầm tất cả hoàn tất | Có `state`/`summary`/`results[]` rõ |
| Trả 500 cho mixed outcome đã commit | Caller retry nguyên batch gây trùng | Phân biệt lỗi item và lỗi của request tổng |
| Dùng 206 để biểu diễn 50% item thành công | Sai ngữ nghĩa HTTP Range | Dùng status batch phù hợp và body chi tiết |
| Dùng 207 mà không mô tả JSON schema | Client không hiểu hoặc không kiểm tra nested status | Chỉ dùng có chủ đích; tài liệu hóa và test |
| Dựa vào vị trí array để nối input–output | Xử lý song song làm sai ánh xạ | Dùng `clientItemId` ổn định |
| Không phân biệt `failed` và `unknown` | Retry có thể thực hiện lại giao dịch đã commit | Theo dõi trạng thái không chắc và đối soát |
| Không có ID tài nguyên thành công | Không thể tiếp tục chính xác sau timeout | Trả `resourceId`/URI |
| Dùng một idempotency key cho payload thay đổi | Lẫn ý định cũ và mới | Fingerprint, từ chối key reuse không phù hợp |
| Tạo operation mới mỗi lần GET/retry status | Nhiều workflow cho cùng tác vụ | Định danh operation bền vững |
| Tạo summary không khớp item | Báo cáo sai, khó đối soát | Ràng buộc đếm và kiểm thử thống nhất |
| Trả toàn bộ 100.000 errors trong một response | Tốn RAM/băng thông, dễ timeout | Job resource và phân trang/report |
| Cho phép action trên item của tenant khác | Lỗ hổng object-level authorization | Kiểm tra quyền từng item hoặc từ chối toàn bộ |
| Coi job cancel là đã rollback mọi item | Dữ liệu đã commit vẫn tồn tại | Công bố phạm vi cancel, compensation |
| Chỉ dựa vào một status tổng để hoàn tiền/giao hàng | Tác dụng phụ nghiệp vụ sai | Đọc kết quả từng item và trạng thái authoritative |

## 25. Bài tập tự kiểm tra

### Bài 1 — Atomic hay best-effort?

Một request tạo 20 bút toán kế toán phải bảo đảm tổng Nợ = tổng Có; nếu một bút toán sai, không được ghi bất kỳ bút toán nào. Nên dùng mô hình nào?

**Gợi ý:** **Atomic batch**, với validation và transaction trong phạm vi có thể cam kết; không cho commit một phần.

### Bài 2 — 200 nhưng có lỗi?

API trả HTTP 200, body có `state = completed_with_errors` và `summary.failed = 3`. Client có nên đánh dấu mọi item thành công?

**Gợi ý:** Không. HTTP 200 xác nhận request batch được xử lý theo hợp đồng; phải đọc `results[]` và trạng thái từng item.

### Bài 3 — Chọn 206 hay 202?

API nhận 10.000 bản ghi, mới enqueue job, chưa xử lý. Có nên trả `206 Partial Content` vì “mới hoàn thành một phần” không?

**Gợi ý:** Không. 206 thuộc range responses. Có thể trả **202 Accepted** với monitor hoặc **201 Created** nếu đã tạo job resource theo hợp đồng.

### Bài 4 — Dùng 207?

Một API JSON thông thường có ba kết quả khác nhau, developer muốn trả `207` vì “HTTP có sẵn mã multi-status”. Điều gì cần xem xét?

**Gợi ý:** `207` xuất phát từ WebDAV. Không có nghĩa mọi JSON client/gateway sẽ hiểu cấu trúc mới; cần hợp đồng/schema và test. `200 + results[]` là một lựa chọn thường đơn giản hơn.

### Bài 5 — Bị timeout sau khi đã xử lý hai item

Batch có ba item: A đã commit, B đã commit, C lỗi validation. Response mất. Client có nên gửi lại cùng payload với idempotency key mới?

**Gợi ý:** Không mặc định; có thể xử lý trùng A/B. Sử dụng **cùng key và payload** nếu server hỗ trợ, hoặc tra cứu batch/result để biết trạng thái.

### Bài 6 — Lỗi downstream không chắc chắn

Server gọi cổng thanh toán rồi timeout khi đợi phản hồi. Có thể đánh dấu item `failed` và tự retry thu tiền ngay không?

**Gợi ý:** Không thể kết luận chưa thu tiền. Đánh dấu `unknown/pending reconciliation`, tra cứu theo định danh giao dịch và idempotency trước khi retry.

### Bài 7 — Kết quả không theo thứ tự

Input là A, B, C nhưng server trả kết quả C, A, B vì xử lý song song. Client ghép kết quả theo index. Có đúng không?

**Gợi ý:** Không. Phải ghép bằng `clientItemId` hoặc định danh ổn định. Nếu hợp đồng bảo đảm thứ tự, server phải duy trì, nhưng ID vẫn hữu ích.

### Bài 8 — Một item không thuộc quyền

Người gọi gửi 20 tài nguyên, trong đó một tài nguyên thuộc tenant khác. Có phải xử lý 19 item rồi báo chi tiết tài nguyên thứ 20?

**Gợi ý:** Không mặc định. Có thể từ chối toàn batch hoặc xử lý 19 item hợp lệ, nhưng không được tiết lộ thông tin của tenant khác. Hợp đồng và policy bảo mật quyết định.

### Bài 9 — Summary chưa hoàn chỉnh

Batch có `total=10`, `succeeded=6`, `failed=2`, `pending=1` và không có trạng thái khác. Summary có hợp lệ không?

**Gợi ý:** Chưa đủ nếu hợp đồng đòi mỗi item thuộc đúng một trạng thái; thiếu một item. Cần báo trạng thái đúng hoặc sửa logic đếm.

### Bài 10 — Retry item bị sửa dữ liệu

Một item đặt quantity 5 thất bại do thiếu hàng. Client muốn thử lại quantity 3 với cùng `itemRequestId`. Có nên coi là cùng ý định?

**Gợi ý:** Không nên tự coi. Khi payload thay đổi, cần quy tắc tạo **ý định mới/ID mới**, hoặc một update operation được hợp đồng cho phép; tránh tái sử dụng khóa với fingerprint không khớp.

## 26. Checklist thiết kế partial batch cho API tích hợp

- [ ] Đã công bố **atomic** hay **best-effort**, và có điều kiện fail-fast/phụ thuộc không.
- [ ] Đã phân biệt **HTTP request status**, **batch operation state** và **item outcome**.
- [ ] Với mixed outcome, response biểu diễn **thành công và lỗi từng item**, không chỉ có một boolean tổng.
- [ ] `clientItemId` hoặc định danh tương đương cho phép ghép input với output dù xử lý song song.
- [ ] Item thành công trả ID/URI/tác dụng phụ được xác nhận khi consumer cần dùng tiếp.
- [ ] Item thất bại có `error.code` ổn định; `message` chỉ dùng cho người đọc.
- [ ] Phân biệt **failed**, **skipped**, **pending** và **unknown** theo điều hệ thống thật sự biết.
- [ ] Không dùng **206 Partial Content** để báo kết quả nghiệp vụ một phần.
- [ ] Đã cân nhắc **200/201/202/207** theo đúng ngữ nghĩa và khả năng tương thích, không chọn vì tên gọi.
- [ ] Validation cấp envelope và cấp item có chính sách riêng; không xử lý dữ liệu sai cấu trúc một cách mơ hồ.
- [ ] Summary và results nhất quán; nếu có pagination, xác định rõ phạm vi số liệu và snapshot.
- [ ] Có cơ chế **batch idempotency** và/hoặc **item idempotency** phù hợp với cách retry.
- [ ] Client chỉ retry item có thể retry an toàn, theo backoff, deadline và rate limit.
- [ ] Kết quả mất response hoặc timeout downstream có **status/reconciliation** trước khi thực hiện lại tác dụng phụ.
- [ ] Batch async có operation ID, monitor, kết quả cuối, TTL, pagination và chính sách hủy.
- [ ] Các bước qua nhiều hệ thống có quy tắc **compensation/outbox/deduplication** khi cần.
- [ ] Mỗi item được kiểm tra **authorization**; status/results endpoint cũng bảo vệ tenant và quyền.
- [ ] Có giới hạn maxItems, body size, concurrency, queue và kích thước kết quả để tránh quá tải.
- [ ] OpenAPI/SDK/contract test thể hiện rõ kết quả hỗn hợp và lỗi cấp item.
- [ ] Đã kiểm thử **timeout sau commit, retry trùng, item lỗi xen kẽ, out-of-order, unknown, đồng thời, partial compensation**.

---

**Ghi nhớ:** Với thao tác nhiều phần tử, **một HTTP status không đủ để diễn đạt toàn bộ kết quả nghiệp vụ**. Trước tiên hãy quyết định batch là **atomic hay best-effort**; tiếp theo mô tả **kết quả theo từng item**, phân biệt **lỗi toàn request** với **lỗi từng item**, và cung cấp định danh để ghép input–output. Thành công một phần phải đi cùng **idempotency, retry chọn lọc, trạng thái bất định, đối soát, bảo mật và cơ chế theo dõi tác vụ**, để consumer không mất dữ liệu hoặc vô tình thực hiện lại những thay đổi đã thành công.
