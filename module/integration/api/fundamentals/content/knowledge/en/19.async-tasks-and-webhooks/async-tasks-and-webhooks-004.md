# Polling tiến độ với khoảng chờ, thời hạn và kết quả cuối cùng

Một API có thể nhận yêu cầu trong vài trăm mili giây nhưng phải chạy hàng phút để tạo báo cáo, nhập tệp, xử lý dữ liệu hoặc đồng bộ với đối tác. Nếu giữ một kết nối HTTP mở suốt quá trình, client có thể gặp timeout, gateway ngắt kết nối, người dùng đóng trình duyệt hoặc mạng di động bị gián đoạn. Tuy nhiên, **HTTP request kết thúc không đồng nghĩa tác vụ nghiệp vụ đã hoàn tất**.

Cách phổ biến là biến công việc dài thành một **tài nguyên tác vụ (job/task)**. Client gửi yêu cầu, nhận mã theo dõi, sau đó **polling**: định kỳ gọi API trạng thái để biết công việc đang chờ, đang chạy, đã hoàn tất hay đã thất bại. Khi hoàn tất, client lấy kết quả theo hợp đồng riêng.

Điều khó không phải chỉ là viết vòng lặp `while (status !== "completed")`. Một thiết kế polling đáng tin cậy phải trả lời:

- **Poll lúc nào?** Khoảng chờ có cố định, tăng dần, có jitter, có gợi ý từ server không?
- **Chờ tới bao giờ?** Deadline chờ của client khác thời hạn của job thế nào?
- **Khi nào dừng?** Trạng thái cuối cùng là gì, có bao gồm thất bại, hủy và hoàn tất một phần không?
- **Khi nào lấy kết quả?** Kết quả có thể chưa đồng bộ với trạng thái không, có hạn tải xuống không?
- **Nếu poll bị lỗi?** `429`, `503`, timeout mạng và `401` có được thử lại giống nhau không?
- **Ai được theo dõi?** Một người dùng có được đọc job hoặc tải tệp của tenant khác không?
- **Làm sao tránh bão polling?** Hàng nghìn client cùng hỏi mỗi giây có thể làm quá tải API trạng thái.

Bài học **“Polling tiến độ với khoảng chờ, thời hạn và kết quả cuối cùng”** thuộc chương **Tác vụ dài, bất đồng bộ và webhook** của module `INTEGRATION_API_FUNDAMENTALS`. Nội dung tiếp cận polling như một **hợp đồng giao tiếp API**: mô hình request–response, URI tài nguyên, HTTP status, representation/schema, lỗi, bảo mật, khả năng tương thích, độ tin cậy và hiệu năng phải được thiết kế cùng nhau.

Tình huống xuyên suốt: một khách hàng của `org_a` yêu cầu xuất báo cáo đơn hàng. Hệ thống phải thu thập dữ liệu, tổng hợp, tạo tệp và lưu kết quả. Client chỉ chờ vài giây cho **bước tiếp nhận**, nhưng công việc có thể kéo dài vài phút.

Sau bài này, bạn có thể:

1. Thiết kế endpoint nhận tác vụ, endpoint theo dõi và endpoint tải kết quả.
2. Định nghĩa state machine và phân biệt trạng thái chưa kết thúc với kết quả cuối.
3. Chọn polling interval, backoff, jitter và gợi ý nhịp từ server.
4. Tách client wait budget, job execution deadline và result retention.
5. Dùng `202`, `200`, `304`, `404`, `410`, `429` và `503` đúng ngữ nghĩa.
6. Xử lý ngắt mạng, retry, idempotency, hủy tác vụ và kết quả nhất quán.
7. Kiểm thử tải, quyền truy cập, trạng thái cuối và tình huống biên.

## 1. Polling là gì và phù hợp trong trường hợp nào?

**Polling** là việc client hỏi trạng thái của một tài nguyên theo khoảng thời gian, thay vì server chủ động đẩy mọi cập nhật tới client.

Ví dụ:

~~~text
T0     Client POST tạo export job
T0+1s  Client GET trạng thái → queued
T0+3s  Client GET trạng thái → running
T0+6s  Client GET trạng thái → running (progress 72%)
T0+9s  Client GET trạng thái → succeeded
T0+9s  Client GET kết quả → tải tệp JSON/CSV
~~~

Khoảng cách giữa các poll không nhất thiết đều nhau. Client có thể chờ lâu hơn khi job kéo dài, khi server yêu cầu giảm tải hoặc khi ứng dụng chuyển sang chế độ nền.

### Khi polling là lựa chọn hợp lý

- Công việc có thời gian hoàn tất không cố định, thường lâu hơn request HTTP bình thường.
- Client có thể gọi API lại một cách an toàn, không cần giữ kết nối mở.
- Trạng thái đã được lưu bền vững và có thể truy xuất qua ID.
- Số lượng client/tần suất polling được kiểm soát.
- Việc biết trạng thái chậm vài giây vẫn chấp nhận được.
- Client không có khả năng nhận webhook hoặc cần cơ chế fallback khi không có push.

### Khi polling có thể không phải tối ưu

- Trạng thái thay đổi liên tục mỗi vài mili giây và cần độ trễ rất thấp.
- Có hàng triệu client cùng poll quá dày, tải trạng thái lớn hơn tải xử lý.
- Client đã có kết nối streaming phù hợp và cần cập nhật gần thời gian thực.
- Server có thể gửi webhook đáng tin cậy đến một endpoint của đối tác.
- Công việc hoàn tất tức thì: không cần tự tạo workflow phức tạp chỉ để trả một kết quả đồng bộ.

**Polling là một trade-off về độ tươi của thông tin, số lượng request và độ phức tạp vận hành**, không phải giải pháp “miễn phí” cho mọi tác vụ.

## 2. Ba tài nguyên cần phân biệt: yêu cầu, tác vụ và kết quả

Một thiết kế tối thiểu:

~~~text
POST /v1/export-jobs
GET  /v1/export-jobs/{jobId}
GET  /v1/export-jobs/{jobId}/result
~~~

| Tài nguyên / operation | Vai trò | Ngữ nghĩa |
| --- | --- | --- |
| `POST /v1/export-jobs` | Tiếp nhận công việc | Tạo hoặc ghi nhận ý định xử lý |
| `GET /v1/export-jobs/{jobId}` | Quan sát trạng thái | Đọc snapshot tiến độ tại thời điểm truy vấn |
| `GET /v1/export-jobs/{jobId}/result` | Lấy kết quả | Chỉ khả dụng theo trạng thái, quyền và thời hạn |
| `POST /v1/export-jobs/{jobId}/cancellations` (tùy chọn) | Yêu cầu hủy | Không đồng nghĩa hủy tức thì |

Không cần **bắt buộc** tạo endpoint `/result` riêng: một số API trả kết quả nhỏ ngay trong representation của job. Nhưng phải chọn và công bố một mô hình nhất quán, tránh để client đoán vị trí kết quả từ chuỗi ID.

### Phân biệt job với tài nguyên nghiệp vụ

Nếu job là `job_901` để tạo báo cáo `report_517`:

- Job ID nhận diện **công việc thực thi**.
- Report ID nhận diện **tài nguyên kết quả**, có thể tồn tại lâu hơn job.
- File download URL có thể chỉ là **cách truy cập artifact**, không đồng nhất với report ID.
- Một request/job có thể sinh nhiều artifact hoặc không sinh artifact nếu thất bại.

Việc job `succeeded` có thể có nghĩa một báo cáo đã được tạo. Nó không tự có nghĩa file tải sẽ sống mãi hoặc client đã tải thành công.

## 3. Một luồng polling đầy đủ

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    participant Q as Job Queue
    participant W as Worker
    participant S as Result Store
    C->>A: POST /v1/export-jobs
    A->>A: Auth + validate + persist job
    A->>Q: Enqueue job
    A-->>C: 202 Accepted + Location
    Q->>W: Giao việc
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 + status=queued
    W->>W: Đang xử lý
    C->>A: GET status sau khoảng chờ
    A-->>C: 200 + status=running
    W->>S: Ghi artifact
    S-->>W: Xác nhận artifact sẵn sàng
    W->>A: Ghi trạng thái succeeded
    C->>A: GET status
    A-->>C: 200 + status=succeeded + result URI
    C->>A: GET /v1/export-jobs/job_901/result
    A-->>C: 200 + file (nếu còn hiệu lực)
~~~

Vòng này có thể đi qua gateway/CDN, network và nhiều service, nhưng **mỗi GET trạng thái chỉ đọc**, không được vô tình khởi chạy thêm công việc.

### Bất biến cần giữ

1. Job được ghi nhận bền vững trước khi API khẳng định đã nhận.
2. Client nhận một URI trạng thái hợp lệ và có quyền truy cập.
3. Polling không tự thực hiện lại side effect của job.
4. Trạng thái cuối không quay về trạng thái đang chạy tùy tiện.
5. `succeeded` chỉ được công bố khi kết quả theo hợp đồng thực sự sẵn sàng.
6. Nếu kết quả có TTL, URI và thời hạn phải được kiểm soát rõ ràng.
7. Timeout của client không tự khiến job hủy nếu contract không nói vậy.

## 4. `202 Accepted`: chấp nhận xử lý chưa phải hoàn tất

Request minh họa:

~~~http
POST /v1/export-jobs HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-token>
Content-Type: application/json
Idempotency-Key: export-orders-7821

{
  "reportType": "orders",
  "filters": {
    "createdFrom": "2026-11-01",
    "createdTo": "2026-11-27"
  },
  "format": "csv"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_901
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job_901",
  "type": "orders-export",
  "status": "queued",
  "createdAt": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v1/export-jobs/job_901"
  }
}
~~~

