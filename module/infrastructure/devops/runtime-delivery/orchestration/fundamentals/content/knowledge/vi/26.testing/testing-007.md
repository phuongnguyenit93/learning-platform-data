# Đánh giá khả năng mở rộng và độ trễ ổn định khi tải tăng

Một dịch vụ có thể hoạt động tốt với vài chục request mỗi giây nhưng bắt đầu tăng độ trễ, trả lỗi hoặc xếp hàng công việc khi lưu lượng tăng gấp nhiều lần. Trên Kubernetes, việc tăng replica không tự động giải quyết mọi nút thắt: Pod mới cần thời gian khởi động, scheduler cần node đủ tài nguyên, image phải được tải, ứng dụng phải Ready và các dependency như database, cache hoặc message broker cũng phải chịu được tải mới.

Đánh giá khả năng mở rộng cần đo cả hành vi của ứng dụng lẫn phản ứng của cơ chế điều phối. Câu hỏi không chỉ là hệ thống chịu được bao nhiêu request, mà còn là ở mức tải nào latency bắt đầu tăng nhanh, error rate vượt ngưỡng, autoscaler phản ứng trong bao lâu và hệ thống có trở lại trạng thái ổn định sau khi tải giảm hay không.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes điều phối workload qua trạng thái mong muốn, scheduling, tự phục hồi, autoscaling và quan sát hệ thống. Bài học này tập trung vào đánh giá khả năng mở rộng và độ trễ ổn định khi tải tăng, từ đó xác định capacity, ngưỡng bão hòa, hiệu quả scale-out và giới hạn của workload cùng hạ tầng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt load test, stress test, spike test, soak test và capacity test.
- Xây dựng mô hình tải gần với hành vi người dùng và đặc điểm workload.
- Đo throughput, latency percentiles, error rate, concurrency và saturation.
- Giải thích quan hệ giữa concurrency, throughput và thời gian phản hồi.
- Đánh giá thời gian scale-up của HPA, Pod startup và Cluster Autoscaler.
- Phân tích bottleneck ở ứng dụng, node, network, storage và dependency.
- Xác định giới hạn tải đáp ứng SLO và headroom cần duy trì.
- Lập báo cáo kết quả có thể lặp lại và dùng để ra quyết định vận hành.

## 1. Khả năng mở rộng và độ trễ ổn định là gì?

**Khả năng mở rộng (scalability)** là khả năng xử lý thêm công việc khi tài nguyên hoặc số instance tăng lên. Một hệ thống scale tốt có thể tăng throughput mà không làm latency và error rate vượt giới hạn đã định.

**Độ trễ ổn định** không có nghĩa mọi request mất cùng một khoảng thời gian. Nó có nghĩa phân bố latency vẫn nằm trong ngưỡng SLO ở một mức tải xác định, không tăng mất kiểm soát theo thời gian và không có hàng đợi tiếp tục phình to.

Ví dụ, một API có SLO:

- 95% request hoàn tất dưới 300 ms.
- 99% request hoàn tất dưới 800 ms.
- Tỷ lệ request lỗi dưới 1%.

Nếu ở 100 request/giây các mục tiêu đều đạt, nhưng ở 160 request/giây p95 tăng lên 900 ms và queue depth tăng liên tục, hệ thống đã vượt khỏi vùng tải ổn định dù vẫn trả lời được phần lớn request.

### Ba dạng mở rộng

| Dạng | Cách tăng capacity | Ví dụ |
|---|---|---|
| Vertical scaling | Tăng CPU, memory hoặc I/O cho một instance | Tăng request/limit hoặc đổi node instance type |
| Horizontal scaling | Tăng số instance/replica | HPA tăng Pod từ 3 lên 10 |
| Functional/partition scaling | Chia workload hoặc dữ liệu thành nhiều phần xử lý độc lập | Tách queue, shard dữ liệu hoặc worker pool |

Kubernetes hỗ trợ điều phối replica và node, nhưng ứng dụng phải có khả năng chạy nhiều instance an toàn. Stateful workload, session cục bộ, khóa phân tán, connection pool và dữ liệu dùng chung có thể giới hạn hiệu quả scale ngang.

### Throughput, latency và concurrency

- **Throughput:** lượng công việc hoàn thành trong một đơn vị thời gian, thường là request/giây hoặc message/giây.
- **Latency:** thời gian từ lúc request bắt đầu đến khi có kết quả, cần đo ở đúng ranh giới.
- **Concurrency:** số request hoặc tác vụ đang được xử lý cùng lúc.
- **Queue depth:** số công việc đang chờ được xử lý.
- **Saturation:** mức sử dụng hoặc mức tranh chấp của tài nguyên giới hạn như CPU, memory, thread pool, connection pool, I/O hoặc queue.

