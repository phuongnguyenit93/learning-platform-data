# Đánh giá hệ thống sự kiện cùng độ trễ, tồn đọng và xử lý lặp

Một hệ thống xử lý sự kiện có thể tiếp tục trả HTTP 200 trong khi các đơn hàng, thanh toán hoặc thông báo đang nằm trong queue nhiều phút. Dashboard của broker có thể hiển thị consumer đang chạy, nhưng tuổi message lâu nhất vẫn tăng. Một producer có thể gửi lại event sau timeout dù consumer đã hoàn tất nghiệp vụ, khiến cùng một side effect được thực hiện hai lần. Nếu đội chỉ theo dõi trạng thái process hoặc tổng số message, những vấn đề này thường chỉ được phát hiện khi người dùng báo dữ liệu cập nhật chậm, giao dịch trùng hoặc trạng thái giữa các hệ thống không nhất quán.

**Đánh giá hệ thống sự kiện cùng độ trễ, tồn đọng và xử lý lặp** là việc kiểm tra toàn bộ đường đi của event, đo thời gian từ lúc phát sinh đến khi nghiệp vụ hoàn tất, xác định khả năng xử lý tải, phát hiện backlog và xác minh hệ thống chịu được việc giao nhận lặp. Đánh giá cần kết hợp telemetry của producer, broker, consumer, database và downstream dependency; kiểm tra retry, dead-letter queue (DLQ), ordering, idempotency và replay; sau đó chứng minh bằng các bài thực hành có kết quả đo được.

Trong module DevOps Reliability Operations, event-driven workflow có thể nằm trên critical path của service hoặc hỗ trợ tác vụ bất đồng bộ. Người vận hành cần biết khi nào độ trễ là bình thường, khi nào backlog đang vượt khả năng drain, khi nào duplicate delivery là hành vi dự kiến và khi nào duplicate business effect là lỗi dữ liệu. Operational Readiness Review (ORR) cần xác nhận có SLI, dashboard, alert, capacity headroom, quy trình xử lý poison message, replay an toàn và owner có thể điều tra từ event ID đến kết quả nghiệp vụ.

## 1. Mô hình hóa đường đi end-to-end của event

Trước khi đo latency hoặc backlog, cần biết event đi qua những thành phần nào và thời điểm nào có thể quan sát được. Một event thường đi qua producer, outbox hoặc event gateway, broker, partition, consumer, database và một hoặc nhiều downstream service.

### Các chặng cần nhận diện

1. Business action xảy ra trong service nguồn.
2. Event được tạo và ghi vào outbox hoặc gửi đến broker.
3. Broker xác nhận nhận event.
4. Event được lưu, replicate và phân phối tới partition/subscription.
5. Consumer nhận message.
6. Consumer xác thực schema, kiểm tra trạng thái và thực hiện nghiệp vụ.
7. Consumer ghi kết quả hoặc side effect.
8. Consumer commit offset hoặc acknowledgement.
9. Downstream consumer tiếp tục xử lý nếu có chuỗi event.
10. Business state cuối cùng được xác nhận hoặc đối soát.

### Phân biệt các thời điểm

| Timestamp | Ý nghĩa | Nguồn có thể ghi |
|---|---|---|
| event_created_at | Producer tạo event | Application/outbox |
| publish_started_at | Bắt đầu gửi event | Producer telemetry |
| broker_accepted_at | Broker xác nhận nhận | Broker/producer ack |
| consumer_received_at | Consumer nhận message | Consumer telemetry |
| processing_started_at | Bắt đầu xử lý nghiệp vụ | Consumer |
| side_effect_committed_at | Ghi side effect thành công | Database/downstream |
| ack_or_offset_committed_at | Acknowledge hoặc commit offset | Consumer/broker |
| business_completed_at | Workflow đạt trạng thái cuối | Business state/audit |

Không phải broker nào cũng cung cấp mọi timestamp. Nếu thiếu, cần ghi rõ giới hạn đo và chọn các mốc thay thế có ý nghĩa.

### Vẽ event flow

~~~mermaid
flowchart LR
    A["Business transaction"] --> B["Outbox / Producer"]
    B --> C["Broker"]
    C --> D["Partition / Subscription"]
    D --> E["Consumer"]
    E --> F["Database / Side effect"]
    F --> G["Ack / Offset commit"]
    E --> H["Downstream event"]
    H --> I["Next consumer"]
    I --> J["Business completion"]
    B -.-> K["Producer telemetry"]
    C -.-> L["Broker metrics"]
    E -.-> M["Consumer telemetry"]
    F -.-> N["Data and audit evidence"]
~~~

Sơ đồ phải chỉ ra ranh giới ownership, retry path, DLQ, replay path và dependency có thể gây chậm. Một event có thể được xử lý qua nhiều topic; cần xác định event nào là đầu vào, event nào là kết quả và đâu là trạng thái nghiệp vụ cuối.

## 2. Xác định event contract và định danh giao dịch

Đánh giá độ trễ và xử lý lặp cần định danh được cùng một event qua các chặng. Nếu producer và consumer không chia sẻ correlation key hoặc event ID ổn định, việc nối log và phát hiện duplicate sẽ thiếu tin cậy.

### Trường dữ liệu nên có

- event_id: định danh duy nhất cho một event logic.
- event_type: loại event và version.
- aggregate_id hoặc entity_id: đối tượng nghiệp vụ liên quan.
- aggregate_version hoặc sequence: thứ tự thay đổi nếu cần.
- correlation_id: liên kết các event cùng workflow.
- causation_id: event hoặc command đã tạo ra event hiện tại.
- occurred_at: thời điểm nghiệp vụ xảy ra.
- produced_at: thời điểm producer tạo/publish.
- schema_version: phiên bản contract.
- producer_name: service tạo event.
- trace_id: liên kết distributed trace.
- tenant hoặc partition key nếu mô hình cho phép.

Không dùng customer identifier hoặc dữ liệu nhạy cảm làm key quan sát nếu không cần thiết. Event ID cần không chứa secret và không làm lộ thông tin cá nhân.

### Event identity và business identity

Một event có thể được publish nhiều lần với cùng event_id. Hai event khác nhau có thể cùng mô tả một business operation nếu producer tạo ID mới khi retry. Vì vậy cần phân biệt:
- Event identity: event cụ thể trong event stream.
- Business operation identity: giao dịch nghiệp vụ cần thực hiện đúng một lần về mặt kết quả.
- Delivery attempt identity: lần giao nhận cụ thể.
- Trace/correlation identity: nhóm thao tác có liên quan.

Ví dụ, một lệnh thanh toán có payment_operation_id cố định. Producer có thể tạo event PaymentRequested với event_id ổn định. Nếu publish retry tạo event ID mới nhưng giữ operation ID cũ, consumer vẫn cần bảo vệ business effect bằng operation ID.

### Contract cần quy định

- Schema và compatibility policy.
- Event ID uniqueness scope.
- Partition key và ordering requirement.
- Retry semantics.
- Consumer acknowledgement semantics.
- Idempotency key và retention window.
- Event timestamp semantics/timezone.
- Payload classification và minimization.
- Versioning và deprecation.
- Owner và support route.

