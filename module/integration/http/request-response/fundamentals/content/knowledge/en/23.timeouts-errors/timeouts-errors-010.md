# 202 Accepted và theo dõi một công việc mất nhiều thời gian

Một người dùng yêu cầu xuất **báo cáo giao dịch của cả năm**. Tác vụ cần đọc nhiều dữ liệu, tổng hợp, tạo file CSV/PDF và tải lên kho lưu trữ; thời gian thực hiện có thể từ vài giây đến vài phút. Nếu server giữ nguyên HTTP request cho đến khi xong, trình duyệt, load balancer, reverse proxy hoặc client có thể **hết thời gian chờ** trước khi nhận kết quả. Khi đó người dùng không biết công việc có tiếp tục chạy, đã tạo file hay bị lỗi.

Một thiết kế phù hợp là: **tiếp nhận công việc**, trả `202 Accepted` tương đối sớm kèm **định danh và cách tra cứu trạng thái**, xử lý ở phía sau, rồi cho client nhận kết quả khi thực sự hoàn tất. Điểm quan trọng nhất: **`202 Accepted` không đồng nghĩa tác vụ đã thành công**.

Bài **“202 Accepted và theo dõi một công việc mất nhiều thời gian”** thuộc chương **Thời gian và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Bài kết nối ngữ nghĩa HTTP của URL, method, status code, headers/body, cache, redirect, timeout và kết nối với mô hình **long-running operation**, polling, idempotency, retry, cancellation, tracing; có ví dụ Java, JavaScript và `curl`.

## 1. Tại sao không giữ một HTTP request cho mọi công việc dài?

Một request đồng bộ thường trông như sau:

```text
Client                  Gateway                  Report Server
  │ POST /reports ────────> │ ── POST /reports ───> │
  │                        │                       ├─ Query DB
  │                        │                       ├─ Aggregate
  │                        │                       ├─ Render PDF
  │        [chờ 30s]       │                       └─ Upload file
  │                  [gateway timeout 20s]          │
  │ <── 504 Gateway Timeout │                       │
  │                        │              [job có thể vẫn chạy]
```

Vấn đề không phải server **không thể** xử lý trong 30 giây, mà là **client/gateway/backend có các giới hạn thời gian khác nhau**. Mạng có thể đứt; browser có thể đóng; proxy có thể timeout trước khi backend làm xong. Càng giữ request lâu, càng dễ giữ connection, buffer và các tài nguyên theo vòng đời một request.

Một cách khác là **tách thời gian nhận yêu cầu khỏi thời gian thực hiện nghiệp vụ**:

```text
POST /report-jobs           → nhận job ID, HTTP 202
GET /report-jobs/{id}       → xem QUEUED/RUNNING/SUCCEEDED/FAILED
GET /reports/{reportId}     → nhận file hoặc metadata khi ready
```

Client không cần giữ **một HTTP response mở liên tục** để biết công việc dài hạn đang tiến triển. Các yêu cầu tra cứu thường ngắn, dễ retry và dễ kiểm soát resource.

### Không phải lúc nào cũng cần 202

Nếu dữ liệu có ngay, server có thể trả `200 OK` hoặc `201 Created` theo semantics của endpoint. Với tác vụ ngắn có thể hoàn thành trong request budget, mô hình đồng bộ đơn giản hơn. `202` hữu ích khi công việc **được chấp nhận nhưng chưa hoàn tất**, hoặc endpoint cần giao việc cho xử lý bất đồng bộ. Không biến mọi CRUD call thành job nếu không có nhu cầu vận hành và UX thực sự.

## 2. Ý nghĩa chuẩn của `202 Accepted`

Theo **RFC 9110**, status `202 Accepted` cho biết request **đã được chấp nhận để xử lý**, nhưng quá trình xử lý **chưa hoàn thành**; thậm chí tác vụ **có thể chưa bắt đầu**. Request cuối cùng vẫn có thể **không được thực hiện**.

Vì vậy:

- `202` là **thành công ở bước tiếp nhận** theo nghĩa HTTP, **không phải thành công cuối cùng của business job**.
- `202` có thể trả trước khi worker nhận việc từ queue.
- Job có thể chuyển từ `QUEUED` sang `RUNNING`, `SUCCEEDED` hoặc `FAILED`.
- Server không thể “gửi một status HTTP thứ hai vào cùng response sau vài phút” để biến response `202` ban đầu thành `200`; client cần **request khác** hoặc **kênh thông báo khác**.
- Representation của response `202` nên mô tả trạng thái hiện tại và cách xem tiến độ, nếu có monitor thích hợp.

### Phân biệt `202`, `200`, `201` và `204`

| Status | Nghĩa phổ biến | Có xác nhận job đã hoàn tất? |
|---|---|---|
| `200 OK` | Request GET status đã được xử lý; body có thể chứa `state=RUNNING` | **Không**, nếu body còn RUNNING |
| `201 Created` | Request đã tạo resource; `Location` có thể xác định resource được tạo | Tùy resource là **job** hay **kết quả**, không tự đồng nghĩa report hoàn tất |
| **`202 Accepted`** | Request được chấp nhận xử lý nhưng xử lý chưa hoàn tất | **Không** |
| `204 No Content` | Request thành công nhưng response không có content | Phải đọc đúng hợp đồng endpoint |
| `303 See Other` | Chuyển client dùng GET tới một URI khác | Có thể dùng để dẫn tới resource kết quả theo contract |
| `304 Not Modified` | Conditional request không cần truyền representation mới | Không phải lỗi, và không có body mới |

Một server cũng có thể dùng `201 Created` khi **đã tạo một resource loại job** và resource đó có trạng thái `QUEUED`. Việc dùng `202` hay `201` là **thiết kế contract API**, không do HTTP tự quyết định một chuẩn duy nhất cho mọi workflow. Trong bài này chọn **`202` khi accept job chưa hoàn tất** để làm rõ khác biệt với kết quả cuối.

## 3. Contract minh họa: gửi yêu cầu xuất báo cáo

Client yêu cầu xuất báo cáo:

```http
POST /report-jobs HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: report-request-7c2a

{
  "reportType": "annual-transactions",
  "year": 2026,
  "format": "csv"
}
```

Server chấp nhận:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /report-jobs/job-874
Cache-Control: no-store
Retry-After: 3

{
  "jobId": "job-874",
  "state": "QUEUED",
  "statusUrl": "/report-jobs/job-874",
  "submittedAt": "2026-11-29T10:00:00Z",
  "message": "Report request accepted for processing"
}
```

Cách hiểu từng phần:

| Thành phần | Ý nghĩa trong contract ví dụ |
|---|---|
| `POST /report-jobs` | Tạo yêu cầu thực thi một report job |
| `202 Accepted` | Đã tiếp nhận, **chưa có file báo cáo** |
| `Location: /report-jobs/job-874` | Chỉ tới resource theo dõi job **do API tự quy ước** |
| `jobId` | ID ổn định dùng để truy vấn, đối chiếu log và thao tác quản lý |
| `state: QUEUED` | Công việc đang chờ worker |
| `Retry-After: 3` | **Gợi ý polling của contract**: nên đợi khoảng 3 giây |
| `Cache-Control: no-store` | Hạn chế lưu response tiếp nhận trong HTTP caches; không tự thay chính sách lưu job trong DB |
| `Idempotency-Key` | Chỉ có tác dụng chống trùng **nếu server triển khai đúng** |

**Không có quy tắc rằng mọi response `202` phải có `Location`, `Retry-After` hay đúng các field JSON này.** Đây là thiết kế API rõ ràng để client có thể học cách tiếp tục. `Retry-After` có định nghĩa trong HTTP cho một số ngữ cảnh như `503` và redirect; dùng nó làm **polling hint cho `202`** là quy ước cần được công bố trong contract, không phải semantics bắt buộc của 202.

### Không tự tin mọi URL trả về

Một client nhận `Location`/`statusUrl` nên kiểm tra nó thuộc **origin/path được phép** theo contract, nhất là backend service có thể gọi URL do người khác cung cấp. Không tự động chuyển token sang domain bất kỳ trong `Location` để tránh rò rỉ credential/SSRF. Khi dùng URI tương đối, phải resolve đúng URI tham chiếu theo chuẩn HTTP.

## 4. Timeline đầy đủ: accept nhanh, work chậm, kết quả tới sau

```mermaid
sequenceDiagram
    participant C as Browser/Client
    participant A as API Server
    participant Q as Durable Queue/DB
    participant W as Worker
    participant S as Object Storage
    C->>A: POST /report-jobs (Idempotency-Key: K)
    A->>Q: Ghi job/intent bền vững
    Q-->>A: Đã ghi
    A-->>C: HTTP 202 + jobId + statusUrl
    C->>A: GET /report-jobs/job-874
    A-->>C: HTTP 200, state=QUEUED
    W->>Q: Nhận job
    W->>S: Tạo và lưu report
    W->>Q: Ghi SUCCEEDED + result reference
    C->>A: GET /report-jobs/job-874
    A-->>C: HTTP 200, state=SUCCEEDED, resultUrl
    C->>A: GET /reports/r-874 (hoặc URL được cấp)
    A-->>C: HTTP 200 + report bytes
