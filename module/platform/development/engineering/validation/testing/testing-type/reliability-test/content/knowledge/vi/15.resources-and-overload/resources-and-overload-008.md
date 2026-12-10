# Giảm tải và đo thời gian trở về trạng thái ổn định

Sau một đợt quá tải, hệ thống có thể bắt đầu trả request thành công nhưng vẫn chưa phục hồi. Queue còn backlog, connection pool vẫn bận, cache chưa nóng, retry vẫn dồn về dependency và autoscaler có thể đang khởi tạo thêm instance. Nếu mở lại toàn bộ traffic ngay khi thấy một vài request thành công, lượng công việc mới có thể đến nhanh hơn khả năng xử lý phần tồn đọng. Hệ thống lại bão hòa và tạo ra đợt quá tải thứ hai.

Giảm tải có kiểm soát giúp bảo vệ phần năng lực còn lại trong lúc sự cố diễn ra. Quá trình phục hồi cần giảm áp lực, xử lý backlog, làm ấm các thành phần cần thiết và tăng traffic theo từng bước có quan sát. Thời điểm một request đầu tiên thành công không phải lúc hệ thống đã trở về trạng thái ổn định. Cần xác định trạng thái ổn định bằng các điều kiện đo được trong một cửa sổ đủ dài.

Bài học này trình bày cách thiết kế giảm tải và đo thời gian phục hồi sau overload. Nội dung bao gồm load shedding, admission control, retry control, backlog drain, warm-up, gradual ramp-up, hysteresis, tiêu chí steady state, RTO/SLO và kịch bản kiểm thử. Trọng tâm là khôi phục năng lực phục vụ mà không tạo ra một đợt tải thứ hai.

## 1. Quá tải, giảm tải và phục hồi

Quá tải xảy ra khi lượng công việc hoặc chi phí xử lý vượt năng lực an toàn của một hay nhiều thành phần. Dấu hiệu có thể là latency tăng, queue tích tụ, connection pool cạn, CPU hoặc memory bão hòa, retry tăng và error rate vượt mục tiêu.

Giảm tải là tập hợp hành động giới hạn hoặc loại bỏ công việc để ngăn tình trạng xấu đi. Phục hồi là quá trình đưa dịch vụ về khả năng xử lý workload dự kiến, giải quyết công việc tồn đọng và xác nhận các SLI trở lại vùng mục tiêu.

| Giai đoạn | Mục tiêu | Hành động tiêu biểu |
|---|---|---|
| Bình thường | Xử lý tải trong headroom đã định | Theo dõi baseline và capacity |
| Overload | Ngăn tài nguyên cạn và bảo vệ luồng quan trọng | Admission control, load shedding, giới hạn concurrency |
| Ổn định sau giảm tải | Dừng tăng trưởng backlog và hạ áp lực | Giảm producer rate, kiểm soát retry, giữ quota |
| Drain backlog | Hoàn tất công việc còn hợp lệ | Phân bổ capacity cho queue cũ và traffic mới |
| Warm-up | Khôi phục cache, pool và dependency | Warm cache có giới hạn, kiểm tra readiness |
| Ramp-up | Tăng tải mới từng bước | Canary traffic, tăng concurrency theo gate |
| Steady state | Chứng minh hệ thống ổn định trở lại | Đo SLI, backlog, tài nguyên qua cửa sổ liên tiếp |

Không nên gộp các giai đoạn thành một trạng thái healthy. Ví dụ, service có thể trả health check thành công trong khi queue age vẫn tăng hoặc retry storm vẫn còn. Mỗi giai đoạn cần điều kiện vào, điều kiện thoát và người hoặc cơ chế chịu trách nhiệm.

## 2. Thế nào là trở về trạng thái ổn định?

Steady state là trạng thái trong đó hệ thống xử lý workload đại diện mà không có xu hướng tích tụ tài nguyên hoặc suy giảm chất lượng. Giá trị metric không cần cố định tuyệt đối; chúng có thể dao động trong vùng bình thường theo tải và chu kỳ.

Một tiêu chí steady state nên xem xét ít nhất:

- Tỷ lệ request thành công và error rate nằm trong SLO.
- p95/p99 latency nằm trong giới hạn đã đặt.
- Ingress và completion rate cân bằng theo tải hiện tại.
- Queue depth và oldest message age không có xu hướng tăng.
- Retry rate trở về mức nền hoặc giới hạn được chấp nhận.
- CPU, memory, connection pool, disk và worker concurrency còn headroom.
- Dependency khỏe và replication lag nằm trong giới hạn.
- Không còn giao dịch hoặc job quan trọng ở trạng thái unknown/pending quá hạn.

Một metric đơn lẻ không đủ. CPU thấp có thể do service đang từ chối gần hết request; error rate thấp có thể do traffic không đến được hệ thống. Cần đọc các chỉ số cùng offered load, achieved load và trạng thái công việc.

### 2.1. Phân biệt phục hồi chức năng và phục hồi hoàn toàn

Có thể định nghĩa nhiều mốc:

- **Service restored:** luồng chức năng cốt lõi bắt đầu phục vụ lại theo SLI đã chọn.
- **Backlog recovered:** công việc tồn đọng được xử lý hoặc đưa về giới hạn bình thường.
- **Resource recovered:** tài nguyên và pool trở lại vùng vận hành ổn định.
- **Full recovery:** SLI/SLO, backlog, dữ liệu và dependency đều đáp ứng tiêu chí trong cửa sổ hậu kiểm.

RTO cần nêu rõ mốc nào được dùng. Không báo cáo một con số recovery time mà không nói hệ thống đã phục hồi chức năng nào và còn backlog hay giao dịch pending hay không.

## 3. Nhận diện quá tải và xác định nút thắt

Trước khi giảm tải, cần xác định áp lực đang tập trung ở đâu. Giảm nhầm thành phần có thể làm giảm throughput mà không giải quyết nguyên nhân.

| Tín hiệu | Điều có thể cho biết | Kiểm tra tiếp |
|---|---|---|
| CPU cao kéo dài | Xử lý tính toán bão hòa hoặc retry gây lãng phí | CPU/request, thread, GC, lock, retry |
| Memory hoặc RSS tăng | Queue, cache, object hoặc buffer tích tụ | Heap, cache key, in-flight, OOM |
| Connection pool wait tăng | Dependency không theo kịp hoặc pool quá nhỏ | DB latency, active/idle connection, lock wait |
| Queue depth và oldest age tăng | Producer vượt consumer hoặc message bị kẹt | Ingress/completion, partition lag, retry |
| p95/p99 tăng | Một phần request chậm hoặc chờ tài nguyên | Route, dependency, pool wait, sample count |
| 429/503 tăng | Admission control đang từ chối công việc | Offered load, retry behavior, error code |
| Retry rate tăng | Caller hoặc service đang thử lại nhiều lần | Retry budget, backoff, lỗi gốc |
| Disk/I/O tăng | Log, spool hoặc dữ liệu tạm tích tụ | Log rate, retention, file count, I/O wait |

Phân biệt overload do tải mới với overload do retry. Nếu 100 request logic tạo ra 500 attempt vì nhiều lớp retry, giảm traffic gốc một chút có thể chưa đủ. Cần đo operation logic và attempt riêng biệt.

## 4. Giảm tải có kiểm soát

Mục tiêu đầu tiên là đưa hệ thống về vùng mà completion rate có thể theo kịp lượng công việc được nhận. Các biện pháp có thể phối hợp:

1. Giảm arrival rate từ producer hoặc caller.
2. Giới hạn concurrency tại gateway và từng dependency.
3. Từ chối sớm request không thể hoàn tất trong deadline.
4. Tạm dừng hoặc giảm tốc job best-effort và batch.
5. Giảm retry và áp dụng backoff có jitter.
6. Dành capacity cho thao tác critical.
7. Giới hạn queue theo số lượng, byte và tuổi công việc.

Không tăng concurrency vô điều kiện để xử lý backlog. Nếu database hoặc dependency là nút thắt, thêm worker có thể làm contention tăng và completion rate giảm.

### 4.1. Load shedding theo ưu tiên

Phân loại công việc trước khi overload xảy ra:

| Nhóm | Ví dụ | Chính sách trong overload |
|---|---|---|
| Critical | Ghi nhận giao dịch hoặc cập nhật trạng thái cốt lõi | Dành capacity và giới hạn chặt |
| Important | Tra cứu trạng thái, thao tác hỗ trợ | Giảm concurrency hoặc trả retry guidance |
| Best effort | Recommendation, analytics không đồng bộ | Tạm hoãn hoặc từ chối có kiểm soát |
| Batch/background | Export, tổng hợp, reindex | Pause, reschedule hoặc chạy sau |

Không drop công việc đã được xác nhận accepted nếu hợp đồng yêu cầu xử lý. Với job bất đồng bộ, cần lưu bền vững trước khi trả job ID. Công việc bị từ chối phải có mã lỗi và hướng dẫn caller; công việc được hoãn phải có trạng thái truy vấn được.

### 4.2. Admission control và deadline

Nếu thời gian chờ dự kiến cộng thời gian xử lý vượt deadline, từ chối sớm có thể tốt hơn nhận rồi timeout. Admission control nên xem queue age, concurrency, pool wait, dependency latency và priority.

Khi tải giảm, đừng tự động bỏ giới hạn admission ngay. Giữ giới hạn trong giai đoạn drain và chỉ nới theo các gate đo được.

## 5. Kiểm soát retry để không tự tạo overload mới

Sau overload, nhiều caller có thể nhận timeout hoặc 503 gần cùng lúc. Nếu tất cả retry sau một khoảng cố định, hệ thống nhận một burst mới ngay khi vừa bắt đầu phục hồi.

Caller và service cần:

- Phân loại lỗi retryable và non-retryable.
- Tôn trọng Retry-After khi được cung cấp.
- Dùng exponential backoff có giới hạn và jitter.
- Đặt retry budget theo operation hoặc dependency.
- Giữ idempotency key cho cùng thao tác logic.
- Không retry vượt deadline tổng thể.
- Tránh retry chồng lớp ở client, SDK, proxy và service.

Với thao tác có side effect, timeout không chứng minh transaction thất bại. Caller cần dùng idempotency key hoặc tra cứu operation ID trước khi tạo thao tác mới.

### 5.1. Retry storm sau khi dependency phục hồi

Một dependency có thể vừa khỏe lại nhưng lập tức nhận hàng nghìn retry đang chờ. Có thể dùng retry budget, token bucket, concurrency limit và gradual release để dàn đều lượng retry.

Không mở toàn bộ retry queue cùng lúc. Ưu tiên thao tác còn trong deadline và có giá trị nghiệp vụ; các attempt đã hết hạn cần được loại hoặc đưa vào quy trình xử lý riêng theo hợp đồng.

### 5.2. Hysteresis cho retry và admission

Hysteresis dùng ngưỡng hoặc thời gian khác nhau cho trạng thái giảm tải và phục hồi để tránh bật/tắt liên tục. Ví dụ, admission chỉ được nới sau khi latency và queue age ở dưới ngưỡng phục hồi trong nhiều cửa sổ, không phải ngay khi một mẫu metric giảm.

## 6. Tách traffic mới khỏi backlog cũ

Sau overload, hệ thống có hai nguồn công việc:

- Traffic mới đang đến từ caller.
- Backlog cũ đang chờ xử lý từ trước.

Nếu cả hai cùng tranh capacity mà không có chính sách, traffic mới có thể chiếm hết worker khiến backlog không bao giờ drain; hoặc backlog chiếm hết worker khiến request mới quan trọng bị đói.

Có thể chia capacity theo quota hoặc scheduler:

- Một phần dành cho traffic critical mới.
- Một phần dành cho backlog có thời hạn.
- Một phần headroom cho retry hợp lệ và tác vụ recovery.

Tỷ lệ cụ thể phụ thuộc SLO và nghiệp vụ. Điều quan trọng là đo completion riêng cho từng nhóm và tránh starvation.

### 6.1. Ưu tiên theo tuổi và deadline

Với queue, có thể ưu tiên message sắp hết deadline hoặc đã chờ lâu, nhưng cần tránh để message mới luôn vượt lên. Với job có thời hạn đã hết, có thể chuyển sang expired/dead-letter theo chính sách thay vì tiêu thụ capacity vô ích.

### 6.2. Giới hạn prefetch