Nếu contract không xác định duplicate semantics, các đội có thể hiểu khác nhau về việc retry là an toàn hay không.

## 3. Phân biệt latency, lag, backlog và throughput

Các chỉ số này có liên hệ nhưng mô tả vấn đề khác nhau. Không dùng một số liệu queue depth để đại diện toàn bộ sức khỏe event pipeline.

- **End-to-end event latency:** thời gian từ business event được tạo đến khi business outcome hoàn tất.
- **Publish latency:** thời gian producer gửi event đến khi broker xác nhận.
- **Broker residence time:** thời gian event nằm trong broker trước khi consumer nhận.
- **Consumer processing time:** thời gian consumer xử lý một message.
- **Acknowledgement/commit delay:** thời gian từ khi xử lý xong đến khi broker ghi nhận ack/offset.
- **Consumer lag:** khoảng cách giữa vị trí consumer đã xử lý và vị trí mới nhất của partition/log.
- **Backlog:** số lượng message chưa xử lý hoặc chưa hoàn tất theo định nghĩa của hệ thống.
- **Oldest message age:** tuổi của message chưa được xử lý lâu nhất.
- **Throughput:** số event được publish, nhận hoặc hoàn tất trong một đơn vị thời gian.
- **Drain rate:** tốc độ backlog giảm khi consumer xử lý nhanh hơn tốc độ message mới đến.

### Bảng phân biệt

| Metric | Câu hỏi trả lời | Điểm mù nếu dùng riêng |
|---|---|---|
| Queue depth | Có bao nhiêu message đang chờ? | Không biết tuổi và tốc độ đến/đi |
| Oldest message age | Message chờ lâu nhất bao lâu? | Không cho biết toàn bộ backlog |
| Consumer lag | Consumer đang cách head của stream bao xa? | Có thể không tương đương thời gian chờ |
| Processing duration | Consumer xử lý một message mất bao lâu? | Không gồm thời gian chờ trong broker |
| End-to-end latency | Business outcome hoàn tất sau bao lâu? | Cần instrument xuyên nhiều service |
| Throughput | Hệ thống xử lý được bao nhiêu mỗi giây? | Có thể cao nhưng vẫn tồn đọng message cũ |
| DLQ count | Có bao nhiêu message bị chuyển lỗi? | Không phản ánh retry hoặc lỗi đã bị drop |
| Duplicate rate | Delivery hoặc event lặp xảy ra bao nhiêu? | Không tự chứng minh side effect bị lặp |

Consumer lag có thể được đo bằng offset difference, sequence difference hoặc thời gian event. Cần ghi semantics cụ thể theo broker. Với queue FIFO, age có thể dễ diễn giải hơn; với partitioned log, offset lag cần kết hợp event timestamp và processing rate.

## 4. Định nghĩa SLI cho event processing

SLI cần phản ánh trải nghiệm hoặc kết quả nghiệp vụ, không chỉ trạng thái hạ tầng.

### SLI latency

Có thể đo:
- Time from event occurrence to business completion.
- Time from broker acceptance to consumer acknowledgement.
- Oldest unprocessed event age.
- p50, p95, p99 processing latency.
- End-to-end latency theo event type hoặc business journey.

Cần xác định event nào thuộc denominator. Ví dụ, event đã vào DLQ không nên biến mất khỏi phép đo chỉ vì consumer không còn xử lý nó.

### SLI freshness và timeliness

Với event cập nhật trạng thái đơn hàng, người dùng quan tâm dữ liệu mới đến chậm bao lâu. Có thể đo tỷ lệ event hoàn tất trong SLA freshness:

\[
\text{Timely completion ratio} =
\frac{\text{Events completed within target}}{\text{Eligible events created}}
\]

Nếu target là 60 giây, mẫu số phải gồm mọi event đủ điều kiện trong thời gian quan sát, kể cả event đang pending hoặc failed nếu mục tiêu là đo khả năng hoàn tất đúng hạn.

### SLI throughput và completion

- Events accepted per second.
- Events successfully completed per second.
- Business operations completed per minute.
- Completion ratio theo event type.
- Backlog drain rate sau peak.
- Reconciliation mismatch rate.

Producer accepted rate cao nhưng completion rate thấp là tín hiệu pipeline đang tích lũy việc chưa hoàn tất.

### SLI duplicate và correctness

Có thể đo:
- Duplicate delivery rate.
- Duplicate business operation rate.
- Idempotency conflict rate.
- Duplicate side-effect count.
- Event loss hoặc missing completion rate.
- Out-of-order event rate khi ordering có yêu cầu.
- Reconciliation mismatch rate.

Duplicate delivery có thể là bình thường với at-least-once delivery. SLI correctness cần tập trung vào business effect bị lặp, event bị mất hoặc trạng thái sai.

### SLO cần gắn với business impact

Ví dụ minh họa:
- 99% OrderStatusChanged được áp dụng trong vòng 60 giây.
- 99,9% payment operation không tạo hơn một settlement effect.
- 99% backlog sau batch peak được drain trong 15 phút.
- Không có event quan trọng bị mất âm thầm.
- DLQ critical được triage trong 10 phút.

Các mục tiêu phải dựa trên yêu cầu nghiệp vụ và kiến trúc thực tế. Không lấy ngưỡng ví dụ làm mặc định.

## 5. Đo end-to-end latency đúng cách

Đo latency xuyên nhiều service cần timestamp đáng tin cậy và cách xử lý clock skew.

### Instrumentation

- Ghi event_created_at ở producer.
- Ghi broker accepted hoặc publish ack nếu có.
- Ghi consumer_received_at.
- Ghi processing_started_at và processing_completed_at.
- Ghi side_effect_committed_at.
- Ghi business_completed_at từ trạng thái cuối.
- Propagate trace_id, correlation_id và event_id.
- Dùng UTC và đồng bộ clock trên các node.

### Clock skew

Nếu producer và consumer lệch đồng hồ, phép trừ timestamp có thể âm hoặc phóng đại. Cần:
- Đồng bộ NTP/clock service.
- Theo dõi clock offset.
- Dùng monotonic clock để đo duration trong cùng process.
- Không so sánh timestamp giữa host nếu offset chưa được biết.
- Gắn quality flag cho measurement có clock uncertainty.

### Histogram và percentile

Không chỉ dùng average. Một số ít message rất chậm có thể ảnh hưởng lớn tới trải nghiệm dù average vẫn tốt. Theo dõi p50, p95, p99 và maximum/oldest age với histogram phù hợp.

### Latency budget theo chặng

Ví dụ mục tiêu end-to-end 60 giây có thể phân bổ:
- Publish/outbox: 2 giây.
- Broker wait: 10 giây.
- Consumer processing: 15 giây.
- Downstream completion: 25 giây.
- Acknowledge/settlement margin: 8 giây.

Đây là budget minh họa. Nếu một chặng tiêu thụ hết budget, các chặng sau không còn khoảng dự phòng. Dùng trace và timestamps để xác định nơi latency tích lũy.

