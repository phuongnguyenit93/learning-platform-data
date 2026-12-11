# Đối chiếu kết quả khi response thành công nhưng tác vụ nền thất bại

Một API có thể trả response thành công trong khi tác vụ nền do request khởi tạo lại thất bại sau đó. Đây là tình huống phổ biến ở hệ thống xử lý bất đồng bộ: request được xác thực và ghi nhận, một job hoặc message được tạo, API trả kết quả cho client, rồi worker mới thực hiện công việc với database, object storage, message broker hoặc dịch vụ bên ngoài.

Vì vậy, cần phân biệt **API đã nhận yêu cầu**, **tác vụ đã hoàn tất** và **kết quả nghiệp vụ đã được xác nhận**. HTTP 2xx chỉ mang ý nghĩa theo hợp đồng của endpoint. Với API bất đồng bộ, response 202 Accepted thường cho biết yêu cầu đã được chấp nhận để xử lý; nó không khẳng định công việc đã hoàn tất. Ngay cả khi endpoint trả 200 hoặc 201, hợp đồng vẫn có thể định nghĩa response là xác nhận việc tạo job chứ chưa phải kết quả cuối cùng.

Bài này hướng dẫn theo dõi vòng đời tác vụ nền, đối chiếu response với trạng thái job và kết quả nghiệp vụ, xử lý retry và message giao lặp, thiết kế outbox, kiểm thử failure path và thu thập bằng chứng có thể truy vết trong CI/CD.

## 1. Phân biệt acceptance, execution và completion

Một luồng bất đồng bộ thường có nhiều mốc:

| Mốc | Ý nghĩa | Bằng chứng điển hình |
|---|---|---|
| Request received | API nhận được request | Access log, request ID |
| Request validated | Request hợp lệ về cú pháp, quyền và điều kiện ban đầu | Validation result |
| Accepted | Hệ thống ghi nhận yêu cầu và cam kết xử lý theo hợp đồng | HTTP response, operation/job ID |
| Enqueued | Công việc được ghi vào queue hoặc outbox | Message ID, outbox record |
| Started | Worker bắt đầu xử lý | Job state, worker event |
| Executed | Worker đã thực hiện các bước xử lý | Step result, downstream response |
| Committed | Kết quả nghiệp vụ được lưu bền vững | Database transaction, resource version |
| Completed | Tác vụ đạt điều kiện hoàn tất được định nghĩa | Terminal job state |
| Notified | Client hoặc hệ thống gọi được thông báo kết quả | Webhook delivery hoặc event |

Các mốc này không nhất thiết nằm trong cùng transaction hoặc xảy ra cùng thời điểm. Ví dụ, API có thể lưu job và outbox record trong một transaction rồi trả 202. Worker xử lý message sau đó. Nếu dịch vụ thanh toán từ chối, job có thể chuyển sang FAILED dù API response ban đầu vẫn là 202.

Một test chỉ kiểm tra status code 2xx sẽ không phát hiện được lỗi xử lý sau acceptance. Test cần xác định mốc nào là mục tiêu và theo dõi đến mốc đó.

## 2. Response 2xx có thể đang xác nhận điều gì?

Ý nghĩa response phải được đọc từ hợp đồng API:

- **200 OK:** request được xử lý thành công theo ngữ nghĩa của endpoint. Với endpoint bất đồng bộ, API có thể dùng 200 để trả operation resource hiện tại; cần đọc rõ response body và contract.
- **201 Created:** một resource đã được tạo, ví dụ job hoặc export request. Resource được tạo không đồng nghĩa tác vụ nền đã hoàn thành.
- **202 Accepted:** request được chấp nhận để xử lý, nhưng xử lý có thể chưa bắt đầu hoặc chưa hoàn tất.
- **204 No Content:** endpoint xác nhận thao tác theo hợp đồng nhưng không trả body; nếu thao tác kích hoạt công việc nền, client cần một cơ chế khác để theo dõi.

Không suy luận trạng thái nghiệp vụ chỉ từ mã HTTP. Cần xem response body, header, operation ID, status URL và tài liệu endpoint.

Ví dụ response 202:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-8f31
Retry-After: 3
Content-Type: application/json
~~~

~~~json
{
  "operationId": "op-8f31",
  "status": "ACCEPTED",
  "statusUrl": "/operations/op-8f31"
}
~~~

Response này cho biết operation đã được tạo hoặc chấp nhận theo hợp đồng. Client cần truy vấn status URL hoặc chờ callback để biết kết quả cuối.