Ý nghĩa:

- `202` cho biết yêu cầu **đã được chấp nhận để xử lý**; xử lý có thể chưa bắt đầu hoặc chưa thành công.
- Header `Location` chỉ URI tài nguyên theo dõi theo **quy ước của API này**; HTTP không bắt buộc mọi `202` đều có `Location`.
- `Cache-Control: no-store` được dùng trong ví dụ để tránh lưu response có dữ liệu nhạy cảm; lựa chọn cache tùy mức độ bảo vệ.
- `Idempotency-Key` là hợp đồng ứng dụng để chống tạo job trùng khi POST bị retry.

### `201 Created` có sai không?

Không nhất thiết. Nếu ý nghĩa response là **tài nguyên job được tạo thành công**, `201 Created` cùng `Location` cũng có thể phù hợp. Dù chọn `201` hay `202`, **việc tạo job và việc hoàn tất công việc nghiệp vụ là hai sự kiện khác nhau**.

Đừng dùng `200 OK` + `{"done": true}` ngay sau khi chỉ enqueue công việc, nếu chưa có bằng chứng đã xử lý xong.

## 5. Thiết kế representation cho trạng thái tác vụ

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Authorization: Bearer <redacted-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "job_901-v4"

{
  "id": "job_901",
  "status": "running",
  "createdAt": "2026-11-27T08:00:00Z",
  "startedAt": "2026-11-27T08:00:02Z",
  "updatedAt": "2026-11-27T08:00:10Z",
  "progress": {
    "phase": "aggregating",
    "completedUnits": 640,
    "totalUnits": 1000,
    "unit": "records"
  },
  "links": {
    "self": "/v1/export-jobs/job_901"
  }
}
~~~

Dữ liệu trạng thái phải đủ cho client nhận biết hành động tiếp theo, nhưng không cần tiết lộ nội bộ như hostname worker, stack trace, tên bảng bí mật, truy vấn SQL hoặc thông tin cá nhân ngoài quyền.

| Field | Ý nghĩa | Cần chú ý |
| --- | --- | --- |
| `id` | ID của job | Không dùng làm credential |
| `status` | Trạng thái công khai | Danh sách giá trị được chuẩn hóa |
| `createdAt` | Thời điểm ghi job | ISO 8601/timezone rõ |
| `startedAt` | Lúc worker bắt đầu | Có thể thiếu hoặc `null` |
| `updatedAt` | Lần cập nhật representation | Không mặc định là thời gian job vừa tiến triển |
| `progress` | Tiến độ có thể đo | Có thể không biết % |
| `links.self` | URI theo dõi | Cần quyền khi truy cập |
| `result` | Thông tin kết quả | Chỉ có ở trạng thái thích hợp |
| `failure` | Lỗi công việc cuối | Có mã ổn định, không lộ dữ liệu |
| `expiresAt` | Thời hạn tài nguyên/job/result | Phải nói rõ loại hạn |

### HTTP status của lần GET khác status của công việc

Khi `GET` đọc representation thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"job_901","status":"failed"}
~~~

**`200` là thành công của việc đọc**, còn `failed` là kết quả cuối của workflow. Không trả `500` mỗi lần ai đó đọc một job đã thất bại; làm vậy client khó biết job nào thất bại và vì sao.

## 6. State machine: chưa kết thúc, cuối cùng và hết hạn

Một mô hình công khai:

~~~mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    running --> retrying: Bước phụ thuộc lỗi tạm thời
    retrying --> running
    queued --> cancellation_requested
    running --> cancellation_requested
    cancellation_requested --> cancelled: Hủy được xác nhận
    cancellation_requested --> succeeded: Công việc đã commit trước hủy
    running --> succeeded
    running --> failed
    retrying --> failed
    running --> timed_out: Job deadline hết
    queued --> timed_out: Chờ quá hạn theo policy
    succeeded --> result_expired: Kết quả vượt TTL
~~~

Đây là **mô hình minh họa**, không phải tập trạng thái tiêu chuẩn của HTTP. Một service có thể có nhiều trạng thái nội bộ hơn nhưng chỉ công bố một tập ổn định phù hợp client.

| Status | Là trạng thái cuối của thực thi? | Client nên làm gì? |
| --- | --- | --- |
| `queued` | Chưa | Chờ, poll tiếp theo lịch |
| `running` | Chưa | Theo dõi tiến độ, poll lại |
| `retrying` | Chưa | Chờ theo gợi ý; tránh retry tạo job mới |
| `cancellation_requested` | Chưa | Chờ kết quả hủy/commit |
| `succeeded` | Có | Nhận result hoặc xác nhận operation hoàn tất |
| `failed` | Có | Đọc failure code, quyết định retry **bằng job mới** nếu phù hợp |
| `cancelled` | Có | Thông báo đã hủy theo nghĩa contract |
| `timed_out` | Có | Job không hoàn tất trước deadline; đối soát side effect nếu cần |
| `result_expired` | Có đối với availability | Không thể tải artifact cũ; có thể phải yêu cầu tạo mới |

**Terminal cho execution** và **expired cho artifact** nên được phân biệt. Một job đã `succeeded` có thể vẫn thành công về nghiệp vụ trong khi tệp kết quả hết thời gian tải.

### Tập trạng thái phải có quy tắc kết thúc rõ

Định nghĩa một tập:

~~~text
NON_TERMINAL = {queued, running, retrying, cancellation_requested}
TERMINAL    = {succeeded, failed, cancelled, timed_out}
~~~

Nếu client chỉ dừng khi `status == succeeded`, nó có thể poll **vô hạn** sau `failed` hoặc `cancelled`. Điều kiện dừng phải xét mọi terminal state và deadline của client.

## 7. Trạng thái terminal không tự nói kết quả đã tải được

Một export `succeeded` có thể tạo tệp ở object storage; client cần biết:

- Tệp đã ghi xong và nhất quán chưa?
- Tệp có URI riêng không?
- Tệp ở định dạng và schema nào?
- Tệp có thể tải trong bao lâu?
- Tải có cần token hoặc cơ chế ký URL không?
- File có thể bị xóa trước thời hạn vì lý do chính sách không?
- Nếu download lỗi giữa chừng có hỗ trợ Range/resume không?

Ví dụ trạng thái hoàn tất:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache

{
  "id": "job_901",
  "status": "succeeded",
  "completedAt": "2026-11-27T08:02:10Z",
  "result": {
    "format": "csv",
    "schemaVersion": "1.0",
    "mediaType": "text/csv",
    "availableUntil": "2026-11-30T08:02:10Z",
    "href": "/v1/export-jobs/job_901/result"
  }
}
~~~

**Kết quả cuối của job** và **khả dụng của artifact** là hai điều kiện cần kiểm chứng độc lập. Nếu handler đã đánh dấu `succeeded` trước khi object store xác nhận ghi xong, client có thể nhận `404` khi tải file dù job nói đã xong.

## 8. Tiến độ không phải lúc nào cũng có phần trăm đáng tin

Một job có thể chia thành:

~~~text
validate input → scan source → aggregate → encode CSV → upload → finalize
~~~

Trong giai đoạn đầu hệ thống chưa biết có bao nhiêu bản ghi cần quét. Một số giai đoạn có thời gian thực thi biến động lớn. Do vậy không nên tự gán số % như “50%” chỉ vì đã qua 3 trong 6 pha.

### Các cách biểu diễn tiến độ

| Loại | Ví dụ | Khi nào nên dùng |
| --- | --- | --- |
| Phase-only | `phase: "generating_file"` | Không ước lượng được lượng việc |
| Units | 640/1000 records | Đã biết tổng đơn vị ổn định |
| Percentage | `percent: 64` | Có định nghĩa đo đủ tin cậy |
| Indeterminate | `mode: "indeterminate"` | Không biết tổng lượng việc |
| ETA range | “khoảng 30–90 giây” | Có mô hình và độ bất định được nêu |
| Timestamp | `lastProgressAt` | Phát hiện job không có tiến triển |

Ví dụ khi chưa biết tổng:

~~~json
{
  "status": "running",
  "progress": {
    "phase": "discovering-data",
    "mode": "indeterminate",
    "completedUnits": 1240,
    "totalUnits": null
  }
}
~~~

### Tránh cam kết giả từ % và ETA

- `percent=100` nên chỉ xuất hiện khi **đã đạt tiêu chí completed** hoặc phải giải thích rõ 100% của pha nào.
- `totalUnits` có thể thay đổi khi phát hiện dữ liệu mới; cần công bố ngữ nghĩa.
- Một job có thể quay lại pha vì retry; không nên hứa % luôn tăng nếu không được bảo đảm.
- ETA chỉ là dự báo, khác với **job deadline**.
- Progress update quá dày có thể khiến database/status API chịu tải lớn; không nhất thiết ghi một row cho từng item.

## 9. Chọn khoảng polling: đánh đổi độ trễ và lưu lượng

Nếu client poll mỗi 1 giây, server thấy tiến độ mới nhanh hơn so với polling mỗi 10 giây, nhưng phải xử lý nhiều GET hơn.

Một ước lượng đơn giản cho các client poll đều nhau:

~~~text
Số request trạng thái mỗi giây ≈ số client đang poll / interval (giây)

500 client / 1 giây  ≈ 500 GET/s
500 client / 5 giây  ≈ 100 GET/s
500 client / 10 giây ≈  50 GET/s
~~~