## 6. Phân tích backlog và tốc độ drain

Queue depth là ảnh chụp số lượng. Để biết backlog có đang phục hồi hay không, cần xem arrival rate và completion rate cùng nhau.

### Quan hệ cơ bản

Nếu:
- \(\lambda\) là tốc độ event đến mỗi giây.
- \(\mu\) là tốc độ event hoàn tất mỗi giây.
- \(B\) là backlog hiện tại.

Khi \(\mu > \lambda\), backlog có thể giảm. Khi \(\mu < \lambda\), backlog tăng. Nếu tốc độ ổn định và không có giới hạn khác, thời gian drain gần đúng:

\[
T_{\text{drain}} \approx \frac{B}{\mu - \lambda}
\]

Ví dụ: backlog 120.000 event, consumer hoàn tất 500 event/s và producer tiếp tục tạo 200 event/s:

\[
T_{\text{drain}} \approx \frac{120.000}{500-200}=400\text{ giây}
\]

Tương đương khoảng 6 phút 40 giây. Ước lượng này chỉ có giá trị khi rate tương đối ổn định, message cost đồng đều và downstream không bị giới hạn.

### Khi công thức không còn phù hợp

- Message có kích thước hoặc processing cost rất khác nhau.
- Producer traffic tăng theo burst.
- Consumer autoscaling có thời gian khởi động.
- Partition/key bị skew.
- Downstream dependency có quota.
- Retry làm một event được xử lý nhiều lần.
- Backlog gồm message poison hoặc bị khóa theo ordering.
- Consumer đang bị throttling hoặc rebalance.

Khi đó cần dùng lịch sử drain thực tế và mô phỏng workload.

### Oldest message age quan trọng

Queue depth có thể giảm nhưng message cũ vẫn bị kẹt ở một partition hoặc poison event. Oldest age tăng cho thấy một phần nghiệp vụ không được phục vụ dù tổng throughput cao.

Theo dõi oldest age:
- Theo queue/topic/subscription.
- Theo partition hoặc shard.
- Theo event type.
- Theo tenant/workload khi phù hợp.
- Theo priority lane.
- Theo trạng thái retry/DLQ.

## 7. Phân tích consumer capacity và saturation

Consumer capacity cần được đo theo số event hoàn tất và tài nguyên downstream, không chỉ CPU của process.

### Tín hiệu consumer

- Active consumer instances.
- Concurrent handlers.
- Processing rate.
- Processing duration distribution.
- In-flight messages.
- Ack/commit latency.
- Retry rate.
- Error rate theo event type.
- Pause/rebalance count.
- Thread/connection pool saturation.
- Memory, CPU, GC và I/O.
- Downstream request rate và latency.

### Consumer scaling

Tăng consumer instances chỉ có ích khi:
- Có đủ partition hoặc concurrency.
- Broker cho phép thêm consumer.
- Downstream database/API còn headroom.
- Ordering requirement không giới hạn song song.
- Consumer có idempotency an toàn.
- Autoscaling metric phản ánh backlog và age.
- Scale-up không làm rebalance kéo dài hoặc gây connection storm.

### Partition bottleneck

Với broker partitioned, số consumer hữu ích có thể bị giới hạn bởi số partition. Một key nóng có thể khiến một partition backlog tăng dù các partition khác rảnh.

Kiểm tra:
- Lag theo partition.
- Message rate theo partition.
- Key distribution.
- Consumer assignment.
- Processing time theo key/event type.
- Rebalance và partition ownership changes.

Không tăng consumer vô hạn nếu bottleneck nằm ở một partition nóng hoặc downstream shared database.

### Capacity test

Thực hiện test với:
- Expected average traffic.
- Peak/burst traffic.
- Message size và schema thực tế.
- Slow downstream.
- Consumer restart/rebalance.
- Retry và duplicate delivery.
- Backlog drain sau peak.
- Failure của một zone/instance.

Kết quả cần có throughput, p95/p99 latency, oldest age, backlog trend, error/retry rate, resource saturation và business correctness.

## 8. Phân biệt delivery semantics và duplicate delivery

Hệ thống event thường có các delivery guarantee khác nhau. Không thể suy ra exactly-once business effect chỉ từ cấu hình broker.

### At-most-once

Message có thể bị mất nhưng không được giao lại sau một số tình huống. Phù hợp với một số telemetry hoặc signal có thể bỏ qua, nếu business chấp nhận.

### At-least-once

Message được retry cho tới khi acknowledgement hoặc điều kiện thành công. Consumer có thể nhận cùng message nhiều lần. Đây là mô hình phổ biến và yêu cầu idempotency.

### Exactly-once trong phạm vi hẹp

Một số broker cung cấp transaction hoặc exactly-once semantics trong một ranh giới nhất định, ví dụ giữa consume và produce trong cùng hệ thống. Điều đó không tự bảo đảm một external API, database hoặc payment provider chỉ thực hiện side effect đúng một lần.

### Duplicate delivery có thể xảy ra khi

- Consumer xử lý xong nhưng crash trước khi commit offset.
- Ack bị mất trên network.
- Producer retry sau timeout dù broker đã nhận.
- Broker redeliver message chưa ack.
- Consumer rebalance trong khi message đang in-flight.
- Operator replay event.
- DLQ được redrive.
- Outbox publisher gửi lại record chưa đánh dấu published.
- Retry policy của downstream gửi lại request.

Duplicate delivery không nhất thiết là lỗi. Duplicate business effect mới là vấn đề cần ngăn chặn hoặc đối soát.

## 9. Thiết kế idempotency cho business effect

Idempotency nghĩa là cùng một business operation được thực hiện lặp lại nhưng trạng thái cuối không thay đổi thêm ngoài kết quả mong muốn.

### Pattern idempotency key

- Chọn key ổn định cho business operation.
- Tạo unique constraint hoặc idempotency record ở nơi ghi side effect.
- Trong một transaction, kiểm tra key, ghi kết quả và commit.
- Khi key đã tồn tại, trả lại kết quả trước đó hoặc no-op.
- Ghi trạng thái processing/completed/failed phù hợp.
- Đặt retention window dài hơn khoảng retry/replay tối đa.
- Có quy trình xử lý key conflict và record bị kẹt.

### Inbox pattern

Consumer lưu event_id hoặc operation_id vào inbox table có unique key. Side effect và inbox record nên được commit trong cùng transaction nếu cùng database.

~~~sql
BEGIN;

INSERT INTO processed_events(event_id, processed_at)
VALUES (:event_id, CURRENT_TIMESTAMP)
ON CONFLICT (event_id) DO NOTHING;

-- Chỉ áp dụng business update khi insert mới thành công.
-- Kiểm tra số row bị insert trước khi tiếp tục.

COMMIT;
~~~

Đây là pseudo SQL theo cú pháp phổ biến; cách kiểm tra insert result và transaction cần điều chỉnh theo database. Nếu side effect nằm ở hệ thống ngoài, transaction local không đủ để đảm bảo atomicity.

### External side effect

