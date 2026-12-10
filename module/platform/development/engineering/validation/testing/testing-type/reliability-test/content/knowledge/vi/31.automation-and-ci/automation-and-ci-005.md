# Điều phối các mốc baseline, gây lỗi, quan sát và phục hồi

Một reliability test chỉ có giá trị khi nhóm biết hệ thống hoạt động ra sao trước fault, fault bắt đầu và kết thúc lúc nào, những tín hiệu nào thay đổi, và dịch vụ đã phục hồi đến mức nào. Nếu mỗi bước được chạy thủ công hoặc theo lịch riêng, timeline có thể bị lệch: fault được kích hoạt trước khi baseline đủ ổn định, telemetry chưa sẵn sàng, hoặc test kết thúc ngay khi request đầu tiên thành công dù backlog vẫn tăng. Khi đó kết quả khó tái hiện và khó chứng minh nguyên nhân.

Điều phối các mốc baseline, gây lỗi, quan sát và phục hồi là thiết kế một workflow có trạng thái, trong đó từng giai đoạn chỉ bắt đầu khi điều kiện của giai đoạn trước đã được xác nhận. Workflow ghi lại timestamp, experiment ID, cấu hình, workload, fault scope và bằng chứng. Nó có thể tự động chạy trong CI hoặc được điều khiển bởi người vận hành, nhưng phải có cùng hợp đồng về điều kiện vào, điều kiện ra, timeout và điểm dừng an toàn.

Bài học này trình bày cách xây một experiment timeline có thể tái lập: chuẩn bị môi trường, xác nhận baseline, áp dụng workload, kích hoạt fault có kiểm soát, quan sát tác động, gỡ fault, thực hiện recovery, xác minh steady state và lưu báo cáo. Nội dung bao gồm đồng bộ thời gian, barrier, state machine, gate, fault lease, telemetry, RTO/RPO, xử lý timeout và các kịch bản kiểm thử trong pipeline.

## 1. Vì sao cần điều phối theo mốc?

Một reliability test thường có nhiều hoạt động phụ thuộc nhau:

1. Môi trường phải sẵn sàng trước khi tạo workload.
2. Workload phải đạt trạng thái nền trước khi gây lỗi.
3. Telemetry phải ghi nhận được dữ liệu trước, trong và sau fault.
4. Fault phải được áp dụng đúng target và đúng thời điểm.
5. Fault cần được gỡ hoặc hết lease trước khi recovery được đánh giá.
6. Recovery phải được xác nhận qua SLI, tài nguyên, backlog và dữ liệu.
7. Evidence cần được thu thập trước khi cleanup môi trường.

Nếu bỏ qua thứ tự, test có thể đưa ra kết luận sai. Ví dụ, latency tăng sau khi fault được kích hoạt nhưng baseline vốn đã xấu; hoặc fault đã được gỡ nhưng circuit breaker vẫn mở nên hệ thống chưa bắt đầu phục hồi. Điều phối theo mốc làm rõ trạng thái nào đã đạt và trạng thái nào còn chờ.

## 2. Các giai đoạn của một experiment

Một workflow tổng quát có thể chia thành:

| Giai đoạn | Mục tiêu | Điều kiện chuyển tiếp |
|---|---|---|
| Prepare | Tạo session, kiểm tra target, quota và quyền | Mọi resource đã định danh và sẵn sàng |
| Warm-up | Ổn định cache, pool và background task | Startup hoàn tất, không còn warm-up bất thường |
| Baseline | Đo hành vi bình thường dưới workload đại diện | SLI và metric nền nằm trong vùng chấp nhận |
| Fault setup | Cấu hình fault plan, scope và expiry | Fault controller xác nhận target và policy |
| Fault active | Tạo lỗi theo cường độ/thời lượng định trước | Tác động và telemetry được quan sát |
| Fault removal | Gỡ fault hoặc chờ lease hết | Target xác nhận fault không còn hiệu lực |
| Recovery | Cho hệ thống phục hồi theo chính sách | Các recovery gate đạt |
| Steady-state verify | Duy trì workload và xác nhận ổn định | Gate giữ trong cửa sổ đã định |
| Evidence and cleanup | Lưu kết quả, đối soát và thu hồi resource | Evidence được lưu và cleanup xác minh |