## 3. Mô hình vòng đời của một background job

Nên định nghĩa state machine cho job thay vì dùng một cờ boolean như `success`.

Một mô hình phổ biến:

| Trạng thái | Ý nghĩa | Có phải trạng thái kết thúc? |
|---|---|---|
| ACCEPTED | Request được chấp nhận | Không |
| QUEUED | Job đang chờ worker | Không |
| RUNNING | Worker đang xử lý | Không |
| RETRYING | Đang chờ hoặc thực hiện lần thử tiếp theo | Không |
| SUCCEEDED | Tác vụ hoàn tất theo tiêu chí | Có |
| FAILED | Tác vụ thất bại và không còn retry tự động | Có |
| PARTIAL | Chỉ một phần công việc hoàn tất | Theo policy |
| CANCELLED | Tác vụ bị hủy thành công | Có |
| EXPIRED | Quá thời hạn xử lý mà chưa hoàn tất | Có hoặc cần reconciliation |

Không phải hệ thống nào cũng cần mọi trạng thái. Quan trọng là định nghĩa chuyển trạng thái hợp lệ, trạng thái terminal, điều kiện retry và cách biểu diễn kết quả một phần.

Ví dụ chuyển trạng thái:

~~~text
ACCEPTED -> QUEUED -> RUNNING -> SUCCEEDED
                         |
                         +-> RETRYING -> RUNNING
                         |                 |
                         |                 +-> FAILED
                         |
                         +-> PARTIAL
                         |
                         +-> CANCELLED
~~~

Trạng thái RETRYING có thể được mô hình hóa như một trạng thái chờ thay vì trạng thái độc lập. Cần thống nhất để API, worker, dashboard và báo cáo dùng cùng cách hiểu.

## 4. Phân biệt job status với business resource status

Một job là yêu cầu xử lý; resource nghiệp vụ là đối tượng mà job tạo hoặc thay đổi. Hai trạng thái có liên quan nhưng không nhất thiết giống nhau.

Ví dụ, job tạo báo cáo có thể SUCCEEDED vì file được tạo và lưu trữ thành công. Resource report có trạng thái AVAILABLE. Trong khi đó, job gửi email thông báo có thể FAILED nhưng report vẫn AVAILABLE.

Tương tự, job thanh toán có thể SUCCEEDED ở bước gọi provider nhưng giao dịch nghiệp vụ vẫn PENDING nếu cần chờ settlement. Không được gộp mọi kết quả thành một trường status.

Nên xác định rõ:

- Job status: vòng đời thực thi của công việc.
- Business status: trạng thái nghiệp vụ của resource hoặc giao dịch.
- Delivery status: trạng thái gửi thông báo hoặc event.
- Cleanup status: trạng thái giải phóng dữ liệu/tài nguyên sau xử lý.

Khi một tác vụ gồm nhiều bước, ghi nhận kết quả từng bước để biết phần nào hoàn tất và phần nào thất bại.

## 5. Ví dụ luồng API trả 202 nhưng worker thất bại

Giả sử client yêu cầu xuất báo cáo lớn:

~~~http
POST /reports
Content-Type: application/json
Idempotency-Key: report-run-042
~~~

~~~json
{
  "from": "2026-11-01",
  "to": "2026-11-30",
  "format": "csv"
}
~~~

API xác thực quyền, tạo operation và trả 202:

~~~json
{
  "operationId": "op-8f31",
  "status": "ACCEPTED",
  "statusUrl": "/operations/op-8f31"
}
~~~

Worker sau đó đọc dữ liệu và tạo file. Nếu object storage từ chối ghi file, operation có thể chuyển FAILED với mã lỗi `STORAGE_WRITE_FAILED`.

Client cần nhìn thấy hai sự kiện riêng:

1. API chấp nhận request và cấp operation ID.
2. Operation thất bại trong lúc thực thi.

Không nên đổi lịch sử response ban đầu thành lỗi HTTP hồi tố. Cần lưu kết quả cuối trong operation resource và cung cấp cơ chế thông báo hoặc truy vấn.

## 6. Luồng sequence từ request đến kết quả

