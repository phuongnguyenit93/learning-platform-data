# Kiểm kê hàng đợi, luồng sự kiện và tác vụ chạy theo lịch

Một dịch vụ có thể trả lời API nhanh nhưng vẫn không hoàn thành công việc nghiệp vụ vì message đang chờ trong queue, consumer bị dừng hoặc scheduled job không chạy. Một queue có thể tồn tại nhiều năm mà không ai biết producer nào gửi vào, consumer nào xử lý, dữ liệu được giữ bao lâu hoặc ai chịu trách nhiệm khi backlog tăng. Một cron job có thể được cấu hình ở nhiều nơi, chạy trùng trên nhiều instance hoặc bỏ lỡ lịch khi hệ thống khởi động lại. Khi không có inventory rõ ràng, đội vận hành khó đánh giá ảnh hưởng, capacity, thứ tự phục hồi và rủi ro trước khi đưa dịch vụ vào production.

**Kiểm kê hàng đợi, luồng sự kiện và tác vụ chạy theo lịch** là hoạt động lập danh mục các thành phần xử lý bất đồng bộ, ghi nhận mục đích, owner, producer, consumer, semantics, dependency, cấu hình vận hành, vòng đời và cách xử lý khi lỗi. Inventory cần bao gồm cả nền tảng messaging, topic/stream, queue, subscription, consumer group, dead-letter queue, scheduler, cron trigger, job definition và các luồng dữ liệu đi qua chúng.

Trong module DevOps Reliability Operations, inventory này giúp trả lời những câu hỏi quan trọng: công việc nào đang chờ xử lý, dữ liệu được chuyển qua những thành phần nào, ai chịu trách nhiệm, hệ thống có thể xử lý bao nhiêu tải, điều gì xảy ra khi consumer hoặc broker lỗi và làm thế nào để khôi phục an toàn. Đây là bằng chứng cần thiết cho Operational Readiness Review (ORR), capacity planning, incident response và bàn giao cho đội trực.

## 1. Phân biệt queue, event stream và scheduled task

Các cơ chế bất đồng bộ có thể cùng sử dụng broker hoặc scheduler nhưng có semantics và cách vận hành khác nhau. Không nên chỉ ghi tên công nghệ mà bỏ qua mục đích và cách xử lý dữ liệu.

### Queue

Queue lưu công việc đang chờ một hoặc nhiều consumer xử lý. Message thường được giao cho một consumer theo mô hình competing consumers; sau khi xử lý và acknowledge thành công, message được loại khỏi trạng thái chờ theo semantics của nền tảng.

Ví dụ:

- Queue gửi email xác nhận đơn hàng.
- Queue xử lý tạo thumbnail sau khi upload ảnh.
- Queue yêu cầu đối soát thanh toán.
- Queue chạy tác vụ export báo cáo.

Queue thường phù hợp với work distribution, buffering và tách thời gian tiếp nhận khỏi thời gian xử lý. Cần ghi rõ message có thể được giao lại hay không, visibility timeout, acknowledgement, retry, ordering và hành vi khi hết hạn.

### Event stream

Event stream là chuỗi sự kiện được lưu theo thứ tự trong partition hoặc log. Consumer đọc theo offset hoặc cursor và có thể phát lại sự kiện trong thời hạn lưu giữ.

Ví dụ:

- Stream sự kiện OrderCreated, OrderPaid và OrderCancelled.
- Stream thay đổi dữ liệu CDC.
- Stream telemetry hoặc audit event.
- Stream hoạt động người dùng phục vụ phân tích.

Khác với queue công việc thường được acknowledge để hoàn tất message, stream thường giữ lịch sử sự kiện độc lập với tiến độ từng consumer. Nhiều consumer group có thể đọc cùng một stream với offset riêng. Cần quản lý retention, partition key, ordering scope, consumer lag, replay và schema compatibility.

### Scheduled task

Scheduled task là công việc được kích hoạt theo lịch hoặc thời điểm đã định. Scheduler quyết định khi nào job bắt đầu; job có thể xử lý dữ liệu trực tiếp hoặc phát message vào queue/stream.

Ví dụ:

- Chạy báo cáo tổng hợp lúc 02:00 mỗi ngày.
- Xóa dữ liệu hết hạn mỗi tuần.
- Đối soát giao dịch định kỳ.
- Gửi nhắc nhở trước thời hạn.
- Tạo snapshot hoặc kiểm tra backup theo lịch.

Scheduled task cần có timezone, lịch chạy, misfire policy, concurrency policy, timeout, retry, idempotency và cơ chế theo dõi lần chạy gần nhất.

### So sánh nhanh

| Thành phần | Mục tiêu chính | Trạng thái cần theo dõi | Câu hỏi vận hành |
|---|---|---|---|
| Queue | Phân phối công việc | Ready, in-flight, delayed, acknowledged, dead-letter | Backlog có được xử lý trước deadline không? |
| Event stream | Phân phối và lưu lịch sử sự kiện | Offset, retention, partition, consumer lag | Consumer có bắt kịp và có thể replay không? |
| Scheduled task | Kích hoạt công việc theo lịch | Next run, last run, duration, outcome, missed run | Job có chạy đúng lịch và tránh chạy trùng không? |
| Worker / consumer | Thực thi công việc hoặc đọc stream | Active, concurrency, processing rate, failures | Có đủ worker và xử lý đúng semantics không? |
| DLQ / quarantine | Cô lập message không xử lý được | Depth, oldest age, reason, replay status | Ai phân loại và quyết định xử lý lại? |

Một hệ thống có thể kết hợp cả ba: scheduler phát message vào queue, worker xử lý rồi phát event vào stream. Inventory cần mô tả mối quan hệ đó thay vì liệt kê các tài nguyên độc lập.

## 2. Vì sao cần inventory đầy đủ?

Thiếu inventory tạo ra khoảng trống về ownership và khả năng phản ứng. Một queue cũ có thể vẫn nhận message từ một service đã ngừng phát triển. Một consumer group không còn được sử dụng có thể giữ offset hoặc tạo chi phí. Một job chạy mỗi đêm có thể là bước bắt buộc để đối soát, nhưng không ai biết cho đến khi nó bỏ lỡ lịch.

Inventory giúp:

