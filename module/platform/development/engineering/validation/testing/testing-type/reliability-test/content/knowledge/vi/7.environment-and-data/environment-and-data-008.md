# Chụp trạng thái cần thiết để đối chiếu sau sự cố

*Chương: Môi trường và dữ liệu*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy cần xác minh dịch vụ hoạt động ra sao trước, trong và sau khi process, host, dependency, mạng hoặc dữ liệu gặp sự cố. Khi một bài kiểm thử tạo ra lỗi, nhóm cần biết trạng thái nào đã tồn tại trước sự cố, thành phần nào thay đổi, giao dịch nào đã được xác nhận và hệ thống đã phục hồi đến điểm nào. Vì vậy, **chụp trạng thái (state capture)** là một phần quan trọng của thiết kế thử nghiệm và điều tra incident.

Chụp trạng thái là việc thu thập có chủ đích các thông tin cần thiết tại một thời điểm hoặc một khoảng thời gian xác định, rồi gắn chúng với cùng một mã lần chạy và mốc thời gian để có thể đối chiếu. Trạng thái có thể gồm cấu hình, topology, phiên bản ứng dụng, dữ liệu, transaction ID, vị trí log, queue offset, replication position, metric, log, trace và các sự kiện vận hành.

Một ảnh chụp trạng thái có giá trị khi trả lời được câu hỏi: **hệ thống đã ở trạng thái nào tại thời điểm cần kiểm tra, điều gì đã thay đổi sau sự cố và bằng chứng nào xác nhận kết quả phục hồi?** Chỉ lưu một ảnh dashboard hoặc một bản dump database thường không đủ. Nhóm cần xác định trước mục tiêu, phạm vi, tính nhất quán, nguồn dữ liệu, thời điểm chụp và cách bảo vệ bằng chứng.

## 1. Vì sao cần chụp trạng thái trước và sau sự cố?

Một sự cố có thể làm thay đổi trạng thái rất nhanh. Process restart có thể xóa dữ liệu trong bộ nhớ; consumer tiếp tục xử lý message; replica bắt kịp; cache được nạp lại; operator thay đổi cấu hình; hệ thống tự động chuyển leader. Nếu chỉ thu thập thông tin sau khi mọi thứ đã ổn định, nhiều dấu hiệu giúp giải thích nguyên nhân đã biến mất.

Chụp trạng thái theo các mốc được định trước giúp:

- Xác lập baseline trước khi inject fault.
- Ghi lại trạng thái ngay trước hoặc trong lúc xảy ra failure.
- Xác định request, transaction hoặc message nào đang dang dở.
- Phân biệt dữ liệu đã commit với dữ liệu đang xử lý.
- So sánh primary, replica, cache, queue và các kho dữ liệu dẫn xuất.
- Kiểm tra cấu hình và topology có thay đổi ngoài kế hoạch không.
- Đo RTO, RPO và thời gian backlog trở về mức nền.
- Chứng minh dữ liệu sau phục hồi đáp ứng invariant nghiệp vụ.
- Tái lập kịch bản và so sánh giữa các lần chạy.

Ví dụ, một API tạo đơn hàng timeout khi database failover. Chỉ nhìn log API có thể không biết transaction đã commit hay chưa. Nếu trước sự cố đã ghi transaction ID, idempotency key và commit sequence, sau phục hồi nhóm có thể đối chiếu xem đơn hàng đã tồn tại, bị mất, bị tạo trùng hay còn pending.

### 1.1. Các mốc chụp trạng thái

Không phải mọi thông tin đều cần chụp liên tục. Hãy xác định mốc theo mục tiêu thử nghiệm:

| Mốc | Nội dung cần ghi | Mục đích |
|---|---|---|
| T0 — trước khi chạy | Build, cấu hình, topology, dataset, trạng thái tài nguyên và dữ liệu | Xác lập điều kiện ban đầu |
| T1 — trước khi inject fault | SLI, queue, transaction inventory, replica position, workload | Tạo baseline ngay trước tác động |
| T2 — khi fault bắt đầu | Thời điểm, loại fault, phạm vi, cường độ, injector ID | Nối nguyên nhân với sự kiện |
| T3 — trong khi failure diễn ra | Metric, log, trace, trạng thái process/dependency, giao dịch dang dở | Quan sát lỗi và mức lan truyền |
| T4 — ngay sau mitigation/failover | Leader, replica, endpoint, queue offset, dữ liệu đã phục hồi | Xác định trạng thái sau chuyển đổi |
| T5 — khi service restored | Probe nghiệp vụ, SLI, latency, error rate | Xác nhận dịch vụ phục vụ lại |
| T6 — khi fully recovered | Backlog, replica lag, cache, dữ liệu đối soát, tài nguyên | Xác nhận phục hồi hoàn tất |
| T7 — sau khi đóng thử nghiệm | Artifact cuối, sai lệch, cleanup và quyết định | Lưu hồ sơ có thể tái lập |

Một số mốc có thể cách nhau vài mili giây hoặc vài phút tùy hệ thống. Cần đồng bộ thời gian và ghi rõ độ chính xác. Nếu không thể chụp đúng thời điểm fault, hãy lưu khoảng thời gian thu thập và giới hạn đo để tránh trình bày một ảnh chụp gần đúng như trạng thái chính xác.

### 1.2. Trạng thái trước sự cố và trạng thái sau phục hồi

Hai nhóm bằng chứng cần trả lời các câu hỏi khác nhau:

