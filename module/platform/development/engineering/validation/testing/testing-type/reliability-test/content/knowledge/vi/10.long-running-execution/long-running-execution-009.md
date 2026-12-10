# Đánh giá khả năng trở về baseline sau khi giảm tải

## Mục tiêu

Một hệ thống có thể chịu được đợt tải cao nhưng vẫn chưa phục hồi đúng sau khi tải giảm. CPU có thể hạ xuống nhưng queue vẫn còn backlog; latency của request mới có thể bình thường trong khi task cũ tiếp tục chờ; số connection đang hoạt động giảm nhưng pool vẫn giữ kết nối lỗi; autoscaler có thể scale-in quá sớm hoặc giữ capacity dư thừa quá lâu. Vì vậy, đánh giá độ tin cậy cần kiểm tra cả phản ứng khi tải tăng và khả năng trở về trạng thái vận hành ổn định sau khi giảm tải.

Baseline là trạng thái tham chiếu được đo dưới điều kiện workload, cấu hình và môi trường đã xác định. Khi tải giảm, mục tiêu không phải ép mọi metric quay về đúng một con số tuyệt đối. Nhóm cần xác minh các chỉ số trở lại dải kỳ vọng tương ứng với mức tải mới, không còn tác động tồn dư ngoài kế hoạch và hệ thống có thể tiếp tục phục vụ mà không mang theo backlog, tài nguyên bị giữ hoặc suy giảm tiềm ẩn.

Bài học này thuộc chương **Chạy dài hạn** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách xây dựng baseline có thể so sánh, thiết kế giai đoạn giảm tải, đo thời gian ổn định, nhận diện overshoot và hysteresis, kiểm tra queue/resource cleanup, đánh giá autoscaling và đặt tiêu chí đạt/rớt. Mục tiêu là chứng minh hệ thống phục hồi có kiểm soát sau peak load hoặc stress phase và sẵn sàng cho chu kỳ vận hành tiếp theo.

## 1. Baseline là gì và cần so sánh với trạng thái nào?

Baseline là tập giá trị tham chiếu mô tả hành vi hệ thống trong một điều kiện xác định. Nó có thể gồm latency, throughput, error ratio, CPU, memory, connection pool, queue age, số worker, replication lag và các SLI nghiệp vụ.

Baseline không phải một con số cố định dùng cho mọi mức tải. CPU ở mức 15% khi nhận 50 request/giây không thể so trực tiếp với CPU ở mức 40% khi nhận 200 request/giây. Khi đánh giá khả năng trở về baseline sau khi giảm tải, phải so sánh các cửa sổ có điều kiện tương đương hoặc chuẩn hóa theo workload.

### Phân biệt ba mốc tham chiếu

| Mốc | Ý nghĩa | Dùng để |
|---|---|---|
| Pre-load baseline | Trạng thái ổn định trước khi tăng tải | Ghi nhận điều kiện ban đầu |
| Peak/stress state | Trạng thái trong giai đoạn tải cao | Đo saturation, queueing và tác động tải |
| Post-reduction target | Dải trạng thái mong đợi sau khi giảm tải về mức mục tiêu | Đánh giá khả năng phục hồi |

Nếu tải sau khi giảm thấp hơn tải baseline, một số metric hợp lý sẽ thấp hơn baseline, chẳng hạn throughput và CPU. Nếu tải trở về cùng profile ban đầu, có thể so sánh trực tiếp hơn. Nếu tải được giảm về zero, mục tiêu là idle state đã định nghĩa, không phải trạng thái phục vụ traffic bình thường.

### Baseline cần có ngữ cảnh

Mỗi baseline nên đi kèm:
- Mức request rate, concurrency và request mix.
- Kích thước payload và phân bố chi phí operation.
- Số tenant, key cardinality và mức skew.
- Build, cấu hình, topology và resource limits.
- Cache state, connection pool state và dữ liệu.
- Dependency health và tải nền.
- Thời gian đo, warm-up và cửa sổ ổn định.
- Phiên bản metric query, histogram và cách tổng hợp.

