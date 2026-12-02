# Chọn chỉ số phản ánh nhu cầu thực tế của ứng dụng

Autoscaling chỉ giúp ứng dụng phản ứng đúng khi tín hiệu dùng để scale phản ánh được nhu cầu thật. CPU cao có thể cho thấy ứng dụng đang bận xử lý, nhưng không phải mọi workload đều tiêu thụ CPU tỷ lệ thuận với số yêu cầu. Một worker có thể gần như không dùng CPU nhưng đang tích lũy hàng nghìn message trong queue; một API có thể bị giới hạn bởi số kết nối hoặc database; một ứng dụng xử lý batch có thể cần scale theo độ dài backlog và thời gian chờ lâu nhất.

Vì vậy, không nên chọn metric chỉ vì metric đó dễ thu thập. Cần bắt đầu từ câu hỏi: điều gì làm người dùng hoặc công việc phải chờ, và thêm một replica có giúp giảm nút thắt đó không? CPU, memory, request rate, concurrency, queue depth, queue age và latency phản ánh những khía cạnh khác nhau. Chọn đúng tín hiệu giúp HorizontalPodAutoscaler (HPA) tăng hoặc giảm replica theo tải, trong khi Cluster Autoscaler hoặc cơ chế node provisioning đảm bảo cluster có đủ máy để chạy các Pod mới.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần kết nối metric với đặc tính workload, xác định target có ý nghĩa, cấu hình HPA và kiểm tra pipeline metrics để tránh scale quá muộn, dao động liên tục hoặc tăng replica mà không cải thiện năng lực phục vụ.

## 1. Bắt đầu từ nút thắt và hành vi tải

Một metric tốt cần có mối quan hệ rõ ràng với nhu cầu xử lý hoặc chất lượng dịch vụ. Trước khi chọn metric, hãy trả lời:

1. Workload xử lý loại công việc nào: HTTP request, message, job, kết nối dài hạn hay batch?
2. Tài nguyên hoặc giới hạn nào đang làm công việc chậm lại?
3. Khi tăng thêm một Pod, phần tải nào được chia cho Pod mới?
4. Metric có đo được ở từng Pod hay chỉ có giá trị tổng của hệ thống?
5. Metric có sẵn đủ nhanh, ổn định và đáng tin cậy để điều khiển autoscaling không?
6. Khi workload scale lên, dependency phía sau có chịu được thêm kết nối hoặc request không?

Ví dụ:

- API tính toán nặng thường có CPU usage tương quan với request load.
- API chờ database có thể có CPU thấp nhưng latency cao và connection pool đầy.
- Worker đọc message có thể bị chi phối bởi queue depth, tốc độ xử lý mỗi Pod và tuổi của message lâu nhất.
- WebSocket server có thể cần theo dõi số kết nối đồng thời thay vì chỉ request rate.
- Ứng dụng xử lý file lớn có thể bị giới hạn bởi memory, disk I/O hoặc thời gian xử lý mỗi file.

Metric nên thể hiện được điều mà replica mới có thể cải thiện. Nếu latency tăng vì database đã hết connection hoặc throughput bị giới hạn bởi một khóa ghi duy nhất, thêm API Pod có thể làm dependency quá tải hơn.

## 2. Các nhóm metric thường dùng

