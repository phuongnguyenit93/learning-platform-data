# Xử lý tài nguyên ngắn hạn và thay đổi số bản sao tự động

Trong DEVOPS_ALERTING_STRATEGY, nền tảng cần hấp thụ những đợt tải tăng trong thời gian ngắn, xử lý workload có vòng đời ngắn và tự điều chỉnh số bản sao khi năng lực hiện tại không còn phù hợp. Autoscaling giúp phân bổ tài nguyên theo nhu cầu, nhưng một thay đổi replica không tự động đồng nghĩa dịch vụ đã khỏe hơn. Nếu tăng bản sao khi database, broker hoặc quota bên ngoài đã bão hòa, hệ thống có thể tạo thêm tải và làm sự cố nghiêm trọng hơn. Nếu giảm bản sao quá sớm, dịch vụ có thể mất dự phòng ngay trước đợt tải tiếp theo.

Bài học này trình bày cách nhận diện áp lực tài nguyên ngắn hạn, chọn tín hiệu để tự động mở rộng hoặc thu hẹp, giới hạn hành vi của autoscaler và xây dựng cảnh báo giúp người trực hiểu được quyết định của nền tảng. Mục tiêu là đáp ứng tải mà vẫn giữ SLO, bảo vệ dependency và kiểm soát chi phí.

## 1. Hiểu đúng tài nguyên và tải ngắn hạn

Tải ngắn hạn là nhu cầu tăng hoặc giảm trong một khoảng thời gian hữu hạn: chiến dịch gửi thông báo, đợt đăng nhập đầu giờ, batch chạy theo lịch, consumer phải xử lý backlog hoặc một sự kiện khiến lưu lượng tăng đột ngột. Workload ngắn hạn cũng có thể tạo tài nguyên tạm thời, chẳng hạn Job, Pod xử lý batch, file trong vùng lưu trữ tạm, kết nối hoặc hàng đợi được tạo ra trong một phiên xử lý.

Trước khi chọn cách xử lý, phân loại tín hiệu theo loại tài nguyên:

| Nhóm tài nguyên | Tín hiệu thường gặp | Điều cần xác minh |
|---|---|---|
| CPU | Mức sử dụng cao, throttling, thời gian xử lý tăng | Tải có thể phân tán qua nhiều replica hay bị giới hạn bởi một luồng, lock hoặc shard? |
| Bộ nhớ | Working set tăng, OOM kill, áp lực memory trên node | Đây là tải hợp lệ, cache tăng, memory leak hay giới hạn container quá thấp? |
| Lưu trữ tạm | Ephemeral storage, emptyDir, log hoặc file tạm tăng | Thành phần nào tạo dữ liệu, có thể dọn an toàn và giới hạn dung lượng ở đâu? |
| Mạng và I/O | Băng thông, packet, disk latency hoặc throughput đạt giới hạn | Nút thắt nằm ở node, volume, network hay dịch vụ phụ thuộc? |
| Kết nối và concurrency | Connection pool, thread pool, request đang chạy hoặc số consumer tăng | Thêm replica có làm tăng áp lực lên database và downstream không? |
| Hàng đợi | Queue depth, tuổi message, backlog hoặc thời gian chờ tăng | Consumer thiếu năng lực hay đang bị dependency chặn? |
| Năng lực nền tảng | Pod Pending, node thiếu CPU/bộ nhớ, quota hoặc IP cạn | Autoscaler workload có thể tạo Pod, và cluster có thể cấp node tương ứng không? |

Phân biệt ba tình huống thường bị nhầm:

- **Burst hợp lệ:** tải tăng trong thời gian ngắn, ứng dụng vẫn xử lý đúng và dependency còn khả năng nhận tải. Scale out hoặc dùng capacity dự phòng có thể phù hợp.
- **Sự cố hoặc lãng phí tài nguyên:** memory leak, retry storm, truy vấn kém hiệu quả, vòng lặp lỗi hoặc log tăng bất thường. Tăng replica có thể nhân bản vấn đề.
- **Thiếu năng lực nền tảng:** autoscaler đã yêu cầu thêm Pod nhưng scheduler không thể đặt Pod lên node. Cần xem xét capacity node, quota, affinity, topology và giới hạn của cluster.