Ước lượng trên giả định các client hoạt động liên tục và phân bố đều; tải thực có thể tăng đột biến khi các client đồng bộ lịch.

### Câu hỏi trước khi chọn interval

1. Người dùng cần thấy cập nhật nhanh cỡ nào?
2. Job thường chạy bao lâu và thay đổi trạng thái với tần suất nào?
3. Có bao nhiêu client đồng thời?
4. Endpoint trạng thái có đắt không, có query nhiều bảng/đối tác không?
5. Các client dùng mobile, mạng yếu hay trình duyệt có thể sleep?
6. Có hạn mức rate limiting và SLO được công bố không?
7. Có thể dùng conditional GET hoặc push để giảm chi phí không?

**Polling interval không phải số ngẫu nhiên**. Với tác vụ chạy hàng phút, poll mỗi 100 ms thường không mang lại giá trị tương xứng.

## 10. Fixed interval, adaptive interval và exponential backoff

Ba cách phổ biến:

| Chiến lược | Cách hoạt động | Trade-off |
| --- | --- | --- |
| Fixed | Mỗi 3 giây hỏi lại | Đơn giản, tải tương đối dự đoán được |
| Adaptive | Ban đầu 1 giây, sau đó tăng lên 3–5 giây | Phản hồi nhanh lúc đầu, giảm tải lúc sau |
| Exponential backoff | Sau những poll chưa đổi trạng thái, thời gian chờ tăng dần | Giảm số request với job dài; cần cap |

Ví dụ lịch adaptive minh họa:

~~~text
Poll #1 sau 1 s
Poll #2 sau 2 s
Poll #3 sau 3 s
Poll #4 sau 5 s
Các poll tiếp: tối đa 10 s, trừ khi server gợi ý khác
~~~

Không bắt buộc luôn dùng exponential backoff cho **một trạng thái không thay đổi**. Nếu user-facing SLO cần nhanh khi hoàn tất, cố tăng interval tới 1 phút có thể tạo độ trễ UX không mong muốn. Cần cap theo yêu cầu.

### Phân biệt backoff do trạng thái chưa đổi với backoff do lỗi

- Job `running` và chưa hoàn tất: polling **theo lịch trạng thái**.
- HTTP `429`: giảm nhịp theo **rate limit policy**.
- HTTP `503`: retry có giới hạn theo **service availability**.
- Lỗi `401`: có thể cần làm mới credential/hướng dẫn đăng nhập, không chỉ tăng interval.
- HTTP `403` hoặc job không thuộc caller: thường nên **dừng**, không retry vô hạn.

Dùng cùng một vòng backoff cho mọi tình huống sẽ khiến client hành xử sai.

## 11. Jitter chống hiện tượng nhiều client poll cùng thời điểm

Nếu 10.000 client tạo job lúc đầu mỗi giờ và cùng chờ đúng 5 giây, server có thể bị **thundering herd**: hàng nghìn GET đổ tới một lúc.

Giải pháp là thêm **jitter**, tức thay đổi ngẫu nhiên nhỏ quanh khoảng chờ mục tiêu:

~~~text
Base interval = 5.0 s
Jitter minh họa ±20%
Actual wait trong khoảng 4.0–6.0 s
~~~

Khi server đưa ra **thời điểm sớm nhất được retry** hoặc một giới hạn bắt buộc, jitter không được làm client gửi sớm hơn mốc đó. Có thể chọn jitter chỉ theo hướng chờ lâu thêm khi cần tuân thủ `Retry-After`.

### Ví dụ phép chọn interval

~~~text
poll_interval = min(max_interval, computed_interval)
wait = poll_interval * random_factor_within_policy
wait = max(wait, server_minimum_wait_if_any)
wait = min(wait, remaining_client_wait_budget)  // quyết định dừng nếu quá ít
~~~

Đây là **mã giả thiết kế**, không phải thuật toán tiêu chuẩn. Quan trọng là có **giới hạn dưới** tránh hỏi dồn, **giới hạn trên** bảo vệ trải nghiệm và cơ chế chống đồng bộ lịch.

## 12. Server gợi ý lần polling tiếp theo như thế nào?

Server có thể cung cấp **metadata ứng dụng** trong status representation:

~~~json
{
  "id": "job_901",
  "status": "running",
  "polling": {
    "minimumIntervalMs": 2000,
    "suggestedIntervalMs": 5000
  }
}
~~~

Đây là tên trường **tùy API**; không phải chuẩn HTTP. Ưu điểm là mô tả rõ contract mà không gán nghĩa mới cho HTTP header.

### `Retry-After`: dùng đúng bối cảnh

`Retry-After` có ngữ nghĩa HTTP quan trọng ở các trường hợp như `503 Service Unavailable`, `3xx`, và có thể xuất hiện cùng `429 Too Many Requests` theo tiêu chuẩn liên quan.

Một số API còn dùng `Retry-After` trong response `202` để gợi ý khi poll tiếp, nhưng đó nên được **ghi rõ là quy ước ứng dụng**: không được khẳng định mọi HTTP client sẽ tự hiểu một `202` có `Retry-After` là lịch polling chuẩn bắt buộc.

Ví dụ khi bị limit:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/poll-rate-limited",
  "title": "Đang kiểm tra trạng thái quá thường xuyên",
  "status": 429
}
~~~

Client cần chờ tối thiểu theo hướng dẫn (nếu áp dụng được), cộng jitter thích hợp, đồng thời tôn trọng **deadline tổng của chính client**.

### Không cho client tự đặt tốc độ quá nhanh

Nếu server công bố `minimumIntervalMs=2000` mà client vẫn poll 10 lần/giây, server có thể áp rate limit. Nhưng nếu response `200` đang có `suggestedIntervalMs`, đây là hướng dẫn đã được contract hóa, không thay một cơ chế rate limit có hiệu lực.

## 13. Polling không nên làm việc nặng ở mỗi GET

Một endpoint trạng thái lý tưởng đọc snapshot nhỏ đã được duy trì:

~~~text
jobId
owner/tenant
status
progress summary
updatedAt/version
result metadata (nếu có)
failure code (nếu có)
~~~

Nếu mỗi lần `GET /jobs/{id}` lại:

- Đếm lại hàng triệu bản ghi trong data warehouse.
- Gọi một chục service phụ thuộc để “đo tiến độ”.
- Tải nội dung export để xác nhận file còn tồn tại.
- Tự thực thi lại job nếu chưa thấy kết quả.

thì 100 GET/s có thể gây tải lớn hơn job gốc.

### Phân tách worker writes và status reads

~~~mermaid
flowchart LR
    W["Worker"] --> S[("Job status store")]
    C["Clients polling"] --> A["Status API"]
    A --> S
    W --> R[("Result store")]
    A -.->|"Chỉ trả URI khi ready"| R
~~~

Không cần bắt buộc một database riêng, nhưng **status representation nên đủ rẻ và đáng tin** để đọc thường xuyên.

Nếu cập nhật tiến độ mỗi 10 ms, database có thể bị write amplification. Cần xác định tần suất update phù hợp, không nhầm tần suất worker xử lý item với tần suất cần hiển thị progress.

## 14. Conditional GET và ETag giúp giảm dữ liệu chuyển

Client có thể giữ entity tag của lần GET trước:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Authorization: Bearer <redacted-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
ETag: "job_901-v4"
Cache-Control: private, no-cache
Content-Type: application/json

{
  "id": "job_901",
  "status": "running",
  "progress": {"phase":"aggregating","completedUnits":640}
}
~~~

Lần poll sau:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Authorization: Bearer <redacted-token>
If-None-Match: "job_901-v4"
~~~

Nếu representation chưa thay đổi:

~~~http
HTTP/1.1 304 Not Modified
ETag: "job_901-v4"
Cache-Control: private, no-cache
~~~

`304` **không có response body của tài nguyên**. Client tiếp tục dùng representation đã có và lịch polling. Nếu thay đổi, server trả `200` cùng body mới và ETag mới.

### `304` giúp tiết kiệm gì và không giúp tiết kiệm gì?

- Giảm body bytes, JSON parsing và một phần chi phí truyền.
- Không triệt tiêu HTTP request, authentication, authorization hoặc công việc tra version.
- Không tự làm endpoint trạng thái rẻ nếu server vẫn phải query/aggregate nặng trước khi so ETag.
- Không được trả `304` chỉ dựa trên ETag toàn cục thiếu phân biệt tenant/representation.

### `no-cache` không đồng nghĩa `no-store`

- `Cache-Control: private, no-cache` cho phép cache riêng lưu representation **nhưng phải revalidate trước khi dùng lại** theo HTTP semantics.
- `Cache-Control: no-store` yêu cầu cache tuân thủ không lưu response; phù hợp khi cần ngăn lưu dữ liệu nhạy cảm. Khi đó lợi ích cache/revalidation có thể không áp dụng theo cách thông thường.

Chọn chính sách theo dữ liệu, bảo mật và client; **không bật cache chung cho trạng thái job chứa thông tin người dùng chỉ để giảm QPS**.

## 15. Last-Modified, ETag và progress version

Ngoài ETag, HTTP có `Last-Modified`/`If-Modified-Since`, nhưng độ chính xác thời gian có thể không đủ nếu job đổi trạng thái nhiều lần trong cùng một giây. Với progress update nhanh, **version/ETag ổn định** thường dễ diễn đạt hơn.

Một ví dụ metadata nội bộ:

~~~json
{
  "id": "job_901",
  "status": "running",
  "version": 14,
  "updatedAt": "2026-11-27T08:00:20Z"
}
~~~