Không phải test nào cũng cần đủ mọi giai đoạn. Tuy nhiên, nếu bỏ một giai đoạn, lý do và ảnh hưởng đến kết luận phải được ghi rõ.

## 3. Dùng state machine thay cho chuỗi lệnh rời rạc

Workflow nên có trạng thái tường minh. Mỗi trạng thái quy định hành động được phép, điều kiện chuyển tiếp và cách xử lý khi lỗi.

~~~mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> BaselineRunning
    BaselineRunning --> BaselineQualified
    BaselineQualified --> FaultArmed
    FaultArmed --> FaultActive
    FaultActive --> FaultRemoved
    FaultRemoved --> Recovering
    Recovering --> SteadyStateVerifying
    SteadyStateVerifying --> Completed
    BaselineRunning --> Aborted
    FaultArmed --> Aborted
    FaultActive --> Aborted
    Recovering --> Aborted
    SteadyStateVerifying --> Aborted
    Completed --> [*]
    Aborted --> [*]
~~~

Các trạng thái như Failed, TimedOut hoặc NeedsOperator có thể được bổ sung tùy nền tảng. Tránh dùng một cờ boolean chung như done để đại diện cho nhiều ý nghĩa khác nhau.

### 3.1. Lưu trạng thái bền vững

Nếu orchestrator restart giữa experiment, workflow cần biết đã hoàn tất bước nào. Lưu state, timestamp, operation ID, fault lease ID và checkpoint ở nơi bền vững. Không dựa vào biến trong bộ nhớ của một runner nếu job có thể bị chuyển máy hoặc retry.

### 3.2. Chuyển trạng thái một cách nguyên tử

Chỉ một controller nên sở hữu quyền chuyển trạng thái. Dùng compare-and-set theo version hoặc lock có fencing để tránh hai worker cùng kích hoạt fault hoặc cùng gỡ fault. Mỗi transition ghi actor, thời điểm và lý do.

## 4. Định danh experiment và đồng bộ thời gian

Mọi thành phần cần dùng cùng một experiment ID để liên kết workload, fault controller, ứng dụng và telemetry. ID nên được tạo một lần và truyền qua toàn bộ workflow.

Execution record cần có:

- Experiment ID và attempt ID.
- Commit, build, image digest và cấu hình.
- Environment, region, cluster và target resource.
- Workload profile, seed và data version.
- Fault plan ID và fault lease ID.
- Người hoặc service account điều khiển.
- Timestamp cho từng transition.
- Kết quả từng gate và liên kết evidence.

### 4.1. Wall clock và monotonic clock

Wall clock hữu ích để liên kết log giữa nhiều máy, nhưng có thể lệch hoặc bị điều chỉnh. Monotonic clock phù hợp để đo duration trong cùng process. Khi đo khoảng thời gian xuyên hệ thống, cần đồng bộ clock và ghi nguồn timestamp.

### 4.2. Đặt tên các mốc rõ ràng

Không dùng một trường timestamp tên started cho cả thời điểm job bắt đầu, workload bắt đầu và fault bắt đầu. Tách các mốc:

- T_prepare
- T_baseline_start
- T_baseline_qualified
- T_fault_armed
- T_fault_active
- T_fault_removed
- T_recovery_start
- T_service_restored
- T_steady
- T_cleanup_complete

Ghi cả event time và ingestion time nếu telemetry có thể đến trễ.

## 5. Xác nhận môi trường trước khi đo

Trước baseline, workflow phải xác nhận:

- Đúng environment, namespace, cluster và dependency.
- Đúng phiên bản ứng dụng, schema và cấu hình.
- Đủ quota CPU, memory, storage, connection và network.
- Workload generator và telemetry collector hoạt động.
- Không có fault rule còn sót từ experiment trước.
- Dữ liệu seed và fixture đạt invariant.
- Fault controller chỉ có quyền tác động target đã định danh.
- Có deadline tổng thể và stop condition.

