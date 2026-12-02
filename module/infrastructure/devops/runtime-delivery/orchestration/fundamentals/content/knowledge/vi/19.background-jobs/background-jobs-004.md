# Thiết kế công việc lũy đẳng khi một tác vụ có thể được thực thi lại

Một tác vụ nền có thể được chạy lại khi worker crash, Pod bị thay thế, node mất kết nối, message được gửi lại hoặc Job/CronJob được controller tạo Pod thay thế. Có khi tác vụ đã ghi dữ liệu thành công nhưng worker dừng trước khi gửi xác nhận. Hệ thống điều phối và message broker không thể luôn biết chắc phần việc nghiệp vụ đã hoàn tất hay chưa.

Vì vậy, thiết kế một background job cần giả định rằng cùng một công việc có thể được giao nhiều lần. **Tính lũy đẳng (idempotency)** bảo đảm việc thực thi lặp lại không tạo thêm tác động nghiệp vụ ngoài kết quả mong muốn. Đây là cơ sở để dùng retry, tự phục hồi và scale worker mà không làm nhân đôi đơn hàng, thanh toán, email hoặc dữ liệu.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học vận hành workload trên Kubernetes qua Job, CronJob và các worker chạy liên tục. Bài này tập trung vào cách xác định một công việc logic, lưu dấu kết quả xử lý một cách nguyên tử, phối hợp với hệ thống ngoài, xử lý retry và thiết kế job an toàn khi chạy đồng thời hoặc được phát lại.

## 1. Vì sao một tác vụ nền có thể chạy nhiều lần?

Tác vụ nền thường được kích hoạt bởi queue, scheduler, sự kiện hoặc controller. Worker nhận việc, thực hiện side effect rồi gửi xác nhận. Giữa các bước đó có thể xảy ra lỗi:

- Worker ghi dữ liệu thành công rồi crash trước khi ack message.
- Worker gửi request đến dịch vụ thanh toán; dịch vụ đã xử lý nhưng response bị mất.
- Pod bị evict hoặc node bị drain khi đang xử lý batch.
- Job Pod thất bại và Job controller tạo Pod khác để thử lại.
- CronJob controller có thể tạo nhiều hơn một Job cho một thời điểm lịch trong một số tình huống, hoặc không tạo Job cho một thời điểm khác.
- Người vận hành replay message hoặc chạy lại Job để khôi phục dữ liệu.
- Broker giao lại message khi consumer mất kết nối hoặc không ack trong thời hạn.

Một ví dụ phổ biến:

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W as Worker
    participant D as Database
    Q->>W: Message tạo hóa đơn
    W->>D: Ghi hóa đơn
    D-->>W: Commit thành công
    Note over W: Worker crash trước khi ack
    Q->>W: Gửi lại message
    W->>D: Thử ghi hóa đơn lần nữa
~~~

Nếu lần thứ hai tạo một hóa đơn mới, khách hàng bị tính phí hoặc ghi nhận công việc hai lần. Worker không thể suy ra rằng lần trước thất bại chỉ vì nó không nhận được response hoặc không kịp ack.

### At-least-once, at-most-once và exactly-once

| Mô hình giao nhận | Ý nghĩa | Đánh đổi |
|---|---|---|
| At-most-once | Một message không được giao lại sau khi đã chuyển giao theo cơ chế đó | Có thể mất công việc nếu consumer lỗi trước khi xử lý xong |
| At-least-once | Message được giao lại cho đến khi được xác nhận hoặc hết chính sách retry | Có thể xử lý trùng |
| Exactly-once effect | Tác động nghiệp vụ chỉ được ghi nhận một lần trong phạm vi được bảo vệ | Cần transaction, deduplication hoặc idempotency ở nơi tạo side effect; không tự có chỉ nhờ broker |

Nhiều queue và hệ thống xử lý nền chọn at-least-once vì ưu tiên không mất việc. Ứng dụng cần chịu được message lặp. Cụm từ “exactly-once” thường chỉ đúng trong một phạm vi kỹ thuật cụ thể, chẳng hạn transaction giữa broker và state store có hỗ trợ; nó không tự bảo đảm một email, cuộc gọi API hoặc giao dịch ở hệ thống ngoài chỉ xảy ra đúng một lần.

## 2. Tính lũy đẳng là gì?

Một thao tác lũy đẳng có thể được thực hiện nhiều lần với cùng một đầu vào logic mà trạng thái hoặc tác động nghiệp vụ cuối cùng không bị nhân lên.

Ở mức hàm, có thể hình dung:

~~~text
f(f(x)) = f(x)
~~~

Trong ứng dụng, điều cần bảo đảm là **một công việc logic có một kết quả nghiệp vụ**, dù worker thử thực hiện nhiều lần.

Ví dụ:

| Thao tác | Có lũy đẳng tự nhiên không? | Cách làm an toàn |
|---|---|---|
| Đặt trạng thái đơn hàng thành SHIPPED | Thường có nếu chỉ là phép gán cùng trạng thái | Dùng update có điều kiện theo trạng thái/version |
| Tăng số dư thêm 100 | Không; mỗi lần chạy tăng thêm 100 | Gắn transaction với operation ID duy nhất |
| Tạo hóa đơn mới | Không nếu mỗi lần tạo ID mới | Dùng business key/unique constraint hoặc idempotency key |
| Xóa một tài nguyên theo ID | Trạng thái cuối thường lũy đẳng | Xử lý not found như kết quả phù hợp; kiểm tra side effect phụ |
| Gửi email | Không; gửi lại có thể gửi thêm email | Dùng notification ID, deduplication hoặc API provider có idempotency |
| Ghi đè một object tại key cố định | Có thể, nếu nội dung và version mong muốn giống nhau | Dùng object key ổn định, checksum và điều kiện version |

Một endpoint HTTP dùng phương thức PUT thường được thiết kế theo ngữ nghĩa lũy đẳng, trong khi POST thường tạo một hành động mới. Tuy nhiên, tính lũy đẳng phụ thuộc semantics của API và cách lưu trạng thái, không chỉ phụ thuộc tên HTTP method.

### Idempotency không có nghĩa là bỏ qua mọi lần chạy sau

Một lần chạy lại có thể cần tiếp tục phần chưa hoàn tất. Ví dụ, job gửi 10.000 hóa đơn có thể đã xử lý xong 6.000 hóa đơn trước khi bị dừng. Worker mới cần bỏ qua 6.000 mục đã hoàn tất và xử lý phần còn lại. Không nên đánh dấu cả batch thành công chỉ vì một số mục đã hoàn tất.

## 3. Xác định danh tính của một công việc logic

Idempotency bắt đầu từ việc xác định hai lần giao việc có phải cùng một công việc hay không. Cần tạo một khóa ổn định đại diện cho **ý định nghiệp vụ**, không đại diện cho một lần chạy của Pod.

Ví dụ:

- Thanh toán: payment-intent-8f31.
- Gửi thông báo cho một sự kiện: notification-evt-2048.
- Tạo hóa đơn cho tenant và kỳ kế toán: tenant-42:invoice:2026-11.
- Xử lý một bản ghi trong batch: batch-2026-11-30:item-000184.
- Đồng bộ một object: source-system:object-id:source-version.

### Khóa phải ổn định qua retry

Không tạo idempotency key mới mỗi khi worker bắt đầu. Nếu mỗi retry dùng một key mới, hệ thống sẽ xem đó là một công việc khác và vẫn thực hiện side effect lần nữa.

Không dùng Pod UID, container ID, process ID, retry attempt hoặc timestamp của lần chạy làm khóa chính cho nghiệp vụ. Những giá trị này thay đổi khi workload được thay thế.

Khóa thường được tạo từ:

- ID nghiệp vụ do hệ thống nguồn cấp.
- ID event hoặc message ổn định.
- ID batch và ID từng item.
- Tenant/customer cùng loại operation và kỳ xử lý.
- Phiên bản ý định nghiệp vụ khi cùng một đối tượng cần được xử lý lại có chủ đích.

### Phạm vi khóa

Khóa cần được duy nhất trong đúng phạm vi. Một khóa 123 có thể trùng giữa hai tenant hoặc giữa hai loại operation. Có thể định danh bằng bộ ba:

~~~text
scope = tenant_id + operation_type + idempotency_key
~~~

Nếu người dùng gửi lại cùng key nhưng payload khác, hệ thống cần phát hiện xung đột. Lưu fingerprint/hash của payload đã chuẩn hóa để so sánh. Không được âm thầm trả kết quả cũ cho một yêu cầu khác nội dung.

### Thời gian lưu khóa

Deduplication record phải tồn tại ít nhất trong khoảng thời gian message, client hoặc người vận hành có thể replay công việc. Nếu xóa record quá sớm, một message cũ được gửi lại sẽ trở thành “mới” và tạo side effect lần nữa.

Với tác vụ tài chính hoặc dữ liệu có thời hạn lưu trữ dài, có thể cần giữ business operation ID hoặc unique constraint lâu dài, ngay cả khi cache idempotency đã hết hạn. TTL là quyết định nghiệp vụ và vận hành, không chỉ là cách dọn bảng.

## 4. Dùng database để bảo đảm chỉ ghi nhận một lần

Nếu side effect và idempotency record nằm trong cùng database, có thể dùng transaction và unique constraint để biến thao tác deduplication thành một phần của transaction nghiệp vụ.

### Bảng lưu idempotency record

Ví dụ schema minh họa theo PostgreSQL:

~~~sql
CREATE TABLE idempotency_record (
    tenant_id       TEXT NOT NULL,
    operation_type  TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash    TEXT NOT NULL,
    status          TEXT NOT NULL,
    result_ref      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at    TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
~~~

Khóa chính ngăn hai transaction cùng tạo record cho cùng một công việc logic. request_hash giúp phát hiện trường hợp key bị tái sử dụng cho payload khác. result_ref lưu ID kết quả hoặc tham chiếu đến kết quả đã tạo.

### Transaction cho side effect trong cùng database

Quy trình khái quát:

1. Bắt đầu transaction.
2. Thử insert idempotency key với unique constraint.
3. Nếu insert thành công, thực hiện cập nhật nghiệp vụ.
4. Lưu kết quả và đánh dấu operation hoàn tất.
5. Commit transaction.
6. Nếu key đã tồn tại, đọc record hiện có; kiểm tra request hash và trả lại kết quả trước đó.

Ví dụ SQL theo cú pháp PostgreSQL:

~~~sql
BEGIN;

INSERT INTO idempotency_record (
    tenant_id, operation_type, idempotency_key, request_hash, status
)
VALUES (
    'tenant-42', 'create-invoice', 'invoice-2026-11', 'sha256:abc...', 'PROCESSING'
)
ON CONFLICT DO NOTHING
RETURNING idempotency_key;

-- Ứng dụng chỉ chạy các câu lệnh tiếp theo nếu RETURNING trả về một dòng.
-- Nếu không có dòng, bỏ qua side effect và đọc record đã tồn tại.
INSERT INTO invoice (tenant_id, invoice_period, amount)
VALUES ('tenant-42', '2026-11', 1250000);

UPDATE idempotency_record
SET status = 'SUCCEEDED',
    result_ref = 'invoice-9001',
    completed_at = now()
WHERE tenant_id = 'tenant-42'
  AND operation_type = 'create-invoice'
  AND idempotency_key = 'invoice-2026-11';

COMMIT;
~~~

Đoạn SQL chỉ minh họa nhánh transaction đã insert được key; ứng dụng phải kiểm tra kết quả RETURNING. Nếu không insert được vì key đã tồn tại, ứng dụng đọc record hiện tại, so sánh request_hash và trả kết quả đã lưu hoặc xử lý trạng thái đang chạy theo chính sách. Không chạy phần insert invoice khi transaction không sở hữu key.

Vì record, thay đổi nghiệp vụ và kết quả được commit cùng transaction, crash trước commit sẽ rollback cả ba. Crash sau commit nhưng trước ack message sẽ khiến message được giao lại; lần xử lý sau thấy key đã tồn tại và không tạo invoice thứ hai.

### Xử lý hai worker đến đồng thời

Hai worker có thể nhận cùng message gần như cùng lúc. Kiểm tra kiểu “SELECT trước, nếu chưa có thì INSERT” không đủ an toàn vì cả hai có thể cùng thấy chưa có record. Unique constraint hoặc một thao tác claim nguyên tử phải là trọng tài cuối cùng.

Nếu insert của worker thứ hai bị xung đột, nó phải đọc record của worker thắng cuộc và tuân theo trạng thái:

- SUCCEEDED: trả lại kết quả đã có, không thực hiện side effect.
- PROCESSING: chờ, kiểm tra lease hoặc lên lịch retry sau; không tự chạy song song.
- FAILED_PERMANENT: không retry tự động; đưa lỗi ra luồng xử lý cần người can thiệp.
- FAILED_RETRYABLE: chỉ claim lại theo cơ chế atomic/lease và chính sách retry.

Không dựa vào mutex trong RAM hoặc cache cục bộ để chống trùng giữa nhiều Pod. Những khóa đó không được chia sẻ và mất khi process restart.

## 5. Phân biệt trạng thái đang xử lý và đã hoàn tất

Với tác vụ ngắn mà side effect nằm trong cùng transaction database, trạng thái PROCESSING có thể chỉ tồn tại bên trong transaction và chỉ trạng thái SUCCEEDED được commit. Với tác vụ dài hoặc có bước gọi hệ thống ngoài, cần lưu trạng thái xử lý qua nhiều transaction.

Một state machine đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PROCESSING
    PROCESSING --> SUCCEEDED
    PROCESSING --> RETRYABLE_FAILED
    RETRYABLE_FAILED --> PROCESSING
    PROCESSING --> PERMANENT_FAILED
    SUCCEEDED --> [*]
    PERMANENT_FAILED --> [*]
~~~

Record xử lý dài có thể gồm:

- operation_id: ID logic ổn định.
- status: trạng thái hiện tại.
- attempt_count: số lần đã thử.
- lease_owner: worker đang giữ quyền xử lý.
- lease_expires_at: thời điểm lease hết hạn.
- fencing_token: số phiên bản tăng dần mỗi lần claim.
- last_error_code: mã lỗi cuối cùng đã chuẩn hóa.
- result_ref: tham chiếu kết quả nếu thành công.

Worker cần claim bằng cập nhật có điều kiện, ví dụ chỉ claim nếu trạng thái là RECEIVED/RETRYABLE_FAILED hoặc lease cũ đã hết hạn. Không chỉ đọc rồi cập nhật riêng rẽ.

### Lease và fencing token

Lease cho phép worker khác tiếp quản công việc khi worker cũ biến mất. Nhưng worker cũ có thể vẫn tiếp tục chạy sau khi mất kết nối và không biết lease đã hết hạn. Khi đó hai worker có thể cùng tạo side effect.

Fencing token là số tăng dần gắn với mỗi lần claim. Hệ thống đích kiểm tra token và từ chối thao tác từ worker có token cũ. Nếu không có fencing ở nơi nhận side effect, lease một mình không bảo đảm loại bỏ mọi thao tác muộn.

Với tác vụ dài, mỗi bước nên ghi tiến độ hoặc checkpoint bền vững. Worker mới đọc checkpoint và tiếp tục từ phần chưa hoàn tất, đồng thời vẫn phải xử lý an toàn trường hợp một bước cuối đã hoàn tất nhưng checkpoint chưa kịp cập nhật.

## 6. Consumer message: commit trước, ack sau

Với queue có cơ chế ack, thứ tự thường an toàn là:

1. Nhận message.
2. Kiểm tra hoặc tạo inbox/dedup record.
3. Thực hiện side effect trong transaction.
4. Commit transaction.
5. Ack message.

Nếu ack trước commit rồi worker crash, broker nghĩ message đã hoàn tất và không gửi lại, trong khi dữ liệu nghiệp vụ có thể chưa được ghi. Nếu commit trước ack rồi worker crash, broker có thể gửi lại message; deduplication giúp lần sau không lặp side effect.

### Inbox pattern

Inbox table lưu ID event mà consumer đã xử lý. Event ID cần ổn định qua redelivery.

~~~sql
CREATE TABLE processed_message (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Trong cùng transaction:

- Insert (consumer_name, event_id) với unique constraint.
- Nếu insert thành công, áp dụng thay đổi nghiệp vụ.
- Nếu key đã tồn tại, bỏ qua side effect và ack message.
- Commit rồi mới ack.

Inbox record và side effect phải ở cùng transaction store. Nếu lưu record ở một database rồi cập nhật nghiệp vụ ở database khác mà không có distributed transaction hoặc giao thức nhất quán, crash vẫn có thể tạo khoảng hở.

### Outbox pattern cho producer

Một service có thể commit dữ liệu nghiệp vụ nhưng crash trước khi publish event. Transactional outbox giải quyết bằng cách ghi cả dữ liệu nghiệp vụ và outbox event trong cùng transaction:

~~~mermaid
flowchart TD
    A["Application request"] --> T["Database transaction"]
    T --> B["Business state"]
    T --> O["Outbox event with stable ID"]
    B --> C["Commit"]
    O --> C
    C --> P["Outbox publisher"]
    P --> Q["Message broker"]
    Q --> I["Consumer inbox / dedup"]
    I --> D["Consumer business transaction"]
~~~

Publisher có thể gửi event thành công rồi crash trước khi đánh dấu outbox row đã publish. Khi chạy lại, publisher gửi event lần nữa. Vì vậy consumer vẫn cần inbox/deduplication. Outbox bảo đảm event không bị quên giữa database commit và publish; nó không làm broker delivery hoặc consumer side effect tự động exactly-once.

## 7. Side effect ở hệ thống ngoài database

Transaction database không thể tự rollback một request đã được hệ thống ngoài xử lý. Ví dụ worker gọi API thanh toán, nhà cung cấp đã trừ tiền nhưng response timeout. Worker không biết giao dịch đã thành công hay chưa.

Các lựa chọn:

### Dùng idempotency key của nhà cung cấp

Nếu API thanh toán hỗ trợ idempotency key, gửi cùng một key cho mọi lần retry của cùng payment intent. Nhà cung cấp có thể trả lại kết quả đã ghi nhận thay vì tạo giao dịch mới.

Key phải được tạo từ payment intent/business operation ID, không phải attempt ID. Lưu lại provider reference và trạng thái phản hồi để có thể đối soát.

### Query trạng thái trước khi thử lại

Nếu provider không hỗ trợ idempotency key, tìm API truy vấn theo merchant reference hoặc transaction reference. Khi response timeout, kiểm tra trạng thái trước khi gửi lệnh tạo giao dịch lần nữa.

Nếu không thể xác định chắc chắn trạng thái, chuyển operation sang trạng thái cần reconciliation thay vì retry mù.

### Saga và compensation

Một workflow gồm nhiều hệ thống có thể dùng saga: mỗi bước có một hành động nghiệp vụ và hành động bù trừ tương ứng. Ví dụ, giữ chỗ hàng trước, thanh toán sau; nếu thanh toán thất bại, giải phóng chỗ hàng. Compensation không phải rollback vật lý hoàn hảo; nó là một nghiệp vụ mới giúp đưa hệ thống về trạng thái chấp nhận được.

### Email, webhook và thông báo

Gửi email không tự nhiên lũy đẳng. Nếu provider không hỗ trợ deduplication, có thể xảy ra trường hợp email đã được gửi nhưng worker timeout trước khi ghi nhận thành công. Cần dùng notification ID, provider message ID, webhook delivery ID và reconciliation. Cần chấp nhận rằng với một số provider, không thể chứng minh tuyệt đối email chỉ được gửi một lần.

## 8. Thiết kế retry có giới hạn

Retry phù hợp với lỗi tạm thời như timeout mạng, rate limit hoặc dependency đang phục hồi. Retry không sửa được lỗi nghiệp vụ vĩnh viễn.

### Phân loại lỗi

| Nhóm lỗi | Ví dụ | Hành động |
|---|---|---|
| Transient | Connection reset, timeout, service unavailable | Retry có backoff và giới hạn |
| Throttling | HTTP 429, broker quota | Tôn trọng Retry-After nếu có, giảm tốc độ |
| Permanent/business | Payload sai, tài khoản không tồn tại, trạng thái không cho phép | Đánh dấu thất bại vĩnh viễn hoặc đưa vào luồng xử lý thủ công |
| Conflict/concurrent | Một worker khác đang giữ lease hoặc key đã được xử lý | Đọc trạng thái hiện tại, chờ hoặc deduplicate |
| Unknown outcome | Request ngoài hệ thống timeout sau khi gửi | Query trạng thái hoặc retry bằng cùng idempotency key |

### Exponential backoff và jitter

Tăng thời gian chờ giữa các lần retry và thêm jitter để các worker không đồng loạt gọi lại dependency:

~~~text
delay = random(0, min(max_delay, base_delay * 2^attempt))
~~~

Giới hạn số lần thử, tổng thời gian xử lý và tốc độ retry. Một retry budget giúp tránh việc retry chiếm hết tài nguyên của worker hoặc tạo tải lớn hơn lên dependency đang lỗi.

Không retry không giới hạn trong một vòng lặp nóng. Không retry mọi lỗi HTTP giống nhau. Với thao tác có side effect, chỉ retry khi có idempotency/deduplication hoặc đã xác minh lần trước chưa tạo hiệu ứng.

### Dead-letter queue và poison message

Một message luôn thất bại có thể làm worker retry mãi và chặn backlog. Sau số lần thử hoặc thời hạn quy định, đưa message vào dead-letter queue (DLQ) kèm metadata:

- Event ID và operation ID.
- Số lần thử và thời điểm lỗi.
- Mã lỗi đã chuẩn hóa.
- Consumer/version đã xử lý.
- Correlation ID và tham chiếu payload an toàn.

Không ghi secret hoặc dữ liệu cá nhân nhạy cảm vào DLQ nếu không cần. Replay từ DLQ phải giữ nguyên operation/event ID nếu đó vẫn là cùng một công việc logic. Nếu cố ý tạo một lần xử lý nghiệp vụ mới, cần tạo business operation/version mới có kiểm soát.

## 9. Kubernetes Job và CronJob cũng cần idempotency

Kubernetes Job tạo Pod để hoàn thành một hoặc nhiều task. Khi Pod thất bại, Job controller có thể tạo Pod khác theo chính sách retry. Trong một số tình huống, cùng một chương trình có thể được khởi chạy nhiều lần; không nên dựa vào giả định một Job chỉ tạo đúng một lần tác động nghiệp vụ.

### Job

Các trường thường dùng:

| Trường | Vai trò |
|---|---|
| completions | Số completion thành công cần đạt |
| parallelism | Số Pod có thể chạy đồng thời |
| backoffLimit | Giới hạn số lần retry khi Pod thất bại theo cơ chế Job |
| activeDeadlineSeconds | Giới hạn tổng thời gian Job được phép hoạt động |
| restartPolicy | Chính sách restart container trong Pod; Job thường dùng Never hoặc OnFailure |
| completionMode: Indexed | Gán index cho từng completion để chia công việc ổn định |
| ttlSecondsAfterFinished | Thời gian giữ Job đã hoàn tất trước khi controller dọn tài nguyên |

Ví dụ Job xử lý batch:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-batch-2026-11
spec:
  completions: 10
  parallelism: 3
  completionMode: Indexed
  backoffLimit: 5
  activeDeadlineSeconds: 3600
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: registry.example.com/invoice-worker:1.8.0
          env:
            - name: BATCH_ID
              value: "invoice-batch-2026-11"
~~~

Ví dụ có 10 completion và tối đa 3 Pod chạy đồng thời. Worker có thể dùng batch ID và completion index để xác định phần việc. Cần bảo đảm mỗi index ánh xạ đến một partition ổn định và thao tác cho partition đó có idempotency key riêng. ttlSecondsAfterFinished chỉ dọn Job resource; nó không phải thời hạn lưu deduplication record nghiệp vụ.

### Indexed Job và khóa theo từng phần việc

Với completionMode Indexed, mỗi completion có một index ổn định trong phạm vi Job. Có thể tạo key:

~~~text
idempotency_key = batch_id + ":" + completion_index + ":" + operation_version
~~~

Nếu một Pod xử lý index 4 bị lỗi, Pod khác có thể chạy lại index 4. Khóa vẫn giống nhau nên side effect đã commit trước đó không bị lặp. Nếu batch cần được chạy lại có chủ đích với logic mới, tăng operation_version hoặc tạo batch ID mới theo quy tắc nghiệp vụ.

### CronJob

CronJob tạo Job theo lịch, nhưng việc lập lịch là gần đúng. Trong một số tình huống, controller có thể tạo hai Job cho một thời điểm hoặc không tạo Job cho thời điểm đó. Vì vậy, tác vụ theo lịch cũng phải idempotent.

concurrencyPolicy điều khiển Job có được chạy chồng lấn:

| Giá trị | Hành vi | Điều không được bảo đảm |
|---|---|---|
| Allow | Cho phép các Job chạy đồng thời | Hai lần lịch có thể xử lý cùng dữ liệu |
| Forbid | Bỏ qua lần lịch mới nếu Job trước vẫn đang chạy | Không bảo đảm mỗi lịch được thực hiện bù về sau |
| Replace | Thay Job đang chạy bằng Job mới | Side effect đã commit bởi Job cũ không tự được hoàn tác |

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-settlement
spec:
  schedule: "15 2 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 900
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 4
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: settlement
              image: registry.example.com/settlement:2.1.0
~~~

Tác vụ quyết toán nên tạo operation ID theo kỳ nghiệp vụ, ví dụ settlement:2026-12-02, thay vì dựa vào tên Pod hoặc thời điểm Pod bắt đầu. Nếu CronJob bị tạo lặp, database unique constraint hoặc idempotency record ngăn quyết toán kỳ đó được ghi hai lần. Trường timeZone được hỗ trợ trên các phiên bản Kubernetes hiện đại (ổn định từ v1.27); với cluster cũ hơn, cần kiểm tra cách controller manager diễn giải múi giờ của lịch.

Forbid chỉ giúp tránh một số trường hợp overlap do lịch của cùng CronJob; nó không thay thế khóa nghiệp vụ và deduplication. Replace có thể dừng Pod khi đang xử lý, vì vậy job cũ phải có khả năng bị retry mà không lặp side effect.

## 10. Chống trùng khi chạy song song

Idempotency và concurrency control giải quyết hai vấn đề liên quan nhưng khác nhau:

- Idempotency ngăn một công việc logic tạo tác động lặp khi được thực thi lại.
- Concurrency control ngăn hai worker đồng thời làm hỏng dữ liệu hoặc tranh chấp cùng một tài nguyên.

Các cách thường dùng:

- Unique constraint trên business key hoặc operation ID.
- Atomic claim bằng transaction hoặc compare-and-swap.
- Lease có thời hạn kèm fencing token.
- Partitioning theo tenant, account hoặc key để chỉ một worker xử lý một nhóm tại một thời điểm.
- Optimistic concurrency bằng version column.
- Serial queue cho các operation cần thứ tự.

Ví dụ cập nhật số dư:

~~~sql
UPDATE account
SET balance = balance + 100,
    version = version + 1
WHERE account_id = 'acct-42'
  AND version = 17;
~~~

Điều kiện version ngăn ghi đè trên một phiên bản dữ liệu đã thay đổi, nhưng tự nó chưa chống được retry sau khi transaction đã commit. Cần gắn update với operation ID duy nhất trong cùng transaction để một yêu cầu không tăng số dư lần thứ hai.

Không dùng thời gian bắt đầu hoặc thứ tự nhận message làm cơ chế duy nhất để quyết định operation nào mới hơn. Message có thể đến sai thứ tự; nếu nghiệp vụ yêu cầu thứ tự, hãy dùng sequence/version do nguồn dữ liệu có thẩm quyền cấp.

## 11. Tác vụ batch: checkpoint theo từng item

Một batch lớn thường không nên chỉ có một cờ completed cho toàn bộ batch. Nếu worker bị dừng ở giữa, cần biết item nào đã hoàn tất.

Ví dụ bảng trạng thái:

~~~sql
CREATE TABLE batch_item (
    batch_id       TEXT NOT NULL,
    item_id        TEXT NOT NULL,
    status         TEXT NOT NULL,
    result_ref     TEXT,
    completed_at   TIMESTAMPTZ,
    PRIMARY KEY (batch_id, item_id)
);
~~~

Mỗi item được claim và hoàn tất bằng transaction. Key (batch_id, item_id) giúp worker mới nhận ra item đã xử lý. Nếu một item gọi dịch vụ ngoài, cần lưu provider reference và dùng idempotency key của provider.

Checkpoint chỉ nên tiến qua một item sau khi side effect của item đó đã được xác nhận theo quy tắc nghiệp vụ. Nếu checkpoint tiến trước, lỗi có thể khiến item bị bỏ qua. Nếu checkpoint tiến sau, item có thể được chạy lại và phải idempotent.

Với batch có thứ tự, lưu cursor/sequence cùng trạng thái commit. Với batch độc lập, có thể chia partition và xử lý song song. Cần giới hạn parallelism để không vượt capacity của database hoặc dịch vụ ngoài.

## 12. Graceful shutdown và khả năng tiếp tục công việc

Worker có thể nhận SIGTERM khi Deployment scale down, node drain hoặc Job Pod bị kết thúc. Ứng dụng nên:

1. Ngừng nhận message hoặc item mới.
2. Hoàn tất công việc đang xử lý nếu còn đủ thời gian.
3. Commit side effect và checkpoint.
4. Ack message sau commit.
5. Nếu không thể hoàn tất, để message được giao lại hoặc giải phóng lease an toàn.
6. Đóng connection và thoát trước khi hết termination grace period.

Không ack message chỉ vì worker bắt đầu shutdown. Nếu worker ack rồi bị kill trước commit, message có thể bị mất khỏi luồng xử lý. Ngược lại, nếu commit xong nhưng chưa ack, redelivery là bình thường và deduplication phải xử lý được.

Nếu queue dùng visibility timeout hoặc lease cho message, thời gian xử lý phải gia hạn lease khi cần. Worker bị treo có thể mất quyền sở hữu message trong khi vẫn tiếp tục chạy; fencing hoặc idempotency ở side effect store ngăn worker cũ ghi kết quả muộn.

## 13. Quan sát và vận hành job lũy đẳng

Một hệ thống có idempotency tốt vẫn cần metrics và log để phát hiện lỗi, retry bất thường hoặc deduplication tăng cao.

### Metrics hữu ích

| Metric | Ý nghĩa |
|---|---|
| jobs_started_total | Số lần worker bắt đầu xử lý |
| jobs_succeeded_total | Số công việc hoàn tất |
| jobs_failed_total | Số công việc thất bại |
| jobs_retried_total | Số lần retry |
| jobs_deduplicated_total | Số lần nhận diện công việc đã xử lý |
| job_duration_seconds | Thời gian xử lý |
| queue_oldest_message_age_seconds | Tuổi message cũ nhất |
| dead_letter_messages | Số message trong DLQ |
| idempotency_conflicts_total | Số key được dùng lại với payload khác |
| lease_expirations_total | Số lần lease hết hạn trước khi hoàn tất |

Không gắn idempotency key, user ID hoặc event ID có cardinality cao vào metric label. Đưa chúng vào log/trace có kiểm soát để truy vết.

### Log và trace

Mỗi lần xử lý nên ghi:

- operation_id hoặc event ID đã che dữ liệu nhạy cảm.
- job_name, job_run_id, Pod name và attempt number.
- Consumer/worker version.
- Trạng thái trước và sau.
- Thời gian bắt đầu, kết thúc và mã lỗi.
- Provider reference nếu có side effect ngoài.

Attempt number hữu ích cho điều tra nhưng không được dùng làm idempotency key. Một operation có thể có nhiều attempt nhưng chỉ có một business effect.

### Đối soát

Với thanh toán, quyết toán hoặc đồng bộ quan trọng, cần job reconciliation định kỳ:

- So sánh operation đã ghi trong hệ thống nội bộ với trạng thái provider.
- Tìm operation PROCESSING quá lâu hoặc lease đã hết hạn.
- Phát hiện outbox chưa publish và inbox bất thường.
- Kiểm tra batch item còn pending sau deadline.
- Đưa các trường hợp không xác định vào hàng đợi điều tra.

Đối soát là lớp bảo vệ cuối khi response bị mất hoặc hệ thống ngoài có trạng thái không thể xác định ngay.

## 14. Kiểm thử tính lũy đẳng

Đừng chỉ kiểm tra job chạy thành công một lần. Cần thử các điểm crash và giao nhận trùng.

1. Gửi cùng event hai lần liên tiếp; kết quả nghiệp vụ chỉ được ghi một lần.
2. Gửi cùng idempotency key đồng thời từ hai worker; unique constraint chỉ cho một transaction thực hiện side effect.
3. Crash trước transaction commit; lần retry phải thực hiện được.
4. Crash sau commit nhưng trước ack; lần redelivery không tạo side effect thứ hai.
5. Provider đã xử lý request nhưng response timeout; retry cùng provider key phải trả cùng kết quả hoặc query được trạng thái.
6. Dùng cùng key với payload khác; hệ thống phải báo conflict.
7. Dừng Pod giữa batch; worker mới chỉ xử lý phần còn lại và không bỏ sót item.
8. Cho hai CronJob run overlap; operation ID theo kỳ ngăn xử lý trùng.
9. Để lease hết hạn trong khi worker cũ vẫn chạy; fencing token ngăn worker cũ ghi kết quả muộn.
10. Replay message từ DLQ; giữ nguyên event ID để deduplication vẫn có hiệu lực.

### Tiêu chí chấp nhận

- Số operation nghiệp vụ duy nhất bằng số operation hợp lệ cần thực hiện.
- Retry không làm tăng số hóa đơn, thanh toán hoặc thông báo ngoài ý muốn.
- Không mất công việc khi worker dừng trước commit.
- Message chỉ được ack sau khi kết quả đã bền vững.
- Operation không xác định được trạng thái được chuyển sang reconciliation, không retry mù.
- Job và CronJob có thể chạy lại mà không làm sai dữ liệu.

## 15. Những nhầm lẫn thường gặp

**“Job có một completion nên chương trình chỉ chạy đúng một lần.”** Job controller có thể tạo Pod thay thế và chương trình có thể được khởi chạy lại trong các tình huống lỗi. Tác vụ cần idempotency ở tầng nghiệp vụ.

**“Broker exactly-once nghĩa là API thanh toán chỉ bị gọi một lần.”** Bảo đảm của broker không tự bao phủ transaction tại database và side effect ở hệ thống ngoài. Cần idempotency key hoặc reconciliation tại nơi thực hiện side effect.

**“SELECT trước rồi INSERT là đủ chống trùng.”** Hai worker có thể cùng SELECT khi chưa có record. Dùng unique constraint hoặc atomic claim để xử lý race condition.

**“Mỗi lần retry nên tạo idempotency key mới.”** Làm vậy khiến cùng một operation bị coi là công việc mới. Key phải ổn định qua các attempt.

**“Có lease là không thể có hai worker cùng chạy.”** Worker cũ có thể tiếp tục sau khi lease hết hạn. Fencing token hoặc kiểm tra ownership ở nơi ghi dữ liệu giúp từ chối thao tác cũ.

**“Ack message trước rồi xử lý sau để tránh nhận trùng.”** Worker crash sau ack có thể làm mất công việc. Commit side effect trước, ack sau; dùng inbox để chịu redelivery.

**“CronJob concurrencyPolicy Forbid bảo đảm không chạy trùng.”** Nó chỉ kiểm soát một số trường hợp overlap do controller quản lý; không thay thế operation key, unique constraint hoặc deduplication.

**“Xóa Job đã hoàn tất là xóa lịch sử idempotency.”** Job resource và business deduplication record là hai loại dữ liệu khác nhau. TTL của Job không nên làm mất dấu operation cần chống replay.

**“Gửi email hoặc webhook có thể retry an toàn như update database.”** Dịch vụ ngoài có thể đã thực hiện side effect dù response bị mất. Cần provider idempotency, delivery ID, query trạng thái hoặc quy trình reconciliation.

## 16. Checklist thiết kế một background job

| Câu hỏi | Yêu cầu thiết kế |
|---|---|
| Công việc logic được định danh bằng gì? | Business operation ID/event ID ổn định |
| Key có giữ nguyên qua retry không? | Có; không dùng Pod UID hoặc attempt number |
| Hai worker có thể nhận cùng việc không? | Có cơ chế unique constraint/atomic claim |
| Side effect và dedup record có cùng transaction không? | Có nếu cùng database; nếu khác hệ thống thì dùng outbox/provider key/reconciliation |
| Payload khác nhưng dùng lại key thì sao? | Từ chối conflict |
| Retry lỗi nào? | Chỉ retry lỗi tạm thời hoặc trạng thái chưa xác định theo quy tắc |
| Retry có backoff và giới hạn không? | Có delay, jitter, max attempts/deadline và retry budget |
| Job dài có checkpoint không? | Có checkpoint bền vững theo item/partition |
| Worker bị dừng thì ack thế nào? | Ack sau commit; nếu chưa commit thì để giao lại |
| Job/CronJob có thể chạy lặp không? | Có; idempotency ở tầng nghiệp vụ |
| DLQ replay có giữ ID không? | Giữ nguyên ID cho cùng operation |
| Có đối soát side effect ngoài không? | Có query trạng thái và reconciliation |

## 17. Tự kiểm tra

1. Vì sao worker có thể xử lý một message hai lần dù broker đã gửi xác nhận cho lần giao đầu?
2. Phân biệt at-least-once delivery và exactly-once business effect.
3. Vì sao idempotency key phải đại diện cho operation logic thay vì một lần chạy của Pod?
4. Một worker ghi invoice thành công rồi crash trước khi ack. Transaction và unique constraint ngăn invoice thứ hai như thế nào?
5. Vì sao kiểm tra SELECT trước khi INSERT không đủ chống hai worker xử lý đồng thời?
6. Inbox và outbox giải quyết hai khoảng hở nào trong giao tiếp giữa database và message broker?
7. Nếu API thanh toán timeout sau khi gửi request, vì sao không nên gửi lại với idempotency key mới?
8. CronJob có concurrencyPolicy Forbid. Vì sao tác vụ vẫn cần idempotency?
9. Worker bị thay thế giữa batch. Nên lưu checkpoint theo batch hay từng item? Điều đó phụ thuộc điều gì?
10. Khi nào cần chuyển operation sang reconciliation thay vì retry tự động?

Một background job lũy đẳng có định danh nghiệp vụ ổn định, ghi nhận kết quả và side effect theo cách nguyên tử, xử lý an toàn khi nhiều worker cạnh tranh, và có retry giới hạn cùng cơ chế đối soát. Khi áp dụng các nguyên tắc này cho Kubernetes Job, CronJob và consumer chạy liên tục, hệ thống có thể tự phục hồi và phát lại công việc mà vẫn giữ đúng kết quả nghiệp vụ.