Consumer prefetch quá nhiều message có thể giữ công việc trong memory và làm khó phân phối công bằng. Sau overload, giảm prefetch hoặc chỉ lấy thêm khi worker có slot giúp giới hạn in-flight. Theo dõi cả broker backlog và message đã giao nhưng chưa ack.

## 7. Ước tính thời gian drain backlog

Nếu backlog ban đầu là \(Q_0\), tốc độ xử lý hoàn tất là \(\mu\) và tốc độ công việc mới đến là \(\lambda\), khi \(\mu > \lambda\), tốc độ giảm backlog ròng là:

\[
\text{Drain rate} = \mu - \lambda
\]

Thời gian drain lý thuyết:

\[
T_{\text{drain}} = \frac{Q_0}{\mu - \lambda}
\]

Ví dụ, queue có 24.000 message, consumer hoàn tất 180 message/giây và producer vẫn gửi 100 message/giây. Tốc độ giảm ròng là 80 message/giây, nên thời gian drain lý thuyết là:

\[
\frac{24.000}{180-100}=300\text{ giây}
\]

Đây là ước lượng, không phải cam kết. Thực tế có thể chậm hơn do retry, message lỗi, phân phối partition, batch size, downstream throttling hoặc capacity biến động.

Nếu \(\mu \leq \lambda\), backlog không thể giảm trong điều kiện hiện tại. Cần giảm arrival rate, tăng capacity an toàn hoặc loại bỏ công việc hết hạn theo chính sách.

### 7.1. Tính drain theo nhóm

Nếu có queue critical và best-effort, tính completion và arrival riêng. Tổng queue giảm không có nghĩa queue critical đã được xử lý. Đo oldest age, deadline và tỷ lệ hoàn tất theo từng priority.

### 7.2. Dùng dữ liệu thực để dự báo

Tính drain rate trên nhiều cửa sổ và ghi rõ khoảng lấy mẫu. Nếu completion rate tăng khi backlog lớn rồi giảm khi queue nhỏ, phép ngoại suy tuyến tính từ một cửa sổ có thể sai. Cập nhật dự báo theo quan sát mới.

## 8. Phục hồi capacity trước khi tăng tải mới

Một số thành phần cần thời gian để trở lại trạng thái phục vụ:

- Cache cần nạp working set và làm mới dữ liệu.
- Connection pool cần mở kết nối và kiểm tra health.
- JVM cần warm-up JIT và ổn định garbage collection.
- Autoscaler cần khởi tạo instance, pull image và readiness.
- Replica cần catch-up replication lag.
- Consumer cần khởi tạo partition assignment và phục hồi checkpoint.
- Rate limiter, circuit breaker và adaptive concurrency cần chuyển trạng thái có kiểm soát.

Không đưa traffic đầy đủ vào instance mới chỉ vì process đã chạy. Readiness nên phản ánh critical path đã sẵn sàng. Warm-up cần có giới hạn để chính quá trình nạp cache hoặc mở connection không làm dependency bị quá tải.

### 8.1. Warm-up có kiểm soát

Có thể dùng một lượng request nhỏ hoặc job warm-up có quota. Ưu tiên key hoặc route đại diện; tránh quét toàn bộ dữ liệu và tạo một burst lớn. Theo dõi cache hit ratio, backend QPS, pool usage và latency trong lúc warm-up.

### 8.2. Autoscaling không thay thế admission control

Scale-out có độ trễ. Trong lúc instance mới khởi động, admission control vẫn cần giới hạn tải. Khi instance ready, không tăng traffic vượt tổng capacity đã xác minh.

### 8.3. Capacity thực dụng

Không coi CPU thấp là bằng chứng đủ capacity. Nút thắt có thể là database, network, lock, disk hoặc dependency. Đo achieved throughput và latency tại mức tải tăng dần để xác định capacity an toàn.

## 9. Ramp-up từng bước sau overload

Ramp-up là quá trình tăng traffic hoặc concurrency theo các bước nhỏ sau khi điều kiện phục hồi đạt yêu cầu. Một quy trình minh họa:

1. Giữ admission ở mức bảo vệ trong khi xử lý backlog.
2. Xác nhận dependency, pool và instance ready.
3. Cho một phần nhỏ traffic mới vào.
4. Quan sát latency, error rate, queue growth và tài nguyên qua cửa sổ.
5. Nếu các gate đạt, tăng thêm một mức đã định.
6. Nếu có tín hiệu xấu, dừng tăng hoặc giảm về mức trước.
7. Lặp lại đến mức workload mục tiêu.

~~~mermaid
flowchart TD
    A[Giảm tải và giới hạn intake] --> B[Ổn định dependency]
    B --> C[Drain backlog theo quota]
    C --> D[Warm-up và xác minh capacity]
    D --> E[Cho một phần traffic mới]
    E --> F{SLI, queue và tài nguyên ổn định?}
    F -->|Có| G[Tăng traffic từng bước]
    G --> H{Đạt workload mục tiêu?}
    H -->|Chưa| E
    H -->|Rồi| I[Theo dõi steady state]
    F -->|Không| J[Dừng ramp-up hoặc giảm tải]
    J --> C
~~~

Không có tỷ lệ ramp-up cố định phù hợp cho mọi hệ thống. Chọn kích thước bước và thời gian quan sát theo tốc độ phản ứng của dependency, kích thước backlog và SLO. Bước càng lớn thì nhanh đạt tải mục tiêu nhưng rủi ro tạo spike càng cao.

### 9.1. Canary traffic

Canary đưa một tỷ lệ nhỏ request hoặc một nhóm tenant vào capacity vừa phục hồi. So sánh SLI của nhóm canary với nhóm đang phục vụ ổn định. Nếu khác biệt vượt ngưỡng, dừng mở rộng.

Canary chỉ có ý nghĩa nếu traffic đại diện cho workload thật và có thể giới hạn phạm vi. Không chọn riêng request nhẹ rồi kết luận toàn bộ hệ thống đã sẵn sàng cho request nặng.

### 9.2. Tăng concurrency có kiểm soát

Tăng số worker hoặc connection từng bước. Theo dõi throughput, queue age, lock wait và downstream latency. Nếu throughput không tăng nhưng latency và resource usage tăng, đã vượt điểm capacity hiệu quả; giảm concurrency về mức tốt hơn.

## 10. Định nghĩa gate phục hồi

Gate là điều kiện cần đạt trước khi chuyển sang giai đoạn tiếp theo. Nên kết hợp nhiều nhóm tín hiệu:

| Nhóm | Ví dụ gate |
|---|---|
| SLI | Success rate, error rate và p95/p99 trong mục tiêu |
| Queue | Net growth không dương ngoài dự kiến; oldest age giảm hoặc trong giới hạn |
| Retry | Retry rate và attempt/operation trở về vùng chấp nhận |
| Dependency | Latency, error rate và pool wait ổn định |
| Resource | CPU, memory, disk, connection và worker còn headroom |
| Data | Replication lag, transaction pending và consistency đạt yêu cầu |
| Telemetry | Metrics/logs/traces đầy đủ và cập nhật đúng |

Gate cần có thời gian duy trì. Một cửa sổ tốt không đủ nếu cửa sổ tiếp theo lại xấu. Có thể yêu cầu nhiều cửa sổ liên tiếp hoặc một khoảng ổn định tối thiểu phù hợp với chu kỳ tải.

### 10.1. Hysteresis

Đặt ngưỡng để vào chế độ giảm tải và ngưỡng phục hồi khác nhau. Ví dụ, service bắt đầu shed load khi queue age vượt mức cảnh báo; chỉ nới admission khi queue age giảm thấp hơn ngưỡng phục hồi và giữ ổn định trong một khoảng. Khoảng cách này tránh việc hệ thống bật/tắt chế độ quá tải liên tục.

### 10.2. Không để một metric quyết định toàn bộ

Queue có thể giảm vì producer bị chặn, không phải vì consumer xử lý tốt. Error rate có thể thấp vì gateway từ chối mọi request. Cần đọc metric cùng offered load, achieved load và completion.

## 11. Đo thời gian trở về trạng thái ổn định

Định nghĩa mốc thời gian trước khi chạy test:

| Mốc | Ý nghĩa |
|---|---|
| T_impact | Tác động overload bắt đầu theo tiêu chí đã định |
| T_detect | Hệ thống phát hiện áp lực hoặc SLI suy giảm |
| T_shed | Biện pháp giảm tải bắt đầu có hiệu lực |
| T_pressure | Tốc độ tăng backlog và áp lực tài nguyên được khống chế |
| T_dependency | Dependency và pool trở lại trạng thái phục vụ |
| T_drain | Backlog về ngưỡng bình thường hoặc hết phần cần xử lý |
| T_warm | Warm-up và readiness đạt |
| T_first_success | Request đầu tiên thành công sau giai đoạn lỗi |
| T_ramp_complete | Traffic đạt mức workload mục tiêu |
| T_steady | Tất cả gate giữ ổn định trong cửa sổ xác định |

Các khoảng thời gian có thể tính:

\[
T_{\text{stabilize}} = T_{\text{pressure}} - T_{\text{shed}}
\]

\[
T_{\text{drain}} = T_{\text{drain}} - T_{\text{pressure}}
\]

\[
T_{\text{return-to-steady}} = T_{\text{steady}} - T_{\text{impact}}
\]

Tên mốc trong báo cáo phải được phân biệt rõ với công thức. Nếu backlog vẫn còn nhưng chức năng cốt lõi đã đáp ứng SLO, có thể báo cáo service restored và backlog recovery riêng. Không gọi T_first_success là thời gian trở về steady state.

### 11.1. Cửa sổ xác nhận steady state

Định nghĩa trước:

- Các SLI và resource metric cần đạt.
- Số cửa sổ liên tiếp hoặc thời lượng quan sát.
- Workload và operation mix phải duy trì.
- Ngưỡng cho phép của queue growth và retry.
- Cách xử lý batch hoặc chu kỳ tự nhiên.

Ví dụ, có thể yêu cầu error rate và p95 nằm trong SLO qua ba cửa sổ liên tiếp, queue age không tăng và CPU còn headroom. Số cửa sổ và thời lượng cần dựa trên tốc độ thay đổi của hệ thống, không dùng như quy tắc chung.

## 12. Liên hệ với RTO, SLO và error budget

RTO là mục tiêu thời gian khôi phục chức năng được định nghĩa. Nếu dịch vụ chỉ trả một số request thành công nhưng chưa đạt SLI, chưa drain backlog hoặc còn giao dịch quan trọng chưa được đối soát, cần nêu rõ phạm vi phục hồi nào đã đạt.

Một báo cáo nên tách:

- Thời gian đến khi chức năng cốt lõi được khôi phục.
- Thời gian đến khi SLI ổn định ở workload mục tiêu.
- Thời gian drain backlog.
- Thời gian đối soát transaction/job pending.
- Thời gian phục hồi capacity và redundancy.

Error budget cho biết mức độ tiêu thụ ngân sách lỗi trong sự kiện. Một đợt overload có thể kết thúc nhưng đã gây burn rate cao; cần tính cả thời gian suy giảm và tỷ lệ request bị từ chối theo định nghĩa SLI.

Không thay đổi định nghĩa SLI sau khi test để kết quả trông tốt hơn. Nếu cần bổ sung SLI cho backlog hoặc recovery, phiên bản hóa tiêu chí và nêu rõ trong báo cáo.

## 13. Observability trong quá trình phục hồi

Phải quan sát cả nguồn tải, công việc tồn đọng, năng lực xử lý và kết quả người dùng.

### 13.1. Tải và admission

- Offered request rate và achieved request rate.
- Accepted, rejected, deferred và shed count.
- Tỷ lệ theo operation, tenant và priority.
- Retry attempt và retry budget consumed.
- Concurrency hiện tại và giới hạn áp dụng.

### 13.2. Queue và công việc

- Queue depth và queue bytes.
- Oldest message age.
- Ingress, completion và net drain rate.
- In-flight/prefetched count.
- Retry, dead-letter và expired job.
- Backlog theo partition hoặc priority.

### 13.3. SLI và tài nguyên

- Success/error/timeout rate.
- p50/p95/p99 latency.
- CPU, memory, GC, disk, I/O và network.
- Connection pool active, idle và wait time.
- Dependency latency/error và replication lag.
- Cache hit ratio, warm-up progress và eviction.

### 13.4. Timeline và trace