Nếu môi trường đang có deployment, backup hoặc maintenance ngoài kế hoạch, baseline có thể không đại diện. Workflow cần kiểm tra maintenance window hoặc ghi nhận sự kiện nền để quyết định tiếp tục hay hủy.

## 6. Warm-up trước baseline

Warm-up giúp tách chi phí khởi động khỏi steady-state behavior. Cache có thể cần nạp working set; connection pool cần mở kết nối; JVM hoặc runtime cần tối ưu; consumer cần hoàn tất assignment.

Warm-up cần có:

- Workload nhẹ hoặc profile warm-up riêng.
- Thời lượng tối đa.
- Giới hạn QPS và concurrency.
- Điều kiện hoàn tất dựa trên metric.
- Timeout và hành vi khi không hội tụ.

Không bắt đầu baseline chỉ vì timer warm-up đã hết. Nếu cache hit ratio vẫn tăng nhanh hoặc pool wait còn cao, trạng thái nền chưa ổn định. Ngược lại, không warm-up quá lâu đến mức che mất lỗi startup hoặc recovery mà bài test muốn đo.

## 7. Định nghĩa baseline có thể so sánh

Baseline là khoảng tham chiếu trước fault, được đo với workload và điều kiện môi trường đã ghi. Một baseline hữu ích cần xác định:

- Arrival rate, concurrency và operation mix.
- Data mix, payload size và tenant distribution.
- Thời gian warm-up và cửa sổ baseline.
- Phiên bản, topology và resource limits.
- SLI chính và metric bảo vệ.
- Số mẫu tối thiểu.
- Metric nào được tổng hợp theo percentile, rate hoặc gauge.

| Nhóm | Ví dụ baseline |
|---|---|
| SLI | Success rate, timeout rate, p95/p99 latency |
| Throughput | Offered, accepted và completed operations/second |
| Queue | Depth, oldest age, ingress và completion rate |
| Dependency | Latency, error rate, connection/pool wait |
| Resource | CPU, memory, GC, disk, I/O và network |
| Data | Replication lag, pending transaction, consistency checks |

Baseline không phải một giá trị duy nhất. Lưu chuỗi dữ liệu hoặc summary đủ để so sánh cùng cửa sổ sau fault.

### 7.1. Baseline phải đạt gate

Nếu error rate hoặc latency đã vượt mục tiêu trước fault, không nên kích hoạt fault rồi quy toàn bộ suy giảm cho fault đó. Có thể hủy experiment, sửa môi trường hoặc ghi rõ baseline không đạt và chỉ dùng lần chạy để điều tra.

### 7.2. So sánh cùng điều kiện

Khi so baseline với fault/recovery, giữ workload profile và operation mix tương đương. Nếu arrival rate thay đổi, báo cáo sự khác biệt và chuẩn hóa khi phù hợp. Không so sánh p99 của hai cửa sổ có số mẫu quá khác nhau mà không nêu giới hạn.

## 8. Baseline window và tiêu chí ổn định

Chọn cửa sổ đủ dài để có số mẫu cần thiết và bao phủ chu kỳ liên quan. Cửa sổ quá ngắn có thể chứa spike ngẫu nhiên; cửa sổ quá dài có thể trộn nhiều trạng thái.

Một gate baseline có thể yêu cầu:

- SLI nằm trong mục tiêu qua nhiều cửa sổ liên tiếp.
- Throughput đạt workload mục tiêu.
- Queue không có xu hướng tích tụ.
- Resource usage có headroom.
- Dependency latency/error ổn định.
- Telemetry freshness và sample count đạt.

Các ngưỡng phải được định nghĩa trước khi chạy. Không điều chỉnh gate sau khi nhìn thấy kết quả để ép baseline thành pass.

## 9. Chuẩn bị fault plan có giới hạn

