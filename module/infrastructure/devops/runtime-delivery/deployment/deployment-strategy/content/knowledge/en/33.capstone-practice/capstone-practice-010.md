# Thay consumer dưới tải và xác minh backlog, tác vụ trùng lặp cùng dữ liệu

Thay phiên bản consumer khi producer vẫn liên tục phát message là một bài toán triển khai có trạng thái. Trong thời gian chuyển đổi, queue hoặc stream vẫn nhận event mới, consumer cũ có thể đang xử lý batch, message có thể được giao lại, và consumer mới phải đọc được cả message tồn đọng lẫn message vừa phát. Nếu chỉ đổi image rồi kiểm tra process Ready, nhóm chưa chứng minh được message không bị mất, nghiệp vụ không bị thực hiện hai lần hay dữ liệu cuối cùng vẫn nhất quán.

Bài capstone này thuộc chương **Thực hành tổng hợp** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ thay consumer dưới tải đang chạy, quản lý backlog và in-flight messages, chuyển producer/consumer theo compatibility window, kiểm soát retry và duplicate delivery, đối soát kết quả nghiệp vụ, quan sát queue/stream và thực hiện rollback có kiểm soát trên Kubernetes hoặc cloud.

## 1. Mục tiêu và tiêu chí thành công

Trong bài thực hành, một hệ thống Order Processing đang nhận đơn hàng liên tục. Consumer v1 xử lý event từ queue để cập nhật đơn, giữ chỗ tồn kho và phát lệnh cho bước tiếp theo. Nhóm cần triển khai consumer v2 có thay đổi về schema và logic xử lý trong khi producer không dừng.

Kết quả cần chứng minh:

1. Producer tiếp tục phát event trong suốt release theo giới hạn đã thống nhất.
2. Consumer v1 và v2 có thể cùng tồn tại trong compatibility window.
3. Consumer v2 xử lý được message cũ còn trong backlog.
4. Message in-flight được hoàn tất, xác nhận hoặc retry theo semantics rõ ràng.
5. Redelivery/duplicate không tạo thêm order, reservation hoặc side effect.
6. Backlog không tăng mất kiểm soát và oldest message age nằm trong SLO.
7. Không có event bị mất giữa receive, xử lý và acknowledgement/checkpoint.
8. Dữ liệu nghiệp vụ được đối soát theo event ID và business key.
9. Có thể pause, rollback hoặc roll-forward mà không làm hỏng checkpoint và state.
10. Release có đủ telemetry và evidence để tái dựng từng bước.

Không coi số invocation thành công là bằng chứng duy nhất. Một invocation có thể nhận message đã được xử lý trước đó; ngược lại, một invocation có thể xử lý một batch nhưng chỉ một phần item thành công. Cần phân biệt delivery, processing attempt và business completion.

## 2. Bối cảnh hệ thống thực hành

### Kiến trúc

~~~text
                 Web / Mobile / Partner
                           |
                           v
                     Order API
                           |
                           v
                     Order Database
                           |
                           v
                    Outbox Publisher
                           |
                           v
                   Order Events Queue
                           |
                 +---------+---------+
                 |                   |
                 v                   v
            Consumer v1          Consumer v2
            Stable pool          Candidate pool
                 |                   |
                 +---------+---------+
                           |
                           v
                 Processing Database
                           |
              +------------+------------+
              |                         |
              v                         v
       Inventory Service          Fulfillment Event
              |
              v
       Reservation Ledger
~~~

Producer ghi Order và outbox event trong transaction. Publisher đưa event vào queue. Consumer nhận event, kiểm tra idempotency, cập nhật processing state và gọi dependency cần thiết. Consumer có thể chạy trên Kubernetes Deployment, VM worker pool hoặc serverless event source.

### Thông số giả định

| Thuộc tính | Giá trị bài tập |
| --- | ---: |
| Producer arrival rate | 250 events/giây |
| Backlog ban đầu | 180.000 message |
| Consumer v1 | 10 worker |
| Throughput ổn định mỗi worker | 35 events/giây |
| Tổng throughput v1 lý thuyết | 350 events/giây |
| Thời gian xử lý p95 | 450 ms |
| Batch size | 10 message |
| Message visibility/lease | 60 giây |
| Function/worker processing deadline | 40 giây mỗi batch |
| Retry policy | Có giới hạn, backoff và DLQ |
| Candidate v2 | Bắt đầu với 2 worker |

Các số liệu trên chỉ phục vụ tính toán và diễn tập. Trong hệ thống thật, phải đo throughput ở SLO, thời gian xử lý, concurrency, queue semantics và giới hạn dependency. Không lấy throughput cực đại ngắn hạn làm capacity an toàn.

### Thay đổi trong v2

Consumer v2 cần:

- Đọc event schema v1 và v2.
- Lưu trường processing source/version để audit.
- Bổ sung reservation reference vào processing record.
- Gọi Inventory API theo contract mới.
- Phát FulfillmentRequested v2 sau khi order được xác nhận.

Trong compatibility window, v1 vẫn có thể nhận event v1. v2 không được yêu cầu producer phát schema v2 trước khi mọi consumer cần thiết có khả năng đọc.

## 3. Invariant dữ liệu phải giữ trong suốt bài thực hành

Trước khi triển khai, định nghĩa các invariant có thể kiểm chứng. Đây là những điều kiện nghiệp vụ không được vi phạm dù consumer bị retry, restart hoặc đổi phiên bản.

### Invariant về event

- Mỗi event có event_id ổn định từ producer.
- Một event có thể có nhiều delivery attempt.
- Mỗi event chỉ có một kết quả business completion hợp lệ.
- Event chưa hoàn tất phải ở trạng thái pending, in-flight, retry hoặc DLQ có thể truy vết.
- Không được đánh dấu event hoàn tất trước khi side effect cần thiết được lưu bền vững.

### Invariant về order và reservation