Định luật Little mô tả quan hệ trong một hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó L là số công việc trung bình đang ở trong hệ thống, λ là throughput trung bình và W là thời gian trung bình một công việc ở trong hệ thống. Nếu throughput giữ nguyên nhưng latency tăng, số request đồng thời và công việc tồn đọng sẽ tăng. Nếu arrival rate lớn hơn khả năng xử lý trong thời gian dài, queue sẽ tiếp tục phình to.

Ví dụ, một API xử lý trung bình 120 request/giây với thời gian phản hồi trung bình 0,25 giây có khoảng 30 request đang ở trong hệ thống theo mô hình đơn giản. Nếu latency trung bình tăng lên 1 giây mà throughput chưa đổi, số request đồng thời trung bình có thể tăng lên khoảng 120. Điều này làm tăng memory, connection và contention.

## 2. Các loại kiểm thử tải

Không có một bài test duy nhất trả lời mọi câu hỏi. Cần chọn kiểu test theo mục tiêu.

| Loại test | Mục tiêu | Cách tạo tải | Câu hỏi chính |
|---|---|---|---|
| Load test | Đánh giá ở tải dự kiến | Tăng đến mức production forecast | SLO có đạt ở tải thường và peak không? |
| Stress test | Tìm giới hạn và cách hệ thống suy giảm | Tăng vượt capacity dự kiến | Khi nào latency/error vượt ngưỡng và hệ thống fail ra sao? |
| Spike test | Đánh giá phản ứng với tăng tải đột ngột | Tăng nhanh từ thấp lên cao rồi giảm | Autoscaler và queue có theo kịp burst không? |
| Soak test | Phát hiện vấn đề tích lũy theo thời gian | Giữ tải ổn định trong nhiều giờ | Có memory leak, connection leak hoặc degradation không? |
| Capacity test | Ước lượng capacity tối đa theo SLO | Tăng theo bậc và ghi nhận ngưỡng | Mức tải cao nhất đáp ứng SLO là bao nhiêu? |
| Scalability test | Đo hiệu quả khi tăng tài nguyên | Tăng replica/node theo từng bước | Throughput tăng tương ứng hay bị bottleneck khác? |
| Failover/resilience test | Kiểm tra khi mất instance hoặc node | Dừng Pod/node hoặc dependency có kiểm soát | Dịch vụ phục hồi và giữ SLO như thế nào? |

Load test trả lời khả năng phục vụ trong điều kiện dự kiến. Stress test tìm vùng suy giảm. Spike test kiểm tra phản ứng nhanh. Soak test tìm vấn đề tích lũy. Capacity test dùng kết quả để xác định ngưỡng vận hành và kế hoạch scale.

## 3. Xây dựng mô hình tải gần thực tế

Một bài test chỉ có giá trị nếu workload tạo ra giống đủ với hành vi hệ thống thật. Chỉ gửi một endpoint nhẹ liên tục có thể làm sai lệch capacity estimate của một ứng dụng có nhiều loại request.

### Xác định workload mix

Thu thập thông tin từ access log, metrics, trace hoặc yêu cầu sản phẩm:

- Tỷ lệ request đọc/ghi.
- Phân bố endpoint và kích thước payload.
- Tỷ lệ cache hit/miss.
- Số lượng truy vấn database trên mỗi request.
- Tỷ lệ request gọi dependency bên ngoài.
- Tỷ lệ người dùng đăng nhập và chưa đăng nhập.
- Số message hoặc job phát sinh từ một request.
- Thời gian think time và hành vi retry của client.

Ví dụ workload mix cho một API catalog:

| Loại thao tác | Tỷ lệ giả định | Đặc điểm |
|---|---:|---|
| Đọc danh sách sản phẩm | 55% | Cache có thể giúp giảm tải database |
| Đọc chi tiết sản phẩm | 30% | Payload lớn hơn và có thể gọi recommendation |
| Tìm kiếm | 10% | Có thể tiêu thụ CPU hoặc search backend |
| Cập nhật giỏ hàng | 5% | Có ghi dữ liệu và cần kiểm soát concurrency |

Các tỷ lệ cần lấy từ dữ liệu thực tế hoặc giả định được owner xác nhận. Không dùng dữ liệu production nhạy cảm trực tiếp trong môi trường test; tạo dữ liệu đại diện và kiểm soát quyền truy cập.

### Xác định tải mục tiêu

Mô tả tải bằng nhiều thông số:

- Arrival rate: số request mới đến mỗi giây.
- Virtual users (VUs): số user mô phỏng đồng thời.
- Concurrency: số request đang xử lý.
- Duration: thời gian duy trì từng bậc tải.
- Payload size: kích thước request/response.
- Connection behavior: keep-alive, TLS handshake, HTTP/2 multiplexing hoặc connection churn.
- Think time: khoảng nghỉ giữa các hành động của user.

