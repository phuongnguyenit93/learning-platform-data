# Phản hồi tiếp nhận, xử lý chậm và việc gửi lại thông báo

## 1. Bài toán: yêu cầu đã được tiếp nhận nhưng công việc chưa hoàn tất

Hệ thống bán hàng A yêu cầu hệ thống B xuất báo cáo đơn hàng. B phải đọc nhiều dữ liệu, tổng hợp, tạo file và lưu kết quả. Nếu giữ kết nối HTTP mở trong vài phút, client, gateway hoặc proxy có thể timeout trước khi báo cáo hoàn thành. Vì vậy B thiết kế API bất đồng bộ:

~~~http
POST /v1/reports/exports HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Idempotency-Key: export-tenant-a-2026-11-intent-1
Content-Type: application/json
Accept: application/json

{
  "reportType": "ORDERS_SUMMARY",
  "month": "2026-11"
}
~~~

B trả response tiếp nhận:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-701
Cache-Control: no-store

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-701"
}
~~~

Sau khi worker hoàn thành, B gửi một **webhook** đến A. Nhưng A có thể đang bảo trì, mạng có thể đứt, hoặc response xác nhận từ A bị mất. B sẽ cần **gửi lại thông báo**, khiến A có thể nhận cùng sự kiện nhiều lần.

Ba câu hỏi cốt lõi:

1. **`202 Accepted` có chứng minh báo cáo đã tạo xong không?**
2. **Làm sao theo dõi một công việc chạy lâu sau khi kết nối HTTP ban đầu đã đóng?**
3. **Thông báo được gửi lại thế nào để không mất kết quả, không xử lý trùng và không làm quá tải bên nhận?**

Trong chương **“Tác vụ dài, bất đồng bộ và webhook”** của **INTEGRATION_API_FUNDAMENTALS**, API được hiểu là **hợp đồng giao tiếp giữa các hệ thống**: request, response, trạng thái HTTP, dữ liệu, lỗi, bảo mật, độ tin cậy, hiệu năng và tương thích phải được định nghĩa đủ để hai bên tích hợp an toàn.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **đã tiếp nhận**, **đã hoàn thành**, **đã gửi thông báo** và **đã xử lý thông báo**.
- Thiết kế `202 Accepted` kèm `operationId` và endpoint tra cứu.
- Phân biệt **polling** và **webhook**, cũng như trách nhiệm từng bên.
- Chọn đúng **HTTP 2xx acknowledgement** của webhook.
- Thiết kế retry theo **backoff, jitter, số attempts và retry horizon**.
- Xử lý event **lặp, đến trễ, mất, sai thứ tự** với inbox, outbox và đối soát.
- Bảo vệ webhook bằng signature, timestamp, secret rotation và authorization.
- Kiểm thử tích hợp với timeout, crash, queue redelivery và business side effects.

## 2. Bốn thời điểm không được đánh đồng

| Mốc | Đã biết | Chưa biết |
| --- | --- | --- |
| **Request received** | Server/proxy nhận request, có thể chỉ một phần | Input đã hợp lệ, job đã được ghi nhận chưa |
| **Operation accepted** | API nhận việc xử lý tiếp, thường trả 202 | Worker đã hoàn thành hay chưa |
| **Operation completed** | Worker xác định trạng thái cuối | Đối tác đã nhận thông báo chưa |
| **Notification acknowledged** | Receiver trả response theo quy tắc giao webhook | Business workflow tại receiver đã thực thi xong chưa |

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant API as API B
    participant W as Worker B
    participant R as Webhook Receiver A
    A->>API: POST /exports
    API-->>A: 202 + operationId
    API->>W: Ghi nhận job bền vững
    W->>W: Xử lý báo cáo
    W-->>API: Ghi SUCCEEDED
    API->>R: POST event report.ready
    R-->>API: 204 No Content
    R->>R: Xử lý business event ở nền
~~~

Sơ đồ minh họa **thứ tự logic**, không biểu thị mọi giao tiếp luôn trực tiếp như vậy. Trong triển khai đáng tin, cần bảo đảm **operation được ghi nhận bền vững trước khi server cam kết đã nhận** theo hợp đồng; tránh trả 202 rồi chỉ khởi tạo thread không có khả năng phục hồi sau crash.

### 2.1. Thành công của HTTP khác thành công của nghiệp vụ

- POST tạo job nhận **202**: request đã được chấp nhận, job có thể thất bại sau đó.
- GET status nhận **200** với `status=FAILED`: GET đã thành công, **job đã thất bại**.
- Webhook nhận **204**: delivery được xác nhận theo contract, **nghiệp vụ ở receiver chưa chắc hoàn thành**.

Điều này rất quan trọng với đơn hàng, vận chuyển, thanh toán và các báo cáo phục vụ đối soát.

## 3. Khi nào dùng đồng bộ, khi nào dùng bất đồng bộ?

| Tiêu chí | Request–response đồng bộ | Job bất đồng bộ |
| --- | --- | --- |
| Xử lý | Ngắn, dự đoán được | Dài hoặc biến động |
| Response | Kết quả cuối hoặc lỗi ngay | ID/địa chỉ tra cứu, kết quả có sau |
| Timeout | Dễ phát sinh nếu công việc dài | Kết nối tiếp nhận đóng sớm |
| Tiến độ | Thường không cần | Status/polling, có thể webhook |
| Sự cố sau khi trả response | Ít nếu đã hoàn thành | Cần trạng thái FAILED và error code |
| Tài nguyên | Chiếm HTTP worker/kết nối | Chiếm queue/worker/storage riêng |
| Độ phức tạp | Đơn giản với thao tác nhỏ | Cần state machine, retry, retention |

Không có ngưỡng thời gian chung do HTTP quy định. Một công việc ba giây có thể dùng sync trong hệ thống này nhưng cần async ở hệ thống có deadline ngắn hơn.

**Đưa vào queue không tự chữa truy vấn chậm.** Nếu server nhận vô hạn job không có quota, hệ thống chỉ chuyển quá tải từ HTTP handler sang queue.

### 3.1. Khi một endpoint có hai chế độ

Một số API cho phép kết quả nhanh trả 200/201 và việc chậm trả 202. Đây là thiết kế có thể hợp lệ nhưng **client phải được chuẩn bị cho cả hai response**. Thay đổi từ “luôn 201” sang “đôi khi 202” có thể phá client cũ dù schema JSON trông gần giống.

## 4. Ý nghĩa chính xác của 202 Accepted

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-701
Retry-After: 5
Cache-Control: no-store

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-701",
  "message": "Yêu cầu đã được nhận để xử lý."
}
~~~

**202 Accepted** có nghĩa request được chấp nhận để xử lý, **không cam kết kết quả cuối cùng thành công**. Khi response 202 đã kết thúc, HTTP không có cơ chế mặc định để thay response đó bằng một status code cuối của cùng exchange.

`Location`, `statusUrl`, `operationId` và nội dung response ở trên là **lựa chọn hợp đồng**. `Retry-After` có thể hướng dẫn tần suất polling theo ngữ cảnh; **không phải mọi response 202 bắt buộc có header này** và nó không hứa job sẽ xong sau đúng khoảng thời gian đã nêu.

| Status | Ngữ nghĩa thường gặp | Điều không nên suy ra |
| --- | --- | --- |
| **201 Created** | Tài nguyên đã được tạo theo yêu cầu | Mọi downstream side effect đã xong nếu contract không nói |
| **200 OK** | HTTP request thành công | Business job cũng thành công |
| **202 Accepted** | Đã nhận để xử lý sau | Operation đã SUCCEEDED |
| **204 No Content** | Thành công nhưng không có body | Không thể có dữ liệu khác trong response body |

### 4.1. Ghi nhận bền vững trước khi trả 202

Nếu B trả 202 nhưng chỉ lưu job ở bộ nhớ process, một lần restart có thể làm mất job. Hợp đồng muốn hỗ trợ đối soát đáng tin cần **database/queue bền vững hoặc cơ chế tương đương** và định nghĩa cụ thể điều gì được bảo đảm tại thời điểm trả 202.

### 4.2. Khi nào từ chối trước khi tiếp nhận?

Nếu request sai schema, không đủ quyền, vượt quota, hoặc server không có capacity để ghi nhận job, API nên trả **4xx/429/503** phù hợp thay vì 202 giả. Các bước validation có thể còn tiếp diễn khi worker chạy, nhưng hợp đồng phải phân biệt rõ **lỗi ngay lúc tiếp nhận** và **lỗi job phát sinh sau tiếp nhận**.

## 5. Operation resource: nguồn sự thật về tác vụ

Client đọc trạng thái:

~~~http
GET /v1/operations/op-701 HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Accept: application/json
~~~

Khi chạy:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op-701",
  "type": "REPORT_EXPORT",
  "status": "RUNNING",
  "progressPercent": 45,
  "createdAt": "2026-11-27T02:00:00Z",
  "updatedAt": "2026-11-27T02:01:00Z",
  "nextPollAfterSeconds": 5
}
~~~

Khi thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "SUCCEEDED",
  "completedAt": "2026-11-27T02:02:00Z",
  "result": {
    "reportId": "report-301",
    "downloadUrl": "/v1/reports/report-301/download"
  }
}
~~~

Khi thất bại:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "FAILED",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Nguồn dữ liệu báo cáo không sẵn sàng."
  }
}
~~~