```

Ví dụ mốc thời gian:

```text
t=0.0s    Client gửi POST
t=0.2s    Job được persist/queue theo contract
t=0.25s   Client nhận HTTP 202
t=3.3s    GET status: RUNNING (40%)
t=6.5s    GET status: RUNNING (75%)
t=9.0s    Worker ghi kết quả và state=SUCCEEDED
t=9.5s    GET status: SUCCEEDED, resultUrl
t=9.7s    Client GET file
```

Một operation mất 9 giây vẫn có thể có các **HTTP exchanges ngắn** dưới giới hạn 3 giây mỗi request, vì client **không chờ một response đồng bộ 9 giây**. Tuy nhiên queue/worker vẫn cần **job deadline, retry quota, retention và cleanup**; `202` không tự bảo đảm những điều này.

### Persist trước khi chấp nhận không phải tự nhiên được bảo đảm bởi 202

Đối với production, nên quy định **điểm tiếp nhận bền vững**: server chỉ trả `202` sau khi đã lưu job/intent vào nơi có thể phục hồi. Nếu server trả `202` rồi mới cố lưu queue mà tiến trình crash, job có thể bị mất. HTTP `202` **không tự bảo đảm durable acceptance**; phải triển khai bằng transaction, durable queue, transactional outbox hoặc cơ chế khác theo kiến trúc.

## 5. Resource job và resource kết quả là hai thứ khác nhau

Đề xuất URI tách biệt:

```text
POST /report-jobs                → gửi yêu cầu xử lý
GET  /report-jobs/{jobId}        → trạng thái, tiến độ, lỗi, kết quả tham chiếu
POST /report-jobs/{jobId}/cancel → yêu cầu hủy theo hợp đồng
GET  /reports/{reportId}         → nội dung báo cáo cuối cùng
```

**`/report-jobs/job-874`** là resource mô tả **operation**, có thể sống sau khi xử lý xong để tra cứu, còn **`/reports/r-874`** là resource kết quả. Một request status `GET` có thể trả `200 OK` trong khi `state` là `QUEUED` hoặc `RUNNING`, vì chính request **đọc trạng thái** đã thành công.

Khi thành công:

```http
GET /report-jobs/job-874 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "job-874",
  "state": "SUCCEEDED",
  "progress": {"percent": 100},
  "result": {
    "reportId": "r-874",
    "url": "/reports/r-874",
    "mediaType": "text/csv"
  },
  "completedAt": "2026-11-29T10:00:09Z"
}
```

`GET /reports/r-874` sau đó có thể trả `200 OK` với `Content-Type: text/csv` và file thực. Nếu result là file lớn, client cần xử lý streaming, `Content-Length`/HTTP framing, cache/ETag và Range tùy contract; `state=SUCCEEDED` chỉ nói worker đã tạo xong kết quả phía server, **không phải browser đã tải file hoàn chỉnh**.

### Khi cần download URL có thời hạn

API có thể cấp một **signed URL** ngắn hạn tới object storage. URL này có thể hết hạn dù job vẫn `SUCCEEDED`. Client có thể phải lấy URL mới từ endpoint được xác thực. Không log signed URL hoặc chia sẻ token trong query. `jobId` không tự cho phép tải file của tenant khác.

## 6. State machine rõ ràng cho công việc dài hạn

Một trạng thái đơn `PENDING`/`DONE` thường thiếu thông tin cho UX và recovery. Ví dụ một state machine:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> QUEUED: persisted
    QUEUED --> RUNNING: worker claimed
    RUNNING --> SUCCEEDED: result committed
    RUNNING --> FAILED: definitive failure
    QUEUED --> CANCELLING: cancel requested
    RUNNING --> CANCELLING: cancel requested
    CANCELLING --> CANCELLED: safe stop confirmed
    CANCELLING --> SUCCEEDED: already committed
    RUNNING --> UNKNOWN: external outcome uncertain
    CANCELLING --> UNKNOWN: external outcome uncertain
    UNKNOWN --> SUCCEEDED: reconciliation
    UNKNOWN --> FAILED: reconciliation
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Đây là **mô hình minh họa**; một job đơn giản có thể không cần mọi state. Quan trọng là **trạng thái trung gian không bị coi như trạng thái cuối**.

| State | Có phải terminal? | Ý nghĩa |
|---|---|---|
| `ACCEPTED` | Không | Đã tiếp nhận, chưa chắc được đưa vào queue |
| `QUEUED` | Không | Đã sẵn sàng chờ worker |
| `RUNNING` | Không | Worker đang xử lý |
| `CANCELLING` | Không | Đã yêu cầu hủy, chưa xác nhận dừng |
| `UNKNOWN` | Không, theo ví dụ | Chưa biết tác dụng phụ/downstream đã xong chưa, cần đối soát |
| `SUCCEEDED` | Có | Đã hoàn tất theo điều kiện của công việc |
| `FAILED` | Có | Lỗi chắc chắn theo hợp đồng; có thể có error details |
| `CANCELLED` | Có | Hủy đã được xác nhận trong phạm vi contract |

Không được tự gán `FAILED` khi client polling timeout, hoặc `CANCELLED` khi người dùng chỉ hủy HTTP request. Cũng không tự chuyển `SUCCEEDED` sang `FAILED` do khách hàng tải file chậm; lỗi tải file là trạng thái transfer của client, khác job generation.

### Quy tắc transition cần nguyên tử

Nếu hai worker cùng “claim” một job từ queue, phải tránh **thực thi side effect hai lần**. Thường dùng compare-and-swap/conditional update, unique keys, lease/fencing token hoặc queue visibility timeout theo contract. Một worker cũ mất lease rồi hoàn thành muộn **không được ghi đè kết quả mới** mà không kiểm tra token/version.

## 7. Theo dõi tiến độ không đồng nghĩa đo thời gian còn lại chính xác

Một response khi job đang chạy:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Retry-After: 3

{
  "jobId": "job-874",
  "state": "RUNNING",
  "progress": {
    "current": 350,
    "total": 1000,
    "unit": "records",
    "percent": 35
  },
  "updatedAt": "2026-11-29T10:00:04Z"
}
```

Một số lưu ý:

- `progress.current/total` có thể biểu thị **đơn vị xử lý có thể đo**, không phải bytes response gửi tới client.
- `percent` phải được tính trên cơ sở **total có ý nghĩa**; không bịa 90% nếu không biết tổng công việc.
- Worker có thể quay lại một bước do retry hoặc reprocessing; nếu UI cần progress không giảm, API phải định nghĩa rõ cách làm tròn/điều chỉnh.
- Một job `RUNNING` có thể chưa tạo file; không tự cho client bấm Download khi `result` chưa xuất hiện.
- `updatedAt` là mốc thời gian server công bố, không phải thời gian cuối cùng client nhận được HTTP bytes.
- Với pipeline gồm nhiều pha không đồng đều, hiển thị **stage** (`READING`, `RENDERING`, `UPLOADING`) thường có ích hơn một phần trăm thiếu căn cứ.

### Thời gian còn lại (ETA) chỉ là ước lượng

`estimatedRemainingSeconds` có thể không ổn định do query latency, queue scheduling, batch retries và file size. Nếu công bố ETA, ghi rõ đó là **ước lượng** và không dùng làm SLA/hard deadline. Không cần giả vờ đã biết ETA để dùng `202`.

## 8. Polling trạng thái: client nên gọi như thế nào?

**Polling** là việc client định kỳ gọi `GET /report-jobs/{id}`.

Một chu kỳ điển hình:

```text
POST /report-jobs              → 202, jobId
đợi theo hint/policy
GET /report-jobs/job-874      → 200, QUEUED
đợi 3s
GET /report-jobs/job-874      → 200, RUNNING
đợi 3s
GET /report-jobs/job-874      → 200, SUCCEEDED
GET /reports/r-874           → tải kết quả
```

Không dùng vòng lặp **đọc status ngay lập tức không nghỉ**:

```javascript
// Không nên dùng:
while (true) {
  await fetch("/report-jobs/job-874");
}
```

Nếu 100.000 client cùng polling mỗi 100 ms, endpoint status có thể nhận **1.000.000 request/giây** trước khi tính các nguồn tải khác. Cần đặt interval hợp lý, jitter, TTL và concurrency/rate limit.

### Những quy tắc polling thực tế

1. **GET** để đọc trạng thái, không POST để “kiểm tra” nếu không có contract đặc biệt.
2. Có **maximum attempts** hoặc **overall observation deadline**; không chờ vô hạn trong một màn hình.
3. Mỗi request polling có **per-request timeout**, tách khỏi **lifetime của job**.
4. Khi thấy **terminal state** (SUCCEEDED/FAILED/CANCELLED), dừng polling.
5. Với `429 Too Many Requests` hoặc `503 Service Unavailable`, cân nhắc `Retry-After` và backoff; không retry tức thì.
6. Dùng **exponential backoff và jitter** hoặc interval do server gợi ý; có giới hạn min/max theo UX.
7. Nếu trang/tab bị ẩn, cân nhắc giảm polling hoặc chuyển sang notification/push; không giả định mọi mobile browser vẫn chạy timer như foreground.
8. Khi network fail, giữ **jobId** và resume polling sau; lỗi status GET **không chứng minh job thất bại**.

### `Retry-After` là thời gian chờ gợi ý, không phải quyền bỏ qua giới hạn

Header có thể chứa **delay-seconds** hoặc **HTTP-date**:

```http
Retry-After: 5
```

Hoặc:

```http
Retry-After: Sun, 29 Nov 2026 10:00:10 GMT
```

Client phải parse đúng format, dùng policy clamp min/max và cân nhắc clock skew đối với date. Nếu API có hint trong JSON như `nextPollAfterSeconds`, ghi rõ precedence so với header trong contract.

**Với response `202` hoặc `200` đang RUNNING, ý nghĩa “đợi trước lần GET tiếp theo” là quy ước riêng của API.** HTTP không buộc mọi client tự polling vì thấy Retry-After.

## 9. Cache và conditional GET cho status resource

Một status resource thay đổi liên tục có thể bị cache làm **trễ trạng thái**. Ví dụ client nhận `RUNNING` từ cache sau khi job đã `SUCCEEDED`.