- **Trước sự cố:** hệ thống đang chạy phiên bản nào, cấu hình gì, dữ liệu ở điểm nào, queue và replica đang ở trạng thái nào?
- **Sau phục hồi:** thành phần nào đã được thay thế hoặc chuyển vai trò, dữ liệu nào còn, dữ liệu nào cần replay, giao dịch nào bị mất/trùng và các chỉ số đã trở về ngưỡng nào?

Nếu chỉ lưu trạng thái sau phục hồi, nhóm có thể không biết dữ liệu nào đã bị mất. Nếu chỉ lưu trạng thái trước sự cố, nhóm không chứng minh được hệ thống đã phục hồi đúng. Cần có ít nhất một tập bằng chứng có thể liên kết giữa hai phía.

## 2. Xác định phạm vi state capture theo câu hỏi kiểm thử

Không nên thu thập mọi thứ chỉ vì có thể. Chụp trạng thái quá rộng làm tăng chi phí, tạo dữ liệu nhạy cảm không cần thiết và khiến người phân tích khó tìm tín hiệu quan trọng. Hãy bắt đầu từ failure mode và các giả thuyết cần xác minh.

Ví dụ:

| Câu hỏi kiểm thử | Trạng thái cần chụp |
|---|---|
| Process crash có làm mất tác vụ đang xử lý không? | Process ID, restart reason, request/message ID, acknowledgement, transaction state |
| Database failover có làm mất acknowledged write không? | Transaction ID, commit sequence/LSN, replica position, primary/standby role |
| Consumer restart có xử lý message trùng không? | Topic/partition, offset, message ID, consumer group, idempotency key |
| Network partition có tạo split-brain không? | Node membership, leader/term/epoch, quorum, route và thời điểm partition |
| Restore có đáp ứng RPO không? | Snapshot timestamp, log range, latest consistent point, transaction inventory |
| Dịch vụ đã phục hồi trong RTO chưa? | Incident timeline, probe nghiệp vụ, SLI, latency và thời điểm mở traffic |
| Soak test có rò rỉ tài nguyên không? | Memory, GC, connection/thread pool, file descriptor và queue theo thời gian |

Một state capture hữu ích thường có bốn lớp:

1. **Mô tả môi trường:** build, config, topology, dependency và tài nguyên.
2. **Trạng thái vận hành:** process, host, leader, replica, queue, connection và scheduler.
3. **Trạng thái dữ liệu:** transaction, snapshot, sequence, offset, checksum và invariant.
4. **Bằng chứng quan sát:** metric, log, trace, event và hành động operator.

Sử dụng run ID chung để nối các lớp. Nếu mỗi hệ thống tự tạo ID riêng, lưu bảng ánh xạ giữa run ID, incident ID, request ID, trace ID, transaction ID và fault injection ID.

## 3. Chụp cấu hình, phiên bản và topology

Cấu hình và topology là một phần của trạng thái cần đối chiếu. Một sự cố có thể không do code mà do thay đổi config, feature flag, route hoặc giới hạn tài nguyên.

### 3.1. Phiên bản ứng dụng và thành phần

Ghi lại:

- Commit SHA, build number và artifact digest.
- Runtime, framework và phiên bản thư viện quan trọng.
- Schema version và trạng thái migration.
- Phiên bản database, cache, broker và service phụ thuộc.
- Feature flag và trạng thái rollout.
- Phiên bản image/container và deployment manifest.
- Thời điểm deploy, restart và thay đổi phiên bản.

Không chỉ ghi nhãn như latest hoặc stable. Dùng định danh bất biến hoặc tham chiếu artifact có thể truy xuất. Nếu phiên bản thay đổi giữa hai mốc, ghi rõ thay đổi đó là hành động trong kịch bản hay sự kiện ngoài dự kiến.

### 3.2. Cấu hình vận hành

Các trường cần chụp tùy mục tiêu:

- Timeout, deadline và retry/backoff.
- Connection pool, thread pool và concurrency limit.
- Circuit breaker threshold và trạng thái mở/đóng.
- Autoscaling policy, min/max replica và trigger.
- CPU/memory request, limit và quota.
- Queue retention, visibility timeout và acknowledgement policy.
- Database replication mode, quorum và failover policy.
- Cache TTL, eviction policy và invalidation rule.
- DNS, routing, load balancer và endpoint.
- Scheduler, cron, backup và cleanup schedule.

Lưu cả giá trị hiệu lực tại runtime nếu hệ thống có thể ghi đè config từ nhiều nguồn. Một file cấu hình trong repository chưa chắc phản ánh cấu hình process đang dùng tại thời điểm sự cố.

### 3.3. Topology và failure domain

Chụp sơ đồ hoặc danh sách thành phần:

- Service instance, process, container và host.
- Zone, region, cluster và network segment.
- Primary, standby, replica, leader và follower.
- Database, cache, broker, storage và API dependency.
- Load balancer, DNS, gateway và route.
- Thành phần dùng chung hoặc có thể tạo common-cause failure.

Ghi vị trí và vai trò tại từng mốc. Sau failover, vai trò leader/primary có thể đổi. Nếu chỉ lưu topology tĩnh trước thử nghiệm, nhóm không biết trạng thái điều phối thực tế sau chuyển đổi.

~~~mermaid
flowchart TD
    A["Run ID và timeline"] --> B["Build / cấu hình / topology"]
    A --> C["Process / host / dependency"]
    A --> D["Transaction / queue / replica position"]
    A --> E["Metrics / logs / traces"]
    B --> F["Evidence bundle"]
    C --> F
    D --> F
    E --> F
    F --> G["Đối chiếu trước, trong và sau sự cố"]
    G --> H["Kết luận RTO / RPO / data integrity"]
