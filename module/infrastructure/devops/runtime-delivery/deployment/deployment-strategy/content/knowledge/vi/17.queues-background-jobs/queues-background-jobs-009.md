# Xử lý tác vụ dài và checkpoint khi phiên bản cũ cần được thu hồi

Worker nền thường xử lý những công việc kéo dài hơn vòng đời của một Pod: xuất báo cáo lớn, xử lý video, đồng bộ dữ liệu, gửi lô thông báo, tính toán dữ liệu hoặc chạy workflow nhiều bước. Khi phát hành phiên bản mới, Kubernetes hoặc nền tảng cloud có thể thu hồi worker cũ trong lúc tác vụ vẫn đang chạy. Nếu tiến trình bị dừng đột ngột, công việc có thể phải chạy lại từ đầu, bị xử lý trùng hoặc mất phần tiến độ chưa lưu.

Để phát hành worker an toàn, cần thiết kế **graceful shutdown, drain, checkpoint bền vững và khả năng resume giữa các phiên bản**. Worker phải ngừng nhận việc mới, hoàn tất phần công việc an toàn trong thời gian cho phép, lưu tiến độ tại một ranh giới nhất quán và để queue phân phối lại tác vụ chưa hoàn tất. Phiên bản mới phải hiểu được checkpoint và message do phiên bản cũ tạo ra.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao tác vụ dài cần checkpoint và graceful shutdown khi worker bị thu hồi.
2. Phân biệt drain, pause consumption, ack, nack/release, lease và visibility timeout.
3. Thiết kế checkpoint bền vững, idempotent và có thể tiếp tục từ phiên bản worker mới.
4. Tránh mất tiến độ hoặc side effect trùng khi worker bị crash giữa hai bước.
5. Cấu hình Kubernetes để dành thời gian cho worker dừng nhận việc và thoát an toàn.
6. Chọn cách phát hành worker theo Rolling Update, Blue-Green, Canary hoặc Recreate.
7. Xây dựng runbook, telemetry và kiểm thử cho tình huống worker bị terminate giữa tác vụ.

## 1. Vấn đề khi worker cũ bị thu hồi

### 1.1. Tác vụ dài không đồng nhất với một request ngắn

Một HTTP request thường có deadline ngắn và client có thể retry khi timeout. Một background job có thể chạy hàng phút hoặc hàng giờ, gồm nhiều bước và nhiều side effect. Ví dụ, một job xuất báo cáo có thể:

1. Chụp mốc dữ liệu cần đọc.
2. Đọc và tổng hợp 10 triệu bản ghi.
3. Ghi nhiều file kết quả tạm.
4. Ghép file, tạo checksum và upload object.
5. Cập nhật trạng thái báo cáo.
6. Gửi thông báo cho người yêu cầu.

Nếu Pod bị terminate sau bước 4 nhưng trước khi lưu trạng thái hoàn tất, worker mới cần biết đã làm tới đâu, file nào đã tạo, dữ liệu nào đã ghi và bước nào có thể chạy lại. Nếu chỉ lưu trạng thái `RUNNING`, tác vụ không có đủ thông tin để resume an toàn.

### 1.2. Những gì có thể xảy ra khi Pod dừng

- Worker bị SIGTERM nhưng không xử lý signal, nên bị SIGKILL khi hết grace period.
- Queue đã giao message nhưng worker chưa ack; message được giao lại sau visibility timeout.
- Worker đã ghi kết quả nhưng chưa ack; message bị giao lại và tạo kết quả trùng.
- Worker ack trước khi lưu checkpoint; tiến độ bị mất nếu Pod chết ngay sau ack.
- Worker giữ lease hết hạn nhưng vẫn tiếp tục ghi; worker mới cũng nhận cùng task và cả hai cùng chạy.
- Phiên bản mới không đọc được checkpoint hoặc payload do phiên bản cũ tạo.
- Tác vụ đang xử lý side effect không thể đảo ngược như thanh toán, gửi email hoặc gọi webhook.

### 1.3. Mục tiêu của thiết kế

Một worker có thể bị dừng tại bất kỳ thời điểm nào mà hệ thống vẫn đạt các đặc tính:

- **Không mất việc:** task chưa hoàn tất vẫn có thể được queue giao lại hoặc scheduler khôi phục.
- **Không nhân đôi tác động:** chạy lại không tạo thêm giao dịch hoặc side effect ngoài ý muốn.
- **Có thể tiếp tục:** worker mới đọc được checkpoint và tiếp tục từ ranh giới hợp lệ.
- **Có giới hạn thời gian dừng:** worker phản hồi SIGTERM và kết thúc trong `terminationGracePeriodSeconds` hoặc deadline tương ứng.
- **Có thể quan sát:** biết task đang ở bước nào, checkpoint gần nhất, lease còn hiệu lực không và số lần retry.

## 2. Drain worker trước khi thu hồi

### 2.1. Drain là gì?

Drain là quy trình đưa worker vào trạng thái ngừng nhận công việc mới, sau đó xử lý các tác vụ đang chạy theo chính sách đã định trước. Drain không đồng nghĩa với xóa Pod hoặc ack tất cả message. Mục tiêu là tạo một ranh giới rõ giữa:

- Task chưa được nhận: queue tiếp tục giữ và giao cho worker khác.
- Task đang chạy: worker hoàn tất một đơn vị an toàn hoặc lưu checkpoint rồi nhường quyền xử lý.
- Task đã hoàn tất: kết quả được commit và message mới được ack.

### 2.2. Trình tự graceful shutdown

Một quy trình tham khảo:

1. Nhận tín hiệu dừng hoặc lệnh drain.
2. Đánh dấu worker không còn sẵn sàng nhận việc mới.
3. Ngừng poll/fetch message mới và dừng tạo task từ scheduler.
4. Tiếp tục gia hạn lease cho task đang chạy trong lúc worker còn quyền xử lý.
5. Chờ tới ranh giới an toàn tiếp theo: hoàn tất chunk, commit kết quả và checkpoint.
6. Nếu task đã hoàn tất, ghi trạng thái hoàn tất rồi ack message.
7. Nếu task còn dang dở, lưu checkpoint và release/nack message theo semantics của broker; nếu broker không hỗ trợ release, để visibility timeout hết hạn theo thiết kế.
8. Dừng heartbeat/lease renewal sau khi đã nhường quyền xử lý.
9. Đóng kết nối, flush telemetry và thoát trước deadline.

Nếu task không có checkpoint hoặc không thể dừng giữa chừng, worker cần hoàn tất task trong giới hạn thời gian còn lại hoặc để broker giao lại sau khi lease hết hạn. Không ack task chưa hoàn tất chỉ để Pod thoát nhanh.