Ghi timestamp cho lúc overload bắt đầu, lúc shed load có hiệu lực, lúc backlog ngừng tăng, lúc dependency ổn định, lúc bắt đầu ramp-up và lúc steady state được xác nhận. Dùng experiment ID và correlation ID để liên kết metrics, logs, traces, queue message và transaction.

Telemetry pipeline cũng có thể bị quá tải. Theo dõi dropped metrics/logs, collector lag và khoảng trống dữ liệu. Không kết luận hệ thống ổn định nếu metric quan trọng đã ngừng cập nhật.

## 14. Thiết kế kịch bản kiểm thử phục hồi sau overload

Một kịch bản nên có giả thuyết, profile tải, điểm quá tải, biện pháp giảm tải, chính sách drain, ramp-up và tiêu chí steady state.

| Kịch bản | Cách tạo áp lực | Điều cần xác minh khi phục hồi |
|---|---|---|
| Burst traffic | Tăng arrival rate nhanh rồi hạ xuống | Admission ổn định, queue drain và ramp-up không tạo spike |
| Overload kéo dài | Giữ arrival rate cao hơn completion | Backlog có giới hạn, shed load bảo vệ critical path |
| Dependency chậm | Tăng latency hoặc lỗi ở DB/provider | Retry được kiểm soát, pool phục hồi trước ramp-up |
| Consumer pause | Tạm dừng worker rồi bật lại | Prefetch, concurrency và backlog drain an toàn |
| Retry storm | Cho caller retry đồng loạt sau timeout | Backoff/jitter/budget phân tán attempt |
| Cold start | Khởi động instance mới khi backlog còn | Warm-up có quota, readiness và capacity gate |
| Batch cùng traffic mới | Bật lại batch khi API đang phục hồi | Batch không chiếm hết capacity |
| Autoscaling trễ | Làm chậm việc thêm instance | Admission bảo vệ trong lúc scale-out |
| Recovery dao động | Làm dependency khỏe/yếu luân phiên | Hysteresis ngăn ramp-up và shed-load bật/tắt liên tục |

### 14.1. Đặt workload đại diện

Ghi rõ arrival rate, operation mix, payload size, tenant mix, concurrency và deadline. Giữ một phần traffic mới trong suốt giai đoạn drain để mô phỏng hoạt động thực tế. Nếu dừng hoàn toàn producer, kết quả drain sẽ không phản ánh tình huống production.

### 14.2. Đặt giới hạn dừng an toàn

Trước khi chạy, xác định watermark cho memory, disk, queue age, error rate và dependency. Nếu vượt giới hạn, ngừng tạo tải và bắt đầu giảm tải. Không để bài test tự tiếp tục đến khi môi trường mất khả năng điều khiển.

### 14.3. Lặp lại giai đoạn ramp-up

Thử nhiều kích thước bước và thời gian quan sát. Xác định mức tăng nào tạo throughput tốt mà không làm queue growth, latency hoặc retry tăng mất kiểm soát. Lưu cả lần ramp-up thành công và lần phải rollback.

## 15. Ví dụ: phục hồi API đơn hàng sau database overload

Giả sử API nhận 150 request/giây. Database chỉ có thể xử lý ổn định 120 transaction/giây trong cấu hình hiện tại. Một batch báo cáo làm database latency tăng, khiến API timeout và caller retry. Tổng attempt tăng lên 260/giây, queue và connection pool bắt đầu tích tụ.

### 15.1. Giảm tải

1. Giới hạn concurrency gọi database.
2. Tạm hoãn batch báo cáo và job best-effort.
3. Trả 503 có retry guidance cho request không thể nhận an toàn.
4. Caller dùng backoff, jitter và cùng idempotency key.
5. Giữ capacity cho tạo/tra cứu đơn hàng quan trọng.

Theo dõi offered load, achieved load, database pool wait, retry rate và queue age. Chỉ chuyển sang drain khi backlog không còn tăng ngoài dự kiến và database latency đã hạ.

### 15.2. Drain backlog

Giả sử backlog còn 18.000 transaction hợp lệ. Database xử lý 130 transaction/giây và traffic mới chiếm 80 transaction/giây. Capacity còn lại cho backlog là khoảng 50 transaction/giây; thời gian drain lý thuyết là 360 giây.