~~~

## 4. Chụp trạng thái dữ liệu và giao dịch

Dữ liệu là phần cần bảo vệ và đối chiếu cẩn thận nhất. Một bản dump có thể chứa trạng thái ở nhiều thời điểm nếu hệ thống vẫn đang ghi trong lúc dump. Một snapshot chỉ có ý nghĩa khi biết nó nhất quán ở cấp nào và có thể liên kết với transaction log hoặc sequence tương ứng.

### 4.1. Transaction inventory

Transaction inventory là danh sách các giao dịch thuộc phạm vi kiểm thử cùng trạng thái và định danh để đối soát sau sự cố.

Các trường thường hữu ích:

- Transaction ID hoặc business key.
- Request ID và trace ID.
- Idempotency key.
- Thời điểm nhận request và thời điểm trả response.
- Trạng thái xử lý: received, pending, committed, acknowledged, rejected hoặc unknown.
- Commit timestamp, sequence number hoặc LSN nếu có.
- Kết quả nghiệp vụ và hệ thống ghi nhận.
- Message ID, topic/partition và offset nếu luồng bất đồng bộ.
- Tham chiếu đến bản ghi hoặc event tương ứng.

Không lưu payload đầy đủ nếu chỉ cần ID và trạng thái để đối chiếu. Nếu cần payload, áp dụng quy tắc bảo vệ dữ liệu và chỉ giữ trường tối thiểu.

Một transaction inventory trước sự cố giúp phân loại:

- Giao dịch đã được xác nhận thành công.
- Giao dịch đã commit nhưng response chưa đến client.
- Giao dịch đang xử lý tại thời điểm fault.
- Giao dịch đã bị từ chối rõ ràng.
- Giao dịch có trạng thái không xác định và cần tra cứu sau phục hồi.

Đặc biệt, client timeout không chứng minh transaction chưa commit. Hãy giữ định danh để truy vấn trạng thái thay vì gửi lại thao tác không idempotent một cách mù quáng.

### 4.2. Snapshot database và điểm nhất quán

Khi chụp database, cần biết snapshot được tạo theo cơ chế nào:

- Snapshot vật lý của volume hoặc storage.
- Snapshot logic của bảng hoặc schema.
- Backup nhất quán giao dịch.
- Snapshot kèm transaction log/WAL/binlog để replay.
- Snapshot của replica tại một replication position cụ thể.

Ghi timestamp bắt đầu/kết thúc, snapshot ID, database role, transaction sequence và trạng thái replication. Với snapshot nhiều volume hoặc nhiều database, cần bảo đảm chúng đại diện cho một điểm nhất quán phù hợp với luồng nghiệp vụ.

Một snapshot được tạo trong lúc các transaction liên quan đang commit có thể không phản ánh một trạng thái xuyên hệ thống nhất quán. Cần dùng cơ chế snapshot/quiesce hoặc transaction log được hỗ trợ bởi nền tảng để xác định điểm phục hồi có thể sử dụng.

### 4.3. Dữ liệu dẫn xuất và nhiều kho dữ liệu

Một nghiệp vụ có thể cập nhật database chính, phát event vào broker, cập nhật search index và ghi cache. Chụp riêng từng nơi tại các thời điểm khác nhau có thể tạo ra một bộ bằng chứng không nhất quán.

Ghi lại:

- Nguồn dữ liệu chuẩn cho từng thực thể.
- Transaction ID liên kết các thay đổi.
- Event ID, sequence và broker offset.
- Checkpoint của consumer và thời điểm xử lý.
- Replication position hoặc watermark.
- Cache version/TTL nếu có liên quan.
- Trạng thái index hoặc projection được xây từ event.

Nếu một kho dữ liệu chậm đồng bộ, đánh dấu trạng thái là lagging hoặc pending thay vì coi đó là mất dữ liệu. Sau khi phục hồi, chạy đối soát để xác định hệ thống đã hội tụ hay chưa.

### 4.4. Checksum và invariant

Checksum hoặc hash có thể giúp phát hiện nội dung thay đổi ngoài ý muốn. Tuy nhiên, checksum chỉ hữu ích khi biết chính xác phạm vi, cách chuẩn hóa và thời điểm tạo.

Invariant nghiệp vụ giúp kiểm tra dữ liệu có còn đúng về mặt ý nghĩa:

- Một payment ID không có hai kết quả ghi nhận cuối cùng.
- Tổng tiền chi tiết khớp tổng đơn theo quy tắc làm tròn.
- Số lượng phân bổ không vượt tồn kho.
- Message đã xác nhận được xử lý theo semantics đã chọn.
- Một transaction đã commit không bị quay về trạng thái trước đó.
- Các quan hệ khóa ngoại hoặc liên kết nghiệp vụ vẫn hợp lệ.

Không chỉ so sánh tổng số bản ghi. Hai tập dữ liệu có thể cùng số lượng nhưng chứa bản ghi thiếu và bản ghi trùng bù trừ nhau. Hãy so sánh theo khóa nghiệp vụ, transaction ID hoặc tập checksum phù hợp.

## 5. Chụp queue, message và trạng thái xử lý bất đồng bộ

Đối với hệ thống event-driven, queue và consumer offset là phần quan trọng của state capture. Chỉ lưu queue depth không đủ để chứng minh message nào đã được xử lý.

### 5.1. Trạng thái broker và consumer

Tùy broker, ghi lại:

- Cluster, topic, queue và partition.
- Consumer group và thành viên đang hoạt động.
- Offset hoặc sequence đã commit.
- Offset đã đọc và vị trí đang xử lý nếu có thể quan sát.
- Số message tồn đọng và tuổi message lâu nhất.
- Redelivery count và dead-letter count.
- Producer acknowledgement và transaction state.
- Retention policy và thời điểm hết hạn message.

Ghi cả trạng thái trước và sau fault. Khi consumer restart, message có thể được giao lại từ offset cuối cùng đã commit. Nếu xử lý và commit offset không nguyên tử với tác dụng phụ nghiệp vụ, có thể xuất hiện duplicate hoặc missing effect.

### 5.2. Đối chiếu message

Dùng message ID hoặc business key để phân loại:

| Trạng thái | Ý nghĩa | Cách đối chiếu |
|---|---|---|
| Published | Producer gửi message | Có broker acknowledgement hoặc record tương ứng không? |
| Delivered | Consumer nhận message | Có trace hoặc delivery record không? |
| Processing | Consumer đang xử lý | Có checkpoint hoặc trạng thái nghiệp vụ trung gian không? |
| Committed | Tác dụng phụ nghiệp vụ đã bền vững | Transaction ID và bản ghi đích có tồn tại không? |
| Acknowledged | Broker nhận xác nhận xử lý | Offset/ack đã được lưu chưa? |
| Redelivered | Message được giao lại | Xử lý lặp có tạo duplicate effect không? |
| Dead-lettered | Message được chuyển sang luồng lỗi | Có giữ nguyên định danh và lý do không? |

Không giả định message đã được xử lý chỉ vì offset tăng. Cần xác minh tác dụng phụ nghiệp vụ hoặc trạng thái đích. Ngược lại, message có thể đã commit nhưng acknowledgement bị mất; việc giao lại là bình thường nếu consumer idempotent.

### 5.3. Backlog và khả năng phục hồi

Chụp queue depth, oldest message age, tốc độ đến và tốc độ xử lý tại nhiều mốc. Sau sự cố, backlog có thể tiếp tục tăng dù dependency đã khỏe lại. Cần ghi thời điểm consumer hoạt động, thời điểm tốc độ xử lý vượt tốc độ đến và thời điểm backlog trở về ngưỡng chấp nhận.

Điều này giúp phân biệt service restored với fully recovered. Một API có thể nhận request mới nhưng các message cũ vẫn chưa được xử lý xong.

## 6. Chụp trạng thái process, host và dependency

### 6.1. Process và runtime

Ghi:

- Process ID, container ID, host và thời điểm khởi động.
- Exit code, termination reason và restart count.
- Heap, working set, GC pause và memory pressure.
- Thread count, blocked thread, lock wait và worker pool.
- Connection pool, socket và file descriptor.
- In-flight request, request deadline và task state.
- Health/readiness/liveness và thời điểm chuyển trạng thái.

Khi process crash hoặc restart, một số thông tin trong bộ nhớ không thể thu lại sau đó. Nếu câu hỏi kiểm thử phụ thuộc vào in-flight work, cần ghi trạng thái ở cấp ứng dụng hoặc dùng tracing/transaction log để có thể nối tác vụ trước và sau restart.

### 6.2. Host và hạ tầng

Ghi:

- Node ID, zone/region và trạng thái scheduler.
- CPU usage, throttling, run queue và memory pressure.
- Disk latency, I/O error, filesystem state và dung lượng.
- Network interface, packet loss, retransmission và connection state.
- Container eviction, OOM event, kernel event và node condition.
- Volume attachment, storage snapshot và mount state.

Nếu host biến mất hoàn toàn, không thể kỳ vọng lấy được mọi metric cuối cùng từ chính host đó. Cần có telemetry bên ngoài node như control plane event, hypervisor event, monitoring agent hoặc log tập trung.

### 6.3. Dependency

Đối với database, cache, broker và API ngoài, chụp:

- Endpoint và role hiện tại.
- Connection count, limit, latency và error rate.
- Replication lag, leader term, quorum hoặc health state.
- Quota và throttling.
- Circuit breaker state, retry count và timeout.
- Snapshot/backup/log position.
- Thời điểm dependency bắt đầu suy giảm và phục hồi.

Nếu dependency do nhóm khác hoặc nhà cung cấp vận hành, lưu correlation ID và timestamp để có thể đối chiếu với bằng chứng của họ. Chỉ ghi dữ liệu mà nhóm được phép thu thập.

## 7. Metrics, logs, traces và event timeline

State capture không thay thế observability. Metric mô tả xu hướng và số lượng; log mô tả sự kiện; trace nối các bước của request; timeline đặt tất cả vào cùng thứ tự thời gian.

### 7.1. Metrics

Chụp các chỉ số theo cửa sổ trước, trong và sau fault:

- SLI: availability, error rate, latency percentile.
- Throughput: request/s, completed transaction/s, message/s.
- Tài nguyên: CPU, memory, disk I/O, network.
- Pool: connection, thread, worker và saturation.
- Queue: depth, oldest age, arrival rate và processing rate.
- Dependency: latency, timeout, quota và error.
- Recovery: restart count, replica lag, backlog clearance và thời gian probe thành công.

Lưu dữ liệu thô hoặc truy vấn có thể tái lập, không chỉ ảnh chụp dashboard. Ghi đơn vị, nhãn, sampling interval, aggregation window và cách xử lý missing data.

### 7.2. Logs

Log cần có timestamp, service, instance, severity, run ID và correlation ID phù hợp. Các sự kiện quan trọng gồm:

- Bắt đầu và kết thúc fault injection.
- Process crash, restart và readiness transition.
- Dependency timeout, connection reset và retry.
- Leader election, failover và route change.
- Backup, snapshot, restore và replay.
- Transaction commit, rollback hoặc trạng thái không xác định.
- Operator action và thay đổi cấu hình.
- Probe nghiệp vụ và kết quả đối soát.

Không cần thu toàn bộ payload nếu ID và metadata đủ để điều tra. Loại bỏ hoặc che thông tin nhạy cảm theo chính sách trước khi lưu hoặc chia sẻ.

### 7.3. Traces

Trace giúp nối request qua nhiều service. Ghi trace ID, span ID, parent span, service, dependency call, status và thời lượng. Khi fault injection, gắn run ID hoặc fault scenario ID vào trace nếu hệ thống hỗ trợ.

Sampling có thể bỏ sót request hiếm nhưng quan trọng. Với bài thử, cân nhắc cấu hình sampling phù hợp trong môi trường được phép và ghi lại tỷ lệ sampling. Không so sánh số trace thô nếu tỷ lệ lấy mẫu giữa các lần chạy khác nhau.

### 7.4. Event timeline

Tạo một timeline chuẩn để nối sự kiện:

| Timestamp UTC | Run ID | Thành phần | Sự kiện | Bằng chứng |
|---|---|---|---|---|
| 09:00:00 | run-42 | Test harness | Bắt đầu baseline | Run metadata |
| 09:15:00 | run-42 | Injector | Inject database latency | Fault event |
| 09:15:03 | run-42 | API | p95 bắt đầu tăng | Metric/trace |
| 09:16:10 | run-42 | Database | Connection wait tăng | DB metric |
| 09:18:00 | run-42 | Operator | Bắt đầu failover | Operator log |
| 09:23:00 | run-42 | API | Probe nghiệp vụ thành công | Probe result |
| 09:28:00 | run-42 | Broker | Backlog về ngưỡng nền | Queue metric |

Các mốc trong bảng chỉ minh họa cách ghi. Khi chụp thật, ghi nguồn timestamp và độ chính xác. Nếu đồng hồ host lệch nhau, không sắp xếp sự kiện theo timestamp đơn lẻ mà không xem xét clock skew.

## 8. Bảo đảm tính nhất quán của ảnh chụp

Một tập state capture có thể chứa các thành phần được chụp ở thời điểm khác nhau. Nếu không kiểm soát, việc đối chiếu có thể tạo ra kết luận sai.

### 8.1. Crash-consistent và application-consistent

- **Crash-consistent snapshot:** phản ánh trạng thái có thể xuất hiện nếu hệ thống bị dừng đột ngột tại một thời điểm. Filesystem hoặc storage có thể nhất quán ở cấp block nhưng ứng dụng vẫn cần recovery log.
- **Application-consistent snapshot:** được phối hợp với ứng dụng hoặc database để đảm bảo trạng thái dữ liệu phù hợp với cơ chế giao dịch và có thể phục hồi theo quy tắc được hỗ trợ.

Snapshot storage không tự động là application-consistent. Ví dụ, copy volume database khi đang ghi có thể cần WAL hoặc recovery process trước khi sử dụng. Hãy dùng cơ chế snapshot được database hoặc storage hỗ trợ và ghi rõ loại nhất quán.

### 8.2. Quiesce và checkpoint

Một số bài thử có thể tạm ngừng nhận tác vụ mới hoặc chờ tác vụ đang chạy đạt checkpoint trước khi chụp. Cách này tạo trạng thái dễ đối chiếu hơn nhưng có thể thay đổi hành vi cần kiểm thử.

- **Quiesce:** tạm dừng hoặc hạn chế hoạt động ghi để tạo snapshot nhất quán.
- **Checkpoint:** ghi nhận điểm tiến độ mà hệ thống có thể tiếp tục hoặc replay từ đó.
- **Barrier:** phối hợp nhiều thành phần để xác định một ranh giới logic chung.
- **Log position:** ghi offset, sequence hoặc LSN tương ứng với snapshot.

Nếu mục tiêu là kiểm tra crash đột ngột, không nên quiesce theo cách làm mất chính trạng thái in-flight cần quan sát. Hãy chọn cơ chế chụp phù hợp với câu hỏi.

### 8.3. Snapshot xuyên nhiều hệ thống

Với luồng gồm database, broker và search index, một snapshot riêng của từng thành phần có thể không cùng điểm logic. Có thể dùng transaction ID, event sequence, watermark hoặc barrier để nối chúng.

Ví dụ: database ghi đơn hàng và outbox event trong cùng transaction; publisher phát event với event ID; consumer ghi projection và commit offset. State capture cần lưu transaction ID, event ID, offset và trạng thái projection để biết event nào đã phát, đã xử lý hoặc còn pending.

Nếu không có cơ chế snapshot xuyên hệ thống, hãy ghi rõ khoảng thời gian chụp của từng thành phần và dùng đối soát sau phục hồi để xác định trạng thái cuối. Không khẳng định các snapshot độc lập tạo thành một điểm nhất quán toàn cục nếu chưa có bằng chứng.

## 9. Chụp trạng thái để xác minh RTO và RPO

### 9.1. Bằng chứng RTO

RTO là thời gian từ mốc bắt đầu đã định nghĩa đến lúc dịch vụ đáp ứng tiêu chí phục hồi. State capture cần ghi:

- Thời điểm service impact begins hoặc mốc bắt đầu theo chính sách.
- Thời điểm incident được phát hiện.
- Thời điểm bắt đầu mitigation/failover/restore.
- Thời điểm process và dependency sẵn sàng.
- Thời điểm probe nghiệp vụ thành công liên tiếp theo tiêu chí.
- Thời điểm latency/error rate trở về ngưỡng.
- Thời điểm backlog và các tác vụ nền phục hồi nếu thuộc tiêu chí.

Không dùng thời điểm process chạy lại làm mốc kết thúc RTO nếu luồng nghiệp vụ chưa phục vụ được. Có thể ghi riêng service restored và fully recovered.

### 9.2. Bằng chứng RPO

RPO là khoảng lùi từ thời điểm disruption đến điểm dữ liệu nhất quán gần nhất có thể khôi phục. State capture cần có:

- Timestamp sự cố theo quy ước.
- Snapshot ID và timestamp.
- LSN, sequence, transaction ID hoặc log position.
- Replica position trước và sau failover.
- Danh sách acknowledged write trước sự cố.
- Giao dịch pending hoặc in-flight.
- Kết quả đối soát sau phục hồi.

Công thức thời gian:

RPO quan sát = Thời điểm disruption − Thời điểm của điểm dữ liệu nhất quán gần nhất có thể khôi phục.

Đây là khoảng lùi theo thời gian. Báo cáo nên bổ sung số giao dịch thực tế bị mất, bị trùng hoặc pending. Không suy ra mọi giao dịch trong khoảng RPO đều mất.

### 9.3. Ví dụ đối chiếu trước và sau failover

Giả sử trước sự cố nhóm đã lưu transaction inventory đến sequence 8.420, database primary báo commit position 8.425 và standby đã nhận đến 8.421. Sau failover, database mới phục hồi đến sequence 8.421.

Đối chiếu cho thấy:

- Giao dịch đến sequence 8.421 có trong database phục hồi.
- Các sequence 8.422–8.425 cần được tra cứu trạng thái và xác định có thuộc acknowledged write hay không.
- Nếu một giao dịch đã được service xác nhận nhưng không tồn tại sau phục hồi, cần tính vào kết quả data loss.
- Nếu transaction đã commit nhưng response bị mất, cần truy vấn theo transaction ID trước khi retry.
- Nếu event đã phát nhưng consumer chưa commit offset, có thể được giao lại; cần kiểm tra idempotency và duplicate effect.

Ví dụ này minh họa vì sao cần cả transaction inventory và replication position. Chỉ xem timestamp snapshot sẽ không đủ để biết chính xác giao dịch nào đã được xác nhận.

## 10. Đối chiếu trạng thái sau sự cố

Đối chiếu là quá trình so sánh state capture trước sự cố với trạng thái sau phục hồi, theo các invariant và tiêu chí đã xác định.

### 10.1. Các lớp đối chiếu

1. **Cấu hình và phiên bản:** có thay đổi ngoài kế hoạch không? Build và feature flag sau phục hồi có đúng không?
2. **Topology và vai trò:** leader/primary, replica, endpoint và route có đúng không?
3. **Process và tài nguyên:** instance có restart loop, memory leak hoặc pool cạn không?
4. **Giao dịch:** acknowledged write còn tồn tại không? Có giao dịch mất, trùng hoặc pending không?
5. **Message:** offset, redelivery, dead-letter và tác dụng phụ có nhất quán không?
6. **Dữ liệu dẫn xuất:** cache, index và projection đã hội tụ chưa?
7. **SLI/SLO:** availability, error rate và latency đã trở lại ngưỡng chưa?
8. **Recovery:** RTO, RPO và backlog clearance có đạt không?

### 10.2. Bảng đối chiếu mẫu

| Thành phần | Trước sự cố | Sau phục hồi | Cách kết luận |
|---|---|---|---|
| Application build | Build A | Build A | Không đổi ngoài kế hoạch |
| Database role | Primary-1 | Primary-2 | Failover đã diễn ra |
| Commit position | LSN 8.425 | LSN 8.421 | Cần đối chiếu các commit cuối |
| Consumer offset | 12.800 | 12.795 | Có khả năng redelivery 5 message |
| Queue oldest age | 1 giây | 14 giây rồi giảm | Theo dõi backlog đến ngưỡng |
| Acknowledged transactions | 500 ID | 500 ID được tìm thấy | Pass nếu trạng thái và nội dung khớp |
| Duplicate effects | 0 | 2 | Fail về tính idempotent |
| API p95 | 180 ms | 220 ms | Đánh giá theo ngưỡng và cửa sổ |
| Service probe | Pass | Pass sau failover | Xác định thời điểm service restored |

Số liệu chỉ mang tính minh họa. Khi đối chiếu thật, dùng định danh và nguồn dữ liệu của hệ thống. Nếu một giá trị không thể thu thập, ghi unknown hoặc unavailable thay vì tự suy diễn.

### 10.3. Phân loại sai lệch

Có thể phân loại kết quả:

- **Expected:** thay đổi nằm trong hành vi đã dự kiến, ví dụ consumer redelivery nhưng không tạo duplicate effect.
- **Recovered:** trạng thái tạm thời sai nhưng đã được sửa hoặc hội tụ theo chính sách.
- **Data loss:** dữ liệu đã được xác nhận bị thiếu sau phục hồi.
- **Duplicate:** một tác dụng phụ nghiệp vụ xuất hiện nhiều lần.
- **Divergence:** các bản sao hoặc kho dữ liệu chưa hội tụ.
- **Pending/unknown:** chưa đủ bằng chứng xác định trạng thái cuối.
- **Unexpected configuration drift:** cấu hình hoặc topology thay đổi ngoài kịch bản.
- **Evidence gap:** thiếu log, metric, timestamp hoặc transaction inventory để kết luận.