Server có thể xây ETag tương ứng `"job_901-v14"` theo chính sách, nhưng ETag phải phản ánh representation, bao gồm những biến thể quyền/schema có thể thay đổi nội dung.

### Nguy cơ trả trạng thái cũ vì eventual consistency

Nếu worker cập nhật primary DB nhưng status API đọc replica chậm:

~~~text
Poll 1: running 70%
Poll 2: succeeded
Poll 3: running 70% (replica lag / route khác)
~~~

Client có thể thấy state “quay ngược”. Thiết kế nên bảo đảm **terminal state không bị ghi đè trở lại non-terminal**, và cân nhắc read consistency/version giúp client không nhận phiên bản cũ hơn đã quan sát.

Không phải lúc nào cũng cần linearizable read toàn hệ thống, nhưng phải biết **mức nhất quán hợp đồng hứa** và test hành vi khi replica chậm.

## 16. Phân biệt ba loại thời hạn

Khi nói “job timeout 5 phút”, cần hỏi:

| Thời hạn | Đo gì? | Hết hạn dẫn tới |
| --- | --- | --- |
| **Client polling deadline** | Tổng thời gian một lượt UI/SDK sẽ chờ theo dõi | Client **ngừng poll** và thông báo chưa biết kết quả |
| **Job execution deadline** | Thời gian cho queue, worker/retry/hoàn tất nghiệp vụ | Job có thể đi tới `timed_out` hoặc trạng thái xử lý lỗi |
| **Result availability TTL** | Khoảng thời gian artifact được phép tải | Link/file hết hạn, không phải job chưa thành công |

Ví dụ:

~~~text
Client chờ tương tác:       30 giây
Job completion deadline:    10 phút
Kết quả tải được:           48 giờ sau khi sẵn sàng
~~~

Nếu 30 giây client chờ hết:

- **Không tự chuyển job thành `failed`**.
- Có thể hiện “vẫn đang xử lý”, lưu job URI để quay lại.
- Một background process/UI khác có thể tiếp tục theo dõi nếu được cấp quyền.
- Server tiếp tục theo job deadline, trừ khi contract yêu cầu dừng.

Nếu job deadline hết, cần trạng thái/đối soát theo nghiệp vụ. Nếu result TTL hết, job có thể vẫn `succeeded` nhưng artifact không còn tải được.

## 17. Deadlines nên dùng nguồn thời gian và ý nghĩa rõ

Các mốc thường có:

~~~json
{
  "createdAt": "2026-11-27T08:00:00Z",
  "startedAt": "2026-11-27T08:00:02Z",
  "jobDeadlineAt": "2026-11-27T08:10:00Z",
  "completedAt": null,
  "resultAvailableUntil": null
}
~~~

Cần nêu rõ:

- `jobDeadlineAt` tính từ lúc enqueue hay bắt đầu chạy?
- Queue wait có tính vào deadline không?
- Thời điểm UTC do server sinh, không phải giờ client khai báo.
- Nếu job chạy nhiều worker/retries, deadline có được truyền và không reset?
- “Hết hạn” có nghĩa đã thực sự dừng mọi downstream hay chỉ là mốc ngừng chờ của orchestrator?
- Nếu có external side effect hoàn tất muộn, trạng thái cuối và đối soát xử lý thế nào?

Trong SDK, dùng **monotonic elapsed time** để tính client wait budget; đừng dựa hoàn toàn vào thay đổi giờ hệ thống. Với deadline tuyệt đối giữa các máy, cần xét clock skew hoặc dùng protocol propagation có ngữ nghĩa rõ.

## 18. Đừng nhầm “không có tiến độ mới” với “job đã chết”

Job có thể mất nhiều phút ở giai đoạn hợp lệ như mã hóa file lớn hoặc chờ đối tác. Nếu client thấy `progress.percent` không đổi trong ba poll, không được tự kết luận đã thất bại.

Hãy phân biệt:

- **No status change:** representation không khác, nhưng worker có thể vẫn chạy.
- **No heartbeat:** không nhận tín hiệu liveness từ worker trong khoảng dự kiến.
- **Worker lease expired:** orchestrator có cơ sở nghi worker không còn sở hữu công việc.
- **Job deadline exceeded:** thời hạn đã quy định thật sự đến.
- **Terminal failure:** job engine đã xác nhận không thể tiếp tục theo policy.

Client không nên tự tính worker lease từ những field nội bộ không được hợp đồng công bố. Server chịu trách nhiệm **hợp nhất tín hiệu liveness, retry và hạn xử lý** thành public status đáng tin.

### ETA không phải SLA

~~~json
{
  "progress": {
    "phase": "building-file",
    "estimatedCompletionAt": "2026-11-27T08:05:00Z"
  }
}
~~~

Đây là **ước lượng** và có thể thay đổi; không được coi là cam kết chắc chắn. Nếu ETA quan trọng cho UX, nên mô tả mức độ tin cậy, khoảng thời gian hoặc quy tắc cập nhật.

## 19. Khi job kết thúc thất bại, polling phải dừng

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "failed",
  "completedAt": "2026-11-27T08:03:00Z",
  "failure": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "Không thể hoàn tất báo cáo trong thời hạn hiện tại.",
    "retryable": true
  }
}
~~~

`retryable` là thông tin **theo chính sách ứng dụng**, không chứng minh client được phép gửi lại ngay hoặc hệ thống chưa có side effect. Cần giải thích:

- Retry **cùng job** có được hỗ trợ không? Hay tạo job mới?
- Một job mới có sao chép filter/scope và idempotency key cũ không?
- Lỗi tạm thời đã được worker retry nội bộ hết ngân sách chưa?
- Có thể đối soát dữ liệu đã xử lý một phần không?
- Mã lỗi nào là ổn định để tích hợp, không phụ thuộc thông điệp ngôn ngữ?

Không để client tiếp tục poll `failed` mãi vì chưa có `result.href`.

## 20. Thất bại tạm thời khi GET khác thất bại của job

Hai tình huống:

**A. GET status gặp lỗi giao tiếp:**

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/status-service-overloaded",
  "title": "Không thể đọc trạng thái lúc này",
  "status": 503
}
~~~

**B. GET đọc thành công một job đã thất bại:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "failed",
  "failure": {"code":"DATA_VALIDATION_FAILED"}
}
~~~

Tình huống A có thể **thử lại GET** sau khoảng chờ; tình huống B phải **dừng polling job** và xử lý failure theo contract. Không chuyển mọi `503` thành `status=failed`, vì client có thể không hề biết job thực đang làm gì.

### `504` khi polling GET

Nếu gateway timeout trong một lần GET trạng thái, chính lần đọc đó không nhận được kết quả. Job có thể vẫn chạy, đã hoàn tất hoặc đã lỗi. Client được phép retry **GET** theo budget và rate policy, không tự tạo lại job vì một lần poll bị `504`.

## 21. Xử lý `401`, `403`, `404` và thông tin tồn tại job

| Kết quả | Ý nghĩa có thể có | Phản ứng thường phù hợp |
| --- | --- | --- |
| `401 Unauthorized` | Credential thiếu/hết hạn/không hợp lệ | Refresh/sign-in theo cơ chế được phép, retry có giới hạn |
| `403 Forbidden` | Caller không có quyền với job/result | Dừng, báo quyền; không retry dồn |
| `404 Not Found` | Job không tồn tại hoặc bị che giấu | Dừng hoặc đối soát theo contract, tránh suy đoán |
| `410 Gone` | Tài nguyên/kết quả từng có nhưng nay không còn và server cho phép công bố | Dừng tải/poll tài nguyên hết hạn |
| `429 Too Many Requests` | Poll quá dày | Giảm nhịp, xét `Retry-After` |
| `503 Service Unavailable` | Status API tạm lỗi | Backoff, giữ client deadline |
| `304 Not Modified` | Representation chưa đổi theo precondition | Dùng dữ liệu cũ hợp lệ, tiếp tục lịch |

**Không dùng `404` để xác nhận với caller không có quyền rằng job của người khác từng tồn tại**, và không trả `410` kèm metadata nhạy cảm khi caller không được biết tài nguyên.

Một client nên có chính sách dừng rõ. Không thử lại `403` mỗi 100 ms với hy vọng quyền tự xuất hiện.

## 22. TTL và bảo vệ artifact sau khi job thành công

Khi export đã tạo ra file CSV, tệp là **một bản sao dữ liệu có thể nhạy cảm**. Nên có retention và quyền truy cập riêng.

~~~mermaid
flowchart LR
    A["Job succeeded"] --> B["Artifact available"]
    B --> C["Client download"]
    B --> D["TTL elapsed"]
    C --> D
    D --> E["Artifact deleted / link invalid"]
~~~

Một GET result còn hợp lệ:

~~~http
GET /v1/export-jobs/job_901/result HTTP/1.1
Authorization: Bearer <redacted-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders-export.csv"
Cache-Control: no-store

orderId,status,totalAmountMinor
ord_517,confirmed,350000
~~~

Nếu artifact hết hạn, server **có thể** trả `410 Gone` khi muốn công bố và caller có quyền; cũng có thể dùng `404` khi cần che giấu. Cần công bố chính sách, không trả status mâu thuẫn giữa endpoint job và result.

### Signed URL không phải quyền vô thời hạn

Nếu result là URL có chữ ký, URL thường hoạt động như **bearer capability** trong thời hạn sống: ai có URL có thể tải nếu không có lớp kiểm soát khác. Do vậy:

- Sử dụng HTTPS và TTL phù hợp.
- Không log nguyên URL chứa token/chữ ký.
- Không đưa URL vào trang hoặc referrer không tin cậy.
- Kiểm tra đúng object/tenant và quyền trước khi cấp URL.
- Xóa artifact thật sau TTL, không chỉ làm URL hết hạn.
- Biết rằng file đã tải về thiết bị client có thể nằm ngoài quyền kiểm soát server.

## 23. Hủy tác vụ và trạng thái giao thoa với polling

Một endpoint có thể hỗ trợ:

~~~http
POST /v1/export-jobs/job_901/cancellations HTTP/1.1
Authorization: Bearer <redacted-token>
Content-Type: application/json

{"reason":"user-requested"}
~~~

Server xác thực caller, xem job có hỗ trợ hủy và ghi nhận ý định. Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_901
Content-Type: application/json

{
  "id": "job_901",
  "status": "cancellation_requested"
}
~~~

`202` chỉ nói **đã chấp nhận yêu cầu hủy để xử lý**; nó không chứng minh job đã dừng. Worker có thể đã commit ngay trước lúc nhận hủy, nên job cuối cùng vẫn `succeeded` theo policy.

### Cuộc đua hủy–hoàn tất

~~~text
T0 Client thấy running
T1 Worker hoàn tất và ghi succeeded
T2 Client gửi cancel từ màn hình cũ
T3 Server thấy job đã terminal
~~~

Server có thể trả một phản hồi idempotent “đã terminal” hoặc `409 Conflict` tùy contract. Không dùng thao tác hủy để **đảo side effect đã hoàn tất** nếu không có workflow compensation riêng.

Client dừng poll khi người dùng đóng tab **không tự gửi cancel**, trừ khi sản phẩm cố ý định nghĩa như vậy. Hãy phân biệt “ngừng theo dõi” và “yêu cầu hủy nghiệp vụ”.

## 24. POST tạo job bị timeout: tránh tạo trùng

Giả sử:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Export API
    participant D as Job DB
    C->>G: POST export + Idempotency-Key K
    G->>A: Chuyển request
    A->>D: Ghi job_901 và commit
    D-->>A: Ghi thành công
    Note over G: Gateway upstream timeout
    G-->>C: 504 Gateway Timeout
    C->>G: Retry POST cùng K và payload
    G->>A: Chuyển request
    A-->>G: Trả job_901 theo idempotency contract
    G-->>C: URI theo dõi hiện có
~~~

Nếu client dùng key mới mỗi lần retry, có thể tạo hai job export cùng dữ liệu, tăng tải và sinh thêm artifact nhạy cảm.

Hợp đồng idempotency cần xác định:

- Phạm vi key theo user/client/tenant/operation.
- Cùng key cùng payload trả lại job nào.
- Cùng key khác payload xử lý ra sao.
- TTL key so với vòng đời job và retry.
- Hai request đồng thời với cùng key phải có đảm bảo nào.
- Client có API tra cứu khi nhận timeout không.
- Sau job `failed`, có thể tạo job mới bằng cách nào.

**Polling GET là đọc trạng thái; không phải cách chống duplicate POST nếu phía tạo job không idempotent.**

## 25. Cô lập quyền truy cập với status, progress và result

URI `/jobs/job_901` không phải credential. ID khó đoán không thay object-level authorization.

Một job thường gắn với:

~~~json
{
  "id": "job_901",
  "ownerUserId": "usr_17",
  "tenantId": "org_a",
  "status": "running"
}
~~~

Những field trên mô tả dữ liệu **nội bộ**; response công khai không nhất thiết cần trả owner/tenant. Mỗi GET status/result/cancel phải xác minh:

1. Credential có hợp lệ cho API không?
2. Principal có hoạt động hợp lệ trong tenant liên quan không?
3. Principal có quan hệ/quyền với job này không?
4. Có được xem progress, failure detail và result theo loại dữ liệu không?
5. Quyền có còn hiệu lực tại thời điểm tải file không?

### Tránh rò dữ liệu qua trạng thái

Ngay cả thông tin “job của khách hàng X đã hoàn tất”, tên báo cáo hoặc số bản ghi xử lý có thể là dữ liệu nhạy cảm. Không để user `org_a` truy vấn ID của `org_b` rồi nhận khác biệt status/error giúp suy ra công việc của họ.

Nếu danh sách job hỗ trợ pagination, **lọc theo quyền trước sort/count/page**. Cursor, totalCount và ETag cũng phải theo scope quyền phù hợp.

### Quyền bị thu hồi trong khi job chạy

Một user có thể tạo export hợp lệ rồi bị thu hồi quyền trước khi tải. Hợp đồng cần xác định kiểm tra quyền ở những mốc nào: enqueue, execution và download. Không mặc định quyền lúc tạo job tự cho phép tải dữ liệu mãi mãi.

## 26. Client cần theo dõi deadline bằng monotonic clock

Vòng polling có thể chờ nhiều lần, gặp lỗi và tạm dừng. Để tránh chạy mãi, client nên có **deadline tổng**.

Ví dụ Python theo hướng giáo dục:

~~~python
from time import monotonic, sleep
from random import uniform

TERMINAL = {"succeeded", "failed", "cancelled", "timed_out"}

class PollWaitExpired(Exception):
    pass

def poll_job(fetch_status, *, max_wait_seconds=30.0):
    """fetch_status() phải thực hiện GET có auth/timeout riêng
    và trả dict status sau khi xử lý HTTP 200/304 phù hợp.
    Mã minh họa không bao gồm thực thi HTTP thật.
    """
    deadline = monotonic() + max_wait_seconds
    interval = 1.0

    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise PollWaitExpired("Client stopped waiting; job may continue.")

        # fetch_status phải giới hạn HTTP attempt trong remaining.
        job = fetch_status(min(remaining, 5.0))
        state = job["status"]

        if state in TERMINAL:
            return job

        # Backoff có cap; jitter tăng thời gian theo tỷ lệ.
        interval = min(10.0, interval * 1.5)
        suggested = job.get("polling", {}).get("suggestedIntervalMs")
        if suggested is not None:
            interval = max(interval, float(suggested) / 1000.0)

        wait_seconds = interval * uniform(1.0, 1.2)
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise PollWaitExpired("Client wait budget exhausted.")

        sleep(min(wait_seconds, remaining))
~~~

**Giới hạn quan trọng:** Đây là mã **mô phỏng policy**, không phải client HTTP chạy production. Trong sản phẩm thật, `fetch_status` phải xử lý xác thực, `304`, `429`, `503`, lỗi mạng, abort/cancellation, retry budget và header server, thay vì trả một dict bất kể status. Hàm `sleep` còn là chờ đồng bộ; trong ứng dụng web, nên dùng cơ chế không chặn event loop.

### Không trả `failed` khi client tự hết thời gian chờ

Exception `PollWaitExpired` chỉ nói **client ngừng theo dõi**; job có thể vẫn `running` hoặc đã `succeeded` ở server. Giao diện nên lưu job URI để người dùng có thể quay lại kiểm tra, không khẳng định job đã lỗi.

## 27. Xử lý polling ở trình duyệt và ứng dụng di động

Ứng dụng thực tế cần cân nhắc:

- Tab ẩn hoặc app vào nền: browser/mobile OS có thể trì hoãn timer.
- Network rớt và chuyển Wi-Fi/mobile: GET có thể mất kết nối.
- Token hết hạn trong khi job vẫn chạy.
- Component UI unmount: hủy vòng poll để tránh cập nhật state sau khi không còn hiển thị.
- Người dùng bấm “Thử lại”: không vô tình tạo job mới cùng ý định.
- Đăng nhập tài khoản khác: không dùng cache trạng thái job của user trước.
- Máy ngủ rồi thức: client deadline phải được tính lại.
- Nhiều tab cùng theo dõi: có thể chia sẻ trạng thái hoặc giới hạn poll trùng nếu kiến trúc hỗ trợ.

### Một nguyên tắc đơn giản cho UI

Phân biệt rõ:

~~~text
Job đang xử lý
Client đang kết nối để kiểm tra
Client tạm mất kết nối
Job đã thành công
Job đã thất bại
Kết quả đã hết hạn
~~~

“Không thể kết nối để xem tiến độ” khác “tác vụ đã thất bại”. Nhầm hai trạng thái này có thể khiến người dùng bấm tạo job nhiều lần.

## 28. Không phải cứ tăng tần suất polling là UX tốt hơn

Giả sử job chạy 5 phút. Poll mỗi 0,2 giây tạo khoảng 1.500 lần gọi từ **một client**, nhưng trạng thái chỉ cập nhật vài giây một lần. Mỗi client thêm vào hệ thống nhân tải không cần thiết.

Ưu tiên:

1. Hiển thị ngay job ID, loại tác vụ và thời điểm bắt đầu.
2. Hiển thị phase/progress có căn cứ, không bịa phần trăm.
3. Cho người dùng chuyển sang tác vụ khác và quay lại.
4. Công bố khi nào dự kiến hoàn tất bằng **ước lượng có điều kiện**.
5. Hiển thị rõ thất bại, hủy, hết hạn và hành động tiếp theo.
6. Hạn chế polling khi tab/background không cần cập nhật tức thì.
7. Chỉ tải result khi đã sẵn sàng và có quyền, không gọi result endpoint dồn dập.

Khi tác vụ đã `succeeded`, dừng polling trạng thái; sau đó có thể tải kết quả một lần hoặc khi người dùng yêu cầu.

## 29. Polling, long polling, SSE và webhook khác nhau thế nào?