- Mỗi order_id chỉ có một order record chuẩn.
- Một operation reserve inventory có idempotency key ổn định.
- Reservation không được tạo lặp khi event bị giao lại.
- Fulfillment event chỉ phát sau khi order state đạt điều kiện.
- Nếu side effect không rõ kết quả, phải reconcile trước khi retry.

### Invariant về event ledger

Tại một thời điểm, với tập event duy nhất đã được publish trong phạm vi bài tập, mỗi event cần có một trạng thái được giải thích:

~~~text
PUBLISHED
   |
   +--> PENDING
   |
   +--> IN_FLIGHT
   |
   +--> COMPLETED
   |
   +--> RETRY_WAIT
   |
   +--> DLQ / QUARANTINED
   |
   +--> EXPLICITLY_CANCELLED (chỉ khi nghiệp vụ cho phép)
~~~

Delivery attempt không phải event duy nhất. Một event được giao 3 lần vẫn chỉ là một event_id. Khi đối soát, đếm distinct event_id theo trạng thái cuối và xem attempt count riêng.

Một phép kiểm tra khái niệm:

$$
UniquePublished =
Completed + Pending + InFlight + RetryWait + DLQ + ExplicitlyCancelled
$$

Các trạng thái trong phép tính phải loại trừ lẫn nhau tại cùng thời điểm và cùng phạm vi. Queue metric thường là số ước lượng; dùng event ledger hoặc nguồn dữ liệu nghiệp vụ authoritative để kiểm tra chính xác.

## 4. Phân biệt backlog, in-flight, retry và duplicate

| Khái niệm | Ý nghĩa | Cách quan sát |
| --- | --- | --- |
| Backlog | Message đang chờ consumer xử lý | Visible count, stream lag, oldest age |
| In-flight | Message đã được nhận nhưng chưa ack/checkpoint | Invisible count, lease, active batch |
| Retry | Một attempt mới sau lỗi/tạm dừng | Receive count, retry counter, retry schedule |
| Duplicate delivery | Cùng event được giao nhiều lần | Stable event_id xuất hiện ở nhiều attempt |
| Duplicate business effect | Nhiều side effect được tạo cho cùng operation | Unique business key, ledger, provider reference |
| DLQ | Event bị tách khỏi luồng chính sau policy | DLQ depth, reason, oldest age |
| Replay | Event cũ được gửi xử lý lại | Replay batch ID, source event ID, target version |

Duplicate delivery có thể là hành vi bình thường của at-least-once queue. Mục tiêu là ngăn duplicate business effect. Không đặt mục tiêu “không bao giờ thấy receive count lớn hơn 1” nếu nền tảng không cam kết exactly-once delivery.

## 5. Đánh giá backlog và năng lực xử lý trước release

Backlog chỉ giảm khi tốc độ xử lý thành công lớn hơn tốc độ message mới đến. Gọi:

- B: số message đang chờ.
- λ: tốc độ message mới đến mỗi giây.
- μ: throughput tổng của consumer mỗi giây.

Nếu μ lớn hơn λ, thời gian drain lý tưởng gần đúng:

\[
T_{drain} \approx \frac{B}{\mu-\lambda}
\]

Với backlog 180.000, arrival rate 250 events/s và consumer throughput 350 events/s:

\[
T_{drain} \approx \frac{180.000}{350-250}
= 1.800 \text{ giây} = 30 \text{ phút}
\]

Đây là ước lượng lý tưởng. Nó không tính retry, poison message, batch overhead, throttling, partition skew, downstream latency, scale-out delay hoặc message đến không đều.

### Nếu throughput nhỏ hơn arrival rate

Nếu consumer chỉ xử lý 220 events/s trong khi producer phát 250 events/s:

\[
\Delta B = 250 - 220 = 30 \text{ events/s}
\]

Backlog tăng khoảng 30 message mỗi giây. Tăng consumer concurrency có thể giúp, nhưng chỉ khi database, Inventory API và broker còn capacity. Nếu dependency đã bão hòa, thêm worker có thể làm hệ thống xấu hơn.

### Capacity gate

Trước khi tăng candidate traffic hoặc chuyển thêm consumer:

- Throughput đo được tại SLO lớn hơn arrival rate với headroom.
- Oldest message age không tăng liên tục.
- Database connection/query latency còn trong budget.
- Inventory API còn quota/concurrency.
- Retry rate và DLQ không tăng bất thường.
- Worker Ready count và partition assignment đạt.
- Stable consumer còn đủ capacity để rollback.

## 6. Compatibility matrix giữa producer và consumer

Trong rollout, producer và consumer có thể chạy nhiều version cùng lúc. Lập matrix trước khi deploy.

| Producer | Consumer v1 | Consumer v2 | Kết quả cần xác minh |
| --- | --- | --- | --- |
| Producer v1 / event schema v1 | Hỗ trợ | Phải hỗ trợ | Candidate đọc được backlog cũ |
| Producer v2 / event schema v2 | Chỉ hỗ trợ nếu đã mở rộng | Hỗ trợ | Không gửi schema mới tới consumer cũ chưa tương thích |
| Retry event v1 | Hỗ trợ | Phải hỗ trợ | Retry không phụ thuộc producer version hiện tại |
| DLQ replay event v1 | Hỗ trợ theo policy | Phải hỗ trợ hoặc qua adapter | Event lịch sử vẫn có đường xử lý |

### Trình tự an toàn

1. Mở rộng consumer v2 để đọc schema v1 và v2.
2. Deploy candidate v2 ở trạng thái chưa nhận production message hoặc nhận cohort nhỏ.
3. Kiểm tra contract test với event cũ và mới.
4. Chuyển consumer theo kế hoạch.
5. Chỉ sau khi mọi consumer cần thiết hỗ trợ schema v2 mới cho phép producer phát v2.
6. Giữ hỗ trợ v1 trong suốt queue retention, retry và DLQ replay window.

Không dùng application version làm schema version. Producer v1 có thể phát schema v2 sau khi được cấu hình; producer v2 cũng có thể tiếp tục phát schema v1 để giữ tương thích.

## 7. Chọn cách chuyển consumer