Không gộp pending với data loss. Pending cần được tra cứu hoặc replay theo quy trình trước khi kết luận. Tương tự, replica lag ngay sau failover chưa chắc là data loss nếu dữ liệu đang đồng bộ và cuối cùng hội tụ đúng trong giới hạn.

## 11. Bảo vệ, lưu giữ và truy xuất evidence bundle

State capture có thể chứa cấu hình nội bộ, định danh khách hàng, token, endpoint, payload hoặc thông tin hạ tầng. Cần xử lý nó như một artifact vận hành có kiểm soát.

### 11.1. Nguyên tắc thu thập tối thiểu

- Chỉ thu trường cần thiết để trả lời giả thuyết kiểm thử.
- Ưu tiên ID, timestamp, trạng thái và checksum thay vì payload đầy đủ.
- Che token, secret, credential, cookie và thông tin xác thực.
- Dùng dữ liệu tổng hợp hoặc đã ẩn danh khi có thể.
- Giới hạn người được đọc artifact.
- Ghi nguồn, thời điểm, người hoặc hệ thống tạo và phiên bản công cụ.
- Xác định thời hạn lưu giữ và cách xóa an toàn.
- Không đưa secret vào log, trace, ticket hoặc báo cáo.

Nếu cần lưu payload để điều tra, hãy xác định rõ lý do, phạm vi trường và thời hạn. Tuân theo chính sách dữ liệu của môi trường; không sao chép dữ liệu nhạy cảm sang nơi lưu trữ kém kiểm soát hơn.

### 11.2. Tính toàn vẹn của bằng chứng

Để biết artifact có bị thay đổi sau khi thu thập hay không, có thể:

- Tạo checksum/hash cho file hoặc manifest.
- Ghi timestamp tạo và nguồn thu thập.
- Ghi tool/version và query/filter dùng để xuất dữ liệu.
- Lưu artifact trong vị trí có quyền truy cập và audit phù hợp.
- Ghi mọi lần biến đổi, ẩn danh hoặc trích xuất.
- Dùng manifest để liệt kê file, kích thước, checksum và run ID.

Checksum chứng minh nội dung hiện tại khớp với nội dung đã được hash tại thời điểm tạo; nó không tự chứng minh dữ liệu nguồn là chính xác hoặc snapshot nhất quán. Cần kết hợp provenance và quy trình thu thập.

### 11.3. Cấu trúc evidence bundle

Một bộ bằng chứng có thể tổ chức như sau:

~~~text
run-<id>/
  manifest.yml
  timeline.csv
  environment/
    build-and-config.yml
    topology.yml
    resource-state.json
  data/
    transaction-inventory.csv
    database-position.yml
    broker-offsets.yml
    reconciliation-report.json
  observability/
    metrics/
    logs/
    traces/
  recovery/
    failover-events.json
    probe-results.csv
    rto-rpo-summary.yml
  integrity/
    checksums.txt
~~~

Cấu trúc chỉ là ví dụ. Chọn định dạng phù hợp với công cụ và chính sách lưu trữ. Manifest cần ghi file nào bắt buộc, file nào không có, lý do thiếu và vị trí nguồn.

### 11.4. Manifest mẫu

~~~yaml
capture:
  run_id: "<run-id>"
  scenario_id: "<scenario-id>"
  service: "<service-name>"
  environment: "<environment-id>"
  captured_at_utc: "<timestamp>"
  capture_phase: "baseline | pre_fault | during_fault | post_recovery"
  collector_version: "<tool-version>"
  operator: "<role-or-system>"

application:
  build: "<commit-or-digest>"
  config_version: "<reference>"
  schema_version: "<version>"
  feature_flags: "<state-reference>"

topology:
  nodes: ["<node-id>"]
  zones: ["<zone>"]
  dependencies: ["<dependency>"]
  primary_or_leader: "<role-and-id>"

data_state:
  snapshot_id: "<snapshot-id>"
  snapshot_consistency: "crash_consistent | application_consistent"
  database_position: "<LSN-or-sequence>"
  broker_offsets: "<topic-partition-offsets>"
  transaction_inventory: "<artifact-reference>"
  checksum_manifest: "<artifact-reference>"

observability:
  metric_window: "<start/end UTC>"
  log_query: "<query-reference>"
  trace_filter: "<filter-reference>"
  sampling_rate: "<rate>"

integrity:
  artifact_count: "<count>"
  manifest_hash: "<hash>"
  missing_artifacts: ["<artifact and reason>"]
  redaction_applied: true
  retention_until: "<date-or-policy>"
~~~

Không điền secret hoặc giá trị nhạy cảm vào manifest. Nếu một trường không áp dụng, ghi rõ not_applicable; nếu không thu thập được, ghi unavailable và lý do.

## 12. Quy trình chụp trạng thái trong một bài reliability test

### Bước 1: Xác định giả thuyết và tiêu chí đối chiếu

Viết rõ failure mode, dữ liệu hoặc trạng thái cần chứng minh, RTO/RPO nếu liên quan và invariant nghiệp vụ. Từ đó chọn trường cần chụp.

### Bước 2: Lập capture plan

Định nghĩa mốc T0–T7, nguồn dữ liệu, tần suất lấy mẫu, run ID và người chịu trách nhiệm. Xác định artifact bắt buộc và trường nào cần ẩn danh.