Nếu một trong các yếu tố quan trọng thay đổi, ghi rõ thay đổi đó trước khi kết luận hệ thống đã hoặc chưa trở về baseline.

## 2. Vì sao phải kiểm tra sau khi giảm tải?

Tải cao có thể để lại tác động tồn dư sau khi nguồn tải đã giảm. Những tác động này không nhất thiết xuất hiện trên một dashboard tổng hợp.

Ví dụ:
- Request mới có latency bình thường nhưng queue vẫn chứa task từ peak.
- CPU giảm nhưng garbage collection vẫn hoạt động dày do allocation backlog.
- Active connection giảm nhưng pending acquisition vẫn cao.
- Worker count trở về cấu hình cũ nhưng consumer chưa nhận lại đủ partition.
- Autoscaler đã scale-in trong khi backlog chưa được drain.
- Cache giữ dữ liệu tạm làm memory không giảm như kỳ vọng.
- Circuit breaker vừa đóng và retry burst lại làm dependency quá tải.
- Disk usage tiếp tục cao do file tạm hoặc dump chưa được dọn.
- Một số instance đã phục hồi, một số instance khác vẫn ở trạng thái degraded.

Đánh giá post-load recovery giúp phát hiện các vấn đề về resource lifecycle, queue management, autoscaling, cache, retry và trạng thái phụ thuộc mà phép đo trong peak phase có thể bỏ sót.

## 3. Thiết kế các giai đoạn của bài thử

Một bài thử có thể chia thành các giai đoạn sau:

~~~text
Chuẩn bị môi trường và ghi baseline
              |
              v
Warm-up tới trạng thái ổn định
              |
              v
Tải nền / baseline window
              |
              v
Tăng tải hoặc stress phase
              |
              v
Giữ peak load đủ lâu
              |
              v
Giảm tải về mức mục tiêu
              |
              v
Quan sát settling, backlog và resource release
              |
              v
Xác minh SLI, dependency và dữ liệu
              |
              v
Kết thúc, cleanup và báo cáo
~~~

Mỗi giai đoạn cần có timestamp, workload profile và điều kiện chuyển tiếp. Không dùng một khoảng thời gian cố định cho mọi hệ thống. Thời gian giữ peak cần đủ để kích hoạt trạng thái cần kiểm tra; thời gian quan sát sau giảm tải cần đủ để queue drain, cache/GC ổn định và autoscaler hoàn tất hành vi theo thiết kế.

### Ghi marker theo phase

Dùng Run ID hoặc Experiment ID để đánh dấu:
- Baseline start/end.
- Peak start/end.
- Load reduction start/end.
- Queue drain start/end.
- Recovery candidate time.
- Stable recovery time.
- Cleanup completion.

Marker giúp đặt các metric lên cùng timeline và tránh nhầm thời điểm phát lệnh giảm tải với thời điểm hệ thống thực sự nhận được mức tải thấp hơn.

## 4. Xác định workload mục tiêu sau khi giảm tải

Trước khi chạy, cần mô tả tải mục tiêu sau reduction. Không thể đánh giá “trở về baseline” nếu không biết traffic cần quay về mức nào.

Workload target nên xác định:
- Arrival rate hoặc số request/giây.
- Concurrency mục tiêu.
- Request mix và tỷ lệ operation đắt.
- Payload size và dữ liệu truy cập.
- Tỷ lệ success, timeout, retry và cancellation dự kiến.
- Số worker/consumer và lịch task nền.
- Traffic nền từ hệ thống khác.
- Tải dependency dùng chung.

Nếu workload generator giảm traffic nhưng producer khác vẫn hoạt động, tải thực tế có thể không về target. Cần đo arrival rate ở ingress hoặc tại service, không chỉ dựa vào cấu hình generator.

### Giữ tính so sánh