Một lựa chọn đơn giản:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"jobId":"job-874","state":"RUNNING"}
```

`Cache-Control: no-store` giúp HTTP cache không lưu representation đó để dùng lại; nhưng vẫn cần xét **database replica lag, application in-memory cache, CDN override và eventual consistency**. Header không làm dữ liệu mọi nơi tức thời đồng nhất.

### Tối ưu polling bằng `ETag` khi API hỗ trợ

Server có thể cấp ETag cho representation trạng thái:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "job-874-v5"
Cache-Control: private, no-cache

{"jobId":"job-874","state":"RUNNING","progress":{"percent":40}}
```

Client gửi:

```http
GET /report-jobs/job-874 HTTP/1.1
Host: api.example.test
If-None-Match: "job-874-v5"
Accept: application/json
```

Nếu representation status chưa đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "job-874-v5"
Cache-Control: private, no-cache
```

`304` **không có body mới**. Client phải giữ và tái sử dụng representation `RUNNING` đã có **theo quy tắc cache hợp lệ**. Nếu nhận ETag mới với `200`, cập nhật state/progress. **Không gọi `response.json()` trên body của 304.**

Lưu ý `no-cache` trong HTTP **không có nghĩa “không được lưu”**; nó yêu cầu revalidation trước khi tái sử dụng khi áp dụng. Với dữ liệu trạng thái nhạy cảm, có thể ưu tiên `no-store` thay vì cache conditional. Nếu hỗ trợ ETag polling, phải định nghĩa security, cache partitioning, validators và revalidation phù hợp.

### ETag của job khác ETag của file

`"job-874-v5"` mô tả **representation trạng thái job**. `ETag` của `/reports/r-874` mô tả **representation kết quả** và có thể cần để resume file bằng Range/`If-Range`. Không trộn hai validator.

## 10. Khi nào dừng polling và thông báo lỗi?

Một status endpoint có thể trả **HTTP status thành công** nhưng **job thất bại**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "job-874",
  "state": "FAILED",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Unable to read one source for this report",
    "retryable": false
  },
  "completedAt": "2026-11-29T10:00:09Z"
}
```

Điều đúng: **GET status thành công**, kết quả của job lại **FAILED**.

Các tín hiệu phổ biến khác:

| Tín hiệu khi polling | Ý nghĩa có thể có | Hướng xử lý |
|---|---|---|
| `200` + `QUEUED/RUNNING` | GET status thành công, job chưa xong | Đợi theo policy rồi GET lại |
| `200` + `SUCCEEDED` | Job hoàn tất theo contract | Lấy `resultUrl`, validate file |
| `200` + `FAILED` | Job kết thúc lỗi | Hiển thị message an toàn, hướng dẫn retry/job mới |
| `200` + `CANCELLED` | Hủy đã xác nhận | Dừng polling |
| `304 Not Modified` | Status representation chưa đổi với validator | Dùng state đã cache hợp lệ, tiếp tục interval |
| `401`/`403` | Vấn đề xác thực/quyền đọc status | Sửa auth/permission; không hiển thị như job FAILED |
| `404` | Resource không tìm thấy/không được công bố theo API | Có thể ID sai, chưa visible, bị ẩn; không suy chắc job chưa chạy |
| `410 Gone` | Resource status không còn được cung cấp theo contract | Tôn trọng retention; có thể cần kênh lưu kết quả khác |
| `429`/`503` | Rate limit/không sẵn sàng tạm thời | Backoff, xét Retry-After, không kết luận job FAILED |
| Network timeout | Không biết status mới | Giữ jobId, retry GET theo policy sau |
| `500` | Status service lỗi | Không suy job FAILED chỉ từ lỗi của GET |

### `404` ngay sau khi nhận `202`

Nếu `POST` trả jobId nhưng ngay sau đó `GET` trả `404`, có thể do:

- Status store/read replica chưa đồng bộ;
- Hệ thống tự động redirect tới region/shard khác;
- Cấu hình routing/statusUrl sai;
- Job đã bị xóa rất nhanh;
- ACL ẩn tài nguyên;
- Hoặc thực sự không có resource.

Đây là **lỗi contract/consistency cần điều tra**; không nên coi `404` ngay lập tức là “POST chưa chấp nhận” hay “tạo lại job” vì có thể tạo trùng. API nên công bố thời gian consistency và cách tra cứu theo operation key.

### `410 Gone` và retention

Sau một khoảng retention, API có thể trả `410 Gone` cho job cũ nếu nó **biết resource đã không còn được cung cấp**. Nhưng `410` không bắt buộc mọi dịch vụ phải dùng; có nơi trả `404`. Cần định nghĩa **lifetime status record, lifetime file kết quả và việc xóa dữ liệu nhạy cảm** riêng. Không đặt URL kết quả còn hạn lâu hơn policy bảo vệ dữ liệu.

## 11. HTTP redirect `303 See Other` khi job thành công

Thay vì status JSON chứa result URL, một API có thể chọn phản hồi redirect tới resource kết quả:

```http
HTTP/1.1 303 See Other
Location: /reports/r-874
```

`303` hướng dẫn client lấy representation ở URI khác bằng **GET** (hoặc HEAD khi phù hợp), thay vì tiếp tục coi `POST` ban đầu là response chứa toàn bộ file. Đây là một **lựa chọn thiết kế API**, không phải quy tắc “mọi job hoàn tất phải trả 303”.

Có hai cách rõ ràng:

1. **Status JSON nhất quán:** `GET /report-jobs/{id}` luôn trả `200` JSON, có `state=SUCCEEDED` + `result.url`.
2. **Redirect khi xong:** status endpoint chuyển `303 Location` tới file/result theo contract.

Không trộn cách (2) vào client JSON parser mà không biết thư viện có **follow redirect tự động** hay không. Với Fetch/Java HttpClient, có thể đã theo redirect và nhận **response cuối** có `Content-Type: text/csv`, khiến code mong JSON parse sai. Khi debug cần nhìn **redirect chain**, URL cuối, method và Content-Type.

### Có nên redirect `POST` ngay khi nhận job?

`303` sau POST cũng có thể chỉ tới một status resource hoặc resource đã có; nhưng nếu đang dạy `202`, hãy giữ contract nhất quán: **202 + URI status**, client GET status. Đừng hiểu `303` là mã báo job đã hoàn tất trong mọi tình huống.

## 12. Idempotency: một yêu cầu dài hạn không được tạo nhiều job do retry

Trường hợp nguy hiểm:

```text
Client POST /report-jobs
  → Server tạo job-874 và trả 202
  → Response 202 mất trên mạng
Client timeout và tự POST lại
  → Server tạo job-875
  → Hai worker cùng chạy một báo cáo
```

Với report nặng, tạo trùng làm tốn CPU/storage. Với thao tác có side effects như gửi tiền, đặt chỗ hoặc gửi email hàng loạt, còn có thể gây **tác dụng phụ không mong muốn**.

### Dùng operation key ổn định theo contract

Client tạo **một key cho một ý định tạo job**, gửi lại **cùng key và cùng payload** nếu API xác nhận hỗ trợ:

```http
POST /report-jobs HTTP/1.1
Host: api.example.test
Idempotency-Key: report-request-7c2a
Content-Type: application/json

{"reportType":"annual-transactions","year":2026,"format":"csv"}
```

Một implementation an toàn cần:

- Xác định **scope** theo tenant/user/route hoặc loại thao tác.
- Giữ **fingerprint payload**; cùng key nhưng payload khác phải báo conflict theo contract.
- **Atomic claim/unique constraint** để hai POST đồng thời không tạo hai job.
- Lưu **jobId** và phản hồi chấp nhận/kết quả gắn với key.
- Hỗ trợ tra cứu theo key nếu response `202` bị mất.
- Định nghĩa **TTL/retention** và hành vi khi key đã hết hạn.
- Với worker side effects, cần idempotency/deduplication **ở worker/downstream**, không chỉ ingress.

**`Idempotency-Key` không tự có hiệu lực trên mọi HTTP server**. Header chỉ giúp khi server nhận diện và thực thi đúng contract. Không tự sinh key mới ở từng retry của cùng thao tác.

### Retry `POST` khác polling `GET`

- **Retry POST** có thể tạo thêm công việc; cần idempotency.
- **Poll GET** đọc trạng thái và theo semantics là safe/idempotent, nên thường dễ retry khi network fail.
- **Retry worker** là cơ chế thứ ba ở backend, có retry quota và side-effect safety riêng.

Ba loại retry này có thể kết hợp tạo **retry amplification** nếu mọi tầng tự thử nhiều lần. Cần giới hạn attempts, backoff/jitter và tracing theo `operationId`.

## 13. JavaScript Fetch: nộp job một lần và theo dõi có giới hạn

Client cần thực hiện **hai loại HTTP request khác nhau**: `POST` để tạo job và `GET` để đọc trạng thái. Không giữ một Promise `fetch` chờ hết nhiều phút rồi coi nó là trạng thái của worker.

### Tạo job và lấy URI theo dõi

```javascript
async function createReportJob(payload, operationKey) {
  const response = await fetch("/report-jobs", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": "application/json",
      "Idempotency-Key": operationKey
    },
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(3000)
  });

  if (response.status !== 202) {
    throw new Error("Expected 202, got HTTP " + response.status);
  }

  const type = response.headers.get("Content-Type") ?? "";
  if (!type.toLowerCase().startsWith("application/json")) {
    throw new Error("Unexpected Content-Type: " + type);
  }

  const accepted = await response.json();
  const location =
    response.headers.get("Location") ?? accepted.statusUrl;

  if (typeof accepted.jobId !== "string" ||
      typeof location !== "string") {
    throw new Error("Missing jobId/statusUrl");
  }

  const statusUrl = new URL(location, response.url);

  // Hợp đồng ví dụ: status chỉ trên origin và prefix đã biết.
  if (statusUrl.origin !== window.location.origin ||
      !statusUrl.pathname.startsWith("/report-jobs/")) {
    throw new Error("Untrusted job status URL");
  }

  return {
    jobId: accepted.jobId,
    statusUrl: statusUrl.href
  };
}
```