```mermaid
flowchart TD
    A[Nhận SIGTERM hoặc lệnh drain] --> B[Đánh dấu NotReady]
    B --> C[Ngừng poll và nhận task mới]
    C --> D[Hoàn tất safe chunk hiện tại]
    D --> E[Lưu output và checkpoint bền vững]
    E --> F{Task đã hoàn tất?}
    F -- Có --> G[Ghi COMPLETED rồi ACK]
    F -- Chưa --> H[Release/NACK hoặc chờ visibility timeout]
    G --> I[Nhường lease, đóng kết nối]
    H --> I
    I --> J[Thoát trước shutdown deadline]
```

### 2.3. Readiness không tự dừng queue consumer

Kubernetes readiness probe chủ yếu điều khiển việc Pod có được xem là endpoint sẵn sàng của Service hay không. Một queue consumer thường kết nối trực tiếp tới broker, không nhận message thông qua Kubernetes Service. Vì vậy, đánh dấu Pod NotReady không tự ngăn consumer tiếp tục poll queue.

Ứng dụng phải có cơ chế drain riêng: cờ nội bộ, admin endpoint, signal handler hoặc consumer API để pause fetch. Readiness có thể được cập nhật đồng thời để các thành phần khác không gửi thêm request tới Pod, nhưng cần điều khiển queue consumer trực tiếp.

### 2.4. SIGTERM, preStop và thời gian grace

Khi Kubernetes kết thúc Pod, lifecycle `preStop` hook được thực hiện trước khi container nhận SIGTERM. Thời gian chạy hook được tính vào `terminationGracePeriodSeconds`. Ứng dụng cần xử lý SIGTERM để dừng nhận việc, checkpoint và thoát; khi hết grace period, container có thể bị SIGKILL.

Không đặt `preStop` thành một khoảng sleep dài với hy vọng worker tự drain. Hook nên gọi một thao tác drain có ý nghĩa, hoặc ứng dụng tự xử lý signal. Thời gian grace phải đủ cho chu kỳ checkpoint và đóng tài nguyên, nhưng không nên kéo dài vô hạn.

### 2.5. Chọn thời gian drain

Thời gian cần thiết phụ thuộc:

- Thời gian xử lý tối đa của một chunk.
- Thời gian commit kết quả và checkpoint.
- Thời gian flush log/trace và đóng kết nối.
- Thời gian propagation readiness và broker lease.
- Thời gian còn lại trước khi Pod bị force kill.

Nếu một chunk có thể chạy 20 phút nhưng grace period chỉ 30 giây, worker phải có checkpoint ở giữa chunk, hoặc chia task thành đơn vị nhỏ hơn. Không đặt grace period dài hơn giới hạn shutdown của nền tảng hoặc quy trình rollout mà không tính tới thời gian phát hành tổng thể.

## 3. Queue delivery, ack, lease và visibility timeout

### 3.1. Message chưa ack có thể được giao lại

Nhiều queue sử dụng mô hình at-least-once delivery. Broker giữ message chưa được ack và có thể giao lại khi consumer mất kết nối, lease hết hạn hoặc visibility timeout kết thúc. Vì thế, worker phải giả định một message có thể được xử lý nhiều lần.

Các khái niệm phổ biến:

- **Ack:** xác nhận message đã được xử lý xong theo semantics của broker.
- **Nack/reject:** từ chối message; tùy broker, message có thể requeue hoặc chuyển dead-letter.
- **Release:** trả message hoặc quyền xử lý về trạng thái có thể được giao lại.
- **Visibility timeout:** khoảng thời gian message đã nhận tạm thời không hiển thị cho consumer khác.
- **Lease:** quyền xử lý có thời hạn; worker cần gia hạn khi tiếp tục làm việc.
- **Heartbeat:** tín hiệu định kỳ để broker hoặc coordinator biết worker vẫn đang xử lý.

Tên API và hành vi khác nhau giữa SQS, RabbitMQ, Kafka, Azure Service Bus và các broker khác. Kafka chẳng hạn quản lý offset/partition thay vì ack từng message theo cùng cách với queue visibility timeout. Hãy áp dụng đúng semantics của broker đang dùng.

### 3.2. Gia hạn visibility timeout hoặc lease

Nếu task chạy lâu hơn visibility timeout, broker có thể giao lại message trong khi worker cũ vẫn đang chạy. Worker cần gia hạn visibility/lease theo chu kỳ và dừng xử lý nếu gia hạn thất bại hoặc quyền xử lý đã mất.

Gia hạn lease không thay thế fencing token. Có thể xảy ra tình huống worker bị pause lâu do GC/network, lease hết hạn, worker mới nhận task, rồi worker cũ tỉnh lại và tiếp tục ghi. Một fencing token tăng dần theo lần cấp lease giúp storage từ chối thao tác từ worker có token cũ.

### 3.3. Thứ tự checkpoint và ack

Thứ tự nguy hiểm:

```text
ACK message
save checkpoint
```

Nếu worker chết sau ACK nhưng trước checkpoint, broker đã bỏ message trong khi tiến độ chưa được lưu; task có thể mất.

Thứ tự an toàn hơn:

```text
commit output + checkpoint durably
ACK message (nếu task đã hoàn tất)
```

Nếu worker chết sau commit nhưng trước ACK, message có thể được giao lại. Worker mới đọc checkpoint hoặc trạng thái hoàn tất và không thực hiện side effect lần nữa. Điều này cần idempotency và checkpoint được lưu bền vững.

Với task chưa hoàn tất, không ack toàn bộ message nếu broker không có cơ chế partial progress. Lưu checkpoint vào kho bền vững, sau đó release/nack message hoặc để lease hết hạn; khi được giao lại, worker tải checkpoint để resume.

### 3.4. Không mặc định queue bảo đảm exactly-once side effect

Một số broker cung cấp exactly-once processing hoặc transactional producer trong phạm vi cụ thể, nhưng điều đó không tự bảo đảm side effect ở database, email provider hay API bên ngoài chỉ xảy ra một lần. Thiết kế ứng dụng vẫn cần idempotency key, deduplication hoặc transaction/outbox phù hợp.

## 4. Thiết kế checkpoint bền vững

### 4.1. Checkpoint là trạng thái có thể resume

Checkpoint ghi lại điểm tiến độ mà worker mới có thể tiếp tục mà không phải suy đoán. Ví dụ với job xuất báo cáo:

```json
{
  "task_id": "report-2026-11030",
  "workflow": "monthly-report",
  "workflow_version": 3,
  "checkpoint_schema_version": 2,
  "last_completed_step": "aggregate-customers",
  "cursor": {
    "last_customer_id": 845000
  },
  "output_ref": "s3://reports/tmp/report-2026-11030/part-08.parquet",
  "status": "RUNNING",
  "updated_at": "2026-11-30T10:30:00Z"
}
```

Đây là ví dụ cấu trúc minh họa. Checkpoint nên chứa dữ liệu cần thiết để resume, không chứa object runtime, pointer bộ nhớ, token hay secret. Lưu tham chiếu tới file/object đã commit thay vì nhúng toàn bộ output lớn vào record checkpoint.

### 4.2. Chọn ranh giới checkpoint

Checkpoint tại một ranh giới mà kết quả của phần trước đã bền vững và phần tiếp theo có thể chạy lại độc lập. Ví dụ:

- Sau khi xử lý xong một batch và commit database transaction.
- Sau khi upload xong một part file và xác minh object tồn tại.
- Sau khi một workflow step hoàn tất và lưu output reference.
- Sau khi xử lý xong một partition hoặc shard có watermark rõ ràng.

Không checkpoint giữa một thao tác chưa xác định kết quả, chẳng hạn request thanh toán đã gửi nhưng chưa biết provider đã capture hay chưa. Với thao tác như vậy, cần idempotency key hoặc truy vấn trạng thái từ provider trước khi quyết định retry.

### 4.3. Tần suất checkpoint

Checkpoint quá thường xuyên làm tăng write load và overhead; checkpoint quá thưa khiến lượng công việc phải chạy lại lớn khi worker bị dừng.

Một cách chọn là cân bằng:

- Thời gian/chi phí ghi checkpoint.
- Chi phí tính lại phần việc kể từ checkpoint gần nhất.
- Xác suất worker bị thu hồi hoặc crash.
- Thời gian shutdown được cấp.
- Tần suất side effect và mức độ khó đảo ngược.

Với batch job, checkpoint sau mỗi chunk hoặc partition thường dễ quản lý. Với workflow nhiều bước, checkpoint sau mỗi bước có side effect hoặc ranh giới nghiệp vụ quan trọng. Với streaming, checkpoint offset/watermark theo semantics của hệ thống nguồn.

### 4.4. Checkpoint phải nhất quán với output

Nếu worker ghi output rồi mới checkpoint, crash giữa hai thao tác có thể khiến chunk được chạy lại. Nếu checkpoint trước khi output bền vững, crash có thể làm worker bỏ qua dữ liệu chưa ghi.

Khi output và checkpoint cùng nằm trong một database, có thể commit chúng trong cùng transaction. Nếu output ở object storage hoặc external system khác, dùng tên object/idempotency key xác định, trạng thái step và quy trình xác minh trước khi resume. Không giả định hai hệ thống khác nhau có transaction ACID chung.

### 4.5. Checkpoint theo keyset thay vì offset dễ trôi

Với bảng lớn, `OFFSET` có thể ngày càng chậm và dễ bỏ sót/lặp khi dữ liệu thay đổi trong lúc job chạy. Dùng keyset cursor ổn định, ví dụ:

```sql
SELECT id, payload
FROM events
WHERE id > :last_id
  AND id <= :snapshot_high_watermark
ORDER BY id
LIMIT :batch_size;
```

Sau khi xử lý và commit batch, lưu `last_id` cùng `snapshot_high_watermark`. Nếu cần xử lý dữ liệu được chèn trong lúc job chạy, xác định rõ chính sách snapshot, watermark hoặc vòng quét bổ sung; không để checkpoint vô tình loại bỏ record mới.

### 4.6. Ví dụ bảng checkpoint

```sql
CREATE TABLE task_checkpoints (
    task_id VARCHAR(128) PRIMARY KEY,
    workflow_name VARCHAR(128) NOT NULL,
    workflow_version INTEGER NOT NULL,
    checkpoint_schema_version INTEGER NOT NULL,
    state_json JSON NOT NULL,
    status VARCHAR(24) NOT NULL,
    lease_epoch BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL
);
```

Schema này chỉ là ví dụ. Có thể tách lease, audit và checkpoint payload thành bảng riêng; cần index theo task status/updated_at cho tác vụ recovery. Không lưu payload nhạy cảm nếu không cần và áp dụng retention cho checkpoint cũ.

## 5. Idempotency, deduplication và side effect

### 5.1. At-least-once yêu cầu handler idempotent

Một job có thể chạy lại sau timeout, Pod crash, lease expiry hoặc broker redelivery. Handler nên có thể nhận cùng `task_id`/chunk key nhiều lần mà không tạo kết quả khác ngoài ý muốn.

Ví dụ dùng khóa duy nhất cho kết quả chunk:

```sql
INSERT INTO report_chunks (task_id, chunk_no, object_ref)
VALUES (:task_id, :chunk_no, :object_ref)
ON CONFLICT (task_id, chunk_no) DO NOTHING;
```

Tùy nghiệp vụ, `DO NOTHING` có thể chưa đủ; cần xác minh dữ liệu hiện tại khớp với kết quả mong đợi. Nếu cùng key nhưng payload khác, nên phát hiện conflict thay vì âm thầm bỏ qua.

### 5.2. Idempotency key cho API bên ngoài

Khi gọi payment/email/webhook provider, dùng idempotency key ổn định theo thao tác nghiệp vụ, ví dụ `task_id + step_name + business_operation_id`. Nếu worker bị dừng sau khi provider thực hiện thao tác nhưng trước khi checkpoint, worker mới gọi lại với cùng key để provider trả lại kết quả cũ hoặc tránh tạo side effect mới, nếu provider hỗ trợ semantics đó.

Nếu provider không hỗ trợ idempotency, cần lưu request/response và đối soát trạng thái bằng API truy vấn trước khi retry. Không thể bảo đảm exactly-once chỉ bằng cách lưu checkpoint ở worker.

### 5.3. Transactional outbox và inbox

Khi một bước vừa cập nhật database vừa phát event, ghi trực tiếp database rồi publish message có thể tạo khoảng lỗi: DB commit nhưng publish thất bại, hoặc publish thành công nhưng DB rollback. Transactional outbox ghi thay đổi nghiệp vụ và outbox record trong cùng transaction; publisher riêng gửi event và đánh dấu đã gửi. Consumer dùng inbox/deduplication key để không áp dụng cùng event nhiều lần.

Mô hình này giúp phối hợp side effect giữa các hệ thống nhưng vẫn cần idempotency ở consumer và chính sách retry/dead-letter.