Tốt nhất là giữ cùng request mix và dữ liệu giữa baseline ban đầu và post-reduction window. Nếu không thể, có thể:
- Chuẩn hóa latency/resource theo throughput hoặc operation class.
- So sánh từng route hoặc workload class riêng.
- Dùng một control run có cùng profile.
- Ghi rõ yếu tố không thể giữ cố định.

Không so sánh p99 của hai cửa sổ có request mix khác nhau mà không phân tầng. Một tỷ lệ nhỏ request nặng có thể làm percentile thay đổi đáng kể dù service không có regression.

## 5. Chọn metric để đánh giá khả năng trở về baseline

Không có một metric duy nhất đại diện cho recovery. Cần theo dõi kết quả người dùng, tải, tài nguyên và trạng thái nền.

| Nhóm | Metric gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Traffic | Arrival rate, throughput, concurrency | Tải thực tế đã giảm về mức mục tiêu chưa? |
| Latency | p50, p95, p99, timeout duration | Request có trở lại dải latency kỳ vọng không? |
| Reliability | Success ratio, error ratio, retry rate | Chất lượng phục vụ có phục hồi không? |
| Compute | CPU, memory, RSS, GC pause, thread count | Tài nguyên có giải phóng và ổn định không? |
| Connection | Active/idle/pending, hold time | Kết nối có được trả và pool có capacity không? |
| Queue | Depth, oldest age, enqueue/dequeue rate | Công việc tồn đọng có được xử lý không? |
| Dependency | Latency, error, saturation, replication lag | Downstream đã phục hồi và bắt kịp chưa? |
| Autoscaling | Desired/running/ready replicas | Capacity có trở về topology mong muốn không? |
| Storage | Disk, inode, temp files, object count | Tài nguyên tạm có được dọn không? |
| Business | Journey success, unresolved transactions | Tác dụng nghiệp vụ có được hoàn tất và đối soát không? |

### Đo metric ở nhiều cấp

- Toàn service để đánh giá SLI tổng.
- Theo instance để phát hiện một số node chưa phục hồi.
- Theo route/operation để tránh metric tổng che khuất lỗi.
- Theo tenant hoặc class nếu fairness quan trọng.
- Theo dependency để xác định bottleneck còn tồn tại.

Nếu chỉ xem trung bình toàn cụm, một instance có memory leak hoặc queue backlog riêng có thể bị các instance khác che đi.

## 6. Xác định dải baseline thay vì một điểm tuyệt đối

Metric vận hành luôn có nhiễu. CPU, latency và queue có thể dao động theo thời điểm, scheduler, cache và traffic nền. Do đó, nên xác định dải tham chiếu từ nhiều cửa sổ ổn định thay vì một snapshot.

Một cách đơn giản là tính median và các percentile của metric trong baseline window. Với metric gần ổn định, có thể dùng median cùng khoảng phân vị; với metric có mùa vụ hoặc xu hướng, cần phân tích theo khung thời gian tương ứng.

Ví dụ:
- p95 latency có dải tham chiếu 180–240 ms.
- Active database connections thường nằm trong 12–20.
- Queue oldest age thường dưới 2 giây.
- CPU dao động 25–38% ở workload mục tiêu.

Các dải trên chỉ là ví dụ. Ngưỡng thực tế phải dựa trên dữ liệu của hệ thống và SLO. Không dùng một biên độ phần trăm chung cho mọi metric.

### Dùng nhiều baseline window

Có thể lấy nhiều cửa sổ ổn định ở các thời điểm khác nhau để hiểu biến động bình thường. Nếu baseline thay đổi theo giờ trong ngày, ngày trong tuần hoặc chu kỳ batch, cần chọn cửa sổ so sánh phù hợp.

Ghi:
- Số cửa sổ và thời lượng.
- Median, percentile và độ phân tán.
- Mức tải và topology trong từng cửa sổ.
- Metric nào có xu hướng hoặc mùa vụ.
- Ngưỡng đánh giá và lý do chọn.

## 7. Đo thời gian trở về baseline và thời gian ổn định

