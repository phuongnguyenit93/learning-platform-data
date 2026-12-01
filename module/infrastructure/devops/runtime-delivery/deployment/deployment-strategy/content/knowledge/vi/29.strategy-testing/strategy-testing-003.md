# Chạy kiểm thử tải để xác minh dung lượng khi giảm hoặc thay instance

> **Chương:** Kiểm thử chiến lược  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một service có thể đáp ứng tải bình thường khi toàn bộ instance đang hoạt động nhưng suy giảm ngay khi một nhóm instance bị drain để triển khai. Kiểm thử tải trong điều kiện giảm hoặc thay instance giúp xác minh phần capacity còn lại có xử lý được traffic, dependency và các đợt retry hay không. Bài kiểm thử phải tái hiện đúng hành vi vận hành: ngừng nhận request mới, drain request đang chạy, khởi động instance thay thế, warm cache, kiểm tra readiness và đưa instance trở lại pool.

Mục tiêu không chỉ là tìm throughput tối đa. Cần xác định mức tải mà hệ thống vẫn đáp ứng SLO khi mất một phần capacity, xác định batch size an toàn, tìm bottleneck chuyển sang dependency và đặt ngưỡng pause/rollback trước khi rollout ảnh hưởng người dùng. Kết quả đo phải phản ánh workload thực, traffic distribution và thời gian hội tụ của hạ tầng.

Sau bài học, người học có thể:

- Xây dựng giả thuyết và ma trận kiểm thử cho việc drain, replace hoặc mất instance.
- Phân biệt offered load, achieved throughput, concurrency, latency và queue depth.
- Chọn mô hình open-loop hoặc closed-loop phù hợp với workload.
- Tính capacity còn lại và utilization sau khi giảm instance.
- Kiểm thử N+1/N-1, failure domain, instance không đồng nhất và traffic skew.
- Thiết kế ramp, step, spike, stress và soak test có kiểm soát.
- Theo dõi SLI/SLO, tài nguyên instance, load balancer và dependency.
- Phát hiện retry amplification, cache cold start, connection churn và queue buildup.
- Thiết lập quality gate để tiếp tục, pause hoặc abort rollout.
- Đọc kết quả và chuyển thành batch size, capacity plan và runbook triển khai.

## 1. Câu hỏi mà bài kiểm thử cần trả lời

Trước khi chạy load test, xác định quyết định vận hành mà kết quả sẽ hỗ trợ. Một bài test tốt trả lời được các câu hỏi định lượng:

1. Khi drain một instance, các instance còn lại có nhận được traffic mà vẫn đáp ứng SLO không?
2. Có thể drain bao nhiêu instance cùng lúc trong một zone hoặc toàn fleet?
3. Khi instance mới khởi động, bao lâu thì nó thật sự Ready và có thể nhận traffic?
4. Tải chuyển giao có làm database, cache, broker hoặc external API quá tải không?
5. Load balancer có phân phối traffic theo cách dự đoán không?
6. Retry, reconnect, cache miss hoặc session affinity có làm tải thực tăng thêm không?
7. Nếu một instance khác lỗi trong khi rollout, fleet còn đủ capacity không?
8. Sau mỗi batch cần chờ bao lâu để xác nhận hệ thống ổn định?
9. Ngưỡng nào khiến rollout phải pause hoặc rollback?
10. Cần thêm bao nhiêu capacity tạm thời và chi phí tương ứng là bao nhiêu?

### 1.1. Giả thuyết kiểm thử

Viết giả thuyết có thể đo lường, ví dụ:

> Với 8 instance đang xử lý 2.400 request/giây, drain một instance sẽ giữ p99 dưới 300 ms, error rate dưới 0,5% và database connection utilization dưới 70%. Khi drain đồng thời hai instance, hệ thống có thể vượt ngưỡng latency; vì vậy batch production không vượt quá một instance cho tới khi có thêm capacity.

Giả thuyết nên chỉ rõ:

- Workload và cửa sổ tải được dùng.
- Số instance khỏe ban đầu và số instance bị drain.
- SLO/threshold cần đạt.
- Dependency cần quan sát.
- Thời gian ramp, drain, warmup và bake window.
- Điều kiện dừng và người có quyền quyết định.

Không dùng câu “hệ thống chịu được tải cao” làm tiêu chí vì không xác định được mức tải, thời gian và chất lượng dịch vụ.

## 2. Phân biệt các đại lượng tải

Load test dễ bị diễn giải sai nếu trộn lẫn tốc độ client gửi request, tốc độ server hoàn tất request và số request đang chờ.

| Đại lượng | Ý nghĩa | Cách dùng |
|---|---|---|
| Offered load / arrival rate | Số request hoặc job client cố gắng gửi mỗi giây | Đại diện nhu cầu đến hệ thống |
| Achieved throughput | Số request/job hoàn tất mỗi giây | Cho biết hệ thống thực sự xử lý được bao nhiêu |
| Concurrency / in-flight | Số request đang được xử lý đồng thời | Cho biết áp lực lên thread, connection và memory |
| Response time | Thời gian từ gửi đến nhận response | Đánh giá trải nghiệm request |
| Queue depth | Số request/job đang chờ | Phát hiện backlog |
| Queue age | Tuổi của request/job cũ nhất đang chờ | Phát hiện backlog gây trễ nghiệp vụ |
| Utilization | Mức dùng một resource so với năng lực đo được | Tìm headroom và saturation |
| Error/timeout rate | Tỷ lệ request không thành công | Đánh giá độ tin cậy |