Không nên chỉ mô tả test bằng số VU. Với kịch bản có think time, số VU cố định không bảo đảm arrival rate cố định; khi hệ thống chậm, mỗi VU gửi request ít hơn và tải tự giảm.

### Open model và closed model

**Closed model** có số user hoặc worker cố định. Một user thường gửi request, chờ response, nghỉ rồi mới gửi request tiếp. Khi hệ thống chậm, tốc độ phát request cũng giảm. Mô hình này phù hợp khi hành vi thực tế là số user đồng thời cố định, nhưng có thể che khuất độ trễ ở mức tải cao.

**Open model** đặt arrival rate độc lập với thời gian response. Hệ thống tiếp tục nhận request theo tốc độ đã định ngay cả khi response chậm. Mô hình này hữu ích cho API nhận traffic liên tục hoặc queue consumer có nguồn công việc độc lập.

Hiện tượng **coordinated omission** xảy ra khi load generator chỉ phát request tiếp theo sau khi request trước hoàn tất. Trong lúc hệ thống chậm, generator gửi ít request hơn và bỏ qua những khoảng thời gian mà người dùng thật vẫn tiếp tục gửi request. Kết quả latency có thể đẹp hơn thực tế.

Chọn mô hình dựa trên cách traffic đến hệ thống. Với API công khai nhận arrival rate bên ngoài, open model thường giúp đo rõ hơn hành vi khi hệ thống bị chậm. Với tương tác user tuần tự có think time, closed model có thể phản ánh hành vi đó; nên báo cáo rõ mô hình đã dùng.

## 4. Chỉ số cần đo

### Latency percentiles

Không chỉ xem average latency. Average có thể che giấu một nhóm request rất chậm. Nên theo dõi:

- p50: mức latency trung vị.
- p90: 90% request hoàn tất trong hoặc dưới mức này.
- p95: thường dùng làm SLI cho API.
- p99: thể hiện tail latency và trải nghiệm nhóm request chậm nhất.
- Max: hữu ích để tìm outlier nhưng nhạy với số mẫu.

Percentile phải được tính trên histogram hoặc tập mẫu phù hợp. Không lấy trung bình p95 của nhiều Pod để suy ra p95 toàn hệ thống; cần tổng hợp histogram bucket rồi mới tính percentile.

### Throughput và errors

Đo:

- Request rate theo endpoint và status code.
- Successful requests per second.
- Error rate theo HTTP status, timeout và exception.
- Retry rate, rejected request và rate limit response.
- Queue enqueue/dequeue rate, processing rate và backlog.

Một hệ thống có throughput cao nhưng error rate cao không được xem là scale thành công. Khi quá tải, nên có overload protection như bounded queue, timeout, rate limit và load shedding để tránh sụp đổ dây chuyền.

### Saturation và tài nguyên

Theo dõi tài nguyên ở cả Pod, node và dependency:

| Thành phần | Chỉ số |
|---|---|
| CPU | Usage, throttling, load, run queue |
| Memory | Working set, RSS, OOMKilled, GC pause |
| Container | Restart, CPU/memory requests và limits, ephemeral storage |
| Node | Allocatable, pressure conditions, disk/inode, network drop |
| Application | Thread pool, event loop lag, connection pool, queue depth |
| Database | Active connections, lock wait, query latency, IOPS, CPU |
| Cache | Hit ratio, eviction, memory usage, operation latency |
| Message broker | Consumer lag, queue depth, publish/consume rate |

CPU usage thấp không chứng minh ứng dụng còn capacity. Một service có thể bị giới hạn bởi database connections, lock contention, external API rate limit hoặc event loop. Cần xem saturation tại điểm nghẽn thực tế.

### SLO và error budget

Đặt ngưỡng trước khi chạy test. Ví dụ:

| SLI | Ngưỡng giả định |
|---|---|
| HTTP success rate | Ít nhất 99% |
| p95 latency | Dưới 300 ms |
| p99 latency | Dưới 800 ms |
| Queue age | Message cũ nhất dưới 30 giây |
| Pod availability | Đủ replica Available trong suốt bài test |

Các con số phải phù hợp với hợp đồng dịch vụ. Một bài test chỉ được xem là đạt khi các SLI chính đạt trong toàn bộ khoảng đo đã chọn, không chỉ ở thời điểm cuối.

### Ví dụ truy vấn PromQL

Giả sử ứng dụng export histogram latency và counter request. Tên metric/label thực tế phụ thuộc thư viện instrumentation; cần kiểm tra endpoint metrics trước khi dùng:

~~~promql
# Request throughput
sum(rate(http_server_requests_total{service="catalog"}[5m]))

# p95 latency from histogram buckets
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{service="catalog"}[5m])
  )
)

# Error ratio (example uses status_code label)
sum(rate(http_server_requests_total{service="catalog",status_code=~"5.."}[5m]))
/
clamp_min(sum(rate(http_server_requests_total{service="catalog"}[5m])), 1)
~~~

Khi tổng hợp histogram từ nhiều Pod, phải cộng rate của bucket theo nhãn le trước khi tính histogram_quantile. Không lấy trung bình percentile từng Pod. Nếu instrumentation dùng tên metric hoặc nhãn khác, điều chỉnh truy vấn theo schema đang export.

## 5. Chuẩn bị môi trường và dữ liệu test

Trước khi tạo tải, xác nhận:

1. Môi trường test có capacity và cấu hình gần với production ở những yếu tố ảnh hưởng kết quả.
2. Image digest, application config, HPA, node autoscaler, CNI, CSI và database version được ghi nhận.
3. Có dữ liệu đủ lớn để tránh kết quả bị chi phối bởi cache nóng hoặc dataset quá nhỏ.
4. Load generator đủ tài nguyên và không trở thành bottleneck.
5. Metrics, logs, traces và dashboard đã hoạt động trước khi bắt đầu.
6. Đồng hồ trên generator, cluster và dependency được đồng bộ.
7. Có giới hạn request và kế hoạch dừng test khi error rate hoặc saturation vượt mức an toàn.
8. Các dependency bên ngoài được mock hoặc có sự cho phép và quota phù hợp.

Không chạy stress hoặc spike test vào production tùy tiện. Nếu cần kiểm thử production, phải có cửa sổ được phê duyệt, giới hạn tải, giám sát on-call và cơ chế dừng rõ ràng.

### Tránh load generator trở thành bottleneck

Load generator có thể hết CPU, network socket, ephemeral port hoặc file descriptor trước khi ứng dụng đạt giới hạn. Theo dõi CPU/memory/network của generator, dropped iteration, VU shortage và connection errors. Có thể chạy nhiều generator phân tán và tổng hợp kết quả nếu một máy không tạo được arrival rate yêu cầu.

## 6. Thiết kế một bài test theo từng bậc tải

Một capacity test có thể chia thành các giai đoạn:

| Giai đoạn | Mục tiêu | Hành động |
|---|---|---|
| Warm-up | Làm nóng JVM/runtime, cache và connection pool | Tải thấp trong vài phút |
| Baseline | Đo trạng thái tải thấp | Ghi latency, throughput và saturation |
| Ramp-up | Tăng tải có kiểm soát | Tăng arrival rate theo bậc |
| Steady-state | Đo ổn định ở từng mức | Giữ mỗi bậc đủ lâu để metric hội tụ |
| Peak | Kiểm tra tải cao dự kiến | Duy trì mức peak theo forecast |
| Stress | Tìm vùng SLO bị vi phạm | Tăng tiếp đến khi có giới hạn rõ |
| Recovery | Quan sát khả năng hồi phục | Giảm tải và theo dõi queue/replica |

Mỗi bậc tải cần đủ thời gian để autoscaler và dependency ổn định. Nếu chỉ giữ mỗi mức 10 giây, HPA có thể chưa kịp phản ứng và kết quả không phản ánh steady state. Ngược lại, giữ tải quá lâu ở mức gây lỗi có thể làm hỏng dữ liệu hoặc gây chi phí lớn.

### Ví dụ lịch tải

Giả sử mục tiêu peak là 200 request/giây:

| Thời gian | Arrival rate | Mục tiêu |
|---|---:|---|
| 0–3 phút | 20 RPS | Warm-up |
| 3–6 phút | 50 RPS | Baseline |
| 6–10 phút | 100 RPS | Bậc trung bình |
| 10–15 phút | 150 RPS | Gần peak |
| 15–25 phút | 200 RPS | Steady-state peak |
| 25–30 phút | 250 RPS | Kiểm tra headroom |
| 30–35 phút | 50 RPS | Recovery |

Đây chỉ là lịch minh họa. Trong test thực tế, nên lặp lại các bậc quan trọng và thực hiện soak test riêng nếu cần phát hiện degradation dài hạn.

## 7. Ví dụ kịch bản load test bằng k6

