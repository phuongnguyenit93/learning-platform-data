# Thiết lập cảnh báo dựa trên ảnh hưởng dịch vụ và mục tiêu vận hành

## 1. Cảnh báo tốt bắt đầu từ điều người dùng cảm nhận

Một cluster Kubernetes có thể có nhiều Pod Running, node Ready và CPU chưa chạm giới hạn nhưng người dùng vẫn không tạo được đơn hàng, request bị timeout hoặc dữ liệu cập nhật quá chậm. Ngược lại, một Pod có thể restart hoặc một node có thể NotReady mà dịch vụ vẫn phục vụ bình thường nhờ các replica khác.

Vì vậy, hệ thống cảnh báo cần trả lời hai câu hỏi:

- Dịch vụ có đang không đáp ứng mục tiêu đã cam kết với người dùng hoặc hệ thống phụ thuộc không?
- Nếu chưa có ảnh hưởng trực tiếp, có dấu hiệu nào cho thấy dịch vụ sắp mất khả năng đáp ứng mục tiêu không?

Một cảnh báo hữu ích gắn với một triệu chứng có thể hành động, mức độ ảnh hưởng, người chịu trách nhiệm và hướng xử lý. Chỉ báo CPU cao, một Pod restart hay một node mất kết nối thường là tín hiệu điều tra; chúng chỉ nên tạo cảnh báo khẩn cấp khi có bằng chứng về ảnh hưởng hoặc nguy cơ gần tới dịch vụ.

Trong môi trường điều phối workload, cần kết hợp quan sát ở nhiều lớp: request và nghiệp vụ, Service/EndpointSlice, Pod và Deployment, scheduler, node, storage, mạng và control plane. SLI/SLO xác định điều gì quan trọng; metric Kubernetes giúp tìm nguyên nhân.

## 2. Phân biệt metric, SLI, SLO, SLA và error budget

### 2.1. Metric

Metric là số liệu đo một đặc tính của hệ thống, ví dụ:

- Số request thành công hoặc thất bại mỗi giây.
- Latency p50, p95 hoặc p99.
- Số Pod Ready, Pending hoặc restart.
- CPU throttling, memory working set và số lần OOM kill.
- Thời gian chờ message trong queue.
- Dung lượng PVC còn trống.
- Độ trễ của Kubernetes API hoặc etcd.

Metric giúp quan sát trạng thái, nhưng không tự nói lên một sự cố có quan trọng với người dùng hay không. CPU 90% có thể bình thường trong một batch job; một tỷ lệ lỗi 1% có thể rất nghiêm trọng với dịch vụ thanh toán.

### 2.2. SLI - Service Level Indicator

SLI là chỉ số thể hiện chất lượng dịch vụ từ góc nhìn người dùng hoặc consumer. Ví dụ:

- **Availability SLI:** tỷ lệ request hợp lệ được xử lý thành công.
- **Latency SLI:** tỷ lệ request hoàn thành trong thời gian mục tiêu.
- **Freshness SLI:** tỷ lệ dữ liệu được cập nhật trong giới hạn thời gian.
- **Correctness SLI:** tỷ lệ kết quả nghiệp vụ hợp lệ.
- **Durability SLI:** tỷ lệ dữ liệu được giữ an toàn theo cam kết.

Với API, một cách tính availability phổ biến là:

Availability SLI = số request thành công / tổng số request hợp lệ

Việc phân loại request hợp lệ phải được định nghĩa trước. Ví dụ, lỗi 5xx và timeout thường là lỗi dịch vụ; 400 do payload sai hoặc 401 do token không hợp lệ có thể được loại khỏi mẫu số nếu đó là quy ước SLI. Một số dịch vụ cần tính cả 429 nếu việc từ chối do quá tải là lỗi phía dịch vụ. Không có quy tắc status code duy nhất phù hợp với mọi API.

Latency SLI có thể được tính như sau:

Latency SLI = số request hoàn tất trong 300 ms / tổng số request hợp lệ

Chỉ số này thể hiện tỷ lệ request đạt mục tiêu latency, trong khi p95/p99 giúp nhìn rõ phần đuôi phân phối. Một p95 tốt không đảm bảo mọi request đều nhanh; cần chọn SLI theo hợp đồng dịch vụ.

### 2.3. SLO - Service Level Objective

SLO là mục tiêu cho một SLI trong một cửa sổ thời gian xác định. Ví dụ:

- 99,9% request hợp lệ thành công trong cửa sổ 30 ngày.
- 95% request hoàn tất dưới 300 ms trong cửa sổ 30 ngày.
- 99% message được xử lý trong vòng 2 phút.

SLO cần ghi rõ dịch vụ, nhóm người dùng, vùng địa lý nếu có, cửa sổ đo, cách loại trừ request và nguồn metric. Một mục tiêu không có định nghĩa đo lường rõ ràng sẽ tạo ra cảnh báo không nhất quán.

### 2.4. SLA - Service Level Agreement

SLA là cam kết dịch vụ có tính thỏa thuận, thường đi kèm trách nhiệm hoặc hệ quả khi không đạt. SLO là mục tiêu vận hành nội bộ hoặc mục tiêu sản phẩm; SLA có thể dùng SLO làm cơ sở nhưng hai khái niệm không đồng nghĩa. Đội vận hành thường nên đặt SLO nội bộ nghiêm ngặt hơn SLA để có thời gian xử lý trước khi vi phạm cam kết bên ngoài.

### 2.5. Error budget

Error budget là phần lỗi được phép trong một cửa sổ SLO:

Error budget ratio = 1 - SLO