Thời điểm workload giảm không phải thời điểm recovery hoàn tất. Hệ thống cần thời gian giải phóng tài nguyên, xử lý backlog và ổn định các metric.

Có thể định nghĩa:

- **Load reduction time:** thời điểm tải thực tế bắt đầu giảm.
- **Recovery start:** thời điểm metric bắt đầu tiến về dải mục tiêu.
- **Baseline re-entry time:** thời điểm metric quan trọng trở lại dải tham chiếu.
- **Stable recovery time:** thời điểm các metric bắt buộc ở trong dải mục tiêu liên tục đủ lâu.
- **Backlog clearance time:** thời điểm backlog thuộc peak phase được xử lý xong hoặc về ngưỡng chấp nhận.

### Công thức thời gian phục hồi

Nếu \(t_r\) là thời điểm bắt đầu giảm tải và \(t_s\) là thời điểm hệ thống đạt điều kiện ổn định:

\[
T_{\mathrm{recovery}} = t_s - t_r
\]

Cần định nghĩa rõ \(t_s\). Ví dụ, tất cả SLI và resource metric bắt buộc nằm trong dải mục tiêu liên tục 10 phút, không có backlog quá hạn và không còn retry burst.

Không nên chọn một metric đơn lẻ như CPU làm điều kiện recovery nếu người dùng vẫn thấy timeout hoặc task chưa hoàn tất.

### Settling window

Settling window là khoảng thời gian hệ thống phải duy trì trạng thái đạt trước khi được công nhận ổn định. Độ dài window tùy chu kỳ xử lý, tần suất metric và thời gian trễ của dependency. Window quá ngắn có thể chấp nhận một trạng thái chỉ vừa chạm ngưỡng; window quá dài làm recovery time bị đánh giá chậm không cần thiết.

## 8. Phân tích overshoot, undershoot và dao động

Sau khi giảm tải, metric có thể vượt qua mức mục tiêu rồi mới ổn định.

- **Overshoot:** metric đi quá xa theo hướng bất lợi, ví dụ queue depth tiếp tục tăng dù arrival rate đã giảm.
- **Undershoot:** hệ thống giảm capacity hoặc throughput thấp hơn mức cần thiết, ví dụ autoscaler scale-in quá mạnh.
- **Oscillation:** metric dao động qua lại quanh ngưỡng, ví dụ autoscaler scale-out/scale-in liên tục.
- **Flapping:** trạng thái readiness, circuit breaker hoặc replica thay đổi liên tục giữa hai trạng thái.

### Ví dụ

Sau peak load, arrival rate giảm về 100 request/giây. Autoscaler bắt đầu scale-in trước khi queue được drain. Số worker giảm, completion rate thấp hơn enqueue rate và oldest message age tiếp tục tăng. CPU giảm nhưng thời gian hoàn tất task xấu đi. Nếu chỉ xem CPU, nhóm có thể kết luận hệ thống đã phục hồi trong khi backlog vẫn đang tích lũy.

### Cần xem cả độ lớn và thời gian

Đánh giá recovery nên ghi:
- Độ lệch lớn nhất khỏi dải baseline.
- Thời gian metric nằm ngoài dải.
- Số lần vượt ngưỡng.
- Số lần đổi trạng thái.
- Mức độ ảnh hưởng tới SLI.
- Tốc độ quay lại dải tham chiếu.

Một spike ngắn có thể được chấp nhận nếu không ảnh hưởng SLO; một mức lệch nhỏ kéo dài có thể nghiêm trọng hơn.

## 9. Kiểm tra backlog và queue sau khi giảm tải

Queue là một trong những nguồn gây sai lệch phổ biến nhất trong đánh giá recovery. Khi producer giảm tốc, queue depth có thể giảm chậm hoặc tiếp tục tăng nếu consumer còn suy giảm.

Theo dõi:
- Queue depth.
- Oldest message age.
- Enqueue rate và completion rate.
- In-flight message.
- Retry và redelivery.
- Dead-letter queue.
- Consumer lag và partition assignment.
- Task deadline và số task hết hạn.