| Metric | Phản ánh điều gì? | Hợp với workload nào? | Điểm cần thận trọng |
|---|---|---|---|
| CPU utilization | Mức sử dụng CPU so với request hoặc giá trị mục tiêu. | API CPU-bound, worker tính toán. | Không phát hiện tốt tải đang chờ I/O hoặc queue. |
| Memory usage | Bộ nhớ đang dùng. | Workload có footprint tăng theo số phiên hoặc dữ liệu xử lý. | Memory không giảm ngay khi tải giảm; scale theo memory có thể giữ replica lâu hoặc gây scale-up muộn. |
| Request rate (RPS) | Số yêu cầu đến trong một đơn vị thời gian. | HTTP/gRPC service có request phân phối được giữa replica. | Cần biết năng lực request/Pod; RPS cao chưa chắc CPU cao. |
| In-flight requests / concurrency | Số request hoặc tác vụ đang xử lý đồng thời. | API, worker async, server giữ kết nối. | Cần phân biệt request đang xử lý với request đang chờ hoặc bị treo. |
| Queue depth | Số công việc đang chờ. | Message consumer, task worker, batch pipeline. | Queue lớn có thể do worker lỗi hoặc message không xử lý được; thêm Pod chưa chắc giải quyết. |
| Queue age / oldest message age | Công việc cũ nhất đã chờ bao lâu. | Queue có SLA hoặc deadline. | Là tín hiệu chất lượng dịch vụ; có thể phản ứng chậm hơn queue depth. |
| Throughput | Số công việc hoàn tất trong một đơn vị thời gian. | Worker, stream processor, batch. | Throughput là kết quả xử lý; chỉ nhìn throughput có thể không thấy backlog đang tăng. |
| Latency / response time | Thời gian request hoặc job hoàn tất. | API và pipeline có SLO rõ ràng. | Thường là tín hiệu trễ và bị ảnh hưởng bởi dependency, retry, queue. |
| Custom business metric | Số phiên, tác vụ chờ, số giao dịch cần xử lý, mức sử dụng tài nguyên chuyên biệt. | Workload có nhu cầu đặc thù. | Cần định nghĩa, adapter, đơn vị và chất lượng dữ liệu rõ ràng. |

Một workload có thể dùng nhiều metric cùng lúc. HPA tính khuyến nghị replica cho từng metric và chọn giá trị lớn nhất trong các khuyến nghị hợp lệ. Cách kết hợp này hữu ích khi CPU và queue cùng phản ánh các dạng tải khác nhau, nhưng metric sai hoặc thiếu dữ liệu vẫn có thể làm kết quả scale khó dự đoán.

## 3. CPU: phù hợp khi tải tiêu thụ CPU

CPU là lựa chọn phổ biến vì Metrics Server và HPA hỗ trợ resource metrics trực tiếp. CPU utilization thường được tính tương đối với CPU request của container/Pod.

Ví dụ container có CPU request 500m. Nếu CPU usage trung bình là 350m thì utilization xấp xỉ 70% request. Khi HPA đặt target 60%, controller sẽ khuyến nghị tăng replica nếu utilization trung bình vượt mục tiêu.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

### 3.1. CPU request ảnh hưởng đến phép tính

Với target averageUtilization, request là mẫu số của phép tính. Nếu request khai báo quá cao so với nhu cầu thực, utilization có thể thấp giả tạo và HPA scale chậm. Nếu request quá thấp, utilization dễ vượt target dù workload chưa đến mức cần thêm replica.

Ví dụ cùng usage 400m:

| CPU request | Usage | Utilization |
|---:|---:|---:|
| 500m | 400m | 80% |
| 1 CPU | 400m | 40% |
| 2 CPU | 400m | 20% |

Vì vậy, chọn CPU request và HPA target phải được xem cùng nhau. Request cần phản ánh nhu cầu đại diện của container; target phải được kiểm chứng bằng tải thử và quan sát latency/throughput.

Nếu container không có CPU request phù hợp, HPA có thể không tính được utilization cho Pod đó. Với Pod có sidecar, Resource metric có thể phản ánh CPU của các container theo cách tổng hợp ở cấp Pod. Nếu chỉ muốn scale theo container ứng dụng, có thể dùng metric ContainerResource khi phiên bản Kubernetes hỗ trợ.

### 3.2. CPU utilization không phải lúc nào cũng là tải

CPU thấp có thể xảy ra khi:

- Request chờ database, storage hoặc API ngoài.
- Worker đang đợi message mới.
- Server đạt giới hạn connection hoặc thread pool.
- Một lock hoặc tài nguyên dùng chung làm các request xếp hàng.
- Ứng dụng bị throttling hoặc bị block; CPU usage thấp không đồng nghĩa có capacity xử lý hữu ích.

CPU cao cũng không luôn có nghĩa cần thêm replica. Có thể do loop lỗi, memory pressure gây GC, hoặc một request đơn lẻ quá nặng và không thể chia nhỏ qua nhiều Pod.

Dùng CPU làm metric chính khi CPU usage tăng cùng request load và thêm replica thực sự làm tăng tổng năng lực xử lý.

## 4. Memory: theo dõi footprint và giới hạn bộ nhớ

Memory usage hữu ích khi số phiên, cache hoặc dữ liệu xử lý làm footprint tăng theo tải. Tuy nhiên, memory có hành vi khác CPU:

- Memory có thể được giữ lại làm cache sau khi request kết thúc.
- Garbage collector không nhất thiết trả ngay bộ nhớ về hệ điều hành.
- Một Pod mới cũng cần memory khởi động và warm cache.
- Scale down không nhất thiết giải phóng memory ngay nếu Pod vẫn còn.
- Vượt memory limit có thể dẫn đến OOMKilled; HPA không thay thế việc đặt request/limit phù hợp.

HPA hỗ trợ resource metric memory. Có thể dùng averageUtilization theo request hoặc averageValue cho mức sử dụng trung bình tuyệt đối:

~~~yaml
metrics:
  - type: Resource
    resource:
      name: memory
      target:
        type: AverageValue
        averageValue: 700Mi
~~~

Ví dụ target 700Mi nghĩa là HPA hướng đến mức memory trung bình mỗi Pod quanh giá trị đó. Metric memory phù hợp khi mức bộ nhớ thực sự tăng theo số workload/phiên và việc thêm Pod giúp phân chia footprint. Nếu memory là cache giữ lâu, HPA có thể không scale xuống sau khi tải đã giảm.

Không nên dùng memory metric một mình để giải quyết memory leak. Khi mỗi Pod tăng memory theo thời gian bất kể tải, HPA có thể liên tục thêm Pod và làm tổng memory cluster tăng nhanh. Cần phát hiện leak, đặt limit, theo dõi working set và điều chỉnh ứng dụng.

## 5. Request rate, concurrency và throughput

Các metric ở tầng ứng dụng thường phản ánh nhu cầu trực tiếp hơn CPU khi workload bị giới hạn bởi I/O, connection hoặc thời gian chờ.

### 5.1. Request rate

Request rate đo số request đến trong một đơn vị thời gian, thường là requests per second (RPS). Nó phù hợp với API stateless khi:

- Request có thể phân phối giữa nhiều replica.
- Mỗi replica có năng lực xử lý tương đối ổn định.
- Có thể đo tổng RPS hoặc RPS theo Pod.
- Backend phía sau còn capacity khi số replica tăng.

Nếu mỗi Pod có thể xử lý ổn định 100 RPS ở latency mục tiêu, tổng tải 500 RPS gợi ý cần khoảng năm Pod trước khi tính headroom và độ lệch tải. Target không nên đặt đúng sát giới hạn; cần dự phòng cho burst, rollout và Pod không đồng đều.

RPS tổng có thể được đưa vào HPA qua Object hoặc External metric; RPS theo Pod có thể dùng Pods metric nếu adapter cung cấp số đo cho từng Pod. Chọn metric type theo nơi metric được gắn, không chỉ theo tên metric.

### 5.2. In-flight requests và concurrency

Concurrency đo số request hoặc công việc đang được xử lý cùng lúc. Đây có thể là tín hiệu tốt cho server async, API chờ I/O hoặc hệ thống có giới hạn số tác vụ đồng thời mỗi Pod.

Ví dụ, một Pod có thể duy trì khoảng 80 request đang xử lý mà vẫn giữ latency trong SLO. Nếu concurrency trung bình tăng lên 120, HPA có thể thêm replica để phân tán các request mới.

Cần đo đúng trạng thái:

- In-flight: request đã được nhận và đang xử lý.
- Pending: request đang đợi worker hoặc connection.
- Open connections: số kết nối đang mở, có thể chứa nhiều kết nối idle.
- Active streams: số stream đang truyền dữ liệu.
- Queue depth: số công việc chưa được xử lý.

Không dùng tổng open connections thay cho concurrency nếu phần lớn kết nối idle. Với HTTP/2, một connection có thể chứa nhiều stream; với WebSocket, một connection có thể tồn tại lâu và không tạo tải CPU liên tục.

### 5.3. Throughput và năng lực mỗi replica

Throughput đo số request/job hoàn tất trong một đơn vị thời gian. Nó giúp đánh giá năng lực thực tế nhưng cần đặt cạnh demand và backlog.

Nếu throughput tăng khi thêm replica, scale có tác dụng. Nếu throughput không tăng dù replica tăng, bottleneck có thể nằm ở database, lock, storage hoặc dependency. HPA không thể khắc phục bottleneck nằm ngoài workload được scale.