Nếu chính request `POST` bị timeout và **không nhận được `202`**, công việc vẫn có thể đã được nhận. Không tự sinh operation key mới rồi POST lại. Hãy giữ key ban đầu để tra cứu hoặc retry **cùng key** nếu server có contract idempotency đáng tin.

Ở ứng dụng cross-origin, header `Idempotency-Key` có thể kích hoạt CORS preflight; để JavaScript đọc `Location` từ response cross-origin cần policy expose header phù hợp. Không dùng `mode: "no-cors"` khi cần đọc JSON/status.

### Phân tích `Retry-After`

Một API có thể cung cấp số giây hoặc HTTP-date. Helper sau chỉ làm **gợi ý polling**; giới hạn khoảng chờ để tránh quá tải server hoặc UI đứng vô hạn:

```javascript
function nextPollDelayMs(retryAfter, fallback = 2000) {
  if (!retryAfter) return fallback;
  const raw = retryAfter.trim();

  let ms;
  if (/^\d+$/.test(raw)) {
    ms = Number(raw) * 1000;
  } else {
    const date = Date.parse(raw);
    if (!Number.isFinite(date)) return fallback;
    ms = date - Date.now();
  }

  if (!Number.isFinite(ms)) return fallback;
  return Math.max(1000, Math.min(15000, ms));
}

function sleepMs(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new Error("Cancelled"));
      return;
    }

    let timer;
    const onAbort = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", onAbort);
      reject(signal.reason ?? new Error("Cancelled"));
    };

    timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, ms);

    signal?.addEventListener("abort", onAbort, { once: true });
  });
}
```

### Polling cho tới terminal state hoặc hết ngân sách quan sát

```javascript
async function watchReport(
  statusUrl,
  { userSignal, maxObserveMs = 60000 } = {}
) {
  const deadline = performance.now() + maxObserveMs;
  let delayMs = 2000;
  let consecutiveFailures = 0;

  while (performance.now() < deadline) {
    if (userSignal?.aborted) {
      throw userSignal.reason ?? new Error("Stopped watching");
    }

    const remaining = deadline - performance.now();
    if (remaining <= 0) break;

    // Mỗi GET là một request mới, timeout riêng.
    const signal = AbortSignal.any([
      userSignal ?? new AbortController().signal,
      AbortSignal.timeout(
        Math.max(1, Math.min(3000, remaining))
      )
    ]);

    let response;
    try {
      response = await fetch(statusUrl, {
        method: "GET",
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal
      });
    } catch (error) {
      if (userSignal?.aborted) throw error;

      // Timeout/network failure KHÔNG biến job thành FAILED.
      consecutiveFailures++;
      if (consecutiveFailures > 5) {
        return { state: "WATCH_UNAVAILABLE" };
      }

      delayMs = Math.min(
        15000, 1000 * 2 ** consecutiveFailures
      );
      await sleepMs(
        Math.min(delayMs, Math.max(0, deadline - performance.now())),
        userSignal
      );
      continue;
    }

    if (response.status === 429 || response.status === 503) {
      consecutiveFailures++;
      if (consecutiveFailures > 5) {
        return { state: "WATCH_UNAVAILABLE" };
      }
      delayMs = nextPollDelayMs(
        response.headers.get("Retry-After"), 5000
      );
    } else {
      // Contract ví dụ: 200 JSON; nếu hỗ trợ 304/303,
      // cần bổ sung logic cache/redirect riêng.
      if (response.status !== 200) {
        throw new Error(
          "Status lookup HTTP " + response.status
        );
      }

      const type = response.headers.get("Content-Type") ?? "";
      if (!type.toLowerCase().startsWith("application/json")) {
        throw new Error("Status response must be JSON");
      }

      const job = await response.json();
      consecutiveFailures = 0;

      if (["SUCCEEDED", "FAILED", "CANCELLED"]
          .includes(job.state)) {
        return job;
      }

      if (!["ACCEPTED", "QUEUED", "RUNNING",
            "CANCELLING", "UNKNOWN"].includes(job.state)) {
        throw new Error("Unexpected state: " + job.state);
      }

      delayMs = nextPollDelayMs(
        response.headers.get("Retry-After"), 2000
      );
    }

    await sleepMs(
      Math.min(delayMs, Math.max(0, deadline - performance.now())),
      userSignal
    );
  }

  return { state: "OBSERVATION_TIMED_OUT" };
}
```

Sử dụng:

```javascript
// Sinh operation key MỘT lần cho ý định tạo report.
const operationKey = crypto.randomUUID();
const created = await createReportJob({
  reportType: "annual-transactions",
  year: 2026,
  format: "csv"
}, operationKey);

const userCancel = new AbortController();
const outcome = await watchReport(created.statusUrl, {
  userSignal: userCancel.signal,
  maxObserveMs: 60000
});

if (outcome.state === "SUCCEEDED") {
  console.log("Report available:", outcome.result?.url);
} else if (outcome.state === "OBSERVATION_TIMED_OUT") {
  console.log(
    "Stopped observing; job may still run:",
    created.jobId
  );
}
```

**Cần hiểu đúng giới hạn demo:**

- `OBSERVATION_TIMED_OUT` chỉ nói **UI dừng theo dõi**; job không tự cancel.
- Signal từ nút Hủy có thể dừng `fetch`/`sleepMs`, nhưng **không gửi API hủy job**.
- `AbortSignal.any` và `AbortSignal.timeout` chỉ có ở runtime hỗ trợ; ứng dụng cần fallback nếu hỗ trợ browser cũ.
- `Retry-After` được clamp 1–15 giây theo một policy minh họa, không phải mức chuẩn.
- Ví dụ chưa hỗ trợ `ETag/304`, `303`, JSON schema validation, redirect/auth refresh, tab visibility hoặc lưu jobId khi reload; production phải mở rộng theo contract.
- Khi đọc `response.json()`, body cũng có thể bị timeout/reset sau headers; một status `200` chưa có nghĩa đã đọc đủ.
- Hạn `maxObserveMs` không điều khiển **worker execution deadline**. Không dùng chung một signal 3 giây cho POST rồi mọi GET về sau.

## 14. Java 17 HttpClient: nhận `202` và GET trạng thái riêng

Java `java.net.http.HttpClient` có `HttpRequest.Builder.timeout(Duration)` cho **một request**, nhưng không tự “đợi job hoàn tất” khi nhận `202`. Một ứng dụng Java phải tự đọc `Location`/JSON, phát GET status và phân loại state.

Ví dụ dùng **Jackson Databind** để parse JSON. Cần thêm thư viện `com.fasterxml.jackson.core:jackson-databind` vào dự án; đây **không phải** thành phần đi kèm JDK. Endpoint là minh họa:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;
import java.util.UUID;

public final class LongRunningReportClient {
    private static final URI API =
        URI.create("https://api.example.test/");
    private static final ObjectMapper JSON =
        new ObjectMapper();

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        // Giữ một key cho cùng ý định tạo job.
        String operationKey = UUID.randomUUID().toString();
        String payload =
            "{\"reportType\":\"annual-transactions\","
            + "\"year\":2026,\"format\":\"csv\"}";