Nếu retry tăng trở lại hoặc batch được bật sớm, completion dành cho backlog giảm và thời gian drain kéo dài. Phân bổ quota riêng giúp công việc cũ và traffic mới cùng tiến triển.

### 15.3. Ramp-up

Sau khi pool wait, latency và error rate ổn định, tăng traffic mới theo từng bước. Mỗi bước giữ đủ lâu để quan sát p95/p99, queue age, retry và database headroom. Nếu một gate thất bại, dừng tăng và quay lại mức trước.

### 15.4. Xác nhận steady state

Chỉ kết luận phục hồi hoàn toàn khi:

- API đáp ứng SLO tại workload mục tiêu.
- Database latency và pool wait ổn định.
- Backlog về giới hạn bình thường, oldest age trong SLA.
- Retry rate trở lại baseline.
- Batch chỉ được mở lại theo quota.
- Không còn transaction pending/unknown quá hạn.
- Capacity còn headroom cho burst dự kiến.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Mở toàn bộ traffic khi request đầu tiên thành công | Tạo đợt overload thứ hai | Ramp-up theo gate và cửa sổ ổn định |
| Bỏ giới hạn admission ngay khi dependency khỏe | Backlog và traffic mới tranh capacity | Giữ quota trong giai đoạn drain |
| Xả toàn bộ retry cùng lúc | Retry storm | Backoff, jitter, retry budget và gradual release |
| Chỉ nhìn queue depth | Không biết backlog có đang drain hay message cũ bị kẹt | Theo dõi oldest age và net drain rate |
| Tăng worker không đo downstream | Database hoặc dependency quá tải thêm | Đo capacity end-to-end |
| Bật batch ngay khi API phục hồi | Batch chiếm hết headroom | Khôi phục batch theo quota riêng |
| Chỉ đo first success | Bỏ sót SLI và backlog chưa ổn định | Đo T_steady và recovery từng phần |
| Warm-up bằng burst lớn | Cache/dependency quá tải trong lúc phục hồi | Warm-up có giới hạn |
| Không đặt hysteresis | Hệ thống dao động giữa shed và ramp-up | Dùng ngưỡng vào/ra khác nhau |
| Không đối soát job pending | Công việc bị bỏ quên sau khi service healthy | Reconciliation trước khi kết thúc |

## 17. Checklist trước khi kết luận

- [ ] Đã xác định nút thắt và nguyên nhân overload.
- [ ] Offered load, achieved load và retry attempt được đo riêng.
- [ ] Load shedding bảo vệ luồng critical và có chính sách cho best-effort.
- [ ] Queue/buffer có giới hạn và backlog được phân loại theo priority/deadline.
- [ ] Retry có backoff, jitter, budget và idempotency.
- [ ] Admission control vẫn hoạt động trong giai đoạn drain.
- [ ] Completion rate lớn hơn tổng lượng công việc mới được nhận khi cần drain.
- [ ] Warm-up và autoscaling có quota, readiness và capacity gate.
- [ ] Ramp-up thực hiện theo từng bước với điều kiện dừng/rollback rõ.
- [ ] Hysteresis ngăn chuyển trạng thái liên tục.
- [ ] SLI, queue age, retry và resource headroom ổn định qua cửa sổ đã định nghĩa.
- [ ] Backlog, transaction pending và dữ liệu được đối soát.
- [ ] RTO và các mốc phục hồi được báo cáo riêng.
- [ ] Telemetry đầy đủ trong toàn bộ timeline.
- [ ] Bằng chứng workload, dashboard query và kết quả test được lưu theo experiment ID.

Giảm tải chỉ là bước đầu của phục hồi. Hệ thống cần khống chế retry và backlog, khôi phục dependency, drain công việc theo quota rồi tăng traffic mới từng bước. Thời gian trở về trạng thái ổn định phải được đo đến khi SLI, queue, retry và tài nguyên duy trì trong vùng mục tiêu qua một cửa sổ xác định. Cách làm này giúp tránh mở tải quá sớm, hạn chế đợt overload thứ hai và cung cấp bằng chứng rõ ràng về khả năng phục hồi sau sự cố.