- Xác định producer và consumer của từng luồng dữ liệu.
- Tìm service hoặc business process phụ thuộc vào một queue/topic.
- Đánh giá ảnh hưởng khi broker, region hoặc credential gặp sự cố.
- Xác định owner có quyền quyết định retry, replay, purge hoặc disable.
- Lập capacity plan dựa trên arrival rate, backlog và processing rate.
- Đặt SLI/SLO cho độ trễ xử lý và độ mới dữ liệu.
- Chuẩn bị runbook cho poison message, backlog, consumer lag và missed schedule.
- Đánh giá retention, dữ liệu cá nhân và quyền truy cập.
- Phát hiện tài nguyên mồ côi, duplicate job hoặc consumer không còn owner.
- Chứng minh readiness trong ORR.

### Inventory không chỉ là danh sách tên

Danh sách tên như orders.created hoặc daily-reconciliation không đủ để vận hành. Cần biết ai phát, ai nhận, message có thể được xử lý lại không, thứ tự có ý nghĩa không, dữ liệu được giữ bao lâu và điều gì xảy ra khi quá deadline.

Mỗi entry nên có một định danh ổn định, owner, mục đích, môi trường, dependency và đường dẫn đến dashboard/runbook. Tên công nghệ hoặc tên queue có thể thay đổi; inventory cần cho phép truy vết theo business capability và service ownership.

## 3. Xác định phạm vi và lập bản đồ luồng bất đồng bộ

Bắt đầu bằng việc xác định các producer, broker, queue/topic, consumer, scheduler và nơi lưu trạng thái job. Theo dõi luồng từ sự kiện hoặc yêu cầu ban đầu đến kết quả nghiệp vụ cuối cùng.

### Các thành phần cần kiểm kê

- Message broker, event bus hoặc managed messaging service.
- Queue, topic, stream, subscription và partition.
- Consumer group, worker pool và background processor.
- Dead-letter queue, retry queue và delayed queue.
- Scheduler, cron expression, timer hoặc workflow orchestrator.
- Job definition, task handler và execution record.
- Outbox/inbox table và CDC connector.
- Schema registry hoặc event contract repository.
- Secret, credential, certificate và network route.
- Monitoring, alert, dashboard và runbook.

### Vẽ luồng end-to-end

Ví dụ một luồng xử lý đơn:

~~~mermaid
flowchart LR
    A["Order API"] --> B["Order database + outbox"]
    B --> C["Outbox publisher"]
    C --> D["orders.events stream"]
    D --> E["Inventory consumer"]
    D --> F["Notification consumer"]
    E --> G["Inventory database"]
    F --> H["Email queue"]
    H --> I["Email worker"]
    J["Daily reconciliation scheduler"] --> K["Reconciliation queue"]
    K --> L["Reconciliation worker"]
~~~

Sơ đồ cần chỉ rõ các ranh giới chịu trách nhiệm. Order API có thể chỉ đảm bảo ghi order và outbox; publisher chịu trách nhiệm phát event; mỗi consumer chịu trách nhiệm xử lý và lưu tiến độ. Nếu email worker lỗi, không nhất thiết phải rollback đơn hàng, nhưng cần có retry và cảnh báo riêng.

### Phân biệt dependency đồng bộ và bất đồng bộ

Một service có thể gọi broker đồng bộ để publish nhưng xử lý nghiệp vụ downstream bất đồng bộ. Cần ghi rõ:

- Request có chờ broker xác nhận publish không?
- Message được lưu bền vững trước khi producer nhận thành công không?
- Producer có retry publish và có thể gửi duplicate không?
- Consumer có bắt buộc hoàn tất trước khi API trả kết quả không?
- Người dùng nhận trạng thái accepted, pending hay completed?
- Có deadline nghiệp vụ cho kết quả downstream không?

Đây là điểm quan trọng khi xác định SLI. API publish nhanh không có nghĩa toàn bộ hành trình đã hoàn tất.

## 4. Thiết kế metadata cho inventory

Một inventory tốt cần đủ chi tiết để người trực trả lời nhanh: thành phần này làm gì, ai sở hữu, dữ liệu đi đâu, mức quan trọng thế nào và xử lý lỗi ra sao.

### Trường metadata cốt lõi

| Trường | Ý nghĩa |
|---|---|
| ID / name | Tên ổn định của queue, stream, scheduler hoặc job |
| Type | Queue, topic, stream, consumer group, DLQ hay scheduled task |
| Purpose | Business capability hoặc tác vụ được phục vụ |
| Owner team | Đội chịu trách nhiệm chính |
| Service owner | Người/vai trò chịu trách nhiệm cuối cùng |
| Producer(s) | Service hoặc job tạo message/event |
| Consumer(s) | Service, group hoặc worker xử lý |
| Environment | Development, staging, production |
| Criticality | Mức ảnh hưởng khi luồng ngừng hoặc chậm |
| Data classification | Public, internal, confidential hoặc restricted theo policy |
| Delivery semantics | At-most-once, at-least-once hoặc semantics thực tế của nền tảng |
| Ordering | Global, per-partition, per-key hoặc không đảm bảo |
| Retention / TTL | Thời gian lưu message/event và quy tắc hết hạn |
| Retry / DLQ | Số lần thử, backoff, DLQ và người xử lý |
| Capacity | Arrival rate, throughput, partition, concurrency và quota |
| SLO | Processing latency, freshness, completion deadline |
| Dependencies | Broker, database, schema, secrets, network và provider |
| Monitoring | Dashboard, metrics, alerts |
| Runbook | Hướng dẫn xử lý và phục hồi |
| Lifecycle | Active, deprecated, migration hoặc retired |
| Review date | Ngày rà soát inventory tiếp theo |

### Ownership và trách nhiệm

Mỗi queue/topic/job cần có owner team và contact thay thế. Có thể phân vai như sau:

| Hoạt động | Producer owner | Consumer/job owner | Platform team | Service owner |
|---|---|---|---|---|
| Định nghĩa event contract | R | C | C | A |
| Cấu hình broker/topic | C | C | R | A |
| Xử lý message | I | R | C | A |
| Quản lý retry và DLQ | C | R | C | A |
| Capacity và quota | C | C | R | A |
| Retention và access policy | C | C | R | A |
| Incident response | C | R | R/C | A |
| Decommission | R | R | C | A |