### Điều kiện drain

Nếu completion rate lớn hơn enqueue rate, backlog có thể giảm. Tuy nhiên, queue depth về zero không phải lúc nào cũng cần thiết vì hệ thống có thể nhận traffic nền liên tục.

Có thể đặt tiêu chí:
- Backlog thuộc peak phase đã được xử lý.
- Oldest age trở lại ngưỡng SLO.
- Completion rate ổn định.
- Không có message chưa ACK hoặc dead-letter chưa phân loại.
- Task quá hạn được xử lý theo chính sách.
- Không có duplicate side effect.

### Không drain bằng cách tăng worker vô hạn

Tăng concurrency quá nhanh có thể chuyển backlog thành overload của database hoặc API downstream. Drain theo từng bước, theo dõi latency và saturation ở dependency, đồng thời giữ giới hạn concurrency. Nếu queue có partition, kiểm tra skew; một partition bị kẹt có thể không thể hiện qua depth tổng.

## 10. Kiểm tra resource release sau peak load

Tải cao có thể làm các pool và runtime tăng tài nguyên để đáp ứng. Sau khi tải giảm, một số tài nguyên được giữ lại để tái sử dụng; một số khác cần được giải phóng.

### Memory và garbage collection

Theo dõi:
- Heap used sau GC.
- Retained object và object count theo class.
- RSS/native memory.
- Allocation rate và promotion rate.
- GC frequency và pause duration.
- Cache size và eviction.
- Buffer pool in-use/idle.

Không yêu cầu RSS hoặc heap committed phải trở về đúng giá trị ban đầu. Runtime có thể giữ vùng nhớ đã cấp phát để tái sử dụng. Cần xác minh retained memory không tiếp tục tăng theo chu kỳ, cache nằm trong giới hạn và memory headroom đủ cho workload mục tiêu.

### Connection và thread

- Active connection giảm về dải dự kiến.
- Pending acquisition không còn tăng kéo dài.
- Connection hold time trở lại bình thường.
- Idle pool nằm trong cấu hình.
- Thread count đạt plateau.
- Không còn thread hoặc task bị kẹt.
- Executor và worker không tăng không kiểm soát.

Pool giữ một số kết nối idle có thể là hành vi đúng. Dấu hiệu cần điều tra là active connection không có owner, connection age bất thường, pending waiter hoặc thread giữ resource sau khi task kết thúc.

### File, socket và temporary resource

Kiểm tra file descriptor, socket, temporary file, dump, volume và buffer. Các tài nguyên thử chỉ được xóa theo inventory và sau khi đã giữ bằng chứng cần thiết. Không xóa file hoặc volume dùng chung chỉ để đưa metric về baseline.

## 11. Kiểm tra autoscaling và capacity sau giảm tải

Autoscaler thường dùng CPU, request rate, queue hoặc custom metric để quyết định scale. Sau khi tải giảm, controller có thể scale-in theo cooldown hoặc stabilization window.

Cần xác minh:
- Desired replica count có tiến về mức mục tiêu không?
- Running và Ready replica có hội tụ không?
- Scale-in có chờ backlog hoặc in-flight task giảm không?
- Có minimum replica hoặc reserved capacity không?
- Scale-in có làm mất worker đang xử lý task không?
- Có dao động scale-out/scale-in liên tục không?
- Node drain và pod termination có hoàn tất đúng không?

### Scale-in an toàn

Scale-in nên xét khả năng drain:
1. Ngừng phân công task mới cho worker sắp loại.
2. Chờ task đang chạy hoàn tất hoặc chuyển giao an toàn.
3. Xác minh message ACK hoặc trạng thái task.
4. Đưa instance khỏi endpoint routing.
5. Kết thúc process sau graceful timeout.
6. Cập nhật capacity và theo dõi SLI.

Nếu autoscaler chỉ dựa trên CPU, nó có thể scale-in trong khi queue backlog vẫn cao nhưng CPU thấp do consumer bị block. Cần chọn metric phản ánh công việc còn tồn đọng.