### 5.4. Không ack trước khi side effect được xác nhận

Với một task có nhiều side effect, trạng thái từng step phải đủ rõ để worker mới biết thao tác nào đã hoàn tất, thao tác nào đang chờ xác minh. Có thể lưu `step_status`, `idempotency_key`, `external_reference` và kết quả xác minh. Không đánh dấu step hoàn tất chỉ vì đã gửi request đi; cần biết provider đã nhận và thực hiện ở mức nào.

## 6. Lease, fencing token và tránh hai worker cùng chạy

### 6.1. Lease hết hạn không dừng tiến trình cũ

Lease chỉ cho biết quyền xử lý được cấp trong một khoảng thời gian. Nếu worker bị pause lâu hoặc mất kết nối, lease có thể hết hạn và broker/coordinator giao task cho worker mới. Worker cũ có thể vẫn còn chạy và tiếp tục ghi dữ liệu khi tỉnh lại.

### 6.2. Fencing token

Mỗi lần cấp lease mới, coordinator tăng một số epoch/token. Storage chỉ chấp nhận ghi nếu token của worker bằng token hiện hành:

```text
worker A acquires task -> fencing token 41
worker A pauses; lease expires
worker B acquires task -> fencing token 42
worker A resumes with token 41 -> storage rejects stale write
worker B writes with token 42 -> accepted
```

Token phải được kiểm tra tại nơi commit state/output, không chỉ ở worker. Nếu backend không hỗ trợ fencing, cần cơ chế compare-and-swap/version check hoặc lease lock kết hợp idempotency và điều kiện ghi.

### 6.3. Heartbeat và deadline

Worker gia hạn lease theo chu kỳ nhỏ hơn lease duration với headroom cho network jitter và scheduler pause. Nếu heartbeat thất bại:

- Không nhận thêm chunk mới.
- Không thực hiện side effect không thể đảo ngược nếu chưa xác minh quyền sở hữu.
- Cố gắng checkpoint trạng thái an toàn nếu storage cho phép xác thực fencing token.
- Dừng xử lý và để task được giao lại theo policy.

Heartbeat không nên tiếp tục gia hạn vô hạn khi worker đã vào trạng thái drain; cần xác định thời điểm hoàn tất chunk, lưu checkpoint và nhường lease.

## 7. Tương thích checkpoint và message giữa các phiên bản

### 7.1. Checkpoint cũng là một contract

Worker mới phải đọc được checkpoint mà worker cũ đã ghi trong suốt giai đoạn chuyển tiếp. Đổi tên field, thay kiểu dữ liệu, đổi semantics cursor hoặc xóa step có thể làm task đang chạy không resume được.

Lưu `checkpoint_schema_version` và `workflow_version` riêng:

- `checkpoint_schema_version` mô tả cấu trúc dữ liệu lưu tiến độ.
- `workflow_version` mô tả logic/đồ thị step mà task đang chạy theo.

Hai version này không nhất thiết tăng cùng lúc. Có thể đổi schema checkpoint mà không đổi nghiệp vụ, hoặc đổi workflow mà vẫn giữ schema checkpoint.

### 7.2. Cách thay đổi checkpoint an toàn

- Thêm field optional với default tương thích.
- Worker mới đọc được cả checkpoint cũ và mới trong giai đoạn chuyển tiếp.
- Không đổi ý nghĩa field hiện tại dưới cùng tên.
- Không tái sử dụng field cũ cho mục đích khác.
- Viết adapter/migrator khi cần đổi cấu trúc lớn.
- Chỉ xóa field cũ sau khi không còn worker hoặc task nào cần nó.

Nếu checkpoint cũ chứa `last_id` theo thứ tự tăng dần và checkpoint mới hiểu nó là offset, worker mới có thể bỏ sót hoặc xử lý lặp. Hãy định nghĩa semantics rõ, ví dụ `last_completed_id_exclusive` hoặc `next_cursor`, và kiểm tra bằng test fixture từ phiên bản cũ.

### 7.3. Resume theo workflow version

Một task có thể bắt đầu bằng workflow v1 rồi được worker v2 tiếp tục. Có ba cách chính:

1. **Backward-compatible handler:** worker mới vẫn hỗ trợ task/workflow v1 và tiếp tục theo step cũ.
2. **Checkpoint migration:** chuyển checkpoint v1 sang schema/workflow v2 bằng adapter đã kiểm thử.
3. **Drain old tasks:** ngừng tạo task v1, để worker cũ hoàn tất hoặc checkpoint tới ranh giới tương thích rồi mới thu hồi.

Không tự ý chuyển một task giữa hai workflow nếu step mới thay đổi thứ tự side effect hoặc semantics dữ liệu. Có thể cần giữ handler v1 cho đến khi toàn bộ task cũ hoàn tất.

### 7.4. Message payload cũng cần tương thích

Queue có thể giữ message được tạo từ nhiều ngày trước. Worker mới phải hiểu payload cũ trong thời gian retention và retry window. Nếu thay schema message, dùng version field, additive evolution, tolerant parsing hoặc queue/topic version mới. Không xóa handler cho message cũ khi còn message chưa xử lý hoặc dead-letter cần replay.

### 7.5. Không serialize trạng thái runtime

Tránh lưu trực tiếp object của framework, class name, pointer, stack frame, file descriptor hoặc trạng thái trong-memory vào checkpoint. Những thứ này phụ thuộc ngôn ngữ, thư viện và phiên bản binary. Lưu dữ liệu nghiệp vụ ổn định: task ID, step ID, cursor, object reference, checksum và version.

## 8. Tích hợp với Kubernetes worker Deployment

### 8.1. Lifecycle của Pod

Khi Deployment thay Pod, Kubernetes gửi tín hiệu kết thúc tới container và chờ trong `terminationGracePeriodSeconds`. `preStop` chạy trước SIGTERM và thời gian hook được tính vào grace period. Ứng dụng cần tự điều khiển queue consumer; readiness probe chỉ ảnh hưởng endpoint Service.

Một cấu hình minh họa:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: production
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      terminationGracePeriodSeconds: 180
      containers:
        - name: worker
          image: registry.example.com/report-worker:2.4.0
          ports:
            - name: health
              containerPort: 8081
          readinessProbe:
            httpGet:
              path: /ready
              port: health
            periodSeconds: 5
          lifecycle:
            preStop:
              exec:
                command: ["/app/workerctl", "drain", "--socket", "/run/worker/control.sock"]
          env:
            - name: SHUTDOWN_DEADLINE_SECONDS
              value: "150"