Không suy ra cần scale chỉ từ một đỉnh CPU hoặc một lần cảnh báo. Đối chiếu tải đầu vào, thông lượng, độ trễ, tỷ lệ lỗi, backlog và trạng thái dependency để xác định nhu cầu là thật và có thể mở rộng.

## 2. Xây tín hiệu autoscaling từ sức khỏe dịch vụ

Autoscaling nên dựa trên tín hiệu gần với nhu cầu xử lý. CPU hoặc bộ nhớ hữu ích để phát hiện bão hòa, nhưng không phải lúc nào cũng phản ánh trải nghiệm người dùng. Một API có thể chờ database lâu với CPU thấp; một worker có thể dùng ít CPU nhưng backlog tăng do concurrency bị giới hạn.

Các nhóm metric nên được quan sát cùng nhau:

| Nhóm metric | Ví dụ | Vai trò |
|---|---|---|
| SLI/SLO | Tỷ lệ request thành công, p95/p99 latency, availability, error-budget burn | Xác định tác động thực tế và mức ưu tiên. |
| Nhu cầu | Request/second, message/second, queue depth, tuổi message, số tác vụ đang chờ | Cho biết lượng công việc cần xử lý. |
| Năng lực replica | CPU, memory, throttling, concurrency, throughput trên mỗi replica | Cho biết replica hiện tại còn bao nhiêu headroom. |
| Trạng thái scale | Desired/current/ready replicas, số lần scale, thời gian Pod Pending, thời gian khởi động | Cho biết autoscaler có thực hiện được quyết định hay không. |
| Dependency | Database connections, query latency, broker throughput, cache hit ratio, API quota | Giới hạn an toàn của việc tăng tải. |
| Tài nguyên tạm | Ephemeral storage, dung lượng log, file tạm, số Job/Pod hoàn tất chưa dọn | Phát hiện tích tụ ngoài dự kiến. |

Đối với mỗi tín hiệu, định nghĩa rõ đơn vị, nhãn, cửa sổ đo, nguồn dữ liệu, độ trễ thu thập và hành vi khi thiếu metric. Không tạo nhãn có cardinality cao từ user ID, request ID hoặc giá trị tự do nếu không thực sự cần; các nhãn đó có thể làm hệ thống giám sát quá tải đúng lúc đang có sự cố.

### 2.1. Chọn metric và mục tiêu phù hợp

- Với API stateless, CPU utilization có thể là tín hiệu tốt nếu CPU là nút thắt và resources.requests.cpu phản ánh tương đối đúng nhu cầu. Kết hợp với request rate, latency và error rate.
- Với worker, queue depth hoặc tuổi message thường phản ánh nhu cầu tốt hơn CPU. Có thể dùng số message cần xử lý trên mỗi consumer hoặc thời gian dự kiến để làm rỗng queue.
- Với workload xử lý theo batch, số tác vụ đang chờ và thời hạn hoàn tất có thể phù hợp hơn số CPU trung bình.
- Với bộ nhớ, cần hiểu working set và xu hướng tăng. Bộ nhớ của tiến trình có thể không giảm ngay sau khi tải giảm do cache hoặc allocator; dùng memory làm tín hiệu scale down có thể khiến replica dao động.
- Với tài nguyên tạm, cảnh báo dung lượng tăng nhanh hoặc gần chạm ngưỡng cần liên kết tới nơi tạo file, log và dữ liệu tạm. Thêm replica không giải quyết việc mỗi replica ghi dữ liệu vô hạn lên cùng volume hoặc node.

Nếu dùng CPU utilization trong HorizontalPodAutoscaler (HPA), mục tiêu phần trăm được tính tương đối với CPU request của container. Request đặt quá thấp có thể làm utilization trông luôn cao; request quá cao có thể khiến autoscaler phản ứng chậm. Vì vậy, request cần dựa trên đo đạc và kiểm thử, không đặt tùy tiện để ép autoscaler scale theo ý muốn.

### 2.2. Phân biệt đỉnh ngắn với xu hướng kéo dài

Một đỉnh ngắn có thể được hấp thụ bằng headroom hiện có, queueing hoặc rate limiting. Một xu hướng tăng kéo dài có thể cần thêm replica. Hãy xác định:

1. Tải bắt đầu tăng từ khi nào và tăng nhanh đến mức nào?
2. Đỉnh kéo dài bao lâu so với thời gian khởi động và warm-up của replica mới?
3. SLO và backlog có tiếp tục xấu đi sau khi đỉnh qua đi không?
4. Có thể hấp thụ tải bằng queue, cache, giới hạn concurrency hoặc capacity dự phòng không?
5. Dependency còn headroom trong suốt thời gian scale không?

Dùng cửa sổ đánh giá và độ trễ phù hợp với loại tải. Cửa sổ quá ngắn có thể khiến autoscaler phản ứng với nhiễu; cửa sổ quá dài khiến năng lực đến muộn. Với tải có tính chu kỳ, lịch sử và dự báo có thể giúp chuẩn bị trước, nhưng quyết định vẫn cần giới hạn và quan sát thực tế.

## 3. Các lớp tự động điều chỉnh trong nền tảng

Mỗi autoscaler giải quyết một lớp vấn đề. Phải biết thành phần nào đang thay đổi replica, tài nguyên container hoặc số node để tránh nhiều bộ điều khiển cùng tranh quyền.

| Cơ chế | Điều chỉnh | Khi phù hợp | Giới hạn cần nhớ |
|---|---|---|---|
| HPA | Số replica của workload Kubernetes | Tải ứng dụng thay đổi và có metric CPU, memory hoặc custom metric | Không tự tạo thêm node; cần metric API hoạt động và cluster đủ capacity. |
| KEDA | Replica theo event hoặc metric bên ngoài, thường từ queue, stream hoặc hệ thống sự kiện | Workload xử lý bất đồng bộ, có thể cần scale theo backlog hoặc scale về 0 khi cấu hình hỗ trợ | Scaler, quyền truy cập nguồn metric và hành vi khi nguồn lỗi phải được kiểm thử. |
| VPA | Đề xuất hoặc điều chỉnh CPU/memory request và limit của container | Cần điều chỉnh kích thước tài nguyên cho từng Pod theo mức sử dụng | Có thể cần khởi tạo lại Pod; phải tránh để VPA và HPA đồng thời điều khiển cùng một đại lượng gây xung đột. |
| Cluster Autoscaler hoặc node autoscaler của nền tảng | Số node trong node pool | Pod Pending do thiếu tài nguyên có thể schedule | Tăng node có độ trễ và giới hạn quota; không khắc phục được mọi ràng buộc scheduling. |

Một luồng scale thường gồm hai bước: HPA hoặc KEDA tăng số Pod; nếu node hiện tại không đủ capacity, node autoscaler mới bổ sung node. Do đó, thời gian đáp ứng thực tế bao gồm thời gian phát hiện metric, quyết định scale, cấp node nếu cần, schedule Pod, tải image, khởi động ứng dụng, warm-up và readiness. Đặt ngưỡng cảnh báo dựa trên toàn bộ chuỗi này.

Không để HPA và VPA cùng thay đổi CPU request theo cách làm HPA liên tục tính lại utilization trên một mẫu số biến động. Một lựa chọn phổ biến là dùng VPA ở chế độ khuyến nghị để điều chỉnh request qua quy trình có kiểm soát, trong khi HPA scale theo custom metric hoặc metric khác đã được đánh giá. Phải kiểm tra cấu hình thực tế của phiên bản và nền tảng đang chạy.

## 4. Thiết kế chính sách thay đổi số bản sao

Một chính sách autoscaling an toàn cần có mức tối thiểu, mức tối đa, metric mục tiêu, tốc độ tăng/giảm, khoảng ổn định và điều kiện dừng. Các giá trị phải được xác định bằng load test, lịch sử tải, SLO, năng lực dependency và quota nền tảng.

### 4.1. Xác định minReplicas và maxReplicas

- **Min replicas** phải đủ duy trì mức sẵn sàng cơ bản, chịu được mất một instance hoặc một zone theo kiến trúc, và tránh cold start quá lâu. Workload cần phục vụ tức thời thường không phù hợp với mức tối thiểu bằng 0.
- **Max replicas** phải nằm trong giới hạn capacity đã kiểm thử. Tính cả CPU, bộ nhớ, IP, node, kết nối database, broker partitions, quota API và chi phí.
- **Headroom** phải tính theo tình huống mất một node hoặc zone, không chỉ dựa trên tổng capacity lý tưởng.
- **Phân bố replica** cần xét topology spread, zone và anti-affinity để tránh mọi bản sao tập trung trên cùng miền lỗi.
- **Giới hạn tăng** phải đủ đáp ứng tốc độ tải tăng nhưng không làm downstream quá tải trong một bước.