Không dùng throughput thấp làm tín hiệu scale-up duy nhất: throughput có thể thấp vì không có việc đến, hoặc vì hệ thống đang bị nghẽn. Cần kết hợp queue depth, arrival rate và error/latency.

## 6. Queue depth và queue age cho worker

Với worker xử lý message, CPU thường không phản ánh đầy đủ nhu cầu. Một worker có thể chờ message hoặc bị giới hạn bởi I/O; queue mới là nơi nhu cầu chưa xử lý được thể hiện rõ.

Hai metric thường dùng:

- **Queue depth:** số message/job đang chờ xử lý.
- **Queue age:** thời gian message/job cũ nhất đã chờ.

Ví dụ, một queue có 900 message và mỗi Pod có thể xử lý 30 message trong một khoảng mục tiêu xác định. HPA có thể tăng số Pod dựa trên backlog trung bình mục tiêu. Tuy nhiên, cần định nghĩa rõ metric là số message toàn queue hay số message trên mỗi consumer.

Ví dụ HPA dùng External metric cho tổng số message đang chờ:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: invoice-worker
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: invoice-worker
  minReplicas: 2
  maxReplicas: 30
  metrics:
    - type: External
      external:
        metric:
          name: queue_messages_ready
          selector:
            matchLabels:
              queue: invoices
        target:
          type: AverageValue
          averageValue: "30"
~~~

Với AverageValue, HPA diễn giải target như giá trị metric trung bình mong muốn trên mỗi Pod. Nếu tổng queue depth là 900 và target là 30 message/Pod, mức replica khuyến nghị về mặt metric xấp xỉ 30, trước khi áp dụng giới hạn min/max và các quy tắc điều khiển khác. Đây là ví dụ minh họa; adapter phải xuất metric queue_messages_ready với selector tương ứng.

### 6.1. Queue depth có thể gây scale quá mức

Queue depth cao không phải lúc nào cũng có nghĩa cần thêm worker:

- Message bị lỗi lặp lại hoặc poison message không thể xử lý.
- Worker bị khóa bởi một dependency không thể scale.
- Consumer group bị mất quyền truy cập hoặc không nhận message.
- Queue chứa message delayed hoặc scheduled chưa đến thời điểm xử lý.
- Throughput bị giới hạn bởi database write capacity.
- Metric bao gồm message không thuộc loại worker đang xử lý.

Nếu thêm worker không làm tăng tốc độ drain queue, chỉ tăng số replica sẽ làm tăng kết nối và retry lên dependency. Cần quan sát arrival rate, completion rate, retry/dead-letter count và queue age cùng queue depth.

### 6.2. Queue age phản ánh SLA

Queue depth có thể giảm nhưng message cũ vẫn nằm lại do phân phối không đều hoặc một nhóm message bị kẹt. Queue age giúp nhận diện công việc đã chờ quá lâu.

Có thể dùng queue age như metric bổ sung hoặc alert SLO. Khi dùng làm autoscaling metric, cần kiểm tra độ trễ cập nhật và cách adapter xuất giá trị. Một số hệ thống cung cấp tuổi của message lâu nhất; metric này có thể biến động mạnh và không tuyến tính theo số replica.

## 7. Latency: tín hiệu quan trọng nhưng thường đến muộn

Latency (P95/P99 response time) phản ánh trải nghiệm người dùng. Khi latency vượt SLO, có thể cần tăng capacity. Tuy nhiên, latency thường là kết quả của nhiều yếu tố:

- Queue và thread pool đầy.
- CPU throttling hoặc node contention.
- Database, DNS hoặc network chậm.
- Retry làm tăng thời gian hoàn tất.
- Một số request có payload lớn hoặc xử lý lâu bất thường.

Nếu chỉ scale theo latency, hệ thống có thể phản ứng sau khi người dùng đã bị ảnh hưởng. Latency cũng có thể không giảm khi thêm Pod nếu bottleneck nằm ở database hoặc dịch vụ ngoài.

Cách dùng hợp lý:

- Theo dõi P50/P95/P99 như chỉ số chất lượng và cảnh báo.
- Dùng concurrency, request rate hoặc queue depth làm tín hiệu điều khiển sớm hơn nếu chúng có quan hệ với latency.
- Dùng latency làm metric bổ sung khi đã xác minh scale-out giúp giảm latency.
- Phân tách latency theo endpoint, operation hoặc dependency để tìm đúng nút thắt.