Với SLO availability 99,9%, error budget ratio là 0,1% hay 0,001. Trong 1.000.000 request hợp lệ, ngân sách lý thuyết là 1.000 request lỗi.

Với SLO theo thời gian trong cửa sổ 30 ngày:

| SLO availability | Downtime tương đương tối đa trong 30 ngày |
| ---: | ---: |
| 99% | 7 giờ 12 phút |
| 99,9% | 43 phút 12 giây |
| 99,95% | 21 phút 36 giây |
| 99,99% | 4 phút 19 giây |

Đây là phép quy đổi theo cửa sổ 30 ngày và cách tính theo thời gian. Nếu SLO được tính theo request, downtime không nhất thiết tương đương chính xác với số request lỗi vì traffic thay đổi theo giờ.

Error budget giúp đội sản phẩm và vận hành cân bằng tốc độ phát hành với độ tin cậy. Khi ngân sách còn nhiều, có thể tiếp tục phát hành theo quy trình. Khi ngân sách cạn nhanh, cần ưu tiên giảm rủi ro, xử lý lỗi lặp lại và có thể tạm dừng thay đổi không thiết yếu.

## 3. Alert theo triệu chứng và alert theo nguyên nhân

Hai nhóm cảnh báo có vai trò khác nhau:

- **Symptom-based alert:** cảnh báo dịch vụ đang hoặc sắp không đáp ứng SLO, ví dụ tỷ lệ request lỗi cao, latency vượt mục tiêu hoặc queue age tăng quá ngưỡng.
- **Cause-oriented alert:** cảnh báo thành phần có thể gây ra triệu chứng, ví dụ Pod Pending, HPA chạm maxReplicas, node NotReady, PVC sắp đầy hoặc Deployment không rollout được.

Alert theo triệu chứng thường phù hợp để đánh thức người trực vì gắn trực tiếp với ảnh hưởng. Alert theo nguyên nhân giúp khoanh vùng và có thể được gửi tới nhóm sở hữu thành phần. Một nguyên nhân chưa ảnh hưởng dịch vụ có thể chỉ cần cảnh báo mức thấp hoặc ticket.

Ví dụ:

| Tín hiệu | Vai trò | Hành động phù hợp |
| --- | --- | --- |
| API có 5xx tăng mạnh và error budget burn cao | Triệu chứng | Page nhóm sở hữu dịch vụ |
| p99 vượt SLO liên tục | Triệu chứng | Page nếu ảnh hưởng đủ rộng hoặc kéo dài |
| HPA ở maxReplicas, latency vẫn tăng | Nguy cơ capacity có ảnh hưởng | Page hoặc cảnh báo khẩn theo SLO |
| Một Pod restart nhưng các replica khác khỏe | Nguyên nhân/triệu chứng cục bộ | Ghi nhận hoặc cảnh báo mức thấp |
| Node NotReady nhưng workload đã được thay thế và SLO ổn định | Nguyên nhân hạ tầng | Báo nhóm platform, không nhất thiết page nhóm ứng dụng |
| PVC còn 8% và tốc độ tăng dự báo đầy trong vài giờ | Nguy cơ gần | Cảnh báo có thời gian xử lý |

Không nên đặt page cho mọi metric vượt ngưỡng. Nếu người trực nhận quá nhiều cảnh báo không cần hành động, họ sẽ khó nhận ra cảnh báo thực sự khẩn cấp.

## 4. Golden Signals và USE Method

### 4.1. Bốn Golden Signals

Đối với dịch vụ xử lý request, bốn tín hiệu cơ bản thường dùng:

| Signal | Câu hỏi | Ví dụ metric |
| --- | --- | --- |
| Latency | Request mất bao lâu? | p50, p95, p99; tỷ lệ request trong latency target |
| Traffic | Dịch vụ đang nhận bao nhiêu tải? | Request/s, concurrency, message/s |
| Errors | Có bao nhiêu request thất bại? | 5xx ratio, timeout ratio, business failure ratio |
| Saturation | Tài nguyên hoặc hàng đợi gần giới hạn chưa? | CPU throttling, memory pressure, queue age, connection pool usage |

Latency cần phân biệt request thành công và request lỗi. Một request lỗi ngay lập tức có thể làm latency trung bình trông tốt hơn dù dịch vụ đang hỏng. Nên đo riêng latency của request thành công và tỷ lệ lỗi.

### 4.2. USE Method cho tài nguyên

USE là cách nhìn tài nguyên theo:

- **Utilization:** phần tài nguyên đang được sử dụng.
- **Saturation:** mức công việc phải chờ vì tài nguyên không đáp ứng ngay.
- **Errors:** lỗi phát sinh khi dùng tài nguyên.

Ví dụ với CPU, utilization cao chưa chắc đã là sự cố; CPU throttling và request latency mới cho thấy tác động. Với storage, dung lượng sử dụng, latency I/O và lỗi mount/attach đều quan trọng. Với network, throughput cao cần được xem cùng packet drop, retransmission và latency.

### 4.3. Áp dụng cho Kubernetes orchestration

| Lớp | Signal nên theo dõi | Tác động có thể xảy ra |
| --- | --- | --- |
| Application | Error ratio, latency, throughput, business success | Người dùng không hoàn thành tác vụ |
| Service/EndpointSlice | Số backend Ready, endpoint churn, route errors | Request không có backend hoặc phân phối sai |
| Deployment/ReplicaSet | Available replicas, rollout progress, unavailable duration | Phiên bản mới không triển khai hoặc thiếu capacity |
| Pod/container | Pending, restart, OOM, probe failure | Workload suy giảm hoặc không khởi động |
| Scheduler | Scheduling latency, unschedulable Pods, placement failures | Pod mới không có node để chạy |
| Node | Ready condition, memory/disk pressure, kubelet/runtime | Nhiều Pod cùng bị ảnh hưởng |
| Storage | PVC capacity, attach/mount errors, I/O latency | Ứng dụng không đọc/ghi được dữ liệu |
| Network | DNS failures, connection errors, packet drops | Service discovery hoặc giao tiếp nội bộ lỗi |
| Control plane | API errors/latency, etcd quorum, controller/scheduler health | Khả năng quản trị và tự phục hồi suy giảm |