Fault plan mô tả chính xác lỗi sẽ được tạo:

- Loại fault: latency, error, packet loss, process kill, dependency outage, resource pressure hoặc data delay.
- Target: service, pod, node, dependency, route hoặc namespace.
- Scope: tỷ lệ instance, request, partition hoặc traffic.
- Intensity: mức delay, tỷ lệ lỗi, bandwidth hoặc số instance.
- Duration và expiry.
- Start condition và stop condition.
- Rollback/removal action.
- Owner và approval.

Fault plan cần được validate trước khi arm. Kiểm tra target phải khớp session và environment. Nếu target không rõ hoặc fault có thể vượt blast radius, workflow phải dừng.

### 9.1. Fault lease và tự hết hạn

Fault nên có lease hoặc TTL để tự hết hiệu lực khi controller mất kết nối. Lease không thay thế thao tác gỡ fault chủ động, nhưng giảm nguy cơ fault bị bỏ quên. Ghi fault ID, expiry và trạng thái removal.

### 9.2. Idempotency của fault action

Arm, inspect và remove nên nhận operation ID. Nếu lệnh arm timeout, controller cần truy vấn trạng thái trước khi gửi lại. Nếu remove được gọi hai lần, thao tác phải an toàn hoặc trả trạng thái đã gỡ.

## 10. Barrier giữa baseline và fault

Barrier đảm bảo mọi điều kiện cần đã đạt trước khi bước tiếp theo bắt đầu. Ví dụ, fault chỉ được kích hoạt khi:

- Baseline đã được xác nhận.
- Workload generator đang chạy ở profile mục tiêu.
- Metrics và logs có dữ liệu mới.
- Fault target đã được kiểm tra.
- Stop controller sẵn sàng.
- Người hoặc service account đã phê duyệt.

Barrier có timeout. Nếu không đủ điều kiện trong thời gian cho phép, experiment chuyển sang TimedOut hoặc Aborted và không tự bỏ qua gate.

Một barrier tốt trả về lý do cụ thể: thiếu sample count, target chưa ready, telemetry stale hoặc baseline vượt ngưỡng. Điều này giúp phân biệt lỗi sản phẩm với lỗi điều phối.

## 11. Kích hoạt fault và xác minh fault thực sự có hiệu lực

Gửi lệnh fault thành công không chứng minh fault đã tác động. Sau khi arm, workflow cần xác minh:

- Fault controller báo active.
- Target và scope đúng.
- Metric ở target thay đổi theo fault dự kiến.
- Fault không ảnh hưởng ngoài scope.
- Timestamp bắt đầu được ghi.
- Fault lease và expiry được theo dõi.

Ví dụ, khi tạo latency 300 ms cho dependency, kiểm tra trace hoặc metric tại đúng dependency cho thấy latency tăng. Nếu chỉ thấy p99 của API tăng mà không có bằng chứng fault đã đến target, không thể khẳng định experiment đã thực hiện đúng.

### 11.1. Fault propagation có chủ đích

Một fault ở dependency có thể gây thay đổi ở service gọi, queue và resource. Ghi rõ quan hệ kỳ vọng trước khi chạy. Quan sát cả metric target và metric downstream để xác định propagation.

### 11.2. Không tăng cường độ ngoài kế hoạch

Nếu fault nhẹ không tạo đủ tín hiệu, không tự tăng intensity trong cùng run mà không cập nhật fault plan và approval. Có thể kết thúc, phân tích và chạy attempt mới với cấu hình rõ ràng.

## 12. Quan sát trong fault window

Trong fault window, cần giữ workload ổn định và quan sát các lớp:

| Lớp | Tín hiệu |
|---|---|
| Người dùng | Success/error/timeout rate, latency percentile |
| Ứng dụng | Thread/worker saturation, exception, retry, circuit breaker |
| Queue | Ingress/completion, depth, oldest age, dead-letter |
| Dependency | Latency, throttle, connection, pool wait, availability |
| Tài nguyên | CPU, memory, GC, disk, I/O, network |
| Dữ liệu | Replication lag, transaction state, version, invariant |
| Điều phối | Fault active, target scope, lease, rollout/scale event |