k6 hỗ trợ mô hình arrival-rate để đặt số iteration bắt đầu mỗi giây. Ví dụ dưới đây minh họa một kịch bản tăng tải, kiểm tra response và đặt threshold cho error rate cùng latency.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    catalog_ramp: {
      executor: 'ramping-arrival-rate',
      startRate: 20,
      timeUnit: '1s',
      preAllocatedVUs: 50,
      maxVUs: 300,
      stages: [
        { target: 50, duration: '3m' },
        { target: 100, duration: '4m' },
        { target: 150, duration: '5m' },
        { target: 200, duration: '10m' },
        { target: 50, duration: '5m' }
      ]
    }
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0']
  }
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  const response = http.get(baseUrl + '/api/catalog');

  check(response, {
    'status is 200': (r) => r.status === 200,
    'response has body': (r) => r.body && r.body.length > 0
  });
}
~~~

Chạy trong môi trường test:

~~~bash
k6 run -e BASE_URL=https://catalog.test.example.com catalog-load.js
~~~

Trong arrival-rate executor, iteration được khởi tạo theo tốc độ mục tiêu. Ở ví dụ này, mỗi iteration tạo một request nên iteration rate gần với request rate; nếu một iteration gọi nhiều request, tổng request rate sẽ cao hơn. Cần cấp đủ preAllocatedVUs/maxVUs; nếu không, k6 có thể không tạo được đủ iteration và phát sinh dropped_iterations. Đây là dấu hiệu generator không theo kịp kế hoạch tải, không phải bằng chứng ứng dụng đã đạt giới hạn.

Ví dụ trên chỉ gọi một endpoint. Với workload mix thực tế, hãy bổ sung các endpoint, payload, authentication, dữ liệu và hành vi user phù hợp. Không log token hoặc dữ liệu nhạy cảm trong script.

## 8. Đánh giá HPA trong bài test

Horizontal Pod Autoscaler điều chỉnh số replica dựa trên metric quan sát được. Với CPU utilization, HPA so sánh mức CPU usage trung bình của Pod với CPU request. Nếu không khai báo CPU request phù hợp, utilization có thể không được tính như mong đợi.

Ví dụ Deployment có CPU request và HPA:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: test
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: test
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

HPA cần Metrics Server cho resource metrics hoặc adapter phù hợp cho custom/external metrics. Cấu hình trên chỉ minh họa CPU-based scaling; một API có thể bị giới hạn bởi request rate, queue depth hoặc latency trước khi CPU đạt 60%. Khi đó cần cân nhắc custom metric như requests per second per Pod hoặc queue backlog, với metric pipeline đáng tin cậy.

### Những gì cần đo khi HPA scale

- Thời điểm tải vượt ngưỡng metric.
- Thời điểm HPA quan sát metric và thay đổi desired replicas.
- Thời điểm Deployment tạo Pod mới.
- Thời gian Pod Pending trước khi scheduler bind node.
- Thời gian image pull và container startup.
- Thời điểm readiness thành công và endpoint được cập nhật.
- Thời điểm latency/error rate quay về trong SLO.
- Thời gian scale-down sau khi tải giảm.

Lệnh quan sát:

~~~bash
kubectl get hpa -n test -w
kubectl describe hpa catalog -n test
kubectl get deployment catalog -n test -w
kubectl get pods -n test -l app=catalog -o wide -w
kubectl get events -n test --sort-by=.lastTimestamp
~~~

HPA không scale tức thời. Metrics có chu kỳ thu thập và controller reconcile; sau đó cần thời gian tạo Pod, schedule, pull image, startup và readiness. Một workload có startup chậm có thể vi phạm latency SLO trong giai đoạn scale-up dù cuối cùng đạt đủ replica.

### Scale-up và scale-down cần đánh giá riêng

Scale-up nên được đánh giá theo thời gian từ khi tải tăng đến khi capacity mới thực sự phục vụ traffic. Scale-down cần kiểm tra:

- Pod có bị xóa quá nhanh khi tải dao động không?
- Stabilization window có tránh scale-in liên tục không?
- Connection draining và graceful shutdown có hoàn tất không?
- Queue worker có hoàn thành hoặc bàn giao công việc trước khi Pod dừng không?
- Có đủ capacity dự phòng khi tải tăng trở lại ngay sau scale-down không?

Chỉ xem desired replicas là chưa đủ. Pod mới chỉ đóng góp capacity sau khi Ready và có thể nhận traffic.

## 9. Phân biệt HPA với Cluster Autoscaler

HPA thay đổi số Pod; Cluster Autoscaler hoặc node autoscaler thay đổi số node khi Pod không thể schedule do thiếu capacity và các điều kiện scale phù hợp.

Luồng scale-out có thể diễn ra như sau:

1. Traffic tăng, metric ứng dụng hoặc CPU tăng.
2. HPA tăng desired replicas.
3. Scheduler thử đặt Pod mới lên node hiện có.
4. Một số Pod Pending vì thiếu CPU/memory hoặc ràng buộc placement.
5. Cluster Autoscaler phát hiện Pod không schedule được và yêu cầu thêm node nếu node group có thể mở rộng.
6. Cloud provider cấp VM/node; node khởi động và đăng ký vào cluster.
7. Scheduler đặt Pod lên node mới.
8. Container pull image, khởi động, readiness đạt và endpoint nhận traffic.