Ở ví dụ này, status HTTP **200** nghĩa là **GET operation thành công**, còn `status=FAILED` là kết quả của công việc. Các field `progressPercent`, `nextPollAfterSeconds` là phần mở rộng do API quy định.

### 5.1. State machine gợi ý

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    QUEUED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    CANCEL_REQUESTED --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

**CANCEL_REQUESTED không đồng nghĩa CANCELLED.** Nếu hủy đến muộn sau điểm commit, job có thể vẫn SUCCEEDED. Phải công bố trạng thái terminal và không tùy tiện quay từ terminal về RUNNING vì message cũ được xử lý lại.

### 5.2. Không có progress chính xác thì đừng bịa phần trăm

Một export có thể nhanh ở bước đọc DB nhưng chậm khi upload file; `progressPercent=90` kéo dài 20 phút có thể khiến client hiểu nhầm. Nếu không đo được, trả `status=RUNNING`, thời gian cập nhật và tín hiệu health phù hợp còn tốt hơn phần trăm giả.

## 6. Xử lý chậm cần nhiều ngân sách thời gian

| Ngân sách | Ví dụ minh họa | Tác dụng |
| --- | --- | --- |
| Acceptance timeout | 5 giây | Thời gian tối đa client đợi phản hồi nhận job |
| Queue waiting deadline | 15 phút | Job có thể chờ worker bao lâu |
| Execution deadline | 30 phút | Giới hạn xử lý trong worker |
| Poll interval | 5–30 giây | Tránh status API bị gọi quá dày |
| Retry horizon | 24 giờ | Khoảng thời gian sender cố giao webhook |
| Status retention | 7 ngày | Thời gian còn tra cứu được job |
| Business result retention | Theo nghiệp vụ | Báo cáo, đơn hàng hoặc bằng chứng giao dịch |

Các số không phải tiêu chuẩn chung. Trong hệ thống thật phải đo workload, timeout giữa các tầng, capacity và nhu cầu đối soát.

### 6.1. Đóng HTTP connection không hủy job nền

Một job đã được tiếp nhận và sở hữu bởi queue/worker **không nên bị hủy chỉ vì client đóng tab** trừ khi hợp đồng cố ý định nghĩa như vậy. Vòng đời job cần độc lập với vòng đời request ban đầu.

### 6.2. Deadline của job không phải deadline của webhook

Một job có thể hoàn thành sau 20 phút rồi webhook tiếp tục retry trong 24 giờ. Thời gian hoàn tất nghiệp vụ và thời gian giao notification là **hai đồng hồ khác nhau**.

### 6.3. Hạn mức và ưu tiên

Một tenant tạo quá nhiều báo cáo không được chiếm hết worker/queue dành cho mọi tenant. Áp dụng quota, concurrency cap, deadline, backpressure và fairness. Nếu không thể tiếp nhận, từ chối rõ thay vì tạo queue vô hạn.

## 7. Polling và webhook cùng phục vụ theo dõi kết quả

**Polling:** A chủ động hỏi B.

~~~text
A -> GET /v1/operations/op-701
B -> RUNNING

A đợi theo nextPollAfterSeconds

A -> GET /v1/operations/op-701
B -> SUCCEEDED
~~~

**Webhook:** B gửi POST tới endpoint do A cấu hình khi có sự kiện quan trọng.

~~~text
B -> POST https://partner.example.org/webhooks/operations
A -> 204 No Content
A -> worker xử lý notification
~~~

| Đặc điểm | Polling | Webhook |
| --- | --- | --- |
| Ai khởi tạo request? | Client A | Provider B |
| A cần endpoint nhận từ bên ngoài? | Không nhất thiết | Thường cần URL HTTPS B gọi được |
| Phát hiện nhanh? | Phụ thuộc poll interval | Có thể nhanh, nhưng vẫn có trễ queue/mạng |
| Chi phí | Nhiều GET khi poll dày | POST theo event, có retries |
| Khi mất thông báo | GET lại | Retry/replay hoặc reconciliation |
| An toàn | Token/authorization khi GET | Signature/nguồn đáng tin khi POST |
| Thứ tự | Trạng thái mới tại thời điểm GET | Event có thể đến sai thứ tự |
| Nguồn sự thật | Resource status | Thường là tín hiệu để cập nhật/tra cứu status |

### 7.1. Webhook không thay hoàn toàn status endpoint

Receiver có thể offline lâu hơn retry horizon. Webhook có thể trễ hoặc đến sai thứ tự. Vì thế **GET operation/business resource** hoặc API replay/list events vẫn cần để đối soát.

### 7.2. Polling cũng phải chịu giới hạn

Nếu hàng nghìn client poll mỗi 100 ms, status endpoint có thể quá tải dù worker không xong nhanh hơn. Có thể công bố `Retry-After` hoặc `nextPollAfterSeconds`, quy tắc backoff + jitter và rate limit.

## 8. Webhook là HTTP request riêng, không phải response thứ hai cho 202

Khi B hoàn thành, B gọi endpoint của A:

~~~http
POST /webhooks/operations HTTP/1.1
Host: partner.example.org
Content-Type: application/json
X-Webhook-Event-Id: evt-901
X-Webhook-Timestamp: <delivery-unix-seconds>
X-Webhook-Signature: v1=<signature-placeholder>

{
  "id": "evt-901",
  "type": "report.ready",
  "source": "https://api.example.net",
  "subject": "op-701",
  "time": "2026-11-27T02:02:00Z",
  "data": {
    "operationId": "op-701",
    "status": "SUCCEEDED",
    "reportId": "report-301"
  }
}
~~~

Đây là **định dạng minh họa do API định nghĩa**, không phải cấu trúc bắt buộc cho mọi webhook. Nếu chọn CloudEvents, phải tuân theo CloudEvents specification đầy đủ thay vì chỉ đặt tên field tương tự.

### 8.1. Event ID khác delivery attempt ID

| Định danh | Mô tả | Khi retry cùng event |
| --- | --- | --- |
| `operationId` | Công việc bất đồng bộ | Không đổi |
| `eventId` | Một sự kiện logic | **Không đổi** |
| `deliveryAttemptId` | Một lần thử gửi HTTP | Thường đổi |
| `requestId` | Một HTTP request | Thường đổi |
| `idempotencyKey` | Một ý định tạo job | Không đổi khi retry cùng intent |
| `businessId` | Thực thể nghiệp vụ | Ổn định theo entity |

**Không tạo event ID mới cho mỗi lần gửi lại cùng notification**. Nếu `eventId` đổi theo attempt, receiver không thể dedup sự kiện logic bằng ID đó.

### 8.2. Thin event hay fat event?

- **Thin event:** ID, type, operationId, version/status. Receiver GET chi tiết qua API được phân quyền.
- **Fat event:** chứa snapshot kết quả, giảm GET nhưng tăng coupling, payload lớn và nguy cơ lộ dữ liệu.

Chọn theo mục đích. Đối với dữ liệu nhạy cảm, thin event thường dễ bảo vệ hơn; nếu yêu cầu khôi phục offline cao, cần mô tả payload/retention và schema version rõ.

## 9. Webhook acknowledgement: 2xx có ý nghĩa gì?

A nhận webhook và trả:

~~~http
HTTP/1.1 204 No Content
~~~

Theo **hợp đồng webhook ví dụ**, B xem đây là delivery thành công và dừng tự động retry event này. Tuy nhiên, A có thể **chưa xử lý xong nghiệp vụ**: còn phải tải báo cáo, kiểm tra dữ liệu, cập nhật database hoặc gửi thông báo cho người dùng.

### 9.1. Ack nhanh sau khi ghi nhận bền vững

Luồng receiver khuyến nghị:

1. Đọc raw body có giới hạn kích thước.
2. Xác minh signature, timestamp và provider đáng tin.
3. Parse và validate schema/event version; xác minh tenant.
4. **Insert vào durable inbox** có unique event ID hoặc queue bền vững.
5. Trả 200/202/204 theo đúng contract để ack nhanh.
6. Worker riêng xử lý business effect có idempotency.

~~~mermaid
flowchart TD
    A["POST webhook"] --> B["Giới hạn size, kiểm chứng chữ ký/timestamp"]
    B --> C{"Event hợp lệ và có quyền?"}
    C -->|"Không"| X["4xx theo policy"]
    C -->|"Có"| D{"Đã nhận eventId?"}
    D -->|"Có và nhất quán"| E["Trả 2xx, không nhân tác dụng phụ"]
    D -->|"Chưa"| F["Ghi durable inbox + unique key"]
    F --> G{"Ghi thành công?"}
    G -->|"Không"| H["5xx/503, có thể retry"]
    G -->|"Có"| I["2xx ack nhanh"]
    I --> J["Worker xử lý nghiệp vụ"]
~~~

Nếu A trả 200 **trước khi** ghi vào storage bền vững rồi process crash, B có thể dừng retry trong khi A không còn event để xử lý. Trái lại, nếu A xử lý toàn bộ nghiệp vụ trước khi trả 200 và mất nhiều phút, B có thể timeout rồi gửi lại **cùng event**.

### 9.2. HTTP 202 của receiver

Receiver có thể trả `202 Accepted` sau khi persist và sẽ xử lý tiếp. B có xem 202 là delivery thành công hay không phụ thuộc **provider contract**. Nhiều hệ thống chấp nhận mọi 2xx, nhưng không thể tự suy ra mọi provider đều giống nhau.