Không đặt một target latency chung cho mọi request nếu các endpoint có đặc tính khác nhau. API đọc cache và API ghi database có thể có SLO và năng lực mỗi Pod rất khác.

## 8. HPA hỗ trợ những loại metric nào?

API autoscaling/v2 cung cấp các loại metric chính:

| HPA metric type | Metric được lấy từ đâu? | Ví dụ |
|---|---|---|
| Resource | CPU/memory resource metrics ở cấp Pod. | CPU utilization trung bình của Pod. |
| ContainerResource | CPU/memory của một container cụ thể trong Pod. | CPU của container api, bỏ qua sidecar trong phép tính. |
| Pods | Custom metric gắn với từng Pod. | Active requests trung bình trên mỗi Pod. |
| Object | Metric gắn với một Kubernetes object cụ thể. | Request rate của một Ingress hoặc metric của Service/object. |
| External | Metric bên ngoài Kubernetes object. | Tổng queue depth, backlog từ message broker hoặc metric từ hệ thống ngoài. |

Các loại custom/external metric thường cần metrics adapter triển khai API tương ứng. Metrics Server chủ yếu cung cấp resource metrics như CPU/memory; nó không tự cung cấp mọi metric ứng dụng hoặc queue.

### 8.1. Resource và ContainerResource

Dùng Resource khi muốn tính CPU/memory ở cấp Pod. Dùng ContainerResource khi sidecar có mức sử dụng khác biệt và chỉ container ứng dụng phản ánh năng lực xử lý cần scale.

Ví dụ:

~~~yaml
metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: api
      target:
        type: Utilization
        averageUtilization: 65
~~~

Nếu đổi tên container trong Pod template, cần cập nhật tên container trong HPA. Nếu container metric không có request phù hợp, utilization có thể không tính được.

### 8.2. Pods metric

Pods metric thích hợp khi mỗi Pod có một số đo riêng, ví dụ số active request trên Pod. HPA có thể so sánh giá trị trung bình trên các Pod với target AverageValue.

~~~yaml
metrics:
  - type: Pods
    pods:
      metric:
        name: active_requests
      target:
        type: AverageValue
        averageValue: "80"
~~~

Adapter phải trả metric cho từng Pod. Nếu metric không có hoặc dữ liệu cũ, HPA có thể không tạo được khuyến nghị như mong muốn; cần kiểm tra API custom metrics và trạng thái HPA.

### 8.3. Object và External metric

Object metric gắn với một object Kubernetes cụ thể. External metric lấy từ hệ thống ngoài và không cần gắn với object Kubernetes. Cả hai có thể dùng Value hoặc AverageValue tùy semantics của metric và cách muốn tính target.

Ví dụ, tổng request rate của một Ingress có thể là Object metric; tổng backlog từ message broker có thể là External metric. Cần kiểm tra adapter trả giá trị tổng hay giá trị đã chuẩn hóa theo Pod. Chọn sai target type có thể làm HPA scale nhiều hoặc ít hơn dự kiến.

## 9. HPA tính số replica như thế nào?

Với metric dạng utilization hoặc giá trị trung bình theo Pod, công thức khái quát:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{targetMetricValue}}
\right\rceil
\]

Ví dụ có bốn replica, CPU utilization trung bình 90% và target 60%:

\[
\left\lceil 4 \times \frac{90}{60} \right\rceil = 6
\]

HPA sẽ tính khuyến nghị khoảng sáu replica trước khi áp dụng giới hạn, tolerance, behavior và các điều kiện khác. Với metric Object/External dạng Value, phép tính phụ thuộc target semantics và current metric; không nên áp dụng công thức trung bình theo Pod một cách máy móc cho mọi metric.

Nếu HPA khai báo nhiều metric, controller tính khuyến nghị từ từng metric và thường chọn số replica lớn nhất trong các kết quả hợp lệ. Điều này giúp một tín hiệu cao vẫn có thể kích hoạt scale-up dù metric khác thấp. Metric lỗi hoặc thiếu dữ liệu có thể ảnh hưởng đến scale-down; cần theo dõi trạng thái HPA thay vì giả định mọi metric đều được đọc thành công.

## 10. Chọn target theo năng lực và SLO