### Bước 3: Chuẩn bị môi trường và quyền

Kiểm tra phạm vi được phép, tài khoản, storage, quota và khả năng thu thập. Xác minh công cụ có thể dừng và không gây tải hoặc tác động ngoài dự kiến.

### Bước 4: Chụp baseline

Lưu build/config/topology, trạng thái dữ liệu, transaction inventory, queue/replica position và metric nền. Kiểm tra manifest và checksum nếu có.

### Bước 5: Chụp trước và trong fault

Ghi thời điểm injector bắt đầu, trạng thái process/dependency, request đang xử lý, metric, log, trace và các thay đổi vai trò. Nếu không thể lấy snapshot tại đúng thời điểm, ghi rõ cửa sổ và độ trễ thu thập.

### Bước 6: Chụp sau mitigation hoặc failover

Ghi leader/primary mới, endpoint, replica position, queue offset, transaction state và các operator action. Không xóa hoặc ghi đè artifact trước sự cố.

### Bước 7: Chụp sau khi service restored và fully recovered

Chạy probe nghiệp vụ, thu SLI, kiểm tra latency/error rate, backlog, replica lag và dữ liệu. Phân biệt thời điểm phục vụ lại với thời điểm mọi thành phần đã hội tụ.

### Bước 8: Đối chiếu và kết luận

So sánh các artifact theo run ID và timeline. Phân loại giao dịch, sai lệch, RTO/RPO và khoảng trống bằng chứng. Kết luận pass, fail hoặc inconclusive theo tiêu chí đã định trước.

### Bước 9: Đóng gói và lưu giữ

Tạo manifest, checksum, danh sách artifact thiếu, quy tắc redaction và retention. Kiểm tra quyền truy cập và khả năng truy xuất trước khi đóng run.

## 13. Các lỗi thường gặp khi chụp trạng thái

- **Chỉ chụp database:** bỏ qua queue, offset, cache, config và transaction đang xử lý. Hãy chụp theo luồng nghiệp vụ xuyên hệ thống.
- **Chụp sau khi đã phục hồi:** mất dấu trạng thái trong lúc failure. Hãy xác định mốc capture trước khi chạy.
- **Không ghi snapshot position:** có bản dump nhưng không biết nó tương ứng với commit nào. Ghi LSN, sequence, timestamp và consistency level.
- **Coi snapshot storage là snapshot ứng dụng:** dữ liệu có thể cần recovery log. Ghi loại snapshot và quy trình phục hồi.
- **Không lưu acknowledged transaction:** không xác định được write nào đã được xác nhận rồi bị mất. Tạo transaction inventory trước fault.
- **Chỉ lưu queue depth:** không biết message nào đã xử lý hoặc được giao lại. Lưu offset, message ID và trạng thái tác dụng phụ.
- **Timestamp không đồng bộ:** timeline bị đảo thứ tự. Dùng UTC, đồng hồ đáng tin cậy và ghi clock skew.
- **Chỉ lưu ảnh dashboard:** không tính lại được số liệu hoặc kiểm tra mẫu số. Lưu metric thô/truy vấn và metadata.
- **Thu thập quá nhiều payload:** tăng rủi ro và làm khó truy xuất. Thu tối thiểu, ẩn danh và giới hạn quyền.
- **Không kiểm tra checksum/provenance:** không biết artifact có bị thay đổi hoặc thiếu nguồn. Dùng manifest và ghi cách thu thập.
- **Đánh đồng pending với mất dữ liệu:** kết luận RPO sai. Tra cứu trạng thái và replay theo quy trình trước khi phân loại.
- **Không chụp trạng thái sau fully recovered:** bỏ qua backlog hoặc replica chưa hội tụ. Theo dõi đến khi tiêu chí phục hồi cuối cùng đạt.

## 14. Checklist xác nhận state capture đủ dùng

- [ ] Mục tiêu kiểm thử và failure mode được xác định.
- [ ] Mốc chụp T0–T7 và nguồn timestamp được ghi.
- [ ] Run ID liên kết được injector, service, transaction và artifact.
- [ ] Build, cấu hình, feature flag và topology được lưu.
- [ ] Process, host, dependency và vai trò primary/leader được ghi.
- [ ] Transaction inventory gồm acknowledged, in-flight và pending phù hợp.
- [ ] Snapshot có consistency level, timestamp và log/sequence position.
- [ ] Queue, consumer offset, redelivery và backlog được chụp.
- [ ] Metrics, logs, traces và infrastructure event có cửa sổ rõ.
- [ ] Dữ liệu sau phục hồi được đối chiếu theo ID, checksum hoặc invariant.
- [ ] RTO, RPO và thời điểm fully recovered có bằng chứng.
- [ ] Artifact có manifest, provenance, checksum và danh sách file thiếu.
- [ ] Dữ liệu nhạy cảm được giảm thiểu, che hoặc ẩn danh theo chính sách.
- [ ] Quyền truy cập, retention và cleanup được xác định.
- [ ] Kết luận nêu rõ phần đã chứng minh và khoảng trống bằng chứng.

Chụp trạng thái có kế hoạch giúp biến một lần kiểm thử sự cố thành bằng chứng có thể đối chiếu và tái lập. Khi ghi được điều kiện ban đầu, trạng thái giao dịch, vị trí dữ liệu, queue, cấu hình, timeline và kết quả sau phục hồi, nhóm có thể xác định điều gì thực sự xảy ra, dữ liệu nào còn hoặc cần xử lý, và dịch vụ đã đáp ứng RTO/RPO đến mức nào.
