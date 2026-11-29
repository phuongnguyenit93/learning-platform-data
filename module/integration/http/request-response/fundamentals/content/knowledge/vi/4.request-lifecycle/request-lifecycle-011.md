# Phân biệt kết thúc yêu cầu HTTP với hoàn tất công việc nghiệp vụ

Một ứng dụng gửi `POST /v1/reports` và nhận `202 Accepted` sau 80 ms. **Có phải báo cáo đã được tạo xong?** Không: máy chủ có thể mới ghi nhận yêu cầu và đưa công việc vào hàng đợi. Ngược lại, client gửi `POST /payments`, bị timeout sau 10 giây, nhưng hệ thống thanh toán đã ghi nhận giao dịch: **không nhận được response không có nghĩa nghiệp vụ chưa xảy ra**.

Đó là ranh giới quan trọng trong hành trình HTTP request–response: **vòng đời một thông điệp HTTP, vòng đời một trao đổi request–response và vòng đời công việc nghiệp vụ là những thứ liên quan nhưng không đồng nhất**.

Bài học này thuộc chương **Hành trình yêu cầu**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Chúng ta sẽ kết nối các khái niệm URL, method, status code, headers, body, HTTP/1.1–HTTP/3 và connection với cách backend tổ chức **xử lý đồng bộ, hàng đợi, job bất đồng bộ, trạng thái, retry, idempotency và tính nhất quán dữ liệu**. Mục tiêu là biết chính xác điều gì đã hoàn tất, ai xác nhận điều đó và client nên làm gì tiếp.

Sau bài học, bạn sẽ có thể:

- Phân biệt **đã gửi/nhận hết request body**, **đã hoàn tất HTTP response** và **đã hoàn tất tác vụ nghiệp vụ**.
- Diễn giải `200 OK`, `201 Created`, `202 Accepted`, `204 No Content`, `303 See Other`, `409 Conflict` và lỗi timeout theo **hợp đồng API**.
- Thiết kế luồng **POST khởi tạo job → trả operation ID/status URL → polling hoặc webhook → kết quả cuối**.
- Giải thích vì sao **client disconnect, deadline, stream reset hay proxy `504` không tự rollback transaction**.
- Kiểm soát **idempotency, at-least-once delivery, retry, giao dịch với queue và các trạng thái terminal**.
- Đọc log/traces để nhận biết **HTTP đã xong nhưng business job còn chạy**, đồng thời thực hành với `curl` và Java.

## 1. Có bao nhiêu kiểu “kết thúc”?

Trước khi đo thời gian hoặc chọn status code, cần nêu rõ **đối tượng đang kết thúc**.

| Mốc | Điều thực sự đã xảy ra | Điều **chưa** được bảo đảm |
| --- | --- | --- |
| **Client gửi xong request body** | Client đã đẩy nội dung request vào HTTP/transport stack theo khả năng công cụ | Server chắc chắn đã đọc/parse đủ hoặc đã xử lý nghiệp vụ |
| **Server nhận xong request message** | Parser đã xác định đủ headers/content/stream end hợp lệ | Handler đã commit hoặc công việc đã hoàn thành |
| **Handler quyết định response** | Ứng dụng/gateway đã chọn status, headers và body | Client đã nhận response hoặc job hậu kỳ đã xong |
| **Server hoàn tất ghi HTTP response** | Server đã kết thúc response theo giao thức và thư viện | Client đã đọc/xử lý toàn bộ; mọi side effects được xác nhận |
| **Client đọc xong HTTP response** | Response cuối đã hoàn tất theo framing; body đã được xử lý đến mức do BodyHandler quy định | Mọi tác vụ nền liên quan đều hoàn tất |
| **Business transaction commit** | Một thay đổi đã được ghi nhận theo bảo đảm của datastore/transaction | Tất cả downstream side effects hay thông báo đã đến người nhận |
| **Business operation terminal** | Job đạt `succeeded`, `failed` hoặc `canceled` theo state machine của API | Khách hàng đã nhìn thấy kết quả hay webhook đã được nhận/xử lý |
| **Client nhận thông báo hoàn thành** | Polling, event hoặc webhook đã mang thông tin trạng thái tới consumer | Consumer đã thực hiện xong hành động tiếp theo nếu chưa xác nhận |

**Hai ngộ nhận đối xứng:**

- **“HTTP response đã xong ⇒ nghiệp vụ xong.”** Sai với tác vụ bất đồng bộ, ví dụ `202 Accepted` trả nhanh rồi job chạy sau.
- **“HTTP response không tới ⇒ nghiệp vụ chưa chạy.”** Sai khi server đã commit nhưng response bị mất, hoặc proxy/client timeout trước lúc nhận đủ body.

Trong một số API **đồng bộ**, response `201 Created` được gửi **sau khi tài nguyên đã được tạo** theo contract. Điều đó là **cam kết của server ở mức API**, không phải luật chung rằng mọi side effect bất kỳ, như email, index tìm kiếm hay analytics pipeline, đã hoàn tất.

### 1.1. Một timeline có các mốc lệch nhau

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant A as App API
    participant Q as Job queue
    participant W as Worker
    participant D as Database
    C->>G: POST /v1/reports
    G->>A: Forward request
    A->>D: Tạo operation (queued)
    A->>Q: Ghi nhận/đăng công việc theo thiết kế
    A-->>G: 202 Accepted + operation ID
    G-->>C: 202 Accepted + status URL
    Note over C,A: HTTP exchange hoàn tất
    Q-->>W: Worker nhận job
    W->>D: Tạo báo cáo và lưu kết quả
    W->>D: Cập nhật operation=succeeded
    Note over W,D: Nghiệp vụ hoàn tất sau HTTP 202
    C->>A: GET /v1/operations/op-42
    A-->>C: 200 OK, status=succeeded
```

Sơ đồ minh họa kiến trúc; việc ghi operation và enqueue cần được thiết kế tránh mất job ở khoảng giữa hai bước (xem phần transactional outbox). Đường polling có thể tiếp tục đi qua gateway dù sơ đồ rút gọn.

### 1.2. HTTP request message khác HTTP exchange

Một **HTTP request message** là method + target + headers + content tùy chọn. Khi server xác định kết thúc request body, **phía gửi request đã hoàn tất**. Server vẫn có thể:

- Tiếp tục xác thực/phân quyền và xử lý nghiệp vụ.
- Trả `4xx` hoặc `5xx`, hoặc bắt đầu response thành công.
- Ghi database, đẩy job lên queue hoặc gọi dịch vụ ngoài.
- Trả phản hồi sớm ngay khi chưa đọc hết body (ví dụ từ chối upload quá lớn).

Một **HTTP exchange** gồm response tương ứng; response có thể có informational `1xx` trước final status. Chỉ nhận `100 Continue` hoặc `103 Early Hints` **không** có nghĩa đã có kết quả cuối. Với HTTP/2/HTTP/3, request và response nằm trên stream tương ứng; kết thúc một chiều truyền hay một stream **không đồng nghĩa** đóng TCP/QUIC connection.

### 1.3. Response body được đọc đủ cũng chưa nói hết nghiệp vụ

Ví dụ client nhận:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-42","status":"queued"}
```

Đây là bản minh họa message headers/body; khi truyền HTTP/1.1 thật cần framing hợp lệ, như `Content-Length` được tính từ **byte** body hoặc chunked coding. Client nhận đủ JSON đồng nghĩa **đã đọc xong representation của response 202**, không có nghĩa file báo cáo đã được tạo. Field `status: queued` mới là một **trạng thái nghiệp vụ** trong hợp đồng API.

## 2. Ba mô hình thực thi nghiệp vụ phổ biến

### 2.1. Đồng bộ: response xác nhận kết quả nghiệp vụ đã xử lý

Với `POST /v1/orders`, backend có thể tạo bản ghi đơn hàng trong transaction, sau đó trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":42,"status":"created"}
```

Theo **contract “tạo đơn hoàn tất”**, `201 Created` nói tài nguyên đã được tạo. Tuy nhiên, việc gửi email xác nhận hoặc đồng bộ search index có thể được thiết kế bất đồng bộ sau commit; API phải định nghĩa rõ điều gì thuộc “đã tạo” và điều gì là hậu xử lý.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant D as Database
    C->>A: POST /v1/orders
    A->>A: Validate + authorize
    A->>D: Transaction kiểm tra & tạo order
    D-->>A: Commit thành công, order #42
    A-->>C: 201 Created + Location
    Note over A,D: Resource đã được tạo theo hợp đồng API
```

**Trade-off:** kết quả trong một response dễ hiểu nhưng client phải chờ xử lý xong; tác vụ quá dài có thể chạm timeout ở client/proxy và chiếm tài nguyên. Không nên giữ HTTP exchange mở hàng phút chỉ vì chưa thiết kế cách theo dõi job.