Không có một cách chuyển phù hợp cho mọi queue/stream. Chọn dựa trên ordering, partition, consumer group, acknowledgement semantics và khả năng route message.

| Cách chuyển | Mô tả | Phù hợp khi | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| Rolling consumer pool | Thay worker theo batch, cũ và mới overlap | Queue chia sẻ, message độc lập, consumer tương thích | Cùng event có thể redeliver; drain và idempotency |
| Blue-Green consumer pool | Dựng pool mới, kiểm tra rồi chuyển subscription/traffic | Có thể điều khiển consumer ownership hoặc queue subscription | Hai pool cùng consume có thể xử lý trùng nếu không phân phối đúng |
| Canary consumer cohort | Chuyển một phần partition/message group/queue sang v2 | Có routing/cohort rõ và ordering được giữ | Chia sai group/partition làm đảo thứ tự |
| Shadow consumer | Đọc bản sao event để so sánh output, không tạo side effect | Có thể replicate/fan-out event an toàn | Không được ghi side effect thật; output có thể lệch do dữ liệu/thời điểm |
| Recreate consumer | Dừng v1 rồi khởi chạy v2 | Có maintenance window hoặc queue buffer đủ lớn | Backlog tăng trong khoảng dừng; restart có thể redeliver in-flight |

### Rolling consumer pool

Phù hợp khi message độc lập và consumer có idempotency. Dừng nhận batch mới ở một nhóm v1, drain batch đang chạy, sau đó giảm v1 và tăng v2. Theo dõi version mix và partition/lease ownership.

### Blue-Green consumer pool

Chỉ chuyển queue subscription hoặc consumer group theo semantics của broker. Nếu v1 và v2 cùng poll một queue, broker có thể phân phối message cho cả hai; điều này có thể là mục tiêu canary nhưng không được coi là hai pool xử lý cùng một message có kiểm soát nếu thiếu idempotency.

### Canary consumer cohort

Ưu tiên phân chia theo message group hoặc partition nếu cần ordering. Chọn một cohort có thể đo và rollback. Không dùng random split từng message nếu business flow yêu cầu thứ tự theo order_id.

### Shadow consumer

Shadow processing hữu ích để so sánh output của v2 với v1 trước khi cho v2 tạo side effect. Consumer shadow phải chạy ở chế độ read-only hoặc dùng dependency sandbox. Nếu gọi Inventory reserve hoặc Payment thật, shadow có thể tạo giao dịch trùng.

## 8. Thiết kế idempotency và chống duplicate business effect

Consumer phải giả định cùng event có thể được giao lại. Dùng event_id hoặc operation key ổn định, được producer giữ nguyên qua mọi lần retry.

### Bảng inbox/processed event

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name       VARCHAR(100) NOT NULL,
    event_id            VARCHAR(128) NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    schema_version      INTEGER NOT NULL,
    processing_status   VARCHAR(24) NOT NULL,
    result_reference    VARCHAR(128),
    first_seen_at       TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Unique key bảo vệ việc claim event theo consumer. Khi hai worker cùng nhận một event, chỉ một worker có thể claim thành công. Worker còn lại đọc trạng thái hiện có và không thực hiện side effect lần nữa.

### Pseudocode consumer

~~~text
handle(event):
    validate_schema(event)
    key = stable_event_id(event)

    begin transaction
      claimed = insert_inbox_if_absent(key, status="IN_PROGRESS")
      if not claimed:
          existing = read_inbox(key)
          if existing.status == "COMPLETED":
              return ALREADY_PROCESSED
          if existing.status == "IN_PROGRESS":
              return RETRY_LATER_OR_CHECK_LEASE

      apply_local_business_update(event)
      write_outbox_event_if_needed(event)
      mark_inbox_completed(key)
    commit transaction

    acknowledge_message()
~~~

Đây là pseudocode khái niệm. Nếu side effect gọi service bên ngoài, transaction database không bao trùm được thao tác đó. Dùng provider idempotency key, transactional outbox, operation state machine hoặc reconciliation.

### Trạng thái InProgress

Nếu worker claim event rồi crash, record có thể ở InProgress. Lưu owner, lease expiry hoặc heartbeat để recovery xác định claim đã stale. Không xóa InProgress ngay vì worker cũ có thể vẫn đang thực hiện side effect.

### Phân biệt duplicate delivery và duplicate operation

Ghi attempt count riêng:

~~~text
event_id=evt-1001
delivery_attempts=3
business_effect_count=1
final_status=COMPLETED
~~~

Kết quả mong đợi: có thể có nhiều lần nhận, nhưng một business effect hợp lệ.

## 9. Xử lý side effect qua Inventory và Fulfillment

Trong bài tập, consumer tạo reservation và phát FulfillmentRequested. Hai thao tác này cần chống lặp.

### Inventory reservation

- Dùng operation key dựa trên order_id và reservation operation.
- Inventory service phải deduplicate key hoặc trả reservation hiện hữu.
- Lưu reservation reference vào processing record.
- Nếu timeout, query reservation state trước khi gọi lại.

### Fulfillment event

- Ghi outbox record trong cùng transaction với cập nhật order/processing state.
- Publisher phát event từ outbox theo retry policy.
- Event có event_id ổn định.
- Consumer downstream cũng có inbox/idempotency.

### Không giả định exactly-once end-to-end

Queue có thể hỗ trợ một số cơ chế deduplication trong phạm vi nhất định, nhưng không tự làm cho database, Inventory API và Fulfillment consumer cùng tham gia một transaction. Thiết kế thực tế nên dựa trên at-least-once delivery cộng idempotent business operation.

## 10. Batch processing và acknowledgement đúng

Consumer có thể nhận nhiều message trong một batch. Nếu một item lỗi, phải biết event source hỗ trợ:

- Ack toàn batch khi handler success.
- Retry toàn batch khi một item lỗi.
- Partial batch response chỉ liệt kê item thất bại.
- Checkpoint tới record cuối cùng đã xử lý liên tục trong stream.