Node provisioning có thể mất nhiều phút tùy cloud, image, bootstrap và loại máy. Nếu latency SLO cần phản ứng trong vài giây, chỉ dựa vào node autoscaling có thể không đủ. Cần giữ headroom, dùng min node phù hợp hoặc tối ưu startup time.

HPA không tự bảo đảm node autoscaler có thể mở rộng. Quota cloud, giới hạn node group, subnet IP, instance availability, taint, zone và PVC topology có thể ngăn node mới được tạo hoặc dùng được.

### Quan sát node autoscaling

- Số node theo node group và zone.
- Pod Pending do Insufficient CPU/memory hoặc scheduling constraint.
- Thời gian từ scale-up request đến node Ready.
- Node bootstrap failures và cloud quota errors.
- IP address capacity của subnet/CNI.
- Node scale-down delay và việc drain Pod.
- Pod disruption, PDB và workload không thể evict.

## 10. Tìm điểm bão hòa và vùng tải ổn định

Khi tăng tải, throughput thường tăng gần tuyến tính ở vùng thấp. Đến một điểm, một tài nguyên hoặc dependency trở thành bottleneck. Sau đó throughput tăng chậm, latency tăng nhanh và error rate có thể tăng mạnh.

Một đường cong điển hình:

~~~text
Throughput
  ^
  |                         _________ capacity ceiling
  |                    ____/
  |               ____/
  |          ____/
  |     ____/
  |____/
  +----------------------------------> Offered load
                    ^
                    saturation knee
~~~

**Saturation knee** là vùng tải mà thêm offered load bắt đầu làm latency tăng nhanh nhưng throughput không tăng tương ứng. Vận hành production thường nên giữ capacity thấp hơn knee, có headroom cho burst và lỗi node.

### Dấu hiệu của bottleneck

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| CPU gần limit, throttling tăng, latency tăng | CPU-bound hoặc limit quá thấp |
| CPU thấp nhưng request pending và latency cao | Lock, thread pool, connection pool hoặc dependency |
| Memory tăng dần qua thời gian | Leak, cache không giới hạn hoặc buffer |
| OOMKilled khi concurrency tăng | Working set vượt memory limit |
| Database connections đạt max | Connection pool quá lớn hoặc query giữ connection lâu |
| Query latency tăng, lock wait tăng | Index, transaction, lock contention hoặc storage I/O |
| Queue depth tăng liên tục | Consumer throughput thấp hơn arrival rate |
| Network retransmission/drop tăng | CNI, node NIC, MTU, conntrack hoặc upstream |
| Pod Pending dù cluster CPU usage thấp | Requests/allocatable, taint, affinity, quota hoặc topology |
| HPA tăng Pod nhưng throughput không tăng | Bottleneck nằm ở shared dependency hoặc app không scale ngang hiệu quả |

Không kết luận chỉ từ một metric. Ví dụ CPU thấp có thể do ứng dụng chờ database; database CPU cao có thể do truy vấn từ một service khác. Dùng trace và metric theo dependency để nối quan hệ nhân quả.

## 11. Ước lượng capacity và headroom

Capacity cần được xác định theo SLO, không chỉ theo số request tối đa trước khi process crash.

Một cách thực hành:

1. Tăng tải theo bậc và tìm mức cao nhất mà latency/error vẫn đạt SLO.
2. Giữ tải ở mức đó đủ lâu để xác nhận không có queue growth hoặc degradation.
3. Lặp lại với số replica và node khác nhau để đánh giá scaling efficiency.
4. Thử mất một Pod hoặc node để đo khả năng chịu lỗi.
5. Chọn operating capacity thấp hơn saturation knee.
6. Dự trù headroom cho burst, rollout, node maintenance và dependency degradation.

Ví dụ nếu một replica xử lý ổn định 40 RPS ở SLO, nhưng production peak là 240 RPS, phép chia đơn giản cho ra sáu replica. Không nên đặt minReplicas đúng bằng sáu nếu còn phải chịu mất một replica, scale-up delay, rollout surge hoặc sai lệch tải. Cần tính capacity dự phòng và xác minh bằng test.

### Công thức sizing sơ bộ

Nếu một Pod chịu được C request/giây ở SLO và peak load là P:

\[
N_{base} = \left\lceil \frac{P}{C} \right\rceil
\]

Nếu muốn giữ utilization mục tiêu U (0 < U ≤ 1), có thể ước lượng:

\[
N_{target} = \left\lceil \frac{P}{C \times U} \right\rceil
\]