R là người thực hiện, A là người chịu trách nhiệm cuối cùng, C là bên được tham vấn và I là bên được thông báo. Ma trận cần điều chỉnh theo tổ chức; điều quan trọng là không để queue hoặc job production không có owner.

## 5. Kiểm kê cấu hình queue

Queue cần được ghi nhận cùng các tham số ảnh hưởng đến delivery, throughput, retention và phục hồi.

### Cấu hình cần lưu

- Queue name và broker/namespace.
- Durability và replication mode.
- Message TTL và maximum queue length/size.
- Visibility timeout hoặc lock duration.
- Acknowledgement mode.
- Prefetch hoặc batch size.
- Maximum delivery attempts.
- Retry delay và backoff.
- Dead-letter exchange/queue hoặc quarantine destination.
- Ordering guarantee hoặc FIFO setting.
- Priority và scheduling behavior.
- Maximum message size.
- Producer confirmation và publisher retry.
- Consumer concurrency và autoscaling rule.
- Quota, rate limit và connection limit.
- Encryption, authentication và authorization.

Không phải broker nào cũng hỗ trợ cùng semantics. Inventory nên ghi giá trị thực tế và ý nghĩa của cấu hình trên nền tảng đang dùng, tránh chỉ sao chép tên option mà không hiểu tác động.

### Queue depth và queue age

Queue depth là số lượng message đang chờ hoặc đang tồn tại theo định nghĩa của broker. Nó hữu ích nhưng không cho biết công việc đã trễ bao lâu.

Queue age, đặc biệt tuổi của message cũ nhất hoặc percentile tuổi message, phản ánh deadline tốt hơn. Một queue có 100 message mới có thể ổn; queue có 5 message cũ từ hôm qua có thể đang vi phạm cam kết.

Cần theo dõi:

- Ready messages.
- In-flight / unacknowledged messages.
- Delayed messages.
- Oldest message age.
- Enqueue rate và dequeue/ack rate.
- Redelivery rate.
- Consumer utilization.
- DLQ depth và oldest DLQ age.

### TTL và message expiry

TTL giúp tránh giữ message vô thời hạn, nhưng hết hạn message có thể đồng nghĩa mất công việc. Cần xác định:

- Message hết hạn có bị xóa hay chuyển DLQ không?
- TTL tính từ lúc publish hay lúc vào queue?
- Message delayed/retried có reset TTL không?
- Có thông báo cho business owner khi công việc hết hạn không?
- Công việc có thể được tái tạo từ nguồn có thẩm quyền không?

Không nên dùng TTL để che giấu backlog. Nếu message liên tục hết hạn vì consumer không theo kịp, cần xử lý capacity hoặc logic tiêu thụ.

## 6. Kiểm kê event stream và consumer group

Event stream cần inventory bổ sung về partition, key, offset, retention và khả năng replay.

### Metadata của stream

- Stream/topic name và business purpose.
- Partition count và replication factor.
- Partition key và chiến lược phân phối.
- Ordering scope.
- Retention theo thời gian hoặc dung lượng.
- Compaction policy nếu có.
- Schema format và schema version.
- Producer identity và publishing rate.
- Consumer group, owner và subscription.
- Offset management và commit behavior.
- Consumer lag và maximum tolerated lag.
- Replay procedure và giới hạn replay.
- Quota, throughput và storage.
- Access control và encryption.

### Partition key và ordering

Ordering thường chỉ được đảm bảo trong một partition hoặc theo một key, không nhất thiết toàn stream. Chọn key không phù hợp có thể tạo hot partition hoặc làm sự kiện của cùng một entity bị phân tán.

Ví dụ, dùng tenant_id làm partition key có thể giữ thứ tự cho một tenant nhưng tenant lớn có thể tạo partition nóng. Dùng order_id phân tán tốt hơn cho từng đơn nhưng không giữ thứ tự toàn tenant. Quyết định cần xuất phát từ invariant nghiệp vụ.

Inventory cần ghi:

- Key được dùng và lý do.
- Phạm vi ordering được yêu cầu.
- Khả năng một key tạo skew.
- Cách tăng partition mà không phá semantics.
- Cách xử lý event đến trễ hoặc sai thứ tự.

### Consumer group và offset

Mỗi consumer group có tiến độ riêng. Cần biết:

- Group nào đang đọc stream.
- Owner của group.
- Offset commit trước hay sau khi xử lý.
- Cách xử lý khi worker crash giữa xử lý và commit.
- Có thể reset hoặc replay offset không?
- Replay có gây side effect lặp không?
- Consumer có thể bắt kịp sau thời gian ngừng bao lâu?
- Retention có đủ dài để replay toàn bộ khoảng downtime không?

Commit offset trước khi side effect bền vững có thể làm mất công việc nếu consumer crash. Commit sau xử lý có thể tạo duplicate khi crash trước commit. Cần thiết kế idempotency và transaction boundary phù hợp.

### Retention và replay

Event stream giữ lịch sử cho consumer đọc lại, nhưng retention không đồng nghĩa lưu trữ vĩnh viễn. Khi offset của consumer tụt sau retention window, consumer có thể không còn đọc được sự kiện cũ. Cần có kế hoạch snapshot, rebootstrap hoặc rebuild state từ nguồn khác.

Replay cần có kiểm soát:

- Xác định khoảng offset hoặc thời gian.
- Xác định consumer group mới hay reset group hiện tại.
- Kiểm tra schema compatibility.
- Đánh giá tải replay và ảnh hưởng đến broker/downstream.
- Bảo đảm side effect idempotent hoặc có chế độ dry-run.
- Theo dõi lag, duplicate và business reconciliation.
- Có điều kiện dừng và cách quay lại trạng thái trước.

## 7. Kiểm kê scheduled task và workflow

Scheduled task thường ít được chú ý vì chỉ chạy theo lịch, nhưng một job bị bỏ lỡ có thể ảnh hưởng đến dữ liệu, đối soát hoặc nghĩa vụ nghiệp vụ.

### Metadata của scheduled task

- Job ID và business purpose.
- Owner team và service owner.
- Trigger type: cron, interval, calendar, event-triggered hoặc one-off.
- Schedule expression.
- Timezone.
- Start/end window hoặc deadline.
- Expected duration.
- Concurrency policy.
- Misfire policy.
- Timeout và cancellation behavior.
- Retry count, delay và escalation.
- Idempotency key hoặc execution identity.
- Checkpoint/resume behavior.
- Dependency và execution order.
- Input/output dataset.
- Last successful run và next scheduled run.
- Dashboard, alert và runbook.