Với payment provider, email provider hoặc API bên ngoài:
- Gửi idempotency key nếu provider hỗ trợ.
- Lưu request/response correlation.
- Xử lý timeout như kết quả chưa xác định, không mặc định thất bại.
- Truy vấn trạng thái operation trước khi retry nếu API cho phép.
- Dùng reconciliation khi không thể xác định kết quả.
- Không tạo key mới cho cùng business operation khi retry.

### Idempotency window

Nếu inbox record chỉ giữ 24 giờ nhưng DLQ có thể replay sau 7 ngày, replay có thể tạo side effect lặp. Retention của idempotency key cần khớp với:
- Broker retention.
- Retry schedule.
- DLQ retention.
- Replay policy.
- Business settlement/return window.
- Audit requirement.

Không xóa idempotency record trước khi mọi đường replay liên quan đã hết hiệu lực.

## 10. Ordering, sequence và stale event

Một số nghiệp vụ cần xử lý event theo thứ tự. Queue hoặc broker có thể chỉ bảo đảm ordering trong một partition hoặc theo một key.

### Khi ordering quan trọng

- Account balance.
- Inventory reservation.
- Order state transitions.
- Subscription lifecycle.
- Payment authorization/capture/refund.
- Configuration changes.
- Entity version updates.

### Kiểm tra sequence

Event có thể mang aggregate_version hoặc sequence number. Consumer kiểm tra:
- Event version có bằng version kế tiếp mong đợi không?
- Event đã cũ hơn trạng thái hiện tại chưa?
- Có gap sequence cần chờ hoặc reconcile không?
- Event mới đến trước event cũ do retry/replay không?
- Có thể xử lý song song giữa các aggregate không?

### Chiến lược

- Partition theo aggregate key khi cần ordering.
- Dùng version check trong database.
- Buffer hoặc retry event đến sớm.
- Reject/quarantine stale event theo policy.
- Có reconciliation cho sequence gap.
- Không giả định timestamp là thứ tự tuyệt đối giữa producer.

Tăng partition count hoặc đổi key có thể làm thay đổi ordering semantics. Cần đánh giá trước khi thay đổi.

## 11. Retry, backoff và poison message

Retry giúp phục hồi lỗi tạm thời nhưng có thể tạo retry storm và làm backlog tăng nhanh.

### Phân loại lỗi

- Transient: timeout, connection reset, temporary unavailable.
- Throttling: quota/rate limit.
- Dependency unavailable: downstream outage.
- Permanent: schema invalid, unsupported event type.
- Business rejection: điều kiện nghiệp vụ không hợp lệ.
- Poison message: cùng event liên tục thất bại do payload hoặc logic.

### Retry policy

Cần xác định:
- Maximum attempts.
- Exponential backoff.
- Jitter.
- Maximum retry age.
- Retryable error classification.
- Per-event hoặc per-destination retry budget.
- Circuit breaker.
- Concurrency limit.
- DLQ routing.
- Alert và owner.

Không retry vô hạn với khoảng delay cố định. Nhiều consumer retry cùng lúc có thể đồng loạt đánh vào dependency khi nó vừa phục hồi.

### Poison message

Dấu hiệu:
- Cùng event_id xuất hiện nhiều lần.
- Cùng partition liên tục bị block.
- Processing error lặp lại với cùng schema/field.
- Retry count tăng nhưng completion không tăng.
- Oldest age tăng trong khi throughput tổng vẫn cao.

Xử lý:
1. Xác định event ID, type, schema version và failure.
2. Xác định message có chứa dữ liệu nhạy cảm không.
3. Cách ly theo DLQ/quarantine policy.
4. Giữ nguyên payload và metadata theo retention.
5. Tạo finding nếu lỗi do schema/producer.
6. Không bỏ qua message nếu có thể làm sai business state.
7. Chỉ redrive sau khi fix và kiểm tra idempotency.

## 12. DLQ và replay an toàn

DLQ giúp tách message lỗi khỏi luồng chính, nhưng không phải kho lưu trữ vô thời hạn hoặc cách để quên message.

### DLQ record cần có

- Original event_id.
- Original topic/queue/partition.
- Original offset hoặc delivery reference.
- First failed at và last failed at.
- Attempt count.
- Error category/code.
- Consumer version.
- Schema version.
- Trace/correlation ID.
- Replay status.
- Operator/action reference.

### Quy trình redrive

1. Xác định nguyên nhân thất bại.
2. Xác nhận fix đã triển khai.
3. Xác minh schema compatibility.
4. Kiểm tra business operation đã có side effect chưa.
5. Chọn batch nhỏ và scope cụ thể.
6. Dùng idempotency key ổn định.
7. Giới hạn replay rate.
8. Theo dõi latency, backlog, error và duplicate.
9. Xác minh business state/reconciliation.
10. Ghi operator, approval, event range và kết quả.

Không replay toàn bộ DLQ vào production chỉ để giảm số lượng. Một event có thể đã được xử lý thành công trước khi ack bị mất.

### Replay trong môi trường test

Dùng bản sao dữ liệu đã được bảo vệ hoặc synthetic event. Không đưa payload production nhạy cảm sang môi trường kém kiểm soát. Cần masking và access policy phù hợp.

## 13. Quan sát backlog và event correctness

Một dashboard hữu ích cần liên kết broker, consumer và business state.

### Broker panels

- Publish rate.
- Broker accepted rate.
- Queue depth hoặc log end offset.
- Oldest message age.
- Consumer lag theo partition.
- Retention usage.
- Replication/ISR health.
- Throttling/quota.
- Rebalance hoặc ownership changes.

### Consumer panels

- Active instances.
- Processing rate.
- Processing duration p50/p95/p99.
- In-flight messages.
- Retry count/rate.
- Ack/commit latency.
- Error rate theo category.
- DLQ inflow/outflow.
- CPU/memory/GC/thread pool.
- Downstream request rate/latency.

### Business correctness panels

- Operations completed.
- Event-to-business completion latency.
- Duplicate business effect count.
- Idempotency conflict.
- Missing completion.
- Out-of-order/stale event.
- Reconciliation mismatch.
- Customer-visible freshness.

### Correlation

Dashboard và logs nên cho phép drill-down từ:
- Service → topic/queue.
- Topic → partition.
- Partition → consumer group.
- Event ID → delivery attempts.
- Business operation ID → side effects.
- Trace ID → downstream calls.
- Incident → deployment/config change.

Không đưa raw payload vào metric label. Event ID có cardinality cao, nên dùng trong logs/traces hoặc lookup store thay vì label metric.

## 14. Thiết kế alert có thể hành động

Alert nên phát hiện tác động và cho biết nơi bắt đầu điều tra.

### Alert cần xem xét