Offered load có thể cao hơn achieved throughput khi hệ thống bị nghẽn. Nếu chỉ nhìn số request hoàn tất, một hệ thống từ chối hoặc timeout nhiều request có thể trông như đã giảm tải thành công.

### 2.1. Latency cần xem phân vị

Trung bình (mean) có thể che giấu một nhóm request rất chậm. Theo dõi ít nhất p50, p95 và p99; với hệ thống nhạy cảm có thể cần p99.9. Gắn latency với endpoint, request class, zone và release cohort.

Không cộng các percentile của nhiều service để suy ra percentile end-to-end. Nếu cần latency tổng, đo trực tiếp ở điểm vào hệ thống hoặc dùng trace để phân tích từng span.

### 2.2. Định luật Little

Trong trạng thái ổn định, định luật Little mô tả quan hệ giữa concurrency, throughput và thời gian ở trong hệ thống:

\[
N = \lambda W
\]

Trong đó:

- \(N\): số request trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình, request/giây.
- \(W\): thời gian trung bình, giây.

Ví dụ, nếu một instance xử lý 100 req/s với thời gian response trung bình 0,1 giây, số request in-flight trung bình xấp xỉ 10. Nếu response time tăng lên 0,3 giây trong khi throughput vẫn là 100 req/s, concurrency trung bình tăng lên khoảng 30. Thread pool, memory hoặc connection pool có thể cạn trước khi CPU chạm 100%.

## 3. Open-loop và closed-loop load model

### 3.1. Closed-loop

Trong mô hình closed-loop, virtual user gửi request tiếp theo sau khi request trước hoàn tất. Khi server chậm, tốc độ gửi request tự giảm.

Ưu điểm:

- Mô phỏng người dùng chờ response rồi mới thao tác tiếp.
- Dễ kiểm soát số virtual user/concurrency.
- Phù hợp với luồng tương tác tuần tự.

Hạn chế:

- Khi hệ thống chậm, offered load giảm theo; test có thể không tạo đủ áp lực để thấy mức nghẽn thật.
- Có nguy cơ che giấu overload vì client tự chậm lại.

### 3.2. Open-loop

Trong mô hình open-loop, client phát request theo arrival rate đã định, không đợi request trước hoàn tất mới lên lịch request tiếp theo.

Ưu điểm:

- Giữ offered load ổn định khi server bắt đầu chậm.
- Phù hợp để mô phỏng traffic đến từ người dùng, event stream hoặc upstream service.
- Phát hiện được điểm mà achieved throughput không còn theo kịp offered load.

Hạn chế:

- Nếu không giới hạn concurrency, test generator có thể tạo backlog quá lớn.
- Cần kiểm soát request timeout, queue ở client và tài nguyên máy phát tải.

### 3.3. Chọn mô hình theo mục tiêu

| Workload | Mô hình gợi ý | Điều cần chú ý |
|---|---|---|
| API nhận request độc lập | Open-loop arrival rate | Giữ offered load ổn định khi latency tăng |
| Web journey tuần tự | Closed-loop hoặc user journey model | Think time và tỷ lệ thao tác |
| Queue consumer | Producer rate cố định + đo consumer throughput | Queue age, lag và backpressure |
| gRPC/WebSocket | Connection/concurrency model | Connection lifetime và drain behavior |
| Batch job | Fixed input volume và concurrency cap | Processing time, retry và idempotency |
| Mixed workload | Kết hợp arrival rate và user/session model | Giữ đúng tỷ trọng request class |

Không có một mô hình phù hợp cho mọi bài test. Ghi rõ test đang giữ cố định arrival rate, concurrency hay số user để người đọc hiểu kết quả.

## 4. Xây dựng baseline capacity

Baseline là kết quả đo khi fleet ở trạng thái bình thường, trước khi drain hoặc thay instance. Không nên lấy capacity tối đa từ một lần benchmark ngắn làm capacity vận hành.

### 4.1. Sustainable capacity tại SLO

Với mỗi instance hoặc nhóm instance tương đương, đo mức throughput cao nhất vẫn giữ được:

- p95/p99 latency trong SLO.
- Error và timeout rate dưới threshold.
- CPU, memory, network và disk không saturation kéo dài.
- Connection pool còn headroom.
- Queue không tăng liên tục.
- Dependency vẫn trong quota và latency mục tiêu.

Đó là sustainable capacity \(C\) dùng để lập kế hoạch rollout. Peak throughput khi latency vượt SLO không được xem là capacity an toàn.

### 4.2. Baseline cần ghi

- Số instance khỏe và instance type/size.
- Offered load, achieved throughput và request mix.
- Per-instance traffic, utilization và capacity.
- p50/p95/p99 latency và error rate.
- CPU, memory/GC, network, disk và file descriptor.
- Active connection, thread pool và connection pool.
- Database QPS/connection/lock, cache hit, broker lag và external API quota.
- Load balancer target health, weight và routing mode.
- Version ứng dụng, config revision, feature flags và schema version.
- Thời điểm, zone/region và trạng thái autoscaler.