Ước lượng ban đầu có thể dựa trên tải và năng lực an toàn của một replica:

\[
N_{\text{needed}}=\left\lceil\frac{L_{\text{forecast}}}{C_{\text{safe per replica}}}\right\rceil
\]

Trong đó \(L_{\text{forecast}}\) là tải dự kiến trong khoảng thời gian cần phục vụ; \(C_{\text{safe per replica}}\) là năng lực đo được của một replica mà vẫn giữ SLO. Kết quả chỉ là điểm bắt đầu để lập kế hoạch. Phải cộng headroom, dự phòng lỗi, thời gian warm-up và giới hạn dependency; sau đó kiểm chứng bằng tải thử.

### 4.2. Ví dụ cấu hình HPA có giới hạn

Ví dụ dưới đây minh họa một API stateless có CPU là một tín hiệu tải phù hợp. Mục tiêu và giới hạn chỉ là giá trị mẫu; cần thay bằng số liệu đã kiểm thử của dịch vụ.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 3
  maxReplicas: 18
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 50
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Max
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

Trong ví dụ, HPA giữ ít nhất ba replica, không vượt quá mười tám, cho phép tăng nhanh có giới hạn và yêu cầu tải giảm ổn định trước khi thu hẹp. scaleUp vẫn bị giới hạn theo số Pod hoặc phần trăm trong từng chu kỳ; scaleDown có cửa sổ ổn định để tránh thu hẹp ngay sau một đỉnh tải. Kiểm tra hành vi chính xác trên phiên bản Kubernetes đang dùng và đối chiếu với giới hạn của node pool.

Khi có nhiều metric, HPA có thể tính khuyến nghị từ từng metric và chọn mức replica cao nhất. Điều này có nghĩa một metric phụ bị sai hoặc bị tăng bất thường có thể khiến số replica tăng mạnh; cần bảo vệ nguồn metric, đặt giới hạn maxReplicas và giám sát từng metric đầu vào.

### 4.3. Chọn chiến lược tăng và giảm

- Tăng nhanh hơn giảm thường phù hợp với dịch vụ cần đáp ứng burst, nhưng mức tăng vẫn phải nằm trong năng lực downstream.
- Dùng stabilization window cho scale down để tránh giảm replica theo một khoảng giảm tải ngắn.
- Dùng cooldown hoặc thời gian chờ phù hợp với thời gian khởi động, warm-up và thời gian tải dao động.
- Tránh đặt nhiều bộ autoscaler với chu kỳ và metric xung đột trên cùng workload.
- Không giảm replica khi Pod đang drain, rollout hoặc phục hồi sự cố nếu hành động đó làm mất thêm capacity.
- Khi queue tăng nhanh, có thể scale worker theo backlog, nhưng giới hạn concurrency và số consumer theo partition, connection pool và năng lực xử lý của dependency.

## 5. Xử lý tài nguyên tạm và workload có vòng đời ngắn

Tài nguyên tạm thường bị bỏ quên vì thời gian tồn tại ngắn. Khi số lượng Job, Pod, file tạm hoặc log tăng đột ngột, chúng có thể chiếm hết capacity dù mỗi workload riêng lẻ kết thúc bình thường.

### 5.1. Job và CronJob

- Đặt resources.requests và resources.limits phù hợp cho Job để scheduler tính đúng capacity và giới hạn mức tiêu thụ.
- Dùng activeDeadlineSeconds khi công việc có thời hạn thực thi rõ ràng; thiết kế retry và backoffLimit để lỗi không tạo vòng lặp vô hạn.
- Dùng ttlSecondsAfterFinished cho Job đã hoàn tất khi chính sách lưu giữ cho phép dọn đối tượng Kubernetes. Giữ log và kết quả cần kiểm toán ở nơi lưu trữ phù hợp trước khi đối tượng bị xóa.
- Với CronJob, chọn concurrencyPolicy phù hợp (Forbid, Replace hoặc Allow) để tránh nhiều lần chạy chồng lấn ngoài ý muốn.
- Theo dõi số Job đang chạy, Job thất bại, thời gian hoàn tất và số Pod chưa được dọn.