Không ack toàn batch nếu một item chưa hoàn tất. Cũng không retry toàn bộ batch vô điều kiện nếu những item khác đã tạo side effect; cần idempotency theo từng event.

### Quy trình batch an toàn

1. Validate từng item.
2. Claim idempotency key từng item.
3. Xử lý và ghi kết quả bền vững.
4. Ghi lại item thành công và item thất bại.
5. Trả partial failure/checkpoint theo đúng contract của broker.
6. Giữ các item thành công idempotent khi batch được giao lại.

### Batch size và thời gian xử lý

Batch lớn giảm overhead nhưng tăng:

- Thời gian invocation.
- Số message bị retry cùng lúc.
- Bộ nhớ và payload.
- Blast radius khi schema/logic lỗi.
- Số operation đồng thời tới dependency.

Chọn batch size theo p95 processing time, visibility/lease, timeout, downstream capacity và ordering.

## 11. Drain consumer v1 trước khi giảm hoặc dừng

Consumer cần một quy trình graceful shutdown riêng:

1. Ngừng poll/nhận batch mới.
2. Đánh dấu worker Draining.
3. Hoàn tất message đang xử lý trong deadline.
4. Ghi business state và inbox/outbox.
5. Ack message đã hoàn tất.
6. Với message chưa xong, để lease hết hạn hoặc chủ động release/requeue theo semantics hỗ trợ.
7. Commit stream checkpoint đúng vị trí liên tục đã xử lý.
8. Đóng connection và thoát process.

### Queue visibility timeout

Visibility/lease phải dài hơn thời gian xử lý tối đa cùng margin, hoặc consumer phải gia hạn lease đúng cách. Nếu lease hết hạn trong khi worker cũ vẫn chạy, worker mới có thể nhận cùng event. Idempotency vẫn cần ngay cả khi timeout được đặt đúng.

### Stream checkpoint

Chỉ commit checkpoint qua record đã được xử lý bền vững theo thứ tự yêu cầu. Nếu một record lỗi, không commit vượt qua nó khi semantics yêu cầu ordering. Sau rebalance, record chưa checkpoint có thể được giao lại.

### Kubernetes shutdown

Với worker chạy trên Kubernetes, cấu hình:

- Readiness/consumer serving state.
- preStop hoặc shutdown hook để ngừng poll.
- SIGTERM handler.
- terminationGracePeriodSeconds đủ cho batch dài nhất.
- Pod disruption budget nếu phù hợp.
- Rollout surge/unavailable phù hợp với partition/consumer group.

Không chỉ scale Deployment về 0 khi chưa drain hoặc checkpoint. Nếu force terminate, chuẩn bị cho redelivery và verify idempotency.

## 12. Tương thích dữ liệu và schema migration

Consumer v2 phải đọc được message đang tồn tại trong queue, kể cả event được tạo từ release cũ. Không giả định backlog chỉ chứa schema mới nhất.

### Quy tắc schema

- Có schema_version rõ ràng.
- Thêm field tùy chọn trước khi bắt buộc field.
- Consumer xử lý default/unknown field theo contract.
- Không đổi nghĩa field mà không version hóa.
- Giữ reader cũ trong queue retention và DLQ replay window.
- Producer chỉ phát schema mới sau khi consumer cần thiết hỗ trợ.
- Có adapter/upcaster nếu event lịch sử không thể đọc trực tiếp.

### Ví dụ event

~~~json
{
  "event_id": "evt-order-9001",
  "event_type": "OrderSubmitted",
  "schema_version": 2,
  "occurred_at": "2026-11-30T08:15:00Z",
  "data": {
    "order_id": "ord-9001",
    "tenant_ref": "cohort-enterprise",
    "currency": "VND",
    "total_minor_units": 2450000,
    "delivery_window": {
      "start": "2026-12-01T08:00:00Z",
      "end": "2026-12-01T12:00:00Z"
    }
  }
}
~~~

Consumer v2 cần đọc schema v1 không có delivery_window và xử lý default phù hợp. Không dùng tenant_ref trong ví dụ như raw identity; hệ thống thật cần data classification và privacy control.

### Expand–migrate–contract

1. Expand database schema để v1 và v2 cùng hoạt động.
2. Deploy v2 hỗ trợ schema event cũ/mới.
3. Backfill hoặc chuyển dữ liệu theo batch.
4. Chuyển producer phát event mới.
5. Drain queue, retry và DLQ event cũ.
6. Xác minh không còn consumer cần field/schema cũ.
7. Contract trong release riêng sau rollback window.

## 13. Theo dõi backlog và khả năng drain

Không chỉ xem queue depth. Một backlog lớn nhưng oldest age ổn định có thể chấp nhận được; một backlog nhỏ nhưng message già hơn SLO có thể là dấu hiệu partition bị kẹt.

### Metric cần có

| Metric | Ý nghĩa |
| --- | --- |
| Visible/backlog count | Message đang chờ |
| In-flight/invisible count | Message đã nhận nhưng chưa ack |
| Oldest message age | Tuổi message lâu nhất |
| Arrival rate | Tốc độ producer phát |
| Completion rate | Tốc độ consumer hoàn tất |
| Consumer lag | Khoảng cách consumer so với stream head |
| Active workers/partitions | Năng lực đang chạy |
| Processing duration p50/p95/p99 | Thời gian xử lý |
| Retry/receive count | Mức redelivery |
| DLQ depth/age | Message bị quarantine |
| Duplicate idempotency hits | Event được nhận lại nhưng đã xử lý |
| Business completion | Order/reservation hoàn tất |

### Tính net drain rate

$$
NetDrainRate = CompletionRate - ArrivalRate
$$

Nếu NetDrainRate nhỏ hơn hoặc bằng 0, backlog không giảm. Tăng worker chỉ khi dependency có capacity và throughput thực sự có thể tăng.

### Dự báo thời gian drain

Đo lại mỗi cửa sổ:

- Backlog hiện tại.
- Arrival rate gần nhất.
- Completion rate thành công.
- Retry overhead.
- Oldest message age.

Không ngoại suy từ một khoảng thời gian ngắn nếu traffic có seasonality. Dùng p95/p99 hoặc forecast theo giờ cao điểm cho release có deadline.

## 14. Autoscaling consumer dưới tải

Consumer có thể scale theo queue depth, oldest age, stream lag hoặc custom metric. CPU thấp không có nghĩa backlog đang được xử lý tốt; worker có thể bị I/O-bound hoặc chờ dependency.

### Capacity theo worker

Nếu một worker hoàn tất trung bình 35 event/s và producer phát 250 event/s, muốn net drain 100 event/s thì tổng completion cần 350 event/s:

\[
N = \left\lceil \frac{350}{35} \right\rceil = 10 \text{ workers}
\]

Đây là mức tính lý tưởng. Cộng headroom theo p95 processing time, retry, batch inefficiency và dependency limits. Cần kiểm tra concurrency quota và connection budget.

### Giới hạn autoscaling

- min/max worker.
- max concurrency tới Inventory/database.
- queue partition/message group parallelism.
- batch size.
- scale-up stabilization.
- scale-down stabilization.
- worker warm-up và image pull.
- quota của broker và downstream.

Nếu queue có 8 partition, tăng consumer lên 30 có thể không tăng throughput tương ứng. Với FIFO message group, ordering có thể giới hạn parallelism.

### Tránh retry storm

Khi Inventory API lỗi, consumer retry liên tục có thể làm dependency quá tải. Dùng backoff/jitter, giới hạn concurrency, circuit breaker và DLQ policy. Không tăng autoscaling chỉ để cố xóa backlog khi dependency chưa phục hồi.

## 15. Canary consumer dưới tải

Canary cần có cách phân chia message bảo toàn ordering và có thể quan sát. Các lựa chọn:

- Tách message group/partition cohort.
- Dùng queue/subscription riêng nhận bản sao event.
- Route một tenant cohort tới consumer mới.
- Dùng weighted invocation/alias nếu event source hỗ trợ và semantics cho phép.

### Canary bằng partition/message group

Phù hợp khi key partition/group ổn định theo order_id hoặc tenant. Mỗi key vẫn đi theo một thứ tự xác định. Chuyển một số group sang v2, giữ phần còn lại ở v1.

### Canary bằng shadow queue

Producer hoặc broker fan-out event sang shadow subscription. Consumer v2 chạy read-only/sandbox để so sánh output với v1. Không tạo reservation/payment thật trong shadow.

### Canary bằng weighted invocation

Với một số nền tảng serverless, alias có thể phân phối invocation giữa versions. Nhưng tỷ lệ invocation không luôn bằng tỷ lệ message nghiệp vụ do batch size, retry và duration khác nhau. Đo distinct event IDs và business completion theo version.

### Promotion gate

- Candidate đọc được schema cũ/mới.
- Duplicate business effect bằng 0 trong sample kiểm chứng.
- Error/timeout không vượt ngưỡng.
- Oldest age và consumer lag không tăng liên tục.
- Throughput candidate đủ lớn hơn arrival share.
- Inventory/database còn headroom.
- Data reconciliation đạt.
- Stable consumer còn đủ capacity rollback.

Không promote chỉ vì candidate process healthy hoặc invocation success cao.

## 16. Reconcile dữ liệu và phát hiện message bị mất/trùng

Reconciliation so sánh nguồn phát event, ledger consumer và trạng thái nghiệp vụ.

### Các tập dữ liệu cần đối chiếu

- Producer outbox hoặc event publication ledger.
- Broker/queue/stream inventory.
- Consumer inbox/processed event ledger.
- Order processing state.
- Inventory reservation ledger.
- Fulfillment outbox/event ledger.
- DLQ và replay records.

### Đếm distinct event

Đối chiếu theo event_id:

- Published unique events.
- Completed unique events.
- Pending/in-flight/retry events.
- DLQ/quarantined events.
- Explicitly cancelled events.

Không so sánh tổng delivery attempts với số order. Một event có thể được giao nhiều lần; một order có thể phát nhiều event.

### Kiểm tra business key

Ví dụ:

- Một order_id chỉ có một order creation.
- Một order_id chỉ có một active inventory reservation cho cùng operation.
- Một fulfillment request chỉ có một logical event.
- Payment operation có provider reference duy nhất.

Nếu phát hiện duplicate, xác định đó là duplicate event, duplicate inbox record hay duplicate external side effect. Các trường hợp cần remediation khác nhau.

### Data consistency queries

~~~sql
SELECT
    event_id,
    COUNT(*) AS inbox_rows
FROM consumer_inbox
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

Nếu primary key là consumer_name + event_id, truy vấn này kiểm tra trùng giữa consumer namespace. Có thể cần lọc theo consumer cụ thể và đối chiếu operation state.

Kiểm tra reservation trùng theo order:

~~~sql
SELECT
    order_id,
    operation_type,
    COUNT(*) AS active_reservations
FROM inventory_reservations
WHERE status IN ('ACTIVE', 'CONFIRMED')
GROUP BY order_id, operation_type
HAVING COUNT(*) > 1;
~~~

Đây là query minh họa. Nghiệp vụ có thể cho phép nhiều reservation hợp lệ theo SKU/warehouse; cần bổ sung khóa nghiệp vụ đúng trước khi kết luận duplicate.

### Reconciliation không được tạo thêm tải nguy hiểm

Chạy trên replica/warehouse hoặc theo batch có giới hạn. Không quét bảng lớn trên primary trong lúc incident nếu có nguy cơ gây thêm latency. Lưu query ID, time window và snapshot/reference để kết quả có thể tái lập.

## 17. DLQ và replay trong lúc đổi consumer

DLQ có thể chứa event được tạo bởi producer hoặc schema cũ. Consumer v2 phải có cách xử lý chúng hoặc adapter rõ ràng.

Trước replay:

1. Phân loại nguyên nhân vào DLQ.
2. Kiểm tra schema_version và producer version.
3. Xác định business operation đã hoàn tất một phần chưa.
4. Kiểm tra reservation/payment/fulfillment state.
5. Chọn consumer version hoặc adapter phù hợp.
6. Replay batch nhỏ với event ID gốc.
7. Theo dõi duplicate, retry và dependency capacity.
8. Lưu replay batch ID và reconciliation.

Không replay toàn bộ DLQ ngay sau deploy v2. Một message có thể vào DLQ vì lỗi nghiệp vụ vĩnh viễn, không phải lỗi đã được sửa trong v2.

## 18. Rollback consumer mà không làm mất checkpoint

Rollback consumer cần phân biệt code version, subscription ownership và message state.

### Điều kiện trước rollback

- Consumer v1 có thể đọc dữ liệu do v2 ghi.
- v1 hiểu event/schema đã phát trong thời gian v2 hoạt động.
- Checkpoint/offset không bị commit vượt record chưa hoàn tất.
- Message in-flight đã ack, release hoặc được phép redelivery.
- Idempotency store được dùng chung hoặc có migration tương thích.
- Side effect ngoài đã được reconcile.
- Stable capacity đủ nhận backlog/arrival rate.

### Trình tự rollback

1. Pause promotion và ghi release/version state.
2. Ngừng chuyển thêm partition/message group sang v2.
3. Stop poll trên candidate theo graceful shutdown.
4. Drain batch đang chạy; ack item đã hoàn tất.
5. Không commit checkpoint vượt qua record chưa xử lý.
6. Chuyển subscription/ownership về v1 theo semantics broker.
7. Xác minh v1 nhận message pending/retry.
8. Theo dõi backlog, oldest age, duplicate và business completion.
9. Reconcile event, order, reservation và fulfillment.
10. Giữ v2 evidence để điều tra; không xóa state cần thiết.

### Khi không thể rollback

Nếu v2 đã ghi schema/event mà v1 không hiểu, hoặc side effect không thể đảo:

- Pause consumer/giảm producer rate nếu nghiệp vụ cho phép.
- Giữ message trong queue hoặc quarantine.
- Phát hotfix v2 tương thích.
- Dùng adapter để chuyển schema.
- Roll-forward consumer.
- Reconcile và compensation side effect.

Không chuyển checkpoint lùi tùy tiện. Việc replay từ offset cũ có thể tạo duplicate; việc tiến checkpoint có thể bỏ qua message chưa xử lý.

## 19. So sánh chiến lược triển khai consumer

| Strategy | Cách thay consumer | Ưu điểm | Rủi ro chính |
| --- | --- | --- | --- |
| Recreate | Dừng v1, sau đó chạy v2 | Đơn giản, không có hai version cùng poll trong khoảng dừng | Backlog tăng; in-flight redelivery; downtime xử lý |
| Rolling Update | Thay worker theo batch | Liên tục có consumer; rollout dần | Version overlap, duplicate và partition rebalance |
| Blue-Green | Dựng pool v2 rồi chuyển subscription/ownership | Chuẩn bị candidate trước; rollback pool rõ | Cần điều khiển consumer ownership và giữ state tương thích |
| Canary | Chuyển một phần partition/group/cohort | Giới hạn blast radius, quan sát behavior v2 | Ordering, cohort skew và metric theo version |

### Recreate

Chỉ phù hợp khi queue có khả năng buffer trong thời gian dừng, backlog age không vi phạm SLO và message semantics hỗ trợ redelivery. Phải có drain/checkpoint trước khi dừng.

### Rolling Update

Phù hợp với consumer stateless hoặc có state externalized, idempotency và rebalance an toàn. Đặt maxUnavailable/maxSurge theo partition/concurrency và downstream capacity.

### Blue-Green

Phù hợp khi có thể dựng pool candidate riêng và chuyển subscription/consumer group rõ ràng. Không để hai pool cùng xử lý một logical partition nếu không có cơ chế ownership.

### Canary

Phù hợp khi có thể chia cohort mà vẫn giữ ordering. Theo dõi business completion và duplicate effect, không chỉ invocation success.

## 20. Kiểm thử dưới tải và failure injection

Một capstone cần kiểm tra cả trường hợp bình thường và lỗi có kiểm soát.

### Test matrix

| Tình huống | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Backlog cao | Tăng queue backlog trước release | Candidate xử lý và backlog giảm theo net drain |
| Producer liên tục | Giữ arrival rate ổn định khi deploy | Không mất event; oldest age trong SLO |
| Consumer crash | Kill worker sau khi claim event | Redelivery không tạo duplicate effect |
| Timeout sau side effect | Làm timeout sau reservation thành công | Retry kiểm tra state và không reserve lần hai |
| Partial batch failure | Một item lỗi trong batch | Chỉ item lỗi retry nếu broker hỗ trợ |
| Schema cũ | Gửi event v1 vào v2 | V2 parse và xử lý đúng |
| Schema mới | Gửi event v2 tới consumer được hỗ trợ | Không có parse/contract failure |
| Partition rebalance | Restart consumer trong lúc xử lý | Checkpoint và ordering được giữ |
| DLQ replay | Replay event cũ | Idempotency và schema adapter hoạt động |
| Rollback | Chuyển ownership về v1 | Backlog tiếp tục xử lý và dữ liệu nhất quán |
| Dependency throttling | Giới hạn Inventory API | Backpressure, retry và backlog hoạt động đúng |
| Duplicate publish | Phát cùng event_id nhiều lần | Một business completion hợp lệ |

### Failure injection an toàn

- Dùng test tenant và sandbox dependency.
- Giới hạn số event và thời gian thử.
- Không kill worker tùy tiện trên production.
- Không tạo payment/shipment thật khi kiểm tra duplicate.
- Ghi correlation ID và test run ID.
- Có cleanup/reconciliation sau mỗi lần thử.

## 21. Observability và dashboard release campaign

Dashboard phải nối được release version với queue health và business outcome.