## 5. Burn rate: tốc độ tiêu thụ error budget

Burn rate cho biết tốc độ lỗi đang tiêu thụ error budget nhanh hơn mức cho phép bao nhiêu lần:

Burn rate = error ratio quan sát được / error budget ratio

Với SLO 99,9%, error budget ratio là 0,001. Nếu 5% request lỗi, burn rate là:

0,05 / 0,001 = 50

Nghĩa là dịch vụ đang tiêu thụ ngân sách lỗi nhanh gấp 50 lần tốc độ tương ứng với SLO.

Burn rate giúp cảnh báo theo mức độ vi phạm mục tiêu thay vì một ngưỡng lỗi cố định không xét SLO. Cùng tỷ lệ lỗi 0,5% có thể rất nghiêm trọng với SLO 99,99%, nhưng ít nghiêm trọng hơn với một dịch vụ có SLO thấp hơn và traffic khác.

### 5.1. Ví dụ burn rate với SLO 99,9%

Giả sử cửa sổ SLO là 30 ngày, tương đương 720 giờ, error budget là 0,1%.

| Burn rate | Tỷ lệ lỗi tương ứng | Ngân sách 30 ngày bị tiêu thụ trong 1 giờ |
| ---: | ---: | ---: |
| 1 | 0,1% | Khoảng 0,14% |
| 3 | 0,3% | Khoảng 0,42% |
| 6 | 0,6% | Khoảng 0,83% |
| 14,4 | 1,44% | 2% |
| 50 | 5% | Khoảng 6,94% |

Ở burn rate 14,4, chỉ một giờ lỗi đã tiêu thụ khoảng 2% error budget của cửa sổ 30 ngày. Nếu tốc độ này kéo dài, dịch vụ có nguy cơ vượt SLO nhanh chóng.

### 5.2. Multi-window, multi-burn-rate alerting

Một cửa sổ ngắn dễ phát hiện sự cố nhưng có thể nhiễu. Một cửa sổ dài ổn định hơn nhưng có thể phản ứng chậm. Multi-window alert yêu cầu burn rate vượt ngưỡng ở cả cửa sổ dài và cửa sổ ngắn:

- Cửa sổ dài xác nhận vấn đề đủ kéo dài để đáng quan tâm.
- Cửa sổ ngắn xác nhận vấn đề vẫn đang diễn ra ngay lúc này.

Ví dụ cho SLO 99,9% theo cửa sổ 30 ngày:

| Mức | Cửa sổ dài | Cửa sổ ngắn | Burn rate | Ý nghĩa tham khảo |
| --- | --- | --- | ---: | --- |
| Nhanh, cần page | 1 giờ | 5 phút | 14,4 | Tiêu thụ khoảng 2% ngân sách trong 1 giờ |
| Trung bình, cần page | 6 giờ | 30 phút | 6 | Tiêu thụ khoảng 5% ngân sách trong 6 giờ |
| Chậm, cần ticket/đánh giá | 1 ngày | 2 giờ | 3 | Tiêu thụ khoảng 10% ngân sách trong 1 ngày |

Các mức trên là điểm khởi đầu thường dùng, không phải giá trị bắt buộc cho mọi dịch vụ. Cần điều chỉnh theo criticality, traffic, khả năng trực và thời gian phục hồi.

### 5.3. Tránh cảnh báo khi traffic quá thấp

Nếu một API chỉ nhận một request trong vài phút, một request lỗi có thể làm error ratio thành 100%. Cần quy định minimum traffic hoặc dùng cách tổng hợp phù hợp với dịch vụ ít traffic. Với dịch vụ quan trọng nhưng ít request, có thể bổ sung synthetic monitoring, heartbeat nghiệp vụ hoặc kiểm tra định kỳ từ góc nhìn client.

Không nên loại bỏ hoàn toàn cảnh báo lỗi chỉ vì traffic thấp. Một API ít dùng nhưng phục vụ thao tác quản trị quan trọng vẫn cần kiểm tra chủ động.

## 6. Chọn SLO và alert theo loại dịch vụ

Không nên dùng cùng một ngưỡng cho mọi workload. Mục tiêu phụ thuộc vào chức năng, người dùng, chi phí downtime và khả năng phục hồi.

| Loại dịch vụ | SLI/SLO gợi ý | Cảnh báo nên ưu tiên |
| --- | --- | --- |
| Public API | Success ratio, latency, request availability | Burn rate, p95/p99, synthetic transaction |
| Web frontend | Page/API availability, load time, client-side errors | User journey failure, latency, edge errors |
| Queue worker | Message age, processing success, completion time | Backlog age, retry rate, DLQ growth |
| Scheduled Job | Completion by deadline, success rate | Job missed/failed, duration vượt deadline |
| Stateful database | Query success/latency, replication lag, durability | Connection failures, lag, storage headroom, backup failure |
| Service discovery | DNS success, lookup latency | DNS timeout, SERVFAIL, endpoint resolution errors |
| Storage | Read/write success, latency, capacity | PVC gần đầy, mount/attach failure, I/O errors |
| Control plane | API success/latency, scheduling and reconciliation delay | API availability, etcd quorum, scheduler/controller failure |