## 12. Phân biệt phục hồi tài nguyên với phục hồi dịch vụ

Một hệ thống có thể có CPU và memory trở về dải tham chiếu nhưng vẫn chưa phục hồi về mặt nghiệp vụ.

Ví dụ:
- CPU bình thường nhưng payment transaction còn trạng thái unresolved.
- Queue depth giảm nhưng task đã quá deadline.
- Connection pool ổn định nhưng circuit breaker vẫn open.
- Readiness thành công nhưng replica chưa đồng bộ dữ liệu.
- Throughput bình thường nhưng tỷ lệ duplicate tăng.
- Error ratio giảm do traffic bị từ chối nhiều hơn, không phải do service xử lý tốt hơn.

Vì vậy, cần kiểm tra cả:
- Technical metrics.
- Request/operation SLI.
- Background task completion.
- Data consistency và reconciliation.
- Dependency health.
- User journey success.
- Alert và telemetry freshness.

Không kết luận recovery chỉ từ một dashboard tài nguyên.

## 13. Thiết kế kịch bản đánh giá post-load recovery

Một kịch bản cần nêu rõ tải trước, tải peak, tải sau reduction, điều kiện ổn định và stop condition.

### Kịch bản mẫu

**ID:** LONG-RUN-RECOVERY-01

**Mục tiêu:** xác minh service trở lại dải vận hành bình thường sau khi giảm tải từ peak về workload nền.

**Tiền điều kiện:**
- Baseline được đo với workload và topology xác định.
- Có dashboard cho latency, success ratio, resource, pool và queue.
- Có marker cho load phase và reduction phase.
- Workload generator có thể thay đổi rate theo lịch.
- Stop condition và cleanup đã được định nghĩa.

**Thực hiện:**
1. Khởi động service và hoàn tất warm-up.
2. Chạy workload baseline trong cửa sổ ổn định.
3. Tăng tải theo các bước đã định tới peak target.
4. Giữ peak đủ lâu để tạo áp lực lên resource và queue.
5. Giảm arrival rate về target baseline, giữ request mix tương đương.
6. Theo dõi latency, error ratio, in-flight, pool, queue, memory và autoscaling.
7. Chờ backlog drain và resource release theo deadline.
8. Đánh dấu stable recovery khi các điều kiện bắt buộc nằm trong dải mục tiêu liên tục đủ lâu.
9. Chạy một chu kỳ tải mục tiêu ngắn để xác minh capacity đã sẵn sàng.
10. Đối soát task/giao dịch, gỡ fault và cleanup.

**Tiêu chí đạt:**
- Traffic thực tế đạt target sau reduction.
- Success ratio và latency trở lại SLO.
- Resource metric đạt dải tham chiếu hoặc desired range tương ứng.
- Queue age và backlog về ngưỡng chấp nhận.
- Không có active resource không rõ owner hoặc leak tăng theo chu kỳ.
- Autoscaler hội tụ và giữ đủ Ready capacity.
- Không có retry storm, duplicate transaction hoặc unresolved task.
- Trạng thái ổn định duy trì hết settling window.

## 14. Đặt tiêu chí đạt/rớt có thể đo được

Tiêu chí nên kết hợp giới hạn tuyệt đối, dải baseline và thời gian.

| Nhóm | Tiêu chí mẫu | Bằng chứng |
|---|---|---|
| Workload | Arrival rate và request mix đạt target | Generator và ingress metrics |
| Latency | p95/p99 nằm trong dải hoặc SLO | Histogram/query version |
| Reliability | Success ratio và timeout ratio đạt mục tiêu | SLI dashboard |
| Queue | Oldest age và backlog nằm trong giới hạn | Queue/consumer metrics |
| Memory | Heap sau GC ổn định, retained memory không tăng theo chu kỳ | Heap metrics/profile |
| Connection | Active/pending/hold time về dải mong muốn | Pool metrics |
| Compute | CPU, thread và replica ổn định | Runtime/orchestrator metrics |
| Dependency | Error, latency và replication lag đạt ngưỡng | Dependency telemetry |
| Autoscaling | Ready capacity hội tụ, không flapping | Desired/running/ready history |
| Correctness | Không có giao dịch trùng hoặc unresolved | Reconciliation/invariant checks |
| Recovery time | Stable recovery trong deadline | Timeline và phase markers |