Target không phải con số tùy ý. Nó nên xuất phát từ tải thử và mức chất lượng cần duy trì.

Một quy trình thực tế:

1. Chạy workload ở số replica cố định với nhiều mức tải.
2. Đo throughput, latency, error rate, CPU, memory và queue/concurrency.
3. Xác định điểm mà latency hoặc error rate bắt đầu tăng nhanh.
4. Chọn target thấp hơn điểm bão hòa để giữ headroom.
5. Kiểm tra tải burst và thời gian scale-up.
6. Kiểm tra dependency có chịu được số kết nối khi đạt maxReplicas không.
7. Thử scale-down để xem cache warmup và connection churn.
8. Lặp lại khi thay đổi image, request, runtime hoặc kiến trúc.

Ví dụ thử nghiệm API:

| Replica | RPS tổng | RPS/Pod | P95 latency | CPU/Pod | Error rate |
|---:|---:|---:|---:|---:|---:|
| 2 | 180 | 90 | 180 ms | 45% | 0.1% |
| 3 | 270 | 90 | 210 ms | 48% | 0.1% |
| 4 | 360 | 90 | 240 ms | 52% | 0.2% |
| 5 | 450 | 90 | 420 ms | 75% | 1.2% |
| 6 | 540 | 90 | 700 ms | 90% | 3.5% |

Bảng minh họa cho thấy năng lực khoảng 90 RPS/Pod trong điều kiện thử nghiệm, nhưng latency/error tăng mạnh từ năm replica do một dependency hoặc bottleneck khác có thể đã bão hòa. Nếu scale tiếp mà không xử lý bottleneck đó, thêm Pod không cải thiện SLO.

Target nên có headroom. Nếu điểm bão hòa khoảng 90 RPS/Pod, có thể bắt đầu thử target 60–70 RPS/Pod, sau đó kiểm tra lại bằng tải thực tế và khả năng scale nhanh.

## 11. Pipeline metrics: độ mới và độ tin cậy của dữ liệu

HPA không đo trực tiếp mọi thứ trong ứng dụng. Nó đọc metric qua các API:

- Resource metrics API cho CPU/memory, thường được Metrics Server cung cấp.
- Custom metrics API cho metric gắn với Kubernetes object hoặc Pod.
- External metrics API cho metric bên ngoài cluster object.

Đối với custom/external metrics, metrics adapter có nhiệm vụ chuyển dữ liệu từ Prometheus, message broker, cloud monitoring hoặc hệ thống khác thành API mà HPA đọc được.

Cần kiểm tra:

- Metric có đúng tên và label selector không?
- Giá trị có đơn vị và semantics nhất quán không?
- Timestamp có đủ mới không?
- Adapter có hoạt động và trả dữ liệu đầy đủ không?
- Có missing series khi Pod mới chưa phát metric không?
- Metric có bị scrape chậm hoặc aggregate sai không?
- Có phân biệt namespace, queue, tenant và workload không?

Metric trễ vài phút có thể khiến HPA scale khi tải đã thay đổi. Metric thiếu một số Pod có thể làm giá trị trung bình bị lệch. Metric có cardinality cao hoặc label không ổn định có thể làm adapter và monitoring backend quá tải.

Khi kiểm tra HPA:

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
kubectl get --raw /apis/metrics.k8s.io/v1beta1/namespaces/production/pods
~~~

Với custom/external metrics, API path phụ thuộc adapter đã đăng ký. Có thể xem APIService và API discovery để biết nhóm API đang được cung cấp:

~~~bash
kubectl get apiservices
kubectl api-versions
~~~

kubectl describe hpa thường cho biết metric hiện tại, target, desired replicas và events. Nếu hiển thị giá trị unknown, hãy kiểm tra metrics API, adapter, metric name, selector và request/limit cần thiết.

## 12. Scaling behavior để tránh dao động

Ngay cả khi metric đúng, HPA vẫn có thể scale quá nhanh hoặc dao động nếu tải thay đổi liên tục. Trường behavior trong HPA v2 cho phép điều chỉnh tốc độ scale-up và scale-down.

Ví dụ:

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    policies:
      - type: Percent
        value: 100
        periodSeconds: 60
      - type: Pods
        value: 4
        periodSeconds: 60
    selectPolicy: Max
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Percent
        value: 25
        periodSeconds: 60
    selectPolicy: Max