~~~text
Client          API          Database/Outbox       Queue        Worker       Dependency
  |              |                  |                |             |              |
  | POST /jobs   |                  |                |             |              |
  |------------->|                  |                |             |              |
  |              | validate         |                |             |              |
  |              | create job       |                |             |              |
  |              |----------------->|                |             |              |
  |              | commit job+event |                |             |              |
  |              |<-----------------|                |             |              |
  | 202 + job ID |                  |                |             |              |
  |<-------------|                  |                |             |              |
  |              |                  | publish event  |             |              |
  |              |                  |--------------->|             |              |
  |              |                  |                | deliver     |              |
  |              |                  |                |------------>|              |
  |              |                  |                |             | call         |
  |              |                  |                |             |------------->|
  |              |                  |                |             | error        |
  |              |                  |                |             |<-------------|
  |              |                  |                |             | update FAILED|
  |              |                  |                |             |              |
  | GET status   |                  |                |             |              |
  |------------->| read job state   |                |             |              |
  | FAILED       |                  |                |             |              |
  |<-------------|                  |                |             |              |
~~~

Sơ đồ cho thấy API response và worker result xuất hiện ở hai thời điểm. Nếu hệ thống không dùng outbox, bước ghi job và publish event có thể không nguyên tử; phần sau trình bày cách giảm rủi ro này.

## 7. Operation resource và status endpoint

Một API bất đồng bộ nên cung cấp cách truy vấn operation:

~~~http
GET /operations/op-8f31
~~~

Khi đang xử lý:

~~~json
{
  "operationId": "op-8f31",
  "status": "RUNNING",
  "createdAt": "2026-12-11T03:00:00Z",
  "startedAt": "2026-12-11T03:00:02Z",
  "progress": {
    "completed": 420,
    "total": 1000,
    "unit": "records"
  }
}
~~~

Khi thất bại:

~~~json
{
  "operationId": "op-8f31",
  "status": "FAILED",
  "createdAt": "2026-12-11T03:00:00Z",
  "startedAt": "2026-12-11T03:00:02Z",
  "finishedAt": "2026-12-11T03:00:18Z",
  "error": {
    "code": "STORAGE_WRITE_FAILED",
    "message": "Unable to persist generated report",
    "retryable": false
  }
}
~~~

Status endpoint nên có contract ổn định cho trạng thái, progress, timestamps, lỗi có thể hiển thị và liên kết đến resource kết quả nếu có. Không trả stack trace hoặc thông tin bí mật cho client.

Nếu status được đọc từ replica hoặc cache, trạng thái có thể cập nhật trễ. API nên định nghĩa consistency expectation và có thể cung cấp updatedAt hoặc version để client biết dữ liệu trạng thái đã cũ.

## 8. Polling và Retry-After

Polling là cách client định kỳ gọi status endpoint cho đến khi job đạt trạng thái terminal.

Một chính sách polling nên quy định:

- Khoảng chờ ban đầu.
- Backoff khi job kéo dài.
- Jitter để tránh nhiều client đồng bộ gọi cùng lúc.
- Thời hạn polling tối đa.
- Xử lý 429 hoặc 503 từ status endpoint.
- Dừng khi nhận terminal state.
- Cách xử lý khi operation ID không tồn tại hoặc đã hết retention.

Nếu response có Retry-After, client nên tuân theo giá trị đó trong giới hạn hợp đồng. Không polling liên tục mỗi vài millisecond vì có thể tạo tải lên API và database.

Ví dụ chiến lược:

~~~text
wait = min(initialDelay * 2^attempt + jitter, maxDelay)
stop when status is terminal or deadline is reached
~~~

Hết thời gian polling không có nghĩa job thất bại. Client nên phân biệt CLIENT_WAIT_TIMEOUT với trạng thái FAILED của job. Nếu client ngừng chờ, operation vẫn có thể đang chạy; cần giữ operation ID để truy vấn lại.

## 9. Webhook hoặc callback báo kết quả

Thay vì polling, hệ thống có thể gửi webhook khi job thay đổi trạng thái hoặc hoàn tất.

Một webhook event có thể gồm:

~~~json
{
  "eventId": "evt-91a2",
  "eventType": "operation.failed",
  "operationId": "op-8f31",
  "occurredAt": "2026-12-11T03:00:18Z",
  "status": "FAILED",
  "errorCode": "STORAGE_WRITE_FAILED"
}
~~~

Webhook cần có:

- Chữ ký hoặc cơ chế xác thực.
- Timestamp để chống replay theo policy.
- Event ID duy nhất.
- Retry khi endpoint nhận không phản hồi.
- Quy tắc xử lý duplicate.
- Thời gian retention và khả năng replay.
- Cơ chế đối chiếu event với status endpoint.

Webhook delivery failure không nhất thiết có nghĩa background job thất bại. Ví dụ, job đã SUCCEEDED nhưng webhook endpoint của client không phản hồi. Khi đó job status vẫn SUCCEEDED, còn delivery status là FAILED hoặc RETRYING.