| Mô hình | Cách cập nhật | Ưu điểm | Cân nhắc |
| --- | --- | --- | --- |
| **Short polling** | Client GET định kỳ | Dễ triển khai, qua proxy phổ biến | Tốn GET, có độ trễ giữa poll |
| **Long polling** | Server giữ GET tới khi có thay đổi hoặc hết thời gian chờ | Ít vòng hỏi rỗng, cập nhật nhanh hơn | Quản lý kết nối, timeout, load balancer |
| **SSE** | Server đẩy sự kiện qua HTTP stream | Phù hợp UI nhận tiến độ liên tục | Reconnect, event ID, proxy buffering |
| **WebSocket** | Kết nối hai chiều lâu dài | Tương tác realtime | State/kết nối, scale, auth renewal |
| **Webhook** | Server gọi callback của đối tác | Không cần client thường xuyên hỏi | Ký/xác thực, retry, event ordering, endpoint public |

### Long polling không phải “giữ kết nối mãi”

Một long poll:

~~~text
GET /jobs/{id}/events?after=version14
→ Server giữ tối đa 20 s
→ Có thay đổi thì trả ngay, không có thì hết wait
→ Client lập GET kế tiếp theo policy
~~~

Server vẫn cần giới hạn kết nối, cancellation khi caller đóng, và tách **thời gian giữ một long-poll connection** với **deadline toàn bộ workflow**. Gateway upstream timeout phải cho phép long poll hoạt động đúng mà không treo vô hạn.

### Webhook có thể kết hợp polling

Server gửi webhook “export job succeeded”, client xác minh event rồi dùng GET trạng thái để lấy **nguồn sự thật hiện tại**. Nếu webhook đến trễ, bị lặp hoặc không tới, client vẫn có thể polling fallback. Cần idempotent webhook handler, chữ ký/credential và quy tắc thông báo.

Không coi webhook đảm bảo exactly-once hay đến đúng thứ tự nếu hợp đồng và hạ tầng không có cơ chế đặc biệt.

## 30. Khi nào kết hợp webhook với polling?

Một thiết kế B2B:

~~~mermaid
sequenceDiagram
    participant P as Partner
    participant A as Export API
    participant W as Worker
    P->>A: POST export job
    A-->>P: 202 + jobId
    W->>W: Execute
    A-->>P: Webhook job.succeeded (có chữ ký)
    P->>P: Xác minh signature và event ID
    P->>A: GET /jobs/{id}
    A-->>P: 200 + succeeded + result
~~~

Nếu không nhận webhook sau một khoảng theo SLA, Partner có thể **poll với interval vừa phải** để đối soát. Webhook là **tín hiệu thông báo**, còn GET trạng thái có thể là **nguồn sự thật** về job và result.

Khi dùng cả hai, cần bảo đảm:

- Không có hai workflow độc lập tự tạo job trùng.
- Webhook có event ID, retry/replay handling.
- GET bảo vệ principal/tenant.
- Trạng thái terminal ổn định, tránh webhook `succeeded` nhưng GET đảo về `running` do lag.
- Client không dùng một webhook chưa xác minh làm bằng chứng cho phép tải dữ liệu.

## 31. Khả năng tương thích khi thay đổi trạng thái hoặc khoảng chờ

Một API có thể giữ nguyên URI nhưng thay đổi:

- Thêm `retrying` vào tập status.
- Đổi `completed` thành `succeeded`.
- Chuyển result từ inline sang URI.
- Giảm TTL của file export.
- Thêm minimum polling interval.
- Đổi `404` thành `410` cho job hết hạn.
- Bổ sung conditional GET/ETag.
- Đổi ý nghĩa `percent` từ theo records sang theo bytes.

Những thay đổi này có thể làm client cũ hoạt động sai dù schema HTTP không thay nhiều.

### Thiết kế client và contract dễ tiến hóa

- Định nghĩa danh sách terminal statuses; không chỉ so một giá trị thành công.
- Không đổi tên/ý nghĩa status tùy tiện.
- Nếu thêm trạng thái non-terminal mới, có quy tắc backward compatibility.
- Metadata tùy chọn có fallback hợp lệ nếu client cũ không nhận.
- Version schema kết quả khi representation đổi.
- Giữ hành vi lỗi/status nhất quán với HTTP semantics.
- Kiểm thử SDK cũ trước khi rollout.

Nếu client gặp status không biết, không nên mặc định đó là `succeeded`. Có thể xử lý là **unknown state**, dừng với lỗi có hướng dẫn hoặc tiếp tục trong giới hạn deadline theo chính sách đã công bố.

## 32. Hợp đồng OpenAPI cho job trạng thái và kết quả

OpenAPI có thể mô tả ba endpoint, response status và các schema dùng cho client. Trích đoạn OpenAPI 3.0.3 dưới đây tập trung vào luồng polling:

~~~yaml
openapi: 3.0.3
info:
  title: Export Jobs Integration API
  version: 1.0.0

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    ExportJob:
      type: object
      required: [id, status, createdAt]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [queued, running, retrying, succeeded, failed, cancelled, timed_out]
        createdAt:
          type: string
          format: date-time
        updatedAt:
          type: string
          format: date-time
        progress:
          type: object
          properties:
            phase:
              type: string
            completedUnits:
              type: integer
              minimum: 0
            totalUnits:
              type: integer
              nullable: true
              minimum: 0
        polling:
          type: object
          properties:
            minimumIntervalMs:
              type: integer
              minimum: 1000
            suggestedIntervalMs:
              type: integer
              minimum: 1000
        result:
          type: object
          properties:
            href:
              type: string
            mediaType:
              type: string
            availableUntil:
              type: string
              format: date-time
        failure:
          type: object
          properties:
            code:
              type: string
            message:
              type: string

paths:
  /v1/export-jobs:
    post:
      summary: Yêu cầu tạo báo cáo xuất dữ liệu
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [reportType, format]
              properties:
                reportType:
                  type: string
                format:
                  type: string
                  enum: [csv, json]
      responses:
        '202':
          description: Đã tiếp nhận công việc, chưa bảo đảm hoàn tất
          headers:
            Location:
              description: URI để kiểm tra trạng thái job
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ExportJob'
        '401':
          description: Chưa xác thực hợp lệ
        '403':
          description: Không có quyền yêu cầu loại báo cáo
        '429':
          description: Vượt giới hạn

  /v1/export-jobs/{jobId}:
    get:
      summary: Đọc trạng thái job, không khởi chạy lại công việc
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: jobId
          required: true
          schema:
            type: string
        - in: header
          name: If-None-Match
          required: false
          schema:
            type: string
      responses:
        '200':
          description: Trạng thái hiện tại, kể cả khi workflow đã failed
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ExportJob'
        '304':
          description: Representation chưa thay đổi theo ETag
        '401':
          description: Chưa xác thực hợp lệ
        '403':
          description: Không có quyền đọc job
        '404':
          description: Job không tồn tại hoặc bị che giấu
        '429':
          description: Polling quá thường xuyên
        '503':
          description: Status API tạm không sẵn sàng

  /v1/export-jobs/{jobId}/result:
    get:
      summary: Tải kết quả khi job succeeded và artifact còn hiệu lực
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: jobId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Nội dung tệp theo định dạng export
          content:
            text/csv:
              schema:
                type: string
            application/json:
              schema:
                type: object
        '403':
          description: Không có quyền tải
        '404':
          description: Kết quả chưa tồn tại hoặc bị che giấu
        '409':
          description: Job chưa ở trạng thái có result
        '410':
          description: Artifact từng khả dụng nhưng đã hết hạn
~~~

Trích đoạn này **chưa đủ cho production**: cần mô tả chi tiết filter, phiên bản file kết quả, full Problem Details, response headers thực tế, security scopes, quota, giới hạn kích thước, hành vi hủy và idempotency. Nó cũng không tự thiết lập hệ thống worker, timeout hoặc ETag.

### Điều OpenAPI khó diễn đạt hoàn toàn

- Những status nào là terminal và điều kiện chuyển trạng thái.
- Khoảng chờ tối thiểu/tối đa khi poll, jitter và backoff.
- Thời hạn client chờ so với deadline job và TTL artifact.
- Mức nhất quán khi đọc job qua các replica.
- Quy tắc đối soát khi POST tạo job timeout sau commit.
- Nơi nào kiểm tra quyền và chính sách ẩn sự tồn tại job.
- Khi nào GET result có thể trả 303 redirect và phải bảo vệ credential thế nào.

Những yêu cầu này nên nằm trong phần **hợp đồng hành vi** kèm OpenAPI, được kiểm thử qua public endpoint.

## 33. Tối ưu hệ thống polling ở quy mô lớn

Giả sử 20.000 client cùng theo dõi công việc kéo dài 3 phút. Nếu tất cả poll mỗi 1 giây, status API cần xử lý tải rất lớn, kể cả khi worker chỉ cập nhật progress mỗi 10 giây.

Cân nhắc từng lớp:

| Tầng | Tối ưu thường hữu ích | Tránh |
| --- | --- | --- |
| Client | Adaptive interval, jitter, ngừng khi terminal | Poll theo vòng lặp không chờ |
| Gateway | Rate limit theo principal/job, request limits | Chặn mọi người dùng chung IP một cách tùy tiện |
| Status API | Query theo ID/tenant, response nhỏ | Truy vấn lại toàn bộ dữ liệu nghiệp vụ ở mỗi poll |
| Status store | Index theo job ID, TTL/invalidation | Ghi hàng triệu progress updates không cần thiết |
| Worker | Coalesce/throttle cập nhật tiến độ | Ghi DB sau mỗi item khi không cần |
| Cache | Private revalidation/ETag nếu an toàn | Shared cache rò trạng thái tenant khác |
| Client UI | Poll ít khi tab nền hoặc user rời màn hình | Giữ vô hạn requests sau unmount |