### 4.3. Đo nhiều lần

Chạy baseline nhiều lần ở các cửa sổ tải đại diện. Ghi nhận biến động theo giờ/ngày, tenant, endpoint và zone. Nếu baseline dao động lớn, tìm nguyên nhân trước khi dùng một giá trị duy nhất để tính batch size.

## 5. Tính capacity khi giảm instance

Với fleet đồng nhất, đặt:

- \(N\): số instance khỏe trước khi drain.
- \(b\): số instance bị drain trong batch.
- \(L\): tổng offered load.
- \(C\): sustainable capacity của một instance tại SLO.
- \(u_0=L/(NC)\): utilization ban đầu.
- \(u_{target}\): utilization mục tiêu tối đa sau khi drain.

Khi tải phân phối đều, utilization sau khi drain xấp xỉ:

\[
u_1 = u_0\frac{N}{N-b}
\]

Giới hạn batch lý thuyết để không vượt \(u_{target}\):

\[
b \leq N\left(1-\frac{u_0}{u_{target}}\right)
\]

Nếu cần chịu thêm một instance lỗi trong khi batch đang drain:

\[
u_{failure}=u_0\frac{N}{N-b-1}
\]

Đây là mô hình lý tưởng. Kết quả phải được kiểm tra bằng tải per-instance, routing weight, dependency và failure domain.

### 5.1. Ví dụ fleet đồng nhất

Giả sử có 8 instance, mỗi instance có sustainable capacity 600 req/s tại SLO. Tổng offered load là 2.400 req/s:

\[
u_0=\frac{2400}{8\times600}=50\%
\]

| Số instance drain \(b\) | Instance còn lại | Load mỗi instance | Utilization |
|---:|---:|---:|---:|
| 0 | 8 | 300 req/s | 50,0% |
| 1 | 7 | 342,9 req/s | 57,1% |
| 2 | 6 | 400 req/s | 66,7% |
| 3 | 5 | 480 req/s | 80,0% |

Nếu target utilization là 75%, batch 2 đạt theo mô hình lý tưởng, batch 3 vượt ngưỡng.

Nếu yêu cầu chịu thêm một instance bất ngờ lỗi:

- Batch 1: \(50\% \times 8/6 = 66,7\%\).
- Batch 2: \(50\% \times 8/5 = 80\%\).

Với mục tiêu 75% và yêu cầu dự phòng thêm một lỗi, batch 1 phù hợp hơn.

### 5.2. Fleet không đồng nhất

Với instance \(i\), gọi \(c_i\) là capacity tại SLO và \(l_i\) là tải hiện tại. Khi drain một tập \(B\), tổng tải rời pool là:

\[
R_B=\sum_{j\in B}l_j
\]

Nếu instance còn lại \(i\) nhận tỷ trọng \(w_i\) của tải chuyển giao:

\[
l'_i=l_i+w_iR_B
\]

\[
u'_i=\frac{l'_i}{c_i}
\]

Tổng các \(w_i\) bằng 1. Kiểm tra từng instance, không chỉ utilization trung bình fleet.

Ví dụ: instance lớn có thể nhận 40% traffic chuyển, hai instance nhỏ mỗi máy nhận 30%. Nếu routing thực tế là sticky session hoặc least-connections, \(w_i\) phải được lấy từ metric/traffic log thay vì giả định.

### 5.3. Kiểm tra theo zone và failure domain

Tính capacity riêng cho từng zone, rack, shard hoặc nhóm có dependency chung. Tổng capacity region đủ không đảm bảo một zone còn lại nhận được traffic khi zone khác bị drain. Kiểm tra:

- Load balancer có cross-zone routing không?
- Có giới hạn cross-zone bandwidth hoặc egress không?
- Database/cache/broker có replica theo zone không?
- Có quorum hoặc số replica tối thiểu cần giữ không?
- Autoscaler có thể thêm capacity ở zone còn lại không?

## 6. Thiết kế ma trận kịch bản kiểm thử

Một bài test xác minh rollout cần nhiều kịch bản, không chỉ chạy tải cao trong trạng thái fleet đầy đủ.

| Kịch bản | Thay đổi capacity | Mục đích |
|---|---|---|
| Baseline | Không thay đổi | Xác định đường chuẩn |
| Drain 1 instance | Giảm một target | Kiểm tra batch nhỏ nhất |
| Drain batch dự kiến | Giảm theo batch production | Xác minh quy trình phát hành |
| Drain batch tối đa | Giảm capacity tới giới hạn dự kiến | Tìm biên an toàn |
| Replace/cold start | Dừng cũ, tạo mới, warmup | Đo thời gian capacity quay lại |
| Instance failure bất ngờ | Mất thêm một target | Kiểm tra N+1/N-1 |
| Zone/failure-domain loss | Mất nhóm target cùng domain | Kiểm tra khả năng failover |
| Retry/reconnect spike | Tăng retry hoặc reconnect có kiểm soát | Tìm retry amplification |
| Cache cold | Bỏ cache hoặc warm cache chậm | Đo downstream load |
| Rollback | Chuyển lại artifact/config trước | Đo khả năng phục hồi và compatibility |
| Soak sau rollout | Giữ tải lâu sau khi thay instance | Phát hiện leak, backlog và drift |