Phải tách riêng lỗi xử lý nghiệp vụ và lỗi gửi thông báo.

## 10. Queue delivery và acknowledgement

Queue thường cung cấp delivery semantics như at-most-once hoặc at-least-once tùy sản phẩm và cấu hình. Với at-least-once, cùng một message có thể được giao nhiều lần.

Worker thường thực hiện:

1. Nhận message.
2. Kiểm tra message và job state.
3. Thực hiện công việc.
4. Lưu kết quả hoặc trạng thái.
5. Acknowledge message khi đã đạt điều kiện xử lý.

Nếu acknowledge trước khi lưu kết quả bền vững, worker có thể crash sau ACK và công việc bị mất. Nếu lưu kết quả rồi crash trước ACK, message có thể được giao lại. Vì vậy, consumer cần idempotency và cơ chế deduplication.

Không giả định broker bảo đảm message chỉ được xử lý đúng một lần. Cần thiết kế để một message được giao lặp không tạo side effect trùng.

## 11. Idempotency cho request và worker

Có ít nhất hai lớp idempotency:

- **Request idempotency:** client gửi lại POST do timeout hoặc mất response không tạo nhiều operation giống nhau.
- **Execution idempotency:** worker nhận lại cùng message không lặp side effect nghiệp vụ.

Request idempotency thường dùng key do client cung cấp. Server lưu key cùng request fingerprint và operation ID. Nếu key được gửi lại với payload tương đương, server trả lại operation đã tạo. Nếu cùng key nhưng payload khác, server cần từ chối theo contract.

Execution idempotency có thể dùng message ID, operation ID hoặc business key để ghi nhận step đã hoàn thành.

Ví dụ bảng deduplication:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Ghi deduplication marker và thay đổi nghiệp vụ trong cùng transaction khi cả hai nằm trong một database. Với side effect ngoài database, cần idempotency key ở provider hoặc workflow reconciliation; marker local không thể tự tạo exactly-once effect trên hệ thống ngoài.

## 12. Transactional outbox và lỗi dual-write

Một lỗi phổ biến xảy ra khi API ghi job vào database rồi publish message lên broker như hai thao tác độc lập.

Hai tình huống:

- Database commit thành công nhưng publish thất bại: job tồn tại nhưng worker không nhận được message.
- Publish thành công nhưng database rollback: worker nhận message tham chiếu đến job không tồn tại hoặc chưa được commit.

Đây là vấn đề dual-write. Transactional outbox giảm rủi ro bằng cách ghi business change và outbox event trong cùng database transaction.

~~~sql
BEGIN;

INSERT INTO operations (
    operation_id,
    status,
    created_at
) VALUES (
    :operation_id,
    'ACCEPTED',
    now()
);

INSERT INTO outbox_events (
    event_id,
    aggregate_id,
    event_type,
    payload,
    created_at
) VALUES (
    :event_id,
    :operation_id,
    'operation.requested',
    :payload,
    now()
);

COMMIT;
~~~

Một publisher riêng đọc outbox chưa được gửi, publish lên broker rồi đánh dấu đã gửi. Publisher có thể crash sau khi publish nhưng trước khi cập nhật cờ sent; event có thể được publish lại. Consumer vẫn phải idempotent.

Outbox không bảo đảm mọi bước downstream thành công. Nó bảo đảm việc ghi trạng thái nghiệp vụ ban đầu và ghi ý định phát event được commit cùng nhau trong database.

## 13. Retry, backoff và giới hạn lần thử

Retry phù hợp với lỗi tạm thời như timeout, connection reset hoặc một số lỗi 5xx. Không nên retry mọi lỗi.

Cần xác định:

- Danh sách lỗi retryable.
- Số lần thử tối đa.
- Backoff và jitter.
- Tổng thời gian tối đa của job.
- Retry-after từ dependency.
- Idempotency của operation.
- Trạng thái khi hết retry.
- Cách lưu attempt history.

Ví dụ policy:

| Lỗi | Hướng xử lý thường gặp |
|---|---|
| Validation error | Không retry; FAILED |
| Authentication/authorization | Không retry mù; cần credential hoặc quyền đúng |
| Timeout | Retry nếu operation idempotent hoặc có deduplication |
| HTTP 429 | Tôn trọng Retry-After và quota |
| HTTP 5xx | Retry có giới hạn nếu lỗi được coi là tạm thời |
| Resource not found | Tùy nghiệp vụ; có thể retry nếu eventual consistency được định nghĩa |
| Invalid message/schema | Đưa vào quarantine hoặc DLQ để điều tra |
| Database deadlock | Retry transaction có giới hạn |