### Timezone và daylight saving time

Lịch 02:00 mỗi ngày không đủ nếu không chỉ rõ timezone. Một job chạy theo UTC có thể khác giờ nghiệp vụ tại địa phương. Một số timezone có daylight saving time, khiến một thời điểm địa phương bị lặp hoặc không tồn tại trong ngày chuyển đổi.

Cần ghi rõ:

- Timezone của lịch.
- Lịch chạy theo UTC hay giờ địa phương.
- Hành vi khi giờ địa phương bị bỏ qua hoặc lặp.
- Có cần chạy bù khi scheduler không hoạt động không.
- Cách xử lý ngày lễ hoặc ngày nghỉ.
- Ai chịu trách nhiệm xác nhận business calendar.

### Misfire và missed execution

Misfire xảy ra khi scheduler không kích hoạt job đúng thời điểm, ví dụ do downtime hoặc worker không sẵn sàng. Cần định nghĩa:

- Bỏ qua lần chạy bị lỡ.
- Chạy bù ngay khi phục hồi.
- Chạy một lần cho nhiều lịch bị lỡ.
- Chạy lại từng kỳ bị lỡ.
- Yêu cầu phê duyệt trước khi catch up.

Chạy bù tất cả kỳ bị lỡ có thể tạo burst và làm quá tải database hoặc provider. Bỏ qua có thể làm mất báo cáo, đối soát hoặc nghĩa vụ định kỳ. Chính sách cần theo semantics nghiệp vụ.

### Ngăn job chạy trùng

Nếu scheduler chạy trên nhiều replica, cùng một lịch có thể kích hoạt nhiều lần. Cần cơ chế leader election, distributed lock, lease, unique execution record hoặc scheduler có đảm bảo singleton phù hợp.

Distributed lock cần có lease timeout và fencing token nếu job có thể tiếp tục chạy sau khi mất lock. Chỉ dùng một lock key mà không xét process pause hoặc network partition có thể khiến hai worker cùng tin rằng mình là owner.

Job cũng cần idempotency. Nếu lần chạy trước hoàn tất một phần rồi crash, lần chạy lại không được gửi email, tạo giao dịch hoặc cập nhật dữ liệu lặp ngoài ý muốn.

## 8. Xác định delivery semantics, ordering và idempotency

Inventory phải mô tả cách message được giao và xử lý. Những cụm từ như exactly once cần được định nghĩa theo ranh giới cụ thể.

### At-most-once

Message được giao tối đa một lần; nếu lỗi ở thời điểm không thuận lợi, công việc có thể bị mất. Phù hợp với một số tín hiệu có thể bỏ qua hoặc dữ liệu không quan trọng, nhưng không phù hợp nếu business operation bắt buộc hoàn tất.

### At-least-once

Message có thể được giao lại cho đến khi được acknowledge hoặc hết retry/retention. Điều này giảm nguy cơ mất message nhưng consumer phải chịu được duplicate.

Nhiều hệ thống thực tế dùng at-least-once kết hợp idempotent processing.

### Exactly-once và phạm vi bảo đảm

Một nền tảng có thể cung cấp exactly-once trong một phạm vi transaction hoặc stream processing cụ thể. Điều đó không tự động bảo đảm side effect bên ngoài như gửi email, gọi payment provider hoặc ghi vào database khác chỉ xảy ra một lần.

Inventory cần ghi rõ:

- Exactly-once được bảo đảm ở producer, broker, consumer hay transaction boundary nào?
- External side effect có idempotency key không?
- Consumer commit offset cùng transaction dữ liệu hay tách rời?
- Khi retry sau timeout, làm sao biết thao tác trước đã thành công?
- Có reconciliation cho trạng thái không xác định không?

### Idempotency

Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả nghiệp vụ tương đương với một lần thực hiện. Có thể dùng:

- Message ID hoặc event ID duy nhất.
- Idempotency key theo business operation.
- Inbox table ghi nhận event đã xử lý.
- Unique constraint hoặc conditional write.
- Version check và state transition guard.
- Provider idempotency key cho API bên ngoài.

Không nên chỉ dựa vào việc broker thường không gửi duplicate. Redelivery, retry, timeout và failover có thể khiến cùng một message được xử lý nhiều lần.

### Ordering

Nếu thứ tự có ý nghĩa, cần xác định phạm vi và xử lý event đến muộn. Ví dụ OrderCreated phải được áp dụng trước OrderPaid cho cùng order. Consumer có thể dùng aggregate version hoặc sequence để phát hiện event cũ, thiếu hoặc sai thứ tự.

Nếu không cần ordering, tránh cấu hình toàn cục đắt đỏ chỉ vì giả định. Ordering toàn cục có thể giảm throughput và tăng contention.

## 9. Retry, backoff, poison message và DLQ

Retry giúp vượt qua lỗi tạm thời nhưng có thể làm tình hình xấu hơn nếu không phân loại lỗi. Một dependency đang quá tải có thể bị hàng nghìn worker retry liên tục.

### Phân loại lỗi

- **Transient:** network timeout, rate limit, broker tạm mất kết nối.
- **Permanent:** schema không hợp lệ, dữ liệu thiếu bắt buộc, business rule không thể thỏa mãn.
- **Unknown outcome:** request timeout nhưng side effect có thể đã xảy ra.
- **Dependency degraded:** upstream chậm hoặc lỗi kéo dài.
- **Poison message:** message luôn làm consumer thất bại do dữ liệu hoặc bug cụ thể.

Không nên retry vô hạn lỗi permanent. Với unknown outcome, cần query trạng thái hoặc idempotency trước khi gửi lại.

### Backoff và jitter

Retry nên có delay tăng dần và jitter để tránh nhiều worker thử lại cùng lúc. Ví dụ exponential backoff:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + jitter
\]

Trong đó \(d_0\) là delay ban đầu, \(d_{\max}\) là giới hạn delay và \(n\) là số lần retry. Công thức thực tế cần giới hạn tổng thời gian retry theo deadline nghiệp vụ.

### Dead-letter queue

DLQ hoặc quarantine dùng để cô lập message không thể xử lý sau các lần thử đã định. Cần quản lý:

- DLQ owner.
- Lý do đưa vào DLQ.
- Message age và count.
- Schema/version.
- Error category và retry history.
- Quy trình phân loại.
- Quyền xem payload.
- Cách sửa nguyên nhân và replay.
- Retention và cleanup.
- Điều kiện escalation.

DLQ không phải nơi lưu message vô thời hạn. Nếu không có owner và quy trình xử lý, nó chỉ chuyển backlog sang một queue khác.

### Replay an toàn

Trước khi replay DLQ cần:

1. Xác định nguyên nhân gốc.
2. Phân biệt lỗi dữ liệu và lỗi code/dependency.
3. Xác nhận consumer đã được sửa.
4. Kiểm tra idempotency và trạng thái side effect.
5. Chọn phạm vi message và tốc độ replay.
6. Thực hiện dry-run hoặc replay trong môi trường kiểm thử nếu phù hợp.
7. Theo dõi duplicate, error, lag và business outcome.
8. Lưu audit và kết quả.

Không replay toàn bộ DLQ chỉ để làm queue depth về zero. Một số message có thể cần sửa dữ liệu hoặc quyết định nghiệp vụ trước.

## 10. Capacity và hiệu năng của hệ thống bất đồng bộ

Queue và stream có thể hấp thụ burst nhưng không tạo thêm năng lực xử lý vô hạn. Nếu arrival rate liên tục cao hơn processing rate, backlog sẽ tăng.

### Các đại lượng cơ bản

- **Arrival rate (λ):** tốc độ message/công việc đi vào.
- **Service rate (μ):** tốc độ một worker hoặc nhóm worker xử lý.
- **Concurrency:** số công việc đang xử lý đồng thời.
- **Queue depth:** số message đang chờ.
- **Queue age:** tuổi message.
- **Drain time:** thời gian cần để xử lý backlog trong điều kiện tải hiện tại.

Trong một hệ thống ổn định, processing capacity phải lớn hơn arrival rate trung bình trong khoảng thời gian phù hợp, đồng thời có headroom cho burst và lỗi worker. Nếu λ ≥ μ kéo dài, backlog không thể tự giảm.

### Ước tính drain time

Nếu queue có B message, arrival rate mới là λ và processing rate là μ, với μ > λ, ước tính đơn giản:

\[
T_{\text{drain}} \approx \frac{B}{\mu - \lambda}
\]

Ví dụ, backlog 120.000 message, consumer xử lý 500 message/s và producer tiếp tục tạo 200 message/s:

\[
T_{\text{drain}} \approx \frac{120,000}{500 - 200}
= 400 \text{ giây}
\]

Đây chỉ là ước lượng lý tưởng. Nó giả định processing rate ổn định, message có chi phí tương đương và không có retry, throttling hoặc dependency bottleneck. Cần đo theo workload thực tế.

### Capacity của consumer

Cần kiểm tra:

- Số worker và concurrency tối đa.
- CPU/memory của worker.
- Database connection pool.
- Rate limit của dependency.
- Partition count và số consumer tối đa có ích.
- Batch size và prefetch.
- Processing duration distribution.
- Retry amplification.
- Scale-up time và quota.
- Fairness giữa tenant hoặc loại job.

Tăng concurrency không phải lúc nào cũng tăng throughput. Nó có thể làm database quá tải, tăng lock contention hoặc tạo nhiều request đồng thời tới provider.

### Backpressure và admission control

Khi downstream không theo kịp, producer hoặc broker cần có cách điều tiết. Các cơ chế gồm:

- Giới hạn queue length hoặc message size.
- Rate limit producer.
- Pause consumer hoặc partition có kiểm soát.
- Giảm tốc độ nhận job.
- Ưu tiên công việc quan trọng.
- Từ chối hoặc trì hoãn tác vụ không thiết yếu.
- Circuit breaker cho dependency.
- Quota theo tenant.

Cần xác định hành vi khi queue đầy: reject, block producer, spill sang storage hay drop theo policy. Mỗi lựa chọn có tác động nghiệp vụ khác nhau.

## 11. Đặt SLI/SLO cho queue, stream và scheduled task

Chỉ số bất đồng bộ cần đo kết quả và thời gian hoàn tất, không chỉ trạng thái broker.

### Queue SLI

- Enqueue success rate.
- Processing success rate.
- Queue oldest message age.
- End-to-end processing latency.
- Retry/redelivery rate.
- DLQ rate.
- Expired message count.
- Completion before business deadline.

### Event stream SLI

- Publish success rate.
- Event propagation lag.
- Consumer lag theo group/partition.
- Time to catch up sau downtime.
- Schema rejection rate.
- Event processing correctness.
- Replay completion time.
- Retention headroom so với lag.

### Scheduled task SLI

- Schedule trigger success.
- On-time start rate.
- Job completion rate.
- Duration p95/p99.
- Missed/overlapping run count.
- Time since last successful run.
- Completion before business deadline.
- Catch-up completion time.

### SLI cần gắn với business deadline

Một queue có thể không lỗi nhưng vẫn vi phạm nghiệp vụ nếu message được xử lý sau deadline. Ví dụ, email xác nhận có thể chấp nhận trễ vài phút; giao dịch đối soát hoặc cập nhật quyền có thể có giới hạn chặt hơn.

Cần xác định thời điểm bắt đầu và kết thúc SLI. Với scheduled task, thời gian job chạy có thể bình thường nhưng start time bị trễ nhiều giờ. Cần đo cả on-time start và completion deadline.

### Ví dụ SLO minh họa

| Luồng | SLI | SLO minh họa |
|---|---|---|
| Email xác nhận | Tỷ lệ message được xử lý trong 5 phút | 99% trong cửa sổ tháng |
| Order event | Consumer lag p95 | Dưới 30 giây trong điều kiện bình thường |
| Payment reconciliation | Tỷ lệ batch hoàn tất trước deadline | 99,9% mỗi kỳ |
| Report generation | Tỷ lệ job thành công trong cửa sổ lịch | 99% mỗi tháng |
| DLQ | Tuổi message chưa phân loại | Không quá ngưỡng được phê duyệt |

Các con số chỉ là ví dụ, không phải mặc định production. Owner nghiệp vụ cần xác nhận deadline, còn service owner xác định cách đo và hành động khi SLO bị đe dọa.