        HttpRequest create = HttpRequest.newBuilder()
            .uri(API.resolve("/report-jobs"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", operationKey)
            .timeout(Duration.ofSeconds(3))
            .POST(HttpRequest.BodyPublishers.ofString(
                payload, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> accepted = client.send(
            create,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8
            )
        );

        if (accepted.statusCode() != 202) {
            throw new IllegalStateException(
                "Expected HTTP 202, got " + accepted.statusCode()
            );
        }

        JsonNode acceptedJson = JSON.readTree(accepted.body());
        String jobId = acceptedJson.path("jobId").asText("");
        String location = accepted.headers()
            .firstValue("Location")
            .orElse(
                acceptedJson.path("statusUrl").asText("")
            );

        if (jobId.isBlank() || location.isBlank()) {
            throw new IllegalStateException(
                "Missing jobId or statusUrl"
            );
        }

        URI statusUri = create.uri().resolve(location);

        if (!Objects.equals(statusUri.getScheme(),
                create.uri().getScheme())
            || !Objects.equals(statusUri.getHost(),
                create.uri().getHost())
            || statusUri.getPort() != create.uri().getPort()
            || !statusUri.getPath().startsWith("/report-jobs/")) {
            throw new IllegalStateException(
                "Untrusted status Location"
            );
        }

        long started = System.nanoTime();
        long budget = Duration.ofSeconds(60).toNanos();

        while (System.nanoTime() - started < budget) {
            HttpRequest poll = HttpRequest.newBuilder()
                .uri(statusUri)
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> status = client.send(
                poll,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            if (status.statusCode() != 200) {
                throw new IllegalStateException(
                    "Status lookup HTTP " + status.statusCode()
                );
            }

            JsonNode job = JSON.readTree(status.body());
            String state = job.path("state").asText("");
            System.out.println(jobId + ": " + state);

            if ("SUCCEEDED".equals(state)) {
                System.out.println(
                    "Report result: " + job.path("result")
                );
                return;
            }

            if ("FAILED".equals(state)
                    || "CANCELLED".equals(state)) {
                System.out.println(
                    "Job terminal state: " + state
                );
                return;
            }

            if (!("QUEUED".equals(state)
                    || "RUNNING".equals(state)
                    || "ACCEPTED".equals(state)
                    || "CANCELLING".equals(state)
                    || "UNKNOWN".equals(state))) {
                throw new IllegalStateException(
                    "Invalid job state: " + state
                );
            }

            long remaining = budget - (
                System.nanoTime() - started
            );
            if (remaining <= 0) break;

            Thread.sleep(Math.min(
                2000,
                Math.max(1, Duration.ofNanos(remaining).toMillis())
            ));
        }

        System.out.println(
            "Observation ended; job may still be running: " +
            jobId
        );
    }
}
```

**Cách đọc ví dụ:**

- `POST` trả `202` nghĩa **accepted**, không đợi worker xong.
- `GET` status có thể trả `200` khi state còn `RUNNING`. Phải đọc `job.state`.
- `System.nanoTime()` dùng đo elapsed trong **cùng tiến trình**, không chuyển giá trị nanoTime qua các máy.
- Timeout 3 giây ở từng GET khác budget quan sát 60 giây. Ví dụ chưa giảm `HttpRequest.timeout` theo remaining budget ở lần cuối, nên tổng thời gian thực có thể vượt một chút.
- Status endpoint có thể trả `429`, `503`, `304` hoặc redirect; demo chủ ý dừng bằng exception ở những trường hợp khác `200` để giữ code rõ ràng.
- `BodyHandlers.ofString()` đọc hết body vào memory; với status JSON nhỏ có thể hợp lý nếu giới hạn kích thước bằng gateway/application. Với file lớn cần streaming/size limit.
- Nếu `POST` bị timeout, **không tạo key mới** để thử lại cùng ý định; cần tra cứu/replay đúng theo idempotency contract.
- Hostname `api.example.test` là ví dụ; muốn chạy phải có sandbox API và dependency Jackson phù hợp.

### Phân biệt job generation với file download

Sau `state=SUCCEEDED`, client còn cần tải file từ `result.url`. Request tải file có thể gặp `200` nhưng body bị cắt, `Content-Encoding` lỗi hoặc response `206 Partial Content` theo Range. Cần kiểm tra HTTP framing, byte length, ETag/hash và chỉ công bố file sau khi tải đủ. **Job thành công không bảo đảm một transfer mạng về máy client cũng thành công.**

## 15. Demo Java HttpServer: trả `202` trước khi worker xong

Bài thử localhost này làm rõ `202` mà không phụ thuộc server bên ngoài. Code dùng **RAM**, tạo job trong `ConcurrentHashMap` và worker ngủ vài giây. **Đây không phải nền tảng job bền vững hoặc an toàn để đưa production.**

Lưu `ReportJobDemo.java` (JDK 17+):

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ReportJobDemo {
    static final class Job {
        final String id;
        volatile String state = "QUEUED";
        volatile int percent = 0;

        Job(String id) {
            this.id = id;
        }
    }

    static final Map<String, Job> jobs =
        new ConcurrentHashMap<>();
    static final ExecutorService workers =
        Executors.newFixedThreadPool(2);

    static void send(HttpExchange exchange,
                     int status,
                     String type,
                     String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
            "Content-Type", type
        );
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );
        exchange.sendResponseHeaders(status, bytes.length);

        try (var output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    static void work(Job job) {
        try {
            Thread.sleep(1000);
            job.state = "RUNNING";
            job.percent = 40;

            Thread.sleep(2000);
            job.percent = 100;
            job.state = "SUCCEEDED";

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            job.state = "FAILED";
        }
    }

    public static void main(String[] args)
            throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8094), 0
        );

        server.createContext("/", exchange -> {
            try {
                String path =
                    exchange.getRequestURI().getPath();
                String method = exchange.getRequestMethod();

                if ("/report-jobs".equals(path)
                        && "POST".equals(method)) {
                    byte[] requestBytes = exchange
                        .getRequestBody().readNBytes(8193);

                    if (requestBytes.length > 8192) {
                        send(exchange, 413, "text/plain",
                            "Request too large");
                        return;
                    }

                    String id = UUID.randomUUID().toString();
                    Job job = new Job(id);
                    jobs.put(id, job);
                    workers.execute(() -> work(job));

                    exchange.getResponseHeaders().set(
                        "Location", "/report-jobs/" + id
                    );
                    send(exchange, 202, "application/json",
                        "{\"jobId\":\"" + id
                        + "\",\"state\":\"QUEUED\","
                        + "\"statusUrl\":\"/report-jobs/"
                        + id + "\"}");
                    return;
                }

                if (path.startsWith("/report-jobs/")
                        && "GET".equals(method)) {
                    String id = path.substring(
                        "/report-jobs/".length()
                    );
                    Job job = jobs.get(id);

                    if (job == null) {
                        send(exchange, 404, "text/plain",
                            "Job not found");
                        return;
                    }

                    String result =
                        "SUCCEEDED".equals(job.state)
                        ? ",\"result\":{\"url\":\"/reports/"
                          + id + "\"}"
                        : "";

                    send(exchange, 200, "application/json",
                        "{\"jobId\":\"" + id
                        + "\",\"state\":\"" + job.state
                        + "\",\"progress\":{\"percent\":"
                        + job.percent + "}" + result + "}");
                    return;
                }

                if (path.startsWith("/reports/")
                        && "GET".equals(method)) {
                    String id = path.substring(
                        "/reports/".length()
                    );
                    Job job = jobs.get(id);

                    if (job == null
                            || !"SUCCEEDED".equals(job.state)) {
                        send(exchange, 404, "text/plain",
                            "Result not ready");
                        return;
                    }

                    send(exchange, 200, "text/csv",
                        "report_id,total\n" + id + ",123\n");
                    return;
                }

                send(exchange, 404, "text/plain",
                    "Unknown route");
            } finally {
                exchange.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(4)
        );
        server.start();

        System.out.println(
            "Listening on http://127.0.0.1:8094"
        );
        // Dừng bằng Ctrl+C sau khi thử.
    }
}
```

Chạy server:

```bash
java --add-modules jdk.httpserver ReportJobDemo.java
```

Ở terminal khác, tạo job:

```bash
curl --silent --show-error --include \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"reportType":"demo"}' \
  'http://127.0.0.1:8094/report-jobs'
```

Server trả `202` cùng `jobId` ngẫu nhiên. Thay giá trị thực nhận vào các lệnh sau:

```bash
curl --silent --show-error --include \
  'http://127.0.0.1:8094/report-jobs/JOB_ID'

curl --silent --show-error --include \
  'http://127.0.0.1:8094/reports/JOB_ID'
```

Ở request status đầu, job có thể `QUEUED` hoặc `RUNNING`; vài giây sau có thể `SUCCEEDED`. Trước `SUCCEEDED`, `GET /reports/JOB_ID` trả `404` theo chính demo này.

### Những giới hạn cố ý của server demo

- **Có:** 202 nhanh, job ID, background worker, polling GET và report chỉ xuất hiện sau SUCCEEDED.
- **Không có:** persistence, auth, user/tenant scoping, idempotency, request JSON validation, retry, lease, TTL, rate limiting, bounded queue và cancellation API.
- `ConcurrentHashMap` nằm trong RAM; restart server làm mất trạng thái. Một request mới tạo ID mới dù payload giống hệt.
- `newFixedThreadPool` có queue chờ không giới hạn theo job policy; sản phẩm thật cần admission control/bounded queues.
- Kết quả CSV ở đây chỉ là dữ liệu giả định để quan sát protocol; không phải file xuất báo cáo thực.
- Demo chỉ bind **`127.0.0.1`**, tuyệt đối không công bố lên Internet hay dùng để xử lý dữ liệu nhạy cảm.

Để cam kết accept bền vững, cần **ghi trạng thái job/intent và xử lý enqueue/recovery an toàn trước khi trả 202**; demo in-memory không làm được.

## 16. Timeout của HTTP caller khác vòng đời công việc

Một thiết kế tốt nên phân biệt nhiều đồng hồ:

| Timer/deadline | Phạm vi | Khi hết hạn |
|---|---|---|
| **Submit request timeout** | POST gửi job → nhận 202 | Client không biết job đã accept chưa; phải reconcile |
| **Polling GET timeout** | Một GET status | Không nhận status lần này; job có thể đang chạy |
| **Observation deadline** | Màn hình theo dõi → ngừng chờ | UI dừng polling; không tự hủy job |
| **Queue wait deadline** | Enqueue → worker bắt đầu | Job có thể hết giá trị trước khi chạy |
| **Execution deadline** | Worker → hoàn tất theo policy | Job phải kết thúc/đưa vào failure/recovery |
| **Result retention** | Hoàn tất → kết quả hết hạn/lưu trữ | Download URL có thể không còn, không đổi quá khứ job |

Ví dụ minh họa:

```text
POST timeout:              3 s
Mỗi GET status timeout:    2 s
UI observation deadline:  60 s
Queue wait cap:           30 s
Worker execution cap:     90 s
Result retention:         24 h
```

Job chạy 90 giây **không bắt buộc thất bại** khi người dùng đóng UI sau 60 giây, nếu đó là một **background job độc lập**. Ngược lại, một job vô giá trị khi caller bỏ chờ có thể có contract **cancel-on-disconnect**, nhưng phải đảm bảo an toàn với side effects.

### Acceptance không chắc chắn khi chính POST timeout

Nếu client timeout ngay lúc server đang persist job, có thể server đã lưu rồi nhưng response 202 chưa về. **Không sinh key mới** và POST lại mù quáng; dùng stable operation ID/idempotency hoặc endpoint tra cứu theo key.

### Status GET timeout không làm job FAILED

Một `GET /report-jobs/{id}` timeout nghĩa **caller không có trạng thái mới**, không tự đổi worker từ SUCCEEDED sang FAILED. Giữ ID, poll lại có giới hạn và thông báo “Chưa cập nhật được tiến độ”.

## 17. Worker: retry, lease và durable queue

Ngay cả khi client không retry, worker cũng có thể nhận cùng job nhiều lần sau crash:

```text
API ghi job-874 → QUEUED
Worker A nhận job → RUNNING
Worker A tạo file xong
Worker A crash trước khi cập nhật SUCCEEDED
Lease hết hạn, queue phát lại
Worker B có thể chạy lại job-874
```

Vì thế cần hơn một `if (state == RUNNING)` trong RAM:

1. **Durable job ID và state** để restart không làm mất công việc.
2. **Visibility timeout/lease** để worker khác phục hồi nếu worker hiện tại chết.
3. **Fencing token/version** để worker cũ hoàn tất muộn không ghi đè kết quả mới.
4. **Idempotent output** với tên file/manifest ổn định và atomic publish sau khi ghi đủ.
5. **Bounded retries + backoff/jitter**, phân biệt lỗi tạm với lỗi chắc chắn.
6. **Unique key** khi client submit lặp và dedup ở worker nếu broker phát event lại.
7. **Job deadline/resource quota** để không giữ CPU/DB/queue vô hạn.

### Transactional outbox

Nếu API ghi job vào DB và cần gửi event tới message broker, một hướng kiến trúc:

```text
Trong một DB transaction:
    INSERT job state=QUEUED
    INSERT outbox event=JobAccepted
    COMMIT

Outbox publisher:
    gửi event qua broker
    retry nếu chưa ACK

Worker:
    dedup event/job ID
    claim job an toàn
    ghi kết quả cuối
```

Outbox giúp tránh tình trạng **DB đã lưu job nhưng event bị mất** giữa hai bước không nguyên tử. Publisher vẫn có thể gửi lại, nên worker phải idempotent; không thể suy ra “exactly-once delivery” chỉ từ outbox.

### Quá tải và từ chối tiếp nhận

Nếu hệ thống không thể nhận thêm việc theo chính sách, có thể trả:

- `429 Too Many Requests` khi caller vượt quota/rate limit.
- `503 Service Unavailable` khi queue/worker chưa sẵn sàng.
- `413 Content Too Large` khi request vượt giới hạn.
- `400`/`422` cho input không hợp lệ theo contract.

Không nên trả `202` rồi **âm thầm bỏ job** khi queue đầy. Nếu đã chấp nhận theo một durable contract, server cần bền vững hóa và cung cấp cách theo dõi/recovery.

## 18. Hủy job không giống hủy polling

Người dùng đóng trang hoặc bấm “Dừng theo dõi” thường chỉ khiến browser **ngừng gọi GET status**. Worker vẫn có thể tiếp tục. Nếu muốn hủy **công việc nghiệp vụ**, cần endpoint riêng:

```http
POST /report-jobs/job-874/cancel HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server có thể trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /report-jobs/job-874

{"jobId":"job-874","state":"CANCELLING"}
```

Client tiếp tục `GET /report-jobs/job-874` để biết job đã `CANCELLED`, hoặc **đã `SUCCEEDED` trước khi yêu cầu hủy tới**. 202 tại endpoint cancel chỉ là **tiếp nhận yêu cầu hủy**, không bảo đảm đã dừng tác vụ.

### Race giữa cancel và commit

```text
Worker hoàn thành + commit kết quả
Người dùng gửi POST /cancel
Server phát hiện job đã SUCCEEDED
→ Không được báo CANCELLED sai
```

Nếu job đã gây side effect ngoài hệ thống, hủy muộn có thể cần **compensation** với trạng thái riêng, không thể đảo ngược commit bằng việc hủy HTTP stream.

### Gọi hủy nhiều lần

Một request cancel cũng có thể mất response. API nên quy định rõ **idempotency của việc yêu cầu hủy cùng job**, xử lý nhiều lần mà không tạo side effect mới. Dùng atomic state transition và quyền owner để đảm bảo không hủy nhầm job.

**Không dùng GET để gây side effect hủy**: GET có safe semantics, có thể bị prefetch/caching. Hãy dùng POST/DELETE hoặc method phù hợp với hợp đồng resource, kiểm tra authentication/authorization.

## 19. Bảo mật status, kết quả và cancel endpoint

Một `jobId` có thể bị đoán, bị lộ trong URL, log hoặc lịch sử browser. **Biết ID không đồng nghĩa có quyền xem hay hủy công việc**.

Một job xuất báo cáo tài chính có thể chứa dữ liệu cá nhân hoặc dữ liệu tổ chức. Cần kiểm soát ít nhất:

| Vùng | Rủi ro | Biện pháp |
|---|---|---|
| `POST /report-jobs` | Caller tạo job quá tốn kém hoặc ngoài quyền | Authentication, authorization, quota và validation input |
| `GET /report-jobs/{id}` | Người khác đoán ID xem trạng thái/metadata | Kiểm tra owner/tenant ở mọi GET |
| `POST /report-jobs/{id}/cancel` | Caller hủy job của người khác | Authorization riêng cho hành động hủy |
| `GET /reports/{id}` | File kết quả chứa thông tin nhạy cảm | Quyền truy cập tách khỏi status job, signed URL có hạn |
| `statusUrl` trong response | Chuyển client/backend sang host lạ | Allowlist origin/path, không chuyển token tùy tiện |
| `Idempotency-Key` | Key lộ hoặc dùng lại giữa tenants | Scope theo tenant, validate, bảo vệ key và retention |
| Trạng thái/lỗi chi tiết | Rò tên bảng, truy vấn, đường dẫn nội bộ | Trả error code an toàn, giữ stack trace trong log được bảo vệ |
| Cache/CDN | Trả trạng thái của người khác | `Cache-Control`, partition theo auth, review CDN behavior |
| Polling | DDoS/rate amplification | Rate limit, interval, concurrency quota, backoff |

### Không dựa vào UUID như cơ chế ủy quyền

Một UUID khó đoán giúp giảm nguy cơ dò ngẫu nhiên, nhưng **không thay thế quyền truy cập**. Server phải kiểm tra người gọi thuộc tenant nào, có quyền tạo/đọc/hủy report không, và file chứa nguồn dữ liệu nào.

### Signed URL có thể hết hạn dù job đã thành công

Nếu status resource cung cấp `result.url` là signed URL ngắn hạn, người dùng có thể nhìn thấy `SUCCEEDED` nhưng nhấn Download sau một giờ thì được `403`/response hết hạn. Điều đó không biến job trước đó thành FAILED. API nên có cách **lấy URL mới** qua endpoint được xác thực, hoặc định nghĩa rõ TTL kết quả.

Không log nguyên query string của signed URL, bearer token, cookie hay dữ liệu report nhạy cảm. Dùng `jobId` và trace reference an toàn để chẩn đoán.

### CSRF và hành động thay đổi trạng thái

Nếu ứng dụng web dùng cookie authentication, các endpoint `POST /report-jobs` và `POST /cancel` phải xét **CSRF protection** theo mô hình auth/site. Việc một GET status được xem là safe không có nghĩa GET không cần authorization.

## 20. Quan sát nhiều tầng: phân biệt “nhận việc” với “làm xong”

Một hệ thống job dài hạn cần **trace theo operation ID** qua các request HTTP riêng biệt và qua worker.

Ví dụ log minh họa:

```text
client:
  operation_id=req-7c2a
  submit_http_status=202
  job_id=job-874
  submit_elapsed_ms=240
  observation_state=RUNNING
  poll_attempt=3

api:
  request_id=http-101
  operation_id=req-7c2a
  job_id=job-874
  acceptance_persisted=true
  response_status=202
  queue_name=reports
  enqueue_elapsed_ms=18

worker:
  job_id=job-874
  worker_attempt=1
  state=SUCCEEDED
  queue_wait_ms=1150
  execution_ms=8750
  output_resource=r-874
  output_bytes=1520000
```

Đây là **schema log tự định nghĩa**, không phải headers tiêu chuẩn của HTTP. Một HTTP request `GET status` có request ID mới nhưng nên chứa **jobId/operation ID cũ** để nối dữ liệu qua các lần polling.

### Các metric quan trọng

| Metric | Câu hỏi được trả lời |
|---|---|
| `submit_latency_p50/p95/p99` | POST nhận việc có nhanh đúng SLO không? |
| `accepted_jobs_total` | Có bao nhiêu việc thực sự được accept? |
| `enqueue_failures_total` | Tác vụ có bị mất ngay lúc tiếp nhận không? |
| `queue_depth` / `queue_wait_duration` | Queue có backlog hoặc đói worker không? |
| `worker_execution_duration` | Tạo report tốn bao lâu? |
| `job_success/failure/cancel_rate` | Chất lượng xử lý nghiệp vụ |
| `job_age_by_state` | Có QUEUED/RUNNING/UNKNOWN tồn tại bất thường không? |
| `job_retry_attempts` | Có worker retry storm không? |
| `status_poll_rate` | Endpoint GET status có bị quá tải không? |
| `client_observation_timeout` | UI hết hạn quan sát nhưng job vẫn chạy bao nhiêu lần? |
| `result_download_success` | File có được tải trọn vẹn sau khi job tạo xong không? |

**Không cộng các latency lồng nhau** như client total + gateway request + DB span rồi gọi là tổng latency. Với job async, có **submit latency**, **queue wait**, **worker execution**, **status visibility lag** và **download duration** là các pha riêng.

### Chẩn đoán job kẹt

Nếu `state=RUNNING` quá lâu:

1. Worker có heartbeat/lease còn sống không?
2. Worker đang chờ DB, external API hay upload file?
3. Execution deadline có hiệu lực thật không?
4. Worker đã crash nhưng state chưa được thu hồi?
5. Có deadlock/lock wait hoặc output storage unavailable?
6. Worker cũ còn ghi sau khi lease đã mất không?
7. Kết quả đã tạo nhưng state update thất bại?
8. Reconciliation có thể xác minh kết quả và sửa state an toàn không?

Một `GET status` trả 200 không có nghĩa toàn hệ thống đang khỏe: status service có thể còn hoạt động trong khi worker đã dừng nhận queue.

## 21. Polling, SSE, WebSocket và webhook: chọn kênh theo dõi

`202` chỉ định nghĩa việc chấp nhận xử lý; **không bắt buộc cách thông báo hoàn tất phải là polling**.

| Cơ chế | Ưu điểm | Đổi lại |
|---|---|---|
| **Polling GET** | Đơn giản, phù hợp HTTP/cache/auth, dễ resume qua jobId | Nhiều requests nếu interval quá ngắn |
| **Conditional GET/ETag** | Giảm body khi state chưa đổi | Vẫn tạo HTTP request; cần cache validator đúng |
| **Long polling** | Giảm polling rỗng bằng cách server chờ event hoặc timeout | Kết nối dài chịu proxy/read timeout, quota |
| **Server-Sent Events (SSE)** | Server push trạng thái theo HTTP response stream | Cần xử lý reconnect, heartbeat, buffering và quyền truy cập |
| **WebSocket** | Giao tiếp hai chiều liên tục | Quản lý connection, state, auth, reconnect phức tạp hơn |
| **Webhook** | Hợp backend-to-backend: server gửi event khi xong | Cần endpoint nhận, chữ ký, retry, idempotency và chống replay |

### Ví dụ SSE chỉ để **theo dõi**, không thay đổi ý nghĩa 202

Client POST nhận job ID:

```text
POST /report-jobs → HTTP 202, jobId=job-874
GET /report-jobs/job-874/events → stream text/event-stream
```

Server gửi:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: progress
data: {"jobId":"job-874","state":"RUNNING","percent":40}

event: completed
data: {"jobId":"job-874","state":"SUCCEEDED"}

```

Response `text/event-stream` này có thể kéo dài, nên **không dùng deadline ngắn giống GET JSON nhỏ** để buộc stream phải hoàn tất; thay bằng establishment/idle heartbeat/stream lifetime policy. Proxy buffering có thể khiến heartbeat bị giữ lại, nên cần kiểm tra streaming config.

SSE/WebSocket cũng **không thay thế status resource bền vững**: nếu client mất mạng lúc event `completed` được gửi, lúc reconnect vẫn nên có cách `GET /report-jobs/job-874` để đọc trạng thái cuối cùng.

### Webhook cũng có thể đến lặp

Một server gửi webhook “job succeeded” nhưng mất acknowledgment có thể gửi lại cùng event. Bên nhận cần **event ID, signature verification, timestamp/replay protection, idempotency và retry policy**. Không được tự cho rằng webhook được chuyển phát đúng một lần.

## 22. Các tình huống lỗi thường gặp trong vòng đời `202`

| Giai đoạn | Tình huống | Cách hiểu và hành động |
|---|---|---|
| Submit | POST timeout trước khi nhận 202 | **UNKNOWN acceptance**; tra theo operation key hoặc retry cùng key nếu có contract |
| Submit | Server trả 202 nhưng queue persist không thành công | Lỗi triển khai durable contract; cần khôi phục/alert |
| Submit | Gửi lại POST cùng key nhưng payload khác | Reject conflict theo idempotency contract |
| Queue | Job nằm QUEUED quá SLA | Kiểm tra queue depth, worker và queue wait deadline |
| Running | Worker crash giữa bước upload | Retry/reconcile, chỉ commit output hoàn chỉnh |
| Running | Một job bị worker chạy hai lần | Lease/fencing/dedup và idempotent output |
| Polling | GET status timeout | **Không phải job FAILED**; retry GET có giới hạn |
| Polling | GET status trả 200 + FAILED | Status endpoint thành công, job kết thúc lỗi |
| Polling | GET status trả 304 | Không có body mới; dùng representation cache hợp lệ |
| Polling | GET status trả 429 | Giảm tần suất và backoff theo policy |
| Polling | GET status trả 404 ngay sau 202 | Xem consistency/ACL/routing; không tạo job mới ngay |
| Completion | Job SUCCEEDED nhưng file GET trả 403 | Xem auth/signed URL expiry; job có thể vẫn SUCCEEDED |
| Completion | GET result nhận 200 rồi body bị cắt | Download chưa xong, không đổi job state thành FAILED |
| Cancel | Client đóng tab | Thường chỉ dừng theo dõi, worker vẫn chạy |
| Cancel | POST /cancel trả 202 | Yêu cầu hủy đã accept, chưa xác nhận CANCELLED |
| Retention | Status job hết hạn và trả 410 | Phải hiểu contract về TTL, không đoán kết quả cũ |
| Redirect | 303 tới result | Theo redirect chain và xác minh Content-Type/status cuối |

### 202 có thể bị mất trên mạng

Trường hợp server đã persist job rồi gửi response `202` nhưng kết nối bị reset là rất quan trọng. Từ góc nhìn client, đây **không khác** một POST chưa accept nếu không có operation key/status lookup. Với workload đắt tiền, xử lý **ambiguous acceptance** không kém phần quan trọng so với theo dõi worker.

### Không dùng HTTP status của GET polling làm trạng thái nghiệp vụ

Ví dụ:

```text
GET /report-jobs/job-874
HTTP 200
body: {"state":"FAILED"}
```

Ở đây **HTTP GET đã hoàn tất thành công**, nhưng **job thất bại**. Nếu hệ thống monitoring chỉ đếm HTTP 5xx, nó có thể bỏ sót hàng nghìn job FAILED. Cần metric riêng theo state.

## 23. Thực hành bằng `curl`: từ tạo job tới tải kết quả

Giả sử demo Java `ReportJobDemo` đang chạy tại `127.0.0.1:8094`.

### Bước 1 — Tạo job

```bash
curl --silent --show-error --include \
  --max-time 3 \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"reportType":"demo"}' \
  'http://127.0.0.1:8094/report-jobs'
```

Kiểm tra trong response:

- HTTP status là `202 Accepted`.
- Có `Location: /report-jobs/JOB_ID`.
- Body có `jobId` và `state: QUEUED` (hoặc trạng thái thời điểm server tạo response).
- Không có file báo cáo trong body response `202`.

### Bước 2 — Poll status

Thay `JOB_ID` bằng giá trị thực tế nhận ở bước 1:

```bash
curl --silent --show-error --include \
  --max-time 3 \
  'http://127.0.0.1:8094/report-jobs/JOB_ID'
```

Gọi lại sau vài giây. Đọc **field `state`** trong JSON, không chỉ HTTP status `200`.

### Bước 3 — Khi `SUCCEEDED`, tải kết quả

```bash
curl --silent --show-error --include \
  --max-time 5 \
  'http://127.0.0.1:8094/reports/JOB_ID'
```

Demo trả CSV nhỏ, `Content-Type: text/csv`. Với file lớn trong production, dùng streaming, partial-file protection, ETag/Range và integrity check nếu contract cung cấp.

### Bước 4 — Thử hiện tượng timeout phía caller

```bash
curl --silent --show-error \
  --max-time 0.001 \
  --write-out 'exit=%{exitcode} http=%{http_code}\n' \
  'http://127.0.0.1:8094/report-jobs/JOB_ID'
```

Thời gian cực ngắn chỉ để quan sát local timeout; kết quả có thể khác tùy máy và scheduling, nên không đảm bảo luôn báo exit 28. Nếu curl hết hạn, exit code thường **28**, trong khi `http=000` cho biết không có HTTP status phù hợp tại thời điểm lỗi. Điều đó **không tự làm job FAILED**.

**Curl exit code khác HTTP status:** `curl exit 22` có thể xảy ra khi bật `--fail-with-body` cho HTTP 4xx/5xx; nhưng `202` hay `200` là **response status** trên wire. `200` khi GET status vẫn có thể đi với job FAILED trong body.

### Bước 5 — Kiểm tra demo không có idempotency

Gửi cùng payload `POST` lần thứ hai vào demo sẽ tạo **job ID khác**, vì demo **không hỗ trợ `Idempotency-Key`**. Đây là minh họa rủi ro tạo nhiều job nếu POST mất response rồi caller retry không kiểm soát.

Chỉ thử trong localhost/sandbox được phép. Không chuyển bài thử thành lệnh tạo nhiều công việc nặng lên service production.

## 24. Checklist thiết kế API `202` có thể vận hành

Trước khi triển khai cho production, kiểm tra:

- [ ] `202` chỉ được dùng khi job **đã được accept theo contract**; không âm thầm drop job.
- [ ] Response trả **job ID và status URL** ổn định, dễ tra cứu.
- [ ] API công bố `state`, terminal states, lỗi và semantics của progress.
- [ ] GET status có authentication/authorization theo tenant.
- [ ] Client poll có interval, jitter, budget và xử lý `429`/`503`.
- [ ] `Retry-After` trên 202/200 được mô tả như **gợi ý polling theo contract** nếu dùng.
- [ ] Caching/ETag/304 được kiểm soát; không để stale state làm UX sai.
- [ ] POST submit có **idempotency contract** cho trường hợp response 202 bị mất.
- [ ] Queue/DB state bền vững và có recovery khi API/worker restart.
- [ ] Worker có lease, dedup/fencing, bounded retries và deadline riêng.
- [ ] Có quota/bounded queue/admission control để chống quá tải.
- [ ] Output được ghi hoàn chỉnh rồi mới đánh dấu SUCCEEDED.
- [ ] Status resource và result resource có **TTL/retention tách biệt**.
- [ ] Có cách hủy **nghiệp vụ** rõ ràng, khác hủy polling/đóng tab.
- [ ] Cancel/finish race có state transition nguyên tử, không báo CANCELLED giả.
- [ ] Redirect, signed URL, HTTP media type và file integrity được kiểm tra.
- [ ] Trace xuyên từ submit → queue → worker → status → download.
- [ ] Người dùng được thông báo rõ **đang xử lý/chưa xác nhận/đã xong/thất bại**.
- [ ] Không log bearer token, signed URL hay dữ liệu report nhạy cảm.

## 25. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| `202 Accepted` = job thành công | Báo thành công giả cho người dùng | Đọc terminal business state |
| POST tạo job rồi giữ connection tới khi file xong | Vẫn bị proxy/client timeout | Trả 202 sớm, xử lý nền |
| Dùng một `fetch` Promise trong nhiều phút | Không có status resource/recovery | POST accept + GET status |
| GET status `200` nghĩa report đã sẵn sàng | `200` chỉ thành công của GET | Đọc `state`/`result` |
| Trả 202 trước khi job được persist mà không có recovery | Job có thể mất khi server crash | Durable acceptance/queue |
| Mỗi lần retry POST sinh key mới | Nhiều job cùng nội dung | Stable operation key/idempotency |
| Poll liên tục không nghỉ | Quá tải status endpoint | Interval, jitter, Retry-After, quota |
| Bỏ qua `429` | Rate limit và retry storm | Backoff phù hợp |
| `304` thì parse JSON | 304 không có body mới | Dùng cached representation hợp lệ |
| Bật cache lâu cho status mà không revalidate | UI mãi thấy RUNNING | no-store hoặc validators đúng |
| Client timeout khi polling thì đánh job FAILED | Nhầm network với business state | Tiếp tục tra cứu có giới hạn |
| Đóng tab nghĩa là cancel job | Worker vẫn có thể chạy | Cancel API riêng |
| API cancel trả 202 nghĩa đã dừng | Có thể mới CANCELLING | Theo dõi tới terminal state |
| Dùng GET để hủy job | Vi phạm safe semantics | POST/DELETE theo contract |
| Worker retry không có fencing | Worker cũ ghi đè kết quả mới | Lease/version/fencing token |
| Job result URL lộ cho tenant khác | Rò dữ liệu | Authorization và URL hạn chế |
| Job SUCCEEDED nhưng file tải dở vẫn coi complete | File hỏng | Kiểm tra download completion |
| Không có retention cho trạng thái và kết quả | Rò dữ liệu, tăng storage vô hạn | TTL và chính sách xóa |
| Chỉ đếm HTTP 5xx | Không thấy job `FAILED` bên trong HTTP 200 | Business-state metrics riêng |
| Nghĩ `Location` bắt buộc cho mọi 202 | Contract giả định sai | Công bố status discovery rõ |

## 26. Bài tập tự kiểm tra

**Câu 1.** Server nhận một yêu cầu tạo report và trả `202 Accepted`. Có chắc file CSV đã được tạo thành công không?

**Đáp án:** Không. `202` cho biết request được chấp nhận để xử lý; công việc có thể chưa bắt đầu hoặc thất bại sau đó.

**Câu 2.** Vì sao nên có `GET /report-jobs/{id}` thay vì yêu cầu client giữ nguyên POST connection nhiều phút?

**Đáp án:** Status resource tách vòng đời job khỏi một HTTP request/connection, giúp client theo dõi, resume sau mất mạng và giảm phụ thuộc proxy timeout của request đầu.

**Câu 3.** `GET /report-jobs/job-874` trả HTTP `200` với `{"state":"RUNNING"}`. Report đã hoàn thành chưa?

**Đáp án:** Chưa. HTTP GET status thành công, nhưng job vẫn RUNNING.

**Câu 4.** `POST /report-jobs` trả 202 nhưng response bị mất. Client nên lập tức tạo key mới và POST lại không?

**Đáp án:** Không. Server có thể đã tạo job. Dùng cùng operation key và contract tra cứu/retry idempotent để tránh tạo trùng.

**Câu 5.** `Retry-After: 3` trong response `202` có bắt buộc mọi HTTP client tự đợi 3 giây rồi GET không?

**Đáp án:** Không. Dùng nó làm gợi ý polling là lựa chọn hợp đồng API; HTTP `202` không tự quy định một lịch polling chung.

**Câu 6.** Status resource dùng ETag và trả `304 Not Modified`. Client có nên gọi `response.json()` trên body 304 không?

**Đáp án:** Không. 304 không có body mới; dùng cached representation hợp lệ và giữ lịch polling.

**Câu 7.** `Cache-Control: no-cache` có nghĩa response không được lưu ở bất kỳ cache nào không?

**Đáp án:** Không. no-cache yêu cầu revalidation trước khi tái sử dụng theo HTTP caching; no-store ngăn lưu theo semantics tương ứng.

**Câu 8.** Client polling trong 60 giây rồi hết observation deadline. Worker có bắt buộc ngừng không?

**Đáp án:** Không. Observation deadline là của client/UI, khác execution deadline và cancel business job.

**Câu 9.** Status GET trả `404` ngay sau khi POST nhận `202`. Có chắc job chưa từng tồn tại không?

**Đáp án:** Không. Có thể consistency lag, routing/ACL hoặc contract lỗi. Không tạo job mới ngay mà chưa đối soát.

**Câu 10.** `GET /report-jobs/{id}` trả HTTP `200` với `{"state":"FAILED"}`. Metric nào nên ghi?

**Đáp án:** HTTP request status GET thành công, **job state thất bại**. Cần metric business-state failures riêng, không chỉ đếm HTTP 5xx.

**Câu 11.** Hai worker cùng lấy job do lease bị hết hạn. Cơ chế nào tránh worker cũ ghi đè trạng thái mới?

**Đáp án:** Atomic claim và fencing token/version khi commit, cùng idempotent output/deduplication.

**Câu 12.** Một job đã SUCCEEDED nhưng signed URL download hết hạn. Có phải chuyển job sang FAILED?

**Đáp án:** Không tự động. Job đã tạo xong kết quả; phải cấp URL mới hoặc thông báo hết hạn quyền tải theo contract.

**Câu 13.** Server trả `202` trước khi ghi job vào storage, sau đó crash. Rủi ro gì?

**Đáp án:** Client tin request được tiếp nhận nhưng job có thể không tồn tại. Cần durable acceptance hoặc recovery contract trước 202.

**Câu 14.** Client muốn cancel job. Có nên dùng `GET /report-jobs/job-874/cancel` làm thay đổi trạng thái không?

**Đáp án:** Không. GET có safe semantics. Dùng POST/DELETE hoặc method phù hợp contract và authorization.

**Câu 15.** Cancel endpoint trả `202` với `CANCELLING`. Có thể ghi UI “Đã hủy” ngay không?

**Đáp án:** Không. Chờ `CANCELLED` được xác nhận; job có thể đã SUCCEEDED trước lúc cancel.

**Câu 16.** Vì sao cần kiểm tra owner/tenant ở `GET /report-jobs/{id}` dù ID là UUID?

**Đáp án:** UUID khó đoán không thay thế authentication/authorization. Status và result có thể chứa dữ liệu nhạy cảm.

**Câu 17.** Khi một request polling GET timeout, ứng dụng có nên gửi lại POST tạo job không?

**Đáp án:** Không. Timeout GET status không chứng minh job thất bại hay bị mất; giữ jobId và thử GET lại có giới hạn.

**Câu 18.** `202` có bắt buộc đi kèm `Location` không?

**Đáp án:** Không. Location/statusUrl là một contract thiết kế hữu ích, không phải thuộc tính bắt buộc cho mọi 202.

**Câu 19.** Một endpoint trả `303 See Other` tới file khi job xong. Client cần kiểm tra gì?

**Đáp án:** Redirect chain, URL cuối được phép, method, status và `Content-Type`; không mù quáng parse response cuối như JSON trạng thái.

**Câu 20.** Tại sao SSE hay webhook vẫn nên đi kèm status resource bền vững?

**Đáp án:** Client hoặc webhook consumer có thể mất sự kiện khi offline; GET status giúp phục hồi và xác minh terminal state.

**Câu 21.** Trong report generation, worker đã ghi file xong nhưng crash trước khi cập nhật trạng thái. Nên tạo report mới ngay bằng ID khác không?

**Đáp án:** Không tự động. Cần đối soát output theo jobId, dedup và recovery, chỉ thực thi lại khi an toàn.

**Câu 22.** Khi tải report, client nhận HTTP 200 nhưng kết nối bị reset giữa file. Job `SUCCEEDED` có tự thành `FAILED` không?

**Đáp án:** Không. Công việc tạo báo cáo vẫn có thể đã thành công; **download transfer** không hoàn chỉnh và có thể retry/resume theo contract.

## Ghi nhớ

- **`202 Accepted` nghĩa là tiếp nhận để xử lý, không phải hoàn tất.** Request có thể chưa bắt đầu và có thể thất bại sau đó.
- Hãy tách **submit request**, **job status**, **result resource** và **cancel operation**; mỗi phần có URL, method, HTTP status và deadline riêng.
- `GET status` có thể trả `200 OK` với `state=RUNNING` hoặc `FAILED`. **HTTP status của lần tra cứu khác business status của job.**
- Đọc `jobId`/`statusUrl`, polling có **interval, Retry-After theo contract, backoff/jitter, quota và observation deadline**; dừng khi terminal state.
- Nếu status hỗ trợ **ETag/304**, không parse body của 304; phân biệt `Cache-Control: no-cache` với `no-store`.
- **POST submit bị timeout có thể đã tạo job.** Dùng stable operation key và idempotency contract; không sinh job mới vô điều kiện.
- **Durable acceptance** phải được thiết kế: persist/queue/recovery trước khi xác nhận 202 theo hợp đồng. Worker cần lease/fencing/dedup/retry an toàn.
- **Hủy theo dõi không phải hủy job.** Cancel endpoint có thể trả 202 nhưng cần xác nhận trạng thái `CANCELLED` thực tế.
- Bảo vệ status, cancel và result theo user/tenant; không để `jobId`, `Location` hoặc signed URL trở thành đường rò dữ liệu.
- Job `SUCCEEDED` chưa chắc **file đã tải hoàn chỉnh** trên client. Download vẫn cần kiểm tra framing, media type và integrity.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: 202 Accepted, 200/201/204/303, Location, Retry-After, safe/idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Cache-Control, ETag, conditional validation](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1 message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 streams](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3 streams](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [MDN — HTTP 202 Accepted](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/202)
- [MDN — Retry-After](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Retry-After)
- [MDN — Conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [curl — manpage](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