Ví dụ: với queue worker, CPU thấp không có nghĩa hệ thống khỏe nếu message cũ nhất đã chờ 30 phút. SLI phù hợp có thể là tỷ lệ message xử lý trong vòng 2 phút. Cảnh báo cần dựa trên message age và khả năng bắt kịp backlog, không chỉ CPU utilization.

## 7. Kiến trúc thu thập metric và gửi cảnh báo

Một pipeline phổ biến:

~~~mermaid
flowchart LR
    APP[Application metrics] --> PROM[Prometheus]
    KSM[kube-state-metrics] --> PROM
    NODE[node-exporter] --> PROM
    KUBE[kubelet / cAdvisor] --> PROM
    BLACK[Blackbox / synthetic probes] --> PROM
    PROM --> RULES[Recording and alert rules]
    RULES --> AM[Alertmanager]
    AM --> ROUTE[Grouping / routing / inhibition]
    ROUTE --> ONCALL[Pager / chat / ticket]
    PROM --> GRAF[Grafana dashboards]
    ONCALL --> RUN[Runbook and incident response]
~~~

Các thành phần thường gặp:

- **Application instrumentation:** metric nghiệp vụ, request count, latency histogram, error count.
- **kube-state-metrics:** trạng thái object Kubernetes như Deployment, Pod, HPA, Node và PVC.
- **node-exporter:** CPU, memory, filesystem và network của node.
- **kubelet/cAdvisor metrics:** metric container và resource usage, tùy cấu hình scrape.
- **Blackbox exporter hoặc synthetic monitor:** kiểm tra DNS, TCP, HTTPS và hành trình nghiệp vụ từ bên ngoài.
- **Prometheus:** scrape metric, lưu time series, tính recording rule và đánh giá alert rule.
- **Alertmanager:** group, deduplicate, route, inhibit và silence alert.
- **Grafana:** dashboard và liên kết tới metric/log/trace để điều tra.
- **On-call platform:** nhận page, xác nhận, escalation và theo dõi incident.

Log và trace bổ sung bối cảnh cho metric. Không nên gửi page chỉ vì một log đơn lẻ; hãy tổng hợp thành metric hoặc alert có điều kiện ổn định, sau đó liên kết tới log/trace tương ứng.

## 8. Thiết kế alert rule cho SLO

### 8.1. Quy ước metric ví dụ

Các ví dụ sau giả định ứng dụng phát metric:

- **http_requests_total{service, status}:** tổng request, nhãn status chứa mã HTTP.
- **http_request_duration_seconds_bucket{service, le}:** histogram latency.
- **http_request_duration_seconds_count{service}:** tổng số quan sát latency.

Tên metric và label phụ thuộc instrumentation. Trước khi áp dụng, cần kiểm tra metric thực tế, phân loại request hợp lệ và tránh label có cardinality cao như user ID, order ID hoặc URL đầy đủ.

### 8.2. Recording rule cho error ratio

Recording rule tính trước error ratio để nhiều alert và dashboard dùng chung:

~~~yaml
groups:
  - name: orders-api-sli
    interval: 30s
    rules:
      - record: service:orders_api_error_ratio:rate5m
        expr: |
          sum(rate(http_requests_total{service="orders-api",status=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="orders-api"}[5m]))
      - record: service:orders_api_error_ratio:rate1h
        expr: |
          sum(rate(http_requests_total{service="orders-api",status=~"5.."}[1h]))
          /
          sum(rate(http_requests_total{service="orders-api"}[1h]))
      - record: service:orders_api_error_ratio:rate30m
        expr: |
          sum(rate(http_requests_total{service="orders-api",status=~"5.."}[30m]))
          /
          sum(rate(http_requests_total{service="orders-api"}[30m]))
      - record: service:orders_api_error_ratio:rate6h
        expr: |
          sum(rate(http_requests_total{service="orders-api",status=~"5.."}[6h]))
          /
          sum(rate(http_requests_total{service="orders-api"}[6h]))
~~~

Ví dụ chỉ xem HTTP 5xx ở tử số và dùng toàn bộ request ở mẫu số, tức 4xx được tính là request không lỗi trong phép tính này. Nếu SLI của dịch vụ loại trừ 4xx, cần thêm bộ lọc tương ứng vào mẫu số. Nếu timeout, lỗi kết nối hoặc lỗi nghiệp vụ không được ánh xạ thành 5xx, cần bổ sung metric riêng hoặc thay đổi cách định nghĩa SLI. Với dịch vụ có ít traffic, cần xử lý trường hợp mẫu số bằng 0 và thêm kiểm tra traffic tối thiểu.

### 8.3. Alert nhanh theo burn rate

Với SLO 99,9%, error budget ratio là 0,001. Burn rate 14,4 tương ứng error ratio 0,0144 hay 1,44%. Có thể dùng rule:

~~~yaml
groups:
  - name: orders-api-slo-alerts
    rules:
      - alert: OrdersApiFastErrorBudgetBurn
        expr: |
          (
            service:orders_api_error_ratio:rate1h > 0.0144
          )
          and
          (
            service:orders_api_error_ratio:rate5m > 0.0144
          )
        for: 2m
        labels:
          severity: page
          service: orders-api
          team: commerce
        annotations:
          summary: "Orders API đang tiêu thụ error budget quá nhanh"
          description: "Error ratio vượt ngưỡng burn rate 14.4 ở cả cửa sổ 1h và 5m."
          runbook_url: "https://runbooks.example.com/orders-api/high-error-rate"
~~~