### 9.3. Acknowledgement không phải business commit

Hai tầng trạng thái:

~~~text
Delivery at A:  ACCEPTED
Business at A:  PENDING -> PROCESSING -> PROCESSED/FAILED
~~~

B chỉ cần biết giao nhận đến endpoint đã được ack theo hợp đồng; A chịu trách nhiệm retry xử lý nội bộ hoặc đối soát nếu bước nghiệp vụ thất bại.

## 10. HTTP status của webhook receiver và chính sách gửi lại

| HTTP response của receiver | Ngữ nghĩa thường gặp | Hành động của sender |
| --- | --- | --- |
| **200 OK** | HTTP request thành công | Thường ack thành công |
| **202 Accepted** | Đã nhận để xử lý sau | Thành công nếu contract quy định |
| **204 No Content** | Thành công, không body | Thường ack thành công |
| **400 Bad Request** | Payload sai cú pháp | Có thể permanent, cần xem retry contract |
| **401 Unauthorized** | Xác thực thiếu/sai | Cần xử lý secret/config, không retry vô hạn |
| **403 Forbidden** | Không có quyền | Cần kiểm tra provider/tenant |
| **404 Not Found** | Endpoint không thấy hoặc không tiết lộ | Kiểm tra URL, registration |
| **409 Conflict** | Xung đột ứng dụng | Không mặc định yêu cầu gửi lại |
| **429 Too Many Requests** | Receiver quá hạn mức | Backoff, có thể xét Retry-After |
| **500/502/503/504** | Lỗi server/gateway | Thường thử lại có giới hạn |
| **Timeout/connection reset** | Sender không có ack chắc chắn | Có thể đã được nhận, retry tạo duplicate |

**Không có quy tắc webhook chung buộc mọi provider chỉ retry 5xx hoặc luôn retry mọi non-2xx.** Có nơi retry tất cả non-2xx, có nơi phân biệt lỗi permanent/transient, có nơi không dùng `Retry-After`. Sender và receiver **phải công bố và kiểm thử quy tắc chính xác**.

### 10.1. Signature sai không nên được coi là thành công

A có thể trả 400/401/403 cho request thiếu/chữ ký sai theo contract. Nếu gửi lại cùng payload sai mãi thì không khắc phục được; cần alert vận hành và sửa cấu hình secret.

### 10.2. Storage của receiver bị lỗi

Nếu A không thể ghi inbox, **không ack 2xx như đã nhận bền vững**. Có thể trả 503 để sender tiếp tục theo retry policy, đồng thời giới hạn tải.

### 10.3. Duplicate được chấp nhận

Nếu cùng eventId đã được persist và nội dung nhất quán, A nên **trả 2xx** theo hợp đồng thay vì 409 gây sender retry liên tục.

## 11. Tại sao cùng một webhook có thể được gửi nhiều lần?

~~~mermaid
sequenceDiagram
    participant B as Sender B
    participant A as Receiver A
    participant DB as Durable inbox
    B->>A: POST evt-901 lần 1
    A->>DB: INSERT evt-901
    DB-->>A: Commit thành công
    A--xB: Response 204 bị mất trên mạng
    Note over B: B không biết A đã lưu
    B->>A: POST evt-901 lần 2
    A->>DB: Duplicate event ID đã tồn tại
    A-->>B: 204 No Content
~~~

B retry đúng vì không có acknowledgement đáng tin; A xử lý đúng nếu **không nhân bản nghiệp vụ**.

### 11.1. At-least-once delivery

**At-least-once** cho phép nhiều delivery attempts cho cùng event. Trong giới hạn khả năng của provider và retry horizon, hệ thống cố gắng giao cho tới khi có ack. Điều này **không tự bảo đảm receiver sẽ online lại trước khi hết thời gian thử**, hoặc exactly-once business effect xuyên các hệ thống.

### 11.2. Delivery ID và event ID phải khác nhau

Log một attempt có thể có:

~~~json
{
  "eventId": "evt-901",
  "deliveryAttemptId": "attempt-003",
  "attemptNumber": 3,
  "lastHttpStatus": 503,
  "deliveryState": "RETRY_SCHEDULED"
}
~~~

Nếu retry cùng event, **eventId không đổi**, nhưng attempt ID, thời gian gửi và chữ ký theo thời điểm có thể thay đổi theo contract.

## 12. Retry schedule, exponential backoff, jitter và Retry-After

Một lịch retry minh họa:

~~~text
Attempt 1: gửi ngay
Attempt 2: sau khoảng 5 giây
Attempt 3: sau khoảng 15 giây
Attempt 4: sau khoảng 45 giây
...
Dừng: khi ack thành công hoặc đạt số lần/thời hạn tối đa
~~~

Các ngưỡng **chỉ để học tập**. Mỗi provider phải công bố số attempts, giới hạn thời gian và điều kiện retry cụ thể.

### 12.1. Backoff

~~~text
baseDelay = 5 seconds
maxDelay = 3600 seconds
attempt = 1, 2, 3, ...

rawDelay = min(maxDelay, baseDelay * 2^(attempt - 1))
~~~

Nếu nhiều sender cùng lỗi và cùng retry đúng nhịp, tải có thể tăng đột biến.

### 12.2. Jitter

Một cách giảm đồng bộ hóa attempts là **full jitter**:

~~~text
sleepSeconds = random(0, rawDelay)
~~~

Có nhiều biến thể jitter; đây không phải một thuật toán bắt buộc cho mọi API.

### 12.3. Retry-After

Receiver có thể trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
Content-Type: application/problem+json

{
  "type": "https://partner.example.org/problems/rate-limited",
  "title": "Receiver đang giới hạn lưu lượng",
  "status": 429
}
~~~

`Retry-After: 120` là **120 giây**, không phải milliseconds. Header có thể là một HTTP-date. Sender có thể tôn trọng nếu contract hỗ trợ, nhưng vẫn phải áp dụng retry horizon, quota và overall deadline.

### 12.4. Ngăn retry storm

Cần concurrency cap theo endpoint/tenant, circuit breaker hoặc load shedding khi phù hợp, hạn mức attempts, đo tỉ lệ 429/5xx. **Không để webhook delivery lấy hết worker dành cho API quan trọng khác**.

### 12.5. Không retry delivery chỉ vì business xử lý chậm

Nếu A đã **durably ack 2xx** thì B không gửi lại event chỉ vì A chưa tải báo cáo xong. Từ đây, việc xử lý business là trách nhiệm và retry nội bộ của A.

## 13. Retry horizon, DLQ, replay và đối soát

Hợp đồng delivery phải mô tả điều gì xảy ra khi hết attempts hoặc thời hạn:

~~~text
PENDING_DELIVERY
    -> RETRY_SCHEDULED
    -> DELIVERED
    -> hoặc DEAD_LETTERED / DELIVERY_FAILED
~~~

Sender nên có metadata:

- `eventId`, endpoint identity, timestamps và attempt count.
- Kết quả HTTP / nhóm lỗi ở mức an toàn.
- Thời hạn giữ event, lịch retry và trạng thái cuối của delivery.
- Cảnh báo khi receiver offline lâu hoặc delivery thất bại kéo dài.
- **Dead-letter queue (DLQ)** / quarantine và quy trình vận hành rõ.
- **Manual replay** hoặc endpoint tra cứu event nếu có hợp đồng.
- Quyền truy cập, retention và redaction với dữ liệu sự kiện.

### 13.1. Replay cùng event giữ nguyên event ID

Nếu manual replay nhằm khôi phục **cùng sự kiện**, eventId nên giữ ổn định cho dedup. Nếu nghiệp vụ thật sự phát sinh một chuyển đổi trạng thái **mới**, cần một event mới với ID mới. Không tùy tiện tạo event mới chỉ vì delivery attempt cũ thất bại.

### 13.2. Đẩy vào DLQ không phải đã giải quyết

Nếu không có operator hoặc worker giám sát và re-drive, DLQ chỉ là nơi tích lũy dữ liệu chưa xử lý. Quy trình phải có SLA nội bộ, cách sửa cấu hình, cơ chế replay và đối soát khi event đã hết hạn.

### 13.3. Nếu webhook hoàn toàn mất?

A cần có **reconciliation path**: GET operation status, list events theo cursor/watermark hoặc tải báo cáo đối soát. Nếu chỉ dựa vào webhook và không có nguồn tra cứu, khó phát hiện sự kiện không bao giờ đến.

## 14. Chống trùng: durable inbox và business idempotency

Một receiver có thể ghi inbox theo **provider identity + eventId**:

~~~sql
CREATE TABLE webhook_inbox (
  provider_id VARCHAR(100) NOT NULL,
  event_id VARCHAR(200) NOT NULL,
  tenant_id VARCHAR(100) NOT NULL,
  event_type VARCHAR(100) NOT NULL,
  payload_digest VARCHAR(128) NOT NULL,
  status VARCHAR(40) NOT NULL,
  received_at TIMESTAMP NOT NULL,
  PRIMARY KEY (provider_id, event_id)
);
~~~

DDL minh họa, cần điều chỉnh scope khóa theo provider/account/tenant và DBMS.

Pseudocode:

~~~text
receiveWebhook(rawBody, headers):
    verifySignatureAndTimestamp(rawBody, headers)
    event = parseAndValidate(rawBody)
    authorizeProviderTenant(event)

    inserted = insertInboxIfAbsent(
        trustedProvider, event.id, verifiedTenant, digest(rawBody)
    )

    if inserted:
        ensureDurableWorkerCanReadInbox()
        return HTTP 204

    if existingEventMatchesExpectedIdentityAndContent():
        return HTTP 204

    alertOnEventIdCollision()
    return contractDefinedError()
~~~

### 14.1. Vì sao unique constraint quan trọng?

Hai attempts có thể đến **đồng thời**. Logic “SELECT chưa có rồi INSERT” tách rời có race condition. Unique constraint/atomic insert bảo vệ duplicate ngay cả khi nhiều server instance nhận cùng event.

### 14.2. Xử lý nghiệp vụ cũng phải có tính lũy đẳng

~~~text
beginTransaction()
    inbox = lockInboxEvent(eventId)

    if inbox.status == PROCESSED:
        commit()
        return

    validateStateTransition()
    applyAllowedBusinessChanges()
    markInboxProcessed(eventId)
commitTransaction()
~~~

Nếu side effect và `PROCESSED` nằm **cùng transaction DB**, có thể đạt tính nhất quán trong phạm vi đó. Nhưng gọi external payment/shipping service vẫn cần **idempotency và đối soát bên ngoài**; inbox đơn lẻ không đủ.

### 14.3. Retention chống trùng phải bao phủ thời gian replay

Nếu xóa inbox eventId trước khi sender hết retry horizon hoặc operator re-drive, event cũ có thể bị xử lý lần thứ hai. Cần định nghĩa dedup retention tương ứng với lịch tự động retry, manual replay và mức độ rủi ro nghiệp vụ.

### 14.4. Cùng event ID nhưng payload không nhất quán

Đây có thể là lỗi contract, provider key reuse hoặc sự cố bảo mật. Không im lặng coi là event mới. Cần phát cảnh báo, tránh lộ dữ liệu trong log và dùng policy xử lý rõ.

## 15. Outbox tại sender và inbox tại receiver

**Transactional outbox** giúp sender không mất event khi business commit thành công rồi process crash trước lúc gửi webhook.

~~~text
BEGIN TRANSACTION
  UPDATE operations SET status = SUCCEEDED
  INSERT INTO outbox(eventId, type, payload, status = PENDING)
COMMIT

Delivery worker:
  đọc outbox còn PENDING
  POST webhook + retry có giới hạn
  cập nhật delivery state
~~~

Nếu delivery worker gửi thành công rồi crash trước khi đánh dấu DELIVERED, event có thể được gửi lần nữa. **Đó là lý do receiver cần inbox/dedup**.

| Khía cạnh | Sender outbox | Receiver inbox |
| --- | --- | --- |
| Business commit cùng ghi event | Có thể cùng transaction | Không giải quyết phần sender |
| Bảo đảm event còn để gửi lại sau crash | Có | Không |
| Ghi nhận bền vững trước HTTP ack | Không | Có |
| Chống xử lý trùng event | Không đủ | Có với unique key và business logic |
| Đồng bộ với external side effect | Cần bổ sung | Cần bổ sung |
| Đối soát khi mất response | Delivery state + event | Inbound state + worker state |

**Outbox + inbox không phải phép màu exactly-once xuyên mọi dịch vụ**. Chúng hỗ trợ **at-least-once delivery và idempotent processing** khi được triển khai đúng, kết hợp với transaction và đối soát.

## 16. Thông báo đến trễ, sai thứ tự và nhiều phiên bản dữ liệu

At-least-once delivery **không phải in-order delivery**. Khi hai event được phát gần nhau, event sau có thể đến trước vì retry, queue partition, nhiều worker hoặc đường mạng khác nhau.

Ví dụ hệ thống B phát:

~~~text
evt-100: order.updated, version = 8, status = READY
evt-101: order.cancelled, version = 9, status = CANCELLED
~~~

A có thể nhận:

~~~text
10:00:10 -> evt-101 (version 9)
10:00:20 -> evt-100 (version 8), do retry bị chậm
~~~

Nếu A chỉ gán local state theo thứ tự arrival, đơn có thể **bị đổi ngược từ CANCELLED thành READY**.

### 16.1. Dùng version/sequence theo phạm vi rõ ràng

Một event có thể chứa:

~~~json
{
  "id": "evt-101",
  "type": "order.cancelled",
  "subject": "ord-501",
  "data": {
    "orderId": "ord-501",
    "aggregateVersion": 9,
    "status": "CANCELLED"
  }
}
~~~

Receiver có thể giữ `lastAppliedVersion` cho từng **aggregate/resource** và không áp dụng một snapshot version cũ hơn. Nhưng phải phân biệt:

- Version thường có ý nghĩa trong **một resource hoặc một partition**, không mặc định là tổng thứ tự toàn hệ thống.
- **Cùng version, event khác loại** có thể hợp lệ theo mô hình phát sự kiện; cần hợp đồng cụ thể.
- Nếu cần các bản thay đổi trung gian, không thể bỏ qua version 8 chỉ vì đã nhận version 9; có thể phải fetch/replay từ nguồn sự thật.
- Một số event là **delta/increment**, không phải full snapshot; áp dụng sai thứ tự có thể làm sai số liệu.
- Không dùng timestamp do client tự tạo như số thứ tự đáng tin tuyệt đối.

### 16.2. Khi nhận event thiếu chuỗi

Nếu A đang ở version 5 nhưng nhận version 8 và policy yêu cầu xử lý tuần tự:

~~~text
if receivedVersion > currentVersion + 1:
    markGapDetected()
    fetchCurrentResourceOrReplayMissingEvents()
    doNotBlindlyApplyUnsafeDelta()
~~~

Nếu event chỉ mang **state mới nhất** (snapshot) và hợp đồng cho phép, A có thể lấy state từ GET rồi đồng bộ thẳng đến version 8. **Cách xử lý khác nhau tùy snapshot vs delta**, không có một quy tắc chung cho mọi webhook.

### 16.3. Dùng nguồn sự thật khi có mâu thuẫn

Khi event cũ và mới mâu thuẫn, GET resource/operation từ B với authentication và authorization phù hợp thường là đường đối soát an toàn hơn việc tự suy đoán từ thứ tự nhận webhook.

## 17. Xác thực webhook bằng chữ ký: không tin chỉ vì HTTP request đến được

Webhook receiver thường có URL mà bên ngoài có thể gọi. Kẻ tấn công có thể thử gửi một POST giả:

~~~http
POST /webhooks/operations HTTP/1.1
Host: partner.example.org
Content-Type: application/json

{
  "id": "evt-fake",
  "type": "report.ready",
  "data": { "operationId": "op-701", "status": "SUCCEEDED" }
}
~~~

Nếu A chỉ parse JSON rồi cập nhật database, bất kỳ ai gọi được URL có thể **giả mạo trạng thái nghiệp vụ**. Cần xác thực nguồn và tính toàn vẹn thông báo.

### 17.1. HMAC signature là một lựa chọn phổ biến

Một contract riêng có thể quy định:

~~~text
signedBytes = ASCII(timestamp) + "." + RAW_HTTP_BODY_BYTES
mac = HMAC-SHA256(secret, signedBytes)
signatureHeader = "v1=" + HEX(mac)
~~~

- **secret** do provider và subscriber thống nhất qua kênh an toàn, lưu ở secret manager.
- **timestamp** là thời điểm **delivery attempt** được ký, tính theo giây Unix nếu contract chọn.
- **RAW_HTTP_BODY_BYTES** là body gốc, chưa parse và re-serialize JSON.
- Header signature phải có cách biểu diễn và thứ tự byte rõ ràng.
- So sánh MAC bằng **constant-time comparison** từ thư viện chuẩn.
- Có thể có `keyId`/version để hỗ trợ rotate keys.

Đây là **một thiết kế minh họa**, không phải chuẩn chữ ký webhook chung. Một provider có thể dùng HMAC trên format khác, chữ ký bất đối xứng hoặc HTTP Message Signatures; receiver phải dùng **đúng scheme của provider đã tin cậy**.

### 17.2. Vì sao phải ký raw body?

Hai JSON sau có ý nghĩa dữ liệu gần giống nhưng chuỗi byte khác nhau:

~~~json
{"status":"SUCCEEDED","operationId":"op-701"}
~~~

~~~json
{
  "operationId": "op-701",
  "status": "SUCCEEDED"
}
~~~

Nếu B ký **byte payload gốc** nhưng A parse rồi serialize lại với thứ tự field/whitespace khác, chữ ký sẽ không khớp. Receiver nên lấy raw bytes trước khi JSON parser, compression middleware hoặc normalization biến đổi nội dung, theo contract ký.

### 17.3. Không dùng các dấu hiệu yếu làm bằng chứng chính

Những điều sau **không đủ** để xác thực webhook:

- Caller biết URL nhận webhook “khó đoán”.
- Body có `source=https://provider...`.
- Request có header tự khai `X-Provider: trusted`.
- Event ID có dạng UUID.
- IP nằm trong danh sách mạng thường dùng của provider nhưng không có xác thực phù hợp.

IP allowlist, mTLS hoặc proxy rules có thể là **lớp bổ sung**, không thay validation signature khi contract yêu cầu. Không tùy tiện tin `X-Forwarded-For` do client không đáng tin cung cấp.