Thu thập metric ở độ phân giải đủ để quan sát fault ngắn. Giữ raw data khi dùng moving average hoặc aggregation. Gắn experiment ID vào log, trace và report để không trộn với test khác.

### 12.1. Kiểm tra telemetry đang hoạt động

Một lỗi collector có thể làm metric biến mất đúng lúc fault. Theo dõi scrape freshness, dropped sample, log ingestion lag và trace sampling. Nếu mất dữ liệu quan trọng, đánh dấu evidence incomplete thay vì kết luận không có tác động.

### 12.2. So sánh với baseline

Đo chênh lệch latency, error rate, throughput và resource so với baseline cùng workload. Ghi cả giá trị tuyệt đối lẫn phần thay đổi. Một phần trăm tăng nhỏ có thể quan trọng khi metric gần SLO boundary.

## 13. Kết thúc fault và xác nhận đã gỡ

Khi fault window kết thúc, workflow phải gỡ fault hoặc xác nhận lease hết hạn. Sau đó kiểm tra target:

- Fault controller không còn báo active.
- Network rule, proxy rule hoặc process state trở lại như dự kiến.
- Dependency health được xác nhận độc lập.
- Không còn retry hoặc fault injection job đang chạy.
- Không có fault rule sót ở target phụ.

Không bắt đầu đo recovery trước khi biết fault đã dừng. Nếu fault vẫn active, recovery time sẽ không có ý nghĩa.

Nếu remove timeout, truy vấn trạng thái fault bằng ID. Không gửi lệnh remove vô hạn hoặc bỏ qua trạng thái unknown. Khi không thể xác minh fault đã gỡ, chuyển sang NeedsOperator hoặc Aborted và giữ môi trường an toàn.

## 14. Điều phối giai đoạn phục hồi

Recovery không phải một sự kiện duy nhất. Sau khi fault được gỡ, hệ thống có thể cần:

- Khôi phục dependency hoặc replica.
- Đóng circuit breaker theo chính sách.
- Reconnect pool và consumer.
- Drain backlog.
- Retry các operation còn hợp lệ.
- Reconcile transaction pending/unknown.
- Warm cache và khôi phục capacity.
- Tăng traffic theo từng bước.

Workflow nên chia recovery thành các mốc có gate. Không bật lại tất cả traffic và batch ngay khi dependency báo healthy.

### 14.1. Recovery gate theo lớp

| Gate | Điều kiện ví dụ |
|---|---|
| Fault removed | Fault không còn hiệu lực tại đúng target |
| Dependency recovered | Health, latency và error rate đạt |
| Service restored | Critical path phục vụ theo SLI |
| Backlog draining | Completion lớn hơn ingress và oldest age giảm |
| Data reconciled | Transaction, version và invariant được đối soát |
| Capacity restored | Pool, cache, worker và resource có headroom |
| Steady state | Các SLI và metric bảo vệ ổn định qua cửa sổ |

Một gate chỉ đạt khi có evidence. Không suy ra dependency recovered từ việc API trả 200 nếu request đó không đi qua dependency.

## 15. Định nghĩa steady state sau fault

Steady state là trạng thái hệ thống xử lý workload đại diện mà không còn xu hướng suy giảm hoặc tích tụ. Có thể yêu cầu:

- Success rate và latency đạt SLO.
- Error/timeout rate trở lại vùng chấp nhận.
- Ingress và completion cân bằng.
- Queue depth và oldest age không tăng ngoài dự kiến.
- Retry rate trở về baseline.
- Dependency latency và pool wait ổn định.
- CPU, memory, disk và connection còn headroom.
- Replication lag và transaction state đạt yêu cầu.
- Telemetry đầy đủ trong cửa sổ xác minh.