## 12. Monitoring, dashboard và alert

Dashboard cần thể hiện tình trạng từ producer đến consumer và kết quả cuối. Một broker xanh không chứng minh mọi consumer đang xử lý đúng.

### Dashboard queue

- Ready, in-flight và delayed message count.
- Oldest message age.
- Enqueue/dequeue/ack rate.
- Consumer count và utilization.
- Retry/redelivery rate.
- DLQ count và oldest age.
- Expired messages.
- Processing latency và success rate.

### Dashboard stream

- Publish rate và publish failures.
- Bytes in/out.
- Partition distribution và hot partition.
- Consumer group lag.
- Offset progress.
- Rebalance count/duration.
- Retention usage.
- Schema rejection và deserialization failures.
- Replay activity.

### Dashboard scheduled task

- Next scheduled execution.
- Last start, last success và last failure.
- Duration và runtime distribution.
- Missed/overlapping executions.
- Retry count.
- Job progress/checkpoint.
- Input/output count.
- Dependency health.
- Completion deadline status.

### Alert có hành động

Nên có cảnh báo khi:

- Oldest queue message age tiến gần hoặc vượt deadline.
- Backlog tăng liên tục và drain time vượt budget.
- Consumer group lag tăng hoặc offset không tiến triển.
- DLQ có message mới hoặc tuổi message vượt ngưỡng.
- Producer publish failure tăng.
- Job bỏ lỡ lịch hoặc không có lần chạy thành công trong cửa sổ mong đợi.
- Job chạy trùng hoặc overlap ngoài chính sách.
- Retry rate tăng bất thường.
- Partition mất cân bằng hoặc một partition nóng.
- Retention headroom không đủ để consumer phục hồi.
- Queue/storage gần quota.
- Schema rejection hoặc deserialization failure tăng.

Mỗi alert cần owner, severity, runbook và hành động. Alert chỉ báo queue depth cao nhưng không nêu tuổi message, tốc độ tăng hoặc deadline có thể gây nhiễu.

## 13. Bảo mật và quản trị dữ liệu bất đồng bộ

Message và event có thể chứa dữ liệu cá nhân, thông tin giao dịch hoặc bí mật. Queue/stream cần cùng mức bảo vệ như database hoặc API tương ứng.

### Access control

- Producer chỉ được publish vào destination cần thiết.
- Consumer chỉ được đọc queue/topic được giao.
- Quyền quản trị broker tách khỏi quyền ứng dụng.
- Quyền purge, replay, reset offset và xóa subscription cần kiểm soát.
- Credential có vòng đời, rotation và audit.
- Secret không được đặt trong message payload.
- Môi trường dev/staging/prod cần tách namespace và identity.

### Data governance

Inventory nên ghi:

- Data classification.
- Schema và payload owner.
- Retention và TTL.
- Vị trí lưu trữ và region.
- Encryption in transit/at rest.
- Quy tắc masking/redaction.
- Consumer được phép nhận dữ liệu.
- Quy trình xóa hoặc hết hạn.
- Audit và legal hold nếu áp dụng.

Không nên publish toàn bộ entity nếu consumer chỉ cần vài thuộc tính. Event payload nhỏ và có mục đích rõ giúp giảm coupling, chi phí và rủi ro dữ liệu.

### Schema compatibility

Event schema cần được quản lý version. Thay đổi field, type hoặc semantics có thể làm consumer cũ lỗi hoặc diễn giải sai dữ liệu.

Cần quy định:

- Schema registry hoặc nguồn contract chuẩn.
- Compatibility mode.
- Producer/consumer version matrix.
- Quy trình rollout schema.
- Validation trước publish.
- Xử lý unknown field và deprecated field.
- Kế hoạch ngừng phiên bản cũ.

Không xóa field ngay khi producer mới không còn phát nếu consumer cũ vẫn đang sử dụng.

## 14. Quản lý vòng đời và loại bỏ tài nguyên mồ côi

Queue, topic, consumer group và job cần lifecycle rõ ràng. Tài nguyên không còn sử dụng vẫn có thể tiêu thụ storage, quota, chi phí và tạo bề mặt tấn công.

### Trạng thái vòng đời

Có thể dùng:

- Proposed: đang đề xuất.
- Active: đang phục vụ production.
- Deprecated: không nhận consumer hoặc producer mới, có kế hoạch thay thế.
- Draining: dừng producer và xử lý backlog còn lại.
- Retired: đã ngừng và xác minh không còn dependency.

### Quy trình decommission

1. Xác định producer và consumer hiện tại.
2. Kiểm tra traffic, subscription và execution history.
3. Xác nhận owner nghiệp vụ đồng ý ngừng.
4. Dừng producer hoặc chuyển sang destination mới.
5. Xử lý backlog, DLQ và retention.
6. Kiểm tra consumer không còn đọc.
7. Lưu hoặc export dữ liệu cần thiết theo policy.
8. Thu hồi credential và quyền.
9. Xóa queue/topic/job theo change process.
10. Cập nhật inventory và dashboard.

Không xóa queue chỉ vì depth đang bằng zero. Producer có thể gửi lại sau, hoặc scheduled task chỉ phát message theo tháng/quý. Cần quan sát đủ chu kỳ nghiệp vụ và kiểm tra cấu hình producer trước khi decommission.

## 15. Runbook cho các sự cố bất đồng bộ

Runbook cần giúp on-call xác định luồng bị ảnh hưởng, bảo vệ dữ liệu và phục hồi có kiểm soát.

### Queue backlog tăng

- Xác định queue, owner, producer và consumer.
- Kiểm tra arrival rate, processing rate và oldest age.
- Xác định dependency hoặc resource bottleneck.
- Kiểm tra worker health, concurrency, quota và rate limit.
- Xem retry/redelivery có khuếch đại tải không.
- Tăng consumer chỉ khi downstream còn capacity.
- Giảm producer hoặc áp dụng backpressure nếu cần.
- Theo dõi drain time và business deadline.

### Consumer không tiến triển

- Kiểm tra consumer instance, logs và health.
- Kiểm tra broker connection, authentication và permission.
- Kiểm tra poison message hoặc partition bị kẹt.
- Kiểm tra database lock, pool và downstream dependency.
- Xác minh offset/ack không bị commit sai thời điểm.
- Restart hoặc rebalance theo runbook.
- Xác minh idempotency trước khi replay.