### 2.2. Bất đồng bộ: HTTP chấp nhận, công việc tiếp tục sau response

Với tác vụ dựng báo cáo, chuyển đổi video, import dữ liệu hoặc lập chỉ mục:

```text
POST /v1/report-jobs
       │
       ▼
Validate + authenticate + ghi nhận lệnh
       │
       ├──── 202 Accepted + operation ID/status URL ────> Client
       │
       ▼
Queue / scheduler → worker xử lý → trạng thái cuối
```

`202 Accepted` nghĩa là **request đã được chấp nhận để xử lý, nhưng việc xử lý chưa được hoàn tất**. Nó là response có tính **không cam kết kết quả cuối**: việc xử lý có thể thất bại hoặc có thể chưa được thực hiện sau đó. HTTP **không cung cấp sẵn cơ chế** gửi “status cuối” của job về trên response `202` đã kết thúc; ứng dụng phải định nghĩa **status resource, polling, callback/webhook hoặc stream sự kiện**.

Đặc biệt, **202 không bảo đảm job đã được đưa vào hàng đợi bền vững** nếu ứng dụng không thiết kế như vậy. Độ bền của lời hứa “đã nhận” phải được mô tả trong contract và implementation (xem transactional outbox).

### 2.3. Trả kết quả trung gian: nghiệp vụ gồm nhiều giai đoạn

Một thao tác có thể có các giai đoạn:

```text
accepted → queued → running → uploading → succeeded
                           ├───────────────→ failed
                           └───────────────→ canceled
```

Các trạng thái trên là **trạng thái domain/operation**, không phải HTTP status code. Một request `GET /v1/operations/op-42` có thể trả **HTTP `200 OK`** cùng JSON `{"status":"running"}`. Số `200` chỉ cho biết **đọc trạng thái operation thành công**, không có nghĩa operation đã thành công.

Dùng kiểu dữ liệu hoặc tên field rõ ràng để tránh nhầm:

| Field | Cấp độ | Ví dụ |
| --- | --- | --- |
| `HTTP status` | Giao tiếp HTTP của một GET/POST | `202 Accepted`, `200 OK` |
| `operation.status` | Công việc nghiệp vụ | `queued`, `running`, `succeeded`, `failed` |
| `operation.resultUrl` | Vị trí kết quả sau khi hoàn tất | `/v1/reports/42` |
| `operation.error.code` | Lỗi domain của job | `SOURCE_FILE_UNAVAILABLE` |
| `operation.progress` | Tín hiệu tiến độ, có thể xấp xỉ | `65` (%), `processedRows` |
| `operation.updatedAt` | Thời điểm cập nhật status | ISO 8601 timestamp |

Một API có thể xử lý nhanh nhưng công việc chạy lâu; hoặc xử lý lâu trong request rồi cuối cùng trả kết quả. **Thời điểm HTTP kết thúc không quyết định mô hình nghiệp vụ**; chính thiết kế contract và commit boundary mới xác định điều đó.
## 3. Hiểu đúng HTTP status so với trạng thái nghiệp vụ

HTTP status đánh giá **một exchange cụ thể**. Business status mô tả **một operation có thể tồn tại qua nhiều exchanges**. Cùng con số “thành công” không thay thế được ranh giới này.

| HTTP response | Có thể hàm ý gì theo HTTP? | Không được mặc định suy ra |
| --- | --- | --- |
| `200 OK` | Request hiện tại thành công theo method; response có thể chứa representation. | Mọi downstream job đã chạy xong; nếu đây là GET trạng thái thì operation đã `succeeded`. |
| `201 Created` | Một hoặc nhiều tài nguyên đã được tạo khi hoàn tất request. | Email, webhook, indexing hoặc mọi side effects ngoài tài nguyên đã hoàn tất. |
| `202 Accepted` | Request đã được chấp nhận để xử lý nhưng xử lý chưa hoàn tất. | Job chắc chắn thành công, đã chạy, hay sẽ hoàn tất trước một hạn cố định. |
| `204 No Content` | Request thành công, không có response content. | Đây là “đang chạy nền”; `204` không mang ý nghĩa nhận job để xử lý sau. |
| `303 See Other` | Client có thể lấy representation khác bằng GET ở `Location`. | Nghiệp vụ tự hoàn tất chỉ vì redirect đã xảy ra. |
| `304 Not Modified` | Conditional retrieval/cache validation; không có response content. | Job có status “không thay đổi” hay HTTP request thất bại. |
| `400` / `401` / `403` / `422` | Request, xác thực/quyền hoặc content không được chấp nhận theo ngữ nghĩa và policy. | Job đã được tạo; có thể server từ chối trước khi enqueue. |
| `409 Conflict` | Request mâu thuẫn với trạng thái hiện tại. | Mọi `409` đều do một job trước đó thành công. |
| `429 Too Many Requests` | Vượt giới hạn yêu cầu. | Server đã đưa job vào queue thành công. |
| `500` / `502` / `503` / `504` | Một thành phần đã tạo HTTP response lỗi. | Server nghiệp vụ chắc chắn không thực hiện thay đổi dữ liệu. |

### 3.1. Khi nào nên trả `201`, khi nào trả `202`?

Xét endpoint tạo báo cáo:

- **`201 Created`**: khi **tài nguyên báo cáo đã được tạo** theo hợp đồng của endpoint, và `Location` định vị tài nguyên mới. Một số tác vụ phụ có thể tiếp tục sau đó, nhưng không được nói “báo cáo đã hoàn tất” nếu contract yêu cầu file báo cáo sẵn sàng mà vẫn chưa có.
- **`202 Accepted`**: khi **công việc tạo báo cáo đang chờ hoặc đang xử lý**, kết quả chưa sẵn sàng và API muốn client theo dõi operation.
- **`200 OK`**: có thể phù hợp nếu endpoint đồng bộ trả kết quả thành công mà không tạo tài nguyên mới, hoặc khi GET lấy **trạng thái** job thành công.
- **`204 No Content`**: phù hợp với một thao tác đã thành công và không cần response content, **không phải mã thay thế `202` vì không muốn gửi JSON**.

**Status phải phản ánh hợp đồng thực tế.** Không dùng `202` chỉ để “trả nhanh cho khỏi timeout” nếu server bỏ request sau đó mà không có cách theo dõi hoặc bảo đảm tối thiểu đã cam kết. Cũng không dùng `201` để hứa tài nguyên đã tạo khi hệ thống mới lên lịch xử lý.

### 3.2. Response `202` nên chứa gì?

HTTP không bắt buộc một JSON schema hay URL chuẩn duy nhất cho asynchronous job. Một **hợp đồng API đề xuất** có thể là:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store
Location: /v1/operations/op-42

{
  "operationId": "op-42",
  "status": "queued",
  "statusUrl": "/v1/operations/op-42",
  "submittedAt": "2026-11-29T03:00:00Z"
}
```

Trong ví dụ, `Location` được API **quy ước** để dẫn tới status resource. Đây là lựa chọn thiết kế phổ biến, **không phải** một chuẩn HTTP đảm bảo tất cả response `202` đều mang `Location` hoặc rằng `Location` bắt buộc chỉ tới job. API cũng có thể dùng field `statusUrl` hoặc header riêng được tài liệu hóa.

Lý do nên cung cấp một operation ID/status URL:

1. Client mất kết nối sau khi tạo job có thể **tìm lại operation** bằng ID hoặc idempotency key đã định.
2. Client có thể **theo dõi** thay vì giữ HTTP connection mở vô thời hạn.
3. Job có thể có trạng thái terminal và lỗi nghiệp vụ độc lập HTTP response `202` ban đầu.
4. Hệ thống có thể mở rộng workers, queue và retry mà không buộc client biết chi tiết triển khai.

Nếu sử dụng `Retry-After` để **gợi ý khoảng cách polling** trên `202`, đây phải là **quy ước được giải thích trong contract**, vì `Retry-After` không tự tạo một cơ chế polling/job status chuẩn cho mọi `202`. Giá trị có thể là giây hoặc HTTP-date theo quy tắc header; client cần giới hạn polling/backoff phù hợp.

### 3.3. GET status: `200` + trạng thái chạy dở

Request:

```http
GET /v1/operations/op-42 HTTP/1.1
Host: api.example.com
Accept: application/json

```

Response khi đang chạy:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-42",
  "status": "running",
  "progress": 65,
  "updatedAt": "2026-11-29T03:00:05Z"
}
```