### Hàng 1 — Producer và queue

- Arrival rate theo producer version.
- Unique published event count.
- Visible backlog.
- Oldest message age.
- In-flight/invisible count.
- Partition/consumer lag.

### Hàng 2 — Consumer

- Active workers/replicas.
- Consumer version và config revision.
- Completion rate theo version.
- Processing duration p50/p95/p99.
- Retry/receive count.
- Batch partial failures.
- Checkpoint/rebalance events.

### Hàng 3 — Data correctness

- Inbox completed unique events.
- Duplicate idempotency hits.
- Business operation count.
- Reservation duplicate check.
- Outbox pending/published.
- Reconciliation mismatch.

### Hàng 4 — Recovery

- DLQ depth/oldest age.
- Replay batch status.
- Rollback/roll-forward event.
- Stable/candidate capacity.
- Dependency throttling/latency.
- Data repair/compensation status.

### Label và privacy

Gắn release_id, consumer_version, queue, region và partition group nếu cardinality kiểm soát được. Không đưa raw order_id, event_id hoặc tenant_id vào metric labels; dùng structured logs/traces có access control để điều tra record cụ thể.

## 22. Runbook thay consumer dưới tải

### Trước release

1. Xác định queue/stream, producer, consumer và owner.
2. Ghi baseline backlog, oldest age, arrival/completion rate, in-flight và DLQ.
3. Xác định event schema versions còn tồn tại.
4. Kiểm tra v1/v2 compatibility và contract tests.
5. Xác minh idempotency/inbox/outbox và side effect.
6. Tính capacity, drain time và downstream connection budget.
7. Xác định partition/group routing hoặc consumer ownership.
8. Chuẩn bị rollback, pause trigger và reconciliation.

### Trong release

1. Deploy v2 ở trạng thái candidate.
2. Chạy smoke/contract test với event cũ và mới.
3. Pre-scale worker và kiểm tra dependency headroom.
4. Chuyển cohort/partition hoặc thay batch theo strategy.
5. Drain v1 và xác nhận checkpoint/ack.
6. Theo dõi backlog, oldest age, completion, retry và duplicate.
7. Chỉ tăng tỷ lệ khi business/data gate đạt.
8. Pause hoặc rollback khi có regression.

### Sau release

1. Xác minh v2 xử lý message pending/retry.
2. Đối chiếu unique published với terminal business state.
3. Kiểm tra DLQ, replay và oldest age.
4. Kiểm tra duplicate order/reservation/fulfillment.
5. Đóng compatibility window khi queue/DLQ cũ được xử lý theo policy.
6. Lưu release evidence và cleanup consumer v1 sau rollback window.

## 23. Bài thực hành tổng hợp: thay Order Consumer v1 bằng v2

**Tình huống:** Order Events Queue đang có 180.000 message. Producer phát 250 event/s. Consumer v1 có 10 worker, mỗi worker hoàn tất trung bình 35 event/s. Consumer v2 thêm delivery_window, thay đổi Inventory reservation call và phát FulfillmentRequested v2. Một số event v1 đang nằm trong backlog và DLQ.

### Phần A — Chuẩn bị và đo baseline

1. Ghi queue depth, oldest message age, in-flight count, arrival rate và completion rate.
2. Ghi số event duy nhất trong producer outbox.
3. Ghi consumer v1 version, config revision, worker count và partition/group ownership.
4. Ghi retry policy, visibility/lease, batch size và DLQ state.
5. Xác định database connection budget và Inventory API quota.
6. Chạy query baseline cho order, reservation và fulfillment ledger.

**Câu hỏi cần trả lời:** Với arrival 250 event/s và throughput lý thuyết 350 event/s, backlog có giảm không? Thời gian drain lý tưởng khoảng bao lâu? Những yếu tố nào làm thời gian thực tế dài hơn?

### Phần B — Chuẩn bị consumer v2

1. Deploy v2 với schema reader hỗ trợ event v1/v2.
2. Thêm inbox/idempotency claim theo event_id.
3. Dùng idempotency key cho Inventory reservation.
4. Ghi FulfillmentRequested vào outbox.
5. Cấu hình graceful shutdown để ngừng poll và drain batch.
6. Chạy contract test, duplicate test và sandbox business journey.
7. Xác minh v1 đọc được state mà v2 sẽ ghi trong rollback window.

### Phần C — Canary dưới tải

1. Chọn partition/message group hoặc cohort phù hợp với ordering.
2. Khởi chạy 2 worker v2 và pre-warm dependency.
3. Chuyển một cohort nhỏ sang v2 hoặc dùng shadow read-only trước.
4. Theo dõi completion rate, retry, duplicate, oldest age và dependency.
5. Tăng cohort theo gate, giữ v1 đủ capacity xử lý phần còn lại.
6. Không chuyển producer sang schema v2 cho tới khi consumer liên quan đã sẵn sàng.

### Phần D — Chuyển toàn bộ và drain v1

1. Tăng candidate capacity theo arrival forecast.
2. Chuyển các partition/group còn lại sang v2.
3. Ngừng poll trên v1.
4. Chờ in-flight batch hoàn tất hoặc redelivery an toàn.
5. Xác minh checkpoint/ack không vượt message chưa hoàn tất.
6. Xác nhận backlog và oldest age giảm theo dự báo.
7. Giữ v1 ở trạng thái rollback standby theo RTO.

### Phần E — Đối soát dữ liệu

1. So sánh unique event IDs đã publish với completed/pending/in-flight/DLQ.
2. Kiểm tra duplicate idempotency hits.
3. Kiểm tra mỗi order có trạng thái processing hợp lệ.
4. Kiểm tra reservation không bị duplicate theo business key.
5. Kiểm tra FulfillmentRequested outbox và consumer result.
6. Reconcile các event timeout/unknown outcome trước khi replay.
7. Ghi exception và owner nếu có event chưa thể phân loại.

### Phần F — Diễn tập rollback