Không retry vô hạn. Retry storm có thể làm dependency đang lỗi chịu tải lớn hơn và khiến thời gian phục hồi kéo dài.

## 14. Dead-letter queue và poison message

Một message có thể thất bại liên tục do payload sai, schema không tương thích hoặc lỗi nghiệp vụ không thể phục hồi. Sau số lần thử quy định, broker hoặc consumer có thể đưa message vào dead-letter queue (DLQ).

DLQ cần lưu:

- Message ID và operation ID.
- Consumer và subscription.
- Số attempt.
- Lỗi cuối cùng và thời điểm.
- Correlation ID và trace ID.
- Schema version.
- Payload đã masking hoặc tham chiếu an toàn.
- Lý do đưa vào DLQ.

DLQ không phải nơi để bỏ quên công việc. Cần quy trình phân loại, sửa dữ liệu hoặc code, replay có kiểm soát, hoặc đánh dấu FAILED cuối cùng theo chính sách.

Trước khi replay, kiểm tra side effect đã xảy ra ở attempt trước hay chưa. Replay mà không có idempotency có thể tạo giao dịch trùng.

## 15. Partial failure và workflow nhiều bước

Một job có thể gồm nhiều bước:

~~~text
Validate input
      |
      v
Read source data
      |
      v
Transform records
      |
      v
Write output
      |
      v
Publish completion event
~~~

Nếu write output thành công nhưng publish completion event thất bại, kết quả nghiệp vụ có thể đã tồn tại trong khi client chưa nhận được thông báo. Nếu bước thứ ba thất bại sau khi một số record đã được ghi, job có thể ở trạng thái PARTIAL.

Cần xác định:

- Bước nào có thể rollback.
- Bước nào có side effect không thể rollback.
- Có thể resume từ checkpoint không.
- Có cần compensation action không.
- Khi nào trạng thái là FAILED và khi nào là PARTIAL.
- Client có thể truy cập kết quả từng phần không.
- Cách reconciliation xác định trạng thái cuối.

Với workflow phân tán, Saga pattern có thể điều phối các bước và compensation. Compensation là hành động nghiệp vụ để bù trừ, không nhất thiết khôi phục trạng thái vật lý như chưa từng xảy ra.

## 16. Phân biệt lỗi xử lý với lỗi thông báo

Một luồng có thể có các kết quả độc lập:

| Job execution | Resource result | Webhook delivery | Cách diễn giải |
|---|---|---|---|
| SUCCEEDED | AVAILABLE | DELIVERED | Công việc và thông báo hoàn tất |
| SUCCEEDED | AVAILABLE | FAILED | Công việc thành công, thông báo thất bại |
| FAILED | Không có resource | DELIVERED | Công việc thất bại, client đã được thông báo |
| FAILED | PARTIAL resource | RETRYING | Công việc lỗi một phần, thông báo đang retry |
| RUNNING | Chưa có kết quả | Chưa gửi | Công việc đang xử lý |
| SUCCEEDED | AVAILABLE | DUPLICATE | Công việc thành công; webhook được giao lặp |

Không chuyển job sang FAILED chỉ vì webhook không gửi được, trừ khi contract định nghĩa notification là một phần bắt buộc của completion. Nếu notification là yêu cầu nghiệp vụ bắt buộc, biểu diễn riêng trạng thái notification và quy tắc completion rõ ràng.

## 17. Đối chiếu trạng thái API, job và dữ liệu nghiệp vụ

Khi điều tra một request thành công nhưng công việc nền thất bại, cần thu thập cùng một bộ định danh:

- Request ID.
- Operation ID hoặc Job ID.
- Message ID.
- Correlation ID.
- Trace ID.
- Business resource ID.
- Idempotency key reference.
- Run ID/Test Case ID trong môi trường kiểm thử.

Đối chiếu các lớp:

| Nguồn | Câu hỏi |
|---|---|
| API access log | Request được nhận và trả status nào? |
| API application log | Validation và operation creation có thành công? |
| Database | Operation và outbox record đã commit chưa? |
| Publisher log | Event có được publish và xác nhận không? |
| Broker | Message đã được giao, retry hoặc chuyển DLQ chưa? |
| Worker log | Worker bắt đầu và kết thúc ở bước nào? |
| Dependency log | Downstream trả response hoặc lỗi gì? |
| Business database | Kết quả nghiệp vụ có được ghi bền vững? |
| Notification log | Webhook hoặc callback có được giao không? |