### Hai lớp ngưỡng

- **Hard limit:** ngưỡng không được vượt, ví dụ memory hoặc queue age có thể gây mất an toàn.
- **Recovery target:** dải mục tiêu cần đạt sau reduction, ví dụ p99 và active connections.

Một metric có thể vượt baseline trong thời gian ngắn nhưng vẫn nằm trong hard limit. Báo cáo cần phân biệt vi phạm SLO, vi phạm hard limit và recovery chậm.

### Không chọn ngưỡng sau khi đã xem kết quả

Đặt target và settling window trước khi chạy để tránh điều chỉnh tiêu chí nhằm biến một run thất bại thành đạt. Nếu cần thay đổi tiêu chí, ghi lý do, version và chạy lại hoặc phân tích riêng.

## 15. Điều kiện dừng và xử lý khi recovery không đạt

Dừng hoặc giảm tải khi:
- CPU, memory, disk, connection hoặc queue chạm ngưỡng an toàn.
- Error ratio hoặc latency vượt stop condition.
- Dependency có dấu hiệu quá tải kéo dài.
- Restart storm hoặc autoscaling flapping xuất hiện.
- Dữ liệu hoặc transaction có trạng thái không rõ.
- Telemetry mất đến mức không thể đánh giá.
- Workload generator không giảm tải theo lịch.
- Cleanup hoặc kill switch không hoạt động.

Nếu recovery không đạt:
1. Giữ lại timeline và metric cần thiết.
2. Xác định metric nào không trở về dải mục tiêu.
3. Kiểm tra tải thực tế đã giảm đúng chưa.
4. Phân biệt backlog, resource leak, dependency bottleneck và autoscaling delay.
5. Kiểm tra các task/giao dịch chưa hoàn tất.
6. Ghi rõ trạng thái chưa phục hồi và mức ảnh hưởng.
7. Chỉ thực hiện cleanup hoặc restart theo runbook đã định.
8. Không tuyên bố recovery chỉ vì một số metric đã giảm.

## 16. Ví dụ phân tích: CPU đã giảm nhưng queue chưa phục hồi

Một service xử lý đơn nhận 300 task/giây trong peak phase. Sau 20 phút, producer giảm về 60 task/giây, tương đương baseline. CPU giảm từ 85% xuống 35%, nhưng oldest message age vẫn tăng.

Metric cho thấy:
- Enqueue rate: 60 task/giây.
- Completion rate: 45 task/giây.
- Queue depth tiếp tục tăng.
- Một partition có consumer lag cao.
- Database latency vẫn cao hơn baseline.
- Autoscaler đã giảm số worker vì CPU thấp.

Phân tích:
- CPU giảm không chứng minh service đã phục hồi.
- Completion rate thấp hơn enqueue rate nên backlog không thể drain.
- Một partition bị skew hoặc consumer chưa được phân bổ đúng.
- Scale-in dựa trên CPU làm giảm capacity trong khi công việc còn tồn đọng.
- Database latency có thể đang giới hạn completion rate.

Hành động xác minh:
1. Kiểm tra partition assignment và consumer health.
2. Kiểm tra database pool wait và query latency.
3. Xác minh autoscaler metric và scale-in stabilization.
4. Khôi phục worker theo capacity an toàn nếu runbook cho phép.
5. Theo dõi completion rate phải cao hơn enqueue rate trong thời gian drain.
6. Đối soát task đã xử lý, retry và dead-letter.
7. Chỉ đánh dấu stable recovery khi queue age và SLI trở lại ngưỡng.

Ví dụ cho thấy trạng thái phục hồi phải được đánh giá theo cả tải, capacity, backlog và kết quả nghiệp vụ.