~~~

Trong ví dụ:

- Scale-up có thể tăng tối đa theo policy được chọn; Max chọn mức cho phép lớn hơn trong các policy.
- Scale-down dùng cửa sổ ổn định 300 giây để tránh giảm replica ngay khi metric vừa hạ.
- Policy 25% giới hạn tốc độ giảm trong mỗi chu kỳ 60 giây theo cách HPA đánh giá policy.

Cần chọn behavior theo tốc độ thay đổi tải và thời gian khởi động Pod. Workload khởi động chậm có thể cần scale-up sớm hơn hoặc giữ headroom lớn hơn. Worker xử lý queue có thể scale-down chậm để tránh bỏ lại backlog hoặc tạo churn consumer.

## 13. Phối hợp HPA với requests, VPA và Cluster Autoscaler

HPA điều chỉnh số replica của workload. Cluster Autoscaler hoặc node provisioning controller điều chỉnh số node khi Pod không thể được lập lịch do thiếu capacity. VPA có thể điều chỉnh requests/limits của container theo cách triển khai.

Ba cơ chế giải quyết ba bài toán khác nhau:

| Cơ chế | Thay đổi | Khi hữu ích |
|---|---|---|
| HPA | Số Pod replica | Nhu cầu xử lý tăng/giảm theo tải. |
| VPA | CPU/memory request/limit của Pod | Nhu cầu tài nguyên mỗi Pod thay đổi theo profile workload. |
| Cluster Autoscaler | Số node trong node group | Pod Pending vì cluster thiếu node capacity. |

Khi HPA CPU utilization dựa trên request, VPA thay đổi request có thể làm thay đổi utilization dù CPU usage không đổi. Vì vậy, cần chọn chế độ VPA và HPA tương thích; tránh để cả hai điều khiển cùng một đại lượng theo cách gây dao động.

Khi HPA tăng replica, Pod mới có thể Pending nếu node không đủ CPU, memory, GPU, storage topology hoặc quota. Cluster Autoscaler chỉ có thể mở rộng nếu có node group phù hợp và việc thêm node giải quyết được ràng buộc. Autoscaling Pod không đồng nghĩa capacity node xuất hiện ngay lập tức.

## 14. Quy trình chọn metric theo loại workload

| Loại workload | Metric khởi đầu | Metric bổ sung | Câu hỏi xác minh |
|---|---|---|---|
| API CPU-bound | CPU utilization hoặc CPU per request | RPS, P95/P99, in-flight | CPU tăng có đi cùng request load và latency không? |
| API I/O-bound | In-flight requests hoặc concurrency | RPS, pool wait, latency | Có thể chia request cho replica mới không? |
| Message worker | Queue depth / messages ready | Queue age, arrival rate, completion rate | Worker mới có làm backlog giảm không? |
| Stream processor | Consumer lag / partition lag | Throughput, processing latency | Có đủ partition để chia tải cho consumer mới không? |
| WebSocket service | Active connections hoặc active streams | CPU, memory, message rate | Connection có phân bố đều và có giới hạn mỗi Pod không? |
| Batch job | Pending jobs hoặc backlog age | Job duration, worker utilization | Job có thể chạy song song và có giới hạn concurrency không? |
| Memory-heavy service | Memory working set hoặc số session | OOM, GC, latency | Memory tăng theo tải hay do cache/leak? |
| Database | Thường scale theo cơ chế riêng | Connection, IOPS, replication lag | Có thể scale ngang an toàn theo semantics database không? |

Không nên áp dụng một HPA template cho mọi workload. Một API stateless, một consumer group và một database có cách mở rộng khác nhau. Đặc biệt, database có thể yêu cầu sharding, replication, partitioning hoặc vertical scaling; chỉ tăng Pod database không tự tăng khả năng ghi an toàn.

## 15. Ví dụ kết hợp CPU và queue metric

Một worker xử lý hóa đơn có hai kiểu tải:

- CPU cao khi render PDF.
- Queue backlog tăng khi số hóa đơn đến nhiều hơn tốc độ xử lý.

Có thể cấu hình HPA dùng cả CPU và External queue metric:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: invoice-worker
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: invoice-worker
  minReplicas: 2
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
    - type: External
      external:
        metric:
          name: queue_messages_ready
          selector:
            matchLabels:
              queue: invoices
        target:
          type: AverageValue
          averageValue: "25"
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 5
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