### Rate limit cần công bố rõ mục đích

Nếu giới hạn `GET /jobs/{id}` ở mức một request mỗi 2 giây theo principal, client không nên poll hai job khác nhau cùng một cách khiến vô tình vượt hạn mức tổng của user. Cần phân biệt limit **per job**, **per user/client** và **per tenant**.

Một SDK nên có **poll scheduler dùng chung** thay vì mỗi component tự đặt timer không phối hợp, đặc biệt khi có hàng trăm job.

### Thundering herd có thể xảy ra ngay cả với backoff

Nếu tất cả client bắt đầu cùng lúc, cùng tính backoff 1, 2, 4, 8 giây, chúng vẫn đồng bộ lịch. Jitter cần áp dụng thực sự. Khi server yêu cầu chờ tối thiểu, chọn jitter **không gửi trước mốc được phép**.

### Nhớ rằng `304` vẫn là một request

Conditional GET tiết kiệm response body, nhưng server vẫn cần kiểm tra authentication, authorization, ETag và network round-trip. Đừng đặt interval gần 0 chỉ vì body không đổi.

## 34. Observability và giám sát polling

Các số đo chỉ đếm job `succeeded` là chưa đủ. Hệ thống cần biết chất lượng **tiếp nhận, xử lý, quan sát tiến độ và phân phối kết quả**.

| Chỉ số | Giúp trả lời |
| --- | --- |
| `job_accept_latency` | POST tạo job phản hồi nhanh không? |
| `job_queue_age` | Job chờ quá lâu trước khi worker nhận không? |
| `job_execution_duration` | Thời gian xử lý thật là bao lâu? |
| `job_time_to_terminal` | Từ lúc được chấp nhận đến trạng thái cuối mất bao lâu? |
| `poll_requests_per_job` | Client hỏi quá thường xuyên không? |
| `poll_requests_per_tenant` | Tenant nào làm status API bão hòa? |
| `status_304_ratio` | Bao nhiêu GET không đổi representation? |
| `status_read_latency_p95/p99` | API trạng thái có đáp ứng đều không? |
| `terminal_state_distribution` | Tỷ lệ succeeded/failed/cancelled/timed_out |
| `client_wait_deadline_reached` | Client thường bỏ chờ trước khi job xong không? |
| `result_download_failures` | Job xong nhưng file tải lỗi bao nhiêu? |
| `result_artifact_expired` | Có nhiều file hết TTL trước khi tải không? |
| `webhook_delivery_attempts` | Nếu có webhook, thông báo có trễ/lặp? |

### Một số câu hỏi vận hành cần giải được

- Job mất thời gian ở **queue** hay **worker**?
- Trạng thái `running` không cập nhật có phải worker mất heartbeat không?
- Có job `succeeded` nhưng file chưa khả dụng?
- User có thường gặp `429` vì SDK poll quá dày?
- Một số client vẫn poll sau khi job `failed`?
- Lỗi `503` của status API có bị UI hiểu nhầm thành job failed?
- Khi đổi policy TTL, tỷ lệ `410` tăng ở client cũ không?
- Có client nào gửi nhiều POST duplicate sau timeout?

### Quyền riêng tư trong telemetry

Không ghi nguyên access token, signed download URL, nội dung báo cáo hoặc các field cá nhân không cần thiết. Request ID/trace ID và job ID cũng có thể liên kết tới user; giới hạn quyền truy cập log và thời gian lưu phù hợp.

## 35. Ma trận kiểm thử polling theo trạng thái, lỗi và thời hạn

| Trường hợp | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Tạo job mới | POST hợp lệ | `202`/`201` theo contract, có URI |
| Tạo job rồi queue lâu | Worker chưa nhận | `GET` trả `queued`, không hứa completed |
| Job đang chạy | Worker cập nhật progress | `GET 200` + `running` |
| Job thất bại | Worker ghi failure terminal | `GET 200` + `failed`, client dừng |
| Job bị hủy | Quy trình cancellation hoàn tất | `cancelled`, client dừng |
| Job hết execution deadline | Worker/orchestrator xử lý timeout | Terminal state đúng, không treo |
| Client hết wait budget | Job còn running | Client ngừng poll, không gán job failed |
| Result sẵn sàng | Worker ghi artifact rồi status | `succeeded` + result hoạt động |
| Artifact chưa sẵn sàng | Race result store | Không báo succeeded quá sớm |
| Artifact hết TTL | Đã qua availableUntil | Tải bị từ chối theo `410`/`404` contract |
| Đồng hồ client lệch | Client đổi giờ hệ thống | Monotonic wait budget không sai |
| `GET` lỗi network | Ngắt kết nối một poll | Không tự tạo job mới |
| `GET` trả `503` | Status API tạm lỗi | Backoff, giữ deadline |
| `GET` trả `429` | Poll quá dày | Giảm nhịp và tuân thủ Retry-After |
| `GET` trả `401` | Token hết hạn | Refresh/sign-in có giới hạn |
| `GET` trả `403` | Không có quyền | Dừng, không retry dồn |
| `GET` trả `404` | ID sai/bị che giấu | Không lộ tenant và owner |
| `304` đúng ETag | Không đổi representation | Dùng dữ liệu đã cache hợp lệ |
| ETag đổi | Worker cập nhật progress | `200` + representation mới |
| Status replica cũ | `succeeded` rồi thấy `running` | Không vi phạm contract monotonic state |
| 10.000 client cùng poll | Tải đồng bộ | Jitter/rate limit và latency ổn định |
| Nhiều tab theo dõi cùng job | Browser hai tab | Không tạo storm không cần thiết |
| POST timeout sau ghi job | Gateway `504` | Retry cùng key không tạo job trùng |
| Hai POST cùng key đồng thời | Concurrent requests | Một intent/job theo contract |
| Cancel trong lúc commit | Worker hoàn tất trùng thời điểm | Final state có thứ tự xác định |
| Client ngừng poll | UI unmount/đóng app | Job tiếp tục/hủy theo contract, không tự suy đoán |
| Webhook đến trễ | Push sau completion | GET trả trạng thái authoritative |
| Webhook bị lặp | Cùng event ID hai lần | Consumer không nhân tác động |
| Tên status mới | Server thêm non-terminal | SDK fallback không coi là success |
| Status API trả HTML khi lỗi | WAF/proxy trả response | Client xử lý theo status thực nhận |

### Test bắt buộc cho kết quả cuối

Chỉ test job từ `queued` tới `running` chưa đủ. Cần tạo cả ba luồng:

~~~text
queued → running → succeeded → result download
queued → running → failed → client stops
queued → running → cancellation_requested → cancelled
~~~

Nếu hỗ trợ `timed_out`, `retrying` và partial success, chúng cũng cần nhánh riêng. Quan trọng là **client không tiếp tục poll vô hạn ở trạng thái cuối** và không xem một lỗi đọc trạng thái là kết quả cuối của job.

### Test bảo mật

Tạo hai tenant với job ID tương tự. Caller `org_a` không được đọc status, progress, kết quả hoặc cancel job của `org_b`, kể cả khi đoán đúng ID. Kiểm tra response body, count, ETag, headers, error details và cache; không chỉ body `data`.

## 36. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao gây vấn đề | Cách xử lý |
| --- | --- | --- |
| `while (!done) GET` không chờ | Tạo request storm | Interval tối thiểu và backoff |
| Poll mỗi 100 ms cho job 5 phút | Tải cao, ít lợi ích | Cadence theo SLO và progress update |
| Không có client deadline | Poll vô hạn khi job kẹt | Giới hạn chờ và lưu URI theo dõi |
| Client timeout = job failed | Trộn hai vòng đời | Phân biệt wait budget và execution |
| Chỉ dừng khi `succeeded` | Poll mãi sau `failed`/`cancelled` | Tập terminal statuses rõ |
| `GET status` tự khởi chạy job | GET có side effect | Tách create/retry khỏi read |
| `202` được hiểu là job xong | Chỉ nhận xử lý | Poll và final result |
| `GET` job failed trả `500` | Nhầm trạng thái đọc với workflow | `200` + `status=failed` |
| `200` không có progress thì coi job lỗi | Progress có thể indeterminate | Hợp đồng tiến độ tùy chọn |
| `percent=100` nhưng chưa có file | UX báo sai hoàn tất | Chốt result trước succeeded |
| 304 nhưng client không giữ body cũ | Không có representation để hiển thị | Conditional GET đúng quy trình |
| Shared cache theo URI job | Có thể lộ dữ liệu tenant khác | Private cache hoặc no-store |
| Không bảo vệ status endpoint | ID không phải credential | Object authz ở mỗi GET |
| Poll nhanh hơn server cho phép | `429` và lãng phí | Tôn trọng min interval/Retry-After |
| Jitter có thể gửi trước Retry-After | Vi phạm chỉ dẫn giảm tải | Chờ ít nhất tới mốc cho phép |
| 503 của status API = job failed | Công việc có thể vẫn chạy | Retry GET theo budget |
| 504 sau POST = không tạo job | Backend có thể đã commit | Idempotency và tra cứu |
| Result URL có chữ ký sống vô hạn | Tăng nguy cơ lộ dữ liệu | TTL và artifact deletion |
| URI `/result` không kiểm tra quyền | Đọc file của user khác | Authz riêng cho download |
| Đổi tên terminal status tùy tiện | SDK cũ không dừng đúng | Chính sách version/compatibility |
| ETA bị coi là cam kết | Dự báo có thể sai | Ghi rõ ETA và deadline |
| Không xét race cancellation/completion | Kết quả cuối không nhất quán | Quy tắc chuyển trạng thái nguyên tử |
| Quên trạng thái `expired` | Client không biết vì sao tệp mất | Result lifecycle rõ |