Không cần chạy mọi kịch bản cùng lúc. Ưu tiên baseline, batch dự kiến, batch tối đa, replacement/cold start và failure bổ sung. Kịch bản zone loss hoặc stateful failover phải dùng môi trường có thiết kế phù hợp.

### 6.1. Tách biến để biết nguyên nhân

Không đồng thời thay image, cấu hình, số instance, database version và routing trong một lần test nếu mục tiêu là tìm capacity limit. Thay đổi quá nhiều biến khiến khó xác định nguyên nhân. Sau khi kiểm thử từng yếu tố, mới chạy một scenario tích hợp giống release thật.

### 6.2. Control group và candidate

Nếu kiểm thử Canary hoặc thay instance theo cohort, giữ một nhóm stable có cùng workload và điều kiện môi trường để so sánh. Ghi release ID, instance type, zone và routing weight. Đảm bảo nhóm candidate đủ lớn và đủ request để kết luận có ý nghĩa.

## 7. Các profile load test

### 7.1. Ramp test

Tăng offered load từ thấp lên cao theo từng bước. Dùng để tìm ngưỡng mà latency/error bắt đầu tăng nhanh và xác định sustainable capacity.

Ramp cần đủ chậm để hệ thống ổn định ở từng mức. Nếu ramp quá nhanh, kết quả có thể phản ánh startup/transient thay vì steady state.

### 7.2. Step test

Giữ tải ở một mức, sau đó tăng/giảm theo nấc. Phù hợp để so sánh:

- Fleet đầy đủ.
- Drain một instance.
- Drain hai instance.
- Fleet sau khi instance thay thế Ready.

Giữ cùng request mix và thời gian quan sát giữa các nấc.

### 7.3. Spike test

Tăng tải nhanh trong thời gian ngắn để kiểm tra burst, autoscaler, queue và rate limiter. Spike không thay thế soak test; nó kiểm tra phản ứng trước thay đổi đột ngột.

### 7.4. Stress test

Tăng tải vượt mức dự kiến để xác định điểm saturation và cách hệ thống suy giảm. Chỉ chạy trong môi trường có giới hạn blast radius, dữ liệu thử nghiệm và dependency được kiểm soát.

### 7.5. Soak test

Giữ tải ổn định trong thời gian dài để phát hiện memory leak, connection leak, queue accumulation, log/disk growth, token expiry và các vấn đề chỉ xuất hiện sau nhiều giờ.

### 7.6. Replacement/cold-start test

Đo từ lúc target cũ ngừng nhận traffic tới khi target mới:

1. Instance/VM/Pod được tạo.
2. OS/container khởi động.
3. Agent đăng ký và nhận cấu hình.
4. Image/package được tải và process khởi động.
5. Readiness đạt.
6. Cache được warm.
7. Load balancer đưa target vào pool.
8. Traffic đạt mức ổn định.

Tách thời gian provisioning, boot, startup, readiness và warmup. Chỉ nhìn thời điểm instance chuyển sang Running sẽ đánh giá thấp thời gian capacity thực sự trở lại.

## 8. An toàn khi chạy kiểm thử

Load test có thể tạo chi phí, làm cạn quota hoặc ảnh hưởng hệ thống dùng chung. Trước khi chạy:

- Ưu tiên staging/load-test environment có topology và quota gần production.
- Dùng test account, test tenant và dữ liệu giả lập.
- Xác nhận quyền chạy test, cửa sổ thời gian và người trực.
- Giới hạn arrival rate, concurrency, duration và số generator.
- Xác định hard stop nếu error, latency hoặc dependency vượt threshold.
- Không gửi email, thanh toán, SMS hoặc side effect thật nếu chưa có sandbox.
- Không xóa dữ liệu, reset database hoặc revoke credential production để tạo tình huống test.
- Kiểm tra autoscaler, quota cloud, IP pool, registry và database có đủ giới hạn.
- Có cách dừng generator và drain test traffic nhanh chóng.

Nếu cần kiểm thử trên production, phải có kế hoạch riêng được phê duyệt, giới hạn traffic, target, thời gian và blast radius. Không mặc định rằng một lệnh load test an toàn chỉ vì nó không sửa source code.

### 8.1. Kiểm tra máy phát tải

Generator cũng có thể trở thành bottleneck. Theo dõi CPU, memory, network, open file descriptor, socket limit và achieved arrival rate trên generator. Dùng nhiều generator nếu cần, đồng bộ clock và tránh gửi toàn bộ traffic từ một điểm mạng khác hẳn người dùng thực.

Nếu generator không giữ được offered load dự kiến, test không đủ điều kiện để kết luận capacity server.

### 8.2. Tránh coordinated omission

Nếu generator chỉ gửi request tiếp theo sau khi response trước hoàn tất, khi server chậm nó sẽ gửi ít request hơn và bỏ qua những khoảng thời gian mà người dùng thực vẫn tiếp tục tạo request. Đây là coordinated omission. Dùng open-loop hoặc công cụ có cơ chế ghi nhận latency theo lịch gửi dự kiến để không đánh giá thấp tail latency.

## 9. Instrumentation và telemetry

Để giải thích vì sao test pass/fail, cần thu thập telemetry đồng bộ theo timestamp và release cohort.