Giữ workload trong một khoảng hậu kiểm đủ dài. Một vài request thành công không chứng minh steady state. Nếu metric có seasonality, cửa sổ cần bao phủ pha vận hành liên quan hoặc được so sánh với baseline tương ứng.

## 16. Đo RTO, RPO và recovery duration

Định nghĩa rõ các mốc trước khi chạy:

- T_fault_start: fault bắt đầu tác động.
- T_fault_end: fault được xác nhận đã gỡ.
- T_service_restored: chức năng mục tiêu trở lại theo SLI.
- T_data_verified: dữ liệu và invariant được đối soát.
- T_backlog_recovered: backlog về ngưỡng mục tiêu.
- T_steady: toàn bộ recovery gate giữ ổn định trong cửa sổ.

Các duration:

\[
T_{\text{service recovery}} =
T_{\text{service restored}} - T_{\text{fault start}}
\]

\[
T_{\text{full recovery}} =
T_{\text{steady}} - T_{\text{fault start}}
\]

RTO cần gắn với chức năng đã cam kết. Có thể báo cáo service recovery và full recovery riêng. RPO được xác minh bằng backup/replication watermark, transaction ID hoặc log sequence; không suy ra chỉ từ thời gian fault.

Nếu có transaction unknown hoặc dữ liệu bị thiếu, ghi phạm vi và cách reconciliation. Không đánh dấu recovery hoàn tất khi chỉ có availability mà chưa xác minh data integrity.

## 17. Xử lý timeout, cancel và runner failure

Orchestrator có thể timeout trong khi fault controller hoặc workload vẫn chạy. Mọi action có side effect cần operation ID và trạng thái truy vấn được.

Khi workflow bị cancel:

1. Chuyển session sang trạng thái cancellation requested.
2. Ngăn tạo fault mới.
3. Gỡ fault đang active hoặc chờ lease hết theo policy.
4. Dừng workload generator có kiểm soát.
5. Thu thập evidence đến thời điểm dừng.
6. Đánh dấu kết quả incomplete/aborted.
7. Cleanup tài nguyên sau khi xác nhận fault đã an toàn.

Nếu runner chết hoàn toàn, watchdog hoặc janitor cần nhận biết lease hết hạn và thu hồi fault/resource. Không dựa vào finally block là cơ chế duy nhất cho cleanup.

### 17.1. Không retry mù quáng

Timeout không chứng minh action chưa chạy. Truy vấn operation status, resource state và audit event trước khi gửi lại arm, remove, failover hoặc restore.

### 17.2. Tách kết quả test và kết quả điều phối

Một experiment có thể phát hiện lỗi sản phẩm nhưng workflow bị lỗi khi thu evidence. Báo cáo nên tách:

- Product outcome: pass/fail theo SLI và invariant.
- Experiment validity: baseline/fault/telemetry có đúng không.
- Orchestration outcome: workflow hoàn tất hay bị abort.
- Evidence completeness: có đủ dữ liệu để kết luận không.

Không gộp tất cả thành một chữ pass nếu một trong các lớp chưa đạt.

## 18. Kịch bản điều phối mẫu

Ví dụ kiểm thử dependency timeout trong một service xử lý đơn hàng:

### 18.1. Prepare

- Tạo experiment ID và namespace riêng.
- Xác nhận build, config, dataset và workload profile.
- Xác minh fault target là dependency sandbox.
- Kiểm tra telemetry collector và stop controller.

### 18.2. Baseline

- Warm-up đến khi cache/pool ổn định.
- Chạy 100 operation/giây trong cửa sổ baseline.
- Xác nhận success rate, p95/p99, queue và dependency latency đạt gate.
- Lưu baseline summary và raw time series.

### 18.3. Fault

- Arm latency fault 300 ms trên dependency sandbox trong 90 giây.
- Xác minh fault active và target đúng.
- Giữ workload không đổi.
- Quan sát timeout, retry, circuit breaker, queue và resource.
- Dừng sớm nếu stop threshold bị vượt.

### 18.4. Recovery