Ví dụ:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: compact-events
  namespace: batch
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 1800
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: compactor
          image: example.invalid/compactor:1.0
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
              ephemeral-storage: "1Gi"
            limits:
              cpu: "2"
              memory: "1Gi"
              ephemeral-storage: "2Gi"
~~~

Tên image trong ví dụ là placeholder. Cần thay bằng image đã được quản lý trong môi trường của tổ chức. TTL chỉ dọn đối tượng Job đã hoàn tất và các Pod liên quan theo cơ chế Kubernetes; không coi đó là cơ chế dọn dữ liệu trong volume hoặc hệ thống ngoài cluster.

### 5.2. Ephemeral storage, log và file tạm

- Khai báo request/limit ephemeral-storage khi workload ghi file tạm, cache trên đĩa hoặc log cục bộ.
- Đặt emptyDir.sizeLimit khi dùng emptyDir và xác định hành vi khi đạt giới hạn.
- Theo dõi dung lượng node, inode, log container và tốc độ tăng file tạm. Một node có thể bị disk pressure dù CPU và memory vẫn bình thường.
- Dọn file tạm theo tuổi, trạng thái hoàn tất và quyền sở hữu rõ ràng. Không xóa file đang được tiến trình sử dụng hoặc dữ liệu chưa được chuyển tới nơi lưu giữ bền vững.
- Đưa log cần điều tra ra hệ thống tập trung với retention rõ ràng; không dựa vào Pod ngắn hạn để lưu bằng chứng duy nhất.
- Phân biệt ephemeral storage của node với PersistentVolume. Không xóa PVC hoặc volume bền vững bằng quy trình cleanup dành cho file tạm.

Khi ephemeral storage tăng, scale thêm replica có thể làm tổng lượng file tạm tăng theo số Pod. Xử lý nguồn ghi, giới hạn dung lượng, retention và cleanup trước khi cân nhắc scale.

### 5.3. Tài nguyên kết nối và hàng đợi

Replica mới thường mở thêm kết nối tới database, cache hoặc broker. Ước tính tổng kết nối ở mức maxReplicas, cộng thêm tác vụ nền, kết nối quản trị và các dịch vụ khác. Giới hạn connection pool theo replica để tổng số kết nối không vượt ngưỡng của dependency.

Với queue, đặt giới hạn concurrency và tốc độ tiêu thụ. Khi downstream chậm, backpressure và retry có jitter giúp tránh tạo một đợt tải mới. Không để autoscaler tăng consumer vô hạn khi tuổi message tăng do một dependency đang lỗi.

## 6. Cảnh báo cho trạng thái autoscaling

Cảnh báo cần cho người trực biết khi autoscaler không đáp ứng nhu cầu, bị giới hạn hoặc đang gây dao động. Không page mỗi lần replica thay đổi bình thường; ghi nhận sự kiện scale trong dashboard hoặc event log và chỉ cảnh báo khi có tác động hoặc điều kiện bất thường kéo dài.

| Tình huống | Tín hiệu nên theo dõi | Hướng xử lý ban đầu |
|---|---|---|
| HPA chạm trần | Desired replicas bằng max replicas trong khi backlog, latency hoặc saturation còn cao | Xác minh tải hợp lệ, dependency, max đã phê duyệt và capacity node. |
| HPA không đọc được metric | Condition báo metric không khả dụng hoặc adapter lỗi | Kiểm tra metrics-server, custom metrics adapter, quyền truy cập và nguồn metric. |
| Pod mới Pending | Desired tăng nhưng current/ready không tăng; scheduler báo thiếu tài nguyên | Kiểm tra node pool, quota, affinity, topology spread, taint và resource requests. |
| Scale dao động | Replica liên tục tăng giảm, scale event dày | Xem lại metric nhiễu, cửa sổ đánh giá, stabilization và cooldown. |
| Scale down làm suy giảm SLO | Replica giảm cùng lúc latency, lỗi hoặc queue age tăng | Kiểm tra min replicas, cửa sổ scale down và metric mục tiêu. |
| Tài nguyên tạm tích tụ | Ephemeral storage, Job hoàn tất chưa dọn hoặc log tăng liên tục | Xác định nguồn tạo dữ liệu, cleanup policy và retention. |
| Downstream quá tải | Kết nối, query latency, broker hoặc quota xấu đi khi replica tăng | Dừng tăng, giới hạn concurrency và bảo vệ dependency. |