### 9.1. Client/load generator

- Scheduled/offered requests.
- Started/completed requests.
- Achieved RPS và dropped/queued requests.
- p50/p95/p99 latency.
- HTTP/gRPC status, timeout và connection reset.
- Retry count, request ID và workload class.
- Generator CPU/network và event loop lag.

### 9.2. Instance/host/container

- CPU usage, throttling, run queue.
- Memory working set, RSS, GC pause, OOM/restart.
- Network throughput, packet drop, retransmit và conntrack.
- Disk IOPS, throughput, latency và queue depth.
- Open file descriptors, threads, sockets và connection pool.
- Per-instance RPS, active request, error và latency.
- Boot/startup/readiness/warmup timestamps.

### 9.3. Load balancer và routing

- Target health và trạng thái draining.
- Request/connection count theo target.
- Routing weight và zone.
- Connection drain duration.
- Sticky session distribution.
- Reset, retry và target deregistration delay.
- Traffic share stable/candidate.

### 9.4. Dependency

- Database connection, QPS, lock wait, CPU, IOPS và replication lag.
- Cache hit ratio, eviction, miss và reconnect.
- Broker connection, consumer lag, rebalance và DLQ.
- External API quota, rate limit và latency.
- DNS, service discovery, TLS handshake và certificate errors.

### 9.5. Application/SLO

- Request success/error rate.
- p95/p99 end-to-end latency.
- Business transaction success.
- Duplicate, rejected hoặc abandoned operation.
- Queue age và completion time.
- SLI theo release ID, zone và instance cohort.

Không chỉ gắn metric theo hostname nếu fleet lớn đến mức cardinality vượt khả năng monitoring. Dùng aggregate metric cho dashboard và log/trace/inventory để truy vấn target cụ thể.

## 10. Ví dụ kiểm thử bằng k6