- Remove fault và xác nhận target trở lại bình thường.
- Theo dõi dependency latency và circuit breaker.
- Để queue drain theo quota.
- Đối soát operation ID để bảo đảm không tạo đơn trùng.
- Xác nhận SLI và resource ổn định qua cửa sổ hậu kiểm.

### 18.5. Kết luận

Ghi recovery duration, backlog drain time, SLI delta, retry amplification, data invariant result và mọi khoảng trống telemetry. Nếu fault không được xác minh hoặc baseline không đạt, đánh dấu experiment invalid thay vì pass.

## 19. Tổ chức workflow trong CI

Pipeline có thể biểu diễn các giai đoạn thành job phụ thuộc:

~~~yaml
jobs:
  prepare:
    steps:
      - create-session
      - validate-target
      - start-observability
  baseline:
    needs: prepare
    steps:
      - warm-up
      - run-baseline
      - evaluate-baseline-gates
  fault:
    needs: baseline
    steps:
      - validate-fault-plan
      - arm-fault
      - verify-fault-active
      - observe-fault-window
  recovery:
    needs: fault
    steps:
      - remove-fault
      - verify-fault-removed
      - run-recovery
      - evaluate-steady-state
  evidence:
    if: always()
    steps:
      - collect-timeline
      - export-metrics-and-logs
      - write-experiment-report
      - cleanup-session
~~~

Đây là sơ đồ workflow minh họa, không phải cú pháp của một CI provider cụ thể. Trong triển khai thật, cần bảo đảm recovery và cleanup vẫn chạy khi fault job fail hoặc bị cancel; nếu pipeline engine không hỗ trợ điều kiện phù hợp, dùng watchdog hoặc controller độc lập.

### 19.1. Gate giữa job

Job baseline chỉ thành công nếu baseline gate đạt. Job fault chỉ được phép chạy khi có trạng thái BaselineQualified và approval hợp lệ. Job recovery chỉ được đánh dấu xong khi fault removal được xác nhận.

### 19.2. Giới hạn thời gian tổng thể

Đặt timeout cho từng stage và cho toàn experiment. Timeout phải đủ cho recovery và evidence collection. Không đặt timeout job tổng ngắn hơn thời gian recovery tối đa đã cam kết.

## 20. Evidence và báo cáo

Một experiment report nên chứa:

- Experiment/session ID, attempt và commit.
- Environment, target, phiên bản và cấu hình.
- Workload profile, seed, warm-up và baseline window.
- Baseline gate result.
- Fault plan, target, intensity, start/end và removal confirmation.
- Timeline event và operation IDs.
- SLI/metric trước, trong và sau fault.
- Recovery gate result và steady-state window.
- RTO/RPO hoặc recovery duration theo định nghĩa.
- Data reconciliation và invariant result.
- Stop/abort decision và nguyên nhân.
- Telemetry gap, giới hạn phép đo và độ không chắc chắn.

Lưu truy vấn, dashboard reference hoặc dữ liệu thô đủ để tái lập phép tính. Screenshot chỉ là bổ trợ; không thay thế timestamp, label và query có thể kiểm tra.

### 20.1. Bảo vệ evidence

Không ghi secret, token hoặc payload nhạy cảm vào artifact. Giữ quyền đọc report theo phạm vi dự án và retention policy. Upload evidence trước cleanup nếu môi trường tạm sẽ bị xóa.

## 21. Kịch bản kiểm thử điều phối