Không dùng timestamp gần nhau làm bằng chứng duy nhất rằng hai log thuộc cùng request. Dùng correlation ID và operation ID để liên kết.

## 18. Xử lý timeout ở client sau khi server đã nhận request

Một tình huống khó là client timeout trước khi nhận response. Server có thể đã tạo job và trả response trên đường truyền nhưng client không nhận được.

Nếu client gửi lại POST mà không có idempotency key, server có thể tạo hai job. Cách xử lý:

1. Client gửi idempotency key duy nhất cho một ý định nghiệp vụ.
2. Server lưu key, request fingerprint và operation ID.
3. Nếu client retry cùng key và cùng payload, server trả operation hiện có.
4. Nếu key trùng nhưng payload khác, server từ chối theo contract.
5. Client dùng operation ID để theo dõi trạng thái.
6. Nếu không biết request đầu có được nhận hay chưa, client truy vấn theo key hoặc gọi endpoint tra cứu phù hợp.

Không tạo idempotency key mới mỗi lần retry cùng một ý định. Cũng không tái sử dụng key cho một thao tác nghiệp vụ khác.

## 19. Độ trễ nhất quán và trạng thái đọc cũ

Sau khi worker ghi kết quả, status endpoint có thể chưa hiển thị ngay do cache, read replica hoặc event propagation. Điều này tạo ra trạng thái tạm thời:

- Worker đã commit SUCCEEDED.
- Read replica vẫn hiển thị RUNNING.
- Webhook đã được gửi nhưng status endpoint chưa cập nhật.
- UI nhận event cũ sau event mới.

Cần có version hoặc sequence cho operation state để client bỏ qua update cũ. Timestamp có thể hỗ trợ nhưng không thay thế sequence nếu đồng hồ giữa các hệ thống lệch nhau.

Contract nên quy định:

- Mức độ trễ cập nhật trạng thái dự kiến.
- Nguồn dữ liệu authoritative.
- Thứ tự event.
- Cách xử lý event duplicate hoặc out-of-order.
- Thời hạn giữ operation status.
- Cách truy vấn kết quả cuối sau khi cache hết hạn.

Client không nên kết luận FAILED chỉ vì status chưa đổi sau một khoảng ngắn. Hết deadline polling nên được báo là trạng thái chưa xác định hoặc client wait timeout, trừ khi operation resource đã báo terminal failure.

## 20. Hủy tác vụ và race condition

Hủy job là thao tác bất đồng bộ khác. Khi client yêu cầu cancel, worker có thể đang thực hiện side effect.

Một API có thể trả 202 cho yêu cầu hủy, nhưng job chỉ chuyển CANCELLED khi worker xác nhận dừng ở điểm an toàn. Nếu tác vụ đã commit kết quả, yêu cầu hủy có thể quá muộn.

Cần định nghĩa:

- Trạng thái nào cho phép cancel.
- Cancel là best-effort hay bảo đảm.
- Worker kiểm tra cancellation token ở những điểm nào.
- Side effect đã thực hiện có được compensation không.
- Trạng thái khi cancel đến sau completion.
- API trả trạng thái của yêu cầu cancel hay trạng thái cuối của job.

Test cần kiểm tra race giữa cancel và completion, đồng thời bảo đảm không báo CANCELLED khi tác vụ đã hoàn tất không thể đảo ngược.

## 21. Kiểm thử API bất đồng bộ: các kịch bản bắt buộc

Một bộ test cần vượt qua happy path. Các tình huống nên có:

| Kịch bản | Kết quả cần xác minh |
|---|---|
| Request hợp lệ | API trả acceptance và operation ID |
| Worker hoàn tất | Job chuyển SUCCEEDED và business result tồn tại |
| Worker thất bại | Job chuyển FAILED với mã lỗi phù hợp |
| Dependency timeout | Retry theo policy, không tạo side effect trùng |
| Retry hết hạn | Terminal failure hoặc trạng thái đã định nghĩa |
| Message giao lặp | Worker xử lý idempotent |
| Worker crash trước commit | Message được retry, không mất job |
| Worker crash sau commit trước ACK | Delivery lặp không nhân đôi kết quả |
| Publish event lỗi | Outbox giữ event để publisher thử lại |
| Webhook endpoint lỗi | Job state không bị đổi sai |
| Polling đọc stale state | Client xử lý eventual consistency |
| Client retry POST | Idempotency tránh tạo operation trùng |
| Một phần bước thành công | Job báo PARTIAL hoặc compensation đúng |
| Cancel cạnh tranh completion | Trạng thái cuối nhất quán |