Với Kubernetes và kube-state-metrics, có thể bắt đầu từ các metric trạng thái như kube_horizontalpodautoscaler_status_current_replicas, kube_horizontalpodautoscaler_status_desired_replicas, kube_horizontalpodautoscaler_spec_max_replicas và condition ScalingLimited. Tên metric, nhãn và độ sẵn có phụ thuộc phiên bản kube-state-metrics; xác nhận bằng endpoint metrics hoặc khám phá metric trước khi đưa vào rule production.

Ví dụ biểu thức cảnh báo khái niệm khi HPA giữ ở mức tối đa:

~~~promql
kube_horizontalpodautoscaler_status_desired_replicas
  >= on (namespace, horizontalpodautoscaler)
kube_horizontalpodautoscaler_spec_max_replicas
~~~

Biểu thức trên chỉ xác định desired replica đã chạm mức max; tự nó chưa chứng minh có sự cố. Rule production nên kết hợp thời lượng duy trì, trạng thái ready/current, backlog hoặc SLO của workload, loại trừ workload có chủ đích chạy ở mức tối đa và gắn runbook. Dùng nhãn định danh ổn định để join; kiểm tra tên label thực tế ở phiên bản exporter đang cài.

Ví dụ điều kiện cảnh báo bằng lời:

~~~text
ALERT AutoscalerAtCapacity
WHEN desired_replicas >= max_replicas
  AND (queue_age_seconds > queue_age_target
       OR service_error_budget_burn > burn_threshold)
FOR sustained_window
LABELS severity="warning"
ANNOTATIONS runbook="link-to-autoscaling-runbook"
~~~

Đây là pseudo-rule để diễn đạt ý tưởng, không phải cú pháp Prometheus có thể nạp trực tiếp. Khi triển khai, thay các tên placeholder bằng metric, ngưỡng, nhãn và cửa sổ đã xác nhận của dịch vụ.

### 6.1. Grouping, inhibition và định tuyến

- Group các cảnh báo liên quan theo cluster, namespace, workload và nguyên nhân để người trực nhìn được một sự kiện scale cùng các triệu chứng của nó.
- Nếu node pool hết capacity khiến nhiều Pod Pending, ưu tiên cảnh báo nguyên nhân ở cluster/node pool; có thể inhibition cảnh báo Pending thứ cấp đã được giải thích trong cùng phạm vi.
- Không inhibition cảnh báo SLO hoặc mất khả năng phục vụ chỉ vì HPA đang scale. Việc autoscaler hoạt động không có nghĩa tác động tới người dùng đã được giải quyết.
- Route cảnh báo theo đội sở hữu nền tảng hoặc dịch vụ. Cảnh báo metric adapter, scheduler và node pool thường thuộc đội nền tảng; cảnh báo SLO và logic ứng dụng cần đội dịch vụ tham gia.
- Gắn dashboard, sự kiện scale, cấu hình autoscaler và runbook vào alert để người trực có thể xác định nguyên nhân và hành động tiếp theo.

## 7. Runbook khi tải tăng hoặc replica không thay đổi như mong đợi

Thực hiện theo trình tự để phân biệt lỗi ứng dụng, lỗi metric, giới hạn autoscaler và thiếu capacity nền tảng.

1. **Xác nhận tác động.** Kiểm tra SLO, latency, error rate, request rate, backlog và phạm vi người dùng. Xác định sự cố có cần page hay chỉ cần theo dõi.
2. **Kiểm tra trạng thái autoscaler.** Đối chiếu desired/current/ready replicas, min/max, metric hiện tại, metric mục tiêu, condition, event và thời điểm thay đổi gần nhất.
3. **Kiểm tra nguồn metric.** Xác nhận metrics API, metrics-server hoặc custom metrics adapter đang trả dữ liệu mới; xem metric có đúng đơn vị, nhãn và phạm vi workload không.
4. **Kiểm tra Pod và scheduler.** Nếu Pod Pending, đọc lý do scheduling, resource requests, node allocatable, taint/toleration, affinity, topology spread và quota.
5. **Kiểm tra node autoscaler.** Xác nhận node pool được phép mở rộng, còn quota, node mới có thể khởi tạo và không bị giới hạn bởi cấu hình hoặc vùng khả dụng.
6. **Kiểm tra dependency.** Đối chiếu database connection, query latency, broker, cache, API quota và concurrency. Nếu downstream gần giới hạn, ngăn scale tiếp và áp dụng backpressure theo runbook.
7. **Thực hiện thay đổi có kiểm soát.** Chỉ chỉnh min/max, target hoặc chính sách scale khi có quyền, người chịu trách nhiệm và bằng chứng. Ghi lại giá trị cũ, lý do, thời hạn và cách hoàn nguyên.
8. **Xác nhận kết quả.** Theo dõi Pod Ready, tải được phân phối, SLO, backlog và dependency trong cửa sổ quan sát. Đóng cảnh báo khi điều kiện phục hồi được xác nhận.