## 18. Replay protection, timestamp và rotation secret

Chữ ký hợp lệ chứng minh người gửi có thể tạo MAC cho body, nhưng **một request đã được ký có thể bị phát lại** nếu ai đó lấy được bản sao. Vì vậy cần kết hợp **timestamp window** và **idempotent event processing**.

### 18.1. Giới hạn cửa sổ thời gian ký

Giả sử hợp đồng yêu cầu thời gian giữa timestamp đã ký và đồng hồ server không vượt quá 5 phút:

~~~text
allowedSkewSeconds = 300
if abs(nowUnixSeconds - signedTimestamp) > allowedSkewSeconds:
    rejectWebhook()
~~~

Ngưỡng 300 giây chỉ là ví dụ; phải cân nhắc clock skew, delay hợp lệ và chính sách retry. **Sender retry sau nhiều giờ có thể tạo timestamp/chữ ký mới cho delivery attempt**, nhưng **giữ nguyên event ID** để receiver dedup.

### 18.2. Kiểm tra timestamp không thay event ID

Nếu attacker replay ngay trong 5 phút, timestamp vẫn có thể hợp lệ. Receiver cần **dedup theo eventId** và, với tác vụ nguy cơ cao, có thể thêm nonce/delivery ID replay cache hoặc lookup event từ provider.

### 18.3. Secret rotation có giai đoạn chuyển tiếp

Một quy trình rotation có thể là:

1. Tạo secret mới trong secret manager.
2. Cho receiver chấp nhận cả khóa cũ và mới trong **cửa sổ chuyển tiếp có giới hạn**.
3. Sender chuyển sang ký bằng khóa mới, công bố key version nếu contract hỗ trợ.
4. Kiểm tra metrics của lỗi signature.
5. Thu hồi secret cũ và xóa bản sao không còn cần thiết.

Không log raw signature/secret/token để debug. Không có lý do hợp lệ để lưu secret trong URL callback, query, source control hoặc response lỗi.

### 18.4. Chống replay không đồng nghĩa chống mọi event giả về nghiệp vụ

Một event được ký hợp lệ có thể là sự kiện không đúng tenant hoặc không phù hợp state hiện tại. Receiver phải kiểm tra **provider identity, subscription, tenant, event type, resource ownership và transition nghiệp vụ** trước khi áp dụng.

## 19. Đăng ký webhook endpoint: tránh SSRF và lộ dữ liệu

Khi cho một đối tác cấu hình URL để server B gửi webhook, B đang cho phép input bên ngoài điều khiển một **outbound HTTP request**. Nếu không giới hạn, attacker có thể thử đăng ký URL trỏ tới:

- `localhost` hoặc địa chỉ loopback của server.
- Private network, link-local hoặc cloud metadata service.
- Endpoint nội bộ không công khai.
- Một URL redirect tiếp sang mạng nội bộ.
- DNS name đổi địa chỉ sau khi được kiểm tra ban đầu (**DNS rebinding**).

Đây là bề mặt **Server-Side Request Forgery (SSRF)**.

### 19.1. Thiết kế an toàn cho subscription

~~~json
{
  "subscriptionId": "sub-701",
  "eventTypes": ["report.ready", "report.failed"],
  "callbackUrl": "https://partner.example.org/webhooks/operations",
  "status": "ACTIVE"
}
~~~

Server B nên:

1. Yêu cầu **HTTPS** và xác minh URL theo policy; không chấp nhận scheme tùy ý như file/gopher.
2. Kiểm soát IP/hostname sau DNS resolution, cả IPv4 và IPv6, tại **thời điểm kết nối**.
3. Xử lý redirect một cách chặt chẽ, thường không tự follow redirect đến hostname khác hoặc mạng cấm.
4. Không gửi credential dùng nội bộ của B sang callback URL.
5. Kiểm tra quyền tenant/subscription khi tạo, sửa, xóa callback.
6. Xác minh quyền sở hữu/kiểm soát endpoint khi phù hợp (challenge/handshake theo contract).
7. Giới hạn kích thước response, timeout, số redirects, concurrency và tốc độ.
8. Có egress controls ở hạ tầng, không chỉ regex URL trong application.

### 19.2. Không dùng URL callback làm nơi chứa secret

~~~text
# Tránh
https://partner.example.org/webhooks?apiKey=<long-lived-secret>
~~~

URL có thể xuất hiện trong gateway logs, traces hoặc dashboard. Dùng chữ ký/header hoặc cơ chế xác thực phù hợp; quản lý secret riêng với callback address.

### 19.3. Khi đối tác đổi endpoint

Cần version/subscription ID, xác minh quyền, quản lý secret rotation và chính sách event đang chờ. Nếu tự chuyển mọi event tồn đọng sang URL mới, có nguy cơ giao dữ liệu cho người nhận không phù hợp; contract phải xác định cách xử lý queue khi callback thay đổi.

## 20. Schema và versioning của webhook payload

Webhook là một API **đảo chiều**: bên phát triển sender đang gửi request đến receiver do đối tác vận hành. **Payload vẫn phải có hợp đồng rõ ràng**, không phải một JSON không version.

Ví dụ:

~~~json
{
  "id": "evt-901",
  "schemaVersion": "1.0",
  "type": "report.ready",
  "source": "https://api.example.net",
  "subject": "op-701",
  "time": "2026-11-27T02:02:00Z",
  "data": {
    "operationId": "op-701",
    "aggregateVersion": 3,
    "reportId": "report-301",
    "status": "SUCCEEDED"
  }
}
~~~

### 20.1. Các thành phần cần thỏa thuận

| Thành phần | Cần mô tả |
| --- | --- |
| `eventId` | Định danh duy nhất trong phạm vi nào, ổn định qua retry không |
| `type` | Danh sách event types và ý nghĩa nghiệp vụ |
| `schemaVersion` | Quy tắc thêm/đổi/xóa field |
| `time` | Thời điểm nghiệp vụ, không nhầm với lúc delivery |
| `subject` | Resource/operation nào phát sinh event |
| `data` | Snapshot hay delta, quyền và dữ liệu tối thiểu |
| `aggregateVersion` | Phiên bản theo phạm vi resource để xử lý ordering |
| Signature headers | Thuật toán, ký bytes nào, timestamp, key rotation |
| Retry policy | Ack success criteria, attempts, backoff và horizon |
| Retention | Event, attempts, status lookup và replay window |

### 20.2. Tương thích khi thêm field

Một receiver có thể **bỏ qua field không hiểu** theo policy đã định để cho phép sender thêm metadata không phá vỡ client; nhưng phải **từ chối schemaVersion không được hỗ trợ** nếu nội dung/ý nghĩa không còn an toàn để xử lý.

Không tự coi mọi thay đổi event type là tương thích. Chẳng hạn đổi `report.ready` từ nghĩa “file có thể tải” sang “file mới bắt đầu upload” là thay đổi **ngữ nghĩa** dù JSON không đổi.

### 20.3. Tài liệu sự kiện không thay hợp đồng nguồn sự thật

Nếu event tới trước khi GET operation thấy SUCCEEDED do read replica lag, client cần biết **consistency model**: đọc primary, retry lookup trong hạn mức, hoặc dùng event payload được ký theo cam kết. Không tự kết luận event giả hoặc gọi tạo job lại ngay vì một lần GET không thấy.

## 21. Retry của sender khác retry xử lý ở receiver

Có hai vòng retry độc lập:

~~~text
B: Delivery retries
  POST evt-901 -> 503
  chờ + jitter -> POST evt-901 -> 204
  kết thúc delivery

A: Business processing retries
  inbox evt-901 -> fetch report timeout
  chờ + jitter -> fetch report thành công
  mark PROCESSED
~~~

**Vòng thứ nhất** giải quyết “thông báo có đến nơi và được ghi nhận không?”. **Vòng thứ hai** giải quyết “receiver thực hiện nghiệp vụ do thông báo kích hoạt thành công chưa?”.

### 21.1. Đừng yêu cầu sender gửi lại event sau khi đã ack chỉ vì downstream của A lỗi

Sau 204, A chịu trách nhiệm xử lý lại inbox event theo deadline. Có thể yêu cầu manual replay như một công cụ phục hồi khi cần, nhưng không nên biến nó thành cơ chế thay cho internal retry.

### 21.2. Bảo vệ side effect khi retry nội bộ

Nếu A nhận `payment.succeeded`, update database và gửi email, worker có thể crash giữa hai bước. Khi chạy lại, nó không được gửi email nhiều lần nếu hợp đồng chỉ muốn một email. Cần:

- Business idempotency keys.
- Outbox cho email/notification.
- State transition có điều kiện.
- Per-event processing checkpoints.
- Đối soát với downstream nếu kết quả gọi chưa chắc chắn.

### 21.3. Xử lý lâu không nên giữ webhook connection mở

Một receiver chạy báo cáo/đồng bộ ngay trong handler có nguy cơ timeout, khiến sender retry trong khi handler vẫn chạy. **Durable inbox rồi 2xx** tách vòng đời các việc và giúp giới hạn concurrency ở từng lớp.

## 22. Hủy tác vụ và webhook về trạng thái cuối

Một operation có thể được yêu cầu hủy:

~~~http
POST /v1/operations/op-701/cancellation HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{ "reasonCode": "USER_REQUESTED" }
~~~