Mỗi test phải ghi rõ dùng mock broker, test broker, container, sandbox hay dependency thật. Bằng chứng từ mock không thay thế kiểm tra tích hợp queue hoặc provider.

## 22. Ví dụ kiểm thử end-to-end cho job bất đồng bộ

Quy trình test có thể gồm:

1. Tạo Run ID và dữ liệu nguồn riêng cho test.
2. Gửi POST với idempotency key.
3. Xác minh response acceptance và operation ID.
4. Chờ job đạt terminal state qua polling hoặc webhook.
5. Nếu FAILED, lấy error code, attempt history và correlation ID.
6. Nếu SUCCEEDED, xác minh business resource thực tế tồn tại và nội dung đúng.
7. Kiểm tra outbox/message processing và không có duplicate side effect.
8. Xác minh notification status riêng.
9. Lưu request/response, job event, worker log và business record reference.
10. Cleanup dữ liệu theo Run ID và quan hệ khóa ngoại.

Không chỉ chờ một khoảng sleep cố định rồi assert status. Dùng polling có deadline và backoff để test ổn định hơn. Khi deadline hết, report rõ job chưa terminal thay vì tự gán FAILED.

## 23. Phân loại defect theo điểm thất bại

Khi response thành công nhưng task thất bại, phân loại defect theo lớp giúp chuyển đúng nhóm xử lý:

- **API acceptance defect:** API trả acceptance dù chưa lưu operation hoặc không có bảo đảm xử lý như contract.
- **Outbox/publish defect:** operation được lưu nhưng event không được phát.
- **Queue defect:** message mất, bị route sai hoặc không được giao.
- **Worker defect:** worker không khởi động, crash hoặc xử lý sai.
- **Dependency defect:** dịch vụ ngoài từ chối hoặc timeout.
- **Data defect:** input, schema hoặc trạng thái dữ liệu không đáp ứng.
- **Persistence defect:** kết quả xử lý không được commit.
- **Notification defect:** job hoàn tất nhưng callback không được giao.
- **Reconciliation defect:** trạng thái job và trạng thái nghiệp vụ không được đồng bộ.

Defect report cần nêu request ID, operation ID, message ID, correlation ID, build, environment, thời điểm, trạng thái trước/sau, attempt và bằng chứng downstream. Tránh chỉ ghi “API trả 200 nhưng lỗi” vì chưa chỉ ra lớp nào thất bại.

## 24. Observability và chỉ số vận hành

Một hệ thống bất đồng bộ cần quan sát được toàn bộ vòng đời job. Các chỉ số hữu ích:

- Số operation được accepted theo thời gian.
- Tỷ lệ accepted-to-started.
- Tỷ lệ started-to-succeeded.
- Tỷ lệ failed và partial.
- Queue depth và tuổi message lâu nhất.
- Thời gian chờ queue.
- Thời gian xử lý worker.
- Số attempt trung bình và tỷ lệ retry.
- Số message vào DLQ.
- Outbox backlog và độ trễ publish.
- Webhook delivery success/failure.
- Thời gian từ acceptance đến terminal state.
- Số operation quá hạn chưa terminal.

Log cần có structured fields và correlation ID. Trace nên nối span API, outbox publisher, broker consumer, worker và downstream call nếu hệ thống hỗ trợ distributed tracing.

Không ghi token, secret hoặc payload nhạy cảm trong log. Dùng masking và giữ evidence theo retention policy.

## 25. Quy tắc báo cáo kết quả test

Một report tốt tách rõ:

~~~yaml
test_execution:
  run_id: RUN-2026-042
  test_case_id: ASYNC-014
  request_id: req-71c2
  operation_id: op-8f31
  correlation_id: corr-5a90

  api:
    http_status: 202
    acceptance: ACCEPTED

  job:
    final_status: FAILED
    attempts: 3
    error_code: STORAGE_WRITE_FAILED

  business_result:
    resource_created: false
    state: NOT_CREATED

  notification:
    delivery_status: DELIVERED

  evidence:
    - api-response.json
    - operation-history.json
    - worker-log-reference
    - dependency-error-reference
~~~

Đây là ví dụ minh họa. Report thực tế nên chứa liên kết evidence an toàn thay vì nhúng secret hoặc toàn bộ dữ liệu nhạy cảm.