Đây chỉ là ước lượng ban đầu. Capacity của Pod không luôn tuyến tính khi tăng replica do shared database, cache, network và lock. Cần đo với số replica thực tế.

Headroom cũng cần tính cho node failure và rollout. Nếu cluster phải giữ đủ capacity khi mất một node, sizing cần dựa trên capacity còn lại sau failure đó, không phải tổng capacity danh nghĩa.

## 12. Đánh giá latency theo từng giai đoạn

Latency end-to-end có thể gồm:

- Client/network đến ingress hoặc gateway.
- Gateway routing và TLS termination.
- Queueing trước khi request vào application worker.
- Thời gian xử lý trong application.
- Gọi database, cache, message broker hoặc API ngoài.
- Serialization và response truyền về client.

Một trace giúp tách thời gian ở từng span. Nếu p95 end-to-end tăng nhưng application processing time ổn định, có thể bottleneck ở gateway, network hoặc dependency. Nếu queueing time tăng trước khi application xử lý, có thể số worker hoặc concurrency limit chưa đủ.

Nên ghi nhận latency ở ít nhất hai điểm:

1. Client-side latency: bao gồm network và toàn bộ đường đi người dùng trải nghiệm.
2. Server-side latency: thời gian dịch vụ xử lý request tại ranh giới server.

Không so sánh trực tiếp hai phép đo nếu chúng dùng timeout, retry hoặc sampling khác nhau.

### Tail latency

p99 có thể tăng mạnh dù p50 gần như không đổi. Nguyên nhân thường là một phần request gặp lock, GC pause, cold cache, retry, queue hoặc dependency chậm. Tail latency ảnh hưởng trải nghiệm và có thể làm client retry, tạo thêm tải.

Khi điều tra p99:

- Phân tách theo endpoint, tenant, region và status code.
- Kiểm tra trace mẫu chậm.
- So sánh request có cache hit/miss.
- Kiểm tra GC pause, thread pool queue và connection wait.
- Tìm retry amplification hoặc timeout chain.
- Kiểm tra một số Pod/node có latency khác biệt.

## 13. Kiểm tra tính ổn định dài hạn bằng soak test

Soak test giữ tải gần mức dự kiến trong thời gian dài để tìm lỗi không xuất hiện ở test ngắn:

- Memory leak hoặc cache không giới hạn.
- File descriptor, socket hoặc connection leak.
- Thread leak và goroutine growth.
- Log hoặc temporary file làm đầy filesystem.
- Queue backlog tăng từ từ.
- Certificate/token hết hạn hoặc connection pool stale.
- Compaction, backup, cron job hoặc batch process cạnh tranh tài nguyên.
- Autoscaler scale-in/scale-out liên tục.

Nên theo dõi xu hướng theo giờ, không chỉ giá trị cuối. Nếu memory tăng đều dù throughput và concurrency ổn định, cần điều tra trước khi triển khai.

## 14. Kiểm tra recovery sau khi tải giảm

Khi arrival rate giảm, hệ thống cần xả queue, giải phóng connection và scale về mức phù hợp. Đánh giá:

- Queue age và backlog giảm với tốc độ nào?
- Latency có trở về baseline không?
- HPA có scale-down quá nhanh hoặc dao động không?
- Pod termination có hoàn tất graceful shutdown không?
- Node autoscaler có drain node mà không gây gián đoạn không?
- Cache có bị cold sau scale-in và làm latency tăng ở đợt tải tiếp theo không?

Recovery là một phần của scalability. Một hệ thống xử lý được burst nhưng mất hàng giờ để xả backlog hoặc giữ node dư thừa lâu có thể không đáp ứng mục tiêu vận hành và chi phí.

## 15. Báo cáo kết quả test

Một báo cáo có thể dùng lại cần ghi:

| Nhóm | Thông tin |
|---|---|
| Test identity | Ngày giờ, người chạy, môi trường, commit, image digest |
| Workload | Endpoint mix, payload, dataset, arrival model, think time |
| Load profile | Warm-up, ramp-up, steady-state, peak, stress, recovery |
| Platform | Kubernetes version, node type/count, CNI/CSI, HPA, autoscaler |
| SLI | p50/p95/p99, success rate, error rate, throughput |
| Saturation | CPU, throttling, memory, node pressure, queue, database connections |
| Scaling | HPA desired/current replicas, Pod startup time, node provisioning time |
| Result | Mức tải cao nhất đạt SLO và saturation knee |
| Bottleneck | Thành phần giới hạn, bằng chứng metric/trace/log |
| Action | Tối ưu, cấu hình thay đổi, owner và test cần chạy lại |