| Alert | Điều kiện ví dụ | Hành động đầu tiên |
|---|---|---|
| End-to-end latency | p99 vượt SLO trong cửa sổ định nghĩa | Xem latency breakdown theo chặng |
| Oldest message age | Vượt freshness target | Xác định queue/partition và event type |
| Backlog growth | Arrival rate lớn hơn completion kéo dài | Kiểm tra consumer capacity và downstream |
| Drain time | Forecast drain vượt recovery target | Tính lại rate và giảm incoming load |
| Consumer lag | Lag tăng hoặc một partition lệch lớn | Kiểm tra assignment, hot key và consumer health |
| Retry storm | Retry rate tăng nhanh | Phân loại lỗi và giới hạn retry |
| DLQ inflow | DLQ tăng trên ngưỡng | Triage poison message và owner |
| Duplicate effect | Business idempotency conflict hoặc repeated side effect | Mở data correctness incident |
| Commit delay | Processing xong nhưng ack/offset trễ | Kiểm tra broker/network/consumer |
| Missing completion | Event được nhận nhưng không có business outcome | Trace event ID và đối soát |

### Severity

- Info: burst dự kiến, backlog đang drain trong budget.
- Warning: oldest age hoặc lag tăng nhưng business SLO còn trong margin.
- High: freshness SLO có nguy cơ vi phạm, DLQ hoặc retry tăng kéo dài.
- Critical: duplicate payment/order effect, event loss, data corruption hoặc backlog ảnh hưởng critical journey.

### Alert payload

Nên có:
- Service, environment và topic/queue.
- Consumer group và partition nếu liên quan.
- Metric hiện tại, baseline và threshold.
- Oldest age và estimated drain time.
- Arrival/completion rate.
- Retry/DLQ rate.
- Event type hoặc business journey.
- Dashboard và runbook link.
- Owner và escalation route.
- Recent deployment/config change.

Không page chỉ vì queue depth cao trong một đợt batch đã lên lịch nếu oldest age, drain time và business SLO vẫn nằm trong giới hạn. Ngược lại, queue depth nhỏ vẫn có thể critical nếu message duy nhất là giao dịch quan trọng bị kẹt.

## 15. Runbook: backlog tăng liên tục

### Mục tiêu

Khôi phục khả năng drain backlog mà không làm quá tải downstream hoặc tạo duplicate side effect.

### Triage

1. Xác định queue/topic, consumer group và environment.
2. So sánh arrival rate với completion rate.
3. Kiểm tra oldest message age và lag theo partition.
4. Kiểm tra consumer instances, active handlers và processing duration.
5. Kiểm tra retry/DLQ.
6. Xác định dependency latency, quota và error.
7. Xem deployment, schema hoặc configuration change gần nhất.
8. Ước lượng drain time với rate hiện tại.

### Mitigation

- Giảm producer rate hoặc admission theo policy.
- Tạm dừng non-critical producer nếu đã được phê duyệt.
- Scale consumer khi partition và downstream còn headroom.
- Giảm retry storm và áp dụng backoff.
- Cách ly poison message theo DLQ policy.
- Tăng downstream capacity có kiểm soát.
- Chuyển chức năng sang degraded mode nếu business policy cho phép.

### Xác minh

- Completion rate cao hơn arrival rate.
- Oldest age giảm.
- Backlog drain theo forecast.
- Downstream latency và saturation không xấu đi.
- DLQ/retry không tăng.
- Business completion và reconciliation đạt.

## 16. Runbook: duplicate business effect

### Mục tiêu

Ngăn duplicate tiếp tục xảy ra, xác định phạm vi giao dịch bị ảnh hưởng và khôi phục tính đúng đắn của dữ liệu.

### Triage

- Xác định business operation ID và event ID.
- Đếm delivery attempts và consumer versions.
- Kiểm tra commit/ack timeline.
- Kiểm tra idempotency store/inbox record.
- Kiểm tra unique constraint và transaction boundary.
- Kiểm tra external provider idempotency.
- Xác định side effect đã xảy ra bao nhiêu lần.
- Đánh giá customer, finance và data impact.

### Containment

- Tạm dừng consumer hoặc loại event type bị lỗi theo policy.
- Không xóa inbox/idempotency records.
- Chặn replay tự động nếu có nguy cơ lặp.
- Cô lập external operation hoặc bật reconciliation gate.
- Gọi data/business owner nếu cần hoàn tiền hoặc sửa state.
- Mở incident phù hợp severity.

### Recovery

- Sửa idempotency key hoặc transaction boundary.
- Triển khai fix và test duplicate delivery.
- Đối soát operation đã bị lặp.
- Thực hiện compensating transaction theo authority.
- Xác minh không còn duplicate effect.
- Lưu audit và customer-impact record.

Không tự xóa bản ghi trùng hoặc cập nhật balance trực tiếp khi chưa có quy trình nghiệp vụ và phê duyệt.

## 17. Runbook: consumer xử lý chậm hoặc không commit

### Dấu hiệu

- Processing duration tăng.
- In-flight messages tăng.
- Consumer lag tăng nhưng CPU có thể thấp.
- Ack/commit delay cao.
- Rebalance liên tục.
- Consumer health check xanh nhưng completion rate thấp.

### Điều tra

- Thread pool, lock contention và connection pool.
- Downstream latency/timeouts.
- GC pause và memory pressure.
- Synchronous call trong handler.
- Batch size và commit interval.
- Consumer timeout/max poll interval.
- Partition assignment và hot key.
- Network hoặc broker throttling.

### Hành động

- Dừng rollout nếu regression trùng release.
- Giảm concurrency nếu downstream bị quá tải.
- Tăng concurrency nếu bottleneck nằm trong consumer và downstream còn headroom.
- Tách slow event type hoặc workload class nếu thiết kế hỗ trợ.
- Điều chỉnh batch/commit theo policy đã test.
- Escalate broker/platform/database owner nếu bottleneck ngoài service.

### Xác minh

- Processing duration và commit delay giảm.
- Consumer lag và oldest age giảm.
- Không tăng duplicate hoặc lost event.
- Rebalance ổn định.
- Business completion được xác nhận.

## 18. Runbook: poison message và DLQ tăng

### Triage

- Xác định event type, schema version và producer.
- So sánh payload metadata với contract.
- Kiểm tra exception stack/error category.
- Xác định cùng message có block partition không.
- Xem retry attempt và DLQ rate.
- Xác minh có thay đổi producer/consumer gần đây.

### Hành động

- Cách ly message theo policy.
- Không log payload nhạy cảm.
- Báo producer owner nếu contract sai.
- Sửa consumer hoặc schema compatibility.
- Tạo test case từ payload đã được bảo vệ.
- Xác minh fix với representative event.
- Redrive theo batch nhỏ và rate limit.

### Xác minh

- DLQ inflow giảm.
- Redrive success rate đạt.
- Không tạo duplicate side effect.
- Business state được reconcile.
- Poison pattern không tái xuất hiện.

## 19. Thực hành: đo latency và backlog trong một đợt tăng tải

### Bối cảnh

Order API phát event OrderSubmitted vào broker. Consumer bình thường xử lý khoảng 400 event/s. Trong chiến dịch, producer tăng lên 650 event/s trong 20 phút. Dashboard cho thấy queue depth tăng, p99 event-to-completion latency từ 12 giây lên 95 giây và oldest age đạt 4 phút.

### Nhiệm vụ