| Kịch bản | Tình huống | Điều cần xác minh |
|---|---|---|
| Baseline không ổn định | SLI dao động trước fault | Fault không được arm khi baseline gate fail |
| Telemetry chậm | Collector ingest trễ | Gate dựa trên freshness và event time |
| Fault arm timeout | Controller nhận lệnh nhưng client timeout | Truy vấn operation trước retry |
| Fault sai target | Target ID không thuộc session | Workflow fail closed |
| Fault lease hết | Controller mất kết nối | Fault tự hết hạn và được xác minh |
| Fault remove timeout | Không rõ fault đã gỡ chưa | Không bắt đầu recovery measurement khi trạng thái unknown |
| Runner bị cancel | CI job dừng giữa fault window | Watchdog gỡ fault và lưu trạng thái aborted |
| Recovery kéo dài | Backlog chưa drain | Không đánh dấu steady state quá sớm |
| Data reconciliation fail | Có transaction unknown | Recovery không được completed |
| Thiếu metric | Một SLI không có dữ liệu | Evidence incomplete, không suy ra pass |
| Duplicate orchestrator | Hai worker cùng điều khiển | State transition và fencing ngăn action trùng |
| Retry storm khi dependency phục hồi | Client retry đồng bộ | Backoff/jitter và recovery gate bảo vệ dependency |

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Kích hoạt fault ngay sau khi workload bắt đầu | Baseline chưa đủ mẫu | Baseline gate và barrier |
| Chỉ dùng timer để xác nhận warm-up | Hệ thống có thể chưa ổn định | Gate dựa trên metric |
| Không xác minh fault active | Không biết fault có tác động không | Kiểm tra controller và telemetry tại target |
| Đo recovery trước khi fault được gỡ | Recovery duration sai | Xác nhận fault removal |
| Kết thúc khi request đầu tiên thành công | Bỏ sót backlog và data integrity | Định nghĩa nhiều recovery gate |
| Retry action sau timeout mà không query state | Side effect hoặc fault bị lặp | Operation ID và reconciliation |
| Không có lease | Fault có thể bị bỏ quên | TTL/lease và watchdog |
| Chỉ lưu dashboard screenshot | Không tái lập được kết luận | Lưu raw data, query và event timeline |
| Gộp product fail với orchestration fail | Không rõ lỗi thuộc lớp nào | Tách outcome và validity |
| Cho phép gate thay đổi sau khi xem kết quả | Mất tính khách quan | Version hóa threshold trước run |
| Cleanup trước khi export evidence | Mất dữ liệu điều tra | Evidence stage trước cleanup |
| Không giữ workload nền khi recovery | Bỏ sót khả năng phục vụ thực tế | Duy trì profile đại diện |

## 23. Checklist trước khi kết luận

- [ ] Experiment ID, attempt và target được xác định duy nhất.
- [ ] State machine và transition owner được xác định.
- [ ] Môi trường, version, quota và dữ liệu đã được kiểm tra.
- [ ] Warm-up có gate thay vì chỉ dựa vào thời gian.
- [ ] Baseline window, workload và sample count được ghi.
- [ ] Baseline gate đạt trước khi arm fault.
- [ ] Fault plan có scope, intensity, duration, lease và stop condition.
- [ ] Fault target và trạng thái active được xác minh.
- [ ] Telemetry đầy đủ trước, trong và sau fault.
- [ ] Fault removal được xác nhận trước recovery measurement.
- [ ] Recovery gate bao gồm SLI, backlog, dependency, resource và data.
- [ ] Steady state được duy trì qua cửa sổ hậu kiểm.
- [ ] RTO/RPO được tính theo mốc và watermark rõ ràng.
- [ ] Timeout, cancel và runner failure có quy trình an toàn.
- [ ] Evidence được lưu trước cleanup và có thể truy xuất theo experiment ID.
- [ ] Product outcome, experiment validity và orchestration outcome được báo cáo riêng.

Điều phối baseline, fault, observability và recovery biến một chuỗi thao tác kiểm thử thành một thí nghiệm có thể giải thích và tái lập. Baseline phải đạt trước khi gây lỗi; fault phải được xác minh tại đúng target; việc gỡ fault phải được xác nhận trước khi đo recovery; và steady state cần được chứng minh bằng SLI, backlog, tài nguyên cùng tính toàn vẹn dữ liệu. Khi mỗi giai đoạn có gate, timeout, operation ID và evidence riêng, CI có thể chạy reliability test lặp lại, phát hiện lỗi điều phối và cung cấp kết quả đáng tin cậy về khả năng phục hồi.