Đồ thị cần thể hiện cùng trục thời gian cho offered load, achieved throughput, p95/p99, error rate, replica count, node count và queue depth. Nhờ đó có thể xác định latency tăng trước hay sau khi autoscaler thay đổi capacity.

## 16. Những lỗi thường gặp khi kiểm thử tải

**Chỉ dùng average latency.** Average che giấu tail latency. Cần xem p95/p99 và phân bố theo endpoint.

**Chỉ tăng VU mà không kiểm soát arrival rate.** Closed model có thể tự giảm tải khi hệ thống chậm. Chọn open/closed model theo traffic thực tế và báo cáo rõ.

**Test quá ngắn.** HPA, node autoscaler, cache và connection pool có thể chưa ổn định. Giữ từng bậc đủ lâu và chạy soak test riêng.

**Không kiểm tra load generator.** Generator có thể hết CPU hoặc VU trước ứng dụng, khiến throughput đo được thấp giả tạo.

**Chỉ đo Pod CPU.** Bottleneck có thể ở database, network, queue, storage hoặc connection pool.

**Bỏ qua startup time.** Replica mới chưa Ready thì chưa phục vụ traffic. Đo toàn bộ thời gian từ scale decision đến endpoint usable.

**Chỉ chạy test khi HPA bật.** Cần có baseline cố định replica để so sánh hiệu quả scaling và xác định bottleneck.

**Không kiểm soát dữ liệu và cache.** Dataset quá nhỏ hoặc cache nóng có thể tạo kết quả lạc quan; test data cần đại diện.

**Không thử recovery.** Tải giảm có thể để lại queue backlog, Pod churn hoặc node dư thừa. Cần đo thời gian trở về trạng thái ổn định.

**Coi throughput tối đa là capacity production.** Capacity vận hành phải nằm dưới saturation knee và đáp ứng SLO có headroom.

## 17. Quy trình thực hành đề xuất

Với một API stateless chạy trên Kubernetes:

1. Chọn một môi trường test có cấu hình gần production và ghi lại image/config/version.
2. Xác định SLO latency, error rate và peak traffic.
3. Xây dựng workload mix từ endpoint và dữ liệu đại diện.
4. Chạy baseline với replica cố định, thu thập metrics/traces/logs.
5. Tăng tải theo bậc và tìm mức cao nhất vẫn đạt SLO.
6. Chạy lại với HPA để đo thời gian scale-up và tác động đến latency.
7. Bật node autoscaler trong một lần test riêng để đo node provisioning lag.
8. Chạy spike test để đánh giá burst và soak test để tìm degradation dài hạn.
9. Thử mất một Pod hoặc node trong môi trường kiểm soát để đánh giá headroom.
10. Giảm tải, quan sát queue drain, scale-down và recovery.
11. So sánh kết quả, xác định bottleneck và đề xuất capacity/guardrail.
12. Chạy lại test sau khi tối ưu để xác nhận cải thiện.

Tách các lần test theo từng biến quan trọng giúp giải thích kết quả. Nếu cùng lúc thay CPU limit, HPA target, node type và database pool, sẽ khó xác định thay đổi nào tạo ra khác biệt.

## 18. Nguyên tắc vận hành

- **Đặt SLO trước khi test:** định nghĩa latency percentiles, error rate và throughput tối thiểu.
- **Mô phỏng traffic thực:** dùng endpoint mix, payload, dataset và arrival model phù hợp.
- **Đo cả offered load và achieved throughput:** biết hệ thống nhận bao nhiêu và hoàn tất bao nhiêu.
- **Theo dõi tail latency:** p95/p99 giúp phát hiện suy giảm mà average có thể che giấu.
- **Đo saturation ở mọi lớp:** Pod, node, application pool, database, network, storage và queue.
- **Tính thời gian scale-to-serve:** từ metric vượt ngưỡng đến khi Pod Ready và nhận traffic.
- **Giữ headroom:** không vận hành sát saturation knee; tính cả rollout và node failure.
- **Kiểm tra scale-in và recovery:** tránh queue backlog, Pod churn và scale oscillation.
- **Lặp lại có kiểm soát:** cố định image, config, dữ liệu, môi trường và lịch tải khi so sánh.
- **Bảo vệ hệ thống khi test:** giới hạn tải, kiểm soát dependency và có điều kiện dừng.

Đánh giá khả năng mở rộng không chỉ là tìm số request tối đa. Mục tiêu là xác định vùng tải mà dịch vụ vẫn đáp ứng SLO, hiểu bottleneck khi tiến gần saturation knee và đo được thời gian Kubernetes bổ sung capacity. Khi workload model đại diện, telemetry đầy đủ và bài test bao gồm cả scale-up, scale-down lẫn recovery, kết quả có thể dùng để chọn replica, node headroom, HPA policy và giới hạn vận hành có cơ sở.