HPA tính khuyến nghị từ CPU và queue, rồi chọn kết quả yêu cầu nhiều replica hơn. Điều này giúp scale khi CPU cao hoặc backlog lớn. Nhưng trước khi áp dụng, phải kiểm tra:

- External metrics adapter có cung cấp metric đúng selector.
- Queue depth có loại trừ delayed/dead-letter message nếu chúng không thuộc backlog xử lý ngay.
- Database và object storage có chịu được số worker tối đa không.
- Mỗi Pod có request/limit phù hợp.
- Queue partition hoặc consumer concurrency có cho phép scale đến 30 Pod không.
- Scale-down không làm mất công việc đang xử lý; consumer cần ack/retry an toàn.

## 16. Những lỗi thường gặp khi chọn metric

- **Chỉ dùng CPU cho workload I/O-bound:** CPU thấp trong khi queue hoặc connection pool đã đầy.
- **Dùng memory để scale một memory leak:** số Pod tăng nhưng mỗi Pod vẫn tăng memory theo thời gian.
- **Dùng latency làm tín hiệu duy nhất:** phản ứng sau khi SLO đã bị ảnh hưởng và có thể scale sai khi dependency chậm.
- **Dùng tổng queue depth mà không hiểu target:** target Value và AverageValue có semantics khác nhau.
- **Đặt target theo trung bình lý tưởng:** bỏ qua burst, p95/p99, Pod startup và thời gian node provisioning.
- **Không tính sidecar:** CPU Pod-level có thể bị sidecar làm sai lệch tín hiệu của container ứng dụng.
- **Không tính maxReplicas:** HPA có thể tăng client connections vượt giới hạn database hoặc API ngoài.
- **Không kiểm tra metric freshness:** adapter trả dữ liệu cũ khiến HPA phản ứng sai thời điểm.
- **Scale theo throughput đơn độc:** throughput thấp có thể do không có demand hoặc do bottleneck; cần xem arrival rate và backlog.
- **Scale quá nhanh và scale-down quá nhanh:** tạo Pod churn, cold cache, reconnect storm và dao động replica.
- **Nhầm HPA với Cluster Autoscaler:** tăng Pod không tự tạo node và không giải quyết quota hoặc topology constraint.

## 17. Câu hỏi tự kiểm tra

1. Vì sao CPU utilization không phản ánh đầy đủ nhu cầu của worker đang chờ message?
2. CPU utilization của HPA được tính dựa trên request như thế nào?
3. Khi nào nên dùng ContainerResource thay cho Resource metric?
4. Phân biệt request rate, in-flight concurrency, queue depth và throughput.
5. Vì sao queue age có thể bổ sung thông tin mà queue depth không thể hiện?
6. HPA hỗ trợ Resource, ContainerResource, Pods, Object và External metric khác nhau như thế nào?
7. Vì sao metric latency có thể phản ứng muộn hoặc khiến scale không giải quyết được bottleneck?
8. Khi HPA dùng nhiều metric, vì sao một metric có thể khiến số replica đề xuất cao hơn metric còn lại?
9. VPA thay đổi CPU request có thể ảnh hưởng HPA CPU utilization ra sao?
10. Vì sao maxReplicas cần được đối chiếu với connection limit và capacity của dependency?
11. Khi metric hiển thị unknown, cần kiểm tra những thành phần nào?
12. Làm thế nào xác minh thêm replica thực sự làm giảm queue/latency thay vì chỉ tăng tải cho backend?

Chọn metric autoscaling là chọn tín hiệu đại diện cho nhu cầu mà một replica mới có thể xử lý. CPU phù hợp với workload tính toán; concurrency và request rate phù hợp với dịch vụ nhận request; queue depth và queue age phù hợp với worker; memory hữu ích khi footprint tăng theo tải; latency là chỉ số chất lượng cần theo dõi và chỉ nên điều khiển scale khi đã xác minh quan hệ nhân quả. Khi metric có semantics rõ ràng, target dựa trên tải thử, pipeline đủ mới và behavior phù hợp, HPA có thể mở rộng workload theo nhu cầu thực tế mà không khuếch đại bottleneck của hệ thống.