Không gộp API acceptance thành PASS cuối cùng nếu mục tiêu test là hoàn thành nghiệp vụ. Có thể báo riêng API acceptance PASS và background processing FAIL. Test case tổng thể được đánh giá theo acceptance criteria đã định nghĩa.

## 26. Checklist trước khi đóng test run

~~~markdown
# API and asynchronous job verification checklist

## Contract and acceptance
- [ ] Đã xác định response xác nhận acceptance hay completion
- [ ] 2xx semantics và response body được đối chiếu với contract
- [ ] Operation ID, status URL và retention được định nghĩa
- [ ] Idempotency key và request fingerprint được kiểm tra

## Job lifecycle
- [ ] State machine và terminal states rõ ràng
- [ ] Job status tách khỏi business resource status
- [ ] Retry, backoff, timeout và max attempts được xác định
- [ ] Partial failure, cancellation và expiration được xử lý
- [ ] Worker crash và duplicate delivery có test

## Messaging and persistence
- [ ] Outbox hoặc cơ chế dual-write được đánh giá
- [ ] Consumer idempotency được xác minh
- [ ] ACK xảy ra sau điều kiện xử lý bền vững
- [ ] DLQ và replay có quy trình
- [ ] Business state và job state có reconciliation

## Client notification and observability
- [ ] Polling có backoff, jitter và deadline
- [ ] Webhook có authentication, retry và deduplication
- [ ] Notification failure tách khỏi job execution failure
- [ ] Request, operation, message và trace ID được liên kết
- [ ] Logs và reports không lộ secret

## Final result
- [ ] Đã xác minh business result, không chỉ HTTP response
- [ ] Đã lưu attempt history và final job state
- [ ] Evidence liên kết đúng Run ID và build
- [ ] Cleanup hoàn tất và không ảnh hưởng dữ liệu ngoài scope
~~~

Checklist cần điều chỉnh theo loại queue, mức bảo đảm delivery, workflow và yêu cầu nghiệp vụ của hệ thống.

## 27. Duy trì chất lượng kiểm thử trong CI/CD

Pipeline nên kiểm tra cả acceptance và completion:

- Unit test kiểm tra state transition, retry policy và error mapping.
- Adapter test xác minh API contract, serialization và status resource.
- Integration test dùng broker/database tương thích để kiểm tra outbox, consumer và acknowledgement.
- Contract test xác minh schema event và API giữa producer/consumer.
- End-to-end test theo dõi operation đến terminal state và xác minh business result.
- Failure injection kiểm tra worker crash, dependency timeout, message duplicate và DLQ.
- Reconciliation job phát hiện operation bị kẹt hoặc job state không khớp business state.

Các test dài cần có deadline rõ ràng, cleanup dữ liệu theo Run ID và giữ attempt history. Không dùng retry test vô hạn để che flaky behavior. Khi test fail, giữ operation ID và message reference để có thể điều tra worker sau khi test kết thúc.

Pipeline có thể chia smoke asynchronous suite và regression suite. Smoke kiểm tra một số luồng quan trọng với thời gian giới hạn; regression kiểm tra retry, duplicate, partial failure, recovery và notification. Mọi suite phải báo rõ dependency thật hay giả lập.

## 28. Nguyên tắc kết luận

Response thành công và tác vụ nền thất bại không nhất thiết là mâu thuẫn. API có thể chỉ xác nhận đã nhận hoặc tạo operation; worker thực hiện công việc sau đó và có thể thất bại do dependency, dữ liệu, queue hoặc persistence. Điều quan trọng là hợp đồng nói rõ response xác nhận điều gì và client có cách theo dõi kết quả cuối.

Báo cáo phải phân biệt API acceptance, job execution, business result và notification delivery. Mỗi lớp cần trạng thái, định danh và bằng chứng riêng. Với queue at-least-once, worker cần idempotency; với dual-write, outbox giúp bảo toàn ý định phát event; với workflow nhiều bước, cần biểu diễn partial failure và compensation.

Chuỗi truy vết cần được duy trì từ **request → acceptance → operation/job → outbox/message → worker attempts → dependency result → business commit → terminal state → client notification**. Khi mọi mốc được liên kết bằng operation ID và correlation ID, nhóm có thể giải thích chính xác vì sao response ban đầu thành công trong khi tác vụ nền thất bại, đồng thời xác minh kết quả nghiệp vụ thay vì chỉ nhìn vào HTTP status.