Khi HPA đang quản lý Deployment, thay replica thủ công bằng lệnh scale thường chỉ có tác dụng tạm thời vì HPA có thể ghi đè ở lần reconcile tiếp theo. Nếu cần can thiệp khẩn cấp, dùng quy trình đã phê duyệt để điều chỉnh nguồn metric, min/max hoặc hành vi autoscaler, ghi lại thay đổi và hoàn nguyên sau sự cố. Không sửa đồng thời nhiều tham số khiến không thể xác định yếu tố nào tạo ra kết quả.

Nếu metric bị mất, không giả định autoscaler sẽ tự chọn mức replica an toàn. Xác minh hành vi thực tế của HPA/KEDA trên phiên bản đang dùng; kích hoạt cảnh báo metric pipeline, duy trì capacity tối thiểu đã định và chuyển cấp khi không thể xác nhận trạng thái.

## 8. Luồng quyết định khi tải thay đổi

~~~mermaid
flowchart TD
    A[Tải hoặc tài nguyên thay đổi] --> B[Đối chiếu SLO, nhu cầu và saturation]
    B --> C{Tải hợp lệ và có thể mở rộng?}
    C -- Không --> D[Điều tra leak, retry, lỗi hoặc dependency]
    C -- Có --> E{Dependency còn headroom?}
    E -- Không --> F[Backpressure, rate limit hoặc xử lý downstream]
    E -- Có --> G{Replica đã đạt mục tiêu?}
    G -- Chưa --> H[Kiểm tra metric, HPA/KEDA và scheduler]
    H --> I{Thiếu node hoặc quota?}
    I -- Có --> J[Kiểm tra node autoscaler và giới hạn nền tảng]
    I -- Không --> K[Điều chỉnh chính sách theo runbook]
    G -- Rồi --> L[Theo dõi SLO, backlog và tài nguyên]
    J --> L
    K --> L
    F --> L
    D --> L
    L --> M{Ổn định trong cửa sổ xác nhận?}
    M -- Không --> B
    M -- Có --> N[Ghi nhận và kết thúc xử lý]
~~~

Không để vòng lặp scale tiếp diễn khi không có bằng chứng capacity mới đang cải thiện kết quả. Nếu replica tăng nhưng latency, error rate hoặc queue age không giảm, hãy xem lại nút thắt và dependency trước khi cho phép tăng tiếp.

## 9. Kiểm thử chính sách trước khi dùng production

Autoscaling cần được kiểm thử như một hành vi vận hành, không chỉ xác nhận YAML hợp lệ. Dùng môi trường có kiểm soát và tải đại diện để đo thời gian từ lúc metric đổi tới lúc replica thực sự phục vụ.

| Kịch bản | Điều cần xác nhận |
|---|---|
| Tăng tải đột ngột trong thời gian ngắn | Hệ thống hấp thụ burst, scale không vượt max và không làm downstream quá tải. |
| Tải tăng từ từ rồi duy trì | Replica tăng đúng tốc độ, SLO và backlog trở về vùng mục tiêu. |
| Tải giảm nhanh sau burst | Scale down có ổn định, giữ đủ min replicas và không gây dao động. |
| Queue tăng nhưng CPU thấp | Metric event/queue kích hoạt đúng; consumer tăng trong giới hạn partition và dependency. |
| Metrics API hoặc adapter mất dữ liệu | Cảnh báo xuất hiện, hành vi fallback được hiểu rõ và người trực có runbook. |
| Node pool hết quota hoặc Pod Pending | Cảnh báo phản ánh đúng thiếu capacity; không báo nhầm rằng workload đã scale thành công. |
| Database hoặc broker bị giới hạn | Autoscaler không khuếch đại tải; backpressure hoặc giới hạn concurrency hoạt động. |
| Job hoàn tất hàng loạt | TTL, log retention và cleanup không xóa mất kết quả cần giữ; tài nguyên tạm được giải phóng. |
| Pod khởi động chậm hoặc image pull lỗi | Thời gian warm-up và readiness được tính; không scale lặp lại vô ích. |
| Mất một node hoặc zone | Replica còn lại và topology đáp ứng mức dự phòng đã thiết kế. |