Response khi đã hoàn tất:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-42",
  "status": "succeeded",
  "resultUrl": "/v1/reports/42"
}
```

Cả hai **GET status requests** đều có HTTP `200` vì retrieval thành công. Chỉ JSON `status` cho biết **business operation** đã xong hay chưa. Nếu operation thất bại, API có thể trả HTTP `200` cho GET status thành công cùng `{"status":"failed","error":...}`; đó là cách phân biệt **lỗi domain của job** với lỗi lấy status resource.

Một API khác có thể chọn biểu diễn errors hoặc status codes khác, nhưng phải công bố hợp đồng nhất quán. Nếu `GET /operations/op-42` trả `404`, đừng tự suy operation failed: có thể ID không tồn tại, đã hết retention, user không có quyền hoặc hệ thống cố ý ẩn tài nguyên.

### 3.4. Status terminal và cách lấy kết quả cuối

Một state machine tối giản:

```mermaid
stateDiagram-v2
    [*] --> queued: HTTP POST accepted
    queued --> running: Worker bắt đầu
    queued --> canceled: Hủy trước xử lý nếu hỗ trợ
    running --> succeeded: Kết quả đã được công bố
    running --> failed: Lỗi không thể hoàn tất theo policy
    running --> canceled: Cancellation thực sự được xác nhận
    succeeded --> [*]
    failed --> [*]
    canceled --> [*]
```

Trạng thái `queued`/`running` là **nonterminal**; `succeeded`/`failed`/`canceled` là **terminal** theo contract minh họa. Trong hệ thống thật có thể cần `retrying`, `waiting_for_input`, `partially_succeeded` hoặc `expired`, nhưng phải định nghĩa rõ nghĩa và các transition được phép.

Khi job succeeded, client có thể:

- Gọi `GET /v1/reports/42` theo `resultUrl` trả về.
- Nhận `303 See Other` từ một status endpoint tới tài nguyên kết quả nếu API chọn design đó.
- Nhận kết quả trực tiếp trong JSON status, nếu nhỏ và được phép.

**`303` không bắt buộc** cho asynchronous jobs; nó là một lựa chọn về điều hướng sang resource khác. Nếu kết quả là file lớn, trả URL download có xác thực và TTL phù hợp thường dễ quản lý hơn việc nhét file vào response status.

## 4. Thiết kế một hợp đồng job bất đồng bộ hoàn chỉnh

Một API đáng tin cần mô tả nhiều hơn “POST trả 202”.

### 4.1. Các routes tham khảo

| Method + path | Vai trò | Status và response điển hình |
| --- | --- | --- |
| `POST /v1/report-jobs` | Yêu cầu tạo báo cáo | `202` + operation ID nếu đã nhận để xử lý |
| `GET /v1/operations/{id}` | Đọc trạng thái/progress | `200` + JSON `queued/running/succeeded/failed` |
| `GET /v1/reports/{id}` | Đọc báo cáo hoàn tất | `200`, `206` hoặc status phù hợp |
| `POST /v1/operations/{id}/cancel` | Yêu cầu hủy theo contract | `202` nếu chỉ nhận yêu cầu hủy; `200`/`204` nếu đã xác nhận thành công, tùy contract |
| `GET /v1/operations` | Liệt kê operations có phân quyền | `200` + paginated results nếu API cung cấp |

Đây là **bộ routes do bài học đề xuất**, không phải đường dẫn chuẩn HTTP bắt buộc. Server cần chính sách authorization **theo từng operation/tài nguyên**, retention, pagination và rate limit riêng.

### 4.2. Polling đúng cách

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Jobs API
    participant W as Worker
    C->>A: POST /v1/report-jobs
    A-->>C: 202 + operationId=op-42
    loop Poll có giới hạn và backoff
        C->>A: GET /v1/operations/op-42
        A-->>C: 200 + status=queued/running
        Note left of C: Chờ theo API hint/backoff
    end
    W->>A: Cập nhật op-42=succeeded
    C->>A: GET /v1/operations/op-42
    A-->>C: 200 + status=succeeded + resultUrl
    C->>A: GET /v1/reports/42
    A-->>C: 200 + báo cáo
```

Một polling client tốt nên:

1. Có **deadline tổng** và giới hạn số lần kiểm tra, thay vì vòng lặp vô hạn.
2. Dùng backoff/jitter hoặc khoảng cách do API đề xuất; tránh nhiều client poll đồng loạt.
3. Xử lý `429` và `503` theo `Retry-After`/contract nếu có; lỗi GET status có thể tạm thời chứ không chứng minh job failed.
4. **Kết thúc khi thấy trạng thái terminal**, không phải chỉ khi nhận HTTP `200`.
5. Khi job `failed`, đọc **error code/reason** domain và hướng xử lý; có thể cần khởi tạo **operation mới** nếu retry được phép.
6. Khi job `canceled`, hiểu cancellation là **trạng thái đã xác nhận**, không suy từ việc caller đóng tab hay ngừng poll.
7. Bảo vệ quyền truy cập status/result URL; operation ID không nên được xem là bằng chứng quyền truy cập duy nhất khi dữ liệu nhạy cảm.

### 4.3. Timeout khi polling không có nghĩa job lỗi

Giả sử GET status timeout do network. Các khả năng:

- Job vẫn đang `running`, nhưng response của GET status không đến.
- Job vừa `succeeded`, nhưng lần polling hiện tại bị gián đoạn.
- Trạng thái chưa đồng bộ giữa các replicas/caches, nếu hệ thống có eventual consistency.
- Status service không sẵn sàng dù worker/job vẫn hoạt động.

Cách xử lý đúng là **retry GET status có kiểm soát** hoặc chờ lại, không tự gán operation `failed`. Nếu client hết thời gian theo dõi, trạng thái của **caller** là “ngừng chờ/chưa biết”, khác với trạng thái **operation**.

### 4.4. Progress và thời gian ước tính

Field `progress: 65` có thể là 65% số hàng đã xử lý hoặc 65% của một quy trình có trọng số. API cần nói rõ:

- Progress có **đơn điệu** hay có thể giảm sau retry/repartition?
- Có đo theo số items, bytes hay giai đoạn?
- Có thể không biết tổng, khi ấy trả `null`/không trả progress?
- `estimatedCompletionAt` là **ước lượng**, không phải cam kết chắc chắn.
- Terminal `succeeded` có nghĩa output đã lưu, đã publish, hay chỉ worker đã hoàn tất computation?

**Một thanh tiến độ 100% không tự chứng minh toàn bộ hệ thống đã công bố kết quả**, trừ khi contract gắn trạng thái terminal với điều kiện đó.

### 4.5. Retention, idempotency và quản lý tài nguyên

Một API cần trả lời:

- Operation ID tồn tại bao lâu, và sau khi hết hạn GET status sẽ trả gì?
- Nếu client gửi lại cùng yêu cầu với idempotency key, nhận lại **operation cũ** hay tạo mới?
- Nếu request body khác nhưng dùng cùng key, trả `409 Conflict` hay một lỗi khác?
- Ai được phép đọc/hủy operation và xem kết quả?
- Kết quả có giữ lại bao lâu, có URL tải về tạm thời hay token một lần không?
- Nếu job chạy lâu hơn request deadline, hạ tầng có tài nguyên/worker để thực thi độc lập không?

Nếu không định nghĩa những điểm này, việc chỉ trả `202` là chưa đủ để client xử lý nghiệp vụ bền vững.
## 5. “Đã ghi nhận job” phải có bảo đảm bền vững

Một lỗi kiến trúc thường gặp là API trả `202` ngay sau khi đặt một task vào **bộ nhớ của tiến trình web**. Nếu tiến trình khởi động lại trước lúc worker chạy, operation có thể biến mất, trong khi client đã nhận “accepted”.

Mức bảo đảm cần được xác định theo **hợp đồng**:

| Cách ghi nhận | Điều có thể được bảo đảm | Rủi ro còn lại |
| --- | --- | --- |
| Tạo `Thread`/`CompletableFuture` trong app, trả `202` | Task được lịch chạy trong tiến trình hiện tại | Process crash, deploy, resource exhaustion làm mất task |
| Gửi message tới broker có persistence, chờ **broker confirmation** theo thiết kế | Broker đã chấp nhận message theo mức bền vững cấu hình | Message có thể được phân phối lại, worker thất bại, consumer cần idempotency |
| Ghi operation record trong database | Có một status resource bền vững nếu commit thành công | Chưa chắc có worker nhận việc nếu không có cơ chế điều phối |
| Ghi **operation + outbox event** trong một transaction | Lệnh và bằng chứng cần dispatch cùng commit | Outbox publisher có thể retry; message delivery vẫn có thể trùng |
| Sử dụng workflow engine có trạng thái bền vững | Workflow có khả năng khôi phục theo semantics engine | Vẫn cần thiết kế retries, side effects và deduplication |

### 5.1. Failure window giữa DB và queue

Một cách sai dễ gặp:

```text
1. INSERT operation(op-42, queued) → DB commit
2. publish message "run op-42" → broker
3. return 202
```

Nếu process chết **sau bước 1 nhưng trước bước 2**, client có thể đọc operation `queued` mãi mà không job nào chạy. Nếu đổi thứ tự publish trước commit, worker có thể nhận message khi DB chưa có operation, hoặc DB commit thất bại sau publish.

**Transactional outbox** là mẫu thiết kế giải quyết khoảng hở trong trường hợp **DB transaction và broker không tham gia cùng một transaction phân tán**:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API server
    participant D as DB + outbox
    participant P as Outbox publisher
    participant Q as Message broker
    participant W as Worker
    C->>A: POST /v1/report-jobs
    A->>D: BEGIN; insert operation + outbox record; COMMIT
    D-->>A: Commit thành công
    A-->>C: 202 + operationId
    P->>D: Lấy outbox record chưa dispatch
    P->>Q: Publish message op-42
    Q-->>P: Ack publish theo hợp đồng broker
    P->>D: Đánh dấu đã publish
    Q->>W: Deliver job op-42
    W->>D: Xử lý và cập nhật trạng thái
```

Nếu publisher chết sau khi broker đã nhận message nhưng trước khi DB ghi nhận “published”, message **có thể được gửi lại**. Đây là một lý do quan trọng để worker phải **idempotent**, không phải bằng chứng outbox tạo “exactly-once processing”. Outbox tăng khả năng **không làm mất ý định công việc** qua failure windows, nhưng vẫn cần monitoring, retry và cơ chế xử lý poison messages.

### 5.2. At-least-once delivery và xử lý trùng

Nhiều message brokers/queues có cơ chế **at-least-once delivery**: nếu worker xử lý xong nhưng chưa xác nhận message thì broker có thể gửi lại. Ví dụ:

```text
Broker → Worker A: run op-42
Worker A: hoàn tất ghi file, cập nhật DB
Worker A: crash trước message ack
Broker → Worker B: run op-42 lần nữa
```

Nếu Worker B ghi lại file theo tên khác và gửi email hai lần, hệ thống có **duplicate side effects**. Cần dùng:

- Operation ID/command ID ổn định để **deduplicate**.
- Transaction hoặc conditional update để chỉ một worker nhận quyền chuyển trạng thái phù hợp (khi cần).
- Thiết kế side effect idempotent, ví dụ ghi kết quả theo một khóa tài nguyên ổn định, kiểm tra trạng thái trước phát hành.
- Idempotency key khi gọi dịch vụ ngoài có hỗ trợ; không tự tin một message đã được nhận chỉ một lần.
- Retry với giới hạn/backoff, dead-letter queue hoặc trạng thái `failed` có thể điều tra.

**Không đồng nhất message delivery với business completion.** Broker ack có thể có nghĩa worker đã xác nhận xử lý message theo protocol broker, nhưng operation có thể còn chờ tác vụ khác tùy kiến trúc.

### 5.3. Transaction commit là một mốc, không phải toàn bộ thế giới

Ngay cả khi DB commit `orders` thành công, các hệ thống phụ có thể vẫn ở trạng thái cuối chưa đồng bộ:

```text
DB order created            → đã commit
Search index                → đang cập nhật
Email notification          → đang chờ gửi
Warehouse reservation       → cần xác nhận từ hệ thống khác
Analytics event             → sẽ được xử lý sau
```

Contract `201 Created` có thể hợp lệ khi **tài nguyên chính đã được tạo**, còn các side effects phụ được mô tả là eventual. Nhưng nếu endpoint hứa **“đặt hàng và giữ tồn kho thành công”**, không được báo thành công cuối cùng khi bước giữ tồn kho bắt buộc chưa được xác nhận.

**Phân ranh giới kết quả theo business invariant**, không theo số bước code đã được chạy. Có thể dùng saga/compensation khi tác vụ liên quan nhiều dịch vụ không có distributed ACID transaction, nhưng compensation **không tự biến các side effects đã công bố thành chưa từng xảy ra**.

## 6. Idempotency: client không được nhân đôi công việc chỉ vì mất response

Một request POST thường là **non-idempotent theo mặc định**. Nếu client gửi lặp lại sau timeout, hệ thống có thể tạo hai đơn/ hai giao dịch. Trong mô hình bất đồng bộ, client không chỉ có nguy cơ lặp **thao tác tạo job**, mà worker còn có nguy cơ lặp **thực thi job**.

### 6.1. Hai lớp idempotency cần phân biệt

| Lớp | Tình huống | Cần cơ chế gì? |
| --- | --- | --- |
| **API submission** | Client gửi lại `POST /v1/report-jobs` vì không thấy `202` | Idempotency key/command ID để trả lại cùng operation khi request lặp |
| **Worker execution** | Queue gửi lại `run op-42` sau crash/ack timeout | Dedup/conditional processing, side effects idempotent, status bền vững |

Đặt header `Idempotency-Key` là một cách phổ biến ở API, nhưng **header tự thân không bảo đảm** server hỗ trợ hoặc bảo đảm exactly once. Contract cần nêu:

1. **Phạm vi key:** theo tenant/user/endpoint hoặc resource type nào?
2. **Thời gian giữ key:** bao lâu client có thể retry an toàn?
3. **So sánh request:** cùng key nhưng body khác có bị từ chối không?
4. **Đồng thời:** hai yêu cầu cùng key đến cùng lúc được xử lý atomic thế nào?
5. **Kết quả replay:** trả lại `202` cùng operation ID, hay trả trạng thái hiện tại?
6. **Lỗi và hết hạn:** khi dữ liệu idempotency đã hết TTL, client cần làm gì?

Ví dụ contract:

```http
POST /v1/report-jobs HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: tenant-7-req-abc

{"reportType":"monthly","month":"2026-11"}
```

Nếu lần đầu được chấp nhận và tạo `op-42`, một request retry **cùng key và cùng body** trong phạm vi được hỗ trợ có thể nhận lại `op-42`, không tạo `op-43`. Nếu cùng key nhưng body khác, API có thể trả `409 Conflict` theo chính sách đã công bố.

**Không lưu idempotency state chỉ trong memory của một instance** nếu clients có thể được load balance qua nhiều instances hoặc tiến trình có thể restart mà cần bảo đảm mạnh.

### 6.2. Lost response sau commit: tình huống nguy hiểm nhất

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant A as API
    participant D as Database
    C->>P: POST /payments + key=pay-77
    P->>A: Forward POST
    A->>D: Tạo giao dịch, lưu kết quả theo key
    D-->>A: Commit thành công
    A--xP: Upstream reset trước khi response tới
    P-->>C: 502/504 nếu còn có thể tạo response
    Note left of C: Không biết giao dịch đã thành công hay chưa
    C->>P: Retry cùng key khi API cho phép
    P->>A: Forward request retry
    A->>D: Tìm key đã commit
    D-->>A: Kết quả có sẵn
    A-->>C: Kết quả theo contract, không tạo trùng
```

Sơ đồ giả định **server triển khai idempotency store và transaction phù hợp**. Nếu một proxy đã gửi headers cho client rồi mất upstream response, client có thể chỉ nhận **truncated body/reset**, không nhất thiết có một `502`/`504` mới. Đáng chú ý: **proxy timeout không chứng minh thanh toán chưa xảy ra**.

### 6.3. GET status thường an toàn để hỏi lại, POST tạo job không mặc định

- `GET /operations/{id}` nên được thiết kế **safe** (không tạo job mới) và idempotent về ý nghĩa HTTP, phù hợp polling có giới hạn.
- `POST /report-jobs` thay đổi trạng thái; retry chỉ khi có contract idempotency/command ID hoặc quy trình tra cứu trạng thái.
- `PUT`/`DELETE` idempotent theo hiệu ứng dự định ở HTTP semantics, nhưng vẫn cần xem concurrency, version/preconditions và side effects thực tế.
- `PATCH` không được mặc định idempotent; cần API contract cụ thể nếu muốn retry.

Khi client nhận `429` hoặc `503` và `Retry-After`, việc chờ rồi gửi lại **vẫn phải tuân thủ idempotency**. `Retry-After` không tự biến POST thành an toàn để lặp.

## 7. Disconnect, timeout và cancel không có nghĩa rollback

Một người dùng đóng tab trình duyệt khi request đang chạy. Client có thể hủy HTTP stream hoặc đóng socket. Tác động tới nghiệp vụ phụ thuộc **lúc xảy ra hủy và cách hệ thống truyền cancellation**.

### 7.1. Ba khả năng sau khi client disconnect