Rule này yêu cầu cả cửa sổ 1 giờ và 5 phút vượt 1,44%, sau đó duy trì thêm 2 phút. URL runbook là ví dụ cần thay bằng tài liệu thực tế. Có thể thêm điều kiện tổng request rate để tránh tỷ lệ nhiễu khi traffic rất thấp.

### 8.4. Alert trung bình theo burn rate

Burn rate 6 với SLO 99,9% tương ứng error ratio 0,6%. Rule dùng cửa sổ 6 giờ và 30 phút. Đoạn dưới đây là một phần tử trong danh sách rules của group đã khai báo:

~~~yaml
- alert: OrdersApiSustainedErrorBudgetBurn
  expr: |
    (service:orders_api_error_ratio:rate6h > 0.006)
    and
    (service:orders_api_error_ratio:rate30m > 0.006)
  for: 5m
  labels:
    severity: page
    service: orders-api
    team: commerce
  annotations:
    summary: "Orders API đang tiêu thụ error budget kéo dài"
    description: "Error ratio vượt ngưỡng burn rate 6 ở cửa sổ 6h và 30m."
    runbook_url: "https://runbooks.example.com/orders-api/high-error-rate"
~~~

Hai alert có thể được group thành cùng một incident nếu chúng cùng phản ánh một sự cố. Khi thiết kế thực tế, cần tránh gửi nhiều page trùng nhau cho cùng triệu chứng.

### 8.5. Alert latency theo SLO

Giả sử latency SLO yêu cầu 95% request hoàn tất trong 300 ms. Tỷ lệ request dưới 300 ms có thể tính từ histogram:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="orders-api",
  le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  service="orders-api"
}[5m]))
~~~

Nếu tỷ lệ này giảm dưới 95% trong một cửa sổ đủ dài, dịch vụ đang không đạt latency objective. Nên kết hợp với cửa sổ dài/ngắn, traffic tối thiểu và error budget của latency SLO nếu được quản lý riêng.

Không nên chỉ cảnh báo p99 vượt một ngưỡng trong một phút. Với traffic nhỏ, một request chậm có thể làm p99 biến động mạnh. Dùng histogram đủ mẫu, tỷ lệ request đạt latency target và cửa sổ thời gian phù hợp.

## 9. Cảnh báo Kubernetes theo tác động vận hành

Metric Kubernetes thường giúp phát hiện nguyên nhân hoặc nguy cơ trước khi ảnh hưởng lan rộng. Ví dụ sau giả định Prometheus scrape kube-state-metrics và các metric liên quan.

### 9.1. Deployment thiếu replica sẵn sàng

~~~promql
kube_deployment_spec_replicas{namespace="production",deployment="orders-api"} > 0
and on(namespace,deployment)
kube_deployment_status_replicas_available{namespace="production",deployment="orders-api"} == 0
~~~

Rule này phát hiện Deployment mong muốn có replica nhưng không có replica Available. Có thể thêm thời gian duy trì và route tới nhóm sở hữu workload. Nếu chỉ thiếu một replica trong lúc rolling update nhưng SLO vẫn đạt, có thể chỉ cần warning.

### 9.2. Rollout vượt deadline

~~~promql
kube_deployment_status_condition{
  namespace="production",
  deployment="orders-api",
  condition="Progressing",
  status="false"
} == 1
~~~

Đây là tín hiệu condition Progressing của Deployment đang False. Metric chuẩn này không bảo đảm có label reason để phân biệt mọi nguyên nhân; dùng event và lệnh kubectl describe deployment để xác nhận có phải ProgressDeadlineExceeded hay không. Deployment không tự động rollback. Runbook nên kiểm tra Pod mới, image pull, readiness, quota, scheduler event và capacity.

### 9.3. Pod Pending kéo dài

~~~promql
sum by (namespace) (
  kube_pod_status_phase{phase="Pending"} == 1
) > 0
~~~

Không phải mọi Pod Pending đều là sự cố. Pod mới có thể Pending ngắn trong lúc scheduling hoặc image pull. Nên lọc theo workload quan trọng, thời gian tồn tại, số lượng và lý do unschedulable trước khi page. Nếu Pending do thiếu CPU/memory, quota, PVC hoặc taint, runbook cần xác định đúng nguyên nhân.

### 9.4. HPA chạm giới hạn tối đa

~~~promql
kube_horizontalpodautoscaler_status_current_replicas
>= on(namespace,horizontalpodautoscaler)
kube_horizontalpodautoscaler_spec_max_replicas
~~~

HPA ở maxReplicas chưa chắc là sự cố. Cảnh báo nên nâng mức khi HPA chạm trần kéo dài đồng thời latency/error ratio tăng hoặc backlog vượt SLO. Khi đó cần kiểm tra maxReplicas, node capacity, quota, metric source và giới hạn dependency.

### 9.5. Node không Ready

~~~promql
kube_node_status_condition{condition="Ready",status="true"} == 0
~~~

Một node NotReady có thể ảnh hưởng nhiều workload. Mức độ ưu tiên phụ thuộc số replica còn lại, topology, Pod disruption và khả năng schedule thay thế. Nếu nhiều node trong cùng failure domain cùng mất, có thể cần page nhóm platform.

### 9.6. PVC sắp đầy

~~~promql
kubelet_volume_stats_available_bytes
/
kubelet_volume_stats_capacity_bytes
< 0.10
~~~

Ví dụ cảnh báo khi volume còn dưới 10%. Cần kết hợp tốc độ tăng dung lượng để dự báo thời gian tới khi đầy. Một PVC còn 10% nhưng tăng rất chậm có thể cần ticket; PVC còn 30% nhưng sẽ đầy trong 20 phút có thể cần page. Metric này không có trên mọi loại volume/CSI driver.