Response tiếp nhận hủy:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "CANCEL_REQUESTED"
}
~~~

**202 của cancel không chứng minh đã CANCELLED**. Worker có thể đã commit và sau đó báo `SUCCEEDED`, hoặc thực sự dừng rồi báo `CANCELLED`. Webhook phải phản ánh **trạng thái thực tế theo state machine**, không biến ý định hủy thành kết quả hủy.

### 22.1. Hai trạng thái cạnh tranh

~~~text
CANCEL_REQUESTED -> CANCELLED
CANCEL_REQUESTED -> SUCCEEDED (nếu đã không thể hủy)
~~~

Nếu event `operation.cancel_requested` và `operation.succeeded` đến sai thứ tự, receiver không được tự đảo terminal state theo arrival order. Dùng aggregateVersion hoặc GET operation để đối soát.

### 22.2. Không tạo tác vụ mới chỉ vì mất thông báo cancel

Nếu A đã gửi cancellation nhưng không nhận response, cần tra cứu operation trước khi POST thêm một business intent. Các cancel request nên có tính lũy đẳng theo operation ID/intent, không tạo nhiều refund hay reverse shipment.

## 23. Mã lỗi và Problem Details ở hai phía

### 23.1. Khi tạo operation

| Tình huống | Status gợi ý | Hành động |
| --- | --- | --- |
| Đã nhận job xử lý sau | **202** | Theo dõi status |
| Tạo tài nguyên hoàn tất ngay | **201** | Dùng tài nguyên vừa tạo |
| Input không hợp lệ | **400/422** | Sửa request |
| Không có quyền | **401/403** | Xử lý xác thực/phân quyền |
| Cùng idempotency key nhưng payload khác | **409** theo contract | Sửa intent/key |
| Quá giới hạn job/rate | **429** | Chờ theo policy |
| Service không thể tiếp nhận tạm thời | **503** | Retry có giới hạn và idempotency |
| Timeout sau khi gửi POST | **Không đủ bằng chứng về kết quả** | Tra cứu theo key/business ID |

### 23.2. Khi delivery webhook thất bại

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://partner.example.org/problems/webhook-inbox-unavailable",
  "title": "Chưa thể ghi nhận thông báo",
  "status": 503,
  "code": "WEBHOOK_INBOX_UNAVAILABLE"
}
~~~

`code` là extension do receiver định nghĩa; không phải member bắt buộc của RFC 9457. Sender không nên parse `detail` để quyết định retry mà phải dùng **status + contract và các tín hiệu được định nghĩa**.

### 23.3. Khi nội dung event có vấn đề

- **Sai signature:** không xử lý body, báo lỗi xác thực theo policy.
- **Unsupported event type:** contract phải nói có ack bỏ qua, 4xx hay quarantine. Tránh retry vô hạn với event mà receiver sẽ không bao giờ hiểu.
- **Schema không hợp lệ:** thường là lỗi permanent; cần xử lý compatibility và alert.
- **Event đã nhận và nhất quán:** ack 2xx, không làm lại business effect.
- **Job receiver xử lý thất bại sau ack:** xử lý bằng inbox worker retry/DLQ, không bắt sender chịu trách nhiệm thay.

### 23.4. Không lộ dữ liệu trong lỗi

Không trả request raw, access token, chữ ký, secret, stack trace hoặc nội dung thuộc tenant khác trong Problem Details. Dùng request ID, eventId (nếu an toàn) và mã lỗi ổn định để điều tra.

## 24. OpenAPI 3.1: mô tả operation và webhook

OpenAPI 3.1 có thể mô tả **endpoint tạo job**, **GET status** và **webhooks** bên phát gửi ra ngoài. Ví dụ rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Async Report API
  version: 1.0.0
paths:
  /v1/reports/exports:
    post:
      summary: Tiếp nhận yêu cầu xuất báo cáo
      security:
        - apiOAuth: [reports:export]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [reportType, month]
              additionalProperties: false
              properties:
                reportType:
                  type: string
                  enum: [ORDERS_SUMMARY]
                month:
                  type: string
                  pattern: '^[0-9]{4}-[0-9]{2}$'
      responses:
        "202":
          description: Job được tiếp nhận, chưa hoàn tất
          headers:
            Location:
              schema:
                type: string
            Retry-After:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        "409":
          description: Idempotency intent conflict
        "422":
          description: Input không hợp lệ
        "429":
          description: Vượt hạn mức
  /v1/operations/{operationId}:
    get:
      summary: Đọc trạng thái operation
      security:
        - apiOAuth: [operations:read]
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: State hiện tại, kể cả FAILED
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        "404":
          description: Không tìm thấy hoặc không được tiết lộ
webhooks:
  reportFinished:
    post:
      summary: Provider gửi sự kiện khi report kết thúc
      description: >
        Callback URL được subscriber đăng ký riêng.
        Sender retry theo chính sách đã công bố. Receiver phải
        xác minh chữ ký trên raw bytes, dedup theo event ID
        và chỉ trả 2xx sau khi ghi nhận bền vững.
      security:
        - webhookSignature: []
      parameters:
        - name: X-Webhook-Event-Id
          in: header
          required: true
          schema:
            type: string
        - name: X-Webhook-Timestamp
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ReportEvent'
      responses:
        "204":
          description: Event được nhận và ghi bền vững
        "400":
          description: Event không hợp lệ
        "401":
          description: Signature không hợp lệ
        "503":
          description: Inbox chưa thể ghi event
components:
  securitySchemes:
    apiOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            reports:export: Tạo báo cáo
            operations:read: Đọc trạng thái
    webhookSignature:
      type: apiKey
      in: header
      name: X-Webhook-Signature
      description: >
        Ký bằng HMAC trên timestamp + raw body theo hợp đồng
        riêng; phải xác minh MAC, timestamp và replay.
  schemas:
    Operation:
      type: object
      required: [operationId, status]
      properties:
        operationId:
          type: string
        status:
          type: string
          enum: [QUEUED, RUNNING, CANCEL_REQUESTED, SUCCEEDED, FAILED, CANCELLED]
        result:
          type: object
        error:
          type: object
    ReportEvent:
      type: object
      required: [id, type, source, subject, time, data]
      properties:
        id:
          type: string
        type:
          type: string
          enum: [report.ready, report.failed]
        source:
          type: string
          format: uri
        subject:
          type: string
        time:
          type: string
          format: date-time
        data:
          type: object
          required: [operationId, status]
          properties:
            operationId:
              type: string
            status:
              type: string
~~~

Đây là **OpenAPI minh họa, chưa phải đặc tả production hoàn chỉnh**: cần mô tả cụ thể Problem Details, secret rotation, retry schedule, cancellation, quyền tenant, callback registration và retention. Security scheme `apiKey` trong ví dụ chỉ **mô tả sự hiện diện của signature header**; OpenAPI **không tự thực thi HMAC, chống replay hoặc kiểm tra raw body**.

### 24.1. Callback URL không phải một path cố định của provider

Phần `webhooks` trong OpenAPI 3.1 mô tả request **do provider chủ động gửi** tới endpoint của subscriber đã cấu hình, không có nghĩa provider sẽ tự tạo endpoint này cho receiver.

### 24.2. Contract thay đổi có thể phá client

Nếu một phiên bản mới thay quy tắc `202`, event type, retry horizon, signature scheme hoặc trường trạng thái, receiver/SDK cũ có thể xử lý sai. Cần versioning, thông báo và thử nghiệm tương thích hai chiều.

## 25. Tình huống tích hợp: xuất báo cáo, mất ack và nhận lại cùng event

Giả sử A tạo báo cáo tháng ở B rồi muốn gửi email cho người phụ trách khi file sẵn sàng.

### 25.1. Hợp đồng minh họa

| Mối quan tâm | Quy tắc |
| --- | --- |
| Tạo báo cáo | POST có idempotency key theo business intent |
| Tiếp nhận | 202 + operationId + statusUrl |
| Status | QUEUED → RUNNING → SUCCEEDED/FAILED |
| Notification | report.ready hoặc report.failed |
| Event identity | Giữ nguyên eventId khi gửi lại |
| Webhook ack | 2xx sau durable inbox |
| Retry | Backoff+jitter trong retry horizon có giới hạn |
| Dedup | Unique(providerId, eventId), worker idempotent |
| Security | HTTPS + HMAC + timestamp + tenant authorization |
| Recovery | GET operation, replay/list events nếu hỗ trợ |
| Business effect ở A | Ghi report ready và gửi email tối đa theo intent |

Các giá trị như timeout, TTL, retry schedule phải được hai bên ký kết cụ thể.

### 25.2. Lần gửi đầu

B có operation `op-701` trạng thái SUCCEEDED, outbox chứa `evt-901`. B gửi:

~~~http
POST /webhooks/operations HTTP/1.1
Host: partner.example.org
Content-Type: application/json
X-Webhook-Event-Id: evt-901
X-Webhook-Timestamp: <unix-seconds>
X-Webhook-Signature: v1=<mac>

{
  "id": "evt-901",
  "type": "report.ready",
  "subject": "op-701",
  "data": {
    "operationId": "op-701",
    "status": "SUCCEEDED",
    "reportId": "report-301"
  }
}
~~~

A xác minh chữ ký, ghi inbox thành công, chuẩn bị trả 204 nhưng **mạng mất response**.