1. **Request chưa tới server:** có thể không có nghiệp vụ nào xảy ra, nhưng client khó chứng minh điều đó chỉ từ timeout.
2. **Server đã nhận request, chưa commit:** nếu có cancellation propagation và transaction xử lý thích hợp, server có thể hủy một phần công việc; cũng có thể tiếp tục.
3. **Server đã commit hoặc enqueue job:** đóng connection không tự đảo ngược dữ liệu/job. Công việc có thể hoàn tất sau khi client không còn chờ.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    participant D as Database
    C->>A: POST /v1/report-jobs
    A->>D: Commit operation + outbox
    A-->>C: 202 Accepted
    C--xA: Người dùng đóng tab / kết nối bị hủy
    A->>W: Job vẫn được worker nhận
    W->>D: Tạo báo cáo và cập nhật succeeded
    Note over C,W: Kết nối HTTP đã đóng không phải lệnh hủy job
```

### 7.2. Timeout nào đang hết hạn?

| Timeout hoặc sự kiện | Phạm vi | Không được mặc định suy ra |
| --- | --- | --- |
| **Client connect timeout** | Không mở được TCP/QUIC connection đúng hạn | Backend đã trả HTTP status |
| **Client request/read timeout** | Không nhận response/byte đúng thời hạn | Backend chưa nhận hoặc chưa xử lý POST |
| **Gateway `504`** | Gateway không nhận upstream response kịp và còn tạo được HTTP response | Upstream DB transaction đã rollback |
| **Server handler deadline** | Handler bị giới hạn thời gian thực thi | Work đã enqueue được hủy theo |
| **Worker execution timeout** | Một job attempt vượt hạn theo worker | Operation sẽ không retry hoặc không có side effects |
| **HTTP/2 `RST_STREAM`/QUIC `RESET_STREAM`** | Một stream bị hủy/reset | Toàn bộ connection và business operation đều bị hủy |

Khi client không nhận được HTTP response, đừng tự điền `504` vào log như thể server đã trả mã đó. HTTP status chỉ tồn tại khi một thành phần HTTP thực sự tạo và truyền response theo giao thức.

### 7.3. Hủy job cần một API và state machine riêng

Nếu người dùng muốn hủy tác vụ, hãy phân biệt:

- **Dừng chờ trên client:** bỏ polling, hủy request GET trạng thái, đóng tab.
- **Yêu cầu hủy operation:** gọi endpoint riêng, ví dụ `POST /operations/{id}/cancel`.
- **Worker xác nhận canceled:** công việc chưa bắt đầu hoặc đã dừng tại điểm an toàn theo contract.
- **Không thể hủy:** job đã succeeded, đang commit thao tác không thể hoàn tác, hoặc hệ thống từ chối vì policy.

Một request hủy có thể trả `202 Accepted` nếu mới **nhận ý định hủy**, trong khi operation vẫn `running`; không gán `canceled` trước khi worker thực sự xác nhận. Sau khi một payment đã capture, một thao tác “hủy” có thể cần **refund/compensating action** riêng, chứ không thể đảo ngược commit bằng việc đóng socket.
## 8. Connection, HTTP framing và job có vòng đời riêng

Một TCP/QUIC connection có thể phục vụ nhiều HTTP exchanges; một job có thể sống **lâu hơn các exchange và kết nối đã tạo ra nó**.

| Giai đoạn transport/HTTP | Ranh giới kết thúc | Điều **không** được suy ra |
| --- | --- | --- |
| HTTP/1.1 request có `Content-Length` | Server nhận đủ số byte content | Handler đã xong nghiệp vụ |
| HTTP/1.1 response chunked | Client nhận terminating chunk/trailers hợp lệ | Job sau response `202` đã thành công |
| HTTP/1.1 keep-alive | Có thể gửi request sau trên TCP connection cũ | TCP connection là định danh job |
| HTTP/2 stream | `END_STREAM` theo đúng state/framing | DB transaction tự commit hoặc rollback |
| HTTP/3 request stream | QUIC stream FIN theo quy tắc HTTP/3 | QUIC connection phải đóng hoặc job kết thúc |
| HTTP/2 `RST_STREAM`/QUIC `RESET_STREAM` | Stream bị reset | Mọi worker và side effects đã bị hủy |
| TCP FIN/RST/QUIC `CONNECTION_CLOSE` | Connection transport đóng/reset | Operation bền vững đã bị xóa |

Đừng dùng `Connection: close` để diễn tả yêu cầu hủy job. Field này là connection-specific của HTTP/1.1, không phải lệnh nghiệp vụ và không được truyền nguyên vào HTTP/2/3. Thay vào đó, dùng operation API riêng nếu hệ thống hỗ trợ cancellation.

### 8.1. Upload hoàn tất, job import vẫn có thể chưa bắt đầu

Một request upload file 2 GB có thể hoàn tất truyền body, sau đó server trả `202` để bắt đầu virus scanning/import/transcoding. Cần tách ít nhất:

```text
Upload complete
    → server đã lưu input và ghi operation
    → HTTP 202 Accepted + operation ID
    → queued
    → scanning
    → importing
    → succeeded / failed
```

**Thanh tiến trình upload 100% không xác nhận file đã được xử lý thành công.** Proxy có thể buffer body, server có thể chưa kiểm tra checksum, worker có thể thất bại sau đó. Với upload lớn, queue thường chỉ cần tham chiếu đến object đã lưu bền vững, không nên mặc định chứa toàn bộ file trong message.

### 8.2. TTFB và thời gian hoàn tất job không phải một số

Ví dụ giả định:

```text
t=0ms       Client POST /report-jobs
t=40ms      Server nhận đủ request
t=65ms      Commit operation + outbox
t=85ms      Client đọc xong HTTP 202
t=110ms     Worker bắt đầu
t=3500ms    Worker công bố succeeded
t=3700ms    Client polling thấy succeeded
```

**Submission HTTP latency** khoảng 85 ms. **Job execution duration** khoảng 3390 ms tính từ worker bắt đầu tới công bố, còn **observable completion latency** khoảng 3700 ms với chu kỳ polling này. Không tuyên bố “báo cáo tạo xong trong 85 ms” khi chỉ có response `202`.

Một GET status có thể dùng cùng HTTP/1.1 persistent connection hoặc mở stream trên cùng HTTP/2/HTTP/3 connection đã gửi POST. **Connection reuse giúp giảm chi phí vận chuyển, không thay thế workflow state.**

## 9. Nhận thông báo hoàn tất: polling, SSE và webhook

Không nên buộc một response POST đầu tiên mở mãi để báo mọi thay đổi tiến độ. Có thể lựa chọn:

| Cơ chế | Cách hoạt động | Điểm cần quản lý |
| --- | --- | --- |
| **Polling** | Client lặp `GET /operations/{id}` có backoff | Rate limits, deadlines, terminal states, retention |
| **SSE** | Client subscribe một HTTP response `text/event-stream` dài hạn | Reconnect, event IDs, state bền vững, stream reset |
| **Webhook** | Server gửi **HTTP request mới** đến callback endpoint của consumer | Authentication, retry, duplicate events, SSRF bảo vệ URL |
| **WebSocket/push** | Kênh cập nhật hai chiều hoặc do bên phục vụ đẩy | Reconnect, auth, snapshot/reconciliation |

### 9.1. SSE stream kết thúc khác job terminal

Client có thể gọi:

```http
GET /v1/operations/op-42/events HTTP/1.1
Host: api.example.com
Accept: text/event-stream

```

Server phát nội dung SSE:

```text
event: progress
data: {"status":"running","progress":50}

event: completed
data: {"status":"succeeded","resultUrl":"/v1/reports/42"}

```

Một subscription có thể trả **HTTP `200 OK`** ngay khi stream được thiết lập dù job đang chạy. `200` ở đây nghĩa subscription thành công, **không** nghĩa operation succeeded. Nếu SSE bị ngắt trước event `completed`, client có thể reconnect hoặc hỏi status; **stream reset không tự biến job thành failed**.

### 9.2. Webhook là HTTP exchange mới

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Jobs API
    participant W as Worker
    C->>A: POST /report-jobs + callback
    A-->>C: 202 + operation ID
    W->>W: Tạo kết quả, cập nhật succeeded
    W->>C: POST /webhooks/report-completed
    C->>C: Validate signature, dedup, persist event
    C-->>W: 2xx acknowledgment
    Note over C,W: Webhook KHÔNG phải response thứ hai của POST ban đầu
```

Webhook cần bảo vệ:

- **Xác thực nguồn** bằng chữ ký và kiểm tra timestamp/replay theo contract, hoặc mTLS khi phù hợp.
- **Event ID/deduplication** vì delivery có thể at-least-once hoặc retry sau timeout.
- **Chống SSRF** khi callback URL do khách hàng cung cấp: chỉ cho phép đích hợp lệ, kiểm tra redirect/DNS/network policy.
- **Ack sau mức ghi nhận bền vững đã cam kết**: receiver trả `2xx` khi có thể nhận trách nhiệm xử lý tiếp.
- **Retry/backoff, dead letter và reconciliation**: mất callback không làm job tự quay lại running; dùng GET status khi cần đối soát.