```

Ví dụ giả định image có lệnh `/app/workerctl` giao tiếp với worker qua Unix socket để yêu cầu drain; lệnh này dừng poll message và trả về nhanh sau khi trạng thái drain được ghi nhận. Ứng dụng vẫn phải xử lý SIGTERM vì preStop có thể thất bại hoặc Pod bị dừng theo cách khác. Nếu dùng HTTP control endpoint thay cho Unix socket, hãy bảo vệ endpoint nội bộ, dùng thao tác drain idempotent và không cho phép truy cập từ bên ngoài.

`maxUnavailable: 0` và `maxSurge: 1` giữ số replica sẵn sàng theo cấu hình rollout trong điều kiện đủ tài nguyên, nhưng không bảo đảm không có hai worker cùng xử lý task. Điều đó phải được giải quyết bằng broker semantics, lease, idempotency và fencing. Worker mới tăng thêm cũng có thể làm consumer concurrency tăng; cần giới hạn tổng concurrency và downstream capacity.

### 8.2. Readiness, liveness và drain state

- **Readiness:** báo worker có thể nhận việc mới hay không; khi drain bắt đầu, chuyển sang NotReady.
- **Liveness:** báo tiến trình còn hoạt động; không nên fail liveness chỉ vì worker đang drain, nếu không kubelet có thể restart nó giữa quá trình checkpoint.
- **Drain state:** trạng thái nội bộ điều khiển việc poll queue, scheduler và task mới.

Không dùng liveness probe quá nhạy với queue latency hoặc dependency tạm thời; có thể tạo restart loop và làm tăng redelivery. Readiness không thay thế lệnh pause consumer.

### 8.3. `terminationGracePeriodSeconds` và deadline nội bộ

Grace period phải lớn hơn tổng thời gian dự kiến để:

- Ngừng poll và đóng nhận task mới.
- Hoàn tất chunk hiện tại hoặc ghi checkpoint.
- Release lease/message nếu task chưa xong.
- Flush log/trace và đóng client.

Đặt deadline nội bộ thấp hơn grace period để worker có thời gian cleanup. Nếu tới deadline mà task không thể dừng an toàn, worker phải để task được giao lại theo cơ chế broker và không ack nhầm. Không dựa vào grace period như một bảo đảm tuyệt đối; node failure hoặc force deletion vẫn có thể làm process biến mất đột ngột.

### 8.4. CronJob và scheduled task

CronJob có thể tạo Job mới trong lúc Job cũ vẫn đang chạy tùy concurrency policy. `Forbid` ngăn một số lần chạy chồng lấn của cùng CronJob; `Replace` thay Job đang chạy bằng Job mới; `Allow` cho phép chạy đồng thời. Chọn policy theo nghiệp vụ và vẫn cần idempotency/lock nếu nhiều scheduler hoặc nhiều cluster cùng kích hoạt task.

Với job dài hơn lịch chạy, hãy xác định có được phép overlap không, task nào có quyền sở hữu và cách xử lý lịch bị bỏ lỡ. Không dựa vào CronJob concurrency policy như một distributed lock toàn hệ thống.

## 9. Chọn deployment strategy cho worker dài hạn

| Chiến lược | Cách thu hồi worker cũ | Ưu điểm | Rủi ro/cần chuẩn bị |
| --- | --- | --- | --- |
| Recreate | Dừng fleet cũ rồi mới chạy fleet mới | Đơn giản, không có hai phiên bản cùng consume nếu drain đúng | Có khoảng không xử lý; backlog tăng; task đang chạy cần checkpoint hoặc hoàn tất |
| Rolling Update | Thay worker từng phần, cũ và mới cùng tồn tại | Giữ năng lực xử lý trong rollout | Message/checkpoint phải tương thích chéo; tổng concurrency có thể tăng |
| Blue-Green | Chạy fleet Green song song, sau đó chuyển quyền consume | Có thể chuẩn bị/kiểm thử Green trước khi chuyển | Hai fleet cùng consume có thể xử lý trùng; cần cơ chế ownership/cutover rõ |
| Canary | Chỉ một nhóm worker/partition/job type chạy phiên bản mới | Giới hạn phạm vi và quan sát lỗi sớm | Cần định tuyến/partition rõ; shared side effect vẫn có thể ảnh hưởng toàn hệ thống |

### 9.1. Recreate

Recreate phù hợp khi không thể chạy đồng thời hai phiên bản hoặc workflow/checkpoint chưa tương thích. Trình tự:

1. Dừng scheduler hoặc producer tạo loại task cần bảo trì nếu cần.
2. Drain worker cũ, chờ task hoàn tất hoặc checkpoint.
3. Xác minh lease/message đã được release hoặc sẽ hết hạn.
4. Thu hồi fleet cũ.
5. Khởi động fleet mới, xác minh handler đọc được task/checkpoint cũ.
6. Resume queue và theo dõi backlog.

Queue có thể giữ backlog trong lúc không có consumer, nhưng phải đủ retention và không vượt message TTL. Recreate không phù hợp nếu yêu cầu xử lý liên tục mà không có capacity dự phòng.

### 9.2. Rolling Update

Trong Rolling Update, worker cũ và mới cùng chạy trong một khoảng thời gian. Đây là cách thuận tiện nhưng yêu cầu:

- Worker mới hiểu message/checkpoint cũ.
- Worker cũ không bị gửi payload hoặc event mà nó không hiểu.
- Lease/consumer group ngăn hai worker xử lý cùng task.
- Tổng concurrency không vượt capacity database/queue/downstream.
- Drain của từng Pod hoàn tất trước khi force terminate.

Nếu checkpoint schema mới không tương thích worker cũ, không rollout đồng thời. Có thể triển khai worker mới ở chế độ không consume, chuyển dữ liệu/checkpoint, sau đó cutover có kiểm soát.

### 9.3. Blue-Green

Blue-Green worker cần phân biệt “fleet chạy” với “fleet có quyền nhận message”. Chạy Green để kiểm tra health không có nghĩa Green nên consume cùng queue production. Hai consumer group khác nhau có thể cùng nhận mọi message và gây side effect trùng.

Một quy trình an toàn:

1. Deploy Green với consumption disabled hoặc chỉ đọc health/config.
2. Xác minh Green đọc được message mẫu và checkpoint fixture cũ.
3. Pause fetch ở Blue, drain task đang chạy và checkpoint.
4. Chuyển quyền consume/partition ownership sang Green theo broker/coordinator.
5. Theo dõi backlog, lease và kết quả task.
6. Giữ Blue không consume trong rollback window; nếu rollback, drain Green rồi chuyển quyền lại.

Nếu queue/broker hỗ trợ consumer group rebalance, cần hiểu offset và assignment khi chuyển group. Nếu Blue và Green dùng cùng group, broker có thể phân phối partition giữa chúng; điều này có thể là rolling behavior mong muốn nhưng không phải cutover toàn bộ. Nếu dùng group khác, cả hai có thể đọc cùng dữ liệu độc lập.

### 9.4. Canary

Canary worker có thể nhận một tập nhỏ task theo queue, topic, partition, tenant hoặc loại job. Cần đảm bảo:

- Một task chỉ có một owner hợp lệ tại một thời điểm.
- Task trong cùng workflow không bị chia phiên bản nếu state không tương thích.
- Consumer mới xử lý được checkpoint cũ.
- Side effect và downstream được theo dõi theo worker version.
- Có thể dừng phân phối task mới tới Canary và drain các task đang chạy.

Chỉ chạy 1% worker không nhất thiết có nghĩa chỉ xử lý 1% task. Cần xem partition assignment, concurrency và workload distribution; một partition có thể chứa tenant hoặc task nặng chiếm phần lớn tải.

## 10. Chiến lược xử lý task khi phiên bản cũ cần rút lui

### 10.1. Task ngắn, có thể chạy lại toàn bộ

Với task nhỏ, thu hồi worker sau khi ngừng nhận message mới; message chưa ack được giao lại và handler idempotent xử lý từ đầu. Không cần checkpoint chi tiết nếu chi phí chạy lại thấp và side effect được bảo vệ.

### 10.2. Task dài, có thể chia chunk

Chia task thành các chunk có kích thước giới hạn. Mỗi chunk:

1. Đọc cursor/checkpoint hiện tại.
2. Xử lý một batch.
3. Ghi output idempotent.
4. Lưu checkpoint sau commit.
5. Kiểm tra drain/cancellation signal.
6. Nếu đang drain, release task để worker mới tiếp tục.

Đây thường là cách dễ kiểm soát nhất cho ETL, export, reindex và batch processing.

### 10.3. Workflow nhiều bước hoặc không thể chia đều

Lưu trạng thái từng step và output reference. Worker mới có thể tiếp tục ở step tiếp theo thay vì chạy lại toàn bộ workflow. Step có side effect cần trạng thái `STARTED`, `SUCCEEDED`, `FAILED/UNKNOWN` và cơ chế reconcile khi không biết kết quả bên ngoài.

### 10.4. Task không thể checkpoint

Một số tác vụ phụ thuộc trạng thái trong-memory hoặc thư viện không thể serialize. Có các lựa chọn:

- Chờ task hoàn tất trước khi thu hồi worker.
- Giới hạn thời lượng task để luôn nằm trong drain window.
- Tách task thành process/step nhỏ hơn có đầu vào/đầu ra bền vững.
- Giữ worker version cũ cho tới khi task cũ hoàn tất.
- Dùng workflow engine có durable execution nếu tác vụ nhiều bước và cần resume lâu dài.

Không giả vờ rằng một task không checkpoint có thể resume chỉ bằng cách lưu phần trăm hoàn thành. Cần xác định state thực sự cần để tiếp tục.

## 11. Ví dụ xử lý chunk và checkpoint

Pseudocode dưới đây mô tả một worker xử lý theo batch:

```text
handle(message, shutdown_signal):
    task = load_task(message.task_id)
    lease = acquire_lease(task.id)

    if task.status == "COMPLETED":
        ack(message)
        return

    while task.has_more_work:
        if shutdown_signal.received:
            persist_checkpoint(task, lease.fencing_token)
            release_message_or_let_visibility_expire(message)
            return

        if not lease.renew():
            stop_processing_without_new_side_effects()
            return

        chunk = read_next_chunk(task.cursor)
        result = process_idempotently(chunk, task.id)

        transaction:
            persist_chunk_output(result)
            task.cursor = result.next_cursor
            save_checkpoint(task, lease.fencing_token)

    mark_task_completed(task, lease.fencing_token)
    ack(message)