### 25.3. B retry lần hai

B không biết A đã ghi event, nên theo lịch backoff gửi lại `evt-901`. A thấy unique key đã tồn tại và payload phù hợp, trả 204 nhanh mà **không phát lại một email thứ hai**.

### 25.4. Worker của A gặp lỗi tải file

A đã ack delivery, nhưng GET report file ở B gặp 503. A giữ inbox status PENDING/RETRY_SCHEDULED và thử lại **nội bộ** với hạn mức. Sau khi tải/checksum thành công, A chuyển PROCESSED và phát notification email qua một outbox riêng.

### 25.5. Một event báo lỗi đến muộn

Nếu A sau đó nhận một event cũ `report.running` hoặc một event version thấp hơn, nó không được đổi UI từ SUCCEEDED trở lại RUNNING. A so version hoặc GET operation để xác nhận sự thật.

### 25.6. Không có webhook trong 24 giờ

Nếu B đã hết retry horizon và event chuyển DLQ, A vẫn có thể dùng GET operation để biết `op-701` thành công. B có thể hỗ trợ manual replay; A cần chống trùng cả sau replay.

**Bài học:** trạng thái job, delivery status và business processing status là **ba dữ liệu khác nhau nhưng cần liên kết được bằng operationId/eventId/businessId**.

## 26. Pseudocode sender và receiver với giới hạn rõ ràng

### 26.1. Sender delivery worker

~~~text
deliver(event, subscription):
    assert subscription is authorized and active

    while attempts < maxAttempts:
        if now >= event.deliveryDeadline:
            deadLetter(event)
            alertOperations()
            return

        if circuitBreakerIsOpen(subscription):
            scheduleWithinDeadline()
            return

        headers = signRawBodyWithFreshDeliveryTimestamp(
            event.rawBody, subscription.secretVersion
        )
        result = postHttps(
            subscription.validatedCallback,
            headers,
            event.rawBody,
            timeout=deliveryAttemptTimeout
        )

        recordAttemptMetadataWithoutSecrets(result)

        if result matches contractSuccessAck:
            markDelivered(event.id, subscription.id)
            return

        if result is contractPermanentFailure:
            quarantineAndAlert(event, result)
            return

        delay = boundedBackoffWithJitter(attempts)
        applyRetryAfterIfPermitted(result, delay)
        scheduleRetry(event, subscription, delay)
        return

    deadLetter(event)
~~~

Cần bảo đảm **state delivery và retry schedule** được ghi bền vững, đồng thời tránh hai worker gửi cùng attempt không kiểm soát. Hai attempts song song vẫn có thể xảy ra trong hệ thống phân tán; receiver phải chống trùng.

### 26.2. Receiver HTTP handler

~~~text
onWebhook(request):
    if bodyTooLarge(request):
        return HTTP 413

    rawBody = readRawBodyWithinLimit(request)
    provider = identifyTrustedSubscription(request)
    if provider is unknown:
        return HTTP 401

    if not verifyHmacConstantTime(provider, rawBody, request.headers):
        return HTTP 401
    if timestampOutsideAllowedWindow(request.headers):
        return HTTP 400

    event = validateSchemaAndTenant(rawBody, provider)
    if event invalid:
        return contractDefined4xx

    result = insertInboxAtomicallyIfAbsent(
        provider.id, event.id, verifiedTenant, digest(rawBody)
    )

    if result == ALREADY_PRESENT_AND_MATCHES:
        return HTTP 204
    if result == ID_COLLISION_OR_MISMATCH:
        alertSecurity()
        return contractDefinedError
    if result == TEMPORARY_STORAGE_FAILURE:
        return HTTP 503

    return HTTP 204
~~~

### 26.3. Receiver inbox worker

~~~text
processInbox(eventId):
    lockOrClaimInboxEvent(eventId)
    if alreadyProcessed(eventId):
        return

    event = loadEvent(eventId)
    current = loadBusinessState(event.subject)

    if staleVersion(event, current):
        markProcessedAsStale(eventId)
        return

    if gapOrConflict(event, current):
        reconcileFromProviderApi()
        retryOrEscalateWithinPolicy()
        return

    applyAtomicBusinessTransitionIfAllowed(event)
    enqueueSideEffectsIdempotently(eventId)
    markProcessedAtomicallyWherePossible(eventId)
~~~

Pseudocode chỉ giải thích kiến trúc. Những thao tác với external service phải được thiết kế idempotency/compensation riêng, không suy ra có một transaction phân tán tự động.

## 27. Ma trận kiểm thử chấp nhận

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| POST export đúng, công việc cần chạy nền | 202 + operationId và statusUrl |
| Tạo job rồi server crash trước khi persist | Không trả cam kết nhận bền vững sai |
| Client timeout sau POST đã được chấp nhận | Tra cứu theo key/businessId, không tạo intent mới |
| GET status khi RUNNING | 200 + status RUNNING |
| GET status khi FAILED | 200 + status FAILED và error code an toàn |
| Job không có progress đo được | Không bịa `progressPercent` |
| Queue quá đầy | 429/503 theo contract, không nhận vô hạn |
| Poll mỗi 100 ms | 429 hoặc giới hạn theo policy |
| Job SUCCEEDED nhưng webhook chưa gửi | Outbox còn event để giao |
| Sender gửi webhook lần đầu | Receiver xác minh rồi persist inbox |
| Receiver ack 204 trước khi persist và crash | Test phát hiện nguy cơ mất event |
| Receiver persist rồi 204 bị mất | Sender retry, receiver nhận diện duplicate |
| Hai attempts cùng event đến đồng thời | Unique constraint ngăn xử lý trùng |
| Cùng eventId nhưng payload không khớp | Phát hiện collision, không ghi đè dữ liệu |
| Sender retry cùng event | Event ID giữ nguyên |
| Delivery timestamp ký mới khi retry | Signature verify theo raw bytes và timestamp mới |
| Signature sai | Không xử lý event, trả lỗi theo policy |
| Thay key signing khi rotation | Hỗ trợ cửa sổ chuyển tiếp có giới hạn |
| Replay signed request trong cửa sổ hợp lệ | Dedup, không nhân side effect |
| Replay signed request quá cũ | Từ chối theo timestamp policy |
| Receiver inbox storage bị lỗi | Không ack 2xx giả, có cơ hội retry |
| Receiver 429 và Retry-After | Sender áp dụng theo contract + retry horizon |
| Receiver 400 permanent | Không retry vô hạn nếu contract phân loại permanent |
| Receiver 503 | Backoff+jitter với số attempts giới hạn |
| Hết retry horizon | DLQ/quarantine + alert/replay path |
| Manual replay event cũ | Không nhân business effect |
| Event version 9 đến trước version 8 | Không quay state về version 8 |
| Phát hiện thiếu version trong chuỗi delta | Reconcile/replay trước khi apply unsafe delta |
| Subscription trỏ localhost/private IP | Bị chặn SSRF |
| DNS/redirect chuyển sang mạng nội bộ | Bị chặn theo policy kết nối |
| Webhook thuộc tenant khác | Không xem hoặc áp dụng trái quyền |
| Thin event tới trước khi GET replica cập nhật | Retry lookup/đọc nguồn sự thật theo consistency |
| Event nhận đã ack, worker A gặp 503 | Retry xử lý nội bộ, không cần B gửi event mới |
| Worker A crash sau gửi email | Side effect được chống trùng |
| Cancel request được nhận nhưng job vẫn SUCCEEDED | Trạng thái cuối đúng contract, không báo hủy giả |
| HTTP error response | Không echo secret, raw body hoặc dữ liệu tenant khác |
| Schema/event type thay đổi | Kiểm thử tương thích theo version và policy |
| Xóa inbox ID trước replay window | Test phát hiện rủi ro xử lý lại |

**Kiểm thử phải cố tình tạo mất response và crash**, không chỉ gọi API theo đường thành công. Đặc biệt cần đo kết quả nghiệp vụ cuối cùng, không chỉ số HTTP 2xx.