### DLQ tăng

- Phân loại lỗi permanent/transient/unknown.
- Lấy mẫu message theo quyền được cấp.
- Kiểm tra schema version và consumer deployment.
- Xác định liệu side effect đã xảy ra hay chưa.
- Sửa nguyên nhân trước replay.
- Replay theo batch và tốc độ giới hạn.
- Đối soát kết quả và lưu audit.

### Scheduled task bị bỏ lỡ

- Xác nhận lịch, timezone và scheduler status.
- Kiểm tra lần chạy gần nhất và execution lock.
- Xác định misfire policy.
- Kiểm tra job có thể chạy bù mà không trùng side effect không.
- Đánh giá backlog và dependency capacity.
- Chạy bù theo thứ tự hoặc theo batch đã phê duyệt.
- Xác minh output và thông báo owner nghiệp vụ.

### Không purge hoặc reset tùy tiện

Purge queue, reset offset hoặc xóa DLQ có thể làm mất dữ liệu nghiệp vụ. Các thao tác này cần approval theo chính sách, xác định rõ phạm vi và lưu audit. Nếu chưa biết message có thể tái tạo từ source of truth hay không, không nên xóa.

## 16. Quy trình lập inventory

Một quy trình thực tế:

1. **Thu thập thành phần.** Lấy danh sách broker, queue, topic, consumer group, scheduler và job từ cấu hình và nền tảng.
2. **Xác định business purpose.** Liên kết mỗi thành phần với hành trình hoặc capability.
3. **Gán owner.** Xác định producer owner, consumer/job owner, platform owner và service owner.
4. **Vẽ producer-consumer map.** Theo dõi luồng dữ liệu và dependency end-to-end.
5. **Ghi semantics.** Delivery, ordering, acknowledgement, offset, idempotency, retry và TTL.
6. **Ghi capacity.** Arrival/processing rate, concurrency, partition, quota và backlog budget.
7. **Ghi lịch và thời gian.** Timezone, deadline, misfire, overlap và execution window.
8. **Ghi bảo mật và dữ liệu.** Identity, access, classification, encryption và retention.
9. **Liên kết telemetry.** Dashboard, SLI/SLO, alert và runbook.
10. **Kiểm tra lifecycle.** Active, deprecated, orphaned hoặc scheduled for retirement.
11. **Xác minh bằng thử nghiệm.** Consumer failure, broker outage, replay, missed schedule và recovery.
12. **Đưa vào ORR.** Ghi evidence, risk, action, owner và approval.

~~~mermaid
flowchart TD
    A["Discover brokers, queues, streams and schedulers"] --> B["Map business purpose and data flow"]
    B --> C["Assign producer, consumer and platform owners"]
    C --> D["Record delivery, ordering, retry and schedule semantics"]
    D --> E["Assess capacity, retention and security"]
    E --> F["Define SLI/SLO, dashboards, alerts and runbooks"]
    F --> G["Test failure, replay and recovery"]
    G --> H["Review lifecycle and orphaned resources"]
    H --> I["Publish evidence for ORR"]
~~~

## 17. Mẫu inventory

Mẫu sau minh họa cách ghi một queue, một stream consumer và một scheduled task. Đây không phải schema chuẩn của broker hoặc scheduler cụ thể.

~~~yaml
async_inventory:
  queues:
    - name: order-notification
      purpose: "Gửi thông báo sau khi đơn hàng được xác nhận"
      owner_team: commerce-notifications
      producer:
        - order-service
      consumers:
        - notification-worker
      delivery: at-least-once
      ordering: per-order
      message_ttl: 24h
      retry:
        max_attempts: 8
        backoff: exponential-with-jitter
      dead_letter_queue: order-notification-dlq
      capacity:
        expected_arrival_rate_per_second: 120
        target_processing_rate_per_second: 200
      slo:
        processing_age_p95_seconds: 300
      dashboard: "link-to-dashboard"
      runbook: "link-to-runbook"

  streams:
    - name: order-events
      purpose: "Phân phối sự kiện vòng đời đơn hàng"
      owner_team: commerce-platform
      producers:
        - order-service
      consumers:
        - inventory-consumer
        - analytics-consumer
      partition_key: order_id
      ordering: per-key
      retention: 7d
      schema_contract: "link-to-schema"
      consumer_lag_budget_seconds: 60
      replay_owner: commerce-platform

  scheduled_tasks:
    - id: daily-payment-reconciliation
      purpose: "Đối soát giao dịch mỗi ngày"
      owner_team: payments
      schedule: "0 2 * * *"
      timezone: UTC
      expected_duration_minutes: 45
      deadline: "before-business-open"
      concurrency: forbid-overlap
      misfire_policy: catch-up-with-approval
      idempotent: true
      checkpointing: enabled
      last_success: "YYYY-MM-DDTHH:mm:ssZ"
      dashboard: "link-to-dashboard"
      runbook: "link-to-runbook"
~~~

Các giá trị trong mẫu chỉ minh họa. Arrival rate, processing rate, TTL, retry count, retention, schedule, timezone và deadline cần được xác định từ workload, yêu cầu nghiệp vụ và khả năng nền tảng. Không sử dụng các số mẫu như cấu hình production mà chưa kiểm chứng.

## 18. Ví dụ: inventory cho xử lý đơn hàng

Một nền tảng thương mại điện tử có các luồng bất đồng bộ sau:

| Thành phần | Producer | Consumer | Mục đích | Owner |
|---|---|---|---|---|
| orders.events | Order service | Inventory, analytics, notification | Phát sự kiện vòng đời đơn | Commerce platform |
| inventory-reservation | Order service | Inventory worker | Giữ hàng | Inventory team |
| payment-reconciliation | Scheduler | Reconciliation worker | Đối soát giao dịch định kỳ | Payments |
| notification-email | Notification service | Email worker | Gửi email khách hàng | Customer communications |
| order-events-dlq | Broker/consumer failure path | Operator/replay workflow | Cô lập event không xử lý được | Commerce platform |

### Một sự cố backlog

Sau khi deploy phiên bản mới, queue inventory-reservation tăng từ mức bình thường lên hàng chục nghìn message. API tạo đơn vẫn trả về trạng thái accepted nhưng nhiều đơn chưa được giữ hàng.