Một webhook trả HTTP `200` không chứng minh người dùng đã mở giao diện hoặc email đã tới inbox. **Business completion** và **notification delivery/consumption** tiếp tục là các mốc độc lập.

### 9.3. Quyết định sử dụng

Nếu client chỉ cần biết trạng thái cuối, **polling GET** đơn giản và dễ retry. Nếu UI cần tiến độ liên tục, **SSE** phù hợp khi có fallback GET status. Nếu consumer là service không thể mở kết nối chờ, **webhook** hữu ích, nhưng phải triển khai auth, duplicate handling và reconciliation. Các hệ thống quan trọng nên dùng **operation state bền vững làm nguồn sự thật**, coi push là kênh thông báo bổ sung.

## 10. Log và tracing: tìm mốc hoàn tất thực sự

Để phân biệt HTTP với nghiệp vụ, hãy theo dõi **request ID, operation ID, queue message ID, worker attempt ID, transaction ID** và trạng thái.

Ví dụ trace giả định:

```text
request_id=req-17  operation_id=op-42

API:
  ingress.POST /v1/report-jobs      +0ms
  authentication/validation        +8ms
  operation+outbox commit         +34ms
  response 202 complete           +58ms

Outbox publisher:
  event claimed                   +80ms
  broker publish ack              +95ms

Worker:
  attempt #1 begins              +130ms
  result stored                 +2870ms
  operation succeeded           +2890ms

Consumer:
  GET status=succeeded          +3070ms
```

Dòng `response 202 complete +58ms` đo **HTTP submission**, không phải “job duration = 58ms”. Các giá trị từ nhiều processes cần clock alignment/tracing phù hợp; đừng lấy hai timestamp từ các đồng hồ không đồng bộ rồi trừ vô điều kiện.

### 10.1. Dấu hiệu và ý nghĩa

| Quan sát | Điều đã biết | Điều vẫn phải kiểm tra |
| --- | --- | --- |
| Client nhận `202` | API công bố đã chấp nhận request | Job đang queued/running? Đã được ghi nhận bền vững? |
| GET status trả `200` + `running` | Đọc resource thành công | Job chưa terminal |
| GET status trả `200` + `failed` | Trạng thái job là lỗi domain | Nguyên nhân, retries, compensation |
| Client nhận `201` | Resource được công bố đã tạo theo contract | Side effects phụ đã hoàn tất chưa? |
| Client POST read timeout | Response chưa tới đúng hạn | Server đã enqueue/commit hay chưa? |
| Proxy `504` | Gateway timeout khi chờ upstream | App có thể vẫn xử lý hoặc đã commit |
| HTTP/2 stream reset | Stream lỗi/hủy | Worker state/transaction có tiếp tục không? |
| User đóng tab | Client ngừng chờ | Job có bị cancel theo API không? |
| Worker log `completed` | Worker attempt tuyên bố xong | Operation store đã commit terminal và result đã publish? |
| GET status trả `404` | Không đọc được status resource | ID, quyền, TTL hay missing resource? |

### 10.2. Nguồn sự thật và cập nhật trạng thái

Một **operation store bền vững** với các transition được kiểm soát thường thích hợp làm nguồn trạng thái. Worker cần tránh stale attempt cập nhật `running` đè lên `succeeded` và tránh đánh dấu `succeeded` **trước** khi kết quả bắt buộc đã được commit/publish.

Cache/proxy có thể giữ response status cũ; với operation state đang thay đổi nhanh, thường dùng `Cache-Control: no-store` hoặc chiến lược cache/revalidation được thiết kế rõ. **Một dòng log thành công hoặc webhook `2xx` không thay thế được dữ liệu trạng thái có thể truy vấn và kiểm chứng.**
## 11. Lab Java: `202` được trả trước khi worker hoàn tất

Lab sau dùng **JDK 11+** và `com.sun.net.httpserver.HttpServer` để mô phỏng một API bất đồng bộ. Nó **chỉ dùng RAM**, không có queue bền vững, transaction, authentication, idempotency, giới hạn payload, retry hay cancellation production. Restart JVM sẽ mất operations. Không dùng ví dụ này làm mẫu triển khai hệ thống thật.

Các endpoints:

| Endpoint | Ý nghĩa |
| --- | --- |
| `POST /jobs` với body text `generate` | Tạo operation rồi trả `202 Accepted` và status URL |
| `GET /operations/{id}` | HTTP `200` với JSON trạng thái job |
| `GET /results/{id}` | `200` nếu succeeded; `409` nếu chưa sẵn sàng |