Đo ít nhất thời gian phát hiện, thời gian ra quyết định, thời gian cấp node, thời gian Pod Ready, thời gian backlog phục hồi và mức tiêu thụ tài nguyên ở đỉnh. Dùng kết quả để hiệu chỉnh min/max, target, stabilization, cooldown và cảnh báo.

## 10. Ví dụ: backlog tăng trong một đợt xử lý ngắn

Một worker nhận message từ broker. Trong giờ cao điểm, tốc độ message đến tăng gấp ba trong khoảng mười phút; queue age tăng và SLO xử lý message bắt đầu xấu đi. CPU trung bình của worker chỉ ở mức vừa phải vì mỗi consumer thường chờ database. HPA dựa trên CPU không phản ánh đầy đủ nhu cầu.

Đội vận hành kiểm tra trace và thấy database còn headroom, broker còn partition chưa được khai thác và connection pool có giới hạn rõ ràng. Họ cấu hình metric queue age hoặc message đang chờ trên mỗi consumer làm tín hiệu scale, đặt max replicas theo số partition và tổng connection budget, đồng thời giới hạn concurrency trên mỗi worker. Scale up diễn ra theo từng bước; người trực theo dõi queue age, tỷ lệ xử lý, database connections và lỗi.

Khi đợt tải kết thúc, queue age giảm. Stabilization window giữ replica trong một khoảng thời gian để tránh thu hẹp ngay sau một dao động ngắn; sau đó scale down từ từ nhưng vẫn giữ min replicas đủ cho mức sẵn sàng cơ bản. Job xử lý phụ trợ có TTL và log được chuyển tới hệ thống tập trung, nên Pod hoàn tất được dọn mà không mất bằng chứng cần thiết.

Nếu trong ví dụ này database bắt đầu bão hòa, đội phải dừng tăng worker, giảm concurrency hoặc áp dụng backpressure. Tăng consumer trong lúc database đã quá tải chỉ chuyển backlog thành một lượng truy vấn đồng thời lớn hơn.

## 11. Checklist vận hành

- [ ] Đã xác định tải tăng là nhu cầu hợp lệ, burst ngắn, lỗi ứng dụng hay thiếu capacity nền tảng.
- [ ] Metric autoscaling phản ánh đúng nút thắt và có đơn vị, cửa sổ, nguồn dữ liệu rõ ràng.
- [ ] Đã đối chiếu SLO, backlog, throughput, latency và sức khỏe dependency.
- [ ] Min replicas đáp ứng yêu cầu sẵn sàng; max replicas nằm trong giới hạn đã kiểm thử và quota.
- [ ] Tốc độ scale up/down, stabilization window và cooldown phù hợp với thời gian khởi động.
- [ ] HPA/KEDA, VPA và node autoscaler có vai trò rõ, không tranh quyền điều khiển cùng một đại lượng.
- [ ] Connection pool, concurrency, partition và downstream chịu được mức replica tối đa.
- [ ] Job, Pod, file tạm và log có request/limit, deadline, retention và cleanup phù hợp.
- [ ] Có cảnh báo cho HPA chạm trần, metric lỗi, Pod Pending, scale dao động và dependency saturation.
- [ ] Runbook có bước xác minh, người sở hữu, tiêu chí dừng, cách hoàn nguyên và dashboard.
- [ ] Đã kiểm thử burst, tải kéo dài, tải giảm, metric lỗi, thiếu node và downstream quá tải.

Chỉ coi autoscaling hoạt động tốt khi năng lực mới thực sự sẵn sàng, tải được xử lý trong SLO, dependency vẫn an toàn và hệ thống trở về mức tài nguyên hợp lý sau khi nhu cầu giảm. Một con số replica tăng lên chỉ là trạng thái điều khiển; kết quả cần đo là chất lượng phục vụ và khả năng vận hành ổn định.