## 28. Ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “202 nghĩa công việc đã xong.” | 202 chỉ tiếp nhận để xử lý về sau |
| “Response 202 sẽ tự biến thành 200 khi worker xong.” | Cần GET status hoặc notification riêng |
| “GET status trả 200 thì job thành công.” | Có thể 200 + status FAILED |
| “Webhook luôn được nhận đúng một lần.” | Retry có thể gây duplicate |
| “Webhook luôn đến theo thứ tự phát.” | Queue, retry và mạng có thể đảo thứ tự |
| “A trả 204 nghĩa đã xử lý nghiệp vụ.” | Có thể mới persist durable inbox |
| “Ack trước khi ghi DB giúp nhanh và an toàn.” | Process crash có thể làm mất event vĩnh viễn |
| “Nếu receiver đã 204, sender sẽ không bao giờ gửi lại.” | Ack có thể mất, sender không biết |
| “Retry lại event thì phải tạo event ID mới.” | Cùng event giữ eventId để dedup |
| “Chỉ cần kiểm tra body JSON là đủ xác thực.” | Cần signature/nguồn/tenant checks |
| “HTTPS chứng minh caller là provider.” | HTTPS không mặc nhiên xác thực bên gửi tới receiver |
| “Base64 hoặc URL bí mật tương đương chữ ký.” | Không bảo đảm tính toàn vẹn và nguồn |
| “Ký JSON sau parse cũng như ký raw body.” | Byte khác có thể làm MAC khác |
| “Timestamp chống được mọi replay.” | Trong time window vẫn cần event dedup |
| “HMAC hợp lệ thì event chắc chắn thuộc đúng tenant.” | Vẫn phải kiểm tra subscription/tenant/resource |
| “Mọi 4xx không retry, mọi 5xx retry.” | Tùy provider contract, không có chuẩn webhook chung |
| “Retry-After bắt buộc mọi webhook sender phải tuân.” | Phụ thuộc hợp đồng delivery |
| “Backoff đủ, không cần giới hạn.” | Phải có max attempts/horizon và DLQ |
| “Dead-letter nghĩa đã xử lý xong lỗi.” | Cần monitoring, replay và đối soát |
| “Webhook thay thế được mọi status lookup.” | Khi mất/trễ event vẫn cần nguồn sự thật |
| “Transactional outbox đảm bảo receiver xử lý exactly-once.” | Còn cần inbox và idempotent business operations |
| “Polling càng nhanh thì job càng xong sớm.” | Chỉ tăng tải |
| “Đã CANCEL_REQUESTED thì chắc chắn CANCELLED.” | Cancel có thể thua commit |
| “Một URL callback là input vô hại.” | Có nguy cơ SSRF và lộ dữ liệu |
| “Thêm trường JSON luôn là thay đổi tương thích.” | Còn tùy schema, decoder và ngữ nghĩa |
| “Event ID, request ID, operation ID giống nhau.” | Chúng định danh các đối tượng/vòng đời khác nhau |

## 29. Câu hỏi tự kiểm tra

**Câu 1.** API trả 202 cho yêu cầu xuất báo cáo. Client có được ghi “báo cáo đã hoàn tất” không?

**Trả lời:** Không. 202 chỉ cho biết job đã được nhận để xử lý, cần theo dõi status hoặc thông báo kết quả cuối.

**Câu 2.** B gửi webhook, A ghi inbox rồi response 204 bị thất lạc. Vì sao B lại gửi cùng event?

**Trả lời:** B không nhận được ack nên không biết delivery đã thành công. Retry là hợp lý; A phải dedup theo eventId.

**Câu 3.** A trả 204 ngay trước khi ghi inbox rồi process crash. Rủi ro là gì?

**Trả lời:** B dừng retry còn A mất event, dẫn đến bỏ sót nghiệp vụ. Cần durable acceptance trước ack.

**Câu 4.** B retry cùng event thì có nên sinh eventId mới?

**Trả lời:** Không. Giữ cùng eventId cho cùng event logic; delivery attempt ID có thể mới.

**Câu 5.** Một event version 8 đến sau version 9. Có thể áp dụng lại version 8 không?

**Trả lời:** Không mặc định. Kiểm tra version/ordering và nguồn sự thật; bỏ hoặc reconcile theo snapshot/delta contract.

**Câu 6.** Tại sao kiểm tra MAC sau khi parse JSON rồi serialize lại có thể sai?

**Trả lời:** Byte khác nhau do whitespace, thứ tự key hoặc encoding. Nếu contract ký raw bytes, phải verify raw body gốc.

**Câu 7.** Timestamp ±5 phút đã đủ chống mọi replay chưa?

**Trả lời:** Chưa. Replay trong cửa sổ còn khả thi; cần event dedup và business idempotency.

**Câu 8.** Receiver trả 429 kèm Retry-After. Có thể retry mãi cho đến khi thành công không?

**Trả lời:** Không. Dùng retry budget/horizon và backoff/jitter theo provider contract; sau đó DLQ/đối soát.

**Câu 9.** Vì sao cần cả outbox ở B và inbox ở A?

**Trả lời:** Outbox giảm mất event khi B commit rồi crash trước delivery; inbox ghi bền vững và chống trùng khi A nhận/retry.

**Câu 10.** Provider cho đối tác nhập callback URL tùy ý. Rủi ro nào đáng chú ý?

**Trả lời:** SSRF, redirect/DNS rebinding tới mạng nội bộ/metadata endpoint. Phải validate HTTPS, host/IP và hạn chế egress.

**Câu 11.** Receiver đã ack 204 nhưng tải báo cáo bị lỗi 503. Ai cần retry?

**Trả lời:** Receiver xử lý lại inbox worker theo policy; sender không cần tạo event mới chỉ vì business downstream chậm.

**Câu 12.** Nếu không nhận webhook cho đến hết retry horizon, có thể xác định kết quả job thế nào?

**Trả lời:** GET operation/business state hoặc dùng replay/list events/reconciliation path đã được công bố. Không mặc định job thất bại.

## 30. Checklist thiết kế API bất đồng bộ và webhook

- [ ] 202 được diễn giải là **đã tiếp nhận**, không phải job SUCCEEDED.
- [ ] Server có **operationId, statusUrl và state machine** được công bố.
- [ ] Việc tiếp nhận có ghi nhận bền vững theo cam kết trước khi trả 202.
- [ ] Client phân biệt HTTP success của GET status với **business status** của job.
- [ ] Job có queue budget, execution deadline, quota, concurrency limit và retention.
- [ ] Có polling interval/Retry-After/backoff+jitter để không làm quá tải status endpoint.
- [ ] Webhook là HTTP request độc lập, với URL subscription đã xác minh.
- [ ] Sender công bố **event types, schema version, eventId, timestamps và tenant scope**.
- [ ] Event ID giữ nguyên qua retries cùng sự kiện; attempt ID được tách riêng.
- [ ] Receiver xác minh **signature theo raw body**, timestamp, provider và tenant.
- [ ] Secret được lưu an toàn, có rotation và giai đoạn chồng lấn hữu hạn.
- [ ] Có giới hạn kích thước body, timeout, TLS, chống replay và rate limit.
- [ ] Subscription callback chống SSRF, redirect nội bộ, private/link-local IP và DNS rebinding.
- [ ] Receiver **persist inbox bền vững trước 2xx**.
- [ ] Duplicate event đã nhận được ack idempotent, không nhân business effect.
- [ ] Unique constraint/atomic insert hoạt động dưới nhiều server instance.
- [ ] Business processing có transaction/side-effect idempotency phù hợp.
- [ ] Sender dùng outbox hoặc cơ chế tương đương để giảm rủi ro commit xong mất event.
- [ ] Retry policy định nghĩa rõ các response nào retry, max attempts và retry horizon.
- [ ] Retry có exponential backoff+jitter, giới hạn đồng thời và chống retry storm.
- [ ] Có dead-letter, monitoring, manual replay và reconciliation khi hết retry.
- [ ] Inbox dedup retention phù hợp retry horizon và replay window.
- [ ] Xử lý event đến trễ/sai thứ tự theo version, snapshot/delta và business invariant.
- [ ] Nguồn sự thật có GET operation/business resource và consistency policy rõ ràng.
- [ ] Webhook chỉ mang dữ liệu cần thiết, không lộ token/PII trong log.
- [ ] 400/401/403/409/429/503 và timeout được xử lý theo contract, không đoán.
- [ ] OpenAPI 3.1 mô tả request tạo job, status endpoint và outbound webhooks.
- [ ] Kiểm thử mất ack, crash, duplicate, out-of-order, retry expiry, signature và SSRF.
- [ ] Có alert về queue age, webhook delivery failures, inbox backlog, DLQ và business lag.
- [ ] Thay đổi event schema, retry schedule hoặc 202 semantics được xem xét **tương thích API**.

## 31. Kết luận và tham khảo

**Phản hồi tiếp nhận, công việc chạy chậm và gửi thông báo lại là ba phần của một hợp đồng.** `202 Accepted` cho biết request được chấp nhận để xử lý về sau, không bảo đảm tác vụ thành công. Operation resource giúp client tra cứu trạng thái; webhook báo những thay đổi quan trọng nhưng có thể trễ, mất, lặp hoặc sai thứ tự.

Một tích hợp đáng tin cần **ghi nhận job bền vững**, **webhook acknowledgement sau durable inbox**, **retry có giới hạn với backoff+jitter**, **eventId ổn định để dedup**, **outbox/inbox và business idempotency**, **chữ ký/timestamp để xác minh nguồn** và **đường đối soát bằng nguồn sự thật**. Các cơ chế này hỗ trợ nhau, không thể thay thế bằng một status HTTP duy nhất.

Khi xây hợp đồng API, hãy nêu rõ **trạng thái, ngữ nghĩa 202/2xx, quy tắc retry, retry horizon, schema/version, bảo mật, tenant isolation, retention và tương thích**. Khi hai bên cùng hiểu những điều ấy, xử lý chậm và gửi lại thông báo trở thành tình huống có thể dự đoán, kiểm thử và phục hồi an toàn.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*, đặc biệt 202, status codes và `Retry-After`); RFC 9457 (*Problem Details for HTTP APIs*); RFC 9111 (*HTTP Caching*); RFC 2104 (*HMAC*); OpenAPI Specification 3.1 (đặc biệt top-level `webhooks`); CloudEvents Specification 1.0 (nếu sử dụng event envelope chuẩn); OWASP *Server-Side Request Forgery Prevention Cheat Sheet*. Các URI, event type, payload, retry schedule, chữ ký và thời hạn trong bài chỉ là ví dụ học tập; phải xác nhận theo hợp đồng và hệ thống thực tế trước khi triển khai.