### 11.1. Tạo `AsyncJobLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class AsyncJobLab {
    static final ConcurrentMap<String, Job> jobs =
            new ConcurrentHashMap<>();
    static final AtomicInteger seq = new AtomicInteger();
    static final ExecutorService workers =
            Executors.newFixedThreadPool(2);

    static class Job {
        final String id;
        volatile String status = "queued";
        Job(String id) { this.id = id; }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        server.setExecutor(Executors.newCachedThreadPool());
        server.createContext("/jobs", AsyncJobLab::submit);
        server.createContext("/operations", AsyncJobLab::status);
        server.createContext("/results", AsyncJobLab::result);
        server.start();
        System.out.println("Lab listening on 127.0.0.1:8080");
    }

    static void submit(HttpExchange x) throws IOException {
        try {
            if (!"/jobs".equals(x.getRequestURI().getPath())) {
                respond(x, 404, "{\"error\":\"not_found\"}", null);
                return;
            }
            if (!"POST".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "POST");
                respond(x, 405, "{\"error\":\"use_post\"}", null);
                return;
            }
            String input = new String(
                    x.getRequestBody().readAllBytes(),
                    StandardCharsets.UTF_8);
            if (!"generate".equals(input.trim())) {
                respond(x, 400, "{\"error\":\"invalid_body\"}", null);
                return;
            }

            String id = "op-" + seq.incrementAndGet();
            Job job = new Job(id);
            jobs.put(id, job);
            workers.submit(() -> runJob(job));

            String json = "{\"operationId\":\"" + id
                    + "\",\"statusUrl\":\"/operations/" + id + "\"}";
            respond(x, 202, json, "/operations/" + id);
        } finally {
            x.close();
        }
    }

    static void status(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                respond(x, 405, "{\"error\":\"use_get\"}", null);
                return;
            }
            String id = parseId(x, "/operations/");
            Job job = id == null ? null : jobs.get(id);
            if (job == null) {
                respond(x, 404, "{\"error\":\"not_found\"}", null);
                return;
            }
            String json = "{\"operationId\":\"" + job.id
                    + "\",\"status\":\"" + job.status + "\"";
            if ("succeeded".equals(job.status)) {
                json += ",\"resultUrl\":\"/results/" + job.id + "\"";
            }
            respond(x, 200, json + "}", null);
        } finally {
            x.close();
        }
    }

    static void result(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                respond(x, 405, "{\"error\":\"use_get\"}", null);
                return;
            }
            String id = parseId(x, "/results/");
            Job job = id == null ? null : jobs.get(id);
            if (job == null) {
                respond(x, 404, "{\"error\":\"not_found\"}", null);
            } else if (!"succeeded".equals(job.status)) {
                respond(x, 409, "{\"error\":\"not_ready\"}", null);
            } else {
                respond(x, 200,
                        "{\"report\":\"ready\",\"operationId\":\""
                                + id + "\"}", null);
            }
        } finally {
            x.close();
        }
    }

    static String parseId(HttpExchange x, String prefix) {
        String path = x.getRequestURI().getPath();
        if (!path.startsWith(prefix)) return null;
        String id = path.substring(prefix.length());
        return id.matches("op-[0-9]+") ? id : null;
    }

    static void runJob(Job job) {
        job.status = "running";
        try {
            Thread.sleep(2500);  // Mô phỏng xử lý 2,5 giây
            job.status = "succeeded";
            System.out.println("Completed " + job.id);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            job.status = "failed";
        }
    }

    static void respond(
            HttpExchange x, int code, String json, String location)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.getResponseHeaders().set("Cache-Control", "no-store");
        if (location != null) {
            x.getResponseHeaders().set("Location", location);
        }
        x.sendResponseHeaders(code, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

**Đọc code theo đúng vòng đời:**

1. `submit()` tạo operation và lên lịch job, sau đó **gửi `202` mà không chờ `runJob()` hoàn tất**.
2. Worker có thể đã chuyển từ `queued` sang `running` trước lúc client đọc `202`; `202` không bắt buộc là snapshot trạng thái hàng đợi ngay tại client.
3. `status()` trả HTTP `200` với `status=running` hoặc `succeeded`. Chỉ status resource có dữ liệu terminal cho biết job đã xong.
4. `result()` chỉ công bố kết quả khi succeeded. `409` ở lab là lựa chọn contract cho “chưa sẵn sàng”, không phải quy tắc HTTP bắt buộc cho mọi API.
5. `volatile` giúp các threads **trong cùng JVM** quan sát trạng thái; không tạo persistence/atomic transaction.
6. **Hai POST sẽ tạo hai jobs.** Lab chưa có idempotency key, dedup, durable queue hay transactional outbox, vì vậy không mô phỏng bảo đảm production.
7. `readAllBytes()` chỉ hợp lý với body nhỏ của lab; production cần giới hạn kích thước/thời gian và streaming.
8. Server chỉ bind loopback `127.0.0.1`; nó sử dụng HTTP/1.1 đơn giản, không HTTPS/mTLS/HTTP/2/HTTP/3.

### 11.2. Chạy lab

Tạo tệp `AsyncJobLab.java` trong thư mục thực hành của người học rồi chạy:

```bash
javac AsyncJobLab.java
java AsyncJobLab
```

JDK phải cung cấp module `jdk.httpserver`; với môi trường modular tùy cấu hình, có thể thêm `--add-modules jdk.httpserver` khi thích hợp. Nếu port 8080 đang bị dùng, thay port trong source và các URL thử. Lab không cần kết nối Internet.
## 12. Thực hành curl: HTTP `202` kết thúc trước job

Khi lab chạy ở `http://127.0.0.1:8080`, hãy mở terminal khác và quan sát lần lượt.

**Linux/macOS:**

```bash
# Tạo operation. Response trả 202 và statusUrl.
curl -i -X POST http://127.0.0.1:8080/jobs \
  -H 'Content-Type: text/plain' \
  --data-binary 'generate'

# Giả sử operationId = op-1; hỏi trạng thái ngay và vài giây sau.
curl -i http://127.0.0.1:8080/operations/op-1
curl -i http://127.0.0.1:8080/operations/op-1

# Lấy kết quả sau khi succeeded; nếu gọi quá sớm có thể nhận 409.
curl -i http://127.0.0.1:8080/results/op-1

# ID không tồn tại.
curl -i http://127.0.0.1:8080/operations/op-999
```

**Windows PowerShell:**

```powershell
curl.exe -i -X POST "http://127.0.0.1:8080/jobs" -H "Content-Type: text/plain" --data-binary "generate"
curl.exe -i "http://127.0.0.1:8080/operations/op-1"
curl.exe -i "http://127.0.0.1:8080/results/op-1"
```

`curl.exe` tránh alias `curl` của một số phiên bản PowerShell. Hai lần POST trong lab tạo hai operations riêng: **demo chưa có idempotency**, nên không tự retry POST như thể an toàn.

| Quan sát | HTTP status | Diễn giải |
| --- | --- | --- |
| POST `generate` | `202 Accepted` | Handler đã tạo job in-memory và lên lịch worker; chưa chờ xong |
| GET operation đang running | `200 OK` | Status endpoint trả về thành công; nghiệp vụ chưa hoàn tất |
| GET operation succeeded | `200 OK` | Operation terminal theo hợp đồng demo |
| GET result quá sớm | `409 Conflict` | Kết quả chưa sẵn sàng, là lựa chọn contract của lab |
| GET result sau succeeded | `200 OK` | Có representation của kết quả |
| GET operation không tồn tại | `404 Not Found` | Không tìm thấy job trong memory |
| POST body khác `generate` | `400 Bad Request` | Submission không được chấp nhận |

Nếu thao tác gõ lệnh chậm hơn 2,5 giây, GET đầu có thể đã thấy `succeeded`. Đó là hành vi hợp lệ: **202 được phát trước khi handler đợi worker kết thúc**, nhưng worker có thể hoàn tất trước lúc bạn tự tay poll.

### 12.1. Đo submission time nhưng không gọi nhầm là job duration

**Linux/macOS:**

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  -X POST http://127.0.0.1:8080/jobs \
  -H 'Content-Type: text/plain' \
  --data-binary 'generate'
```

**Windows PowerShell:**

```powershell
curl.exe -sS -o NUL -w 'status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total}\n' -X POST "http://127.0.0.1:8080/jobs" -H "Content-Type: text/plain" --data-binary "generate"
```

`time_total` của POST đo **HTTP submission transfer**, không phải thời gian job xử lý. Muốn biết lúc job completed, phải đo từ operation creation tới terminal state qua status/log/telemetry. Polling có thể phát hiện kết quả **muộn hơn** mốc worker thực sự hoàn tất.

Nếu lab server chưa chạy, lỗi kết nối không phải HTTP `404`. Nếu port đã bị chiếm, sửa port trong server và mọi URL thử. Chỉ chạy trên máy học tập, không sử dụng endpoint chứa dữ liệu nhạy cảm.

## 13. Case study: cùng một response nhưng các kết quả khác nhau

### 13.1. `202` thành công rồi job biến mất sau restart

API dùng in-memory queue, trả `202`. Ngay sau đó app restart; job chưa được persist và không chạy.

**Phân tích:** HTTP exchange thành công **không bảo đảm durable acceptance**. Nếu contract hứa operation tồn tại sau response, cần operation store bền vững + queue/outbox hoặc workflow engine thay vì chỉ gọi `ExecutorService.submit()` rồi trả.

### 13.2. Gateway `504` nhưng database đã commit

Client gửi `POST /orders`, app tạo đơn, gateway chờ upstream quá hạn rồi trả `504`.

**Phân tích:** HTTP `504` không chứng minh commit đã rollback. Nếu client gửi lại POST mà server không hỗ trợ idempotency, có thể tạo đơn trùng. Cần operation/transaction ID, query status và retry policy theo contract.

### 13.3. GET status nhận `200` với `failed`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"operationId":"op-42","status":"failed",
 "error":{"code":"SOURCE_FILE_UNAVAILABLE"}}
```

**Phân tích:** HTTP GET status **thành công**; operation **thất bại**. Client phải kiểm tra JSON `status` và domain error, không tuyên bố job succeeded vì `200`.

### 13.4. Webhook đến hai lần

Worker hoàn tất operation, gửi callback; consumer xử lý thành công nhưng HTTP acknowledgment bị mất; sender retry cùng event.

**Phân tích:** Webhook delivery có thể lặp. Consumer cần xác thực callback, deduplicate event ID và thực hiện side effects idempotent. Hai HTTP callback exchanges không chứng minh business operation đã chạy hai lần.

### 13.5. Yêu cầu cancel đến sau khi worker commit

UI gọi `POST /operations/op-42/cancel` khi worker đã công bố kết quả.

**Phân tích:** Đã nhận **yêu cầu hủy** không đồng nghĩa hủy đã thành công. API cần định nghĩa conflict/too-late và compensation nếu side effect không đảo ngược được; không sửa trạng thái thành `canceled` để làm đẹp UI.

### 13.6. `201 Created` nhưng email xác nhận đến trễ

Order DB commit trước `201`, notification queue gửi email 30 giây sau.

**Phân tích:** Nếu contract chỉ hứa **đơn hàng đã được tạo**, `201` đúng; nếu contract hứa email cũng được gửi, cần thể hiện trạng thái phụ hoặc chờ điều kiện bắt buộc. Ranh giới nghiệp vụ phải rõ, không dựa trên số bước code.

### 13.7. Stream reset sau khi POST đã tới backend

Client gửi request qua HTTP/2 rồi nhận `RST_STREAM`. App có thể vẫn đang gọi payment gateway.

**Phân tích:** Stream reset không thay thế transaction rollback. Phải điều tra request ID, business ID, trạng thái commit và API retry policy trước khi gửi POST lần nữa.
## 14. Câu hỏi tự kiểm tra

### Câu 1. Client nhận `202 Accepted` trong 70 ms, có thể kết luận job đã hoàn tất trong 70 ms?

**Không.** `202` xác nhận request được chấp nhận để xử lý theo semantics HTTP, nhưng processing chưa hoàn tất. Cần xem operation state terminal hoặc kết quả công bố theo contract.

### Câu 2. HTTP `200` từ `GET /operations/op-42` có chứng minh operation succeeded?

**Không.** Nó chỉ thể hiện GET status thành công; body có thể là `{"status":"running"}` hoặc `{"status":"failed"}`.

### Câu 3. Khi nào `201 Created` thích hợp hơn `202 Accepted`?

Khi endpoint đã **tạo xong tài nguyên theo hợp đồng** trước lúc response. `202` phù hợp khi việc xử lý yêu cầu còn chưa hoàn tất và cần cơ chế theo dõi.

### Câu 4. Client mất response sau POST, có thể mặc định retry POST không?

**Không.** App có thể đã commit hoặc enqueue job. Cần idempotency key/command ID thực sự được backend hỗ trợ hoặc API tra trạng thái trước khi retry.

### Câu 5. TCP connection bị đóng thì worker đang chạy có tự dừng?

**Không nhất thiết.** Worker có thể độc lập connection. Cancellation propagation phải được thiết kế; job đã commit không tự rollback.

### Câu 6. Server trả `204 No Content` có ý nghĩa “đang xử lý nền, chưa có JSON” không?

**Không.** `204` là thành công nhưng không có response content; nếu nhận để xử lý sau mà chưa hoàn tất, `202` thường phản ánh ngữ nghĩa rõ hơn.

### Câu 7. Broker gửi lại cùng message có nghĩa client đã POST hai lần?

**Không.** Broker at-least-once delivery có thể gửi trùng một job do worker crash/ack timeout. Cần idempotency tại worker riêng với idempotency của API submission.

### Câu 8. Trong DB transaction, đã insert operation rồi process chết trước khi publish queue. Có an toàn không?

**Không tự động.** Operation có thể kẹt `queued`. Transactional outbox hoặc workflow engine bền vững giúp giảm failure window, nhưng còn cần publisher retry và idempotent worker.

### Câu 9. `GET /operations/op-42` trả `404` có chắc job failed?

**Không.** Có thể ID không tồn tại, hết retention, thiếu quyền hoặc resource bị ẩn; phải theo contract.

### Câu 10. Người dùng nhấn Cancel và HTTP endpoint cancel trả `202`, UI nên hiển thị ngay canceled terminal?

**Không.** `202` có thể chỉ là đã nhận **yêu cầu hủy**; chờ state được xác nhận hoặc công bố `cancel_requested` nếu contract hỗ trợ.

### Câu 11. SSE stream nhận event completed nhưng client mất kết nối trước khi lưu event. Job có phải đang chạy lại?

**Không.** Business job có thể đã terminal; event delivery/consumption là vòng đời riêng. Client nên reconnect và/hoặc GET status để reconcile.

### Câu 12. Worker hoàn tất DB commit nhưng gửi webhook không thành công. Business operation có succeeded được không?

**Phụ thuộc contract.** Nếu webhook chỉ là notification phụ, operation có thể succeeded còn delivery retry. Nếu confirmation từ consumer là **một phần bắt buộc của nghiệp vụ**, state machine cần phản ánh điều đó và không báo succeeded sớm.

### Câu 13. `202` bắt buộc phải có header `Location` và `Retry-After`?

**Không.** Status URL, `Location` và gợi ý polling là **cách thiết kế API phổ biến**, không phải schema bắt buộc có sẵn cho mọi `202`. Cần tài liệu hóa semantics, retry/backoff và authentication.

### Câu 14. HTTP/2 `END_STREAM` xác nhận mọi nghiệp vụ đã xong?

**Không.** Nó chỉ là ranh giới của một HTTP stream theo protocol. Job có thể tiếp tục trong database/worker sau khi response stream kết thúc.

### Câu 15. Một job báo `progress=100` có luôn là trạng thái succeeded terminal?

**Không.** Còn có thể phải commit/publish kết quả hoặc hoàn thành validation cuối; API cần gắn trạng thái terminal với điều kiện rõ ràng.

## 15. Checklist khi xây API hoặc điều tra sự cố

### 15.1. Trước khi thiết kế endpoint

1. **Định nghĩa “hoàn thành”:** Tài nguyên nào phải có, transaction nào phải commit, side effects nào chỉ eventual?
2. **Chọn sync/async:** Có thể hoàn tất trong một HTTP exchange hợp lý hay cần operation chạy lâu?
3. **Chọn status:** `201` khi tạo tài nguyên đã hoàn tất; `202` khi nhận xử lý chưa xong; `200`/`204` theo ngữ nghĩa.
4. **Thiết kế operation resource:** ID, state machine, result/error, timestamps, progress, retention, authorization.
5. **Quy định submit retry:** Idempotency key/command ID, payload hash, TTL, race handling và replay result.
6. **Bảo đảm durable acceptance:** Operation store, broker confirmation hoặc transactional outbox/workflow phù hợp contract.
7. **Bảo đảm worker retries:** Dedup, idempotent side effects, bounded attempts, backoff, dead-letter và monitoring.
8. **Xác định cancellation:** Khi nào hủy thành công, quá muộn, phải compensation, ai có quyền hủy.
9. **Thông báo:** Polling, SSE, webhook; nguồn sự thật, reconnection, retries và dedup.
10. **Observability:** Request ID, operation ID, worker attempt, commit time, response time và event delivery time.
11. **Tối ưu tài nguyên:** Giới hạn upload, xử lý streaming, queue capacity, worker concurrency và timeouts.
12. **Bảo mật:** AuthN/AuthZ trên status/result, TTL của signed URLs, bảo vệ callback/Webhook chống SSRF/replay.

### 15.2. Khi một request kết thúc bất thường

1. **Client đã gửi request tới đâu?** Headers, body, byte count, framing/stream end?
2. **Client đã nhận response gì?** `1xx` hay final status, body đủ hay bị reset?
3. **Ai tạo status?** Edge/CDN/gateway/app; có retry ở intermediary không?
4. **App đã ghi nhận operation chưa?** Có commit/ack bền vững nào?
5. **Worker có nhận job không?** Attempt ID, retry count, state, queue lag, dead-letter?
6. **DB đã commit chưa?** Có kết quả hoặc side effects không thể hoàn tác?
7. **Idempotency contract cho phép retry không?** Cùng key/body? TTL còn hiệu lực?
8. **Job terminal hay caller chỉ ngừng chờ?** `running`/`failed`/`succeeded` khác read timeout.
9. **Notification đã đi đâu?** Webhook/SSE có thể mất/trùng; query state thay vì chỉ tin event.
10. **Cần làm gì tiếp?** GET status, retry an toàn, compensation, điều tra queue hoặc sửa contract.

Một báo cáo sự cố tốt có thể viết: **“POST trả 202 sau 60 ms; job đã enqueue bền vững, worker bắt đầu sau 2 giây, kết quả succeeded sau 40 giây; callback đầu bị timeout nên provider gửi lại event cùng ID.”** Điều này rõ ràng hơn “API thành công sau 60 ms nhưng khách hàng nhận hai thông báo”.

## 16. Những điểm cần nhớ

- **Kết thúc gửi/nhận HTTP request body** chỉ cho biết một thông điệp request đã hoàn chỉnh theo framing, không chứng minh service đã xử lý xong.
- **Kết thúc HTTP response** chỉ xác nhận exchange/representation đã hoàn tất ở tầng giao tiếp tương ứng; **job vẫn có thể chạy sau `202`**.
- **`200` của GET status, `201` tạo tài nguyên, `202` chấp nhận xử lý và `204` không có content mang những ý nghĩa khác nhau**; không chọn chúng chỉ vì thuận tiện cho frontend.
- **Business completion phải được định nghĩa theo invariant và trạng thái bền vững**, không dựa vào việc handler return, worker log hay client nhận một byte.
- **Queue ack, transaction commit, worker completed, webhook delivered và consumer acknowledged** là các mốc riêng; kết quả cuối phụ thuộc contract.
- **Timeout, disconnect, TCP/QUIC close, stream reset hoặc gateway `504` không chứng minh server chưa commit**, cũng không tự động rollback.
- **Retry có hai lớp:** submission retry cần idempotency ở API; worker retries/at-least-once delivery cần dedup và side effects idempotent.
- **Transactional outbox** giúp ghi operation và ý định dispatch nhất quán qua DB transaction, nhưng không tự tạo exactly-once delivery.
- **Polling/SSE/webhook** là các cách client quan sát kết quả; nên có operation state bền vững làm nguồn sự thật, auth và backoff/reconciliation.
- **HTTP/1.1, HTTP/2 và HTTP/3 khác cách vận chuyển, không thay đổi ngữ nghĩa** của `202`, job status, idempotency và kết quả nghiệp vụ.
- **Muốn đo đúng hiệu năng**, tách submission latency, queue wait, job execution duration, publication time và lúc client quan sát terminal state.

Khi nắm rõ ba câu hỏi **“HTTP request/response đã kết thúc chưa?”, “nghiệp vụ đã commit và đạt trạng thái cuối chưa?” và “client đã biết kết quả cuối chưa?”**, bạn sẽ thiết kế API bất đồng bộ, xử lý timeout/retry và giao tiếp client–server đúng ngữ nghĩa mà không nhầm một response nhanh với công việc đã hoàn tất.