1. Xác định event flow và timestamp có sẵn.
2. Tính chênh lệch arrival/completion rate.
3. Xác định queue/topic và partition chịu backlog lớn nhất.
4. Kiểm tra consumer capacity, downstream latency và quota.
5. Ước lượng drain time.
6. Đề xuất mitigation có giới hạn.
7. Xác định alert và business update cần gửi.
8. Xác minh backlog đã drain và SLO trở lại.

### Dữ liệu mẫu

| Metric | Trước peak | Trong peak |
|---|---:|---:|
| Producer rate | 380/s | 650/s |
| Consumer completion rate | 400/s | 420/s |
| Queue depth | 2.000 | 278.000 |
| Oldest message age | 8 s | 240 s |
| p99 end-to-end latency | 12 s | 95 s |
| Downstream API p99 | 120 ms | 900 ms |
| Retry rate | 0,4% | 8,5% |

### Phân tích

Producer tạo thêm khoảng 230 event/s so với consumer completion. Trong 20 phút, backlog tăng gần 276.000 event, phù hợp với queue depth quan sát. Downstream API p99 tăng mạnh và retry rate cao cho thấy scale consumer đơn thuần có thể làm dependency quá tải hơn.

### Quyết định thực hành

- Giữ consumer concurrency trong giới hạn downstream.
- Giới hạn producer/admission cho non-critical workload.
- Kiểm tra retry policy và áp dụng backoff/jitter.
- Gọi downstream owner để xác định quota/capacity.
- Theo dõi arrival/completion rate và oldest age.
- Dùng estimated drain time sau khi dependency phục hồi.
- Chỉ scale dần khi downstream latency ổn định.

### Điều kiện hoàn tất

- Completion rate vượt arrival rate đủ lâu.
- Oldest age giảm dưới freshness target.
- Queue depth có xu hướng về baseline.
- Retry rate và downstream latency bình thường.
- Business completion không thiếu event.
- Không có duplicate operation sau retry.

## 20. Thực hành: duplicate delivery sau consumer crash

### Bối cảnh

Consumer nhận PaymentCaptured, gọi payment ledger API thành công và ghi log response. Process crash trước khi commit offset. Sau khi restart, broker giao lại cùng event. Consumer gọi ledger API lần nữa. Dashboard cho thấy duplicate delivery, còn finance phát hiện một số payment operation có hai ledger entries.

### Nhiệm vụ

- Dựng timeline event receive, side effect và offset commit.
- Xác định idempotency key hiện tại.
- Phân biệt event ID với payment operation ID.
- Xác định provider có hỗ trợ idempotency key không.
- Thiết kế fix bảo đảm retry cùng operation ID.
- Xác định cách tìm và xử lý ledger entries đã bị lặp.
- Viết test cho crash sau side effect nhưng trước ack.

### Phân tích

Đây là cửa sổ lỗi phổ biến của at-least-once delivery. Consumer hoàn tất side effect nhưng chưa commit offset, nên broker không biết nghiệp vụ đã thành công. Nếu side effect không idempotent, redelivery tạo kết quả thứ hai.

### Hướng xử lý

- Dùng payment_operation_id làm idempotency key.
- Lưu operation state và provider reference.
- Gửi cùng key khi retry.
- Nếu kết quả request không xác định do timeout, query operation status trước khi gửi lại.
- Thêm reconciliation để phát hiện ledger entry trùng.
- Bảo đảm inbox/idempotency record và local state có transaction phù hợp.
- Không chỉ dựa vào việc tăng thời gian visibility timeout.

### Test bắt buộc

1. Consumer nhận event.
2. Side effect thành công.
3. Inject crash trước ack/commit.
4. Restart consumer.
5. Broker redeliver event.
6. Consumer kiểm tra idempotency key.
7. Xác minh chỉ có một business effect.
8. Xác minh event được ack/commit và audit đầy đủ.

## 21. Thực hành: poison message chặn một partition

### Bối cảnh

Một consumer group có 12 partition. Một partition có oldest age tăng lên 18 phút; các partition còn lại gần baseline. DLQ nhận lặp một loại OrderAddressChanged sau khi producer triển khai schema version mới.

### Nhiệm vụ

- Xác định partition/key bị ảnh hưởng.
- So sánh schema version và consumer compatibility.
- Xác định event nào bị block và event nào đến sau.
- Đánh giá ordering requirement.
- Chọn quarantine hay pause partition theo policy.
- Sửa consumer/schema contract.
- Redrive và kiểm tra sequence.

### Phân tích

Nếu partition key là order_id và ordering cần được giữ, bỏ qua event lỗi có thể khiến các event sau cập nhật state sai. Cần quyết định có thể quarantine riêng event hay phải giữ partition để bảo toàn thứ tự. Không chuyển message sang DLQ rồi tiếp tục như thể không có ảnh hưởng nếu downstream cần sequence liên tục.

### Điều kiện hoàn tất

- Consumer hiểu schema version mới.
- Sequence/version không bị gap hoặc đã reconcile.
- Oldest age của partition giảm.
- DLQ được xử lý có audit.
- Business state của các order liên quan được xác minh.

## 22. Thực hành: replay DLQ mà không tạo side effect lặp

### Bối cảnh

Sau khi sửa consumer, đội muốn replay 50.000 message trong DLQ. Một phần event có thể đã được xử lý thành công trước khi ack bị mất.

### Nhiệm vụ

- Xác định replay range và event IDs.
- Kiểm tra business operation state.
- Kiểm tra idempotency record retention.
- Xác định replay rate và downstream capacity.
- Chạy dry-run hoặc sample batch.
- Đối chiếu output trước và sau replay.
- Đặt stop condition và rollback/compensation plan.

### Kế hoạch an toàn

1. Lấy danh sách event ID và operation ID.
2. Tra cứu side effect hiện tại.
3. Chia nhóm completed, not completed và unknown.
4. Replay chỉ nhóm đủ điều kiện theo policy.
5. Giới hạn batch và concurrency.
6. Theo dõi duplicate conflict và DLQ return.
7. Reconcile business state.
8. Ghi operator, approval và kết quả.

Nhóm unknown cần xử lý bằng reconciliation hoặc query provider, không tự động replay như chưa từng được xử lý.

## 23. Kiểm thử độ bền của event pipeline

Readiness cần có test bao phủ cả happy path và failure window.

### Test matrix

| Scenario | Hành vi cần xác minh | Evidence |
|---|---|---|
| Normal throughput | Completion rate và latency đạt SLO | Load test report |
| Burst traffic | Backlog có giới hạn và drain đúng mục tiêu | Burst test timeline |
| Slow consumer | Lag/oldest age alert hoạt động | Alert test |
| Consumer crash before side effect | Message được retry đúng | Recovery test |
| Consumer crash after side effect before ack | Không duplicate business effect | Idempotency test |
| Broker unavailable | Producer/outbox xử lý an toàn | Failure exercise |
| Downstream throttling | Backoff không tạo retry storm | Throttle test |
| Poison message | DLQ/quarantine hoạt động | DLQ test |
| Replay | Không lặp side effect và giữ ordering | Replay test |
| Partition skew | Hot partition được phát hiện | Partition distribution test |
| Schema evolution | Consumer tương thích hoặc reject an toàn | Contract test |
| Clock skew | Latency measurement không sai âm | Telemetry test |
| Rebalance | In-flight event không bị mất/duplicate effect | Consumer rebalance test |