```

Pseudocode cần được điều chỉnh theo broker và storage. Nếu output không nằm cùng database transaction với checkpoint, dùng object key/idempotency key ổn định và quy trình xác minh. Khi lease renewal thất bại, worker phải ngừng ghi; không tiếp tục chỉ vì process vẫn chạy.

### 11.1. Lưu checkpoint khi có signal

Signal handler nên đặt cờ cancellation hoặc gửi thông báo tới vòng xử lý chính; không nên thực hiện transaction database phức tạp ngay trong signal handler. Main loop kiểm tra cờ tại safe point, hoàn tất hoặc hủy chunk theo policy rồi lưu checkpoint.

### 11.2. Task completion và ack

Ghi trạng thái `COMPLETED` bền vững trước khi ack message. Nếu worker chết giữa hai bước, message có thể được giao lại; worker mới thấy task hoàn tất và ack mà không chạy lại. Nếu ack trước khi ghi `COMPLETED`, task có thể mất khi worker chết.

## 12. Quan sát và cảnh báo

### 12.1. Metrics worker

| Nhóm | Chỉ số |
| --- | --- |
| Queue | Queue depth, oldest message age, enqueue/dequeue rate, redelivery count |
| Processing | Active tasks, task duration, chunk duration, completion/failure rate |
| Checkpoint | Checkpoint age, checkpoint write latency, resume count, bytes/state size |
| Lease | Lease renew failures, expired leases, fencing rejection, concurrent owner conflict |
| Shutdown | Drain start, drain duration, tasks completed/checkpointed/released, forced termination |
| Compatibility | Task/workflow version, checkpoint schema version, unsupported checkpoint count |
| Side effect | Idempotency conflict, duplicate suppression, outbox lag, reconciliation required |
| Runtime | CPU, memory, restart, OOMKill, termination reason |

### 12.2. Alert nên có

- Oldest message age tăng vượt SLA xử lý.
- Queue depth tăng liên tục dù worker đang healthy.
- Nhiều message redelivery hoặc dead-letter.
- Checkpoint cũ hơn giới hạn cho phép đối với task đang chạy.
- Lease expiry hoặc fencing rejection tăng đột biến.
- Worker bị SIGKILL/forced termination khi đang có active task.
- Drain duration thường xuyên vượt grace period.
- Worker mới không đọc được checkpoint hoặc payload version cũ.
- Replica/DB/queue lag tăng trong lúc rollout.

### 12.3. Log và trace

Mỗi task nên có `task_id`, `workflow_version`, `worker_version`, `checkpoint_schema_version`, `attempt`, `lease_epoch` và correlation ID. Không đưa payload nhạy cảm, token hoặc dữ liệu cá nhân không cần thiết vào log. Dùng trace để theo dõi các step và side effect liên quan.

## 13. Kiểm thử trước khi phát hành worker mới

### 13.1. Kiểm thử graceful shutdown

Chạy task dài, gửi SIGTERM ở các thời điểm khác nhau:

- Trước khi nhận message.
- Sau khi nhận message nhưng trước khi bắt đầu.
- Giữa một chunk.
- Sau khi ghi output nhưng trước checkpoint.
- Sau checkpoint nhưng trước ack.
- Trong lúc lease renewal lỗi.
- Trong lúc gọi external API.

Xác minh không mất task, không tạo side effect trùng và worker thoát đúng deadline.

### 13.2. Kiểm thử crash và redelivery

Mô phỏng SIGKILL hoặc process crash không có graceful shutdown. Broker phải giao lại message; worker mới resume từ checkpoint hoặc chạy lại idempotently. Kiểm tra trường hợp checkpoint commit thành công nhưng ack thất bại.

### 13.3. Kiểm thử tương thích phiên bản

- Worker mới đọc checkpoint được tạo bởi worker cũ.
- Worker mới xử lý message cũ còn trong queue/dead-letter.
- Worker cũ không bị gửi payload mới trước khi đã rút lui.
- Checkpoint migration có thể chạy lại an toàn.
- Task đang ở step giữa workflow không bị đổi semantics khi resume.
- Rollback về worker cũ không làm mất khả năng đọc checkpoint đã được worker mới cập nhật.

### 13.4. Kiểm thử tải và drain

Đo thời gian drain với số lượng task đang chạy khác nhau, chunk size và downstream latency khác nhau. Xác minh queue backlog, oldest message age, database connections và lease không vượt ngưỡng. Nếu tăng `maxSurge`, kiểm tra tổng concurrency mới/cũ và capacity dependency.

## 14. Runbook thu hồi worker cũ

| Bước | Hành động | Bằng chứng cần có |
| --- | --- | --- |
| 1. Preflight | Xác nhận worker mới đọc được message/checkpoint cũ | Contract test, fixture và compatibility report |
| 2. Prepare | Kiểm tra queue, lease, checkpoint store, capacity và alert | Dashboard/health đạt |
| 3. Stop intake | Đánh dấu worker cũ draining, ngừng poll/scheduler | Không có task mới được nhận bởi Pod cũ |
| 4. Finish safe unit | Hoàn tất chunk hoặc checkpoint task đang chạy | Checkpoint durable và output nhất quán |
| 5. Release ownership | Ack task hoàn tất; release/nack task dang dở theo broker | Lease/message state xác minh được |
| 6. Terminate | Chờ worker thoát trong grace period | Không có forced kill hoặc task owner còn stale |
| 7. Start new | Cho worker mới nhận task | Resume test và version telemetry đạt |
| 8. Observe | Theo dõi redelivery, backlog, duration, error và side effect | Metrics trong ngưỡng |
| 9. Retire old | Gỡ image/config/handler cũ sau khi không còn task cần | Queue, checkpoint và DLQ không còn dependency cũ |
| 10. Close | Lưu release record và action item | Audit/change record |

### 14.1. Nếu worker không drain kịp

1. Xác định task nào đang giữ Pod và checkpoint gần nhất.
2. Kiểm tra task có thể dừng ở safe point hay cần hoàn tất.
3. Nếu checkpoint hợp lệ, dừng poll, lưu checkpoint, release lease và cho phép worker mới resume.
4. Nếu không có checkpoint, cân nhắc tăng grace period trong một lần rollout có kiểm soát hoặc chờ task hoàn tất.
5. Nếu phải force terminate, bảo đảm lease/visibility timeout và idempotency cho redelivery; không ack task dang dở.
6. Theo dõi worker mới nhận lại task và đối soát side effect.

Không tăng grace period vô hạn để che giấu task không thể dừng. Hãy giảm kích thước chunk hoặc thiết kế durable workflow ở lần cải tiến tiếp theo.

## 15. Tình huống vận hành

### Tình huống A — Pod bị SIGKILL giữa lúc xuất báo cáo

Worker chạy 45 phút, nhưng Pod có grace period 30 giây. Task chưa lưu tiến độ nên worker mới bắt đầu lại từ đầu.

**Cách xử lý:** chia báo cáo theo batch/partition, lưu cursor và output reference sau mỗi batch, đặt drain deadline và grace period phù hợp. Nếu task chưa thể checkpoint, giữ worker cũ cho tới khi task kết thúc hoặc thiết kế lại thành workflow có step bền vững.

### Tình huống B — Message được giao hai lần

Worker A mất heartbeat, lease hết hạn và worker B nhận cùng task. Worker A vẫn chạy và cả hai cùng ghi kết quả.

**Cách xử lý:** dùng lease epoch/fencing token được kiểm tra tại storage, idempotency key cho chunk và transaction/conditional update. Khi lease renewal thất bại, A phải ngừng side effect.

### Tình huống C — Worker mới không đọc checkpoint cũ

Worker v2 đổi `cursor.last_id` thành `offset` và xóa field cũ. Các task đang chạy từ v1 không resume được.

**Cách xử lý:** giữ schema cũ trong giai đoạn chuyển tiếp, viết adapter đọc v1 và chuyển sang schema mới, hoặc drain toàn bộ task v1 trước khi thu hồi. Có fixture checkpoint thực tế để kiểm thử.

### Tình huống D — Ack trước checkpoint

Worker ack message sau khi xử lý xong chunk nhưng chết trước khi ghi checkpoint. Broker không giao lại message vì đã ack.

**Cách xử lý:** thay đổi thứ tự để output và checkpoint được commit bền vững trước ack. Với task nhiều chunk, message chỉ ack khi task hoàn tất; task dở dang được release/requeue sau khi checkpoint đã lưu.

### Tình huống E — Blue và Green cùng consume

Hai fleet dùng hai consumer group khác nhau trên cùng topic, cả hai đều nhận mọi message và cùng gửi email.

**Cách xử lý:** Green chỉ chạy health/compatibility check trước cutover; pause/drain Blue rồi chuyển ownership hoặc routing. Nếu cần shadow, vô hiệu side effect và dùng dữ liệu sandbox; không chạy hai consumer production độc lập mà không có deduplication rõ ràng.

### Tình huống F — Queue backlog tăng trong Recreate

Fleet cũ đã dừng, fleet mới chưa Ready trong 4 phút. Queue giữ message nhưng oldest message age vượt SLA.

**Cách xử lý:** dùng warm capacity hoặc rollout rolling/blue-green có cutover ownership, kiểm tra thời gian startup và broker retention. Nếu chấp nhận processing pause, thông báo SLA/degraded mode và bảo đảm queue retention đủ dài.

## 16. Checklist trước khi thu hồi worker

### Thiết kế task/checkpoint

- [ ] Task dài có safe boundary và checkpoint bền vững.
- [ ] Output và checkpoint được commit nhất quán hoặc có cơ chế idempotency/reconcile.
- [ ] Checkpoint có schema version, workflow version và cursor semantics rõ.
- [ ] Worker mới đọc được checkpoint/message cũ còn tồn tại.
- [ ] Side effect dùng idempotency key, outbox/inbox hoặc sandbox phù hợp.
- [ ] Lease renewal, fencing token và stale worker behavior được xác định.

### Shutdown và Kubernetes

- [ ] Worker có drain state và dừng poll message mới.
- [ ] Readiness được cập nhật nhưng không bị nhầm là cơ chế pause queue.
- [ ] SIGTERM handler lưu checkpoint và thoát an toàn.
- [ ] `preStop` hook có tác dụng rõ và không tiêu hết grace period.
- [ ] `terminationGracePeriodSeconds` lớn hơn shutdown deadline nội bộ.
- [ ] Queue visibility timeout/lease đủ hoặc có heartbeat gia hạn.
- [ ] Có kế hoạch khi bị SIGKILL/node failure không graceful.

### Phát hành và vận hành

- [ ] Chọn Recreate/Rolling/Blue-Green/Canary theo compatibility và queue semantics.
- [ ] Tổng consumer concurrency không vượt capacity dependency.
- [ ] Blue/Green không cùng xử lý side effect ngoài ý muốn.
- [ ] Có dashboard backlog, oldest age, checkpoint age, lease và drain duration.
- [ ] Đã thử SIGTERM, SIGKILL, redelivery và resume giữa các version.
- [ ] Có runbook, owner, rollback và tiêu chí kết thúc hỗ trợ worker cũ.

## 17. Bài tập thực hành

### Bài tập 1 — Xác định thứ tự shutdown

Một worker đang xử lý message trong queue. Hãy sắp xếp các bước: ack, lưu checkpoint, dừng poll, release lease và hoàn tất chunk. Giải thích vì sao thứ tự khác có thể làm mất task hoặc chạy trùng.

**Gợi ý:** dừng poll trước; hoàn tất chunk an toàn; commit output và checkpoint; nếu task hoàn tất thì ghi trạng thái completed rồi ack; nếu chưa hoàn tất thì release/nack hoặc để lease hết hạn sau khi checkpoint bền vững. Dừng heartbeat sau khi nhường quyền xử lý.

### Bài tập 2 — Chọn checkpoint cho job ETL

Một job đọc 20 triệu row theo `id`, ghi dữ liệu đã chuẩn hóa sang bảng mới. Hãy đề xuất cursor, batch size, checkpoint và cách tránh ghi trùng khi batch được giao lại.

**Gợi ý:** dùng keyset cursor `id > last_id` với high watermark, xử lý theo batch, commit output và checkpoint cùng transaction nếu cùng DB; dùng unique key/upsert có kiểm tra và lưu checkpoint sau commit. Throttle theo latency và replica lag.

### Bài tập 3 — Tính thời gian drain

Worker có tối đa 3 task đang chạy. Mỗi task còn tối đa 40 giây cho chunk hiện tại, checkpoint mất 5 giây, release lease mất 2 giây và cleanup mất 3 giây. Grace period là 60 giây. Có đủ thời gian nếu cả ba task chạy song song không? Cần lưu ý gì nếu shutdown xử lý tuần tự?

**Gợi ý:** nếu ba task có thể checkpoint song song, thời gian gần đúng là 40 + 5 + 2 + 3 = 50 giây, còn 10 giây dự phòng. Nếu tuần tự, có thể cần tới 3 × 50 = 150 giây; cần concurrency-aware drain, giới hạn chunk hoặc tăng grace period có kiểm soát.

### Bài tập 4 — Tương thích checkpoint

Worker v1 lưu cursor là `last_id`; v2 muốn đổi thành `{partition, offset}`. Hãy mô tả cách rollout để task đang chạy không bị mất tiến độ.

**Gợi ý:** thêm schema version, v2 đọc cả v1 và v2, adapter chuyển cursor nếu có mapping rõ, ghi checkpoint mới theo schema version mới. Chỉ bỏ reader v1 sau khi không còn task/checkpoint cũ và rollback window kết thúc.

### Bài tập 5 — Chọn chiến lược phát hành

Worker xử lý email có side effect, task chạy 10–30 phút và checkpoint đã hỗ trợ resume. Nhóm muốn phát hành v2 nhưng v2 thay đổi một phần workflow state. Hãy chọn giữa Rolling Update, Blue-Green, Canary hoặc Recreate và nêu điều kiện để rollout an toàn.

**Gợi ý:** nếu v2 đọc được checkpoint v1 và worker cũ/mới không xử lý trùng task, Rolling Update hoặc Canary có thể phù hợp. Nếu state không tương thích, drain task v1 hoặc giữ handler v1/adapter; Blue-Green cần chuyển quyền consume rõ, Recreate có thể tạo khoảng backlog nhưng dễ kiểm soát phiên bản. Email phải có idempotency/deduplication.

## Ghi nhớ

- Worker phải dừng nhận task mới trước khi drain task đang chạy; readiness không tự dừng queue consumer.
- Checkpoint phải bền vững, ghi ở safe boundary và nhất quán với output trước khi ack task hoàn tất.
- At-least-once delivery yêu cầu idempotency; lease hết hạn không tự dừng worker cũ, nên cần fencing hoặc conditional write.
- Checkpoint và message payload là contract có version; worker mới phải đọc được trạng thái cũ trong thời gian chuyển tiếp.
- SIGTERM, `preStop` và `terminationGracePeriodSeconds` cần phối hợp; force kill vẫn có thể xảy ra nên phải có recovery path.
- Rolling Update, Blue-Green, Canary và Recreate có cách chuyển quyền consume khác nhau; không để hai fleet cùng phát side effect ngoài ý muốn.
- Với task không thể checkpoint, hãy hoàn tất trước khi thu hồi, giới hạn thời lượng hoặc chuyển thành workflow nhiều step có trạng thái bền vững.
- Đo backlog, oldest message age, checkpoint age, lease, drain duration và redelivery để biết việc thu hồi worker có an toàn không.