### 9.7. Container restart hoặc CrashLoopBackOff

~~~promql
increase(kube_pod_container_status_restarts_total{
  namespace="production"
}[10m]) > 3
~~~

Có thể phát hiện container restart nhiều lần. Tuy nhiên, không nên page riêng từng Pod restart nếu Deployment vẫn đủ replica và SLO ổn định. Group theo workload, kiểm tra tỷ lệ Pod bị ảnh hưởng và kết hợp với available replicas hoặc request failures.

### 9.8. Control plane và scheduler

Các tín hiệu quan trọng có thể gồm:

- Kubernetes API request error ratio và latency.
- etcd quorum, leader changes, proposal failures và fsync/commit latency.
- Scheduler pending queue và scheduling latency.
- Controller reconciliation delay và workqueue depth.
- Kubelet heartbeat, node condition và runtime errors.

Cluster managed có thể không cho người dùng truy cập trực tiếp metric/log của etcd hoặc control plane. Khi đó cần dùng telemetry, health dashboard/API và tài liệu SLA do nhà cung cấp cung cấp. Không nên giả định mọi metric control plane đều có sẵn trong Prometheus của workload.

## 10. Phân cấp mức độ nghiêm trọng và kênh thông báo

Mức độ cảnh báo nên dựa trên ảnh hưởng, phạm vi và thời gian cần phản ứng:

| Severity | Ý nghĩa | Kênh và phản ứng |
| --- | --- | --- |
| Page / Critical | Người dùng đang bị ảnh hưởng nghiêm trọng hoặc SLO burn rất nhanh; cần hành động ngay | On-call paging, xác nhận tiếp nhận và mở incident |
| Warning | Có nguy cơ ảnh hưởng dịch vụ hoặc tài nguyên sắp chạm ngưỡng; còn thời gian xử lý | Chat nhóm vận hành hoặc cảnh báo dashboard |
| Ticket / Info | Xu hướng hoặc việc bảo trì cần theo dõi nhưng chưa cần phản ứng tức thì | Ticket có owner và deadline |

Một quy ước severity cần trả lời:

- Ai chịu trách nhiệm?
- Thời gian phản hồi mục tiêu là bao lâu?
- Có cần page ngoài giờ không?
- Khi nào phải escalation?
- Điều kiện nào để đóng alert?

Không dùng severity chỉ để biểu thị “metric cao”. Severity cần biểu thị mức ảnh hưởng và độ khẩn cấp.

### 10.1. Routing theo service owner

Mỗi alert nên có label tối thiểu để định tuyến như service, team, environment, cluster và severity. Alertmanager có thể group các alert cùng service/incident, deduplicate các bản sao và route tới receiver phù hợp.

Ví dụ cấu hình rút gọn:

~~~yaml
route:
  receiver: platform-chat
  group_by: ["cluster", "namespace", "service", "alertname"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
      continue: false
    - matchers:
        - severity="warning"
      receiver: service-chat
      continue: false
receivers:
  - name: oncall-pager
  - name: service-chat
  - name: platform-chat
~~~

Receiver trong ví dụ chỉ là tên minh họa; cấu hình thực tế cần khai báo integration tương ứng. Grouping nên cân bằng: group quá rộng làm mất chi tiết; group quá hẹp tạo nhiều notification trùng lặp.

### 10.2. Inhibition và silence

- **Inhibition:** suppress alert mức thấp khi một alert mức cao hơn đã giải thích cùng sự cố. Ví dụ, khi cluster-wide network outage đã được xác nhận, có thể suppress hàng loạt cảnh báo backend unreachable.
- **Silence:** tạm ngừng notification cho một tập alert trong khoảng thời gian có lý do, ví dụ bảo trì đã lên lịch.

Silence không sửa lỗi và không xóa metric. Mỗi silence nên có người tạo, lý do, phạm vi hẹp và thời hạn tự hết. Không dùng silence dài hạn để che cảnh báo nhiễu chưa được xử lý.

## 11. Alert phải có nội dung giúp người trực hành động

Một alert tốt nên có:

- **Summary:** triệu chứng và dịch vụ bị ảnh hưởng.
- **Description:** metric, ngưỡng, cửa sổ thời gian và phạm vi.
- **Severity:** mức độ khẩn cấp.
- **Owner:** team chịu trách nhiệm.
- **Runbook:** bước kiểm tra và phương án giảm thiểu.
- **Dashboard:** liên kết tới biểu đồ liên quan.
- **Impact context:** tenant, region, route hoặc nhóm người dùng bị ảnh hưởng nếu có.

Ví dụ nội dung:

~~~yaml
annotations:
  summary: "Orders API error budget burn nhanh"
  description: "Error ratio 1.8% trong 1h và 2.1% trong 5m; SLO 99.9%; cluster=prod-vn."
  runbook_url: "https://runbooks.example.com/orders-api/high-error-rate"
  dashboard_url: "https://grafana.example.com/d/orders-api"
~~~

Không đưa token, dữ liệu cá nhân, query chứa thông tin nhạy cảm hoặc toàn bộ request payload vào alert. Notification thường được chuyển qua nhiều hệ thống và có thể lưu lâu.

## 12. Tránh alert fatigue và cảnh báo không hành động được

Alert fatigue xuất hiện khi người trực nhận quá nhiều cảnh báo không quan trọng, lặp lại hoặc không có hướng xử lý. Hệ quả là cảnh báo thật có thể bị bỏ qua.

Các cách giảm:

1. Ưu tiên SLO burn và triệu chứng người dùng thay vì page theo mọi metric hạ tầng.
2. Dùng multi-window để giảm false positive do spike ngắn.
3. Group và deduplicate alert theo service/incident.
4. Dùng inhibition khi một sự cố gốc đã giải thích nhiều triệu chứng con.
5. Chỉ page khi có hành động cụ thể và người chịu trách nhiệm.
6. Đặt thời gian duy trì phù hợp; tránh alert chỉ vì một mẫu metric bất thường.
7. Loại bỏ alert không còn được dùng hoặc không có owner.
8. Đánh giá số lần alert firing nhưng không có hành động và số incident bị phát hiện muộn.
9. Viết runbook ngắn, có lệnh và điều kiện escalation.
10. Rà soát alert sau mỗi incident để cập nhật ngưỡng và logic.

Không nên dùng một khoảng thời gian duy trì dài để che metric nhiễu nếu điều đó làm chậm phát hiện sự cố nghiêm trọng. Hãy xử lý nguyên nhân nhiễu, chọn cửa sổ đúng và kiểm thử bằng dữ liệu lịch sử.

## 13. Dùng ngưỡng động và dự báo capacity

Ngưỡng cố định dễ hiểu nhưng không phù hợp với mọi tải. Một dịch vụ có traffic theo giờ có thể thường xuyên đạt CPU 80% trong giờ cao điểm mà vẫn đáp ứng SLO. Ngược lại, CPU chỉ 40% nhưng queue age tăng liên tục có thể là dấu hiệu nghiêm trọng.

Một số cách tiếp cận:

- Baseline theo giờ/ngày trong tuần cho traffic và latency.
- Forecast PVC/disk exhaustion dựa trên tốc độ tăng dung lượng.
- Dự báo queue drain time từ backlog và throughput thực tế.
- So sánh latency/error với cùng kỳ và cùng nhóm traffic.
- Theo dõi HPA maxReplicas và node pool headroom để dự báo thiếu capacity.

Ngưỡng động cần có giới hạn hợp lý và không nên tự học theo dữ liệu đang bị lỗi. Nếu sự cố kéo dài, baseline có thể học nhầm trạng thái degraded thành bình thường. Với dịch vụ quan trọng, nên giữ SLO cố định và dùng baseline như tín hiệu bổ sung.

## 14. Alert theo vòng đời workload

Các giai đoạn của workload có tín hiệu vận hành khác nhau:

| Giai đoạn | Tín hiệu | Cảnh báo có ý nghĩa |
| --- | --- | --- |
| Scheduling | Pod Pending, unschedulable, quota exceeded | Pod quan trọng chờ quá lâu hoặc replica không thể thay thế |
| Startup | ImagePullBackOff, init container lỗi, startup probe fail | Rollout không tiến triển hoặc job không thể bắt đầu |
| Readiness | Pod NotReady, EndpointSlice thiếu backend | Số backend Ready giảm và ảnh hưởng request |
| Serving | Error ratio, latency, saturation | SLO burn vượt ngưỡng |
| Scaling | HPA desired/current, max replicas, node provisioning | Capacity không tăng kịp tải |
| Self-healing | Restart, eviction, node failure, replacement delay | Không còn đủ replica hoặc phục hồi quá chậm |
| Storage | PVC attach/mount, capacity, I/O latency | Workload stateful không thể đọc/ghi |
| Rollout | ProgressDeadlineExceeded, unavailable replicas | Phát hành bị kẹt hoặc làm giảm availability |
| Shutdown | Termination kéo dài, stuck terminating | Scale-down/drain không hoàn tất, nguy cơ gián đoạn |

Alert cần phản ánh thời gian phục hồi. Ví dụ, một Pod bị restart nhưng controller tạo Pod thay thế trong vài giây có thể không cần page. Nếu replica không được phục hồi sau 10 phút và dịch vụ chỉ còn một replica, mức độ rủi ro tăng rõ rệt.

## 15. Runbook ví dụ: API error budget burn nhanh

Khi nhận page do burn rate cao:

1. Xác nhận alert đang firing ở cả cửa sổ dài và ngắn; kiểm tra request volume để loại trường hợp mẫu quá nhỏ.
2. Mở dashboard SLI: error ratio, latency p95/p99, traffic và saturation.
3. Xác định phạm vi: toàn bộ service, một route, một tenant, một region hay một phiên bản.
4. Kiểm tra rollout gần nhất: Deployment revision, ReplicaSet, Pod Ready và EndpointSlice.
5. Kiểm tra dependency: database latency, connection pool, queue age, DNS và upstream error.
6. Kiểm tra Kubernetes: Pod Pending, OOM, CPU throttling, node pressure, HPA và PVC.
7. Nếu lỗi trùng với rollout và phiên bản trước còn tương thích dữ liệu, cân nhắc rollback theo runbook.
8. Nếu dependency quá tải, giảm concurrency hoặc rate, bật degraded mode phù hợp và tránh retry storm.
9. Ghi nhận thời điểm, phạm vi ảnh hưởng, quyết định và kết quả giảm thiểu.
10. Chỉ đóng incident khi SLI hồi phục ổn định và alert đã hết firing; tiếp tục theo dõi để tránh tái phát.

Không scale replica vô hạn khi database hoặc upstream là bottleneck. Tăng Pod có thể làm tăng connection và request tới dependency, khiến sự cố nặng hơn.

## 16. Quy trình thiết kế alert cho một dịch vụ mới

1. **Xác định người dùng và criticality:** dịch vụ phục vụ ai, chức năng nào quan trọng và thời gian gián đoạn chấp nhận được.
2. **Chọn SLI:** availability, latency, freshness, correctness hoặc completion time.
3. **Đặt SLO và cửa sổ:** định nghĩa mục tiêu, error budget, request hợp lệ và nguồn metric.
4. **Xác định burn-rate policy:** chọn các cửa sổ nhanh/chậm và mức page/ticket.
5. **Bổ sung Golden Signals:** traffic, latency, errors, saturation.
6. **Thêm metric Kubernetes:** Deployment, Pod, HPA, Node, PVC, scheduler và control plane phù hợp.
7. **Định nghĩa owner và severity:** route tới nhóm có thể hành động.
8. **Viết runbook:** triệu chứng, lệnh kiểm tra, rollback/mitigation và escalation.
9. **Kiểm thử rule:** dùng dữ liệu lịch sử, promtool hoặc môi trường thử nghiệm để xác nhận biểu thức và thời điểm firing.
10. **Diễn tập notification:** xác minh page đến đúng người, escalation hoạt động và silence có thời hạn.
11. **Theo dõi chất lượng alert:** false positive, alert không có hành động, thời gian acknowledge và MTTR.
12. **Rà soát định kỳ:** cập nhật SLO, owner, dashboard và runbook khi kiến trúc thay đổi.

## 17. Kiểm tra Prometheus rule và trạng thái alert

Các lệnh tham khảo:

~~~bash
# Kiểm tra cú pháp rule file
promtool check rules alerts.yml

# Xem trạng thái alert trong Prometheus
kubectl port-forward svc/prometheus 9090:9090 -n monitoring

# Xem Alertmanager
kubectl port-forward svc/alertmanager 9093:9093 -n monitoring

# Kiểm tra tài nguyên workload khi alert liên quan Kubernetes
kubectl get deployment,pod,hpa -n production
kubectl get nodes
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Xem chi tiết rollout và Pod
kubectl rollout status deployment/orders-api -n production
kubectl describe deployment orders-api -n production
kubectl describe pod <pod-name> -n production
~~~

Tên Service Prometheus/Alertmanager phụ thuộc cách cài đặt, chart và namespace. Không nên giả định mọi cluster đều dùng tên trên. Với cluster managed, metric control plane và quyền truy cập có thể được cung cấp qua dashboard hoặc API riêng.

## 18. Những lỗi thiết kế alert thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Page khi CPU vượt 80% | Nhiều cảnh báo không liên quan tới ảnh hưởng | Kết hợp CPU với throttling, latency, queue và SLO |
| Chỉ theo dõi Pod Ready | Bỏ lỡ lỗi nghiệp vụ và dependency | Đo SLI từ request hoặc hành trình người dùng |
| Dùng một cửa sổ 1 phút | Spike ngắn tạo false positive | Dùng multi-window và thời gian duy trì phù hợp |
| Chỉ dùng cửa sổ 1 giờ | Phát hiện chậm khi sự cố vừa bắt đầu | Kết hợp cửa sổ ngắn |
| Không định nghĩa request hợp lệ | Error ratio khác nhau giữa dashboard và alert | Chuẩn hóa SLI và loại trừ rõ ràng |
| Không xử lý traffic thấp | Một request lỗi làm ratio thành 100% | Minimum traffic, synthetic check hoặc heartbeat |
| Alert mỗi Pod restart | Nhiều page trùng lặp khi rollout/node drain | Group theo workload và cảnh báo khi replica/SLO bị ảnh hưởng |
| HPA maxReplicas luôn page | Page cả khi tải cao nhưng dịch vụ vẫn ổn | Kết hợp SLO, backlog và thời gian chạm trần |
| PVC threshold không xét tốc độ tăng | Cảnh báo quá sớm hoặc quá muộn | Dự báo thời gian tới khi đầy |
| Alert không có owner/runbook | Người trực không biết ai xử lý hoặc làm gì | Bắt buộc owner, summary, dashboard và runbook |
| Silence không thời hạn | Sự cố bị che trong thời gian dài | Giới hạn thời gian, lý do và người chịu trách nhiệm |
| Metric có label ID không giới hạn | Cardinality cao, Prometheus quá tải | Giới hạn label và dùng aggregation phù hợp |

## 19. Câu hỏi tự kiểm tra

1. Metric khác SLI và SLO ở điểm nào?
2. Error budget của SLO 99,9% là bao nhiêu phần trăm?
3. Vì sao alert theo triệu chứng thường phù hợp để page hơn alert CPU cao?
4. Burn rate được tính như thế nào?
5. Với SLO 99,9%, burn rate 14,4 tương ứng tỷ lệ lỗi bao nhiêu?
6. Multi-window alert kết hợp cửa sổ dài và ngắn để giải quyết vấn đề gì?
7. Vì sao dịch vụ ít traffic cần synthetic monitoring hoặc minimum traffic condition?
8. HPA chạm maxReplicas khi nào mới nên trở thành page?
9. Network, storage và scheduler metrics giúp chẩn đoán ảnh hưởng dịch vụ ra sao?
10. Alertmanager grouping, inhibition và silence khác nhau như thế nào?
11. Một alert cần những thông tin nào để người trực có thể hành động?
12. Vì sao không nên page cho mọi lần Pod restart?

Thiết lập cảnh báo hiệu quả cần bắt đầu từ mục tiêu vận hành và trải nghiệm người dùng. SLI đo chất lượng dịch vụ, SLO xác định mức cần đạt, error budget và burn rate cho biết tốc độ suy giảm độ tin cậy. Metric Kubernetes giúp tìm nguyên nhân ở workload, scheduler, node, storage và control plane; Alertmanager định tuyến cảnh báo tới đúng người. Khi mỗi page phản ánh một ảnh hưởng có thể hành động và đi kèm runbook, đội vận hành có thể ưu tiên xử lý đúng sự cố thay vì chạy theo hàng loạt ngưỡng metric rời rạc.