### Test với dữ liệu đại diện

Workload cần phản ánh:
- Event size distribution.
- Event type mix.
- Key cardinality/skew.
- Burst pattern.
- Dependency latency/error.
- Retry behavior.
- Business validation.
- Payload classification.

Không dùng dữ liệu production nhạy cảm ngoài môi trường và policy được phép.

## 24. Thiết kế capacity và recovery target cho backlog

Backlog là một dạng công việc tồn đọng. Cần biết service có thể tiếp tục nhận event hay phải giới hạn producer, và cần bao lâu để phục hồi sau peak.

### Capacity headroom

Đánh giá:
- Normal arrival rate.
- Peak arrival rate.
- Maximum sustainable completion rate.
- Partition count và key distribution.
- Consumer scale-up time.
- Downstream quota.
- Storage/retention.
- Retry amplification.
- Maximum tolerated oldest age.
- Recovery/drain objective.

### Backlog budget

Có thể định nghĩa giới hạn:
- Max queue depth.
- Max oldest message age.
- Max consumer lag.
- Max DLQ age/count.
- Max retry attempts.
- Max drain time after burst.
- Max event-to-business completion latency.

Các giới hạn cần gắn với business consequence. Queue depth cao nhưng message không quan trọng có thể ít nghiêm trọng hơn một event critical bị kẹt.

### Backpressure

Nếu producer có thể điều tiết:
- Rate limit.
- Admission control.
- Queue-based load leveling.
- Priority queue/lane.
- Producer pause.
- Batch scheduling.
- Reject/defer non-critical operation.

Backpressure cần phản hồi rõ cho caller. Không silently drop event để giữ queue nhỏ.

### Degraded mode

Có thể:
- Tạm dừng notification không critical.
- Hoãn reporting/analytics.
- Giữ order submission nhưng báo trạng thái pending.
- Giới hạn batch workload.
- Chuyển một số hành trình sang manual processing.

Mỗi degraded mode cần business approval, data consistency rule, communication và recovery procedure.

## 25. Data consistency và reconciliation

Event pipeline có thể có delivery thành công nhưng business state vẫn không đúng do consumer bug, duplicate, out-of-order hoặc partial side effect.

### Reconciliation cần kiểm tra

- Source transaction có event tương ứng không?
- Mỗi operation có trạng thái cuối hợp lệ không?
- Event được consume nhưng side effect có commit không?
- Side effect có duplicate không?
- Sequence/version có gap không?
- DLQ còn event chưa xử lý không?
- External provider state có khớp local state không?
- Outbox record có bị stuck chưa publish không?

### Reconciliation strategy

- Chọn authoritative source cho từng business field.
- So sánh theo operation ID và entity version.
- Phân loại missing, duplicate, stale và conflicting state.
- Tạo repair action có audit.
- Không tự động overwrite khi không rõ source of truth.
- Có approval cho financial/data correction.
- Chạy lại reconciliation sau repair.

Reconciliation không thay thế idempotency. Nó là lớp phát hiện và sửa sai khi một failure path vẫn xảy ra.

## 26. Outbox và inbox pattern

### Transactional outbox

Producer ghi business change và outbox event trong cùng database transaction. Publisher đọc outbox và gửi tới broker. Nếu publisher crash sau khi broker nhận nhưng trước khi đánh dấu sent, event có thể được publish lại; consumer vẫn cần idempotency.

### Inbox

Consumer lưu event identity và xử lý business state theo transaction để redelivery không tạo side effect mới. Unique constraint giúp chặn event ID đã xử lý.

### Những điểm cần đánh giá

- Outbox record có owner và retention không?
- Publisher có retry và checkpoint không?
- Outbox age/unsent count có alert không?
- Có thể publish cùng record nhiều lần không?
- Inbox key có đúng business identity không?
- Inbox và side effect có atomicity phù hợp không?
- Idempotency retention có bao phủ replay window không?
- Cleanup job có thể xóa record còn cần không?
- Có reconciliation cho stuck outbox/inbox không?

Không gọi outbox/inbox là exactly-once tuyệt đối. Chúng làm rõ transaction boundary và giúp đạt effectively-once business effect trong một thiết kế có điều kiện.

## 27. Security và privacy khi điều tra event

Event payload có thể chứa thông tin cá nhân, payment metadata, identity hoặc dữ liệu nội bộ. Điều tra backlog không có nghĩa mọi operator đều được xem payload thô.

### Nguyên tắc

- Dùng event ID, operation ID và metadata tối thiểu để tìm kiếm.
- Mask/redact payload trong log.
- Giới hạn quyền đọc topic và DLQ.
- Dùng JIT access khi cần xem payload restricted.
- Audit mọi thao tác export, replay, purge và redrive.
- Mã hóa transport và storage.
- Không copy payload production sang môi trường test nếu chưa bảo vệ.
- Giữ retention theo classification và policy.
- Tách quyền xem message khỏi quyền replay hoặc delete.

### Khi nghi ngờ data exposure

Nếu event bị gửi nhầm topic, consumer trái phép hoặc payload lộ qua log:
- Mở security incident.
- Bảo toàn audit và broker metadata.
- Hạn chế access/consumer theo authority.
- Không purge evidence.
- Xác định data scope và recipient.
- Gọi security/privacy owner.
- Thực hiện notification theo policy.

## 28. Các chỉ số vận hành cần theo dõi

Một service event-driven nên có dashboard và alert theo từng tầng.

### Latency
- Event-to-business completion p50/p95/p99.
- Broker residence time.
- Consumer processing duration.
- Ack/commit delay.
- Oldest message age.

### Backlog và throughput
- Producer arrival rate.
- Consumer completion rate.
- Queue depth.
- Lag per partition.
- Estimated drain time.
- In-flight count.
- Backlog growth rate.

### Reliability/correctness
- Retry rate.
- DLQ inflow/outflow.
- Duplicate delivery rate.
- Duplicate business effect rate.
- Idempotency conflict rate.
- Missing completion.
- Out-of-order/stale event.
- Reconciliation mismatch.

### Resource/dependency
- Consumer CPU/memory/GC.
- Thread/connection pool saturation.
- Broker storage/replication.
- Downstream latency/error/quota.
- Partition skew.
- Rebalance frequency.

### Ownership/operations
- Alert acknowledgement time.
- Time to triage backlog incident.
- Time to drain after burst.
- DLQ age at resolution.
- Replay success and duplicate rate.
- Open event-related actions.

## 29. Mẫu event pipeline readiness record