## 17. Những sai lầm thường gặp

**So sánh với một snapshot duy nhất.** Metric có nhiễu và baseline thay đổi theo thời điểm. Dùng nhiều cửa sổ ổn định và dải tham chiếu.

**Coi tải giảm là recovery hoàn tất.** Queue, retry, connection và resource có thể còn tồn dư. Đo tới stable recovery.

**Dùng CPU làm tiêu chí duy nhất.** CPU thấp có thể do worker bị block hoặc scale-in. Đo throughput, queue age và SLI.

**Ép mọi metric về đúng giá trị cũ.** Cache, pool và traffic nền có thể khác hợp lệ. Dùng desired range và điều kiện tương đương.

**Không giữ request mix.** Latency có thể thay đổi do workload khác. Phân tầng theo route hoặc operation class.

**Không có settling window.** Metric chỉ vừa chạm ngưỡng rồi lại xấu đi. Yêu cầu trạng thái đạt liên tục đủ lâu.

**Scale-in trước khi drain.** Capacity giảm làm backlog tồn tại lâu hơn. Kết hợp autoscaling với queue và in-flight signals.

**Tăng worker không giới hạn để drain queue.** Có thể quá tải dependency. Drain theo bước và giữ concurrency cap.

**Bỏ qua resource retained hợp lệ.** RSS hoặc pool size không giảm về zero không tự động là leak. Kiểm tra resource in-use, retained objects và configured bounds.

**Bỏ qua giao dịch chưa rõ.** Response timeout không chứng minh thao tác chưa commit. Đối soát trước retry hoặc cleanup.

**Thay đổi ngưỡng sau khi xem kết quả.** Làm mất khả năng đánh giá khách quan. Định nghĩa acceptance criteria trước run.

**Không lưu timeline.** Không thể tính recovery time hoặc xác định bước nào làm chậm quá trình. Gắn marker cho từng phase.

## 18. Checklist đánh giá trở về baseline sau khi giảm tải

- [ ] Baseline được đo trong cửa sổ ổn định và có workload context.
- [ ] Post-reduction target được định nghĩa rõ.
- [ ] Request rate, concurrency và request mix được xác minh tại ingress.
- [ ] Build, config, topology và dependency conditions được ghi lại.
- [ ] Có marker cho baseline, peak, reduction, drain và recovery.
- [ ] Metric được theo dõi ở cấp service, instance, route và dependency.
- [ ] Latency, success ratio, retry và timeout trở lại SLO.
- [ ] Queue depth, oldest age, consumer lag và dead-letter được kiểm tra.
- [ ] Heap sau GC, RSS/native memory và cache được đánh giá đúng.
- [ ] Active/idle/pending connection và thread count nằm trong dải mong muốn.
- [ ] File descriptor, socket và temporary resource được kiểm tra.
- [ ] Autoscaler hội tụ, không scale-in quá sớm hoặc flapping.
- [ ] Dependency và replication lag đã phục hồi.
- [ ] Task và transaction chưa rõ được đối soát.
- [ ] Recovery time và settling window được tính theo định nghĩa trước run.
- [ ] Overshoot, undershoot và dao động được ghi nhận.
- [ ] Stop condition và cleanup có thể thực thi.
- [ ] Kết luận phân biệt baseline re-entry với stable recovery.
- [ ] Bằng chứng được gắn với Experiment ID, Run ID và config/build version.

Đánh giá khả năng trở về baseline sau khi giảm tải chứng minh hệ thống có thể kết thúc một giai đoạn tải cao mà không để lại backlog, tài nguyên bị giữ hoặc suy giảm tiềm ẩn. Khi baseline được xác định theo điều kiện tương đương, recovery được đo qua nhiều lớp metric và trạng thái ổn định được duy trì đủ lâu, nhóm có thể xác nhận dịch vụ đã sẵn sàng cho chu kỳ tải tiếp theo bằng bằng chứng có thể truy nguyên.