## 37. Checklist trước khi công bố API polling

- [ ] Tạo job và đọc status là **hai operation riêng**.
- [ ] `POST` nhận việc có `202`/`201` được dùng đúng ý nghĩa và có URI theo dõi.
- [ ] POST có idempotency key hoặc cơ chế chống duplicate được công bố.
- [ ] Status representation có ID, public status, mốc thời gian và links rõ.
- [ ] Tập non-terminal và terminal statuses được định nghĩa, kể cả fail/cancel/timeout.
- [ ] Client biết **dừng poll** ở mọi terminal state.
- [ ] `GET 200` có thể trả job `failed` mà không gây nhầm với server error.
- [ ] Progress phase/units/percent có ngữ nghĩa, không làm giả ETA.
- [ ] Có minimum/suggested polling interval, cap và jitter theo quy mô.
- [ ] `Retry-After` được dùng đúng ngữ cảnh; chỉ dẫn trong `202` nếu có là convention được công bố.
- [ ] Client phân biệt cadence cho trạng thái bình thường với backoff do `429`/`503`.
- [ ] Có deadline chờ của client, job completion deadline và result TTL **tách biệt**.
- [ ] Client hết thời gian chờ không tự đánh dấu job failed/cancelled.
- [ ] Khi `GET` lỗi mạng, client không tạo lại job.
- [ ] Có fallback cho `401`/`403`/`404`/`410`/`429`/`503` và body không đúng JSON.
- [ ] Nếu hỗ trợ `ETag/304`, server bảo đảm revalidation và kiểm soát cache đúng.
- [ ] Không để status từ replica cũ làm terminal state quay ngược.
- [ ] `succeeded` chỉ khi result theo contract thực sự khả dụng.
- [ ] Result có schema/media type, quyền tải và thời hạn rõ.
- [ ] File export nhạy cảm có cơ chế bảo vệ, TTL và xóa artifact thật.
- [ ] Cơ chế cancel có trạng thái chấp nhận/hủy thực sự và xử lý race với completion.
- [ ] Status/result/cancel đều áp object authorization theo principal và tenant.
- [ ] GET trạng thái rẻ, không khởi chạy lại công việc tốn kém.
- [ ] Có rate limit, backpressure và test thundering herd.
- [ ] Có test client dừng theo deadline nhưng server job tiếp tục hợp lệ.
- [ ] Nếu dùng webhook, có signature/replay handling và polling fallback.
- [ ] OpenAPI, SDK, documentation và workflow state machine thống nhất.
- [ ] Thay đổi status enum, result URI, TTL hoặc interval được đánh giá tương thích.

## 38. Tự luyện: quyết định nhịp, thời hạn và kết quả

**Tình huống A — Poll không nghỉ.** SDK gọi `GET /jobs/{id}` trong vòng `while` liên tục khi job `running`. Vì sao đây là lỗi dù GET là safe?

**Gợi ý:** Safe không có nghĩa không tốn tài nguyên. Cần interval, backoff, jitter, rate limit và deadline.

**Tình huống B — Client chờ 30 giây, job chạy 3 phút.** Sau 30 giây client vẫn thấy `running`. Có được hiển thị “job failed” không?

**Gợi ý:** Không. Chỉ hết thời gian chờ phía client; server có job deadline độc lập. Lưu URI để người dùng quay lại.

**Tình huống C — Server trả `429 Retry-After: 10`.** Client dùng jitter và gửi GET sau 8 giây. Có phù hợp không?

**Gợi ý:** Không nếu server chỉ dẫn chờ ít nhất 10 giây. Jitter không được rút ngắn mốc cho phép.

**Tình huống D — Job failed.** `GET` trả HTTP `200` với body `{"status":"failed"}`. Client nên retry GET vô hạn không?

**Gợi ý:** Không. GET thành công và workflow đã terminal; xử lý failure code, cho phép tạo yêu cầu mới chỉ theo contract.

**Tình huống E — ETag.** Client gửi `If-None-Match` và nhận `304`. Có thể đọc JSON body `{"status":"running"}` từ response này không?

**Gợi ý:** Không. `304` không chứa representation body; dùng bản đã lưu hợp lệ và tiếp tục polling.

**Tình huống F — Job completed nhưng file 404.** Worker ghi `succeeded` trước khi object store lưu xong. Có nên coi đó là thiết kế đúng?

**Gợi ý:** Không nếu contract hứa result sẵn sàng ở `succeeded`. Phải phối hợp publish artifact và status, xét consistency.

**Tình huống G — 504 khi tạo job.** POST bị gateway timeout, backend đã tạo `job_901`. Client thử POST lần nữa với key mới. Rủi ro?

**Gợi ý:** Sinh nhiều job; dùng cùng idempotency key/payload hoặc API đối soát đã công bố.

**Tình huống H — Lộ tenant.** User `org_a` đoán ID job của `org_b` và nhận `200` với `progress=70%`. Vấn đề là gì?

**Gợi ý:** BOLA và rò metadata; mọi status/result/cancel phải kiểm tra quyền.

**Tình huống I — “Hủy” thành công.** Client gửi cancel nhận `202 Accepted`. Được hiển thị “đã hủy” ngay không?

**Gợi ý:** Chưa. `202` chỉ nhận yêu cầu; cần chờ trạng thái `cancelled` hoặc terminal khác.

**Tình huống J — Tệp hết hạn.** Job `succeeded` từ hôm qua nhưng result đã hết TTL. Có nên biến job thành `failed`?

**Gợi ý:** Không nhất thiết; trạng thái execution và availability của artifact là hai vòng đời. Có thể dùng `result_expired` riêng.

**Tình huống K — 1.000 client cùng poll.** Các client cùng tạo job lúc 09:00, đặt interval 5 giây chính xác. Vấn đề nào xảy ra?

**Gợi ý:** Thundering herd; thêm jitter và admission/rate limit.

**Tình huống L — Poll trong tab ẩn.** Trình duyệt sleep một phút, timer chạy trễ. Client có nên “bù” bằng 60 GET liên tiếp?

**Gợi ý:** Không. Khi resume, GET một snapshot mới và tính lại deadline, không tái phát mọi poll bị bỏ qua.

**Tình huống M — Webhook có rồi còn cần poll?** Server gửi event `job.succeeded` nhưng delivery có thể lặp/đến trễ. Nên làm gì?

**Gợi ý:** Xác minh webhook, xử lý event idempotently, dùng GET trạng thái làm đối soát; polling fallback khi mất event.

**Tình huống N — Progress không biết tổng.** Worker quét kho lớn và chưa biết `totalUnits`. Có nên trả `percent=50` sau khi nửa thời gian đã trôi?

**Gợi ý:** Không. Dùng indeterminate/phase hoặc completedUnits mà không giả tạo tỷ lệ.

**Tình huống O — Status mới chưa biết.** Server bổ sung `waiting_external` nhưng SDK chỉ nhận `queued/running/succeeded`. SDK có nên hiểu mọi status lạ là thành công?

**Gợi ý:** Không. Có quy tắc tương thích và fallback an toàn cho unknown state.

**Tình huống P — GET status `503`.** API trạng thái quá tải trong một phút, job đã hoàn tất ở worker. Có nên đánh dấu job `failed` ở client?

**Gợi ý:** Không. Đây là lỗi quan sát trạng thái; backoff, giữ client deadline và lấy snapshot mới khi server phục hồi.

**Tình huống Q — Result chứa dữ liệu nhạy cảm.** API trả signed URL tồn tại một tháng, lưu URL trong analytics log. Rủi ro?

**Gợi ý:** URL có thể là bearer capability; giảm TTL, tránh log secret, giới hạn quyền và xóa artifact theo retention.

**Tình huống R — Trạng thái quay ngược.** Client thấy `succeeded`, poll sau nhận `running` do replica chậm. Cần làm gì?

**Gợi ý:** Bảo đảm version/monotonic terminal state, đọc nhất quán hoặc xử lý stale snapshot theo contract; không tự động mở lại job đã terminal.

## Ghi nhớ

**Polling tiến độ là một hợp đồng về quan sát công việc bất đồng bộ, không phải vòng lặp GET vô hạn.** Client tạo hoặc nhận job ID, poll một tài nguyên trạng thái **nhỏ và an toàn**, dừng khi gặp **bất kỳ terminal state nào** và chỉ lấy kết quả khi thực sự sẵn sàng.

Thiết kế tốt cần **khoảng polling hợp lý, backoff, jitter và tôn trọng giới hạn server**; đồng thời phân biệt **client wait deadline**, **job execution deadline** và **result TTL**. `202` cho biết đã nhận việc; `200` khi GET chỉ xác nhận đọc thành công; `304` cho biết representation chưa đổi; `429`/`503` cần xử lý giảm tải; và lỗi GET hoặc timeout phía client không chứng minh job đã thất bại.

Sau cùng, **status, progress, failure, cancellation và result đều phải được phân quyền theo principal/tenant**. Job success không tự có nghĩa file sẽ tồn tại mãi hoặc đã được tải, còn POST timeout không chứng minh job chưa được tạo. Khi kết hợp state machine rõ, idempotency, observability, tài liệu OpenAPI và kiểm thử xuyên tầng, polling sẽ mang lại trải nghiệm tích hợp **dễ dự đoán, an toàn và đáng tin**.