~~~yaml
event_pipeline_readiness:
  service: order-api
  owner: commerce-platform
  environment: production

  contract:
    event_id_required: true
    business_operation_id_required: true
    schema_version_required: true
    correlation_id_required: true
    partition_key: aggregate_id
    ordering_scope: per_aggregate

  objectives:
    event_completion_latency_p99_seconds: 60
    oldest_message_age_seconds: 120
    backlog_drain_minutes_after_peak: 15
    duplicate_business_effects_allowed: 0

  capacity:
    normal_arrival_rate_per_second: 300
    peak_arrival_rate_per_second: 650
    tested_completion_rate_per_second: 900
    consumer_scale_limit: 24
    downstream_safe_concurrency: 80

  idempotency:
    key: business_operation_id
    storage: processed_operations
    unique_constraint: true
    retention_days: 30
    external_provider_key: enabled

  retry:
    max_attempts: 8
    backoff: exponential_with_jitter
    max_retry_age_hours: 6
    dlq_enabled: true
    replay_requires_approval: true

  monitoring:
    dashboard: "event-pipeline-dashboard"
    runbook: "event-backlog-and-duplicate-runbook"
    alerts:
      - oldest-message-age
      - consumer-lag
      - backlog-growth
      - retry-storm
      - dlq-inflow
      - duplicate-business-effect
      - missing-completion

  evidence:
    load_test: "event-load-test-reference"
    crash_after_side_effect_test: "idempotency-test-reference"
    dlq_replay_test: "safe-replay-test-reference"
    reconciliation_test: "business-reconciliation-reference"

  ownership:
    producer_owner: commerce-platform
    broker_owner: platform-messaging
    consumer_owner: order-processing
    data_owner: order-data
    incident_route: commerce-platform-oncall
~~~

Các giá trị là ví dụ, không phải target chung. Thời gian retention, rate và concurrency phải dựa trên workload, business risk, broker và provider thực tế. Không đưa payload hoặc secret vào readiness record.

## 30. Đưa event processing vào Operational Readiness Review

ORR cần xác nhận hệ thống có thể xử lý event đúng thời gian, phục hồi sau backlog, chịu được redelivery và bảo vệ business correctness.

Các câu hỏi cần trả lời:

- Event flow và ownership từ producer đến business completion đã được vẽ chưa?
- Event contract có event ID, business operation ID, schema version và correlation ID không?
- Timestamp và clock synchronization có đủ để đo end-to-end latency không?
- SLI có đo completion latency, oldest age, throughput và business correctness không?
- Dashboard có lag theo partition, retry, DLQ và duplicate effect không?
- Capacity test có bao gồm peak, burst, slow dependency và backlog drain không?
- Consumer scale có xét partition count và downstream headroom không?
- At-most-once/at-least-once semantics có được ghi rõ không?
- Idempotency key có ổn định qua retry và replay không?
- Test crash sau side effect nhưng trước ack/commit đã pass chưa?
- Ordering/sequence requirement có được bảo vệ không?
- Retry có backoff, jitter, maximum attempts và classification không?
- Poison message có DLQ/quarantine và owner không?
- Replay có approval, rate limit, idempotency và reconciliation không?
- Có runbook cho backlog, duplicate effect, slow consumer và DLQ không?
- Có thể xác minh missing event và data consistency không?
- Security/privacy access cho topic, DLQ và replay có được kiểm soát không?
- Người trực biết khi nào scale, pause, throttle hoặc escalate không?
- Có evidence cho load, failure, duplicate và recovery exercise không?

### Trạng thái readiness

| Trạng thái | Điều kiện |
|---|---|
| **Ready** | Latency/backlog SLI có baseline và alert; capacity test đạt; duplicate delivery không tạo duplicate business effect; DLQ/replay có runbook và evidence |
| **Ready with actions** | Gap có giới hạn, control bù và traffic cap được enforce, owner/deadline rõ và risk được chấp nhận đúng authority |
| **Not ready** | Không xác định được event ownership, không đo được oldest age/completion, duplicate effect chưa được ngăn chặn hoặc replay có thể gây sai dữ liệu |

ORR nên lưu event flow, contract, dashboard, load/failure test, idempotency evidence, DLQ/replay exercise, reconciliation result và runbook. Một broker khỏe mạnh không đủ để chứng minh business event được xử lý đúng.

## 31. Những sai lầm thường gặp

**Chỉ theo dõi queue depth.** Không biết message cũ nhất đã chờ bao lâu hoặc backlog có drain không. Cần oldest age, arrival/completion rate và drain estimate.

**Coi consumer process healthy là event pipeline healthy.** Process có thể chạy nhưng không hoàn tất nghiệp vụ. Cần end-to-end completion SLI.

**Scale consumer mà không kiểm tra downstream.** Có thể làm database hoặc vendor quá tải hơn. Cần capacity headroom và concurrency guardrail.

**Retry vô hạn.** Poison message làm backlog và chi phí tăng. Cần classification, backoff, max attempts và DLQ.

**Coi duplicate delivery là duplicate business effect.** At-least-once có thể giao lại message bình thường. Cần đo correctness ở side effect.

**Dùng event ID thay business operation ID trong mọi trường hợp.** Retry có thể tạo event ID mới cho cùng nghiệp vụ. Cần idempotency key phù hợp.

**Commit offset trước side effect.** Có thể mất event nếu process crash. Cần transaction boundary hoặc pattern phục hồi rõ.

**Side effect trước ack nhưng không idempotent.** Redelivery có thể tạo kết quả lặp. Cần inbox/unique key/external idempotency và test crash window.

**Replay toàn bộ DLQ.** Event đã xử lý có thể bị áp dụng lại. Cần phân nhóm operation state, sample batch, rate limit và reconciliation.

**Bỏ qua ordering và hot partition.** Một partition có thể chặn nghiệp vụ dù tổng throughput tốt. Cần lag/age theo partition và sequence validation.

**Xem DLQ như nơi lưu message vô thời hạn.** Message có thể chứa dữ liệu nhạy cảm và làm tăng rủi ro. Cần owner, retention, access và cleanup policy.

**Đo latency bằng timestamp không đồng bộ.** Clock skew làm metric sai. Cần clock health và monotonic duration trong process.

**Chỉ test happy path.** Failure sau side effect trước ack là cửa sổ duplicate quan trọng. Cần fault injection và replay test.

**Không có reconciliation.** Pipeline có thể báo thành công nhưng business state lệch. Cần đối soát theo operation/entity ID.

## Kết luận

Đánh giá hệ thống sự kiện cần nhìn xuyên suốt từ producer đến business completion. Latency phải được phân rã theo chặng; backlog cần được đọc cùng arrival rate, completion rate, oldest age và drain time; capacity phải xét partition, hot key và downstream headroom. At-least-once delivery có thể tạo duplicate delivery, vì vậy consumer và external side effect cần idempotency dựa trên business operation identity, ordering và replay policy phù hợp.

Một hệ thống sẵn sàng vận hành cần SLI và alert phản ánh freshness cùng business correctness, runbook cho backlog/retry/DLQ/duplicate, bài test failure window và quy trình replay có kiểm soát. ORR chỉ nên xác nhận readiness khi đội chứng minh được event được xử lý trong mục tiêu, backlog có thể phục hồi, duplicate không làm lặp side effect và dữ liệu có thể đối soát sau sự cố.