Ví dụ dưới đây dùng open-loop arrival rate để giữ tốc độ request trong khi server có thể chậm lại. Endpoint và threshold chỉ là ví dụ; thay bằng API staging, SLO và request mix thật.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady_load: {
      executor: 'constant-arrival-rate',
      rate: 300,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 100,
      maxVUs: 400,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.005'],
    http_req_duration: ['p(95)<250', 'p(99)<400'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const response = http.get(__ENV.BASE_URL + '/api/catalog', {
    tags: { workload: 'catalog-read' },
  });

  check(response, {
    'status is 200': (r) => r.status === 200,
  });
}
~~~

Ví dụ là load-test skeleton cho một endpoint đọc nghiệp vụ; thay path bằng endpoint read-only đại diện của staging. Một endpoint duy nhất vẫn không đại diện đầy đủ cho request mix production. Tạo nhiều scenario theo tỷ trọng read/write/search/checkout/job và dùng test data phù hợp.

### 10.1. Chạy test theo profile

~~~bash
k6 run -e BASE_URL=https://staging.example.test load-test.js
~~~

Chạy cùng một profile ở các trạng thái:

- Fleet đầy đủ.
- Đã drain một target.
- Đã drain batch dự kiến.
- Đã tạo instance thay thế nhưng chưa warm cache.
- Instance mới Ready và đã nhận traffic.

Lưu kết quả riêng từng scenario, không ghi đè file kết quả của lần trước.

### 10.2. Phân biệt lỗi ứng dụng và lỗi generator

Nếu k6 báo dropped iterations, kiểm tra VU allocation và tài nguyên generator trước khi kết luận server không đủ capacity. Nếu HTTP timeout tăng nhưng generator cũng CPU saturation, kết quả không đủ tin cậy. Scale generator hoặc giảm profile rồi chạy lại.

### 10.3. Thêm request mix

Với API nghiệp vụ, dùng data file hoặc fixture được chuẩn bị trước; không tạo user/payment thật. Gắn tag theo operation và cohort để so sánh. Đảm bảo test không vô tình gọi endpoint ghi dữ liệu không idempotent hoặc tạo side effect không thể dọn.

## 11. Quy trình thực hiện một bài kiểm thử drain/replace

### 11.1. Chuẩn bị

1. Chọn service và môi trường test.
2. Xác định baseline capacity và SLO.
3. Xác định instance/zone sẽ drain.
4. Xác minh load balancer, session và connection draining.
5. Kiểm tra dependency quota, autoscaler và test data.
6. Thiết lập dashboard, alert, hard stop và người quan sát.
7. Đồng bộ release/config/feature flag giữa test và inventory.

### 11.2. Baseline

1. Chạy warmup đủ lâu để cache và connection ổn định.
2. Tăng offered load tới mức mục tiêu.
3. Giữ tải steady-state.
4. Ghi throughput, latency, error, per-instance utilization và dependency.
5. Xác nhận generator giữ được arrival rate dự kiến.

### 11.3. Drain một instance

1. Đánh dấu target draining hoặc giảm routing weight về 0.
2. Ngừng connection/request mới.
3. Cho in-flight request drain trong giới hạn.
4. Theo dõi tải thực chuyển sang từng instance còn lại.
5. Ghi latency, error, CPU, connection pool và dependency.
6. Giữ tải đủ lâu để thấy steady state sau chuyển giao.

### 11.4. Replace instance

1. Tạo instance/Pod thay thế theo release candidate.
2. Đo provisioning, boot, agent registration và application startup.
3. Xác minh release ID, config revision và secret reference.
4. Chờ readiness và warmup.
5. Đưa target vào pool với weight nhỏ hoặc theo policy.
6. Tăng traffic nếu health gate đạt.
7. Đo tải và SLO khi fleet trở về đủ capacity.

### 11.5. Tăng batch có kiểm soát

Chỉ thử batch tiếp theo khi:

- Batch trước đã hoàn tất và target mới được xác minh.
- Metric đã ổn định qua bake window.
- Capacity sau batch kế tiếp vẫn đạt target.
- Dependency còn headroom.
- Failure reserve theo policy vẫn được đáp ứng.
- Không có telemetry gap hoặc target unknown.

Không tăng batch chỉ vì test trước không xuất hiện HTTP 500. Latency, timeout, queue age và business success cũng phải đạt.

## 12. Kiểm thử theo từng chiến lược triển khai

### 12.1. Recreate

Recreate dừng nhóm instance cũ rồi tạo nhóm mới. Kiểm thử cần xác định:

- Khoảng thời gian không có capacity phục vụ.
- Có maintenance window hoặc fallback path không.
- Tốc độ provisioning và startup của toàn bộ instance mới.
- Dependency chịu được reconnect đồng loạt không.
- Cache cold và session loss ảnh hưởng tới latency/availability ra sao.
- Nếu instance mới không Ready, khả năng khôi phục nhóm cũ thế nào.

Không giả định downtime chỉ bằng thời gian boot. Tính cả drain, stop, provision, startup, readiness, warmup và routing convergence.

### 12.2. Rolling Update

Rolling Update thay instance theo từng batch. Kiểm thử tập trung vào:

- Load chuyển sang instance còn lại trong từng batch.
- Batch size tối đa theo capacity và failure reserve.
- Số instance Ready/Available trong quá trình rollout.
- Pod/VM mới có schedule/provision kịp không.
- Instance cũ drain bao lâu và có giữ tài nguyên không.
- Mixed-version compatibility và dependency connection.

### 12.3. Blue-Green

Blue-Green giữ hai môi trường song song rồi chuyển traffic. Kiểm thử:

- Capacity của green có đủ cho toàn bộ traffic khi cutover không.
- Blue có thể tiếp tục phục vụ khi green thất bại không.
- Database, session, cache và message contract tương thích giữa hai màu không.
- Cutover/rollback routing mất bao lâu.
- Active connection, DNS TTL và client cache có khiến traffic còn ở blue không.
- Chi phí chạy hai fleet và dependency trong thời gian overlap.

### 12.4. Canary

Canary đưa một phần traffic vào candidate. Kiểm thử:

- Candidate nhận đúng tỷ lệ traffic dự kiến không.
- Traffic mix của candidate có đại diện stable không.
- Per-candidate capacity và dependency load ra sao.
- Metric đủ sample để đánh giá error/latency không.
- Weighted routing có thực sự theo request hay connection không.
- Khi pause/abort, traffic có trở lại stable và candidate có drain an toàn không.

Tỷ lệ replica không đồng nghĩa tỷ lệ request. Dùng actual request share từ load balancer/gateway để đánh giá exposure.

## 13. Quality gate và quyết định tiếp tục

Thiết kế gate trước khi test để tránh chọn threshold sau khi đã thấy kết quả.

### 13.1. Các lớp gate

| Lớp | Ví dụ điều kiện | Hành động nếu không đạt |
|---|---|---|
| Generator | Offered rate đạt, dropped iteration bằng 0 | Sửa generator rồi chạy lại |
| Capacity | Utilization per-instance dưới target | Giảm batch hoặc pre-scale |
| Latency | p95/p99 trong SLO | Pause, tìm bottleneck |
| Reliability | Error/timeout dưới threshold | Pause hoặc abort theo severity |
| Dependency | DB/cache/broker/external quota còn headroom | Giảm concurrency hoặc điều chỉnh dependency |
| Queue | Queue age/lag không tăng liên tục | Giảm producer/drain rate |
| Health | Target mới Ready và runtime release đúng | Không tăng traffic |
| Business | Transaction success và invariant đạt | Abort/rollback theo runbook |

### 13.2. Warning, pause và abort

- **Warning:** metric tiến gần threshold nhưng còn trong SLO. Giảm tốc độ, kéo dài bake window và tăng quan sát.
- **Pause/Hold:** thiếu headroom, telemetry không đủ, target unknown, queue tăng hoặc dependency gần quota. Không bắt đầu batch tiếp theo.
- **Abort/Rollback:** hard SLO/business invariant bị vi phạm và có bằng chứng candidate/release liên quan. Chuyển traffic hoặc rollback theo compatibility plan.

Không dùng một ngưỡng CPU chung cho mọi service. Threshold cần dựa trên baseline, load test và error budget.

### 13.3. Mẫu quyết định

~~~yaml
release_gate:
  release_id: checkout-v18
  environment: staging
  batch:
    targets: 1
    healthy_before: 8
    healthy_after: 7
  workload:
    offered_rps: 2400
    achieved_rps: 2398
  slis:
    p95_ms: 180
    p99_ms: 260
    error_rate: 0.001
    business_success_rate: 0.998
  capacity:
    max_instance_utilization: 0.68
    target_utilization: 0.75
  dependencies:
    database_connection_utilization: 0.62
    queue_age_seconds: 1.8
  decision: PROMOTE
  owner: release-owner
  evidence_ref: test-run-2026-11-30-01
~~~

Các số liệu trên chỉ là ví dụ. Gate thực tế cần có thời điểm đo, cửa sổ thống kê, sample count và link tới dashboard/raw result. Một giá trị trung bình không đủ để đánh giá tail latency hoặc sample nhỏ.

## 14. Đọc kết quả và tìm bottleneck

### 14.1. Offered load giữ nguyên nhưng throughput giảm

Đây là dấu hiệu hệ thống không theo kịp nhu cầu. Kiểm tra queue, timeout, dropped request, thread pool, CPU throttling và dependency. Đừng diễn giải throughput thấp là “server đã giảm tải”.

### 14.2. CPU còn thấp nhưng latency tăng

Có thể bottleneck nằm ở:

- Database lock/connection pool.
- External API rate limit.
- Network retransmit hoặc DNS.
- Thread/worker pool exhausted.
- Disk I/O hoặc synchronous logging.
- Queue wait hoặc distributed lock.

Đối chiếu trace và wait-time metric, không chỉ xem CPU.

### 14.3. CPU cao sau khi drain

So sánh per-instance load và request mix. Nếu một target nhận traffic vượt weight dự kiến, kiểm tra sticky session, connection balancing, target health và load balancer algorithm. Cân nhắc giảm batch hoặc thêm capacity.

### 14.4. Cache miss và database load tăng

Instance mới có cache lạnh hoặc request được chuyển sang shard/zone khác. Đo hit ratio, warmup request, DB QPS và query latency. Có thể warm cache trước khi tăng traffic, nhưng giới hạn warmup concurrency để không gây spike.

### 14.5. Error tăng sau khi instance mới vào pool

Kiểm tra:

- Image/package digest và startup log.
- Config/secret revision.
- Readiness probe có phản ánh dependency cần thiết không.
- TLS/certificate/clock.
- Database/schema compatibility.
- Runtime version và feature flag.
- Target routing có gửi request tới instance trước khi warmup xong không.

## 15. Tính thời gian và chi phí kiểm thử

### 15.1. Thời gian phục hồi capacity

Tách thời gian thành:

\[
T_{restore}=T_{provision}+T_{boot}+T_{agent}+T_{startup}+T_{ready}+T_{warm}+T_{route}
\]

Các bước có thể chồng lấp, vì vậy công thức là khung phân tích chứ không nhất thiết cộng cơ học mọi duration. Đo timestamp thực tế từng bước và xác định bước nằm trên critical path.

### 15.2. Chi phí test và surge

Chi phí bổ sung có thể ước lượng:

\[
Cost_{extra}=Instances_{extra}\times Duration_{hours}\times Price_{per\ instance-hour}
\]

Cộng thêm disk, IP, load balancer, data transfer, test generator, monitoring, license và chi phí dependency. Nếu chạy nhiều profile hoặc soak test dài, tính cả chi phí môi trường test.

### 15.3. So sánh batch nhỏ và batch lớn

Batch nhỏ:

- Giảm tải chuyển giao và blast radius.
- Tạo nhiều khoảng bake/verification.
- Có thể kéo dài thời gian chạy song song hai version và chi phí nhân công.

Batch lớn:

- Có thể rút ngắn số vòng triển khai.
- Tăng tải dồn lên instance còn lại và dependency.
- Tăng rủi ro phải rollback nhiều target cùng lúc.

Chọn batch theo expected impact và SLO, không chỉ theo chi phí VM-hour.

## 16. Runbook kiểm thử tải cho release

1. **Xác định mục tiêu:** ghi giả thuyết, workload, SLO và quyết định cần hỗ trợ.
2. **Chốt phạm vi:** service, environment, zone, target list, release/config revision.
3. **Kiểm tra an toàn:** test data, quota, dependency, hard stop và người trực.
4. **Đo baseline:** offered/achieved load, per-instance capacity, SLI và dependency.
5. **Tính batch:** mô hình đồng nhất, heterogeneous và failure reserve.
6. **Chuẩn bị generator:** xác minh offered rate, clock, network và resource.
7. **Chạy baseline profile:** ramp tới tải mục tiêu rồi giữ steady-state.
8. **Drain batch:** loại target khỏi traffic, theo dõi in-flight và routing.
9. **Đo degraded state:** giữ cùng offered load và request mix, quan sát SLI/resource/dependency.
10. **Replace target:** đo provision/boot/startup/ready/warm/route.
11. **Kiểm tra recovery:** xác minh runtime release và application health.
12. **Thử failure reserve:** mô phỏng thêm một target failure nếu policy yêu cầu.
13. **Đánh giá gate:** PROMOTE/HOLD/PAUSE/ABORT dựa trên evidence.
14. **Lưu kết quả:** raw data, dashboard, test profile, release ID, target list và quyết định.
15. **Cập nhật kế hoạch:** batch size, pre-scale, threshold, runbook và capacity forecast.

## 17. Bài thực hành: xác minh capacity khi giảm hoặc thay instance

Thực hiện trong staging hoặc load-test environment có giới hạn. Không drain production để hoàn thành bài tập.

1. **Chọn service.** Dùng API stateless có ít nhất 6 instance hoặc một mô hình giả lập tương đương.
2. **Xác định SLO.** Chọn p95/p99 latency, error rate và business success threshold.
3. **Đo baseline.** Chạy load test với request mix cố định; ghi offered/achieved RPS và per-instance utilization.
4. **Ước lượng capacity.** Xác định sustainable capacity tại SLO, không dùng peak benchmark.
5. **Tính batch size.** Tính utilization khi drain 1, 2 và 3 instance; thêm kịch bản một instance lỗi bất ngờ.
6. **Chạy baseline profile.** Ramp tới tải mục tiêu và giữ steady state.
7. **Drain một instance.** Ngừng traffic mới, theo dõi connection drain và tải chuyển sang target còn lại.
8. **Giữ offered load.** Xác minh generator không giảm tốc độ khi server chậm.
9. **Đo degraded state.** So sánh latency, error, CPU, memory, DB connection, cache hit và queue age với baseline.
10. **Replace instance.** Tạo target mới, đo provisioning/startup/readiness/warmup và kiểm tra release/config.
11. **Đưa traffic trở lại.** Tăng routing weight theo bước và quan sát metric.
12. **Thử batch thứ hai.** Chỉ tiếp tục khi gate batch đầu đạt; nếu không, pause và ghi nguyên nhân.
13. **Thử failure reserve.** Trong môi trường an toàn, mô phỏng thêm một target mất khả năng phục vụ.
14. **Soak test.** Giữ tải sau khi fleet ổn định để phát hiện queue/leak/connection issue.
15. **Báo cáo.** So sánh dự báo với thực tế, chọn batch tối đa và đề xuất capacity/runbook.

### 17.1. Bảng kết quả

| Chỉ số | Baseline | Drain 1 | Drain batch | Replace/warm | Sau recovery |
|---|---:|---:|---:|---:|---:|
| Healthy instances | … | … | … | … | … |
| Offered RPS | … | … | … | … | … |
| Achieved RPS | … | … | … | … | … |
| p95 latency | … | … | … | … | … |
| p99 latency | … | … | … | … | … |
| Error/timeout rate | … | … | … | … | … |
| Max per-instance utilization | … | … | … | … | … |
| CPU throttling | … | … | … | … | … |
| Memory/GC/OOM | … | … | … | … | … |
| DB connection/QPS | … | … | … | … | … |
| Cache hit ratio | … | … | … | … | … |
| Queue depth/oldest age | … | … | … | … | … |
| Retry/reconnect rate | … | … | … | … | … |
| Target health | … | … | … | … | … |
| Release/config verified | … | … | … | … | … |
| Gate decision | … | … | … | … | … |

### 17.2. Tiêu chí hoàn thành

- Người học xác định được sustainable capacity tại SLO.
- Tính đúng utilization khi drain batch và khi có thêm một instance failure.
- Giữ offered load đúng profile trong suốt test.
- Phân biệt được throughput giảm với offered load giảm.
- Đo được thời gian từ instance replacement tới khi nhận traffic ổn định.
- Nhận diện được ít nhất một bottleneck ở instance hoặc dependency.
- Đưa ra batch size và quality gate có căn cứ từ số đo.
- Lưu kết quả đủ để người khác tái lập và review.

## 18. Checklist trước khi phê duyệt rollout dựa trên load test

- [ ] Mục tiêu, giả thuyết, workload mix và SLO đã được ghi rõ.
- [ ] Baseline đo trong cửa sổ đại diện và lặp lại đủ lần.
- [ ] Sustainable capacity được xác định tại SLO.
- [ ] Open-loop/closed-loop model phù hợp và được ghi rõ.
- [ ] Generator giữ được offered rate, không bị saturation.
- [ ] Coordinated omission và dropped iteration đã được kiểm tra.
- [ ] Kịch bản drain, replace, cold start và failure reserve đã được chạy.
- [ ] Per-instance traffic/capacity và routing weights đã được quan sát.
- [ ] Capacity từng zone/failure domain đủ sau batch.
- [ ] Database, cache, broker và external API còn headroom.
- [ ] Connection draining, sticky session, retry và cache warmup được kiểm tra.
- [ ] p95/p99, error, business success và queue age đạt gate.
- [ ] Instance mới được xác minh release/config/secret revision trước khi nhận traffic.
- [ ] Warning/pause/abort threshold có owner và runbook.
- [ ] Batch size production không vượt giới hạn đã kiểm thử có margin.
- [ ] Test data, quota, blast radius và hard stop được kiểm soát.
- [ ] Raw result, dashboard, release ID và target list được lưu.

**Nguyên tắc vận hành:** load test chỉ có giá trị khi mô phỏng đúng offered load, traffic distribution và trạng thái capacity sau khi drain/replace. Đo cả instance lẫn dependency, giữ SLO và business outcome làm tiêu chí, sau đó chọn batch size có headroom cho biến động và failure reserve. Không tiếp tục rollout chỉ vì lệnh deploy thành công; hãy đợi capacity, health và release identity được xác minh bằng số liệu.