1. Mô phỏng v2 lỗi khi Inventory API throttling.
2. Pause traffic promotion và giảm concurrency nếu cần.
3. Drain candidate v2 và giữ message chưa hoàn tất.
4. Xác minh v1 đọc được event/state hiện tại.
5. Chuyển ownership/cohort về v1 theo semantics broker.
6. Theo dõi backlog, duplicate, business completion và DLQ.
7. Nếu v1 không tương thích, giữ consumer ở trạng thái an toàn và roll-forward/adapter thay vì rollback mù.

## 24. Phiếu ghi kết quả capstone

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Baseline | Queue depth, oldest age, arrival/completion, in-flight, DLQ |
| Producer | Version, schema, outbox event IDs và publication rate |
| Consumer v1/v2 | Artifact digest, config revision, worker count và owner |
| Compatibility | Matrix producer/consumer/schema cũ-mới |
| Capacity | Throughput/worker, concurrency, DB pool, Inventory quota |
| Strategy | Rolling/Blue-Green/Canary/Recreate và lý do |
| Drain | Poll stop, active batch, ack/checkpoint và termination |
| Retry | Attempts, backoff, visibility/lease và partial batch failure |
| Idempotency | Event key, claim result, duplicate hit và business effect |
| Backlog | Net drain rate, projected drain time và actual oldest age |
| Data | Order, reservation, outbox, fulfillment và reconciliation |
| DLQ/replay | Reason, schema version, replay batch ID và result |
| Rollback | Target version, ownership, checkpoint và verification |
| Observability | Version metrics, traces, alerts và business SLI |
| Closure | Compatibility window, cleanup gate, owner và release record |

## 25. Tiêu chí chấp nhận và điều kiện dừng

### Có thể promote khi

- Candidate xử lý được event schema cũ và mới theo contract.
- Backlog có net drain rate dương hoặc nằm trong kế hoạch xử lý được phê duyệt.
- Oldest message age nằm trong SLO.
- Không có duplicate business effect.
- Event ledger có thể giải thích mọi event duy nhất trong phạm vi.
- In-flight/ack/checkpoint semantics được xác minh.
- Inventory/database và shared dependency còn headroom.
- Business completion và reconciliation đạt.
- Rollback/roll-forward path đã được xác nhận.

### Phải pause hoặc dừng promotion khi

- Oldest message age tăng vượt ngưỡng.
- Completion rate thấp hơn arrival rate kéo dài.
- Candidate parse error hoặc DLQ tăng.
- Duplicate reservation/payment/fulfillment xuất hiện.
- Checkpoint tiến qua record chưa hoàn tất.
- Consumer v1/v2 không tương thích với event/state đang tồn tại.
- Dependency bị throttling hoặc bão hòa.
- Không xác định được kết quả side effect sau timeout.
- Reconciliation có mismatch chưa giải thích.

Nếu dữ liệu nghiệp vụ có nguy cơ sai, ưu tiên containment và giữ message để điều tra. Không tiếp tục tăng concurrency hoặc replay chỉ để làm backlog giảm trên dashboard.

## 26. Những lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ kiểm tra worker Ready | Không biết consumer xử lý message đúng hay không | Gate bằng backlog, business completion và reconciliation |
| Dừng v1 ngay | In-flight message redelivery hoặc batch bị mất trạng thái | Graceful drain và checkpoint |
| Chạy v1/v2 cùng poll không kiểm soát | Ordering/ownership khó dự đoán | Phân chia partition/group hoặc dùng broker semantics rõ |
| V2 không đọc event cũ | Backlog cũ vào retry/DLQ | Consumer-first compatibility |
| Dùng invocation ID làm idempotency key | Retry có key mới, tạo duplicate | Stable event/business operation ID |
| Ack trước khi commit | Message mất dù business state chưa bền vững | Commit state rồi ack theo transaction semantics |
| Commit checkpoint quá xa | Bỏ qua record chưa xử lý | Checkpoint theo contiguous completed offset |
| Replay DLQ toàn bộ | Duplicate side effect | Reconcile và replay batch nhỏ |
| Tăng worker không giới hạn | Database/API quá tải | Capacity budget và concurrency cap |
| Chỉ xem queue depth | Bỏ sót message già hoặc partition kẹt | Theo dõi oldest age/lag |
| So sánh attempts với orders | Kết luận sai duplicate/loss | Đối chiếu distinct event ID và business key |
| Rollback code mà bỏ state | Consumer cũ không hiểu dữ liệu mới | Compatibility matrix và recovery plan |

## 27. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành capstone khi có thể:

1. Đo backlog, in-flight, arrival/completion rate và oldest message age.
2. Tính net drain rate và ước lượng thời gian xử lý backlog.
3. Lập producer/consumer/schema compatibility matrix.
4. Chọn Rolling, Blue-Green, Canary hoặc Recreate phù hợp với queue semantics.
5. Triển khai consumer mới dưới tải mà producer vẫn hoạt động.
6. Drain consumer cũ và bảo toàn acknowledgement/checkpoint.
7. Thiết kế inbox/idempotency và chống duplicate side effect.
8. Xử lý batch partial failure, retry, visibility/lease và DLQ.
9. Reconcile event ID với order, reservation và fulfillment state.
10. Quan sát consumer version, queue lag, throughput và business completion.
11. Thực hiện rollback/roll-forward mà không làm mất message hoặc checkpoint.
12. Lưu evidence và giải thích được mọi event chưa ở trạng thái hoàn tất.

Thành công của một lần thay consumer không được xác định bằng việc phiên bản mới đã chạy hay queue depth đã giảm. Nhóm phải chứng minh message tồn đọng được xử lý theo contract, message đang chạy được drain hoặc redeliver an toàn, duplicate delivery không tạo duplicate nghiệp vụ, và mọi event đều có trạng thái cuối có thể truy vết. Khi capacity, compatibility, idempotency, checkpoint và reconciliation được kiểm soát cùng nhau, consumer có thể được thay dưới tải mà không phải dừng producer hoặc đánh đổi tính đúng đắn của dữ liệu.