Inventory giúp on-call nhanh chóng biết:

- Order service là producer.
- Inventory worker là consumer và owner là Inventory team.
- Luồng có deadline xử lý reservation.
- Delivery là at-least-once nên consumer cần idempotency theo order/reservation ID.
- Dashboard có queue age, processing rate và retry rate.
- Runbook chỉ dẫn kiểm tra database lock, connection pool và consumer deployment.

Đội phát hiện worker đang retry liên tục do database lock. Tăng worker sẽ làm contention nặng hơn. Họ rollback phiên bản consumer, giảm retry rate theo policy, theo dõi queue age và chỉ tăng concurrency sau khi database ổn định. Sau khi backlog giảm, đội đối soát các order đã accepted với reservation state để xác nhận không có đơn bị giữ trùng hoặc bỏ sót.

### Một scheduled task bị trùng

Job daily-payment-reconciliation được triển khai trên hai scheduler replica nhưng không có distributed lock hoặc unique execution record. Cả hai cùng phát batch đối soát. Nếu job không idempotent, giao dịch có thể được cập nhật hoặc thông báo hai lần.

Inventory chỉ ra concurrency policy đang thiếu. Đội bổ sung singleton execution hoặc lease có fencing, idempotency theo business date và kiểm tra output trước khi công bố kết quả. ORR cần có bằng chứng job không overlap ngoài chính sách và có thể resume sau khi bị gián đoạn.

## 19. Đưa inventory vào Operational Readiness Review

ORR cần xác nhận mọi luồng bất đồng bộ quan trọng có owner, semantics, capacity, telemetry và phương án phục hồi.

Các câu hỏi cần trả lời:

- Có inventory đầy đủ queue, stream, consumer group, DLQ và scheduled task production không?
- Mỗi entry có business purpose và owner rõ ràng không?
- Producer-consumer map có phản ánh dependency end-to-end không?
- Delivery semantics, ordering, acknowledgement và idempotency đã được xác định chưa?
- Retry/backoff/DLQ có owner và quy trình replay an toàn không?
- Retention, TTL, schema và access control có phù hợp không?
- Queue age, consumer lag, processing rate và job deadline có metric không?
- Có cảnh báo khi backlog, retry, DLQ hoặc missed schedule vượt ngưỡng không?
- Capacity có đủ cho peak, burst và backlog drain không?
- Scheduler có timezone, misfire, overlap và catch-up policy rõ không?
- Có thể pause, resume, replay và phục hồi mà không tạo duplicate side effect không?
- Runbook có thể truy cập và đã được diễn tập chưa?
- Tài nguyên mồ côi hoặc deprecated có kế hoạch decommission không?

Có thể sử dụng ba trạng thái:

| Trạng thái | Điều kiện liên quan đến asynchronous workload |
|---|---|
| **Ready** | Luồng quan trọng có inventory, owner, semantics, SLI/SLO, alert và recovery test đạt |
| **Ready with actions** | Còn khoảng trống trong giới hạn chấp nhận, có biện pháp bù, owner, thời hạn và người phê duyệt |
| **Not ready** | Luồng thiết yếu không có owner, không kiểm soát duplicate/loss, backlog không quan sát được hoặc job quan trọng không có recovery plan |

Không cần mọi queue thử nghiệm có cùng mức kiểm soát với luồng thanh toán. ORR cần phân loại theo criticality, dữ liệu, deadline và blast radius. Tuy nhiên, không được bỏ qua queue/topic production chỉ vì chúng do managed platform tạo tự động.

## 20. Những sai lầm thường gặp

**Chỉ kiểm kê tên queue/topic.** Không có producer, consumer, owner và business purpose thì danh sách không giúp điều tra. Cần map luồng end-to-end.

**Coi queue depth là chỉ số duy nhất.** Backlog nhỏ nhưng message rất cũ vẫn có thể vi phạm deadline. Cần oldest age và processing rate.

**Giả định at-least-once không tạo duplicate.** Redelivery và retry có thể lặp side effect. Cần idempotency và reconciliation.

**Tuyên bố exactly-once cho toàn hệ thống.** Guarantee của broker thường có phạm vi cụ thể. Cần ghi rõ transaction boundary và external side effect.

**Retry vô hạn hoặc không có backoff.** Điều này có thể tạo retry storm và làm dependency quá tải. Cần phân loại lỗi, backoff, jitter và deadline.

**Coi DLQ là nơi lưu trữ cuối cùng.** DLQ cần owner, retention, phân loại và replay workflow.

**Tăng consumer concurrency khi backlog tăng.** Downstream có thể là bottleneck. Cần xác định saturation trước khi scale.

**Không ghi timezone của scheduled task.** Job có thể chạy sai thời điểm hoặc lệch khi đổi giờ. Cần timezone và misfire policy.

**Không ngăn scheduled job overlap.** Nhiều replica có thể chạy cùng một công việc. Cần singleton execution, lock/lease và idempotency.

**Replay hoặc reset offset không có kiểm soát.** Có thể tạo side effect lặp hoặc mất lịch sử. Cần approval, dry-run, giới hạn tốc độ và audit.

**Không kiểm thử phục hồi consumer.** Consumer restart có thể không bắt kịp retention hoặc làm backlog tăng. Cần diễn tập catch-up và replay.

**Không decommission tài nguyên mồ côi.** Queue/topic/job không còn owner vẫn giữ dữ liệu, quyền và chi phí. Cần lifecycle review.

## Kết luận

Kiểm kê hàng đợi, luồng sự kiện và tác vụ chạy theo lịch cần mô tả được mục đích nghiệp vụ, owner, producer, consumer, semantics, dependency, cấu hình, capacity, retention, bảo mật và cách phục hồi. Queue cần được theo dõi theo backlog và tuổi message; stream cần offset, partition, retention và consumer lag; scheduled task cần lịch, timezone, deadline, misfire và concurrency policy.

Inventory chỉ thực sự hữu ích khi được liên kết với dashboard, SLI/SLO, alert và runbook. Kiểm thử retry, DLQ, replay, consumer outage, backlog drain và missed schedule cung cấp bằng chứng rằng công việc bất đồng bộ có thể phục hồi an toàn. Những thông tin này giúp ORR xác nhận các luồng quan trọng có owner và năng lực vận hành rõ ràng trước khi dịch vụ được bàn giao vào production.

